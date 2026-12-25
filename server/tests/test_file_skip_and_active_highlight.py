"""
End-to-end regression tests for:
  1. Left-sidebar active-file tracking (`active_codescan_file` telemetry published per frame).
  2. Flagging files to skip via REST API (`/api/projects/{id}/files/skip` and queued-part
     `/api/bundles/{bundle_id}/parts/{part_number}/files/skip`) with SQLite + `_map.json` persistence.
  3. Map-driven skip boundary planning (`start_line` / `end_line` from `_map.md`) &
     jumping directly to the next non-skipped file's start position in G3 capture.
  4. Fast-skipping an entire single-file part (like Part 7 Postman collection) through
     G3, Pre-OCR 0-Gap Gate, and G4 so multi-part chaining advances directly to Part 8.
  5. Attribute reconciliation & VFS verification excusing skipped files cleanly (0 false mismatches).
"""
import asyncio
import copy
import json
import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import cv2
import numpy as np
from fastapi.testclient import TestClient

SERVER_DIR = Path(__file__).resolve().parents[1]
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))


def _make_dummy_png(val: int = 24) -> bytes:
    img = np.full((640, 960, 3), val, dtype=np.uint8)
    ok, buf = cv2.imencode(".png", img)
    assert ok
    return buf.tobytes()


# ---------------------------------------------------------------------------
# 1. Map-Driven Skip Jump Planning (Middle File & Contiguous Skipped Block)
# ---------------------------------------------------------------------------

def test_skip_file_plan_jumps_to_next_file_start_marker():
    from services.part_skip_service import extract_skipped_line_ranges, plan_skip_jump_from_line

    idx = [
        {
            "file_number": 1,
            "path": "InsuranceApp/src/App.ts",
            "normalized_path": "InsuranceApp/src/App.ts",
            "short_name": "App.ts",
            "start_line": 3,
            "end_line": 50,
            "lines": 45,
            "size": 1200,
            "chars": 1200,
            "skipped": False,
        },
        {
            "file_number": 2,
            "path": "InsuranceApp/src/InsuranceProviderAdapter.postman_collection.json",
            "normalized_path": "InsuranceApp/src/InsuranceProviderAdapter.postman_collection.json",
            "short_name": "InsuranceProviderAdapter.postman_collection.json",
            "start_line": 53,
            "end_line": 500,
            "lines": 445,
            "size": 1043298,
            "chars": 1043298,
            "skipped": True,
        },
        {
            "file_number": 3,
            "path": "InsuranceApp/src/Controller.ts",
            "normalized_path": "InsuranceApp/src/Controller.ts",
            "short_name": "Controller.ts",
            "start_line": 503,
            "end_line": 700,
            "lines": 195,
            "size": 5400,
            "chars": 5400,
            "skipped": False,
        },
    ]

    # Non-skipped line inside File 1 -> no skip
    assert plan_skip_jump_from_line(10, codescan_index=idx, target_total_lines=700) is None

    # Crossing into File 2 (at heading L51 or mid-file L120) -> jumps directly to File 3 heading L501 (before L503 marker)
    for cursor_ln in (51, 53, 120, 500):
        plan = plan_skip_jump_from_line(cursor_ln, codescan_index=idx, target_total_lines=700)
        assert plan is not None
        assert plan["should_skip"] is True
        assert plan["action"] == "jump_to_next_file"
        assert plan["skip_start_line"] == 51
        assert plan["skip_end_line"] == 500
        assert plan["next_file_name"] == "Controller.ts"
        assert plan["next_start_line"] == 501
        assert plan["next_file_marker_start_line"] == 503
        assert plan["all_remaining_skipped"] is False

    ranges = extract_skipped_line_ranges(codescan_index=idx, target_total_lines=700)
    assert ranges == [(51, 500)]


# ---------------------------------------------------------------------------
# 2. Part 7 Single-File Postman Collection Skip: REST API + G3 + Pre-OCR + G4
# ---------------------------------------------------------------------------

def test_skip_part7_postman_collection_via_api_fast_completes_g3_and_g4(tmp_path, monkeypatch):
    import db
    import main as app_main
    from services import part_decoupled_capture_service as pdcs, state

    orig_tel = copy.deepcopy(state.latest_telemetry)
    orig_orch = copy.deepcopy(state.orchestration_state)
    orig_dag = copy.deepcopy(state.dag_state)
    orig_mp = copy.deepcopy(state.multipart_bundle_state)
    orig_frames = dict(state.captured_frames)
    orig_doc = dict(state.document_lines)

    test_db = tmp_path / "skip_part7.db"
    monkeypatch.setattr(db, "DB_PATH", test_db)
    db.close_all_connections()
    db.init_db()

    try:
        proj = db.create_project(
            name="InsuranceApp_impact_part7.md",
            target_total_lines=901,
            bundle_id="bundle_ins",
            bundle_name="InsuranceApp_impact",
            part_number=7,
            total_parts=8,
            part_file_name="InsuranceApp_impact_part7.md",
        )
        pid = proj["id"]
        db.update_project_codescan_index(
            pid,
            [
                {
                    "file_number": 1,
                    "path": "InsuranceApp/src/InsuranceProviderAdapter.postman_collection.json",
                    "normalized_path": "InsuranceApp/src/InsuranceProviderAdapter.postman_collection.json",
                    "short_name": "InsuranceProviderAdapter.postman_collection.json",
                    "start_line": 3,
                    "end_line": 900,
                    "lines": 895,
                    "size": 1043298,
                    "chars": 1043298,
                    "type": ".json",
                    "verification_status": "pending",
                }
            ],
            merge=False,
        )

        client = TestClient(app_main.app)
        resp = client.post(
            f"/api/projects/{pid}/files/skip",
            json={
                "file_path": "InsuranceApp/src/InsuranceProviderAdapter.postman_collection.json",
                "skipped": True,
                "reason": "Large Postman collection — not needed",
            },
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["updated"] is True
        assert body["skipped"] is True
        assert body["codescan_index_summary"]["skipped"] == 1
        assert body["skip_plan"]["action"] == "finish_part_eof"
        assert body["skip_plan"]["all_remaining_skipped"] is True

        # Verify SQLite persistence survives re-read & background merge
        reloaded = db.get_project(pid)
        assert reloaded["codescan_index"][0]["skipped"] is True
        assert reloaded["codescan_index"][0]["verification_status"] == "skipped"
        assert reloaded["codescan_index_summary"]["skipped"] == 1

        # Verify background merge does NOT clobber the user's skip flag!
        db.update_project_codescan_index(
            pid,
            [{"file_number": 1, "path": "InsuranceApp/src/InsuranceProviderAdapter.postman_collection.json", "verification_status": "pending"}],
            merge=True,
        )
        reloaded2 = db.get_project(pid)
        assert reloaded2["codescan_index"][0]["skipped"] is True
        assert reloaded2["codescan_index"][0]["verification_status"] == "skipped"

        # G3 capture immediately fast-completes Part 7 with 0 wasted ADB calls!
        g3_res = asyncio.run(
            pdcs.run_decoupled_part_capture_group(serial="mock-dev", project_id=pid)
        )
        assert g3_res["status"] == "success"
        assert g3_res["all_files_skipped"] is True
        assert g3_res["eof_reached"] is True
        assert g3_res["pre_ocr_gate_passed"] is True
        assert g3_res["frames_captured_this_run"] == 0

        # Pre-OCR 0-gap gate passes cleanly
        gate = pdcs.check_part_pre_ocr_capture_gate(pid)
        assert gate["passed"] is True
        assert gate["all_files_skipped"] is True

        # G4 OCR & Reproduction fast-completes Part 7 and marks project 'completed'
        g4_res = asyncio.run(
            pdcs.run_decoupled_part_ocr_reproduction_group(project_id=pid)
        )
        assert g4_res["status"] == "success"
        assert g4_res["all_files_skipped"] is True
        assert g4_res["is_complete"] is True
        assert db.get_project(pid)["status"] == "completed"

        # Verify Unskip restores cleanly
        resp_un = client.post(
            f"/api/projects/{pid}/files/skip",
            json={
                "file_path": "InsuranceApp/src/InsuranceProviderAdapter.postman_collection.json",
                "skipped": False,
            },
        )
        assert resp_un.status_code == 200
        assert db.get_project(pid)["codescan_index"][0]["skipped"] is False
        assert db.get_project(pid)["codescan_index"][0]["verification_status"] == "pending"
    finally:
        db.close_all_connections()
        state.latest_telemetry.clear()
        state.latest_telemetry.update(orig_tel)
        state.orchestration_state.clear()
        state.orchestration_state.update(orig_orch)
        state.dag_state.clear()
        state.dag_state.update(orig_dag)
        state.multipart_bundle_state.clear()
        state.multipart_bundle_state.update(orig_mp)
        state.captured_frames.clear()
        state.captured_frames.update(orig_frames)
        state.document_lines.clear()
        state.document_lines.update(orig_doc)


# ---------------------------------------------------------------------------
# 3. Mid-Part Skip Jump in G3 Capture Loop + Active File Telemetry + 0-Gap Gate
# ---------------------------------------------------------------------------

def test_g3_capture_skips_middle_file_jumps_to_next_start_and_passes_zero_gap_gate(tmp_path, monkeypatch):
    import db
    from services import adb_service as adb, part_decoupled_capture_service as pdcs, state

    orig_tel = copy.deepcopy(state.latest_telemetry)
    orig_orch = copy.deepcopy(state.orchestration_state)
    orig_dag = copy.deepcopy(state.dag_state)
    orig_frames = dict(state.captured_frames)
    orig_doc = dict(state.document_lines)
    orig_running = state.capture_loop_running

    test_db = tmp_path / "skip_mid.db"
    frames_dir = tmp_path / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(db, "DB_PATH", test_db)
    monkeypatch.setattr(state, "FRAMES_DIR", frames_dir)
    db.close_all_connections()
    db.init_db()

    try:
        proj = db.create_project(
            name="Bundle_part3.md",
            target_total_lines=520,
            bundle_id="bundle_mid",
            bundle_name="Bundle",
            part_number=3,
            total_parts=4,
            part_file_name="Bundle_part3.md",
        )
        pid = proj["id"]
        db.activate_project(pid)
        db.update_project_codescan_index(
            pid,
            [
                {
                    "file_number": 1,
                    "path": "src/Alpha.ts",
                    "normalized_path": "src/Alpha.ts",
                    "short_name": "Alpha.ts",
                    "start_line": 3,
                    "end_line": 20,
                    "lines": 16,
                    "size": 400,
                    "chars": 400,
                    "type": ".ts",
                    "skipped": False,
                },
                {
                    "file_number": 2,
                    "path": "src/Huge.postman_collection.json",
                    "normalized_path": "src/Huge.postman_collection.json",
                    "short_name": "Huge.postman_collection.json",
                    "start_line": 23,
                    "end_line": 500,
                    "lines": 475,
                    "size": 950000,
                    "chars": 950000,
                    "type": ".json",
                    "skipped": True,
                },
                {
                    "file_number": 3,
                    "path": "src/Omega.ts",
                    "normalized_path": "src/Omega.ts",
                    "short_name": "Omega.ts",
                    "start_line": 503,
                    "end_line": 520,
                    "lines": 16,
                    "size": 420,
                    "chars": 420,
                    "type": ".ts",
                    "skipped": False,
                },
            ],
            merge=False,
        )
        state.captured_frames.clear()
        state.document_lines.clear()
        state.capture_loop_running = True
        state.latest_telemetry["codescan_index"] = db.get_project(pid)["codescan_index"]
        state.latest_telemetry["codescan_index_project_id"] = pid

        png_page1 = _make_dummy_png(22)
        png_page2 = _make_dummy_png(38)
        editor_pos = {"page": 1}
        nav_targets = []
        hid_combos = []
        active_files_seen = []

        async def fake_cap(*args, **kwargs):
            return png_page1 if editor_pos["page"] == 1 else png_page2

        async def fake_nav(**kwargs):
            tgt = int(kwargs.get("target_top") or 1)
            nav_targets.append(tgt)
            if tgt >= 500:
                editor_pos["page"] = 2
            return {"reached": True, "actual_top": tgt, "actual_bottom": tgt + 19, "snapshot_bytes": png_page2}

        async def fake_combo(k1, k2, **kwargs):
            hid_combos.append((k1, k2))
            return {"status": "ok"}

        def fake_probe(*args, **kwargs):
            if editor_pos["page"] == 1:
                return {
                    "top_line": 1,
                    "safe_bottom_line": 20,
                    "bottom_line": 20,
                    "visible_visual_rows": 20,
                    "has_offline_icon": False,
                }
            return {
                "top_line": 501,
                "safe_bottom_line": 520,
                "bottom_line": 520,
                "visible_visual_rows": 20,
                "has_offline_icon": False,
            }

        async def fake_broadcast(payload):
            if payload.get("type") == "new_frame":
                af = (payload.get("telemetry") or {}).get("active_codescan_file")
                if af:
                    active_files_seen.append(af["short_name"])

        with patch.object(adb, "get_active_adb_serial", AsyncMock(return_value="192.168.86.98:38333")), \
             patch.object(adb, "detect_external_display_id", AsyncMock(return_value=4)), \
             patch.object(adb, "fetch_current_display_dpi_factor", AsyncMock(return_value=(1.0, 131))), \
             patch.object(adb, "run_adb_shell", AsyncMock(return_value={"status": "ok", "stdout": ""})), \
             patch.object(adb, "capture_external_screenshot", side_effect=fake_cap), \
             patch.object(adb, "resolve_and_dismiss_mini_modals", AsyncMock(return_value={"detected": False})), \
             patch.object(adb, "_detect_floating_teams_window_cv", return_value=None), \
             patch.object(adb, "detect_teams_auth_or_fingerprint_screen_cv", return_value={"detected": False}), \
             patch.object(adb, "navigate_to_target_top_line", side_effect=fake_nav), \
             patch.object(adb, "send_hid_keycombination", side_effect=fake_combo), \
             patch.object(adb, "dismiss_keyboard", AsyncMock(return_value={"status": "ok"})), \
             patch("alignment_engine.detect_teams_markdown_alignment", return_value={"is_map_file": False, "file_name": "Bundle_part3.md"}), \
             patch("services.map_ocr_engine.probe_map_gutter_bounds_fast", side_effect=fake_probe), \
             patch.object(state.ws_manager, "broadcast", side_effect=fake_broadcast), \
             patch("asyncio.sleep", AsyncMock(return_value=None)):
            res = asyncio.run(
                pdcs.run_decoupled_part_capture_group(
                    serial="192.168.86.98:38333",
                    project_id=pid,
                    display_id=4,
                    max_pages=10,
                )
            )

        assert res["status"] == "success"
        assert res["pre_ocr_gate_passed"] is True
        assert res["eof_reached"] is True
        assert res["gap_audit"]["gap_count"] == 0
        assert res["gap_audit"]["skipped_line_ranges"] == [[21, 500]]
        assert "Huge.postman_collection.json" in res["skipped_files"]
        # Verified jump went directly to Omega.ts start (L501 before L503 marker) and used Ctrl+End fast wrap bypass!
        assert 501 in nav_targets
        assert (113, 123) in hid_combos
        # Verified live sidebar active-file telemetry tracked Alpha.ts then Omega.ts!
        assert "Alpha.ts" in active_files_seen
        assert "Omega.ts" in active_files_seen
        assert "Huge.postman_collection.json" not in active_files_seen
    finally:
        db.close_all_connections()
        state.capture_loop_running = orig_running
        state.latest_telemetry.clear()
        state.latest_telemetry.update(orig_tel)
        state.orchestration_state.clear()
        state.orchestration_state.update(orig_orch)
        state.dag_state.clear()
        state.dag_state.update(orig_dag)
        state.captured_frames.clear()
        state.captured_frames.update(orig_frames)
        state.document_lines.clear()
        state.document_lines.update(orig_doc)


# ---------------------------------------------------------------------------
# 4. Attribute Reconciliation & VFS Verification Excuse Skipped Files Cleanly
# ---------------------------------------------------------------------------

def test_attribute_reconciliation_and_vfs_excuse_skipped_files():
    from dag_nodes.markdown_tag_parser_node import reconcile_codescan_index_with_vfs
    from services.attribute_reconciliation_service import evaluate_part_and_files_attributes

    code = "export const ok = 1;"
    md_lines = [
        "### 1. `src/a.ts`",
        f'<!-- CODESCAN_FILE_START path="src/a.ts" type=".ts" size="{len(code)}" lines="1" chars="{len(code)}" startLine="2" endLine="6" -->',
        "```ts",
        code,
        "```",
        "<!-- CODESCAN_FILE_END -->",
    ]
    idx = [
        {
            "file_number": 1,
            "path": "src/a.ts",
            "normalized_path": "src/a.ts",
            "short_name": "a.ts",
            "start_line": 2,
            "end_line": 6,
            "lines": 1,
            "size": len(code),
            "chars": len(code),
            "type": ".ts",
            "skipped": False,
        },
        {
            "file_number": 2,
            "path": "src/big.postman_collection.json",
            "normalized_path": "src/big.postman_collection.json",
            "short_name": "big.postman_collection.json",
            "start_line": 9,
            "end_line": 900,
            "lines": 889,
            "size": 1000000,
            "chars": 1000000,
            "type": ".json",
            "skipped": True,
            "skip_reason": "Postman collection",
        },
    ]
    fake_proj = {
        "codescan_index": idx,
        "declared_files_in_part": 2,
        "declared_part_lines": 890,
        "declared_part_chars": 1000000 + len(code),
        "declared_part_size_bytes": 1000000 + len(code),
        "target_total_lines": 6,
    }

    audit = evaluate_part_and_files_attributes(md_lines, project=fake_proj)
    assert audit["missing_indexed_files_count"] == 0
    assert audit["mismatched_files_count"] == 0

    reconciled, summary = reconcile_codescan_index_with_vfs(idx, [], is_part_complete=True)
    skipped_entry = next(e for e in reconciled if e["short_name"] == "big.postman_collection.json")
    assert skipped_entry["skipped"] is True
    assert skipped_entry["verification_status"] == "skipped"
    assert summary["skipped"] == 1


# ---------------------------------------------------------------------------
# 5. Queued Part Skip Endpoint Persists to Multipart State & _map.json Snapshot
# ---------------------------------------------------------------------------

def test_queued_bundle_part_skip_persists_to_multipart_and_map_snapshot(tmp_path, monkeypatch):
    import db
    import main as app_main
    from services import bundle_map_parser as bmp, state

    orig_mp = copy.deepcopy(state.multipart_bundle_state)
    test_db = tmp_path / "queued_skip.db"
    maps_dir = tmp_path / "bundle_maps"
    maps_dir.mkdir(parents=True, exist_ok=True)
    snap_file = maps_dir / "bundle_ins_map.json"
    snap_payload = {
        "bundle_id": "bundle_ins",
        "bundle_name": "InsuranceApp_impact",
        "parts": [
            {
                "part_number": 7,
                "file_name": "InsuranceApp_impact_part7.md",
                "codescan_index": [
                    {
                        "file_number": 1,
                        "path": "InsuranceApp/src/InsuranceProviderAdapter.postman_collection.json",
                        "normalized_path": "InsuranceApp/src/InsuranceProviderAdapter.postman_collection.json",
                        "short_name": "InsuranceProviderAdapter.postman_collection.json",
                        "start_line": 3,
                        "end_line": 900,
                        "lines": 895,
                        "size": 1043298,
                    }
                ],
            }
        ],
    }
    snap_file.write_text(json.dumps(snap_payload), encoding="utf-8")

    monkeypatch.setattr(db, "DB_PATH", test_db)
    monkeypatch.setattr(bmp, "get_bundle_maps_dir", lambda: maps_dir)
    db.close_all_connections()
    db.init_db()

    try:
        state.multipart_bundle_state["bundle_id"] = "bundle_ins"
        state.multipart_bundle_state["predetermined_parts"] = copy.deepcopy(snap_payload["parts"])

        client = TestClient(app_main.app)
        resp = client.post(
            "/api/bundles/bundle_ins/parts/7/files/skip",
            json={
                "file_path": "InsuranceApp/src/InsuranceProviderAdapter.postman_collection.json",
                "skipped": True,
            },
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["updated"] is True
        assert body["skipped"] is True

        # Check in-memory queued part updated
        mp_entry = state.multipart_bundle_state["predetermined_parts"][0]["codescan_index"][0]
        assert mp_entry["skipped"] is True
        assert mp_entry["verification_status"] == "skipped"

        # Check on-disk bundle_maps/_map.json persisted
        saved_snap = json.loads(snap_file.read_text(encoding="utf-8"))
        disk_entry = saved_snap["parts"][0]["codescan_index"][0]
        assert disk_entry["skipped"] is True
        assert disk_entry["verification_status"] == "skipped"
    finally:
        db.close_all_connections()
        state.multipart_bundle_state.clear()
        state.multipart_bundle_state.update(orig_mp)


# ---------------------------------------------------------------------------
# 6. Mobile Small Fling Monitor: Active Capturing File Display + Mobile Skip Trigger
#    -> Web UI Sidebar Highlight Broadcast + Live _map.md Next-File Jump
# ---------------------------------------------------------------------------

def test_mobile_monitor_active_file_display_and_skip_syncs_web_ui_and_g3(tmp_path, monkeypatch):
    import db
    import main as app_main
    from services import device_monitor_service as dms, state
    from services.session_manager import (
        DEFAULT_SESSION_ID,
        reset_current_session_id,
        session_manager,
        set_current_session_id,
    )

    orig_tel = copy.deepcopy(state.latest_telemetry)
    orig_mp = copy.deepcopy(state.multipart_bundle_state)
    orig_dag = copy.deepcopy(state.dag_state)
    orig_running = state.capture_loop_running

    test_db = tmp_path / "mobile_skip.db"
    monkeypatch.setattr(db, "DB_PATH", test_db)
    db.close_all_connections()
    db.init_db()

    broadcasts = []

    async def fake_broadcast(msg, session_id=None, all_sessions=False):
        broadcasts.append({"msg": msg, "session_id": session_id, "all_sessions": all_sessions})

    try:
        proj = db.create_project(
            name="InsuranceApp_impact_part4.md",
            target_total_lines=950,
            bundle_id="bundle_mob_ins",
            bundle_name="InsuranceApp_impact",
            part_number=4,
            total_parts=8,
            part_file_name="InsuranceApp_impact_part4.md",
        )
        pid = proj["id"]
        db.activate_project(pid)
        db.update_project_codescan_index(
            pid,
            [
                {
                    "file_number": 1,
                    "path": "InsuranceApp/postman/InsuranceProviderAdapter.postman_collection.json",
                    "normalized_path": "InsuranceApp/postman/InsuranceProviderAdapter.postman_collection.json",
                    "short_name": "InsuranceProviderAdapter.postman_collection.json",
                    "start_line": 3,
                    "end_line": 900,
                    "lines": 895,
                    "size": 1043298,
                    "chars": 1043298,
                    "type": ".json",
                    "skipped": False,
                },
                {
                    "file_number": 2,
                    "path": "InsuranceApp/src/InsuranceService.ts",
                    "normalized_path": "InsuranceApp/src/InsuranceService.ts",
                    "short_name": "InsuranceService.ts",
                    "start_line": 903,
                    "end_line": 950,
                    "lines": 45,
                    "size": 1820,
                    "chars": 1820,
                    "type": ".ts",
                    "skipped": False,
                },
            ],
            merge=False,
        )

        # Simulate an active capture session running G3 on Line 42 (inside Postman collection)
        state.capture_loop_running = True
        state.latest_telemetry["current_top_line"] = 22
        state.latest_telemetry["current_bottom_line"] = 42
        state.latest_telemetry["codescan_index"] = db.get_project(pid)["codescan_index"]
        state.latest_telemetry["codescan_index_project_id"] = pid
        state.dag_state.setdefault("groups", {}).setdefault("part_capture_alignment", {})["status"] = "active"
        state.dag_state["current_active_node"] = "frame_acquire"

        # 1. Verify Mobile Dashboard displays exact active capturing file + _map.md skip-jump preview
        dash = dms.get_mobile_dashboard_snapshot(selected_session_id=DEFAULT_SESSION_ID)
        sel = dash["selected_session"]
        fal = sel["file_at_line"]
        assert fal["file_name"] == "InsuranceProviderAdapter.postman_collection.json"
        assert fal["start_line"] == 3
        assert fal["end_line"] == 900
        assert fal["skipped"] is False
        assert fal["can_skip"] is True
        assert fal["next_file_name"] == "InsuranceService.ts"
        assert fal["next_start_line"] == 903
        assert fal["all_remaining_skipped"] is False

        # 2. Verify Projects Tree & Recent Captures also carry active file & skip flags
        tree = dms.get_monitor_projects_tree(selected_session_id=DEFAULT_SESSION_ID)
        part_node = tree["bundles"][0]["parts"][0]
        assert part_node["files"][0]["file_name"] == "InsuranceProviderAdapter.postman_collection.json"
        assert part_node["files"][0]["skipped"] is False
        assert part_node["files"][0]["is_active"] is True

        rec = dms.get_recent_captures_snapshot(selected_session_id=DEFAULT_SESSION_ID)
        assert rec["active_file"]["file_name"] == "InsuranceProviderAdapter.postman_collection.json"
        assert rec["active_file"]["can_skip"] is True

        # 3. Trigger Skip directly from Mobile Monitor (`POST /api/monitor/files/skip`)
        client = TestClient(app_main.app)
        with patch.object(state.ws_manager, "broadcast", side_effect=fake_broadcast):
            resp = client.post(
                "/api/monitor/files/skip",
                json={
                    "session_id": DEFAULT_SESSION_ID,
                    "project_id": pid,
                    "bundle_id": "bundle_mob_ins",
                    "part_number": 4,
                    "file_path": "InsuranceApp/postman/InsuranceProviderAdapter.postman_collection.json",
                    "file_number": 1,
                    "skipped": True,
                },
            )
        assert resp.status_code == 200
        body = resp.json()
        assert body["updated"] is True
        assert body["skipped"] is True
        assert body["file_name"] == "InsuranceProviderAdapter.postman_collection.json"
        assert body["next_file_name"] == "InsuranceService.ts"
        assert body["next_start_line"] == 901  # right before L903 CODESCAN_FILE_START marker!
        assert body["all_remaining_skipped"] is False

        # 4. Verify Web UI receives immediate cross-session `codescan_index_updated` broadcast to highlight SKIPPED
        assert len(broadcasts) >= 1
        ws_ev = broadcasts[-1]
        assert ws_ev["all_sessions"] is True
        assert ws_ev["msg"]["type"] == "codescan_index_updated"
        assert ws_ev["msg"]["source"] == "mobile_monitor"
        assert ws_ev["msg"]["skipped"] is True
        assert ws_ev["msg"]["codescan_index"][0]["skipped"] is True
        assert ws_ev["msg"]["codescan_index"][0]["verification_status"] == "skipped"

        # 5. Verify subsequent Mobile Dashboard & Projects Tree reflect SKIPPED state immediately
        dash_after = dms.get_mobile_dashboard_snapshot(selected_session_id=DEFAULT_SESSION_ID)
        assert dash_after["selected_session"]["file_at_line"]["skipped"] is True
        assert dash_after["selected_session"]["skipped_files_count"] == 1
        tree_after = dms.get_monitor_projects_tree(selected_session_id=DEFAULT_SESSION_ID)
        assert tree_after["bundles"][0]["parts"][0]["skipped_files_count"] == 1
        assert tree_after["bundles"][0]["parts"][0]["files"][0]["skipped"] is True
    finally:
        db.close_all_connections()
        state.capture_loop_running = orig_running
        state.latest_telemetry.clear()
        state.latest_telemetry.update(orig_tel)
        state.multipart_bundle_state.clear()
        state.multipart_bundle_state.update(orig_mp)
        state.dag_state.clear()
        state.dag_state.update(orig_dag)
