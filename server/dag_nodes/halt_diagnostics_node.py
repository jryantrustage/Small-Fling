"""
Standalone DAG Node R.1: Halt Diagnostics & Recovery Circuit Breaker (`halt_diagnostics`)

First stage of Group R (`R · Autonomous Halt & Surface Recovery`):
  1. Captures the EXACT root cause of any unexpected G2/G3 pipeline halt (exception class,
     `stop_reason`, failed node ID, frontier line, target EOF, ADB/display status, Teams file state)
     so the system NEVER collapses failures into an opaque generic fallback message.
  2. Enforces non-recoverable safety gates (operator stop, project deleted, Teams PIN 2992
     lockout guard, and per-frontier recovery circuit breaker) so autonomous recovery can
     NEVER bypass lockout protection or enter an infinite retry loop.
  3. Maps the halt deterministically to a concrete remediation playbook executed by R.2
     (`troubleshoot_recovery`) and handed back to G3.1 (`frame_acquire`) by R.3
     (`auto_resume_handoff`).
"""

from __future__ import annotations

import time
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from dag_nodes.base import BaseDagNode, DagBlackboard, NodeExecutionResult
from services import state
from services.adb_service import get_teams_pin_lockout_guard

NON_RECOVERABLE_STOP_REASONS = frozenset({
    "stopped_by_user",
    "project_deleted",
    "teams_pin_lockout_protected",
    "teams_incorrect_pin",
    "teams_pin_lockout",
    "user_stopped",
    "cancelled",
})

GENERIC_HALT_MESSAGES = frozenset({
    "",
    "capture pipeline halted unexpectedly before completing",
    "pipeline halted unexpectedly",
    "g3 interrupted before eof",
})


def classify_pipeline_halt(
    *,
    halt_reason: str = "",
    stop_reason: str = "",
    halted_node_id: str = "",
    halted_group_id: str = "",
    exception_type: str = "",
    exception_message: str = "",
    user_stopped: bool = False,
    project_deleted: bool = False,
    lockout_protected: bool = False,
    teams_pin_guard: Optional[Dict[str, Any]] = None,
    frontier_line: int = 0,
    target_total_lines: int = 0,
    gap_ranges: Optional[List[Any]] = None,
    capture_loop_dropped: bool = False,
    last_result_status: str = "",
) -> Dict[str, Any]:
    """
    Deterministically classifies an unexpected pipeline halt into a remediation playbook
    and synthesizes an exact, non-generic root-cause summary.
    """
    hr = str(halt_reason or "").strip()
    sr = str(stop_reason or "").strip()
    sr_low = sr.lower()
    nid = str(halted_node_id or "").strip() or "frame_acquire"
    gid = str(halted_group_id or "").strip() or "part_capture_alignment"
    exc_t = str(exception_type or "").strip()
    exc_m = str(exception_message or "").strip()
    pin_g = dict(teams_pin_guard or {})
    pin_locked = bool(lockout_protected or pin_g.get("locked"))
    gaps = list(gap_ranges or [])
    f_line = max(0, int(frontier_line or 0))
    t_lines = max(0, int(target_total_lines or 0))

    # Build exact, informative root cause (never blank!)
    parts_cause: List[str] = []
    if exc_t:
        parts_cause.append(f"{exc_t}: {exc_m}" if exc_m else exc_t)
    elif hr and hr.lower() not in GENERIC_HALT_MESSAGES:
        parts_cause.append(hr)
    if sr and sr_low not in ("", "none") and sr.lower() not in " ".join(parts_cause).lower():
        parts_cause.append(f"stop_reason={sr}")
    if not parts_cause:
        if capture_loop_dropped:
            parts_cause.append(
                f"Capture worker exited unexpectedly at Ln {f_line:,}/{t_lines:,} (loop flag dropped without operator stop)"
                if t_lines > 0
                else f"Capture worker exited unexpectedly at Ln {f_line:,} (loop flag dropped without operator stop)"
            )
        elif last_result_status and last_result_status.lower() not in ("", "idle", "success"):
            parts_cause.append(f"Capture step returned status='{last_result_status}' on {nid} at Ln {f_line:,}")
        else:
            parts_cause.append(
                f"Unexpected capture exit on {nid} at Ln {f_line:,}/{t_lines:,}"
                if t_lines > 0
                else f"Unexpected capture exit on {nid}"
            )
    exact_root_cause = " | ".join(parts_cause)[:280]

    # Compute optimal target resume line (first gap if at EOF with internal gaps, else frontier + 1)
    resume_target_line = max(1, f_line + 1)
    if gaps and (t_lines <= 0 or f_line >= max(1, t_lines - 4)):
        try:
            first_lo = int(gaps[0][0] if isinstance(gaps[0], (list, tuple)) else gaps[0])
            if 0 < first_lo < max(f_line, t_lines):
                resume_target_line = max(1, first_lo - 2)
        except Exception:
            pass
    elif t_lines > 0:
        resume_target_line = min(resume_target_line, t_lines)

    # ── HARD NON-RECOVERABLE GATES (NEVER BYPASSED) ──
    if user_stopped or sr_low in ("stopped_by_user", "user_stopped", "cancelled"):
        return {
            "recoverable": False,
            "classification": "operator_stopped",
            "remediation_playbook": "unrecoverable",
            "exact_root_cause": "Stopped manually by operator",
            "halted_node_id": nid,
            "halted_group_id": gid,
            "resume_target_line": resume_target_line,
            "recommended_actions": ["No auto-recovery — operator stopped pipeline"],
            "lockout_protected": False,
        }
    if project_deleted or sr_low == "project_deleted":
        return {
            "recoverable": False,
            "classification": "project_deleted",
            "remediation_playbook": "unrecoverable",
            "exact_root_cause": "Target project was deleted",
            "halted_node_id": nid,
            "halted_group_id": gid,
            "resume_target_line": resume_target_line,
            "recommended_actions": ["No auto-recovery — project deleted"],
            "lockout_protected": False,
        }
    if pin_locked or sr_low in ("teams_pin_lockout_protected", "teams_incorrect_pin", "teams_pin_lockout"):
        pin_detail = str(pin_g.get("failure_reason") or hr or "Teams PIN 2992 lockout guard active")
        return {
            "recoverable": False,
            "classification": "teams_pin_lockout",
            "remediation_playbook": "pin_lockout_protected",
            "exact_root_cause": pin_detail[:260],
            "halted_node_id": "troubleshoot_recovery",
            "halted_group_id": "troubleshooting",
            "resume_target_line": resume_target_line,
            "recommended_actions": ["Manual Teams PIN unlock required on Pixel 8 Pro to prevent corporate account lockout"],
            "lockout_protected": True,
        }

    blob = f"{sr} {hr} {exc_t} {exc_m} {nid}".lower()

    # 1. ADB / External Display disconnection or empty screenshot stall
    if any(
        kw in blob
        for kw in (
            "empty_screenshot",
            "screenshot_unavailable",
            "no active android device",
            "device offline",
            "unauthorized",
            "adb",
            "display_id",
            "broken pipe",
            "connection refused",
            "device not found",
        )
    ):
        return {
            "recoverable": True,
            "classification": "adb_display_lost",
            "remediation_playbook": "adb_display_lost",
            "exact_root_cause": exact_root_cause,
            "halted_node_id": nid,
            "halted_group_id": gid,
            "resume_target_line": resume_target_line,
            "recommended_actions": [
                "Reconnect wireless ADB & wake Phone Display #0 (PIN 1213)",
                "Re-detect external desktop display ID & verify Teams window",
                f"Realign viewport to Ln {resume_target_line:,} and resume G3.1",
            ],
            "lockout_protected": False,
        }

    # 2. Wrong file open / Teams folder view / _map.md open instead of target part / non-editor bright screen
    if any(
        kw in blob
        for kw in (
            "wrong_file_open_map_not_part",
            "folder view",
            "consolidated map",
            "instead of target part",
            "_map.md",
            "bright_non_editor_0gutter_rejected",
            "wrong file",
            "markdown editor not open",
            "failed to open part",
            "failed to open target part",
            "switching to",
        )
    ):
        return {
            "recoverable": True,
            "classification": "wrong_file_or_folder_view",
            "remediation_playbook": "wrong_file_or_folder_view",
            "exact_root_cause": exact_root_cause,
            "halted_node_id": nid,
            "halted_group_id": gid,
            "resume_target_line": resume_target_line,
            "recommended_actions": [
                "Verify Teams auth & desktop surface (guarded 1x PIN 2992 breaker)",
                "Leave folder/_map.md view and open exact target part .md in Fullscreen + Edit + Dark Mode",
                f"Realign viewport to Ln {resume_target_line:,} and resume G3.1",
            ],
            "lockout_protected": False,
        }

    # 3. Auth screen / Blank white Teams desktop / Corporate Portal prompt
    if any(
        kw in blob
        for kw in (
            "blank white",
            "blank_white",
            "corporate portal",
            "fingerprint",
            "biometric",
            "keyguard",
            "lockscreen",
            "auth screen",
            "tracking lost",
            "tracking_lost",
            "teams pin",
        )
    ):
        return {
            "recoverable": True,
            "classification": "auth_or_blank_desktop",
            "remediation_playbook": "auth_or_blank_desktop",
            "exact_root_cause": exact_root_cause,
            "halted_node_id": nid,
            "halted_group_id": gid,
            "resume_target_line": resume_target_line,
            "recommended_actions": [
                "Inspect Phone Display #0 & Desktop for Corporate Portal / Teams auth",
                "Run guarded single-attempt PIN 2992 breaker & restore editor surface",
                f"Realign viewport to Ln {resume_target_line:,} and resume G3.1",
            ],
            "lockout_protected": False,
        }

    # 4. Pre-OCR 0-Gap Gate / Target Line Gate / Unclosed capture or wrap gap
    if gaps or any(
        kw in blob
        for kw in (
            "unclosed_capture_gap",
            "unclosed_wrap_text_gap",
            "0-gap gate blocked",
            "target line gate blocked",
            "not_at_line_1",
            "pre_save_top_not_line_1",
            "missing lines",
        )
    ):
        return {
            "recoverable": True,
            "classification": "gap_or_target_gate_blocked",
            "remediation_playbook": "gap_or_target_gate_blocked",
            "exact_root_cause": exact_root_cause,
            "halted_node_id": nid,
            "halted_group_id": gid,
            "resume_target_line": resume_target_line,
            "recommended_actions": [
                "Verify target part .md is open, maximized (□), and focused",
                f"Navigate directly to missing gap / frontier Ln {resume_target_line:,}",
                "Resume G3.1 capture & 0-Gap Gate verification",
            ],
            "lockout_protected": False,
        }

    # 5. Unhandled worker exception / preemption / SQLite transient error
    if exc_t or any(
        kw in blob
        for kw in (
            "preempted",
            "exception",
            "traceback",
            "sqlite",
            "database is locked",
            "timeout",
            "timed out",
            "busy",
            "runtimeerror",
            "oserror",
            "httpexception",
        )
    ):
        return {
            "recoverable": True,
            "classification": "transient_worker_exception",
            "remediation_playbook": "transient_worker_exception",
            "exact_root_cause": exact_root_cause,
            "halted_node_id": nid,
            "halted_group_id": gid,
            "resume_target_line": resume_target_line,
            "recommended_actions": [
                "Reset stale/preempted G3 node flags & restore clean editor focus",
                "Verify target part .md & line/wrap tracking health",
                f"Realign viewport to Ln {resume_target_line:,} and resume G3.1",
            ],
            "lockout_protected": False,
        }

    # 6. Spurious capture_loop_running drop / opaque halt with healthy or idle nodes
    if capture_loop_dropped or hr.lower() in GENERIC_HALT_MESSAGES:
        return {
            "recoverable": True,
            "classification": "spurious_loop_drop",
            "remediation_playbook": "spurious_loop_drop",
            "exact_root_cause": exact_root_cause,
            "halted_node_id": nid,
            "halted_group_id": gid,
            "resume_target_line": resume_target_line,
            "recommended_actions": [
                "Verify ADB/display, target part .md file, and editor surface health",
                "Clear stale HALTED / loop-flag state",
                f"Realign viewport to Ln {resume_target_line:,} and resume G3.1",
            ],
            "lockout_protected": False,
        }

    # 7. Viewport stall / consecutive duplicate viewport / unreadable gutter / frontier regression
    return {
        "recoverable": True,
        "classification": "viewport_or_gutter_stall",
        "remediation_playbook": "viewport_or_gutter_stall",
        "exact_root_cause": exact_root_cause,
        "halted_node_id": nid,
        "halted_group_id": gid,
        "resume_target_line": resume_target_line,
        "recommended_actions": [
            "Dismiss ANR/modals/IME, maximize via □, and tap inner editor canvas",
            "Re-verify target part .md file and line/wrap tracking",
            f"Realign viewport to Ln {resume_target_line:,} and resume G3.1",
        ],
        "lockout_protected": False,
    }


def evaluate_recovery_circuit_breaker(
    *,
    project_id: str,
    frontier_line: int,
    max_per_frontier: int = 3,
    max_total_per_part: int = 12,
    cooldown_seconds: float = 0.0,
    now_mono: Optional[float] = None,
    record_attempt: bool = True,
) -> Dict[str, Any]:
    """
    Bounded per-session circuit breaker persisted in `state.orchestration_state["halt_recovery_breaker"]`.
    - Resets consecutive zero-progress retries automatically whenever `frontier_line` advances or
      the active project changes.
    - Prevents infinite recovery loops when a genuine hardware/UI block prevents forward progress.
    """
    t_now = time.monotonic() if now_mono is None else float(now_mono)
    pid = str(project_id or "").strip()
    f_line = max(0, int(frontier_line or 0))
    max_pf = max(0, int(max_per_frontier))
    max_tp = max(1, int(max_total_per_part))
    cd_s = max(0.0, float(cooldown_seconds or 0.0))

    raw_b = state.orchestration_state.get("halt_recovery_breaker")
    breaker: Dict[str, Any] = dict(raw_b) if isinstance(raw_b, dict) else {}

    prev_pid = str(breaker.get("project_id") or "")
    prev_frontier = int(breaker.get("last_frontier_line") or 0)
    zero_prog_attempts = int(breaker.get("zero_progress_attempts") or 0)
    total_part_attempts = int(breaker.get("total_part_attempts") or 0)
    last_attempt_mono = float(breaker.get("last_attempt_mono") or 0.0)

    if pid and pid != prev_pid:
        zero_prog_attempts = 0
        total_part_attempts = 0
        prev_frontier = f_line
        last_attempt_mono = 0.0
    elif f_line > prev_frontier:
        # Forward progress made since last incident -> reset zero-progress counter!
        zero_prog_attempts = 0
        prev_frontier = f_line

    if cd_s > 0.0 and last_attempt_mono > 0.0 and (t_now - last_attempt_mono) < cd_s:
        rem_s = round(cd_s - (t_now - last_attempt_mono), 1)
        return {
            "allowed": False,
            "tripped": False,
            "cooldown_active": True,
            "cooldown_remaining_s": rem_s,
            "zero_progress_attempts": zero_prog_attempts,
            "max_per_frontier": max_pf,
            "total_part_attempts": total_part_attempts,
            "max_total_per_part": max_tp,
            "frontier_line": f_line,
            "reason": f"Recovery cooldown active ({rem_s}s remaining) at frontier Ln {f_line:,}",
        }

    if max_pf <= 0 or zero_prog_attempts >= max_pf:
        breaker.update({
            "project_id": pid,
            "last_frontier_line": f_line,
            "zero_progress_attempts": zero_prog_attempts,
            "total_part_attempts": total_part_attempts,
            "tripped": True,
            "tripped_at_iso": datetime.now().isoformat(),
        })
        state.orchestration_state["halt_recovery_breaker"] = breaker
        return {
            "allowed": False,
            "tripped": True,
            "cooldown_active": False,
            "cooldown_remaining_s": 0.0,
            "zero_progress_attempts": zero_prog_attempts,
            "max_per_frontier": max_pf,
            "total_part_attempts": total_part_attempts,
            "max_total_per_part": max_tp,
            "frontier_line": f_line,
            "reason": (
                f"Circuit breaker tripped after {zero_prog_attempts}/{max_pf} zero-progress remediation "
                f"cycles at frontier Ln {f_line:,}"
            ),
        }

    if total_part_attempts >= max_tp:
        breaker.update({
            "project_id": pid,
            "last_frontier_line": f_line,
            "zero_progress_attempts": zero_prog_attempts,
            "total_part_attempts": total_part_attempts,
            "tripped": True,
            "tripped_at_iso": datetime.now().isoformat(),
        })
        state.orchestration_state["halt_recovery_breaker"] = breaker
        return {
            "allowed": False,
            "tripped": True,
            "cooldown_active": False,
            "cooldown_remaining_s": 0.0,
            "zero_progress_attempts": zero_prog_attempts,
            "max_per_frontier": max_pf,
            "total_part_attempts": total_part_attempts,
            "max_total_per_part": max_tp,
            "frontier_line": f_line,
            "reason": (
                f"Circuit breaker tripped after {total_part_attempts}/{max_tp} total remediation "
                f"cycles on this part (frontier Ln {f_line:,})"
            ),
        }

    if record_attempt:
        zero_prog_attempts += 1
        total_part_attempts += 1
        breaker.update({
            "project_id": pid,
            "last_frontier_line": f_line,
            "zero_progress_attempts": zero_prog_attempts,
            "total_part_attempts": total_part_attempts,
            "last_attempt_mono": t_now,
            "last_attempt_iso": datetime.now().isoformat(),
            "tripped": False,
        })
        state.orchestration_state["halt_recovery_breaker"] = breaker

    return {
        "allowed": True,
        "tripped": False,
        "cooldown_active": False,
        "cooldown_remaining_s": 0.0,
        "zero_progress_attempts": zero_prog_attempts,
        "max_per_frontier": max_pf,
        "total_part_attempts": total_part_attempts,
        "max_total_per_part": max_tp,
        "frontier_line": f_line,
        "reason": f"Auto-remediation cycle {zero_prog_attempts}/{max_pf} approved at frontier Ln {f_line:,}",
    }


def reset_recovery_circuit_breaker(project_id: Optional[str] = None, frontier_line: int = 0) -> None:
    state.orchestration_state["halt_recovery_breaker"] = {
        "project_id": str(project_id or ""),
        "last_frontier_line": max(0, int(frontier_line or 0)),
        "zero_progress_attempts": 0,
        "total_part_attempts": 0,
        "last_attempt_mono": 0.0,
        "tripped": False,
    }


class HaltDiagnosticsNode(BaseDagNode):
    step = "R.1"
    id = "halt_diagnostics"
    node_id = "halt_diagnostics"
    title = "R.1 Halt Diagnostics & Circuit Breaker"
    short_name = "Halt Classifier"
    category = "troubleshooting"
    accent_color = "#f59e0b"
    default_position = {"x": 1246.0, "y": 556.0}
    default_config = {
        "max_auto_remediations_per_frontier": 3,
        "max_total_remediations_per_part": 12,
        "remediation_cooldown_seconds": 45,
    }
    config = default_config.copy()

    async def execute_core(self, blackboard: DagBlackboard) -> NodeExecutionResult:
        t0 = time.perf_counter()
        cfg = {**self.default_config, **(self.get_config() or {}), **(blackboard.config or {})}
        payload = dict(blackboard.payload or {})
        orch = state.orchestration_state

        pid = str(payload.get("project_id") or state.get_current_project_id() or "")
        frontier_line = int(
            payload.get("frontier_line")
            or state.latest_telemetry.get("current_bottom_line")
            or 0
        )
        target_total_lines = int(
            payload.get("target_total_lines")
            or state.latest_telemetry.get("target_total_lines")
            or 0
        )
        enforce_cooldown = bool(payload.get("enforce_cooldown", False))
        cooldown_s = float(cfg.get("remediation_cooldown_seconds", 45) or 0.0) if enforce_cooldown else 0.0
        max_pf = int(payload.get("max_auto_remediations_per_frontier", cfg.get("max_auto_remediations_per_frontier", 3)))
        max_tp = int(payload.get("max_total_remediations_per_part", cfg.get("max_total_remediations_per_part", 12)))

        pin_guard = get_teams_pin_lockout_guard()
        diag = classify_pipeline_halt(
            halt_reason=str(payload.get("halt_reason") or orch.get("halt_reason") or ""),
            stop_reason=str(payload.get("stop_reason") or ""),
            halted_node_id=str(payload.get("halted_node_id") or orch.get("halted_node_id") or "frame_acquire"),
            halted_group_id=str(payload.get("halted_group_id") or orch.get("halted_group_id") or "part_capture_alignment"),
            exception_type=str(payload.get("exception_type") or ""),
            exception_message=str(payload.get("exception_message") or ""),
            user_stopped=bool(payload.get("user_stopped") or orch.get("user_stopped_pipeline") or orch.get("scan_aborted")),
            project_deleted=bool(payload.get("project_deleted") or (pid and state.is_project_id_deleted(pid))),
            lockout_protected=bool(payload.get("lockout_protected") or pin_guard.get("locked") or orch.get("teams_pin_incorrect_halted")),
            teams_pin_guard=pin_guard,
            frontier_line=frontier_line,
            target_total_lines=target_total_lines,
            gap_ranges=payload.get("gap_ranges"),
            capture_loop_dropped=bool(payload.get("capture_loop_dropped", False)),
            last_result_status=str(payload.get("last_result_status") or ""),
        )

        breaker = (
            evaluate_recovery_circuit_breaker(
                project_id=pid,
                frontier_line=frontier_line,
                max_per_frontier=max_pf,
                max_total_per_part=max_tp,
                cooldown_seconds=cooldown_s,
                record_attempt=bool(payload.get("record_attempt", True)),
            )
            if diag["recoverable"]
            else {
                "allowed": False,
                "tripped": False,
                "cooldown_active": False,
                "cooldown_remaining_s": 0.0,
                "zero_progress_attempts": 0,
                "max_per_frontier": max_pf,
                "total_part_attempts": 0,
                "max_total_per_part": max_tp,
                "frontier_line": frontier_line,
                "reason": diag["exact_root_cause"],
            }
        )

        can_remediate = bool(diag["recoverable"] and breaker["allowed"])
        dur_ms = max(1, int((time.perf_counter() - t0) * 1000))
        summary = (
            f"R.1 Classified '{diag['classification']}' ({breaker['zero_progress_attempts']}/{breaker['max_per_frontier']} @ Ln {frontier_line:,}) -> Playbook: {diag['remediation_playbook']}"
            if can_remediate
            else f"R.1 Blocked auto-remediation ({diag['classification']}): {breaker['reason']}"
        )

        nd = state.dag_state.setdefault("nodes", {}).setdefault("halt_diagnostics", {})
        nd.update({
            "status": "completed" if can_remediate else ("idle" if breaker.get("cooldown_active") else "error"),
            "is_active": False,
            "classification": diag["classification"],
            "remediation_playbook": diag["remediation_playbook"],
            "exact_root_cause": diag["exact_root_cause"],
            "recoverable": diag["recoverable"],
            "can_remediate": can_remediate,
            "lockout_protected": bool(diag.get("lockout_protected")),
            "resume_target_line": diag["resume_target_line"],
            "circuit_breaker": breaker,
            "recommended_actions": diag["recommended_actions"],
            "evaluator": "Halt Root-Cause Classifier & Circuit Breaker",
            "telemetry_insight": summary,
            "error": None if (can_remediate or breaker.get("cooldown_active")) else breaker["reason"],
            "duration_ms": dur_ms,
            "finished_at": datetime.now().strftime("%H:%M:%S"),
        })

        if can_remediate:
            try:
                state.record_diagnostics_trace_event(
                    event_type="LOOP_AUTO_RECOVERY_STARTED",
                    node_id=diag["halted_node_id"],
                    target_top_line=diag["resume_target_line"],
                    reason=f"[{diag['classification']}] {diag['exact_root_cause']}",
                    recovery_action=f"R.1->R.2->R.3 playbook '{diag['remediation_playbook']}' ({breaker['zero_progress_attempts']}/{breaker['max_per_frontier']})",
                )
            except Exception:
                pass

        await state.ws_manager.broadcast({
            "type": "dag_updated",
            "node_id": "halt_diagnostics",
            "dag": state.dag_state,
            "telemetry": state.latest_telemetry,
        })

        return NodeExecutionResult(
            status="success" if can_remediate else "error",
            node_id=self.node_id,
            message=summary,
            error=None if can_remediate else breaker["reason"],
            data={
                **diag,
                "can_remediate": can_remediate,
                "circuit_breaker": breaker,
                "cooldown_active": bool(breaker.get("cooldown_active")),
            },
        )
