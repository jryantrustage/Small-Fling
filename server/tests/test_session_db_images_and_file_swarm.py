"""
End-to-end backend tests for:
  1. Control DB session state + dynamic per-session database provisioning (`session_db_manager`)
     including PostgreSQL `CREATE DATABASE` naming/DSN helpers and isolated SQLite session DBs.
  2. Normalized `_map.md` JSON schema ingestion (exact DIXUI schema with `totalPartFileBytes`,
     `partFileBytes`, `directoryStructure[].path`, `code_scan_index.{#, path, lines, bytes}`).
  3. Capture-time dual storage of BOTH WebP thumbnails AND full-resolution PNGs in `frame_images`,
     verified via `/api/frames/{id}/thumbnail` and `/api/frames/{id}/image` even after disk PNG removal.
  4. File-level background verification agent swarm (OCR Agent -> Sandbox Recreation Agent ->
     `_map.md` Attribute Comparison Agent) updating sidebar `codescan_index` `swarm_stats`,
     broadcasting `file_swarm_verified`, gating part/bundle completion, and determining whether
     `_map.md` JSON accurately matches OCR + recreated sandbox files.
"""

from __future__ import annotations

import asyncio
import copy
import io
import json
import sys
from pathlib import Path
from typing import Any, Dict, List
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient
from PIL import Image

SERVER_DIR = Path(__file__).resolve().parents[1]
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

import config
import db
import main as server_main
from services import state
from services.file_verification_swarm import file_verification_swarm
from services.frame_image_store import persist_captured_frame_images
from services.map_driven_workflow_service import (
    evaluate_map_json_accuracy_vs_ocr,
    get_files_completed_by_line,
    persist_bundle_map_to_session_db,
)
from services.session_db_manager import make_session_db_name, session_db_manager
from services.session_manager import (
    DEFAULT_SESSION_ID,
    reset_current_session_id,
    session_manager,
    set_current_session_id,
)


def _make_real_png_bytes(width: int = 320, height: int = 180, color=(24, 34, 48)) -> bytes:
    im = Image.new("RGB", (width, height), color)
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


FONTS_DTS_CONTENT = (
    "declare module '*.woff2' {\n"
    "  const src: string;\n"
    "  export default src;\n"
    "}\n"
    "// end of fonts declaration\n"
    "export {};"
)
# Compute exact byte/line counts so our DIXUI schema matches the exact fixture!
FONTS_DTS_BYTES = len(FONTS_DTS_CONTENT.encode("utf-8"))
FONTS_DTS_LINES = len(FONTS_DTS_CONTENT.split("\n"))  # 6 lines

PREVIEW_TS_CONTENT = "export const preview = true;\nexport const theme = 'dark';"
PREVIEW_TS_BYTES = len(PREVIEW_TS_CONTENT.encode("utf-8"))


def _build_dixui_map_schema(fonts_bytes: int = FONTS_DTS_BYTES, preview_declared_lines: int = 2) -> Dict[str, Any]:
    return {
        "schemaVersion": "1.0",
        "projectName": "DIXUI",
        "generatedBy": "Analyzer (Platform Scan)",
        "generatedAt": "2026-12-17T02:48:14.721Z",
        "totalParts": 8,
        "totalProjectFiles": 435,
        "totalSize": "5.36 MB",
        "totalSizeBytes": 5617590,
        "totalPartFileBytes": 5741632,
        "totalLines": 128821,
        "totalChars": 5617159,
        "parts": [
            {
                "fileName": "DIXUI_impact_part1.md",
                "part": "1 of 8",
                "partIndex": 1,
                "totalParts": 8,
                "filesInPart": 2,
                "totalProjectFiles": 435,
                "partSize": "320.7 KB",
                "partSizeBytes": fonts_bytes + PREVIEW_TS_BYTES,
                "partFileBytes": 34489,
                "partTotalLines": FONTS_DTS_LINES + preview_declared_lines,
                "partTotalChars": fonts_bytes + PREVIEW_TS_BYTES,
                "directoryStructure": [
                    {
                        "path": ".storybook",
                        "files": [
                            {
                                "name": "fonts.d.ts",
                                "startLine": 3,
                                "endLine": 12,
                                "code_scan_index": {
                                    "#": 1,
                                    "path": "DIXUI/.storybook/fonts.d.ts",
                                    "lines": FONTS_DTS_LINES,
                                    "bytes": fonts_bytes,
                                },
                            },
                            {
                                "name": "preview.ts",
                                "startLine": 14,
                                "endLine": 20,
                                "code_scan_index": {
                                    "#": 2,
                                    "path": "DIXUI/.storybook/preview.ts",
                                    "lines": preview_declared_lines,
                                    "bytes": PREVIEW_TS_BYTES,
                                },
                            },
                        ],
                    }
                ],
            }
        ],
    }


@pytest.fixture
def isolated_env(tmp_path):
    orig_db_path = db.DB_PATH
    orig_frames_dir = state.FRAMES_DIR
    orig_storage_dir = config.STORAGE_DIR
    orig_all_dirs = list(db.ALL_FRAMES_DIRS)
    orig_trace_file = state.DIAGNOSTICS_TRACE_FILE
    orig_mirror_trace_file = state._WORKSPACE_MIRROR_TRACE_FILE
    orig_dag = copy.deepcopy(state.dag_state)
    orig_tel = copy.deepcopy(state.latest_telemetry)
    orig_mp = copy.deepcopy(state.multipart_bundle_state)
    orig_captured = copy.deepcopy(state.captured_frames)
    orig_doc = copy.deepcopy(state.document_lines)
    orig_orch = copy.deepcopy(state.orchestration_state)

    db.close_all_connections()
    session_db_manager.close_all()

    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    frames_dir = tmp_path / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    storage_dir = tmp_path / "storage"
    storage_dir.mkdir(parents=True, exist_ok=True)

    db.DB_PATH = data_dir / "test_session_db_swarm.db"
    state.FRAMES_DIR = frames_dir
    config.STORAGE_DIR = storage_dir
    db.ALL_FRAMES_DIRS[:] = [frames_dir]
    state.DIAGNOSTICS_TRACE_FILE = tmp_path / "trace.json"
    state._WORKSPACE_MIRROR_TRACE_FILE = tmp_path / "mirror_trace.json"
    db.init_db()

    tok = set_current_session_id(DEFAULT_SESSION_ID)
    try:
        state.captured_frames.clear()
        state.document_lines.clear()
        state.recapture_queue.clear()
        state.clear_deleted_project_id()
        state.clear_deleted_bundle_suppression()
        state.reset_multipart_and_codescan_state(persist_trace=False)
        state.refresh_dag_state_from_catalog()
    finally:
        reset_current_session_id(tok)

    try:
        yield {"tmp_path": tmp_path, "data_dir": data_dir, "frames_dir": frames_dir, "storage_dir": storage_dir}
    finally:
        tok2 = set_current_session_id(DEFAULT_SESSION_ID)
        try:
            state.captured_frames.clear()
            state.captured_frames.update(orig_captured)
            state.document_lines.clear()
            state.document_lines.update(orig_doc)
            state.dag_state.clear()
            state.dag_state.update(orig_dag)
            state.latest_telemetry.clear()
            state.latest_telemetry.update(orig_tel)
            state.multipart_bundle_state.clear()
            state.multipart_bundle_state.update(orig_mp)
            state.orchestration_state.clear()
            state.orchestration_state.update(orig_orch)
        finally:
            reset_current_session_id(tok2)

        db.close_all_connections()
        session_db_manager.close_all()
        db.DB_PATH = orig_db_path
        state.FRAMES_DIR = orig_frames_dir
        config.STORAGE_DIR = orig_storage_dir
        db.ALL_FRAMES_DIRS[:] = orig_all_dirs
        state.DIAGNOSTICS_TRACE_FILE = orig_trace_file
        state._WORKSPACE_MIRROR_TRACE_FILE = orig_mirror_trace_file


def test_dynamic_session_database_provisioning_map_json_and_cleanup(isolated_env):
    """Creating a session dynamically generates its own DB, stores unique projects & normalized _map.md JSON, and drops cleanly."""
    assert make_session_db_name("sess_abc123").startswith("small_fling_sess_")
    assert len(make_session_db_name("x" * 100)) <= 63

    client = TestClient(server_main.app)

    # 1. Create two isolated sessions -> each gets its own dynamically generated database
    r1 = client.post("/api/sessions", json={"name": "DIXUI Lab"})
    assert r1.status_code == 200
    s1 = r1.json()["session"]
    sid1 = s1["session_id"]
    assert s1["db_name"] == make_session_db_name(sid1)

    r2 = client.post("/api/sessions", json={"name": "Secondary Lab"})
    assert r2.status_code == 200
    sid2 = r2.json()["session"]["session_id"]
    assert sid1 != sid2

    # Verify control DB tracks both sessions
    st_resp = client.get("/api/sessions/database/status")
    assert st_resp.status_code == 200
    reg_ids = {r["session_id"] for r in st_resp.json()["registered_sessions"]}
    assert sid1 in reg_ids and sid2 in reg_ids

    # 2. Ingest exact DIXUI `_map.md` JSON into Session 1's dynamic database ONLY
    schema = _build_dixui_map_schema()
    tok1 = set_current_session_id(sid1)
    try:
        proj = db.create_project(
            "DIXUI_impact_part1.md",
            bundle_id="bundle_dixui",
            bundle_name="DIXUI",
            part_number=1,
            total_parts=8,
            part_file_name="DIXUI_impact_part1.md",
        )
        ing = persist_bundle_map_to_session_db(
            "bundle_dixui",
            schema,
            map_file_name="DIXUI_impact_map.md",
            part_project_ids={1: proj["id"]},
            session_id=sid1,
        )
        assert ing["stored"] is True
        assert ing["parts_upserted"] == 1
        assert ing["files_upserted"] == 2
    finally:
        reset_current_session_id(tok1)

    # 3. Inspect Session 1's dynamic database via REST API -> has DIXUI bundle map + totalPartFileBytes + 2 map_files
    ov1 = client.get(f"/api/sessions/{sid1}/database").json()["database"]
    assert ov1["projects_count"] == 1
    assert len(ov1["bundle_maps"]) == 1
    assert ov1["bundle_maps"][0]["project_name"] == "DIXUI"
    assert ov1["bundle_maps"][0]["total_part_file_bytes"] == 5741632
    assert ov1["map_files_summary"]["total_map_files"] == 2

    # Session 2's dynamic database is completely isolated (0 bundle maps, 0 map files!)
    ov2 = client.get(f"/api/sessions/{sid2}/database").json()["database"]
    assert len(ov2["bundle_maps"]) == 0
    assert ov2["map_files_summary"]["total_map_files"] == 0

    # Verify normalized map_parts & map_files fields directly in Session 1 DB
    part_row = session_db_manager.get_map_part_by_project(proj["id"], session_id=sid1)
    assert part_row is not None
    assert part_row["part_file_bytes"] == 34489
    assert part_row["file_name"] == "DIXUI_impact_part1.md"

    mfiles = session_db_manager.get_map_files_for_part(project_id=proj["id"], session_id=sid1)
    assert len(mfiles) == 2
    assert mfiles[0]["dir_path"] == ".storybook"
    assert mfiles[0]["name"] == "fonts.d.ts"
    assert mfiles[0]["start_line"] == 3 and mfiles[0]["end_line"] == 12
    assert mfiles[0]["expected_lines"] == FONTS_DTS_LINES
    assert mfiles[0]["expected_bytes"] == FONTS_DTS_BYTES

    # 4. Deleting Session 1 removes its dynamic database cleanly!
    db_file_s1 = Path(ov1["db_dsn"])
    assert db_file_s1.exists()
    del_r = client.delete(f"/api/sessions/{sid1}")
    assert del_r.status_code == 200
    assert not db_file_s1.exists()

    client.delete(f"/api/sessions/{sid2}")


def test_capture_stores_thumbnail_and_highres_in_session_db_for_review(isolated_env):
    """During image capture, BOTH WebP thumbnail and full-res PNG are persisted in the session DB and served even without disk files."""
    client = TestClient(server_main.app)
    r_s = client.post("/api/sessions", json={"name": "Image Capture Review"})
    sid = r_s.json()["session"]["session_id"]

    png_bytes = _make_real_png_bytes(640, 360, (16, 48, 84))
    fid = "frame_00001_00024_db_review"
    stored = persist_captured_frame_images(
        fid,
        png_bytes,
        project_id="proj_img_test",
        bundle_id="bundle_dixui",
        is_map_frame=False,
        page_index=1,
        top_line=1,
        bottom_line=24,
        session_id=sid,
    )
    assert stored["stored"] is True
    assert stored["highres_size"] == len(png_bytes)
    assert stored["thumbnail_size"] > 0
    assert stored["highres_width"] == 640 and stored["highres_height"] == 360
    assert stored["thumb_width"] == 384 and stored["thumb_height"] == 216

    # Note: we intentionally did NOT write `frame_00001_00024_db_review.png` to disk —
    # both endpoints MUST fetch directly from the session DB `frame_images` table!
    hi_resp = client.get(f"/api/frames/{fid}/image", headers={"X-Small-Fling-Session": sid})
    assert hi_resp.status_code == 200
    assert hi_resp.headers.get("content-type") == "image/png"
    assert hi_resp.headers.get("X-Small-Fling-Image-Source") == "session_db_highres"
    assert hi_resp.content == png_bytes

    th_resp = client.get(
        f"/api/frames/{fid}/thumbnail?w=384&h=216&q=80&fmt=webp",
        headers={"X-Small-Fling-Session": sid},
    )
    assert th_resp.status_code == 200
    assert th_resp.headers.get("content-type") == "image/webp"
    assert th_resp.headers.get("X-Small-Fling-Image-Source") == "session_db_thumbnail"
    assert len(th_resp.content) > 0

    ov = client.get(f"/api/sessions/{sid}/database").json()["database"]
    assert ov["images"]["total_images"] == 1
    assert ov["images"]["total_highres_bytes"] == len(png_bytes)
    assert ov["images"]["total_thumbnail_bytes"] > 0

    client.delete(f"/api/sessions/{sid}")


@pytest.mark.asyncio
async def test_file_level_background_swarm_ocr_sandbox_recreation_and_map_accuracy(isolated_env):
    """
    Verifies the full `_map.md`-driven file-level background verification swarm:
      - Triggered when capture crosses `endLine` (`get_files_completed_by_line`)
      - Recreates files physically in the session's sandbox directory
      - Compares EVERY `_map.md` JSON attribute (`#`, `dir_path`, `name`, `path`, `startLine`, `endLine`, `lines`, `bytes`, `markers`, `sandbox`)
      - Broadcasts `file_swarm_verified` & updates `codescan_index` `swarm_stats` for left sidebar chips
      - Accurately detects BOTH 100% matched files (`fonts.d.ts`) AND `_map.md` vs OCR discrepancies (`preview.ts`)!
    """
    sess = session_manager.create_new_session(name="SwarmSession")
    sid = sess.session_id
    tok = set_current_session_id(sid)
    try:
        proj = db.create_project(
            "DIXUI_impact_part1.md",
            target_total_lines=20,
            bundle_id="bundle_dixui",
            bundle_name="DIXUI",
            part_number=1,
            total_parts=8,
            part_file_name="DIXUI_impact_part1.md",
        )
        pid = proj["id"]

        # Deliberately declare `preview.ts` as 5 lines in `_map.md` when OCR has 2 lines -> proves discrepancy detection!
        schema = _build_dixui_map_schema(fonts_bytes=FONTS_DTS_BYTES, preview_declared_lines=5)
        persist_bundle_map_to_session_db(
            "bundle_dixui",
            schema,
            map_file_name="DIXUI_impact_map.md",
            part_project_ids={1: pid},
            session_id=sid,
        )

        # Populate OCR document lines matching `fonts.d.ts` (L3..L12) and `preview.ts` (L14..L20)
        fonts_lines = FONTS_DTS_CONTENT.split("\n")
        preview_lines = PREVIEW_TS_CONTENT.split("\n")
        md_doc_lines = {
            1: "# DIXUI Part 1",
            2: "",
            3: "### 1. `DIXUI/.storybook/fonts.d.ts`",
            4: f"<!-- CODESCAN_FILE_START path=\"DIXUI/.storybook/fonts.d.ts\" lines={FONTS_DTS_LINES} size={FONTS_DTS_BYTES} -->",
            5: "```ts",
            6: fonts_lines[0],
            7: fonts_lines[1],
            8: fonts_lines[2],
            9: fonts_lines[3],
            10: fonts_lines[4],
            11: fonts_lines[5],
            12: "``` <!-- CODESCAN_FILE_END -->",
            13: "",
            14: "### 2. `DIXUI/.storybook/preview.ts`",
            15: f"<!-- CODESCAN_FILE_START path=\"DIXUI/.storybook/preview.ts\" lines=5 size={PREVIEW_TS_BYTES} -->",
            16: "```ts",
            17: preview_lines[0],
            18: preview_lines[1],
            19: "```",
            20: "<!-- CODESCAN_FILE_END -->",
        }
        # Note: put closing fence cleanly on L11/L12 style so extractor pulls exact 6 lines for fonts.d.ts
        md_doc_lines[12] = "<!-- CODESCAN_FILE_END -->"
        # Adjust lines so ``` closes cleanly right before END
        md_doc_lines = {
            1: "# DIXUI",
            2: "### 1. `DIXUI/.storybook/fonts.d.ts`",
            3: f"<!-- CODESCAN_FILE_START path=\"DIXUI/.storybook/fonts.d.ts\" lines={FONTS_DTS_LINES} size={FONTS_DTS_BYTES} -->",
            4: "```ts",
            5: fonts_lines[0],
            6: fonts_lines[1],
            7: fonts_lines[2],
            8: fonts_lines[3],
            9: fonts_lines[4],
            10: fonts_lines[5],
            11: "```",
            12: "<!-- CODESCAN_FILE_END -->",
            13: "",
            14: "### 2. `DIXUI/.storybook/preview.ts`",
            15: f"<!-- CODESCAN_FILE_START path=\"DIXUI/.storybook/preview.ts\" lines=5 size={PREVIEW_TS_BYTES} -->",
            16: "```ts",
            17: preview_lines[0],
            18: preview_lines[1],
            19: "```",
            20: "<!-- CODESCAN_FILE_END -->",
        }
        for ln, txt in md_doc_lines.items():
            state.document_lines[ln] = txt
            db.save_document_line(pid, ln, txt, True)

        # Verify `_map.md`-driven file completion detection at frontier_line = 12 (only File #1 ready!)
        ready_at_12 = get_files_completed_by_line(pid, 12, session_id=sid)
        assert [f["file_number"] for f in ready_at_12] == [1]

        ws_events: List[Dict[str, Any]] = []

        async def _capture_ws(msg: Dict[str, Any]):
            ws_events.append(msg)

        # Enqueue File #1 in background, then wait via Part/Bundle gate
        with patch.object(state.ws_manager, "broadcast", side_effect=_capture_ws):
            file_verification_swarm.enqueue_file(pid, ready_at_12[0], session_id=sid, run_rapidocr_on_missing=False, broadcast=True)
            gate_res = await file_verification_swarm.wait_for_project_files(pid, session_id=sid, timeout_s=15.0)
            assert gate_res["waited"] >= 1
            assert gate_res["timed_out"] is False

            # Now run File #2 via verify_project_files
            swarm_all = await file_verification_swarm.verify_project_files(
                pid,
                file_numbers=[2],
                session_id=sid,
                run_rapidocr_on_missing=False,
                broadcast=True,
            )

        assert swarm_all["files_processed"] == 1

        # 1. Verify File #1 (`fonts.d.ts`) recreated in Sandbox AND 100% attribute match!
        sbx_fonts = config.STORAGE_DIR / "sandbox" / sid / pid / "DIXUI" / ".storybook" / "fonts.d.ts"
        assert sbx_fonts.exists(), "Sandbox Recreation Agent must write fonts.d.ts to session sandbox!"
        assert sbx_fonts.read_text(encoding="utf-8") == FONTS_DTS_CONTENT
        assert sbx_fonts.stat().st_size == FONTS_DTS_BYTES

        # 2. Verify WS `file_swarm_verified` broadcasted updated sidebar chip stats for both files!
        swarm_ws = [e for e in ws_events if e.get("type") == "file_swarm_verified"]
        assert len(swarm_ws) == 2
        ev1 = next(e for e in swarm_ws if e["file_number"] == 1)
        assert ev1["entry"]["verification_status"] == "matched"
        assert ev1["entry"]["swarm_stats"]["map_accurate"] is True
        assert ev1["entry"]["swarm_stats"]["sandbox_matched"] is True
        assert ev1["entry"]["swarm_stats"]["mismatched"] == 0
        assert ev1["entry"]["swarm_stats"]["compared"] >= 9

        ev2 = next(e for e in swarm_ws if e["file_number"] == 2)
        assert ev2["entry"]["swarm_stats"]["map_accurate"] is False
        assert ev2["entry"]["attribute_checks"]["lines"]["matched"] is False
        assert ev2["entry"]["attribute_checks"]["lines"]["expected"] == 5
        assert ev2["entry"]["attribute_checks"]["lines"]["actual"] == 2

        # 3. Verify Reproduce-stage `_map.md` accuracy evaluation detects the exact discrepancy in part & bundle!
        full_md = "\n".join(md_doc_lines[i] for i in sorted(md_doc_lines.keys()))
        acc_report = evaluate_map_json_accuracy_vs_ocr(pid, reproduced_markdown=full_md, session_id=sid)
        assert acc_report["part_accuracy"]["files_verified"] == 2
        assert acc_report["part_accuracy"]["files_accurate"] == 1
        assert acc_report["part_accuracy"]["sandbox_files_recreated"] == 2
        assert acc_report["part_accuracy"]["map_accuracy_status"] == "discrepancy"
        assert any("partTotalLines" in d for d in acc_report["part_accuracy"]["discrepancies"])

        # 4. Verify SQLite `projects.codescan_index` persisted `swarm_stats` for sidebar reload!
        fresh_proj = db.get_project(pid)
        assert fresh_proj is not None
        cs_by_num = {int(e["file_number"]): e for e in fresh_proj["codescan_index"]}
        assert cs_by_num[1]["swarm_stats"]["sandbox_matched"] is True
        assert cs_by_num[2]["swarm_stats"]["mismatched"] >= 1
    finally:
        reset_current_session_id(tok)
        session_manager.remove_session(sid)


@pytest.mark.asyncio
async def test_delete_project_drops_dynamic_backend_tables_and_preserves_siblings(isolated_env):
    """
    Verifies that:
      1. Creating a project dynamically provisions per-project backend tables
         (`prj_<slug>_map_files`, `prj_<slug>_frame_images`,
         `prj_<slug>_verification_runs`, `prj_<slug>_reproduced_md`) in the session DB.
      2. Deleting one part via `DELETE /api/projects/{project_id}` executes `DROP TABLE`
         on all 4 dynamic tables for that project and removes its sandbox dir while keeping
         sibling parts and shared bundle map intact.
      3. Deleting the last part of a bundle drops its dynamic tables AND cleans the bundle
         map/map frames while leaving unrelated projects' dynamic tables untouched.
      4. `DELETE /api/projects/bundle/{bundle_id}` drops all dynamic tables for every part.
    """
    from services.session_db_manager import get_project_dynamic_table_names

    client = TestClient(server_main.app)
    r_s = client.post("/api/sessions", json={"name": "Dynamic Table Drop Lab"})
    assert r_s.status_code == 200
    sid = r_s.json()["session"]["session_id"]

    tok = set_current_session_id(sid)
    try:
        p1 = db.create_project(
            "DIXUI_impact_part1.md",
            bundle_id="bundle_dixui",
            bundle_name="DIXUI_impact",
            part_number=1,
            total_parts=2,
            part_file_name="DIXUI_impact_part1.md",
        )
        p2 = db.create_project(
            "DIXUI_impact_part2.md",
            bundle_id="bundle_dixui",
            bundle_name="DIXUI_impact",
            part_number=2,
            total_parts=2,
            part_file_name="DIXUI_impact_part2.md",
        )
        p_alpha = db.create_project(
            "Alpha_part1.md",
            bundle_id="bundle_alpha",
            bundle_name="Alpha",
            part_number=1,
            total_parts=1,
            part_file_name="Alpha_part1.md",
        )

        # Persist `_map.md` schema with 2 parts, capture frames, save reproduced md, create sandbox files
        two_part_schema = _build_dixui_map_schema()
        two_part_schema["totalParts"] = 2
        two_part_schema["parts"].append(
            {
                "fileName": "DIXUI_impact_part2.md",
                "part": "2 of 2",
                "partIndex": 2,
                "totalParts": 2,
                "filesInPart": 1,
                "totalProjectFiles": 3,
                "partSize": "1 KB",
                "partSizeBytes": 100,
                "partFileBytes": 50,
                "partTotalLines": 10,
                "partTotalChars": 100,
                "directoryStructure": [
                    {
                        "path": "src",
                        "files": [
                            {
                                "name": "app.ts",
                                "startLine": 1,
                                "endLine": 10,
                                "code_scan_index": {"#": 3, "path": "DIXUI/src/app.ts", "lines": 4, "bytes": 50},
                            }
                        ],
                    }
                ],
            }
        )
        persist_bundle_map_to_session_db(
            "bundle_dixui",
            two_part_schema,
            map_file_name="DIXUI_impact_map.md",
            part_project_ids={1: p1["id"], 2: p2["id"]},
            session_id=sid,
        )

        png_bytes = _make_real_png_bytes(color=(20, 40, 80))
        persist_captured_frame_images(
            "dixui_p1_f1",
            png_bytes,
            project_id=p1["id"],
            bundle_id="bundle_dixui",
            page_index=1,
            top_line=1,
            bottom_line=20,
            session_id=sid,
        )
        persist_captured_frame_images(
            "dixui_map_pg1",
            png_bytes,
            project_id="",
            bundle_id="bundle_dixui",
            is_map_frame=True,
            page_index=1,
            top_line=1,
            bottom_line=50,
            session_id=sid,
        )
        session_db_manager.record_file_verification_run(
            {"run_id": "run_p1_f1", "project_id": p1["id"], "bundle_id": "bundle_dixui", "part_index": 1, "file_number": 1, "file_path": "DIXUI/.storybook/fonts.d.ts", "status": "verified"},
            session_id=sid,
        )
        session_db_manager.save_reproduced_markdown(
            p1["id"],
            bundle_id="bundle_dixui",
            part_index=1,
            file_name="DIXUI_impact_part1.md",
            markdown_text="# Part 1\n",
            map_accurate=True,
            accuracy_pct=100.0,
            session_id=sid,
        )
        sbx_p1 = config.STORAGE_DIR / "sandbox" / sid / p1["id"] / "DIXUI" / "fonts.d.ts"
        sbx_p1.parent.mkdir(parents=True, exist_ok=True)
        sbx_p1.write_text("declare module '*.woff2';\n", encoding="utf-8")

        # Verify all 4 dynamically generated tables physically exist for p1, p2, and p_alpha
        exp_p1 = sorted(get_project_dynamic_table_names(p1["id"]).values())
        exp_p2 = sorted(get_project_dynamic_table_names(p2["id"]).values())
        exp_alpha = sorted(get_project_dynamic_table_names(p_alpha["id"]).values())

        assert session_db_manager.list_project_dynamic_tables(p1["id"], session_id=sid) == exp_p1
        assert session_db_manager.list_project_dynamic_tables(p2["id"], session_id=sid) == exp_p2
        assert session_db_manager.list_project_dynamic_tables(p_alpha["id"], session_id=sid) == exp_alpha

        ov_before = client.get(f"/api/sessions/{sid}/database").json()["database"]
        for t in exp_p1 + exp_p2 + exp_alpha:
            assert t in ov_before["dynamic_tables"]

        # Verify rows were actually populated inside p1's dynamic tables
        with session_db_manager.session_connection(sid) as h:
            names_p1 = get_project_dynamic_table_names(p1["id"])
            assert h.fetchone(f"SELECT COUNT(*) AS c FROM {names_p1['map_files']};")["c"] == 2
            assert h.fetchone(f"SELECT COUNT(*) AS c FROM {names_p1['frame_images']};")["c"] == 1
            assert h.fetchone(f"SELECT COUNT(*) AS c FROM {names_p1['verification_runs']};")["c"] == 1
            assert h.fetchone(f"SELECT COUNT(*) AS c FROM {names_p1['reproduced_md']};")["c"] == 1
    finally:
        reset_current_session_id(tok)

    # Delete Part 1 via REST API -> p1's 4 dynamic tables MUST be dropped; p2 & bundle_dixui stay!
    del1 = client.delete(f"/api/projects/{p1['id']}", headers={"X-Small-Fling-Session": sid})
    assert del1.status_code == 200
    assert sorted(del1.json()["dropped_tables"]) == exp_p1
    assert session_db_manager.list_project_dynamic_tables(p1["id"], session_id=sid) == []
    assert not sbx_p1.exists(), "Deleting project must remove its sandbox directory"
    assert session_db_manager.list_project_dynamic_tables(p2["id"], session_id=sid) == exp_p2
    assert session_db_manager.get_bundle_map_record("bundle_dixui", session_id=sid) is not None

    # Delete Part 2 (last part of bundle_dixui) -> p2's 4 dynamic tables dropped AND bundle_dixui map purged; p_alpha untouched!
    del2 = client.delete(f"/api/projects/{p2['id']}", headers={"X-Small-Fling-Session": sid})
    assert del2.status_code == 200
    assert sorted(del2.json()["dropped_tables"]) == exp_p2
    assert session_db_manager.list_project_dynamic_tables(p2["id"], session_id=sid) == []
    assert session_db_manager.get_bundle_map_record("bundle_dixui", session_id=sid) is None
    assert session_db_manager.get_frame_image_blob("dixui_map_pg1", session_id=sid) is None
    assert session_db_manager.list_project_dynamic_tables(p_alpha["id"], session_id=sid) == exp_alpha

    # Delete bundle_alpha via bundle delete endpoint -> p_alpha's dynamic tables dropped!
    del_b = client.delete("/api/projects/bundle/bundle_alpha", headers={"X-Small-Fling-Session": sid})
    assert del_b.status_code == 200
    assert sorted(del_b.json()["dropped_tables"]) == exp_alpha
    assert session_db_manager.list_project_dynamic_tables(p_alpha["id"], session_id=sid) == []

    ov_after = client.get(f"/api/sessions/{sid}/database").json()["database"]
    assert ov_after["dynamic_tables"] == []
    assert ov_after["projects_count"] == 0

    client.delete(f"/api/sessions/{sid}")


@pytest.mark.asyncio
async def test_delete_session_drops_all_descendant_projects_maps_files_and_dynamic_tables(isolated_env):
    """
    Verifies that deleting a session (`DELETE /api/sessions/{session_id}`) cascades and drops
    EVERY descendant object owned by that session:
      - SQLite projects, frames, document_lines, vfs_files, project_telemetry
      - Dynamically generated per-project backend tables (`prj_*`)
      - The session's dynamic database file + Control DB registry row
      - On-disk `_map.json` snapshot, `p0_map_*_pg*.png` captures, part frame PNGs,
        `bundle_scan_timelines/<bundle>.json`, `storage/bundles/<bundle>/`, and
        recreated sandbox files (`storage/sandbox/<session_id>/...`)
    While leaving another live session's projects, maps, files, dynamic tables, and DB 100% intact!
    """
    from services.bundle_map_parser import get_bundle_maps_dir
    from services.session_db_manager import get_project_dynamic_table_names

    client = TestClient(server_main.app)
    r_vic = client.post("/api/sessions", json={"name": "Victim Session"})
    r_sur = client.post("/api/sessions", json={"name": "Survivor Session"})
    assert r_vic.status_code == 200 and r_sur.status_code == 200
    sid_vic = r_vic.json()["session"]["session_id"]
    sid_sur = r_sur.json()["session"]["session_id"]

    png_bytes = _make_real_png_bytes(color=(30, 50, 90))
    bmaps_dir = get_bundle_maps_dir()
    bmaps_dir.mkdir(parents=True, exist_ok=True)
    timelines_dir = config.STORAGE_DIR / "bundle_scan_timelines"
    timelines_dir.mkdir(parents=True, exist_ok=True)
    bundles_dir = config.STORAGE_DIR / "bundles"
    bundles_dir.mkdir(parents=True, exist_ok=True)

    # Populate Victim Session with project, frames, document lines, vfs_files, _map.md artifacts, sandbox files & dynamic tables
    tok_v = set_current_session_id(sid_vic)
    try:
        pv1 = db.create_project(
            "DIXUI_impact_part1.md",
            bundle_id="bundle_dixui_victim",
            bundle_name="DIXUI_impact",
            part_number=1,
            total_parts=1,
            part_file_name="DIXUI_impact_part1.md",
        )
        assert pv1.get("session_id") == sid_vic
        dixui_schema = _build_dixui_map_schema()
        persist_bundle_map_to_session_db(
            "bundle_dixui_victim",
            dixui_schema,
            map_file_name="DIXUI_impact_map.md",
            part_project_ids={1: pv1["id"]},
            session_id=sid_vic,
        )
        vic_frame_png = state.FRAMES_DIR / "vic_part_pg1.png"
        vic_frame_png.write_bytes(png_bytes)
        db.save_frame(pv1["id"], "vic_part_pg1", "vic_part_pg1.png", 1, 1, 20, "[]", 0)
        db.save_document_line(pv1["id"], 1, "# Victim MD line", True)
        db.save_vfs_files(
            pv1["id"],
            [{"path": "DIXUI/.storybook/fonts.d.ts", "normalized_path": "DIXUI/.storybook/fonts.d.ts", "ext": ".ts", "content": FONTS_DTS_CONTENT}],
        )
        persist_captured_frame_images(
            "vic_part_pg1",
            png_bytes,
            project_id=pv1["id"],
            bundle_id="bundle_dixui_victim",
            page_index=1,
            session_id=sid_vic,
        )
        vic_map_json = bmaps_dir / "bundle_dixui_victim_map.json"
        vic_map_json.write_text(json.dumps(dixui_schema), encoding="utf-8")
        vic_map_png = state.FRAMES_DIR / "p0_map_dixui_impact_map_md_pg1.png"
        vic_map_png.write_bytes(png_bytes)
        vic_timeline = timelines_dir / "bundle_dixui_victim.json"
        vic_timeline.write_text('{"events": []}', encoding="utf-8")
        vic_bundle_dir = bundles_dir / "bundle_dixui_victim"
        vic_bundle_dir.mkdir(parents=True, exist_ok=True)
        (vic_bundle_dir / "DIXUI_impact_part1.md").write_text("# exported\n", encoding="utf-8")
        vic_sbx_file = config.STORAGE_DIR / "sandbox" / sid_vic / pv1["id"] / "DIXUI" / ".storybook" / "fonts.d.ts"
        vic_sbx_file.parent.mkdir(parents=True, exist_ok=True)
        vic_sbx_file.write_text(FONTS_DTS_CONTENT, encoding="utf-8")
    finally:
        reset_current_session_id(tok_v)

    # Populate Survivor Session with its own isolated project, map, frame, sandbox file & dynamic tables
    tok_s = set_current_session_id(sid_sur)
    try:
        ps1 = db.create_project(
            "MatrixCore_part1.md",
            bundle_id="bundle_matrix_survivor",
            bundle_name="MatrixCore",
            part_number=1,
            total_parts=1,
            part_file_name="MatrixCore_part1.md",
        )
        sur_schema = _build_dixui_map_schema()
        sur_schema["projectName"] = "MatrixCore"
        persist_bundle_map_to_session_db(
            "bundle_matrix_survivor",
            sur_schema,
            map_file_name="MatrixCore_map.md",
            part_project_ids={1: ps1["id"]},
            session_id=sid_sur,
        )
        sur_frame_png = state.FRAMES_DIR / "sur_part_pg1.png"
        sur_frame_png.write_bytes(png_bytes)
        db.save_frame(ps1["id"], "sur_part_pg1", "sur_part_pg1.png", 1, 1, 20, "[]", 0)
        sur_map_json = bmaps_dir / "bundle_matrix_survivor_map.json"
        sur_map_json.write_text(json.dumps(sur_schema), encoding="utf-8")
        sur_map_png = state.FRAMES_DIR / "p0_map_matrixcore_map_md_pg1.png"
        sur_map_png.write_bytes(png_bytes)
        sur_sbx_file = config.STORAGE_DIR / "sandbox" / sid_sur / ps1["id"] / "MatrixCore" / "index.ts"
        sur_sbx_file.parent.mkdir(parents=True, exist_ok=True)
        sur_sbx_file.write_text("export const ok = true;\n", encoding="utf-8")
    finally:
        reset_current_session_id(tok_s)

    vic_db_file = isolated_env["data_dir"] / "sessions" / f"{make_session_db_name(sid_vic)}.db"
    sur_db_file = isolated_env["data_dir"] / "sessions" / f"{make_session_db_name(sid_sur)}.db"
    assert vic_db_file.exists() and sur_db_file.exists()
    exp_vic_tables = sorted(get_project_dynamic_table_names(pv1["id"]).values())
    exp_sur_tables = sorted(get_project_dynamic_table_names(ps1["id"]).values())
    assert session_db_manager.list_project_dynamic_tables(pv1["id"], session_id=sid_vic) == exp_vic_tables
    assert session_db_manager.list_project_dynamic_tables(ps1["id"], session_id=sid_sur) == exp_sur_tables

    # Delete Victim Session -> ALL descendant objects MUST be dropped/deleted!
    del_resp = client.delete(f"/api/sessions/{sid_vic}", headers={"X-Small-Fling-Session": sid_sur})
    assert del_resp.status_code == 200
    desc_rep = del_resp.json()["deleted_descendants"]
    assert pv1["id"] in desc_rep["deleted_project_ids"]
    assert "bundle_dixui_victim" in desc_rep["deleted_bundle_ids"]
    assert sorted(desc_rep["dropped_tables"]) == exp_vic_tables
    assert desc_rep["dropped_database"] == make_session_db_name(sid_vic)

    # 1. Victim project, frames, document lines & vfs_files are GONE from SQLite
    assert db.get_project(pv1["id"]) is None
    assert db.get_frames(pv1["id"]) == []
    assert db.get_document_lines(pv1["id"]) == {}
    assert db.get_vfs_files(pv1["id"]) == []

    # 2. Victim dynamic DB, map JSON, map PNG, part PNG, timeline, bundle dir & sandbox dir are ALL GONE
    assert not vic_db_file.exists()
    assert not vic_map_json.exists()
    assert not vic_map_png.exists()
    assert not vic_frame_png.exists()
    assert not vic_timeline.exists()
    assert not vic_bundle_dir.exists()
    assert not (config.STORAGE_DIR / "sandbox" / sid_vic).exists()

    # 3. Control DB no longer lists Victim Session
    reg_sids = {r["session_id"] for r in session_db_manager.list_registered_sessions()}
    assert sid_vic not in reg_sids
    assert sid_sur in reg_sids

    # 4. Survivor Session & ALL of its descendant projects, maps, frames, sandbox files & dynamic tables are 100% INTACT!
    assert db.get_project(ps1["id"]) is not None
    assert len(db.get_frames(ps1["id"])) == 1
    assert sur_db_file.exists()
    assert sur_map_json.exists()
    assert sur_map_png.exists()
    assert sur_frame_png.exists()
    assert sur_sbx_file.exists()
    assert session_db_manager.list_project_dynamic_tables(ps1["id"], session_id=sid_sur) == exp_sur_tables
    assert session_db_manager.get_bundle_map_record("bundle_matrix_survivor", session_id=sid_sur) is not None

    # Clean up survivor session too
    del_sur = client.delete(f"/api/sessions/{sid_sur}")
    assert del_sur.status_code == 200
    assert db.get_project(ps1["id"]) is None
    assert not sur_db_file.exists()
    assert not (config.STORAGE_DIR / "sandbox" / sid_sur).exists()


def test_postgres_drop_table_cascade_sql_and_default_session_reset(isolated_env):
    """
    Verifies:
      1. PostgreSQL dialect DDL (`is_pg=True`) emits `BYTEA`/`BIGINT`/`DOUBLE PRECISION`
         for all 4 per-project dynamic tables and `_drop_table_on_handle` emits
         `DROP TABLE IF EXISTS "<table_name>" CASCADE` on PostgreSQL cursors.
      2. Deleting `default` session (`DELETE /api/sessions/default`) drops all descendant
         projects, maps, sandbox files, and dynamic per-project tables owned by `default`
         while keeping the `default` session slot alive and clean.
    """
    from services.session_db_manager import (
        _DBSessionHandle,
        _project_dynamic_ddl,
        get_project_dynamic_table_names,
    )

    pid_demo = "proj_pg_12345"
    ddl_items = _project_dynamic_ddl(pid_demo, is_pg=True)
    assert len(ddl_items) == 4
    ddl_by_role = {role: sql_txt for role, _, sql_txt in ddl_items}
    assert "BYTEA" in ddl_by_role["frame_images"]
    assert "BIGINT" in ddl_by_role["map_files"]
    assert "DOUBLE PRECISION" in ddl_by_role["map_files"]

    # Verify PostgreSQL DROP TABLE IF EXISTS <ident> CASCADE execution
    executed_sql: List[str] = []

    class _FakePgCursor:
        def execute(self, stmt, params=None):
            if hasattr(stmt, "as_string"):
                # psycopg.sql.Composed without live connection: inspect SQL pieces
                executed_sql.append(repr(stmt))
            else:
                executed_sql.append(str(stmt))

    class _FakePgConn:
        def cursor(self):
            return _FakePgCursor()
        def commit(self):
            pass

    pg_handle = _DBSessionHandle(_FakePgConn(), is_pg=True)
    names = get_project_dynamic_table_names(pid_demo)
    for tbl in names.values():
        assert session_db_manager._drop_table_on_handle(pg_handle, tbl) is True
    assert len(executed_sql) == 4
    assert all("DROP TABLE IF EXISTS" in s and "CASCADE" in s for s in executed_sql)

    # Verify `DELETE /api/sessions/default` clears default session descendants & dynamic tables
    client = TestClient(server_main.app)
    tok = set_current_session_id(DEFAULT_SESSION_ID)
    try:
        p_def = db.create_project(
            "DefaultProj_part1.md",
            bundle_id="bundle_default_reset",
            bundle_name="DefaultProj",
            part_number=1,
            total_parts=1,
            part_file_name="DefaultProj_part1.md",
        )
        sbx_def = config.STORAGE_DIR / "sandbox" / DEFAULT_SESSION_ID / p_def["id"] / "a.ts"
        sbx_def.parent.mkdir(parents=True, exist_ok=True)
        sbx_def.write_text("export const x = 1;\n", encoding="utf-8")
        exp_def_tables = sorted(get_project_dynamic_table_names(p_def["id"]).values())
        assert session_db_manager.list_project_dynamic_tables(p_def["id"], session_id=DEFAULT_SESSION_ID) == exp_def_tables
    finally:
        reset_current_session_id(tok)

    del_def = client.delete(f"/api/sessions/{DEFAULT_SESSION_ID}")
    assert del_def.status_code == 200
    body = del_def.json()
    assert body["was_default_reset"] is True
    assert p_def["id"] in body["deleted_descendants"]["deleted_project_ids"]
    assert sorted(body["deleted_descendants"]["dropped_tables"]) == exp_def_tables
    assert db.get_project(p_def["id"]) is None
    assert not sbx_def.exists()
    assert session_db_manager.list_project_dynamic_tables(p_def["id"], session_id=DEFAULT_SESSION_ID) == []
    # Default session remains available and clean
    assert any(s["session_id"] == DEFAULT_SESSION_ID for s in body["sessions"])
