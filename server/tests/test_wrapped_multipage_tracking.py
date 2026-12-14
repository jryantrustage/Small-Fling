"""
Automated reproduction and regression test suite for multi-page wrapped markdown tracking
across OCR gutter geometry, viewport scroll navigation, and P2 DAG nodes 3–7.

Reproduces the exact production failure captured on Pixel 8 Pro (1280x1024) in InsuranceApp_impact_part7.md:
  1. Wrap onset frame (Ln 225..234 + 12 wrapped JSON rows below 234) previously fabricated fake lines 235..245.
  2. Mid-wrap 0-gutter frame with orange JSON digits '7,\\r\\n', '8,\\r\\n', '9,\\r\\n' at code col 0 (x=88)
     previously hallucinated gutter Ln 1..10, overwrote Page 1, and triggered a 20-minute 0-arrow deadlock loop.
"""

import asyncio
import contextlib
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
from dag_nodes.local_ai_ocr_node import LocalAiOcrNode
from dag_nodes.frame_ocr_node import FrameOcrNode
from dag_nodes.arrow_down_node import ArrowDownPagerNode
from dag_nodes.verification_trigger_node import VerificationTriggerNode
from services import state
from services import adb_service

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures" / "wrapped_multipage"
STORAGE_FRAMES_DIR = SERVER_DIR / "storage" / "frames"
_FIXTURE_STORAGE_FALLBACK = {
    "wrap_onset_225_234_1280x1024.png": "frame_00225_00245_20261213_071113_823.png",
    "wrap_cont_page1_0gutter_1280x1024.png": "frame_00245_00245_wrap0014_20261213_211018_527.png",
    "wrap_cont_page2_col0_digits_1280x1024.png": "dag_node3_capture_temp.png",
    "normal_page1_3digit_1280x1024.png": "frame_00001_00020_20261213_070358_635.png",
    "normal_5digit_1280x1024.png": "frame_10000_10021_20261209_212222_273.png",
    "normal_4digit_1920x1080.png": "frame_00114_00136_20261022_153626_524.png",
}


def _fixture_path(name: str) -> Path:
    p = FIXTURES_DIR / name
    if p.exists():
        return p
    alt_name = _FIXTURE_STORAGE_FALLBACK.get(name)
    if alt_name:
        alt_p = STORAGE_FRAMES_DIR / alt_name
        if alt_p.exists():
            return alt_p
    pytest.skip(f"Real capture fixture not present locally: {name}")


def _stamp_clock_tick(png_bytes: bytes, tick_val: int) -> bytes:
    """Mutates the Android status bar clock region (y=8..36, x=16..180) without touching editor body."""
    img = cv2.imdecode(np.frombuffer(png_bytes, np.uint8), cv2.IMREAD_COLOR)
    assert img is not None
    cv2.rectangle(img, (16, 8), (180, 36), (0, 0, 0), -1)
    cv2.putText(img, f"9:{tick_val:02d}", (24, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
    ok, buf = cv2.imencode(".png", img)
    assert ok
    return buf.tobytes()


def test_real_captured_frames_gutter_and_wrap_geometry():
    """
    Reproduces all 3 live wrapped failure frames + 3 normal frames (3/4/5-digit, 1280x1024 & 1920x1080)
    and verifies canonical achromatic gutter geometry, 0-gutter classification, and zero fabricated lines.
    """
    # 1. Wrap onset frame (Ln 225..234 with 12 wrapped JSON rows below Ln 234)
    p_onset = _fixture_path("wrap_onset_225_234_1280x1024.png")
    img_onset = cv2.imread(str(p_onset))
    geom_onset = ocr_engine.detect_editor_gutter_geometry(img_onset, 1.0, 1.0)
    assert geom_onset["has_gutter_column"] is True
    assert 68 <= geom_onset["gutter_right"] <= 76
    assert geom_onset["code_left_x"] >= 86
    assert geom_onset["separator_width"] >= 10

    ws_onset = ocr_engine.worker_scan_image(str(p_onset))
    assert ws_onset["top_line"] == 225
    assert ws_onset["bottom_line"] == 234, f"Fabricated fake lines beyond 234: got bottom={ws_onset['bottom_line']}"
    assert len(ws_onset["lines"]) == 10
    assert ws_onset["is_wrapped_continuation"] is False
    assert ws_onset["is_bottom_wrapped"] is True
    assert ws_onset["bottom_wrapped_extra_rows"] >= 10
    assert ws_onset["lines"][-1]["line_number"] == 234
    assert ws_onset["lines"][-1]["is_wrapped"] is True
    assert '"raw":' in ws_onset["lines"][-1]["text"]

    wr_onset = ocr_engine.detect_line_wrap_state(img_onset, dpi_factor=1.375)
    assert wr_onset["is_wrapped_page"] is True
    assert wr_onset["is_bottom_wrapped"] is True
    assert wr_onset["wrapped_rows_below_last_gutter"] >= 10

    # 2. Mid-wrap 0-gutter page 1
    p_w1 = _fixture_path("wrap_cont_page1_0gutter_1280x1024.png")
    img_w1 = cv2.imread(str(p_w1))
    geom_w1 = ocr_engine.detect_editor_gutter_geometry(img_w1, 1.0, 1.0)
    assert geom_w1["has_gutter_column"] is False
    assert geom_w1["code_left_x"] == 88
    assert geom_w1["x_code_start"] <= 84  # Must not clip col 0 at x=88
    assert geom_w1["gx_ink_x2"] < 84
    assert ocr_engine.find_gutter_numbers_cluster(img_w1, dpi_factor=1.375) == []
    assert ocr_engine.fast_detect_gutter_bounds(img_w1, dpi_factor=1.375) == (0, 0)

    ws_w1 = ocr_engine.worker_scan_image(str(p_w1))
    assert ws_w1["gutter_count"] == 0
    assert ws_w1["is_wrapped_continuation"] is True
    assert ws_w1["is_bottom_wrapped"] is True
    assert len(ws_w1["lines"]) == 1
    assert ws_w1["lines"][0]["text"].startswith('\\"component')

    # 3. Exact 20-minute stall frame (0-gutter with orange '7,\\r\\n', '8,\\r\\n', '9,\\r\\n' at col 0 x=88)
    p_w2 = _fixture_path("wrap_cont_page2_col0_digits_1280x1024.png")
    img_w2 = cv2.imread(str(p_w2))
    geom_w2 = ocr_engine.detect_editor_gutter_geometry(img_w2, 1.0, 1.0)
    assert geom_w2["has_gutter_column"] is False
    assert geom_w2["code_left_x"] == 88
    assert ocr_engine.find_gutter_numbers_cluster(img_w2, dpi_factor=1.375) == []
    assert ocr_engine.fast_detect_gutter_bounds(img_w2, dpi_factor=1.375) == (0, 0)

    ws_w2 = ocr_engine.worker_scan_image(str(p_w2))
    assert ws_w2["gutter_count"] == 0, f"Hallucinated gutter digits from col-0 JSON: {ws_w2['top_line']}..{ws_w2['bottom_line']}"
    assert ws_w2["is_wrapped_continuation"] is True
    assert ws_w2["is_bottom_wrapped"] is True
    assert len(ws_w2["lines"]) == 1
    assert "gaCode" in ws_w2["lines"][0]["text"]

    # 4. Normal 3-digit, 5-digit (1280x1024), and 4-digit (1920x1080) frames stay 100% accurate
    for fname, exp_top, exp_bot in [
        ("normal_page1_3digit_1280x1024.png", 1, 20),
        ("normal_5digit_1280x1024.png", 10000, 10021),
        ("normal_4digit_1920x1080.png", 114, 136),
    ]:
        pf = _fixture_path(fname)
        im = cv2.imread(str(pf))
        gm = ocr_engine.detect_editor_gutter_geometry(im, 1.0, 1.0)
        assert gm["has_gutter_column"] is True, fname
        ws = ocr_engine.worker_scan_image(str(pf))
        assert ws["top_line"] == exp_top, fname
        assert ws["bottom_line"] == exp_bot, fname
        assert ws["is_wrapped_continuation"] is False, fname
        assert ws["is_bottom_wrapped"] is False, fname
        assert ws["bottom_wrapped_extra_rows"] == 0, fname


def test_editor_viewport_change_and_hash_invariance():
    """
    Verifies viewport change detection and hashing are completely immune to Android status bar clock ticks
    and blinking text carets while deterministically detecting real scrolled viewports.
    """
    p_w1 = _fixture_path("wrap_cont_page1_0gutter_1280x1024.png")
    p_w2 = _fixture_path("wrap_cont_page2_col0_digits_1280x1024.png")
    img1 = cv2.imread(str(p_w1))
    img2 = cv2.imread(str(p_w2))

    # Identical image
    changed_same, _ = ocr_engine.editor_viewport_changed(img2, img2)
    assert changed_same is False

    # Clock tick in Android status bar
    img2_clock = cv2.imdecode(np.frombuffer(_stamp_clock_tick(p_w2.read_bytes(), 42), np.uint8), cv2.IMREAD_COLOR)
    changed_clk, _ = ocr_engine.editor_viewport_changed(img2, img2_clock)
    assert changed_clk is False
    assert ocr_engine.compute_editor_viewport_hash(img2) == ocr_engine.compute_editor_viewport_hash(img2_clock)

    # Blinking 2x22px cursor caret inside editor body
    img2_caret = img2.copy()
    img2_caret[310:332, 120:122] = (240, 240, 240)
    changed_caret, meta_caret = ocr_engine.editor_viewport_changed(img2, img2_caret)
    assert changed_caret is False, f"Blinking caret falsely marked changed: {meta_caret}"

    # Actual scroll between wrapped pages 1 and 2
    changed_pages, meta_pages = ocr_engine.editor_viewport_changed(img1, img2)
    assert changed_pages is True
    assert meta_pages["changed_rows"] >= 15
    assert ocr_engine.compute_editor_viewport_hash(img1) != ocr_engine.compute_editor_viewport_hash(img2)


def test_locate_character_anchor_row_resists_repetitive_json():
    """
    Ensures repetitive JSON template fields ('parentCode: Medical', 'includeStates: FL', 'answerType: check')
    prefer multi-row contiguous consensus (including unique fields like Chronic Liver Disease / HC10)
    over a weak single-row match at k == 0.
    """
    # Anchor window from end of previous page: index 3 = r21 (bottom_anchor), index 4 = r22 (target_top_anchor)
    anchor_window = [
        '\\"text\\": \\"Chronic Depression\\",\\r\\n',
        '\\"includeStates\\": \\"FL\\",\\r\\n\\"answerType\\": \\"check\\",\\r\\n\\"displayOrder\\":',
        '7,\\r\\n\\"gaCode\\": \\"HC10\\"\\r\\n},\\r\\n{\\r\\n\\"code\\": \\"MedicalChk_ChronicLiver\\",\\r\\n',
        '\\"questionType\\": \\"component\\",\\r\\n\\"parentCode\\": \\"Medical\\",\\r\\n',
        '\\"text\\": \\"Chronic Liver Disease\\",\\r\\n\\"includeStates\\": \\"FL\\",\\r\\n',
        '',
    ]
    # Current screen scrolled by 20 rows so anchor_window[2..4] now sit at rows 1, 2, 3 (target_top_row_idx == 3)
    # while row 0 has a repeating generic JSON line that somewhat resembles anchor_window[4]
    fake_rows = [
        {"row_idx": 0, "y": 309, "text": '\\"text\\": \\"Chronic Brain\\",\\r\\n\\"includeStates\\": \\"FL\\",\\r\\n', "ink_px": 500},
        {"row_idx": 1, "y": 336, "text": '7,\\r\\n\\"gaCode\\": \\"HC10\\"\\r\\n},\\r\\n{\\r\\n\\"code\\": \\"MedicalChk_ChronicLiver\\",\\r\\n', "ink_px": 500},
        {"row_idx": 2, "y": 363, "text": '\\"questionType\\": \\"component\\",\\r\\n\\"parentCode\\": \\"Medical\\",\\r\\n', "ink_px": 500},
        {"row_idx": 3, "y": 390, "text": '\\"text\\": \\"Chronic Liver Disease\\",\\r\\n\\"includeStates\\": \\"FL\\",\\r\\n', "ink_px": 500},
        {"row_idx": 4, "y": 417, "text": '\\"answerType\\": \\"check\\",\\r\\n\\"displayOrder\\": 8,\\r\\n\\"gaCode\\": \\"HC08\\"', "ink_px": 500},
    ]
    dummy_img = np.zeros((1024, 1280, 3), dtype=np.uint8)
    with patch.object(ocr_engine, "extract_visual_editor_rows", return_value=fake_rows):
        res = ocr_engine.locate_character_anchor_row(
            dummy_img,
            bottom_anchor=anchor_window[3],
            target_top_anchor=anchor_window[4],
            bottom_anchor_window=anchor_window,
        )
    assert res["found"] is True
    assert res["target_top_row_idx"] == 3, f"Expected k=3 via multi-row consensus, got {res}"


def test_navigate_0gutter_never_accepts_unchanged_screen_and_forces_scroll():
    """
    Directly reproduces the adb_service.py:4845 0-arrow deadlock:
      - Case A: Screen stays unchanged on attempt 1 (e.g. caret traversal absorbed initial step) at wrap page 1
        (with clock tick!), then advances to the real next wrapped page (wrap page 2, whose row 0 is page 1's
        anchor+1 '"gaCode": "HC05"') after Down(20) keyevents -> MUST NOT return reached=True on attempt 1;
        MUST dispatch Down arrows and return reached=True only after viewport visually advances.
      - Case B: Screen remains frozen across all attempts (even with clock ticks) -> MUST return reached=False
        (never silently lie with reached=True and 0 arrows).
    """
    b_w1 = _fixture_path("wrap_cont_page1_0gutter_1280x1024.png").read_bytes()
    b_w2 = _fixture_path("wrap_cont_page2_col0_digits_1280x1024.png").read_bytes()

    async def _run_case_a():
        shell_cmds = []
        shot_idx = {"n": 0}

        async def _fake_shell(cmd, ser=None, timeout=5.0):
            shell_cmds.append(cmd)
            return ""

        async def _fake_capture(ser=None, max_cache_age_s=0.0, bypass_lock=True):
            shot_idx["n"] += 1
            # Attempt 1 sees unchanged b_w1 (with clock tick!); after Down(20) is dispatched, advances to real next page b_w2
            if any("keyevent" in c and "20" in c for c in shell_cmds):
                return b_w2
            return _stamp_clock_tick(b_w1, 10 + shot_idx["n"])

        with patch.object(adb_service, "get_active_adb_serial", AsyncMock(return_value="39101FDJH000XX")), \
             patch.object(adb_service, "detect_external_display_id", AsyncMock(return_value=2)), \
             patch.object(adb_service, "fetch_current_display_dpi_factor", AsyncMock(return_value=(1.375, 220))), \
             patch.object(adb_service, "dismiss_keyboard", AsyncMock(return_value=True)), \
             patch.object(adb_service, "resolve_and_dismiss_mini_modals", AsyncMock(return_value={"detected": False})), \
             patch.object(adb_service, "run_adb_shell", side_effect=_fake_shell), \
             patch.object(adb_service, "capture_external_screenshot", side_effect=_fake_capture):
            res = await adb_service.navigate_to_target_top_line(
                target_top=235,
                serial="39101FDJH000XX",
                display_id=2,
                use_page_keys=False,
                max_attempts=6,
                caller_node="arrow_down",
                character_tracking_mode=False,  # Even if caller forgot char_mode (exact production trigger!)
                character_tracking_line=234,
                pre_scroll_image_bytes=b_w1,
                require_forward_progress=True,
            )
            return res, shell_cmds

    res_a, cmds_a = asyncio.run(_run_case_a())
    assert res_a["reached"] is True, f"Expected advance after forced scroll: {res_a.get('actions_taken')}"
    assert res_a["character_tracking_mode"] is True
    assert res_a["arrows_pressed"] >= 20, f"Expected >=20 Down arrows, got {res_a['arrows_pressed']}"
    assert any("keyevent" in c and "20" in c for c in cmds_a)

    async def _run_case_b_frozen():
        shell_cmds = []
        tick = {"n": 0}

        async def _fake_shell(cmd, ser=None, timeout=5.0):
            shell_cmds.append(cmd)
            return ""

        async def _fake_capture(ser=None, max_cache_age_s=0.0, bypass_lock=True):
            tick["n"] += 1
            return _stamp_clock_tick(b_w2, 20 + tick["n"])

        with patch.object(adb_service, "get_active_adb_serial", AsyncMock(return_value="39101FDJH000XX")), \
             patch.object(adb_service, "detect_external_display_id", AsyncMock(return_value=2)), \
             patch.object(adb_service, "fetch_current_display_dpi_factor", AsyncMock(return_value=(1.375, 220))), \
             patch.object(adb_service, "dismiss_keyboard", AsyncMock(return_value=True)), \
             patch.object(adb_service, "resolve_and_dismiss_mini_modals", AsyncMock(return_value={"detected": False})), \
             patch.object(adb_service, "run_adb_shell", side_effect=_fake_shell), \
             patch.object(adb_service, "capture_external_screenshot", side_effect=_fake_capture):
            res = await adb_service.navigate_to_target_top_line(
                target_top=235,
                serial="39101FDJH000XX",
                display_id=2,
                use_page_keys=False,
                max_attempts=6,
                caller_node="arrow_down",
                character_tracking_mode=True,
                character_tracking_line=234,
                pre_scroll_image_bytes=b_w2,
                require_forward_progress=True,
            )
            return res, shell_cmds

    res_b, cmds_b = asyncio.run(_run_case_b_frozen())
    assert res_b["reached"] is False, f"Frozen screen must NEVER return reached=True: {res_b}"
    assert res_b["arrows_pressed"] >= 20
    assert any("tap" in c for c in cmds_b), "Expected editor refocus tap during repeated wrapped stall"


@pytest.fixture
def isolated_dag_state(tmp_path, monkeypatch):
    """Isolates global state and FRAMES_DIR so P2 pipeline tests never touch production DB or storage."""
    orig_frames_dir = state.FRAMES_DIR
    orig_captured = copy.deepcopy(state.captured_frames)
    orig_doc = copy.deepcopy(state.document_lines)
    orig_orch = copy.deepcopy(state.orchestration_state)
    orig_tel = copy.deepcopy(state.latest_telemetry)
    orig_dag = copy.deepcopy(state.dag_state)
    orig_align = copy.deepcopy(state.latest_alignment_status)
    orig_headless = getattr(state, "headless_mode", False)

    test_frames_dir = tmp_path / "frames"
    test_frames_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(state, "FRAMES_DIR", test_frames_dir)
    monkeypatch.setattr(state, "save_persisted_state", lambda *a, **kw: None)
    monkeypatch.setattr(state, "headless_mode", True)
    monkeypatch.setattr(state.ws_manager, "broadcast", AsyncMock(return_value=None))

    state.captured_frames.clear()
    state.document_lines.clear()
    state.orchestration_state.clear()
    state.orchestration_state.update({
        "status": "RUNNING",
        "top_line": 1,
        "bottom_line": 20,
        "next_target_top": 21,
        "page": 1,
        "viewport_lines": 20,
        "scroll_padding_lines": 4,
        "character_tracking_mode": False,
        "character_tracking_line": 0,
    })
    state.latest_telemetry.update({
        "current_top_line": 1,
        "current_bottom_line": 20,
        "current_page": 1,
        "target_total_lines": 925,
    })
    for nid in ("frame_acquire", "local_ai_ocr", "frame_ocr", "arrow_down", "verification_trigger"):
        state.dag_state.setdefault("nodes", {}).setdefault(nid, {})
        state.dag_state["nodes"][nid].update({"status": "idle", "error": None})

    try:
        yield test_frames_dir
    finally:
        state.FRAMES_DIR = orig_frames_dir
        state.captured_frames.clear()
        state.captured_frames.update(orig_captured)
        state.document_lines.clear()
        state.document_lines.update(orig_doc)
        state.orchestration_state.clear()
        state.orchestration_state.update(orig_orch)
        state.latest_telemetry.clear()
        state.latest_telemetry.update(orig_tel)
        state.dag_state.clear()
        state.dag_state.update(orig_dag)
        state.latest_alignment_status.clear()
        state.latest_alignment_status.update(orig_align)
        state.headless_mode = orig_headless


def test_p2_nodes_3_through_7_multipage_wrap_advances_and_protects_page1(isolated_dag_state):
    """
    Full end-to-end simulation of P2 Nodes 3 -> 4 -> 5 -> 6 -> 7 across:
      - Pre-existing Page 1 (Ln 1..20) + frontier at Ln 224
      - Cycle 1 (Wrap Onset): wrap_onset_225_234_1280x1024.png -> detects Ln 225..234, enters CharTrack Ln 234, scrolls Down
      - Cycle 2 (0-Gutter Page 1): wrap_cont_page1_0gutter_1280x1024.png -> appends to Ln 234, scrolls Down
      - Cycle 3 (0-Gutter Page 2 with col-0 digits 7,8,9): wrap_cont_page2_col0_digits_1280x1024.png
        -> does NOT hallucinate Ln 1..10, does NOT overwrite Page 1, appends 3rd chunk to Ln 234, scrolls Down
      - Cycle 4 (Frozen Display Stall): display refuses to move -> Node 6 raises RuntimeError instead of looping!
    """
    b_onset = _fixture_path("wrap_onset_225_234_1280x1024.png").read_bytes()
    b_w1 = _fixture_path("wrap_cont_page1_0gutter_1280x1024.png").read_bytes()
    b_w2 = _fixture_path("wrap_cont_page2_col0_digits_1280x1024.png").read_bytes()
    # Build a truly consecutive 4-page sequence of Line 234:
    #   Page 1 (b_onset): real wrap onset (Ln 225..234, 12 wrapped rows below 234)
    #   Page 2 (b_w1_seq): real 0-gutter wrap page 1 with b_onset's bottom rows (r22..r23) placed at r0..r1,
    #                      while preserving b_w1's real bottom rows (Hco5 / MedicalChk_AlcoholDrug) at r18..r23
    #   Page 3 (b_w2): 100% unmodified real wrap_cont_page2_col0_digits_1280x1024.png (exact 20-min stall frame!)
    #   Page 4 (b_w3): continuation after b_w2 with b_w2's r22..r23 cleanly placed at r0..r1 and bottom cleared
    _im_onset = cv2.imdecode(np.frombuffer(b_onset, np.uint8), cv2.IMREAD_COLOR)
    _im_w1 = cv2.imdecode(np.frombuffer(b_w1, np.uint8), cv2.IMREAD_COLOR)
    _im_w2 = cv2.imdecode(np.frombuffer(b_w2, np.uint8), cv2.IMREAD_COLOR)

    _im_w1_seq = _im_w1.copy()
    _im_w1_seq[297:351, 88:1240] = 31
    _im_w1_seq[297:351, 140:1240] = _im_onset[891:945, 140:1240]
    _, _buf_w1s = cv2.imencode(".png", _im_w1_seq)
    b_w1_seq = _buf_w1s.tobytes()

    _im_w3 = _im_w2.copy()
    _im_w3[297:955, 24:1256] = 31  # clear entire editor body including bottom r22..r23
    _im_w3[297:351, 140:1240] = _im_w2[891:945, 140:1240]  # move b_w2 r22..r23 cleanly to r0..r1
    _im_w3[351:621, 88:1240] = _im_w2[405:675, 88:1240]    # continuation rows below
    _, _buf_w3 = cv2.imencode(".png", _im_w3)
    b_w3 = _buf_w3.tobytes()

    # Seed verified Page 1 (Ln 1..20) and prior frontier frame (Ln 205..224)
    p1_fid = "frame_00001_00020_seed"
    state.captured_frames[p1_fid] = {
        "frame_id": p1_fid,
        "filename": f"{p1_fid}.png",
        "top_line": 1,
        "bottom_line": 20,
        "page_index": 1,
        "status": "processed",
        "content_hash": "seed_p1_hash",
        "viewport_hash": "seed_p1_vhash",
    }
    state.captured_frames["frame_00205_00224_seed"] = {
        "frame_id": "frame_00205_00224_seed",
        "filename": "frame_00205_00224_seed.png",
        "top_line": 205,
        "bottom_line": 224,
        "page_index": 2,
        "status": "processed",
        "content_hash": "seed_p2_hash",
        "viewport_hash": "seed_p2_vhash",
    }
    for ln in range(1, 21):
        state.document_lines[ln] = state.MasterLine(f"ORIGINAL_PAGE1_LINE_{ln}", line_number=ln, frame_id=p1_fid)
    state.document_lines[224] = state.MasterLine("ORIGINAL_LINE_224", line_number=224, frame_id="frame_00205_00224_seed")

    # Virtual display slides through: [b_onset, b_w1_seq, b_w2, b_w3]
    viewport_pages = [b_onset, b_w1_seq, b_w2, b_w3]
    display_state = {"idx": 0, "freeze_display": False, "arrow_batches": []}

    async def _mock_capture(ser=None, max_cache_age_s=0.0, bypass_lock=True):
        return viewport_pages[display_state["idx"]]

    async def _mock_dispatch_step(delta_lines, serial=None, display_id=None, method="arrow_down"):
        display_state["arrow_batches"].append(("dispatch", int(delta_lines)))
        if not display_state["freeze_display"] and display_state["idx"] + 1 < len(viewport_pages):
            display_state["idx"] += 1
        return {"status": "ok"}

    async def _mock_adb_shell(cmd, ser=None, timeout=5.0):
        if "keyevent" in cmd and "20" in cmd:
            display_state["arrow_batches"].append(("shell_down", cmd.count("20")))
            if not display_state["freeze_display"] and display_state["idx"] + 1 < len(viewport_pages):
                display_state["idx"] += 1
        return ""

    async def _run_pipeline():
        n3 = FrameAcquireNode()
        n4 = LocalAiOcrNode()
        n5 = FrameOcrNode()
        n6 = ArrowDownPagerNode()
        n7 = VerificationTriggerNode()

        import db as _db
        import dag_nodes.frame_acquire_node as _m_n3
        import dag_nodes.frame_ocr_node as _m_n5
        import dag_nodes.arrow_down_node as _m_n6
        import dag_nodes.verification_trigger_node as _m_n7
        import routers.orchestration as _m_orch

        patches = [
            patch.object(_db, "get_frames", side_effect=lambda pid: list(state.captured_frames.values())),
            patch.object(_db, "save_frame", lambda *a, **kw: None),
            patch.object(_db, "delete_frame", lambda *a, **kw: None),
            patch.object(_db, "get_active_project", return_value={"id": "proj_test", "target_total_lines": 925, "scroll_padding_lines": 4}),
            patch.object(_m_n3, "get_active_adb_serial", AsyncMock(return_value="39101FDJH000XX")),
            patch.object(_m_n3, "detect_external_display_id", AsyncMock(return_value=2)),
            patch.object(_m_n3, "fetch_current_display_dpi_factor", AsyncMock(return_value=(1.375, 220))),
            patch.object(_m_n3, "capture_external_screenshot", side_effect=_mock_capture),
            patch.object(_m_n3, "resolve_and_dismiss_mini_modals", AsyncMock(return_value={"detected": False})),
            patch.object(_m_n5, "get_active_adb_serial", AsyncMock(return_value="39101FDJH000XX")),
            patch.object(_m_n5, "detect_external_display_id", AsyncMock(return_value=2)),
            patch.object(_m_n5, "fetch_current_display_dpi_factor", AsyncMock(return_value=(1.375, 220))),
            patch.object(_m_n5, "capture_external_screenshot", side_effect=_mock_capture),
            patch.object(_m_n6, "get_active_adb_serial", AsyncMock(return_value="39101FDJH000XX")),
            patch.object(_m_n6, "detect_external_display_id", AsyncMock(return_value=2)),
            patch.object(_m_n6, "assert_markdown_open", AsyncMock(return_value=(True, "ok", {}))),
            patch.object(_m_n6, "dismiss_keyboard", AsyncMock(return_value=True)),
            patch.object(_m_n6, "dispatch_accelerated_viewport_step", side_effect=_mock_dispatch_step),
            patch.object(_m_n7, "get_active_adb_serial", AsyncMock(return_value="39101FDJH000XX")),
            patch.object(_m_n7, "detect_external_display_id", AsyncMock(return_value=2)),
            patch.object(_m_orch, "evaluate_node_5_decision", AsyncMock(return_value={"allowed": True, "prevented": False, "reasons": []})),
            patch.object(adb_service, "get_active_adb_serial", AsyncMock(return_value="39101FDJH000XX")),
            patch.object(adb_service, "detect_external_display_id", AsyncMock(return_value=2)),
            patch.object(adb_service, "fetch_current_display_dpi_factor", AsyncMock(return_value=(1.375, 220))),
            patch.object(adb_service, "dismiss_keyboard", AsyncMock(return_value=True)),
            patch.object(adb_service, "resolve_and_dismiss_mini_modals", AsyncMock(return_value={"detected": False})),
            patch.object(adb_service, "run_adb_shell", side_effect=_mock_adb_shell),
            patch.object(adb_service, "capture_external_screenshot", side_effect=_mock_capture),
        ]
        with contextlib.ExitStack() as stack:
            for p_obj in patches:
                stack.enter_context(p_obj)

            results = []
            for cycle_i in range(3):
                bb = DagBlackboard(
                    active_serial="39101FDJH000XX",
                    display_id=2,
                    project_id="proj_test",
                    payload={"fast_loop": True, "headless_mode": True},
                    config={"fast_loop": True, "headless_mode": True, "settle_delay_ms": 0},
                )
                r3 = await n3.execute_core(bb)
                r4 = await n4.execute_core(bb)
                r5 = await n5.execute_core(bb)
                r6 = await n6.execute_core(bb)
                r7 = await n7.execute_core(bb)
                results.append((r3, r4, r5, r6, r7))

            # Cycle 4: Freeze display at b_w2 and verify Node 6 refuses to report advanced=True!
            display_state["idx"] = 2
            display_state["freeze_display"] = True
            bb_stall = DagBlackboard(
                active_serial="39101FDJH000XX",
                display_id=2,
                project_id="proj_test",
                top_line=234,
                bottom_line=234,
                current_image_bytes=b_w2,
                latest_frame_bytes=b_w2,
                character_tracking_mode=True,
                character_tracking_line=234,
                payload={"fast_loop": True, "character_tracking_mode": True, "character_tracking_line": 234},
                config={"max_adjust_attempts": 5},
            )
            stall_err = None
            try:
                await n6.execute_core(bb_stall)
            except RuntimeError as ex:
                stall_err = str(ex)

            return results, stall_err

    results, stall_err = asyncio.run(_run_pipeline())

    # Cycle 1: Wrap Onset (Ln 225..234)
    _, _, r5_c1, r6_c1, r7_c1 = results[0]
    assert r5_c1.top_line == 225
    assert r5_c1.bottom_line == 234
    assert r5_c1.data["character_tracking_mode"] is True
    assert r5_c1.data["character_tracking_line"] == 234
    assert 235 not in state.document_lines, "Must NOT fabricate fake line 235 on wrap onset"
    assert r6_c1.data["reached"] is True and r6_c1.data["advanced"] is True
    assert r6_c1.data["step_count"] >= 20
    assert r7_c1.data["allowed"] is True

    # Cycle 2: 0-Gutter Wrapped Page 1
    _, _, r5_c2, r6_c2, r7_c2 = results[1]
    assert r5_c2.top_line == 234
    assert r5_c2.bottom_line == 234
    assert r5_c2.data["is_wrapped_continuation"] is True
    assert r5_c2.data["character_tracking_mode"] is True
    assert r6_c2.data["step_count"] >= 20
    assert r7_c2.data["allowed"] is True

    # Cycle 3: 0-Gutter Wrapped Page 2 (exact 20-minute stall screen with col-0 digits 7, 8, 9)
    _, _, r5_c3, r6_c3, r7_c3 = results[2]
    assert r5_c3.top_line == 234
    assert r5_c3.bottom_line == 234
    assert r5_c3.data["is_wrapped_continuation"] is True
    assert r6_c3.data["step_count"] >= 20
    assert r7_c3.data["allowed"] is True

    # Verify Page 1 and lines 1..20 were NEVER corrupted or overwritten
    assert p1_fid in state.captured_frames
    assert state.captured_frames[p1_fid]["top_line"] == 1
    assert state.captured_frames[p1_fid]["bottom_line"] == 20
    for ln in range(1, 21):
        assert str(state.document_lines[ln]) == f"ORIGINAL_PAGE1_LINE_{ln}", f"Page 1 line {ln} was overwritten!"

    # Verify Line 234 accumulated all 3 wrapped pages cleanly
    ln234 = state.document_lines[234]
    assert ln234.meta.get("wrapped_pages_count", 0) == 3, f"Expected 3 stitched pages on Ln 234, got {ln234.meta}"
    full_234 = str(ln234)
    assert '"raw":' in full_234
    assert "component" in full_234
    assert "gaCode" in full_234

    # Cycle 4: Frozen display MUST fail loudly instead of looping forever with 0 arrows
    assert stall_err is not None and ("stalled" in stall_err.lower() or "blocked" in stall_err.lower()), (
        f"Expected Node 6 to raise stall error on frozen display, got {stall_err!r}"
    )


def test_frame_ocr_monotonic_frontier_guard_blocks_page1_overwrite(isolated_dag_state):
    """
    Even if a frame unexpectedly shows genuine Page 1 gutter numbers (Ln 1..20) after the project
    has already reached frontier Ln 234, FrameOcrNode's Monotonic Frontier Guard must refuse to
    silently overwrite Page 1 and raise a frontier violation for recovery.
    """
    p_p1 = _fixture_path("normal_page1_3digit_1280x1024.png")
    p1_bytes = p_p1.read_bytes()

    state.captured_frames["frame_00001_00020_orig"] = {
        "frame_id": "frame_00001_00020_orig",
        "filename": "frame_00001_00020_orig.png",
        "top_line": 1,
        "bottom_line": 20,
        "page_index": 1,
        "status": "processed",
        "content_hash": "orig_p1_hash",
    }
    state.captured_frames["frame_00225_00234_orig"] = {
        "frame_id": "frame_00225_00234_orig",
        "filename": "frame_00225_00234_orig.png",
        "top_line": 225,
        "bottom_line": 234,
        "page_index": 12,
        "status": "processed",
        "content_hash": "orig_p12_hash",
    }
    state.document_lines[1] = state.MasterLine("PROTECTED_PAGE1_LINE1", line_number=1, frame_id="frame_00001_00020_orig")
    state.document_lines[234] = state.MasterLine("FRONTIER_LINE234", line_number=234, frame_id="frame_00225_00234_orig")

    temp_img = isolated_dag_state / "dag_node3_capture_temp.png"
    temp_img.write_bytes(p1_bytes)

    n5 = FrameOcrNode()
    bb = DagBlackboard(
        active_serial="mock_pixel_8",
        display_id=2,
        project_id="proj_test",
        current_image_path=temp_img,
        current_image_bytes=p1_bytes,
        payload={"fast_loop": True},
        config={"fast_loop": True, "recover_gutter_range": False},
    )

    import dag_nodes.frame_ocr_node as _m_n5

    async def _run():
        with patch.object(_m_n5, "get_active_adb_serial", AsyncMock(return_value="mock_pixel_8")), \
             patch.object(_m_n5, "detect_external_display_id", AsyncMock(return_value=2)), \
             patch.object(_m_n5, "fetch_current_display_dpi_factor", AsyncMock(return_value=(1.375, 220))):
            await n5.execute_core(bb)

    with pytest.raises(RuntimeError, match="frontier violation"):
        asyncio.run(_run())

    assert str(state.document_lines[1]) == "PROTECTED_PAGE1_LINE1"
    assert state.captured_frames["frame_00001_00020_orig"]["content_hash"] == "orig_p1_hash"
