"""
Recursive end-to-end automated regression suite for Single-Markdown ("No Parts") exports
containing embedded `.md` files (e.g. `Analyzer_12-23-05` with `prompts.md` + `prompts_map.md`).

Verifies every stage and every user trigger without touching production SQLite or frames:
  1. CV folder detection (`scan_folder_markdown_files_cv`) & `predetermine_bundle_from_folder_screenshot`
     on single-file folders (`prompts.md` + `prompts_map.md`, no `_part#` suffix) — proving no `time` NameError
     and proper `part_number=1` assignment on both `files` and `part_files`.
  2. `_map.md` JSON parsing & integrity validation across ALL 3 single-file schema variants:
       - Standard `totalParts: 1` with `parts: [{ fileName: "prompts.md", ... }]`
       - Flat "no parts" JSON (NO `parts` array; top-level `fileName` + `directoryStructure`)
       - Flat `files: [...]` list without `parts` or `directoryStructure`
  3. Teams opening logic for `prompts_map.md` (`open_bundle_map_file_in_teams`) and single-file
     `prompts.md` (`open_specific_bundle_part_in_teams` / `select_and_open_next_markdown_part`).
  4. All 4 UI entry points (`+ New` / `auto-create-and-run`, `Bundle & Map Detect` / `G1 Play`,
     and `Run Pipeline` when detached or viewing a new bundle folder), verifying:
       - Existing projects (`InsuranceApp_impact_part8`) are NEVER overwritten or corrupted.
       - Multi-session isolation (a cancelled default session cannot cancel Session 2's `+ New` run).
       - New single-file project `prompts` (`prompts.md`, `total_parts=1`) is created, hydrated from
         `prompts_map.md`, and activated cleanly.
  5. Full G4 File-Type Stitching + G5 `MarkdownTagParserNode` + `AstCompilerValidatorNode` (`ts_analyzer_worker.mjs`)
     reproducing embedded `.md` files (`type=".md"`) containing numbered headings (`## 1.`, `### 1.`),
     horizontal rules (`---`), and nested triple-backtick code blocks inside both 3-backtick and 4-backtick fences!
"""

import asyncio
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

import cv2
import numpy as np
import pytest

SERVER_DIR = Path(__file__).resolve().parents[1]
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

import db
from dag_nodes.ast_compiler_validator_node import _ts_worker_client
from dag_nodes.base import DagBlackboard
from dag_nodes.markdown_tag_parser_node import MarkdownTagParserNode, verify_codescan_file_markers_and_metrics
from dag_nodes.part_metadata_scan_node import PartMetadataScanNode
from services import state
from services.bundle_map_parser import (
    build_recreated_map_json,
    parse_bundle_map_markdown,
    render_stitched_map_markdown,
)
from services.file_type_stitcher import (
    resolve_line_file_type_map,
    stitch_and_normalize_lines_by_file_type,
    verify_part_target_assurance,
)
from services.map_ocr_engine import validate_bundle_map_integrity
from services.session_manager import reset_current_session_id, session_manager, set_current_session_id


def _build_realistic_prompts_bundle() -> Tuple[str, Dict[str, Any], Dict[str, Any], Dict[str, Any], Dict[str, str]]:
    """
    Builds a deterministic single-file `prompts.md` containing 3 embedded `.md` files
    (with nested ```json / ```ts fences, numbered headings `## 1.` / `### 1.`, and `---` dividers),
    plus 3 matching `prompts_map.md` JSON schema variants:
      1. standard_parts_schema (`totalParts: 1`, `parts: [...]`)
      2. flat_no_parts_dir_schema (NO `parts` array, top-level `directoryStructure`)
      3. flat_files_only_schema (NO `parts` array, NO `directoryStructure`, top-level `files: [...]`)
    """
    embedded_files: List[Tuple[str, str, str, int]] = [
        (
            "prompts/system_prompt.md",
            "prompts",
            "\n".join([
                "# System Prompt",
                "",
                "## 1. Objective",
                "Extract structured data accurately without omitting sections.",
                "",
                "### 1. Output JSON Contract",
                "```json",
                "{",
                '  "status": "ok",',
                '  "items": []',
                "}",
                "```",
                "",
                "---",
                "",
                "### 2. Verification Rules",
                "- Always preserve exact indentation.",
                "- Never truncate after nested code fences.",
            ]),
            4,  # 4-backtick outer fence (CommonMark standard for nested ``` blocks)
        ),
        (
            "prompts/code_review.md",
            "prompts",
            "\n".join([
                "# Code Review Prompt",
                "",
                "### 1. Checklist",
                "Inspect TypeScript snippets like:",
                "```ts",
                "export const verify = (ok: boolean): string => (ok ? 'pass' : 'fail');",
                "```",
                "",
                "### 2. Final Decision",
                "Return `APPROVE` or `REQUEST_CHANGES`.",
            ]),
            3,  # 3-backtick outer fence containing nested 3-backtick fence!
        ),
        (
            "README.md",
            "Root",
            "\n".join([
                "# Prompts Pack",
                "",
                "## 1. Overview",
                "Single-markdown bundle containing reusable `.md` prompt definitions.",
            ]),
            3,
        ),
    ]

    md_lines: List[str] = []
    dir_groups: Dict[str, List[Dict[str, Any]]] = {}
    flat_files_list: List[Dict[str, Any]] = []
    expected_contents: Dict[str, str] = {}

    total_src_lines = 0
    total_src_bytes = 0
    total_src_chars = 0

    for idx_f, (fpath, dpath, content, fence_ticks) in enumerate(embedded_files, start=1):
        expected_contents[fpath] = content
        c_lines = content.split("\n")
        n_lines = len(c_lines)
        n_bytes = len(content.encode("utf-8"))
        n_chars = len(content)
        total_src_lines += n_lines
        total_src_bytes += n_bytes
        total_src_chars += n_chars

        md_lines.append(f"### {idx_f}. `{fpath}`")
        md_lines.append("")
        start_line = len(md_lines) + 1
        # start_line (tag), start_line+1 (open fence), code lines (n_lines), close fence (+1), end tag (+1)
        end_line = start_line + 1 + n_lines + 2
        md_lines.append(
            f'<!-- CODESCAN_FILE_START path="{fpath}" type=".md" size="{n_bytes}" '
            f'lines="{n_lines}" chars="{n_chars}" startLine="{start_line}" endLine="{end_line}" -->'
        )
        fence = "`" * fence_ticks
        md_lines.append(f"{fence}md")
        md_lines.extend(c_lines)
        md_lines.append(fence)
        md_lines.append("<!-- CODESCAN_FILE_END -->")
        assert len(md_lines) == end_line
        md_lines.append("")
        md_lines.append("---")
        md_lines.append("")

        short_name = Path(fpath).name
        file_obj = {
            "name": short_name,
            "startLine": start_line,
            "endLine": end_line,
            "code_scan_index": {
                "#": idx_f,
                "path": fpath,
                "lines": n_lines,
                "bytes": n_bytes,
            },
        }
        dir_groups.setdefault(dpath, []).append(file_obj)
        flat_files_list.append({
            "#": idx_f,
            "name": short_name,
            "path": fpath,
            "startLine": start_line,
            "endLine": end_line,
            "lines": n_lines,
            "bytes": n_bytes,
        })

    prompts_md = "\n".join(md_lines)
    dir_structure = [{"path": dp, "files": fl} for dp, fl in dir_groups.items()]
    part_file_bytes = len(prompts_md.encode("utf-8"))

    standard_schema: Dict[str, Any] = {
        "schemaVersion": "1.0",
        "projectName": "prompts",
        "generatedBy": "Analyzer",
        "generatedAt": "2026-12-23T17:00:00Z",
        "totalParts": 1,
        "totalProjectFiles": len(embedded_files),
        "totalSize": f"{total_src_bytes / 1024.0:.2f} KB",
        "totalSizeBytes": total_src_bytes,
        "totalPartFileBytes": part_file_bytes,
        "totalLines": total_src_lines,
        "totalChars": total_src_chars,
        "parts": [
            {
                "fileName": "prompts.md",
                "part": "1 of 1",
                "partIndex": 1,
                "totalParts": 1,
                "filesInPart": len(embedded_files),
                "totalProjectFiles": len(embedded_files),
                "partSize": f"{total_src_bytes / 1024.0:.2f} KB",
                "partSizeBytes": total_src_bytes,
                "partFileBytes": part_file_bytes,
                "partTotalLines": total_src_lines,
                "partTotalChars": total_src_chars,
                "directoryStructure": dir_structure,
            }
        ],
    }

    # Flat single-file ("no parts") schema — NO `parts` key!
    flat_no_parts_schema: Dict[str, Any] = {
        "schemaVersion": "1.0",
        "projectName": "prompts",
        "fileName": "prompts.md",
        "generatedBy": "Analyzer",
        "generatedAt": "2026-12-23T17:00:00Z",
        "totalProjectFiles": len(embedded_files),
        "totalSize": f"{total_src_bytes / 1024.0:.2f} KB",
        "totalSizeBytes": total_src_bytes,
        "totalPartFileBytes": part_file_bytes,
        "totalLines": total_src_lines,
        "totalChars": total_src_chars,
        "directoryStructure": dir_structure,
    }

    # Flat single-file schema with flat `files: [...]` list (no `parts`, no `directoryStructure`)
    flat_files_only_schema: Dict[str, Any] = {
        "schemaVersion": "1.0",
        "projectName": "prompts",
        "outputFile": "prompts.md",
        "generatedBy": "Analyzer",
        "totalFiles": len(embedded_files),
        "totalSizeBytes": total_src_bytes,
        "totalLines": total_src_lines,
        "totalChars": total_src_chars,
        "files": flat_files_list,
    }

    return prompts_md, standard_schema, flat_no_parts_schema, flat_files_only_schema, expected_contents


def _render_synthetic_single_file_folder_image() -> np.ndarray:
    """Renders a realistic dark-mode Teams folder screenshot for `Analyzer_12-23-05`
    containing `prompts.md` (59.19 KB) and `prompts_map.md` (2.93 KB)."""
    img = np.full((1024, 1280, 3), (31, 31, 31), dtype=np.uint8)
    # Teams window header + folder name
    cv2.putText(img, "Teams", (42, 72), cv2.FONT_HERSHEY_SIMPLEX, 0.75, (235, 235, 235), 2, cv2.LINE_AA)
    cv2.putText(img, "Analyzer_12-23-05", (110, 148), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (245, 245, 245), 2, cv2.LINE_AA)
    # Row 1: prompts.md
    cv2.putText(img, "prompts.md", (110, 238), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (242, 242, 242), 2, cv2.LINE_AA)
    cv2.putText(img, "59.19 KB, Modified by Ryan, Joseph on 12/23/26", (110, 266), cv2.FONT_HERSHEY_SIMPLEX, 0.52, (165, 165, 165), 1, cv2.LINE_AA)
    # Row 2: prompts_map.md
    cv2.putText(img, "prompts_map.md", (110, 326), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (242, 242, 242), 2, cv2.LINE_AA)
    cv2.putText(img, "2.93 KB, Modified by Ryan, Joseph on 12/23/26", (110, 354), cv2.FONT_HERSHEY_SIMPLEX, 0.52, (165, 165, 165), 1, cv2.LINE_AA)
    return img


@pytest.fixture()
def isolated_env(tmp_path, monkeypatch):
    """Isolates SQLite DB, FRAMES_DIR, bundle_maps, and session manager into tmp_path."""
    test_db = tmp_path / "data" / "single_md_test.db"
    test_frames = tmp_path / "frames"
    test_exports = tmp_path / "exports"
    test_db.parent.mkdir(parents=True, exist_ok=True)
    test_frames.mkdir(parents=True, exist_ok=True)
    test_exports.mkdir(parents=True, exist_ok=True)

    monkeypatch.setattr(db, "DB_PATH", test_db)
    monkeypatch.setattr(db, "DATA_DIR", test_db.parent)
    monkeypatch.setattr(db, "EXPORTS_DIR", test_exports)
    if hasattr(db, "_thread_local") and hasattr(db._thread_local, "conn"):
        try:
            db._thread_local.conn.close()
        except Exception:
            pass
        db._thread_local.conn = None
    db.init_db()

    monkeypatch.setattr(state, "FRAMES_DIR", test_frames)
    # Clear any cached sessions from prior tests cleanly
    old_sessions = dict(session_manager._sessions)
    session_manager._sessions.clear()
    session_manager._sessions["default"] = session_manager.create_session(name="Primary Session") if False else session_manager.get_session("default")

    yield {
        "db_path": test_db,
        "frames_dir": test_frames,
        "exports_dir": test_exports,
    }

    if hasattr(db, "_thread_local") and hasattr(db._thread_local, "conn"):
        try:
            db._thread_local.conn.close()
        except Exception:
            pass
        db._thread_local.conn = None
    session_manager._sessions.clear()
    session_manager._sessions.update(old_sessions)


def test_single_file_folder_cv_detection_sets_part_number_and_map():
    """Verifies CV detection on `Analyzer_12-23-05` containing `prompts.md` + `prompts_map.md`."""
    from services.ui_automator_service import scan_folder_markdown_files_cv

    img = _render_synthetic_single_file_folder_image()
    res = scan_folder_markdown_files_cv(img)

    assert res["is_folder_view"] is True
    assert res["is_tech_stack_subfolder"] is False
    assert res["tech_stack_folder"] == ""
    assert res["map_file"] is not None
    assert res["map_file"]["file_name"].lower() == "prompts_map.md"
    assert res["total_parts"] == 1
    assert len(res["predetermined_parts"]) == 1
    assert res["predetermined_parts"][0]["file_name"].lower() == "prompts.md"
    assert res["predetermined_parts"][0]["part_number"] == 1
    # Critical regression check: `files` list entry for `prompts.md` must ALSO have part_number=1
    non_map_files = [f for f in res["files"] if not f.get("is_map_file")]
    assert len(non_map_files) == 1
    assert non_map_files[0]["file_name"].lower() == "prompts.md"
    assert non_map_files[0]["part_number"] == 1


@pytest.mark.parametrize("schema_kind", ["standard_1_part", "flat_no_parts_dir", "flat_files_only"])
def test_bundle_map_parser_handles_all_single_file_no_parts_schemas(schema_kind):
    """Verifies parse_bundle_map_markdown + validate_bundle_map_integrity on all 3 single-file JSON shapes."""
    _, std_schema, flat_dir_schema, flat_files_schema, _ = _build_realistic_prompts_bundle()
    schema_obj = {
        "standard_1_part": std_schema,
        "flat_no_parts_dir": flat_dir_schema,
        "flat_files_only": flat_files_schema,
    }[schema_kind]

    map_md = (
        "# prompts (Bundle Map)\n\n"
        "<!-- CODESCAN_MAP_START -->\n"
        "```json\n"
        + json.dumps(schema_obj, indent=2)
        + "\n```\n"
        "<!-- CODESCAN_MAP_END -->\n"
    )
    parsed = parse_bundle_map_markdown(map_md, map_file_name="prompts_map.md")

    assert parsed["success"] is True, f"Failed for {schema_kind}: {parsed.get('error')}"
    assert parsed["total_parts"] == 1
    assert parsed["total_project_files"] == 3
    assert len(parsed["parts"]) == 1

    pt = parsed["parts"][0]
    assert pt["part_number"] == 1
    assert pt["total_parts"] == 1
    assert pt["file_name"] == "prompts.md", f"Expected 'prompts.md', got {pt['file_name']}"
    assert pt["files_in_part"] == 3
    assert len(pt["codescan_index"]) == 3
    assert [e["type"] for e in pt["codescan_index"]] == [".md", ".md", ".md"]

    recreated = build_recreated_map_json(
        project_name="prompts",
        parts=parsed["parts"],
        raw_schema=parsed["schema"],
    )
    ocr_lines = [{"line_number": i, "text": ln} for i, ln in enumerate(map_md.splitlines(), start=1)]
    audit = validate_bundle_map_integrity(
        recreated,
        ocr_map_lines=ocr_lines,
        map_start_line=parsed["map_start_line"],
        map_end_line=parsed["map_end_line"],
        stop_gate_triggered=True,
    )
    assert audit["passed"] is True, f"Audit failed for {schema_kind}: {audit['discrepancies']}"


def test_open_single_file_prompts_md_and_map_in_teams(monkeypatch):
    """Verifies `open_bundle_map_file_in_teams` and `open_specific_bundle_part_in_teams` work on
    single-file folders (`prompts.md` + `prompts_map.md`) without requiring `_part#` suffixes."""
    from services import ui_automator_service as uas

    folder_img = _render_synthetic_single_file_folder_image()
    ok_enc, enc_buf = cv2.imencode(".png", folder_img)
    assert ok_enc
    folder_bytes = enc_buf.tobytes()

    tapped_coords: List[Tuple[int, int]] = []
    editor_open = {"active": False, "file_name": ""}

    async def fake_capture(serial, disp_id, actions=None, ensure_auth=True):
        if editor_open["active"]:
            # Dark non-folder editor image
            ed_img = np.full((1024, 1280, 3), (24, 24, 24), dtype=np.uint8)
            cv2.putText(ed_img, editor_open["file_name"], (90, 92), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (240, 240, 240), 2)
            cv2.putText(ed_img, "B I S H1 </>", (90, 148), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (210, 210, 210), 1)
            _, b = cv2.imencode(".png", ed_img)
            return b.tobytes(), ed_img
        return folder_bytes, folder_img

    async def fake_adb(cmd, serial=None, timeout=2.5):
        import re
        m = re.search(r"tap\s+(\d+)\s+(\d+)", cmd)
        if m:
            tx, ty = int(m.group(1)), int(m.group(2))
            tapped_coords.append((tx, ty))
            # Row 2 (~y=320) is prompts_map.md; Row 1 (~y=231) is prompts.md
            if ty > 280:
                editor_open.update({"active": True, "file_name": "prompts_map.md"})
            else:
                editor_open.update({"active": True, "file_name": "prompts.md"})
        return {"status": "ok", "stdout": ""}

    async def fake_prepare(serial=None, display_id=None):
        return {"status": "success", "file_name": editor_open["file_name"], "actions": ["prepared editor"]}

    async def fake_exit(serial=None, display_id=None):
        editor_open.update({"active": False, "file_name": ""})
        return {"status": "success", "folder_scan": uas.scan_folder_markdown_files_cv(folder_img), "actions": ["exited"]}

    async def fake_ext_shot(serial=None, **kwargs):
        b, _ = await fake_capture(serial, 4)
        return b

    monkeypatch.setattr(uas, "_capture_decoded_frame", fake_capture)
    monkeypatch.setattr(uas, "run_adb_shell", fake_adb)
    monkeypatch.setattr(uas, "prepare_markdown_editor_window", fake_prepare)
    monkeypatch.setattr(uas, "exit_markdown_to_folder_list", fake_exit)
    monkeypatch.setattr(uas, "capture_external_screenshot", fake_ext_shot)
    monkeypatch.setattr(uas, "get_active_adb_serial", lambda s=None: asyncio.sleep(0, result="REAL_PIXEL8_SERIAL"))
    monkeypatch.setattr(uas, "detect_external_display_id", lambda s=None: asyncio.sleep(0, result=4))
    monkeypatch.setattr(uas, "_ensure_teams_authenticated_if_needed", lambda s, d, snap, act: asyncio.sleep(0, result=snap))

    # 1. Open prompts_map.md from folder list
    res_map = asyncio.run(
        uas.open_bundle_map_file_in_teams(
            serial="REAL_PIXEL8_SERIAL",
            display_id=4,
            target_map_file_name="prompts_map.md",
            base_prefix="prompts",
            ensure_editor_ready=True,
        )
    )
    assert res_map["success"] is True, res_map
    assert res_map["opened_file_name"] == "prompts_map.md"

    # 2. Switch from open prompts_map.md -> open single-file `prompts.md` (NO `_part1` suffix!)
    res_part = asyncio.run(
        uas.open_specific_bundle_part_in_teams(
            serial="REAL_PIXEL8_SERIAL",
            display_id=4,
            target_part_number=1,
            target_file_name="prompts.md",
            base_prefix="prompts",
            ensure_editor_ready=True,
        )
    )
    assert res_part["success"] is True, res_part
    assert res_part["opened_file_name"] == "prompts.md"

    # 3. Calling again when `prompts.md` is ALREADY open recognizes it immediately without exiting!
    monkeypatch.setattr(
        "alignment_engine.detect_teams_markdown_alignment",
        lambda img: {"file_name": "prompts.md", "is_map_file": False},
    )
    res_already = asyncio.run(
        uas.open_specific_bundle_part_in_teams(
            serial="REAL_PIXEL8_SERIAL",
            display_id=4,
            target_part_number=1,
            target_file_name="prompts.md",
            base_prefix="prompts",
            ensure_editor_ready=True,
        )
    )
    assert res_already["success"] is True
    assert res_already["already_open"] is True
    assert res_already["opened_file_name"] == "prompts.md"


def test_all_four_triggers_create_single_file_project_without_corrupting_existing(isolated_env, monkeypatch):
    """
    Tests ALL 4 user entry points while `InsuranceApp_impact_part8` is pre-existing and active:
      1. `+ New` (`POST /api/projects/auto-create-and-run` via handler) on Session 2 while default session had cancel flag
      2. `Bundle & Map Detect` / `G1 Play` (`execute_dag_group_markdown_file_change`) while `InsuranceApp_impact_part8` active
      3. `Run Pipeline` (`start_dag_loop`) when detached (`active_project is None`)
      4. `Run Pipeline` (`start_dag_loop`) when `InsuranceApp_impact_part8` (0 frames) is active & live screen is `Analyzer_12-23-05`
    """
    from routers import dag_helpers, orchestration, projects as projects_router
    from services import ui_automator_service as uas

    _, _, flat_no_parts_schema, _, _ = _build_realistic_prompts_bundle()
    prompts_map_md = (
        "# prompts (Bundle Map)\n\n"
        "<!-- CODESCAN_MAP_START -->\n"
        "```json\n"
        + json.dumps(flat_no_parts_schema, indent=2)
        + "\n```\n"
        "<!-- CODESCAN_MAP_END -->\n"
    )
    folder_img = _render_synthetic_single_file_folder_image()
    _, enc_buf = cv2.imencode(".png", folder_img)
    folder_bytes = enc_buf.tobytes()

    # Seed pre-existing project `InsuranceApp_impact_part8`
    ins_proj = db.create_project(
        name="InsuranceApp_impact_part8",
        description="Existing project that must NEVER be overwritten",
        target_total_lines=934,
        bundle_id="bundle_insuranceapp_impact",
        bundle_name="InsuranceApp_impact",
        part_number=8,
        total_parts=8,
        part_file_name="InsuranceApp_impact_part8.md",
    )
    ins_pid = ins_proj["id"]

    # Patch ADB/device functions so predetermine_bundle_from_folder_screenshot executes its REAL implementation
    # (including `run_started_at = time.monotonic()`!) against our synthetic `Analyzer_12-23-05` screenshot.
    async def fake_capture_dec(serial, disp_id, actions=None, ensure_auth=True):
        return folder_bytes, folder_img

    async def fake_inspect_map_retry(**kwargs):
        parsed = parse_bundle_map_markdown(prompts_map_md, map_file_name="prompts_map.md")
        return {
            **parsed,
            "success": True,
            "map_file_name": "prompts_map.md",
            "map_frames_captured": 1,
            "map_frames": [{"page_index": 1, "frame_id": "p0_map_prompts_pg1", "top_line": 1, "bottom_line": 50}],
            "ocr_map_lines": [{"line_number": i, "text": ln} for i, ln in enumerate(prompts_map_md.splitlines(), start=1)],
            "stitched_markdown": prompts_map_md,
            "stop_gate_triggered": True,
            "stop_gate_reason": "codescan_map_end_reached",
            "attempts": 1,
        }

    async def fake_open_map(**kwargs):
        return {"status": "success", "success": True, "opened_file_name": "prompts_map.md", "actions": []}

    async def fake_open_part(**kwargs):
        return {"status": "success", "success": True, "opened_file_name": kwargs.get("target_file_name") or "prompts.md", "actions": []}

    async def fake_init_group(**kwargs):
        return {"status": "success", "total_lines": 56}

    started_loops: List[Dict[str, Any]] = []

    async def fake_start_loop_inner(payload=None):
        started_loops.append(dict(payload or {}))
        return {"status": "started", "execution_mode": "decoupled_burst"}

    monkeypatch.setattr(uas, "_capture_decoded_frame", fake_capture_dec)
    monkeypatch.setattr(uas, "get_active_adb_serial", lambda s=None: asyncio.sleep(0, result="TEST_PIXEL8"))
    monkeypatch.setattr(uas, "detect_external_display_id", lambda s=None: asyncio.sleep(0, result=4))
    monkeypatch.setattr(uas, "open_bundle_map_file_in_teams", fake_open_map)
    monkeypatch.setattr(uas, "inspect_bundle_map_with_retry", fake_inspect_map_retry)
    monkeypatch.setattr(uas, "open_specific_bundle_part_in_teams", fake_open_part)
    monkeypatch.setattr(uas, "scan_existing_map_frames_from_disk", lambda **kw: asyncio.sleep(0, result=None))
    monkeypatch.setattr(dag_helpers, "get_active_adb_serial", lambda s=None: asyncio.sleep(0, result="TEST_PIXEL8"))
    monkeypatch.setattr(dag_helpers, "detect_external_display_id", lambda s=None: asyncio.sleep(0, result=4))
    monkeypatch.setattr(dag_helpers, "execute_dag_group_initialize", fake_init_group)
    monkeypatch.setattr(orchestration, "get_active_adb_serial", lambda s=None: asyncio.sleep(0, result="TEST_PIXEL8"))
    monkeypatch.setattr(orchestration, "capture_external_screenshot", lambda *a, **kw: asyncio.sleep(0, result=folder_bytes))

    # ── TRIGGER 1: `+ New` on Session 2 while default session had stale `_FULL_PIPELINE_CANCEL_REQUESTED = True` ──
    orig_start_dag_loop = orchestration.start_dag_loop
    dag_helpers._FULL_PIPELINE_CANCEL_REQUESTED = True
    sess2 = session_manager.create_new_session(name="Session 2")
    tok = set_current_session_id(sess2.session_id)
    try:
        # Activate InsuranceApp_impact_part8 in Session 2 first
        db.activate_project(ins_pid)
        monkeypatch.setattr(orchestration, "start_dag_loop", fake_start_loop_inner)

        res_new = asyncio.run(
            projects_router.auto_create_project_and_run_full_dag({
                "async_run": False,
                "abort_active_scan": True,
                "strict_new_project": True,
            })
        )
        assert res_new["status"] == "success", f"+ New failed: {res_new}"
        created_proj = res_new["project"]
        assert created_proj is not None
        assert created_proj["id"] != ins_pid
        assert created_proj["name"] == "prompts"
        assert created_proj["part_file_name"] == "prompts.md"
        assert created_proj["bundle_id"] == "bundle_prompts"
        assert created_proj["total_parts"] == 1
        assert len(created_proj.get("codescan_index") or []) == 3
        assert len(started_loops) == 1

        # Verify InsuranceApp_impact_part8 is 100% intact & uncorrupted!
        ins_after = db.get_project(ins_pid)
        assert ins_after is not None
        assert ins_after["bundle_id"] == "bundle_insuranceapp_impact"
        assert ins_after["part_file_name"] == "InsuranceApp_impact_part8.md"
        assert ins_after["target_total_lines"] == 934
        assert len(ins_after.get("codescan_index") or []) == 0

        # Verify bundle_prompts_map.json snapshot was written
        snap_path = isolated_env["db_path"].parent / "bundle_maps" / "bundle_prompts_map.json"
        assert snap_path.exists()
        snap_data = json.loads(snap_path.read_text(encoding="utf-8"))
        assert snap_data["map_file_name"] == "prompts_map.md"
        assert snap_data["total_parts"] == 1
        assert snap_data["total_project_files"] == 3

        # ── TRIGGER 2: `Bundle & Map Detect` / `G1 Play` while `InsuranceApp_impact_part8` is selected ──
        # Delete the prompts project first so G1 must recreate it cleanly from scratch!
        db.delete_project(created_proj["id"])
        db.activate_project(ins_pid)
        assert db.get_active_project()["id"] == ins_pid

        res_g1 = asyncio.run(
            dag_helpers.execute_dag_group_markdown_file_change(
                serial="TEST_PIXEL8",
                display_id=4,
                mode="scan_folder",
                reopen_editor=False,
                force_rescan=True,
                payload={"inspect_part_contents": True},
            )
        )
        assert res_g1["status"] == "success", f"G1 / Bundle Detect failed: {res_g1}"
        active_after_g1 = db.get_active_project()
        assert active_after_g1 is not None
        assert active_after_g1["id"] != ins_pid
        assert active_after_g1["part_file_name"] == "prompts.md"
        assert active_after_g1["bundle_id"] == "bundle_prompts"
        assert len(active_after_g1.get("codescan_index") or []) == 3
        # InsuranceApp still untouched
        assert db.get_project(ins_pid)["part_file_name"] == "InsuranceApp_impact_part8.md"
        assert len(db.get_project(ins_pid).get("codescan_index") or []) == 0
    finally:
        reset_current_session_id(tok)
        dag_helpers._FULL_PIPELINE_CANCEL_REQUESTED = False

    # ── TRIGGER 3 & 4: `Run Pipeline` (`start_dag_loop`) when detached OR when 0-frame unrelated project is active ──
    monkeypatch.setattr(orchestration, "start_dag_loop", orig_start_dag_loop)
    monkeypatch.setattr(orchestration, "get_active_adb_serial", lambda s=None: asyncio.sleep(0, result="TEST_PIXEL8"))
    monkeypatch.setattr(orchestration, "capture_external_screenshot", lambda *a, **kw: asyncio.sleep(0, result=folder_bytes))

    launched_auto_calls: List[Dict[str, Any]] = []

    def fake_launch_auto(**kwargs):
        launched_auto_calls.append(kwargs)
        return {"status": "started", "pipeline": "auto_new_project_full_dag", "running": True}

    monkeypatch.setattr(dag_helpers, "launch_auto_new_project_full_pipeline_background", fake_launch_auto)

    sess3 = session_manager.create_new_session(name="Session 3")
    tok3 = set_current_session_id(sess3.session_id)
    try:
        # 3a. Detached session (`active_project is None`) via real abort_active_scan -> clicking Run Pipeline routes to auto-new-project!
        asyncio.run(dag_helpers.abort_active_scan(detach_project=True, reason="test detach"))
        assert db.get_active_project() is None
        res_run_detached = asyncio.run(orchestration.start_dag_loop({"force_fresh_run": True}))
        assert res_run_detached["status"] == "started"
        assert res_run_detached["pipeline"] == "auto_new_project_full_dag"
        assert len(launched_auto_calls) == 1

        # 3b. Active 0-frame unrelated project (`InsuranceApp_impact_part8`) + live screen showing `Analyzer_12-23-05`
        db.activate_project(ins_pid)
        assert db.get_active_project()["id"] == ins_pid
        res_run_folder = asyncio.run(orchestration.start_dag_loop({"force_fresh_run": True}))
        assert res_run_folder["status"] == "started"
        assert res_run_folder["pipeline"] == "auto_new_project_full_dag"
        assert len(launched_auto_calls) == 2
        assert launched_auto_calls[-1]["payload"]["strict_new_project"] is True
        assert ins_pid in launched_auto_calls[-1]["payload"]["protected_project_ids"]
    finally:
        reset_current_session_id(tok3)


def test_embedded_markdown_files_reproduce_verbatim_with_nested_fences_and_headings(isolated_env):
    """
    Full G4 + G5 reproduction test on `prompts.md` containing 3 embedded `.md` files with:
      - Numbered markdown headings (`## 1. Objective`, `### 1. Output JSON Contract`, `### 2. Rules`)
      - Nested triple-backtick code fences (```json ... ``` and ```ts ... ```) inside BOTH 4-backtick and 3-backtick blocks
      - Markdown horizontal rules (`---`) inside the embedded `.md` content
    Proves 100% exact line/char/byte reproduction, 0-mismatch target assurance, and 0 AST errors!
    """
    prompts_md, std_schema, _, _, expected_contents = _build_realistic_prompts_bundle()
    map_md = render_stitched_map_markdown(std_schema, project_name="prompts")
    parsed_map = parse_bundle_map_markdown(map_md, map_file_name="prompts_map.md")
    pt_meta = parsed_map["parts"][0]

    # Create hydrated SQLite project for `prompts.md`
    proj = db.create_project(
        name="prompts",
        description="Single-File Bundle (prompts.md)",
        target_total_lines=len(prompts_md.splitlines()),
        bundle_id="bundle_prompts",
        bundle_name="prompts",
        part_number=1,
        total_parts=1,
        part_file_name="prompts.md",
    )
    pid = proj["id"]
    db.update_project_part_header_details(pid, pt_meta, update_target_lines=False)
    db.update_project_directory_structure(pid, pt_meta["directory_structure"])
    db.update_project_codescan_index(pid, pt_meta["codescan_index"], merge=False)

    # Populate state.document_lines + DB document_lines
    raw_lines = prompts_md.splitlines()
    doc_map: Dict[int, Any] = {}
    state.document_lines.clear()
    for ln_i, ln_txt in enumerate(raw_lines, start=1):
        ml = state.MasterLine(ln_txt, line_number=ln_i, gutter_number=ln_i, confidence=0.99)
        doc_map[ln_i] = ml
        state.document_lines[ln_i] = ml
    db.save_document_lines(pid, {ln: {"text": txt} for ln, txt in enumerate(raw_lines, start=1)})

    # 1. G4 File-Type Stitching must NOT corrupt nested fences or misclassify inner `### 1.` headings
    proj_fresh = db.get_project(pid)
    lmap = resolve_line_file_type_map(doc_map, project=proj_fresh)
    # Verify inner `### 1. Output JSON Contract` is NOT treated as an outer wrapper heading
    inner_hdr_ln = next(i for i, t in enumerate(raw_lines, 1) if t == "### 1. Output JSON Contract")
    assert lmap[inner_hdr_ln]["is_wrapper_line"] is False
    assert lmap[inner_hdr_ln]["file_path"] == "prompts/system_prompt.md"
    # Verify inner closing fence of ```json inside system_prompt.md is NOT treated as an outer close fence
    inner_json_close_ln = next(
        i for i, t in enumerate(raw_lines, 1) if t == "```" and i < inner_hdr_ln + 12 and i > inner_hdr_ln
    )
    assert lmap[inner_json_close_ln]["is_fence_line"] is False

    stitch_rep = stitch_and_normalize_lines_by_file_type(doc_map, project=proj_fresh)
    assert stitch_rep["lines_modified"] == 0
    assert stitch_rep["detected_files_count"] == 3

    # 2. G5 Node 10 (`verify_codescan_file_markers_and_metrics` + `MarkdownTagParserNode`) must reproduce ALL 3 `.md` files 100% verbatim!
    parsed_vfs = verify_codescan_file_markers_and_metrics(
        list(raw_lines),
        project_id=pid,
        self_heal=False,
        recover_wrapped_from_png=False,
    )
    vfs_files = parsed_vfs["vfs_files"]
    assert len(vfs_files) == 3, f"Expected 3 .md files, got {len(vfs_files)}: {[f.get('normalized_path') for f in vfs_files]}"

    by_path = {f["normalized_path"]: f for f in vfs_files}
    for exp_path, exp_content in expected_contents.items():
        assert exp_path in by_path, f"Missing reproduced .md file: {exp_path}"
        vf = by_path[exp_path]
        assert vf["ext"] == ".md"
        assert vf["content"] == exp_content, (
            f"Content mismatch for {exp_path}!\n--- EXPECTED ---\n{exp_content}\n--- ACTUAL ---\n{vf['content']}"
        )
        assert vf["line_count_delta"] == 0
        assert vf["size_delta"] == 0
        assert vf["chars_delta"] == 0
        assert vf["markers_paired"] is True

    # Also verify full MarkdownTagParserNode.execute_core execution on this single-file project!
    bb_n10 = DagBlackboard(project_id=pid)
    res_n10 = asyncio.run(MarkdownTagParserNode().execute_core(bb_n10))
    assert res_n10.status == "success", res_n10
    assert len(bb_n10.metadata.get("vfs_files") or []) == 3

    # 3. Part Target & Exact Attribute Assurance must report 100% matched!
    ta = verify_part_target_assurance(
        project=proj_fresh,
        frames=[{"top_line": 1, "bottom_line": len(raw_lines)}],
        document_lines=doc_map,
        offline_overlay_detected=False,
        require_exact_attributes=True,
    )
    assert ta["target_assured"] is True, f"Target assurance failed: {ta['reasons']}"
    assert ta["attributes_assured"] is True, f"Attributes assurance failed: {ta['reasons']}"
    assert ta["mismatched_files_count"] == 0

    # 4. G5 Node 11 (`ts_analyzer_worker.mjs`) must validate all 3 `.md` files with 0 syntax errors!
    ts_res = _ts_worker_client.validate_files_sync(vfs_files, syntactic_only=True, project_id=pid)
    assert ts_res["status"] == "ok"
    assert ts_res["total_files"] == 3
    assert ts_res["compilable_files"] == 3
    assert ts_res["syntax_errors_count"] == 0
