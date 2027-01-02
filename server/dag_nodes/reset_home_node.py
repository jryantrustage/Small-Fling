"""
Standalone DAG Node 2: Return to Line 1 (Ctrl+Home)
Returns to Line 1 via Ctrl+Home, verifies line 1 in gutter, and pins caret to bottom scroll margin.
"""

import asyncio
from dag_nodes.base import BaseDagNode, DagBlackboard, NodeExecutionResult
from services.adb_service import (
    get_active_adb_serial, detect_external_display_id, send_hid_keycombination,
    capture_external_screenshot, dismiss_keyboard,
    fetch_current_display_dpi_factor, DEVICE_PROFILES,
    current_device_model
)
from services import state
import db


class ResetHomeNode(BaseDagNode):
    step = "2"
    id = "reset_home"
    node_id = "reset_home"
    title = "2. Return to Line 1 (Ctrl+Home)"
    short_name = "Return to Line 1"
    category = "initialize"
    accent_color = "#a371f7"
    default_position = {"x": 280.0, "y": 140.0}
    default_config = {
        "key1": 113,
        "key2": 122,
        "settle_delay_ms": 1000,
        "expected_line": 1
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
        calib = state.FRAMES_DIR / "dag_node2_home.png"

        # Auto-dismiss any lingering ANR dialogs before attempting Line 1 return
        try:
            from services.adb_service import dismiss_anr_dialogs
            await dismiss_anr_dialogs(serial, disp_id)
        except Exception:
            pass

        is_verified = False
        detected_first = 0

        # Execute up to 3 focused attempts to return to Line 1
        from services.adb_service import run_adb_shell, get_display_dimensions
        from services.map_ocr_engine import probe_map_gutter_bounds_fast

        for attempt in range(1, 4):
            # Always dismiss any floating Android spellcheck/context popup (`Ethnicity details / Add to dictionary`)
            # with Escape BEFORE focusing or sending Ctrl+Home, because Android PopupWindow swallows Ctrl+Home!
            try:
                await run_adb_shell(f"input -d {disp_id} keyevent 111", serial)
                await asyncio.sleep(0.12)
            except Exception:
                pass
            if attempt == 1:
                try:
                    from services.adb_service import ensure_editor_content_focused
                    await ensure_editor_content_focused(serial, disp_id)
                except Exception:
                    pass
                # Dismiss spellcheck popup again in case focus tap landed on a red-underlined identifier!
                try:
                    await run_adb_shell(f"input -d {disp_id} keyevent 111", serial)
                except Exception:
                    pass
            else:
                # On retry attempts, tap the empty far-right editor margin (avoids tapping red-underlined code tokens!)
                try:
                    dw, dh = await get_display_dimensions(serial, disp_id)
                    await run_adb_shell(f"input -d {disp_id} tap {int(dw * 0.88)} {int(dh * 0.50)}", serial)
                    await asyncio.sleep(0.15)
                    await run_adb_shell(f"input -d {disp_id} keyevent 111", serial)
                except Exception:
                    pass
            await dismiss_keyboard(serial, disp_id)
            await asyncio.sleep(0.15)

            # Pure HID Ctrl+Home: directly navigates to Line 1
            await send_hid_keycombination(113, 122, serial=serial, caller_node="reset_home")
            await asyncio.sleep(0.55)
            await dismiss_keyboard(serial, disp_id)

            dpi_factor, active_dpi = await fetch_current_display_dpi_factor(serial, disp_id)
            blackboard.dpi_factor = dpi_factor
            blackboard.active_dpi = active_dpi

            # Allow scroll convergence using fast 150ms gutter probe first (avoids 54x slow full-frame OCR stalls!)
            for sample_idx in range(5):
                await asyncio.sleep(0.35)
                snap = await capture_external_screenshot(serial, max_cache_age_s=0.0, bypass_lock=True)
                if snap:
                    with open(calib, "wb") as f:
                        f.write(snap)
                    blackboard.current_image_path = calib
                    blackboard.current_image_bytes = snap
                    blackboard.latest_frame_bytes = snap

                    fast_p = await asyncio.to_thread(probe_map_gutter_bounds_fast, str(calib), 0, "", f"reset_home_{attempt}_{sample_idx}", 1)
                    fast_top = int((fast_p or {}).get("top_line") or 0)
                    fast_cnt = int((fast_p or {}).get("visible_gutter_rows_count") or len((fast_p or {}).get("gutter_map") or []))
                    if fast_cnt >= 1 and fast_top > 0:
                        detected_first = fast_top
                        if 1 <= fast_top <= 2:
                            is_verified, detected_first = True, 1
                            break
                        if sample_idx >= 1 and fast_top > 10:
                            # Clearly stuck far from Line 1 -> retry Ctrl+Home immediately instead of looping 6 samples!
                            break
                    elif sample_idx == 4:
                        is_verified, detected_first = await state.verify_first_line_in_process(calib, dpi_factor=dpi_factor)
                        if is_verified:
                            break

            if is_verified:
                break

        if not is_verified:
            raise RuntimeError(
                f"DAG Node 2 ('reset_home') failed to return to Line 1: top gutter detected at Line {detected_first or 'unknown'} after 3 attempts."
            )

        active_proj = db.get_active_project() or {}
        prof = DEVICE_PROFILES.get(current_device_model, DEVICE_PROFILES.get("pixel_10", {"lines_per_page": 24}))
        lpp = state.orchestration_state.get("viewport_lines") or active_proj.get("lines_per_page") or prof.get("lines_per_page", 24)
        padding = int(active_proj.get("scroll_padding_lines") if active_proj.get("scroll_padding_lines") is not None else state.orchestration_state.get("scroll_padding_lines", 4))
        step_arrows = active_proj.get("arrow_count_step") or (lpp + padding)
        predicted_arrows = active_proj.get("arrow_count_init") or (step_arrows * 2)

        blackboard.top_line = 1
        blackboard.arrow_count = predicted_arrows

        state.dag_state["nodes"]["reset_home"].update({
            "status": "completed",
            "verified": True,
            "first_line": 1,
            "cursor_line": 1,
            "cursor_focused": True,
            "predicted_arrow_down_count": predicted_arrows,
            "evaluator": "Line 1 Gutter Evaluator",
            "telemetry_insight": f"Line 1 verified • Cursor focused on Line 1 ({predicted_arrows} down arrows determined) ✔",
            "error": None
        })

        return NodeExecutionResult(
            status="success",
            node_id=self.node_id,
            message="Line 1 verified at top gutter via Ctrl+Home ✔",
            top_line=1,
            data={"first_line": 1, "verified": True, "predicted_arrows": predicted_arrows}
        )
