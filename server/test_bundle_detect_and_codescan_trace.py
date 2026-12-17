import asyncio
import json
from pathlib import Path
from typing import Dict, Any, List
import cv2
import numpy as np
import pytest

import db
from services import state
from services import ui_automator_service
from dag_nodes.base import DagBlackboard
from dag_nodes.markdown_tag_parser_node import (
    parse_codescan_start_attributes,
    extract_capture_image_metadata_markers,
    verify_codescan_file_markers_and_metrics,
)
from services.bundle_map_parser import parse_bundle_map_markdown
from dag_nodes.frame_acquire_node import FrameAcquireNode
from dag_nodes.init_end_node import InitEndNode


REF_IMG_WRAPPED_CODESCAN = Path(
    r"C:/Users/aspfo/.gemini/antigravity/brain/17e24d79-c640-4869-b7f2-0ca4fea20c18/.user_uploaded/media_1794520704614_f01c1287.png"
)
REF_IMG_PART_HEADER = Path(
    r"C:/Users/aspfo/.gemini/antigravity/brain/17e24d79-c640-4869-b7f2-0ca4fea20c18/.user_uploaded/media_1794520819824_7181e684.jpg"
)


@pytest.fixture
def isolated_trace_and_multipart(tmp_path, monkeypatch):
    """Isolates SQLite DB, project_diagnostics_trace.json, and multipart_bundle_state so production storage is untouched."""
    test_db = tmp_path / "test_projects.db"
    trace_file = tmp_path / "project_diagnostics_trace.json"
    frames_dir = tmp_path / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(db, "DB_PATH", test_db)
    db.init_db()
    monkeypatch.setattr(state, "DIAGNOSTICS_TRACE_FILE", trace_file)
    monkeypatch.setattr(state, "FRAMES_DIR", frames_dir)
    orig_trace = json.loads(json.dumps(state.project_diagnostics_trace, default=str))
    orig_mp = json.loads(json.dumps(state.multipart_bundle_state, default=str))
    orig_tel = json.loads(json.dumps(state.latest_telemetry, default=str))
    orig_align = json.loads(json.dumps(state.latest_alignment_status, default=str))

    state.multipart_bundle_state.update({
        "is_multipart": False,
        "bundle_id": None,
        "base_prefix": "",
        "folder_name": "",
        "current_part": 1,
        "total_parts": 1,
        "available_parts": [],
        "predetermined_parts": [],
        "bundle_totals": {},
        "exported_parts": [],
    })
    state.reset_project_diagnostics_trace(project_id="test_init", project_name="Test Init", target_total_lines=0)

    yield trace_file

    state.project_diagnostics_trace.clear()
    state.project_diagnostics_trace.update(orig_trace)
    state.multipart_bundle_state.clear()
    state.multipart_bundle_state.update(orig_mp)
    state.latest_telemetry.clear()
    state.latest_telemetry.update(orig_tel)
    state.latest_alignment_status.clear()
    state.latest_alignment_status.update(orig_align)


def _render_dark_mode_editor_png(lines_with_gutter: List[tuple], title_file_name: str = "") -> bytes:
    """Renders a realistic 1920x1080 Dark-Mode Markdown editor screenshot for OCR + capture marker testing."""
    img = np.full((1080, 1920, 3), (24, 26, 30), dtype=np.uint8)
    if title_file_name:
        cv2.rectangle(img, (0, 0), (1920, 64), (12, 14, 18), -1)
        cv2.putText(
            img,
            title_file_name,
            (110, 42),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.82,
            (242, 245, 250),
            2,
            cv2.LINE_AA,
        )
    y = 340
    for gutter_num, code_text in lines_with_gutter:
        if gutter_num is not None:
            cv2.putText(
                img,
                str(gutter_num),
                (62, y),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.62,
                (170, 180, 195),
                2,
                cv2.LINE_AA,
            )
        if code_text:
            cv2.putText(
                img,
                code_text,
                (116, y),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.62,
                (238, 242, 248),
                2,
                cv2.LINE_AA,
            )
        y += 27
    ok, enc = cv2.imencode(".png", img)
    assert ok
    return enc.tobytes()


def test_reference_images_and_parsers_extract_all_attributes():
    """
    Verifies extraction of:
    1) Wrapped 2-row CODESCAN_FILE_START attributes (path, type, size, lines, chars) from Reference Image 1.
    2) Centralized `_map.md` part metadata attributes via `parse_bundle_map_markdown`.
    """
    map_schema = {
        "schemaVersion": "1.0",
        "projectName": "matrix_main_26-11-08-2-05pm",
        "generatedBy": "Analyser",
        "generatedAt": "2026-11-08T22:06:46.747Z",
        "totalParts": 3,
        "totalProjectFiles": 174,
        "parts": [
            {
                "fileName": "matrix_main_26-11-08-2-05pm_part2.md",
                "part": "2 of 3",
                "partIndex": 2,
                "totalParts": 3,
                "filesInPart": 80,
                "totalProjectFiles": 174,
                "partSize": "1020.0 KB",
                "partSizeBytes": int(1020.0 * 1024),
                "partTotalLines": 23392,
                "partTotalChars": 1044109,
                "directoryStructure": [],
            }
        ],
    }
    parsed_map = parse_bundle_map_markdown(
        f"# matrix (Bundle Map)\n<!-- CODESCAN_MAP_START -->\n```json\n{json.dumps(map_schema)}\n```\n<!-- CODESCAN_MAP_END -->\n",
        map_file_name="matrix_main_26-11-08-2-05pm_map.md",
    )
    assert parsed_map["success"] is True
    parsed_hdr = parsed_map["parts"][0]
    assert parsed_hdr["file_name"] == "matrix_main_26-11-08-2-05pm_part2.md"
    assert parsed_hdr["part_number"] == 2
    assert parsed_hdr["total_parts"] == 3
    assert parsed_hdr["files_in_part"] == 80
    assert parsed_hdr["total_project_files"] == 174
    assert parsed_hdr["part_size_kb"] == 1020.0
    assert parsed_hdr["declared_lines"] == 23392
    assert parsed_hdr["declared_chars"] == 1044109

    wrapped_tag = (
        '<!-- CODESCAN_FILE_START path="C:\\DevAnalysis\\internal-open-source\\matrix\\.vscode\\launch.json" '
        'type=".json" size="2753"\nlines="96" chars="2753" -->'
    )
    parsed_cs = parse_codescan_start_attributes(wrapped_tag)
    assert parsed_cs is not None
    assert parsed_cs["has_all_attributes"] is True
    assert parsed_cs["path"] == r"C:\DevAnalysis\internal-open-source\matrix\.vscode\launch.json"
    assert parsed_cs["type"] == ".json"
    assert parsed_cs["size"] == 2753
    assert parsed_cs["lines"] == 96
    assert parsed_cs["chars"] == 2753

    if REF_IMG_WRAPPED_CODESCAN.exists():
        img1_res = extract_capture_image_metadata_markers(REF_IMG_WRAPPED_CODESCAN)
        assert len(img1_res["codescan_starts"]) == 1
        cs0 = img1_res["codescan_starts"][0]
        assert cs0["md_line"] == 114
        assert cs0["path"] == r"C:\DevAnalysis\internal-open-source\matrix\.vscode\launch.json"
        assert cs0["type"] == ".json"
        assert cs0["size"] == 2753
        assert cs0["lines"] == 96
        assert cs0["chars"] == 2753
        assert cs0["is_wrapped"] is True
        assert cs0["has_all_attributes"] is True


def test_bundle_detect_opens_each_part_and_populates_drivers(isolated_trace_and_multipart, monkeypatch):
    """
    Verifies Phase 0 [Bundle & Map Detect] catalogs `_map.md` separately from the 3 split parts
    without opening individual part files, then runs single-pass `PartMetadataScanNode` (`0b -> 0c -> 0d`)
    to read `_map.md`, persist all 3 parts in SQLite, compute `bundle_totals`, and populate
    `project_diagnostics_trace.json` drivers!
    """
    from dag_nodes.part_metadata_scan_node import PartMetadataScanNode

    trace_file = isolated_trace_and_multipart

    dummy_img = np.zeros((1024, 1280, 3), dtype=np.uint8)
    ok, enc = cv2.imencode(".png", dummy_img)
    assert ok
    dummy_png = enc.tobytes()

    folder_manifest = {
        "is_folder_view": True,
        "folder_name": "matrix_main_26-11-08-2-05pm",
        "base_prefix": "matrix_main_26-11-08-2-05pm",
        "total_parts": 3,
        "available_parts": [1, 2, 3],
        "map_file": {"file_name": "matrix_main_26-11-08-2-05pm_map.md", "is_map_file": True, "tap_coords": [420, 240]},
        "map_files": [{"file_name": "matrix_main_26-11-08-2-05pm_map.md", "is_map_file": True, "tap_coords": [420, 240]}],
        "files": [
            {"file_name": "matrix_main_26-11-08-2-05pm_map.md", "is_map_file": True, "part_number": None, "tap_coords": [420, 240]},
            {"part_number": 1, "file_name": "matrix_main_26-11-08-2-05pm_part1.md", "tap_coords": [420, 310]},
            {"part_number": 2, "file_name": "matrix_main_26-11-08-2-05pm_part2.md", "tap_coords": [420, 380]},
            {"part_number": 3, "file_name": "matrix_main_26-11-08-2-05pm_part3.md", "tap_coords": [420, 450]},
        ],
        "predetermined_parts": [
            {"part_number": 1, "file_name": "matrix_main_26-11-08-2-05pm_part1.md", "tap_coords": [420, 310], "status": "pending"},
            {"part_number": 2, "file_name": "matrix_main_26-11-08-2-05pm_part2.md", "tap_coords": [420, 380], "status": "pending"},
            {"part_number": 3, "file_name": "matrix_main_26-11-08-2-05pm_part3.md", "tap_coords": [420, 450], "status": "pending"},
        ],
    }

    map_schema = {
        "schemaVersion": "1.0",
        "projectName": "matrix_main_26-11-08-2-05pm",
        "generatedBy": "Analyzer",
        "generatedAt": "2026-11-08T22:06:46.747Z",
        "totalParts": 3,
        "totalProjectFiles": 174,
        "totalSize": "2410.5 KB",
        "totalSizeBytes": int(round(2410.5 * 1024)),
        "totalLines": 21500 + 23392 + 9108,
        "totalChars": 1003520 + 1044109 + 420352,
        "parts": [
            {
                "fileName": "matrix_main_26-11-08-2-05pm_part1.md",
                "part": "1 of 3",
                "partIndex": 1,
                "totalParts": 3,
                "filesInPart": 64,
                "totalProjectFiles": 174,
                "partSize": "980.0 KB",
                "partSizeBytes": int(980.0 * 1024),
                "partTotalLines": 21500,
                "partTotalChars": 1003520,
                "directoryStructure": [
                    {"path": "src", "files": [{"name": "a.ts", "startLine": 3, "endLine": 21498, "code_scan_index": {"#": 1, "path": "src/a.ts", "lines": 21500, "bytes": int(980.0 * 1024)}}]}
                ],
            },
            {
                "fileName": "matrix_main_26-11-08-2-05pm_part2.md",
                "part": "2 of 3",
                "partIndex": 2,
                "totalParts": 3,
                "filesInPart": 80,
                "totalProjectFiles": 174,
                "partSize": "1020.0 KB",
                "partSizeBytes": int(1020.0 * 1024),
                "partTotalLines": 23392,
                "partTotalChars": 1044109,
                "directoryStructure": [
                    {"path": "src", "files": [{"name": "b.ts", "startLine": 3, "endLine": 23390, "code_scan_index": {"#": 1, "path": "src/b.ts", "lines": 23392, "bytes": int(1020.0 * 1024)}}]}
                ],
            },
            {
                "fileName": "matrix_main_26-11-08-2-05pm_part3.md",
                "part": "3 of 3",
                "partIndex": 3,
                "totalParts": 3,
                "filesInPart": 30,
                "totalProjectFiles": 174,
                "partSize": "410.5 KB",
                "partSizeBytes": int(round(410.5 * 1024)),
                "partTotalLines": 9108,
                "partTotalChars": 420352,
                "directoryStructure": [
                    {"path": "src", "files": [{"name": "c.ts", "startLine": 3, "endLine": 9106, "code_scan_index": {"#": 1, "path": "src/c.ts", "lines": 9108, "bytes": int(round(410.5 * 1024))}}]}
                ],
            },
        ],
    }

    async def fake_serial(s=None):
        return "TEST_DEVICE_01"

    async def fake_disp(s=None):
        return 2

    async def fake_capture(s=None, **kwargs):
        return dummy_png

    async def fake_auth(ser, disp, snap, actions):
        return snap

    async def fake_adb_shell(cmd, ser=None, timeout=2.5):
        return ""

    async def fake_prep(serial=None, display_id=None):
        return {"status": "success", "file_name": "matrix_main_26-11-08-2-05pm_part1.md", "actions": []}

    async def fake_sleep(_sec):
        return None

    async def fake_exit_folder(serial=None, display_id=None):
        return {"status": "ok", "actions": ["Exited to folder list"], "folder_scan": folder_manifest}

    monkeypatch.setattr(ui_automator_service, "get_active_adb_serial", fake_serial)
    monkeypatch.setattr(ui_automator_service, "detect_external_display_id", fake_disp)
    monkeypatch.setattr(ui_automator_service, "capture_external_screenshot", fake_capture)
    monkeypatch.setattr(ui_automator_service, "_ensure_teams_authenticated_if_needed", fake_auth)
    monkeypatch.setattr(ui_automator_service, "scan_folder_markdown_files_cv", lambda _img: folder_manifest)
    monkeypatch.setattr(ui_automator_service, "run_adb_shell", fake_adb_shell)
    monkeypatch.setattr(ui_automator_service, "prepare_markdown_editor_window", fake_prep)
    monkeypatch.setattr(ui_automator_service, "exit_markdown_to_folder_list", fake_exit_folder)
    monkeypatch.setattr(ui_automator_service.asyncio, "sleep", fake_sleep)

    # Step 0: Folder detect catalogs `_map.md` and parts 1..3 without opening individual part files
    res = asyncio.run(
        ui_automator_service.predetermine_bundle_from_folder_screenshot(
            serial="TEST_DEVICE_01",
            display_id=2,
            reopen_editor=False,
            force_rescan=True,
            inspect_part_contents=False,
        )
    )
    assert res["status"] == "success"
    assert res["is_multipart"] is True
    assert res["current_part"] == 1
    assert res["map_file_name"] == "matrix_main_26-11-08-2-05pm_map.md"
    assert res["total_parts"] == 3

    # Step 0b -> 0c -> 0d: Single-pass `_map.md` capture hydrates all 3 parts & drivers
    pms = PartMetadataScanNode()
    res_0b = asyncio.run(
        pms.run(
            DagBlackboard(
                active_serial="mock_dev",
                payload={
                    "bundle_name": "matrix_main_26-11-08-2-05pm",
                    "map_file_name": "matrix_main_26-11-08-2-05pm_map.md",
                    "map_schema": map_schema,
                    "predetermined_parts": res["predetermined_parts"],
                    "reopen_target_part": False,
                },
            )
        )
    )
    assert res_0b.status == "success"

    bt = res_0b.data["bundle_totals"]
    assert bt["all_parts_headers_read"] is True
    assert bt["verified_headers_count"] == 3
    assert bt["total_parts"] == 3
    assert bt["total_project_files"] == 174
    assert bt["sum_files_across_parts"] == 64 + 80 + 30
    assert bt["total_bundle_size_kb"] == 2410.5
    assert bt["total_bundle_lines"] == 21500 + 23392 + 9108
    assert bt["total_bundle_chars"] == 1003520 + 1044109 + 420352

    # Check SQLite rows for all 3 parts have their content details persisted
    projs = [p for p in db.get_projects() if (p.get("bundle_name") or "").startswith("matrix_main_26-11-08-2-05pm")]
    by_part = {int(p["part_number"]): p for p in projs}
    assert set(by_part.keys()) == {1, 2, 3}
    assert by_part[1]["files_in_part"] == 64
    assert by_part[1]["declared_lines"] == 21500
    assert by_part[2]["files_in_part"] == 80
    assert by_part[2]["total_project_files"] == 174
    assert by_part[2]["part_size_kb"] == 1020.0
    assert by_part[2]["declared_lines"] == 23392
    assert by_part[2]["declared_chars"] == 1044109
    assert by_part[3]["files_in_part"] == 30
    assert by_part[3]["declared_lines"] == 9108

    # Check project_diagnostics_trace.json persisted drivers
    assert trace_file.exists()
    persisted = json.loads(trace_file.read_text(encoding="utf-8"))
    assert persisted["metadata_driver_active"] is True
    assert persisted["bundle_metadata_driver"]["total_project_files"] == 174
    assert persisted["bundle_metadata_driver"]["total_bundle_lines"] == 54000
    assert persisted["part_metadata_driver"]["part_number"] == 1
    assert persisted["part_metadata_driver"]["declared_lines"] == 21500

    # Resetting trace for next part preserves bundle_metadata_driver
    state.reset_project_diagnostics_trace(
        project_id=by_part[2]["id"],
        project_name=by_part[2]["name"],
        target_total_lines=23392,
    )
    assert state.project_diagnostics_trace["bundle_metadata_driver"]["total_project_files"] == 174
    assert state.project_diagnostics_trace["part_metadata_driver"]["declared_lines"] == 23392


def test_frame_acquire_detects_codescan_start_and_records_json_trace(isolated_trace_and_multipart, monkeypatch):
    """
    Verifies FrameAcquireNode detects CODESCAN_FILE_START during image capture, populates
    capture_telemetry, and records path, type, size, lines, and chars in project_diagnostics_trace.json
    (including preserving trace correlation across FrameOcrNode frame_id reassignment).
    """
    trace_file = isolated_trace_and_multipart
    proj = db.create_project("Test Capture Trace Part 2", target_total_lines=23392)
    pid = proj["id"]
    db.activate_project(pid)
    db.update_project_part_header_details(
        pid,
        {
            "part_number": 2,
            "total_parts": 3,
            "files_in_part": 80,
            "total_project_files": 174,
            "part_size_kb": 1020.0,
            "declared_lines": 23392,
            "declared_chars": 1044109,
        },
    )
    state.captured_frames.clear()
    state.document_lines.clear()

    png_bytes = _render_dark_mode_editor_png(
        [
            (113, ""),
            (
                114,
                '<!-- CODESCAN_FILE_START path="src/config.ts" type=".ts" size="412" lines="18" chars="412" -->',
            ),
            (115, "```ts"),
            (116, "export const PORT = 8080;"),
        ],
        title_file_name="matrix_main_26-11-08-2-05pm_part2.md",
    )

    import dag_nodes.frame_acquire_node as fa_mod

    async def fake_cap(serial=None, **kwargs):
        return png_bytes

    async def fake_modal_guard(**kwargs):
        return {"detected": False, "actions_taken": []}

    async def fake_dpi(serial=None, disp_id=None):
        return (1.0, 131)

    async def fake_gutter(_path, dpi_factor=1.0):
        return (113, 116)

    monkeypatch.setattr(fa_mod, "capture_external_screenshot", fake_cap)
    monkeypatch.setattr(fa_mod, "resolve_and_dismiss_mini_modals", fake_modal_guard)
    monkeypatch.setattr(fa_mod, "fetch_current_display_dpi_factor", fake_dpi)
    monkeypatch.setattr(state, "detect_gutter_bounds_in_process", fake_gutter)

    node = FrameAcquireNode()
    bb = DagBlackboard(
        project_id=pid,
        active_serial="mock_serial",
        display_id=2,
        config={"settle_delay_ms": 0, "save_frame": True, "recover_gutter_range": False},
    )
    res = asyncio.run(node.execute_core(bb))
    assert res.status == "success"
    acquired_fid = res.data["frame_id"]

    # Extract CODESCAN_FILE_START markers from the captured frame PNG (owned by Node 5b / marker parser)
    saved_png = state.FRAMES_DIR / res.data["filename"]
    assert saved_png.exists()
    extracted = extract_capture_image_metadata_markers(saved_png, frame_id=acquired_fid)
    cs_list = extracted.get("codescan_starts") or []
    assert len(cs_list) >= 1
    cs = cs_list[0]
    assert cs["path"] == "src/config.ts"
    assert cs["type"] == ".ts"
    assert cs["size"] == 412
    assert cs["lines"] == 18
    assert cs["chars"] == 412

    state.record_code_scan_start_trace(cs, frame_id=acquired_fid, md_line=cs.get("md_line") or 114, part_number=2, persist=True)

    # Check project_diagnostics_trace.json
    trace_disk = json.loads(trace_file.read_text(encoding="utf-8"))
    traces = trace_disk["codescan_start_traces"]
    assert len(traces) == 1
    tr0 = traces[0]
    assert tr0["event_type"] == "CODE_SCAN_START"
    assert tr0["frame_id"] == acquired_fid
    assert tr0["code_scan_start"] == {
        "path": "src/config.ts",
        "type": ".ts",
        "size": 412,
        "lines": 18,
        "chars": 412,
    }
    cs_events = [e for e in trace_disk["lifecycle_events"] if e.get("event_type") == "CODE_SCAN_START"]
    assert len(cs_events) == 1
    assert cs_events[0]["code_scan_start"]["path"] == "src/config.ts"
    assert cs_events[0]["code_scan_start"]["lines"] == 18

    # Verify FrameOcrNode frame_id reassignment keeps trace synchronized
    state.reassign_codescan_trace_frame_id(acquired_fid, "frame_0005_L113_116", persist=True)
    trace_reassigned = json.loads(trace_file.read_text(encoding="utf-8"))
    assert trace_reassigned["codescan_start_traces"][0]["frame_id"] == "frame_0005_L113_116"
    assert [
        e for e in trace_reassigned["lifecycle_events"] if e.get("event_type") == "CODE_SCAN_START"
    ][0]["frame_id"] == "frame_0005_L113_116"


def test_marker_driven_process_accuracy_and_init_end_calibration(isolated_trace_and_multipart, monkeypatch):
    """
    Verifies:
    1) Content marker attributes (path, type, size, lines, chars) drive per-process accuracy
       (100% on exact match; degraded + targeted rescan_targets on char/line/size mismatch)
       and sync into project_diagnostics_trace.json.
    2) InitEndNode reconciles EOF total_lines to declared_lines when within 15 lines and
       handles short (<500 lines) declared parts without false is_stuck.
    """
    trace_file = isolated_trace_and_multipart
    proj = db.create_project("Test Accuracy Driver", target_total_lines=23392)
    pid = proj["id"]
    db.activate_project(pid)
    db.update_project_part_header_details(
        pid,
        {
            "part_number": 2,
            "total_parts": 3,
            "files_in_part": 2,
            "total_project_files": 174,
            "part_size_kb": 1020.0,
            "declared_lines": 23392,
            "declared_chars": 1044109,
        },
    )
    state.update_bundle_metadata_driver_in_trace(
        {
            "is_multipart": True,
            "bundle_name": "matrix_main_26-11-08-2-05pm",
            "total_parts": 3,
            "total_project_files": 174,
            "total_bundle_size_kb": 2410.5,
            "total_bundle_lines": 54000,
            "total_bundle_chars": 2467981,
        }
    )

    code_body = "export const a = 1;\nexport const b = 2;"
    code_bytes = len(code_body.encode("utf-8"))
    code_chars = len(code_body)

    exact_md_lines = [
        "# matrix_main_26-11-08-2-05pm (Part 2 of 3)",
        "> Part: **2 of 3** | Files in this part: **2** (Total project files: **174**)",
        "> Part Size: **1020.0 KB** | Lines: **23,392** | Characters: **1,044,109**",
        f'<!-- CODESCAN_FILE_START path="src/exact.ts" type=".ts" size="{code_bytes}" lines="2" chars="{code_chars}" -->',
        "```ts",
        "export const a = 1;",
        "export const b = 2;",
        "```",
        "<!-- CODESCAN_FILE_END -->",
    ]

    res_exact = verify_codescan_file_markers_and_metrics(
        exact_md_lines,
        project_id=pid,
        self_heal=False,
        recover_wrapped_from_png=False,
        preloaded_frame_ranges=[(1, 9, "frame_0001_L1_9")],
    )
    acc_exact = res_exact["process_accuracy"]
    assert acc_exact["capture_accuracy_pct"] == 100.0
    assert acc_exact["ocr_accuracy_pct"] == 100.0
    assert acc_exact["position_accuracy_pct"] == 100.0
    assert acc_exact["assembly_accuracy_pct"] == 100.0
    assert acc_exact["overall_accuracy_pct"] == 100.0
    assert res_exact["hierarchical_progress"]["bundle"]["total_project_files"] == 174
    assert res_exact["hierarchical_progress"]["bundle"]["total_bundle_size_kb"] == 2410.5

    # Introduce OCR character corruption + missing line inside closed CODESCAN block
    corrupted_md_lines = [
        "# matrix_main_26-11-08-2-05pm (Part 2 of 3)",
        "> Part: **2 of 3** | Files in this part: **2** (Total project files: **174**)",
        "> Part Size: **1020.0 KB** | Lines: **23,392** | Characters: **1,044,109**",
        f'<!-- CODESCAN_FILE_START path="src/broken.ts" type=".ts" size="{code_bytes}" lines="2" chars="{code_chars}" -->',
        "```ts",
        "export const a = 1;",
        "```",
        "<!-- CODESCAN_FILE_END -->",
    ]
    res_bad = verify_codescan_file_markers_and_metrics(
        corrupted_md_lines,
        project_id=pid,
        self_heal=False,
        recover_wrapped_from_png=False,
        preloaded_frame_ranges=[(1, 8, "frame_0002_L1_8")],
    )
    acc_bad = res_bad["process_accuracy"]
    assert acc_bad["ocr_accuracy_pct"] < 100.0
    assert acc_bad["overall_accuracy_pct"] < 100.0
    assert len(res_bad["ocr_steering_guide"]["rescan_targets"]) == 1
    assert res_bad["ocr_steering_guide"]["rescan_targets"][0]["source_frame_ids"] == ["frame_0002_L1_8"]

    state.sync_codescan_verification_to_trace(res_bad, persist=True)
    persisted = json.loads(trace_file.read_text(encoding="utf-8"))
    assert persisted["process_accuracy"]["overall_accuracy_pct"] == acc_bad["overall_accuracy_pct"]
    assert any(t["path"] == "src/broken.ts" and t["all_metrics_match"] is False for t in persisted["codescan_start_traces"])

    # Verify InitEndNode reconciles physical EOF reading 23389 -> declared 23392
    import dag_nodes.init_end_node as ie_mod

    dummy_img = np.zeros((200, 400, 3), dtype=np.uint8)
    _, enc = cv2.imencode(".png", dummy_img)
    dummy_png = enc.tobytes()

    async def noop_async(*args, **kwargs):
        return None

    async def fake_cap_ie(serial=None, **kwargs):
        return dummy_png

    async def fake_dpi_ie(serial=None, disp_id=None):
        return (1.0, 131)

    async def fake_gutter_ie(_path, dpi_factor=1.0):
        return (23355, 23389)

    async def fake_last_ln_ie(_path, dpi_factor=1.0):
        return 23389

    monkeypatch.setattr(ie_mod, "send_hid_keycombination", noop_async)
    monkeypatch.setattr(ie_mod, "dismiss_keyboard", noop_async)
    monkeypatch.setattr(ie_mod, "run_adb_shell", noop_async)
    monkeypatch.setattr(ie_mod, "capture_external_screenshot", fake_cap_ie)
    monkeypatch.setattr(ie_mod, "fetch_current_display_dpi_factor", fake_dpi_ie)
    monkeypatch.setattr(ie_mod.asyncio, "sleep", noop_async)
    monkeypatch.setattr(state, "detect_gutter_bounds_in_process", fake_gutter_ie)
    monkeypatch.setattr(state, "detect_last_line_in_process", fake_last_ln_ie)

    ie_node = InitEndNode()
    ie_bb = DagBlackboard(
        project_id=pid,
        active_serial="mock_serial",
        display_id=2,
        config={"settle_delay_ms": 0},
    )
    ie_res = asyncio.run(ie_node.execute_core(ie_bb))
    assert ie_res.status == "success"
    assert ie_res.total_lines == 23392


def test_clear_dixui_bundle_and_detect_3part_matrix_bundle_without_stale_leak(isolated_trace_and_multipart, monkeypatch):
    """
    Regression test:
    1) Simulates an active 9-part DIXUI_impact_26-11-09-6-37am bundle with 9 predetermined_parts,
       exported_parts (DIXUI part 1), active_codescan_file ('pdf.worker.js', 58,272 lines),
       and persisted project_diagnostics_trace.json on disk.
    2) Deletes/clears the entire DIXUI bundle via delete_project_bundle (and verifies load_persisted_state()
       does NOT resurrect DIXUI from project_diagnostics_trace.json).
    3) Runs [Bundle Detect] on the 3-part matrix_main_26-11-08-2-05pm folder and verifies:
       - All 3 parts (Part 1, Part 2, Part 3) are detected and inspected (Part 1 is NOT skipped!).
       - total_parts == 3, current_part == 1, opened_file_name == 'matrix_main_26-11-08-2-05pm_part1.md'.
       - Zero DIXUI or pdf.worker.js references remain anywhere in multipart_bundle_state, dag_state,
         latest_telemetry, or project_diagnostics_trace.json.
    """
    from routers import projects as projects_router

    trace_file = isolated_trace_and_multipart

    # 1. Seed previous 9-part DIXUI bundle + exported part 1 + pdf.worker.js trace on disk
    dixui_p1 = db.create_project(
        name="DIXUI_impact_26-11-09-6-37am_part1",
        target_total_lines=32117,
        bundle_id="bundle_dixui_impact_26_11_09_6_37am",
        bundle_name="DIXUI_impact_26-11-09-6-37am",
        part_number=1,
        total_parts=9,
        part_file_name="DIXUI_impact_26-11-09-6-37am_part1.md",
    )
    dixui_p2 = db.create_project(
        name="DIXUI_impact_26-11-09-6-37am_part2",
        target_total_lines=58272,
        bundle_id="bundle_dixui_impact_26_11_09_6_37am",
        bundle_name="DIXUI_impact_26-11-09-6-37am",
        part_number=2,
        total_parts=9,
        part_file_name="DIXUI_impact_26-11-09-6-37am_part2.md",
    )
    state.multipart_bundle_state.update({
        "is_multipart": True,
        "bundle_id": "bundle_dixui_impact_26_11_09_6_37am",
        "base_prefix": "DIXUI_impact_26-11-09-6-37am",
        "folder_name": "DIXUI_impact_26-11-09-6-37am",
        "current_part": 2,
        "total_parts": 9,
        "available_parts": list(range(1, 10)),
        "predetermined_parts": [
            {
                "part_number": i,
                "total_parts": 9,
                "scope_label": f"MD {i} / 9",
                "file_name": f"DIXUI_impact_26-11-09-6-37am_part{i}.md",
                "base_prefix": "DIXUI_impact_26-11-09-6-37am",
                "tap_coords": [300, 180 + i * 60],
                "status": "completed" if i == 1 else ("scanning" if i == 2 else "pending"),
            }
            for i in range(1, 10)
        ],
        "exported_parts": [
            {
                "project_id": dixui_p1["id"],
                "file_name": "DIXUI_impact_26-11-09-6-37am_part1.md",
                "part_number": 1,
                "base_prefix": "DIXUI_impact_26-11-09-6-37am",
            }
        ],
    })
    state.latest_alignment_status.update({
        "file_name": "DIXUI_impact_26-11-09-6-37am_part2.md",
        "is_multipart": True,
        "part_number": 2,
        "total_parts": 9,
    })
    state.update_bundle_metadata_driver_in_trace({
        "is_multipart": True,
        "bundle_id": "bundle_dixui_impact_26_11_09_6_37am",
        "bundle_name": "DIXUI_impact_26-11-09-6-37am",
        "total_parts": 9,
        "total_project_files": 455,
    })
    state.record_code_scan_start_trace(
        {
            "path": r"C:\DevCode\DIXUI\public\pdfjs\pdf.worker.js",
            "type": ".js",
            "size": 1950706,
            "lines": 58272,
            "chars": 1950702,
        },
        frame_id="frame_dixui_001",
        md_line=19,
        part_number=2,
        persist=True,
    )
    state.latest_telemetry["active_codescan_file"] = {"path": r"C:\DevCode\DIXUI\public\pdfjs\pdf.worker.js"}

    # 2. Clear the entire DIXUI bundle
    del_res = asyncio.run(projects_router.delete_project_bundle("bundle_dixui_impact_26_11_09_6_37am"))
    assert del_res["status"] == "success"
    assert del_res["active_project"] is None
    assert del_res["projects"] == []
    assert del_res["multipart_state"]["predetermined_parts"] == []
    assert del_res["multipart_state"]["exported_parts"] == []
    assert del_res["multipart_state"]["total_parts"] is None
    assert state.latest_telemetry.get("active_codescan_file") is None
    assert state.latest_telemetry.get("codescan_hierarchy") is None
    assert state.project_diagnostics_trace["active_codescan_file"] is None
    assert state.project_diagnostics_trace["bundle_metadata_driver"] == {}

    # Reloading state when 0 projects exist must NOT resurrect DIXUI from disk
    state.load_persisted_state()
    assert state.multipart_bundle_state["predetermined_parts"] == []
    assert state.project_diagnostics_trace["active_codescan_file"] is None
    assert state.project_diagnostics_trace["bundle_metadata_driver"] == {}

    # 3. Run [Bundle Detect] on the 3-part matrix_main_26-11-08-2-05pm folder
    dummy_img = np.zeros((1024, 1280, 3), dtype=np.uint8)
    _, enc = cv2.imencode(".png", dummy_img)
    dummy_png = enc.tobytes()

    matrix_manifest = {
        "is_folder_view": True,
        "folder_name": "matrix_main_26-11-08-2-05pm",
        "base_prefix": "matrix_main_26-11-08-2-05pm",
        "total_parts": 3,
        "available_parts": [1, 2, 3],
        "files": [
            {"part_number": i, "file_name": f"matrix_main_26-11-08-2-05pm_part{i}.md", "tap_coords": [285, 140 + i * 90]}
            for i in range(1, 4)
        ],
        "predetermined_parts": [
            {
                "part_number": i,
                "total_parts": 3,
                "scope_label": f"MD {i} / 3",
                "file_name": f"matrix_main_26-11-08-2-05pm_part{i}.md",
                "base_prefix": "matrix_main_26-11-08-2-05pm",
                "tap_coords": [285, 140 + i * 90],
                "status": "pending",
            }
            for i in range(1, 4)
        ],
    }

    part_hdrs = {
        1: {"has_part_header": True, "is_multipart": True, "file_name": "matrix_main_26-11-08-2-05pm_part1.md", "bundle_name": "matrix_main_26-11-08-2-05pm", "part_number": 1, "total_parts": 3, "files_in_part": 64, "total_project_files": 174, "part_size_kb": 980.0, "declared_lines": 21500, "declared_chars": 1003520},
        2: {"has_part_header": True, "is_multipart": True, "file_name": "matrix_main_26-11-08-2-05pm_part2.md", "bundle_name": "matrix_main_26-11-08-2-05pm", "part_number": 2, "total_parts": 3, "files_in_part": 80, "total_project_files": 174, "part_size_kb": 1020.0, "declared_lines": 23392, "declared_chars": 1044109},
        3: {"has_part_header": True, "is_multipart": True, "file_name": "matrix_main_26-11-08-2-05pm_part3.md", "bundle_name": "matrix_main_26-11-08-2-05pm", "part_number": 3, "total_parts": 3, "files_in_part": 30, "total_project_files": 174, "part_size_kb": 410.5, "declared_lines": 9108, "declared_chars": 420352},
    }
    inspected_during_detect = []
    observed_queue_lengths_mid_detect = []

    from dag_nodes.part_metadata_scan_node import PartMetadataScanNode

    async def fake_serial(s=None):
        return "TEST_DEVICE_01"

    async def fake_disp(s=None):
        return 2

    async def fake_capture(s=None, **kwargs):
        return dummy_png

    async def fake_auth(ser, disp, snap, actions):
        return snap

    async def fake_adb_shell(cmd, ser=None, timeout=2.5):
        return ""

    async def fake_prep(serial=None, display_id=None):
        return {"status": "success", "file_name": "matrix_main_26-11-08-2-05pm_part1.md", "actions": []}

    async def fake_sleep(_sec):
        return None

    async def fake_exit_folder(serial=None, display_id=None):
        return {"status": "ok", "actions": ["Exited"], "folder_scan": matrix_manifest}

    monkeypatch.setattr(ui_automator_service, "get_active_adb_serial", fake_serial)
    monkeypatch.setattr(ui_automator_service, "detect_external_display_id", fake_disp)
    monkeypatch.setattr(ui_automator_service, "capture_external_screenshot", fake_capture)
    monkeypatch.setattr(ui_automator_service, "_ensure_teams_authenticated_if_needed", fake_auth)
    monkeypatch.setattr(ui_automator_service, "scan_folder_markdown_files_cv", lambda _img: matrix_manifest)
    monkeypatch.setattr(ui_automator_service, "run_adb_shell", fake_adb_shell)
    monkeypatch.setattr(ui_automator_service, "prepare_markdown_editor_window", fake_prep)
    monkeypatch.setattr(ui_automator_service, "exit_markdown_to_folder_list", fake_exit_folder)
    monkeypatch.setattr(ui_automator_service.asyncio, "sleep", fake_sleep)

    detect_res = asyncio.run(
        ui_automator_service.predetermine_bundle_from_folder_screenshot(
            serial="TEST_DEVICE_01",
            display_id=2,
            reopen_editor=True,
            force_rescan=True,
            inspect_part_contents=False,
        )
    )

    assert detect_res["status"] == "success"
    assert detect_res["total_parts"] == 3
    assert detect_res["current_part"] == 1
    assert detect_res["opened_file_name"] == "matrix_main_26-11-08-2-05pm_part1.md"

    # Hydrate all 3 parts via single-pass `_map.md`
    map_schema_matrix = {
        "schemaVersion": "1.0",
        "projectName": "matrix_main_26-11-08-2-05pm",
        "generatedBy": "Analyzer",
        "generatedAt": "2026-11-08T22:06:46.747Z",
        "totalParts": 3,
        "totalProjectFiles": 174,
        "totalSize": "2410.5 KB",
        "totalSizeBytes": int(round(2410.5 * 1024)),
        "totalLines": 54000,
        "totalChars": 2467981,
        "parts": [
            {
                "fileName": f"matrix_main_26-11-08-2-05pm_part{i}.md",
                "part": f"{i} of 3",
                "partIndex": i,
                "totalParts": 3,
                "filesInPart": part_hdrs[i]["files_in_part"],
                "totalProjectFiles": 174,
                "partSize": f"{part_hdrs[i]['part_size_kb']} KB",
                "partSizeBytes": int(round(part_hdrs[i]["part_size_kb"] * 1024)),
                "partTotalLines": part_hdrs[i]["declared_lines"],
                "partTotalChars": part_hdrs[i]["declared_chars"],
                "directoryStructure": [
                    {"path": "src", "files": [{"name": f"p{i}.ts", "startLine": 3, "endLine": 20, "code_scan_index": {"#": 1, "path": f"src/p{i}.ts", "lines": 15, "bytes": 400}}]}
                ],
            }
            for i in range(1, 4)
        ],
    }
    res_p0 = asyncio.run(
        PartMetadataScanNode().run(
            DagBlackboard(
                active_serial="mock_dev",
                payload={
                    "bundle_name": "matrix_main_26-11-08-2-05pm",
                    "map_file_name": "matrix_main_26-11-08-2-05pm_map.md",
                    "map_schema": map_schema_matrix,
                    "predetermined_parts": detect_res["predetermined_parts"],
                    "reopen_target_part": False,
                },
            )
        )
    )
    assert res_p0.status == "success"
    assert len(state.multipart_bundle_state["predetermined_parts"]) == 3
    assert state.multipart_bundle_state["total_parts"] == 3
    assert all(p["total_parts"] == 3 for p in db.get_projects())
    assert {int(p["part_number"]) for p in db.get_projects()} == {1, 2, 3}
    trace_json_str = trace_file.read_text(encoding="utf-8").lower()
    assert "dixui" not in trace_json_str
    assert "pdf.worker.js" not in trace_json_str


def test_teams_folder_view_3_parts_never_collapses_to_single_part(isolated_trace_and_multipart):
    """
    Regression test: When the 1280x1024 Live Desktop shows a Teams folder view ('matrix_main_26-11-08-2-05pm')
    with 3 markdown files (part1.md, part2.md, part3.md), `detect_teams_markdown_alignment` must recognize
    the folder view and detect all 3 parts (`total_parts == 3`), never mistaking Row 1 for an open 1/1 editor,
    and `sync_folder_view_bundle_manifest` must upgrade any stale 1/1 SQLite project row to 1/3.
    """
    from alignment_engine import detect_teams_markdown_alignment

    # Render synthetic 1280x1024 Teams dark-mode folder view matching the live Android Desktop layout
    img = np.full((1024, 1280, 3), 18, dtype=np.uint8)
    font = cv2.FONT_HERSHEY_SIMPLEX
    # Top Teams app bar
    cv2.putText(img, "Teams", (95, 72), font, 0.72, (235, 238, 245), 2, cv2.LINE_AA)
    # Folder title header
    cv2.putText(img, "matrix_main_26-11-08-2-05pm", (145, 165), font, 0.78, (245, 247, 250), 2, cv2.LINE_AA)
    # Row 1 (sits inside top 28.5% crop y < 291!)
    cv2.putText(img, "matrix_main_26-11-08-2-05pm_part1.md", (155, 242), font, 0.68, (235, 238, 245), 2, cv2.LINE_AA)
    cv2.putText(img, "1018.84 KB, Modified by Ryan, Joseph on 11/9/26", (155, 270), font, 0.48, (165, 172, 182), 1, cv2.LINE_AA)
    # Row 2 (below 28.5% crop!)
    cv2.putText(img, "matrix_main_26-11-08-2-05pm_part2.md", (155, 342), font, 0.68, (235, 238, 245), 2, cv2.LINE_AA)
    cv2.putText(img, "1023.22 KB, Modified by Ryan, Joseph on 11/8/26", (155, 370), font, 0.48, (165, 172, 182), 1, cv2.LINE_AA)
    # Row 3 (below 28.5% crop!)
    cv2.putText(img, "matrix_main_26-11-08-2-05pm_part3.md", (155, 442), font, 0.68, (235, 238, 245), 2, cv2.LINE_AA)
    cv2.putText(img, "114.28 KB, Modified by Ryan, Joseph on 11/8/26", (155, 470), font, 0.48, (165, 172, 182), 1, cv2.LINE_AA)

    ok, enc = cv2.imencode(".png", img)
    assert ok
    snap_bytes = enc.tobytes()

    # Seed a stale 1/1 SQLite project row (reproducing the pre-fix state)
    stale_proj = db.create_project(
        name="matrix_main_26-11-08-2-05pm_part1",
        description="Multi-Part Bundle Part 1/1 (matrix_main_26-11-08-2-05pm_part1.md)",
        bundle_id="bundle_matrix_main_26_11_08_2_05pm",
        bundle_name="matrix_main_26-11-08-2-05pm",
        part_number=1,
        total_parts=1,
        part_file_name="matrix_main_26-11-08-2-05pm_part1.md",
    )
    assert stale_proj["total_parts"] == 1

    align_res = detect_teams_markdown_alignment(snap_bytes)
    assert align_res.get("is_folder_view") is True
    assert align_res.get("is_aligned") is False
    assert align_res.get("total_parts") == 3
    assert align_res.get("available_parts") == [1, 2, 3]
    assert len(align_res.get("predetermined_parts") or []) == 3
    assert align_res.get("first_line_number") == 0

    # Folder view must NOT trigger single-part auto-switch creation
    sw = asyncio.run(state.auto_switch_project_if_open_part_changed(align_res))
    assert sw is None

    # Folder view manifest sync upgrades stale 1/1 SQLite row to 1/3 and populates predetermined_parts (1..3)
    sync_out = state.sync_folder_view_bundle_manifest(align_res)
    assert sync_out["upgraded_projects"] is True
    mp = sync_out["multipart_state"]
    assert mp["is_multipart"] is True
    assert mp["total_parts"] == 3
    assert len(mp["predetermined_parts"]) == 3
    assert [p["scope_label"] for p in mp["predetermined_parts"]] == ["MD 1 / 3", "MD 2 / 3", "MD 3 / 3"]

    upgraded_row = db.get_project(stale_proj["id"])
    assert upgraded_row["total_parts"] == 3
    assert "Part 1/3" in upgraded_row["description"]


def test_markdown_file_change_node_execute_core_returns_valid_node_execution_result(isolated_trace_and_multipart, monkeypatch):
    """
    Regression test: Executing `MarkdownFileChangeNode.execute_core` directly (e.g. via `/api/dag/nodes/markdown_file_change/run`)
    must return a valid `NodeExecutionResult` without `TypeError` and populate all 3 bundle parts.
    """
    from dag_nodes.markdown_file_change_node import MarkdownFileChangeNode
    from dag_nodes import markdown_file_change_node as mfc_mod
    from dag_nodes.base import DagBlackboard

    fake_scan_res = {
        "status": "success",
        "is_multipart": True,
        "folder_name": "matrix_main_26-11-08-2-05pm",
        "base_prefix": "matrix_main_26-11-08-2-05pm",
        "current_part": 1,
        "total_parts": 3,
        "available_parts": [1, 2, 3],
        "opened_file_name": "matrix_main_26-11-08-2-05pm_part1.md",
        "predetermined_parts": [
            {"part_number": 1, "total_parts": 3, "scope_label": "MD 1 / 3", "file_name": "matrix_main_26-11-08-2-05pm_part1.md", "base_prefix": "matrix_main_26-11-08-2-05pm", "files_in_part": 64, "total_project_files": 174, "part_size_kb": 1018.84, "declared_lines": 21500, "declared_chars": 1003520, "header_verified": True},
            {"part_number": 2, "total_parts": 3, "scope_label": "MD 2 / 3", "file_name": "matrix_main_26-11-08-2-05pm_part2.md", "base_prefix": "matrix_main_26-11-08-2-05pm", "files_in_part": 80, "total_project_files": 174, "part_size_kb": 1020.0, "declared_lines": 23392, "declared_chars": 1044109, "header_verified": True},
            {"part_number": 3, "total_parts": 3, "scope_label": "MD 3 / 3", "file_name": "matrix_main_26-11-08-2-05pm_part3.md", "base_prefix": "matrix_main_26-11-08-2-05pm", "files_in_part": 30, "total_project_files": 174, "part_size_kb": 114.28, "declared_lines": 2600, "declared_chars": 117000, "header_verified": True},
        ],
        "bundle_totals": {
            "total_parts": 3,
            "total_project_files": 174,
            "sum_files_across_parts": 174,
            "total_bundle_size_kb": 2153.12,
            "total_bundle_lines": 47492,
            "total_bundle_chars": 2164629,
            "verified_headers_count": 3,
            "all_parts_headers_read": True,
        },
    }

    async def fake_predetermine(**kwargs):
        state.multipart_bundle_state.update({
            "is_multipart": True,
            "base_prefix": "matrix_main_26-11-08-2-05pm",
            "folder_name": "matrix_main_26-11-08-2-05pm",
            "current_part": 1,
            "total_parts": 3,
            "available_parts": [1, 2, 3],
            "predetermined_parts": list(fake_scan_res["predetermined_parts"]),
            "bundle_totals": dict(fake_scan_res["bundle_totals"]),
            "last_opened_file": "matrix_main_26-11-08-2-05pm_part1.md",
        })
        return fake_scan_res

    async def fake_ensure_max(*args, **kwargs):
        return {"status": "ok"}

    monkeypatch.setattr(mfc_mod, "predetermine_bundle_from_folder_screenshot", fake_predetermine)
    monkeypatch.setattr(mfc_mod, "ensure_teams_maximized_and_dark_mode", fake_ensure_max)

    node = MarkdownFileChangeNode()
    bb = DagBlackboard(
        active_serial="mock_serial",
        display_id=4,
        project_id="",
        config={"mode": "scan_folder", "reopen_editor": True, "inspect_part_contents": True},
    )
    exec_res = asyncio.run(node.execute_core(bb))
    out_dict = exec_res.to_dict()
    assert exec_res.status == "success"
    assert out_dict["passed"] is True
    assert out_dict["total_parts"] == 3
    assert len(out_dict["detected_files"]) == 3
    assert out_dict["total_project_files"] == 174


def test_deleted_bundle_never_reappears_from_live_desktop_polling(isolated_trace_and_multipart, monkeypatch):
    """
    Regression test:
    When the user deletes a multi-part bundle (or deletes a single part like MD 3/3) while that
    markdown file is STILL open on the Pixel 8 Live Desktop display, passive background polling
    (`check_and_update_alignment` -> `auto_switch_project_if_open_part_changed` /
    `sync_multipart_state_from_alignment` / `sync_folder_view_bundle_manifest`) MUST NOT
    recreate the deleted project in SQLite or repopulate `multipart_bundle_state`.
    """
    from routers import projects as projects_router
    from routers import orchestration as orchestration_router
    from services import adb_service

    # 1. Seed a 3-part bundle (reproducing Matrix_main_26-11-25-3-52pm)
    bundle_id = "bundle_matrix_main_26_11_25_3_52pm"
    bundle_name = "Matrix_main_26-11-25-3-52pm"
    p1 = db.create_project(
        name=f"{bundle_name}_part1",
        bundle_id=bundle_id,
        bundle_name=bundle_name,
        part_number=1,
        total_parts=3,
        part_file_name=f"{bundle_name}_part1.md",
    )
    p2 = db.create_project(
        name=f"{bundle_name}_part2",
        bundle_id=bundle_id,
        bundle_name=bundle_name,
        part_number=2,
        total_parts=3,
        part_file_name=f"{bundle_name}_part2.md",
    )
    p3 = db.create_project(
        name=f"{bundle_name}_part3",
        bundle_id=bundle_id,
        bundle_name=bundle_name,
        part_number=3,
        total_parts=3,
        part_file_name=f"{bundle_name}_part3.md",
    )
    assert len(db.get_bundle_projects(bundle_id)) == 3

    # 2. Delete ONLY Part 3 while part3.md is still open on the desktop display
    del_p3 = asyncio.run(projects_router.delete_project(p3["id"]))
    assert del_p3["status"] == "success"
    assert len(db.get_bundle_projects(bundle_id)) == 2
    assert state.is_bundle_deleted_suppressed(bundle_name, 3) is True

    # Simulate background alignment tick seeing part3.md still open (even with _last_auto_switched_desktop_part=None)
    state._last_auto_switched_desktop_part = None
    sw_p3 = asyncio.run(state.auto_switch_project_if_open_part_changed({
        "file_name": f"{bundle_name}_part3.md",
        "is_multipart": True,
        "part_number": 3,
        "total_parts": 3,
    }))
    assert sw_p3 is None
    assert len(db.get_bundle_projects(bundle_id)) == 2

    # 3. Delete the ENTIRE remaining bundle
    del_bundle = asyncio.run(projects_router.delete_project_bundle(bundle_id))
    assert del_bundle["status"] == "success"
    assert db.get_projects() == []
    assert db.get_active_project() is None
    assert state.is_bundle_deleted_suppressed(bundle_name) is True

    # 4. Run full check_and_update_alignment against a mocked desktop still showing part3.md
    dummy_img = np.zeros((1024, 1280, 3), dtype=np.uint8)
    _, enc = cv2.imencode(".png", dummy_img)
    dummy_png = enc.tobytes()

    async def fake_get_serial(serial=None, force_refresh=False):
        return "TEST_SERIAL_PIXEL8"

    async def fake_capture(serial=None, **kwargs):
        return dummy_png

    async def fake_dpi(serial=None):
        return (1.0, 220)

    def fake_detect_open_part3(img_bytes, prev=None, dpi_factor=1.0):
        return {
            "status": "aligned",
            "is_aligned": True,
            "is_folder_view": False,
            "is_multipart": True,
            "file_name": f"{bundle_name}_part3.md",
            "base_prefix": bundle_name,
            "part_number": 3,
            "total_parts": 3,
            "first_line_number": 1,
            "last_line_number": 50,
        }

    monkeypatch.setattr(adb_service, "get_active_adb_serial", fake_get_serial)
    monkeypatch.setattr(adb_service, "capture_external_screenshot", fake_capture)
    monkeypatch.setattr(adb_service, "fetch_current_display_dpi_factor", fake_dpi)
    monkeypatch.setattr(adb_service, "detect_teams_markdown_alignment", fake_detect_open_part3)

    asyncio.run(adb_service.check_and_update_alignment("TEST_SERIAL_PIXEL8", skip_classifiers=True))
    assert db.get_projects() == []
    assert db.get_active_project() is None
    assert state.multipart_bundle_state.get("predetermined_parts") == []
    assert state.multipart_bundle_state.get("is_multipart") is False

    # 5. Also verify Teams Folder View showing the deleted bundle does NOT resurrect it
    def fake_detect_folder_view(img_bytes, prev=None, dpi_factor=1.0):
        return {
            "status": "folder_view",
            "is_aligned": False,
            "is_folder_view": True,
            "folder_name": bundle_name,
            "base_prefix": bundle_name,
            "total_parts": 3,
            "available_parts": [1, 2, 3],
            "predetermined_parts": [
                {"part_number": i, "total_parts": 3, "file_name": f"{bundle_name}_part{i}.md", "base_prefix": bundle_name}
                for i in range(1, 4)
            ],
        }

    monkeypatch.setattr(adb_service, "detect_teams_markdown_alignment", fake_detect_folder_view)
    asyncio.run(adb_service.check_and_update_alignment("TEST_SERIAL_PIXEL8", skip_classifiers=True))
    assert db.get_projects() == []
    assert state.multipart_bundle_state.get("predetermined_parts") == []

    # 6. Even after clearing in-memory suppression (simulating server restart with 0 projects in SQLite),
    # passive auto_switch_project_if_open_part_changed must NOT conjure a project out of thin air
    state.clear_deleted_bundle_suppression()
    state._last_auto_switched_desktop_part = None
    sw_after_restart = asyncio.run(state.auto_switch_project_if_open_part_changed({
        "file_name": f"{bundle_name}_part3.md",
        "is_multipart": True,
        "part_number": 3,
        "total_parts": 3,
    }))
    assert sw_after_restart is None
    assert db.get_projects() == []

    # 7. Explicit user action (api_activate_multipart_part) clears suppression and legitimately creates the part
    state.mark_bundle_deleted([bundle_name, bundle_id])
    assert state.is_bundle_deleted_suppressed(bundle_name, 1) is True
    act_res = asyncio.run(orchestration_router.api_activate_multipart_part({
        "part_number": 1,
        "file_name": f"{bundle_name}_part1.md",
        "bundle_id": bundle_id,
        "bundle_name": bundle_name,
        "total_parts": 3,
    }))
    assert act_res["status"] == "success"
    assert state.is_bundle_deleted_suppressed(bundle_name, 1) is False
    assert len(db.get_bundle_projects(bundle_id)) == 1


def test_2part_bundle_floating_window_and_duplicate_manifest_never_inflate_parts(isolated_trace_and_multipart, monkeypatch):
    """
    Regression test:
    1) A Teams folder view with ONLY 2 parts (Matrix_main_26-12-02-9-14am_part1.md & part2.md)
       must detect total_parts == 2 (never 4 or 5).
    2) When a white floating editor window overlays that dark folder view (showing the open
       markdown header `# Matrix_main_26-12-02-9-14am (Part 1 of 2)` while folder rows peek out
       on the left), BOTH `scan_folder_markdown_files_cv` and `detect_teams_markdown_alignment`
       must reject it as `is_folder_view == False` instead of merging background + editor text
       into duplicate/phantom parts.
    3) `sync_folder_view_bundle_manifest` must deduplicate incoming parts by `part_number`, never
       inflate `total_parts` from duplicate list length, and never exceed a header-verified `total_parts`.
    4) While `state.bundle_detect_running` is True, `check_and_update_alignment` must not mutate
       `multipart_bundle_state` or SQLite `total_parts`.
    5) Two timestamp-distinct `Matrix_main_*` bundles must NOT match as the same bundle.
    """
    from alignment_engine import detect_teams_markdown_alignment
    from services import adb_service

    # 5. Timestamp-distinct bundles must NEVER conflate via 10-char prefix ('matrix_mai')
    assert state._identifiers_match_same_bundle(
        "Matrix_main_26-11-25-3-52pm",
        "Matrix_main_26-12-02-9-14am",
    ) is False
    assert state._identifiers_match_same_bundle(
        "Matrix_main_26-12-02-9-14am",
        "Matrix_main_26-12-02-9-14am_part2.md",
    ) is True

    # 1. Clean 2-part dark Teams folder view
    bundle_name = "Matrix_main_26-12-02-9-14am"
    bundle_id = "bundle_matrix_main_26_12_02_9_14am"
    img = np.full((1080, 1920, 3), 12, dtype=np.uint8)
    font = cv2.FONT_HERSHEY_SIMPLEX
    cv2.putText(img, "Teams", (65, 36), font, 0.72, (235, 238, 245), 2, cv2.LINE_AA)
    cv2.putText(img, bundle_name, (100, 118), font, 0.78, (245, 247, 250), 2, cv2.LINE_AA)
    cv2.putText(img, f"{bundle_name}_part1.md", (85, 230), font, 0.72, (235, 238, 245), 2, cv2.LINE_AA)
    cv2.putText(img, "967.07 KB, Modified by Ryan, Joseph on 12/2/26", (85, 260), font, 0.50, (165, 172, 182), 1, cv2.LINE_AA)
    cv2.putText(img, f"{bundle_name}_part2.md", (85, 320), font, 0.72, (235, 238, 245), 2, cv2.LINE_AA)
    cv2.putText(img, "932.94 KB, Modified by Ryan, Joseph on 12/2/26", (85, 350), font, 0.50, (165, 172, 182), 1, cv2.LINE_AA)

    clean_scan = ui_automator_service.scan_folder_markdown_files_cv(img)
    assert clean_scan["is_folder_view"] is True
    assert clean_scan["total_parts"] == 2
    assert clean_scan["available_parts"] == [1, 2]
    assert len(clean_scan["predetermined_parts"]) == 2

    # 2. Overlay a bright white floating editor window over the dark 2-part folder view
    floating_img = img.copy()
    cv2.rectangle(floating_img, (480, 200), (1440, 260), (42, 42, 46), -1)
    cv2.rectangle(floating_img, (480, 260), (1440, 920), (248, 248, 248), -1)
    cv2.putText(floating_img, f"{bundle_name}_part1.md", (520, 238), font, 0.65, (235, 238, 245), 2, cv2.LINE_AA)
    cv2.putText(floating_img, f"# {bundle_name} (Part 1 of 2)", (540, 340), font, 0.70, (25, 25, 25), 2, cv2.LINE_AA)
    cv2.putText(floating_img, f"Directory Structure (Part 1 of 2)", (540, 440), font, 0.65, (25, 25, 25), 2, cv2.LINE_AA)

    float_scan = ui_automator_service.scan_folder_markdown_files_cv(floating_img)
    assert float_scan["is_folder_view"] is False
    assert float_scan["predetermined_parts"] == []
    assert float_scan["total_parts"] == 0

    ok_f, enc_f = cv2.imencode(".png", floating_img)
    assert ok_f
    align_float = detect_teams_markdown_alignment(enc_f.tobytes())
    assert align_float.get("is_folder_view") is not True

    # 3. sync_folder_view_bundle_manifest must deduplicate duplicates and cap at verified header total_parts (2)
    p2 = db.create_project(
        name=f"{bundle_name}_part2",
        bundle_id=bundle_id,
        bundle_name=bundle_name,
        part_number=2,
        total_parts=2,
        part_file_name=f"{bundle_name}_part2.md",
    )
    db.update_project_part_header_details(
        p2["id"],
        {
            "part_number": 2,
            "total_parts": 2,
            "files_in_part": 64,
            "total_project_files": 107,
            "declared_lines": 22479,
            "header_verified": True,
        },
        update_target_lines=True,
    )
    noisy_res = {
        "is_folder_view": True,
        "folder_name": bundle_name,
        "base_prefix": bundle_name,
        "total_parts": 5,
        "predetermined_parts": [
            {"part_number": 2, "file_name": f"{bundle_name}_part2.md", "base_prefix": bundle_name, "part_size_kb": 932.94},
            {"part_number": 1, "file_name": f"{bundle_name}_part1.md", "base_prefix": bundle_name, "part_size_kb": 967.07},
            {"part_number": 1, "file_name": f"{bundle_name}_part1.md", "base_prefix": bundle_name, "part_size_kb": 0.0},
            {"part_number": 2, "file_name": f"{bundle_name}_part2.md", "base_prefix": bundle_name, "part_size_kb": 0.0},
            {"part_number": 3, "file_name": f"{bundle_name}_part3.md", "base_prefix": bundle_name, "part_size_kb": 0.0},
        ],
    }
    sync_out = state.sync_folder_view_bundle_manifest(noisy_res)
    mp = sync_out["multipart_state"]
    assert mp["total_parts"] == 2
    assert mp["available_parts"] == [1, 2]
    assert len(mp["predetermined_parts"]) == 2
    assert [pt["part_number"] for pt in mp["predetermined_parts"]] == [1, 2]
    assert db.get_project(p2["id"])["total_parts"] == 2

    # 4. While bundle_detect_running is True, check_and_update_alignment must not mutate multipart_bundle_state
    async def fake_get_serial(serial=None, force_refresh=False):
        return "TEST_SERIAL_PIXEL8"

    async def fake_capture(serial=None, **kwargs):
        return enc_f.tobytes()

    async def fake_dpi(serial=None):
        return (1.0, 220)

    def fake_noisy_folder(img_bytes, prev=None, dpi_factor=1.0):
        return {
            "status": "folder_view",
            "is_aligned": False,
            "is_folder_view": True,
            "folder_name": bundle_name,
            "base_prefix": bundle_name,
            "total_parts": 5,
            "predetermined_parts": [
                {"part_number": i, "file_name": f"{bundle_name}_part{i}.md", "base_prefix": bundle_name}
                for i in range(1, 6)
            ],
        }

    monkeypatch.setattr(adb_service, "get_active_adb_serial", fake_get_serial)
    monkeypatch.setattr(adb_service, "capture_external_screenshot", fake_capture)
    monkeypatch.setattr(adb_service, "fetch_current_display_dpi_factor", fake_dpi)
    monkeypatch.setattr(adb_service, "detect_teams_markdown_alignment", fake_noisy_folder)

    state.bundle_detect_running = True
    try:
        asyncio.run(adb_service.check_and_update_alignment("TEST_SERIAL_PIXEL8", skip_classifiers=True))
    finally:
        state.bundle_detect_running = False

    assert state.multipart_bundle_state["total_parts"] == 2
    assert len(state.multipart_bundle_state["predetermined_parts"]) == 2
    assert db.get_project(p2["id"])["total_parts"] == 2




