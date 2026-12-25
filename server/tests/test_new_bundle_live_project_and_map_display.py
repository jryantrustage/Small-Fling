"""
Regression tests for:
  "After selecting new and bundle detection takes place, the project is not being displayed
   during the scan, therefore the images are not being displayed."

Verifies:
  1. Immediately after `+ New` / folder bundle detection (`predetermine_bundle_from_folder_screenshot`
     with `strict_new_project=True, reopen_editor=False`), the newly detected bundle project is
     created and activated in SQLite right away (without waiting for 500+ `_map.md` pages to finish)
     while leaving any existing unrelated project 100% untouched.
  2. Stale `codescan_index` entries from a prior project are purged on reset so Monitor & UI never
     show another project's file count or filenames during a fresh G1 scan.
  3. During live G1 `_map.md` capture (`PartMetadataScanNode`):
     - Stale snapshots from previous runs do NOT leak stale frame counts (e.g. 501) into live UI/Monitor.
     - Each captured page broadcasts `map_frame_captured` with real `top_line`/`bottom_line`,
       updates `resolve_bundle_map_artifact`, `list_bundle_map_summaries`, and
       `device_monitor_service.get_recent_captures_snapshot` with `text_capture_health.status == "ok"`
       and `project_name == "CommonUI_develop"` (never `"Small-Fling"`).
  4. If the scan is cancelled/interrupted mid-map-capture, the project remains visible and the
     captured live map frames are checkpointed with their line bounds intact.
"""

import asyncio
import copy
import json
import sys
from pathlib import Path
from typing import Any, Dict, List
from unittest.mock import AsyncMock, patch

import cv2
import numpy as np
import pytest

SERVER_DIR = Path(__file__).resolve().parents[1]
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

import config
import db
from dag_nodes.base import DagBlackboard
from dag_nodes.part_metadata_scan_node import PartMetadataScanNode
from services import device_monitor_service as dms
from services import state
from services import ui_automator_service as uas
from services.bundle_map_parser import (
    invalidate_bundle_map_summaries_cache,
    list_bundle_map_summaries,
    resolve_bundle_map_artifact,
)
from services.session_manager import (
    DEFAULT_SESSION_ID,
    reset_current_session_id,
    session_manager,
    set_current_session_id,
)


def _render_commonui_folder_image() -> np.ndarray:
    img = np.full((1024, 1280, 3), (31, 31, 31), dtype=np.uint8)
    cv2.putText(img, "Teams", (42, 72), cv2.FONT_HERSHEY_SIMPLEX, 0.75, (235, 235, 235), 2, cv2.LINE_AA)
    cv2.putText(img, "CommonUI_develop", (110, 148), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (245, 245, 245), 2, cv2.LINE_AA)
    cv2.putText(img, "CommonUI_develop_map.md", (110, 238), cv2.FONT_HERSHEY_SIMPLEX, 0.78, (242, 242, 242), 2, cv2.LINE_AA)
    cv2.putText(img, "675.81 KB, Modified on 12/25/26", (110, 266), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (165, 165, 165), 1, cv2.LINE_AA)
    cv2.putText(img, "CommonUI_develop_part1.md", (110, 326), cv2.FONT_HERSHEY_SIMPLEX, 0.78, (242, 242, 242), 2, cv2.LINE_AA)
    cv2.putText(img, "845.97 KB, Modified on 12/25/26", (110, 354), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (165, 165, 165), 1, cv2.LINE_AA)
    cv2.putText(img, "CommonUI_develop_part2.md", (110, 414), cv2.FONT_HERSHEY_SIMPLEX, 0.78, (242, 242, 242), 2, cv2.LINE_AA)
    cv2.putText(img, "790.12 KB, Modified on 12/25/26", (110, 442), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (165, 165, 165), 1, cv2.LINE_AA)
    return img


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
    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    frames_dir = tmp_path / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    storage_dir = tmp_path / "storage"
    storage_dir.mkdir(parents=True, exist_ok=True)

    db.DB_PATH = data_dir / "test_live_new_bundle.db"
    state.FRAMES_DIR = frames_dir
    config.STORAGE_DIR = storage_dir
    db.ALL_FRAMES_DIRS[:] = [frames_dir]
    state.DIAGNOSTICS_TRACE_FILE = tmp_path / "trace.json"
    state._WORKSPACE_MIRROR_TRACE_FILE = tmp_path / "mirror_trace.json"
    db.init_db()
    invalidate_bundle_map_summaries_cache()

    tok = set_current_session_id(DEFAULT_SESSION_ID)
    try:
        state.captured_frames.clear()
        state.document_lines.clear()
        state.recapture_queue.clear()
        state.active_project_background_tasks.clear()
        state.clear_deleted_project_id()
        state.clear_deleted_bundle_suppression()
        state.capture_loop_running = False
        state.bundle_detect_running = False
        state.reset_multipart_and_codescan_state(persist_trace=False)
        state.refresh_dag_state_from_catalog()
        def_sess = session_manager.get_session(DEFAULT_SESSION_ID)
        if def_sess:
            def_sess.clear_all_cancel()
            def_sess.running_group_tasks.clear()
            def_sess.active_project_id = None
            def_sess.detached = False
    finally:
        reset_current_session_id(tok)

    try:
        yield {"tmp_path": tmp_path, "data_dir": data_dir, "frames_dir": frames_dir}
    finally:
        tok2 = set_current_session_id(DEFAULT_SESSION_ID)
        try:
            def_sess = session_manager.get_session(DEFAULT_SESSION_ID)
            if def_sess:
                def_sess.clear_all_cancel()
                def_sess.running_group_tasks.clear()
                def_sess.active_project_id = None
                def_sess.detached = False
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
            state.capture_loop_running = False
            state.bundle_detect_running = False
            state.clear_deleted_project_id()
            state.clear_deleted_bundle_suppression()
        finally:
            reset_current_session_id(tok2)

        db.close_all_connections()
        db.DB_PATH = orig_db_path
        state.FRAMES_DIR = orig_frames_dir
        config.STORAGE_DIR = orig_storage_dir
        db.ALL_FRAMES_DIRS[:] = orig_all_dirs
        state.DIAGNOSTICS_TRACE_FILE = orig_trace_file
        state._WORKSPACE_MIRROR_TRACE_FILE = orig_mirror_trace_file
        invalidate_bundle_map_summaries_cache()


@pytest.mark.asyncio
async def test_new_bundle_detect_creates_project_immediately_and_clears_stale_codescan(isolated_env, monkeypatch):
    """Clicking + New immediately creates/activates CommonUI_develop after folder detection without waiting for _map.md OCR."""
    # Pre-seed an unrelated project AND stale telemetry codescan_index from a deleted project
    ins = db.create_project(
        name="InsuranceApp_impact_part8",
        target_total_lines=934,
        bundle_id="bundle_insuranceapp_impact",
        bundle_name="InsuranceApp_impact",
        part_number=8,
        total_parts=8,
        part_file_name="InsuranceApp_impact_part8.md",
    )
    state.latest_telemetry["codescan_index"] = [
        {"file_number": 1, "path": "InsuranceApp/respBody.json", "short_name": "respBody.json", "start_line": 1, "end_line": 100}
    ]
    state.latest_telemetry["codescan_index_project_id"] = "deleted_old_proj"
    state.orchestration_state["codescan_index"] = list(state.latest_telemetry["codescan_index"])

    # Simulate `+ New` detaching the previous session before folder detection runs
    def_sess = session_manager.get_session(DEFAULT_SESSION_ID)
    def_sess.detached = True
    def_sess.active_project_id = None
    assert db.get_active_project() is None

    folder_img = _render_commonui_folder_image()
    ok_enc, enc_buf = cv2.imencode(".png", folder_img)
    assert ok_enc
    folder_bytes = enc_buf.tobytes()

    async def fake_capture(serial, disp_id, actions=None, ensure_auth=True):
        return folder_bytes, folder_img

    monkeypatch.setattr(uas, "_capture_decoded_frame", fake_capture)
    monkeypatch.setattr(uas, "get_active_adb_serial", lambda s=None: asyncio.sleep(0, result="TEST_PIXEL8"))
    monkeypatch.setattr(uas, "detect_external_display_id", lambda s=None: asyncio.sleep(0, result=4))

    ws_events: List[Dict[str, Any]] = []

    async def fake_broadcast(msg: Dict[str, Any]):
        ws_events.append(msg)

    with patch.object(state.ws_manager, "broadcast", side_effect=fake_broadcast):
        res = await uas.predetermine_bundle_from_folder_screenshot(
            serial="TEST_PIXEL8",
            display_id=4,
            reopen_editor=False,
            force_rescan=True,
            inspect_part_contents=False,
            strict_new_project=True,
            protected_project_ids=[ins["id"]],
        )

    assert res["status"] == "success"
    # CRITICAL: Project MUST already exist and be active right after folder detection!
    active_now = db.get_active_project()
    assert active_now is not None, "Newly detected bundle project must be created immediately for UI display!"
    assert active_now["id"] != ins["id"]
    assert active_now["bundle_id"] == "bundle_commonui_develop"
    assert active_now["bundle_name"].lower() == "commonui_develop"
    assert any(ev.get("type") == "project_switched" and (ev.get("project") or {}).get("id") == active_now["id"] for ev in ws_events)

    # Existing unrelated project MUST remain 100% intact
    ins_after = db.get_project(ins["id"])
    assert ins_after is not None
    assert ins_after["bundle_id"] == "bundle_insuranceapp_impact"
    assert ins_after["target_total_lines"] == 934

    # Monitor evaluation MUST report CommonUI_develop (NEVER "Small-Fling") and 0 stale InsuranceApp files!
    ev = dms.evaluate_data_driven_progress(readonly=True)
    assert ev["project_name"].lower() == "commonui_develop"
    assert ev["map_expected_files"] == 0
    assert "respBody.json" not in (ev.get("active_file_name") or "")


@pytest.mark.asyncio
async def test_live_map_scan_streams_frames_clears_stale_snapshot_and_reports_healthy_monitor(isolated_env, monkeypatch):
    """During active G1 `_map.md` capture, live frames stream to WS/API/Monitor without stale 501-frame leaks."""
    data_dir = isolated_env["data_dir"]
    frames_dir = isolated_env["frames_dir"]

    # Seed a STALE midnight snapshot with 501 old frames for the same bundle
    maps_dir = data_dir / "bundle_maps"
    maps_dir.mkdir(parents=True, exist_ok=True)
    stale_snap = maps_dir / "bundle_commonui_develop_map.json"
    stale_snap.write_text(
        json.dumps({
            "bundle_id": "bundle_commonui_develop",
            "bundle_name": "CommonUI_develop",
            "map_file_name": "CommonUI_develop_map.md",
            "map_frames_captured": 501,
            "map_frames": [
                {"page_index": i, "frame_id": f"p0_map_commonui_develop_map_md_pg{i}", "top_line": 0, "bottom_line": 0}
                for i in range(1, 502)
            ],
            "parts": [],
        }),
        encoding="utf-8",
    )

    ws_events: List[Dict[str, Any]] = []
    mid_scan_checks: Dict[str, Any] = {}

    async def fake_broadcast(msg: Dict[str, Any]):
        ws_events.append(msg)

    async def fake_open_map(**kwargs):
        return {"status": "success", "success": True, "opened_file_name": "CommonUI_develop_map.md", "actions": []}

    async def fake_inspect_map_retry(**kwargs):
        on_page = kwargs.get("on_page_captured_cb")
        pos_node = state.dag_state.setdefault("nodes", {}).setdefault("map_position_verify", {})
        pos_node["eof_line"] = 21781

        # Snapshot 0-frame live G1 state BEFORE Page 1 lands
        mid_scan_checks["monitor_captures_pre_pg1"] = dms.get_recent_captures_snapshot(limit=10, source="auto")

        # Simulate capturing Page 1 and Page 2 live to disk
        png_bytes = b"\x89PNG\r\n\x1a\n" + b"FAKEPNG" * 400
        for pg, top_l, bot_l in ((1, 1, 24), (2, 25, 48)):
            fid = f"p0_map_commonui_develop_map_md_pg{pg}"
            fp = frames_dir / f"{fid}.png"
            fp.write_bytes(png_bytes)
            if on_page is not None:
                await on_page(
                    {
                        "page_index": pg,
                        "frame_id": fid,
                        "filename": fp.name,
                        "file_path": str(fp),
                        "file_size": len(png_bytes),
                        "top_line": top_l,
                        "safe_bottom_line": bot_l,
                        "bottom_line": bot_l,
                        "lines_count": bot_l - top_l + 1,
                        "captured_at": f"2026-12-25T09:15:0{pg}",
                    },
                    bot_l,
                    False,
                )

        # Snapshot MID-SCAN state across APIs, bundle_map_parser, and device_monitor_service!
        mid_scan_checks["stale_snap_exists"] = stale_snap.exists()
        mid_scan_checks["active_project"] = db.get_active_project()
        mid_scan_checks["summaries"] = list_bundle_map_summaries()
        mid_scan_checks["artifact"] = resolve_bundle_map_artifact(
            "bundle_commonui_develop",
            "CommonUI_develop",
            "CommonUI_develop_map.md",
        )
        mid_scan_checks["monitor_eval"] = dms.evaluate_data_driven_progress(readonly=True)
        mid_scan_checks["mobile_dashboard"] = dms.get_mobile_dashboard_snapshot()
        mid_scan_checks["monitor_captures"] = dms.get_recent_captures_snapshot(limit=10, source="auto")
        mid_scan_checks["monitor_captures_map_source"] = dms.get_recent_captures_snapshot(
            limit=10,
            source="map",
            bundle_id="bundle_commonui_develop",
        )

        # Simulate mid-scan cancellation to verify partial live capture persistence!
        raise asyncio.CancelledError("Simulated mid-scan cancel")

    monkeypatch.setattr(uas, "scan_existing_map_frames_from_disk", lambda **kw: asyncio.sleep(0, result=None))
    monkeypatch.setattr(uas, "open_bundle_map_file_in_teams", fake_open_map)
    monkeypatch.setattr(uas, "inspect_bundle_map_with_retry", fake_inspect_map_retry)

    node = PartMetadataScanNode()
    bb = DagBlackboard(
        active_serial="REAL_PIXEL8",
        display_id=4,
        payload={
            "bundle_id": "bundle_commonui_develop",
            "bundle_name": "CommonUI_develop",
            "map_file_name": "CommonUI_develop_map.md",
            "total_parts": 9,
            "predetermined_parts": [
                {"part_number": 1, "file_name": "CommonUI_develop_part1.md", "base_prefix": "CommonUI_develop"}
            ],
            "strict_new_project": True,
        },
    )

    with patch.object(state.ws_manager, "broadcast", side_effect=fake_broadcast):
        with pytest.raises(asyncio.CancelledError):
            await node.execute_core(bb)

    # 1. Stale 501-frame snapshot was removed BEFORE capture started
    assert mid_scan_checks["stale_snap_exists"] is False
    # 2. Project was created and active BEFORE/DURING capture
    assert mid_scan_checks["active_project"] is not None
    assert mid_scan_checks["active_project"]["bundle_id"] == "bundle_commonui_develop"
    # 3. Live WebSocket `map_frame_captured` events streamed for both pages with exact line numbers
    map_ws = [ev for ev in ws_events if ev.get("type") == "map_frame_captured"]
    assert len(map_ws) == 2
    assert map_ws[0]["frame"]["top_line"] == 1 and map_ws[0]["frame"]["bottom_line"] == 24
    assert map_ws[1]["frame"]["top_line"] == 25 and map_ws[1]["frame"]["bottom_line"] == 48
    assert map_ws[1]["map_frames_captured"] == 2
    # 4. Bundle map summaries & artifact show EXACT live count = 2 (NEVER stale 501!)
    assert mid_scan_checks["summaries"]["bundle_commonui_develop"]["map_frames_captured"] == 2
    assert mid_scan_checks["summaries"]["bundle_commonui_develop"]["live_capturing"] is True
    assert len(mid_scan_checks["artifact"]["map_frames"]) == 2
    assert mid_scan_checks["artifact"]["map_frames"][1]["top_line"] == 25
    assert mid_scan_checks["artifact"]["map_frames"][1]["bottom_line"] == 48
    # 5. Mobile Monitor sees real project name ("CommonUI_develop"), exact 2 live frames, latest_capture preview, and healthy text capture!
    pre_pg1 = mid_scan_checks["monitor_captures_pre_pg1"]
    assert pre_pg1["is_map_captures"] is True
    assert pre_pg1["live_capturing"] is True
    assert mid_scan_checks["monitor_eval"]["project_name"] == "CommonUI_develop"
    assert mid_scan_checks["monitor_eval"]["map_info"]["map_frames_captured"] == 2
    assert mid_scan_checks["monitor_eval"]["map_info"]["live_capturing"] is True
    sel_dash = mid_scan_checks["mobile_dashboard"]["selected_session"]
    assert sel_dash["map_info"]["live_capturing"] is True
    latest_cap = sel_dash["latest_capture"]
    assert latest_cap is not None
    assert latest_cap["is_map_frame"] is True
    assert latest_cap["live_capturing"] is True
    assert latest_cap["page_index"] == 2
    assert latest_cap["top_line"] == 25 and latest_cap["bottom_line"] == 48
    assert "&v=" in latest_cap["thumbnail_url"]
    assert "?v=" in latest_cap["image_url"]

    cap_snap = mid_scan_checks["monitor_captures"]
    assert cap_snap["is_map_captures"] is True
    assert cap_snap["live_capturing"] is True
    assert cap_snap["read_only_browse"] is False
    assert cap_snap["total_frames_count"] == 2
    assert cap_snap["frames"][0]["page_index"] == 2  # newest-first
    assert cap_snap["frames"][0]["top_line"] == 25
    assert cap_snap["frames"][0]["bottom_line"] == 48
    assert "&v=" in cap_snap["frames"][0]["thumbnail_url"]
    assert cap_snap["text_capture_health"]["status"] == "ok"
    assert cap_snap["text_capture_health"]["line_tracking_ok"] is True

    # Explicit source="map" on the live capturing bundle stays live (not frozen read_only_browse!)
    cap_map_src = mid_scan_checks["monitor_captures_map_source"]
    assert cap_map_src["is_map_captures"] is True
    assert cap_map_src["live_capturing"] is True
    assert cap_map_src["read_only_browse"] is False
    assert cap_map_src["total_frames_count"] == 2

    # 6. After mid-scan cancellation, partial live checkpoint was persisted with exact line bounds
    assert stale_snap.exists()
    persisted = json.loads(stale_snap.read_text(encoding="utf-8"))
    assert persisted["map_frames_captured"] == 2
    assert persisted["map_frames"][1]["bottom_line"] == 48
