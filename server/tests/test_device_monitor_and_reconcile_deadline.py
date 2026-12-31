"""
Regression tests for:
1. `diagnose_file_suspect_lines_from_source_images` honoring `deadline_mono` so G4.5b
   reconciliation never exceeds its 90s wall-clock budget on multi-hundred-frame files.
2. `state.get_loop_diagnosis()` detecting a stalled active post-capture node (e.g.
   `document_assemble` active for > 180s) even when `frontier_line == target_total_lines`
   (`is_complete == True`).
3. `device_monitor_service`:
   - Evaluates `_map.md` data-driven progress (project, part, active file from `codescan_index`,
     lines, DAG node) and flags stalls ONLY when running and delayed past thresholds.
   - Never sends alerts to Pixel 10 when idle, healthy, or advancing normally.
   - Sends Rehydrate broadcast alert to secondary Pixel 10 device (discovered independently
     of `adb.disabled_devices`) on capture delay or data-driven DAG step delay, enforces
     cooldown, and clears alert on recovery.
   - Pushes live project/part/file/line/flash_red payload to Pixel 8 phone overlay.
"""

import asyncio
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

SERVER_DIR = Path(__file__).resolve().parent.parent
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

from services import state  # noqa: E402
from services import adb_service as adb  # noqa: E402
from services import attribute_reconciliation_service as ars  # noqa: E402
from services import device_monitor_service as dms  # noqa: E402


def test_diagnose_file_suspect_lines_respects_deadline_mono_on_large_frame_sets(tmp_path):
    """
    Reproduces the Part 7 641-frame Postman JSON stall where `diagnose_file_suspect_lines_from_source_images`
    previously scanned every single frame without checking the wall-clock deadline.
    """
    frames_list = []
    doc_lines_map = {}
    for idx in range(1, 201):
        img_p = tmp_path / f"frame_{idx:05d}.png"
        img_p.write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * 64)
        top_ln = (idx - 1) * 5 + 1
        bot_ln = idx * 5
        fid = f"frame_{top_ln:05d}_{bot_ln:05d}"
        frames_list.append({
            "frame_id": fid,
            "filename": img_p.name,
            "top_line": top_ln,
            "bottom_line": bot_ln,
            "page_index": idx,
        })
        for ln in range(top_ln, bot_ln + 1):
            doc_lines_map[ln] = state.MasterLine(f'  "k{ln}": {ln},', line_number=ln, frame_id=fid)

    scanned_calls = []

    def _fake_inspect(ipath, lns, finfo=None, frame_scan_cache=None):
        scanned_calls.append(Path(ipath).name)
        time.sleep(0.015)
        return {}

    file_audit = {
        "tag_start_md_line": 1,
        "expected_start_line": 1,
        "end_md_line": 1000,
        "expected_end_line": 1000,
        "lines_delta": 0,
        "chars_delta": -50,
        "size_delta": -50,
        "markers_paired": True,
        "has_all_start_attributes": True,
        "start_line_matches": True,
        "end_line_matches": True,
    }

    with patch.object(state, "FRAMES_DIR", tmp_path), \
         patch.object(ars, "inspect_source_image_line_metrics", side_effect=_fake_inspect):
        t0 = time.perf_counter()
        deadline = t0 + 0.18
        ars.diagnose_file_suspect_lines_from_source_images(
            file_audit,
            doc_lines_map,
            frames_list=frames_list,
            deadline_mono=deadline,
        )
        elapsed = time.perf_counter() - t0

    assert elapsed < 1.0, f"Exceeded deadline_mono: ran for {elapsed:.2f}s"
    assert 1 <= len(scanned_calls) < 35, f"Expected early stop, scanned {len(scanned_calls)} frames"
    # Boundary frames (start/end) must be inspected first!
    assert "frame_00001.png" in scanned_calls[:2]
    assert "frame_00200.png" in scanned_calls[:2]


def test_loop_diagnosis_detects_stalled_post_capture_node_even_when_part_is_100pct_complete():
    """
    Reproduces Part 7 stuck in `document_assemble` at 909/909 lines (`is_complete=True`):
    `get_loop_diagnosis()` must report `STALLED` instead of hiding it as `COMPLETED`.
    """
    orig_running = state.capture_loop_running
    orig_frames = dict(state.captured_frames)
    orig_doc = dict(state.document_lines)
    orig_trace = dict(state.project_diagnostics_trace)
    orig_orch = dict(state.orchestration_state)
    orig_active = state.dag_state.get("current_active_node")
    orig_da = dict(state.dag_state["nodes"].get("document_assemble", {}))
    orig_headless = dict(state.headless_telemetry_session)

    try:
        stale_ts = (datetime.now() - timedelta(minutes=30)).isoformat()
        fake_proj = {
            "id": "proj_part7",
            "name": "InsuranceApp_impact_part7.md",
            "status": "active",
            "target_total_lines": 909,
        }
        state.capture_loop_running = True
        state.dag_state["current_active_node"] = "document_assemble"
        state.dag_state["nodes"]["document_assemble"].update({
            "status": "active",
            "is_active": True,
            "started_at_iso": stale_ts,
            "finished_at": None,
        })
        state.document_lines.clear()
        state.document_lines[909] = state.MasterLine("---", line_number=909)
        state.captured_frames.clear()
        state.captured_frames["f_641"] = {
            "frame_id": "f_641",
            "page_index": 641,
            "top_line": 887,
            "bottom_line": 909,
            "created_at": stale_ts,
        }
        state.headless_telemetry_session["is_active"] = False
        state.orchestration_state["active_cycle_progress"] = {
            "current_node": "document_assemble",
            "completed_nodes": ["batch_frames_ocr", "file_marker_detect"],
            "last_progress_mono": max(0.0, time.monotonic() - 1200.0),
            "cycle_started_mono": max(0.0, time.monotonic() - 1205.0),
        }
        state.project_diagnostics_trace.clear()
        state.project_diagnostics_trace.update({"project_id": "proj_part7", "stop_and_restart_log": []})

        with patch("db.get_active_project", return_value=fake_proj), \
             patch.object(state, "ensure_diagnostics_trace_backfilled", MagicMock()):
            diag = state.get_loop_diagnosis()

        assert diag["is_complete"] is True
        assert diag["is_stalled"] is True
        assert diag["status"] == "STALLED"
        assert diag["stalled_node"] == "document_assemble"
        assert diag["manual_attention_required"] is True
        assert diag["can_resume"] is True
    finally:
        state.capture_loop_running = orig_running
        state.captured_frames.clear()
        state.captured_frames.update(orig_frames)
        state.document_lines.clear()
        state.document_lines.update(orig_doc)
        state.project_diagnostics_trace.clear()
        state.project_diagnostics_trace.update(orig_trace)
        state.orchestration_state.clear()
        state.orchestration_state.update(orig_orch)
        state.dag_state["current_active_node"] = orig_active
        state.dag_state["nodes"]["document_assemble"] = orig_da
        state.headless_telemetry_session.clear()
        state.headless_telemetry_session.update(orig_headless)


def test_device_monitor_data_driven_stall_gating_pixel10_alert_and_pixel8_overlay():
    async def _run():
        orig_running = state.capture_loop_running
        orig_frames = dict(state.captured_frames)
        orig_doc = dict(state.document_lines)
        orig_tel = dict(state.latest_telemetry)
        orig_orch = dict(state.orchestration_state)
        orig_active = state.dag_state.get("current_active_node")
        orig_cfg = dict(dms.monitor_config)

        try:
            dms.reset_monitor_runtime()
            dms.update_monitor_config({
                "enabled": True,
                "secondary_alerts_enabled": True,
                "secondary_device_model": "pixel_10",
                "primary_overlay_enabled": True,
                "capture_delay_threshold_burst_s": 60.0,
                "dag_step_delay_threshold_s": 120.0,
                "alert_cooldown_s": 180.0,
            })

            fake_proj = {
                "id": "proj_mon_1",
                "bundle_name": "InsuranceApp_impact",
                "name": "InsuranceApp_impact_part7.md",
                "part_file_name": "InsuranceApp_impact_part7.md",
                "part_number": 7,
                "total_parts": 8,
                "target_total_lines": 2000,
                "status": "active",
                "codescan_index": [
                    {
                        "path": "InsuranceApp/src/InsuranceProviderAdapter.postman_collection.json",
                        "short_name": "InsuranceProviderAdapter.postman_collection.json",
                        "start_line": 1,
                        "end_line": 2000,
                    }
                ],
            }

            state.captured_frames.clear()
            state.captured_frames["f_10"] = {
                "frame_id": "f_10",
                "page_index": 10,
                "top_line": 201,
                "bottom_line": 222,
                "created_at": datetime.now().isoformat(),
            }
            state.document_lines.clear()
            state.document_lines[222] = state.MasterLine("line", line_number=222)
            state.latest_telemetry["current_page"] = 10
            state.latest_telemetry["current_top_line"] = 201
            state.latest_telemetry["current_bottom_line"] = 222
            state.latest_telemetry["active_file_marker"] = None
            state.latest_telemetry["active_codescan_file"] = None
            state.latest_telemetry["codescan_index"] = fake_proj["codescan_index"]
            state.dag_state["current_active_node"] = "frame_acquire"
            state.dag_state["nodes"]["frame_acquire"]["is_active"] = True
            state.dag_state["nodes"]["frame_acquire"]["status"] = "active"
            state.capture_loop_running = False

            mock_devices = {
                "devices": [
                    {"serial": "192.168.86.98:38333", "model": "Pixel_8_Pro", "displayName": "Pixel 8 Pro", "raw": "product:husky"},
                    {"serial": "adb-63100DLCQ0003B", "model": "Pixel_10_Pro_XL", "displayName": "Pixel 10 Pro XL", "raw": "product:mustang"},
                ]
            }
            shell_calls = []

            async def _fake_adb_shell(cmd, serial=None, timeout=4.0):
                shell_calls.append((serial, cmd))
                return {"status": "ok", "stdout": "Broadcast completed: result=0"}

            with patch("db.get_active_project", return_value=fake_proj), \
                 patch.object(state, "ensure_diagnostics_trace_backfilled", MagicMock()), \
                 patch.object(adb, "get_active_adb_serial", new=AsyncMock(return_value="192.168.86.98:38333")), \
                 patch.object(adb, "list_adb_devices", new=AsyncMock(return_value=mock_devices)), \
                 patch.object(adb, "run_adb_shell", side_effect=_fake_adb_shell), \
                 patch.object(state.ws_manager, "broadcast", new=AsyncMock()):

                # 1. Idle -> must NOT stall or alert Pixel 10
                state.dag_state["current_active_node"] = None
                state.dag_state["nodes"]["frame_acquire"]["is_active"] = False
                state.dag_state["nodes"]["frame_acquire"]["status"] = "completed"
                ev_idle = dms.evaluate_data_driven_progress(now_mono=1000.0)
                assert ev_idle["is_running"] is False
                assert ev_idle["stall_detected"] is False
                assert ev_idle["should_alert_secondary"] is False
                assert ev_idle["active_file_name"] == "InsuranceProviderAdapter.postman_collection.json"

                # 2. Running and advancing normally -> must NOT alert Pixel 10
                state.capture_loop_running = True
                state.dag_state["current_active_node"] = "frame_acquire"
                state.dag_state["nodes"]["frame_acquire"]["is_active"] = True
                state.dag_state["nodes"]["frame_acquire"]["status"] = "active"
                ev_start = dms.evaluate_data_driven_progress(now_mono=1010.0)
                assert ev_start["is_running"] is True
                assert ev_start["stall_detected"] is False
                assert ev_start["should_alert_secondary"] is False

                ev_adv = dms.evaluate_data_driven_progress(now_mono=1040.0)
                assert ev_adv["stall_detected"] is False

                # 3. 75s without capture advancement (exceeds 60s burst threshold) -> alerts Pixel 10 & flashes Pixel 8!
                ev_stall = dms.evaluate_data_driven_progress(now_mono=1090.0)
                assert ev_stall["image_capture_stalled"] is True
                assert ev_stall["stall_detected"] is True
                assert ev_stall["stall_source"] == "image_capture"
                assert ev_stall["should_alert_secondary"] is True

                # Secondary device resolves to Pixel 10 even though Pixel 10 is in adb.disabled_devices
                primary_ser, sec_dev = await dms.resolve_primary_and_secondary_devices()
                assert primary_ser == "192.168.86.98:38333"
                assert sec_dev is not None and sec_dev["serial"] == "adb-63100DLCQ0003B"

                # Push overlay to Pixel 8 and alert to Pixel 10
                ov_res = await dms.push_overlay_status_to_primary(ev_stall, primary_serial=primary_ser, force=True)
                assert ov_res["status"] == "ok"
                al_res = await dms.send_stall_alert_to_secondary(ev_stall, secondary_serial=sec_dev["serial"])
                assert al_res["status"] == "ok"

                # Second alert within cooldown must be skipped
                al_res2 = await dms.send_stall_alert_to_secondary(ev_stall, secondary_serial=sec_dev["serial"])
                assert al_res2["status"] == "skipped" and al_res2["reason"] == "cooldown_active"

                # Verify Pixel 8 received UPDATE_OVERLAY_STATUS with flash_red=true + project/part/file/line
                p8_cmds = [cmd for ser, cmd in shell_calls if ser == "192.168.86.98:38333"]
                assert any(
                    dms.ACTION_UPDATE_OVERLAY_STATUS in c
                    and "--ez flash_red true" in c
                    and "InsuranceApp_impact" in c
                    and "InsuranceProviderAdapter.postman_collection.json" in c
                    for c in p8_cmds
                )

                # Verify Pixel 10 received PIPELINE_STALL_ALERT
                p10_cmds = [cmd for ser, cmd in shell_calls if ser == "adb-63100DLCQ0003B"]
                assert any(dms.ACTION_PIPELINE_STALL_ALERT in c and "InsuranceApp_impact" in c for c in p10_cmds)

                # 4. Recovery when new frame advances -> clears alert on Pixel 10 AND sends Stall Resolved notice
                state.captured_frames["f_11"] = {
                    "frame_id": "f_11",
                    "page_index": 11,
                    "top_line": 223,
                    "bottom_line": 244,
                    "created_at": datetime.now().isoformat(),
                }
                state.document_lines[244] = state.MasterLine("next", line_number=244)
                ev_rec = dms.evaluate_data_driven_progress(now_mono=1100.0)
                assert ev_rec["stall_detected"] is False
                rec_res = await dms.send_recovery_clear_to_secondary(ev_rec, secondary_serial=sec_dev["serial"])
                assert rec_res["status"] == "ok"
                assert rec_res["event"]["event_kind"] == "recovered"
                assert any(
                    dms.ACTION_PIPELINE_RECOVERED in c
                    and "--ez notify_user true" in c
                    and "original_root_cause" in c
                    and "resolution_summary" in c
                    for ser, c in shell_calls
                    if ser == "adb-63100DLCQ0003B"
                )
        finally:
            state.capture_loop_running = orig_running
            state.captured_frames.clear()
            state.captured_frames.update(orig_frames)
            state.document_lines.clear()
            state.document_lines.update(orig_doc)
            state.latest_telemetry.clear()
            state.latest_telemetry.update(orig_tel)
            state.orchestration_state.clear()
            state.orchestration_state.update(orig_orch)
            state.dag_state["current_active_node"] = orig_active
            dms.monitor_config.clear()
            dms.monitor_config.update(orig_cfg)
            dms.reset_monitor_runtime()

    asyncio.run(_run())



def test_monitor_map_captures_projects_tree_minimap_and_strict_readonly_browsing():
    """
    Verifies:
      1. `get_monitor_projects_tree()` returns nested bundles -> (`_map.md` + parts) -> files
         in strictly read-only mode without altering active project or session state.
      2. `get_recent_captures_snapshot(source="auto")` automatically surfaces `_map.md` captures
         when the active part has 0 frames yet (fixing false "No images captured") and during G1.
      3. `get_recent_captures_snapshot(source="map", ...)` returns newest-first `_map.md` frames
         paired with a full-range `minimap` (`i=0` newest .. `i=N-1` oldest).
      4. `get_recent_captures_snapshot(source="part", project_id=part1, anchor_line=520)` jumps
         to the exact frame covering line 520 (`focus_index_in_window`) while leaving the active
         session on Part 2 completely untouched.
    """
    import copy
    from services import bundle_map_parser as bmp

    orig_running = state.capture_loop_running
    orig_frames = dict(state.captured_frames)
    orig_doc = dict(state.document_lines)
    orig_tel = copy.deepcopy(state.latest_telemetry)
    orig_orch = copy.deepcopy(state.orchestration_state)
    orig_dag = copy.deepcopy(state.dag_state)

    try:
        dms.reset_monitor_runtime()
        proj_p1 = {
            "id": "proj_ro_p1",
            "bundle_id": "bundle_ins_ro",
            "bundle_name": "InsuranceApp_impact",
            "name": "InsuranceApp_impact_part1.md",
            "part_file_name": "InsuranceApp_impact_part1.md",
            "part_number": 1,
            "total_parts": 2,
            "target_total_lines": 1000,
            "frame_count": 40,
            "status": "completed",
            "codescan_index": [
                {"index": 1, "path": "src/api.yaml", "start_line": 1, "end_line": 499, "lines": 499, "bytes": 12000},
                {"index": 2, "path": "src/service.ts", "start_line": 500, "end_line": 1000, "lines": 501, "bytes": 18000},
            ],
        }
        proj_p2 = {
            "id": "proj_ro_p2",
            "bundle_id": "bundle_ins_ro",
            "bundle_name": "InsuranceApp_impact",
            "name": "InsuranceApp_impact_part2.md",
            "part_file_name": "InsuranceApp_impact_part2.md",
            "part_number": 2,
            "total_parts": 2,
            "target_total_lines": 17922,
            "frame_count": 0,
            "status": "active",
            "codescan_index": [],
        }

        t0 = datetime.now()
        p1_frames = [
            {
                "frame_id": f"p1_f_{idx:03d}",
                "project_id": "proj_ro_p1",
                "page_index": idx,
                "top_line": (idx - 1) * 25 + 1,
                "bottom_line": idx * 25,
                "created_at": (t0 + timedelta(seconds=idx * 2)).isoformat(),
                "status": "captured",
            }
            for idx in range(1, 41)
        ]
        fake_map_frames = [
            {
                "frame_id": f"p0_map_insuranceapp_impact_map_md_pg{pg}",
                "page_index": pg,
                "top_line": (pg - 1) * 22 + 1,
                "bottom_line": pg * 22,
                "captured_at": (t0 + timedelta(seconds=pg)).isoformat(),
                "lines_count": 22,
            }
            for pg in range(1, 51)
        ]
        fake_summaries = {
            "bundle_ins_ro": {
                "bundle_id": "bundle_ins_ro",
                "bundle_name": "InsuranceApp_impact",
                "map_file_name": "InsuranceApp_impact_map.md",
                "map_frames_captured": 50,
                "stitched_lines_count": 1100,
                "total_parts": 2,
                "total_project_files": 2,
                "total_lines": 18922,
                "audit": {"passed": True, "integrity_pct": 100.0},
            }
        }
        fake_map_art = {
            "bundle_id": "bundle_ins_ro",
            "bundle_name": "InsuranceApp_impact",
            "map_file_name": "InsuranceApp_impact_map.md",
            "map_end_line": 1100,
            "map_frames": fake_map_frames,
            "ocr_map_lines": [],
        }

        # Active session is on Part 2 (0 part frames yet!)
        state.capture_loop_running = False
        state.captured_frames.clear()
        state.document_lines.clear()
        state.dag_state["current_active_node"] = None
        activate_spy = MagicMock()

        def _fake_get_project(pid):
            return proj_p1 if pid == "proj_ro_p1" else (proj_p2 if pid == "proj_ro_p2" else None)

        def _fake_get_frames(pid, include_boxes=False):
            return list(p1_frames) if pid == "proj_ro_p1" else []

        with patch("db.get_active_project", return_value=proj_p2), \
             patch("db.get_project", side_effect=_fake_get_project), \
             patch("db.get_projects", return_value=[proj_p1, proj_p2]), \
             patch("db.get_frames", side_effect=_fake_get_frames), \
             patch("db.activate_project", activate_spy), \
             patch.object(bmp, "list_bundle_map_summaries", return_value=fake_summaries), \
             patch.object(bmp, "resolve_bundle_map_artifact", return_value=fake_map_art), \
             patch.object(bmp, "load_map_frames_lightweight", return_value=fake_map_art), \
             patch.object(bmp, "discover_map_frames_on_disk", return_value=[]), \
             patch.object(state, "ensure_diagnostics_trace_backfilled", MagicMock()):

            # 1. Nested Projects Tree shows bundle -> _map.md (50) + Part 1 (40, 2 files) + Part 2 (0)
            tree = dms.get_monitor_projects_tree()
            assert tree["bundle_count"] == 1
            b0 = tree["bundles"][0]
            assert b0["bundle_id"] == "bundle_ins_ro"
            assert b0["map_frames_count"] == 50
            assert b0["total_part_frames"] == 40
            assert b0["total_captures"] == 90
            assert b0["map_file"]["map_file_name"] == "InsuranceApp_impact_map.md"
            assert b0["map_file"]["audit_passed"] is True
            assert len(b0["parts"]) == 2
            assert b0["parts"][0]["frame_count"] == 40
            assert len(b0["parts"][0]["files"]) == 2
            assert b0["parts"][0]["files"][1]["file_name"] == "service.ts"
            assert b0["parts"][0]["files"][1]["start_line"] == 500

            # 2. Auto captures when Part 2 has 0 frames automatically surfaces the 50 `_map.md` frames (newest-first!)
            auto_snap = dms.get_recent_captures_snapshot(source="auto", limit=20)
            assert auto_snap["is_map_captures"] is True
            assert auto_snap["source"] == "map"
            assert auto_snap["total_frames_count"] == 50
            assert auto_snap["map_frames_count"] == 50
            assert len(auto_snap["frames"]) == 20
            assert auto_snap["frames"][0]["page_index"] == 50  # index 0 = MOST RECENT
            assert auto_snap["frames"][0]["newest_index"] == 0
            assert len(auto_snap["minimap"]) == 50
            assert auto_snap["minimap"][0]["pg"] == 50
            assert auto_snap["minimap"][-1]["pg"] == 1

            # 3. Read-only browse of Part 1 jumping to `service.ts` anchor_line=520 (Pg 21: Ln 501..525)
            p1_jump = dms.get_recent_captures_snapshot(
                source="part",
                project_id="proj_ro_p1",
                anchor_line=520,
                limit=10,
            )
            assert p1_jump["is_map_captures"] is False
            assert p1_jump["read_only_browse"] is True
            assert p1_jump["project_id"] == "proj_ro_p1"
            assert p1_jump["total_frames_count"] == 40
            assert len(p1_jump["minimap"]) == 40
            focused = p1_jump["frames"][p1_jump["focus_index_in_window"]]
            assert focused["page_index"] == 21
            assert focused["top_line"] <= 520 <= focused["bottom_line"]

            # 4. Strict Read-Only Guarantee: NEVER activated another project!
            assert activate_spy.call_count == 0
    finally:
        state.capture_loop_running = orig_running
        state.captured_frames.clear()
        state.captured_frames.update(orig_frames)
        state.document_lines.clear()
        state.document_lines.update(orig_doc)
        state.latest_telemetry.clear()
        state.latest_telemetry.update(orig_tel)
        state.orchestration_state.clear()
        state.orchestration_state.update(orig_orch)
        state.dag_state.clear()
        state.dag_state.update(orig_dag)
        dms.reset_monitor_runtime()



def test_device_monitor_resolution_notifications_live_status_and_part_switch_guard():
    """
    Verifies:
    1. Historical diagnostic trace events are seeded without spamming Pixel 10.
    2. New issue resolution events (`LOOP_AUTO_RECOVERY_STARTED`, `MINI_MODAL_RESOLVED`,
       `LOOP_AUTO_RECOVERED`), part transitions, and bundle completion send alerting
       `ACTION_PIPELINE_STATUS_UPDATE` notifications to Pixel 10.
    3. Routine capture progress refreshes the quiet live status card (`alert_user=false`)
       throttled by `live_status_min_interval_s`.
    4. Switching to a different part whose prior frame was hours old does NOT fire a spurious
       multi-hour stall alert on the first tick after switching parts.
    """
    async def _run():
        orig_running = state.capture_loop_running
        orig_frames = dict(state.captured_frames)
        orig_doc = dict(state.document_lines)
        orig_tel = dict(state.latest_telemetry)
        orig_trace = dict(state.project_diagnostics_trace)
        orig_mp = dict(state.multipart_bundle_state)
        orig_active = state.dag_state.get("current_active_node")
        orig_cfg = dict(dms.monitor_config)

        try:
            dms.reset_monitor_runtime()
            dms.update_monitor_config({
                "enabled": True,
                "secondary_alerts_enabled": True,
                "secondary_status_updates_enabled": True,
                "live_status_min_interval_s": 10.0,
                "capture_delay_threshold_burst_s": 60.0,
                "dag_step_delay_threshold_s": 120.0,
            })

            proj_p7 = {
                "id": "proj_part7_sw",
                "bundle_name": "InsuranceApp_impact",
                "name": "InsuranceApp_impact_part7.md",
                "part_file_name": "InsuranceApp_impact_part7.md",
                "part_number": 7,
                "total_parts": 8,
                "target_total_lines": 1000,
                "status": "active",
            }
            proj_p8 = {
                "id": "proj_part8_sw",
                "bundle_name": "InsuranceApp_impact",
                "name": "InsuranceApp_impact_part8.md",
                "part_file_name": "InsuranceApp_impact_part8.md",
                "part_number": 8,
                "total_parts": 8,
                "target_total_lines": 1079,
                "status": "active",
            }
            active_proj_box = [proj_p7]

            state.capture_loop_running = True
            state.dag_state["current_active_node"] = "frame_acquire"
            state.dag_state["nodes"]["frame_acquire"]["is_active"] = True
            state.dag_state["nodes"]["frame_acquire"]["status"] = "active"
            state.captured_frames.clear()
            state.captured_frames["f_1"] = {
                "frame_id": "f_1",
                "page_index": 1,
                "top_line": 1,
                "bottom_line": 22,
                "created_at": datetime.now().isoformat(),
            }
            state.document_lines.clear()
            state.document_lines[22] = state.MasterLine("line22", line_number=22)
            state.latest_telemetry["current_page"] = 1
            state.latest_telemetry["current_top_line"] = 1
            state.latest_telemetry["current_bottom_line"] = 22
            state.multipart_bundle_state["bundle_completed"] = False
            state.project_diagnostics_trace.clear()
            state.project_diagnostics_trace.update({
                "project_id": "proj_part7_sw",
                "stop_and_restart_log": [
                    {
                        "id": "ev_old_historical_1",
                        "event_type": "LOOP_AUTO_RECOVERED",
                        "node_id": "arrow_down",
                        "reason": "Old overnight issue",
                        "recovery_action": "Old fix",
                        "timestamp_iso": (datetime.now() - timedelta(hours=8)).isoformat(),
                    }
                ],
            })

            shell_calls = []

            async def _fake_adb_shell(cmd, serial=None, timeout=4.0):
                shell_calls.append((serial, cmd))
                return {"status": "ok", "stdout": "Broadcast completed: result=0"}

            with patch("db.get_active_project", side_effect=lambda: active_proj_box[0]), \
                 patch.object(state, "ensure_diagnostics_trace_backfilled", MagicMock()), \
                 patch.object(adb, "run_adb_shell", side_effect=_fake_adb_shell), \
                 patch.object(state.ws_manager, "broadcast", new=AsyncMock()):

                # 1. Baseline tick seeds historical trace IDs -> zero notifications emitted
                ev1 = dms.evaluate_data_driven_progress(now_mono=2000.0)
                sent1 = await dms.detect_and_dispatch_status_updates(ev1, secondary_serial="adb-pixel10", now_mono=2000.0)
                assert sent1 == []
                assert shell_calls == []

                # 2. New MINI_MODAL_RESOLVED & LOOP_AUTO_RECOVERED events -> send alerting status updates!
                state.project_diagnostics_trace["stop_and_restart_log"].append({
                    "id": "ev_new_modal_2",
                    "event_type": "MINI_MODAL_RESOLVED",
                    "node_id": "frame_acquire",
                    "reason": "Teams Offline mini-modal detected over gutter",
                    "recovery_action": "Dismissed Teams modal & refocused editor",
                    "timestamp_iso": datetime.now().isoformat(),
                })
                ev2 = dms.evaluate_data_driven_progress(now_mono=2005.0)
                sent2 = await dms.detect_and_dispatch_status_updates(ev2, secondary_serial="adb-pixel10", now_mono=2005.0)
                assert len(sent2) == 1
                assert sent2[0]["event"]["event_kind"] == "issue_resolved"
                assert any(
                    dms.ACTION_PIPELINE_STATUS_UPDATE in c
                    and "--ez alert_user true" in c
                    and "issue_resolved" in c
                    and "Dismissed Teams modal" in c
                    for _, c in shell_calls
                )

                # 3. Routine progress refresh after >= 10s -> silent live status card (alert_user=false)
                state.document_lines[250] = state.MasterLine("line250", line_number=250)
                state.latest_telemetry["current_bottom_line"] = 250
                ev3 = dms.evaluate_data_driven_progress(now_mono=2020.0)
                sent3 = await dms.detect_and_dispatch_status_updates(ev3, secondary_serial="adb-pixel10", now_mono=2020.0)
                assert len(sent3) == 1
                assert sent3[0]["event"] is None  # Silent progress updates do not clutter alert_history
                assert any(
                    dms.ACTION_PIPELINE_STATUS_UPDATE in c
                    and "--ez alert_user false" in c
                    and "--es event_kind progress" in c
                    for _, c in shell_calls
                )

                # 4. Part switch (Part 7 -> Part 8 with stale 8h-old frame) -> NO false stall, emits part milestone!
                stale_8h = (datetime.now() - timedelta(hours=8)).isoformat()
                active_proj_box[0] = proj_p8
                state.captured_frames.clear()
                state.captured_frames["f_old"] = {
                    "frame_id": "f_old",
                    "page_index": 1,
                    "top_line": 1,
                    "bottom_line": 22,
                    "created_at": stale_8h,
                }
                ev4 = dms.evaluate_data_driven_progress(now_mono=2025.0)
                assert ev4["stall_detected"] is False, f"False stall on part switch: {ev4['stall_reason']}"
                sent4 = await dms.detect_and_dispatch_status_updates(ev4, secondary_serial="adb-pixel10", now_mono=2025.0)
                assert any(r.get("event", {}).get("event_kind") == "milestone" for r in sent4)
                assert any("Advanced to Part 8/8" in c for _, c in shell_calls)
        finally:
            state.capture_loop_running = orig_running
            state.captured_frames.clear()
            state.captured_frames.update(orig_frames)
            state.document_lines.clear()
            state.document_lines.update(orig_doc)
            state.latest_telemetry.clear()
            state.latest_telemetry.update(orig_tel)
            state.project_diagnostics_trace.clear()
            state.project_diagnostics_trace.update(orig_trace)
            state.multipart_bundle_state.clear()
            state.multipart_bundle_state.update(orig_mp)
            state.dag_state["current_active_node"] = orig_active
            dms.monitor_config.clear()
            dms.monitor_config.update(orig_cfg)
            dms.reset_monitor_runtime()

    asyncio.run(_run())



def test_monitor_map_captures_projects_tree_minimap_and_strict_readonly_browsing():
    """
    Verifies:
      1. `get_monitor_projects_tree()` returns nested bundles -> (`_map.md` + parts) -> files
         in strictly read-only mode without altering active project or session state.
      2. `get_recent_captures_snapshot(source="auto")` automatically surfaces `_map.md` captures
         when the active part has 0 frames yet (fixing false "No images captured") and during G1.
      3. `get_recent_captures_snapshot(source="map", ...)` returns newest-first `_map.md` frames
         paired with a full-range `minimap` (`i=0` newest .. `i=N-1` oldest).
      4. `get_recent_captures_snapshot(source="part", project_id=part1, anchor_line=520)` jumps
         to the exact frame covering line 520 (`focus_index_in_window`) while leaving the active
         session on Part 2 completely untouched.
    """
    import copy
    from services import bundle_map_parser as bmp

    orig_running = state.capture_loop_running
    orig_frames = dict(state.captured_frames)
    orig_doc = dict(state.document_lines)
    orig_tel = copy.deepcopy(state.latest_telemetry)
    orig_orch = copy.deepcopy(state.orchestration_state)
    orig_dag = copy.deepcopy(state.dag_state)

    try:
        dms.reset_monitor_runtime()
        proj_p1 = {
            "id": "proj_ro_p1",
            "bundle_id": "bundle_ins_ro",
            "bundle_name": "InsuranceApp_impact",
            "name": "InsuranceApp_impact_part1.md",
            "part_file_name": "InsuranceApp_impact_part1.md",
            "part_number": 1,
            "total_parts": 2,
            "target_total_lines": 1000,
            "frame_count": 40,
            "status": "completed",
            "codescan_index": [
                {"index": 1, "path": "src/api.yaml", "start_line": 1, "end_line": 499, "lines": 499, "bytes": 12000},
                {"index": 2, "path": "src/service.ts", "start_line": 500, "end_line": 1000, "lines": 501, "bytes": 18000},
            ],
        }
        proj_p2 = {
            "id": "proj_ro_p2",
            "bundle_id": "bundle_ins_ro",
            "bundle_name": "InsuranceApp_impact",
            "name": "InsuranceApp_impact_part2.md",
            "part_file_name": "InsuranceApp_impact_part2.md",
            "part_number": 2,
            "total_parts": 2,
            "target_total_lines": 17922,
            "frame_count": 0,
            "status": "active",
            "codescan_index": [],
        }

        t0 = datetime.now()
        p1_frames = [
            {
                "frame_id": f"p1_f_{idx:03d}",
                "project_id": "proj_ro_p1",
                "page_index": idx,
                "top_line": (idx - 1) * 25 + 1,
                "bottom_line": idx * 25,
                "created_at": (t0 + timedelta(seconds=idx * 2)).isoformat(),
                "status": "captured",
            }
            for idx in range(1, 41)
        ]
        fake_map_frames = [
            {
                "frame_id": f"p0_map_insuranceapp_impact_map_md_pg{pg}",
                "page_index": pg,
                "top_line": (pg - 1) * 22 + 1,
                "bottom_line": pg * 22,
                "captured_at": (t0 + timedelta(seconds=pg)).isoformat(),
                "lines_count": 22,
            }
            for pg in range(1, 51)
        ]
        fake_summaries = {
            "bundle_ins_ro": {
                "bundle_id": "bundle_ins_ro",
                "bundle_name": "InsuranceApp_impact",
                "map_file_name": "InsuranceApp_impact_map.md",
                "map_frames_captured": 50,
                "stitched_lines_count": 1100,
                "total_parts": 2,
                "total_project_files": 2,
                "total_lines": 18922,
                "audit": {"passed": True, "integrity_pct": 100.0},
            }
        }
        fake_map_art = {
            "bundle_id": "bundle_ins_ro",
            "bundle_name": "InsuranceApp_impact",
            "map_file_name": "InsuranceApp_impact_map.md",
            "map_end_line": 1100,
            "map_frames": fake_map_frames,
            "ocr_map_lines": [],
        }

        # Active session is on Part 2 (0 part frames yet!)
        state.capture_loop_running = False
        state.captured_frames.clear()
        state.document_lines.clear()
        state.dag_state["current_active_node"] = None
        activate_spy = MagicMock()

        def _fake_get_project(pid):
            return proj_p1 if pid == "proj_ro_p1" else (proj_p2 if pid == "proj_ro_p2" else None)

        def _fake_get_frames(pid, include_boxes=False):
            return list(p1_frames) if pid == "proj_ro_p1" else []

        with patch("db.get_active_project", return_value=proj_p2), \
             patch("db.get_project", side_effect=_fake_get_project), \
             patch("db.get_projects", return_value=[proj_p1, proj_p2]), \
             patch("db.get_frames", side_effect=_fake_get_frames), \
             patch("db.activate_project", activate_spy), \
             patch.object(bmp, "list_bundle_map_summaries", return_value=fake_summaries), \
             patch.object(bmp, "resolve_bundle_map_artifact", return_value=fake_map_art), \
             patch.object(bmp, "load_map_frames_lightweight", return_value=fake_map_art), \
             patch.object(bmp, "discover_map_frames_on_disk", return_value=[]), \
             patch.object(state, "ensure_diagnostics_trace_backfilled", MagicMock()):

            # 1. Nested Projects Tree shows bundle -> _map.md (50) + Part 1 (40, 2 files) + Part 2 (0)
            tree = dms.get_monitor_projects_tree()
            assert tree["bundle_count"] == 1
            b0 = tree["bundles"][0]
            assert b0["bundle_id"] == "bundle_ins_ro"
            assert b0["map_frames_count"] == 50
            assert b0["total_part_frames"] == 40
            assert b0["total_captures"] == 90
            assert b0["map_file"]["map_file_name"] == "InsuranceApp_impact_map.md"
            assert b0["map_file"]["audit_passed"] is True
            assert len(b0["parts"]) == 2
            assert b0["parts"][0]["frame_count"] == 40
            assert len(b0["parts"][0]["files"]) == 2
            assert b0["parts"][0]["files"][1]["file_name"] == "service.ts"
            assert b0["parts"][0]["files"][1]["start_line"] == 500

            # 2. Auto captures when Part 2 has 0 frames automatically surfaces the 50 `_map.md` frames (newest-first!)
            auto_snap = dms.get_recent_captures_snapshot(source="auto", limit=20)
            assert auto_snap["is_map_captures"] is True
            assert auto_snap["source"] == "map"
            assert auto_snap["total_frames_count"] == 50
            assert auto_snap["map_frames_count"] == 50
            assert len(auto_snap["frames"]) == 20
            assert auto_snap["frames"][0]["page_index"] == 50  # index 0 = MOST RECENT
            assert auto_snap["frames"][0]["newest_index"] == 0
            assert len(auto_snap["minimap"]) == 50
            assert auto_snap["minimap"][0]["pg"] == 50
            assert auto_snap["minimap"][-1]["pg"] == 1

            # 3. Read-only browse of Part 1 jumping to `service.ts` anchor_line=520 (Pg 21: Ln 501..525)
            p1_jump = dms.get_recent_captures_snapshot(
                source="part",
                project_id="proj_ro_p1",
                anchor_line=520,
                limit=10,
            )
            assert p1_jump["is_map_captures"] is False
            assert p1_jump["read_only_browse"] is True
            assert p1_jump["project_id"] == "proj_ro_p1"
            assert p1_jump["total_frames_count"] == 40
            assert len(p1_jump["minimap"]) == 40
            focused = p1_jump["frames"][p1_jump["focus_index_in_window"]]
            assert focused["page_index"] == 21
            assert focused["top_line"] <= 520 <= focused["bottom_line"]

            # 4. Strict Read-Only Guarantee: NEVER activated another project!
            assert activate_spy.call_count == 0
    finally:
        state.capture_loop_running = orig_running
        state.captured_frames.clear()
        state.captured_frames.update(orig_frames)
        state.document_lines.clear()
        state.document_lines.update(orig_doc)
        state.latest_telemetry.clear()
        state.latest_telemetry.update(orig_tel)
        state.orchestration_state.clear()
        state.orchestration_state.update(orig_orch)
        state.dag_state.clear()
        state.dag_state.update(orig_dag)
        dms.reset_monitor_runtime()



def test_g4_batch_frames_ocr_active_progress_does_not_false_stall_and_true_freeze_still_alerts():
    """
    Regression test for G4.1 (`batch_frames_ocr`) false stall alert during long multi-frame
    RapidOCR runs (e.g. 72 frames taking >3-5 minutes after G3 finishes):
      1. Active frame-by-frame OCR progress (`sequential_rescan_progress`,
         `active_cycle_progress`, `headless_telemetry_session`, `batch_frames_ocr`) MUST
         keep both `state.get_loop_diagnosis()` and `dms.evaluate_data_driven_progress()`
         free of false stalls, and post-capture `capture_idle_seconds` MUST stay 0.0.
      2. A genuine OCR freeze (200s with zero progress updates) MUST still trigger
         `stall_detected=True` (`process_stalled=True`, `image_capture_stalled=False`).
    """
    import copy
    import time
    from datetime import datetime, timedelta
    import services.state as state
    import services.device_monitor_service as dms

    orig_running = state.capture_loop_running
    orig_rescan_running = getattr(state, "is_sequential_rescan_running", False)
    orig_rescan_prog = copy.deepcopy(getattr(state, "sequential_rescan_progress", {}))
    orig_frames = dict(state.captured_frames)
    orig_doc = dict(state.document_lines)
    orig_tel = dict(state.latest_telemetry)
    orig_orch = copy.deepcopy(state.orchestration_state)
    orig_hts = copy.deepcopy(state.headless_telemetry_session)
    orig_dag = copy.deepcopy(state.dag_state)
    orig_trace = copy.deepcopy(state.project_diagnostics_trace)
    orig_cfg = dict(dms.monitor_config)

    try:
        dms.reset_monitor_runtime()
        dms.monitor_config["capture_delay_threshold_burst_s"] = 60.0
        dms.monitor_config["dag_step_delay_threshold_s"] = 120.0

        mono_clock = [5000.0]
        stale_330s_iso = (datetime.now() - timedelta(seconds=330)).isoformat()
        proj_prompts = {
            "id": "proj_prompts_g4",
            "bundle_name": "prompts",
            "name": "prompts.md",
            "part_file_name": "prompts.md",
            "part_number": 1,
            "total_parts": 1,
            "target_total_lines": 1016,
            "declared_part_lines": 1016,
            "status": "active",
        }

        state.capture_loop_running = True
        state.is_sequential_rescan_running = True
        state.captured_frames.clear()
        state.captured_frames["f_72"] = {
            "frame_id": "f_72",
            "page_index": 72,
            "top_line": 995,
            "bottom_line": 1015,
            "created_at": stale_330s_iso,
        }
        state.document_lines.clear()
        for ln in range(1, 519):
            state.document_lines[ln] = state.MasterLine(f"line {ln}", line_number=ln)

        state.latest_telemetry["current_page"] = 72
        state.latest_telemetry["current_top_line"] = 995
        state.latest_telemetry["current_bottom_line"] = 1015
        state.project_diagnostics_trace.clear()
        state.project_diagnostics_trace["project_id"] = "proj_prompts_g4"

        state.dag_state["current_active_node"] = "batch_frames_ocr"
        state.dag_state["nodes"]["batch_frames_ocr"].update({
            "is_active": True,
            "status": "active",
            "started_at_iso": stale_330s_iso,
            "frames_processed": 25,
            "total_frames": 72,
            "progress_percent": 34.7,
        })
        state.dag_state["groups"]["part_ocr_reproduction"]["status"] = "running"
        state.dag_state["groups"]["part_ocr_reproduction"]["progress"] = {
            "percent": 26,
            "stage": "G4.1 · OCR Scan 25/72 (35% · 518 lines)...",
            "status": "running",
        }

        state.headless_telemetry_session.clear()
        state.headless_telemetry_session.update({
            "is_active": True,
            "status": "RUNNING",
            "start_time": time.time() - 330.0,
            "last_update_time": time.time() - 3.0,
            "last_progress_mono": mono_clock[0] - 3.0,
            "total_frames": 72,
        })
        state.sequential_rescan_progress = {
            "is_running": True,
            "current_index": 25,
            "ocr_scanned_count": 26,
            "total_frames": 72,
            "last_progress_mono": mono_clock[0] - 3.0,
            "status_message": "Rescanned Frame 25/72 (Lines 368..387)",
        }
        state.orchestration_state["active_cycle_progress"] = {
            "current_node": "batch_frames_ocr",
            "completed_nodes": [],
            "last_progress_mono": mono_clock[0] - 3.0,
            "cycle_started_mono": mono_clock[0] - 330.0,
            "frames_processed": 25,
            "total_frames": 72,
        }

        with patch("db.get_active_project", return_value=proj_prompts), \
             patch.object(state, "ensure_diagnostics_trace_backfilled", MagicMock()), \
             patch.object(state.time, "monotonic", side_effect=lambda: mono_clock[0]):

            # 1. Initial tick at 5m 30s into G4 OCR with live frame-by-frame progress -> NO false stall
            diag1 = state.get_loop_diagnosis()
            assert diag1["is_stalled"] is False, f"Unexpected diagnosis false stall: {diag1}"
            ev1 = dms.evaluate_data_driven_progress(now_mono=mono_clock[0])
            assert ev1["stall_detected"] is False, f"Unexpected monitor false stall: {ev1}"
            assert ev1["image_capture_stalled"] is False
            assert ev1["capture_idle_seconds"] == 0.0
            assert ev1["process_stalled"] is False

            # 2. Advance past dag_step_threshold_s (120s) while RapidOCR keeps finishing frames -> STILL NO false stall
            for step_delta, idx_val, ocr_val in ((70.0, 32, 34), (70.0, 40, 42)):
                mono_clock[0] += step_delta
                state.sequential_rescan_progress["current_index"] = idx_val
                state.sequential_rescan_progress["ocr_scanned_count"] = ocr_val
                state.sequential_rescan_progress["last_progress_mono"] = mono_clock[0] - 2.0
                state.orchestration_state["active_cycle_progress"]["last_progress_mono"] = mono_clock[0] - 2.0
                state.orchestration_state["active_cycle_progress"]["frames_processed"] = idx_val
                state.headless_telemetry_session["last_progress_mono"] = mono_clock[0] - 2.0
                state.dag_state["nodes"]["batch_frames_ocr"]["frames_processed"] = idx_val

                diag_step = state.get_loop_diagnosis()
                assert diag_step["is_stalled"] is False, f"False stall during active OCR at frame {idx_val}: {diag_step}"
                ev_step = dms.evaluate_data_driven_progress(now_mono=mono_clock[0])
                assert ev_step["stall_detected"] is False, f"False monitor stall at frame {idx_val}: {ev_step}"
                assert ev_step["image_capture_stalled"] is False
                assert ev_step["capture_idle_seconds"] == 0.0
                assert ev_step["process_stalled"] is False

            # 3. Genuine OCR hang: advance clock by 200s with ZERO progress updates -> MUST detect real stall!
            mono_clock[0] += 200.0
            state.headless_telemetry_session["last_update_time"] = time.time() - 205.0

            diag_frozen = state.get_loop_diagnosis()
            assert diag_frozen["is_stalled"] is True, f"Missed genuine OCR hang in diagnosis: {diag_frozen}"
            assert diag_frozen["stalled_node"] == "batch_frames_ocr"

            ev_frozen = dms.evaluate_data_driven_progress(now_mono=mono_clock[0])
            assert ev_frozen["stall_detected"] is True, f"Missed genuine OCR hang in monitor: {ev_frozen}"
            assert ev_frozen["process_stalled"] is True
            assert ev_frozen["image_capture_stalled"] is False
            assert ev_frozen["capture_idle_seconds"] == 0.0
    finally:
        state.capture_loop_running = orig_running
        state.is_sequential_rescan_running = orig_rescan_running
        state.sequential_rescan_progress = orig_rescan_prog
        state.captured_frames.clear()
        state.captured_frames.update(orig_frames)
        state.document_lines.clear()
        state.document_lines.update(orig_doc)
        state.latest_telemetry.clear()
        state.latest_telemetry.update(orig_tel)
        state.orchestration_state.clear()
        state.orchestration_state.update(orig_orch)
        state.headless_telemetry_session.clear()
        state.headless_telemetry_session.update(orig_hts)
        state.dag_state.clear()
        state.dag_state.update(orig_dag)
        state.project_diagnostics_trace.clear()
        state.project_diagnostics_trace.update(orig_trace)
        dms.monitor_config.clear()
        dms.monitor_config.update(orig_cfg)
        dms.reset_monitor_runtime()


def test_mobile_dashboard_multi_session_map_capture_and_file_type_at_line():
    """
    Verifies GET /api/monitor/mobile-dashboard payload (`get_mobile_dashboard_snapshot`):
      1. Reports exact active/running session counts across concurrent sessions and allows
         switching cleanly via `selected_session_id`.
      2. During G1 map capture, surfaces exact map capture line progress
         (e.g. 'Map Image Capture · InsuranceApp_map.md · Line 232 of 3,434').
      3. During part capture/OCR, resolves the exact file name, path, extension, human-readable
         file type ('.tsx · TypeScript React', '.md · Markdown'), line span, and relative in-file
         line offset from `_map.md` (`codescan_index`), plus highlights the active file in `mapped_files`.
    """
    import copy
    import services.state as state
    import services.device_monitor_service as dms
    from services.session_manager import (
        DEFAULT_SESSION_ID,
        reset_current_session_id,
        session_manager,
        set_current_session_id,
    )

    orig_running = state.capture_loop_running
    orig_frames = dict(state.captured_frames)
    orig_doc = dict(state.document_lines)
    orig_tel = dict(state.latest_telemetry)
    orig_dag = copy.deepcopy(state.dag_state)
    orig_mp = copy.deepcopy(state.multipart_bundle_state)
    orig_orch = copy.deepcopy(state.orchestration_state)
    sess2_id = None

    try:
        dms.reset_monitor_runtime()

        # Session 1 (default): G1 Map Image Capture at Line 232 of 3,434
        proj_map = {
            "id": "proj_map_sess1",
            "bundle_name": "InsuranceApp_impact",
            "name": "InsuranceApp_impact_map.md",
            "part_file_name": "InsuranceApp_impact_part1.md",
            "part_number": 1,
            "total_parts": 8,
            "target_total_lines": 8625,
            "status": "active",
        }
        state.capture_loop_running = False
        state.dag_state["current_active_node"] = "part_metadata_scan"
        state.dag_state["nodes"]["part_metadata_scan"].update({
            "is_active": True,
            "status": "active",
            "map_file_name": "InsuranceApp_impact_map.md",
            "map_frames_captured": 12,
            "map_current_page": 12,
            "map_current_top_line": 211,
            "map_current_bottom_line": 232,
            "map_eof_total_lines": 3434,
            "telemetry_insight": "Capturing 'InsuranceApp_impact_map.md': Page 12 (Ln 232/3,434)",
        })
        state.dag_state["groups"]["bundle_map_acquisition"]["status"] = "running"
        state.dag_state["groups"]["bundle_map_acquisition"]["progress"] = {
            "percent": 22,
            "stage": "[0b Map Capture] Capturing 'InsuranceApp_impact_map.md' Pg 12 (Ln 232/3,434)...",
            "status": "running",
        }

        # Session 2: G3 Part Image Capture on Line 415 -> inside `ContextTokenSlicerModal.tsx` (TypeScript React)
        sess2 = session_manager.create_new_session(name="Session 2", active_project_id="proj_part_sess2")
        sess2_id = sess2.session_id
        proj_part2 = {
            "id": "proj_part_sess2",
            "bundle_name": "DIXUI_impact",
            "name": "DIXUI_impact_part2.md",
            "part_file_name": "DIXUI_impact_part2.md",
            "part_number": 2,
            "total_parts": 8,
            "target_total_lines": 1200,
            "declared_part_lines": 1200,
            "status": "active",
            "codescan_index": [
                {
                    "path": "src/docs/overview.md",
                    "start_line": 1,
                    "end_line": 250,
                    "lines": 250,
                    "bytes": 9200,
                },
                {
                    "path": "src/components/ContextTokenSlicerModal.tsx",
                    "start_line": 251,
                    "end_line": 700,
                    "lines": 450,
                    "bytes": 18400,
                },
                {
                    "path": "src/styles/theme.css",
                    "start_line": 701,
                    "end_line": 1200,
                    "lines": 500,
                    "bytes": 11200,
                },
            ],
        }

        tok2 = set_current_session_id(sess2_id)
        try:
            state.capture_loop_running = True
            state.dag_state["current_active_node"] = "frame_acquire"
            state.dag_state["nodes"]["frame_acquire"]["is_active"] = True
            state.dag_state["nodes"]["frame_acquire"]["status"] = "active"
            state.dag_state["groups"]["part_capture_alignment"]["status"] = "running"
            state.latest_telemetry["current_page"] = 19
            state.latest_telemetry["current_top_line"] = 394
            state.latest_telemetry["current_bottom_line"] = 415
            state.captured_frames["f_19"] = {
                "frame_id": "f_19",
                "page_index": 19,
                "top_line": 394,
                "bottom_line": 415,
                "created_at": datetime.now().isoformat(),
            }
        finally:
            reset_current_session_id(tok2)

        def _fake_active_proj():
            from services.session_manager import get_current_session_id
            return proj_part2 if get_current_session_id() == sess2_id else proj_map

        with patch("db.get_active_project", side_effect=_fake_active_proj), \
             patch("db.get_project", side_effect=lambda pid: proj_part2 if pid == "proj_part_sess2" else proj_map), \
             patch.object(state, "ensure_diagnostics_trace_backfilled", MagicMock()):

            # 1. Inspect default session -> Map Image Capture Line 232 of 3,434
            dash1 = dms.get_mobile_dashboard_snapshot(selected_session_id=DEFAULT_SESSION_ID)
            assert dash1["active_session_count"] >= 2
            assert dash1["running_session_count"] >= 2
            assert dash1["selected_session_id"] == DEFAULT_SESSION_ID
            act1 = dash1["selected_session"]["activity"]
            assert act1["kind"] == "MAP_CAPTURE"
            assert act1["current_line"] == 232
            assert act1["total_lines"] == 3434
            assert "Line 232 of 3,434" in act1["headline"]
            assert dash1["selected_session"]["file_at_line"]["file_name"] == "InsuranceApp_impact_map.md"
            assert "Bundle Map" in dash1["selected_session"]["file_at_line"]["type_label"]

            # 2. Switch to Session 2 -> Part Image Capture on Line 415 -> ContextTokenSlicerModal.tsx (TypeScript React)
            dash2 = dms.get_mobile_dashboard_snapshot(selected_session_id=sess2_id)
            assert dash2["selected_session_id"] == sess2_id
            act2 = dash2["selected_session"]["activity"]
            assert act2["kind"] == "PART_CAPTURE"
            assert act2["current_line"] == 415
            assert act2["total_lines"] == 1200
            fal2 = dash2["selected_session"]["file_at_line"]
            assert fal2["file_name"] == "ContextTokenSlicerModal.tsx"
            assert fal2["extension"] == ".tsx"
            assert fal2["file_type"] == "TypeScript React"
            assert fal2["type_label"] == ".tsx · TypeScript React"
            assert fal2["start_line"] == 251 and fal2["end_line"] == 700
            assert fal2["file_line_offset"] == 165  # 415 - 251 + 1
            assert fal2["file_index"] == 2 and fal2["total_files_in_part"] == 3
            mapped = dash2["selected_session"]["mapped_files"]
            assert len(mapped) == 3
            assert mapped[1]["is_active"] is True
            assert mapped[0]["file_type"] == "Markdown"
            assert mapped[2]["file_type"] == "CSS"
    finally:
        if sess2_id:
            session_manager.remove_session(sess2_id)
        state.capture_loop_running = orig_running
        state.captured_frames.clear()
        state.captured_frames.update(orig_frames)
        state.document_lines.clear()
        state.document_lines.update(orig_doc)
        state.latest_telemetry.clear()
        state.latest_telemetry.update(orig_tel)
        state.dag_state.clear()
        state.dag_state.update(orig_dag)
        state.multipart_bundle_state.clear()
        state.multipart_bundle_state.update(orig_mp)
        state.orchestration_state.clear()
        state.orchestration_state.update(orig_orch)
        dms.reset_monitor_runtime()


def test_text_capture_health_detects_line_and_word_wrap_capture_failures():
    """
    Verifies precise detection when text is NOT being captured across BOTH:
      1. Line-number tracking: missing gutter, line gap, frozen duplicate line range, 0 OCR lines.
      2. Word-wrap text tracking: frozen identical text anchors/viewport hash, empty wrap text,
         and lost wrap row overlap.
    """
    t0 = datetime.now()
    # 1. Clean line-numbered progression -> ok
    clean_frames = [
        {"frame_id": "f1", "page_index": 1, "top_line": 1, "bottom_line": 22, "created_at": t0.isoformat()},
        {"frame_id": "f2", "page_index": 2, "top_line": 23, "bottom_line": 44, "created_at": (t0 + timedelta(seconds=3)).isoformat()},
    ]
    h_ok, d_ok = dms.assess_text_capture_health(clean_frames, is_running=True, capture_expected_now=True)
    assert h_ok["status"] == "ok"
    assert h_ok["is_capturing_text"] is True
    assert h_ok["line_tracking_ok"] is True
    assert h_ok["gap_count"] == 0
    assert d_ok["f2"]["delta_seconds"] == 3.0

    # 2. Skipped line gap (22 -> 35) -> warning with exact gap range
    gap_frames = [
        {"frame_id": "g1", "page_index": 1, "top_line": 1, "bottom_line": 22, "created_at": t0.isoformat()},
        {"frame_id": "g2", "page_index": 2, "top_line": 35, "bottom_line": 56, "created_at": (t0 + timedelta(seconds=4)).isoformat()},
    ]
    h_gap, d_gap = dms.assess_text_capture_health(gap_frames, is_running=True, capture_expected_now=True)
    assert h_gap["status"] == "warning"
    assert h_gap["issue_code"] == "line_gap"
    assert h_gap["gap_count"] == 1
    assert h_gap["line_tracking_ok"] is False
    assert d_gap["g2"]["gap_before_lines"] == 12
    assert d_gap["g2"]["gap_from_line"] == 23
    assert d_gap["g2"]["gap_to_line"] == 34

    # 3. Frozen identical line range across consecutive captures -> not_capturing!
    frozen_ln = [
        {"frame_id": "fl1", "page_index": 1, "top_line": 100, "bottom_line": 122, "viewport_hash": "abc", "created_at": t0.isoformat()},
        {"frame_id": "fl2", "page_index": 2, "top_line": 100, "bottom_line": 122, "viewport_hash": "abc", "created_at": (t0 + timedelta(seconds=5)).isoformat()},
    ]
    h_fl, _ = dms.assess_text_capture_health(frozen_ln, is_running=True, capture_expected_now=True)
    assert h_fl["status"] == "not_capturing"
    assert h_fl["is_capturing_text"] is False
    assert h_fl["issue_code"] == "frozen_line_range"
    assert h_fl["latest_frame_not_capturing"] is True

    # 4. Missing gutter line numbers (blank/obstructed non-wrap frame) -> not_capturing!
    blank_ln = [
        {"frame_id": "b1", "page_index": 1, "top_line": 1, "bottom_line": 22, "created_at": t0.isoformat()},
        {"frame_id": "b2", "page_index": 2, "top_line": 0, "bottom_line": 0, "created_at": (t0 + timedelta(seconds=4)).isoformat()},
    ]
    h_blank, _ = dms.assess_text_capture_health(blank_ln, is_running=True, capture_expected_now=True)
    assert h_blank["status"] == "not_capturing"
    assert h_blank["issue_code"] == "missing_gutter_line"

    # 5. Word-wrap text advancing normally -> ok
    wrap_ok = [
        {
            "frame_id": "w1_wrap",
            "page_index": 50,
            "top_line": 8087,
            "bottom_line": 8087,
            "viewport_hash": "vh1",
            "wrap_telemetry": {
                "is_zero_gutter": True,
                "parent_line": 8087,
                "pd_from_parent": 10,
                "place_stamp": "L8087+PD10",
                "top_text_anchor": "values, including accumulated dividends",
                "bottom_text_anchor": "What surrender charges do the policies have?",
                "stitch_overlap_rows": 3,
                "continuity_verified": True,
            },
            "created_at": t0.isoformat(),
        },
        {
            "frame_id": "w2_wrap",
            "page_index": 51,
            "top_line": 8087,
            "bottom_line": 8087,
            "viewport_hash": "vh2",
            "wrap_telemetry": {
                "is_zero_gutter": True,
                "parent_line": 8087,
                "pd_from_parent": 11,
                "place_stamp": "L8087+PD11",
                "top_text_anchor": "What surrender charges do the policies have?",
                "bottom_text_anchor": "Does the new policy provide more insurance?",
                "stitch_overlap_rows": 2,
                "continuity_verified": True,
            },
            "created_at": (t0 + timedelta(seconds=3)).isoformat(),
        },
    ]
    h_wok, _ = dms.assess_text_capture_health(wrap_ok, is_running=True, capture_expected_now=True)
    assert h_wok["status"] == "ok"
    assert h_wok["tracking_mode"] == "word_wrap"
    assert h_wok["wrap_tracking_ok"] is True
    assert h_wok["wrap_place_stamp"] == "L8087+PD11"

    # 6. Frozen word-wrap text (same top+bottom text anchors) -> not_capturing!
    wrap_frozen = [
        wrap_ok[0],
        {
            **wrap_ok[0],
            "frame_id": "w2_wrap_stuck",
            "page_index": 51,
            "viewport_hash": "vh_diff_timestamp_only",
            "wrap_telemetry": {
                **wrap_ok[0]["wrap_telemetry"],
                "pd_from_parent": 11,
                "place_stamp": "L8087+PD11",
            },
            "created_at": (t0 + timedelta(seconds=5)).isoformat(),
        },
    ]
    h_wf, _ = dms.assess_text_capture_health(wrap_frozen, is_running=True, capture_expected_now=True)
    assert h_wf["status"] == "not_capturing"
    assert h_wf["issue_code"] == "wrap_text_frozen"
    assert h_wf["wrap_tracking_ok"] is False

    # 7. Empty word-wrap viewport (0 text rows & empty anchors) -> not_capturing!
    wrap_empty = [
        wrap_ok[0],
        {
            "frame_id": "w3_wrap_empty",
            "page_index": 52,
            "top_line": 8087,
            "bottom_line": 8087,
            "extracted_line_count": 0,
            "wrap_telemetry": {
                "is_zero_gutter": True,
                "parent_line": 8087,
                "pd_from_parent": 12,
                "place_stamp": "L8087+PD12",
                "top_text_anchor": "",
                "bottom_text_anchor": "",
                "visual_text_lines_count": 0,
            },
            "created_at": (t0 + timedelta(seconds=6)).isoformat(),
        },
    ]
    h_we, _ = dms.assess_text_capture_health(wrap_empty, is_running=True, capture_expected_now=True)
    assert h_we["status"] == "not_capturing"
    assert h_we["issue_code"] == "wrap_text_empty"
    assert h_we["wrap_tracking_ok"] is False


def test_recent_captures_snapshot_newest_first_and_live_text_not_capturing_stall():
    """
    Verifies:
    1. `get_recent_captures_snapshot` returns newest-first bounded frames with wrap place-stamps,
       thumbnail/image URLs, deltas, and per-frame text capture integrity.
    2. `evaluate_data_driven_progress` immediately raises `stall_source='text_not_capturing'`
       when an active G3 capture produces frozen word-wrap text!
    """
    orig_running = state.capture_loop_running
    orig_frames = dict(state.captured_frames)
    orig_doc = dict(state.document_lines)
    orig_tel = dict(state.latest_telemetry)
    orig_orch = dict(state.orchestration_state)
    orig_active = state.dag_state.get("current_active_node")

    try:
        dms.reset_monitor_runtime()
        fake_proj = {
            "id": "proj_recent_caps",
            "bundle_name": "InsuranceApp",
            "name": "InsuranceApp_part7.md",
            "part_file_name": "InsuranceApp_part7.md",
            "part_number": 7,
            "total_parts": 8,
            "target_total_lines": 900,
            "declared_part_chars": 400000,
            "status": "active",
        }
        t0 = datetime.now()
        frames_db = [
            {
                "frame_id": "cap_001",
                "project_id": "proj_recent_caps",
                "page_index": 1,
                "top_line": 1,
                "bottom_line": 22,
                "created_at": t0.isoformat(),
                "status": "captured",
            },
            {
                "frame_id": "cap_002_wrap",
                "project_id": "proj_recent_caps",
                "page_index": 2,
                "top_line": 23,
                "bottom_line": 23,
                "viewport_hash": "same_vh_99",
                "wrap_telemetry": {
                    "is_zero_gutter": True,
                    "parent_line": 23,
                    "pd_from_parent": 1,
                    "place_stamp": "L23+PD1",
                    "top_text_anchor": "first wrapped paragraph",
                    "bottom_text_anchor": "bottom wrapped anchor",
                },
                "created_at": (t0 + timedelta(seconds=3)).isoformat(),
                "status": "captured",
            },
            {
                "frame_id": "cap_003_wrap",
                "project_id": "proj_recent_caps",
                "page_index": 3,
                "top_line": 23,
                "bottom_line": 23,
                "viewport_hash": "same_vh_99",
                "wrap_telemetry": {
                    "is_zero_gutter": True,
                    "parent_line": 23,
                    "pd_from_parent": 2,
                    "place_stamp": "L23+PD2",
                    "top_text_anchor": "first wrapped paragraph",
                    "bottom_text_anchor": "bottom wrapped anchor",
                },
                "created_at": (t0 + timedelta(seconds=7)).isoformat(),
                "status": "captured",
            },
        ]

        state.capture_loop_running = True
        state.dag_state["current_active_node"] = "frame_acquire"
        state.dag_state["nodes"]["frame_acquire"]["is_active"] = True
        state.dag_state["nodes"]["frame_acquire"]["status"] = "active"
        state.captured_frames.clear()
        for f in frames_db:
            state.captured_frames[f["frame_id"]] = dict(f)
        state.latest_telemetry["current_page"] = 3
        state.latest_telemetry["current_top_line"] = 23
        state.latest_telemetry["current_bottom_line"] = 23

        with patch("db.get_active_project", return_value=fake_proj), \
             patch("db.get_project", return_value=fake_proj), \
             patch("db.get_frames", return_value=frames_db), \
             patch.object(state, "ensure_diagnostics_trace_backfilled", MagicMock()):

            snap = dms.get_recent_captures_snapshot(limit=2)
            assert snap["total_frames_count"] == 3
            assert snap["returned_count"] == 2
            # Strictly newest-first!
            assert snap["frames"][0]["frame_id"] == "cap_003_wrap"
            assert snap["frames"][1]["frame_id"] == "cap_002_wrap"
            assert snap["frames"][0]["is_wrap_frame"] is True
            assert snap["frames"][0]["wrap_place_stamp"] == "L23+PD2"
            assert snap["frames"][0]["text_capture_status"] == "not_capturing"
            assert snap["frames"][0]["text_capture_issue_code"] == "wrap_text_frozen"
            assert "/api/frames/cap_003_wrap/thumbnail" in snap["frames"][0]["thumbnail_url"]
            assert snap["text_capture_health"]["status"] == "not_capturing"

            ev = dms.evaluate_data_driven_progress(now_mono=3000.0)
            assert ev["stall_detected"] is True
            assert ev["stall_source"] == "text_not_capturing"
            assert "Word-wrap text frozen" in ev["stall_reason"]
            assert ev["text_capture_health"]["status"] == "not_capturing"
    finally:
        state.capture_loop_running = orig_running
        state.captured_frames.clear()
        state.captured_frames.update(orig_frames)
        state.document_lines.clear()
        state.document_lines.update(orig_doc)
        state.latest_telemetry.clear()
        state.latest_telemetry.update(orig_tel)
        state.orchestration_state.clear()
        state.orchestration_state.update(orig_orch)
        state.dag_state["current_active_node"] = orig_active
        dms.reset_monitor_runtime()


def test_part_switch_init_end_never_preempts_or_kills_capture_loop_and_auto_repairs():
    """
    Regression test for the Part 1 -> Part 2 `"Preempted by Node init_end"` halt bug:
      1. Invoking `run_single_dag_node("init_end", {"internal_pipeline_step": True})` while
         `frame_acquire` is still marked `active` and an older node task is in-flight MUST NOT
         kill `state.capture_loop_running` and MUST NOT stamp `frame_acquire["error"]` with
         `"Preempted by Node init_end"`.
      2. During a multi-part transition in `run_decoupled_continuous_part_worker`, if G2
         (`execute_dag_group_initialize`) hits a transient error on attempt 1 and then drops
         `capture_loop_running = False` on attempt 2, the worker MUST automatically repair
         and continue seamlessly into Part 2 G3 capture without halting.
    """
    import copy
    from routers import orchestration as orch
    from routers import dag_helpers as dh
    from services import part_decoupled_capture_service as pdcs
    from dag_nodes.base import NodeExecutionResult

    async def _run():
        orig_running = state.capture_loop_running
        orig_dag = copy.deepcopy(state.dag_state)
        orig_orch = copy.deepcopy(state.orchestration_state)
        orig_tel = copy.deepcopy(state.latest_telemetry)
        orig_mp = copy.deepcopy(state.multipart_bundle_state)
        orig_frames = dict(state.captured_frames)
        orig_doc = dict(state.document_lines)
        orig_trace = copy.deepcopy(state.project_diagnostics_trace)
        orig_node_task = orch._current_running_node_task
        orig_node_id = orch._current_running_node_id
        dangling_task = None

        try:
            # --- Part A: run_single_dag_node("init_end") internal step preemption guard ---
            state.capture_loop_running = True
            state.dag_state["current_active_node"] = "frame_acquire"
            state.dag_state["nodes"]["frame_acquire"].update({
                "status": "active",
                "is_active": True,
                "error": None,
            })

            dangling_task = asyncio.create_task(asyncio.sleep(30))
            orch._current_running_node_task = dangling_task
            orch._current_running_node_id = "frame_acquire"

            fake_exec_res = NodeExecutionResult(
                node_id="init_end",
                status="success",
                message="Calibrated 17,922 lines",
                data={"total_lines": 17922},
            )

            with patch.object(orch, "get_active_adb_serial", new=AsyncMock(return_value="mock_serial")), \
                 patch.object(orch, "resolve_and_enforce_dag_device_environment", new=AsyncMock(return_value={"status": "ok"})), \
                 patch.object(orch, "detect_external_display_id", new=AsyncMock(return_value=2)), \
                 patch.object(orch.graph_executor, "run_single_node", new=AsyncMock(return_value=fake_exec_res)), \
                 patch.object(state.ws_manager, "broadcast", new=AsyncMock()):
                res = await orch.run_single_dag_node(
                    "init_end",
                    {"serial": "mock_serial", "internal_pipeline_step": True},
                )

            assert res["status"] == "success"
            assert state.capture_loop_running is True, "Internal init_end step must NEVER kill capture_loop_running"
            fa = state.dag_state["nodes"]["frame_acquire"]
            assert fa["error"] is None, f"Unexpected preemption error stamped on frame_acquire: {fa}"
            assert fa["status"] == "completed"
            assert fa["is_active"] is False

            # --- Part B: Multi-part G2 -> G3 auto-repair on transient failure + stray flag drop ---
            proj_p1 = {
                "id": "proj_ins_p1",
                "bundle_id": "bundle_ins_test",
                "bundle_name": "InsuranceApp_impact",
                "name": "InsuranceApp_impact_part1.md",
                "part_file_name": "InsuranceApp_impact_part1.md",
                "part_number": 1,
                "total_parts": 2,
                "target_total_lines": 500,
                "frame_count": 25,
                "status": "completed",
            }
            proj_p2 = {
                "id": "proj_ins_p2",
                "bundle_id": "bundle_ins_test",
                "bundle_name": "InsuranceApp_impact",
                "name": "InsuranceApp_impact_part2.md",
                "part_file_name": "InsuranceApp_impact_part2.md",
                "part_number": 2,
                "total_parts": 2,
                "target_total_lines": 0,
                "frame_count": 0,
                "status": "active",
            }
            active_proj_box = [proj_p1]
            g2_attempts = []
            g3_calls = []

            async def _fake_mfc_switch(**kwargs):
                active_proj_box[0] = proj_p2
                return {"status": "success", "part_number": 2}

            async def _fake_g2_init(**kwargs):
                g2_attempts.append(len(g2_attempts) + 1)
                if len(g2_attempts) == 1:
                    # Attempt 1 simulates transient preemption failure
                    return {"status": "error", "error": "Preempted by Node init_end"}
                # Attempt 2 succeeds on device, but simulates a stray capture_loop_running=False drop!
                proj_p2["target_total_lines"] = 17922
                state.capture_loop_running = False
                return {"status": "success", "total_lines": 17922}

            async def _fake_g3_cap(**kwargs):
                g3_calls.append(kwargs.get("project_id"))
                proj_p2["frame_count"] = 80
                return {"status": "success", "eof_reached": True, "total_frames": 80}

            state.capture_loop_running = True
            state.orchestration_state["user_stopped_pipeline"] = False
            state.orchestration_state["pipeline_halted_unexpectedly"] = False
            state.multipart_bundle_state.update({
                "is_multipart": True,
                "bundle_id": "bundle_ins_test",
                "bundle_name": "InsuranceApp_impact",
                "total_parts": 2,
                "auto_chain_enabled": True,
                "predetermined_parts": [
                    {"part_number": 1, "file_name": "InsuranceApp_impact_part1.md"},
                    {"part_number": 2, "file_name": "InsuranceApp_impact_part2.md"},
                ],
            })

            def _fake_assess(pid):
                if pid == "proj_ins_p1":
                    return {"capture_complete": True, "ocr_reproduction_complete": False, "frame_count": 25}
                return {"capture_complete": False, "ocr_reproduction_complete": False, "frame_count": 0}

            halt_notify_mock = AsyncMock()
            with patch("db.get_active_project", side_effect=lambda: active_proj_box[0]), \
                 patch("db.get_project", side_effect=lambda pid: proj_p1 if pid == "proj_ins_p1" else (proj_p2 if pid == "proj_ins_p2" else None)), \
                 patch("db.get_bundle_projects", return_value=[proj_p1, proj_p2]), \
                 patch("db.get_frames", return_value=[]), \
                 patch.object(state, "sync_multipart_state_from_alignment", return_value=dict(state.multipart_bundle_state)), \
                 patch.object(state, "sync_resume_frontier_state", return_value={"has_existing_progress": False, "target_total_lines": 0, "last_bottom_line": 0}), \
                 patch.object(state, "prune_regressed_frames", MagicMock()), \
                 patch.object(state, "is_project_id_deleted", return_value=False), \
                 patch.object(dh, "_check_g1_map_integrity_gate_before_downstream", new=AsyncMock(return_value=None)), \
                 patch.object(dh, "get_active_adb_serial", new=AsyncMock(return_value="mock_device")), \
                 patch.object(pdcs, "assess_part_completion_state", side_effect=_fake_assess), \
                 patch.object(pdcs, "run_bundle_all_parts_ocr_and_stitch", new=AsyncMock(return_value={"status": "success"})), \
                 patch.object(dh, "detect_external_display_id", new=AsyncMock(return_value=2)), \
                 patch.object(dh, "execute_dag_group_markdown_file_change", side_effect=_fake_mfc_switch), \
                 patch.object(dh, "execute_dag_group_initialize", side_effect=_fake_g2_init), \
                 patch.object(dh, "execute_dag_group_capture_alignment", side_effect=_fake_g3_cap), \
                 patch.object(dh, "emit_dag_telemetry_event", new=AsyncMock()), \
                 patch.object(dms, "notify_pipeline_halted_immediately", new=halt_notify_mock), \
                 patch.object(state.ws_manager, "broadcast", new=AsyncMock()):
                await dh.run_decoupled_continuous_part_worker(
                    serial="mock_device",
                    project_id="proj_ins_p1",
                    payload={
                        "capture_all_parts_before_ocr": True,
                        "skip_completed_parts": True,
                    },
                )

            assert len(g2_attempts) == 2, f"Expected G2 to auto-retry once and succeed, got {g2_attempts}"
            assert g3_calls == ["proj_ins_p2"], f"Expected auto-repaired worker to enter Part 2 G3 capture, got {g3_calls}"
            assert state.orchestration_state.get("pipeline_halted_unexpectedly") is not True
            assert halt_notify_mock.await_count == 0, "Auto-repaired transient G2 hiccup should not alert severe halt"
        finally:
            if dangling_task and not dangling_task.done():
                dangling_task.cancel()
                try:
                    await dangling_task
                except BaseException:
                    pass
            orch._current_running_node_task = orig_node_task
            orch._current_running_node_id = orig_node_id
            state.capture_loop_running = orig_running
            state.dag_state.clear()
            state.dag_state.update(orig_dag)
            state.orchestration_state.clear()
            state.orchestration_state.update(orig_orch)
            state.latest_telemetry.clear()
            state.latest_telemetry.update(orig_tel)
            state.multipart_bundle_state.clear()
            state.multipart_bundle_state.update(orig_mp)
            state.captured_frames.clear()
            state.captured_frames.update(orig_frames)
            state.document_lines.clear()
            state.document_lines.update(orig_doc)
            state.project_diagnostics_trace.clear()
            state.project_diagnostics_trace.update(orig_trace)

    asyncio.run(_run())


def test_unexpected_pipeline_halt_detects_severe_halted_state_and_alerts_pixel10():
    """
    Verifies that when the pipeline halts unexpectedly (e.g. `frame_acquire` has
    `error="Preempted by Node init_end"` while `is_running=False` and 0/17,922 lines
    captured on Part 2/8):
      1. `evaluate_data_driven_progress` reports `status="HALTED"`, `pipeline_halted=True`,
         `severity="critical"`, `activity["kind"]="HALTED"`, `should_alert_secondary=True`,
         and identifies `G3.1 Image Capture` + `"Preempted by Node init_end"`.
      2. `send_stall_alert_to_secondary` sends a SEVERE `pipeline_halted` broadcast to
         Pixel 10 with `is_halted=true`, `severity=critical`, and `action_required`.
      3. `get_mobile_dashboard_snapshot` exposes `halted_session_count >= 1`,
         `selected_session["is_halted"] == True`, and `status == "HALTED"`.
      4. `push_overlay_status_to_primary` flashes red (`flash_red=true`, `is_halted=true`).
      5. Setting `user_stopped_pipeline = True` (intentional Stop) suppresses false halt alerts.
    """
    import copy

    async def _run():
        orig_running = state.capture_loop_running
        orig_frames = dict(state.captured_frames)
        orig_doc = dict(state.document_lines)
        orig_tel = copy.deepcopy(state.latest_telemetry)
        orig_orch = copy.deepcopy(state.orchestration_state)
        orig_dag = copy.deepcopy(state.dag_state)
        orig_cfg = dict(dms.monitor_config)

        try:
            dms.reset_monitor_runtime()
            dms.update_monitor_config({
                "enabled": True,
                "secondary_alerts_enabled": True,
                "primary_overlay_enabled": True,
            })

            fake_part2 = {
                "id": "proj_ins_part2_halt",
                "bundle_name": "InsuranceApp_impact",
                "name": "InsuranceApp_impact_part2.md",
                "part_file_name": "InsuranceApp_impact_part2.md",
                "part_number": 2,
                "total_parts": 8,
                "target_total_lines": 17922,
                "declared_part_lines": 17922,
                "status": "active",
            }

            state.capture_loop_running = False
            state.captured_frames.clear()
            state.document_lines.clear()
            state.latest_telemetry.update({
                "current_page": 0,
                "current_top_line": 0,
                "current_bottom_line": 0,
                "target_total_lines": 17922,
                "status_message": "DAG Group 'Initialize' complete: 17,922 total lines ready for capture",
            })
            state.orchestration_state["status"] = "IDLE"
            state.orchestration_state["user_stopped_pipeline"] = False
            state.orchestration_state["pipeline_halted_unexpectedly"] = False
            state.orchestration_state["halt_reason"] = None
            state.dag_state["current_active_node"] = None
            state.dag_state["groups"]["part_initialization"]["status"] = "completed"
            state.dag_state["groups"]["part_capture_alignment"]["status"] = "idle"
            state.dag_state["nodes"]["frame_acquire"].update({
                "status": "idle",
                "is_active": False,
                "error": "Preempted by Node init_end",
            })

            shell_calls = []

            async def _fake_adb_shell(cmd, serial=None, timeout=4.0):
                shell_calls.append((serial, cmd))
                return {"status": "ok", "stdout": "Broadcast completed: result=0"}

            with patch("db.get_active_project", return_value=fake_part2), \
                 patch("db.get_project", return_value=fake_part2), \
                 patch.object(state, "ensure_diagnostics_trace_backfilled", MagicMock()), \
                 patch.object(adb, "run_adb_shell", side_effect=_fake_adb_shell), \
                 patch.object(state.ws_manager, "broadcast", new=AsyncMock()):

                ev = dms.evaluate_data_driven_progress(now_mono=4000.0)
                assert ev["pipeline_halted"] is True, f"Expected pipeline_halted=True, got {ev}"
                assert ev["status"] == "HALTED"
                assert ev["severity"] == "critical"
                assert ev["stall_source"] == "pipeline_halted"
                assert ev["should_alert_secondary"] is True
                assert ev["halted_node_id"] == "frame_acquire"
                assert ev["halted_node_label"] == "G3.1 Image Capture"
                assert "Preempted by Node init_end" in ev["halt_error"]
                assert ev["activity"]["kind"] == "HALTED"
                assert ev["activity"]["label"] == "PIPELINE HALTED"

                al = await dms.send_stall_alert_to_secondary(ev, secondary_serial="adb-pixel10")
                assert al["status"] == "ok"
                assert al["alert"]["event_kind"] == "pipeline_halted"
                assert al["alert"]["severity"] == "critical"
                p10_cmds = [c for ser, c in shell_calls if ser == "adb-pixel10"]
                assert any(
                    dms.ACTION_PIPELINE_STALL_ALERT in c
                    and "--es event_kind pipeline_halted" in c
                    and "--es severity critical" in c
                    and "--ez is_halted true" in c
                    and "SEVERE: Pipeline Halted" in c
                    for c in p10_cmds
                ), f"Expected severe pipeline_halted broadcast to Pixel 10, got: {p10_cmds}"

                ov = await dms.push_overlay_status_to_primary(ev, primary_serial="pixel8_ser", force=True)
                assert ov["status"] == "ok"
                p8_cmds = [c for ser, c in shell_calls if ser == "pixel8_ser"]
                assert any(
                    dms.ACTION_UPDATE_OVERLAY_STATUS in c
                    and "--ez is_halted true" in c
                    and "--ez flash_red true" in c
                    and "--es status HALTED" in c
                    for c in p8_cmds
                ), f"Expected red halted HUD broadcast to Pixel 8, got: {p8_cmds}"

                dash = dms.get_mobile_dashboard_snapshot()
                assert dash["halted_session_count"] >= 1
                assert dash["selected_session"]["is_halted"] is True
                assert dash["selected_session"]["status"] == "HALTED"
                assert dash["selected_session"]["activity"]["kind"] == "HALTED"
                assert "Preempted by Node init_end" in dash["selected_session"]["halt_error"]

                # Manual Stop button (`user_stopped_pipeline=True`) MUST NOT trigger a false halt alert!
                state.orchestration_state["user_stopped_pipeline"] = True
                ev_stopped = dms.evaluate_data_driven_progress(now_mono=4005.0)
                assert ev_stopped["pipeline_halted"] is False
                assert ev_stopped["status"] == "IDLE"
                assert ev_stopped["should_alert_secondary"] is False
        finally:
            state.capture_loop_running = orig_running
            state.captured_frames.clear()
            state.captured_frames.update(orig_frames)
            state.document_lines.clear()
            state.document_lines.update(orig_doc)
            state.latest_telemetry.clear()
            state.latest_telemetry.update(orig_tel)
            state.orchestration_state.clear()
            state.orchestration_state.update(orig_orch)
            state.dag_state.clear()
            state.dag_state.update(orig_dag)
            dms.monitor_config.clear()
            dms.monitor_config.update(orig_cfg)
            dms.reset_monitor_runtime()

    asyncio.run(_run())


def test_monitor_map_captures_projects_tree_minimap_and_strict_readonly_browsing():
    """
    Verifies:
      1. `get_monitor_projects_tree()` returns nested bundles -> (`_map.md` + parts) -> files
         in strictly read-only mode without altering active project or session state.
      2. `get_recent_captures_snapshot(source="auto")` automatically surfaces `_map.md` captures
         when the active part has 0 frames yet (fixing false "No images captured") and during G1.
      3. `get_recent_captures_snapshot(source="map", ...)` returns newest-first `_map.md` frames
         paired with a full-range `minimap` (`i=0` newest .. `i=N-1` oldest).
      4. `get_recent_captures_snapshot(source="part", project_id=part1, anchor_line=520)` jumps
         to the exact frame covering line 520 (`focus_index_in_window`) while leaving the active
         session on Part 2 completely untouched.
    """
    import copy
    from services import bundle_map_parser as bmp

    orig_running = state.capture_loop_running
    orig_frames = dict(state.captured_frames)
    orig_doc = dict(state.document_lines)
    orig_tel = copy.deepcopy(state.latest_telemetry)
    orig_orch = copy.deepcopy(state.orchestration_state)
    orig_dag = copy.deepcopy(state.dag_state)

    try:
        dms.reset_monitor_runtime()
        proj_p1 = {
            "id": "proj_ro_p1",
            "bundle_id": "bundle_ins_ro",
            "bundle_name": "InsuranceApp_impact",
            "name": "InsuranceApp_impact_part1.md",
            "part_file_name": "InsuranceApp_impact_part1.md",
            "part_number": 1,
            "total_parts": 2,
            "target_total_lines": 1000,
            "frame_count": 40,
            "status": "completed",
            "codescan_index": [
                {"index": 1, "path": "src/api.yaml", "start_line": 1, "end_line": 499, "lines": 499, "bytes": 12000},
                {"index": 2, "path": "src/service.ts", "start_line": 500, "end_line": 1000, "lines": 501, "bytes": 18000},
            ],
        }
        proj_p2 = {
            "id": "proj_ro_p2",
            "bundle_id": "bundle_ins_ro",
            "bundle_name": "InsuranceApp_impact",
            "name": "InsuranceApp_impact_part2.md",
            "part_file_name": "InsuranceApp_impact_part2.md",
            "part_number": 2,
            "total_parts": 2,
            "target_total_lines": 17922,
            "frame_count": 0,
            "status": "active",
            "codescan_index": [],
        }

        t0 = datetime.now()
        p1_frames = [
            {
                "frame_id": f"p1_f_{idx:03d}",
                "project_id": "proj_ro_p1",
                "page_index": idx,
                "top_line": (idx - 1) * 25 + 1,
                "bottom_line": idx * 25,
                "created_at": (t0 + timedelta(seconds=idx * 2)).isoformat(),
                "status": "captured",
            }
            for idx in range(1, 41)
        ]
        fake_map_frames = [
            {
                "frame_id": f"p0_map_insuranceapp_impact_map_md_pg{pg}",
                "page_index": pg,
                "top_line": (pg - 1) * 22 + 1,
                "bottom_line": pg * 22,
                "captured_at": (t0 + timedelta(seconds=pg)).isoformat(),
                "lines_count": 22,
            }
            for pg in range(1, 51)
        ]
        fake_summaries = {
            "bundle_ins_ro": {
                "bundle_id": "bundle_ins_ro",
                "bundle_name": "InsuranceApp_impact",
                "map_file_name": "InsuranceApp_impact_map.md",
                "map_frames_captured": 50,
                "stitched_lines_count": 1100,
                "total_parts": 2,
                "total_project_files": 2,
                "total_lines": 18922,
                "audit": {"passed": True, "integrity_pct": 100.0},
            }
        }
        fake_map_art = {
            "bundle_id": "bundle_ins_ro",
            "bundle_name": "InsuranceApp_impact",
            "map_file_name": "InsuranceApp_impact_map.md",
            "map_end_line": 1100,
            "map_frames": fake_map_frames,
            "ocr_map_lines": [],
        }

        # Active session is on Part 2 (0 part frames yet!)
        state.capture_loop_running = False
        state.captured_frames.clear()
        state.document_lines.clear()
        state.dag_state["current_active_node"] = None
        activate_spy = MagicMock()

        def _fake_get_project(pid):
            return proj_p1 if pid == "proj_ro_p1" else (proj_p2 if pid == "proj_ro_p2" else None)

        def _fake_get_frames(pid, include_boxes=False):
            return list(p1_frames) if pid == "proj_ro_p1" else []

        with patch("db.get_active_project", return_value=proj_p2), \
             patch("db.get_project", side_effect=_fake_get_project), \
             patch("db.get_projects", return_value=[proj_p1, proj_p2]), \
             patch("db.get_frames", side_effect=_fake_get_frames), \
             patch("db.activate_project", activate_spy), \
             patch.object(bmp, "list_bundle_map_summaries", return_value=fake_summaries), \
             patch.object(bmp, "resolve_bundle_map_artifact", return_value=fake_map_art), \
             patch.object(bmp, "load_map_frames_lightweight", return_value=fake_map_art), \
             patch.object(bmp, "discover_map_frames_on_disk", return_value=[]), \
             patch.object(state, "ensure_diagnostics_trace_backfilled", MagicMock()):

            # 1. Nested Projects Tree shows bundle -> _map.md (50) + Part 1 (40, 2 files) + Part 2 (0)
            tree = dms.get_monitor_projects_tree()
            assert tree["bundle_count"] == 1
            b0 = tree["bundles"][0]
            assert b0["bundle_id"] == "bundle_ins_ro"
            assert b0["map_frames_count"] == 50
            assert b0["total_part_frames"] == 40
            assert b0["total_captures"] == 90
            assert b0["map_file"]["map_file_name"] == "InsuranceApp_impact_map.md"
            assert b0["map_file"]["audit_passed"] is True
            assert len(b0["parts"]) == 2
            assert b0["parts"][0]["frame_count"] == 40
            assert len(b0["parts"][0]["files"]) == 2
            assert b0["parts"][0]["files"][1]["file_name"] == "service.ts"
            assert b0["parts"][0]["files"][1]["start_line"] == 500

            # 2. Auto captures when Part 2 has 0 frames automatically surfaces the 50 `_map.md` frames (newest-first!)
            auto_snap = dms.get_recent_captures_snapshot(source="auto", limit=20)
            assert auto_snap["is_map_captures"] is True
            assert auto_snap["source"] == "map"
            assert auto_snap["total_frames_count"] == 50
            assert auto_snap["map_frames_count"] == 50
            assert len(auto_snap["frames"]) == 20
            assert auto_snap["frames"][0]["page_index"] == 50  # index 0 = MOST RECENT
            assert auto_snap["frames"][0]["newest_index"] == 0
            assert len(auto_snap["minimap"]) == 50
            assert auto_snap["minimap"][0]["pg"] == 50
            assert auto_snap["minimap"][-1]["pg"] == 1

            # 3. Read-only browse of Part 1 jumping to `service.ts` anchor_line=520 (Pg 21: Ln 501..525)
            p1_jump = dms.get_recent_captures_snapshot(
                source="part",
                project_id="proj_ro_p1",
                anchor_line=520,
                limit=10,
            )
            assert p1_jump["is_map_captures"] is False
            assert p1_jump["read_only_browse"] is True
            assert p1_jump["project_id"] == "proj_ro_p1"
            assert p1_jump["total_frames_count"] == 40
            assert len(p1_jump["minimap"]) == 40
            focused = p1_jump["frames"][p1_jump["focus_index_in_window"]]
            assert focused["page_index"] == 21
            assert focused["top_line"] <= 520 <= focused["bottom_line"]

            # 4. Strict Read-Only Guarantee: NEVER activated another project!
            assert activate_spy.call_count == 0
    finally:
        state.capture_loop_running = orig_running
        state.captured_frames.clear()
        state.captured_frames.update(orig_frames)
        state.document_lines.clear()
        state.document_lines.update(orig_doc)
        state.latest_telemetry.clear()
        state.latest_telemetry.update(orig_tel)
        state.orchestration_state.clear()
        state.orchestration_state.update(orig_orch)
        state.dag_state.clear()
        state.dag_state.update(orig_dag)
        dms.reset_monitor_runtime()





