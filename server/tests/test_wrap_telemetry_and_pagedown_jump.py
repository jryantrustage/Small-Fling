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


def test_part7_monotonic_pd_across_transient_gutter_blip():
    """
    Reproduces InsuranceApp_impact_part7 where Line 631 wrapped across Pg 48..593 (546 frames),
    flickered for 1 frame on Pg 594, then continued Pg 595..627 (33 frames).
    `pd_from_parent` MUST stay monotonic (`L631+PD547..L631+PD579`) and never reset to 1.
    """
    frames = [
        {"frame_id": "frame_00001_00022_t1", "page_index": 1, "top_line": 1, "bottom_line": 22},
        {"frame_id": "frame_00626_00631_t47", "page_index": 47, "top_line": 626, "bottom_line": 631},
    ]
    for pg in range(48, 594):
        frames.append({"frame_id": f"frame_00631_00631_wrap{pg:04d}", "page_index": pg, "top_line": 631, "bottom_line": 631})
    frames.append({"frame_id": "frame_00632_00655_t594", "page_index": 594, "top_line": 632, "bottom_line": 655})
    for pg in range(595, 628):
        frames.append({"frame_id": f"frame_00631_00631_wrap{pg:04d}", "page_index": pg, "top_line": 631, "bottom_line": 631})

    enrich_frames_with_wrap_telemetry(frames, target_total_lines=909, declared_part_chars=1_043_298)
    last_l631 = frames[-1]["wrap_telemetry"]
    assert last_l631["parent_line"] == 631
    assert last_l631["pd_from_parent"] == 579
    assert last_l631["gutter_badge"] == "L631+PD579"


def _make_dark_editor_png(seed_val: int) -> bytes:
    """Creates a distinct dark-mode PNG frame (mean lum < 45) with unique visual pattern."""
    import cv2

    img = np.full((360, 640, 3), 24, dtype=np.uint8)
    for row in range(6):
        y = 100 + row * 34
        x1 = 60 + ((seed_val * 17 + row * 29) % 180)
        x2 = min(600, x1 + 190 + ((seed_val * 13) % 90))
        cv2.rectangle(img, (x1, y), (x2, y + 14), (190, 140, 90), -1)
    ok, buf = cv2.imencode(".png", img)
    assert ok
    return buf.tobytes() + b"\x00" * 1600


def test_dag_auto_resume_uses_pd_and_line_for_part7_mid_wrap_and_already_here(tmp_path):
    """
    Verifies `state.sync_resume_frontier_state()` + `dag_helpers.align_viewport_for_auto_resume()`
    on InsuranceApp_impact_part7 stopped mid-Line 631 at `L631+PD53`:
      - Case A: Editor reopened at Line 1 -> calls `navigate_to_wrap_position(631, 53, advance_steps_after_lock=1)`.
      - Case B: Editor still on `L631+PD53` (matching viewport_hash) -> skips full replay and steps +1 PD forward.
    """
    from services import state
    from routers import dag_helpers as dh
    from ocr_engine import compute_editor_viewport_hash
    import cv2

    async def _run():
        orig_db = db.DB_PATH
        orig_frames_dir = state.FRAMES_DIR
        orig_cf = dict(state.captured_frames)
        orig_dl = dict(state.document_lines)
        orig_orch = dict(state.orchestration_state)
        orig_tel = dict(state.latest_telemetry)
        orig_align = dict(state.latest_alignment_status)

        try:
            db.DB_PATH = tmp_path / "part7_auto_resume.db"
            state.FRAMES_DIR = tmp_path / "frames"
            state.FRAMES_DIR.mkdir(parents=True, exist_ok=True)
            db.init_db()

            proj = db.create_project("InsuranceApp_impact_part7", target_total_lines=909)
            pid = proj["id"]
            db.activate_project(pid)

            # Seed Pages 1..47 guttered (L1..L631) + 53 zero-gutter wrap frames (L631+PD1..53)
            db.save_frame(pid, "frame_00001_00605_p1", "frame_00001_00605_p1.png", 1, 605, 1, status="captured")
            db.save_frame(pid, "frame_00606_00631_p47", "frame_00606_00631_p47.png", 606, 631, 47, status="captured")
            last_png = _make_dark_editor_png(53)
            last_im = cv2.imdecode(np.frombuffer(last_png, np.uint8), cv2.IMREAD_COLOR)
            last_vhash = compute_editor_viewport_hash(last_im)
            (state.FRAMES_DIR / "frame_00631_00631_wrap0100.png").write_bytes(last_png)

            for i in range(1, 54):
                pg = 47 + i
                fid = f"frame_00631_00631_wrap{pg:04d}"
                wt = {
                    "is_zero_gutter": True,
                    "parent_line": 631,
                    "wrap_subpage": i,
                    "pd_from_parent": i,
                    "pd_from_top": pg - 1,
                    "step_unit": "PD",
                    "overlap_up_arrows": 2,
                    "top_text_anchor": "00000100: 32 3E 5D",
                    "bottom_text_anchor": "00000280: 20 20 20",
                    "gutter_badge": f"L631+PD{i}",
                    "top_pd_badge": f"PD{pg - 1}",
                }
                db.save_frame(
                    pid,
                    fid,
                    f"{fid}.png",
                    631,
                    631,
                    pg,
                    status="captured",
                    viewport_hash=last_vhash if i == 53 else "",
                    wrap_telemetry=wt,
                )

            state.captured_frames.clear()
            state.document_lines.clear()

            # Check sync_resume_frontier_state surfaces L631+PD53
            rinfo = state.sync_resume_frontier_state()
            assert rinfo["has_existing_progress"] is True
            assert rinfo["resume_wrap_telemetry"] is not None
            assert rinfo["resume_wrap_telemetry"]["gutter_badge"] == "L631+PD53"
            assert state.orchestration_state["character_tracking_mode"] is True
            assert state.orchestration_state["character_tracking_line"] == 631
            assert state.orchestration_state["wrap_pd_from_parent"] == 53

            # Case A: Editor reopened at Line 1 (cur_top=1) -> MUST replay L631+PD53 + 1 step!
            line1_png = _make_dark_editor_png(1)
            next_png = _make_dark_editor_png(54)
            with patch.object(dh, "get_active_adb_serial", new=AsyncMock(return_value="192.168.86.98:38333")), \
                 patch.object(dh, "detect_external_display_id", new=AsyncMock(return_value=4)), \
                 patch.object(adb, "capture_external_screenshot", new=AsyncMock(return_value=line1_png)), \
                 patch.object(adb, "fetch_current_display_dpi_factor", new=AsyncMock(return_value=(1.0, 160))), \
                 patch.object(adb, "is_editor_full_screen", new=AsyncMock(return_value={"is_fullscreen": True})), \
                 patch.object(adb, "detect_teams_auth_or_fingerprint_screen_cv", return_value={"detected": False}), \
                 patch.object(state, "detect_gutter_bounds_in_process", new=AsyncMock(return_value=(1, 22))), \
                 patch.object(state.ws_manager, "broadcast", new=AsyncMock()), \
                 patch.object(dh, "emit_dag_telemetry_event", new=AsyncMock()), \
                 patch.object(state, "record_diagnostics_trace_event"), \
                 patch.object(adb, "navigate_to_wrap_position", new=AsyncMock(return_value={
                     "status": "ok",
                     "reached": True,
                     "parent_line": 631,
                     "pd_dispatched": 53,
                     "advanced_steps": 1,
                     "anchor_matched": True,
                     "snapshot_bytes": next_png,
                     "message": "Positioned at L631+PD53 (anchor locked) -> advanced to +PD54",
                 })) as mock_nav_wrap:

                al_a = await dh.align_viewport_for_auto_resume(serial="192.168.86.98:38333", disp_id=4)
                assert al_a["status"] == "aligned"
                assert al_a["resume_method"] == "pd_wrap_replay"
                assert al_a["pd_dispatched"] == 53
                assert al_a["advanced_steps"] == 1
                assert al_a["anchor_matched"] is True
                mock_nav_wrap.assert_awaited_once()
                assert mock_nav_wrap.await_args.kwargs["parent_line"] == 631
                assert mock_nav_wrap.await_args.kwargs["pd_from_parent"] == 53
                assert mock_nav_wrap.await_args.kwargs["advance_steps_after_lock"] == 1

            # Case B: Editor is ALREADY parked on L631+PD53 (0-gutter dark + matching viewport_hash)
            with patch.object(dh, "get_active_adb_serial", new=AsyncMock(return_value="192.168.86.98:38333")), \
                 patch.object(dh, "detect_external_display_id", new=AsyncMock(return_value=4)), \
                 patch.object(adb, "capture_external_screenshot", new=AsyncMock(return_value=last_png)), \
                 patch.object(adb, "fetch_current_display_dpi_factor", new=AsyncMock(return_value=(1.0, 160))), \
                 patch.object(adb, "is_editor_full_screen", new=AsyncMock(return_value={"is_fullscreen": True})), \
                 patch.object(adb, "detect_teams_auth_or_fingerprint_screen_cv", return_value={"detected": False}), \
                 patch.object(state, "detect_gutter_bounds_in_process", new=AsyncMock(return_value=(0, 0))), \
                 patch.object(dh, "emit_dag_telemetry_event", new=AsyncMock()), \
                 patch.object(adb, "dispatch_pagedown_wrap_step", new=AsyncMock(return_value={"status": "ok"})) as mock_pd_step, \
                 patch.object(adb, "navigate_to_wrap_position", new=AsyncMock()) as mock_nav_wrap_b:

                al_b = await dh.align_viewport_for_auto_resume(serial="192.168.86.98:38333", disp_id=4)
                assert al_b["status"] == "already_aligned_advanced"
                assert al_b["resume_method"] == "pd_wrap_step_next"
                mock_pd_step.assert_awaited_once()
                mock_nav_wrap_b.assert_not_awaited()
        finally:
            db.DB_PATH = orig_db
            state.FRAMES_DIR = orig_frames_dir
            state.captured_frames.clear()
            state.captured_frames.update(orig_cf)
            state.document_lines.clear()
            state.document_lines.update(orig_dl)
            state.orchestration_state.clear()
            state.orchestration_state.update(orig_orch)
            state.latest_telemetry.clear()
            state.latest_telemetry.update(orig_tel)
            state.latest_alignment_status.clear()
            state.latest_alignment_status.update(orig_align)

    asyncio.run(_run())


def test_g3_decoupled_loop_end_to_end_resumes_part7_from_line1_through_wrap_to_eof(tmp_path):
    """
    Full end-to-end automated test simulating resuming `InsuranceApp_impact_part7` (909 lines)
    from Line 1 when previous capture stopped inside Line 631 at `L631+PD53`:
      1. G3 pre-loop detects editor at Line 1 (not `L631+PD53`) and automatically runs
         `navigate_to_wrap_position(parent_line=631, pd_from_parent=53, advance_steps_after_lock=1)`.
      2. G3 resumes capture immediately on `L631+PD54` and `L631+PD55` via unified `dispatch_pagedown_wrap_step`.
      3. G3 transitions cleanly out of wrap back to guttered lines `L632..L770` and `L770..L909`.
      4. G3 passes the 0-Gap & Target EOF Gate (`status='success'`, `eof_reached=True`, `pre_ocr_gate_passed=True`)
         and persists accurate `L631+PD54` / `L631+PD55` wrap telemetry in SQLite!
    """
    from services import state
    from services import part_decoupled_capture_service as pdcs
    import ocr_engine

    async def _run():
        orig_db = db.DB_PATH
        orig_frames_dir = state.FRAMES_DIR
        orig_cf = dict(state.captured_frames)
        orig_dl = dict(state.document_lines)
        orig_orch = dict(state.orchestration_state)
        orig_tel = dict(state.latest_telemetry)
        orig_align = dict(state.latest_alignment_status)
        orig_running = state.capture_loop_running

        try:
            db.DB_PATH = tmp_path / "part7_e2e_g3.db"
            state.FRAMES_DIR = tmp_path / "frames"
            state.FRAMES_DIR.mkdir(parents=True, exist_ok=True)
            db.init_db()

            proj = db.create_project("InsuranceApp_impact_part7", target_total_lines=909)
            pid = proj["id"]
            db.activate_project(pid)
            state.capture_loop_running = True

            # Seed existing Part 7 progress: 1..631 covered + 53 zero-gutter wrap frames on L631
            db.save_frame(pid, "frame_00001_00605_p1", "frame_00001_00605_p1.png", 1, 605, 1, status="captured")
            db.save_frame(pid, "frame_00606_00631_p47", "frame_00606_00631_p47.png", 606, 631, 47, status="captured")
            png_pd53 = _make_dark_editor_png(53)
            (state.FRAMES_DIR / "frame_00631_00631_wrap0100.png").write_bytes(png_pd53)
            for i in range(1, 54):
                pg = 47 + i
                fid = f"frame_00631_00631_wrap{pg:04d}"
                db.save_frame(
                    pid,
                    fid,
                    f"{fid}.png",
                    631,
                    631,
                    pg,
                    status="captured",
                    wrap_telemetry={
                        "is_zero_gutter": True,
                        "parent_line": 631,
                        "wrap_subpage": i,
                        "pd_from_parent": i,
                        "pd_from_top": pg - 1,
                        "step_unit": "PD",
                        "overlap_up_arrows": 2,
                        "top_text_anchor": "00000100: 32 3E 5D",
                        "bottom_text_anchor": "00000280: 20 20 20",
                        "gutter_badge": f"L631+PD{i}",
                        "top_pd_badge": f"PD{pg - 1}",
                    },
                )

            # Sequence of screenshots returned by capture_external_screenshot:
            # 0: Pre-loop probe -> editor sitting at Line 1 (needs PD+Line wrap auto-resume!)
            # 1: step_iter=1 -> L631+PD54 (after navigate_to_wrap_position advanced +1 PD)
            # 2: step_iter=2 -> L631+PD55 (after unified PageDown wrap step)
            # 3: step_iter=3 -> gutter reappears L632..L770
            # 4: step_iter=4 -> reaches EOF L770..L909
            png_line1 = _make_dark_editor_png(1)
            png_pd54 = _make_dark_editor_png(54)
            png_pd55 = _make_dark_editor_png(55)
            png_g632 = _make_dark_editor_png(632)
            png_g909 = _make_dark_editor_png(909)
            screen_seq = [png_line1, png_pd54, png_pd55, png_g632, png_g909]
            screen_idx = [0]

            async def _fake_capture(*args, **kwargs):
                i = min(screen_idx[0], len(screen_seq) - 1)
                screen_idx[0] += 1
                return screen_seq[i]

            # Matching fast gutter probes for each captured screen
            probe_map = {
                "g3_resume_probe": {"ok": True, "top_line": 1, "safe_bottom_line": 22, "bottom_line": 22, "visible_visual_rows": 22, "is_zero_gutter_dark_editor": False},
                "g3_pg1": {"ok": True, "top_line": 0, "safe_bottom_line": 0, "bottom_line": 0, "visible_visual_rows": 22, "is_zero_gutter_dark_editor": True},
                "g3_pg2": {"ok": True, "top_line": 0, "safe_bottom_line": 0, "bottom_line": 0, "visible_visual_rows": 22, "is_zero_gutter_dark_editor": True},
                "g3_pg3": {"ok": True, "top_line": 632, "safe_bottom_line": 770, "bottom_line": 770, "visible_visual_rows": 22, "is_zero_gutter_dark_editor": False},
                "g3_pg4": {"ok": True, "top_line": 770, "safe_bottom_line": 909, "bottom_line": 909, "visible_visual_rows": 22, "is_zero_gutter_dark_editor": False},
            }

            def _fake_probe(img_path, *args, **kwargs):
                tag = args[2] if len(args) >= 3 else "g3_pg1"
                return dict(probe_map.get(tag, probe_map["g3_pg4"]))

            def _fake_wrap_state(img_bgr, dpi_factor=1.0, gutter=None):
                # Returns 0-gutter wrap when screen_idx is at pg1/pg2, normal gutter otherwise
                if screen_idx[0] <= 3:
                    return {
                        "gutter_count": 0,
                        "content_row_count": 20,
                        "is_bottom_wrapped": False,
                        "is_wrapped_page": True,
                        "top_text_anchor": f"00000{screen_idx[0]}00: A1 B2 C3",
                        "bottom_text_anchor": f"00000{screen_idx[0]}90: D4 E5 F6",
                        "target_top_text_anchor": "",
                        "bottom_anchor_window": [],
                    }
                return {
                    "gutter_count": 18,
                    "content_row_count": 20,
                    "is_bottom_wrapped": False,
                    "is_wrapped_page": False,
                    "top_text_anchor": "",
                    "bottom_text_anchor": "",
                    "target_top_text_anchor": "",
                    "bottom_anchor_window": [],
                }

            state.captured_frames.clear()
            state.document_lines.clear()

            with patch.object(adb, "get_active_adb_serial", new=AsyncMock(return_value="192.168.86.98:38333")), \
                 patch.object(adb, "detect_external_display_id", new=AsyncMock(return_value=4)), \
                 patch.object(adb, "fetch_current_display_dpi_factor", new=AsyncMock(return_value=(1.0, 160))), \
                 patch.object(adb, "run_adb_shell", new=AsyncMock(return_value={"status": "ok", "stdout": ""})), \
                 patch.object(adb, "dismiss_keyboard", new=AsyncMock()), \
                 patch.object(adb, "capture_external_screenshot", side_effect=_fake_capture), \
                 patch.object(adb, "resolve_and_dismiss_mini_modals", new=AsyncMock(return_value={"dismissed_count": 0})), \
                 patch.object(adb, "_detect_floating_teams_window_cv", return_value=None), \
                 patch.object(adb, "detect_teams_auth_or_fingerprint_screen_cv", return_value={"detected": False}), \
                 patch.object(adb, "dispatch_pagedown_wrap_step", new=AsyncMock(return_value={"status": "ok"})) as mock_pd_wrap, \
                 patch.object(adb, "dispatch_accelerated_viewport_step", new=AsyncMock(return_value={"status": "ok"})), \
                 patch.object(adb, "navigate_to_wrap_position", new=AsyncMock(return_value={
                     "status": "ok",
                     "reached": True,
                     "parent_line": 631,
                     "pd_dispatched": 53,
                     "advanced_steps": 1,
                     "anchor_matched": True,
                     "snapshot_bytes": png_pd54,
                     "message": "Positioned at L631+PD53 (anchor locked) -> advanced to +PD54",
                 })) as mock_nav_wrap, \
                 patch("services.map_ocr_engine.probe_map_gutter_bounds_fast", side_effect=_fake_probe), \
                 patch.object(ocr_engine, "detect_line_wrap_state", side_effect=_fake_wrap_state), \
                 patch.object(state.ws_manager, "broadcast", new=AsyncMock()):

                res = await pdcs.run_decoupled_part_capture_group(
                    serial="192.168.86.98:38333",
                    project_id=pid,
                    display_id=4,
                    max_pages=10,
                    config_overrides={"suppress_ime_once_upfront": False},
                )

            assert res["status"] == "success", f"Expected G3 resume success, got: {res}"
            assert res["eof_reached"] is True
            assert res["pre_ocr_gate_passed"] is True
            assert res["resume_navigation"]["method"] == "pd_wrap_replay"
            assert res["resume_navigation"]["parent_line"] == 631
            assert res["resume_navigation"]["pd_from_parent"] == 53
            assert res["resume_navigation"]["advanced_steps"] == 1
            assert res["frames_captured_this_run"] == 4
            assert res["wrapped_pages_captured"] == 2

            # Verify pre-loop navigated via PD+Line without manual paging down
            mock_nav_wrap.assert_awaited_once()
            assert mock_nav_wrap.await_args.kwargs["parent_line"] == 631
            assert mock_nav_wrap.await_args.kwargs["pd_from_parent"] == 53
            assert mock_nav_wrap.await_args.kwargs["advance_steps_after_lock"] == 1

            # Verify unified PageDown wrap stepping was used for L631+PD54 -> L631+PD55 -> exit wrap
            assert mock_pd_wrap.await_count >= 2

            # Verify persisted frames in SQLite carry exact L631+PD54 & L631+PD55 wrap telemetry
            saved = db.get_frames(pid, include_boxes=False)
            new_frames = saved[-4:]
            assert new_frames[0]["wrap_telemetry"]["gutter_badge"] == "L631+PD54"
            assert new_frames[1]["wrap_telemetry"]["gutter_badge"] == "L631+PD55"
            assert new_frames[2]["wrap_telemetry"] is None  # Normal gutter resumed cleanly at L632
            assert new_frames[3]["bottom_line"] == 909
        finally:
            db.DB_PATH = orig_db
            state.FRAMES_DIR = orig_frames_dir
            state.captured_frames.clear()
            state.captured_frames.update(orig_cf)
            state.document_lines.clear()
            state.document_lines.update(orig_dl)
            state.orchestration_state.clear()
            state.orchestration_state.update(orig_orch)
            state.latest_telemetry.clear()
            state.latest_telemetry.update(orig_tel)
            state.latest_alignment_status.clear()
            state.latest_alignment_status.update(orig_align)
            state.capture_loop_running = orig_running

    asyncio.run(_run())


def test_real_insuranceapp_part7_db_and_source_png_wrap_telemetry():
    """
    Read-only validation against the real InsuranceApp_impact_part7 SQLite records and actual
    saved zero-gutter wrap PNG on disk (if present) to verify real-world anchor extraction
    and monotonic `L631+PD1..PD579` addressing.
    """
    import pytest
    import cv2
    from services import state
    from ocr_engine import detect_line_wrap_state

    projs = db.get_projects()
    p7 = next((p for p in projs if "insuranceapp_impact_part7" in str(p.get("name") or "").lower()), None)
    if not p7:
        pytest.skip("Real InsuranceApp_impact_part7 project not present in local DB")

    frames = db.get_frames(p7["id"], include_boxes=False)
    if len(frames) < 627:
        pytest.skip("InsuranceApp_impact_part7 has fewer than 627 frames")

    enrich_frames_with_wrap_telemetry(
        frames,
        target_total_lines=int(p7.get("target_total_lines") or 909),
        declared_part_chars=int(p7.get("declared_part_chars") or 0),
    )

    # Normal gutter frame before wrap has no zero-gutter overlay
    assert frames[46]["wrap_telemetry"] is None
    # First & mid & last Line 631 wrap frames are monotonically addressed
    assert frames[47]["wrap_telemetry"]["gutter_badge"] == "L631+PD1"
    assert frames[99]["wrap_telemetry"]["gutter_badge"] == "L631+PD53"
    assert frames[626]["wrap_telemetry"]["gutter_badge"] == "L631+PD579"

    # Any leaked >909 frames are strictly clamped <= 909
    for f in frames[641:]:
        wt = f.get("wrap_telemetry")
        if wt and wt.get("is_zero_gutter"):
            assert wt["parent_line"] <= int(p7.get("target_total_lines") or 909)

    # Verify real Part 7 zero-gutter PNG yields real text anchors for Stage 3 anchor-lock
    sample_fn = str(frames[47].get("filename") or "")
    sample_path = state.FRAMES_DIR / sample_fn
    if sample_path.exists():
        img = cv2.imread(str(sample_path))
        assert img is not None
        ws = detect_line_wrap_state(img, dpi_factor=1.0)
        assert ws["gutter_count"] == 0
        assert ws["content_row_count"] >= 10
        assert len(str(ws.get("top_text_anchor") or "").strip()) >= 8
        assert len(str(ws.get("bottom_text_anchor") or "").strip()) >= 8

