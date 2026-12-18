"""
Regression tests for Cycle Watchdog timeout attribution, progress-aware grace period,
forward-progress recovery reset, smart watchdog healing, automatic Heal & Resume
escalation, and off-event-loop JSON serialization.
"""

import asyncio
import copy
import json
import sys
import time
from contextlib import ExitStack
from datetime import datetime
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import numpy as np
import pytest
from fastapi.testclient import TestClient

SERVER_DIR = Path(__file__).resolve().parents[1]
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

from services import state
import routers.dag_helpers as dh
import routers.orchestration as orch


@pytest.fixture
def isolated_loop_state(tmp_path):
    orig_frames_dir = state.FRAMES_DIR
    orig_captured = copy.deepcopy(state.captured_frames)
    orig_doc = copy.deepcopy(state.document_lines)
    orig_orch = copy.deepcopy(state.orchestration_state)
    orig_dag = copy.deepcopy(state.dag_state)
    orig_telemetry = copy.deepcopy(state.latest_telemetry)
    orig_loop = state.capture_loop_running
    orig_trace = copy.deepcopy(state.project_diagnostics_trace)

    frames_dir = tmp_path / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    state.FRAMES_DIR = frames_dir
    state.captured_frames.clear()
    state.document_lines.clear()
    state.orchestration_state["character_tracking_mode"] = False
    state.orchestration_state["character_tracking_line"] = 0
    state.orchestration_state["auto_resume_pending"] = False
    state.orchestration_state["manual_attention_required"] = False
    state.orchestration_state["halt_reason"] = None
    state.latest_telemetry["current_bottom_line"] = 0
    state.latest_telemetry["current_top_line"] = 0
    state.latest_telemetry["target_total_lines"] = 1000
    state.dag_state["current_active_node"] = None
    state.dag_state["last_cancelled_node"] = None
    state.dag_state.setdefault("nodes", {}).setdefault("init_end", {})["total_lines"] = 1000
    state.dag_state["nodes"].setdefault("reset_home", {})["verified"] = True
    state.dag_state.setdefault("groups", {}).setdefault("initialize", {})["status"] = "completed"

    try:
        yield frames_dir
    finally:
        state.FRAMES_DIR = orig_frames_dir
        state.captured_frames.clear()
        state.captured_frames.update(orig_captured)
        state.document_lines.clear()
        state.document_lines.update(orig_doc)
        state.orchestration_state.clear()
        state.orchestration_state.update(orig_orch)
        state.dag_state.clear()
        state.dag_state.update(orig_dag)
        state.latest_telemetry.clear()
        state.latest_telemetry.update(orig_telemetry)
        state.project_diagnostics_trace.clear()
        state.project_diagnostics_trace.update(orig_trace)
        state.capture_loop_running = orig_loop


def _enter_patches(stack: ExitStack, patches):
    for p in patches:
        stack.enter_context(p)


def test_progress_watchdog_attributes_actual_active_node_not_frame_acquire(isolated_loop_state):
    """
    When `frame_acquire`, `local_ai_ocr`, and `frame_ocr` complete and `arrow_down`
    stalls until the watchdog cancels the task (unwinding `current_active_node` to None),
    the watchdog MUST attribute `node_id == 'arrow_down'` instead of falsely blaming `frame_acquire`.
    """
    async def fake_cycle():
        dh._mark_cycle_node_started("frame_acquire")
        dh._mark_cycle_node_completed("frame_acquire")
        dh._mark_cycle_node_started("local_ai_ocr")
        dh._mark_cycle_node_completed("local_ai_ocr")
        dh._mark_cycle_node_started("frame_ocr")
        dh._mark_cycle_node_completed("frame_ocr")
        dh._mark_cycle_node_started("arrow_down")
        state.dag_state["current_active_node"] = "arrow_down"
        try:
            await asyncio.sleep(5.0)
        except asyncio.CancelledError:
            state.dag_state["last_cancelled_node"] = "arrow_down"
            state.dag_state["current_active_node"] = None
            raise

    res = asyncio.run(
        dh._await_capture_cycle_with_progress_watchdog(
            fake_cycle(),
            base_timeout_s=0.06,
            progress_stall_s=0.05,
            max_total_timeout_s=0.14,
        )
    )
    assert res["status"] == "error"
    assert res["node_id"] == "arrow_down"
    assert res["result"]["watchdog_timeout"] is True
    assert res["result"]["timed_out_node"] == "arrow_down"
    assert res["result"]["completed_nodes"] == ["frame_acquire", "local_ai_ocr", "frame_ocr"]
    assert "arrow_down" in res["error"]


def test_progress_watchdog_grants_grace_when_nodes_actively_advance(isolated_loop_state):
    """
    Under host CPU/battery throttling, a healthy cycle that exceeds `base_timeout_s` while
    actively advancing between nodes MUST receive grace extensions up to `max_total_timeout_s`
    and complete successfully without a spurious timeout.
    """
    async def slow_progressing_cycle():
        for nid in ("frame_acquire", "local_ai_ocr", "frame_ocr", "arrow_down", "verification_trigger"):
            dh._mark_cycle_node_started(nid)
            await asyncio.sleep(0.03)
            dh._mark_cycle_node_completed(nid)
        return {"status": "success", "node8": {"is_complete": False}}

    res = asyncio.run(
        dh._await_capture_cycle_with_progress_watchdog(
            slow_progressing_cycle(),
            base_timeout_s=0.08,
            progress_stall_s=0.07,
            max_total_timeout_s=0.50,
        )
    )
    assert res["status"] == "success"


def test_progress_watchdog_cancels_promptly_when_first_node_hangs(isolated_loop_state):
    """
    If `frame_acquire` hangs with zero completed nodes, the watchdog MUST cancel right at
    `base_timeout_s` without granting grace extensions.
    """
    async def hung_first_node():
        dh._mark_cycle_node_started("frame_acquire")
        await asyncio.sleep(5.0)

    t0 = time.monotonic()
    res = asyncio.run(
        dh._await_capture_cycle_with_progress_watchdog(
            hung_first_node(),
            base_timeout_s=0.07,
            progress_stall_s=0.06,
            max_total_timeout_s=0.50,
        )
    )
    elapsed = time.monotonic() - t0
    assert res["status"] == "error"
    assert res["node_id"] == "frame_acquire"
    assert res["result"]["watchdog_timeout"] is True
    assert elapsed < 0.25, f"Hung first node should cancel near base_timeout_s, took {elapsed:.3f}s"


def test_capture_loop_resets_recovery_counter_on_forward_progress_watchdog_timeout(isolated_loop_state):
    """
    Reproduces the exact Pages 210..218 incident: 10 consecutive cycles each capture & OCR a
    new page (advancing frontier by +22 lines) and then hit a late-cycle watchdog timeout on a
    healthy editor. The loop MUST:
      - reset `consecutive_recovery_attempts` whenever forward progress occurred (never halt at 8!)
      - use fast `auto_fix_viewport` + `align_viewport_for_auto_resume` instead of heavy Node T
      - continue smoothly until the next normal cycle completes!
    """
    cycle_n = {"n": 0}
    node_t_calls = {"n": 0}
    autofix_calls = {"n": 0}
    align_calls = {"n": 0}

    async def fake_capture_cycle(serial=None):
        cycle_n["n"] += 1
        page = cycle_n["n"]
        top_ln = (page - 1) * 22 + 1
        bot_ln = page * 22
        state.captured_frames[f"frame_{page:03d}"] = {"top_line": top_ln, "bottom_line": bot_ln}
        for ln in range(top_ln, bot_ln + 1):
            state.document_lines[ln] = f"line {ln}"
        state.latest_telemetry["current_top_line"] = top_ln
        state.latest_telemetry["current_bottom_line"] = bot_ln

        if page <= 10:
            return {
                "status": "error",
                "node_id": "arrow_down",
                "error": "Cycle watchdog timeout (120s exceeded on arrow_down) — auto-resetting ADB focus & retrying",
                "result": {
                    "watchdog_timeout": True,
                    "timed_out_node": "arrow_down",
                    "completed_nodes": ["frame_acquire", "local_ai_ocr", "frame_ocr"],
                },
            }
        state.capture_loop_running = False
        return {"status": "success", "node6": {"eof_reached": False}, "node7": {"allowed": True}, "node8": {"is_complete": False}}

    async def fake_run_node_safe(node_id, opts=None):
        if node_id == "troubleshoot_recovery":
            node_t_calls["n"] += 1
        return {"status": "success", "data": {"recovered": True}}

    async def fake_autofix(serial=None, display_id=None):
        autofix_calls["n"] += 1
        return {"status": "ok"}

    async def fake_align(serial=None, disp_id=None, override_resume_top_line=None):
        align_calls["n"] += 1
        return {"status": "aligned", "expected_top": state.latest_telemetry["current_bottom_line"] + 1}

    async def _run():
        state.capture_loop_running = True
        with ExitStack() as stack:
            _enter_patches(stack, [
                patch.object(dh, "get_active_adb_serial", AsyncMock(return_value="pixel_8_live")),
                patch.object(dh, "detect_external_display_id", AsyncMock(return_value=10)),
                patch.object(dh, "resolve_and_enforce_dag_device_environment", AsyncMock(return_value={"status": "ok"})),
                patch.object(dh, "assert_markdown_open", AsyncMock(return_value=(True, "ok", None))),
                patch.object(dh, "capture_external_screenshot", AsyncMock(return_value=b"PNG_HEALTHY_FRAME" * 200)),
                patch("services.adb_service.is_editor_full_screen", AsyncMock(return_value={"is_fullscreen": True})),
                patch("dag_nodes.troubleshooting_recovery_node.evaluate_tracking_health", AsyncMock(return_value={"tracking_in_effect": True, "line_tracking_active": True})),
                patch.object(dh, "dismiss_keyboard", AsyncMock(return_value=True)),
                patch.object(dh, "auto_fix_viewport", side_effect=fake_autofix),
                patch.object(dh, "align_viewport_for_auto_resume", side_effect=fake_align),
                patch.object(dh, "execute_dag_group_capture_markdown", side_effect=fake_capture_cycle),
                patch.object(dh, "_run_node_safe", side_effect=fake_run_node_safe),
                patch.object(dh, "emit_dag_telemetry_event", AsyncMock(return_value=None)),
                patch.object(state, "prune_regressed_frames", return_value={"pruned_count": 0}),
                patch.object(state, "sync_resume_frontier_state", return_value={"has_existing_progress": False, "last_bottom_line": 0, "next_top_line": 1, "target_total_lines": 1000}),
                patch.object(state, "ensure_diagnostics_trace_backfilled", return_value=None),
                patch.object(state, "record_diagnostics_trace_event", return_value=None),
                patch.object(state, "is_edge_connected", return_value=True),
                patch.object(state.ws_manager, "broadcast", AsyncMock(return_value=None)),
                patch.object(asyncio, "sleep", AsyncMock(return_value=None)),
            ])
            await dh.run_continuous_capture_loop_worker(serial="pixel_8_live")

    asyncio.run(_run())
    assert cycle_n["n"] == 11, f"Loop should NOT halt at 8 when every cycle advances pages; ran {cycle_n['n']}"
    assert autofix_calls["n"] == 10, f"Fast watchdog heal should run auto_fix_viewport 10 times, got {autofix_calls['n']}"
    assert align_calls["n"] == 10, f"Fast watchdog heal should run align_viewport_for_auto_resume 10 times, got {align_calls['n']}"
    assert node_t_calls["n"] == 0, f"Heavy Node T must be skipped when editor tracking is healthy; got {node_t_calls['n']}"
    assert not state.orchestration_state.get("manual_attention_required")


def test_capture_loop_routes_watchdog_timeout_to_node_t_when_tracking_lost(isolated_loop_state):
    """
    When a watchdog timeout happens AND live `evaluate_tracking_health` reports tracking is
    actually lost (e.g. blank white Teams auth screen), the loop MUST still route to Node T.
    """
    cycle_n = {"n": 0}
    node_t_calls = {"n": 0}

    async def fake_capture_cycle(serial=None):
        cycle_n["n"] += 1
        if cycle_n["n"] == 1:
            return {
                "status": "error",
                "node_id": "frame_acquire",
                "error": "Cycle watchdog timeout (120s exceeded on frame_acquire) — auto-resetting ADB focus & retrying",
                "result": {"watchdog_timeout": True},
            }
        state.capture_loop_running = False
        return {"status": "success", "node6": {"eof_reached": False}, "node7": {"allowed": True}, "node8": {"is_complete": False}}

    async def fake_run_node_safe(node_id, opts=None):
        if node_id == "troubleshoot_recovery":
            node_t_calls["n"] += 1
            return {"status": "success", "message": "Auth cleared", "data": {"recovered": True}}
        return {"status": "success", "data": {}}

    async def _run():
        state.capture_loop_running = True
        with ExitStack() as stack:
            _enter_patches(stack, [
                patch.object(dh, "get_active_adb_serial", AsyncMock(return_value="pixel_8_live")),
                patch.object(dh, "detect_external_display_id", AsyncMock(return_value=10)),
                patch.object(dh, "resolve_and_enforce_dag_device_environment", AsyncMock(return_value={"status": "ok"})),
                patch.object(dh, "assert_markdown_open", AsyncMock(return_value=(True, "ok", None))),
                patch.object(dh, "capture_external_screenshot", AsyncMock(return_value=b"PNG_BLANK_WHITE" * 200)),
                patch("services.adb_service.is_editor_full_screen", AsyncMock(return_value={"is_fullscreen": True})),
                patch("dag_nodes.troubleshooting_recovery_node.evaluate_tracking_health", AsyncMock(return_value={"tracking_in_effect": False, "blank_white_desktop": True})),
                patch.object(dh, "execute_dag_group_capture_markdown", side_effect=fake_capture_cycle),
                patch.object(dh, "_run_node_safe", side_effect=fake_run_node_safe),
                patch.object(dh, "emit_dag_telemetry_event", AsyncMock(return_value=None)),
                patch.object(state, "prune_regressed_frames", return_value={"pruned_count": 0}),
                patch.object(state, "sync_resume_frontier_state", return_value={"has_existing_progress": False, "last_bottom_line": 0, "next_top_line": 1, "target_total_lines": 1000}),
                patch.object(state, "ensure_diagnostics_trace_backfilled", return_value=None),
                patch.object(state, "record_diagnostics_trace_event", return_value=None),
                patch.object(state, "is_edge_connected", return_value=True),
                patch.object(state.ws_manager, "broadcast", AsyncMock(return_value=None)),
                patch.object(asyncio, "sleep", AsyncMock(return_value=None)),
            ])
            await dh.run_continuous_capture_loop_worker(serial="pixel_8_live")

    asyncio.run(_run())
    assert node_t_calls["n"] == 1, "Must route to Node T when tracking is genuinely lost during watchdog timeout"
    assert cycle_n["n"] == 2


def test_capture_loop_auto_heals_and_resumes_after_8_zero_progress_watchdog_timeouts(isolated_loop_state):
    """
    When 8 consecutive zero-progress watchdog attempts are exhausted (9th error), the DAG loop
    MUST automatically execute the exact Heal & Resume escalation (`auto_fix_viewport` +
    `auto_heal_pipeline_environment` + `prune_regressed_frames` + `align_viewport_for_auto_resume`)
    and continue seamlessly without halting for manual intervention!
    """
    cycle_n = {"n": 0}
    healed_flag = {"done": False}
    events_recorded = []
    auto_heal_env_calls = {"n": 0}
    autofix_calls = {"n": 0}
    align_calls = {"n": 0}

    async def fake_capture_cycle(serial=None):
        cycle_n["n"] += 1
        if not healed_flag["done"]:
            return {
                "status": "error",
                "node_id": "frame_acquire",
                "error": "Cycle watchdog timeout (120s exceeded on frame_acquire) — auto-resetting ADB focus & retrying",
                "result": {"watchdog_timeout": True},
            }
        state.capture_loop_running = False
        return {"status": "success", "node6": {"eof_reached": False}, "node7": {"allowed": True}, "node8": {"is_complete": False}}

    async def fake_autofix(serial=None, display_id=None):
        autofix_calls["n"] += 1
        return {"status": "ok"}

    async def fake_auto_heal_env(serial, disp_id, node_id, snap_bytes=None):
        auto_heal_env_calls["n"] += 1
        if cycle_n["n"] >= 9:
            healed_flag["done"] = True
        return {"healed": True, "lockout_protected": False, "actions_taken": ["Healed viewport & editor"]}

    async def fake_align(serial=None, disp_id=None, override_resume_top_line=None):
        align_calls["n"] += 1
        return {"status": "aligned", "expected_top": 4584}

    def fake_record_event(**kwargs):
        events_recorded.append(kwargs.get("event_type"))

    async def _run():
        state.capture_loop_running = True
        with ExitStack() as stack:
            _enter_patches(stack, [
                patch.object(dh, "get_active_adb_serial", AsyncMock(return_value="pixel_8_live")),
                patch.object(dh, "detect_external_display_id", AsyncMock(return_value=10)),
                patch.object(dh, "resolve_and_enforce_dag_device_environment", AsyncMock(return_value={"status": "ok"})),
                patch.object(dh, "assert_markdown_open", AsyncMock(return_value=(True, "ok", None))),
                patch.object(dh, "capture_external_screenshot", AsyncMock(return_value=b"PNG_HEALTHY" * 200)),
                patch("services.adb_service.is_editor_full_screen", AsyncMock(return_value={"is_fullscreen": True})),
                patch("dag_nodes.troubleshooting_recovery_node.evaluate_tracking_health", AsyncMock(return_value={"tracking_in_effect": True})),
                patch.object(dh, "dismiss_keyboard", AsyncMock(return_value=True)),
                patch.object(dh, "auto_fix_viewport", side_effect=fake_autofix),
                patch.object(dh, "auto_heal_pipeline_environment", side_effect=fake_auto_heal_env),
                patch.object(orch, "auto_heal_pipeline_environment", side_effect=fake_auto_heal_env),
                patch.object(dh, "align_viewport_for_auto_resume", side_effect=fake_align),
                patch.object(dh, "execute_dag_group_capture_markdown", side_effect=fake_capture_cycle),
                patch.object(dh, "emit_dag_telemetry_event", AsyncMock(return_value=None)),
                patch.object(state, "prune_regressed_frames", return_value={"pruned_count": 0}),
                patch.object(state, "sync_resume_frontier_state", return_value={"has_existing_progress": False, "last_bottom_line": 0, "next_top_line": 1, "target_total_lines": 1000}),
                patch.object(state, "ensure_diagnostics_trace_backfilled", return_value=None),
                patch.object(state, "record_diagnostics_trace_event", side_effect=fake_record_event),
                patch.object(state, "is_edge_connected", return_value=True),
                patch.object(state.ws_manager, "broadcast", AsyncMock(return_value=None)),
                patch.object(asyncio, "sleep", AsyncMock(return_value=None)),
            ])
            await dh.run_continuous_capture_loop_worker(serial="pixel_8_live")

    asyncio.run(_run())
    assert "LOOP_AUTO_HEAL_AND_RESUME" in events_recorded, f"Expected LOOP_AUTO_HEAL_AND_RESUME event; got {events_recorded}"
    assert cycle_n["n"] == 10, f"Expected 9 failed cycles + automatic Heal & Resume + 1 success (10 total), got {cycle_n['n']}"
    assert auto_heal_env_calls["n"] >= 1
    assert autofix_calls["n"] >= 9
    assert align_calls["n"] >= 9
    assert state.orchestration_state.get("manual_attention_required") is False


def test_capture_loop_auto_heal_resume_is_bounded_and_respects_lockout_guard(isolated_loop_state):
    """
    Verifies two strict safety bounds on Automatic Heal & Resume:
      1. If zero progress persists across all `max_auto_heal_resume_cycles` (2), the loop
         terminates cleanly with `manual_attention_required=True` (never spins forever).
      2. If `auto_heal_pipeline_environment` returns `lockout_protected=True`, the loop
         halts IMMEDIATELY to protect the corporate account from Teams PIN lockout.
    """
    cycle_n = {"n": 0}
    ahr_events = []

    async def always_timeout_cycle(serial=None):
        cycle_n["n"] += 1
        return {
            "status": "error",
            "node_id": "arrow_down",
            "error": "Cycle watchdog timeout (120s exceeded on arrow_down)",
            "result": {"watchdog_timeout": True},
        }

    async def _run_bounded():
        state.capture_loop_running = True
        with ExitStack() as stack:
            _enter_patches(stack, [
                patch.object(dh, "get_active_adb_serial", AsyncMock(return_value="mock:5555")),
                patch.object(dh, "detect_external_display_id", AsyncMock(return_value=8)),
                patch.object(dh, "resolve_and_enforce_dag_device_environment", AsyncMock(return_value={"status": "ok"})),
                patch.object(dh, "assert_markdown_open", AsyncMock(return_value=(True, "ok", None))),
                patch.object(dh, "dismiss_keyboard", AsyncMock(return_value=True)),
                patch.object(dh, "auto_fix_viewport", AsyncMock(return_value={"status": "ok"})),
                patch.object(dh, "auto_heal_pipeline_environment", AsyncMock(return_value={"healed": False, "lockout_protected": False})),
                patch.object(orch, "auto_heal_pipeline_environment", AsyncMock(return_value={"healed": False, "lockout_protected": False})),
                patch.object(dh, "align_viewport_for_auto_resume", AsyncMock(return_value={"status": "aligned_mock"})),
                patch.object(dh, "execute_dag_group_capture_markdown", side_effect=always_timeout_cycle),
                patch.object(dh, "emit_dag_telemetry_event", AsyncMock(return_value=None)),
                patch.object(state, "prune_regressed_frames", return_value={"pruned_count": 0}),
                patch.object(state, "sync_resume_frontier_state", return_value={"has_existing_progress": False, "last_bottom_line": 0, "next_top_line": 1, "target_total_lines": 1000}),
                patch.object(state, "ensure_diagnostics_trace_backfilled", return_value=None),
                patch.object(state, "record_diagnostics_trace_event", side_effect=lambda **kw: ahr_events.append(kw.get("event_type"))),
                patch.object(state, "is_edge_connected", return_value=True),
                patch.object(state.ws_manager, "broadcast", AsyncMock(return_value=None)),
                patch.object(asyncio, "sleep", AsyncMock(return_value=None)),
            ])
            await dh.run_continuous_capture_loop_worker(serial="mock:5555")

    asyncio.run(_run_bounded())
    assert ahr_events.count("LOOP_AUTO_HEAL_AND_RESUME") == 2
    assert cycle_n["n"] == 27  # 3 rounds x (8 recoveries + 1 trigger) = 27
    assert state.orchestration_state.get("manual_attention_required") is True
    assert "2 automatic Heal & Resume cycle(s)" in str(state.orchestration_state.get("halt_reason"))

    # Subtest 2: Lockout guard during Auto Heal & Resume halts IMMEDIATELY
    state.orchestration_state["manual_attention_required"] = False
    state.orchestration_state["halt_reason"] = None
    cycle_n2 = {"n": 0}

    async def always_err_cycle(serial=None):
        cycle_n2["n"] += 1
        return {
            "status": "error",
            "node_id": "arrow_down",
            "error": "Transient arrow timeout",
        }

    async def _run_lockout():
        state.capture_loop_running = True
        with ExitStack() as stack:
            _enter_patches(stack, [
                patch.object(dh, "get_active_adb_serial", AsyncMock(return_value="mock:5555")),
                patch.object(dh, "detect_external_display_id", AsyncMock(return_value=8)),
                patch.object(dh, "resolve_and_enforce_dag_device_environment", AsyncMock(return_value={"status": "ok"})),
                patch.object(dh, "assert_markdown_open", AsyncMock(return_value=(True, "ok", None))),
                patch.object(dh, "dismiss_keyboard", AsyncMock(return_value=True)),
                patch.object(dh, "resolve_and_dismiss_mini_modals", AsyncMock(return_value={"detected": False})),
                patch.object(dh, "navigate_to_target_top_line", AsyncMock(return_value={"reached": False, "actual_top": 0})),
                patch.object(dh, "auto_fix_viewport", AsyncMock(return_value={"status": "ok"})),
                patch.object(dh, "auto_heal_pipeline_environment", AsyncMock(return_value={"healed": False, "lockout_protected": True, "message": "Teams PIN lockout guard engaged"})),
                patch.object(orch, "auto_heal_pipeline_environment", AsyncMock(return_value={"healed": False, "lockout_protected": True, "message": "Teams PIN lockout guard engaged"})),
                patch.object(dh, "execute_dag_group_capture_markdown", side_effect=always_err_cycle),
                patch.object(dh, "emit_dag_telemetry_event", AsyncMock(return_value=None)),
                patch.object(state, "prune_regressed_frames", return_value={"pruned_count": 0}),
                patch.object(state, "sync_resume_frontier_state", return_value={"has_existing_progress": False, "last_bottom_line": 0, "next_top_line": 1, "target_total_lines": 1000}),
                patch.object(state, "ensure_diagnostics_trace_backfilled", return_value=None),
                patch.object(state, "record_diagnostics_trace_event", return_value=None),
                patch.object(state, "is_edge_connected", return_value=False),
                patch.object(state.ws_manager, "broadcast", AsyncMock(return_value=None)),
                patch.object(asyncio, "sleep", AsyncMock(return_value=None)),
            ])
            await dh.run_continuous_capture_loop_worker(serial="mock:5555")

    asyncio.run(_run_lockout())
    assert cycle_n2["n"] == 9, f"Expected immediate halt on lockout during 1st Auto Heal & Resume (9 cycles), got {cycle_n2['n']}"
    assert state.orchestration_state.get("manual_attention_required") is True
    assert "lockout" in str(state.orchestration_state.get("halt_reason")).lower()


def test_fast_json_endpoints_and_ws_manager_idle_skip():
    """
    Verifies `fast_json_dumps_safe` produces valid strict JSON for numpy scalars, Paths,
    datetimes, sets, bytes, and non-finite floats (NaN/Inf -> null); verifies
    `WebSocketManager.broadcast` skips JSON serialization when no clients are connected;
    and verifies `/api/dag/status`, `/api/telemetry`, `/api/orchestrate`, `/api/projects`
    all return valid HTTP 200 JSON responses via off-event-loop serialization.
    """
    payload = {
        "int64": np.int64(42),
        "float32": np.float32(3.5),
        "bool_": np.bool_(True),
        "arr": np.array([1, 2, 3]),
        "path": Path("C:/Projects/Small-Fling/test.md"),
        "dt": datetime(2026, 12, 18, 10, 11, 0),
        "tags": {"a"},
        "raw": b"hello",
        "nan_val": float("nan"),
        "inf_val": float("inf"),
    }
    raw = state.fast_json_dumps_safe(payload)
    parsed = json.loads(raw)
    assert parsed["int64"] == 42
    assert parsed["bool_"] is True
    assert parsed["arr"] == [1, 2, 3]
    assert parsed["nan_val"] is None
    assert parsed["inf_val"] is None
    assert parsed["tags"] == ["a"]
    assert parsed["raw"] == "hello"

    # Idle WebSocketManager must short-circuit before calling fast_json_dumps_safe
    mgr = state.WebSocketManager()
    with patch.object(state, "fast_json_dumps_safe", MagicMock(side_effect=AssertionError("Should not serialize when idle"))):
        asyncio.run(mgr.broadcast({"type": "dag_updated", "huge": list(range(1000))}))

    # Active WebSocketManager serializes and sends cleanly
    fake_ws = MagicMock()
    fake_ws.send_text = AsyncMock(return_value=None)
    mgr.active.append(fake_ws)
    asyncio.run(mgr.broadcast({"type": "dag_updated", "ok": True}))
    fake_ws.send_text.assert_awaited_once()
    sent_obj = json.loads(fake_ws.send_text.await_args.args[0])
    assert sent_obj == {"type": "dag_updated", "ok": True}

    # Verify HTTP endpoints return clean 200 application/json responses
    import main as app_main
    client = TestClient(app_main.app)
    for ep in ("/api/dag/status", "/api/telemetry", "/api/orchestrate", "/api/projects"):
        resp = client.get(ep)
        assert resp.status_code == 200, f"{ep} returned {resp.status_code}"
        assert "application/json" in resp.headers.get("content-type", "")
        body = resp.json()
        assert body is not None
