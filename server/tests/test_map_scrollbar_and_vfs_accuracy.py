"""
Regression tests for:
  1. Teams right-edge scrollbar thumb dot `•` exclusion across all OCR scanners (`compute_editor_code_x_end`).
  2. Monospace cap-height letter-case verification on JSON lines without `_UNAMBIGUOUS_CAP_LETTERS`
     (e.g. `OrganizationService.ts`, `PartnerService.ts`, `VoiceSignatureService.ts`, `getCarriers.json`,
     `src/entities/Organization`, `src/entities/VoiceSignature`) + `Mocklnsurance` -> `MockInsurance` repair.
  3. Multi-file-type OCR -> Stitcher -> VFS -> AST Validator (`ts_analyzer_worker.mjs`) -> Sandbox IDE conversion:
     3-row wrapped `CODESCAN_FILE_START`, faint dark-mode opening/closing fences (`'json`, `js`, `yml`, `ps1`,
     `'''`, blank dim fences), dotfiles (`.prettierignore`), and syntactic validation for TS/JS/JSON/CSS/YAML/PS1/HTML.
  4. Fresh-part Line-1 Home Guard preventing G3 from saving EOF `4028..4050` as Page 1 and declaring false EOF.
  5. Cross-project isolation preventing global `reproduced_Matrix_main.md` (`src/math.ts`) from leaking into
     a newly created 0-line SQLite project.
  6. Real 44-page `MockInsuranceProviderAdapter_develop_map.md` end-to-end re-OCR & 100% (8/8) integrity audit.
"""

from __future__ import annotations

import asyncio
import copy
import json
import re
import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch

import cv2
import numpy as np
import pytest

SERVER_DIR = Path(__file__).resolve().parent.parent
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

import db  # noqa: E402
from alignment_engine import normalize_bundle_identifier_ocr  # noqa: E402
from dag_nodes.base import DagBlackboard  # noqa: E402
from dag_nodes.markdown_tag_parser_node import (  # noqa: E402
    MarkdownTagParserNode,
    verify_codescan_file_markers_and_metrics,
)
from dag_nodes.sandbox_ide_node import build_vfs_hierarchy_tree  # noqa: E402
from ocr_engine import compute_editor_code_x_end, detect_editor_gutter_geometry  # noqa: E402
from services import state  # noqa: E402
from services.analyzer_bridge import analyzer_bridge  # noqa: E402
from services.bundle_map_parser import parse_bundle_map_markdown  # noqa: E402
from services.file_type_stitcher import (  # noqa: E402
    classify_file_type,
    stitch_and_normalize_lines_by_file_type,
)
from services.map_ocr_engine import (  # noqa: E402
    _verify_monospace_letter_case,
    cross_validate_map_lines_before_parse,
    reconcile_stitched_map_lines_with_schema,
    scan_map_frame_fast,
    score_map_ocr_row,
    validate_bundle_map_integrity,
)
from services.ocr_post_processor import run_pre_compile_ocr_post_process  # noqa: E402
from services.part_decoupled_capture_service import run_decoupled_part_capture_group  # noqa: E402


@pytest.fixture
def isolated_env(tmp_path):
    orig_db_path = db.DB_PATH
    orig_frames_dir = state.FRAMES_DIR
    orig_diag_file = state.DIAGNOSTICS_TRACE_FILE
    orig_captured = copy.deepcopy(state.captured_frames)
    orig_doc = copy.deepcopy(state.document_lines)
    orig_dag = copy.deepcopy(state.dag_state)
    orig_orch = copy.deepcopy(state.orchestration_state)
    orig_tel = copy.deepcopy(state.latest_telemetry)
    orig_mp = copy.deepcopy(state.multipart_bundle_state)
    orig_loop = state.capture_loop_running

    db.close_all_connections()
    db.DB_PATH = tmp_path / "test_map_vfs.db"
    frames_dir = tmp_path / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    state.FRAMES_DIR = frames_dir
    state.DIAGNOSTICS_TRACE_FILE = tmp_path / "project_diagnostics_trace.json"

    db.init_db()
    state.captured_frames.clear()
    state.document_lines.clear()
    state.multipart_bundle_state.clear()
    state.capture_loop_running = True
    state.refresh_dag_state_from_catalog()

    try:
        yield tmp_path
    finally:
        db.close_all_connections()
        db.DB_PATH = orig_db_path
        state.FRAMES_DIR = orig_frames_dir
        state.DIAGNOSTICS_TRACE_FILE = orig_diag_file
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
        state.capture_loop_running = orig_loop


def test_compute_editor_code_x_end_excludes_teams_scrollbar_track():
    # On 1280x1024, Teams scrollbar thumb dot sits at x=1233..1241 while rightmost real wrapped code ends <= 1217
    x_end_1280 = compute_editor_code_x_end(1280, 94, 1.0)
    assert 1218 <= x_end_1280 <= 1230, f"Expected 1218..1230, got {x_end_1280}"

    # On 1920x1080, scrollbar track sits in the right ~54px margin
    x_end_1920 = compute_editor_code_x_end(1920, 94, 1.0)
    assert x_end_1920 == 1866

    # Small synthetic test canvases preserve content width safely
    x_end_small = compute_editor_code_x_end(320, 40, 1.0)
    assert x_end_small >= 300

    # detect_editor_gutter_geometry exposes x_code_end consistently
    blank_dark = np.full((1024, 1280, 3), 31, dtype=np.uint8)
    geom = detect_editor_gutter_geometry(blank_dark, 1.0, 1.0)
    assert geom["x_code_end"] == compute_editor_code_x_end(1280, geom["x_code_start"], 1.0)


def test_normalize_bundle_identifier_ocr_repairs_l_to_I_confusions():
    assert normalize_bundle_identifier_ocr("MocklnsuranceProviderAdapter_develop.md") == "MockInsuranceProviderAdapter_develop.md"
    assert normalize_bundle_identifier_ocr("MocklnsuranceProviderAdapter") == "MockInsuranceProviderAdapter"
    assert normalize_bundle_identifier_ocr("lnsuranceProviderAdapter_partl.md") == "InsuranceProviderAdapter_part1.md"
    # Does not corrupt ordinary English words with legitimate 'l'
    assert normalize_bundle_identifier_ocr("client_module_part2.md") == "client_module_part2.md"


def test_verify_monospace_letter_case_fixes_lines_without_unambiguous_caps():
    # Build a synthetic Teams-calibrated row_diff for `"name": "VoiceSignatureService.ts",`
    # where double quotes `"`, `t`, and capitals `V`, `S`, `S` have top_y=5 while x-height letters have top_y=8.
    target = '"name": "VoiceSignatureService.ts",'
    corrupted = '"name": "Voicesignatureservice.ts",'
    pitch = 11.51
    n = len(target)
    w = int(round(n * pitch + 20))
    row_diff = np.zeros((24, w), dtype=np.uint8)
    x_base = 8.0
    for idx, ch in enumerate(target):
        if ch == " ":
            continue
        x1 = int(round(x_base + idx * pitch + 2))
        x2 = int(round(x_base + (idx + 1) * pitch - 2))
        if ch in ('"', "t", "V", "S", "O", "P", "C"):
            y_top, y_bot = 5, 18
        elif ch == "i":
            y_top, y_bot = 4, 18
        elif ch in (".", ","):
            y_top, y_bot = 16, 19
        else:
            y_top, y_bot = 8, 18
        row_diff[y_top:y_bot, x1:x2] = 180

    fixed = _verify_monospace_letter_case(f"              {corrupted}", row_diff, char_pitch_x=pitch)
    assert fixed == f"              {target}"


def test_cross_validate_repairs_case_drift_from_path():
    lines = {
        1: '  "projectName": "MockInsuranceProviderAdapter",',
        2: '  "path": "src/entities/organization",',
        3: '  "name": "organizationservice.ts",',
        4: '  "startLine": 3515,',
        5: '  "endLine": 3551,',
        6: '  "code_scan_index": {',
        7: '    "#": 60,',
        8: '    "path": "MockInsuranceProviderAdapter/src/entities/Organization/OrganizationService.ts",',
        9: '    "lines": 33,',
        10: '    "bytes": 1241',
        11: '  }',
    }
    out = cross_validate_map_lines_before_parse(lines)
    assert '"path": "src/entities/Organization",' in out[2]
    assert '"name": "OrganizationService.ts",' in out[3]
    assert '"path": "MockInsuranceProviderAdapter/src/entities/Organization/OrganizationService.ts",' in out[8]


def test_multitype_faint_fences_3row_wrap_vfs_and_monaco_validation_e2e(isolated_env):
    """
    Verifies 100% end-to-end fidelity across ALL file types (JSON, TS, JS, YML, YAML, PS1,
    dotfile .prettierignore, CSS, HTML) even when Teams Dark Mode OCR degrades opening/closing
    fences (`'json`, `js`, `yml`, `ps1`, `'''`, blank dim fences), wraps CODESCAN_FILE_START
    across 3 rows, or injects fullwidth punctuation.
    """
    files_spec = [
        (
            "MockInsuranceProviderAdapter/src/responses/partner/getFinancialInstitution.json",
            ".json",
            "{\n  \"result\": {\n    \"code\": 0,\n    \"message\": \"Success\"\n  }\n}",
            "   'json",
            "'''",
            True,  # 3-row wrapped CODESCAN_FILE_START
        ),
        (
            "MockInsuranceProviderAdapter/src/services/VoiceSignatureService.ts",
            ".ts",
            "export const getVoiceStatus = (id: string): string => {\n  return `ok:${id}`;\n};",
            "ts",
            "```",
            False,
        ),
        (
            "MockInsuranceProviderAdapter/scripts/eslint-vso-formatter.js",
            ".js",
            "module.exports = function format(results) {\n  return results.length;\n};",
            "   js",
            "```",
            False,
        ),
        (
            "MockInsuranceProviderAdapter/pipelines/buildOnPR.yml",
            ".yml",
            "trigger:\n  - main\npool:\n  vmImage: 'ubuntu-latest'",
            "yml",
            "~~~",
            False,
        ),
        (
            "MockInsuranceProviderAdapter/pipelines/templates/variables/Release.yaml",
            ".yaml",
            "variables:\n  buildConfiguration: 'Release'\n  nodeVersion: '20.x'",
            "yaml",
            "```",
            False,
        ),
        (
            "MockInsuranceProviderAdapter/pipelines/scripts/npmrcCopy.ps1",
            ".ps1",
            "$src = \"./.npmrc\"\nif (Test-Path $src) {\n  Copy-Item $src \"./dist/.npmrc\"\n}",
            "ps1",
            "```",
            False,
        ),
        (
            "MockInsuranceProviderAdapter/Root/.prettierignore",
            ".prettierignore",
            "dist\nnode_modules\ncoverage",
            "",  # Blank-OCR'd dim bare ``` opening fence
            "",  # Blank-OCR'd dim ``` closing fence
            False,
        ),
        (
            "MockInsuranceProviderAdapter/src/styles/app.css",
            ".css",
            ".card {\n  display: flex;\n  color: #00ff9d;\n}",
            "'css",
            "```",
            False,
        ),
        (
            "MockInsuranceProviderAdapter/public/index.html",
            ".html",
            "<!DOCTYPE html>\n<html>\n  <body><div id=\"root\"></div></body>\n</html>",
            "html",
            "```",
            False,
        ),
    ]

    # Build OCR'd markdown lines with realistic degradations
    doc_lines: dict[int, str] = {}
    ln = 1
    for idx_f, (fpath, ext, body, open_fence_ocr, close_fence_ocr, wrap_3_rows) in enumerate(files_spec, start=1):
        body_lines = body.split("\n")
        b_bytes = len(body.encode("utf-8"))
        b_chars = len(body)
        b_cnt = len(body_lines)

        doc_lines[ln] = f"### {idx_f}. `{fpath}`"
        ln += 1
        start_ln = ln
        if wrap_3_rows:
            # 3-row wrapped CODESCAN_FILE_START (endLine shifts by +2 in unmerged array)
            end_ln = start_ln + 2 + 1 + b_cnt + 2
            doc_lines[ln] = "<!-- CODESCAN_FILE_START"
            ln += 1
            doc_lines[ln] = f'path="{fpath}"'
            ln += 1
            doc_lines[ln] = (
                f'type="{ext}" size="{b_bytes}" lines="{b_cnt}" chars="{b_chars}" '
                f'startLine="{start_ln}" endLine="{end_ln}" -->'
            )
            ln += 1
        else:
            end_ln = start_ln + b_cnt + 3
            doc_lines[ln] = (
                f'<!-- CODESCAN_FILE_START path="{fpath}" type="{ext}" '
                f'size="{b_bytes}" lines="{b_cnt}" chars="{b_chars}" '
                f'startLine="{start_ln}" endLine="{end_ln}" -->'
            )
            ln += 1

        doc_lines[ln] = open_fence_ocr
        ln += 1
        for bl in body_lines:
            # Inject realistic OCR fullwidth punctuation in TS and PS1 to verify file-type stitcher cleans it
            if ext == ".ts" and ";" in bl:
                doc_lines[ln] = bl.replace(";", "\uff1b")
            elif ext == ".ps1" and "(" in bl:
                doc_lines[ln] = bl.replace("(", "\uff08").replace(")", "\uff09")
            else:
                doc_lines[ln] = bl
            ln += 1
        doc_lines[ln] = close_fence_ocr
        ln += 1
        doc_lines[ln] = "<!-- CODESCAN_FILE_END -->"
        ln += 1
        doc_lines[ln] = ""
        ln += 1

    # 1. File-type stitcher normalizes faint fences + fullwidth leaks across every file type
    stitch_rep = stitch_and_normalize_lines_by_file_type(doc_lines)
    assert stitch_rep["lines_modified"] >= 6

    # 2. Extract VFS files with MarkdownTagParser
    max_ln = max(doc_lines.keys())
    md_arr = [str(doc_lines.get(i, "")) for i in range(1, max_ln + 1)]
    ver = verify_codescan_file_markers_and_metrics(
        md_arr,
        self_heal=True,
        recover_wrapped_from_png=False,
        is_part_complete=True,
    )
    vfs_files = ver["vfs_files"]
    assert len(vfs_files) == len(files_spec), f"Expected {len(files_spec)} files, got {len(vfs_files)}"

    for vf, (fpath, ext, body, _, _, _) in zip(vfs_files, files_spec):
        assert vf["content"] == body, f"Content mismatch for {fpath}: {vf['content']!r} != {body!r}"
        assert vf["lines_matches"] is True, f"lines mismatch for {fpath}"
        assert vf["size_matches"] is True, f"size mismatch for {fpath}"
        assert vf["chars_matches"] is True, f"chars mismatch for {fpath}"
        assert vf["markers_paired"] is True, f"unpaired markers for {fpath}"
        assert vf["ext"] == ext, f"ext mismatch for {fpath}: {vf['ext']!r} != {ext!r}"

    # 3. Pre-compile OCR post-processor + hierarchical lineage
    pre = run_pre_compile_ocr_post_process(vfs_files, md_arr)
    assert len(pre["vfs_files"]) == len(files_spec)

    # 4. Real Node.js ts_analyzer_worker validation across ALL 9 file types
    val_res = analyzer_bridge.validate_files_sync(
        vfs_files,
        include_semantic_in_diagnostics=False,
        syntactic_only=True,
    )
    assert val_res["status"] == "ok"
    assert val_res["total_files"] == len(files_spec)
    assert val_res["compilable_files"] == len(files_spec), f"Unexpected diagnostics: {val_res.get('diagnostics')}"
    assert val_res["syntax_errors_count"] == 0

    # 5. VFS hierarchy tree preserves dotfile ext & file_type metadata for Monaco
    tree = build_vfs_hierarchy_tree(vfs_files, {})
    def _find_node(nodes, name):
        for nd in nodes:
            if nd.get("name") == name:
                return nd
            if nd.get("children"):
                hit = _find_node(nd["children"], name)
                if hit:
                    return hit
        return None

    pi_node = _find_node(tree, ".prettierignore")
    assert pi_node is not None
    assert pi_node["ext"] == ".prettierignore"
    assert pi_node["file_type"] == "env_config"
    assert classify_file_type("MockInsuranceProviderAdapter/Root/.prettierignore") == ("env_config", ".prettierignore")

    # 6. Verify YAML, PowerShell, and HTML syntactic error detection works cleanly
    bad_files = [
        {"path": "pipelines/bad.yml", "normalized_path": "pipelines/bad.yml", "ext": ".yml", "content": "steps:\n\t- script: echo hi\n  name: \"unterminated", "start_md_line": 10},
        {"path": "pipelines/bad.ps1", "normalized_path": "pipelines/bad.ps1", "ext": ".ps1", "content": "if ($true) {\n  Write-Host 'missing brace'", "start_md_line": 20},
        {"path": "public/bad.html", "normalized_path": "public/bad.html", "ext": ".html", "content": "<div><!-- unclosed comment</div>", "start_md_line": 30},
    ]
    bad_res = analyzer_bridge.validate_files_sync(bad_files, include_semantic_in_diagnostics=False, syntactic_only=True)
    codes = {d["code"] for d in bad_res.get("diagnostics") or []}
    assert "YAML1001" in codes
    assert "YAML1002" in codes
    assert "PS1003" in codes
    assert "XML1001" in codes


def test_fresh_part_eof_home_guard_prevents_false_page1_eof(isolated_env):
    proj = db.create_project("MockInsuranceProviderAdapter_develop", target_total_lines=4050)
    pid = proj["id"]
    db.activate_project(pid)

    # Create a tiny valid dark PNG
    img = np.full((1024, 1280, 3), 31, dtype=np.uint8)
    ok, buf = cv2.imencode(".png", img)
    assert ok
    png_bytes = bytes(buf.tobytes())

    # Simulate opening a fresh capture while Teams is still stuck at EOF L4028..L4050
    stuck_eof_probe = {
        "ok": True,
        "top_line": 4028,
        "safe_bottom_line": 4050,
        "bottom_line": 4050,
        "visible_visual_rows": 23,
        "wrapped_rows_count": 0,
        "bottom_wrapped_extra_rows": 0,
        "is_zero_gutter_dark_editor": False,
        "gutter_map": [(304.0, 4028), (898.0, 4050)],
        "pitch_y": 27.0,
        "caret_row_idx": 22,
        "caret_zone": "bottom",
        "has_offline_icon": False,
        "viewport_hash": "stuck_eof_hash",
    }

    with (
        patch("services.adb_service.get_active_adb_serial", new=AsyncMock(return_value="mock_serial")),
        patch("services.adb_service.detect_external_display_id", new=AsyncMock(return_value=2)),
        patch("services.adb_service.fetch_current_display_dpi_factor", new=AsyncMock(return_value=(1.0, 220))),
        patch("services.adb_service.capture_external_screenshot", new=AsyncMock(return_value=png_bytes)),
        patch("services.map_ocr_engine.probe_map_gutter_bounds_fast", return_value=stuck_eof_probe),
    ):
        res = asyncio.run(
            run_decoupled_part_capture_group(
                serial="mock_serial",
                project_id=pid,
                display_id=2,
                max_pages=5,
            )
        )

    # MUST NOT save frame_04028_04050 as Page 1 or falsely mark EOF reached!
    assert res["eof_reached"] is False
    assert res["stop_reason"] == "not_at_line_1_on_fresh_capture"
    assert res["frames_captured_this_run"] == 0
    assert db.get_frames(pid) == []


def test_markdown_tag_parser_never_leaks_stale_reproduced_md_into_new_project(isolated_env):
    proj = db.create_project("BrandNewZeroLineProject", target_total_lines=4050)
    pid = proj["id"]
    db.activate_project(pid)
    state.document_lines.clear()

    parser = MarkdownTagParserNode()
    md_lines, sources, _ = parser._load_markdown_lines(DagBlackboard(project_id=pid), pid)
    assert md_lines == [], f"Stale markdown leaked into 0-line SQLite project from {sources}: {md_lines[:3]}"


def test_hydrate_bundle_parts_updates_existing_ocr_typo_row_in_place(isolated_env):
    from services.map_ocr_engine import hydrate_bundle_parts_in_sqlite

    # Seed an existing SQLite row whose folder-OCR name had `l` instead of `I`
    orig = db.create_project(
        name="MocklnsuranceProviderAdapter_develop",
        bundle_id="bundle_mocklnsuranceprovideradapter_develop",
        bundle_name="MocklnsuranceProviderAdapter_develop",
        part_number=1,
        total_parts=1,
        part_file_name="MocklnsuranceProviderAdapter_develop.md",
        target_total_lines=4050,
    )
    orig_id = orig["id"]

    hyd = hydrate_bundle_parts_in_sqlite(
        bundle_id="bundle_mocklnsuranceprovideradapter_develop",
        bundle_name="MockInsuranceProviderAdapter_develop",
        parsed_parts=[
            {
                "part_number": 1,
                "total_parts": 1,
                "file_name": "MockInsuranceProviderAdapter_develop.md",
                "files_in_part": 69,
                "total_project_files": 69,
                "part_size_kb": 111.3,
                "part_size_bytes": 113947,
                "declared_lines": 3430,
                "declared_chars": 113943,
                "expected_markdown_lines": 4050,
                "codescan_index": [
                    {
                        "file_number": 1,
                        "path": "MockInsuranceProviderAdapter/.vscode/launch.json",
                        "normalized_path": "MockInsuranceProviderAdapter/.vscode/launch.json",
                        "short_name": "launch.json",
                        "type": ".json",
                        "size": 340,
                        "lines": 15,
                        "start_line": 3,
                        "end_line": 21,
                    }
                ],
                "directory_structure": {"has_directory_structure": True, "directories": []},
                "p0_verification": {"overall_status": "matched"},
            }
        ],
        recreated_json={"projectName": "MockInsuranceProviderAdapter", "totalParts": 1, "totalProjectFiles": 69},
    )

    assert hyd["created_parts_count"] == 0, "Should hydrate existing row in place, never create duplicate"
    assert hyd["hydrated_parts_count"] == 1
    assert hyd["part_ids"] == [orig_id]
    updated = db.get_project(orig_id)
    assert updated["name"] == "MockInsuranceProviderAdapter_develop"
    assert updated["part_file_name"] == "MockInsuranceProviderAdapter_develop.md"
    assert updated["declared_files_in_part"] == 69
    assert updated["declared_part_lines"] == 3430
    assert updated["declared_part_size_bytes"] == 113947
    assert updated["declared_part_chars"] == 113943
    assert len(updated["codescan_index"]) == 1


def test_real_44_page_mock_insurance_map_reaches_100pct_8of8_and_exact_case():
    frames_dir = SERVER_DIR / "storage" / "frames"
    frames = sorted(
        frames_dir.glob("p0_map_mocklnsuranceprovideradapter_develop_map_md_pg*.png"),
        key=lambda p: int(re.search(r"_pg(\d+)", p.name).group(1)),
    )
    if len(frames) < 44:
        pytest.skip("Real 44-page MockInsuranceProviderAdapter map PNGs not present in local workspace")

    lines_by_num: dict[int, str] = {}
    line_score: dict[int, float] = {}
    map_start_ln = 0
    map_end_ln = 0
    saw_end = False

    for i, fp in enumerate(frames, 1):
        ext = scan_map_frame_fast(
            str(fp),
            fallback_top_line=1 if i == 1 else 0,
            fallback_file_name="MockInsuranceProviderAdapter_develop_map.md",
            frame_id=fp.stem,
            page_index=i,
        )
        if ext.get("has_codescan_map_start") and not map_start_ln:
            map_start_ln = int(ext.get("codescan_map_start_line") or 0)
        if ext.get("has_codescan_map_end"):
            saw_end = True
            map_end_ln = max(map_end_ln, int(ext.get("codescan_map_end_line") or 0))
        for r in ext.get("logical_rows") or []:
            ln = int(r["line_number"])
            txt = str(r.get("text") or "")
            sc = score_map_ocr_row(txt, float(r.get("confidence", 0.95)), bool(r.get("is_bottom_clipped", False)))
            if ln not in lines_by_num or sc >= line_score.get(ln, -99.0):
                lines_by_num[ln] = txt
                line_score[ln] = sc

    lines_by_num = cross_validate_map_lines_before_parse(lines_by_num)
    parsed = parse_bundle_map_markdown(lines_by_num, map_file_name="MockInsuranceProviderAdapter_develop_map.md")
    assert parsed["parse_mode"] == "strict_json", f"parse_mode={parsed['parse_mode']} err={parsed.get('parse_error')}"
    schema = parsed["schema"]
    reconciled = reconcile_stitched_map_lines_with_schema(lines_by_num, schema)
    ocr_lines = [{"line_number": ln, "text": reconciled[ln]} for ln in sorted(reconciled)]
    audit = validate_bundle_map_integrity(
        schema,
        ocr_map_lines=ocr_lines,
        map_start_line=map_start_ln,
        map_end_line=map_end_ln,
        stop_gate_triggered=saw_end,
    )

    assert audit["passed"] is True, f"Audit failed: {audit['discrepancies']}"
    assert audit["integrity_pct"] == 100.0
    assert audit["checks_passed"] == 8 and audit["checks_total"] == 8
    assert schema["projectName"] == "MockInsuranceProviderAdapter"
    assert schema["totalProjectFiles"] == 69
    assert schema["totalLines"] == 3430
    assert schema["totalSizeBytes"] == 113947
    assert schema["totalChars"] == 113943

    # Verify exact PascalCase / camelCase on all 69 files and directories (zero lowercase drift!)
    all_paths = set()
    all_dirs = set()
    all_names = set()
    for pt in schema["parts"]:
        assert pt["fileName"] == "MockInsuranceProviderAdapter_develop.md"
        for dg in pt["directoryStructure"]:
            all_dirs.add(dg["path"])
            for f_obj in dg["files"]:
                all_names.add(f_obj["name"])
                all_paths.add(f_obj["code_scan_index"]["path"])

    assert "OrganizationService.ts" in all_names
    assert "PartnerService.ts" in all_names
    assert "VoiceSignatureService.ts" in all_names
    assert "getOrganizationInfo.json" in all_names
    assert "getCarriers.json" in all_names
    assert "src/entities/Organization" in all_dirs
    assert "src/entities/VoiceSignature" in all_dirs
    assert "MockInsuranceProviderAdapter/src/services/VoiceSignatureService.ts" in all_paths
    assert "MockInsuranceProviderAdapter/src/services/OrganizationService.ts" in all_paths
    assert "MockInsuranceProviderAdapter/src/services/PartnerService.ts" in all_paths
