"""
Verification tests for:
  1. Delete all projects of a session (`DELETE /api/sessions/{session_id}/projects` and `DELETE /api/projects`)
     clearing all SQLite project tables, dynamic per-project tables, session DB tables,
     disk artifacts, sandbox files, and persisted workflow/telemetry data while keeping
     the session alive and leaving other sessions untouched.
  2. Delete all sessions (`DELETE /api/sessions`) wiping ALL non-default sessions, dynamic
     session databases, dynamic per-project tables, projects, maps, files, frames, and
     persisted workflow/telemetry data across SQLite, Control DB, and disk.
  3. Session pull-down (`GET /api/sessions`) returning project names and completion %
     for each project in every session.
  4. Hierarchical reproduction progress (`GET /api/projects/progress-hierarchy`) across:
       - Overall Project Reproduction
       - Overall Project Parts Reproduction (rollup + per-part)
       - Overall Files of Part Reproduction (rollup + per-file)
     broken down by phase: `image_capture`, `ocr_inspect`, and `sandbox_ide`.
"""

import copy
import io
import json
import sys
from pathlib import Path
from typing import Any, Dict

import pytest
from fastapi.testclient import TestClient
from PIL import Image

SERVER_DIR = Path(__file__).resolve().parents[1]
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

import config
import db
import main as server_main
from services import state
from services.bundle_map_parser import get_bundle_maps_dir
from services.frame_image_store import persist_captured_frame_images
from services.map_driven_workflow_service import persist_bundle_map_to_session_db
from services.session_db_manager import (
    get_project_dynamic_table_names,
    make_session_db_name,
    session_db_manager,
)
from services.session_manager import (
    DEFAULT_SESSION_ID,
    reset_current_session_id,
    session_manager,
    set_current_session_id,
)


def _png(color=(25, 45, 75)) -> bytes:
    im = Image.new("RGB", (240, 120), color)
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


def _two_part_dixui_schema() -> Dict[str, Any]:
    return {
        "schemaVersion": "1.0",
        "projectName": "DIXUI",
        "generatedBy": "Analyzer (Platform Scan)",
        "generatedAt": "2026-12-25T10:00:00Z",
        "totalParts": 2,
        "totalProjectFiles": 3,
        "totalSize": "12 KB",
        "totalSizeBytes": 12288,
        "totalPartFileBytes": 12288,
        "totalLines": 30,
        "totalChars": 1200,
        "parts": [
            {
                "fileName": "DIXUI_part1.md",
                "part": "1 of 2",
                "partIndex": 1,
                "totalParts": 2,
                "filesInPart": 2,
                "totalProjectFiles": 3,
                "partSize": "8 KB",
                "partSizeBytes": 8000,
                "partFileBytes": 8000,
                "partTotalLines": 20,
                "partTotalChars": 800,
                "directoryStructure": [
                    {
                        "path": ".storybook",
                        "files": [
                            {
                                "name": "fonts.d.ts",
                                "startLine": 1,
                                "endLine": 10,
                                "code_scan_index": {
                                    "#": 1,
                                    "path": "DIXUI/.storybook/fonts.d.ts",
                                    "lines": 6,
                                    "bytes": 120,
                                },
                            },
                            {
                                "name": "preview.ts",
                                "startLine": 11,
                                "endLine": 20,
                                "code_scan_index": {
                                    "#": 2,
                                    "path": "DIXUI/.storybook/preview.ts",
                                    "lines": 6,
                                    "bytes": 120,
                                },
                            },
                        ],
                    }
                ],
            },
            {
                "fileName": "DIXUI_part2.md",
                "part": "2 of 2",
                "partIndex": 2,
                "totalParts": 2,
                "filesInPart": 1,
                "totalProjectFiles": 3,
                "partSize": "4 KB",
                "partSizeBytes": 4000,
                "partFileBytes": 4000,
                "partTotalLines": 10,
                "partTotalChars": 400,
                "directoryStructure": [
                    {
                        "path": "src",
                        "files": [
                            {
                                "name": "index.ts",
                                "startLine": 1,
                                "endLine": 10,
                                "code_scan_index": {
                                    "#": 3,
                                    "path": "DIXUI/src/index.ts",
                                    "lines": 5,
                                    "bytes": 100,
                                },
                            }
                        ],
                    }
                ],
            },
        ],
    }


@pytest.fixture
def isolated_env(tmp_path):
    orig_db_path = db.DB_PATH
    orig_frames_dir = state.FRAMES_DIR
    orig_storage_dir = config.STORAGE_DIR
    orig_all_dirs = list(db.ALL_FRAMES_DIRS)
    orig_trace_file = state.DIAGNOSTICS_TRACE_FILE
    orig_mirror_trace_file = state._WORKSPACE_MIRROR_TRACE_FILE
    orig_rq_file = state.RECAPTURE_QUEUE_FILE
    orig_dag = copy.deepcopy(state.dag_state)
    orig_tel = copy.deepcopy(state.latest_telemetry)
    orig_mp = copy.deepcopy(state.multipart_bundle_state)
    orig_captured = copy.deepcopy(state.captured_frames)
    orig_doc = copy.deepcopy(state.document_lines)
    orig_orch = copy.deepcopy(state.orchestration_state)

    db.close_all_connections()
    session_db_manager.close_all()

    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    frames_dir = tmp_path / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    storage_dir = tmp_path / "storage"
    storage_dir.mkdir(parents=True, exist_ok=True)

    db.DB_PATH = data_dir / "test_bulk_progress.db"
    state.FRAMES_DIR = frames_dir
    config.STORAGE_DIR = storage_dir
    db.ALL_FRAMES_DIRS[:] = [frames_dir]
    state.DIAGNOSTICS_TRACE_FILE = tmp_path / "trace.json"
    state._WORKSPACE_MIRROR_TRACE_FILE = tmp_path / "mirror_trace.json"
    state.RECAPTURE_QUEUE_FILE = tmp_path / "recapture_queue.json"
    db.init_db()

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
        state.reset_multipart_and_codescan_state(persist_trace=False)
        state.refresh_dag_state_from_catalog()
        def_sess = session_manager.get_session(DEFAULT_SESSION_ID)
        if def_sess:
            def_sess.clear_all_cancel()
            def_sess.running_group_tasks.clear()
            def_sess.active_project_id = None
    finally:
        reset_current_session_id(tok)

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
        finally:
            reset_current_session_id(tok2)

        session_db_manager.close_all()
        db.close_all_connections()
        db.DB_PATH = orig_db_path
        state.FRAMES_DIR = orig_frames_dir
        config.STORAGE_DIR = orig_storage_dir
        db.ALL_FRAMES_DIRS[:] = orig_all_dirs
        state.DIAGNOSTICS_TRACE_FILE = orig_trace_file
        state._WORKSPACE_MIRROR_TRACE_FILE = orig_mirror_trace_file
        state.RECAPTURE_QUEUE_FILE = orig_rq_file


def test_delete_all_projects_of_session_clears_db_tables_telemetry_and_preserves_other_sessions(isolated_env):
    client = TestClient(server_main.app)
    sid_a = client.post("/api/sessions", json={"name": "Session A"}).json()["session"]["session_id"]
    sid_b = client.post("/api/sessions", json={"name": "Session B"}).json()["session"]["session_id"]

    # Populate Session A with 2 projects, telemetry, frames, dynamic tables, sandbox & persisted trace
    tok_a = set_current_session_id(sid_a)
    try:
        pa1 = db.create_project("DIXUI_part1.md", bundle_id="bundle_a", bundle_name="DIXUI", part_number=1, total_parts=2, target_total_lines=20)
        pa2 = db.create_project("DIXUI_part2.md", bundle_id="bundle_a", bundle_name="DIXUI", part_number=2, total_parts=2, target_total_lines=10)
        persist_bundle_map_to_session_db("bundle_a", _two_part_dixui_schema(), part_project_ids={1: pa1["id"], 2: pa2["id"]}, session_id=sid_a)
        persist_captured_frame_images("a_f1", _png(), project_id=pa1["id"], bundle_id="bundle_a", page_index=1, top_line=1, bottom_line=20, session_id=sid_a)
        db.save_frame(pa1["id"], "a_f1", "a_f1.png", 1, 20, 1)
        db.save_document_line(pa1["id"], 1, "# Part 1", True)
        db.save_project_telemetry(pa1["id"], {"phase": "CAPTURING", "current_page": 1}, {"total_tokens": 999})
        session_db_manager.persist_session_state(
            sid_a,
            active_project_id=pa1["id"],
            dag_state={"current_active_node": "capture_page"},
            telemetry={"phase": "CAPTURING", "current_page": 1},
            multipart_state={"bundle_id": "bundle_a"},
        )
        state.DIAGNOSTICS_TRACE_FILE.write_text(json.dumps({"project_id": pa1["id"], "current_status": "RUNNING"}), encoding="utf-8")
        sbx_a = config.STORAGE_DIR / "sandbox" / sid_a / pa1["id"] / "fonts.d.ts"
        sbx_a.parent.mkdir(parents=True, exist_ok=True)
        sbx_a.write_text("export {};\n", encoding="utf-8")
    finally:
        reset_current_session_id(tok_a)

    # Populate Session B with its own isolated project
    tok_b = set_current_session_id(sid_b)
    try:
        pb1 = db.create_project("Matrix_part1.md", bundle_id="bundle_b", bundle_name="Matrix", part_number=1, total_parts=1, target_total_lines=15)
        db.save_frame(pb1["id"], "b_f1", "b_f1.png", 1, 15, 1)
        db.save_project_telemetry(pb1["id"], {"phase": "IDLE", "current_page": 1}, {"total_tokens": 55})
    finally:
        reset_current_session_id(tok_b)

    exp_a_tables = sorted(
        list(get_project_dynamic_table_names(pa1["id"]).values())
        + list(get_project_dynamic_table_names(pa2["id"]).values())
    )
    assert len(session_db_manager.list_project_dynamic_tables(pa1["id"], session_id=sid_a)) == 4
    assert len(session_db_manager.list_project_dynamic_tables(pa2["id"], session_id=sid_a)) == 4

    # Delete ALL projects of Session A -> Session A stays alive, all its projects/tables/telemetry cleared, Session B untouched!
    res = client.delete(f"/api/sessions/{sid_a}/projects", headers={"X-Small-Fling-Session": sid_a})
    assert res.status_code == 200
    body = res.json()
    dp = body["deleted_projects"]
    assert set(dp["deleted_project_ids"]) == {pa1["id"], pa2["id"]}
    assert sorted(dp["dropped_tables"]) == exp_a_tables

    # Session A still exists, has 0 projects, 0 dynamic tables, empty Control DB telemetry
    ov_a = client.get(f"/api/sessions/{sid_a}/database").json()["database"]
    assert ov_a["projects_count"] == 0
    assert ov_a["dynamic_tables"] == []
    assert ov_a["images"]["total_images"] == 0
    assert ov_a["bundle_maps"] == []
    assert not (config.STORAGE_DIR / "sandbox" / sid_a).exists()
    assert db.get_project(pa1["id"]) is None
    assert db.get_project(pa2["id"]) is None
    with db.get_connection() as conn:
        assert conn.execute("SELECT COUNT(*) FROM project_telemetry WHERE project_id IN (?, ?);", (pa1["id"], pa2["id"])).fetchone()[0] == 0

    reg_a = next(r for r in session_db_manager.list_registered_sessions() if r["session_id"] == sid_a)
    assert reg_a["active_project_id"] == ""
    assert reg_a["dag_state"] == {}
    assert reg_a["telemetry"] == {}

    # Diagnostics trace reset cleanly
    trace_after = json.loads(state.DIAGNOSTICS_TRACE_FILE.read_text(encoding="utf-8"))
    assert trace_after["project_id"] is None

    # Session B is 100% untouched!
    assert db.get_project(pb1["id"]) is not None
    assert len(session_db_manager.list_project_dynamic_tables(pb1["id"], session_id=sid_b)) == 4


def test_delete_all_sessions_wipes_all_sessions_projects_dynamic_dbs_and_persisted_workflow_telemetry(isolated_env):
    client = TestClient(server_main.app)
    sid_1 = client.post("/api/sessions", json={"name": "Lab 1"}).json()["session"]["session_id"]
    sid_2 = client.post("/api/sessions", json={"name": "Lab 2"}).json()["session"]["session_id"]

    # Create projects & workflow telemetry across default, Lab 1, and Lab 2
    for sid, label in ((DEFAULT_SESSION_ID, "DefProj"), (sid_1, "Lab1Proj"), (sid_2, "Lab2Proj")):
        tok = set_current_session_id(sid)
        try:
            pr = db.create_project(f"{label}_part1.md", bundle_id=f"bundle_{label.lower()}", bundle_name=label, part_number=1, total_parts=1, target_total_lines=10)
            db.save_frame(pr["id"], f"f_{label}", f"f_{label}.png", 1, 10, 1)
            db.save_project_telemetry(pr["id"], {"phase": "OCR", "status_message": f"Running {label}"}, {"total_tokens": 123})
            session_db_manager.persist_session_state(
                sid,
                active_project_id=pr["id"],
                dag_state={"current_active_node": "ocr_batch"},
                telemetry={"phase": "OCR"},
                multipart_state={"bundle_id": f"bundle_{label.lower()}"},
            )
            sbx = config.STORAGE_DIR / "sandbox" / sid / pr["id"] / "app.ts"
            sbx.parent.mkdir(parents=True, exist_ok=True)
            sbx.write_text("export const x = 1;\n", encoding="utf-8")
        finally:
            reset_current_session_id(tok)

    bmaps_dir = get_bundle_maps_dir()
    bmaps_dir.mkdir(parents=True, exist_ok=True)
    snap_f = bmaps_dir / "bundle_lab1proj_map.json"
    snap_f.write_text('{"projectName": "Lab1Proj"}', encoding="utf-8")
    state.RECAPTURE_QUEUE_FILE.write_text(json.dumps([{"project_id": "any", "line_number": 5}]), encoding="utf-8")
    state.DIAGNOSTICS_TRACE_FILE.write_text(json.dumps({"project_id": "any", "current_status": "RUNNING"}), encoding="utf-8")

    db1 = isolated_env["data_dir"] / "sessions" / f"{make_session_db_name(sid_1)}.db"
    db2 = isolated_env["data_dir"] / "sessions" / f"{make_session_db_name(sid_2)}.db"
    assert db1.exists() and db2.exists()

    # Delete ALL sessions via `DELETE /api/sessions`
    del_all = client.delete("/api/sessions")
    assert del_all.status_code == 200
    body = del_all.json()
    assert set(body["cleanup"]["deleted_session_ids"]) >= {sid_1, sid_2}
    assert body["cleanup"]["reset_default"] is True
    assert body["projects"] == []
    assert [s["session_id"] for s in body["sessions"]] == [DEFAULT_SESSION_ID]

    # Dynamic DBs for sid_1 and sid_2 are physically dropped
    assert not db1.exists()
    assert not db2.exists()
    assert not snap_f.exists()

    # Zero projects, frames, document_lines, vfs_files, project_telemetry remain in SQLite
    with db.get_connection() as conn:
        for tbl in ("projects", "frames", "document_lines", "vfs_files", "project_telemetry", "project_reference_lines"):
            assert conn.execute(f"SELECT COUNT(*) FROM {tbl};").fetchone()[0] == 0

    # Control DB only has clean default session with empty persisted DAG/telemetry/multipart JSON
    reg_rows = session_db_manager.list_registered_sessions()
    assert [r["session_id"] for r in reg_rows] == [DEFAULT_SESSION_ID]
    assert reg_rows[0]["active_project_id"] == ""
    assert reg_rows[0]["dag_state"] == {}
    assert reg_rows[0]["telemetry"] == {}

    # Default session DB has 0 dynamic tables and 0 projects
    ov_def = client.get(f"/api/sessions/{DEFAULT_SESSION_ID}/database").json()["database"]
    assert ov_def["projects_count"] == 0
    assert ov_def["dynamic_tables"] == []

    # Persisted disk trace & recapture queue wiped
    assert json.loads(state.RECAPTURE_QUEUE_FILE.read_text(encoding="utf-8")) == []
    assert json.loads(state.DIAGNOSTICS_TRACE_FILE.read_text(encoding="utf-8"))["project_id"] is None


def test_session_pulldown_returns_project_names_and_completion_percentages(isolated_env):
    client = TestClient(server_main.app)
    sid = client.post("/api/sessions", json={"name": "Progress Window"}).json()["session"]["session_id"]

    tok = set_current_session_id(sid)
    try:
        # Part 1: 100% captured (20/20 lines), 100% OCR (20/20 lines), 50% sandbox (1 of 2 files verified) -> ~83.3%
        p1 = db.create_project("DIXUI_part1.md", bundle_id="bundle_dixui", bundle_name="DIXUI", part_number=1, total_parts=2, target_total_lines=20)
        # Part 2: 50% captured (5/10 lines), 0% OCR, 0% sandbox -> ~16.7%
        p2 = db.create_project("DIXUI_part2.md", bundle_id="bundle_dixui", bundle_name="DIXUI", part_number=2, total_parts=2, target_total_lines=10)
        persist_bundle_map_to_session_db("bundle_dixui", _two_part_dixui_schema(), part_project_ids={1: p1["id"], 2: p2["id"]}, session_id=sid)

        db.save_frame(p1["id"], "p1_f1", "p1_f1.png", 1, 20, 1)
        for ln in range(1, 21):
            db.save_document_line(p1["id"], ln, f"line {ln}", True)
        session_db_manager.update_map_file_verification(
            "bundle_dixui",
            1,
            1,
            {
                "project_id": p1["id"],
                "swarm_status": "verified",
                "ocr_lines": 6,
                "markers_paired": True,
                "sandbox_exists": True,
                "map_accurate": True,
                "accuracy_pct": 100.0,
            },
            session_id=sid,
        )

        db.save_frame(p2["id"], "p2_f1", "p2_f1.png", 1, 5, 1)
    finally:
        reset_current_session_id(tok)

    sess_resp = client.get("/api/sessions", headers={"X-Small-Fling-Session": sid}).json()
    s_rec = next(s for s in sess_resp["sessions"] if s["session_id"] == sid)
    assert s_rec["projects_count"] == 2
    assert 45.0 <= s_rec["overall_completion_pct"] <= 55.0

    by_pid = {p["project_id"]: p for p in s_rec["projects_summary"]}
    assert by_pid[p1["id"]]["name"] == "DIXUI_part1.md"
    assert by_pid[p1["id"]]["capture_pct"] == 100.0
    assert by_pid[p1["id"]]["ocr_pct"] == 100.0
    assert by_pid[p1["id"]]["sandbox_pct"] == 50.0
    assert abs(by_pid[p1["id"]]["completion_pct"] - 83.3) < 0.2

    assert by_pid[p2["id"]]["name"] == "DIXUI_part2.md"
    assert by_pid[p2["id"]]["capture_pct"] == 50.0
    assert by_pid[p2["id"]]["ocr_pct"] == 0.0
    assert by_pid[p2["id"]]["sandbox_pct"] == 0.0
    assert abs(by_pid[p2["id"]]["completion_pct"] - 16.7) < 0.2


def test_project_hierarchy_progress_across_project_parts_files_by_phase(isolated_env):
    client = TestClient(server_main.app)
    sid = client.post("/api/sessions", json={"name": "Hierarchy Lab"}).json()["session"]["session_id"]

    tok = set_current_session_id(sid)
    try:
        p1 = db.create_project("DIXUI_part1.md", bundle_id="bundle_dixui", bundle_name="DIXUI", part_number=1, total_parts=2, target_total_lines=20)
        p2 = db.create_project("DIXUI_part2.md", bundle_id="bundle_dixui", bundle_name="DIXUI", part_number=2, total_parts=2, target_total_lines=10)
        persist_bundle_map_to_session_db("bundle_dixui", _two_part_dixui_schema(), part_project_ids={1: p1["id"], 2: p2["id"]}, session_id=sid)

        # Part 1: Capture 100% (1..20), OCR 100% (1..20), File #1 sandbox 100%, File #2 sandbox 0%
        db.save_frame(p1["id"], "h_p1_f1", "h_p1_f1.png", 1, 20, 1)
        for ln in range(1, 21):
            db.save_document_line(p1["id"], ln, f"line {ln}", True)
        session_db_manager.update_map_file_verification(
            "bundle_dixui",
            1,
            1,
            {
                "project_id": p1["id"],
                "swarm_status": "verified",
                "ocr_lines": 6,
                "markers_paired": True,
                "sandbox_exists": True,
                "map_accurate": True,
                "accuracy_pct": 100.0,
            },
            session_id=sid,
        )

        # Part 2: Capture 50% (1..5 of 10), OCR 20% (2 of 10), Sandbox 0%
        db.save_frame(p2["id"], "h_p2_f1", "h_p2_f1.png", 1, 5, 1)
        db.save_document_line(p2["id"], 1, "p2 l1", True)
        db.save_document_line(p2["id"], 2, "p2 l2", True)
    finally:
        reset_current_session_id(tok)

    resp = client.get("/api/projects/progress-hierarchy", headers={"X-Small-Fling-Session": sid})
    assert resp.status_code == 200
    data = resp.json()

    # Level 1: Overall Project Reproduction by Phase
    ov = data["overall_reproduction"]
    assert ov["total_projects"] == 1
    assert ov["total_parts"] == 2
    assert ov["total_files"] == 3
    assert ov["phases"]["image_capture"]["pct"] == 75.0   # avg(100, 50)
    assert ov["phases"]["ocr_inspect"]["pct"] == 60.0     # avg(100, 20)
    assert ov["phases"]["sandbox_ide"]["pct"] == 25.0     # avg(50, 0)

    # Level 2: Bundle -> Overall Project Parts Reproduction by Phase
    bundle = data["bundles"][0]
    assert bundle["bundle_id"] == "bundle_dixui"
    assert bundle["parts_reproduction"]["total_parts"] == 2
    assert bundle["parts_reproduction"]["phases"]["image_capture"]["completed"] == 1
    assert bundle["parts_reproduction"]["phases"]["image_capture"]["pct"] == 50.0
    assert bundle["parts_reproduction"]["phases"]["ocr_inspect"]["completed"] == 1
    assert bundle["parts_reproduction"]["phases"]["sandbox_ide"]["completed"] == 0

    # Level 3: Part 1 -> Overall Files of Part Reproduction & per-file phase breakdown
    part1_node = next(pt for pt in bundle["parts"] if pt["project_id"] == p1["id"])
    assert part1_node["files_reproduction"]["total_files"] == 2
    assert part1_node["files_reproduction"]["phases"]["image_capture"]["pct"] == 100.0
    assert part1_node["files_reproduction"]["phases"]["ocr_inspect"]["pct"] == 100.0
    assert part1_node["files_reproduction"]["phases"]["sandbox_ide"]["pct"] == 50.0

    files_by_num = {f["file_number"]: f for f in part1_node["files"]}
    assert files_by_num[1]["name"] == "fonts.d.ts"
    assert files_by_num[1]["phases"]["image_capture"]["pct"] == 100.0
    assert files_by_num[1]["phases"]["ocr_inspect"]["pct"] == 100.0
    assert files_by_num[1]["phases"]["sandbox_ide"]["pct"] == 100.0

    assert files_by_num[2]["name"] == "preview.ts"
    assert files_by_num[2]["phases"]["image_capture"]["pct"] == 100.0
    assert files_by_num[2]["phases"]["ocr_inspect"]["pct"] == 100.0
    assert files_by_num[2]["phases"]["sandbox_ide"]["pct"] == 0.0
    assert "DIXUI" in data.get("session_description", "")


def test_dynamic_session_description_and_cascading_monitor_projects_tree_isolation(isolated_env):
    """
    Verifies:
      1. Session descriptions dynamically update to describe unique projects and Capture/OCR/Sandbox progress
         across `/api/sessions`, `/api/monitor/mobile-dashboard`, and `/api/monitor/projects-tree`.
      2. `/api/monitor/projects-tree?target_session_id=<sid>` strictly cascades ONLY that session's unique
         projects -> unique parts -> unique files with fine-grained attributes and 3-phase progress.
    """
    client = TestClient(server_main.app)
    sid_a = client.post("/api/sessions", json={"name": "Alpha Session"}).json()["session"]["session_id"]
    sid_b = client.post("/api/sessions", json={"name": "Beta Session"}).json()["session"]["session_id"]

    # Initially empty -> dynamic Standby description
    init_sess = client.get("/api/sessions", headers={"X-Small-Fling-Session": sid_a}).json()["sessions"]
    rec_a0 = next(s for s in init_sess if s["session_id"] == sid_a)
    assert "Standby" in rec_a0["description"]
    assert rec_a0["bundles_count"] == 0

    # Populate Session A with 2-part DIXUI bundle and partial progress
    tok_a = set_current_session_id(sid_a)
    try:
        pa1 = db.create_project("DIXUI_part1.md", bundle_id="bundle_dixui", bundle_name="DIXUI", part_number=1, total_parts=2, target_total_lines=20)
        pa2 = db.create_project("DIXUI_part2.md", bundle_id="bundle_dixui", bundle_name="DIXUI", part_number=2, total_parts=2, target_total_lines=10)
        persist_bundle_map_to_session_db("bundle_dixui", _two_part_dixui_schema(), part_project_ids={1: pa1["id"], 2: pa2["id"]}, session_id=sid_a)
        db.save_frame(pa1["id"], "alpha_p1_f1", "alpha_p1_f1.png", 1, 20, 1)
        for ln in range(1, 21):
            db.save_document_line(pa1["id"], ln, f"alpha line {ln}", True)
        session_db_manager.update_map_file_verification(
            "bundle_dixui",
            1,
            1,
            {
                "project_id": pa1["id"],
                "swarm_status": "verified",
                "ocr_lines": 6,
                "ocr_bytes": 120,
                "markers_paired": True,
                "sandbox_exists": True,
                "map_accurate": True,
                "accuracy_pct": 100.0,
            },
            session_id=sid_a,
        )
    finally:
        reset_current_session_id(tok_a)

    # Populate Session B with an isolated standalone bundle ("BetaCore")
    tok_b = set_current_session_id(sid_b)
    try:
        pb1 = db.create_project("BetaCore_part1.md", bundle_id="bundle_betacore", bundle_name="BetaCore", part_number=1, total_parts=1, target_total_lines=10)
        db.save_frame(pb1["id"], "beta_p1_f1", "beta_p1_f1.png", 1, 10, 1)
        for ln in range(1, 11):
            db.save_document_line(pb1["id"], ln, f"beta line {ln}", True)
    finally:
        reset_current_session_id(tok_b)

    # 1. `/api/sessions` reflects dynamic descriptions per session
    sessions_after = client.get("/api/sessions", headers={"X-Small-Fling-Session": sid_a}).json()["sessions"]
    rec_a = next(s for s in sessions_after if s["session_id"] == sid_a)
    rec_b = next(s for s in sessions_after if s["session_id"] == sid_b)
    assert "DIXUI" in rec_a["description"]
    assert "Cap" in rec_a["description"] and "OCR" in rec_a["description"] and "SBX" in rec_a["description"]
    assert rec_a["bundles_count"] == 1
    assert "BetaCore" in rec_b["description"]
    assert "DIXUI" not in rec_b["description"]

    # 2. `/api/monitor/mobile-dashboard` carries live dynamic descriptions on sessions + selected_session
    dash_a = client.get(f"/api/monitor/mobile-dashboard?target_session_id={sid_a}").json()
    assert dash_a["selected_session_id"] == sid_a
    assert "DIXUI" in dash_a["selected_session"]["description"]
    assert dash_a["selected_session"]["bundles_count"] == 1
    dash_card_b = next(c for c in dash_a["sessions"] if c["session_id"] == sid_b)
    assert "BetaCore" in dash_card_b["description"]

    # 3. `/api/monitor/projects-tree` strictly scopes unique projects -> unique parts -> unique files by session!
    tree_a = client.get(f"/api/monitor/projects-tree?target_session_id={sid_a}").json()
    assert tree_a["session_id"] == sid_a
    assert [b["bundle_id"] for b in tree_a["bundles"]] == ["bundle_dixui"]
    assert "DIXUI" in tree_a["session_summary"]["description"]
    assert tree_a["session_summary"]["unique_projects_count"] == 1
    assert tree_a["session_summary"]["total_parts"] == 2
    assert tree_a["session_summary"]["total_files"] == 3

    bundle_a = tree_a["bundles"][0]
    assert len(bundle_a["parts"]) == 2
    assert bundle_a["phases"]["image_capture"]["pct"] == 50.0
    p1_node = next(pt for pt in bundle_a["parts"] if pt["part_number"] == 1)
    assert p1_node["files_count"] == 2
    assert p1_node["matched_files_count"] == 1
    f1 = next(f for f in p1_node["files"] if f["file_number"] == 1)
    assert f1["file_name"] == "fonts.d.ts"
    assert f1["declared_bytes"] == 120
    assert f1["ocr_lines"] == 6
    assert f1["markers_paired"] is True
    assert f1["phases"]["sandbox_ide"]["pct"] == 100.0
    assert f1["overall_pct"] == 100.0
    assert f1["tuning_profile"] == "typescript_js"

    tree_b = client.get(f"/api/monitor/projects-tree?target_session_id={sid_b}").json()
    assert tree_b["session_id"] == sid_b
    assert [b["bundle_id"] for b in tree_b["bundles"]] == ["bundle_betacore"]
    assert "BetaCore" in tree_b["session_summary"]["description"]
    assert "DIXUI" not in tree_b["session_summary"]["description"]
