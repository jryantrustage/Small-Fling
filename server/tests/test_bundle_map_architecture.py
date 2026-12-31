"""
Comprehensive test suite for the consolidated `[project name]_map.md` and headerless
split-part (`_part#.md`) architecture across alignment, OCR JSON repair, single-pass
Phase 0 DAG hydration (0 -> 0b -> 0c -> 0d), strict data isolation, Phase I/II
headerless part processing, and Phase III disk bundle stitching.
"""

import asyncio
import json
import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch

import cv2
import numpy as np
import pytest

SERVER_DIR = Path(__file__).resolve().parents[1]
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

import db
from alignment_engine import (
    derive_bundle_map_filename,
    is_markdown_map_filename,
    parse_multipart_markdown_filename,
    split_bundle_and_tech_stack,
)
from dag_nodes.base import DagBlackboard
from dag_nodes.file_marker_detect_node import FileMarkerDetectNode
from dag_nodes.markdown_tag_parser_node import (
    MarkdownTagParserNode,
    verify_codescan_file_markers_and_metrics,
)
from dag_nodes.part_metadata_scan_node import PartMetadataScanNode
from dag_nodes.registry import dag_node_registry
from ocr_engine import _normalize_codescan_tags
from services import state
from services import ui_automator_service as uia
from services.bundle_map_parser import (
    correlate_bundle_map_part_metadata,
    merge_parsed_bundle_maps,
    parse_bundle_map_markdown,
    repair_ocr_json_text,
)


def _build_headerless_part1_lines() -> tuple[list[str], dict]:
    """Builds a real headerless split part starting directly on Line 1 at `### 1.`"""
    a_code = ["export const alpha = 1;", "export const beta = 2;"]
    a_str = "\n".join(a_code)
    b_code = ['{"ok": true,', '"count": 2}']
    b_str = "\n".join(b_code)

    lines = [
        r"### 1. `C:\Projects\Demo\src\alpha.ts`",                                                          # 1
        "",                                                                                                   # 2
        (
            f'<!-- CODESCAN_FILE_START path="C:\\Projects\\Demo\\src\\alpha.ts" type=".ts" '
            f'size="{len(a_str.encode("utf-8"))}" lines="{len(a_code)}" chars="{len(a_str)}" '
            f'startLine="3" endLine="8" -->'
        ),                                                                                                    # 3
        "```typescript",                                                                                      # 4
        a_code[0],                                                                                            # 5
        a_code[1],                                                                                            # 6
        "```",                                                                                                # 7
        "<!-- CODESCAN_FILE_END -->",                                                                         # 8
        "",                                                                                                   # 9
        "---",                                                                                                # 10
        "",                                                                                                   # 11
        r"### 2. `C:\Projects\Demo\src\beta.json`",                                                           # 12
        "",                                                                                                   # 13
        (
            f'<!-- CODESCAN_FILE_START path="C:\\Projects\\Demo\\src\\beta.json" type=".json" '
            f'size="{len(b_str.encode("utf-8"))}" lines="{len(b_code)}" chars="{len(b_str)}" '
            f'startLine="14" endLine="19" -->'
        ),                                                                                                    # 14
        "```json",                                                                                            # 15
        b_code[0],                                                                                            # 16
        b_code[1],                                                                                            # 17
        "```",                                                                                                # 18
        "<!-- CODESCAN_FILE_END -->",                                                                         # 19
        "",                                                                                                   # 20
        "---",                                                                                                # 21
    ]
    part_schema = {
        "fileName": "Demo_part1.md",
        "part": "1 of 2",
        "partIndex": 1,
        "totalParts": 2,
        "filesInPart": 2,
        "totalProjectFiles": 3,
        "partSize": "0.1 KB",
        "partSizeBytes": len(a_str.encode("utf-8")) + len(b_str.encode("utf-8")),
        "partFileBytes": len("\n".join(lines).encode("utf-8")),
        "partTotalLines": len(a_code) + len(b_code),
        "partTotalChars": len(a_str) + len(b_str),
        "directoryStructure": [
            {
                "path": "src",
                "files": [
                    {
                        "name": "alpha.ts",
                        "startLine": 3,
                        "endLine": 8,
                        "code_scan_index": {
                            "#": 1,
                            "path": r"C:\Projects\Demo\src\alpha.ts",
                            "lines": len(a_code),
                            "bytes": len(a_str.encode("utf-8")),
                        },
                    },
                    {
                        "name": "beta.json",
                        "startLine": 14,
                        "endLine": 19,
                        "code_scan_index": {
                            "#": 2,
                            "path": r"C:\Projects\Demo\src\beta.json",
                            "lines": len(b_code),
                            "bytes": len(b_str.encode("utf-8")),
                        },
                    },
                ],
            }
        ],
    }
    return lines, part_schema


def _build_sample_map_markdown(project_name: str = "Demo") -> str:
    _, part1_obj = _build_headerless_part1_lines()
    part2_obj = {
        "fileName": f"{project_name}_part2.md",
        "part": "2 of 2",
        "partIndex": 2,
        "totalParts": 2,
        "filesInPart": 1,
        "totalProjectFiles": 3,
        "partSize": "0.1 KB",
        "partSizeBytes": 84,
        "partFileBytes": 210,
        "partTotalLines": 3,
        "partTotalChars": 84,
        "directoryStructure": [
            {
                "path": "src/ui",
                "files": [
                    {
                        "name": "Header.tsx",
                        "startLine": 3,
                        "endLine": 10,
                        "code_scan_index": {
                            "#": 1,
                            "path": r"C:\Projects\Demo\src\ui\Header.tsx",
                            "lines": 3,
                            "bytes": 84,
                        },
                    }
                ],
            }
        ],
    }
    schema = {
        "schemaVersion": "1.0",
        "projectName": project_name,
        "generatedBy": "Analyzer",
        "generatedAt": "2026-12-15T12:00:00.000Z",
        "totalParts": 2,
        "totalProjectFiles": 3,
        "totalSize": "0.2 KB",
        "totalSizeBytes": part1_obj["partSizeBytes"] + part2_obj["partSizeBytes"],
        "totalPartFileBytes": part1_obj["partFileBytes"] + part2_obj["partFileBytes"],
        "totalLines": part1_obj["partTotalLines"] + part2_obj["partTotalLines"],
        "totalChars": part1_obj["partTotalChars"] + part2_obj["partTotalChars"],
        "parts": [part1_obj, part2_obj],
    }
    return (
        f"# {project_name} (Bundle Map)\n\n"
        f"> **Generated by Analyzer** | 2026-12-15T12:00:00.000Z\n"
        f"> Total Parts: **2** | Total Project Files: **3**\n\n"
        f"<!-- CODESCAN_MAP_START -->\n"
        f"```json\n"
        f"{json.dumps(schema, indent=2)}\n"
        f"```\n"
        f"<!-- CODESCAN_MAP_END -->\n"
    )


def test_map_filename_differentiation_and_folder_scan_separation():
    assert is_markdown_map_filename("InsuranceApp_map.md") is True
    assert is_markdown_map_filename("DIXUI_impact_typescript-frontend_map.md") is True
    assert is_markdown_map_filename("DIXUI_impact_rnap.md") is True
    assert is_markdown_map_filename("InsuranceApp_part1.md") is False
    assert is_markdown_map_filename("roadmap.md") is False

    assert derive_bundle_map_filename("InsuranceApp_part1.md") == "InsuranceApp_map.md"
    assert derive_bundle_map_filename("DIXUI_impact_typescript-frontend_part3.md") == "DIXUI_impact_typescript-frontend_map.md"

    mp_map = parse_multipart_markdown_filename("DIXUI_impact_typescript-frontend_map.md")
    assert mp_map["is_map_file"] is True
    assert mp_map["is_multipart"] is False
    assert mp_map["part_number"] is None
    assert mp_map["parent_bundle_name"] == "DIXUI_impact"
    assert mp_map["tech_stack_folder"] == "typescript-frontend"

    sp_map = split_bundle_and_tech_stack("DIXUI_impact_typescript-frontend_map.md")
    assert sp_map["parent_bundle_name"] == "DIXUI_impact"
    assert sp_map["tech_stack_folder"] == "typescript-frontend"

    assert state._identifiers_match_same_bundle("InsuranceApp_map.md", "InsuranceApp_part1.md") is True
    assert state._identifiers_match_same_bundle("DIXUI_impact_typescript-frontend_map.md", "DIXUI_impact_shared-config_part1.md") is True

    # OCR tag normalization for CODESCAN_MAP_START / END
    assert _normalize_codescan_tags("<!-- C0DESCAN_MAP_START ---") == "<!-- CODESCAN_MAP_START -->"
    assert _normalize_codescan_tags("<!==CODESCAN_MAP_END") == "<!-- CODESCAN_MAP_END -->"

    # Folder screenshot containing `_map.md` + `_part1.md` + `_part2.md` MUST isolate `_map.md` from predetermined_parts!
    folder_img = np.full((1024, 1280, 3), 20, dtype=np.uint8)
    cv2.putText(folder_img, "Teams", (40, 48), cv2.FONT_HERSHEY_SIMPLEX, 0.85, (235, 235, 235), 2)
    cv2.putText(folder_img, "DemoBundle", (110, 148), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (240, 240, 240), 2)
    cv2.putText(folder_img, "DemoBundle_map.md", (95, 270), cv2.FONT_HERSHEY_SIMPLEX, 0.78, (240, 240, 240), 2)
    cv2.putText(folder_img, "14.2 KB, Modified by Ryan on 12/15/26", (95, 305), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (170, 170, 170), 1)
    cv2.putText(folder_img, "DemoBundle_part1.md", (95, 390), cv2.FONT_HERSHEY_SIMPLEX, 0.78, (240, 240, 240), 2)
    cv2.putText(folder_img, "410.5 KB, Modified by Ryan on 12/15/26", (95, 425), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (170, 170, 170), 1)
    cv2.putText(folder_img, "DemoBundle_part2.md", (95, 510), cv2.FONT_HERSHEY_SIMPLEX, 0.78, (240, 240, 240), 2)
    cv2.putText(folder_img, "380.1 KB, Modified by Ryan on 12/15/26", (95, 545), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (170, 170, 170), 1)

    scan = uia.scan_folder_markdown_files_cv(folder_img)
    assert scan["is_folder_view"] is True
    assert scan["map_file"] is not None
    assert scan["map_file"]["file_name"] == "DemoBundle_map.md"
    assert scan["map_file"]["is_map_file"] is True
    assert scan["total_parts"] == 2
    assert scan["available_parts"] == [1, 2]
    assert [p["file_name"] for p in scan["predetermined_parts"]] == ["DemoBundle_part1.md", "DemoBundle_part2.md"]

    # Open `_map.md` editor screen must be rejected as a folder view
    map_editor_img = np.full((1024, 1280, 3), 20, dtype=np.uint8)
    cv2.putText(map_editor_img, "DemoBundle_map.md", (110, 148), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (240, 240, 240), 2)
    cv2.putText(map_editor_img, "<!-- CODESCAN_MAP_START -->", (80, 310), cv2.FONT_HERSHEY_SIMPLEX, 0.72, (210, 210, 210), 2)
    cv2.putText(map_editor_img, '"schemaVersion": "1.0"', (80, 380), cv2.FONT_HERSHEY_SIMPLEX, 0.72, (210, 210, 210), 2)
    ed_scan = uia.scan_folder_markdown_files_cv(map_editor_img)
    assert ed_scan["is_folder_view"] is False
    assert ed_scan["predetermined_parts"] == []


def test_parse_bundle_map_clean_ocr_repaired_and_multistack_merge():
    # 1. Clean `_map.md` parsing
    clean_md = _build_sample_map_markdown("Demo")
    parsed = parse_bundle_map_markdown(clean_md, map_file_name="Demo_map.md")
    assert parsed["success"] is True
    assert parsed["parse_mode"] == "strict_json"
    assert parsed["has_map_start"] is True
    assert parsed["has_map_end"] is True
    assert parsed["total_parts"] == 2
    assert parsed["total_project_files"] == 3
    assert len(parsed["parts"]) == 2

    p1 = parsed["parts"][0]
    p2 = parsed["parts"][1]
    assert p1["file_name"] == "Demo_part1.md"
    assert p1["part_number"] == 1
    assert p1["expected_markdown_lines"] == 21  # max(endLine=19) + 2
    assert len(p1["codescan_index"]) == 2
    assert [e["file_number"] for e in p1["codescan_index"]] == [1, 2]
    assert p2["file_name"] == "Demo_part2.md"
    assert p2["part_number"] == 2
    assert p2["expected_markdown_lines"] == 12  # max(endLine=10) + 2
    # Per-part numbering resets to 1 in Part 2!
    assert [e["file_number"] for e in p2["codescan_index"]] == [1]

    # 2. OCR-corrupted JSON (smart quotes, unescaped Windows backslashes, trailing comma, noisy tags)
    noisy_md = (
        "1  # Demo (Bundle Map)\n"
        "2  <!-- C0DESCAN_MAP_START ---\n"
        "3  ```json\n"
        "4  {\n"
        '5    “schemaVersion”: “1.0”,\n'
        '6    "projectName": "Demo",\n'
        '7    "totalParts": 1,\n'
        '8    "totalProjectFiles": 1,\n'
        '9    "parts": [\n'
        "10     {\n"
        '11       "fileName": "Demo_part1.md",\n'
        '12       "part": "1 of 1",\n'
        '13       "partIndex": 1,\n'
        '14       "totalParts": 1,\n'
        '15       "filesInPart": 1,\n'
        '16       "totalProjectFiles": 1,\n'
        '17       "partSize": "1.2 KB",\n'
        '18       "partSizeBytes": 1228,\n'
        '19       "partTotalLines": 40,\n'
        '20       "partTotalChars": 1228,\n'
        '21       "directoryStructure": [\n'
        "22         {\n"
        '23           "path": "src",\n'
        '24           "files": [\n'
        "25             {\n"
        '26               "name": "App.tsx",\n'
        '27               "startLine": 3,\n'
        '28               "endLine": 45,\n'
        '29               "code_scan_index": {\n'
        '30                 "#": 1,\n'
        r'31                 "path": "C:\Projects\Demo\src\App.tsx",' + "\n"
        '32                 "lines": 40,\n'
        '33                 "bytes": 1228,\n'
        "34               }\n"
        "35             },\n"
        "36           ]\n"
        "37         }\n"
        "38       ]\n"
        "39     },\n"
        "40   ]\n"
        "41 }\n"
        "42 ```\n"
        "43 <!==CODESCAN_MAP_END\n"
    )
    repaired = parse_bundle_map_markdown(noisy_md, map_file_name="Demo_map.md")
    assert repaired["success"] is True
    assert len(repaired["parts"]) == 1
    assert repaired["parts"][0]["codescan_index"][0]["normalized_path"] == "Projects/Demo/src/App.tsx"
    assert repaired["parts"][0]["expected_markdown_lines"] == 47

    # 3. Multi-stack map merge
    ts_map = parse_bundle_map_markdown(
        _build_sample_map_markdown("DIXUI_impact_typescript-frontend"),
        map_file_name="DIXUI_impact_typescript-frontend_map.md",
        tech_stack_folder="typescript-frontend",
    )
    cfg_map = parse_bundle_map_markdown(
        _build_sample_map_markdown("DIXUI_impact_shared-config"),
        map_file_name="DIXUI_impact_shared-config_map.md",
        tech_stack_folder="shared-config",
    )
    merged = merge_parsed_bundle_maps([ts_map, cfg_map])
    assert merged["success"] is True
    assert merged["total_parts"] == 4
    assert [p["part_number"] for p in merged["parts"]] == [1, 2, 3, 4]
    assert [p["stack_part_number"] for p in merged["parts"]] == [1, 2, 1, 2]
    assert [p["tech_stack_folder"] for p in merged["parts"]] == [
        "typescript-frontend",
        "typescript-frontend",
        "shared-config",
        "shared-config",
    ]


def test_single_pass_p0_map_hydration_isolates_part_frames_and_drives_headerless_p2_and_p3(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "map_e2e.db")
    monkeypatch.setattr(state, "FRAMES_DIR", tmp_path / "frames")
    db.init_db()

    # Registry aliases & DAG edge graph (single-pass, NO legacy 0d -> 0b loopback)
    assert dag_node_registry.get_node("bundle_map_scan") is not None
    assert dag_node_registry.get_node("map_directory_structure") is not None
    assert dag_node_registry.get_node("map_codescan_index") is not None
    edge_pairs = {(e["from"], e["to"]) for e in state.DEFAULT_DAG_EDGES}
    assert ("markdown_file_change", "part_metadata_scan") in edge_pairs
    assert ("part_metadata_scan", "part_directory_structure") in edge_pairs
    assert ("part_directory_structure", "part_codescan_index") in edge_pairs
    assert ("part_codescan_index", "init_end") in edge_pairs
    assert ("part_codescan_index", "part_metadata_scan") not in edge_pairs

    # Guard: activating a `_map.md` filename as a part project must be rejected
    bad_act = asyncio.run(
        state.activate_or_create_bundle_part_project(
            part_number=1,
            file_name="Demo_map.md",
            bundle_name="Demo",
            total_parts=2,
            broadcast=False,
        )
    )
    assert bad_act["status"] == "ignored_map_file"

    part1_lines, _ = _build_headerless_part1_lines()
    map_md = _build_sample_map_markdown("Demo")
    broadcast_events = []

    async def _cap_broadcast(msg):
        broadcast_events.append(dict(msg))

    orig_mp = dict(state.multipart_bundle_state)
    orig_tel = dict(state.latest_telemetry)
    orig_doc = dict(state.document_lines)
    orig_frames = dict(state.captured_frames)
    orig_dag_nodes = {k: dict(v) for k, v in (state.dag_state.get("nodes") or {}).items()}
    try:
        # Step A: Single-pass Phase 0 (`0b -> 0c -> 0d`) hydrates BOTH parts from `_map.md`
        node_0b = PartMetadataScanNode()
        bb_0b = DagBlackboard(
            active_serial="mock_dev",
            payload={
                "bundle_name": "Demo",
                "bundle_id": "bundle_demo",
                "map_file_name": "Demo_map.md",
                "map_markdown": map_md,
                "reopen_target_part": False,
            },
        )
        with patch.object(state.ws_manager, "broadcast", side_effect=_cap_broadcast):
            res_0b = asyncio.run(node_0b.run(bb_0b))

        assert res_0b.status == "success"
        assert res_0b.data["source"] == "bundle_map"
        assert res_0b.data["verified_parts_count"] == 2
        assert res_0b.data["total_parts"] == 2
        assert res_0b.data["bundle_totals"]["total_project_files"] == 3

        # DirTree chevron event fired BEFORE CODESCAN_INDEX completion event
        ev_types = [e.get("type") for e in broadcast_events]
        assert "part_directory_structure_updated" in ev_types
        assert "codescan_index_updated" in ev_types
        assert ev_types.index("part_directory_structure_updated") < ev_types.index("codescan_index_updated")

        # Verify SQLite projects for BOTH Part 1 and Part 2 are hydrated AND strictly isolated (0 frames / 0 lines!)
        all_projs = {int(p.get("part_number") or 0): p for p in db.get_projects()}
        assert set(all_projs.keys()) == {1, 2}
        p1_row = all_projs[1]
        p2_row = all_projs[2]
        assert p1_row["target_total_lines"] == 21
        assert p2_row["target_total_lines"] == 12
        assert len(p1_row["codescan_index"]) == 2
        assert len(p2_row["codescan_index"]) == 1
        assert p1_row["p0_verification"]["overall_status"] == "matched"
        assert p1_row["p0_verification"]["source"] == "bundle_map"
        assert p2_row["p0_verification"]["overall_status"] == "matched"
        assert db.get_frames(p1_row["id"]) == []
        assert db.get_frames(p2_row["id"]) == []
        assert db.get_document_lines(p1_row["id"]) == {}
        assert db.get_document_lines(p2_row["id"]) == {}

        # Step B: Phase II `FileMarkerDetectNode` on headerless Part 1 starting directly at Line 1 (`### 1.`)
        db.activate_project(p1_row["id"])
        state.document_lines._suppress_tracking = True
        state.document_lines.clear()
        for idx_ln, txt in enumerate(part1_lines[:8], start=1):
            state.document_lines[idx_ln] = txt
        state.document_lines._suppress_tracking = False

        fm_node = FileMarkerDetectNode()
        bb_fm = DagBlackboard(
            project_id=p1_row["id"],
            frame_id="frame_0001",
            page_index=1,
            top_line=1,
            bottom_line=8,
            payload={
                "part_number": 1,
                "total_parts": 2,
                "lines": [{"line_number": i, "text": part1_lines[i - 1]} for i in range(1, 9)],
            },
        )
        with patch.object(state.ws_manager, "broadcast", new=AsyncMock()):
            res_fm = asyncio.run(fm_node.execute_core(bb_fm))

        assert res_fm.status == "success"
        assert res_fm.data["in_file_contents_section"] is True
        reloaded_p1 = db.get_project(p1_row["id"])
        assert reloaded_p1["codescan_index"][0]["verification_status"] == "matched"
        assert reloaded_p1["codescan_index"][1]["verification_status"] == "pending"

        # Step C: Full headerless Part 1 verification matches 100% against SQLite `_map.md` index & expected_markdown_lines
        cs_res = verify_codescan_file_markers_and_metrics(
            part1_lines,
            project_id=p1_row["id"],
            self_heal=False,
            recover_wrapped_from_png=False,
            is_part_complete=True,
        )
        assert cs_res["codescan_index_summary"]["matched"] == 2
        assert cs_res["codescan_index_summary"]["mismatch"] == 0
        assert cs_res["part_header_metadata"]["expected_markdown_lines"] == 21
        assert cs_res["part_header_metadata"]["lines_matches"] is True

        # Step D: Phase III `_load_markdown_lines` skips `*_map.md` in disk bundle folder!
        fake_bundle_dir = Path(__file__).resolve().parents[2] / "storage" / "bundles" / "bundle_demo_map_skip_test"
        fake_bundle_dir.mkdir(parents=True, exist_ok=True)
        try:
            (fake_bundle_dir / "Demo_map.md").write_text(map_md, encoding="utf-8")
            (fake_bundle_dir / "Demo_part1.md").write_text("\n".join(part1_lines), encoding="utf-8")
            (fake_bundle_dir / "Demo_part2.md").write_text("### 1. `src/ui/Header.tsx`\n", encoding="utf-8")
            db.update_project_bundle_metadata(
                p1_row["id"],
                bundle_id="bundle_demo_map_skip_test",
                bundle_name="Demo",
                part_number=1,
                total_parts=2,
                part_file_name="Demo_part1.md",
            )
            parser_node = MarkdownTagParserNode()
            stitched_lines, sources, segments = parser_node._load_markdown_lines(
                DagBlackboard(project_id=p1_row["id"]),
                p1_row["id"],
            )
            assert "Demo_map.md" not in sources
            assert sources == ["Demo_part1.md", "Demo_part2.md"]
            assert len(segments) == 2
            assert not any("CODESCAN_MAP_START" in ln for ln in stitched_lines)
        finally:
            for p_rm in fake_bundle_dir.glob("*"):
                p_rm.unlink(missing_ok=True)
            fake_bundle_dir.rmdir()
    finally:
        state.multipart_bundle_state.clear()
        state.multipart_bundle_state.update(orig_mp)
        state.latest_telemetry.clear()
        state.latest_telemetry.update(orig_tel)
        state.document_lines._suppress_tracking = True
        state.document_lines.clear()
        state.document_lines.update(orig_doc)
        state.document_lines._suppress_tracking = False
        state.captured_frames.clear()
        state.captured_frames.update(orig_frames)
        state.dag_state["nodes"] = orig_dag_nodes


def test_matrix_main_live_map_ocr_capture_and_sqlite_multipart_phase3_stitch(tmp_path, monkeypatch):
    """
    Validates the live Teams screen-capture + OCR pipeline against the exact Analyzer
    `Matrix_main_map.md`, `Matrix_main_part1.md`, `Matrix_main_part2.md` format:
      1. `scan_bundle_map_pages` saves `p0_map_<slug>_pg<N>.png` and passes the PNG file path
         to `extract_capture_image_metadata_markers` (activating `worker_scan_image` dark-mode OCR).
      2. `inspect_bundle_map_with_retry` recognizes `"strict_json"` parse mode and stops cleanly
         at `<!-- CODESCAN_MAP_END -->`.
      3. Multi-part Phase III `_load_markdown_lines` stitches Part 1 + Part 2 directly from
         OCR-captured SQLite `document_lines` (zero local disk files needed!) and parses every
         file across both headerless parts for AST IDE compilation.
    """
    import cv2
    from services import ui_automator_service as uia

    monkeypatch.setattr(db, "DB_PATH", tmp_path / "matrix_main_e2e.db")
    monkeypatch.setattr(state, "FRAMES_DIR", tmp_path / "frames")
    db.init_db()

    # Exact Analyzer headerless Part 1 & Part 2 contents (start at line 1 `### 1. ...`)
    part1_lines, _ = _build_headerless_part1_lines()
    h_code = [
        "export const Header = () => <header>Matrix</header>;",
        "export const title = 'Matrix_main';",
        "export default Header;",
    ]
    h_str = "\n".join(h_code)
    part2_lines = [
        r"### 1. `C:\Projects\Demo\src\ui\Header.tsx`",
        "",
        (
            f'<!-- CODESCAN_FILE_START path="C:\\Projects\\Demo\\src\\ui\\Header.tsx" type=".tsx" '
            f'size="{len(h_str.encode("utf-8"))}" lines="{len(h_code)}" chars="{len(h_str)}" '
            f'startLine="3" endLine="9" -->'
        ),
        "```typescript",
        h_code[0],
        h_code[1],
        h_code[2],
        "```",
        "<!-- CODESCAN_FILE_END -->",
        "",
        "---",
    ]
    map_md = _build_sample_map_markdown("Matrix_main")
    map_lines = map_md.splitlines()

    # Split map_lines into 2 simulated screen-capture OCR pages
    mid = len(map_lines) // 2
    page1_rows = [{"line_number": i + 1, "text": map_lines[i], "confidence": 0.99} for i in range(0, mid)]
    page2_rows = [{"line_number": i + 1, "text": map_lines[i], "confidence": 0.99} for i in range(mid, len(map_lines))]

    # Create 2 distinct valid PNG byte payloads so `editor_viewport_changed` detects page progression
    img_pg1 = np.zeros((320, 640, 3), dtype=np.uint8)
    img_pg1[40:280, 60:580] = 30
    img_pg2 = np.zeros((320, 640, 3), dtype=np.uint8)
    img_pg2[40:280, 60:580] = 95
    _, buf1 = cv2.imencode(".png", img_pg1)
    _, buf2 = cv2.imencode(".png", img_pg2)
    snaps = [buf1.tobytes(), buf2.tobytes()]
    snap_idx = {"i": 0}
    passed_inputs = []

    async def _fake_capture(serial, bypass_lock=True):
        idx = min(snap_idx["i"], len(snaps) - 1)
        snap_idx["i"] += 1
        return snaps[idx]

    async def _fake_auth(serial, disp_id, snap, actions):
        return snap

    def _fake_extract(image_input, fallback_top_line=0, fallback_file_name="", frame_id="", page_index=0):
        passed_inputs.append(image_input)
        rows = page1_rows if page_index == 1 else page2_rows
        return {
            "logical_rows": rows,
            "top_line": rows[0]["line_number"],
            "bottom_line": rows[-1]["line_number"],
            "detected_title_bar_file_name": "Matrix_main_map.md",
            "has_codescan_map_start": any("CODESCAN_MAP_START" in r["text"] for r in rows),
            "has_codescan_map_end": any("CODESCAN_MAP_END" in r["text"] for r in rows),
            "codescan_map_start_line": 7 if page_index == 1 else 0,
            "codescan_map_end_line": len(map_lines) if page_index > 1 else 0,
        }

    with patch.object(uia, "get_active_adb_serial", AsyncMock(return_value="REAL-PIXEL-8")), \
         patch.object(uia, "detect_external_display_id", AsyncMock(return_value=2)), \
         patch.object(uia, "dismiss_keyboard", AsyncMock(return_value=None)), \
         patch.object(uia, "get_display_dimensions", AsyncMock(return_value=(1280, 1024))), \
         patch.object(uia, "direct_hid_to_display", AsyncMock(return_value=None)), \
         patch.object(uia, "send_hid_keycombination", AsyncMock(return_value={"status": "ok"})), \
         patch.object(uia, "run_adb_shell", AsyncMock(return_value="")), \
         patch.object(uia, "dispatch_accelerated_viewport_step", AsyncMock(return_value={"status": "ok"})), \
         patch.object(uia, "capture_external_screenshot", side_effect=_fake_capture), \
         patch.object(uia, "_ensure_teams_authenticated_if_needed", side_effect=_fake_auth), \
         patch("dag_nodes.markdown_tag_parser_node.extract_capture_image_metadata_markers", side_effect=_fake_extract):
        scan_res = asyncio.run(
            uia.inspect_bundle_map_with_retry(
                serial="REAL-PIXEL-8",
                display_id=2,
                map_file_name="Matrix_main_map.md",
                ensure_editor_ready=False,
                max_retries=2,
                probe_eof_via_ctrl_end=False,
            )
        )

    assert scan_res["success"] is True
    assert scan_res["parse_mode"] == "strict_json"
    assert scan_res["stop_gate_triggered"] is True
    assert scan_res["map_frames_captured"] == 2
    assert len(scan_res["parts"]) == 2
    # Must pass saved PNG path string (NOT raw ndarray) so `worker_scan_image` dark-mode OCR engages
    assert len(passed_inputs) == 2
    assert all(isinstance(p, str) and p.endswith(".png") and Path(p).exists() for p in passed_inputs)

    # Verify "Projects" is supported in KNOWN_CATEGORY_ROOT_FOLDERS
    assert "Projects" in uia.KNOWN_CATEGORY_ROOT_FOLDERS

    # Hydrate both parts in SQLite via Phase 0, then populate OCR document_lines for Part 1 & Part 2
    orig_mp = dict(state.multipart_bundle_state)
    orig_doc = dict(state.document_lines)
    orig_dag_nodes = {k: dict(v) for k, v in (state.dag_state.get("nodes") or {}).items()}
    try:
        node_0b = PartMetadataScanNode()
        bb_0b = DagBlackboard(
            active_serial="mock_dev",
            payload={
                "bundle_name": "Matrix_main",
                "bundle_id": "bundle_matrix_main_sqlite",
                "map_file_name": "Matrix_main_map.md",
                "map_schema": scan_res["schema"],
                "reopen_target_part": False,
            },
        )
        with patch.object(state.ws_manager, "broadcast", new=AsyncMock()):
            res_0b = asyncio.run(node_0b.run(bb_0b))
        assert res_0b.status == "success"

        projs = {int(p["part_number"]): p for p in db.get_bundle_projects("bundle_matrix_main_sqlite")}
        assert set(projs.keys()) == {1, 2}
        # Save OCR-captured lines directly into SQLite for BOTH parts (no local disk export files!)
        db.save_document_lines(
            projs[1]["id"],
            {i + 1: {"text": ln, "status": "verified"} for i, ln in enumerate(part1_lines)},
        )
        db.save_document_lines(
            projs[2]["id"],
            {i + 1: {"text": ln, "status": "verified"} for i, ln in enumerate(part2_lines)},
        )

        # Phase III `_load_markdown_lines` stitches BOTH SQLite parts without touching disk!
        state.multipart_bundle_state["exported_parts"] = []
        parser_node = MarkdownTagParserNode()
        stitched_lines, sources, segments = parser_node._load_markdown_lines(
            DagBlackboard(project_id=projs[1]["id"]),
            projs[1]["id"],
        )
        assert len(segments) == 2
        assert [s["part_number"] for s in segments] == [1, 2]
        assert all("map.md" not in src.lower() for src in sources)

        cs_stitched = verify_codescan_file_markers_and_metrics(
            stitched_lines,
            project_id=projs[1]["id"],
            self_heal=False,
            recover_wrapped_from_png=False,
            is_part_complete=True,
            part_segments=segments,
        )
        parsed_paths = [f["path"] for f in cs_stitched["vfs_files"]]
        assert parsed_paths == [
            r"C:\Projects\Demo\src\alpha.ts",
            r"C:\Projects\Demo\src\beta.json",
            r"C:\Projects\Demo\src\ui\Header.tsx",
        ]
        assert all(f["all_metrics_match"] is True for f in cs_stitched["vfs_files"])
    finally:
        state.multipart_bundle_state.clear()
        state.multipart_bundle_state.update(orig_mp)
        state.document_lines._suppress_tracking = True
        state.document_lines.clear()
        state.document_lines.update(orig_doc)
        state.document_lines._suppress_tracking = False
        state.dag_state["nodes"] = orig_dag_nodes


def test_bundle_map_api_endpoints_serve_captures_ocr_and_recreated_map_json(tmp_path, monkeypatch):
    """
    Verifies GET /api/projects/bundle-maps and GET /api/projects/bundle/{bundle_id}/map
    return image captures, stitched OCR map lines, and the recreated map.json payload.
    """
    from routers.projects import list_bundle_maps_endpoint, get_bundle_map_details_endpoint

    monkeypatch.setattr(db, "DB_PATH", tmp_path / "api_map.db")
    monkeypatch.setattr(state, "FRAMES_DIR", tmp_path / "frames")
    db.init_db()
    (tmp_path / "frames").mkdir(parents=True, exist_ok=True)
    (tmp_path / "frames" / "p0_map_demo_map_md_pg1.png").write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 48)
    (tmp_path / "frames" / "p0_map_demo_map_md_pg2.png").write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 48)

    map_md = _build_sample_map_markdown("Demo")
    ocr_lines = [
        {
            "line_number": i + 1,
            "text": ln,
            "confidence": 0.99,
            "frame_id": "p0_map_demo_map_md_pg1" if i < 25 else "p0_map_demo_map_md_pg2",
            "page_index": 1 if i < 25 else 2,
        }
        for i, ln in enumerate(map_md.splitlines())
    ]

    orig_mp = dict(state.multipart_bundle_state)
    orig_dag_nodes = {k: dict(v) for k, v in (state.dag_state.get("nodes") or {}).items()}
    orig_mfc_group = dict((state.dag_state.get("groups") or {}).get("markdown_file_change") or {})
    try:
        node_0b = PartMetadataScanNode()
        bb = DagBlackboard(
            active_serial="mock_dev",
            payload={
                "bundle_id": "bundle_demo",
                "bundle_name": "Demo",
                "map_file_name": "Demo_map.md",
                "map_markdown": map_md,
                "map_frames": [
                    {
                        "page_index": 1,
                        "frame_id": "p0_map_demo_map_md_pg1",
                        "filename": "p0_map_demo_map_md_pg1.png",
                        "top_line": 1,
                        "bottom_line": 25,
                        "lines_count": 25,
                        "has_codescan_map_start": True,
                        "has_codescan_map_end": False,
                    },
                    {
                        "page_index": 2,
                        "frame_id": "p0_map_demo_map_md_pg2",
                        "filename": "p0_map_demo_map_md_pg2.png",
                        "top_line": 26,
                        "bottom_line": len(ocr_lines),
                        "lines_count": max(0, len(ocr_lines) - 25),
                        "has_codescan_map_start": False,
                        "has_codescan_map_end": True,
                    },
                ],
                "ocr_map_lines": ocr_lines,
                "reopen_target_part": False,
            },
        )
        with patch.object(state.ws_manager, "broadcast", new=AsyncMock()):
            res = asyncio.run(node_0b.execute_core(bb))
        assert res.status == "success"

        # 1. Summary list endpoint
        raw_list_resp = asyncio.run(list_bundle_maps_endpoint())
        list_resp = json.loads(raw_list_resp.body.decode("utf-8")) if hasattr(raw_list_resp, "body") else raw_list_resp
        assert "bundle_maps" in list_resp
        assert "bundle_demo" in list_resp["bundle_maps"]
        s = list_resp["bundle_maps"]["bundle_demo"]
        assert s["map_file_name"] == "Demo_map.md"
        assert s["map_frames_captured"] == 2
        assert s["total_parts"] == 2
        assert s["total_project_files"] == 3

        # 2. Full bundle map inspector endpoint
        raw_detail_resp = asyncio.run(get_bundle_map_details_endpoint("bundle_demo"))
        detail_resp = json.loads(raw_detail_resp.body.decode("utf-8")) if hasattr(raw_detail_resp, "body") else raw_detail_resp
        assert detail_resp["found"] is True
        assert detail_resp["map_file_name"] == "Demo_map.md"
        assert len(detail_resp["map_frames"]) == 2
        assert detail_resp["map_frames"][0]["image_url"] == "/api/frames/p0_map_demo_map_md_pg1/image"
        assert detail_resp["map_frames"][1]["thumbnail_url"].startswith("/api/frames/p0_map_demo_map_md_pg2/thumbnail")
        assert len(detail_resp["ocr_map_lines"]) == len(ocr_lines)
        assert "<!-- CODESCAN_MAP_START -->" in detail_resp["stitched_markdown"]
        assert detail_resp["recreated_map_json"]["projectName"] == "Demo"
        assert len(detail_resp["recreated_map_json"]["parts"]) == 2
        assert detail_resp["audit"]["passed"] is True
        assert detail_resp["audit"]["checks_passed"] == detail_resp["audit"]["checks_total"]
    finally:
        state.multipart_bundle_state.clear()
        state.multipart_bundle_state.update(orig_mp)
        state.dag_state["nodes"] = orig_dag_nodes
        state.dag_state["groups"]["markdown_file_change"] = orig_mfc_group


def test_canonicalize_map_line_and_integrity_self_audit():
    """
    Verifies closed-schema `_map.md` line canonicalization AND the 8-check mathematical
    self-audit (`validate_bundle_map_integrity`) on both 100% valid maps (including
    alphabetically grouped folders with non-sequential startLine order) and corrupted maps.
    """
    from services.map_ocr_engine import (
        canonicalize_map_line,
        compute_missing_line_ranges,
        validate_bundle_map_integrity,
    )

    assert (
        canonicalize_map_line("> **Generated by Analyzer (Platform Scan)** / 2026-12-17T02:48:14.7212")
        == "> **Generated by Analyzer (Platform Scan)** | 2026-12-17T02:48:14.721Z"
    )
    assert (
        canonicalize_map_line("> Total Parts: **g** / Total Project Files: **435**")
        == "> Total Parts: **8** | Total Project Files: **435**"
    )
    assert (
        canonicalize_map_line("> Total Size: **5.36 MB** / Total Lines: **1 28,821** / Total Characters: **5,617,159**")
        == "> Total Size: **5.36 MB** | Total Lines: **128,821** | Total Characters: **5,617,159**"
    )
    assert canonicalize_map_line("'json'") == "```json"
    assert canonicalize_map_line('"schemaVersion": "1.o".', indent_prefix="  ") == '  "schemaVersion": "1.0",'
    assert canonicalize_map_line('"bvtes": 158', indent_prefix="    ") == '    "bytes": 158'
    assert canonicalize_map_line('"generatedAt": "2026-12-17T02:48:14.7212"', indent_prefix="  ") == '  "generatedAt": "2026-12-17T02:48:14.721Z",'
    assert canonicalize_map_line("<!-- C0DESCAN_MAP_END -->") == "<!-- CODESCAN_MAP_END -->"

    assert compute_missing_line_ranges([1, 2, 3, 7, 8, 12], start_line=1, end_line=14) == [
        [4, 6],
        [9, 11],
        [13, 14],
    ]

    # Valid map where directoryStructure lists parent dir (L210-L260) BEFORE __TEST__ dir (L100-L150)
    valid_schema = {
        "schemaVersion": "1.0",
        "projectName": "DIXUI",
        "generatedBy": "Analyzer (Platform Scan)",
        "generatedAt": "2026-12-17T02:48:14.721Z",
        "totalParts": 1,
        "totalProjectFiles": 2,
        "totalSize": "1.0 KB",
        "totalSizeBytes": 1000,
        "totalPartFileBytes": 1020,
        "totalLines": 100,
        "totalChars": 1000,
        "parts": [
            {
                "fileName": "DIXUI_part1.md",
                "part": "1 of 1",
                "partIndex": 1,
                "totalParts": 1,
                "filesInPart": 2,
                "totalProjectFiles": 2,
                "partSize": "1.0 KB",
                "partSizeBytes": 1000,
                "partFileBytes": 1020,
                "partTotalLines": 100,
                "partTotalChars": 1000,
                "directoryStructure": [
                    {
                        "path": "src/Terms",
                        "files": [
                            {
                                "name": "useTerms.tsx",
                                "startLine": 210,
                                "endLine": 260,
                                "code_scan_index": {
                                    "#": 2,
                                    "path": "DIXUI/src/Terms/useTerms.tsx",
                                    "lines": 60,
                                    "bytes": 600,
                                },
                            }
                        ],
                    },
                    {
                        "path": "src/Terms/__TEST__",
                        "files": [
                            {
                                "name": "Terms.test.tsx",
                                "startLine": 100,
                                "endLine": 150,
                                "code_scan_index": {
                                    "#": 1,
                                    "path": "DIXUI/src/Terms/__TEST__/Terms.test.tsx",
                                    "lines": 40,
                                    "bytes": 400,
                                },
                            }
                        ],
                    },
                ],
            }
        ],
    }
    cont_lines = [{"line_number": i, "text": f"L{i}"} for i in range(1, 21)]
    ok_audit = validate_bundle_map_integrity(
        valid_schema,
        ocr_map_lines=cont_lines,
        map_start_line=7,
        map_end_line=20,
        stop_gate_triggered=True,
    )
    assert ok_audit["passed"] is True
    assert ok_audit["integrity_pct"] == 100.0
    assert ok_audit["checks_passed"] == 8
    assert ok_audit["missing_lines_count"] == 0

    # Corrupt map: line gap (L5-L8 missing), wrong totalLines, wrong bytes, overlapping file range
    bad_schema = json.loads(json.dumps(valid_schema))
    bad_schema["totalLines"] = 999
    bad_schema["parts"][0]["directoryStructure"][1]["files"][0]["startLine"] = 220
    bad_schema["parts"][0]["directoryStructure"][1]["files"][0]["endLine"] = 240
    gapped_lines = [r for r in cont_lines if not (5 <= r["line_number"] <= 8)]
    bad_audit = validate_bundle_map_integrity(
        bad_schema,
        ocr_map_lines=gapped_lines,
        map_start_line=7,
        map_end_line=20,
        stop_gate_triggered=False,
    )
    assert bad_audit["passed"] is False
    assert bad_audit["missing_line_ranges"] == [[5, 8]]
    failed_ids = {c["id"] for c in bad_audit["checks"] if not c["passed"]}
    assert {"line_continuity", "map_end_stop_gate", "line_count_checksum", "file_invariants"}.issubset(failed_ids)


def test_map_ocr_engine_real_dixui_frames_100pct_accuracy():
    """
    Regression benchmark against the real on-disk `DIXUI_impact_map.md` Dark Mode screenshots
    verifying 100% character accuracy on every previously failing region:
      - pg1: italic green blockquote headers + all JSON top-level header fields
      - pg50: soft-wrapped 78-char `"path":` line + exact case + `__TEST__` + blinking caret removal
      - pg359: `__TEST__`, closing `}`, fence ```` ``` ````, and `<!-- CODESCAN_MAP_END -->` past Offline pill
    """
    import re
    from services.map_ocr_engine import scan_map_frame_fast

    frames_dir = Path(__file__).resolve().parents[1] / "storage" / "frames"
    pg1 = frames_dir / "p0_map_dixui_impact_map_md_pg1.png"
    pg50 = frames_dir / "p0_map_dixui_impact_map_md_pg50.png"
    pg359 = frames_dir / "p0_map_dixui_impact_map_md_pg359.png"
    if not (pg1.exists() and pg50.exists() and pg359.exists()):
        pytest.skip("Real on-disk DIXUI map PNG fixtures not present")

    r1 = scan_map_frame_fast(pg1, fallback_top_line=1)
    by1 = {r["line_number"]: r["text"] for r in r1["logical_rows"]}
    assert by1[1] == "# DIXUI (Bundle Map)"
    assert by1[3] == "> **Generated by Analyzer (Platform Scan)** | 2026-12-17T02:48:14.721Z"
    assert by1[4] == "> Total Parts: **8** | Total Project Files: **435**"
    assert by1[5] == "> Total Size: **5.36 MB** | Total Lines: **128,821** | Total Characters: **5,617,159**"
    assert by1[7] == "<!-- CODESCAN_MAP_START -->"
    assert by1[8] == "```json"
    assert by1[11].strip() == '"projectName": "DIXUI",'
    assert by1[12].strip() == '"generatedBy": "Analyzer (Platform Scan)",'
    assert by1[13].strip() == '"generatedAt": "2026-12-17T02:48:14.721Z",'
    assert by1[14].strip() == '"totalParts": 8,'
    assert by1[15].strip() == '"totalProjectFiles": 435,'
    assert by1[16].strip() == '"totalSize": "5.36 MB",'
    assert by1[17].strip() == '"totalSizeBytes": 5617590,'
    assert by1[18].strip() == '"totalPartFileBytes": 5741632,'
    assert by1[19].strip() == '"totalLines": 128821,'
    assert by1[20].strip() == '"totalChars": 5617159,'
    assert by1[22].strip() == "{"
    assert by1[23].strip() == '"fileName": "DIXUI_impact_part1.md",'

    r50 = scan_map_frame_fast(pg50)
    by50 = {r["line_number"]: r["text"] for r in r50["logical_rows"]}
    if 2679 in by50:
        assert by50[2679].strip() == '"path": "DIXUI/src/components/organisms/TermsAndConditions/useTermsAndConditions.tsx",'
        assert by50[2680].strip() == '"lines": 563,'
        assert by50[2687].strip() == '"path": "src/components/organisms/TermsAndConditions/__TEST__",'
        assert by50[2691].strip() == '"startLine": 20164,'

    # Locate the actual EOF frame on disk (whether 359-page or 440-page capture run)
    all_dixui_pgs = sorted(
        frames_dir.glob("p0_map_dixui_impact_map_md_pg*.png"),
        key=lambda p: int(re.search(r"_pg(\d+)\.png$", p.name).group(1)),
    )
    eof_pg = all_dixui_pgs[-1] if all_dixui_pgs else pg359
    r_eof = scan_map_frame_fast(eof_pg)
    by_eof = {r["line_number"]: r["text"] for r in r_eof["logical_rows"]}
    assert r_eof["has_codescan_map_end"] is True
    assert r_eof["codescan_map_end_line"] == 5465
    assert by_eof[5445].strip() == '"path": "src/utils/authorization/__TEST__",'
    assert by_eof[5463].strip() == "}"
    assert by_eof[5464].strip() == "```"
    assert by_eof[5465].strip() == "<!-- CODESCAN_MAP_END -->"


def test_scan_bundle_map_pages_gap_backtrack_and_stale_purge(tmp_path, monkeypatch):
    """
    Verifies two critical zero-gap scrolling safeguards in `scan_bundle_map_pages`:
      1. Stale `p0_map_<slug>_pg*.png` from earlier runs are purged before a fresh scan.
      2. When a viewport step jumps past lines (`top_ln > prev_bottom + 1`), automatic
         DPAD_UP gap-backtrack recovers the missing lines to achieve 0 gaps & 100% audit pass.
    """
    import cv2
    from services import ui_automator_service as uia

    monkeypatch.setattr(db, "DB_PATH", tmp_path / "gap_bt.db")
    frames_dir = tmp_path / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(state, "FRAMES_DIR", frames_dir)
    db.init_db()

    # Plant stale PNG from an older run
    stale_fp = frames_dir / "p0_map_demo_map_md_pg99.png"
    stale_fp.write_bytes(b"stale")
    assert stale_fp.exists()

    map_md = _build_sample_map_markdown("Demo")
    map_lines = map_md.splitlines()
    n_ln = len(map_lines)

    # Simulate: pg1 -> L1..20, pg2 jumps over L21..30 to L31..end, backtrack recovers L19..33!
    p1_rows = [{"line_number": i + 1, "text": map_lines[i], "confidence": 0.99} for i in range(0, 20)]
    p2_rows = [{"line_number": i + 1, "text": map_lines[i], "confidence": 0.99} for i in range(30, n_ln)]
    bt_rows = [{"line_number": i + 1, "text": map_lines[i], "confidence": 0.99} for i in range(18, min(33, n_ln))]

    def _mk_png(val: int) -> bytes:
        im = np.zeros((320, 640, 3), dtype=np.uint8)
        im[40:280, 60:580] = val
        _, buf = cv2.imencode(".png", im)
        return buf.tobytes()

    snaps = [_mk_png(25), _mk_png(90), _mk_png(55)]
    cap_i = {"n": 0}

    async def _fake_cap(serial, bypass_lock=True):
        idx = min(cap_i["n"], len(snaps) - 1)
        cap_i["n"] += 1
        return snaps[idx]

    async def _fake_auth(serial, disp_id, snap, actions):
        return snap

    def _fake_scan_fast(image_input, fallback_top_line=0, fallback_file_name="", frame_id="", page_index=0):
        if page_index == 1:
            rows = p1_rows
        elif page_index == 2:
            rows = p2_rows
        else:
            rows = bt_rows
        return {
            "logical_rows": rows,
            "top_line": rows[0]["line_number"],
            "bottom_line": rows[-1]["line_number"],
            "detected_title_bar_file_name": "Demo_map.md",
            "has_codescan_map_start": any("CODESCAN_MAP_START" in r["text"] for r in rows),
            "has_codescan_map_end": any("CODESCAN_MAP_END" in r["text"] for r in rows),
            "codescan_map_start_line": 7 if any("CODESCAN_MAP_START" in r["text"] for r in rows) else 0,
            "codescan_map_end_line": n_ln if any("CODESCAN_MAP_END" in r["text"] for r in rows) else 0,
        }

    with patch.object(uia, "get_active_adb_serial", AsyncMock(return_value="REAL-DEV")), \
         patch.object(uia, "detect_external_display_id", AsyncMock(return_value=2)), \
         patch.object(uia, "dismiss_keyboard", AsyncMock(return_value=None)), \
         patch.object(uia, "get_display_dimensions", AsyncMock(return_value=(1280, 1024))), \
         patch.object(uia, "direct_hid_to_display", AsyncMock(return_value=None)), \
         patch.object(uia, "send_hid_keycombination", AsyncMock(return_value={"status": "ok"})), \
         patch.object(uia, "run_adb_shell", AsyncMock(return_value="")), \
         patch.object(uia, "dispatch_accelerated_viewport_step", AsyncMock(return_value={"status": "ok"})), \
         patch.object(uia, "capture_external_screenshot", side_effect=_fake_cap), \
         patch.object(uia, "_ensure_teams_authenticated_if_needed", side_effect=_fake_auth), \
         patch("services.map_ocr_engine.scan_map_frame_fast", side_effect=_fake_scan_fast):
        res = asyncio.run(
            uia.scan_bundle_map_pages(
                serial="REAL-DEV",
                display_id=2,
                map_file_name="Demo_map.md",
                max_pages=6,
                probe_eof_via_ctrl_end=False,
            )
        )

    assert not stale_fp.exists(), "Stale p0_map_*_pg99.png must be purged before a fresh scan"
    assert res["success"] is True
    assert res["stop_gate_triggered"] is True
    assert res["audit"]["passed"] is True
    assert res["audit"]["missing_lines_count"] == 0
    assert len(res["ocr_map_lines"]) == n_ln


def test_reocr_endpoint_and_unscanned_captures_never_fabricate_zeros(tmp_path, monkeypatch):
    """
    Verifies:
      1. When `p0_map_*.png` exist on disk WITHOUT a `<bundle_id>_map.json` snapshot,
         `resolve_bundle_map_artifact()` sets `needs_reocr=True` and `ocr_lines_source='unscanned_captures'`
         (never fabricating fake zero-filled JSON or fake P1..PN line badges).
      2. `POST /api/projects/bundle/{bundle_id}/map/reocr` re-OCRs disk PNGs with `scan_map_frame_fast`,
         writes `<bundle_id>_map.json`, passes 100% audit, and invalidates summary cache cleanly.
    """
    import cv2
    from routers.projects import reocr_bundle_map_endpoint
    from services.bundle_map_parser import (
        invalidate_bundle_map_summaries_cache,
        list_bundle_map_summaries,
        resolve_bundle_map_artifact,
    )

    monkeypatch.setattr(db, "DB_PATH", tmp_path / "reocr_test.db")
    frames_dir = tmp_path / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(state, "FRAMES_DIR", frames_dir)
    db.init_db()
    invalidate_bundle_map_summaries_cache()

    p1 = db.create_project("Demo_part1.md", "Part 1", 0)
    db.update_project_bundle_metadata(
        p1["id"],
        bundle_id="bundle_demo_reocr",
        bundle_name="Demo",
        part_number=1,
        total_parts=2,
        part_file_name="Demo_part1.md",
    )

    map_md = _build_sample_map_markdown("Demo")
    map_lines = map_md.splitlines()
    mid = len(map_lines) // 2

    # Write 2 distinct PNGs + 2 duplicate copies of Pg 2 on disk WITHOUT saving any snapshot JSON yet
    for idx, val in ((1, 30), (2, 95), (3, 95), (4, 95)):
        im = np.zeros((320, 640, 3), dtype=np.uint8)
        im[40:280, 60:580] = val
        cv2.imwrite(str(frames_dir / f"p0_map_demo_map_md_pg{idx}.png"), im)

    # 1. Before Re-OCR: must honestly flag `needs_reocr=True`, zero fake P1..PN lines!
    before = resolve_bundle_map_artifact("bundle_demo_reocr", bundle_name="Demo", map_file_name="Demo_map.md")
    assert before["needs_reocr"] is True
    assert before["ocr_lines_source"] == "unscanned_captures"
    assert before["ocr_map_lines"] == []
    assert len(before["map_frames"]) == 4

    # 2. Invoke Re-OCR endpoint (must deduplicate 3 identical copies of Pg 2 down to 2 canonical frames!)
    def _fake_fast(image_input, fallback_top_line=0, fallback_file_name="", frame_id="", page_index=0):
        sl = range(0, mid) if page_index == 1 else range(mid, len(map_lines))
        rows = [{"line_number": i + 1, "text": map_lines[i], "confidence": 0.99} for i in sl]
        return {
            "logical_rows": rows,
            "top_line": rows[0]["line_number"],
            "bottom_line": rows[-1]["line_number"],
            "has_codescan_map_start": page_index == 1,
            "has_codescan_map_end": page_index >= 2,
            "codescan_map_start_line": 7 if page_index == 1 else 0,
            "codescan_map_end_line": len(map_lines) if page_index >= 2 else 0,
        }

    with patch("services.map_ocr_engine.scan_map_frame_fast", side_effect=_fake_fast), \
         patch.object(state.ws_manager, "broadcast", new=AsyncMock()):
        raw_resp = asyncio.run(
            reocr_bundle_map_endpoint(
                "bundle_demo_reocr",
                {"bundle_name": "Demo", "map_file_name": "Demo_map.md", "hydrate_sqlite": True},
            )
        )
    resp = json.loads(raw_resp.body.decode("utf-8")) if hasattr(raw_resp, "body") else raw_resp

    assert resp["status"] == "ok"
    assert resp["reocr"]["parts_parsed"] == 2
    assert resp["reocr"]["duplicates_removed"] == 2
    assert resp["reocr"]["frames_scanned"] == 2
    assert resp["reocr"]["audit"]["passed"] is True
    assert resp["artifact"]["needs_reocr"] is False
    assert len(resp["artifact"]["map_frames"]) == 2
    assert [f["page_index"] for f in resp["artifact"]["map_frames"]] == [1, 2]
    assert resp["artifact"]["ocr_lines_source"] == "captured_ocr"
    assert resp["artifact"]["recreated_map_json"]["projectName"] == "Demo"
    assert resp["artifact"]["audit"]["checks_passed"] == 8

    # Summary cache must reflect the new deduplicated snapshot immediately
    summaries = list_bundle_map_summaries()
    assert summaries["bundle_demo_reocr"]["has_snapshot"] is True
    assert summaries["bundle_demo_reocr"]["needs_reocr"] is False
    assert summaries["bundle_demo_reocr"]["map_frames_captured"] == 2
    assert summaries["bundle_demo_reocr"]["audit"]["passed"] is True


def test_dag0_ctrl_end_eof_probe_offline_icon_and_zero_duplicate_stop_guard(tmp_path, monkeypatch):
    """
    Verifies the upgraded DAG Group 0 `_map.md` capture flow:
      1. `probe_map_eof_line_from_image` determines exact EOF even when Teams' bottom-left
         `Offline` overlay occludes the last 1-2 lines (`}` -> extrapolates `+2` to `CODESCAN_MAP_END`).
      2. `inspect_bundle_map_with_retry` runs upfront HID `Ctrl+End` (113, 123) -> `Ctrl+Home` (113, 122),
         calibrates exact `target_map_eof_line`, stops IMMEDIATELY when EOF is reached (even if
         `CODESCAN_MAP_END` was obscured during forward scroll), saves ZERO duplicate frames,
         and finishes in 1 single pass (never repeating 10x!).
    """
    import cv2
    from services import ui_automator_service as uia
    from services.map_ocr_engine import probe_map_eof_line_from_image

    monkeypatch.setattr(db, "DB_PATH", tmp_path / "eof_guard.db")
    frames_dir = tmp_path / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(state, "FRAMES_DIR", frames_dir)
    db.init_db()

    # 1. Verify Offline-icon extrapolation when `Offline` pill hides ``` and <!-- CODESCAN_MAP_END -->
    dummy_img = np.zeros((1024, 1280, 3), dtype=np.uint8)
    with patch("ocr_engine.detect_offline_editor_overlay", return_value={"detected": True, "offline_detected": True}), \
         patch("services.map_ocr_engine.scan_map_frame_fast", return_value={
             "logical_rows": [
                 {"line_number": 5461, "text": "    }", "confidence": 0.99},
                 {"line_number": 5462, "text": "  ]", "confidence": 0.99},
                 {"line_number": 5463, "text": "}", "confidence": 0.99},
             ],
             "top_line": 5443,
             "bottom_line": 5463,
             "has_codescan_map_end": False,
             "codescan_map_end_line": 0,
             "detected_title_bar_file_name": "DIXUI_impact_map.md",
         }):
        off_probe = probe_map_eof_line_from_image(dummy_img, "DIXUI_impact_map.md")
    assert off_probe["offline_overlay_detected"] is True
    assert off_probe["eof_line"] == 5465
    assert off_probe["eof_probe_method"] == "offline_icon_extrapolated_from_brace"

    # 2. End-to-end DAG 0 Ctrl+End calibration + zero-duplicate EOF stop guard
    map_md = _build_sample_map_markdown("Demo")
    map_lines = map_md.splitlines()
    n_ln = len(map_lines)
    mid = n_ln // 2

    def _mk_png(val: int) -> bytes:
        im = np.zeros((320, 640, 3), dtype=np.uint8)
        im[40:280, 60:580] = val
        _, buf = cv2.imencode(".png", im)
        return buf.tobytes()

    # Capture stream: [Ctrl+End EOF probe, Pg 1, Pg 2 (reaches EOF), then 5 duplicate EOF snaps that MUST be ignored!]
    snaps = [_mk_png(120), _mk_png(30), _mk_png(95), _mk_png(95), _mk_png(95), _mk_png(95)]
    cap_idx = {"i": 0}
    hid_calls: List[tuple] = []

    async def _fake_cap(serial, bypass_lock=True):
        idx = min(cap_idx["i"], len(snaps) - 1)
        cap_idx["i"] += 1
        return snaps[idx]

    async def _fake_hid(k1, k2, serial=None, caller_node=""):
        hid_calls.append((k1, k2, caller_node))
        return {"status": "ok"}

    async def _fake_auth(serial, disp_id, snap, actions):
        return snap

    def _fake_probe_eof(img, fallback_file_name=""):
        eof_rows = [{"line_number": i + 1, "text": map_lines[i], "confidence": 0.99} for i in range(mid, n_ln)]
        return {
            "eof_line": n_ln,
            "top_line": mid + 1,
            "bottom_line": n_ln,
            "has_codescan_map_end": True,
            "codescan_map_end_line": n_ln,
            "offline_overlay_detected": True,
            "eof_probe_method": "codescan_map_end_marker",
            "logical_rows": eof_rows,
            "detected_title_bar_file_name": "Demo_map.md",
            "viewport_hash": "eof_hash",
        }

    def _fake_scan_fast(image_input, fallback_top_line=0, fallback_file_name="", frame_id="", page_index=0):
        if page_index == 1:
            rows = [{"line_number": i + 1, "text": map_lines[i], "confidence": 0.99} for i in range(0, mid)]
            return {
                "logical_rows": rows,
                "top_line": 1,
                "bottom_line": mid,
                "has_codescan_map_start": True,
                "has_codescan_map_end": False,
                "codescan_map_start_line": 7,
                "codescan_map_end_line": 0,
            }
        # Simulate Offline icon hiding the final `CODESCAN_MAP_END` line on forward scan Pg 2
        # so stopping relies on the calibrated `Ctrl+End` EOF line + merging `eof_probe_rows`!
        rows = [{"line_number": i + 1, "text": map_lines[i], "confidence": 0.99} for i in range(mid, n_ln)]
        return {
            "logical_rows": rows[:-1],
            "top_line": mid + 1,
            "bottom_line": n_ln,
            "has_codescan_map_start": False,
            "has_codescan_map_end": False,
            "codescan_map_start_line": 0,
            "codescan_map_end_line": 0,
        }

    with patch.object(uia, "get_active_adb_serial", AsyncMock(return_value="REAL-DEV")), \
         patch.object(uia, "detect_external_display_id", AsyncMock(return_value=2)), \
         patch.object(uia, "dismiss_keyboard", AsyncMock(return_value=None)), \
         patch.object(uia, "get_display_dimensions", AsyncMock(return_value=(1280, 1024))), \
         patch.object(uia, "direct_hid_to_display", AsyncMock(return_value=None)), \
         patch.object(uia, "send_hid_keycombination", side_effect=_fake_hid), \
         patch.object(uia, "run_adb_shell", AsyncMock(return_value="")), \
         patch.object(uia, "dispatch_accelerated_viewport_step", AsyncMock(return_value={"status": "ok"})), \
         patch.object(uia, "capture_external_screenshot", side_effect=_fake_cap), \
         patch.object(uia, "_ensure_teams_authenticated_if_needed", side_effect=_fake_auth), \
         patch("services.map_ocr_engine.probe_map_eof_line_from_image", side_effect=_fake_probe_eof), \
         patch("services.map_ocr_engine.scan_map_frame_fast", side_effect=_fake_scan_fast):
        res = asyncio.run(
            uia.inspect_bundle_map_with_retry(
                serial="REAL-DEV",
                display_id=2,
                map_file_name="Demo_map.md",
                ensure_editor_ready=False,
                max_retries=2,
                probe_eof_via_ctrl_end=True,
            )
        )

    # Verify HID Ctrl+End (113, 123) and Ctrl+Home (113, 122) were dispatched upfront
    assert any(k1 == 113 and k2 == 123 for k1, k2, _ in hid_calls), f"Expected Ctrl+End HID call, got {hid_calls}"
    assert any(k1 == 113 and k2 == 122 for k1, k2, _ in hid_calls), f"Expected Ctrl+Home HID call, got {hid_calls}"
    assert res["attempts"] == 1
    assert res["success"] is True
    assert res["stop_gate_triggered"] is True
    assert res["map_eof_total_lines"] == n_ln
    assert res["offline_overlay_detected"] is True
    assert res["map_frames_captured"] == 2
    assert len(list(frames_dir.glob("p0_map_demo_map_md_pg*.png"))) == 2
    assert res["audit"]["passed"] is True
    assert res["audit"]["missing_lines_count"] == 0


def test_p0_single_flight_lock_map_only_open_and_folder_guard(tmp_path, monkeypatch):
    """
    Regression test for P0 DAG Group 0 operational bugs:
      1. Single-flight lock (`_P0_GROUP_LOCK`) immediately returns `already_running` for
         overlapping requests so concurrent P0 flows can never fight over the same device.
      2. `PartMetadataScanNode` defaults to `reopen_target_part=False` and NEVER opens split
         `_part#.md` files during P0.
      3. `open_bundle_map_file_in_teams` refuses to call `prepare_markdown_editor_window` if
         Teams remains on the folder list (`status='tap_did_not_open'`).
      4. `prepare_markdown_editor_window` aborts cleanly (`status='still_on_folder_view'`) if
         invoked on a folder list, and uses `locate_toolbar_icons_cv` keys `pencil`/`theme_dropdown`.
      5. `predetermine_bundle_from_folder_screenshot` keeps an already-open `*_map.md` open
         without a wasted exit->reopen round-trip when `reopen_editor=False`.
    """
    import cv2
    from routers import dag_helpers
    from services import ui_automator_service as uia

    monkeypatch.setattr(db, "DB_PATH", tmp_path / "p0_guards.db")
    frames_dir = tmp_path / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(state, "FRAMES_DIR", frames_dir)
    db.init_db()

    # 1. Single-flight lock rejects concurrent P0 launch immediately
    async def _check_single_flight():
        async with dag_helpers._P0_GROUP_LOCK:
            assert dag_helpers.is_p0_group_running() is True
            dup = await dag_helpers.execute_dag_group_markdown_file_change(
                serial="mock_dev",
                mode="scan_folder",
            )
            assert dup["status"] == "already_running"
            assert dup["running"] is True
        assert dag_helpers.is_p0_group_running() is False

    asyncio.run(_check_single_flight())

    # 2. PartMetadataScanNode default config NEVER reopens `_part#.md` during P0
    node_0b = PartMetadataScanNode()
    assert node_0b.get_default_config()["reopen_target_part"] is False
    assert node_0b.get_default_config()["max_retries_per_map"] == 2

    # 3. `open_bundle_map_file_in_teams` refuses to tap editor toolbar if Teams stayed on folder view
    im = np.zeros((320, 640, 3), dtype=np.uint8)
    _, png_buf = cv2.imencode(".png", im)
    png_bytes = png_buf.tobytes()

    folder_only_scan = {
        "is_folder_view": True,
        "folder_name": "DIXUI_Impact",
        "files": [{"file_name": "DIXUI_impact_map.md", "is_map_file": True, "tap_coords": (320, 220)}],
        "map_files": [{"file_name": "DIXUI_impact_map.md", "is_map_file": True, "tap_coords": (320, 220)}],
    }
    prep_mock = AsyncMock(return_value={"success": True})
    with patch.object(uia, "get_active_adb_serial", AsyncMock(return_value="REAL-DEV")), \
         patch.object(uia, "detect_external_display_id", AsyncMock(return_value=10)), \
         patch.object(uia, "capture_external_screenshot", AsyncMock(return_value=png_bytes)), \
         patch.object(uia, "_ensure_teams_authenticated_if_needed", AsyncMock(return_value=png_bytes)), \
         patch.object(uia, "scan_folder_markdown_files_cv", return_value=folder_only_scan), \
         patch.object(uia, "run_adb_shell", AsyncMock(return_value={"stdout": ""})), \
         patch.object(uia, "prepare_markdown_editor_window", prep_mock):
        open_res = asyncio.run(
            uia.open_bundle_map_file_in_teams(
                serial="REAL-DEV",
                display_id=10,
                target_map_file_name="DIXUI_impact_map.md",
                base_prefix="DIXUI_impact",
                ensure_editor_ready=True,
            )
        )
    assert open_res["success"] is False
    assert open_res["status"] == "tap_did_not_open"
    assert prep_mock.await_count == 0, "prepare_markdown_editor_window must NEVER run when still on folder view!"

    # 4. `prepare_markdown_editor_window` aborts cleanly on folder list without tapping Edit/Dark Mode
    edit_mock = AsyncMock(return_value={"success": True, "actions": []})
    dark_mock = AsyncMock(return_value={"success": True, "actions": []})
    with patch.object(uia, "get_active_adb_serial", AsyncMock(return_value="REAL-DEV")), \
         patch.object(uia, "detect_external_display_id", AsyncMock(return_value=10)), \
         patch.object(uia, "run_adb_shell", AsyncMock(return_value={"stdout": ""})), \
         patch.object(uia, "capture_external_screenshot", AsyncMock(return_value=png_bytes)), \
         patch.object(uia, "scan_folder_markdown_files_cv", return_value={"is_folder_view": True}), \
         patch.object(uia, "enable_edit_mode", edit_mock), \
         patch.object(uia, "select_dark_mode", dark_mock):
        prep_folder_res = asyncio.run(uia.prepare_markdown_editor_window(serial="REAL-DEV", display_id=10))
    assert prep_folder_res["success"] is False
    assert prep_folder_res["status"] == "still_on_folder_view"
    assert edit_mock.await_count == 0 and dark_mock.await_count == 0

    # 5. `predetermine_bundle_from_folder_screenshot` keeps already-open `*_map.md` open when `reopen_editor=False`
    exit_mock = AsyncMock(return_value={"folder_scan": {"is_folder_view": True}, "actions": []})
    with patch.object(uia, "get_active_adb_serial", AsyncMock(return_value="REAL-DEV")), \
         patch.object(uia, "detect_external_display_id", AsyncMock(return_value=10)), \
         patch.object(uia, "capture_external_screenshot", AsyncMock(return_value=png_bytes)), \
         patch.object(uia, "_ensure_teams_authenticated_if_needed", AsyncMock(return_value=png_bytes)), \
         patch.object(uia, "scan_folder_markdown_files_cv", return_value={"is_folder_view": False}), \
         patch("alignment_engine.detect_teams_markdown_alignment", return_value={
             "file_name": "DIXUI_impact_map.md",
             "is_map_file": True,
             "is_aligned": True,
         }), \
         patch.object(uia, "exit_markdown_to_folder_list", exit_mock):
        pred_res = asyncio.run(
            uia.predetermine_bundle_from_folder_screenshot(
                serial="REAL-DEV",
                display_id=10,
                reopen_editor=False,
                force_rescan=True,
                inspect_part_contents=False,
            )
        )
    assert pred_res["status"] == "success"
    assert pred_res["map_file_name"] == "DIXUI_impact_map.md"
    assert exit_mock.await_count == 0, "Must NOT exit already-open _map.md during P0!"


def test_auto_new_project_full_dag_pipeline_and_single_flight_guard(tmp_path, monkeypatch):
    """
    Verifies the zero-prompt New Project workflow (`POST /api/projects/auto-create-and-run`):
      1. Detects bundle name in DAG 0 (`reopen_target_part=False` preserving P0 map-only contract),
         creates/activates the SQLite project without prompting, opens Part 1, runs Phase I Initialize,
         and launches Phase II Capture Loop with `auto_chain_enabled=True` (auto-chaining to Phase III).
      2. Enforces single-flight locking (`already_running`) when a second request arrives concurrently.
      3. Halts safely without opening a part or starting Phase I/II when Phase 0 detects nothing or errors.
      4. Auto-creates a project for a single markdown file fallback (no `_map.md`) and still runs P1 -> P2.
    """
    import routers.dag_helpers as dh
    import routers.orchestration as orch
    from routers.projects import auto_create_project_and_run_full_dag
    from services import ui_automator_service as uia

    monkeypatch.setattr(db, "DB_PATH", tmp_path / "auto_new_proj.db")
    db.init_db()

    orig_mp = dict(state.multipart_bundle_state)
    orig_align = dict(state.latest_alignment_status)
    orig_loop = bool(getattr(state, "capture_loop_running", False))
    state.capture_loop_running = False

    try:
        # 1. Full happy path: P0 (map-only) -> open Part 1 -> Phase I -> Phase II (auto_chain_enabled=True)
        call_order = []

        async def _fake_p0(**kwargs):
            call_order.append(("p0", kwargs.get("mode"), bool((kwargs.get("payload") or {}).get("reopen_target_part"))))
            assert kwargs.get("mode") == "scan_folder"
            assert bool((kwargs.get("payload") or {}).get("reopen_target_part")) is False
            await state.activate_or_create_bundle_part_project(
                part_number=1,
                file_name="DIXUI_impact_part1.md",
                bundle_id="bundle_dixui_impact",
                bundle_name="DIXUI_impact",
                total_parts=8,
                broadcast=False,
            )
            state.multipart_bundle_state.update({
                "is_multipart": True,
                "bundle_id": "bundle_dixui_impact",
                "base_prefix": "DIXUI_impact",
                "map_file_name": "DIXUI_impact_map.md",
                "current_part": 1,
                "total_parts": 8,
                "active_file_name": "DIXUI_impact_part1.md",
                "predetermined_parts": [{"part_number": 1, "file_name": "DIXUI_impact_part1.md"}],
            })
            return {
                "status": "success",
                "base_prefix": "DIXUI_impact",
                "map_file_name": "DIXUI_impact_map.md",
                "predetermined_parts": [{"part_number": 1, "file_name": "DIXUI_impact_part1.md"}],
                "bundle_totals": {"bundle_name": "DIXUI_impact", "total_parts": 8},
            }

        async def _fake_open_part(**kwargs):
            call_order.append(("open_part", kwargs.get("target_part_number"), kwargs.get("target_file_name")))
            return {"status": "success", "success": True, "opened_file_name": kwargs.get("target_file_name")}

        async def _fake_init(**kwargs):
            call_order.append(("initialize", kwargs.get("project_id")))
            return {"status": "success", "group": "initialize", "total_lines": 1200, "verified": True}

        async def _fake_start_loop(payload=None):
            call_order.append(("start_dag_loop", bool(state.multipart_bundle_state.get("auto_chain_enabled"))))
            return {"status": "started", "resume_top_line": 1}

        with patch.object(dh, "get_active_adb_serial", AsyncMock(return_value="REAL-PIXEL-8")), \
             patch.object(dh, "detect_external_display_id", AsyncMock(return_value=8)), \
             patch.object(dh, "execute_dag_group_markdown_file_change", side_effect=_fake_p0), \
             patch.object(uia, "open_specific_bundle_part_in_teams", side_effect=_fake_open_part), \
             patch.object(dh, "execute_dag_group_initialize", side_effect=_fake_init), \
             patch.object(orch, "start_dag_loop", side_effect=_fake_start_loop), \
             patch.object(state.ws_manager, "broadcast", new=AsyncMock()):
            res = asyncio.run(
                auto_create_project_and_run_full_dag({"async_run": False, "serial": "REAL-PIXEL-8"})
            )

        assert res["status"] == "success"
        assert res["bundle_name"] == "DIXUI_impact"
        assert res["project"]["bundle_name"] == "DIXUI_impact"
        assert res["project"]["part_file_name"] == "DIXUI_impact_part1.md"
        assert [c[0] for c in call_order] == ["p0", "open_part", "initialize", "start_dag_loop"]
        assert call_order[0] == ("p0", "scan_folder", False)
        assert call_order[1] == ("open_part", 1, "DIXUI_impact_part1.md")
        assert call_order[3] == ("start_dag_loop", True)

        # 2. Single-flight lock rejects overlapping concurrent auto-create requests
        async def _check_concurrent_guard():
            gate = asyncio.Event()
            entered = asyncio.Event()

            async def _slow_p0(**kwargs):
                entered.set()
                await gate.wait()
                return {"status": "error", "error": "cancelled_in_test"}

            with patch.object(dh, "get_active_adb_serial", AsyncMock(return_value="REAL-PIXEL-8")), \
                 patch.object(dh, "detect_external_display_id", AsyncMock(return_value=8)), \
                 patch.object(dh, "execute_dag_group_markdown_file_change", side_effect=_slow_p0), \
                 patch.object(state.ws_manager, "broadcast", new=AsyncMock()):
                t1 = asyncio.create_task(
                    auto_create_project_and_run_full_dag({"async_run": False, "serial": "REAL-PIXEL-8"})
                )
                await entered.wait()
                dup = await auto_create_project_and_run_full_dag({"async_run": True, "serial": "REAL-PIXEL-8"})
                gate.set()
                await t1
                return dup

        dup_res = asyncio.run(_check_concurrent_guard())
        assert dup_res["status"] == "already_running"
        assert dup_res["running"] is True

        # 3. Halt safely if Phase 0 detects NO bundle/file (never touch open_part / init / capture loop)
        open_mock = AsyncMock()
        init_mock = AsyncMock()
        loop_mock = AsyncMock()
        state.multipart_bundle_state.clear()
        state.latest_alignment_status.clear()
        with patch.object(dh, "get_active_adb_serial", AsyncMock(return_value="REAL-PIXEL-8")), \
             patch.object(dh, "detect_external_display_id", AsyncMock(return_value=8)), \
             patch.object(dh, "execute_dag_group_markdown_file_change", AsyncMock(return_value={
                 "status": "success",
                 "base_prefix": "",
                 "map_file_name": "",
                 "opened_file_name": "",
                 "predetermined_parts": [],
                 "bundle_totals": {},
             })), \
             patch.object(uia, "open_specific_bundle_part_in_teams", open_mock), \
             patch.object(dh, "execute_dag_group_initialize", init_mock), \
             patch.object(orch, "start_dag_loop", loop_mock), \
             patch.object(state.ws_manager, "broadcast", new=AsyncMock()):
            empty_res = asyncio.run(
                auto_create_project_and_run_full_dag({"async_run": False, "serial": "REAL-PIXEL-8"})
            )
        assert empty_res["status"] == "error"
        assert empty_res["stage"] == "detect_and_create"
        assert open_mock.await_count == 0
        assert init_mock.await_count == 0
        assert loop_mock.await_count == 0

        # 4. Single-file fallback (no _map.md, single standalone .md detected) auto-creates SQLite project & runs P1 -> P2
        init_single = AsyncMock(return_value={"status": "success", "total_lines": 250, "verified": True})
        loop_single = AsyncMock(return_value={"status": "started", "resume_top_line": 1})
        with patch.object(dh, "get_active_adb_serial", AsyncMock(return_value="mock_dev")), \
             patch.object(dh, "execute_dag_group_markdown_file_change", AsyncMock(return_value={
                 "status": "success",
                 "base_prefix": "StandaloneGuide",
                 "map_file_name": "",
                 "opened_file_name": "StandaloneGuide.md",
                 "predetermined_parts": [],
                 "bundle_totals": {},
             })), \
             patch.object(dh, "execute_dag_group_initialize", init_single), \
             patch.object(orch, "start_dag_loop", loop_single), \
             patch.object(state.ws_manager, "broadcast", new=AsyncMock()):
            single_res = asyncio.run(
                auto_create_project_and_run_full_dag({"async_run": False, "serial": "mock_dev"})
            )
        assert single_res["status"] == "success"
        assert single_res["bundle_name"] == "StandaloneGuide"
        assert single_res["project"]["part_file_name"] == "StandaloneGuide.md"
        assert init_single.await_count == 1
        assert loop_single.await_count == 1
    finally:
        state.capture_loop_running = orig_loop
        state.multipart_bundle_state.clear()
        state.multipart_bundle_state.update(orig_mp)
        state.latest_alignment_status.clear()
        state.latest_alignment_status.update(orig_align)


def test_p0_zero_gap_immediate_reposition_pre_ocr_gate_and_forensic_ocr_fixes(tmp_path, monkeypatch):
    """
    Verifies the upgraded decoupled P0 zero-gap engine & 100%-accuracy OCR fixes:
      1. Forensic OCR regressions fixed: `"":5.`, `"code scan index". -`, `"startl ine". 3176`,
         `"nath". "DIXU/Src/ComponentS /Router/styles ts"`, `+"name". "buttonclickutils ts"`,
         plus `cross_validate_map_lines_before_parse` and unclipped > clipped scoring.
      2. Immediate Stop & Arrow-Up Reposition when a single gap occurs (`cur_top > frontier + 1`):
         never saves the gapped overshoot frame, arrows UP to put previous bottom line on top,
         passes Pre-OCR 0-Gap Gate (`gap_count == 0`), and achieves 100% 8/8 audit pass.
      3. Hard Pre-OCR 0-Gap Gate BLOCKS full-body OCR (`ocr_blocked_by_gaps=True`, `gap_count=1`)
         whenever an unresolved gap remains!
      4. Standalone `MapPositionVerifyNode` (`node_0p`) accurately reports `gap_count == 0` vs `gap_count > 0`.
    """
    import cv2
    from unittest.mock import MagicMock
    from dag_nodes.map_position_verify_node import MapPositionVerifyNode
    from services import adb_service as adb_svc
    from services import ui_automator_service as uia
    from services.map_ocr_engine import (
        canonicalize_map_line,
        cross_validate_map_lines_before_parse,
        score_map_ocr_row,
    )

    # 1. Forensic OCR fixes from real DIXUI_impact_map.md failure modes
    assert canonicalize_map_line('"":5.', indent_prefix="                ") == '                "#": 5,'
    assert canonicalize_map_line('"code scan index". -', indent_prefix="              ") == '              "code_scan_index": {'
    assert canonicalize_map_line('"startl ine". 3176', indent_prefix="              ") == '              "startLine": 3176,'
    assert canonicalize_map_line('+"name". "buttonclickutils ts"', indent_prefix="              ") == '              "name": "buttonclickutils.ts",'
    assert canonicalize_map_line('"name". "web config"', indent_prefix="              ") == '              "name": "web.config",'
    assert canonicalize_map_line(
        '"nath". "DIXU/Src/ComponentS /Router/styles ts"', indent_prefix="                "
    ) == '                "path": "DIXU/Src/ComponentS/Router/styles.ts",'
    assert canonicalize_map_line(
        '"path": "DIXUI/src/components/atoms/EditCoverageModal/_test _/mockEditcoverage.ison",',
        indent_prefix="                ",
    ) == '                "path": "DIXUI/src/components/atoms/EditCoverageModal/__test__/mockEditcoverage.json",'

    # Unclipped schema-valid row strictly beats bottom-clipped row
    assert score_map_ocr_row('"name": "styles.ts",', 0.88, is_bottom_clipped=False) > score_map_ocr_row(
        '"name": "styles.ts",', 0.99, is_bottom_clipped=True
    )

    # Structural path cross-validation repairs subtle path OCR noise using `projectName` + `dir.path` + `name`
    repaired_map = cross_validate_map_lines_before_parse({
        11: '  "projectName": "DIXUI",',
        20: '          "path": "src/components/atoms/EditCoverageModal/__test__",',
        23: '              "name": "mockEditCoverage.json",',
        26: '              "code_scan_index": {',
        27: '                "#": 56,',
        28: '                "path": "DIXUI/src/componentS/atomS/EditcoverageModal/_teSt/mockEditCOverage.json",',
        29: '              }',
    })
    assert repaired_map[28] == '                "path": "DIXUI/src/components/atoms/EditCoverageModal/__test__/mockEditCoverage.json",'

    # 2. Immediate Stop & Arrow-Up Reposition -> 0-Gap Pre-OCR Gate PASS -> Phase 2 OCR -> 8/8 Audit
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "zero_gap_gate.db")
    frames_dir = tmp_path / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(state, "FRAMES_DIR", frames_dir)
    db.init_db()

    map_md = _build_sample_map_markdown("Demo")
    map_lines = map_md.splitlines()
    n_ln = len(map_lines)

    def _mk_png(val: int) -> bytes:
        im = np.zeros((320, 640, 3), dtype=np.uint8)
        im[40:280, 60:580] = val
        _, buf = cv2.imencode(".png", im)
        return buf.tobytes()

    # Step sequence:
    #   Snap 0 (Pg 1): L1..20 (safe_bot=20)
    #   Snap 1 (Pg 2 overshoot): L28..45 (GAP L21..27! Must STOP IMMEDIATELY & Arrow UP!)
    #   Snap 2 (Repositioned Pg 2): L20..42 (previous bottom L20 on top -> 0 GAP!)
    #   Snap 3 (Pg 3 EOF): L42..n_ln (0 GAP, reaches CODESCAN_MAP_END!)
    snaps_ok = [_mk_png(20), _mk_png(85), _mk_png(50), _mk_png(125)]
    probes_ok = [
        {"ok": True, "top_line": 1, "safe_bottom_line": 20, "bottom_line": 20, "visible_visual_rows": 20, "gutter_map": [(304.0 + i * 27, i + 1) for i in range(20)], "pitch_y": 27.0, "top_row_y": 304.0, "caret_row_idx": 0, "caret_zone": "top", "has_codescan_map_start": True, "has_codescan_map_end": False},
        {"ok": True, "top_line": 28, "safe_bottom_line": 45, "bottom_line": 45, "visible_visual_rows": 18, "gutter_map": [(304.0 + i * 27, 28 + i) for i in range(18)], "pitch_y": 27.0, "top_row_y": 304.0, "caret_row_idx": 17, "caret_zone": "bottom", "has_codescan_map_start": False, "has_codescan_map_end": False},
        {"ok": True, "top_line": 20, "safe_bottom_line": 42, "bottom_line": 42, "visible_visual_rows": 23, "gutter_map": [(304.0 + i * 27, 20 + i) for i in range(23)], "pitch_y": 27.0, "top_row_y": 304.0, "caret_row_idx": 0, "caret_zone": "top", "has_codescan_map_start": False, "has_codescan_map_end": False},
        {"ok": True, "top_line": 42, "safe_bottom_line": n_ln, "bottom_line": n_ln, "visible_visual_rows": max(1, n_ln - 41), "gutter_map": [(304.0 + i * 27, 42 + i) for i in range(max(1, n_ln - 41))], "pitch_y": 27.0, "top_row_y": 304.0, "caret_row_idx": 10, "caret_zone": "bottom", "has_codescan_map_start": False, "has_codescan_map_end": True, "codescan_map_end_line": n_ln},
    ]
    cap_state = {"i": 0}
    probe_state = {"i": 0}
    arrow_deltas: List[int] = []
    ocr_calls: List[int] = []

    async def _fake_cap_ok(serial, bypass_lock=True):
        idx = min(cap_state["i"], len(snaps_ok) - 1)
        cap_state["i"] += 1
        return snaps_ok[idx]

    async def _fake_step_ok(delta_lines, **kwargs):
        arrow_deltas.append(int(delta_lines))
        return {"status": "ok"}

    def _fake_probe_ok(image_input, fallback_top_line=0, fallback_file_name="", frame_id="", page_index=0):
        idx = min(probe_state["i"], len(probes_ok) - 1)
        probe_state["i"] += 1
        return dict(probes_ok[idx])

    def _fake_ocr_ok(image_input, fallback_top_line=0, fallback_file_name="", frame_id="", page_index=0):
        ocr_calls.append(page_index)
        ranges = {1: (1, 20), 2: (20, 42), 3: (42, n_ln)}
        lo, hi = ranges.get(page_index, (1, n_ln))
        rows = [{"line_number": ln, "text": map_lines[ln - 1], "confidence": 0.99, "is_bottom_clipped": False} for ln in range(lo, min(hi, n_ln) + 1)]
        return {
            "logical_rows": rows,
            "top_line": rows[0]["line_number"],
            "safe_bottom_line": rows[-1]["line_number"],
            "bottom_line": rows[-1]["line_number"],
            "has_codescan_map_start": any("CODESCAN_MAP_START" in r["text"] for r in rows),
            "has_codescan_map_end": any("CODESCAN_MAP_END" in r["text"] for r in rows),
            "codescan_map_start_line": 7 if any("CODESCAN_MAP_START" in r["text"] for r in rows) else 0,
            "codescan_map_end_line": n_ln if any("CODESCAN_MAP_END" in r["text"] for r in rows) else 0,
        }

    with patch.object(uia, "get_active_adb_serial", AsyncMock(return_value="REAL-DEV")), \
         patch.object(uia, "detect_external_display_id", AsyncMock(return_value=8)), \
         patch.object(uia, "dismiss_keyboard", AsyncMock(return_value=None)), \
         patch.object(uia, "get_display_dimensions", AsyncMock(return_value=(1280, 1024))), \
         patch.object(uia, "direct_hid_to_display", AsyncMock(return_value=None)), \
         patch.object(uia, "send_hid_keycombination", AsyncMock(return_value={"status": "ok"})), \
         patch.object(uia, "run_adb_shell", AsyncMock(return_value="")), \
         patch.object(uia, "dispatch_accelerated_viewport_step", side_effect=_fake_step_ok), \
         patch.object(uia, "capture_external_screenshot", side_effect=_fake_cap_ok), \
         patch.object(uia, "_ensure_teams_authenticated_if_needed", AsyncMock(side_effect=lambda s, d, b, a: b)), \
         patch("services.map_ocr_engine.probe_map_gutter_bounds_fast", side_effect=_fake_probe_ok), \
         patch("services.map_ocr_engine.scan_map_frame_fast", side_effect=_fake_ocr_ok), \
         patch.object(state.ws_manager, "broadcast", new=AsyncMock()):
        res_ok = asyncio.run(
            uia.scan_bundle_map_pages(
                serial="REAL-DEV",
                display_id=8,
                map_file_name="Demo_map.md",
                max_pages=8,
                probe_eof_via_ctrl_end=False,
                require_zero_gaps_before_ocr=True,
            )
        )

    assert res_ok["success"] is True
    assert res_ok["pre_ocr_gate_passed"] is True
    assert res_ok["ocr_blocked_by_gaps"] is False
    assert res_ok["gap_count"] == 0
    assert res_ok["capture_gap_count"] == 0
    assert res_ok["reposition_count"] == 1
    assert any(d < 0 for d in arrow_deltas), f"Must immediately dispatch negative (UP) arrows on gap, got {arrow_deltas}"
    assert len(res_ok["map_frames"]) == 3, "Gapped overshoot frame must NOT be saved in clean 0-gap sequence"
    assert [(f["top_line"], f["bottom_line"]) for f in res_ok["map_frames"]] == [(1, 20), (20, 42), (42, n_ln)]
    assert ocr_calls == [1, 2, 3], "Full OCR must run ONLY after 0-gap gate passes on the 3 clean frames"
    assert res_ok["audit"]["passed"] is True
    assert res_ok["audit"]["gap_count"] == 0

    # 3. Hard Pre-OCR 0-Gap Gate BLOCKS OCR completely when an unresolved gap remains!
    snaps_gap = [_mk_png(20), _mk_png(125)]
    probes_gap = [
        {"ok": True, "top_line": 1, "safe_bottom_line": 20, "bottom_line": 20, "visible_visual_rows": 20, "gutter_map": [(304.0, 1)], "pitch_y": 27.0, "top_row_y": 304.0, "has_codescan_map_start": True, "has_codescan_map_end": False},
        {"ok": True, "top_line": 30, "safe_bottom_line": n_ln, "bottom_line": n_ln, "visible_visual_rows": 20, "gutter_map": [(304.0, 30)], "pitch_y": 27.0, "top_row_y": 304.0, "has_codescan_map_start": False, "has_codescan_map_end": True, "codescan_map_end_line": n_ln},
    ]
    g_cap_i = {"i": 0}
    g_prb_i = {"i": 0}
    blocked_ocr_mock = MagicMock()

    async def _fake_cap_gap(serial, bypass_lock=True):
        idx = min(g_cap_i["i"], len(snaps_gap) - 1)
        g_cap_i["i"] += 1
        return snaps_gap[idx]

    def _fake_probe_gap(image_input, fallback_top_line=0, fallback_file_name="", frame_id="", page_index=0):
        idx = min(g_prb_i["i"], len(probes_gap) - 1)
        g_prb_i["i"] += 1
        return dict(probes_gap[idx])

    with patch.object(uia, "get_active_adb_serial", AsyncMock(return_value="REAL-DEV")), \
         patch.object(uia, "detect_external_display_id", AsyncMock(return_value=8)), \
         patch.object(uia, "dismiss_keyboard", AsyncMock(return_value=None)), \
         patch.object(uia, "get_display_dimensions", AsyncMock(return_value=(1280, 1024))), \
         patch.object(uia, "direct_hid_to_display", AsyncMock(return_value=None)), \
         patch.object(uia, "send_hid_keycombination", AsyncMock(return_value={"status": "ok"})), \
         patch.object(uia, "run_adb_shell", AsyncMock(return_value="")), \
         patch.object(uia, "dispatch_accelerated_viewport_step", AsyncMock(return_value={"status": "ok"})), \
         patch.object(adb_svc, "navigate_to_target_top_line", AsyncMock(return_value={"status": "error", "reached": False})), \
         patch.object(uia, "capture_external_screenshot", side_effect=_fake_cap_gap), \
         patch.object(uia, "_ensure_teams_authenticated_if_needed", AsyncMock(side_effect=lambda s, d, b, a: b)), \
         patch("services.map_ocr_engine.probe_map_gutter_bounds_fast", side_effect=_fake_probe_gap), \
         patch("services.map_ocr_engine.scan_map_frame_fast", blocked_ocr_mock), \
         patch.object(state.ws_manager, "broadcast", new=AsyncMock()):
        res_blk = asyncio.run(
            uia.scan_bundle_map_pages(
                serial="REAL-DEV",
                display_id=8,
                map_file_name="Demo_map.md",
                max_pages=4,
                probe_eof_via_ctrl_end=False,
                require_zero_gaps_before_ocr=True,
            )
        )

    assert res_blk["success"] is False
    assert res_blk["ocr_blocked_by_gaps"] is True
    assert res_blk["pre_ocr_gate_passed"] is False
    assert res_blk["parse_mode"] == "blocked_by_gaps"
    assert res_blk["gap_count"] == 1
    assert res_blk["missing_lines_count"] == 9
    assert res_blk["gap_ranges"] == [[21, 29]]
    assert blocked_ocr_mock.call_count == 0, "Full OCR must NEVER run when gap_count > 0!"

    # 4. Standalone MapPositionVerifyNode (`node_0p`) verification
    node_0p = MapPositionVerifyNode()
    with patch.object(state.ws_manager, "broadcast", new=AsyncMock()):
        ok_0p = asyncio.run(
            node_0p.execute_core(
                DagBlackboard(payload={
                    "map_file_name": "Demo_map.md",
                    "map_eof_total_lines": 40,
                    "map_frames": [
                        {"page_index": 1, "top_line": 1, "bottom_line": 22},
                        {"page_index": 2, "top_line": 22, "bottom_line": 40},
                    ],
                })
            )
        )
        bad_0p = asyncio.run(
            node_0p.execute_core(
                DagBlackboard(payload={
                    "map_file_name": "Demo_map.md",
                    "map_eof_total_lines": 40,
                    "map_frames": [
                        {"page_index": 1, "top_line": 1, "bottom_line": 18},
                        {"page_index": 2, "top_line": 25, "bottom_line": 40},
                    ],
                })
            )
        )
    assert ok_0p.status == "success" and ok_0p.data["gap_count"] == 0 and ok_0p.data["pre_ocr_gate_passed"] is True
    assert bad_0p.status == "error" and bad_0p.data["gap_count"] == 1 and bad_0p.data["gap_ranges"] == [[19, 24]]


def test_ocr_json_repair_and_cross_validation_all_dixui_error_classes():
    """
    Regression test covering EVERY OCR JSON syntax & character glitch pattern observed
    across Parts 1, 3, 4, 6, 7, and 8 of `DIXUI_impact_map.md`:
      - Trailing `":` / `".` / `";` misread from `",`
      - Mid-string premature `", ` split on hyphen-wrapped `"path":` lines
      - Missing colon & trailing period on `"#"` (`"#" 111.`, `"#" 31,`)
      - Truncated string missing closing quote (`.stori`)
      - Space after `.` before extension (`details-segment. json`) and around `/`
      - Bidirectional `"name"` <-> `code_scan_index.path` repair (`mailCOnsentMOdal`,
        `XternalFOoter`, `cInsurance...`, `sSummaryPage`)
      - Impossible `endLine < startLine` (`999 < 9771`, `lines=225` -> `9999`)
    """
    from services.map_ocr_engine import (
        canonicalize_map_line,
        cross_validate_map_lines_before_parse,
    )
    from services.bundle_map_parser import parse_bundle_map_markdown, repair_ocr_json_text

    # 1. `canonicalize_map_line` unit checks
    assert canonicalize_map_line('                "#" 111.') == '"#": 111,'
    assert canonicalize_map_line('                "#" 31,') == '"#": 31,'
    assert (
        canonicalize_map_line(
            '                "path": "DIXUI/src/components/atoms/AgentApprovalModal/__TEST__/AgentApprovalModal.test.tsx":'
        )
        == '"path": "DIXUI/src/components/atoms/AgentApprovalModal/__TEST__/AgentApprovalModal.test.tsx",'
    )
    assert (
        canonicalize_map_line(
            '                "path": "DIXUI/src/components/organisms/DynamicFormSimple/custom-handlers /routingNumberHandler.ts".'
        )
        == '"path": "DIXUI/src/components/organisms/DynamicFormSimple/custom-handlers/routingNumberHandler.ts",'
    )
    assert (
        canonicalize_map_line(
            '                "path": "DIXUI/src/components/organisms/DynamicFormSimple/mock-data/payment-details-segment. json",'
        )
        == '"path": "DIXUI/src/components/organisms/DynamicFormSimple/mock-data/payment-details-segment.json",'
    )
    # Must NOT inject premature closing `",` when `allow_close_unterminated=False`
    assert (
        canonicalize_map_line(
            '                "path": "DIXUI/src/components/organisms/DynamicFormSimple/custom-',
            allow_close_unterminated=False,
        )
        == '"path": "DIXUI/src/components/organisms/DynamicFormSimple/custom-'
    )

    # 2. `cross_validate_map_lines_before_parse` bidirectional & malformed-line repair
    corrupted_lines = {
        1: "<!-- CODESCAN_MAP_START -->",
        2: "```json",
        3: "{",
        4: '  "schemaVersion": "1.0",',
        5: '  "projectName": "DIXUI",',
        6: '  "totalParts": 1,',
        7: '  "totalProjectFiles": 6,',
        8: '  "parts": [',
        9: "    {",
        10: '      "fileName": "DIXUI_impact_part1.md",',
        11: '      "part": "1 of 1",',
        12: '      "partIndex": 1,',
        13: '      "totalParts": 1,',
        14: '      "filesInPart": 6,',
        15: '      "totalProjectFiles": 6,',
        16: '      "partSize": "10.0 KB",',
        17: '      "partSizeBytes": 600,',
        18: '      "partFileBytes": 620,',
        19: '      "partTotalLines": 275,',
        20: '      "partTotalChars": 600,',
        21: '      "directoryStructure": [',
        22: "        {",
        23: '          "path": "src/components/atoms/EmailConsentModal/__test__",',
        24: '          "files": [',
        25: "            {",
        26: '              "name": "mailCOnsentMOdal.test.tsx",',
        27: '              "startLine": 3,',
        28: '              "endLine": 16,',
        29: '              "code_scan_index": {',
        30: '                "#" 1.',
        31: '                "path": "DIXUI/src/components/atoms/EmailConsentModal/__test__/EmailConsentModal.test.tsx":',
        32: '                "lines": 10,',
        33: '                "bytes": 100',
        34: "              }",
        35: "            }",
        36: "          ]",
        37: "        },",
        38: "        {",
        39: '          "path": "src/components/pages/SummaryPage",',
        40: '          "files": [',
        41: "            {",
        42: '              "name": "sSummaryPage.stories.tsx",',
        43: '              "startLine": 20,',
        44: '              "endLine": 33,',
        45: '              "code_scan_index": {',
        46: '                "#" 2,',
        47: '                "path": "DIXUI/src/components/pages/SummaryPage/SummaryPage.stories.tsx".',
        48: '                "lines": 10,',
        49: '                "bytes": 100',
        50: "              }",
        51: "            }",
        52: "          ]",
        53: "        },",
        54: "        {",
        55: '          "path": "src/components/molecules/DynamicExpositionInputWrapper",',
        56: '          "files": [',
        57: "            {",
        58: '              "name": "DynamicExpositionInputWrapper.stories.tsx",',
        59: '              "startLine": 40,',
        60: '              "endLine": 53,',
        61: '              "code_scan_index": {',
        62: '                "#": 3,',
        63: '                "path": "DIXUI/src/components/molecules/DynamicExpositionInputwrapper/DynamicExpositionInputwrapper.stori',
        64: '                "lines": 10,',
        65: '                "bytes": 100',
        66: "              }",
        67: "            }",
        68: "          ]",
        69: "        },",
        70: "        {",
        71: '          "path": "src/components/organisms/DynamicFormSimple/custom-handlers",',
        72: '          "files": [',
        73: "            {",
        74: '              "name": "addressVerificationHandler.ts",',
        75: '              "startLine": 60,',
        76: '              "endLine": 73,',
        77: '              "code_scan_index": {',
        78: '                "#": 4,',
        79: '                "path": "DIXUI/src/Components/OrganiSms/DynamiCFOrmsimple/cUstom-", handlers/addressVerificationHandler.ts",',
        80: '                "lines": 10,',
        81: '                "bytes": 100',
        82: "              }",
        83: "            },",
        84: "            {",
        85: '              "name": "naicReplacementTypeHandler.test.ts",',
        86: '              "startLine": 80,',
        87: '              "endLine": 93,',
        88: '              "code_scan_index": {',
        89: '                "#": 5,',
        90: '                "path": "DIXUI/src/Components/OrganiSms/DynamiCFOrmsimple/cUstom-",',
        91: '                "lines": 10,',
        92: '                "bytes": 100',
        93: "              }",
        94: "            }",
        95: "          ]",
        96: "        },",
        97: "        {",
        98: '          "path": "src/components/organisms/CustomSegment",',
        99: '          "files": [',
        100: "            {",
        101: '              "name": "CustomSegment.tsx",',
        102: '              "startLine": 9771,',
        103: '              "endLine": 999,',
        104: '              "code_scan_index": {',
        105: '                "#": 6,',
        106: '                "path": "DIXUI/src/components/organisms/CustomSegment/CustomSegment.tsx",',
        107: '                "lines": 225,',
        108: '                "bytes": 100',
        109: "              }",
        110: "            }",
        111: "          ]",
        112: "        }",
        113: "      ]",
        114: "    }",
        115: "  ]",
        116: "}",
        117: "```",
        118: "<!-- CODESCAN_MAP_END -->",
    }

    # Test 2a: Direct `parse_bundle_map_markdown` on raw corrupted markdown (second line of defense via `repair_ocr_json_text`)
    direct_parsed = parse_bundle_map_markdown(corrupted_lines, map_file_name="DIXUI_impact_map.md")
    assert direct_parsed["success"] is True
    assert direct_parsed["parse_mode"] == "ocr_repaired_json"
    assert len(direct_parsed["parts"]) == 1
    assert len(direct_parsed["parts"][0]["codescan_index"]) == 6

    # Test 2b: After `cross_validate_map_lines_before_parse`, raw JSON parses STRICTLY with zero errors AND exact names/paths/bounds!
    validated = cross_validate_map_lines_before_parse(corrupted_lines)
    assert validated[26].strip() == '"name": "EmailConsentModal.test.tsx",'
    assert validated[30].strip() == '"#": 1,'
    assert validated[42].strip() == '"name": "SummaryPage.stories.tsx",'
    assert validated[46].strip() == '"#": 2,'
    assert validated[63].strip() == '"path": "DIXUI/src/components/molecules/DynamicExpositionInputWrapper/DynamicExpositionInputWrapper.stories.tsx",'
    assert validated[79].strip() == '"path": "DIXUI/src/components/organisms/DynamicFormSimple/custom-handlers/addressVerificationHandler.ts",'
    assert validated[90].strip() == '"path": "DIXUI/src/components/organisms/DynamicFormSimple/custom-handlers/naicReplacementTypeHandler.test.ts",'
    assert validated[103].strip() == '"endLine": 9999,'

    strict_parsed = parse_bundle_map_markdown(validated, map_file_name="DIXUI_impact_map.md")
    assert strict_parsed["success"] is True
    assert strict_parsed["parse_mode"] == "strict_json"
    assert len(strict_parsed["parts"][0]["codescan_index"]) == 6


def test_dixui_real_frames_wrap_punctuation_and_monospace_width_accuracy():
    """
    Runs `scan_map_frame_fast` directly against the real on-disk `DIXUI_impact_map.md`
    screenshots that previously produced syntax & CTC glitches and verifies 100% exact OCR.
    """
    from services.map_ocr_engine import scan_map_frame_fast

    frames_dir = Path(SERVER_DIR) / "storage" / "frames"
    expectations = [
        ("p0_map_dixui_impact_map_md_pg2.png", 31, '"partFileBytes": 344489,'),
        ("p0_map_dixui_impact_map_md_pg20.png", 430, '"path": "DIXUI/src/components/atoms/AgentApprovalModal/__TEST__/AgentApprovalModal.test.tsx",'),
        ("p0_map_dixui_impact_map_md_pg45.png", 955, '"name": "EmailConsentModal.test.tsx",'),
        ("p0_map_dixui_impact_map_md_pg45.png", 971, '"name": "ExternalFooter.test.tsx",'),
        ("p0_map_dixui_impact_map_md_pg68.png", 1455, '"name": "ccInsuranceWithAPLAppResponse.json",'),
        ("p0_map_dixui_impact_map_md_pg69.png", 1487, '"path": "DIXUI/src/components/molecules/DynamicExpositionInputWrapper/DynamicExpositionInputWrapper.stories.tsx",'),
        ("p0_map_dixui_impact_map_md_pg94.png", 2023, '"endLine": 9999,'),
        ("p0_map_dixui_impact_map_md_pg103.png", 2211, '"path": "DIXUI/src/components/organisms/DynamicFormSimple/custom-handlers/addressVerificationHandler.ts",'),
        ("p0_map_dixui_impact_map_md_pg106.png", 2282, '"path": "DIXUI/src/components/organisms/DynamicFormSimple/custom-handlers/__TEST__/naicReplacementTypeHandler.test.ts",'),
        ("p0_map_dixui_impact_map_md_pg110.png", 2346, '"#": 111,'),
        ("p0_map_dixui_impact_map_md_pg151.png", 3228, '"name": "SummaryPage.stories.tsx",'),
        ("p0_map_dixui_impact_map_md_pg228.png", 4895, '"#": 31,'),
    ]
    available = [(fn, ln, exp) for (fn, ln, exp) in expectations if (frames_dir / fn).exists()]
    if not available:
        pytest.skip("Real DIXUI captured frames not present on disk")

    cache_by_fn = {}
    for fn, target_ln, expected_stripped in available:
        if fn not in cache_by_fn:
            cache_by_fn[fn] = scan_map_frame_fast(frames_dir / fn)
        rows_by_ln = {int(r["line_number"]): r["text"].strip() for r in cache_by_fn[fn].get("logical_rows", [])}
        assert target_ln in rows_by_ln, f"{fn} missing line {target_ln}"
        assert rows_by_ln[target_ln] == expected_stripped, (
            f"{fn} L{target_ln}: got {rows_by_ln[target_ln]!r}, expected {expected_stripped!r}"
        )


def test_hydrate_bundle_parts_in_sqlite_creates_missing_parts_and_preserves_active(tmp_path, monkeypatch):
    """
    Verifies `hydrate_bundle_parts_in_sqlite` creates missing SQLite part rows (e.g. when
    an earlier partial parse only created Parts 1, 2, 5 out of 8), hydrates `codescan_index`,
    `directory_structure`, `p0_verification`, and header metrics on ALL parts, and preserves
    the user's active project selection.
    """
    import db
    from services.bundle_map_parser import parse_bundle_map_markdown
    from services.map_ocr_engine import hydrate_bundle_parts_in_sqlite

    tmp_db = tmp_path / "hydrate_test.db"
    monkeypatch.setattr(db, "DB_PATH", tmp_db)
    db.init_db()

    # Seed only Part 1 and Part 2 (missing Part 3!)
    p1 = db.create_project(
        name="Alpha_part1",
        bundle_id="bundle_alpha",
        bundle_name="Alpha",
        part_number=1,
        total_parts=3,
        part_file_name="Alpha_part1.md",
    )
    db.create_project(
        name="Alpha_part2",
        bundle_id="bundle_alpha",
        bundle_name="Alpha",
        part_number=2,
        total_parts=3,
        part_file_name="Alpha_part2.md",
    )
    db.activate_project(p1["id"])

    map_schema = {
        "schemaVersion": "1.0",
        "projectName": "Alpha",
        "generatedBy": "Analyzer",
        "generatedAt": "2026-12-17T00:00:00Z",
        "totalParts": 3,
        "totalProjectFiles": 3,
        "totalSize": "3.0 KB",
        "totalSizeBytes": 300,
        "totalPartFileBytes": 330,
        "totalLines": 30,
        "totalChars": 300,
        "parts": [
            {
                "fileName": f"Alpha_part{i}.md",
                "part": f"{i} of 3",
                "partIndex": i,
                "totalParts": 3,
                "filesInPart": 1,
                "totalProjectFiles": 3,
                "partSize": "1.0 KB",
                "partSizeBytes": 100,
                "partFileBytes": 110,
                "partTotalLines": 10,
                "partTotalChars": 100,
                "directoryStructure": [
                    {
                        "path": "src",
                        "files": [
                            {
                                "name": f"file{i}.ts",
                                "startLine": 3,
                                "endLine": 16,
                                "code_scan_index": {
                                    "#": 1,
                                    "path": f"Alpha/src/file{i}.ts",
                                    "lines": 10,
                                    "bytes": 100,
                                },
                            }
                        ],
                    }
                ],
            }
            for i in (1, 2, 3)
        ],
    }
    md_text = f"<!-- CODESCAN_MAP_START -->\n```json\n{json.dumps(map_schema, indent=2)}\n```\n<!-- CODESCAN_MAP_END -->"
    parsed = parse_bundle_map_markdown(md_text, map_file_name="Alpha_map.md")
    assert parsed["success"] is True and len(parsed["parts"]) == 3

    hyd = hydrate_bundle_parts_in_sqlite("bundle_alpha", "Alpha", parsed["parts"], parsed["schema"])
    assert hyd["hydrated_parts_count"] == 3
    assert hyd["created_parts_count"] == 1

    rows = sorted(db.get_bundle_projects("bundle_alpha"), key=lambda r: int(r["part_number"]))
    assert [r["part_number"] for r in rows] == [1, 2, 3]
    for idx, r in enumerate(rows, start=1):
        assert len(r["codescan_index"]) == 1
        assert r["codescan_index"][0]["short_name"] == f"file{idx}.ts"
        assert r["directory_structure"]["file_count"] == 1
        assert r["p0_verification"]["overall_status"] == "matched"
        assert r["target_total_lines"] == 18  # endLine(16) + 2

    # Active project must stay on Part 1 (not hijacked by newly created Part 3)
    assert (db.get_active_project() or {})["id"] == p1["id"]


def test_teams_pin_update_to_1213_syncs_config_resets_guard_and_allows_entry(tmp_path, monkeypatch):
    """
    Verifies that updating the Teams PIN from 2992 to 1213 in Settings:
      1. Syncs BOTH `config.DEVICE_PIN` and `config.TEAMS_PIN` and persists both to `config.json`
      2. Resets any tripped `teams_pin_lockout_guard` on `POST /api/config`
      3. Allows `PinCodeRequestedClassifier.fix()` to submit `1213` without hard-refusing it
    """
    import config
    from fastapi.testclient import TestClient
    import main as app_main
    from classifiers.base import ClassifierContext
    from classifiers.editor_classifiers import PinCodeRequestedClassifier
    from services import adb_service as adb

    tmp_cfg = tmp_path / "config.json"
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_cfg)
    monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(config, "DEVICE_PIN", "2992")
    monkeypatch.setattr(config, "TEAMS_PIN", "2992")
    monkeypatch.setattr(config, "PHONE_UNLOCK_PIN", "1213")

    # Trip lockout guard as if 2992 was rejected with wrongpin
    adb._trip_teams_pin_lockout_guard("Teams PIN 2992 rejected (wrongpin)", outcome="failed_pin_rejected")
    assert adb.get_teams_pin_lockout_guard()["locked"] is True

    client = TestClient(app_main.app)
    resp = client.post("/api/config", json={"device_pin": "1213", "teams_pin": "1213"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["device_pin"] == "1213"
    assert body["teams_pin"] == "1213"
    assert config.DEVICE_PIN == "1213"
    assert config.TEAMS_PIN == "1213"
    persisted = json.loads(tmp_cfg.read_text(encoding="utf-8"))
    assert persisted["device_pin"] == "1213"
    assert persisted["teams_pin"] == "1213"
    assert adb.get_teams_pin_lockout_guard()["locked"] is False

    # PinCodeRequestedClassifier must now accept 1213 when configured as Teams PIN
    clf = PinCodeRequestedClassifier()
    fix_res = asyncio.run(
        clf.fix(
            ClassifierContext(
                serial="mock-pixel-8",
                metadata={"mock_pin_requested": True, "force_enter_pin": True, "pin": "1213"},
            )
        )
    )
    assert fix_res.success is True
    assert "1213" in fix_res.message









