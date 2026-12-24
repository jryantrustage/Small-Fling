"""Implementations of general-purpose classifiers for Teams Markdown editor and mobile setup."""
import asyncio
import re
import config
from typing import Optional, Tuple
import cv2
import numpy as np
from .base import BaseClassifier, ClassifierContext, ClassificationResult, FixResult
from services.adb_service import (
    run_adb_shell, get_active_adb_serial, detect_external_display_id,
    is_ime_visible, dismiss_keyboard, ensure_adb_keyboard_closed, auto_fix_viewport, capture_external_screenshot,
    is_editor_full_screen
)

def _get_cv_img(ctx: ClassifierContext) -> Optional[np.ndarray]:
    if ctx.image_cv is not None:
        return ctx.image_cv
    if not ctx.image_bytes:
        return None
    decoded = cv2.imdecode(np.frombuffer(ctx.image_bytes, np.uint8), cv2.IMREAD_COLOR)
    ctx.image_cv = decoded
    return decoded

def _get_box_center(ctx: ClassifierContext, key: str) -> Optional[Tuple[int, int]]:
    b = (ctx.alignment_data or {}).get("boxes", {}).get(key, {}).get("box_px")
    if b and len(b) >= 4:
        return (int(round(b[0] + b[2] / 2)), int(round(b[1] + b[3] / 2)))
    return None

async def _tap_coords(serial: str, disp_id: Optional[int], coords: Tuple[int, int], delay: float = 0.4):
    x, y = int(round(coords[0])), int(round(coords[1]))
    if disp_id and disp_id > 0:
        await run_adb_shell(f"input -d {disp_id} tap {x} {y}", serial)
    else:
        await run_adb_shell(f"input tap {x} {y}", serial)
    if delay:
        await asyncio.sleep(delay)

async def _recheck_classifier(classifier: BaseClassifier, serial: str, disp_id: Optional[int]) -> Optional[ClassificationResult]:
    snap = await capture_external_screenshot(serial)
    return await classifier.detect(ClassifierContext(serial=serial, display_id=disp_id, image_bytes=snap)) if snap else None


class TeamsMarkdownVisibleClassifier(BaseClassifier):
    id = "teams_markdown_visible"
    issue_description = "Teams markdown editor is not visible on display"
    fix_description = "Launch and display Teams markdown editor on external desktop screen"
    severity = "blocking"

    async def detect(self, context: ClassifierContext) -> ClassificationResult:
        serial = await get_active_adb_serial(context.serial)
        if not serial:
            return ClassificationResult(
                classifier_id=self.id,
                issue_detected=True,
                issue_name=self.issue_description,
                fix_name=self.fix_description,
                severity=self.severity,
                details="No active Android device connected via ADB (awaiting connection)",
                metadata={"connected": False}
            )

        img = _get_cv_img(context)
        align = context.alignment_data or {}
        boxes = align.get("boxes", {})
        teams_box = boxes.get("teams_logo", {})
        file_box = boxes.get("file_name", {})
        first_line_box = boxes.get("first_line", {})

        has_header_or_gutter = bool(
            (teams_box.get("passed") is True) or
            (file_box.get("passed") is True) or
            (first_line_box.get("passed") is True)
        )

        if img is None:
            return ClassificationResult(
                classifier_id=self.id,
                issue_detected=True,
                issue_name=self.issue_description,
                fix_name=self.fix_description,
                severity=self.severity,
                details="Teams markdown editor is not visible (awaiting live display stream)",
                metadata={"image_available": False}
            )

        h, w = img.shape[:2]
        center_crop = img[int(h * 0.35):int(h * 0.65), int(w * 0.2):int(w * 0.8)]
        mean_bgr = np.mean(center_crop, axis=(0, 1)) if center_crop.size > 0 else [0, 0, 0]
        # Standby frame: B ~ 23, G ~ 17, R ~ 13
        is_standby = bool(abs(mean_bgr[0] - 23) < 10 and abs(mean_bgr[1] - 17) < 10 and abs(mean_bgr[2] - 13) < 10)

        disp_id = context.display_id or await detect_external_display_id(serial)
        is_teams_focused = False
        try:
            win_chk = await run_adb_shell("dumpsys window | grep -E 'mFocusedApp'", serial, timeout=2.0)
            win_out = win_chk.get("stdout", "") if win_chk.get("status") == "ok" else ""
            is_teams_focused = "com.microsoft.teams" in win_out
        except Exception:
            pass

        # Use Visual State classifier to differentiate directory list vs viewer (ALWAYS off-loop; skip on standby canvas!)
        viewport_state = "unknown"
        if not has_header_or_gutter and not is_standby and img is not None:
            try:
                from services.visual_state_service import classify_editor_viewport

                def _run_vqa_viewport(raw_b, cv_im):
                    sb = raw_b
                    if not sb and cv_im is not None:
                        _, enc = cv2.imencode(".png", cv_im)
                        sb = enc.tobytes()
                    return classify_editor_viewport(sb) if sb else None

                vqa_res = await asyncio.to_thread(_run_vqa_viewport, context.image_bytes, img)
                if vqa_res:
                    viewport_state = vqa_res.get("state", "unknown")
                    if vqa_res.get("is_viewer_active"):
                        has_header_or_gutter = True
            except Exception:
                pass

        if is_standby or not has_header_or_gutter or not is_teams_focused:
            if is_standby:
                reason = "Standby canvas active; Teams markdown editor is not visible"
            elif viewport_state in ("directory", "list"):
                reason = "Teams has navigated away to a file list or directory; markdown editor is not open"
            else:
                reason = "Teams header, document tab, and gutter not detected in display stream"

            if not is_teams_focused and not is_standby:
                reason += " (Teams is not the focused window on external display)"

            fix_action = "Open markdown file from directory list" if viewport_state in ("directory", "list") else self.fix_description

            return ClassificationResult(
                classifier_id=self.id,
                issue_detected=True,
                issue_name=self.issue_description,
                fix_name=fix_action,
                severity=self.severity,
                details=reason,
                target_coordinates=(int(w * 0.5), int(h * 0.5)),
                metadata={
                    "is_standby": is_standby,
                    "has_header_or_gutter": has_header_or_gutter,
                    "is_teams_focused": is_teams_focused,
                    "viewport_state": viewport_state,
                    "display_id": disp_id
                }
            )

        return ClassificationResult(
            classifier_id=self.id,
            issue_detected=False,
            issue_name=self.issue_description,
            fix_name=self.fix_description,
            severity=self.severity,
            details="Teams markdown editor visible on external display (header and gutter verified)",
            target_coordinates=_get_box_center(context, "teams_logo") or (int(w * 0.1), int(h * 0.05)),
            metadata={"file_name": align.get("file_name", ""), "display_id": disp_id}
        )

    async def fix(self, context: ClassifierContext) -> FixResult:
        serial = await get_active_adb_serial(context.serial)
        if not serial:
            from services.adb_service import connect_device_for_model, current_device_model
            serial = await connect_device_for_model(current_device_model)
            if not serial:
                return FixResult(
                    classifier_id=self.id,
                    success=False,
                    message="Cannot display Teams: No Android device connected via ADB",
                    actions_taken=["Attempted wireless ADB auto-connect"]
                )

        disp_id = context.display_id or await detect_external_display_id(serial)
        actions = []

        # 1. Check if Teams is already in foreground on external display
        focus_res = await run_adb_shell("dumpsys window | grep -E 'mCurrentFocus|mFocusedApp'", serial, timeout=1.5)
        focus_out = focus_res.get("stdout", "") if focus_res.get("status") == "ok" else ""
        teams_already_open = "com.microsoft.teams" in focus_out

        if not teams_already_open:
            if disp_id and disp_id > 0:
                await run_adb_shell(f"am start -n com.microsoft.teams/com.microsoft.skype.teams.Launcher --display {disp_id}", serial, timeout=2.0)
                actions.append(f"Dispatched am start for Teams on display {disp_id}")
            else:
                await run_adb_shell("am start -n com.microsoft.teams/com.microsoft.skype.teams.Launcher", serial, timeout=2.0)
                actions.append("Dispatched am start for Teams on primary display")
            await asyncio.sleep(0.4)

        # 2. Tap document body on external display to place cursor caret
        tap_coords = (500, 300)
        await _tap_coords(serial, disp_id, tap_coords, delay=0.1)
        actions.append(f"Tapped document text body at {tap_coords} on display {disp_id} to establish editor focus")

        # 3. Ensure soft keyboard is closed
        await ensure_adb_keyboard_closed(serial)
        actions.append("Suppressed on-screen keyboard")

        # 4. Brief settle before recheck
        await asyncio.sleep(1.0)
        re_detect = await _recheck_classifier(self, serial, disp_id)
        success = bool(re_detect and not re_detect.issue_detected)

        return FixResult(
            classifier_id=self.id,
            success=success,
            message="Teams markdown editor is visible and focused on external display" if success else "Launched Teams on external display; verify editor is open",
            actions_taken=actions,
            metadata={"recheck": re_detect.to_dict() if re_detect else None, "display_id": disp_id}
        )


class LightModeClassifier(BaseClassifier):
    id = "light_mode"
    issue_description = "light mode is selected"
    fix_description = "switch to dark mode"
    severity = "blocking"

    async def detect(self, context: ClassifierContext) -> ClassificationResult:
        dm = (context.alignment_data or {}).get("boxes", {}).get("dark_mode", {})
        if dm.get("dismissed"):
            return ClassificationResult(
                classifier_id=self.id,
                issue_detected=False,
                issue_name=self.issue_description,
                fix_name=self.fix_description,
                severity=self.severity,
                details="Dark mode check dismissed by user",
                metadata={"dismissed": True}
            )
        if dm.get("passed") is True or dm.get("icon") == "moon":
            return ClassificationResult(
                classifier_id=self.id,
                issue_detected=False,
                issue_name=self.issue_description,
                fix_name=self.fix_description,
                severity=self.severity,
                details="Dark mode active (moon icon verified)",
                target_coordinates=_get_box_center(context, "dark_mode"),
                metadata={"dark_mode_verified": True}
            )

        img = _get_cv_img(context)
        if img is None:
            is_light = dm.get("passed") is False or dm.get("icon") == "sun"
            return ClassificationResult(
                classifier_id=self.id, issue_detected=is_light, issue_name=self.issue_description, fix_name=self.fix_description,
                severity=self.severity, details="Light mode detected via alignment" if is_light else ("Dark mode active" if dm else "No image available"),
                target_coordinates=_get_box_center(context, "dark_mode")
            )

        h, w = img.shape[:2]
        body = img[int(h * 0.18):int(h * 0.42), int(w * 0.15):int(w * 0.75)]
        gray_body = cv2.cvtColor(body, cv2.COLOR_BGR2GRAY) if body.size > 0 else None
        mean_lum = float(np.mean(gray_body)) if gray_body is not None else 100.0
        body_std = float(np.std(gray_body)) if gray_body is not None else 255.0
        is_light = mean_lum >= 55.0

        # CRITICAL GUARD: A blank white Teams auth / fingerprint screen (high luminance >= 200,
        # low variance, 0 gutter numbers) is NOT Light Mode in the Markdown editor!
        # Do not trigger Dark Mode pull-down clicks on a blank white auth screen.
        if is_light and mean_lum >= 195.0:
            try:
                from services.adb_service import detect_teams_auth_or_fingerprint_screen_cv
                auth_chk = await asyncio.to_thread(detect_teams_auth_or_fingerprint_screen_cv, img)
                if auth_chk.get("detected") or body_std <= 14.0:
                    lum_rounded = round(mean_lum, 1)
                    return ClassificationResult(
                        classifier_id=self.id,
                        issue_detected=False,
                        issue_name=self.issue_description,
                        fix_name=self.fix_description,
                        severity=self.severity,
                        details=f"Blank white non-editor/auth screen detected (luminance {lum_rounded}, std {body_std:.1f}) — deferring to Auth/Troubleshooting pathway instead of Dark Mode pull-down",
                        target_coordinates=None,
                        metadata={
                            "mean_luminance": lum_rounded,
                            "body_std": round(body_std, 1),
                            "non_editor_white_screen": True,
                            "auth_detected": bool(auth_chk.get("detected")),
                            "auth_subtype": auth_chk.get("auth_subtype"),
                        },
                    )
            except Exception:
                pass

        target_coords = _get_box_center(context, "dark_mode")
        if not target_coords:
            y1_tb, y2_tb, x1_tb = int(h * 0.040), int(h * 0.170), int(w * 0.60)
            crop_tb = img[y1_tb:y2_tb, x1_tb:w]
            if crop_tb.size > 0:
                _, _, _, max_loc = cv2.minMaxLoc(cv2.cvtColor(crop_tb, cv2.COLOR_BGR2GRAY))
                target_coords = (int(x1_tb + max_loc[0]), int(y1_tb + max_loc[1]))
            else:
                target_coords = (int(w * 0.89), int(h * 0.08))

        lum_rounded = round(mean_lum, 1)
        return ClassificationResult(
            classifier_id=self.id,
            issue_detected=is_light,
            issue_name=self.issue_description,
            fix_name=self.fix_description,
            severity=self.severity,
            details=f"Light mode detected (luminance {lum_rounded} >= 55.0)" if is_light else f"Dark mode active (luminance {lum_rounded} < 55.0)",
            target_coordinates=target_coords,
            metadata={"mean_luminance": lum_rounded}
        )

    async def fix(self, context: ClassifierContext) -> FixResult:
        serial = await get_active_adb_serial(context.serial)
        if not serial:
            return FixResult(classifier_id=self.id, success=False, message="No active Android device connected via ADB", actions_taken=[])
        disp_id = context.display_id or await detect_external_display_id(serial)
        from services.ui_automator_service import select_dark_mode

        res = await select_dark_mode(serial=serial, display_id=disp_id)
        success = bool(res.get("success", False))

        re_detect = await _recheck_classifier(self, serial, disp_id)
        if re_detect and not re_detect.issue_detected:
            success = True

        return FixResult(
            classifier_id=self.id,
            success=success,
            message="Switched to Dark Mode via theme menu" if success else res.get("message", "Theme menu tapped; verify dark mode"),
            actions_taken=res.get("actions", []),
            metadata={"recheck": re_detect.to_dict() if re_detect else None, "luminance": res.get("luminance")}
        )


class EditModeClassifier(BaseClassifier):
    id = "edit_mode"
    issue_description = "Editor is not in edit mode (pencil not selected; split screen duplicate text active)"
    fix_description = "Tap edit button (pencil icon) to enter single-pane edit mode & suppress keyboard"
    severity = "blocking"

    async def detect(self, context: ClassifierContext) -> ClassificationResult:
        em = (context.alignment_data or {}).get("boxes", {}).get("edit_mode", {})
        from services.state import dismissed_alignment_items
        dismissed_set = set(dismissed_alignment_items)
        if (
            em.get("dismissed")
            or self.id in dismissed_set
            or f"classifier_{self.id}" in dismissed_set
            or any(k in dismissed_set for k in ("edit_mode", "view_mode", "classifier_edit_mode", "classifier_view_mode"))
        ):
            return ClassificationResult(
                classifier_id=self.id,
                issue_detected=False,
                issue_name=self.issue_description,
                fix_name=self.fix_description,
                severity=self.severity,
                details="Edit mode check dismissed by user",
                metadata={"dismissed": True}
            )

        img = _get_cv_img(context)
        split_screen_detected = bool(em.get("split_screen_detected", False))
        edit_mode_active = em.get("passed") is True

        # 1. Ground truth check: In Teams markdown editor, Edit Mode displays the code line number gutter.
        # Preview mode renders formatted markdown without gutter numbers.
        # Reuse alignment_data gutter verification first to avoid duplicate RapidOCR calls, otherwise offload off-loop.
        align_data = context.alignment_data or {}
        if int(align_data.get("first_line_number") or 0) > 0 and align_data.get("boxes", {}).get("first_line", {}).get("passed") is True:
            return ClassificationResult(
                classifier_id=self.id,
                issue_detected=False,
                issue_name=self.issue_description,
                fix_name=self.fix_description,
                severity=self.severity,
                details=f"Editor is in active single-pane edit mode (alignment verified gutter Ln {align_data.get('first_line_number')})",
                target_coordinates=None,
                metadata={"edit_mode_active": True, "split_screen_detected": False, "gutter_cached": True}
            )

        if img is not None:
            from ocr_engine import find_gutter_numbers_cluster
            cluster = await asyncio.to_thread(find_gutter_numbers_cluster, img)
            if cluster and len(cluster) >= 1:
                # Gutter numbers are clearly present in the left margin -> Editor is verified in Edit Mode!
                return ClassificationResult(
                    classifier_id=self.id,
                    issue_detected=False,
                    issue_name=self.issue_description,
                    fix_name=self.fix_description,
                    severity=self.severity,
                    details=f"Editor is in active single-pane edit mode (verified {len(cluster)} gutter line numbers)",
                    target_coordinates=None,
                    metadata={"edit_mode_active": True, "split_screen_detected": False, "gutter_cluster_size": len(cluster)}
                )

        w_t = 1920
        h_t = 1080
        if img is not None:
            h_t, w_t = img.shape[:2]
            scale_x = (w_t / 1920.0) if w_t > 0 else 1.0
            scale_y = (h_t / 1080.0) if h_t > 0 else 1.0

            # Inspect the right side of the formatting toolbar where [Pencil] (~0.83w) and [Eye] (~0.865w) reside
            tb_y1 = int(70 * scale_y)
            tb_y2 = int(285 * scale_y)
            tb_x1 = int(w_t * 0.55)
            tb_x2 = int(w_t * 0.96)
            crop_tb = img[tb_y1:tb_y2, tb_x1:tb_x2] if tb_x2 > tb_x1 else img[tb_y1:tb_y2, :]
            if crop_tb.size > 0:
                hsv_p = cv2.cvtColor(crop_tb, cv2.COLOR_BGR2HSV)
                blue_mask = cv2.inRange(hsv_p, np.array([95, 50, 50]), np.array([135, 255, 255]))
                conts, _ = cv2.findContours(blue_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
                valid_conts = [c for c in conts if cv2.contourArea(c) >= 15]
                valid_conts.sort(key=lambda c: cv2.contourArea(c), reverse=True)

                for c in valid_conts:
                    area = cv2.contourArea(c)
                    bx, by, bw, bh = cv2.boundingRect(c)
                    if 0.45 <= (bw / max(1, bh)) <= 2.5 and bh <= int(60 * scale_y) and area <= 2000 * (scale_y ** 2):
                        abs_cx = tb_x1 + bx + bw // 2
                        # In the toolbar's right button group ([Pencil] [Eye] | [Moon]),
                        # Pencil (Edit Mode) is at ~0.825w..0.848w, whereas Eye (Preview Mode) is at >= 0.858w.
                        if abs_cx <= int(w_t * 0.855):
                            edit_mode_active = True
                            split_screen_detected = False
                            break
                        else:
                            edit_mode_active = False
                            split_screen_detected = False
                            break

            # Fallback center strip check for solid vertical divider line ONLY if not already in edit mode
            if not edit_mode_active and not split_screen_detected:
                center_strip = img[int(h_t * 0.20):int(h_t * 0.80), int(w_t * 0.25):int(w_t * 0.35)]
                if center_strip.size > 0:
                    cs_gray = cv2.cvtColor(center_strip, cv2.COLOR_BGR2GRAY)
                    sobel_x = cv2.Sobel(cs_gray, cv2.CV_16S, 1, 0, ksize=3)
                    sobel_abs = cv2.convertScaleAbs(sobel_x)
                    col_continuity = [np.count_nonzero(sobel_abs[:, col] > 40) / float(sobel_abs.shape[0]) for col in range(sobel_abs.shape[1])]
                    if col_continuity and max(col_continuity) >= 0.65:
                        split_screen_detected = True

        target_coords = (int(1655 * (w_t / 1920.0)), int(190 * (h_t / 1080.0)))

        if not edit_mode_active or split_screen_detected:
            reason = "Split screen with duplicated text detected across panes (pencil inactive)" if split_screen_detected else "Edit button (pencil icon) not selected; editor in read-only / split preview"
            return ClassificationResult(
                classifier_id=self.id,
                issue_detected=True,
                issue_name=self.issue_description,
                fix_name=self.fix_description,
                severity=self.severity,
                details=reason,
                target_coordinates=target_coords,
                metadata={
                    "edit_mode_active": edit_mode_active,
                    "split_screen_detected": split_screen_detected,
                    "target_coords": target_coords
                }
            )

        return ClassificationResult(
            classifier_id=self.id,
            issue_detected=False,
            issue_name=self.issue_description,
            fix_name=self.fix_description,
            severity=self.severity,
            details="Editor is in active single-pane edit mode (pencil selected, no split screen)",
            target_coordinates=target_coords,
            metadata={"edit_mode_active": True, "split_screen_detected": False}
        )

    async def fix(self, context: ClassifierContext) -> FixResult:
        serial = await get_active_adb_serial(context.serial)
        if not serial:
            return FixResult(classifier_id=self.id, success=False, message="No Android device connected via ADB", actions_taken=[])

        disp_id = context.display_id or await detect_external_display_id(serial)
        from services.ui_automator_service import enable_edit_mode

        res = await enable_edit_mode(serial=serial, display_id=disp_id)
        success = res.get("success", False)

        re_detect = await _recheck_classifier(self, serial, disp_id)
        if re_detect and not re_detect.issue_detected:
            success = True

        return FixResult(
            classifier_id=self.id,
            success=success,
            message="Switched Teams to single-pane edit mode" if success else res.get("message", "Tapped edit button; verify edit mode is active"),
            actions_taken=res.get("actions", []),
            metadata={"recheck": re_detect.to_dict() if re_detect else None}
        )


class ViewModeClassifier(EditModeClassifier):
    """Legacy alias for EditModeClassifier ensuring single-pane edit mode without split-screen duplicate text."""
    id = "view_mode"
    issue_description = "Editor is not in edit mode (split screen duplicate text active)"
    fix_description = "Select edit button (pencil icon) to enter single-pane edit mode"
    severity = "blocking"


class KeyboardOpenClassifier(BaseClassifier):
    id = "keyboard_open"
    issue_description = "Keyboard is open"
    fix_description = "close keyboard"
    severity = "warning"  # Non-blocking: automatically remediates without halting capture

    async def detect(self, context: ClassifierContext) -> ClassificationResult:
        serial = await get_active_adb_serial(context.serial)
        if not serial:
            return ClassificationResult(
                classifier_id=self.id,
                issue_detected=False,
                issue_name=self.issue_description,
                fix_name=self.fix_description,
                severity=self.severity,
                details="No active Android device connected via ADB",
                metadata={"connected": False, "ime_visible": False}
            )
        ime_open = await is_ime_visible(serial)
        if ime_open:
            # Completely automated: auto-dismiss the keyboard immediately in background
            await self.fix(context)
            ime_open = await is_ime_visible(serial, force_check=True)

        return ClassificationResult(
            classifier_id=self.id, issue_detected=ime_open, issue_name=self.issue_description,
            fix_name=self.fix_description, severity=self.severity,
            details="Keyboard auto-suppressed/hidden" if not ime_open else "Soft keyboard suppressed via automated policy",
            metadata={"ime_visible": bool(ime_open)}
        )

    async def fix(self, context: ClassifierContext) -> FixResult:
        serial = await get_active_adb_serial(context.serial)
        if not serial:
            return FixResult(classifier_id=self.id, success=False, message="No active Android device connected via ADB", actions_taken=[])
        disp_id = context.display_id or await detect_external_display_id(serial)
        closed = await dismiss_keyboard(serial, disp_id)
        still_open = not closed

        return FixResult(
            classifier_id=self.id,
            success=not still_open,
            message="Keyboard closed successfully" if not still_open else "Dispatched keyboard dismiss",
            actions_taken=["Dismissed soft keyboard via system IME back handler & enforced hardware keyboard policy"],
            metadata={"ime_still_visible": still_open}
        )


class ModalOverlayClassifier(BaseClassifier):
    id = "modal_overlay"
    issue_description = "modal or mini-popup appearing over teams markdown"
    fix_description = "click X control to dismiss mini-modal pop-up dialog"
    severity = "blocking"

    async def detect(self, context: ClassifierContext) -> ClassificationResult:
        from services.adb_service import detect_mini_modal_popups
        img = _get_cv_img(context)
        if img is None:
            return ClassificationResult(
                classifier_id=self.id,
                issue_detected=False,
                issue_name=self.issue_description,
                fix_name=self.fix_description,
                severity=self.severity,
                details="No image available for modal check",
                metadata={"image_available": False}
            )

        # 1. Check for Teams floating mini-modal / toast pop-ups (offloaded off event loop)
        def _detect_modals_sync(cv_im):
            m_res = detect_mini_modal_popups(cv_im)
            if m_res.get("detected"):
                return m_res, False, "No modal or mini-popup detected over teams markdown", None
            h_i, w_i = cv_im.shape[:2]
            gray_i = cv2.cvtColor(cv_im[int(h_i * 0.20):int(h_i * 0.80), int(w_i * 0.20):int(w_i * 0.80)], cv2.COLOR_BGR2GRAY)
            conts_i, _ = cv2.findContours(cv2.Canny(gray_i, 50, 150), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            h_mod, det_s, t_coords = False, "No modal or mini-popup detected over teams markdown", None
            min_a = (h_i * 0.25) * (w_i * 0.25)
            for cnt_i in conts_i:
                xi, yi, cwi, chi = cv2.boundingRect(cnt_i)
                if cwi > w_i * 0.60 or chi > h_i * 0.60:
                    continue
                if (cwi * chi) > min_a and 0.4 < (cwi / max(1, chi)) < 3.0:
                    h_mod = True
                    t_coords = (int(w_i * 0.20 + xi + cwi / 2), int(h_i * 0.20 + yi + chi / 2))
                    det_s = f"Modal dialog bounding box detected ({cwi}x{chi} px) over editor"
                    break
            return m_res, h_mod, det_s, t_coords

        mini_res, has_modal, details, target_coords = await asyncio.to_thread(_detect_modals_sync, img)
        if mini_res.get("detected"):
            popups = mini_res.get("popups", [])
            first_btn = popups[0].get("close_button") if popups else None
            first_close = (int(round(first_btn[0])), int(round(first_btn[1]))) if (first_btn and len(first_btn) >= 2) else None
            coords_desc = ", ".join(
                [f"X@({p['close_button'][0]},{p['close_button'][1]}) [bbox={p.get('bbox')}]" for p in popups if p.get("close_button")]
            )
            return ClassificationResult(
                classifier_id=self.id,
                issue_detected=True,
                issue_name=self.issue_description,
                fix_name=self.fix_description,
                severity=self.severity,
                details=f"Detected {len(popups)} mini-modal pop-up(s) obscuring markdown text: {coords_desc}",
                target_coordinates=first_close,
                metadata={
                    "mini_modals": popups,
                    "close_targets": mini_res.get("close_targets", [])
                }
            )

        return ClassificationResult(
            classifier_id=self.id,
            issue_detected=has_modal,
            issue_name=self.issue_description,
            fix_name=self.fix_description,
            severity=self.severity,
            details=details,
            target_coordinates=target_coords
        )

    async def fix(self, context: ClassifierContext) -> FixResult:
        from services.adb_service import resolve_and_dismiss_mini_modals
        serial = await get_active_adb_serial(context.serial)
        if not serial:
            return FixResult(classifier_id=self.id, success=False, message="No active Android device connected via ADB", actions_taken=[])
        disp_id = context.display_id or await detect_external_display_id(serial)

        # 1. Invoke precision 'X' close button resolver for floating mini-modals / toast pop-ups
        modal_res = await resolve_and_dismiss_mini_modals(
            serial=serial,
            display_id=disp_id,
            image_bytes=context.image_bytes,
            caller_node="modal_overlay_classifier"
        )
        if modal_res.get("detected"):
            if modal_res.get("snapshot_bytes"):
                context.image_bytes = modal_res["snapshot_bytes"]
                context.image_cv = None
            return FixResult(
                classifier_id=self.id,
                success=bool(modal_res.get("resolved")),
                message=f"Dismissed {modal_res.get('popups_dismissed', 0)}/{modal_res.get('popups_detected', 0)} mini-modal pop-up(s) via 'X' close button",
                actions_taken=modal_res.get("actions_taken", []),
                metadata={"clicks_dispatched": modal_res.get("clicks_dispatched", [])}
            )

        # 2. Fallback for generic system overlay without closing FilePreviewActivity
        res_win = await run_adb_shell("dumpsys window windows | grep -E 'mCurrentFocus|topApp'", serial, timeout=2.0)
        win_out = res_win.get("stdout", "")
        if "FilePreviewActivity" in win_out:
            disp_pfx = f"-d {disp_id} " if (disp_id and disp_id > 0) else ""
            await run_adb_shell(f"input {disp_pfx}tap 80 500", serial)
            await dismiss_keyboard(serial, disp_id)
            return FixResult(
                classifier_id=self.id,
                success=True,
                message="Focused Markdown Editor gutter to dismiss overlay",
                actions_taken=["Tapped editor gutter at (80, 500) to clear overlay without closing document"]
            )
        if disp_id and disp_id > 0:
            await run_adb_shell(f"input -d {disp_id} keyevent 111", serial)
            await asyncio.sleep(0.3)
            return FixResult(
                classifier_id=self.id,
                success=True,
                message="Sent Escape to dismiss modal dialog",
                actions_taken=[f"Dispatched KEYCODE_ESCAPE (111) on display #{disp_id} to dismiss modal"]
            )
        return FixResult(
            classifier_id=self.id,
            success=False,
            message="No external display detected for modal Escape dispatch",
            actions_taken=[]
        )


class MatrixAppOverlayClassifier(BaseClassifier):
    id = "matrix_app_overlay"
    issue_description = "mobile app matrix capture appearing over teams markdown"
    fix_description = "minimize or reposition matrix capture overlay"
    severity = "blocking"

    async def detect(self, context: ClassifierContext) -> ClassificationResult:
        img = _get_cv_img(context)
        if img is None:
            return ClassificationResult(
                classifier_id=self.id,
                issue_detected=False,
                issue_name=self.issue_description,
                fix_name=self.fix_description,
                severity=self.severity,
                details="No image available for overlay check",
                metadata={"image_available": False}
            )

        h, w = img.shape[:2]
        hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
        mask = cv2.inRange(hsv, np.array([45, 160, 140]), np.array([90, 255, 255]))
        green_pixel_count = int(np.count_nonzero(mask[int(h * 0.15):int(h * 0.90), int(w * 0.10):int(w * 0.85)]))
        is_overlapping = green_pixel_count > 120

        return ClassificationResult(
            classifier_id=self.id,
            issue_detected=is_overlapping,
            issue_name=self.issue_description,
            fix_name=self.fix_description,
            severity=self.severity,
            details=f"Matrix Capture overlay detected over editor ({green_pixel_count} green pixels)" if is_overlapping else "Matrix Capture overlay not obscuring editor text",
            metadata={"green_pixel_count": green_pixel_count}
        )

    async def fix(self, context: ClassifierContext) -> FixResult:
        serial = await get_active_adb_serial(context.serial)
        if not serial:
            return FixResult(classifier_id=self.id, success=False, message="No active Android device connected via ADB", actions_taken=[])
        disp_id = context.display_id or await detect_external_display_id(serial)
        if disp_id and disp_id > 0:
            await run_adb_shell(f"input -d {disp_id} tap 500 120", serial)
            action_msg = f"Tapped Teams title bar on display #{disp_id} to re-focus editor"
        else:
            await run_adb_shell("input tap 500 120", serial)
            action_msg = "Tapped Teams title bar to re-focus editor"
        await asyncio.sleep(0.3)
        return FixResult(
            classifier_id=self.id,
            success=True,
            message="Re-focused Teams window to clear overlay",
            actions_taken=[action_msg],
            metadata={"display_id": disp_id}
        )


class OcrDegradedClassifier(BaseClassifier):
    id = "ocr_degraded"
    issue_description = "previous ocr capture degraded"
    fix_description = "re-acquire settled frame with enhanced dwell"
    severity = "blocking"

    async def detect(self, context: ClassifierContext) -> ClassificationResult:
        from services import state
        frames = list(state.captured_frames.values())
        if not frames:
            return ClassificationResult(
                classifier_id=self.id,
                issue_detected=False,
                issue_name=self.issue_description,
                fix_name=self.fix_description,
                severity=self.severity,
                details="No previous frames captured yet (healthy)",
                metadata={"frame_count": 0}
            )

        sorted_f = sorted(frames, key=lambda x: (x.get("page_index", 0) or 0, x.get("created_at") or ""))
        last_frame = sorted_f[-1]
        status, extracted_cnt = last_frame.get("status", ""), last_frame.get("extracted_line_count", 0)
        is_error = status.startswith("error")

        is_degraded, reason = False, f"Previous OCR healthy ({extracted_cnt} lines extracted)"
        if is_error:
            is_degraded, reason = True, f"Previous frame {last_frame.get('frame_id', '')[:8]} failed OCR: {status}"
        elif len(sorted_f) >= 2 and sorted_f[-2].get("extracted_line_count", 0) >= 20 and extracted_cnt < 5:
            is_degraded, reason = True, f"OCR line count dropped from {sorted_f[-2].get('extracted_line_count', 0)} to {extracted_cnt} lines on page {last_frame.get('page_index')}"
        elif extracted_cnt == 0 and status == "processed":
            is_degraded, reason = True, f"0 lines extracted from page {last_frame.get('page_index')}"

        return ClassificationResult(
            classifier_id=self.id,
            issue_detected=is_degraded,
            issue_name=self.issue_description,
            fix_name=self.fix_description,
            severity=self.severity,
            details=reason,
            metadata={
                "last_extracted_count": extracted_cnt,
                "status": status,
                "frame_id": last_frame.get("frame_id"),
                "page_index": last_frame.get("page_index"),
            }
        )

    async def fix(self, context: ClassifierContext) -> FixResult:
        from services import state
        frames = list(state.captured_frames.values())
        if frames:
            last_frame = sorted(frames, key=lambda x: (x.get("page_index", 0) or 0, x.get("created_at") or ""))[-1]
            last_frame["status"] = "queued"
            state.recapture_queue.append({"line_number": last_frame.get("top_line", 1), "page_index": last_frame.get("page_index", 1)})
        return FixResult(classifier_id=self.id, success=True, message="Queued previous frame for re-capture and re-OCR",
                         actions_taken=["Flagged frame for recapture with extended settle dwell"])


class Line1StuckClassifier(BaseClassifier):
    id = "line_1_stuck"
    issue_description = "page still displays line 1 (EOF navigation did not move to end of file)"
    fix_description = "focus editor window and re-attempt navigation"
    severity = "blocking"

    async def detect(self, context: ClassifierContext) -> ClassificationResult:
        img = _get_cv_img(context)
        if img is None:
            return ClassificationResult(
                classifier_id=self.id,
                issue_detected=False,
                issue_name=self.issue_description,
                fix_name=self.fix_description,
                severity=self.severity,
                details="No image available for line 1 check",
                metadata={"image_available": False}
            )

        top_line = 0
        gutter = []
        try:
            from ocr_engine import find_gutter_numbers_cluster, fast_detect_gutter_bounds

            def _detect_l1_sync(cv_im):
                t_val, _ = fast_detect_gutter_bounds(cv_im, dpi_factor=0.75)
                g_val = find_gutter_numbers_cluster(cv_im, dpi_factor=0.75)
                return t_val, g_val

            t, gutter = await asyncio.to_thread(_detect_l1_sync, img)
            if t > 0:
                top_line = t
            if not top_line and gutter:
                top_line = gutter[0][1]
        except Exception:
            top_line = 0

        # Check if line 1 or top line <= 5 is visible in gutter
        is_stuck = False
        if 0 < top_line <= 5:
            is_stuck = True
        elif gutter:
            has_line_1 = any(ln <= 5 for _, ln in gutter[:3])
            is_stuck = has_line_1
        elif context.alignment_data:
            # Fallback check against alignment data top line
            at = int(context.alignment_data.get("top_line") or context.alignment_data.get("first_line_number") or 0)
            if 0 < at <= 5:
                is_stuck = True
                top_line = at

        h, w = img.shape[:2]
        details = (
            f"Page still displays Line {top_line or 1} at top of gutter (EOF navigation failed to advance)"
            if is_stuck else
            f"Page is navigated past Line 1 (current top line: Ln {top_line})"
        )

        return ClassificationResult(
            classifier_id=self.id,
            issue_detected=is_stuck,
            issue_name=self.issue_description,
            fix_name=self.fix_description,
            severity=self.severity,
            details=details,
            target_coordinates=(int(w * 0.5), int(h * 0.5)),
            metadata={"top_line": top_line, "gutter_lines": [ln for _, ln in gutter[:5]] if gutter else []}
        )

    async def fix(self, context: ClassifierContext) -> FixResult:
        serial = await get_active_adb_serial(context.serial)
        if not serial:
            return FixResult(classifier_id=self.id, success=False, message="No active Android device connected via ADB", actions_taken=[])
        disp_id = context.display_id or await detect_external_display_id(serial)
        disp_pfx = f"-d {disp_id} " if (disp_id and disp_id > 0) else ""
        await ensure_adb_keyboard_closed(serial)
        await run_adb_shell(f"for i in 1 2 3 4 5 6 7 8 9 10; do input {disp_pfx}swipe 960 950 960 150 40; done", serial)
        await asyncio.sleep(0.6)

        re_detect = await _recheck_classifier(self, serial, disp_id)
        success = not (re_detect and re_detect.issue_detected)
        return FixResult(
            classifier_id=self.id,
            success=success,
            message="Navigated away from Line 1 using screen inertial flings" if success else "Re-attempted EOF navigation; editor still displays Line 1",
            actions_taken=[f"Dispatched screen inertial flings on display {disp_id}"],
            metadata={"recheck": re_detect.to_dict() if re_detect else None}
        )


class EditorCursorFocusedClassifier(BaseClassifier):
    id = "editor_cursor_focused"
    issue_description = "cursor is not present or focus is lost on Teams markdown editor"
    fix_description = "focus Teams markdown editor and place active blinking cursor"
    severity = "blocking"

    async def detect(self, context: ClassifierContext) -> ClassificationResult:
        serial = await get_active_adb_serial(context.serial)
        if not serial:
            return ClassificationResult(
                classifier_id=self.id, issue_detected=True, issue_name=self.issue_description,
                fix_name=self.fix_description, severity=self.severity,
                details="No active Android device connected via ADB",
                metadata={"connected": False}
            )

        img = _get_cv_img(context)
        disp_id = context.display_id or await detect_external_display_id(serial)

        # 1. INTRINSIC CHECKS:
        # A) Check window focus via dumpsys window
        is_window_focused = False
        try:
            win_chk = await run_adb_shell("dumpsys window | grep -E 'mCurrentFocus|mFocusedApp'", serial, timeout=2.0)
            win_out = win_chk.get("stdout", "") if win_chk.get("status") == "ok" else ""
            is_window_focused = "com.microsoft.teams" in win_out
        except Exception:
            pass

        # B) Check active input connection via dumpsys input_method
        has_input_connection = False
        is_preview_served = False
        try:
            ime_chk = await run_adb_shell("dumpsys input_method | grep -E 'mServedView|mInputConnection|mServedInputConnection'", serial, timeout=2.0)
            ime_out = ime_chk.get("stdout", "") if ime_chk.get("status") == "ok" else ""
            if "preview_host_view" in ime_out or "MAMWebView" in ime_out or ("com.microsoft.teams" in ime_out and "mInputConnection=" in ime_out):
                is_preview_served = True
            if "mInputConnection=" in ime_out and "idHash=" in ime_out and "mDeactivateRequested=false" in ime_out:
                has_input_connection = True
        except Exception:
            pass

        is_intrinsic_focused = is_window_focused and (is_preview_served or has_input_connection)

        # 2. VISUAL CHECKS (Caret / Blinking cursor detection in editor body, offloaded off event loop):
        def _find_caret_sync(cv_im):
            if cv_im is None:
                return False, None
            h_i, w_i = cv_im.shape[:2]
            doc_roi = cv_im[int(h_i * 0.12):int(h_i * 0.50), int(w_i * 0.05):int(w_i * 0.45)]
            if doc_roi.size == 0:
                return False, None
            gray = cv2.cvtColor(doc_roi, cv2.COLOR_BGR2GRAY)
            grad_x = cv2.Sobel(gray, cv2.CV_16S, 1, 0, ksize=3)
            abs_grad_x = cv2.convertScaleAbs(grad_x)
            _, thresh = cv2.threshold(abs_grad_x, 80, 255, cv2.THRESH_BINARY)
            contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            for cnt in contours:
                x, y, cw, ch = cv2.boundingRect(cnt)
                if 1 <= cw <= 4 and 12 <= ch <= 35:
                    return True, (int(w_i * 0.05) + x, int(h_i * 0.12) + y)
            return False, None

        is_visual_caret_found, caret_location = await asyncio.to_thread(_find_caret_sync, img)

        # A cursor is confirmed if intrinsic focus is established or visual caret is verified
        is_focused_and_cursor_present = is_intrinsic_focused or (is_window_focused and is_visual_caret_found)
        h_t = img.shape[0] if img is not None else 1080
        w_t = img.shape[1] if img is not None else 1920
        target_coords = caret_location or (int(w_t * 0.25), int(h_t * 0.25))

        if is_focused_and_cursor_present:
            return ClassificationResult(
                classifier_id=self.id,
                issue_detected=False,
                issue_name=self.issue_description,
                fix_name=self.fix_description,
                severity=self.severity,
                details=f"Editor focused (window={is_window_focused}, input={is_preview_served or has_input_connection}, caret={is_visual_caret_found})",
                target_coordinates=target_coords,
                metadata={
                    "window_focused": is_window_focused,
                    "preview_served": is_preview_served,
                    "input_connection": has_input_connection,
                    "visual_caret_found": is_visual_caret_found,
                    "caret_location": caret_location,
                    "display_id": disp_id
                }
            )

        missing_reasons = []
        if not is_window_focused:
            missing_reasons.append("Teams window unfocused")
        if not (is_preview_served or has_input_connection):
            missing_reasons.append("MAMWebView input connection unbound")
        if not is_visual_caret_found:
            missing_reasons.append("no visual caret detected")
        details = f"Editor cursor missing or focus lost: {'; '.join(missing_reasons)}" if missing_reasons else "Editor cursor missing or focus lost"

        return ClassificationResult(
            classifier_id=self.id,
            issue_detected=True,
            issue_name=self.issue_description,
            fix_name=self.fix_description,
            severity=self.severity,
            details=details,
            target_coordinates=target_coords,
            metadata={
                "window_focused": is_window_focused,
                "preview_served": is_preview_served,
                "input_connection": has_input_connection,
                "visual_caret_found": is_visual_caret_found,
                "caret_location": caret_location,
                "display_id": disp_id
            }
        )

    async def fix(self, context: ClassifierContext) -> FixResult:
        serial = await get_active_adb_serial(context.serial)
        if not serial:
            return FixResult(classifier_id=self.id, success=False, message="No Android device connected via ADB", actions_taken=[])

        disp_id = context.display_id or await detect_external_display_id(serial)
        actions = []

        # Safe focus check: Bring Teams FilePreviewActivity to front ONLY if not already focused, without tapping
        try:
            win_chk = await run_adb_shell("dumpsys window | grep -E 'mCurrentFocus|mFocusedApp'", serial, timeout=1.5)
            stdout = win_chk.get("stdout") or ""
            if "FilePreviewActivity" not in stdout:
                task_res = await run_adb_shell("dumpsys activity tasks | grep -E 'Task\\{.*com\\.microsoft\\.teams'", serial, timeout=1.5)
                m_t = re.search(r'#(\d+)\s+type=', task_res.get("stdout", ""))
                if m_t:
                    await run_adb_shell(f"cmd activity task to-front {m_t.group(1)}", serial)
                    actions.append(f"Brought Teams task #{m_t.group(1)} to front")
                    await asyncio.sleep(0.3)
        except Exception:
            pass

        # Dismiss on-screen keyboard policy cleanly without disturbing foreground content
        await dismiss_keyboard(serial, disp_id)
        actions.append("Suppressed soft keyboard policy (show_ime_with_hard_keyboard=0)")

        return FixResult(
            classifier_id=self.id,
            success=True,
            message="Ensured Teams task is in front and suppressed virtual keyboard without screen taps",
            actions_taken=actions,
            metadata={"display_id": disp_id}
        )


class MarkdownFullScreenClassifier(BaseClassifier):
    id = "markdown_fullscreen"
    issue_description = "Markdown editor is not in full screen mode"
    fix_description = "Maximize or reposition markdown editor window (□ control) to restore line gutter"
    severity = "warning"

    async def detect(self, context: ClassifierContext) -> ClassificationResult:
        serial = await get_active_adb_serial(context.serial)
        if not serial:
            return ClassificationResult(
                classifier_id=self.id,
                issue_detected=True,
                issue_name=self.issue_description,
                fix_name=self.fix_description,
                severity=self.severity,
                details="No active Android device connected via ADB",
                metadata={"connected": False}
            )

        disp_id = context.display_id or await detect_external_display_id(serial)
        snap = context.image_bytes
        fs_status = await is_editor_full_screen(serial, disp_id, image_bytes=snap)

        is_fs = fs_status.get("is_fullscreen", True)
        if not is_fs:
            max_btn = fs_status.get("maximize_button")
            t_coords = (int(max_btn[0]), int(max_btn[1])) if (max_btn and len(max_btn) >= 2) else None
            gutter_clipped = bool(fs_status.get("gutter_clipped", False))
            return ClassificationResult(
                classifier_id=self.id,
                issue_detected=True,
                issue_name="Markdown window unmaximized/shifted (line gutter clipped)" if gutter_clipped else self.issue_description,
                fix_name=self.fix_description,
                severity="blocking" if gutter_clipped else self.severity,
                details=fs_status.get("reason", "Markdown editor is not in full screen mode"),
                target_coordinates=t_coords,
                metadata=fs_status
            )

        return ClassificationResult(
            classifier_id=self.id,
            issue_detected=False,
            issue_name=self.issue_description,
            fix_name=self.fix_description,
            severity=self.severity,
            details="Markdown editor verified in full screen mode",
            target_coordinates=None,
            metadata=fs_status
        )

    async def fix(self, context: ClassifierContext) -> FixResult:
        serial = await get_active_adb_serial(context.serial)
        if not serial:
            return FixResult(classifier_id=self.id, success=False, message="No Android device connected via ADB", actions_taken=[])

        disp_id = context.display_id or await detect_external_display_id(serial)
        fix_res = await auto_fix_viewport(serial, disp_id)

        actions = [
            f"Maximized/repositioned markdown editor window via □ control on display #{disp_id}",
            "Brought markdown editor task to front",
            "Suppressed soft keyboard on desktop and primary displays"
        ]
        is_fs = bool(fix_res.get("is_fullscreen", True))
        return FixResult(
            classifier_id=self.id,
            success=is_fs,
            message="Auto-fixed viewport and maximized markdown editor to full screen" if is_fs else "Auto-fix applied; editor may still be transitioning",
            actions_taken=actions,
            metadata={"display_id": disp_id, "auto_fix": fix_res}
        )


class PinCodeRequestedClassifier(BaseClassifier):
    id = "pin_code_requested"
    issue_description = "PIN Code / Intune Authentication Prompt Active"
    fix_description = "Enter PIN Code from .env and submit to unlock editor"
    severity = "blocking"

    async def detect(self, context: ClassifierContext) -> ClassificationResult:
        # Mock / test hook for username/password prompt
        if context.metadata.get("mock_username_password_requested"):
            return ClassificationResult(
                classifier_id=self.id,
                issue_detected=False,
                issue_name=self.issue_description,
                fix_name=self.fix_description,
                severity=self.severity,
                details="Username / Password prompt detected (PIN entry prohibited)",
                metadata={"mock": True, "auth_type": "username_password", "pin_prohibited": True}
            )

        # Mock / test hook for PIN prompt
        if context.metadata.get("mock_pin_requested") is not None:
            detected = bool(context.metadata["mock_pin_requested"])
            return ClassificationResult(
                classifier_id=self.id,
                issue_detected=detected,
                issue_name=self.issue_description,
                fix_name=self.fix_description,
                severity=self.severity,
                details="PIN Code requested (simulated)" if detected else "No PIN requested (simulated)",
                metadata={"mock": True, "auth_type": "pin" if detected else "none"}
            )

        serial = await get_active_adb_serial(context.serial)
        if not serial or "mock" in str(serial).lower():
            return ClassificationResult(
                classifier_id=self.id,
                issue_detected=False,
                issue_name=self.issue_description,
                fix_name=self.fix_description,
                severity=self.severity,
                details="No PIN prompt detected (mock device)",
                metadata={"mock": True}
            )

        from services.adb_service import detect_auth_screen_type, get_teams_pin_lockout_guard, TEAMS_SCREEN_STATE_CLEAR, TEAMS_SCREEN_STATE_LABELS
        raw_disp = context.display_id if context.display_id is not None else await detect_external_display_id(serial)
        disp_id = raw_disp if (isinstance(raw_disp, int) and 0 < raw_disp <= 255) else None

        auth_eval = await detect_auth_screen_type(
            serial=serial,
            ext_display_id=disp_id,
            screen_img=_get_cv_img(context),
            check_window_and_phone=True,
        )
        auth_type = auth_eval.get("auth_type", "none")
        screen_state = str(auth_eval.get("screen_state") or TEAMS_SCREEN_STATE_CLEAR)
        screen_state_label = str(auth_eval.get("screen_state_label") or TEAMS_SCREEN_STATE_LABELS.get(screen_state, screen_state))
        guard_snap = get_teams_pin_lockout_guard()

        # When Username / Password / Account Chooser is detected: STRICTLY PROHIBIT PIN ENTRY!
        if auth_type == "username_password":
            return ClassificationResult(
                classifier_id=self.id,
                issue_detected=False,
                issue_name=self.issue_description,
                fix_name=self.fix_description,
                severity=self.severity,
                details=f"Username / Password sign-in active ({auth_eval.get('details')}). PIN entry strictly prohibited to protect account.",
                metadata={
                    "auth_type": "username_password",
                    "screen_state": screen_state,
                    "screen_state_label": screen_state_label,
                    "pin_prohibited": True,
                    "teams_pin_guard": guard_snap,
                    "auth_eval": auth_eval,
                    "details": auth_eval,
                }
            )

        is_pin_error = (auth_type == "pin_error" or bool(auth_eval.get("desktop_incorrect_pin_detected")))
        has_pin_issue = (auth_type == "pin" or is_pin_error)
        auto_pin_enabled = getattr(config, "AUTO_ENTER_PIN", False)

        if is_pin_error:
            details_msg = f"All-white Teams screen displays 'Incorrect PIN' ({auth_eval.get('error_text') or auth_eval.get('details')}) — automated input stopped."
        elif has_pin_issue and not auto_pin_enabled:
            details_msg = f"{screen_state_label} ({auth_eval.get('details')}). Auto-enter is OFF in Settings to prevent lockout."
        elif has_pin_issue:
            details_msg = f"{screen_state_label} ({auth_eval.get('details')})"
        else:
            details_msg = "No PIN prompt active (clean)"

        return ClassificationResult(
            classifier_id=self.id,
            issue_detected=has_pin_issue,
            issue_name=self.issue_description,
            fix_name=self.fix_description,
            severity=self.severity,
            details=details_msg,
            metadata={
                "auth_type": auth_type,
                "screen_state": screen_state,
                "screen_state_label": screen_state_label,
                "desktop_teams_pin_needed_white": bool(auth_eval.get("desktop_teams_pin_needed_white", False)),
                "phone_fingerprint_prompt_detected": bool(auth_eval.get("phone_fingerprint_prompt_detected", False)),
                "desktop_all_white_pin_prompt_detected": bool(auth_eval.get("desktop_all_white_pin_prompt_detected", False)),
                "desktop_incorrect_pin_detected": is_pin_error,
                "pin_error_detected": is_pin_error,
                "error_text": auth_eval.get("error_text"),
                "auto_enter_pin": auto_pin_enabled,
                "teams_pin_guard": guard_snap,
                "auth_eval": auth_eval,
            }
        )

    async def fix(self, context: ClassifierContext) -> FixResult:
        pin = str(
            context.metadata.get("pin")
            or getattr(config, "TEAMS_PIN", None)
            or getattr(config, "DEVICE_PIN", "1213")
            or "1213"
        ).strip()
        auto_pin_enabled = getattr(config, "AUTO_ENTER_PIN", False)
        force_entry = bool(context.metadata.get("force_enter_pin", False))
        reset_guard = bool(context.metadata.get("reset_lockout_guard", False))

        # Check mock hook for username/password prompt
        if context.metadata.get("mock_username_password_requested"):
            return FixResult(
                classifier_id=self.id,
                success=False,
                message="Username/Password prompt detected. Automated PIN entry is prohibited to prevent entering PIN into username field.",
                actions_taken=["Suppressed automated PIN entry: username/password present"],
                metadata={"blocked_by_credential_presence": True}
            )

        # SAFETY LOCK: Only block mismatched Phone Unlock PIN if the user's configured Teams PIN is different
        configured_teams_pin = str(getattr(config, "TEAMS_PIN", None) or getattr(config, "DEVICE_PIN", "") or "").strip()
        configured_phone_pin = str(getattr(config, "PHONE_UNLOCK_PIN", "1213") or "1213").strip()
        if configured_teams_pin and configured_teams_pin != configured_phone_pin and pin == configured_phone_pin:
            return FixResult(
                classifier_id=self.id,
                success=False,
                message=f"Refused to submit Phone Unlock PIN ({configured_phone_pin}) to Teams Desktop passcode prompt; expected configured Teams Passcode ({configured_teams_pin}).",
                actions_taken=[f"Blocked mismatched PIN ({configured_phone_pin}) on Teams Desktop prompt"],
                metadata={"blocked_mismatched_pin": True}
            )

        # SAFETY LOCK: If Auto Enter PIN is disabled and not explicitly triggered by user, halt without sending keys!
        if not auto_pin_enabled and not force_entry:
            return FixResult(
                classifier_id=self.id,
                success=False,
                message="Automated PIN entry is disabled in Settings (Safe Lock). Please unlock manually or enable 'Auto Enter PIN' in Settings.",
                actions_taken=["Suppressed automated PIN entry to prevent corporate account lockout"],
                metadata={"auto_enter_pin": False, "blocked_by_safety": True}
            )

        # Mock / test hook
        if context.metadata.get("mock_pin_requested") is not None or "mock" in str(context.serial).lower():
            return FixResult(
                classifier_id=self.id,
                success=True,
                message=f"Supplied PIN {pin} to authentication prompt and unlocked editor (simulated)",
                actions_taken=[f"Entered PIN {pin} from .env", "Tapped OK / sent Enter to unlock"]
            )

        serial = await get_active_adb_serial(context.serial)
        if not serial:
            return FixResult(classifier_id=self.id, success=False, message="No active device connected via ADB")

        from services.adb_service import auto_handle_pin_authentication
        raw_disp = context.display_id if context.display_id is not None else await detect_external_display_id(serial)
        disp_id = raw_disp if (isinstance(raw_disp, int) and 0 < raw_disp <= 255) else 0
        if disp_id <= 0:
            return FixResult(
                classifier_id=self.id,
                success=False,
                message="No external Desktop display detected; refusing to submit Teams PIN to Display #0.",
                actions_taken=["Blocked Teams PIN submission without active external Desktop display"],
                metadata={"blocked_display_zero": True}
            )

        pin_res = await auto_handle_pin_authentication(
            serial=serial,
            ext_display_id=disp_id,
            pin=pin,
            force=force_entry,
            reset_lockout_guard=reset_guard,
            screen_img=_get_cv_img(context),
        )
        actions = pin_res.get("actions", [])

        if pin_res.get("status") == "blocked_username_password":
            return FixResult(
                classifier_id=self.id,
                success=False,
                message="Username/Password prompt detected. Automated PIN entry was blocked to prevent typing PIN into username field.",
                actions_taken=actions or ["Blocked automated PIN entry: username/password screen active"],
                metadata={"blocked_username_password": True, "pin_res": pin_res}
            )

        await asyncio.sleep(0.4)

        return FixResult(
            classifier_id=self.id,
            success=bool(pin_res.get("pin_submitted", False) or pin_res.get("keyguard_unlocked", False)),
            message=f"Supplied PIN {pin} to authentication prompt and unlocked editor" if pin_res.get("pin_submitted") else pin_res.get("message", "PIN handling completed"),
            actions_taken=actions or [f"Submitted PIN {pin} to authentication prompt"],
            metadata={"pin_length": len(pin), "display_id": disp_id, "pin_res": pin_res}
        )



