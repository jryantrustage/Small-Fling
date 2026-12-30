"""
Tests for URI Resume Alignment & Desktop Teams Editor Switch-and-Continue
(`server/tests/test_workspace_resume_alignment.py`):
  1. Exact match (same project + part + line within viewport) -> `exact_match_resume` & auto-resume.
  2. Exact match on a 100%-completed project -> `exact_match_resume` with `should_auto_resume=False`.
  3. Different project open in Teams -> `prompt_switch_to_desktop` (`different_project`) and
     `switch_to_desktop` activates the opened project and continues aligned at `desktop_first_line`.
  4. Different part open in Teams -> `prompt_switch_to_desktop` (`different_part`).
  5. Same project & part, different line open in Teams -> `prompt_switch_to_desktop` (`different_line`)
     and `switch_to_desktop` continues aligned with the Teams editor line.
  6. Device disconnected & `keep_uri_view_only` -> restores URL view without starting capture.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Dict, List

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

SERVER_DIR = Path(__file__).resolve().parent.parent
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

import db  # noqa: E402
from routers import orchestration  # noqa: E402
from services import state  # noqa: E402
from services import workspace_resume_service as wrs  # noqa: E402


def _seed_project(
    *,
    project_id: str,
    name: str,
    bundle_id: str,
    bundle_name: str,
    part_number: int,
    total_parts: int,
    part_file_name: str,
    target_total_lines: int,
    last_captured_line: int,
    status: str = "active",
    is_active: int = 0,
) -> None:
    with db.get_connection() as conn:
        conn.execute(
            """
            INSERT INTO projects (
                id, name, bundle_id, bundle_name, part_number, total_parts,
                part_file_name, target_total_lines, declared_part_lines,
                status, is_active, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '2026-12-30T12:00:00Z', '2026-12-30T12:00:00Z');
            """,
            (
                project_id,
                name,
                bundle_id,
                bundle_name,
                part_number,
                total_parts,
                part_file_name,
                target_total_lines,
                target_total_lines,
                status,
                is_active,
            ),
        )
        if last_captured_line > 0:
            conn.execute(
                """
                INSERT INTO document_lines (project_id, line_number, line_text, updated_at)
                VALUES (?, ?, '// captured frontier line', '2026-12-30T12:00:00Z');
                """,
                (project_id, last_captured_line),
            )
        conn.commit()


@pytest.fixture
def resume_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    test_db_path = tmp_path / "workspace_resume_test.db"
    monkeypatch.setattr(db, "DB_PATH", test_db_path)
    db.close_thread_connection()
    db.init_db()

    # Ensure clean in-memory state flags
    monkeypatch.setattr(state, "capture_loop_running", False)

    _seed_project(
        project_id="proj_dixui_p1",
        name="DIXUI_impact_part1",
        bundle_id="bundle_dixui_impact",
        bundle_name="DIXUI_impact",
        part_number=1,
        total_parts=8,
        part_file_name="DIXUI_impact_part1.md",
        target_total_lines=10469,
        last_captured_line=4416,
        status="active",
        is_active=1,
    )
    _seed_project(
        project_id="proj_dixui_p8",
        name="DIXUI_impact_part8",
        bundle_id="bundle_dixui_impact",
        bundle_name="DIXUI_impact",
        part_number=8,
        total_parts=8,
        part_file_name="DIXUI_impact_part8.md",
        target_total_lines=16289,
        last_captured_line=4416,
        status="active",
        is_active=0,
    )
    _seed_project(
        project_id="proj_ins_p3",
        name="InsuranceApp_impact_part3",
        bundle_id="bundle_insuranceapp",
        bundle_name="InsuranceApp",
        part_number=3,
        total_parts=8,
        part_file_name="InsuranceApp_impact_part3.md",
        target_total_lines=20689,
        last_captured_line=900,
        status="active",
        is_active=0,
    )
    _seed_project(
        project_id="proj_mock_ipa",
        name="MockInsuranceProviderAdapter_develop",
        bundle_id="bundle_mockinsuranceprovideradapter_develop",
        bundle_name="MockInsuranceProviderAdapter_develop",
        part_number=1,
        total_parts=1,
        part_file_name="MockInsuranceProviderAdapter_develop.md",
        target_total_lines=4049,
        last_captured_line=4049,
        status="completed",
        is_active=0,
    )

    yield
    db.close_thread_connection()


@pytest.mark.asyncio
async def test_exact_match_resumes_uri_project_at_left_off_line(resume_env):
    async def mock_align(**_kwargs):
        return {
            "status": "teams markdown aligned",
            "device_connected": True,
            "is_aligned": True,
            "file_name": "DIXUI_impact_part8.md",
            "first_line_number": 4410,
            "last_line_number": 4455,
            "multipart_info": {
                "is_multipart": True,
                "base_prefix": "DIXUI_impact",
                "part_number": 8,
                "total_parts": 8,
            },
        }

    chk = await wrs.evaluate_uri_resume_alignment(
        project_id="proj_dixui_p8",
        bundle_id="bundle_dixui_impact",
        part_number=8,
        line_number=4416,
        alignment_checker=mock_align,
    )
    assert chk["decision"] == "exact_match_resume"
    assert chk["should_auto_resume"] is True
    assert chk["should_prompt_switch"] is False
    assert chk["matches"] == {"project": True, "part": True, "line": True}
    assert chk["recommended_resume_line"] == 4417

    started_calls: List[Dict[str, Any]] = []

    async def mock_start_loop(payload: Dict[str, Any]):
        started_calls.append(payload)
        return {"status": "started", "resume_top_line": payload.get("resume_from_line")}

    res = await wrs.execute_resume_align_and_continue(
        action="resume_uri",
        project_id="proj_dixui_p8",
        target_line=chk["recommended_resume_line"],
        start_capture=True,
        start_loop_fn=mock_start_loop,
    )
    assert res["capture_started"] is True
    assert res["resume_from_line"] == 4417
    assert db.get_active_project()["id"] == "proj_dixui_p8"
    assert len(started_calls) == 1
    assert started_calls[0]["project_id"] == "proj_dixui_p8"
    assert started_calls[0]["resume_from_line"] == 4417


@pytest.mark.asyncio
async def test_exact_match_on_completed_project_does_not_auto_start_capture(resume_env):
    async def mock_align(**_kwargs):
        return {
            "status": "teams markdown aligned",
            "device_connected": True,
            "is_aligned": True,
            "file_name": "MockInsuranceProviderAdapter_develop.md",
            "first_line_number": 4020,
            "last_line_number": 4049,
        }

    chk = await wrs.evaluate_uri_resume_alignment(
        project_id="proj_mock_ipa",
        part_number=1,
        line_number=4049,
        alignment_checker=mock_align,
    )
    assert chk["decision"] == "exact_match_resume"
    assert chk["should_auto_resume"] is False
    assert chk["uri_target"]["is_already_complete"] is True


@pytest.mark.asyncio
async def test_different_project_prompts_and_switches_aligned_to_teams_editor(resume_env):
    async def mock_align(**_kwargs):
        return {
            "status": "teams markdown aligned",
            "device_connected": True,
            "is_aligned": True,
            "file_name": "InsuranceApp_impact_part3.md",
            "first_line_number": 1205,
            "last_line_number": 1242,
            "multipart_info": {
                "is_multipart": True,
                "base_prefix": "InsuranceApp_impact",
                "part_number": 3,
                "total_parts": 8,
            },
        }

    chk = await wrs.evaluate_uri_resume_alignment(
        project_id="proj_dixui_p8",
        part_number=8,
        line_number=4416,
        alignment_checker=mock_align,
    )
    assert chk["decision"] == "prompt_switch_to_desktop"
    assert chk["should_prompt_switch"] is True
    assert chk["mismatch_reason"] == "different_project"
    assert chk["matches"]["project"] is False
    assert chk["desktop_detected"]["project_id"] == "proj_ins_p3"
    assert chk["desktop_detected"]["matched_existing_project"] is True
    assert chk["recommended_resume_line"] == 1205

    started_calls: List[Dict[str, Any]] = []

    async def mock_start_loop(payload: Dict[str, Any]):
        started_calls.append(payload)
        return {"status": "started", "resume_top_line": payload.get("resume_from_line")}

    res = await wrs.execute_resume_align_and_continue(
        action="switch_to_desktop",
        project_id=chk["desktop_detected"]["project_id"],
        file_name=chk["desktop_detected"]["file_name"],
        part_number=chk["desktop_detected"]["part_number"],
        desktop_first_line=chk["desktop_detected"]["first_line"],
        desktop_last_line=chk["desktop_detected"]["last_line"],
        start_capture=True,
        start_loop_fn=mock_start_loop,
    )
    assert res["capture_started"] is True
    assert res["resume_from_line"] == 1205
    assert db.get_active_project()["id"] == "proj_ins_p3"
    assert len(started_calls) == 1
    assert started_calls[0]["project_id"] == "proj_ins_p3"
    assert started_calls[0]["resume_from_line"] == 1205
    assert started_calls[0]["skip_folder_auto_detect"] is True


@pytest.mark.asyncio
async def test_different_part_and_different_line_mismatches_prompt_correctly(resume_env):
    # Case A: Same bundle (DIXUI), different part (Part 8 open while URL targets Part 1)
    async def mock_align_diff_part(**_kwargs):
        return {
            "status": "teams markdown aligned",
            "device_connected": True,
            "is_aligned": True,
            "file_name": "DIXUI_impact_part8.md",
            "first_line_number": 500,
            "last_line_number": 540,
        }

    chk_part = await wrs.evaluate_uri_resume_alignment(
        project_id="proj_dixui_p1",
        bundle_id="bundle_dixui_impact",
        part_number=1,
        line_number=4416,
        alignment_checker=mock_align_diff_part,
    )
    assert chk_part["decision"] == "prompt_switch_to_desktop"
    assert chk_part["mismatch_reason"] == "different_part"
    assert chk_part["matches"]["project"] is True
    assert chk_part["matches"]["part"] is False
    assert chk_part["desktop_detected"]["project_id"] == "proj_dixui_p8"

    # Case B: Exact same project & part (Part 8), scrolled to a faraway line (8900 vs 4416)
    async def mock_align_diff_line(**_kwargs):
        return {
            "status": "teams markdown aligned",
            "device_connected": True,
            "is_aligned": True,
            "file_name": "DIXUI_impact_part8.md",
            "first_line_number": 8900,
            "last_line_number": 8945,
        }

    chk_line = await wrs.evaluate_uri_resume_alignment(
        project_id="proj_dixui_p8",
        bundle_id="bundle_dixui_impact",
        part_number=8,
        line_number=4416,
        alignment_checker=mock_align_diff_line,
    )
    assert chk_line["decision"] == "prompt_switch_to_desktop"
    assert chk_line["mismatch_reason"] == "different_line"
    assert chk_line["matches"] == {"project": True, "part": True, "line": False}
    assert chk_line["recommended_resume_line"] == 8900


def test_http_endpoints_handle_disconnected_device_and_keep_view_only(resume_env, monkeypatch: pytest.MonkeyPatch):
    async def mock_disconnected(**_kwargs):
        return {
            "status": "device disconnected",
            "device_connected": False,
            "is_aligned": False,
            "file_name": "",
            "first_line_number": 0,
            "last_line_number": 0,
        }

    import services.adb_service as adb_srv
    monkeypatch.setattr(adb_srv, "check_and_update_alignment", mock_disconnected)

    app = FastAPI()
    app.include_router(orchestration.router)
    with TestClient(app) as client:
        r_chk = client.post(
            "/api/workspace/resume-check",
            json={"project_id": "proj_dixui_p8", "part_number": 8, "line_number": 4416},
        )
        assert r_chk.status_code == 200
        body = r_chk.json()
        assert body["decision"] == "device_disconnected"
        assert body["should_prompt_switch"] is False
        assert body["uri_target"]["project_id"] == "proj_dixui_p8"

        r_keep = client.post(
            "/api/workspace/resume-align-and-continue",
            json={
                "action": "keep_uri_view_only",
                "project_id": "proj_dixui_p8",
                "target_line": 4416,
                "start_capture": False,
            },
        )
        assert r_keep.status_code == 200
        assert r_keep.json()["capture_started"] is False
        assert r_keep.json()["action"] == "keep_uri_view_only"
