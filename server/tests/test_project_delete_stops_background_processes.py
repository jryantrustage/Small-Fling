"""
Regression tests verifying that deleting a project or project bundle stops ALL
background processes (Auto New Project full pipeline, P0 Bundle & Map Detect,
G2 Initialize, G3/G4 capture loop, active DAG nodes, device part switches,
sequential rescan, Local AI OCR background workers, and P3 Analyzer tasks)
without leaving zombie processes or stale active DAG states behind.
"""

import asyncio
import copy
import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

SERVER_DIR = Path(__file__).resolve().parents[1]
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

import db
from routers import dag_helpers as dh
from routers import orchestration as orch
from routers import projects as proj_router
from services import state


@pytest.fixture
def isolated_delete_env(tmp_path):
    """Provides an isolated SQLite DB and clean in-memory state/task globals."""
    orig_db_path = db.DB_PATH
    orig_frames_dir = state.FRAMES_DIR
    orig_trace_file = state.DIAGNOSTICS_TRACE_FILE
    orig_mirror_trace_file = state._WORKSPACE_MIRROR_TRACE_FILE
    orig_trace_data = copy.deepcopy(state.project_diagnostics_trace)
    orig_captured = copy.deepcopy(state.captured_frames)
    orig_doc = copy.deepcopy(state.document_lines)
    orig_dag = copy.deepcopy(state.dag_state)
    orig_orch = copy.deepcopy(state.orchestration_state)
    orig_tel = copy.deepcopy(state.latest_telemetry)
    orig_mp = copy.deepcopy(state.multipart_bundle_state)
    orig_headless = copy.deepcopy(state.headless_telemetry_session)
    orig_loop = state.capture_loop_running
    orig_bd = getattr(state, "bundle_detect_running", False)
    orig_rescan = getattr(state, "is_sequential_rescan_running", False)
    orig_cancel_rescan = getattr(state, "cancel_sequential_rescan", False)

    db.close_all_connections()
    db.DB_PATH = tmp_path / "test_delete_bg.db"
    frames_dir = tmp_path / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    state.FRAMES_DIR = frames_dir
    state.DIAGNOSTICS_TRACE_FILE = tmp_path / "project_diagnostics_trace.json"
    state._WORKSPACE_MIRROR_TRACE_FILE = tmp_path / "mirror_project_diagnostics_trace.json"
    db.init_db()

    state.captured_frames.clear()
    state.document_lines.clear()
    state.recapture_queue.clear()
    state.active_project_background_tasks.clear()
    state.clear_deleted_project_id()
    state.clear_deleted_bundle_suppression()
    state.capture_loop_running = False
    state.bundle_detect_running = False
    state.is_sequential_rescan_running = False
    state.cancel_sequential_rescan = False
    state.refresh_dag_state_from_catalog()

    dh._P0_RUNNING_TASK = None
    dh._P0_ACTIVE_TASK = None
    dh._P0_CANCEL_REQUESTED = False
    dh._FULL_PIPELINE_TASK = None
    dh._FULL_PIPELINE_ACTIVE_TASK = None
    dh._FULL_PIPELINE_CANCEL_REQUESTED = False
    dh._FULL_PIPELINE_CONTEXT.clear()
    dh._active_device_switch_task = None
    dh._inflight_p3_analyzer_tasks.clear()
    orch.capture_loop_task = None
    orch._current_running_node_task = None
    orch._current_running_node_id = None

    try:
        yield tmp_path
    finally:
        dh._P0_RUNNING_TASK = None
        dh._P0_ACTIVE_TASK = None
        dh._P0_CANCEL_REQUESTED = False
        dh._FULL_PIPELINE_TASK = None
        dh._FULL_PIPELINE_ACTIVE_TASK = None
        dh._FULL_PIPELINE_CANCEL_REQUESTED = False
        dh._FULL_PIPELINE_CONTEXT.clear()
        dh._active_device_switch_task = None
        dh._inflight_p3_analyzer_tasks.clear()
        orch.capture_loop_task = None
        orch._current_running_node_task = None
        orch._current_running_node_id = None
        state.active_project_background_tasks.clear()
        state.clear_deleted_project_id()
        state.clear_deleted_bundle_suppression()

        db.close_all_connections()
        db.DB_PATH = orig_db_path
        state.FRAMES_DIR = orig_frames_dir
        state.DIAGNOSTICS_TRACE_FILE = orig_trace_file
        state._WORKSPACE_MIRROR_TRACE_FILE = orig_mirror_trace_file
        state.project_diagnostics_trace.clear()
        state.project_diagnostics_trace.update(orig_trace_data)
        state.captured_frames.clear()
        state.captured_frames.update(orig_captured)
        state.document_lines.clear()
        state.document_lines.update(orig_doc)
        state.dag_state.clear()
        state.dag_state.update(orig_dag)
        state.orchestration_state.clear()
        state.orchestration_state.update(orig_orch)
        state.latest_telemetry.clear()
        state.latest_telemetry.update(orig_tel)
        state.multipart_bundle_state.clear()
        state.multipart_bundle_state.update(orig_mp)
        state.headless_telemetry_session.clear()
        state.headless_telemetry_session.update(orig_headless)
        state.capture_loop_running = orig_loop
        state.bundle_detect_running = orig_bd
        state.is_sequential_rescan_running = orig_rescan
        state.cancel_sequential_rescan = orig_cancel_rescan


@pytest.mark.asyncio
async def test_delete_project_while_auto_create_pipeline_is_initializing_stops_everything(isolated_delete_env):
    """
    Exact user scenario:
    1. User clicks New -> `auto_create_project_and_run_full_dag` runs P0, creates project,
       and enters G2 Initialize (`init_end` spinning).
    2. User opens the project and hits Delete while still initializing.
    3. Verify the background full pipeline & init task are cancelled immediately,
       Stage 2 (`start_dag_loop`) never launches, no project is resurrected, and
       DAG / pipeline status flags are all idle/False.
    """
    init_entered = asyncio.Event()
    init_cancelled = asyncio.Event()
    loop_started = False
    broadcasts = []

    async def fake_broadcast(msg):
        broadcasts.append(msg)

    async def fake_p0(**kwargs):
        proj = db.create_project(
            name="DIXUI_impact_part1.md",
            description="Auto-created part 1",
            target_total_lines=0,
            bundle_id="bundle_dixui_impact",
            bundle_name="DIXUI_impact",
            part_number=1,
            total_parts=8,
            part_file_name="DIXUI_impact_part1.md",
        )
        db.activate_project(proj["id"])
        state.load_persisted_state()
        return {
            "status": "success",
            "base_prefix": "DIXUI_impact",
            "opened_file_name": "DIXUI_impact_part1.md",
            "predetermined_parts": [{"part_number": 1, "file_name": "DIXUI_impact_part1.md"}],
            "bundle_totals": {"bundle_name": "DIXUI_impact"},
            "project": proj,
        }

    async def fake_initialize(serial=None, project_id=None, force_reset=False):
        with state.track_project_task("dag_initialize", project_id=project_id):
            state.dag_state["groups"]["initialize"]["status"] = "active"
            state.dag_state["nodes"]["init_end"].update({"status": "active", "is_active": True})
            state.dag_state["current_active_group"] = "initialize"
            state.dag_state["current_active_node"] = "init_end"
            init_entered.set()
            try:
                await asyncio.sleep(60.0)
            except asyncio.CancelledError:
                init_cancelled.set()
                raise

    async def fake_start_loop(payload=None):
        nonlocal loop_started
        loop_started = True
        return {"status": "started"}

    with patch.object(state.ws_manager, "broadcast", side_effect=fake_broadcast), \
         patch.object(dh, "get_active_adb_serial", new_callable=AsyncMock, return_value="mock-pixel-8"), \
         patch.object(dh, "execute_dag_group_markdown_file_change", side_effect=fake_p0), \
         patch.object(dh, "execute_dag_group_initialize", side_effect=fake_initialize), \
         patch.object(orch, "start_dag_loop", side_effect=fake_start_loop):

        launch_res = dh.launch_auto_new_project_full_pipeline_background(serial="mock-pixel-8")
        assert launch_res["status"] == "started"

        await asyncio.wait_for(init_entered.wait(), timeout=3.0)
        assert dh.is_full_pipeline_running() is True
        active_proj = db.get_active_project()
        assert active_proj is not None
        pid = active_proj["id"]

        # User hits Delete on the project while G2 Initialize (`init_end`) is actively running!
        del_res = await proj_router.delete_project(pid)

        assert del_res["status"] == "success"
        assert del_res["deleted_project_id"] == pid
        assert del_res["stopped_processes"]["stopped_any"] is True
        assert del_res["auto_pipeline_running"] is False
        assert del_res["p0_running"] is False
        assert del_res["capture_loop_running"] is False

        # Give the event loop a tick to ensure no post-cancel work executes
        await asyncio.sleep(0.05)

        assert init_cancelled.is_set(), "G2 Initialize coroutine was NOT cancelled on project delete!"
        assert loop_started is False, "Capture loop must NEVER launch after project was deleted!"
        assert dh.is_full_pipeline_running() is False
        assert dh.is_p0_group_running() is False
        assert dh._FULL_PIPELINE_LOCK.locked() is False
        assert state.capture_loop_running is False
        assert db.get_projects() == []
        assert db.get_active_project() is None
        assert state.dag_state["current_active_node"] is None
        assert state.dag_state["current_active_group"] is None
        assert state.dag_state["nodes"]["init_end"]["status"] == "idle"
        assert state.dag_state["nodes"]["init_end"]["is_active"] is False
        assert state.dag_state["groups"]["initialize"]["status"] == "idle"
        assert any(
            m.get("type") == "auto_new_project_pipeline_status" and m.get("status") == "cancelled"
            for m in broadcasts
        )
        assert any(
            m.get("type") == "project_init_progress" and m.get("status") == "cancelled"
            for m in broadcasts
        )


@pytest.mark.asyncio
async def test_delete_bundle_stops_running_p0_background_task(isolated_delete_env):
    """Deleting a bundle while P0 Bundle & Map Detect is running stops P0 immediately."""
    p0_entered = asyncio.Event()
    p0_cancelled = asyncio.Event()

    p1 = db.create_project(
        name="Alpha_part1.md",
        bundle_id="bundle_alpha",
        bundle_name="Alpha",
        part_number=1,
        total_parts=2,
        part_file_name="Alpha_part1.md",
    )
    db.create_project(
        name="Alpha_part2.md",
        bundle_id="bundle_alpha",
        bundle_name="Alpha",
        part_number=2,
        total_parts=2,
        part_file_name="Alpha_part2.md",
    )
    db.activate_project(p1["id"])
    state.load_persisted_state()

    async def fake_p0_locked(**kwargs):
        state.bundle_detect_running = True
        state.dag_state["groups"]["markdown_file_change"]["status"] = "active"
        state.dag_state["nodes"]["part_metadata_scan"].update({"status": "active", "is_active": True})
        state.dag_state["current_active_node"] = "part_metadata_scan"
        p0_entered.set()
        try:
            await asyncio.sleep(60.0)
        except asyncio.CancelledError:
            p0_cancelled.set()
            raise
        finally:
            state.bundle_detect_running = False

    with patch.object(state.ws_manager, "broadcast", new_callable=AsyncMock), \
         patch.object(dh, "_execute_dag_group_markdown_file_change_locked", side_effect=fake_p0_locked):

        res = dh.launch_p0_group_background(serial="mock-pixel-8", project_id=p1["id"])
        assert res["status"] == "started"
        await asyncio.wait_for(p0_entered.wait(), timeout=3.0)
        assert dh.is_p0_group_running() is True

        del_res = await proj_router.delete_project_bundle("bundle_alpha")

        assert del_res["status"] == "success"
        assert del_res["stopped_processes"]["stopped_any"] is True
        assert del_res["p0_running"] is False
        assert del_res["auto_pipeline_running"] is False
        assert p0_cancelled.is_set()
        assert dh.is_p0_group_running() is False
        assert dh._P0_GROUP_LOCK.locked() is False
        assert state.bundle_detect_running is False
        assert db.get_bundle_projects("bundle_alpha") == []
        assert state.dag_state["nodes"]["part_metadata_scan"]["status"] == "idle"
        assert state.dag_state["nodes"]["part_metadata_scan"]["is_active"] is False


@pytest.mark.asyncio
async def test_delete_project_stops_all_concurrent_background_workers(isolated_delete_env):
    """
    Deleting an active project must simultaneously cancel:
      - capture_loop_task
      - _current_running_node_task
      - _active_device_switch_task
      - _inflight_p3_analyzer_tasks[pid]
      - sequential_rescan registered task
      - local_ai_ocr_bg registered task
    """
    proj = db.create_project("Full_Workers_Test.md", target_total_lines=500)
    pid = proj["id"]
    db.activate_project(pid)
    state.load_persisted_state()

    cancelled_flags = {}

    def _make_sleeper(name: str):
        ev = asyncio.Event()
        cancelled_flags[name] = ev

        async def _coro():
            try:
                await asyncio.sleep(60.0)
            except asyncio.CancelledError:
                ev.set()
                raise

        return asyncio.create_task(_coro(), name=name)

    state.capture_loop_running = True
    state.is_sequential_rescan_running = True
    state.headless_telemetry_session["is_active"] = True
    state.dag_state["nodes"]["frame_acquire"].update({"status": "active", "is_active": True})
    state.dag_state["current_active_node"] = "frame_acquire"

    t_loop = _make_sleeper("capture_loop")
    orch.capture_loop_task = t_loop
    state.register_project_task(t_loop, label="capture_loop", project_id=pid)

    t_node = _make_sleeper("running_node")
    orch._current_running_node_task = t_node
    orch._current_running_node_id = "frame_acquire"

    t_switch = _make_sleeper("device_switch")
    dh._active_device_switch_task = t_switch
    state.register_project_task(t_switch, label="device_part_switch", project_id=pid)
    seq_before = dh._part_switch_seq

    t_p3 = _make_sleeper("p3_analyzer")
    dh._inflight_p3_analyzer_tasks[pid] = t_p3
    state.register_project_task(t_p3, label="post_capture_analyzer", project_id=pid)

    t_rescan = _make_sleeper("sequential_rescan")
    state.register_project_task(t_rescan, label="sequential_rescan", project_id=pid)

    t_ocr_bg = _make_sleeper("local_ai_ocr_bg")
    state.register_project_task(t_ocr_bg, label="local_ai_ocr_bg", project_id=pid)

    await asyncio.sleep(0)

    with patch.object(state.ws_manager, "broadcast", new_callable=AsyncMock):
        del_res = await proj_router.delete_project(pid)

    assert del_res["status"] == "success"
    assert del_res["stopped_processes"]["stopped_any"] is True
    assert del_res["stopped_processes"]["cancelled_count"] >= 6
    assert dh._part_switch_seq > seq_before

    for worker_name, ev in cancelled_flags.items():
        assert ev.is_set(), f"Background worker '{worker_name}' was NOT cancelled on project delete!"

    assert state.capture_loop_running is False
    assert state.is_sequential_rescan_running is False
    assert state.headless_telemetry_session.get("is_active") is False
    assert orch.capture_loop_task is None
    assert orch._current_running_node_task is None
    assert dh._active_device_switch_task is None
    assert pid not in dh._inflight_p3_analyzer_tasks
    assert len(state.active_project_background_tasks) == 0
    assert state.dag_state["current_active_node"] is None
    assert state.dag_state["nodes"]["frame_acquire"]["status"] == "idle"
    assert state.orchestration_state["status"] == "IDLE"


@pytest.mark.asyncio
async def test_delete_initializing_project_when_other_project_exists_resets_dag_and_stops_init(isolated_delete_env):
    """
    When Project A already exists (idle) and newly created Project B is deleted while
    initializing, Project B's init task is cancelled and DAG active states reset cleanly
    even though Project A becomes the active fallback project.
    """
    proj_a = db.create_project("Existing_Project_A.md", target_total_lines=250)
    proj_b = db.create_project("Initializing_Project_B.md", target_total_lines=0)
    db.activate_project(proj_b["id"])
    state.load_persisted_state()

    cancelled_b = asyncio.Event()

    async def _init_b():
        with state.track_project_task("dag_initialize", project_id=proj_b["id"]):
            state.dag_state["groups"]["initialize"]["status"] = "active"
            state.dag_state["nodes"]["init_end"].update({"status": "active", "is_active": True})
            state.dag_state["current_active_group"] = "initialize"
            state.dag_state["current_active_node"] = "init_end"
            try:
                await asyncio.sleep(60.0)
            except asyncio.CancelledError:
                cancelled_b.set()
                raise

    t_init_b = asyncio.create_task(_init_b())
    await asyncio.sleep(0.02)

    with patch.object(state.ws_manager, "broadcast", new_callable=AsyncMock):
        del_res = await proj_router.delete_project(proj_b["id"])

    assert del_res["status"] == "success"
    assert del_res["active_project"]["id"] == proj_a["id"]
    assert del_res["stopped_processes"]["stopped_any"] is True
    assert cancelled_b.is_set()
    assert t_init_b.done()
    assert state.dag_state["current_active_node"] is None
    assert state.dag_state["current_active_group"] is None
    assert state.dag_state["nodes"]["init_end"]["is_active"] is False
    assert state.dag_state["nodes"]["init_end"]["status"] != "active"
    assert state.dag_state["groups"]["initialize"]["status"] == "idle"


@pytest.mark.asyncio
async def test_delete_unrelated_inactive_project_only_stops_its_own_tasks(isolated_delete_env):
    """
    Deleting an unrelated inactive Project Z cancels Project Z's background tasks
    without killing an active capture loop belonging to unrelated Project A.
    """
    proj_a = db.create_project(
        "BundleA_part1.md",
        bundle_id="bundle_a",
        bundle_name="BundleA",
        part_number=1,
        total_parts=2,
    )
    proj_z = db.create_project(
        "BundleZ_part1.md",
        bundle_id="bundle_z",
        bundle_name="BundleZ",
        part_number=1,
        total_parts=1,
    )
    db.activate_project(proj_a["id"])
    state.load_persisted_state()

    a_cancelled = asyncio.Event()
    z_cancelled = asyncio.Event()

    async def _loop_a():
        try:
            await asyncio.sleep(60.0)
        except asyncio.CancelledError:
            a_cancelled.set()
            raise

    async def _analyzer_z():
        try:
            await asyncio.sleep(60.0)
        except asyncio.CancelledError:
            z_cancelled.set()
            raise

    state.capture_loop_running = True
    t_a = asyncio.create_task(_loop_a())
    orch.capture_loop_task = t_a
    state.register_project_task(
        t_a,
        label="capture_loop",
        project_id=proj_a["id"],
        bundle_id="bundle_a",
        bundle_name="BundleA",
    )

    t_z = asyncio.create_task(_analyzer_z())
    dh._inflight_p3_analyzer_tasks[proj_z["id"]] = t_z
    state.register_project_task(
        t_z,
        label="post_capture_analyzer",
        project_id=proj_z["id"],
        bundle_id="bundle_z",
        bundle_name="BundleZ",
    )
    await asyncio.sleep(0)

    try:
        with patch.object(state.ws_manager, "broadcast", new_callable=AsyncMock):
            del_res = await proj_router.delete_project(proj_z["id"])

        assert del_res["status"] == "success"
        assert z_cancelled.is_set(), "Deleted project Z's analyzer task must be cancelled!"
        assert not a_cancelled.is_set(), "Unrelated active project A's capture loop must stay running!"
        assert not t_a.done()
        assert db.get_project(proj_z["id"]) is None
        assert db.get_active_project()["id"] == proj_a["id"]
    finally:
        t_a.cancel()
        await asyncio.gather(t_a, return_exceptions=True)


@pytest.mark.asyncio
async def test_abort_project_stops_running_background_tasks(isolated_delete_env):
    """POST /api/projects/{project_id}/abort also cancels running background tasks."""
    proj = db.create_project("Abort_Target.md", target_total_lines=100)
    pid = proj["id"]
    db.activate_project(pid)
    state.load_persisted_state()

    aborted_ev = asyncio.Event()

    async def _running_init():
        with state.track_project_task("dag_initialize", project_id=pid):
            state.dag_state["nodes"]["init_end"].update({"status": "active", "is_active": True})
            try:
                await asyncio.sleep(60.0)
            except asyncio.CancelledError:
                aborted_ev.set()
                raise

    t = asyncio.create_task(_running_init())
    await asyncio.sleep(0.02)

    with patch.object(state.ws_manager, "broadcast", new_callable=AsyncMock):
        res = await proj_router.abort_project(pid)

    assert res["status"] == "success"
    assert res["stopped_processes"]["stopped_any"] is True
    assert aborted_ev.is_set()
    assert t.done()
    assert state.dag_state["nodes"]["init_end"]["is_active"] is False
    assert state.dag_state["nodes"]["init_end"]["status"] != "active"
    assert state.dag_state["current_active_node"] is None
