"""
Standalone DAG Node 1: Determine Total Lines (Ctrl+End)
Calibrates EOF total lines via gutter focus + Ctrl+End / scrollbar track jump.
"""

import asyncio
from dag_nodes.base import BaseDagNode, DagBlackboard, NodeExecutionResult
from services.adb_service import (
    get_active_adb_serial, detect_external_display_id, send_hid_keycombination,
    capture_external_screenshot, dismiss_keyboard, run_adb_shell,
    fetch_current_display_dpi_factor
)
from services import state
import db


class InitEndNode(BaseDagNode):
    step = "1"
    id = "init_end"
    node_id = "init_end"
    title = "1. Determine Total Lines (Ctrl+End)"
    short_name = "Determine Lines"
    category = "initialize"
    accent_color = "#60a5fa"
    default_position = {"x": 60.0, "y": 140.0}
    default_config = {
        "key1": 113,
        "key2": 123,
        "settle_delay_ms": 1200,
        "manual_total_lines": 0
    }
    config = default_config.copy()

    def __init__(self):
        super().__init__()
        self.attached_actions = [
            "keyboard_detected_close",
            "editor_not_focused_gain_focus"
        ]

    async def execute_core(self, blackboard: DagBlackboard) -> NodeExecutionResult:
        serial = blackboard.active_serial or await get_active_adb_serial()
        disp_id = blackboard.display_id or await detect_external_display_id(serial)
        cfg = blackboard.config or self.get_config()
        calib = state.FRAMES_DIR / "dag_node1_end.png"

        # Auto-dismiss any lingering ANR dialogs before attempting editor calibration
        try:
            from services.adb_service import dismiss_anr_dialogs
            await dismiss_anr_dialogs(serial, disp_id)
        except Exception:
            pass

        # 0. Ensure editor content is focused and physical keyboard assistant overlay is in the title bar
        try:
            from services.adb_service import ensure_editor_content_focused
            await ensure_editor_content_focused(serial, disp_id)
        except Exception as fe:
            print(f"[InitEndNode] Focus pre-check note: {fe}")

        # 1. Dispatch pure HID Ctrl+End to navigate to EOF (honoring configured key codes)
        key1 = int(cfg.get("key1", 113))
        key2 = int(cfg.get("key2", 123))
        await send_hid_keycombination(key1, key2, serial=serial, caller_node="init_end")
        settle_s = max(0.8, float(cfg.get("settle_delay_ms", 1200)) / 1000.0)
        await asyncio.sleep(settle_s)
        await dismiss_keyboard(serial, disp_id)

        # 3. Normalized DPI factor
        dpi_factor, active_dpi = await fetch_current_display_dpi_factor(serial, disp_id)
        blackboard.dpi_factor = dpi_factor
        blackboard.active_dpi = active_dpi

        total_lines = 0
        top_line = 0
        prev_bot = -1
        stable_count = 0
        valid_samples = []
        d_arg = f"-d {disp_id} " if (disp_id and disp_id > 0) else ""

        for sample_idx in range(6):
            snap = await capture_external_screenshot(serial, max_cache_age_s=0.0, bypass_lock=True)
            if snap:
                with open(calib, "wb") as f:
                    f.write(snap)
                blackboard.current_image_path = calib
                blackboard.current_image_bytes = snap

                t_sample, b_sample = await state.detect_gutter_bounds_in_process(calib, dpi_factor=dpi_factor)
                last_eof_ln = await state.detect_last_line_in_process(calib, dpi_factor=dpi_factor)
                if last_eof_ln > b_sample and (t_sample <= 0 or (last_eof_ln - t_sample) <= 75):
                    b_sample = last_eof_ln
                if b_sample <= 0:
                    scan_res = await state.scan_image_in_process(calib)
                    b_sample = scan_res.get("bottom_line", 0)
                    if t_sample <= 0:
                        t_sample = scan_res.get("top_line", 0)

                is_valid_span = bool(b_sample > 0 and (t_sample <= 0 or (0 <= (b_sample - t_sample) <= 75)))
                if is_valid_span:
                    valid_samples.append((t_sample, b_sample))
                    total_lines = b_sample
                    if t_sample > 0:
                        top_line = t_sample

                    if b_sample == prev_bot:
                        stable_count += 1
                        if stable_count >= 2:
                            break
                    else:
                        stable_count = 1
                        prev_bot = b_sample

            # Actively drive viewport to physical EOF in case initial Ctrl+End stopped one lazy-render chunk short (e.g. 780 vs 810)
            try:
                await run_adb_shell(
                    f"input {d_arg}keyevent 93 93 20 20 20 20 20 20 20 20 >/dev/null 2>&1",
                    serial,
                    timeout=2.5,
                )
            except Exception:
                pass
            await send_hid_keycombination(key1, key2, serial=serial, caller_node="init_end_verify")
            await asyncio.sleep(0.45)

        # Dismiss soft keyboard to reveal bottom-most lines
        await dismiss_keyboard(serial, disp_id)
        snap_fixed = await capture_external_screenshot(serial, max_cache_age_s=0.0, bypass_lock=True)
        if snap_fixed:
            with open(calib, "wb") as f:
                f.write(snap_fixed)
            t_fix, b_fix = await state.detect_gutter_bounds_in_process(calib, dpi_factor=dpi_factor)
            last_fix = await state.detect_last_line_in_process(calib, dpi_factor=dpi_factor)
            if last_fix > b_fix and (t_fix <= 0 or (last_fix - t_fix) <= 75):
                b_fix = last_fix
            if b_fix > 0 and (t_fix <= 0 or (0 <= (b_fix - t_fix) <= 75)):
                # Trust settled final EOF reading if consistent or if no multi-sample consensus conflicted by an outlier
                if prev_bot <= 0 or abs(b_fix - prev_bot) <= 45 or b_fix > prev_bot:
                    total_lines = b_fix
                    if t_fix > 0:
                        top_line = t_fix

        # Guard: if calibrating a split `_part#.md` project, reject EOF readings accidentally taken from `*_map.md`
        pid = blackboard.project_id or state.get_current_project_id()
        proj_rec = db.get_project(pid) if pid else (db.get_active_project() or {})
        is_mock_dev = not serial or "mock" in str(serial).lower()
        proj_fn_chk = str((proj_rec or {}).get("part_file_name") or (proj_rec or {}).get("name") or "").strip()
        if not is_mock_dev and proj_fn_chk and (snap_fixed or blackboard.current_image_bytes):
            try:
                import cv2 as _cv2_ie
                import numpy as _np_ie
                from alignment_engine import detect_teams_markdown_alignment, is_markdown_map_filename
                if not is_markdown_map_filename(proj_fn_chk):
                    _raw_ie = snap_fixed or blackboard.current_image_bytes
                    _im_ie = _cv2_ie.imdecode(_np_ie.frombuffer(_raw_ie, _np_ie.uint8), _cv2_ie.IMREAD_COLOR)
                    if _im_ie is not None:
                        _al_ie = await asyncio.to_thread(detect_teams_markdown_alignment, _im_ie)
                        _open_fn_ie = str(_al_ie.get("file_name") or "").strip()
                        if _open_fn_ie and is_markdown_map_filename(_open_fn_ie):
                            raise RuntimeError(
                                f"EOF Calibration aborted: consolidated map '{_open_fn_ie}' is open on screen instead of "
                                f"target part '{proj_fn_chk}'. Open '{proj_fn_chk}' before calibrating."
                            )
            except RuntimeError:
                raise
            except Exception:
                pass

        # Resolve authoritative expected markdown EOF line from `_map.md` driver (`expected_markdown_lines`
        # = max(file.endLine) + 2 for headerless split parts), falling back to `declared_lines` if absent.
        part_drv = (state.project_diagnostics_trace or {}).get("part_metadata_driver") or {}
        proj_hdr = (proj_rec or {}).get("part_header") if isinstance((proj_rec or {}).get("part_header"), dict) else {}
        expected_md_lines = int(
            proj_hdr.get("expected_markdown_lines")
            or part_drv.get("expected_markdown_lines")
            or 0
        )
        if expected_md_lines <= 0 and isinstance((proj_rec or {}).get("codescan_index"), list) and proj_rec["codescan_index"]:
            max_idx_end = max((int(e.get("end_line") or 0) for e in proj_rec["codescan_index"] if isinstance(e, dict)), default=0)
            if max_idx_end > 0:
                expected_md_lines = max_idx_end + 2
        declared_lines = int(
            expected_md_lines
            or (proj_rec or {}).get("declared_lines")
            or (proj_rec or {}).get("declared_part_lines")
            or part_drv.get("declared_lines")
            or 0
        )
        if declared_lines <= 0:
            active_part_num = int((proj_rec or {}).get("part_number") or part_drv.get("part_number") or 0)
            for p_entry in (state.multipart_bundle_state.get("predetermined_parts") or []):
                if active_part_num > 0 and int(p_entry.get("part_number") or 0) == active_part_num:
                    declared_lines = int(
                        p_entry.get("expected_markdown_lines")
                        or p_entry.get("declared_lines")
                        or p_entry.get("target_total_lines")
                        or 0
                    )
                    break

        # Evaluate if stuck on line 1 or partial scroll, guided by declared_lines metadata driver
        is_stuck = False
        if cfg.get("manual_total_lines", 0) > 0:
            total_lines = int(cfg["manual_total_lines"])
        elif declared_lines > 0 and total_lines > 0 and abs(total_lines - declared_lines) <= 15:
            total_lines = declared_lines
            is_stuck = False
        elif declared_lines > 0 and declared_lines < 500 and total_lines > 0 and abs(total_lines - declared_lines) <= 35:
            is_stuck = False
        elif total_lines < 500 and (top_line <= 30 or total_lines <= 0):
            is_stuck = True

        # If blocked by lack of editor focus, queue an automated recovery event to restore focus and retry
        if is_stuck:
            from services.dag_event_queue import queue_dag_event
            from services.adb_service import ensure_editor_content_focused

            async def _automated_focus_recovery():
                # 1. Bring Teams task to front and tap editor content
                await ensure_editor_content_focused(serial, disp_id)
                await asyncio.sleep(0.15)
                # 2. Re-dispatch Ctrl+End
                await send_hid_keycombination(key1, key2, serial=serial, caller_node="init_end_event_recovery")
                await asyncio.sleep(settle_s)
                await dismiss_keyboard(serial, disp_id)

                snap_r = await capture_external_screenshot(serial, max_cache_age_s=0.0, bypass_lock=True)
                if snap_r:
                    with open(calib, "wb") as f: f.write(snap_r)
                    r_top, r_bot = await state.detect_gutter_bounds_in_process(calib, dpi_factor=dpi_factor)
                    if r_bot <= 0:
                        sr = await state.scan_image_in_process(calib)
                        r_bot = sr.get("bottom_line", 0)
                        if r_top <= 0: r_top = sr.get("top_line", 0)
                    return {"top_line": r_top, "total_lines": r_bot}
                return {"top_line": 0, "total_lines": 0}

            evt_res = await queue_dag_event(
                event_type="editor_focus_lost",
                category="FOCUS",
                message=f"Editor focus lost: Ctrl+End failed (Ln {top_line or 1}). Queued automated focus recovery event.",
                node_id=self.node_id,
                serial=serial,
                display_id=disp_id,
                automated_steps=[
                    {"step": 1, "action": "cmd activity task to-front", "target": "com.microsoft.teams"},
                    {"step": 2, "action": "reposition_keyboard_assistant_overlay", "target": "yellow bounding box in title bar"},
                    {"step": 3, "action": "input tap editor text canvas", "target": "editor body at (x=450, y=360)"},
                    {"step": 4, "action": "dismiss soft keyboard", "target": "enforce physical keyboard layout"},
                    {"step": 5, "action": "re-dispatch Ctrl+End", "target": "navigate to EOF"}
                ],
                handler=_automated_focus_recovery
            )

            if evt_res.get("status") == "resolved" and isinstance(evt_res.get("result"), dict):
                recovered = evt_res["result"]
                rec_top = recovered.get("top_line", 0)
                rec_bot = recovered.get("total_lines", 0)
                if rec_bot > total_lines: total_lines = rec_bot
                if rec_top > 0: top_line = rec_top
                if declared_lines > 0 and total_lines > 0 and abs(total_lines - declared_lines) <= 15:
                    total_lines = declared_lines
                    is_stuck = False
                    blackboard.actions_run.append("[Automated Event] Editor focus restored and EOF matched declared_lines ✔")
                elif total_lines >= 500 or top_line > 30 or (0 < declared_lines < 500 and total_lines > 0):
                    is_stuck = False
                    blackboard.actions_run.append("[Automated Event] Editor focus restored and Ctrl+End navigated to EOF ✔")

        if is_stuck:
            raise RuntimeError(
                f"EOF Navigation Failed: Editor still displays Line {top_line or 1} at top (bottom line: {total_lines}). Ctrl+End did not navigate to the end of the file."
            )

        # Update state and blackboard
        from ocr_engine import detect_offline_editor_overlay
        offline_res = detect_offline_editor_overlay(snap_fixed or blackboard.current_image_bytes, use_ocr=True)
        offline_detected_at_init = bool(offline_res.get("detected"))
        offline_eof_line = total_lines if offline_detected_at_init else max(1, total_lines - 3)
        driver_verified = bool(declared_lines > 0 and abs(total_lines - declared_lines) <= 5)

        blackboard.total_lines = total_lines
        blackboard.top_line = top_line
        blackboard.bottom_line = total_lines

        if pid and total_lines > 0:
            db.update_project_target_lines(pid, total_lines)

        driver_suffix = f" · Header {declared_lines:,} verified" if driver_verified else (
            f" · Header {declared_lines:,}" if declared_lines > 0 else ""
        )
        insight_msg = (
            f"EOF {total_lines:,} lines · Offline overlay active{driver_suffix}"
            if offline_detected_at_init
            else f"EOF {total_lines:,} lines (offline cutoff {offline_eof_line:,}){driver_suffix}"
        )
        state.dag_state.setdefault("nodes", {}).setdefault("init_end", {}).update({
            "status": "completed",
            "total_lines": total_lines,
            "declared_lines": declared_lines,
            "metadata_driver_verified": driver_verified,
            "offline_eof_line": offline_eof_line,
            "offline_overlay_detected": offline_detected_at_init,
            "evaluator": "EOF Gutter + Part Header Evaluator" if declared_lines > 0 else "EOF Gutter Evaluator",
            "telemetry_insight": insight_msg,
            "error": None
        })

        return NodeExecutionResult(
            status="success",
            node_id=self.node_id,
            message=insight_msg,
            total_lines=total_lines,
            top_line=top_line,
            bottom_line=total_lines,
            data={
                "total_lines": total_lines,
                "declared_lines": declared_lines,
                "metadata_driver_verified": driver_verified,
                "offline_eof_line": offline_eof_line,
                "offline_overlay_detected": offline_detected_at_init,
                "top_line": top_line,
            }
        )
