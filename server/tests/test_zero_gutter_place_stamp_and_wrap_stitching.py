"""
End-to-end regression tests for zero-gutter visual place-stamp overlays, lossless PNG stamp
metadata + OCR immunity, 400,000+ character wrapped line row-to-row overlap stitching,
repositioning (`navigate_to_wrap_position`), and G3 gap-fill wrap escape.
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

import ocr_engine
from services import adb_service, state
from services.map_ocr_engine import probe_map_gutter_bounds_fast
from services.wrap_gutter_stamp_service import (
    detect_baked_wrap_stamp_cv,
    encode_stamped_wrap_png,
    find_wrapped_page_row_overlap,
    read_wrap_stamp_from_png,
    render_zero_gutter_place_stamp,
    stitch_wrapped_page_chunks,
)


def _make_zero_gutter_dark_editor_bgr(code_left_x: int = 104, seed: int = 1) -> np.ndarray:
    """Builds a realistic 1280x1024 dark-mode Teams Markdown editor frame with ZERO gutter digits."""
    img = np.full((1024, 1280, 3), 31, dtype=np.uint8)
    # Dark toolbar strip at y=200..255
    cv2.rectangle(img, (0, 200), (1280, 255), (38, 38, 38), -1)
    # Draw 22 dense wrapped code rows starting strictly at x = code_left_x
    for row in range(22):
        y = 304 + row * 27
        x0 = code_left_x
        x1 = min(1210, x0 + 960 - ((seed * 31 + row * 17) % 140))
        cv2.rectangle(img, (x0, y), (x1, y + 10), (125, 165, 210), -1)
    return img


def _make_guttered_dark_editor_bgr() -> np.ndarray:
    """Builds a 1280x1024 dark-mode Teams editor frame with achromatic neutral-gray gutter digits."""
    img = _make_zero_gutter_dark_editor_bgr(code_left_x=112, seed=7)
    for row in range(20):
        y = 312 + row * 27
        cv2.putText(
            img,
            str(8070 + row),
            (32, y),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            (150, 150, 150),
            1,
            cv2.LINE_AA,
        )
    return img


def test_zero_gutter_place_stamp_preserves_code_pixels_and_round_trips_png_metadata(tmp_path):
    orig_bgr = _make_zero_gutter_dark_editor_bgr(code_left_x=104, seed=3)
    wrap_tel = {
        "is_zero_gutter": True,
        "parent_line": 8087,
        "wrap_subpage": 142,
        "pd_from_parent": 142,
        "pd_from_top": 519,
        "visual_rows_from_parent": 2840,
        "step_unit": "PD",
        "overlap_up_arrows": 2,
        "est_char_start": 246_250,
        "est_char_end": 248_000,
        "est_chars_offset": 248_000,
        "line_expected_chars": 400_000,
        "declared_part_chars": 678_735,
        "file_name": "SEGMENT-DI-AA-REPLACEMENT-INFO.json",
        "top_text_anchor": "values, including accumulated dividends, of an existing policy",
        "bottom_text_anchor": "been paid, you will incur costs for the new one.",
        "target_top_text_anchor": "policies have? What expense and sales charges will you pay",
        "stitch_overlap_rows": 2,
        "gutter_badge": "L8087+PD142",
        "top_pd_badge": "PD519",
    }

    png_bytes, enriched_wt = encode_stamped_wrap_png(orig_bgr, wrap_tel)
    assert enriched_wt["baked_in_image"] is True
    assert enriched_wt["stamped_gutter_x2"] <= 98

    out_path = tmp_path / "frame_08087_08087_wrap0142.png"
    out_path.write_bytes(png_bytes)

    # 1. PNG lossless metadata round-trip (<0.5ms)
    meta_from_bytes = read_wrap_stamp_from_png(png_bytes)
    meta_from_disk = read_wrap_stamp_from_png(out_path)
    assert meta_from_bytes is not None and meta_from_disk is not None
    assert meta_from_disk["parent_line"] == 8087
    assert meta_from_disk["pd_from_parent"] == 142
    assert meta_from_disk["pd_from_top"] == 519
    assert meta_from_disk["est_char_start"] == 246_250
    assert meta_from_disk["est_char_end"] == 248_000
    assert meta_from_disk["line_expected_chars"] == 400_000
    assert meta_from_disk["stitch_overlap_rows"] == 2
    assert meta_from_disk["file_name"] == "SEGMENT-DI-AA-REPLACEMENT-INFO.json"

    # 2. Decode stamped image: empty left gutter IS altered, code body (x >= 104, y in [295..874]) is 100% UNTOUCHED!
    stamped_bgr = cv2.imdecode(np.frombuffer(png_bytes, np.uint8), cv2.IMREAD_COLOR)
    assert stamped_bgr is not None
    assert not np.array_equal(orig_bgr[300:860, 4:86], stamped_bgr[300:860, 4:86])
    assert np.array_equal(orig_bgr[295:874, 104:], stamped_bgr[295:874, 104:])

    # 3. CV detector recognizes the baked stamp rail even without PNG metadata (JPEG/WebP safe)
    cv_det = detect_baked_wrap_stamp_cv(stamped_bgr)
    assert cv_det is not None and cv_det["detected"] is True
    assert cv_det["stamp_x2"] < 104

    # 4. Normal guttered frames (`is_zero_gutter=False`) MUST NEVER be altered
    untouched, empty_meta = render_zero_gutter_place_stamp(orig_bgr, {"is_zero_gutter": False})
    assert empty_meta == {}
    assert np.array_equal(orig_bgr, untouched)


def test_ocr_and_gutter_detectors_are_100pct_immune_to_baked_place_stamp():
    orig_bgr = _make_zero_gutter_dark_editor_bgr(code_left_x=104, seed=5)
    png_bytes, _ = encode_stamped_wrap_png(
        orig_bgr,
        {
            "is_zero_gutter": True,
            "parent_line": 8087,
            "wrap_subpage": 99,
            "pd_from_parent": 99,
            "pd_from_top": 420,
            "est_char_end": 180_000,
            "line_expected_chars": 400_000,
            "gutter_badge": "L8087+PD99",
            "top_pd_badge": "PD420",
        },
    )
    stamped_bgr = cv2.imdecode(np.frombuffer(png_bytes, np.uint8), cv2.IMREAD_COLOR)
    assert stamped_bgr is not None

    geom = ocr_engine.detect_editor_gutter_geometry(stamped_bgr, scale_x=1.0, scale_y=1.0)
    assert geom["has_gutter_column"] is False
    assert geom["has_baked_wrap_stamp"] is True
    assert geom["x_code_start"] > geom["gutter_right"]
    assert geom["code_left_x"] >= 100

    # Must NEVER read stamped L8087 / +PD99 / 180K as gutter line numbers
    assert ocr_engine.find_gutter_numbers_cluster(stamped_bgr) == []

    # Fast map gutter probe must classify it cleanly as 0-gutter dark editor (top=0, bottom=0)
    pr = probe_map_gutter_bounds_fast(stamped_bgr, 0, "", "stamped_wrap_chk", 99)
    assert pr["top_line"] == 0
    assert pr["bottom_line"] == 0
    assert pr["gutter_map"] == []


def test_400000_char_word_wrap_line_stitches_225_overlapping_pages_with_zero_duplication():
    """
    Simulates a 405,000-character single word-wrapped logical line split across 225 captured
    images (22 visual rows/page with 2-row overlap from PageDown+Up*2 at every boundary),
    including out-of-order page_index from resumed capture and slight 1-char OCR noise near
    the bottom Offline pill. Asserts exact zero-duplication reconstruction!
    """
    total_visual_rows = 5000  # 5,000 rows * 82 chars/row = 410,000 chars on ONE logical line!
    all_rows = [
        f"ROW{r:04d}_POLICY_CLAUSE_SEGMENT_DATA_BLOCK_KEY_{r:04d}_ALPHA_BETA_GAMMA_DELTA_END_{r:04d}_"
        for r in range(total_visual_rows)
    ]
    expected_full_text = ocr_engine.join_wrapped_row_slices(all_rows)
    assert len(expected_full_text) >= 400_000

    # Slice into overlapping 22-row pages advancing by 20 rows (2-row overlap between image N and image N+1)
    page_entries = []
    stride = 20
    win = 22
    sub = 0
    for start in range(0, total_visual_rows, stride):
        slice_rows = list(all_rows[start : min(total_visual_rows, start + win)])
        if not slice_rows:
            break
        # Inject minor 1-char OCR noise on the last row of every 25th page (near bottom Offline badge);
        # stitcher should prefer the clean unobstructed top row of Page N+1!
        noisy_rows = list(slice_rows)
        if sub > 0 and sub % 25 == 0 and start + win < total_visual_rows:
            noisy_rows[-1] = noisy_rows[-1].replace("ALPHA", "A1PHA")
        page_entries.append({
            "frame_id": f"frame_08087_08087_wrap{sub:04d}",
            "text": ocr_engine.join_wrapped_row_slices(noisy_rows),
            "visual_rows": noisy_rows,
            "is_root_chunk": (sub == 0),
            "pd_from_parent": sub,
            "wrap_subpage": sub,
            # Deliberately scramble page_index on resumed tail to prove PD ordering beats page_index!
            "page_index": (sub + 1000) if (100 <= sub <= 110) else (sub + 1),
            "order_idx": sub,
        })
        sub += 1
        if start + win >= total_visual_rows:
            break

    assert len(page_entries) >= 220

    # Reverse input order for a middle chunk to ensure deterministic ordering by (is_root, pd_from_parent)
    shuffled = list(page_entries[:50]) + list(reversed(page_entries[50:80])) + list(page_entries[80:])
    stitched_text, report = stitch_wrapped_page_chunks(shuffled)

    assert report["total_pages"] == len(page_entries)
    assert report["total_visual_rows"] == total_visual_rows
    assert report["continuity_verified"] is True
    assert report["total_overlap_rows_deduped"] >= (len(page_entries) - 2) * 2
    assert stitched_text == expected_full_text

    # Also verify direct `state.append_wrapped_continuation_line` integration + legacy flat-text dedup
    orig_doc = dict(state.document_lines)
    try:
        state.document_lines.clear()
        for entry in page_entries[:4]:
            state.append_wrapped_continuation_line(
                8087,
                entry["frame_id"],
                entry["text"],
                page_index=entry["page_index"],
                is_root_chunk=entry["is_root_chunk"],
                visual_rows=entry["visual_rows"],
                wrap_telemetry={"pd_from_parent": entry["pd_from_parent"], "wrap_subpage": entry["wrap_subpage"]},
            )
        reconstructed_4 = str(state.document_lines[8087])
        expected_4 = ocr_engine.join_wrapped_row_slices(all_rows[: 3 * stride + win])
        assert reconstructed_4 == expected_4
        assert state.document_lines[8087].meta["wrap_stitch_report"]["total_overlap_rows_deduped"] == 6

        # Legacy flat-text overlap fallback (no visual_rows)
        flat_merged, flat_rep = stitch_wrapped_page_chunks([
            {"frame_id": "f1", "text": "PREFIX_" + ("X" * 120) + "SHARED_BOUNDARY_TEXT_SEGMENT_9876543210", "is_root_chunk": True, "pd_from_parent": 0},
            {"frame_id": "f2", "text": "SHARED_BOUNDARY_TEXT_SEGMENT_9876543210_CONTINUED_SUFFIX", "is_root_chunk": False, "pd_from_parent": 1},
        ])
        assert flat_merged == "PREFIX_" + ("X" * 120) + "SHARED_BOUNDARY_TEXT_SEGMENT_9876543210_CONTINUED_SUFFIX"
        assert flat_rep["total_flat_chars_deduped"] == len("SHARED_BOUNDARY_TEXT_SEGMENT_9876543210")
    finally:
        state.document_lines.clear()
        state.document_lines.update(orig_doc)


def test_navigate_to_wrap_position_400k_replay_drift_recovery_and_up_arrow_rollback():
    """
    Verifies Stage 2 batched replay (220 PDs ~ 385K chars) + Stage 3 fixed `target_top_row_idx`
    anchor lock with +-2 PD drift search and negative Up-Arrow rollback to exact row 0!
    """
    dummy_bgr = _make_zero_gutter_dark_editor_bgr(code_left_x=104, seed=9)
    ok, buf = cv2.imencode(".png", dummy_bgr)
    assert ok
    dummy_png = buf.tobytes()

    orig_orch = dict(state.orchestration_state)
    orig_align = dict(state.latest_alignment_status)
    pd_calls = []
    arrow_calls = []
    shell_calls = []
    locate_seq = iter([
        {"found": False, "target_top_row_idx": None},   # Initial landing after 220 PDs drifted by +1 screen
        {"found": True, "target_top_row_idx": -3},      # -1 PD drift probe found anchor 3 rows above row 0!
        {"found": True, "target_top_row_idx": 0},       # After Up-Arrow x3 rollback -> exact row 0 lock!
    ])

    async def fake_pd_step(**kw):
        pd_calls.append(int(kw.get("repeat_pages", 1)))
        return {"status": "ok"}

    async def fake_accel_step(**kw):
        arrow_calls.append((kw.get("method"), int(kw.get("delta_lines", 0))))
        return {"status": "ok"}

    async def fake_shell(cmd, serial=None, timeout=5.0):
        shell_calls.append(cmd)
        return {"status": "ok", "stdout": ""}

    try:
        with ExitStack() as stack:
            stack.enter_context(patch.object(adb_service, "get_active_adb_serial", new=AsyncMock(return_value="pixel8_live")))
            stack.enter_context(patch.object(adb_service, "detect_external_display_id", new=AsyncMock(return_value=2)))
            stack.enter_context(patch.object(adb_service, "fetch_current_display_dpi_factor", new=AsyncMock(return_value=(1.0, 220))))
            stack.enter_context(patch.object(adb_service, "navigate_to_target_top_line", new=AsyncMock(return_value={"status": "ok", "reached": True, "actual_top": 8087})))
            stack.enter_context(patch.object(adb_service, "dispatch_pagedown_wrap_step", side_effect=fake_pd_step))
            stack.enter_context(patch.object(adb_service, "dispatch_accelerated_viewport_step", side_effect=fake_accel_step))
            stack.enter_context(patch.object(adb_service, "run_adb_shell", side_effect=fake_shell))
            stack.enter_context(patch.object(adb_service, "capture_external_screenshot", new=AsyncMock(return_value=dummy_png)))
            stack.enter_context(patch.object(ocr_engine, "locate_character_anchor_row", side_effect=lambda *a, **kw: next(locate_seq)))
            stack.enter_context(patch.object(adb_service.asyncio, "sleep", new=AsyncMock(return_value=None)))

            res = asyncio.run(
                adb_service.navigate_to_wrap_position(
                    parent_line=8087,
                    pd_from_parent=220,
                    serial="pixel8_live",
                    display_id=2,
                    top_text_anchor="values, including accumulated dividends, of an existing policy",
                    bottom_text_anchor="been paid, you will incur costs for the new one.",
                    overlap_up_arrows=2,
                    max_batch_pd=10,
                )
            )

        assert res["reached"] is True
        assert res["pd_dispatched"] == 220
        assert sum(pd_calls) == 220
        assert res["anchor_matched"] is True
        assert res["anchor_row_idx"] == 0
        # Verified Stage 3 drift probe (-1 PageUp keycode 92) AND Up-Arrow rollback (-3)
        assert any("92" in c for c in shell_calls)
        assert ("arrow_up", -3) in arrow_calls
        assert state.orchestration_state["active_wrap_telemetry"]["parent_line"] == 8087
        assert state.orchestration_state["active_wrap_telemetry"]["pd_from_parent"] == 220
    finally:
        state.orchestration_state.clear()
        state.orchestration_state.update(orig_orch)
        state.latest_alignment_status.clear()
        state.latest_alignment_status.update(orig_align)


def test_navigate_to_target_top_line_escapes_zero_gutter_wrap_when_seeking_gutter_gap():
    """
    Reproduces `LifeProductConfig_develop_part1` G3.6 `verification_trigger` seeking `L8090`
    when attempt 1 lands inside 0-gutter mega-wrapped `Ln 8,087`:
    with `character_tracking_mode=False`, it MUST step PageDown(93) out of the wrap and reach L8090
    instead of falsely returning `actual_top=8087`!
    """
    zero_bgr = _make_zero_gutter_dark_editor_bgr(code_left_x=104, seed=11)
    ok1, b1 = cv2.imencode(".png", zero_bgr)
    assert ok1
    snap_zero = b1.tobytes()

    gutter_bgr = _make_guttered_dark_editor_bgr()
    ok2, b2 = cv2.imencode(".png", gutter_bgr)
    assert ok2
    snap_gutter = b2.tobytes()

    snaps = iter([snap_zero, snap_gutter])
    shell_cmds = []

    async def fake_shell(cmd, serial=None, timeout=5.0):
        shell_cmds.append(cmd)
        return {"status": "ok", "stdout": ""}

    detect_calls = {"n": 0}

    def fake_detect_top(im, target_top=1, dpi_factor=1.0):
        detect_calls["n"] += 1
        if detect_calls["n"] == 1:
            return 0, {"gutter": []}
        return 8090, {"gutter": [(309 + i * 27, 8090 + i) for i in range(20)], "avg_pitch": 27.0, "effective_top_row_y": 309.0}

    orig_orch = dict(state.orchestration_state)
    orig_align = dict(state.latest_alignment_status)
    try:
        with ExitStack() as stack:
            stack.enter_context(patch.object(adb_service, "get_active_adb_serial", new=AsyncMock(return_value="pixel8_live")))
            stack.enter_context(patch.object(adb_service, "detect_external_display_id", new=AsyncMock(return_value=2)))
            stack.enter_context(patch.object(adb_service, "fetch_current_display_dpi_factor", new=AsyncMock(return_value=(1.0, 220))))
            stack.enter_context(patch.object(adb_service, "dismiss_keyboard", new=AsyncMock()))
            stack.enter_context(patch.object(adb_service, "run_adb_shell", side_effect=fake_shell))
            stack.enter_context(patch.object(adb_service, "capture_external_screenshot", new=AsyncMock(side_effect=lambda *a, **kw: next(snaps))))
            stack.enter_context(patch.object(adb_service, "resolve_and_dismiss_mini_modals", new=AsyncMock(return_value={"detected": False})))
            stack.enter_context(patch.object(ocr_engine, "detect_top_line_from_image", side_effect=fake_detect_top))
            stack.enter_context(patch.object(ocr_engine, "detect_line_wrap_state", return_value={
                "is_bottom_wrapped": False,
                "content_row_count": 20,
                "top_text_anchor": "values, including accumulated dividends",
                "bottom_text_anchor": "been paid, you will incur costs",
                "target_top_text_anchor": "policies have? What expense",
            }))
            stack.enter_context(patch.object(adb_service.asyncio, "sleep", new=AsyncMock(return_value=None)))

            nav_res = asyncio.run(
                adb_service.navigate_to_target_top_line(
                    target_top=8090,
                    serial="pixel8_live",
                    display_id=2,
                    current_top=8028,
                    current_bottom=8049,
                    max_attempts=5,
                    caller_node="verification_trigger",
                    character_tracking_mode=False,
                )
            )

        assert nav_res["reached"] is True
        assert nav_res["actual_top"] == 8090
        assert any("93" in c for c in shell_cmds)
    finally:
        state.orchestration_state.clear()
        state.orchestration_state.update(orig_orch)
        state.latest_alignment_status.clear()
        state.latest_alignment_status.update(orig_align)


def test_live_desktop_jpeg_stamps_only_zero_gutter_frames():
    zero_bgr = _make_zero_gutter_dark_editor_bgr(code_left_x=104, seed=2)
    ok_z, bz = cv2.imencode(".png", zero_bgr)
    assert ok_z

    gutter_bgr = _make_guttered_dark_editor_bgr()
    ok_g, bg = cv2.imencode(".png", gutter_bgr)
    assert ok_g

    orig_orch = dict(state.orchestration_state)
    orig_align = dict(state.latest_alignment_status)
    try:
        state.orchestration_state["character_tracking_mode"] = True
        state.orchestration_state["character_tracking_line"] = 8087
        state.orchestration_state["active_wrap_telemetry"] = {
            "is_zero_gutter": True,
            "parent_line": 8087,
            "wrap_subpage": 14,
            "pd_from_parent": 14,
            "pd_from_top": 392,
            "est_char_end": 24_500,
            "line_expected_chars": 400_000,
            "gutter_badge": "L8087+PD14",
            "top_pd_badge": "PD392",
        }
        jpg_zero = adb_service._png_to_jpeg(bz.tobytes(), quality=90, max_dim=1280, apply_zero_gutter_stamp=True)
        assert jpg_zero is not None
        dec_zero = cv2.imdecode(np.frombuffer(jpg_zero, np.uint8), cv2.IMREAD_COLOR)
        assert detect_baked_wrap_stamp_cv(dec_zero) is not None

        # Normal guttered frame must NOT be stamped even if character_tracking_mode flag was stale!
        jpg_gut = adb_service._png_to_jpeg(bg.tobytes(), quality=90, max_dim=1280, apply_zero_gutter_stamp=True)
        assert jpg_gut is not None
        dec_gut = cv2.imdecode(np.frombuffer(jpg_gut, np.uint8), cv2.IMREAD_COLOR)
        assert detect_baked_wrap_stamp_cv(dec_gut) is None
    finally:
        state.orchestration_state.clear()
        state.orchestration_state.update(orig_orch)
        state.latest_alignment_status.clear()
        state.latest_alignment_status.update(orig_align)
