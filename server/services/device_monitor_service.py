"""
Data-Driven Pipeline Advancement Monitor, Secondary Device (Pixel 10) Stall Alerting,
and Primary Device (Pixel 8) Phone Overlay Status Synchronization.

Evaluates live capture and DAG progression strictly against `_map.md` expectations:
1. Image capture advancement rate (frames & frontier line progression vs `_map.md` part lines).
2. Expected DAG node step advancement (G1..G5 node/stage transitions, batch OCR index,
   and stitching/reconciliation budgets scaled to `_map.md` data).

Dispatches Matrix Capture Android alerts to the secondary connected device (Pixel 10)
ONLY when an actual data-driven advancement delay/stall is detected while running,
and pushes live project/part/file/line/stall telemetry to the Matrix Capture overlay
on the primary capture phone (Pixel 8 Display #0).
"""

import asyncio
import math
import shlex
import time
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import db
from services import adb_service as adb
from services import state

MATRIX_CAPTURE_RECEIVER = "com.matrixcapture.app/.kiosk.KioskCommandReceiver"
ACTION_UPDATE_OVERLAY_STATUS = "com.matrixcapture.app.action.UPDATE_OVERLAY_STATUS"
ACTION_PIPELINE_STALL_ALERT = "com.matrixcapture.app.action.PIPELINE_STALL_ALERT"
ACTION_PIPELINE_RECOVERED = "com.matrixcapture.app.action.PIPELINE_RECOVERED"
ACTION_PIPELINE_STATUS_UPDATE = "com.matrixcapture.app.action.PIPELINE_STATUS_UPDATE"

# FLAG_RECEIVER_INCLUDE_BACKGROUND (0x01000000) | FLAG_INCLUDE_STOPPED_PACKAGES (0x00000020)
BROADCAST_WAKE_FLAGS = "0x01000020"

PIXEL_10_KEYS = ("pixel_10", "mustang", "frankel", "63100", "192.168.86.81")
PIXEL_8_KEYS = ("pixel_8", "husky", "shiba", "39101", "192.168.86.85", "192.168.86.98")

CAPTURE_PHASE_NODES = frozenset({
    "frame_acquire",
    "part_gutter_align",
    "part_wrap_align",
    "arrow_down",
    "verification_trigger",
    "local_ai_ocr",
    "frame_ocr",
})

POST_CAPTURE_NODES = frozenset({
    "batch_frames_ocr",
    "file_marker_detect",
    "document_assemble",
    "markdown_tag_parser",
    "ast_compiler_validator",
    "sandbox_ide",
})

NODE_FRIENDLY_LABELS: Dict[str, str] = {
    "markdown_file_change": "G1.1 Open File",
    "part_metadata_scan": "G1.2 Map Scan",
    "map_position_verify": "G1.3 Map Pos",
    "part_directory_structure": "G1.4 Dir Tree",
    "part_codescan_index": "G1.5 File Index",
    "init_end": "G2.1 Calibrate EOF",
    "reset_home": "G2.2 Flip Home",
    "frame_acquire": "G3.1 Image Capture",
    "part_gutter_align": "G3.2 Gutter Align",
    "part_wrap_align": "G3.3 Wrap Align",
    "arrow_down": "G3.4 Flip Page",
    "verification_trigger": "G3.5 0-Gap Gate",
    "batch_frames_ocr": "G4.1 OCR Scan",
    "local_ai_ocr": "G4.2 AI OCR",
    "frame_ocr": "G4.3 Verify Pos",
    "file_marker_detect": "G4.4 Verify File",
    "document_assemble": "G4.5 Stitch / Repro",
    "markdown_tag_parser": "G5.1 Parse VFS",
    "ast_compiler_validator": "G5.2 Verify AST",
    "sandbox_ide": "G5.3 Sandbox IDE",
    "troubleshoot_recovery": "R Recovery Detour",
}


monitor_config: Dict[str, Any] = {
    "enabled": True,
    "secondary_alerts_enabled": True,
    "secondary_status_updates_enabled": True,
    "secondary_device_model": "pixel_10",
    "secondary_device_serial": "",
    "primary_overlay_enabled": True,
    "auto_start_primary_overlay": True,
    "capture_delay_threshold_burst_s": 60.0,
    "capture_delay_threshold_coupled_s": 120.0,
    "dag_step_delay_threshold_s": 120.0,
    "alert_cooldown_s": 180.0,
    "live_status_min_interval_s": 12.0,
    "poll_interval_s": 3.0,
}

monitor_runtime: Dict[str, Any] = {
    "was_running": False,
    "run_started_mono": 0.0,
    "last_project_part_key": None,
    "last_capture_sig": None,
    "last_capture_advance_mono": 0.0,
    "last_process_sig": None,
    "last_process_advance_mono": 0.0,
    "last_alert_sent_mono": 0.0,
    "last_alert_sig": None,
    "alert_active": False,
    "active_stall_context": None,
    "last_stall_recovered_mono": 0.0,
    "last_resolution_summary": "",
    "last_resolution_at_iso": "",
    "last_resolution_until_mono": 0.0,
    "seen_trace_event_ids": set(),
    "trace_baseline_initialized": False,
    "last_status_push_sig": None,
    "last_status_push_mono": 0.0,
    "last_notified_part_key": None,
    "last_notified_bundle_complete": False,
    "last_overlay_payload_sig": None,
    "last_overlay_push_mono": 0.0,
    "primary_serial": None,
    "secondary_serial": None,
    "secondary_model": None,
    "secondary_connected": False,
    "last_evaluation": {},
    "alert_history": [],
}


def reset_monitor_runtime() -> None:
    """Resets in-memory monitor watermarks (used in tests or fresh restarts)."""
    monitor_runtime.update({
        "was_running": False,
        "run_started_mono": 0.0,
        "last_project_part_key": None,
        "last_capture_sig": None,
        "last_capture_advance_mono": 0.0,
        "last_process_sig": None,
        "last_process_advance_mono": 0.0,
        "last_alert_sent_mono": 0.0,
        "last_alert_sig": None,
        "alert_active": False,
        "active_stall_context": None,
        "last_stall_recovered_mono": 0.0,
        "last_resolution_summary": "",
        "last_resolution_at_iso": "",
        "last_resolution_until_mono": 0.0,
        "seen_trace_event_ids": set(),
        "trace_baseline_initialized": False,
        "last_status_push_sig": None,
        "last_status_push_mono": 0.0,
        "last_notified_part_key": None,
        "last_notified_bundle_complete": False,
        "last_overlay_payload_sig": None,
        "last_overlay_push_mono": 0.0,
        "last_evaluation": {},
        "alert_history": [],
    })


def _format_duration_short(seconds: float) -> str:
    sec = max(0, int(round(seconds)))
    if sec < 60:
        return f"{sec}s"
    mins, rem = divmod(sec, 60)
    if mins < 60:
        return f"{mins}m {rem}s" if rem else f"{mins}m"
    hrs, rem_m = divmod(mins, 60)
    return f"{hrs}h {rem_m}m" if rem_m else f"{hrs}h"


def _shorten_file_name(path_str: str) -> str:
    raw = str(path_str or "").strip()
    if not raw:
        return ""
    parts = raw.replace("\\", "/").split("/")
    return parts[-1] or raw


def _resolve_active_file_from_map(
    proj: Dict[str, Any],
    frontier_line: int,
    tel: Dict[str, Any],
    dag_nodes: Dict[str, Any],
) -> Tuple[str, str]:
    """Resolves (short_file_name, full_path) using live markers and `_map.md` codescan_index."""
    fmd = dag_nodes.get("file_marker_detect") or {}
    for candidate in (
        fmd.get("active_file_marker"),
        tel.get("active_file_marker"),
        tel.get("active_codescan_file"),
        (tel.get("capture_telemetry") or {}).get("active_codescan_file"),
    ):
        if isinstance(candidate, dict):
            full_p = str(candidate.get("path") or candidate.get("normalized_path") or "").strip()
            short_p = str(candidate.get("short_name") or "").strip() or _shorten_file_name(full_p)
            if short_p:
                return short_p, full_p or short_p

    # Fall back to `_map.md` codescan_index line span lookup
    cs_index = (
        tel.get("codescan_index")
        or state.orchestration_state.get("codescan_index")
        or proj.get("codescan_index")
        or []
    )
    if isinstance(cs_index, list) and cs_index and frontier_line > 0:
        for entry in cs_index:
            if not isinstance(entry, dict):
                continue
            s_ln = int(entry.get("start_line") or entry.get("expected_start_line") or 0)
            e_ln = int(entry.get("end_line") or entry.get("expected_end_line") or 0)
            if s_ln > 0 and (e_ln <= 0 or e_ln >= s_ln) and s_ln <= frontier_line <= (e_ln or s_ln + 100000):
                full_p = str(entry.get("path") or entry.get("file_path") or "").strip()
                short_p = str(entry.get("short_name") or "").strip() or _shorten_file_name(full_p)
                if short_p:
                    return short_p, full_p or short_p
        # If past last declared file start, pick the nearest preceding file
        nearest_entry = None
        for entry in cs_index:
            if not isinstance(entry, dict):
                continue
            s_ln = int(entry.get("start_line") or entry.get("expected_start_line") or 0)
            if 0 < s_ln <= frontier_line:
                nearest_entry = entry
        if nearest_entry:
            full_p = str(nearest_entry.get("path") or nearest_entry.get("file_path") or "").strip()
            short_p = str(nearest_entry.get("short_name") or "").strip() or _shorten_file_name(full_p)
            if short_p:
                return short_p, full_p or short_p

    part_fn = str(proj.get("part_file_name") or proj.get("name") or "").strip()
    return _shorten_file_name(part_fn), part_fn


def _extract_root_cause_details(
    diag: Dict[str, Any],
    dag_nodes: Dict[str, Any],
    active_group_stage: str,
) -> str:
    """Extracts the most informative live root-cause description shown in the Small-Fling Web UI."""
    # 1. Active troubleshoot_recovery node reason
    tr_node = dag_nodes.get("troubleshoot_recovery") or {}
    if tr_node.get("is_active") or tr_node.get("status") == "active":
        tr_reason = str(tr_node.get("last_error") or tr_node.get("reason") or tr_node.get("action") or "").strip()
        if tr_reason:
            return tr_reason[:160]

    # 2. Loop diagnosis halt_reason or root_cause_category
    halt_reason = str(diag.get("halt_reason") or "").strip()
    root_cat = str(diag.get("root_cause_category") or "").strip()
    if halt_reason and root_cat not in ("", "none"):
        return halt_reason[:160]

    # 3. Recent diagnostic trace issue event
    trace = state.project_diagnostics_trace or {}
    logs = trace.get("stop_and_restart_log") or []
    if logs:
        for ev in reversed(logs[-6:]):
            etype = str(ev.get("event_type") or "")
            if etype in ("LOOP_AUTO_RECOVERY_STARTED", "MINI_MODAL_DETECTED", "MINI_MODAL_WARNING", "NODE_ERROR", "LOOP_STOPPED"):
                rsn = str(ev.get("reason") or "").strip()
                if rsn:
                    return rsn[:160]
            if etype in ("LOOP_AUTO_RECOVERED", "MINI_MODAL_RESOLVED", "LOOP_RESTARTED"):
                break

    # 4. Active group stage (e.g., G4.5b reconciling or G1.1 switching markdown file)
    if active_group_stage:
        return active_group_stage[:140]

    return halt_reason[:160] if halt_reason else ""


def _latest_trace_resolution_after(since_iso: str = "") -> Optional[Dict[str, Any]]:
    """Finds the most recent resolution/recovery trace event for enriching stall-cleared notifications."""
    trace = state.project_diagnostics_trace or {}
    logs = trace.get("stop_and_restart_log") or []
    for ev in reversed(logs[-12:]):
        etype = str(ev.get("event_type") or "")
        if etype in ("LOOP_AUTO_RECOVERED", "MINI_MODAL_RESOLVED", "LOOP_RESTARTED"):
            ev_iso = str(ev.get("timestamp_iso") or "")
            if not since_iso or not ev_iso or ev_iso >= since_iso:
                return ev
    return None


def _get_rescan_progress_dict() -> Dict[str, Any]:
    prog = getattr(state, "sequential_rescan_progress", None)
    if isinstance(prog, dict) and prog:
        return prog
    legacy = getattr(state, "sequential_rescan_status", None)
    return legacy if isinstance(legacy, dict) else {}


def _is_pipeline_running_flags() -> Tuple[bool, bool, bool, bool]:
    cap_running = bool(getattr(state, "capture_loop_running", False))
    rescan_running = bool(
        getattr(state, "is_sequential_rescan_running", False)
        or _get_rescan_progress_dict().get("is_running", False)
    )
    p0_running = False
    auto_running = False
    try:
        from routers import dag_helpers as dh
        p0_running = bool(dh.is_p0_group_running())
        auto_running = bool(dh.is_full_pipeline_running())
    except Exception:
        pass
    return cap_running, auto_running, p0_running, rescan_running


def evaluate_data_driven_progress(now_mono: Optional[float] = None) -> Dict[str, Any]:
    """
    Evaluates live capture and DAG advancement against `_map.md` expectations.
    Tracks BOTH:
      1. Image capture advancement (`image_capture_stalled`)
      2. Overall data-driven DAG process advancement (`process_stalled`)
    """
    t_mono = time.monotonic() if now_mono is None else float(now_mono)
    diag = state.get_loop_diagnosis()
    proj = db.get_active_project() or {}
    tel = state.latest_telemetry or {}
    dag = state.dag_state or {}
    dag_nodes = dag.get("nodes") or {}
    dag_groups = dag.get("groups") or {}

    cap_running, auto_running, p0_running, rescan_running = _is_pipeline_running_flags()

    active_node_id = dag.get("current_active_node")
    if not active_node_id:
        for nid, n_obj in dag_nodes.items():
            if isinstance(n_obj, dict) and (n_obj.get("is_active") or n_obj.get("status") == "active"):
                active_node_id = nid
                break

    active_group_id = ""
    active_group_stage = ""
    active_group_percent = 0
    for gid in ("part_ocr_reproduction", "part_capture_alignment", "bundle_map_acquisition", "part_initialization", "post_capture_analyzer"):
        g_obj = dag_groups.get(gid) or {}
        if g_obj.get("status") in ("active", "running"):
            active_group_id = gid
            prog = g_obj.get("progress") or {}
            active_group_stage = str(prog.get("stage") or "")
            active_group_percent = int(prog.get("percent") or 0)
            break

    is_running = bool(cap_running or auto_running or p0_running or rescan_running or active_node_id)

    pid = str(proj.get("id") or state.get_current_project_id() or "")
    mp = state.multipart_bundle_state or {}
    part_hdr = tel.get("part_header_metadata") or state.orchestration_state.get("part_header_metadata") or {}
    project_name = str(
        proj.get("bundle_name")
        or part_hdr.get("bundle_name")
        or mp.get("bundle_name")
        or proj.get("name")
        or "Small-Fling"
    ).strip()
    part_number = int(proj.get("part_number") or part_hdr.get("part_number") or mp.get("current_part") or 1)
    total_parts = int(proj.get("total_parts") or part_hdr.get("total_parts") or mp.get("total_parts") or 1)
    part_file_name = str(proj.get("part_file_name") or part_hdr.get("file_name") or proj.get("name") or "").strip()
    part_label = f"Part {part_number}/{total_parts}" if total_parts > 1 else f"Part {part_number}"

    frontier_line = int(diag.get("frontier_line") or 0)
    current_top_line = int(tel.get("current_top_line") or 0)
    current_bottom_line = int(tel.get("current_bottom_line") or frontier_line or 0)
    current_page = int(tel.get("current_page") or diag.get("captured_frames_count") or 0)
    captured_frames_count = int(diag.get("captured_frames_count") or len(state.captured_frames))
    verified_lines_count = int(diag.get("verified_lines_count") or len(state.document_lines))
    last_frame_id = str(diag.get("last_frame_id") or "")
    sec_since_last_frame = diag.get("seconds_since_last_frame")

    # `_map.md` data-driven expectations
    map_expected_lines = int(
        part_hdr.get("expected_markdown_lines")
        or proj.get("declared_part_lines")
        or proj.get("target_total_lines")
        or diag.get("target_total_lines")
        or 0
    )
    cs_index = (
        tel.get("codescan_index")
        or state.orchestration_state.get("codescan_index")
        or proj.get("codescan_index")
        or []
    )
    map_expected_files = int(
        (dag_nodes.get("file_marker_detect") or {}).get("files_in_part")
        or (tel.get("current_scan_page") or {}).get("files_in_part")
        or (len(cs_index) if isinstance(cs_index, list) else 0)
        or 0
    )
    viewport_lines = max(18, int(state.orchestration_state.get("viewport_lines") or 22))
    map_expected_frames = int(math.ceil(map_expected_lines / float(viewport_lines))) if map_expected_lines > 0 else 0
    completion_pct = float(diag.get("completion_percent") or 0.0)

    active_file_short, active_file_path = _resolve_active_file_from_map(proj, frontier_line or current_bottom_line, tel, dag_nodes)
    active_node_label = NODE_FRIENDLY_LABELS.get(str(active_node_id or ""), str(active_node_id or "Standby"))

    g3_cfg = (dag_groups.get("part_capture_alignment") or {}).get("config") or {}
    exec_mode = str(g3_cfg.get("execution_mode") or "decoupled_burst")
    capture_threshold_s = float(
        monitor_config["capture_delay_threshold_burst_s"]
        if exec_mode == "decoupled_burst"
        else monitor_config["capture_delay_threshold_coupled_s"]
    )
    dag_step_threshold_s = float(monitor_config.get("dag_step_delay_threshold_s", 120.0) or 120.0)

    rescan_prog = _get_rescan_progress_dict()
    rescan_idx = int(rescan_prog.get("current_index") or 0)
    rescan_ocr_done = int(rescan_prog.get("ocr_scanned_count") or 0)
    bfo_frames_done = int((dag_nodes.get("batch_frames_ocr") or {}).get("frames_processed") or 0)
    rescan_last_pm = rescan_prog.get("last_progress_mono")
    capture_sig = (pid, captured_frames_count, last_frame_id, frontier_line)
    process_sig = (
        pid,
        part_number,
        str(active_node_id or ""),
        active_group_id,
        active_group_stage,
        active_group_percent,
        captured_frames_count,
        verified_lines_count,
        rescan_idx,
        rescan_ocr_done,
        bfo_frames_done,
        frontier_line,
    )

    project_part_key = (pid, part_number)
    part_switched = bool(
        is_running
        and monitor_runtime["was_running"]
        and monitor_runtime.get("last_project_part_key") is not None
        and monitor_runtime.get("last_project_part_key") != project_part_key
    )

    if is_running and (not monitor_runtime["was_running"] or part_switched):
        # Fresh run/resume OR transition to a new part in the bundle: reset watermarks cleanly
        # so prior idle/overnight timestamps from another part never trigger false stalls.
        monitor_runtime["was_running"] = True
        monitor_runtime["run_started_mono"] = t_mono
        monitor_runtime["last_project_part_key"] = project_part_key
        monitor_runtime["last_capture_sig"] = capture_sig
        monitor_runtime["last_capture_advance_mono"] = t_mono
        monitor_runtime["last_process_sig"] = process_sig
        monitor_runtime["last_process_advance_mono"] = t_mono
    elif not is_running:
        monitor_runtime["was_running"] = False
        monitor_runtime["last_project_part_key"] = project_part_key
        monitor_runtime["last_capture_sig"] = capture_sig
        monitor_runtime["last_process_sig"] = process_sig
    else:
        monitor_runtime["last_project_part_key"] = project_part_key
        if capture_sig != monitor_runtime["last_capture_sig"]:
            monitor_runtime["last_capture_sig"] = capture_sig
            monitor_runtime["last_capture_advance_mono"] = t_mono
        if process_sig != monitor_runtime["last_process_sig"]:
            monitor_runtime["last_process_sig"] = process_sig
            monitor_runtime["last_process_advance_mono"] = t_mono
        elif (
            rescan_running
            and isinstance(rescan_last_pm, (int, float))
            and float(rescan_last_pm) > float(monitor_runtime["last_process_advance_mono"] or 0.0)
            and float(rescan_last_pm) <= t_mono
        ):
            monitor_runtime["last_process_advance_mono"] = float(rescan_last_pm)

    capture_idle_s = max(0.0, t_mono - float(monitor_runtime["last_capture_advance_mono"] or t_mono)) if is_running else 0.0
    process_idle_s = max(0.0, t_mono - float(monitor_runtime["last_process_advance_mono"] or t_mono)) if is_running else 0.0
    run_elapsed_s = max(0.0, t_mono - float(monitor_runtime["run_started_mono"] or t_mono)) if is_running else 0.0

    # Also incorporate persisted diagnosis stall age when backend was already mid-stall,
    # bounded by run_elapsed_s during the initial part-switch/resume grace window so stale
    # historical timestamps from a prior session never fire spurious multi-hour alerts.
    diag_stalled = bool(diag.get("is_stalled"))
    raw_diag_stall_s = float(diag.get("stall_seconds") or 0.0)
    diag_stall_s = (
        raw_diag_stall_s
        if (diag_stalled and run_elapsed_s >= dag_step_threshold_s)
        else (min(raw_diag_stall_s, run_elapsed_s) if diag_stalled else 0.0)
    )

    # Determine whether image capture is currently expected to be advancing toward `_map.md` line count
    in_post_capture_phase = bool(
        rescan_running
        or active_group_id in ("part_ocr_reproduction", "post_capture_analyzer", "bundle_map_acquisition")
        or (active_node_id in POST_CAPTURE_NODES)
    )
    capture_expected_now = bool(
        is_running
        and cap_running
        and not in_post_capture_phase
        and (map_expected_lines <= 0 or frontier_line < max(1, map_expected_lines - 3))
    )

    # Effective capture stall check (respects `_map.md` target lines + execution mode cadence;
    # suppressed cleanly in post-capture phases like G4 OCR where no new screenshots are expected!)
    eff_capture_delay_s = capture_idle_s if capture_expected_now else 0.0
    if capture_expected_now and sec_since_last_frame is not None and run_elapsed_s >= capture_threshold_s:
        eff_capture_delay_s = max(capture_idle_s, min(float(sec_since_last_frame), run_elapsed_s))
    image_capture_stalled = bool(capture_expected_now and eff_capture_delay_s >= capture_threshold_s)

    # Effective data-driven DAG process stall check (tracks G1..G5 node/stage advancement vs `_map.md`)
    eff_process_delay_s = max(process_idle_s, diag_stall_s)
    process_stalled = bool(
        is_running
        and (
            process_idle_s >= dag_step_threshold_s
            or (diag_stalled and diag_stall_s >= dag_step_threshold_s)
        )
    )

    stall_detected = bool(is_running and (image_capture_stalled or process_stalled))
    if image_capture_stalled and process_stalled:
        stall_source = "both"
    elif image_capture_stalled:
        stall_source = "image_capture"
    elif process_stalled:
        stall_source = "data_driven_process"
    else:
        stall_source = "none"

    delay_seconds = round(
        max(
            eff_capture_delay_s if image_capture_stalled else 0.0,
            eff_process_delay_s if process_stalled else 0.0,
        ),
        1,
    )

    map_summary = (
        f"_map.md: {part_label} · {map_expected_lines:,}L"
        + (f" · {map_expected_files} file{'s' if map_expected_files != 1 else ''}" if map_expected_files > 0 else "")
    )

    root_cause = _extract_root_cause_details(diag, dag_nodes, active_group_stage) if stall_detected else ""
    stall_reason = ""
    if stall_detected:
        dur_str = _format_duration_short(delay_seconds)
        if stall_source == "both":
            stall_reason = (
                f"Capture & DAG process stalled ({dur_str}) on {active_node_label} — "
                f"{project_name} {part_label} Ln {frontier_line:,}/{map_expected_lines:,}"
            )
        elif stall_source == "image_capture":
            stall_reason = (
                f"Image capture stalled ({dur_str} since Pg {current_page}) — "
                f"{project_name} {part_label} at Ln {frontier_line:,}/{map_expected_lines:,}"
            )
        else:
            stage_note = f" ({active_group_stage[:60]})" if active_group_stage else ""
            stall_reason = (
                f"Data-driven step stalled ({dur_str}) on {active_node_label}{stage_note} — "
                f"{project_name} {part_label} Ln {frontier_line:,}/{map_expected_lines:,}"
            )
        if root_cause and root_cause.lower() not in stall_reason.lower():
            stall_reason = f"{stall_reason} · Cause: {root_cause[:90]}"

    bundle_completed = bool(
        mp.get("bundle_completed")
        or (dag_groups.get("part_ocr_reproduction") or {}).get("bundle_completed")
    )
    active_res_banner = (
        str(monitor_runtime.get("last_resolution_summary") or "")
        if (not stall_detected and t_mono < float(monitor_runtime.get("last_resolution_until_mono") or 0.0))
        else ""
    )

    status_str = (
        "STALLED"
        if stall_detected
        else ("RUNNING" if is_running else ("COMPLETED" if (diag.get("is_complete") or bundle_completed) else str(diag.get("status") or "IDLE")))
    )

    line_label = (
        f"Ln {current_top_line:,}–{current_bottom_line:,} / {map_expected_lines:,}"
        if (current_top_line > 0 and current_bottom_line >= current_top_line and map_expected_lines > 0)
        else (
            f"Ln {frontier_line:,} / {map_expected_lines:,}"
            if map_expected_lines > 0
            else f"Ln {frontier_line:,}"
        )
    )

    evaluation = {
        "evaluated_at_iso": datetime.now().isoformat(),
        "is_running": is_running,
        "status": status_str,
        "project_id": pid,
        "project_name": project_name,
        "part_number": part_number,
        "total_parts": total_parts,
        "part_label": part_label,
        "part_file_name": part_file_name,
        "active_file_name": active_file_short or part_file_name,
        "active_file_path": active_file_path or part_file_name,
        "current_page": current_page,
        "current_top_line": current_top_line,
        "current_bottom_line": current_bottom_line,
        "frontier_line": frontier_line,
        "target_total_lines": map_expected_lines,
        "line_label": line_label,
        "completion_percent": completion_pct,
        "captured_frames_count": captured_frames_count,
        "verified_lines_count": verified_lines_count,
        "active_node_id": active_node_id,
        "active_node_label": active_node_label,
        "active_group_id": active_group_id,
        "active_group_stage": active_group_stage,
        "active_group_percent": active_group_percent,
        "execution_mode": exec_mode,
        "map_expected_lines": map_expected_lines,
        "map_expected_files": map_expected_files,
        "map_expected_frames": map_expected_frames,
        "map_summary": map_summary,
        "capture_expected_now": capture_expected_now,
        "capture_idle_seconds": round(eff_capture_delay_s, 1),
        "process_idle_seconds": round(eff_process_delay_s, 1),
        "capture_threshold_seconds": capture_threshold_s,
        "dag_step_threshold_seconds": dag_step_threshold_s,
        "image_capture_stalled": image_capture_stalled,
        "process_stalled": process_stalled,
        "stall_detected": stall_detected,
        "stall_source": stall_source,
        "delay_seconds": delay_seconds,
        "root_cause": root_cause,
        "stall_reason": stall_reason,
        "bundle_completed": bundle_completed,
        "resolution_banner": active_res_banner,
        "last_resolution_summary": str(monitor_runtime.get("last_resolution_summary") or ""),
        "last_resolution_at_iso": str(monitor_runtime.get("last_resolution_at_iso") or ""),
        "should_alert_secondary": stall_detected,
    }
    monitor_runtime["last_evaluation"] = evaluation
    return evaluation


def _device_matches_model(dev: Dict[str, Any], model_pref: str) -> bool:
    blob = " ".join(
        str(dev.get(k) or "") for k in ("serial", "model", "displayName", "raw", "product", "device")
    ).lower()
    keys = PIXEL_10_KEYS if "10" in str(model_pref).lower() else PIXEL_8_KEYS
    return any(k in blob for k in keys)


async def resolve_primary_and_secondary_devices() -> Tuple[Optional[str], Optional[Dict[str, Any]]]:
    """
    Resolves:
      - primary_serial: active capture phone (typically Pixel 8)
      - secondary_device: connected secondary alert device (typically Pixel 10),
        discovered independently of `adb.disabled_devices` (read-only alert broadcasts only).
    """
    primary_serial = await adb.get_active_adb_serial()
    devs_res = await adb.list_adb_devices()
    devices = list((devs_res or {}).get("devices") or [])

    primary_is_p8 = bool(
        primary_serial
        and (
            any(k in primary_serial.lower() for k in PIXEL_8_KEYS)
            or "8" in str(getattr(adb, "current_device_model", "")).lower()
        )
    )
    pref_model = str(monitor_config.get("secondary_device_model") or "pixel_10").strip().lower()
    explicit_sec = str(monitor_config.get("secondary_device_serial") or "").strip()

    secondary_dev: Optional[Dict[str, Any]] = None
    if explicit_sec:
        secondary_dev = next((d for d in devices if d.get("serial") == explicit_sec), None)

    if not secondary_dev:
        for d in devices:
            ser = str(d.get("serial") or "")
            if not ser or ser == primary_serial:
                continue
            # Never pick an alternate transport (IP vs mDNS) of the primary Pixel 8
            if primary_is_p8 and _device_matches_model(d, "pixel_8") and not _device_matches_model(d, "pixel_10"):
                continue
            if _device_matches_model(d, pref_model):
                secondary_dev = d
                break

    monitor_runtime["primary_serial"] = primary_serial
    monitor_runtime["secondary_serial"] = secondary_dev.get("serial") if secondary_dev else None
    monitor_runtime["secondary_model"] = (
        (secondary_dev.get("displayName") or secondary_dev.get("model") or pref_model)
        if secondary_dev
        else None
    )
    monitor_runtime["secondary_connected"] = bool(secondary_dev)
    return primary_serial, secondary_dev


def build_broadcast_command(action: str, extras: Dict[str, Any]) -> str:
    parts = [
        "am",
        "broadcast",
        "-n",
        MATRIX_CAPTURE_RECEIVER,
        "-a",
        action,
        "-f",
        BROADCAST_WAKE_FLAGS,
    ]
    for key, val in extras.items():
        if val is None:
            continue
        if isinstance(val, bool):
            parts.extend(["--ez", str(key), "true" if val else "false"])
        elif isinstance(val, int):
            parts.extend(["--ei", str(key), str(val)])
        else:
            parts.extend(["--es", str(key), shlex.quote(str(val))])
    return " ".join(parts)


async def push_overlay_status_to_primary(
    evaluation: Dict[str, Any],
    primary_serial: Optional[str] = None,
    *,
    force: bool = False,
) -> Dict[str, Any]:
    """
    Pushes current project, part, file, scanning line, active DAG node, and stall/flash-red state
    to the Matrix Capture overlay on the primary phone (Pixel 8 Display #0).
    """
    if not monitor_config.get("primary_overlay_enabled", True):
        return {"status": "skipped", "reason": "primary_overlay_disabled"}

    ser = primary_serial or monitor_runtime.get("primary_serial") or await adb.get_active_adb_serial()
    if not ser or "mock" in str(ser).lower():
        return {"status": "skipped", "reason": "no_primary_device"}

    is_running = bool(evaluation.get("is_running"))
    is_stalled = bool(evaluation.get("stall_detected"))
    res_banner = str(evaluation.get("resolution_banner") or "")
    payload_sig = (
        ser,
        evaluation.get("project_name"),
        evaluation.get("part_label"),
        evaluation.get("active_file_name"),
        evaluation.get("line_label"),
        evaluation.get("current_page"),
        evaluation.get("active_node_label"),
        evaluation.get("status"),
        is_stalled,
        evaluation.get("stall_source"),
        res_banner,
        int(evaluation.get("delay_seconds") or 0) // 5,  # Refresh delay counter every 5s when stalled
    )

    now_m = time.monotonic()
    last_push = float(monitor_runtime.get("last_overlay_push_mono") or 0.0)
    if not force:
        if not is_running and not is_stalled and not res_banner and monitor_runtime.get("last_overlay_payload_sig") is None:
            return {"status": "skipped", "reason": "idle_no_initial_push"}
        if payload_sig == monitor_runtime.get("last_overlay_payload_sig") and (now_m - last_push) < 12.0:
            return {"status": "skipped", "reason": "unchanged"}
        if (now_m - last_push) < 1.5 and not is_stalled and not res_banner:
            return {"status": "skipped", "reason": "throttled"}

    extras = {
        "project_name": str(evaluation.get("project_name") or "Small-Fling")[:80],
        "part_label": str(evaluation.get("part_label") or "Part 1")[:32],
        "part_file_name": str(evaluation.get("part_file_name") or "")[:96],
        "file_name": str(evaluation.get("active_file_name") or "")[:96],
        "line_label": str(evaluation.get("line_label") or "Ready")[:48],
        "current_page": int(evaluation.get("current_page") or 0),
        "current_top_line": int(evaluation.get("current_top_line") or 0),
        "current_bottom_line": int(evaluation.get("current_bottom_line") or 0),
        "frontier_line": int(evaluation.get("frontier_line") or 0),
        "target_total_lines": int(evaluation.get("target_total_lines") or 0),
        "completion_pct": int(round(float(evaluation.get("completion_percent") or 0.0))),
        "dag_node": str(evaluation.get("active_node_label") or "Standby")[:48],
        "status": str(evaluation.get("status") or "IDLE")[:24],
        "is_running": is_running,
        "is_stalled": is_stalled,
        "flash_red": is_stalled,
        "stall_source": str(evaluation.get("stall_source") or "none")[:32],
        "stall_reason": str(evaluation.get("stall_reason") or "")[:180],
        "root_cause": str(evaluation.get("root_cause") or "")[:160],
        "resolution_banner": res_banner[:140],
        "delay_seconds": int(round(float(evaluation.get("delay_seconds") or 0.0))),
        "map_summary": str(evaluation.get("map_summary") or "")[:96],
        "auto_start": bool(monitor_config.get("auto_start_primary_overlay", True) and (is_running or is_stalled)),
    }
    cmd = build_broadcast_command(ACTION_UPDATE_OVERLAY_STATUS, extras)
    res = await adb.run_adb_shell(cmd, ser, timeout=4.0)
    ok = res.get("status") == "ok"
    if ok:
        monitor_runtime["last_overlay_payload_sig"] = payload_sig
        monitor_runtime["last_overlay_push_mono"] = now_m
    return {"status": "ok" if ok else "error", "serial": ser, "adb_result": res}


async def send_stall_alert_to_secondary(
    evaluation: Dict[str, Any],
    secondary_serial: Optional[str] = None,
    *,
    force: bool = False,
    custom_message: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Sends a high-priority Matrix Capture stall alert broadcast to the secondary Android device
    (Pixel 10). Strictly gated on data-driven stall detection unless `force=True` (manual test).
    """
    if not force:
        if not monitor_config.get("secondary_alerts_enabled", True):
            return {"status": "skipped", "reason": "secondary_alerts_disabled"}
        if not evaluation.get("should_alert_secondary"):
            return {"status": "skipped", "reason": "no_data_driven_stall_detected"}

    ser = secondary_serial or monitor_runtime.get("secondary_serial")
    if not ser:
        _, sec_dev = await resolve_primary_and_secondary_devices()
        ser = sec_dev.get("serial") if sec_dev else None
    if not ser:
        return {"status": "error", "reason": "secondary_device_not_connected"}

    now_m = time.monotonic()
    cooldown_s = float(monitor_config.get("alert_cooldown_s", 180.0) or 180.0)
    alert_sig = (
        evaluation.get("project_id"),
        evaluation.get("part_number"),
        evaluation.get("active_node_id"),
        evaluation.get("stall_source"),
        evaluation.get("frontier_line"),
    )
    if not force:
        if (
            monitor_runtime.get("last_alert_sig") == alert_sig
            and (now_m - float(monitor_runtime.get("last_alert_sent_mono") or 0.0)) < cooldown_s
        ):
            return {"status": "skipped", "reason": "cooldown_active"}

    stall_src = str(evaluation.get("stall_source") or ("manual_test" if force else "data_driven_process"))
    delay_s = int(round(float(evaluation.get("delay_seconds") or 0.0)))
    title = (
        f"Small-Fling Stall Alert ({evaluation.get('part_label') or 'Active'})"
        if not force
        else "Small-Fling Test Alert (Matrix Capture)"
    )
    body = custom_message or evaluation.get("stall_reason") or (
        f"Data-driven capture check on {evaluation.get('project_name')} {evaluation.get('part_label')} "
        f"({evaluation.get('active_file_name')} · {evaluation.get('line_label')})"
    )

    extras = {
        "title": title[:96],
        "message": body[:220],
        "root_cause": str(evaluation.get("root_cause") or "")[:180],
        "stage": str(evaluation.get("active_group_stage") or "")[:120],
        "project_name": str(evaluation.get("project_name") or "Small-Fling")[:80],
        "part_label": str(evaluation.get("part_label") or "Part 1")[:32],
        "file_name": str(evaluation.get("active_file_name") or "")[:96],
        "line_label": str(evaluation.get("line_label") or "")[:48],
        "dag_node": str(evaluation.get("active_node_label") or "")[:48],
        "stall_source": stall_src[:32],
        "delay_seconds": delay_s,
        "completion_pct": int(round(float(evaluation.get("completion_percent") or 0.0))),
        "map_summary": str(evaluation.get("map_summary") or "")[:96],
        "severity": "error",
        "is_test": bool(force),
    }
    cmd = build_broadcast_command(ACTION_PIPELINE_STALL_ALERT, extras)
    res = await adb.run_adb_shell(cmd, ser, timeout=5.0)
    ok = res.get("status") == "ok"

    record = {
        "timestamp_iso": datetime.now().isoformat(),
        "event_kind": "stall",
        "secondary_serial": ser,
        "secondary_model": monitor_runtime.get("secondary_model") or monitor_config.get("secondary_device_model"),
        "title": title,
        "message": body,
        "root_cause": str(evaluation.get("root_cause") or ""),
        "stall_source": stall_src,
        "delay_seconds": delay_s,
        "is_test": bool(force),
        "delivered": ok,
    }
    hist = monitor_runtime.setdefault("alert_history", [])
    hist.append(record)
    if len(hist) > 40:
        del hist[:-40]

    if ok and not force:
        monitor_runtime["last_alert_sent_mono"] = now_m
        monitor_runtime["last_alert_sig"] = alert_sig
        monitor_runtime["alert_active"] = True
        if not monitor_runtime.get("active_stall_context"):
            monitor_runtime["active_stall_context"] = {
                "started_mono": now_m - float(delay_s),
                "alerted_mono": now_m,
                "started_iso": datetime.now().isoformat(),
                "stall_source": stall_src,
                "stall_reason": body,
                "root_cause": str(evaluation.get("root_cause") or body),
                "stalled_node": str(evaluation.get("active_node_label") or ""),
                "stalled_part_label": str(evaluation.get("part_label") or ""),
                "stalled_line": int(evaluation.get("frontier_line") or 0),
                "stalled_file": str(evaluation.get("active_file_name") or ""),
            }
        try:
            await state.ws_manager.broadcast({
                "type": "pipeline_stall_alert",
                "alert": record,
                "evaluation": evaluation,
            })
        except Exception:
            pass

    return {"status": "ok" if ok else "error", "alert": record, "adb_result": res}


async def send_recovery_clear_to_secondary(
    evaluation: Dict[str, Any],
    secondary_serial: Optional[str] = None,
    *,
    resolution_summary: Optional[str] = None,
    original_root_cause: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Clears the red stall alarm on Pixel 10 AND posts an emerald-green 'Stall Resolved'
    notification detailing what root cause cleared, how it recovered, downtime duration,
    and current live pipeline status (plus updates the live progress card).
    """
    ser = secondary_serial or monitor_runtime.get("secondary_serial")
    stall_ctx = dict(monitor_runtime.get("active_stall_context") or {})
    now_m = time.monotonic()

    monitor_runtime["alert_active"] = False
    monitor_runtime["last_alert_sig"] = None
    monitor_runtime["active_stall_context"] = None
    monitor_runtime["last_stall_recovered_mono"] = now_m

    downtime_s = int(
        round(max(0.0, now_m - float(stall_ctx.get("started_mono") or now_m)))
    ) if stall_ctx.get("started_mono") else 0
    dur_str = _format_duration_short(downtime_s) if downtime_s > 0 else ""

    trace_res = _latest_trace_resolution_after(str(stall_ctx.get("started_iso") or ""))
    resolved_cause = str(
        original_root_cause
        or stall_ctx.get("root_cause")
        or stall_ctx.get("stall_reason")
        or (trace_res.get("reason") if isinstance(trace_res, dict) else "")
        or "Previous advancement stall"
    ).strip()

    if resolution_summary:
        res_summary = str(resolution_summary).strip()
    elif isinstance(trace_res, dict) and (trace_res.get("recovery_action") or trace_res.get("reason")):
        act = str(trace_res.get("recovery_action") or "").strip()
        rsn = str(trace_res.get("reason") or "").strip()
        res_summary = f"{act} ({rsn})" if (act and rsn and act.lower() not in rsn.lower()) else (act or rsn)
    elif evaluation.get("status") == "COMPLETED":
        res_summary = f"Completed {evaluation.get('part_label') or 'part'} ({evaluation.get('line_label') or '100%'})"
    else:
        res_summary = (
            f"Process advancing on {evaluation.get('active_node_label') or 'pipeline'} · "
            f"{evaluation.get('line_label') or ''}".strip(" ·")
        )

    part_lbl = str(evaluation.get("part_label") or stall_ctx.get("stalled_part_label") or "Active")
    title = (
        f"Stall Resolved — Completed ({part_lbl})"
        if evaluation.get("status") == "COMPLETED"
        else f"Stall Resolved — Resuming ({part_lbl})"
    )
    msg = f"{res_summary}" + (f" (stalled {dur_str})" if dur_str else "")

    monitor_runtime["last_resolution_summary"] = res_summary[:140]
    monitor_runtime["last_resolution_at_iso"] = datetime.now().isoformat()
    monitor_runtime["last_resolution_until_mono"] = now_m + 20.0

    notify_user = bool(monitor_config.get("secondary_status_updates_enabled", True))
    if not ser:
        return {"status": "skipped", "reason": "no_secondary_device", "resolution_summary": res_summary}

    extras = {
        "title": title[:96],
        "message": msg[:220],
        "original_root_cause": resolved_cause[:180],
        "resolution_summary": res_summary[:180],
        "downtime_seconds": downtime_s,
        "project_name": str(evaluation.get("project_name") or "Small-Fling")[:80],
        "part_label": part_lbl[:32],
        "file_name": str(evaluation.get("active_file_name") or "")[:96],
        "line_label": str(evaluation.get("line_label") or "")[:48],
        "dag_node": str(evaluation.get("active_node_label") or "Running")[:48],
        "stage": str(evaluation.get("active_group_stage") or "")[:120],
        "status": str(evaluation.get("status") or "RUNNING")[:24],
        "completion_pct": int(round(float(evaluation.get("completion_percent") or 0.0))),
        "is_running": bool(evaluation.get("is_running")),
        "map_summary": str(evaluation.get("map_summary") or "")[:96],
        "notify_user": notify_user,
    }
    cmd = build_broadcast_command(ACTION_PIPELINE_RECOVERED, extras)
    res = await adb.run_adb_shell(cmd, ser, timeout=4.0)
    ok = res.get("status") == "ok"

    record = {
        "timestamp_iso": datetime.now().isoformat(),
        "event_kind": "recovered",
        "secondary_serial": ser,
        "secondary_model": monitor_runtime.get("secondary_model") or monitor_config.get("secondary_device_model"),
        "title": title,
        "message": msg,
        "root_cause": resolved_cause,
        "resolution_summary": res_summary,
        "downtime_seconds": downtime_s,
        "is_test": False,
        "delivered": ok,
    }
    hist = monitor_runtime.setdefault("alert_history", [])
    hist.append(record)
    if len(hist) > 40:
        del hist[:-40]

    try:
        await state.ws_manager.broadcast({
            "type": "pipeline_stall_recovered",
            "event": record,
            "evaluation": evaluation,
        })
    except Exception:
        pass

    return {"status": "ok" if ok else "error", "serial": ser, "event": record, "adb_result": res}


async def send_status_update_to_secondary(
    evaluation: Dict[str, Any],
    secondary_serial: Optional[str] = None,
    *,
    event_kind: str = "progress",
    title: str = "",
    message: str = "",
    issue_detail: str = "",
    resolution_detail: str = "",
    alert_user: bool = False,
    force: bool = False,
) -> Dict[str, Any]:
    """
    Sends an issue-resolution, milestone, or live process status update broadcast to Pixel 10.
    - When `alert_user=True`, Pixel 10 posts a resolution/milestone notification on CHANNEL_ID_STATUS
      AND refreshes the ongoing progress card.
    - When `alert_user=False`, Pixel 10 quietly updates only the live progress card (no sound/buzz).
    """
    if not force and not monitor_config.get("secondary_status_updates_enabled", True):
        return {"status": "skipped", "reason": "secondary_status_updates_disabled"}

    ser = secondary_serial or monitor_runtime.get("secondary_serial")
    if not ser:
        _, sec_dev = await resolve_primary_and_secondary_devices()
        ser = sec_dev.get("serial") if sec_dev else None
    if not ser:
        return {"status": "skipped", "reason": "secondary_device_not_connected"}

    part_lbl = str(evaluation.get("part_label") or "Part 1")
    proj_name = str(evaluation.get("project_name") or "Small-Fling")
    pct = int(round(float(evaluation.get("completion_percent") or 0.0)))
    dag_node = str(evaluation.get("active_node_label") or "Standby")
    active_file = str(evaluation.get("active_file_name") or "")
    line_lbl = str(evaluation.get("line_label") or "")

    eff_title = title or f"{proj_name} · {part_lbl} ({pct}%)"
    eff_msg = message or f"{dag_node} · {active_file} · {line_lbl}".strip(" ·")

    extras = {
        "event_kind": str(event_kind or "progress")[:32],
        "alert_user": bool(alert_user),
        "title": eff_title[:96],
        "message": eff_msg[:220],
        "issue_detail": str(issue_detail or "")[:180],
        "resolution_detail": str(resolution_detail or "")[:180],
        "project_name": proj_name[:80],
        "part_label": part_lbl[:32],
        "file_name": active_file[:96],
        "line_label": line_lbl[:48],
        "dag_node": dag_node[:48],
        "stage": str(evaluation.get("active_group_stage") or "")[:120],
        "status": str(evaluation.get("status") or "RUNNING")[:24],
        "completion_pct": pct,
        "is_running": bool(evaluation.get("is_running")),
        "map_summary": str(evaluation.get("map_summary") or "")[:96],
        "last_resolution": str(evaluation.get("last_resolution_summary") or "")[:140],
    }
    cmd = build_broadcast_command(ACTION_PIPELINE_STATUS_UPDATE, extras)
    res = await adb.run_adb_shell(cmd, ser, timeout=4.0)
    ok = res.get("status") == "ok"

    record = None
    if alert_user or force:
        record = {
            "timestamp_iso": datetime.now().isoformat(),
            "event_kind": event_kind,
            "secondary_serial": ser,
            "secondary_model": monitor_runtime.get("secondary_model") or monitor_config.get("secondary_device_model"),
            "title": eff_title,
            "message": eff_msg,
            "root_cause": issue_detail,
            "resolution_summary": resolution_detail,
            "is_test": bool(force and event_kind == "status_test"),
            "delivered": ok,
        }
        hist = monitor_runtime.setdefault("alert_history", [])
        hist.append(record)
        if len(hist) > 40:
            del hist[:-40]
        try:
            await state.ws_manager.broadcast({
                "type": "pipeline_status_notification",
                "event": record,
                "evaluation": evaluation,
            })
        except Exception:
            pass

    return {"status": "ok" if ok else "error", "serial": ser, "event": record, "adb_result": res}


async def detect_and_dispatch_status_updates(
    evaluation: Dict[str, Any],
    secondary_serial: Optional[str] = None,
    *,
    now_mono: Optional[float] = None,
) -> List[Dict[str, Any]]:
    """
    Detects specific issue resolutions (auto-recovery, modal dismissal, restart),
    part/bundle completion milestones, and live process status updates, dispatching
    appropriately tiered notifications to Pixel 10 without buzzing on routine ticks.
    """
    dispatched: List[Dict[str, Any]] = []
    t_mono = time.monotonic() if now_mono is None else float(now_mono)
    seen_ids: set = monitor_runtime.setdefault("seen_trace_event_ids", set())
    trace = state.project_diagnostics_trace or {}
    logs = list(trace.get("stop_and_restart_log") or [])

    # Seed existing historical event IDs on first evaluation so overnight events never fire spuriously
    if not monitor_runtime.get("trace_baseline_initialized"):
        for ev in logs:
            eid = str(ev.get("id") or "")
            if eid:
                seen_ids.add(eid)
        monitor_runtime["trace_baseline_initialized"] = True
        if evaluation.get("project_id"):
            monitor_runtime["last_notified_part_key"] = (evaluation.get("project_id"), evaluation.get("part_number"))
        monitor_runtime["last_notified_bundle_complete"] = bool(evaluation.get("bundle_completed"))
        return dispatched

    if not monitor_config.get("secondary_status_updates_enabled", True) or not secondary_serial:
        # Still track IDs so re-enabling doesn't burst old events
        for ev in logs:
            eid = str(ev.get("id") or "")
            if eid:
                seen_ids.add(eid)
        return dispatched

    part_lbl = str(evaluation.get("part_label") or "Part 1")
    proj_name = str(evaluation.get("project_name") or "Small-Fling")
    just_recovered = (t_mono - float(monitor_runtime.get("last_stall_recovered_mono") or 0.0)) < 6.0
    sent_any_alerting_update = False

    # 1. Inspect NEW diagnostic trace events (specific issue resolutions & auto-recoveries)
    for ev in logs[-12:]:
        eid = str(ev.get("id") or "")
        if not eid or eid in seen_ids:
            continue
        seen_ids.add(eid)
        if len(seen_ids) > 2000:
            monitor_runtime["seen_trace_event_ids"] = set(list(seen_ids)[-1000:])
            seen_ids = monitor_runtime["seen_trace_event_ids"]

        etype = str(ev.get("event_type") or "")
        reason = str(ev.get("reason") or "").strip()
        rec_act = str(ev.get("recovery_action") or "").strip()
        ev_node = NODE_FRIENDLY_LABELS.get(str(ev.get("node_id") or ""), str(ev.get("node_id") or ""))

        if etype == "LOOP_AUTO_RECOVERED":
            summary = rec_act or reason or "Pipeline auto-recovered and continued"
            monitor_runtime["last_resolution_summary"] = summary[:140]
            monitor_runtime["last_resolution_at_iso"] = datetime.now().isoformat()
            monitor_runtime["last_resolution_until_mono"] = t_mono + 20.0
            if not just_recovered:
                r = await send_status_update_to_secondary(
                    evaluation,
                    secondary_serial=secondary_serial,
                    event_kind="issue_resolved",
                    title=f"Issue Auto-Resolved ({part_lbl})",
                    message=summary,
                    issue_detail=f"{ev_node}: {reason}".strip(": "),
                    resolution_detail=rec_act or "Capture resumed automatically",
                    alert_user=True,
                )
                dispatched.append(r)
                sent_any_alerting_update = True
        elif etype == "MINI_MODAL_RESOLVED":
            summary = rec_act or reason or "Blocking modal/overlay dismissed"
            monitor_runtime["last_resolution_summary"] = summary[:140]
            monitor_runtime["last_resolution_at_iso"] = datetime.now().isoformat()
            monitor_runtime["last_resolution_until_mono"] = t_mono + 20.0
            r = await send_status_update_to_secondary(
                evaluation,
                secondary_serial=secondary_serial,
                event_kind="issue_resolved",
                title=f"Overlay Issue Resolved ({part_lbl})",
                message=summary,
                issue_detail=reason or "Blocking dialog/modal detected",
                resolution_detail=rec_act or "Modal dismissed & capture continuing",
                alert_user=True,
            )
            dispatched.append(r)
            sent_any_alerting_update = True
        elif etype == "LOOP_AUTO_RECOVERY_STARTED":
            r = await send_status_update_to_secondary(
                evaluation,
                secondary_serial=secondary_serial,
                event_kind="auto_recovering",
                title=f"Auto-Recovery Running ({part_lbl})",
                message=reason or f"Recovering issue on {ev_node or evaluation.get('active_node_label')}",
                issue_detail=reason,
                resolution_detail=rec_act or "Running automated recovery detour (R)",
                alert_user=True,
            )
            dispatched.append(r)
            sent_any_alerting_update = True
        elif etype == "LOOP_RESTARTED" and not just_recovered:
            down_fmt = str(ev.get("downtime_formatted") or "").strip()
            msg = (rec_act or reason or "Pipeline resumed") + (f" (after {down_fmt})" if down_fmt and down_fmt not in (rec_act or reason) else "")
            r = await send_status_update_to_secondary(
                evaluation,
                secondary_serial=secondary_serial,
                event_kind="resumed",
                title=f"Process Resumed ({part_lbl})",
                message=msg,
                issue_detail=reason,
                resolution_detail=rec_act or f"Active on {evaluation.get('active_node_label')}",
                alert_user=True,
            )
            dispatched.append(r)
            sent_any_alerting_update = True
        elif etype == "LAST_LINE_OCR_COMPLETED":
            r = await send_status_update_to_secondary(
                evaluation,
                secondary_serial=secondary_serial,
                event_kind="milestone",
                title=f"{part_lbl} Capture Complete ({proj_name})",
                message=reason or f"Reached {evaluation.get('line_label')} · proceeding to verification & stitching",
                resolution_detail=f"{evaluation.get('map_summary')}",
                alert_user=True,
            )
            dispatched.append(r)
            sent_any_alerting_update = True

    # 2. Part transition & Bundle completion milestones
    cur_part_key = (evaluation.get("project_id"), evaluation.get("part_number"))
    prev_part_key = monitor_runtime.get("last_notified_part_key")
    if evaluation.get("is_running") and cur_part_key[0]:
        if prev_part_key and prev_part_key[0] and cur_part_key != prev_part_key:
            r = await send_status_update_to_secondary(
                evaluation,
                secondary_serial=secondary_serial,
                event_kind="milestone",
                title=f"Advanced to {part_lbl} ({proj_name})",
                message=f"Now scanning {evaluation.get('active_file_name')} · {evaluation.get('active_node_label')}",
                resolution_detail=f"{evaluation.get('map_summary')}",
                alert_user=True,
            )
            dispatched.append(r)
            sent_any_alerting_update = True
        monitor_runtime["last_notified_part_key"] = cur_part_key

    bundle_done = bool(evaluation.get("bundle_completed"))
    if bundle_done and not monitor_runtime.get("last_notified_bundle_complete"):
        monitor_runtime["last_notified_bundle_complete"] = True
        r = await send_status_update_to_secondary(
            evaluation,
            secondary_serial=secondary_serial,
            event_kind="bundle_complete",
            title=f"Bundle Complete: {proj_name}",
            message=f"All parts finished ({part_lbl}) · {evaluation.get('map_summary')}",
            resolution_detail="Ready for Sandbox IDE & export",
            alert_user=True,
        )
        dispatched.append(r)
        sent_any_alerting_update = True
    elif not bundle_done:
        monitor_runtime["last_notified_bundle_complete"] = False

    # 3. Quiet live process status card refresh (silent, no buzz — updates progress bar & active stage)
    if not sent_any_alerting_update and not evaluation.get("stall_detected"):
        pct_bucket = int(round(float(evaluation.get("completion_percent") or 0.0))) // 5
        status_sig = (
            evaluation.get("project_id"),
            evaluation.get("part_number"),
            evaluation.get("status"),
            evaluation.get("active_group_id"),
            evaluation.get("active_node_label"),
            evaluation.get("active_file_name"),
            pct_bucket,
        )
        min_int = float(monitor_config.get("live_status_min_interval_s", 12.0) or 12.0)
        last_sig = monitor_runtime.get("last_status_push_sig")
        last_push = float(monitor_runtime.get("last_status_push_mono") or 0.0)
        should_refresh_card = (
            (evaluation.get("is_running") and status_sig != last_sig and (t_mono - last_push) >= min_int)
            or (
                last_sig is not None
                and status_sig[2] != last_sig[2]  # RUNNING -> COMPLETED / STOPPED transition
                and (t_mono - last_push) >= 2.0
            )
        )
        if should_refresh_card:
            r = await send_status_update_to_secondary(
                evaluation,
                secondary_serial=secondary_serial,
                event_kind="progress",
                alert_user=False,
            )
            if r.get("status") == "ok":
                monitor_runtime["last_status_push_sig"] = status_sig
                monitor_runtime["last_status_push_mono"] = t_mono
            dispatched.append(r)

    return dispatched


async def run_monitor_tick() -> Dict[str, Any]:
    """Executes one evaluation + Pixel 8 overlay push + gated Pixel 10 stall/resolution/status cycle."""
    if not monitor_config.get("enabled", True):
        return {"status": "disabled"}

    evaluation = evaluate_data_driven_progress()
    primary_serial, secondary_dev = await resolve_primary_and_secondary_devices()
    sec_serial = secondary_dev.get("serial") if secondary_dev else None

    alert_res: Dict[str, Any] = {"status": "skipped", "reason": "healthy"}
    status_updates: List[Dict[str, Any]] = []
    if evaluation.get("should_alert_secondary"):
        alert_res = await send_stall_alert_to_secondary(evaluation, secondary_serial=sec_serial)
    else:
        if monitor_runtime.get("alert_active"):
            alert_res = await send_recovery_clear_to_secondary(evaluation, secondary_serial=sec_serial)
            # Refresh evaluation so Pixel 8 overlay picks up the new resolution_banner right away
            evaluation = evaluate_data_driven_progress()
        status_updates = await detect_and_dispatch_status_updates(evaluation, secondary_serial=sec_serial)

    overlay_res = await push_overlay_status_to_primary(evaluation, primary_serial=primary_serial)

    return {
        "status": "ok",
        "evaluation": evaluation,
        "primary_serial": primary_serial,
        "secondary_serial": sec_serial,
        "overlay": overlay_res,
        "alert": alert_res,
        "status_updates": status_updates,
    }


def get_monitor_status_snapshot() -> Dict[str, Any]:
    ev = evaluate_data_driven_progress()
    return {
        "status": "success",
        "config": dict(monitor_config),
        "primary_device": {
            "serial": monitor_runtime.get("primary_serial"),
            "overlay_enabled": bool(monitor_config.get("primary_overlay_enabled", True)),
            "auto_start": bool(monitor_config.get("auto_start_primary_overlay", True)),
        },
        "secondary_device": {
            "connected": bool(monitor_runtime.get("secondary_connected")),
            "serial": monitor_runtime.get("secondary_serial"),
            "model": monitor_runtime.get("secondary_model") or monitor_config.get("secondary_device_model"),
            "alerts_enabled": bool(monitor_config.get("secondary_alerts_enabled", True)),
            "status_updates_enabled": bool(monitor_config.get("secondary_status_updates_enabled", True)),
        },
        "alert_active": bool(monitor_runtime.get("alert_active")),
        "last_resolution": {
            "summary": str(monitor_runtime.get("last_resolution_summary") or ""),
            "timestamp_iso": str(monitor_runtime.get("last_resolution_at_iso") or ""),
        },
        "evaluation": ev,
        "recent_alerts": list(reversed(monitor_runtime.get("alert_history") or []))[:15],
    }


def update_monitor_config(patch: Dict[str, Any]) -> Dict[str, Any]:
    if not isinstance(patch, dict):
        return dict(monitor_config)
    for bool_key in (
        "enabled",
        "secondary_alerts_enabled",
        "secondary_status_updates_enabled",
        "primary_overlay_enabled",
        "auto_start_primary_overlay",
    ):
        if bool_key in patch and patch[bool_key] is not None:
            monitor_config[bool_key] = bool(patch[bool_key])
    for str_key in ("secondary_device_model", "secondary_device_serial"):
        if str_key in patch and patch[str_key] is not None:
            monitor_config[str_key] = str(patch[str_key]).strip()
    for float_key, lo, hi in (
        ("capture_delay_threshold_burst_s", 15.0, 900.0),
        ("capture_delay_threshold_coupled_s", 30.0, 1200.0),
        ("dag_step_delay_threshold_s", 30.0, 1800.0),
        ("alert_cooldown_s", 30.0, 3600.0),
        ("live_status_min_interval_s", 5.0, 300.0),
        ("poll_interval_s", 1.5, 30.0),
    ):
        if float_key in patch and patch[float_key] is not None:
            try:
                monitor_config[float_key] = max(lo, min(hi, float(patch[float_key])))
            except Exception:
                pass
    return dict(monitor_config)


async def pipeline_monitor_loop() -> None:
    """Background FastAPI lifespan task monitoring data-driven advancement & driving Pixel 8/10."""
    await asyncio.sleep(3.0)
    while True:
        try:
            await run_monitor_tick()
        except asyncio.CancelledError:
            break
        except Exception as exc:
            print(f"[DeviceMonitor] tick note: {exc}")
        interval_s = float(monitor_config.get("poll_interval_s", 3.0) or 3.0)
        await asyncio.sleep(max(1.5, interval_s))
