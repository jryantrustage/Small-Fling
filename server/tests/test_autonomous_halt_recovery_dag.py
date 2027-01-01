import asyncio
import copy
import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

SERVER_DIR = Path(__file__).resolve().parent.parent
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

import db
from dag_nodes.halt_diagnostics_node import (
    classify_pipeline_halt,
    evaluate_recovery_circuit_breaker,
    reset_recovery_circuit_breaker,
)
from dag_nodes.registry import node_registry
from routers import dag_helpers as dh
from services import dag_catalog_service as dcs
from services import device_monitor_service as dms
from services import state


@pytest.fixture
def isolated_halt_env(tmp_path, monkeypatch):
    orig_running = state.capture_loop_running
    orig_pid = state.get_current_project_id()
    orig_orch = copy.deepcopy(state.orchestration_state)
    orig_tel = copy.deepcopy(state.latest_telemetry)
    orig_dag = copy.deepcopy(state.dag_state)
    test_db = tmp_path / "test_halt_recovery.db"
    monkeypatch.setattr(db, "DB_PATH", test_db)
    monkeypatch.setattr(state, "FRAMES_DIR", tmp_path / "frames")
    state.FRAMES_DIR.mkdir(parents=True, exist_ok=True)
    db.init_db()
    dcs.apply_sql_scripts(force=True)
    state.capture_loop_running = False
    state.orchestration_state.update({
        "status": "IDLE",
        "pipeline_halted_unexpectedly": False,
        "manual_attention_required": False,
        "halt_reason": None,
        "halted_node_id": None,
        "halted_group_id": None,
        "user_stopped_pipeline": False,
        "scan_aborted": False,
        "teams_pin_incorrect_halted": False,
        "teams_pin_lockout_guard": {"locked": False, "attempts_this_incident": 0, "max_auto_attempts": 1},
    })
    reset_recovery_circuit_breaker("", 0)
    try:
        yield test_db
    finally:
        state.capture_loop_running = orig_running
        state.active_project_id = orig_pid
        state.orchestration_state.clear()
        state.orchestration_state.update(orig_orch)
        state.latest_telemetry.clear()
        state.latest_telemetry.update(orig_tel)
        state.dag_state.clear()
        state.dag_state.update(orig_dag)


def test_sql_migration_005_and_registry_expose_r1_r2_r3_closed_loop(isolated_halt_env):
    catalog = dcs.get_dag_catalog()
    r_grp = catalog["groups"]["troubleshooting"]
    assert r_grp["execution_strategy"] == "autonomous_halt_recovery"
    assert r_grp["nodes"] == ["halt_diagnostics", "troubleshoot_recovery", "auto_resume_handoff"]

    edge_ids = {e["id"] for e in catalog["edges"]}
    assert "frame_acquire->halt_diagnostics" in edge_ids
    assert "halt_diagnostics->troubleshoot_recovery" in edge_ids
    assert "troubleshoot_recovery->auto_resume_handoff" in edge_ids
    assert "auto_resume_handoff->frame_acquire" in edge_ids

    # Auto-discovered BaseDagNode subclasses in NodeRegistry
    assert node_registry.get_node("halt_diagnostics") is not None
    assert node_registry.get_node("r1") is node_registry.get_node("halt_diagnostics")
    assert node_registry.get_node("troubleshoot_recovery") is not None
    assert node_registry.get_node("auto_resume_handoff") is not None
    assert node_registry.get_node("r3") is node_registry.get_node("auto_resume_handoff")


def test_classify_pipeline_halt_covers_all_playbooks_and_safety_gates():
    # 1. Opaque generic halt -> spurious_loop_drop with concrete non-generic root cause
    c_spurious = classify_pipeline_halt(
        halt_reason="Capture pipeline halted unexpectedly before completing",
        halted_node_id="frame_acquire",
        frontier_line=11844,
        target_total_lines=29052,
        capture_loop_dropped=True,
    )
    assert c_spurious["recoverable"] is True
    assert c_spurious["remediation_playbook"] == "spurious_loop_drop"
    assert "11,844" in c_spurious["exact_root_cause"]
    assert c_spurious["resume_target_line"] == 11845

    # 2. Teams folder view open instead of target part -> wrong_file_or_folder_view
    c_folder = classify_pipeline_halt(
        halt_reason="Cannot proceed with part capture: Teams folder view is open instead of target part 'DIXUI_impact_part8.md'",
        stop_reason="wrong_file_open_map_not_part",
        frontier_line=0,
        target_total_lines=15464,
    )
    assert c_folder["recoverable"] is True
    assert c_folder["remediation_playbook"] == "wrong_file_or_folder_view"

    # 3. ADB / empty screenshot drop -> adb_display_lost
    c_adb = classify_pipeline_halt(
        stop_reason="empty_screenshot_stall",
        halt_reason="ADB device offline",
        frontier_line=500,
        target_total_lines=5000,
    )
    assert c_adb["recoverable"] is True
    assert c_adb["remediation_playbook"] == "adb_display_lost"

    # 4. EOF reached with internal gap -> gap_or_target_gate_blocked aiming straight at gap_lo - 2
    c_gap = classify_pipeline_halt(
        halt_reason="G3 0-Gap Gate BLOCKED (1 gap)",
        frontier_line=29052,
        target_total_lines=29052,
        gap_ranges=[(12400, 12420)],
    )
    assert c_gap["recoverable"] is True
    assert c_gap["remediation_playbook"] == "gap_or_target_gate_blocked"
    assert c_gap["resume_target_line"] == 12398

    # 5. Unhandled exception -> transient_worker_exception with exact class & message
    c_exc = classify_pipeline_halt(
        exception_type="RuntimeError",
        exception_message="socket reset during screencap",
        halted_node_id="frame_acquire",
        frontier_line=4000,
        target_total_lines=10000,
    )
    assert c_exc["recoverable"] is True
    assert c_exc["remediation_playbook"] == "transient_worker_exception"
    assert "RuntimeError: socket reset during screencap" in c_exc["exact_root_cause"]

    # 6. Hard safety gates: user stop, deleted project, Teams PIN 2992 lockout
    assert classify_pipeline_halt(user_stopped=True)["recoverable"] is False
    assert classify_pipeline_halt(project_deleted=True)["recoverable"] is False
    c_pin = classify_pipeline_halt(
        lockout_protected=True,
        teams_pin_guard={"locked": True, "failure_reason": "Incorrect PIN after 1 try"},
    )
    assert c_pin["recoverable"] is False
    assert c_pin["lockout_protected"] is True
    assert c_pin["remediation_playbook"] == "pin_lockout_protected"


def test_circuit_breaker_trips_at_same_frontier_and_resets_on_forward_progress(isolated_halt_env):
    r1 = evaluate_recovery_circuit_breaker(project_id="p_common2", frontier_line=11844, max_per_frontier=3)
    r2 = evaluate_recovery_circuit_breaker(project_id="p_common2", frontier_line=11844, max_per_frontier=3)
    r3 = evaluate_recovery_circuit_breaker(project_id="p_common2", frontier_line=11844, max_per_frontier=3)
    r4 = evaluate_recovery_circuit_breaker(project_id="p_common2", frontier_line=11844, max_per_frontier=3)
    assert (r1["allowed"], r2["allowed"], r3["allowed"], r4["allowed"]) == (True, True, True, False)
    assert r4["tripped"] is True

    # Advancing frontier resets zero-progress counter automatically!
    r5 = evaluate_recovery_circuit_breaker(project_id="p_common2", frontier_line=11880, max_per_frontier=3)
    assert r5["allowed"] is True
    assert r5["zero_progress_attempts"] == 1
    assert r5["tripped"] is False


def test_worker_auto_remediates_unhandled_g3_exception_via_r1_r2_r3_and_completes(isolated_halt_env):
    """
    Reproduces the exact 'Capture pipeline halted unexpectedly before completing' failure:
    G3 throws an unhandled RuntimeError on attempt 1 -> worker catches it, executes
    R.1 (halt_diagnostics) -> R.2 (troubleshoot_recovery) -> R.3 (auto_resume_handoff),
    and retries G3 on attempt 2 to clean completion with ZERO SEVERE halt alert!
    """
    proj = db.create_project("CommonUI_develop_part2", description="Part 2 of 9", target_total_lines=29052)
    pid = proj["id"]
    db.activate_project(pid)
    state.active_project_id = pid
    state.latest_telemetry["current_bottom_line"] = 11844
    state.latest_telemetry["target_total_lines"] = 29052

    g3_calls = {"n": 0}
    r_nodes_executed = []

    async def fake_g3(*args, **kwargs):
        g3_calls["n"] += 1
        if g3_calls["n"] == 1:
            raise RuntimeError("Transient ADB broken pipe mid-capture")
        return {
            "status": "success",
            "group": "part_capture_alignment",
            "project_id": pid,
            "pre_ocr_gate_passed": True,
            "eof_reached": True,
            "target_assurance": {"max_frame_bottom": 29052, "effective_target_lines": 29052, "frame_coverage_assured": True},
        }

    orig_call_node = dh._call_run_single_dag_node

    async def spy_call_node(node_id, opts=None):
        r_nodes_executed.append(node_id)
        return await orig_call_node(node_id, opts)

    halt_notify = AsyncMock()

    async def _run():
        with patch.object(dh, "get_active_adb_serial", AsyncMock(return_value="mock_serial")), \
             patch.object(dh, "detect_external_display_id", AsyncMock(return_value=0)), \
             patch.object(dh, "_ensure_g1_map_integrity_or_auto_heal", AsyncMock(return_value=None)), \
             patch.object(dh, "execute_dag_group_capture_alignment", side_effect=fake_g3), \
             patch.object(dh, "_call_run_single_dag_node", side_effect=spy_call_node), \
             patch.object(dh, "emit_dag_telemetry_event", AsyncMock(return_value=None)), \
             patch.object(dms, "notify_pipeline_halted_immediately", halt_notify), \
             patch.object(state.ws_manager, "broadcast", AsyncMock(return_value=None)):
            return await dh.run_decoupled_continuous_part_worker(
                serial="mock_serial",
                project_id=pid,
                payload={"capture_all_parts_before_ocr": False, "max_auto_heal_resume_cycles": 3},
            )

    res = asyncio.run(_run())
    assert res["status"] == "success"
    assert g3_calls["n"] == 2
    assert r_nodes_executed == ["halt_diagnostics", "troubleshoot_recovery", "auto_resume_handoff"]
    assert halt_notify.await_count == 0
    assert state.orchestration_state.get("pipeline_halted_unexpectedly") is False
    assert state.dag_state["nodes"]["halt_diagnostics"]["classification"] == "adb_display_lost"
    assert "RuntimeError" in state.dag_state["nodes"]["halt_diagnostics"]["exact_root_cause"]


def test_r_dag_respects_teams_pin_lockout_and_skips_r3(isolated_halt_env):
    """If R.2 trips Teams PIN 2992 lockout guard, R.3 MUST NOT execute and lockout_protected=True is returned."""
    proj = db.create_project("CommonUI_develop_part2", description="Part 2 of 9", target_total_lines=29052)
    pid = proj["id"]
    db.activate_project(pid)
    state.active_project_id = pid

    nodes_called = []
    orig_call_node = dh._call_run_single_dag_node

    async def fake_call_node(node_id, opts=None):
        nodes_called.append(node_id)
        if node_id == "troubleshoot_recovery":
            return {
                "status": "error",
                "lockout_protected": True,
                "error": "Teams rejected PIN 2992 ('Incorrect PIN') — lockout guard tripped",
                "data": {"lockout_protected": True, "recovered": False},
            }
        return await orig_call_node(node_id, opts)

    async def _run():
        with patch.object(dh, "get_active_adb_serial", AsyncMock(return_value="mock_serial")), \
             patch.object(dh, "detect_external_display_id", AsyncMock(return_value=0)), \
             patch.object(dh, "_call_run_single_dag_node", side_effect=fake_call_node), \
             patch.object(state.ws_manager, "broadcast", AsyncMock(return_value=None)):
            return await dh.execute_dag_group_halt_remediation(
                serial="mock_serial",
                payload={
                    "project_id": pid,
                    "halt_reason": "Blank white Teams Corporate Portal screen",
                    "frontier_line": 11844,
                    "target_total_lines": 29052,
                },
            )

    res = asyncio.run(_run())
    assert res["recovered"] is False
    assert res["lockout_protected"] is True
    assert nodes_called == ["halt_diagnostics", "troubleshoot_recovery"]


def test_watchdog_auto_remediates_halted_stage2_session_and_honors_user_stop(isolated_halt_env):
    """
    Simulates Stage 2 sitting in HALTED with 'Capture pipeline halted unexpectedly before completing':
    - Watchdog triggers R.1 -> R.2 -> R.3 automatically and notifies Pixel 10 of recovery.
    - When `user_stopped_pipeline=True`, watchdog MUST NOT auto-remediate.
    """
    proj = db.create_project("CommonUI_develop_part2", description="Part 2 of 9", target_total_lines=29052)
    pid = proj["id"]
    db.activate_project(pid)
    state.active_project_id = pid
    state.orchestration_state.update({
        "status": "HALTED",
        "pipeline_halted_unexpectedly": True,
        "halt_reason": "Capture pipeline halted unexpectedly before completing",
        "halted_node_id": "frame_acquire",
    })

    eval_halted = {
        "pipeline_halted": True,
        "is_running": False,
        "project_id": pid,
        "part_label": "Part 2/9",
        "halt_error": "Capture pipeline halted unexpectedly before completing",
        "halted_node_id": "frame_acquire",
        "frontier_line": 11844,
        "target_total_lines": 29052,
    }

    fake_remediate = AsyncMock(return_value={
        "status": "success",
        "recovered": True,
        "worker_spawned": True,
        "classification": "spurious_loop_drop",
        "remediation_playbook": "spurious_loop_drop",
        "resume_target_line": 11845,
        "message": "R.3 Auto-Recovered spurious_loop_drop -> Resuming G3.1 at Ln 11,845",
    })
    fake_push = AsyncMock(return_value={"status": "ok"})

    async def _run_auto():
        with patch.object(dh, "execute_dag_group_halt_remediation", fake_remediate), \
             patch.object(dms, "send_status_update_to_secondary", fake_push):
            return await dms._try_watchdog_auto_remediate_halted_session(
                eval_halted,
                session_id="sess_stage2",
                primary_serial="mock_serial",
                secondary_serial="pixel10_serial",
            )

    out = asyncio.run(_run_auto())
    assert out is not None and out["recovered"] is True
    assert fake_remediate.await_count == 1
    assert fake_push.await_count == 1

    # Now verify operator stop blocks watchdog auto-remediation completely
    state.orchestration_state["user_stopped_pipeline"] = True
    fake_remediate.reset_mock()
    out_stopped = asyncio.run(_run_auto())
    assert out_stopped is None
    assert fake_remediate.await_count == 0
