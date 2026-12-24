"""
Comprehensive verification tests for:
  1. Multi-session concurrency isolation (independent active projects, DAG state,
     telemetry, frames, and session CRUD / stop / terminate lifecycle).
  2. Per-DAG-group stop (`POST /api/dag/groups/{group_id}/stop`) & global
     stop-all (`POST /api/dag/stop-all`) with `running_groups` / `is_any_dag_running`.
  3. Immediate process cancellation + complete artifact cleanup on project/bundle
     deletion AND strict cross-bundle `_map.md` overwrite prevention (ensuring a
     deleted/in-flight `CommonUi_develop_map.md` scan can NEVER overwrite `DIXUI_impact`).
"""

import asyncio
import copy
import json
import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

SERVER_DIR = Path(__file__).resolve().parents[1]
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

import config
import db
import main as server_main
from routers import dag_helpers as dh
from routers import orchestration as orch
from routers import projects as proj_router
from services import state
from services.session_manager import (
    DEFAULT_SESSION_ID,
    reset_current_session_id,
    session_manager,
    set_current_session_id,
)


@pytest.fixture
def isolated_env(tmp_path):
    orig_db_path = db.DB_PATH
    orig_frames_dir = state.FRAMES_DIR
    orig_storage_dir = config.STORAGE_DIR
    orig_all_dirs = list(db.ALL_FRAMES_DIRS)
    orig_trace_file = state.DIAGNOSTICS_TRACE_FILE
    orig_mirror_trace_file = state._WORKSPACE_MIRROR_TRACE_FILE
    orig_dag = copy.deepcopy(state.dag_state)
    orig_tel = copy.deepcopy(state.latest_telemetry)
    orig_mp = copy.deepcopy(state.multipart_bundle_state)
    orig_captured = copy.deepcopy(state.captured_frames)
    orig_doc = copy.deepcopy(state.document_lines)
    orig_orch = copy.deepcopy(state.orchestration_state)

    db.close_all_connections()
    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    frames_dir = tmp_path / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    storage_dir = tmp_path / "storage"
    storage_dir.mkdir(parents=True, exist_ok=True)

    db.DB_PATH = data_dir / "test_concurrency.db"
    state.FRAMES_DIR = frames_dir
    config.STORAGE_DIR = storage_dir
    db.ALL_FRAMES_DIRS[:] = [frames_dir]
    state.DIAGNOSTICS_TRACE_FILE = tmp_path / "trace.json"
    state._WORKSPACE_MIRROR_TRACE_FILE = tmp_path / "mirror_trace.json"
    db.init_db()

    # Reset default session cleanly
    tok = set_current_session_id(DEFAULT_SESSION_ID)
    try:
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
        state.reset_multipart_and_codescan_state(persist_trace=False)
        state.refresh_dag_state_from_catalog()
        def_sess = session_manager.get_session(DEFAULT_SESSION_ID)
        if def_sess:
            def_sess.clear_all_cancel()
            def_sess.running_group_tasks.clear()
            def_sess.active_project_id = None
    finally:
        reset_current_session_id(tok)

    # Remove any leftover non-default test sessions
    for s in list(session_manager.list_sessions()):
        if not s["is_default"]:
            session_manager.remove_session(s["session_id"])

    try:
        yield {
            "tmp_path": tmp_path,
            "data_dir": data_dir,
            "frames_dir": frames_dir,
            "storage_dir": storage_dir,
        }
    finally:
        for s in list(session_manager.list_sessions()):
            if not s["is_default"]:
                session_manager.remove_session(s["session_id"])
        tok2 = set_current_session_id(DEFAULT_SESSION_ID)
        try:
            def_sess = session_manager.get_session(DEFAULT_SESSION_ID)
            if def_sess:
                def_sess.clear_all_cancel()
                def_sess.running_group_tasks.clear()
                def_sess.active_project_id = None
            state.captured_frames.clear()
            state.captured_frames.update(orig_captured)
            state.document_lines.clear()
            state.document_lines.update(orig_doc)
            state.dag_state.clear()
            state.dag_state.update(orig_dag)
            state.latest_telemetry.clear()
            state.latest_telemetry.update(orig_tel)
            state.multipart_bundle_state.clear()
            state.multipart_bundle_state.update(orig_mp)
            state.orchestration_state.clear()
            state.orchestration_state.update(orig_orch)
            state.capture_loop_running = False
            state.bundle_detect_running = False
            state.clear_deleted_project_id()
            state.clear_deleted_bundle_suppression()
        finally:
            reset_current_session_id(tok2)

        db.close_all_connections()
        db.DB_PATH = orig_db_path
        state.FRAMES_DIR = orig_frames_dir
        config.STORAGE_DIR = orig_storage_dir
        db.ALL_FRAMES_DIRS[:] = orig_all_dirs
        state.DIAGNOSTICS_TRACE_FILE = orig_trace_file
        state._WORKSPACE_MIRROR_TRACE_FILE = orig_mirror_trace_file


def test_multi_session_isolation_and_crud(isolated_env):
    """Two concurrent sessions can view/activate different projects and keep isolated DAG/telemetry state."""
    p_dixui = db.create_project(
        "DIXUI_impact_part1.md",
        bundle_id="bundle_dixui_impact",
        bundle_name="DIXUI_impact",
        part_number=1,
        total_parts=8,
        part_file_name="DIXUI_impact_part1.md",
    )
    p_ins = db.create_project(
        "InsuranceApp_impact_part1.md",
        bundle_id="bundle_insuranceapp_impact",
        bundle_name="InsuranceApp_impact",
        part_number=1,
        total_parts=8,
        part_file_name="InsuranceApp_impact_part1.md",
    )

    client = TestClient(server_main.app)

    # Create two isolated sessions via REST API
    r_a = client.post("/api/sessions", json={"name": "Window Alpha"})
    assert r_a.status_code == 200
    sid_a = r_a.json()["session"]["session_id"]

    r_b = client.post("/api/sessions", json={"name": "Window Beta"})
    assert r_b.status_code == 200
    sid_b = r_b.json()["session"]["session_id"]
    assert sid_a != sid_b

    # Activate DIXUI in Window Alpha and InsuranceApp in Window Beta
    act_a = client.post(f"/api/projects/{p_dixui['id']}/activate", headers={"X-Small-Fling-Session": sid_a})
    assert act_a.status_code == 200
    act_b = client.post(f"/api/projects/{p_ins['id']}/activate", headers={"X-Small-Fling-Session": sid_b})
    assert act_b.status_code == 200

    # Verify each session STILL sees its own active project independently!
    cur_a = client.get("/api/projects/active", headers={"X-Small-Fling-Session": sid_a}).json()
    cur_b = client.get("/api/projects/active", headers={"X-Small-Fling-Session": sid_b}).json()
    assert cur_a["id"] == p_dixui["id"]
    assert cur_b["id"] == p_ins["id"]

    list_a = client.get("/api/projects", headers={"X-Small-Fling-Session": sid_a}).json()
    list_b = client.get("/api/projects", headers={"X-Small-Fling-Session": sid_b}).json()
    assert next(p for p in list_a if p["id"] == p_dixui["id"])["is_active"] == 1
    assert next(p for p in list_a if p["id"] == p_ins["id"])["is_active"] == 0
    assert next(p for p in list_b if p["id"] == p_ins["id"])["is_active"] == 1
    assert next(p for p in list_b if p["id"] == p_dixui["id"])["is_active"] == 0

    # Verify isolated runtime state (DAG/capture_loop_running) across sessions
    tok_a = set_current_session_id(sid_a)
    try:
        state.capture_loop_running = True
        state.latest_telemetry["status_message"] = "Alpha scanning DIXUI"
    finally:
        reset_current_session_id(tok_a)

    dag_a = client.get("/api/dag/status", headers={"X-Small-Fling-Session": sid_a}).json()
    dag_b = client.get("/api/dag/status", headers={"X-Small-Fling-Session": sid_b}).json()
    assert dag_a["capture_loop_running"] is True
    assert dag_a["is_any_dag_running"] is True
    assert "G3" in dag_a["running_group_codes"]
    assert dag_b["capture_loop_running"] is False
    assert dag_b["is_any_dag_running"] is False

    # List sessions reflects both with accurate active projects & running group badges
    sess_list = client.get("/api/sessions", headers={"X-Small-Fling-Session": sid_a}).json()["sessions"]
    by_id = {s["session_id"]: s for s in sess_list}
    assert sid_a in by_id and sid_b in by_id
    assert by_id[sid_a]["active_project_id"] == p_dixui["id"]
    assert by_id[sid_b]["active_project_id"] == p_ins["id"]
    assert by_id[sid_a]["is_any_dag_running"] is True
    assert by_id[sid_b]["is_any_dag_running"] is False

    # Terminate Window Alpha -> removed cleanly; Window Beta unaffected
    del_a = client.delete(f"/api/sessions/{sid_a}", headers={"X-Small-Fling-Session": sid_b})
    assert del_a.status_code == 200
    remaining_ids = {s["session_id"] for s in del_a.json()["sessions"]}
    assert sid_a not in remaining_ids
    assert sid_b in remaining_ids


@pytest.mark.asyncio
async def test_per_group_stop_and_stop_all(isolated_env):
    """Stopping G1 stops ONLY G1 while G3 keeps running; stop-all stops every running group."""
    sess = session_manager.create_new_session(name="StopTest")
    tok = set_current_session_id(sess.session_id)
    try:
        g1_cancelled = asyncio.Event()
        g3_cancelled = asyncio.Event()
        g5_cancelled = asyncio.Event()

        async def _worker(ev: asyncio.Event):
            try:
                await asyncio.sleep(60.0)
            except asyncio.CancelledError:
                ev.set()
                raise

        t_g1 = asyncio.create_task(_worker(g1_cancelled))
        t_g3 = asyncio.create_task(_worker(g3_cancelled))
        t_g5 = asyncio.create_task(_worker(g5_cancelled))

        sess.register_group_task("bundle_map_acquisition", t_g1)
        sess.register_group_task("part_capture_alignment", t_g3)
        sess.register_group_task("post_capture_analyzer", t_g5)
        state.bundle_detect_running = True
        state.capture_loop_running = True
        state.dag_state["groups"]["markdown_file_change"]["status"] = "active"
        state.dag_state["nodes"]["part_metadata_scan"].update({"status": "active", "is_active": True})
        state.dag_state["nodes"]["frame_acquire"].update({"status": "active", "is_active": True})
        state.dag_state["nodes"]["ast_compiler_validator"].update({"status": "active", "is_active": True})
        await asyncio.sleep(0)

        assert set(sess.get_running_groups()) >= {
            "bundle_map_acquisition",
            "part_capture_alignment",
            "post_capture_analyzer",
        }

        # 1. Stop ONLY G1
        with patch.object(state.ws_manager, "broadcast", new_callable=AsyncMock):
            res_g1 = await dh.stop_dag_group("G1")

        assert res_g1["status"] == "stopped"
        assert res_g1["group_code"] == "G1"
        assert g1_cancelled.is_set()
        assert sess.is_cancelled("bundle_map_acquisition") is True
        assert state.bundle_detect_running is False
        assert state.dag_state["nodes"]["part_metadata_scan"]["is_active"] is False
        # G3 & G5 MUST still be running!
        assert not g3_cancelled.is_set()
        assert not g5_cancelled.is_set()
        assert state.capture_loop_running is True
        assert "G3" in res_g1["running_group_codes"]
        assert "G5" in res_g1["running_group_codes"]
        assert res_g1["is_any_dag_running"] is True

        # 2. Stop ALL remaining groups
        with patch.object(state.ws_manager, "broadcast", new_callable=AsyncMock):
            res_all = await dh.stop_all_dag_groups(reason="Top-right Stop clicked")

        assert res_all["status"] == "stopped"
        assert g3_cancelled.is_set()
        assert g5_cancelled.is_set()
        assert state.capture_loop_running is False
        assert res_all["running_groups"] == []
        assert res_all["is_any_dag_running"] is False
        assert state.dag_state["current_active_node"] is None
    finally:
        reset_current_session_id(tok)
        session_manager.remove_session(sess.session_id)


@pytest.mark.asyncio
async def test_delete_bundle_cleans_all_artifacts_and_never_overwrites_other_bundle_map(isolated_env):
    """
    Reproduces exact user scenario:
    - DIXUI_impact exists with its own valid `bundle_dixui_impact_map.json` + `p0_map_dixui_impact_map_md_pg1.png`.
    - CommonUI_develop is actively being scanned by G1 (`Detecting _map.md...`) with map PNGs, map JSON,
      sandbox folder, and timeline JSON.
    - User deletes CommonUI_develop -> DIXUI_impact becomes selected.
    - Verifies:
      1. G1 task is cancelled IMMEDIATELY.
      2. ALL CommonUI_develop disk artifacts (map PNGs, map JSON, sandbox, timeline) are removed.
      3. DIXUI_impact's map JSON and map PNGs remain 100% intact and uncorrupted.
      4. `state.multipart_bundle_state` and `dag_state` hold ZERO stale `CommonUi_develop_map.md` references.
    """
    data_dir = isolated_env["data_dir"]
    frames_dir = isolated_env["frames_dir"]
    storage_dir = isolated_env["storage_dir"]

    # Create DIXUI_impact & its legitimate map artifacts
    p_dixui = db.create_project(
        "DIXUI_impact_part1.md",
        bundle_id="bundle_dixui_impact",
        bundle_name="DIXUI_impact",
        part_number=1,
        total_parts=8,
        part_file_name="DIXUI_impact_part1.md",
    )
    bmaps_dir = data_dir / "bundle_maps"
    bmaps_dir.mkdir(parents=True, exist_ok=True)
    dixui_map_json = bmaps_dir / "bundle_dixui_impact_map.json"
    dixui_map_json.write_text(json.dumps({
        "bundle_id": "bundle_dixui_impact",
        "bundle_name": "DIXUI_impact",
        "map_file_name": "DIXUI_impact_map.md",
        "total_project_files": 435,
    }), encoding="utf-8")
    dixui_map_png = frames_dir / "p0_map_dixui_impact_map_md_pg1.png"
    dixui_map_png.write_bytes(b"\x89PNG\r\n\x1a\n" + b"DIXUI")

    # Create CommonUI_develop & its artifacts + active G1 scan task
    p_common = db.create_project(
        "CommonUI_develop_part1.md",
        bundle_id="bundle_commonui_develop",
        bundle_name="CommonUI_develop",
        part_number=1,
        total_parts=5,
        part_file_name="CommonUI_develop_part1.md",
    )
    common_map_json = bmaps_dir / "bundle_commonui_develop_map.json"
    common_map_json.write_text(json.dumps({
        "bundle_id": "bundle_commonui_develop",
        "bundle_name": "CommonUI_develop",
        "map_file_name": "CommonUi_develop_map.md",
    }), encoding="utf-8")
    common_map_png = frames_dir / "p0_map_commonui_develop_map_md_pg1.png"
    common_map_png.write_bytes(b"\x89PNG\r\n\x1a\n" + b"COMMON")
    common_sandbox = storage_dir / "sandbox" / p_common["id"]
    common_sandbox.mkdir(parents=True, exist_ok=True)
    (common_sandbox / "index.ts").write_text("export const x = 1;", encoding="utf-8")
    tl_dir = storage_dir / "bundle_scan_timelines"
    tl_dir.mkdir(parents=True, exist_ok=True)
    common_timeline = tl_dir / "bundle_commonui_develop.json"
    common_timeline.write_text("{}", encoding="utf-8")

    # Even if user ALREADY switched active project to DIXUI_impact while CommonUI_develop G1 is running!
    db.activate_project(p_dixui["id"])
    state.multipart_bundle_state.update({
        "bundle_id": "bundle_commonui_develop",
        "base_prefix": "CommonUI_develop",
        "map_file_name": "CommonUi_develop_map.md",
        "bundle_map_summary": {
            "bundle_id": "bundle_commonui_develop",
            "bundle_name": "CommonUI_develop",
            "map_file_name": "CommonUi_develop_map.md",
        },
    })
    state.dag_state["groups"]["markdown_file_change"]["status"] = "active"
    state.dag_state["groups"]["markdown_file_change"]["bundle_map_summary"] = {
        "bundle_id": "bundle_commonui_develop",
        "map_file_name": "CommonUi_develop_map.md",
    }
    state.dag_state["nodes"]["part_metadata_scan"].update({
        "status": "active",
        "is_active": True,
        "map_file_name": "CommonUi_develop_map.md",
    })

    g1_cancelled = asyncio.Event()

    async def _running_common_g1():
        with state.track_project_task(
            "dag0_markdown_file_change",
            project_id=p_common["id"],
            bundle_id="bundle_commonui_develop",
            bundle_name="CommonUI_develop",
        ):
            try:
                await asyncio.sleep(60.0)
            except asyncio.CancelledError:
                g1_cancelled.set()
                raise

    t_common = asyncio.create_task(_running_common_g1())
    dh._P0_RUNNING_TASK = t_common
    session_manager.get_current_session().p0_running_task = t_common
    session_manager.get_current_session().register_group_task("bundle_map_acquisition", t_common)
    await asyncio.sleep(0)

    with patch.object(state.ws_manager, "broadcast", new_callable=AsyncMock):
        del_res = await proj_router.delete_project_bundle("bundle_commonui_develop")

    assert del_res["status"] == "success"
    assert g1_cancelled.is_set(), "G1 scan for deleted CommonUI_develop must be cancelled immediately!"
    assert not common_map_json.exists(), "Deleted bundle _map.json must be removed"
    assert not common_map_png.exists(), "Deleted bundle p0_map_*.png must be removed"
    assert not common_sandbox.exists(), "Deleted project sandbox directory must be removed"
    assert not common_timeline.exists(), "Deleted bundle timeline JSON must be removed"

    # DIXUI_impact artifacts must be 100% untouched!
    assert dixui_map_json.exists()
    assert json.loads(dixui_map_json.read_text(encoding="utf-8"))["map_file_name"] == "DIXUI_impact_map.md"
    assert dixui_map_png.exists()

    # Zero stale CommonUi_develop_map.md left in runtime state
    assert not state.multipart_bundle_state.get("map_file_name")
    assert state.multipart_bundle_state.get("bundle_map_summary") is None
    assert state.dag_state["groups"]["markdown_file_change"].get("bundle_map_summary") is None
    assert state.dag_state["nodes"]["part_metadata_scan"]["is_active"] is False


@pytest.mark.asyncio
async def test_part_metadata_scan_blocks_cross_bundle_map_overwrite(isolated_env):
    """Even if an active project switches mid-scan, PartMetadataScanNode pins identity & never overwrites DIXUI's map."""
    from dag_nodes.base import DagBlackboard
    from dag_nodes.part_metadata_scan_node import PartMetadataScanNode

    data_dir = isolated_env["data_dir"]
    bmaps_dir = data_dir / "bundle_maps"
    bmaps_dir.mkdir(parents=True, exist_ok=True)
    dixui_map_json = bmaps_dir / "bundle_dixui_impact_map.json"
    dixui_map_json.write_text(json.dumps({
        "bundle_id": "bundle_dixui_impact",
        "bundle_name": "DIXUI_impact",
        "map_file_name": "DIXUI_impact_map.md",
    }), encoding="utf-8")

    p_dixui = db.create_project(
        "DIXUI_impact_part1.md",
        bundle_id="bundle_dixui_impact",
        bundle_name="DIXUI_impact",
        part_number=1,
        total_parts=8,
        part_file_name="DIXUI_impact_part1.md",
    )
    db.activate_project(p_dixui["id"])

    # Simulate CommonUi_develop being deleted right as PartMetadataScanNode runs
    state.mark_bundle_deleted(["bundle_commonui_develop", "CommonUI_develop", "CommonUi_develop_map.md"])
    node = PartMetadataScanNode()
    bb = DagBlackboard(
        active_serial="mock-device",
        display_id=0,
        project_id=p_dixui["id"],
        payload={
            "bundle_id": "bundle_dixui_impact",
            "bundle_name": "DIXUI_impact",
            "map_file_name": "CommonUi_develop_map.md",
            "map_schema": {
                "project": "CommonUI_develop",
                "totalParts": 1,
                "totalFiles": 1,
                "parts": [{"partNumber": 1, "fileName": "CommonUI_develop_part1.md", "filesInPart": 1, "code_scan_index": []}],
            },
        },
    )
    # Mark deleted AFTER run start via a tiny wrapper, or verify pinning switches target away from bundle_dixui_impact
    with patch.object(state.ws_manager, "broadcast", new_callable=AsyncMock):
        try:
            await node.run(bb)
        except asyncio.CancelledError:
            pass

    # Critical assertion: bundle_dixui_impact_map.json MUST STILL be DIXUI_impact_map.md!
    dixui_after = json.loads(dixui_map_json.read_text(encoding="utf-8"))
    assert dixui_after["map_file_name"] == "DIXUI_impact_map.md"
    assert dixui_after["bundle_name"] == "DIXUI_impact"
