"""
Persistent Structured DAG Trace Logger
======================================
Writes structured JSONL + human-readable trace entries to `server/storage/logs/dag_trace.log`
(and forwards warnings/errors to `matrix_capture` logger) so every window framing check,
maximize/reposition click attempt, FrameAcquire duplicate-capture guard decision, Node 4
orphan purge, Node T recovery step, and loop state transition is permanently auditable.
"""

from __future__ import annotations

import atexit
import json
import logging
from logging.handlers import QueueHandler, QueueListener, RotatingFileHandler
import os
import queue
import threading
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

_BASE_DIR = Path(__file__).resolve().parent.parent
_LOG_DIR = _BASE_DIR / "storage" / "logs"
DAG_TRACE_LOG_PATH = _LOG_DIR / "dag_trace.log"

_lock = threading.Lock()
_trace_logger: Optional[logging.Logger] = None
_trace_listener: Optional[QueueListener] = None


def _ensure_logger() -> logging.Logger:
    global _trace_logger, _trace_listener
    if _trace_logger is not None:
        return _trace_logger
    with _lock:
        if _trace_logger is not None:
            return _trace_logger
        _LOG_DIR.mkdir(parents=True, exist_ok=True)
        lg = logging.getLogger("matrix_capture.dag_trace")
        lg.setLevel(logging.INFO)
        lg.propagate = False
        if not lg.handlers:
            file_handler = RotatingFileHandler(
                str(DAG_TRACE_LOG_PATH),
                maxBytes=10 * 1024 * 1024,
                backupCount=3,
                encoding="utf-8",
            )
            file_handler.setFormatter(logging.Formatter("%(message)s"))
            log_q: queue.Queue = queue.Queue(maxsize=4096)
            q_handler = QueueHandler(log_q)
            lg.addHandler(q_handler)
            listener = QueueListener(log_q, file_handler, respect_handler_level=True)
            listener.start()
            _trace_listener = listener
            atexit.register(lambda: listener.stop())
        _trace_logger = lg
        return lg


def _json_safe(obj: Any) -> Any:
    if isinstance(obj, (bytes, bytearray)):
        return f"<bytes:{len(obj)}>"
    if isinstance(obj, Path):
        return str(obj)
    if isinstance(obj, dict):
        return {str(k): _json_safe(v) for k, v in obj.items() if k != "snapshot_bytes"}
    if isinstance(obj, (list, tuple)):
        return [_json_safe(v) for v in obj]
    if isinstance(obj, (str, int, float, bool)) or obj is None:
        return obj
    return str(obj)


def trace_dag_event(
    event: str,
    node_id: str = "",
    level: str = "INFO",
    message: str = "",
    **fields: Any,
) -> Dict[str, Any]:
    """
    Appends one structured JSONL trace record to `server/storage/logs/dag_trace.log`.
    Never raises — safe to call from any hot path or error handler.
    """
    now_iso = datetime.now().isoformat(timespec="milliseconds")
    lvl = str(level or "INFO").upper()
    record: Dict[str, Any] = {
        "ts": now_iso,
        "level": lvl,
        "event": str(event),
        "node_id": str(node_id or ""),
        "message": str(message or ""),
        "pid": os.getpid(),
    }
    if fields:
        record["data"] = _json_safe(fields)

    try:
        lg = _ensure_logger()
        line = json.dumps(record, ensure_ascii=False)
        lg.info(line)
    except Exception:
        pass

    # Mirror high-signal events (WARN/ERROR or maximize/duplicate blocks) into main backend.log
    try:
        if lvl in ("WARN", "WARNING", "ERROR") or event in (
            "WINDOW_MAXIMIZE_START",
            "WINDOW_MAXIMIZE_RESULT",
            "CAPTURE_DUPLICATE_BLOCKED",
            "FRAME_ACQUIRE_ABORTED",
            "NODE4_ORPHAN_PURGED",
        ):
            main_lg = logging.getLogger("matrix_capture")
            summary = f"[DAG_TRACE:{event}]"
            if node_id:
                summary += f" [{node_id}]"
            if message:
                summary += f" {message}"
            if fields:
                compact = json.dumps(_json_safe(fields), ensure_ascii=False)
                if len(compact) > 400:
                    compact = compact[:400] + "..."
                summary += f" | {compact}"
            if lvl == "ERROR":
                main_lg.error(summary)
            elif lvl in ("WARN", "WARNING"):
                main_lg.warning(summary)
            else:
                main_lg.info(summary)
    except Exception:
        pass

    return record


def read_recent_dag_trace(
    limit: int = 120,
    event_filter: Optional[str] = None,
    node_filter: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Reads up to `limit` most recent trace entries from `dag_trace.log`."""
    if not DAG_TRACE_LOG_PATH.exists():
        return []
    try:
        raw_lines = DAG_TRACE_LOG_PATH.read_text(encoding="utf-8", errors="replace").splitlines()
    except Exception:
        return []

    ev_f = (event_filter or "").strip().lower()
    nd_f = (node_filter or "").strip().lower()
    out: List[Dict[str, Any]] = []
    for ln in reversed(raw_lines):
        if not ln.strip():
            continue
        try:
            rec = json.loads(ln)
        except Exception:
            continue
        if ev_f and ev_f not in str(rec.get("event", "")).lower():
            continue
        if nd_f and nd_f != str(rec.get("node_id", "")).lower():
            continue
        out.append(rec)
        if len(out) >= max(1, min(int(limit or 120), 1000)):
            break
    out.reverse()
    return out
