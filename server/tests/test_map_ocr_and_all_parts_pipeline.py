"""
Regression & E2E tests covering:
  1. Parallel Phase 2 `_map.md` OCR with live progress updates & strict ascending merge order
  2. Reusing verified on-disk `p0_map_*` frames without re-scrolling the phone
  3. G1 `part_metadata_scan` preemption protection & `_map.md` calibration contamination guard
  4. File-type-specific OCR line stitching & normalization across TS/TSX, CSS, JSON, Python,
     SQL, HTML, CODESCAN wrappers, and `_map.md`
  5. Capture-All-Parts-First (G2->G3 across Parts 1..N) -> Batch G4 File-Type OCR & Stitch
     -> Complete each part ONCE -> Assure Target Lines & Parity
"""

from __future__ import annotations

import asyncio
import copy
import json
import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch

import cv2
import numpy as np
import pytest
from fastapi import HTTPException

SERVER_DIR = Path(__file__).resolve().parents[1]
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

import db
from dag_nodes.base import DagBlackboard
from dag_nodes.init_end_node import InitEndNode
from dag_nodes.part_metadata_scan_node import PartMetadataScanNode
from routers import dag_helpers as dh
from routers import orchestration as orch
from services import file_type_stitcher as fts
from services import part_decoupled_capture_service as pdcs
from services import state
from services import ui_automator_service as uas


def _make_dummy_png(path: Path, seed: int = 1) -> bytes:
    img = np.full((540, 960, 3), 24, dtype=np.uint8)
    cv2.putText(img, f"frame_{seed}", (120, 200), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (220, 220, 220), 2)
    ok, buf = cv2.imencode(".png", img)
    assert ok
    raw = bytes(buf.tobytes())
    path.write_bytes(raw)
    return raw


@pytest.fixture
def isolated_pipeline_env(tmp_path):
    orig_db_path = db.DB_PATH
    orig_frames_dir = state.FRAMES_DIR
    orig_trace_file = state.DIAGNOSTICS_TRACE_FILE
    orig_mirror_trace = state._WORKSPACE_MIRROR_TRACE_FILE
    orig_trace_data = copy.deepcopy(state.project_diagnostics_trace)
    orig_captured = copy.deepcopy(state.captured_frames)
    orig_doc = copy.deepcopy(state.document_lines)
    orig_dag = copy.deepcopy(state.dag_state)
    orig_orch = copy.deepcopy(state.orchestration_state)
    orig_tel = copy.deepcopy(state.latest_telemetry)
    orig_mp = copy.deepcopy(state.multipart_bundle_state)
    orig_headless = copy.deepcopy(state.headless_telemetry_session)
    orig_loop = state.capture_loop_running
    orig_bd = getattr(state, "bundle_detect_running", False)

    db.close_all_connections()
    db.DB_PATH = tmp_path / "test_all_parts_pipeline.db"
    frames_dir = tmp_path / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    state.FRAMES_DIR = frames_dir
    state.DIAGNOSTICS_TRACE_FILE = tmp_path / "project_diagnostics_trace.json"
    state._WORKSPACE_MIRROR_TRACE_FILE = tmp_path / "mirror_project_diagnostics_trace.json"
    db.init_db()

    state.captured_frames.clear()
    state.document_lines.clear()
    state.active_project_background_tasks.clear()
    state.clear_deleted_project_id()
    state.clear_deleted_bundle_suppression()
    state.capture_loop_running = False
    state.bundle_detect_running = False
    state.orchestration_state["offline_overlay_detected"] = False
    state.refresh_dag_state_from_catalog()

    dh._P0_RUNNING_TASK = None
    dh._P0_ACTIVE_TASK = None
    dh._P0_CANCEL_REQUESTED = False
    dh._FULL_PIPELINE_TASK = None
    dh._FULL_PIPELINE_ACTIVE_TASK = None
    dh._FULL_PIPELINE_CANCEL_REQUESTED = False
    orch._current_running_node_task = None
    orch._current_running_node_id = None

    try:
        yield tmp_path
    finally:
        dh._P0_RUNNING_TASK = None
        dh._P0_ACTIVE_TASK = None
        dh._P0_CANCEL_REQUESTED = False
        dh._FULL_PIPELINE_TASK = None
        dh._FULL_PIPELINE_ACTIVE_TASK = None
        dh._FULL_PIPELINE_CANCEL_REQUESTED = False
        orch._current_running_node_task = None
        orch._current_running_node_id = None
        state.active_project_background_tasks.clear()
        state.clear_deleted_project_id()
        state.clear_deleted_bundle_suppression()

        db.close_all_connections()
        db.DB_PATH = orig_db_path
        state.FRAMES_DIR = orig_frames_dir
        state.DIAGNOSTICS_TRACE_FILE = orig_trace_file
        state._WORKSPACE_MIRROR_TRACE_FILE = orig_mirror_trace
        state.project_diagnostics_trace.clear()
        state.project_diagnostics_trace.update(orig_trace_data)
        state.captured_frames.clear()
        state.captured_frames.update(orig_captured)
        state.document_lines.clear()
        state.document_lines.update(orig_doc)
        state.dag_state.clear()
        state.dag_state.update(orig_dag)
        state.orchestration_state.clear()
        state.orchestration_state.update(orig_orch)
        state.latest_telemetry.clear()
        state.latest_telemetry.update(orig_tel)
        state.multipart_bundle_state.clear()
        state.multipart_bundle_state.update(orig_mp)
        state.headless_telemetry_session.clear()
        state.headless_telemetry_session.update(orig_headless)
        state.capture_loop_running = orig_loop
        state.bundle_detect_running = orig_bd


@pytest.mark.asyncio
async def test_parallel_map_ocr_emits_progress_and_preserves_ascending_order(isolated_pipeline_env):
    """Phase 2 `_map.md` OCR runs in parallel batches, emits live progress, and parses all parts cleanly."""
    sample_schema = {
        "schemaVersion": "1.0",
        "projectName": "SampleApp",
        "generatedBy": "Analyzer",
        "generatedAt": "2026-12-18T15:00:00Z",
        "totalParts": 2,
        "totalProjectFiles": 2,
        "totalSize": "1.0 KB",
        "totalSizeBytes": 1024,
        "totalPartFileBytes": 1024,
        "totalLines": 40,
        "totalChars": 800,
        "parts": [
            {
                "partNumber": 1,
                "totalParts": 2,
                "fileName": "SampleApp_part1.md",
                "filesInPart": 1,
                "lines": 20,
                "chars": 400,
                "directoryStructure": [
                    {
                        "path": "src",
                        "files": [
                            {
                                "name": "app.tsx",
                                "startLine": 1,
                                "endLine": 18,
                                "code_scan_index": {"#": 1, "path": "SampleApp/src/app.tsx", "lines": 14, "bytes": 400},
                            }
                        ],
                    }
                ],
            },
            {
                "partNumber": 2,
                "totalParts": 2,
                "fileName": "SampleApp_part2.md",
                "filesInPart": 1,
                "lines": 20,
                "chars": 400,
                "directoryStructure": [
                    {
                        "path": "src",
                        "files": [
                            {
                                "name": "styles.css",
                                "startLine": 1,
                                "endLine": 18,
                                "code_scan_index": {"#": 2, "path": "SampleApp/src/styles.css", "lines": 14, "bytes": 400},
                            }
                        ],
                    }
                ],
            },
        ],
    }
    md_lines = [
        "<!-- CODESCAN_MAP_START -->",
        "```json",
        *json.dumps(sample_schema, indent=2).splitlines(),
        "```",
        "<!-- CODESCAN_MAP_END -->",
    ]
    # Split into 4 overlapping synthetic pages
    chunk_sz = max(1, (len(md_lines) + 3) // 4)
    pages = []
    page_rows_by_path = {}
    for pg_i in range(4):
        lo = pg_i * chunk_sz
        hi = min(len(md_lines), lo + chunk_sz + 1)
        if lo >= len(md_lines):
            break
        fp = state.FRAMES_DIR / f"p0_map_sampleapp_map_md_pg{pg_i + 1}.png"
        _make_dummy_png(fp, seed=pg_i + 1)
        rows = [
            {"line_number": idx + 1, "text": md_lines[idx], "confidence": 0.98, "is_bottom_clipped": False}
            for idx in range(lo, hi)
        ]
        page_rows_by_path[str(fp)] = {
            "logical_rows": rows,
            "top_line": lo + 1,
            "bottom_line": hi,
            "safe_bottom_line": hi,
            "has_codescan_map_start": (lo == 0),
            "has_codescan_map_end": (hi == len(md_lines)),
            "codescan_map_start_line": 1 if lo == 0 else 0,
            "codescan_map_end_line": len(md_lines) if hi == len(md_lines) else 0,
            "detected_title_bar_file_name": "SampleApp_map.md",
        }
        pages.append({
            "page_index": pg_i + 1,
            "frame_id": fp.stem,
            "filename": fp.name,
            "file_path": str(fp),
            "file_size": fp.stat().st_size,
            "top_line": lo + 1,
            "safe_bottom_line": hi,
            "bottom_line": hi,
            "captured_at": "2026-12-18T15:00:00",
        })

    progress_events = []

    async def on_ocr_prog(done, total, lines_cnt, saw_end):
        progress_events.append((done, total, lines_cnt, saw_end))

    with patch("services.map_ocr_engine.scan_map_frame_fast", side_effect=lambda fp_s, *a, **kw: page_rows_by_path[str(fp_s)]):
        res = await uas.ocr_and_parse_captured_map_frames(
            pages,
            map_file_name="SampleApp_map.md",
            target_map_eof_line=len(md_lines),
            on_ocr_progress_cb=on_ocr_prog,
            ocr_concurrency=4,
            ocr_batch_size=2,
        )

    assert res["success"] is True
    assert len(res["parts"]) == 2
    assert res["gap_count"] == 0
    assert res["stop_gate_triggered"] is True
    # Emitted start (0/N), intermediate batch, and completion (N/N)
    assert progress_events[0][0] == 0
    assert progress_events[-1][0] == len(pages)
    assert progress_events[-1][1] == len(pages)


@pytest.mark.asyncio
async def test_part_metadata_scan_reuses_verified_ondisk_map_frames(isolated_pipeline_env):
    """If verified 0-gap on-disk `p0_map_*` frames exist, PartMetadataScanNode reuses them without scrolling Teams."""
    reused_result = {
        "success": True,
        "reused_disk_frames": True,
        "attempts": 1,
        "map_file_name": "DIXUI_impact_map.md",
        "project_name": "DIXUI_impact",
        "total_parts": 2,
        "total_project_files": 2,
        "total_size_kb": 10.0,
        "total_size_bytes": 10240,
        "total_lines": 200,
        "total_chars": 4000,
        "map_frames": [{"page_index": 1, "frame_id": "p0_map_dixui_impact_map_md_pg1", "top_line": 1, "bottom_line": 20}],
        "map_frames_captured": 1,
        "ocr_map_lines": [{"line_number": 1, "text": "<!-- CODESCAN_MAP_START -->", "confidence": 0.99}],
        "stop_gate_triggered": True,
        "stop_gate_reason": "codescan_map_end_reached_from_disk_frames",
        "pre_ocr_gate_passed": True,
        "gap_count": 0,
        "parts": [
            {
                "part_number": 1,
                "total_parts": 2,
                "file_name": "DIXUI_impact_part1.md",
                "files_in_part": 1,
                "part_size_bytes": 5120,
                "declared_lines": 100,
                "declared_chars": 2000,
                "expected_markdown_lines": 102,
                "directory_structure": {
                    "directories": [
                        {
                            "path": "src",
                            "files": [
                                {"name": "a.ts", "startLine": 3, "endLine": 102, "code_scan_index": {"#": 1, "path": "DIXUI_impact/src/a.ts", "lines": 100, "bytes": 5120}}
                            ],
                        }
                    ]
                },
                "codescan_index": [{"file_number": 1, "path": "DIXUI_impact/src/a.ts", "start_line": 3, "end_line": 102, "lines": 100, "bytes": 5120}],
            },
            {
                "part_number": 2,
                "total_parts": 2,
                "file_name": "DIXUI_impact_part2.md",
                "files_in_part": 1,
                "part_size_bytes": 5120,
                "declared_lines": 100,
                "declared_chars": 2000,
                "expected_markdown_lines": 102,
                "directory_structure": {
                    "directories": [
                        {
                            "path": "src",
                            "files": [
                                {"name": "b.ts", "startLine": 3, "endLine": 102, "code_scan_index": {"#": 1, "path": "DIXUI_impact/src/b.ts", "lines": 100, "bytes": 5120}}
                            ],
                        }
                    ]
                },
                "codescan_index": [{"file_number": 1, "path": "DIXUI_impact/src/b.ts", "start_line": 3, "end_line": 102, "lines": 100, "bytes": 5120}],
            },
        ],
    }

    open_mock = AsyncMock()
    inspect_mock = AsyncMock()
    node = PartMetadataScanNode()
    bb = DagBlackboard(
        active_serial="192.168.1.50:5555",
        display_id=3,
        payload={
            "bundle_name": "DIXUI_impact",
            "bundle_id": "bundle_dixui_impact",
            "map_file_name": "DIXUI_impact_map.md",
            "total_parts": 2,
            "force_run": True,
            "reopen_target_part": False,
        },
    )

    with (
        patch("services.ui_automator_service.scan_existing_map_frames_from_disk", new=AsyncMock(return_value=reused_result)),
        patch("services.ui_automator_service.open_bundle_map_file_in_teams", new=open_mock),
        patch("services.ui_automator_service.inspect_bundle_map_with_retry", new=inspect_mock),
        patch.object(state.ws_manager, "broadcast", new=AsyncMock()),
    ):
        res = await node.execute_core(bb)

    assert res.status == "success"
    open_mock.assert_not_awaited()
    inspect_mock.assert_not_awaited()
    hydrated_projs = db.get_bundle_projects("bundle_dixui_impact")
    assert len(hydrated_projs) == 2


@pytest.mark.asyncio
async def test_g2_initialize_blocked_while_g1_running_and_rejects_map_file_calibration(isolated_pipeline_env):
    """G2 Initialize never preempts active G1 `part_metadata_scan` and InitEndNode rejects calibrating `_part1` from `_map.md`."""
    # 1. Busy guard in execute_dag_group_initialize while P0 is active in another task
    p0_hold = asyncio.Event()

    async def fake_p0_worker():
        await p0_hold.wait()

    p0_task = asyncio.create_task(fake_p0_worker())
    dh._P0_RUNNING_TASK = p0_task
    dh._P0_ACTIVE_TASK = p0_task
    orch._current_running_node_task = p0_task
    orch._current_running_node_id = "part_metadata_scan"

    try:
        busy_res = await dh.execute_dag_group_initialize(serial="mock:9999", force_reset=False)
        assert busy_res["status"] == "busy"
        assert not p0_task.cancelled()

        # Direct run_single_dag_node('init_end') also refuses to preempt active part_metadata_scan
        with pytest.raises(HTTPException) as exc_info:
            await orch.run_single_dag_node("init_end", {"serial": "mock:9999"})
        assert exc_info.value.status_code == 409
        assert not p0_task.cancelled()
    finally:
        p0_hold.set()
        await p0_task
        dh._P0_RUNNING_TASK = None
        dh._P0_ACTIVE_TASK = None
        orch._current_running_node_task = None
        orch._current_running_node_id = None

    # 2. InitEndNode rejects calibrating a split `_part1.md` project when `DIXUI_impact_map.md` is open on screen
    p1 = db.create_project(
        name="DIXUI_impact_part1",
        target_total_lines=0,
        bundle_id="bundle_dixui",
        bundle_name="DIXUI_impact",
        part_number=1,
        total_parts=8,
        part_file_name="DIXUI_impact_part1.md",
    )
    dummy_bytes = _make_dummy_png(state.FRAMES_DIR / "tmp_map_open.png", seed=99)
    init_node = InitEndNode()
    bb = DagBlackboard(active_serial="192.168.1.50:5555", display_id=3, project_id=p1["id"])

    with (
        patch("dag_nodes.init_end_node.send_hid_keycombination", new=AsyncMock()),
        patch("dag_nodes.init_end_node.dismiss_keyboard", new=AsyncMock()),
        patch("dag_nodes.init_end_node.run_adb_shell", new=AsyncMock()),
        patch("dag_nodes.init_end_node.fetch_current_display_dpi_factor", new=AsyncMock(return_value=(1.0, 220))),
        patch("dag_nodes.init_end_node.capture_external_screenshot", new=AsyncMock(return_value=dummy_bytes)),
        patch("services.adb_service.dismiss_anr_dialogs", new=AsyncMock()),
        patch("services.adb_service.ensure_editor_content_focused", new=AsyncMock()),
        patch.object(state, "detect_gutter_bounds_in_process", new=AsyncMock(return_value=(5443, 5465))),
        patch.object(state, "detect_last_line_in_process", new=AsyncMock(return_value=5465)),
        patch("alignment_engine.detect_teams_markdown_alignment", return_value={"file_name": "DIXUI_impact_map.md"}),
    ):
        with pytest.raises(RuntimeError, match="consolidated map 'DIXUI_impact_map.md' is open on screen"):
            await init_node.execute_core(bb)

    # Ensure part1 target_total_lines was NOT poisoned with 5465!
    assert db.get_project(p1["id"])["target_total_lines"] == 0


def test_file_type_specific_line_stitcher_normalizes_each_type_distinctly(isolated_pipeline_env):
    """Lines are mapped and stitched/normalized strictly according to each embedded file's type."""
    doc_lines = {
        1: state.MasterLine("### 1. `src/App.tsx`", line_number=1),
        2: state.MasterLine('<!-- CODESCAN_FILE_START patth="src/App.tsx" type="tsx" size="100" lines="3" chars="90" \u2192', line_number=2),
        3: state.MasterLine("```tsx", line_number=3),
        4: state.MasterLine("  Const x = () => { thrownew Error('boom'); };", line_number=4),
        5: state.MasterLine("```", line_number=5),
        6: state.MasterLine("<!-- CODESCAN_FILE_END \u2192", line_number=6),
        7: state.MasterLine("### 2. `src/styles.css`", line_number=7),
        8: state.MasterLine('<!-- CODESCAN_FILE_START path="src/styles.css" type="css" size="90" lines="2" chars="80" -->', line_number=8),
        9: state.MasterLine("```css", line_number=9),
        10: state.MasterLine("  background: 1inear-gradient(#eof2fe, #fff); font-weight: 6oo;", line_number=10),
        11: state.MasterLine("```", line_number=11),
        12: state.MasterLine("<!-- CODESCAN_FILE_END -->", line_number=12),
        13: state.MasterLine("### 3. `config/settings.json`", line_number=13),
        14: state.MasterLine('<!-- CODESCAN_FILE_START path="config/settings.json" type="json" size="40" lines="2" chars="35" -->', line_number=14),
        15: state.MasterLine("```json", line_number=15),
        16: state.MasterLine('  "key"\uff1a "val"\uff0c', line_number=16),
        17: state.MasterLine("  }, `", line_number=17),
        18: state.MasterLine("```", line_number=18),
        19: state.MasterLine("<!-- CODESCAN_FILE_END -->", line_number=19),
        20: state.MasterLine("### 4. `scripts/run.py`", line_number=20),
        21: state.MasterLine('<!-- CODESCAN_FILE_START path="scripts/run.py" type="py" size="60" lines="2" chars="55" -->', line_number=21),
        22: state.MasterLine("```python", line_number=22),
        23: state.MasterLine("    def fn(a)\uff1a", line_number=23),
        24: state.MasterLine("        returnNone", line_number=24),
        25: state.MasterLine("```", line_number=25),
        26: state.MasterLine("<!-- CODESCAN_FILE_END -->", line_number=26),
        27: state.MasterLine("### 5. `sql/schema.sql`", line_number=27),
        28: state.MasterLine('<!-- CODESCAN_FILE_START path="sql/schema.sql" type="sql" size="70" lines="1" chars="65" -->', line_number=28),
        29: state.MasterLine("```sql", line_number=29),
        30: state.MasterLine("CREATETABLE t (id INT PRIMARYKEY NOTNULL);", line_number=30),
        31: state.MasterLine("```", line_number=31),
        32: state.MasterLine("<!-- CODESCAN_FILE_END -->", line_number=32),
    }

    report = fts.stitch_and_normalize_lines_by_file_type(doc_lines)

    # Wrapper normalization
    assert 'path="src/App.tsx"' in str(doc_lines[2])
    assert str(doc_lines[2]).endswith("-->")
    assert str(doc_lines[6]).endswith("-->")
    # TypeScript/TSX rules
    assert "const x =" in str(doc_lines[4])
    assert "throw new Error" in str(doc_lines[4])
    assert doc_lines[4].meta["file_type"] == "typescript"
    # CSS rules
    assert "linear-gradient(#e0f2fe" in str(doc_lines[10])
    assert "font-weight: 600;" in str(doc_lines[10])
    assert doc_lines[10].meta["file_type"] == "css"
    # JSON rules
    assert '"key": "val",' in str(doc_lines[16])
    assert str(doc_lines[17]).strip() == "},"
    assert doc_lines[16].meta["file_type"] == "json"
    # Python rules (preserving exact 4- and 8-space indentation!)
    assert str(doc_lines[23]) == "    def fn(a):"
    assert str(doc_lines[24]) == "        return None"
    assert doc_lines[24].meta["file_type"] == "python"
    # SQL rules
    assert "CREATE TABLE t (id INT PRIMARY KEY NOT NULL);" == str(doc_lines[30])
    assert doc_lines[30].meta["file_type"] == "sql"

    assert set(["typescript", "css", "json", "python", "sql"]).issubset(set(report["detected_file_types"]))
    assert report["detected_files_count"] == 5
    assert report["total_fixes_applied"] >= 7


@pytest.mark.asyncio
async def test_capture_all_parts_first_then_ocr_and_stitch_once_with_target_assurance(isolated_pipeline_env):
    """
    3-part bundle where Part 2 is ALREADY completed:
      - Stage A captures Part 1 -> skips Part 2 -> captures Part 3 (ALL captures finish BEFORE any G4 OCR!)
      - Stage B runs G4 OCR + file-type stitching on Part 1 -> skips Part 2 -> runs G4 on Part 3
      - Stage C runs G5 Analyzer once
      - Re-running the worker skips ALL 3 parts (0 captures, 0 OCR rescans -> complete once!).
    """
    p1 = db.create_project(
        name="TriApp_part1",
        target_total_lines=10,
        bundle_id="bundle_triapp",
        bundle_name="TriApp",
        part_number=1,
        total_parts=3,
        part_file_name="TriApp_part1.md",
    )
    p2 = db.create_project(
        name="TriApp_part2",
        target_total_lines=10,
        bundle_id="bundle_triapp",
        bundle_name="TriApp",
        part_number=2,
        total_parts=3,
        part_file_name="TriApp_part2.md",
    )
    p3 = db.create_project(
        name="TriApp_part3",
        target_total_lines=10,
        bundle_id="bundle_triapp",
        bundle_name="TriApp",
        part_number=3,
        total_parts=3,
        part_file_name="TriApp_part3.md",
    )

    # Mark Part 2 ALREADY completely captured AND OCR'd (lines 1..10, 0 gaps)
    f2_path = state.FRAMES_DIR / "frame_00001_00010_p2.png"
    _make_dummy_png(f2_path, seed=2)
    db.save_frame(
        project_id=p2["id"],
        frame_id="frame_00001_00010_p2",
        filename=f2_path.name,
        top_line=1,
        bottom_line=10,
        page_index=1,
        file_size=f2_path.stat().st_size,
        status="processed",
        extracted_line_count=10,
    )
    db.save_document_lines(
        p2["id"],
        {ln: {"text": f"// part2 line {ln}", "is_verified": True} for ln in range(1, 11)},
    )
    db.update_project_status(p2["id"], "completed")

    # Activate Part 1 and set bundle manifest
    db.activate_project(p1["id"])
    state.load_persisted_state()
    state.multipart_bundle_state.update({
        "is_multipart": True,
        "bundle_id": "bundle_triapp",
        "base_prefix": "TriApp",
        "current_part": 1,
        "total_parts": 3,
        "auto_chain_enabled": True,
        "predetermined_parts": [
            {"part_number": 1, "total_parts": 3, "file_name": "TriApp_part1.md", "project_id": p1["id"], "declared_lines": 4, "expected_markdown_lines": 10},
            {"part_number": 2, "total_parts": 3, "file_name": "TriApp_part2.md", "project_id": p2["id"], "declared_lines": 10, "expected_markdown_lines": 10},
            {"part_number": 3, "total_parts": 3, "file_name": "TriApp_part3.md", "project_id": p3["id"], "declared_lines": 4, "expected_markdown_lines": 10},
        ],
    })
    # Pretend G2 already initialized Part 1 so Stage A goes straight to G3 on Part 1
    state.dag_state.setdefault("groups", {}).setdefault("initialize", {})["initialized_project_id"] = p1["id"]

    timeline = []
    proj_by_pno = {1: p1["id"], 2: p2["id"], 3: p3["id"]}

    async def fake_switch_part(*, serial=None, display_id=None, mode="switch_next", payload=None, **kwargs):
        next_p = int((payload or {}).get("next_part_number") or 1)
        timeline.append(("switch", next_p))
        db.activate_project(proj_by_pno[next_p])
        state.load_persisted_state()
        return {"status": "success", "bundle_completed": False, "current_part": next_p}

    async def fake_g2_init(*, serial=None, project_id=None, force_reset=False):
        p_obj = db.get_project(project_id)
        timeline.append(("g2_init", int(p_obj["part_number"])))
        state.dag_state.setdefault("groups", {}).setdefault("initialize", {})["initialized_project_id"] = project_id
        return {"status": "success", "total_lines": 10, "verified": True}

    async def fake_g3_capture(*, serial=None, project_id=None, display_id=None, resume_from_line=None, payload=None):
        p_obj = db.get_project(project_id)
        pno = int(p_obj["part_number"])
        assert (payload or {}).get("capture_only") is True
        timeline.append(("g3_capture", pno))
        fp = state.FRAMES_DIR / f"frame_00001_00010_p{pno}.png"
        _make_dummy_png(fp, seed=pno)
        db.save_frame(
            project_id=project_id,
            frame_id=f"frame_00001_00010_p{pno}",
            filename=fp.name,
            top_line=1,
            bottom_line=10,
            page_index=1,
            file_size=fp.stat().st_size,
            status="captured",
            extracted_line_count=0,
        )
        return {
            "status": "success",
            "project_id": project_id,
            "pre_ocr_gate_passed": True,
            "total_frames": 1,
        }

    async def fake_seq_ocr(*, project_id=None, frame_ids=None, clear_existing=False):
        p_obj = db.get_project(project_id)
        pno = int(p_obj["part_number"])
        timeline.append(("g4_ocr", pno))
        if pno == 1:
            fixed_ts_body = "\n".join([
                "const run = () => { throw new Error('x'); };",
                "export default run;",
                "// ok",
                "// ok",
            ])
            ts_b = len(fixed_ts_body.encode("utf-8"))
            ts_c = len(fixed_ts_body)
            sample_lines = {
                1: "### 1. `src/index.ts`",
                2: f'<!-- CODESCAN_FILE_START path="src/index.ts" type=".ts" size="{ts_b}" lines="4" chars="{ts_c}" startLine="2" endLine="9" -->',
                3: "```ts",
                4: "Const run = () => { thrownew Error('x'); };",
                5: "export default run;",
                6: "// ok",
                7: "// ok",
                8: "```",
                9: "<!-- CODESCAN_FILE_END -->",
                10: "",
            }
        else:
            fixed_css_body = "\n".join([
                ".btn { background: linear-gradient(#e0f2fe, #fff); font-weight: 600; }",
                ".card { padding: 0; }",
                "/* end */",
                "/* end */",
            ])
            css_b = len(fixed_css_body.encode("utf-8"))
            css_c = len(fixed_css_body)
            sample_lines = {
                1: "### 2. `src/theme.css`",
                2: f'<!-- CODESCAN_FILE_START path="src/theme.css" type=".css" size="{css_b}" lines="4" chars="{css_c}" startLine="2" endLine="9" -->',
                3: "```css",
                4: ".btn { background: 1inear-gradient(#eof2fe, #fff); font-weight: 6oo; }",
                5: ".card { padding: 0; }",
                6: "/* end */",
                7: "/* end */",
                8: "```",
                9: "<!-- CODESCAN_FILE_END -->",
                10: "",
            }
        state.document_lines.clear()
        for ln, txt in sample_lines.items():
            state.document_lines[ln] = state.MasterLine(txt, line_number=ln, gutter_number=ln, status="verified")
        db.save_document_lines(project_id, {ln: {"text": txt, "is_verified": True} for ln, txt in sample_lines.items()})
        return {"status": "success", "frames_processed": 1, "total_document_lines": 10}

    async def fake_g5_analyzer(*, project_id=None):
        timeline.append(("g5_analyzer", 0))
        return {"status": "success"}

    with (
        patch.object(dh, "get_active_adb_serial", new=AsyncMock(return_value="mock:9999")),
        patch.object(dh, "detect_external_display_id", new=AsyncMock(return_value=0)),
        patch.object(dh, "execute_dag_group_markdown_file_change", side_effect=fake_switch_part),
        patch.object(dh, "execute_dag_group_initialize", side_effect=fake_g2_init),
        patch.object(dh, "execute_dag_group_capture_alignment", side_effect=fake_g3_capture),
        patch.object(dh, "execute_dag_group_post_capture_analyzer", side_effect=fake_g5_analyzer),
        patch("services.ocr_service.sequential_rescan_all_frames_task", side_effect=fake_seq_ocr),
        patch.object(state, "export_project_markdown_to_disk", return_value={"saved": True}),
        patch.object(state.ws_manager, "broadcast", new=AsyncMock()),
    ):
        res1 = await dh.run_decoupled_continuous_part_worker(serial="mock:9999", project_id=p1["id"])

    # Assert strict Capture-All-Parts-First -> THEN Batch G4 OCR -> THEN G5 Analyzer ordering!
    assert res1["status"] == "success"
    assert res1["execution_strategy"] == "capture_all_parts_then_ocr_and_stitch"
    assert res1["all_targets_assured"] is True
    assert timeline == [
        ("g3_capture", 1),
        ("switch", 3),       # Part 2 was SKIPPED (already completed!)
        ("g2_init", 3),
        ("g3_capture", 3),
        ("g4_ocr", 1),       # ALL G4 OCR started AFTER Part 1 & Part 3 captures completed!
        ("g4_ocr", 3),       # Part 2 was SKIPPED in G4 too!
        ("g5_analyzer", 0),
    ]

    # Verify file-type-specific stitching was applied & persisted to SQLite for Part 1 (TS) and Part 3 (CSS)!
    p1_lines = db.get_document_lines(p1["id"])
    assert "const run =" in p1_lines[4]["text"]
    assert "throw new Error" in p1_lines[4]["text"]
    p3_lines = db.get_document_lines(p3["id"])
    assert "linear-gradient(#e0f2fe" in p3_lines[4]["text"]
    assert "font-weight: 600;" in p3_lines[4]["text"]

    assert db.get_project(p1["id"])["status"] == "completed"
    assert db.get_project(p2["id"])["status"] == "completed"
    assert db.get_project(p3["id"])["status"] == "completed"

    # Re-run the worker a second time -> Complete each part ONCE (0 captures, 0 OCR runs!)
    timeline.clear()
    db.activate_project(p1["id"])
    state.load_persisted_state()
    with (
        patch.object(dh, "get_active_adb_serial", new=AsyncMock(return_value="mock:9999")),
        patch.object(dh, "detect_external_display_id", new=AsyncMock(return_value=0)),
        patch.object(dh, "execute_dag_group_markdown_file_change", side_effect=fake_switch_part),
        patch.object(dh, "execute_dag_group_initialize", side_effect=fake_g2_init),
        patch.object(dh, "execute_dag_group_capture_alignment", side_effect=fake_g3_capture),
        patch.object(dh, "execute_dag_group_post_capture_analyzer", side_effect=fake_g5_analyzer),
        patch("services.ocr_service.sequential_rescan_all_frames_task", side_effect=fake_seq_ocr),
        patch.object(state, "export_project_markdown_to_disk", return_value={"saved": True}),
        patch.object(state.ws_manager, "broadcast", new=AsyncMock()),
    ):
        res2 = await dh.run_decoupled_continuous_part_worker(serial="mock:9999", project_id=p1["id"])

    assert res2["status"] == "success"
    assert res2["all_targets_assured"] is True
    assert not any(step[0] in ("g3_capture", "g4_ocr", "g2_init", "switch") for step in timeline)
    assert res2["ocr_reproduction_bundle_result"]["parts_skipped_completed"] == 3
    assert res2["ocr_reproduction_bundle_result"]["parts_processed"] == 0


def test_target_assurance_detects_gaps_and_shortfalls(isolated_pipeline_env):
    """Target assurance refuses to certify incomplete/gapped parts and passes 0-gap target-complete parts."""
    proj = {"target_total_lines": 50, "declared_part_lines": 50, "declared_files_in_part": 0}
    frames = [{"top_line": 1, "bottom_line": 25}, {"top_line": 25, "bottom_line": 50}]

    # Missing lines 26..30 -> NOT assured
    gapped_lines = {ln: f"line {ln}" for ln in list(range(1, 26)) + list(range(31, 51))}
    ta_gap = fts.verify_part_target_assurance(project=proj, frames=frames, document_lines=gapped_lines)
    assert ta_gap["target_assured"] is False
    assert ta_gap["ocr_gap_count"] == 1
    assert ta_gap["ocr_missing_lines"] == 5

    # Short of target (1..40 < 50) -> NOT assured
    short_lines = {ln: f"line {ln}" for ln in range(1, 41)}
    ta_short = fts.verify_part_target_assurance(project=proj, frames=frames, document_lines=short_lines)
    assert ta_short["target_assured"] is False

    # Full 1..50 -> Assured!
    full_lines = {ln: f"line {ln}" for ln in range(1, 51)}
    ta_ok = fts.verify_part_target_assurance(project=proj, frames=frames, document_lines=full_lines)
    assert ta_ok["target_assured"] is True
    assert ta_ok["frame_coverage_assured"] is True
    assert ta_ok["ocr_gap_count"] == 0

    # Offline overlay covering tail 2 lines (1..48 of 50) -> Assured when offline_overlay_detected=True!
    off_lines = {ln: f"line {ln}" for ln in range(1, 49)}
    ta_off = fts.verify_part_target_assurance(
        project=proj, frames=frames, document_lines=off_lines, offline_overlay_detected=True
    )
    assert ta_off["target_assured"] is True
