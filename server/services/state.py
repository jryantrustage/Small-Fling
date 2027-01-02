import json
import math
import re
import sys
import time
import uuid
from datetime import datetime, date
from typing import Optional, Dict, Any, List
import numpy as np
from fastapi import WebSocket
from concurrent.futures import ThreadPoolExecutor

import config
import db
from ocr_engine import LocalGutterOCREngine, worker_detect_last_line, worker_verify_first_line, worker_detect_top_line, worker_detect_gutter_bounds
import asyncio
from contextlib import contextmanager
from pathlib import Path
from typing import Tuple

FRAMES_DIR = config.FRAMES_DIR
DOCUMENT_FILE = config.DOCUMENT_FILE
RECAPTURE_QUEUE_FILE = config.RECAPTURE_QUEUE_FILE

def _register_numpy_encoders():
    try:
        from fastapi.encoders import ENCODERS_BY_TYPE
        def _subclasses(cls):
            for s in cls.__subclasses__():
                yield s
                yield from _subclasses(s)
        for t in _subclasses(np.generic):
            if issubclass(t, np.bool_):
                ENCODERS_BY_TYPE[t] = bool
            elif issubclass(t, np.integer):
                ENCODERS_BY_TYPE[t] = int
            elif issubclass(t, np.floating):
                ENCODERS_BY_TYPE[t] = float
        ENCODERS_BY_TYPE[np.ndarray] = lambda x: x.tolist()
    except Exception as e:
        print(f"Note: error registering numpy encoders: {e}")

_register_numpy_encoders()

def sanitize_for_json(obj: Any) -> Any:
    if hasattr(obj, "_unwrap") and callable(getattr(obj, "_unwrap")):
        obj = obj._unwrap()
    if isinstance(obj, dict):
        # Snapshot dict items with retry so concurrent worker-thread mutations never raise
        # `RuntimeError: dictionary changed size during iteration` during JSON serialization.
        for _ in range(4):
            try:
                items = list(obj.items())
                return {str(k): sanitize_for_json(v) for k, v in items}
            except RuntimeError:
                time.sleep(0.001)
        out_d: Dict[str, Any] = {}
        for k in list(obj.keys()):
            try:
                out_d[str(k)] = sanitize_for_json(obj[k])
            except (KeyError, RuntimeError):
                continue
        return out_d
    elif isinstance(obj, (list, tuple, set, frozenset)):
        for _ in range(4):
            try:
                seq = list(obj)
                return [sanitize_for_json(v) for v in seq]
            except RuntimeError:
                time.sleep(0.001)
        return []
    elif isinstance(obj, (np.bool_, getattr(np, 'bool', np.bool_))):
        return bool(obj)
    elif isinstance(obj, np.integer):
        return int(obj)
    elif isinstance(obj, np.floating):
        val = float(obj)
        return val if math.isfinite(val) else None
    elif isinstance(obj, float):
        return obj if math.isfinite(obj) else None
    elif isinstance(obj, np.ndarray):
        return [sanitize_for_json(v) for v in obj.tolist()]
    elif isinstance(obj, Path):
        return str(obj)
    elif isinstance(obj, (datetime, date)):
        return obj.isoformat()
    elif isinstance(obj, (bytes, bytearray)):
        return obj.decode("utf-8", errors="replace")
    elif hasattr(obj, "model_dump") and callable(getattr(obj, "model_dump")):
        try:
            return sanitize_for_json(obj.model_dump())
        except Exception:
            pass
    elif hasattr(obj, "item") and callable(getattr(obj, "item")):
        try:
            return obj.item()
        except Exception:
            pass
    return obj

class NumpySafeJSONEncoder(json.JSONEncoder):
    def default(self, obj):
        if hasattr(obj, "_unwrap") and callable(getattr(obj, "_unwrap")):
            return obj._unwrap()
        if isinstance(obj, (np.bool_, getattr(np, 'bool', np.bool_))):
            return bool(obj)
        if isinstance(obj, np.integer):
            return int(obj)
        if isinstance(obj, np.floating):
            val = float(obj)
            return val if math.isfinite(val) else None
        if isinstance(obj, np.ndarray):
            return obj.tolist()
        if isinstance(obj, Path):
            return str(obj)
        if isinstance(obj, (datetime, date)):
            return obj.isoformat()
        if isinstance(obj, (set, frozenset)):
            return list(obj)
        if isinstance(obj, (bytes, bytearray)):
            return obj.decode("utf-8", errors="replace")
        if hasattr(obj, "model_dump") and callable(getattr(obj, "model_dump")):
            try:
                return obj.model_dump()
            except Exception:
                pass
        if hasattr(obj, "item") and callable(getattr(obj, "item")):
            try:
                return obj.item()
            except Exception:
                pass
        return super().default(obj)

def fast_json_dumps_safe(obj: Any) -> str:
    """
    Fast C-accelerated JSON serializer safe for worker-thread offloading (bypasses
    FastAPI's slow main-thread `jsonable_encoder` on multi-MB DAG/project payloads).
    Handles concurrent dict mutation retries and non-finite float sanitization.
    """
    if hasattr(obj, "_unwrap") and callable(getattr(obj, "_unwrap")):
        obj = obj._unwrap()
    last_err: Optional[Exception] = None
    for _ in range(3):
        try:
            return json.dumps(obj, cls=NumpySafeJSONEncoder, allow_nan=False, separators=(",", ":"))
        except RuntimeError as re_err:
            # Concurrent dict/list mutation while encoding in worker thread; retry briefly
            last_err = re_err
            time.sleep(0.002)
        except (ValueError, TypeError):
            return json.dumps(sanitize_for_json(obj), cls=NumpySafeJSONEncoder, allow_nan=False, separators=(",", ":"))
    try:
        return json.dumps(sanitize_for_json(obj), cls=NumpySafeJSONEncoder, allow_nan=False, separators=(",", ":"))
    except Exception:
        if last_err:
            raise last_err
        raise

_WS_DAG_STRIP_TOP_KEYS = frozenset({
    "catalog_meta",
})
_WS_DAG_STRIP_GROUP_KEYS = frozenset({
    "config_descriptors",
    "predetermined_parts",
})
_WS_DAG_STRIP_NODE_KEYS = frozenset({
    "predetermined_parts",
    "codescan_verification",
    "hierarchical_progress",
    "codescan_index",
    "config_descriptors",
    "logic_steps",
    "lines",
    "bounding_boxes",
    "line_position_verification",
    "extracted_text",
    "ocr_steering_guide",
    "detected_file_markers",
})


def build_ws_dag_snapshot(dag: Dict[str, Any]) -> Dict[str, Any]:
    """
    Produces a slimmed shallow copy of `dag_state` for WebSocket broadcasts by stripping
    multi-hundred-KB static/index blobs (served on demand via REST `/api/dag/status` and
    `/api/dag/catalog`) so WS frames stay well under asyncio's 64 KB transport high-water mark.
    """
    if hasattr(dag, "_unwrap") and callable(getattr(dag, "_unwrap")):
        dag = dag._unwrap()
    if not isinstance(dag, dict):
        return dag
    out: Dict[str, Any] = {}
    for k, v in list(dag.items()):
        if k in _WS_DAG_STRIP_TOP_KEYS:
            continue
        if k == "nodes" and isinstance(v, dict):
            slim_nodes: Dict[str, Any] = {}
            for nid, nv in list(v.items()):
                if isinstance(nv, dict):
                    slim_nodes[nid] = {
                        nk: nval
                        for nk, nval in list(nv.items())
                        if nk not in _WS_DAG_STRIP_NODE_KEYS
                    }
                else:
                    slim_nodes[nid] = nv
            out["nodes"] = slim_nodes
        elif k == "groups" and isinstance(v, dict):
            slim_groups: Dict[str, Any] = {}
            for gid, gv in list(v.items()):
                if isinstance(gv, dict):
                    slim_groups[gid] = {
                        gk: gval
                        for gk, gval in list(gv.items())
                        if gk not in _WS_DAG_STRIP_GROUP_KEYS
                    }
                else:
                    slim_groups[gid] = gv
            out["groups"] = slim_groups
        else:
            out[k] = v
    return out


class WebSocketManager:
    DEFAULT_SEND_TIMEOUT_S: float = 2.0

    def __init__(self, send_timeout_s: float = DEFAULT_SEND_TIMEOUT_S):
        self.active: List[WebSocket] = []
        self._ws_session: Dict[Any, str] = {}
        self._ws_lite: set = set()
        self.send_timeout_s: float = float(send_timeout_s)
        self.evicted_stalled_count: int = 0

    def _resolve_session_id(self, session_id: Optional[str] = None) -> str:
        try:
            from services.session_manager import get_current_session_id, sanitize_session_id
            return sanitize_session_id(session_id or get_current_session_id())
        except Exception:
            return session_id or "default"

    async def connect(self, ws: WebSocket, session_id: Optional[str] = None, lite: bool = False):
        await ws.accept()
        sid = self._resolve_session_id(session_id)
        if ws not in self.active:
            self.active.append(ws)
        self._ws_session[ws] = sid
        if lite:
            self._ws_lite.add(ws)
        else:
            self._ws_lite.discard(ws)
        try:
            from services.session_manager import session_manager
            ctx = session_manager.get_or_create_session(sid, touch=True)
            if ws not in ctx.ws_connections:
                ctx.ws_connections.append(ws)
        except Exception:
            pass

    def disconnect(self, ws: WebSocket):
        if ws in self.active:
            self.active.remove(ws)
        self._ws_lite.discard(ws)
        sid = self._ws_session.pop(ws, None)
        if sid:
            try:
                from services.session_manager import session_manager
                ctx = session_manager.get_session(sid)
                if ctx is not None and ws in ctx.ws_connections:
                    ctx.ws_connections.remove(ws)
            except Exception:
                pass

    def _abort_ws_transport(self, ws: Any) -> bool:
        """
        Force-aborts the underlying asyncio transport of a wedged/stalled WebSocket so
        Windows ProactorEventLoop cancels any stuck overlapped WSASend (`_write_fut`),
        unblocks `writable.wait()`, and closes the OS socket instead of leaking Closing/CloseWait.
        """
        for attr in ("_send", "_receive"):
            fn = getattr(ws, attr, None)
            proto = getattr(fn, "__self__", None)
            if proto is None:
                continue
            transport = getattr(proto, "transport", None)
            if transport is not None and hasattr(transport, "abort"):
                try:
                    transport.abort()
                    return True
                except Exception:
                    pass
        return False

    def _evict_and_abort(self, ws: Any, reason: str = "send failure") -> None:
        was_active = ws in self.active
        self.disconnect(ws)
        aborted = self._abort_ws_transport(ws)
        if was_active:
            self.evicted_stalled_count += 1
            print(
                f"[WebSocketManager] Evicted WebSocket client ({reason}, transport_aborted={aborted}; "
                f"remaining={len(self.active)})"
            )

    def _prepare_message(self, message: Any) -> Any:
        if isinstance(message, dict) and (isinstance(message.get("dag"), dict) or hasattr(message.get("dag"), "_unwrap")):
            slimmed = dict(message)
            slimmed["dag"] = build_ws_dag_snapshot(message["dag"])
            return slimmed
        return message

    async def _send_to_client(self, ws: WebSocket, payload: str) -> None:
        try:
            await asyncio.wait_for(ws.send_text(payload), timeout=self.send_timeout_s)
        except asyncio.TimeoutError:
            self._evict_and_abort(ws, reason=f"send_text timed out after {self.send_timeout_s:.1f}s")
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            self._evict_and_abort(ws, reason=f"send_text error: {type(exc).__name__}")

    async def broadcast(self, message: Any, session_id: Optional[str] = None, all_sessions: bool = False):
        if not self.active:
            return
        target_sid = "all" if all_sessions else self._resolve_session_id(session_id)
        if all_sessions:
            targets = list(self.active)
        else:
            targets = [
                ws for ws in list(self.active)
                if self._ws_session.get(ws, "default") == target_sid
            ]
        if not targets:
            return

        full_targets = [ws for ws in targets if ws not in self._ws_lite]
        lite_targets = [ws for ws in targets if ws in self._ws_lite]

        payload: Optional[str] = None
        if full_targets:
            try:
                if isinstance(message, str):
                    payload = message
                else:
                    prepared = self._prepare_message(message)
                    payload = await asyncio.to_thread(fast_json_dumps_safe, prepared)
            except Exception as e:
                print(f"[WebSocketManager] broadcast serialization error: {e}")
                full_targets = []

        lite_payload: Optional[str] = None
        if lite_targets:
            ev_type = ""
            if isinstance(message, dict):
                ev_type = str(message.get("type") or "")
            elif isinstance(message, str):
                m = re.search(r'"type"\s*:\s*"([^"]+)"', message[:256])
                if m:
                    ev_type = m.group(1)
            if ev_type:
                lite_payload = json.dumps({"type": ev_type, "session_id": target_sid})
            else:
                lite_targets = []

        coros = []
        if full_targets and payload is not None:
            coros.extend(self._send_to_client(ws, payload) for ws in full_targets)
        if lite_targets and lite_payload is not None:
            coros.extend(self._send_to_client(ws, lite_payload) for ws in lite_targets)
        if not coros:
            return
        if len(coros) == 1:
            await coros[0]
            return
        await asyncio.gather(*coros)

    async def broadcast_all(self, message: Any):
        await self.broadcast(message, all_sessions=True)

    async def close_session(self, session_id: str, reason: str = "Session terminated"):
        target_sid = self._resolve_session_id(session_id)
        targets = [ws for ws in list(self.active) if self._ws_session.get(ws) == target_sid]
        if not targets:
            return
        try:
            term_payload = json.dumps({"type": "session_terminated", "session_id": target_sid, "reason": reason})
            await asyncio.gather(*(self._send_to_client(ws, term_payload) for ws in targets), return_exceptions=True)
        except Exception:
            pass

        async def _close_one(ws: WebSocket):
            self.disconnect(ws)
            try:
                await asyncio.wait_for(ws.close(code=1000, reason=reason), timeout=1.0)
            except Exception:
                self._abort_ws_transport(ws)

        await asyncio.gather(*(_close_one(ws) for ws in targets), return_exceptions=True)

    async def close_all(self):
        targets = list(self.active)
        self.active.clear()
        self._ws_session.clear()
        self._ws_lite.clear()

        async def _close_one(ws: WebSocket):
            try:
                await asyncio.wait_for(
                    ws.close(code=1001, reason="Server shutting down or reloading"),
                    timeout=1.0,
                )
            except Exception:
                self._abort_ws_transport(ws)

        if targets:
            await asyncio.gather(*(_close_one(ws) for ws in targets), return_exceptions=True)

ws_manager = WebSocketManager()
ocr_executor = ThreadPoolExecutor(max_workers=2)


async def detect_gutter_bounds_in_process(image_path: Path, dpi_factor: float = 1.0) -> Tuple[int, int]:
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(ocr_executor, worker_detect_gutter_bounds, str(image_path), dpi_factor)

async def detect_last_line_in_process(image_path: Path, dpi_factor: float = 1.0) -> int:
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(ocr_executor, worker_detect_last_line, str(image_path), dpi_factor)

async def verify_first_line_in_process(image_path: Path, dpi_factor: float = 1.0) -> Tuple[bool, int]:
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(ocr_executor, worker_verify_first_line, str(image_path), dpi_factor)

async def detect_top_line_in_process(image_path: Path, dpi_factor: float = 1.0, target_top: Optional[int] = None) -> int:
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(ocr_executor, worker_detect_top_line, str(image_path), dpi_factor, target_top)

async def scan_image_in_process(image_path: Path) -> Dict[str, Any]:
    import services.ocr_service as ocr_svc
    return await ocr_svc.scan_image_with_minicpm(image_path)


ocr_engine = LocalGutterOCREngine(
    ollama_url=config.OLLAMA_URL,
    ollama_vision_model=config.OLLAMA_VISION_MODEL,
    ollama_coder_model=config.OLLAMA_CODER_MODEL
)

class MasterLine(str):
    def __new__(cls, _text: str = "", **meta):
        if not _text and "text" in meta:
            _text = meta.get("text", "")
        meta_clean = dict(meta)
        meta_clean.pop("text", None)
        s = super().__new__(cls, str(_text) if _text is not None else "")
        s.meta = meta_clean
        s._cached_serialized = None
        return s

    def _notify_dirty(self):
        self._cached_serialized = None
        ln = self.meta.get("line_number")
        _doc_target = document_lines._unwrap() if hasattr(document_lines, "_unwrap") else document_lines
        if ln is not None and isinstance(_doc_target, MasterDocumentLines):
            _doc_target.mark_dirty(int(ln))

    def get(self, key, default=None):
        if key == "text": return self.meta.get("text", str(self))
        if key == "line_number": return self.meta.get("line_number", 0)
        return self.meta.get(key, default)

    def __getitem__(self, item):
        if isinstance(item, str):
            if item == "text": return self.meta.get("text", str(self))
            return self.meta.get(item)
        return super().__getitem__(item)

    def __setitem__(self, item, value):
        if isinstance(item, str):
            self.meta[item] = value
            self._notify_dirty()
            return
        raise TypeError("MasterLine item assignment only supports string metadata keys")

    def __str__(self):
        return self.meta.get("text", super().__str__())

    def update(self, d: dict):
        self.meta.update(d)
        self._notify_dirty()

    def to_dict(self) -> dict:
        d = dict(self.meta)
        d["text"] = self.meta.get("text", str(self))
        d.setdefault("line_number", 0)
        d.setdefault("status", "ok")
        return d

    def to_serialized_dict(self, k: int) -> dict:
        cached = getattr(self, "_cached_serialized", None)
        if cached is not None and cached.get("line_number") == k:
            return cached
        d = dict(self.meta)
        raw_txt = self.meta.get("text", super().__str__())
        clean_txt = sanitize_line_text(k, raw_txt)
        d["text"] = clean_txt
        d["is_blank"] = not bool(clean_txt.strip())
        d.setdefault("line_number", k)
        d.setdefault("status", "ok")
        self._cached_serialized = d
        return d

class MasterDocumentLines(dict):
    def __init__(self, *args, **kwargs):
        super().__init__()
        self.dirty_lines: set = set()
        self.deleted_lines: set = set()
        self.cleared: bool = False
        self._suppress_tracking: bool = False
        self._version: int = 0
        if args or kwargs:
            self.update(*args, **kwargs)

    def mark_dirty(self, line_number: int):
        self._version += 1
        if not self._suppress_tracking:
            ln = int(line_number)
            self.dirty_lines.add(ln)
            self.deleted_lines.discard(ln)

    def mark_clean(self):
        self.dirty_lines.clear()
        self.deleted_lines.clear()
        self.cleared = False

    def __setitem__(self, key: int, value: Any):
        k = int(key)
        if isinstance(value, MasterLine):
            value.meta.setdefault("line_number", k)
            super().__setitem__(k, value)
        elif isinstance(value, str):
            existing_meta = self[k].meta if (k in self and hasattr(self[k], "meta")) else {
                "line_number": k, "status": "ok", "updated_at": datetime.now().isoformat()
            }
            super().__setitem__(k, MasterLine(value, **existing_meta))
        elif isinstance(value, dict):
            text = value.get("text", "")
            meta = dict(value)
            meta.pop("text", None)
            meta["line_number"] = k
            super().__setitem__(k, MasterLine(text, **meta))
        else:
            super().__setitem__(k, MasterLine(str(value), line_number=k))
        self.mark_dirty(k)

    def __delitem__(self, key: int):
        k = int(key)
        super().__delitem__(k)
        self._version += 1
        if not self._suppress_tracking:
            self.dirty_lines.discard(k)
            self.deleted_lines.add(k)

    def pop(self, key: int, *args):
        k = int(key)
        existed = k in self
        res = super().pop(k, *args)
        if existed:
            self._version += 1
            if not self._suppress_tracking:
                self.dirty_lines.discard(k)
                self.deleted_lines.add(k)
        return res

    def clear(self):
        had_items = len(self) > 0
        super().clear()
        self.dirty_lines.clear()
        self.deleted_lines.clear()
        self._version += 1
        if had_items and not self._suppress_tracking:
            self.cleared = True

    def update(self, *args, **kwargs):
        if args:
            other = args[0]
            if isinstance(other, dict):
                for k, v in other.items():
                    self[int(k)] = v
            else:
                for k, v in other:
                    self[int(k)] = v
        for k, v in kwargs.items():
            self[int(k)] = v


class CapturedFramesDict(dict):
    def __init__(self, *args, **kwargs):
        super().__init__()
        self.dirty_frames: set = set()
        self._suppress_tracking: bool = False
        if args or kwargs:
            self.update(*args, **kwargs)

    def mark_dirty(self, frame_id: str):
        if not self._suppress_tracking and frame_id:
            self.dirty_frames.add(str(frame_id))

    def mark_clean(self):
        self.dirty_frames.clear()

    def __setitem__(self, key: str, value: Any):
        k = str(key)
        super().__setitem__(k, value)
        self.mark_dirty(k)

    def update(self, *args, **kwargs):
        if args:
            other = args[0]
            if isinstance(other, dict):
                for k, v in other.items():
                    self[str(k)] = v
            else:
                for k, v in other:
                    self[str(k)] = v
        for k, v in kwargs.items():
            self[str(k)] = v

    def clear(self):
        super().clear()
        self.dirty_frames.clear()


document_lines: MasterDocumentLines = MasterDocumentLines()
captured_frames: CapturedFramesDict = CapturedFramesDict()
recapture_queue: List[Dict[str, Any]] = []

_ALLOWED_TOKEN_STATS_KEYS = {
    "total_prompt_tokens",
    "total_candidates_tokens",
    "total_tokens",
    "total_api_calls",
    "estimated_cost_usd",
    "mobile_tokens",
}

token_stats: Dict[str, Any] = {
    "total_prompt_tokens": 0, "total_candidates_tokens": 0, "total_tokens": 0, "total_api_calls": 0, "estimated_cost_usd": 0.0,
    "mobile_tokens": {"prompt_tokens": 0, "candidates_tokens": 0, "total_tokens": 0}
}


def get_clean_token_stats() -> Dict[str, Any]:
    """Return strictly token usage fields, preventing polluted DAG/node blobs from bloating polling endpoints."""
    return {k: v for k, v in token_stats.items() if k in _ALLOWED_TOKEN_STATS_KEYS}

desktop_keyboard_prohibited: bool = True
desktop_mode_enabled: bool = True

is_sequential_rescan_running: bool = False
cancel_sequential_rescan: bool = False
sequential_rescan_progress: Dict[str, Any] = {
    "is_running": False,
    "current_index": 0,
    "total_frames": 0,
    "current_frame_id": None,
    "current_top_line": 0,
    "current_bottom_line": 0,
    "total_verified_lines": 0,
    "status_message": "Ready"
}

# Central registry of in-flight project-scoped / pipeline asyncio Tasks so deleting
# a project or bundle cancels every background coroutine cleanly before state cleanup.
active_project_background_tasks: Dict[asyncio.Task, Dict[str, Any]] = {}
_deleted_project_ids: set = set()


def mark_project_id_deleted(project_id: Optional[str]) -> None:
    if not project_id:
        return
    pid = str(project_id).strip()
    if not pid:
        return
    if len(_deleted_project_ids) > 500:
        _deleted_project_ids.clear()
    _deleted_project_ids.add(pid)


def clear_deleted_project_id(project_id: Optional[str] = None) -> None:
    if project_id is None:
        _deleted_project_ids.clear()
        return
    _deleted_project_ids.discard(str(project_id).strip())


def is_project_id_deleted(project_id: Optional[str]) -> bool:
    if not project_id:
        return False
    return str(project_id).strip() in _deleted_project_ids


def register_project_task(
    task: Optional[asyncio.Task] = None,
    *,
    label: str = "background_task",
    project_id: Optional[str] = None,
    bundle_id: Optional[str] = None,
    bundle_name: Optional[str] = None,
) -> Optional[asyncio.Task]:
    """Registers an asyncio.Task in `active_project_background_tasks` with automatic cleanup on completion."""
    if task is None:
        try:
            task = asyncio.current_task()
        except RuntimeError:
            return None
    if task is None or task.done():
        return task
    already_tracked = task in active_project_background_tasks
    prev = active_project_background_tasks.get(task) or {}
    active_project_background_tasks[task] = {
        "label": label or prev.get("label") or "background_task",
        "project_id": (str(project_id).strip() if project_id else prev.get("project_id") or ""),
        "bundle_id": (str(bundle_id).strip() if bundle_id else prev.get("bundle_id") or ""),
        "bundle_name": (str(bundle_name).strip() if bundle_name else prev.get("bundle_name") or ""),
        "started_at": prev.get("started_at") or datetime.now().isoformat(),
    }
    if not already_tracked:
        def _cleanup(t: asyncio.Task) -> None:
            active_project_background_tasks.pop(t, None)
        try:
            task.add_done_callback(_cleanup)
        except Exception:
            pass
    return task


def update_project_task_context(
    task: Optional[asyncio.Task] = None,
    *,
    project_id: Optional[str] = None,
    bundle_id: Optional[str] = None,
    bundle_name: Optional[str] = None,
) -> None:
    """Updates bound project/bundle metadata on an already-registered task (e.g. after P0 creates a project)."""
    if task is None:
        try:
            task = asyncio.current_task()
        except RuntimeError:
            return
    if task is None or task.done():
        return
    meta = active_project_background_tasks.get(task)
    if meta is None:
        register_project_task(
            task,
            project_id=project_id,
            bundle_id=bundle_id,
            bundle_name=bundle_name,
        )
        return
    if project_id:
        meta["project_id"] = str(project_id).strip()
    if bundle_id:
        meta["bundle_id"] = str(bundle_id).strip()
    if bundle_name:
        meta["bundle_name"] = str(bundle_name).strip()


@contextmanager
def track_project_task(
    label: str = "background_task",
    *,
    project_id: Optional[str] = None,
    bundle_id: Optional[str] = None,
    bundle_name: Optional[str] = None,
):
    """Nesting-safe context manager that tracks the current asyncio.Task while executing project work."""
    try:
        task = asyncio.current_task()
    except RuntimeError:
        task = None
    if task is None or task.done():
        yield None
        return
    had_prev = task in active_project_background_tasks
    prev_meta = dict(active_project_background_tasks[task]) if had_prev else None
    register_project_task(
        task,
        label=label,
        project_id=project_id,
        bundle_id=bundle_id,
        bundle_name=bundle_name,
    )
    try:
        yield task
    finally:
        if had_prev and prev_meta is not None and not task.done():
            cur_meta = active_project_background_tasks.get(task) or {}
            # Preserve any project/bundle identifiers discovered during inner execution
            restored = dict(prev_meta)
            for k in ("project_id", "bundle_id", "bundle_name"):
                if not restored.get(k) and cur_meta.get(k):
                    restored[k] = cur_meta[k]
            active_project_background_tasks[task] = restored
        else:
            active_project_background_tasks.pop(task, None)

latest_telemetry: Dict[str, Any] = {
    "device_id": "idle", "is_pacing": False, "current_page": 0, "current_top_line": 0, "current_bottom_line": 0,
    "target_total_lines": config.TARGET_TOTAL_LINES, "dwell_countdown_ms": 0, "phase": "IDLE", "status_message": "Rehydrate Studio ready",
    "last_heartbeat": None,
    "keyboard_visible": False,
    "desktop_keyboard_prohibited": True,
    "desktop_mode_enabled": True,
    "pacer_calibration": {"auto_tune_factor": config.PACER_AUTO_TUNE_FACTOR, "line_pitch_px": config.PACER_LINE_PITCH_PX, "bottom_to_top_error": 0, "wrapped_lines_detected": 0},
    "capture_telemetry": {
        "status": "idle",
        "last_latency_ms": 0,
        "last_capture_time": None,
        "display_id": "4613572713243172731",
        "display_name": None,
        "resolution": "1920x1080",
        "frame_bytes": 0,
        "cache_hit": False,
        "active_dpi": 120,
        "dpi_factor": 0.75,
        "settle_delay_ms": 40,
        "total_captures": 0,
        "error": None
    },
    "latest_key_event": None,
    "key_event_stats": {
        "total_dispatched": 0,
        "navigated_away_count": 0,
        "last_navigated_away": None,
        "key_counts": {}
    }
}

latest_alignment_status: Dict[str, Any] = {
    "status": "teams markdown not aligned",
    "is_aligned": False,
    "reason": "Awaiting display stream and initial alignment check",
    "missing": ["teams_logo", "file_name", "first_line", "last_line"],
    "first_line_number": None,
    "last_line_number": None,
    "file_name": "",
    "boxes": {},
    "timestamp": None,
    "dismissed": []
}

dismissed_alignment_items: set = set()


def sync_alignment_gutter_lines(
    top_line: int,
    bottom_line: int,
    character_tracking_mode: bool = False,
    anchor_preview: str = "",
) -> Dict[str, Any]:
    """
    Synchronizes verified gutter top/bottom line numbers into `latest_alignment_status`
    and `latest_telemetry` during active DAG capture loops so the Live Desktop overlay
    and TOP/BOTTOM GUTTER callouts always display real-time line bounds.
    """
    if top_line and top_line > 0:
        latest_telemetry["current_top_line"] = int(top_line)
        latest_alignment_status["first_line_number"] = int(top_line)
    if bottom_line and bottom_line > 0:
        latest_telemetry["current_bottom_line"] = int(bottom_line)
        latest_alignment_status["last_line_number"] = int(bottom_line)
    latest_alignment_status["character_tracking_mode"] = bool(character_tracking_mode)

    res_dims = latest_alignment_status.get("resolution") or {}
    w = int(res_dims.get("width") or 1280)
    h = int(res_dims.get("height") or 1024)
    dpi_scale = (h / 1080.0) if h < 720 else 1.0

    boxes = latest_alignment_status.setdefault("boxes", {})
    if top_line and top_line > 0:
        fl = boxes.setdefault("first_line", {})
        bw = max(24, len(str(int(top_line))) * int(10 * dpi_scale) + 8)
        bh = int(22 * dpi_scale)
        old_norm = fl.get("box_norm")
        if not old_norm or old_norm[1] < 0.22 or not fl.get("passed"):
            bx, by = int(38 * dpi_scale), int(300 * dpi_scale)
            fl["box_px"] = [bx, by, bw, bh]
            fl["box_norm"] = [round(bx / w, 4), round(by / h, 4), round(bw / w, 4), round(bh / h, 4)]
        else:
            px = list(fl.get("box_px") or [int(38 * dpi_scale), int(300 * dpi_scale), bw, bh])
            px[2] = max(px[2], bw)
            fl["box_px"] = px
            fl["box_norm"] = [round(px[0] / w, 4), round(px[1] / h, 4), round(px[2] / w, 4), round(px[3] / h, 4)]
        fl_label = f"Line {int(top_line)} (Char Track)" if character_tracking_mode else f"Line {int(top_line)}"
        fl_details = (
            f"Character tracking active on wrapped Line {int(top_line)}"
            + (f" • '{anchor_preview[:32]}...'" if anchor_preview else "")
            if character_tracking_mode
            else f"Top line number {int(top_line)} detected in gutter"
        )
        fl.update({
            "name": "First Line Number",
            "color": "green",
            "hex": "#22c55e",
            "passed": True,
            "status": "PASSED",
            "detected_value": fl_label,
            "expected": "Top line integer >= 1 in gutter or wrapped character anchor",
            "details": fl_details,
            "line_number": int(top_line),
        })

    if bottom_line and bottom_line > 0:
        ll = boxes.setdefault("last_line", {})
        bw = max(24, len(str(int(bottom_line))) * int(10 * dpi_scale) + 8)
        bh = int(22 * dpi_scale)
        old_norm = ll.get("box_norm")
        if not old_norm or old_norm[1] > 0.91 or old_norm[1] < 0.35 or not ll.get("passed"):
            bx, by = int(38 * dpi_scale), int(866 * dpi_scale)
            ll["box_px"] = [bx, by, bw, bh]
            ll["box_norm"] = [round(bx / w, 4), round(by / h, 4), round(bw / w, 4), round(bh / h, 4)]
        else:
            px = list(ll.get("box_px") or [int(38 * dpi_scale), int(866 * dpi_scale), bw, bh])
            px[2] = max(px[2], bw)
            ll["box_px"] = px
            ll["box_norm"] = [round(px[0] / w, 4), round(px[1] / h, 4), round(px[2] / w, 4), round(px[3] / h, 4)]
        ll_label = f"Line {int(bottom_line)} (Char Track)" if character_tracking_mode else f"Line {int(bottom_line)}"
        ll_details = (
            f"Character tracking active at bottom of wrapped Line {int(bottom_line)}"
            if character_tracking_mode
            else f"Bottom line number {int(bottom_line)} detected in gutter"
        )
        ll.update({
            "name": "Last Line Number",
            "color": "red",
            "hex": "#ef4444",
            "passed": True,
            "status": "PASSED",
            "detected_value": ll_label,
            "expected": f"Bottom line integer >= {int(top_line or 1)} in gutter or wrapped character anchor",
            "details": ll_details,
            "line_number": int(bottom_line),
        })

    if isinstance(latest_alignment_status.get("missing"), list):
        latest_alignment_status["missing"] = [
            m for m in latest_alignment_status["missing"]
            if "line number" not in str(m).lower() and m not in ("first_line", "last_line")
        ]
        if not latest_alignment_status["missing"]:
            latest_alignment_status["is_aligned"] = True
            latest_alignment_status["status"] = "teams markdown aligned"
            latest_alignment_status["reason"] = None

    latest_alignment_status["timestamp"] = datetime.now().isoformat()
    return latest_alignment_status


def append_wrapped_continuation_line(
    line_number: int,
    frame_id: str,
    chunk_text: str,
    page_index: Optional[int] = None,
    is_root_chunk: bool = False,
    visual_rows: Optional[List[str]] = None,
    wrap_telemetry: Optional[Dict[str, Any]] = None,
    defer_stitch: bool = False,
    **extra_meta: Any,
) -> Dict[str, Any]:
    """
    Idempotently stitches multi-page wrapped continuation text chunks onto `document_lines[line_number]`.
    Maintains an ordered map of `frame_id -> chunk_text` + per-visual-row slices (`wrapped_row_chunks`)
    and `wrap_telemetry` coordinates (`pd_from_parent`, `wrap_subpage`) so re-scanning or retrying any
    wrapped page deduplicates overlapping boundary rows (last line of image N -> first line of image N+1)
    and accurately reconstructs 400,000+ character wrapped lines with zero duplication or dropped text.
    """
    from services.wrap_gutter_stamp_service import stitch_wrapped_page_chunks

    ln = int(line_number)
    fid = str(frame_id or f"page_{page_index or 0}")
    clean_chunk = str(chunk_text or "")
    raw_vrows = [str(r) for r in (visual_rows or []) if str(r).strip()]
    clean_rows = [
        (
            (r.rstrip() if (idx_r == 0 and is_root_chunk) else r.strip())
            + (" " if r.endswith(" ") else "")
        )
        for idx_r, r in enumerate(raw_vrows)
    ]
    wt = wrap_telemetry if isinstance(wrap_telemetry, dict) else {}

    existing = document_lines.get(ln)
    if existing is not None and not is_root_chunk:
        if hasattr(existing, "meta"):
            meta = dict(existing.meta)
            root_txt_ex = str(existing)
        elif isinstance(existing, dict):
            meta = dict(existing)
            root_txt_ex = str(existing.get("text") or "")
        else:
            meta = {}
            root_txt_ex = str(existing)
        chunks_map = dict(meta.get("wrapped_chunks") or {})
        row_chunks_map = dict(meta.get("wrapped_row_chunks") or {})
        chunk_meta_map = dict(meta.get("wrapped_chunk_meta") or {})
        chunk_order = list(meta.get("wrapped_chunk_order") or [])
        if not chunks_map and root_txt_ex:
            root_fid = str(meta.get("frame_id") or "root")
            chunks_map[root_fid] = root_txt_ex
            root_vrows = meta.get("visual_row_texts")
            if isinstance(root_vrows, list) and any(str(r).strip() for r in root_vrows):
                row_chunks_map[root_fid] = [str(r) for r in root_vrows if str(r).strip()]
            else:
                row_chunks_map[root_fid] = [root_txt_ex]
            chunk_order.append(root_fid)
            chunk_meta_map[root_fid] = {
                "is_root_chunk": True,
                "pd_from_parent": 0,
                "wrap_subpage": 0,
                "page_index": int(meta.get("page_index") or 0),
            }
    else:
        meta = {
            "line_number": ln,
            "status": "verified",
            "frame_id": fid,
            "page_index": page_index,
        }
        chunks_map = {}
        row_chunks_map = {}
        chunk_meta_map = {}
        chunk_order = []

    if fid not in chunk_order:
        # If the previous entry in chunk_order was a temporary or pre-refinement frame_id from Node 3/4
        # (either no longer in captured_frames or holding the identical chunk_text), replace it in-place
        replaced_in_place = False
        if chunk_order:
            last_k = chunk_order[-1]
            if last_k != fid and (
                chunks_map.get(last_k) == clean_chunk
                or last_k == "dag_node3_capture_temp"
                or last_k.startswith("temp_")
            ):
                chunks_map.pop(last_k, None)
                row_chunks_map.pop(last_k, None)
                chunk_meta_map.pop(last_k, None)
                chunk_order[-1] = fid
                replaced_in_place = True
        if not replaced_in_place:
            chunk_order.append(fid)

    chunks_map[fid] = clean_chunk
    if clean_rows:
        row_chunks_map[fid] = clean_rows
    chunk_meta_map[fid] = {
        "is_root_chunk": bool(is_root_chunk),
        "pd_from_parent": int(wt.get("pd_from_parent") or (0 if is_root_chunk else 0)),
        "wrap_subpage": int(wt.get("wrap_subpage") or (0 if is_root_chunk else 0)),
        "page_index": int(page_index or 0),
    }

    chunk_entries: List[Dict[str, Any]] = []
    for ord_i, k in enumerate(chunk_order):
        txt_k = chunks_map.get(k, "")
        rows_k = row_chunks_map.get(k)
        if not txt_k and not rows_k:
            continue
        cm = chunk_meta_map.get(k) or {}
        chunk_entries.append({
            "frame_id": k,
            "text": txt_k,
            "visual_rows": rows_k,
            "is_root_chunk": bool(cm.get("is_root_chunk")),
            "pd_from_parent": int(cm.get("pd_from_parent") or 0),
            "wrap_subpage": int(cm.get("wrap_subpage") or 0),
            "page_index": int(cm.get("page_index") or 0),
            "order_idx": ord_i,
        })

    if defer_stitch and len(chunk_entries) > 1:
        full_text = str(existing) if (existing is not None and not is_root_chunk) else clean_chunk
        stitch_report = {"total_pages": len(chunk_entries), "deferred": True, "continuity_verified": True}
    elif len(chunk_entries) == 1 and chunk_entries[0].get("text"):
        # Single-frame wrapped line already assembled with exact monospace indentation & word-wrap
        # space physics by `part_fast_ocr_engine` — NEVER strip/re-join its visual_rows!
        full_text = str(chunk_entries[0]["text"])
        stitch_report = {
            "total_pages": 1,
            "total_visual_rows": len(chunk_entries[0].get("visual_rows") or [full_text]),
            "total_chars": len(full_text),
            "total_overlap_rows_deduped": 0,
            "total_flat_chars_deduped": 0,
            "continuity_verified": True,
            "boundaries": [],
        }
    elif chunk_entries:
        full_text, stitch_report = stitch_wrapped_page_chunks(chunk_entries)
    else:
        full_text = clean_chunk
        stitch_report = {"total_pages": 0, "total_overlap_rows_deduped": 0, "continuity_verified": True}

    meta.update(extra_meta)
    meta.update({
        "line_number": ln,
        "is_wrapped": True,
        "wrapped_chunks": chunks_map,
        "wrapped_row_chunks": row_chunks_map,
        "wrapped_chunk_meta": chunk_meta_map,
        "wrapped_chunk_order": chunk_order,
        "wrapped_pages_count": len(chunk_order),
        "wrap_stitch_report": stitch_report,
        "last_continuation_frame_id": fid,
        "updated_at": datetime.now().isoformat(),
    })
    meta.pop("text", None)
    document_lines[ln] = MasterLine(full_text, **meta)
    return document_lines[ln].to_dict()


def finalize_wrapped_lines(line_numbers: Optional[List[int]] = None) -> Dict[int, str]:
    """
    Stitches all deferred multi-page wrapped lines in O(K) total work (single stitch pass per
    logical line instead of O(K^2) re-stitching on every chunk append) and returns `{ln: full_text}`.
    """
    from services.wrap_gutter_stamp_service import stitch_wrapped_page_chunks

    targets = list(line_numbers) if line_numbers is not None else list(document_lines.keys())
    out_texts: Dict[int, str] = {}
    for ln in targets:
        existing = document_lines.get(ln)
        if existing is None or not hasattr(existing, "meta"):
            continue
        meta = dict(existing.meta)
        rep = meta.get("wrap_stitch_report") or {}
        if not rep.get("deferred"):
            continue
        chunks_map = meta.get("wrapped_chunks") or {}
        row_chunks_map = meta.get("wrapped_row_chunks") or {}
        chunk_meta_map = meta.get("wrapped_chunk_meta") or {}
        chunk_order = meta.get("wrapped_chunk_order") or []
        chunk_entries: List[Dict[str, Any]] = []
        for ord_i, k in enumerate(chunk_order):
            txt_k = chunks_map.get(k, "")
            rows_k = row_chunks_map.get(k)
            if not txt_k and not rows_k:
                continue
            cm = chunk_meta_map.get(k) or {}
            chunk_entries.append({
                "frame_id": k,
                "text": txt_k,
                "visual_rows": rows_k,
                "is_root_chunk": bool(cm.get("is_root_chunk")),
                "pd_from_parent": int(cm.get("pd_from_parent") or 0),
                "wrap_subpage": int(cm.get("wrap_subpage") or 0),
                "page_index": int(cm.get("page_index") or 0),
                "order_idx": ord_i,
            })
        if chunk_entries:
            has_root_c = any(bool(e.get("is_root_chunk")) for e in chunk_entries)
            ex_txt_c = str(existing) if existing is not None else ""
            if not has_root_c and ex_txt_c.strip():
                chunk_entries.insert(0, {
                    "frame_id": "__existing_root__",
                    "text": ex_txt_c,
                    "visual_rows": [ex_txt_c],
                    "is_root_chunk": True,
                    "pd_from_parent": 0,
                    "wrap_subpage": 0,
                    "page_index": 0,
                    "order_idx": -1,
                })
            full_text, stitch_report = stitch_wrapped_page_chunks(chunk_entries)
            if not has_root_c and ex_txt_c.strip() and len(full_text) + 4 < len(ex_txt_c):
                full_text = ex_txt_c
            meta["wrap_stitch_report"] = stitch_report
            meta.pop("text", None)
            document_lines[ln] = MasterLine(full_text, **meta)
            out_texts[ln] = full_text
    return out_texts

orchestration_state: Dict[str, Any] = {
    "status": "IDLE", "last_command": "NONE", "source": "system", "invoked_by": "System ⚙️", "active_step": "START_READY",
    "step_label": "Line 1 Start Position Set (Ready to Begin)", "top_line": 1, "bottom_line": 49, "next_target_top": 50, "page": 1,
    "device_model": "pixel_10", "lines_per_page": 49, "updated_at": datetime.now().isoformat()
}

dag2_loop_history: List[Dict[str, Any]] = []

# High-Precision Key Event Telemetry Storage
key_events_telemetry: List[Dict[str, Any]] = []
active_dag2_loop_key_events: List[Dict[str, Any]] = []
current_dag2_loop_id: Optional[str] = None
current_dag2_loop_index: Optional[int] = None

def record_key_event_telemetry(event: Dict[str, Any]) -> Dict[str, Any]:
    """
    Records a high-precision key event dispatch with timestamps, keycodes, duration,
    and visual/window state outcomes (such as whether FilePreviewActivity remained visible).
    """
    now = datetime.now()
    event.setdefault("id", f"ke_{now.strftime('%Y%m%d_%H%M%S_%f')}")
    event.setdefault("timestamp_iso", now.isoformat())
    event.setdefault("timestamp_epoch_ms", int(now.timestamp() * 1000))
    if current_dag2_loop_id and "loop_id" not in event:
        event["loop_id"] = current_dag2_loop_id
    if current_dag2_loop_index is not None and "loop_index" not in event:
        event["loop_index"] = current_dag2_loop_index

    key_events_telemetry.append(event)
    if len(key_events_telemetry) > 500:
        del key_events_telemetry[0]

    # Track in active loop if DAG 2 loop is running
    if current_dag2_loop_id:
        active_dag2_loop_key_events.append(event)

    latest_telemetry["latest_key_event"] = event

    stats = latest_telemetry.setdefault("key_event_stats", {
        "total_dispatched": 0,
        "navigated_away_count": 0,
        "last_navigated_away": None,
        "key_counts": {}
    })
    stats["total_dispatched"] += 1
    key_label = event.get("key_name") or str(event.get("keycode", "unknown"))
    stats["key_counts"][key_label] = stats["key_counts"].get(key_label, 0) + 1

    if event.get("navigated_away"):
        stats["navigated_away_count"] += 1
        stats["last_navigated_away"] = event

    return event

def get_key_events_telemetry(limit: int = 100, loop_id: Optional[str] = None) -> List[Dict[str, Any]]:
    if loop_id:
        filtered = [e for e in key_events_telemetry if e.get("loop_id") == loop_id]
        return filtered[-limit:]
    return list(key_events_telemetry[-limit:])

def clear_key_events_telemetry() -> None:
    key_events_telemetry.clear()
    active_dag2_loop_key_events.clear()
    latest_telemetry["latest_key_event"] = None
    latest_telemetry["key_event_stats"] = {
        "total_dispatched": 0,
        "navigated_away_count": 0,
        "last_navigated_away": None,
        "key_counts": {}
    }

DIAGNOSTICS_TRACE_FILE = DOCUMENT_FILE.parent / "project_diagnostics_trace.json"
_DEFAULT_DIAGNOSTICS_TRACE_FILE = DIAGNOSTICS_TRACE_FILE
_WORKSPACE_MIRROR_TRACE_FILE = Path(__file__).resolve().parents[2] / "storage" / "project_diagnostics_trace.json"
total_dag2_loops_executed: int = 0

project_diagnostics_trace: Dict[str, Any] = {
    "project_id": None,
    "project_name": None,
    "target_total_lines": 0,
    "project_started_at_iso": None,
    "project_started_at_ms": None,
    "first_line_acquired_at_iso": None,
    "first_line_acquired_at_ms": None,
    "first_frame_id": None,
    "last_line_acquired_at_iso": None,
    "last_line_acquired_at_ms": None,
    "last_frame_id": None,
    "highest_line_acquired": 0,
    "completed_at_iso": None,
    "completed_at_ms": None,
    "is_completed": False,
    "current_status": "IDLE",
    "last_stop_at_iso": None,
    "last_stop_at_ms": None,
    "last_stop_reason": None,
    "total_stops": 0,
    "total_manual_restarts": 0,
    "total_auto_recoveries": 0,
    "total_downtime_ms": 0,
    "backfilled_up_to_frame_count": 0,
    "metadata_driver_active": False,
    "bundle_metadata_driver": {},
    "part_metadata_driver": {},
    "codescan_start_traces": [],
    "active_codescan_file": None,
    "process_accuracy": {},
    "stop_and_restart_log": [],
    "loop_runs": [],
    "lifecycle_events": []
}

def _fmt_dur_trace(ms: int) -> str:
    if not ms or ms <= 0:
        return "0s"
    sec = max(0.0, ms / 1000.0)
    if sec < 60:
        return f"{sec:.1f}s"
    mins = int(sec // 60)
    rem_s = int(round(sec % 60))
    if mins < 60:
        return f"{mins}m {rem_s:02d}s"
    hrs = mins // 60
    rem_m = mins % 60
    return f"{hrs}h {rem_m:02d}m {rem_s:02d}s"

def _parse_iso_to_ms(iso_str: Optional[str]) -> Optional[int]:
    if not iso_str:
        return None
    try:
        dt = datetime.fromisoformat(str(iso_str).replace("Z", "+00:00"))
        return int(dt.timestamp() * 1000)
    except Exception:
        return None

_last_diagnostics_trace_save_mono: float = 0.0
_last_diagnostics_trace_file: Optional[Path] = None
_last_workspace_mirror_trace_mono: float = 0.0
_last_workspace_mirror_trace_hash: str = ""


def save_diagnostics_trace(force: bool = False) -> None:
    global _last_diagnostics_trace_save_mono, _last_diagnostics_trace_file
    global _last_workspace_mirror_trace_mono, _last_workspace_mirror_trace_hash
    try:
        now_m = time.monotonic()
        # Debounce rapid burst trace writes (keep event loop free from multi-MB JSON disk thrash),
        # while always flushing immediately when path changes (tests) or `force=True`.
        if (
            not force
            and _last_diagnostics_trace_file == DIAGNOSTICS_TRACE_FILE
            and DIAGNOSTICS_TRACE_FILE.exists()
            and (now_m - _last_diagnostics_trace_save_mono) < 1.5
        ):
            return
        DIAGNOSTICS_TRACE_FILE.parent.mkdir(parents=True, exist_ok=True)
        serialized = fast_json_dumps_safe(project_diagnostics_trace)
        with open(DIAGNOSTICS_TRACE_FILE, "w", encoding="utf-8") as f:
            f.write(serialized)
        if DIAGNOSTICS_TRACE_FILE == _DEFAULT_DIAGNOSTICS_TRACE_FILE and _WORKSPACE_MIRROR_TRACE_FILE.parent.exists():
            # Throttle workspace mirror writes (min 10s unless forced, and skip identical payloads)
            # so keeping `storage/project_diagnostics_trace.json` open in an IDE does not thrash editor reloads.
            try:
                import hashlib as _hl
                cur_h = _hl.md5(serialized.encode("utf-8", errors="ignore")).hexdigest()
                if (
                    cur_h != _last_workspace_mirror_trace_hash
                    and (force or (now_m - _last_workspace_mirror_trace_mono) >= 10.0)
                ):
                    with open(_WORKSPACE_MIRROR_TRACE_FILE, "w", encoding="utf-8") as fm:
                        fm.write(serialized)
                    _last_workspace_mirror_trace_mono = now_m
                    _last_workspace_mirror_trace_hash = cur_h
            except Exception:
                pass
        _last_diagnostics_trace_save_mono = now_m
        _last_diagnostics_trace_file = DIAGNOSTICS_TRACE_FILE
    except Exception as e:
        print(f"[save_diagnostics_trace] Error: {e}")

def _canonical_bundle_stem(raw: Any) -> str:
    """
    Normalizes any bundle_id, bundle_name, folder_name, or part file_name into a canonical
    lowercase alphanumeric bundle stem (stripping leading 'bundle_', trailing '_partN.md',
    and any tech-stack folder suffix like '_typescript-frontend' / '_shared-config') so
    all tech-stack subfolders inside a project unify under the SAME bundle stem while
    distinct bundles (e.g. 'DIXUI_impact' vs 'InsuranceApp_impact') stay separate.
    """
    s = str(raw or "").strip()
    if not s:
        return ""
    s = re.sub(r"\.(?:md|markdown|txt)$", "", s, flags=re.IGNORECASE).strip()
    s = re.sub(r"^bundle[_\-\s]+", "", s, flags=re.IGNORECASE).strip()
    s = re.sub(
        r"[_\-\s]*(?:\(\s*)?(?:part|pt)[_\-\s#]*\d+(?:\s*(?:of|\.\.|\/)\s*\d+)?(?:\s*\))?$",
        "",
        s,
        flags=re.IGNORECASE,
    ).strip()
    s = re.sub(r"[_\-\s]+map$", "", s, flags=re.IGNORECASE).strip()
    try:
        from alignment_engine import split_bundle_and_tech_stack
        sp = split_bundle_and_tech_stack(s)
        if sp.get("parent_bundle_name"):
            s = sp["parent_bundle_name"]
    except Exception:
        pass
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")


def _extract_bundle_timestamp_token(stem: str) -> str:
    """Extracts a bundle timestamp signature like '26_12_02_9_14am' or '26_11_25_3_52pm' if present."""
    if not stem:
        return ""
    m = re.search(r"(\d{2}_\d{2}_\d{2}(?:_\d{1,2}_\d{2}(?:am|pm)?)?)", stem, re.IGNORECASE)
    return m.group(1).lower() if m else ""


def _identifiers_match_same_bundle(a: Any, b: Any) -> bool:
    """Returns True only when two non-empty bundle/project/file identifiers refer to the same bundle."""
    sa = _canonical_bundle_stem(a)
    sb = _canonical_bundle_stem(b)
    if not sa or not sb:
        return False
    if sa == sb:
        return True
    # Two timestamped bundles with different date/time stamps (e.g. Matrix_main_26-11-25-3-52pm vs
    # Matrix_main_26-12-02-9-14am) are ALWAYS distinct bundles even if they share a project prefix!
    ts_a = _extract_bundle_timestamp_token(sa)
    ts_b = _extract_bundle_timestamp_token(sb)
    if ts_a and ts_b and ts_a != ts_b:
        return False
    min_len = min(len(sa), len(sb))
    if min_len >= 8 and (sa.startswith(sb) or sb.startswith(sa)):
        return True
    if sa.startswith(sb + "_") or sb.startswith(sa + "_"):
        return True
    return False


bundle_detect_running: bool = False


_deleted_bundle_stems: set = set()
_deleted_bundle_parts: set = set()
_deleted_bundle_timestamps: Dict[str, float] = {}


def mark_bundle_deleted(identifiers: Any) -> None:
    """Marks one or more bundle identifiers as explicitly deleted so passive monitor polling or in-flight scans cannot resurrect them."""
    if isinstance(identifiers, (str, bytes)):
        items = [identifiers]
    else:
        items = list(identifiers or [])
    now_m = time.monotonic()
    for ident in items:
        stem = _canonical_bundle_stem(ident)
        if stem:
            _deleted_bundle_stems.add(stem)
            _deleted_bundle_timestamps[stem] = now_m


def mark_bundle_part_deleted(bundle_ref: Any, part_number: Optional[int]) -> None:
    """Marks a specific (bundle, part_number) as explicitly deleted so passive polling cannot recreate that part."""
    stem = _canonical_bundle_stem(bundle_ref)
    pnum = int(part_number or 0)
    if stem and pnum > 0:
        _deleted_bundle_parts.add((stem, pnum))


def was_bundle_deleted_since(bundle_ref: Any, since_monotonic: float) -> bool:
    """Returns True if `bundle_ref` was deleted AFTER `since_monotonic` (prevents in-flight G1 tasks from resurrecting a deleted bundle)."""
    stem = _canonical_bundle_stem(bundle_ref)
    if not stem:
        return False
    for del_stem, ts in list(_deleted_bundle_timestamps.items()):
        if ts >= since_monotonic and (del_stem == stem or _identifiers_match_same_bundle(del_stem, stem)):
            return True
    return False


def clear_deleted_bundle_suppression(
    bundle_ref: Any = None,
    part_number: Optional[int] = None,
    run_started_at: Optional[float] = None,
) -> bool:
    """
    Clears deleted-bundle suppression on explicit user action (create, import, Bundle Detect, activate-part).
    If `run_started_at` is provided and the bundle was deleted AFTER that timestamp, refuses to clear suppression
    and returns False so an unwinding background scan cannot resurrect a deleted bundle.
    """
    if bundle_ref is None:
        _deleted_bundle_stems.clear()
        _deleted_bundle_parts.clear()
        _deleted_bundle_timestamps.clear()
        return True
    if run_started_at is not None and was_bundle_deleted_since(bundle_ref, run_started_at):
        return False
    stem = _canonical_bundle_stem(bundle_ref)
    if not stem:
        return True
    for existing in list(_deleted_bundle_stems):
        if existing == stem or _identifiers_match_same_bundle(existing, stem):
            _deleted_bundle_stems.discard(existing)
            _deleted_bundle_timestamps.pop(existing, None)
    pnum = int(part_number or 0)
    for existing_stem, existing_part in list(_deleted_bundle_parts):
        if existing_stem == stem or _identifiers_match_same_bundle(existing_stem, stem):
            if pnum <= 0 or existing_part == pnum:
                _deleted_bundle_parts.discard((existing_stem, existing_part))
    return True


def is_bundle_deleted_suppressed(bundle_ref: Any, part_number: Optional[int] = None) -> bool:
    """Returns True if the bundle (or the specific bundle part) was explicitly deleted by the user."""
    stem = _canonical_bundle_stem(bundle_ref)
    if not stem:
        return False
    for del_stem in _deleted_bundle_stems:
        if del_stem == stem or _identifiers_match_same_bundle(del_stem, stem):
            return True
    pnum = int(part_number or 0)
    if pnum > 0:
        for del_stem, del_part in _deleted_bundle_parts:
            if del_part == pnum and (del_stem == stem or _identifiers_match_same_bundle(del_stem, stem)):
                return True
    return False


def reset_multipart_and_codescan_state(
    preserve_auto_chain: bool = True,
    clear_alignment_filename: bool = True,
    remove_manifest_png: bool = False,
    persist_trace: bool = True,
) -> Dict[str, Any]:
    """
    Purges all in-memory and persisted multi-part bundle queues, exported_parts, alignment filenames,
    DAG Node 0 queue metadata, live codescan telemetry, and diagnostics trace drivers so deleting/clearing
    a project or switching to a new bundle never leaks stale parts or files from a previous project.
    """
    global _last_auto_switched_desktop_part, total_dag2_loops_executed
    keep_auto_chain = bool(multipart_bundle_state.get("auto_chain_enabled", True)) if preserve_auto_chain else True
    _last_auto_switched_desktop_part = None
    total_dag2_loops_executed = 0

    multipart_bundle_state.clear()
    multipart_bundle_state.update({
        "auto_chain_enabled": keep_auto_chain,
        "is_multipart": False,
        "bundle_id": None,
        "bundle_name": "",
        "folder_name": "",
        "base_folder_name": "",
        "category_folder": "",
        "base_prefix": "",
        "provisional_project_id": None,
        "map_file_name": "",
        "map_file": None,
        "map_files": [],
        "bundle_map_schema": None,
        "bundle_map_summary": None,
        "current_part": None,
        "total_parts": None,
        "next_part_number": None,
        "next_file_name": None,
        "available_parts": [],
        "predetermined_parts": [],
        "exported_parts": [],
        "bundle_totals": {},
        "active_file_name": "",
        "last_opened_file": "",
        "transition_status": "idle",
        "last_transition_message": "",
        "bundle_completed": False,
        "updated_at": datetime.now().isoformat(),
    })

    if clear_alignment_filename:
        latest_alignment_status.update({
            "file_name": "",
            "is_multipart": False,
            "is_map_file": False,
            "part_number": None,
            "total_parts": None,
            "bundle_prefix": "",
            "multipart_info": None,
        })

    for tel_key in (
        "codescan_hierarchy",
        "codescan_index",
        "codescan_index_summary",
        "codescan_index_project_id",
        "active_codescan_file",
        "part_header_metadata",
        "ocr_steering_guide",
        "process_accuracy",
    ):
        latest_telemetry.pop(tel_key, None)
        orchestration_state.pop(tel_key, None)

    cap_tel = latest_telemetry.get("capture_telemetry")
    if isinstance(cap_tel, dict):
        cap_tel["detected_part_header"] = None
        cap_tel["codescan_starts"] = []
        cap_tel["codescan_starts_count"] = 0
        cap_tel["codescan_ends_count"] = 0
        cap_tel["active_codescan_file"] = None

    for gkey in ("markdown_file_change", "bundle_map_acquisition"):
        mfc_grp = dag_state.get("groups", {}).get(gkey)
        if isinstance(mfc_grp, dict):
            mfc_grp["bundle_map_summary"] = None
            mfc_grp["p0_parts_summary"] = []
            if mfc_grp.get("status") in ("active", "running"):
                mfc_grp["status"] = "idle"
                mfc_grp["progress"] = None

    mfc_node = dag_state.get("nodes", {}).get("markdown_file_change")
    if isinstance(mfc_node, dict):
        mfc_node.update({
            "status": "idle",
            "is_active": False,
            "current_part": 1,
            "total_parts": 1,
            "part_progress_label": "MD 1 / 1",
            "active_file_name": None,
            "next_file_name": None,
            "map_file_name": "",
            "map_file": None,
            "map_files": [],
            "bundle_map_summary": None,
            "detected_files": [],
            "predetermined_parts": [],
            "bundle_totals": {},
            "total_project_files": 0,
            "total_bundle_size_kb": 0.0,
            "total_bundle_lines": 0,
            "total_bundle_chars": 0,
            "bundle_completed": False,
        })
    for p0_nid in ("part_metadata_scan", "map_position_verify", "part_directory_structure", "part_codescan_index"):
        p0_n = dag_state.get("nodes", {}).get(p0_nid)
        if isinstance(p0_n, dict):
            p0_n["bundle_map_summary"] = None
            p0_n["map_file_name"] = ""
            p0_n["p0_parts_summary"] = []
            p0_n["error"] = None
            p0_n["telemetry_insight"] = None
            if p0_n.get("is_active") or p0_n.get("status") in ("active", "running", "error"):
                p0_n["status"] = "idle"
                p0_n["is_active"] = False
    doc_node = dag_state.get("nodes", {}).get("document_assemble")
    if isinstance(doc_node, dict):
        for dk in ("hierarchical_progress", "part_header_metadata", "ocr_steering_guide", "process_accuracy"):
            doc_node.pop(dk, None)

    if hasattr(project_diagnostics_trace, "update"):
        project_diagnostics_trace.update({
            "project_id": None,
            "project_name": "",
            "target_total_lines": 0,
            "first_line_acquired_at_iso": None,
            "first_line_acquired_at_ms": None,
            "first_frame_id": None,
            "last_line_acquired_at_iso": None,
            "last_line_acquired_at_ms": None,
            "last_frame_id": None,
            "highest_line_acquired": 0,
            "completed_at_iso": None,
            "completed_at_ms": None,
            "is_completed": False,
            "current_status": "IDLE",
            "last_stop_at_iso": None,
            "last_stop_at_ms": None,
            "last_stop_reason": None,
            "backfilled_up_to_frame_count": 0,
            "metadata_driver_active": False,
            "bundle_metadata_driver": {},
            "part_metadata_driver": {},
            "codescan_start_traces": [],
            "active_codescan_file": None,
            "process_accuracy": {},
            "stop_and_restart_log": [],
            "loop_runs": [],
            "lifecycle_events": [],
        })
        if persist_trace:
            save_diagnostics_trace()

    if remove_manifest_png:
        try:
            mp_png = FRAMES_DIR / "bundle_folder_manifest.png"
            if mp_png.exists():
                mp_png.unlink(missing_ok=True)
        except Exception:
            pass

    return multipart_bundle_state


def load_diagnostics_trace() -> None:
    global project_diagnostics_trace, total_dag2_loops_executed
    cur_proj = db.get_active_project()
    cur_pid = cur_proj["id"] if cur_proj else None
    cur_bundle_ref = (
        (cur_proj or {}).get("bundle_name")
        or (cur_proj or {}).get("bundle_id")
        or (cur_proj or {}).get("part_file_name")
        or (cur_proj or {}).get("name")
        or ""
    )

    if not cur_pid:
        # No active project exists (e.g. all projects were cleared): never resurrect a deleted project's trace from disk
        project_diagnostics_trace.update({
            "project_id": None,
            "project_name": "",
            "target_total_lines": 0,
            "highest_line_acquired": 0,
            "is_completed": False,
            "current_status": "IDLE",
            "metadata_driver_active": False,
            "bundle_metadata_driver": {},
            "part_metadata_driver": {},
            "codescan_start_traces": [],
            "active_codescan_file": None,
            "process_accuracy": {},
            "stop_and_restart_log": [],
            "loop_runs": [],
            "lifecycle_events": [],
        })
        return

    if DIAGNOSTICS_TRACE_FILE.exists():
        try:
            with open(DIAGNOSTICS_TRACE_FILE, "r", encoding="utf-8") as f:
                loaded = json.load(f)
                if isinstance(loaded, dict):
                    loaded_pid = loaded.get("project_id")
                    if loaded_pid == cur_pid:
                        project_diagnostics_trace.update(loaded)
                        # Guard against foreign bundle_metadata_driver inside trace
                        b_drv = project_diagnostics_trace.get("bundle_metadata_driver") or {}
                        b_drv_ref = b_drv.get("bundle_name") or b_drv.get("name") or b_drv.get("bundle_id") or ""
                        if cur_bundle_ref and b_drv_ref and not _identifiers_match_same_bundle(cur_bundle_ref, b_drv_ref):
                            project_diagnostics_trace["bundle_metadata_driver"] = {}
                        runs = project_diagnostics_trace.get("loop_runs", [])
                        if runs:
                            max_idx = max((r.get("loop_index", 0) or 0) for r in runs)
                            total_dag2_loops_executed = max(total_dag2_loops_executed, max_idx)
                        return
        except Exception as e:
            print(f"[load_diagnostics_trace] Error: {e}")

    # Active project differs from persisted trace's project_id: purge stale project-specific trace entries
    if project_diagnostics_trace.get("project_id") != cur_pid:
        existing_bdrv = dict(project_diagnostics_trace.get("bundle_metadata_driver") or {})
        bdrv_ref = existing_bdrv.get("bundle_name") or existing_bdrv.get("name") or existing_bdrv.get("bundle_id") or ""
        keep_bdrv = existing_bdrv if (cur_bundle_ref and bdrv_ref and _identifiers_match_same_bundle(cur_bundle_ref, bdrv_ref)) else {}
        part_drv = _hydrate_part_driver_for_project(cur_pid)
        project_diagnostics_trace.update({
            "project_id": cur_pid,
            "project_name": (cur_proj or {}).get("name") or "",
            "target_total_lines": int((cur_proj or {}).get("target_total_lines") or part_drv.get("declared_lines") or 0),
            "first_line_acquired_at_iso": None,
            "first_line_acquired_at_ms": None,
            "first_frame_id": None,
            "last_line_acquired_at_iso": None,
            "last_line_acquired_at_ms": None,
            "last_frame_id": None,
            "highest_line_acquired": 0,
            "completed_at_iso": None,
            "completed_at_ms": None,
            "is_completed": False,
            "current_status": "IDLE",
            "backfilled_up_to_frame_count": 0,
            "metadata_driver_active": bool(keep_bdrv or part_drv),
            "bundle_metadata_driver": keep_bdrv,
            "part_metadata_driver": part_drv,
            "codescan_start_traces": [],
            "active_codescan_file": None,
            "process_accuracy": {},
            "stop_and_restart_log": [],
            "loop_runs": [],
            "lifecycle_events": [],
        })

def _hydrate_part_driver_for_project(project_id: Optional[str]) -> Dict[str, Any]:
    proj = None
    if project_id:
        try:
            proj = db.get_project(project_id)
        except Exception:
            proj = None
    proj_ref = (
        (proj or {}).get("bundle_name")
        or (proj or {}).get("bundle_id")
        or (proj or {}).get("part_file_name")
        or (proj or {}).get("name")
        or ""
    )
    mp_ref = (
        multipart_bundle_state.get("base_prefix")
        or multipart_bundle_state.get("folder_name")
        or multipart_bundle_state.get("bundle_id")
        or ""
    )
    mp_matches = bool(not proj_ref or not mp_ref or _identifiers_match_same_bundle(proj_ref, mp_ref))
    p_num = int((proj or {}).get("part_number") or (multipart_bundle_state.get("current_part") if mp_matches else 0) or 0)
    pred_parts = [
        p for p in (multipart_bundle_state.get("predetermined_parts") or [])
        if not proj_ref or _identifiers_match_same_bundle(proj_ref, p.get("base_prefix") or p.get("file_name") or mp_ref)
    ] if mp_matches else []
    pred_match = next((p for p in pred_parts if int(p.get("part_number") or 0) == p_num), None) if p_num > 0 else None
    p_hdr = dict((proj or {}).get("part_header") or {}) if proj else {}

    files_in_part = int(
        (pred_match or {}).get("files_in_part")
        or (proj or {}).get("declared_files_in_part")
        or p_hdr.get("files_in_part")
        or 0
    )
    total_proj_files = int(
        (pred_match or {}).get("total_project_files")
        or (proj or {}).get("total_project_files")
        or p_hdr.get("total_project_files")
        or (((multipart_bundle_state.get("bundle_totals") or {}).get("total_project_files")) if mp_matches else 0)
        or 0
    )
    part_size_kb = round(
        float(
            (pred_match or {}).get("part_size_kb")
            or (proj or {}).get("declared_part_size_kb")
            or p_hdr.get("part_size_kb")
            or 0.0
        ),
        2,
    )
    part_size_bytes = int(
        (pred_match or {}).get("part_size_bytes")
        or (proj or {}).get("declared_part_size_bytes")
        or p_hdr.get("part_size_bytes")
        or (round(part_size_kb * 1024.0) if part_size_kb > 0 else 0)
    )
    declared_lines = int(
        (pred_match or {}).get("declared_lines")
        or (proj or {}).get("declared_part_lines")
        or p_hdr.get("declared_lines")
        or 0
    )
    declared_chars = int(
        (pred_match or {}).get("declared_chars")
        or (proj or {}).get("declared_part_chars")
        or p_hdr.get("declared_chars")
        or 0
    )
    tot_parts = int(
        (proj or {}).get("total_parts")
        or (multipart_bundle_state.get("total_parts") if mp_matches else 0)
        or p_hdr.get("total_parts")
        or 0
    )
    fn = str(
        (pred_match or {}).get("file_name")
        or (proj or {}).get("part_file_name")
        or p_hdr.get("file_name")
        or ""
    ).strip()
    b_name = str(
        (proj or {}).get("bundle_name")
        or (multipart_bundle_state.get("base_prefix") if mp_matches else "")
        or p_hdr.get("bundle_name")
        or ""
    ).strip()
    if not (files_in_part or declared_lines or declared_chars or part_size_kb or p_num):
        return {}
    return {
        "has_part_header": bool(declared_lines > 0 or files_in_part > 0 or declared_chars > 0 or part_size_kb > 0),
        "is_multipart": bool(tot_parts > 1 or (mp_matches and multipart_bundle_state.get("is_multipart"))),
        "bundle_id": str((proj or {}).get("bundle_id") or (multipart_bundle_state.get("bundle_id") if mp_matches else "") or ""),
        "bundle_name": b_name,
        "file_name": fn,
        "file_part_tag": str((pred_match or {}).get("file_part_tag") or p_hdr.get("file_part_tag") or (f"part{p_num}" if p_num > 0 and tot_parts > 1 else "")),
        "part_title_tag": str((pred_match or {}).get("part_title_tag") or p_hdr.get("part_title_tag") or (f"(Part {p_num} of {tot_parts})" if p_num > 0 and tot_parts > 0 else "")),
        "part_number": max(1, p_num) if p_num else 1,
        "total_parts": max(1, tot_parts) if tot_parts else 1,
        "files_in_part": files_in_part,
        "total_project_files": total_proj_files,
        "part_size_kb": part_size_kb,
        "part_size_bytes": part_size_bytes,
        "declared_lines": declared_lines,
        "declared_chars": declared_chars,
    }

def reset_project_diagnostics_trace(project_id: Optional[str] = None, project_name: Optional[str] = None, target_total_lines: int = 0) -> None:
    global project_diagnostics_trace, total_dag2_loops_executed
    now = datetime.now()
    now_ms = int(now.timestamp() * 1000)
    total_dag2_loops_executed = 0

    proj_obj = db.get_project(project_id) if project_id else None
    new_bundle_ref = (
        (proj_obj or {}).get("bundle_name")
        or (proj_obj or {}).get("bundle_id")
        or (proj_obj or {}).get("part_file_name")
        or project_name
        or ""
    )
    cand_bundle_drv = dict(project_diagnostics_trace.get("bundle_metadata_driver") or {})
    if not cand_bundle_drv and multipart_bundle_state.get("bundle_totals"):
        cand_bundle_drv = dict(multipart_bundle_state.get("bundle_totals") or {})
    cand_drv_ref = (
        cand_bundle_drv.get("bundle_name")
        or cand_bundle_drv.get("name")
        or cand_bundle_drv.get("bundle_id")
        or multipart_bundle_state.get("base_prefix")
        or ""
    )
    if cand_bundle_drv and new_bundle_ref and (not cand_drv_ref or _identifiers_match_same_bundle(new_bundle_ref, cand_drv_ref)):
        existing_bundle_drv = cand_bundle_drv
    else:
        existing_bundle_drv = {}
    hydrated_part_drv = _hydrate_part_driver_for_project(project_id) if project_id else {}
    eff_target_lines = int(target_total_lines or hydrated_part_drv.get("declared_lines") or 0)

    project_diagnostics_trace.update({
        "project_id": project_id,
        "project_name": project_name,
        "target_total_lines": eff_target_lines,
        "project_started_at_iso": now.isoformat(),
        "project_started_at_ms": now_ms,
        "first_line_acquired_at_iso": None,
        "first_line_acquired_at_ms": None,
        "first_frame_id": None,
        "last_line_acquired_at_iso": None,
        "last_line_acquired_at_ms": None,
        "last_frame_id": None,
        "highest_line_acquired": 0,
        "completed_at_iso": None,
        "completed_at_ms": None,
        "is_completed": False,
        "current_status": "INITIALIZING",
        "last_stop_at_iso": None,
        "last_stop_at_ms": None,
        "last_stop_reason": None,
        "total_stops": 0,
        "total_manual_restarts": 0,
        "total_auto_recoveries": 0,
        "total_downtime_ms": 0,
        "backfilled_up_to_frame_count": 0,
        "metadata_driver_active": bool(existing_bundle_drv or hydrated_part_drv),
        "bundle_metadata_driver": existing_bundle_drv,
        "part_metadata_driver": hydrated_part_drv,
        "codescan_start_traces": [],
        "active_codescan_file": None,
        "process_accuracy": {},
        "stop_and_restart_log": [],
        "loop_runs": [],
        "lifecycle_events": []
    })
    record_diagnostics_trace_event(
        event_type="PROJECT_INIT_START",
        reason=f"Project '{project_name or project_id}' initialization started (Target: {eff_target_lines or 'calibrating'} lines)",
        page_index=1,
        top_line=1
    )
    save_diagnostics_trace()

def next_dag2_loop_index() -> int:
    global total_dag2_loops_executed
    runs = project_diagnostics_trace.get("loop_runs", [])
    max_trace_idx = max(((r.get("loop_index", 0) or 0) for r in runs), default=0)
    total_dag2_loops_executed = max(
        total_dag2_loops_executed,
        max_trace_idx,
        len(captured_frames),
        len(dag2_loop_history)
    ) + 1
    return total_dag2_loops_executed

def record_diagnostics_trace_event(
    event_type: str,
    reason: str,
    loop_index: Optional[int] = None,
    page_index: Optional[int] = None,
    top_line: Optional[int] = None,
    bottom_line: Optional[int] = None,
    target_top_line: Optional[int] = None,
    node_id: Optional[str] = None,
    recovery_action: Optional[str] = None,
    timestamp_iso: Optional[str] = None,
    timestamp_ms: Optional[int] = None,
    downtime_ms: Optional[int] = None,
    persist: bool = True
) -> Dict[str, Any]:
    now = datetime.now()
    ts_iso = timestamp_iso or now.isoformat()
    ts_ms = timestamp_ms if timestamp_ms is not None else (_parse_iso_to_ms(ts_iso) or int(now.timestamp() * 1000))

    if page_index is None:
        page_index = latest_telemetry.get("current_page") or orchestration_state.get("page") or max(1, len(captured_frames))
    if top_line is None:
        top_line = latest_telemetry.get("current_top_line") or orchestration_state.get("top_line") or 0
    if bottom_line is None:
        bottom_line = latest_telemetry.get("current_bottom_line") or orchestration_state.get("bottom_line") or 0
    if target_top_line is None:
        target_top_line = orchestration_state.get("next_target_top") or (bottom_line + 1 if bottom_line else 0)
    if loop_index is None:
        loop_index = current_dag2_loop_index or total_dag2_loops_executed or len(captured_frames)

    if not project_diagnostics_trace.get("project_started_at_iso"):
        project_diagnostics_trace["project_started_at_iso"] = ts_iso
        project_diagnostics_trace["project_started_at_ms"] = ts_ms

    # Compute downtime if this is a restart or start after a stop
    if event_type in ("LOOP_RESTARTED", "LOOP_STARTED") and downtime_ms is None:
        last_stop_ms = project_diagnostics_trace.get("last_stop_at_ms")
        if last_stop_ms and ts_ms > last_stop_ms:
            downtime_ms = ts_ms - last_stop_ms
            if event_type == "LOOP_STARTED" and project_diagnostics_trace.get("total_stops", 0) > 0:
                event_type = "LOOP_RESTARTED"

    ev = {
        "id": f"ev_{ts_ms}_{len(project_diagnostics_trace['lifecycle_events']) + 1}",
        "timestamp_iso": ts_iso,
        "timestamp_ms": ts_ms,
        "event_type": event_type,
        "loop_index": loop_index,
        "page_index": page_index,
        "top_line": top_line,
        "bottom_line": bottom_line,
        "target_top_line": target_top_line,
        "node_id": node_id,
        "reason": reason,
        "recovery_action": recovery_action,
        "downtime_ms": downtime_ms or 0,
        "downtime_formatted": _fmt_dur_trace(downtime_ms or 0) if downtime_ms else None
    }

    project_diagnostics_trace["lifecycle_events"].append(ev)
    if len(project_diagnostics_trace["lifecycle_events"]) > 3000:
        del project_diagnostics_trace["lifecycle_events"][0]

    stop_restart_types = {
        "PROJECT_INIT_START", "FIRST_LINE_OCR_ACQUIRED",
        "LOOP_STARTED", "LOOP_RESTARTED", "LOOP_STOPPED",
        "NODE_ERROR", "LOOP_AUTO_RECOVERY_STARTED", "LOOP_AUTO_RECOVERED", "MINI_MODAL_DETECTED", "MINI_MODAL_RESOLVED", "MINI_MODAL_WARNING",
        "LAST_LINE_OCR_COMPLETED"
    }
    if event_type in stop_restart_types:
        project_diagnostics_trace["stop_and_restart_log"].append(ev)
        if len(project_diagnostics_trace["stop_and_restart_log"]) > 1500:
            del project_diagnostics_trace["stop_and_restart_log"][0]

    if event_type == "LOOP_STOPPED":
        project_diagnostics_trace["current_status"] = "STOPPED"
        project_diagnostics_trace["last_stop_at_iso"] = ts_iso
        project_diagnostics_trace["last_stop_at_ms"] = ts_ms
        project_diagnostics_trace["last_stop_reason"] = reason
        project_diagnostics_trace["total_stops"] = int(project_diagnostics_trace.get("total_stops", 0)) + 1
    elif event_type == "LOOP_RESTARTED":
        project_diagnostics_trace["current_status"] = "RUNNING"
        project_diagnostics_trace["total_manual_restarts"] = int(project_diagnostics_trace.get("total_manual_restarts", 0)) + 1
        if downtime_ms and downtime_ms > 0:
            project_diagnostics_trace["total_downtime_ms"] = int(project_diagnostics_trace.get("total_downtime_ms", 0)) + downtime_ms
        project_diagnostics_trace["last_stop_at_ms"] = None
    elif event_type == "LOOP_STARTED":
        project_diagnostics_trace["current_status"] = "RUNNING"
    elif event_type == "LOOP_AUTO_RECOVERY_STARTED":
        project_diagnostics_trace["current_status"] = "AUTO_RECOVERING"
    elif event_type in ("LOOP_AUTO_RECOVERED", "MINI_MODAL_RESOLVED"):
        project_diagnostics_trace["current_status"] = "RUNNING"
        project_diagnostics_trace["total_auto_recoveries"] = int(project_diagnostics_trace.get("total_auto_recoveries", 0)) + 1
    elif event_type == "LAST_LINE_OCR_COMPLETED":
        project_diagnostics_trace["current_status"] = "COMPLETED"
        project_diagnostics_trace["is_completed"] = True
        project_diagnostics_trace["completed_at_iso"] = ts_iso
        project_diagnostics_trace["completed_at_ms"] = ts_ms

    if persist:
        save_diagnostics_trace(force=True)
    return ev


def update_bundle_metadata_driver_in_trace(
    bundle_driver: Dict[str, Any],
    persist: bool = True,
) -> Dict[str, Any]:
    """
    Records the aggregate multi-part bundle metadata driver (read from opening each part file
    during [Bundle Detect]) into `project_diagnostics_trace.json`.
    """
    if not isinstance(bundle_driver, dict):
        return project_diagnostics_trace.get("bundle_metadata_driver") or {}
    merged = {
        **(project_diagnostics_trace.get("bundle_metadata_driver") or {}),
        **{k: v for k, v in bundle_driver.items() if v is not None},
        "updated_at_iso": datetime.now().isoformat(),
    }
    project_diagnostics_trace["bundle_metadata_driver"] = merged
    project_diagnostics_trace["metadata_driver_active"] = True
    if persist:
        save_diagnostics_trace(force=True)
    return merged


def update_part_metadata_driver_in_trace(
    part_header: Dict[str, Any],
    persist: bool = True,
) -> Dict[str, Any]:
    """
    Records the active part's content header detail attributes (`files_in_part`,
    `total_project_files`, `part_size_kb`, `declared_lines`, `declared_chars`, `file_part_tag`,
    `part_title_tag`) into `project_diagnostics_trace.json` as an authoritative metadata driver.
    """
    if not isinstance(part_header, dict):
        return project_diagnostics_trace.get("part_metadata_driver") or {}
    merged = {
        **(project_diagnostics_trace.get("part_metadata_driver") or {}),
        **{k: v for k, v in part_header.items() if v is not None},
        "updated_at_iso": datetime.now().isoformat(),
    }
    project_diagnostics_trace["part_metadata_driver"] = merged
    project_diagnostics_trace["metadata_driver_active"] = True
    decl_lns = int(merged.get("declared_lines") or 0)
    if decl_lns > 0 and int(project_diagnostics_trace.get("target_total_lines") or 0) <= 0:
        project_diagnostics_trace["target_total_lines"] = decl_lns
    if persist:
        save_diagnostics_trace(force=True)
    return merged


def record_code_scan_start_trace(
    tag_attrs: Dict[str, Any],
    frame_id: Optional[str] = None,
    page_index: Optional[int] = None,
    loop_index: Optional[int] = None,
    md_line: Optional[int] = None,
    part_number: Optional[int] = None,
    source_node: str = "frame_acquire",
    persist: bool = True,
) -> Dict[str, Any]:
    """
    Detects and records a `CODESCAN_FILE_START` (`Code_Scan_Start`) marker and its 5 content
    attributes (`path`, `type`, `size`, `lines`, `chars`) into `project_diagnostics_trace.json`
    so the JSON trace acts as a live metadata driver for scan pacing and OCR verification.
    """
    if not isinstance(tag_attrs, dict):
        return {}
    now = datetime.now()
    ts_iso = now.isoformat()
    ts_ms = int(now.timestamp() * 1000)

    resolved_part = int(
        part_number
        or tag_attrs.get("part_number")
        or (project_diagnostics_trace.get("part_metadata_driver") or {}).get("part_number")
        or multipart_bundle_state.get("current_part")
        or 1
    )
    resolved_ln = int(md_line if md_line is not None else (tag_attrs.get("md_line") or tag_attrs.get("tag_start_md_line") or 0))
    resolved_page = int(
        page_index
        if page_index is not None
        else (tag_attrs.get("page_index") or latest_telemetry.get("current_page") or max(1, len(captured_frames)))
    )
    resolved_loop = int(
        loop_index
        if loop_index is not None
        else (current_dag2_loop_index or total_dag2_loops_executed or resolved_page)
    )
    resolved_fid = str(
        frame_id
        or tag_attrs.get("frame_id")
        or orchestration_state.get("last_acquired_frame_id")
        or ""
    )

    path_val = str(tag_attrs.get("path") or "").strip()
    norm_path_val = str(tag_attrs.get("normalized_path") or path_val).strip()
    type_val = str(tag_attrs.get("type") or tag_attrs.get("ext") or "").strip()
    size_val = int(tag_attrs.get("size") if tag_attrs.get("size") is not None else (tag_attrs.get("expected_size") or 0))
    lines_val = int(tag_attrs.get("lines") if tag_attrs.get("lines") is not None else (tag_attrs.get("expected_lines") or 0))
    chars_val = int(tag_attrs.get("chars") if tag_attrs.get("chars") is not None else (tag_attrs.get("expected_chars") or 0))
    has_all = bool(
        tag_attrs.get("has_all_attributes")
        if tag_attrs.get("has_all_attributes") is not None
        else (path_val and type_val and size_val >= 0 and lines_val >= 0 and chars_val >= 0)
    )
    canonical_tag = str(
        tag_attrs.get("canonical_tag")
        or (
            f'<!-- CODESCAN_FILE_START path="{path_val}" type="{type_val}" '
            f'size="{size_val}" lines="{lines_val}" chars="{chars_val}" -->'
            if path_val
            else ""
        )
    )

    traces: List[Dict[str, Any]] = project_diagnostics_trace.setdefault("codescan_start_traces", [])
    existing_entry: Optional[Dict[str, Any]] = None
    for item in traces:
        same_part = int(item.get("part_number") or 1) == resolved_part
        ex_ln = int(item.get("md_line") or 0)
        ex_norm = str(item.get("normalized_path") or item.get("path") or "").strip()
        if same_part and (
            (resolved_ln > 0 and ex_ln == resolved_ln)
            or (norm_path_val and ex_norm == norm_path_val and (resolved_ln == 0 or ex_ln == 0 or abs(ex_ln - resolved_ln) <= 2))
        ):
            existing_entry = item
            break

    is_new_detection = existing_entry is None
    if existing_entry is not None:
        if path_val:
            existing_entry["path"] = path_val
            existing_entry["normalized_path"] = norm_path_val
        if type_val:
            existing_entry["type"] = type_val
        if size_val > 0 or not existing_entry.get("size"):
            existing_entry["size"] = size_val
        if lines_val > 0 or not existing_entry.get("lines"):
            existing_entry["lines"] = lines_val
        if chars_val > 0 or not existing_entry.get("chars"):
            existing_entry["chars"] = chars_val
        if resolved_ln > 0:
            existing_entry["md_line"] = resolved_ln
        if resolved_fid:
            existing_entry["frame_id"] = resolved_fid
        existing_entry["has_all_attributes"] = bool(existing_entry.get("has_all_attributes") or has_all)
        if canonical_tag and (has_all or not existing_entry.get("canonical_tag")):
            existing_entry["canonical_tag"] = canonical_tag
        existing_entry["code_scan_start"] = {
            "path": existing_entry.get("path", ""),
            "type": existing_entry.get("type", ""),
            "size": int(existing_entry.get("size") or 0),
            "lines": int(existing_entry.get("lines") or 0),
            "chars": int(existing_entry.get("chars") or 0),
        }
        existing_entry["updated_at_iso"] = ts_iso
        trace_record = existing_entry
    else:
        trace_record = {
            "id": f"cs_start_p{resolved_part}_ln{resolved_ln}_{len(traces) + 1}",
            "event_type": "CODE_SCAN_START",
            "part_number": resolved_part,
            "md_line": resolved_ln,
            "path": path_val,
            "normalized_path": norm_path_val,
            "type": type_val,
            "size": size_val,
            "lines": lines_val,
            "chars": chars_val,
            "code_scan_start": {
                "path": path_val,
                "type": type_val,
                "size": size_val,
                "lines": lines_val,
                "chars": chars_val,
            },
            "has_all_attributes": has_all,
            "is_wrapped": bool(tag_attrs.get("is_wrapped", False)),
            "canonical_tag": canonical_tag,
            "frame_id": resolved_fid,
            "page_index": resolved_page,
            "loop_index": resolved_loop,
            "source_node": source_node,
            "detected_at_iso": ts_iso,
            "detected_at_ms": ts_ms,
            "updated_at_iso": ts_iso,
            "status": "scanning_active",
            "actual_size": 0,
            "actual_lines": 0,
            "actual_chars": 0,
            "markers_paired": False,
            "all_metrics_match": False,
            "process_accuracy": {},
        }
        traces.append(trace_record)
        if len(traces) > 2500:
            del traces[0]

    project_diagnostics_trace["active_codescan_file"] = trace_record
    project_diagnostics_trace["metadata_driver_active"] = True

    if is_new_detection:
        ev_item = {
            "id": f"ev_cs_{ts_ms}_{len(project_diagnostics_trace.get('lifecycle_events', [])) + 1}",
            "timestamp_iso": ts_iso,
            "timestamp_ms": ts_ms,
            "event_type": "CODE_SCAN_START",
            "loop_index": resolved_loop,
            "page_index": resolved_page,
            "top_line": resolved_ln or int(latest_telemetry.get("current_top_line") or 0),
            "bottom_line": int(latest_telemetry.get("current_bottom_line") or resolved_ln or 0),
            "target_top_line": int(orchestration_state.get("next_target_top") or 0),
            "node_id": source_node,
            "frame_id": resolved_fid,
            "code_scan_start": {
                "path": path_val,
                "type": type_val,
                "size": size_val,
                "lines": lines_val,
                "chars": chars_val,
                "md_line": resolved_ln,
                "part_number": resolved_part,
            },
            "reason": (
                f"CODE_SCAN_START detected at Ln {resolved_ln}: path=\"{path_val}\" "
                f"type=\"{type_val}\" size={size_val} lines={lines_val} chars={chars_val}"
            ),
            "recovery_action": None,
            "downtime_ms": 0,
            "downtime_formatted": None,
        }
        project_diagnostics_trace.setdefault("lifecycle_events", []).append(ev_item)
        if len(project_diagnostics_trace["lifecycle_events"]) > 3000:
            del project_diagnostics_trace["lifecycle_events"][0]

    if persist:
        save_diagnostics_trace(force=True)
    return trace_record


def reassign_codescan_trace_frame_id(
    old_frame_id: str,
    new_frame_id: str,
    persist: bool = True,
) -> None:
    if not old_frame_id or not new_frame_id or old_frame_id == new_frame_id:
        return
    changed = False
    for item in project_diagnostics_trace.get("codescan_start_traces", []):
        if item.get("frame_id") == old_frame_id:
            item["frame_id"] = new_frame_id
            changed = True
    for ev in project_diagnostics_trace.get("lifecycle_events", []):
        if ev.get("frame_id") == old_frame_id:
            ev["frame_id"] = new_frame_id
            changed = True
    if changed and persist:
        save_diagnostics_trace(force=True)


def sync_codescan_verification_to_trace(
    verify_res: Dict[str, Any],
    persist: bool = True,
) -> None:
    """
    Synchronizes live `verify_codescan_file_markers_and_metrics` results (per-file actual vs
    declared `size`, `lines`, `chars`, per-process accuracy, active file, part & bundle progress)
    back into `project_diagnostics_trace.json` and `headless_telemetry_session`.
    """
    if not isinstance(verify_res, dict):
        return
    part_hdr = verify_res.get("part_header_metadata") or {}
    hier = verify_res.get("hierarchical_progress") or {}
    proc_acc = verify_res.get("process_accuracy") or part_hdr.get("process_accuracy") or {}
    bundle_info = hier.get("bundle") or {}

    if part_hdr.get("has_part_header") or part_hdr.get("declared_lines") or part_hdr.get("files_in_part"):
        update_part_metadata_driver_in_trace(part_hdr, persist=False)
    if bundle_info:
        update_bundle_metadata_driver_in_trace(bundle_info, persist=False)
    if proc_acc:
        project_diagnostics_trace["process_accuracy"] = proc_acc
        latest_telemetry["process_accuracy"] = proc_acc

    resolved_part = int(part_hdr.get("part_number") or multipart_bundle_state.get("current_part") or 1)
    for vf in verify_res.get("vfs_files") or []:
        tag_ln = int(vf.get("tag_start_md_line") or vf.get("start_md_line") or 0)
        fids = vf.get("source_frame_ids") or []
        tr = record_code_scan_start_trace(
            {
                "path": vf.get("path", ""),
                "normalized_path": vf.get("normalized_path", ""),
                "type": vf.get("ext") or vf.get("type") or "",
                "size": vf.get("expected_size", 0),
                "lines": vf.get("expected_lines", 0),
                "chars": vf.get("expected_chars", 0),
                "has_all_attributes": ((vf.get("distinct_verification") or {}).get("markers") or {}).get("has_all_start_attributes", True),
            },
            frame_id=fids[0] if fids else None,
            md_line=tag_ln,
            part_number=resolved_part,
            source_node="document_assemble",
            persist=False,
        )
        if tr:
            tr.update({
                "actual_size": int(vf.get("actual_size") or 0),
                "size_delta": int(vf.get("size_delta") or 0),
                "size_matches": bool(vf.get("size_matches", False)),
                "actual_lines": int(vf.get("actual_lines") or 0),
                "line_count_delta": int(vf.get("line_count_delta") or 0),
                "lines_matches": bool(vf.get("lines_matches", False)),
                "actual_chars": int(vf.get("actual_chars") or 0),
                "chars_delta": int(vf.get("chars_delta") or 0),
                "chars_matches": bool(vf.get("chars_matches", False)),
                "markers_paired": bool(vf.get("markers_paired", False)),
                "all_metrics_match": bool(vf.get("all_metrics_match", False)),
                "end_md_line": int(vf.get("end_md_line") or 0),
                "source_frame_ids": fids,
                "status": vf.get("lifecycle_status", "scanning_active"),
                "process_accuracy": vf.get("process_accuracy") or proc_acc,
            })

    active_compact = hier.get("active_file")
    if active_compact:
        project_diagnostics_trace["active_codescan_file"] = active_compact

    if hasattr(headless_telemetry_session, "__setitem__"):
        headless_telemetry_session["bundle_progress"] = bundle_info
        headless_telemetry_session["part_progress"] = hier.get("part") or {}
        headless_telemetry_session["active_codescan_file"] = active_compact
        headless_telemetry_session["process_accuracy"] = proc_acc

    if persist:
        save_diagnostics_trace(force=True)


def ensure_diagnostics_trace_backfilled() -> Dict[str, Any]:
    """
    Ensures project_diagnostics_trace has full historical coverage from the very first frame
    (Line 1 OCR acquisition) through all captured frames in state.captured_frames, automatically
    detecting historical loop stops & restarts from inter-frame timestamp gaps (> 90s).
    """
    global total_dag2_loops_executed
    pid = get_current_project_id()
    proj = None
    try:
        proj = db.get_project(pid) if pid else db.get_active_project()
    except Exception:
        pass
    proj_is_completed = str((proj or {}).get("status") or "").lower() == "completed"

    if pid and project_diagnostics_trace.get("project_id") not in (None, pid):
        # Switched project: preserve bundle_metadata_driver ONLY across parts of the same bundle and hydrate active part driver
        hydrated_part = _hydrate_part_driver_for_project(pid)
        cand_b_drv = dict(project_diagnostics_trace.get("bundle_metadata_driver") or {})
        proj_ref_b = (
            (proj or {}).get("bundle_name")
            or (proj or {}).get("bundle_id")
            or (proj or {}).get("part_file_name")
            or (proj or {}).get("name")
            or ""
        )
        b_drv_ref = cand_b_drv.get("bundle_name") or cand_b_drv.get("name") or cand_b_drv.get("bundle_id") or ""
        existing_b_drv = (
            cand_b_drv
            if (cand_b_drv and proj_ref_b and (not b_drv_ref or _identifiers_match_same_bundle(proj_ref_b, b_drv_ref)))
            else {}
        )
        project_diagnostics_trace.update({
            "project_id": pid,
            "project_name": (proj or {}).get("name") or f"Project {pid}",
            "target_total_lines": int((proj or {}).get("target_total_lines") or hydrated_part.get("declared_lines") or 0),
            "first_line_acquired_at_iso": None,
            "first_line_acquired_at_ms": None,
            "first_frame_id": None,
            "last_line_acquired_at_iso": None,
            "last_line_acquired_at_ms": None,
            "last_frame_id": None,
            "highest_line_acquired": 0,
            "completed_at_iso": None,
            "completed_at_ms": None,
            "is_completed": proj_is_completed,
            "current_status": "COMPLETED" if proj_is_completed else "RUNNING",
            "last_stop_at_iso": None,
            "last_stop_at_ms": None,
            "last_stop_reason": None,
            "backfilled_up_to_frame_count": 0,
            "metadata_driver_active": bool(existing_b_drv or hydrated_part),
            "bundle_metadata_driver": existing_b_drv,
            "part_metadata_driver": hydrated_part,
            "codescan_start_traces": [],
            "active_codescan_file": None,
            "process_accuracy": {},
            "stop_and_restart_log": [],
            "loop_runs": [],
            "lifecycle_events": [],
        })
    elif pid and not project_diagnostics_trace.get("project_id"):
        project_diagnostics_trace["project_id"] = pid
        if not project_diagnostics_trace.get("part_metadata_driver"):
            hp = _hydrate_part_driver_for_project(pid)
            if hp:
                project_diagnostics_trace["part_metadata_driver"] = hp
                project_diagnostics_trace["metadata_driver_active"] = True

    if proj:
        project_diagnostics_trace["project_name"] = proj.get("name") or proj.get("filename") or f"Project {pid}"
        if proj.get("target_total_lines"):
            project_diagnostics_trace["target_total_lines"] = int(proj["target_total_lines"])
        if not proj_is_completed and project_diagnostics_trace.get("is_completed"):
            max_cur_ln = max(document_lines.keys(), default=0) if document_lines else 0
            tgt_ln = int(proj.get("target_total_lines") or latest_telemetry.get("target_total_lines") or 0)
            if tgt_ln > 0 and max_cur_ln < tgt_ln - 3:
                project_diagnostics_trace["is_completed"] = False
                if project_diagnostics_trace.get("current_status") == "COMPLETED":
                    project_diagnostics_trace["current_status"] = "IDLE"

    target_lines = int(
        latest_telemetry.get("target_total_lines")
        or project_diagnostics_trace.get("target_total_lines")
        or 0
    )
    if target_lines > 0:
        project_diagnostics_trace["target_total_lines"] = target_lines

    if not captured_frames:
        return project_diagnostics_trace

    sorted_frames = sorted(
        captured_frames.values(),
        key=lambda f: (f.get("page_index", 0) or 0, f.get("top_line", 0) or 0, f.get("created_at") or "")
    )
    first_f = sorted_frames[0]
    last_f = sorted_frames[-1]

    first_ts_iso = first_f.get("created_at")
    first_ts_ms = _parse_iso_to_ms(first_ts_iso)
    if first_ts_ms:
        # Project start is ~40s before the first frame finishes OCR
        est_start_ms = first_ts_ms - 42000
        est_start_iso = datetime.fromtimestamp(est_start_ms / 1000.0).isoformat()
        cur_start_ms = project_diagnostics_trace.get("project_started_at_ms")
        if not cur_start_ms or est_start_ms < cur_start_ms:
            project_diagnostics_trace["project_started_at_ms"] = est_start_ms
            project_diagnostics_trace["project_started_at_iso"] = est_start_iso
        if not project_diagnostics_trace.get("first_line_acquired_at_ms") or first_ts_ms < project_diagnostics_trace["first_line_acquired_at_ms"]:
            project_diagnostics_trace["first_line_acquired_at_ms"] = first_ts_ms
            project_diagnostics_trace["first_line_acquired_at_iso"] = first_ts_iso
            project_diagnostics_trace["first_frame_id"] = first_f.get("frame_id")

    last_ts_iso = last_f.get("created_at")
    last_ts_ms = _parse_iso_to_ms(last_ts_iso)
    max_bot = max((f.get("bottom_line", 0) or 0) for f in sorted_frames)
    if last_ts_ms:
        project_diagnostics_trace["last_line_acquired_at_ms"] = last_ts_ms
        project_diagnostics_trace["last_line_acquired_at_iso"] = last_ts_iso
        project_diagnostics_trace["last_frame_id"] = last_f.get("frame_id")
    project_diagnostics_trace["highest_line_acquired"] = max(
        int(project_diagnostics_trace.get("highest_line_acquired", 0) or 0),
        max_bot
    )

    # Backfill historical loop runs and stop/restart events from captured_frames if not yet backfilled
    existing_runs = project_diagnostics_trace.get("loop_runs", [])
    existing_pages = {r.get("page_index") for r in existing_runs if r.get("page_index")}
    if len(existing_runs) < len(sorted_frames) and project_diagnostics_trace.get("backfilled_up_to_frame_count", 0) < len(sorted_frames):
        # Map any detailed dag2_loop_history records by top_line
        hist_by_top = {}
        for h in dag2_loop_history:
            for nd in h.get("nodes", []):
                if nd.get("node_id") == "frame_ocr":
                    tl = nd.get("details", {}).get("top_line")
                    if tl:
                        hist_by_top[tl] = h

        rebuilt_runs = list(existing_runs)
        rebuilt_events = list(project_diagnostics_trace.get("stop_and_restart_log", []))
        has_init_ev = any(e.get("event_type") == "PROJECT_INIT_START" for e in rebuilt_events)
        if not has_init_ev and first_ts_ms:
            init_ms = project_diagnostics_trace["project_started_at_ms"]
            init_iso = project_diagnostics_trace["project_started_at_iso"]
            rebuilt_events.insert(0, {
                "id": f"ev_init_{init_ms}",
                "timestamp_iso": init_iso,
                "timestamp_ms": init_ms,
                "event_type": "PROJECT_INIT_START",
                "loop_index": 1,
                "page_index": 1,
                "top_line": 1,
                "bottom_line": first_f.get("bottom_line", 24),
                "target_top_line": 1,
                "node_id": "init_end",
                "reason": f"Project started & initialized at Line 1 (Target EOF: {target_lines or 23000} lines)",
                "recovery_action": None,
                "downtime_ms": 0,
                "downtime_formatted": None
            })
            rebuilt_events.insert(1, {
                "id": f"ev_first_ocr_{first_ts_ms}",
                "timestamp_iso": first_ts_iso,
                "timestamp_ms": first_ts_ms,
                "event_type": "FIRST_LINE_OCR_ACQUIRED",
                "loop_index": 1,
                "page_index": 1,
                "top_line": first_f.get("top_line", 1),
                "bottom_line": first_f.get("bottom_line", 24),
                "target_top_line": (first_f.get("bottom_line", 24) or 24) + 1,
                "node_id": "local_ai_ocr",
                "reason": f"First page OCR acquired ({first_f.get('frame_id')}: Lines {first_f.get('top_line', 1)}..{first_f.get('bottom_line', 24)})",
                "recovery_action": None,
                "downtime_ms": 0,
                "downtime_formatted": None
            })

        existing_stop_pages = {e.get("page_index") for e in rebuilt_events if e.get("event_type") == "LOOP_STOPPED"}
        prev_f_ms = None
        prev_f = None

        for idx, f in enumerate(sorted_frames, start=1):
            p_idx = f.get("page_index") or idx
            t_line = f.get("top_line", 0)
            b_line = f.get("bottom_line", 0)
            ext_cnt = f.get("extracted_line_count", 0)
            f_iso = f.get("created_at")
            f_ms = _parse_iso_to_ms(f_iso) or int(time.time() * 1000)

            # Check if there was a loop stop (> 90s gap between consecutive frames)
            if prev_f_ms is not None and (f_ms - prev_f_ms) > 90000:
                prev_p = (prev_f.get("page_index") or (idx - 1)) if prev_f else (idx - 1)
                if prev_p not in existing_stop_pages:
                    gap_ms = f_ms - prev_f_ms
                    stop_ms = prev_f_ms + 12000
                    restart_ms = max(stop_ms + 1000, f_ms - 38000)
                    downtime = max(1000, restart_ms - stop_ms)
                    prev_t = prev_f.get("top_line", 0) if prev_f else 0
                    prev_b = prev_f.get("bottom_line", 0) if prev_f else 0
                    prev_ext = prev_f.get("extracted_line_count", 0) if prev_f else 0
                    prev_span = (prev_b - prev_t + 1) if (prev_b and prev_t) else 24

                    if prev_ext > 0 and abs(prev_span - prev_ext) >= 3:
                        stop_reason = (
                            f"Wrapped-line gutter projection discrepancy on Page {prev_p} (Lines {prev_t}..{prev_b}, "
                            f"OCR extracted {prev_ext} lines vs projected span {prev_span}) caused Node 6 (arrow_down) "
                            f"to fail aligning Target Line {prev_b + 1}"
                        )
                    elif prev_b and t_line != (prev_b + 1):
                        stop_reason = (
                            f"Node 6 (arrow_down) viewport alignment halted after Page {prev_p}: "
                            f"expected Target Line {prev_b + 1} at top, settled at Line {t_line}"
                        )
                    else:
                        stop_reason = (
                            f"Node 6 (arrow_down) exhausted max adjustment attempts aligning Target Line {prev_b + 1} "
                            f"after Page {prev_p} (Lines {prev_t}..{prev_b})"
                        )

                    rebuilt_events.append({
                        "id": f"ev_hist_stop_{stop_ms}",
                        "timestamp_iso": datetime.fromtimestamp(stop_ms / 1000.0).isoformat(),
                        "timestamp_ms": stop_ms,
                        "event_type": "LOOP_STOPPED",
                        "loop_index": prev_p,
                        "page_index": prev_p,
                        "top_line": prev_t,
                        "bottom_line": prev_b,
                        "target_top_line": prev_b + 1,
                        "node_id": "arrow_down",
                        "reason": stop_reason,
                        "recovery_action": "Awaited manual 'Run Loop' or Node 6 alignment retry",
                        "downtime_ms": downtime,
                        "downtime_formatted": _fmt_dur_trace(downtime)
                    })
                    rebuilt_events.append({
                        "id": f"ev_hist_restart_{restart_ms}",
                        "timestamp_iso": datetime.fromtimestamp(restart_ms / 1000.0).isoformat(),
                        "timestamp_ms": restart_ms,
                        "event_type": "LOOP_RESTARTED",
                        "loop_index": p_idx,
                        "page_index": p_idx,
                        "top_line": t_line,
                        "bottom_line": b_line,
                        "target_top_line": t_line,
                        "node_id": "frame_acquire",
                        "reason": f"DAG Loop restarted at Page {p_idx} (Line {t_line}) after {_fmt_dur_trace(downtime)} stop",
                        "recovery_action": f"Resumed capture at Line {t_line}..{b_line}",
                        "downtime_ms": downtime,
                        "downtime_formatted": _fmt_dur_trace(downtime)
                    })
                    existing_stop_pages.add(prev_p)

            if p_idx not in existing_pages:
                h_match = hist_by_top.get(t_line)
                if h_match:
                    dur_ms = int(h_match.get("duration_ms", 42000) or 42000)
                    st_ms = int(h_match.get("started_at_ms") or (f_ms - dur_ms))
                    fn_ms = int(h_match.get("finished_at_ms") or f_ms)
                    nds = {n.get("node_id"): n.get("duration_ms", 0) for n in h_match.get("nodes", [])}
                else:
                    dur_ms = int((f_ms - prev_f_ms) if (prev_f_ms and 15000 <= (f_ms - prev_f_ms) <= 85000) else 44000)
                    st_ms = f_ms - dur_ms
                    fn_ms = f_ms
                    nds = {
                        "frame_acquire": 420,
                        "local_ai_ocr": max(10000, dur_ms - 5200),
                        "frame_ocr": 260,
                        "arrow_down": 4100,
                        "verification_trigger": 220,
                        "document_assemble": 180
                    }

                rebuilt_runs.append({
                    "loop_index": p_idx,
                    "loop_id": f"loop_{p_idx:04d}",
                    "page_index": p_idx,
                    "frame_id": f.get("frame_id"),
                    "top_line": t_line,
                    "bottom_line": b_line,
                    "target_next_top": (b_line + 1) if b_line else 0,
                    "extracted_lines": ext_cnt,
                    "started_at_iso": datetime.fromtimestamp(st_ms / 1000.0).isoformat(),
                    "started_at_ms": st_ms,
                    "finished_at_iso": datetime.fromtimestamp(fn_ms / 1000.0).isoformat(),
                    "finished_at_ms": fn_ms,
                    "duration_ms": dur_ms,
                    "duration_formatted": _fmt_dur_trace(dur_ms),
                    "status": "success",
                    "failed_node": None,
                    "error_reason": None,
                    "recovery_applied": None,
                    "arrows_pressed": f.get("arrow_count", 24),
                    "node_timings": nds
                })
                existing_pages.add(p_idx)

            prev_f_ms = f_ms
            prev_f = f

        rebuilt_runs.sort(key=lambda r: (r.get("loop_index", 0), r.get("started_at_ms", 0)))
        rebuilt_events.sort(key=lambda e: e.get("timestamp_ms", 0))
        project_diagnostics_trace["loop_runs"] = rebuilt_runs[-2000:]
        project_diagnostics_trace["stop_and_restart_log"] = rebuilt_events[-1500:]
        project_diagnostics_trace["total_stops"] = sum(1 for e in rebuilt_events if e.get("event_type") == "LOOP_STOPPED")
        project_diagnostics_trace["total_manual_restarts"] = sum(1 for e in rebuilt_events if e.get("event_type") == "LOOP_RESTARTED")
        project_diagnostics_trace["total_downtime_ms"] = sum((e.get("downtime_ms", 0) or 0) for e in rebuilt_events if e.get("event_type") == "LOOP_RESTARTED")
        project_diagnostics_trace["backfilled_up_to_frame_count"] = len(sorted_frames)
        if rebuilt_runs:
            total_dag2_loops_executed = max(total_dag2_loops_executed, max((r.get("loop_index", 0) or 0) for r in rebuilt_runs))
        save_diagnostics_trace()

    return project_diagnostics_trace

def record_dag2_loop_result(loop_record: Dict[str, Any]) -> None:
    dag2_loop_history.append(loop_record)
    if len(dag2_loop_history) > 200:
        del dag2_loop_history[0]

    # Also record in full project_diagnostics_trace
    try:
        ensure_diagnostics_trace_backfilled()
        l_idx = int(loop_record.get("loop_index") or next_dag2_loop_index())
        st_ms = int(loop_record.get("started_at_ms") or int(time.time() * 1000))
        fn_ms = int(loop_record.get("finished_at_ms") or int(time.time() * 1000))
        dur_ms = int(loop_record.get("duration_ms") or max(1, fn_ms - st_ms))
        status = loop_record.get("status", "success")
        nodes_list = loop_record.get("nodes", [])
        nds = {n.get("node_id"): n.get("duration_ms", 0) for n in nodes_list if n.get("node_id")}

        t_line = 0
        b_line = 0
        ext_cnt = 0
        arr_cnt = 0
        failed_node = loop_record.get("failed_node")
        error_reason = loop_record.get("error_reason")

        for n in nodes_list:
            nid = n.get("node_id")
            det = n.get("details", {}) or {}
            if nid == "frame_ocr":
                t_line = det.get("top_line") or t_line
                b_line = det.get("bottom_line") or b_line
                ext_cnt = det.get("extracted_lines") or ext_cnt
            elif nid == "local_ai_ocr" and not ext_cnt:
                ext_cnt = det.get("lines_count") or ext_cnt
            elif nid == "arrow_down":
                arr_cnt = det.get("arrow_keys_pressed") or arr_cnt
            if n.get("status") in ("error", "prevented") and not failed_node:
                failed_node = nid
                error_reason = det.get("error") or n.get("error") or error_reason

        if not t_line:
            t_line = latest_telemetry.get("current_top_line") or orchestration_state.get("top_line") or 0
        if not b_line:
            b_line = latest_telemetry.get("current_bottom_line") or orchestration_state.get("bottom_line") or 0

        p_idx = len(captured_frames) if status == "success" else (len(captured_frames) + 1)
        fid = orchestration_state.get("last_acquired_frame_id") or dag_state.get("nodes", {}).get("frame_acquire", {}).get("frame_id")

        if t_line == 1 and not project_diagnostics_trace.get("first_line_acquired_at_ms"):
            project_diagnostics_trace["first_line_acquired_at_ms"] = fn_ms
            project_diagnostics_trace["first_line_acquired_at_iso"] = datetime.fromtimestamp(fn_ms / 1000.0).isoformat()
            project_diagnostics_trace["first_frame_id"] = fid
            record_diagnostics_trace_event(
                event_type="FIRST_LINE_OCR_ACQUIRED",
                reason=f"First line of code OCR acquired (Lines {t_line}..{b_line})",
                loop_index=l_idx,
                page_index=p_idx,
                top_line=t_line,
                bottom_line=b_line,
                node_id="local_ai_ocr",
                timestamp_ms=fn_ms,
                persist=False
            )

        if b_line > 0:
            project_diagnostics_trace["last_line_acquired_at_ms"] = fn_ms
            project_diagnostics_trace["last_line_acquired_at_iso"] = datetime.fromtimestamp(fn_ms / 1000.0).isoformat()
            project_diagnostics_trace["last_frame_id"] = fid
            project_diagnostics_trace["highest_line_acquired"] = max(
                int(project_diagnostics_trace.get("highest_line_acquired", 0) or 0),
                b_line
            )

        page_cs_starts = [
            {
                "md_line": s.get("md_line"),
                "path": s.get("path"),
                "type": s.get("type"),
                "size": s.get("size"),
                "lines": s.get("lines"),
                "chars": s.get("chars"),
            }
            for s in project_diagnostics_trace.get("codescan_start_traces", [])
            if (fid and s.get("frame_id") == fid)
            or (t_line and b_line and t_line <= int(s.get("md_line") or 0) <= b_line)
        ]

        run_entry = {
            "loop_index": l_idx,
            "loop_id": loop_record.get("loop_id") or f"loop_{l_idx:04d}",
            "page_index": p_idx,
            "frame_id": fid,
            "top_line": t_line,
            "bottom_line": b_line,
            "target_next_top": (b_line + 1) if b_line else 0,
            "extracted_lines": ext_cnt,
            "started_at_iso": datetime.fromtimestamp(st_ms / 1000.0).isoformat(),
            "started_at_ms": st_ms,
            "finished_at_iso": datetime.fromtimestamp(fn_ms / 1000.0).isoformat(),
            "finished_at_ms": fn_ms,
            "duration_ms": dur_ms,
            "duration_formatted": _fmt_dur_trace(dur_ms),
            "status": status,
            "failed_node": failed_node,
            "error_reason": error_reason,
            "recovery_applied": loop_record.get("recovery_applied"),
            "arrows_pressed": arr_cnt,
            "codescan_starts_in_page": page_cs_starts,
            "active_codescan_file": project_diagnostics_trace.get("active_codescan_file"),
            "process_accuracy": project_diagnostics_trace.get("process_accuracy") or latest_telemetry.get("process_accuracy") or {},
            "node_timings": nds
        }
        project_diagnostics_trace["loop_runs"].append(run_entry)
        if len(project_diagnostics_trace["loop_runs"]) > 2000:
            del project_diagnostics_trace["loop_runs"][0]
        project_diagnostics_trace["backfilled_up_to_frame_count"] = len(captured_frames)
        save_diagnostics_trace()
    except Exception as e:
        print(f"[record_dag2_loop_result] Diagnostics trace error: {e}")

def get_project_diagnostics_trace() -> Dict[str, Any]:
    ensure_diagnostics_trace_backfilled()
    runs = project_diagnostics_trace.get("loop_runs", [])
    succ_runs = [r for r in runs if r.get("status") in ("success", "completed", "auto_recovered")]
    fail_runs = [r for r in runs if r.get("status") in ("error", "prevented", "failed")]
    rec_runs = [r for r in runs if r.get("recovery_applied") or r.get("status") == "auto_recovered"]
    avg_dur = int(round(sum((r.get("duration_ms", 0) or 0) for r in succ_runs) / max(1, len(succ_runs)))) if succ_runs else 0

    target_total = int(
        latest_telemetry.get("target_total_lines")
        or project_diagnostics_trace.get("target_total_lines")
        or (project_diagnostics_trace.get("part_metadata_driver") or {}).get("declared_lines")
        or 0
    )
    highest_line = max(
        int(project_diagnostics_trace.get("highest_line_acquired", 0) or 0),
        int(latest_telemetry.get("current_bottom_line", 0) or 0),
        max(document_lines.keys(), default=0) if document_lines else 0
    )
    comp_pct = round(min(100.0, (highest_line / target_total) * 100.0), 2) if target_total > 0 else 0.0

    start_ms = project_diagnostics_trace.get("project_started_at_ms")
    end_ms = project_diagnostics_trace.get("completed_at_ms") or int(time.time() * 1000)
    elapsed_ms = max(0, end_ms - start_ms) if start_ms else 0
    downtime_ms = int(project_diagnostics_trace.get("total_downtime_ms", 0) or 0)
    active_ms = max(0, elapsed_ms - downtime_ms)
    cs_traces = project_diagnostics_trace.get("codescan_start_traces", [])

    return {
        **project_diagnostics_trace,
        "target_total_lines": target_total,
        "highest_line_acquired": highest_line,
        "total_captured_frames": len(captured_frames),
        "total_assembled_lines": len(document_lines),
        "completion_percent": comp_pct,
        "codescan_starts_count": len(cs_traces),
        "loop_running": bool(getattr(sys.modules[__name__], "capture_loop_running", False)),
        "summary_metrics": {
            "total_loop_runs": len(runs),
            "successful_runs": len(succ_runs),
            "failed_runs": len(fail_runs),
            "auto_recovered_runs": len(rec_runs),
            "total_codescan_starts": len(cs_traces),
            "total_stops": int(project_diagnostics_trace.get("total_stops", 0) or 0),
            "total_manual_restarts": int(project_diagnostics_trace.get("total_manual_restarts", 0) or 0),
            "total_auto_recoveries": int(project_diagnostics_trace.get("total_auto_recoveries", 0) or 0),
            "total_elapsed_ms": elapsed_ms,
            "total_elapsed_formatted": _fmt_dur_trace(elapsed_ms),
            "total_active_ms": active_ms,
            "total_active_formatted": _fmt_dur_trace(active_ms),
            "total_downtime_ms": downtime_ms,
            "total_downtime_formatted": _fmt_dur_trace(downtime_ms),
            "avg_loop_duration_ms": avg_dur,
            "avg_loop_duration_formatted": _fmt_dur_trace(avg_dur)
        }
    }

def get_dag2_loop_history() -> List[Dict[str, Any]]:
    return list(dag2_loop_history)

def clear_dag2_loop_history() -> None:
    dag2_loop_history.clear()

dag_state: Dict[str, Any] = {
    "groups": {
        "markdown_file_change": {
            "id": "markdown_file_change",
            "title": "Bundle Detect & Map Capture",
            "description": "Discovers bundle parts and consolidated [project]_map.md (0), captures _map.md with closed-loop gutter positioning & immediate Up-Arrow 0-gap verification before OCR (0b + 0p), extracts nested per-part directoryStructure ranges (0c), and populates nested code_scan_index & 4-tier validation for every part (0d)",
            "nodes": ["markdown_file_change", "part_metadata_scan", "map_position_verify", "part_directory_structure", "part_codescan_index"],
            "status": "idle",
            "progress": None
        },
        "initialize": {
            "id": "initialize",
            "title": "Initialize",
            "description": "Auto-calibrates total lines via EOF Ctrl+End and verifies return to Line 1",
            "nodes": ["init_end", "reset_home"],
            "status": "idle",
            "progress": None
        },
        "capture_entire_markdown": {
            "id": "capture_entire_markdown",
            "title": "Screen Capture & AI OCR",
            "description": "Acquires screen frames and extracts verbatim markdown with local vision model",
            "nodes": ["frame_acquire", "local_ai_ocr"],
            "status": "idle",
            "progress": None
        },
        "position_navigation": {
            "id": "position_navigation",
            "title": "Line Positioning & Navigation",
            "description": "Gutter OCR boundary detection, file heading & CODESCAN marker cataloging, and down-arrow viewport alignment",
            "nodes": ["frame_ocr", "file_marker_detect", "arrow_down"],
            "status": "idle",
            "progress": None
        },
        "verify_assemble": {
            "id": "verify_assemble",
            "title": "Verify & Assemble",
            "description": "Recaptures frame to verify top line position, evaluates qualifiers, and reconstructs master document",
            "nodes": ["verification_trigger", "document_assemble", "batch_frames_ocr"],
            "status": "idle",
            "progress": None
        },
        "post_capture_analyzer": {
            "id": "post_capture_analyzer",
            "title": "Post-Capture Analyzer & Sandbox VFS",
            "description": "Parses CODESCAN_FILE_START/END tags into VFS tree, validates AST/TypeScript compilation in memfs with auto-healing, and materializes sandbox workspace for Monaco IDE",
            "nodes": ["markdown_tag_parser", "ast_compiler_validator", "sandbox_ide"],
            "status": "idle",
            "progress": None
        },
        "troubleshooting": {
            "id": "troubleshooting",
            "title": "R · Autonomous Halt & Surface Recovery",
            "description": "Closed-loop autonomous remediation detour: R.1 Halt Diagnostics & Circuit Breaker -> R.2 Auth/Display/Target-File & Surface Recovery (1-attempt PIN 2992 guard) -> R.3 Frontier Realign & Autonomous Resume.",
            "nodes": ["halt_diagnostics", "troubleshoot_recovery", "auto_resume_handoff"],
            "status": "idle",
            "progress": None
        }
    },
    "semaphore_group2_to_3": True,
    "semaphore_group3_to_4": True,
    "semaphore_status": "open",
    "semaphore_group2_to_3_status": "open",
    "semaphore_group3_to_4_status": "open",
    "nodes": {
        "markdown_file_change": {
            "id": "markdown_file_change",
            "group": "markdown_file_change",
            "title": "0. Bundle Detect (Parts & _map.md Queue)",
            "description": "Catalogs the Teams/OneDrive folder to differentiate the consolidated [project]_map.md file from _part#.md files, builds the MD 1 / N queue, and transitions between headerless parts.",
            "status": "idle",
            "mode": "scan_folder",
            "current_part": 1,
            "total_parts": 1,
            "part_progress_label": "MD 1 / 1",
            "active_file_name": None,
            "next_file_name": None,
            "map_file_name": None,
            "map_files": [],
            "detected_files": [],
            "predetermined_parts": [],
            "bundle_totals": {},
            "bundle_completed": False,
            "fullscreen_verified": False,
            "dark_mode_verified": False,
            "evaluator": None,
            "healing_step": None,
            "telemetry_insight": None,
            "timings": None,
            "dag_context": None,
            "trace_insights": None,
            "started_at": None,
            "finished_at": None,
            "duration_ms": None,
            "is_active": False,
            "config": {
                "mode": "auto",
                "reopen_editor": True,
                "ensure_fullscreen": True,
                "ensure_dark_mode": True,
                "ensure_edit_mode": True,
                "auto_handoff_phase1": True,
                "auto_handoff_phase3_on_bundle_complete": True
            }
        },
        "part_metadata_scan": {
            "id": "part_metadata_scan",
            "group": "markdown_file_change",
            "title": "0b. Map Capture & Part Headers (_map.md)",
            "description": "Opens the consolidated [project]_map.md file once, captures its <!-- CODESCAN_MAP_START --> ... <!-- CODESCAN_MAP_END --> JSON schema, extracts all part headers (fileName, part n of x, filesInPart, totalProjectFiles, partSize, partTotalLines, partTotalChars), then chains into Node 0c and Node 0d.",
            "status": "idle",
            "triggered": False,
            "skipped": False,
            "map_file_name": "",
            "map_files_scanned": [],
            "map_frames_captured": 0,
            "map_end_line": 0,
            "bundle_map_schema_version": "",
            "current_scanning_part": 0,
            "current_attempt": 0,
            "max_retries_per_part": 6,
            "total_parts": 1,
            "verified_parts_count": 0,
            "failed_parts_count": 0,
            "total_retries": 0,
            "bundle_map_summary": None,
            "parts_metadata": [],
            "bundle_totals": {},
            "evaluator": None,
            "healing_step": None,
            "telemetry_insight": None,
            "timings": None,
            "dag_context": None,
            "trace_insights": None,
            "started_at": None,
            "finished_at": None,
            "duration_ms": None,
            "is_active": False,
            "config": {
                "only_when_multipart": True,
                "max_retries_per_part": 6,
                "base_wait_s": 1.5,
                "max_map_pages": 2000,
                "reopen_target_part": True,
                "force_rescan_verified": False,
                "reuse_parsed_map_json": True,
                "persist_map_frames": True
            }
        },
        "map_position_verify": {
            "id": "map_position_verify",
            "group": "markdown_file_change",
            "title": "0p. Map Position Verify & 0-Gap Gate",
            "description": "Closed-loop gutter position verifier & immediate Up-Arrow repositioner for `_map.md` captures. Computes exact gap_count across 1..EOF and enforces a hard 0-gap gate before OCR proceeds.",
            "status": "idle",
            "map_file_name": "",
            "pages_verified": 0,
            "eof_line": 0,
            "current_top_line": 0,
            "current_bottom_line": 0,
            "gap_count": 0,
            "missing_lines_count": 0,
            "gap_ranges": [],
            "reposition_count": 0,
            "surgical_fills_count": 0,
            "coverage_pct": 0.0,
            "pre_ocr_gate_passed": False,
            "evaluator": None,
            "healing_step": None,
            "telemetry_insight": None,
            "timings": None,
            "dag_context": None,
            "trace_insights": None,
            "started_at": None,
            "finished_at": None,
            "duration_ms": None,
            "is_active": False,
            "config": {
                "require_zero_gaps_before_ocr": True,
                "max_reposition_attempts": 10,
                "surgical_gap_fill_enabled": True
            }
        },
        "part_directory_structure": {
            "id": "part_directory_structure",
            "group": "markdown_file_change",
            "title": "0c. Map Directory Structure (Files & Ranges)",
            "description": "Extracts each part's nested directoryStructure (folders, files, startLine, endLine) from the consolidated _map.md JSON schema, persists per-part trees to SQLite, and expands sidebar chevrons.",
            "status": "idle",
            "current_part": 0,
            "total_parts": 1,
            "parts_processed_count": 0,
            "matched_parts_count": 0,
            "total_directory_files": 0,
            "latest_file_ranges": [],
            "parts_directory_structure": [],
            "evaluator": None,
            "healing_step": None,
            "telemetry_insight": None,
            "timings": None,
            "dag_context": None,
            "trace_insights": None,
            "started_at": None,
            "finished_at": None,
            "duration_ms": None,
            "is_active": False,
            "config": {
                "correlate_with_header": True,
                "require_line_ranges": True
            }
        },
        "part_codescan_index": {
            "id": "part_codescan_index",
            "group": "markdown_file_change",
            "title": "0d. Map CODESCAN_INDEX & Validate",
            "description": "Extracts each file's nested code_scan_index (#, path, lines, bytes) and line bounds from _map.md, validates all parts against their headers & directoryStructure, persists per-part indexes to SQLite, and hands off to Phase I.",
            "status": "idle",
            "current_part": 0,
            "total_parts": 1,
            "indexed_parts_count": 0,
            "map_frames_captured": 0,
            "total_indexed_files": 0,
            "stop_gate_active": False,
            "last_stop_gate_reason": "",
            "last_index_end_line": 0,
            "has_next_part": False,
            "next_part_number": None,
            "parts_index_summary": [],
            "evaluator": None,
            "healing_step": None,
            "telemetry_insight": None,
            "timings": None,
            "dag_context": None,
            "trace_insights": None,
            "started_at": None,
            "finished_at": None,
            "duration_ms": None,
            "is_active": False,
            "config": {
                "stop_at_codescan_map_end": True,
                "correlate_directory_structure": True
            }
        },
        "init_end": {
            "id": "init_end",
            "group": "initialize",
            "title": "1. Determine Total Lines (Ctrl+End)",
            "description": "Send HID Ctrl+End, verify gutter position at EOF, display total lines by OCR of last line of EOF.",
            "status": "idle",
            "total_lines": 0,
            "evaluator": None,
            "healing_step": None,
            "telemetry_insight": None,
            "timings": None,
            "dag_context": None,
            "trace_insights": None,
            "started_at": None,
            "finished_at": None,
            "duration_ms": None,
            "is_active": False,
            "config": {
                "key1": 113,
                "key2": 123,
                "settle_delay_ms": 1200,
                "manual_total_lines": 0
            }
        },
        "reset_home": {
            "id": "reset_home",
            "group": "initialize",
            "title": "2. Return to Line 1 (Ctrl+Home)",
            "description": "Send HID Ctrl+Home to return to line 1, verify line 1 is in the top position in gutter.",
            "status": "idle",
            "verified": False,
            "evaluator": None,
            "healing_step": None,
            "telemetry_insight": None,
            "timings": None,
            "dag_context": None,
            "trace_insights": None,
            "started_at": None,
            "finished_at": None,
            "duration_ms": None,
            "is_active": False,
            "config": {
                "key1": 113,
                "key2": 122,
                "settle_delay_ms": 1000,
                "expected_line": 1
            }
        },
        "frame_acquire": {
            "id": "frame_acquire",
            "group": "capture_entire_markdown",
            "title": "3. Screen Capture & Acquisition",
            "description": "Capture high-resolution screenshot frame from external device display and save raw image.",
            "status": "idle",
            "page": 1,
            "evaluator": None,
            "healing_step": None,
            "telemetry_insight": None,
            "timings": None,
            "dag_context": None,
            "trace_insights": None,
            "started_at": None,
            "finished_at": None,
            "duration_ms": None,
            "is_active": False,
            "config": {
                "mode": "desktop",
                "guard_keyboard": False,
                "fast_mode": True,
                "settle_delay_ms": 40,
                "save_frame": True
            }
        },
        "local_ai_ocr": {
            "id": "local_ai_ocr",
            "group": "capture_entire_markdown",
            "title": "4. Local AI Model OCR (MiniCPM-V)",
            "description": "Executes local MiniCPM-V multimodal vision model in Ollama to extract markdown code lines verbatim.",
            "status": "idle",
            "extracted_text": "",
            "preview_text": "",
            "lines_count": 0,
            "char_count": 0,
            "model_used": "MiniCPM-V (Ollama)",
            "evaluator": None,
            "healing_step": None,
            "telemetry_insight": None,
            "timings": None,
            "dag_context": None,
            "trace_insights": None,
            "started_at": None,
            "finished_at": None,
            "duration_ms": None,
            "is_active": False,
            "config": {
                "engine": "ollama:minicpm-v",
                "model": "minicpm-v:latest",
                "show_raw_text": False
            }
        },
        "frame_ocr": {
            "id": "frame_ocr",
            "group": "position_navigation",
            "title": "5. OCR & Gutter Extraction",
            "description": "Run OCR worker on acquired screen frame: extract gutter line numbers, top/bottom bounds, and document text.",
            "status": "idle",
            "top_line": 0,
            "bottom_line": 0,
            "extracted_line_count": 0,
            "evaluator": None,
            "healing_step": None,
            "telemetry_insight": None,
            "timings": None,
            "dag_context": None,
            "trace_insights": None,
            "started_at": None,
            "finished_at": None,
            "duration_ms": None,
            "is_active": False,
            "config": {
                "engine": "local:rapidocr",
                "ocr_worker_timeout_s": 15,
                "min_confidence": 0.8
            }
        },
        "file_marker_detect": {
            "id": "file_marker_detect",
            "group": "position_navigation",
            "title": "5b. File Marker & CODESCAN Attributes",
            "description": "Detects `### <num>. `<path>`` file headings after `## File Contents`, captures `<!-- CODESCAN_FILE_START -->` attributes (`path`/`patth`, `type`, `size`, `lines`, `chars`), links screenshot frames, and tracks the active bundle page & file live.",
            "status": "idle",
            "project_id": "",
            "part_number": 1,
            "total_parts": 1,
            "part_file_name": "",
            "files_in_part": 0,
            "detected_files_count": 0,
            "in_file_contents_section": False,
            "file_contents_start_line": 0,
            "current_scan_page": None,
            "active_file_marker": None,
            "pending_file_heading": None,
            "detected_file_markers": [],
            "new_headings_on_frame": [],
            "new_markers_on_frame": [],
            "closed_markers_on_frame": [],
            "needs_ai_recheck_count": 0,
            "evaluator": None,
            "healing_step": None,
            "telemetry_insight": None,
            "timings": None,
            "dag_context": None,
            "trace_insights": None,
            "started_at": None,
            "finished_at": None,
            "duration_ms": None,
            "is_active": False,
            "config": {
                "track_file_contents_section": True,
                "allow_cross_frame_heading_link": True,
                "flag_incomplete_for_ai_recheck": True,
                "max_catalog_items": 500
            }
        },
        "arrow_down": {
            "id": "arrow_down",
            "group": "position_navigation",
            "title": "6. Intelligent Navigation (Down Arrow)",
            "description": "Determine line number for top gutter (last line of previous page + 1) and use keyboard down arrow to position on top.",
            "status": "idle",
            "arrow_count": 56,
            "evaluator": None,
            "healing_step": None,
            "telemetry_insight": None,
            "timings": None,
            "dag_context": None,
            "trace_insights": None,
            "started_at": None,
            "finished_at": None,
            "duration_ms": None,
            "is_active": False,
            "config": {
                "step_mode": "auto",
                "step_count": 56,
                "key_delay_ms": 8
            }
        },
        "verification_trigger": {
            "id": "verification_trigger",
            "group": "verify_assemble",
            "title": "7. Recapture & Verification Trigger",
            "description": "Verify last line + 1 has been positioned to the top, then trigger DAG process flow.",
            "status": "idle",
            "loop_count": 0,
            "is_complete": False,
            "evaluator": None,
            "healing_step": None,
            "telemetry_insight": None,
            "timings": None,
            "dag_context": None,
            "trace_insights": None,
            "started_at": None,
            "finished_at": None,
            "duration_ms": None,
            "is_active": False,
            "config": {
                "prevent_trigger_on_issue": True,
                "qualifiers": {
                    "modal_overlay": {
                        "name": "Modal Overlay Check",
                        "description": "Is a modal appearing over the teams markdown?",
                        "enabled": True,
                        "severity": "blocking"
                    },
                    "pin_code_requested": {
                        "name": "PIN Code Authentication Qualifier",
                        "description": "Detects if Intune/device PIN authentication is requested and resolves with stored PIN",
                        "enabled": True,
                        "severity": "blocking"
                    },
                    "matrix_app_overlay": {
                        "name": "Matrix App Capture Check",
                        "description": "Is the mobile app rehydrate appearing over the teams markdown?",
                        "enabled": True,
                        "severity": "blocking"
                    },
                    "ocr_degraded": {
                        "name": "OCR Quality Degradation Check",
                        "description": "Has the result of the previous ocr capture degraded?",
                        "enabled": True,
                        "severity": "blocking"
                    },
                    "keyboard_open": {
                        "name": "Virtual Keyboard Check",
                        "description": "Is the software keyboard active or covering content?",
                        "enabled": True,
                        "severity": "warning"
                    },
                    "markdown_fullscreen": {
                        "name": "Full Screen Window Qualifier",
                        "description": "Ensure markdown editor is maximized and running in full screen mode",
                        "enabled": True,
                        "severity": "warning"
                    },
                    "light_mode": {
                        "name": "Theme Qualifier",
                        "description": "Ensure editor is in dark mode (prevent light theme wash out)",
                        "enabled": False,
                        "severity": "warning"
                    },
                    "view_mode": {
                        "name": "Edit Mode Qualifier",
                        "description": "Ensure document is in view mode with gutter line numbers visible",
                        "enabled": False,
                        "severity": "warning"
                    }
                }
            },
            "trigger_decision": {
                "allowed": True,
                "prevented": False,
                "reasons": [],
                "evaluated_at": None,
                "qualifier_statuses": {}
            }
        },
        "document_assemble": {
            "id": "document_assemble",
            "group": "verify_assemble",
            "title": "8. Markdown Document Assemble",
            "description": "Reconstructs continuous markdown document, links verified code blocks, and evaluates loopback completion against total lines.",
            "status": "idle",
            "total_captured_lines": 0,
            "completion_percent": 0.0,
            "is_complete": False,
            "loop_iteration": 0,
            "evaluator": None,
            "healing_step": None,
            "telemetry_insight": None,
            "timings": None,
            "dag_context": None,
            "trace_insights": None,
            "started_at": None,
            "finished_at": None,
            "duration_ms": None,
            "is_active": False,
            "config": {
                "auto_save_markdown": True,
                "output_filename": "reconstructed.md"
            }
        },
        "batch_frames_ocr": {
            "id": "batch_frames_ocr",
            "group": "verify_assemble",
            "title": "9. Sequential Batch Frames OCR",
            "description": "Performs full OCR rescan on all captured frames sequentially from top to bottom, perfectly aligning duplicated lines and assembling markdown.",
            "status": "idle",
            "total_frames": 0,
            "processed_frames": 0,
            "progress_percent": 0.0,
            "evaluator": None,
            "healing_step": None,
            "telemetry_insight": None,
            "timings": None,
            "dag_context": None,
            "trace_insights": None,
            "started_at": None,
            "finished_at": None,
            "duration_ms": None,
            "is_active": False,
            "config": {
                "auto_save_markdown": True,
                "output_filename": "reconstructed.md"
            }
        },
        "markdown_tag_parser": {
            "id": "markdown_tag_parser",
            "group": "post_capture_analyzer",
            "title": "10. Parse File Tags & VFS Tree",
            "description": "Parses Directory Structure header and CODESCAN_FILE_START/END file blocks, self-heals corrupted tags from PNG frames, validates line counts, and builds VFS manifest.",
            "status": "idle",
            "vfs_files_count": 0,
            "repaired_tags_count": 0,
            "line_count_mismatches_count": 0,
            "evaluator": None,
            "healing_step": None,
            "telemetry_insight": None,
            "timings": None,
            "dag_context": None,
            "trace_insights": None,
            "started_at": None,
            "finished_at": None,
            "duration_ms": None,
            "is_active": False,
            "config": {
                "stitch_multipart_bundles": True,
                "self_heal_corrupted_tags": True,
                "validate_line_counts": True
            }
        },
        "ast_compiler_validator": {
            "id": "ast_compiler_validator",
            "group": "post_capture_analyzer",
            "title": "11. AST & TypeScript Compiler Check",
            "description": "Invokes persistent Node.js TypeScript Compiler API + memfs worker to parse and type-check VFS files, auto-healing OCR symbol errors from source PNG frames.",
            "status": "idle",
            "total_files": 0,
            "compilable_files": 0,
            "syntax_errors_count": 0,
            "auto_healed_lines_count": 0,
            "evaluator": None,
            "healing_step": None,
            "telemetry_insight": None,
            "timings": None,
            "dag_context": None,
            "trace_insights": None,
            "started_at": None,
            "finished_at": None,
            "duration_ms": None,
            "is_active": False,
            "config": {
                "auto_heal_syntax_errors": True,
                "max_heal_attempts_per_file": 10,
                "validate_css_and_json": True
            }
        },
        "sandbox_ide": {
            "id": "sandbox_ide",
            "group": "post_capture_analyzer",
            "title": "12. Sandbox & Monaco VFS Ready",
            "description": "Materializes VFS files into server/storage/sandbox/<project_id>/, generates missing package.json/tsconfig.json, links shared_node_modules, and publishes workspace to /api/analyzer/workspace/{project_id}.",
            "status": "idle",
            "materialized_files_count": 0,
            "node_modules_linked": False,
            "workspace_endpoint": "",
            "evaluator": None,
            "healing_step": None,
            "telemetry_insight": None,
            "timings": None,
            "dag_context": None,
            "trace_insights": None,
            "started_at": None,
            "finished_at": None,
            "duration_ms": None,
            "is_active": False,
            "config": {
                "auto_link_node_modules": True,
                "generate_missing_configs": True,
                "start_preview_server": True
            }
        },
        "halt_diagnostics": {
            "id": "halt_diagnostics",
            "group": "troubleshooting",
            "title": "R.1 Halt Diagnostics & Circuit Breaker",
            "description": "Captures exact root cause (exception, stop_reason, ADB/display, Teams file state), enforces non-recoverable gates & per-frontier circuit breaker, and selects remediation playbook.",
            "status": "idle",
            "classification": None,
            "remediation_playbook": None,
            "exact_root_cause": None,
            "recoverable": True,
            "can_remediate": True,
            "lockout_protected": False,
            "circuit_breaker": {"allowed": True, "tripped": False, "zero_progress_attempts": 0, "max_per_frontier": 3},
            "evaluator": None,
            "telemetry_insight": None,
            "started_at": None,
            "finished_at": None,
            "duration_ms": None,
            "is_active": False,
            "config": {
                "max_auto_remediations_per_frontier": 3,
                "max_total_remediations_per_part": 12,
                "remediation_cooldown_seconds": 45,
            }
        },
        "troubleshoot_recovery": {
            "id": "troubleshoot_recovery",
            "group": "troubleshooting",
            "title": "T. Advanced Troubleshooting & Auth Recovery",
            "description": "Triggered when line-number or wrapped content tracking is not in effect. Checks Phone Display #0 Corporate Portal & Desktop blank-white auth screens, applies guarded single-attempt Teams PIN (2992) with lockout protection, restores editor surface, and realigns frontier.",
            "status": "idle",
            "trigger_source": None,
            "trigger_reason": None,
            "active_step_id": None,
            "recovered": False,
            "lockout_protected": False,
            "pin_sufficient": True,
            "requires_manual_intervention": False,
            "steps": [
                {"id": "check_tracking_signal", "step": 1, "label": "Line & Content Tracking Check", "status": "pending", "detail": "", "duration_ms": 0},
                {"id": "inspect_phone_and_desktop_auth", "step": 2, "label": "Phone & Desktop Corporate Portal Audit", "status": "pending", "detail": "", "duration_ms": 0},
                {"id": "teams_pin_single_attempt_guarded", "step": 3, "label": "Guarded Teams PIN (2992) & Lockout Breaker", "status": "pending", "detail": "", "duration_ms": 0},
                {"id": "restore_editor_surface", "step": 4, "label": "Restore Editor Window, Maximize (□) & Visual Modes", "status": "pending", "detail": "", "duration_ms": 0},
                {"id": "reacquire_line_or_content_tracking", "step": 5, "label": "Re-Verify Tracking & Align Frontier", "status": "pending", "detail": "", "duration_ms": 0},
            ],
            "teams_pin_guard": {
                "locked": False,
                "attempts_this_incident": 0,
                "max_auto_attempts": 1,
                "last_outcome": "idle",
                "can_auto_retry": True,
            },
            "evaluator": None,
            "healing_step": None,
            "telemetry_insight": None,
            "timings": None,
            "dag_context": None,
            "trace_insights": None,
            "started_at": None,
            "finished_at": None,
            "duration_ms": None,
            "is_active": False,
            "config": {
                "auto_trigger_on_tracking_loss": True,
                "check_phone_corporate_portal": True,
                "auto_submit_teams_pin": True,
                "max_pin_attempts_per_incident": 1,
                "halt_on_pin_failure_lockout_guard": True,
                "maximize_and_reposition_window": True,
                "restore_editor_surface": True,
                "align_to_frontier_line": True,
                "auto_reopen_target_part_file": True,
                "auto_reconnect_adb_display": True,
            }
        },
        "auto_resume_handoff": {
            "id": "auto_resume_handoff",
            "group": "troubleshooting",
            "title": "R.3 Frontier Realign & Autonomous Resume",
            "description": "Verifies restored tracking & target part file, aligns directly to missing gap or active frontier, clears HALTED flags, emits auto-resolved banner, and re-enters G3.1 Image Capture.",
            "status": "idle",
            "ready_to_resume": False,
            "worker_spawned": False,
            "resume_target_line": 0,
            "playbook": None,
            "classification": None,
            "evaluator": None,
            "telemetry_insight": None,
            "started_at": None,
            "finished_at": None,
            "duration_ms": None,
            "is_active": False,
            "config": {
                "prefer_first_gap_line_on_eof": True,
                "prune_regressed_frames_before_resume": True,
                "auto_spawn_g3_worker_when_idle": True,
            }
        }
    },
    "edges": [
        {"id": "markdown_file_change->part_metadata_scan", "from": "markdown_file_change", "to": "part_metadata_scan", "enabled": True, "condition": "ON_BUNDLE_MAP"},
        {"id": "part_metadata_scan->map_position_verify", "from": "part_metadata_scan", "to": "map_position_verify", "enabled": True, "condition": "ON_MAP_CAPTURED"},
        {"id": "map_position_verify->part_directory_structure", "from": "map_position_verify", "to": "part_directory_structure", "enabled": True, "condition": "ON_ZERO_GAPS_VERIFIED"},
        {"id": "part_metadata_scan->part_directory_structure", "from": "part_metadata_scan", "to": "part_directory_structure", "enabled": True, "condition": "ON_MAP_HEADERS_PARSED"},
        {"id": "part_directory_structure->part_codescan_index", "from": "part_directory_structure", "to": "part_codescan_index", "enabled": True, "condition": "ON_MAP_DIR_TREE_PARSED"},
        {"id": "part_codescan_index->init_end", "from": "part_codescan_index", "to": "init_end", "enabled": True},
        {"id": "part_metadata_scan->init_end", "from": "part_metadata_scan", "to": "init_end", "enabled": True},
        {"id": "markdown_file_change->init_end", "from": "markdown_file_change", "to": "init_end", "enabled": True},
        {"id": "init_end->reset_home", "from": "init_end", "to": "reset_home", "enabled": True},
        {"id": "reset_home->frame_acquire", "from": "reset_home", "to": "frame_acquire", "enabled": True},
        {"id": "frame_acquire->local_ai_ocr", "from": "frame_acquire", "to": "local_ai_ocr", "enabled": True},
        {"id": "local_ai_ocr->frame_ocr", "from": "local_ai_ocr", "to": "frame_ocr", "enabled": True, "has_semaphore": True},
        {"id": "frame_ocr->file_marker_detect", "from": "frame_ocr", "to": "file_marker_detect", "enabled": True},
        {"id": "file_marker_detect->arrow_down", "from": "file_marker_detect", "to": "arrow_down", "enabled": True},
        {"id": "arrow_down->verification_trigger", "from": "arrow_down", "to": "verification_trigger", "enabled": True, "has_semaphore": True},
        {"id": "verification_trigger->document_assemble", "from": "verification_trigger", "to": "document_assemble", "enabled": True},
        {"id": "document_assemble->frame_acquire", "from": "document_assemble", "to": "frame_acquire", "enabled": True, "is_loopback": True},
        {"id": "document_assemble->batch_frames_ocr", "from": "document_assemble", "to": "batch_frames_ocr", "enabled": True},
        {"id": "document_assemble->markdown_file_change", "from": "document_assemble", "to": "markdown_file_change", "enabled": True, "condition": "ON_PART_EOF"},
        {"id": "markdown_file_change->markdown_tag_parser", "from": "markdown_file_change", "to": "markdown_tag_parser", "enabled": True, "condition": "ON_BUNDLE_EOF"},
        {"id": "document_assemble->markdown_tag_parser", "from": "document_assemble", "to": "markdown_tag_parser", "enabled": True, "condition": "ON_EOF"},
        {"id": "markdown_tag_parser->ast_compiler_validator", "from": "markdown_tag_parser", "to": "ast_compiler_validator", "enabled": True, "condition": "ON_SUCCESS"},
        {"id": "ast_compiler_validator->sandbox_ide", "from": "ast_compiler_validator", "to": "sandbox_ide", "enabled": True, "condition": "ON_SUCCESS"},
        {"id": "frame_acquire->halt_diagnostics", "from": "frame_acquire", "to": "halt_diagnostics", "enabled": True, "condition": "ON_UNEXPECTED_HALT"},
        {"id": "halt_diagnostics->troubleshoot_recovery", "from": "halt_diagnostics", "to": "troubleshoot_recovery", "enabled": True, "condition": "ON_RECOVERABLE_HALT"},
        {"id": "troubleshoot_recovery->auto_resume_handoff", "from": "troubleshoot_recovery", "to": "auto_resume_handoff", "enabled": True, "condition": "ON_SURFACE_RECOVERED"},
        {"id": "auto_resume_handoff->frame_acquire", "from": "auto_resume_handoff", "to": "frame_acquire", "enabled": True, "condition": "ON_RECOVERED", "is_loopback": True},
        {"id": "frame_acquire->troubleshoot_recovery", "from": "frame_acquire", "to": "troubleshoot_recovery", "enabled": True, "condition": "ON_TRACKING_LOST"},
        {"id": "local_ai_ocr->troubleshoot_recovery", "from": "local_ai_ocr", "to": "troubleshoot_recovery", "enabled": True, "condition": "ON_TRACKING_LOST"},
        {"id": "frame_ocr->troubleshoot_recovery", "from": "frame_ocr", "to": "troubleshoot_recovery", "enabled": True, "condition": "ON_TRACKING_LOST"},
        {"id": "arrow_down->troubleshoot_recovery", "from": "arrow_down", "to": "troubleshoot_recovery", "enabled": True, "condition": "ON_TRACKING_LOST"},
        {"id": "troubleshoot_recovery->frame_acquire", "from": "troubleshoot_recovery", "to": "frame_acquire", "enabled": True, "condition": "ON_RECOVERED", "is_loopback": True}
    ],
    "current_active_node": None,
    "bypass_live_ocr": False,
    "headless_mode": False
}

DEFAULT_DAG_EDGES = [
    {"id": "markdown_file_change->part_metadata_scan", "from": "markdown_file_change", "to": "part_metadata_scan", "enabled": True, "condition": "ON_BUNDLE_MAP", "label": "Bundle & _map.md Detected -> Capture Consolidated Map"},
    {"id": "part_metadata_scan->map_position_verify", "from": "part_metadata_scan", "to": "map_position_verify", "enabled": True, "condition": "ON_MAP_CAPTURED", "label": "Verify Zero Gaps & Reposition Before OCR"},
    {"id": "map_position_verify->part_directory_structure", "from": "map_position_verify", "to": "part_directory_structure", "enabled": True, "condition": "ON_ZERO_GAPS_VERIFIED", "label": "0 Gaps Verified -> Parse OCR & Directory Structure"},
    {"id": "part_metadata_scan->part_directory_structure", "from": "part_metadata_scan", "to": "part_directory_structure", "enabled": True, "condition": "ON_MAP_HEADERS_PARSED", "label": "Map Part Headers Parsed -> Extract Nested Directory Structures"},
    {"id": "part_directory_structure->part_codescan_index", "from": "part_directory_structure", "to": "part_codescan_index", "enabled": True, "condition": "ON_MAP_DIR_TREE_PARSED", "label": "Map Dir Ranges Extracted -> Populate Nested code_scan_index"},
    {"id": "part_codescan_index->init_end", "from": "part_codescan_index", "to": "init_end", "enabled": True, "label": "All Parts Hydrated from _map.md -> Phase I Init"},
    {"id": "part_metadata_scan->init_end", "from": "part_metadata_scan", "to": "init_end", "enabled": True, "label": "All Parts Metadata Ready -> Phase I Init"},
    {"id": "markdown_file_change->init_end", "from": "markdown_file_change", "to": "init_end", "enabled": True, "label": "Fullscreen + Dark Mode -> Phase I Init"},
    {"id": "init_end->reset_home", "from": "init_end", "to": "reset_home", "enabled": True, "label": "Calibrate to Line 1"},
    {"id": "reset_home->frame_acquire", "from": "reset_home", "to": "frame_acquire", "enabled": True, "label": "Start Page Capture"},
    {"id": "frame_acquire->local_ai_ocr", "from": "frame_acquire", "to": "local_ai_ocr", "enabled": True, "label": "Send Image to MiniCPM-V"},
    {"id": "local_ai_ocr->frame_ocr", "from": "local_ai_ocr", "to": "frame_ocr", "enabled": True, "label": "Route to Gutter Boundary OCR", "has_semaphore": True},
    {"id": "frame_ocr->file_marker_detect", "from": "frame_ocr", "to": "file_marker_detect", "enabled": True, "label": "Detect ### File Heading & CODESCAN Attributes"},
    {"id": "file_marker_detect->arrow_down", "from": "file_marker_detect", "to": "arrow_down", "enabled": True, "label": "Target Next Page Line"},
    {"id": "arrow_down->verification_trigger", "from": "arrow_down", "to": "verification_trigger", "enabled": True, "label": "Assert Settle & Trigger Next", "has_semaphore": True},
    {"id": "verification_trigger->document_assemble", "from": "verification_trigger", "to": "document_assemble", "enabled": True, "label": "Append Verified Text"},
    {"id": "document_assemble->frame_acquire", "from": "document_assemble", "to": "frame_acquire", "enabled": True, "is_loopback": True, "label": "Continuous Loopback Track"},
    {"id": "document_assemble->batch_frames_ocr", "from": "document_assemble", "to": "batch_frames_ocr", "enabled": True, "label": "Run Sequential Batch Rescan"},
    {"id": "document_assemble->markdown_file_change", "from": "document_assemble", "to": "markdown_file_change", "enabled": True, "condition": "ON_PART_EOF", "label": "Part Complete -> Switch Next Markdown"},
    {"id": "markdown_file_change->markdown_tag_parser", "from": "markdown_file_change", "to": "markdown_tag_parser", "enabled": True, "condition": "ON_BUNDLE_EOF", "label": "All Bundle Parts Complete -> Phase III Sandbox"},
    {"id": "document_assemble->markdown_tag_parser", "from": "document_assemble", "to": "markdown_tag_parser", "enabled": True, "condition": "ON_EOF", "label": "100% Complete -> Parse VFS Tags"},
    {"id": "markdown_tag_parser->ast_compiler_validator", "from": "markdown_tag_parser", "to": "ast_compiler_validator", "enabled": True, "condition": "ON_SUCCESS", "label": "Validate AST & TypeScript in VFS"},
    {"id": "ast_compiler_validator->sandbox_ide", "from": "ast_compiler_validator", "to": "sandbox_ide", "enabled": True, "condition": "ON_SUCCESS", "label": "Materialize Sandbox & Monaco VFS"},
    {"id": "frame_acquire->troubleshoot_recovery", "from": "frame_acquire", "to": "troubleshoot_recovery", "enabled": True, "condition": "ON_TRACKING_LOST", "label": "Tracking Lost -> Troubleshoot & Auth Check"},
    {"id": "local_ai_ocr->troubleshoot_recovery", "from": "local_ai_ocr", "to": "troubleshoot_recovery", "enabled": True, "condition": "ON_TRACKING_LOST", "label": "Non-Editor / Auth Screen -> Troubleshoot"},
    {"id": "frame_ocr->troubleshoot_recovery", "from": "frame_ocr", "to": "troubleshoot_recovery", "enabled": True, "condition": "ON_TRACKING_LOST", "label": "Gutter Lost -> Troubleshoot"},
    {"id": "arrow_down->troubleshoot_recovery", "from": "arrow_down", "to": "troubleshoot_recovery", "enabled": True, "condition": "ON_TRACKING_LOST", "label": "Navigation Blocked -> Troubleshoot"},
    {"id": "troubleshoot_recovery->frame_acquire", "from": "troubleshoot_recovery", "to": "frame_acquire", "enabled": True, "condition": "ON_RECOVERED", "is_loopback": True, "label": "Recovered -> Resume Capture"}
]

def refresh_dag_state_from_catalog() -> Dict[str, Any]:
    """Hydrates `state.dag_state` from SQL-backed `sql-scripts/` catalog definitions and persisted config overrides."""
    try:
        from services.dag_catalog_service import sync_catalog_into_dag_state
        return sync_catalog_into_dag_state(dag_state)
    except Exception as _cat_err:
        print(f"[state] DAG catalog sync note: {_cat_err}")
        return {}

refresh_dag_state_from_catalog()

analyzer_workspaces: Dict[str, Dict[str, Any]] = {}

capture_loop_running: bool = False
headless_mode: bool = False
dag_semaphore_group2_to_3: bool = True
dag_semaphore_group3_to_4: bool = True

headless_telemetry_session: Dict[str, Any] = {
    "session_id": "",
    "is_active": False,
    "start_time": 0.0,
    "end_time": None,
    "elapsed_seconds": 0.0,
    "status": "IDLE",
    "operation_type": "headless_loop",
    "project_id": "",
    "project_name": "",
    "start_line": 1,
    "current_top_line": 0,
    "current_bottom_line": 0,
    "target_total_lines": 0,
    "total_lines_reached": False,
    "total_lines_captured": 0,
    "completion_percent": 0.0,
    "frames_processed": 0,
    "total_frames_target": 0,
    "total_latency_ms": 0.0,
    "avg_ocr_latency_ms": 0.0,
    "lines_per_second": 0.0,
    "issues_detected": 0,
    "gaps_detected": 0,
    "engine": "RapidOCR Inspector Rescan Engine (Local)",
    "finish_status_message": "Ready",
    "recent_events": [],
    "reconstructed_markdown_path": None,
    "reconstructed_markdown_size": 0
}

def start_headless_telemetry_session(operation_type: str = "headless_loop", target_total_lines: Optional[int] = None, total_frames: int = 0) -> Dict[str, Any]:
    global headless_telemetry_session
    now = time.time()
    proj = db.get_active_project() or {}
    target_lines = int(
        target_total_lines
        or latest_telemetry.get("target_total_lines", 0)
        or dag_state["nodes"].get("init_end", {}).get("total_lines", 0)
        or proj.get("target_total_lines", 0)
        or proj.get("total_lines", 0)
        or 0
    )
    hier_init = latest_telemetry.get("codescan_hierarchy") or {}
    headless_telemetry_session = {
        "session_id": str(uuid.uuid4())[:8],
        "is_active": True,
        "start_time": now,
        "end_time": None,
        "elapsed_seconds": 0.0,
        "status": "RUNNING",
        "operation_type": operation_type,
        "project_id": proj.get("id", ""),
        "project_name": proj.get("name", ""),
        "start_line": latest_telemetry.get("current_top_line", 1) or 1,
        "current_top_line": latest_telemetry.get("current_top_line", 1) or 1,
        "current_bottom_line": latest_telemetry.get("current_bottom_line", 1) or 1,
        "target_total_lines": target_lines,
        "total_lines_reached": False,
        "total_lines_captured": len(document_lines),
        "completion_percent": round((len(document_lines) / max(1, target_lines)) * 100, 1) if target_lines > 0 else 0.0,
        "frames_processed": 0,
        "total_frames_target": total_frames,
        "total_latency_ms": 0.0,
        "avg_ocr_latency_ms": 0.0,
        "lines_per_second": 0.0,
        "issues_detected": 0,
        "gaps_detected": 0,
        "engine": "RapidOCR Inspector Rescan Engine (Local)",
        "finish_status_message": f"Headless {operation_type.replace('_', ' ')} in progress...",
        "recent_events": [f"[{time.strftime('%H:%M:%S')}] Headless {operation_type} session started"],
        "reconstructed_markdown_path": None,
        "reconstructed_markdown_size": 0,
        "bundle_progress": hier_init.get("bundle") or {},
        "part_progress": hier_init.get("part") or {},
        "active_codescan_file": latest_telemetry.get("active_codescan_file"),
        "process_accuracy": latest_telemetry.get("process_accuracy") or {},
    }
    return headless_telemetry_session

def update_headless_telemetry_session(
    top_line: Optional[int] = None,
    bottom_line: Optional[int] = None,
    frames_inc: int = 0,
    latency_ms: float = 0.0,
    event_msg: Optional[str] = None
) -> Dict[str, Any]:
    global headless_telemetry_session
    if not headless_telemetry_session.get("is_active"):
        if getattr(sys.modules[__name__], "capture_loop_running", False):
            headless_telemetry_session["is_active"] = True
            headless_telemetry_session["status"] = "RUNNING"
        else:
            return headless_telemetry_session
    else:
        headless_telemetry_session["status"] = "RUNNING"

    now = time.time()
    elapsed = max(0.1, now - headless_telemetry_session.get("start_time", now))
    headless_telemetry_session["elapsed_seconds"] = round(elapsed, 1)
    headless_telemetry_session["last_update_time"] = now
    headless_telemetry_session["last_progress_mono"] = time.monotonic()

    if top_line is not None and top_line > 0:
        headless_telemetry_session["current_top_line"] = top_line
    if bottom_line is not None and bottom_line > 0:
        headless_telemetry_session["current_bottom_line"] = bottom_line

    headless_telemetry_session["frames_processed"] += frames_inc
    if latency_ms and latency_ms > 0:
        headless_telemetry_session["total_latency_ms"] = headless_telemetry_session.get("total_latency_ms", 0.0) + latency_ms
        if headless_telemetry_session["frames_processed"] > 0:
            headless_telemetry_session["avg_ocr_latency_ms"] = round(
                headless_telemetry_session["total_latency_ms"] / headless_telemetry_session["frames_processed"], 1
            )

    doc_len = len(document_lines)
    max_doc_ln = max(document_lines.keys(), default=0) if document_lines else 0
    headless_telemetry_session["total_lines_captured"] = doc_len

    cur_b = max(int(headless_telemetry_session.get("current_bottom_line", 0) or 0), max_doc_ln)
    headless_telemetry_session["current_bottom_line"] = cur_b
    start_l = headless_telemetry_session.get("start_line", 1) or 1
    lines_advanced = max(0, cur_b - start_l + 1)
    headless_telemetry_session["lines_per_second"] = round(lines_advanced / elapsed, 1)

    target = headless_telemetry_session.get("target_total_lines", 0) or latest_telemetry.get("target_total_lines", 0)
    if target > 0:
        from ocr_engine import is_eof_reached_with_offline_awareness
        headless_telemetry_session["target_total_lines"] = target
        tail_txt = ""
        if cur_b > 0 and document_lines:
            tail_txt = "\n".join(str(document_lines.get(k, "")) for k in range(max(1, cur_b - 6), cur_b + 1))
        offline_det = bool(
            orchestration_state.get("offline_overlay_detected")
            or dag_state.get("nodes", {}).get("frame_ocr", {}).get("offline_overlay_detected")
            or dag_state.get("nodes", {}).get("arrow_down", {}).get("offline_overlay_detected")
        )
        is_eof, _ = is_eof_reached_with_offline_awareness(
            bottom_line=max(cur_b, doc_len),
            total_lines=target,
            offline_detected=offline_det,
            tail_text=tail_txt,
        )
        pct = 100.0 if is_eof else round(min(100.0, (max(cur_b, doc_len) / target) * 100), 1)
        headless_telemetry_session["completion_percent"] = pct
        if is_eof or cur_b >= target or doc_len >= target:
            headless_telemetry_session["total_lines_reached"] = True
        else:
            headless_telemetry_session["finish_status_message"] = (
                f"Headless capture loop running • Ln {headless_telemetry_session.get('current_top_line', 1)}..{cur_b} of {target:,} ({pct}%)"
            )
    elif headless_telemetry_session.get("total_frames_target", 0) > 0:
        tot_f = headless_telemetry_session["total_frames_target"]
        pct = round(min(100.0, (headless_telemetry_session["frames_processed"] / tot_f) * 100), 1)
        headless_telemetry_session["completion_percent"] = pct

    hier_cur = latest_telemetry.get("codescan_hierarchy") or {}
    if hier_cur.get("bundle"):
        headless_telemetry_session["bundle_progress"] = hier_cur["bundle"]
    if hier_cur.get("part"):
        headless_telemetry_session["part_progress"] = hier_cur["part"]
    if latest_telemetry.get("active_codescan_file"):
        headless_telemetry_session["active_codescan_file"] = latest_telemetry["active_codescan_file"]
    if latest_telemetry.get("process_accuracy"):
        headless_telemetry_session["process_accuracy"] = latest_telemetry["process_accuracy"]

    if event_msg:
        events = headless_telemetry_session.setdefault("recent_events", [])
        events.append(f"[{time.strftime('%H:%M:%S')}] {event_msg}")
        if len(events) > 30:
            events.pop(0)

    return headless_telemetry_session


def sync_resume_frontier_state(
    exclude_frame_id: Optional[str] = None,
    override_resume_top_line: Optional[int] = None,
    allow_ocr_wrap_check: bool = False,
) -> Dict[str, Any]:
    """
    Computes the authoritative resume frontier from the last OCR'd frame / screen capture
    and document_lines, and synchronizes all DAG nodes, orchestration_state, and telemetry
    so auto-resume always picks up at last_bottom_line + 1 without resetting to Line 1.
    """
    pid = get_current_project_id()
    if pid and not captured_frames:
        try:
            db_frames = db.get_frames(pid)
            if db_frames:
                captured_frames._suppress_tracking = True
                try:
                    captured_frames.update({f["frame_id"]: f for f in db_frames})
                finally:
                    captured_frames._suppress_tracking = False
        except Exception:
            pass
    if pid and not document_lines:
        try:
            db_lines = db.get_document_lines(pid)
            if db_lines:
                document_lines._suppress_tracking = True
                try:
                    for k, v in db_lines.items():
                        document_lines[k] = v
                finally:
                    document_lines._suppress_tracking = False
        except Exception:
            pass

    proj = db.get_active_project() or {}
    proj_target = int(proj.get("target_total_lines") or 0)
    proj_decl_chars = int(proj.get("declared_part_chars") or 0)
    proj_status_raw = str(proj.get("status") or "").lower()

    valid_frames = [
        f for f in captured_frames.values()
        if (not exclude_frame_id or f.get("frame_id") != exclude_frame_id)
        and (f.get("bottom_line", 0) or 0) > 0
    ]
    processed_frames = [f for f in valid_frames if f.get("status") != "acquired"]
    candidate_frames = processed_frames if processed_frames else valid_frames

    # Enrich sequence in page order with deterministic zero-gutter wrap telemetry (`L###+PD##`)
    ordered_by_page = sorted(
        candidate_frames,
        key=lambda x: ((x.get("page_index", 0) or 0), (x.get("created_at", "") or ""), (x.get("top_line", 0) or 0)),
    )
    if ordered_by_page:
        try:
            from dag_nodes.part_wrap_align_node import enrich_frames_with_wrap_telemetry
            enrich_frames_with_wrap_telemetry(
                ordered_by_page,
                target_total_lines=proj_target,
                declared_part_chars=proj_decl_chars,
            )
        except Exception:
            pass

    # Exclude cross-part leaked frames (e.g. Part 8 Ln 1078 on Part 7's 909-line file) when picking frontier
    in_range_frames = [
        f for f in ordered_by_page
        if proj_target <= 0 or int(f.get("top_line") or 0) <= proj_target
    ]
    frontier_pool = in_range_frames if in_range_frames else ordered_by_page

    last_frame = None
    max_frame_bot = 0
    if frontier_pool:
        # Prefer highest page_index among valid frames so an active mid-wrap sequence (where bottom_line
        # stays equal to parent_line across hundreds of pages) always resolves to the latest wrap frame!
        last_by_page = frontier_pool[-1]
        max_frame_bot = max(
            min(int(f.get("bottom_line", 0) or 0), proj_target) if proj_target > 0 else int(f.get("bottom_line", 0) or 0)
            for f in frontier_pool
        )
        if (last_by_page.get("wrap_telemetry") or {}).get("is_zero_gutter") and int((last_by_page.get("wrap_telemetry") or {}).get("parent_line") or 0) >= max_frame_bot:
            last_frame = last_by_page
        else:
            sorted_cands = sorted(
                frontier_pool,
                key=lambda x: (
                    min(int(x.get("bottom_line", 0) or 0), proj_target) if proj_target > 0 else int(x.get("bottom_line", 0) or 0),
                    (x.get("page_index", 0) or 0),
                    (x.get("created_at", "") or ""),
                ),
            )
            last_frame = sorted_cands[-1]

    max_doc_ln = int(max(document_lines.keys(), default=0)) if document_lines else 0
    if proj_target > 0 and max_doc_ln > proj_target:
        max_doc_ln = proj_target
    # CRITICAL GUARD: Never let sparse EOF-calibration lines (or stale cross-part in-memory
    # `document_lines` when a fresh part has `max_frame_bot == 0`!) jump `last_bot` across
    # an uncaptured span!
    if max_doc_ln > max_frame_bot + 30:
        span_above = max_doc_ln - max_frame_bot
        covered_above = sum(1 for k in document_lines.keys() if max_frame_bot < int(k) <= max_doc_ln)
        last_bot = max_doc_ln if (max_frame_bot > 0 and covered_above >= int(span_above * 0.90)) else max_frame_bot
    elif max_frame_bot == 0 and len(frontier_pool) == 0:
        # A brand-new 0-frame part MUST start fresh at Line 1 (never inherit stale lines)!
        last_bot = 0
    else:
        last_bot = max(max_frame_bot, max_doc_ln)
    if override_resume_top_line and int(override_resume_top_line) > 1 and (max_frame_bot > 0 or len(frontier_pool) > 0):
        cand_ov = int(override_resume_top_line) - 1
        last_bot = max(last_bot, min(cand_ov, proj_target) if proj_target > 0 else cand_ov)

    last_top = int(last_frame.get("top_line") or max(1, last_bot - 23)) if (last_frame and last_bot > 0) else (1 if last_bot > 0 else 0)
    if proj_target > 0 and last_top > proj_target:
        last_top = min(last_bot, proj_target)
    last_page = int(last_frame.get("page_index") or len(frontier_pool)) if (last_frame and last_bot > 0) else len(frontier_pool)
    next_top = (last_bot + 1) if last_bot > 0 else 1

    resume_wrap_telemetry: Optional[Dict[str, Any]] = None
    if last_frame and isinstance(last_frame.get("wrap_telemetry"), dict) and last_frame["wrap_telemetry"].get("is_zero_gutter"):
        resume_wrap_telemetry = dict(last_frame["wrap_telemetry"])
    if proj_status_raw == "completed" and proj_target > 0 and last_bot < proj_target - 4:
        try:
            if proj.get("id"):
                db.update_project_status(proj["id"], "active")
        except Exception:
            pass
        proj_is_completed = False
    else:
        proj_is_completed = (proj_status_raw == "completed") and (proj_target <= 0 or last_bot >= proj_target - 4)

    if last_bot <= 0 and proj_target == 0:
        target_total = 0
        latest_telemetry["target_total_lines"] = 0
        latest_telemetry["current_top_line"] = 0
        latest_telemetry["current_bottom_line"] = 0
        latest_telemetry["current_page"] = 1
        headless_telemetry_session["target_total_lines"] = 0
        headless_telemetry_session["current_top_line"] = 0
        headless_telemetry_session["current_bottom_line"] = 0
        headless_telemetry_session["pages_captured"] = 0
        headless_telemetry_session["completion_percent"] = 0.0
        headless_telemetry_session["total_lines_reached"] = False
        headless_telemetry_session["status"] = "IDLE"
        project_diagnostics_trace["project_id"] = proj.get("id")
        project_diagnostics_trace["target_total_lines"] = 0
        project_diagnostics_trace["frontier_line"] = 0
        project_diagnostics_trace["next_expected_top_line"] = 1
        project_diagnostics_trace["is_completed"] = False
        project_diagnostics_trace["current_status"] = "IDLE"
        project_diagnostics_trace["last_stop_reason"] = None
        orchestration_state["eof_reached"] = False
        orchestration_state["status"] = "IDLE"
        orchestration_state["manual_attention_required"] = False
        orchestration_state["halt_reason"] = None
        orchestration_state["next_target_top"] = 1
        orchestration_state["cursor_line"] = 1
        orchestration_state["character_tracking_mode"] = False
        orchestration_state["character_tracking_line"] = 0
        orchestration_state["bottom_text_anchor"] = ""
        orchestration_state["target_top_text_anchor"] = ""
        orchestration_state["bottom_anchor_window"] = []
        dag_state.get("groups", {}).get("initialize", {}).update({
            "status": "idle",
            "progress": {
                "percent": 0,
                "stage": "Ready to initialize",
                "status": "idle",
                "total_lines": 0,
                "verified": False,
            },
        })
        dag_state.get("nodes", {}).get("init_end", {}).update({
            "total_lines": 0,
            "status": "idle",
            "telemetry_insight": None,
            "error": None,
        })
        dag_state.get("nodes", {}).get("reset_home", {}).update({
            "status": "idle",
            "verified": False,
            "is_active": False,
            "first_line": 0,
            "error": None,
        })
        dag_state.get("nodes", {}).get("frame_acquire", {}).update({
            "status": "idle",
            "page": 1,
            "is_active": False,
        })
        dag_state.get("nodes", {}).get("local_ai_ocr", {}).update({
            "status": "idle",
            "is_active": False,
        })
        dag_state.get("nodes", {}).get("frame_ocr", {}).update({
            "status": "idle",
            "top_line": 0,
            "bottom_line": 0,
            "target_top_line": 1,
            "extracted_line_count": 0,
            "character_tracking_mode": False,
            "character_tracking_line": 0,
            "bottom_text_anchor": "",
            "target_top_text_anchor": "",
            "bottom_anchor_window": [],
        })
        dag_state.get("nodes", {}).get("file_marker_detect", {}).update({
            "status": "idle",
            "is_active": False,
            "project_id": proj.get("id", ""),
            "part_number": int(proj.get("part_number") or 1),
            "total_parts": int(proj.get("total_parts") or 1),
            "part_file_name": str(proj.get("part_file_name") or ""),
            "files_in_part": int(proj.get("declared_files_in_part") or 0),
            "detected_files_count": 0,
            "in_file_contents_section": False,
            "file_contents_start_line": 0,
            "current_scan_page": None,
            "active_file_marker": None,
            "pending_file_heading": None,
            "detected_file_markers": [],
            "new_headings_on_frame": [],
            "new_markers_on_frame": [],
            "closed_markers_on_frame": [],
            "needs_ai_recheck_count": 0,
            "telemetry_insight": None,
            "error": None,
        })
        latest_telemetry["current_scan_page"] = None
        latest_telemetry["active_file_marker"] = None
        latest_telemetry["file_markers_detected_count"] = 0
        dag_state.get("nodes", {}).get("arrow_down", {}).update({
            "status": "idle",
            "prev_bottom": 0,
            "target_top": 1,
            "target_top_line": 1,
            "new_top_line": 1,
            "arrow_count": 0,
            "character_tracking_mode": False,
            "character_tracking_line": 0,
            "bottom_text_anchor": "",
            "target_top_text_anchor": "",
            "bottom_anchor_window": [],
            "eof_reached": False,
        })
        dag_state.get("nodes", {}).get("verification_trigger", {}).update({
            "status": "idle",
            "target_top": 1,
            "target_top_line": 1,
            "expected_top": 1,
            "remaining_lines": 0,
            "loop_count": 0,
            "is_complete": False,
        })
        dag_state.get("nodes", {}).get("document_assemble", {}).update({
            "is_complete": False,
            "completion_percent": 0.0,
            "total_captured_lines": 0,
            "effective_bottom_line": 0,
            "status": "idle",
            "telemetry_insight": None,
            "error": None,
        })
    else:
        target_total = int(
            proj_target
            or (last_bot if proj_is_completed else 0)
            or (latest_telemetry.get("target_total_lines") if not proj else 0)
            or 0
        )

    if target_total > 0:
        latest_telemetry["target_total_lines"] = target_total
        headless_telemetry_session["target_total_lines"] = target_total
        dag_state.get("nodes", {}).get("init_end", {}).update({
            "total_lines": target_total,
            "status": "completed",
            "telemetry_insight": f"Calibrated {target_total:,} total lines at EOF ✔",
            "error": None,
        })
        if last_bot <= 0:
            # Part has calibrated target_total_lines, but 0 frames captured yet
            latest_telemetry["current_top_line"] = 1
            latest_telemetry["current_bottom_line"] = 0
            latest_telemetry["current_page"] = 1
            dag_state.get("nodes", {}).get("frame_ocr", {}).update({
                "status": "idle",
                "top_line": 0,
                "bottom_line": 0,
                "target_top_line": 1,
            })
            dag_state.get("nodes", {}).get("arrow_down", {}).update({
                "status": "idle",
                "prev_bottom": 0,
                "target_top": 1,
                "target_top_line": 1,
                "new_top_line": 1,
                "eof_reached": False,
            })
            dag_state.get("nodes", {}).get("verification_trigger", {}).update({
                "status": "idle",
                "target_top": 1,
                "target_top_line": 1,
                "expected_top": 1,
                "remaining_lines": target_total,
                "is_complete": False,
            })
            dag_state.get("nodes", {}).get("document_assemble", {}).update({
                "is_complete": False,
                "completion_percent": 0.0,
                "total_captured_lines": 0,
                "effective_bottom_line": 0,
                "status": "idle",
            })

    if last_bot > 0:
        # Project already has captured frames / OCR lines — mark Phase I completed and sync frontier
        init_grp = dag_state.get("groups", {}).get("initialize", {})
        init_grp["status"] = "completed"
        if target_total > 0:
            init_grp["progress"] = {
                "percent": 100,
                "stage": (
                    f"Project Completed • {target_total:,} of {target_total:,} lines verified (100%) ✔"
                    if (proj_is_completed or last_bot >= target_total)
                    else f"Project Ready • Resuming from Line {next_top:,} of {target_total:,} ✔"
                ),
                "status": "completed",
                "total_lines": target_total,
                "verified": True,
            }
        dag_state.get("nodes", {}).get("reset_home", {}).update({
            "status": "completed",
            "verified": True,
            "is_active": False,
        })
        char_track_resume = bool(
            (resume_wrap_telemetry and resume_wrap_telemetry.get("is_zero_gutter"))
            or (
                last_frame
                and (
                    last_frame.get("character_tracking_mode")
                    or last_frame.get("is_wrapped_continuation")
                    or "_wrap" in str(last_frame.get("frame_id") or "")
                )
            )
        )
        char_track_line_eff = int(
            (resume_wrap_telemetry or {}).get("parent_line")
            or (last_bot if char_track_resume else 0)
        )
        char_track_top_anchor = str((resume_wrap_telemetry or {}).get("top_text_anchor") or (last_frame or {}).get("top_text_anchor") or "")
        char_track_anchor = str((resume_wrap_telemetry or {}).get("bottom_text_anchor") or (last_frame or {}).get("bottom_text_anchor") or "")
        char_track_target_anchor = str((last_frame or {}).get("target_top_text_anchor") or "")
        char_track_win: List[str] = list((last_frame or {}).get("bottom_anchor_window") or [])
        if (
            allow_ocr_wrap_check
            and not proj_is_completed
            and not char_track_anchor
            and last_frame
            and (
                (last_bot - last_top + 1) < 22
                or "_wrap" in str(last_frame.get("frame_id") or "")
                or bool(last_frame.get("character_tracking_mode"))
                or bool(last_frame.get("is_wrapped_continuation"))
            )
        ):
            try:
                import cv2 as _cv2
                from ocr_engine import detect_line_wrap_state, find_gutter_numbers_cluster
                fid_str = str(last_frame.get("frame_id") or "")
                fname_str = str(last_frame.get("filename") or f"{fid_str}.png")
                fpath = FRAMES_DIR / fname_str
                if not fpath.exists():
                    fpath = FRAMES_DIR / f"{fid_str}.png"
                if fpath.exists():
                    f_img = _cv2.imread(str(fpath))
                    if f_img is not None:
                        f_gut = find_gutter_numbers_cluster(f_img, 1.0)
                        ws = detect_line_wrap_state(f_img, 1.0, f_gut)
                        if ws.get("is_bottom_wrapped") or ws.get("is_wrapped_page"):
                            char_track_resume = True
                            char_track_top_anchor = str(ws.get("top_text_anchor") or char_track_top_anchor)
                            char_track_anchor = str(ws.get("bottom_text_anchor") or "")
                            char_track_target_anchor = str(ws.get("target_top_text_anchor") or "")
                            char_track_win = list(ws.get("bottom_anchor_window") or [])
                            if resume_wrap_telemetry is not None:
                                resume_wrap_telemetry["top_text_anchor"] = char_track_top_anchor[:80]
                                resume_wrap_telemetry["bottom_text_anchor"] = char_track_anchor[:80]
            except Exception as _we:
                print(f"[sync_resume_frontier_state] wrap check note: {_we}")

        orchestration_state["character_tracking_mode"] = char_track_resume
        orchestration_state["character_tracking_line"] = char_track_line_eff if char_track_resume else 0
        orchestration_state["active_wrap_telemetry"] = resume_wrap_telemetry if char_track_resume else None
        orchestration_state["wrap_pd_from_parent"] = int((resume_wrap_telemetry or {}).get("pd_from_parent") or 0) if char_track_resume else 0
        orchestration_state["wrap_pd_from_top"] = int((resume_wrap_telemetry or {}).get("pd_from_top") or 0) if char_track_resume else 0
        orchestration_state["top_text_anchor"] = char_track_top_anchor
        orchestration_state["bottom_text_anchor"] = char_track_anchor
        orchestration_state["target_top_text_anchor"] = char_track_target_anchor
        orchestration_state["bottom_anchor_window"] = char_track_win
        latest_alignment_status["wrap_telemetry"] = resume_wrap_telemetry if char_track_resume else None

        dag_state.get("nodes", {}).get("frame_ocr", {}).update({
            "top_line": last_top,
            "bottom_line": last_bot,
            "target_top_line": last_bot if char_track_resume else next_top,
            "character_tracking_mode": char_track_resume,
            "character_tracking_line": last_bot if char_track_resume else 0,
            "bottom_text_anchor": char_track_anchor,
            "target_top_text_anchor": char_track_target_anchor,
            "bottom_anchor_window": char_track_win,
        })
        dag_state.get("nodes", {}).get("arrow_down", {}).update({
            "prev_bottom": last_bot,
            "target_top": last_bot if char_track_resume else next_top,
            "target_top_line": last_bot if char_track_resume else next_top,
            "new_top_line": last_bot if char_track_resume else next_top,
            "character_tracking_mode": char_track_resume,
            "character_tracking_line": last_bot if char_track_resume else 0,
            "bottom_text_anchor": char_track_anchor,
            "target_top_text_anchor": char_track_target_anchor,
            "bottom_anchor_window": char_track_win,
            "eof_reached": bool(proj_is_completed or (target_total > 0 and last_bot >= target_total)),
        })
        dag_state.get("nodes", {}).get("verification_trigger", {}).update({
            "target_top": next_top,
            "target_top_line": next_top,
            "expected_top": next_top,
            "remaining_lines": max(0, target_total - last_bot) if target_total > 0 else 0,
        })
        if proj_is_completed or (target_total > 0 and last_bot >= target_total):
            cap_cnt = len(document_lines) or target_total
            dag_state.get("nodes", {}).get("document_assemble", {}).update({
                "status": "completed",
                "total_captured_lines": cap_cnt,
                "effective_bottom_line": target_total,
                "completion_percent": 100.0,
                "is_complete": True,
                "healing_step": None,
                "telemetry_insight": f"Master document: {cap_cnt:,}/{target_total:,} lines stitched (100.0%) • 100% COMPLETE ✔",
                "error": None,
            })
            orchestration_state["eof_reached"] = True
            orchestration_state["status"] = "COMPLETED"
            orchestration_state["manual_attention_required"] = False
            orchestration_state["halt_reason"] = None
            project_diagnostics_trace["is_completed"] = True
            project_diagnostics_trace["current_status"] = "COMPLETED"
            project_diagnostics_trace["last_stop_reason"] = None
            headless_telemetry_session["status"] = "COMPLETED"
            headless_telemetry_session["completion_percent"] = 100.0
            headless_telemetry_session["total_lines_reached"] = True
        else:
            cap_cnt = len(document_lines)
            pct_cur = round(min(99.9, (last_bot / max(1, target_total)) * 100.0), 1) if target_total > 0 else 0.0
            dag_state.get("nodes", {}).get("document_assemble", {}).update({
                "status": "completed" if cap_cnt > 0 else "idle",
                "total_captured_lines": cap_cnt,
                "effective_bottom_line": last_bot,
                "completion_percent": pct_cur,
                "is_complete": False,
                "error": None,
            })
            orchestration_state["eof_reached"] = False
            if orchestration_state.get("status") == "COMPLETED":
                orchestration_state["status"] = "RUNNING" if getattr(sys.modules[__name__], "capture_loop_running", False) else "IDLE"
            project_diagnostics_trace["is_completed"] = False
            if project_diagnostics_trace.get("current_status") == "COMPLETED":
                project_diagnostics_trace["current_status"] = "RUNNING" if getattr(sys.modules[__name__], "capture_loop_running", False) else "IDLE"
            headless_telemetry_session["total_lines_reached"] = False
            if headless_telemetry_session.get("status") == "COMPLETED":
                headless_telemetry_session["status"] = "RUNNING" if getattr(sys.modules[__name__], "capture_loop_running", False) else "IDLE"
            headless_telemetry_session["completion_percent"] = pct_cur
        latest_telemetry["current_top_line"] = last_top
        latest_telemetry["current_bottom_line"] = last_bot
        latest_telemetry["current_page"] = max(1, last_page)
        orchestration_state["top_line"] = last_top
        orchestration_state["bottom_line"] = last_bot
        orchestration_state["next_target_top"] = next_top
        orchestration_state["page"] = max(1, last_page)

    return {
        "has_existing_progress": bool(last_bot > 0),
        "last_top_line": last_top,
        "last_bottom_line": last_bot,
        "next_top_line": next_top,
        "last_page_index": last_page,
        "last_frame_id": last_frame.get("frame_id") if last_frame else None,
        "last_frame_filename": last_frame.get("filename") if last_frame else None,
        "last_frame_viewport_hash": last_frame.get("viewport_hash") if last_frame else None,
        "resume_wrap_telemetry": resume_wrap_telemetry,
        "target_total_lines": target_total,
        "frames_count": len(captured_frames),
        "lines_count": len(document_lines),
    }


def get_next_expected_top_line(exclude_frame_id: Optional[str] = None) -> int:
    """
    Returns the single authoritative forward capture frontier (next expected top line) across
    all captured frames and document_lines so Node 3, Node 5, Node 6, and auto-recovery never disagree.
    When exclude_frame_id is provided (e.g. Node 5 checking the expected top line for the current
    acquired frame after Node 4 has already written its lines to document_lines), lines belonging
    solely to exclude_frame_id are excluded so Node 5 never double-scrolls.
    """
    excluded_frame = captured_frames.get(exclude_frame_id) if exclude_frame_id else None
    other_frames = [
        f for f in captured_frames.values()
        if (not exclude_frame_id or f.get("frame_id") != exclude_frame_id)
        and f.get("status") != "acquired"
    ]
    if not other_frames and not document_lines:
        # Check if acquired frames with valid bounds exist before falling back to 1
        acq_frames = [
            f for f in captured_frames.values()
            if (not exclude_frame_id or f.get("frame_id") != exclude_frame_id)
            and (f.get("bottom_line", 0) or 0) > 0
        ]
        if not acq_frames:
            return int(dag_state.get("nodes", {}).get("frame_ocr", {}).get("target_top_line") or 1)
        other_frames = acq_frames
    max_frame_bot = max(((f.get("bottom_line", 0) or 0) for f in other_frames), default=0)
    if exclude_frame_id:
        # Exclude document_lines written by the excluded frame itself
        ex_top = int(excluded_frame.get("top_line", 0) or 0) if excluded_frame else 0
        doc_keys = [
            ln for ln, entry in document_lines.items()
            if (not isinstance(entry, dict) or entry.get("frame_id") != exclude_frame_id)
            and (ex_top <= 0 or ln < ex_top or ln <= max_frame_bot)
        ]
        max_doc_ln = max(doc_keys, default=0)
    else:
        max_doc_ln = max(document_lines.keys(), default=0) if document_lines else 0
    frontier = max(max_frame_bot, max_doc_ln)
    if frontier > 0:
        return int(frontier) + 1
    if exclude_frame_id and excluded_frame and not other_frames:
        return 1
    return int(dag_state.get("nodes", {}).get("frame_ocr", {}).get("target_top_line") or 1)


def prune_regressed_frames(exclude_frame_id: Optional[str] = None) -> Dict[str, Any]:
    """
    Detects and removes any anomalous regressed frames created *after* the forward capture frontier
    (for example, if a window shift caused the viewport to jump backwards and re-capture lines
    that were already verified earlier in the document).
    Ensures captured_frames ends cleanly at the highest captured line so resumption continues seamlessly.
    """
    if not captured_frames:
        return {"pruned_count": 0, "pruned_frame_ids": [], "frontier_bottom_line": 0}

    sorted_f = sorted(
        captured_frames.values(),
        key=lambda x: (x.get("page_index", 0) or 0, x.get("created_at", "") or "")
    )
    max_bot = max(((f.get("bottom_line", 0) or 0) for f in sorted_f), default=0)
    if max_bot <= 0:
        return {"pruned_count": 0, "pruned_frame_ids": [], "frontier_bottom_line": 0}

    # Find the earliest frame that reached max_bot
    frontier_idx = -1
    frontier_frame = None
    for idx, f in enumerate(sorted_f):
        if (f.get("bottom_line", 0) or 0) == max_bot:
            frontier_idx = idx
            frontier_frame = f
            # If subsequent frames are wrapped continuations of max_bot with distinct content, advance frontier_idx
            for sub_idx in range(idx + 1, len(sorted_f)):
                sf = sorted_f[sub_idx]
                if (sf.get("bottom_line", 0) or 0) == max_bot and (
                    sf.get("is_wrapped_continuation")
                    or sf.get("character_tracking_mode")
                    or "_wrap" in str(sf.get("frame_id", ""))
                ):
                    if not sf.get("content_hash") or sf.get("content_hash") != frontier_frame.get("content_hash"):
                        frontier_idx = sub_idx
                        frontier_frame = sf
            break

    if frontier_idx < 0 or frontier_idx == len(sorted_f) - 1:
        return {"pruned_count": 0, "pruned_frame_ids": [], "frontier_bottom_line": max_bot}

    pruned_ids: List[str] = []
    frontier_top = int(frontier_frame.get("top_line", 0) or 0) if frontier_frame else 0
    frontier_hash = frontier_frame.get("content_hash") if frontier_frame else None

    # Track all lines already covered up through `frontier_idx` so we NEVER prune a
    # surgical gap-fill frame (or any frame after EOF that closes a missing line range!).
    covered_before_frontier: set[int] = set()
    for pf in sorted_f[:frontier_idx + 1]:
        pt = int(pf.get("top_line", 0) or 0)
        pb = int(pf.get("bottom_line", 0) or 0)
        if pt > 0 and pb >= pt:
            covered_before_frontier.update(range(pt, pb + 1))

    for f in sorted_f[frontier_idx + 1:]:
        fid = f.get("frame_id")
        if not fid or fid == exclude_frame_id:
            continue
        f_bot = int(f.get("bottom_line", 0) or 0)
        f_top = int(f.get("top_line", 0) or 0)
        is_wrap_cont = bool(
            f.get("is_wrapped_continuation")
            or f.get("character_tracking_mode")
            or "_wrap" in str(fid)
            or (f_top > 0 and f_top == f_bot)
        )
        is_surgical_fill = "surgical gap-fill" in str(f.get("model_used") or "").lower()
        covers_gap_line = bool(
            f_top > 0
            and f_bot >= f_top
            and any(ln not in covered_before_frontier for ln in range(f_top, min(f_bot, max_bot) + 1))
        )
        # Preserve surgical gap-fill frames (unless exact duplicate of frontier) and any frame
        # that fills an uncovered internal gap in `1..max_bot`.
        is_exact_frontier_dup = bool(
            f_bot == max_bot
            and frontier_top > 0
            and f_top == frontier_top
            and (not is_wrap_cont or (frontier_hash and f.get("content_hash") == frontier_hash))
        )
        if covers_gap_line or (is_surgical_fill and not is_exact_frontier_dup and f_bot < max_bot):
            if f_top > 0 and f_bot >= f_top:
                covered_before_frontier.update(range(f_top, f_bot + 1))
            continue

        # If a frame after the frontier regressed more than 10 lines behind max_bot
        # OR is an exact duplicate retry of the frontier frame (e.g. repeated EOF captures), prune it
        if f_bot < max_bot - 10 or is_exact_frontier_dup:
            pruned_ids.append(fid)
            captured_frames.pop(fid, None)
            try:
                db.delete_frame(fid)
            except Exception:
                pass

    if pruned_ids and frontier_frame:
        f_page = int(frontier_frame.get("page_index") or (frontier_idx + 1))
        f_top = int(frontier_frame.get("top_line") or 1)
        f_bot = int(frontier_frame.get("bottom_line") or max_bot)
        latest_telemetry["current_page"] = f_page
        latest_telemetry["current_top_line"] = f_top
        latest_telemetry["current_bottom_line"] = f_bot
        orchestration_state["page"] = f_page
        orchestration_state["top_line"] = f_top
        orchestration_state["bottom_line"] = f_bot
        orchestration_state["next_target_top"] = f_bot + 1
        dag_state.get("nodes", {}).get("frame_ocr", {}).update({
            "top_line": f_top,
            "bottom_line": f_bot,
            "target_top_line": f_bot + 1
        })
        dag_state.get("nodes", {}).get("arrow_down", {}).update({
            "prev_bottom": f_bot,
            "target_top": f_bot + 1,
            "target_top_line": f_bot + 1,
            "new_top_line": f_bot + 1
        })

    return {
        "pruned_count": len(pruned_ids),
        "pruned_frame_ids": pruned_ids,
        "frontier_bottom_line": max_bot,
        "next_expected_top_line": max_bot + 1
    }


async def recover_state_after_frame_deletion(
    deleted_metas: List[Dict[str, Any]],
    project_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Cleans up document_lines (including stitched wrapped chunks) associated with deleted frames,
    resynchronizes the resume frontier and character-tracking state, and persists the updated state.
    """
    from ocr_engine import join_wrapped_row_slices

    pid = project_id or get_current_project_id()
    deleted_fids = set()
    deleted_ranges: List[Tuple[int, int]] = []
    for m in deleted_metas or []:
        if not isinstance(m, dict):
            continue
        raw_fid = str(m.get("frame_id") or "")
        if raw_fid:
            deleted_fids.add(raw_fid)
            if raw_fid.endswith(".png"):
                deleted_fids.add(raw_fid[:-4])
            else:
                deleted_fids.add(f"{raw_fid}.png")
        t_ln = int(m.get("top_line") or 0)
        b_ln = int(m.get("bottom_line") or 0)
        if t_ln > 0 and b_ln >= t_ln:
            deleted_ranges.append((t_ln, b_ln))

    # Determine line ranges still covered by remaining frames
    active_fids = set(captured_frames.keys())
    remaining_covered = set()
    max_remaining_bot = 0
    for rf in captured_frames.values():
        rt = int(rf.get("top_line") or 0)
        rb = int(rf.get("bottom_line") or 0)
        if rb > max_remaining_bot:
            max_remaining_bot = rb
        if rt > 0 and rb >= rt:
            for ln in range(rt, rb + 1):
                remaining_covered.add(ln)

    removed_lines: List[int] = []
    updated_wrapped_lines: List[int] = []

    def _is_chunk_stale(ck: str) -> bool:
        base_ck = str(ck).split("__")[0]
        return bool(base_ck in deleted_fids or ck in deleted_fids)

    for ln, entry in list(document_lines.items()):
        meta = entry.meta if hasattr(entry, "meta") else (entry if isinstance(entry, dict) else {})
        entry_fid = str(meta.get("frame_id") or "")
        base_entry_fid = entry_fid.split("__")[0]
        chunks_map = dict(meta.get("wrapped_chunks") or {})
        chunk_order = list(meta.get("wrapped_chunk_order") or [])

        if chunks_map and (any(_is_chunk_stale(k) for k in chunks_map) or any(_is_chunk_stale(k) for k in chunk_order)):
            stale_keys = [k for k in list(chunks_map.keys()) if _is_chunk_stale(k)]
            for sk in stale_keys:
                chunks_map.pop(sk, None)
            chunk_order = [k for k in chunk_order if not _is_chunk_stale(k) and k in chunks_map]
            if chunk_order and (ln in remaining_covered or not _is_chunk_stale(entry_fid)):
                ordered_texts = [chunks_map[k] for k in chunk_order if chunks_map.get(k)]
                new_text = join_wrapped_row_slices(ordered_texts) if ordered_texts else ""
                new_meta = dict(meta)
                if _is_chunk_stale(entry_fid):
                    new_meta["frame_id"] = chunk_order[0]
                new_meta["wrapped_chunks"] = chunks_map
                new_meta["wrapped_chunk_order"] = chunk_order
                new_meta["wrapped_pages_count"] = len(chunk_order)
                new_meta["last_continuation_frame_id"] = chunk_order[-1]
                new_meta.pop("text", None)
                document_lines[ln] = MasterLine(new_text, **new_meta)
                updated_wrapped_lines.append(ln)
                continue
            else:
                document_lines.pop(ln, None)
                removed_lines.append(ln)
                continue

        in_deleted_range = any(t <= ln <= b for (t, b) in deleted_ranges)
        is_deleted_fid = bool(base_entry_fid and (base_entry_fid in deleted_fids or entry_fid in deleted_fids))
        is_beyond_frontier = bool(max_remaining_bot > 0 and ln > max_remaining_bot)
        if is_beyond_frontier or ((is_deleted_fid or in_deleted_range) and ln not in remaining_covered):
            document_lines.pop(ln, None)
            removed_lines.append(ln)

    if pid and removed_lines:
        for rln in removed_lines:
            try:
                db.delete_document_lines_range(pid, rln, rln)
            except Exception:
                pass

    frontier_info = sync_resume_frontier_state()
    save_persisted_state()

    next_top = int(
        dag_state.get("nodes", {}).get("arrow_down", {}).get("target_top_line")
        or frontier_info.get("next_top_line")
        or 1
    )
    return {
        "project_id": pid,
        "deleted_frames": list(deleted_fids),
        "removed_lines_count": len(removed_lines),
        "updated_wrapped_lines": updated_wrapped_lines,
        "last_top_line": frontier_info.get("last_top_line", 0),
        "last_bottom_line": frontier_info.get("last_bottom_line", 0),
        "next_expected_top_line": next_top,
        "last_frame_id": frontier_info.get("last_frame_id"),
        "character_tracking_mode": bool(orchestration_state.get("character_tracking_mode", False)),
    }



def reconcile_eof_total_lines_and_complete_project(
    actual_eof_line: int = 0,
    project_id: Optional[str] = None,
    eof_reason: str = "",
) -> Dict[str, Any]:
    """
    Reconciles the project's target_total_lines and DAG 1 (init_end) total_lines with the true
    physical EOF line count when EOF is reached (correcting any DAG 1 over/under-estimation or
    'Offline' overlay shortfall) and marks the project as completed across SQLite, DAG state,
    and telemetry.
    """
    pid = project_id or get_current_project_id()
    proj_cur = (db.get_project(pid) if pid else (db.get_active_project() or {})) or {}
    idx_list = proj_cur.get("codescan_index") if isinstance(proj_cur.get("codescan_index"), list) else []
    part_hdr = proj_cur.get("part_header") if isinstance(proj_cur.get("part_header"), dict) else {}
    max_idx_end = max(
        (int(e.get("end_line") or e.get("endLine") or 0) for e in idx_list if isinstance(e, dict)),
        default=0,
    )
    expected_md_lines = int(part_hdr.get("expected_markdown_lines") or 0)
    max_frame_bot = max(((f.get("bottom_line", 0) or 0) for f in captured_frames.values()), default=0) if captured_frames else 0

    # Authoritative single-part upper line ceiling: prevents phantom multi-part/global line keys
    # (e.g. L95,112 leaked into an L1,078 part) from corrupting `target_total_lines`!
    bound_ceiling = 0
    if max_idx_end > 0:
        bound_ceiling = max(
            max_idx_end + 15,
            expected_md_lines + 5 if (max_idx_end <= expected_md_lines <= max_idx_end + 15) else 0,
        )
    elif max_frame_bot > 0:
        bound_ceiling = max_frame_bot + 15

    if bound_ceiling > 0 and document_lines:
        phantom_keys = [k for k in list(document_lines.keys()) if int(k) > bound_ceiling]
        if phantom_keys:
            print(
                f"[reconcile_eof_total_lines_and_complete_project] Pruning {len(phantom_keys)} phantom "
                f"out-of-bounds line(s) > {bound_ceiling} (max={max(phantom_keys)}) on {pid}"
            )
            for pk in phantom_keys:
                document_lines.pop(pk, None)

    valid_doc_keys = [int(k) for k in document_lines.keys() if bound_ceiling <= 0 or int(k) <= bound_ceiling] if document_lines else []
    max_doc_ln = max(valid_doc_keys, default=0)
    eff_actual_eof = int(actual_eof_line or 0)
    if bound_ceiling > 0 and eff_actual_eof > bound_ceiling:
        eff_actual_eof = (
            expected_md_lines
            if (max_idx_end > 0 and max_idx_end <= expected_md_lines <= max_idx_end + 15)
            else max(int(max_frame_bot or 0), int(max_idx_end + 1 if max_idx_end > 0 else 0))
        )
    corrected_total = max(eff_actual_eof, int(max_doc_ln or 0), int(max_frame_bot or 0))
    if bound_ceiling > 0 and corrected_total > bound_ceiling:
        corrected_total = (
            expected_md_lines
            if (max_idx_end > 0 and max_idx_end <= expected_md_lines <= max_idx_end + 15)
            else max(int(max_frame_bot or 0), int(max_idx_end + 1 if max_idx_end > 0 else 0))
        )
    if corrected_total <= 0:
        corrected_total = int(proj_cur.get("target_total_lines") or 0)

    prev_target = int(
        dag_state.get("nodes", {}).get("init_end", {}).get("total_lines")
        or latest_telemetry.get("target_total_lines")
        or headless_telemetry_session.get("target_total_lines")
        or 0
    )

    if corrected_total > 0:
        # Guard against prematurely marking a project `completed` when `init_end` placed lines at EOF
        # (`max_doc_ln == corrected_total`) but the body still has uncaptured gaps!
        actual_doc_cnt = len(valid_doc_keys)
        has_near_full_coverage = bool(actual_doc_cnt >= max(1, corrected_total - 4))
        if pid:
            try:
                db.update_project_target_lines(pid, corrected_total)
                if has_near_full_coverage:
                    db.update_project_status(pid, "completed")
            except Exception as dbe:
                print(f"[reconcile_eof_total_lines_and_complete_project] DB update note: {dbe}")

        offline_flag = bool(
            orchestration_state.get("offline_overlay_detected")
            or dag_state.get("nodes", {}).get("frame_ocr", {}).get("offline_overlay_detected")
            or dag_state.get("nodes", {}).get("arrow_down", {}).get("offline_overlay_detected")
        )
        was_corrected = bool(prev_target > 0 and prev_target != corrected_total)
        init_insight = (
            f"Calibrated {corrected_total:,} total lines at EOF (corrected from {prev_target:,} via EOF verification) ✔"
            if was_corrected
            else f"Calibrated {corrected_total:,} total lines at EOF ✔"
        )
        if "init_end" in dag_state.get("nodes", {}):
            dag_state["nodes"]["init_end"].update({
                "status": "completed",
                "total_lines": corrected_total,
                "offline_eof_line": corrected_total,
                "offline_overlay_detected": offline_flag,
                "evaluator": "EOF Gutter Evaluator",
                "telemetry_insight": init_insight,
                "error": None,
            })
        if "initialize" in dag_state.get("groups", {}):
            dag_state["groups"]["initialize"]["status"] = "completed"
            prog = dag_state["groups"]["initialize"].get("progress")
            if not isinstance(prog, dict):
                prog = {}
                dag_state["groups"]["initialize"]["progress"] = prog
            prog["total_lines"] = corrected_total
            prog["status"] = "completed"
            prog["percent"] = 100

        latest_telemetry["target_total_lines"] = corrected_total
        latest_telemetry["current_bottom_line"] = corrected_total
        latest_telemetry["status_message"] = (
            f"🎉 100% COMPLETE: Project verified at EOF Line {corrected_total:,} / {corrected_total:,}"
            + (f" (corrected DAG 1 total lines from {prev_target:,})" if was_corrected else "")
        )

        headless_telemetry_session["target_total_lines"] = corrected_total
        headless_telemetry_session["current_bottom_line"] = corrected_total
        headless_telemetry_session["total_lines_reached"] = True
        headless_telemetry_session["completion_percent"] = 100.0
        headless_telemetry_session["status"] = "COMPLETED"

        orchestration_state["eof_reached"] = True
        orchestration_state["status"] = "COMPLETED"
        orchestration_state["manual_attention_required"] = False
        orchestration_state["halt_reason"] = None
        orchestration_state["cursor_line"] = corrected_total

        project_diagnostics_trace["target_total_lines"] = corrected_total
        project_diagnostics_trace["is_completed"] = True
        project_diagnostics_trace["current_status"] = "COMPLETED"
        project_diagnostics_trace["last_stop_reason"] = None

        if "frame_acquire" in dag_state.get("nodes", {}):
            dag_state["nodes"]["frame_acquire"].update({
                "status": "completed",
                "is_active": False,
                "error": None,
            })
        if "arrow_down" in dag_state.get("nodes", {}):
            dag_state["nodes"]["arrow_down"].update({
                "status": "completed",
                "eof_reached": True,
                "reached": True,
                "advanced": True,
                "occluded_tail_lines": 0,
                "error": None,
                "telemetry_insight": f"Last arrow verified at EOF: Line {corrected_total:,} of {corrected_total:,} (100% EOF reached) ✔",
            })
        if "document_assemble" in dag_state.get("nodes", {}):
            cap_cnt = len(document_lines) or corrected_total
            dag_state["nodes"]["document_assemble"].update({
                "status": "completed",
                "total_captured_lines": cap_cnt,
                "effective_bottom_line": corrected_total,
                "completion_percent": 100.0,
                "is_complete": True,
                "occluded_tail_lines": 0,
                "healing_step": None,
                "telemetry_insight": f"Master document: {cap_cnt:,}/{corrected_total:,} lines stitched (100.0%) • 100% COMPLETE ✔",
                "error": None,
            })
        for grp_id in ("capture_entire_markdown", "position_navigation", "verify_assemble"):
            if grp_id in dag_state.get("groups", {}):
                dag_state["groups"][grp_id]["status"] = "completed"

        if pid:
            try:
                db.save_project_telemetry(pid, latest_telemetry, dag_state)
            except Exception:
                pass

    updated_proj = db.get_project(pid) if pid else db.get_active_project()
    return {
        "project_id": pid,
        "previous_total_lines": prev_target,
        "target_total_lines": corrected_total,
        "corrected": bool(prev_target > 0 and prev_target != corrected_total),
        "status": "completed",
        "eof_reason": eof_reason,
        "project": updated_proj,
    }


def _compute_uncovered_frame_gaps(
    frames_iter: Any,
    end_line: int,
) -> Tuple[int, int, List[List[int]]]:
    """
    Fast O(N log N) interval-merge check returning `(gap_count, missing_lines_count, gap_ranges)`
    across `1..end_line` for a collection of frame dicts. Never allocates per-line sets on 100k-line files.
    """
    end_ln = int(end_line or 0)
    if end_ln <= 0:
        return 0, 0, []
    intervals: List[Tuple[int, int]] = []
    for f in frames_iter or ():
        if not isinstance(f, dict):
            continue
        tl = int(f.get("top_line") or 0)
        bl = int(f.get("bottom_line") or f.get("safe_bottom_line") or tl or 0)
        if tl > 0 and bl >= tl:
            lo = max(1, tl)
            hi = min(end_ln, bl)
            if lo <= hi:
                intervals.append((lo, hi))
    if not intervals:
        return 1, end_ln, [[1, end_ln]]
    intervals.sort()
    gaps: List[List[int]] = []
    missing_cnt = 0
    cursor = 1
    for lo, hi in intervals:
        if lo > cursor:
            gaps.append([cursor, lo - 1])
            missing_cnt += lo - cursor
        if hi + 1 > cursor:
            cursor = hi + 1
            if cursor > end_ln:
                break
    if cursor <= end_ln:
        gaps.append([cursor, end_ln])
        missing_cnt += end_ln - cursor + 1
    return len(gaps), missing_cnt, gaps


def get_loop_diagnosis() -> Dict[str, Any]:
    """
    Computes a structured diagnostic snapshot explaining the current state of the markdown replication loop,
    why it stopped (if not running), whether manual attention is required, and what recovery/resume action is ready.
    """
    ensure_diagnostics_trace_backfilled()
    is_running = bool(getattr(sys.modules[__name__], "capture_loop_running", False))
    max_doc_ln = max(document_lines.keys(), default=0) if document_lines else 0
    max_frame_bot = max(((f.get("bottom_line", 0) or 0) for f in captured_frames.values()), default=0)
    # Never let sparse init_end EOF document_lines (e.g. 20 lines around L20,459 while frames only
    # cover L1..15,629) falsely jump frontier_line to EOF or mask open frame gaps!
    doc_is_dense = bool(document_lines and max_doc_ln > 0 and len(document_lines) >= max(1, max_doc_ln - 50))
    frontier_line = max(max_doc_ln, max_frame_bot) if doc_is_dense else (max_frame_bot or max_doc_ln)
    next_expected_top = (frontier_line + 1) if frontier_line > 0 else 1

    proj = db.get_active_project() or {}
    proj_target = int(proj.get("target_total_lines") or 0)
    proj_status_raw = str(proj.get("status") or "").lower()
    if proj_status_raw == "completed" and proj_target > 0 and frontier_line < proj_target - 4:
        try:
            if proj.get("id"):
                db.update_project_status(proj["id"], "active")
        except Exception:
            pass
        proj_status_raw = "active"

    if proj_target > 0 and proj_status_raw != "completed":
        if int(latest_telemetry.get("target_total_lines") or 0) != proj_target:
            latest_telemetry["target_total_lines"] = proj_target
        if int(headless_telemetry_session.get("target_total_lines") or 0) != proj_target:
            headless_telemetry_session["target_total_lines"] = proj_target

    if proj:
        target_lines = int(
            proj_target
            or (frontier_line if (proj_status_raw == "completed" and frontier_line > 0) else 0)
        )
    else:
        target_lines = int(
            latest_telemetry.get("target_total_lines")
            or headless_telemetry_session.get("target_total_lines")
            or dag_state.get("nodes", {}).get("init_end", {}).get("total_lines")
            or 0
        )
    from ocr_engine import is_eof_reached_with_offline_awareness
    tail_txt = ""
    if frontier_line > 0 and document_lines:
        tail_txt = "\n".join(str(document_lines.get(k, "")) for k in range(max(1, frontier_line - 6), frontier_line + 1))
    offline_det = bool(
        orchestration_state.get("offline_overlay_detected")
        or dag_state.get("nodes", {}).get("frame_ocr", {}).get("offline_overlay_detected")
        or dag_state.get("nodes", {}).get("arrow_down", {}).get("offline_overlay_detected")
    )
    is_eof, _ = is_eof_reached_with_offline_awareness(
        bottom_line=frontier_line,
        total_lines=target_lines,
        offline_detected=offline_det,
        tail_text=tail_txt,
    )
    # Check actual 1..EOF frame coverage so projects with open internal capture gaps are NEVER
    # falsely reported as "100% COMPLETED" just because frontier_line reached EOF!
    gap_check_end = max(1, (target_lines - (4 if offline_det else 0)) if target_lines > 0 else frontier_line)
    uncovered_gap_count, uncovered_missing_lines, uncovered_gap_ranges = (
        _compute_uncovered_frame_gaps(captured_frames.values(), gap_check_end)
        if (captured_frames and gap_check_end > 0)
        else (0, 0, [])
    )
    has_uncovered_frame_gaps = bool(
        uncovered_gap_count > 0 and len(document_lines) < max(1, gap_check_end - 4)
    )

    proj_status_completed = (
        (proj_status_raw == "completed")
        and (target_lines <= 0 or frontier_line >= target_lines - 4 or is_eof)
        and not has_uncovered_frame_gaps
    )
    trace_matches_proj = project_diagnostics_trace.get("project_id") in (None, proj.get("id"))
    explicitly_completed = bool(
        proj_status_completed
        or (
            not has_uncovered_frame_gaps
            and trace_matches_proj
            and (
                project_diagnostics_trace.get("is_completed")
                or orchestration_state.get("eof_reached")
                or dag_state.get("nodes", {}).get("document_assemble", {}).get("is_complete")
            )
            and (
                (target_lines > 0 and (frontier_line >= target_lines - 3 or is_eof))
                or (target_lines <= 0 and frontier_line > 0 and is_eof)
            )
        )
    )
    is_complete = bool(
        not has_uncovered_frame_gaps
        and (explicitly_completed or (target_lines > 0 and (frontier_line >= target_lines or is_eof)))
    )
    if is_complete and frontier_line > 0 and (target_lines <= 0 or frontier_line >= target_lines - 4) and target_lines != frontier_line:
        target_lines = frontier_line
    if is_complete:
        pct = 100.0
    elif has_uncovered_frame_gaps and gap_check_end > 0:
        pct = round(min(99.9, max(0.0, ((gap_check_end - uncovered_missing_lines) / float(gap_check_end)) * 100.0)), 1)
    else:
        pct = round(min(100.0, (frontier_line / max(1, target_lines)) * 100.0), 1) if target_lines > 0 else 0.0

    sorted_f = sorted(
        captured_frames.values(),
        key=lambda x: (x.get("page_index", 0) or 0, x.get("created_at", "") or "")
    )
    last_f = sorted_f[-1] if sorted_f else None
    last_ts_iso = last_f.get("created_at") if last_f else None
    last_ts_ms = _parse_iso_to_ms(last_ts_iso)
    now_ms = int(time.time() * 1000)
    sec_since_last = round(max(0.0, (now_ms - last_ts_ms) / 1000.0), 1) if last_ts_ms else None

    frontier_idx = next(
        (i for i, f in enumerate(sorted_f) if (f.get("bottom_line", 0) or 0) == frontier_line),
        -1,
    )
    regressed_frames = [
        f.get("frame_id")
        for f in (sorted_f[frontier_idx + 1 :] if frontier_idx >= 0 else [])
        if (f.get("bottom_line", 0) or 0) < frontier_line - 10
    ]

    last_stop_reason = None if is_complete else (
        orchestration_state.get("halt_reason")
        or project_diagnostics_trace.get("last_stop_reason")
        or (headless_telemetry_session.get("finish_status_message") if headless_telemetry_session.get("status") == "STOPPED" else None)
    )
    status_msg = latest_telemetry.get("status_message") or ""
    if not is_running and not is_complete and ("stopped" in status_msg.lower() or "halted" in status_msg.lower() or "failed" in status_msg.lower() or "error" in status_msg.lower()):
        last_stop_reason = status_msg

    RUNNING_LOOP_STALL_THRESHOLD_S = 180.0
    is_running_stalled = False
    stall_seconds = 0.0
    stalled_node: Optional[str] = None
    stall_reason: Optional[str] = None

    active_node_id = dag_state.get("current_active_node")
    active_node_obj = dag_state.get("nodes", {}).get(active_node_id) if active_node_id else None
    if not active_node_obj or not (active_node_obj.get("is_active") or active_node_obj.get("status") == "active"):
        for nid_chk, n_chk in dag_state.get("nodes", {}).items():
            if isinstance(n_chk, dict) and (n_chk.get("is_active") or n_chk.get("status") == "active"):
                active_node_id = nid_chk
                active_node_obj = n_chk
                break
    has_active_node_work = bool(active_node_id and active_node_obj and (active_node_obj.get("is_active") or active_node_obj.get("status") == "active"))
    # Even if the active part reached 100% captured lines (is_complete=True), a still-running
    # loop with an active post-capture node (e.g. G4.5 document_assemble / reconciliation)
    # MUST still be monitored for stalls!
    if is_running and (not is_complete or has_active_node_work):
        activity_ages: List[float] = []
        if sec_since_last is not None and not is_complete:
            activity_ages.append(float(sec_since_last))
        if has_active_node_work and isinstance(active_node_obj, dict):
            node_start_ms = _parse_iso_to_ms(active_node_obj.get("started_at_iso"))
            if node_start_ms:
                activity_ages.append(max(0.0, (now_ms - int(node_start_ms)) / 1000.0))
            elif is_complete:
                # Fallback when an active post-capture node did not populate started_at_iso:
                # check most recent G4 finished_at timestamp on peer nodes or last frame timestamp
                peer_recent_ms = 0
                for peer_id in ("batch_frames_ocr", "local_ai_ocr", "frame_ocr", "file_marker_detect"):
                    peer_n = dag_state.get("nodes", {}).get(peer_id) or {}
                    p_ms = _parse_iso_to_ms(peer_n.get("finished_at_iso")) or _parse_iso_to_ms(peer_n.get("started_at_iso"))
                    if p_ms and p_ms > peer_recent_ms:
                        peer_recent_ms = int(p_ms)
                    elif isinstance(peer_n.get("finished_at"), str) and len(peer_n["finished_at"]) == 8:
                        try:
                            today_s = datetime.now().strftime("%Y-%m-%d")
                            parsed_t = _parse_iso_to_ms(f"{today_s}T{peer_n['finished_at']}")
                            if parsed_t and parsed_t <= now_ms and parsed_t > peer_recent_ms:
                                peer_recent_ms = int(parsed_t)
                        except Exception:
                            pass
                if peer_recent_ms > 0:
                    activity_ages.append(max(0.0, (now_ms - peer_recent_ms) / 1000.0))
                elif sec_since_last is not None:
                    activity_ages.append(float(sec_since_last))
        if trace_matches_proj:
            for ev in reversed(project_diagnostics_trace.get("stop_and_restart_log", [])):
                if ev.get("event_type") in ("LOOP_STARTED", "LOOP_RESTARTED", "LOOP_AUTO_RECOVERED"):
                    ev_ms = ev.get("timestamp_ms") or _parse_iso_to_ms(ev.get("timestamp_iso"))
                    if ev_ms:
                        activity_ages.append(max(0.0, (now_ms - int(ev_ms)) / 1000.0))
                    break
        if headless_telemetry_session.get("is_active"):
            hts_last_pm = headless_telemetry_session.get("last_progress_mono")
            hts_last_ts = headless_telemetry_session.get("last_update_time") or headless_telemetry_session.get("start_time")
            if isinstance(hts_last_pm, (int, float)) and hts_last_pm > 0:
                mono_hts = time.monotonic() - float(hts_last_pm)
                if mono_hts >= 0.0:
                    activity_ages.append(mono_hts)
            elif hts_last_ts:
                try:
                    activity_ages.append(max(0.0, time.time() - float(hts_last_ts)))
                except Exception:
                    pass
        if isinstance(sequential_rescan_progress, dict) and sequential_rescan_progress.get("is_running"):
            sr_pm = sequential_rescan_progress.get("last_progress_mono")
            if isinstance(sr_pm, (int, float)) and sr_pm > 0:
                sr_age = time.monotonic() - float(sr_pm)
                if sr_age >= 0.0:
                    activity_ages.append(sr_age)
        acp = orchestration_state.get("active_cycle_progress")
        if isinstance(acp, dict):
            last_pm = acp.get("last_progress_mono")
            if isinstance(last_pm, (int, float)) and last_pm > 0:
                mono_age = time.monotonic() - float(last_pm)
                if mono_age >= 0.0:
                    activity_ages.append(mono_age)
        # Never trigger a false stall right after resuming/restarting a loop from an older DB frame timestamp!
        loop_start_mono = orchestration_state.get("loop_started_mono")
        loop_start_pid = orchestration_state.get("loop_started_project_id")
        active_proj_id = proj.get("id")
        if (
            isinstance(loop_start_mono, (int, float))
            and loop_start_mono > 0
            and (not loop_start_pid or not active_proj_id or str(loop_start_pid) == str(active_proj_id))
        ):
            loop_age = time.monotonic() - float(loop_start_mono)
            if loop_age >= 0.0:
                activity_ages.append(loop_age)
        if activity_ages:
            effective_stall_s = min(activity_ages)
            if effective_stall_s > RUNNING_LOOP_STALL_THRESHOLD_S:
                is_running_stalled = True
                stall_seconds = round(effective_stall_s, 1)
                stalled_node = (
                    active_node_id
                    or (acp.get("current_node") if isinstance(acp, dict) else None)
                    or None
                )
                stall_fmt = _fmt_dur_trace(int(effective_stall_s * 1000))
                node_suffix = f" on '{stalled_node}'" if stalled_node else ""
                stall_reason = (
                    f"Capture loop stalled{node_suffix} — no progress for {stall_fmt} "
                    f"(frontier Ln {frontier_line:,})."
                )

    root_cause_cat = "none"
    recommended_action = f"Project completed (100% verified at Line {frontier_line:,} / {target_lines:,})." if is_complete else "Pipeline is healthy."
    if is_running_stalled:
        root_cause_cat = "running_loop_stalled"
        stall_fmt = _fmt_dur_trace(int(stall_seconds * 1000))
        node_suffix = f" on '{stalled_node}'" if stalled_node else ""
        recommended_action = (
            f"Loop appears stalled{node_suffix} with no new frames for {stall_fmt}. "
            f"Click Stop or Heal & Resume to recover at Line {next_expected_top:,}."
        )
    elif not is_running and not is_complete and has_uncovered_frame_gaps and frontier_line > 0:
        root_cause_cat = "capture_gaps_pending"
        recommended_action = (
            f"Capture reached Ln {frontier_line:,} with {uncovered_gap_count} gap(s) "
            f"({uncovered_missing_lines:,} missing lines, first: L{uncovered_gap_ranges[0][0]}–L{uncovered_gap_ranges[0][1]}). "
            f"Click Resume to close remaining gaps before G4 OCR."
        )
    elif not is_running and not is_complete and frontier_line > 0:
        rsn_low = (last_stop_reason or "").lower()
        if "settled at line" in rsn_low or "navigation alignment" in rsn_low or "arrow_down" in rsn_low:
            root_cause_cat = "navigation_wrapped_or_banner_shift"
            recommended_action = (
                f"External top banner or wrapped line shifted top row Y-offset. "
                f"Dynamic toolbar-relative top-row detector & contiguous overlap tolerance are active—click Resume to continue from Line {next_expected_top}."
            )
        elif "device" in rsn_low or "adb" in rsn_low:
            root_cause_cat = "adb_connection"
            recommended_action = f"Verify Android external display connection and click Resume to continue from Line {next_expected_top}."
        elif regressed_frames:
            root_cause_cat = "regressed_frontier"
            recommended_action = f"Detected {len(regressed_frames)} regressed duplicate frames behind Line {frontier_line}. Resume will prune duplicates and continue at Line {next_expected_top}."
        else:
            root_cause_cat = "loop_interrupted"
            recommended_action = f"Capture loop paused at Line {frontier_line:,} of {target_lines:,} ({pct}%). Click Resume Capture Loop to continue from Line {next_expected_top:,}."

    scan_aborted = bool(orchestration_state.get("scan_aborted", False)) and not is_running
    manual_attention = bool(
        is_running_stalled
        or (
            not is_running
            and not is_complete
            and not scan_aborted
            and frontier_line > 0
            and (
                orchestration_state.get("manual_attention_required")
                or bool(last_stop_reason)
                or (sec_since_last is not None and sec_since_last > 120)
            )
        )
    )

    if is_running_stalled:
        status_str = "STALLED"
    elif is_complete:
        status_str = "COMPLETED"
    elif is_running:
        status_str = "RUNNING"
    elif scan_aborted:
        status_str = "ABORTED"
    elif manual_attention:
        status_str = "ATTENTION_REQUIRED"
    else:
        status_str = orchestration_state.get("status") or "IDLE"

    recent_evs = list(project_diagnostics_trace.get("stop_and_restart_log", []))[-10:]
    recent_evs.reverse()

    return {
        "loop_running": is_running,
        "status": status_str,
        "is_complete": is_complete,
        "is_stalled": is_running_stalled,
        "stall_seconds": stall_seconds,
        "stalled_node": stalled_node,
        "headless_status": "STALLED" if is_running_stalled else ("COMPLETED" if is_complete else headless_telemetry_session.get("status")),
        "orchestration_status": status_str,
        "manual_attention_required": manual_attention,
        "can_resume": bool(is_running_stalled or (not is_running and not is_complete)),
        "halt_reason": stall_reason if is_running_stalled else (None if is_running else last_stop_reason),
        "root_cause_category": root_cause_cat if (is_running_stalled or not is_running) else "none",
        "recommended_action": recommended_action if (is_running_stalled or not is_running) else f"Actively capturing toward Line {target_lines:,} (currently at Line {frontier_line:,})",
        "frontier_line": frontier_line,
        "next_expected_top_line": next_expected_top,
        "target_total_lines": target_lines,
        "verified_lines_count": len(document_lines),
        "completion_percent": pct,
        "captured_frames_count": len(captured_frames),
        "missing_gaps_count": uncovered_gap_count,
        "missing_lines_count": uncovered_missing_lines,
        "missing_gap_ranges": uncovered_gap_ranges[:20],
        "regressed_frames_count": len(regressed_frames),
        "last_frame_id": last_f.get("frame_id") if last_f else None,
        "last_frame_timestamp": last_ts_iso,
        "seconds_since_last_frame": sec_since_last,
        "total_stops": project_diagnostics_trace.get("total_stops", 0),
        "total_auto_recoveries": project_diagnostics_trace.get("total_auto_recoveries", 0),
        "total_downtime_formatted": _fmt_dur_trace(project_diagnostics_trace.get("total_downtime_ms", 0)),
        "recent_events": recent_evs
    }

def complete_headless_telemetry_session(status: str = "COMPLETED", message: Optional[str] = None) -> Dict[str, Any]:
    global headless_telemetry_session
    now = time.time()
    headless_telemetry_session["is_active"] = False
    headless_telemetry_session["end_time"] = now
    headless_telemetry_session["status"] = status
    start_t = headless_telemetry_session.get("start_time", now)
    headless_telemetry_session["elapsed_seconds"] = round(max(0.1, now - start_t), 1)

    target = headless_telemetry_session.get("target_total_lines", 0)
    cur_b = headless_telemetry_session.get("current_bottom_line", 0)
    doc_len = len(document_lines)

    if (target > 0 and (cur_b >= target or doc_len >= target)) or status == "COMPLETED":
        headless_telemetry_session["total_lines_reached"] = True
        headless_telemetry_session["completion_percent"] = 100.0
        headless_telemetry_session["finish_status_message"] = (
            message or f"🎉 100% SUCCESS: Target document lines ({target or doc_len}) reached and verified!"
        )
    else:
        headless_telemetry_session["finish_status_message"] = (
            message or f"Headless operation halted: status {status}"
        )

    try:
        from pathlib import Path
        md_file = Path("c:/Projects/Small-Fling/storage/reproduced_Matrix_main.md")
        if md_file.exists():
            headless_telemetry_session["reconstructed_markdown_path"] = str(md_file)
            headless_telemetry_session["reconstructed_markdown_size"] = md_file.stat().st_size
    except Exception:
        pass

    return headless_telemetry_session


def is_edge_connected(from_node: str, to_node: Optional[str] = None) -> bool:
    for edge in dag_state.get("edges", []):
        if edge.get("from") == from_node:
            if to_node is None or edge.get("to") == to_node:
                return bool(edge.get("enabled", True))
    return False

def sync_semaphore_states_from_edges():
    global dag_semaphore_group2_to_3, dag_semaphore_group3_to_4
    dag_semaphore_group2_to_3 = is_edge_connected("local_ai_ocr", "frame_ocr")
    dag_semaphore_group3_to_4 = is_edge_connected("arrow_down", "verification_trigger")
    dag_state["semaphore_group2_to_3"] = dag_semaphore_group2_to_3
    dag_state["semaphore_group3_to_4"] = dag_semaphore_group3_to_4
    dag_state["semaphore_group2_to_3_status"] = "open" if dag_semaphore_group2_to_3 else "blocked"
    dag_state["semaphore_group3_to_4_status"] = "open" if dag_semaphore_group3_to_4 else "blocked"
    dag_state["semaphore_status"] = "open" if (dag_semaphore_group2_to_3 and dag_semaphore_group3_to_4) else "blocked"

def set_edge_connection(from_node: str, to_node: str, enabled: bool = True) -> Dict[str, Any]:
    edges = dag_state.setdefault("edges", [])
    matched = None
    for edge in edges:
        if edge.get("from") == from_node and edge.get("to") == to_node:
            edge["enabled"] = bool(enabled)
            edge["id"] = f"{from_node}->{to_node}"
            matched = edge
            break
    if not matched and from_node != "document_assemble":
        for edge in edges:
            if edge.get("from") == from_node:
                edge["to"] = to_node
                edge["enabled"] = bool(enabled)
                edge["id"] = f"{from_node}->{to_node}"
                matched = edge
                break
    if not matched:
        matched = {
            "id": f"{from_node}->{to_node}",
            "from": from_node,
            "to": to_node,
            "enabled": bool(enabled),
            "is_loopback": (from_node == "document_assemble" and to_node == "frame_acquire"),
            "condition": "ON_EOF" if (from_node == "document_assemble" and to_node == "markdown_tag_parser") else "ON_SUCCESS"
        }
        edges.append(matched)
    sync_semaphore_states_from_edges()
    return matched

def toggle_edge_connection(edge_id: Optional[str] = None, from_node: Optional[str] = None, to_node: Optional[str] = None) -> Dict[str, Any]:
    edges = dag_state.setdefault("edges", [])
    # Alias support for group2_to_3 and group3_to_4
    if edge_id == "group2_to_3" or (from_node == "local_ai_ocr" and to_node in (None, "frame_ocr")):
        from_node, to_node = "local_ai_ocr", "frame_ocr"
        edge_id = None
    elif edge_id == "group3_to_4" or (from_node == "arrow_down" and to_node in (None, "verification_trigger")):
        from_node, to_node = "arrow_down", "verification_trigger"
        edge_id = None

    matched = None
    for edge in edges:
        if edge_id and edge.get("id") == edge_id:
            edge["enabled"] = not edge.get("enabled", True)
            matched = edge
            break
        elif from_node and edge.get("from") == from_node:
            if to_node is None or edge.get("to") == to_node:
                edge["enabled"] = not edge.get("enabled", True)
                matched = edge
                break

    if not matched and from_node and to_node:
        matched = {
            "id": f"{from_node}->{to_node}",
            "from": from_node,
            "to": to_node,
            "enabled": False,
            "is_loopback": (from_node == "document_assemble" and to_node == "frame_acquire")
        }
        edges.append(matched)

    sync_semaphore_states_from_edges()
    return matched or {"error": "Edge not found"}

def reset_default_edges() -> List[Dict[str, Any]]:
    import copy
    dag_state["edges"] = copy.deepcopy(DEFAULT_DAG_EDGES)
    sync_semaphore_states_from_edges()
    return dag_state["edges"]

current_pipeline_mode = "cloud"
selected_ocr_engine = "local"

def format_device_name(source: Optional[str]) -> str:
    s = (source or "").lower()
    return "Web Studio 💻" if "web" in s else ("Mobile App 📱" if "mobile" in s else ("Floating HUD 🪟" if "hud" in s else ("Auto-Pacer ⚡" if "pacer" in s else ("Backend API ⚙️" if "api" in s else "System ⚙️"))))

def get_current_project_id() -> Optional[str]:
    p = db.get_active_project()
    return p["id"] if p else None

def sanitize_line_text(ln: int, text: str) -> str:
    from ocr_engine import LocalOllamaStitcher
    return LocalOllamaStitcher.sanitize_line_text(ln, text)

_serialized_lines_cache_key: Tuple[int, int] = (-1, -1)
_serialized_lines_cache_val: List[Dict[str, Any]] = []

def get_serialized_lines() -> List[Dict[str, Any]]:
    global _serialized_lines_cache_key, _serialized_lines_cache_val
    if not document_lines:
        return []
    ver = getattr(document_lines, "_version", -1)
    cache_key = (ver, len(document_lines))
    try:
        from services.session_manager import session_manager as _sm
        _sess = _sm.get_current_session()
    except Exception:
        _sess = None
    if _sess is not None:
        if ver >= 0 and cache_key == _sess.serialized_lines_cache_key and _sess.serialized_lines_cache_val:
            return _sess.serialized_lines_cache_val
    elif ver >= 0 and cache_key == _serialized_lines_cache_key and _serialized_lines_cache_val:
        return _serialized_lines_cache_val

    min_k = min(document_lines.keys())
    max_k = max(document_lines.keys())
    start_k = min_k
    now_iso = datetime.now().isoformat()

    res = []
    for k in range(start_k, max_k + 1):
        it = document_lines.get(k)
        if it is not None:
            if hasattr(it, "to_serialized_dict"):
                res.append(it.to_serialized_dict(k))
            else:
                d = (
                    it.to_dict() if hasattr(it, "to_dict")
                    else (dict(it) if isinstance(it, dict)
                          else {"line_number": k, "gutter_number": k, "text": str(it), "status": "ok", "is_blank": not bool(str(it).strip()), "confidence": 1.0, "frame_id": "", "sources": [], "notes": "Master line", "updated_at": now_iso})
                )
                clean_txt = sanitize_line_text(k, d.get("text", ""))
                d["text"] = clean_txt
                d["is_blank"] = not bool(clean_txt.strip())
                res.append(d)
        else:
            res.append({
                "line_number": k,
                "gutter_number": k,
                "text": "",
                "status": "gap",
                "is_blank": True,
                "confidence": 0.0,
                "frame_id": "",
                "sources": [],
                "notes": f"Gap: Missing line #{k} (not covered in captured frames)",
                "updated_at": now_iso
            })
    if _sess is not None:
        _sess.serialized_lines_cache_key = cache_key
        _sess.serialized_lines_cache_val = res
    else:
        _serialized_lines_cache_key = cache_key
        _serialized_lines_cache_val = res
    return res

def assemble_and_save_reconstructed_markdown() -> str:
    """Stitches verified master lines in numerical order and saves to reproduced markdown files."""
    max_k = max(document_lines.keys()) if document_lines else 0
    doc_lines = []
    for ln in range(1, max_k + 1):
        val = document_lines.get(ln, "")
        if isinstance(val, dict):
            doc_lines.append(val.get("text", ""))
        elif hasattr(val, "text"):
            doc_lines.append(val.text)
        else:
            doc_lines.append(str(val))
    full_markdown = "\n".join(doc_lines)
    try:
        out_dir = Path("c:/Projects/Small-Fling/storage")
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "reproduced_Matrix_main.md").write_text(full_markdown, encoding="utf-8")
        data_dir = out_dir / "data"
        data_dir.mkdir(parents=True, exist_ok=True)
        (data_dir / "reproduced_Matrix_main.md").write_text(full_markdown, encoding="utf-8")
    except Exception as ex:
        print(f"[assemble_and_save_reconstructed_markdown] File save error: {ex}")
    return full_markdown


multipart_bundle_state: Dict[str, Any] = {
    "auto_chain_enabled": True,
    "is_multipart": False,
    "folder_name": "",
    "base_prefix": "",
    "map_file_name": "",
    "map_file": None,
    "map_files": [],
    "current_part": None,
    "total_parts": None,
    "next_part_number": None,
    "next_file_name": None,
    "available_parts": [],
    "predetermined_parts": [],
    "exported_parts": [],
    "transition_status": "idle",
    "last_transition_message": "",
    "bundle_completed": False,
    "updated_at": None
}


def _extract_canonical_filename_from_project_or_lines(proj: Dict[str, Any], lines_dict: Optional[Dict[int, Any]] = None) -> str:
    """
    Resolves the canonical markdown filename (e.g., 'CommonUI_develop_26-10-29-2-26pm_part2.md')
    from alignment status, project part_file_name, project description ('File: ...'), lines 1..10 of document_lines, or project name.
    """
    align_fn = (latest_alignment_status or {}).get("file_name") or ""
    if align_fn and re.search(r"_part\d+\.md$", align_fn, re.IGNORECASE):
        return align_fn

    part_fn = str((proj or {}).get("part_file_name") or "").strip()
    if part_fn and re.search(r"_part\d+\.md$", part_fn, re.IGNORECASE):
        return part_fn

    desc = str((proj or {}).get("description") or "")
    m_desc = re.search(r"([A-Za-z0-9_\-.]+_part\d+\.(?:md|markdown|txt))", desc, re.IGNORECASE)
    if m_desc:
        return m_desc.group(1)
    m_desc_file = re.search(r"File:\s*([A-Za-z0-9_\-.]+\.(?:md|markdown|txt))", desc, re.IGNORECASE)
    if m_desc_file:
        return m_desc_file.group(1)

    src_lines = lines_dict if lines_dict is not None else document_lines
    if src_lines:
        for ln_num in range(1, 10):
            raw_v = src_lines.get(ln_num, "")
            txt = raw_v.get("text", "") if isinstance(raw_v, dict) else str(raw_v or "")
            # Matches header like: '# CommonUI_develop_26-10-29-2-26pm (Part 2 of 3)'
            m_hdr = re.search(r"^#\s*([A-Za-z0-9_\-.]+)\s*\(\s*Part\s*(\d+)(?:\s*of\s*(\d+))?\s*\)", txt.strip(), re.IGNORECASE)
            if m_hdr:
                prefix = m_hdr.group(1).strip()
                p_num = int(m_hdr.group(2))
                return f"{prefix}_part{p_num}.md"

    return part_fn or align_fn or str((proj or {}).get("name") or "")


_last_auto_switched_desktop_part: Optional[int] = None


def sync_multipart_state_from_alignment(
    alignment_status: Optional[Dict[str, Any]] = None,
    prefer_active_project: bool = False,
) -> Dict[str, Any]:
    """
    Synchronizes multipart_bundle_state with the latest alignment status, predetermined folder manifest,
    project bundle fields (bundle_id, part_number, total_parts, part_file_name), and document header lines.
    """
    global multipart_bundle_state
    from alignment_engine import is_markdown_map_filename, parse_multipart_markdown_filename

    proj = db.get_active_project() or {}
    proj_part_num = int(proj.get("part_number") or 0) or None
    proj_total_parts = int(proj.get("total_parts") or 0) or None
    proj_bundle_id = proj.get("bundle_id")
    proj_bundle_name = proj.get("bundle_name")
    proj_part_fn = str(proj.get("part_file_name") or "").strip()

    has_explicit_align = bool(alignment_status is not None and not prefer_active_project)
    use_proj_over_align = bool(prefer_active_project or (proj_part_num and not has_explicit_align))
    align = (alignment_status or {}) if prefer_active_project else (alignment_status or latest_alignment_status or {})
    if not proj and alignment_status is None:
        passive_ref = str(
            align.get("base_prefix")
            or align.get("folder_name")
            or align.get("file_name")
            or ""
        ).strip()
        if passive_ref and is_bundle_deleted_suppressed(passive_ref):
            return multipart_bundle_state
    raw_align_fn = "" if use_proj_over_align else (align.get("file_name") or "")
    # Never let a consolidated `*_map.md` open on screen overwrite the active part filename!
    if raw_align_fn and is_markdown_map_filename(raw_align_fn):
        multipart_bundle_state["map_file_name"] = raw_align_fn
        align_fn = ""
    else:
        align_fn = raw_align_fn
    canonical_fn = (align_fn if has_explicit_align else "") or proj_part_fn or _extract_canonical_filename_from_project_or_lines(proj, document_lines)
    if canonical_fn and is_markdown_map_filename(canonical_fn):
        canonical_fn = proj_part_fn or ""
    candidate_name = canonical_fn or align_fn or proj.get("name") or ""

    mp_info = None if use_proj_over_align else align.get("multipart_info")
    if (not mp_info or not mp_info.get("is_multipart")) and not use_proj_over_align and align.get("is_multipart") and align.get("part_number") is not None:
        mp_info = dict(align)
        if not mp_info.get("base_prefix") and align_fn:
            parsed_align = parse_multipart_markdown_filename(align_fn)
            if parsed_align.get("base_prefix"):
                mp_info["base_prefix"] = parsed_align["base_prefix"]
    if not mp_info or not mp_info.get("is_multipart"):
        mp_info = parse_multipart_markdown_filename(candidate_name or canonical_fn)
    if (not mp_info or not mp_info.get("is_multipart")) and canonical_fn and canonical_fn != candidate_name:
        mp_info = parse_multipart_markdown_filename(canonical_fn)

    # Check document header lines 1..10 for total_parts (e.g., '(Part 2 of 3)' or 'Part: **2 of 3**')
    detected_total_parts = None
    if document_lines:
        for ln_num in range(1, 10):
            raw_v = document_lines.get(ln_num, "")
            txt = raw_v.get("text", "") if isinstance(raw_v, dict) else str(raw_v or "")
            m_tot = re.search(r"Part[:\s*]*(\d+)\s+of\s+(\d+)", txt, re.IGNORECASE)
            if m_tot:
                detected_total_parts = int(m_tot.group(2))
                break

    # Determine target bundle reference so foreign predetermined_parts / exported_parts from an old bundle never leak
    target_bundle_ref = (
        (mp_info.get("base_prefix") if (has_explicit_align and mp_info and mp_info.get("base_prefix")) else "")
        or (align_fn if has_explicit_align and align_fn else "")
        or proj_bundle_name
        or proj_bundle_id
        or ((mp_info or {}).get("base_prefix") or "")
        or candidate_name
    )
    proj_matches_target = bool(
        not _canonical_bundle_stem(target_bundle_ref)
        or not _canonical_bundle_stem(proj_bundle_name or proj_bundle_id or proj.get("name"))
        or _identifiers_match_same_bundle(target_bundle_ref, proj_bundle_name or proj_bundle_id or proj.get("name"))
    )
    eff_proj_total_parts = proj_total_parts if proj_matches_target else None
    eff_proj_part_num = proj_part_num if proj_matches_target else None
    eff_proj_bundle_name = proj_bundle_name if proj_matches_target else None
    eff_proj_bundle_id = proj_bundle_id if proj_matches_target else None

    if _canonical_bundle_stem(target_bundle_ref):
        raw_pred = list(multipart_bundle_state.get("predetermined_parts") or [])
        predetermined = [
            pt for pt in raw_pred
            if not (pt.get("base_prefix") or pt.get("file_name"))
            or _identifiers_match_same_bundle(target_bundle_ref, pt.get("base_prefix") or pt.get("file_name"))
        ]
        existing_mp_ref = (
            multipart_bundle_state.get("base_prefix")
            or multipart_bundle_state.get("folder_name")
            or multipart_bundle_state.get("bundle_id")
            or ""
        )
        if existing_mp_ref and not _identifiers_match_same_bundle(target_bundle_ref, existing_mp_ref):
            multipart_bundle_state["base_prefix"] = ""
            multipart_bundle_state["folder_name"] = ""
            multipart_bundle_state["bundle_id"] = None
            if not predetermined:
                multipart_bundle_state["total_parts"] = None
                multipart_bundle_state["available_parts"] = []
            multipart_bundle_state["next_part_number"] = None
            multipart_bundle_state["next_file_name"] = None
            multipart_bundle_state["predetermined_parts"] = predetermined
            multipart_bundle_state["bundle_totals"] = {}
        elif len(predetermined) != len(raw_pred):
            multipart_bundle_state["predetermined_parts"] = predetermined
            multipart_bundle_state["available_parts"] = sorted(
                {int(p["part_number"]) for p in predetermined if p.get("part_number") is not None}
            )
            multipart_bundle_state["total_parts"] = max(multipart_bundle_state["available_parts"]) if multipart_bundle_state["available_parts"] else (eff_proj_total_parts or None)
        raw_exp = list(multipart_bundle_state.get("exported_parts") or [])
        filtered_exp = [
            ep for ep in raw_exp
            if not (ep.get("base_prefix") or ep.get("file_name"))
            or _identifiers_match_same_bundle(target_bundle_ref, ep.get("base_prefix") or ep.get("file_name"))
        ]
        if len(filtered_exp) != len(raw_exp):
            multipart_bundle_state["exported_parts"] = filtered_exp
    else:
        predetermined = list(multipart_bundle_state.get("predetermined_parts") or [])

    if mp_info and mp_info.get("is_multipart"):
        multipart_bundle_state["is_multipart"] = True
        if mp_info.get("base_prefix"):
            multipart_bundle_state["base_prefix"] = mp_info["base_prefix"]
        if has_explicit_align and mp_info.get("part_number") is not None:
            multipart_bundle_state["current_part"] = int(mp_info["part_number"])
        elif eff_proj_part_num is not None:
            multipart_bundle_state["current_part"] = int(eff_proj_part_num)
        elif mp_info.get("part_number") is not None:
            multipart_bundle_state["current_part"] = int(mp_info["part_number"])
        if mp_info.get("total_parts") is not None:
            multipart_bundle_state["total_parts"] = int(mp_info["total_parts"])
        elif detected_total_parts is not None:
            multipart_bundle_state["total_parts"] = max(detected_total_parts, len(predetermined))
        elif eff_proj_total_parts:
            multipart_bundle_state["total_parts"] = max(
                int(eff_proj_total_parts),
                len(predetermined),
                int(multipart_bundle_state.get("total_parts") or 0),
            )
        if mp_info.get("next_part_number") is not None:
            multipart_bundle_state["next_part_number"] = int(mp_info["next_part_number"])
        if mp_info.get("next_file_name"):
            multipart_bundle_state["next_file_name"] = mp_info["next_file_name"]
    else:
        if candidate_name:
            parsed_proj = parse_multipart_markdown_filename(candidate_name)
            if parsed_proj.get("is_multipart"):
                multipart_bundle_state["is_multipart"] = True
                multipart_bundle_state["base_prefix"] = parsed_proj.get("base_prefix") or multipart_bundle_state.get("base_prefix", "")
                multipart_bundle_state["current_part"] = int(eff_proj_part_num or parsed_proj.get("part_number") or 1)
                if detected_total_parts is not None:
                    multipart_bundle_state["total_parts"] = detected_total_parts
                multipart_bundle_state["next_part_number"] = parsed_proj.get("next_part_number")
                multipart_bundle_state["next_file_name"] = parsed_proj.get("next_file_name")

    # Fallback to active project's bundle metadata or predetermined folder manifest
    if eff_proj_part_num or eff_proj_bundle_id or predetermined:
        multipart_bundle_state["is_multipart"] = True
        if eff_proj_bundle_name and not multipart_bundle_state.get("base_prefix"):
            multipart_bundle_state["base_prefix"] = str(eff_proj_bundle_name)
        if eff_proj_part_num and not (has_explicit_align and mp_info and mp_info.get("part_number") is not None):
            multipart_bundle_state["current_part"] = int(eff_proj_part_num)
        if eff_proj_total_parts and not multipart_bundle_state.get("total_parts"):
            multipart_bundle_state["total_parts"] = int(eff_proj_total_parts)

    eff_base_prefix = str(multipart_bundle_state.get("base_prefix") or eff_proj_bundle_name or "").strip()
    eff_tot_parts = int(multipart_bundle_state.get("total_parts") or eff_proj_total_parts or 0)
    eff_cat_folder = str(
        (proj or {}).get("category_folder")
        or multipart_bundle_state.get("category_folder")
        or ""
    ).strip()
    eff_stack_folder = str(
        (proj or {}).get("tech_stack_folder")
        or multipart_bundle_state.get("active_tech_stack_folder")
        or ""
    ).strip()
    if eff_base_prefix:
        multipart_bundle_state["folder_name"] = eff_base_prefix
        if eff_cat_folder:
            multipart_bundle_state["category_folder"] = eff_cat_folder
        nav_path = ["OneDrive", "Markdowns", eff_cat_folder or "FICUS_Platform", eff_base_prefix]
        if eff_stack_folder:
            nav_path.append(eff_stack_folder)
            multipart_bundle_state["active_tech_stack_folder"] = eff_stack_folder
        multipart_bundle_state["onedrive_folder_path"] = nav_path

    if not predetermined and eff_base_prefix and eff_tot_parts >= 2:
        predetermined = [
            {
                "part_number": i,
                "total_parts": eff_tot_parts,
                "scope_label": f"MD {i} / {eff_tot_parts}",
                "file_name": f"{eff_base_prefix}_part{i}.md",
                "base_prefix": eff_base_prefix,
                "tap_coords": [400, 180 + i * 70],
                "status": "pending",
            }
            for i in range(1, eff_tot_parts + 1)
        ]
        multipart_bundle_state["predetermined_parts"] = predetermined

    if predetermined:
        avail = sorted({int(p["part_number"]) for p in predetermined if p.get("part_number") is not None})
        if avail:
            multipart_bundle_state["available_parts"] = avail
            multipart_bundle_state["total_parts"] = max(multipart_bundle_state.get("total_parts") or 0, max(avail))
        explicit_align_part = (
            int(mp_info["part_number"])
            if (has_explicit_align and mp_info and mp_info.get("part_number") is not None)
            else None
        )
        cur_p = int(explicit_align_part or proj_part_num or multipart_bundle_state.get("current_part") or 1)
        multipart_bundle_state["current_part"] = cur_p
        next_candidates = [p for p in predetermined if int(p.get("part_number") or 0) > cur_p]
        if next_candidates:
            next_entry = min(next_candidates, key=lambda x: int(x["part_number"]))
            multipart_bundle_state["next_part_number"] = int(next_entry["part_number"])
            multipart_bundle_state["next_file_name"] = next_entry.get("file_name")
        elif avail and cur_p >= max(avail):
            multipart_bundle_state["next_part_number"] = None
            multipart_bundle_state["next_file_name"] = None

        completed_part_nums = set()
        captured_pending_ocr_part_nums = set()
        paused_part_nums = set()
        bundle_proj_by_part: Dict[int, Dict[str, Any]] = {}
        bundle_proj_by_file: Dict[str, Dict[str, Any]] = {}
        if proj_bundle_id:
            try:
                for bp in db.get_bundle_projects(str(proj_bundle_id)):
                    bp_num = int(bp.get("part_number") or 0)
                    bp_fn = str(bp.get("part_file_name") or "").strip().lower()
                    bp_target = int(bp.get("target_total_lines") or bp.get("declared_part_lines") or 0)
                    bp_captured = max(int(bp.get("max_line") or 0), int(bp.get("line_count") or 0))
                    bp_frame_cnt = int(bp.get("frame_count") or 0)
                    bp_frame_max = int(bp.get("captured_frame_max_line") or 0)
                    bp_status = str(bp.get("status") or "").lower()
                    if bp_fn:
                        bundle_proj_by_file[bp_fn] = bp
                    if bp_num > 0:
                        bundle_proj_by_part[bp_num] = bp
                        if bp_target > 0 and bp_captured >= bp_target - 4:
                            completed_part_nums.add(bp_num)
                        elif bp_status == "completed" and bp_target <= 0 and bp_captured > 0:
                            completed_part_nums.add(bp_num)
                        elif bp_frame_cnt > 0 and bp_target > 0 and bp_frame_max >= bp_target - 4:
                            captured_pending_ocr_part_nums.add(bp_num)
                        elif bp_captured > 0 or bp_frame_cnt > 0 or bp_target > 0:
                            paused_part_nums.add(bp_num)
                            if bp_status == "completed" and bp.get("id"):
                                try:
                                    db.update_project_status(bp["id"], "active")
                                except Exception:
                                    pass
            except Exception:
                pass
        sum_files = 0
        max_proj_files = 0
        sum_size_kb = 0.0
        sum_lines = 0
        sum_chars = 0
        hdr_verified_cnt = 0
        for pt in predetermined:
            pno = int(pt.get("part_number") or 0)
            pt_fn_low = str(pt.get("file_name") or "").strip().lower()
            tot_for_label = int(multipart_bundle_state.get("total_parts") or len(predetermined) or 1)
            pt["scope_label"] = f"MD {pno} / {tot_for_label}"
            bp_row = (bundle_proj_by_file.get(pt_fn_low) if pt_fn_low else None) or bundle_proj_by_part.get(pno) or {}
            if bp_row:
                if not pt.get("files_in_part") and bp_row.get("declared_files_in_part"):
                    pt["files_in_part"] = int(bp_row["declared_files_in_part"])
                if not pt.get("total_project_files") and bp_row.get("total_project_files"):
                    pt["total_project_files"] = int(bp_row["total_project_files"])
                if not pt.get("part_size_kb") and bp_row.get("declared_part_size_kb"):
                    pt["part_size_kb"] = round(float(bp_row["declared_part_size_kb"]), 2)
                if not pt.get("part_size_bytes") and bp_row.get("declared_part_size_bytes"):
                    pt["part_size_kb"] = pt.get("part_size_kb") or round(int(bp_row["declared_part_size_bytes"]) / 1024.0, 2)
                    pt["part_size_bytes"] = int(bp_row["declared_part_size_bytes"])
                if not pt.get("declared_lines") and bp_row.get("declared_part_lines"):
                    pt["declared_lines"] = int(bp_row["declared_part_lines"])
                if not pt.get("declared_chars") and bp_row.get("declared_part_chars"):
                    pt["declared_chars"] = int(bp_row["declared_part_chars"])
                if bp_row.get("max_line") or bp_row.get("line_count"):
                    pt["captured_lines"] = max(int(bp_row.get("max_line") or 0), int(bp_row.get("line_count") or 0))
                if bp_row.get("captured_frame_max_line"):
                    pt["captured_frame_max_line"] = int(bp_row.get("captured_frame_max_line") or 0)
                if not pt.get("header_verified") and (
                    pt.get("declared_lines") or pt.get("files_in_part") or pt.get("declared_chars")
                ):
                    pt["header_verified"] = True
                if bp_row.get("codescan_index"):
                    pt["codescan_index"] = list(bp_row["codescan_index"])
                    pt["codescan_index_summary"] = dict(bp_row.get("codescan_index_summary") or {})
                if bp_row.get("directory_structure"):
                    pt["directory_structure"] = dict(bp_row["directory_structure"])
                    pt["directory_structure_file_count"] = int(
                        bp_row["directory_structure"].get("file_count")
                        or len(bp_row["directory_structure"].get("file_ranges") or [])
                    )
                if bp_row.get("p0_verification"):
                    pt["p0_verification"] = dict(bp_row["p0_verification"])
                if bp_row.get("frame_count") is not None:
                    pt["frame_count"] = int(bp_row.get("frame_count") or 0)
                if bp_row.get("id"):
                    pt["project_id"] = str(bp_row["id"])
            sum_files += int(pt.get("files_in_part") or 0)
            max_proj_files = max(max_proj_files, int(pt.get("total_project_files") or 0))
            sum_size_kb += float(pt.get("part_size_kb") or 0.0)
            sum_lines += int(pt.get("declared_lines") or 0)
            sum_chars += int(pt.get("declared_chars") or 0)
            if pt.get("header_verified"):
                hdr_verified_cnt += 1
            pt["ocr_completed"] = bool(pno in completed_part_nums)
            pt["capture_completed"] = bool(pno in completed_part_nums or pno in captured_pending_ocr_part_nums)
            if pno in completed_part_nums:
                pt["status"] = "completed"
            elif pno == cur_p:
                pt["status"] = "captured" if (pno in captured_pending_ocr_part_nums and not getattr(sys.modules[__name__], "capture_loop_running", False)) else "scanning"
            elif pno in captured_pending_ocr_part_nums:
                pt["status"] = "captured"
            elif pno in paused_part_nums:
                pt["status"] = "paused"
            else:
                pt["status"] = "pending"

        multipart_bundle_state["bundle_totals"] = {
            "total_parts": int(multipart_bundle_state.get("total_parts") or len(predetermined) or 1),
            "total_project_files": max(max_proj_files, sum_files),
            "sum_files_across_parts": sum_files,
            "total_bundle_size_kb": round(sum_size_kb, 2),
            "total_bundle_lines": sum_lines,
            "total_bundle_chars": sum_chars,
            "verified_headers_count": hdr_verified_cnt,
            "all_parts_headers_read": bool(hdr_verified_cnt >= len(predetermined) and len(predetermined) > 0),
        }

    active_fn_resolved = (
        proj_part_fn
        or canonical_fn
        or (align.get("file_name") if not is_markdown_map_filename(align.get("file_name")) else "")
        or multipart_bundle_state.get("last_opened_file")
        or ""
    )
    if active_fn_resolved and not is_markdown_map_filename(active_fn_resolved):
        multipart_bundle_state["active_file_name"] = active_fn_resolved

    # Keep dag_state["nodes"]["markdown_file_change"] synchronized with multipart_bundle_state
    mfc_node = dag_state.get("nodes", {}).get("markdown_file_change")
    if isinstance(mfc_node, dict):
        cur_p_sync = int(multipart_bundle_state.get("current_part") or proj_part_num or 1)
        tot_p_sync = int(multipart_bundle_state.get("total_parts") or proj_total_parts or max(len(predetermined), 1))
        mfc_node["current_part"] = cur_p_sync
        mfc_node["total_parts"] = tot_p_sync
        mfc_node["part_progress_label"] = f"MD {cur_p_sync} / {tot_p_sync}"
        if active_fn_resolved and not is_markdown_map_filename(active_fn_resolved):
            mfc_node["active_file_name"] = active_fn_resolved
        mfc_node["next_file_name"] = multipart_bundle_state.get("next_file_name")
        mfc_node["map_file_name"] = multipart_bundle_state.get("map_file_name") or (
            (multipart_bundle_state.get("map_file") or {}).get("file_name") if isinstance(multipart_bundle_state.get("map_file"), dict) else ""
        )
        mfc_node["map_files"] = list(multipart_bundle_state.get("map_files") or [])
        mfc_node["detected_files"] = [str(p.get("file_name") or "") for p in predetermined if p.get("file_name")]
        mfc_node["predetermined_parts"] = predetermined

    multipart_bundle_state["updated_at"] = datetime.now().isoformat()
    return multipart_bundle_state


async def activate_or_create_bundle_part_project(
    part_number: int,
    file_name: Optional[str] = None,
    bundle_id: Optional[str] = None,
    bundle_name: Optional[str] = None,
    total_parts: Optional[int] = None,
    broadcast: bool = True,
    tech_stack_folder: Optional[str] = None,
    stack_part_number: Optional[int] = None,
    stack_total_parts: Optional[int] = None,
    category_folder: Optional[str] = None,
    protected_project_ids: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    Activates (or creates and activates) the SQLite project row for a specific markdown part
    (e.g. MD 2 / 15) inside a multi-part bundle (including tech-stack subfolders like
    'typescript-frontend' and 'shared-config'), preserving all sibling parts' frames and lines.
    """
    from alignment_engine import (
        is_markdown_map_filename,
        normalize_bundle_identifier_ocr,
        parse_multipart_markdown_filename,
        split_bundle_and_tech_stack,
    )

    # Guard: never create or activate a SQLite part project for a consolidated `*_map.md` file
    if file_name and is_markdown_map_filename(file_name):
        multipart_bundle_state["map_file_name"] = str(file_name).strip()
        return {
            "status": "ignored_map_file",
            "project": None,
            "project_id": None,
            "file_name": file_name,
        }

    target_part = max(1, int(part_number or 1))
    active_proj = db.get_active_project() or {}
    all_projs = db.get_projects()
    raw_predetermined = list(multipart_bundle_state.get("predetermined_parts") or [])

    mp_parsed = parse_multipart_markdown_filename(file_name, tech_stack_folder=tech_stack_folder) if file_name else {}
    file_bundle_cand = normalize_bundle_identifier_ocr(
        mp_parsed.get("parent_bundle_name") or mp_parsed.get("base_prefix") or ""
    )
    file_bundle_cand = re.sub(r'[_\-\s]*part[_\-\s#]*\d+.*$', '', file_bundle_cand, flags=re.IGNORECASE).strip("_- ")
    if file_bundle_cand:
        if bundle_name and not _identifiers_match_same_bundle(file_bundle_cand, bundle_name):
            print(
                f"[state.activate_or_create_bundle_part_project] Cross-bundle mismatch prevented: "
                f"file_name '{file_name}' ('{file_bundle_cand}') conflicts with bundle_name '{bundle_name}' — ignoring caller bundle_name"
            )
            bundle_name = None
        if bundle_id and not _identifiers_match_same_bundle(file_bundle_cand, bundle_id):
            print(
                f"[state.activate_or_create_bundle_part_project] Cross-bundle mismatch prevented: "
                f"file_name '{file_name}' ('{file_bundle_cand}') conflicts with bundle_id '{bundle_id}' — ignoring caller bundle_id"
            )
            bundle_id = None

    raw_bname_cand = normalize_bundle_identifier_ocr(
        file_bundle_cand
        or bundle_name
        or multipart_bundle_state.get("base_prefix")
        or active_proj.get("bundle_name")
        or active_proj.get("name")
        or "Bundle"
    )
    raw_bname_cand = re.sub(r'[_\-\s]*part[_\-\s#]*\d+.*$', '', raw_bname_cand, flags=re.IGNORECASE).strip("_- ") or "Bundle"
    split_b = split_bundle_and_tech_stack(raw_bname_cand, known_tech_stack=tech_stack_folder or mp_parsed.get("tech_stack_folder") or None)
    eff_bundle_name = split_b.get("parent_bundle_name") or raw_bname_cand
    slug = re.sub(r"[^a-z0-9]+", "_", eff_bundle_name.lower()).strip("_") or "bundle"
    act_bid_str = str(active_proj.get("bundle_id") or "")
    act_matches_bundle = bool(
        _identifiers_match_same_bundle(
            eff_bundle_name,
            act_bid_str or active_proj.get("bundle_name") or active_proj.get("name"),
        )
    )
    canonical_existing_bid = ""
    if not bundle_id and not act_matches_bundle:
        for _p in all_projs:
            _p_bid = str(_p.get("bundle_id") or "").strip()
            if not _p_bid:
                continue
            if split_bundle_and_tech_stack(re.sub(r"^bundle_", "", _p_bid, flags=re.IGNORECASE)).get("tech_stack_folder"):
                continue
            if _identifiers_match_same_bundle(eff_bundle_name, _p_bid) and (
                not _p.get("part_file_name")
                or _identifiers_match_same_bundle(eff_bundle_name, _p.get("part_file_name"))
            ):
                canonical_existing_bid = _p_bid
                break
    eff_bundle_id = bundle_id or (act_bid_str if act_matches_bundle else "") or canonical_existing_bid or f"bundle_{slug}"
    # If caller passed a tech-stack-scoped bundle_id (e.g. bundle_dixui_impact_typescript_frontend), unify to parent bundle_id
    if eff_bundle_id and split_bundle_and_tech_stack(re.sub(r"^bundle_", "", eff_bundle_id, flags=re.IGNORECASE)).get("tech_stack_folder"):
        eff_bundle_id = f"bundle_{slug}"
    mp_state_ref = (
        multipart_bundle_state.get("base_prefix")
        or multipart_bundle_state.get("folder_name")
        or multipart_bundle_state.get("bundle_id")
        or ""
    )
    mp_matches_bundle = bool(not mp_state_ref or _identifiers_match_same_bundle(eff_bundle_name, mp_state_ref))
    predetermined = [
        pt for pt in raw_predetermined
        if _identifiers_match_same_bundle(eff_bundle_name, pt.get("base_prefix") or pt.get("file_name") or mp_state_ref)
    ]
    if not mp_matches_bundle:
        multipart_bundle_state["predetermined_parts"] = []
        multipart_bundle_state["available_parts"] = []
        multipart_bundle_state["total_parts"] = int(total_parts or 0) or None
        multipart_bundle_state["bundle_totals"] = {}
        multipart_bundle_state["exported_parts"] = [
            ep for ep in (multipart_bundle_state.get("exported_parts") or [])
            if _identifiers_match_same_bundle(eff_bundle_name, ep.get("base_prefix") or ep.get("file_name"))
        ]
    sibling_max_total = max(
        [
            int(p.get("total_parts") or p.get("part_number") or 0)
            for p in all_projs
            if str(p.get("bundle_id") or "") == eff_bundle_id
            or _identifiers_match_same_bundle(eff_bundle_name, p.get("bundle_name") or p.get("bundle_id"))
        ]
        or [0]
    )
    eff_total_parts = max(
        int(total_parts or 0),
        int(mp_parsed.get("total_parts") or 0),
        int(multipart_bundle_state.get("total_parts") or 0) if mp_matches_bundle else 0,
        int(active_proj.get("total_parts") or 0) if act_matches_bundle else 0,
        len(predetermined),
        sibling_max_total,
        target_part,
    )
    pred_match = None
    if file_name:
        fn_low_q = normalize_bundle_identifier_ocr(file_name).lower()
        pred_match = next(
            (p for p in predetermined if str(p.get("file_name") or "").strip().lower() == fn_low_q),
            None,
        )
    if pred_match is None:
        pred_match = next((p for p in predetermined if int(p.get("part_number") or 0) == target_part), None)
    eff_file_name = normalize_bundle_identifier_ocr(
        file_name
        or (pred_match or {}).get("file_name")
        or (f"{eff_bundle_name}.md" if eff_total_parts <= 1 else f"{eff_bundle_name}_part{target_part}.md")
    )
    if not eff_file_name.lower().endswith(".md"):
        eff_file_name = f"{eff_file_name}.md"
    eff_tech_stack = str(
        tech_stack_folder
        or (pred_match or {}).get("tech_stack_folder")
        or mp_parsed.get("tech_stack_folder")
        or split_bundle_and_tech_stack(eff_file_name).get("tech_stack_folder")
        or ""
    ).strip()
    eff_stack_part = int(
        stack_part_number
        or (pred_match or {}).get("stack_part_number")
        or mp_parsed.get("stack_part_number")
        or (target_part if not eff_tech_stack else 1)
    )
    eff_stack_total = int(
        stack_total_parts
        or (pred_match or {}).get("stack_total_parts")
        or (eff_total_parts if not eff_tech_stack else 0)
    )
    same_bundle_active = bool(
        active_proj
        and (
            str(active_proj.get("bundle_id") or "").strip() == eff_bundle_id
            or _identifiers_match_same_bundle(eff_bundle_name, active_proj.get("bundle_name") or active_proj.get("name") or "")
        )
    )
    eff_category = str(
        category_folder
        or (pred_match or {}).get("category_folder")
        or multipart_bundle_state.get("category_folder")
        or multipart_bundle_state.get("base_folder_name")
        or multipart_bundle_state.get("folder_name")
        or (active_proj.get("category_folder") if same_bundle_active else "")
        or ""
    ).strip()

    # 1. If the currently active project is a DIFFERENT part that has genuinely captured its full target
    #    (measured by actual `line_count`, NOT `max_line`, which `init_end` populates at EOF on page 0!),
    #    mark it completed; if marked completed prematurely with missing lines, revert it to `active`!
    active_pid = active_proj.get("id")
    active_pnum = int(active_proj.get("part_number") or 0)
    active_line_cnt = int(active_proj.get("line_count") or 0)
    active_frames = int(active_proj.get("frame_count") or 0)
    active_target = int(active_proj.get("target_total_lines") or 0)
    if active_pid and active_pnum != target_part and active_line_cnt > 0 and active_target > 0 and active_line_cnt >= active_target - 4:
        try:
            db.update_project_status(active_pid, "completed")
        except Exception:
            pass
    elif active_pid and active_proj.get("status") == "completed" and active_target > 0 and active_line_cnt < active_target - 4:
        try:
            db.update_project_status(active_pid, "active")
        except Exception:
            pass

    # 2. Look for an existing project in the same bundle:
    #    Match exact part_file_name FIRST (so sibling tech-stack folders like typescript-frontend_part1.md
    #    and shared-config_part1.md NEVER collide!), then fallback to part_number when tech_stack matches.
    protected_pids_set = {str(x) for x in (protected_project_ids or []) if x}
    target_proj = None
    eff_fn_low = eff_file_name.strip().lower()
    for p in all_projs:
        p_bid = str(p.get("bundle_id") or "")
        p_bname = str(p.get("bundle_name") or "")
        same_bundle = (
            p_bid == eff_bundle_id
            or _identifiers_match_same_bundle(eff_bundle_name, p_bname or p_bid or p.get("name"))
        )
        if not same_bundle:
            continue
        p_fn = str(p.get("part_file_name") or "").strip().lower()
        p_nm = str(p.get("name") or "").strip().lower()
        if p_fn == eff_fn_low or (p_nm and (f"{p_nm}.md" == eff_fn_low or p_nm == eff_fn_low)):
            target_proj = p
            break
    if target_proj is None:
        for p in all_projs:
            p_bid = str(p.get("bundle_id") or "")
            p_bname = str(p.get("bundle_name") or "")
            p_num = int(p.get("part_number") or 0)
            p_ts = str(p.get("tech_stack_folder") or "").strip().lower()
            p_fn_check = str(p.get("part_file_name") or "").strip()
            p_fn_matches = (
                not p_fn_check
                or _identifiers_match_same_bundle(eff_bundle_name, p_fn_check)
            )
            if p_num == target_part and p_fn_matches and (
                p_bid == eff_bundle_id
                or _identifiers_match_same_bundle(eff_bundle_name, p_bname or p_bid)
            ) and (not eff_tech_stack or not p_ts or p_ts == eff_tech_stack.lower()):
                target_proj = p
                break

    if target_proj and target_proj.get("id"):
        target_pid = target_proj["id"]
        if target_pid != active_pid:
            db.activate_project(target_pid)
        db.update_project_bundle_metadata(
            project_id=target_pid,
            bundle_id=eff_bundle_id,
            bundle_name=eff_bundle_name,
            part_number=target_part,
            total_parts=eff_total_parts,
            part_file_name=eff_file_name,
            tech_stack_folder=eff_tech_stack,
            stack_part_number=eff_stack_part,
            stack_total_parts=eff_stack_total,
            category_folder=eff_category,
        )
        db.append_project_filename(target_pid, eff_file_name)
    elif (
        active_pid
        and str(active_pid) not in protected_pids_set
        and active_line_cnt == 0
        and active_frames == 0
        and not active_proj.get("bundle_id")
        and int(active_proj.get("part_number") or 0) <= 0
        and int(active_proj.get("declared_part_lines") or 0) <= 0
    ):
        # Active project is an unassigned empty placeholder: update it in place to represent target_part
        target_pid = active_pid
        db.update_project_bundle_metadata(
            project_id=target_pid,
            bundle_id=eff_bundle_id,
            bundle_name=eff_bundle_name,
            part_number=target_part,
            total_parts=eff_total_parts,
            part_file_name=eff_file_name,
            tech_stack_folder=eff_tech_stack,
            stack_part_number=eff_stack_part,
            stack_total_parts=eff_stack_total,
            category_folder=eff_category,
        )
        db.append_project_filename(target_pid, eff_file_name)
    else:
        # Create and activate a dedicated SQLite project row for target_part (preserving sibling parts' data!)
        clean_proj_name = re.sub(r"\.(md|markdown)$", "", eff_file_name, flags=re.IGNORECASE)
        stack_tag = f" [{eff_tech_stack}]" if eff_tech_stack else ""
        is_single_no_parts = bool(eff_total_parts <= 1 and not re.search(r"part[_\-\s]*\d+", eff_file_name, re.IGNORECASE))
        proj_desc = (
            f"Single-File Bundle{stack_tag} ({eff_file_name})"
            if is_single_no_parts
            else f"Multi-Part Bundle Part {target_part}/{eff_total_parts}{stack_tag} ({eff_file_name})"
        )
        created = db.create_project(
            name=clean_proj_name,
            description=proj_desc,
            target_total_lines=0,
            device_model=active_proj.get("device_model", "pixel_8"),
            device_name=active_proj.get("device_name", ""),
            device_serial=active_proj.get("device_serial", ""),
            target_dpi=int(active_proj.get("target_dpi") or 220),
            display_width=int(active_proj.get("display_width") or 1920),
            display_height=int(active_proj.get("display_height") or 1080),
            display_id=int(active_proj.get("display_id") or 0),
            lines_per_page=int(active_proj.get("lines_per_page") or 49),
            step_size=int(active_proj.get("step_size") or 48),
            scroll_padding_lines=int(active_proj.get("scroll_padding_lines") if active_proj.get("scroll_padding_lines") is not None else 4),
            arrow_count_init=int(active_proj.get("arrow_count_init") or 56),
            arrow_count_step=int(active_proj.get("arrow_count_step") or 28),
            settle_delay_ms=int(active_proj.get("settle_delay_ms") or 50),
            lock_device=bool(active_proj.get("lock_device", False)),
            hid_config_json=active_proj.get("hid_config_json", "{}"),
            bundle_id=eff_bundle_id,
            bundle_name=eff_bundle_name,
            part_number=target_part,
            total_parts=eff_total_parts,
            part_file_name=eff_file_name,
            tech_stack_folder=eff_tech_stack,
            stack_part_number=eff_stack_part,
            stack_total_parts=eff_stack_total,
            category_folder=eff_category,
        )
        target_pid = created.get("id")
        if target_pid:
            db.append_project_filename(target_pid, eff_file_name)

    try:
        from routers.frames_document import clear_ocr_inspect_cache
        clear_ocr_inspect_cache()
    except Exception:
        pass
    load_persisted_state()

    multipart_bundle_state["is_multipart"] = bool(eff_total_parts > 1)
    multipart_bundle_state["bundle_id"] = eff_bundle_id
    multipart_bundle_state["bundle_name"] = eff_bundle_name
    multipart_bundle_state["base_prefix"] = eff_bundle_name
    multipart_bundle_state["current_part"] = target_part
    multipart_bundle_state["total_parts"] = eff_total_parts
    multipart_bundle_state["last_opened_file"] = eff_file_name
    multipart_bundle_state["active_file_name"] = eff_file_name
    mp_sync = sync_multipart_state_from_alignment(prefer_active_project=True)

    switched_proj = db.get_project(target_pid) if target_pid else db.get_active_project()
    updated_projects = db.get_projects()
    frames_list = db.get_frames(switched_proj["id"]) if switched_proj else []
    doc_payload = None
    try:
        from routers.frames_document import _doc_payload
        doc_payload = _doc_payload()
    except Exception:
        pass

    if broadcast and switched_proj:
        await ws_manager.broadcast({
            "type": "project_switched",
            "project": switched_proj,
            "projects": updated_projects,
            "dag": dag_state,
            "telemetry": latest_telemetry,
            "diagnosis": get_loop_diagnosis(),
        })
        await ws_manager.broadcast({
            "type": "project_updated",
            "project": switched_proj,
            "projects": updated_projects,
        })
        await ws_manager.broadcast({
            "type": "frame_deleted" if frames_list else "frames_purged",
            "frames": frames_list,
        })
        if doc_payload is not None:
            await ws_manager.broadcast({
                "type": "document_updated",
                "data": doc_payload,
            })
        await ws_manager.broadcast({
            "type": "multipart_transition_status",
            "multipart_state": mp_sync,
        })

    return {
        "status": "success",
        "project_id": target_pid or (switched_proj or {}).get("id"),
        "project": switched_proj,
        "projects": updated_projects,
        "frames": frames_list,
        "document": doc_payload,
        "telemetry": latest_telemetry,
        "token_stats": token_stats,
        "dag": dag_state,
        "loop_diagnosis": get_loop_diagnosis(),
        "multipart_state": mp_sync,
        "part_number": target_part,
        "total_parts": eff_total_parts,
        "file_name": eff_file_name,
    }


def sync_folder_view_bundle_manifest(alignment_status: Dict[str, Any]) -> Dict[str, Any]:
    """
    Synchronizes `multipart_bundle_state` (and upgrades any stale 1/1 SQLite project row)
    when the Live Desktop monitor observes a Teams / OneDrive Folder View containing N part files
    (e.g. `matrix_main_26-11-08-2-05pm_part1.md .. part3.md`).
    Preserves any previously read `header_verified` detail attributes for matching part numbers.
    """
    global multipart_bundle_state
    pred_incoming = list((alignment_status or {}).get("predetermined_parts") or [])
    if not pred_incoming:
        return {"multipart_state": multipart_bundle_state, "upgraded_projects": False}

    folder_nm = str(alignment_status.get("folder_name") or alignment_status.get("base_prefix") or "").strip()
    base_pfx = str(alignment_status.get("base_prefix") or folder_nm or "").strip()
    if (base_pfx or folder_nm) and is_bundle_deleted_suppressed(base_pfx or folder_nm):
        has_matching_db_proj = any(
            _identifiers_match_same_bundle(base_pfx or folder_nm, p_row.get("bundle_name") or p_row.get("bundle_id") or p_row.get("name"))
            for p_row in db.get_projects()
        )
        if not has_matching_db_proj:
            return {"multipart_state": multipart_bundle_state, "upgraded_projects": False}

    # Deduplicate incoming parts by part_number so duplicate OCR rows can never inflate total_parts or queue entries
    dedup_incoming: Dict[int, Dict[str, Any]] = {}
    for pt in pred_incoming:
        pno = int(pt.get("part_number") or 0)
        if pno <= 0:
            continue
        prev = dedup_incoming.get(pno)
        if prev is None or float(pt.get("part_size_kb") or 0) > float(prev.get("part_size_kb") or 0):
            dedup_incoming[pno] = dict(pt)
    if not dedup_incoming:
        return {"multipart_state": multipart_bundle_state, "upgraded_projects": False}

    avail = sorted(dedup_incoming.keys())
    unique_incoming = [dedup_incoming[k] for k in avail]
    tot_parts = max(avail) if avail else max(int(alignment_status.get("total_parts") or 0), 1)

    # Never inflate tot_parts above an already header-verified total_parts from a matching SQLite part row
    verified_db_totals = []
    try:
        for p_row in db.get_projects():
            p_bname = str(p_row.get("bundle_name") or p_row.get("bundle_id") or p_row.get("name") or "")
            if _identifiers_match_same_bundle(base_pfx or folder_nm, p_bname):
                ph = p_row.get("part_header") or {}
                if isinstance(ph, dict) and ph.get("header_verified") and int(ph.get("total_parts") or 0) > 0:
                    verified_db_totals.append(int(ph["total_parts"]))
    except Exception:
        pass
    if verified_db_totals:
        verified_cap = max(verified_db_totals)
        if tot_parts > verified_cap:
            tot_parts = verified_cap
            unique_incoming = [pt for pt in unique_incoming if int(pt.get("part_number") or 0) <= verified_cap]
            avail = sorted(int(pt["part_number"]) for pt in unique_incoming)

    existing_ref = (
        multipart_bundle_state.get("base_prefix")
        or multipart_bundle_state.get("folder_name")
        or multipart_bundle_state.get("bundle_id")
        or ""
    )
    same_bundle = bool(existing_ref and base_pfx and _identifiers_match_same_bundle(base_pfx, existing_ref))
    existing_by_part: Dict[int, Dict[str, Any]] = {}
    if same_bundle:
        for old_pt in (multipart_bundle_state.get("predetermined_parts") or []):
            pno = int(old_pt.get("part_number") or 0)
            if pno > 0:
                existing_by_part[pno] = dict(old_pt)
    elif existing_ref and base_pfx and not same_bundle:
        reset_multipart_and_codescan_state(
            preserve_auto_chain=True,
            clear_alignment_filename=False,
            remove_manifest_png=False,
            persist_trace=True,
        )

    merged_parts: List[Dict[str, Any]] = []
    for pt in unique_incoming:
        pno = int(pt.get("part_number") or 0)
        m_pt = dict(pt)
        m_pt["total_parts"] = tot_parts
        m_pt["scope_label"] = f"MD {pno} / {tot_parts}"
        old_p = existing_by_part.get(pno)
        if old_p:
            for keep_k in (
                "files_in_part",
                "total_project_files",
                "part_size_kb",
                "part_size_bytes",
                "declared_lines",
                "declared_chars",
                "file_part_tag",
                "part_title_tag",
                "generated_at",
                "header_verified",
                "status",
            ):
                if old_p.get(keep_k) and not m_pt.get(keep_k):
                    m_pt[keep_k] = old_p[keep_k]
        merged_parts.append(m_pt)

    slug = re.sub(r"[^a-z0-9]+", "_", (base_pfx or folder_nm or "bundle").lower()).strip("_") or "bundle"
    bundle_id = f"bundle_{slug}"

    upgraded_projects = False
    try:
        for p_row in db.get_projects():
            p_bid = str(p_row.get("bundle_id") or "")
            p_bname = str(p_row.get("bundle_name") or p_row.get("name") or "")
            p_num = int(p_row.get("part_number") or 0)
            p_tot = int(p_row.get("total_parts") or 0)
            if p_row.get("id") and _identifiers_match_same_bundle(base_pfx or folder_nm, p_bname or p_bid):
                bundle_id = p_bid or bundle_id
                if p_tot < tot_parts:
                    db.update_project_bundle_metadata(
                        project_id=p_row["id"],
                        bundle_id=bundle_id,
                        bundle_name=base_pfx or folder_nm,
                        part_number=max(1, p_num or 1),
                        total_parts=tot_parts,
                        part_file_name=p_row.get("part_file_name") or f"{base_pfx or folder_nm}_part{max(1, p_num or 1)}.md",
                    )
                    upgraded_projects = True
    except Exception as db_upg_err:
        print(f"[sync_folder_view_bundle_manifest] DB upgrade note: {db_upg_err}")

    cur_part = int(multipart_bundle_state.get("current_part") or (avail[0] if avail else 1))
    if avail and cur_part not in avail:
        cur_part = avail[0]

    multipart_bundle_state.update({
        "is_multipart": tot_parts > 1 or len(merged_parts) > 1,
        "bundle_id": bundle_id,
        "base_prefix": base_pfx or folder_nm,
        "folder_name": folder_nm or base_pfx,
        "current_part": cur_part,
        "total_parts": tot_parts,
        "available_parts": avail,
        "predetermined_parts": merged_parts,
        "next_part_number": (cur_part + 1) if (cur_part + 1) in avail else None,
        "next_file_name": next((p.get("file_name") for p in merged_parts if int(p.get("part_number") or 0) == cur_part + 1), None),
    })
    mp_sync = sync_multipart_state_from_alignment(prefer_active_project=True)
    return {"multipart_state": mp_sync, "upgraded_projects": upgraded_projects}


async def auto_switch_project_if_open_part_changed(alignment_status: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
    """
    When the Live Desktop OCR bounding box detects that a different markdown part of the bundle
    is open on the external monitor (e.g. 'DIXUI_impact_26-11-05-9-43pm_part2.md' while MD 1/9 was active),
    automatically switches (or creates and activates) the MD 2/9 project so it transitions from QUEUED -> ACTIVE.
    Only auto-switches when the detected part on the desktop actually changes, so a user's manual part selection
    in the sidebar is not overridden by background polling of an unchanged desktop screen.
    """
    global _last_auto_switched_desktop_part
    if getattr(sys.modules[__name__], "capture_loop_running", False):
        return None
    align = alignment_status or latest_alignment_status or {}
    if align.get("is_folder_view"):
        return None
    align_fn = str(align.get("file_name") or "").strip()
    if not align_fn:
        return None
    from alignment_engine import parse_multipart_markdown_filename
    mp = parse_multipart_markdown_filename(align_fn)
    if not mp.get("is_multipart") or not mp.get("part_number"):
        return None

    detected_part = int(mp["part_number"])
    detected_prefix = str(mp.get("base_prefix") or "").strip()
    active_proj = db.get_active_project()
    if not active_proj or not active_proj.get("id"):
        # Never auto-create a brand-new SQLite project from passive Live Desktop polling
        # when there is no active project (e.g., right after the user deleted a bundle/project).
        _last_auto_switched_desktop_part = detected_part
        return None

    active_part = int(active_proj.get("part_number") or 0)
    active_prefix = str(active_proj.get("bundle_name") or "").strip()
    active_bundle_ref = str(active_proj.get("bundle_name") or active_proj.get("bundle_id") or "").strip()
    if not active_bundle_ref:
        # Active project is a standalone non-bundle project; do not hijack or spawn an unrelated bundle.
        _last_auto_switched_desktop_part = detected_part
        return None
    if detected_prefix and not _identifiers_match_same_bundle(active_bundle_ref, detected_prefix):
        _last_auto_switched_desktop_part = detected_part
        return None
    if is_bundle_deleted_suppressed(detected_prefix or align_fn, detected_part):
        _last_auto_switched_desktop_part = detected_part
        return None

    if _last_auto_switched_desktop_part is None:
        _last_auto_switched_desktop_part = detected_part
        if detected_part == active_part:
            return None
    elif detected_part == _last_auto_switched_desktop_part:
        # The file open on the desktop display has not changed since our last check;
        # respect whichever part the user currently has selected in the UI.
        return None
    else:
        _last_auto_switched_desktop_part = detected_part

    if detected_part == active_part and (not active_prefix or _identifiers_match_same_bundle(detected_prefix, active_prefix)):
        return None
    if active_prefix and detected_prefix and not _identifiers_match_same_bundle(active_prefix, detected_prefix):
        return None

    act_matches_det = bool(active_prefix and _identifiers_match_same_bundle(detected_prefix, active_prefix))
    mp_matches_det = bool(
        multipart_bundle_state.get("base_prefix")
        and _identifiers_match_same_bundle(detected_prefix, multipart_bundle_state.get("base_prefix"))
    )
    return await activate_or_create_bundle_part_project(
        part_number=detected_part,
        file_name=mp.get("file_name") or align_fn,
        bundle_id=active_proj.get("bundle_id") if act_matches_det else None,
        bundle_name=detected_prefix or active_prefix,
        total_parts=(
            mp.get("total_parts")
            or (multipart_bundle_state.get("total_parts") if mp_matches_det else None)
            or (active_proj.get("total_parts") if act_matches_det else None)
        ),
        broadcast=True,
    )


def export_project_markdown_to_disk(
    project_id: Optional[str] = None,
    explicit_file_name: Optional[str] = None
) -> Dict[str, Any]:
    """
    Exports the reconstructed markdown for the specified (or active) project to
    storage/exports/<file_name>.md and records it in multipart_bundle_state['exported_parts'].
    """
    global multipart_bundle_state
    from alignment_engine import parse_multipart_markdown_filename

    active_proj = db.get_active_project() or {}
    target_pid = project_id or active_proj.get("id")
    proj_info = active_proj if (target_pid == active_proj.get("id")) else None
    if not proj_info and target_pid:
        for p in db.get_projects():
            if p.get("id") == target_pid:
                proj_info = p
                break
    proj_info = proj_info or {}

    # ALWAYS prefer authoritative per-project SQLite document_lines when target_pid is known
    # so switching active projects can NEVER export another project's in-memory `document_lines`
    # into this bundle's disk `.md` file!
    if target_pid:
        db_lines_for_export = db.get_document_lines(target_pid)
        if db_lines_for_export:
            lines_dict = db_lines_for_export
        elif target_pid == active_proj.get("id") and target_pid == get_current_project_id():
            lines_dict = document_lines
        else:
            lines_dict = {}
    else:
        lines_dict = document_lines

    max_k = max(lines_dict.keys()) if lines_dict else 0
    doc_lines: List[str] = []
    for ln in range(1, max_k + 1):
        val = lines_dict.get(ln, "")
        if isinstance(val, dict):
            txt = val.get("text", "")
        elif hasattr(val, "text"):
            txt = val.text
        else:
            txt = str(val)
        doc_lines.append(sanitize_line_text(ln, txt))

    full_markdown = "\n".join(doc_lines)

    canonical_fn = _extract_canonical_filename_from_project_or_lines(proj_info, lines_dict)
    raw_name = (
        explicit_file_name
        or canonical_fn
        or proj_info.get("name")
        or latest_alignment_status.get("file_name")
        or f"exported_project_{target_pid or 'current'}"
    ).strip()
    safe_base = re.sub(r'[<>:"/\\|?*]+', '_', raw_name)
    if not safe_base.lower().endswith(".md"):
        safe_base = f"{safe_base}.md"

    exports_dir = Path("c:/Projects/Small-Fling/storage/exports")
    exports_dir.mkdir(parents=True, exist_ok=True)
    export_path = exports_dir / safe_base
    export_path.write_text(full_markdown, encoding="utf-8")

    # Also store individual markdown part inside storage/bundles/<bundle_id>/<safe_base>
    b_id = proj_info.get("bundle_id")
    if b_id:
        try:
            b_dir = Path("c:/Projects/Small-Fling/storage/bundles") / re.sub(r'[<>:"/\\|?*]+', '_', str(b_id))
            b_dir.mkdir(parents=True, exist_ok=True)
            (b_dir / safe_base).write_text(full_markdown, encoding="utf-8")
        except Exception:
            pass

    # Also keep reproduced_Matrix_main.md updated
    try:
        out_dir = Path("c:/Projects/Small-Fling/storage")
        (out_dir / "reproduced_Matrix_main.md").write_text(full_markdown, encoding="utf-8")
    except Exception:
        pass

    mp_parsed = parse_multipart_markdown_filename(safe_base)
    record = {
        "project_id": target_pid or "",
        "project_name": proj_info.get("name") or safe_base,
        "file_name": safe_base,
        "part_number": mp_parsed.get("part_number"),
        "base_prefix": mp_parsed.get("base_prefix") or "",
        "line_count": len(lines_dict),
        "max_line": max_k,
        "file_size_bytes": export_path.stat().st_size if export_path.exists() else len(full_markdown.encode("utf-8")),
        "export_path": str(export_path),
        "exported_at": datetime.now().isoformat()
    }

    existing = multipart_bundle_state.setdefault("exported_parts", [])
    replaced = False
    for idx, item in enumerate(existing):
        if item.get("file_name") == safe_base or (target_pid and item.get("project_id") == target_pid):
            existing[idx] = record
            replaced = True
            break
    if not replaced:
        existing.append(record)
    existing.sort(key=lambda r: (r.get("part_number") or 999, r.get("exported_at") or ""))

    return record


_ISSUE_STATUS_SET = frozenset(["flagged", "missing", "gap", "overlap_conflict", "issue", "unaligned"])

def get_document_metrics() -> Dict[str, Any]:
    doc_cnt = len(document_lines)
    if doc_cnt == 0:
        return {
            "document_lines": 0,
            "total_lines": 0,
            "verified_lines_count": 0,
            "min_line": 0,
            "max_line": 0,
            "total_frames": len(captured_frames),
            "captured_frames": len(captured_frames),
            "pending_recaptures": len(recapture_queue),
            "verified_overlaps": 0,
            "verified_overlap_lines": 0,
            "issues_count": 0,
            "issue_count": 0
        }
    min_k = min(document_lines.keys())
    max_k = max(document_lines.keys())
    total_span = max_k - min_k + 1
    gap_count = max(0, total_span - doc_cnt)
    verified_overlaps = 0
    explicit_issues = 0
    for it in document_lines.values():
        st = it.get("status", "ok") if hasattr(it, "get") else "ok"
        if st == "verified_overlap":
            verified_overlaps += 1
        elif st in _ISSUE_STATUS_SET:
            explicit_issues += 1
    total_issues = gap_count + explicit_issues
    return {
        "document_lines": doc_cnt,
        "total_lines": total_span,
        "verified_lines_count": doc_cnt,
        "min_line": min_k,
        "max_line": max_k,
        "total_frames": len(captured_frames),
        "captured_frames": len(captured_frames),
        "pending_recaptures": len(recapture_queue),
        "verified_overlaps": verified_overlaps,
        "verified_overlap_lines": verified_overlaps,
        "issues_count": total_issues,
        "issue_count": total_issues
    }

def get_fresh_telemetry() -> Dict[str, Any]:
    t = dict(latest_telemetry)
    hb = t.get("last_heartbeat")
    if not hb or (datetime.now() - datetime.fromisoformat(hb)).total_seconds() >= 4.0:
        t["is_pacing"], t["dwell_countdown_ms"], t["phase"] = False, 0, "STANDBY"
        if t.get("status_message") in ["Testing Telemetry Sync", "Idle", "Ready"]:
            t["status_message"] = "Pacer Standby / Awaiting Device Connection"
    return t

_state_initialized = False

def refresh_codescan_hierarchy_telemetry(project_id: Optional[str] = None) -> Dict[str, Any]:
    """
    Computes the live multipart part-header metadata, CODESCAN_FILE_START/END hierarchical progress,
    and instance-data OCR steering guide from `document_lines` (or pre-read [Bundle Detect] drivers
    when `document_lines` is empty), and publishes them into `latest_telemetry` and `orchestration_state`.
    """
    pid = project_id or get_current_project_id()
    if not pid and not document_lines and not multipart_bundle_state.get("predetermined_parts"):
        latest_telemetry.pop("codescan_hierarchy", None)
        orchestration_state.pop("codescan_hierarchy", None)
        return {}
    if not document_lines:
        try:
            from dag_nodes.markdown_tag_parser_node import _resolve_authoritative_part_and_bundle_drivers
            part_drv, bundle_drv = _resolve_authoritative_part_and_bundle_drivers({}, project_id=pid)
        except Exception:
            part_drv, bundle_drv = {}, {}
        decl_lns = int(part_drv.get("declared_lines") or latest_telemetry.get("target_total_lines") or 0)
        trace_pid = project_diagnostics_trace.get("project_id")
        active_file_for_pid = (
            project_diagnostics_trace.get("active_codescan_file")
            if (not trace_pid or trace_pid == pid)
            else None
        )
        empty_hier = {
            "bundle": bundle_drv or {
                "is_multipart": bool(multipart_bundle_state.get("is_multipart")),
                "bundle_name": multipart_bundle_state.get("base_prefix") or "",
                "part_number": multipart_bundle_state.get("current_part") or 1,
                "total_parts": multipart_bundle_state.get("total_parts") or 1,
                "total_project_files": int((multipart_bundle_state.get("bundle_totals") or {}).get("total_project_files") or 0),
                "total_bundle_size_kb": float((multipart_bundle_state.get("bundle_totals") or {}).get("total_bundle_size_kb") or 0.0),
                "total_bundle_lines": int((multipart_bundle_state.get("bundle_totals") or {}).get("total_bundle_lines") or 0),
                "total_bundle_chars": int((multipart_bundle_state.get("bundle_totals") or {}).get("total_bundle_chars") or 0),
            },
            "part": {
                "part_number": int(part_drv.get("part_number") or multipart_bundle_state.get("current_part") or 1),
                "total_parts": int(part_drv.get("total_parts") or multipart_bundle_state.get("total_parts") or 1),
                "file_name": part_drv.get("file_name") or multipart_bundle_state.get("active_file_name") or "",
                "file_part_tag": part_drv.get("file_part_tag") or "",
                "part_title_tag": part_drv.get("part_title_tag") or "",
                "files_captured": 0,
                "files_declared": int(part_drv.get("files_in_part") or 0),
                "total_project_files": int(part_drv.get("total_project_files") or 0),
                "size_kb_captured": 0.0,
                "size_kb_declared": float(part_drv.get("part_size_kb") or 0.0),
                "part_size_kb_captured": 0.0,
                "part_size_kb_declared": float(part_drv.get("part_size_kb") or 0.0),
                "lines_captured": 0,
                "lines_declared": decl_lns,
                "chars_captured": 0,
                "chars_declared": int(part_drv.get("declared_chars") or 0),
                "progress_pct": 0.0,
                "overall_accuracy_pct": 100.0,
                "verified_files_count": 0,
                "mismatched_files_count": 0,
            },
            "active_file": active_file_for_pid,
        }
        if part_drv:
            latest_telemetry["part_header_metadata"] = part_drv
            orchestration_state["part_header_metadata"] = part_drv
        latest_telemetry["codescan_hierarchy"] = empty_hier
        orchestration_state["codescan_hierarchy"] = empty_hier
        return empty_hier
    try:
        from dag_nodes.markdown_tag_parser_node import (
            verify_codescan_file_markers_and_metrics,
            _build_frame_range_index,
        )
        max_k = max(int(k) for k in document_lines.keys())
        md_lines = []
        for ln_i in range(1, max_k + 1):
            val = document_lines.get(ln_i, "")
            md_lines.append(val.get("text", "") if isinstance(val, dict) else (val.text if hasattr(val, "text") else str(val)))
        ranges = [
            (int(f.get("top_line") or 0), int(f.get("bottom_line") or 0), str(f.get("frame_id") or ""))
            for f in captured_frames.values()
            if int(f.get("top_line") or 0) > 0 and int(f.get("bottom_line") or 0) >= int(f.get("top_line") or 0)
        ]
        cs_res = verify_codescan_file_markers_and_metrics(
            md_lines,
            project_id=pid,
            self_heal=False,
            recover_wrapped_from_png=False,
            preloaded_frame_ranges=ranges,
        )
        part_hdr = cs_res.get("part_header_metadata", {})
        hier = cs_res.get("hierarchical_progress", {})
        guide = cs_res.get("ocr_steering_guide", {})
        proc_acc = cs_res.get("process_accuracy", {})
        cs_index = cs_res.get("codescan_index", [])
        cs_index_summary = cs_res.get("codescan_index_summary", {})
        # Guard: if this project has stale/orphan lines exceeding the part's markdown line bound,
        # filter out impossible rows so cross-part/cross-bundle lines never overwrite SQLite.
        proj_for_guard = db.get_project(pid) if pid else None
        decl_guard_lines = int(
            (proj_for_guard or {}).get("declared_part_lines")
            or (proj_for_guard or {}).get("target_total_lines")
            or part_hdr.get("declared_lines")
            or 0
        )
        decl_guard_files = int(
            (proj_for_guard or {}).get("declared_files_in_part")
            or part_hdr.get("files_in_part")
            or 0
        )
        if decl_guard_lines > 0 and cs_index:
            from dag_nodes.markdown_tag_parser_node import estimate_max_markdown_lines_for_part
            max_md_guard = estimate_max_markdown_lines_for_part(decl_guard_lines, decl_guard_files)
            cs_index = [
                e for e in cs_index
                if int(e.get("start_line") or 0) <= max_md_guard + 15
                and int(e.get("end_line") or 0) <= max_md_guard + 25
            ]
            cs_index_summary = {
                "total": len(cs_index),
                "matched": sum(1 for e in cs_index if e.get("verification_status") == "matched"),
                "mismatch": sum(1 for e in cs_index if e.get("verification_status") == "mismatch"),
                "pending": sum(1 for e in cs_index if e.get("verification_status") not in ("matched", "mismatch")),
                "has_index": len(cs_index) > 0,
            }
        latest_telemetry["part_header_metadata"] = part_hdr
        latest_telemetry["codescan_hierarchy"] = hier
        latest_telemetry["ocr_steering_guide"] = guide
        latest_telemetry["process_accuracy"] = proc_acc
        latest_telemetry["codescan_index"] = cs_index
        latest_telemetry["codescan_index_summary"] = cs_index_summary
        latest_telemetry["codescan_index_project_id"] = pid
        orchestration_state["part_header_metadata"] = part_hdr
        orchestration_state["codescan_hierarchy"] = hier
        orchestration_state["ocr_steering_guide"] = guide
        orchestration_state["process_accuracy"] = proc_acc
        orchestration_state["codescan_index"] = cs_index
        orchestration_state["codescan_index_summary"] = cs_index_summary
        orchestration_state["codescan_index_project_id"] = pid
        if "document_assemble" in dag_state.get("nodes", {}):
            dag_state["nodes"]["document_assemble"]["hierarchical_progress"] = hier
            dag_state["nodes"]["document_assemble"]["part_header_metadata"] = part_hdr
            dag_state["nodes"]["document_assemble"]["ocr_steering_guide"] = guide
            dag_state["nodes"]["document_assemble"]["process_accuracy"] = proc_acc
            dag_state["nodes"]["document_assemble"]["codescan_index"] = cs_index
            dag_state["nodes"]["document_assemble"]["codescan_index_summary"] = cs_index_summary
        if pid and cs_index and (len(captured_frames) > 0 or any(e.get("source") == "codescan_index" for e in cs_index)):
            try:
                db.update_project_codescan_index(pid, cs_index, merge=False)
            except Exception:
                pass
        sync_codescan_verification_to_trace(cs_res, persist=True)
        return hier
    except Exception as e:
        print(f"[refresh_codescan_hierarchy_telemetry] note: {e}")
        return latest_telemetry.get("codescan_hierarchy") or {}


def load_persisted_state():
    global document_lines, captured_frames, recapture_queue, token_stats, latest_telemetry, _state_initialized
    _state_initialized = True
    try:
        p = db.get_active_project()
        pid = p["id"] if p else None
        document_lines._suppress_tracking = True
        captured_frames._suppress_tracking = True
        try:
            if p and pid:
                orchestration_state["scan_aborted"] = False
                lines_db = db.get_document_lines(pid)
                document_lines.clear()
                for k, v in lines_db.items():
                    document_lines[k] = v
                frames_db = db.get_frames(pid, include_boxes=True)
                for f in frames_db:
                    t_ln = int(f.get("top_line") or 0)
                    b_ln = int(f.get("bottom_line") or 0)
                    if t_ln > 0 and b_ln >= t_ln and not f.get("lines"):
                        f["lines"] = [
                            {
                                "line_number": ln,
                                "gutter_number": ln,
                                "text": lines_db[ln].get("text", ""),
                                "row_slice_text": lines_db[ln].get("text", ""),
                                "confidence": lines_db[ln].get("confidence", 1.0),
                                "verified": bool(lines_db[ln].get("verified", True)),
                                "position_verified": True,
                                "status": "verified" if lines_db[ln].get("verified", True) else "ok",
                            }
                            for ln in range(t_ln, b_ln + 1)
                            if ln in lines_db
                        ]
                captured_frames.clear()
                captured_frames.update({f["frame_id"]: f for f in frames_db})
                tel = db.get_project_telemetry(pid)
                max_db_ln = max(lines_db.keys()) if lines_db else 0
                last_fr = frames_db[-1] if frames_db else {}
                proj_target_ln = int(p.get("target_total_lines") or 0)
                if proj_target_ln > 0 and str(p.get("status") or "").lower() == "completed" and max_db_ln < proj_target_ln - 4:
                    try:
                        db.update_project_status(pid, "active")
                        p["status"] = "active"
                    except Exception:
                        pass
                # Clear per-project codescan telemetry before applying active project's saved telemetry
                for stale_k in (
                    "codescan_hierarchy",
                    "codescan_index",
                    "codescan_index_summary",
                    "active_codescan_file",
                    "part_header_metadata",
                    "ocr_steering_guide",
                    "process_accuracy",
                ):
                    latest_telemetry.pop(stale_k, None)
                    orchestration_state.pop(stale_k, None)
                if "document_assemble" in dag_state.get("nodes", {}):
                    dag_state["nodes"]["document_assemble"].pop("codescan_index", None)
                    dag_state["nodes"]["document_assemble"].pop("codescan_index_summary", None)
                if isinstance(latest_telemetry.get("capture_telemetry"), dict):
                    latest_telemetry["capture_telemetry"]["active_codescan_file"] = None
                    latest_telemetry["capture_telemetry"]["detected_part_header"] = None
                    latest_telemetry["capture_telemetry"]["codescan_starts"] = []

                if tel.get("telemetry") and isinstance(tel["telemetry"], dict):
                    safe_tel = {
                        k: v for k, v in tel["telemetry"].items()
                        if k not in (
                            "target_total_lines",
                            "current_top_line",
                            "current_bottom_line",
                            "current_page",
                            "codescan_index",
                            "codescan_index_summary",
                        )
                    }
                    latest_telemetry.update(safe_tel)
                # Always hydrate codescan_index strictly from the active project's own SQLite row
                proj_idx = p.get("codescan_index") if isinstance(p.get("codescan_index"), list) else []
                proj_idx_sum = p.get("codescan_index_summary") if isinstance(p.get("codescan_index_summary"), dict) else {}
                latest_telemetry["codescan_index"] = list(proj_idx)
                latest_telemetry["codescan_index_summary"] = dict(proj_idx_sum)
                latest_telemetry["codescan_index_project_id"] = pid
                orchestration_state["codescan_index"] = list(proj_idx)
                orchestration_state["codescan_index_summary"] = dict(proj_idx_sum)
                orchestration_state["codescan_index_project_id"] = pid
                if tel.get("token_stats") and isinstance(tel["token_stats"], dict):
                    clean_tok = {
                        k: v for k, v in tel["token_stats"].items()
                        if k in _ALLOWED_TOKEN_STATS_KEYS
                    }
                    # Strip any legacy polluted keys (e.g. 'nodes', 'groups', 'edges') from memory too
                    for stale_k in [k for k in list(token_stats.keys()) if k not in _ALLOWED_TOKEN_STATS_KEYS]:
                        token_stats.pop(stale_k, None)
                    token_stats.update(clean_tok)
                latest_telemetry["target_total_lines"] = int(
                    proj_target_ln
                    or (max_db_ln if str(p.get("status") or "").lower() == "completed" else 0)
                    or 0
                )
                latest_telemetry["current_top_line"] = int(last_fr.get("top_line") or (min(lines_db.keys()) if lines_db else 0))
                latest_telemetry["current_bottom_line"] = int(last_fr.get("bottom_line") or max_db_ln or 0)
                latest_telemetry["current_page"] = int(last_fr.get("page_index") or len(frames_db) or 1)
                vfs_db = db.get_vfs_files(pid)
                if vfs_db:
                    ws = analyzer_workspaces.setdefault(pid, {"project_id": pid})
                    ws.setdefault("vfs_files", vfs_db)
                try:
                    sync_multipart_state_from_alignment(prefer_active_project=True)
                except Exception:
                    pass
            else:
                document_lines.clear()
                captured_frames.clear()
                reset_multipart_and_codescan_state(
                    preserve_auto_chain=True,
                    clear_alignment_filename=True,
                    remove_manifest_png=False,
                    persist_trace=True,
                )
        finally:
            document_lines._suppress_tracking = False
            captured_frames._suppress_tracking = False
            document_lines.mark_clean()
            captured_frames.mark_clean()
    except Exception as e:
        print(f"Error loading state from SQLite: {e}")

    recapture_queue.clear()
    if RECAPTURE_QUEUE_FILE.exists():
        try:
            with open(RECAPTURE_QUEUE_FILE, "r", encoding="utf-8") as f:
                recapture_queue.extend(json.load(f))
        except Exception:
            pass
    try:
        load_diagnostics_trace()
        sync_resume_frontier_state()
        ensure_diagnostics_trace_backfilled()
        refresh_codescan_hierarchy_telemetry()
    except Exception as e:
        print(f"Error loading diagnostics trace: {e}")


def save_persisted_state():
    """
    Persists dirty frames, dirty/deleted document lines, VFS files, and telemetry
    in a single SQLite WAL transaction (without rewriting multi-megabyte document_state.json).
    """
    try:
        pid = get_current_project_id()
        if not pid:
            return

        dirty_fids = set(getattr(captured_frames, "dirty_frames", set()) or set())
        if dirty_fids:
            frames_to_save = [captured_frames[fid] for fid in dirty_fids if fid in captured_frames]
        elif getattr(captured_frames, "cleared", False):
            frames_to_save = list(captured_frames.values())
        else:
            frames_to_save = []

        dirty_ln_keys = set(getattr(document_lines, "dirty_lines", set()) or set())
        deleted_ln_keys = list(getattr(document_lines, "deleted_lines", set()) or set())
        clear_all = bool(getattr(document_lines, "cleared", False))

        dirty_lines_payload = {
            ln: document_lines[ln]
            for ln in dirty_ln_keys
            if ln in document_lines
        }

        ws = analyzer_workspaces.get(pid) if hasattr(analyzer_workspaces, "get") else None
        vfs_payload = ws.get("vfs_files") if (isinstance(ws, dict) and ws.get("_vfs_dirty")) else None

        db.save_dirty_state_transaction(
            project_id=pid,
            dirty_frames=frames_to_save,
            dirty_lines=dirty_lines_payload,
            deleted_lines=deleted_ln_keys,
            clear_all_lines=clear_all,
            telemetry=dict(latest_telemetry),
            token_stats=get_clean_token_stats(),
            vfs_files=vfs_payload,
        )

        if hasattr(document_lines, "mark_clean"):
            document_lines.mark_clean()
        if hasattr(captured_frames, "mark_clean"):
            captured_frames.mark_clean()
        if isinstance(ws, dict) and ws.get("_vfs_dirty"):
            ws["_vfs_dirty"] = False

        if recapture_queue or RECAPTURE_QUEUE_FILE.exists():
            with open(RECAPTURE_QUEUE_FILE, "w", encoding="utf-8") as f:
                json.dump(list(recapture_queue), f, indent=2, cls=NumpySafeJSONEncoder)
    except Exception as e:
        print(f"Error saving state to SQLite: {e}")

def evaluate_dag_node_5_trigger_sync(eval_results: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    """
    Evaluates configured deterministic qualifiers to determine if DAG Node 5 trigger
    should proceed or be prevented.
    """
    node_5 = dag_state["nodes"].get("verification_trigger", {})
    cfg = node_5.get("config", {})
    prevent_enforced = cfg.get("prevent_trigger_on_issue", True)
    qualifiers_cfg = cfg.get("qualifiers", {})

    active_issues = []
    # Check latest issues cached from classifiers or telemetry
    if eval_results is not None:
        known_issues = eval_results
        latest_telemetry["classifier_issues"] = eval_results
    else:
        known_issues = latest_telemetry.get("classifier_issues", [])
    issue_map = {item.get("classifier_id", ""): item for item in known_issues}

    # Also evaluate OCR degradation directly from captured frames
    sorted_f = sorted(captured_frames.values(), key=lambda x: (x.get("page_index", 0) or 0, x.get("created_at", "")))
    if sorted_f:
        last_f = sorted_f[-1]
        status = last_f.get("status", "")
        cnt = last_f.get("extracted_line_count", 0)
        t_line = last_f.get("top_line", 0)
        b_line = last_f.get("bottom_line", 0)
        has_valid_bounds = bool(t_line > 0 and b_line >= t_line)

        if status.startswith("error"):
            issue_map["ocr_degraded"] = {
                "classifier_id": "ocr_degraded",
                "issue_detected": True,
                "issue_name": "previous ocr capture degraded",
                "details": f"Previous frame failed OCR: {status}"
            }
        elif len(sorted_f) >= 2:
            prev_f = sorted_f[-2]
            prev_cnt = prev_f.get("extracted_line_count", 0)
            if prev_cnt >= 20 and cnt < 5 and not has_valid_bounds:
                issue_map["ocr_degraded"] = {
                    "classifier_id": "ocr_degraded",
                    "issue_detected": True,
                    "issue_name": "previous ocr capture degraded",
                    "details": f"OCR line count dropped severely ({prev_cnt} -> {cnt} lines)"
                }
        elif cnt == 0 and status == "processed" and not has_valid_bounds:
            issue_map["ocr_degraded"] = {
                "classifier_id": "ocr_degraded",
                "issue_detected": True,
                "issue_name": "previous ocr capture degraded",
                "details": "0 lines extracted from previous page"
            }

    reasons = []
    qualifier_statuses = {}

    for q_id, q_info in qualifiers_cfg.items():
        is_enabled = q_info.get("enabled", True)
        issue = issue_map.get(q_id)
        has_issue = bool(issue and issue.get("issue_detected", False))

        qualifier_statuses[q_id] = {
            "name": q_info.get("name", q_id),
            "description": q_info.get("description", ""),
            "enabled": is_enabled,
            "severity": q_info.get("severity", "blocking"),
            "issue_detected": has_issue,
            "details": (issue.get("details") or issue.get("issue_name")) if has_issue else "Clean / Satisfied"
        }

        # Keyboard, view mode, and non-clipping fullscreen issues are non-blocking warnings;
        # HOWEVER, if an unmaximized/shifted window is actively clipping the line gutter, keep it
        # blocking so Node 7 immediately invokes auto_heal_pipeline_environment to maximize via □!
        is_gutter_clipped_fs = bool(
            q_id == "markdown_fullscreen"
            and isinstance(issue, dict)
            and isinstance(issue.get("metadata"), dict)
            and issue["metadata"].get("gutter_clipped")
        )
        if q_id in ("keyboard_open", "view_mode", "markdown_fullscreen") and not is_gutter_clipped_fs:
            qualifier_statuses[q_id]["severity"] = "warning"

        if prevent_enforced and is_enabled and has_issue and qualifier_statuses[q_id].get("severity") == "blocking":
            reasons.append(f"{q_info.get('name')}: {qualifier_statuses[q_id]['details']}")

    is_prevented = len(reasons) > 0
    decision = {
        "allowed": not is_prevented,
        "prevented": is_prevented,
        "reasons": reasons,
        "evaluated_at": datetime.now().isoformat(),
        "qualifier_statuses": qualifier_statuses
    }
    node_5["trigger_decision"] = decision
    return decision

def update_dag_after_frame(frame_id: str, top_line: int, bottom_line: int):
    global orchestration_state, latest_telemetry, dag_state
    cur_p = orchestration_state.get("page", 1)
    orchestration_state["top_line"] = top_line
    orchestration_state["bottom_line"] = bottom_line
    orchestration_state["next_target_top"] = bottom_line + 1
    orchestration_state["page"] = cur_p + 1
    orchestration_state["active_step"] = "LOOP_EVAL"
    orchestration_state["updated_at"] = datetime.now().isoformat()
    latest_telemetry["current_top_line"] = top_line
    latest_telemetry["current_bottom_line"] = bottom_line
    latest_telemetry["current_page"] = cur_p
    target = latest_telemetry.get("target_total_lines", 0)

    sorted_f = sorted(captured_frames.values(), key=lambda x: (x.get("page_index", 0) or 0, x.get("created_at", "")))
    is_verified = True
    if len(sorted_f) >= 2:
        prev_f = sorted_f[-2]
        expected_top = prev_f.get("bottom_line", 0) + 1
        is_verified = (top_line == expected_top or abs(top_line - expected_top) <= 1)

    is_complete = (target > 0 and bottom_line >= target)

    # Evaluate deterministic qualifiers for Node 5 trigger decision
    decision = evaluate_dag_node_5_trigger_sync()

    node_status = "completed" if is_complete else ("prevented" if decision["prevented"] else "looping")

    dag_state["nodes"]["frame_acquire"].update({"status": "completed"})
    dag_state["nodes"]["frame_ocr"].update({"status": "completed", "top_line": top_line, "bottom_line": bottom_line})
    target_top = bottom_line + 1
    visible_lines = max(1, bottom_line - top_line + 1)
    pad = orchestration_state.get("scroll_padding_lines", 4)
    step_arrows = orchestration_state.get("arrow_count_step") or (visible_lines + pad)
    init_arrows = orchestration_state.get("arrow_count_init") or (step_arrows * 2)
    predicted_arrows = init_arrows if top_line == 1 else step_arrows
    if "arrow_down" in dag_state["nodes"]:
        dag_state["nodes"]["arrow_down"].update({
            "target_top_line": target_top,
            "target_top": target_top,
            "prev_bottom": bottom_line,
            "arrow_count": predicted_arrows
        })
    if "verification_trigger" in dag_state["nodes"]:
        dag_state["nodes"]["verification_trigger"].update({
            "target_top_line": target_top,
            "target_top": target_top,
            "expected_top": target_top
        })
    dag_state["nodes"]["verification_trigger"].update({
        "status": node_status,
        "verified_top_transition": is_verified,
        "is_complete": is_complete,
        "trigger_decision": decision,
        "loop_count": dag_state["nodes"]["verification_trigger"].get("loop_count", 0) + 1,
        "remaining_lines": max(0, target - bottom_line) if target > 0 else 0
    })

    if decision["prevented"]:
        dag_state["current_active_node"] = "verification_trigger"
        orchestration_state["status"] = "PAUSED_QUALIFIER_ISSUE"
        orchestration_state["step_label"] = f"Trigger Prevented: {', '.join(decision['reasons'][:2])}"
    else:
        dag_state["current_active_node"] = "verification_trigger" if is_complete else "arrow_down"

    if is_complete and not decision["prevented"]:
        orchestration_state["status"] = "COMPLETED"
        orchestration_state["step_label"] = f"Transcription Complete (Target {target} Lines Met) ✔"
        latest_telemetry["phase"] = "COMPLETED"
        latest_telemetry["is_pacing"] = False
        latest_telemetry["status_message"] = f"Document Pacing Complete: {bottom_line}/{target} lines transcribed ✔"

    try:
        refresh_codescan_hierarchy_telemetry()
    except Exception:
        pass


async def warmup_startup_ocr_and_wrap_state() -> None:
    """
    Runs AFTER Uvicorn has bound port 8000 (scheduled in FastAPI lifespan) so cold RapidOCR /
    ONNX Runtime initialization (~20s) and wrapped-page frontier hydration never delay HTTP
    readiness or cause Vite ECONNREFUSED errors during startup.
    """
    await asyncio.sleep(0.2)
    try:
        await asyncio.to_thread(sync_resume_frontier_state, allow_ocr_wrap_check=True)
    except Exception as exc:
        print(f"[warmup_startup_ocr_and_wrap_state] note: {exc}")


load_persisted_state()


# ── MULTI-SESSION CONCURRENCY BINDING ────────────────────────────────────────
# Registers the initial containers as the "default" session (100% compatible with
# single-session clients and tests), swaps module globals to transparent session
# proxies for internal `state.py` functions, and wraps `sys.modules[__name__]` in
# `_SessionAwareStateModule` so external callers (`state.dag_state`, `state.capture_loop_running`,
# etc.) receive/mutate the real native objects belonging to the current session!
def _install_session_aware_state_proxies() -> None:
    import copy as _copy
    import types as _types
    from services.session_manager import (
        _SessionDictProxy,
        _SessionListProxy,
        _SessionProxyMixin,
        session_manager as _sm,
    )

    try:
        from fastapi.encoders import ENCODERS_BY_TYPE
        ENCODERS_BY_TYPE[_SessionDictProxy] = lambda p: dict(p._unwrap())
        ENCODERS_BY_TYPE[_SessionListProxy] = lambda p: list(p._unwrap())
    except Exception:
        pass

    _dict_container_names = (
        "document_lines",
        "captured_frames",
        "token_stats",
        "latest_telemetry",
        "latest_alignment_status",
        "orchestration_state",
        "project_diagnostics_trace",
        "dag_state",
        "multipart_bundle_state",
        "headless_telemetry_session",
        "sequential_rescan_progress",
        "analyzer_workspaces",
        "active_project_background_tasks",
    )
    _list_container_names = ("recapture_queue",)
    _scalar_names = frozenset({
        "capture_loop_running",
        "bundle_detect_running",
        "headless_mode",
        "is_sequential_rescan_running",
        "cancel_sequential_rescan",
    })
    _all_container_names = frozenset(_dict_container_names + _list_container_names)

    g = globals()
    default_containers: Dict[str, Any] = {name: g[name] for name in _all_container_names}

    # Deep-copy clean initial templates (with empty frames/lines/tasks) for newly spawned sessions
    template_token_stats = {
        "total_prompt_tokens": 0, "total_candidates_tokens": 0, "total_tokens": 0, "total_api_calls": 0, "estimated_cost_usd": 0.0,
        "mobile_tokens": {"prompt_tokens": 0, "candidates_tokens": 0, "total_tokens": 0},
    }
    template_latest_telemetry = _copy.deepcopy(default_containers["latest_telemetry"])
    template_latest_telemetry.update({
        "is_pacing": False,
        "phase": "IDLE",
        "status_message": "Rehydrate Studio ready",
        "current_top_line": 0,
        "current_bottom_line": 0,
        "current_page": 0,
    })
    template_alignment = _copy.deepcopy(default_containers["latest_alignment_status"])
    template_orch = _copy.deepcopy(default_containers["orchestration_state"])
    template_orch.update({"status": "IDLE", "active_step": "START_READY", "eof_reached": False, "manual_attention_required": False, "halt_reason": None})
    template_trace = _copy.deepcopy(default_containers["project_diagnostics_trace"])
    template_dag = _copy.deepcopy(default_containers["dag_state"])
    for _nv in (template_dag.get("nodes") or {}).values():
        if isinstance(_nv, dict):
            _nv["status"] = "idle"
            _nv["is_active"] = False
            _nv["error"] = None
    for _gv in (template_dag.get("groups") or {}).values():
        if isinstance(_gv, dict):
            _gv["status"] = "idle"
            _gv["progress"] = None
            _gv["bundle_map_summary"] = None
    template_dag["current_active_node"] = None
    template_dag["current_active_group"] = None
    template_mp = {
        "auto_chain_enabled": True,
        "is_multipart": False,
        "bundle_id": None,
        "folder_name": "",
        "base_prefix": "",
        "map_file_name": "",
        "map_file": None,
        "map_files": [],
        "bundle_map_schema": None,
        "bundle_map_summary": None,
        "current_part": None,
        "total_parts": None,
        "next_part_number": None,
        "next_file_name": None,
        "available_parts": [],
        "predetermined_parts": [],
        "exported_parts": [],
        "bundle_totals": {},
        "active_file_name": "",
        "last_opened_file": "",
        "transition_status": "idle",
        "last_transition_message": "",
        "bundle_completed": False,
    }
    template_headless = _copy.deepcopy(default_containers["headless_telemetry_session"])
    template_headless.update({"is_active": False, "status": "IDLE"})
    template_rescan = {
        "is_running": False,
        "current_index": 0,
        "total_frames": 0,
        "current_frame_id": None,
        "current_top_line": 0,
        "current_bottom_line": 0,
        "total_verified_lines": 0,
        "status_message": "Ready",
    }

    def _fresh_session_containers() -> Dict[str, Any]:
        return {
            "document_lines": MasterDocumentLines(),
            "captured_frames": CapturedFramesDict(),
            "recapture_queue": [],
            "token_stats": _copy.deepcopy(template_token_stats),
            "latest_telemetry": _copy.deepcopy(template_latest_telemetry),
            "latest_alignment_status": _copy.deepcopy(template_alignment),
            "orchestration_state": _copy.deepcopy(template_orch),
            "project_diagnostics_trace": _copy.deepcopy(template_trace),
            "dag_state": _copy.deepcopy(template_dag),
            "multipart_bundle_state": _copy.deepcopy(template_mp),
            "headless_telemetry_session": _copy.deepcopy(template_headless),
            "sequential_rescan_progress": _copy.deepcopy(template_rescan),
            "analyzer_workspaces": {},
            "active_project_background_tasks": {},
        }

    _sm.register_default_session(default_containers, _fresh_session_containers)

    # Swap internal module globals to session proxies so functions defined inside `state.py`
    # transparently read/write the active session's containers!
    for name in _dict_container_names:
        g[name] = _SessionDictProxy(name)
    for name in _list_container_names:
        g[name] = _SessionListProxy(name)

    orig_mod = sys.modules.get(__name__)
    if orig_mod is None or getattr(orig_mod, "_is_session_aware_state_module", False):
        return

    class _SessionAwareStateModule(_types.ModuleType):
        _is_session_aware_state_module = True

        def __getattribute__(self, item: str) -> Any:
            if item in _all_container_names:
                return getattr(_sm.get_current_session(), item)
            if item in _scalar_names:
                return getattr(_sm.get_current_session(), item)
            return super().__getattribute__(item)

        def __setattr__(self, item: str, value: Any) -> None:
            if item in _scalar_names:
                setattr(_sm.get_current_session(), item, value)
                return
            if item in _all_container_names and not isinstance(value, _SessionProxyMixin):
                setattr(_sm.get_current_session(), item, value)
                return
            super().__setattr__(item, value)

    orig_mod.__class__ = _SessionAwareStateModule
    for alias in ("services.state", "server.services.state"):
        if alias in sys.modules and sys.modules[alias] is orig_mod:
            sys.modules[alias] = orig_mod


_install_session_aware_state_proxies()
