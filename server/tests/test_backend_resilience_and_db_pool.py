"""
Automated reproduction & regression tests for FastAPI backend reachability (HTTP 503 / ECONNREFUSED),
SQLite connection-pool memory stability, process supervision, port reclamation, and Vite watchdog recovery.
"""

import asyncio
import gc
import json
import os
import signal
import socket
import subprocess
import sys
import tempfile
import textwrap
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SERVER_DIR = PROJECT_ROOT / "server"
SCRIPTS_DIR = PROJECT_ROOT / "scripts"
FASTAPI_SUPERVISOR = SCRIPTS_DIR / "run_fastapi_server.py"
VITE_SUPERVISOR = SCRIPTS_DIR / "run_vite_dev.mjs"
FREE_PORTS_SCRIPT = SCRIPTS_DIR / "free_ports.ps1"

if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

import db  # noqa: E402
from services.runtime_diagnostics import get_process_memory_mb  # noqa: E402


def _get_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


_NO_PROXY_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _http_get_json(url: str, timeout: float = 1.5):
    with _NO_PROXY_OPENER.open(url, timeout=timeout) as resp:
        return resp.status, json.loads(resp.read().decode("utf-8"))


def _wait_http_ok(url: str, timeout_s: float = 12.0):
    deadline = time.monotonic() + timeout_s
    last_err = None
    while time.monotonic() < deadline:
        try:
            status, body = _http_get_json(url, timeout=1.0)
            if 200 <= status < 300:
                return status, body
        except Exception as exc:
            last_err = exc
        time.sleep(0.15)
    raise AssertionError(f"Timed out waiting for {url} (last_err={last_err})")


def _wait_port_closed(port: int, timeout_s: float = 8.0) -> bool:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(0.2)
        try:
            if sock.connect_ex(("127.0.0.1", port)) != 0:
                return True
        finally:
            sock.close()
        time.sleep(0.15)
    return False


def _kill_pid_tree(pid: int) -> None:
    if not pid or pid <= 0:
        return
    if sys.platform == "win32":
        subprocess.run(
            ["taskkill.exe", "/F", "/T", "/PID", str(pid)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=5,
        )
    else:
        try:
            os.kill(pid, signal.SIGKILL)
        except OSError:
            pass


def _write_stub_http_server(path: Path) -> Path:
    code = textwrap.dedent(
        """
        import http.server
        import json
        import os
        import socketserver
        import sys

        port = int(os.environ.get("SERVER_PORT", "0"))
        if not port:
            sys.exit(2)

        class ReusableTCPServer(socketserver.TCPServer):
            allow_reuse_address = False

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, format, *args):
                pass
            def do_GET(self):
                if self.path.startswith("/api/health"):
                    payload = {"status": "healthy", "pid": os.getpid(), "port": port}
                elif self.path.startswith("/api/projects"):
                    payload = [{"id": "proj_stub", "name": "Stub", "is_active": 1}]
                else:
                    payload = {"ok": True, "pid": os.getpid()}
                raw = json.dumps(payload).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

        with ReusableTCPServer(("127.0.0.1", port), Handler) as httpd:
            print(f"Application startup complete (stub pid={os.getpid()} port={port})", flush=True)
            httpd.serve_forever()
        """
    ).strip()
    path.write_text(code, encoding="utf-8")
    return path


def test_sqlite_pooled_connection_eliminates_leak_and_reentrant_safe(tmp_path, monkeypatch):
    """Verifies thread-local SQLite pooling prevents the +274MB/20s unclosed-connection leak."""
    test_db = tmp_path / "pool_test.db"
    monkeypatch.setattr(db, "DB_PATH", test_db)
    db.init_db()

    # 1. Verify performance indexes exist
    with db.get_connection() as conn:
        idx_names = {
            r["name"]
            for r in conn.execute("SELECT name FROM sqlite_master WHERE type='index';").fetchall()
        }
        assert "idx_frames_project_id" in idx_names
        assert "idx_document_lines_project_verified" in idx_names

    # 2. Same thread reuses the exact same connection object
    c1 = db.get_connection()
    c2 = db.get_connection()
    assert c1 is c2

    # 3. Re-entrant nested context rolls back properly when outer block raises
    p = db.create_project("Pool Reentrant Test", target_total_lines=10)
    try:
        with db.get_connection() as outer:
            outer.execute("UPDATE projects SET description = ? WHERE id = ?;", ("outer_pending", p["id"]))
            with db.get_connection() as inner:
                assert inner is outer
                inner.execute("UPDATE projects SET description = ? WHERE id = ?;", ("inner_pending", p["id"]))
            raise RuntimeError("abort outer transaction")
    except RuntimeError:
        pass
    refreshed = db.get_project(p["id"])
    assert refreshed is not None
    assert refreshed["description"] == ""

    # 4. 300 rapid queries stay flat in private memory (<10MB) and complete quickly (<2s)
    gc.collect()
    m0 = get_process_memory_mb()
    t0 = time.perf_counter()
    for _ in range(300):
        assert db.get_active_project() is not None
        assert len(db.get_projects()) >= 1
    elapsed_s = time.perf_counter() - t0
    gc.collect()
    m1 = get_process_memory_mb()
    delta_mb = m1["private_mb"] - m0["private_mb"]

    assert elapsed_s < 2.0, f"300 pooled DB calls should be fast (<2s), took {elapsed_s:.2f}s"
    assert delta_mb < 10.0, f"Pooled DB calls leaked memory: {delta_mb:+.1f}MB"

    # 5. Switching DB_PATH cleanly closes old handle
    other_db = tmp_path / "other_test.db"
    monkeypatch.setattr(db, "DB_PATH", other_db)
    c3 = db.get_connection()
    assert c3 is not c1
    assert getattr(c1, "_is_closed", False) is True
    db.close_thread_connection()


def test_fastapi_supervisor_recovers_from_hard_termination_and_reclaims_port(tmp_path):
    """
    Reproduces exact hard-kill (TerminateProcess / exit code 1) of FastAPI child and verifies
    scripts/run_fastapi_server.py automatically restarts it and restores HTTP 200.
    Also verifies pre-launch stale port reclamation via scripts/free_ports.ps1.
    """
    stub_script = _write_stub_http_server(tmp_path / "stub_fastapi.py")
    test_port = _get_free_port()

    # 1. Start a stale rogue process occupying test_port to verify pre-launch reclamation
    rogue_env = os.environ.copy()
    rogue_env["SERVER_PORT"] = str(test_port)
    rogue = subprocess.Popen(
        [sys.executable, str(stub_script)],
        env=rogue_env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    sup_proc = None
    try:
        _, rogue_health = _wait_http_ok(f"http://127.0.0.1:{test_port}/api/health", timeout_s=8.0)
        rogue_pid = int(rogue_health["pid"])
        assert rogue_pid == rogue.pid

        # 2. Launch FastAPI supervisor targeting the SAME occupied port
        sup_env = os.environ.copy()
        sup_env["SMALL_FLING_FASTAPI_SUPERVISOR_TARGET"] = str(stub_script)
        sup_env["SMALL_FLING_FASTAPI_BASE_BACKOFF_S"] = "0.2"
        sup_env["SMALL_FLING_FASTAPI_MAX_BACKOFF_S"] = "1.0"
        sup_proc = subprocess.Popen(
            [sys.executable, str(FASTAPI_SUPERVISOR), "--port", str(test_port)],
            env=sup_env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )

        # Wait until supervisor reclaims rogue_pid and launches a new healthy child
        deadline = time.monotonic() + 14.0
        first_child_pid = None
        while time.monotonic() < deadline:
            try:
                _, data = _http_get_json(f"http://127.0.0.1:{test_port}/api/health", timeout=0.8)
                if int(data["pid"]) != rogue_pid:
                    first_child_pid = int(data["pid"])
                    break
            except Exception:
                pass
            time.sleep(0.2)

        assert first_child_pid is not None, "Supervisor failed to reclaim stale listener and start child"

        # 3. Reproduce the exact hard-termination crash (TerminateProcess / exit code 1)
        _kill_pid_tree(first_child_pid)

        # Confirm supervisor auto-restarts a brand new child PID and restores HTTP 200
        deadline = time.monotonic() + 12.0
        recovered_pid = None
        while time.monotonic() < deadline:
            try:
                _, data = _http_get_json(f"http://127.0.0.1:{test_port}/api/health", timeout=0.8)
                if int(data["pid"]) != first_child_pid:
                    recovered_pid = int(data["pid"])
                    break
            except Exception:
                pass
            time.sleep(0.2)

        assert recovered_pid is not None, "FastAPI supervisor did not auto-restart child after hard kill"
        status_proj, projects = _http_get_json(f"http://127.0.0.1:{test_port}/api/projects", timeout=1.5)
        assert status_proj == 200 and isinstance(projects, list)

        # 4. Verify scripts/free_ports.ps1 cleanly stops BOTH child AND FastAPI supervisor (no respawn)
        if sys.platform == "win32":
            fp = subprocess.run(
                [
                    "powershell.exe",
                    "-NoProfile",
                    "-ExecutionPolicy",
                    "Bypass",
                    "-File",
                    str(FREE_PORTS_SCRIPT),
                    "-Ports",
                    str(test_port),
                    "-ExcludePids",
                    f"{os.getpid()},{os.getppid()}",
                ],
                capture_output=True,
                text=True,
                timeout=12,
            )
            assert fp.returncode == 0, f"free_ports.ps1 failed: {fp.stdout} {fp.stderr}"
            assert _wait_port_closed(test_port, timeout_s=5.0), "Port was not freed by free_ports.ps1"
            time.sleep(1.0)
            assert _wait_port_closed(test_port, timeout_s=1.0), "Stale supervisor respawned child after free_ports.ps1"
    finally:
        if sup_proc is not None and sup_proc.poll() is None:
            _kill_pid_tree(sup_proc.pid)
        if rogue.poll() is None:
            _kill_pid_tree(rogue.pid)


def test_fastapi_supervisor_halts_after_rapid_crash_limit(tmp_path):
    """Verifies bounded crash-loop protection halts cleanly instead of spinning forever."""
    crasher = tmp_path / "always_crash.py"
    crasher.write_text("import sys\nprint('crashing intentionally', flush=True)\nsys.exit(42)\n", encoding="utf-8")

    env = os.environ.copy()
    env["SMALL_FLING_FASTAPI_SUPERVISOR_TARGET"] = str(crasher)
    env["SMALL_FLING_FASTAPI_MAX_RAPID_CRASHES"] = "2"
    env["SMALL_FLING_FASTAPI_BASE_BACKOFF_S"] = "0.1"
    env["SMALL_FLING_FASTAPI_MAX_BACKOFF_S"] = "0.2"

    res = subprocess.run(
        [sys.executable, str(FASTAPI_SUPERVISOR), "--port", "0"],
        env=env,
        capture_output=True,
        text=True,
        timeout=12,
    )
    assert res.returncode != 0
    assert "Halting FastAPI supervisor after 2 consecutive rapid crashes" in (res.stderr + res.stdout)


def test_vite_supervisor_watchdog_auto_heals_dead_fastapi_backend(tmp_path):
    """
    Reproduces the exact scenario where Vite (run_vite_dev.mjs) is alive while FastAPI port is
    ECONNREFUSED, and verifies the Vite supervisor's self-healing watchdog automatically launches
    scripts/run_fastapi_server.py and brings the backend port back to HTTP 200.
    """
    vite_stub = tmp_path / "stub_vite.mjs"
    vite_stub.write_text("setInterval(() => {}, 1000);\nconsole.log('stub vite ready');\n", encoding="utf-8")
    backend_stub = _write_stub_http_server(tmp_path / "stub_backend.py")
    backend_port = _get_free_port()

    env = os.environ.copy()
    env["SMALL_FLING_VITE_SUPERVISOR_TARGET"] = str(vite_stub)
    env["SMALL_FLING_AUTO_ENSURE_BACKEND"] = "1"
    env["SMALL_FLING_BACKEND_PORT"] = str(backend_port)
    env["SMALL_FLING_BACKEND_WATCHDOG_GRACE_MS"] = "300"
    env["SMALL_FLING_BACKEND_WATCHDOG_INTERVAL_MS"] = "300"
    env["SMALL_FLING_BACKEND_WATCHDOG_THRESHOLD"] = "2"
    env["SMALL_FLING_FASTAPI_SUPERVISOR_TARGET"] = str(backend_stub)
    env["SMALL_FLING_PYTHON"] = sys.executable

    vite_sup = subprocess.Popen(
        ["node", str(VITE_SUPERVISOR)],
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    try:
        # Initially backend_port is refused; watchdog must auto-launch FastAPI supervisor -> HTTP 200
        status, health = _wait_http_ok(f"http://127.0.0.1:{backend_port}/api/health", timeout_s=15.0)
        assert status == 200
        assert health["status"] == "healthy"
        assert int(health["port"]) == backend_port
    finally:
        _kill_pid_tree(vite_sup.pid)
        if sys.platform == "win32":
            subprocess.run(
                [
                    "powershell.exe",
                    "-NoProfile",
                    "-ExecutionPolicy",
                    "Bypass",
                    "-File",
                    str(FREE_PORTS_SCRIPT),
                    "-Ports",
                    str(backend_port),
                    "-ExcludePids",
                    f"{os.getpid()},{os.getppid()}",
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=10,
            )


def test_vite_supervisor_watchdog_defers_when_external_debugpy_or_backend_starting(tmp_path):
    """
    Verifies hasActiveExternalBackendProcess() (via PowerShell -EncodedCommand) detects an
    externally launching backend/debugpy process and does NOT spawn a colliding FastAPI supervisor.
    """
    if sys.platform != "win32":
        pytest.skip("Windows PowerShell process-detection regression test")

    vite_stub = tmp_path / "stub_vite.mjs"
    vite_stub.write_text("setInterval(() => {}, 1000);\n", encoding="utf-8")
    backend_stub = _write_stub_http_server(tmp_path / "stub_backend.py")
    # Simulate a slow-starting debugpy / server/main.py process that has not bound the port yet
    marker_token = f"small_fling_external_startup_{os.getpid()}_{int(time.time())}"
    slow_external = tmp_path / f"{marker_token}.py"
    slow_external.write_text("import time\ntime.sleep(30)\n", encoding="utf-8")
    backend_port = _get_free_port()

    ext_proc = subprocess.Popen(
        [sys.executable, str(slow_external)],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    vite_sup = None
    try:
        time.sleep(0.3)
        env = os.environ.copy()
        env["SMALL_FLING_VITE_SUPERVISOR_TARGET"] = str(vite_stub)
        env["SMALL_FLING_AUTO_ENSURE_BACKEND"] = "1"
        env["SMALL_FLING_BACKEND_PORT"] = str(backend_port)
        env["SMALL_FLING_BACKEND_WATCHDOG_GRACE_MS"] = "200"
        env["SMALL_FLING_BACKEND_WATCHDOG_INTERVAL_MS"] = "250"
        env["SMALL_FLING_BACKEND_WATCHDOG_THRESHOLD"] = "2"
        env["SMALL_FLING_FASTAPI_SUPERVISOR_TARGET"] = str(backend_stub)
        env["SMALL_FLING_EXTERNAL_BACKEND_PATTERN"] = marker_token
        env["SMALL_FLING_PYTHON"] = sys.executable

        vite_sup = subprocess.Popen(
            ["node", str(VITE_SUPERVISOR)],
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )

        # Wait past multiple watchdog ticks; watchdog MUST defer and leave backend_port unbound
        time.sleep(2.5)
        assert _wait_port_closed(backend_port, timeout_s=0.5), (
            "Vite watchdog spawned a duplicate backend even though an external backend process was starting!"
        )
    finally:
        if vite_sup is not None and vite_sup.poll() is None:
            _kill_pid_tree(vite_sup.pid)
        if ext_proc.poll() is None:
            _kill_pid_tree(ext_proc.pid)


def test_observation_ocr_actions_do_not_block_asyncio_event_loop(monkeypatch):
    """Verifies DetectTopLineAction offloads blocking OCR to asyncio.to_thread without stalling the loop."""
    import numpy as np
    import ocr_engine
    from observation_actions.action_detect_top_line import DetectTopLineAction
    from observation_actions.base_action import ObservationContext

    def slow_slice(_crop):
        time.sleep(0.25)
        return [42]

    monkeypatch.setattr(ocr_engine, "extract_numbers_from_slice", slow_slice)

    async def _run():
        max_gap_ms = 0.0
        ticks = 0
        stop = asyncio.Event()

        async def _heartbeat():
            nonlocal max_gap_ms, ticks
            last = time.perf_counter()
            while not stop.is_set():
                await asyncio.sleep(0.02)
                now = time.perf_counter()
                max_gap_ms = max(max_gap_ms, (now - last) * 1000.0)
                last = now
                ticks += 1

        hb = asyncio.create_task(_heartbeat())
        try:
            ctx = ObservationContext(
                image_bgr=np.zeros((1080, 1920, 3), dtype=np.uint8),
                expected_top_line=0,
            )
            res = await DetectTopLineAction().execute_workaround(ctx)
        finally:
            stop.set()
            await hb
        return res, ticks, max_gap_ms

    res, ticks, max_gap_ms = asyncio.run(_run())
    assert res["top_line"] == 42
    assert ticks >= 4, f"Event loop starved during OCR workaround (ticks={ticks})"
    assert max_gap_ms < 150.0, f"Event loop stalled {max_gap_ms:.1f}ms during OCR workaround"


def test_backend_startup_does_not_block_on_synchronous_rapidocr():
    """
    Regression test for 25-30s startup ECONNREFUSED window:
    importing server/main.py MUST NOT synchronously initialize RapidOCR/ONNX Runtime
    during module import, so Uvicorn binds port 8000 rapidly.
    """
    probe = textwrap.dedent(
        f"""
        import json, sys, time
        sys.path.insert(0, {str(SERVER_DIR)!r})
        import ocr_engine
        calls = 0
        orig = ocr_engine.get_rapid_ocr
        def spy(*a, **kw):
            global calls
            calls += 1
            return orig(*a, **kw)
        ocr_engine.get_rapid_ocr = spy
        t0 = time.perf_counter()
        import main  # noqa: F401
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        print(json.dumps({{"rapid_ocr_calls": calls, "elapsed_ms": round(elapsed_ms, 1)}}))
        """
    )
    proc = subprocess.run(
        [sys.executable, "-c", probe],
        capture_output=True,
        text=True,
        timeout=25,
    )
    assert proc.returncode == 0, f"main.py import failed: {proc.stderr}"
    last_line = [ln.strip() for ln in proc.stdout.splitlines() if ln.strip().startswith("{")][-1]
    data = json.loads(last_line)
    assert data["rapid_ocr_calls"] == 0, f"RapidOCR was invoked synchronously during startup import: {data}"
    assert data["elapsed_ms"] < 12000.0, f"main.py cold import took too long ({data['elapsed_ms']}ms)"


def test_vite_proxy_readiness_gate_suppresses_econnrefused_spam_and_recovers(tmp_path):
    """
    Regression test for Vite terminal ECONNREFUSED proxy error spam:
    starts an isolated Vite dev server pointing at an unbound backend port, sends repeated
    /api/health and /api/dag/status requests, asserts clean JSON 503 responses with ZERO raw
    '[vite] http proxy error' / 'TCPConnectWrap.afterConnect' stack traces, then starts the
    stub backend and verifies automatic HTTP 200 recovery via the readiness probe.
    """
    vite_port = _get_free_port()
    backend_port = _get_free_port()
    stub_script = _write_stub_http_server(tmp_path / "stub_backend_gate.py")

    env = os.environ.copy()
    env["SMALL_FLING_BACKEND_PORT"] = str(backend_port)
    env["SMALL_FLING_AUTO_ENSURE_BACKEND"] = "0"
    env["CI"] = "true"

    vite_bin = PROJECT_ROOT / "web" / "node_modules" / "vite" / "bin" / "vite.js"
    vite_proc = subprocess.Popen(
        ["node", str(vite_bin), "--host", "127.0.0.1", "--port", str(vite_port), "--strictPort"],
        cwd=str(PROJECT_ROOT / "web"),
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    backend_proc = None
    try:
        # Wait for Vite TCP port to open
        deadline = time.monotonic() + 15.0
        while time.monotonic() < deadline:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(0.25)
            try:
                if sock.connect_ex(("127.0.0.1", vite_port)) == 0:
                    break
            finally:
                sock.close()
            time.sleep(0.15)
        else:
            raise AssertionError("Timed out waiting for isolated Vite server to bind")

        # Give initial 250ms non-blocking probe a moment to settle as unreachable
        time.sleep(0.45)

        # Hit /api/health and /api/dag/status repeatedly while backend port is closed
        for path in ("/api/health", "/api/dag/status", "/api/health", "/api/health", "/api/dag/status"):
            req_url = f"http://127.0.0.1:{vite_port}{path}"
            try:
                _NO_PROXY_OPENER.open(req_url, timeout=2.0)
                raise AssertionError(f"Expected HTTP 503 while backend down for {path}")
            except urllib.error.HTTPError as err:
                assert err.code == 503, f"Expected 503, got {err.code}"
                body = json.loads(err.read().decode("utf-8"))
                assert body.get("backend_down") is True
                assert body.get("code") == "ECONNREFUSED"

        # Now start stub backend on backend_port and confirm Vite readiness probe recovers to 200 OK
        b_env = os.environ.copy()
        b_env["SERVER_PORT"] = str(backend_port)
        backend_proc = subprocess.Popen(
            [sys.executable, str(stub_script)],
            env=b_env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        status, payload = _wait_http_ok(f"http://127.0.0.1:{vite_port}/api/health", timeout_s=8.0)
        assert status == 200
        assert payload.get("status") == "healthy"
    finally:
        if backend_proc is not None and backend_proc.poll() is None:
            _kill_pid_tree(backend_proc.pid)
        if vite_proc.poll() is None:
            _kill_pid_tree(vite_proc.pid)
        out_text = ""
        try:
            out_text, _ = vite_proc.communicate(timeout=4)
        except Exception:
            pass

    assert "TCPConnectWrap.afterConnect" not in out_text, f"Raw proxy stack trace leaked to terminal:\n{out_text}"
    assert "http proxy error:" not in out_text, f"Vite built-in http proxy error leaked:\n{out_text}"


def test_vite_proxy_recovers_from_stale_keepalive_socket_hangup_and_uvicorn_config(tmp_path):
    """
    Reproduces the exact `1:17:02 PM [vite] http proxy error: /api/telemetry Error: socket hang up
    at Socket.socketOnEnd` failure caused by an upstream server sending FIN on a reused HTTP/1.1
    keep-alive socket right as Vite's proxy writes a GET request:
      1. Confirms `server/main.py` sets `timeout_keep_alive >= 60` and `offload_uvicorn_loggers_to_queue()`
         moves synchronous `StreamHandler`s off `uvicorn.access`.
      2. Runs an isolated real Vite dev server against a stub HTTP/1.1 server that intentionally
         hangs up (EOF before headers) whenever a keep-alive TCP socket is reused for a 2nd request.
      3. Verifies `/api/telemetry` and `/api/document?summary_only=true` transparently recover with
         HTTP 200 OK and ZERO `[vite] http proxy error` / `socket hang up` traces in Vite output.
    """
    import logging
    from logging.handlers import QueueHandler
    from services import runtime_diagnostics as rd

    # 1. Verify Uvicorn keep-alive config in server/main.py
    main_src = (SERVER_DIR / "main.py").read_text(encoding="utf-8")
    assert '"timeout_keep_alive": 65' in main_src

    # 2. Verify uvicorn.access synchronous StreamHandler offload
    orig_listener = rd._uvicorn_queue_listener
    uv_acc = logging.getLogger("uvicorn.access")
    orig_handlers = list(uv_acc.handlers)
    try:
        rd._uvicorn_queue_listener = None
        dummy_sh = logging.StreamHandler()
        uv_acc.handlers = [dummy_sh]
        rd.offload_uvicorn_loggers_to_queue()
        assert any(isinstance(h, QueueHandler) for h in uv_acc.handlers)
        assert not any(
            isinstance(h, logging.StreamHandler) and not isinstance(h, QueueHandler)
            for h in uv_acc.handlers
        )
    finally:
        if rd._uvicorn_queue_listener is not None:
            try:
                rd._uvicorn_queue_listener.stop()
            except Exception:
                pass
        rd._uvicorn_queue_listener = orig_listener
        uv_acc.handlers = orig_handlers

    # 3. Live Vite dev proxy stale-keepalive hangup recovery test
    vite_port = _get_free_port()
    backend_port = _get_free_port()
    hangup_stub = tmp_path / "stub_hangup_keepalive.py"
    hangup_stub.write_text(
        textwrap.dedent(
            """
            import json, os, socket, threading

            PORT = int(os.environ["SERVER_PORT"])
            srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            srv.bind(("127.0.0.1", PORT))
            srv.listen(64)

            def handle(conn):
                try:
                    req_num = 0
                    while True:
                        buf = b""
                        while b"\\r\\n\\r\\n" not in buf:
                            chunk = conn.recv(4096)
                            if not chunk:
                                return
                            buf += chunk
                        req_num += 1
                        first_line = buf.split(b"\\r\\n", 1)[0].decode("utf-8", errors="replace")
                        path = first_line.split(" ")[1] if " " in first_line else "/"
                        # Simulate Uvicorn keep-alive close race: abruptly hang up (FIN) on any
                        # 2nd request reusing a keep-alive TCP socket!
                        if req_num >= 2 and path != "/api/health":
                            return
                        body = json.dumps({"status": "ok", "path": path, "req_num": req_num}).encode("utf-8")
                        resp = (
                            b"HTTP/1.1 200 OK\\r\\n"
                            b"Content-Type: application/json\\r\\n"
                            b"Connection: keep-alive\\r\\n"
                            b"Keep-Alive: timeout=5\\r\\n"
                            + f"Content-Length: {len(body)}\\r\\n\\r\\n".encode("ascii")
                            + body
                        )
                        conn.sendall(resp)
                except Exception:
                    pass
                finally:
                    try:
                        conn.close()
                    except Exception:
                        pass

            while True:
                c, _ = srv.accept()
                threading.Thread(target=handle, args=(c,), daemon=True).start()
            """
        ),
        encoding="utf-8",
    )

    b_env = os.environ.copy()
    b_env["SERVER_PORT"] = str(backend_port)
    backend_proc = subprocess.Popen(
        [sys.executable, str(hangup_stub)],
        env=b_env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    v_env = os.environ.copy()
    v_env["SMALL_FLING_BACKEND_PORT"] = str(backend_port)
    v_env["SMALL_FLING_AUTO_ENSURE_BACKEND"] = "0"
    v_env["CI"] = "true"
    vite_bin = PROJECT_ROOT / "web" / "node_modules" / "vite" / "bin" / "vite.js"
    vite_proc = subprocess.Popen(
        ["node", str(vite_bin), "--host", "127.0.0.1", "--port", str(vite_port), "--strictPort"],
        cwd=str(PROJECT_ROOT / "web"),
        env=v_env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    try:
        status, payload = _wait_http_ok(f"http://127.0.0.1:{vite_port}/api/health", timeout_s=15.0)
        assert status == 200 and payload.get("status") == "ok"

        # Repeatedly hit `/api/telemetry` and `/api/document?summary_only=true`:
        # every pooled keep-alive socket reuse triggers an immediate upstream EOF,
        # which Vite's proxy MUST transparently recover with HTTP 200 OK!
        for path in (
            "/api/telemetry",
            "/api/document?summary_only=true",
            "/api/telemetry",
            "/api/document?summary_only=true",
            "/api/telemetry",
            "/api/document?summary_only=true",
        ):
            with _NO_PROXY_OPENER.open(f"http://127.0.0.1:{vite_port}{path}", timeout=5.0) as resp:
                assert resp.status == 200
                data = json.loads(resp.read().decode("utf-8"))
                assert data.get("status") == "ok"
                assert data.get("path") == path
    finally:
        if backend_proc.poll() is None:
            _kill_pid_tree(backend_proc.pid)
        if vite_proc.poll() is None:
            _kill_pid_tree(vite_proc.pid)
        out_text = ""
        try:
            out_text, _ = vite_proc.communicate(timeout=4)
        except Exception:
            pass

    assert "socket hang up" not in out_text.lower(), f"socket hang up leaked to Vite stdout:\n{out_text}"
    assert "http proxy error:" not in out_text.lower(), f"http proxy error leaked to Vite stdout:\n{out_text}"

