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
