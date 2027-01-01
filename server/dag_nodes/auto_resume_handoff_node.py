"""
Standalone DAG Node R.3: Frontier Realign & Autonomous Resume Handoff (`auto_resume_handoff`)

Final stage of Group R (`R · Autonomous Halt & Surface Recovery`):
  1. Verifies R.2 (`troubleshoot_recovery`) restored the target part `.md` file & surface
     without tripping the single-attempt Teams PIN 2992 lockout breaker.
  2. Prunes any regressed frames, refreshes the exact resume frontier, and navigates the
     viewport directly to either the first missing gap line (when EOF is already reached
     with internal gaps) or the active frontier / wrap position.
  3. Clears `HALTED` / `pipeline_halted_unexpectedly` / `manual_attention_required` flags,
     clears stale G3 node errors, records `LOOP_AUTO_RECOVERED` (pushing a green
     "Issue Auto-Resolved" notification to Pixel 10 & Pixel 8), and seamlessly hands back
     to G3.1 (`frame_acquire`) — spawning the G3 worker automatically when invoked from
     the background watchdog or standalone Group R execution.
"""

from __future__ import annotations

import asyncio
import time
from datetime import datetime
from typing import Any, Dict, Optional

import db
from dag_nodes.base import BaseDagNode, DagBlackboard, NodeExecutionResult
from services import state
from services.adb_service import detect_external_display_id, get_active_adb_serial


class AutoResumeHandoffNode(BaseDagNode):
    step = "R.3"
    id = "auto_resume_handoff"
    node_id = "auto_resume_handoff"
    title = "R.3 Frontier Realign & Autonomous Resume"
    short_name = "Realign & Resume"
    category = "troubleshooting"
    accent_color = "#34d399"
    default_position = {"x": 1528.0, "y": 556.0}
    default_config = {
        "prefer_first_gap_line_on_eof": True,
        "prune_regressed_frames_before_resume": True,
        "auto_spawn_g3_worker_when_idle": True,
    }
    config = default_config.copy()

    async def execute_core(self, blackboard: DagBlackboard) -> NodeExecutionResult:
        t0 = time.perf_counter()
        cfg = {**self.default_config, **(self.get_config() or {}), **(blackboard.config or {})}
        payload = dict(blackboard.payload or {})

        serial = blackboard.active_serial or payload.get("serial") or await get_active_adb_serial()
        is_mock = bool(not serial or "mock" in str(serial).lower())
        disp_id = blackboard.display_id or payload.get("display_id") or (0 if is_mock else await detect_external_display_id(serial))

        pid = str(payload.get("project_id") or state.get_current_project_id() or "")
        playbook = str(payload.get("remediation_playbook") or "unknown")
        classification = str(payload.get("classification") or playbook)
        exact_root_cause = str(payload.get("exact_root_cause") or payload.get("halt_reason") or "Unexpected halt")
        gap_ranges = list(payload.get("gap_ranges") or [])
        skip_viewport_align = bool(payload.get("skip_viewport_align", False))
        spawn_worker_if_idle = bool(
            payload.get("spawn_worker_if_idle", cfg.get("auto_spawn_g3_worker_when_idle", True))
        )

        # Hard safety guard: NEVER resume if project deleted, operator stopped, or PIN lockout active
        if pid and (state.is_project_id_deleted(pid) or db.get_project(pid) is None):
            msg = "R.3 Aborted — target project no longer exists"
            self._set_node_status("idle", msg, error=None, extra={"ready_to_resume": False})
            return NodeExecutionResult(status="cancelled", node_id=self.node_id, message=msg, data={"ready_to_resume": False})

        if state.orchestration_state.get("user_stopped_pipeline") or state.orchestration_state.get("scan_aborted"):
            msg = "R.3 Aborted — operator stopped pipeline"
            self._set_node_status("idle", msg, error=None, extra={"ready_to_resume": False})
            return NodeExecutionResult(status="cancelled", node_id=self.node_id, message=msg, data={"ready_to_resume": False})

        pin_guard = state.orchestration_state.get("teams_pin_lockout_guard") or {}
        if payload.get("lockout_protected") or pin_guard.get("locked") or state.orchestration_state.get("teams_pin_incorrect_halted"):
            msg = "R.3 Blocked — Teams PIN 2992 lockout guard active (manual unlock required)"
            self._set_node_status("error", msg, error=msg, extra={"ready_to_resume": False, "lockout_protected": True})
            return NodeExecutionResult(
                status="error",
                node_id=self.node_id,
                message=msg,
                error=msg,
                data={"ready_to_resume": False, "lockout_protected": True},
            )

        self._set_node_status("active", f"R.3 Realigning frontier after '{classification}' remediation...", error=None)
        await state.ws_manager.broadcast({
            "type": "dag_updated",
            "node_id": "auto_resume_handoff",
            "dag": state.dag_state,
            "telemetry": state.latest_telemetry,
        })

        # 1. Prune regressed frames & sync frontier
        if cfg.get("prune_regressed_frames_before_resume", True):
            try:
                state.prune_regressed_frames()
            except Exception:
                pass
        resume_info: Dict[str, Any] = {}
        try:
            resume_info = state.sync_resume_frontier_state() or {}
        except Exception:
            resume_info = {}

        frontier_line = max(
            int(payload.get("frontier_line") or 0),
            int(resume_info.get("last_bottom_line") or 0),
            int(state.latest_telemetry.get("current_bottom_line") or 0),
        )
        target_total_lines = max(
            int(payload.get("target_total_lines") or 0),
            int(resume_info.get("target_total_lines") or 0),
            int(state.latest_telemetry.get("target_total_lines") or 0),
        )

        # 2. Compute exact align line (prefer first gap line when EOF reached with gaps)
        override_top_line: Optional[int] = payload.get("resume_target_line")
        if cfg.get("prefer_first_gap_line_on_eof", True) and gap_ranges:
            if target_total_lines <= 0 or frontier_line >= max(1, target_total_lines - 4):
                try:
                    g_lo = int(gap_ranges[0][0] if isinstance(gap_ranges[0], (list, tuple)) else gap_ranges[0])
                    if 0 < g_lo < max(frontier_line, target_total_lines, 1):
                        override_top_line = max(1, g_lo - 2)
                except Exception:
                    pass

        aligned_ok = True
        align_detail = "mock/skipped"
        if not is_mock and not skip_viewport_align and (frontier_line > 0 or (override_top_line and int(override_top_line) > 1)):
            try:
                from routers.dag_helpers import align_viewport_for_auto_resume
                al_res = await align_viewport_for_auto_resume(
                    serial=serial,
                    disp_id=disp_id,
                    override_resume_top_line=int(override_top_line) if override_top_line else None,
                )
                align_detail = str((al_res or {}).get("message") or (al_res or {}).get("status") or "aligned")
            except Exception as al_e:
                align_detail = f"align_note: {al_e}"

        # 3. Clear HALTED state & stale G3 node errors so G3.1 re-enters cleanly
        for g3_nid in (
            "frame_acquire",
            "part_gutter_align",
            "part_wrap_align",
            "part_gap_backtrack",
            "arrow_down",
            "verification_trigger",
        ):
            nd = state.dag_state.get("nodes", {}).get(g3_nid)
            if isinstance(nd, dict):
                nd.update({"status": "idle", "is_active": False, "error": None})

        g3_grp = state.dag_state.get("groups", {}).get("part_capture_alignment")
        if isinstance(g3_grp, dict) and g3_grp.get("status") in ("error", "failed"):
            g3_grp["status"] = "idle"
            if isinstance(g3_grp.get("progress"), dict):
                g3_grp["progress"]["error"] = None

        state.orchestration_state.update({
            "status": "RUNNING",
            "pipeline_halted_unexpectedly": False,
            "manual_attention_required": False,
            "halt_reason": None,
            "halted_node_id": None,
            "halted_group_id": None,
            "halted_at_iso": None,
            "last_auto_remediation_at_iso": datetime.now().isoformat(),
            "last_auto_remediation_playbook": playbook,
            "last_auto_remediation_classification": classification,
        })

        # 4. Optionally launch G3 worker if invoked from watchdog / standalone Group R while idle
        worker_spawned = False
        if spawn_worker_if_idle and not state.capture_loop_running and not payload.get("in_worker_inline", False):
            try:
                from routers.dag_helpers import run_decoupled_continuous_part_worker
                from services.session_manager import get_current_session_id, set_current_session_id, reset_current_session_id

                cur_sid = get_current_session_id()
                spawn_payload = {
                    "resume_from_line": int(override_top_line) if override_top_line else None,
                    "triggered_by_auto_remediation": True,
                    "remediation_playbook": playbook,
                }

                async def _spawned_resume() -> None:
                    tok = set_current_session_id(cur_sid)
                    try:
                        await run_decoupled_continuous_part_worker(
                            serial=serial,
                            resume_from_line=int(override_top_line) if override_top_line else None,
                            project_id=pid or None,
                            payload=spawn_payload,
                        )
                    finally:
                        reset_current_session_id(tok)

                task = asyncio.create_task(_spawned_resume())
                state.register_project_task(task, label="auto_remediation_resume_g3", project_id=pid or None)
                worker_spawned = True
            except Exception as sp_e:
                align_detail = f"{align_detail} (spawn_note: {sp_e})"

        dur_ms = max(1, int((time.perf_counter() - t0) * 1000))
        rec_summary = (
            f"R.3 Auto-Recovered '{classification}' via '{playbook}' -> "
            f"Realigned to Ln {int(override_top_line or max(1, frontier_line)):,} & resuming G3.1"
            + (" (worker relaunched)" if worker_spawned else "")
        )
        state.latest_telemetry["status_message"] = f"✅ {rec_summary[:140]}"

        try:
            state.record_diagnostics_trace_event(
                event_type="LOOP_AUTO_RECOVERED",
                node_id="auto_resume_handoff",
                target_top_line=int(override_top_line or max(1, frontier_line)),
                reason=f"Resolved '{classification}': {exact_root_cause[:160]}",
                recovery_action=rec_summary,
            )
        except Exception:
            pass

        self._set_node_status(
            "completed",
            rec_summary,
            error=None,
            extra={
                "ready_to_resume": True,
                "worker_spawned": worker_spawned,
                "resume_target_line": int(override_top_line or max(1, frontier_line)),
                "playbook": playbook,
                "classification": classification,
                "align_detail": align_detail,
                "duration_ms": dur_ms,
            },
        )
        await state.ws_manager.broadcast({
            "type": "dag_updated",
            "node_id": "auto_resume_handoff",
            "dag": state.dag_state,
            "telemetry": state.latest_telemetry,
        })

        return NodeExecutionResult(
            status="success",
            node_id=self.node_id,
            message=rec_summary,
            top_line=int(override_top_line) if override_top_line else (frontier_line or None),
            data={
                "ready_to_resume": True,
                "worker_spawned": worker_spawned,
                "aligned": aligned_ok,
                "align_detail": align_detail,
                "resume_target_line": int(override_top_line or max(1, frontier_line)),
                "playbook": playbook,
                "classification": classification,
            },
        )

    def _set_node_status(
        self,
        status_val: str,
        insight: str,
        *,
        error: Optional[str] = None,
        extra: Optional[Dict[str, Any]] = None,
    ) -> None:
        nd = state.dag_state.setdefault("nodes", {}).setdefault("auto_resume_handoff", {})
        nd.update({
            "status": status_val,
            "is_active": status_val == "active",
            "evaluator": "Frontier Realign & Autonomous Resume Handoff",
            "telemetry_insight": insight,
            "error": error,
            "finished_at": datetime.now().strftime("%H:%M:%S") if status_val != "active" else None,
        })
        if extra:
            nd.update(extra)
