"""
Standalone DAG Node 7: Verification & Qualifier Trigger (verification_trigger)
Validates continuity invariant gate T_{k+1} == B_k + 1 and environmental qualifier conditions.
"""

import asyncio
from datetime import datetime
from typing import Dict, Any, Optional

from dag_nodes.base import BaseDagNode, DagBlackboard, NodeExecutionResult
from services.adb_service import (
    get_active_adb_serial, detect_external_display_id, capture_external_screenshot,
    navigate_to_target_top_line
)
from services import state


class VerificationTriggerNode(BaseDagNode):
    step = "7"
    id = "verification_trigger"
    node_id = "verification_trigger"
    title = "7. Verification & Qualifier Trigger"
    short_name = "Verify Trigger"
    category = "verify_assemble"
    accent_color = "#58a6ff"
    default_position = {"x": 1380.0, "y": 140.0}
    default_config = {
        "prevent_trigger_on_issue": True,
        "strict_continuity": True,
        "auto_heal_qualifiers": True
    }
    config = default_config.copy()

    async def execute_core(self, blackboard: DagBlackboard) -> NodeExecutionResult:
        from routers.orchestration import evaluate_node_5_decision, auto_heal_pipeline_environment
        serial = blackboard.active_serial or await get_active_adb_serial()
        disp_id = blackboard.display_id or await detect_external_display_id(serial)
        cfg = blackboard.config or self.get_config()

        # 1. Guard check: arrow_down must have reached target line.
        # If n6_info has stale error state (e.g. after manual recovery or last-attempt arrival),
        # inspect and self-heal against the live display before blocking!
        n6_info = state.dag_state["nodes"].get("arrow_down", {})
        eof_reached = bool(n6_info.get("eof_reached") or state.orchestration_state.get("eof_reached"))
        expected_target_top = int(
            n6_info.get("target_top")
            or n6_info.get("target_top_line")
            or state.dag_state["nodes"].get("verification_trigger", {}).get("target_top_line")
            or ((state.dag_state["nodes"].get("frame_ocr", {}).get("bottom_line") or 0) + 1)
            or 1
        )
        char_track_active = bool(
            n6_info.get("character_tracking_mode")
            or state.orchestration_state.get("character_tracking_mode")
        )
        n6_needs_check = (
            not eof_reached
            and not (char_track_active and n6_info.get("reached") is True and n6_info.get("advanced") is True)
            and (
                n6_info.get("status") in ("error", "prevented")
                or n6_info.get("reached") is not True
                or n6_info.get("advanced") is not True
                or (n6_info.get("new_top_line") and n6_info.get("target_top") and n6_info.get("new_top_line") != n6_info.get("target_top"))
            )
        )

        is_mock = bool(serial and "mock" in str(serial).lower())
        if n6_needs_check and expected_target_top > 0 and not is_mock:
            nav_heal = await navigate_to_target_top_line(
                target_top=expected_target_top,
                serial=serial,
                display_id=disp_id,
                use_page_keys=not char_track_active,
                max_attempts=6,
                caller_node="verification_trigger",
                character_tracking_mode=char_track_active,
                character_tracking_line=int(state.orchestration_state.get("character_tracking_line") or expected_target_top),
                bottom_text_anchor=str(state.orchestration_state.get("bottom_text_anchor") or ""),
                target_top_text_anchor=str(state.orchestration_state.get("target_top_text_anchor") or ""),
                bottom_anchor_window=state.orchestration_state.get("bottom_anchor_window") or [],
            )
            if nav_heal.get("reached"):
                n6_info.update({
                    "status": "completed",
                    "target_top": expected_target_top,
                    "target_top_line": expected_target_top,
                    "new_top_line": expected_target_top,
                    "reached": True,
                    "advanced": True,
                    "error": None,
                    "telemetry_insight": f"Live display verified at target top Line {expected_target_top} ✔"
                })
                snap_healed = nav_heal.get("snapshot_bytes")
                if snap_healed:
                    blackboard.current_image_bytes = snap_healed
                    blackboard.latest_frame_bytes = snap_healed
                    try:
                        temp_c = state.FRAMES_DIR / "dag_node3_capture_temp.png"
                        with open(temp_c, "wb") as f:
                            f.write(snap_healed)
                    except Exception:
                        pass
                n6_needs_check = False
            else:
                if nav_heal.get("actual_top"):
                    n6_info["new_top_line"] = nav_heal.get("actual_top")

        if n6_needs_check:
            err_msg = (
                f"Verification trigger blocked: Node 6 (arrow_down) failed to position target line "
                f"{n6_info.get('target_top') or expected_target_top} on top (settled at {n6_info.get('new_top_line')}). "
                f"Halting loop to prevent duplicate or corrupted capture."
            )
            state.dag_state["nodes"]["verification_trigger"].update({
                "status": "prevented",
                "evaluator": "Completion Qualifier Evaluator",
                "telemetry_insight": "Trigger blocked: Node 6 navigation failed ⛔",
                "error": err_msg,
                "trigger_decision": {"allowed": False, "prevented": True, "reasons": [err_msg]}
            })
            return NodeExecutionResult(
                status="prevented",
                node_id=self.node_id,
                message=err_msg,
                error=err_msg,
                data={"allowed": False, "prevented": True}
            )

        target_top = (
            blackboard.top_line
            or state.dag_state["nodes"].get("verification_trigger", {}).get("target_top_line")
            or (state.dag_state["nodes"].get("frame_ocr", {}).get("bottom_line", 31) + 1)
        )

        temp_calib = blackboard.current_image_path or (state.FRAMES_DIR / "dag_node3_capture_temp.png")
        snap_bytes = blackboard.current_image_bytes or (temp_calib.read_bytes() if temp_calib.exists() else None)

        decision = await evaluate_node_5_decision(serial, image_bytes=snap_bytes)
        allowed = decision.get("allowed", False)

        # 2. Auto-heal environment if prevented by qualifiers
        if not allowed and cfg.get("auto_heal_qualifiers", True):
            reasons_str = ", ".join(decision.get("reasons", []))
            state.dag_state["nodes"]["verification_trigger"].update({
                "evaluator": "Environmental Trigger Auto-Healer",
                "healing_step": f"Auto-resolving trigger issues: {reasons_str}",
                "telemetry_insight": f"Trigger blocked ({reasons_str}) • Self-healing environment..."
            })
            await auto_heal_pipeline_environment(serial, disp_id, "verification_trigger", snap_bytes)

            fresh_snap = await capture_external_screenshot(serial, max_cache_age_s=0.0, bypass_lock=True)
            if fresh_snap:
                snap_bytes = fresh_snap
                blackboard.current_image_bytes = fresh_snap
                blackboard.latest_frame_bytes = fresh_snap
                with open(temp_calib, "wb") as f:
                    f.write(fresh_snap)

            decision = await evaluate_node_5_decision(serial, image_bytes=snap_bytes)
            allowed = decision.get("allowed", False)

        if not allowed:
            reasons_list = decision.get("reasons", [])
            reasons_str = ", ".join(reasons_list)
            err_msg = f"Verification trigger qualifiers blocked without determined fix: {reasons_str}"
            state.dag_state["nodes"]["verification_trigger"].update({
                "status": "error",
                "target_top_line": target_top,
                "target_top": target_top,
                "expected_top": target_top,
                "evaluator": "Completion Qualifier Evaluator",
                "telemetry_insight": f"Unresolvable trigger issue: {reasons_str} ⛔",
                "error": err_msg,
                "trigger_decision": decision
            })
            raise RuntimeError(err_msg)

        state.dag_state["nodes"]["verification_trigger"].update({
            "status": "completed",
            "target_top_line": target_top,
            "target_top": target_top,
            "expected_top": target_top,
            "evaluator": "Completion Qualifier Evaluator",
            "telemetry_insight": f"Target Line {target_top} qualified for loopback ✔",
            "error": None,
            "trigger_decision": decision
        })

        return NodeExecutionResult(
            status="success",
            node_id=self.node_id,
            message=f"Trigger qualified for Target Top Ln {target_top} ✔",
            top_line=target_top,
            data={
                "target_top_line": target_top,
                "trigger_decision": decision,
                "allowed": True,
                "prevented": False
            }
        )
