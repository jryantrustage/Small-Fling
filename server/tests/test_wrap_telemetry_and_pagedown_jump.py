"""
Regression tests for Option 2: Zero-Gutter Anchor-Relative `L###+PD##` Telemetry,
Part-7 `Ln 1078` Leak Clamping, Unified PageDown Wrap Stepping, SQLite Persistence,
and `navigate_to_wrap_position` Anchor-Lock Recovery.
"""

import asyncio
import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch

import numpy as np

SERVER_DIR = Path(__file__).resolve().parent.parent
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

import db  # noqa: E402
from dag_nodes.part_wrap_align_node import (  # noqa: E402
    clamp_tracked_wrap_line,
    enrich_frames_with_wrap_telemetry,
)
from services import adb_service as adb  # noqa: E402


def test_clamp_tracked_wrap_line_prevents_cross_part_leak():
    # Part 8's Ln 1078 leaking into Part 7 (target_total_lines=909) with last valid line 631
    assert clamp_tracked_wrap_line(1078, target_total_lines=909, fallback_line=631) == 631
    # If fallback is also out of range or 0, clamp to target_total_lines
    assert clamp_tracked_wrap_line(1078, target_total_lines=909, fallback_line=0) == 909
    # Valid in-range line passes through unchanged
    assert clamp_tracked_wrap_line(631, target_total_lines=909, fallback_line=626) == 631


def test_enrich_frames_with_wrap_telemetry_only_marks_zero_gutter_frames():
    frames = [
        {"frame_id": "frame_00001_00022_t1", "page_index": 1, "top_line": 1, "bottom_line": 22},
        {"frame_id": "frame_00606_00631_t2", "page_index": 2, "top_line": 606, "bottom_line": 631},
        {"frame_id": "frame_00631_00631_wrap0003_t3", "page_index": 3, "top_line": 631, "bottom_line": 631},
        {"frame_id": "frame_00631_00631_wrap0004_t4", "page_index": 4, "top_line": 631, "bottom_line": 631},
        {"frame_id": "frame_00632_00655_t5", "page_index": 5, "top_line": 632, "bottom_line": 655},
        # Simulated leaked Part 8 wrap frame on a 909-line Part 7 project
        {"frame_id": "frame_01078_01078_wrap0006_t6", "page_index": 6, "top_line": 1078, "bottom_line": 1078},
    ]

    enrich_frames_with_wrap_telemetry(
        frames,
        target_total_lines=909,
        declared_part_chars=1_043_298,
    )

    # Normal guttered frames MUST NOT receive zero-gutter telemetry
    assert frames[0]["wrap_telemetry"] is None
    assert frames[1]["wrap_telemetry"] is None
    assert frames[4]["wrap_telemetry"] is None

    # Zero-gutter wrap frames of Line 631 get anchor-relative L631+PD# AND cumulative Top PD#
    wt3 = frames[2]["wrap_telemetry"]
    assert wt3["is_zero_gutter"] is True
    assert wt3["parent_line"] == 631
    assert wt3["wrap_subpage"] == 1
    assert wt3["pd_from_parent"] == 1
    assert wt3["pd_from_top"] == 2
    assert wt3["gutter_badge"] == "L631+PD1"
    assert wt3["top_pd_badge"] == "PD2"
    assert wt3["declared_part_chars"] == 1_043_298

    wt4 = frames[3]["wrap_telemetry"]
    assert wt4["parent_line"] == 631
    assert wt4["wrap_subpage"] == 2
    assert wt4["pd_from_parent"] == 2
    assert wt4["pd_from_top"] == 3
    assert wt4["gutter_badge"] == "L631+PD2"
    assert wt4["top_pd_badge"] == "PD3"

    # Leaked 1078 frame on 909-line part is clamped back to last valid gutter (655)
    wt6 = frames[5]["wrap_telemetry"]
    assert wt6["is_zero_gutter"] is True
    assert wt6["line_clamped_from_leak"] is True
    assert wt6["parent_line"] == 655
    assert wt6["gutter_badge"] == "L655+PD1"


def test_sqlite_save_and_get_frames_roundtrips_wrap_telemetry(tmp_path):
    orig_db_path = db.DB_PATH
    try:
        db.DB_PATH = tmp_path / "test_wrap_tel.db"
        db.init_db()
        proj = db.create_project("TestWrapPart", target_total_lines=909)
        pid = proj["id"]

        wt_in = {
            "is_zero_gutter": True,
            "parent_line": 631,
            "wrap_subpage": 48,
            "pd_from_parent": 48,
            "pd_from_top": 95,
            "step_unit": "PD",
            "overlap_up_arrows": 2,
            "top_text_anchor": "00000100: 32 3E 5D",
            "gutter_badge": "L631+PD48",
            "top_pd_badge": "PD95",
        }
        db.save_frame(
            project_id=pid,
            frame_id="frame_00631_00631_wrap0096",
            filename="frame_00631_00631_wrap0096.png",
            top_line=631,
            bottom_line=631,
            page_index=96,
            status="captured",
            wrap_telemetry=wt_in,
        )

        # Even with include_boxes=False, wrap_telemetry must be loaded cleanly!
        loaded = db.get_frames(pid, include_boxes=False)
        assert len(loaded) == 1
        assert loaded[0]["wrap_telemetry"] == wt_in
        by_id = db.get_frame_by_id("frame_00631_00631_wrap0096", include_boxes=False)
        assert by_id is not None and by_id["wrap_telemetry"] == wt_in
    finally:
        db.DB_PATH = orig_db_path


def test_dispatch_pagedown_wrap_step_and_navigate_to_wrap_position():
    async def _run():
        shell_cmds = []

        async def _fake_shell(cmd, serial=None, timeout=10.0):
            shell_cmds.append(cmd)
            return {"status": "ok", "stdout": ""}

        # Build a valid small encoded PNG so cv2.imdecode succeeds during Stage 3 anchor check
        import cv2
        dummy_img = np.zeros((100, 200, 3), dtype=np.uint8)
        ok, buf = cv2.imencode(".png", dummy_img)
        assert ok
        png_bytes = buf.tobytes() + b"\x00" * 1600

        with patch.object(adb, "get_active_adb_serial", new=AsyncMock(return_value="192.168.86.98:38333")), \
             patch.object(adb, "detect_external_display_id", new=AsyncMock(return_value=4)), \
             patch.object(adb, "run_adb_shell", side_effect=_fake_shell), \
             patch.object(adb, "record_dispatched_key_event", new=AsyncMock()), \
             patch.object(adb, "navigate_to_target_top_line", new=AsyncMock(return_value={"status": "ok", "reached": True, "actual_top": 631, "snapshot_bytes": png_bytes})) as mock_nav_top, \
             patch.object(adb, "capture_external_screenshot", new=AsyncMock(return_value=png_bytes)), \
             patch.object(adb, "fetch_current_display_dpi_factor", new=AsyncMock(return_value=(1.0, 160))), \
             patch.object(adb, "dispatch_accelerated_viewport_step", new=AsyncMock(return_value={"status": "ok"})) as mock_trim, \
             patch("ocr_engine.locate_character_anchor_row", side_effect=[{"found": True, "row_idx": 3}, {"found": True, "row_idx": 0}]):

            # 1. Direct unified PageDown step sends `93 19 19` repeated cleanly
            res_step = await adb.dispatch_pagedown_wrap_step(overlap_up_arrows=2, repeat_pages=2, display_id=4)
            assert res_step["status"] == "ok"
            assert "keyevent 93 19 19 93 19 19" in shell_cmds[-1]

            # 2. Anchor-relative jump to L631+PD14 replays in batches (6 + 6 + 2) and locks text anchor
            shell_cmds.clear()
            res_jump = await adb.navigate_to_wrap_position(
                parent_line=631,
                pd_from_parent=14,
                top_text_anchor="00000100: 32 3E 5D",
                overlap_up_arrows=2,
                target_total_lines=909,
                max_batch_pd=6,
                display_id=4,
            )
            assert res_jump["status"] == "ok"
            assert res_jump["reached"] is True
            assert res_jump["parent_line"] == 631
            assert res_jump["pd_dispatched"] == 14
            assert res_jump["anchor_matched"] is True
            assert res_jump["anchor_row_idx"] == 0
            mock_nav_top.assert_awaited_once()
            # 14 PD steps batched at 6 -> 3 shell bursts (6, 6, 2)
            assert len(shell_cmds) == 3
            assert shell_cmds[0].count(" 93") == 6
            assert shell_cmds[1].count(" 93") == 6
            assert shell_cmds[2].count(" 93") == 2
            # Stage 3 trimmed +3 down arrows to place anchor at row 0
            mock_trim.assert_awaited_once()
            assert mock_trim.await_args.kwargs["delta_lines"] == 3

    asyncio.run(_run())
