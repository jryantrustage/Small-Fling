"""
Regression tests for:
  1. Offline-icon-aware `safe_bottom_line` (`last_visible_gutter_line`) & exact `next_top_visual_row_idx`
  2. Closed-loop `PagingDistanceCalibrator` (exact `prev_safe_bottom + 1`, no blind 45-arrow overshoot, immediate bias cut)
  3. Hard 0-gap capture invariant in G3 (refuses to save/advance on unclosed gaps, no fabricated live bounds,
     credits only `safe_bottom_line` on non-EOF pages)
  4. Word-wrap `bottom_text_anchor + 1` verification & Up-Arrow overshoot rollback
  5. Hard Pre-OCR Capture-Complete & 0-Gap Gate inside G4, Bundle G4, and `BatchFramesOcrNode`
  6. Legacy capture-loop entrypoints dispatching decoupled burst capture instead of coupled per-page OCR
"""

from __future__ import annotations

import asyncio
import sys
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import AsyncMock, patch

import cv2
import numpy as np
import pytest

SERVER_DIR = Path(__file__).resolve().parents[1]
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

import db
import ocr_engine
from dag_nodes.base import DagBlackboard
from dag_nodes.batch_frames_ocr_node import BatchFramesOcrNode
from dag_nodes.part_gutter_align_node import (
    PagingDistanceCalibrator,
    compute_visual_rows_to_target,
    evaluate_gutter_continuity,
)
from routers import dag_helpers, orchestration
from services import dag_catalog_service, part_decoupled_capture_service as pdcs, state


def _make_distinct_dark_png(seed: int) -> bytes:
    img = np.full((1024, 1280, 3), 31, dtype=np.uint8)
    # Draw distinct dark-editor rows so editor_viewport_changed & MAD see real movement
    for row in range(22):
        y = 305 + row * 27
        x0 = 160 + ((seed * 37 + row * 19) % 240)
        x1 = min(1160, x0 + 380 + ((seed * 53 + row * 11) % 220))
        cv2.rectangle(img, (x0, y), (x1, y + 10), (195, 195, 195), -1)
    ok, buf = cv2.imencode(".png", img)
    assert ok
    return buf.tobytes()


@pytest.fixture()
def isolated_db_env(tmp_path, monkeypatch):
    test_db = tmp_path / "test_zero_gap_cal.db"
    frames_dir = tmp_path / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    db.close_all_connections()
    monkeypatch.setattr(db, "DB_PATH", test_db)
    monkeypatch.setattr(state, "FRAMES_DIR", frames_dir)
    db.init_db()
    state.captured_frames.clear()
    state.document_lines.clear()
    state.orchestration_state["offline_overlay_detected"] = False
    state.orchestration_state["character_tracking_mode"] = False
    state.orchestration_state["character_tracking_line"] = 0
    state.capture_loop_running = True
    state.refresh_dag_state_from_catalog()
    yield tmp_path
    state.captured_frames.clear()
    state.document_lines.clear()
    db.close_all_connections()


def test_compute_visual_rows_and_calibrator_exact_prev_safe_bottom_plus_one():
    # Probe where line 21 is `safe_bottom_line` (above offline icon) and wraps 2 extra rows,
    # so `safe_bottom_line + 1` (line 22) starts at exact visual row index 22.
    probe = {
        "top_line": 1,
        "safe_bottom_line": 21,
        "last_visible_gutter_line": 21,
        "bottom_line": 23,
        "visible_visual_rows": 24,
        "next_top_visual_row_idx": 22,
        "gutter_map": [(308.0 + i * 27.0, 1 + i) for i in range(21)],
        "pitch_y": 27.0,
        "top_row_y": 308.0,
        "caret_row_idx": None,
        "caret_zone": "top",
    }
    assert compute_visual_rows_to_target(probe, 22) == 22

    # Evaluate gutter continuity defaults to target_overlap_lines=0 -> exact `safe_bottom_line + 1`!
    ev = evaluate_gutter_continuity(cur_top=1, cur_safe_bot=21, cur_bot=23, frontier_line=0)
    assert ev["next_target_top"] == 22

    cal = PagingDistanceCalibrator(initial_viewport_rows=24)

    # When `caret_row_idx` is None and `caret_pos="top"`, calibrator MUST NOT blindly add 23 extra arrows (=45)!
    arrows_p1, plan_p1 = cal.plan_arrows(probe, 22, caret_pos="top")
    assert arrows_p1 == 22
    assert plan_p1["traverse_down"] == 0

    # Overshoot by +4 lines (expected 22, landed 26) -> IMMEDIATELY cuts `step_bias` by -4!
    obs_ov = cal.observe_flip(expected_top=22, actual_top=26, arrows_sent=22, prev_top=1, cur_probe=probe)
    assert obs_ov["error_lines"] == 4
    assert cal.step_bias == -4
    assert cal.overshoot_count == 1

    # Next flip automatically incorporates `-4` bias (22 - 4 = 18) so it cannot overshoot again!
    arrows_p2, _ = cal.plan_arrows(probe, 22, caret_pos="bottom")
    assert arrows_p2 == 18

    # Exact landing increments `exact_hits` and preserves bias
    obs_ex = cal.observe_flip(expected_top=22, actual_top=22, arrows_sent=18, prev_top=1, cur_probe=probe)
    assert obs_ex["error_lines"] == 0
    assert cal.exact_hits == 1
    assert cal.step_bias == -4

    # Two consecutive undershoots by -4 gently nudge bias upward (+1) without oscillating wildly
    cal.observe_flip(expected_top=44, actual_top=40, arrows_sent=18, prev_top=22, cur_probe=probe)
    assert cal.step_bias == -4  # waited for 2nd consecutive undershoot after an earlier overshoot
    cal.observe_flip(expected_top=64, actual_top=60, arrows_sent=18, prev_top=40, cur_probe=probe)
    assert cal.step_bias == -3


def test_g3_credits_only_safe_bottom_above_offline_icon_and_places_plus_one_at_top(isolated_db_env):
    proj = db.create_project("OfflineSafeBottomPart", description="Part 1 of 1", target_total_lines=60)
    pid = proj["id"]
    db.activate_project(pid)
    state.latest_telemetry["target_total_lines"] = 60

    png_seq = [_make_distinct_dark_png(1), _make_distinct_dark_png(2), _make_distinct_dark_png(3)]
    # Each non-EOF page has 2 lines occluded by the offline icon (`bottom_line` = `safe_bottom_line` + 2):
    #   Page 1: L1..L24 raw, safe_bottom=22 (23 & 24 behind offline icon) -> next page must place 23 at row 0!
    #   Page 2: L23..L46 raw, safe_bottom=44 (45 & 46 behind offline icon) -> next page must place 45 at row 0!
    #   Page 3 (EOF): L45..L60 raw -> at EOF full 60 is credited!
    probe_seq = [
        {
            "ok": True, "top_line": 1, "safe_bottom_line": 22, "last_visible_gutter_line": 22,
            "bottom_line": 24, "visible_visual_rows": 24, "next_top_visual_row_idx": 22,
            "has_offline_icon": True, "caret_row_idx": 22, "caret_zone": "bottom",
            "gutter_map": [(308.0 + i * 27.0, 1 + i) for i in range(24)], "pitch_y": 27.0, "top_row_y": 308.0,
        },
        {
            "ok": True, "top_line": 23, "safe_bottom_line": 44, "last_visible_gutter_line": 44,
            "bottom_line": 46, "visible_visual_rows": 24, "next_top_visual_row_idx": 22,
            "has_offline_icon": True, "caret_row_idx": 22, "caret_zone": "bottom",
            "gutter_map": [(308.0 + i * 27.0, 23 + i) for i in range(24)], "pitch_y": 27.0, "top_row_y": 308.0,
        },
        {
            "ok": True, "top_line": 45, "safe_bottom_line": 58, "last_visible_gutter_line": 58,
            "bottom_line": 60, "visible_visual_rows": 16, "next_top_visual_row_idx": 14,
            "has_offline_icon": True, "caret_row_idx": 14, "caret_zone": "bottom",
            "gutter_map": [(308.0 + i * 27.0, 45 + i) for i in range(16)], "pitch_y": 27.0, "top_row_y": 308.0,
        },
    ]
    cap_i = {"n": 0}
    pr_i = {"n": 0}
    arrows_sent = []

    async def fake_cap(*a, **kw):
        idx = min(cap_i["n"], len(png_seq) - 1)
        cap_i["n"] += 1
        return png_seq[idx]

    def fake_probe(*a, **kw):
        idx = min(pr_i["n"], len(probe_seq) - 1)
        pr_i["n"] += 1
        return dict(probe_seq[idx])

    async def fake_dispatch(delta_lines, **kw):
        arrows_sent.append(int(delta_lines))
        return {"ok": True}

    with ExitStack() as stack:
        stack.enter_context(patch("services.adb_service.get_active_adb_serial", new=AsyncMock(return_value="pixel8_live_serial")))
        stack.enter_context(patch("services.adb_service.detect_external_display_id", new=AsyncMock(return_value=2)))
        stack.enter_context(patch("services.adb_service.fetch_current_display_dpi_factor", new=AsyncMock(return_value=(1.0, 220))))
        stack.enter_context(patch("services.adb_service.run_adb_shell", new=AsyncMock(return_value="")))
        stack.enter_context(patch("services.adb_service.capture_external_screenshot", new=fake_cap))
        stack.enter_context(patch("services.adb_service.resolve_and_dismiss_mini_modals", new=AsyncMock(return_value={"detected": False})))
        stack.enter_context(patch("services.adb_service._detect_floating_teams_window_cv", return_value=None))
        stack.enter_context(patch("services.adb_service.detect_teams_auth_or_fingerprint_screen_cv", return_value={"detected": False}))
        stack.enter_context(patch("services.adb_service.dispatch_accelerated_viewport_step", new=fake_dispatch))
        stack.enter_context(patch("services.ui_automator_service.ensure_target_part_file_open_for_capture", new=AsyncMock(return_value={"ok": True, "switched": False})))
        stack.enter_context(patch("alignment_engine.detect_teams_markdown_alignment", return_value={"file_name": "OfflineSafeBottomPart.md", "is_map_file": False}))
        stack.enter_context(patch("services.map_ocr_engine.probe_map_gutter_bounds_fast", side_effect=fake_probe))
        stack.enter_context(patch("asyncio.sleep", new=AsyncMock()))

        res = asyncio.run(pdcs.run_decoupled_part_capture_group(serial="pixel8_live_serial", project_id=pid, display_id=2))

    assert res["status"] == "success", res
    assert res["pre_ocr_gate_passed"] is True
    assert res["paging_calibration"]["exact_hits"] == 2
    assert arrows_sent == [22, 22]

    saved = db.get_frames(pid)
    assert [(f["top_line"], f["bottom_line"]) for f in saved] == [(1, 22), (23, 44), (45, 60)]


def test_g3_refuses_to_save_or_advance_on_unclosed_overshoot_gap(isolated_db_env):
    proj = db.create_project("UnclosedGapPart", description="Part 1 of 1", target_total_lines=80)
    pid = proj["id"]
    db.activate_project(pid)
    state.latest_telemetry["target_total_lines"] = 80

    png_seq = [_make_distinct_dark_png(10 + i) for i in range(6)]
    # Page 1: L1..L22 -> Page 2 overshoots to L28..L50 (gap L23..L27), and rollback stays stuck at L28..L50!
    probe_seq = [
        {"ok": True, "top_line": 1, "safe_bottom_line": 22, "bottom_line": 22, "visible_visual_rows": 22, "next_top_visual_row_idx": 22, "caret_zone": "bottom", "gutter_map": [(308.0, 1), (875.0, 22)], "pitch_y": 27.0, "top_row_y": 308.0},
        {"ok": True, "top_line": 28, "safe_bottom_line": 50, "bottom_line": 50, "visible_visual_rows": 22, "caret_zone": "bottom", "gutter_map": [(308.0, 28), (875.0, 50)], "pitch_y": 27.0, "top_row_y": 308.0},
    ]
    cap_i = {"n": 0}
    pr_i = {"n": 0}

    async def fake_cap(*a, **kw):
        idx = min(cap_i["n"], len(png_seq) - 1)
        cap_i["n"] += 1
        return png_seq[idx]

    def fake_probe(*a, **kw):
        idx = min(pr_i["n"], len(probe_seq) - 1)
        pr_i["n"] += 1
        return dict(probe_seq[idx])

    with ExitStack() as stack:
        stack.enter_context(patch("services.adb_service.get_active_adb_serial", new=AsyncMock(return_value="pixel8_live_serial")))
        stack.enter_context(patch("services.adb_service.detect_external_display_id", new=AsyncMock(return_value=2)))
        stack.enter_context(patch("services.adb_service.fetch_current_display_dpi_factor", new=AsyncMock(return_value=(1.0, 220))))
        stack.enter_context(patch("services.adb_service.run_adb_shell", new=AsyncMock(return_value="")))
        stack.enter_context(patch("services.adb_service.capture_external_screenshot", new=fake_cap))
        stack.enter_context(patch("services.adb_service.resolve_and_dismiss_mini_modals", new=AsyncMock(return_value={"detected": False})))
        stack.enter_context(patch("services.adb_service._detect_floating_teams_window_cv", return_value=None))
        stack.enter_context(patch("services.adb_service.detect_teams_auth_or_fingerprint_screen_cv", return_value={"detected": False}))
        stack.enter_context(patch("services.adb_service.dispatch_accelerated_viewport_step", new=AsyncMock(return_value={"ok": True})))
        stack.enter_context(patch("services.adb_service.navigate_to_target_top_line", new=AsyncMock(return_value={"status": "failed", "reached": False, "actual_top": 28, "actual_bottom": 50, "snapshot_bytes": png_seq[2]})))
        stack.enter_context(patch("services.ui_automator_service.ensure_target_part_file_open_for_capture", new=AsyncMock(return_value={"ok": True, "switched": False})))
        stack.enter_context(patch("alignment_engine.detect_teams_markdown_alignment", return_value={"file_name": "UnclosedGapPart.md", "is_map_file": False}))
        stack.enter_context(patch("services.map_ocr_engine.probe_map_gutter_bounds_fast", side_effect=fake_probe))
        stack.enter_context(patch("services.dag_catalog_service.get_scope_config", side_effect=lambda st, sid: (
            {"max_reposition_attempts": 2, "target_overlap_lines": 0}
            if sid == "part_gutter_align"
            else ({"surgical_gap_fill_enabled": False, "require_zero_gaps_before_ocr": True} if sid == "verification_trigger" else {})
        )))
        stack.enter_context(patch("asyncio.sleep", new=AsyncMock()))

        res = asyncio.run(pdcs.run_decoupled_part_capture_group(serial="pixel8_live_serial", project_id=pid, display_id=2))

    assert res["status"] == "error"
    assert res["pre_ocr_gate_passed"] is False
    assert res["stop_reason"] == "unclosed_capture_gap_L23_to_L27"
    # Critical invariant: the gapped L28..L50 frame MUST NOT have been saved!
    saved = db.get_frames(pid)
    assert len(saved) == 1
    assert (saved[0]["top_line"], saved[0]["bottom_line"]) == (1, 22)


def test_g3_never_fabricates_line_numbers_on_live_unreadable_probe(isolated_db_env):
    proj = db.create_project("UnreadableProbePart", description="Part 1 of 1", target_total_lines=50)
    pid = proj["id"]
    db.activate_project(pid)
    state.latest_telemetry["target_total_lines"] = 50

    png_seq = [_make_distinct_dark_png(21), _make_distinct_dark_png(22)]
    probe_seq = [
        {"ok": True, "top_line": 1, "safe_bottom_line": 22, "bottom_line": 22, "visible_visual_rows": 22, "next_top_visual_row_idx": 22, "caret_zone": "bottom", "gutter_map": [(308.0, 1), (875.0, 22)], "pitch_y": 27.0, "top_row_y": 308.0},
        {"ok": False, "top_line": 0, "safe_bottom_line": 0, "bottom_line": 0, "visible_visual_rows": 22, "is_zero_gutter_dark_editor": False, "gutter_map": []},
    ]
    cap_i = {"n": 0}
    pr_i = {"n": 0}

    async def fake_cap(*a, **kw):
        idx = min(cap_i["n"], len(png_seq) - 1)
        cap_i["n"] += 1
        return png_seq[idx]

    def fake_probe(*a, **kw):
        idx = min(pr_i["n"], len(probe_seq) - 1)
        pr_i["n"] += 1
        return dict(probe_seq[idx])

    with ExitStack() as stack:
        stack.enter_context(patch("services.adb_service.get_active_adb_serial", new=AsyncMock(return_value="pixel8_live_serial")))
        stack.enter_context(patch("services.adb_service.detect_external_display_id", new=AsyncMock(return_value=2)))
        stack.enter_context(patch("services.adb_service.fetch_current_display_dpi_factor", new=AsyncMock(return_value=(1.0, 220))))
        stack.enter_context(patch("services.adb_service.run_adb_shell", new=AsyncMock(return_value="")))
        stack.enter_context(patch("services.adb_service.capture_external_screenshot", new=fake_cap))
        stack.enter_context(patch("services.adb_service.resolve_and_dismiss_mini_modals", new=AsyncMock(return_value={"detected": False})))
        stack.enter_context(patch("services.adb_service._detect_floating_teams_window_cv", return_value=None))
        stack.enter_context(patch("services.adb_service.detect_teams_auth_or_fingerprint_screen_cv", return_value={"detected": False}))
        stack.enter_context(patch("services.adb_service.dispatch_accelerated_viewport_step", new=AsyncMock(return_value={"ok": True})))
        stack.enter_context(patch("services.ui_automator_service.ensure_target_part_file_open_for_capture", new=AsyncMock(return_value={"ok": True, "switched": False})))
        stack.enter_context(patch("alignment_engine.detect_teams_markdown_alignment", return_value={"file_name": "UnreadableProbePart.md", "is_map_file": False}))
        stack.enter_context(patch("services.map_ocr_engine.probe_map_gutter_bounds_fast", side_effect=fake_probe))
        stack.enter_context(patch("services.dag_catalog_service.get_scope_config", side_effect=lambda st, sid: (
            {"enable_word_wrap_tracking": False}
            if sid == "part_wrap_align"
            else ({"surgical_gap_fill_enabled": False} if sid == "verification_trigger" else {})
        )))
        stack.enter_context(patch("asyncio.sleep", new=AsyncMock()))

        res = asyncio.run(
            pdcs.run_decoupled_part_capture_group(
                serial="pixel8_live_serial",
                project_id=pid,
                display_id=2,
                config_overrides={"max_auto_heal_resume_cycles": 0},
            )
        )

    assert res["status"] == "error"
    assert res["pre_ocr_gate_passed"] is False
    assert res["stop_reason"] == "gutter_probe_unreadable"
    saved = db.get_frames(pid)
    assert len(saved) == 1  # No fabricated L23..L44 frame!


def test_g3_word_wrap_verifies_bottom_text_plus_one_and_rolls_back_overshoot(isolated_db_env):
    proj = db.create_project("WrapAnchorRollbackPart", description="Part 1 of 1", target_total_lines=30)
    pid = proj["id"]
    db.activate_project(pid)
    state.latest_telemetry["target_total_lines"] = 30

    # Page 1: guttered L1..L20 where L20 wraps past bottom
    # Page 2: 0-gutter wrapped continuation of L20 (initially overshoots `bottom_text+1` -> k=-3 -> rolls back -> k=0!)
    # Page 3: gutter returns L21..L30 (EOF!)
    png_seq = [_make_distinct_dark_png(31 + i) for i in range(6)]
    probe_seq = [
        {"ok": True, "top_line": 1, "safe_bottom_line": 20, "bottom_line": 20, "bottom_wrapped_extra_rows": 4, "visible_visual_rows": 24, "is_zero_gutter_dark_editor": False, "caret_zone": "bottom", "gutter_map": [(308.0, 1), (820.0, 20)], "pitch_y": 27.0, "top_row_y": 308.0},
        {"ok": False, "top_line": 0, "safe_bottom_line": 0, "bottom_line": 0, "visible_visual_rows": 24, "is_zero_gutter_dark_editor": True, "gutter_map": []},
        {"ok": True, "top_line": 21, "safe_bottom_line": 30, "bottom_line": 30, "visible_visual_rows": 10, "is_zero_gutter_dark_editor": False, "caret_zone": "bottom", "gutter_map": [(308.0, 21), (550.0, 30)], "pitch_y": 27.0, "top_row_y": 308.0},
    ]
    cap_i = {"n": 0}
    pr_i = {"n": 0}
    arrows_sent = []
    loc_calls = {"n": 0}

    async def fake_cap(*a, **kw):
        idx = min(cap_i["n"], len(png_seq) - 1)
        cap_i["n"] += 1
        return png_seq[idx]

    def fake_probe(*a, **kw):
        idx = min(pr_i["n"], len(probe_seq) - 1)
        pr_i["n"] += 1
        return dict(probe_seq[idx])

    async def fake_dispatch(delta_lines, **kw):
        arrows_sent.append(int(delta_lines))
        return {"ok": True}

    def fake_wrap_state(img_bgr, dpi_factor=1.0, gutter=None):
        if pr_i["n"] == 1:
            return {
                "gutter_count": 20, "content_row_count": 24, "is_bottom_wrapped": True, "is_wrapped_page": False,
                "top_text_anchor": "line1_top", "bottom_text_anchor": "chunk_A_bottom_row21",
                "target_top_text_anchor": "chunk_A_next_row22", "bottom_anchor_window": ["", "", "", "chunk_A_bottom_row21", "chunk_A_next_row22", ""],
            }
        if pr_i["n"] == 2:
            return {
                "gutter_count": 0, "content_row_count": 22, "is_bottom_wrapped": False, "is_wrapped_page": True,
                "top_text_anchor": "chunk_A_next_row22", "bottom_text_anchor": "chunk_B_bottom",
                "target_top_text_anchor": "chunk_B_next", "bottom_anchor_window": ["", "", "", "chunk_B_bottom", "chunk_B_next", ""],
            }
        return {"gutter_count": 10, "content_row_count": 10, "is_bottom_wrapped": False, "is_wrapped_page": False, "top_text_anchor": "", "bottom_text_anchor": "", "target_top_text_anchor": "", "bottom_anchor_window": []}

    def fake_locate(img, bottom_anchor, target_top_anchor="", bottom_anchor_window=None, dpi_factor=1.0):
        loc_calls["n"] += 1
        if loc_calls["n"] == 1:
            # First check sees overshoot by 3 rows (`k = -3`)!
            return {"found": True, "target_top_row_idx": -3, "delta_arrows": -3, "confidence": 0.92, "visual_rows": [{"row_idx": i, "text": f"r{i}"} for i in range(6)]}
        # After Up-Arrow rollback, `bottom_text + 1` is cleanly placed at row 0!
        return {"found": True, "target_top_row_idx": 0, "delta_arrows": 0, "confidence": 0.96, "visual_rows": [{"row_idx": i, "text": f"r{i}"} for i in range(6)]}

    with ExitStack() as stack:
        stack.enter_context(patch("services.adb_service.get_active_adb_serial", new=AsyncMock(return_value="pixel8_live_serial")))
        stack.enter_context(patch("services.adb_service.detect_external_display_id", new=AsyncMock(return_value=2)))
        stack.enter_context(patch("services.adb_service.fetch_current_display_dpi_factor", new=AsyncMock(return_value=(1.0, 220))))
        stack.enter_context(patch("services.adb_service.run_adb_shell", new=AsyncMock(return_value="")))
        stack.enter_context(patch("services.adb_service.capture_external_screenshot", new=fake_cap))
        stack.enter_context(patch("services.adb_service.resolve_and_dismiss_mini_modals", new=AsyncMock(return_value={"detected": False})))
        stack.enter_context(patch("services.adb_service._detect_floating_teams_window_cv", return_value=None))
        stack.enter_context(patch("services.adb_service.detect_teams_auth_or_fingerprint_screen_cv", return_value={"detected": False}))
        stack.enter_context(patch("services.adb_service.dispatch_pagedown_wrap_step", new=AsyncMock(return_value={"ok": True})))
        stack.enter_context(patch("services.adb_service.dispatch_accelerated_viewport_step", new=fake_dispatch))
        stack.enter_context(patch("services.ui_automator_service.ensure_target_part_file_open_for_capture", new=AsyncMock(return_value={"ok": True, "switched": False})))
        stack.enter_context(patch("alignment_engine.detect_teams_markdown_alignment", return_value={"file_name": "WrapAnchorRollbackPart.md", "is_map_file": False}))
        stack.enter_context(patch("services.map_ocr_engine.probe_map_gutter_bounds_fast", side_effect=fake_probe))
        stack.enter_context(patch.object(ocr_engine, "detect_line_wrap_state", side_effect=fake_wrap_state))
        stack.enter_context(patch.object(ocr_engine, "locate_character_anchor_row", side_effect=fake_locate))
        stack.enter_context(patch("asyncio.sleep", new=AsyncMock()))

        res = asyncio.run(pdcs.run_decoupled_part_capture_group(serial="pixel8_live_serial", project_id=pid, display_id=2))

    assert res["status"] == "success", res
    assert res["pre_ocr_gate_passed"] is True
    assert loc_calls["n"] == 2
    assert any(a < 0 for a in arrows_sent), f"Expected negative Up-Arrow wrap rollback, got {arrows_sent}"
    assert any("Rolled back text overshoot" in a for a in res.get("actions") or [])


def test_g4_and_batch_ocr_hard_block_until_capture_complete_and_zero_gaps(isolated_db_env):
    # Case A: Incomplete capture (only captured 1..40 of 100) -> MUST BLOCK OCR!
    p_inc = db.create_project("IncompletePart", description="Part 1 of 1", target_total_lines=100)
    db.activate_project(p_inc["id"])
    db.save_frame(project_id=p_inc["id"], frame_id="f1", filename="f1.png", top_line=1, bottom_line=20, page_index=1, file_size=2048, status="captured")
    db.save_frame(project_id=p_inc["id"], frame_id="f2", filename="f2.png", top_line=21, bottom_line=40, page_index=2, file_size=2048, status="captured")

    ocr_mock = AsyncMock(side_effect=AssertionError("OCR must NEVER run before capture completes with 0 gaps!"))
    with patch("services.ocr_service.sequential_rescan_all_frames_task", new=ocr_mock):
        res_inc = asyncio.run(pdcs.run_decoupled_part_ocr_reproduction_group(project_id=p_inc["id"]))
        node_res_inc = asyncio.run(BatchFramesOcrNode().execute_core(DagBlackboard(project_id=p_inc["id"])))

    assert res_inc["status"] == "error"
    assert res_inc["blocked_by_pre_ocr_gap_gate"] is True
    assert "incomplete" in res_inc["error"].lower()
    assert node_res_inc.status == "error"
    assert node_res_inc.data["blocked_by_pre_ocr_gap_gate"] is True
    assert ocr_mock.await_count == 0

    # Case B: Reached EOF (60) but has internal gap L23..L25 -> MUST BLOCK both single-part G4 & Bundle G4!
    p_gap = db.create_project("GappedPart", description="Part 1 of 1", target_total_lines=60, bundle_id="b_gap_test", part_number=1, total_parts=1)
    db.activate_project(p_gap["id"])
    db.save_frame(project_id=p_gap["id"], frame_id="g1", filename="g1.png", top_line=1, bottom_line=22, page_index=1, file_size=2048, status="captured")
    db.save_frame(project_id=p_gap["id"], frame_id="g2", filename="g2.png", top_line=26, bottom_line=60, page_index=2, file_size=2048, status="captured")

    with patch("services.ocr_service.sequential_rescan_all_frames_task", new=ocr_mock):
        res_gap = asyncio.run(pdcs.run_decoupled_part_ocr_reproduction_group(project_id=p_gap["id"]))
        res_bundle_gap = asyncio.run(pdcs.run_bundle_all_parts_ocr_and_stitch(bundle_id="b_gap_test"))

    assert res_gap["status"] == "error"
    assert res_gap["blocked_by_pre_ocr_gap_gate"] is True
    assert [list(r) for r in res_gap["gap_audit"]["gap_ranges"]] == [[23, 25]]
    assert res_bundle_gap["status"] == "error"
    assert res_bundle_gap["blocked_by_pre_ocr_gap_gate"] is True
    assert len(res_bundle_gap["blocked_parts"]) == 1
    assert ocr_mock.await_count == 0

    # Case C: Close the gap (L23..L25) -> Gate PASSES and OCR runs!
    db.save_frame(project_id=p_gap["id"], frame_id="g_fill", filename="g_fill.png", top_line=23, bottom_line=25, page_index=3, file_size=2048, status="captured")
    gate_ok = pdcs.check_part_pre_ocr_capture_gate(p_gap["id"])
    assert gate_ok["passed"] is True
    assert gate_ok["gap_audit"]["gap_count"] == 0


def test_legacy_entrypoints_dispatch_decoupled_burst_not_coupled_per_page_ocr(isolated_db_env):
    p = db.create_project("DecoupledDispatchPart", target_total_lines=20)
    db.activate_project(p["id"])

    decoupled_called = []
    coupled_called = []

    async def fake_decoupled(**kwargs):
        decoupled_called.append(kwargs)
        return {"status": "success"}

    async def fake_coupled(*args, **kwargs):
        coupled_called.append((args, kwargs))
        return {"status": "success"}

    async def _run_check():
        with (
            patch.object(dag_helpers, "run_decoupled_continuous_part_worker", side_effect=fake_decoupled),
            patch.object(dag_helpers, "run_continuous_capture_loop_worker", side_effect=fake_coupled),
        ):
            t1, mode1 = dag_helpers._create_part_capture_loop_task(serial="mock-s", project_id=p["id"])
            await t1
            assert mode1 == "decoupled_burst"

            # Explicit coupled_per_page opt-in still honored
            t2, mode2 = dag_helpers._create_part_capture_loop_task(
                serial="mock-s",
                project_id=p["id"],
                payload={"execution_mode": "coupled_per_page"},
            )
            await t2
            assert mode2 == "coupled_per_page"

        with (
            patch.object(orchestration, "execute_dag_group_markdown_file_change", new=AsyncMock(return_value={"status": "success", "bundle_completed": False})),
            patch.object(orchestration, "run_decoupled_continuous_part_worker", side_effect=fake_decoupled),
            patch.object(orchestration, "run_continuous_capture_loop_worker", side_effect=fake_coupled),
        ):
            state.capture_loop_running = False
            tr_res = await orchestration.api_transition_next_multipart({"serial": "mock-s", "auto_start_loop": True})
            if orchestration.capture_loop_task is not None:
                await orchestration.capture_loop_task
            assert tr_res["loop_started"] is True
            assert tr_res["execution_mode"] == "decoupled_burst"

    asyncio.run(_run_check())
    assert len(decoupled_called) == 2
    assert len(coupled_called) == 1
