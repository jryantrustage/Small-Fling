import pytest
import asyncio
from unittest.mock import AsyncMock, patch
import numpy as np

from classifiers.editor_classifiers import MarkdownFullScreenClassifier
from classifiers.base import ClassifierContext
from classifiers.registry import classifier_registry
from services.adb_service import is_editor_full_screen


@pytest.mark.asyncio
async def test_markdown_fullscreen_classifier_registered():
    clf = classifier_registry.get_classifier("markdown_fullscreen")
    assert clf is not None
    assert clf.id == "markdown_fullscreen"
    assert "full screen" in clf.issue_description.lower()


@pytest.mark.asyncio
async def test_is_editor_full_screen_detection_fullscreen():
    mock_stdout = """
Display #9 (activities from top to bottom):
  * Task{8f240cd #321 type=standard A=10328:com.microsoft.teams U=0 visible=true visibleRequested=true mode=fullscreen translucent=false sz=1}
    bounds=[0,0][1920,1080]
    * Hist  #0: ActivityRecord{262956644 u0 com.microsoft.teams/com.microsoft.skype.teams.files.open.views.FilePreviewActivity t321}
"""
    with patch("services.adb_service.get_active_adb_serial", return_value="test-serial"), \
         patch("services.adb_service.detect_external_display_id", return_value=9), \
         patch("services.adb_service.get_display_dimensions", return_value=(1920, 1080)), \
         patch("services.adb_service.run_adb_shell", return_value={"status": "ok", "stdout": mock_stdout}):
        
        status = await is_editor_full_screen("test-serial", 9)
        assert status["is_fullscreen"] is True
        assert status["mode"] == "fullscreen"
        assert status["task_id"] == 321


@pytest.mark.asyncio
async def test_is_editor_full_screen_detection_freeform():
    mock_stdout = """
Display #9 (activities from top to bottom):
  * Task{8f240cd #321 type=standard A=10328:com.microsoft.teams U=0 visible=true visibleRequested=true mode=freeform translucent=false sz=1}
    bounds=[100,100][1200,800]
    * Hist  #0: ActivityRecord{262956644 u0 com.microsoft.teams/com.microsoft.skype.teams.files.open.views.FilePreviewActivity t321}
"""
    with patch("services.adb_service.get_active_adb_serial", return_value="test-serial"), \
         patch("services.adb_service.detect_external_display_id", return_value=9), \
         patch("services.adb_service.get_display_dimensions", return_value=(1920, 1080)), \
         patch("services.adb_service.run_adb_shell", return_value={"status": "ok", "stdout": mock_stdout}):
        
        status = await is_editor_full_screen("test-serial", 9)
        assert status["is_fullscreen"] is False
        assert status["mode"] == "freeform"
        assert status["task_id"] == 321
        assert "freeform window mode" in status["reason"]

        clf = MarkdownFullScreenClassifier()
        ctx = ClassifierContext(serial="test-serial", display_id=9)
        res = await clf.detect(ctx)
        assert res.issue_detected is True
        assert res.classifier_id == "markdown_fullscreen"


@pytest.mark.asyncio
async def test_is_editor_full_screen_detection_small_bounds():
    mock_stdout = """
Display #9 (activities from top to bottom):
  * Task{8f240cd #321 type=standard A=10328:com.microsoft.teams U=0 visible=true visibleRequested=true mode=fullscreen translucent=false sz=1}
    mBounds=Rect(300, 200 - 1400, 800)
    * Hist  #0: ActivityRecord{262956644 u0 com.microsoft.teams/com.microsoft.skype.teams.files.open.views.FilePreviewActivity t321}
"""
    with patch("services.adb_service.get_active_adb_serial", return_value="test-serial"), \
         patch("services.adb_service.detect_external_display_id", return_value=9), \
         patch("services.adb_service.get_display_dimensions", return_value=(1920, 1080)), \
         patch("services.adb_service.run_adb_shell", return_value={"status": "ok", "stdout": mock_stdout}):
        
        status = await is_editor_full_screen("test-serial", 9)
        assert status["is_fullscreen"] is False
        assert "smaller than display viewport" in status["reason"]


@pytest.mark.asyncio
async def test_markdown_fullscreen_fix():
    clf = MarkdownFullScreenClassifier()
    ctx = ClassifierContext(serial="test-serial", display_id=9)

    with patch("classifiers.editor_classifiers.get_active_adb_serial", return_value="test-serial"), \
         patch("classifiers.editor_classifiers.detect_external_display_id", return_value=9), \
         patch("classifiers.editor_classifiers.auto_fix_viewport", return_value={"status": "ok", "is_fullscreen": True}):
        
        fix_res = await clf.fix(ctx)
        assert fix_res.success is True
        assert len(fix_res.actions_taken) > 0


@pytest.mark.asyncio
async def test_is_editor_full_screen_top_resumed_priority_over_background_task():
    # Background task t53 has freeform floating bounds, but foreground topResumedActivity is t62 with full desktop bounds
    mock_stdout = """
Display #4 (activities from top to bottom):
  * Task{e45a259 #59 name=Desk type=undefined U=0 visible=true visibleRequested=true mode=freeform translucent=true sz=5}
    * Task{605e102 #62 type=standard A=10328:com.microsoft.teams U=0 rootTaskId=59 visible=true visibleRequested=true mode=freeform translucent=false sz=1}
      mBounds=Rect(0, 39 - 1920, 1003)
      topResumedActivity=ActivityRecord{194478850 u0 com.microsoft.teams/com.microsoft.skype.teams.files.open.views.FilePreviewActivity t62}
      * Hist  #0: ActivityRecord{194478850 u0 com.microsoft.teams/com.microsoft.skype.teams.files.open.views.FilePreviewActivity t62}
    * Task{1122334 #53 type=standard A=10328:com.microsoft.teams U=0 rootTaskId=59 visible=false mode=freeform sz=1}
      mBounds=Rect(453, 159 - 1835, 936)
      * Hist  #0: ActivityRecord{193579778 u0 com.microsoft.teams/com.microsoft.skype.teams.files.open.views.FilePreviewActivity t53}
"""
    with patch("services.adb_service.get_active_adb_serial", return_value="test-serial"), \
         patch("services.adb_service.detect_external_display_id", return_value=4), \
         patch("services.adb_service.get_display_dimensions", return_value=(1920, 1080)), \
         patch("services.adb_service.run_adb_shell", return_value={"status": "ok", "stdout": mock_stdout}):
        
        status = await is_editor_full_screen("test-serial", 4)
        assert status["is_fullscreen"] is True
        assert status["task_id"] == 62
        assert status["bounds"] == [0, 39, 1920, 1003]


@pytest.mark.asyncio
async def test_is_editor_full_screen_keyboard_visible_not_flagged_as_freeform():
    # When soft keyboard is visible, height is compressed (e.g. 600px), but width is full 1920
    mock_stdout = """
Display #4 (activities from top to bottom):
  * Task{e45a259 #59 name=Desk type=undefined U=0 visible=true visibleRequested=true mode=freeform translucent=true sz=5}
    * Task{605e102 #62 type=standard A=10328:com.microsoft.teams U=0 rootTaskId=59 visible=true visibleRequested=true mode=freeform translucent=false sz=1}
      mBounds=Rect(0, 39 - 1920, 650)
      topResumedActivity=ActivityRecord{194478850 u0 com.microsoft.teams/com.microsoft.skype.teams.files.open.views.FilePreviewActivity t62}
      * Hist  #0: ActivityRecord{194478850 u0 com.microsoft.teams/com.microsoft.skype.teams.files.open.views.FilePreviewActivity t62}
"""
    with patch("services.adb_service.get_active_adb_serial", return_value="test-serial"), \
         patch("services.adb_service.detect_external_display_id", return_value=4), \
         patch("services.adb_service.get_display_dimensions", return_value=(1920, 1080)), \
         patch("services.adb_service.is_ime_visible", return_value=True), \
         patch("services.adb_service.run_adb_shell", return_value={"status": "ok", "stdout": mock_stdout}):
        
        status = await is_editor_full_screen("test-serial", 4)
        assert status["is_fullscreen"] is True
        assert status["task_id"] == 62


def _make_synthetic_desktop_frame(
    width: int = 1280,
    height: int = 1024,
    maximized: bool = False,
    dark_mode: bool = False,
    right_edge: int = 1096,
    bottom_edge: int = 946,
    include_bg_restore: bool = True,
) -> np.ndarray:
    """Synthesizes an Android Desktop Mode Teams Markdown frame matching real 1280x1024 geometry."""
    import cv2

    img = np.full((height, width, 3), 14, dtype=np.uint8)
    # Top status bar
    img[:38, :] = (28, 30, 32)
    # Background maximized Teams window caption strip
    img[38:105, :] = (14, 14, 14)

    win_r = width if maximized else right_edge
    win_b = height if maximized else bottom_edge
    # Foreground Teams caption bar
    img[38:105, :win_r] = (31, 31, 31)
    # File header bar
    img[105:190, :win_r] = (20, 20, 20)
    # Editor body canvas (Light or Dark Mode)
    body_color = (30, 30, 30) if dark_mode else (250, 250, 250)
    img[190:win_b, :win_r] = body_color
    # Draw some synthetic text lines so body_std > 20 (never blank white)
    text_color = (220, 180, 140) if dark_mode else (40, 80, 180)
    for row_y in range(260, min(win_b - 20, 860), 32):
        cv2.line(img, (20, row_y), (min(win_r - 40, 620), row_y), text_color, 3)

    def _draw_caption_controls(br_x: int, is_restore: bool, bright: int = 230):
        col = (bright, bright, bright)
        close_cx = br_x - 44
        mid_cx = close_cx - 77
        min_cx = mid_cx - 77
        cy = 72
        # Minimize '—'
        cv2.rectangle(img, (min_cx - 10, cy + 7), (min_cx + 10, cy + 9), col, -1)
        if is_restore:
            # Double overlapping squares '❐' (two distinct connected components like real Android Desktop)
            cv2.rectangle(img, (mid_cx - 2, cy - 9), (mid_cx + 11, cy + 4), col, 2)
            # Bottom-left L-bracket separated by 2px gap
            cv2.line(img, (mid_cx - 8, cy - 2), (mid_cx - 8, cy + 10), col, 2)
            cv2.line(img, (mid_cx - 8, cy + 10), (mid_cx + 4, cy + 10), col, 2)
        else:
            # Single hollow square Maximize '□'
            cv2.rectangle(img, (mid_cx - 10, cy - 9), (mid_cx + 9, cy + 9), col, 2)
        # Close '×'
        cv2.line(img, (close_cx - 7, cy - 7), (close_cx + 7, cy + 7), col, 2)
        cv2.line(img, (close_cx + 7, cy - 7), (close_cx - 7, cy + 7), col, 2)

    if not maximized and include_bg_restore:
        _draw_caption_controls(width, is_restore=True, bright=165)
    _draw_caption_controls(win_r, is_restore=maximized, bright=230)
    return img


@pytest.mark.asyncio
async def test_is_editor_full_screen_detects_negative_left_shifted_bounds():
    """
    When Android Desktop Mode shifts a freeform window off-screen to the left
    (e.g. bounds=[-185,38][1095,950] on 1280x1024), w_span == 1280 yet the entire
    line number gutter is clipped off-screen. is_editor_full_screen MUST detect this.
    """
    mock_stdout = """
Display #4 (activities from top to bottom):
  * Task{605e102 #62 type=standard A=10328:com.microsoft.teams U=0 visible=true visibleRequested=true mode=freeform translucent=false sz=1}
    bounds=[-185,38][1095,950]
    topResumedActivity=ActivityRecord{194478850 u0 com.microsoft.teams/com.microsoft.skype.teams.files.open.views.FilePreviewActivity t62}
    * Hist  #0: ActivityRecord{194478850 u0 com.microsoft.teams/com.microsoft.skype.teams.files.open.views.FilePreviewActivity t62}
"""
    with patch("services.adb_service.get_active_adb_serial", return_value="test-serial"), \
         patch("services.adb_service.detect_external_display_id", return_value=4), \
         patch("services.adb_service.get_display_dimensions", return_value=(1280, 1024)), \
         patch("services.adb_service.run_adb_shell", return_value={"status": "ok", "stdout": mock_stdout}):

        status = await is_editor_full_screen("test-serial", 4)
        assert status["is_fullscreen"] is False
        assert status["gutter_clipped"] is True
        assert status["window_reposition_required"] is True
        assert status["bounds"] == [-185, 38, 1095, 950]
        assert "shifted off-screen left" in status["reason"]
        mx, my = status["maximize_button"]
        assert 900 <= mx <= 1020
        assert 50 <= my <= 95


def test_caption_cv_detects_maximize_square_vs_restore_icon_light_and_dark():
    """
    Verifies _detect_window_caption_controls_cv and _detect_floating_teams_window_cv:
      - Detect unmaximized left-shifted window in BOTH Light Mode and Dark Mode
      - Lock onto foreground '□' Maximize control (~[975, 72]), NEVER background '❐' Restore (~[1158, 72])
      - Return None (no false positive) for maximized windows displaying '❐' Restore
    """
    from services.adb_service import _detect_window_caption_controls_cv, _detect_floating_teams_window_cv

    # 1. Left-shifted Light Mode window with background maximized Teams window showing '❐'
    img_light_clipped = _make_synthetic_desktop_frame(maximized=False, dark_mode=False, right_edge=1096)
    cap_lc = _detect_window_caption_controls_cv(img_light_clipped, 1280, 1024)
    assert cap_lc["has_maximize_icon"] is True
    assert abs(cap_lc["maximize_button"][0] - 975) <= 6
    assert abs(cap_lc["maximize_button"][1] - 72) <= 6

    flt_lc = _detect_floating_teams_window_cv(img_light_clipped, 1280, 1024, fast_cv_only=True)
    assert flt_lc is not None
    assert flt_lc["gutter_clipped"] is True
    assert abs(flt_lc["maximize_button"][0] - 975) <= 6

    # 2. Left-shifted Dark Mode window (dark background, still shows '□' Maximize icon!)
    img_dark_clipped = _make_synthetic_desktop_frame(maximized=False, dark_mode=True, right_edge=1096)
    flt_dc = _detect_floating_teams_window_cv(img_dark_clipped, 1280, 1024, fast_cv_only=True)
    assert flt_dc is not None
    assert abs(flt_dc["maximize_button"][0] - 975) <= 6

    # 3. Maximized Light Mode window showing '❐' Restore -> MUST NOT trigger maximize!
    img_light_max = _make_synthetic_desktop_frame(maximized=True, dark_mode=False)
    cap_lm = _detect_window_caption_controls_cv(img_light_max, 1280, 1024)
    assert cap_lm["has_maximize_icon"] is False
    assert cap_lm["has_restore_icon"] is True
    assert _detect_floating_teams_window_cv(img_light_max, 1280, 1024, fast_cv_only=True) is None

    # 4. Maximized Dark Mode window showing '❐' Restore -> MUST NOT trigger maximize!
    img_dark_max = _make_synthetic_desktop_frame(maximized=True, dark_mode=True)
    cap_dm = _detect_window_caption_controls_cv(img_dark_max, 1280, 1024)
    assert cap_dm["has_maximize_icon"] is False
    assert cap_dm["has_restore_icon"] is True
    assert _detect_floating_teams_window_cv(img_dark_max, 1280, 1024, fast_cv_only=True) is None


@pytest.mark.asyncio
async def test_maximize_floating_window_clicks_square_control_and_drag_fallback():
    """
    Verifies maximize_floating_markdown_window clicks exact '□' coordinates first,
    and falls back to caption-bar drag reposition if taps do not immediately maximize.
    """
    import cv2
    from services.adb_service import maximize_floating_markdown_window

    img_clipped = _make_synthetic_desktop_frame(maximized=False, dark_mode=False, right_edge=1096)
    img_max = _make_synthetic_desktop_frame(maximized=True, dark_mode=False)
    _, clipped_png = cv2.imencode(".png", img_clipped)
    _, max_png = cv2.imencode(".png", img_max)
    clipped_bytes = clipped_png.tobytes()
    max_bytes = max_png.tobytes()

    adb_cmds = []

    async def fake_adb(cmd, serial=None, timeout=5.0):
        adb_cmds.append(cmd)
        return {"status": "ok", "stdout": ""}

    # Case A: Tap on '□' immediately maximizes
    fs_calls = {"n": 0}

    async def fake_fs_immediate(serial=None, display_id=None, image_bytes=None):
        fs_calls["n"] += 1
        if fs_calls["n"] == 1:
            return {
                "is_fullscreen": False,
                "mode": "freeform_cv",
                "bounds": [0, 38, 1096, 946],
                "maximize_button": [974, 72],
                "gutter_clipped": True,
                "display_dimensions": [1280, 1024],
                "task_id": 62,
                "reason": "Left-shifted window clipping line gutter",
            }
        return {"is_fullscreen": True, "mode": "freeform", "bounds": [0, 38, 1280, 1024], "display_dimensions": [1280, 1024]}

    with patch("services.adb_service.get_active_adb_serial", return_value="pixel8_live_serial"), \
         patch("services.adb_service.detect_external_display_id", return_value=4), \
         patch("services.adb_service.is_editor_full_screen", side_effect=fake_fs_immediate), \
         patch("services.adb_service.capture_external_screenshot", return_value=max_bytes), \
         patch("services.adb_service.dismiss_keyboard", return_value=True), \
         patch("services.adb_service.run_adb_shell", side_effect=fake_adb), \
         patch("services.adb_service.asyncio.sleep", new=AsyncMock()):

        res = await maximize_floating_markdown_window("pixel8_live_serial", 4, image_bytes=clipped_bytes)
        assert res["maximized"] is True
        assert res["was_floating"] is True
        assert res["gutter_clipped_before"] is True
        assert res["clicked_coords"] == [974, 72]
        assert any("input -d 4 tap 974 72" in c for c in adb_cmds)

    # Case B: Both taps leave window floating -> caption-bar drag reposition runs and maximizes
    adb_cmds.clear()
    fs_calls2 = {"n": 0}

    async def fake_fs_reposition(serial=None, display_id=None, image_bytes=None):
        fs_calls2["n"] += 1
        if fs_calls2["n"] <= 3:
            return {
                "is_fullscreen": False,
                "mode": "freeform_cv",
                "bounds": [-185, 38, 1095, 946],
                "maximize_button": [974, 72],
                "gutter_clipped": True,
                "display_dimensions": [1280, 1024],
                "task_id": 62,
                "reason": "Left-shifted window clipping line gutter",
            }
        return {"is_fullscreen": True, "mode": "freeform", "bounds": [0, 38, 1280, 1024], "display_dimensions": [1280, 1024]}

    with patch("services.adb_service.get_active_adb_serial", return_value="pixel8_live_serial"), \
         patch("services.adb_service.detect_external_display_id", return_value=4), \
         patch("services.adb_service.is_editor_full_screen", side_effect=fake_fs_reposition), \
         patch("services.adb_service.capture_external_screenshot", return_value=max_bytes), \
         patch("services.adb_service.dismiss_keyboard", return_value=True), \
         patch("services.adb_service.run_adb_shell", side_effect=fake_adb), \
         patch("services.adb_service.asyncio.sleep", new=AsyncMock()):

        res2 = await maximize_floating_markdown_window("pixel8_live_serial", 4, image_bytes=clipped_bytes)
        assert res2["maximized"] is True
        assert res2["was_repositioned"] is True
        assert any("swipe" in c for c in adb_cmds)


@pytest.mark.asyncio
async def test_maximize_observation_action_and_node_t_recovery_on_clipped_light_window():
    """
    End-to-end verification:
      1. MaximizeEditorWindowAction is registered in observation_action_registry with top priority (12)
         and detects left-shifted gutter-clipped frames via CV.
      2. TroubleshootingRecoveryNode (Node T) Step 1 flags window_unmaximized=True (NOT blank_white_desktop),
         Step 4 clicks Maximize '□', re-captures, switches Light->Dark Mode even when luminance >= 200,
         and Step 5 confirms recovered=True.
    """
    import cv2
    from observation_actions import observation_action_registry
    from observation_actions.base_action import ObservationContext
    from dag_nodes.base import DagBlackboard
    import dag_nodes.troubleshooting_recovery_node as tr_mod

    act = observation_action_registry.get_action("window_not_maximized_gutter_clipped")
    assert act is not None
    assert act.priority == 12
    assert observation_action_registry.get_action("gutter_clipped_maximize") is act

    img_clipped = _make_synthetic_desktop_frame(maximized=False, dark_mode=False, right_edge=1096)
    _, clipped_png = cv2.imencode(".png", img_clipped)
    clipped_bytes = clipped_png.tobytes()

    ctx = ObservationContext(
        serial="pixel8_live_serial",
        display_id=4,
        image_bytes=clipped_bytes,
        node_id="frame_acquire",
    )
    detected, reason, details = await act.detect_by_observation(ctx)
    assert detected is True
    assert details["gutter_clipped"] is True
    assert details["target_coordinates"] is not None

    # Verify evaluate_tracking_health_sync on clipped Light Mode frame does NOT misclassify as blank_white_desktop
    with patch("ocr_engine.find_gutter_numbers_cluster", return_value=[]):
        health = tr_mod.evaluate_tracking_health_sync(clipped_bytes)
    assert health["tracking_in_effect"] is False
    assert health["window_unmaximized"] is True
    assert health["gutter_clipped"] is True
    assert health["blank_white_desktop"] is False
    assert health["auth_suspected"] is False

    # Verify Node T Step 4 maximizes AND switches Light->Dark even when luminance=218.5 (>= 200)
    node_t = tr_mod.TroubleshootingRecoveryNode()
    sim = {"maximized": False, "dark_called": False}

    async def fake_eval_health(img_b, dpi_factor=1.0):
        if sim["maximized"] and sim["dark_called"]:
            return {
                "tracking_in_effect": True,
                "line_tracking_active": True,
                "content_tracking_active": False,
                "gutter_count": 20,
                "top_line": 1,
                "bottom_line": 20,
                "mean_luminance": 28.0,
                "body_std": 45.0,
                "blank_white_desktop": False,
                "auth_suspected": False,
                "window_unmaximized": False,
                "gutter_clipped": False,
                "auth_eval": {"detected": False, "auth_type": "none"},
                "reason": "Line number tracking active (Ln 1–20, 20 gutter lines)",
            }
        if sim["maximized"]:
            return {
                "tracking_in_effect": False,
                "line_tracking_active": False,
                "content_tracking_active": False,
                "gutter_count": 0,
                "top_line": 0,
                "bottom_line": 0,
                "mean_luminance": 218.5,
                "body_std": 42.0,
                "blank_white_desktop": False,
                "auth_suspected": False,
                "window_unmaximized": False,
                "gutter_clipped": False,
                "auth_eval": {"detected": False, "auth_type": "none"},
                "reason": "Light mode active after maximize",
            }
        return {
            "tracking_in_effect": False,
            "line_tracking_active": False,
            "content_tracking_active": False,
            "gutter_count": 0,
            "top_line": 0,
            "bottom_line": 0,
            "mean_luminance": 164.1,
            "body_std": 48.0,
            "blank_white_desktop": False,
            "auth_suspected": False,
            "window_unmaximized": True,
            "gutter_clipped": True,
            "maximize_button": [974, 72],
            "auth_eval": {"detected": False, "auth_type": "none"},
            "reason": "Line gutter not showing — Markdown window is unmaximized/shifted",
        }

    async def fake_fs(serial=None, disp_id=None, image_bytes=None):
        return {
            "is_fullscreen": sim["maximized"],
            "bounds": [0, 38, 1096, 946],
            "maximize_button": [974, 72],
            "gutter_clipped": not sim["maximized"],
            "reason": "Left-shifted window clipping line gutter",
        }

    async def fake_max(serial=None, disp_id=None, image_bytes=None):
        sim["maximized"] = True
        return {"maximized": True, "was_floating": True, "clicked_coords": [974, 72], "snapshot_bytes": clipped_bytes, "actions": ["Maximized"]}

    async def fake_dark(serial=None, display_id=None):
        sim["dark_called"] = True
        return {"success": True, "actions": ["Switched to Dark Mode"]}

    async def fake_noop(*args, **kwargs):
        return {"status": "ok", "anr_detected": False, "detected": False, "auth_type": "none", "actions": []}

    with patch.object(tr_mod, "get_active_adb_serial", return_value="pixel8_live_serial"), \
         patch.object(tr_mod, "detect_external_display_id", return_value=4), \
         patch.object(tr_mod, "fetch_current_display_dpi_factor", return_value=(1.0, 131)), \
         patch.object(tr_mod, "capture_external_screenshot", return_value=clipped_bytes), \
         patch.object(tr_mod, "capture_display_screenshot", return_value=clipped_bytes), \
         patch.object(tr_mod, "evaluate_tracking_health", side_effect=fake_eval_health), \
         patch.object(tr_mod, "detect_phone_lockscreen_state", return_value={"keyguard_showing": False, "input_restricted": False}), \
         patch.object(tr_mod, "detect_auth_screen_type", return_value={"auth_type": "none", "details": "clean"}), \
         patch.object(tr_mod, "dismiss_anr_dialogs", side_effect=fake_noop), \
         patch.object(tr_mod, "is_ime_visible", return_value=False), \
         patch.object(tr_mod, "enforce_markdown_only_on_desktop", side_effect=fake_noop), \
         patch.object(tr_mod, "assert_markdown_open", return_value=(True, "open", {})), \
         patch.object(tr_mod, "resolve_and_dismiss_mini_modals", side_effect=fake_noop), \
         patch.object(tr_mod, "is_editor_full_screen", side_effect=fake_fs), \
         patch.object(tr_mod, "maximize_floating_markdown_window", side_effect=fake_max), \
         patch.object(tr_mod, "enable_edit_mode", side_effect=fake_noop), \
         patch.object(tr_mod, "select_dark_mode", side_effect=fake_dark):

        bb = DagBlackboard(
            active_serial="pixel8_live_serial",
            display_id=4,
            current_image_bytes=clipped_bytes,
            payload={"trigger_source": "local_ai_ocr", "trigger_reason": "0 gutter numbers, luminance=164.1", "expected_top": 1},
        )
        res_t = await node_t.execute_core(bb)
        assert res_t.status == "success"
        assert res_t.data["recovered"] is True
        assert sim["maximized"] is True
        assert sim["dark_called"] is True


@pytest.mark.asyncio
async def test_dag_graph_executor_detours_on_tracking_lost_and_loops_back():
    """
    Verifies DagGraphExecutor routes ON_TRACKING_LOST errors to troubleshoot_recovery
    and loops back via ON_RECOVERED to resume the capture chain cleanly.
    """
    from dag_nodes.base import BaseDagNode, DagBlackboard, NodeExecutionResult
    from dag_nodes.registry import NodeRegistry
    from dag_nodes.executor import DagGraphExecutor
    from services import state

    calls = []

    class FlakyCaptureNode(BaseDagNode):
        id = "frame_acquire"
        title = "Flaky Capture"

        def __init__(self):
            super().__init__()
            self.attached_actions = []

        async def execute_core(self, blackboard: DagBlackboard) -> NodeExecutionResult:
            calls.append("frame_acquire")
            if len([c for c in calls if c == "frame_acquire"]) == 1:
                return NodeExecutionResult(status="error", node_id=self.id, error="0 gutter lines (window unmaximized)")
            return NodeExecutionResult(status="success", node_id=self.id, message="Captured after maximize")

    class StubTroubleshootNode(BaseDagNode):
        id = "troubleshoot_recovery"
        title = "Troubleshoot"

        def __init__(self):
            super().__init__()
            self.attached_actions = []

        async def execute_core(self, blackboard: DagBlackboard) -> NodeExecutionResult:
            calls.append("troubleshoot_recovery")
            return NodeExecutionResult(
                status="success",
                node_id=self.id,
                message="Maximized window & recovered tracking",
                data={"recovered": True},
            )

    class EndOcrNode(BaseDagNode):
        id = "local_ai_ocr"
        title = "OCR"

        def __init__(self):
            super().__init__()
            self.attached_actions = []

        async def execute_core(self, blackboard: DagBlackboard) -> NodeExecutionResult:
            calls.append("local_ai_ocr")
            return NodeExecutionResult(status="success", node_id=self.id, message="OCR ok")

    reg = NodeRegistry(auto_discover=False)
    reg.register(FlakyCaptureNode())
    reg.register(StubTroubleshootNode())
    reg.register(EndOcrNode())

    orig_edges = list(state.dag_state.get("edges", []))
    try:
        state.dag_state["edges"] = [
            {"id": "fa->ocr", "from": "frame_acquire", "to": "local_ai_ocr", "enabled": True, "condition": "ON_SUCCESS"},
            {"id": "fa->tr", "from": "frame_acquire", "to": "troubleshoot_recovery", "enabled": True, "condition": "ON_TRACKING_LOST"},
            {"id": "tr->fa", "from": "troubleshoot_recovery", "to": "frame_acquire", "enabled": True, "condition": "ON_RECOVERED"},
        ]
        ex = DagGraphExecutor(registry=reg)
        hist = await ex.execute_from("frame_acquire", blackboard=DagBlackboard(active_serial="mock:9999"), max_steps=10)
        assert calls == ["frame_acquire", "troubleshoot_recovery", "frame_acquire", "local_ai_ocr"]
        assert hist[-1].status == "success"
        assert hist[-1].node_id == "local_ai_ocr"
    finally:
        state.dag_state["edges"] = orig_edges


def test_alignment_engine_surfaces_maximize_button_box_on_clipped_window():
    """
    Verifies detect_teams_markdown_alignment reports window_maximized=False,
    gutter_clipped=True, maximize_button_coords centered on '□', and a red
    window_maximize bounding box on a left-shifted unmaximized window.
    """
    import cv2
    from alignment_engine import detect_teams_markdown_alignment

    img_clipped = _make_synthetic_desktop_frame(maximized=False, dark_mode=False, right_edge=1096)
    _, clipped_png = cv2.imencode(".png", img_clipped)
    clipped_bytes = clipped_png.tobytes()

    res = detect_teams_markdown_alignment(clipped_bytes, dpi_factor=1.0)
    assert res["is_aligned"] is False
    assert res["window_maximized"] is False
    assert res["gutter_clipped"] is True
    assert res["maximize_button_coords"] is not None
    assert abs(res["maximize_button_coords"][0] - 975) <= 6
    assert abs(res["maximize_button_coords"][1] - 72) <= 6
    assert "window_maximize" in res["boxes"]
    assert res["boxes"]["window_maximize"]["status"] == "FAILED"
    assert res["boxes"]["window_maximize"]["gutter_clipped"] is True


@pytest.mark.asyncio
async def test_local_ai_ocr_inline_heals_clipped_window_before_aborting(tmp_path):
    """
    Verifies LocalAiOcrNode catches an invalid_editor_frame caused by an unmaximized
    gutter-clipped Markdown window, triggers WINDOW_GUTTER_CLIPPED_MAXIMIZE inline,
    maximizes via '□', recaptures, and succeeds on the inline OCR retry without aborting.
    """
    import cv2
    from dag_nodes.local_ai_ocr_node import LocalAiOcrNode
    from dag_nodes.base import DagBlackboard

    img_clipped = _make_synthetic_desktop_frame(maximized=False, dark_mode=False, right_edge=1096)
    img_max_dark = _make_synthetic_desktop_frame(maximized=True, dark_mode=True)
    _, clipped_png = cv2.imencode(".png", img_clipped)
    _, max_png = cv2.imencode(".png", img_max_dark)
    clipped_bytes = clipped_png.tobytes()
    max_bytes = max_png.tobytes()

    frame_file = tmp_path / "clipped_frame.png"
    frame_file.write_bytes(clipped_bytes)

    scan_calls = {"n": 0}
    queued_events = []

    def fake_worker_scan(path_str):
        scan_calls["n"] += 1
        if scan_calls["n"] == 1:
            return {
                "invalid_editor_frame": True,
                "invalid_editor_reason": "0 gutter numbers, luminance=164.1",
                "lines": [],
            }
        return {
            "invalid_editor_frame": False,
            "lines": [
                {"line_number": 1, "text": "# DIXUI_impact (Part 1 of 9)"},
                {"line_number": 2, "text": ""},
            ],
        }

    def fake_rescan(*args, **kwargs):
        return (
            [
                {"line_number": 1, "text": "# DIXUI_impact (Part 1 of 9)"},
                {"line_number": 2, "text": "Verified line content"},
            ],
            [1, 2],
        )

    async def fake_queue_event(**kwargs):
        queued_events.append(kwargs.get("event_type"))
        handler = kwargs.get("handler")
        res = await handler() if handler else {}
        return {"status": "ok", "result": res}

    async def fake_fs(ser, did, image_bytes=None):
        return {
            "is_fullscreen": False,
            "bounds": [-185, 38, 1095, 950],
            "maximize_button": [974, 72],
            "gutter_clipped": True,
            "reason": "Left-shifted window clipping line gutter",
        }

    async def fake_max(serial=None, display_id=None, image_bytes=None):
        return {
            "maximized": True,
            "was_floating": True,
            "clicked_coords": [974, 72],
            "snapshot_bytes": max_bytes,
            "actions": ["Clicked Maximize (□) at (974, 72)"],
        }

    node = LocalAiOcrNode()
    bb = DagBlackboard(
        active_serial="pixel8_live_serial",
        display_id=4,
        current_image_path=frame_file,
        current_image_bytes=clipped_bytes,
        top_line=1,
        config={"headless_mode": True, "save_to_document": False, "expected_top": 1},
    )

    with patch("ocr_engine.worker_scan_image", side_effect=fake_worker_scan), \
         patch("services.ocr_service.rescan_lines_on_image_sync", side_effect=fake_rescan), \
         patch("services.adb_service.detect_external_display_id", return_value=4), \
         patch("services.adb_service.is_editor_full_screen", side_effect=fake_fs), \
         patch("services.adb_service.maximize_floating_markdown_window", side_effect=fake_max), \
         patch("services.adb_service.capture_external_screenshot", return_value=max_bytes), \
         patch("services.dag_event_queue.queue_dag_event", side_effect=fake_queue_event):

        res = await node.execute_core(bb)
        assert res.status == "success"
        assert scan_calls["n"] == 2
        assert "WINDOW_GUTTER_CLIPPED_MAXIMIZE" in queued_events
        assert frame_file.read_bytes() == max_bytes
        assert bb.current_image_bytes == max_bytes



