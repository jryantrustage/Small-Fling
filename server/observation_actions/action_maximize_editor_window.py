"""
Observation & Workaround Action: Markdown window unmaximized or shifted (line gutter clipped).
Detects when the Teams Markdown editor window is floating, unmaximized (showing the single-square
Maximize '□' caption control), or shifted off-screen (e.g., left < 0 clipping the line number gutter).
Clicks the verified Maximize ('□') control (with mouse-tap and caption-drag reposition fallbacks),
restores Dark Mode / Edit Mode if needed, and refreshes the blackboard frame snapshot so the DAG
node chain immediately recovers line-number gutter tracking without halting the loop.
"""

import asyncio
from typing import Dict, Any, Tuple
import cv2
import numpy as np

from observation_actions.base_action import (
    ObservationActionPlugin,
    ObservationContext,
)


class MaximizeEditorWindowAction(ObservationActionPlugin):
    id = "window_not_maximized_gutter_clipped"
    config_label = "markdown window unmaximized or shifted (gutter clipped), maximizing window"
    category = "viewport"
    default_phase = "pre_node"
    is_compounding = True
    priority = 12

    async def detect_by_observation(self, ctx: ObservationContext) -> Tuple[bool, str, Dict[str, Any]]:
        from services.adb_service import (
            _detect_floating_teams_window_cv,
            is_editor_full_screen,
            get_active_adb_serial,
            detect_external_display_id,
        )

        serial = ctx.serial or await get_active_adb_serial()
        if serial and "mock" in str(serial).lower():
            return (False, "Mock device window verified fullscreen", {"is_fullscreen": True, "mock": True})

        # 1. Ultra-fast (~1ms) CV caption-bar ('□') & floating/left-clipped margin check when frame is available
        img = ctx.image_cv
        if img is None and ctx.image_bytes and len(ctx.image_bytes) > 2000:
            try:
                img = cv2.imdecode(np.frombuffer(ctx.image_bytes, np.uint8), cv2.IMREAD_COLOR)
            except Exception:
                img = None

        if img is not None and getattr(img, "size", 0) > 0:
            h_i, w_i = img.shape[:2]
            cv_flt = await asyncio.to_thread(_detect_floating_teams_window_cv, img, w_i, h_i, True)
            if cv_flt:
                max_btn = cv_flt.get("maximize_button")
                target_coords = (int(max_btn[0]), int(max_btn[1])) if (max_btn and len(max_btn) >= 2) else None
                return (
                    True,
                    cv_flt.get("reason") or "Markdown window is unmaximized or shifted (line gutter clipped)",
                    {
                        "is_fullscreen": False,
                        "gutter_clipped": bool(cv_flt.get("gutter_clipped", False)),
                        "bounds": cv_flt.get("bounds"),
                        "maximize_button": max_btn,
                        "target_coordinates": target_coords,
                        "detection_source": "cv_caption_and_margins",
                    },
                )

        # 2. Full ADB dumpsys + CV check when serial is connected (skip heavy dumpsys during pre-phase
        #    when no screenshot is available yet, unless explicitly invoked by discovery/manual/recovery)
        should_query_adb = bool(
            serial
            and (
                ctx.image_bytes is not None
                or ctx.node_id in (None, "manual", "troubleshoot_recovery", "frame_ocr", "local_ai_ocr")
            )
            and "test" not in str(serial).lower()
        )
        if should_query_adb:
            disp_id = ctx.display_id or await detect_external_display_id(serial)
            fs = await is_editor_full_screen(serial, disp_id, image_bytes=ctx.image_bytes)
            if not fs.get("is_fullscreen", True):
                max_btn = fs.get("maximize_button")
                target_coords = (int(max_btn[0]), int(max_btn[1])) if (max_btn and len(max_btn) >= 2) else None
                return (
                    True,
                    fs.get("reason") or "Markdown window is not maximized to full screen",
                    {
                        **fs,
                        "target_coordinates": target_coords,
                        "detection_source": "dumpsys_and_cv",
                    },
                )

        return (False, "Markdown editor window is maximized and aligned on-screen", {"is_fullscreen": True})

    async def execute_workaround(self, ctx: ObservationContext) -> Dict[str, Any]:
        from services.adb_service import (
            get_active_adb_serial,
            detect_external_display_id,
            maximize_floating_markdown_window,
            capture_external_screenshot,
            detect_teams_auth_or_fingerprint_screen_cv,
        )
        from services.ui_automator_service import enable_edit_mode, select_dark_mode
        from services.dag_event_queue import queue_dag_event

        serial = ctx.serial or await get_active_adb_serial()
        disp_id = ctx.display_id or await detect_external_display_id(serial)

        if not serial or "mock" in str(serial).lower():
            return {
                "status": "success",
                "success": True,
                "action_id": self.id,
                "maximized": True,
                "message": "Verified markdown editor window maximized (mock)",
                "actions_taken": ["Verified full-screen window (mock)"],
            }

        actions_taken = []

        async def _run_max() -> Dict[str, Any]:
            return await maximize_floating_markdown_window(
                serial=serial,
                display_id=disp_id,
                image_bytes=ctx.image_bytes,
            )

        ev_res = await queue_dag_event(
            event_type="WINDOW_GUTTER_CLIPPED_MAXIMIZE",
            category="VIEWPORT",
            message="Unmaximized/shifted Markdown window detected (line gutter clipped) — maximizing via □ control",
            node_id=ctx.node_id or "window_maximize",
            serial=serial,
            display_id=disp_id,
            automated_steps=[
                {"step": 1, "action": "Detect foreground window Maximize (□) control & bounds"},
                {"step": 2, "action": "Click Maximize (□) control (or drag-reposition fallback)"},
                {"step": 3, "action": "Restore Dark Mode & single-pane Edit Mode and refresh frame"},
            ],
            handler=_run_max,
            blackboard=ctx.blackboard,
            timeout_s=25.0,
        )
        max_res = ev_res.get("result") if isinstance(ev_res.get("result"), dict) else {}
        if not max_res:
            max_res = await _run_max()

        actions_taken.extend(max_res.get("actions", []))
        maximized = bool(max_res.get("maximized", False))
        fresh_snap = max_res.get("snapshot_bytes") or await capture_external_screenshot(
            serial, max_cache_age_s=0.0, bypass_lock=True
        )

        # After maximizing, if editor is in washed-out Light Mode (not a blank-white auth screen), restore Dark Mode
        if fresh_snap and len(fresh_snap) > 2000:
            try:
                im_after = cv2.imdecode(np.frombuffer(fresh_snap, np.uint8), cv2.IMREAD_COLOR)
                if im_after is not None:
                    h_a, w_a = im_after.shape[:2]
                    body_a = cv2.cvtColor(
                        im_after[int(h_a * 0.16):int(h_a * 0.84), int(w_a * 0.08):int(w_a * 0.92)],
                        cv2.COLOR_BGR2GRAY,
                    )
                    lum_a = float(np.mean(body_a)) if body_a.size > 0 else 0.0
                    std_a = float(np.std(body_a)) if body_a.size > 0 else 0.0
                    auth_a = await asyncio.to_thread(detect_teams_auth_or_fingerprint_screen_cv, im_after)
                    if not auth_a.get("detected") and lum_a >= 55.0 and std_a > 16.0:
                        dm_res = await select_dark_mode(serial=serial, display_id=disp_id)
                        actions_taken.extend(dm_res.get("actions", ["Switched maximized editor to Dark Mode"]))
                        fresh_snap2 = await capture_external_screenshot(serial, max_cache_age_s=0.0, bypass_lock=True)
                        if fresh_snap2 and len(fresh_snap2) > 2000:
                            fresh_snap = fresh_snap2
                    elif not auth_a.get("detected"):
                        # Ensure single-pane Edit Mode if gutter still absent
                        from ocr_engine import find_gutter_numbers_cluster
                        g_after = await asyncio.to_thread(find_gutter_numbers_cluster, im_after)
                        if not g_after:
                            em_res = await enable_edit_mode(serial=serial, display_id=disp_id)
                            actions_taken.extend(em_res.get("actions", ["Verified single-pane Edit Mode"]))
                            fresh_snap2 = await capture_external_screenshot(serial, max_cache_age_s=0.0, bypass_lock=True)
                            if fresh_snap2 and len(fresh_snap2) > 2000:
                                fresh_snap = fresh_snap2
            except Exception:
                pass

        # Refresh blackboard frame memory AND temp path so immediate node retry uses the maximized frame
        if fresh_snap and len(fresh_snap) > 2000 and ctx.blackboard is not None:
            ctx.blackboard.latest_frame_bytes = fresh_snap
            ctx.blackboard.current_image_bytes = fresh_snap
            img_path = getattr(ctx.blackboard, "current_image_path", None)
            if img_path:
                try:
                    with open(img_path, "wb") as f:
                        f.write(fresh_snap)
                except Exception:
                    pass
            try:
                from services import state
                temp_calib = state.FRAMES_DIR / "dag_node3_capture_temp.png"
                with open(temp_calib, "wb") as f:
                    f.write(fresh_snap)
            except Exception:
                pass

        return {
            "status": "success" if maximized else "error",
            "success": maximized,
            "action_id": self.id,
            "maximized": maximized,
            "was_floating": bool(max_res.get("was_floating", False)),
            "was_repositioned": bool(max_res.get("was_repositioned", False)),
            "clicked_coords": max_res.get("clicked_coords"),
            "snapshot_bytes": fresh_snap,
            "message": (
                f"Maximized/repositioned Teams Markdown editor via □ control at {max_res.get('clicked_coords')} ✔"
                if maximized
                else "Attempted to maximize/reposition Markdown window; verify editor fullscreen state"
            ),
            "actions_taken": actions_taken,
        }
