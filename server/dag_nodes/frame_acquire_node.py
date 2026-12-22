"""
Standalone DAG Node 3: Screen Capture & Acquisition
Captures lossless external display PNG frame into DagBlackboard and storage.
"""

import asyncio
import hashlib
import time
import struct
from datetime import datetime
from typing import Dict, Any, List, Optional
from dag_nodes.base import BaseDagNode, DagBlackboard, NodeExecutionResult
from services.adb_service import (
    get_active_adb_serial, detect_external_display_id, capture_external_screenshot,
    fetch_current_display_dpi_factor, navigate_to_target_top_line, resolve_and_dismiss_mini_modals,
    dismiss_keyboard, run_adb_shell, sanitize_input_display_id,
    DEVICE_PROFILES, current_device_model
)
from services import state
import db


class FrameAcquireNode(BaseDagNode):
    step = "3"
    id = "frame_acquire"
    node_id = "frame_acquire"
    title = "3. Screen Capture & Acquisition"
    short_name = "Screen Capture"
    category = "capture_entire_markdown"
    accent_color = "#34d399"
    default_position = {"x": 500.0, "y": 140.0}
    default_config = {
        "mode": "desktop",
        "guard_keyboard": False,
        "fast_mode": True,
        "settle_delay_ms": 40,
        "save_frame": True
    }
    config = default_config.copy()

    async def execute_core(self, blackboard: DagBlackboard) -> NodeExecutionResult:
        serial = blackboard.active_serial or await get_active_adb_serial()
        disp_id = blackboard.display_id or await detect_external_display_id(serial)
        cfg = blackboard.config or self.get_config()

        # 1. Settle delay
        settle_ms = float(cfg.get("settle_delay_ms", 40)) / 1000.0
        if settle_ms > 0:
            await asyncio.sleep(settle_ms)

        # 2. Acquire lossless external screenshot
        t_cap_start = time.perf_counter()
        snap = await capture_external_screenshot(serial, max_cache_age_s=0.2, bypass_lock=True)
        cap_duration_ms = round((time.perf_counter() - t_cap_start) * 1000, 2)

        if not snap or len(snap) < 2000 or not snap.startswith(b"\x89PNG\r\n\x1a\n"):
            raise RuntimeError("Screen capture failed: invalid or empty image stream received from display.")

        # 2b. Pre-capture Mini-Modal / Toast Pop-Up Guard:
        # Detect any floating mini-modal dialogs before saving or running OCR, click their X control, and re-capture clean frame
        modal_guard = await resolve_and_dismiss_mini_modals(
            serial=serial,
            display_id=disp_id,
            image_bytes=snap,
            caller_node="frame_acquire"
        )
        if modal_guard.get("detected"):
            if modal_guard.get("snapshot_bytes") and len(modal_guard["snapshot_bytes"]) > 2000:
                snap = modal_guard["snapshot_bytes"]
            for act_msg in modal_guard.get("actions_taken", []):
                blackboard.actions_run.append(f"[MiniModalResolver] {act_msg}")

        # 3. Determine dimensions from PNG IHDR
        w_px, h_px = 1920, 1080
        if len(snap) >= 24:
            try:
                w_px, h_px = struct.unpack(">II", snap[16:24])
            except Exception:
                pass

        # 4. Save temporary screenshot to run gutter bounds detection
        temp_calib = state.FRAMES_DIR / "dag_node3_capture_temp.png"
        with open(temp_calib, "wb") as f:
            f.write(snap)

        dpi_factor, active_dpi = await fetch_current_display_dpi_factor(serial, disp_id)
        blackboard.dpi_factor = dpi_factor
        blackboard.active_dpi = active_dpi
        t_det, b_det = await state.detect_gutter_bounds_in_process(temp_calib, dpi_factor=dpi_factor)

        # 4b. UNCONDITIONAL Pre-Save Window Framing & Gutter-Visibility Guard:
        # Run fast (~1ms) CV caption-bar ('□') & floating/left-clipped margin check on EVERY live
        # frame (even if stray digits in clipped body text yielded t_det > 0!), BEFORE saving any
        # frame or letting stale char_track_mode mislabel a clipped Page 1 as a wrapped continuation.
        from services.dag_trace_logger import trace_dag_event
        is_mock_dev = bool(not serial or "mock" in str(serial).lower())
        _body_lum = 0.0
        _body_std = 0.0
        _im_fs = None
        if not is_mock_dev:
            try:
                import cv2 as _cv2_fs
                import numpy as _np_fs
                from services.adb_service import (
                    _detect_floating_teams_window_cv,
                    is_editor_full_screen,
                    maximize_floating_markdown_window,
                    detect_teams_auth_or_fingerprint_screen_cv,
                )
                from services.dag_event_queue import queue_dag_event

                _im_fs = _cv2_fs.imdecode(_np_fs.frombuffer(snap, _np_fs.uint8), _cv2_fs.IMREAD_COLOR)
                if _im_fs is not None:
                    _g_fs = _cv2_fs.cvtColor(_im_fs, _cv2_fs.COLOR_BGR2GRAY)
                    _body_crop_fs = _g_fs[int(h_px * 0.16):int(h_px * 0.84), int(w_px * 0.08):int(w_px * 0.92)]
                    _body_lum = float(_np_fs.mean(_body_crop_fs)) if _body_crop_fs.size > 0 else 0.0
                    _body_std = float(_np_fs.std(_body_crop_fs)) if _body_crop_fs.size > 0 else 0.0

                _cv_flt = (
                    await asyncio.to_thread(_detect_floating_teams_window_cv, _im_fs, w_px, h_px, True)
                    if _im_fs is not None
                    else None
                )
                _fs_chk = None
                if _cv_flt is not None:
                    _fs_chk = {"is_fullscreen": False, **_cv_flt}
                elif (t_det <= 0 or b_det < t_det) and _body_lum > 85.0:
                    _fs_chk = await is_editor_full_screen(serial, disp_id, image_bytes=snap)

                if _fs_chk is not None and not _fs_chk.get("is_fullscreen", True):
                    _max_btn = _fs_chk.get("maximize_button")
                    _ev_msg = (
                        f"Line gutter hidden by unmaximized/shifted Markdown window "
                        f"({_fs_chk.get('reason', 'freeform')}) — auto-maximizing via □ control"
                    )
                    trace_dag_event(
                        "FRAME_ACQUIRE_WINDOW_UNMAXIMIZED",
                        node_id=self.node_id,
                        level="WARN",
                        message=_ev_msg,
                        serial=serial,
                        display_id=disp_id,
                        t_det=t_det,
                        b_det=b_det,
                        body_lum=round(_body_lum, 1),
                        bounds=_fs_chk.get("bounds"),
                        maximize_button=_max_btn,
                        gutter_clipped=bool(_fs_chk.get("gutter_clipped", False)),
                    )
                    state.dag_state.setdefault("nodes", {}).setdefault("frame_acquire", {}).update({
                        "evaluator": "Window Framing & Gutter Guard Evaluator",
                        "healing_step": f"Maximizing window via □ control at {_max_btn}",
                        "telemetry_insight": _ev_msg,
                    })
                    await state.ws_manager.broadcast({
                        "type": "dag_updated",
                        "dag": state.dag_state,
                        "node_id": self.node_id,
                    })
                    _max_ev = await queue_dag_event(
                        event_type="WINDOW_GUTTER_CLIPPED_MAXIMIZE",
                        category="VIEWPORT",
                        message=_ev_msg,
                        node_id=self.node_id,
                        serial=serial,
                        display_id=disp_id,
                        automated_steps=[
                            {"step": 1, "action": f"Detected unmaximized/shifted window ({_fs_chk.get('bounds')})"},
                            {"step": 2, "action": f"Clicking verified Maximize (□) control at {_max_btn}"},
                            {"step": 3, "action": "Restoring Dark Mode (if Light Mode) & recapturing clean frame"},
                        ],
                        handler=lambda: maximize_floating_markdown_window(serial=serial, display_id=disp_id, image_bytes=snap),
                        blackboard=blackboard,
                        timeout_s=25.0,
                    )
                    _max_res = _max_ev.get("result") if isinstance(_max_ev.get("result"), dict) else {}
                    for _act_m in _max_res.get("actions", []):
                        blackboard.actions_run.append(f"[WindowMaximizeGuard] {_act_m}")

                    _fresh_snap = _max_res.get("snapshot_bytes") or await capture_external_screenshot(
                        serial, max_cache_age_s=0.0, bypass_lock=True
                    )
                    if _fresh_snap and len(_fresh_snap) >= 2000 and _fresh_snap.startswith(b"\x89PNG\r\n\x1a\n"):
                        snap = _fresh_snap
                        _im_post = _cv2_fs.imdecode(_np_fs.frombuffer(snap, _np_fs.uint8), _cv2_fs.IMREAD_COLOR)
                        if _im_post is not None:
                            _im_fs = _im_post
                            _hp, _wp = _im_post.shape[:2]
                            _gp = _cv2_fs.cvtColor(
                                _im_post[int(_hp * 0.16):int(_hp * 0.84), int(_wp * 0.08):int(_wp * 0.92)],
                                _cv2_fs.COLOR_BGR2GRAY,
                            )
                            _body_lum = float(_np_fs.mean(_gp)) if _gp.size > 0 else 0.0
                            _body_std = float(_np_fs.std(_gp)) if _gp.size > 0 else 0.0
                            _auth_p = await asyncio.to_thread(detect_teams_auth_or_fingerprint_screen_cv, _im_post)
                            if not _auth_p.get("detected") and _body_lum >= 55.0 and _body_std > 16.0:
                                try:
                                    from services.ui_automator_service import select_dark_mode
                                    _dm_r = await select_dark_mode(serial=serial, display_id=disp_id)
                                    for _da in _dm_r.get("actions", ["Switched maximized editor to Dark Mode"]):
                                        blackboard.actions_run.append(f"[WindowMaximizeGuard] {_da}")
                                    _dark_snap = await capture_external_screenshot(serial, max_cache_age_s=0.0, bypass_lock=True)
                                    if _dark_snap and len(_dark_snap) >= 2000 and _dark_snap.startswith(b"\x89PNG\r\n\x1a\n"):
                                        snap = _dark_snap
                                        _im_d = _cv2_fs.imdecode(_np_fs.frombuffer(snap, _np_fs.uint8), _cv2_fs.IMREAD_COLOR)
                                        if _im_d is not None:
                                            _im_fs = _im_d
                                            _hd, _wd = _im_d.shape[:2]
                                            _gd = _cv2_fs.cvtColor(
                                                _im_d[int(_hd * 0.16):int(_hd * 0.84), int(_wd * 0.08):int(_wd * 0.92)],
                                                _cv2_fs.COLOR_BGR2GRAY,
                                            )
                                            _body_lum = float(_np_fs.mean(_gd)) if _gd.size > 0 else 0.0
                                            _body_std = float(_np_fs.std(_gd)) if _gd.size > 0 else 0.0
                                except Exception:
                                    pass

                        if len(snap) >= 24:
                            try:
                                w_px, h_px = struct.unpack(">II", snap[16:24])
                            except Exception:
                                pass
                        with open(temp_calib, "wb") as f:
                            f.write(snap)
                        t_det, b_det = await state.detect_gutter_bounds_in_process(temp_calib, dpi_factor=dpi_factor)
                        state.record_diagnostics_trace_event(
                            event_type="WINDOW_REPOSITION_MAXIMIZED",
                            node_id=self.node_id,
                            top_line=t_det,
                            bottom_line=b_det,
                            reason=_ev_msg,
                            recovery_action=(
                                f"Maximized via □ at {_max_res.get('clicked_coords')} -> gutter restored Ln {t_det}..{b_det}"
                                if t_det > 0
                                else f"Maximized via □ at {_max_res.get('clicked_coords')}"
                            ),
                        )

                    # HARD GUARD: Verify the window actually maximized! NEVER save a still-clipped / unmaximized frame!
                    _post_fs_ok = bool(_max_res.get("maximized", False))
                    if not _post_fs_ok and _im_fs is not None:
                        _still_flt = await asyncio.to_thread(_detect_floating_teams_window_cv, _im_fs, w_px, h_px, True)
                        _post_fs_ok = (_still_flt is None)
                    if not _post_fs_ok:
                        abort_msg = (
                            f"Window maximize failed (gutter still clipped; bounds={(_max_res.get('fullscreen_status') or {}).get('bounds') or _fs_chk.get('bounds')}, "
                            f"□={_max_res.get('clicked_coords') or _max_btn}) — aborted capture before saving clipped frame"
                        )
                        trace_dag_event(
                            "FRAME_ACQUIRE_ABORTED",
                            node_id=self.node_id,
                            level="ERROR",
                            message=abort_msg,
                            reason="window_maximize_failed",
                            t_det=t_det,
                            b_det=b_det,
                            body_lum=round(_body_lum, 1),
                            max_res=_max_res,
                        )
                        state.dag_state.setdefault("nodes", {}).setdefault("frame_acquire", {}).update({
                            "status": "error",
                            "is_active": False,
                            "evaluator": "Window Framing & Gutter Guard Evaluator",
                            "telemetry_insight": abort_msg,
                            "error": abort_msg,
                        })
                        return NodeExecutionResult(
                            status="error",
                            node_id=self.node_id,
                            message=abort_msg,
                            error=abort_msg,
                            data={
                                "window_unmaximized": True,
                                "gutter_clipped": True,
                                "aborted_before_save": True,
                                "maximize_button": _max_btn,
                            },
                        )

                # If window IS fullscreen yet still in washed-out Light Mode with 0 gutter digits, switch to Dark Mode before saving
                if (t_det <= 0 or b_det < t_det) and _im_fs is not None and _body_lum >= 55.0 and _body_std > 16.0:
                    _auth_lm = await asyncio.to_thread(detect_teams_auth_or_fingerprint_screen_cv, _im_fs)
                    if not _auth_lm.get("detected"):
                        try:
                            from services.ui_automator_service import select_dark_mode
                            _dm_r2 = await select_dark_mode(serial=serial, display_id=disp_id)
                            for _da2 in _dm_r2.get("actions", ["Switched Light Mode editor to Dark Mode"]):
                                blackboard.actions_run.append(f"[WindowMaximizeGuard] {_da2}")
                            _dark_snap2 = await capture_external_screenshot(serial, max_cache_age_s=0.0, bypass_lock=True)
                            if _dark_snap2 and len(_dark_snap2) >= 2000 and _dark_snap2.startswith(b"\x89PNG\r\n\x1a\n"):
                                snap = _dark_snap2
                                _im_d2 = _cv2_fs.imdecode(_np_fs.frombuffer(snap, _np_fs.uint8), _cv2_fs.IMREAD_COLOR)
                                if _im_d2 is not None:
                                    _im_fs = _im_d2
                                    _hd2, _wd2 = _im_d2.shape[:2]
                                    _gd2 = _cv2_fs.cvtColor(
                                        _im_d2[int(_hd2 * 0.16):int(_hd2 * 0.84), int(_wd2 * 0.08):int(_wd2 * 0.92)],
                                        _cv2_fs.COLOR_BGR2GRAY,
                                    )
                                    _body_lum = float(_np_fs.mean(_gd2)) if _gd2.size > 0 else 0.0
                                    _body_std = float(_np_fs.std(_gd2)) if _gd2.size > 0 else 0.0
                                with open(temp_calib, "wb") as f:
                                    f.write(snap)
                                t_det, b_det = await state.detect_gutter_bounds_in_process(temp_calib, dpi_factor=dpi_factor)
                                trace_dag_event(
                                    "FRAME_ACQUIRE_DARK_MODE_RESTORED",
                                    node_id=self.node_id,
                                    level="INFO",
                                    message=f"Switched Light Mode -> Dark Mode before save -> gutter Ln {t_det}..{b_det}",
                                    t_det=t_det,
                                    b_det=b_det,
                                    body_lum=round(_body_lum, 1),
                                )
                        except Exception:
                            pass
            except Exception as _wguard_err:
                print(f"[FrameAcquireNode] Window framing guard note: {_wguard_err}")

        # 5. Determine line bounds and page index
        prof = DEVICE_PROFILES.get(current_device_model, DEVICE_PROFILES.get("pixel_8", {"lines_per_page": 24}))
        lpp = state.orchestration_state.get("viewport_lines") or prof.get("lines_per_page", 24)

        pid = blackboard.project_id or state.get_current_project_id()
        existing_frames = db.get_frames(pid) if pid else list(state.captured_frames.values())
        is_first_frame = (
            len(existing_frames) == 0
            and len(state.captured_frames) == 0
            and len(state.document_lines) == 0
        )
        is_fast = bool(cfg.get("fast_mode", True) or (blackboard.payload and blackboard.payload.get("fast_loop")))
        is_auto_resume = bool(
            state.orchestration_state.get("auto_resume_pending")
            or (blackboard.payload and blackboard.payload.get("auto_resume"))
        )

        expected_top = 1 if is_first_frame else state.get_next_expected_top_line()
        target_top = (
            (blackboard.config or {}).get("target_top")
            or expected_top
            or state.orchestration_state.get("next_target_top")
            or state.dag_state["nodes"].get("arrow_down", {}).get("new_top_line")
            or blackboard.top_line
            or state.latest_telemetry.get("current_top_line")
        )

        if is_first_frame:
            char_track_mode = False
            tracked_ln = 0
            state.orchestration_state["character_tracking_mode"] = False
            state.orchestration_state["character_tracking_line"] = 0
            if "frame_ocr" in state.dag_state.get("nodes", {}):
                state.dag_state["nodes"]["frame_ocr"]["character_tracking_mode"] = False
                state.dag_state["nodes"]["frame_ocr"]["character_tracking_line"] = 0
        else:
            char_track_mode = bool(
                blackboard.character_tracking_mode
                or state.orchestration_state.get("character_tracking_mode")
                or state.dag_state.get("nodes", {}).get("frame_ocr", {}).get("character_tracking_mode")
            )
            tracked_ln = int(
                blackboard.character_tracking_line
                or state.orchestration_state.get("character_tracking_line")
                or state.dag_state.get("nodes", {}).get("frame_ocr", {}).get("character_tracking_line")
                or (expected_top - 1 if (expected_top and expected_top > 1) else 1)
            )
        frontier_bot = max(0, int((expected_top or 1) - 1))

        # Monotonic Frontier Guard: only exit character tracking when real gutter numbers reappear
        # near the forward frontier (never let a stray low digit like 1..15 collapse a wrapped line at Ln 234).
        if t_det > 0 and b_det >= t_det:
            suspicious_low_jump = bool(
                len(existing_frames) >= 2
                and frontier_bot >= 25
                and t_det <= 15
                and not is_auto_resume
            )
            if suspicious_low_jump or (char_track_mode and tracked_ln >= 25 and t_det < tracked_ln - 15):
                try:
                    import cv2 as _cv2
                    import numpy as _np
                    from ocr_engine import detect_line_wrap_state as _detect_wrap_chk
                    def _run_wrap_chk_sync(_raw_snap: bytes, _df: float):
                        _im = _cv2.imdecode(_np.frombuffer(_raw_snap, _np.uint8), _cv2.IMREAD_COLOR)
                        return _detect_wrap_chk(_im, dpi_factor=_df) if _im is not None else {}
                    _chk_wr = await asyncio.to_thread(_run_wrap_chk_sync, snap, dpi_factor)
                    if int(_chk_wr.get("gutter_count", 0) or 0) == 0 and int(_chk_wr.get("content_row_count", 0) or 0) >= 3:
                        t_det, b_det = 0, 0
                        char_track_mode = True
                        tracked_ln = max(tracked_ln, frontier_bot or 1)
                        state.orchestration_state["character_tracking_mode"] = True
                        state.orchestration_state["character_tracking_line"] = tracked_ln
                    elif int(_chk_wr.get("gutter_count", 0) or 0) >= 3:
                        # Genuine gutter numbers are visibly present (not a stray digit on a wrapped page) -> exit char_track_mode
                        char_track_mode = False
                        state.orchestration_state["character_tracking_mode"] = False
                        if "frame_ocr" in state.dag_state.get("nodes", {}):
                            state.dag_state["nodes"]["frame_ocr"]["character_tracking_mode"] = False
                except Exception:
                    pass
            else:
                # Valid visible gutter numbers detected near frontier — exit 0-gutter continuation mode
                char_track_mode = False
                state.orchestration_state["character_tracking_mode"] = False
                if "frame_ocr" in state.dag_state.get("nodes", {}):
                    state.dag_state["nodes"]["frame_ocr"]["character_tracking_mode"] = False

        # Ensure exact `last_line + 1` alignment on top of the next image capture & OCR when auto-resuming,
        # OR whenever the viewport jumped outside the contiguous window [expected_top - 6, expected_top + 2],
        # OR when an outer container focus ring is active while expected_top > 1.
        is_mock = bool(serial and "mock" in str(serial).lower())
        _has_outer_focus_ring = False
        if not is_mock and snap and len(snap) >= 1500:
            try:
                import cv2 as _cv2_fr
                import numpy as _np_fr
                from ocr_engine import detect_editor_outer_focus_ring_cv as _fr_fn
                def _run_focus_ring_sync(_raw_snap: bytes) -> bool:
                    _im = _cv2_fr.imdecode(_np_fr.frombuffer(_raw_snap, _np_fr.uint8), _cv2_fr.IMREAD_COLOR)
                    return bool(_fr_fn(_im).get("detected", False)) if _im is not None else False
                _has_outer_focus_ring = await asyncio.to_thread(_run_focus_ring_sync, snap)
            except Exception:
                _has_outer_focus_ring = False
        is_exact_match = (t_det == expected_top) or (char_track_mode and t_det == 0)
        is_contiguous_window = (
            t_det > 0
            and max(1, expected_top - 6) <= t_det <= expected_top + 2
            and (b_det == 0 or b_det >= expected_top)
        )
        needs_range_recovery = (
            not is_mock
            and not char_track_mode
            and cfg.get("recover_gutter_range", True)
            and expected_top
            and expected_top > 1
            and (
                (is_auto_resume and not is_exact_match)
                or (t_det > 0 and not is_contiguous_window)
                or (t_det <= 0 and _has_outer_focus_ring)
            )
        )
        nav_is_wrap_cont = False
        if needs_range_recovery:
            state.dag_state.setdefault("nodes", {}).setdefault("frame_acquire", {}).update({
                "evaluator": "Auto-Resume Precision Viewport Aligner" if is_auto_resume else "Gutter Range Recovery Evaluator",
                "telemetry_insight": (
                    f"Auto-resume aligning Ln {t_det or '?'} -> Ln {expected_top}"
                    if is_auto_resume
                    else f"Recovering viewport Ln {t_det}..{b_det} -> Ln {expected_top}"
                )
            })
            nav_res = await navigate_to_target_top_line(
                target_top=expected_top,
                serial=serial,
                display_id=disp_id,
                current_top=t_det if t_det > 0 else None,
                current_bottom=b_det if b_det > 0 else None,
                lines_per_page=lpp,
                use_page_keys=True,
                max_attempts=18 if is_auto_resume else 12,
                caller_node="frame_acquire"
            )
            if nav_res.get("snapshot_bytes"):
                snap = nav_res["snapshot_bytes"]
                with open(temp_calib, "wb") as f:
                    f.write(snap)
                if len(snap) >= 24:
                    try:
                        w_px, h_px = struct.unpack(">II", snap[16:24])
                    except Exception:
                        pass
            if nav_res.get("character_tracking_mode") or nav_res.get("is_wrapped_continuation"):
                char_track_mode = True
                nav_is_wrap_cont = bool(nav_res.get("is_wrapped_continuation"))
                state.orchestration_state["character_tracking_mode"] = True
                if nav_res.get("actual_top"):
                    tracked_ln = int(nav_res["actual_top"])
                    state.orchestration_state["character_tracking_line"] = tracked_ln
            if nav_res.get("actual_top"):
                t_det = int(nav_res["actual_top"])
            if nav_res.get("actual_bottom"):
                b_det = int(nav_res["actual_bottom"])
            if (t_det <= 0 or b_det <= 0) and not nav_is_wrap_cont:
                t_det, b_det = await state.detect_gutter_bounds_in_process(temp_calib, dpi_factor=dpi_factor)
            if nav_res.get("eof_reached") and b_det > 0 and expected_top > b_det:
                reconciled = state.reconcile_eof_total_lines_and_complete_project(
                    actual_eof_line=b_det,
                    project_id=pid,
                    eof_reason=nav_res.get("eof_reason") or f"Physical EOF verified at Line {b_det:,}",
                )
                corr_tot = int(reconciled.get("target_total_lines") or b_det)
                blackboard.is_complete = True
                blackboard.total_lines = corr_tot
                blackboard.top_line = t_det or 1
                blackboard.bottom_line = corr_tot
                msg_eof = f"EOF verified at Ln {corr_tot:,} — capture complete"
                state.dag_state.setdefault("nodes", {}).setdefault("frame_acquire", {}).update({
                    "status": "completed",
                    "is_active": False,
                    "top_line": t_det or 1,
                    "bottom_line": corr_tot,
                    "evaluator": "EOF Verification Evaluator",
                    "telemetry_insight": msg_eof,
                    "error": None,
                })
                return NodeExecutionResult(
                    status="success",
                    node_id=self.node_id,
                    message=msg_eof,
                    top_line=t_det or 1,
                    bottom_line=corr_tot,
                    total_lines=corr_tot,
                    is_complete=True,
                    data={
                        "eof_already_captured": True,
                        "eof_reached": True,
                        "top_line": t_det or 1,
                        "bottom_line": corr_tot,
                        "total_lines": corr_tot,
                    },
                )

        if is_auto_resume:
            state.orchestration_state["auto_resume_pending"] = False

        # Sanity-check stale char_track_mode before allowing t_det <= 0 to be stamped as a wrapped continuation:
        # A washed-out Light-Mode frame (lum >= 110) with 0 gutter lines is NOT a valid wrapped continuation
        # (prevents mislabeling a clipped/Light-Mode Page 1 screen as Ln 609-609 wrap0020!).
        if not is_mock_dev and char_track_mode and t_det <= 0 and not nav_is_wrap_cont and _body_lum >= 110.0:
            char_track_mode = False
            state.orchestration_state["character_tracking_mode"] = False
            if "frame_ocr" in state.dag_state.get("nodes", {}):
                state.dag_state["nodes"]["frame_ocr"]["character_tracking_mode"] = False
            abort_ct_msg = (
                f"0 gutter numbers on bright/Light-Mode frame (lum={_body_lum:.1f}) while character_tracking_mode "
                f"was set to Ln {tracked_ln} — cleared stale tracking and aborted save to prevent false Ln {tracked_ln}-{tracked_ln} capture"
            )
            trace_dag_event(
                "FRAME_ACQUIRE_ABORTED",
                node_id=self.node_id,
                level="ERROR",
                message=abort_ct_msg,
                reason="stale_char_track_on_bright_0gutter",
                tracked_ln=tracked_ln,
                body_lum=round(_body_lum, 1),
            )
            state.dag_state.setdefault("nodes", {}).setdefault("frame_acquire", {}).update({
                "status": "error",
                "is_active": False,
                "evaluator": "Gutter & Character Tracking Sanity Guard",
                "telemetry_insight": abort_ct_msg,
                "error": abort_ct_msg,
            })
            return NodeExecutionResult(
                status="error",
                node_id=self.node_id,
                message=abort_ct_msg,
                error=abort_ct_msg,
                data={"aborted_before_save": True, "stale_char_track_cleared": True, "body_lum": round(_body_lum, 1)},
            )

        if is_first_frame:
            top_ln = 1
            bot_ln = b_det if (b_det > 1 and (b_det - 1) <= 75) else (1 + lpp - 1)
            page_idx = 1
        elif char_track_mode and t_det <= 0:
            top_ln = tracked_ln
            bot_ln = tracked_ln
            page_idx = len(existing_frames) + 1
        elif t_det > 0:
            top_ln = t_det
            bot_ln = b_det if (b_det >= top_ln and (b_det - top_ln) <= 75) else (top_ln + lpp - 1)
            page_idx = len(existing_frames) + 1
        elif target_top and target_top > 0:
            top_ln = target_top
            bot_ln = b_det if (b_det >= top_ln and (b_det - top_ln) <= 75) else (top_ln + lpp - 1)
            page_idx = len(existing_frames) + 1
        else:
            top_ln = 1
            bot_ln = lpp
            page_idx = len(existing_frames) + 1

        content_hash = hashlib.sha256(snap).hexdigest()
        viewport_hash = ""
        _im_vh = None
        _cur_body_gray = None
        _cur_body_std = 0.0
        try:
            import cv2 as _cv2
            import numpy as _np
            from ocr_engine import compute_editor_viewport_hash as _vh_fn
            _im_vh = _cv2.imdecode(_np.frombuffer(snap, _np.uint8), _cv2.IMREAD_COLOR)
            if _im_vh is not None:
                viewport_hash = _vh_fn(_im_vh)
                blackboard.latest_frame_bgr = _im_vh
                _vh_h, _vh_w = _im_vh.shape[:2]
                _cur_body_gray = _cv2.cvtColor(
                    _im_vh[int(_vh_h * 0.18):int(_vh_h * 0.88), int(_vh_w * 0.06):int(_vh_w * 0.94)],
                    _cv2.COLOR_BGR2GRAY,
                )
                _cur_body_std = float(_np.std(_cur_body_gray)) if _cur_body_gray.size > 0 else 0.0
        except Exception:
            viewport_hash = ""

        # 5b. Pre-Save Duplicate / Unchanged-Viewport Capture Guard:
        # Mirrors the duplicate guards in frame_ocr_node, arrow_down_node, and verification_trigger_node,
        # preventing Node 3 from repeatedly saving identical screenshots (e.g., 20 repeated captures of Page 1
        # when the window is unmaximized or scrolling is stalled).
        allow_dup = bool(
            is_mock_dev
            or cfg.get("allow_duplicate_capture", False)
            or (blackboard.payload and blackboard.payload.get("force_recapture"))
        )
        if not allow_dup and len(existing_frames) >= 1 and _cur_body_std > 4.0:
            # Check recent frames (last 6 frames + Page 1) from DB and in-memory captured_frames
            candidates_to_check: List[Dict[str, Any]] = []
            seen_fids = set()
            ordered_prev = list(existing_frames)
            check_slice = ordered_prev[-6:]
            if ordered_prev and ordered_prev[0] not in check_slice:
                check_slice = [ordered_prev[0]] + check_slice
            for pf in reversed(check_slice):
                pfid = str(pf.get("frame_id") or "")
                if not pfid or pfid in seen_fids:
                    continue
                seen_fids.add(pfid)
                mem_pf = state.captured_frames.get(pfid) or {}
                merged_pf = {**pf, **{k: v for k, v in mem_pf.items() if v}}
                candidates_to_check.append(merged_pf)

            def _find_duplicate_match(cur_chash: str, cur_vhash: str, cur_im: Any, cur_bgray: Any):
                m_fid = None
                m_reason = ""
                m_mad: Optional[float] = None
                for idx_cand, cand in enumerate(candidates_to_check):
                    cfid = str(cand.get("frame_id") or "")
                    c_vhash = str(cand.get("viewport_hash") or "")
                    c_chash = str(cand.get("content_hash") or "")

                    if cur_chash and c_chash and cur_chash == c_chash:
                        return cfid, f"exact content_hash match ({cur_chash[:10]})", 0.0
                    if cur_vhash and c_vhash and cur_vhash == c_vhash:
                        return cfid, f"exact viewport_hash match ({cur_vhash[:10]})", 0.0

                    # For the 2 most recent frames (or Page 1 when DB legacy rows lack viewport_hash),
                    # compare body crop directly on disk so restarts NEVER lose duplicate detection!
                    if (idx_cand < 2 or not c_vhash) and cur_bgray is not None and cur_im is not None:
                        c_fn = str(cand.get("filename") or f"{cfid}.png")
                        c_path = state.FRAMES_DIR / c_fn
                        if c_path.exists() and c_path.stat().st_size >= 2000:
                            try:
                                import cv2 as _cv2_d
                                import numpy as _np_d
                                from ocr_engine import compute_editor_viewport_hash as _vh_fn_d
                                _prev_im = _cv2_d.imread(str(c_path), _cv2_d.IMREAD_COLOR)
                                if _prev_im is not None:
                                    _prev_vh = _vh_fn_d(_prev_im)
                                    if cfid in state.captured_frames and not state.captured_frames[cfid].get("viewport_hash"):
                                        state.captured_frames[cfid]["viewport_hash"] = _prev_vh
                                    if cur_vhash and _prev_vh and cur_vhash == _prev_vh:
                                        return cfid, f"disk-verified viewport_hash match ({cur_vhash[:10]})", 0.0
                                    if idx_cand == 0 and _prev_im.shape[:2] == cur_im.shape[:2]:
                                        _ph, _pw = _prev_im.shape[:2]
                                        _prev_body = _cv2_d.cvtColor(
                                            _prev_im[int(_ph * 0.18):int(_ph * 0.88), int(_pw * 0.06):int(_pw * 0.94)],
                                            _cv2_d.COLOR_BGR2GRAY,
                                        )
                                        if _prev_body.shape == cur_bgray.shape:
                                            _mad = float(_np_d.mean(_np_d.abs(cur_bgray.astype(_np_d.float32) - _prev_body.astype(_np_d.float32))))
                                            if _mad < 2.2:
                                                return cfid, f"near-identical editor body (MAD={_mad:.2f} < 2.2)", _mad
                            except Exception:
                                pass
                return m_fid, m_reason, m_mad

            dup_fid, dup_reason, dup_mad = _find_duplicate_match(content_hash, viewport_hash, _im_vh, _cur_body_gray)

            # Inline Duplicate-Unblock Recovery: if Node 3 captured an unchanged frame (e.g. outer focus
            # ring stole scroll focus or previous page didn't scroll), perform ONE fast inner-editor tap
            # + forward-progress scroll toward expected_top before aborting as a duplicate error.
            if (
                dup_fid
                and not is_mock_dev
                and expected_top
                and expected_top > 1
                and cfg.get("recover_gutter_range", True)
            ):
                try:
                    valid_d_rec = sanitize_input_display_id(disp_id)
                    dpfx_rec = f"-d {valid_d_rec} " if valid_d_rec else ""
                    if _im_vh is not None:
                        _rh, _rw = _im_vh.shape[:2]
                    else:
                        _rw, _rh = max(640, int(w_px or 1280)), max(480, int(h_px or 1024))
                    await run_adb_shell(
                        f"input {dpfx_rec}tap {int(_rw * 0.45)} {int(_rh * 0.50)} >/dev/null 2>&1",
                        serial,
                    )
                    await asyncio.sleep(0.08)
                    await dismiss_keyboard(serial, valid_d_rec)
                    nav_unblock = await navigate_to_target_top_line(
                        target_top=int(expected_top),
                        serial=serial,
                        display_id=disp_id,
                        current_top=t_det if t_det > 0 else None,
                        current_bottom=b_det if (t_det > 0 and b_det >= t_det) else None,
                        lines_per_page=lpp,
                        use_page_keys=not char_track_mode,
                        max_attempts=8,
                        caller_node="frame_acquire",
                        character_tracking_mode=char_track_mode,
                        pre_scroll_image_bytes=snap,
                        require_forward_progress=True,
                    )
                    if nav_unblock.get("eof_reached"):
                        eof_bot = int(nav_unblock.get("actual_bottom") or b_det or expected_top - 1)
                        reconciled = state.reconcile_eof_total_lines_and_complete_project(
                            actual_eof_line=eof_bot,
                            project_id=pid,
                            eof_reason=nav_unblock.get("eof_reason") or f"Physical EOF verified at Line {eof_bot:,}",
                        )
                        corr_tot = int(reconciled.get("target_total_lines") or eof_bot)
                        eof_top = int(nav_unblock.get("actual_top") or t_det or 1)
                        blackboard.is_complete = True
                        blackboard.total_lines = corr_tot
                        blackboard.top_line = eof_top
                        blackboard.bottom_line = corr_tot
                        msg_eof = f"EOF verified at Ln {corr_tot:,} — capture complete"
                        state.dag_state.setdefault("nodes", {}).setdefault("frame_acquire", {}).update({
                            "status": "completed",
                            "is_active": False,
                            "top_line": eof_top,
                            "bottom_line": corr_tot,
                            "evaluator": "EOF Verification Evaluator",
                            "telemetry_insight": msg_eof,
                            "error": None,
                        })
                        return NodeExecutionResult(
                            status="success",
                            node_id=self.node_id,
                            message=msg_eof,
                            top_line=eof_top,
                            bottom_line=corr_tot,
                            total_lines=corr_tot,
                            is_complete=True,
                            data={
                                "eof_already_captured": True,
                                "eof_reached": True,
                                "top_line": eof_top,
                                "bottom_line": corr_tot,
                                "total_lines": corr_tot,
                            },
                        )

                    new_snap = nav_unblock.get("snapshot_bytes")
                    if new_snap and len(new_snap) >= 1500:
                        import cv2 as _cv2_u
                        import numpy as _np_u
                        from ocr_engine import compute_editor_viewport_hash as _vh_fn_u
                        _new_im = _cv2_u.imdecode(_np_u.frombuffer(new_snap, _np_u.uint8), _cv2_u.IMREAD_COLOR)
                        if _new_im is not None:
                            _new_vh = _vh_fn_u(_new_im)
                            _new_ch = hashlib.sha256(new_snap).hexdigest()
                            _nh, _nw = _new_im.shape[:2]
                            _new_bgray = _cv2_u.cvtColor(
                                _new_im[int(_nh * 0.18):int(_nh * 0.88), int(_nw * 0.06):int(_nw * 0.94)],
                                _cv2_u.COLOR_BGR2GRAY,
                            )
                            _recheck_fid, _recheck_reason, _recheck_mad = _find_duplicate_match(
                                _new_ch, _new_vh, _new_im, _new_bgray
                            )
                            if _recheck_fid is None:
                                snap = new_snap
                                with open(temp_calib, "wb") as f:
                                    f.write(snap)
                                w_px, h_px = _nw, _nh
                                content_hash = _new_ch
                                viewport_hash = _new_vh
                                _im_vh = _new_im
                                _cur_body_gray = _new_bgray
                                _cur_body_std = float(_np_u.std(_new_bgray)) if _new_bgray.size > 0 else 0.0
                                blackboard.latest_frame_bgr = _new_im
                                if nav_unblock.get("character_tracking_mode") or nav_unblock.get("is_wrapped_continuation"):
                                    char_track_mode = True
                                    nav_is_wrap_cont = bool(nav_unblock.get("is_wrapped_continuation"))
                                    state.orchestration_state["character_tracking_mode"] = True
                                    if nav_unblock.get("actual_top"):
                                        tracked_ln = int(nav_unblock["actual_top"])
                                        state.orchestration_state["character_tracking_line"] = tracked_ln
                                t_det = int(nav_unblock.get("actual_top") or 0)
                                b_det = int(nav_unblock.get("actual_bottom") or 0)
                                if (t_det <= 0 or b_det <= 0) and not nav_is_wrap_cont:
                                    t_det, b_det = await state.detect_gutter_bounds_in_process(temp_calib, dpi_factor=dpi_factor)
                                if char_track_mode and t_det <= 0:
                                    top_ln = tracked_ln
                                    bot_ln = tracked_ln
                                elif t_det > 0:
                                    top_ln = t_det
                                    bot_ln = b_det if (b_det >= top_ln and (b_det - top_ln) <= 75) else (top_ln + lpp - 1)
                                else:
                                    top_ln = int(expected_top)
                                    bot_ln = b_det if (b_det >= top_ln and (b_det - top_ln) <= 75) else (top_ln + lpp - 1)
                                trace_dag_event(
                                    "CAPTURE_DUPLICATE_UNBLOCKED",
                                    node_id=self.node_id,
                                    level="INFO",
                                    message=(
                                        f"Inline duplicate-unblock scrolled past {dup_fid} -> "
                                        f"Ln {top_ln}..{bot_ln} (target Ln {expected_top})"
                                    ),
                                    previous_duplicate_of=dup_fid,
                                    top_line=top_ln,
                                    bottom_line=bot_ln,
                                    target_top=int(expected_top),
                                )
                                dup_fid = None
                                dup_reason = ""
                                dup_mad = None
                            else:
                                dup_fid, dup_reason, dup_mad = _recheck_fid, _recheck_reason, _recheck_mad
                except Exception as _dup_rec_err:
                    print(f"[FrameAcquireNode] Inline duplicate-unblock note: {_dup_rec_err}")

            if dup_fid:
                dup_cnt = int(state.orchestration_state.get("consecutive_duplicate_captures", 0) or 0) + 1
                state.orchestration_state["consecutive_duplicate_captures"] = dup_cnt
                dup_msg = (
                    f"Duplicate/unchanged capture blocked in FrameAcquireNode "
                    f"(matches {dup_fid}: {dup_reason}; consecutive={dup_cnt}, t_det={t_det}, b_det={b_det}) — "
                    f"refusing to save redundant frame"
                )
                trace_dag_event(
                    "CAPTURE_DUPLICATE_BLOCKED",
                    node_id=self.node_id,
                    level="WARN",
                    message=dup_msg,
                    duplicate_of=dup_fid,
                    reason=dup_reason,
                    viewport_hash=viewport_hash,
                    body_mad=round(dup_mad, 3) if dup_mad is not None else None,
                    consecutive_duplicate_captures=dup_cnt,
                    t_det=t_det,
                    b_det=b_det,
                    existing_frames_count=len(existing_frames),
                )
                state.record_diagnostics_trace_event(
                    event_type="CAPTURE_DUPLICATE_BLOCKED",
                    node_id=self.node_id,
                    top_line=t_det or top_ln,
                    bottom_line=b_det or bot_ln,
                    reason=dup_msg,
                    recovery_action="Blocked duplicate frame save & escalated to viewport/window recovery",
                )
                state.dag_state.setdefault("nodes", {}).setdefault("frame_acquire", {}).update({
                    "status": "error",
                    "is_active": False,
                    "evaluator": "Duplicate Viewport Prevention Guard",
                    "telemetry_insight": dup_msg,
                    "error": dup_msg,
                })
                await state.ws_manager.broadcast({
                    "type": "dag_updated",
                    "dag": state.dag_state,
                    "node_id": self.node_id,
                    "telemetry": state.latest_telemetry,
                })
                return NodeExecutionResult(
                    status="error",
                    node_id=self.node_id,
                    message=dup_msg,
                    error=dup_msg,
                    data={
                        "duplicate_blocked": True,
                        "duplicate_of": dup_fid,
                        "viewport_hash": viewport_hash,
                        "body_mad": round(dup_mad, 3) if dup_mad is not None else None,
                        "consecutive_duplicate_captures": dup_cnt,
                        "aborted_before_save": True,
                    },
                )
        state.orchestration_state["consecutive_duplicate_captures"] = 0

        # Accurate arrow_count resolution for this frame
        if page_idx <= 1 or (top_ln <= 1 and not char_track_mode):
            arr_count = 0
        else:
            recorded_arrows = (
                state.orchestration_state.get("last_arrow_count")
                or state.dag_state["nodes"].get("arrow_down", {}).get("arrow_count")
                or blackboard.arrow_count
            )
            if recorded_arrows and recorded_arrows > 0:
                arr_count = recorded_arrows
            elif page_idx == 2 or top_ln <= (lpp + 2):
                arr_count = 49  # Calibrated initial down arrows for Page 1 -> 2
            else:
                arr_count = 22  # Calibrated step down arrows for Page N -> N+1

        # 6. Save image files
        now_dt = datetime.now()
        now_str = now_dt.strftime("%Y%m%d_%H%M%S_%f")[:19]
        is_wrap_cont = bool(nav_is_wrap_cont or (char_track_mode and top_ln == bot_ln and t_det <= 0))
        fid = (
            f"frame_{top_ln:05d}_{bot_ln:05d}_wrap{page_idx:04d}_{now_str}"
            if is_wrap_cont
            else f"frame_{top_ln:05d}_{bot_ln:05d}_{now_str}"
        )
        fn = f"{fid}.png"
        frame_path = state.FRAMES_DIR / fn
        with open(frame_path, "wb") as f:
            f.write(snap)

        raw_fn = f"raw_capture_p{page_idx:03d}_{int(time.time())}.png"
        raw_path = state.FRAMES_DIR / raw_fn
        with open(raw_path, "wb") as f:
            f.write(snap)

        blackboard.current_image_bytes = snap
        blackboard.latest_frame_bytes = snap
        blackboard.current_image_path = frame_path
        blackboard.frame_id = fid
        blackboard.page_index = page_idx
        blackboard.top_line = top_ln
        blackboard.bottom_line = bot_ln
        blackboard.arrow_count = arr_count
        blackboard.character_tracking_mode = char_track_mode
        blackboard.character_tracking_line = tracked_ln if char_track_mode else 0
        blackboard.is_wrapped_continuation = is_wrap_cont
        blackboard.viewport_hash = viewport_hash
        state.orchestration_state["last_acquired_frame_id"] = fid
        pid = blackboard.project_id or state.get_current_project_id()

        # 6a. Bundle part-header discovery belongs in Phase 0 (`markdown_file_change` + `part_metadata_scan`),
        # and file heading / `CODESCAN_FILE_START` marker extraction belongs in Phase II Node 5b (`file_marker_detect`)
        # right after `frame_ocr` (5. Line Pos Verify). Preserve response contract keys cleanly here.
        cap_part_header: Dict[str, Any] = {}
        cap_codescan_starts: List[Dict[str, Any]] = []
        cap_codescan_ends: List[Dict[str, Any]] = []

        # 6b. Save to Database
        if pid:
            try:
                db.save_frame(
                    project_id=pid,
                    frame_id=fid,
                    filename=fn,
                    top_line=top_ln,
                    bottom_line=bot_ln,
                    page_index=page_idx,
                    file_size=len(snap),
                    status="acquired",
                    extracted_line_count=0,
                    model_used="Display Capture (Node 3)",
                    created_at=now_dt.isoformat(),
                    arrow_count=arr_count,
                    viewport_hash=viewport_hash,
                    content_hash=content_hash,
                )
            except Exception as e:
                print(f"[FrameAcquireNode] db.save_frame note: {e}")

        trace_dag_event(
            "FRAME_ACQUIRE_SAVED",
            node_id=self.node_id,
            level="INFO",
            message=f"Saved distinct frame {fid} (Pg {page_idx}, Ln {top_ln}..{bot_ln}, vhash={viewport_hash[:10]})",
            frame_id=fid,
            page_index=page_idx,
            top_line=top_ln,
            bottom_line=bot_ln,
            t_det=t_det,
            b_det=b_det,
            viewport_hash=viewport_hash,
            char_track_mode=char_track_mode,
            is_wrap_cont=is_wrap_cont,
            bytes_size=len(snap),
        )

        # 7. Update in-memory captured_frames
        frame_info = {
            "frame_id": fid,
            "project_id": pid,
            "filename": fn,
            "top_line": top_ln,
            "bottom_line": bot_ln,
            "page_index": page_idx,
            "file_size": len(snap),
            "content_hash": content_hash,
            "viewport_hash": viewport_hash,
            "status": "acquired",
            "created_at": now_dt.isoformat(),
            "extracted_line_count": 0,
            "model_used": "Display Capture (Node 3)",
            "arrow_count": arr_count,
            "character_tracking_mode": char_track_mode,
            "is_wrapped_continuation": is_wrap_cont,
            "detected_part_header": cap_part_header if cap_part_header else None,
            "codescan_starts": cap_codescan_starts,
            "codescan_ends": cap_codescan_ends,
        }
        state.captured_frames[fid] = frame_info

        # 8. Update Telemetry (reuse dpi_factor/active_dpi already fetched above)
        disp_title = "MB16AMTR" if ("mb16amtr" in str(disp_id).lower() or len(str(disp_id)) > 10) else f"Display #{disp_id}"
        total_caps = state.latest_telemetry.get("capture_telemetry", {}).get("total_captures", 0) + 1

        state.latest_telemetry["capture_telemetry"] = {
            "status": "completed",
            "last_latency_ms": cap_duration_ms,
            "last_capture_time": now_dt.isoformat(),
            "display_id": str(disp_id),
            "display_name": disp_title,
            "resolution": f"{w_px}x{h_px}",
            "active_dpi": active_dpi,
            "dpi_factor": dpi_factor,
            "frame_bytes": len(snap),
            "cache_hit": cap_duration_ms < 60,
            "settle_delay_ms": int(settle_ms * 1000),
            "total_captures": total_caps,
            "page": page_idx,
            "detected_part_header": cap_part_header if cap_part_header else None,
            "codescan_starts": cap_codescan_starts,
            "codescan_starts_count": len(cap_codescan_starts),
            "codescan_ends_count": len(cap_codescan_ends),
            "active_codescan_file": state.latest_telemetry.get("active_codescan_file"),
            "error": None
        }
        state.latest_telemetry["current_page"] = page_idx
        state.sync_alignment_gutter_lines(top_ln, bot_ln, character_tracking_mode=char_track_mode)
        marker_note = ""
        if cap_codescan_starts:
            first_cs = cap_codescan_starts[0]
            marker_note = f" · {first_cs.get('short_name') or first_cs.get('path', '')} ({first_cs.get('lines', 0)} ln)"
        elif cap_part_header and cap_part_header.get("files_in_part"):
            marker_note = f" · Part {cap_part_header.get('part_number', '?')}/{cap_part_header.get('total_parts', '?')} ({cap_part_header.get('files_in_part')} files)"
        frame_kb = round(len(snap) / 1024, 1)
        summary_line = f"Frame #{page_idx} · {w_px}x{h_px} · {frame_kb} KB · {cap_duration_ms}ms{marker_note}"
        state.latest_telemetry["status_message"] = summary_line

        state.dag_state.setdefault("nodes", {}).setdefault("frame_acquire", {}).update({
            "status": "completed",
            "page": page_idx,
            "filename": fn,
            "frame_id": fid,
            "file_size": len(snap),
            "resolution": f"{w_px}x{h_px}",
            "detected_part_header": cap_part_header if cap_part_header else None,
            "codescan_starts": cap_codescan_starts,
            "codescan_ends": cap_codescan_ends,
            "evaluator": "Display Frame & CODESCAN Metadata Evaluator" if (cap_codescan_starts or cap_part_header) else "Display Frame Evaluator",
            "telemetry_insight": summary_line,
            "error": None
        })

        # 9. Broadcast new_frame, alignment, and telemetry to UI
        await state.ws_manager.broadcast({
            "type": "new_frame",
            "frame": frame_info,
            "data": frame_info,
            "alignment": state.latest_alignment_status,
            "telemetry": state.latest_telemetry
        })
        await state.ws_manager.broadcast({
            "type": "alignment_status",
            "alignment": state.latest_alignment_status,
            "data": state.latest_alignment_status,
            "telemetry": state.latest_telemetry
        })
        await state.ws_manager.broadcast({
            "type": "telemetry",
            "telemetry": state.latest_telemetry
        })
        try:
            from routers.orchestration import emit_dag_telemetry_event
            await emit_dag_telemetry_event(
                category="FRAME",
                message=f"DAG 2 • Captured Frame {page_idx} ({w_px}x{h_px}, {round(len(snap)/1024, 1)} KB, {cap_duration_ms}ms){marker_note}",
                dag="capture_entire_markdown",
                node_id="frame_acquire",
                serial=serial,
                data=frame_info
            )
        except Exception:
            pass

        return NodeExecutionResult(
            status="success",
            node_id=self.node_id,
            message=f"Acquired external display frame {page_idx} ({w_px}x{h_px}){marker_note}",
            data={
                "frame_id": fid,
                "page": page_idx,
                "filename": fn,
                "width": w_px,
                "height": h_px,
                "bytes_size": len(snap),
                "capture_ms": cap_duration_ms,
                "top_line": top_ln,
                "bottom_line": bot_ln,
                "viewport_hash": viewport_hash,
                "character_tracking_mode": char_track_mode,
                "character_tracking_line": tracked_ln if char_track_mode else 0,
                "is_wrapped_continuation": is_wrap_cont,
                "detected_part_header": cap_part_header if cap_part_header else None,
                "codescan_starts": cap_codescan_starts,
                "codescan_ends": cap_codescan_ends,
            }
        )
