import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch

import cv2
import numpy as np
import pytest

SERVER_DIR = Path(__file__).resolve().parent
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

from services import adb_service as adb  # noqa: E402
from services import device_monitor_service as dms  # noqa: E402
from services import ui_automator_service as uia  # noqa: E402


def _make_png_bytes(fill_bgr=(24, 24, 24), w=1280, h=1024) -> bytes:
    img = np.full((h, w, 3), fill_bgr, dtype=np.uint8)
    ok, buf = cv2.imencode(".png", img)
    assert ok
    return buf.tobytes()


def test_direct_teams_pin_and_incorrect_pin_detected_in_dark_mode_and_over_folder_list():
    """
    Verifies that a direct Teams PIN prompt (WITHOUT fingerprint) AND an 'Incorrect PIN' error
    are detected even in Dark Mode or as a centered modal overlaid on top of `.md` folder rows!
    """
    dark_img = np.full((1024, 1280, 3), (24, 24, 24), dtype=np.uint8)

    # Mock RapidOCR output showing a centered Intune PIN prompt overlaid on top of OneDrive folder rows
    modal_pin_ocr = [
        ([[60, 210], [320, 210], [320, 235], [60, 235]], "InsuranceApp_impact_map.md", 0.95),
        ([[60, 250], [320, 250], [320, 275], [60, 275]], "143.56 KB, Modified by Ryan, Joseph", 0.92),
        ([[480, 390], [780, 390], [780, 420], [480, 420]], "Managed by your organization", 0.97),
        ([[520, 440], [740, 440], [740, 470], [520, 470]], "Enter your PIN", 0.98),
        ([[580, 520], [660, 520], [660, 550], [580, 550]], "PIN", 0.96),
        ([[560, 620], [680, 620], [680, 650], [560, 650]], "OK", 0.97),
        ([[540, 680], [720, 680], [720, 705], [540, 705]], "Forgot your PIN?", 0.95),
    ]

    with (
        patch("ocr_engine.find_gutter_numbers_cluster", return_value=[]),
        patch("ocr_engine.get_rapid_ocr", return_value=lambda _im: (modal_pin_ocr, None)),
    ):
        res_pin = adb.detect_teams_auth_or_fingerprint_screen_cv(dark_img, allow_dark_desktop_ocr=True)
        assert res_pin["detected"] is True
        assert res_pin["auth_type"] == "pin"
        assert res_pin["auth_subtype"] == "mam_pin_prompt"
        assert res_pin["requires_escape_for_pin"] is False
        assert res_pin["desktop_all_white_pin_prompt_detected"] is True

    # Now verify "Incorrect PIN" overlaid on dark/folder screen is classified as pin_error immediately
    modal_err_ocr = modal_pin_ocr + [
        ([[510, 565], [750, 565], [750, 595], [510, 595]], "Incorrect PIN", 0.99),
    ]
    with (
        patch("ocr_engine.find_gutter_numbers_cluster", return_value=[]),
        patch("ocr_engine.get_rapid_ocr", return_value=lambda _im: (modal_err_ocr, None)),
    ):
        res_err = adb.detect_teams_auth_or_fingerprint_screen_cv(dark_img, allow_dark_desktop_ocr=True)
        assert res_err["detected"] is True
        assert res_err["auth_type"] == "pin_error"
        assert res_err["pin_error_detected"] is True
        assert res_err["desktop_incorrect_pin_detected"] is True
        assert "incorrectpin" in str(res_err.get("error_text") or "").lower()


@pytest.mark.asyncio
async def test_g1_open_bundle_map_resolves_direct_pin_prompt_then_retaps_map_file():
    """
    Reproduces the exact G1.2 flow:
      1. Teams is on `InsuranceApp_impact` folder list.
      2. G1.2 taps `InsuranceApp_impact_map.md` at (241, 230).
      3. Teams shows a direct PIN prompt (no fingerprint).
      4. Rehydrate detects it, enters stored PIN once, unlocks back to folder list.
      5. G1.2 re-taps `InsuranceApp_impact_map.md` cleanly and opens the Markdown editor!
    """
    adb.reset_teams_pin_lockout_guard("test setup")
    folder_png = _make_png_bytes((18, 18, 18))
    pin_png = _make_png_bytes((245, 245, 245))
    editor_png = _make_png_bytes((31, 31, 31))

    # Sequence of external display frames:
    #   cap 0 (step 1 check): folder list
    #   cap 1 (post tap #1): direct PIN prompt!
    #   cap 2 (after PIN unlock): unlocked back on folder list
    #   cap 3 (post re-tap #2): Markdown editor open!
    captures = [folder_png, pin_png, folder_png, editor_png]
    cap_idx = {"i": 0}

    async def _fake_capture(_ser, bypass_lock=True):
        idx = min(cap_idx["i"], len(captures) - 1)
        cap_idx["i"] += 1
        return captures[idx]

    adb_cmds = []

    async def _fake_adb_shell(cmd, ser=None, timeout=5.0):
        adb_cmds.append(cmd)
        return {"status": "ok", "stdout": "", "stderr": ""}

    def _fake_folder_scan(img):
        mean_val = float(np.mean(img))
        if abs(mean_val - 18.0) < 3.0:
            return {
                "is_folder_view": True,
                "folder_name": "InsuranceApp_impact",
                "map_files": [
                    {
                        "file_name": "InsuranceApp_impact_map.md",
                        "is_map_file": True,
                        "tap_coords": [241, 230],
                    }
                ],
                "files": [],
            }
        return {"is_folder_view": False, "map_files": [], "files": []}

    def _fake_detect_auth_cv(img, allow_dark=False):
        if isinstance(img, (bytes, bytearray)):
            img = cv2.imdecode(np.frombuffer(img, np.uint8), cv2.IMREAD_COLOR)
        mean_val = float(np.mean(img))
        if mean_val > 200.0:
            return {
                "detected": True,
                "auth_type": "pin",
                "auth_subtype": "mam_pin_prompt",
                "screen_state": adb.TEAMS_SCREEN_STATE_DESKTOP_ALL_WHITE_PIN_PROMPT,
                "display_target": "desktop",
                "requires_escape_for_pin": False,
                "desktop_all_white_pin_prompt_detected": True,
                "pin_field_coords": [640, 530],
            }
        return {
            "detected": False,
            "auth_type": "none",
            "screen_state": adb.TEAMS_SCREEN_STATE_CLEAR,
        }

    pin_calls = {"n": 0}

    async def _fake_auto_pin(**kwargs):
        pin_calls["n"] += 1
        adb._mark_teams_pin_verified_unlocked("desktop")
        return {
            "status": "ok",
            "auth_detected": True,
            "auth_type": "pin",
            "pin_submitted": True,
            "verified_cleared": True,
            "lockout_protected": False,
            "actions": ["Entered stored Teams PIN (1/1) and verified unlocked"],
        }

    with (
        patch.object(uia, "get_active_adb_serial", AsyncMock(return_value="192.168.86.98:33037")),
        patch.object(uia, "detect_external_display_id", AsyncMock(return_value=4)),
        patch.object(uia, "capture_external_screenshot", side_effect=_fake_capture),
        patch.object(uia, "run_adb_shell", side_effect=_fake_adb_shell),
        patch.object(uia, "scan_folder_markdown_files_cv", side_effect=_fake_folder_scan),
        patch.object(
            uia,
            "prepare_markdown_editor_window",
            AsyncMock(return_value={"status": "ok", "file_name": "InsuranceApp_impact_map.md", "actions": []}),
        ),
        patch.object(adb, "detect_teams_auth_or_fingerprint_screen_cv", side_effect=_fake_detect_auth_cv),
        patch.object(adb, "auto_handle_pin_authentication", side_effect=_fake_auto_pin),
        patch.object(uia.asyncio, "sleep", AsyncMock(return_value=None)),
    ):
        res = await uia.open_bundle_map_file_in_teams(
            serial="192.168.86.98:33037",
            display_id=4,
            target_map_file_name="InsuranceApp_impact_map.md",
            base_prefix="InsuranceApp_impact",
            ensure_editor_ready=True,
        )

    assert res["success"] is True, f"Expected map open success after PIN unlock, got: {res}"
    assert res["opened_file_name"] == "InsuranceApp_impact_map.md"
    assert pin_calls["n"] == 1
    tap_cmds = [c for c in adb_cmds if "tap 241 230" in c]
    assert len(tap_cmds) == 2, f"Expected initial tap + post-PIN-unlock re-tap, got: {adb_cmds}"


@pytest.mark.asyncio
async def test_teams_pin_rejected_single_attempt_stops_g1_and_sends_urgent_pixel10_stall_alert():
    """
    Verifies strict 1-attempt lockout + URGENT Pixel 10 stall alert:
      - Stored PIN is entered strictly ONCE (no ESC since direct PIN prompt, no 2nd retry!).
      - Post-submit check sees 'Incorrect PIN' -> trips lockout guard, stops G1 immediately,
        and dispatches an URGENT critical stall broadcast to Pixel 10 EVEN IF
        `secondary_alerts_enabled=False`!
    """
    adb.reset_teams_pin_lockout_guard("test setup")
    prev_sec_enabled = dms.monitor_config.get("secondary_alerts_enabled", True)
    prev_mon_enabled = dms.monitor_config.get("enabled", True)
    dms.monitor_config["secondary_alerts_enabled"] = False
    dms.monitor_config["enabled"] = False  # Even if background monitor toggled off, urgent PIN alert MUST send!

    try:
        pin_prompt_obs = {
            "screen_state": adb.TEAMS_SCREEN_STATE_DESKTOP_ALL_WHITE_PIN_PROMPT,
            "auth_type": "pin",
            "auth_subtype": "mam_pin_prompt",
            "display_target": "desktop",
            "is_pin_safe": True,
            "pin_error_detected": False,
            "requires_escape_for_pin": False,
            "phone_fingerprint_prompt_detected": False,
            "desktop_all_white_pin_prompt_detected": True,
            "desktop_is_large_all_white": True,
            "desktop_incorrect_pin_detected": False,
            "pin_field_coords": [640, 530],
        }
        incorrect_pin_obs = {
            "screen_state": adb.TEAMS_SCREEN_STATE_DESKTOP_INCORRECT_PIN,
            "auth_type": "pin_error",
            "auth_subtype": "mam_pin_error_desktop",
            "display_target": "desktop",
            "is_pin_safe": False,
            "pin_error_detected": True,
            "desktop_incorrect_pin_detected": True,
            "error_text": "incorrectpin",
            "details": "Teams Desktop screen displays 'Incorrect PIN'",
        }

        adb_shell_calls = []

        async def _fake_adb_shell(cmd, ser=None, timeout=5.0):
            adb_shell_calls.append((ser, cmd))
            return {"status": "ok", "stdout": "Broadcast completed: result=0", "stderr": ""}

        with (
            patch.object(adb, "get_active_adb_serial", AsyncMock(return_value="192.168.86.98:33037")),
            patch.object(adb, "detect_external_display_id", AsyncMock(return_value=4)),
            patch.object(adb, "detect_phone_lockscreen_state", AsyncMock(return_value={"keyguard_showing": False, "input_restricted": False})),
            patch.object(adb, "get_display_dimensions", AsyncMock(return_value=(1280, 1024))),
            patch.object(adb, "direct_hid_to_display", AsyncMock(return_value={"status": "ok"})),
            patch.object(adb, "detect_auth_screen_type", AsyncMock(return_value=pin_prompt_obs)),
            patch.object(adb, "observe_teams_pin_dual_display_state", AsyncMock(return_value=incorrect_pin_obs)),
            patch.object(adb, "run_adb_shell", side_effect=_fake_adb_shell),
            patch.object(
                dms,
                "resolve_primary_and_secondary_devices",
                AsyncMock(return_value=("192.168.86.98:33037", {"serial": "192.168.86.99:41863", "model": "Pixel 10"})),
            ),
            patch.object(dms, "push_overlay_status_to_primary", AsyncMock(return_value={"status": "ok"})),
            patch.object(adb.asyncio, "sleep", AsyncMock(return_value=None)),
        ):
            # Attempt 1: enters stored PIN once, sees "Incorrect PIN", halts + sends urgent Pixel 10 alert!
            res1 = await adb.auto_handle_pin_authentication(
                serial="192.168.86.98:33037",
                ext_display_id=4,
            )
            assert res1["pin_submitted"] is True
            assert res1["incorrect_pin_detected"] is True
            assert res1["lockout_protected"] is True
            assert res1["high_priority_alert_sent"] is True
            assert res1["escape_sent"] is False  # Direct PIN prompt without fingerprint MUST NOT send ESC!

            # Verify urgent stall broadcast was sent to Pixel 10 (192.168.86.99:41863)
            p10_broadcasts = [cmd for ser, cmd in adb_shell_calls if ser == "192.168.86.99:41863" and "PIPELINE_STALL" in cmd]
            assert len(p10_broadcasts) == 1, f"Expected 1 urgent stall broadcast to Pixel 10, got: {adb_shell_calls}"
            assert "URGENT" in p10_broadcasts[0]
            assert "HIGH PRIORITY" in p10_broadcasts[0]
            assert "teams_incorrect_pin" in p10_broadcasts[0]
            assert "--ez is_urgent true" in p10_broadcasts[0]

            # Verify PIN HID entry happened strictly ONCE
            pin_hid_cmds = [cmd for ser, cmd in adb_shell_calls if ser == "192.168.86.98:33037" and "keyevent 66" in cmd]
            assert len(pin_hid_cmds) == 1

            # Attempt 2 (if anything ever tries again): MUST be blocked by 1-attempt circuit breaker!
            res2 = await adb.auto_handle_pin_authentication(
                serial="192.168.86.98:33037",
                ext_display_id=4,
            )
            assert res2["status"] == "blocked_lockout_guard"
            assert res2["pin_submitted"] is False
            assert res2["lockout_protected"] is True
            pin_hid_cmds_after = [cmd for ser, cmd in adb_shell_calls if ser == "192.168.86.98:33037" and "keyevent 66" in cmd]
            assert len(pin_hid_cmds_after) == 1  # Still strictly 1!

            # Verify open_bundle_map_file_in_teams immediately aborts when lockout guard is tripped (0 taps!)
            with (
                patch.object(uia, "get_active_adb_serial", AsyncMock(return_value="192.168.86.98:33037")),
                patch.object(uia, "detect_external_display_id", AsyncMock(return_value=4)),
                patch.object(uia, "run_adb_shell", side_effect=_fake_adb_shell),
            ):
                res_open = await uia.open_bundle_map_file_in_teams(
                    serial="192.168.86.98:33037",
                    display_id=4,
                    target_map_file_name="InsuranceApp_impact_map.md",
                    base_prefix="InsuranceApp_impact",
                )
            assert res_open["success"] is False
            assert res_open["status"] == "teams_pin_lockout_halted"
            assert res_open["lockout_protected"] is True
            assert res_open["incorrect_pin_detected"] is True
    finally:
        dms.monitor_config["secondary_alerts_enabled"] = prev_sec_enabled
        dms.monitor_config["enabled"] = prev_mon_enabled
        adb.reset_teams_pin_lockout_guard("test cleanup")
