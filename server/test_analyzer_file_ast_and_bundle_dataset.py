import sys
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

SERVER_DIR = Path(__file__).resolve().parent
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

from main import app  # noqa: E402
from services import state  # noqa: E402


def _make_sample_workspace(project_id: str) -> dict:
    return {
        "project_id": project_id,
        "vfs_files": [
            {
                "index": 1,
                "path": "DIXUI/src/components/atoms/ChasePaymentModal/types.ts",
                "normalized_path": "DIXUI/src/components/atoms/ChasePaymentModal/types.ts",
                "ext": ".ts",
                "expected_size": 120,
                "actual_size": 120,
                "size_matches": True,
                "expected_lines": 5,
                "actual_lines": 5,
                "lines_matches": True,
                "expected_chars": 120,
                "actual_chars": 120,
                "chars_matches": True,
                "markers_paired": True,
                "all_metrics_match": True,
                "content": "export interface Payment {\n  id: string;\n  amount: number;\n  bad: ;;\n}\n",
                "raw_content": "export interface Payment {\n  id: string;\n  amount: numbr;\n  bad: ;;\n}\n",
                "tag_start_md_line": 10,
                "start_md_line": 11,
                "end_md_line": 17,
                "part_number": 1,
                "total_parts": 2,
                "source_frame_ids": ["frame_00001_00024.png"],
                "tag_status": "valid",
                "pre_compile_fixes_count": 1,
            },
            {
                "index": 2,
                "path": "DIXUI/src/components/atoms/ChasePaymentModal/utils.tsx",
                "normalized_path": "DIXUI/src/components/atoms/ChasePaymentModal/utils.tsx",
                "ext": ".tsx",
                "expected_size": 5271,
                "actual_size": 5234,
                "size_matches": False,
                "expected_lines": 137,
                "actual_lines": 135,
                "lines_matches": False,
                "expected_chars": 5271,
                "actual_chars": 5234,
                "chars_matches": False,
                "markers_paired": True,
                "all_metrics_match": False,
                "content": "export const fmt = (v: number) => `${v}`;\n",
                "raw_content": "export const fmt = (v: number) => `${v}`;\n",
                "tag_start_md_line": 20,
                "start_md_line": 21,
                "end_md_line": 157,
                "part_number": 1,
                "total_parts": 2,
                "source_frame_ids": ["frame_00025_00048.png", "frame_00049_00072.png"],
                "tag_status": "valid",
                "mismatch_reasons": ["size mismatch (5234B vs 5271B)"],
            },
        ],
        "compilation_summary": {
            "total_files": 2,
            "compilable_files": 0,
            "diagnostics": [
                {
                    "file": "DIXUI/src/components/atoms/ChasePaymentModal/types.ts",
                    "normalized_path": "DIXUI/src/components/atoms/ChasePaymentModal/types.ts",
                    "line": 4,
                    "column": 8,
                    "code": 1110,
                    "category": "error",
                    "message": "Type expected.",
                    "global_md_line": 15,
                    "frame_id": "frame_00001_00024.png",
                },
                {
                    "file": "DIXUI/src/components/atoms/ChasePaymentModal/utils.tsx",
                    "normalized_path": "DIXUI/src/components/atoms/ChasePaymentModal/utils.tsx",
                    "line": 99,
                    "column": 12,
                    "code": 1005,
                    "category": "error",
                    "message": "';' expected.",
                    "global_md_line": 120,
                    "frame_id": "frame_00049_00072.png",
                },
                {
                    "file": "DIXUI/src/components/atoms/ChasePaymentModal/utils.tsx",
                    "normalized_path": "DIXUI/src/components/atoms/ChasePaymentModal/utils.tsx",
                    "line": 101,
                    "column": 5,
                    "code": 2304,
                    "category": "error",
                    "message": "Cannot find name 'brokenToken'.",
                    "global_md_line": 122,
                    "frame_id": "frame_00049_00072.png",
                },
            ],
            "syntactic_diagnostics": [
                {
                    "file": "DIXUI/src/components/atoms/ChasePaymentModal/types.ts",
                    "normalized_path": "DIXUI/src/components/atoms/ChasePaymentModal/types.ts",
                    "line": 4,
                    "column": 8,
                    "code": 1110,
                    "category": "error",
                    "message": "Type expected.",
                    "global_md_line": 15,
                },
            ],
            "semantic_diagnostics": [],
        },
        "hierarchical_line_map": {},
        "diff_files": [],
    }


def test_file_ast_strictly_isolates_selected_file_and_exposes_diff_and_parsed100():
    pid = "test_proj_file_ast_isolation"
    prev_ws = dict(getattr(state, "analyzer_workspaces", {}) or {})
    try:
        if not hasattr(state, "analyzer_workspaces") or state.analyzer_workspaces is None:
            state.analyzer_workspaces = {}
        state.analyzer_workspaces[pid] = _make_sample_workspace(pid)

        client = TestClient(app)

        # 1. Request isolated AST for types.ts (100% parsed, 1 AST error, has raw vs healed diff)
        r1 = client.get(
            f"/api/analyzer/workspace/{pid}/file-ast",
            params={"file_path": "DIXUI/src/components/atoms/ChasePaymentModal/types.ts"},
        )
        assert r1.status_code == 200, r1.text
        d1 = r1.json()
        assert d1["file_path"] == "DIXUI/src/components/atoms/ChasePaymentModal/types.ts"
        assert d1["parsed_100pct"] is True
        assert d1["has_diff"] is True
        assert "numbr" in d1["raw_content"]
        assert "number" in d1["content"]
        assert d1["ast_error_count"] == 1
        assert len(d1["diagnostics"]) == 1
        assert d1["diagnostics"][0]["code"] == 1110
        assert all("types.ts" in diag["file"] for diag in d1["diagnostics"])

        # 2. Request isolated AST for utils.tsx (partial parse, 2 AST errors, NOT types.ts's error)
        r2 = client.get(
            f"/api/analyzer/workspace/{pid}/file-ast",
            params={"file_path": "DIXUI/src/components/atoms/ChasePaymentModal/utils.tsx"},
        )
        assert r2.status_code == 200, r2.text
        d2 = r2.json()
        assert d2["parsed_100pct"] is False
        assert d2["ast_error_count"] == 2
        assert "size" in d2["variance_kinds"]
        assert "lines" in d2["variance_kinds"]
        assert "ast" in d2["variance_kinds"]
        assert all("utils.tsx" in diag["file"] for diag in d2["diagnostics"])
    finally:
        state.analyzer_workspaces = prev_ws


def test_bundle_dataset_merges_parts_hydration_attributes_and_ast_counts():
    pid = "test_proj_bundle_dataset_p1"
    prev_ws = dict(getattr(state, "analyzer_workspaces", {}) or {})
    fake_projects = [
        {
            "id": pid,
            "name": "DIXUI_impact_part1",
            "bundle_id": "bundle_synthetic_unit_test",
            "bundle_name": "SyntheticBundle_UnitTest",
            "part_number": 1,
            "total_parts": 2,
            "part_file_name": "DIXUI_impact_part1.md",
            "frame_count": 3,
            "codescan_index": [
                {
                    "file_number": 1,
                    "path": "DIXUI/src/components/atoms/ChasePaymentModal/types.ts",
                    "short_name": "types.ts",
                    "type": ".ts",
                    "lines": 5,
                    "size": 120,
                    "chars": 120,
                    "scanned": True,
                },
                {
                    "file_number": 2,
                    "path": "DIXUI/src/components/atoms/ChasePaymentModal/utils.tsx",
                    "short_name": "utils.tsx",
                    "type": ".tsx",
                    "lines": 137,
                    "size": 5271,
                    "chars": 5271,
                    "scanned": True,
                },
            ],
        },
        {
            "id": "test_proj_bundle_dataset_p2",
            "name": "DIXUI_impact_part2",
            "bundle_id": "bundle_synthetic_unit_test",
            "bundle_name": "SyntheticBundle_UnitTest",
            "part_number": 2,
            "total_parts": 2,
            "part_file_name": "DIXUI_impact_part2.md",
            "frame_count": 1,
            "codescan_index": [
                {
                    "file_number": 3,
                    "path": "DIXUI/pipelines/buildAndRelease.yml",
                    "short_name": "buildAndRelease.yml",
                    "type": ".yml",
                    "lines": 33,
                    "size": 1100,
                    "chars": 1100,
                    "scanned": False,
                    "source_frame_ids": ["frame_p2_00001_00024.png"],
                },
            ],
        },
    ]

    try:
        if not hasattr(state, "analyzer_workspaces") or state.analyzer_workspaces is None:
            state.analyzer_workspaces = {}
        state.analyzer_workspaces[pid] = _make_sample_workspace(pid)

        with patch("routers.analyzer_sandbox.db.get_projects", return_value=fake_projects):
            client = TestClient(app)
            r = client.get(f"/api/analyzer/workspace/{pid}/bundle-dataset")
            assert r.status_code == 200, r.text
            payload = r.json()

        assert payload["bundle_name"] == "SyntheticBundle_UnitTest"
        assert payload["total_parts"] == 2
        assert len(payload["parts"]) == 2
        assert payload["total_rows"] == 3

        by_name = {row["short_name"]: row for row in payload["rows"]}
        assert by_name["types.ts"]["parsed_100pct"] is True
        assert by_name["types.ts"]["ast_error_count"] == 1
        assert by_name["types.ts"]["dir_path"] == "DIXUI/src/components/atoms/ChasePaymentModal"
        assert by_name["types.ts"]["ext"] == ".ts"

        assert by_name["utils.tsx"]["parsed_100pct"] is False
        assert by_name["utils.tsx"]["size_delta"] == -37
        assert by_name["utils.tsx"]["lines_delta"] == -2
        assert by_name["utils.tsx"]["images_count"] == 2
        assert by_name["utils.tsx"]["ast_error_count"] == 2
        assert by_name["utils.tsx"]["status"] == "failure"

        # Part 2 file has images captured but not OCR-parsed yet -> status "images"
        assert by_name["buildAndRelease.yml"]["part_number"] == 2
        assert by_name["buildAndRelease.yml"]["has_images"] is True
        assert by_name["buildAndRelease.yml"]["ocr_parsed"] is False
        assert by_name["buildAndRelease.yml"]["status"] == "images"
    finally:
        state.analyzer_workspaces = prev_ws
