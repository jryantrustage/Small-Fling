import asyncio
import json
import sys
import time
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from PIL import Image

SERVER_DIR = Path(__file__).resolve().parents[1]
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

import db
from services import bundle_timing_telemetry as btt
from services import state


def _isolate_timing_storage(monkeypatch, tmp_path: Path) -> None:
    timelines_dir = tmp_path / "bundle_scan_timelines"
    timing_log = tmp_path / "logs" / "bundle_timing.log"
    monkeypatch.setattr(btt, "TIMELINES_DIR", timelines_dir)
    monkeypatch.setattr(btt, "TIMING_LOG_FILE", timing_log)
    monkeypatch.setattr(btt, "_TIMELINES_CACHE", {})
    monkeypatch.setattr(btt, "_LAST_ACTIVE_BUNDLE_ID", "")


def _isolate_db(monkeypatch, tmp_path: Path) -> None:
    test_db = tmp_path / "test_small_fling.db"
    monkeypatch.setattr(db, "DB_PATH", test_db)
    db.init_db()


def test_part_switch_returns_immediately_and_supersedes_slow_device_task(monkeypatch, tmp_path):
    """
    Verifies that clicking bundle parts rapidly NEVER blocks the HTTP request waiting on
    Microsoft Teams / ADB navigation, and that newer clicks cleanly cancel superseded
    background device-switch tasks via `_part_switch_seq`.
    """
    _isolate_db(monkeypatch, tmp_path)
    _isolate_timing_storage(monkeypatch, tmp_path)

    import routers.dag_helpers as dh

    # Reset single-flight state cleanly for this test
    monkeypatch.setattr(dh, "_part_switch_seq", 0)
    monkeypatch.setattr(dh, "_active_device_switch_task", None)
    monkeypatch.setattr(state, "capture_loop_running", False)
    monkeypatch.setattr(state, "document_lines", {})
    monkeypatch.setattr(state, "captured_frames", {})
    monkeypatch.setattr(
        state,
        "multipart_bundle_state",
        {
            "bundle_id": "bundle_fastswitch",
            "base_prefix": "FastSwitch",
            "total_parts": 3,
            "predetermined_parts": [
                {"part_number": 1, "file_name": "FastSwitch_part1.md", "declared_lines": 500},
                {"part_number": 2, "file_name": "FastSwitch_part2.md", "declared_lines": 500},
                {"part_number": 3, "file_name": "FastSwitch_part3.md", "declared_lines": 500},
            ],
        },
    )

    started_parts: list[int] = []
    completed_parts: list[int] = []
    cancelled_parts: list[int] = []

    async def fake_open_teams(**kwargs):
        pn = int(kwargs["target_part_number"])
        started_parts.append(pn)
        try:
            # Earlier clicks simulate a slow Teams navigation; final click resolves quickly
            await asyncio.sleep(2.5 if pn < 3 else 0.05)
            completed_parts.append(pn)
            return {"success": True, "status": "success", "part_number": pn}
        except asyncio.CancelledError:
            cancelled_parts.append(pn)
            raise

    async def fake_activate_project(**kwargs):
        pn = int(kwargs["part_number"])
        fn = str(kwargs["file_name"])
        proj = {
            "id": f"proj_p{pn}",
            "name": f"FastSwitch (Part {pn}/3)",
            "bundle_id": "bundle_fastswitch",
            "bundle_name": "FastSwitch",
            "part_number": pn,
            "total_parts": 3,
            "part_file_name": fn,
            "target_total_lines": 500,
            "line_count": 0,
            "is_active": True,
        }
        return {"status": "success", "project": proj, "projects": [proj], "frames": [], "file_name": fn}

    async def run_scenario():
        with (
            patch("services.ui_automator_service.open_specific_bundle_part_in_teams", side_effect=fake_open_teams),
            patch.object(state, "activate_or_create_bundle_part_project", side_effect=fake_activate_project),
            patch.object(state, "sync_resume_frontier_state", return_value=None),
            patch.object(state, "clear_deleted_bundle_suppression", return_value=None),
            patch.object(state.ws_manager, "broadcast", new_callable=AsyncMock),
            patch.object(dh, "emit_dag_telemetry_event", new_callable=AsyncMock),
            patch.object(dh, "get_active_adb_serial", new_callable=AsyncMock, return_value="192.168.86.85:5555"),
            patch.object(dh, "detect_external_display_id", new_callable=AsyncMock, return_value=11),
        ):
            t0 = time.perf_counter()
            r1 = await dh.switch_active_bundle_part_and_resume(
                part_number=1, bundle_id="bundle_fastswitch", bundle_name="FastSwitch", total_parts=3, switch_device_file=True
            )
            await asyncio.sleep(0.02)  # let background task 1 enter fake_open_teams
            r2 = await dh.switch_active_bundle_part_and_resume(
                part_number=2, bundle_id="bundle_fastswitch", bundle_name="FastSwitch", total_parts=3, switch_device_file=True
            )
            await asyncio.sleep(0.02)  # let background task 2 enter fake_open_teams
            r3 = await dh.switch_active_bundle_part_and_resume(
                part_number=3, bundle_id="bundle_fastswitch", bundle_name="FastSwitch", total_parts=3, switch_device_file=True
            )
            elapsed = time.perf_counter() - t0

            assert elapsed < 0.8, f"3 rapid part switches took {elapsed:.2f}s (expected <0.8s non-blocking)"
            assert r1["device_switch_queued"] is True
            assert r2["device_switch_queued"] is True
            assert r3["device_switch_queued"] is True
            assert r3["part_number"] == 3

            # Wait for final superseding task (Part 3) to complete
            if dh._active_device_switch_task is not None:
                await asyncio.wait_for(dh._active_device_switch_task, timeout=2.0)

            assert completed_parts == [3], f"Only final Part 3 should finish Teams switch, got {completed_parts}"
            assert 1 in cancelled_parts and 2 in cancelled_parts

            # Also verify switch_device_file=False (e.g. OCR Inspector browsing) skips device task altogether
            r_browse = await dh.switch_active_bundle_part_and_resume(
                part_number=2, bundle_id="bundle_fastswitch", bundle_name="FastSwitch", total_parts=3, switch_device_file=False
            )
            assert r_browse["device_switch_queued"] is False
            assert r_browse["device_switch_result"]["status"] == "skipped"

    asyncio.run(run_scenario())

    # Verify PART_SWITCH_DEVICE process telemetry was persisted for Part 3
    tl = btt.get_bundle_timeline("bundle_fastswitch")
    p3 = next((p for p in tl["parts"] if p["part_number"] == 3), None)
    assert p3 is not None
    assert any(pr["process_name"] == "PART_SWITCH_DEVICE" and pr["status"] == "completed" for pr in p3["processes"])


def test_ocr_inspect_uses_stored_frame_lines_without_reocr(monkeypatch, tmp_path):
    """
    Verifies that `/api/ocr/inspect` serves stored frame lines immediately without calling
    slow `scan_image_with_minicpm` re-OCR — even when `row_slice_text` is missing or gutter
    y-coordinates fall outside legacy `_is_valid_entry` bounds. Also exercises `rescan_ocr_lines`
    with synthesized boxes to guard against NameError regressions.
    """
    import routers.frames_document as fd

    img_path = tmp_path / "frame_cached_001.png"
    Image.new("RGB", (1920, 1080), color=(20, 24, 30)).save(img_path)

    fid = "frame_cached_001"
    stored_lines = [
        {"line_number": 10, "gutter_number": 10, "text": "def alpha():", "confidence": 0.99, "verified": True},
        {"line_number": 11, "gutter_number": 11, "text": "    return 42", "confidence": 0.98, "verified": True},
    ]
    stored_boxes = {
        "gutter_boxes": {
            "10": {"x": 32, "y": 210, "width": 50, "height": 22, "line_number": 10},  # intentionally above ed_top (280)
            "11": {"x": 32, "y": 237, "width": 50, "height": 22, "line_number": 11},
        },
        "line_boxes": {
            "10": {"x": 94, "y": 210, "width": 1700, "height": 22, "line_number": 10},
            "11": {"x": 94, "y": 237, "width": 1700, "height": 22, "line_number": 11},
        },
    }
    cached_entry = {
        "frame_id": fid,
        "page_index": 2,
        "top_line": 10,
        "bottom_line": 11,
        "lines": [dict(l) for l in stored_lines],
        "bounding_boxes": dict(stored_boxes),
        "model_used": "RapidOCR (stored)",
    }

    monkeypatch.setattr(fd, "_ocr_inspect_cache", {})
    monkeypatch.setattr(state, "captured_frames", {fid: cached_entry})

    slow_reocr_mock = AsyncMock(side_effect=AssertionError("scan_image_with_minicpm must NOT be called for stored frames!"))

    async def run_inspect():
        with (
            patch.object(fd, "_get_frame_path", return_value=img_path),
            patch.object(fd.ocr_svc, "scan_image_with_minicpm", slow_reocr_mock),
            patch("ocr_engine.verify_and_repair_ocr_line_positions", side_effect=lambda ls, _img, bb: {"lines": ls, "bounding_boxes": bb, "verified": True}),
        ):
            res = await fd.inspect_ocr_image(image_id=fid, rescan=False, include_available=False)
            assert res["status"] == "success"
            assert res["lines_count"] == 2
            assert res["lines"][0]["text"] == "def alpha():"
            assert slow_reocr_mock.await_count == 0
            # Verification report and inspect cache must both be populated for subsequent instant hits
            assert cached_entry.get("line_position_verification", {}).get("verified") is True
            assert len(fd._ocr_inspect_cache) == 1

            # Also confirm rescan_ocr_lines works cleanly when cached_frame has lines but no bounding_boxes
            cached_entry_no_boxes = {
                "frame_id": fid,
                "page_index": 2,
                "top_line": 10,
                "bottom_line": 11,
                "lines": [dict(l) for l in stored_lines],
                "bounding_boxes": {},
            }
            monkeypatch.setattr(state, "captured_frames", {fid: cached_entry_no_boxes})
            monkeypatch.setattr(fd, "_ocr_inspect_cache", {})
            with (
                patch("services.ocr_service.rescan_lines_on_image_sync", return_value=(stored_lines, [10])),
                patch.object(state, "save_persisted_state", return_value=None),
            ):
                rescan_res = await fd.rescan_ocr_lines(image_id=fid, lines="10", req=None)
                assert rescan_res["status"] == "success"
                assert "gutter_boxes" in cached_entry_no_boxes["bounding_boxes"]

    asyncio.run(run_inspect())


def test_multi_bundle_precision_timing_lifecycle_and_delay_logging(monkeypatch, tmp_path):
    """
    Simulates a complete 2-part multi-bundle scan and verifies:
      1. Exact millisecond & ISO timestamps for bundle start/end, every part start/end,
         every phase/process, and every DAG loop + node.
      2. Automatic detection & delay_ms quantification whenever a process/node/loop exceeds
         expected latency budgets or hits an error/recovery detour.
      3. Ranked bottleneck_analysis with optimization hints and affected parts.
      4. Atomic JSON persistence, reload from disk, structured bundle_timing.log output,
         and FastAPI orchestration endpoints returning the timeline.
    """
    _isolate_db(monkeypatch, tmp_path)
    _isolate_timing_storage(monkeypatch, tmp_path)

    bid = "bundle_insuranceapp"
    bname = "InsuranceApp_impact"
    base_ms = 1_765_700_000_000  # deterministic epoch ms

    # Part 1: P0 metadata scan (fast: 4200ms <= 20000ms budget)
    p0_rec = btt.record_bundle_process(
        bundle_id=bid,
        bundle_name=bname,
        part_number=1,
        total_parts=2,
        file_name="InsuranceApp_impact_part1.md",
        project_id="proj_p1",
        process_name="P0_PART_METADATA_SCAN",
        started_at_ms=base_ms,
        ended_at_ms=base_ms + 4200,
        duration_ms=4200,
        status="completed",
    )
    assert p0_rec["exceeded_expected"] is False
    assert p0_rec["delay_ms"] == 0

    # Part 1 started
    btt.record_part_started(
        bundle_id=bid,
        bundle_name=bname,
        part_number=1,
        total_parts=2,
        file_name="InsuranceApp_impact_part1.md",
        project_id="proj_p1",
        start_line=1,
        target_lines=900,
        reason="Initial part 1 scan",
        started_at_ms=base_ms + 5000,
    )

    # Part 1 P1_INITIALIZE_GROUP took 19,500ms vs 14,000ms expected -> +5,500ms delay!
    p1_rec = btt.record_bundle_process(
        bundle_id=bid,
        bundle_name=bname,
        part_number=1,
        total_parts=2,
        file_name="InsuranceApp_impact_part1.md",
        project_id="proj_p1",
        process_name="P1_INITIALIZE_GROUP",
        started_at_ms=base_ms + 5000,
        ended_at_ms=base_ms + 24500,
        duration_ms=19500,
        status="completed",
    )
    assert p1_rec["exceeded_expected"] is True
    assert p1_rec["delay_ms"] == 5500

    # Part 1 Loop #1: fast normal loop (4100ms, all nodes within budget)
    l1_start = base_ms + 25000
    btt.record_dag_loop_timing(
        bundle_id=bid,
        bundle_name=bname,
        part_number=1,
        total_parts=2,
        file_name="InsuranceApp_impact_part1.md",
        project_id="proj_p1",
        loop_index=1,
        loop_id="loop_0001",
        started_at_ms=l1_start,
        finished_at_ms=l1_start + 4100,
        duration_ms=4100,
        status="success",
        page_index=1,
        top_line=1,
        bottom_line=26,
        extracted_lines=26,
        nodes=[
            {"node_id": "frame_acquire", "name": "Frame Acquire", "status": "completed", "started_at_ms": l1_start, "finished_at_ms": l1_start + 700, "duration_ms": 700},
            {"node_id": "local_ai_ocr", "name": "Local AI OCR", "status": "completed", "started_at_ms": l1_start + 700, "finished_at_ms": l1_start + 2300, "duration_ms": 1600},
            {"node_id": "arrow_down", "name": "Arrow Down", "status": "completed", "started_at_ms": l1_start + 2300, "finished_at_ms": l1_start + 3500, "duration_ms": 1200},
            {"node_id": "document_assemble", "name": "Assemble", "status": "completed", "started_at_ms": l1_start + 3500, "finished_at_ms": l1_start + 4100, "duration_ms": 600},
        ],
    )

    # Part 1 Loop #2: slow `arrow_down` node (6200ms vs 3500ms budget -> +2700ms delay)
    l2_start = base_ms + 30000
    btt.record_dag_loop_timing(
        bundle_id=bid,
        bundle_name=bname,
        part_number=1,
        total_parts=2,
        file_name="InsuranceApp_impact_part1.md",
        project_id="proj_p1",
        loop_index=2,
        loop_id="loop_0002",
        started_at_ms=l2_start,
        finished_at_ms=l2_start + 9500,
        duration_ms=9500,
        status="success",
        page_index=2,
        top_line=27,
        bottom_line=52,
        extracted_lines=26,
        nodes=[
            {"node_id": "frame_acquire", "name": "Frame Acquire", "status": "completed", "started_at_ms": l2_start, "finished_at_ms": l2_start + 900, "duration_ms": 900},
            {"node_id": "local_ai_ocr", "name": "Local AI OCR", "status": "completed", "started_at_ms": l2_start + 900, "finished_at_ms": l2_start + 3100, "duration_ms": 2200},
            {"node_id": "arrow_down", "name": "Arrow Down", "status": "completed", "started_at_ms": l2_start + 3100, "finished_at_ms": l2_start + 9300, "duration_ms": 6200},
        ],
    )

    # Part 1 Loop #3: recovery detour (auto_recovered)
    l3_start = base_ms + 40000
    btt.record_dag_loop_timing(
        bundle_id=bid,
        bundle_name=bname,
        part_number=1,
        total_parts=2,
        file_name="InsuranceApp_impact_part1.md",
        project_id="proj_p1",
        loop_index=3,
        loop_id="loop_0003",
        started_at_ms=l3_start,
        finished_at_ms=l3_start + 14200,
        duration_ms=14200,
        status="auto_recovered",
        page_index=3,
        top_line=53,
        bottom_line=78,
        extracted_lines=26,
        recovery_applied="dismissed_mini_modal",
        nodes=[],
    )

    # Part 1 ended at 100%
    btt.record_part_ended(
        bundle_id=bid,
        bundle_name=bname,
        part_number=1,
        total_parts=2,
        file_name="InsuranceApp_impact_part1.md",
        project_id="proj_p1",
        status="completed",
        end_line=900,
        target_lines=900,
        reason="Reached 100% EOF",
        ended_at_ms=base_ms + 55000,
    )

    # Part transition took 22,000ms vs 15,000ms budget -> +7,000ms delay!
    btt.record_bundle_process(
        bundle_id=bid,
        bundle_name=bname,
        part_number=2,
        total_parts=2,
        file_name="InsuranceApp_impact_part2.md",
        project_id="proj_p2",
        process_name="PART_TRANSITION_OPEN_NEXT",
        started_at_ms=base_ms + 55000,
        ended_at_ms=base_ms + 77000,
        duration_ms=22000,
        status="completed",
    )

    # Part 2 started
    btt.record_part_started(
        bundle_id=bid,
        bundle_name=bname,
        part_number=2,
        total_parts=2,
        file_name="InsuranceApp_impact_part2.md",
        project_id="proj_p2",
        start_line=1,
        target_lines=600,
        reason="Auto-chained to Part 2",
        started_at_ms=base_ms + 77000,
    )

    # Part 2 Loop #4: error in frame_acquire (4000ms)
    l4_start = base_ms + 78000
    btt.record_dag_loop_timing(
        bundle_id=bid,
        bundle_name=bname,
        part_number=2,
        total_parts=2,
        file_name="InsuranceApp_impact_part2.md",
        project_id="proj_p2",
        loop_index=4,
        loop_id="loop_0004",
        started_at_ms=l4_start,
        finished_at_ms=l4_start + 4000,
        duration_ms=4000,
        status="error",
        page_index=1,
        top_line=1,
        bottom_line=1,
        extracted_lines=0,
        failed_node="frame_acquire",
        error_reason="ADB screencap timeout",
        nodes=[
            {"node_id": "frame_acquire", "name": "Frame Acquire", "status": "error", "started_at_ms": l4_start, "finished_at_ms": l4_start + 4000, "duration_ms": 4000},
        ],
    )

    # Part 2 Loop #5: success
    l5_start = base_ms + 82500
    btt.record_dag_loop_timing(
        bundle_id=bid,
        bundle_name=bname,
        part_number=2,
        total_parts=2,
        file_name="InsuranceApp_impact_part2.md",
        project_id="proj_p2",
        loop_index=5,
        loop_id="loop_0005",
        started_at_ms=l5_start,
        finished_at_ms=l5_start + 3800,
        duration_ms=3800,
        status="success",
        page_index=2,
        top_line=1,
        bottom_line=26,
        extracted_lines=26,
        nodes=[],
    )

    # Part 2 ended -> marks entire bundle completed
    btt.record_part_ended(
        bundle_id=bid,
        bundle_name=bname,
        part_number=2,
        total_parts=2,
        file_name="InsuranceApp_impact_part2.md",
        project_id="proj_p2",
        status="completed",
        end_line=600,
        target_lines=600,
        reason="Final part 100% EOF",
        ended_at_ms=base_ms + 90000,
        bundle_completed=True,
    )

    # Clear memory cache to verify disk reload works identically
    btt._TIMELINES_CACHE.clear()
    persisted_file = btt.TIMELINES_DIR / f"{bid}.json"
    assert persisted_file.exists()

    tl = btt.get_bundle_timeline(bid)
    assert tl["status"] == "ok"
    summary = tl["bundle_summary"]
    assert summary["status"] == "completed"
    assert summary["total_parts"] == 2
    assert summary["parts_started_count"] == 2
    assert summary["parts_completed_count"] == 2
    assert summary["bundle_started_at_ms"] == base_ms
    assert summary["bundle_ended_at_ms"] == base_ms + 90000
    assert summary["total_elapsed_ms"] == 90000
    assert summary["bundle_started_at_iso"]
    assert summary["bundle_ended_at_iso"]
    assert summary["total_dag_loops"] == 5
    assert summary["slow_dag_loops_count"] == 1  # Loop #3 (14200ms > 12000ms)
    assert summary["failed_dag_loops_count"] == 1  # Loop #4
    # Expected delays: P1(+5500) + arrow_down(+2700) + recovery(+2200) + transition(+7000) + frame_acquire_err(+4000) = 21400ms
    assert summary["total_delay_ms"] == 21400
    assert summary["total_issues_and_delays"] == 5

    # Check per-part timestamps & sessions
    assert len(tl["parts"]) == 2
    p1, p2 = tl["parts"][0], tl["parts"][1]
    assert p1["part_started_at_ms"] == base_ms + 5000
    assert p1["part_ended_at_ms"] == base_ms + 55000
    assert p1["total_active_ms"] == 50000
    assert p1["loop_count"] == 3
    assert p1["sessions"][0]["started_at_iso"] and p1["sessions"][0]["ended_at_iso"]
    assert p2["part_started_at_ms"] == base_ms + 77000
    assert p2["part_ended_at_ms"] == base_ms + 90000
    assert p2["total_active_ms"] == 13000
    assert p2["loop_count"] == 2

    # Check per-loop start/completed timestamps & per-node timestamps
    assert len(tl["dag_loops"]) == 5
    for lp in tl["dag_loops"]:
        assert lp["started_at_iso"] and lp["completed_at_iso"]
        assert lp["completed_at_ms"] >= lp["started_at_ms"]
    l2 = tl["dag_loops"][1]
    arrow_node = next(n for n in l2["nodes"] if n["node_id"] == "arrow_down")
    assert arrow_node["exceeded_expected"] is True
    assert arrow_node["delay_ms"] == 2700
    assert arrow_node["started_at_iso"] and arrow_node["ended_at_iso"]

    # Check ranked bottleneck analysis
    bn = tl["bottleneck_analysis"]
    assert len(bn) == 5
    assert bn[0]["process_or_node"] == "PART_TRANSITION_OPEN_NEXT"
    assert bn[0]["total_delay_ms"] == 7000
    assert bn[1]["process_or_node"] == "P1_INITIALIZE_GROUP"
    assert bn[1]["total_delay_ms"] == 5500
    assert all(item["optimization_hint"] for item in bn)

    # Check structured timing log written to disk
    log_text = btt.TIMING_LOG_FILE.read_text(encoding="utf-8")
    for tag in ("[PART_START]", "[PART_END]", "[PROCESS]", "[DAG_LOOP]", "[WARNING]", "[ERROR]"):
        assert tag in log_text

    # Check FastAPI orchestration endpoints expose bundle_timeline cleanly
    import routers.orchestration as orch

    async def check_endpoints():
        ep_tl = await orch.get_dag_bundle_timeline_endpoint(bundle_id=bid)
        assert ep_tl["bundle_summary"]["total_delay_ms"] == 21400

        ep_list = await orch.list_dag_bundle_timelines_endpoint()
        assert ep_list["status"] == "ok"
        assert any(b["bundle_id"] == bid for b in ep_list["bundles"])

        monkeypatch.setattr(state, "multipart_bundle_state", {"bundle_id": bid})
        with patch.object(db, "get_active_project", return_value={"id": "proj_p2", "bundle_id": bid}):
            ep_report = await orch.get_dag2_performance_report()
            assert ep_report["bundle_timeline"]["bundle_id"] == bid
            ep_diag = await orch.get_dag_diagnostics_trace_endpoint()
            assert ep_diag["bundle_timeline"]["bundle_id"] == bid

    asyncio.run(check_endpoints())


def test_inline_char_diff_and_accuracy_verifier_handle_1mb_minified_line_fast():
    """
    Guards against the O(N^2)/O(N^3) difflib.SequenceMatcher hang reproduced on
    InsuranceApp_impact_part7.md (which contains a 937,006-char single-line JSON entry).
    """
    from services.ocr_post_processor import _inline_char_diff, build_file_diff_entry
    from services.accuracy_verifier import calculate_character_fidelity

    chunk = '{"questionType":"component","code":"Med01","text":"Chronic Disease"},'
    # Build ~950KB single line with localized edits AND widely separated edits
    huge_before = "[" + (chunk * 14000) + '{"end":true}]'
    assert len(huge_before) > 900_000
    huge_after_local = huge_before[:500000] + "FIXED_TOKEN" + huge_before[500011:]
    huge_after_wide = huge_before[:100] + "EDIT_A" + huge_before[106:-100] + "EDIT_B" + huge_before[-94:]

    t0 = time.perf_counter()
    ops_local = _inline_char_diff(huge_before, huge_after_local)
    ops_wide = _inline_char_diff(huge_before, huge_after_wide)
    diff_entry = build_file_diff_entry(
        file_entry={"normalized_path": "data/huge.json", "ext": ".json", "start_md_line": 10},
        raw_content=huge_before,
        fixed_content=huge_after_wide,
        file_line_map={},
        line_fixes_by_ln={},
    )
    acc_local, discs_local = calculate_character_fidelity(huge_after_local, huge_before)
    acc_wide, discs_wide = calculate_character_fidelity(huge_after_wide, huge_before)
    elapsed = time.perf_counter() - t0

    assert elapsed < 1.5, f"Huge-line diff & fidelity took {elapsed:.2f}s (expected <1.5s)"
    assert any(op["type"] == "insert" and "FIXED_TOKEN" in op["text"] for op in ops_local)
    assert any(op["type"] in ("delete", "insert") for op in ops_wide)
    assert diff_entry["changed_lines_count"] == 1
    cl = diff_entry["changed_lines"][0]
    assert cl["before_truncated"] is True
    assert len(cl["before"]) < 3000 and len(cl["after"]) < 3000
    assert acc_local > 99.0 and len(discs_local) >= 1
    assert acc_wide > 99.0 and len(discs_wide) >= 1


def test_ts_analyzer_worker_handles_1mb_corrupted_json_without_timeout():
    """
    Guards against the 30s Node worker timeout caused by embedding a 937KB line snippet
    into thousands of cascading JSON parseDiagnostics.
    """
    from services.analyzer_bridge import analyzer_bridge

    bad_chunk = '{"k":"v", "bad" 1},'
    huge_corrupted_json = "[" + (bad_chunk * 48000) + "]"
    assert len(huge_corrupted_json) > 900_000

    t0 = time.perf_counter()
    res = analyzer_bridge.validate_files_sync(
        [{"path": "data/corrupted_huge.json", "normalized_path": "data/corrupted_huge.json", "ext": ".json", "content": huge_corrupted_json, "start_md_line": 1}],
        include_semantic_in_diagnostics=False,
        syntactic_only=True,
    )
    elapsed = time.perf_counter() - t0

    assert res.get("status") == "ok", f"Worker failed: {res.get('error')}"
    assert elapsed < 8.0, f"Worker took {elapsed:.2f}s on 900KB corrupted JSON (expected <8s)"
    diags = res.get("diagnostics") or []
    assert 1 <= len(diags) <= 120
    assert all(len(str(d.get("snippet") or "")) <= 340 for d in diags)


def test_p3_post_capture_analyzer_single_flight_coalesces_concurrent_requests(monkeypatch, tmp_path):
    """
    Verifies concurrent calls to execute_dag_group_post_capture_analyzer for the same
    project_id coalesce onto a single in-flight execution instead of launching duplicate
    runs and records P3_ANALYZER_PARSE timing telemetry.
    """
    _isolate_db(monkeypatch, tmp_path)
    _isolate_timing_storage(monkeypatch, tmp_path)

    import routers.dag_helpers as dh

    monkeypatch.setattr(dh, "_inflight_p3_analyzer_tasks", {})
    call_counts = {"markdown_tag_parser": 0, "ast_compiler_validator": 0, "sandbox_ide": 0}

    async def fake_run_node(node_id: str, payload: dict):
        call_counts[node_id] = call_counts.get(node_id, 0) + 1
        await asyncio.sleep(0.15)
        return {"status": "success", "node_id": node_id, "vfs_files_count": 3}

    async def run_concurrent():
        with (
            patch.object(dh, "_call_run_single_dag_node", side_effect=fake_run_node),
            patch.object(dh, "emit_dag_telemetry_event", new_callable=AsyncMock),
            patch.object(state, "is_edge_connected", return_value=True),
            patch.object(state.ws_manager, "broadcast", new_callable=AsyncMock),
            patch.object(
                dh,
                "_get_active_bundle_timing_ctx",
                return_value={
                    "bundle_id": "bundle_p3_sf",
                    "bundle_name": "P3SingleFlight",
                    "part_number": 1,
                    "total_parts": 1,
                    "file_name": "P3SingleFlight_part1.md",
                    "project_id": "proj_sf",
                },
            ),
        ):
            results = await asyncio.gather(
                *[dh.execute_dag_group_post_capture_analyzer(project_id="proj_sf") for _ in range(5)]
            )
            assert all(r["status"] == "success" and r["project_id"] == "proj_sf" for r in results)

    asyncio.run(run_concurrent())
    assert call_counts == {"markdown_tag_parser": 1, "ast_compiler_validator": 1, "sandbox_ide": 1}

    tl = btt.get_bundle_timeline("bundle_p3_sf")
    p1 = next((p for p in tl["parts"] if p["part_number"] == 1), None)
    assert p1 is not None
    assert any(pr["process_name"] == "P3_ANALYZER_PARSE" and pr["status"] == "completed" for pr in p1["processes"])

