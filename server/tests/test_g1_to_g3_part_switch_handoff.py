"""
Regression tests for G1 -> G2 -> G3 transition from `*_map.md` to the target content part file
(e.g. `prompts_map.md` -> `prompts.md` or `<bundle>_map.md` -> `<bundle>_part1.md`):
  1. `ensure_target_part_file_open_for_capture` switches Teams off `prompts_map.md` onto `prompts.md`
     and fails closed if Teams stays stuck on `prompts_map.md`.
  2. G3 (`run_decoupled_part_capture_group`) refuses to capture any frames from `*_map.md`.
  3. G1 (`execute_dag_group_markdown_file_change` with `handoff_to_init=True, handoff_to_capture=True`)
     automatically switches `prompts_map.md` -> `prompts.md`, runs G2 Initialize (even in non-default
     Session 2 without false `busy` rejection!), and launches G3 Capture & Align when connectors are enabled.
  4. Mode B single-part `run_decoupled_continuous_part_worker` STILL switches off `prompts_map.md` onto
     `prompts.md` even when `target_total_lines=1016` was already hydrated by G1.
"""
import asyncio
import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch

import cv2
import numpy as np

SERVER_DIR = Path(__file__).resolve().parents[1]
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))


def _dummy_img() -> tuple[bytes, np.ndarray]:
    img = np.full((1024, 1280, 3), 24, dtype=np.uint8)
    ok, buf = cv2.imencode(".png", img)
    assert ok
    return buf.tobytes(), img


def test_ensure_target_part_file_open_switches_off_prompts_map_md():
    from services import ui_automator_service as uas

    raw_b, img = _dummy_img()
    proj = {
        "id": "proj_prompts",
        "name": "prompts",
        "part_file_name": "prompts.md",
        "bundle_name": "prompts",
        "part_number": 1,
        "total_parts": 1,
    }

    async def _run():
        with patch.object(uas, "get_active_adb_serial", AsyncMock(return_value="REAL_PIXEL8")), \
             patch.object(uas, "detect_external_display_id", AsyncMock(return_value=4)), \
             patch.object(uas, "_capture_decoded_frame", AsyncMock(return_value=(raw_b, img))), \
             patch.object(uas, "scan_folder_markdown_files_cv", return_value={"is_folder_view": False}), \
             patch("alignment_engine.detect_teams_markdown_alignment", return_value={
                 "file_name": "prompts_map.md",
                 "is_map_file": True,
                 "is_aligned": True,
             }), \
             patch.object(uas, "open_specific_bundle_part_in_teams", AsyncMock(return_value={
                 "status": "success",
                 "success": True,
                 "opened_file_name": "prompts.md",
                 "actions": ["Switched to prompts.md"],
             })) as mock_open:
            res = await uas.ensure_target_part_file_open_for_capture(
                serial="REAL_PIXEL8",
                display_id=4,
                project=proj,
            )
            return res, mock_open

    res, mock_open = asyncio.run(_run())
    assert res["ok"] is True
    assert res["switched"] is True
    assert res["opened_file_name"] == "prompts.md"
    assert mock_open.call_count == 1
    assert mock_open.call_args.kwargs["target_file_name"] == "prompts.md"


def test_ensure_target_part_file_open_fails_closed_if_map_remains_open():
    from services import ui_automator_service as uas

    raw_b, img = _dummy_img()
    proj = {
        "id": "proj_prompts",
        "name": "prompts",
        "part_file_name": "prompts.md",
        "bundle_name": "prompts",
        "part_number": 1,
    }

    async def _run():
        with patch.object(uas, "get_active_adb_serial", AsyncMock(return_value="REAL_PIXEL8")), \
             patch.object(uas, "detect_external_display_id", AsyncMock(return_value=4)), \
             patch.object(uas, "_capture_decoded_frame", AsyncMock(return_value=(raw_b, img))), \
             patch.object(uas, "scan_folder_markdown_files_cv", return_value={"is_folder_view": False}), \
             patch("alignment_engine.detect_teams_markdown_alignment", return_value={
                 "file_name": "prompts_map.md",
                 "is_map_file": True,
             }), \
             patch.object(uas, "open_specific_bundle_part_in_teams", AsyncMock(return_value={
                 "status": "error",
                 "success": False,
                 "opened_file_name": "prompts_map.md",
                 "message": "Could not leave prompts_map.md",
             })):
            return await uas.ensure_target_part_file_open_for_capture(
                serial="REAL_PIXEL8",
                display_id=4,
                project=proj,
            )

    res = asyncio.run(_run())
    assert res["ok"] is False
    assert res["status"] == "switch_failed"
    assert "prompts_map.md" in (res.get("error") or "")


def test_g3_capture_refuses_to_capture_frames_when_map_switch_fails(tmp_path):
    import db
    from services import adb_service, part_decoupled_capture_service as pdcs, state, ui_automator_service as uas

    proj = {
        "id": "proj_prompts_g3",
        "name": "prompts",
        "part_file_name": "prompts.md",
        "bundle_name": "prompts",
        "part_number": 1,
        "target_total_lines": 1016,
    }

    async def _run():
        with patch.object(state, "FRAMES_DIR", tmp_path), \
             patch.object(adb_service, "get_active_adb_serial", AsyncMock(return_value="REAL_PIXEL8")), \
             patch.object(adb_service, "detect_external_display_id", AsyncMock(return_value=4)), \
             patch.object(adb_service, "fetch_current_display_dpi_factor", AsyncMock(return_value=(1.0, 131))), \
             patch.object(adb_service, "run_adb_shell", AsyncMock(return_value={"status": "ok", "stdout": ""})), \
             patch.object(db, "get_project", return_value=proj), \
             patch.object(db, "get_frames", return_value=[]), \
             patch.object(pdcs, "assess_part_completion_state", return_value={"capture_complete": False, "ocr_reproduction_complete": False}), \
             patch.object(uas, "ensure_target_part_file_open_for_capture", AsyncMock(return_value={
                 "ok": False,
                 "switched": False,
                 "status": "switch_failed",
                 "target_file_name": "prompts.md",
                 "error": "Cannot proceed with part capture: consolidated map 'prompts_map.md' is open",
             })), \
             patch.object(state.ws_manager, "broadcast", AsyncMock(return_value=None)):
            return await pdcs.run_decoupled_part_capture_group(
                serial="REAL_PIXEL8",
                project_id="proj_prompts_g3",
                display_id=4,
            )

    res = asyncio.run(_run())
    assert res["status"] == "error"
    assert res["stop_reason"] == "wrong_file_open_map_not_part"
    assert res["frames_captured_this_run"] == 0
    assert list(tmp_path.glob("frame_*.png")) == []


def test_g1_handoff_to_g2_and_g3_switches_part_and_works_in_non_default_session():
    import db
    from routers import dag_helpers
    from services import state, ui_automator_service as uas
    from services.session_manager import session_manager, set_current_session_id

    sess2 = session_manager.create_new_session(name="Test Session 2")
    tok = set_current_session_id(sess2.session_id)
    calls: list[str] = []

    proj = {
        "id": "proj_prompts_s2",
        "name": "prompts",
        "part_file_name": "prompts.md",
        "bundle_name": "prompts",
        "bundle_id": "bundle_prompts",
        "part_number": 1,
        "total_parts": 1,
        "target_total_lines": 1016,
    }

    async def fake_ensure_part(**kwargs):
        calls.append("ensure_part")
        return {"ok": True, "switched": True, "opened_file_name": "prompts.md"}

    async def fake_init(**kwargs):
        # Verify p0_other_task_running is NOT falsely tripped inside Session 2!
        curr_t = asyncio.current_task()
        assert curr_t in (
            sess2.p0_active_task,
            sess2.p0_running_task,
            sess2.running_group_tasks.get("bundle_map_acquisition"),
        )
        calls.append("g2_init")
        return {"status": "success", "group": "initialize", "total_lines": 1016, "auto_resumed": False}

    async def fake_start_loop(payload):
        calls.append(f"g3_start:{payload.get('project_id')}:skip_folder={payload.get('skip_folder_auto_detect')}")
        return {"status": "started"}

    try:
        async def _run():
            with patch.object(dag_helpers, "get_active_adb_serial", AsyncMock(return_value="REAL_PIXEL8")), \
                 patch.object(dag_helpers, "detect_external_display_id", AsyncMock(return_value=4)), \
                 patch.object(uas, "predetermine_bundle_from_folder_screenshot", AsyncMock(return_value={
                     "status": "success",
                     "base_prefix": "prompts",
                     "total_parts": 1,
                     "map_file": {"file_name": "prompts_map.md", "is_map_file": True},
                     "map_files": [{"file_name": "prompts_map.md", "is_map_file": True}],
                     "predetermined_parts": [{"part_number": 1, "file_name": "prompts.md"}],
                 })), \
                 patch.object(dag_helpers, "_call_run_single_dag_node", AsyncMock(return_value={
                     "status": "success",
                     "verified_parts_count": 1,
                     "total_parts": 1,
                 })), \
                 patch.object(uas, "ensure_target_part_file_open_for_capture", side_effect=fake_ensure_part), \
                 patch.object(dag_helpers, "execute_dag_group_initialize", side_effect=fake_init), \
                 patch.object(dag_helpers, "_get_orch_attr", return_value=fake_start_loop), \
                 patch.object(db, "get_active_project", return_value=proj), \
                 patch.object(db, "get_project", return_value=proj), \
                 patch.object(db, "get_projects", return_value=[proj]), \
                 patch.object(state, "sync_multipart_state_from_alignment", return_value={
                     "base_prefix": "prompts",
                     "bundle_id": "bundle_prompts",
                     "current_part": 1,
                     "total_parts": 1,
                     "predetermined_parts": [{"part_number": 1, "file_name": "prompts.md"}],
                 }), \
                 patch.object(state, "refresh_codescan_hierarchy_telemetry", return_value=None), \
                 patch.object(state.ws_manager, "broadcast", AsyncMock(return_value=None)), \
                 patch.object(dag_helpers, "emit_dag_telemetry_event", AsyncMock(return_value=None)):
                return await dag_helpers.execute_dag_group_markdown_file_change(
                    serial="REAL_PIXEL8",
                    display_id=4,
                    mode="scan_folder",
                    reopen_editor=False,
                    handoff_to_init=True,
                    handoff_to_capture=True,
                    payload={"reopen_target_part": False},
                )

        res = asyncio.run(_run())
        assert res["status"] == "success"
        assert calls == ["ensure_part", "g2_init", "g3_start:proj_prompts_s2:skip_folder=True"]
        assert res["initialize_handoff"]["status"] == "success"
        assert res["capture_handoff"]["status"] == "started"
    finally:
        from services.session_manager import reset_current_session_id
        reset_current_session_id(tok)
        session_manager.remove_session(sess2.session_id)


def test_mode_b_single_part_worker_switches_off_map_even_when_target_lines_already_hydrated():
    import db
    from routers import dag_helpers
    from services import state, ui_automator_service as uas

    proj = {
        "id": "proj_prompts_modeb",
        "name": "prompts",
        "part_file_name": "prompts.md",
        "bundle_name": "prompts",
        "bundle_id": "bundle_prompts",
        "part_number": 1,
        "total_parts": 1,
        "target_total_lines": 1016,
        "frame_count": 0,
    }
    order: list[str] = []

    async def fake_ensure(**kwargs):
        order.append(f"ensure:{kwargs.get('target_part_number')}")
        return {"ok": True, "switched": True, "opened_file_name": "prompts.md"}

    async def fake_init(**kwargs):
        order.append("init_g2")
        return {"status": "success", "group": "initialize", "total_lines": 1016}

    async def fake_cap_align(**kwargs):
        order.append("capture_g3")
        return {"status": "success", "project_id": "proj_prompts_modeb", "eof_reached": True}

    async def _run():
        with patch.object(dag_helpers, "get_active_adb_serial", AsyncMock(return_value="REAL_PIXEL8")), \
             patch.object(dag_helpers, "detect_external_display_id", AsyncMock(return_value=4)), \
             patch.object(db, "get_project", return_value=proj), \
             patch.object(db, "get_active_project", return_value=proj), \
             patch.object(db, "get_bundle_projects", return_value=[proj]), \
             patch.object(db, "get_frames", return_value=[]), \
             patch.object(state, "sync_multipart_state_from_alignment", return_value={
                 "is_multipart": False,
                 "total_parts": 1,
                 "bundle_id": "bundle_prompts",
                 "predetermined_parts": [{"part_number": 1, "file_name": "prompts.md"}],
             }), \
             patch.object(state, "sync_resume_frontier_state", return_value={
                 "has_existing_progress": False,
                 "last_bottom_line": 0,
                 "target_total_lines": 1016,
             }), \
             patch.object(state, "prune_regressed_frames", return_value=None), \
             patch.object(uas, "ensure_target_part_file_open_for_capture", side_effect=fake_ensure), \
             patch.object(dag_helpers, "execute_dag_group_initialize", side_effect=fake_init), \
             patch.object(dag_helpers, "execute_dag_group_capture_alignment", side_effect=fake_cap_align), \
             patch.object(state.ws_manager, "broadcast", AsyncMock(return_value=None)):
            return await dag_helpers.run_decoupled_continuous_part_worker(
                serial="REAL_PIXEL8",
                project_id="proj_prompts_modeb",
            )

    res = asyncio.run(_run())
    assert res["status"] == "success"
    assert order == ["ensure:1", "init_g2", "capture_g3"]
