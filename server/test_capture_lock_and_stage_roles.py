"""Isolated regression tests for:
1. Active-capture lock protection (never abort/clobber an active capture unless explicitly confirmed)
2. Non-disruptive read-only analysis endpoints (`inspect-view` & `?project_id=...`)
3. Single "capturing" vs "analyzing" stage & project role invariant in SessionManager
"""
import asyncio
import json
import sys
from pathlib import Path

import pytest

SERVER_DIR = Path(__file__).resolve().parent
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

import db
from services import state
from routers.frames_document import get_document, get_document_lines_endpoint, get_frames
from routers.projects import activate_project, inspect_project_readonly
from routers.dag_helpers import switch_active_bundle_part_and_resume
from services.session_manager import SessionContext, session_manager


def _unwrap_resp(val):
    if hasattr(val, "body"):
        return json.loads(val.body.decode("utf-8"))
    return val


def _seed_two_projects(monkeypatch, tmp_path: Path):
    """Creates an isolated temp SQLite database with two projects (`commonui_develop` and `InsuranceApp_Impact`)."""
    temp_db = tmp_path / "test_capture_lock.db"
    db.close_thread_connection()
    monkeypatch.setattr(db, "DB_PATH", temp_db)
    db.init_db()

    p_common = db.create_project(
        name="commonui_develop_part1",
        part_number=1,
        total_parts=2,
        bundle_id="bundle_commonui_develop",
        bundle_name="commonui_develop",
        part_file_name="commonui_develop_part1.md",
    )
    p_ins = db.create_project(
        name="InsuranceApp_Impact_part1",
        part_number=1,
        total_parts=2,
        bundle_id="bundle_insuranceapp_impact",
        bundle_name="InsuranceApp_Impact",
        part_file_name="InsuranceApp_Impact_part1.md",
    )

    # Seed frames and document lines for both projects
    db.save_frame(
        project_id=p_common["id"],
        frame_id="frame_common_1",
        filename="frame_common_1.png",
        top_line=1,
        bottom_line=40,
        page_index=1,
        status="processed",
        extracted_line_count=2,
    )
    db.save_document_lines(
        p_common["id"],
        {
            1: {"line_number": 1, "text": "// commonui line 1", "status": "verified", "source_frame_id": "frame_common_1"},
            2: {"line_number": 2, "text": "export const Button = () => null;", "status": "verified", "source_frame_id": "frame_common_1"},
        },
    )

    db.save_frame(
        project_id=p_ins["id"],
        frame_id="frame_ins_1",
        filename="frame_ins_1.png",
        top_line=1,
        bottom_line=50,
        page_index=1,
        status="processed",
        extracted_line_count=2,
    )
    db.save_frame(
        project_id=p_ins["id"],
        frame_id="frame_ins_2",
        filename="frame_ins_2.png",
        top_line=51,
        bottom_line=100,
        page_index=2,
        status="processed",
        extracted_line_count=2,
    )
    db.save_document_lines(
        p_ins["id"],
        {
            1: {"line_number": 1, "text": '{ "name": "insurance-app" }', "status": "verified", "source_frame_id": "frame_ins_1"},
            51: {"line_number": 51, "text": "export const PolicyCard = () => null;", "status": "verified", "source_frame_id": "frame_ins_2"},
        },
    )

    # Activate commonui_develop as the actively capturing project
    db.activate_project(p_common["id"])
    sess_def = session_manager.get_session("default")
    if sess_def is not None:
        sess_def.active_project_id = p_common["id"]
        sess_def.active_project_name = p_common["name"]
    state.captured_frames.clear()
    for _fr in db.get_frames(p_common["id"], include_boxes=False):
        state.captured_frames[_fr["frame_id"]] = _fr
    state.document_lines.clear()
    state.document_lines.update(db.get_document_lines(p_common["id"]))
    state.multipart_bundle_state["bundle_id"] = "bundle_commonui_develop"
    state.multipart_bundle_state["base_prefix"] = "commonui_develop"
    state.multipart_bundle_state["map_file_name"] = "commonui_develop_map.md"
    state.capture_loop_running = True

    return p_common, p_ins


def test_readonly_inspect_and_capture_lock_guards(monkeypatch, tmp_path: Path):
    """Switching to InsuranceApp_Impact while commonui_develop is capturing must NOT abort capture
    or mutate active_project_id / multipart_bundle_state unless abort_active_capture=True."""
    orig_loop = state.capture_loop_running
    orig_mp = dict(state.multipart_bundle_state)
    orig_pid = state.get_current_project_id()
    try:
        p_common, p_ins = _seed_two_projects(monkeypatch, tmp_path)

        # 1. Read-only inspect-view returns InsuranceApp_Impact without disturbing commonui_develop
        ro = asyncio.run(inspect_project_readonly(p_ins["id"]))
        assert ro["status"] == "analyzing_readonly"
        assert ro["read_only"] is True
        assert ro["capture_protected"] is True
        assert ro["project"]["id"] == p_ins["id"]
        assert len(ro["frames"]) == 2
        assert ro["document"]["total_lines"] == 2
        # Active capture state is 100% untouched
        assert state.capture_loop_running is True
        assert db.get_active_project()["id"] == p_common["id"]
        assert state.multipart_bundle_state["map_file_name"] == "commonui_develop_map.md"

        # 2. Read-only query params on /api/frames, /api/document, /api/document/lines return Project B
        ins_frames = _unwrap_resp(asyncio.run(get_frames(project_id=p_ins["id"])))
        assert [f["frame_id"] for f in ins_frames] == ["frame_ins_1", "frame_ins_2"]
        ins_doc = _unwrap_resp(asyncio.run(get_document(summary_only=False, project_id=p_ins["id"])))
        assert ins_doc["total_lines"] == 2
        assert ins_doc["project_id"] == p_ins["id"]
        ins_lines = _unwrap_resp(asyncio.run(get_document_lines_endpoint(from_line=1, to_line=100, around_line=None, follow_current=False, limit=50, project_id=p_ins["id"])))
        assert len(ins_lines["lines"]) == 2
        assert ins_lines["lines"][0]["text"] == '{ "name": "insurance-app" }'
        # In-memory capturing state STILL holds commonui_develop
        assert list(state.document_lines.keys()) == [1, 2]
        assert state.document_lines[1]["text"] == "// commonui line 1"

        # 3. POST /api/projects/{other}/activate WITHOUT abort_active_capture refuses to abort!
        act_guard = asyncio.run(activate_project(p_ins["id"], payload={"abort_active_capture": False}))
        assert act_guard["read_only"] is True
        assert act_guard["capture_protected"] is True
        assert act_guard["project"]["id"] == p_ins["id"]
        assert state.capture_loop_running is True
        assert db.get_active_project()["id"] == p_common["id"]
        assert state.multipart_bundle_state["bundle_id"] == "bundle_commonui_develop"

        # 4. POST /api/dag/multipart/activate-part WITHOUT abort_active_capture refuses to stop/hijack!
        part_guard = asyncio.run(
            switch_active_bundle_part_and_resume(
                part_number=1,
                file_name="InsuranceApp_Impact_part1.md",
                bundle_id="bundle_insuranceapp_impact",
                bundle_name="InsuranceApp_Impact",
                switch_device_file=False,
                resume_scan_if_running=False,
                abort_active_capture=False,
            )
        )
        assert part_guard["read_only"] is True
        assert part_guard["capture_protected"] is True
        assert part_guard["device_switch_queued"] is False
        assert state.capture_loop_running is True
        assert db.get_active_project()["id"] == p_common["id"]
        assert state.multipart_bundle_state["map_file_name"] == "commonui_develop_map.md"

        # 5. Uncaptured Part 2 of the SAME capturing bundle is ALSO protected when abort_active_capture=False!
        same_bundle_part2 = asyncio.run(
            switch_active_bundle_part_and_resume(
                part_number=2,
                file_name="commonui_develop_part2.md",
                bundle_id="bundle_commonui_develop",
                bundle_name="commonui_develop",
                abort_active_capture=False,
            )
        )
        assert same_bundle_part2["read_only"] is True
        assert same_bundle_part2["capture_protected"] is True
        assert state.capture_loop_running is True
        assert db.get_active_project()["id"] == p_common["id"]

        # 6. Explicit abort_active_capture=True DOES stop capture and switch active project cleanly
        act_abort = asyncio.run(activate_project(p_ins["id"], payload={"abort_active_capture": True}))
        assert act_abort.get("read_only") is not True
        assert act_abort["project"]["id"] == p_ins["id"]
        assert db.get_active_project()["id"] == p_ins["id"]
    finally:
        db.close_thread_connection()
        state.capture_loop_running = orig_loop
        state.multipart_bundle_state.clear()
        state.multipart_bundle_state.update(orig_mp)
        if orig_pid:
            sess_def = session_manager.get_session("default")
            if sess_def is not None:
                sess_def.active_project_id = orig_pid


def test_single_capturing_stage_and_project_role_invariant(monkeypatch, tmp_path: Path):
    """Across all stages and projects, strictly ONE stage and ONE project is designated 'capturing'
    and ALL other stages and projects are designated 'analyzing'."""
    orig_loop = state.capture_loop_running
    orig_mp = dict(state.multipart_bundle_state)
    orig_pid = state.get_current_project_id()
    extra_sid = None
    try:
        p_common, p_ins = _seed_two_projects(monkeypatch, tmp_path)
        sess_default = session_manager.get_session("default")
        assert sess_default is not None
        sess_default.active_project_id = p_common["id"]
        sess_default.active_project_name = p_common["name"]

        # Attach a second stage purely in-memory to verify strict multi-stage single-capturing invariant
        extra_sid = "sess_test_stage2"
        extra_ctx = SessionContext(
            session_id=extra_sid,
            name="Stage 2",
            containers=session_manager._make_fresh_containers(),
            active_project_id=p_ins["id"],
        )
        monkeypatch.setitem(session_manager._sessions, extra_sid, extra_ctx)

        listed = session_manager.list_sessions()
        assert len(listed) >= 2

        capturing_stages = [s for s in listed if s.get("stage_role") == "capturing"]
        analyzing_stages = [s for s in listed if s.get("stage_role") == "analyzing"]
        assert len(capturing_stages) == 1, f"Expected strictly 1 capturing stage, got {len(capturing_stages)}"
        assert len(analyzing_stages) == len(listed) - 1
        assert capturing_stages[0]["session_id"] == "default"
        assert capturing_stages[0]["capturing_project_id"] == p_common["id"]

        # Check every project row across every stage
        capturing_proj_rows = []
        analyzing_proj_rows = []
        for s in listed:
            for pr in s.get("projects_summary") or []:
                if pr.get("project_role") == "capturing":
                    capturing_proj_rows.append((s["session_id"], pr["project_id"]))
                else:
                    assert pr.get("project_role") == "analyzing"
                    analyzing_proj_rows.append((s["session_id"], pr["project_id"]))

        assert capturing_proj_rows == [("default", p_common["id"])]
        assert any(pid == p_ins["id"] for _, pid in analyzing_proj_rows)
    finally:
        db.close_thread_connection()
        state.capture_loop_running = orig_loop
        state.multipart_bundle_state.clear()
        state.multipart_bundle_state.update(orig_mp)
        if orig_pid:
            sess_def = session_manager.get_session("default")
            if sess_def is not None:
                sess_def.active_project_id = orig_pid
