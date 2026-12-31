"""
Regression tests verifying that once `<bundle_id>_map.json` has been successfully parsed,
the pipeline NEVER unnecessarily re-runs `_map.md` image capture (or redundant disk re-OCR
or editor-to-folder exit):
  1. `is_bundle_map_snapshot_successfully_parsed` & `load_parsed_bundle_map_snapshot`
     validation rules + strict cross-bundle identity isolation.
  2. `PartMetadataScanNode` short-circuits directly from parsed `_map.json` (0 Teams opens,
     0 phone image captures, 0 disk re-OCRs) while hydrating SQLite parts, 0c, and 0d.
  3. Unparsed / blocked / partial `_map.json` snapshots STILL run live capture.
  4. Explicit `force_rescan_verified=True` overrides the parsed cache AND protects the
     existing valid `_map.json` from premature deletion if the rescan cancels or fails.
  5. `predetermine_bundle_from_folder_screenshot` skips exiting an open bundle file to
     the folder list when `_map.json` is already parsed.
  6. `inspect_bundle_map_with_retry` never starts Attempt 2 image capture when Attempt 1
     already parsed all declared parts with 0 gaps.
  7. Full G1 group (`execute_dag_group_markdown_file_change`) skips `_map.md` image capture
     when `_map.json` is already parsed.
"""

from __future__ import annotations

import asyncio
import copy
import json
from pathlib import Path
from typing import Any, Dict, List
from unittest.mock import AsyncMock, patch

import numpy as np
import pytest

import db
from dag_nodes.base import DagBlackboard
from dag_nodes.part_metadata_scan_node import PartMetadataScanNode
from routers import dag_helpers
from services import bundle_map_parser as bmp
from services import state
from services import ui_automator_service as uas


def _build_valid_parsed_commonui_snapshot(
    *,
    bundle_id: str = "bundle_commonui_develop",
    bundle_name: str = "CommonUI_develop",
    map_file_name: str = "CommonUI_develop_map.md",
    audit_passed: bool = True,
    parse_mode: str = "strict_json",
    captured_at: str = "2026-12-30T17:45:00.000000",
) -> Dict[str, Any]:
    raw_schema = {
        "schemaVersion": "1.0",
        "projectName": bundle_name,
        "generatedBy": "Analyzer",
        "generatedAt": "2026-12-30T17:00:00.000Z",
        "totalParts": 2,
        "totalProjectFiles": 3,
        "totalSize": "12.0 KB",
        "totalSizeBytes": 12288,
        "totalPartFileBytes": 12400,
        "totalLines": 300,
        "totalChars": 12288,
        "parts": [
            {
                "fileName": f"{bundle_name}_part1.md",
                "part": "1 of 2",
                "partIndex": 1,
                "totalParts": 2,
                "filesInPart": 2,
                "totalProjectFiles": 3,
                "partSize": "8.0 KB",
                "partSizeBytes": 8192,
                "partFileBytes": 8250,
                "partTotalLines": 200,
                "partTotalChars": 8192,
                "directoryStructure": [
                    {
                        "path": "src/components",
                        "files": [
                            {
                                "name": "Button.tsx",
                                "startLine": 3,
                                "endLine": 102,
                                "code_scan_index": {
                                    "#": 1,
                                    "path": f"{bundle_name}/src/components/Button.tsx",
                                    "lines": 100,
                                    "bytes": 4096,
                                },
                            },
                            {
                                "name": "Modal.tsx",
                                "startLine": 105,
                                "endLine": 204,
                                "code_scan_index": {
                                    "#": 2,
                                    "path": f"{bundle_name}/src/components/Modal.tsx",
                                    "lines": 100,
                                    "bytes": 4096,
                                },
                            },
                        ],
                    }
                ],
            },
            {
                "fileName": f"{bundle_name}_part2.md",
                "part": "2 of 2",
                "partIndex": 2,
                "totalParts": 2,
                "filesInPart": 1,
                "totalProjectFiles": 3,
                "partSize": "4.0 KB",
                "partSizeBytes": 4096,
                "partFileBytes": 4150,
                "partTotalLines": 100,
                "partTotalChars": 4096,
                "directoryStructure": [
                    {
                        "path": "src/hooks",
                        "files": [
                            {
                                "name": "useTheme.ts",
                                "startLine": 3,
                                "endLine": 102,
                                "code_scan_index": {
                                    "#": 1,
                                    "path": f"{bundle_name}/src/hooks/useTheme.ts",
                                    "lines": 100,
                                    "bytes": 4096,
                                },
                            }
                        ],
                    }
                ],
            },
        ],
    }

    stitched_md = (
        f"# {bundle_name} (Bundle Map)\n\n"
        f"> **Generated by Analyzer** | 2026-12-30T17:00:00.000Z\n"
        f"> Total Parts: **2** | Total Project Files: **3**\n"
        f"> Total Size: **12.0 KB** | Total Lines: **300** | Total Characters: **12,288**\n\n"
        f"<!-- CODESCAN_MAP_START -->\n"
        f"```json\n"
        f"{json.dumps(raw_schema, indent=2)}\n"
        f"```\n"
        f"<!-- CODESCAN_MAP_END -->\n"
    )
    ocr_lines = [
        {"line_number": i, "text": ln, "confidence": 0.99, "frame_id": "p0_map_pg1", "page_index": 1}
        for i, ln in enumerate(stitched_md.splitlines(), start=1)
    ]
    norm_parts = [
        bmp.normalize_map_part_entry(pt, raw_schema, map_file_name=map_file_name)
        for pt in raw_schema["parts"]
    ]
    return {
        "bundle_id": bundle_id,
        "bundle_name": bundle_name,
        "map_file_name": map_file_name,
        "map_files": [map_file_name],
        "captured_at": captured_at,
        "parse_mode": parse_mode,
        "ocr_lines_source": "captured_ocr",
        "map_frames_captured": 2,
        "frames_deduplicated": True,
        "duplicates_skipped": 0,
        "gap_count": 0,
        "capture_gap_count": 0,
        "missing_lines_count": 0,
        "gap_ranges": [],
        "reposition_count": 0,
        "surgical_fills_count": 0,
        "pre_ocr_gate_passed": True,
        "ocr_blocked_by_gaps": False,
        "map_eof_total_lines": len(ocr_lines),
        "map_size_bytes": len(stitched_md.encode("utf-8")),
        "map_start_line": 7,
        "map_end_line": len(ocr_lines),
        "stop_gate_triggered": True,
        "stop_gate_reason": "codescan_map_end_reached",
        "total_parts": 2,
        "total_project_files": 3,
        "total_size_kb": 12.0,
        "total_size_bytes": 12288,
        "total_lines": 300,
        "total_chars": 12288,
        "map_frames": [
            {"page_index": 1, "frame_id": "p0_map_pg1", "top_line": 1, "bottom_line": len(ocr_lines)},
        ],
        "ocr_map_lines": ocr_lines,
        "stitched_markdown": stitched_md,
        "raw_schema": raw_schema,
        "parts": norm_parts,
        "audit": {
            "passed": audit_passed,
            "integrity_pct": 100.0 if audit_passed else 87.5,
            "checks_passed": 8 if audit_passed else 7,
            "checks_total": 8,
            "coverage_pct": 100.0,
            "total_expected_lines": len(ocr_lines),
            "captured_unique_lines": len(ocr_lines),
            "gap_count": 0,
            "missing_lines_count": 0,
            "missing_line_ranges": [],
            "checks": [
                {"id": "line_continuity", "passed": True},
                {"id": "map_end_stop_gate", "passed": True},
                {"id": "parts_completeness", "passed": True},
                {"id": "file_count_checksum", "passed": True},
                {"id": "line_count_checksum", "passed": True},
                {"id": "byte_size_checksum", "passed": True},
                {"id": "char_count_checksum", "passed": True},
                {"id": "file_invariants", "passed": audit_passed},
            ],
        },
    }


@pytest.fixture
def isolated_map_env(tmp_path, monkeypatch):
    data_dir = tmp_path / "data"
    frames_dir = tmp_path / "frames"
    maps_dir = data_dir / "bundle_maps"
    data_dir.mkdir(parents=True, exist_ok=True)
    frames_dir.mkdir(parents=True, exist_ok=True)
    maps_dir.mkdir(parents=True, exist_ok=True)

    db_path = data_dir / "rehydrate_test.db"
    monkeypatch.setattr(db, "DB_PATH", db_path)
    db.init_db()

    monkeypatch.setattr(state, "FRAMES_DIR", frames_dir)
    monkeypatch.setattr(bmp, "get_bundle_maps_dir", lambda: maps_dir)
    bmp.invalidate_bundle_map_summaries_cache()

    orig_dag = copy.deepcopy(state.dag_state)
    orig_mp = copy.deepcopy(state.multipart_bundle_state)
    orig_tel = copy.deepcopy(state.latest_telemetry)
    state.clear_deleted_bundle_suppression(None)
    state.multipart_bundle_state.clear()
    try:
        yield {
            "tmp_path": tmp_path,
            "data_dir": data_dir,
            "frames_dir": frames_dir,
            "maps_dir": maps_dir,
            "db_path": db_path,
        }
    finally:
        state.dag_state.clear()
        state.dag_state.update(orig_dag)
        state.multipart_bundle_state.clear()
        state.multipart_bundle_state.update(orig_mp)
        state.latest_telemetry.clear()
        state.latest_telemetry.update(orig_tel)
        bmp.invalidate_bundle_map_summaries_cache()


def test_is_bundle_map_snapshot_successfully_parsed_validation():
    valid = _build_valid_parsed_commonui_snapshot()
    assert bmp.is_bundle_map_snapshot_successfully_parsed(valid, expected_map_file_name="CommonUI_develop_map.md") is True

    # Repaired JSON with 0 gaps, 100% line coverage, and all parts parsed still avoids redundant image capture
    repaired_7of8 = _build_valid_parsed_commonui_snapshot(audit_passed=False, parse_mode="ocr_repaired_json")
    assert bmp.is_bundle_map_snapshot_successfully_parsed(repaired_7of8) is True

    # Unparsed / partial / blocked / gapped snapshots MUST return False
    for bad_mut in (
        {"parts": [], "raw_schema": {}},
        {"parse_mode": "blocked_by_gaps", "ocr_blocked_by_gaps": True},
        {"parse_mode": "captured_pending_ocr", "ocr_lines_source": "pending_ocr"},
        {"parse_mode": "capturing_live", "live_capturing": True},
        {"parse_mode": "partial_parts_recovery"},
        {"pre_ocr_gate_passed": False},
        {"gap_count": 1, "missing_lines_count": 20},
        {"audit": {**valid["audit"], "coverage_pct": 48.05, "gap_count": 1, "passed": False}},
        {"total_parts": 9},  # only 2 parts parsed vs 9 declared
        {"stop_gate_triggered": False, "audit": {**valid["audit"], "passed": False}},
    ):
        cand = copy.deepcopy(valid)
        cand.update(bad_mut)
        assert bmp.is_bundle_map_snapshot_successfully_parsed(cand) is False, f"Should reject {bad_mut}"


def test_load_parsed_bundle_map_snapshot_blocks_cross_bundle_collisions(isolated_map_env):
    maps_dir = isolated_map_env["maps_dir"]

    mock_ipa = _build_valid_parsed_commonui_snapshot(
        bundle_id="bundle_mockinsuranceprovideradapter_develop",
        bundle_name="MockInsuranceProviderAdapter_develop",
        map_file_name="MockInsuranceProviderAdapter_develop_map.md",
    )
    (maps_dir / "bundle_mockinsuranceprovideradapter_develop_map.json").write_text(
        json.dumps(mock_ipa, indent=2), encoding="utf-8"
    )

    matrix_old = _build_valid_parsed_commonui_snapshot(
        bundle_id="bundle_matrix_main_26_11_25_3_52pm",
        bundle_name="Matrix_main_26-11-25-3-52pm",
        map_file_name="Matrix_main_26-11-25-3-52pm_map.md",
    )
    (maps_dir / "bundle_matrix_main_26_11_25_3_52pm_map.json").write_text(
        json.dumps(matrix_old, indent=2), encoding="utf-8"
    )

    # Distinct bundle whose name is a substring of MockInsuranceProviderAdapter MUST NOT cross-match
    assert bmp.load_parsed_bundle_map_snapshot(
        "bundle_insuranceprovideradapter", "InsuranceProviderAdapter", "InsuranceProviderAdapter_map.md"
    ) is None

    # Distinct timestamped bundle MUST NOT cross-match
    assert bmp.load_parsed_bundle_map_snapshot(
        "bundle_matrix_main_26_12_02_9_14am", "Matrix_main_26-12-02-9-14am", "Matrix_main_26-12-02-9-14am_map.md"
    ) is None

    # Unrelated bundle MUST NOT match
    assert bmp.load_parsed_bundle_map_snapshot(
        "bundle_commonui_develop", "CommonUI_develop", "CommonUI_develop_map.md"
    ) is None

    # Exact matching bundle loads cleanly with reused flag and 0 capture attempts
    hit = bmp.load_parsed_bundle_map_snapshot(
        "bundle_mockinsuranceprovideradapter_develop",
        "MockInsuranceProviderAdapter_develop",
        "MockInsuranceProviderAdapter_develop_map.md",
    )
    assert hit is not None
    assert hit["reused_parsed_map_json"] is True
    assert hit["image_capture_skipped"] is True
    assert hit["attempts"] == 0
    assert len(hit["parts"]) == 2


@pytest.mark.asyncio
async def test_part_metadata_scan_skips_image_capture_and_disk_ocr_when_map_json_parsed(isolated_map_env, monkeypatch):
    maps_dir = isolated_map_env["maps_dir"]
    snap_path = maps_dir / "bundle_commonui_develop_map.json"
    orig_captured_at = "2026-12-30T17:45:00.000000"
    snap_path.write_text(
        json.dumps(_build_valid_parsed_commonui_snapshot(captured_at=orig_captured_at), indent=2),
        encoding="utf-8",
    )

    disk_ocr_mock = AsyncMock(side_effect=AssertionError("Must NOT re-OCR disk frames when _map.json is parsed!"))
    open_map_mock = AsyncMock(side_effect=AssertionError("Must NOT open _map.md in Teams when _map.json is parsed!"))
    inspect_map_mock = AsyncMock(side_effect=AssertionError("Must NOT run _map.md image capture when _map.json is parsed!"))

    monkeypatch.setattr(uas, "scan_existing_map_frames_from_disk", disk_ocr_mock)
    monkeypatch.setattr(uas, "open_bundle_map_file_in_teams", open_map_mock)
    monkeypatch.setattr(uas, "inspect_bundle_map_with_retry", inspect_map_mock)

    node = PartMetadataScanNode()
    bb = DagBlackboard(
        active_serial="192.168.86.98:38333",
        display_id=4,
        payload={
            "bundle_id": "bundle_commonui_develop",
            "bundle_name": "CommonUI_develop",
            "map_file_name": "CommonUI_develop_map.md",
            "total_parts": 2,
            "force_run": True,
            "reopen_target_part": False,
        },
    )

    with patch.object(state.ws_manager, "broadcast", new=AsyncMock()):
        res = await node.execute_core(bb)

    assert res.status == "success", f"Expected success, got: {res.error or res.message}"
    assert res.data["reused_parsed_map_json"] is True
    assert res.data["image_capture_skipped"] is True
    assert res.data["map_integrity_passed"] is True
    disk_ocr_mock.assert_not_awaited()
    open_map_mock.assert_not_awaited()
    inspect_map_mock.assert_not_awaited()

    hydrated = db.get_bundle_projects("bundle_commonui_develop")
    assert len(hydrated) == 2
    assert sorted(p["part_file_name"] for p in hydrated) == [
        "CommonUI_develop_part1.md",
        "CommonUI_develop_part2.md",
    ]
    p1 = next(p for p in hydrated if p["part_number"] == 1)
    assert len(p1.get("codescan_index") or []) == 2

    persisted = json.loads(snap_path.read_text(encoding="utf-8"))
    assert persisted["captured_at"] == orig_captured_at
    assert len(persisted["parts"]) == 2


@pytest.mark.asyncio
async def test_part_metadata_scan_runs_capture_when_map_json_is_blocked_by_gaps(isolated_map_env, monkeypatch):
    maps_dir = isolated_map_env["maps_dir"]
    snap_path = maps_dir / "bundle_commonui_develop_map.json"
    snap_path.write_text(
        json.dumps({
            "bundle_id": "bundle_commonui_develop",
            "bundle_name": "CommonUI_develop",
            "map_file_name": "CommonUI_develop_map.md",
            "parse_mode": "blocked_by_gaps",
            "ocr_blocked_by_gaps": True,
            "pre_ocr_gate_passed": False,
            "gap_count": 1,
            "missing_lines_count": 11315,
            "total_parts": 9,
            "parts": [],
        }),
        encoding="utf-8",
    )

    valid_snap = _build_valid_parsed_commonui_snapshot()
    open_map_mock = AsyncMock(return_value={
        "status": "success",
        "success": True,
        "opened_file_name": "CommonUI_develop_map.md",
        "actions": [],
    })
    inspect_map_mock = AsyncMock(return_value={
        **valid_snap,
        "success": True,
        "attempts": 1,
    })

    monkeypatch.setattr(uas, "scan_existing_map_frames_from_disk", AsyncMock(return_value=None))
    monkeypatch.setattr(uas, "open_bundle_map_file_in_teams", open_map_mock)
    monkeypatch.setattr(uas, "inspect_bundle_map_with_retry", inspect_map_mock)

    node = PartMetadataScanNode()
    bb = DagBlackboard(
        active_serial="192.168.86.98:38333",
        display_id=4,
        payload={
            "bundle_id": "bundle_commonui_develop",
            "bundle_name": "CommonUI_develop",
            "map_file_name": "CommonUI_develop_map.md",
            "total_parts": 2,
            "force_run": True,
            "reopen_target_part": False,
        },
    )

    with patch.object(state.ws_manager, "broadcast", new=AsyncMock()):
        res = await node.execute_core(bb)

    assert res.status == "success"
    assert res.data["reused_parsed_map_json"] is False
    open_map_mock.assert_awaited_once()
    inspect_map_mock.assert_awaited_once()


@pytest.mark.asyncio
async def test_force_rescan_verified_overrides_cache_without_destroying_valid_map_on_cancel(isolated_map_env, monkeypatch):
    maps_dir = isolated_map_env["maps_dir"]
    snap_path = maps_dir / "bundle_commonui_develop_map.json"
    snap_path.write_text(
        json.dumps(_build_valid_parsed_commonui_snapshot(), indent=2),
        encoding="utf-8",
    )

    open_map_mock = AsyncMock(return_value={
        "status": "success",
        "success": True,
        "opened_file_name": "CommonUI_develop_map.md",
        "actions": [],
    })
    inspect_map_mock = AsyncMock(side_effect=asyncio.CancelledError("user cancelled forced rescan"))

    monkeypatch.setattr(uas, "open_bundle_map_file_in_teams", open_map_mock)
    monkeypatch.setattr(uas, "inspect_bundle_map_with_retry", inspect_map_mock)

    node = PartMetadataScanNode()
    bb = DagBlackboard(
        active_serial="192.168.86.98:38333",
        display_id=4,
        payload={
            "bundle_id": "bundle_commonui_develop",
            "bundle_name": "CommonUI_develop",
            "map_file_name": "CommonUI_develop_map.md",
            "force_rescan_verified": True,
            "reopen_target_part": False,
        },
    )

    with patch.object(state.ws_manager, "broadcast", new=AsyncMock()):
        with pytest.raises(asyncio.CancelledError):
            await node.execute_core(bb)

    open_map_mock.assert_awaited_once()
    # Existing valid parsed _map.json MUST still exist intact on disk!
    assert snap_path.exists()
    preserved = json.loads(snap_path.read_text(encoding="utf-8"))
    assert len(preserved["parts"]) == 2
    assert bmp.is_bundle_map_snapshot_successfully_parsed(preserved) is True


@pytest.mark.asyncio
async def test_predetermine_bundle_skips_folder_exit_when_map_json_already_parsed(isolated_map_env, monkeypatch):
    maps_dir = isolated_map_env["maps_dir"]
    (maps_dir / "bundle_commonui_develop_map.json").write_text(
        json.dumps(_build_valid_parsed_commonui_snapshot(), indent=2),
        encoding="utf-8",
    )

    dummy_img = np.zeros((1080, 1920, 3), dtype=np.uint8)
    monkeypatch.setattr(uas, "get_active_adb_serial", AsyncMock(return_value="192.168.86.98:38333"))
    monkeypatch.setattr(uas, "detect_external_display_id", AsyncMock(return_value=4))
    monkeypatch.setattr(uas, "_capture_decoded_frame", AsyncMock(return_value=(b"\x89PNGfake", dummy_img)))
    monkeypatch.setattr(uas, "scan_folder_markdown_files_cv", lambda img: {"is_folder_view": False, "files": []})
    monkeypatch.setattr(
        uas,
        "exit_markdown_to_folder_list",
        AsyncMock(side_effect=AssertionError("Must NOT exit open part editor when _map.json is already parsed!")),
    )

    with patch(
        "alignment_engine.detect_teams_markdown_alignment",
        return_value={
            "is_aligned": True,
            "file_name": "CommonUI_develop_part2.md",
            "is_map_file": False,
            "back_button_coords": [40, 40],
        },
    ):
        res = await uas.predetermine_bundle_from_folder_screenshot(
            serial="192.168.86.98:38333",
            display_id=4,
            force_rescan=True,
            reopen_editor=False,
        )

    assert res["status"] == "cached"
    assert res["reused_parsed_map_json"] is True
    assert res["map_file_name"] == "CommonUI_develop_map.md"
    assert len(res["predetermined_parts"]) == 2
    assert res["current_part"] == 2


@pytest.mark.asyncio
async def test_inspect_bundle_map_with_retry_never_repeats_after_parsed_zero_gap_parts(monkeypatch):
    calls = {"n": 0}
    valid_snap = _build_valid_parsed_commonui_snapshot(audit_passed=False, parse_mode="ocr_repaired_json")

    async def fake_scan(**kwargs):
        calls["n"] += 1
        return {
            **valid_snap,
            "success": False,  # e.g., non-capture text audit mismatch on 1 path
            "stop_gate_triggered": True,
            "gap_count": 0,
            "ocr_blocked_by_gaps": False,
        }

    monkeypatch.setattr(uas, "scan_bundle_map_pages", fake_scan)
    monkeypatch.setattr(uas, "prepare_markdown_editor_window", AsyncMock(return_value={"actions": []}))

    res = await uas.inspect_bundle_map_with_retry(
        serial="192.168.86.98:38333",
        map_file_name="CommonUI_develop_map.md",
        max_retries=2,
        base_wait_s=0.01,
    )
    assert calls["n"] == 1
    assert res["attempts"] == 1
    assert len(res["parts"]) == 2


@pytest.mark.asyncio
async def test_g1_group_skips_map_image_capture_when_map_json_already_parsed(isolated_map_env, monkeypatch):
    maps_dir = isolated_map_env["maps_dir"]
    (maps_dir / "bundle_commonui_develop_map.json").write_text(
        json.dumps(_build_valid_parsed_commonui_snapshot(), indent=2),
        encoding="utf-8",
    )

    open_map_mock = AsyncMock(side_effect=AssertionError("G1 must NOT open _map.md in Teams when _map.json is parsed!"))
    inspect_map_mock = AsyncMock(side_effect=AssertionError("G1 must NOT capture _map.md images when _map.json is parsed!"))
    disk_ocr_mock = AsyncMock(side_effect=AssertionError("G1 must NOT re-OCR disk frames when _map.json is parsed!"))

    monkeypatch.setattr(dag_helpers, "get_active_adb_serial", AsyncMock(return_value="192.168.86.98:38333"))
    monkeypatch.setattr(dag_helpers, "detect_external_display_id", AsyncMock(return_value=4))
    monkeypatch.setattr(uas, "open_bundle_map_file_in_teams", open_map_mock)
    monkeypatch.setattr(uas, "inspect_bundle_map_with_retry", inspect_map_mock)
    monkeypatch.setattr(uas, "scan_existing_map_frames_from_disk", disk_ocr_mock)
    monkeypatch.setattr(
        uas,
        "predetermine_bundle_from_folder_screenshot",
        AsyncMock(return_value={
            "status": "success",
            "is_multipart": True,
            "bundle_id": "bundle_commonui_develop",
            "base_prefix": "CommonUI_develop",
            "folder_name": "CommonUI_develop",
            "map_file_name": "CommonUI_develop_map.md",
            "map_file": {"file_name": "CommonUI_develop_map.md", "is_map_file": True},
            "map_files": [{"file_name": "CommonUI_develop_map.md", "is_map_file": True}],
            "current_part": 1,
            "total_parts": 2,
            "predetermined_parts": [
                {"part_number": 1, "file_name": "CommonUI_develop_part1.md", "base_prefix": "CommonUI_develop"},
                {"part_number": 2, "file_name": "CommonUI_develop_part2.md", "base_prefix": "CommonUI_develop"},
            ],
        }),
    )

    with patch.object(state.ws_manager, "broadcast", new=AsyncMock()):
        res = await dag_helpers.execute_dag_group_markdown_file_change(
            serial="192.168.86.98:38333",
            display_id=4,
            mode="scan_folder",
            reopen_editor=False,
            force_rescan=True,
            handoff_to_init=False,
            payload={"inspect_part_contents": True},
        )

    assert res["status"] == "success", f"G1 failed: {res}"
    open_map_mock.assert_not_awaited()
    inspect_map_mock.assert_not_awaited()
    disk_ocr_mock.assert_not_awaited()
    assert len(db.get_bundle_projects("bundle_commonui_develop")) == 2
