"""
Multi-Bundle Precision Timing, Process Lifecycle & Bottleneck Delay Telemetry.

Tracks exact millisecond timestamps (`started_at_iso`, `ended_at_iso`, `duration_ms`) across
an entire multi-part markdown bundle scan:
  1. Bundle start & completion timestamps + total elapsed vs active vs delay time.
  2. Every part's start, resume, pause, and completion timestamps (`sessions`) plus every
     distinct process executed on that part (`P0_BUNDLE_DETECT`, `P0_PART_METADATA_SCAN`,
     `P1_INITIALIZE_GROUP`, `P2_AUTO_RESUME_ALIGN`, `PART_TRANSITION_OPEN_NEXT`,
     `PART_SWITCH_DEVICE`, `P3_ANALYZER_PARSE`).
  3. Every DAG 2 loop start & completion timestamp + per-node start/end timestamps.
  4. Automatic detection & structured logging of every process/node/loop that exceeds its
     expected latency budget or encounters an error/recovery detour, quantifying `delay_ms`
     and generating ranked `bottleneck_analysis` to guide optimization of multi-bundle scans.
"""

from __future__ import annotations

import json
import re
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import config

TIMELINES_DIR = config.STORAGE_DIR / "bundle_scan_timelines"
TIMING_LOG_FILE = config.STORAGE_DIR / "logs" / "bundle_timing.log"

_LOCK = threading.RLock()
_TIMELINES_CACHE: Dict[str, Dict[str, Any]] = {}
_LAST_ACTIVE_BUNDLE_ID: str = ""

EXPECTED_PROCESS_BUDGETS_MS: Dict[str, int] = {
    # Individual DAG 2 nodes
    "frame_acquire": 2500,
    "local_ai_ocr": 4500,
    "frame_ocr": 1500,
    "file_marker_detect": 500,
    "arrow_down": 3500,
    "verification_trigger": 1000,
    "document_assemble": 1500,
    # Whole DAG 2 loop
    "dag2_loop_total": 12000,
    # Multi-part bundle phases & processes
    "P0_BUNDLE_DETECT": 15000,
    "P0_PART_METADATA_SCAN": 20000,
    "P1_INIT_EOF": 8000,
    "P1_HOME_RESET": 5000,
    "P1_INITIALIZE_GROUP": 14000,
    "P2_AUTO_RESUME_ALIGN": 10000,
    "PART_TRANSITION_OPEN_NEXT": 15000,
    "PART_SWITCH_DEVICE": 12000,
    "P3_ANALYZER_PARSE": 15000,
}

OPTIMIZATION_HINTS: Dict[str, str] = {
    "frame_acquire": "Check ADB Wi-Fi latency / display capture timeout or concurrent screencap lock contention.",
    "local_ai_ocr": "Check RapidOCR / ONNX thread contention or dense wrapped lines triggering extra row-slice passes.",
    "frame_ocr": "Check gutter OCR cluster fallback or wrap-continuation stitching overhead.",
    "file_marker_detect": "Check CODESCAN_INDEX VFS verification scope or SQLite write contention.",
    "arrow_down": "Check multi-page wrap scroll retries, character-anchor alignment iterations, or HID key repeat pacing.",
    "verification_trigger": "Check qualifier checks (keyboard/view-mode/PIN) slowing trigger evaluation.",
    "document_assemble": "Check steering-guided rescan passes or disk markdown flush throttling.",
    "dag2_loop_total": "Inspect per-node timings inside this loop to pinpoint the dominant stage.",
    "P0_PART_METADATA_SCAN": "Check OneDrive part loading latency or CODESCAN_INDEX multi-page scrolling retries.",
    "P1_INITIALIZE_GROUP": "Check Ctrl+End EOF stability retries or Ctrl+Home Line 1 verification retries.",
    "P2_AUTO_RESUME_ALIGN": "Check PageDown/jump navigation accuracy when aligning to resume_from_line.",
    "PART_TRANSITION_OPEN_NEXT": "Check Teams Back-arrow folder detection, OneDrive scroll lookup, or file load delay.",
    "PART_SWITCH_DEVICE": "Check ADB/Teams focus or folder navigation delay during interactive part switch.",
    "P3_ANALYZER_PARSE": "Check VFS reconstruction or AST validation duration.",
}


def _iso_from_ms(ts_ms: int) -> str:
    return datetime.fromtimestamp(ts_ms / 1000.0).isoformat(timespec="milliseconds")


def _fmt_duration(ms: int) -> str:
    ms_i = max(0, int(ms or 0))
    if ms_i < 1000:
        return f"{ms_i}ms"
    secs = ms_i / 1000.0
    if secs < 60:
        return f"{secs:.2f}s"
    mins = int(secs // 60)
    rem = secs - mins * 60
    if mins < 60:
        return f"{mins}m {rem:.1f}s"
    hrs = mins // 60
    rem_m = mins % 60
    return f"{hrs}h {rem_m}m {rem:.0f}s"


def _sanitize_bundle_id(bundle_id: str = "", bundle_name: str = "", file_name: str = "") -> str:
    raw = str(bundle_id or "").strip()
    if raw:
        slug = re.sub(r"[^a-zA-Z0-9_\-]+", "_", raw).strip("_")
        if slug:
            return slug
    base = str(bundle_name or file_name or "default_bundle").strip()
    base = re.sub(r"\.(md|markdown)$", "", base, flags=re.IGNORECASE)
    base = re.sub(r"[_\-\s]*part[_\-\s]*\d+$", "", base, flags=re.IGNORECASE).strip()
    slug = re.sub(r"[^a-z0-9]+", "_", base.lower()).strip("_") or "default_bundle"
    return f"bundle_{slug}"


def _timeline_path(bundle_id: str) -> Path:
    safe = re.sub(r"[^a-zA-Z0-9_\-]+", "_", bundle_id).strip("_") or "default_bundle"
    return TIMELINES_DIR / f"{safe}.json"


def _append_timing_log(line: str) -> None:
    try:
        TIMING_LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        ts = datetime.now().isoformat(timespec="milliseconds")
        with open(TIMING_LOG_FILE, "a", encoding="utf-8") as f:
            f.write(f"{ts} {line}\n")
    except Exception:
        pass


def _load_or_init_timeline(
    bundle_id: str,
    bundle_name: str = "",
    total_parts: int = 0,
    now_ms: Optional[int] = None,
) -> Dict[str, Any]:
    global _LAST_ACTIVE_BUNDLE_ID
    bid = _sanitize_bundle_id(bundle_id, bundle_name)
    _LAST_ACTIVE_BUNDLE_ID = bid
    if bid in _TIMELINES_CACHE:
        tl = _TIMELINES_CACHE[bid]
        if bundle_name and not tl.get("bundle_name"):
            tl["bundle_name"] = bundle_name
        if total_parts > int(tl.get("total_parts") or 0):
            tl["total_parts"] = int(total_parts)
        return tl

    path = _timeline_path(bid)
    if path.exists():
        try:
            loaded = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                loaded.setdefault("parts", {})
                loaded.setdefault("dag_loops", [])
                loaded.setdefault("delay_and_issue_events", [])
                if bundle_name and not loaded.get("bundle_name"):
                    loaded["bundle_name"] = bundle_name
                if total_parts > int(loaded.get("total_parts") or 0):
                    loaded["total_parts"] = int(total_parts)
                _TIMELINES_CACHE[bid] = loaded
                return loaded
        except Exception:
            pass

    t_ms = int(now_ms or int(time.time() * 1000))
    tl: Dict[str, Any] = {
        "bundle_id": bid,
        "bundle_name": bundle_name or bid,
        "total_parts": max(1, int(total_parts or 1)),
        "status": "running",
        "bundle_started_at_ms": t_ms,
        "bundle_started_at_iso": _iso_from_ms(t_ms),
        "bundle_ended_at_ms": None,
        "bundle_ended_at_iso": None,
        "updated_at_ms": t_ms,
        "updated_at_iso": _iso_from_ms(t_ms),
        "parts": {},
        "dag_loops": [],
        "delay_and_issue_events": [],
    }
    _TIMELINES_CACHE[bid] = tl
    return tl


def _persist_timeline(tl: Dict[str, Any]) -> None:
    try:
        TIMELINES_DIR.mkdir(parents=True, exist_ok=True)
        path = _timeline_path(str(tl.get("bundle_id") or "default_bundle"))
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(tl, indent=2), encoding="utf-8")
        tmp.replace(path)
    except Exception:
        pass


def _ensure_part_entry(
    tl: Dict[str, Any],
    part_number: int,
    file_name: str = "",
    project_id: str = "",
    now_ms: Optional[int] = None,
) -> Dict[str, Any]:
    p_key = str(max(1, int(part_number or 1)))
    parts = tl.setdefault("parts", {})
    part = parts.get(p_key)
    if part is None:
        part = {
            "part_number": int(p_key),
            "file_name": file_name or "",
            "project_id": project_id or "",
            "status": "pending",
            "part_started_at_ms": None,
            "part_started_at_iso": None,
            "part_ended_at_ms": None,
            "part_ended_at_iso": None,
            "total_active_ms": 0,
            "total_delay_ms": 0,
            "loop_count": 0,
            "successful_loops": 0,
            "failed_loops": 0,
            "slow_loops": 0,
            "issue_count": 0,
            "last_line": 0,
            "target_lines": 0,
            "sessions": [],
            "processes": [],
        }
        parts[p_key] = part
    else:
        if file_name:
            part["file_name"] = file_name
        if project_id:
            part["project_id"] = project_id
    return part


def _log_delay_or_issue(
    tl: Dict[str, Any],
    part_number: int,
    process_name: str,
    category: str,
    severity: str,
    actual_ms: int,
    expected_ms: int,
    delay_ms: int,
    issue_summary: str,
    timestamp_ms: int,
    loop_index: Optional[int] = None,
    node_id: Optional[str] = None,
    file_name: str = "",
    project_id: str = "",
    optimization_hint: str = "",
) -> Dict[str, Any]:
    hint = optimization_hint or OPTIMIZATION_HINTS.get(node_id or process_name, "Inspect timing trace to reduce latency.")
    ev = {
        "timestamp_ms": timestamp_ms,
        "timestamp_iso": _iso_from_ms(timestamp_ms),
        "bundle_id": tl["bundle_id"],
        "part_number": int(part_number or 1),
        "file_name": file_name,
        "project_id": project_id,
        "loop_index": loop_index,
        "process_name": process_name,
        "node_id": node_id,
        "category": category,
        "severity": severity,
        "actual_ms": int(actual_ms),
        "expected_ms": int(expected_ms),
        "delay_ms": max(0, int(delay_ms)),
        "delay_formatted": _fmt_duration(max(0, int(delay_ms))),
        "issue_summary": issue_summary,
        "optimization_hint": hint,
    }
    events = tl.setdefault("delay_and_issue_events", [])
    events.append(ev)
    if len(events) > 2500:
        del events[:-2500]

    part = _ensure_part_entry(tl, part_number, file_name=file_name, project_id=project_id, now_ms=timestamp_ms)
    part["issue_count"] = int(part.get("issue_count") or 0) + 1
    part["total_delay_ms"] = int(part.get("total_delay_ms") or 0) + max(0, int(delay_ms))

    _append_timing_log(
        f"[{severity.upper()}] bundle={tl['bundle_id']} part={part_number} "
        f"{f'loop={loop_index} ' if loop_index is not None else ''}"
        f"proc={node_id or process_name} actual={actual_ms}ms expected={expected_ms}ms "
        f"delay=+{max(0, int(delay_ms))}ms | {issue_summary}"
    )
    return ev


def record_part_started(
    bundle_id: str = "",
    bundle_name: str = "",
    part_number: int = 1,
    total_parts: int = 1,
    file_name: str = "",
    project_id: str = "",
    start_line: int = 1,
    target_lines: int = 0,
    reason: str = "Part scan started",
    started_at_ms: Optional[int] = None,
) -> Dict[str, Any]:
    t_ms = int(started_at_ms or int(time.time() * 1000))
    with _LOCK:
        tl = _load_or_init_timeline(bundle_id, bundle_name=bundle_name, total_parts=total_parts, now_ms=t_ms)
        if tl.get("bundle_started_at_ms") is None or t_ms < int(tl["bundle_started_at_ms"]):
            tl["bundle_started_at_ms"] = t_ms
            tl["bundle_started_at_iso"] = _iso_from_ms(t_ms)
        tl["status"] = "running"
        tl["updated_at_ms"] = t_ms
        tl["updated_at_iso"] = _iso_from_ms(t_ms)

        part = _ensure_part_entry(tl, part_number, file_name=file_name, project_id=project_id, now_ms=t_ms)
        if part.get("part_started_at_ms") is None:
            part["part_started_at_ms"] = t_ms
            part["part_started_at_iso"] = _iso_from_ms(t_ms)
        part["status"] = "in_progress"
        if target_lines > 0:
            part["target_lines"] = int(target_lines)

        sessions = part.setdefault("sessions", [])
        # Close any dangling open session before opening a new one
        if sessions and sessions[-1].get("ended_at_ms") is None:
            prev_s = sessions[-1]
            prev_s["ended_at_ms"] = t_ms
            prev_s["ended_at_iso"] = _iso_from_ms(t_ms)
            prev_s["duration_ms"] = max(0, t_ms - int(prev_s.get("started_at_ms") or t_ms))
            prev_s["end_reason"] = "superseded_by_new_session"

        session = {
            "session_index": len(sessions) + 1,
            "started_at_ms": t_ms,
            "started_at_iso": _iso_from_ms(t_ms),
            "ended_at_ms": None,
            "ended_at_iso": None,
            "duration_ms": 0,
            "start_line": int(start_line or 1),
            "end_line": int(start_line or 1),
            "start_reason": reason,
            "end_reason": None,
            "status": "running",
        }
        sessions.append(session)
        _append_timing_log(
            f"[PART_START] bundle={tl['bundle_id']} part={part_number}/{tl['total_parts']} "
            f"file='{file_name}' start_line={start_line} reason='{reason}'"
        )
        _persist_timeline(tl)
        return dict(part)


def record_part_ended(
    bundle_id: str = "",
    bundle_name: str = "",
    part_number: int = 1,
    total_parts: int = 1,
    file_name: str = "",
    project_id: str = "",
    status: str = "completed",
    end_line: int = 0,
    target_lines: int = 0,
    reason: str = "Part scan ended",
    ended_at_ms: Optional[int] = None,
    bundle_completed: bool = False,
) -> Dict[str, Any]:
    t_ms = int(ended_at_ms or int(time.time() * 1000))
    with _LOCK:
        tl = _load_or_init_timeline(bundle_id, bundle_name=bundle_name, total_parts=total_parts, now_ms=t_ms)
        part = _ensure_part_entry(tl, part_number, file_name=file_name, project_id=project_id, now_ms=t_ms)
        if part.get("part_started_at_ms") is None:
            part["part_started_at_ms"] = t_ms
            part["part_started_at_iso"] = _iso_from_ms(t_ms)

        sessions = part.setdefault("sessions", [])
        sess_dur = 0
        if sessions and sessions[-1].get("ended_at_ms") is None:
            cur_s = sessions[-1]
            cur_s["ended_at_ms"] = t_ms
            cur_s["ended_at_iso"] = _iso_from_ms(t_ms)
            sess_dur = max(0, t_ms - int(cur_s.get("started_at_ms") or t_ms))
            cur_s["duration_ms"] = sess_dur
            cur_s["end_line"] = max(int(end_line or 0), int(cur_s.get("start_line") or 0))
            cur_s["end_reason"] = reason
            cur_s["status"] = status
        else:
            sessions.append({
                "session_index": len(sessions) + 1,
                "started_at_ms": t_ms,
                "started_at_iso": _iso_from_ms(t_ms),
                "ended_at_ms": t_ms,
                "ended_at_iso": _iso_from_ms(t_ms),
                "duration_ms": 0,
                "start_line": int(end_line or 0),
                "end_line": int(end_line or 0),
                "start_reason": reason,
                "end_reason": reason,
                "status": status,
            })

        part["total_active_ms"] = sum(int(s.get("duration_ms") or 0) for s in sessions)
        part["status"] = status
        part["part_ended_at_ms"] = t_ms
        part["part_ended_at_iso"] = _iso_from_ms(t_ms)
        if end_line > 0:
            part["last_line"] = max(int(part.get("last_line") or 0), int(end_line))
        if target_lines > 0:
            part["target_lines"] = int(target_lines)

        tl["updated_at_ms"] = t_ms
        tl["updated_at_iso"] = _iso_from_ms(t_ms)
        completed_parts = sum(1 for p in tl["parts"].values() if p.get("status") == "completed")
        if bundle_completed or (int(tl.get("total_parts") or 0) > 0 and completed_parts >= int(tl["total_parts"])):
            tl["status"] = "completed"
            tl["bundle_ended_at_ms"] = t_ms
            tl["bundle_ended_at_iso"] = _iso_from_ms(t_ms)
        elif status in ("paused", "stopped", "error"):
            tl["status"] = status

        _append_timing_log(
            f"[PART_END] bundle={tl['bundle_id']} part={part_number}/{tl['total_parts']} "
            f"status={status} session_dur={_fmt_duration(sess_dur)} total_active={_fmt_duration(part['total_active_ms'])} "
            f"end_line={end_line}/{target_lines} reason='{reason}'"
        )
        _persist_timeline(tl)
        return dict(part)


def record_bundle_process(
    bundle_id: str = "",
    bundle_name: str = "",
    part_number: int = 1,
    total_parts: int = 1,
    file_name: str = "",
    project_id: str = "",
    process_name: str = "PROCESS",
    started_at_ms: Optional[int] = None,
    ended_at_ms: Optional[int] = None,
    duration_ms: Optional[int] = None,
    status: str = "completed",
    expected_ms: Optional[int] = None,
    error_reason: Optional[str] = None,
    details: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    end_ms = int(ended_at_ms or int(time.time() * 1000))
    start_ms = int(started_at_ms if started_at_ms is not None else (end_ms - int(duration_ms or 0)))
    dur_ms = int(duration_ms if duration_ms is not None else max(1, end_ms - start_ms))
    exp_ms = int(expected_ms if expected_ms is not None else EXPECTED_PROCESS_BUDGETS_MS.get(process_name, 10000))
    delay_ms = max(0, dur_ms - exp_ms)
    exceeded = dur_ms > exp_ms

    with _LOCK:
        tl = _load_or_init_timeline(bundle_id, bundle_name=bundle_name, total_parts=total_parts, now_ms=start_ms)
        tl["updated_at_ms"] = end_ms
        tl["updated_at_iso"] = _iso_from_ms(end_ms)
        part = _ensure_part_entry(tl, part_number, file_name=file_name, project_id=project_id, now_ms=start_ms)

        proc_rec = {
            "process_name": process_name,
            "part_number": int(part_number or 1),
            "file_name": file_name,
            "project_id": project_id,
            "started_at_ms": start_ms,
            "started_at_iso": _iso_from_ms(start_ms),
            "ended_at_ms": end_ms,
            "ended_at_iso": _iso_from_ms(end_ms),
            "duration_ms": dur_ms,
            "duration_formatted": _fmt_duration(dur_ms),
            "expected_ms": exp_ms,
            "delay_ms": delay_ms,
            "exceeded_expected": exceeded,
            "status": status,
            "error_reason": error_reason,
            "details": dict(details or {}),
        }
        procs = part.setdefault("processes", [])
        procs.append(proc_rec)
        if len(procs) > 500:
            del procs[:-500]

        _append_timing_log(
            f"[PROCESS] bundle={tl['bundle_id']} part={part_number} proc={process_name} "
            f"status={status} start={proc_rec['started_at_iso']} end={proc_rec['ended_at_iso']} "
            f"dur={dur_ms}ms exp={exp_ms}ms delay=+{delay_ms}ms"
        )

        if status in ("error", "failed", "timeout") or error_reason:
            _log_delay_or_issue(
                tl=tl,
                part_number=part_number,
                process_name=process_name,
                category="process_error",
                severity="error",
                actual_ms=dur_ms,
                expected_ms=exp_ms,
                delay_ms=max(delay_ms, dur_ms if status in ("error", "failed", "timeout") else 0),
                issue_summary=f"{process_name} failed ({dur_ms}ms): {error_reason or status}",
                timestamp_ms=end_ms,
                file_name=file_name,
                project_id=project_id,
            )
        elif exceeded:
            _log_delay_or_issue(
                tl=tl,
                part_number=part_number,
                process_name=process_name,
                category="slow_process",
                severity="warning",
                actual_ms=dur_ms,
                expected_ms=exp_ms,
                delay_ms=delay_ms,
                issue_summary=f"{process_name} took {dur_ms}ms (expected <= {exp_ms}ms, +{delay_ms}ms delay)",
                timestamp_ms=end_ms,
                file_name=file_name,
                project_id=project_id,
            )

        _persist_timeline(tl)
        return proc_rec


def record_dag_loop_timing(
    bundle_id: str = "",
    bundle_name: str = "",
    part_number: int = 1,
    total_parts: int = 1,
    file_name: str = "",
    project_id: str = "",
    loop_index: int = 1,
    loop_id: str = "",
    started_at_ms: int = 0,
    finished_at_ms: int = 0,
    duration_ms: int = 0,
    status: str = "success",
    nodes: Optional[List[Dict[str, Any]]] = None,
    page_index: int = 0,
    top_line: int = 0,
    bottom_line: int = 0,
    extracted_lines: int = 0,
    failed_node: Optional[str] = None,
    error_reason: Optional[str] = None,
    recovery_applied: Optional[str] = None,
) -> Dict[str, Any]:
    end_ms = int(finished_at_ms or int(time.time() * 1000))
    start_ms = int(started_at_ms or max(0, end_ms - int(duration_ms or 0)))
    dur_ms = int(duration_ms or max(1, end_ms - start_ms))
    exp_loop_ms = EXPECTED_PROCESS_BUDGETS_MS["dag2_loop_total"]
    loop_delay_ms = max(0, dur_ms - exp_loop_ms)
    loop_is_slow = dur_ms > exp_loop_ms

    node_records: List[Dict[str, Any]] = []
    for n in (nodes or []):
        nid = str(n.get("node_id") or "")
        n_st = int(n.get("started_at_ms") or start_ms)
        n_en = int(n.get("finished_at_ms") or end_ms)
        n_dur = int(n.get("duration_ms") or max(1, n_en - n_st))
        n_exp = EXPECTED_PROCESS_BUDGETS_MS.get(nid, 3000)
        n_delay = max(0, n_dur - n_exp)
        node_records.append({
            "node_id": nid,
            "name": str(n.get("name") or nid),
            "status": str(n.get("status") or "completed"),
            "started_at_ms": n_st,
            "started_at_iso": _iso_from_ms(n_st),
            "ended_at_ms": n_en,
            "ended_at_iso": _iso_from_ms(n_en),
            "duration_ms": n_dur,
            "expected_ms": n_exp,
            "delay_ms": n_delay,
            "exceeded_expected": n_dur > n_exp,
        })

    with _LOCK:
        tl = _load_or_init_timeline(bundle_id, bundle_name=bundle_name, total_parts=total_parts, now_ms=start_ms)
        tl["updated_at_ms"] = end_ms
        tl["updated_at_iso"] = _iso_from_ms(end_ms)
        part = _ensure_part_entry(tl, part_number, file_name=file_name, project_id=project_id, now_ms=start_ms)
        if part.get("part_started_at_ms") is None:
            part["part_started_at_ms"] = start_ms
            part["part_started_at_iso"] = _iso_from_ms(start_ms)
        part["loop_count"] = int(part.get("loop_count") or 0) + 1
        if status in ("success", "completed", "auto_recovered"):
            part["successful_loops"] = int(part.get("successful_loops") or 0) + 1
        else:
            part["failed_loops"] = int(part.get("failed_loops") or 0) + 1
        if loop_is_slow:
            part["slow_loops"] = int(part.get("slow_loops") or 0) + 1
        if bottom_line > 0:
            part["last_line"] = max(int(part.get("last_line") or 0), int(bottom_line))

        loop_entry = {
            "bundle_id": tl["bundle_id"],
            "part_number": int(part_number or 1),
            "file_name": file_name,
            "project_id": project_id,
            "loop_index": int(loop_index or 1),
            "loop_id": loop_id or f"loop_{int(loop_index or 1):04d}",
            "page_index": int(page_index or 0),
            "top_line": int(top_line or 0),
            "bottom_line": int(bottom_line or 0),
            "extracted_lines": int(extracted_lines or 0),
            "started_at_ms": start_ms,
            "started_at_iso": _iso_from_ms(start_ms),
            "completed_at_ms": end_ms,
            "completed_at_iso": _iso_from_ms(end_ms),
            "duration_ms": dur_ms,
            "duration_formatted": _fmt_duration(dur_ms),
            "expected_ms": exp_loop_ms,
            "delay_ms": loop_delay_ms,
            "is_slow": loop_is_slow,
            "status": status,
            "failed_node": failed_node,
            "error_reason": error_reason,
            "recovery_applied": recovery_applied,
            "nodes": node_records,
        }
        loops = tl.setdefault("dag_loops", [])
        loops.append(loop_entry)
        if len(loops) > 3000:
            del loops[:-3000]

        _append_timing_log(
            f"[DAG_LOOP] bundle={tl['bundle_id']} part={part_number} loop=#{loop_index} pg={page_index} "
            f"Ln {top_line}..{bottom_line} status={status} start={loop_entry['started_at_iso']} "
            f"end={loop_entry['completed_at_iso']} dur={dur_ms}ms delay=+{loop_delay_ms}ms"
        )

        # Log individual slow DAG nodes
        logged_node_delay = False
        for nr in node_records:
            if nr["status"] in ("error", "prevented", "failed"):
                _log_delay_or_issue(
                    tl=tl,
                    part_number=part_number,
                    process_name="DAG_LOOP",
                    node_id=nr["node_id"],
                    category="node_error",
                    severity="error",
                    actual_ms=nr["duration_ms"],
                    expected_ms=nr["expected_ms"],
                    delay_ms=max(nr["delay_ms"], nr["duration_ms"]),
                    issue_summary=f"Node {nr['node_id']} {nr['status']} in Loop #{loop_index} ({nr['duration_ms']}ms): {error_reason or nr['status']}",
                    timestamp_ms=nr["ended_at_ms"],
                    loop_index=loop_index,
                    file_name=file_name,
                    project_id=project_id,
                )
                logged_node_delay = True
            elif nr["exceeded_expected"]:
                _log_delay_or_issue(
                    tl=tl,
                    part_number=part_number,
                    process_name="DAG_LOOP",
                    node_id=nr["node_id"],
                    category="slow_dag_node",
                    severity="warning",
                    actual_ms=nr["duration_ms"],
                    expected_ms=nr["expected_ms"],
                    delay_ms=nr["delay_ms"],
                    issue_summary=f"Node {nr['node_id']} exceeded budget in Loop #{loop_index}: {nr['duration_ms']}ms vs {nr['expected_ms']}ms (+{nr['delay_ms']}ms delay)",
                    timestamp_ms=nr["ended_at_ms"],
                    loop_index=loop_index,
                    file_name=file_name,
                    project_id=project_id,
                )
                logged_node_delay = True

        # Log whole-loop slow delay or recovery detour if not already explained by a single failed/slow node
        if status in ("error", "prevented", "failed") and not logged_node_delay:
            _log_delay_or_issue(
                tl=tl,
                part_number=part_number,
                process_name="dag2_loop_total",
                node_id=failed_node,
                category="loop_error",
                severity="error",
                actual_ms=dur_ms,
                expected_ms=exp_loop_ms,
                delay_ms=max(loop_delay_ms, dur_ms),
                issue_summary=f"DAG Loop #{loop_index} {status} ({dur_ms}ms): {error_reason or status}",
                timestamp_ms=end_ms,
                loop_index=loop_index,
                file_name=file_name,
                project_id=project_id,
            )
        elif recovery_applied:
            _log_delay_or_issue(
                tl=tl,
                part_number=part_number,
                process_name="dag2_loop_total",
                node_id=failed_node,
                category="recovery_detour",
                severity="warning",
                actual_ms=dur_ms,
                expected_ms=exp_loop_ms,
                delay_ms=loop_delay_ms,
                issue_summary=f"DAG Loop #{loop_index} required recovery ({recovery_applied}) — total {dur_ms}ms (+{loop_delay_ms}ms delay)",
                timestamp_ms=end_ms,
                loop_index=loop_index,
                file_name=file_name,
                project_id=project_id,
            )
        elif loop_is_slow and not logged_node_delay:
            _log_delay_or_issue(
                tl=tl,
                part_number=part_number,
                process_name="dag2_loop_total",
                category="slow_dag_loop",
                severity="warning",
                actual_ms=dur_ms,
                expected_ms=exp_loop_ms,
                delay_ms=loop_delay_ms,
                issue_summary=f"DAG Loop #{loop_index} took {dur_ms}ms (expected <= {exp_loop_ms}ms, +{loop_delay_ms}ms delay)",
                timestamp_ms=end_ms,
                loop_index=loop_index,
                file_name=file_name,
                project_id=project_id,
            )

        _persist_timeline(tl)
        return loop_entry


def record_timing_issue(
    bundle_id: str = "",
    bundle_name: str = "",
    part_number: int = 1,
    total_parts: int = 1,
    file_name: str = "",
    project_id: str = "",
    process_name: str = "SYSTEM",
    issue_summary: str = "",
    delay_ms: int = 0,
    actual_ms: int = 0,
    expected_ms: int = 0,
    severity: str = "warning",
    category: str = "issue",
    loop_index: Optional[int] = None,
    node_id: Optional[str] = None,
    optimization_hint: str = "",
) -> Dict[str, Any]:
    now_ms = int(time.time() * 1000)
    with _LOCK:
        tl = _load_or_init_timeline(bundle_id, bundle_name=bundle_name, total_parts=total_parts, now_ms=now_ms)
        ev = _log_delay_or_issue(
            tl=tl,
            part_number=part_number,
            process_name=process_name,
            category=category,
            severity=severity,
            actual_ms=actual_ms or delay_ms,
            expected_ms=expected_ms,
            delay_ms=delay_ms,
            issue_summary=issue_summary,
            timestamp_ms=now_ms,
            loop_index=loop_index,
            node_id=node_id,
            file_name=file_name,
            project_id=project_id,
            optimization_hint=optimization_hint,
        )
        _persist_timeline(tl)
        return ev


def _build_bottleneck_analysis(tl: Dict[str, Any]) -> List[Dict[str, Any]]:
    buckets: Dict[str, Dict[str, Any]] = {}
    for ev in tl.get("delay_and_issue_events") or []:
        key = str(ev.get("node_id") or ev.get("process_name") or "unknown")
        b = buckets.setdefault(
            key,
            {
                "process_or_node": key,
                "occurrences": 0,
                "error_count": 0,
                "total_delay_ms": 0,
                "total_actual_ms": 0,
                "max_actual_ms": 0,
                "expected_ms": int(ev.get("expected_ms") or EXPECTED_PROCESS_BUDGETS_MS.get(key, 0)),
                "affected_parts": set(),
                "optimization_hint": ev.get("optimization_hint") or OPTIMIZATION_HINTS.get(key, ""),
            },
        )
        b["occurrences"] += 1
        if ev.get("severity") == "error":
            b["error_count"] += 1
        b["total_delay_ms"] += int(ev.get("delay_ms") or 0)
        act = int(ev.get("actual_ms") or 0)
        b["total_actual_ms"] += act
        b["max_actual_ms"] = max(b["max_actual_ms"], act)
        b["affected_parts"].add(int(ev.get("part_number") or 1))

    ranked = []
    for b in buckets.values():
        occ = max(1, b["occurrences"])
        ranked.append({
            "process_or_node": b["process_or_node"],
            "occurrences": b["occurrences"],
            "error_count": b["error_count"],
            "total_delay_ms": b["total_delay_ms"],
            "total_delay_formatted": _fmt_duration(b["total_delay_ms"]),
            "avg_actual_ms": int(round(b["total_actual_ms"] / occ)),
            "max_actual_ms": b["max_actual_ms"],
            "expected_ms": b["expected_ms"],
            "affected_parts": sorted(b["affected_parts"]),
            "optimization_hint": b["optimization_hint"],
        })
    ranked.sort(key=lambda r: (r["total_delay_ms"], r["error_count"], r["occurrences"]), reverse=True)
    return ranked


def get_bundle_timeline(
    bundle_id: Optional[str] = None,
    include_loops: bool = True,
    max_loops: int = 500,
) -> Dict[str, Any]:
    with _LOCK:
        target_bid = _sanitize_bundle_id(bundle_id) if bundle_id else _LAST_ACTIVE_BUNDLE_ID
        if not target_bid and TIMELINES_DIR.exists():
            files = sorted(TIMELINES_DIR.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
            if files:
                target_bid = files[0].stem
        if not target_bid:
            return {
                "status": "empty",
                "bundle_id": "",
                "bundle_summary": {},
                "parts": [],
                "dag_loops": [],
                "delay_and_issue_events": [],
                "bottleneck_analysis": [],
            }

        tl = _load_or_init_timeline(target_bid)
        now_ms = int(time.time() * 1000)
        start_ms = int(tl.get("bundle_started_at_ms") or now_ms)
        end_ms = int(tl.get("bundle_ended_at_ms") or now_ms)
        total_elapsed_ms = max(0, end_ms - start_ms)

        parts_list = sorted(
            [dict(p) for p in (tl.get("parts") or {}).values()],
            key=lambda p: int(p.get("part_number") or 0),
        )
        all_loops = list(tl.get("dag_loops") or [])
        all_events = list(tl.get("delay_and_issue_events") or [])

        total_active_ms = sum(int(p.get("total_active_ms") or 0) for p in parts_list)
        if total_active_ms <= 0 and all_loops:
            total_active_ms = sum(int(l.get("duration_ms") or 0) for l in all_loops)
        total_delay_ms = sum(int(e.get("delay_ms") or 0) for e in all_events)
        avg_loop_ms = (
            int(round(sum(int(l.get("duration_ms") or 0) for l in all_loops) / len(all_loops)))
            if all_loops
            else 0
        )
        delay_pct = round(min(100.0, (total_delay_ms / max(1, total_active_ms or total_elapsed_ms)) * 100.0), 2)
        completed_parts_cnt = sum(1 for p in parts_list if p.get("status") == "completed")

        summary = {
            "bundle_id": tl["bundle_id"],
            "bundle_name": tl.get("bundle_name") or tl["bundle_id"],
            "status": tl.get("status") or "running",
            "total_parts": int(tl.get("total_parts") or len(parts_list) or 1),
            "parts_started_count": len(parts_list),
            "parts_completed_count": completed_parts_cnt,
            "bundle_started_at_ms": start_ms,
            "bundle_started_at_iso": tl.get("bundle_started_at_iso") or _iso_from_ms(start_ms),
            "bundle_ended_at_ms": tl.get("bundle_ended_at_ms"),
            "bundle_ended_at_iso": tl.get("bundle_ended_at_iso"),
            "total_elapsed_ms": total_elapsed_ms,
            "total_elapsed_formatted": _fmt_duration(total_elapsed_ms),
            "total_active_scan_ms": total_active_ms,
            "total_active_scan_formatted": _fmt_duration(total_active_ms),
            "total_delay_ms": total_delay_ms,
            "total_delay_formatted": _fmt_duration(total_delay_ms),
            "delay_share_pct": delay_pct,
            "total_dag_loops": len(all_loops),
            "avg_dag_loop_ms": avg_loop_ms,
            "slow_dag_loops_count": sum(1 for l in all_loops if l.get("is_slow")),
            "failed_dag_loops_count": sum(1 for l in all_loops if l.get("status") not in ("success", "completed", "auto_recovered")),
            "total_issues_and_delays": len(all_events),
        }

        return {
            "status": "ok",
            "bundle_id": tl["bundle_id"],
            "expected_budgets_ms": dict(EXPECTED_PROCESS_BUDGETS_MS),
            "bundle_summary": summary,
            "parts": parts_list,
            "dag_loops": all_loops[-max_loops:] if include_loops else [],
            "delay_and_issue_events": all_events[-500:],
            "bottleneck_analysis": _build_bottleneck_analysis(tl),
        }


def list_bundle_timelines() -> List[Dict[str, Any]]:
    results: List[Dict[str, Any]] = []
    seen: set = set()
    with _LOCK:
        for bid in list(_TIMELINES_CACHE.keys()):
            seen.add(bid)
            results.append(get_bundle_timeline(bid, include_loops=False)["bundle_summary"])
        if TIMELINES_DIR.exists():
            for p in sorted(TIMELINES_DIR.glob("*.json"), key=lambda fp: fp.stat().st_mtime, reverse=True):
                if p.stem in seen:
                    continue
                seen.add(p.stem)
                try:
                    results.append(get_bundle_timeline(p.stem, include_loops=False)["bundle_summary"])
                except Exception:
                    pass
    return results
