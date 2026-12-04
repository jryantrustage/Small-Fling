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
import collections
import faulthandler
import logging
import os
import sys
import threading
import time
import traceback
import uuid
from datetime import datetime
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any, Deque, Dict, List, Optional

SERVER_DIR = Path(__file__).resolve().parent.parent
LOGS_DIR = SERVER_DIR / "storage" / "logs"
BACKEND_LOG_PATH = LOGS_DIR / "backend.log"
CRASH_LOG_PATH = LOGS_DIR / "backend_crash.log"

_initialized = False
_crash_file_handle = None
_start_time = time.time()

# In-memory bounded diagnostic ring buffers (never grow unbounded)
_inflight_lock = threading.Lock()
_inflight_requests: Dict[str, Dict[str, Any]] = {}
_recent_slow_requests: Deque[Dict[str, Any]] = collections.deque(maxlen=60)
_recent_errors: Deque[Dict[str, Any]] = collections.deque(maxlen=60)
_recent_loop_stalls: Deque[Dict[str, Any]] = collections.deque(maxlen=60)
_metrics_summary: Dict[str, Any] = {
    "total_requests": 0,
    "error_5xx_count": 0,
    "slow_request_count": 0,
    "loop_stall_count": 0,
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
    """Configure persistent rotating file logging & native crash handlers (idempotent)."""
    global _initialized, _crash_file_handle
    logger = logging.getLogger("matrix_capture")
    if _initialized:
        return logger
    _initialized = True

    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    logger.setLevel(logging.INFO)

    fmt = logging.Formatter(
        "%(asctime)s [%(levelname)s] [%(name)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    try:
        file_handler = RotatingFileHandler(
            str(BACKEND_LOG_PATH),
            maxBytes=5 * 1024 * 1024,
            backupCount=5,
            encoding="utf-8",
        )
        file_handler.setLevel(logging.INFO)
        file_handler.setFormatter(fmt)
        logger.addHandler(file_handler)

        # Also forward uvicorn error/access warnings into backend.log
        for uv_name in ("uvicorn.error", "fastapi"):
            uv_log = logging.getLogger(uv_name)
            uv_log.addHandler(file_handler)
    except Exception as e:
        print(f"[Diagnostics] Failed to initialize rotating log file: {e}", flush=True)

    if not any(isinstance(h, logging.StreamHandler) and not isinstance(h, RotatingFileHandler) for h in logger.handlers):
        stream_h = logging.StreamHandler(sys.stdout)
        stream_h.setLevel(logging.WARNING)
        stream_h.setFormatter(fmt)
        logger.addHandler(stream_h)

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


def install_asyncio_exception_handler(loop: Optional[asyncio.AbstractEventLoop] = None) -> None:
    """Attach an exception handler to the running asyncio event loop."""
    logger = logging.getLogger("matrix_capture")
    try:
        lp = loop or asyncio.get_running_loop()
    except RuntimeError:
        return

    def _handler(_loop, context: Dict[str, Any]):
        msg = context.get("message") or "Asyncio loop exception"
        exc = context.get("exception")
        # Ignore benign Windows Proactor socket reset noise when clients close sockets early
        if isinstance(exc, ConnectionResetError) or "WinError 10054" in str(exc or msg):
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


def register_inflight(method: str, path: str, query: str = "") -> str:
    req_id = uuid.uuid4().hex[:10]
    with _inflight_lock:
        _inflight_requests[req_id] = {
            "id": req_id,
            "method": method,
            "path": path,
            "query": query[:120],
            "started_at": time.monotonic(),
            "started_iso": datetime.now().isoformat(),
        }
    _metrics_summary["total_requests"] += 1
    return req_id


def finish_inflight(req_id: str, status_code: int, duration_ms: float, error_msg: str = "") -> None:
    with _inflight_lock:
        info = _inflight_requests.pop(req_id, None)
    path = info["path"] if info else "?"
    method = info["method"] if info else "?"
    logger = logging.getLogger("matrix_capture")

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


async def event_loop_watchdog_loop(interval_s: float = 1.0, warn_lag_ms: float = 250.0) -> None:
    """
    Continuously measures real asyncio event-loop scheduling lag.
    Whenever synchronous CPU/disk work blocks the loop, immediately logs the exact
    stall duration, in-flight requests, memory footprint, and thread count.
    """
    logger = logging.getLogger("matrix_capture")
    install_asyncio_exception_handler()
    last_mem_log_ts = time.monotonic()

    while True:
        t0 = time.monotonic()
        try:
            await asyncio.sleep(interval_s)
        except asyncio.CancelledError:
            break
        elapsed_ms = (time.monotonic() - t0) * 1000.0
        lag_ms = max(0.0, elapsed_ms - (interval_s * 1000.0))
        _metrics_summary["last_loop_lag_ms"] = round(lag_ms, 1)
        if lag_ms > _metrics_summary["max_loop_lag_ms"]:
            _metrics_summary["max_loop_lag_ms"] = round(lag_ms, 1)

        if lag_ms >= warn_lag_ms:
            _metrics_summary["loop_stall_count"] += 1
            now_iso = datetime.now().isoformat()
            _metrics_summary["last_stall_at"] = now_iso
            mem = get_process_memory_mb()
            inflight = snapshot_inflight_requests()[:8]
            stall_rec = {
                "ts": now_iso,
                "lag_ms": round(lag_ms, 1),
                "rss_mb": mem["rss_mb"],
                "private_mb": mem["private_mb"],
                "threads": mem["active_threads"],
                "inflight": inflight,
            }
            _recent_loop_stalls.appendleft(stall_rec)
            inflight_str = ", ".join(f"{r['method']} {r['path']} ({r['elapsed_ms']:.0f}ms)" for r in inflight) or "none (background task)"
            level = logging.ERROR if lag_ms >= 1000.0 else logging.WARNING
            logger.log(
                level,
                "EVENT LOOP STALL: %.1fms lag | rss=%.1fMB private=%.1fMB threads=%d | inflight=[%s]",
                lag_ms, mem["rss_mb"], mem["private_mb"], mem["active_threads"], inflight_str,
            )

        # Periodic 5-minute health heartbeat to backend.log (and warning if private memory > 1.8 GB)
        now_m = time.monotonic()
        if now_m - last_mem_log_ts >= 300.0:
            last_mem_log_ts = now_m
            mem = get_process_memory_mb()
            lvl = logging.WARNING if mem["private_mb"] >= 1800.0 else logging.INFO
            logger.log(
                lvl,
                "HEALTH HEARTBEAT: uptime=%.0fs rss=%.1fMB private=%.1fMB threads=%d reqs=%d stalls=%d 5xx=%d",
                time.time() - _start_time,
                mem["rss_mb"],
                mem["private_mb"],
                mem["active_threads"],
                _metrics_summary["total_requests"],
                _metrics_summary["loop_stall_count"],
                _metrics_summary["error_5xx_count"],
            )


def get_runtime_diagnostics_snapshot() -> Dict[str, Any]:
    mem = get_process_memory_mb()
    return {
        "status": "ok",
        "uptime_seconds": round(time.time() - _start_time, 1),
        "log_file": str(BACKEND_LOG_PATH),
        "crash_log_file": str(CRASH_LOG_PATH),
        "process": mem,
        "summary": dict(_metrics_summary),
        "inflight_requests": snapshot_inflight_requests(),
        "recent_loop_stalls": list(_recent_loop_stalls)[:25],
        "recent_slow_requests": list(_recent_slow_requests)[:25],
        "recent_errors": list(_recent_errors)[:25],
    }
