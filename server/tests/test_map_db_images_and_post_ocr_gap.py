"""
Regression tests for:
1) Recovering `_map.md` capture images (`is_map_frame = 1`) from session DB `frame_images`
   when local scratch PNGs or `<bundle_id>_map.json` snapshots are absent (DIXUI_impact_map.md).
2) Cross-session `get_frame_image_blob` serving across different Stage/session DBs.
3) Never short-circuiting `inspect_bundle_map_with_retry` or `PartMetadataScanNode` when a
   post-OCR gap remains even at >=95% coverage (CommonUI_develop_map.md 77-line [10384, 10460] gap).
"""

from __future__ import annotations

import asyncio
import io
import json
import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch

from PIL import Image
import pytest

SERVER_DIR = Path(__file__).resolve().parents[1]
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

import db
from services import state
import services.bundle_map_parser as bmp
from services.session_db_manager import SessionDBManager
import services.ui_automator_service as uas


def _make_tiny_png(color=(20, 80, 140)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (64, 48), color).save(buf, format="PNG")
    return buf.getvalue()


def test_resolve_bundle_map_artifact_and_summaries_discover_session_db_map_frames(tmp_path, monkeypatch):
    test_db_path = tmp_path / "rehydrate.db"
    empty_frames_dir = tmp_path / "empty_frames"
    empty_frames_dir.mkdir(parents=True, exist_ok=True)
    empty_maps_dir = tmp_path / "empty_maps"
    empty_maps_dir.mkdir(parents=True, exist_ok=True)

    monkeypatch.setattr(db, "DB_PATH", test_db_path)
    monkeypatch.setattr(state, "FRAMES_DIR", empty_frames_dir)
    monkeypatch.setattr(bmp, "get_bundle_maps_dir", lambda: empty_maps_dir)
    db.init_db()
    proj = db.create_project(
        name="DIXUI_impact_part1",
        bundle_id="bundle_dixui_impact",
        bundle_name="DIXUI_impact",
        part_number=1,
        total_parts=8,
        part_file_name="DIXUI_impact_part1.md",
    )
    with db.get_connection() as conn:
        conn.execute(
            "UPDATE projects SET declared_files_in_part = ?, declared_part_lines = ? WHERE id = ?;",
            (57, 9959, proj["id"]),
        )
        conn.commit()

    mgr = SessionDBManager()
    monkeypatch.setattr(mgr, "resolve_backend", lambda: "sqlite")
    monkeypatch.setattr(mgr, "_get_base_data_dir", lambda: tmp_path)
    mgr.ensure_session_database("default")
    mgr.ensure_session_database("other_sess")

    png_b = _make_tiny_png()
    for pg, (tl, bl) in enumerate([(1, 24), (24, 47), (48, 71)], start=1):
        fid = f"p0_map_dixui_impact_map_md_pg{pg}"
        mgr.upsert_frame_image_blobs(
            fid,
            highres_bytes=png_b,
            thumbnail_bytes=png_b,
            project_id="proj_test",
            bundle_id="bundle_dixui_impact",
            is_map_frame=True,
            page_index=pg,
            top_line=tl,
            bottom_line=bl,
            filename=f"{fid}.png",
            highres_mime="image/png",
            thumbnail_mime="image/webp",
            session_id="default",
        )

    import services.session_db_manager as sdm_mod
    monkeypatch.setattr(sdm_mod, "session_db_manager", mgr)
    bmp.invalidate_bundle_map_summaries_cache()

    # Cross-session blob lookup must succeed from `other_sess`
    blob = mgr.get_frame_image_blob("p0_map_dixui_impact_map_md_pg2", variant="highres", session_id="other_sess")
    assert blob is not None
    assert blob["data"] == png_b

    # Artifact resolution must recover all 3 map frames directly from session DB
    art = bmp.resolve_bundle_map_artifact("bundle_dixui_impact", "DIXUI_impact", "DIXUI_impact_map.md")
    assert len(art["map_frames"]) == 3
    assert art["map_frames"][0]["frame_id"] == "p0_map_dixui_impact_map_md_pg1"
    assert art["map_frames"][0]["top_line"] == 1
    assert art["map_frames"][0]["bottom_line"] == 24
    assert art["map_frames"][0]["image_url"] == "/api/frames/p0_map_dixui_impact_map_md_pg1/image"
    assert "/thumbnail?" in art["map_frames"][0]["thumbnail_url"]
    assert art["map_frames"][0]["exists"] is True

    # Summaries must report all 3 frames without falsely flagging needs_reocr on an already-hydrated bundle
    summaries = bmp.list_bundle_map_summaries()
    assert summaries["bundle_dixui_impact"]["map_frames_captured"] == 3
    assert summaries["bundle_dixui_impact"]["has_map_frames"] is True
    assert summaries["bundle_dixui_impact"]["needs_reocr"] is False


def test_inspect_bundle_map_with_retry_retries_post_ocr_gap_even_above_95_pct():
    calls = []

    async def _fake_scan(**kwargs):
        calls.append(kwargs)
        if len(calls) == 1:
            return {
                "success": False,
                "stop_gate_triggered": True,
                "parse_mode": "partial_parts_recovery",
                "gap_count": 1,
                "missing_lines_count": 77,
                "ocr_blocked_by_gaps": False,
                "total_parts": 9,
                "parts": [{"part_number": 1}, {"part_number": 2}],
                "ocr_map_lines": [{"line_number": i, "text": "{}"} for i in range(1, 50)],
                "map_eof_total_lines": 21781,
                "map_frames": [
                    {"page_index": 503, "frame_id": "pg503", "top_line": 10360, "bottom_line": 10383},
                    {"page_index": 504, "frame_id": "pg504", "top_line": 10461, "bottom_line": 10483},
                ],
                "audit": {"coverage_pct": 99.7, "gap_count": 1, "missing_lines_count": 77, "passed": False},
            }
        # Attempt 2 MUST receive OCR-corrected resume frames from Attempt 1
        assert kwargs.get("resume_partial_frames")
        assert kwargs["resume_partial_frames"][0]["bottom_line"] == 10383
        return {
            "success": True,
            "stop_gate_triggered": True,
            "parse_mode": "strict_json",
            "gap_count": 0,
            "missing_lines_count": 0,
            "ocr_blocked_by_gaps": False,
            "total_parts": 9,
            "parts": [{"part_number": i} for i in range(1, 10)],
            "ocr_map_lines": [{"line_number": i, "text": "{}"} for i in range(1, 100)],
            "map_eof_total_lines": 21781,
            "map_frames": [{"page_index": 1, "frame_id": "pg1", "top_line": 1, "bottom_line": 21781}],
            "audit": {"coverage_pct": 100.0, "gap_count": 0, "missing_lines_count": 0, "passed": True},
        }

    with (
        patch.object(uas, "scan_bundle_map_pages", new=AsyncMock(side_effect=_fake_scan)),
        patch.object(uas, "prepare_markdown_editor_window", new=AsyncMock(return_value={"actions": []})),
        patch("asyncio.sleep", new=AsyncMock()),
    ):
        res = asyncio.run(
            uas.inspect_bundle_map_with_retry(
                serial="real_device",
                display_id=2,
                map_file_name="CommonUI_develop_map.md",
                max_retries=2,
            )
        )

    assert len(calls) == 2
    assert res["success"] is True
    assert res["gap_count"] == 0
    assert len(res["parts"]) == 9


def test_part_metadata_scan_does_not_short_circuit_on_partial_disk_res_with_gap(tmp_path, monkeypatch):
    from dag_nodes.base import DagBlackboard
    from dag_nodes.part_metadata_scan_node import PartMetadataScanNode

    test_db_path = tmp_path / "rehydrate.db"
    monkeypatch.setattr(db, "DB_PATH", test_db_path)
    db.init_db()
    snap_dir = tmp_path / "bundle_maps"
    snap_dir.mkdir(parents=True, exist_ok=True)
    snap_path = snap_dir / "bundle_commonui_develop_map.json"
    snap_path.write_text(
        json.dumps({
            "bundle_id": "bundle_commonui_develop",
            "bundle_name": "CommonUI_develop",
            "map_file_name": "CommonUI_develop_map.md",
            "parse_mode": "partial_parts_recovery",
            "gap_count": 1,
            "missing_lines_count": 77,
            "map_eof_total_lines": 21781,
            "map_frames": [
                {"page_index": 503, "frame_id": "pg503", "top_line": 10360, "bottom_line": 10383},
            ],
        }),
        encoding="utf-8",
    )

    partial_disk_res = {
        "success": False,
        "parse_mode": "partial_parts_recovery",
        "gap_count": 1,
        "missing_lines_count": 77,
        "total_parts": 9,
        "parts": [{"part_number": 1}, {"part_number": 2}],
    }
    full_open_res = {
        "success": True,
        "parse_mode": "strict_json",
        "gap_count": 0,
        "missing_lines_count": 0,
        "stop_gate_triggered": True,
        "pre_ocr_gate_passed": True,
        "total_parts": 9,
        "parts": [{"part_number": i, "file_name": f"CommonUI_develop_part{i}.md"} for i in range(1, 10)],
        "map_frames": [],
        "map_eof_total_lines": 21781,
        "audit": {"passed": True, "integrity_pct": 100.0, "checks_passed": 8, "checks_total": 8, "coverage_pct": 100.0, "gap_count": 0, "missing_lines_count": 0, "discrepancies": [], "checks": []},
    }

    open_mock = AsyncMock(return_value={"success": True, "opened_file_name": "CommonUI_develop_map.md"})
    inspect_mock = AsyncMock(return_value=full_open_res)
    bb = DagBlackboard(
        payload={
            "serial": "real_device",
            "display_id": 2,
            "bundle_id": "bundle_commonui_develop",
            "bundle_name": "CommonUI_develop",
            "map_file_name": "CommonUI_develop_map.md",
            "reuse_parsed_map_json": True,
            "reuse_captured_map_frames": True,
            "force_rescan_verified": False,
            "predetermined_parts": [{"part_number": i, "file_name": f"CommonUI_develop_part{i}.md"} for i in range(1, 10)],
        }
    )

    with (
        patch.object(uas, "scan_existing_map_frames_from_disk", new=AsyncMock(return_value=partial_disk_res)),
        patch.object(uas, "open_bundle_map_file_in_teams", new=open_mock),
        patch.object(uas, "inspect_bundle_map_with_retry", new=inspect_mock),
        patch.object(state.ws_manager, "broadcast", new=AsyncMock()),
    ):
        asyncio.run(PartMetadataScanNode().execute(bb))

    assert open_mock.await_count == 1
    assert inspect_mock.await_count == 1
