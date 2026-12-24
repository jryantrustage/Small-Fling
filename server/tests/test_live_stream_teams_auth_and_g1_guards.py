"""
Regression tests for:
1. Live Desktop MJPEG stream resilience (`mjpeg_stream_generator` survives transient errors/timeouts)
   and `/api/device/stream` anti-buffering/no-cache headers.
2. Teams Biometric/Fingerprint Escape (`keyevent 111`) + Dark Mode Desktop PIN detection +
   cross-display `detect_auth_screen_type` even when `screen_img` is a dark Teams screen,
   while strictly preserving Safe Mode (`AUTO_ENTER_PIN=False`) and 1213/2992 separation.
3. G1 `scan_bundle_map_pages` pre-capture folder-view & Teams-PIN guards and
   `PartMetadataScanNode` protection against overwriting valid bundle maps on auth failure.
"""
import asyncio
import json
import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import cv2
import numpy as np
import pytest

SERVER_DIR = Path(__file__).resolve().parents[1]
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))


def _make_dark_desktop_img(w: int = 1280, h: int = 1024, val: int = 24) -> np.ndarray:
    return np.full((h, w, 3), val, dtype=np.uint8)


def _encode_png(img: np.ndarray) -> bytes:
    ok, buf = cv2.imencode(".png", img)
    assert ok
    return buf.tobytes()


# ---------------------------------------------------------------------------
# 1. Live Desktop MJPEG Stream Resilience & Headers
# ---------------------------------------------------------------------------

def test_mjpeg_stream_generator_survives_transient_errors():
    from services import adb_service

    call_count = 0
    fake_jpg = b"\xff\xd8\xff\xe0FAKEJPEG\xff\xd9"

    async def fake_capture_screen(*args, **kwargs):
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            raise RuntimeError("transient ADB socket blip")
        return fake_jpg

    async def _collect():
        frames = []
        with patch.object(adb_service, "capture_screen", side_effect=fake_capture_screen):
            gen = adb_service.mjpeg_stream_generator(mode="desktop", serial="dev1", fps=5.0)
            async for chunk in gen:
                frames.append(chunk)
                if len(frames) >= 2:
                    await gen.aclose()
                    break
        return frames

    frames = asyncio.run(_collect())
    assert len(frames) == 2
    assert call_count >= 3
    assert b"Content-Type: image/jpeg" in frames[0]
    assert fake_jpg in frames[0]


def test_device_stream_endpoint_sets_nocache_and_nobuffer_headers():
    from routers import device as device_router
    from services import adb_service

    async def _empty_gen(*args, **kwargs):
        if False:
            yield b""

    async def _call():
        with patch.object(adb_service, "mjpeg_stream_generator", side_effect=_empty_gen):
            return await device_router.device_stream_endpoint(mode="desktop", serial=None, fps=2.0, quality=75, max_dim=960)

    resp = asyncio.run(_call())
    assert "no-store" in resp.headers.get("cache-control", "").lower()
    assert resp.headers.get("x-accel-buffering") == "no"
    assert resp.headers.get("pragma") == "no-cache"


# ---------------------------------------------------------------------------
# 2. Dark Mode Desktop Teams PIN / Biometric Detection & Escape Handling
# ---------------------------------------------------------------------------

def test_detect_teams_auth_supports_dark_mode_desktop_pin_when_allowed():
    from services import adb_service

    dark_img = _make_dark_desktop_img(1280, 1024, val=26)
    fake_ocr_tokens = [
        ([[100, 40], [220, 40], [220, 75], [100, 75]], "Teams", 0.99),
        ([[420, 320], [860, 320], [860, 360], [420, 360]], "Managed by your organization", 0.98),
        ([[480, 420], [780, 420], [780, 460], [480, 460]], "Enter your PIN", 0.99),
        ([[600, 680], [680, 680], [680, 720], [600, 720]], "OK", 0.99),
    ]

    with patch("ocr_engine.find_gutter_numbers_cluster", return_value=[]), patch(
        "ocr_engine.get_rapid_ocr", return_value=lambda _im: (fake_ocr_tokens, None)
    ):
        # Fast-path default skips dark desktop frames to avoid OCR overhead on Dark Mode editor/folder
        res_fast = adb_service.detect_teams_auth_or_fingerprint_screen_cv(dark_img, allow_dark_desktop_ocr=False)
        assert res_fast["detected"] is False

        # When triggered by window/Escape context (`allow_dark_desktop_ocr=True`), Dark Mode Desktop PIN is detected!
        res_dark = adb_service.detect_teams_auth_or_fingerprint_screen_cv(dark_img, allow_dark_desktop_ocr=True)
        assert res_dark["detected"] is True
        assert res_dark["auth_type"] == "pin"
        assert res_dark["auth_subtype"] == "mam_pin_prompt"
        assert res_dark["display_target"] == "desktop"
        assert res_dark["is_pin_safe"] is True

    # Even with allow_dark_desktop_ocr=True, a Markdown editor or folder list (.md / Modified by) MUST NEVER match!
    fake_folder_tokens = [
        ([[100, 40], [220, 40], [220, 75], [100, 75]], "Teams", 0.99),
        ([[300, 300], [600, 300], [600, 330], [300, 330]], "prompts_map.md", 0.99),
        ([[300, 340], [700, 340], [700, 370], [300, 370]], "2.93 KB, Modified by Ryan, Joseph", 0.98),
    ]
    with patch("ocr_engine.find_gutter_numbers_cluster", return_value=[]), patch(
        "ocr_engine.get_rapid_ocr", return_value=lambda _im: (fake_folder_tokens, None)
    ):
        res_folder = adb_service.detect_teams_auth_or_fingerprint_screen_cv(dark_img, allow_dark_desktop_ocr=True)
        assert res_folder["detected"] is False


def test_detect_auth_screen_type_checks_window_and_phone_even_with_dark_desktop_img():
    from services import adb_service

    dark_img = _make_dark_desktop_img(1280, 1024, val=22)

    async def fake_adb_shell(cmd, ser, timeout=1.5):
        if "dumpsys window" in cmd:
            return {"status": "ok", "stdout": "mCurrentFocus=Window{abc u0 BiometricPrompt}\n"}
        return {"status": "ok", "stdout": "topResumedActivity=com.microsoft.teams/.MainActivity\n"}

    async def _run():
        with patch.object(adb_service, "get_active_adb_serial", AsyncMock(return_value="192.168.86.98:38333")), \
             patch.object(adb_service, "run_adb_shell", side_effect=fake_adb_shell), \
             patch.object(adb_service, "capture_phone_screenshot", AsyncMock(return_value=None)):
            return await adb_service.detect_auth_screen_type(
                serial="192.168.86.98:38333",
                ext_display_id=4,
                screen_img=dark_img,
                check_window_and_phone=True,
            )

    res = asyncio.run(_run())
    assert res["auth_type"] == "pin"
    assert res["auth_subtype"] == "biometric_prompt_phone"
    assert res["requires_escape_for_pin"] is True


def test_dismiss_teams_biometric_with_escape_sends_keyevent_111_and_detects_dark_desktop_pin():
    from services import adb_service

    adb_cmds = []

    async def fake_shell(cmd, ser, timeout=2.0):
        adb_cmds.append(cmd)
        if "dumpsys window" in cmd:
            return {"status": "ok", "stdout": "mCurrentFocus=Window{123 u0 AuthController}\n"}
        return {"status": "ok", "stdout": ""}

    dark_pin_png = _encode_png(_make_dark_desktop_img(1280, 1024, val=26))
    fake_ocr_tokens = [
        ([[420, 320], [860, 320], [860, 360], [420, 360]], "Managed by your organization", 0.98),
        ([[480, 420], [780, 420], [780, 460], [480, 460]], "Enter your PIN", 0.99),
        ([[600, 680], [680, 680], [680, 720], [600, 720]], "OK", 0.99),
    ]

    async def _run():
        with patch.object(adb_service, "run_adb_shell", side_effect=fake_shell), \
             patch.object(adb_service, "direct_hid_to_display", AsyncMock(return_value={"status": "ok"})), \
             patch.object(adb_service, "capture_phone_screenshot", AsyncMock(return_value=None)), \
             patch.object(adb_service, "capture_display_screenshot", AsyncMock(return_value=dark_pin_png)), \
             patch("ocr_engine.find_gutter_numbers_cluster", return_value=[]), \
             patch("ocr_engine.get_rapid_ocr", return_value=lambda _im: (fake_ocr_tokens, None)), \
             patch("asyncio.sleep", AsyncMock(return_value=None)):
            return await adb_service.dismiss_teams_biometric_with_escape(
                serial="192.168.86.98:38333",
                ext_display_id=4,
                subtype="biometric_prompt_phone",
            )

    res = asyncio.run(_run())
    assert res["escaped"] is True
    assert res["pin_prompt_visible"] is True
    assert res["subtype"] == "mam_pin_prompt"
    assert res["display_target"] == "desktop"
    assert any("keyevent 111" in c for c in adb_cmds)
    # Strictly verify NO PIN digits were entered by dismiss_teams_biometric_with_escape
    assert not any("text 2992" in c or "text 1213" in c for c in adb_cmds)


def test_ensure_teams_authenticated_safe_mode_presses_escape_only_and_broadcasts_alert():
    import config
    from services import adb_service, state, ui_automator_service

    dark_png = _encode_png(_make_dark_desktop_img(1280, 1024, val=20))
    broadcasts = []

    async def fake_broadcast(payload):
        broadcasts.append(payload)

    async def _run():
        with patch.object(config, "AUTO_ENTER_PIN", False), \
             patch.object(adb_service, "detect_teams_auth_or_fingerprint_screen_cv", return_value={"detected": False, "auth_type": "none"}), \
             patch.object(adb_service, "detect_auth_screen_type", AsyncMock(return_value={
                 "auth_type": "pin",
                 "auth_subtype": "biometric_prompt_phone",
                 "requires_escape_for_pin": True,
             })), \
             patch.object(adb_service, "dismiss_teams_biometric_with_escape", AsyncMock(return_value={
                 "escaped": True, "pin_prompt_visible": True, "subtype": "mam_pin_prompt", "display_target": "desktop"
             })) as mock_esc, \
             patch.object(adb_service, "auto_handle_pin_authentication", AsyncMock()) as mock_pin, \
             patch.object(ui_automator_service, "capture_external_screenshot", AsyncMock(return_value=dark_png)), \
             patch.object(state.ws_manager, "broadcast", side_effect=fake_broadcast):
            actions = []
            res = await ui_automator_service._ensure_teams_authenticated_deep(
                serial="192.168.86.98:38333",
                disp_id=4,
                snap_bytes=dark_png,
                actions=actions,
            )
            assert res["safe_mode_blocked"] is True
            return mock_esc.call_count, mock_pin.call_count, actions

    esc_calls, pin_calls, actions = asyncio.run(_run())
    assert esc_calls == 1
    assert pin_calls == 0  # Safe Mode MUST NEVER submit PIN digits!
    assert any(b.get("type") == "teams_auth_required" for b in broadcasts)
    assert any("Auto-Enter PIN is OFF" in a for a in actions)


# ---------------------------------------------------------------------------
# 3. G1 Folder-View Rejection & Valid Bundle Map Preservation
# ---------------------------------------------------------------------------

def test_scan_bundle_map_pages_rejects_folder_view_without_saving_frames(tmp_path):
    from services import adb_service, state, ui_automator_service

    folder_png = _encode_png(_make_dark_desktop_img(1280, 1024, val=18))
    folder_img = _make_dark_desktop_img(1280, 1024, val=18)

    async def _run():
        with patch.object(state, "FRAMES_DIR", tmp_path), \
             patch.object(ui_automator_service, "get_active_adb_serial", AsyncMock(return_value="192.168.86.98:38333")), \
             patch.object(ui_automator_service, "detect_external_display_id", AsyncMock(return_value=4)), \
             patch.object(ui_automator_service, "_capture_decoded_frame", AsyncMock(return_value=(folder_png, folder_img))), \
             patch.object(ui_automator_service, "scan_folder_markdown_files_cv", return_value={
                 "is_folder_view": True, "folder_name": "Analyzer_12-23-05", "files": [{"file_name": "prompts_map.md"}]
             }), \
             patch.object(ui_automator_service, "calibrate_map_eof_via_ctrl_end", AsyncMock()) as mock_cal:
            res = await ui_automator_service.scan_bundle_map_pages(
                serial="192.168.86.98:38333",
                display_id=4,
                map_file_name="prompts_map.md",
            )
            return res, mock_cal.call_count

    res, cal_calls = asyncio.run(_run())
    assert res["success"] is False
    assert res["status"] == "folder_view_not_editor"
    assert res["stop_gate_reason"] == "folder_view_not_editor"
    assert res["map_frames"] == []
    assert res["parts"] == []
    assert cal_calls == 0  # Must abort BEFORE sending Ctrl+End on the folder list!
    assert list(tmp_path.glob("p0_map_*")) == []


def test_part_metadata_scan_preserves_valid_map_and_surfaces_teams_pin_error(tmp_path):
    import db
    from dag_nodes.base import DagBlackboard
    from dag_nodes.part_metadata_scan_node import PartMetadataScanNode
    from services import state, ui_automator_service

    fake_db = tmp_path / "test.db"
    maps_dir = tmp_path / "bundle_maps"
    maps_dir.mkdir(parents=True, exist_ok=True)
    valid_snap = maps_dir / "bundle_prompts_map.json"
    original_payload = {
        "bundle_id": "bundle_prompts",
        "bundle_name": "prompts",
        "map_file_name": "prompts_map.md",
        "parts": [{"part_number": 1, "file_name": "prompts.md", "files_in_part": 4}],
    }
    valid_snap.write_text(json.dumps(original_payload), encoding="utf-8")

    node = PartMetadataScanNode()
    bb = DagBlackboard(
        active_serial="192.168.86.98:38333",
        display_id=4,
        payload={
            "bundle_id": "bundle_prompts",
            "bundle_name": "prompts",
            "map_file_name": "prompts_map.md",
            "force_rescan_verified": True,
            "reuse_captured_map_frames": False,
        },
        config={"only_when_multipart": False},
    )

    auth_err_msg = "[Bundle Map] Teams biometric/PIN prompt blocked opening 'prompts_map.md' (Auto-Enter PIN is OFF)"

    async def _run():
        with patch.object(db, "DB_PATH", str(fake_db)), \
             patch.object(ui_automator_service, "open_bundle_map_file_in_teams", AsyncMock(return_value={
                 "status": "teams_pin_required_safe_mode",
                 "success": False,
                 "message": auth_err_msg,
                 "actions": [auth_err_msg],
             })), \
             patch.object(state.ws_manager, "broadcast", AsyncMock(return_value=None)):
            return await node.execute_core(bb)

    import copy
    orig_dag = copy.deepcopy(state.dag_state)
    try:
        res = asyncio.run(_run())
        assert res.status == "error"
        assert "Teams biometric/PIN prompt blocked opening" in (res.error or "")
        # Existing valid bundle_prompts_map.json on disk MUST remain completely intact!
        after_data = json.loads(valid_snap.read_text(encoding="utf-8"))
        assert len(after_data["parts"]) == 1
        assert after_data["parts"][0]["file_name"] == "prompts.md"
    finally:
        state.dag_state.clear()
        state.dag_state.update(orig_dag)
