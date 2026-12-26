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
from ocr_engine import _normalize_codescan_tags
from dag_nodes.base import DagBlackboard
from dag_nodes.file_marker_detect_node import FileMarkerDetectNode
from dag_nodes.part_metadata_scan_node import PartMetadataScanNode
from dag_nodes.markdown_tag_parser_node import (
    estimate_max_markdown_lines_for_part,
    parse_codescan_start_attributes,
    verify_codescan_file_markers_and_metrics,
)
from services import state
from services.bundle_map_parser import parse_bundle_map_markdown


def _sample_headerless_part_and_map() -> tuple[list[str], list[dict]]:
    """
    Constructs a headerless 2-file split markdown part starting directly at `### 1.`
    plus the corresponding `_map.md`-hydrated `codescan_index` entries with exact
    1-based `startLine`/`endLine`, line count, and UTF-8 byte sizes.
    """
    alpha_code = ["export const a = 1;", "export const b = 2;"]
    alpha_str = "\n".join(alpha_code)
    beta_code = ['{"ok": true,', '"n": 2}']
    beta_str = "\n".join(beta_code)

    lines: list[str] = [
        r"### 1. `C:\Projects\Demo\src\alpha.ts`",  # 1
        "",  # 2
        (
            f'<!-- CODESCAN_FILE_START path="C:\\Projects\\Demo\\src\\alpha.ts" type=".ts" '
            f'size="{len(alpha_str.encode("utf-8"))}" lines="{len(alpha_code)}" '
            f'chars="{len(alpha_str)}" startLine="3" endLine="8" -->'
        ),  # 3
        "```typescript",  # 4
        alpha_code[0],  # 5
        alpha_code[1],  # 6
        "```",  # 7
        "<!-- CODESCAN_FILE_END -->",  # 8
        "",  # 9
        "---",  # 10
        "",  # 11
        r"### 2. `C:\Projects\Demo\src\beta.json`",  # 12
        "",  # 13
        (
            f'<!-- CODESCAN_FILE_START path="C:\\Projects\\Demo\\src\\beta.json" type=".json" '
            f'size="{len(beta_str.encode("utf-8"))}" lines="{len(beta_code)}" '
            f'chars="{len(beta_str)}" startLine="14" endLine="19" -->'
        ),  # 14
        "```json",  # 15
        beta_code[0],  # 16
        beta_code[1],  # 17
        "```",  # 18
        "<!-- CODESCAN_FILE_END -->",  # 19
    ]

    map_schema = {
        "schemaVersion": "1.0",
        "projectName": "DemoBundle",
        "generatedBy": "Analyzer",
        "generatedAt": "2026-12-15T00:00:00Z",
        "totalParts": 2,
        "totalProjectFiles": 4,
        "totalSize": "1.5 KB",
        "totalSizeBytes": len(alpha_str.encode("utf-8")) + len(beta_str.encode("utf-8")),
        "totalLines": len(alpha_code) + len(beta_code),
        "totalChars": len(alpha_str) + len(beta_str),
        "parts": [
            {
                "fileName": "DemoBundle_part1.md",
                "part": "1 of 2",
                "partIndex": 1,
                "totalParts": 2,
                "filesInPart": 2,
                "totalProjectFiles": 4,
                "partSize": "1.5 KB",
                "partSizeBytes": len(alpha_str.encode("utf-8")) + len(beta_str.encode("utf-8")),
                "partTotalLines": len(alpha_code) + len(beta_code),
                "partTotalChars": len(alpha_str) + len(beta_str),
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
                                    "lines": len(alpha_code),
                                    "bytes": len(alpha_str.encode("utf-8")),
                                },
                            },
                            {
                                "name": "beta.json",
                                "startLine": 14,
                                "endLine": 19,
                                "code_scan_index": {
                                    "#": 2,
                                    "path": r"C:\Projects\Demo\src\beta.json",
                                    "lines": len(beta_code),
                                    "bytes": len(beta_str.encode("utf-8")),
                                },
                            },
                        ],
                    }
                ],
            }
        ],
    }
    parsed = parse_bundle_map_markdown(
        f"# DemoBundle (Bundle Map)\n<!-- CODESCAN_MAP_START -->\n```json\n{json.dumps(map_schema)}\n```\n<!-- CODESCAN_MAP_END -->\n",
        map_file_name="DemoBundle_map.md",
    )
    assert parsed["success"] is True
    return lines, parsed["parts"][0]["codescan_index"]


def test_parse_map_index_and_start_attributes_clean_and_ocr_noisy():
    # Normalize OCR-corrupted MAP and FILE start tags (including startLine / endLine)
    assert _normalize_codescan_tags("<!==CODESCAN_MAP_END") == "<!-- CODESCAN_MAP_END -->"
    assert _normalize_codescan_tags("<!-- C0DESCAN_MAP_START ---") == "<!-- CODESCAN_MAP_START -->"

    raw_start = (
        '<!-- CODESCAN_FILE_START path="C:\\Projects\\Analyzer\\.vscode\\launch.json" '
        'type=".json" size="4170" lines="148" chars="4168" startLine="88" endLine="239" -->'
    )
    norm_start = _normalize_codescan_tags(raw_start)
    assert 'startLine="88"' in norm_start
    assert 'endLine="239"' in norm_start

    attrs = parse_codescan_start_attributes(raw_start)
    assert attrs["type"] == ".json"
    assert attrs["size"] == 4170
    assert attrs["lines"] == 148
    assert attrs["chars"] == 4168
    assert attrs["start_line"] == 88
    assert attrs["end_line"] == 239
    assert attrs["has_all_attributes"] is True

    # Upper-bound heuristic still keeps real part spans while guarding against cross-part runaway
    p1_bound = estimate_max_markdown_lines_for_part(declared_lines=223, files_in_part=7)
    assert p1_bound >= 321
    assert p1_bound < 435


def test_vfs_verification_pending_matched_and_mismatch():
    full_lines, map_index = _sample_headerless_part_and_map()

    # 1. Partial scan: before any file completes -> both pending (grey)
    res_pending = verify_codescan_file_markers_and_metrics(
        full_lines[:2],
        preemptive_codescan_index=map_index,
        self_heal=False,
        recover_wrapped_from_png=False,
    )
    idx_pending = res_pending["codescan_index"]
    assert len(idx_pending) == 2
    assert [e["verification_status"] for e in idx_pending] == ["pending", "pending"]
    assert res_pending["codescan_index_summary"] == {
        "total": 2,
        "matched": 0,
        "mismatch": 0,
        "pending": 2,
        "skipped": 0,
        "has_index": True,
    }

    # 2. After File #1 completes OCR (lines 1..8), File #1 is matched (green), File #2 still pending (grey)
    res_half = verify_codescan_file_markers_and_metrics(
        full_lines[:8],
        preemptive_codescan_index=map_index,
        self_heal=False,
        recover_wrapped_from_png=False,
    )
    idx_half = res_half["codescan_index"]
    assert idx_half[0]["verification_status"] == "matched"
    assert idx_half[0]["type"] == ".ts"
    assert idx_half[0]["chars"] == len("export const a = 1;\nexport const b = 2;")
    assert idx_half[1]["verification_status"] == "pending"

    # 3. Full clean headerless markdown -> both matched (green)
    res_full = verify_codescan_file_markers_and_metrics(
        full_lines,
        preemptive_codescan_index=map_index,
        self_heal=False,
        recover_wrapped_from_png=False,
        is_part_complete=True,
    )
    assert [e["verification_status"] for e in res_full["codescan_index"]] == ["matched", "matched"]
    assert res_full["codescan_index_summary"]["matched"] == 2
    assert res_full["codescan_index_summary"]["mismatch"] == 0

    # 4. Corrupt 1 character inside File #2 -> File #1 stays matched (green), File #2 becomes mismatch (red)!
    corrupted = list(full_lines)
    corrupted[16] = '"n": 2222}'  # breaks both chars and size!
    res_bad = verify_codescan_file_markers_and_metrics(
        corrupted,
        preemptive_codescan_index=map_index,
        self_heal=False,
        recover_wrapped_from_png=False,
        is_part_complete=True,
    )
    idx_bad = res_bad["codescan_index"]
    assert idx_bad[0]["verification_status"] == "matched"
    assert idx_bad[1]["verification_status"] == "mismatch"
    assert idx_bad[1]["attribute_checks"]["chars"]["matched"] is False
    assert idx_bad[1]["attribute_checks"]["size"]["matched"] is False
    assert len(idx_bad[1]["mismatch_reasons"]) >= 1


def test_db_persistence_and_p2_file_marker_live_verification(tmp_path, monkeypatch):
    # Isolate SQLite DB in tmp_path so user's live DB is untouched
    test_db_path = tmp_path / "test_codescan.db"
    monkeypatch.setattr(db, "DB_PATH", test_db_path)
    db.init_db()

    proj = db.create_project("DemoBundle_part1.md", "Part 1 test", target_total_lines=19)
    pid = proj["id"]
    db.update_project_bundle_metadata(
        pid,
        bundle_id="bundle_demobundle",
        bundle_name="DemoBundle",
        part_number=1,
        total_parts=2,
        part_file_name="DemoBundle_part1.md",
    )

    full_lines, preemptive_idx = _sample_headerless_part_and_map()
    updated_proj = db.update_project_part_header_details(
        pid,
        {
            "files_in_part": 2,
            "declared_lines": 19,
            "part_size_kb": 1.5,
            "declared_chars": 700,
            "codescan_index": preemptive_idx,
        },
    )
    assert updated_proj is not None
    assert len(updated_proj["codescan_index"]) == 2
    assert updated_proj["codescan_index_summary"]["pending"] == 2

    # Simulate P2 capture loop populating state.document_lines through end of File #1 (Line 8)
    orig_doc_lines = dict(state.document_lines)
    orig_mp = dict(state.multipart_bundle_state)
    orig_tel = dict(state.latest_telemetry)
    orig_dag_nodes = dict(state.dag_state.get("nodes", {}))

    try:
        state.document_lines._suppress_tracking = True
        state.document_lines.clear()
        for ln_i, txt in enumerate(full_lines[:8], start=1):
            state.document_lines[ln_i] = txt
        state.document_lines._suppress_tracking = False

        state.multipart_bundle_state["predetermined_parts"] = [
            {
                "part_number": 1,
                "file_name": "DemoBundle_part1.md",
                "codescan_index": list(preemptive_idx),
            }
        ]

        node = FileMarkerDetectNode()
        bb = DagBlackboard(
            project_id=pid,
            top_line=1,
            bottom_line=8,
            page_index=1,
            frame_id="frame_001",
            payload={
                "top_line": 1,
                "bottom_line": 8,
                "lines": [{"line_number": i, "text": full_lines[i - 1]} for i in range(1, 9)],
            },
        )
        broadcasts = []

        async def _fake_broadcast(msg):
            broadcasts.append(msg)

        with patch.object(state.ws_manager, "broadcast", side_effect=_fake_broadcast):
            res = asyncio.run(node.execute_core(bb))

        assert res.status == "success"
        # File #1 should now be verified as 'matched' (green), File #2 still 'pending' (grey)!
        reloaded = db.get_project(pid)
        assert reloaded["codescan_index"][0]["verification_status"] == "matched"
        assert reloaded["codescan_index"][0]["type"] == ".ts"
        assert reloaded["codescan_index"][0]["chars"] == 39
        assert reloaded["codescan_index"][1]["verification_status"] == "pending"
        assert any(b.get("type") == "codescan_index_updated" for b in broadcasts)
    finally:
        state.document_lines._suppress_tracking = True
        state.document_lines.clear()
        state.document_lines.update(orig_doc_lines)
        state.document_lines._suppress_tracking = False
        state.multipart_bundle_state.clear()
        state.multipart_bundle_state.update(orig_mp)
        state.latest_telemetry.clear()
        state.latest_telemetry.update(orig_tel)
        state.dag_state["nodes"] = orig_dag_nodes


def test_p0_part_metadata_scan_preemptively_persists_codescan_index(tmp_path, monkeypatch):
    from services import bundle_timing_telemetry as btt
    monkeypatch.setattr(btt, "TIMELINES_DIR", tmp_path / "bundle_scan_timelines")
    monkeypatch.setattr(btt, "TIMING_LOG_FILE", tmp_path / "logs" / "bundle_timing.log")
    monkeypatch.setattr(btt, "_TIMELINES_CACHE", {})
    monkeypatch.setattr(btt, "_LAST_ACTIVE_BUNDLE_ID", "")

    test_db_path = tmp_path / "test_p0_index.db"
    monkeypatch.setattr(db, "DB_PATH", test_db_path)
    db.init_db()

    map_schema = {
        "schemaVersion": "1.0",
        "projectName": "DemoBundle",
        "generatedBy": "Analyzer",
        "generatedAt": "2026-12-15T00:00:00Z",
        "totalParts": 2,
        "totalProjectFiles": 3,
        "totalSize": "2.0 KB",
        "totalSizeBytes": 2048,
        "totalLines": 6,
        "totalChars": 120,
        "parts": [
            {
                "fileName": "DemoBundle_part1.md",
                "part": "1 of 2",
                "partIndex": 1,
                "totalParts": 2,
                "filesInPart": 2,
                "totalProjectFiles": 3,
                "partSize": "1.5 KB",
                "partSizeBytes": 1536,
                "partTotalLines": 4,
                "partTotalChars": 75,
                "directoryStructure": [
                    {
                        "path": "src",
                        "files": [
                            {"name": "alpha.ts", "startLine": 3, "endLine": 8, "code_scan_index": {"#": 1, "path": r"C:\Projects\Demo\src\alpha.ts", "lines": 2, "bytes": 39}},
                            {"name": "beta.json", "startLine": 14, "endLine": 19, "code_scan_index": {"#": 2, "path": r"C:\Projects\Demo\src\beta.json", "lines": 2, "bytes": 20}},
                        ],
                    }
                ],
            },
            {
                "fileName": "DemoBundle_part2.md",
                "part": "2 of 2",
                "partIndex": 2,
                "totalParts": 2,
                "filesInPart": 1,
                "totalProjectFiles": 3,
                "partSize": "0.5 KB",
                "partSizeBytes": 512,
                "partTotalLines": 2,
                "partTotalChars": 45,
                "directoryStructure": [
                    {
                        "path": "src",
                        "files": [
                            {"name": "gamma.ts", "startLine": 3, "endLine": 8, "code_scan_index": {"#": 1, "path": r"C:\Projects\Demo\src\gamma.ts", "lines": 2, "bytes": 45}},
                        ],
                    }
                ],
            },
        ],
    }

    orig_mp = dict(state.multipart_bundle_state)
    orig_dag_nodes = dict(state.dag_state.get("nodes", {}))

    try:
        state.multipart_bundle_state.update({
            "is_multipart": True,
            "bundle_id": "bundle_demobundle",
            "base_prefix": "DemoBundle",
            "current_part": 1,
            "total_parts": 2,
            "predetermined_parts": [
                {"part_number": 1, "file_name": "DemoBundle_part1.md"},
                {"part_number": 2, "file_name": "DemoBundle_part2.md"},
            ],
        })

        pms = PartMetadataScanNode()
        bb = DagBlackboard(
            active_serial="mock-device",
            payload={
                "force_rescan_verified": True,
                "reopen_target_part": False,
                "map_file_name": "DemoBundle_map.md",
                "map_schema": map_schema,
            },
        )
        with patch.object(state.ws_manager, "broadcast", new=AsyncMock()):
            res = asyncio.run(pms.execute_core(bb))

        assert res.status == "success"
        # Verify Part 1 has preemptive codescan_index persisted in BOTH multipart_bundle_state AND SQLite!
        p1_mp = next(p for p in state.multipart_bundle_state["predetermined_parts"] if p["part_number"] == 1)
        assert len(p1_mp["codescan_index"]) == 2
        assert p1_mp["codescan_index"][0]["short_name"] == "alpha.ts"
        assert p1_mp["codescan_index"][1]["short_name"] == "beta.json"

        all_projs = db.get_projects()
        p1_db = next(p for p in all_projs if int(p.get("part_number") or 0) == 1)
        assert len(p1_db["codescan_index"]) == 2
        assert p1_db["codescan_index_summary"]["pending"] == 2
    finally:
        state.multipart_bundle_state.clear()
        state.multipart_bundle_state.update(orig_mp)
        state.dag_state["nodes"] = orig_dag_nodes


def test_map_hydration_replaces_stale_index_and_protects_on_open_failure(tmp_path, monkeypatch):
    """
    Verifies:
    1. If `_map.md` fails to open, `PartMetadataScanNode` returns error and never corrupts SQLite.
    2. When `_map.md` hydration succeeds, `merge=False` cleanly replaces stale cross-part entries in SQLite.
    """
    from services import bundle_timing_telemetry as btt

    monkeypatch.setattr(btt, "TIMELINES_DIR", tmp_path / "bundle_scan_timelines")
    monkeypatch.setattr(btt, "TIMING_LOG_FILE", tmp_path / "logs" / "bundle_timing.log")
    monkeypatch.setattr(btt, "_TIMELINES_CACHE", {})
    monkeypatch.setattr(btt, "_LAST_ACTIVE_BUNDLE_ID", "")

    test_db_path = tmp_path / "test_identity_gate.db"
    monkeypatch.setattr(db, "DB_PATH", test_db_path)
    db.init_db()

    proj = db.create_project("DIXUI_impact_typescript-frontend_part1", "DIXUI part 1", target_total_lines=223)
    pid = proj["id"]
    db.update_project_bundle_metadata(
        pid,
        bundle_id="bundle_dixui",
        bundle_name="DIXUI_impact_typescript-frontend",
        part_number=1,
        total_parts=13,
        part_file_name="DIXUI_impact_typescript-frontend_part1.md",
    )
    stale_part3_entry = [
        {
            "file_number": 119,
            "path": "DIXUI\\src\\services\\ProductService.ts",
            "normalized_path": "DIXUI/src/services/ProductService.ts",
            "short_name": "ProductService.ts",
            "start_line": 1030,
            "end_line": 1065,
            "lines": 32,
            "size": 1151,
            "verification_status": "pending",
        }
    ]
    db.update_project_codescan_index(pid, stale_part3_entry, merge=False)

    orig_mp = dict(state.multipart_bundle_state)
    orig_dag_nodes = dict(state.dag_state.get("nodes", {}))
    try:
        state.multipart_bundle_state.update({
            "is_multipart": True,
            "bundle_id": "bundle_dixui",
            "base_prefix": "DIXUI_impact_typescript-frontend",
            "current_part": 1,
            "total_parts": 1,
            "predetermined_parts": [
                {"part_number": 1, "file_name": "DIXUI_impact_typescript-frontend_part1.md"},
            ],
        })

        async def _failed_open_map(**kwargs):
            return {"status": "not_found", "success": False, "message": "Map not found", "actions": []}

        pms = PartMetadataScanNode()
        bb_wrong = DagBlackboard(
            active_serial="REAL-SERIAL-123",
            display_id=2,
            payload={"force_run": True, "force_rescan_verified": True, "reopen_target_part": False},
        )
        with patch("services.ui_automator_service.open_bundle_map_file_in_teams", side_effect=_failed_open_map), \
             patch("services.ui_automator_service.inspect_bundle_map_with_retry", new=AsyncMock(side_effect=AssertionError("Must not scan unopened map!"))), \
             patch.object(state.ws_manager, "broadcast", new=AsyncMock()):
            res_err = asyncio.run(pms.execute_core(bb_wrong))

        assert res_err.status == "error"
        assert res_err.data["verified_parts_count"] == 0

        clean_map_schema = {
            "schemaVersion": "1.0",
            "projectName": "DIXUI_impact_typescript-frontend",
            "generatedBy": "Analyzer",
            "generatedAt": "2026-12-15T00:00:00Z",
            "totalParts": 1,
            "totalProjectFiles": 2,
            "totalSize": "0.5 KB",
            "totalSizeBytes": 470,
            "totalLines": 13,
            "totalChars": 470,
            "parts": [
                {
                    "fileName": "DIXUI_impact_typescript-frontend_part1.md",
                    "part": "1 of 1",
                    "partIndex": 1,
                    "totalParts": 1,
                    "filesInPart": 2,
                    "totalProjectFiles": 2,
                    "partSize": "0.5 KB",
                    "partSizeBytes": 470,
                    "partTotalLines": 13,
                    "partTotalChars": 470,
                    "directoryStructure": [
                        {
                            "path": "DIXUI",
                            "files": [
                                {"name": "fonts.d.ts", "startLine": 3, "endLine": 12, "code_scan_index": {"#": 1, "path": r"DIXUI\.storybook\fonts.d.ts", "lines": 6, "bytes": 190}},
                                {"name": "web.config", "startLine": 18, "endLine": 28, "code_scan_index": {"#": 2, "path": r"DIXUI\public\no-cache\web.config", "lines": 7, "bytes": 280}},
                            ],
                        }
                    ],
                }
            ],
        }

        bb_good = DagBlackboard(
            active_serial="mock-device",
            display_id=2,
            payload={
                "force_run": True,
                "force_rescan_verified": True,
                "reopen_target_part": False,
                "map_file_name": "DIXUI_impact_typescript-frontend_map.md",
                "map_schema": clean_map_schema,
            },
        )
        with patch.object(state.ws_manager, "broadcast", new=AsyncMock()):
            res_good = asyncio.run(pms.execute_core(bb_good))

        assert res_good.status == "success"
        reloaded_p1 = db.get_project(pid)
        short_names = [e["short_name"] for e in reloaded_p1["codescan_index"]]
        assert short_names == ["fonts.d.ts", "web.config"]
        assert "ProductService.ts" not in short_names
    finally:
        state.multipart_bundle_state.clear()
        state.multipart_bundle_state.update(orig_mp)
        state.dag_state["nodes"] = orig_dag_nodes


def test_load_persisted_state_isolates_codescan_index_across_project_switches(tmp_path, monkeypatch):
    """
    Switching active projects via `state.load_persisted_state()` must clear stale
    `codescan_index` / `codescan_index_summary` and stamp `codescan_index_project_id`
    so one part's files can never bleed into another part in telemetry or the sidebar.
    """
    test_db_path = tmp_path / "test_state_isolation.db"
    monkeypatch.setattr(db, "DB_PATH", test_db_path)
    db.init_db()

    p1 = db.create_project("DIXUI_part1.md", "Part 1", target_total_lines=223)
    p2 = db.create_project("DIXUI_part2.md", "Part 2", target_total_lines=500)
    p3 = db.create_project("DIXUI_part3.md", "Part 3", target_total_lines=8987)

    db.update_project_codescan_index(
        p1["id"],
        [{"file_number": 1, "short_name": "fonts.d.ts", "path": "DIXUI/.storybook/fonts.d.ts", "start_line": 41, "end_line": 50, "lines": 6, "size": 190}],
        merge=False,
    )
    db.update_project_codescan_index(
        p3["id"],
        [{"file_number": 19, "short_name": "ProductService.ts", "path": "DIXUI/src/services/ProductService.ts", "start_line": 1030, "end_line": 1065, "lines": 32, "size": 1151}],
        merge=False,
    )

    orig_tel = dict(state.latest_telemetry)
    orig_orch = dict(state.orchestration_state)
    orig_doc = dict(state.document_lines)
    orig_frames = dict(state.captured_frames)
    orig_mp = dict(state.multipart_bundle_state)
    try:
        db.activate_project(p3["id"])
        state.load_persisted_state()
        assert state.latest_telemetry["codescan_index_project_id"] == p3["id"]
        assert [e["short_name"] for e in state.latest_telemetry["codescan_index"]] == ["ProductService.ts"]

        # Switch to Part 2 (which has NO codescan_index yet) -> must clear Part 3's index completely!
        db.activate_project(p2["id"])
        state.load_persisted_state()
        assert state.latest_telemetry["codescan_index_project_id"] == p2["id"]
        assert state.latest_telemetry["codescan_index"] == []
        assert state.orchestration_state["codescan_index"] == []

        # Switch to Part 1 -> must show ONLY Part 1's index!
        db.activate_project(p1["id"])
        state.load_persisted_state()
        assert state.latest_telemetry["codescan_index_project_id"] == p1["id"]
        assert [e["short_name"] for e in state.latest_telemetry["codescan_index"]] == ["fonts.d.ts"]
    finally:
        state.latest_telemetry.clear()
        state.latest_telemetry.update(orig_tel)
        state.orchestration_state.clear()
        state.orchestration_state.update(orig_orch)
        state.document_lines._suppress_tracking = True
        state.document_lines.clear()
        state.document_lines.update(orig_doc)
        state.document_lines._suppress_tracking = False
        state.captured_frames.clear()
        state.captured_frames.update(orig_frames)
        state.multipart_bundle_state.clear()
        state.multipart_bundle_state.update(orig_mp)
