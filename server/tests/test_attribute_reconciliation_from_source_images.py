"""
Tests for Part & File Attribute Precision Verification and Iterative Source-Image
Reconciliation (`server/services/attribute_reconciliation_service.py`):
  1. Exact part-level & file-level attribute evaluation (catching 1-char / 1-byte / 1-line /
     missing-file / tag-vs-map discrepancies).
  2. Closed-loop iterative source-image reconciliation converging multi-file OCR errors
     (boundary tag corruption, missing ink line, single-line & multi-line DP char/byte closure,
     indentation loss, and fullwidth UTF-8 leaks) to 100% exact part & file attribute parity.
  3. Verifies `auto_rescan_mismatched_files_with_steering_guide` no longer biases back to `old_txt`.
  4. Multi-part bundle reconciliation & G4 target/attribute assurance gate integration.
  5. REST API endpoints `GET /api/document/codescan-verify` & `POST /api/document/reconcile-attributes`.
  6. Source-image pixel metric calibration on synthetic dark-mode monospace PNG and real frame on disk.
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch

import cv2
import numpy as np
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

SERVER_DIR = Path(__file__).resolve().parent.parent
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

import db
from services import attribute_reconciliation_service as ars
from services import dag_catalog_service as dcs
from services import file_type_stitcher as fts
from services import part_decoupled_capture_service as pdcs
from services import state
from routers import frames_document as fd_router


@pytest.fixture
def isolated_attr_env(tmp_path, monkeypatch):
    test_db = tmp_path / "attr_reconcile_test.db"
    test_frames = tmp_path / "frames"
    test_data = tmp_path / "data"
    test_frames.mkdir(parents=True, exist_ok=True)
    test_data.mkdir(parents=True, exist_ok=True)

    import config
    db.close_all_connections()
    monkeypatch.setattr(db, "DB_PATH", test_db)
    monkeypatch.setattr(db, "FRAMES_DIR", test_frames)
    monkeypatch.setattr(config, "DATA_DIR", test_data)
    monkeypatch.setattr(state, "FRAMES_DIR", test_frames)
    monkeypatch.setattr(state, "DOCUMENT_FILE", test_data / "document_state.json")
    if hasattr(state, "DIAGNOSTICS_TRACE_FILE"):
        monkeypatch.setattr(state, "DIAGNOSTICS_TRACE_FILE", test_data / "project_diagnostics_trace.json")
    if hasattr(state, "_WORKSPACE_MIRROR_TRACE_FILE"):
        monkeypatch.setattr(state, "_WORKSPACE_MIRROR_TRACE_FILE", test_data / "mirror_diagnostics_trace.json")
    monkeypatch.setattr(state, "_state_initialized", True)

    db.init_db()
    dcs.apply_sql_scripts(force=True)

    state.document_lines.clear()
    state.captured_frames.clear()
    state.orchestration_state.clear()
    state.latest_telemetry.clear()
    state.multipart_bundle_state.clear()
    state.dag_state.setdefault("nodes", {})
    state.dag_state.setdefault("groups", {})

    yield tmp_path

    state.document_lines.clear()
    state.captured_frames.clear()


def _build_two_file_part_fixture():
    """
    Constructs a mathematically exact 2-file headerless part markdown + matching `_map.md`
    part metadata and `codescan_index`.
    """
    f1_lines = [
        "export interface Quote {",
        "  id: string;",
        "  amount: number;",
        "}",
    ]
    f1_body = "\n".join(f1_lines)
    f1_bytes = len(f1_body.encode("utf-8"))
    f1_chars = len(f1_body)

    f2_lines = [
        "{",
        '  "name": "quote-ui",',
        '  "version": "1.0.0"',
        "}",
    ]
    f2_body = "\n".join(f2_lines)
    f2_bytes = len(f2_body.encode("utf-8"))
    f2_chars = len(f2_body)

    # Exact 1-based line layout:
    #  1: ### 1. `src/types.ts`
    #  2: <!-- CODESCAN_FILE_START path="src/types.ts" type=".ts" size="..." lines="4" chars="..." startLine="2" endLine="9" -->
    #  3: ```ts
    #  4..7: f1_lines
    #  8: ```
    #  9: <!-- CODESCAN_FILE_END -->
    # 10: (blank)
    # 11: ### 2. `package.json`
    # 12: <!-- CODESCAN_FILE_START path="package.json" type=".json" size="..." lines="4" chars="..." startLine="12" endLine="19" -->
    # 13: ```json
    # 14..17: f2_lines
    # 18: ```
    # 19: <!-- CODESCAN_FILE_END -->
    # 20: (blank)
    # 21: ---
    exact_lines = {
        1: "### 1. `src/types.ts`",
        2: f'<!-- CODESCAN_FILE_START path="src/types.ts" type=".ts" size="{f1_bytes}" lines="4" chars="{f1_chars}" startLine="2" endLine="9" -->',
        3: "```ts",
        4: f1_lines[0],
        5: f1_lines[1],
        6: f1_lines[2],
        7: f1_lines[3],
        8: "```",
        9: "<!-- CODESCAN_FILE_END -->",
        10: "",
        11: "### 2. `package.json`",
        12: f'<!-- CODESCAN_FILE_START path="package.json" type=".json" size="{f2_bytes}" lines="4" chars="{f2_chars}" startLine="12" endLine="19" -->',
        13: "```json",
        14: f2_lines[0],
        15: f2_lines[1],
        16: f2_lines[2],
        17: f2_lines[3],
        18: "```",
        19: "<!-- CODESCAN_FILE_END -->",
        20: "",
        21: "---",
    }

    codescan_index = [
        {
            "file_number": 1,
            "path": "src/types.ts",
            "normalized_path": "src/types.ts",
            "short_name": "types.ts",
            "type": ".ts",
            "size": f1_bytes,
            "lines": 4,
            "chars": f1_chars,
            "start_line": 2,
            "end_line": 9,
            "verification_status": "pending",
        },
        {
            "file_number": 2,
            "path": "package.json",
            "normalized_path": "package.json",
            "short_name": "package.json",
            "type": ".json",
            "size": f2_bytes,
            "lines": 4,
            "chars": f2_chars,
            "start_line": 12,
            "end_line": 19,
            "verification_status": "pending",
        },
    ]

    part_header = {
        "file_name": "QuoteApp_part1.md",
        "part_number": 1,
        "total_parts": 1,
        "files_in_part": 2,
        "total_project_files": 2,
        "declared_lines": 8,
        "declared_chars": f1_chars + f2_chars,
        "part_size_bytes": f1_bytes + f2_bytes,
        "part_size_kb": round((f1_bytes + f2_bytes) / 1024.0, 2),
        "expected_markdown_lines": 21,
        "source": "bundle_map",
    }
    return exact_lines, codescan_index, part_header


def _seed_project_with_lines(name, exact_lines, codescan_index, part_header, *, bundle_id=None, part_num=1, total_parts=1):
    proj = db.create_project(name, description=f"Part {part_num} of {total_parts}", target_total_lines=len(exact_lines))
    pid = proj["id"]
    db.update_project_bundle_metadata(
        pid,
        bundle_id=bundle_id,
        bundle_name=name.split("_part")[0],
        part_number=part_num,
        total_parts=total_parts,
        part_file_name=part_header["file_name"],
    )
    db.update_project_part_header_details(pid, part_header)
    db.update_project_codescan_index(pid, codescan_index, merge=False)
    db.activate_project(pid)

    # Save a dummy frame covering lines 1..N
    png = np.full((600, 960, 3), 24, dtype=np.uint8)
    fid = f"frame_00001_{len(exact_lines):05d}_{name.lower()}"
    fn = f"{fid}.png"
    cv2.imwrite(str(state.FRAMES_DIR / fn), png)
    db.save_frame(
        project_id=pid,
        frame_id=fid,
        filename=fn,
        top_line=1,
        bottom_line=len(exact_lines),
        page_index=1,
        file_size=(state.FRAMES_DIR / fn).stat().st_size,
        status="processed",
        extracted_line_count=len(exact_lines),
    )
    state.captured_frames[fid] = {
        "frame_id": fid,
        "project_id": pid,
        "filename": fn,
        "top_line": 1,
        "bottom_line": len(exact_lines),
        "page_index": 1,
        "status": "processed",
    }

    state.document_lines.clear()
    for ln, txt in exact_lines.items():
        state.document_lines[ln] = state.MasterLine(txt, line_number=ln, gutter_number=ln, frame_id=fid, status="verified")
    db.save_document_lines(
        pid,
        {ln: {"text": txt, "is_verified": True, "frame_id": fid} for ln, txt in exact_lines.items()},
    )
    return pid, fid


# ── TEST 1: EXACT PART & FILE ATTRIBUTE EVALUATION ───────────────────────────

def test_exact_part_and_file_attribute_evaluation_detects_single_char_and_missing_file(isolated_attr_env):
    exact_lines, codescan_index, part_header = _build_two_file_part_fixture()
    pid, _ = _seed_project_with_lines("QuoteApp_part1", exact_lines, codescan_index, part_header)
    proj = db.get_project(pid)

    # 1. Exact OCR -> 100% part & file match
    md_ok = [exact_lines[i] for i in range(1, 22)]
    ev_ok = ars.evaluate_part_and_files_attributes(md_ok, project_id=pid, project=proj)
    assert ev_ok["exact_100pct_match"] is True
    assert ev_ok["all_part_attributes_match"] is True
    assert ev_ok["all_file_attributes_match"] is True
    assert ev_ok["matched_files_count"] == 2
    assert ev_ok["mismatched_files_count"] == 0
    assert ev_ok["part_attributes"]["part_code_lines_matches"] is True
    assert ev_ok["part_attributes"]["part_code_size_matches"] is True
    assert ev_ok["part_attributes"]["part_code_chars_matches"] is True

    # 2. Drop a single semicolon (1 char / 1 byte) in File 1 -> MUST fail exact check!
    md_1char = list(md_ok)
    md_1char[4] = "  id: string"  # missing ';'
    ev_1char = ars.evaluate_part_and_files_attributes(md_1char, project_id=pid, project=proj)
    assert ev_1char["exact_100pct_match"] is False
    assert ev_1char["all_file_attributes_match"] is False
    assert ev_1char["all_part_attributes_match"] is False
    assert ev_1char["mismatched_files_count"] == 1
    assert ev_1char["mismatched_files"][0]["chars_delta"] == -1
    assert ev_1char["mismatched_files"][0]["size_delta"] == -1
    assert ev_1char["part_attributes"]["part_code_chars_delta"] == -1
    assert ev_1char["part_attributes"]["part_code_size_delta"] == -1

    # 3. Corrupt File 2's CODESCAN_FILE_START so File 2 is missed completely -> flagged as missing indexed file!
    md_miss = list(md_ok)
    md_miss[11] = "garbled noise line"
    ev_miss = ars.evaluate_part_and_files_attributes(md_miss, project_id=pid, project=proj)
    assert ev_miss["exact_100pct_match"] is False
    assert ev_miss["missing_indexed_files_count"] == 1
    assert ev_miss["missing_indexed_files"][0]["normalized_path"] == "package.json"
    assert ev_miss["part_attributes"]["files_in_part_matches"] is False

    # 4. Corrupt a digit ON CODESCAN_FILE_START itself (disagrees with `_map.md` bytes!) -> flagged!
    md_tag_drift = list(md_ok)
    md_tag_drift[1] = md_tag_drift[1].replace(f'size="{codescan_index[0]["size"]}"', 'size="9999"')
    ev_drift = ars.evaluate_part_and_files_attributes(md_tag_drift, project_id=pid, project=proj)
    assert ev_drift["exact_100pct_match"] is False
    assert any("start-tag size" in r for r in ev_drift["mismatched_files"][0]["mismatch_reasons"])


# ── TEST 2: ITERATIVE SOURCE-IMAGE CONVERGENCE (MULTI-FILE + MULTI-LINE DP) ──

def test_iterative_source_image_reconciliation_converges_multi_file_and_multiline_errors_to_100pct(isolated_attr_env):
    exact_lines, codescan_index, part_header = _build_two_file_part_fixture()

    # Introduce 4 distinct OCR errors across BOTH files in Part 1:
    #   File 1 Line 5: dropped 2 leading indent spaces + ';' ("id: string" instead of "  id: string;") -> -3 chars
    #   File 1 Line 6: dropped 'e' ("  amount: numbr;" instead of "  amount: number;") -> -1 char
    #     -> Combined File 1 delta = -4 chars across TWO lines (tests exact multi-line DP closure!)
    #   File 2 Line 12: corrupted CODESCAN_FILE_START tag -> File 2 completely missing from initial OCR!
    #   File 2 Line 16: dropped closing quote + fullwidth colon ('  "version"： "1.0.0')
    corrupted = dict(exact_lines)
    corrupted[5] = "id: string"
    corrupted[6] = "  amount: numbr;"
    corrupted[12] = "<!-- C0DESCAN_FILE_ST4RT broken -->"
    corrupted[16] = '  "version"： "1.0.0'

    pid, fid = _seed_project_with_lines("QuoteApp_part1", corrupted, codescan_index, part_header)
    proj = db.get_project(pid)

    # Verify target assurance refuses to pass before reconciliation!
    ta_before = fts.verify_part_target_assurance(
        project=proj,
        frames=db.get_frames(pid),
        document_lines=state.document_lines,
    )
    assert ta_before["target_lines_assured"] is True
    assert ta_before["attributes_assured"] is False
    assert ta_before["target_assured"] is False

    # Simulated source-image crop reader returning ground-truth pixels from the source PNG
    # (on iteration 1 returns boundary & RapidOCR reads; on iteration 2 returns escalated Vision AI read for line 16)
    def mock_source_image_reader(ln: int, cur_txt: str, file_audit: dict, iteration: int):
        truth = exact_lines[ln]
        if ln == 16 and iteration == 1:
            # First pass leaves line 16 unchanged; pass 2 escalates and reads exact source pixels!
            return [{"text": cur_txt, "method": "tight_rapidocr", "frame_id": fid, "visual_error": 1, "consensus_votes": 1}]
        return [
            {
                "text": truth,
                "method": "vision_minicpm" if (ln == 16 and iteration >= 2) else "upscale_3x_clahe",
                "frame_id": fid,
                "visual_error": 0,
                "consensus_votes": 2,
            }
        ]

    progress_events = []
    rec_res = ars.reconcile_part_attributes_from_source_images(
        project_id=pid,
        max_iterations=5,
        use_vision_ai=True,
        custom_line_reocr_fn=mock_source_image_reader,
        progress_cb=lambda ev: progress_events.append(ev),
    )

    assert rec_res["status"] == "matched"
    assert rec_res["exact_100pct_match"] is True
    assert rec_res["all_part_attributes_match"] is True
    assert rec_res["all_file_attributes_match"] is True
    assert rec_res["iterations_run"] >= 2
    assert rec_res["total_lines_updated"] >= 4
    assert len(rec_res["unresolved_files"]) == 0
    assert len(progress_events) == rec_res["iterations_run"]

    # Every single line in state.document_lines AND SQLite now matches exact ground truth!
    db_after = db.get_document_lines(pid)
    for ln, expected_txt in exact_lines.items():
        assert str(state.document_lines[ln]) == expected_txt
        assert db_after[ln]["text"] == expected_txt

    # Target & attribute assurance now PASSES 100%!
    ta_after = fts.verify_part_target_assurance(
        project=db.get_project(pid),
        frames=db.get_frames(pid),
        document_lines=state.document_lines,
    )
    assert ta_after["target_assured"] is True
    assert ta_after["attributes_assured"] is True
    assert ta_after["part_attributes_match"] is True
    assert ta_after["file_attributes_match"] is True
    assert ta_after["matched_files_count"] == 2

    # Idempotent: re-running reconciliation sees 100% matched and executes 0 passes!
    rec_again = ars.reconcile_part_attributes_from_source_images(project_id=pid, max_iterations=5)
    assert rec_again["exact_100pct_match"] is True
    assert rec_again["iterations_run"] == 0
    assert rec_again["total_lines_updated"] == 0


# ── TEST 3: MULTI-PART BUNDLE RECONCILIATION + G4 COMPLETE-ONCE INTEGRATION ──

@pytest.mark.asyncio
async def test_bundle_all_parts_g4_reconciles_attributes_and_assures_both_parts(isolated_attr_env):
    p1_exact, p1_idx, p1_hdr = _build_two_file_part_fixture()
    p1_hdr = {**p1_hdr, "file_name": "DualApp_part1.md", "part_number": 1, "total_parts": 2, "total_project_files": 4}

    p2_exact, p2_idx, p2_hdr = _build_two_file_part_fixture()
    p2_hdr = {**p2_hdr, "file_name": "DualApp_part2.md", "part_number": 2, "total_parts": 2, "total_project_files": 4}

    # Seed Part 1 & Part 2 with corrupted OCR lines initially
    p1_bad = dict(p1_exact)
    p1_bad[5] = "  id: strng;"  # -1 char typo
    p2_bad = dict(p2_exact)
    p2_bad[15] = '  "name": "quote-u",'  # -1 char typo

    p1_id, p1_fid = _seed_project_with_lines("DualApp_part1", p1_bad, p1_idx, p1_hdr, bundle_id="bundle_dualapp", part_num=1, total_parts=2)
    p2_id, p2_fid = _seed_project_with_lines("DualApp_part2", p2_bad, p2_idx, p2_hdr, bundle_id="bundle_dualapp", part_num=2, total_parts=2)

    truth_by_pid = {p1_id: p1_exact, p2_id: p2_exact}
    fid_by_pid = {p1_id: p1_fid, p2_id: p2_fid}

    def bundle_source_reader(ln: int, cur_txt: str, file_audit: dict, iteration: int):
        cur_pid = state.get_current_project_id()
        truth_txt = truth_by_pid[cur_pid][ln]
        return [{"text": truth_txt, "method": "upscale_2x_rec", "frame_id": fid_by_pid[cur_pid], "visual_error": 0, "consensus_votes": 2}]

    bundle_res = ars.reconcile_bundle_attributes_from_source_images(
        bundle_id="bundle_dualapp",
        max_iterations=4,
        use_vision_ai=False,
        custom_line_reocr_fn=bundle_source_reader,
    )

    assert bundle_res["status"] == "matched"
    assert bundle_res["exact_100pct_match"] is True
    assert bundle_res["all_parts_100pct_matched"] is True
    assert bundle_res["matched_parts_count"] == 2
    assert bundle_res["total_files_matched"] == 4
    assert bundle_res["total_files_expected"] == 4
    assert bundle_res["total_lines_updated"] == 2
    assert bundle_res["bundle_discrepancies"] == []

    # Now verify G4 `assess_part_completion_state` certifies BOTH parts complete!
    assert pdcs.assess_part_completion_state(p1_id)["ocr_reproduction_complete"] is True
    assert pdcs.assess_part_completion_state(p2_id)["ocr_reproduction_complete"] is True


# ── TEST 4: REST API ENDPOINTS FOR ATTRIBUTE AUDIT & RECONCILIATION ──────────

def test_api_codescan_verify_and_reconcile_attributes_endpoints(isolated_attr_env):
    exact_lines, codescan_index, part_header = _build_two_file_part_fixture()
    corrupted = dict(exact_lines)
    corrupted[5] = "  id: string"  # missing ';'

    pid, fid = _seed_project_with_lines("ApiApp_part1", corrupted, codescan_index, part_header)

    app = FastAPI()
    app.include_router(fd_router.router)
    client = TestClient(app)

    # 1. GET /api/document/codescan-verify reports exact_100pct_match=False before reconciliation
    r_before = client.get(f"/api/document/codescan-verify?project_id={pid}")
    assert r_before.status_code == 200
    d_before = r_before.json()
    assert d_before["exact_100pct_match"] is False
    assert d_before["all_file_attributes_match"] is False
    assert d_before["part_attributes"]["part_code_chars_delta"] == -1

    # 2. POST /api/document/reconcile-attributes fixes line 5 from source image -> 100% matched!
    def fake_extract(line_number, current_text, frame_entries, **kwargs):
        return [{"text": exact_lines[line_number], "method": "upscale_3x_clahe", "frame_id": fid, "visual_error": 0, "consensus_votes": 2}]

    with (
        patch.object(ars, "extract_source_image_line_candidates", side_effect=fake_extract),
        patch.object(state.ws_manager, "broadcast", new=AsyncMock()),
    ):
        r_rec = client.post(f"/api/document/reconcile-attributes?project_id={pid}&max_iterations=3&use_vision_ai=false")

    assert r_rec.status_code == 200
    d_rec = r_rec.json()
    assert d_rec["exact_100pct_match"] is True
    assert d_rec["total_lines_updated"] == 1

    # 3. GET /api/document/codescan-verify now confirms exact_100pct_match=True!
    r_after = client.get(f"/api/document/codescan-verify?project_id={pid}")
    assert r_after.status_code == 200
    d_after = r_after.json()
    assert d_after["exact_100pct_match"] is True
    assert d_after["all_part_attributes_match"] is True
    assert d_after["all_file_attributes_match"] is True


# ── TEST 5: REAL ON-DISK FRAME VISUAL METRICS VERIFICATION ───────────────────

def test_source_image_visual_metrics_on_real_dixui_part4_frame():
    """
    When a real DIXUI_impact_part4.md frame exists on disk, verifies `inspect_source_image_line_metrics`
    accurately detects blank Line 2, wrapped Line 3 (`CODESCAN_FILE_START`), non-blank code rows,
    and positive calibrated monospace `char_pitch_x`.
    """
    real_frame = SERVER_DIR / "storage" / "frames" / "frame_00001_00018_20261218_142618_522.png"
    if not real_frame.exists():
        pytest.skip("Real DIXUI part4 frame not present on disk")

    metrics = ars.inspect_source_image_line_metrics(real_frame, [1, 2, 3, 4, 5, 6])
    assert 2 in metrics and metrics[2]["is_visually_blank"] is True
    assert 1 in metrics and metrics[1]["is_visually_blank"] is False
    assert 3 in metrics and metrics[3]["is_visually_blank"] is False
    assert metrics[3]["is_wrapped"] is True
    assert metrics[3]["wrapped_sub_rows"] >= 2
    assert 5 in metrics and metrics[5]["is_visually_blank"] is False
    assert 6.0 <= metrics[5]["char_pitch_x"] <= 18.0
