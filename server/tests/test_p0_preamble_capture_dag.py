"""
Tests for the single-pass centralized `_map.md` Phase 0 (Bundle Detect & Map Hydration) DAG pipeline:
  Node 0  (`markdown_file_change`)     — Bundle & Map Discovery
  Node 0b (`part_metadata_scan`)       — Consolidated `_map.md` Capture, OCR Stitching, `map.json` Persistence & Summary
  Node 0c (`part_directory_structure`) — Hydrate Nested `directoryStructure` & `[Lstart-Lend]` Bounds from `_map.md`
  Node 0d (`part_codescan_index`)      — Hydrate Nested `code_scan_index`, 4-Tier Correlation & Handoff to Phase I
"""

import asyncio
import json
import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

SERVER_DIR = Path(__file__).resolve().parents[1]
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

import db
from services import state
from dag_nodes.base import DagBlackboard
from dag_nodes.registry import dag_node_registry
from dag_nodes.part_metadata_scan_node import PartMetadataScanNode
from dag_nodes.part_directory_structure_node import PartDirectoryStructureNode
from dag_nodes.part_codescan_index_node import PartCodescanIndexNode
from services.bundle_map_parser import (
    correlate_bundle_map_part_metadata,
    parse_bundle_map_markdown,
    resolve_bundle_map_artifact,
    list_bundle_map_summaries,
)


def _dixui_sample_map_schema() -> dict:
    files = [
        (".storybook", "fonts.d.ts", 1, 3, 12, 10, 256),
        (".storybook", "main.js", 2, 18, 42, 25, 640),
        (".storybook", "preview.jsx", 3, 48, 171, 124, 3120),
        (".storybook", "tsconfig.json", 4, 177, 189, 13, 410),
        ("public/img", "trustage-favicon.svg", 5, 195, 235, 41, 1850),
        ("public/no-cache", "web.config", 6, 241, 251, 11, 490),
        ("public/no-cache/js", "appConfig.js", 7, 257, 283, 27, 980),
        ("src", "index.tsx", 8, 289, 317, 29, 1120),
        ("src", "App.tsx", 9, 323, 372, 50, 3834),
    ]
    by_dir: dict[str, list[dict]] = {}
    for folder, name, num, sl, el, ln, b in files:
        by_dir.setdefault(folder, []).append(
            {
                "name": name,
                "startLine": sl,
                "endLine": el,
                "code_scan_index": {
                    "#": num,
                    "path": f"{folder}/{name}",
                    "lines": ln,
                    "bytes": b,
                },
            }
        )
    return {
        "schemaVersion": "1.0",
        "projectName": "DIXUI_impact",
        "generatedBy": "Analyzer (Platform Scan)",
        "generatedAt": "2026-12-14T05:53:05.360Z",
        "totalParts": 1,
        "totalProjectFiles": 9,
        "totalSize": "12.4 KB",
        "totalSizeBytes": 12700,
        "totalLines": 330,
        "totalChars": 12700,
        "parts": [
            {
                "fileName": "DIXUI_impact_part1.md",
                "part": "1 of 1",
                "partIndex": 1,
                "totalParts": 1,
                "filesInPart": 9,
                "totalProjectFiles": 9,
                "partSize": "12.4 KB",
                "partSizeBytes": 12700,
                "partTotalLines": 330,
                "partTotalChars": 12700,
                "directoryStructure": [{"path": k, "files": v} for k, v in by_dir.items()],
            }
        ],
    }


def test_p0_dag_group_nodes_and_edges_single_pass_map_flow():
    assert dag_node_registry.get_node("markdown_file_change") is not None
    assert dag_node_registry.get_node("part_metadata_scan") is not None
    assert dag_node_registry.get_node("map_position_verify") is not None
    assert dag_node_registry.get_node("node_0p") is not None
    assert dag_node_registry.get_node("part_directory_structure") is not None
    assert dag_node_registry.get_node("node_0c") is not None
    assert dag_node_registry.get_node("part_codescan_index") is not None
    assert dag_node_registry.get_node("node_0d") is not None

    assert state.dag_state["groups"]["markdown_file_change"]["nodes"] == [
        "markdown_file_change",
        "part_metadata_scan",
        "map_position_verify",
        "part_directory_structure",
        "part_codescan_index",
    ]
    edge_pairs = {(e["from"], e["to"]) for e in state.DEFAULT_DAG_EDGES}
    assert ("markdown_file_change", "part_metadata_scan") in edge_pairs
    assert ("part_metadata_scan", "map_position_verify") in edge_pairs
    assert ("map_position_verify", "part_directory_structure") in edge_pairs
    assert ("part_metadata_scan", "part_directory_structure") in edge_pairs
    assert ("part_directory_structure", "part_codescan_index") in edge_pairs
    assert ("part_codescan_index", "part_metadata_scan") not in edge_pairs
    assert ("part_codescan_index", "init_end") in edge_pairs


def test_centralized_map_extracts_9_files_and_correlates_100pct():
    schema = _dixui_sample_map_schema()
    map_md = f"# DIXUI (Bundle Map)\n<!-- CODESCAN_MAP_START -->\n```json\n{json.dumps(schema, indent=2)}\n```\n<!-- CODESCAN_MAP_END -->\n"
    parsed = parse_bundle_map_markdown(map_md, map_file_name="DIXUI_impact_map.md")
    assert parsed["success"] is True
    assert parsed["parse_mode"] == "strict_json"
    pt = parsed["parts"][0]
    assert len(pt["codescan_index"]) == 9
    assert len(pt["directory_structure"]["file_ranges"]) == 9
    assert pt["expected_markdown_lines"] == 374

    corr = correlate_bundle_map_part_metadata(
        pt,
        pt["directory_structure"],
        pt["codescan_index"],
        map_file_name="DIXUI_impact_map.md",
        map_frames_captured=3,
        map_end_line=parsed["map_end_line"],
        stop_gate_triggered=True,
    )
    assert corr["p0_verification"]["overall_status"] == "matched"
    assert corr["p0_verification"]["header_status"] == "matched"
    assert corr["p0_verification"]["dir_tree_status"] == "matched"
    assert corr["p0_verification"]["codescan_index_status"] == "matched"


def test_p0_single_pass_persists_map_artifact_summary_and_isolates_part_frames(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "p0_map_summary.db")
    monkeypatch.setattr(state, "FRAMES_DIR", tmp_path / "frames")
    db.init_db()

    schema = _dixui_sample_map_schema()
    map_md = f"# DIXUI (Bundle Map)\n<!-- CODESCAN_MAP_START -->\n```json\n{json.dumps(schema, indent=2)}\n```\n<!-- CODESCAN_MAP_END -->\n"
    stitched_lines = [
        {"line_number": i + 1, "text": txt, "confidence": 0.99, "frame_id": "p0_map_dixui_impact_map_md_pg1", "page_index": 1}
        for i, txt in enumerate(map_md.splitlines())
    ]

    # Create a real synthetic PNG file for the map capture frame
    (tmp_path / "frames").mkdir(parents=True, exist_ok=True)
    png_path = tmp_path / "frames" / "p0_map_dixui_impact_map_md_pg1.png"
    png_path.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 64)

    orig_mp = dict(state.multipart_bundle_state)
    orig_dag_nodes = {k: dict(v) for k, v in (state.dag_state.get("nodes") or {}).items()}
    orig_mfc_group = dict((state.dag_state.get("groups") or {}).get("markdown_file_change") or {})

    try:
        pms = PartMetadataScanNode()
        bb = DagBlackboard(
            active_serial="mock-device",
            payload={
                "bundle_id": "bundle_dixui_impact",
                "bundle_name": "DIXUI_impact",
                "map_file_name": "DIXUI_impact_map.md",
                "map_markdown": map_md,
                "map_frames": [
                    {
                        "page_index": 1,
                        "frame_id": "p0_map_dixui_impact_map_md_pg1",
                        "filename": "p0_map_dixui_impact_map_md_pg1.png",
                        "top_line": 1,
                        "bottom_line": len(stitched_lines),
                        "lines_count": len(stitched_lines),
                        "has_codescan_map_start": True,
                        "has_codescan_map_end": True,
                    }
                ],
                "ocr_map_lines": stitched_lines,
                "reopen_target_part": False,
                "force_run": True,
            },
        )
        with patch.object(state.ws_manager, "broadcast", new=AsyncMock()):
            res = asyncio.run(pms.execute_core(bb))

        assert res.status == "success"
        # DAG 0 conclusion summary must be attached to result, Node 0b, Group 0, and multipart state
        summary = res.data.get("bundle_map_summary")
        assert summary is not None
        assert summary["map_file_name"] == "DIXUI_impact_map.md"
        assert summary["map_frames_captured"] == 1
        assert summary["stitched_lines_count"] == len(stitched_lines)
        assert summary["total_project_files"] == 9
        assert state.dag_state["groups"]["markdown_file_change"]["bundle_map_summary"]["map_file_name"] == "DIXUI_impact_map.md"

        # Strict isolation: split part project has 0 frames & 0 document_lines in SQLite!
        rows = db.get_bundle_projects("bundle_dixui_impact")
        assert len(rows) == 1
        p1 = rows[0]
        assert int(p1.get("frame_count") or 0) == 0
        assert len(db.get_frames(p1["id"])) == 0
        assert len(db.get_document_lines(p1["id"])) == 0

        # Artifact resolver & summaries list expose captures, OCR lines, and recreated map.json
        summaries = list_bundle_map_summaries()
        assert "bundle_dixui_impact" in summaries
        assert summaries["bundle_dixui_impact"]["map_frames_captured"] == 1

        artifact = resolve_bundle_map_artifact("bundle_dixui_impact")
        assert artifact["found"] is True
        assert len(artifact["map_frames"]) == 1
        assert artifact["map_frames"][0]["image_url"] == "/api/frames/p0_map_dixui_impact_map_md_pg1/image"
        assert len(artifact["ocr_map_lines"]) == len(stitched_lines)
        assert artifact["recreated_map_json"]["projectName"] == "DIXUI_impact"
        assert len(artifact["recreated_map_json"]["parts"]) == 1
    finally:
        state.multipart_bundle_state.clear()
        state.multipart_bundle_state.update(orig_mp)
        state.dag_state["nodes"] = orig_dag_nodes
        state.dag_state["groups"]["markdown_file_change"] = orig_mfc_group
