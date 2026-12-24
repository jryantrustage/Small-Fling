"""
Standalone DAG Node 9: Batch Sequential Frames OCR (batch_frames_ocr)
Repeats the high-precision OCR gutter alignment and selective line crop rescan
across every captured frame in sequential order from top to bottom, resolving
misalignments, reconstructing verified master lines, and updating the ledger.
"""

from dag_nodes.base import BaseDagNode, DagBlackboard, NodeExecutionResult
from services import state


class BatchFramesOcrNode(BaseDagNode):
    step = "9"
    id = "batch_frames_ocr"
    node_id = "batch_frames_ocr"
    title = "9. Batch Sequential Frames OCR"
    short_name = "Batch OCR Rescan"
    category = "verify_assemble"
    accent_color = "#34d399"
    default_position = {"x": 1820.0, "y": 140.0}
    default_config = {
        "clear_existing": False,
        "auto_save_markdown": True
    }
    config = default_config.copy()

    async def execute_core(self, blackboard: DagBlackboard) -> NodeExecutionResult:
        from services.ocr_service import sequential_rescan_all_frames_task
        from services.part_decoupled_capture_service import check_part_pre_ocr_capture_gate

        cfg = blackboard.config or self.get_config()
        payload = blackboard.payload or {}
        clear_existing = bool(
            cfg.get("clear_existing", False)
            or payload.get("clear_existing", False)
        )
        frame_ids = payload.get("frame_ids")
        bypass_gate = bool(payload.get("bypass_zero_gap_gate", False))
        pid = blackboard.project_id or state.get_current_project_id()

        # Hard Pre-OCR Capture-Complete & 0-Gap Gate: refuse full-part OCR if image capture
        # has not finished through EOF or has ANY gaps!
        if not frame_ids and not bypass_gate:
            gate = check_part_pre_ocr_capture_gate(
                pid,
                offline_overlay_detected=bool(state.orchestration_state.get("offline_overlay_detected", False)),
            )
            if not gate.get("passed"):
                block_msg = str(gate.get("reason") or "Pre-OCR 0-Gap Gate blocked batch OCR")
                state.dag_state.setdefault("nodes", {}).setdefault("batch_frames_ocr", {}).update({
                    "status": "error",
                    "frames_processed": 0,
                    "total_verified_lines": 0,
                    "evaluator": "Pre-OCR 0-Gap Gate",
                    "telemetry_insight": block_msg,
                    "error": block_msg,
                })
                return NodeExecutionResult(
                    status="error",
                    node_id=self.node_id,
                    message=block_msg,
                    error=block_msg,
                    data={"blocked_by_pre_ocr_gap_gate": True, "pre_ocr_gate": gate},
                )

        res = await sequential_rescan_all_frames_task(
            project_id=pid,
            frame_ids=frame_ids,
            clear_existing=clear_existing
        )

        is_success = res.get("status") == "success"
        frames_done = int(res.get("frames_processed", 0) or 0)
        verified_lns = int(res.get("total_document_lines", 0) or 0)
        msg = res.get("message") or (
            f"Rescanned {frames_done} frame(s) · {verified_lns:,} verified lines"
            if is_success
            else "Sequential rescan failed"
        )
        insight = (
            f"{frames_done} frame(s) rescanned · {verified_lns:,} verified lines"
            if is_success and (frames_done > 0 or verified_lns > 0)
            else msg
        )

        state.dag_state.setdefault("nodes", {}).setdefault("batch_frames_ocr", {}).update({
            "status": "completed" if is_success else "error",
            "frames_processed": frames_done,
            "total_verified_lines": verified_lns,
            "evaluator": "Sequential Frame Align Evaluator",
            "telemetry_insight": insight,
            "error": None if is_success else msg
        })

        return NodeExecutionResult(
            status="success" if is_success else "error",
            node_id=self.node_id,
            message=msg,
            error=None if is_success else msg,
            data=res
        )
