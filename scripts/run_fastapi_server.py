#!/usr/bin/env python3
"""
Resilient auto-restarting supervisor for the Rehydrate FastAPI backend.

Prevents silent backend outages (HTTP 503 / ECONNREFUSED on port 8000) by:
1. Proactively detecting and reclaiming any stale listener on the target port
   (via `scripts/free_ports.ps1`) before spawning FastAPI and before retries.
2. Launching `server/main.py` directly with `stdin=DEVNULL` so ConPTY/terminal
   stdin EOF cannot terminate the backend, while preserving stdout/stderr for
   IDE problemMatchers (`Application startup complete`).
3. Logging every launch, health readiness confirmation, unexpected exit code,
   port reclaim, and restart to `server/storage/logs/backend_supervisor.log`
   and `server/storage/logs/backend_crash.log`.
4. Automatically restarting FastAPI with bounded exponential backoff if the
   process crashes, segfaults, hits OOM, or is terminated unexpectedly, while
   cleanly tearing down the entire child process tree on SIGINT/SIGTERM/SIGBREAK.
"""

import argparse
import json
import os
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
SERVER_DIR = PROJECT_ROOT / "server"
MAIN_ENTRY = SERVER_DIR / "main.py"
FREE_PORTS_SCRIPT = SCRIPT_DIR / "free_ports.ps1"
LOG_DIR = SERVER_DIR / "storage" / "logs"
SUPERVISOR_LOG_FILE = LOG_DIR / "backend_supervisor.log"
CRASH_LOG_FILE = LOG_DIR / "backend_crash.log"
STATE_FILE = LOG_DIR / "fastapi_supervisor.json"

def _env_first(*names: str, default: str = "") -> str:
    for n in names:
        v = os.environ.get(n)
        if v is not None and v != "":
            return v
    return default


MAX_LOG_BYTES = 5 * 1024 * 1024
MAX_RAPID_CRASHES = max(1, int(_env_first("REHYDRATE_FASTAPI_MAX_RAPID_CRASHES", "SMALL_FLING_FASTAPI_MAX_RAPID_CRASHES", default="5")))
HEALTHY_UPTIME_S = max(1.0, float(_env_first("REHYDRATE_FASTAPI_HEALTHY_UPTIME_S", "SMALL_FLING_FASTAPI_HEALTHY_UPTIME_S", default="30")))
BASE_BACKOFF_S = max(0.1, float(_env_first("REHYDRATE_FASTAPI_BASE_BACKOFF_S", "SMALL_FLING_FASTAPI_BASE_BACKOFF_S", default="1.0")))
MAX_BACKOFF_S = max(BASE_BACKOFF_S, float(_env_first("REHYDRATE_FASTAPI_MAX_BACKOFF_S", "SMALL_FLING_FASTAPI_MAX_BACKOFF_S", default="10.0")))


def _utc_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def append_log(file_path: Path, level: str, message: str) -> None:
    try:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        try:
            if file_path.exists() and file_path.stat().st_size > MAX_LOG_BYTES:
                rotated = Path(f"{file_path}.1")
                try:
                    if rotated.exists():
                        rotated.unlink()
                except OSError:
                    pass
                file_path.rename(rotated)
        except OSError:
            pass
        line = f"{_utc_iso()} [fastapi-supervisor pid={os.getpid()}] [{level}] {message}\n"
        with open(file_path, "a", encoding="utf-8") as fh:
            fh.write(line)
    except Exception:
        # Never destabilize supervisor on logging I/O errors
        pass


def _state_file_for_port(port: int) -> Path:
    if not port or port == 8000:
        return STATE_FILE
    return LOG_DIR / f"fastapi_supervisor_{port}.json"


def write_state(payload: dict, port: int = 8000) -> None:
    try:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        target_state = _state_file_for_port(port)
        tmp = target_state.with_suffix(".json.tmp")
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2)
        os.replace(tmp, target_state)
    except Exception:
        pass


def remove_state(port: int = 8000) -> None:
    try:
        target_state = _state_file_for_port(port)
        if target_state.exists():
            # Only remove if owned by this supervisor instance
            try:
                data = json.loads(target_state.read_text(encoding="utf-8"))
                if int(data.get("supervisor_pid", -1)) != os.getpid():
                    return
            except Exception:
                pass
            target_state.unlink(missing_ok=True)
    except Exception:
        pass


def _can_bind_exclusively(port: int, host: str) -> bool:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        if sys.platform == "win32" and hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        sock.bind((host, port))
        return True
    except OSError:
        return False
    finally:
        try:
            sock.close()
        except OSError:
            pass


def _is_tcp_listening(port: int, host: str = "127.0.0.1", timeout_s: float = 0.25) -> bool:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(timeout_s)
    try:
        return sock.connect_ex((host, port)) == 0
    except OSError:
        return False
    finally:
        try:
            sock.close()
        except OSError:
            pass


def is_port_occupied(port: int) -> bool:
    if not port or port <= 0:
        return False
    if _is_tcp_listening(port):
        return True
    if not _can_bind_exclusively(port, "0.0.0.0"):
        return True
    if not _can_bind_exclusively(port, "127.0.0.1"):
        return True
    return False


def ensure_target_port_free(port: int, reason: str, extra_exclude_pids: Optional[List[int]] = None) -> bool:
    if not port or port <= 0:
        return True
    if not is_port_occupied(port):
        return True

    msg = f"Port {port} is occupied ({reason}) — reclaiming stale listener before starting FastAPI..."
    append_log(SUPERVISOR_LOG_FILE, "WARN", msg)
    print(f"[FastAPI Supervisor] {msg}", flush=True)

    exclude_pids = [os.getpid()]
    if extra_exclude_pids:
        for pid in extra_exclude_pids:
            if pid and pid > 0 and pid not in exclude_pids:
                exclude_pids.append(pid)

    if sys.platform == "win32" and FREE_PORTS_SCRIPT.exists():
        try:
            res = subprocess.run(
                [
                    "powershell.exe",
                    "-NoProfile",
                    "-ExecutionPolicy",
                    "Bypass",
                    "-File",
                    str(FREE_PORTS_SCRIPT),
                    "-Ports",
                    str(port),
                    "-TimeoutMs",
                    "5000",
                    "-ExcludePids",
                    ",".join(str(p) for p in exclude_pids),
                ],
                capture_output=True,
                text=True,
                timeout=12,
            )
            out = f"{res.stdout or ''} {res.stderr or ''}".strip()
            out = " ".join(out.split())
            append_log(
                SUPERVISOR_LOG_FILE,
                "INFO" if res.returncode == 0 else "ERROR",
                f"free_ports.ps1 exit={res.returncode}: {out}",
            )
        except Exception as exc:
            append_log(SUPERVISOR_LOG_FILE, "ERROR", f"free_ports.ps1 failed: {exc}")

    deadline = time.monotonic() + 3.0
    while time.monotonic() < deadline:
        if not is_port_occupied(port):
            append_log(SUPERVISOR_LOG_FILE, "INFO", f"Port {port} confirmed free and ready for FastAPI bind.")
            return True
        time.sleep(0.15)

    still_busy = f"Port {port} is still occupied after reclaim attempt."
    append_log(CRASH_LOG_FILE, "PORT_OCCUPIED", still_busy)
    append_log(SUPERVISOR_LOG_FILE, "ERROR", still_busy)
    print(f"[FastAPI Supervisor] {still_busy}", file=sys.stderr, flush=True)
    return False


def _is_pid_alive(pid: int) -> bool:
    if not pid or pid <= 0:
        return False
    if sys.platform == "win32":
        try:
            import ctypes
            PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
            STILL_ACTIVE = 259
            k32 = ctypes.windll.kernel32
            h = k32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
            if not h:
                return False
            try:
                code = ctypes.c_ulong(0)
                if k32.GetExitCodeProcess(h, ctypes.byref(code)):
                    return code.value == STILL_ACTIVE
                return False
            finally:
                k32.CloseHandle(h)
        except Exception:
            return False
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def _win32_terminate_pid(pid: int) -> bool:
    if sys.platform != "win32" or not pid or pid <= 0:
        return False
    try:
        import ctypes
        PROCESS_TERMINATE = 0x0001
        k32 = ctypes.windll.kernel32
        h = k32.OpenProcess(PROCESS_TERMINATE, False, int(pid))
        if not h:
            return False
        try:
            return bool(k32.TerminateProcess(h, 1))
        finally:
            k32.CloseHandle(h)
    except Exception:
        return False


def force_kill_child_tree(pid: int, proc: Optional[subprocess.Popen] = None) -> None:
    if not pid or pid <= 0:
        return
    if sys.platform == "win32":
        try:
            subprocess.run(
                ["taskkill.exe", "/F", "/T", "/PID", str(pid)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=8,
            )
        except Exception as exc:
            append_log(SUPERVISOR_LOG_FILE, "WARN", f"taskkill.exe /F /T /PID {pid} note: {exc}")
        # Escalate if child is still alive (prevents wedged zombie FastAPI locking port 8000 forever)
        still_alive = (proc is not None and proc.poll() is None) or _is_pid_alive(pid)
        if still_alive and proc is not None:
            try:
                proc.kill()
                proc.wait(timeout=2.0)
            except Exception:
                pass
        if (proc is not None and proc.poll() is None) or _is_pid_alive(pid):
            ok = _win32_terminate_pid(pid)
            append_log(
                SUPERVISOR_LOG_FILE,
                "WARN",
                f"Escalated to Win32 TerminateProcess for wedged FastAPI pid={pid} (ok={ok})",
            )
    else:
        try:
            os.kill(pid, signal.SIGKILL)
        except OSError:
            pass
        if proc is not None and proc.poll() is None:
            try:
                proc.kill()
            except Exception:
                pass


def _probe_health_async(
    port: int,
    child_pid: int,
    stop_event: threading.Event,
    attempt: int,
    enable_hang_watchdog: bool = False,
    proc: Optional[subprocess.Popen] = None,
) -> None:
    if not port or port <= 0:
        return
    url = f"http://127.0.0.1:{port}/api/health"
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    deadline = time.monotonic() + 60.0
    became_healthy = False
    while not stop_event.is_set() and time.monotonic() < deadline:
        try:
            with opener.open(url, timeout=1.5) as resp:
                if 200 <= resp.status < 300:
                    append_log(
                        SUPERVISOR_LOG_FILE,
                        "INFO",
                        f"FastAPI backend confirmed healthy (pid={child_pid}, port={port}, attempt=#{attempt})",
                    )
                    write_state(
                        {
                            "supervisor_pid": os.getpid(),
                            "child_pid": child_pid,
                            "port": port,
                            "status": "healthy",
                            "attempt": attempt,
                            "updated_at": _utc_iso(),
                        },
                        port=port,
                    )
                    became_healthy = True
                    break
        except (urllib.error.URLError, OSError, ValueError):
            pass
        stop_event.wait(0.5)

    if not enable_hang_watchdog or not became_healthy:
        return

    # Continuous runtime liveness watchdog: if FastAPI stops answering `/api/health`
    # for `hang_threshold` consecutive probes (default 6 x 10s = 60s), mark state
    # `unresponsive` and recycle the frozen child tree so the supervisor auto-restarts it!
    probe_interval_s = max(1.0, float(_env_first("REHYDRATE_SUPERVISOR_HEALTH_INTERVAL_S", "SMALL_FLING_SUPERVISOR_HEALTH_INTERVAL_S", default="10.0")))
    probe_timeout_s = max(1.0, float(_env_first("REHYDRATE_SUPERVISOR_HEALTH_TIMEOUT_S", "SMALL_FLING_SUPERVISOR_HEALTH_TIMEOUT_S", default="4.0")))
    hang_threshold = max(2, int(_env_first("REHYDRATE_SUPERVISOR_HANG_THRESHOLD_PROBES", "SMALL_FLING_SUPERVISOR_HANG_THRESHOLD_PROBES", default="6")))
    consecutive_fails = 0
    last_wall_ts = time.time()

    while not stop_event.is_set():
        if stop_event.wait(probe_interval_s):
            return
        now_wall = time.time()
        wall_elapsed = now_wall - last_wall_ts
        last_wall_ts = now_wall
        # Guard against Windows Modern Standby / sleep resume clock jumps falsely tripping hang threshold
        if wall_elapsed > max(45.0, probe_interval_s * 4.0):
            if consecutive_fails > 0:
                append_log(
                    SUPERVISOR_LOG_FILE,
                    "INFO",
                    f"System wake/clock jump detected ({wall_elapsed:.1f}s gap) — resetting health probe counter.",
                )
                consecutive_fails = 0
            continue
        try:
            with opener.open(url, timeout=probe_timeout_s) as resp:
                if 200 <= resp.status < 300:
                    if consecutive_fails > 0:
                        append_log(
                            SUPERVISOR_LOG_FILE,
                            "INFO",
                            f"FastAPI health recovered (pid={child_pid}, port={port}) after {consecutive_fails} missed probe(s).",
                        )
                        write_state(
                            {
                                "supervisor_pid": os.getpid(),
                                "child_pid": child_pid,
                                "port": port,
                                "status": "healthy",
                                "attempt": attempt,
                                "updated_at": _utc_iso(),
                            },
                            port=port,
                        )
                    consecutive_fails = 0
                    continue
        except (urllib.error.URLError, OSError, ValueError):
            pass

        consecutive_fails += 1
        if consecutive_fails >= hang_threshold:
            hang_msg = (
                f"FastAPI child pid={child_pid} on port {port} unresponsive to /api/health "
                f"for {consecutive_fails} consecutive probes (~{int(consecutive_fails * probe_interval_s)}s) — "
                "recycling frozen process for automatic restart."
            )
            append_log(CRASH_LOG_FILE, "UNRESPONSIVE_HANG", hang_msg)
            append_log(SUPERVISOR_LOG_FILE, "ERROR", hang_msg)
            write_state(
                {
                    "supervisor_pid": os.getpid(),
                    "child_pid": child_pid,
                    "port": port,
                    "status": "unresponsive",
                    "attempt": attempt,
                    "updated_at": _utc_iso(),
                },
                port=port,
            )
            # Retry termination up to 3 times to guarantee frozen child never survives and wedges port 8000
            for _kill_try in range(3):
                force_kill_child_tree(child_pid)
                if proc is not None and proc.poll() is None:
                    try:
                        proc.kill()
                        proc.wait(timeout=2.0)
                    except Exception:
                        pass
                if not _is_pid_alive(child_pid) and (proc is None or proc.poll() is not None):
                    return
                if stop_event.wait(1.0):
                    return
            return


def main() -> int:
    parser = argparse.ArgumentParser(description="Resilient auto-restarting supervisor for Rehydrate FastAPI backend.")
    parser.add_argument("--port", type=int, default=int(os.environ.get("SERVER_PORT", "8000")))
    parser.add_argument("--host", type=str, default=os.environ.get("SERVER_HOST", "0.0.0.0"))
    args, extra_args = parser.parse_known_args()

    custom_target = _env_first("REHYDRATE_FASTAPI_SUPERVISOR_TARGET", "SMALL_FLING_FASTAPI_SUPERVISOR_TARGET", default="").strip()
    target_entry = Path(custom_target).resolve() if custom_target else MAIN_ENTRY
    target_cwd = Path.cwd() if custom_target else SERVER_DIR
    target_port = int(args.port) if args.port and args.port > 0 else (0 if custom_target else 8000)

    # Preserve caller PID exclusions (e.g. when launched by Vite supervisor watchdog)
    extra_exclude_pids: List[int] = []
    raw_excl = _env_first("REHYDRATE_SUPERVISOR_EXCLUDE_PIDS", "SMALL_FLING_SUPERVISOR_EXCLUDE_PIDS", default="").strip()
    if raw_excl:
        for tok in raw_excl.split(","):
            tok = tok.strip()
            if tok.isdigit():
                extra_exclude_pids.append(int(tok))

    shutting_down = threading.Event()
    active_child_lock = threading.Lock()
    active_child: List[Optional[subprocess.Popen]] = [None]

    def handle_shutdown(signum, _frame):
        if shutting_down.is_set():
            return
        shutting_down.set()
        sig_name = signal.Signals(signum).name if signum in signal.Signals._value2member_map_ else str(signum)
        append_log(SUPERVISOR_LOG_FILE, "INFO", f"Supervisor received {sig_name}; stopping FastAPI child...")
        with active_child_lock:
            proc = active_child[0]
        if proc is not None and proc.poll() is None:
            child_pid = proc.pid
            try:
                proc.terminate()
            except Exception:
                pass
            try:
                proc.wait(timeout=2.0)
            except subprocess.TimeoutExpired:
                append_log(
                    SUPERVISOR_LOG_FILE,
                    "WARN",
                    f"Force-killing FastAPI child tree pid={child_pid} after {sig_name} grace timeout",
                )
                force_kill_child_tree(child_pid)

    signal.signal(signal.SIGINT, handle_shutdown)
    signal.signal(signal.SIGTERM, handle_shutdown)
    if hasattr(signal, "SIGBREAK"):
        signal.signal(signal.SIGBREAK, handle_shutdown)

    rapid_crash_count = 0
    restart_count = 0

    try:
        while not shutting_down.is_set():
            attempt = restart_count + 1
            if target_port > 0:
                ensure_target_port_free(target_port, f"pre-launch attempt #{attempt}", extra_exclude_pids)
            if shutting_down.is_set():
                break

            child_env = os.environ.copy()
            child_env["PYTHONUNBUFFERED"] = "1"
            child_env["PYTHONIOENCODING"] = "utf-8"
            child_env["SERVER_HOST"] = str(args.host)
            if target_port > 0:
                child_env["SERVER_PORT"] = str(target_port)
            child_env["REHYDRATE_FASTAPI_SUPERVISED"] = "1"
            child_env["REHYDRATE_FASTAPI_SUPERVISOR_PID"] = str(os.getpid())
            child_env["SMALL_FLING_FASTAPI_SUPERVISED"] = "1"
            child_env["SMALL_FLING_FASTAPI_SUPERVISOR_PID"] = str(os.getpid())

            cmd = [sys.executable, str(target_entry), *extra_args]
            launched_at = time.monotonic()
            append_log(
                SUPERVISOR_LOG_FILE,
                "INFO",
                f"Launching FastAPI server (attempt #{attempt}, port={target_port}): {' '.join(cmd)}",
            )

            try:
                detach_stdio = (
                    _env_first("REHYDRATE_FASTAPI_DETACHED_STDIO", "SMALL_FLING_FASTAPI_DETACHED_STDIO", default="0") == "1"
                )
                proc = subprocess.Popen(
                    cmd,
                    cwd=str(target_cwd),
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL if detach_stdio else None,
                    stderr=subprocess.DEVNULL if detach_stdio else None,
                    env=child_env,
                )
            except Exception as exc:
                msg = f"Failed to spawn FastAPI child process: {type(exc).__name__}: {exc}"
                append_log(CRASH_LOG_FILE, "SPAWN_ERROR", msg)
                append_log(SUPERVISOR_LOG_FILE, "ERROR", msg)
                print(f"[FastAPI Supervisor] {msg}", file=sys.stderr, flush=True)
                return 1

            with active_child_lock:
                active_child[0] = proc

            write_state(
                {
                    "supervisor_pid": os.getpid(),
                    "child_pid": proc.pid,
                    "port": target_port,
                    "status": "starting",
                    "attempt": attempt,
                    "restarts": restart_count,
                    "updated_at": _utc_iso(),
                },
                port=target_port,
            )

            probe_stop = threading.Event()
            hang_wd_val = _env_first("REHYDRATE_SUPERVISOR_HANG_WATCHDOG", "SMALL_FLING_SUPERVISOR_HANG_WATCHDOG", default="")
            enable_hang_wd = (
                (hang_wd_val != "0")
                and (not custom_target or hang_wd_val == "1")
            )
            if target_port > 0:
                probe_t = threading.Thread(
                    target=_probe_health_async,
                    args=(target_port, proc.pid, probe_stop, attempt, enable_hang_wd, proc),
                    name="FastApiHealthProbe",
                    daemon=True,
                )
                probe_t.start()

            # Poll wait so Windows signal handlers remain responsive during blocking wait
            exit_code: Optional[int] = None
            while exit_code is None:
                try:
                    exit_code = proc.wait(timeout=0.25)
                except subprocess.TimeoutExpired:
                    if shutting_down.is_set() and proc.poll() is None:
                        force_kill_child_tree(proc.pid)
                        try:
                            exit_code = proc.wait(timeout=2.0)
                        except subprocess.TimeoutExpired:
                            exit_code = -1
                        break

            probe_stop.set()
            lived_s = max(0.0, time.monotonic() - launched_at)

            with active_child_lock:
                active_child[0] = None

            if shutting_down.is_set():
                append_log(
                    SUPERVISOR_LOG_FILE,
                    "INFO",
                    f"FastAPI stopped cleanly during shutdown (code={exit_code}, lived={lived_s:.1f}s)",
                )
                break

            detail = (
                f"FastAPI exited unexpectedly (code={exit_code}, uptime={lived_s:.1f}s, "
                f"restarts={restart_count}, port={target_port})"
            )
            append_log(CRASH_LOG_FILE, "UNEXPECTED_EXIT", detail)
            append_log(SUPERVISOR_LOG_FILE, "ERROR", detail)

            if lived_s >= HEALTHY_UPTIME_S:
                rapid_crash_count = 0
            else:
                rapid_crash_count += 1

            if rapid_crash_count >= MAX_RAPID_CRASHES:
                halt_msg = (
                    f"Halting FastAPI supervisor after {rapid_crash_count} consecutive rapid crashes "
                    f"(<{HEALTHY_UPTIME_S:.0f}s each). Inspect {CRASH_LOG_FILE}."
                )
                append_log(CRASH_LOG_FILE, "SUPERVISOR_HALT", halt_msg)
                append_log(SUPERVISOR_LOG_FILE, "ERROR", halt_msg)
                print(f"[FastAPI Supervisor] {halt_msg}", file=sys.stderr, flush=True)
                return exit_code if (exit_code and exit_code != 0) else 1

            restart_count += 1
            delay_s = min(MAX_BACKOFF_S, BASE_BACKOFF_S * (2 ** min(rapid_crash_count, 3)))
            write_state(
                {
                    "supervisor_pid": os.getpid(),
                    "child_pid": None,
                    "port": target_port,
                    "status": "restarting",
                    "attempt": restart_count + 1,
                    "restarts": restart_count,
                    "last_exit_code": exit_code,
                    "retry_delay_s": round(delay_s, 2),
                    "updated_at": _utc_iso(),
                },
                port=target_port,
            )
            print(f"[FastAPI Supervisor] {detail} — auto-restarting in {delay_s:.1f}s...", flush=True)
            shutting_down.wait(delay_s)

        return 0
    finally:
        with active_child_lock:
            proc = active_child[0]
        if proc is not None and proc.poll() is None:
            force_kill_child_tree(proc.pid)
        remove_state(port=target_port)


if __name__ == "__main__":
    sys.exit(main())
