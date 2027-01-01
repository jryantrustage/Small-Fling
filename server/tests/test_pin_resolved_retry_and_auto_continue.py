"""
Regression & E2E verification for:
  1. Passive read-only resolution watcher (`_try_auto_continue_after_manual_pin_resolution`):
     - While Teams PIN lockout guard is tripped ('Incorrect PIN' — e.g. concurrent typing collision),
       automated PIN entry stays strictly locked with ZERO HID keystrokes/taps sent.
     - If desktop still displays 'Incorrect PIN', watcher stays safely locked (`waiting_manual_pin`)
       and does NOT resume.
     - The instant the operator finishes entering the PIN manually on Pixel 8 and the live Markdown
       editor is visible again, the passive watcher clears the PIN lockout guard, clears HALTED flags,
       clears Pixel 10 stall alerts, and hands off to R.3 (`auto_resume_handoff`) to resume G3!
     - Respects `user_stopped_pipeline` (never auto-continues if the operator clicked Stop).
  2. Explicit one-tap Retry & Continue DAG (`retry_and_continue_dag_after_halt` +
     `POST /api/monitor/retry-continue-dag`):
     - With `verify_screen_first=True` while Teams PIN / 'Incorrect PIN' is STILL visible on Pixel 8,
       returns `status='still_locked'`, `pin_still_required=True`, and keeps the lockout guard intact
       with ZERO HID commands sent.
     - Once Teams is unlocked (or when operator clicks Force Continue with `verify_screen_first=False`),
       clears the PIN lockout guard & HALTED flags, spawns the G3 worker via R.3, sends a green
       resolution update to Pixel 10, and returns `status='resumed'`, `recovered=True`.
  3. Evaluation & Mobile Dashboard serialization exposes `pin_lockout_active`,
     `waiting_for_manual_pin_resolution`, `can_retry_continue_dag`, and `stall_source='teams_incorrect_pin'`.
"""

import asyncio
import copy
import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

SERVER_DIR = Path(__file__).resolve().parents[1]
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))


def _snapshot_state():
    from services import state
    return {
        "capture_loop_running": state.capture_loop_running,
        "orchestration_state": copy.deepcopy(state.orchestration_state),
        "dag_state": copy.deepcopy(state.dag_state),
        "latest_telemetry": copy.deepcopy(state.latest_telemetry),
        "current_project_id": state.get_current_project_id(),
    }


def _restore_state(snap):
    from services import adb_service as adb, state
    adb.reset_teams_pin_lockout_guard("test cleanup")
    state.capture_loop_running = snap["capture_loop_running"]
    state.orchestration_state.clear()
    state.orchestration_state.update(snap["orchestration_state"])
    state.dag_state.clear()
    state.dag_state.update(snap["dag_state"])
    state.latest_telemetry.clear()
    state.latest_telemetry.update(snap["latest_telemetry"])
    if snap["current_project_id"] is not None:
        state.current_project_id = snap["current_project_id"]


def _trip_pin_incorrect_state(project_id: str = "proj_pin_test"):
    from services import adb_service as adb, state
    adb._trip_teams_pin_lockout_guard(
        reason="Teams rejected PIN with 'Incorrect PIN' on single attempt (concurrent typing collision)",
        outcome="failed_pin_rejected",
        display_target="desktop",
        error_text="Incorrect PIN",
        screen_state=adb.TEAMS_SCREEN_STATE_DESKTOP_INCORRECT_PIN,
    )
    state.capture_loop_running = False
    state.orchestration_state.update({
        "status": "HALTED",
        "pipeline_halted_unexpectedly": True,
        "manual_attention_required": True,
        "teams_pin_incorrect_halted": True,
        "user_stopped_pipeline": False,
        "scan_aborted": False,
        "halted_node_id": "troubleshoot_recovery",
        "halted_group_id": "troubleshooting",
        "halt_reason": "Teams rejected PIN with 'Incorrect PIN' on single attempt",
    })
    state.dag_state.setdefault("nodes", {}).setdefault("troubleshoot_recovery", {}).update({
        "status": "error",
        "error": "Teams rejected PIN with 'Incorrect PIN'",
        "lockout_protected": True,
    })
    state.current_project_id = project_id


def test_evaluation_and_mobile_dashboard_expose_pin_lockout_metadata():
    from services import device_monitor_service as dms
    snap = _snapshot_state()
    try:
        _trip_pin_incorrect_state()
        ev = dms.evaluate_data_driven_progress(readonly=True)
        assert ev["pipeline_halted"] is True
        assert ev["status"] == "HALTED"
        assert ev["pin_lockout_active"] is True
        assert ev["waiting_for_manual_pin_resolution"] is True
        assert ev["can_retry_continue_dag"] is True
        assert ev["stall_source"] == "teams_incorrect_pin"
        assert "auto-continues" in ev["halt_action_required"].lower()

        dash = dms.get_mobile_dashboard_snapshot()
        sel = dash["selected_session"]
        assert sel["pin_lockout_active"] is True
        assert sel["waiting_for_manual_pin_resolution"] is True
        assert sel["can_retry_continue_dag"] is True
        assert sel["stall_source"] == "teams_incorrect_pin"
    finally:
        _restore_state(snap)


def test_passive_watcher_stays_locked_when_incorrect_pin_still_visible():
    from services import adb_service as adb, device_monitor_service as dms, state
    snap = _snapshot_state()
    try:
        _trip_pin_incorrect_state()
        ev = dms.evaluate_data_driven_progress(readonly=True)
        hid_spy = AsyncMock()
        r3_spy = AsyncMock()

        still_pin_probe = {
            "checked": True,
            "is_mock": False,
            "resolved": False,
            "unlocked": False,
            "auth_still_active": True,
            "incorrect_pin_visible": True,
            "editor_visible": False,
            "screen_state": adb.TEAMS_SCREEN_STATE_DESKTOP_INCORRECT_PIN,
            "gutter_bounds": [0, 0],
            "reason": "Incorrect PIN still visible",
        }

        async def _run():
            with patch.object(adb, "probe_desktop_pin_resolved_readonly", AsyncMock(return_value=still_pin_probe)), \
                 patch.object(adb, "run_adb_shell", hid_spy), \
                 patch.object(dms, "retry_and_continue_dag_after_halt", r3_spy):
                return await dms._try_auto_continue_after_manual_pin_resolution(
                    ev,
                    session_id="default",
                    primary_serial="192.168.86.98:38333",
                    secondary_serial="192.168.86.99:39039",
                    force_probe=True,
                )

        res = asyncio.run(_run())
        assert res["status"] == "waiting_manual_pin"
        assert res["recovered"] is False
        assert hid_spy.await_count == 0
        assert r3_spy.await_count == 0
        assert adb.get_teams_pin_lockout_guard()["locked"] is True
        assert state.orchestration_state["teams_pin_incorrect_halted"] is True
    finally:
        _restore_state(snap)


def test_passive_watcher_auto_continues_dag_once_editor_is_visible_again():
    import db
    from dag_nodes.base import NodeExecutionResult
    from services import adb_service as adb, device_monitor_service as dms, state
    snap = _snapshot_state()
    try:
        _trip_pin_incorrect_state(project_id="proj_pin_auto_resume")
        ev = dms.evaluate_data_driven_progress(readonly=True)
        hid_spy = AsyncMock()
        clear_alert_spy = AsyncMock(return_value={"status": "ok"})
        overlay_spy = AsyncMock(return_value={"status": "ok"})

        resolved_probe = {
            "checked": True,
            "is_mock": False,
            "resolved": True,
            "unlocked": True,
            "auth_still_active": False,
            "incorrect_pin_visible": False,
            "editor_visible": True,
            "screen_state": adb.TEAMS_SCREEN_STATE_CLEAR,
            "gutter_bounds": [1240, 1265],
            "reason": "Teams PIN resolved — live Markdown editor visible (Ln 1240-1265)",
        }
        fake_r3_result = NodeExecutionResult(
            status="success",
            node_id="auto_resume_handoff",
            message="R.3 Auto-Recovered -> Ln 1,241",
            top_line=1241,
            data={"ready_to_resume": True, "worker_spawned": True, "resume_target_line": 1241},
        )
        r3_exec_spy = AsyncMock(return_value=fake_r3_result)

        async def _run():
            with patch.object(adb, "probe_desktop_pin_resolved_readonly", AsyncMock(return_value=resolved_probe)), \
                 patch.object(adb, "run_adb_shell", hid_spy), \
                 patch.object(db, "get_project", return_value={"id": "proj_pin_auto_resume", "name": "CommonUI_develop"}), \
                 patch("dag_nodes.auto_resume_handoff_node.AutoResumeHandoffNode.execute_core", r3_exec_spy), \
                 patch.object(dms, "send_recovery_clear_to_secondary", clear_alert_spy), \
                 patch.object(dms, "push_overlay_status_to_primary", overlay_spy):
                return await dms._try_auto_continue_after_manual_pin_resolution(
                    ev,
                    session_id="default",
                    primary_serial="192.168.86.98:38333",
                    secondary_serial="192.168.86.99:39039",
                    force_probe=True,
                )

        res = asyncio.run(_run())
        assert res["status"] == "resumed"
        assert res["recovered"] is True
        assert res["pin_lockout_cleared"] is True
        assert res["worker_spawned"] is True
        assert res["resume_target_line"] == 1241
        assert res["trigger_source"] == "passive_pin_resolution_watcher"
        # ZERO automated PIN keystrokes sent!
        assert hid_spy.await_count == 0
        # Lockout guard & HALTED flags cleanly unlocked!
        assert adb.get_teams_pin_lockout_guard()["locked"] is False
        assert state.orchestration_state["teams_pin_incorrect_halted"] is False
        assert state.orchestration_state["pipeline_halted_unexpectedly"] is False
        # R.3 handoff executed + Pixel 10 green recovery dispatched!
        assert r3_exec_spy.await_count == 1
        assert clear_alert_spy.await_count == 1
    finally:
        _restore_state(snap)


def test_passive_watcher_respects_operator_stop():
    from services import adb_service as adb, device_monitor_service as dms, state
    snap = _snapshot_state()
    try:
        _trip_pin_incorrect_state()
        state.orchestration_state["user_stopped_pipeline"] = True
        ev = {
            **dms.evaluate_data_driven_progress(readonly=True),
            "pin_lockout_active": True,
            "is_running": False,
        }
        probe_spy = AsyncMock()

        async def _run():
            with patch.object(adb, "probe_desktop_pin_resolved_readonly", probe_spy):
                return await dms._try_auto_continue_after_manual_pin_resolution(
                    ev,
                    session_id="default",
                    primary_serial="192.168.86.98:38333",
                    secondary_serial=None,
                    force_probe=True,
                )

        res = asyncio.run(_run())
        assert res is None
        assert probe_spy.await_count == 0
    finally:
        _restore_state(snap)


def test_retry_continue_dag_endpoint_still_locked_then_resumed_after_pin_unlock():
    import db
    from dag_nodes.base import NodeExecutionResult
    from fastapi import FastAPI
    from routers.device import router as device_router
    from services import adb_service as adb, device_monitor_service as dms, state

    app = FastAPI()
    app.include_router(device_router)
    client = TestClient(app)

    snap = _snapshot_state()
    try:
        _trip_pin_incorrect_state(project_id="proj_endpoint_test")

        still_locked_probe = {
            "checked": True,
            "is_mock": False,
            "resolved": False,
            "unlocked": False,
            "auth_still_active": True,
            "incorrect_pin_visible": True,
            "editor_visible": False,
            "screen_state": adb.TEAMS_SCREEN_STATE_DESKTOP_INCORRECT_PIN,
            "gutter_bounds": [0, 0],
            "reason": "Incorrect PIN still shown",
        }
        unlocked_probe = {
            "checked": True,
            "is_mock": False,
            "resolved": True,
            "unlocked": True,
            "auth_still_active": False,
            "incorrect_pin_visible": False,
            "editor_visible": True,
            "screen_state": adb.TEAMS_SCREEN_STATE_CLEAR,
            "gutter_bounds": [501, 524],
            "reason": "Teams unlocked — editor visible",
        }
        fake_r3 = NodeExecutionResult(
            status="success",
            node_id="auto_resume_handoff",
            message="R.3 Resumed at Ln 502",
            top_line=502,
            data={"ready_to_resume": True, "worker_spawned": True, "resume_target_line": 502},
        )

        # 1. Screen STILL shows Incorrect PIN -> returns still_locked without clearing guard!
        with patch.object(
            dms,
            "resolve_primary_and_secondary_devices",
            AsyncMock(return_value=("192.168.86.98:38333", {"serial": "192.168.86.99:39039"})),
        ), patch.object(adb, "probe_desktop_pin_resolved_readonly", AsyncMock(return_value=still_locked_probe)):
            resp1 = client.post(
                "/api/monitor/retry-continue-dag",
                json={"project_id": "proj_endpoint_test", "verify_screen_first": True},
            )
            assert resp1.status_code == 200
            body1 = resp1.json()
            assert body1["status"] == "still_locked"
            assert body1["pin_still_required"] is True
            assert body1["recovered"] is False
            assert adb.get_teams_pin_lockout_guard()["locked"] is True

        # 2. Operator unlocks Teams manually on Pixel 8 -> same endpoint now unlocks & resumes DAG!
        with patch.object(
            dms,
            "resolve_primary_and_secondary_devices",
            AsyncMock(return_value=("192.168.86.98:38333", {"serial": "192.168.86.99:39039"})),
        ), patch.object(adb, "probe_desktop_pin_resolved_readonly", AsyncMock(return_value=unlocked_probe)), \
             patch.object(db, "get_project", return_value={"id": "proj_endpoint_test", "name": "CommonUI_develop"}), \
             patch("dag_nodes.auto_resume_handoff_node.AutoResumeHandoffNode.execute_core", AsyncMock(return_value=fake_r3)), \
             patch.object(dms, "send_recovery_clear_to_secondary", AsyncMock(return_value={"status": "ok"})), \
             patch.object(dms, "push_overlay_status_to_primary", AsyncMock(return_value={"status": "ok"})):
            resp2 = client.post(
                "/api/monitor/retry-continue-dag",
                json={"project_id": "proj_endpoint_test", "verify_screen_first": True},
            )
            assert resp2.status_code == 200
            body2 = resp2.json()
            assert body2["status"] == "resumed"
            assert body2["recovered"] is True
            assert body2["pin_lockout_cleared"] is True
            assert body2["worker_spawned"] is True
            assert body2["resume_target_line"] == 502
            assert adb.get_teams_pin_lockout_guard()["locked"] is False
            assert state.orchestration_state["teams_pin_incorrect_halted"] is False
    finally:
        _restore_state(snap)
