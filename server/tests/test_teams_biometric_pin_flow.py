"""
Comprehensive regression tests for the dual-display Microsoft Teams biometric +
single-try PIN authentication state machine:
  1. Detects all 4 explicit screen states:
       - `desktop_teams_pin_needed_white`     (Desktop Mode Teams Markdown window all whited out)
       - `phone_fingerprint_biometric_prompt` (Phone Display #0 biometric fingerprint prompt)
       - `desktop_teams_all_white_pin_prompt` (Phone fingerprint gone & Desktop large all-white PIN prompt)
       - `desktop_teams_incorrect_pin`        (All-white Teams screen showing 'Incorrect PIN')
  2. Simultaneously observes Desktop Display (#ext_id) and Phone Display (#0).
  3. Sends HID ESC (keyevent 111) as the first response to the fingerprint prompt,
     verifies the phone fingerprint reader is gone while Desktop remains large & all-white,
     then enters the Teams PIN accurately via HID digit keyevents + single HID Enter (66).
  4. Enforces strict single-try policy: on 'Incorrect PIN', immediately stops automated input
     & capture loop, dispatches a HIGH/CRITICAL priority alert to Small Fling Monitor (Pixel 10),
     and blocks any subsequent automatic retry with zero HID commands sent.
"""
import asyncio
import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch

import cv2
import numpy as np

SERVER_DIR = Path(__file__).resolve().parents[1]
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))


def _make_img(w: int, h: int, val: int) -> np.ndarray:
    return np.full((h, w, 3), val, dtype=np.uint8)


def _encode_png(img: np.ndarray) -> bytes:
    ok, buf = cv2.imencode(".png", img)
    assert ok
    return buf.tobytes()


# ---------------------------------------------------------------------------
# 1. Explicit Detection of All 4 Teams Authentication Screen States
# ---------------------------------------------------------------------------

def test_detect_all_four_teams_screen_states_cv():
    from services import adb_service as adb

    white_desktop = _make_img(1280, 1024, val=246)
    phone_portrait = _make_img(1080, 2404, val=240)

    # State 1: Desktop Mode Teams PIN Needed (All Whited Out)
    blank_white_tokens = [
        ([[60, 35], [190, 35], [190, 70], [60, 70]], "Teams", 0.99),
    ]
    with patch("ocr_engine.find_gutter_numbers_cluster", return_value=[]), patch(
        "ocr_engine.get_rapid_ocr", return_value=lambda _im: (blank_white_tokens, None)
    ):
        s1 = adb.detect_teams_auth_or_fingerprint_screen_cv(white_desktop)
        assert s1["detected"] is True
        assert s1["auth_type"] == "pin"
        assert s1["screen_state"] == adb.TEAMS_SCREEN_STATE_DESKTOP_PIN_NEEDED_WHITE
        assert s1["desktop_teams_pin_needed_white"] is True
        assert s1["desktop_is_large_all_white"] is True
        assert s1["requires_escape_for_pin"] is True
        assert s1["display_target"] == "desktop"

    # State 2: Phone Fingerprint Prompt (Biometric) on Display #0
    phone_fp_tokens = [
        ([[300, 1450], [780, 1450], [780, 1510], [300, 1510]], "Access Teams", 0.99),
        ([[220, 1620], [860, 1620], [860, 1670], [220, 1670]], "Touch the fingerprint sensor", 0.98),
        ([[380, 2050], [700, 2050], [700, 2110], [380, 2110]], "Use PIN", 0.99),
    ]
    with patch("ocr_engine.get_rapid_ocr", return_value=lambda _im: (phone_fp_tokens, None)):
        s2 = adb.detect_teams_auth_or_fingerprint_screen_cv(phone_portrait)
        assert s2["detected"] is True
        assert s2["auth_type"] == "pin"
        assert s2["screen_state"] == adb.TEAMS_SCREEN_STATE_PHONE_FINGERPRINT_PROMPT
        assert s2["phone_fingerprint_prompt_detected"] is True
        assert s2["requires_escape_for_pin"] is True
        assert s2["auth_subtype"] == "biometric_prompt_phone"

    # State 3: All-White Teams PIN Prompt (even without "Managed by your organization")
    desktop_pin_tokens = [
        ([[60, 35], [190, 35], [190, 70], [60, 70]], "Teams", 0.99),
        ([[470, 390], [810, 390], [810, 440], [470, 440]], "Enter your PIN", 0.99),
        ([[590, 690], [680, 690], [680, 735], [590, 735]], "OK", 0.99),
    ]
    with patch("ocr_engine.find_gutter_numbers_cluster", return_value=[]), patch(
        "ocr_engine.get_rapid_ocr", return_value=lambda _im: (desktop_pin_tokens, None)
    ):
        s3 = adb.detect_teams_auth_or_fingerprint_screen_cv(white_desktop)
        assert s3["detected"] is True
        assert s3["auth_type"] == "pin"
        assert s3["screen_state"] == adb.TEAMS_SCREEN_STATE_DESKTOP_ALL_WHITE_PIN_PROMPT
        assert s3["desktop_all_white_pin_prompt_detected"] is True
        assert s3["desktop_is_large_all_white"] is True
        assert s3["requires_escape_for_pin"] is False
        assert s3["display_target"] == "desktop"

    # State 4: All-White Teams Response "Incorrect PIN" (including OCR confusable "P1N")
    for err_phrase in ("Incorrect PIN", "Incorrect P1N"):
        desktop_err_tokens = [
            ([[60, 35], [190, 35], [190, 70], [60, 70]], "Teams", 0.99),
            ([[470, 390], [810, 390], [810, 440], [470, 440]], "Enter your PIN", 0.99),
            ([[480, 520], [790, 520], [790, 560], [480, 560]], err_phrase, 0.99),
        ]
        with patch("ocr_engine.find_gutter_numbers_cluster", return_value=[]), patch(
            "ocr_engine.get_rapid_ocr", return_value=lambda _im: (desktop_err_tokens, None)
        ):
            s4 = adb.detect_teams_auth_or_fingerprint_screen_cv(white_desktop)
            assert s4["detected"] is True
            assert s4["auth_type"] == "pin_error"
            assert s4["screen_state"] == adb.TEAMS_SCREEN_STATE_DESKTOP_INCORRECT_PIN
            assert s4["desktop_incorrect_pin_detected"] is True
            assert s4["pin_error_detected"] is True
            assert s4["is_pin_safe"] is False

    # Guard: Light-mode Markdown editor with line-number gutter MUST NEVER trigger auth!
    with patch("ocr_engine.find_gutter_numbers_cluster", return_value=[(100, 1, 50), (140, 2, 50)]):
        s_ed = adb.detect_teams_auth_or_fingerprint_screen_cv(white_desktop)
        assert s_ed["detected"] is False
        assert s_ed["screen_state"] == adb.TEAMS_SCREEN_STATE_CLEAR


# ---------------------------------------------------------------------------
# 2. Simultaneous Dual-Display Observation (Desktop All-White + Phone Biometric)
# ---------------------------------------------------------------------------

def test_simultaneous_dual_display_observation_detects_both_screens():
    from services import adb_service as adb

    white_desktop_png = _encode_png(_make_img(1280, 1024, val=246))
    phone_fp_png = _encode_png(_make_img(1080, 2404, val=235))

    def fake_ocr(im):
        h, w = im.shape[:2]
        if h > w:
            return ([
                ([[300, 1450], [780, 1450], [780, 1510], [300, 1510]], "Access Teams", 0.99),
                ([[220, 1620], [860, 1620], [860, 1670], [220, 1670]], "Touch the fingerprint sensor", 0.98),
            ], None)
        return ([([[60, 35], [190, 35], [190, 70], [60, 70]], "Teams", 0.99)], None)

    async def fake_shell(cmd, ser, timeout=1.5):
        if "dumpsys window" in cmd:
            return {"status": "ok", "stdout": "mCurrentFocus=Window{abc u0 BiometricPrompt}\n"}
        return {"status": "ok", "stdout": "topResumedActivity=com.microsoft.teams/.MainActivity\n"}

    async def _run():
        with patch.object(adb, "get_active_adb_serial", AsyncMock(return_value="192.168.86.98:38333")), \
             patch.object(adb, "run_adb_shell", side_effect=fake_shell), \
             patch.object(adb, "capture_phone_screenshot", AsyncMock(return_value=phone_fp_png)), \
             patch.object(adb, "capture_display_screenshot", AsyncMock(return_value=white_desktop_png)), \
             patch("ocr_engine.find_gutter_numbers_cluster", return_value=[]), \
             patch("ocr_engine.get_rapid_ocr", return_value=fake_ocr):
            return await adb.observe_teams_pin_dual_display_state(
                serial="192.168.86.98:38333",
                ext_display_id=4,
            )

    obs = asyncio.run(_run())
    assert obs["screen_state"] == adb.TEAMS_SCREEN_STATE_PHONE_FINGERPRINT_PROMPT
    assert obs["desktop_teams_pin_needed_white"] is True
    assert obs["desktop_is_large_all_white"] is True
    assert obs["phone_fingerprint_prompt_detected"] is True
    assert obs["requires_escape_for_pin"] is True


# ---------------------------------------------------------------------------
# 3. Full Happy Path: White Desktop + Phone Fingerprint -> HID ESC -> Verify ->
#    Single-Try Accurate HID PIN + HID Enter -> Verified Unlocked
# ---------------------------------------------------------------------------

def test_full_happy_path_esc_then_single_try_hid_pin_and_enter(monkeypatch):
    import config
    from services import adb_service as adb

    adb.reset_teams_pin_lockout_guard("test init")
    monkeypatch.setattr(config, "TEAMS_PIN", "2992")
    monkeypatch.setattr(config, "DEVICE_PIN", "2992")
    monkeypatch.setattr(config, "PHONE_UNLOCK_PIN", "1213")
    monkeypatch.setattr(config, "AUTO_ENTER_PIN", True)

    white_desktop_png = _encode_png(_make_img(1280, 1024, val=246))
    dark_editor_png = _encode_png(_make_img(1280, 1024, val=24))
    phone_fp_png = _encode_png(_make_img(1080, 2404, val=235))
    phone_home_png = _encode_png(_make_img(1080, 2404, val=40))

    phase = {"step": "fingerprint"}  # fingerprint -> white_pin_prompt -> unlocked
    adb_cmds = []

    async def fake_shell(cmd, ser, timeout=2.0):
        adb_cmds.append(cmd)
        if "keyevent 111" in cmd and phase["step"] == "fingerprint":
            phase["step"] = "white_pin_prompt"
        elif "keyevent 66" in cmd and phase["step"] == "white_pin_prompt":
            phase["step"] = "unlocked"
        if "dumpsys window" in cmd:
            if phase["step"] == "fingerprint":
                return {"status": "ok", "stdout": "mCurrentFocus=Window{1 u0 BiometricPrompt}\n"}
            return {"status": "ok", "stdout": "mCurrentFocus=Window{2 u0 com.microsoft.teams}\n"}
        return {"status": "ok", "stdout": ""}

    async def fake_phone_snap(*args, **kwargs):
        return phone_fp_png if phase["step"] == "fingerprint" else phone_home_png

    async def fake_desk_snap(*args, **kwargs):
        return dark_editor_png if phase["step"] == "unlocked" else white_desktop_png

    def fake_ocr(im):
        h, w = im.shape[:2]
        if h > w:
            if phase["step"] == "fingerprint":
                return ([
                    ([[300, 1450], [780, 1450], [780, 1510], [300, 1510]], "Access Teams", 0.99),
                    ([[220, 1620], [860, 1620], [860, 1670], [220, 1670]], "Touch the fingerprint sensor", 0.98),
                ], None)
            return ([([[400, 200], [680, 200], [680, 250], [400, 250]], "Home", 0.99)], None)
        if phase["step"] == "fingerprint":
            return ([([[60, 35], [190, 35], [190, 70], [60, 70]], "Teams", 0.99)], None)
        if phase["step"] == "white_pin_prompt":
            return ([
                ([[60, 35], [190, 35], [190, 70], [60, 70]], "Teams", 0.99),
                ([[470, 390], [810, 390], [810, 440], [470, 440]], "Enter your PIN", 0.99),
                ([[590, 690], [680, 690], [680, 735], [590, 735]], "OK", 0.99),
            ], None)
        return ([], None)

    async def _run():
        with patch.object(adb, "get_active_adb_serial", AsyncMock(return_value="192.168.86.98:38333")), \
             patch.object(adb, "detect_phone_lockscreen_state", AsyncMock(return_value={"keyguard_showing": False, "input_restricted": False})), \
             patch.object(adb, "get_display_dimensions", AsyncMock(return_value=(1280, 1024))), \
             patch.object(adb, "direct_hid_to_display", AsyncMock(return_value={"status": "ok"})), \
             patch.object(adb, "run_adb_shell", side_effect=fake_shell), \
             patch.object(adb, "capture_phone_screenshot", side_effect=fake_phone_snap), \
             patch.object(adb, "capture_display_screenshot", side_effect=fake_desk_snap), \
             patch("ocr_engine.find_gutter_numbers_cluster", return_value=[]), \
             patch("ocr_engine.get_rapid_ocr", return_value=fake_ocr), \
             patch("ocr_engine.fast_detect_gutter_bounds", return_value=(1, 24)), \
             patch("asyncio.sleep", AsyncMock(return_value=None)):
            return await adb.auto_handle_pin_authentication(
                serial="192.168.86.98:38333",
                ext_display_id=4,
            )

    res = asyncio.run(_run())
    assert res["status"] == "ok"
    assert res["escape_sent"] is True
    assert res["phone_fingerprint_dismissed"] is True
    assert res["desktop_white_pin_screen_verified"] is True
    assert res["pin_submitted"] is True
    assert res["verified_cleared"] is True
    assert res["lockout_protected"] is False
    assert res["high_priority_alert_sent"] is False

    # Verify ordering: HID ESC (111) BEFORE HID PIN digits (2->9, 9->16, 9->16, 2->9) + HID Enter (66)
    esc_idx = next(i for i, c in enumerate(adb_cmds) if "keyevent 111" in c)
    pin_idx = next(i for i, c in enumerate(adb_cmds) if "keyevent 66" in c)
    assert esc_idx < pin_idx
    pin_cmd = adb_cmds[pin_idx]
    assert "input -d 4 keyevent 9" in pin_cmd   # digit '2'
    assert "input -d 4 keyevent 16" in pin_cmd  # digit '9'
    assert pin_cmd.count("keyevent 66") == 1
    # Verify NO redundant OK tap after HID Enter (single submission only!)
    assert pin_cmd.strip().endswith("input -d 4 keyevent 66")


# ---------------------------------------------------------------------------
# 4. "Incorrect PIN" Single-Try Enforcement: Stops Input + Sends HIGH Priority
#    Alert to Small Fling Monitor + Blocks Any 2nd Retry With Zero HID Commands
# ---------------------------------------------------------------------------

def test_incorrect_pin_stops_automated_input_and_sends_high_priority_monitor_alert(monkeypatch):
    import copy
    import config
    from services import adb_service as adb, device_monitor_service as mon, state

    orig_running = state.capture_loop_running
    orig_orch = copy.deepcopy(state.orchestration_state)
    orig_tel = copy.deepcopy(state.latest_telemetry)
    try:
        adb.reset_teams_pin_lockout_guard("test init")
        monkeypatch.setattr(config, "TEAMS_PIN", "2992")
        monkeypatch.setattr(config, "DEVICE_PIN", "2992")
        monkeypatch.setattr(config, "PHONE_UNLOCK_PIN", "1213")
        monkeypatch.setattr(config, "AUTO_ENTER_PIN", True)
        state.capture_loop_running = True
        state.orchestration_state["status"] = "RUNNING"
        state.orchestration_state["teams_pin_incorrect_halted"] = False

        white_desktop_png = _encode_png(_make_img(1280, 1024, val=246))
        phone_fp_png = _encode_png(_make_img(1080, 2404, val=235))
        phone_home_png = _encode_png(_make_img(1080, 2404, val=40))

        phase = {"step": "fingerprint"}  # fingerprint -> white_pin_prompt -> incorrect_pin
        adb_cmds = []
        monitor_alerts = []

        async def fake_notify_halt(**kwargs):
            monitor_alerts.append(kwargs)
            return {"status": "ok", "alert": {"status": "ok"}}

        async def fake_shell(cmd, ser, timeout=2.0):
            adb_cmds.append(cmd)
            if "keyevent 111" in cmd and phase["step"] == "fingerprint":
                phase["step"] = "white_pin_prompt"
            elif "keyevent 66" in cmd and phase["step"] == "white_pin_prompt":
                phase["step"] = "incorrect_pin"
            if "dumpsys window" in cmd:
                if phase["step"] == "fingerprint":
                    return {"status": "ok", "stdout": "mCurrentFocus=Window{1 u0 BiometricPrompt}\n"}
                return {"status": "ok", "stdout": "mCurrentFocus=Window{2 u0 com.microsoft.teams}\n"}
            return {"status": "ok", "stdout": ""}

        async def fake_phone_snap(*args, **kwargs):
            return phone_fp_png if phase["step"] == "fingerprint" else phone_home_png

        def fake_ocr(im):
            h, w = im.shape[:2]
            if h > w:
                if phase["step"] == "fingerprint":
                    return ([
                        ([[300, 1450], [780, 1450], [780, 1510], [300, 1510]], "Access Teams", 0.99),
                        ([[220, 1620], [860, 1620], [860, 1670], [220, 1670]], "Touch the fingerprint sensor", 0.98),
                    ], None)
                return ([([[400, 200], [680, 200], [680, 250], [400, 250]], "Home", 0.99)], None)
            if phase["step"] == "fingerprint":
                return ([([[60, 35], [190, 35], [190, 70], [60, 70]], "Teams", 0.99)], None)
            if phase["step"] == "white_pin_prompt":
                return ([
                    ([[60, 35], [190, 35], [190, 70], [60, 70]], "Teams", 0.99),
                    ([[470, 390], [810, 390], [810, 440], [470, 440]], "Enter your PIN", 0.99),
                    ([[590, 690], [680, 690], [680, 735], [590, 735]], "OK", 0.99),
                ], None)
            return ([
                ([[60, 35], [190, 35], [190, 70], [60, 70]], "Teams", 0.99),
                ([[470, 390], [810, 390], [810, 440], [470, 440]], "Enter your PIN", 0.99),
                ([[480, 520], [790, 520], [790, 560], [480, 560]], "Incorrect PIN", 0.99),
            ], None)

        async def _run():
            with patch.object(adb, "get_active_adb_serial", AsyncMock(return_value="192.168.86.98:38333")), \
                 patch.object(adb, "detect_phone_lockscreen_state", AsyncMock(return_value={"keyguard_showing": False, "input_restricted": False})), \
                 patch.object(adb, "get_display_dimensions", AsyncMock(return_value=(1280, 1024))), \
                 patch.object(adb, "direct_hid_to_display", AsyncMock(return_value={"status": "ok"})), \
                 patch.object(adb, "run_adb_shell", side_effect=fake_shell), \
                 patch.object(adb, "capture_phone_screenshot", side_effect=fake_phone_snap), \
                 patch.object(adb, "capture_display_screenshot", AsyncMock(return_value=white_desktop_png)), \
                 patch.object(mon, "notify_pipeline_halted_immediately", side_effect=fake_notify_halt), \
                 patch("ocr_engine.find_gutter_numbers_cluster", return_value=[]), \
                 patch("ocr_engine.get_rapid_ocr", return_value=fake_ocr), \
                 patch("asyncio.sleep", AsyncMock(return_value=None)):
                first = await adb.auto_handle_pin_authentication(
                    serial="192.168.86.98:38333",
                    ext_display_id=4,
                )
                cmds_after_first = len(adb_cmds)
                second = await adb.auto_handle_pin_authentication(
                    serial="192.168.86.98:38333",
                    ext_display_id=4,
                )
                cmds_after_second = len(adb_cmds)
                return first, second, cmds_after_first, cmds_after_second

        first, second, cmds_after_first, cmds_after_second = asyncio.run(_run())

        # 1. Single try failed with "Incorrect PIN" -> automated input STOPPED immediately!
        assert first["status"] == "pin_attempt_failed_lockout_protected"
        assert first["screen_state"] == adb.TEAMS_SCREEN_STATE_DESKTOP_INCORRECT_PIN
        assert first["incorrect_pin_detected"] is True
        assert first["lockout_protected"] is True
        assert first["high_priority_alert_sent"] is True
        assert state.capture_loop_running is False
        assert state.orchestration_state["status"] == "HALTED"
        assert state.orchestration_state["teams_pin_incorrect_halted"] is True
        assert adb.get_teams_pin_lockout_guard()["locked"] is True

        # 2. High-priority stall alert dispatched to Small Fling Monitor app (Pixel 10)
        assert len(monitor_alerts) == 1
        assert monitor_alerts[0]["stall_source"] == "teams_incorrect_pin"
        assert monitor_alerts[0]["bypass_cooldown"] is True
        assert "HIGH PRIORITY" in monitor_alerts[0]["title_override"]
        assert "Incorrect PIN" in monitor_alerts[0]["halt_reason"]

        # 3. Monitor evaluation recognizes the locked guard as an immediate CRITICAL HALT
        ev = mon.evaluate_data_driven_progress(readonly=True)
        assert ev["pipeline_halted"] is True
        assert ev["status"] == "HALTED"
        assert ev["severity"] == "critical"

        # 4. Second automatic call is 100% blocked with ZERO ADB/HID commands sent!
        assert second["status"] == "blocked_lockout_guard"
        assert second["lockout_protected"] is True
        assert second["pin_submitted"] is False
        assert cmds_after_second == cmds_after_first
    finally:
        adb.reset_teams_pin_lockout_guard("test cleanup")
        state.capture_loop_running = orig_running
        state.orchestration_state.clear()
        state.orchestration_state.update(orig_orch)
        state.latest_telemetry.clear()
        state.latest_telemetry.update(orig_tel)


# ---------------------------------------------------------------------------
# 5. Pre-PIN Safety Gate: If Phone Fingerprint Prompt Persists After HID ESC,
#    Refuse PIN Entry Completely and Alert Small Fling Monitor!
# ---------------------------------------------------------------------------

def test_phone_fingerprint_persisting_after_esc_refuses_pin_and_alerts(monkeypatch):
    import copy
    import config
    from services import adb_service as adb, device_monitor_service as mon, state

    orig_running = state.capture_loop_running
    orig_orch = copy.deepcopy(state.orchestration_state)
    orig_tel = copy.deepcopy(state.latest_telemetry)
    try:
        adb.reset_teams_pin_lockout_guard("test init")
        monkeypatch.setattr(config, "TEAMS_PIN", "2992")
        monkeypatch.setattr(config, "DEVICE_PIN", "2992")
        monkeypatch.setattr(config, "AUTO_ENTER_PIN", True)

        white_desktop_png = _encode_png(_make_img(1280, 1024, val=246))
        phone_fp_png = _encode_png(_make_img(1080, 2404, val=235))
        adb_cmds = []
        monitor_alerts = []

        async def fake_notify_halt(**kwargs):
            monitor_alerts.append(kwargs)
            return {"status": "ok"}

        async def fake_shell(cmd, ser, timeout=2.0):
            adb_cmds.append(cmd)
            if "dumpsys window" in cmd:
                return {"status": "ok", "stdout": "mCurrentFocus=Window{1 u0 BiometricPrompt}\n"}
            return {"status": "ok", "stdout": ""}

        def fake_ocr(im):
            h, w = im.shape[:2]
            if h > w:
                return ([
                    ([[300, 1450], [780, 1450], [780, 1510], [300, 1510]], "Access Teams", 0.99),
                    ([[220, 1620], [860, 1620], [860, 1670], [220, 1670]], "Touch the fingerprint sensor", 0.98),
                ], None)
            return ([([[60, 35], [190, 35], [190, 70], [60, 70]], "Teams", 0.99)], None)

        async def _run():
            with patch.object(adb, "get_active_adb_serial", AsyncMock(return_value="192.168.86.98:38333")), \
                 patch.object(adb, "detect_phone_lockscreen_state", AsyncMock(return_value={"keyguard_showing": False, "input_restricted": False})), \
                 patch.object(adb, "direct_hid_to_display", AsyncMock(return_value={"status": "ok"})), \
                 patch.object(adb, "run_adb_shell", side_effect=fake_shell), \
                 patch.object(adb, "capture_phone_screenshot", AsyncMock(return_value=phone_fp_png)), \
                 patch.object(adb, "capture_display_screenshot", AsyncMock(return_value=white_desktop_png)), \
                 patch.object(mon, "notify_pipeline_halted_immediately", side_effect=fake_notify_halt), \
                 patch("ocr_engine.find_gutter_numbers_cluster", return_value=[]), \
                 patch("ocr_engine.get_rapid_ocr", return_value=fake_ocr), \
                 patch("asyncio.sleep", AsyncMock(return_value=None)):
                return await adb.auto_handle_pin_authentication(
                    serial="192.168.86.98:38333",
                    ext_display_id=4,
                )

        res = asyncio.run(_run())
        assert res["escape_sent"] is True
        assert res["phone_fingerprint_dismissed"] is False
        assert res["pin_submitted"] is False
        assert res["lockout_protected"] is True
        assert res["high_priority_alert_sent"] is True
        assert len(monitor_alerts) == 1
        # Verify ZERO PIN digits and ZERO Enter keyevents were sent while fingerprint reader remained visible!
        assert not any("keyevent 66" in c for c in adb_cmds)
        assert not any("keyevent 9" in c or "keyevent 16" in c for c in adb_cmds)
    finally:
        adb.reset_teams_pin_lockout_guard("test cleanup")
        state.capture_loop_running = orig_running
        state.orchestration_state.clear()
        state.orchestration_state.update(orig_orch)
        state.latest_telemetry.clear()
        state.latest_telemetry.update(orig_tel)
