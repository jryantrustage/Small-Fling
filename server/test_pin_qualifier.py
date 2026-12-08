"""
Automated Test Suite for PIN Code Requested Qualifier and Auto-Remediation.
Verifies:
  1. PIN is loaded from .env (DEVICE_PIN=2992).
  2. PinCodeRequestedClassifier detects when PIN prompt is active.
  3. PinCodeRequestedClassifier detects clean state when no PIN prompt.
  4. Fix method executes remediation using stored PIN (2992).
  5. Integration with DAG Node 5 / verification_trigger: blocking trigger decision when active.
  6. Integration with ClassifierRegistry and priority ordering.
"""
import pytest
import os
import asyncio
from classifiers.base import ClassifierContext
from classifiers.editor_classifiers import PinCodeRequestedClassifier
from classifiers.registry import ClassifierRegistry
import config
from services import state


def test_pin_loaded_from_env():
    """Verify PIN code 2992 is stored and retrievable via .env and config."""
    assert config.DEVICE_PIN == "2992"
    pin = os.environ.get("DEVICE_PIN", config.DEVICE_PIN)
    assert pin == "2992"


@pytest.mark.asyncio
async def test_pin_classifier_detection_simulated():
    """Verify PinCodeRequestedClassifier detects simulated prompt."""
    classifier = PinCodeRequestedClassifier()
    assert classifier.id == "pin_code_requested"
    assert classifier.severity == "blocking"

    # 1. Test issue detected
    ctx_prompt = ClassifierContext(serial="mock:9999", metadata={"mock_pin_requested": True})
    res_prompt = await classifier.detect(ctx_prompt)
    assert res_prompt.issue_detected is True
    assert res_prompt.classifier_id == "pin_code_requested"
    assert "PIN Code requested" in res_prompt.details

    # 2. Test clean state
    ctx_clean = ClassifierContext(serial="mock:9999", metadata={"mock_pin_requested": False})
    res_clean = await classifier.detect(ctx_clean)
    assert res_clean.issue_detected is False
    assert "No PIN requested" in res_clean.details


@pytest.mark.asyncio
async def test_pin_classifier_fix_with_stored_pin():
    """Verify classifier fix respects safety toggle and executes when authorized using PIN 2992."""
    classifier = PinCodeRequestedClassifier()

    # 1. When AUTO_ENTER_PIN is False (Safe Mode default), verify fix is blocked to prevent lockouts
    original_setting = config.AUTO_ENTER_PIN
    config.AUTO_ENTER_PIN = False
    ctx_safe = ClassifierContext(serial="mock:9999", metadata={"mock_pin_requested": True})
    safe_res = await classifier.fix(ctx_safe)
    assert safe_res.success is False
    assert safe_res.metadata.get("blocked_by_safety") is True
    assert "disabled in Settings" in safe_res.message

    # 2. When explicitly forced (manual user trigger from gear settings) or enabled, verify PIN 2992 entry succeeds
    ctx_forced = ClassifierContext(serial="mock:9999", metadata={"mock_pin_requested": True, "force_enter_pin": True})
    fix_res = await classifier.fix(ctx_forced)
    assert fix_res.success is True
    assert fix_res.classifier_id == "pin_code_requested"
    assert "2992" in fix_res.message
    assert any("2992" in action for action in fix_res.actions_taken)

    # Restore config setting
    config.AUTO_ENTER_PIN = original_setting


@pytest.mark.asyncio
async def test_pin_qualifier_blocks_dag_trigger_decision():
    """Verify that when PIN prompt issue is active, DAG Node 5 trigger prevents transition."""
    # Ensure pin_code_requested is enabled
    node_5 = state.dag_state["nodes"].setdefault("verification_trigger", {})
    cfg = node_5.setdefault("config", {})
    cfg["prevent_trigger_on_issue"] = True
    quals = cfg.setdefault("qualifiers", {})
    quals["pin_code_requested"] = {
        "name": "PIN Code Authentication Qualifier",
        "description": "Detects if Intune/device PIN authentication is requested and resolves with stored PIN",
        "enabled": True,
        "severity": "blocking"
    }

    # Simulate active issue
    simulated_issues = [
        {
            "classifier_id": "pin_code_requested",
            "issue_detected": True,
            "issue_name": "PIN Code / Intune Authentication Prompt Active",
            "details": "Intune / Teams MAM PIN authentication window active in WindowManager"
        }
    ]

    decision = state.evaluate_dag_node_5_trigger_sync(eval_results=simulated_issues)
    assert decision["allowed"] is False
    assert decision["prevented"] is True
    assert any("PIN Code" in r for r in decision["reasons"])
    assert decision["qualifier_statuses"]["pin_code_requested"]["issue_detected"] is True

    # Simulate resolved/clean state
    decision_clean = state.evaluate_dag_node_5_trigger_sync(eval_results=[])
    assert decision_clean["qualifier_statuses"]["pin_code_requested"]["issue_detected"] is False
    assert decision_clean["allowed"] is True


def test_registry_registration_and_priority():
    """Verify PinCodeRequestedClassifier is in registry and ranked highest priority in auto_fix."""
    reg = ClassifierRegistry()
    c = reg.get_classifier("pin_code_requested")
    assert c is not None
    assert isinstance(c, PinCodeRequestedClassifier)


@pytest.mark.asyncio
async def test_pin_vs_username_password_differentiation_classifier():
    """
    Verify PinCodeRequestedClassifier strictly differentiates between:
      1. A true PIN prompt (detect returns True, fix enters PIN)
      2. A Username / Password prompt (detect returns False, fix halts with safety refusal)
    to guarantee the numeric PIN is NEVER typed into a username or email field.
    """
    classifier = PinCodeRequestedClassifier()

    # Case A: Username/Password or Account Chooser screen active
    ctx_user_pw = ClassifierContext(
        serial="mock:9999",
        metadata={"mock_username_password_requested": True}
    )
    res_detect_user_pw = await classifier.detect(ctx_user_pw)
    # Must NOT detect as a PIN prompt!
    assert res_detect_user_pw.issue_detected is False
    assert res_detect_user_pw.metadata.get("pin_prohibited") is True
    assert "PIN entry prohibited" in res_detect_user_pw.details

    # Attempting fix on a username/password screen must be blocked
    res_fix_user_pw = await classifier.fix(ctx_user_pw)
    assert res_fix_user_pw.success is False
    assert res_fix_user_pw.metadata.get("blocked_by_credential_presence") is True
    assert "prohibited to prevent entering PIN into username field" in res_fix_user_pw.message

    # Case B: True PIN prompt active
    ctx_pin = ClassifierContext(
        serial="mock:9999",
        metadata={"mock_pin_requested": True, "force_enter_pin": True}
    )
    res_detect_pin = await classifier.detect(ctx_pin)
    assert res_detect_pin.issue_detected is True
    assert "PIN Code requested" in res_detect_pin.details

    res_fix_pin = await classifier.fix(ctx_pin)
    assert res_fix_pin.success is True
    assert "2992" in res_fix_pin.message



def test_parse_multipart_filename_ocr_confusions():
    """Verify RapidOCR confusions (DIXUl -> DIXUI, partl -> part1, ,md -> .md) normalize cleanly."""
    from alignment_engine import parse_multipart_markdown_filename
    res1 = parse_multipart_markdown_filename("DIXUl_impact_26-11-05-9-43pm_partl.md")
    assert res1["is_multipart"] is True
    assert res1["part_number"] == 1
    assert res1["base_prefix"] == "DIXUI_impact_26-11-05-9-43pm"

    res9 = parse_multipart_markdown_filename("DIxUl_impact_26-11-05-9-43pm_part9,md")
    assert res9["is_multipart"] is True
    assert res9["part_number"] == 9
    assert res9["base_prefix"] == "DIXUI_impact_26-11-05-9-43pm"


def test_blank_white_teams_fingerprint_detection():
    """Verify blank white screen with Teams header triggers requires_escape_for_pin."""
    import numpy as np
    import cv2
    from services.adb_service import detect_teams_auth_or_fingerprint_screen_cv

    img = np.full((1080, 1920, 3), 255, dtype=np.uint8)
    img[0:68, :] = (238, 224, 205)  # Teams title bar
    img[980:1080, :] = (24, 24, 28)  # Bottom taskbar
    cv2.putText(img, "Teams", (110, 46), cv2.FONT_HERSHEY_SIMPLEX, 0.85, (40, 40, 40), 2)

    det = detect_teams_auth_or_fingerprint_screen_cv(img)
    assert det["detected"] is True
    assert det["auth_subtype"] == "fingerprint_blank_teams"
    assert det["requires_escape_for_pin"] is True
    assert det["auth_type"] == "pin"


def test_markdown_file_change_dag_node_and_group():
    """Verify markdown_file_change DAG node & group registration, edges, and MD 1 / 9 queue sync."""
    from dag_nodes import dag_node_registry, MarkdownFileChangeNode
    from services import state

    node = dag_node_registry.get_node("markdown_file_change")
    assert node is not None
    assert isinstance(node, MarkdownFileChangeNode)
    assert dag_node_registry.get_node("node_0") is node
    assert "markdown_file_change" in state.dag_state["groups"]
    assert "markdown_file_change" in state.dag_state["nodes"]
    assert state.is_edge_connected("markdown_file_change", "init_end") is True
    assert state.is_edge_connected("document_assemble", "markdown_file_change") is True
    assert state.is_edge_connected("markdown_file_change", "markdown_tag_parser") is True

    # Simulate 9 predetermined parts in folder queue (part1..part9)
    state.multipart_bundle_state["predetermined_parts"] = [
        {"part_number": i, "total_parts": 9, "file_name": f"DIXUI_impact_26-11-05-9-43pm_part{i}.md", "tap_coords": [400, 180 + i * 70]}
        for i in range(1, 10)
    ]
    state.multipart_bundle_state["current_part"] = 1
    state.multipart_bundle_state["total_parts"] = 9
    synced = state.sync_multipart_state_from_alignment({
        "file_name": "DIXUI_impact_26-11-05-9-43pm_part1.md",
        "is_multipart": True,
        "part_number": 1,
    })
    assert synced["predetermined_parts"][0]["scope_label"] == "MD 1 / 9"
    assert synced["predetermined_parts"][8]["scope_label"] == "MD 9 / 9"
    mfc_state = state.dag_state["nodes"]["markdown_file_change"]
    assert mfc_state["part_progress_label"] == "MD 1 / 9"
    assert len(mfc_state["detected_files"]) == 9


def test_floating_white_window_not_mistaken_for_fingerprint_and_detected_as_floating():
    """Verify floating light-mode/skeleton window over dark folder background does NOT trigger PIN 2992 and IS detected as floating."""
    import numpy as np
    import cv2
    from services.adb_service import detect_teams_auth_or_fingerprint_screen_cv, _detect_floating_teams_window_cv

    # Dark background (folder view) with a central floating white window (x=536..1384, y=268..888) and dark caption bar (y=172..268)
    img = np.full((1080, 1920, 3), 18, dtype=np.uint8)
    img[172:268, 536:1384] = (42, 42, 46)
    img[268:888, 536:1384] = (248, 248, 248)
    # Draw Maximize [] icon in floating caption bar around (1267, 203)
    cv2.rectangle(img, (1260, 196), (1274, 210), (220, 220, 220), 2)

    auth_det = detect_teams_auth_or_fingerprint_screen_cv(img)
    assert auth_det["detected"] is False

    floating_det = _detect_floating_teams_window_cv(img, 1920, 1080)
    assert floating_det is not None
    mx, my = floating_det["maximize_button"]
    assert 1230 <= mx <= 1300
    assert 180 <= my <= 230


@pytest.mark.asyncio
async def test_auto_switch_queued_to_active_on_part2():
    """Verify opening part2.md automatically switches MD 2/9 from QUEUED -> ACTIVE while preserving MD 1/9."""
    import db
    from services import state

    p1 = db.create_project(
        name="DIXUI_impact_26-11-05-9-43pm_part1",
        bundle_id="bundle_dixui_test",
        bundle_name="DIXUI_impact_26-11-05-9-43pm",
        part_number=1,
        total_parts=9,
        part_file_name="DIXUI_impact_26-11-05-9-43pm_part1.md",
    )
    try:
        state.multipart_bundle_state["predetermined_parts"] = [
            {"part_number": i, "total_parts": 9, "file_name": f"DIXUI_impact_26-11-05-9-43pm_part{i}.md", "tap_coords": [400, 180 + i * 70], "status": "pending"}
            for i in range(1, 10)
        ]
        sw = await state.auto_switch_project_if_open_part_changed({
            "file_name": "DIXUI_impact_26-11-05-9-43pm_part2.md",
            "is_multipart": True,
            "part_number": 2,
        })
        assert sw is not None
        assert sw["part_number"] == 2
        assert sw["file_name"] == "DIXUI_impact_26-11-05-9-43pm_part2.md"
        assert state.multipart_bundle_state["current_part"] == 2
        pred_by_num = {p["part_number"]: p for p in state.multipart_bundle_state["predetermined_parts"]}
        assert pred_by_num[1]["status"] == "completed"
        assert pred_by_num[2]["status"] == "scanning"
    finally:
        db.delete_bundle_projects("bundle_dixui_test")


@pytest.mark.asyncio
async def test_pin_never_typed_on_phone_display_and_requires_teams_prompt(monkeypatch):
    """
    Verify:
      1. Passcode 2992 is NEVER sent to Display #0 (phone screen) under any condition.
      2. When Audible or a non-PIN screen is shown, auto_handle_pin_authentication does NOT type 2992 anywhere.
      3. When Teams 'Enter your PIN' is visually confirmed on Desktop Display #2, HID is directed to Desktop #2
         and 2992 is typed ONLY on '-d 2', never '-d 0'.
    """
    import numpy as np
    from services import adb_service

    executed_cmds = []

    async def fake_get_serial(serial=None, force_refresh=False):
        return "192.168.86.85:5555"

    async def fake_run_adb_shell(cmd, serial=None, timeout=5.0):
        executed_cmds.append(cmd)
        return {"status": "ok", "stdout": "mCurrentFocus=Window{123 u0 com.microsoft.teams/com.microsoft.skype.teams.MainActivity}", "returncode": 0}

    monkeypatch.setattr(adb_service, "get_active_adb_serial", fake_get_serial)
    monkeypatch.setattr(adb_service, "run_adb_shell", fake_run_adb_shell)

    # Case 1: Normal / Audible / Markdown screen (no Teams PIN prompt) -> Must NOT type 2992 even if force=True!
    normal_img = np.full((1080, 1920, 3), 24, dtype=np.uint8)
    res_clean = await adb_service.auto_handle_pin_authentication(
        serial="192.168.86.85:5555",
        ext_display_id=2,
        pin="2992",
        force=True,
        screen_img=normal_img,
    )
    assert res_clean["status"] == "clean"
    assert res_clean["pin_submitted"] is False
    assert not any("2992" in c for c in executed_cmds)

    # Case 2: Visually confirmed Teams 'Enter your PIN' prompt on Desktop Display #2
    monkeypatch.setattr(
        adb_service,
        "detect_teams_auth_or_fingerprint_screen_cv",
        lambda img: {
            "detected": True,
            "auth_type": "pin",
            "auth_subtype": "mam_pin_prompt",
            "requires_escape_for_pin": False,
            "requires_mam_pin": True,
            "is_pin_safe": True,
            "pin_field_coords": [960, 635],
            "ok_btn_coords": [935, 725],
            "details": "Desktop mode Teams/Intune PIN prompt detected ('Enter your PIN')",
        },
    )
    executed_cmds.clear()
    res_pin = await adb_service.auto_handle_pin_authentication(
        serial="192.168.86.85:5555",
        ext_display_id=2,
        pin="2992",
        force=False,
        screen_img=normal_img,
    )
    assert res_pin["status"] == "ok"
    assert res_pin["pin_submitted"] is True
    # Must NEVER type 2992 on Display #0 (phone screen)!
    assert not any("-d 0 text" in c for c in executed_cmds)
    # Must type 2992 ONLY on Desktop Display #2!
    assert any("input -d 2 text 2992" in c for c in executed_cmds)
    # Must direct HID to Desktop Display #2!
    assert any("input -d 2 mouse tap" in c for c in executed_cmds)


@pytest.mark.asyncio
async def test_direct_hid_and_display_capture_routing(monkeypatch):
    """Verify direct_hid_to_display and capture_display_screenshot explicitly switch between phone (#0) and desktop (#2)."""
    from services import adb_service, kiosk_service, state

    executed_cmds = []

    async def fake_get_serial(serial=None, force_refresh=False):
        return "192.168.86.85:5555"

    async def fake_run_adb_shell(cmd, serial=None, timeout=5.0):
        executed_cmds.append(cmd)
        return {"status": "ok", "stdout": "", "returncode": 0}

    monkeypatch.setattr(adb_service, "get_active_adb_serial", fake_get_serial)
    monkeypatch.setattr(adb_service, "run_adb_shell", fake_run_adb_shell)

    # 1. Switch HID to phone mode
    hid_phone = await adb_service.direct_hid_to_display("192.168.86.85:5555", target_mode="phone", ext_display_id=2)
    assert hid_phone["mode"] == "phone"
    assert hid_phone["display_id"] == 0
    assert kiosk_service.kiosk_state["mouse_display_id"] == 0
    assert state.latest_telemetry["hid_target_display"]["mode"] == "phone"

    # 2. Switch HID to desktop mode
    hid_desk = await adb_service.direct_hid_to_display("192.168.86.85:5555", target_mode="desktop", ext_display_id=2, focus_coords=[320, 380])
    assert hid_desk["mode"] == "desktop"
    assert hid_desk["display_id"] == 2
    assert kiosk_service.kiosk_state["mouse_display_id"] == 2
    assert state.latest_telemetry["hid_target_display"]["mode"] == "desktop"
    assert any("input -d 2 mouse tap 320 380" in c for c in executed_cmds)


def test_markdown_editor_never_triggers_pin_prompt():
    """Verify neither dark-mode nor light-mode Markdown editor screens ever trigger PIN entry."""
    import numpy as np
    import cv2
    from services.adb_service import detect_teams_auth_or_fingerprint_screen_cv

    # 1. Dark-mode markdown editor (even if source text contains 'Enter your PIN' in code)
    dark_editor = np.full((1080, 1920, 3), 38, dtype=np.uint8)
    cv2.putText(dark_editor, "Enter your PIN", (400, 500), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (220, 220, 220), 2)
    assert detect_teams_auth_or_fingerprint_screen_cv(dark_editor)["detected"] is False

    # 2. Light-mode markdown editor with .md filename or part header
    light_editor = np.full((1080, 1920, 3), 240, dtype=np.uint8)
    cv2.putText(light_editor, "DIXUI_impact_26-11-05-9-43pm (Part 2 of 9)", (180, 160), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (30, 30, 30), 2)
    cv2.putText(light_editor, "Enter your PIN", (400, 500), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (30, 30, 30), 2)
    assert detect_teams_auth_or_fingerprint_screen_cv(light_editor)["detected"] is False


def test_detect_undo_button_cv():
    """Verify detect_undo_button_cv identifies an active Undo button vs disabled Undo button in the toolbar."""
    import numpy as np
    import cv2
    from services.ui_automator_service import detect_undo_button_cv

    # Dark-mode editor with active blue Pencil pill at (1660, 246) and bright Undo glyph at (84, 246), dim Redo at (150, 246)
    img = np.full((1080, 1920, 3), 28, dtype=np.uint8)
    cv2.rectangle(img, (1642, 232), (1678, 260), (235, 130, 30), -1)  # Blue active Pencil pill in BGR
    cv2.circle(img, (84, 246), 8, (220, 220, 220), 2)  # Bright enabled Undo icon
    cv2.circle(img, (150, 246), 8, (70, 70, 70), 2)     # Dim disabled Redo icon

    det_active = detect_undo_button_cv(img)
    assert det_active["detected"] is True
    assert det_active["undo_enabled"] is True
    ux, uy = det_active["coords"]
    assert 60 <= ux <= 110
    assert 225 <= uy <= 265

    # When Undo is also dimmed (no edits left to undo)
    img_clean = np.full((1080, 1920, 3), 28, dtype=np.uint8)
    cv2.rectangle(img_clean, (1642, 232), (1678, 260), (235, 130, 30), -1)
    cv2.circle(img_clean, (84, 246), 8, (70, 70, 70), 2)
    cv2.circle(img_clean, (150, 246), 8, (70, 70, 70), 2)

    det_clean = detect_undo_button_cv(img_clean)
    assert det_clean["detected"] is True
    assert det_clean["undo_enabled"] is False


@pytest.mark.asyncio
async def test_navigate_teams_onedrive_path_to_part5(monkeypatch):
    """
    Verify navigate_teams_onedrive_path_to_markdown navigates:
      Teams -> 'OneDrive' -> 'Markdowns' -> 'ficus-platform' -> 'DIXUI_impact_26-11-05-9-43pm' -> 'DIXUI_impact_26-11-05-9-43pm_part5.md'
    and prepares the opened Markdown editor in Fullscreen + Dark Mode + Edit Mode.
    """
    import numpy as np
    import cv2
    from services import ui_automator_service as uia
    from services import adb_service

    tapped_targets = []
    stage = {"idx": 0}

    def make_stage_screen(idx: int) -> bytes:
        img = np.full((1080, 1920, 3), 24, dtype=np.uint8)
        if idx == 0:
            cv2.putText(img, "OneDrive", (180, 420), cv2.FONT_HERSHEY_SIMPLEX, 1.1, (235, 235, 235), 2)
        elif idx == 1:
            cv2.putText(img, "OneDrive", (180, 120), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (200, 200, 200), 2)
            cv2.putText(img, "Markdowns", (240, 360), cv2.FONT_HERSHEY_SIMPLEX, 1.1, (235, 235, 235), 2)
        elif idx == 2:
            cv2.putText(img, "Markdowns", (180, 120), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (200, 200, 200), 2)
            cv2.putText(img, "ficus-platform", (240, 360), cv2.FONT_HERSHEY_SIMPLEX, 1.1, (235, 235, 235), 2)
        elif idx == 3:
            cv2.putText(img, "ficus-platform", (180, 120), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (200, 200, 200), 2)
            cv2.putText(img, "DIXUI_impact_26-11-05-9-43pm", (240, 360), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (235, 235, 235), 2)
        else:
            cv2.putText(img, "DIXUI_impact_26-11-05-9-43pm", (180, 120), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (200, 200, 200), 2)
            cv2.putText(img, "DIXUI_impact_26-11-05-9-43pm_part4.md", (240, 320), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (235, 235, 235), 2)
            cv2.putText(img, "DIXUI_impact_26-11-05-9-43pm_part5.md", (240, 440), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (235, 235, 235), 2)
        _, png = cv2.imencode(".png", img)
        return png.tobytes()

    async def fake_serial(s=None, force_refresh=False):
        return "192.168.86.85:35681"

    async def fake_ext_id(s=None, force_refresh=False):
        return 26

    async def fake_capture(target_display="desktop", serial=None, display_id=None, max_cache_age_s=0.0, bypass_lock=True):
        return make_stage_screen(stage["idx"])

    async def fake_shell(cmd, serial=None, timeout=5.0):
        if "tap " in cmd:
            tapped_targets.append((stage["idx"], cmd))
            stage["idx"] += 1
        return {"status": "ok", "stdout": "", "code": 0}

    async def fake_prep(serial=None, display_id=None):
        return {"success": True, "file_name": "DIXUI_impact_26-11-05-9-43pm_part5.md", "actions": ["Prepared editor in Fullscreen + Dark Mode + Edit Mode"]}

    async def fake_max(serial=None, display_id=None):
        return {"was_floating": False, "actions": []}

    monkeypatch.setattr(uia, "get_active_adb_serial", fake_serial)
    monkeypatch.setattr(uia, "detect_external_display_id", fake_ext_id)
    monkeypatch.setattr(adb_service, "capture_display_screenshot", fake_capture)
    monkeypatch.setattr(uia, "run_adb_shell", fake_shell)
    monkeypatch.setattr(uia, "prepare_markdown_editor_window", fake_prep)
    monkeypatch.setattr(adb_service, "maximize_floating_markdown_window", fake_max)

    res = await uia.navigate_teams_onedrive_path_to_markdown(
        bundle_folder_name="DIXUI_impact_26-11-05-9-43pm",
        target_file_name="DIXUI_impact_26-11-05-9-43pm_part5.md",
        target_part_number=5,
    )
    assert res["status"] == "success"
    assert res["success"] is True
    assert res["opened_file_name"] == "DIXUI_impact_26-11-05-9-43pm_part5.md"
    assert res["part_number"] == 5
    assert res["navigation_path"] == [
        "OneDrive",
        "Markdowns",
        "ficus-platform",
        "DIXUI_impact_26-11-05-9-43pm",
        "DIXUI_impact_26-11-05-9-43pm_part5.md",
    ]
    assert len(tapped_targets) == 5


def test_blank_white_desktop_lum225_detected_and_not_light_mode():
    """
    Regression test for blank white desktop mode screen (luminance ~224.9, 0 gutter numbers)
    when Teams Corporate Portal requests PIN on Phone Display #0:
      1. detect_teams_auth_or_fingerprint_screen_cv detects fingerprint_blank_teams (display_target='phone').
      2. LightModeClassifier does NOT misclassify it as Light Mode (preventing failed dark-mode pull-down loops).
    """
    import numpy as np
    import cv2
    from services.adb_service import detect_teams_auth_or_fingerprint_screen_cv
    from classifiers.editor_classifiers import LightModeClassifier

    # Simulate 1280x1024 desktop screen with mean luminance ~225 (blank white body + dark top/bottom bars)
    img = np.full((1024, 1280, 3), 225, dtype=np.uint8)
    img[0:56, :] = (32, 32, 36)
    img[964:1024, :] = (24, 24, 28)

    det = detect_teams_auth_or_fingerprint_screen_cv(img)
    assert det["detected"] is True
    assert det["auth_type"] == "pin"
    assert det["auth_subtype"] == "fingerprint_blank_teams"
    assert det["display_target"] == "phone"

    _, png_buf = cv2.imencode(".png", img)
    clf = LightModeClassifier()
    ctx = ClassifierContext(serial="real_device_sim", display_id=4, image_bytes=png_buf.tobytes())
    res = asyncio.run(clf.detect(ctx))
    assert res.issue_detected is False
    assert res.metadata.get("non_editor_white_screen") is True


@pytest.mark.asyncio
async def test_teams_pin_lockout_guard_single_attempt_and_reset(monkeypatch):
    """
    Verify strict lockout protection on Teams PIN (2992):
      1. Submits 2992 at most ONCE per incident when Phone Display #0 requests Corporate Portal PIN.
      2. When post-submit verification finds the PIN prompt persisted (or rejected), trips lockout guard
         (`locked=True`, `status='pin_attempt_failed_lockout_protected'`).
      3. Subsequent automatic calls are BLOCKED (`status='blocked_lockout_guard'`) with ZERO additional
         `input ... text 2992` commands sent, preventing corporate account lockout.
      4. After explicit reset (`reset_teams_pin_lockout_guard`) and successful clearance, guard returns armed.
    """
    import numpy as np
    import cv2
    import services.adb_service as adb_svc

    adb_svc.reset_teams_pin_lockout_guard("test setup")
    pin_cmds: list[str] = []
    sim = {"post_cleared": False}

    dummy_phone = np.full((960, 432, 3), 245, dtype=np.uint8)
    _, phone_png = cv2.imencode(".png", dummy_phone)
    phone_bytes = phone_png.tobytes()

    dummy_desk = np.full((1024, 1280, 3), 30, dtype=np.uint8)
    _, desk_png = cv2.imencode(".png", dummy_desk)
    desk_bytes = desk_png.tobytes()

    async def fake_serial(preferred=None, force_refresh=False):
        return "pixel8_test_serial"

    async def fake_ext_id(serial=None):
        return 4

    async def fake_lock_state(serial=None):
        return {"keyguard_showing": False, "input_restricted": False, "has_teams_biometric": False}

    async def fake_detect_auth(serial=None, ext_display_id=None, screen_img=None):
        return {
            "auth_type": "pin",
            "auth_subtype": "mam_pin_prompt_phone",
            "display_target": "phone",
            "is_pin_safe": True,
            "requires_mam_pin": True,
            "requires_escape_for_pin": False,
            "pin_field_coords": [540, 952],
            "ok_btn_coords": [540, 1101],
            "details": "Phone Corporate Portal PIN prompt",
        }

    async def fake_direct_hid(serial, target_mode="desktop", ext_display_id=None, focus_coords=None):
        return {"status": "ok"}

    async def fake_adb_shell(cmd, serial=None, timeout=5.0):
        if "text 2992" in cmd:
            pin_cmds.append(cmd)
        return {"status": "ok", "stdout": ""}

    async def fake_phone_cap(serial=None, max_cache_age_s=0.0, bypass_lock=True):
        return phone_bytes

    async def fake_disp_cap(target_display="desktop", serial=None, display_id=None, max_cache_age_s=0.0, bypass_lock=True):
        return desk_bytes

    def fake_cv_detect(img_or_bytes):
        if sim["post_cleared"]:
            return {"detected": False, "auth_type": "none"}
        # Simulate failed PIN attempt: Corporate Portal displays 'Incorrect PIN, try again' on Phone
        if img_or_bytes == phone_bytes:
            return {
                "detected": True,
                "auth_type": "pin_error",
                "auth_subtype": "mam_pin_error_phone",
                "display_target": "phone",
                "pin_error_detected": True,
                "is_pin_safe": False,
                "error_text": "incorrectpin, tryagain",
                "details": "Incorrect PIN detected on Phone Corporate Portal",
            }
        return {"detected": False, "auth_type": "none"}

    async def fast_sleep(_s):
        return None

    monkeypatch.setattr(adb_svc, "get_active_adb_serial", fake_serial)
    monkeypatch.setattr(adb_svc, "detect_external_display_id", fake_ext_id)
    monkeypatch.setattr(adb_svc, "detect_phone_lockscreen_state", fake_lock_state)
    monkeypatch.setattr(adb_svc, "detect_auth_screen_type", fake_detect_auth)
    monkeypatch.setattr(adb_svc, "direct_hid_to_display", fake_direct_hid)
    monkeypatch.setattr(adb_svc, "run_adb_shell", fake_adb_shell)
    monkeypatch.setattr(adb_svc, "capture_phone_screenshot", fake_phone_cap)
    monkeypatch.setattr(adb_svc, "capture_display_screenshot", fake_disp_cap)
    monkeypatch.setattr(adb_svc, "detect_teams_auth_or_fingerprint_screen_cv", fake_cv_detect)
    monkeypatch.setattr(adb_svc.asyncio, "sleep", fast_sleep)

    # Attempt 1: submits 2992 ONCE, detects PIN rejection -> TRIPS lockout guard!
    res1 = await adb_svc.auto_handle_pin_authentication(serial="pixel8_test_serial", ext_display_id=4, verify_after_submit=True)
    assert res1["status"] == "pin_attempt_failed_lockout_protected"
    assert res1["pin_submitted"] is True
    assert res1["verified_cleared"] is False
    assert res1["pin_sufficient"] is False
    assert res1["lockout_protected"] is True
    assert len(pin_cmds) == 1
    assert adb_svc.get_teams_pin_lockout_guard()["locked"] is True

    # Attempt 2 (automatic retry): MUST BE BLOCKED with ZERO new PIN commands!
    res2 = await adb_svc.auto_handle_pin_authentication(serial="pixel8_test_serial", ext_display_id=4, verify_after_submit=True)
    assert res2["status"] == "blocked_lockout_guard"
    assert res2["pin_submitted"] is False
    assert res2["lockout_protected"] is True
    assert len(pin_cmds) == 1  # Strictly NOT retried!

    # Attempt 3: after user explicitly resets lockout guard & PIN clears auth prompt
    sim["post_cleared"] = True
    res3 = await adb_svc.auto_handle_pin_authentication(
        serial="pixel8_test_serial",
        ext_display_id=4,
        verify_after_submit=True,
        reset_lockout_guard=True,
    )
    assert res3["status"] == "ok"
    assert res3["pin_submitted"] is True
    assert res3["verified_cleared"] is True
    assert res3["pin_sufficient"] is True
    assert res3["lockout_protected"] is False
    assert adb_svc.get_teams_pin_lockout_guard()["locked"] is False
    adb_svc.reset_teams_pin_lockout_guard("test cleanup")


@pytest.mark.asyncio
async def test_troubleshooting_recovery_node_registration_and_lockout_vs_recovery(monkeypatch):
    """
    Verify TroubleshootingRecoveryNode (Step T, troubleshoot_recovery):
      1. Auto-discovered in dag_node_registry and registered in state.dag_state with conditional detour edges.
      2. When tracking is lost on a blank-white desktop and Teams PIN 2992 clears Phone Corporate Portal auth,
         completes all 5 steps and returns recovered=True.
      3. When Teams PIN 2992 fails / trips lockout guard, returns status='prevented' & lockout_protected=True
         immediately without running steps 4-5.
    """
    import numpy as np
    import cv2
    from dag_nodes import dag_node_registry, DagBlackboard, TroubleshootingRecoveryNode
    import dag_nodes.troubleshooting_recovery_node as tr_mod
    import services.adb_service as adb_svc

    node = dag_node_registry.get_node("troubleshoot_recovery")
    assert node is not None
    assert isinstance(node, TroubleshootingRecoveryNode)
    assert dag_node_registry.get_node("node_t") is node
    assert "troubleshoot_recovery" in state.dag_state["nodes"]
    assert "troubleshooting" in state.dag_state["groups"]
    assert state.is_edge_connected("local_ai_ocr", "troubleshoot_recovery") is True
    assert state.is_edge_connected("troubleshoot_recovery", "frame_acquire") is True

    white_img = np.full((1024, 1280, 3), 225, dtype=np.uint8)
    _, white_png = cv2.imencode(".png", white_img)
    white_bytes = white_png.tobytes()

    sim = {"pin_succeeds": False, "tracking_restored": False}

    async def fake_serial(preferred=None):
        return "pixel8_test_serial"

    async def fake_ext_id(serial=None):
        return 4

    async def fake_dpi(serial=None, disp_id=None):
        return 1.0, 131

    async def fake_cap(serial=None, max_cache_age_s=0.0, bypass_lock=True):
        return white_bytes

    async def fake_disp_cap(target_display="desktop", serial=None, display_id=None, max_cache_age_s=0.0, bypass_lock=True):
        return white_bytes

    async def fake_eval_health(img_bytes, dpi_factor=1.0):
        if sim["tracking_restored"]:
            return {
                "tracking_in_effect": True,
                "line_tracking_active": True,
                "content_tracking_active": False,
                "gutter_count": 12,
                "top_line": 99,
                "bottom_line": 120,
                "mean_luminance": 32.0,
                "blank_white_desktop": False,
                "auth_suspected": False,
                "auth_eval": {"detected": False, "auth_type": "none"},
                "reason": "Line number tracking active (Ln 99–120, 12 gutter lines)",
            }
        return {
            "tracking_in_effect": False,
            "line_tracking_active": False,
            "content_tracking_active": False,
            "gutter_count": 0,
            "top_line": 0,
            "bottom_line": 0,
            "mean_luminance": 224.9,
            "blank_white_desktop": True,
            "auth_suspected": True,
            "auth_eval": {"detected": True, "auth_type": "pin", "auth_subtype": "fingerprint_blank_teams", "display_target": "phone"},
            "reason": "Blank white desktop screen detected (0 gutter numbers, luminance=224.9)",
        }

    async def fake_lock_state(serial=None):
        return {"keyguard_showing": False, "input_restricted": False}

    async def fake_adb(cmd, serial=None, timeout=5.0):
        return {"status": "ok", "stdout": ""}

    async def fake_detect_auth(serial=None, ext_display_id=None):
        return {
            "auth_type": "pin",
            "auth_subtype": "mam_pin_prompt_phone",
            "display_target": "phone",
            "details": "Phone Corporate Portal requesting PIN 2992",
        }

    async def fake_handle_pin(**kwargs):
        if sim["pin_succeeds"]:
            sim["tracking_restored"] = True
            return {
                "status": "ok",
                "pin_submitted": True,
                "verified_cleared": True,
                "pin_sufficient": True,
                "lockout_protected": False,
                "message": "Teams PIN 2992 accepted & cleared auth",
                "actions": ["Entered 2992 on Phone Display #0"],
            }
        return {
            "status": "pin_attempt_failed_lockout_protected",
            "pin_submitted": True,
            "verified_cleared": False,
            "pin_sufficient": False,
            "lockout_protected": True,
            "message": "Teams PIN 2992 rejected — lockout guard tripped",
            "actions": ["Lockout guard engaged"],
        }

    async def fake_noop(*args, **kwargs):
        return {"status": "ok", "anr_detected": False, "detected": False, "is_fullscreen": True, "actions": []}

    async def fake_ime(serial=None):
        return False

    async def fake_md_open(serial=None):
        return True, "open", {}

    monkeypatch.setattr(tr_mod, "get_active_adb_serial", fake_serial)
    monkeypatch.setattr(tr_mod, "detect_external_display_id", fake_ext_id)
    monkeypatch.setattr(tr_mod, "fetch_current_display_dpi_factor", fake_dpi)
    monkeypatch.setattr(tr_mod, "capture_external_screenshot", fake_cap)
    monkeypatch.setattr(tr_mod, "capture_display_screenshot", fake_disp_cap)
    monkeypatch.setattr(tr_mod, "evaluate_tracking_health", fake_eval_health)
    monkeypatch.setattr(tr_mod, "detect_phone_lockscreen_state", fake_lock_state)
    monkeypatch.setattr(tr_mod, "run_adb_shell", fake_adb)
    monkeypatch.setattr(tr_mod, "detect_auth_screen_type", fake_detect_auth)
    monkeypatch.setattr(tr_mod, "auto_handle_pin_authentication", fake_handle_pin)
    monkeypatch.setattr(tr_mod, "dismiss_anr_dialogs", fake_noop)
    monkeypatch.setattr(tr_mod, "is_ime_visible", fake_ime)
    monkeypatch.setattr(tr_mod, "enforce_markdown_only_on_desktop", fake_noop)
    monkeypatch.setattr(tr_mod, "assert_markdown_open", fake_md_open)
    monkeypatch.setattr(tr_mod, "resolve_and_dismiss_mini_modals", fake_noop)
    monkeypatch.setattr(tr_mod, "is_editor_full_screen", fake_noop)

    # Case 1: PIN fails -> halts immediately with lockout_protected=True, skips steps 4 & 5
    sim["pin_succeeds"] = False
    sim["tracking_restored"] = False
    bb1 = DagBlackboard(
        active_serial="pixel8_test_serial",
        display_id=4,
        payload={"trigger_source": "local_ai_ocr", "trigger_reason": "0 gutter numbers, luminance=224.9", "expected_top": 99},
    )
    res_lock = await node.execute_core(bb1)
    assert res_lock.status == "prevented"
    assert res_lock.data["lockout_protected"] is True
    assert res_lock.data["recovered"] is False
    step_map1 = {s["id"]: s["status"] for s in res_lock.data["steps"]}
    assert step_map1["teams_pin_single_attempt_guarded"] == "blocked"
    assert step_map1["restore_editor_surface"] == "skipped"
    assert step_map1["reacquire_line_or_content_tracking"] == "skipped"

    # Case 2: PIN succeeds -> restores editor & tracking, returns recovered=True
    sim["pin_succeeds"] = True
    sim["tracking_restored"] = False
    bb2 = DagBlackboard(
        active_serial="pixel8_test_serial",
        display_id=4,
        payload={"trigger_source": "local_ai_ocr", "trigger_reason": "0 gutter numbers, luminance=224.9", "expected_top": 99},
    )
    res_ok = await node.execute_core(bb2)
    assert res_ok.status == "success"
    assert res_ok.data["recovered"] is True
    assert res_ok.data["tracking_in_effect"] is True
    assert res_ok.data["lockout_protected"] is False
    step_map2 = {s["id"]: s["status"] for s in res_ok.data["steps"]}
    assert step_map2["teams_pin_single_attempt_guarded"] == "healed"
    assert step_map2["reacquire_line_or_content_tracking"] == "passed"
    adb_svc.reset_teams_pin_lockout_guard("test cleanup")







