"""
Regression tests for the G3 DAG Loop Halt, 0-Gutter Word-Wrap Mislabeling,
Offline-Pill Rollback Oscillation, and End-to-End Bundle Auto-Resume fixes:

  1. Sparse repetitive JSON pages with low whole-body MAD (< 2.2) but multi-row
     pixel movement (`editor_viewport_changed == True`) never falsely trigger
     `consecutive_duplicate_viewport` or `G3 Target Line Gate BLOCKED`.
  2. Identical repeated code/JSON blocks whose `viewport_hash` collides still
     advance cleanly when `probe_map_gutter_bounds_fast` confirms advancing line bounds.
  3. Mid-file transient viewport stalls / duplicate freezes before `target_total_lines`
     trigger bounded inline recovery inside G3 (`_recover_mid_part_position`) and
     continue to EOF instead of halting at 79%.
  4. Dark-mode 0-gutter wrapped continuation frames (and monotonic frontier regressions)
     are never mislabeled as `frame_00001_00025`; they route cleanly through
     `part_wrap_align` as `frame_<frontier>_<frontier>_wrap####`.
  5. `run_decoupled_continuous_part_worker` automatically runs bounded Heal & Resume
     on recoverable mid-part G3 interruptions (completing all parts -> Stage B G4 OCR
     & bundle `.md` reproduction), while strictly honoring Teams PIN 2992 lockout
     protection and project deletion cancellation.
  6. Direct regression verification against captured Offline-pill and 0-gutter wrap
     PNG frames when present on disk.
"""

from __future__ import annotations

import asyncio
import copy
import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch

import cv2
import numpy as np
import pytest

SERVER_DIR = Path(__file__).resolve().parents[1]
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

import db
from dag_nodes.part_gutter_align_node import evaluate_gutter_continuity
from dag_nodes.part_wrap_align_node import analyze_word_wrap_frame
from routers import dag_helpers
from services import part_decoupled_capture_service as pdcs
from services import state
from services.map_ocr_engine import probe_map_gutter_bounds_fast


@pytest.fixture
def isolated_env(tmp_path):
    """Provides an isolated SQLite DB and in-memory state without touching live storage."""
    orig_db_path = db.DB_PATH
    orig_frames_dir = state.FRAMES_DIR
    orig_diag_file = state.DIAGNOSTICS_TRACE_FILE
    orig_captured = copy.deepcopy(state.captured_frames)
    orig_doc = copy.deepcopy(state.document_lines)
    orig_dag = copy.deepcopy(state.dag_state)
    orig_orch = copy.deepcopy(state.orchestration_state)
    orig_tel = copy.deepcopy(state.latest_telemetry)
    orig_mp = copy.deepcopy(state.multipart_bundle_state)
    orig_headless = copy.deepcopy(state.headless_telemetry_session)
    orig_diag = copy.deepcopy(state.project_diagnostics_trace)
    orig_align = copy.deepcopy(state.latest_alignment_status)
    orig_loop = state.capture_loop_running

    db.close_all_connections()
    db.DB_PATH = tmp_path / "test_g3_halt.db"
    frames_dir = tmp_path / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    state.FRAMES_DIR = frames_dir
    state.DIAGNOSTICS_TRACE_FILE = tmp_path / "project_diagnostics_trace.json"

    db.init_db()
    state.captured_frames.clear()
    state.document_lines.clear()
    state.multipart_bundle_state.clear()
    state.headless_telemetry_session.clear()
    state.project_diagnostics_trace["project_id"] = None
    state.project_diagnostics_trace["part_metadata_driver"] = {}
    state.project_diagnostics_trace["bundle_metadata_driver"] = {}
    state.orchestration_state["character_tracking_mode"] = False
    state.orchestration_state["character_tracking_line"] = 0
    state.orchestration_state["offline_overlay_detected"] = False
    state.orchestration_state["manual_attention_required"] = False
    state.orchestration_state["halt_reason"] = None
    state.latest_telemetry["current_bottom_line"] = 0
    state.latest_telemetry["current_top_line"] = 0
    state.latest_telemetry["target_total_lines"] = 0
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
        state.headless_telemetry_session.clear()
        state.headless_telemetry_session.update(orig_headless)
        state.project_diagnostics_trace.clear()
        state.project_diagnostics_trace.update(orig_diag)
        state.latest_alignment_status.clear()
        state.latest_alignment_status.update(orig_align)
        state.capture_loop_running = orig_loop


def _make_sparse_json_png(page_idx: int, width: int = 1280, height: int = 1024) -> bytes:
    """
    Synthesizes a dark-mode sparse repetitive JSON screen (~94% solid bg=31) where
    consecutive pages have low whole-body MAD (~1.0–1.9 < 2.2) yet >3,000 changed
    pixels across 18+ rows (mirroring the US States JSON array in DIXUI_impact_part6).
    """
    img = np.full((height, width, 3), 31, dtype=np.uint8)
    # Identical narrow JSON scaffold shifted by a small unique horizontal/value offset per page
    for r in range(20):
        y = 308 + r * 27
        # Gutter digits strip (left)
        cv2.rectangle(img, (44, y - 6), (86, y + 6), (145, 145, 145), -1)
        # Sparse JSON value changing cleanly per page (keeps whole-body MAD ~1.1–1.7 while diff_px > 4,000)
        x_shift = (page_idx * 19 + r * 7) % 90
        cv2.rectangle(img, (510 + x_shift, y - 5), (565 + x_shift, y + 5), (210, 150, 95), -1)
    ok, buf = cv2.imencode(".png", img)
    assert ok
    return bytes(buf.tobytes())


def _make_dark_zero_gutter_wrap_png(seed_val: int = 1, width: int = 1280, height: int = 1024) -> bytes:
    """Synthesizes a dark-mode 0-gutter full-page word-wrapped continuation screen with crisp OCR-readable text."""
    img = np.full((height, width, 3), 31, dtype=np.uint8)
    # Zero ink in gutter column (x < 102); real wrapped JSON tokens across the code area so RapidOCR detects >= 15 rows
    for r in range(20):
        y = 318 + r * 28
        txt = f'{{"monthlyCost":{30.5 + r + seed_val:.1f},"planName":"BenefitTier_{r:02d}","deductible":500,"coinsurance":0.2}}'
        cv2.putText(img, txt, (120, y), cv2.FONT_HERSHEY_SIMPLEX, 0.58, (110, 175, 225), 1, cv2.LINE_AA)
    ok, buf = cv2.imencode(".png", img)
    assert ok
    return bytes(buf.tobytes())


def test_sparse_json_low_mad_never_triggers_false_duplicate_halt(isolated_env):
    """
    Root Cause #1: Even if `duplicate_mad_threshold` is still configured at 2.2,
    sparse JSON pages with `body_mad < 2.2` and real multi-row pixel movement must
    NEVER trigger `consecutive_duplicate_viewport` or halt before `target_total_lines`.
    """
    proj = db.create_project("DIXUI_impact_part6", target_total_lines=90)
    pid = proj["id"]
    db.activate_project(pid)

    snaps = [_make_sparse_json_png(i) for i in range(4)]
    # Verify our synthetic fixture reproduces the exact low-MAD + high-diff_px condition
    from ocr_engine import editor_viewport_changed

    im0 = cv2.imdecode(np.frombuffer(snaps[0], np.uint8), cv2.IMREAD_COLOR)
    im1 = cv2.imdecode(np.frombuffer(snaps[1], np.uint8), cv2.IMREAD_COLOR)
    mad01 = pdcs._compute_body_mad(im0, im1)
    chg01, meta01 = editor_viewport_changed(im0, im1)
    assert mad01 is not None and mad01 < 2.2
    assert chg01 is True and meta01["changed_rows"] >= 2

    snap_iter = iter(snaps)
    probe_seq = iter([
        {"ok": True, "top_line": 1, "safe_bottom_line": 23, "bottom_line": 23, "visible_visual_rows": 23, "gutter_map": [(308.0 + i * 27, 1 + i) for i in range(23)]},
        {"ok": True, "top_line": 23, "safe_bottom_line": 46, "bottom_line": 46, "visible_visual_rows": 23, "gutter_map": [(308.0 + i * 27, 23 + i) for i in range(24)]},
        {"ok": True, "top_line": 46, "safe_bottom_line": 68, "bottom_line": 68, "visible_visual_rows": 23, "gutter_map": [(308.0 + i * 27, 46 + i) for i in range(23)]},
        {"ok": True, "top_line": 68, "safe_bottom_line": 90, "bottom_line": 90, "visible_visual_rows": 23, "gutter_map": [(308.0 + i * 27, 68 + i) for i in range(23)]},
    ])

    async def fake_cap(*args, **kwargs):
        return next(snap_iter)

    def fake_probe(*args, **kwargs):
        return next(probe_seq)

    with (
        patch("services.adb_service.get_active_adb_serial", new=AsyncMock(return_value="mock-device")),
        patch("services.adb_service.detect_external_display_id", new=AsyncMock(return_value=0)),
        patch("services.adb_service.fetch_current_display_dpi_factor", new=AsyncMock(return_value=(1.0, 220))),
        patch("services.adb_service.capture_external_screenshot", new=AsyncMock(side_effect=fake_cap)),
        patch("services.map_ocr_engine.probe_map_gutter_bounds_fast", side_effect=fake_probe),
        patch("services.dag_catalog_service.get_scope_config", side_effect=lambda st, sid: (
            {"duplicate_mad_threshold": 2.2, "dismiss_mini_modals": False, "settle_delay_ms": 0}
            if sid == "frame_acquire"
            else {}
        )),
    ):
        res = asyncio.run(pdcs.run_decoupled_part_capture_group(serial="mock-device", project_id=pid, max_pages=10))

    assert res["status"] == "success", res
    assert res["pre_ocr_gate_passed"] is True
    assert res["duplicates_skipped"] == 0
    assert res["stop_reason"] == "target_total_lines_eof_reached"
    assert res["total_frames"] == 4


def test_identical_repeated_block_hash_collision_advances_via_gutter(isolated_env):
    """
    Even if two pages have IDENTICAL pixels (viewport_hash collides AND body_mad == 0.0,
    e.g. identical repeated fixture blocks), verifying gutter line progression clears the
    false duplicate candidate and captures through to EOF.
    """
    proj = db.create_project("RepeatedBlockPart", target_total_lines=45)
    pid = proj["id"]
    db.activate_project(pid)

    same_png = _make_sparse_json_png(0)
    probe_seq = iter([
        {"ok": True, "top_line": 1, "safe_bottom_line": 23, "bottom_line": 23, "visible_visual_rows": 23, "gutter_map": [(308.0 + i * 27, 1 + i) for i in range(23)]},
        {"ok": True, "top_line": 23, "safe_bottom_line": 45, "bottom_line": 45, "visible_visual_rows": 23, "gutter_map": [(308.0 + i * 27, 23 + i) for i in range(23)]},
    ])

    with (
        patch("services.adb_service.get_active_adb_serial", new=AsyncMock(return_value="mock-device")),
        patch("services.adb_service.detect_external_display_id", new=AsyncMock(return_value=0)),
        patch("services.adb_service.fetch_current_display_dpi_factor", new=AsyncMock(return_value=(1.0, 220))),
        patch("services.adb_service.capture_external_screenshot", new=AsyncMock(return_value=same_png)),
        patch("services.map_ocr_engine.probe_map_gutter_bounds_fast", side_effect=lambda *a, **kw: next(probe_seq)),
        # Force viewport_changed=True so the test exercises the duplicate-hash guard directly
        patch("ocr_engine.editor_viewport_changed", return_value=(True, {"changed": True, "diff_px": 0, "changed_rows": 0})),
    ):
        res = asyncio.run(pdcs.run_decoupled_part_capture_group(serial="mock-device", project_id=pid, max_pages=10))

    assert res["status"] == "success", res
    assert res["pre_ocr_gate_passed"] is True
    assert res["duplicates_skipped"] == 0
    assert res["total_frames"] == 2
    assert any("Cleared false duplicate candidate" in a for a in res.get("actions") or [])


def test_mid_part_duplicate_stall_triggers_inline_recovery_to_eof(isolated_env):
    """
    When a genuine mid-file duplicate freeze occurs well before `target_total_lines`
    (e.g. Ln 45 / 70 on a live serial), G3 runs `_recover_mid_part_position` inline
    instead of breaking immediately and failing the Target Line Gate.
    """
    proj = db.create_project("InlineRecoveryPart", target_total_lines=70)
    pid = proj["id"]
    db.activate_project(pid)

    p1 = _make_sparse_json_png(1)
    p2 = _make_sparse_json_png(2)
    p3 = _make_sparse_json_png(3)
    p4 = _make_sparse_json_png(4)

    # Sequence:
    #   step 1: p1 (1..23)
    #   step 2: p2 (23..46)
    #   step 3: p2 again (dup #1, same gutter 23..46)
    #   step 4: p2 again (dup #2 -> triggers inline recovery -> navigates to 46 -> returns p3)
    #   step 5: p4 (46..70 -> EOF!)
    cap_queue = [p1, p2, p2, p2, p2, p4]
    cap_idx = {"i": 0}

    async def fake_cap(*args, **kwargs):
        idx = min(cap_idx["i"], len(cap_queue) - 1)
        cap_idx["i"] += 1
        return cap_queue[idx]

    probe_queue = [
        {"ok": True, "top_line": 1, "safe_bottom_line": 23, "bottom_line": 23, "visible_visual_rows": 23, "gutter_map": [(308.0 + i * 27, 1 + i) for i in range(23)]},
        {"ok": True, "top_line": 23, "safe_bottom_line": 46, "bottom_line": 46, "visible_visual_rows": 23, "gutter_map": [(308.0 + i * 27, 23 + i) for i in range(24)]},
        # dup #1 probe -> still 23..46
        {"ok": True, "top_line": 23, "safe_bottom_line": 46, "bottom_line": 46, "visible_visual_rows": 23, "gutter_map": [(308.0 + i * 27, 23 + i) for i in range(24)]},
        # dup #2 probe -> still 23..46
        {"ok": True, "top_line": 23, "safe_bottom_line": 46, "bottom_line": 46, "visible_visual_rows": 23, "gutter_map": [(308.0 + i * 27, 23 + i) for i in range(24)]},
        # recovery probe inside _recover_mid_part_position -> realigned to 46..68
        {"ok": True, "top_line": 46, "safe_bottom_line": 68, "bottom_line": 68, "visible_visual_rows": 23, "caret_zone": "top", "gutter_map": [(308.0 + i * 27, 46 + i) for i in range(23)]},
        # step 5 -> 46..70 EOF!
        {"ok": True, "top_line": 46, "safe_bottom_line": 70, "bottom_line": 70, "visible_visual_rows": 23, "gutter_map": [(308.0 + i * 27, 46 + i) for i in range(25)]},
    ]
    probe_idx = {"i": 0}

    def fake_probe(*args, **kwargs):
        idx = min(probe_idx["i"], len(probe_queue) - 1)
        probe_idx["i"] += 1
        return probe_queue[idx]

    nav_mock = AsyncMock(return_value={"status": "success", "snapshot_bytes": p3, "actual_top": 46, "actual_bottom": 68})

    with (
        patch("services.adb_service.get_active_adb_serial", new=AsyncMock(return_value="39101TESTLIVE")),
        patch("services.adb_service.detect_external_display_id", new=AsyncMock(return_value=11)),
        patch("services.adb_service.fetch_current_display_dpi_factor", new=AsyncMock(return_value=(1.0, 220))),
        patch("services.adb_service.run_adb_shell", new=AsyncMock(return_value="")),
        patch("services.adb_service.dismiss_keyboard", new=AsyncMock(return_value=None)),
        patch("services.adb_service.dispatch_accelerated_viewport_step", new=AsyncMock(return_value={})),
        patch("services.adb_service.capture_external_screenshot", new=AsyncMock(side_effect=fake_cap)),
        patch("services.adb_service.resolve_and_dismiss_mini_modals", new=AsyncMock(return_value={"detected": False})),
        patch("services.adb_service._detect_floating_teams_window_cv", return_value=None),
        patch("services.adb_service.detect_teams_auth_or_fingerprint_screen_cv", return_value={"detected": False}),
        patch("services.adb_service.navigate_to_target_top_line", new=nav_mock),
        patch("ocr_engine.detect_editor_outer_focus_ring_cv", return_value={"detected": False}),
        patch("services.map_ocr_engine.probe_map_gutter_bounds_fast", side_effect=fake_probe),
        # Allow settling pass on dup frames so the duplicate guard triggers deterministically
        patch("ocr_engine.editor_viewport_changed", return_value=(True, {"changed": True, "diff_px": 0, "changed_rows": 0})),
        patch("services.part_decoupled_capture_service.asyncio.sleep", new=AsyncMock(return_value=None)),
    ):
        res = asyncio.run(
            pdcs.run_decoupled_part_capture_group(
                serial="39101TESTLIVE",
                project_id=pid,
                max_pages=12,
                config_overrides={"max_auto_heal_resume_cycles": 3},
            )
        )

    assert nav_mock.await_count >= 1
    assert res["status"] == "success", res
    assert res["pre_ocr_gate_passed"] is True
    assert res["stop_reason"] == "target_total_lines_eof_reached"
    assert any("G3 Inline Recovery" in a for a in res.get("actions") or [])


def test_zero_gutter_dark_wrap_never_saved_as_line_1_to_25(isolated_env):
    """
    Root Cause #4:
      - `probe_map_gutter_bounds_fast` on a dark-mode 0-gutter wrapped continuation returns
        `top_line=0, is_zero_gutter_dark_editor=True` (NEVER fabricated `1..25`).
      - `evaluate_gutter_continuity` flags any bogus `cur_top=1..25` at `frontier_line=16734`
        as `frontier_regressed=True, needs_wrap_check=True`.
      - `analyze_word_wrap_frame(..., frontier_regressed=True)` refuses the fast-path skip
        and assigns `effective_top_line=16734, effective_bottom_line=16734, is_wrapped_continuation=True`.
    """
    wrap_png = _make_dark_zero_gutter_wrap_png(seed_val=42)
    wrap_img = cv2.imdecode(np.frombuffer(wrap_png, np.uint8), cv2.IMREAD_COLOR)

    # 1. Probe must NOT fabricate 1..25 on dark 0-gutter image
    pr = probe_map_gutter_bounds_fast(wrap_png, 0, "", "test_wrap", 805)
    assert pr["top_line"] == 0
    assert pr["bottom_line"] == 0
    assert pr.get("is_zero_gutter_dark_editor") is True

    # 2. Even if an upstream probe returned a regressed 1..25 at frontier 16734, guard catches it
    ev = evaluate_gutter_continuity(
        cur_top=1,
        cur_safe_bot=25,
        cur_bot=25,
        frontier_line=16734,
        enforce_monotonic_frontier=True,
        has_existing_frames=True,
    )
    assert ev["frontier_regressed"] is True
    assert ev["needs_wrap_check"] is True
    assert ev["aligned"] is False

    # 3. Word-wrap analyzer MUST NOT fast-path skip when `frontier_regressed=True`
    wr = analyze_word_wrap_frame(
        wrap_img,
        gutter_top=1,
        gutter_bottom=25,
        prev_char_track_mode=False,
        prev_tracked_line=0,
        frontier_line=16734,
        frontier_regressed=True,
    )
    assert wr["is_wrapped_continuation"] is True
    assert wr["character_tracking_mode"] is True
    assert wr["character_tracking_line"] == 16734
    assert wr["effective_top_line"] == 16734
    assert wr["effective_bottom_line"] == 16734


def test_decoupled_worker_auto_heals_and_resumes_blocked_target_gate_to_bundle_ocr(isolated_env):
    """
    Root Cause #2: In `run_decoupled_continuous_part_worker` (All-Parts Mode A), when G3
    exits mid-part with `G3 Target Line Gate BLOCKED` (e.g. Ln 79 / 100), the worker
    automatically heals, aligns to frontier, resumes G3 to EOF, and proceeds directly into
    Stage B (`run_bundle_all_parts_ocr_and_stitch`) to complete the bundle `.md` output.
    Also verifies that `teams_pin_lockout_protected` halts immediately without retrying.
    """
    bid = "bundle_auto_resume_test"
    p1 = db.create_project("TestBundle_part1", target_total_lines=50, bundle_id=bid, part_number=1, total_parts=2)
    p2 = db.create_project("TestBundle_part2", target_total_lines=100, bundle_id=bid, part_number=2, total_parts=2)
    # Part 1 already capture-complete (1..50)
    db.save_frame(
        project_id=p1["id"], frame_id="p1_f1", filename="p1_f1.png",
        top_line=1, bottom_line=50, page_index=1, file_size=2048, status="captured",
    )
    db.activate_project(p2["id"])
    state.multipart_bundle_state.update({
        "is_multipart": True,
        "bundle_id": bid,
        "total_parts": 2,
        "auto_chain_enabled": True,
        "predetermined_parts": [
            {"part_number": 1, "file_name": "TestBundle_part1.md"},
            {"part_number": 2, "file_name": "TestBundle_part2.md"},
        ],
    })

    g3_calls = {"count": 0}

    async def fake_g3(*args, **kwargs):
        g3_calls["count"] += 1
        pid_arg = kwargs.get("project_id") or p2["id"]
        if g3_calls["count"] == 1:
            # First run halts at 79% (mirroring the exact user-reported diagnosis!)
            db.save_frame(
                project_id=pid_arg, frame_id="p2_f1", filename="p2_f1.png",
                top_line=1, bottom_line=79, page_index=1, file_size=2048, status="captured",
            )
            return {
                "status": "error",
                "group": "part_capture_alignment",
                "project_id": pid_arg,
                "pre_ocr_gate_passed": False,
                "stop_reason": "consecutive_duplicate_viewport",
                "target_assurance": {"max_frame_bottom": 79, "effective_target_lines": 100, "frame_coverage_assured": False},
                "error": "G3 Target Line Gate BLOCKED ⛔ (captured up to Ln 79 < target 100)",
            }
        # Second run (auto-resumed!) completes 79..100 cleanly
        db.save_frame(
            project_id=pid_arg, frame_id="p2_f2", filename="p2_f2.png",
            top_line=79, bottom_line=100, page_index=2, file_size=2048, status="captured",
        )
        return {
            "status": "success",
            "group": "part_capture_alignment",
            "project_id": pid_arg,
            "pre_ocr_gate_passed": True,
            "stop_reason": "target_total_lines_eof_reached",
            "target_assurance": {"max_frame_bottom": 100, "effective_target_lines": 100, "frame_coverage_assured": True},
        }

    align_mock = AsyncMock(return_value={"status": "aligned"})
    bundle_ocr_mock = AsyncMock(return_value={
        "status": "success",
        "all_targets_assured": True,
        "detected_file_types": ["typescript", "json"],
        "message": "All 2 parts OCR scanned and stitched.",
    })

    with (
        patch.object(dag_helpers, "get_active_adb_serial", new=AsyncMock(return_value="mock-device")),
        patch.object(dag_helpers, "detect_external_display_id", new=AsyncMock(return_value=0)),
        patch.object(dag_helpers, "execute_dag_group_capture_alignment", new=AsyncMock(side_effect=fake_g3)),
        patch.object(dag_helpers, "execute_dag_group_initialize", new=AsyncMock(return_value={"status": "success"})),
        patch.object(dag_helpers, "align_viewport_for_auto_resume", new=align_mock),
        patch("services.part_decoupled_capture_service.run_bundle_all_parts_ocr_and_stitch", new=bundle_ocr_mock),
    ):
        out = asyncio.run(
            dag_helpers.run_decoupled_continuous_part_worker(
                serial="mock-device",
                project_id=p2["id"],
                payload={"capture_all_parts_before_ocr": True, "skip_analyzer": True, "max_auto_heal_resume_cycles": 3},
            )
        )

    assert g3_calls["count"] == 2
    assert align_mock.await_count >= 1
    assert bundle_ocr_mock.await_count == 1
    assert out["status"] == "success"
    assert out["all_targets_assured"] is True
    assert state.orchestration_state.get("manual_attention_required") is False

    # Now verify lockout_protected NEVER retries!
    p3 = db.create_project("LockoutPart", target_total_lines=100)
    db.activate_project(p3["id"])
    state.multipart_bundle_state.clear()
    lock_calls = {"count": 0}

    async def fake_g3_lockout(*args, **kwargs):
        lock_calls["count"] += 1
        return {
            "status": "error",
            "group": "part_capture_alignment",
            "project_id": p3["id"],
            "lockout_protected": True,
            "stop_reason": "teams_pin_lockout_protected",
            "error": "Teams PIN 2992 lockout guard halted G3 capture",
        }

    with (
        patch.object(dag_helpers, "get_active_adb_serial", new=AsyncMock(return_value="mock-device")),
        patch.object(dag_helpers, "detect_external_display_id", new=AsyncMock(return_value=0)),
        patch.object(dag_helpers, "execute_dag_group_capture_alignment", new=AsyncMock(side_effect=fake_g3_lockout)),
    ):
        lock_out = asyncio.run(
            dag_helpers.run_decoupled_continuous_part_worker(
                serial="mock-device",
                project_id=p3["id"],
                payload={"capture_all_parts_before_ocr": False, "max_auto_heal_resume_cycles": 3},
            )
        )

    assert lock_calls["count"] == 1
    assert lock_out.get("lockout_protected") is True
    assert state.orchestration_state.get("manual_attention_required") is True


def test_real_captured_frames_offline_pill_and_0gutter_wrap():
    """
    Direct verification on the actual captured production PNGs from DIXUI_impact_part6
    (skips cleanly if those local captures are not present on disk).
    """
    real_frames_dir = SERVER_DIR / "storage" / "frames"
    p_off = next(real_frames_dir.glob("frame_15968_15989_*.png"), None)
    p_prewrap = next(real_frames_dir.glob("frame_16718_16736_*.png"), None)
    p_wrap = next(real_frames_dir.glob("frame_00001_00025_20261219_0825*.png"), None)
    if not (p_off and p_prewrap and p_wrap):
        pytest.skip("Local DIXUI_impact_part6 diagnostic frames not present")

    # 1. Offline pill must be detected and masked so lines 15990 & 15991 are preserved (0 false wrap rows),
    #    while `safe_bottom_line` / `last_visible_gutter_line` strictly stops at 15989 ABOVE the Offline pill!
    pr_off = probe_map_gutter_bounds_fast(str(p_off), 0, "", p_off.stem, 768)
    assert pr_off["has_offline_icon"] is True
    assert pr_off["top_line"] == 15968
    assert pr_off["safe_bottom_line"] == 15989
    assert pr_off["last_visible_gutter_line"] == 15989
    assert pr_off["bottom_line"] == 15991
    assert pr_off["next_top_visual_row_idx"] == 22
    assert pr_off["wrapped_rows_count"] == 0

    # 2. Pre-wrap minified JSON must stop at Ln 16734 with bottom_wrapped_extra_rows >= 5 (no phantom 16735/16736)
    pr_pw = probe_map_gutter_bounds_fast(str(p_prewrap), 0, "", p_prewrap.stem, 804)
    assert pr_pw["top_line"] == 16718
    assert pr_pw["bottom_line"] == 16734
    assert pr_pw["bottom_wrapped_extra_rows"] >= 5

    # 3. 0-gutter dark continuation must return top_line=0 & wrap as Ln 16734 (never 1..25!)
    pr_w = probe_map_gutter_bounds_fast(str(p_wrap), 0, "", p_wrap.stem, 805)
    assert pr_w["top_line"] == 0
    assert pr_w.get("is_zero_gutter_dark_editor") is True
    im_w = cv2.imread(str(p_wrap))
    wr_w = analyze_word_wrap_frame(
        im_w,
        gutter_top=0,
        gutter_bottom=0,
        prev_char_track_mode=True,
        prev_tracked_line=16734,
        frontier_line=16734,
    )
    assert wr_w["is_wrapped_continuation"] is True
    assert wr_w["effective_top_line"] == 16734
    assert wr_w["effective_bottom_line"] == 16734
