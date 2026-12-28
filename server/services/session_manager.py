"""
Multi-session concurrency manager for Rehydrate.

Provides isolated per-session runtime state (active project, captured frames,
document lines, DAG state, telemetry, multipart bundle state, running group
tasks, cooperative cancellation events, and WebSocket connections) routed via
Python `contextvars.ContextVar` so concurrent browser windows operate
independently without clobbering each other's state, while single-session
clients and legacy tests seamlessly share the `"default"` session.
"""

from __future__ import annotations

import asyncio
import contextvars
import copy
import re
import threading
import time
import uuid
from collections.abc import MutableMapping, MutableSequence
from datetime import datetime
from typing import Any, Callable, Dict, Iterator, List, Optional, Tuple

DEFAULT_SESSION_ID = "default"

CURRENT_SESSION_ID: contextvars.ContextVar[str] = contextvars.ContextVar(
    "rehydrate_session_id",
    default=DEFAULT_SESSION_ID,
)

CANONICAL_GROUP_IDS: Tuple[str, ...] = (
    "bundle_map_acquisition",
    "part_initialization",
    "part_capture_alignment",
    "part_ocr_reproduction",
    "troubleshooting",
    "post_capture_analyzer",
)

GROUP_ID_TO_CODE: Dict[str, str] = {
    "bundle_map_acquisition": "G1",
    "part_initialization": "G2",
    "part_capture_alignment": "G3",
    "part_ocr_reproduction": "G4",
    "troubleshooting": "R",
    "post_capture_analyzer": "G5",
}

CODE_TO_GROUP_ID: Dict[str, str] = {v: k for k, v in GROUP_ID_TO_CODE.items()}

GROUP_ALIAS_TO_CANONICAL: Dict[str, str] = {
    # G1
    "bundle_map_acquisition": "bundle_map_acquisition",
    "g1": "bundle_map_acquisition",
    "markdown_file_change": "bundle_map_acquisition",
    "bundle_detect": "bundle_map_acquisition",
    "file_change": "bundle_map_acquisition",
    "scan_folder": "bundle_map_acquisition",
    "dag_0": "bundle_map_acquisition",
    "group_0": "bundle_map_acquisition",
    "p0": "bundle_map_acquisition",
    # G2
    "part_initialization": "part_initialization",
    "g2": "part_initialization",
    "initialize": "part_initialization",
    "init": "part_initialization",
    "dag_1": "part_initialization",
    "group_1": "part_initialization",
    "p1": "part_initialization",
    # G3
    "part_capture_alignment": "part_capture_alignment",
    "g3": "part_capture_alignment",
    "capture_entire_markdown": "part_capture_alignment",
    "capture": "part_capture_alignment",
    "dag_2": "part_capture_alignment",
    "group_2": "part_capture_alignment",
    "p2": "part_capture_alignment",
    "position_navigation": "part_capture_alignment",
    "positioning": "part_capture_alignment",
    "dag_3": "part_capture_alignment",
    "group_3": "part_capture_alignment",
    # G4
    "part_ocr_reproduction": "part_ocr_reproduction",
    "g4": "part_ocr_reproduction",
    "ocr_reproduce": "part_ocr_reproduction",
    "batch_ocr": "part_ocr_reproduction",
    "verify_assemble": "part_ocr_reproduction",
    "verify": "part_ocr_reproduction",
    "assemble": "part_ocr_reproduction",
    "dag_4": "part_ocr_reproduction",
    "group_4": "part_ocr_reproduction",
    # R
    "troubleshooting": "troubleshooting",
    "r": "troubleshooting",
    "troubleshoot": "troubleshooting",
    "troubleshoot_recovery": "troubleshooting",
    "recovery": "troubleshooting",
    "dag_t": "troubleshooting",
    "group_t": "troubleshooting",
    # G5
    "post_capture_analyzer": "post_capture_analyzer",
    "g5": "post_capture_analyzer",
    "analyzer": "post_capture_analyzer",
    "post_capture": "post_capture_analyzer",
    "dag_5": "post_capture_analyzer",
    "group_5": "post_capture_analyzer",
    "p3": "post_capture_analyzer",
}

# Maps each canonical group to its keys inside `dag_state["groups"]`
GROUP_TO_STATE_KEYS: Dict[str, Tuple[str, ...]] = {
    "bundle_map_acquisition": ("bundle_map_acquisition", "markdown_file_change"),
    "part_initialization": ("part_initialization", "initialize"),
    "part_capture_alignment": ("part_capture_alignment", "capture_entire_markdown", "position_navigation"),
    "part_ocr_reproduction": ("part_ocr_reproduction", "verify_assemble"),
    "troubleshooting": ("troubleshooting",),
    "post_capture_analyzer": ("post_capture_analyzer",),
}

# Maps each canonical group to the DAG node IDs that belong to it
GROUP_TO_NODE_IDS: Dict[str, Tuple[str, ...]] = {
    "bundle_map_acquisition": (
        "markdown_file_change",
        "part_metadata_scan",
        "map_position_verify",
        "part_directory_structure",
        "part_codescan_index",
    ),
    "part_initialization": ("init_end", "reset_home"),
    "part_capture_alignment": (
        "frame_acquire",
        "part_gutter_align",
        "part_wrap_align",
        "arrow_down",
        "verification_trigger",
    ),
    "part_ocr_reproduction": (
        "frame_ocr",
        "ai_ocr_fallback",
        "line_position_verify",
        "file_marker_detect",
        "document_assemble",
    ),
    "troubleshooting": ("troubleshoot_recovery",),
    "post_capture_analyzer": (
        "markdown_tag_parser",
        "ast_compiler_validator",
        "sandbox_ide",
    ),
}

NODE_ID_TO_CANONICAL_GROUP: Dict[str, str] = {
    nid: gid for gid, nids in GROUP_TO_NODE_IDS.items() for nid in nids
}


def resolve_canonical_group(group_id: Optional[str]) -> Optional[str]:
    if not group_id:
        return None
    return GROUP_ALIAS_TO_CANONICAL.get(str(group_id).strip().lower())


def sanitize_session_id(raw: Optional[str]) -> str:
    if not raw:
        return DEFAULT_SESSION_ID
    cleaned = re.sub(r"[^a-zA-Z0-9_.\-]+", "_", str(raw).strip())[:64]
    return cleaned or DEFAULT_SESSION_ID


def get_current_session_id() -> str:
    return CURRENT_SESSION_ID.get() or DEFAULT_SESSION_ID


def set_current_session_id(session_id: Optional[str]) -> contextvars.Token:
    return CURRENT_SESSION_ID.set(sanitize_session_id(session_id))


def reset_current_session_id(token: contextvars.Token) -> None:
    try:
        CURRENT_SESSION_ID.reset(token)
    except Exception:
        pass


async def run_in_session_thread(func: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
    """Runs `func` in a worker thread while preserving the caller's ContextVar session."""
    ctx = contextvars.copy_context()
    return await asyncio.to_thread(ctx.run, func, *args, **kwargs)


class _SessionProxyMixin:
    """Marker base class so JSON encoders & sanitizers can unwrap session proxies cleanly."""

    _attr_name: str = ""

    def _unwrap(self) -> Any:
        sess = session_manager.get_current_session()
        return getattr(sess, self._attr_name)


class _SessionDictProxy(_SessionProxyMixin, MutableMapping):
    """Transparent MutableMapping proxy that delegates every read/write to the active session."""

    def __init__(self, attr_name: str):
        object.__setattr__(self, "_attr_name", attr_name)

    def __getitem__(self, key: Any) -> Any:
        return self._unwrap()[key]

    def __setitem__(self, key: Any, value: Any) -> None:
        self._unwrap()[key] = value

    def __delitem__(self, key: Any) -> None:
        del self._unwrap()[key]

    def __iter__(self) -> Iterator[Any]:
        return iter(self._unwrap())

    def __len__(self) -> int:
        return len(self._unwrap())

    def __contains__(self, key: object) -> bool:
        return key in self._unwrap()

    def __bool__(self) -> bool:
        return bool(self._unwrap())

    def __repr__(self) -> str:
        return repr(self._unwrap())

    def __eq__(self, other: object) -> bool:
        if isinstance(other, _SessionProxyMixin):
            return self._unwrap() == other._unwrap()
        return self._unwrap() == other

    def copy(self) -> Dict[Any, Any]:
        return self._unwrap().copy()

    def clear(self) -> None:
        self._unwrap().clear()

    def update(self, *args: Any, **kwargs: Any) -> None:
        self._unwrap().update(*args, **kwargs)

    def pop(self, *args: Any, **kwargs: Any) -> Any:
        return self._unwrap().pop(*args, **kwargs)

    def setdefault(self, key: Any, default: Any = None) -> Any:
        return self._unwrap().setdefault(key, default)

    def get(self, key: Any, default: Any = None) -> Any:
        return self._unwrap().get(key, default)

    def __deepcopy__(self, memo: Dict[int, Any]) -> Any:
        return copy.deepcopy(self._unwrap(), memo)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._unwrap(), name)

    def __setattr__(self, name: str, value: Any) -> None:
        if name == "_attr_name":
            object.__setattr__(self, name, value)
        else:
            setattr(self._unwrap(), name, value)


class _SessionListProxy(_SessionProxyMixin, MutableSequence):
    """Transparent MutableSequence proxy that delegates every read/write to the active session."""

    def __init__(self, attr_name: str):
        object.__setattr__(self, "_attr_name", attr_name)

    def __getitem__(self, index: Any) -> Any:
        return self._unwrap()[index]

    def __setitem__(self, index: Any, value: Any) -> None:
        self._unwrap()[index] = value

    def __delitem__(self, index: Any) -> None:
        del self._unwrap()[index]

    def __len__(self) -> int:
        return len(self._unwrap())

    def insert(self, index: int, value: Any) -> None:
        self._unwrap().insert(index, value)

    def __iter__(self) -> Iterator[Any]:
        return iter(self._unwrap())

    def __bool__(self) -> bool:
        return bool(self._unwrap())

    def __repr__(self) -> str:
        return repr(self._unwrap())

    def __eq__(self, other: object) -> bool:
        if isinstance(other, _SessionProxyMixin):
            return self._unwrap() == other._unwrap()
        return self._unwrap() == other

    def copy(self) -> List[Any]:
        return self._unwrap().copy()

    def clear(self) -> None:
        self._unwrap().clear()

    def __deepcopy__(self, memo: Dict[int, Any]) -> Any:
        return copy.deepcopy(self._unwrap(), memo)


class SessionContext:
    """Encapsulates all mutable runtime state for a single Rehydrate browser session."""

    def __init__(
        self,
        session_id: str,
        name: str,
        containers: Dict[str, Any],
        *,
        active_project_id: Optional[str] = None,
        device_model: str = "pixel_8",
        device_serial: str = "",
        created_at: Optional[str] = None,
    ):
        now_iso = created_at or datetime.now().isoformat()
        self.session_id: str = session_id
        self.name: str = name
        self.created_at: str = now_iso
        self.last_active_at: str = now_iso
        self.active_project_id: Optional[str] = active_project_id
        self.device_model: str = device_model or "pixel_8"
        self.device_serial: str = device_serial or ""
        self.detached: bool = False
        self.terminated: bool = False
        self.hydrated: bool = (session_id == DEFAULT_SESSION_ID)

        # Runtime state containers bound to `services.state`
        self.document_lines: Any = containers["document_lines"]
        self.captured_frames: Any = containers["captured_frames"]
        self.recapture_queue: List[Dict[str, Any]] = containers["recapture_queue"]
        self.token_stats: Dict[str, Any] = containers["token_stats"]
        self.latest_telemetry: Dict[str, Any] = containers["latest_telemetry"]
        self.latest_alignment_status: Dict[str, Any] = containers["latest_alignment_status"]
        self.orchestration_state: Dict[str, Any] = containers["orchestration_state"]
        self.project_diagnostics_trace: Dict[str, Any] = containers["project_diagnostics_trace"]
        self.dag_state: Dict[str, Any] = containers["dag_state"]
        self.multipart_bundle_state: Dict[str, Any] = containers["multipart_bundle_state"]
        self.headless_telemetry_session: Dict[str, Any] = containers["headless_telemetry_session"]
        self.sequential_rescan_progress: Dict[str, Any] = containers["sequential_rescan_progress"]
        self.analyzer_workspaces: Dict[str, Dict[str, Any]] = containers["analyzer_workspaces"]
        self.active_project_background_tasks: Dict[Any, Dict[str, Any]] = containers["active_project_background_tasks"]

        # Scalar session flags
        self.capture_loop_running: bool = False
        self.bundle_detect_running: bool = False
        self.headless_mode: bool = False
        self.is_sequential_rescan_running: bool = False
        self.cancel_sequential_rescan: bool = False
        self.serialized_lines_cache_key: Tuple[int, int] = (-1, -1)
        self.serialized_lines_cache_val: List[Dict[str, Any]] = []

        # Per-session DAG group task registry + cooperative cancellation events & monotonic generation counters
        self.running_group_tasks: Dict[str, asyncio.Task] = {}
        self.group_cancel_events: Dict[str, threading.Event] = {
            gid: threading.Event() for gid in CANONICAL_GROUP_IDS
        }
        self.global_cancel_event: threading.Event = threading.Event()
        self.group_cancel_gen: Dict[str, int] = {gid: 0 for gid in CANONICAL_GROUP_IDS}
        self.global_cancel_gen: int = 0

        # Per-session pipeline/loop task handles (mirrored with module globals for "default")
        self._p0_locks: Dict[int, asyncio.Lock] = {}
        self._fp_locks: Dict[int, asyncio.Lock] = {}
        self.p0_running_task: Optional[asyncio.Task] = None
        self.p0_active_task: Optional[asyncio.Task] = None
        self.p0_cancel_requested: bool = False
        self.full_pipeline_task: Optional[asyncio.Task] = None
        self.full_pipeline_active_task: Optional[asyncio.Task] = None
        self.full_pipeline_cancel_requested: bool = False
        self.full_pipeline_context: Dict[str, Any] = {}
        self.active_device_switch_task: Optional[asyncio.Task] = None
        self.inflight_p3_analyzer_tasks: Dict[str, asyncio.Task] = {}
        self.capture_loop_task: Optional[asyncio.Task] = None
        self.current_running_node_task: Optional[asyncio.Task] = None
        self.current_running_node_id: Optional[str] = None
        self.part_switch_seq: int = 0

        # Active WebSockets attached to this session
        self.ws_connections: List[Any] = []

    def touch(self) -> None:
        self.last_active_at = datetime.now().isoformat()

    def get_p0_lock(self) -> asyncio.Lock:
        try:
            loop_id = id(asyncio.get_running_loop())
        except RuntimeError:
            loop_id = 0
        lock = self._p0_locks.get(loop_id)
        if lock is None:
            lock = asyncio.Lock()
            self._p0_locks[loop_id] = lock
        return lock

    def get_full_pipeline_lock(self) -> asyncio.Lock:
        try:
            loop_id = id(asyncio.get_running_loop())
        except RuntimeError:
            loop_id = 0
        lock = self._fp_locks.get(loop_id)
        if lock is None:
            lock = asyncio.Lock()
            self._fp_locks[loop_id] = lock
        return lock

    def get_group_cancel_event(self, group_id: str) -> threading.Event:
        cid = resolve_canonical_group(group_id) or str(group_id).strip().lower()
        ev = self.group_cancel_events.get(cid)
        if ev is None:
            ev = threading.Event()
            self.group_cancel_events[cid] = ev
        return ev

    def get_cancel_generation(self, group_id: Optional[str] = None) -> Tuple[int, int]:
        """Snapshots (global_gen, group_gen) at task start so subsequent stop/delete signals cancel only in-flight work."""
        cid = resolve_canonical_group(group_id) if group_id else None
        g_gen = self.group_cancel_gen.get(cid, 0) if cid else 0
        return (self.global_cancel_gen, g_gen)

    def was_cancelled_since(self, start_gen: Tuple[int, int], group_id: Optional[str] = None) -> bool:
        if self.terminated:
            return True
        if self.global_cancel_gen > start_gen[0]:
            return True
        if group_id:
            cid = resolve_canonical_group(group_id) or str(group_id).strip().lower()
            if self.group_cancel_gen.get(cid, 0) > start_gen[1]:
                return True
        return False

    def clear_group_cancel(self, group_id: str) -> None:
        cid = resolve_canonical_group(group_id) or str(group_id).strip().lower()
        self.global_cancel_event.clear()
        self.get_group_cancel_event(cid).clear()
        if cid == "bundle_map_acquisition":
            self.p0_cancel_requested = False

    def signal_group_cancel(self, group_id: str) -> None:
        cid = resolve_canonical_group(group_id) or str(group_id).strip().lower()
        self.group_cancel_gen[cid] = self.group_cancel_gen.get(cid, 0) + 1
        self.get_group_cancel_event(cid).set()
        if cid == "bundle_map_acquisition":
            self.p0_cancel_requested = True
            self.bundle_detect_running = False
        elif cid == "part_capture_alignment":
            self.capture_loop_running = False
        elif cid == "part_ocr_reproduction":
            self.cancel_sequential_rescan = True

    def signal_all_cancel(self) -> None:
        self.global_cancel_gen += 1
        self.global_cancel_event.set()
        for cid, ev in self.group_cancel_events.items():
            self.group_cancel_gen[cid] = self.group_cancel_gen.get(cid, 0) + 1
            ev.set()
        self.p0_cancel_requested = True
        self.full_pipeline_cancel_requested = True
        self.capture_loop_running = False
        self.bundle_detect_running = False
        self.cancel_sequential_rescan = True

    def clear_all_cancel(self) -> None:
        self.global_cancel_event.clear()
        for ev in self.group_cancel_events.values():
            ev.clear()
        self.p0_cancel_requested = False
        self.full_pipeline_cancel_requested = False

    def is_cancelled(self, group_id: Optional[str] = None) -> bool:
        if self.terminated or self.global_cancel_event.is_set():
            return True
        if group_id:
            cid = resolve_canonical_group(group_id) or str(group_id).strip().lower()
            if self.get_group_cancel_event(cid).is_set():
                return True
            if cid == "bundle_map_acquisition" and self.p0_cancel_requested:
                return True
        return False

    def register_group_task(self, group_id: str, task: Optional[asyncio.Task] = None) -> Optional[asyncio.Task]:
        cid = resolve_canonical_group(group_id) or str(group_id).strip().lower()
        if task is None:
            try:
                task = asyncio.current_task()
            except RuntimeError:
                return None
        if task is None or task.done():
            return task
        self.running_group_tasks[cid] = task

        def _cleanup(done_t: asyncio.Task) -> None:
            if self.running_group_tasks.get(cid) is done_t:
                self.running_group_tasks.pop(cid, None)

        try:
            task.add_done_callback(_cleanup)
        except Exception:
            pass
        return task

    def get_running_groups(self) -> List[str]:
        """Returns sorted canonical IDs of all DAG groups currently running in this session."""
        active: List[str] = []

        def _add(cid: str) -> None:
            if cid in CANONICAL_GROUP_IDS and cid not in active:
                active.append(cid)

        # 1. Explicit live asyncio Tasks registered per group
        for gid, task in list(self.running_group_tasks.items()):
            if task is not None and not task.done():
                cid = resolve_canonical_group(gid)
                if cid:
                    _add(cid)
            else:
                self.running_group_tasks.pop(gid, None)

        # 2. Explicit pipeline task handles
        if (
            self.bundle_detect_running
            or (self.p0_running_task is not None and not self.p0_running_task.done())
            or (self.p0_active_task is not None and not self.p0_active_task.done())
            or any(lk.locked() for lk in self._p0_locks.values())
        ):
            _add("bundle_map_acquisition")

        if self.capture_loop_running or (self.capture_loop_task is not None and not self.capture_loop_task.done()):
            _add("part_capture_alignment")

        if self.is_sequential_rescan_running:
            _add("part_ocr_reproduction")

        if any(t is not None and not t.done() for t in self.inflight_p3_analyzer_tasks.values()):
            _add("post_capture_analyzer")

        # 3. Active DAG group/node state flags
        groups_map = self.dag_state.get("groups") if isinstance(self.dag_state, dict) else {}
        if isinstance(groups_map, dict):
            for cid, keys in GROUP_TO_STATE_KEYS.items():
                for gk in keys:
                    gobj = groups_map.get(gk)
                    if isinstance(gobj, dict) and str(gobj.get("status") or "").lower() in ("active", "running"):
                        _add(cid)

        nodes_map = self.dag_state.get("nodes") if isinstance(self.dag_state, dict) else {}
        if isinstance(nodes_map, dict):
            for nid, nobj in nodes_map.items():
                if isinstance(nobj, dict) and (
                    nobj.get("is_active") or str(nobj.get("status") or "").lower() in ("active", "running")
                ):
                    cid = NODE_ID_TO_CANONICAL_GROUP.get(nid)
                    if cid:
                        _add(cid)

        cur_active_node = self.dag_state.get("current_active_node") if isinstance(self.dag_state, dict) else None
        if cur_active_node:
            cid = NODE_ID_TO_CANONICAL_GROUP.get(str(cur_active_node))
            if cid:
                _add(cid)

        # 4. Also check `active_project_background_tasks` labels
        for t_bg, meta in list(self.active_project_background_tasks.items()):
            if t_bg is None or t_bg.done():
                continue
            lbl = str((meta or {}).get("label") or "").lower()
            if "dag0" in lbl or "markdown_file_change" in lbl or "bundle_map" in lbl:
                _add("bundle_map_acquisition")
            elif "initialize" in lbl or "calibration" in lbl:
                _add("part_initialization")
            elif "capture_loop" in lbl or "capture_alignment" in lbl or "decoupled" in lbl:
                _add("part_capture_alignment")
            elif "ocr" in lbl or "rescan" in lbl:
                _add("part_ocr_reproduction")
            elif "troubleshoot" in lbl or "recovery" in lbl:
                _add("troubleshooting")
            elif "analyzer" in lbl:
                _add("post_capture_analyzer")
            elif lbl.startswith("dag_node:"):
                nid = lbl.split(":", 1)[1]
                cid = NODE_ID_TO_CANONICAL_GROUP.get(nid)
                if cid:
                    _add(cid)

        return [cid for cid in CANONICAL_GROUP_IDS if cid in active]

    def is_full_pipeline_active(self) -> bool:
        return bool(
            (self.full_pipeline_task is not None and not self.full_pipeline_task.done())
            or (self.full_pipeline_active_task is not None and not self.full_pipeline_active_task.done())
            or any(lk.locked() for lk in self._fp_locks.values())
        )

    def is_any_dag_running(self) -> bool:
        return bool(self.get_running_groups() or self.is_full_pipeline_active())

    def to_summary_dict(self, current_session_id: Optional[str] = None) -> Dict[str, Any]:
        import db as _db

        running = self.get_running_groups()
        running_codes = [GROUP_ID_TO_CODE[g] for g in running if g in GROUP_ID_TO_CODE]
        proj_name = ""
        proj_id = self.active_project_id
        try:
            proj = None if self.detached else (_db.get_project(proj_id) if proj_id else None)
            if not proj and not self.detached and self.session_id == DEFAULT_SESSION_ID:
                proj = _db.get_active_project_raw_sqlite()
            if proj:
                proj_id = proj.get("id")
                proj_name = str(proj.get("name") or "")
            elif self.detached:
                proj_id = None
                proj_name = ""
        except Exception:
            pass

        cur_node = self.dag_state.get("current_active_node") if isinstance(self.dag_state, dict) else None
        phase = self.latest_telemetry.get("phase") if isinstance(self.latest_telemetry, dict) else "IDLE"
        status_msg = self.latest_telemetry.get("status_message") if isinstance(self.latest_telemetry, dict) else ""
        db_backend = "sqlite"
        db_name = ""
        try:
            from services.session_db_manager import make_session_db_name, session_db_manager
            db_backend = session_db_manager.resolve_backend()
            db_name = make_session_db_name(self.session_id)
        except Exception:
            pass
        projects_summary: List[Dict[str, Any]] = []
        unique_bundles: List[Dict[str, Any]] = []
        projects_count = 0
        bundles_count = 0
        total_parts = 0
        total_files = 0
        overall_completion_pct = 0.0
        capture_pct = 0.0
        ocr_pct = 0.0
        sandbox_pct = 0.0
        session_description = "Standby · No projects in stage yet — ready for capture"
        session_short_description = "Standby · 0 projects"
        is_any_running = bool(running or self.is_full_pipeline_active())
        try:
            from services.progress_hierarchy_service import compute_session_projects_summary
            ps_info = compute_session_projects_summary(
                self.session_id,
                active_project_id=proj_id,
                running_group_codes=running_codes,
                is_running=is_any_running,
            )
            projects_summary = ps_info.get("projects") or []
            unique_bundles = ps_info.get("unique_bundles") or []
            projects_count = int(ps_info.get("projects_count") or len(projects_summary))
            bundles_count = int(ps_info.get("bundles_count") or len(unique_bundles))
            total_parts = int(ps_info.get("total_parts") or projects_count)
            total_files = int(ps_info.get("total_files") or 0)
            overall_completion_pct = float(ps_info.get("overall_completion_pct") or 0.0)
            capture_pct = float(ps_info.get("capture_pct") or 0.0)
            ocr_pct = float(ps_info.get("ocr_pct") or 0.0)
            sandbox_pct = float(ps_info.get("sandbox_pct") or 0.0)
            session_description = str(ps_info.get("description") or session_description)
            session_short_description = str(ps_info.get("short_description") or session_short_description)
        except Exception:
            pass
        return {
            "session_id": self.session_id,
            "name": self.name,
            "description": session_description,
            "short_description": session_short_description,
            "is_default": self.session_id == DEFAULT_SESSION_ID,
            "is_current": (self.session_id == current_session_id) if current_session_id else False,
            "db_backend": db_backend,
            "db_name": db_name,
            "created_at": self.created_at,
            "last_active_at": self.last_active_at,
            "active_project_id": proj_id,
            "active_project_name": proj_name,
            "projects_count": projects_count,
            "bundles_count": bundles_count,
            "total_parts": total_parts,
            "total_files": total_files,
            "overall_completion_pct": overall_completion_pct,
            "capture_pct": capture_pct,
            "ocr_pct": ocr_pct,
            "sandbox_pct": sandbox_pct,
            "unique_bundles": unique_bundles,
            "projects_summary": projects_summary,
            "device_model": self.device_model,
            "device_serial": self.device_serial,
            "ws_connections": len(self.ws_connections),
            "running_groups": running,
            "running_group_codes": running_codes,
            "is_any_dag_running": is_any_running,
            "capture_loop_running": bool(self.capture_loop_running),
            "p0_running": "bundle_map_acquisition" in running,
            "auto_pipeline_running": self.is_full_pipeline_active(),
            "active_node": cur_node,
            "phase": phase,
            "status_message": status_msg,
            "frame_count": len(self.captured_frames) if self.captured_frames is not None else 0,
            "line_count": len(self.document_lines) if self.document_lines is not None else 0,
        }


class SessionManager:
    """Thread-safe manager of all active Rehydrate SessionContext instances."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._sessions: Dict[str, SessionContext] = {}
        self._container_factory: Optional[Callable[[], Dict[str, Any]]] = None
        self._device_locks: Dict[Tuple[int, str], asyncio.Lock] = {}
        self._session_counter: int = 1
        # Short-TTL fingerprint-validated single-flight cache for list_sessions() so concurrent pollers
        # never stampede SQLite or hold self._lock while summarizing sessions.
        self._list_cache_lock = threading.Lock()
        self._list_compute_lock = threading.Lock()
        self._list_cache_ts: float = 0.0
        self._list_cache_fp: Any = None
        self._list_cache_items: Optional[List[Dict[str, Any]]] = None
        self._list_cache_version: int = 0

    def _invalidate_list_cache(self) -> None:
        with self._list_cache_lock:
            self._list_cache_version += 1
            self._list_cache_ts = 0.0
            self._list_cache_fp = None
            self._list_cache_items = None

    def register_default_session(
        self,
        default_containers: Dict[str, Any],
        container_factory: Callable[[], Dict[str, Any]],
    ) -> SessionContext:
        with self._lock:
            self._container_factory = container_factory
            if DEFAULT_SESSION_ID not in self._sessions:
                ctx = SessionContext(
                    session_id=DEFAULT_SESSION_ID,
                    name="Capture",
                    containers=default_containers,
                )
                self._sessions[DEFAULT_SESSION_ID] = ctx
            return self._sessions[DEFAULT_SESSION_ID]

    def _make_fresh_containers(self) -> Dict[str, Any]:
        if self._container_factory is not None:
            return self._container_factory()
        return {
            "document_lines": {},
            "captured_frames": {},
            "recapture_queue": [],
            "token_stats": {
                "total_prompt_tokens": 0,
                "total_candidates_tokens": 0,
                "total_tokens": 0,
                "total_api_calls": 0,
                "estimated_cost_usd": 0.0,
                "mobile_tokens": {"prompt_tokens": 0, "candidates_tokens": 0, "total_tokens": 0},
            },
            "latest_telemetry": {},
            "latest_alignment_status": {},
            "orchestration_state": {"status": "IDLE", "active_step": "START_READY"},
            "project_diagnostics_trace": {},
            "dag_state": {"nodes": {}, "groups": {}, "edges": [], "current_active_node": None},
            "multipart_bundle_state": {"auto_chain_enabled": True},
            "headless_telemetry_session": {"is_active": False, "status": "IDLE"},
            "sequential_rescan_progress": {"is_running": False},
            "analyzer_workspaces": {},
            "active_project_background_tasks": {},
        }

    def get_session(self, session_id: Optional[str] = None) -> Optional[SessionContext]:
        # Lock-free O(1) dict lookup so FastAPI middleware / event loop NEVER stalls on worker threads.
        sid = sanitize_session_id(session_id or get_current_session_id())
        return self._sessions.get(sid)

    def get_or_create_session(
        self,
        session_id: Optional[str] = None,
        *,
        name: Optional[str] = None,
        active_project_id: Optional[str] = None,
        device_model: Optional[str] = None,
        device_serial: Optional[str] = None,
        touch: bool = True,
    ) -> SessionContext:
        sid = sanitize_session_id(session_id or get_current_session_id())
        created = False
        with self._lock:
            ctx = self._sessions.get(sid)
            if ctx is None or ctx.terminated:
                if sid == DEFAULT_SESSION_ID:
                    label = name or "Capture"
                else:
                    self._session_counter += 1
                    label = (name or "").strip() or f"Stage {self._session_counter}"
                containers = self._make_fresh_containers()
                eff_pid = active_project_id
                if eff_pid is None and sid != DEFAULT_SESSION_ID:
                    try:
                        import db as _db
                        raw_p = _db.get_active_project_raw_sqlite()
                        if raw_p:
                            eff_pid = raw_p.get("id")
                    except Exception:
                        pass
                ctx = SessionContext(
                    session_id=sid,
                    name=label,
                    containers=containers,
                    active_project_id=eff_pid,
                    device_model=device_model or "pixel_8",
                    device_serial=device_serial or "",
                )
                self._sessions[sid] = ctx
                created = True
            elif touch:
                ctx.touch()

        if created:
            self._invalidate_list_cache()
            self._persist_session_metadata(ctx)
            if sid != DEFAULT_SESSION_ID and not ctx.hydrated:
                self._hydrate_session_from_db(ctx)
        return ctx

    def _hydrate_session_from_db(self, ctx: SessionContext) -> None:
        """Loads persisted frames/lines for a newly spawned session's active project without touching other sessions."""
        ctx.hydrated = True
        tok = set_current_session_id(ctx.session_id)
        try:
            from services import state as _state
            _state.load_persisted_state()
        except Exception:
            pass
        finally:
            reset_current_session_id(tok)

    def _persist_session_metadata(self, ctx: SessionContext) -> None:
        try:
            import db as _db
            _db.upsert_session_row(
                session_id=ctx.session_id,
                name=ctx.name,
                active_project_id=ctx.active_project_id or "",
                device_model=ctx.device_model,
                device_serial=ctx.device_serial,
                created_at=ctx.created_at,
                last_active_at=ctx.last_active_at,
            )
        except Exception:
            pass
        try:
            from services.session_db_manager import session_db_manager
            session_db_manager.persist_session_state(
                ctx.session_id,
                name=ctx.name,
                active_project_id=ctx.active_project_id or "",
                device_model=ctx.device_model,
                device_serial=ctx.device_serial,
                dag_state={
                    "current_active_node": (ctx.dag_state or {}).get("current_active_node"),
                    "current_active_group": (ctx.dag_state or {}).get("current_active_group"),
                },
                telemetry={
                    "phase": (ctx.latest_telemetry or {}).get("phase"),
                    "status_message": (ctx.latest_telemetry or {}).get("status_message"),
                    "current_page": (ctx.latest_telemetry or {}).get("current_page"),
                    "current_top_line": (ctx.latest_telemetry or {}).get("current_top_line"),
                    "current_bottom_line": (ctx.latest_telemetry or {}).get("current_bottom_line"),
                },
                multipart_state={
                    "bundle_id": (ctx.multipart_bundle_state or {}).get("bundle_id"),
                    "bundle_name": (ctx.multipart_bundle_state or {}).get("bundle_name") or (ctx.multipart_bundle_state or {}).get("base_prefix"),
                    "map_file_name": (ctx.multipart_bundle_state or {}).get("map_file_name"),
                    "current_part": (ctx.multipart_bundle_state or {}).get("current_part"),
                    "total_parts": (ctx.multipart_bundle_state or {}).get("total_parts"),
                },
            )
        except Exception:
            pass

    def get_current_session(self) -> SessionContext:
        # Lock-free fast path prevents state.__getattribute__ on the event loop from blocking on self._lock.
        sid = get_current_session_id()
        ctx = self._sessions.get(sid)
        if ctx is not None and not ctx.terminated:
            return ctx
        return self.get_or_create_session(sid, touch=False)

    def create_new_session(
        self,
        *,
        name: Optional[str] = None,
        active_project_id: Optional[str] = None,
        device_model: Optional[str] = None,
        device_serial: Optional[str] = None,
    ) -> SessionContext:
        sid = f"sess_{uuid.uuid4().hex[:10]}"
        return self.get_or_create_session(
            sid,
            name=name,
            active_project_id=active_project_id,
            device_model=device_model,
            device_serial=device_serial,
            touch=True,
        )

    def update_session(
        self,
        session_id: str,
        *,
        name: Optional[str] = None,
        active_project_id: Optional[str] = None,
        device_model: Optional[str] = None,
        device_serial: Optional[str] = None,
    ) -> Optional[SessionContext]:
        sid = sanitize_session_id(session_id)
        with self._lock:
            ctx = self._sessions.get(sid)
            if ctx is None or ctx.terminated:
                return None
            if name is not None and name.strip():
                ctx.name = name.strip()[:80]
            if active_project_id is not None:
                ctx.active_project_id = active_project_id.strip() or None
            if device_model is not None and device_model.strip():
                ctx.device_model = device_model.strip().lower()
            if device_serial is not None:
                ctx.device_serial = device_serial.strip()
            ctx.touch()
        self._invalidate_list_cache()
        self._persist_session_metadata(ctx)
        if active_project_id is not None:
            self._hydrate_session_from_db(ctx)
        return ctx

    def _reset_session_runtime_containers(self, ctx: SessionContext) -> None:
        """Resets all mutable workflow, DAG, telemetry, multipart, frame & line containers on a session."""
        ctx.active_project_id = None
        ctx.detached = True
        ctx.capture_loop_running = False
        ctx.bundle_detect_running = False
        ctx.is_sequential_rescan_running = False
        if hasattr(ctx.captured_frames, "clear"):
            ctx.captured_frames.clear()
        if hasattr(ctx.document_lines, "clear"):
            ctx.document_lines.clear()
        if isinstance(ctx.recapture_queue, list):
            ctx.recapture_queue.clear()
        if isinstance(ctx.analyzer_workspaces, dict):
            ctx.analyzer_workspaces.clear()
        if isinstance(ctx.token_stats, dict):
            ctx.token_stats.update({
                "total_prompt_tokens": 0,
                "total_candidates_tokens": 0,
                "total_tokens": 0,
                "total_api_calls": 0,
                "estimated_cost_usd": 0.0,
            })
        if isinstance(ctx.latest_telemetry, dict):
            ctx.latest_telemetry.update({
                "target_total_lines": 0,
                "current_top_line": 0,
                "current_bottom_line": 0,
                "current_page": 0,
                "is_pacing": False,
                "phase": "IDLE",
                "status_message": "Rehydrate Studio ready",
                "codescan_index": [],
                "codescan_index_summary": None,
                "active_codescan_file": None,
            })
        if isinstance(ctx.orchestration_state, dict):
            ctx.orchestration_state.update({
                "eof_reached": False,
                "manual_attention_required": False,
                "halt_reason": None,
                "status": "IDLE",
                "active_step": "START_READY",
            })
        if isinstance(ctx.headless_telemetry_session, dict):
            ctx.headless_telemetry_session.update({
                "is_active": False,
                "status": "IDLE",
            })
        if isinstance(ctx.dag_state, dict):
            for node_data in (ctx.dag_state.get("nodes") or {}).values():
                if isinstance(node_data, dict):
                    node_data.update({
                        "status": "idle",
                        "is_active": False,
                        "error": None,
                        "telemetry_insight": None,
                        "total_lines": 0,
                    })
            for grp_data in (ctx.dag_state.get("groups") or {}).values():
                if isinstance(grp_data, dict):
                    grp_data.update({
                        "status": "idle",
                        "progress": None,
                    })
            ctx.dag_state["current_active_node"] = None
            ctx.dag_state["current_active_group"] = None
        if isinstance(ctx.multipart_bundle_state, dict):
            ctx.multipart_bundle_state.update({
                "is_multipart": False,
                "bundle_id": None,
                "folder_name": "",
                "base_folder_name": "",
                "category_folder": "",
                "base_prefix": "",
                "map_file_name": "",
                "map_file": None,
                "map_files": [],
                "bundle_map_schema": None,
                "bundle_map_summary": None,
                "predetermined_parts": [],
                "available_parts": [],
                "exported_parts": [],
                "bundle_totals": {},
                "active_file_name": "",
                "last_opened_file": "",
                "transition_status": "idle",
                "bundle_completed": False,
            })
        if isinstance(ctx.project_diagnostics_trace, dict):
            ctx.project_diagnostics_trace.update({
                "project_id": None,
                "project_name": "",
                "target_total_lines": 0,
                "highest_line_acquired": 0,
                "is_completed": False,
                "current_status": "IDLE",
                "bundle_metadata_driver": {},
                "part_metadata_driver": {},
                "codescan_start_traces": [],
                "active_codescan_file": None,
                "loop_runs": [],
                "lifecycle_events": [],
            })

    def _clear_persisted_workflow_telemetry(
        self,
        *,
        project_ids: set[str],
        wipe_all: bool = False,
    ) -> Dict[str, int]:
        """Clears persisted workflow/telemetry state on disk and in SQLite."""
        import json as _json
        from pathlib import Path as _Path

        cleared = {
            "trace_files_reset": 0,
            "recapture_queue_pruned": 0,
            "project_telemetry_deleted": 0,
            "timelines_deleted": 0,
        }
        try:
            import db as _db
            with _db.get_connection() as conn:
                c = conn.cursor()
                if wipe_all:
                    cur_t = c.execute("DELETE FROM project_telemetry;")
                    cleared["project_telemetry_deleted"] += max(0, int(cur_t.rowcount or 0))
                    c.execute("DELETE FROM project_reference_lines;")
                elif project_ids:
                    ph = ",".join("?" for _ in project_ids)
                    cur_t = c.execute(f"DELETE FROM project_telemetry WHERE project_id IN ({ph});", tuple(project_ids))
                    cleared["project_telemetry_deleted"] += max(0, int(cur_t.rowcount or 0))
                    c.execute(f"DELETE FROM project_reference_lines WHERE project_id IN ({ph});", tuple(project_ids))
                conn.commit()
        except Exception:
            pass

        try:
            from services import state as _state
            clean_trace = {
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
            }
            for tp in (
                getattr(_state, "DIAGNOSTICS_TRACE_FILE", None),
                getattr(_state, "_WORKSPACE_MIRROR_TRACE_FILE", None),
            ):
                if not tp or not _Path(tp).exists():
                    continue
                should_reset = wipe_all
                if not should_reset and project_ids:
                    try:
                        td = _json.loads(_Path(tp).read_text(encoding="utf-8"))
                        if isinstance(td, dict) and str(td.get("project_id") or "") in project_ids:
                            should_reset = True
                    except Exception:
                        pass
                if should_reset:
                    try:
                        _Path(tp).write_text(_json.dumps(clean_trace, indent=2), encoding="utf-8")
                        cleared["trace_files_reset"] += 1
                    except Exception:
                        pass

            rq_file = getattr(_state, "RECAPTURE_QUEUE_FILE", None)
            if rq_file and _Path(rq_file).exists():
                try:
                    if wipe_all:
                        _Path(rq_file).write_text("[]", encoding="utf-8")
                        cleared["recapture_queue_pruned"] += 1
                    elif project_ids:
                        rq_data = _json.loads(_Path(rq_file).read_text(encoding="utf-8"))
                        if isinstance(rq_data, list):
                            kept = [it for it in rq_data if not (isinstance(it, dict) and str(it.get("project_id") or "") in project_ids)]
                            if len(kept) != len(rq_data):
                                _Path(rq_file).write_text(_json.dumps(kept, indent=2), encoding="utf-8")
                                cleared["recapture_queue_pruned"] += len(rq_data) - len(kept)
                except Exception:
                    pass
        except Exception:
            pass

        if wipe_all:
            try:
                import config as _cfg
                tl_dir = _cfg.STORAGE_DIR / "bundle_scan_timelines"
                if tl_dir.exists():
                    for f in list(tl_dir.glob("*.json")):
                        try:
                            f.unlink(missing_ok=True)
                            cleared["timelines_deleted"] += 1
                        except OSError:
                            pass
            except Exception:
                pass
        return cleared

    def delete_all_projects_for_session(self, session_id: str) -> Dict[str, Any]:
        """
        Deletes ALL projects and project-related backend database content belonging to `session_id`
        while keeping the session itself alive and clean.
        """
        sid = sanitize_session_id(session_id)
        with self._lock:
            ctx = self._sessions.get(sid)
            if ctx is None:
                return {"found": False, "session_id": sid}

        swarm_cancelled = 0
        try:
            from services.file_verification_swarm import file_verification_swarm
            swarm_cancelled = file_verification_swarm.purge_session(sid)
        except Exception:
            pass

        desc: Dict[str, Any] = {
            "project_ids": [],
            "projects": [],
            "bundle_ids": [],
            "bundle_maps": [],
            "dynamic_tables": [],
            "frame_filenames": [],
        }
        try:
            from services.session_db_manager import session_db_manager
            desc = session_db_manager.collect_session_descendants(sid)
        except Exception:
            pass

        target_pids: set[str] = set(desc.get("project_ids") or [])
        target_bids: set[str] = set(desc.get("bundle_ids") or [])
        project_rows_pre: List[Dict[str, Any]] = []
        seen_pids: set[str] = set()

        try:
            import db as _db
            for p_row in _db.get_projects_by_session(sid):
                pid = str(p_row.get("id") or "")
                if pid:
                    target_pids.add(pid)
                    if pid not in seen_pids:
                        seen_pids.add(pid)
                        project_rows_pre.append(p_row)
                if p_row.get("bundle_id"):
                    target_bids.add(str(p_row["bundle_id"]))
            for pid in list(target_pids):
                if pid not in seen_pids:
                    p_row = _db.get_project(pid)
                    if p_row:
                        seen_pids.add(pid)
                        project_rows_pre.append(p_row)
                        if p_row.get("bundle_id"):
                            target_bids.add(str(p_row["bundle_id"]))
        except Exception:
            pass

        dropped_tables_set: set[str] = set(desc.get("dynamic_tables") or [])
        deleted_project_ids: List[str] = []
        deleted_bundle_ids: List[str] = []
        artifacts_cleaned_total: Dict[str, int] = {}

        try:
            import db as _db
            for pid in sorted(target_pids):
                try:
                    from services.session_db_manager import session_db_manager
                    dropped_tables_set.update(
                        session_db_manager.list_project_dynamic_tables(pid, session_id=sid)
                    )
                except Exception:
                    pass
                existed = _db.delete_project(pid)
                if existed or pid in seen_pids or pid in (desc.get("project_ids") or []):
                    deleted_project_ids.append(pid)
            frame_fns = list(desc.get("frame_filenames") or [])
            if frame_fns:
                _db._remove_frame_files(frame_fns, None)
        except Exception as exc:
            print(f"[SessionManager] delete_all_projects_for_session note ({sid}): {exc}")

        try:
            import db as _db
            from routers.projects import _cleanup_deleted_bundle_artifacts, _collect_deleted_project_refs
            from routers.frames_document import clear_ocr_inspect_cache

            clear_ocr_inspect_cache()
            bundle_map_by_id = {
                str(bm.get("bundle_id") or ""): bm
                for bm in (desc.get("bundle_maps") or [])
                if bm.get("bundle_id")
            }
            for bid in sorted(target_bids):
                if _db.get_bundle_projects(bid):
                    continue
                deleted_bundle_ids.append(bid)
                b_parts = [p for p in project_rows_pre if str(p.get("bundle_id") or "") == bid]
                b_refs, b_folders = _collect_deleted_project_refs(b_parts, bundle_id=bid)
                bm_meta = bundle_map_by_id.get(bid) or {}
                for extra_ref in (bm_meta.get("project_name"), bm_meta.get("map_file_name")):
                    if extra_ref and str(extra_ref).strip():
                        b_refs.add(str(extra_ref).strip())
                cleaned = _cleanup_deleted_bundle_artifacts(
                    project_ids={str(p.get("id")) for p in b_parts if p.get("id")} | target_pids,
                    bundle_id=bid,
                    bundle_refs=b_refs,
                    specific_folders=b_folders,
                    clean_bundle_level_files=True,
                    clean_temp_dag_pngs=False,
                )
                for k, v in cleaned.items():
                    artifacts_cleaned_total[k] = artifacts_cleaned_total.get(k, 0) + int(v or 0)
        except Exception as exc:
            print(f"[SessionManager] delete_all_projects artifact cleanup note ({sid}): {exc}")

        db_clear_res: Dict[str, Any] = {}
        try:
            from services.session_db_manager import session_db_manager
            db_clear_res = session_db_manager.clear_all_projects_in_session_database(sid)
            dropped_tables_set.update(db_clear_res.get("dropped_tables") or [])
        except Exception:
            pass

        telemetry_cleared = self._clear_persisted_workflow_telemetry(
            project_ids=target_pids,
            wipe_all=False,
        )

        with self._lock:
            self._reset_session_runtime_containers(ctx)
            ctx.touch()

        try:
            import db as _db
            _db.upsert_session_row(
                session_id=ctx.session_id,
                name=ctx.name,
                active_project_id="",
                device_model=ctx.device_model,
                device_serial=ctx.device_serial,
                created_at=ctx.created_at,
                last_active_at=ctx.last_active_at,
            )
            _db.purge_orphaned_sqlite_records()
        except Exception:
            pass
        try:
            from services.session_db_manager import session_db_manager
            session_db_manager.persist_session_state(
                ctx.session_id,
                name=ctx.name,
                active_project_id="",
                device_model=ctx.device_model,
                device_serial=ctx.device_serial,
                dag_state={},
                telemetry={},
                multipart_state={},
            )
        except Exception:
            pass

        for d_pid in deleted_project_ids:
            try:
                self.clear_deleted_project_from_sessions(d_pid)
            except Exception:
                pass

        return {
            "found": True,
            "session_id": sid,
            "deleted_project_ids": deleted_project_ids,
            "deleted_bundle_ids": deleted_bundle_ids,
            "dropped_tables": sorted(dropped_tables_set),
            "sandbox_dirs_removed": db_clear_res.get("sandbox_dirs_removed", []),
            "swarm_tasks_cancelled": swarm_cancelled,
            "telemetry_cleared": telemetry_cleared,
            "artifacts_cleaned": artifacts_cleaned_total,
        }

    def delete_all_sessions(self) -> Dict[str, Any]:
        """
        Deletes EVERY non-default session and resets the Primary (`default`) session,
        clearing ALL projects, maps, files, frames, dynamic per-project tables, dynamic
        session databases, Control DB session telemetry, and persisted workflow telemetry data.
        """
        with self._lock:
            all_sids = list(self._sessions.keys())
        # Also discover any persisted sessions from Control DB / SQLite that aren't in memory
        try:
            from services.session_db_manager import session_db_manager
            for row in session_db_manager.list_registered_sessions():
                rsid = sanitize_session_id(row.get("session_id") or "")
                if rsid and rsid not in all_sids:
                    all_sids.append(rsid)
        except Exception:
            pass
        try:
            import db as _db
            for srow in _db.list_session_rows():
                rsid = sanitize_session_id(srow.get("id") or "")
                if rsid and rsid not in all_sids:
                    all_sids.append(rsid)
        except Exception:
            pass

        non_default_sids = [s for s in all_sids if s != DEFAULT_SESSION_ID]
        deleted_session_ids: List[str] = []
        deleted_project_ids: List[str] = []
        deleted_bundle_ids: List[str] = []
        dropped_tables: set[str] = set()
        dropped_databases: List[str] = []

        for sid in non_default_sids:
            if self.get_session(sid) is not None:
                res = self.remove_session_with_cleanup(sid)
                deleted_session_ids.append(sid)
                deleted_project_ids.extend(res.get("deleted_project_ids") or [])
                deleted_bundle_ids.extend(res.get("deleted_bundle_ids") or [])
                dropped_tables.update(res.get("dropped_tables") or [])
                if res.get("dropped_database"):
                    dropped_databases.append(str(res["dropped_database"]))
            else:
                try:
                    from services.session_db_manager import session_db_manager
                    dres = session_db_manager.drop_session_database(sid)
                    deleted_session_ids.append(sid)
                    dropped_tables.update(dres.get("dropped_tables") or [])
                    if dres.get("dropped_database"):
                        dropped_databases.append(str(dres["dropped_database"]))
                except Exception:
                    pass
                try:
                    import db as _db
                    _db.delete_session_row(sid)
                except Exception:
                    pass

        # Reset default session & its descendants
        def_res = self.remove_session_with_cleanup(DEFAULT_SESSION_ID)
        deleted_project_ids.extend(def_res.get("deleted_project_ids") or [])
        deleted_bundle_ids.extend(def_res.get("deleted_bundle_ids") or [])
        dropped_tables.update(def_res.get("dropped_tables") or [])

        # Final global sweep: delete any remaining projects / frames / telemetry / maps in SQLite & disk
        try:
            import db as _db
            for leftover in list(_db.get_projects()):
                lpid = str(leftover.get("id") or "")
                if lpid:
                    if _db.delete_project(lpid) and lpid not in deleted_project_ids:
                        deleted_project_ids.append(lpid)
            with _db.get_connection() as conn:
                c = conn.cursor()
                for tbl in ("frames", "document_lines", "vfs_files", "project_telemetry", "project_reference_lines", "projects"):
                    try:
                        c.execute(f"DELETE FROM {tbl};")
                    except Exception:
                        pass
                try:
                    c.execute("DELETE FROM sessions WHERE id != ?;", (DEFAULT_SESSION_ID,))
                    c.execute("UPDATE sessions SET active_project_id = '' WHERE id = ?;", (DEFAULT_SESSION_ID,))
                except Exception:
                    pass
                conn.commit()
            _db.purge_orphaned_sqlite_records()
        except Exception as exc:
            print(f"[SessionManager] Global sweep note: {exc}")

        # Sweep all bundle_maps/*.json snapshots in isolated storage
        try:
            from services.bundle_map_parser import get_bundle_maps_dir, invalidate_bundle_map_summaries_cache
            bmaps_dir = get_bundle_maps_dir()
            if bmaps_dir.exists():
                for mf in list(bmaps_dir.glob("*_map.json")):
                    try:
                        mf.unlink(missing_ok=True)
                    except OSError:
                        pass
            invalidate_bundle_map_summaries_cache()
        except Exception:
            pass

        telemetry_cleared = self._clear_persisted_workflow_telemetry(
            project_ids=set(deleted_project_ids),
            wipe_all=True,
        )

        return {
            "deleted_session_ids": deleted_session_ids,
            "reset_default": True,
            "deleted_project_ids": sorted(set(deleted_project_ids)),
            "deleted_bundle_ids": sorted(set(deleted_bundle_ids)),
            "dropped_tables": sorted(dropped_tables),
            "dropped_databases": dropped_databases,
            "telemetry_cleared": telemetry_cleared,
        }

    def remove_session_with_cleanup(self, session_id: str) -> Dict[str, Any]:
        """
        Deletes a session and cascades cleanup across ALL descendant objects belonging to it:
          - Cancels & purges any background file-verification swarm workers for the session
          - Collects every descendant project, bundle/map, frame, and dynamic per-project table
          - Deletes every descendant project from SQLite (`projects`, `frames`, `document_lines`,
            `vfs_files`, `project_telemetry`, `project_reference_lines`), frame PNGs/thumbnails,
            and drops every dynamically generated per-project backend table (`DROP TABLE ... CASCADE`)
          - Cleans all unreferenced bundle `_map.json`, `p0_map_*_pg*.png`/`.webp`, timelines,
            exported bundles/markdowns, and recreated sandbox files (`storage/sandbox/<sid>/`)
          - Drops the session's dynamic PostgreSQL/SQLite database & Control DB registry row
            (or resets the default session DB & in-memory state if `sid == 'default'`)
        """
        sid = sanitize_session_id(session_id)
        with self._lock:
            ctx = self._sessions.get(sid)
            if ctx is None:
                return {"found": False, "session_id": sid}
            ctx.terminated = True
            ctx.signal_all_cancel()

        # 1. Cancel any background file-level verification swarm workers bound to this session
        swarm_cancelled = 0
        try:
            from services.file_verification_swarm import file_verification_swarm
            swarm_cancelled = file_verification_swarm.purge_session(sid)
        except Exception:
            pass

        # 2. Collect ALL descendant objects BEFORE dropping the session database
        desc: Dict[str, Any] = {
            "project_ids": [],
            "projects": [],
            "bundle_ids": [],
            "bundle_maps": [],
            "dynamic_tables": [],
            "frame_filenames": [],
        }
        try:
            from services.session_db_manager import session_db_manager
            desc = session_db_manager.collect_session_descendants(sid)
        except Exception:
            pass

        descendant_pids: set[str] = set(desc.get("project_ids") or [])
        descendant_bundle_ids: set[str] = set(desc.get("bundle_ids") or [])
        project_rows_pre: List[Dict[str, Any]] = []
        seen_proj_ids: set[str] = set()

        try:
            import db as _db
            for p_row in _db.get_projects_by_session(sid):
                pid = str(p_row.get("id") or "")
                if pid:
                    descendant_pids.add(pid)
                    if pid not in seen_proj_ids:
                        seen_proj_ids.add(pid)
                        project_rows_pre.append(p_row)
                if p_row.get("bundle_id"):
                    descendant_bundle_ids.add(str(p_row["bundle_id"]))
            for pid in list(descendant_pids):
                if pid not in seen_proj_ids:
                    p_row = _db.get_project(pid)
                    if p_row:
                        seen_proj_ids.add(pid)
                        project_rows_pre.append(p_row)
                        if p_row.get("bundle_id"):
                            descendant_bundle_ids.add(str(p_row["bundle_id"]))
        except Exception:
            pass

        dropped_tables_set: set[str] = set(desc.get("dynamic_tables") or [])
        deleted_project_ids: List[str] = []
        deleted_bundle_ids: List[str] = []
        artifacts_cleaned_total: Dict[str, int] = {}

        # 3. Delete every descendant project (SQLite rows, frames, vfs_files, AND dynamic backend tables)
        try:
            import db as _db
            for pid in sorted(descendant_pids):
                try:
                    from services.session_db_manager import session_db_manager
                    dropped_tables_set.update(
                        session_db_manager.list_project_dynamic_tables(pid, session_id=sid)
                    )
                except Exception:
                    pass
                existed = _db.delete_project(pid)
                if existed or pid in seen_proj_ids or pid in (desc.get("project_ids") or []):
                    deleted_project_ids.append(pid)

            # Remove any session-captured frame PNGs/thumbnails recorded in `frame_images`
            frame_fns = list(desc.get("frame_filenames") or [])
            if frame_fns:
                _db._remove_frame_files(frame_fns, None)
        except Exception as exc:
            print(f"[SessionManager] Descendant project delete note ({sid}): {exc}")

        # 4. Clean up all descendant `_map.md` files, map frames, timelines, exports & sandboxes
        try:
            import db as _db
            from routers.projects import _cleanup_deleted_bundle_artifacts, _collect_deleted_project_refs
            from routers.frames_document import clear_ocr_inspect_cache

            clear_ocr_inspect_cache()

            # Build per-bundle ref maps from pre-deletion project rows + session bundle_maps
            bundle_map_by_id = {
                str(bm.get("bundle_id") or ""): bm
                for bm in (desc.get("bundle_maps") or [])
                if bm.get("bundle_id")
            }
            for bid in sorted(descendant_bundle_ids):
                # Do NOT wipe shared bundle files if another live session still owns projects in `bid`
                if _db.get_bundle_projects(bid):
                    continue
                deleted_bundle_ids.append(bid)
                b_parts = [p for p in project_rows_pre if str(p.get("bundle_id") or "") == bid]
                b_refs, b_folders = _collect_deleted_project_refs(b_parts, bundle_id=bid)
                bm_meta = bundle_map_by_id.get(bid) or {}
                for extra_ref in (bm_meta.get("project_name"), bm_meta.get("map_file_name")):
                    if extra_ref and str(extra_ref).strip():
                        b_refs.add(str(extra_ref).strip())
                cleaned = _cleanup_deleted_bundle_artifacts(
                    project_ids={str(p.get("id")) for p in b_parts if p.get("id")} | descendant_pids,
                    bundle_id=bid,
                    bundle_refs=b_refs,
                    specific_folders=b_folders,
                    clean_bundle_level_files=True,
                    clean_temp_dag_pngs=False,
                )
                for k, v in cleaned.items():
                    artifacts_cleaned_total[k] = artifacts_cleaned_total.get(k, 0) + int(v or 0)

            # Also clean standalone project artifacts if any projects had no bundle_id
            standalone_pids = {
                str(p.get("id")) for p in project_rows_pre
                if p.get("id") and not str(p.get("bundle_id") or "").strip()
            }
            if standalone_pids:
                st_parts = [p for p in project_rows_pre if str(p.get("id") or "") in standalone_pids]
                st_refs, st_folders = _collect_deleted_project_refs(st_parts, bundle_id="")
                cleaned_st = _cleanup_deleted_bundle_artifacts(
                    project_ids=standalone_pids,
                    bundle_id="",
                    bundle_refs=st_refs,
                    specific_folders=st_folders,
                    clean_bundle_level_files=False,
                    clean_temp_dag_pngs=False,
                )
                for k, v in cleaned_st.items():
                    artifacts_cleaned_total[k] = artifacts_cleaned_total.get(k, 0) + int(v or 0)
        except Exception as exc:
            print(f"[SessionManager] Descendant artifact cleanup note ({sid}): {exc}")

        # 5. Drop the session's dynamic PostgreSQL/SQLite database & sandbox directory (or reset default)
        db_drop_res: Dict[str, Any] = {}
        try:
            from services.session_db_manager import session_db_manager
            db_drop_res = session_db_manager.drop_session_database(sid)
            dropped_tables_set.update(db_drop_res.get("dropped_tables") or [])
        except Exception as exc:
            print(f"[SessionManager] drop_session_database note ({sid}): {exc}")

        # 6. Remove session registration or reset default session runtime containers + clear persisted workflow telemetry
        telemetry_cleared = self._clear_persisted_workflow_telemetry(
            project_ids=descendant_pids,
            wipe_all=False,
        )
        with self._lock:
            if sid != DEFAULT_SESSION_ID:
                self._sessions.pop(sid, None)
            else:
                ctx.terminated = False
                ctx.clear_all_cancel()
                self._reset_session_runtime_containers(ctx)

        try:
            import db as _db
            if sid != DEFAULT_SESSION_ID:
                _db.delete_session_row(sid)
            else:
                _db.upsert_session_row(
                    session_id=ctx.session_id,
                    name=ctx.name,
                    active_project_id="",
                    device_model=ctx.device_model,
                    device_serial=ctx.device_serial,
                    created_at=ctx.created_at,
                    last_active_at=ctx.last_active_at,
                )
                from services.session_db_manager import session_db_manager
                session_db_manager.persist_session_state(
                    ctx.session_id,
                    name=ctx.name,
                    active_project_id="",
                    device_model=ctx.device_model,
                    device_serial=ctx.device_serial,
                    dag_state={},
                    telemetry={},
                    multipart_state={},
                )
            _db.purge_orphaned_sqlite_records()
        except Exception:
            pass

        # Clear deleted project pointers from any remaining live sessions
        for d_pid in deleted_project_ids:
            try:
                self.clear_deleted_project_from_sessions(d_pid)
            except Exception:
                pass
        self._invalidate_list_cache()

        return {
            "found": True,
            "session_id": sid,
            "was_default_reset": sid == DEFAULT_SESSION_ID,
            "deleted_project_ids": deleted_project_ids,
            "deleted_bundle_ids": deleted_bundle_ids,
            "dropped_tables": sorted(dropped_tables_set),
            "dropped_database": db_drop_res.get("dropped_database", ""),
            "sandbox_dirs_removed": db_drop_res.get("sandbox_dirs_removed", []),
            "swarm_tasks_cancelled": swarm_cancelled,
            "telemetry_cleared": telemetry_cleared,
            "artifacts_cleaned": artifacts_cleaned_total,
        }

    def remove_session(self, session_id: str) -> bool:
        res = self.remove_session_with_cleanup(session_id)
        self._invalidate_list_cache()
        return bool(res.get("found"))

    def list_sessions(self, current_session_id: Optional[str] = None, *, bypass_cache: bool = False) -> List[Dict[str, Any]]:
        eff_cur = sanitize_session_id(current_session_id or get_current_session_id())

        # Snapshot live SessionContext references under self._lock for MICROSECONDS ONLY!
        # NEVER hold self._lock while running ctx.to_summary_dict() (which executes SQLite & disk I/O),
        # otherwise get_session()/get_current_session() on the FastAPI event loop stalls for 5+ seconds.
        ensure_default = False
        with self._lock:
            if DEFAULT_SESSION_ID not in self._sessions:
                ensure_default = True
            else:
                live_ctxs = [ctx for ctx in self._sessions.values() if not ctx.terminated]
        if ensure_default:
            self.get_or_create_session(DEFAULT_SESSION_ID, touch=False)
            with self._lock:
                live_ctxs = [ctx for ctx in self._sessions.values() if not ctx.terminated]

        # Build an O(N) microsecond fingerprint combining DB mtime + live in-memory session state
        # so the 1.2s single-flight cache coalesces concurrent polls with 0ms staleness on mutations.
        db_sig: Tuple[str, int, int] = ("", 0, 0)
        try:
            import db as _db
            db_p = Path(_db.DB_PATH)
            st = db_p.stat() if db_p.exists() else None
            wal_p = Path(str(db_p) + "-wal")
            wst = wal_p.stat() if wal_p.exists() else None
            db_sig = (
                str(db_p),
                int(st.st_mtime_ns) if st else 0,
                int(wst.st_mtime_ns) if wst else 0,
            )
        except Exception:
            pass
        fp = (
            db_sig,
            self._list_cache_version,
            tuple(
                (
                    c.session_id,
                    c.name,
                    c.active_project_id,
                    c.detached,
                    bool(c.capture_loop_running),
                    bool(c.bundle_detect_running),
                    c.is_any_dag_running(),
                    len(c.captured_frames) if c.captured_frames is not None else 0,
                    len(c.document_lines) if c.document_lines is not None else 0,
                )
                for c in live_ctxs
            ),
        )

        def _try_cached() -> Optional[List[Dict[str, Any]]]:
            if bypass_cache:
                return None
            now_m = time.monotonic()
            with self._list_cache_lock:
                if (
                    self._list_cache_items is not None
                    and self._list_cache_fp == fp
                    and (now_m - self._list_cache_ts) < 1.2
                ):
                    return [
                        {**item, "is_current": (item.get("session_id") == eff_cur)}
                        for item in self._list_cache_items
                    ]
            return None

        hit = _try_cached()
        if hit is not None:
            return hit

        # Single-flight computation lock (completely separate from self._lock so event-loop reads never block!)
        with self._list_compute_lock:
            hit2 = _try_cached()
            if hit2 is not None:
                return hit2

            ver_before = self._list_cache_version
            items = [
                ctx.to_summary_dict(current_session_id=eff_cur)
                for ctx in live_ctxs
                if not ctx.terminated
            ]
            items.sort(key=lambda s: (0 if s["is_default"] else 1, s.get("created_at") or ""))

            # STRICT SINGLE-CAPTURE INVARIANT:
            # Designate ONLY ONE single stage & ONE single project across all stages as "capturing",
            # and designate ALL other stages and projects as "analyzing".
            capturing_stage: Optional[Dict[str, Any]] = None
            for item in items:
                if item.get("capture_loop_running") or item.get("p0_running") or item.get("auto_pipeline_running"):
                    capturing_stage = item
                    break
            if capturing_stage is None:
                for item in items:
                    if item.get("is_any_dag_running"):
                        capturing_stage = item
                        break
            if capturing_stage is None and items:
                capturing_stage = next((item for item in items if item.get("is_default")), items[0])

            capturing_sid = capturing_stage.get("session_id") if capturing_stage else None
            capturing_pid: Optional[str] = None
            if capturing_stage:
                capturing_pid = capturing_stage.get("active_project_id") or None
                if not capturing_pid and isinstance(capturing_stage.get("projects_summary"), list) and capturing_stage["projects_summary"]:
                    first_act = next((p for p in capturing_stage["projects_summary"] if p.get("is_active")), capturing_stage["projects_summary"][0])
                    capturing_pid = first_act.get("project_id") or None

            for item in items:
                is_cap_stage = bool(capturing_sid and item.get("session_id") == capturing_sid)
                item["stage_role"] = "capturing" if is_cap_stage else "analyzing"
                item["capturing_project_id"] = capturing_pid if is_cap_stage else None
                projs = item.get("projects_summary")
                if isinstance(projs, list):
                    for pr in projs:
                        if isinstance(pr, dict):
                            pr["project_role"] = (
                                "capturing"
                                if (is_cap_stage and capturing_pid and pr.get("project_id") == capturing_pid)
                                else "analyzing"
                            )

            with self._list_cache_lock:
                if self._list_cache_version == ver_before:
                    self._list_cache_fp = fp
                    self._list_cache_items = [dict(it) for it in items]
                    self._list_cache_ts = time.monotonic()
            return items

    def clear_deleted_project_from_sessions(
        self,
        project_id: str,
        deleted_bundle_refs: Optional[set] = None,
    ) -> None:
        refs = {str(r).strip().lower() for r in (deleted_bundle_refs or set()) if str(r or "").strip()}
        if not project_id and not refs:
            return
        updated_sids: List[SessionContext] = []
        with self._lock:
            for ctx in self._sessions.values():
                hit_pid = bool(project_id and ctx.active_project_id == project_id)
                if project_id and isinstance(ctx.analyzer_workspaces, dict):
                    ctx.analyzer_workspaces.pop(project_id, None)
                mp = ctx.multipart_bundle_state if isinstance(ctx.multipart_bundle_state, dict) else {}
                mp_tokens = {
                    str(mp.get(k) or "").strip().lower()
                    for k in ("bundle_id", "base_prefix", "folder_name", "base_folder_name", "map_file_name", "active_file_name")
                    if str(mp.get(k) or "").strip()
                }
                hit_ref = bool(refs and mp_tokens and any(t == r or (len(r) >= 4 and r in t) or (len(t) >= 4 and t in r) for t in mp_tokens for r in refs))
                trace_pid = str((ctx.project_diagnostics_trace or {}).get("project_id") or "") if isinstance(ctx.project_diagnostics_trace, dict) else ""
                hit_trace = bool(project_id and trace_pid == project_id)

                if hit_pid:
                    ctx.active_project_id = None
                    if hasattr(ctx.captured_frames, "clear"):
                        ctx.captured_frames.clear()
                    if hasattr(ctx.document_lines, "clear"):
                        ctx.document_lines.clear()
                    if isinstance(ctx.recapture_queue, list):
                        ctx.recapture_queue.clear()
                    updated_sids.append(ctx)

                if hit_pid or hit_ref:
                    if isinstance(ctx.multipart_bundle_state, dict):
                        ctx.multipart_bundle_state.update({
                            "is_multipart": False,
                            "bundle_id": None,
                            "folder_name": "",
                            "base_folder_name": "",
                            "category_folder": "",
                            "base_prefix": "",
                            "map_file_name": "",
                            "map_file": None,
                            "map_files": [],
                            "bundle_map_schema": None,
                            "bundle_map_summary": None,
                            "predetermined_parts": [],
                            "available_parts": [],
                            "exported_parts": [],
                            "bundle_totals": {},
                            "active_file_name": "",
                            "last_opened_file": "",
                            "transition_status": "idle",
                            "bundle_completed": False,
                        })
                    if isinstance(ctx.dag_state, dict):
                        for nid in ("markdown_file_change", "part_metadata_scan", "map_position_verify", "part_directory_structure", "part_codescan_index"):
                            nd = (ctx.dag_state.get("nodes") or {}).get(nid)
                            if isinstance(nd, dict):
                                nd["error"] = None
                                nd["telemetry_insight"] = None
                                nd["bundle_map_summary"] = None
                                nd["map_file_name"] = ""
                                nd["p0_parts_summary"] = []

                if hit_pid or hit_ref or hit_trace:
                    if isinstance(ctx.project_diagnostics_trace, dict):
                        ctx.project_diagnostics_trace.update({
                            "project_id": None,
                            "project_name": "",
                            "target_total_lines": 0,
                            "highest_line_acquired": 0,
                            "is_completed": False,
                            "current_status": "IDLE",
                            "bundle_metadata_driver": {},
                            "part_metadata_driver": {},
                            "codescan_start_traces": [],
                            "active_codescan_file": None,
                        })

        for ctx in updated_sids:
            self._persist_session_metadata(ctx)

    def get_device_lock(self, serial: Optional[str]) -> asyncio.Lock:
        """Per-device asyncio lock so concurrent sessions on distinct devices run in parallel."""
        key_serial = (serial or "default_device").strip() or "default_device"
        try:
            loop_id = id(asyncio.get_running_loop())
        except RuntimeError:
            loop_id = 0
        key = (loop_id, key_serial)
        with self._lock:
            lock = self._device_locks.get(key)
            if lock is None:
                lock = asyncio.Lock()
                self._device_locks[key] = lock
            return lock

    def is_current_cancelled(self, group_id: Optional[str] = None) -> bool:
        try:
            ctx = self.get_current_session()
            return ctx.is_cancelled(group_id)
        except Exception:
            return False


session_manager = SessionManager()
