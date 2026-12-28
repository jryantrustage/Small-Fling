"""
Runtime Diagnostics, Rotating File Logging, Crash Faulthandler & Event-Loop Lag Watchdog
(`server/services/runtime_diagnostics.py`).

Provides:
  1. Rotating log file (`server/storage/logs/backend.log`, 5 MB x 5 backups) plus native
     crash dump file (`server/storage/logs/backend_crash.log` via `faulthandler`).
  2. Global `sys.excepthook`, `threading.excepthook`, and `asyncio` loop exception handler
     so unhandled crashes never disappear silently.
  3. In-flight HTTP request registry & FastAPI timing middleware that logs slow requests
     (>750 ms), 5xx responses, and client disconnects/exceptions.
  4. Background asyncio event-loop lag watchdog (checks every 1.0s): whenever the event
     loop stalls >250 ms, logs the stall duration, active in-flight requests, memory RSS,
     and thread count so API unreachability root causes are immediately pinpointed.
  5. `get_runtime_diagnostics_snapshot()` for `GET /api/diagnostics/runtime`.
"""

import asyncio
import atexit
import collections
import faulthandler
import logging
import os
import queue
import sys
import threading
import time
import traceback
import uuid
from datetime import datetime
from logging.handlers import QueueHandler, QueueListener, RotatingFileHandler
from pathlib import Path
from typing import Any, Deque, Dict, List, Optional, Tuple

SERVER_DIR = Path(__file__).resolve().parent.parent
LOGS_DIR = SERVER_DIR / "storage" / "logs"
BACKEND_LOG_PATH = LOGS_DIR / "backend.log"
CRASH_LOG_PATH = LOGS_DIR / "backend_crash.log"

_initialized = False
_crash_file_handle = None
_log_queue_listener: Optional[QueueListener] = None
_uvicorn_queue_listeners: List[QueueListener] = []


class _PassthroughQueueHandler(QueueHandler):
    """QueueHandler that preserves `record.args` so Uvicorn AccessFormatter can unpack them on the listener thread."""

    def prepare(self, record: logging.LogRecord) -> logging.LogRecord:
        return record
_start_time = time.time()

# In-memory bounded diagnostic ring buffers (never grow unbounded)
_inflight_lock = threading.Lock()
_inflight_requests: Dict[str, Dict[str, Any]] = {}
_recent_slow_requests: Deque[Dict[str, Any]] = collections.deque(maxlen=60)
_recent_errors: Deque[Dict[str, Any]] = collections.deque(maxlen=60)
_recent_loop_stalls: Deque[Dict[str, Any]] = collections.deque(maxlen=60)
_recent_request_storms: Deque[Dict[str, Any]] = collections.deque(maxlen=40)

# Per-route hit/slow stats & sliding 5-second window for request-storm detection
_route_stats: Dict[str, Dict[str, Any]] = {}
_route_window_ts: Dict[str, Deque[float]] = {}
_route_storm_last_logged: Dict[str, float] = {}

# Live OS-thread stall sampler (captures exact event-loop Python stack while the loop is frozen!)
_event_loop_thread_id: Optional[int] = None
_loop_heartbeat_monotonic: float = 0.0
_stall_sampler_started: bool = False
_stall_stack_lock = threading.Lock()
_latest_stall_stack: Optional[Dict[str, Any]] = None
_baseline_private_mb: Optional[float] = None
_peak_private_mb: float = 0.0

_metrics_summary: Dict[str, Any] = {
    "total_requests": 0,
    "error_5xx_count": 0,
    "slow_request_count": 0,
    "loop_stall_count": 0,
    "request_storm_count": 0,
    "max_loop_lag_ms": 0.0,
    "last_loop_lag_ms": 0.0,
    "last_stall_at": None,
}


def get_process_memory_mb() -> Dict[str, Any]:
    """Read current Windows/POSIX process RSS, private memory, and thread count without external deps."""
    rss_mb = 0.0
    private_mb = 0.0
    try:
        if sys.platform == "win32":
            import ctypes
            from ctypes import wintypes

            class PROCESS_MEMORY_COUNTERS_EX(ctypes.Structure):
                _fields_ = [
                    ("cb", wintypes.DWORD),
                    ("PageFaultCount", wintypes.DWORD),
                    ("PeakWorkingSetSize", ctypes.c_size_t),
                    ("WorkingSetSize", ctypes.c_size_t),
                    ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                    ("PagefileUsage", ctypes.c_size_t),
                    ("PeakPagefileUsage", ctypes.c_size_t),
                    ("PrivateUsage", ctypes.c_size_t),
                ]

            counters = PROCESS_MEMORY_COUNTERS_EX()
            counters.cb = ctypes.sizeof(PROCESS_MEMORY_COUNTERS_EX)
            k32 = ctypes.WinDLL("kernel32", use_last_error=True)
            k32.GetCurrentProcess.restype = wintypes.HANDLE
            k32.K32GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD]
            k32.K32GetProcessMemoryInfo.restype = wintypes.BOOL
            h_proc = k32.GetCurrentProcess()
            if k32.K32GetProcessMemoryInfo(h_proc, ctypes.byref(counters), counters.cb):
                rss_mb = round(counters.WorkingSetSize / (1024 * 1024), 1)
                private_mb = round(counters.PrivateUsage / (1024 * 1024), 1)
        else:
            import resource
            rss_mb = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0, 1)
    except Exception:
        pass
    return {
        "rss_mb": rss_mb,
        "private_mb": private_mb,
        "active_threads": threading.active_count(),
        "pid": os.getpid(),
    }


def setup_backend_logging() -> logging.Logger:
    """Configure non-blocking rotating file logging & native crash handlers (idempotent)."""
    global _initialized, _crash_file_handle, _log_queue_listener
    logger = logging.getLogger("rehydrate")
    if _initialized:
        return logger
    _initialized = True

    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    logger.setLevel(logging.INFO)
    logger.propagate = False

    fmt = logging.Formatter(
        "%(asctime)s [%(levelname)s] [%(name)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    downstream_handlers: List[logging.Handler] = []
    try:
        file_handler = RotatingFileHandler(
            str(BACKEND_LOG_PATH),
            maxBytes=5 * 1024 * 1024,
            backupCount=5,
            encoding="utf-8",
        )
        file_handler.setLevel(logging.INFO)
        file_handler.setFormatter(fmt)
        downstream_handlers.append(file_handler)
    except Exception as e:
        print(f"[Diagnostics] Failed to initialize rotating log file: {e}", flush=True)

    stream_h = logging.StreamHandler(sys.stdout)
    # Only surface ERROR+ to IDE/ConPTY stdout (all INFO/WARNING diagnostics persist in backend.log)
    # so overnight polling/warning bursts never flood the IDE terminal buffer.
    stream_h.setLevel(logging.ERROR)
    stream_h.setFormatter(fmt)
    downstream_handlers.append(stream_h)

    # Offload blocking Windows file/stdout log writes onto a dedicated QueueListener thread
    # so logging.emit() never stalls the FastAPI asyncio event loop.
    log_q: queue.SimpleQueue = queue.SimpleQueue()
    queue_handler = QueueHandler(log_q)
    queue_handler.setLevel(logging.INFO)
    logger.addHandler(queue_handler)

    # Forward uvicorn error/fastapi logs through the same non-blocking queue
    for uv_name in ("uvicorn.error", "fastapi"):
        uv_log = logging.getLogger(uv_name)
        if not any(isinstance(h, QueueHandler) for h in uv_log.handlers):
            uv_log.addHandler(queue_handler)

    _log_queue_listener = QueueListener(log_q, *downstream_handlers, respect_handler_level=True)
    _log_queue_listener.start()

    def _on_backend_atexit():
        try:
            mem_exit = get_process_memory_mb()
            uptime_s = round(time.time() - _start_time, 1)
            logger.info(
                "Backend process exiting (pid=%s, uptime=%.1fs, rss=%.1fMB, private=%.1fMB, reqs=%d, stalls=%d, 5xx=%d)",
                mem_exit["pid"],
                uptime_s,
                mem_exit["rss_mb"],
                mem_exit["private_mb"],
                _metrics_summary["total_requests"],
                _metrics_summary["loop_stall_count"],
                _metrics_summary["error_5xx_count"],
            )
        except Exception:
            pass
        for lst in (*_uvicorn_queue_listeners, _log_queue_listener):
            try:
                if lst is not None:
                    lst.stop()
            except Exception:
                pass

    atexit.register(_on_backend_atexit)

    # Enable Python faulthandler for native segfaults / C++ crashes (OpenCV / ONNX / OpenVINO)
    try:
        _crash_file_handle = open(CRASH_LOG_PATH, "a", encoding="utf-8", buffering=1)
        faulthandler.enable(file=_crash_file_handle, all_threads=True)
    except Exception:
        pass

    # Capture uncaught main-thread exceptions
    orig_excepthook = sys.excepthook

    def _logged_excepthook(exc_type, exc_value, exc_tb):
        tb_str = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
        logger.critical("UNCAUGHT EXCEPTION:\n%s", tb_str)
        record_error("uncaught_exception", str(exc_value), tb_str[:1200])
        orig_excepthook(exc_type, exc_value, exc_tb)

    sys.excepthook = _logged_excepthook

    # Capture uncaught background thread exceptions
    if hasattr(threading, "excepthook"):
        orig_thread_hook = threading.excepthook

        def _logged_thread_excepthook(args):
            tb_str = "".join(traceback.format_exception(args.exc_type, args.exc_value, args.exc_traceback))
            logger.error("UNCAUGHT THREAD EXCEPTION in %s:\n%s", getattr(args.thread, "name", "?"), tb_str)
            record_error("thread_exception", f"{getattr(args.thread, 'name', '?')}: {args.exc_value}", tb_str[:1200])
            orig_thread_hook(args)

        threading.excepthook = _logged_thread_excepthook

    mem = get_process_memory_mb()
    logger.info(
        "Backend diagnostics initialized (pid=%s, rss=%.1fMB, private=%.1fMB, log=%s)",
        mem["pid"], mem["rss_mb"], mem["private_mb"], BACKEND_LOG_PATH,
    )
    return logger


def offload_uvicorn_loggers_to_queue() -> None:
    """
    Moves Uvicorn's synchronous StreamHandlers (`uvicorn`, `uvicorn.error`, `uvicorn.access`)
    onto per-logger background `QueueListener` threads after `uvicorn.Config.configure_logging()` runs.
    Keeping each logger's handlers isolated (and preserving `record.args` via `_PassthroughQueueHandler`)
    prevents `uvicorn.access`'s `AccessFormatter` from ever receiving `uvicorn.error` records or `args=None`.
    """
    global _uvicorn_queue_listeners
    if _uvicorn_queue_listeners:
        return
    try:
        for lname in ("uvicorn.access", "uvicorn.error", "uvicorn"):
            lg = logging.getLogger(lname)
            sync_handlers = [
                h for h in list(lg.handlers)
                if isinstance(h, logging.StreamHandler) and not isinstance(h, QueueHandler)
            ]
            if not sync_handlers:
                continue
            uv_q: queue.SimpleQueue = queue.SimpleQueue()
            uv_qh = _PassthroughQueueHandler(uv_q)
            uv_qh.setLevel(logging.DEBUG)
            for h in sync_handlers:
                lg.removeHandler(h)
            if not any(isinstance(h, QueueHandler) for h in lg.handlers):
                lg.addHandler(uv_qh)
            listener = QueueListener(uv_q, *sync_handlers, respect_handler_level=True)
            listener.start()
            _uvicorn_queue_listeners.append(listener)
    except Exception:
        pass


def install_asyncio_exception_handler(loop: Optional[asyncio.AbstractEventLoop] = None) -> None:
    """Attach an exception handler to the running asyncio event loop."""
    logger = logging.getLogger("rehydrate")
    try:
        lp = loop or asyncio.get_running_loop()
    except RuntimeError:
        return

    def _handler(_loop, context: Dict[str, Any]):
        msg = context.get("message") or "Asyncio loop exception"
        exc = context.get("exception")
        # Ignore benign Windows Proactor transient socket reset/abort noise when clients close sockets early
        err_text = str(exc or msg)
        if (
            isinstance(exc, ConnectionResetError)
            or getattr(exc, "winerror", None) in (64, 1236, 10053, 10054)
            or "WinError 10054" in err_text
            or "WinError 64" in err_text
            or "WinError 1236" in err_text
            or "WinError 10053" in err_text
        ):
            return
        tb = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__)) if exc else ""
        logger.error("ASYNCIO EXCEPTION: %s\n%s", msg, tb)
        record_error("asyncio_exception", f"{msg}: {exc}" if exc else msg, tb[:1200])

    lp.set_exception_handler(_handler)


def record_error(source: str, message: str, detail: str = "") -> None:
    _recent_errors.appendleft({
        "ts": datetime.now().isoformat(),
        "source": source,
        "message": str(message)[:400],
        "detail": str(detail)[:800],
    })


def _normalize_route_key(method: str, path: str) -> str:
    """Group dynamic IDs so per-route storm stats stay compact & bounded."""
    parts = [p for p in (path or "/").split("/") if p]
    norm = []
    for p in parts:
        if p.startswith("proj_") or p.startswith("frame_") or (len(p) >= 16 and any(c.isdigit() for c in p)):
            norm.append("{id}")
        else:
            norm.append(p)
    return f"{method} /{'/'.join(norm)}"


def _capture_thread_stack_summary(thread_id: int) -> List[str]:
    """Capture compact app-relevant stack frames for the given thread ID without blocking it."""
    try:
        frame = sys._current_frames().get(thread_id)
        if frame is None:
            return []
        extracted = traceback.extract_stack(frame, limit=24)
        summary: List[str] = []
        for fs in extracted:
            fname = fs.filename.replace("\\", "/")
            # Shorten path for readability
            marker = "/server/"
            idx = fname.lower().rfind(marker)
            short_f = fname[idx + 1:] if idx >= 0 else os.path.basename(fname)
            summary.append(f"{short_f}:{fs.lineno} ({fs.name})")
        # Prefer the deepest 10 frames where blocking actually happens
        return summary[-10:]
    except Exception:
        return []


def _start_stall_sampler_thread() -> None:
    """
    OS daemon thread that monitors `_loop_heartbeat_monotonic` independently of asyncio.
    Whenever the event loop is frozen >= 350ms, captures the EXACT live Python stack trace
    of the event-loop thread so synchronous blockers are immediately attributed to file:line.
    """
    global _stall_sampler_started
    if _stall_sampler_started:
        return
    _stall_sampler_started = True

    def _sampler():
        global _latest_stall_stack
        last_captured_beat = 0.0
        while True:
            time.sleep(0.20)
            hb = _loop_heartbeat_monotonic
            tid = _event_loop_thread_id
            if hb <= 0.0 or tid is None:
                continue
            blocked_ms = (time.monotonic() - hb) * 1000.0
            if blocked_ms >= 350.0 and hb != last_captured_beat:
                last_captured_beat = hb
                stack_frames = _capture_thread_stack_summary(tid)
                with _stall_stack_lock:
                    _latest_stall_stack = {
                        "captured_at": datetime.now().isoformat(),
                        "blocked_ms_at_sample": round(blocked_ms, 1),
                        "frames": stack_frames,
                    }

    t = threading.Thread(target=_sampler, name="EventLoopStallSampler", daemon=True)
    t.start()


def register_inflight(method: str, path: str, query: str = "") -> str:
    req_id = uuid.uuid4().hex[:10]
    now_m = time.monotonic()
    route_key = _normalize_route_key(method, path)
    storm_alert: Optional[Dict[str, Any]] = None

    with _inflight_lock:
        _inflight_requests[req_id] = {
            "id": req_id,
            "method": method,
            "path": path,
            "route_key": route_key,
            "query": query[:120],
            "started_at": now_m,
            "started_iso": datetime.now().isoformat(),
        }
        st = _route_stats.get(route_key)
        if st is None:
            if len(_route_stats) < 256:
                st = {"route": route_key, "count": 0, "slow_count": 0, "max_ms": 0.0, "last_ms": 0.0}
                _route_stats[route_key] = st
        if st is not None:
            st["count"] += 1

        # Request-storm detection (ignore streams & static frame thumbnail/image gallery fetches)
        is_stream_or_asset = (
            "/stream" in path
            or "/live-stream" in path
            or "/ws" in path
            or path.endswith("/thumbnail")
            or path.endswith("/image")
        )
        if not is_stream_or_asset:
            exact_key = f"{method} {path}"
            dq = _route_window_ts.get(exact_key)
            if dq is None:
                if len(_route_window_ts) >= 256:
                    _route_window_ts.clear()
                dq = collections.deque(maxlen=64)
                _route_window_ts[exact_key] = dq
            dq.append(now_m)
            while dq and (now_m - dq[0]) > 5.0:
                dq.popleft()
            concurrent_same = sum(
                1 for item in _inflight_requests.values()
                if item.get("method") == method and item.get("path") == path
            )
            # Trigger storm alert when >=12 hits in 5s OR >=4 simultaneous in-flight requests to the exact same path
            if len(dq) >= 12 or concurrent_same >= 4:
                last_log = _route_storm_last_logged.get(exact_key, 0.0)
                if (now_m - last_log) >= 10.0:
                    _route_storm_last_logged[exact_key] = now_m
                    _metrics_summary["request_storm_count"] += 1
                    storm_alert = {
                        "ts": datetime.now().isoformat(),
                        "route": route_key,
                        "path": exact_key,
                        "hits_5s": len(dq),
                        "concurrent_inflight": concurrent_same,
                    }
                    _recent_request_storms.appendleft(storm_alert)

    _metrics_summary["total_requests"] += 1
    if storm_alert is not None:
        logging.getLogger("rehydrate").warning(
            "REQUEST STORM DETECTED: %s (%d reqs/5s, %d concurrent in-flight) — possible React useEffect fetch loop or client retry flood",
            storm_alert["route"],
            storm_alert["hits_5s"],
            storm_alert["concurrent_inflight"],
        )
    return req_id


def finish_inflight(req_id: str, status_code: int, duration_ms: float, error_msg: str = "") -> None:
    with _inflight_lock:
        info = _inflight_requests.pop(req_id, None)
        if info is not None:
            rk = info.get("route_key")
            st = _route_stats.get(rk) if rk else None
            if st is not None:
                st["last_ms"] = round(duration_ms, 1)
                if duration_ms > st["max_ms"]:
                    st["max_ms"] = round(duration_ms, 1)
                if duration_ms >= 750.0:
                    st["slow_count"] += 1
    path = info["path"] if info else "?"
    method = info["method"] if info else "?"
    logger = logging.getLogger("rehydrate")

    if status_code >= 500 or error_msg:
        _metrics_summary["error_5xx_count"] += 1
        rec = {
            "ts": datetime.now().isoformat(),
            "method": method,
            "path": path,
            "status_code": status_code,
            "duration_ms": round(duration_ms, 1),
            "error": error_msg[:400],
        }
        _recent_errors.appendleft({"source": "http_5xx", "message": f"{method} {path} -> {status_code} ({duration_ms:.0f}ms)", "detail": error_msg[:400], "ts": rec["ts"]})
        logger.error("HTTP %s %s -> %s in %.1fms %s", method, path, status_code, duration_ms, error_msg)

    # Ignore long-lived MJPEG video stream endpoint for slow-request alerts
    is_stream = "/stream" in path or "/live-stream" in path or "/ws" in path
    if not is_stream and duration_ms >= 750.0:
        _metrics_summary["slow_request_count"] += 1
        _recent_slow_requests.appendleft({
            "ts": datetime.now().isoformat(),
            "method": method,
            "path": path,
            "query": (info or {}).get("query", ""),
            "status_code": status_code,
            "duration_ms": round(duration_ms, 1),
        })
        logger.warning("SLOW REQUEST: %s %s -> %s in %.1fms", method, path, status_code, duration_ms)


def snapshot_inflight_requests() -> List[Dict[str, Any]]:
    now = time.monotonic()
    with _inflight_lock:
        out = []
        for item in _inflight_requests.values():
            out.append({
                "id": item["id"],
                "method": item["method"],
                "path": item["path"],
                "query": item["query"],
                "elapsed_ms": round((now - item["started_at"]) * 1000.0, 1),
            })
        return sorted(out, key=lambda x: -x["elapsed_ms"])


async def event_loop_watchdog_loop(interval_s: float = 0.5, warn_lag_ms: float = 250.0) -> None:
    """
    Continuously measures real asyncio event-loop scheduling lag AND feeds an independent
    OS daemon sampler thread so any synchronous blocker is attributed to its exact `file:line`.
    """
    global _event_loop_thread_id, _loop_heartbeat_monotonic, _latest_stall_stack
    global _baseline_private_mb, _peak_private_mb

    logger = logging.getLogger("rehydrate")
    install_asyncio_exception_handler()
    _event_loop_thread_id = threading.get_ident()
    _loop_heartbeat_monotonic = time.monotonic()
    _start_stall_sampler_thread()

    last_mem_log_ts = time.monotonic()
    mem_growth_warned = False

    while True:
        t0 = time.monotonic()
        _loop_heartbeat_monotonic = t0
        try:
            await asyncio.sleep(interval_s)
        except asyncio.CancelledError:
            break
        now_m = time.monotonic()
        _loop_heartbeat_monotonic = now_m
        elapsed_ms = (now_m - t0) * 1000.0
        lag_ms = max(0.0, elapsed_ms - (interval_s * 1000.0))
        _metrics_summary["last_loop_lag_ms"] = round(lag_ms, 1)
        if lag_ms > _metrics_summary["max_loop_lag_ms"]:
            _metrics_summary["max_loop_lag_ms"] = round(lag_ms, 1)

        if lag_ms >= warn_lag_ms:
            _metrics_summary["loop_stall_count"] += 1
            now_iso = datetime.now().isoformat()
            _metrics_summary["last_stall_at"] = now_iso
            mem = get_process_memory_mb()
            if mem["private_mb"] > _peak_private_mb:
                _peak_private_mb = mem["private_mb"]
            inflight = snapshot_inflight_requests()[:8]
            with _stall_stack_lock:
                sampled_stack = _latest_stall_stack
                _latest_stall_stack = None
            stack_frames = (sampled_stack or {}).get("frames") or []
            stall_rec = {
                "ts": now_iso,
                "lag_ms": round(lag_ms, 1),
                "rss_mb": mem["rss_mb"],
                "private_mb": mem["private_mb"],
                "threads": mem["active_threads"],
                "inflight": inflight,
                "blocked_stack": stack_frames,
            }
            _recent_loop_stalls.appendleft(stall_rec)
            inflight_str = ", ".join(f"{r['method']} {r['path']} ({r['elapsed_ms']:.0f}ms)" for r in inflight) or "none (background task)"
            stack_str = " -> ".join(stack_frames[-5:]) if stack_frames else "unattributed (<350ms)"
            level = logging.ERROR if lag_ms >= 1000.0 else logging.WARNING
            logger.log(
                level,
                "EVENT LOOP STALL: %.1fms lag | rss=%.1fMB private=%.1fMB threads=%d | inflight=[%s] | stack=[%s]",
                lag_ms, mem["rss_mb"], mem["private_mb"], mem["active_threads"], inflight_str, stack_str,
            )

        # Capture post-warmup memory baseline after 30s uptime
        uptime_s = time.time() - _start_time
        if _baseline_private_mb is None and uptime_s >= 30.0:
            m_b = get_process_memory_mb()
            _baseline_private_mb = m_b["private_mb"]
            _peak_private_mb = max(_peak_private_mb, _baseline_private_mb)

        # Periodic 5-minute health heartbeat to backend.log (and warning if private memory grows >500MB or >1.8GB)
        if now_m - last_mem_log_ts >= 300.0:
            last_mem_log_ts = now_m
            mem = get_process_memory_mb()
            if mem["private_mb"] > _peak_private_mb:
                _peak_private_mb = mem["private_mb"]
            delta_mb = round(mem["private_mb"] - (_baseline_private_mb or mem["private_mb"]), 1)
            growth_per_hr = round(delta_mb / max(uptime_s / 3600.0, 1.0 / 60.0), 1)
            lvl = logging.WARNING if (mem["private_mb"] >= 1800.0 or delta_mb >= 500.0) else logging.INFO
            logger.log(
                lvl,
                "HEALTH HEARTBEAT: uptime=%.0fs rss=%.1fMB private=%.1fMB (delta=%+.1fMB, %.1fMB/hr) threads=%d reqs=%d stalls=%d storms=%d 5xx=%d",
                uptime_s,
                mem["rss_mb"],
                mem["private_mb"],
                delta_mb,
                growth_per_hr,
                mem["active_threads"],
                _metrics_summary["total_requests"],
                _metrics_summary["loop_stall_count"],
                _metrics_summary["request_storm_count"],
                _metrics_summary["error_5xx_count"],
            )
            if delta_mb >= 500.0 and not mem_growth_warned:
                mem_growth_warned = True
                record_error("memory_growth_alert", f"Private memory grew +{delta_mb:.1f}MB above baseline ({_baseline_private_mb:.1f}MB -> {mem['private_mb']:.1f}MB)")

            # Proactive overnight memory ceiling guard: run GC >= 1.2GB and trim rebuildable
            # OCR/thumbnail/inspect caches >= 1.6GB so private commit never climbs toward OOM.
            if mem["private_mb"] >= 1200.0:
                def _reclaim_memory(aggressive: bool) -> Dict[str, Any]:
                    import gc as _gc
                    trimmed: Dict[str, Any] = {}
                    if aggressive:
                        try:
                            import ocr_engine as _oe
                            if hasattr(_oe, "trim_ocr_memory_caches"):
                                trimmed["ocr"] = _oe.trim_ocr_memory_caches()
                        except Exception:
                            pass
                        try:
                            from routers import frames_document as _fd
                            if hasattr(_fd, "clear_ocr_inspect_cache"):
                                _fd.clear_ocr_inspect_cache()
                            if hasattr(_fd, "_get_cached_thumbnail_bytes") and hasattr(_fd._get_cached_thumbnail_bytes, "cache_clear"):
                                _fd._get_cached_thumbnail_bytes.cache_clear()
                                trimmed["thumbnails"] = True
                        except Exception:
                            pass
                        try:
                            from services import accuracy_verifier as _av
                            if hasattr(_av, "_SYNTAX_TOKEN_CACHE"):
                                _av._SYNTAX_TOKEN_CACHE.clear()
                                trimmed["syntax_tokens"] = True
                        except Exception:
                            pass
                    _gc.collect()
                    after_m = get_process_memory_mb()
                    return {"after": after_m, "trimmed": trimmed}

                try:
                    aggressive_trim = mem["private_mb"] >= 1600.0
                    rec_out = await asyncio.to_thread(_reclaim_memory, aggressive_trim)
                    after_priv = rec_out["after"]["private_mb"]
                    if aggressive_trim or (mem["private_mb"] - after_priv) >= 20.0:
                        logger.info(
                            "MEMORY GUARD RECLAIM (aggressive=%s): private %.1fMB -> %.1fMB (%+.1fMB) trimmed=%s",
                            aggressive_trim,
                            mem["private_mb"],
                            after_priv,
                            after_priv - mem["private_mb"],
                            rec_out["trimmed"],
                        )
                except Exception:
                    pass


def get_runtime_diagnostics_snapshot() -> Dict[str, Any]:
    mem = get_process_memory_mb()
    uptime_s = round(time.time() - _start_time, 1)
    base_mb = _baseline_private_mb if _baseline_private_mb is not None else mem["private_mb"]
    delta_mb = round(mem["private_mb"] - base_mb, 1)
    growth_per_hr = round(delta_mb / max(uptime_s / 3600.0, 1.0 / 60.0), 1)
    with _inflight_lock:
        top_routes = sorted(
            _route_stats.values(),
            key=lambda x: (-x["slow_count"], -x["count"]),
        )[:15]
    proactor_stats: Dict[str, Any] = {}
    try:
        from services.windows_proactor_resilience import get_proactor_guard_stats
        proactor_stats = get_proactor_guard_stats()
    except Exception:
        pass
    return {
        "status": "ok",
        "uptime_seconds": uptime_s,
        "log_file": str(BACKEND_LOG_PATH),
        "crash_log_file": str(CRASH_LOG_PATH),
        "proactor_guard": proactor_stats,
        "process": {
            **mem,
            "baseline_private_mb": round(base_mb, 1),
            "peak_private_mb": round(max(_peak_private_mb, mem["private_mb"]), 1),
            "private_delta_mb": delta_mb,
            "private_growth_mb_per_hour": growth_per_hr,
        },
        "summary": dict(_metrics_summary),
        "top_routes": top_routes,
        "inflight_requests": snapshot_inflight_requests(),
        "recent_request_storms": list(_recent_request_storms)[:20],
        "recent_loop_stalls": list(_recent_loop_stalls)[:25],
        "recent_slow_requests": list(_recent_slow_requests)[:25],
        "recent_errors": list(_recent_errors)[:25],
    }
