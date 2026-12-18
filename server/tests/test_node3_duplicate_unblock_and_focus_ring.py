"""
Regression tests for the 5-link P2 Node 3 duplicate-capture infinite loop fix:
  1. Teams' 2px saturated outer focus-ring border (e.g. orange frame at x=33..34, y=297..298)
     must be masked out in `detect_editor_gutter_geometry`, surfaced via `has_outer_focus_ring`
     and `detect_editor_outer_focus_ring_cv`, and never blind `find_gutter_numbers_cluster` to (0, 0).
     Single-digit top gutter lines (1..9) skipped by DBNet must also be recovered accurately.
  2. `navigate_to_target_top_line` must proactively tap inside the center editor code body
     on Attempt 1 whenever the outer focus ring is detected (clearing container focus before keys).
  3. `FrameAcquireNode` (Node 3) must attempt ONE inline refocus + forward-progress scroll to
     unblock a duplicate capture cleanly when `expected_top > 1`, while still refusing to save
     redundant frames if the screen remains unchanged.
  4. `TroubleshootingRecoveryNode` (Node T) must force inner-editor refocus + forward navigation on
     duplicate/stall triggers (even when `aligned_top == 0`) and NEVER return `recovered=True`
     if the editor viewport did not actually advance.
  5. `run_continuous_capture_loop_worker` must NEVER reset `consecutive_recovery_attempts = 0`
     inside Node T's branch, guaranteeing `dup_limit = 3` strictly bounds any un-advanced loop.
"""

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

import ocr_engine
from dag_nodes.base import DagBlackboard
from dag_nodes.frame_acquire_node import FrameAcquireNode
from dag_nodes.troubleshooting_recovery_node import TroubleshootingRecoveryNode
from services import adb_service, state

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures" / "wrapped_multipage"
STORAGE_FRAMES_DIR = SERVER_DIR / "storage" / "frames"


def _load_page1_png_bytes() -> bytes:
    candidates = [
        STORAGE_FRAMES_DIR / "frame_00001_00020_20261218_010806_147.png",
        FIXTURES_DIR / "normal_page1_3digit_1280x1024.png",
    ]
    for p in candidates:
        if p.exists():
            return p.read_bytes()
    pytest.skip("Page 1 PNG fixture not present locally")


def _paint_orange_focus_ring(png_bytes: bytes) -> bytes:
    """Draws Teams' exact 2px orange outer focus ring (x=33..34, y=297..298) onto a 1280x1024 frame."""
    img = cv2.imdecode(np.frombuffer(png_bytes, np.uint8), cv2.IMREAD_COLOR)
    assert img is not None
    h, w = img.shape[:2]
    # BGR orange matching live Teams WebView focus outline
    orange_bgr = (30, 128, 250)
    img[297:min(h, 889), 33:35] = orange_bgr
    img[297:299, 33:min(w - 30, 1248)] = orange_bgr
    ok, buf = cv2.imencode(".png", img)
    assert ok
    return buf.tobytes()


def _make_distinct_page2_png(base_png_bytes: bytes) -> bytes:
    """Produces a visibly shifted dark-mode editor PNG with clearly distinct editor body pixels."""
    img = cv2.imdecode(np.frombuffer(base_png_bytes, np.uint8), cv2.IMREAD_COLOR)
    assert img is not None
    h, w = img.shape[:2]
    # Fill editor body with distinct synthetic dark-mode code lines so viewport_hash and MAD differ starkly
    img[305:min(h - 140, 880), 110:min(w - 40, 1180)] = (31, 31, 31)
    for idx in range(16):
        y = 330 + idx * 32
        if y < h - 150:
            cv2.putText(
                img,
                f"export const page2Line_{21 + idx} = 'UNBLOCKED_SCROLL_PAGE_2_{idx}';",
                (120, y),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.55,
                (190, 210, 230),
                1,
            )
    ok, buf = cv2.imencode(".png", img)
    assert ok
    return buf.tobytes()


@pytest.fixture
def isolated_state(tmp_path):
    orig_frames_dir = state.FRAMES_DIR
    orig_captured = copy.deepcopy(state.captured_frames)
    orig_doc = copy.deepcopy(state.document_lines)
    orig_orch = copy.deepcopy(state.orchestration_state)
    orig_dag = copy.deepcopy(state.dag_state)
    orig_telemetry = copy.deepcopy(state.latest_telemetry)
    orig_loop = state.capture_loop_running

    frames_dir = tmp_path / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    state.FRAMES_DIR = frames_dir
    state.captured_frames.clear()
    state.document_lines.clear()
    state.orchestration_state["character_tracking_mode"] = False
    state.orchestration_state["character_tracking_line"] = 0
    state.orchestration_state["auto_resume_pending"] = False
    state.orchestration_state["consecutive_duplicate_captures"] = 0
    state.orchestration_state["manual_attention_required"] = False
    state.orchestration_state["halt_reason"] = ""
    state.dag_state.setdefault("nodes", {}).setdefault("frame_ocr", {})["character_tracking_mode"] = False
    state.dag_state["nodes"].setdefault("frame_acquire", {})
    state.dag_state["nodes"].setdefault("troubleshoot_recovery", {})

    try:
        yield frames_dir
    finally:
        state.FRAMES_DIR = orig_frames_dir
        state.captured_frames.clear()
        state.captured_frames.update(orig_captured)
        state.document_lines.clear()
        state.document_lines.update(orig_doc)
        state.orchestration_state.clear()
        state.orchestration_state.update(orig_orch)
        state.dag_state.clear()
        state.dag_state.update(orig_dag)
        state.latest_telemetry.clear()
        state.latest_telemetry.update(orig_telemetry)
        state.capture_loop_running = orig_loop


def test_orange_outer_focus_ring_masked_and_gutter_recovered():
    """
    Teams' 2px orange outer container focus border at x=33..34 & y=297..298 must NOT
    blind detect_editor_gutter_geometry or find_gutter_numbers_cluster, and leading
    single-digit gutter lines 1..9 must be recovered accurately.
    """
    clean_bytes = _load_page1_png_bytes()
    ringed_bytes = _paint_orange_focus_ring(clean_bytes)

    clean_img = cv2.imdecode(np.frombuffer(clean_bytes, np.uint8), cv2.IMREAD_COLOR)
    ringed_img = cv2.imdecode(np.frombuffer(ringed_bytes, np.uint8), cv2.IMREAD_COLOR)

    ring_clean = ocr_engine.detect_editor_outer_focus_ring_cv(clean_img)
    ring_hit = ocr_engine.detect_editor_outer_focus_ring_cv(ringed_img)
    assert ring_clean["detected"] is False
    assert ring_hit["detected"] is True
    assert 33 in ring_hit["border_cols"] or 34 in ring_hit["border_cols"]

    geom_clean = ocr_engine.detect_editor_gutter_geometry(clean_img, 1.0, 1.0)
    geom_ring = ocr_engine.detect_editor_gutter_geometry(ringed_img, 1.0, 1.0)
    assert geom_clean["has_gutter_column"] is True
    assert geom_clean["has_outer_focus_ring"] is False
    assert geom_ring["has_gutter_column"] is True
    assert geom_ring["has_outer_focus_ring"] is True
    assert abs(geom_ring["gutter_right"] - geom_clean["gutter_right"]) <= 2

    g_clean = ocr_engine.find_gutter_numbers_cluster(clean_img)
    g_ring = ocr_engine.find_gutter_numbers_cluster(ringed_img)
    assert len(g_clean) >= 15 and g_clean[0][1] == 1
    assert len(g_ring) >= 15 and g_ring[0][1] == 1
    assert g_ring[-1][1] == g_clean[-1][1]

    # Also verify the real captured stuck frame on disk if present
    live_stuck = STORAGE_FRAMES_DIR / "dag_node3_capture_temp.png"
    if live_stuck.exists():
        stuck_img = cv2.imread(str(live_stuck))
        if stuck_img is not None and ocr_engine.detect_editor_outer_focus_ring_cv(stuck_img)["detected"]:
            stuck_geom = ocr_engine.detect_editor_gutter_geometry(stuck_img, 1.0, 1.0)
            assert stuck_geom["has_gutter_column"] is True
            assert stuck_geom["has_outer_focus_ring"] is True
            t_det, b_det = ocr_engine.fast_detect_gutter_bounds(stuck_img)
            assert t_det == 1 and b_det >= 18


def test_navigate_to_target_top_line_proactively_clears_outer_focus_ring(isolated_state):
    """
    When Teams' outer focus ring is present on Attempt 1, navigate_to_target_top_line must
    immediately tap inside the center editor code body BEFORE dispatching arrow keys so
    CodeMirror regains caret focus and scrolls on the very first attempt.
    """
    clean_p1 = _load_page1_png_bytes()
    ringed_p1 = _paint_orange_focus_ring(clean_p1)
    page2_png = _make_distinct_page2_png(clean_p1)

    snaps = [ringed_p1, page2_png]
    snap_idx = {"i": 0}

    async def fake_cap(*args, **kwargs):
        i = min(snap_idx["i"], len(snaps) - 1)
        snap_idx["i"] += 1
        return snaps[i]

    adb_cmds = []

    async def fake_adb(cmd, serial=None, timeout=5.0):
        adb_cmds.append(cmd)
        return ""

    det_calls = {"i": 0}

    def fake_detect_top(im, target_top=None, dpi_factor=1.0):
        det_calls["i"] += 1
        if det_calls["i"] == 1:
            g = [(316 + k * 27, 1 + k) for k in range(20)]
            return 1, {"gutter": g, "bottom_gutter_line": 20, "avg_pitch": 27.0, "effective_top_row_y": 316.0}
        g2 = [(316 + k * 27, 21 + k) for k in range(20)]
        return 21, {"gutter": g2, "bottom_gutter_line": 40, "avg_pitch": 27.0, "effective_top_row_y": 316.0}

    async def _run():
        with patch.object(adb_service, "get_active_adb_serial", AsyncMock(return_value="pixel_8_live")), \
             patch.object(adb_service, "detect_external_display_id", AsyncMock(return_value=10)), \
             patch.object(adb_service, "fetch_current_display_dpi_factor", AsyncMock(return_value=(1.0, 160))), \
             patch.object(adb_service, "capture_external_screenshot", side_effect=fake_cap), \
             patch.object(adb_service, "run_adb_shell", side_effect=fake_adb), \
             patch.object(adb_service, "dismiss_keyboard", AsyncMock(return_value=None)), \
             patch.object(adb_service, "resolve_and_dismiss_mini_modals", AsyncMock(return_value={"detected": False})), \
             patch.object(ocr_engine, "detect_top_line_from_image", side_effect=fake_detect_top):
            return await adb_service.navigate_to_target_top_line(
                target_top=21,
                serial="pixel_8_live",
                display_id=10,
                current_top=1,
                current_bottom=20,
                max_attempts=4,
                caller_node="frame_acquire",
            )

    res = asyncio.run(_run())
    assert res["reached"] is True
    assert res["actual_top"] == 21
    tap_idx = next((idx for idx, c in enumerate(adb_cmds) if " tap " in c), -1)
    key_idx = next((idx for idx, c in enumerate(adb_cmds) if " keyevent " in c), -1)
    assert tap_idx != -1, f"Expected proactive inner-editor tap to clear focus ring, got cmds={adb_cmds}"
    assert key_idx != -1 and tap_idx < key_idx, f"Tap must precede keyevent! cmds={adb_cmds}"
    assert any("cleared Teams outer focus ring" in a for a in res.get("actions_taken", []))


def test_frame_acquire_inline_duplicate_unblock_and_safety_guard(isolated_state):
    """
    FrameAcquireNode must unblock a stuck duplicate capture via ONE inline refocus + scroll
    and save the newly advanced page cleanly — while still blocking and refusing to save if
    the viewport genuinely failed to move.
    """
    import dag_nodes.frame_acquire_node as m_n3
    import db

    p1_bytes = _load_page1_png_bytes()
    p1_ringed = _paint_orange_focus_ring(p1_bytes)
    p2_bytes = _make_distinct_page2_png(p1_bytes)

    p1_fid = "frame_00001_00020_prev"
    p1_file = isolated_state / f"{p1_fid}.png"
    p1_file.write_bytes(p1_bytes)

    existing_rows = [
        {
            "frame_id": p1_fid,
            "filename": f"{p1_fid}.png",
            "top_line": 1,
            "bottom_line": 20,
            "page_index": 1,
            "status": "processed",
        }
    ]
    state.captured_frames[p1_fid] = dict(existing_rows[0])
    for ln in range(1, 21):
        state.document_lines[ln] = state.MasterLine(f"line_{ln}", line_number=ln, frame_id=p1_fid)

    # Case A: Inline duplicate-unblock succeeds -> FrameAcquireNode saves Page 2 (21..40) cleanly!
    n3 = FrameAcquireNode()
    bb_ok = DagBlackboard(
        active_serial="pixel_8_live",
        display_id=10,
        project_id="proj_dup_test",
        payload={"fast_loop": True},
        config={"fast_mode": True, "settle_delay_ms": 0, "recover_gutter_range": True},
    )

    async def _run_case(nav_return_dict):
        with patch.object(m_n3, "get_active_adb_serial", AsyncMock(return_value="pixel_8_live")), \
             patch.object(m_n3, "detect_external_display_id", AsyncMock(return_value=10)), \
             patch.object(m_n3, "fetch_current_display_dpi_factor", AsyncMock(return_value=(1.0, 160))), \
             patch.object(m_n3, "capture_external_screenshot", AsyncMock(return_value=p1_ringed)), \
             patch.object(m_n3, "resolve_and_dismiss_mini_modals", AsyncMock(return_value={"detected": False})), \
             patch.object(m_n3, "run_adb_shell", AsyncMock(return_value="")), \
             patch.object(m_n3, "dismiss_keyboard", AsyncMock(return_value=None)), \
             patch.object(m_n3, "navigate_to_target_top_line", AsyncMock(return_value=nav_return_dict)), \
             patch.object(state, "detect_gutter_bounds_in_process", AsyncMock(return_value=(0, 0))), \
             patch.object(state, "get_next_expected_top_line", return_value=21), \
             patch.object(state.ws_manager, "broadcast", AsyncMock(return_value=None)), \
             patch.object(db, "get_frames", return_value=existing_rows), \
             patch.object(db, "save_frame", return_value=None), \
             patch.object(ocr_engine, "detect_editor_outer_focus_ring_cv", return_value={"detected": False, "border_cols": [], "border_rows": []}), \
             patch("services.adb_service._detect_floating_teams_window_cv", return_value=None):
            return await n3.execute_core(bb_ok)

    res_ok = asyncio.run(
        _run_case(
            {
                "status": "ok",
                "reached": True,
                "actual_top": 21,
                "actual_bottom": 40,
                "snapshot_bytes": p2_bytes,
            }
        )
    )
    assert res_ok.status == "success", f"Expected inline duplicate-unblock success, got {res_ok}"
    assert res_ok.data.get("top_line") == 21 and res_ok.data.get("bottom_line") == 40
    assert len(state.captured_frames) == 2

    # Case B: Viewport stays frozen even after inline scroll -> MUST still refuse to save redundant frame!
    bb_fail = DagBlackboard(
        active_serial="pixel_8_live",
        display_id=10,
        project_id="proj_dup_test",
        payload={"fast_loop": True},
        config={"fast_mode": True, "settle_delay_ms": 0, "recover_gutter_range": True},
    )

    async def _run_frozen():
        with patch.object(m_n3, "get_active_adb_serial", AsyncMock(return_value="pixel_8_live")), \
             patch.object(m_n3, "detect_external_display_id", AsyncMock(return_value=10)), \
             patch.object(m_n3, "fetch_current_display_dpi_factor", AsyncMock(return_value=(1.0, 160))), \
             patch.object(m_n3, "capture_external_screenshot", AsyncMock(return_value=p1_ringed)), \
             patch.object(m_n3, "resolve_and_dismiss_mini_modals", AsyncMock(return_value={"detected": False})), \
             patch.object(m_n3, "run_adb_shell", AsyncMock(return_value="")), \
             patch.object(m_n3, "dismiss_keyboard", AsyncMock(return_value=None)), \
             patch.object(
                 m_n3,
                 "navigate_to_target_top_line",
                 AsyncMock(return_value={"status": "error", "reached": False, "actual_top": 1, "actual_bottom": 20, "snapshot_bytes": p1_ringed}),
             ), \
             patch.object(state, "detect_gutter_bounds_in_process", AsyncMock(return_value=(0, 0))), \
             patch.object(state, "get_next_expected_top_line", return_value=21), \
             patch.object(state.ws_manager, "broadcast", AsyncMock(return_value=None)), \
             patch.object(db, "get_frames", return_value=existing_rows), \
             patch.object(db, "save_frame", return_value=None), \
             patch.object(ocr_engine, "detect_editor_outer_focus_ring_cv", return_value={"detected": False, "border_cols": [], "border_rows": []}), \
             patch("services.adb_service._detect_floating_teams_window_cv", return_value=None):
            return await n3.execute_core(bb_fail)

    res_fail = asyncio.run(_run_frozen())
    assert res_fail.status == "error"
    assert res_fail.data.get("duplicate_blocked") is True
    assert len(state.captured_frames) == 2  # Did NOT save a 3rd redundant frame


def test_troubleshooting_node_refuses_recovered_true_when_duplicate_viewport_stalled(isolated_state):
    """
    When triggered by a Duplicate/unchanged capture block, TroubleshootingRecoveryNode MUST
    attempt inner-editor refocus + forward navigation (even when aligned_top == 0) and MUST
    return recovered=False (status='error') if the editor viewport did not actually advance!
    """
    import dag_nodes.troubleshooting_recovery_node as m_nt

    p1_bytes = _load_page1_png_bytes()
    p1_ringed = _paint_orange_focus_ring(p1_bytes)

    nav_mock = AsyncMock(
        return_value={
            "status": "error",
            "reached": False,
            "actual_top": 0,
            "actual_bottom": 0,
            "snapshot_bytes": p1_ringed,
        }
    )
    adb_mock = AsyncMock(return_value="")

    fake_health_zero = {
        "tracking_in_effect": True,
        "line_tracking_active": False,
        "content_tracking_active": True,
        "has_outer_focus_ring": True,
        "gutter_count": 0,
        "top_line": 0,
        "bottom_line": 0,
        "content_row_count": 12,
        "mean_luminance": 32.0,
        "body_std": 28.0,
        "blank_white_desktop": False,
        "auth_suspected": False,
        "window_unmaximized": False,
        "gutter_clipped": False,
        "maximize_button": None,
        "floating_window_info": None,
        "auth_eval": {"detected": False, "auth_type": "none"},
        "reason": "Wrapped content tracking active (12 dark-mode code rows, 0 gutter lines)",
    }

    nt = TroubleshootingRecoveryNode()
    bb = DagBlackboard(
        active_serial="pixel_8_live",
        display_id=10,
        project_id="proj_dup_test",
        current_image_bytes=p1_ringed,
        payload={
            "trigger_source": "frame_acquire",
            "trigger_reason": "Duplicate/unchanged capture blocked in FrameAcquireNode (MAD=0.25)",
            "expected_top": 21,
        },
        config={"restore_editor_surface": False, "check_phone_corporate_portal": False},
    )

    async def _run():
        with patch.object(m_nt, "get_active_adb_serial", AsyncMock(return_value="pixel_8_live")), \
             patch.object(m_nt, "detect_external_display_id", AsyncMock(return_value=10)), \
             patch.object(m_nt, "fetch_current_display_dpi_factor", AsyncMock(return_value=(1.0, 160))), \
             patch.object(m_nt, "capture_external_screenshot", AsyncMock(return_value=p1_ringed)), \
             patch.object(m_nt, "evaluate_tracking_health", AsyncMock(return_value=dict(fake_health_zero))), \
             patch.object(m_nt, "navigate_to_target_top_line", nav_mock), \
             patch.object(m_nt, "run_adb_shell", adb_mock), \
             patch.object(m_nt, "dismiss_keyboard", AsyncMock(return_value=None)), \
             patch.object(state.ws_manager, "broadcast", AsyncMock(return_value=None)):
            return await nt.execute_core(bb)

    res = asyncio.run(_run())
    assert nav_mock.await_count == 1, "Node T Step 5 must still navigate on duplicate trigger even when aligned_top == 0!"
    assert nav_mock.await_args.kwargs.get("require_forward_progress") is True
    assert any(" tap " in str(c.args[0]) for c in adb_mock.await_args_list), "Node T Step 5 must tap inner editor body!"
    assert res.status == "error", f"Node T must NOT return success when duplicate viewport never moved! got {res}"
    assert res.data.get("recovered") is False


def test_capture_loop_bounds_repeated_duplicate_blocks_even_if_node_t_claims_recovered(isolated_state):
    """
    Verifies run_continuous_capture_loop_worker NEVER resets consecutive_recovery_attempts inside
    Node T's branch, so repeated duplicate blocks strictly stop after dup_limit=3 instead of
    spinning 441+ iterations forever.
    """
    import routers.dag_helpers as dh

    cycle_calls = {"n": 0}
    tr_calls = {"n": 0}

    async def fake_capture_cycle(serial=None):
        cycle_calls["n"] += 1
        if cycle_calls["n"] > 10:
            state.capture_loop_running = False
        return {
            "status": "error",
            "node_id": "frame_acquire",
            "error": "Duplicate/unchanged capture blocked in FrameAcquireNode (MAD=0.25)",
            "result": {"duplicate_blocked": True},
        }

    async def fake_run_node_safe(node_id, payload=None):
        if node_id == "troubleshoot_recovery":
            tr_calls["n"] += 1
            return {
                "status": "success",
                "message": "Simulated recovery",
                "data": {"recovered": True},
            }
        return {"status": "success", "data": {}}

    async def _run():
        state.capture_loop_running = True
        state.latest_telemetry["target_total_lines"] = 1000
        state.dag_state.setdefault("groups", {}).setdefault("initialize", {})["status"] = "completed"
        state.dag_state.setdefault("nodes", {}).setdefault("init_end", {})["total_lines"] = 1000
        state.dag_state.setdefault("nodes", {}).setdefault("reset_home", {})["verified"] = True
        fake_env = AsyncMock(return_value={"status": "success", "serial": "pixel_8_live", "display_id": 10})
        orig_get_orch_attr = dh._get_orch_attr

        def _hermetic_orch_attr(name, default=None):
            if name == "resolve_and_enforce_dag_device_environment":
                return fake_env
            return orig_get_orch_attr(name, default)

        with patch.object(dh, "_get_orch_attr", side_effect=_hermetic_orch_attr), \
             patch.object(dh, "resolve_and_enforce_dag_device_environment", fake_env), \
             patch.object(dh, "get_active_adb_serial", AsyncMock(return_value="pixel_8_live")), \
             patch.object(dh, "detect_external_display_id", AsyncMock(return_value=10)), \
             patch.object(dh, "assert_markdown_open", AsyncMock(return_value=(True, 10, ""))), \
             patch.object(dh, "capture_external_screenshot", AsyncMock(return_value=b"")), \
             patch.object(dh, "align_viewport_for_auto_resume", AsyncMock(return_value={"status": "success", "expected_top": 21, "actual_top": 21})), \
             patch.object(dh, "execute_dag_group_capture_markdown", side_effect=fake_capture_cycle), \
             patch.object(dh, "_run_node_safe", side_effect=fake_run_node_safe), \
             patch.object(dh, "emit_dag_telemetry_event", AsyncMock(return_value=None)), \
             patch.object(state, "is_edge_connected", return_value=True), \
             patch.object(state, "get_next_expected_top_line", return_value=21), \
             patch.object(state, "record_diagnostics_trace_event", return_value=None), \
             patch.object(state.ws_manager, "broadcast", AsyncMock(return_value=None)), \
             patch.object(asyncio, "sleep", AsyncMock(return_value=None)):
            await dh.run_continuous_capture_loop_worker(serial="pixel_8_live")

    asyncio.run(_run())
    # Attempt 1, 2, 3 trigger Node T; Attempt 4 hits `consecutive_recovery_attempts > dup_limit (3)` and breaks!
    assert cycle_calls["n"] == 4, f"Expected loop to halt strictly after dup_limit=3 (4 calls), got {cycle_calls['n']}"
    assert tr_calls["n"] == 3, f"Expected exactly 3 Node T attempts before halt, got {tr_calls['n']}"
    assert state.orchestration_state.get("manual_attention_required") is True
