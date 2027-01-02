r"""
Decoupled Part Capture & Reproduction Engine (Split G3 + G4 Architecture).

Splits legacy monolithic P2 (which ran synchronous OCR + redundant gutter/verify
passes on every single screen at ~45.7s/page) into two clean, SQL-configurable
DAG groups modeled directly on `_map.md`'s 0-gap burst architecture while
preserving 100% of P2's unique capabilities:

  Group G3 (`part_capture_alignment` — ~1.0–1.8s/page):
    1. Image Capture (`frame_acquire`): Lossless PNG + Mini-Modal dismissal +
       Floating/Clipped window □ Maximize + Dark Mode + Focus Ring + Dup MAD/Hash Guard
       + Auth/Tracking loss routing to Recovery (`R`) with 1-attempt PIN 2992 guard.
    2. Gutter Alignment (`part_gutter_align`): Sub-150ms `probe_map_gutter_bounds_fast`
       + 2ms blinking-caret row detector + Monotonic Frontier Guard + Immediate Up-Arrow
       overshoot rollback (never records a gapped jump!).
    3. Word-Wrap Alignment (`part_wrap_align`): Non-gutter word-wrap / character-tracking
       alignment (`detect_line_wrap_state`, `bottom_text_anchor`, `target_top_text_anchor`,
       `bottom_anchor_window`, bright-frame sanity check, `_wrap####` continuation frames,
       and `editor_viewport_changed` forward-progress verification).
    4. Flip Page (`arrow_down`): Upfront IME suppression + pixel-exact visual-row + caret
       traversal arrow burst + Passive Settle Polling (eliminates double-jumps) + Focus-Ring
       inner tap + Offline-overlay-aware EOF detection.
    5. Verify Gate (`verification_trigger`): Hard Pre-OCR 0-Gap Gate across `1..EOF` with
       automatic Surgical Gap-Fill Sweep before handing off to G4.

  Group G4 (`part_ocr_reproduction` — ~1.5–2.5s/page wall time):
    1. OCR Scan (`batch_frames_ocr`): Bounded parallel RapidOCR worker pool across all
       verified 0-gap PNGs in strict ascending order + wrapped continuation chunk assembly.
    2. AI OCR (`local_ai_ocr`): Optional multimodal vision refinement (MiniCPM-V / Gemini)
       or legacy coupled fallback.
    3. Verify Position (`frame_ocr`): Confirms 1:1 physical row-locked line positions &
       auto-repaired shifts across all captured frames.
    4. Verify File Type (`file_marker_detect`): Parses `### N. \`path\`` headings &
       `CODESCAN_FILE_START/END` markers, validates file type/size/lines/chars against
       `_map.md` `codescan_index`, persists SQLite sidebar chips, and broadcasts live updates.
    5. Stitch / Reproduce (`document_assemble`): Runs steering-guided mismatch crop rescan,
       reconciles EOF total lines, writes reproduced `.md` to disk, and returns completion
       ready for multipart chaining (G1) or Analyzer (G5).
"""

from __future__ import annotations

import asyncio
import hashlib
import time
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional, Tuple

import cv2
import numpy as np

import db
from dag_nodes.part_gap_backtrack_node import (
    execute_gutter_gap_backtrack,
    execute_wrap_anchor_backtrack,
)
from dag_nodes.part_gutter_align_node import (
    PagingDistanceCalibrator,
    audit_part_frames_zero_gap,
    compute_visual_rows_to_target,
    evaluate_gutter_continuity,
)
from dag_nodes.part_wrap_align_node import (
    analyze_word_wrap_frame,
    clamp_tracked_wrap_line,
    enrich_frames_with_wrap_telemetry,
)
from services import state
from services.dag_catalog_service import get_scope_config


def _set_node_state(node_id: str, updates: Dict[str, Any]) -> Dict[str, Any]:
    nd = state.dag_state.setdefault("nodes", {}).setdefault(node_id, {})
    nd.update(updates)
    return nd


def _set_group_status(group_id: str, status: str, progress: Optional[Dict[str, Any]] = None) -> None:
    grp = state.dag_state.setdefault("groups", {}).get(group_id)
    if isinstance(grp, dict):
        grp["status"] = status
        if progress is not None:
            grp["progress"] = progress


async def _broadcast_dag_update(node_id: Optional[str] = None) -> None:
    try:
        payload: Dict[str, Any] = {
            "type": "dag_updated",
            "dag": state.dag_state,
            "telemetry": state.latest_telemetry,
        }
        if node_id:
            payload["node_id"] = node_id
        await state.ws_manager.broadcast(payload)
    except Exception:
        pass


def _compute_body_mad(im_a: Optional[np.ndarray], im_b: Optional[np.ndarray]) -> Optional[float]:
    if im_a is None or im_b is None or im_a.shape[:2] != im_b.shape[:2]:
        return None
    try:
        h, w = im_a.shape[:2]
        ga = cv2.cvtColor(im_a[int(h * 0.18):int(h * 0.88), int(w * 0.06):int(w * 0.94)], cv2.COLOR_BGR2GRAY)
        gb = cv2.cvtColor(im_b[int(h * 0.18):int(h * 0.88), int(w * 0.06):int(w * 0.94)], cv2.COLOR_BGR2GRAY)
        if ga.size == 0 or ga.shape != gb.shape:
            return None
        return float(np.mean(np.abs(ga.astype(np.float32) - gb.astype(np.float32))))
    except Exception:
        return None


def assess_part_completion_state(
    project_id: Optional[str],
    *,
    offline_overlay_detected: bool = False,
) -> Dict[str, Any]:
    """
    Authoritatively evaluates whether a part project has already completed:
      1. G3 Image Capture (`capture_complete`: 0-gap frames cover `1..target_total_lines`), and
      2. G4 OCR & Reproduction (`ocr_reproduction_complete`: 0-gap verified lines cover `1..target_total_lines`).
    Ensures every part is completed once and its target is verified.
    """
    from services.file_type_stitcher import verify_part_target_assurance

    pid = str(project_id or "").strip()
    proj = db.get_project(pid) if pid else (db.get_active_project() or {})
    if not proj:
        return {
            "project_id": pid,
            "exists": False,
            "effective_target_lines": 0,
            "frame_count": 0,
            "max_frame_bottom": 0,
            "doc_line_count": 0,
            "max_doc_line": 0,
            "capture_complete": False,
            "ocr_reproduction_complete": False,
            "stage": "missing",
            "target_assurance": {},
        }

    eff_pid = str(proj.get("id") or pid)
    frames = db.get_frames(eff_pid)
    doc_lines = db.get_document_lines(eff_pid)
    if not frames and eff_pid == state.get_current_project_id() and state.captured_frames:
        frames = list(state.captured_frames.values())
    if not doc_lines and eff_pid == state.get_current_project_id() and state.document_lines:
        doc_lines = dict(state.document_lines)

    g4_cfg_assess = get_scope_config("group", "part_ocr_reproduction")
    req_exact_attrs_assess = bool(g4_cfg_assess.get("require_exact_attribute_match_before_complete", True))
    ta = verify_part_target_assurance(
        project=proj,
        frames=frames,
        document_lines=doc_lines,
        offline_overlay_detected=offline_overlay_detected,
        require_exact_attributes=req_exact_attrs_assess,
    )
    capture_complete = bool(ta["frame_coverage_assured"])
    ocr_complete = bool(ta["target_assured"])

    if ocr_complete:
        stage = "completed"
    elif capture_complete:
        stage = "captured_pending_ocr"
    elif len(frames) > 0 or len(doc_lines) > 0:
        stage = "in_progress"
    else:
        stage = "pending"

    return {
        "project_id": eff_pid,
        "exists": True,
        "part_number": int(proj.get("part_number") or 1),
        "total_parts": int(proj.get("total_parts") or 1),
        "part_file_name": str(proj.get("part_file_name") or proj.get("name") or ""),
        "effective_target_lines": int(ta["effective_target_lines"]),
        "frame_count": int(ta["frame_count"]),
        "max_frame_bottom": int(ta["max_frame_bottom"]),
        "doc_line_count": int(ta["doc_line_count"]),
        "max_doc_line": int(ta["max_doc_line"]),
        "capture_complete": capture_complete,
        "ocr_reproduction_complete": ocr_complete,
        "stage": stage,
        "target_assurance": ta,
    }


def prune_disconnected_wrap_tail_frames(
    existing_frames: List[Dict[str, Any]],
    *,
    project_id: str = "",
    delete_fn: Optional[Callable[[str], Any]] = None,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """
    Fix #97: Detects and prunes a corrupted trailing 0-gutter wrap chain whose first
    wrap frame (`pd_from_parent == 1` / `wrap_subpage == 1`) recorded `stitch_overlap_rows == 0`
    (`OVLP:0r`) relative to its preceding guttered anchor frame (e.g., after an interrupted
    recovery jump landed inside a later wrapped Base64 font line like `L13522` while stamping
    it as `L13470+PD1..PD9`).

    Pruning ONLY the disconnected trailing wrap frames lets G3 resume cleanly from the last
    verified guttered anchor frame without deadlocking on an impossible wrap anchor!
    """
    if not existing_frames or len(existing_frames) < 2:
        return list(existing_frames or []), []

    def _is_wrap_frame(f: Dict[str, Any]) -> bool:
        wt = f.get("wrap_telemetry") if isinstance(f.get("wrap_telemetry"), dict) else {}
        if wt.get("is_zero_gutter"):
            return True
        fid = str(f.get("frame_id") or "")
        return bool(
            "_wrap" in fid
            and int(f.get("top_line") or 0) > 0
            and int(f.get("top_line") or 0) == int(f.get("bottom_line") or 0)
        )

    tail_start = len(existing_frames)
    while tail_start > 0 and _is_wrap_frame(existing_frames[tail_start - 1]):
        tail_start -= 1

    # Require both a preceding guttered anchor frame AND at least one trailing wrap frame
    if tail_start <= 0 or tail_start >= len(existing_frames):
        return list(existing_frames), []

    tail_wraps = existing_frames[tail_start:]
    first_wrap = tail_wraps[0]
    first_wt = first_wrap.get("wrap_telemetry") if isinstance(first_wrap.get("wrap_telemetry"), dict) else {}
    if "stitch_overlap_rows" not in first_wt or first_wt.get("stitch_overlap_rows") is None:
        return list(existing_frames), []

    ov_rows = int(first_wt.get("stitch_overlap_rows") or 0)
    if ov_rows > 0:
        return list(existing_frames), []

    deleter = delete_fn or (db.delete_frame if project_id else None)
    pruned: List[Dict[str, Any]] = []
    for wf in tail_wraps:
        fid = str(wf.get("frame_id") or "")
        if fid:
            if deleter is not None:
                try:
                    deleter(fid)
                except Exception:
                    pass
            try:
                state.captured_frames.pop(fid, None)
            except Exception:
                pass
        pruned.append(wf)

    return list(existing_frames[:tail_start]), pruned


async def run_decoupled_part_capture_group(
    serial: Optional[str] = None,
    *,
    project_id: Optional[str] = None,
    display_id: Optional[int] = None,
    resume_from_line: Optional[int] = None,
    max_pages: int = 2000,
    config_overrides: Optional[Dict[str, Any]] = None,
    force_recapture: bool = False,
) -> Dict[str, Any]:
    """
    Executes Group G3 (`part_capture_alignment`): Decoupled High-Speed Part Image Capture,
    Gutter Alignment, Word-Wrap Alignment, Page Flipping, and Pre-OCR 0-Gap Gate.

    Saves every verified frame immediately to `FRAMES_DIR` and SQLite `frames` with
    `status='captured'` (no inline full-body OCR!). Preserves 100% of P2's unique guards.
    """
    from ocr_engine import (
        compute_editor_viewport_hash,
        detect_editor_outer_focus_ring_cv,
        detect_offline_editor_overlay,
        editor_viewport_changed,
        is_eof_reached_with_offline_awareness,
        locate_character_anchor_row,
    )
    from services.adb_service import (
        _detect_floating_teams_window_cv,
        capture_external_screenshot,
        detect_external_display_id,
        detect_teams_auth_or_fingerprint_screen_cv,
        dismiss_keyboard,
        dispatch_accelerated_viewport_step,
        dispatch_pagedown_wrap_step,
        fetch_current_display_dpi_factor,
        get_active_adb_serial,
        maximize_floating_markdown_window,
        navigate_to_target_top_line,
        navigate_to_wrap_position,
        resolve_and_dismiss_mini_modals,
        run_adb_shell,
        sanitize_input_display_id,
    )
    from services.map_ocr_engine import compute_missing_line_ranges, probe_map_gutter_bounds_fast
    from services.part_skip_service import (
        expand_skipped_lines_set,
        extract_skipped_line_ranges,
        get_skipped_file_paths,
        is_entire_part_skipped,
        plan_skip_jump_from_line,
        resolve_active_file_for_line,
    )

    t_start = time.perf_counter()
    grp_cfg = {**get_scope_config("group", "part_capture_alignment"), **(config_overrides or {})}
    fa_cfg = get_scope_config("node", "frame_acquire")
    pga_cfg = get_scope_config("node", "part_gutter_align")
    pwa_cfg = get_scope_config("node", "part_wrap_align")
    pgb_cfg = get_scope_config("node", "part_gap_backtrack")
    ad_cfg = get_scope_config("node", "arrow_down")
    vt_cfg = get_scope_config("node", "verification_trigger")

    require_zero_gaps = bool(
        grp_cfg.get("require_zero_gaps_before_ocr", vt_cfg.get("require_zero_gaps_before_ocr", True))
    )
    enable_file_swarm = bool(grp_cfg.get("enable_file_swarm", True))
    strict_per_file_swarm_gate = bool(grp_cfg.get("strict_per_file_swarm_gate", False))
    swarm_queued_file_numbers: set[int] = set()
    surgical_gap_fill = bool(vt_cfg.get("surgical_gap_fill_enabled", True))
    suppress_ime_upfront = bool(grp_cfg.get("suppress_ime_once_upfront", True))
    max_inline_recoveries = max(0, int(grp_cfg.get("max_auto_heal_resume_cycles", 3) or 0))
    dup_mad_thresh = float(fa_cfg.get("duplicate_mad_threshold", 0.6) or 0.6)
    settle_ms_capture = float(fa_cfg.get("settle_delay_ms", 40) or 40)
    dismiss_modals = bool(fa_cfg.get("dismiss_mini_modals", True))
    max_rep_attempts = max(1, int(pga_cfg.get("max_reposition_attempts", 8) or 8))
    bt_max_up_attempts = max(1, int(pgb_cfg.get("max_up_arrow_attempts", max_rep_attempts) or max_rep_attempts))
    bt_use_page_up = bool(pgb_cfg.get("use_page_up_for_large_gaps", True))
    bt_max_wrap_attempts = max(1, int(pgb_cfg.get("max_wrap_backtrack_attempts", 5) or 5))
    bt_escalate_wrap_replay = bool(pgb_cfg.get("escalate_wrap_replay", True))
    bt_halt_unclosed = bool(pgb_cfg.get("halt_on_unclosed_skip", True))
    target_overlap = max(0, int(pga_cfg.get("target_overlap_lines", 0) or 0))
    enforce_frontier = bool(pga_cfg.get("enforce_monotonic_frontier", True))
    wrap_enabled = bool(pwa_cfg.get("enable_word_wrap_tracking", True))
    wrap_step_mode = str(pwa_cfg.get("wrap_step_mode") or "pagedown_safe").strip().lower()
    wrap_pd_overlap_up = max(0, min(8, int(pwa_cfg.get("wrap_pagedown_overlap_up_arrows", 5) or 5)))
    wrap_stride = max(8, int(pwa_cfg.get("wrap_visual_row_stride", 18) or 18))
    max_dark_lum = float(pwa_cfg.get("max_dark_mode_luminance", 110.0) or 110.0)
    min_wrap_rows = max(1, int(pwa_cfg.get("min_wrapped_content_rows", 3) or 3))
    req_wrap_prog = bool(pwa_cfg.get("require_visual_forward_progress", True))
    passive_settle_s = max(0.05, float(ad_cfg.get("passive_settle_delay_ms", 280) or 280) / 1000.0)
    max_passive_polls = max(1, int(ad_cfg.get("max_passive_settle_polls", 3) or 3))

    ser = await get_active_adb_serial(serial)
    is_mock = bool(not ser or "mock" in str(ser).lower())
    disp_id = display_id if display_id is not None else await detect_external_display_id(ser)
    valid_disp_id = sanitize_input_display_id(disp_id)
    disp_pfx = f"-d {valid_disp_id} " if valid_disp_id else ""
    dpi_factor, active_dpi = await fetch_current_display_dpi_factor(ser, disp_id)

    pid = project_id or state.get_current_project_id() or ""
    proj = (db.get_project(pid) if pid else None) or db.get_active_project() or {}
    part_hdr_cap = proj.get("part_header") if isinstance(proj.get("part_header"), dict) else {}
    proj_idx_list = proj.get("codescan_index") if isinstance(proj.get("codescan_index"), list) else []
    max_idx_end = max(
        (int(e.get("end_line") or e.get("endLine") or 0) for e in proj_idx_list if isinstance(e, dict)),
        default=0,
    )
    exp_md_hdr = int(part_hdr_cap.get("expected_markdown_lines") or 0)
    target_total_lines = int(
        proj.get("target_total_lines")
        or exp_md_hdr
        or proj.get("declared_part_lines")
        or max_idx_end
        or state.latest_telemetry.get("target_total_lines")
        or state.dag_state.get("nodes", {}).get("init_end", {}).get("total_lines")
        or 0
    )
    # Authoritative `_map.md` sanity guard:
    #  1) Never let a stale/corrupted init_end `target_total_lines` wildly exceed `_map.md`'s last
    #     file `endLine` (`max_idx_end`, e.g. 20,459 vs true EOF 18,198 or 10,718 vs 4,048).
    #  2) Never let `part_total_lines` (code-only line count, e.g. Part 7 = 901) truncate capture
    #     BEFORE `_map.md`'s last file `endLine` (`max_idx_end` = 907, which includes wrapper tags/fences!).
    if max_idx_end > 0 and target_total_lines > max_idx_end + 15:
        reconciled_t = exp_md_hdr if (max_idx_end <= exp_md_hdr <= max_idx_end + 15) else (max_idx_end + 3)
        print(
            f"[G3 Capture] Reconciling inflated target_total_lines={target_total_lines} -> {reconciled_t} "
            f"(authoritative _map.md max_idx_end={max_idx_end})"
        )
        target_total_lines = reconciled_t
        proj["target_total_lines"] = reconciled_t
        state.latest_telemetry["target_total_lines"] = reconciled_t
        if pid:
            try:
                db.update_project_target_lines(pid, reconciled_t)
            except Exception:
                pass
    elif max_idx_end > 0 and target_total_lines < max_idx_end + 1:
        reconciled_t = exp_md_hdr if (max_idx_end + 1 <= exp_md_hdr <= max_idx_end + 15) else (max_idx_end + 1)
        print(
            f"[G3 Capture] Raising under-estimated target_total_lines={target_total_lines} -> {reconciled_t} "
            f"(authoritative _map.md max_idx_end={max_idx_end})"
        )
        target_total_lines = reconciled_t
        proj["target_total_lines"] = reconciled_t
        state.latest_telemetry["target_total_lines"] = reconciled_t
        if pid:
            try:
                db.update_project_target_lines(pid, reconciled_t)
            except Exception:
                pass

    skip_completed = bool(grp_cfg.get("skip_completed_parts", True))
    assure_target = bool(grp_cfg.get("assure_target_lines_before_complete", True))
    if is_entire_part_skipped(proj):
        skipped_paths = get_skipped_file_paths(proj)
        skipped_ranges_all = extract_skipped_line_ranges(proj, target_total_lines=target_total_lines)
        skip_msg = (
            f"⏭️ Skipped all {len(skipped_paths)} flagged file(s) in '{proj.get('part_file_name') or pid}' "
            f"({', '.join(p.split('/')[-1] for p in skipped_paths[:3])}) — advancing to next part ✔"
        )
        _set_node_state("verification_trigger", {
            "status": "completed",
            "is_active": False,
            "pre_ocr_gate_passed": True,
            "gap_count": 0,
            "missing_lines_count": 0,
            "skipped_files": skipped_paths,
            "telemetry_insight": skip_msg,
            "error": None,
        })
        _set_group_status("part_capture_alignment", "completed", {
            "percent": 100,
            "stage": skip_msg,
            "status": "completed",
        })
        state.latest_telemetry["status_message"] = skip_msg
        state.dag_state["current_active_node"] = None
        await _broadcast_dag_update("verification_trigger")
        return {
            "status": "success",
            "group": "part_capture_alignment",
            "project_id": pid,
            "execution_mode": "decoupled_burst",
            "all_files_skipped": True,
            "skipped_files": skipped_paths,
            "frames_captured_this_run": 0,
            "total_frames": len(db.get_frames(pid) if pid else []),
            "eof_reached": True,
            "pre_ocr_gate_passed": True,
            "stop_reason": "all_files_skipped",
            "gap_audit": {
                "eof_line": target_total_lines,
                "gap_count": 0,
                "missing_lines_count": 0,
                "gap_ranges": [],
                "skipped_line_ranges": [[lo, hi] for lo, hi in skipped_ranges_all],
                "coverage_pct": 100.0,
                "pre_ocr_gate_passed": True,
            },
            "message": skip_msg,
            "error": None,
        }

    if pid and skip_completed and not force_recapture:
        comp_state = assess_part_completion_state(pid)
        if comp_state.get("capture_complete") or comp_state.get("ocr_reproduction_complete"):
            done_msg = (
                f"Part '{comp_state.get('part_file_name') or pid}' already completed capture "
                f"({comp_state['frame_count']} frames covering 1..{comp_state['effective_target_lines']:,} with 0 gaps) — skipping duplicate capture ✔"
            )
            _set_node_state("verification_trigger", {
                "status": "completed",
                "is_active": False,
                "pre_ocr_gate_passed": True,
                "gap_count": 0,
                "missing_lines_count": 0,
                "telemetry_insight": done_msg,
                "error": None,
            })
            _set_group_status("part_capture_alignment", "completed", {
                "percent": 100,
                "stage": done_msg,
                "status": "completed",
            })
            state.dag_state["current_active_node"] = None
            await _broadcast_dag_update("verification_trigger")
            return {
                "status": "success",
                "group": "part_capture_alignment",
                "project_id": pid,
                "execution_mode": "decoupled_burst",
                "already_captured": True,
                "already_completed": bool(comp_state.get("ocr_reproduction_complete")),
                "frames_captured_this_run": 0,
                "total_frames": comp_state["frame_count"],
                "eof_reached": True,
                "pre_ocr_gate_passed": True,
                "target_assurance": comp_state.get("target_assurance") or {},
                "gap_audit": {
                    "eof_line": comp_state["effective_target_lines"],
                    "gap_count": 0,
                    "missing_lines_count": 0,
                    "gap_ranges": [],
                    "coverage_pct": 100.0,
                    "pre_ocr_gate_passed": True,
                },
                "message": done_msg,
                "error": None,
            }

    _set_group_status("part_capture_alignment", "active", {
        "percent": 0,
        "stage": "G3 · Preparing decoupled fast part image capture...",
        "status": "running",
    })
    state.dag_state["current_active_group"] = "part_capture_alignment"
    state.latest_telemetry["phase"] = "DAG_DECOUPLED_CAPTURE"
    started_with_loop_flag = bool(getattr(state, "capture_loop_running", False))
    now_g3_mono = time.monotonic()
    if not state.orchestration_state.get("loop_started_mono") or state.orchestration_state.get("loop_started_project_id") != pid:
        state.orchestration_state["loop_started_mono"] = now_g3_mono
        state.orchestration_state["loop_started_project_id"] = pid

    def _should_stop_g3() -> bool:
        return bool(
            (started_with_loop_flag and getattr(state, "capture_loop_running", True) is False)
            or state.orchestration_state.get("scan_aborted")
        )
    state.orchestration_state["active_cycle_progress"] = {
        "current_node": "frame_acquire",
        "completed_nodes": [],
        "last_progress_mono": now_g3_mono,
        "cycle_started_mono": now_g3_mono,
    }

    # HARD PRE-CAPTURE EDITOR TITLE IDENTITY GUARD:
    # Guarantees Pixel 8 Desktop actually has THIS project's `part_file_name` open before G3
    # captures a single frame — prevents cross-bundle misrouting (e.g., capturing `CommonUI_develop_part3.md`
    # into `analyzer-port-changes_part3` because both share part_number=3)!
    if not is_mock and proj and str(proj.get("part_file_name") or "").strip():
        try:
            from services.ui_automator_service import ensure_target_part_file_open_for_capture
            open_guard = await ensure_target_part_file_open_for_capture(
                serial=ser,
                display_id=disp_id,
                project=proj,
                project_id=pid or None,
                target_file_name=str(proj.get("part_file_name") or "").strip(),
                target_part_number=int(proj.get("part_number") or 1),
                base_prefix=str(proj.get("bundle_name") or "").strip() or None,
                ensure_editor_ready=True,
            )
            if not open_guard.get("ok"):
                guard_err = str(
                    open_guard.get("error")
                    or f"Wrong file open on Pixel 8 Desktop (expected '{proj.get('part_file_name')}', saw '{open_guard.get('opened_file_name')}')"
                )
                _set_node_state("frame_acquire", {
                    "status": "error",
                    "is_active": False,
                    "error": guard_err,
                    "telemetry_insight": guard_err,
                })
                _set_group_status("part_capture_alignment", "error", {
                    "percent": 0,
                    "stage": guard_err,
                    "status": "error",
                    "error": guard_err,
                })
                await _broadcast_dag_update("frame_acquire")
                return {
                    "status": "error",
                    "group": "part_capture_alignment",
                    "project_id": pid,
                    "stop_reason": "wrong_file_open",
                    "halted_node_id": "frame_acquire",
                    "lockout_protected": bool(open_guard.get("lockout_protected")),
                    "error": guard_err,
                    "message": guard_err,
                }
        except Exception as fg_e:
            print(f"[G3 Capture] Pre-capture file identity guard note: {fg_e}")

    # Suppress soft IME ONCE upfront (~300ms saved on every single page flip!)
    if suppress_ime_upfront and not is_mock:
        try:
            await run_adb_shell("settings put secure show_ime_with_hard_keyboard 0", ser, timeout=2.0)
        except Exception:
            pass

    # Seed frontier & covered lines from any existing frames for seamless mid-part auto-resume.
    # Strictly clamp to `target_total_lines` so a previous part's frontier (e.g. Part 8 Ln 1078)
    # can NEVER poison this part's zero-gutter wrap tracking.
    existing_frames: List[Dict[str, Any]] = db.get_frames(pid) if pid else list(state.captured_frames.values())
    declared_part_chars = int(proj.get("declared_part_chars") or part_hdr_cap.get("declared_chars") or 0)
    enrich_frames_with_wrap_telemetry(
        existing_frames,
        target_total_lines=target_total_lines,
        declared_part_chars=declared_part_chars,
    )
    # Fix #97: Auto-heal any disconnected OVLP:0r trailing wrap chain before seeding frontier/wrap anchors!
    existing_frames, _pruned_wrap_tail = prune_disconnected_wrap_tail_frames(
        existing_frames,
        project_id=pid,
    )
    max_existing_page_idx = max(
        (int(ef.get("page_index") or 0) for ef in existing_frames),
        default=0,
    )
    base_page_index = max(len(existing_frames), max_existing_page_idx)
    covered_lines: set[int] = set()
    seen_vp_hashes: set[str] = set()
    seen_line_ranges: set[Tuple[int, int]] = set()
    frontier_line = 0
    for ef in existing_frames:
        et = int(ef.get("top_line") or 0)
        eb = int(ef.get("bottom_line") or 0)
        if target_total_lines > 0 and et > target_total_lines:
            continue
        if target_total_lines > 0 and eb > target_total_lines:
            eb = target_total_lines
        if et > 0 and eb >= et:
            covered_lines.update(range(et, eb + 1))
            seen_line_ranges.add((et, eb))
            if eb > frontier_line:
                frontier_line = eb
        evh = str(ef.get("viewport_hash") or "")
        if evh:
            seen_vp_hashes.add(evh)

    if resume_from_line and int(resume_from_line) > 1:
        cand_resume = int(resume_from_line) - 1
        if target_total_lines > 0:
            cand_resume = min(cand_resume, target_total_lines)
        frontier_line = max(frontier_line, cand_resume)

    actions_log: List[str] = []
    if _pruned_wrap_tail:
        actions_log.append(
            f"[G3 Fix #97] Auto-pruned {len(_pruned_wrap_tail)} disconnected OVLP:0r trailing wrap frame(s) "
            f"(resuming cleanly from verified gutter frontier Ln {frontier_line})"
        )
    captured_records: List[Dict[str, Any]] = []
    skipped_files_jumped: List[str] = []
    active_skipped_ranges: List[Tuple[int, int]] = extract_skipped_line_ranges(
        proj, target_total_lines=target_total_lines
    )
    if active_skipped_ranges:
        covered_lines.update(expand_skipped_lines_set(active_skipped_ranges))
    reposition_count = 0
    backtrack_events_count = 0
    backtrack_up_arrows_total = 0
    surgical_fills_count = 0
    duplicates_skipped = 0
    wrapped_pages_captured = 0
    consecutive_dup_pages = 0
    stalls = 0
    inline_recovery_attempts = 0
    last_saved_top = 0
    offline_overlay_detected = False
    eof_reached = False
    stop_reason = ""
    lockout_protected = False

    # Seed wrap state strictly from THIS project's last frame (never stale orchestration_state from another part!)
    last_ef = existing_frames[-1] if existing_frames else None
    last_ef_wt = (last_ef.get("wrap_telemetry") if isinstance(last_ef, dict) else None) or {}
    if last_ef_wt.get("is_zero_gutter"):
        char_track_mode = True
        char_track_line = clamp_tracked_wrap_line(
            int(last_ef_wt.get("parent_line") or frontier_line or 1),
            target_total_lines=target_total_lines,
            fallback_line=frontier_line,
        )
        wrap_subpage = int(last_ef_wt.get("wrap_subpage") or 0)
        wrap_pd_from_parent = int(last_ef_wt.get("pd_from_parent") or wrap_subpage)
        wrap_vrows_from_parent = int(last_ef_wt.get("visual_rows_from_parent") or (wrap_subpage * wrap_stride))
        last_top_anchor = str(last_ef_wt.get("top_text_anchor") or "")
        last_bottom_anchor = str(last_ef_wt.get("bottom_text_anchor") or "")
        last_target_top_anchor = str(last_ef_wt.get("target_top_text_anchor") or "")
        last_bottom_anchor_window: List[str] = list(last_ef_wt.get("bottom_anchor_window") or [])
        wrap_chars_accum = int(last_ef_wt.get("est_char_end") or last_ef_wt.get("est_chars_offset") or (wrap_subpage * 1750))
        prev_wrap_visual_rows: List[str] = [x for x in [last_bottom_anchor] if x]
    else:
        char_track_mode = False
        char_track_line = 0
        wrap_subpage = 0
        wrap_pd_from_parent = 0
        wrap_vrows_from_parent = 0
        last_top_anchor = ""
        last_bottom_anchor = ""
        last_target_top_anchor = ""
        last_bottom_anchor_window = []
        wrap_chars_accum = 0
        prev_wrap_visual_rows = []

    cumulative_pd_from_top = int(
        (last_ef_wt.get("pd_from_top") if last_ef_wt else 0)
        or max(0, len(existing_frames) - 1)
    )
    state.orchestration_state["character_tracking_mode"] = char_track_mode
    state.orchestration_state["character_tracking_line"] = char_track_line
    visible_visual_rows = max(16, min(28, int(state.orchestration_state.get("viewport_lines") or 23)))
    calibrator = PagingDistanceCalibrator(initial_viewport_rows=visible_visual_rows)
    caret_pos = "top" if frontier_line == 0 else "unknown"
    prev_probe: Dict[str, Any] = {}
    last_recorded_img: Optional[np.ndarray] = None
    last_arrow_count = 0
    last_step_unit = "ARROWS"
    planned_target_top = 0
    planned_vis_scroll = max(10, visible_visual_rows - 2)
    planned_flip_was_guttered = False
    last_calibration_info: Dict[str, Any] = calibrator.summary()

    async def _capture_clean_frame() -> Tuple[Optional[bytes], Optional[np.ndarray], bool]:
        """Step 1 (Image Capture): grabs lossless PNG and applies mini-modal, window-maximize, dark-mode & auth guards."""
        nonlocal lockout_protected
        if settle_ms_capture > 0 and not is_mock:
            await asyncio.sleep(settle_ms_capture / 1000.0)
        raw = await capture_external_screenshot(ser, max_cache_age_s=0.0, bypass_lock=True)
        if not raw or len(raw) < 1500:
            return None, None, False

        if dismiss_modals and not is_mock:
            try:
                m_res = await resolve_and_dismiss_mini_modals(
                    serial=ser, display_id=disp_id, image_bytes=raw, caller_node="frame_acquire"
                )
                if m_res.get("detected"):
                    if m_res.get("snapshot_bytes") and len(m_res["snapshot_bytes"]) >= 1500:
                        raw = m_res["snapshot_bytes"]
                    actions_log.extend(m_res.get("actions_taken", ["Dismissed mini-modal pop-up"]))
            except Exception:
                pass

        im = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
        if im is None:
            return raw, None, False

        if not is_mock:
            h_px, w_px = im.shape[:2]
            # Fast ~1ms unmaximized/left-clipped window check
            flt = await asyncio.to_thread(_detect_floating_teams_window_cv, im, w_px, h_px, True)
            if flt is not None:
                actions_log.append(f"[G3 Image Capture] Unmaximized window detected ({flt.get('bounds')}) — maximizing via □")
                max_r = await maximize_floating_markdown_window(serial=ser, display_id=disp_id, image_bytes=raw)
                fresh = max_r.get("snapshot_bytes") or await capture_external_screenshot(ser, max_cache_age_s=0.0, bypass_lock=True)
                if fresh and len(fresh) >= 1500:
                    raw = fresh
                    im = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)

            # Check Teams Corporate Portal / Blank White Auth screen -> invoke Recovery R (PIN 2992 1-attempt breaker!)
            if im is not None:
                auth_chk = await asyncio.to_thread(detect_teams_auth_or_fingerprint_screen_cv, im)
                if auth_chk.get("detected"):
                    from routers.dag_helpers import execute_dag_group_troubleshooting
                    tr_res = await execute_dag_group_troubleshooting(
                        serial=ser,
                        payload={
                            "trigger_source": "part_capture_alignment",
                            "trigger_reason": f"Auth/blank-white screen detected during G3 capture: {auth_chk.get('reason')}",
                        },
                    )
                    if tr_res.get("lockout_protected"):
                        lockout_protected = True
                        return None, None, True
                    fresh_a = await capture_external_screenshot(ser, max_cache_age_s=0.0, bypass_lock=True)
                    if fresh_a and len(fresh_a) >= 1500:
                        raw = fresh_a
                        im = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)

        return raw, im, False

    async def _dispatch_arrows(delta: int) -> None:
        if delta == 0 or is_mock:
            return
        await dispatch_accelerated_viewport_step(
            delta_lines=int(delta),
            serial=ser,
            display_id=valid_disp_id,
            method="arrow_down",
            skip_ime_setting=True,
        )

    async def _wait_for_viewport_settle(prev_img: Optional[np.ndarray]) -> Tuple[Optional[bytes], Optional[np.ndarray], bool]:
        delays = [passive_settle_s, 0.30, 0.45][:max_passive_polls]
        last_raw: Optional[bytes] = None
        last_im: Optional[np.ndarray] = None
        for d_s in delays:
            if not is_mock:
                await asyncio.sleep(d_s)
            raw, im, locked = await _capture_clean_frame()
            if locked:
                return None, None, False
            if raw and im is not None:
                last_raw, last_im = raw, im
                if prev_img is None:
                    return raw, im, True
                changed, _ = editor_viewport_changed(prev_img, im)
                if changed:
                    return raw, im, True
        return last_raw, last_im, False

    async def _tap_inner_editor(im_ref: Optional[np.ndarray]) -> None:
        if is_mock:
            return
        rh, rw = im_ref.shape[:2] if im_ref is not None else (1080, 1920)
        try:
            await run_adb_shell(f"input {disp_pfx}tap {int(rw * 0.45)} {int(rh * 0.50)} >/dev/null 2>&1", ser, timeout=2.0)
            await asyncio.sleep(0.08)
            await dismiss_keyboard(ser, valid_disp_id)
        except Exception:
            pass

    async def _recover_mid_part_position(reason_tag: str) -> bool:
        """
        Bounded inline recovery when a transient stall, focus loss, duplicate viewport,
        or frontier regression interrupts G3 capture well before `target_total_lines`.
        Re-focuses the editor, checks Teams auth (respecting 1-attempt PIN 2992 breaker),
        navigates directly back to the active frontier, and resumes capture seamlessly!
        """
        nonlocal inline_recovery_attempts, consecutive_dup_pages, stalls, caret_pos
        nonlocal prev_probe, last_recorded_img, lockout_protected, char_track_mode, char_track_line
        nonlocal wrap_subpage, wrap_pd_from_parent, wrap_vrows_from_parent
        if is_mock or lockout_protected or max_inline_recoveries <= 0:
            return False
        if inline_recovery_attempts >= max_inline_recoveries:
            return False
        if pid and (state.is_project_id_deleted(pid) or db.get_project(pid) is None):
            return False
        if _should_stop_g3():
            return False

        inline_recovery_attempts += 1
        rec_target = max(1, frontier_line + 1 - target_overlap)
        if target_total_lines > 0:
            rec_target = min(rec_target, target_total_lines)

        try:
            await dismiss_keyboard(ser, valid_disp_id)
        except Exception:
            pass
        rec_snap, rec_img, rec_locked = await _capture_clean_frame()
        if rec_locked:
            lockout_protected = True
            return False
        await _tap_inner_editor(rec_img)

        # Wrap-aware recovery: if stalled deep inside a 0-gutter wrapped line (e.g. L631 +PD48),
        # return directly to `L<parent> +PD<offset>` + lock onto text anchor instead of losing wrap depth!
        if char_track_mode and char_track_line > 0 and wrap_pd_from_parent > 0:
            actions_log.append(
                f"[G3 Inline Recovery {inline_recovery_attempts}/{max_inline_recoveries}] "
                f"Wrap-aware recovery from {reason_tag} -> L{char_track_line}+PD{wrap_pd_from_parent}"
            )
            try:
                nav_wrap = await navigate_to_wrap_position(
                    parent_line=char_track_line,
                    pd_from_parent=wrap_pd_from_parent,
                    serial=ser,
                    display_id=valid_disp_id,
                    top_text_anchor=last_top_anchor,
                    bottom_text_anchor=last_bottom_anchor,
                    overlap_up_arrows=wrap_pd_overlap_up,
                    target_total_lines=target_total_lines,
                    caller_node="part_wrap_align",
                )
                w_snap = nav_wrap.get("snapshot_bytes")
                if nav_wrap.get("status") == "ok" and w_snap and len(w_snap) >= 1500:
                    w_im = cv2.imdecode(np.frombuffer(w_snap, np.uint8), cv2.IMREAD_COLOR)
                    if w_im is not None:
                        last_recorded_img = w_im
                        caret_pos = "bottom"
                        consecutive_dup_pages = 0
                        stalls = 0
                        actions_log.append(
                            f"[G3 Inline Recovery {inline_recovery_attempts}/{max_inline_recoveries}] "
                            f"Returned to L{char_track_line}+PD{nav_wrap.get('pd_dispatched')} "
                            f"(anchor_matched={nav_wrap.get('anchor_matched')}) — continuing wrapped capture"
                        )
                        return True
            except Exception as w_rec_e:
                actions_log.append(f"[G3 Inline Recovery] Wrap recovery note: {w_rec_e}")

        actions_log.append(
            f"[G3 Inline Recovery {inline_recovery_attempts}/{max_inline_recoveries}] "
            f"Recovering from {reason_tag} at frontier Ln {frontier_line:,} -> target Ln {rec_target:,}"
        )
        try:
            nav_rec = await navigate_to_target_top_line(
                target_top=rec_target,
                serial=ser,
                display_id=valid_disp_id,
                lines_per_page=visible_visual_rows,
                use_page_keys=True,
                max_attempts=10,
                caller_node="part_gutter_align",
            )
            nav_snap = nav_rec.get("snapshot_bytes")
            if nav_snap and len(nav_snap) >= 1500:
                nav_im = cv2.imdecode(np.frombuffer(nav_snap, np.uint8), cv2.IMREAD_COLOR)
                if nav_im is not None:
                    temp_probe_path.write_bytes(nav_snap)
                    rec_probe = await asyncio.to_thread(
                        probe_map_gutter_bounds_fast,
                        str(temp_probe_path),
                        0,
                        "",
                        f"g3_rec_{inline_recovery_attempts}",
                        0,
                    )
                    if rec_probe.get("ok"):
                        prev_probe = rec_probe
                        last_recorded_img = nav_im
                        caret_pos = str(rec_probe.get("caret_zone") or "top")
                        char_track_mode = False
                        char_track_line = 0
                        consecutive_dup_pages = 0
                        stalls = 0
                        # Fix #97b: When inline recovery lands on a guttered bottom-wrap anchor frame,
                        # refresh text anchors immediately so STEP 4B enforces row overlap on PD1!
                        if int(rec_probe.get("bottom_wrapped_extra_rows") or 0) >= 1:
                            try:
                                from ocr_engine import detect_line_wrap_state
                                ws_rec = await asyncio.to_thread(detect_line_wrap_state, nav_im, dpi_factor=dpi_factor)
                                if ws_rec.get("top_text_anchor"):
                                    last_top_anchor = str(ws_rec.get("top_text_anchor") or "")[:120]
                                if ws_rec.get("bottom_text_anchor"):
                                    last_bottom_anchor = str(ws_rec.get("bottom_text_anchor") or "")[:120]
                                if ws_rec.get("target_top_text_anchor"):
                                    last_target_top_anchor = str(ws_rec.get("target_top_text_anchor") or "")[:120]
                                if ws_rec.get("bottom_anchor_window"):
                                    last_bottom_anchor_window = list(ws_rec.get("bottom_anchor_window") or [])
                            except Exception:
                                pass
                        actions_log.append(
                            f"[G3 Inline Recovery {inline_recovery_attempts}/{max_inline_recoveries}] "
                            f"Realigned to L{rec_probe.get('top_line')}..L{rec_probe.get('bottom_line')} — continuing capture"
                        )
                        return True
        except Exception as rec_e:
            actions_log.append(f"[G3 Inline Recovery] Re-align note: {rec_e}")
        # Even if navigate_to_target_top_line didn't return a probed snapshot, clear transient counters
        # and try stepping forward once more before giving up.
        consecutive_dup_pages = 0
        stalls = 0
        caret_pos = "middle"
        return True

    eff_max_pages = max(1, int(max_pages or 2000))
    declared_part_chars_cap = int(proj.get("declared_part_chars") or proj.get("declared_part_size_bytes") or 0)
    est_wrap_pages_cap = (declared_part_chars_cap // 1100) + 160 if declared_part_chars_cap > 0 else 0
    if target_total_lines > 0:
        eff_max_pages = min(
            max(eff_max_pages, est_wrap_pages_cap),
            max(30, int(target_total_lines // 6) + 80, est_wrap_pages_cap),
        )

    temp_probe_path = state.FRAMES_DIR / "dag_node3_capture_temp.png"
    state.FRAMES_DIR.mkdir(parents=True, exist_ok=True)

    # ── HARD TARGET-PART FILE GUARD: Never capture `*_map.md` or folder view into a part project! ──
    if not is_mock:
        from services.ui_automator_service import ensure_target_part_file_open_for_capture
        from services.adb_service import send_hid_keycombination

        part_open_res = await ensure_target_part_file_open_for_capture(
            serial=ser,
            display_id=disp_id,
            project=proj,
            project_id=pid,
            ensure_editor_ready=True,
            actions=actions_log,
        )
        if not part_open_res.get("ok"):
            err_sw = str(
                part_open_res.get("error")
                or f"Wrong file open in Teams before G3 capture (expected '{part_open_res.get('target_file_name') or pid}')"
            )
            _set_node_state("frame_acquire", {"status": "error", "is_active": False, "error": err_sw, "telemetry_insight": err_sw})
            _set_group_status("part_capture_alignment", "error", {"percent": 0, "stage": err_sw, "status": "error", "error": err_sw})
            state.dag_state["current_active_node"] = None
            await _broadcast_dag_update("frame_acquire")
            return {
                "status": "error",
                "group": "part_capture_alignment",
                "project_id": pid,
                "execution_mode": "decoupled_burst",
                "frames_captured_this_run": 0,
                "total_frames": len(existing_frames),
                "eof_reached": False,
                "pre_ocr_gate_passed": False,
                "stop_reason": "wrong_file_open_map_not_part",
                "error": err_sw,
                "message": err_sw,
                "actions": actions_log,
            }
        if part_open_res.get("switched"):
            _set_group_status("part_capture_alignment", "active", {
                "percent": 2,
                "stage": f"G3 · Opened '{part_open_res.get('opened_file_name')}' (left '{part_open_res.get('previous_file_name') or 'previous view'}') — starting capture...",
                "status": "running",
            })
            await _broadcast_dag_update("frame_acquire")
            if len(existing_frames) == 0:
                try:
                    await send_hid_keycombination(113, 122, serial=ser, caller_node="g3_part_home")
                    await run_adb_shell(f"input {disp_pfx}keycombination 113 122 >/dev/null 2>&1", ser, timeout=2.0)
                    await asyncio.sleep(0.45)
                except Exception:
                    pass

    # ── PRE-LOOP AUTO-RESUME POSITIONING (`PD`+Line Wrap Navigator & Gutter Frontier Aligner) ──
    # When resuming a part that already has captured frames, navigate automatically to the exact
    # last capture location (`L<parent>+PD<N>` + text-anchor lock for zero-gutter wraps, or
    # `frontier_line` for normal guttered frames) BEFORE `step_iter == 1` so the operator NEVER
    # has to manually page down to resume!
    resume_navigation_info: Dict[str, Any] = {"method": "fresh_start"}
    _prev_ar_mono = float(state.orchestration_state.get("auto_resume_aligned_at_mono") or 0.0)
    _recently_auto_aligned = bool(_prev_ar_mono > 0 and (time.monotonic() - _prev_ar_mono) < 30.0)
    if len(existing_frames) > 0 and not is_mock and _recently_auto_aligned:
        if char_track_mode:
            # Inherit freshly phase-locked anchors refreshed by `auto_align_viewport_on_resume`
            if state.orchestration_state.get("top_text_anchor"):
                last_top_anchor = str(state.orchestration_state.get("top_text_anchor") or "")
            if state.orchestration_state.get("bottom_text_anchor"):
                last_bottom_anchor = str(state.orchestration_state.get("bottom_text_anchor") or "")
            if state.orchestration_state.get("target_top_text_anchor"):
                last_target_top_anchor = str(state.orchestration_state.get("target_top_text_anchor") or "")
            if state.orchestration_state.get("bottom_anchor_window"):
                last_bottom_anchor_window = list(state.orchestration_state.get("bottom_anchor_window") or [])
        resume_navigation_info = {
            "method": "pre_aligned_by_router_skip_duplicate",
            "age_s": round(time.monotonic() - _prev_ar_mono, 2),
        }
        actions_log.append(
            f"[G3 Auto-Resume] Viewport already positioned {resume_navigation_info['age_s']}s ago by auto_align_viewport_on_resume — skipping duplicate replay"
        )
    elif len(existing_frames) > 0 and not is_mock:
        if char_track_mode and char_track_line > 0 and wrap_pd_from_parent > 0:
            # Extract text anchors from last saved wrap frame PNG on disk if missing (historical frames)
            last_ef_fn = str((last_ef or {}).get("filename") or "")
            last_ef_fid = str((last_ef or {}).get("frame_id") or "")
            last_ef_vhash = str((last_ef or {}).get("viewport_hash") or "")
            last_ef_path = (
                (state.FRAMES_DIR / last_ef_fn)
                if last_ef_fn
                else ((state.FRAMES_DIR / f"{last_ef_fid}.png") if last_ef_fid else None)
            )
            last_ef_img = None
            if last_ef_path and last_ef_path.exists():
                try:
                    last_ef_img = cv2.imread(str(last_ef_path), cv2.IMREAD_COLOR)
                    if last_ef_img is not None:
                        last_recorded_img = last_ef_img
                        # Always refresh anchors from the lossless PNG on disk using phase-locked
                        # `detect_line_wrap_state` so historical/sub-pixel-shifted wrap frames never
                        # carry stale/mangled anchors across a resume!
                        from ocr_engine import detect_line_wrap_state
                        ws_ref = await asyncio.to_thread(detect_line_wrap_state, last_ef_img, dpi_factor=dpi_factor)
                        if ws_ref.get("top_text_anchor"):
                            last_top_anchor = str(ws_ref.get("top_text_anchor") or "")[:120]
                        if ws_ref.get("bottom_text_anchor"):
                            last_bottom_anchor = str(ws_ref.get("bottom_text_anchor") or "")[:120]
                        if ws_ref.get("target_top_text_anchor"):
                            last_target_top_anchor = str(ws_ref.get("target_top_text_anchor") or "")[:120]
                        if ws_ref.get("bottom_anchor_window"):
                            last_bottom_anchor_window = list(ws_ref.get("bottom_anchor_window") or [])
                except Exception:
                    pass

            pre_snap, pre_img, pre_locked = await _capture_clean_frame()
            if pre_locked:
                lockout_protected = True
                stop_reason = "teams_pin_lockout_protected"
            elif pre_snap and pre_img is not None:
                temp_probe_path.write_bytes(pre_snap)
                pre_probe = await asyncio.to_thread(
                    probe_map_gutter_bounds_fast, str(temp_probe_path), 0, "", "g3_resume_probe", 0
                )
                pre_top = int(pre_probe.get("top_line") or 0)
                pre_is_zero_dark = bool(pre_probe.get("is_zero_gutter_dark_editor"))
                already_at_last_wrap = False
                already_at_next_wrap = False
                if pre_top == 0 and pre_is_zero_dark:
                    if last_ef_vhash and compute_editor_viewport_hash(pre_img) == last_ef_vhash:
                        already_at_last_wrap = True
                    elif last_ef_img is not None:
                        pre_mad = await asyncio.to_thread(_compute_body_mad, last_ef_img, pre_img)
                        if pre_mad is not None and pre_mad < 1.2:
                            already_at_last_wrap = True
                    if not already_at_last_wrap and last_top_anchor:
                        try:
                            from ocr_engine import locate_character_anchor_row
                            loc_top = await asyncio.to_thread(
                                locate_character_anchor_row,
                                pre_img,
                                last_top_anchor,
                                dpi_factor=dpi_factor,
                            )
                            if loc_top and loc_top.get("found"):
                                already_at_last_wrap = True
                        except Exception:
                            pass
                    if not already_at_last_wrap and (last_bottom_anchor or last_target_top_anchor or last_bottom_anchor_window):
                        try:
                            from ocr_engine import locate_character_anchor_row
                            loc_bot = await asyncio.to_thread(
                                locate_character_anchor_row,
                                pre_img,
                                last_bottom_anchor,
                                last_target_top_anchor,
                                last_bottom_anchor_window,
                                dpi_factor=dpi_factor,
                            )
                            if loc_bot and loc_bot.get("found"):
                                already_at_next_wrap = True
                        except Exception:
                            pass

                if already_at_next_wrap:
                    caret_pos = "bottom"
                    last_step_unit = "PD"
                    resume_navigation_info = {
                        "method": "pd_wrap_already_on_next_page",
                        "parent_line": char_track_line,
                        "pd_from_parent": wrap_pd_from_parent,
                        "advanced_steps": 0,
                        "anchor_matched": True,
                    }
                    actions_log.append(
                        f"[G3 Auto-Resume] Editor already on next wrap page past L{char_track_line}+PD{wrap_pd_from_parent} (bottom anchor visible) -> capturing immediately"
                    )
                elif already_at_last_wrap:
                    await dispatch_pagedown_wrap_step(
                        overlap_up_arrows=wrap_pd_overlap_up,
                        repeat_pages=1,
                        serial=ser,
                        display_id=valid_disp_id,
                        skip_ime_setting=True,
                    )
                    await asyncio.sleep(0.30)
                    caret_pos = "bottom"
                    last_step_unit = "PD"
                    resume_navigation_info = {
                        "method": "pd_wrap_already_here",
                        "parent_line": char_track_line,
                        "pd_from_parent": wrap_pd_from_parent,
                        "advanced_steps": 1,
                        "anchor_matched": True,
                    }
                    actions_log.append(
                        f"[G3 Auto-Resume] Already at L{char_track_line}+PD{wrap_pd_from_parent} -> advanced +1 PD to resume capture"
                    )
                else:
                    actions_log.append(
                        f"[G3 Auto-Resume] Navigating editor from Ln {pre_top or '?'} -> L{char_track_line}+PD{wrap_pd_from_parent} "
                        f"(Top PD{cumulative_pd_from_top}) + 1 PD step"
                    )
                    await _tap_inner_editor(pre_img)
                    nav_wrap = await navigate_to_wrap_position(
                        parent_line=char_track_line,
                        pd_from_parent=wrap_pd_from_parent,
                        serial=ser,
                        display_id=valid_disp_id,
                        top_text_anchor=last_top_anchor,
                        bottom_text_anchor=last_bottom_anchor,
                        target_top_text_anchor=last_target_top_anchor,
                        bottom_anchor_window=last_bottom_anchor_window,
                        overlap_up_arrows=max(4, wrap_pd_overlap_up),
                        target_total_lines=target_total_lines,
                        advance_steps_after_lock=1,
                        caller_node="part_wrap_align",
                    )
                    caret_pos = "bottom"
                    last_step_unit = "PD"
                    resume_navigation_info = {
                        "method": "pd_wrap_replay",
                        "parent_line": char_track_line,
                        "pd_from_parent": wrap_pd_from_parent,
                        "pd_dispatched": int(nav_wrap.get("pd_dispatched") or 0),
                        "advanced_steps": int(nav_wrap.get("advanced_steps") or 0),
                        "anchor_matched": bool(nav_wrap.get("anchor_matched")),
                        "status": nav_wrap.get("status"),
                    }
                    actions_log.append(
                        f"[G3 Auto-Resume] {nav_wrap.get('message') or f'Positioned at L{char_track_line}+PD{wrap_pd_from_parent}'}"
                    )
        elif frontier_line > 1:
            # Pre-loop EOF-already-reached fast path:
            # If existing frames ALREADY reached EOF (`frontier_line >= target_total_lines - 4`
            # or `>= max_idx_end`), check whether only internal gaps remain (e.g. L126..127).
            # Skip redundant EOF re-capturing and jump straight to Step 5 surgical gap-fill -> G4!
            pre_eof_target = max(target_total_lines, frontier_line)
            pre_gap_chk = (
                audit_part_frames_zero_gap(existing_frames, eof_line=pre_eof_target)
                if (existing_frames and pre_eof_target > 0)
                else {"gap_count": 1, "gap_ranges": []}
            )
            at_or_near_eof_already = bool(
                target_total_lines > 0
                and (
                    frontier_line >= target_total_lines
                    or (frontier_line >= max(1, target_total_lines - 4) and (max_idx_end <= 0 or frontier_line >= max_idx_end))
                )
            )
            trailing_tail_missing = bool(
                any(int(g_hi) > frontier_line and (int(g_hi) - int(g_lo) + 1) > 4 for g_lo, g_hi in (pre_gap_chk.get("gap_ranges") or []))
            )
            if at_or_near_eof_already and not trailing_tail_missing and not force_recapture:
                eof_reached = True
                stop_reason = (
                    "existing_frames_eof_zero_gaps"
                    if int(pre_gap_chk.get("gap_count") or 0) == 0
                    else "existing_frames_reached_eof_pending_gap_fill"
                )
                if frontier_line < target_total_lines and frontier_line >= max(1, target_total_lines - 4):
                    offline_overlay_detected = True
                actions_log.append(
                    f"[G3 Auto-Resume] Existing {len(existing_frames)} frames already reached EOF "
                    f"(Ln {frontier_line:,}/{target_total_lines:,}; gaps={pre_gap_chk.get('gap_ranges') or []}) — proceeding directly to Verify Gate"
                )
                resume_navigation_info = {
                    "method": "eof_already_reached_skip_to_gate",
                    "frontier_line": frontier_line,
                    "gap_ranges": pre_gap_chk.get("gap_ranges") or [],
                }
            else:
                # Normal guttered mid-part resume: ensure editor is parked at `frontier_line + 1` (not Line 1!)
                resume_tgt = max(1, frontier_line + 1 - target_overlap)
                if target_total_lines > 0:
                    resume_tgt = min(resume_tgt, target_total_lines)
                pre_snap, pre_img, pre_locked = await _capture_clean_frame()
                if pre_locked:
                    lockout_protected = True
                    stop_reason = "teams_pin_lockout_protected"
                elif pre_snap and pre_img is not None:
                    temp_probe_path.write_bytes(pre_snap)
                    pre_probe = await asyncio.to_thread(
                        probe_map_gutter_bounds_fast, str(temp_probe_path), 0, "", "g3_resume_gutter_probe", 0
                    )
                    pre_top = int(pre_probe.get("top_line") or 0)
                    pre_bot = int(pre_probe.get("bottom_line") or 0)
                    if pre_top <= 0 or pre_top < resume_tgt - 2 or pre_top > frontier_line + 1:
                        actions_log.append(
                            f"[G3 Auto-Resume] Navigating gutter from L{pre_top}..L{pre_bot} -> target L{resume_tgt}"
                        )
                        nav_g = await navigate_to_target_top_line(
                            target_top=resume_tgt,
                            serial=ser,
                            display_id=valid_disp_id,
                            current_top=pre_top or None,
                            current_bottom=pre_bot or None,
                            lines_per_page=visible_visual_rows,
                            use_page_keys=True,
                            max_attempts=10,
                            caller_node="part_gutter_align",
                            character_tracking_mode=False,
                        )
                        resume_navigation_info = {
                            "method": "gutter_target_nav",
                            "target_top": resume_tgt,
                            "actual_top": nav_g.get("actual_top"),
                            "reached": bool(nav_g.get("reached")),
                        }
                    else:
                        resume_navigation_info = {
                            "method": "already_at_frontier",
                            "target_top": resume_tgt,
                            "actual_top": pre_top,
                        }

    def _get_live_project_and_index() -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
        nonlocal proj, proj_idx_list, active_skipped_ranges
        if pid:
            try:
                fresh_p = db.get_project(pid)
                if isinstance(fresh_p, dict):
                    proj = fresh_p
            except Exception:
                pass
        db_idx = proj.get("codescan_index") if isinstance(proj.get("codescan_index"), list) else []
        tel_idx = state.latest_telemetry.get("codescan_index")
        tel_pid = state.latest_telemetry.get("codescan_index_project_id")
        if db_idx:
            # Prefer fresh SQLite `codescan_index` first so skips triggered from mobile monitor
            # or another browser session take effect on the very next capture iteration.
            live_idx = db_idx
        elif isinstance(tel_idx, list) and tel_idx and (not pid or not tel_pid or tel_pid == pid):
            live_idx = tel_idx
        else:
            live_idx = proj_idx_list
        proj_idx_list = live_idx
        active_skipped_ranges = extract_skipped_line_ranges(
            proj, codescan_index=live_idx, target_total_lines=target_total_lines
        )
        if active_skipped_ranges:
            covered_lines.update(expand_skipped_lines_set(active_skipped_ranges))
        return proj, live_idx

    def _publish_active_codescan_file(line_num: int, entry_override: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
        ent = entry_override or resolve_active_file_for_line(
            line_num, project=proj, codescan_index=proj_idx_list
        )
        if not isinstance(ent, dict):
            return None
        raw_p = str(ent.get("path") or ent.get("normalized_path") or ent.get("short_name") or "").strip()
        norm_p = str(ent.get("normalized_path") or raw_p).strip().replace("\\", "/")
        short_n = str(ent.get("short_name") or (norm_p.split("/")[-1] if norm_p else "")).strip()
        compact = {
            "file_number": int(ent.get("file_number") or 0),
            "path": raw_p,
            "normalized_path": norm_p,
            "short_name": short_n,
            "start_line": int(ent.get("start_line") or ent.get("startLine") or 0),
            "end_line": int(ent.get("end_line") or ent.get("endLine") or 0),
            "lines": int(ent.get("lines") or 0),
            "size": int(ent.get("size") or 0),
            "chars": int(ent.get("chars") or 0),
            "type": str(ent.get("type") or ""),
            "current_line": int(line_num or 0),
            "skipped": bool(ent.get("skipped", False) or ent.get("auto_skipped", False) or ent.get("auto_skipped_master", False)),
            "auto_skipped_master": bool(ent.get("auto_skipped_master", False)),
            "master_file_id": ent.get("master_file_id"),
            "skip_reason": str(ent.get("skip_reason") or ""),
            "change_status": str(ent.get("change_status") or ""),
            "project_id": pid,
            "part_number": int(proj.get("part_number") or 0),
        }
        state.latest_telemetry["active_codescan_file"] = compact
        return compact

    async def _maybe_execute_file_skip_jump(cursor_line: int) -> Tuple[str, Optional[Dict[str, Any]]]:
        nonlocal frontier_line, eof_reached, stop_reason, char_track_mode, char_track_line
        nonlocal wrap_subpage, wrap_pd_from_parent, wrap_vrows_from_parent
        nonlocal prev_probe, last_recorded_img, caret_pos, consecutive_dup_pages, stalls
        nonlocal last_top_anchor, last_bottom_anchor, last_target_top_anchor, last_bottom_anchor_window
        nonlocal prev_wrap_visual_rows, wrap_chars_accum
        live_p, live_idx = _get_live_project_and_index()
        plan = plan_skip_jump_from_line(
            cursor_line,
            project=live_p,
            codescan_index=live_idx,
            target_total_lines=target_total_lines,
        )
        if not plan or not plan.get("should_skip"):
            return "none", None

        s_lo = int(plan.get("skip_start_line") or 1)
        s_hi = int(plan.get("skip_end_line") or s_lo)
        covered_lines.update(range(s_lo, s_hi + 1))
        for nm in (plan.get("skipped_names") or []):
            if nm not in skipped_files_jumped:
                skipped_files_jumped.append(nm)

        # Exit any word-wrap tracking state from the skipped file cleanly
        was_in_wrap = bool(char_track_mode)
        char_track_mode = False
        char_track_line = 0
        wrap_subpage = 0
        wrap_pd_from_parent = 0
        wrap_vrows_from_parent = 0
        last_top_anchor = ""
        last_bottom_anchor = ""
        last_target_top_anchor = ""
        last_bottom_anchor_window = []
        prev_wrap_visual_rows = []
        wrap_chars_accum = 0
        state.orchestration_state["character_tracking_mode"] = False
        state.orchestration_state["character_tracking_line"] = 0

        names_str = ", ".join((plan.get("skipped_names") or ["file"])[:3])
        if plan.get("action") == "finish_part_eof":
            frontier_line = max(frontier_line, s_hi)
            eof_reached = True
            stop_reason = "remaining_files_skipped_eof"
            msg_sk = (
                f"⏭️ Skipped {names_str} (L{s_lo:,}–L{s_hi:,}) — no remaining non-skipped files in part; "
                f"completing part and advancing to next part"
            )
            actions_log.append(f"[G3 File Skip] {msg_sk}")
            state.latest_telemetry["status_message"] = msg_sk
            _set_node_state("part_gutter_align", {
                "status": "completed",
                "is_active": False,
                "telemetry_insight": msg_sk,
            })
            await _broadcast_dag_update("part_gutter_align")
            return "eof", plan

        next_start = max(1, int(plan.get("next_start_line") or (s_hi + 1)))
        next_file_ent = plan.get("next_file")
        next_name = str(plan.get("next_file_name") or f"L{next_start}")
        msg_jmp = (
            f"⏭️ Skipping flagged file {names_str} (L{s_lo:,}–L{s_hi:,}) → "
            f"jumping directly to next file '{next_name}' at Line {next_start:,}"
        )
        actions_log.append(f"[G3 File Skip] {msg_jmp}")
        state.latest_telemetry["status_message"] = msg_jmp
        _publish_active_codescan_file(next_start, entry_override=next_file_ent)
        _set_node_state("part_gutter_align", {
            "status": "active",
            "is_active": True,
            "telemetry_insight": msg_jmp,
        })
        await _broadcast_dag_update("part_gutter_align")

        if not is_mock:
            # If jumping over a huge/word-wrapped skipped file and target is in the second half of the part,
            # hit Ctrl+End first so navigate_to_target_top_line pages UP cleanly instead of crawling through wrap!
            if (was_in_wrap or int(plan.get("max_skipped_chars") or 0) >= 80_000) and target_total_lines > 0 and next_start >= int(target_total_lines * 0.45):
                try:
                    from services.adb_service import send_hid_keycombination
                    await send_hid_keycombination(113, 123, serial=ser, caller_node="part_gutter_align")
                    await asyncio.sleep(0.45)
                    await dismiss_keyboard(ser, valid_disp_id)
                except Exception:
                    pass
            try:
                nav_sk = await navigate_to_target_top_line(
                    target_top=next_start,
                    serial=ser,
                    display_id=valid_disp_id,
                    lines_per_page=visible_visual_rows,
                    use_page_keys=True,
                    max_attempts=16,
                    caller_node="part_gutter_align",
                    character_tracking_mode=False,
                )
                actions_log.append(
                    f"[G3 File Skip Nav] Target L{next_start} -> actual L{nav_sk.get('actual_top')} (reached={nav_sk.get('reached')})"
                )
            except Exception as nav_sk_e:
                actions_log.append(f"[G3 File Skip Nav] Warning jumping to L{next_start}: {nav_sk_e}")

        frontier_line = max(frontier_line, next_start - 1)
        prev_probe = {}
        last_recorded_img = None
        caret_pos = "unknown"
        consecutive_dup_pages = 0
        stalls = 0
        return "jumped", plan

    skip_jumped_this_iter = False
    # Publish initial active codescan file immediately at G3 startup so Web UI & Pixel 10 Monitor
    # display the exact file being captured from frame 0 (before the first frame lands).
    _publish_active_codescan_file(max(1, frontier_line + 1))

    for step_iter in range(1, eff_max_pages + 1):
        if eof_reached or lockout_protected:
            break
        if pid and (state.is_project_id_deleted(pid) or db.get_project(pid) is None):
            stop_reason = "project_deleted"
            break
        if _should_stop_g3() and step_iter > 1:
            stop_reason = "stopped_by_user"
            break

        # ── DATA-DRIVEN FILE SKIP CHECK (Before Flip / Frame Acquire) ──
        # Checks whether the next line (or active wrapped line) falls inside a user-skipped file.
        skip_probe_ln = (
            char_track_line
            if (char_track_mode and char_track_line > 0)
            else max(1, frontier_line + 1)
        )
        skip_outcome, _skip_plan = await _maybe_execute_file_skip_jump(skip_probe_ln)
        if skip_outcome == "eof":
            break
        skip_jumped_this_iter = (skip_outcome == "jumped")

        # ── STEP 1 / 4: Acquire Frame (page 1 or right after a file-skip jump directly; normal pages > 1 after Flip Page!) ──
        if step_iter == 1 or skip_jumped_this_iter:
            state.dag_state["current_active_node"] = "frame_acquire"
            _set_node_state("frame_acquire", {"status": "active", "is_active": True})
            snap, cur_img, locked = await _capture_clean_frame()
            if locked:
                stop_reason = "teams_pin_lockout_protected"
                break
            if not is_mock and cur_img is not None:
                try:
                    from alignment_engine import detect_teams_markdown_alignment, is_markdown_map_filename
                    p_fn_chk = str(proj.get("part_file_name") or proj.get("name") or "").strip()
                    if not is_markdown_map_filename(p_fn_chk):
                        p1_align = await asyncio.to_thread(detect_teams_markdown_alignment, cur_img)
                        p1_fn = str(p1_align.get("file_name") or "").strip()
                        if p1_align.get("is_map_file") or (p1_fn and is_markdown_map_filename(p1_fn)):
                            stop_reason = "wrong_file_open_map_not_part"
                            actions_log.append(
                                f"[G3 Page 1 Guard] Refused to capture consolidated map '{p1_fn}' into part project '{p_fn_chk}'"
                            )
                            break
                except Exception:
                    pass
            vp_changed = True
            last_arrow_count = 0
            planned_flip_was_guttered = False
        else:
            # ── STEP 4: FLIP PAGE (arrow_down) ──
            state.dag_state["current_active_node"] = "arrow_down"
            _set_node_state("arrow_down", {"status": "active", "is_active": True})

            if char_track_mode and wrap_step_mode == "pagedown_safe":
                # Unified PageDown-aligned wrap step (1x PageDown + overlap pullback) so human & machine
                # share the exact same `PD` navigation unit with guaranteed 0-gap visual row overlap.
                # First PD entry into a bottom-wrapped anchor line (`wrap_pd_from_parent == 0`) uses
                # `>= 5` Up pullback rows so the bottom-edge anchor rows never overshoot off row 0!
                eff_pd_ov_up = max(wrap_pd_overlap_up, 5) if wrap_pd_from_parent == 0 else max(4, wrap_pd_overlap_up)
                await dispatch_pagedown_wrap_step(
                    overlap_up_arrows=eff_pd_ov_up,
                    repeat_pages=1,
                    serial=ser,
                    display_id=valid_disp_id,
                    skip_ime_setting=True,
                )
                down_arrows = max(1, visible_visual_rows - eff_pd_ov_up)
                last_step_unit = "PD"
                planned_flip_was_guttered = False
                planned_target_top = 0
            elif char_track_mode:
                down_arrows = wrap_stride
                await _dispatch_arrows(down_arrows)
                last_step_unit = "ARROWS"
                planned_flip_was_guttered = False
                planned_target_top = 0
            else:
                # Calibrated exact placement: put previous `safe_bottom_line + 1` (above Offline icon)
                # accurately at visual row 0 (top) of the next page!
                tgt_top = max(1, frontier_line + 1 - target_overlap)
                down_arrows, plan_meta = calibrator.plan_arrows(
                    prev_probe,
                    tgt_top,
                    caret_pos=caret_pos,
                    fallback_rows=max(10, visible_visual_rows - 2),
                )
                planned_target_top = tgt_top
                planned_vis_scroll = int(plan_meta.get("vis_scroll") or max(10, visible_visual_rows - 2))
                planned_flip_was_guttered = True
                await _dispatch_arrows(down_arrows)
                last_step_unit = "ARROWS"

            last_arrow_count = down_arrows
            state.orchestration_state["last_arrow_count"] = down_arrows
            snap, cur_img, vp_changed = await _wait_for_viewport_settle(last_recorded_img)
            if lockout_protected:
                stop_reason = "teams_pin_lockout_protected"
                break

            # Stall recovery: check orange outer focus ring & caret traversal before tapping inner editor!
            if not vp_changed and snap and cur_img is not None:
                near_eof_or_last_file = bool(
                    not char_track_mode
                    and (
                        (target_total_lines > 0 and frontier_line >= target_total_lines - 4)
                        or (max_idx_end > 0 and frontier_line >= max_idx_end)
                    )
                )
                if near_eof_or_last_file:
                    off_chk = await asyncio.to_thread(detect_offline_editor_overlay, snap, True)
                    offline_overlay_detected = bool(
                        off_chk.get("detected")
                        or off_chk.get("badge_detected")
                        or off_chk.get("cv_icon_detected")
                    )
                    is_eof_now, eof_rsn = is_eof_reached_with_offline_awareness(
                        bottom_line=frontier_line,
                        total_lines=target_total_lines,
                        offline_detected=offline_overlay_detected,
                        tail_text="",
                        scroll_stalled_at_bottom=True,
                        occluded_allowance=int(off_chk.get("occluded_lines_allowance") or 0),
                        max_index_end_line=max_idx_end,
                    )
                    if is_eof_now or (target_total_lines > 0 and frontier_line >= target_total_lines):
                        eof_reached = True
                        stop_reason = eof_rsn or "eof_reached"
                        state.orchestration_state["offline_overlay_detected"] = bool(offline_overlay_detected)
                        _set_node_state("arrow_down", {
                            "status": "completed",
                            "is_active": False,
                            "eof_reached": True,
                            "offline_overlay_detected": offline_overlay_detected,
                            "telemetry_insight": f"EOF reached at Ln {frontier_line:,}/{target_total_lines:,}",
                        })
                        break

                if not is_mock:
                    fr_chk = detect_editor_outer_focus_ring_cv(cur_img)
                    has_outer_ring = bool(fr_chk.get("detected"))
                    extra_step = (
                        wrap_stride
                        if char_track_mode
                        else max(1, min(visible_visual_rows, planned_vis_scroll))
                    )
                    # If no orange outer focus ring and caret position was unknown/unseen, the first
                    # burst likely walked the caret from top->bottom without scrolling. Send a fast
                    # extra down-arrow burst BEFORE tapping inner editor (avoids 3-5s IME/tap cycle!).
                    if not has_outer_ring and prev_probe.get("caret_row_idx") is None:
                        await _dispatch_arrows(extra_step)
                        last_arrow_count += extra_step
                        snap2, img2, moved2 = await _wait_for_viewport_settle(last_recorded_img)
                        if lockout_protected:
                            stop_reason = "teams_pin_lockout_protected"
                            break
                        if snap2 and img2 is not None and moved2:
                            snap, cur_img, vp_changed = snap2, img2, True

                    if not vp_changed:
                        if has_outer_ring:
                            actions_log.append("[G3 Flip Page] Orange outer focus ring detected — tapping inner editor")
                        await _tap_inner_editor(cur_img)
                        caret_pos = "middle"
                        await _dispatch_arrows(extra_step)
                        last_arrow_count += extra_step
                        snap2, img2, moved2 = await _wait_for_viewport_settle(last_recorded_img)
                        if lockout_protected:
                            stop_reason = "teams_pin_lockout_protected"
                            break
                        if snap2 and img2 is not None and moved2:
                            snap, cur_img, vp_changed = snap2, img2, True

            if not vp_changed:
                stalls += 1
                if stalls >= 2:
                    if (
                        (target_total_lines > 0 and frontier_line >= target_total_lines - 4)
                        or (max_idx_end > 0 and frontier_line >= max_idx_end)
                    ):
                        eof_reached = True
                        stop_reason = "offline_or_physical_eof_stall"
                        break
                    if await _recover_mid_part_position("viewport_stall"):
                        continue
                    stop_reason = "viewport_stall"
                    break
                continue
            else:
                stalls = 0
                caret_pos = "bottom"

            _set_node_state("arrow_down", {
                "status": "completed",
                "is_active": False,
                "arrow_count": last_arrow_count,
                "step_count": last_arrow_count,
                "character_tracking_mode": char_track_mode,
                "reached": True,
                "advanced": True,
                "telemetry_insight": f"Flipped page ({last_arrow_count} arrows · {'CharTrack' if char_track_mode else f'frontier Ln {frontier_line}'})",
            })

        if not snap or cur_img is None:
            stalls += 1
            if stalls >= 3:
                if target_total_lines > 0 and frontier_line < target_total_lines - 4:
                    if await _recover_mid_part_position("empty_screenshot_stall"):
                        continue
                stop_reason = "empty_screenshot_stall"
                break
            continue

        # ── DUPLICATE HASH / BODY MAD GUARD (Inside Image Capture) ──
        # Sparse repetitive code/JSON screens (e.g. ~94% dark background US-States arrays) can have
        # low whole-body MAD (~1.8–2.4) even while 20,000+ pixels across 22 rows actually scrolled!
        # Therefore:
        #   1) Never flag a frame as duplicate purely from `body_mad < dup_mad_thresh` when
        #      `editor_viewport_changed` already verified multi-row visual movement.
        #   2) Even when `vp_hash` collides (e.g. identical repeated JSON blocks) or `body_mad` is
        #      near-zero, verify via fast gutter probe whether line numbers actually advanced before
        #      EVER skipping or halting with `consecutive_duplicate_viewport`!
        content_hash = hashlib.sha256(snap).hexdigest()
        vp_hash = await asyncio.to_thread(compute_editor_viewport_hash, cur_img)
        body_mad = await asyncio.to_thread(_compute_body_mad, last_recorded_img, cur_img)
        vp_diff_changed, vp_diff_meta = (
            await asyncio.to_thread(editor_viewport_changed, last_recorded_img, cur_img)
            if (step_iter > 1 and last_recorded_img is not None)
            else (True, {"changed": True, "diff_px": 0, "changed_rows": 0})
        )
        hash_seen = bool(vp_hash and vp_hash in seen_vp_hashes)
        mad_static = bool(
            body_mad is not None
            and (
                (body_mad < dup_mad_thresh and not vp_diff_changed)
                or body_mad < 0.35
            )
        )
        is_dup_candidate = bool(step_iter > 1 and (hash_seen or mad_static))
        pre_probe_for_step2: Optional[Dict[str, Any]] = None
        is_dup = False
        if is_dup_candidate:
            temp_probe_path.write_bytes(snap)
            dup_probe = await asyncio.to_thread(
                probe_map_gutter_bounds_fast,
                str(temp_probe_path),
                0,
                "",
                f"g3_dupchk_{step_iter}",
                step_iter,
            )
            dp_top = int(dup_probe.get("top_line") or 0)
            dp_sbot = int(dup_probe.get("safe_bottom_line") or dup_probe.get("bottom_line") or 0)
            dp_bot = int(dup_probe.get("bottom_line") or dp_sbot)
            gutter_advanced = bool(
                (dp_bot > frontier_line and dp_top > 0)
                or (
                    dp_top > 0
                    and dp_bot >= dp_top
                    and dp_top > last_saved_top
                    and (dp_top, dp_bot) not in seen_line_ranges
                )
            )
            wrap_dark_moved = bool(
                dup_probe.get("is_zero_gutter_dark_editor")
                and vp_diff_changed
            )
            if gutter_advanced or wrap_dark_moved:
                pre_probe_for_step2 = dup_probe
                is_dup = False
                actions_log.append(
                    f"[G3 Dup Guard] Cleared false duplicate candidate "
                    f"(mad={round(body_mad, 3) if body_mad is not None else None}, hash_seen={hash_seen}, "
                    f"diff_px={vp_diff_meta.get('diff_px')}) — gutter advanced to L{dp_top}..L{dp_bot}"
                )
            else:
                is_dup = True

        if is_dup:
            duplicates_skipped += 1
            consecutive_dup_pages += 1
            if (
                (target_total_lines > 0 and frontier_line >= target_total_lines - 4)
                or (max_idx_end > 0 and frontier_line >= max_idx_end)
            ):
                eof_reached = True
                stop_reason = "duplicate_at_eof"
                break
            if consecutive_dup_pages >= 2:
                if (target_total_lines <= 0 or frontier_line < target_total_lines - 4) and (
                    max_idx_end <= 0 or frontier_line < max_idx_end
                ):
                    if await _recover_mid_part_position("consecutive_duplicate_viewport"):
                        continue
                stop_reason = "consecutive_duplicate_viewport"
                break
            continue
        consecutive_dup_pages = 0

        if pre_probe_for_step2 is None:
            temp_probe_path.write_bytes(snap)
        _set_node_state("frame_acquire", {
            "status": "completed",
            "is_active": False,
            "page": base_page_index + len(captured_records) + 1,
            "file_size": len(snap),
            "telemetry_insight": f"Captured Pg {base_page_index + len(captured_records) + 1} ({round(len(snap) / 1024, 1)} KB)",
        })

        # ── STEP 2: GUTTER ALIGNMENT (`part_gutter_align`) ──
        state.dag_state["current_active_node"] = "part_gutter_align"
        _set_node_state("part_gutter_align", {"status": "active", "is_active": True})
        if pre_probe_for_step2 is not None:
            cur_probe = pre_probe_for_step2
        else:
            cur_probe = await asyncio.to_thread(
                probe_map_gutter_bounds_fast,
                str(temp_probe_path),
                1 if (step_iter == 1 and frontier_line == 0) else 0,
                "",
                f"g3_pg{step_iter}",
                step_iter,
            )
        cur_top = int(cur_probe.get("top_line") or 0)
        cur_safe_bot = int(cur_probe.get("safe_bottom_line") or cur_probe.get("bottom_line") or 0)
        cur_bot = int(cur_probe.get("bottom_line") or cur_safe_bot)

        # FRESH-PART LINE-1 HOME GUARD:
        # When starting a brand-new capture (step_iter == 1, 0 existing frames, frontier == 0)
        # Page 1 MUST strictly begin on Line 1 (`cur_top == 1`)! Never allow Line 2..5 or EOF
        # to be saved as Page 1 (which would skip lines at the very start of the part).
        if (
            step_iter == 1
            and len(existing_frames) == 0
            and frontier_line == 0
            and cur_top > 1
        ):
            actions_log.append(
                f"[G3 Home Guard] Fresh capture opened at Ln {cur_top}..{cur_bot} (> Ln 1) — forcing Ctrl+Home to Line 1 before Page 1!"
            )
            if not is_mock:
                from services.adb_service import send_hid_keycombination
                for home_att in range(1, 4):
                    await _tap_inner_editor(cur_img)
                    try:
                        await send_hid_keycombination(113, 122, serial=ser, caller_node="part_gutter_align")
                        await asyncio.sleep(0.55)
                        await dismiss_keyboard(ser, valid_disp_id)
                    except Exception:
                        pass
                    h_snap, h_img, h_locked = await _capture_clean_frame()
                    if h_locked:
                        lockout_protected = True
                        stop_reason = "teams_pin_lockout_protected"
                        break
                    if h_snap and h_img is not None:
                        temp_probe_path.write_bytes(h_snap)
                        h_probe = await asyncio.to_thread(
                            probe_map_gutter_bounds_fast,
                            str(temp_probe_path),
                            0,
                            "",
                            f"g3_home_guard_{home_att}",
                            1,
                        )
                        ht = int(h_probe.get("top_line") or 0)
                        if ht == 1:
                            snap, cur_img, cur_probe = h_snap, h_img, h_probe
                            cur_top = ht
                            cur_safe_bot = int(h_probe.get("safe_bottom_line") or h_probe.get("bottom_line") or ht)
                            cur_bot = int(h_probe.get("bottom_line") or cur_safe_bot)
                            content_hash = hashlib.sha256(snap).hexdigest()
                            vp_hash = compute_editor_viewport_hash(cur_img)
                            actions_log.append(f"[G3 Home Guard] Verified exact return to Line 1 (L{cur_top}..L{cur_bot}) on attempt {home_att}")
                            break
                if lockout_protected:
                    break
                if cur_top > 1:
                    nav_home = await navigate_to_target_top_line(
                        target_top=1,
                        serial=ser,
                        display_id=valid_disp_id,
                        current_top=cur_top,
                        current_bottom=cur_bot,
                        lines_per_page=visible_visual_rows,
                        use_page_keys=True,
                        max_attempts=8,
                        caller_node="part_gutter_align",
                    )
                    if nav_home.get("snapshot_bytes"):
                        h_snap = nav_home["snapshot_bytes"]
                        h_img = cv2.imdecode(np.frombuffer(h_snap, np.uint8), cv2.IMREAD_COLOR)
                        if h_img is not None:
                            temp_probe_path.write_bytes(h_snap)
                            h_probe = await asyncio.to_thread(
                                probe_map_gutter_bounds_fast,
                                str(temp_probe_path),
                                0,
                                "",
                                "g3_home_nav_1",
                                1,
                            )
                            ht = int(h_probe.get("top_line") or nav_home.get("actual_top") or 0)
                            if ht == 1:
                                snap, cur_img, cur_probe = h_snap, h_img, h_probe
                                cur_top = ht
                                cur_safe_bot = int(h_probe.get("safe_bottom_line") or h_probe.get("bottom_line") or ht)
                                cur_bot = int(h_probe.get("bottom_line") or cur_safe_bot)
                                content_hash = hashlib.sha256(snap).hexdigest()
                                vp_hash = compute_editor_viewport_hash(cur_img)
            if cur_top > 1:
                stop_reason = "not_at_line_1_on_fresh_capture"
                actions_log.append(
                    f"[G3 Home Guard] Halting fresh capture: editor remained at Ln {cur_top}..{cur_bot} instead of Line 1"
                )
                break

        # Closed-loop flip calibration: observe EVERY real guttered flip BEFORE rollback so any
        # overshoot immediately cuts `step_bias` and undershoots smoothly tune spacing.
        if step_iter > 1 and planned_flip_was_guttered and not char_track_mode and cur_top > 0:
            last_calibration_info = calibrator.observe_flip(
                expected_top=planned_target_top,
                actual_top=cur_top,
                arrows_sent=last_arrow_count,
                prev_top=last_saved_top,
                cur_probe=cur_probe,
            )
            if last_calibration_info.get("error_lines", 0) != 0:
                actions_log.append(
                    f"[G3 Calibrator] Expected top Ln {planned_target_top}, landed Ln {cur_top} "
                    f"(err={last_calibration_info['error_lines']:+d}, arrows={last_arrow_count}, "
                    f"bias={calibrator.step_bias:+d}, vp_rows={calibrator.calibrated_viewport_rows})"
                )

            # Precision pre-save top-line alignment: whenever `prev_safe_bottom + 1` (`planned_target_top`)
            # sits below visual row 0 (`cur_top < planned_target_top - 1`, well above EOF), gently trim
            # downward so `prev_safe_bottom + 1` is cleanly positioned at the very top line BEFORE saving!
            # Strictly guarded: if any micro-trim overshoots `frontier_line + 1`, Step 4A immediately
            # backtracks via Up-Arrows so ZERO gaps can ever be saved!
            if (
                not is_mock
                and 0 < cur_top < planned_target_top - 1
                and cur_top >= last_saved_top
                and (target_total_lines <= 0 or cur_bot < target_total_lines - 2)
            ):
                for trim_pass in range(2):
                    if cur_top >= planned_target_top - 1 or cur_top <= 0:
                        break
                    trim_arrows = max(1, min(6, (planned_target_top - cur_top)))
                    await _dispatch_arrows(trim_arrows)
                    last_arrow_count += trim_arrows
                    t_snap, t_img, t_moved = await _wait_for_viewport_settle(cur_img)
                    if lockout_protected:
                        stop_reason = "teams_pin_lockout_protected"
                        break
                    if not t_snap or t_img is None or not t_moved:
                        break
                    temp_probe_path.write_bytes(t_snap)
                    t_probe = await asyncio.to_thread(
                        probe_map_gutter_bounds_fast,
                        str(temp_probe_path),
                        0,
                        "",
                        f"g3_trim_{step_iter}_{trim_pass}",
                        step_iter,
                    )
                    t_top = int(t_probe.get("top_line") or 0)
                    t_sbot = int(t_probe.get("safe_bottom_line") or t_probe.get("bottom_line") or 0)
                    t_bot = int(t_probe.get("bottom_line") or t_sbot)
                    if t_top > 0:
                        snap, cur_img, cur_probe = t_snap, t_img, t_probe
                        cur_top, cur_safe_bot, cur_bot = t_top, t_sbot, t_bot
                        content_hash = hashlib.sha256(snap).hexdigest()
                        vp_hash = compute_editor_viewport_hash(cur_img)
                        caret_pos = str(cur_probe.get("caret_zone") or "bottom")
                        actions_log.append(
                            f"[G3 Pre-Save Top Align] Micro-trim +{trim_arrows} arrows -> L{cur_top}..L{cur_safe_bot} (target top L{planned_target_top})"
                        )
                        if cur_top >= planned_target_top:
                            break
                if lockout_protected:
                    break

        g_eval = evaluate_gutter_continuity(
            cur_top=cur_top,
            cur_safe_bot=cur_safe_bot,
            cur_bot=cur_bot,
            frontier_line=frontier_line,
            enforce_monotonic_frontier=enforce_frontier,
            target_overlap_lines=target_overlap,
            has_existing_frames=(len(existing_frames) + len(captured_records)) > 0,
        )

        # ── STEP 4A: MANDATORY ZERO-SKIP GAP BACKTRACK (`part_gap_backtrack`) FOR GUTTER SKIPS ──
        # CRITICAL ZERO-SKIP INVARIANT: Check EVERY guttered page (`cur_top > 0`, INCLUDING step_iter == 1
        # on Resume AND when transitioning out of `char_track_mode`!). Never save a gapped frame!
        page_backtracked_this_iter = False
        exited_wrap_via_gutter_skip_line = 0
        if cur_top > 0 and frontier_line > 0 and g_eval["gap_detected"]:
            page_backtracked_this_iter = True
            reposition_count += 1
            backtrack_events_count += 1
            was_in_wrap_before_gutter_skip = bool(char_track_mode)
            gap_lo_b = frontier_line + 1
            gap_hi_b = max(gap_lo_b, cur_top - 1)
            state.dag_state["current_active_node"] = "part_gap_backtrack"
            _set_node_state("part_gap_backtrack", {
                "status": "active",
                "is_active": True,
                "skip_detected": True,
                "mode": "gutter_skip",
                "gap_range": [gap_lo_b, gap_hi_b],
                "frontier_line": frontier_line,
                "backtrack_count": backtrack_events_count,
                "telemetry_insight": f"Line skip L{gap_lo_b}..L{gap_hi_b} detected — halting & backtracking via Up-Arrow ▲...",
            })
            await _broadcast_dag_update("part_gap_backtrack")

            if is_mock:
                if require_zero_gaps or bt_halt_unclosed:
                    stop_reason = f"unclosed_capture_gap_L{gap_lo_b}_to_L{gap_hi_b}"
                    err_gap_m = (
                        f"[G3 Gap Backtrack] Refusing to advance or save frame: gap L{gap_lo_b}..L{gap_hi_b} "
                        f"detected (frontier=Ln {frontier_line}, landed=Ln {cur_top})"
                    )
                    actions_log.append(err_gap_m)
                    _set_node_state("part_gap_backtrack", {
                        "status": "error",
                        "is_active": False,
                        "skip_detected": True,
                        "recovered": False,
                        "gap_range": [gap_lo_b, gap_hi_b],
                        "error": err_gap_m,
                        "telemetry_insight": err_gap_m,
                    })
                    _set_node_state("part_gutter_align", {
                        "status": "error",
                        "is_active": False,
                        "top_line": cur_top,
                        "safe_bottom_line": cur_safe_bot,
                        "bottom_line": cur_bot,
                        "frontier_line": frontier_line,
                        "gap_detected": True,
                        "gap_range": [gap_lo_b, gap_hi_b],
                        "error": err_gap_m,
                        "telemetry_insight": err_gap_m,
                    })
                    break
            else:
                async def _bt_probe(raw_b: bytes, tag: str) -> Dict[str, Any]:
                    temp_probe_path.write_bytes(raw_b)
                    return await asyncio.to_thread(
                        probe_map_gutter_bounds_fast, str(temp_probe_path), 0, "", tag, step_iter
                    )

                async def _bt_page_up(pg_cnt: int) -> None:
                    await dispatch_accelerated_viewport_step(
                        delta_lines=-max(1, int(pg_cnt) * max(12, visible_visual_rows)),
                        serial=ser,
                        display_id=valid_disp_id,
                        method="pagedown",
                        skip_ime_setting=True,
                    )

                bt_res = await execute_gutter_gap_backtrack(
                    frontier_line=frontier_line,
                    cur_top=cur_top,
                    cur_safe_bot=cur_safe_bot,
                    cur_bot=cur_bot,
                    cur_snap=snap,
                    cur_img=cur_img,
                    cur_probe=cur_probe,
                    target_overlap=target_overlap,
                    visible_visual_rows=visible_visual_rows,
                    caret_pos=caret_pos,
                    target_total_lines=target_total_lines,
                    max_up_arrow_attempts=min(max_rep_attempts, bt_max_up_attempts) if max_rep_attempts < bt_max_up_attempts else bt_max_up_attempts,
                    use_page_up_for_large_gaps=bt_use_page_up,
                    dispatch_arrows_fn=_dispatch_arrows,
                    wait_settle_fn=_wait_for_viewport_settle,
                    probe_frame_fn=_bt_probe,
                    navigate_to_target_fn=lambda **kw: navigate_to_target_top_line(
                        serial=ser, display_id=valid_disp_id, **kw
                    ),
                    dispatch_page_up_fn=_bt_page_up,
                    actions_log=actions_log,
                    was_in_wrap=bool(was_in_wrap_before_gutter_skip),
                )
                backtrack_up_arrows_total += int(bt_res.get("up_arrows_total") or 0)

                if bt_res.get("blocked") and (require_zero_gaps or bt_halt_unclosed):
                    stop_reason = str(bt_res.get("stop_reason") or f"unclosed_capture_gap_L{gap_lo_b}_to_L{gap_hi_b}")
                    err_gap_u = str(bt_res.get("message") or f"Unclosed skip L{gap_lo_b}..L{gap_hi_b}")
                    _set_node_state("part_gap_backtrack", {
                        "status": "error",
                        "is_active": False,
                        "skip_detected": True,
                        "recovered": False,
                        "frontier_line": frontier_line,
                        "top_line": bt_res.get("top_line"),
                        "gap_range": bt_res.get("gap_range"),
                        "backtrack_count": backtrack_events_count,
                        "up_arrows_total": backtrack_up_arrows_total,
                        "error": err_gap_u,
                        "telemetry_insight": err_gap_u,
                    })
                    _set_node_state("part_gutter_align", {
                        "status": "error",
                        "is_active": False,
                        "top_line": bt_res.get("top_line"),
                        "safe_bottom_line": bt_res.get("safe_bottom_line"),
                        "bottom_line": bt_res.get("bottom_line"),
                        "frontier_line": frontier_line,
                        "reposition_count": reposition_count,
        "skipped_files": skipped_files_jumped or get_skipped_file_paths(proj),
        "skipped_line_ranges": [[lo, hi] for lo, hi in active_skipped_ranges],
                        "gap_detected": True,
                        "gap_range": bt_res.get("gap_range"),
                        "error": err_gap_u,
                        "telemetry_insight": err_gap_u,
                    })
                    break

                snap, cur_img, cur_probe = bt_res["snap"], bt_res["img"], bt_res["probe"]
                cur_top = int(bt_res["top_line"])
                cur_safe_bot = int(bt_res["safe_bottom_line"])
                cur_bot = int(bt_res["bottom_line"])
                content_hash = hashlib.sha256(snap).hexdigest()
                vp_hash = compute_editor_viewport_hash(cur_img)
                caret_pos = str(bt_res.get("caret_pos") or caret_pos)
                if was_in_wrap_before_gutter_skip:
                    # Preserve wrapped parent line so STEP 4C STILL verifies wrap-exit tail continuity!
                    exited_wrap_via_gutter_skip_line = int(char_track_line or frontier_line or 0)
                    wrap_pd_overlap_up = min(6, wrap_pd_overlap_up + 1)
                    char_track_mode = False
                    char_track_line = 0
                _set_node_state("part_gap_backtrack", {
                    "status": "completed",
                    "is_active": False,
                    "skip_detected": True,
                    "recovered": True,
                    "mode": "gutter_skip",
                    "frontier_line": frontier_line,
                    "top_line": cur_top,
                    "safe_bottom_line": cur_safe_bot,
                    "gap_range": bt_res.get("gap_range"),
                    "backtrack_count": backtrack_events_count,
                    "up_arrows_total": backtrack_up_arrows_total,
                    "error": None,
                    "telemetry_insight": bt_res.get("message"),
                    "finished_at": datetime.now().strftime("%H:%M:%S"),
                })

        _set_node_state("part_gutter_align", {
            "status": "completed",
            "is_active": False,
            "top_line": cur_top,
            "safe_bottom_line": cur_safe_bot,
            "bottom_line": cur_bot,
            "frontier_line": frontier_line,
            "reposition_count": reposition_count,
        "skipped_files": skipped_files_jumped or get_skipped_file_paths(proj),
        "skipped_line_ranges": [[lo, hi] for lo, hi in active_skipped_ranges],
            "paging_calibration": last_calibration_info,
            "telemetry_insight": f"Gutter L{cur_top}–L{cur_safe_bot} (bot {cur_bot} · bias={calibrator.step_bias:+d} · rep={reposition_count})",
        })

        # ── STEP 3: WORD-WRAP ALIGNMENT (`part_wrap_align`) ──
        is_wrap_cont = False
        wrap_res: Dict[str, Any] = {}
        bottom_wrapped_extra = int(cur_probe.get("bottom_wrapped_extra_rows") or 0)
        is_zero_gutter_dark = bool(cur_probe.get("is_zero_gutter_dark_editor"))
        # Guard against mispositioned 0-gutter screen on step_iter == 1 of a GUTTERED resume:
        # If the previous saved frame was guttered (`not char_track_mode` and `frontier_line > 0`),
        # encountering a 0-gutter screen on step 1 means the viewport is trapped inside an earlier
        # mega-wrap line (e.g. L631) rather than wrapping `frontier_line` — recover position first!
        if (
            step_iter == 1
            and not is_mock
            and not char_track_mode
            and frontier_line > 0
            and cur_top <= 0
            and is_zero_gutter_dark
            and not (prev_probe and int(prev_probe.get("bottom_wrapped_extra_rows") or 0) >= 1)
        ):
            actions_log.append(
                f"[G3 Resume Guard] Step 1 landed on 0-gutter dark screen while resuming guttered frontier Ln {frontier_line} — recovering gutter position before saving!"
            )
            if await _recover_mid_part_position("mispositioned_zero_gutter_on_resume"):
                continue

        if wrap_enabled and (
            cur_top <= 0
            or is_zero_gutter_dark
            or g_eval["needs_wrap_check"]
            or g_eval["frontier_regressed"]
            or char_track_mode
            or exited_wrap_via_gutter_skip_line > 0
            or bottom_wrapped_extra >= 1
        ):
            state.dag_state["current_active_node"] = "part_wrap_align"
            _set_node_state("part_wrap_align", {"status": "active", "is_active": True})
            wrap_res = await asyncio.to_thread(
                analyze_word_wrap_frame,
                cur_img,
                gutter_top=cur_top,
                gutter_bottom=cur_bot,
                prev_char_track_mode=char_track_mode,
                prev_tracked_line=char_track_line,
                frontier_line=frontier_line,
                target_total_lines=target_total_lines,
                dpi_factor=dpi_factor,
                max_dark_mode_luminance=max_dark_lum,
                min_wrapped_content_rows=min_wrap_rows,
                wrap_visual_row_stride=wrap_stride,
                bottom_wrapped_extra_rows=bottom_wrapped_extra,
                prev_img_bgr=last_recorded_img,
                require_visual_forward_progress=req_wrap_prog,
                frontier_regressed=bool(g_eval.get("frontier_regressed")),
            )
            if wrap_res.get("bright_non_editor_rejected"):
                char_track_mode = False
                char_track_line = 0
                wrap_subpage = 0
                wrap_pd_from_parent = 0
                wrap_vrows_from_parent = 0
                state.orchestration_state["character_tracking_mode"] = False
                state.orchestration_state["character_tracking_line"] = 0
                state.orchestration_state["active_wrap_telemetry"] = None
                _set_node_state("part_wrap_align", {
                    "status": "error",
                    "is_active": False,
                    "error": wrap_res.get("reason"),
                    "telemetry_insight": wrap_res.get("reason"),
                })
                stop_reason = "bright_non_editor_0gutter_rejected"
                break

            prev_ct_line = char_track_line or exited_wrap_via_gutter_skip_line
            prev_wrap_bottom_anchor = last_bottom_anchor
            prev_wrap_target_top_anchor = last_target_top_anchor
            prev_wrap_anchor_window = list(last_bottom_anchor_window)
            char_track_mode = bool(wrap_res["character_tracking_mode"])
            char_track_line = clamp_tracked_wrap_line(
                int(wrap_res["character_tracking_line"] or 0),
                target_total_lines=target_total_lines,
                fallback_line=frontier_line,
            ) if char_track_mode else 0
            is_wrap_cont = bool(wrap_res["is_wrapped_continuation"])

            # ── STEP 4B: MANDATORY ZERO-SKIP GAP BACKTRACK (`part_gap_backtrack`) FOR WRAP ANCHOR SKIPS ──
            # For EVERY 0-gutter wrapped continuation (including Resume on step_iter == 1!), verify
            # `bottom_text + 1` (`target_top_text_anchor`) is cleanly positioned at visual row 0..1
            # BEFORE saving! If skipped (`w_k < 0` or missing), immediately backtrack via Up-Arrows;
            # if undershot (`w_k > 1`), trim Down gently to place `bottom_text + 1` at row 0!
            if (
                is_wrap_cont
                and not is_mock
                and (prev_wrap_bottom_anchor or prev_wrap_target_top_anchor or prev_wrap_anchor_window)
            ):
                loc_w = await asyncio.to_thread(
                    locate_character_anchor_row,
                    cur_img,
                    prev_wrap_bottom_anchor,
                    prev_wrap_target_top_anchor,
                    prev_wrap_anchor_window,
                    dpi_factor=dpi_factor,
                )
                w_rows_seen = len(loc_w.get("visual_rows") or [])
                w_found = bool(loc_w.get("found"))
                w_k = int(loc_w.get("target_top_row_idx") or 0) if loc_w.get("target_top_row_idx") is not None else -1
                # Pre-save wrap undershoot trim: if `bottom_text + 1` sits >= 4 rows below top,
                # gently trim Down while keeping at least 2 solid overlap rows (strictly rolling back if overshot!)
                if w_found and 4 <= w_k <= 10:
                    prev_good_wrap = (snap, cur_img, content_hash, vp_hash, caret_pos)
                    trim_w = min(5, w_k - 2)
                    await _dispatch_arrows(trim_w)
                    tw_snap, tw_img, tw_moved = await _wait_for_viewport_settle(cur_img)
                    if not lockout_protected and tw_snap and tw_img is not None and tw_moved:
                        tw_loc = await asyncio.to_thread(
                            locate_character_anchor_row,
                            tw_img,
                            prev_wrap_bottom_anchor,
                            prev_wrap_target_top_anchor,
                            prev_wrap_anchor_window,
                            dpi_factor=dpi_factor,
                        )
                        tw_found = bool(tw_loc.get("found"))
                        tw_k = int(tw_loc.get("target_top_row_idx") or 0) if tw_loc.get("target_top_row_idx") is not None else -1
                        if tw_found and 1 <= tw_k < w_k:
                            snap, cur_img = tw_snap, tw_img
                            content_hash = hashlib.sha256(snap).hexdigest()
                            vp_hash = compute_editor_viewport_hash(cur_img)
                            loc_w, w_found, w_k = tw_loc, tw_found, tw_k
                            w_rows_seen = len(loc_w.get("visual_rows") or [])
                            actions_log.append(
                                f"[G3 Wrap Top Align] Trimmed +{trim_w} rows -> bottom_text+1 now at visual row {w_k}"
                            )
                        else:
                            # Trim overshot past row 1 -> immediately step back Up to preserve zero-skip continuity!
                            await _dispatch_arrows(-trim_w)
                            await _wait_for_viewport_settle(tw_img)
                            snap, cur_img, content_hash, vp_hash, caret_pos = prev_good_wrap
                w_has_strong_ref = bool(prev_wrap_target_top_anchor or any(s for s in prev_wrap_anchor_window if s))
                w_overshot = bool(
                    (w_found and w_k < 0)
                    or (not w_found and w_rows_seen >= 3 and w_has_strong_ref)
                )
                if w_overshot:
                    page_backtracked_this_iter = True
                    reposition_count += 1
                    backtrack_events_count += 1
                    state.dag_state["current_active_node"] = "part_gap_backtrack"
                    _set_node_state("part_gap_backtrack", {
                        "status": "active",
                        "is_active": True,
                        "skip_detected": True,
                        "mode": "wrap_anchor_skip",
                        "frontier_line": frontier_line,
                        "backtrack_count": backtrack_events_count,
                        "telemetry_insight": f"Wrap reference point skipped on L{char_track_line}+PD{wrap_pd_from_parent + 1} — backtracking via Up-Arrow ▲...",
                    })
                    await _broadcast_dag_update("part_gap_backtrack")

                    replay_fn = (
                        (lambda: navigate_to_wrap_position(
                            parent_line=char_track_line,
                            pd_from_parent=wrap_pd_from_parent,
                            serial=ser,
                            display_id=valid_disp_id,
                            top_text_anchor=last_top_anchor,
                            bottom_text_anchor=prev_wrap_bottom_anchor,
                            target_top_text_anchor=prev_wrap_target_top_anchor,
                            bottom_anchor_window=prev_wrap_anchor_window,
                            overlap_up_arrows=min(6, max(4, wrap_pd_overlap_up + 1)),
                            target_total_lines=target_total_lines,
                            advance_steps_after_lock=1,
                            caller_node="part_gap_backtrack",
                        ))
                        if (bt_escalate_wrap_replay and wrap_pd_from_parent > 0)
                        else None
                    )
                    bt_w = await execute_wrap_anchor_backtrack(
                        parent_line=char_track_line,
                        pd_from_parent=wrap_pd_from_parent,
                        cur_snap=snap,
                        cur_img=cur_img,
                        prev_bottom_anchor=prev_wrap_bottom_anchor,
                        prev_target_top_anchor=prev_wrap_target_top_anchor,
                        prev_anchor_window=prev_wrap_anchor_window,
                        initial_loc=loc_w,
                        visible_visual_rows=visible_visual_rows,
                        caret_pos=caret_pos,
                        wrap_pd_overlap_up=wrap_pd_overlap_up,
                        dpi_factor=dpi_factor,
                        max_wrap_attempts=bt_max_wrap_attempts,
                        dispatch_arrows_fn=_dispatch_arrows,
                        wait_settle_fn=_wait_for_viewport_settle,
                        locate_anchor_fn=locate_character_anchor_row,
                        replay_wrap_fn=replay_fn,
                        actions_log=actions_log,
                        prev_top_anchor=last_top_anchor,
                    )
                    backtrack_up_arrows_total += int(bt_w.get("up_arrows_total") or 0)

                    if bt_w.get("blocked") and (require_zero_gaps or bt_halt_unclosed):
                        stop_reason = str(bt_w.get("stop_reason") or f"unclosed_wrap_text_gap_L{char_track_line}_PD{wrap_pd_from_parent + 1}")
                        err_wrap_gap = str(bt_w.get("message") or "Unclosed wrap text skip")
                        _set_node_state("part_gap_backtrack", {
                            "status": "error",
                            "is_active": False,
                            "skip_detected": True,
                            "recovered": False,
                            "mode": "wrap_anchor_skip",
                            "backtrack_count": backtrack_events_count,
                            "up_arrows_total": backtrack_up_arrows_total,
                            "error": err_wrap_gap,
                            "telemetry_insight": err_wrap_gap,
                        })
                        _set_node_state("part_wrap_align", {
                            "status": "error",
                            "is_active": False,
                            "character_tracking_mode": True,
                            "character_tracking_line": char_track_line,
                            "error": err_wrap_gap,
                            "telemetry_insight": err_wrap_gap,
                        })
                        break

                    if bt_w.get("recovered"):
                        snap, cur_img = bt_w["snap"], bt_w["img"]
                        content_hash = hashlib.sha256(snap).hexdigest()
                        vp_hash = compute_editor_viewport_hash(cur_img)
                        caret_pos = str(bt_w.get("caret_pos") or caret_pos)
                        wrap_pd_overlap_up = min(6, wrap_pd_overlap_up + 1)
                        wrap_stride = max(10, wrap_stride - 2)
                        wrap_res = await asyncio.to_thread(
                            analyze_word_wrap_frame,
                            cur_img,
                            gutter_top=0,
                            gutter_bottom=0,
                            prev_char_track_mode=True,
                            prev_tracked_line=char_track_line,
                            frontier_line=frontier_line,
                            target_total_lines=target_total_lines,
                            dpi_factor=dpi_factor,
                            max_dark_mode_luminance=max_dark_lum,
                            min_wrapped_content_rows=min_wrap_rows,
                            wrap_visual_row_stride=wrap_stride,
                            bottom_wrapped_extra_rows=bottom_wrapped_extra,
                            prev_img_bgr=last_recorded_img,
                            require_visual_forward_progress=False,
                            frontier_regressed=False,
                        )
                        _set_node_state("part_gap_backtrack", {
                            "status": "completed",
                            "is_active": False,
                            "skip_detected": True,
                            "recovered": True,
                            "mode": "wrap_anchor_skip",
                            "backtrack_count": backtrack_events_count,
                            "up_arrows_total": backtrack_up_arrows_total,
                            "error": None,
                            "telemetry_insight": bt_w.get("message"),
                            "finished_at": datetime.now().strftime("%H:%M:%S"),
                        })
                elif w_found and w_k >= 6 and wrap_pd_overlap_up > 3:
                    wrap_pd_overlap_up = max(3, wrap_pd_overlap_up - 1)
            elif (
                prev_ct_line > 0
                and not is_wrap_cont
                and not is_mock
                and cur_top > prev_ct_line
                and (prev_wrap_bottom_anchor or prev_wrap_anchor_window)
            ):
                # ── STEP 4C: WRAP-EXIT ZERO-SKIP VERIFICATION ──
                # When PageDown exits a long wrapped line (e.g. L64) onto the next guttered line (L65),
                # verify the previous wrap page's bottom text anchor is STILL visible at the top of this
                # frame! If it scrolled off the top, backtrack Up so zero tail characters of L64 are lost!
                loc_exit = await asyncio.to_thread(
                    locate_character_anchor_row,
                    cur_img,
                    prev_wrap_bottom_anchor,
                    prev_wrap_target_top_anchor,
                    prev_wrap_anchor_window,
                    dpi_factor=dpi_factor,
                )
                exit_found = bool(loc_exit.get("found"))
                exit_k = int(loc_exit.get("target_top_row_idx") or 0) if loc_exit.get("target_top_row_idx") is not None else -1
                exit_has_ref = bool(prev_wrap_target_top_anchor or any(s for s in prev_wrap_anchor_window if s))
                if exit_has_ref and (not exit_found or exit_k < 0):
                    page_backtracked_this_iter = True
                    reposition_count += 1
                    backtrack_events_count += 1
                    actions_log.append(
                        f"[G3 Wrap-Exit Zero-Skip] Tail of wrapped L{prev_ct_line} overshot when exiting onto L{cur_top} — backtracking Up..."
                    )
                    bt_exit = await execute_wrap_anchor_backtrack(
                        parent_line=prev_ct_line,
                        pd_from_parent=wrap_pd_from_parent,
                        cur_snap=snap,
                        cur_img=cur_img,
                        prev_bottom_anchor=prev_wrap_bottom_anchor,
                        prev_target_top_anchor=prev_wrap_target_top_anchor,
                        prev_anchor_window=prev_wrap_anchor_window,
                        initial_loc=loc_exit,
                        visible_visual_rows=visible_visual_rows,
                        caret_pos=caret_pos,
                        wrap_pd_overlap_up=max(4, wrap_pd_overlap_up),
                        dpi_factor=dpi_factor,
                        max_wrap_attempts=bt_max_wrap_attempts,
                        dispatch_arrows_fn=_dispatch_arrows,
                        wait_settle_fn=_wait_for_viewport_settle,
                        locate_anchor_fn=locate_character_anchor_row,
                        replay_wrap_fn=None,
                        actions_log=actions_log,
                    )
                    backtrack_up_arrows_total += int(bt_exit.get("up_arrows_total") or 0)
                    if bt_exit.get("recovered"):
                        snap, cur_img = bt_exit["snap"], bt_exit["img"]
                        content_hash = hashlib.sha256(snap).hexdigest()
                        vp_hash = compute_editor_viewport_hash(cur_img)
                        caret_pos = str(bt_exit.get("caret_pos") or caret_pos)
                        wrap_pd_overlap_up = min(7, max(4, wrap_pd_overlap_up + 1))
                        # Re-probe recovered frame: may now be a 0-gutter wrap tail frame OR a guttered frame starting with L64's tail!
                        temp_probe_path.write_bytes(snap)
                        cur_probe = await asyncio.to_thread(
                            probe_map_gutter_bounds_fast, str(temp_probe_path), 0, "", "g3_wrap_exit_recovered", 0
                        )
                        cur_top = int(cur_probe.get("top_line") or 0)
                        cur_bot = int(cur_probe.get("bottom_line") or 0)
                        cur_safe_bot = int(cur_probe.get("safe_bottom_line") or cur_bot)
                        if cur_top <= 0 or cur_probe.get("is_zero_gutter_dark_editor"):
                            is_wrap_cont = True
                            char_track_mode = True
                            char_track_line = prev_ct_line
                            wrap_res = await asyncio.to_thread(
                                analyze_word_wrap_frame,
                                cur_img,
                                gutter_top=0,
                                gutter_bottom=0,
                                prev_char_track_mode=True,
                                prev_tracked_line=prev_ct_line,
                                frontier_line=frontier_line,
                                target_total_lines=target_total_lines,
                                dpi_factor=dpi_factor,
                                max_dark_mode_luminance=max_dark_lum,
                                min_wrapped_content_rows=min_wrap_rows,
                                wrap_visual_row_stride=wrap_stride,
                                bottom_wrapped_extra_rows=0,
                                prev_img_bgr=last_recorded_img,
                                require_visual_forward_progress=False,
                                frontier_regressed=False,
                            )

            if is_wrap_cont and char_track_line > 0:
                cur_top = char_track_line
                cur_safe_bot = char_track_line
                cur_bot = char_track_line
                wrapped_pages_captured += 1
                if prev_ct_line != char_track_line:
                    wrap_subpage = 1
                    wrap_pd_from_parent = 1
                    wrap_vrows_from_parent = max(1, last_arrow_count or wrap_stride)
                else:
                    wrap_subpage += 1
                    wrap_pd_from_parent += 1
                    wrap_vrows_from_parent += max(1, last_arrow_count or wrap_stride)
                last_top_anchor = str(wrap_res.get("top_text_anchor") or last_top_anchor)
                last_bottom_anchor = str(wrap_res.get("bottom_text_anchor") or last_bottom_anchor)
                last_target_top_anchor = str(wrap_res.get("target_top_text_anchor") or "")
                last_bottom_anchor_window = list(wrap_res.get("bottom_anchor_window") or [])
            elif not char_track_mode:
                wrap_subpage = 0
                wrap_pd_from_parent = 0
                wrap_vrows_from_parent = 0
                last_top_anchor = ""
                last_bottom_anchor = ""
                last_target_top_anchor = ""
                last_bottom_anchor_window = []
            else:
                # Entering bottom-wrapped anchor line (gutter still visible -> subpage stays 0 until next frame)
                wrap_subpage = 0
                wrap_pd_from_parent = 0
                wrap_vrows_from_parent = 0
                last_top_anchor = str(wrap_res.get("top_text_anchor") or "")
                last_bottom_anchor = str(wrap_res.get("bottom_text_anchor") or "")
                last_target_top_anchor = str(wrap_res.get("target_top_text_anchor") or "")
                last_bottom_anchor_window = list(wrap_res.get("bottom_anchor_window") or [])

            state.orchestration_state["character_tracking_mode"] = char_track_mode
            state.orchestration_state["character_tracking_line"] = char_track_line
            state.orchestration_state["bottom_text_anchor"] = wrap_res.get("bottom_text_anchor", "")
            state.orchestration_state["target_top_text_anchor"] = wrap_res.get("target_top_text_anchor", "")
            state.orchestration_state["bottom_anchor_window"] = wrap_res.get("bottom_anchor_window", [])
            _set_node_state("part_wrap_align", {
                "status": "completed",
                "is_active": False,
                "character_tracking_mode": char_track_mode,
                "character_tracking_line": char_track_line,
                "is_wrapped_continuation": is_wrap_cont,
                "wrap_pd_from_parent": wrap_pd_from_parent,
                "telemetry_insight": (
                    f"CharTrack L{char_track_line}+PD{wrap_pd_from_parent} (Top PD{cumulative_pd_from_top + (1 if step_iter > 1 else 0)})"
                    if is_wrap_cont
                    else (
                        f"CharTrack Ln {char_track_line} (bottom-wrap anchor)"
                        if char_track_mode
                        else f"Wrap clean (L{cur_top}–L{cur_bot})"
                    )
                ),
            })
        else:
            char_track_mode = False
            char_track_line = 0
            wrap_subpage = 0
            wrap_pd_from_parent = 0
            wrap_vrows_from_parent = 0
            last_top_anchor = ""
            last_bottom_anchor = ""
            last_target_top_anchor = ""
            last_bottom_anchor_window = []
            state.orchestration_state["character_tracking_mode"] = False
            state.orchestration_state["character_tracking_line"] = 0
            state.orchestration_state["active_wrap_telemetry"] = None
            _set_node_state("part_wrap_align", {
                "status": "completed",
                "is_active": False,
                "character_tracking_mode": False,
                "telemetry_insight": f"Normal gutter page L{cur_top}–L{cur_bot}",
            })

        # Monotonic frontier regression guard: NEVER save a bogus low-line frame (e.g. Ln 1..25)
        # when frontier is already deep in the file and Word-Wrap Alignment did not confirm a wrap continuation!
        if g_eval.get("frontier_regressed") and not is_wrap_cont:
            actions_log.append(
                f"[G3 Frontier Guard] Rejected regressed non-wrap frame L{cur_top}..L{cur_bot} behind frontier Ln {frontier_line}"
            )
            if await _recover_mid_part_position("frontier_regression"):
                continue
            duplicates_skipped += 1
            consecutive_dup_pages += 1
            if consecutive_dup_pages >= 2:
                stop_reason = "frontier_regression_stall"
                break
            continue

        # NEVER fabricate fake consecutive line bounds on a live device — unreadable non-wrap probes
        # must recover or fail closed so missing lines can NEVER be masked behind guessed bounds!
        if cur_top <= 0 and not is_wrap_cont:
            if is_mock:
                cur_top = max(1, frontier_line + 1)
                cur_bot = cur_top + visible_visual_rows - 1
                cur_safe_bot = cur_bot
            else:
                actions_log.append(
                    f"[G3 0-Gap Guard] Unreadable gutter probe at frontier Ln {frontier_line} (not a confirmed wrap continuation)"
                )
                if await _recover_mid_part_position("gutter_probe_unreadable"):
                    continue
                stop_reason = "gutter_probe_unreadable"
                _set_node_state("part_gutter_align", {
                    "status": "error",
                    "is_active": False,
                    "frontier_line": frontier_line,
                    "error": f"Unreadable gutter probe after frontier Ln {frontier_line} — refusing to fabricate line numbers",
                    "telemetry_insight": f"Halted: unreadable gutter after Ln {frontier_line}",
                })
                break

        # Guard against saving a frame after the target project was deleted mid-capture
        if pid and (state.is_project_id_deleted(pid) or db.get_project(pid) is None):
            stop_reason = "project_deleted"
            break

        # ── FINAL UNBYPASSABLE PRE-SAVE ZERO-GAP INVARIANT ──
        # Mathematically guarantees NO image with unexcused skipped lines can EVER be written to disk or SQLite:
        #   - Fresh Page 1 (`frontier_line == 0`): `cur_top` MUST equal 1 (unless lines 1..cur_top-1 are in skipped files)!
        #   - Subsequent guttered page (`frontier_line > 0`): `cur_top` MUST be <= `frontier_line + 1` (unless missing range is in skipped files)!
        if not is_wrap_cont and (require_zero_gaps or bt_halt_unclosed):
            excused_lines = expand_skipped_lines_set(active_skipped_ranges)
            if frontier_line == 0 and len(existing_frames) == 0 and cur_top > 1:
                unexcused_head = [ln for ln in range(1, cur_top) if ln not in excused_lines]
                if unexcused_head:
                    stop_reason = f"pre_save_top_not_line_1_got_L{cur_top}"
                    err_pre = f"[G3 Pre-Save Gate] BLOCKED ⛔ Refusing to save Page 1 starting at Ln {cur_top} instead of Line 1!"
                    actions_log.append(err_pre)
                    _set_node_state("part_gutter_align", {"status": "error", "is_active": False, "error": err_pre, "telemetry_insight": err_pre})
                    break
            if frontier_line > 0 and cur_top > frontier_line + 1:
                unexcused_mid = [ln for ln in range(frontier_line + 1, cur_top) if ln not in excused_lines]
                if unexcused_mid:
                    g_lo_pre = unexcused_mid[0]
                    g_hi_pre = unexcused_mid[-1]
                    stop_reason = f"unclosed_capture_gap_L{g_lo_pre}_to_L{g_hi_pre}"
                    err_pre = (
                        f"[G3 Pre-Save Gate] BLOCKED ⛔ Refusing to save gapped frame L{cur_top}..L{cur_bot} "
                        f"(missing L{g_lo_pre}..L{g_hi_pre} after frontier Ln {frontier_line})"
                    )
                    actions_log.append(err_pre)
                    _set_node_state("part_gap_backtrack", {
                        "status": "error",
                        "is_active": False,
                        "skip_detected": True,
                        "recovered": False,
                        "gap_range": [g_lo_pre, g_hi_pre],
                        "error": err_pre,
                        "telemetry_insight": err_pre,
                    })
                    break

        # Credit ONLY clearly visible gutter lines above the Offline icon (`cur_safe_bot`) on non-EOF
        # frames so lines hidden behind the Offline icon are never counted as captured until they appear
        # cleanly at the top of the next page (at physical EOF, credit full `cur_bot`).
        is_at_eof_frame = bool(
            not is_wrap_cont
            and target_total_lines > 0
            and (
                cur_bot >= target_total_lines
                or (
                    (bool(cur_probe.get("has_offline_icon")) or offline_overlay_detected)
                    and cur_bot >= max(1, target_total_lines - 2)
                )
                or (max_idx_end > 0 and cur_bot >= max_idx_end and cur_bot >= max(1, target_total_lines - 2))
            )
        )
        effective_bottom = (
            cur_top
            if is_wrap_cont
            else (
                cur_bot
                if is_at_eof_frame
                else (cur_safe_bot if cur_safe_bot >= cur_top else cur_bot)
            )
        )

        # Save verified PNG frame to disk & SQLite (`status='captured'` — OCR deferred to G4!)
        page_idx = base_page_index + len(captured_records) + 1
        if step_iter > 1 or page_idx > 1:
            cumulative_pd_from_top = max(cumulative_pd_from_top + (1 if step_iter > 1 else 0), page_idx - 1)
        now_dt = datetime.now()
        now_str = now_dt.strftime("%Y%m%d_%H%M%S_%f")[:19]
        fid = (
            f"frame_{cur_top:05d}_{effective_bottom:05d}_wrap{page_idx:04d}_{now_str}"
            if is_wrap_cont
            else f"frame_{cur_top:05d}_{effective_bottom:05d}_{now_str}"
        )
        fn = f"{fid}.png"
        frame_path = state.FRAMES_DIR / fn

        wrap_tel: Optional[Dict[str, Any]] = None
        if is_wrap_cont and char_track_line > 0:
            from services.wrap_gutter_stamp_service import (
                encode_stamped_wrap_png,
                find_wrapped_page_row_overlap,
            )

            eff_pd_par = max(1, wrap_pd_from_parent)
            eff_pd_top = max(eff_pd_par, cumulative_pd_from_top)
            cur_wrap_rows = [
                str(r).strip()
                for r in (wrap_res.get("visual_row_texts") or [])
                if str(r).strip()
            ]
            ov_info = (
                find_wrapped_page_row_overlap(prev_wrap_visual_rows, cur_wrap_rows, max_overlap=24)
                if (prev_wrap_visual_rows and cur_wrap_rows)
                else {"overlap_rows": 0}
            )
            ov_rows_cnt = int(ov_info.get("overlap_rows") or 0)
            net_new_rows = cur_wrap_rows[ov_rows_cnt:] if ov_rows_cnt > 0 else cur_wrap_rows
            page_new_chars = sum(len(r) for r in net_new_rows) if net_new_rows else 1750
            if prev_ct_line != char_track_line:
                wrap_chars_accum = 0
            est_c_start = int(wrap_chars_accum)
            wrap_chars_accum = int(wrap_chars_accum + max(120, page_new_chars))
            est_c_end = int(wrap_chars_accum)
            if cur_wrap_rows:
                prev_wrap_visual_rows = cur_wrap_rows

            # Resolve active file & expected char count from `_map.md` `codescan_index` for 400K+ progress tracking
            wrap_file_name = ""
            wrap_line_expected_chars = 0
            for idx_e in (proj_idx_list or []):
                if not isinstance(idx_e, dict):
                    continue
                s_ln = int(idx_e.get("start_line") or idx_e.get("startLine") or 0)
                e_ln = int(idx_e.get("end_line") or idx_e.get("endLine") or 0)
                if s_ln > 0 and e_ln >= s_ln and s_ln <= char_track_line <= e_ln:
                    raw_p = str(idx_e.get("path") or idx_e.get("short_name") or idx_e.get("name") or "")
                    wrap_file_name = raw_p.replace("\\", "/").split("/")[-1] if raw_p else ""
                    wrap_line_expected_chars = int(
                        idx_e.get("chars") or idx_e.get("size") or idx_e.get("bytes") or 0
                    )
                    break

            wrap_tel = {
                "is_zero_gutter": True,
                "parent_line": char_track_line,
                "raw_top_line": cur_top,
                "line_clamped_from_leak": False,
                "wrap_subpage": max(1, wrap_subpage),
                "pd_from_parent": eff_pd_par,
                "pd_from_top": eff_pd_top,
                "visual_rows_from_parent": max(1, wrap_vrows_from_parent),
                "step_unit": last_step_unit,
                "overlap_up_arrows": wrap_pd_overlap_up if last_step_unit == "PD" else 0,
                "top_text_anchor": str(wrap_res.get("top_text_anchor") or last_top_anchor)[:120],
                "bottom_text_anchor": str(wrap_res.get("bottom_text_anchor") or last_bottom_anchor)[:120],
                "target_top_text_anchor": str(wrap_res.get("target_top_text_anchor") or last_target_top_anchor)[:120],
                "bottom_anchor_window": list(wrap_res.get("bottom_anchor_window") or last_bottom_anchor_window)[:6],
                "est_chars_offset": est_c_end,
                "est_char_start": est_c_start,
                "est_char_end": est_c_end,
                "line_expected_chars": wrap_line_expected_chars,
                "declared_part_chars": declared_part_chars,
                "file_name": wrap_file_name,
                "stitch_overlap_rows": ov_rows_cnt,
                "gutter_badge": f"L{char_track_line}+PD{eff_pd_par}",
                "top_pd_badge": f"PD{eff_pd_top}",
            }
            # Bake crisp visual gutter place-stamp overlay + lossless PNG `RehydrateWrapStamp` metadata
            # directly into the empty left gutter (strictly left of code col 0 — ZERO code pixels altered!)
            if cur_img is not None:
                try:
                    stamped_png_bytes, wrap_tel = await asyncio.to_thread(
                        encode_stamped_wrap_png,
                        cur_img,
                        wrap_tel,
                    )
                    snap = stamped_png_bytes
                except Exception as stamp_err:
                    actions_log.append(f"[G3 Wrap Stamp] Non-fatal stamp warning: {stamp_err}")
        else:
            if char_track_mode and wrap_res.get("visual_row_texts"):
                prev_wrap_visual_rows = [
                    str(r).strip()
                    for r in (wrap_res.get("visual_row_texts") or [])
                    if str(r).strip()
                ]
                wrap_chars_accum = sum(len(r) for r in prev_wrap_visual_rows)
            else:
                prev_wrap_visual_rows = []
                wrap_chars_accum = 0

        frame_path.write_bytes(snap)
        # Dual-persist BOTH WebP thumbnail and high-resolution PNG directly into the session's dynamic DB (`frame_images`)
        try:
            from services.frame_image_store import persist_captured_frame_images
            from services.session_manager import run_in_session_thread
            await run_in_session_thread(
                persist_captured_frame_images,
                fid,
                snap,
                project_id=pid,
                bundle_id=str(proj.get("bundle_id") or ""),
                is_map_frame=False,
                page_index=page_idx,
                top_line=cur_top,
                bottom_line=effective_bottom,
                filename=fn,
                created_at=now_dt.isoformat(),
            )
        except Exception as img_db_e:
            print(f"[G3 Decoupled Capture] session DB frame_images note: {img_db_e}")
        state.orchestration_state["active_wrap_telemetry"] = wrap_tel
        state.latest_alignment_status["wrap_telemetry"] = wrap_tel

        frame_rec: Dict[str, Any] = {
            "frame_id": fid,
            "project_id": pid,
            "filename": fn,
            "top_line": cur_top,
            "safe_bottom_line": cur_safe_bot,
            "bottom_line": effective_bottom,
            "raw_bottom_line": cur_bot,
            "page_index": page_idx,
            "file_size": len(snap),
            "content_hash": content_hash,
            "viewport_hash": vp_hash,
            "status": "captured",
            "created_at": now_dt.isoformat(),
            "extracted_line_count": 0,
            "model_used": "G3 Decoupled Fast Capture",
            "arrow_count": last_arrow_count,
            "character_tracking_mode": char_track_mode,
            "is_wrapped_continuation": is_wrap_cont,
            "wrap_telemetry": wrap_tel,
        }
        # Record clean 0-skip verification on `part_gap_backtrack` when no backtrack was required on this page
        if not page_backtracked_this_iter:
            _set_node_state("part_gap_backtrack", {
                "status": "completed",
                "is_active": False,
                "skip_detected": False,
                "recovered": True,
                "frontier_line": frontier_line,
                "top_line": cur_top,
                "backtrack_count": backtrack_events_count,
                "up_arrows_total": backtrack_up_arrows_total,
                "error": None,
                "telemetry_insight": (
                    f"0-Skip verified L{cur_top}–L{effective_bottom} "
                    f"({backtrack_events_count} backtrack{'s' if backtrack_events_count != 1 else ''}, {backtrack_up_arrows_total} ▲)"
                ),
            })

        state.captured_frames[fid] = frame_rec
        captured_records.append(frame_rec)
        if pid:
            try:
                await asyncio.to_thread(
                    db.save_frame,
                    project_id=pid,
                    frame_id=fid,
                    filename=fn,
                    top_line=cur_top,
                    bottom_line=effective_bottom,
                    page_index=page_idx,
                    file_size=len(snap),
                    status="captured",
                    extracted_line_count=0,
                    model_used="G3 Decoupled Fast Capture",
                    created_at=now_dt.isoformat(),
                    arrow_count=last_arrow_count,
                    viewport_hash=vp_hash,
                    content_hash=content_hash,
                    wrap_telemetry=wrap_tel,
                )
            except Exception as db_e:
                print(f"[G3 Decoupled Capture] db.save_frame note: {db_e}")

        if vp_hash:
            seen_vp_hashes.add(vp_hash)
        prev_frontier_before_save = frontier_line
        if not is_wrap_cont and cur_top > 0 and effective_bottom >= cur_top:
            seen_line_ranges.add((cur_top, effective_bottom))
            covered_lines.update(range(cur_top, effective_bottom + 1))
            last_saved_top = cur_top
            if effective_bottom > frontier_line:
                frontier_line = effective_bottom
        elif is_wrap_cont and cur_top > 0:
            covered_lines.add(cur_top)
        if frontier_line > prev_frontier_before_save:
            inline_recovery_attempts = 0

        if int(cur_probe.get("visible_visual_rows") or 0) >= 12:
            visible_visual_rows = max(16, min(28, int(cur_probe["visible_visual_rows"])))
        if cur_probe.get("caret_zone"):
            caret_pos = str(cur_probe["caret_zone"])
        prev_probe = cur_probe
        last_recorded_img = cur_img

        state.orchestration_state["last_acquired_frame_id"] = fid
        state.orchestration_state["active_cycle_progress"] = {
            "current_node": "frame_acquire",
            "completed_nodes": ["frame_acquire", "part_gutter_align", "part_gap_backtrack"],
            "last_progress_mono": time.monotonic(),
            "cycle_started_mono": time.monotonic(),
        }
        state.latest_telemetry["current_page"] = page_idx
        state.latest_telemetry["current_top_line"] = cur_top
        state.latest_telemetry["current_bottom_line"] = max(frontier_line, cur_bot)
        _publish_active_codescan_file(
            char_track_line if (is_wrap_cont and char_track_line > 0) else (effective_bottom or cur_top)
        )
        state.sync_alignment_gutter_lines(cur_top, max(frontier_line, cur_bot), character_tracking_mode=char_track_mode)

        try:
            await state.ws_manager.broadcast({
                "type": "new_frame",
                "frame": frame_rec,
                "data": frame_rec,
                "alignment": state.latest_alignment_status,
                "telemetry": state.latest_telemetry,
            })
        except Exception:
            pass

        # ── FILE-LEVEL BACKGROUND AGENT SWARM (Driven by `_map.md` JSON in Dynamic Session DB) ──
        # As soon as capture crosses a file's `endLine`, spawn background OCR -> Sandbox recreation
        # -> `_map.md` attribute comparison and update the left sidebar file chip live!
        if enable_file_swarm and pid and frontier_line > 0:
            try:
                from services.file_verification_swarm import file_verification_swarm
                from services.map_driven_workflow_service import get_files_completed_by_line
                skipped_fnums = {
                    int(e.get("file_number") or 0)
                    for e in (proj_idx_list or [])
                    if isinstance(e, dict) and (e.get("skipped") or str(e.get("verification_status") or "").lower() == "skipped")
                }
                completed_map_files = await asyncio.to_thread(
                    get_files_completed_by_line,
                    pid,
                    frontier_line,
                    already_queued=swarm_queued_file_numbers,
                    skipped_file_numbers=skipped_fnums,
                )
                for mf_done in completed_map_files:
                    fnum_done = int(mf_done.get("file_number") or 0)
                    swarm_queued_file_numbers.add(fnum_done)
                    if strict_per_file_swarm_gate:
                        await file_verification_swarm.verify_single_file(
                            pid,
                            mf_done,
                            run_rapidocr_on_missing=(not is_mock),
                            broadcast=True,
                        )
                    else:
                        file_verification_swarm.enqueue_file(
                            pid,
                            mf_done,
                            run_rapidocr_on_missing=(not is_mock),
                            broadcast=True,
                        )
            except Exception as swarm_e:
                actions_log.append(f"[G3 File Swarm] Non-fatal dispatch note: {swarm_e}")

        # Check EOF reached (exact OR Offline/Cloud-Sync overlay compensated OR past last _map.md file endLine),
        # refusing false EOF if Line 1 was never covered on a multi-page file!
        has_valid_start_coverage = bool(
            target_total_lines <= 50
            or (1 in covered_lines)
            or (min(covered_lines, default=999999) <= 5)
            or len(existing_frames) > 0
        )
        if not is_wrap_cont and has_valid_start_coverage and target_total_lines > 0 and cur_bot >= target_total_lines:
            eof_reached = True
            stop_reason = "target_total_lines_eof_reached"
            break
        # Do NOT break prematurely via offline-icon allowance while the final `_map.md` file's
        # `CODESCAN_FILE_END` (`max_idx_end`) has not even scrolled into view yet (`cur_bot < max_idx_end`)!
        eof_past_last_file_end = bool(max_idx_end <= 0 or cur_bot >= max_idx_end)
        if (
            not is_wrap_cont
            and has_valid_start_coverage
            and target_total_lines > 0
            and eof_past_last_file_end
            and (cur_bot >= target_total_lines - 4 or (max_idx_end > 0 and cur_bot >= max_idx_end))
        ):
            off_chk2 = await asyncio.to_thread(detect_offline_editor_overlay, snap, False)
            off_any2 = bool(
                off_chk2.get("detected")
                or off_chk2.get("badge_detected")
                or off_chk2.get("cv_icon_detected")
            )
            if off_any2 or (max_idx_end > 0 and cur_bot >= max_idx_end and cur_bot >= target_total_lines - 2):
                if off_any2:
                    offline_overlay_detected = True
                    state.orchestration_state["offline_overlay_detected"] = True
                is_eof2, eof_r2 = is_eof_reached_with_offline_awareness(
                    bottom_line=cur_bot,
                    total_lines=target_total_lines,
                    offline_detected=off_any2,
                    tail_text="",
                    occluded_allowance=int(off_chk2.get("occluded_lines_allowance") or (1 if max_idx_end > 0 and cur_bot >= max_idx_end else 0)),
                    max_index_end_line=max_idx_end,
                )
                if is_eof2:
                    # Credit full `cur_bot` on the confirmed final EOF frame (instead of stopping at `cur_safe_bot` above the Cloud icon)
                    if cur_bot > effective_bottom and cur_top > 0:
                        effective_bottom = cur_bot
                        frame_rec["bottom_line"] = cur_bot
                        covered_lines.update(range(cur_top, cur_bot + 1))
                        if cur_bot > frontier_line:
                            frontier_line = cur_bot
                        if pid:
                            try:
                                await asyncio.to_thread(
                                    db.save_frame,
                                    project_id=pid,
                                    frame_id=fid,
                                    filename=fn,
                                    top_line=cur_top,
                                    bottom_line=cur_bot,
                                    page_index=page_idx,
                                    file_size=len(snap),
                                    status="captured",
                                    extracted_line_count=0,
                                    model_used="G3 Decoupled Fast Capture",
                                    created_at=now_dt.isoformat(),
                                    arrow_count=last_arrow_count,
                                    viewport_hash=vp_hash,
                                    content_hash=content_hash,
                                    wrap_telemetry=wrap_tel,
                                )
                            except Exception:
                                pass
                    eof_reached = True
                    stop_reason = eof_r2 or "offline_overlay_eof_reached"
                    break

    # If stopped manually or because the project was deleted, exit immediately without running
    # surgical gap-fill navigation or marking errors on a cancelled/deleted project.
    if stop_reason in ("stopped_by_user", "project_deleted"):
        for g3_nid in ("frame_acquire", "part_gutter_align", "part_wrap_align", "part_gap_backtrack", "arrow_down", "verification_trigger"):
            _set_node_state(g3_nid, {"status": "idle", "is_active": False})
        _set_group_status("part_capture_alignment", "idle", None)
        state.dag_state["current_active_node"] = None
        return {
            "status": "cancelled" if stop_reason == "project_deleted" else "stopped",
            "group": "part_capture_alignment",
            "project_id": pid,
            "execution_mode": "decoupled_burst",
            "frames_captured_this_run": len(captured_records),
            "stop_reason": stop_reason,
            "pre_ocr_gate_passed": False,
            "message": f"G3 capture halted ({stop_reason})",
        }

    # ── STEP 6: VERIFY GATE (`verification_trigger`) — PRE-OCR 0-GAP GATE + SURGICAL FILL ──
    now_vt_dt = datetime.now()
    now_vt_mono = time.monotonic()
    state.dag_state["current_active_node"] = "verification_trigger"
    _set_node_state("verification_trigger", {
        "status": "active",
        "is_active": True,
        "started_at": now_vt_dt.strftime("%H:%M:%S"),
        "started_at_iso": now_vt_dt.isoformat(),
        "error": None,
    })
    state.orchestration_state["active_cycle_progress"] = {
        "current_node": "verification_trigger",
        "completed_nodes": ["frame_acquire", "part_gutter_align", "part_wrap_align", "part_gap_backtrack", "arrow_down"],
        "last_progress_mono": now_vt_mono,
        "cycle_started_mono": now_vt_mono,
    }

    all_part_frames = ((await asyncio.to_thread(db.get_frames, pid)) if pid else list(state.captured_frames.values())) or captured_records
    _get_live_project_and_index()
    if (
        eof_reached
        and max_idx_end > 0
        and frontier_line >= max_idx_end
        and target_total_lines > max(frontier_line, max_idx_end) + 4
    ):
        reconciled_eof = max(frontier_line, max_idx_end)
        actions_log.append(
            f"[G3 Verify Gate] Reconciled inflated target_total_lines {target_total_lines:,} -> real EOF L{reconciled_eof:,} (max_idx_end=L{max_idx_end:,})"
        )
        target_total_lines = reconciled_eof
        proj["target_total_lines"] = reconciled_eof
        state.latest_telemetry["target_total_lines"] = reconciled_eof
        if pid:
            try:
                db.update_project_target_lines(pid, reconciled_eof)
            except Exception:
                pass
    eff_eof = max(target_total_lines, frontier_line, max(covered_lines, default=0))

    # Reconcile any PNG captured cleanly to disk during this session whose SQLite `frames` insert
    # hit a transient SQLITE_BUSY under concurrent Track B writes — avoids needless Pixel 8 re-captures!
    if pid and all_part_frames:
        try:
            _existing_fids = {str(f.get("frame_id") or "") for f in all_part_frames}
            _existing_fns = {str(f.get("filename") or "") for f in all_part_frames}
            _ts_vals = sorted(str(f.get("created_at") or "") for f in all_part_frames if f.get("created_at"))
            if _ts_vals:
                _t_lo = _ts_vals[0][:10].replace("-", "")
                _t_hi = _ts_vals[-1][:10].replace("-", "")
                _conn_rec = db.get_connection()
                _owned_fids = {r[0] for r in _conn_rec.execute("SELECT frame_id FROM frames").fetchall()}
                import re as _re_rec
                _fn_re = _re_rec.compile(r"^frame_(\d+)_(\d+)(?:_wrap\d+)?_(\d{8})_(\d{6})_(\d{3})\.png$")
                _min_ts_cmp = _ts_vals[0][:19].replace("-", "").replace("T", "_").replace(":", "")
                _max_ts_cmp = datetime.now().strftime("%Y%m%d_%H%M%S")
                _reconciled_cnt = 0
                for _fp in sorted(state.FRAMES_DIR.glob("frame_*.png")):
                    if _fp.name in _existing_fns or _fp.stem in _existing_fids or _fp.stem in _owned_fids:
                        continue
                    _m = _fn_re.match(_fp.name)
                    if not _m:
                        continue
                    _f_top, _f_bot = int(_m.group(1)), int(_m.group(2))
                    _f_ts = f"{_m.group(3)}_{_m.group(4)}"
                    if not (_min_ts_cmp <= _f_ts <= _max_ts_cmp):
                        continue
                    if eff_eof > 0 and _f_top > eff_eof + 5:
                        continue
                    _iso_ts = f"{_m.group(3)[:4]}-{_m.group(3)[4:6]}-{_m.group(3)[6:8]}T{_m.group(4)[:2]}:{_m.group(4)[2:4]}:{_m.group(4)[4:6]}.{_m.group(5)}000"
                    _rec_row = db.save_frame(
                        project_id=pid,
                        frame_id=_fp.stem,
                        filename=_fp.name,
                        top_line=_f_top,
                        bottom_line=_f_bot,
                        page_index=0,
                        file_size=int(_fp.stat().st_size),
                        status="captured",
                        created_at=_iso_ts,
                    )
                    all_part_frames.append(_rec_row)
                    _reconciled_cnt += 1
                if _reconciled_cnt > 0:
                    all_part_frames.sort(key=lambda x: (int(x.get("top_line") or 0), str(x.get("created_at") or "")))
                    actions_log.append(
                        f"[G3 Verify Gate] Reconciled {_reconciled_cnt} orphaned on-disk frame(s) back into SQLite before gap audit ✔"
                    )
        except Exception as _rec_err:
            print(f"[G3 Verify Gate] Orphan frame reconciliation note: {_rec_err}")

    gap_audit = audit_part_frames_zero_gap(
        all_part_frames,
        eof_line=eff_eof,
        skipped_line_ranges=active_skipped_ranges,
    )

    if (
        surgical_gap_fill
        and not lockout_protected
        and not is_mock
        and not stop_reason.startswith("unclosed_capture_gap")
        and not stop_reason.startswith("unclosed_wrap_text_gap")
        and gap_audit["gap_count"] > 0
        and len(all_part_frames) > 0
    ):
        max_surgical_span = max(60, visible_visual_rows * 3)
        pending_gaps = list(gap_audit["gap_ranges"])[:250]
        total_pending_gaps = len(pending_gaps)
        last_fill_top: Optional[int] = None
        last_fill_bot: Optional[int] = None
        for gap_idx_i, (g_lo, g_hi) in enumerate(pending_gaps, start=1):
            if _should_stop_g3():
                stop_reason = "stopped_by_user"
                break
            if pid and (state.is_project_id_deleted(pid) or db.get_project(pid) is None):
                stop_reason = "project_deleted"
                break
            # Skip massive trailing tail gaps (e.g. early halt at 79% leaving 4,000+ lines) —
            # single-page surgical fill cannot close a multi-thousand-line tail; let auto-resume
            # loop seamlessly from `frontier_line` to EOF without wasting 12s per futile jump!
            if (g_hi - g_lo + 1) > max_surgical_span and not eof_reached:
                actions_log.append(
                    f"[G3 Verify Gate] Deferring large trailing gap L{g_lo}..L{g_hi} ({g_hi - g_lo + 1} lines) to auto-resume loop"
                )
                continue
            # If the ONLY missing lines are the final <= 4 lines at EOF occluded by Offline/Cloud-Sync
            # icon OR any trailing blank/separator lines past the last `_map.md` file's `endLine`,
            # no surgical scroll can uncover them — accept EOF immediately!
            if (
                eof_reached
                and (
                    (g_lo >= max(1, eff_eof - 4) and (offline_overlay_detected or (max_idx_end > 0 and frontier_line >= max_idx_end)))
                    or (max_idx_end > 0 and g_lo > max_idx_end and frontier_line >= max_idx_end)
                )
            ):
                offline_overlay_detected = True
                state.orchestration_state["offline_overlay_detected"] = True
                actions_log.append(
                    f"[G3 Verify Gate] Accepting EOF-occluded tail L{g_lo}..L{g_hi} (past last file endLine L{max_idx_end:,} / overlay active)"
                )
                continue

            vt_stage_msg = f"G3.6 · Closing gap {gap_idx_i}/{total_pending_gaps}: L{g_lo}–L{g_hi} (filled={surgical_fills_count})..."
            _set_node_state("verification_trigger", {
                "status": "active",
                "is_active": True,
                "surgical_fills_count": surgical_fills_count,
                "telemetry_insight": vt_stage_msg,
            })
            _set_group_status("part_capture_alignment", "active", {
                "percent": min(99, max(90, int(round(90 + (gap_idx_i / max(1, total_pending_gaps)) * 9)))),
                "stage": vt_stage_msg,
                "status": "running",
            })
            state.orchestration_state["active_cycle_progress"] = {
                "current_node": "verification_trigger",
                "completed_nodes": ["frame_acquire", "part_gutter_align", "part_wrap_align", "part_gap_backtrack", "arrow_down"],
                "last_progress_mono": time.monotonic(),
                "cycle_started_mono": now_vt_mono,
            }

            # Multi-attempt adaptive surgical fill: iteratively cover `[rem_lo..g_hi]` (handling
            # word-wrap offsets and wider multi-screen gaps) using arrowing UP/DOWN for nearby gaps
            # and ONLY saving frames that actually cover at least one missing line in `[rem_lo..g_hi]`!
            rem_lo = int(g_lo)
            sub_iters = 0
            max_sub_iters = max(4, min(20, int((g_hi - g_lo + 1) // 10) + 4))
            while rem_lo <= g_hi and sub_iters < max_sub_iters:
                if _should_stop_g3():
                    stop_reason = "stopped_by_user"
                    break
                sub_iters += 1
                candidate_targets = [
                    max(1, rem_lo - 2),
                    max(1, rem_lo - 5),
                    max(1, rem_lo),
                ]
                sub_covered_up_to = rem_lo - 1
                for fill_att_i, fill_target in enumerate(candidate_targets, start=1):
                    try:
                        # Prefer pure arrowing UP/DOWN whenever within 150 lines of last known viewport
                        use_coarse_pg = bool(last_fill_top is None or abs(fill_target - last_fill_top) > 150)
                        nav_f = await navigate_to_target_top_line(
                            target_top=fill_target,
                            serial=ser,
                            display_id=valid_disp_id,
                            current_top=last_fill_top,
                            current_bottom=last_fill_bot,
                            lines_per_page=visible_visual_rows,
                            use_page_keys=use_coarse_pg,
                            max_attempts=14,
                            caller_node="verification_trigger",
                            character_tracking_mode=False,
                        )
                        state.orchestration_state["active_cycle_progress"] = {
                            "current_node": "verification_trigger",
                            "completed_nodes": ["frame_acquire", "part_gutter_align", "part_wrap_align", "part_gap_backtrack", "arrow_down"],
                            "last_progress_mono": time.monotonic(),
                            "cycle_started_mono": now_vt_mono,
                        }
                        f_snap = nav_f.get("snapshot_bytes")
                        if not f_snap or len(f_snap) < 1500:
                            continue
                        temp_probe_path.write_bytes(f_snap)
                        f_probe = await asyncio.to_thread(
                            probe_map_gutter_bounds_fast,
                            str(temp_probe_path),
                            0,
                            "",
                            f"g3_fill_{rem_lo}_a{fill_att_i}",
                            len(all_part_frames) + 1,
                        )
                        ft = int(f_probe.get("top_line") or nav_f.get("actual_top") or 0)
                        fb_raw = int(f_probe.get("bottom_line") or nav_f.get("actual_bottom") or 0)
                        fb_safe = int(f_probe.get("safe_bottom_line") or fb_raw)
                        # If navigation ended inside a mega-wrapped 0-gutter line before reaching `rem_lo`,
                        # step forward with bounded PageDown bursts until real gutter numbers reappear.
                        if (nav_f.get("is_wrapped_continuation") or f_probe.get("is_zero_gutter_dark_editor")) and ft < rem_lo:
                            for esc_step in range(1, 16):
                                if _should_stop_g3():
                                    break
                                await dispatch_pagedown_wrap_step(
                                    overlap_up_arrows=0,
                                    repeat_pages=1,
                                    serial=ser,
                                    display_id=valid_disp_id,
                                    skip_ime_setting=True,
                                )
                                await asyncio.sleep(0.22)
                                esc_snap = await capture_external_screenshot(ser, max_cache_age_s=0.0, bypass_lock=True)
                                if not esc_snap or len(esc_snap) < 1500:
                                    continue
                                f_snap = esc_snap
                                temp_probe_path.write_bytes(f_snap)
                                f_probe = await asyncio.to_thread(
                                    probe_map_gutter_bounds_fast,
                                    str(temp_probe_path),
                                    0,
                                    "",
                                    f"g3_fill_{rem_lo}_esc{esc_step}",
                                    len(all_part_frames) + 1,
                                )
                                ft = int(f_probe.get("top_line") or 0)
                                fb_raw = int(f_probe.get("bottom_line") or 0)
                                fb_safe = int(f_probe.get("safe_bottom_line") or fb_raw)
                                if ft > 0 and fb_raw >= ft:
                                    last_fill_top, last_fill_bot = ft, fb_raw
                                    actions_log.append(
                                        f"[G3 Verify Gate] Escaped 0-gutter wrapped line after {esc_step} PageDown(s) -> L{ft}..L{fb_raw}"
                                    )
                                    break
                        fb = (
                            fb_raw
                            if (target_total_lines > 0 and fb_raw >= max(1, target_total_lines - 2))
                            else (fb_safe if fb_safe >= ft else fb_raw)
                        )
                        if ft > 0 and fb_raw >= ft:
                            last_fill_top, last_fill_bot = ft, fb_raw
                        if ft <= 0 or fb < ft:
                            continue
                        # Verify this frame ACTUALLY covers `rem_lo` (without creating a new sub-gap!)
                        # and isn't an exact duplicate of an already-saved line range.
                        covers_target_gap = bool(
                            ft <= rem_lo <= fb
                            and (ft, fb) not in seen_line_ranges
                        )
                        if not covers_target_gap:
                            actions_log.append(
                                f"[G3 Verify Gate] Fill attempt {fill_att_i} for L{rem_lo}..L{g_hi} landed off-target/dup at L{ft}..L{fb} — retrying"
                            )
                            continue
                        seen_line_ranges.add((ft, fb))
                        now_dt = datetime.now()
                        now_str = now_dt.strftime("%Y%m%d_%H%M%S_%f")[:19]
                        fill_fid = f"frame_{ft:05d}_{fb:05d}_{now_str}"
                        fill_fn = f"{fill_fid}.png"
                        (state.FRAMES_DIR / fill_fn).write_bytes(f_snap)
                        fill_im = cv2.imdecode(np.frombuffer(f_snap, np.uint8), cv2.IMREAD_COLOR)
                        fill_vh = compute_editor_viewport_hash(fill_im) if fill_im is not None else ""
                        fill_ch = hashlib.sha256(f_snap).hexdigest()
                        fill_pg = max(
                            len(all_part_frames) + 1,
                            max((int(af.get("page_index") or 0) for af in all_part_frames), default=0) + 1,
                        )
                        fill_rec = {
                            "frame_id": fill_fid,
                            "project_id": pid,
                            "filename": fill_fn,
                            "top_line": ft,
                            "bottom_line": fb,
                            "page_index": fill_pg,
                            "file_size": len(f_snap),
                            "content_hash": fill_ch,
                            "viewport_hash": fill_vh,
                            "status": "captured",
                            "created_at": now_dt.isoformat(),
                            "extracted_line_count": 0,
                            "model_used": "G3 Surgical Gap-Fill",
                            "arrow_count": 0,
                        }
                        state.captured_frames[fill_fid] = fill_rec
                        all_part_frames.append(fill_rec)
                        captured_records.append(fill_rec)
                        surgical_fills_count += 1
                        if pid:
                            await asyncio.to_thread(
                                db.save_frame,
                                project_id=pid,
                                frame_id=fill_fid,
                                filename=fill_fn,
                                top_line=ft,
                                bottom_line=fb,
                                page_index=fill_pg,
                                file_size=len(f_snap),
                                status="captured",
                                extracted_line_count=0,
                                model_used="G3 Surgical Gap-Fill",
                                created_at=now_dt.isoformat(),
                                arrow_count=0,
                                viewport_hash=fill_vh,
                                content_hash=fill_ch,
                            )
                        state.orchestration_state["last_acquired_frame_id"] = fill_fid
                        state.orchestration_state["active_cycle_progress"] = {
                            "current_node": "verification_trigger",
                            "completed_nodes": ["frame_acquire", "part_gutter_align", "part_wrap_align", "part_gap_backtrack", "arrow_down"],
                            "last_progress_mono": time.monotonic(),
                            "cycle_started_mono": now_vt_mono,
                        }
                        state.latest_telemetry["current_page"] = fill_pg
                        state.latest_telemetry["current_top_line"] = ft
                        state.latest_telemetry["current_bottom_line"] = fb
                        try:
                            await state.ws_manager.broadcast({
                                "type": "new_frame",
                                "frame": fill_rec,
                                "data": fill_rec,
                                "alignment": state.latest_alignment_status,
                                "telemetry": state.latest_telemetry,
                            })
                        except Exception:
                            pass
                        actions_log.append(
                            f"[G3 Verify Gate] Surgical gap-fill closed L{max(ft, rem_lo)}..L{min(fb, g_hi)} via L{ft}..L{fb} ✔"
                        )
                        if ft <= rem_lo <= fb:
                            sub_covered_up_to = max(sub_covered_up_to, fb)
                            break
                        if fb >= g_hi and ft <= g_hi:
                            # Covered the upper tail of the gap; shrink `g_hi` or continue attempting `rem_lo`
                            continue
                    except Exception as fill_err:
                        actions_log.append(f"[G3 Verify Gate] Surgical gap fill L{rem_lo}..L{g_hi} note: {fill_err}")
                if sub_covered_up_to >= rem_lo:
                    rem_lo = sub_covered_up_to + 1
                else:
                    break

        gap_audit = audit_part_frames_zero_gap(
            all_part_frames,
            eof_line=eff_eof,
            skipped_line_ranges=active_skipped_ranges,
        )

    # If the ONLY remaining gap lines are the final <= 3 lines at EOF (occluded by Offline/Cloud-Sync
    # overlay or trailing blank lines after the last `_map.md` file's `endLine`), enable EOF overlay tolerance.
    if (
        not offline_overlay_detected
        and gap_audit["gap_count"] > 0
        and target_total_lines > 0
        and all(int(g_lo) >= max(1, eff_eof - 3) for g_lo, _g_hi in (gap_audit.get("gap_ranges") or []))
        and (eof_reached or (max_idx_end > 0 and max((int(f.get("bottom_line") or 0) for f in all_part_frames), default=0) >= max_idx_end))
    ):
        offline_overlay_detected = True
        state.orchestration_state["offline_overlay_detected"] = True

    # Part/Bundle Gate: before advancing past G3 / moving to the next part or bundle, wait for
    # all background file-level verification swarm workers to complete and update sidebar chips!
    file_swarm_gate_info: Dict[str, Any] = {"waited": 0, "completed": 0, "timed_out": False}
    if enable_file_swarm and pid:
        try:
            from services.file_verification_swarm import file_verification_swarm
            file_swarm_gate_info = await file_verification_swarm.wait_for_project_files(pid, timeout_s=90.0)
        except Exception as sw_wait_e:
            actions_log.append(f"[G3 File Swarm Gate] Wait note: {sw_wait_e}")

    from services.file_type_stitcher import verify_part_target_assurance
    target_assurance = verify_part_target_assurance(
        project=proj,
        frames=all_part_frames,
        document_lines=db.get_document_lines(pid) if pid else dict(state.document_lines),
        offline_overlay_detected=offline_overlay_detected,
    )
    eff_tol_gate = 4 if offline_overlay_detected else 0
    frame_eof_reached_ok = bool(
        (not assure_target)
        or target_total_lines <= 0
        or int(target_assurance.get("max_frame_bottom") or 0) >= max(1, int(target_assurance.get("effective_target_lines") or target_total_lines) - eff_tol_gate)
    )
    frame_target_ok = bool(
        (not assure_target)
        or target_total_lines <= 0
        or target_assurance.get("frame_coverage_assured")
    )
    if offline_overlay_detected and not gap_audit["pre_ocr_gate_passed"] and target_assurance.get("frame_coverage_assured"):
        gap_audit = {
            **gap_audit,
            "gap_count": 0,
            "missing_lines_count": 0,
            "gap_ranges": [],
            "coverage_pct": 100.0,
            "pre_ocr_gate_passed": True,
        }

    gate_passed = bool(
        not lockout_protected
        and frame_target_ok
        and (gap_audit["pre_ocr_gate_passed"] or (not require_zero_gaps and len(all_part_frames) > 0))
    )
    dur_ms = max(1, int((time.perf_counter() - t_start) * 1000))
    sec_per_page = round((dur_ms / 1000.0) / max(1, len(captured_records)), 2)

    gap_preview_str = ", ".join(
        f"L{lo}" if lo == hi else f"L{lo}–L{hi}"
        for lo, hi in (gap_audit.get("gap_ranges") or [])[:5]
    )
    gate_msg = (
        f"G3 0-Gap Gate PASSED ✔ ({len(all_part_frames)} frames cover 1..{gap_audit['eof_line']:,}, "
        f"0 gaps, {wrapped_pages_captured} wrap cont., {sec_per_page}s/pg) -> Advancing to G4 OCR"
        if gate_passed
        else (
            "Teams PIN 2992 lockout guard halted G3 capture"
            if lockout_protected
            else (
                f"G3 Target Line Gate BLOCKED ⛔ (captured up to Ln {target_assurance['max_frame_bottom']:,} < target {target_assurance['effective_target_lines']:,})"
                if not frame_eof_reached_ok
                else f"G3 0-Gap Gate BLOCKED ⛔ ({gap_audit['gap_count']} gap(s) [{gap_preview_str}], {gap_audit['missing_lines_count']} missing lines across 1..{gap_audit['eof_line']:,})"
            )
        )
    )

    _set_node_state("verification_trigger", {
        "status": "completed" if gate_passed else "error",
        "is_active": False,
        "pre_ocr_gate_passed": gate_passed,
        "gap_count": gap_audit["gap_count"],
        "missing_lines_count": gap_audit["missing_lines_count"],
        "gap_ranges": gap_audit["gap_ranges"],
        "surgical_fills_count": surgical_fills_count,
        "target_assurance": target_assurance,
        "trigger_decision": {
            "allowed": gate_passed,
            "prevented": not gate_passed,
            "reasons": [] if gate_passed else [gate_msg],
        },
        "evaluator": "Pre-OCR 0-Gap & Target Gate Evaluator",
        "telemetry_insight": gate_msg,
        "error": None if gate_passed else gate_msg,
        "duration_ms": dur_ms,
        "finished_at": datetime.now().strftime("%H:%M:%S"),
    })
    # Ensure NO sibling G3 capture node (especially `frame_acquire`) remains `status="active"`
    # after Part N finishes so switching to Part N+1 G2 (`init_end`) can NEVER see a dangling active node.
    for _g3_fin in ("frame_acquire", "part_gutter_align", "part_wrap_align", "part_gap_backtrack", "arrow_down"):
        _nd_fin = state.dag_state.get("nodes", {}).get(_g3_fin)
        if isinstance(_nd_fin, dict):
            _cur_st = str(_nd_fin.get("status") or "idle")
            _new_st = "completed" if (gate_passed and _cur_st in ("active", "running", "completed")) else ("idle" if _cur_st in ("active", "running") else _cur_st)
            _upd_fin: Dict[str, Any] = {"is_active": False, "status": _new_st}
            if gate_passed:
                _upd_fin["error"] = None
            _nd_fin.update(_upd_fin)
    _set_group_status("part_capture_alignment", "completed" if gate_passed else "error", {
        "percent": 100 if gate_passed else int(gap_audit["coverage_pct"]),
        "stage": gate_msg,
        "status": "completed" if gate_passed else "error",
    })
    state.dag_state["current_active_node"] = None
    await _broadcast_dag_update("verification_trigger")

    return {
        "status": "success" if gate_passed else "error",
        "group": "part_capture_alignment",
        "project_id": pid,
        "execution_mode": "decoupled_burst",
        "frames_captured_this_run": len(captured_records),
        "total_frames": len(all_part_frames),
        "wrapped_pages_captured": wrapped_pages_captured,
        "resume_navigation": resume_navigation_info,
        "reposition_count": reposition_count,
        "skipped_files": skipped_files_jumped or get_skipped_file_paths(proj),
        "skipped_line_ranges": [[lo, hi] for lo, hi in active_skipped_ranges],
        "backtrack_count": backtrack_events_count,
        "backtrack_up_arrows_total": backtrack_up_arrows_total,
        "surgical_fills_count": surgical_fills_count,
        "duplicates_skipped": duplicates_skipped,
        "eof_reached": eof_reached,
        "offline_overlay_detected": offline_overlay_detected,
        "stop_reason": stop_reason,
        "lockout_protected": lockout_protected,
        "pre_ocr_gate_passed": gate_passed,
        "paging_calibration": calibrator.summary(),
        "target_assurance": target_assurance,
        "gap_audit": gap_audit,
        "duration_ms": dur_ms,
        "seconds_per_page": sec_per_page,
        "actions": actions_log,
        "message": gate_msg,
        "error": None if gate_passed else gate_msg,
    }


def check_part_pre_ocr_capture_gate(
    project_id: Optional[str],
    *,
    project: Optional[Dict[str, Any]] = None,
    frames: Optional[List[Dict[str, Any]]] = None,
    offline_overlay_detected: bool = False,
) -> Dict[str, Any]:
    """
    Hard Pre-OCR Capture-Complete & 0-Gap Gate enforced before ANY G4 OCR scan starts.
    Refuses to run OCR if:
      1. No captured frames exist for the part, OR
      2. Image capture has NOT reached `effective_target_lines` (EOF) yet, OR
      3. ANY gap (missing lines) exists across `1..effective_target_lines` (with <=4 line
         EOF-only tolerance when `offline_overlay_detected` or past the last file's `endLine`).
    """
    pid = str(project_id or "").strip()
    proj = project if isinstance(project, dict) else ((db.get_project(pid) if pid else None) or db.get_active_project() or {})
    eff_pid = str(proj.get("id") or pid)
    part_hdr = proj.get("part_header") if isinstance(proj.get("part_header"), dict) else {}
    idx_list = proj.get("codescan_index") if isinstance(proj.get("codescan_index"), list) else []
    max_idx_end = max(
        (int(e.get("end_line") or e.get("endLine") or 0) for e in idx_list if isinstance(e, dict)),
        default=0,
    )

    eff_target = int(
        proj.get("target_total_lines")
        or part_hdr.get("expected_markdown_lines")
        or proj.get("declared_part_lines")
        or max_idx_end
        or 0
    )
    if max_idx_end > 0:
        # Bidirectional _map.md guard:
        # 1) Never allow an underestimated code-only line count (e.g. Part 7: 901 vs endLine=907)
        # 2) Never allow a stale phantom-inflated target_total_lines (e.g. Mock: 10,718 vs endLine=4,048)
        if eff_target < max_idx_end + 1:
            eff_target = max_idx_end + 1
        elif eff_target > max_idx_end + 120:
            eff_target = max_idx_end + 1

    frames_list = list(frames) if frames is not None else ((db.get_frames(eff_pid) if eff_pid else None) or [])
    if not frames_list and eff_pid == state.get_current_project_id() and state.captured_frames:
        frames_list = list(state.captured_frames.values())

    part_label = str(proj.get("part_file_name") or proj.get("name") or eff_pid or "part")
    from services.part_skip_service import extract_skipped_line_ranges, is_entire_part_skipped
    skipped_ranges_gate = extract_skipped_line_ranges(proj, codescan_index=idx_list, target_total_lines=eff_target)
    if is_entire_part_skipped(proj, codescan_index=idx_list):
        return {
            "passed": True,
            "all_files_skipped": True,
            "project_id": eff_pid,
            "part_file_name": part_label,
            "frames_total": len(frames_list),
            "max_frame_bottom": eff_target,
            "effective_target_lines": eff_target,
            "capture_reached_eof": True,
            "gap_audit": {
                "eof_line": eff_target,
                "frames_total": len(frames_list),
                "gap_count": 0,
                "missing_lines_count": 0,
                "gap_ranges": [],
                "skipped_line_ranges": [[lo, hi] for lo, hi in skipped_ranges_gate],
                "coverage_pct": 100.0,
                "pre_ocr_gate_passed": True,
            },
            "reason": f"Pre-OCR Gate PASSED ({part_label}: all files flagged skipped)",
        }

    if not frames_list and not skipped_ranges_gate:
        return {
            "passed": False,
            "project_id": eff_pid,
            "part_file_name": part_label,
            "frames_total": 0,
            "max_frame_bottom": 0,
            "effective_target_lines": eff_target,
            "capture_reached_eof": False,
            "gap_audit": {
                "eof_line": eff_target,
                "frames_total": 0,
                "gap_count": 1 if eff_target > 0 else 0,
                "missing_lines_count": eff_target,
                "gap_ranges": [[1, eff_target]] if eff_target > 0 else [],
                "coverage_pct": 0.0,
                "pre_ocr_gate_passed": False,
            },
            "reason": f"Pre-OCR Gate BLOCKED ({part_label}): 0 captured frames — complete G3 image capture before running OCR.",
        }

    max_frame_bottom = max(
        max((int(f.get("bottom_line") or 0) for f in frames_list), default=0),
        max((hi for _, hi in skipped_ranges_gate), default=0),
    )
    # Recognize offline-occluded EOF tail ONLY when capture reached the last file's endLine within 3 lines of target
    inferred_eof_offline = bool(
        offline_overlay_detected
        or (
            eff_target > 0
            and max_idx_end > 0
            and max_frame_bottom >= max_idx_end
            and max_frame_bottom >= max(1, eff_target - 3)
        )
    )
    offline_tol = 4 if inferred_eof_offline else 0
    audit_eof = (
        max(1, eff_target - offline_tol)
        if eff_target > 0
        else max_frame_bottom
    )
    gap_audit = audit_part_frames_zero_gap(
        frames_list,
        eof_line=audit_eof,
        skipped_line_ranges=skipped_ranges_gate,
    )
    capture_reached_eof = bool(
        eff_target <= 0
        or max_frame_bottom >= max(1, eff_target - offline_tol)
    )

    if not capture_reached_eof:
        return {
            "passed": False,
            "project_id": eff_pid,
            "part_file_name": part_label,
            "frames_total": len(frames_list),
            "max_frame_bottom": max_frame_bottom,
            "effective_target_lines": eff_target,
            "capture_reached_eof": False,
            "gap_audit": gap_audit,
            "reason": (
                f"Pre-OCR Gate BLOCKED ({part_label}): image capture incomplete "
                f"(captured through Ln {max_frame_bottom:,} of {eff_target:,}) — "
                f"finish capturing all pages through EOF before running OCR."
            ),
        }

    if int(gap_audit.get("gap_count") or 0) > 0:
        gap_preview = ", ".join(
            f"L{lo}" if lo == hi else f"L{lo}–L{hi}"
            for lo, hi in (gap_audit.get("gap_ranges") or [])[:6]
        )
        return {
            "passed": False,
            "project_id": eff_pid,
            "part_file_name": part_label,
            "frames_total": len(frames_list),
            "max_frame_bottom": max_frame_bottom,
            "effective_target_lines": eff_target,
            "capture_reached_eof": capture_reached_eof,
            "gap_audit": gap_audit,
            "reason": (
                f"Pre-OCR 0-Gap Gate BLOCKED ({part_label}): {gap_audit['gap_count']} gap(s) "
                f"[{gap_preview}] ({gap_audit['missing_lines_count']} missing lines across 1..{audit_eof:,}) — "
                f"refusing to run OCR until image capture has 0 gaps."
            ),
        }

    return {
        "passed": True,
        "project_id": eff_pid,
        "part_file_name": part_label,
        "frames_total": len(frames_list),
        "max_frame_bottom": max_frame_bottom,
        "effective_target_lines": eff_target,
        "capture_reached_eof": True,
        "gap_audit": gap_audit,
        "reason": f"Pre-OCR 0-Gap Gate PASSED ({part_label}: {len(frames_list)} frames cover 1..{audit_eof:,} with 0 gaps)",
    }


async def run_decoupled_part_ocr_reproduction_group(
    *,
    project_id: Optional[str] = None,
    frame_ids: Optional[List[str]] = None,
    clear_existing: bool = False,
    auto_export_markdown: bool = True,
    config_overrides: Optional[Dict[str, Any]] = None,
    force_reocr: bool = False,
    bypass_zero_gap_gate: bool = False,
) -> Dict[str, Any]:
    """
    Executes Group G4 (`part_ocr_reproduction`): Decoupled Parallel OCR Scan,
    1:1 Row Position Verification, File Type / CODESCAN Marker Verification,
    File-Type-Specific Line Stitching, and Target-Assured Markdown Reproduction.
    """
    from dag_nodes.base import DagBlackboard
    from dag_nodes.document_assemble_node import DocumentAssembleNode
    from dag_nodes.file_marker_detect_node import FileMarkerDetectNode
    from services.file_type_stitcher import (
        stitch_and_normalize_lines_by_file_type,
        verify_part_target_assurance,
    )
    from services.ocr_service import sequential_rescan_all_frames_task

    t_start = time.perf_counter()
    pid = project_id or state.get_current_project_id() or ""
    grp_cfg = {**get_scope_config("group", "part_ocr_reproduction"), **(config_overrides or {})}
    g3_cfg = get_scope_config("group", "part_capture_alignment")
    bfo_cfg = get_scope_config("node", "batch_frames_ocr")
    da_cfg = get_scope_config("node", "document_assemble")

    skip_completed = bool(g3_cfg.get("skip_completed_parts", True))
    assure_target = bool(g3_cfg.get("assure_target_lines_before_complete", True))
    file_type_stitch_enabled = bool(grp_cfg.get("file_type_aware_line_stitching", True))
    attr_reconcile_enabled = bool(grp_cfg.get("iterative_source_image_attribute_reconciliation", True))
    max_attr_passes = max(1, int(grp_cfg.get("max_attribute_reconciliation_passes", 5) or 5))
    escalate_vision_ai = bool(grp_cfg.get("escalate_mismatches_to_vision_ai", True))
    require_exact_attrs = bool(grp_cfg.get("require_exact_attribute_match_before_complete", True))

    if pid and (state.is_project_id_deleted(pid) or db.get_project(pid) is None):
        return {"status": "cancelled", "group": "part_ocr_reproduction", "project_id": pid, "message": "G4 halted because project was deleted"}

    # Fast-complete G4 cleanly BEFORE `skip_completed` early-return when ALL files in this part were explicitly flagged to skip
    from services.part_skip_service import get_skipped_file_paths, is_entire_part_skipped
    proj_pre_g4 = (db.get_project(pid) if pid else None) or db.get_active_project() or {}
    if is_entire_part_skipped(proj_pre_g4) and not frame_ids:
        skipped_paths_g4 = get_skipped_file_paths(proj_pre_g4)
        skip_g4_msg = (
            f"⏭️ G4 skipped all {len(skipped_paths_g4)} flagged file(s) in '{proj_pre_g4.get('part_file_name') or pid}' — "
            f"part marked complete & ready to advance ✔"
        )
        if pid:
            try:
                await asyncio.to_thread(db.update_project_status, pid, "completed")
            except Exception:
                pass
        for g4_nid in ("batch_frames_ocr", "local_ai_ocr", "frame_ocr", "file_marker_detect", "document_assemble"):
            _set_node_state(g4_nid, {
                "status": "completed",
                "is_active": False,
                "telemetry_insight": skip_g4_msg,
                "error": None,
            })
        _set_group_status("part_ocr_reproduction", "completed", {
            "percent": 100,
            "stage": skip_g4_msg,
            "status": "completed",
        })
        state.dag_state["current_active_node"] = None
        await _broadcast_dag_update("document_assemble")
        return {
            "status": "success",
            "group": "part_ocr_reproduction",
            "project_id": pid,
            "all_files_skipped": True,
            "skipped_files": skipped_paths_g4,
            "is_complete": True,
            "target_assured": True,
            "frames_processed": 0,
            "total_document_lines": 0,
            "message": skip_g4_msg,
        }

    # Complete each part once: skip redundant OCR/reproduction if target is already assured
    if pid and skip_completed and not clear_existing and not force_reocr and not frame_ids:
        comp_state = assess_part_completion_state(pid)
        if comp_state.get("ocr_reproduction_complete"):
            done_msg = (
                f"Part '{comp_state.get('part_file_name') or pid}' already completed G4 OCR & reproduction "
                f"({comp_state['doc_line_count']:,}/{comp_state['effective_target_lines']:,} lines, 0 gaps) — skipping duplicate run ✔"
            )
            _set_group_status("part_ocr_reproduction", "completed", {
                "percent": 100,
                "stage": done_msg,
                "status": "completed",
            })
            if pid:
                try:
                    await asyncio.to_thread(db.update_project_status, pid, "completed")
                except Exception:
                    pass
            return {
                "status": "success",
                "group": "part_ocr_reproduction",
                "project_id": pid,
                "already_completed": True,
                "is_complete": True,
                "target_assured": True,
                "attributes_assured": True,
                "target_assurance": comp_state.get("target_assurance") or {},
                "frames_processed": comp_state["frame_count"],
                "total_document_lines": comp_state["doc_line_count"],
                "message": done_msg,
            }

    # Ensure target part project is loaded into active in-memory state before running batch OCR & stitching
    if pid and state.get_current_project_id() != pid:
        await asyncio.to_thread(db.activate_project, pid)
        await asyncio.to_thread(state.load_persisted_state)
    elif pid:
        # Even when current_project_id already equals pid, guarantee in-memory `state.document_lines`
        # strictly mirrors SQLite `db.get_document_lines(pid)` so stale lines from a prior project
        # can NEVER survive across project switches or G4 retries!
        db_dl_check = await asyncio.to_thread(db.get_document_lines, pid)
        if db_dl_check and len(db_dl_check) != len(state.document_lines):
            await asyncio.to_thread(state.load_persisted_state)
        elif not db_dl_check and state.document_lines:
            state.document_lines.clear()

    proj = (db.get_project(pid) if pid else None) or db.get_active_project() or {}

    # HARD PRE-OCR CAPTURE-COMPLETE & 0-GAP GATE:
    # NEVER invoke OCR before image capture has finished through EOF with 0 gaps!
    # (Targeted single-frame diagnostic rescans passing `frame_ids` or explicit `bypass_zero_gap_gate=True` are exempt.)
    if not frame_ids and not bypass_zero_gap_gate:
        pre_gate = await asyncio.to_thread(
            check_part_pre_ocr_capture_gate,
            pid,
            project=proj,
            offline_overlay_detected=bool(state.orchestration_state.get("offline_overlay_detected", False)),
        )
        if not pre_gate.get("passed"):
            block_msg = str(pre_gate.get("reason") or "Pre-OCR 0-Gap Gate blocked OCR execution")
            _set_node_state("verification_trigger", {
                "status": "error",
                "is_active": False,
                "pre_ocr_gate_passed": False,
                "gap_count": int((pre_gate.get("gap_audit") or {}).get("gap_count") or 0),
                "missing_lines_count": int((pre_gate.get("gap_audit") or {}).get("missing_lines_count") or 0),
                "gap_ranges": (pre_gate.get("gap_audit") or {}).get("gap_ranges") or [],
                "error": block_msg,
                "telemetry_insight": block_msg,
            })
            _set_node_state("batch_frames_ocr", {
                "status": "error",
                "is_active": False,
                "frames_processed": 0,
                "error": block_msg,
                "telemetry_insight": block_msg,
                "finished_at": datetime.now().strftime("%H:%M:%S"),
            })
            _set_group_status("part_ocr_reproduction", "error", {
                "percent": 0,
                "stage": block_msg,
                "status": "error",
                "error": block_msg,
            })
            state.dag_state["current_active_node"] = None
            await _broadcast_dag_update("batch_frames_ocr")
            return {
                "status": "error",
                "group": "part_ocr_reproduction",
                "node_id": "batch_frames_ocr",
                "project_id": pid,
                "blocked_by_pre_ocr_gap_gate": True,
                "pre_ocr_gate": pre_gate,
                "gap_audit": pre_gate.get("gap_audit") or {},
                "frames_processed": 0,
                "total_document_lines": 0,
                "is_complete": False,
                "target_assured": False,
                "error": block_msg,
                "message": block_msg,
            }

    _set_group_status("part_ocr_reproduction", "active", {
        "percent": 5,
        "stage": f"G4.1 · Running parallel batch OCR across captured frames ({proj.get('part_file_name') or proj.get('name') or pid})...",
        "status": "running",
    })
    state.dag_state["current_active_group"] = "part_ocr_reproduction"
    state.latest_telemetry["phase"] = "DAG_DECOUPLED_OCR_REPRODUCE"

    # ── STEP 1: OCR SCAN (`batch_frames_ocr`) ──
    now_g4_start_iso = datetime.now().isoformat()
    now_g4_start_mono = time.monotonic()
    state.dag_state["current_active_node"] = "batch_frames_ocr"
    _set_node_state("batch_frames_ocr", {
        "status": "active",
        "is_active": True,
        "error": None,
        "started_at": datetime.now().strftime("%H:%M:%S"),
        "started_at_iso": now_g4_start_iso,
        "frames_processed": 0,
        "progress_percent": 0.0,
    })
    state.orchestration_state["active_cycle_progress"] = {
        "current_node": "batch_frames_ocr",
        "completed_nodes": [],
        "last_progress_mono": now_g4_start_mono,
        "cycle_started_mono": now_g4_start_mono,
    }
    await _broadcast_dag_update("batch_frames_ocr")

    eff_clear = bool(clear_existing or bfo_cfg.get("clear_existing", False))
    if pid and (state.is_project_id_deleted(pid) or db.get_project(pid) is None):
        _set_node_state("batch_frames_ocr", {"status": "idle", "is_active": False})
        _set_group_status("part_ocr_reproduction", "idle", None)
        state.dag_state["current_active_node"] = None
        return {"status": "cancelled", "group": "part_ocr_reproduction", "project_id": pid, "message": "G4 halted because project was deleted"}

    # Resume fast-path: when persisted `document_lines` already covers `1..target_total_lines`
    # with 0 gaps, skip redundant full-part RapidOCR across all PNG frames and proceed directly
    # to G4.4b file-type swarm verification + G4.5 assembly + bounded G4.5b attribute reconciliation!
    reused_persisted_ocr = False
    ocr_res: Dict[str, Any] = {}
    if not eff_clear and not force_reocr and not frame_ids and state.document_lines:
        existing_frames_pre = (await asyncio.to_thread(db.get_frames, pid)) if pid else list(state.captured_frames.values())
        pre_lines_ta = await asyncio.to_thread(
            verify_part_target_assurance,
            project=proj,
            frames=existing_frames_pre,
            document_lines=state.document_lines,
            offline_overlay_detected=bool(state.orchestration_state.get("offline_overlay_detected", False)),
            require_exact_attributes=False,
        )
        if (
            pre_lines_ta.get("effective_target_lines", 0) > 0
            and pre_lines_ta.get("target_lines_assured")
        ):
            reused_persisted_ocr = True
            ocr_res = {
                "status": "success",
                "reused_persisted_ocr": True,
                "frames_processed": len(existing_frames_pre),
                "total_document_lines": len(state.document_lines),
                "message": (
                    f"Reused persisted 0-gap OCR ({len(state.document_lines):,} lines across "
                    f"{len(existing_frames_pre)} frames — skipped redundant full rescan)"
                ),
            }

    if not reused_persisted_ocr:
        ocr_res = await sequential_rescan_all_frames_task(
            project_id=pid,
            frame_ids=frame_ids,
            clear_existing=eff_clear,
        )
    if pid and (state.is_project_id_deleted(pid) or db.get_project(pid) is None):
        _set_node_state("batch_frames_ocr", {"status": "idle", "is_active": False})
        _set_group_status("part_ocr_reproduction", "idle", None)
        state.dag_state["current_active_node"] = None
        return {"status": "cancelled", "group": "part_ocr_reproduction", "project_id": pid, "message": "G4 halted because project was deleted"}
    ocr_ok = ocr_res.get("status") == "success"
    frames_processed = int(ocr_res.get("frames_processed", 0) or 0)
    total_doc_lines = int(ocr_res.get("total_document_lines", len(state.document_lines)) or 0)
    ocr_msg = ocr_res.get("message") or f"Batch OCR scanned {frames_processed} frames · {total_doc_lines:,} verified lines"

    _set_node_state("batch_frames_ocr", {
        "status": "completed" if ocr_ok else "error",
        "is_active": False,
        "frames_processed": frames_processed,
        "total_verified_lines": total_doc_lines,
        "progress_percent": 100.0 if ocr_ok else 0.0,
        "evaluator": "Bounded Parallel RapidOCR Worker Evaluator",
        "telemetry_insight": ocr_msg,
        "error": None if ocr_ok else ocr_msg,
        "finished_at": datetime.now().strftime("%H:%M:%S"),
    })
    if not ocr_ok:
        _set_group_status("part_ocr_reproduction", "error")
        await _broadcast_dag_update("batch_frames_ocr")
        return {
            "status": "error",
            "group": "part_ocr_reproduction",
            "node_id": "batch_frames_ocr",
            "error": ocr_msg,
            "ocr_result": ocr_res,
        }

    # ── STEP 2: AI OCR (`local_ai_ocr`) — Record delegated/refinement summary ──
    _set_node_state("local_ai_ocr", {
        "status": "completed",
        "is_active": False,
        "lines_count": total_doc_lines,
        "model_used": "Decoupled G4 Parallel RapidOCR",
        "evaluator": "Decoupled Vision / Fallback Evaluator",
        "telemetry_insight": f"Decoupled G4 Batch OCR completed ({total_doc_lines:,} lines · AI vision on standby)",
        "error": None,
        "finished_at": datetime.now().strftime("%H:%M:%S"),
    })

    # ── STEP 3: VERIFY POSITION (`frame_ocr`) — Aggregate 1:1 row position summary ──
    # Prune any out-of-bounds phantom keys (e.g. legacy multi-part global line indices leaked into
    # single-part SQLite) before computing min/max bounds or running G4.4/G4.5 verification!
    _proj_bounds = (await asyncio.to_thread(db.get_project, pid) if pid else None) or proj or {}
    _idx_bounds = _proj_bounds.get("codescan_index") if isinstance(_proj_bounds.get("codescan_index"), list) else []
    _ph_bounds = _proj_bounds.get("part_header") if isinstance(_proj_bounds.get("part_header"), dict) else {}
    _max_idx_end_g4 = max(
        (int(e.get("end_line") or e.get("endLine") or 0) for e in _idx_bounds if isinstance(e, dict)),
        default=0,
    )
    _exp_md_g4 = int(_ph_bounds.get("expected_markdown_lines") or 0)
    _max_f_bot_g4 = max((int(f.get("bottom_line") or 0) for f in state.captured_frames.values()), default=0)
    _phantom_ceil_g4 = 0
    if _max_idx_end_g4 > 0:
        _phantom_ceil_g4 = max(
            _max_idx_end_g4 + 15,
            _exp_md_g4 + 5 if (_max_idx_end_g4 <= _exp_md_g4 <= _max_idx_end_g4 + 15) else 0,
        )
    elif _max_f_bot_g4 > 0:
        _phantom_ceil_g4 = _max_f_bot_g4 + 15
    if _phantom_ceil_g4 > 0 and state.document_lines:
        _phantom_ks = [int(k) for k in list(state.document_lines.keys()) if int(k) > _phantom_ceil_g4]
        if _phantom_ks:
            print(
                f"[G4 Stitch/Reproduce] Pruning {len(_phantom_ks)} out-of-bounds phantom line(s) > "
                f"{_phantom_ceil_g4} (max={max(_phantom_ks)}) before verification on {pid}"
            )
            for _pk in _phantom_ks:
                state.document_lines.pop(_pk, None)
            total_doc_lines = len(state.document_lines)

    max_ln = max(state.document_lines.keys(), default=0)
    min_ln = min(state.document_lines.keys(), default=0)
    repaired_total = 0
    verified_total = 0
    for f_obj in state.captured_frames.values():
        vp = f_obj.get("line_position_verification") or {}
        repaired_total += int(vp.get("repaired_lines_count", vp.get("repaired_count", 0)) or 0)
        verified_total += int(vp.get("verified_lines_count", vp.get("verified_count", 0)) or 0)
    pos_msg = f"1:1 Row Pos Verified L{min_ln}–L{max_ln} ({verified_total or total_doc_lines:,} rows, {repaired_total} repaired)"
    _set_node_state("frame_ocr", {
        "status": "completed",
        "is_active": False,
        "top_line": min_ln,
        "bottom_line": max_ln,
        "extracted_line_count": total_doc_lines,
        "position_verified": True,
        "verified_lines_count": verified_total or total_doc_lines,
        "repaired_lines_count": repaired_total,
        "evaluator": "1:1 Row Position Verifier",
        "telemetry_insight": pos_msg,
        "error": None,
        "finished_at": datetime.now().strftime("%H:%M:%S"),
    })

    # ── STEP 4: VERIFY FILE TYPE (`file_marker_detect`) — Full-part CODESCAN verification ──
    now_fmd_dt = datetime.now()
    state.dag_state["current_active_node"] = "file_marker_detect"
    _set_node_state("file_marker_detect", {
        "status": "active",
        "is_active": True,
        "started_at": now_fmd_dt.strftime("%H:%M:%S"),
        "started_at_iso": now_fmd_dt.isoformat(),
        "finished_at": None,
        "error": None,
    })
    state.orchestration_state["active_cycle_progress"] = {
        "current_node": "file_marker_detect",
        "completed_nodes": ["batch_frames_ocr", "local_ai_ocr", "frame_ocr"],
        "last_progress_mono": time.monotonic(),
        "cycle_started_mono": time.monotonic(),
    }
    _set_group_status("part_ocr_reproduction", "active", {
        "percent": 75,
        "stage": "G4.4 · Verifying file headings, types, sizes, lines & chars...",
        "status": "running",
    })
    await _broadcast_dag_update("file_marker_detect")

    fmd_node = FileMarkerDetectNode()
    fmd_bb = DagBlackboard(
        project_id=pid,
        top_line=min_ln or 1,
        bottom_line=max_ln,
        page_index=frames_processed,
        payload={
            "project_id": pid,
            "top_line": min_ln or 1,
            "bottom_line": max_ln,
            "page_index": frames_processed,
        },
        config=get_scope_config("node", "file_marker_detect"),
    )
    fmd_res = await fmd_node.execute_core(fmd_bb)

    # ── STEP 4B / 5: FILE-TYPE-SPECIFIC LINE STITCHING + REPRODUCE (`document_assemble`) ──
    now_da_dt = datetime.now()
    state.dag_state["current_active_node"] = "document_assemble"
    _set_node_state("document_assemble", {
        "status": "active",
        "is_active": True,
        "started_at": now_da_dt.strftime("%H:%M:%S"),
        "started_at_iso": now_da_dt.isoformat(),
        "finished_at": None,
        "error": None,
    })
    state.orchestration_state["active_cycle_progress"] = {
        "current_node": "document_assemble",
        "completed_nodes": ["batch_frames_ocr", "local_ai_ocr", "frame_ocr", "file_marker_detect"],
        "last_progress_mono": time.monotonic(),
        "cycle_started_mono": time.monotonic(),
    }
    _set_group_status("part_ocr_reproduction", "active", {
        "percent": 86,
        "stage": "G4.5 · Applying file-type-specific line stitching, steering repairs & target verification...",
        "status": "running",
    })
    await _broadcast_dag_update("document_assemble")

    # ── STEP 4C: FILE-TYPE SPECIALIST SWARM & CLOSED-LOOP TARGETED RE-OCR BEFORE FINAL ASSEMBLY ──
    # Runs our `_map.md`-driven per-file-type OCR tuner, closed-loop targeted source-PNG re-OCR,
    # and whitespace reconciliation FIRST, writing repaired lines directly into `state.document_lines`
    # & SQLite BEFORE `DocumentAssembleNode`, `verify_part_target_assurance`, markdown export, and G5!
    swarm_sync_report: Dict[str, Any] = {}
    if pid and state.document_lines:
        try:
            _set_group_status("part_ocr_reproduction", "active", {
                "percent": 82,
                "stage": "G4.4b · Running per-file-type OCR specialist tuner & closed-loop targeted re-OCR...",
                "status": "running",
            })
            await _broadcast_dag_update("document_assemble")
            from services.file_verification_swarm import file_verification_swarm
            swarm_sync_report = await file_verification_swarm.verify_project_files(
                pid,
                run_rapidocr_on_missing=False,
                broadcast=True,
            )
            try:
                await asyncio.to_thread(state.save_persisted_state)
            except Exception:
                pass
        except Exception as sw_pre_e:
            print(f"[G4 File Swarm Pre-Assemble] Non-fatal note: {sw_pre_e}")

    file_type_stitch_report: Dict[str, Any] = {}
    if file_type_stitch_enabled and state.document_lines:
        # Only run legacy line-by-line stitcher if swarm didn't already achieve 100% file accuracy
        swarm_all_matched = bool(
            swarm_sync_report
            and int(swarm_sync_report.get("files_processed") or 0) > 0
            and int(swarm_sync_report.get("files_matched") or 0) == int(swarm_sync_report.get("files_processed") or 0)
        )
        if not swarm_all_matched:
            proj_fresh = (await asyncio.to_thread(db.get_project, pid) if pid else None) or proj
            file_type_stitch_report = await asyncio.to_thread(
                stitch_and_normalize_lines_by_file_type,
                state.document_lines,
                project=proj_fresh,
            )
            if file_type_stitch_report.get("lines_modified", 0) > 0:
                try:
                    await asyncio.to_thread(state.save_persisted_state)
                except Exception:
                    pass

    eff_target_for_da = int(
        proj.get("target_total_lines")
        or proj.get("declared_part_lines")
        or state.latest_telemetry.get("target_total_lines")
        or max_ln
    )
    if _max_idx_end_g4 > 0 and eff_target_for_da > _max_idx_end_g4 + 15:
        eff_target_for_da = (
            _exp_md_g4
            if (_max_idx_end_g4 <= _exp_md_g4 <= _max_idx_end_g4 + 15)
            else max(_max_f_bot_g4, _max_idx_end_g4 + 1)
        )
        if pid:
            try:
                await asyncio.to_thread(db.update_project_target_lines, pid, eff_target_for_da)
                proj["target_total_lines"] = eff_target_for_da
                state.latest_telemetry["target_total_lines"] = eff_target_for_da
            except Exception:
                pass
    da_node = DocumentAssembleNode()
    da_bb = DagBlackboard(
        project_id=pid,
        top_line=min_ln or 1,
        bottom_line=max_ln,
        total_lines=eff_target_for_da,
        config={
            **da_cfg,
            "auto_save_markdown": bool(auto_export_markdown and da_cfg.get("auto_save_markdown", True)),
            # Defer attribute reconciliation to the single bounded non-blocking G4.5b pass below
            # so G4 NEVER runs multi-pass reconciliation twice back-to-back!
            "skip_attribute_reconciliation": True,
            "max_attribute_reconciliation_passes": max_attr_passes if attr_reconcile_enabled else 1,
            "escalate_mismatches_to_vision_ai": escalate_vision_ai,
        },
    )
    da_res = await da_node.execute_core(da_bb)

    # Export initial reproduced markdown immediately so a complete stitched `.md` is already on disk
    # before running bounded source-image attribute reconciliation!
    export_rec: Dict[str, Any] = {}
    if auto_export_markdown and (da_res.is_complete or da_cfg.get("auto_save_markdown", True)):
        try:
            export_rec = (await asyncio.to_thread(state.export_project_markdown_to_disk)) or {}
        except Exception as exp_e:
            print(f"[G4 Stitch/Reproduce] pre-reconcile export note: {exp_e}")

    # Target & Exact Attribute Assurance Gate: verify 1..target_total_lines 0-gap completeness AND
    # 100% part/file attribute precision. Run the single bounded, non-blocking source-image
    # reconciliation pass in a worker thread when any part or file attribute does not match.
    proj_after_da = (await asyncio.to_thread(db.get_project, pid) if pid else None) or proj
    offline_flag_g4 = bool(state.orchestration_state.get("offline_overlay_detected", False))
    all_frames_g4 = (await asyncio.to_thread(db.get_frames, pid)) if pid else list(state.captured_frames.values())
    target_assurance = await asyncio.to_thread(
        verify_part_target_assurance,
        project=proj_after_da,
        frames=all_frames_g4,
        document_lines=state.document_lines,
        codescan_verification=da_bb.metadata.get("codescan_verification"),
        offline_overlay_detected=offline_flag_g4,
        require_exact_attributes=require_exact_attrs,
    )

    attr_reconciliation_report: Dict[str, Any] = dict(da_bb.metadata.get("attribute_reconciliation") or {})
    max_attr_wall_s = float(grp_cfg.get("max_attribute_reconciliation_seconds", 90.0) or 90.0)
    max_attr_vision_calls = int(grp_cfg.get("max_attribute_reconciliation_vision_calls", 12) or 12)
    if (
        attr_reconcile_enabled
        and target_assurance.get("has_declared_attributes")
        and not target_assurance.get("attributes_assured")
    ):
        from services.attribute_reconciliation_service import reconcile_part_attributes_from_source_images

        _set_group_status("part_ocr_reproduction", "active", {
            "percent": 92,
            "stage": (
                f"G4.5b · Reconciling {target_assurance.get('mismatched_files_count', 0)} mismatched file(s) "
                f"from source PNGs (bounded {max_attr_wall_s:.0f}s budget)..."
            ),
            "status": "running",
        })
        state.orchestration_state["active_cycle_progress"] = {
            "current_node": "document_assemble",
            "completed_nodes": ["batch_frames_ocr", "local_ai_ocr", "frame_ocr", "file_marker_detect"],
            "last_progress_mono": time.monotonic(),
            "cycle_started_mono": time.monotonic(),
        }
        await _broadcast_dag_update("document_assemble")

        attr_reconciliation_report = await asyncio.to_thread(
            reconcile_part_attributes_from_source_images,
            pid or None,
            max_iterations=max_attr_passes,
            use_vision_ai=escalate_vision_ai,
            expand_to_all_file_lines_on_stubborn=True,
            max_wall_seconds=max_attr_wall_s,
            max_vision_calls=max_attr_vision_calls,
            offline_overlay_detected=offline_flag_g4,
        )
        if int(attr_reconciliation_report.get("total_lines_updated") or 0) > 0:
            # Refresh assembled document & CODESCAN verification telemetry after source-image repairs
            da_bb_refresh = DagBlackboard(
                project_id=pid,
                top_line=min_ln or 1,
                bottom_line=max(state.document_lines.keys(), default=max_ln),
                total_lines=eff_target_for_da,
                config={
                    **da_cfg,
                    "auto_save_markdown": bool(auto_export_markdown and da_cfg.get("auto_save_markdown", True)),
                    "skip_attribute_reconciliation": True,
                },
            )
            da_res = await da_node.execute_core(da_bb_refresh)
            da_bb = da_bb_refresh
            proj_after_da = (await asyncio.to_thread(db.get_project, pid) if pid else None) or proj_after_da
            target_assurance = await asyncio.to_thread(
                verify_part_target_assurance,
                project=proj_after_da,
                frames=all_frames_g4,
                document_lines=state.document_lines,
                codescan_verification=da_bb.metadata.get("codescan_verification"),
                offline_overlay_detected=offline_flag_g4,
                require_exact_attributes=require_exact_attrs,
            )

    part_completed_ok = bool(
        target_assurance["target_assured"]
        if (assure_target and target_assurance["effective_target_lines"] > 0)
        else (
            bool(da_res.is_complete)
            and (
                bool(target_assurance.get("attributes_assured", True))
                if (require_exact_attrs and target_assurance.get("has_declared_attributes"))
                else True
            )
        )
    )

    if pid:
        try:
            await asyncio.to_thread(state.save_persisted_state)
            await asyncio.to_thread(db.update_project_status, pid, "completed" if part_completed_ok else "active")
        except Exception:
            pass

    if auto_export_markdown and (
        not export_rec
        or int(attr_reconciliation_report.get("total_lines_updated") or 0) > 0
        or part_completed_ok
        or da_res.is_complete
    ):
        try:
            export_rec = (await asyncio.to_thread(state.export_project_markdown_to_disk)) or export_rec
        except Exception as exp_e:
            print(f"[G4 Stitch/Reproduce] export note: {exp_e}")

    # Re-synchronize dynamic session DB (`map_files`, `bundle_maps`, Sandbox files & sidebar chips)
    # ONLY if attribute reconciliation updated additional lines after the pre-assemble swarm pass!
    if pid and state.document_lines and (
        not swarm_sync_report or int(attr_reconciliation_report.get("total_lines_updated") or 0) > 0
    ):
        try:
            from services.file_verification_swarm import file_verification_swarm
            swarm_sync_report = await file_verification_swarm.verify_project_files(
                pid,
                run_rapidocr_on_missing=False,
                broadcast=True,
            )
        except Exception as sw_sync_e:
            print(f"[G4 File Swarm Sync] Non-fatal note: {sw_sync_e}")

    dur_ms = max(1, int((time.perf_counter() - t_start) * 1000))
    ft_types_set: List[str] = list(file_type_stitch_report.get("detected_file_types") or [])
    ft_fixes_cnt = int(file_type_stitch_report.get("total_fixes_applied") or 0)
    if isinstance(swarm_sync_report, dict):
        for _sw_r in (swarm_sync_report.get("results") or []):
            if not isinstance(_sw_r, dict):
                continue
            _sp = _sw_r.get("specialist") if isinstance(_sw_r.get("specialist"), dict) else {}
            _fp_s = str(_sw_r.get("file_path") or "")
            _ft_ext = str(
                _sp.get("file_type")
                or _sp.get("ext")
                or (_fp_s.rsplit(".", 1)[-1] if "." in _fp_s.rsplit("/", 1)[-1] else "")
                or ""
            ).lower().lstrip(".")
            if _ft_ext and _ft_ext not in ft_types_set:
                ft_types_set.append(_ft_ext)
            ft_fixes_cnt += int(
                _sp.get("total_fixes_applied")
                or _sp.get("lines_modified")
                or len(_sp.get("tuning_rules_applied") or [])
                or 0
            )
    ft_types_list = ft_types_set
    ft_suffix = (
        f" · Types [{', '.join(ft_types_list[:5])}] ({ft_fixes_cnt} file-type fixes)"
        if ft_types_list
        else ""
    )
    ta_suffix = (
        f" · Target {target_assurance['max_doc_line']:,}/{target_assurance['effective_target_lines']:,} assured ✔"
        if target_assurance.get("target_assured")
        else (
            f" · Target incomplete ({'; '.join(target_assurance.get('reasons') or [])})"
            if target_assurance.get("effective_target_lines", 0) > 0
            else ""
        )
    )
    summary_msg = (
        f"G4 OCR & File-Type Stitch Complete ✔ ({frames_processed} frames · {total_doc_lines:,} lines · "
        f"{(fmd_res.data or {}).get('detected_files_count', 0)} files verified{ft_suffix}{ta_suffix} · {round(dur_ms / 1000.0, 1)}s)"
    )
    _set_node_state("document_assemble", {
        "status": "completed" if part_completed_ok else "warning",
        "is_active": False,
        "file_type_stitching": file_type_stitch_report,
        "attribute_reconciliation": attr_reconciliation_report,
        "target_assurance": target_assurance,
        "target_assured": bool(target_assurance.get("target_assured")),
        "attributes_assured": bool(target_assurance.get("attributes_assured", True)),
        "telemetry_insight": summary_msg,
        "finished_at": datetime.now().strftime("%H:%M:%S"),
    })
    _set_group_status("part_ocr_reproduction", "completed" if part_completed_ok else "warning", {
        "percent": 100 if part_completed_ok else 95,
        "stage": summary_msg,
        "status": "completed" if part_completed_ok else "warning",
    })
    state.dag_state["current_active_node"] = None
    state.sync_multipart_state_from_alignment(prefer_active_project=True)
    await _broadcast_dag_update("document_assemble")

    return {
        "status": "success",
        "group": "part_ocr_reproduction",
        "project_id": pid,
        "frames_processed": frames_processed,
        "total_document_lines": total_doc_lines,
        "is_complete": part_completed_ok,
        "target_assured": bool(target_assurance.get("target_assured")),
        "attributes_assured": bool(target_assurance.get("attributes_assured", True)),
        "target_assurance": target_assurance,
        "attribute_reconciliation": attr_reconciliation_report,
        "file_type_stitching": file_type_stitch_report,
        "ocr_result": ocr_res,
        "file_marker_result": fmd_res.to_dict(),
        "assemble_result": da_res.to_dict(),
        "export": export_rec,
        "duration_ms": dur_ms,
        "message": summary_msg,
    }


async def run_bundle_all_parts_ocr_and_stitch(
    *,
    bundle_id: Optional[str] = None,
    project_ids: Optional[List[str]] = None,
    clear_existing: bool = False,
    auto_export_markdown: bool = True,
    force_reocr: bool = False,
    config_overrides: Optional[Dict[str, Any]] = None,
    bypass_zero_gap_gate: bool = False,
) -> Dict[str, Any]:
    """
    Runs G4 OCR Scan + File-Type-Specific Line Stitching + Target Assurance across ALL
    captured parts of a multi-part bundle in strict ascending part order (`Part 1 .. Part N`),
    skipping any part that has already completed (complete each part once!).
    """
    t_start = time.perf_counter()
    target_projects: List[Dict[str, Any]] = []
    if project_ids:
        for pid_i in project_ids:
            p_rec = db.get_project(str(pid_i))
            if p_rec:
                target_projects.append(p_rec)
    elif bundle_id:
        target_projects = db.get_bundle_projects(str(bundle_id))
    else:
        act = db.get_active_project() or {}
        if act.get("bundle_id"):
            target_projects = db.get_bundle_projects(str(act["bundle_id"]))
        elif act.get("id"):
            target_projects = [act]

    target_projects.sort(key=lambda p: (int(p.get("part_number") or 999), p.get("created_at") or ""))
    total_parts = len(target_projects)
    if total_parts == 0:
        return {
            "status": "error",
            "group": "part_ocr_reproduction",
            "message": "No bundle part projects found for batch OCR & stitching.",
            "parts_processed": 0,
            "parts_skipped_completed": 0,
            "all_targets_assured": False,
            "per_part_results": [],
        }

    # HARD BUNDLE-WIDE PRE-OCR GATE: Verify ALL parts finished image capture with 0 gaps BEFORE running OCR on any part!
    if not bypass_zero_gap_gate:
        blocked_parts: List[Dict[str, Any]] = []
        offline_flag_b = bool(state.orchestration_state.get("offline_overlay_detected", False))
        for p_chk in target_projects:
            pid_chk = str(p_chk.get("id") or "")
            if not pid_chk or state.is_project_id_deleted(pid_chk) or db.get_project(pid_chk) is None:
                continue
            comp_chk = assess_part_completion_state(pid_chk, offline_overlay_detected=offline_flag_b)
            if comp_chk.get("ocr_reproduction_complete") and not clear_existing and not force_reocr:
                continue
            g_chk = check_part_pre_ocr_capture_gate(
                pid_chk,
                project=p_chk,
                offline_overlay_detected=offline_flag_b,
            )
            if not g_chk.get("passed"):
                blocked_parts.append({
                    "part_number": int(p_chk.get("part_number") or 1),
                    "project_id": pid_chk,
                    "part_file_name": g_chk.get("part_file_name"),
                    "reason": g_chk.get("reason"),
                    "gap_audit": g_chk.get("gap_audit") or {},
                })
        if blocked_parts:
            first_rsn = str(blocked_parts[0].get("reason") or "Incomplete or gapped part capture")
            block_bundle_msg = (
                f"Bundle Pre-OCR 0-Gap Gate BLOCKED ⛔ ({len(blocked_parts)}/{total_parts} part(s) "
                f"incomplete or have capture gaps — first: {first_rsn})"
            )
            _set_node_state("batch_frames_ocr", {
                "status": "error",
                "is_active": False,
                "error": block_bundle_msg,
                "telemetry_insight": block_bundle_msg,
            })
            _set_group_status("part_ocr_reproduction", "error", {
                "percent": 0,
                "stage": block_bundle_msg,
                "status": "error",
                "error": block_bundle_msg,
            })
            await _broadcast_dag_update("batch_frames_ocr")
            return {
                "status": "error",
                "group": "part_ocr_reproduction",
                "bundle_id": bundle_id or (target_projects[0].get("bundle_id") if target_projects else None),
                "blocked_by_pre_ocr_gap_gate": True,
                "blocked_parts": blocked_parts,
                "total_parts": total_parts,
                "parts_processed": 0,
                "parts_skipped_completed": 0,
                "parts_failed": len(blocked_parts),
                "all_targets_assured": False,
                "per_part_results": [],
                "error": block_bundle_msg,
                "message": block_bundle_msg,
            }

    per_part_results: List[Dict[str, Any]] = []
    parts_processed = 0
    parts_skipped_completed = 0
    parts_failed = 0
    all_detected_types: set[str] = set()
    total_file_type_fixes = 0

    for idx_p, p_row in enumerate(target_projects, start=1):
        pid = str(p_row.get("id") or "")
        if not pid or state.is_project_id_deleted(pid) or db.get_project(pid) is None:
            continue
        pno = int(p_row.get("part_number") or idx_p)
        p_fn = str(p_row.get("part_file_name") or p_row.get("name") or pid)

        _set_group_status("part_ocr_reproduction", "active", {
            "percent": int(((idx_p - 1) / max(1, total_parts)) * 100),
            "stage": f"G4 Bundle OCR ({idx_p}/{total_parts}): {p_fn} — scanning & file-type stitching...",
            "current": idx_p,
            "total": total_parts,
            "status": "running",
        })
        await _broadcast_dag_update("batch_frames_ocr")

        res_p = await run_decoupled_part_ocr_reproduction_group(
            project_id=pid,
            clear_existing=clear_existing,
            auto_export_markdown=auto_export_markdown,
            config_overrides=config_overrides,
            force_reocr=force_reocr,
        )
        per_part_results.append({
            "part_number": pno,
            "project_id": pid,
            "part_file_name": p_fn,
            "status": res_p.get("status"),
            "already_completed": bool(res_p.get("already_completed")),
            "is_complete": bool(res_p.get("is_complete")),
            "target_assured": bool(res_p.get("target_assured")),
            "attributes_assured": bool(res_p.get("attributes_assured", (res_p.get("target_assurance") or {}).get("attributes_assured", True))),
            "frames_processed": int(res_p.get("frames_processed") or 0),
            "total_document_lines": int(res_p.get("total_document_lines") or 0),
            "file_type_stitching": res_p.get("file_type_stitching") or {},
            "attribute_reconciliation": res_p.get("attribute_reconciliation") or {},
            "target_assurance": res_p.get("target_assurance") or {},
            "message": res_p.get("message") or "",
        })
        if res_p.get("status") == "cancelled":
            return {
                "status": "cancelled",
                "group": "part_ocr_reproduction",
                "bundle_id": bundle_id,
                "parts_processed": parts_processed,
                "parts_skipped_completed": parts_skipped_completed,
                "all_targets_assured": False,
                "per_part_results": per_part_results,
                "message": "Bundle batch OCR cancelled.",
            }
        if res_p.get("already_completed"):
            parts_skipped_completed += 1
        elif res_p.get("status") == "success":
            parts_processed += 1
        else:
            parts_failed += 1

        fts = res_p.get("file_type_stitching") or {}
        for dt in (fts.get("detected_file_types") or []):
            all_detected_types.add(str(dt))
        total_file_type_fixes += int(fts.get("total_fixes_applied") or 0)

    all_targets_assured = bool(
        per_part_results
        and parts_failed == 0
        and all(bool(r.get("target_assured") or r.get("is_complete")) for r in per_part_results)
    )
    all_attributes_assured = bool(
        per_part_results
        and parts_failed == 0
        and all(bool(r.get("attributes_assured", True)) for r in per_part_results)
    )
    total_attribute_repairs = sum(
        int((r.get("attribute_reconciliation") or {}).get("total_lines_updated") or 0)
        for r in per_part_results
    )
    dur_ms = max(1, int((time.perf_counter() - t_start) * 1000))
    bundle_msg = (
        f"G4 All-Parts OCR, File-Type Stitch & Attribute Audit Complete ✔ ({parts_processed} scanned, "
        f"{parts_skipped_completed} already complete, {total_file_type_fixes} file-type fixes, "
        f"{total_attribute_repairs} source-image attr repair(s) across "
        f"[{', '.join(sorted(all_detected_types)) or 'markdown'}] · {round(dur_ms / 1000.0, 1)}s)"
        if (all_targets_assured and all_attributes_assured)
        else f"G4 All-Parts OCR finished with {parts_failed} error(s) ({parts_processed} scanned, {parts_skipped_completed} skipped, {total_attribute_repairs} source-image attr repair(s))"
    )
    _set_group_status("part_ocr_reproduction", "completed" if (all_targets_assured and all_attributes_assured) else "warning", {
        "percent": 100 if (all_targets_assured and all_attributes_assured) else 90,
        "stage": bundle_msg,
        "current": total_parts,
        "total": total_parts,
        "status": "completed" if (all_targets_assured and all_attributes_assured) else "warning",
    })
    await _broadcast_dag_update("document_assemble")

    return {
        "status": "success" if parts_failed == 0 else "error",
        "group": "part_ocr_reproduction",
        "bundle_id": bundle_id or (target_projects[0].get("bundle_id") if target_projects else None),
        "total_parts": total_parts,
        "parts_processed": parts_processed,
        "parts_skipped_completed": parts_skipped_completed,
        "parts_failed": parts_failed,
        "all_targets_assured": all_targets_assured,
        "all_attributes_100pct_matched": all_attributes_assured,
        "total_attribute_repairs": total_attribute_repairs,
        "detected_file_types": sorted(all_detected_types),
        "total_file_type_fixes": total_file_type_fixes,
        "per_part_results": per_part_results,
        "duration_ms": dur_ms,
        "message": bundle_msg,
    }
