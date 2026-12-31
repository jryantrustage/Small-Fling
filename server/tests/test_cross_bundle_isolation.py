"""Regression tests ensuring cross-bundle contamination can never recur in DB, state, or DAG helpers."""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

SERVER_DIR = Path(__file__).resolve().parent.parent
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

import db
from services import state
from routers import dag_helpers


@pytest.fixture
def temp_db(tmp_path, monkeypatch):
    test_db_path = tmp_path / "test_rehydrate.db"
    monkeypatch.setattr(db, "DB_PATH", test_db_path)
    db.init_db()
    return test_db_path


def test_infer_bundle_metadata_blocks_cross_bundle_mismatch():
    meta = db._infer_bundle_metadata(
        name="CommonUI_develop_part2",
        part_file_name="CommonUI_develop_part2.md",
        bundle_id="bundle_dixui_impact",
        bundle_name="DIXUI_impact",
        part_number=2,
        total_parts=9,
    )
    assert meta["bundle_id"] == "bundle_commonui_develop"
    assert meta["bundle_name"] == "CommonUI_develop"
    assert meta["part_file_name"] == "CommonUI_develop_part2.md"
    assert meta["part_number"] == 2
    assert meta["total_parts"] == 9


def test_infer_bundle_metadata_preserves_valid_short_prefix_and_tech_stack():
    short_meta = db._infer_bundle_metadata(
        name="DIXUI_impact_part1",
        part_file_name="DIXUI_impact_part1.md",
        bundle_id="bundle_dixui",
        bundle_name="DIXUI",
        part_number=1,
        total_parts=8,
    )
    assert short_meta["bundle_id"] == "bundle_dixui"
    assert short_meta["bundle_name"] == "DIXUI"

    stack_meta = db._infer_bundle_metadata(
        name="DIXUI_impact_typescript-frontend_part1",
        part_file_name="DIXUI_impact_typescript-frontend_part1.md",
        bundle_id="bundle_dixui_impact_typescript_frontend",
        bundle_name="DIXUI_impact_typescript-frontend",
        part_number=1,
        total_parts=3,
    )
    assert stack_meta["bundle_id"] == "bundle_dixui_impact"
    assert stack_meta["bundle_name"] == "DIXUI_impact"
    assert stack_meta["tech_stack_folder"] == "typescript-frontend"


def test_create_and_update_project_refuse_cross_bundle_reparent(temp_db):
    created = db.create_project(
        name="CommonUI_develop_part2",
        bundle_id="bundle_dixui_impact",
        bundle_name="DIXUI_impact",
        part_number=2,
        total_parts=9,
        part_file_name="CommonUI_develop_part2.md",
    )
    assert created["bundle_id"] == "bundle_commonui_develop"
    assert created["bundle_name"] == "CommonUI_develop"

    # Attempting to update metadata to DIXUI_impact must NOT re-parent CommonUI_develop_part2.md
    ok = db.update_project_bundle_metadata(
        project_id=created["id"],
        bundle_id="bundle_dixui_impact",
        bundle_name="DIXUI_impact",
        part_number=2,
        total_parts=9,
    )
    assert ok is True
    reloaded = db.get_project(created["id"])
    assert reloaded["bundle_id"] == "bundle_commonui_develop"
    assert reloaded["bundle_name"] == "CommonUI_develop"


def test_activate_or_create_bundle_part_project_ignores_mismatched_caller_bundle(temp_db):
    dix_proj = db.create_project(
        name="DIXUI_impact_part8",
        bundle_id="bundle_dixui_impact",
        bundle_name="DIXUI_impact",
        part_number=8,
        total_parts=8,
        part_file_name="DIXUI_impact_part8.md",
    )
    db.activate_project(dix_proj["id"])

    orig_mp = dict(state.multipart_bundle_state)
    try:
        state.multipart_bundle_state.clear()
        state.multipart_bundle_state.update(
            {
                "bundle_id": "bundle_dixui_impact",
                "base_prefix": "DIXUI_impact",
                "total_parts": 8,
                "predetermined_parts": [
                    {
                        "part_number": 2,
                        "file_name": "analyzer-port-changes_26-12-30-10-13am_part2.md",
                        "base_prefix": "analyzer-port-changes_26-12-30-10-13am",
                        "codescan_index": [{"path": "c:/DevAnalysis/internal-open-source/analyzer-port-changes/src/components/CrossLayerTraceModal.tsx"}],
                    }
                ],
            }
        )
        with patch.object(state.ws_manager, "broadcast", new=AsyncMock()):
            res = asyncio.run(
                state.activate_or_create_bundle_part_project(
                    part_number=2,
                    file_name="CommonUI_develop_part2.md",
                    bundle_id="bundle_dixui_impact",
                    bundle_name="DIXUI_impact",
                    total_parts=9,
                    broadcast=False,
                )
            )
        proj = res["project"]
        assert proj["bundle_id"] == "bundle_commonui_develop"
        assert proj["bundle_name"] == "CommonUI_develop"
        assert proj["part_file_name"] == "CommonUI_develop_part2.md"
        # Ensure unrelated DevAnalysis predetermined metadata never leaked into the new part
        assert not proj.get("codescan_index")
    finally:
        state.multipart_bundle_state.clear()
        state.multipart_bundle_state.update(orig_mp)


def test_activate_bundle_part_does_not_leak_predetermined_from_other_bundle(temp_db):
    db.create_project(
        name="DIXUI_impact_part1",
        bundle_id="bundle_dixui_impact",
        bundle_name="DIXUI_impact",
        part_number=1,
        total_parts=8,
        part_file_name="DIXUI_impact_part1.md",
    )
    orig_mp = dict(state.multipart_bundle_state)
    captured_kwargs = {}

    async def _fake_activate(**kwargs):
        captured_kwargs.update(kwargs)
        return {
            "project": {
                "id": "proj_commonui_p2",
                "bundle_id": "bundle_commonui_develop",
                "bundle_name": "CommonUI_develop",
                "part_number": 2,
                "part_file_name": "CommonUI_develop_part2.md",
            },
            "frames": [],
            "file_name": "CommonUI_develop_part2.md",
        }

    try:
        state.multipart_bundle_state.clear()
        state.multipart_bundle_state.update(
            {
                "bundle_id": "bundle_analyzer_port_changes",
                "base_prefix": "analyzer-port-changes_26-12-30-10-13am",
                "total_parts": 3,
                "category_folder": "internal_Open_source",
                "predetermined_parts": [
                    {
                        "part_number": 2,
                        "file_name": "analyzer-port-changes_26-12-30-10-13am_part2.md",
                        "base_prefix": "analyzer-port-changes_26-12-30-10-13am",
                        "tech_stack_folder": "typescript-frontend",
                        "stack_part_number": 2,
                        "stack_total_parts": 3,
                    }
                ],
            }
        )
        from routers import projects as projects_router
        with (
            patch.object(state, "activate_or_create_bundle_part_project", side_effect=_fake_activate),
            patch.object(state, "clear_deleted_bundle_suppression"),
            patch.object(state.ws_manager, "broadcast", new=AsyncMock()),
            patch.object(projects_router, "_get_active_capture_lock_info", return_value={"is_capturing": False}),
        ):
            try:
                asyncio.run(
                    dag_helpers.switch_active_bundle_part_and_resume(
                        part_number=2,
                        file_name="CommonUI_develop_part2.md",
                        bundle_id="bundle_dixui_impact",
                        bundle_name="DIXUI_impact",
                        total_parts=9,
                    )
                )
            except Exception:
                # Downstream device/frame hydration steps are outside the scope of this guard assertion
                pass
        assert captured_kwargs.get("bundle_id") is None
        assert captured_kwargs.get("bundle_name") == "CommonUI_develop"
        assert captured_kwargs.get("file_name") == "CommonUI_develop_part2.md"
        assert captured_kwargs.get("tech_stack_folder") is None
        assert captured_kwargs.get("category_folder") is None
    finally:
        state.multipart_bundle_state.clear()
        state.multipart_bundle_state.update(orig_mp)
