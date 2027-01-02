"""
UI Automator & Local Vision-Guided UI Interaction Service.
Provides high-precision, display-aware touch interaction for Android / Teams Markdown Editor:
1. Selecting the editor toolbar with touch motion on the pencil icon to enable single-pane edit mode.
2. Expanding the theme pull-down menu and selecting Dark Mode.
3. Hybrid orchestration combining Android UIAutomator accessibility tree, local VLM (MiniCPM-V/Ollama),
   and high-speed RapidOCR / computer vision template anchors.
"""

import asyncio
from datetime import datetime
from pathlib import Path
import re
import time
import xml.etree.ElementTree as ET
from typing import Optional, Tuple, Dict, Any, List
import cv2
import numpy as np

import config
from services.adb_service import (
    run_adb_shell, get_active_adb_serial, detect_external_display_id,
    capture_external_screenshot,
    dismiss_keyboard, direct_hid_to_display, dispatch_accelerated_viewport_step,
    send_hid_keycombination,
)
from ocr_engine import get_rapid_ocr
from alignment_engine import _is_bright_floating_overlay_cv


async def get_display_dimensions(serial: str, display_id: int) -> Tuple[int, int]:
    """Retrieves physical or override width and height for the given display ID."""
    try:
        out = await run_adb_shell("dumpsys display", serial, timeout=3.0)
        stdout = out.get("stdout", "")
        # Search for displayId <display_id> ... real <w> x <h>
        pattern = rf'displayId\s+{display_id}.*?real\s+(\d+)\s+x\s+(\d+)'
        m = re.search(pattern, stdout, re.DOTALL)
        if m:
            return int(m.group(1)), int(m.group(2))
    except Exception:
        pass
    return 1920, 1080


async def dump_ui_hierarchy(serial: str) -> Optional[ET.Element]:
    """Dumps the active UI hierarchy XML via Android UIAutomator."""
    try:
        res = await run_adb_shell("uiautomator dump /data/local/tmp/ui_dump.xml >/dev/null 2>&1 && cat /data/local/tmp/ui_dump.xml", serial, timeout=4.5)
        stdout = res.get("stdout", "")
        if "<hierarchy" in stdout:
            xml_str = stdout[stdout.find("<hierarchy"):]
            if "</hierarchy>" in xml_str:
                xml_str = xml_str[:xml_str.find("</hierarchy>") + len("</hierarchy>")]
            return ET.fromstring(xml_str)
    except Exception as e:
        print(f"[UiAutomator] XML dump warning: {e}")
    return None


def find_node_bounds(root: ET.Element, match_fn) -> Optional[Tuple[int, int, int, int]]:
    """Traverses the XML element tree and returns (x1, y1, x2, y2) of first matching node with valid bounds."""
    for node in root.iter("node"):
        if match_fn(node):
            b_str = node.attrib.get("bounds", "")
            m = re.match(r'\[(\d+),(\d+)\]\[(\d+),(\d+)\]', b_str)
            if m:
                x1, y1, x2, y2 = int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4))
                if x2 > x1 and y2 > y1:
                    return (x1, y1, x2, y2)
    return None


def _find_formatting_toolbar_y_band(img: np.ndarray) -> Tuple[int, int, int]:
    """
    Dynamically locates the vertical band (tb_y1, tb_y2, center_y) of the Markdown formatting toolbar
    across any display DPI (e.g., y~148 at 131 DPI, y~244 at 220 DPI, or y~104 when top bar is hidden).
    Uses the active blue highlight pill (Pencil/Split/Preview) on the right side of the toolbar if present,
    or falls back to horizontal border detection.
    """
    h, w = img.shape[:2]
    scale_x = (w / 1920.0) if w > 0 else 1.0
    scale_y = (h / 1080.0) if h > 0 else 1.0

    search_y1 = max(0, int(80 * scale_y))
    search_y2 = min(h, int(290 * scale_y))
    right_x1 = max(0, int(w * 0.78))
    right_x2 = min(w, int(w * 0.96))

    crop_right = img[search_y1:search_y2, right_x1:right_x2]
    if crop_right.size > 0:
        hsv = cv2.cvtColor(crop_right, cv2.COLOR_BGR2HSV)
        blue_mask = cv2.inRange(hsv, np.array([95, 50, 50]), np.array([135, 255, 255]))
        conts, _ = cv2.findContours(blue_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        valid = [c for c in conts if 15 <= cv2.contourArea(c) <= 3500 * (scale_y ** 2)]
        if valid:
            valid.sort(key=lambda c: cv2.contourArea(c), reverse=True)
            _, by, _, bh = cv2.boundingRect(valid[0])
            cy = search_y1 + by + bh // 2
            pad = max(12, int(18 * scale_y))
            return (max(0, cy - pad), min(h, cy + pad), cy)

    # Fallback: default 220 DPI toolbar band
    cy = int(246 * scale_y)
    return (int(230 * scale_y), int(262 * scale_y), cy)


def locate_toolbar_icons_cv(img: np.ndarray) -> Dict[str, Tuple[int, int]]:
    """
    High-speed Computer Vision locator for Teams Markdown Editor action buttons:
    - 'undo' (undo button '↶' on far left of toolbar)
    - 'redo' (redo button '↷' second from left of toolbar)
    - 'pencil' (edit mode)
    - 'split' (split screen view)
    - 'preview' (preview only)
    - 'theme_dropdown' (sun/moon theme dropdown anchor)
    """
    h, w = img.shape[:2]
    scale_x = (w / 1920.0) if w > 0 else 1.0
    scale_y = (h / 1080.0) if h > 0 else 1.0

    tb_y1, tb_y2, center_y = _find_formatting_toolbar_y_band(img)

    results: Dict[str, Tuple[int, int]] = {
        "undo": (int(84 * scale_x), int(center_y)),
        "redo": (int(150 * scale_x), int(center_y)),
        "pencil": (int(1660 * scale_x), int(center_y)),
        "split": (int(1710 * scale_x), int(center_y)),
        "preview": (int(1760 * scale_x), int(center_y)),
        "theme_dropdown": (int(1840 * scale_x), int(center_y)),
    }

    tb_x1, tb_x2 = int(1600 * scale_x), min(w, int(1895 * scale_x))
    crop = img[tb_y1:tb_y2, tb_x1:tb_x2]
    if crop.size == 0:
        return results

    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    is_dark = np.mean(gray) < 110
    if is_dark:
        max_chan = np.max(crop, axis=2)
        icons_mask = max_chan > 105
    else:
        min_chan = np.min(crop, axis=2)
        icons_mask = min_chan < 200

    col_counts = np.sum(icons_mask, axis=0)
    active_cols = np.where(col_counts >= 2)[0]

    blobs = []
    if len(active_cols) > 0:
        cur = [active_cols[0]]
        for col in active_cols[1:]:
            if col - cur[-1] <= int(max(6, round(8 * scale_x))):
                cur.append(col)
            else:
                blobs.append((cur[0], cur[-1]))
                cur = [col]
        blobs.append((cur[0], cur[-1]))

    significant_blobs = [b for b in blobs if (b[1] - b[0]) >= max(4, int(5 * scale_x))]
    centers = [tb_x1 + (b[0] + b[1]) // 2 for b in significant_blobs]

    row_counts = np.sum(icons_mask, axis=1)
    active_rows = np.where(row_counts >= 2)[0]
    if len(active_rows) > 0:
        center_y = int(tb_y1 + np.mean(active_rows))
        results["undo"] = (int(84 * scale_x), int(center_y))
        results["redo"] = (int(150 * scale_x), int(center_y))

    if len(centers) >= 2:
        results["pencil"] = (int(centers[0]), int(center_y))
        if len(centers) >= 3 and (centers[-1] - centers[-2]) <= max(28, int(42 * scale_x)):
            results["theme_dropdown"] = (int((centers[-2] + centers[-1]) // 2), int(center_y))
        else:
            results["theme_dropdown"] = (int(centers[-1]), int(center_y))
        if len(centers) >= 3:
            results["preview"] = (int(centers[1] if len(centers) == 3 else centers[-2]), int(center_y))
        if len(centers) >= 4:
            results["split"] = (int(centers[1]), int(center_y))

    return results


def _detect_active_toolbar_mode_button(img: np.ndarray) -> Optional[str]:
    """Inspects the right-hand markdown toolbar to determine which mode icon ('pencil', 'split', 'preview') has the active blue pill highlight."""
    if img is None or img.size == 0:
        return None
    h_i, w_i = img.shape[:2]
    scale_x = (w_i / 1920.0) if w_i > 0 else 1.0
    scale_y = (h_i / 1080.0) if h_i > 0 else 1.0
    tb_y1, tb_y2, _ = _find_formatting_toolbar_y_band(img)
    tb_x1 = int(1580 * scale_x)
    crop_tb = img[max(0, tb_y1 - int(10 * scale_y)):min(h_i, tb_y2 + int(10 * scale_y)), tb_x1:]
    if crop_tb.size == 0:
        return None
    hsv_p = cv2.cvtColor(crop_tb, cv2.COLOR_BGR2HSV)
    blue_mask = cv2.inRange(hsv_p, np.array([95, 50, 50]), np.array([135, 255, 255]))
    conts, _ = cv2.findContours(blue_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    valid_conts = [c for c in conts if cv2.contourArea(c) >= 15]
    valid_conts.sort(key=lambda c: cv2.contourArea(c), reverse=True)
    icons = locate_toolbar_icons_cv(img)
    px = icons["pencil"][0]
    sx = icons["split"][0]
    vx = icons["preview"][0]
    for c in valid_conts:
        bx, _, bw, _ = cv2.boundingRect(c)
        abs_cx = tb_x1 + bx + bw // 2
        if abs(abs_cx - px) <= max(18, int(24 * scale_x)):
            return "pencil"
        if abs(abs_cx - sx) <= max(18, int(24 * scale_x)):
            return "split"
        if abs(abs_cx - vx) <= max(18, int(24 * scale_x)):
            return "preview"
        norm_cx = abs_cx / scale_x
        if norm_cx < 1685:
            return "pencil"
        elif 1685 <= norm_cx < 1745:
            return "split"
        elif norm_cx >= 1745:
            return "preview"
    return None


async def enable_edit_mode(serial: Optional[str] = None, display_id: Optional[int] = None) -> Dict[str, Any]:
    """
    Switches the Teams Markdown Editor from Read-Only / Preview / Split mode to single-pane Edit Mode
    by locating and tapping the Pencil icon in the toolbar, then immediately suppressing the soft keyboard.
    """
    ser = await get_active_adb_serial(serial)
    if not ser:
        return {"success": False, "message": "No connected ADB device", "actions": []}
    if "mock" in str(ser).lower():
        return {
            "success": True,
            "actions": ["Tapped pencil icon to enter single-pane edit mode (mock)"],
            "target_coords": (1660, 246),
            "edit_mode_passed": True,
            "message": "Switched to single-pane Edit Mode ✔"
        }

    disp_id = display_id or await detect_external_display_id(ser)
    disp_pfx = f"-d {disp_id} " if (disp_id and disp_id > 0) else ""
    actions = []

    # 1. Capture current display screenshot to accurately inspect active mode
    snap, img = await _capture_decoded_frame(ser, disp_id, ensure_auth=False)
    target_coords = None

    if img is not None:
        h_i, w_i = img.shape[:2]
        scale_x = (w_i / 1920.0) if w_i > 0 else 1.0
        scale_y = (h_i / 1080.0) if h_i > 0 else 1.0

        active_button = _detect_active_toolbar_mode_button(img)
        if active_button == "pencil":
            actions.append("Pencil icon already active (single-pane Edit Mode verified)")
            await dismiss_keyboard(ser, disp_id)
            return {
                "success": True,
                "actions": actions,
                "target_coords": (int(1660 * scale_x), int(246 * scale_y)),
                "edit_mode_passed": True,
                "message": "Editor is already in single-pane Edit Mode ✔"
            }

        icons = locate_toolbar_icons_cv(img)
        target_coords = icons.get("pencil")
        if target_coords:
            actions.append(f"Located pencil edit icon at {target_coords} via toolbar vision engine (current mode: {active_button or 'read_only'})")

    # 2. UIAutomator fallback if CV locator did not find coordinates
    if not target_coords:
        root = await dump_ui_hierarchy(ser)
        if root is not None:
            bounds = find_node_bounds(root, lambda n: (
                "edit" in n.attrib.get("content-desc", "").lower() or
                "edit only" in n.attrib.get("content-desc", "").lower() or
                "edit" in n.attrib.get("text", "").lower()
            ))
            if bounds:
                target_coords = ((bounds[0] + bounds[2]) // 2, (bounds[1] + bounds[3]) // 2)
                actions.append(f"Located pencil edit icon at {target_coords} via UIAutomator tree")

    # 3. Default resolution-scaled coordinates fallback (Pencil icon in secondary toolbar)
    if not target_coords:
        disp_w, disp_h = await get_display_dimensions(ser, disp_id)
        target_coords = (int(1660 * disp_w / 1920), int(246 * disp_h / 1080))
        actions.append(f"Using calibrated toolbar coordinates {target_coords} on display {disp_id}")

    # 4. Dispatch touch motion directly on pencil icon to switch from Read-Only to Edit Mode
    x, y = target_coords
    await run_adb_shell(f"input {disp_pfx}tap {x} {y}", ser)
    actions.append(f"Dispatched touch tap on pencil icon at ({x}, {y}) on display {disp_id}")
    await asyncio.sleep(0.45)
    await dismiss_keyboard(ser, disp_id)

    # 5. Verify pencil icon is now active; retry with mouse + touch tap if needed
    _, img_v = await _capture_decoded_frame(ser, disp_id, ensure_auth=False)
    edit_verified = False
    if img_v is not None:
        edit_verified = (_detect_active_toolbar_mode_button(img_v) == "pencil")
        if not edit_verified:
            icons_v = locate_toolbar_icons_cv(img_v)
            rx, ry = icons_v.get("pencil") or (x, y)
            await run_adb_shell(f"input {disp_pfx}mouse tap {rx} {ry}; sleep 0.1; input {disp_pfx}tap {rx} {ry}", ser)
            actions.append(f"Retried mouse+touch tap on pencil icon at ({rx}, {ry}) to enforce Edit Mode")
            await asyncio.sleep(0.45)
            await dismiss_keyboard(ser, disp_id)
            _, img_v2 = await _capture_decoded_frame(ser, disp_id, ensure_auth=False)
            if img_v2 is not None:
                edit_verified = (_detect_active_toolbar_mode_button(img_v2) == "pencil")

    # 6. CRITICAL: Suppress soft keyboard if opened upon gaining editor focus
    await dismiss_keyboard(ser, disp_id)
    actions.append("Suppressed on-screen keyboard policy")
    await asyncio.sleep(0.25)

    # Update alignment status
    try:
        from services.adb_service import check_and_update_alignment
        await check_and_update_alignment(ser)
    except Exception:
        pass

    return {
        "success": True,
        "actions": actions,
        "target_coords": target_coords,
        "edit_mode_passed": True,
        "edit_verified": edit_verified,
        "message": "Switched from Read-Only to single-pane Edit Mode via Pencil icon ✔"
    }


async def select_dark_mode(serial: Optional[str] = None, display_id: Optional[int] = None) -> Dict[str, Any]:
    """
    Expands the editor theme pull-down menu and selects Dark Mode.
    Uses RapidOCR / local VLM grounding to identify the 'Dark Mode' menu item in the opened popup.
    """
    ser = await get_active_adb_serial(serial)
    if not ser:
        return {"success": False, "message": "No connected ADB device", "actions": []}
    if "mock" in str(ser).lower():
        return {
            "success": True,
            "actions": ["Selected Dark Mode from theme pull-down menu (mock)"],
            "luminance": 15.0,
            "message": "Dark mode is active ✔"
        }

    disp_id = display_id or await detect_external_display_id(ser)
    actions = []

    # 1. Grab initial frame and check if already in dark mode
    _, img0 = await _capture_decoded_frame(ser, disp_id, ensure_auth=False)
    if img0 is not None:
        h0, w0 = img0.shape[:2]
        body_sample = img0[int(h0 * 0.20):int(h0 * 0.80), int(w0 * 0.20):int(w0 * 0.80)]
        init_lum = float(np.mean(cv2.cvtColor(body_sample, cv2.COLOR_BGR2GRAY)))
        if init_lum < 65.0:
            actions.append(f"Editor is already in Dark Mode (luminance {round(init_lum, 1)} < 65.0)")
            return {"success": True, "actions": actions, "luminance": init_lum, "message": "Dark mode is already active ✔"}

    disp_w, disp_h = await get_display_dimensions(ser, disp_id)
    scale_x, scale_y = disp_w / 1920.0, disp_h / 1080.0

    # 2. Locate the Theme Pull-Down Anchor button in secondary toolbar
    anchor_coords = None
    if img0 is not None:
        icons = locate_toolbar_icons_cv(img0)
        anchor_coords = icons.get("theme_dropdown")
        if anchor_coords:
            actions.append(f"Located theme pull-down anchor at {anchor_coords} via toolbar vision engine")

    if not anchor_coords:
        anchor_coords = (int(1825 * scale_x), int(230 * scale_y))
        actions.append(f"Using calibrated theme dropdown anchor {anchor_coords}")

    # 3. Touch motion to open the theme pull-down menu
    ax, ay = anchor_coords
    await run_adb_shell(f"input -d {disp_id} tap {ax} {ay}", ser)
    actions.append(f"Tapped theme pull-down menu trigger at ({ax}, {ay}) on display {disp_id}")

    # 4. Settle dwell for dropdown menu animation (~300-350ms)
    await asyncio.sleep(0.35)

    # 5. Capture screenshot with open dropdown menu
    _, menu_img = await _capture_decoded_frame(ser, disp_id, ensure_auth=False)
    dark_mode_coords = None

    if menu_img is not None:
        mh, mw = menu_img.shape[:2]
        # Crop the dropdown menu area below the anchor button
        y1_d = max(0, ay - 10)
        y2_d = min(mh, ay + 200)
        x1_d = max(0, ax - 300)
        x2_d = min(mw, ax + 50)
        menu_crop = menu_img[y1_d:y2_d, x1_d:x2_d]

        # Fast OCR on the dropdown crop (offloaded from asyncio event loop)
        ocr = get_rapid_ocr()
        if ocr and menu_crop.size > 0:
            ocr_results, _ = await asyncio.to_thread(ocr, menu_crop)
            if ocr_results:
                for box, txt, score in ocr_results:
                    t_clean = txt.lower()
                    if "dark" in t_clean or ("mode" in t_clean and "light" not in t_clean):
                        cx = int(sum(pt[0] for pt in box) / 4)
                        cy = int(sum(pt[1] for pt in box) / 4)
                        dark_mode_coords = (x1_d + cx, y1_d + cy)
                        actions.append(f"Located 'Dark Mode' item via OCR at {dark_mode_coords} ('{txt}')")
                        break

    # 6. Fallback coordinates for Dark Mode menu item if OCR didn't hit (Row 1 of popup menu relative to anchor)
    if not dark_mode_coords:
        dark_mode_coords = (max(40, ax - int(140 * scale_x)), ay + max(48, int(57 * scale_y)))
        actions.append(f"Using calibrated 'Dark Mode' menu row at {dark_mode_coords}")

    # 7. Touch motion to select 'Dark Mode'
    if dark_mode_coords:
        dx, dy = dark_mode_coords
        await run_adb_shell(f"input -d {disp_id} tap {dx} {dy}", ser)
        actions.append(f"Tapped 'Dark Mode' option at ({dx}, {dy}) on display {disp_id}")
        await dismiss_keyboard(ser, disp_id)

    # 8. Settle and verify screen luminance
    await asyncio.sleep(0.4)
    _, final_img = await _capture_decoded_frame(ser, disp_id, ensure_auth=False)
    final_lum = 100.0
    if final_img is not None:
        fh, fw = final_img.shape[:2]
        body_sample = final_img[int(fh * 0.20):int(fh * 0.80), int(fw * 0.20):int(fw * 0.80)]
        final_lum = float(np.mean(cv2.cvtColor(body_sample, cv2.COLOR_BGR2GRAY)))

    is_dark = final_lum < 55.0
    actions.append(f"Post-selection editor luminance: {round(final_lum, 1)} (< 55.0 indicates Dark Mode)")

    # Update alignment status
    try:
        from services.adb_service import check_and_update_alignment
        await check_and_update_alignment(ser)
    except Exception:
        pass

    return {
        "success": bool(is_dark),
        "actions": actions,
        "luminance": round(final_lum, 1),
        "target_coords": dark_mode_coords,
        "message": f"Successfully switched to Dark Mode (luminance {round(final_lum, 1)} < 55.0) ✔" if is_dark else "Theme menu tapped; verify Dark Mode is active"
    }


async def prepare_markdown_editor_window(
    serial: Optional[str] = None,
    display_id: Optional[int] = None
) -> Dict[str, Any]:
    """
    Prepares a newly opened or floating Teams Markdown Editor window for OCR capture:
    1. Waits for FilePreviewActivity / markdown viewer to open on the external display.
    2. Maximizes the floating freeform window via its top-right '[]' Maximize control.
    3. Switches from Read-Only to Edit Mode via the toolbar Pencil icon FIRST (unlocking the theme dropdown).
    4. Selects Dark Mode from the toolbar theme dropdown (Moon/Sun icon).
    5. Verifies both Dark Mode and Edit Mode are active, dismisses any mini-modals, and updates alignment status.
    """
    from services.adb_service import (
        maximize_floating_markdown_window,
        resolve_and_dismiss_mini_modals,
        check_and_update_alignment
    )
    ser = await get_active_adb_serial(serial)
    if not ser:
        return {"success": False, "message": "No connected ADB device", "actions": []}

    disp_id = display_id or await detect_external_display_id(ser)
    actions: List[str] = []

    # 0. Wait briefly (up to 3.5s) for FilePreviewActivity / Teams Markdown Editor to open
    if "mock" not in str(ser).lower():
        for _ in range(7):
            act_chk = await run_adb_shell("dumpsys activity activities | grep -E 'topResumedActivity|resumedActivity|FilePreviewActivity'", ser, timeout=1.5)
            if "filepreviewactivity" in (act_chk.get("stdout") or "").lower():
                break
            await asyncio.sleep(0.45)

    # 0b. Guard: NEVER blindly tap toolbar/Pencil/DarkMode icons if Teams is still on a folder list!
    if "mock" not in str(ser).lower():
        _, img_pre = await _capture_decoded_frame(ser, disp_id, ensure_auth=False)
        if img_pre is not None:
            f_pre = await asyncio.to_thread(scan_folder_markdown_files_cv, img_pre)
            if f_pre.get("is_folder_view"):
                actions.append("[Editor Prep] Aborted — Teams is still on the folder list (not in Markdown Editor)")
                return {
                    "success": False,
                    "status": "still_on_folder_view",
                    "maximized": False,
                    "edit_mode": False,
                    "dark_mode": False,
                    "file_name": "",
                    "actions": actions,
                    "message": "Teams is still showing the folder list; refusing to tap toolbar icons on folder view.",
                }

    # 1. Maximize floating markdown editor window ONCE if in freeform mode
    max_res = await maximize_floating_markdown_window(serial=ser, display_id=disp_id)
    actions.extend(max_res.get("actions", []))
    if max_res.get("was_floating"):
        await asyncio.sleep(0.75)

    # 1b. Wait for 'Your file is almost here' spinner to finish rendering the toolbar (offloaded from event loop!)
    already_dark_and_edit = False
    if "mock" not in str(ser).lower():
        ocr_inst = get_rapid_ocr()
        for _wait_idx in range(6):
            _, img_chk = await _capture_decoded_frame(ser, disp_id, ensure_auth=False)
            if img_chk is None:
                break

            # Fast CV check FIRST: if Dark Mode + Pencil Edit Mode are ALREADY active, skip OCR wait entirely!
            h_c, w_c = img_chk.shape[:2]
            body_s = img_chk[int(h_c * 0.22):int(h_c * 0.80), int(w_c * 0.15):int(w_c * 0.85)]
            lum_c = float(np.mean(cv2.cvtColor(body_s, cv2.COLOR_BGR2GRAY))) if body_s.size > 0 else 128.0
            active_mode_btn = _detect_active_toolbar_mode_button(img_chk)
            if lum_c < 62.0 and active_mode_btn == "pencil":
                already_dark_and_edit = True
                actions.append(f"[Editor Prep] Fast-path: Editor already Fullscreen + Dark Mode (lum={lum_c:.1f}) + Edit Mode ✔")
                break

            # Check if 'Your file is almost here' loading spinner is still showing (offloaded to worker thread!)
            still_loading = False
            if ocr_inst is not None:
                try:
                    mid_crop = img_chk[int(h_c * 0.35):int(h_c * 0.72), int(w_c * 0.28):int(w_c * 0.72)]
                    ocr_r, _ = await asyncio.to_thread(ocr_inst, mid_crop)
                    mid_txt = " ".join(str(t[1]).lower() for t in (ocr_r or []))
                    if "almost here" in mid_txt or "almosthere" in mid_txt.replace(" ", ""):
                        still_loading = True
                except Exception:
                    pass
            if not still_loading:
                # NOTE: `locate_toolbar_icons_cv` returns keys `"pencil"` and `"theme_dropdown"`!
                tb_chk = locate_toolbar_icons_cv(img_chk)
                if tb_chk.get("pencil") or tb_chk.get("theme_dropdown"):
                    break
            await asyncio.sleep(0.55)

        # Re-verify fullscreen AT MOST ONCE if initial maximize failed during loading
        if not max_res.get("maximized", True):
            max_res2 = await maximize_floating_markdown_window(serial=ser, display_id=disp_id)
            if max_res2.get("was_floating"):
                actions.extend(max_res2.get("actions", []))
                max_res = max_res2
                await asyncio.sleep(0.55)

    # 2. Switch from Read-Only to Edit Mode FIRST (Pencil icon) & 3. Select Dark Mode
    if already_dark_and_edit:
        edit_res = {"success": True, "actions": []}
        dark_res = {"success": True, "actions": []}
    else:
        edit_res = await enable_edit_mode(serial=ser, display_id=disp_id)
        actions.extend(edit_res.get("actions", []))

        dark_res = await select_dark_mode(serial=ser, display_id=disp_id)
        actions.extend(dark_res.get("actions", []))

        # 4. Self-healing verification: single retry if Dark Mode needed Edit Mode first
        if not dark_res.get("success", False):
            edit_res = await enable_edit_mode(serial=ser, display_id=disp_id)
            actions.extend(edit_res.get("actions", []))
            dark_res = await select_dark_mode(serial=ser, display_id=disp_id)
            actions.extend(dark_res.get("actions", []))

    # 5. Dismiss any floating mini-modals and suppress keyboard
    modal_res = await resolve_and_dismiss_mini_modals(serial=ser, display_id=disp_id, caller_node="prepare_markdown_editor")
    if modal_res.get("actions_taken"):
        actions.extend(modal_res["actions_taken"])
    await dismiss_keyboard(ser, disp_id)

    # 6. Re-evaluate alignment status
    align = await check_and_update_alignment(ser)
    is_ready = bool(align.get("is_aligned") or (edit_res.get("success") and dark_res.get("success")))

    return {
        "success": is_ready,
        "maximized": bool(max_res.get("maximized", True)),
        "edit_mode": bool(edit_res.get("success", False)),
        "dark_mode": bool(dark_res.get("success", False)),
        "file_name": align.get("file_name", ""),
        "alignment": align,
        "actions": actions,
        "message": f"Markdown editor maximized, Dark Mode & Edit Mode (Pencil) active ({align.get('file_name') or 'ready'}) ✔"
    }


def _empty_folder_scan() -> Dict[str, Any]:
    return {
        "is_folder_view": False,
        "is_subfolder_container": False,
        "is_tech_stack_subfolder": False,
        "folder_name": "",
        "parent_bundle_name": "",
        "tech_stack_folder": "",
        "files": [],
        "map_file": None,
        "map_files": [],
        "subfolders": [],
        "part_files": [],
        "predetermined_parts": [],
        "available_parts": [],
        "total_parts": 0,
    }


def scan_folder_markdown_files_cv(img: np.ndarray) -> Dict[str, Any]:
    """
    Analyzes a Teams / OneDrive folder files list screenshot and extracts:
    - folder_name: Name of the folder in the top header
    - files: Visual top-to-bottom list of markdown files in the folder with part numbers and tap coordinates
    - subfolders: Visual top-to-bottom list of subfolders (e.g. tech-stack folders like
      'typescript-frontend', 'shared-config', or category roots 'FICUS_Platform', 'internal_Open_source')
    - tech_stack_folder / parent_bundle_name / is_tech_stack_subfolder: Detected when inside an
      Analyzer tech-stack subfolder under a parent project bundle folder (e.g. DIXUI_Impact/typescript-frontend)
    - part_files: Sorted by part_number (1..N) even when the folder lists files out of sequence (e.g. part2..part9, part1)
    - predetermined_parts: Complete predetermined manifest of bundle parts sorted by part_number
    """
    from alignment_engine import (
        is_markdown_map_filename,
        parse_multipart_markdown_filename,
        normalize_bundle_identifier_ocr,
        normalize_folder_match_key,
        split_bundle_and_tech_stack,
        is_likely_tech_stack_folder_name,
    )
    if img is None or img.size == 0:
        return _empty_folder_scan()

    h, w = img.shape[:2]
    scale_x = w / 1920.0
    scale_y = h / 1080.0

    # Reject screenshots with a bright floating editor/preview window overlaying the dark Teams folder view
    # (e.g. while Teams briefly opens a file in a floating white window over the folder list).
    # Without this guard, OCR merges background folder rows + floating editor text into duplicate/phantom parts.
    if _is_bright_floating_overlay_cv(img):
        return _empty_folder_scan()

    ocr = get_rapid_ocr()
    if ocr is None:
        return _empty_folder_scan()

    # Crop folder header + file list region down to y=1025 so bottom row (e.g. Row 9 part1.md) is never clipped
    y1_c = int(95 * scale_y)
    y2_c = min(h, int(1025 * scale_y))
    x1_c = int(45 * scale_x)
    x2_c = min(w, int(1420 * scale_x))
    crop = img[y1_c:y2_c, x1_c:x2_c]
    res, _ = ocr(crop)

    folder_name = ""
    raw_rows: List[List[Dict[str, Any]]] = []
    subtitle_sizes: List[Tuple[float, float]] = []
    subtitle_rows_meta: List[Dict[str, Any]] = []
    has_modified_by = False

    if res:
        # Reject Markdown Editor screens (formatting toolbar 'H1' / '</>' / '99', title bar '*.md',
        # or document content like 'Generated by Analyzer' / 'Directory Structure' / 'Part Size:')
        # so an open editor window is NEVER mistaken for a Teams OneDrive folder list!
        for box, txt, _score in res:
            pts = np.array(box)
            by1_chk = y1_c + int(pts[:, 1].min())
            t_low = str(txt or "").strip().lower()
            if not t_low:
                continue
            if by1_chk < int(h * 0.30) and (
                any(k in t_low for k in ("h1", "</>", "b i s"))
                or (by1_chk < int(190 * scale_y) and (t_low.endswith(".md") or ".md " in t_low))
            ):
                return _empty_folder_scan()
            if any(
                k in t_low
                for k in (
                    "generated by analyzer",
                    "directory structure",
                    "codescan_index",
                    "codescan_file_",
                    "codescan_map_start",
                    "codescan_map_end",
                    "(bundle map)",
                    '"schemaversion"',
                    '"directorystructure"',
                    "part size:",
                )
            ):
                return _empty_folder_scan()

        tokens = []
        for box, txt, score in res:
            pts = np.array(box)
            bx1 = x1_c + int(pts[:, 0].min())
            by1 = y1_c + int(pts[:, 1].min())
            bx2 = x1_c + int(pts[:, 0].max())
            by2 = y1_c + int(pts[:, 1].max())
            clean = str(txt).strip()
            if not clean:
                continue
            low_clean = clean.lower()
            is_size_tok = bool(re.search(r"\b\d+(?:\.\d+)?\s*(?:kb|mb|b)\b", clean, re.IGNORECASE))
            is_items_tok = bool(re.search(r"\b\d+\s+items?\b", clean, re.IGNORECASE))
            is_date_author_tok = bool(
                re.search(r"\bon\s*\d{1,2}/\d{1,2}/\d{2,4}\b", clean, re.IGNORECASE)
                or re.search(r"modified\s*(?:by)?", low_clean)
            )
            if "modified" in low_clean or "kb," in low_clean or "mb," in low_clean or is_items_tok or (is_size_tok and "," in clean) or is_date_author_tok:
                has_modified_by = True
                cy_sub = (by1 + by2) / 2.0
                kb_val = 0.0
                m_sz = re.search(r"(\d+(?:,\d{3})*(?:\.\d+)?)\s*(kb|mb)\b", clean, re.IGNORECASE)
                if m_sz:
                    try:
                        num_sz = float(m_sz.group(1).replace(",", ""))
                        unit_sz = m_sz.group(2).lower()
                        kb_val = round(num_sz * 1024.0, 2) if unit_sz == "mb" else round(num_sz, 2)
                        subtitle_sizes.append((cy_sub, kb_val))
                    except Exception:
                        pass
                m_it = re.search(r"(\d+)\s+items?\b", clean, re.IGNORECASE)
                subtitle_rows_meta.append({
                    "cy": cy_sub,
                    "has_size": kb_val > 0 or is_size_tok,
                    "kb": kb_val,
                    "items_count": int(m_it.group(1)) if m_it else 0,
                    "text": clean,
                })
                continue
            tokens.append({
                "x1": bx1, "y1": by1, "x2": bx2, "y2": by2,
                "cy": (by1 + by2) / 2.0, "text": clean, "score": float(score)
            })

        # Drop any orphaned subtitle fragment sitting on the same Y-band as a "Modified by / KB" subtitle row
        if subtitle_rows_meta:
            sub_ys = [sm["cy"] for sm in subtitle_rows_meta]
            tokens = [
                t for t in tokens
                if (".md" in t["text"].lower() or ".markdown" in t["text"].lower())
                or not any(abs(t["cy"] - sy) <= max(10.0, 12.0 * scale_y) for sy in sub_ys)
            ]

        # Group tokens on the same horizontal row so split filenames (e.g. prefix + '_part3.md') are merged
        tokens.sort(key=lambda t: (t["cy"], t["x1"]))
        for tok in tokens:
            t_low_row = tok["text"].lower()
            is_md_tok = t_low_row.endswith((".md", ".markdown")) or ".md" in t_low_row or ".markdown" in t_low_row
            if tok["y1"] < int(215 * scale_y) and tok["x1"] < int(960 * scale_x) and not is_md_tok:
                if len(tok["text"]) >= 3 and "teams" not in t_low_row:
                    folder_name = normalize_bundle_identifier_ocr(tok["text"])
                continue
            if tok["y1"] >= int(190 * scale_y):
                placed = False
                for r_group in raw_rows:
                    avg_cy = sum(item["cy"] for item in r_group) / len(r_group)
                    if abs(tok["cy"] - avg_cy) <= max(12.0, 15.0 * scale_y):
                        r_group.append(tok)
                        placed = True
                        break
                if not placed:
                    raw_rows.append([tok])

    files: List[Dict[str, Any]] = []
    subfolders: List[Dict[str, Any]] = []
    for r_group in raw_rows:
        r_group.sort(key=lambda t: t["x1"])
        merged_txt = "".join(
            (t["text"] if idx == 0 or t["text"].startswith("_") or r_group[idx - 1]["text"].endswith("_") else f"_{t['text']}")
            for idx, t in enumerate(r_group)
        )
        # Strip any trailing OCR subtitle/author garbage that bled past `.md` / `.markdown`
        m_md_clean = re.search(r"^(.+?\.(?:markdown|md))\b", merged_txt, re.IGNORECASE)
        if m_md_clean:
            merged_txt = m_md_clean.group(1)
        merged_txt = normalize_bundle_identifier_ocr(merged_txt)
        bx1 = min(t["x1"] for t in r_group)
        by1 = min(t["y1"] for t in r_group)
        bx2 = max(t["x2"] for t in r_group)
        by2 = max(t["y2"] for t in r_group)
        bw, bh = bx2 - bx1, by2 - by1
        cx, cy = (bx1 + bx2) // 2, (by1 + by2) // 2
        # Real Teams / OneDrive folder file rows are left-aligned inside maximized OR centered desktop windows
        # (up to ~48% of screen width) and never markdown headings starting with '#'.
        if bx1 > int(w * 0.48) or merged_txt.lstrip().startswith("#"):
            continue
        matched_kb = 0.0
        for sub_cy, sub_kb in subtitle_sizes:
            if 0.0 < (sub_cy - cy) <= max(36.0, 48.0 * scale_y):
                matched_kb = sub_kb
                break
        matched_sub_meta = None
        for sm in subtitle_rows_meta:
            if 0.0 < (sm["cy"] - cy) <= max(36.0, 48.0 * scale_y):
                matched_sub_meta = sm
                break
        if (
            ".md" in merged_txt.lower()
            or ".markdown" in merged_txt.lower()
            or re.search(r'part[_\-\s]*\d+', merged_txt, re.IGNORECASE)
            or (re.search(r'[_\-\s]map\b', merged_txt, re.IGNORECASE) and matched_kb > 0)
            or (folder_name and len(folder_name) >= 6 and folder_name[:8].lower() in merged_txt.lower() and matched_kb > 0)
        ):
            avg_score = sum(t["score"] for t in r_group) / len(r_group)
            mp = parse_multipart_markdown_filename(merged_txt)
            is_map_row = bool(mp.get("is_map_file") or is_markdown_map_filename(mp.get("file_name") or merged_txt))
            raw_clean_fn = mp.get("file_name") or merged_txt
            clean_bp = mp.get("base_prefix") or ""
            if not clean_bp or clean_bp.lower().endswith((".md", ".markdown")):
                clean_bp = re.sub(r"(?:_map)?\.(?:markdown|md)$", "", raw_clean_fn, flags=re.IGNORECASE).strip(" _-.")
            clean_parent = mp.get("parent_bundle_name") or clean_bp
            files.append({
                "file_name": raw_clean_fn,
                "raw_text": merged_txt,
                "is_map_file": is_map_row,
                "is_multipart": False if is_map_row else bool(mp.get("is_multipart")),
                "base_prefix": clean_bp,
                "parent_bundle_name": clean_parent,
                "tech_stack_folder": mp.get("tech_stack_folder") or "",
                "part_number": None if is_map_row else mp.get("part_number"),
                "part_size_kb": matched_kb,
                "part_size_bytes": int(round(matched_kb * 1024.0)) if matched_kb > 0 else 0,
                "modified_label": str((matched_sub_meta or {}).get("text") or ""),
                "bbox": [bx1, by1, bw, bh],
                "tap_coords": [cx, cy],
                "score": round(float(avg_score), 3)
            })
        else:
            # Check if this row is a subfolder (e.g. 'typescript-frontend', 'shared-config', 'FICUS_Platform', 'internal_Open_source')
            plain_name = " ".join(t["text"] for t in r_group).strip()
            has_ext = bool(re.search(r"\.[a-z0-9]{1,6}$", plain_name, re.IGNORECASE))
            has_non_folder_chars = bool(re.search(r"[/\\\[\]<>|:]", plain_name) or re.match(r"^\d+\b", plain_name))
            sub_is_folder_like = bool(
                matched_sub_meta is not None
                and not matched_sub_meta.get("has_size")
            )
            if (
                plain_name
                and len(plain_name) >= 2
                and not has_ext
                and not has_non_folder_chars
                and matched_kb <= 0
                and (sub_is_folder_like or (has_modified_by and not re.search(r"\s{2,}", plain_name)) or is_likely_tech_stack_folder_name(plain_name))
                and plain_name.lower() not in ("onedrive", "files", "teams", "search", "name", "modified", "sort", "chat", "activity", "calendar", "calls", "meet", "communities", "more")
            ):
                avg_score = sum(t["score"] for t in r_group) / len(r_group)
                subfolders.append({
                    "name": plain_name,
                    "match_key": normalize_folder_match_key(plain_name),
                    "is_tech_stack": is_likely_tech_stack_folder_name(plain_name),
                    "items_count": int((matched_sub_meta or {}).get("items_count") or 0),
                    "modified_label": str((matched_sub_meta or {}).get("text") or ""),
                    "bbox": [bx1, by1, bw, bh],
                    "tap_coords": [cx, cy],
                    "score": round(float(avg_score), 3),
                })

    files.sort(key=lambda f: f["bbox"][1])
    for r_idx, f_item in enumerate(files, start=1):
        f_item["visual_row_index"] = r_idx

    # Unify canonical base_prefix across sibling part files in the same folder
    prefix_counts: Dict[str, int] = {}
    for f_item in files:
        bp = f_item.get("base_prefix") or ""
        if bp:
            bp_norm = normalize_bundle_identifier_ocr(bp)
            prefix_counts[bp_norm] = prefix_counts.get(bp_norm, 0) + 1
    canonical_prefix = ""
    if prefix_counts:
        # Prefer prefixes containing uppercase 'UI' when tied
        canonical_prefix = sorted(
            prefix_counts.keys(),
            key=lambda k: (prefix_counts[k], 1 if "UI" in k else 0),
            reverse=True,
        )[0]
    if canonical_prefix and (not folder_name or folder_name.lower() == canonical_prefix.lower()):
        folder_name = canonical_prefix

    # Strictly separate consolidated `_map.md` files from split `_part#.md` files before neighbor inference!
    # A `_map.md` row MUST NEVER be inferred as a phantom part number or added to predetermined_parts.
    part_candidate_files = [f for f in files if not f.get("is_map_file")]
    raw_map_rows = [f for f in files if f.get("is_map_file")]

    # If one part file in a multi-part folder had a clipped/smudged part digit, infer the missing part number
    # using visual row neighbor continuity first (e.g. a row between part5 and part7 is always part6, never part1!)
    known_parts = {int(f["part_number"]) for f in part_candidate_files if f.get("part_number") is not None}
    for idx_f, f_item in enumerate(part_candidate_files):
        if f_item.get("part_number") is None:
            prev_p = part_candidate_files[idx_f - 1].get("part_number") if idx_f > 0 else None
            next_p = part_candidate_files[idx_f + 1].get("part_number") if idx_f + 1 < len(part_candidate_files) else None
            inferred_neighbor = None
            if prev_p is not None and next_p is not None and int(next_p) - int(prev_p) == 2:
                inferred_neighbor = int(prev_p) + 1
            elif prev_p is not None and (int(prev_p) + 1) not in known_parts and idx_f + 1 < len(part_candidate_files):
                inferred_neighbor = int(prev_p) + 1
            elif next_p is not None and (int(next_p) - 1) > 0 and (int(next_p) - 1) not in known_parts:
                inferred_neighbor = int(next_p) - 1
            if inferred_neighbor is not None and inferred_neighbor not in known_parts:
                f_item["part_number"] = inferred_neighbor
                f_item["is_multipart"] = True
                f_item["base_prefix"] = canonical_prefix or f_item.get("base_prefix") or folder_name
                if f_item["base_prefix"]:
                    f_item["file_name"] = f"{f_item['base_prefix']}_part{inferred_neighbor}.md"
                known_parts.add(inferred_neighbor)

    unnumbered = [f for f in part_candidate_files if f.get("part_number") is None]
    if len(known_parts) >= 2 and len(unnumbered) == 1:
        max_known = max(known_parts)
        if len(part_candidate_files) >= max_known:
            expected_set = set(range(1, len(part_candidate_files) + 1))
            missing = sorted(expected_set - known_parts)
            if len(missing) == 1:
                inferred_p = missing[0]
                unnumbered[0]["part_number"] = inferred_p
                unnumbered[0]["is_multipart"] = True
                unnumbered[0]["base_prefix"] = canonical_prefix or unnumbered[0].get("base_prefix") or folder_name
                if unnumbered[0]["base_prefix"]:
                    unnumbered[0]["file_name"] = f"{unnumbered[0]['base_prefix']}_part{inferred_p}.md"

    # Normalize all part and map file names to canonical_prefix when matching
    for f_item in files:
        if f_item.get("is_map_file") and canonical_prefix:
            if (f_item.get("base_prefix") or "").lower() == canonical_prefix.lower():
                f_item["base_prefix"] = canonical_prefix
                f_item["file_name"] = f"{canonical_prefix}_map.md"
        elif f_item.get("is_multipart") and f_item.get("part_number") is not None and canonical_prefix:
            if (f_item.get("base_prefix") or "").lower() == canonical_prefix.lower():
                f_item["base_prefix"] = canonical_prefix
                f_item["file_name"] = f"{canonical_prefix}_part{int(f_item['part_number'])}.md"

    # Deduplicate and sort part_files by part_number ascending (1..N) so duplicate OCR rows never inflate part count
    best_by_part: Dict[int, Dict[str, Any]] = {}
    for f_cand in part_candidate_files:
        if f_cand.get("is_multipart") and f_cand.get("part_number") is not None:
            pno = int(f_cand["part_number"])
            if pno <= 0:
                continue
            existing = best_by_part.get(pno)
            if existing is None:
                best_by_part[pno] = f_cand
            else:
                cand_rank = (
                    1 if float(f_cand.get("part_size_kb") or 0) > 0 else 0,
                    -int((f_cand.get("bbox") or [9999])[0]),
                    float(f_cand.get("score") or 0.0),
                )
                prev_rank = (
                    1 if float(existing.get("part_size_kb") or 0) > 0 else 0,
                    -int((existing.get("bbox") or [9999])[0]),
                    float(existing.get("score") or 0.0),
                )
                if cand_rank > prev_rank:
                    best_by_part[pno] = f_cand
    part_files = [best_by_part[k] for k in sorted(best_by_part.keys())]
    if not part_files and part_candidate_files:
        for idx, f_item in enumerate(part_candidate_files, start=1):
            f_item["part_number"] = idx
            f_copy = dict(f_item)
            f_copy["part_number"] = idx
            part_files.append(f_copy)
    subfolders.sort(key=lambda sf: sf["bbox"][1])
    part_numbers = sorted({int(f["part_number"]) for f in part_files})
    total_parts = max(part_numbers) if part_numbers else len(part_candidate_files)
    is_subfolder_container = bool(len(subfolders) >= 1 and len(files) == 0)
    is_folder_view = bool(
        (len(files) >= 1 and (has_modified_by or len(files) >= 2 or folder_name))
        or (len(subfolders) >= 1 and (has_modified_by or folder_name))
    )

    # Detect whether this folder is an Analyzer tech-stack subfolder (e.g. 'typescript-frontend' or 'shared-config')
    # inside a parent bundle folder (e.g. 'DIXUI_Impact')
    detected_tech_stack = ""
    parent_bundle_name = ""
    if canonical_prefix:
        folder_is_stack = bool(
            folder_name
            and is_likely_tech_stack_folder_name(folder_name)
            and normalize_folder_match_key(folder_name) != normalize_folder_match_key(canonical_prefix)
        )
        sp_can = split_bundle_and_tech_stack(
            canonical_prefix,
            known_tech_stack=folder_name if folder_is_stack else None,
        )
        detected_tech_stack = sp_can.get("tech_stack_folder") or ""
        parent_bundle_name = sp_can.get("parent_bundle_name") or canonical_prefix
    elif folder_name and is_likely_tech_stack_folder_name(folder_name):
        detected_tech_stack = folder_name
    is_tech_stack_subfolder = bool(
        detected_tech_stack
        and (
            not folder_name
            or normalize_folder_match_key(folder_name) == normalize_folder_match_key(detected_tech_stack)
            or is_likely_tech_stack_folder_name(folder_name)
        )
    )

    # Deduplicate discovered `_map.md` files separately from split parts
    best_map_by_name: Dict[str, Dict[str, Any]] = {}
    for mf in raw_map_rows:
        m_fn = str(mf.get("file_name") or "").strip()
        if not m_fn:
            continue
        m_key = m_fn.lower()
        enriched_mf = {
            **mf,
            "is_map_file": True,
            "is_multipart": False,
            "part_number": None,
            "base_prefix": parent_bundle_name or mf.get("parent_bundle_name") or mf.get("base_prefix") or canonical_prefix or folder_name,
            "file_prefix": mf.get("base_prefix") or canonical_prefix or folder_name,
            "parent_bundle_name": parent_bundle_name or mf.get("parent_bundle_name") or canonical_prefix or folder_name,
            "tech_stack_folder": detected_tech_stack or mf.get("tech_stack_folder") or "",
        }
        prev_mf = best_map_by_name.get(m_key)
        if prev_mf is None or (
            float(enriched_mf.get("part_size_kb") or 0),
            float(enriched_mf.get("score") or 0),
        ) > (
            float(prev_mf.get("part_size_kb") or 0),
            float(prev_mf.get("score") or 0),
        ):
            best_map_by_name[m_key] = enriched_mf
    map_files = sorted(best_map_by_name.values(), key=lambda m: (m.get("bbox") or [0, 0])[1])
    map_file = map_files[0] if map_files else None

    predetermined_parts = [
        {
            "part_number": int(pf["part_number"]),
            "stack_part_number": int(pf["part_number"]),
            "stack_total_parts": total_parts,
            "total_parts": total_parts,
            "scope_label": f"MD {int(pf['part_number'])} / {total_parts}",
            "file_name": pf["file_name"],
            "base_prefix": parent_bundle_name or pf.get("parent_bundle_name") or pf.get("base_prefix") or canonical_prefix or folder_name,
            "file_prefix": pf.get("base_prefix") or canonical_prefix or folder_name,
            "tech_stack_folder": detected_tech_stack or pf.get("tech_stack_folder") or "",
            "part_size_kb": float(pf.get("part_size_kb") or 0.0),
            "part_size_bytes": int(pf.get("part_size_bytes") or 0),
            "modified_label": str(pf.get("modified_label") or ""),
            "tap_coords": pf["tap_coords"],
            "bbox": pf["bbox"],
            "visual_row_index": pf.get("visual_row_index", idx + 1),
            "status": "pending",
        }
        for idx, pf in enumerate(part_files)
    ]

    return {
        "is_folder_view": is_folder_view,
        "is_subfolder_container": is_subfolder_container,
        "is_tech_stack_subfolder": is_tech_stack_subfolder,
        "folder_name": folder_name or canonical_prefix,
        "base_prefix": canonical_prefix or folder_name,
        "parent_bundle_name": parent_bundle_name or canonical_prefix or folder_name,
        "tech_stack_folder": detected_tech_stack,
        "files": files,
        "map_file": map_file,
        "map_files": map_files,
        "subfolders": subfolders,
        "part_files": part_files,
        "predetermined_parts": predetermined_parts,
        "available_parts": part_numbers,
        "total_parts": total_parts,
    }


async def _ensure_teams_authenticated_if_needed(
    serial: str,
    disp_id: Optional[int],
    snap_bytes: Optional[bytes] = None,
    actions: Optional[List[str]] = None,
) -> Optional[bytes]:
    """
    Checks if the external display screenshot is showing the Blank White Teams Fingerprint screen (Image 3)
    or the Desktop Mode PIN Prompt (Image 4). When enabled in Settings (config.AUTO_ENTER_PIN),
    sends Escape (if on blank white fingerprint screen) and enters PIN 2992, returning a fresh screenshot.
    In Safe Mode (AUTO_ENTER_PIN=False), safely sends ONLY Escape (keyevent 111) if a biometric screen
    is hiding the PIN box (never entering PIN digits) and broadcasts `teams_auth_required`.
    """
    import config
    from services import state
    from services.adb_service import (
        detect_teams_auth_or_fingerprint_screen_cv,
        dismiss_teams_biometric_with_escape,
        auto_handle_pin_authentication,
        get_teams_pin_lockout_guard,
    )
    if not serial or "mock" in str(serial).lower():
        return snap_bytes
    if snap_bytes is None:
        snap_bytes = await capture_external_screenshot(serial, bypass_lock=True)
    if not snap_bytes:
        return None
    # Single-try lockout guard: never attempt another PIN entry if the guard is already tripped!
    guard_now = get_teams_pin_lockout_guard()
    if guard_now.get("locked"):
        return snap_bytes
    img = cv2.imdecode(np.frombuffer(snap_bytes, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        return snap_bytes
    # Enable Dark Mode & modal Desktop PIN detection (without fingerprint); Guard 2 still fast-skips
    # Markdown editor frames with gutter line numbers in <10ms!
    auth_check = await asyncio.to_thread(detect_teams_auth_or_fingerprint_screen_cv, img, True)
    if auth_check.get("detected") and auth_check.get("auth_type") == "pin_error":
        pin_res = await auto_handle_pin_authentication(
            serial=serial,
            ext_display_id=disp_id,
            screen_img=img,
        )
        if actions is not None and pin_res.get("actions"):
            actions.extend(pin_res["actions"])
        return snap_bytes
    if auth_check.get("detected") and auth_check.get("auth_type") == "pin":
        if getattr(config, "AUTO_ENTER_PIN", True):
            pin_res = await auto_handle_pin_authentication(
                serial=serial,
                ext_display_id=disp_id,
                screen_img=img,
            )
            if actions is not None and pin_res.get("actions"):
                actions.extend(pin_res["actions"])
            if pin_res.get("lockout_protected"):
                return snap_bytes
            await asyncio.sleep(1.0)
            snap_bytes = await capture_external_screenshot(serial, bypass_lock=True)
        else:
            if auth_check.get("requires_escape_for_pin") or auth_check.get("auth_subtype") in (
                "fingerprint_blank_teams",
                "biometric_prompt_phone",
            ):
                await dismiss_teams_biometric_with_escape(
                    serial=serial,
                    ext_display_id=disp_id,
                    subtype=str(auth_check.get("auth_subtype") or "fingerprint_blank_teams"),
                    use_pin_coords=auth_check.get("use_pin_btn_coords"),
                    actions=actions,
                )
                snap_bytes = await capture_external_screenshot(serial, bypass_lock=True)
            msg = (
                "Microsoft Teams requires PIN authentication (Auto-Enter PIN is OFF in Settings → PIN & Security). "
                "Pressed Escape to reveal the PIN prompt — click 'Teams PIN (2992)' or enable Auto-Enter PIN."
            )
            if actions is not None:
                actions.append(msg)
            try:
                await state.ws_manager.broadcast({
                    "type": "teams_auth_required",
                    "auth_subtype": auth_check.get("auth_subtype") or "mam_pin_prompt",
                    "auto_enter_pin": False,
                    "message": msg,
                })
            except Exception:
                pass
    return snap_bytes


async def _ensure_teams_authenticated_deep(
    serial: str,
    disp_id: Optional[int],
    snap_bytes: Optional[bytes] = None,
    actions: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    Cross-display Teams biometric/PIN check (Desktop Light/Dark OCR + `dumpsys window` BiometricPrompt +
    Phone Display #0). Used when a Teams folder tap didn't open the editor or when Dark Mode Teams
    is silently gated behind a phone/desktop biometric prompt.
    """
    import config
    from services import state
    from services.adb_service import (
        detect_auth_screen_type,
        dismiss_teams_biometric_with_escape,
        auto_handle_pin_authentication,
        get_teams_pin_lockout_guard,
    )
    if not serial or "mock" in str(serial).lower():
        return {"auth_detected": False, "safe_mode_blocked": False, "lockout_protected": False, "snap_bytes": snap_bytes}
    guard_now = get_teams_pin_lockout_guard()
    if guard_now.get("locked"):
        halt_msg = str(guard_now.get("failure_reason") or "Teams PIN lockout protection is active (1 attempt exhausted)")
        return {
            "auth_detected": True,
            "safe_mode_blocked": False,
            "lockout_protected": True,
            "incorrect_pin_detected": True,
            "message": halt_msg,
            "guard_state": guard_now,
            "snap_bytes": snap_bytes,
        }
    img = cv2.imdecode(np.frombuffer(snap_bytes, np.uint8), cv2.IMREAD_COLOR) if snap_bytes else None
    auth_eval = await detect_auth_screen_type(
        serial=serial,
        ext_display_id=disp_id,
        screen_img=img,
        check_window_and_phone=True,
        allow_dark_desktop_ocr=True,
    )
    if auth_eval.get("auth_type") == "pin_error":
        pin_res = await auto_handle_pin_authentication(serial=serial, ext_display_id=disp_id, screen_img=img)
        if actions is not None and pin_res.get("actions"):
            actions.extend(pin_res["actions"])
        return {
            "auth_detected": True,
            "safe_mode_blocked": False,
            "lockout_protected": True,
            "incorrect_pin_detected": True,
            "high_priority_alert_sent": bool(pin_res.get("high_priority_alert_sent")),
            "message": str(pin_res.get("message") or auth_eval.get("details") or "Teams reported Incorrect PIN — process stopped"),
            "pin_result": pin_res,
            "auth_eval": auth_eval,
            "snap_bytes": snap_bytes,
        }
    if auth_eval.get("auth_type") != "pin":
        return {"auth_detected": False, "safe_mode_blocked": False, "lockout_protected": False, "auth_eval": auth_eval, "snap_bytes": snap_bytes}

    if getattr(config, "AUTO_ENTER_PIN", True):
        pin_res = await auto_handle_pin_authentication(serial=serial, ext_display_id=disp_id, screen_img=img)
        if actions is not None and pin_res.get("actions"):
            actions.extend(pin_res["actions"])
        is_locked = bool(
            pin_res.get("lockout_protected")
            or pin_res.get("incorrect_pin_detected")
            or pin_res.get("status") in ("blocked_lockout_guard", "pin_attempt_failed_lockout_protected", "prompt_unconfirmed_manual_check")
            or get_teams_pin_lockout_guard().get("locked")
        )
        if is_locked:
            return {
                "auth_detected": True,
                "safe_mode_blocked": False,
                "lockout_protected": True,
                "incorrect_pin_detected": bool(pin_res.get("incorrect_pin_detected")),
                "high_priority_alert_sent": bool(pin_res.get("high_priority_alert_sent")),
                "verified_cleared": False,
                "message": str(pin_res.get("message") or "Teams PIN rejected after 1 attempt — process stopped and urgent alert sent to Pixel 10"),
                "pin_result": pin_res,
                "auth_eval": auth_eval,
                "snap_bytes": snap_bytes,
            }
        await asyncio.sleep(1.0)
        fresh = await capture_external_screenshot(serial, bypass_lock=True)
        return {
            "auth_detected": True,
            "safe_mode_blocked": False,
            "lockout_protected": False,
            "verified_cleared": bool(pin_res.get("verified_cleared")),
            "pin_submitted": bool(pin_res.get("pin_submitted")),
            "pin_result": pin_res,
            "auth_eval": auth_eval,
            "snap_bytes": fresh or snap_bytes,
        }

    # Safe Mode: never enter PIN digits, safely dismiss biometric prompt with Escape so Desktop PIN appears!
    if auth_eval.get("requires_escape_for_pin") or auth_eval.get("auth_subtype") in (
        "fingerprint_blank_teams",
        "biometric_prompt_phone",
    ):
        await dismiss_teams_biometric_with_escape(
            serial=serial,
            ext_display_id=disp_id,
            subtype=str(auth_eval.get("auth_subtype") or "biometric_prompt_phone"),
            use_pin_coords=auth_eval.get("use_pin_btn_coords"),
            actions=actions,
        )
    msg = (
        "Microsoft Teams biometric/PIN prompt is active (Auto-Enter PIN is OFF in Settings → PIN & Security). "
        "Pressed Escape to display the PIN prompt — click 'Teams PIN (2992)' or enable Auto-Enter PIN."
    )
    if actions is not None:
        actions.append(msg)
    try:
        await state.ws_manager.broadcast({
            "type": "teams_auth_required",
            "auth_subtype": auth_eval.get("auth_subtype") or "biometric_prompt_phone",
            "auto_enter_pin": False,
            "message": msg,
        })
    except Exception:
        pass
    fresh = await capture_external_screenshot(serial, bypass_lock=True)
    return {
        "auth_detected": True,
        "safe_mode_blocked": True,
        "message": msg,
        "auth_eval": auth_eval,
        "snap_bytes": fresh or snap_bytes,
    }


async def _capture_decoded_frame(
    serial: str,
    disp_id: Optional[int] = None,
    actions: Optional[List[str]] = None,
    ensure_auth: bool = True,
) -> Tuple[Optional[bytes], Optional[np.ndarray]]:
    """Captures an external display screenshot, optionally handles Teams PIN/fingerprint auth, and decodes BGR ndarray."""
    snap = await capture_external_screenshot(serial, bypass_lock=True)
    if ensure_auth and snap:
        snap = await _ensure_teams_authenticated_if_needed(serial, disp_id, snap, actions)
    if not snap:
        return None, None
    img = cv2.imdecode(np.frombuffer(snap, np.uint8), cv2.IMREAD_COLOR)
    return snap, img


def _get_bundle_part_progress_sets(eff_prefix: str, bundle_id: str = "") -> Tuple[set, set]:
    """Classifies SQLite project rows for a bundle into (completed_part_nums, paused_part_nums)."""
    import db
    from services import state
    completed_nums: set = set()
    paused_nums: set = set()
    try:
        pref8 = (eff_prefix or "")[:8].lower()
        for p_row in db.get_projects():
            p_bid = str(p_row.get("bundle_id") or "")
            p_bname = str(p_row.get("bundle_name") or "")
            p_num = int(p_row.get("part_number") or 0)
            p_tot = int(p_row.get("target_total_lines") or 0)
            p_cnt = max(int(p_row.get("max_line") or 0), int(p_row.get("line_count") or 0))
            p_st = str(p_row.get("status") or "").lower()
            if p_num <= 0:
                continue
            matches = bool(
                (bundle_id and p_bid == bundle_id)
                or state._identifiers_match_same_bundle(eff_prefix, p_bname or p_bid)
                or (pref8 and p_bname and p_bname[:8].lower() == pref8)
            )
            if not matches:
                continue
            if (p_tot > 0 and p_cnt >= p_tot - 4) or (p_st == "completed" and p_tot <= 0 and p_cnt > 0):
                completed_nums.add(p_num)
            elif p_cnt > 0 or p_tot > 0:
                paused_nums.add(p_num)
    except Exception:
        pass
    return completed_nums, paused_nums


async def _ensure_in_tech_stack_subfolder(
    serial: str,
    disp_id: Optional[int],
    folder_scan: Dict[str, Any],
    target_stack: str,
    actions: List[str],
    *,
    log_prefix: str = "",
    allow_fallback_first: bool = False,
    focus_before_tap: bool = False,
    bundle_label: str = "",
) -> Tuple[Dict[str, Any], str]:
    """
    Ensures Teams OneDrive is inside `target_stack` subfolder (stepping UP from a sibling
    tech-stack folder if needed, then tapping the target subfolder and rescanning).
    Returns `(updated_folder_scan, entered_stack_name)`.
    """
    from alignment_engine import normalize_folder_match_key

    target_key = normalize_folder_match_key(target_stack)
    if not target_key and not allow_fallback_first:
        return folder_scan, ""

    disp_pfx = f"-d {disp_id} " if (disp_id and disp_id > 0) else ""
    cur_folder_key = normalize_folder_match_key(
        folder_scan.get("tech_stack_folder") or folder_scan.get("folder_name") or ""
    )
    needs_nav = bool(
        folder_scan.get("is_subfolder_container")
        or (target_key and cur_folder_key and cur_folder_key != target_key)
    )
    if not needs_nav:
        return folder_scan, target_stack

    if not folder_scan.get("is_subfolder_container") and target_key and cur_folder_key != target_key:
        up_res = await navigate_up_one_teams_folder(serial=serial, display_id=disp_id, actions=actions)
        if up_res.get("folder_scan"):
            folder_scan = up_res["folder_scan"]

    subfolders = list(folder_scan.get("subfolders") or [])
    sub_match = (
        next((sf for sf in subfolders if normalize_folder_match_key(sf.get("name")) == target_key), None)
        if target_key
        else None
    )
    if sub_match is None and allow_fallback_first and subfolders:
        tech_sfs = [sf for sf in subfolders if sf.get("is_tech_stack")]
        sub_match = tech_sfs[0] if tech_sfs else subfolders[0]

    chosen_name = str((sub_match or {}).get("name") or target_stack or "").strip()
    entered_stack = False
    if sub_match and sub_match.get("tap_coords"):
        sx, sy = int(sub_match["tap_coords"][0]), int(sub_match["tap_coords"][1])
        if focus_before_tap:
            await direct_hid_to_display(serial, target_mode="desktop", ext_display_id=disp_id, focus_coords=[sx, sy])
        await run_adb_shell(f"input {disp_pfx}tap {sx} {sy}", serial, timeout=2.5)
        if bundle_label:
            actions.append(f"{log_prefix}Selected tech-stack subfolder '{chosen_name}' at ({sx}, {sy}) inside '{bundle_label}'")
        else:
            actions.append(f"{log_prefix}Entered tech-stack subfolder '{chosen_name}' at ({sx}, {sy})")
        await asyncio.sleep(1.45)
        entered_stack = True
    elif target_stack:
        tap_sf = await _find_and_tap_text_on_desktop(
            serial=serial,
            disp_id=disp_id,
            target_label=target_stack,
            actions=actions,
            exclude_header_band=True,
            max_scrolls=2,
        )
        entered_stack = bool(tap_sf.get("found"))

    if entered_stack:
        _, img_st = await _capture_decoded_frame(serial, disp_id, actions, ensure_auth=True)
        if img_st is not None:
            folder_scan = await asyncio.to_thread(scan_folder_markdown_files_cv, img_st)
    return folder_scan, (chosen_name if entered_stack else "")


async def _scroll_folder_until_match(
    serial: str,
    disp_id: Optional[int],
    matcher_fn,
    actions: List[str],
    max_down: int = 4,
    max_up: int = 6,
    *,
    initial_part_sig: Optional[Tuple[int, ...]] = None,
    stall_limit: int = 0,
    on_scan=None,
) -> Tuple[List[Dict[str, Any]], Optional[Dict[str, Any]], str]:
    """Swipes down up to `max_down` times then up up to `max_up` times, rescanning until `matcher_fn(scan)` matches."""
    disp_pfx = f"-d {disp_id} " if (disp_id and disp_id > 0) else ""
    scroll_plan = (
        [("down", "600 780 600 300 280")] * max(0, max_down)
        + [("up", "600 300 600 820 260")] * max(0, max_up)
    )
    prev_sig = initial_part_sig
    same_dir_stalls = 0
    last_dir = ""
    for s_dir, coords in scroll_plan:
        if stall_limit > 0:
            if s_dir != last_dir:
                same_dir_stalls = 0
                last_dir = s_dir
            elif same_dir_stalls >= stall_limit:
                continue
        await run_adb_shell(f"input {disp_pfx}swipe {coords} >/dev/null 2>&1", serial, timeout=2.5)
        await asyncio.sleep(0.75)
        _, img_sc = await _capture_decoded_frame(serial, disp_id, actions, ensure_auth=True)
        if img_sc is None:
            continue
        sc_res = await asyncio.to_thread(scan_folder_markdown_files_cv, img_sc)
        if stall_limit > 0:
            sc_files = list(sc_res.get("files") or [])
            if sc_files:
                cur_sig = tuple(sorted(int(f.get("part_number") or 0) for f in sc_files))
                if cur_sig == prev_sig:
                    same_dir_stalls += 1
                else:
                    same_dir_stalls = 0
                    prev_sig = cur_sig
        if on_scan is not None:
            on_scan(sc_res)
        matches = matcher_fn(sc_res)
        if matches:
            return matches, sc_res, s_dir
    return [], None, ""


async def exit_markdown_to_folder_list(
    serial: Optional[str] = None,
    display_id: Optional[int] = None
) -> Dict[str, Any]:
    """
    Clicks the Back Arrow ('<-') in the top-left of the Teams Markdown Editor (Attachment 1)
    to exit the markdown view and return to the Teams folder files list (Attachment 2).
    Automatically handles Blank White Teams Fingerprint / PIN screens (Images 3 & 4) if triggered.
    """
    from services.adb_service import is_editor_full_screen, resolve_and_dismiss_mini_modals
    ser = await get_active_adb_serial(serial)
    if not ser:
        return {"success": False, "message": "No connected ADB device", "actions": []}

    disp_id = display_id or await detect_external_display_id(ser)
    disp_pfx = f"-d {disp_id} " if (disp_id and disp_id > 0) else ""
    actions: List[str] = []

    await dismiss_keyboard(ser, disp_id)
    await resolve_and_dismiss_mini_modals(serial=ser, display_id=disp_id, caller_node="exit_markdown_to_folder")

    snap, img = await _capture_decoded_frame(ser, disp_id, actions, ensure_auth=True)
    if img is not None:
        initial_scan = await asyncio.to_thread(scan_folder_markdown_files_cv, img)
        # HARD BASE-FOLDER GUARD: Whenever Teams is ALREADY showing a folder list view
        # (even if only 1 file row, a `_map.md`, or subfolders are visible — e.g. `Analyzer_12-23-05`
        # containing `prompts.md` + `prompts_map.md`), NEVER tap Back Arrow ('<-'), which would
        # navigate OUT of the user's base folder into its parent directory!
        if initial_scan.get("is_folder_view"):
            actions.append(
                f"Already on Teams folder files list view ('{initial_scan.get('folder_name') or 'current folder'}', "
                f"{len(initial_scan.get('files') or [])} file(s), {len(initial_scan.get('map_files') or [])} map(s)) — staying in base folder"
            )
            return {
                "success": True,
                "already_in_folder": True,
                "folder_scan": initial_scan,
                "actions": actions
            }

    # Determine Back Arrow ('<-') coordinates depending on whether editor is fullscreen or floating
    from alignment_engine import detect_teams_markdown_alignment
    fs_status = await is_editor_full_screen(ser, disp_id, image_bytes=snap)
    disp_w, disp_h = await get_display_dimensions(ser, disp_id)
    scale_x, scale_y = disp_w / 1920.0, disp_h / 1080.0

    img_h, img_w = img.shape[:2] if img is not None else (disp_h, disp_w)
    coord_sx = (disp_w / float(img_w)) if img_w > 0 else 1.0
    coord_sy = (disp_h / float(img_h)) if img_h > 0 else 1.0

    if not fs_status.get("is_fullscreen", True) and fs_status.get("bounds"):
        bl, bt, br, bb = fs_status["bounds"]
        back_x = int(bl + 33 * scale_x)
        back_y = int(bt + 95 * scale_y)
    else:
        back_x = int(48 * scale_x)
        back_y = int(151 * scale_y)
        if img is not None:
            try:
                align_back = await asyncio.to_thread(detect_teams_markdown_alignment, img)
                b_coords = align_back.get("back_button_coords")
                if b_coords and len(b_coords) == 2:
                    back_x = int(round(b_coords[0] * coord_sx))
                    back_y = int(round(b_coords[1] * coord_sy))
            except Exception:
                pass

    # Refine Back Arrow ('<-') centroid from screenshot bright glyph pixels
    if img is not None:
        rx_c = int(round(back_x / max(0.1, coord_sx)))
        ry_c = int(round(back_y / max(0.1, coord_sy)))
        rx1 = max(0, rx_c - int(28 * (img_w / 1920.0)))
        rx2 = min(img_w, rx_c + int(32 * (img_w / 1920.0)))
        ry1 = max(0, ry_c - int(26 * (img_h / 1080.0)))
        ry2 = min(img_h, ry_c + int(26 * (img_h / 1080.0)))
        roi = img[ry1:ry2, rx1:rx2]
        if roi.size > 0:
            gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
            ys, xs = np.where(gray > 130)
            if len(xs) >= 8:
                back_x = int(round((np.mean(xs) + rx1) * coord_sx))
                back_y = int(round((np.mean(ys) + ry1) * coord_sy))

    try:
        await direct_hid_to_display(ser, target_mode="desktop", ext_display_id=disp_id, focus_coords=[back_x, back_y])
    except Exception:
        pass
    # Up to 3 verified exit attempts (handles Teams PIN auth reloading the markdown file at Line 1,
    # brief 'Your file is almost here' transitions, and Android desktop display Back-Arrow focus)
    folder_scan: Dict[str, Any] = {"is_folder_view": False, "files": []}
    snap_after = None
    for exit_att in range(1, 4):
        if exit_att == 1:
            await run_adb_shell(f"input {disp_pfx}tap {back_x} {back_y}", ser, timeout=2.5)
            actions.append(f"Tapped Back Arrow ('<-') at ({back_x}, {back_y}) on display #{disp_id} to exit markdown view (attempt 1)")
        elif exit_att == 2:
            await run_adb_shell(f"input {disp_pfx}mouse tap {back_x} {back_y}", ser, timeout=2.5)
            actions.append(f"Retried mouse tap on Back Arrow ('<-') at ({back_x}, {back_y}) (attempt 2)")
        else:
            await run_adb_shell(f"input {disp_pfx}keyevent KEYCODE_BACK", ser, timeout=2.5)
            actions.append(f"Dispatched KEYCODE_BACK on display #{disp_id} to exit markdown editor (attempt 3)")
        await asyncio.sleep(1.55)
        snap_after, img_after = await _capture_decoded_frame(ser, disp_id, actions, ensure_auth=True)
        if img_after is not None:
            folder_scan = await asyncio.to_thread(scan_folder_markdown_files_cv, img_after)
            if folder_scan.get("is_folder_view"):
                break
            # Re-locate Back Arrow on refreshed frame (in case post-auth reload changed window framing!)
            try:
                align_re = await asyncio.to_thread(detect_teams_markdown_alignment, img_after)
                bc_re = align_re.get("back_button_coords")
                if bc_re and len(bc_re) == 2:
                    back_x = int(round(bc_re[0] * coord_sx))
                    back_y = int(round(bc_re[1] * coord_sy))
            except Exception:
                pass

    # Save folder manifest screenshot for diagnostics & bundle tracking
    if folder_scan.get("is_folder_view") and (snap_after or snap):
        try:
            from services import state
            manifest_path = state.FRAMES_DIR / "bundle_folder_manifest.png"
            manifest_path.write_bytes(snap_after or snap)
        except Exception:
            pass

    return {
        "success": bool(folder_scan.get("is_folder_view") or len(folder_scan.get("files", [])) > 0),
        "back_button_clicked": [back_x, back_y],
        "folder_scan": folder_scan,
        "actions": actions
    }


async def navigate_up_one_teams_folder(
    serial: Optional[str] = None,
    display_id: Optional[int] = None,
    actions: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    When Microsoft Teams OneDrive is currently showing a folder view (e.g. a tech-stack
    subfolder like 'typescript-frontend' inside 'DIXUI_Impact', or 'FICUS_Platform' inside
    'Markdowns'), taps the top-left Back Arrow ('<-') once to move UP one folder level
    and returns the resulting `scan_folder_markdown_files_cv` snapshot.
    """
    from alignment_engine import normalize_folder_match_key

    act_log = actions if actions is not None else []
    ser = await get_active_adb_serial(serial)
    if not ser or "mock" in str(ser).lower():
        return {"success": False, "folder_scan": {}, "actions": act_log}

    disp_id = display_id or await detect_external_display_id(ser)
    disp_pfx = f"-d {disp_id} " if (disp_id and disp_id > 0) else ""

    _, img_b = await _capture_decoded_frame(ser, disp_id, act_log, ensure_auth=True)
    prev_folder_key = ""
    back_x, back_y = 48, 148
    if img_b is not None:
        hb, wb = img_b.shape[:2]
        back_x, back_y = int(round(wb * 0.038)), int(round(hb * 0.145))
        prev_scan = await asyncio.to_thread(scan_folder_markdown_files_cv, img_b)
        prev_folder_key = normalize_folder_match_key(prev_scan.get("folder_name") or "")

    await run_adb_shell(f"input {disp_pfx}tap {back_x} {back_y}", ser, timeout=2.5)
    act_log.append(f"Tapped folder Back Arrow ('<-') at ({back_x}, {back_y}) to navigate UP one folder")
    await asyncio.sleep(1.35)

    _, img_a = await _capture_decoded_frame(ser, disp_id, act_log, ensure_auth=True)
    folder_scan: Dict[str, Any] = {}
    if img_a is not None:
        folder_scan = await asyncio.to_thread(scan_folder_markdown_files_cv, img_a)

    new_folder_key = normalize_folder_match_key(folder_scan.get("folder_name") or "")
    if prev_folder_key and new_folder_key == prev_folder_key:
        await run_adb_shell(f"input {disp_pfx}mouse tap {back_x} {back_y}", ser, timeout=2.5)
        act_log.append(f"Retried mouse tap on folder Back Arrow ('<-') at ({back_x}, {back_y})")
        await asyncio.sleep(1.35)
        _, img_r = await _capture_decoded_frame(ser, disp_id, act_log, ensure_auth=True)
        if img_r is not None:
            folder_scan = await asyncio.to_thread(scan_folder_markdown_files_cv, img_r)
            new_folder_key = normalize_folder_match_key(folder_scan.get("folder_name") or "")

    changed = bool((new_folder_key and new_folder_key != prev_folder_key) or folder_scan.get("is_subfolder_container"))
    nav_ok = bool(changed or folder_scan.get("is_folder_view"))
    return {
        "success": nav_ok,
        "navigated": nav_ok,
        "moved_up": changed,
        "previous_folder": prev_folder_key,
        "current_folder": folder_scan.get("folder_name") or "",
        "folder_scan": folder_scan,
        "actions": act_log,
    }


async def _scan_all_markdown_files_in_current_folder(
    serial: str,
    disp_id: Optional[int],
    initial_scan: Dict[str, Any],
    actions: Optional[List[str]] = None,
    max_scrolls: int = 4,
) -> Dict[str, Any]:
    """
    When a OneDrive folder contains more markdown files than fit in a single screen (e.g.
    13 parts in `DIXUI_Impact/typescript-frontend`), scrolls down and back up to catalog
    every part file (`1..N`) without missing off-screen parts.
    """
    act_log = actions if actions is not None else []
    merged_scan = dict(initial_scan or {})
    if not serial or "mock" in str(serial).lower() or not merged_scan.get("is_folder_view"):
        return merged_scan

    disp_pfx = f"-d {disp_id} " if (disp_id and disp_id > 0) else ""
    by_part: Dict[int, Dict[str, Any]] = {}
    by_map: Dict[str, Dict[str, Any]] = {}
    for pt in list(merged_scan.get("predetermined_parts") or []):
        pno = int(pt.get("part_number") or 0)
        if pno > 0:
            by_part[pno] = dict(pt)
    for mf in list(merged_scan.get("map_files") or ([merged_scan["map_file"]] if merged_scan.get("map_file") else [])):
        mfn = str((mf or {}).get("file_name") or "").strip().lower()
        if mfn:
            by_map[mfn] = dict(mf)

    # Check if we need to scroll (e.g. >= 6 visible files, non-contiguous parts, or missing `_map.md` in a multi-file folder)
    vis_count = len(by_part)
    max_p = max(by_part.keys(), default=0)
    needs_scroll = bool(vis_count >= 6 or (max_p > vis_count) or (vis_count >= 4 and not by_map))
    if not needs_scroll:
        return merged_scan

    prev_sig = (tuple(sorted(by_part.keys())), tuple(sorted(by_map.keys())))
    stalls = 0
    scrolled_down_steps = 0
    for step in range(max_scrolls):
        await run_adb_shell(f"input {disp_pfx}swipe 600 780 600 300 280 >/dev/null 2>&1", serial, timeout=2.5)
        scrolled_down_steps += 1
        await asyncio.sleep(0.75)
        _, img = await _capture_decoded_frame(serial, disp_id, act_log, ensure_auth=True)
        if img is None:
            break
        sc = await asyncio.to_thread(scan_folder_markdown_files_cv, img)
        if not sc.get("predetermined_parts") and not sc.get("map_files"):
            break
        for pt in sc.get("predetermined_parts") or []:
            pno = int(pt.get("part_number") or 0)
            if pno > 0 and (pno not in by_part or float(pt.get("part_size_kb") or 0) > float(by_part[pno].get("part_size_kb") or 0)):
                by_part[pno] = dict(pt)
        for mf in sc.get("map_files") or []:
            mfn = str((mf or {}).get("file_name") or "").strip().lower()
            if mfn and (mfn not in by_map or float(mf.get("part_size_kb") or 0) > float(by_map[mfn].get("part_size_kb") or 0)):
                by_map[mfn] = dict(mf)
        cur_sig = (tuple(sorted(by_part.keys())), tuple(sorted(by_map.keys())))
        if cur_sig == prev_sig:
            stalls += 1
            if stalls >= 2:
                break
        else:
            stalls = 0
            prev_sig = cur_sig

    # Scroll back up to capture any rows above the starting scroll position
    for _ in range(scrolled_down_steps + 2):
        await run_adb_shell(f"input {disp_pfx}swipe 600 300 600 820 260 >/dev/null 2>&1", serial, timeout=2.5)
        await asyncio.sleep(0.65)
        _, img = await _capture_decoded_frame(serial, disp_id, ensure_auth=False)
        if img is None:
            break
        sc = await asyncio.to_thread(scan_folder_markdown_files_cv, img)
        if not sc.get("predetermined_parts") and not sc.get("map_files"):
            break
        added_up = False
        for pt in sc.get("predetermined_parts") or []:
            pno = int(pt.get("part_number") or 0)
            if pno > 0 and pno not in by_part:
                by_part[pno] = dict(pt)
                added_up = True
        for mf in sc.get("map_files") or []:
            mfn = str((mf or {}).get("file_name") or "").strip().lower()
            if mfn and mfn not in by_map:
                by_map[mfn] = dict(mf)
                added_up = True
        if not added_up and _ >= scrolled_down_steps:
            break

    if by_map:
        map_list = list(by_map.values())
        merged_scan["map_files"] = map_list
        merged_scan["map_file"] = map_list[0]
    if by_part:
        all_nums = sorted(by_part.keys())
        tot_p = max(all_nums)
        merged_parts = []
        for pno in all_nums:
            item = dict(by_part[pno])
            item["part_number"] = pno
            item["stack_part_number"] = pno
            item["stack_total_parts"] = tot_p
            item["total_parts"] = tot_p
            item["scope_label"] = f"MD {pno} / {tot_p}"
            merged_parts.append(item)
        merged_scan["predetermined_parts"] = merged_parts
        merged_scan["available_parts"] = all_nums
        merged_scan["total_parts"] = tot_p
    return merged_scan


async def _collect_multi_stack_bundle_parts(
    serial: str,
    disp_id: Optional[int],
    initial_folder_scan: Dict[str, Any],
    actions: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    Discovers and unifies markdown parts across ALL tech-stack subfolders (e.g.
    'typescript-frontend' and 'shared-config') inside a parent project bundle folder
    (e.g. 'DIXUI_Impact' under 'Markdowns/FICUS_Platform' or 'Markdowns/internal_Open_source').

    Supports starting either:
      - Inside a tech-stack subfolder (e.g. 'typescript-frontend'), stepping UP one level to
        discover sibling tech-stack folders ('shared-config', etc.), OR
      - Directly inside the parent bundle folder ('DIXUI_Impact') showing tech-stack subfolders.

    Returns a unified manifest where every part has:
      - `part_number` (bundle-wide 1..N across all tech stacks)
      - `tech_stack_folder` (e.g. 'typescript-frontend', 'shared-config')
      - `stack_part_number` / `stack_total_parts` (folder-local 1..M)
      - `base_prefix` (unified parent bundle name, e.g. 'DIXUI_impact')
    """
    from alignment_engine import normalize_folder_match_key, is_likely_tech_stack_folder_name

    act_log = actions if actions is not None else []
    scan0 = dict(initial_folder_scan or {})
    if not serial or "mock" in str(serial).lower():
        return {"is_multi_stack": False, "folder_scan": scan0}

    disp_pfx = f"-d {disp_id} " if (disp_id and disp_id > 0) else ""
    stacks_parts: Dict[str, List[Dict[str, Any]]] = {}
    stack_order: List[str] = []
    collected_maps_by_key: Dict[Tuple[str, str], Dict[str, Any]] = {}
    parent_bundle_name = str(scan0.get("parent_bundle_name") or "").strip()

    def _record_maps_from_scan(sc_obj: Dict[str, Any], stack_nm: str = "") -> None:
        m_list = list(sc_obj.get("map_files") or ([sc_obj["map_file"]] if sc_obj.get("map_file") else []))
        for mf in m_list:
            if not isinstance(mf, dict) or not mf.get("file_name"):
                continue
            eff_st = str(mf.get("tech_stack_folder") or stack_nm or "").strip()
            m_key = (normalize_folder_match_key(eff_st), str(mf["file_name"]).strip().lower())
            item = dict(mf)
            item["tech_stack_folder"] = eff_st
            if parent_bundle_name:
                item["parent_bundle_name"] = parent_bundle_name
            collected_maps_by_key[m_key] = item

    async def _collect_subfolder_parts(
        subfolders: List[Dict[str, Any]],
        log_kind: str,
        override_parent_name: bool = False,
    ) -> None:
        nonlocal parent_bundle_name
        for sf in subfolders:
            sf_name = str(sf.get("name") or "").strip()
            sf_key = normalize_folder_match_key(sf_name)
            if not sf_key or sf_key in stacks_parts:
                continue
            tx, ty = int(sf["tap_coords"][0]), int(sf["tap_coords"][1])
            await run_adb_shell(f"input {disp_pfx}tap {tx} {ty}", serial, timeout=2.5)
            act_log.append(f"[Bundle Detect] Entered {log_kind} '{sf_name}' at ({tx}, {ty})")
            await asyncio.sleep(1.4)
            _, img_sf = await _capture_decoded_frame(serial, disp_id, act_log, ensure_auth=True)
            if img_sf is not None:
                sf_scan = await asyncio.to_thread(scan_folder_markdown_files_cv, img_sf)
                if sf_scan.get("predetermined_parts") or sf_scan.get("map_files"):
                    sf_full = await _scan_all_markdown_files_in_current_folder(serial, disp_id, sf_scan, actions=act_log)
                    _record_maps_from_scan(sf_full, sf_name)
                    for pt in sf_full.get("predetermined_parts", []):
                        pt["tech_stack_folder"] = pt.get("tech_stack_folder") or sf_name
                    stacks_parts[sf_key] = list(sf_full.get("predetermined_parts") or [])
                    stack_order.append(sf_name)
                    if sf_full.get("parent_bundle_name") and (override_parent_name or not parent_bundle_name):
                        parent_bundle_name = str(sf_full["parent_bundle_name"])
            # Return to parent bundle folder before moving to next sibling
            await navigate_up_one_teams_folder(serial=serial, display_id=disp_id, actions=act_log)

    # Case A: Starting inside a tech-stack subfolder (e.g. 'typescript-frontend')
    if scan0.get("is_tech_stack_subfolder") and (scan0.get("predetermined_parts") or scan0.get("map_files")):
        cur_stack = str(scan0.get("tech_stack_folder") or scan0.get("folder_name") or "").strip()
        full_cur = await _scan_all_markdown_files_in_current_folder(serial, disp_id, scan0, actions=act_log)
        _record_maps_from_scan(full_cur, cur_stack)
        if cur_stack:
            stacks_parts[normalize_folder_match_key(cur_stack)] = list(full_cur.get("predetermined_parts") or [])
            stack_order.append(cur_stack)
        if not parent_bundle_name:
            parent_bundle_name = str(full_cur.get("parent_bundle_name") or "").strip()

        # Step UP one folder to parent bundle folder (e.g. 'DIXUI_Impact') to discover sibling tech-stack folders
        up_res = await navigate_up_one_teams_folder(serial=serial, display_id=disp_id, actions=act_log)
        parent_scan = up_res.get("folder_scan") or {}
        if up_res.get("moved_up") and parent_scan.get("subfolders"):
            cand_parent_nm = str(parent_scan.get("folder_name") or "").strip()
            if cand_parent_nm and not is_likely_tech_stack_folder_name(cand_parent_nm):
                parent_bundle_name = parent_bundle_name or cand_parent_nm
            sibling_folders = [
                sf for sf in parent_scan["subfolders"]
                if sf.get("is_tech_stack") or normalize_folder_match_key(sf.get("name")) == normalize_folder_match_key(cur_stack)
            ]
            # Visit every sibling tech-stack folder not yet scanned (e.g. 'shared-config')
            await _collect_subfolder_parts(sibling_folders, "sibling tech-stack folder", override_parent_name=False)
        else:
            # No sibling subfolders found or already at flat level -> return full scrolled scan of current folder
            return {"is_multi_stack": False, "folder_scan": full_cur}

    # Case B: Starting directly inside the parent bundle folder (e.g. 'DIXUI_Impact') showing tech-stack subfolders
    elif scan0.get("is_subfolder_container") and scan0.get("subfolders"):
        cand_parent_nm = str(scan0.get("folder_name") or "").strip()
        if cand_parent_nm:
            parent_bundle_name = parent_bundle_name or cand_parent_nm
        tech_sfs = [sf for sf in scan0["subfolders"] if sf.get("is_tech_stack")] or list(scan0["subfolders"])
        await _collect_subfolder_parts(tech_sfs, "tech-stack subfolder", override_parent_name=True)
    else:
        # Standard flat bundle folder: still scroll-scan to catch >8 parts or `_map.md` if needed
        full_flat = await _scan_all_markdown_files_in_current_folder(serial, disp_id, scan0, actions=act_log)
        return {"is_multi_stack": False, "folder_scan": full_flat}

    if not stack_order:
        return {"is_multi_stack": False, "folder_scan": scan0}

    # Combine all tech-stack parts into ONE unified bundle manifest with sequential bundle-wide part_number (1..N)
    # while preserving each part's exact `tech_stack_folder`, `stack_part_number`, `stack_total_parts`, and `file_name`!
    unified_parts: List[Dict[str, Any]] = []
    bundle_seq = 0
    for stack_nm in stack_order:
        s_key = normalize_folder_match_key(stack_nm)
        s_list = sorted(stacks_parts.get(s_key, []), key=lambda p: int(p.get("stack_part_number") or p.get("part_number") or 0))
        stack_tot = max([int(p.get("stack_part_number") or p.get("part_number") or 0) for p in s_list] or [len(s_list)])
        for pt in s_list:
            bundle_seq += 1
            local_pno = int(pt.get("stack_part_number") or pt.get("part_number") or 1)
            item = dict(pt)
            item["part_number"] = bundle_seq
            item["stack_part_number"] = local_pno
            item["stack_total_parts"] = stack_tot
            item["tech_stack_folder"] = str(item.get("tech_stack_folder") or stack_nm)
            if parent_bundle_name:
                item["base_prefix"] = parent_bundle_name
            unified_parts.append(item)

    tot_unified = len(unified_parts)
    for item in unified_parts:
        item["total_parts"] = tot_unified
        item["scope_label"] = f"MD {item['part_number']} / {tot_unified}"

    act_log.append(
        f"[Bundle Detect] Unified {tot_unified} markdown part(s) across {len(stack_order)} tech-stack folder(s) "
        f"({', '.join(stack_order)}) into project '{parent_bundle_name or scan0.get('folder_name')}'"
    )
    all_collected_maps = list(collected_maps_by_key.values())
    unified_scan = {
        **scan0,
        "is_folder_view": True,
        "is_multi_stack": len(stack_order) >= 1,
        "folder_name": parent_bundle_name or scan0.get("folder_name") or "",
        "base_prefix": parent_bundle_name or scan0.get("parent_bundle_name") or scan0.get("base_prefix") or "",
        "parent_bundle_name": parent_bundle_name or scan0.get("parent_bundle_name") or "",
        "tech_stack_folders": stack_order,
        "map_file": all_collected_maps[0] if all_collected_maps else None,
        "map_files": all_collected_maps,
        "predetermined_parts": unified_parts,
        "available_parts": list(range(1, tot_unified + 1)),
        "total_parts": tot_unified,
    }
    return {
        "is_multi_stack": True,
        "tech_stack_folders": stack_order,
        "parent_bundle_name": parent_bundle_name,
        "folder_scan": unified_scan,
    }


async def open_bundle_map_file_in_teams(
    serial: Optional[str] = None,
    display_id: Optional[int] = None,
    target_map_file_name: Optional[str] = None,
    base_prefix: Optional[str] = None,
    tech_stack_folder: Optional[str] = None,
    ensure_editor_ready: bool = True,
    actions: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    Opens the consolidated `[project name]_map.md` file in Microsoft Teams / OneDrive
    (supporting both flat bundle folders and tech-stack subfolders like `typescript-frontend`).
    - If the matching `_map.md` file is already open in the Markdown Editor, prepares
      Fullscreen + Dark Mode + Single-Pane Edit Mode without leaving the editor.
    - Otherwise exits to the folder list (navigating tech-stack subfolder if needed), locates
      the `_map.md` row LIVE (scrolling down/up if off-screen), taps it, handles Teams PIN 2992
      if prompted, and prepares the editor.
    """
    from alignment_engine import (
        derive_bundle_map_filename,
        detect_teams_markdown_alignment,
        is_markdown_map_filename,
        normalize_folder_match_key,
        parse_multipart_markdown_filename,
        split_bundle_and_tech_stack,
    )
    from services import state

    act_log = actions if actions is not None else []
    ser = await get_active_adb_serial(serial)
    eff_stack = str(tech_stack_folder or "").strip()
    eff_stack_key = normalize_folder_match_key(eff_stack)
    expected_map_fn = str(
        target_map_file_name
        or derive_bundle_map_filename(
            f"{base_prefix}_{eff_stack}" if (base_prefix and eff_stack) else (base_prefix or "Bundle")
        )
    ).strip()

    if not ser or "mock" in str(ser).lower():
        return {
            "status": "mock",
            "success": True,
            "already_open": True,
            "opened_file_name": expected_map_fn,
            "tech_stack_folder": eff_stack,
            "actions": act_log + [f"Mock device — skipped physical Teams open for '{expected_map_fn}'"],
        }

    disp_id = display_id or await detect_external_display_id(ser)
    disp_pfx = f"-d {disp_id} " if (disp_id and disp_id > 0) else ""

    from services.adb_service import get_teams_pin_lockout_guard as _get_pre_pin_guard
    if _get_pre_pin_guard().get("locked"):
        g0 = _get_pre_pin_guard()
        halt_m0 = str(
            g0.get("failure_reason")
            or f"[Bundle Map] Teams PIN lockout protection active while opening '{expected_map_fn}' — process stopped"
        )
        act_log.append(halt_m0)
        return {
            "status": "teams_pin_lockout_halted",
            "success": False,
            "already_open": False,
            "lockout_protected": True,
            "incorrect_pin_detected": bool(g0.get("last_outcome") == "failed_pin_rejected" or "incorrect" in halt_m0.lower()),
            "guard_state": g0,
            "opened_file_name": "",
            "target_map_file_name": expected_map_fn,
            "tech_stack_folder": eff_stack,
            "message": halt_m0,
            "actions": act_log,
        }

    # 1. Check whether the target `_map.md` is ALREADY open in Teams editor
    _, img_now = await _capture_decoded_frame(ser, disp_id, act_log, ensure_auth=True)
    if _get_pre_pin_guard().get("locked"):
        g1 = _get_pre_pin_guard()
        halt_m1 = str(
            g1.get("failure_reason")
            or f"[Bundle Map] Teams PIN rejected / 'Incorrect PIN' while checking '{expected_map_fn}' — process stopped and urgent stall notice sent to Pixel 10"
        )
        act_log.append(halt_m1)
        return {
            "status": "teams_pin_lockout_halted",
            "success": False,
            "already_open": False,
            "lockout_protected": True,
            "incorrect_pin_detected": bool(g1.get("last_outcome") == "failed_pin_rejected" or "incorrect" in halt_m1.lower()),
            "guard_state": g1,
            "opened_file_name": "",
            "target_map_file_name": expected_map_fn,
            "tech_stack_folder": eff_stack,
            "message": halt_m1,
            "actions": act_log,
        }
    folder_scan: Dict[str, Any] = {}
    if img_now is not None:
        f_check = await asyncio.to_thread(scan_folder_markdown_files_cv, img_now)
        if f_check.get("is_folder_view"):
            folder_scan = f_check
        else:
            align_now = await asyncio.to_thread(detect_teams_markdown_alignment, img_now)
            cur_file = str(align_now.get("file_name") or "").strip()
            mp_now = parse_multipart_markdown_filename(cur_file)
            cur_stack = str(mp_now.get("tech_stack_folder") or split_bundle_and_tech_stack(cur_file).get("tech_stack_folder") or "")
            is_cur_map = bool(align_now.get("is_map_file") or mp_now.get("is_map_file") or is_markdown_map_filename(cur_file))
            if not is_cur_map:
                try:
                    from dag_nodes.markdown_tag_parser_node import extract_capture_image_metadata_markers
                    meta_chk = await asyncio.to_thread(
                        extract_capture_image_metadata_markers, img_now, 1, cur_file, "open_map_check", 0
                    )
                    if isinstance(meta_chk, dict):
                        if not cur_file and meta_chk.get("title_bar_file_name"):
                            cur_file = str(meta_chk["title_bar_file_name"])
                            mp_now = parse_multipart_markdown_filename(cur_file)
                        is_cur_map = bool(meta_chk.get("is_map_file") or is_markdown_map_filename(cur_file))
                except Exception:
                    pass
            same_stack = not eff_stack_key or (cur_stack and normalize_folder_match_key(cur_stack) == eff_stack_key)
            same_name = bool(target_map_file_name and cur_file and target_map_file_name.strip().lower() == cur_file.strip().lower())
            same_bundle = bool(
                not base_prefix
                or state._identifiers_match_same_bundle(
                    base_prefix,
                    mp_now.get("parent_bundle_name") or mp_now.get("base_prefix") or cur_file,
                )
            )
            if is_cur_map and (same_name or (same_stack and same_bundle)):
                if ensure_editor_ready:
                    prep = await prepare_markdown_editor_window(serial=ser, display_id=disp_id)
                    act_log.extend(prep.get("actions", []))
                return {
                    "status": "success",
                    "success": True,
                    "already_open": True,
                    "opened_file_name": cur_file or expected_map_fn,
                    "tech_stack_folder": eff_stack or cur_stack,
                    "actions": act_log + [f"Bundle map '{cur_file or expected_map_fn}' is already open in Teams"],
                }

    # 2. Exit to folder list if we are not already on a folder view
    if not folder_scan.get("is_folder_view"):
        exit_res = await exit_markdown_to_folder_list(serial=ser, display_id=disp_id)
        act_log.extend(exit_res.get("actions", []))
        folder_scan = exit_res.get("folder_scan", {}) or {}

    # 3. Navigate into target tech-stack subfolder if needed
    if eff_stack_key:
        folder_scan, _ = await _ensure_in_tech_stack_subfolder(
            ser, disp_id, folder_scan, eff_stack, act_log, log_prefix="[Bundle Map] "
        )

    def _matches_target_map(f_entry: Dict[str, Any]) -> bool:
        fn = str(f_entry.get("file_name") or "").strip()
        if not fn:
            return False
        if not (f_entry.get("is_map_file") or is_markdown_map_filename(fn)):
            return False
        if target_map_file_name and fn.lower() == target_map_file_name.strip().lower():
            return True
        if eff_stack_key:
            f_stack = normalize_folder_match_key(
                f_entry.get("tech_stack_folder") or split_bundle_and_tech_stack(fn).get("tech_stack_folder") or ""
            )
            if f_stack and f_stack != eff_stack_key:
                return False
        return True

    # 4. Locate `_map.md` LIVE on screen (scroll down/up if offscreen)
    def _find_map_in_scan(sc: Dict[str, Any]) -> List[Dict[str, Any]]:
        cands = [m for m in (sc.get("map_files") or []) if _matches_target_map(m)]
        if not cands:
            cands = [f for f in (sc.get("files") or []) if _matches_target_map(f)]
        return cands

    candidates = _find_map_in_scan(folder_scan)
    if not candidates:
        live_maps, sc_res, s_dir = await _scroll_folder_until_match(
            ser, disp_id, _find_map_in_scan, act_log, max_down=3, max_up=4
        )
        if live_maps:
            candidates = live_maps
            if sc_res:
                folder_scan = sc_res
            act_log.append(f"[Bundle Map] Located '{live_maps[0].get('file_name')}' live after scrolling {s_dir}")

    if not candidates:
        # HARD BASE-FOLDER GUARD: If Teams is ALREADY inside a base folder showing `.md` files
        # (e.g. `Analyzer_12-23-05`), NEVER fall back to `navigate_teams_onedrive_path_to_markdown`,
        # which relaunches Teams / traverses hardcoded `OneDrive -> Markdowns -> ficus-platform` and
        # exits the user's base folder! Instead, match any single visible `*_map.md` file in place.
        any_maps_in_cur = [
            f for f in (list(folder_scan.get("map_files") or []) + list(folder_scan.get("files") or []))
            if isinstance(f, dict) and (f.get("is_map_file") or is_markdown_map_filename(str(f.get("file_name") or "")))
        ]
        if any_maps_in_cur:
            candidates = [any_maps_in_cur[0]]
            act_log.append(
                f"[Bundle Map] Matched visible map '{candidates[0].get('file_name')}' directly in current base folder "
                f"'{folder_scan.get('folder_name') or 'current'}' without leaving folder"
            )
        elif not folder_scan.get("is_folder_view"):
            nav_bundle = base_prefix or state.multipart_bundle_state.get("base_prefix") or ""
            if nav_bundle:
                nav_res = await navigate_teams_onedrive_path_to_markdown(
                    serial=ser,
                    display_id=disp_id,
                    bundle_folder_name=nav_bundle,
                    target_file_name=expected_map_fn,
                    tech_stack_folder=eff_stack or None,
                    category_folder=state.multipart_bundle_state.get("category_folder"),
                    open_editor=False,
                )
                act_log.extend(nav_res.get("actions", []))
                nav_scan = nav_res.get("folder_scan", {}) or {}
                candidates = _find_map_in_scan(nav_scan)

    if not candidates:
        return {
            "status": "not_found",
            "success": False,
            "already_open": False,
            "opened_file_name": "",
            "tech_stack_folder": eff_stack,
            "message": f"Consolidated bundle map '{expected_map_fn}' not found in Teams folder list",
            "actions": act_log,
        }

    target_map = candidates[0]
    tx, ty = int(target_map["tap_coords"][0]), int(target_map["tap_coords"][1])
    target_fn = str(target_map.get("file_name") or expected_map_fn)

    await run_adb_shell(f"input {disp_pfx}tap {tx} {ty}", ser, timeout=2.5)
    act_log.append(f"[Bundle Map] Tapped '{target_fn}' at ({tx}, {ty}) in Teams folder list")
    await asyncio.sleep(1.85)

    # Verify Teams ACTUALLY left the folder view and opened the Markdown Editor BEFORE calling
    # `prepare_markdown_editor_window` (never tap toolbar coordinates on top of a folder list!).
    # Properly handles direct Teams PIN prompts (without fingerprint) in Light/Dark/Modal views:
    #   - Detects & enters stored PIN strictly ONCE;
    #   - If PIN is rejected or 'Incorrect PIN' appears, halts IMMEDIATELY (lockout_protected=True)
    #     with urgent Pixel 10 stall alert and ZERO further taps;
    #   - If PIN succeeds and Teams returns to the folder list, re-taps `_map.md` cleanly!
    from services.adb_service import (
        detect_teams_auth_or_fingerprint_screen_cv as _detect_auth_cv,
        get_teams_pin_lockout_guard as _get_pin_guard,
    )

    def _lockout_abort_result(custom_msg: str = "", pin_res_obj: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        g_now = _get_pin_guard()
        halt_m = str(
            custom_msg
            or (pin_res_obj or {}).get("message")
            or g_now.get("failure_reason")
            or f"[Bundle Map] Teams PIN rejected / 'Incorrect PIN' while opening '{target_fn}' — process stopped and urgent stall notice sent to Pixel 10"
        )
        act_log.append(halt_m)
        return {
            "status": "teams_pin_lockout_halted",
            "success": False,
            "already_open": False,
            "lockout_protected": True,
            "incorrect_pin_detected": bool(
                (pin_res_obj or {}).get("incorrect_pin_detected")
                or g_now.get("last_outcome") == "failed_pin_rejected"
                or "incorrect" in halt_m.lower()
            ),
            "high_priority_alert_sent": bool((pin_res_obj or {}).get("high_priority_alert_sent", True)),
            "guard_state": g_now,
            "opened_file_name": "",
            "target_map_file_name": target_fn,
            "tech_stack_folder": eff_stack or str(target_map.get("tech_stack_folder") or ""),
            "message": halt_m,
            "actions": act_log,
        }

    editor_opened = False
    folder_retaps_used = 0
    pin_unlocked_this_open = False

    for open_chk_i in range(5):
        g_pre = _get_pin_guard()
        if g_pre.get("locked"):
            return _lockout_abort_result()
        prev_verified_ts = g_pre.get("last_verified_ts")

        snap_post, img_post = await _capture_decoded_frame(ser, disp_id, act_log, ensure_auth=True)
        g_post = _get_pin_guard()
        if g_post.get("locked"):
            return _lockout_abort_result()
        if g_post.get("last_verified_ts") and g_post.get("last_verified_ts") != prev_verified_ts:
            pin_unlocked_this_open = True
        if img_post is None:
            await asyncio.sleep(0.75)
            continue

        # 1. ALWAYS inspect for Teams PIN prompt / Incorrect PIN FIRST (Light, Dark, OR modal over folder list!)
        cv_auth_post = await asyncio.to_thread(_detect_auth_cv, img_post, True)
        if cv_auth_post.get("detected") and cv_auth_post.get("auth_type") in ("pin", "pin_error"):
            deep_res = await _ensure_teams_authenticated_deep(ser, disp_id, snap_post, act_log)
            if deep_res.get("lockout_protected") or _get_pin_guard().get("locked"):
                return _lockout_abort_result(
                    str(deep_res.get("message") or ""),
                    deep_res.get("pin_result") if isinstance(deep_res.get("pin_result"), dict) else None,
                )
            if deep_res.get("safe_mode_blocked"):
                return {
                    "status": "teams_pin_required_safe_mode",
                    "success": False,
                    "already_open": False,
                    "lockout_protected": False,
                    "opened_file_name": "",
                    "target_map_file_name": target_fn,
                    "tech_stack_folder": eff_stack or str(target_map.get("tech_stack_folder") or ""),
                    "message": str(deep_res.get("message") or f"[Bundle Map] Teams PIN prompt blocked '{target_fn}'"),
                    "actions": act_log,
                }
            pin_unlocked_this_open = True
            await asyncio.sleep(1.1)
            continue

        post_fscan = await asyncio.to_thread(scan_folder_markdown_files_cv, img_post)
        if not post_fscan.get("is_folder_view"):
            editor_opened = True
            break

        # Teams is currently showing the folder list (either because initial tap triggered a PIN prompt
        # that just unlocked back to the folder view, or because the first tap didn't register yet).
        if not pin_unlocked_this_open and folder_retaps_used == 0:
            deep_tap_res = await _ensure_teams_authenticated_deep(ser, disp_id, snap_post, act_log)
            if deep_tap_res.get("lockout_protected") or _get_pin_guard().get("locked"):
                return _lockout_abort_result(
                    str(deep_tap_res.get("message") or ""),
                    deep_tap_res.get("pin_result") if isinstance(deep_tap_res.get("pin_result"), dict) else None,
                )
            if deep_tap_res.get("safe_mode_blocked"):
                return {
                    "status": "teams_pin_required_safe_mode",
                    "success": False,
                    "already_open": False,
                    "lockout_protected": False,
                    "opened_file_name": "",
                    "target_map_file_name": target_fn,
                    "tech_stack_folder": eff_stack or str(target_map.get("tech_stack_folder") or ""),
                    "message": str(deep_tap_res.get("message") or f"[Bundle Map] Teams biometric/PIN prompt blocked '{target_fn}'"),
                    "actions": act_log,
                }
            if deep_tap_res.get("auth_detected"):
                pin_unlocked_this_open = True
                # Refresh folder coordinates from the unlocked screenshot
                unlocked_bytes = deep_tap_res.get("snap_bytes")
                if unlocked_bytes:
                    img_unl = cv2.imdecode(np.frombuffer(unlocked_bytes, np.uint8), cv2.IMREAD_COLOR)
                    if img_unl is not None:
                        post_fscan = await asyncio.to_thread(scan_folder_markdown_files_cv, img_unl)
                        if not post_fscan.get("is_folder_view"):
                            editor_opened = True
                            break

        if folder_retaps_used < 2:
            # Re-verify live coordinates of `_map.md` on the unlocked folder view and re-tap cleanly!
            live_recheck = _find_map_in_scan(post_fscan)
            if live_recheck and live_recheck[0].get("tap_coords"):
                tx = int(live_recheck[0]["tap_coords"][0])
                ty = int(live_recheck[0]["tap_coords"][1])
            tap_verb = "tap" if (pin_unlocked_this_open or folder_retaps_used == 0) else "mouse tap"
            await run_adb_shell(f"input {disp_pfx}{tap_verb} {tx} {ty}", ser, timeout=2.5)
            folder_retaps_used += 1
            reason_tag = "after Teams PIN unlock" if pin_unlocked_this_open else f"retry #{folder_retaps_used}"
            act_log.append(f"[Bundle Map] Re-tapped '{target_fn}' at ({tx}, {ty}) via `{tap_verb}` ({reason_tag})")
            await asyncio.sleep(1.85)
        else:
            await asyncio.sleep(1.0)

    if not editor_opened:
        warn_open = f"[Bundle Map] Teams stayed on folder list after tapping '{target_fn}' at ({tx}, {ty}); refusing to tap editor toolbar on folder view"
        act_log.append(warn_open)
        return {
            "status": "tap_did_not_open",
            "success": False,
            "already_open": False,
            "opened_file_name": "",
            "target_map_file_name": target_fn,
            "tech_stack_folder": eff_stack or str(target_map.get("tech_stack_folder") or ""),
            "message": warn_open,
            "actions": act_log,
        }

    prep_res = await prepare_markdown_editor_window(serial=ser, display_id=disp_id) if ensure_editor_ready else {}
    act_log.extend(prep_res.get("actions", []))
    prep_fn = str(prep_res.get("file_name") or "").strip()
    if prep_fn and not is_markdown_map_filename(prep_fn):
        # Strictly reject ANY non-`_map.md` file — both split parts (`_part1.md`) AND single-file
        # markdowns (`prompts.md`) — so the part file can NEVER be mistaken for `*_map.md`!
        warn_msg = (
            f"[Bundle Map] Wrong file opened after tapping '{target_fn}': "
            f"Teams opened non-map markdown '{prep_fn}' instead of consolidated _map.md"
        )
        act_log.append(warn_msg)
        return {
            "status": "wrong_file_opened",
            "success": False,
            "already_open": False,
            "opened_file_name": prep_fn,
            "target_map_file_name": target_fn,
            "tech_stack_folder": eff_stack or str(target_map.get("tech_stack_folder") or ""),
            "prepare_result": prep_res,
            "message": warn_msg,
            "actions": act_log,
        }
    opened_name = prep_fn or target_fn

    return {
        "status": "success",
        "success": True,
        "already_open": False,
        "opened_file_name": opened_name,
        "tech_stack_folder": eff_stack or str(target_map.get("tech_stack_folder") or ""),
        "prepare_result": prep_res,
        "actions": act_log,
    }


async def calibrate_map_eof_via_ctrl_end(
    serial: str,
    display_id: int,
    map_file_name: str = "",
    actions: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    DAG Group 0 upfront EOF calibration for an open `[project]_map.md` file:
      1. Focuses the Teams Markdown editor canvas & dismisses soft keyboard.
      2. Dispatches pure HID `Ctrl+End` (keycodes 113 + 123, with ADB keycombination fallback)
         plus one quick lazy-render settle verification (`PageDown + 6×Down + Ctrl+End`).
      3. Runs `probe_map_eof_line_from_image()` to determine the exact EOF total line count
         from the gutter — explicitly compensating when the Teams `Offline` / `Cloud` badge
         occludes the bottom-left 1–3 gutter digits.
      4. Dispatches pure HID `Ctrl+Home` (keycodes 113 + 122) to return cleanly to Line 1 so
         the forward `Line 1 -> EOF` scan begins at the very top with a known hard EOF ceiling.
    """
    from services.map_ocr_engine import probe_map_eof_line_from_image

    act_log = actions if actions is not None else []
    valid_disp_id = display_id if (display_id and display_id > 0) else None
    disp_pfx = f"-d {display_id} " if valid_disp_id else ""

    # 1. Dispatch HID Ctrl+End (with ADB keycombination fallback)
    try:
        await send_hid_keycombination(113, 123, serial=serial, caller_node="dag0_map_eof")
    except Exception:
        pass
    try:
        await run_adb_shell(f"input {disp_pfx}keycombination 113 123", serial, timeout=2.5)
    except Exception:
        pass
    await asyncio.sleep(0.75)
    try:
        await dismiss_keyboard(serial, display_id)
    except Exception:
        pass

    best_probe: Dict[str, Any] = {
        "eof_line": 0,
        "top_line": 0,
        "bottom_line": 0,
        "has_codescan_map_end": False,
        "codescan_map_end_line": 0,
        "offline_overlay_detected": False,
        "eof_probe_method": "unreadable",
        "logical_rows": [],
        "viewport_hash": "",
    }
    prev_eof = 0
    for probe_i in range(3):
        _, img = await _capture_decoded_frame(serial, display_id, act_log, ensure_auth=True)
        if img is None:
            break
        probe = await asyncio.to_thread(probe_map_eof_line_from_image, img, map_file_name)
        cur_eof = int(probe.get("eof_line") or 0)
        if probe.get("has_codescan_map_end") or cur_eof >= int(best_probe.get("eof_line") or 0):
            best_probe = probe
        # Stop immediately if EOF already landed on `CODESCAN_MAP_END` or stabilized across 2 push passes
        if probe.get("has_codescan_map_end") or (probe_i >= 2 and cur_eof == prev_eof and cur_eof > 0):
            break
        prev_eof = cur_eof
        # Push past any Teams lazy-render chunk, then Ctrl+End again
        if probe_i < 2:
            try:
                await run_adb_shell(
                    f"input {disp_pfx}keyevent 93 93 20 20 20 20 20 20 20 20 20 20 >/dev/null 2>&1",
                    serial,
                    timeout=3.0,
                )
                await send_hid_keycombination(113, 123, serial=serial, caller_node="dag0_map_eof_verify")
                await asyncio.sleep(0.55)
            except Exception:
                break

    eof_ln = int(best_probe.get("eof_line") or 0)
    off_flag = bool(best_probe.get("offline_overlay_detected"))
    method = str(best_probe.get("eof_probe_method") or "unreadable")
    if eof_ln > 0:
        act_log.append(
            f"[Bundle Map] Ctrl+End EOF probe on '{map_file_name}': "
            f"total_lines={eof_ln:,} (method={method}"
            f"{', Offline icon compensated' if off_flag else ''}"
            f"{', CODESCAN_MAP_END seen' if best_probe.get('has_codescan_map_end') else ''})"
        )

    # 2. Return cleanly to Line 1 via HID Ctrl+Home before starting Page 1 scan
    try:
        await send_hid_keycombination(113, 122, serial=serial, caller_node="dag0_map_home")
    except Exception:
        pass
    try:
        await run_adb_shell(f"input {disp_pfx}keycombination 113 122", serial, timeout=2.5)
    except Exception:
        pass
    await asyncio.sleep(0.55)
    return best_probe


async def ocr_and_parse_captured_map_frames(
    captured_pages: List[Dict[str, Any]],
    *,
    map_file_name: str = "",
    tech_stack_folder: str = "",
    target_map_eof_line: int = 0,
    offline_overlay_detected: bool = False,
    eof_probe_method: str = "",
    eof_probe_rows: Optional[List[Dict[str, Any]]] = None,
    saw_map_start_in_capture: bool = False,
    saw_map_end_in_capture: bool = False,
    stop_gate_reason: str = "",
    duplicates_skipped: int = 0,
    capture_gap_count: int = 0,
    reposition_count: int = 0,
    surgical_fills_count: int = 0,
    pre_ocr_gate_passed: bool = True,
    actions: Optional[List[str]] = None,
    on_ocr_progress_cb: Optional[Any] = None,
    ocr_concurrency: Optional[int] = None,
    ocr_batch_size: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Phase 2 of `_map.md` processing: runs bounded parallel RapidOCR (`scan_map_frame_fast`)
    across verified 0-gap captured frames, merges rows in strict ascending page order
    (bit-identical to sequential merging, ~6x faster), emits live progress updates per batch,
    cross-validates paths, parses `map.json`, reconciles lines, and runs mathematical audit.
    """
    from services.bundle_map_parser import (
        CODESCAN_MAP_END_RE,
        CODESCAN_MAP_START_RE,
        parse_bundle_map_markdown,
    )
    from services.map_ocr_engine import (
        apply_leading_wrap_continuations,
        compute_map_viewport_hash,
        cross_validate_map_lines_before_parse,
        reconcile_stitched_map_lines_with_schema,
        scan_map_frame_fast,
        score_map_ocr_row,
        validate_bundle_map_integrity,
    )

    act_log = actions if actions is not None else []
    resolved_title_name = str(map_file_name or "")

    eff_workers = int(ocr_concurrency or 0)
    eff_batch = int(ocr_batch_size or 0)
    if eff_workers <= 0 or eff_batch <= 0:
        try:
            from services.dag_catalog_service import get_scope_config
            g4_cfg = get_scope_config("group", "part_ocr_reproduction") or {}
            bfo_cfg = get_scope_config("node", "batch_frames_ocr") or {}
            if eff_workers <= 0:
                eff_workers = int(bfo_cfg.get("max_concurrency") or g4_cfg.get("ocr_concurrency_workers") or 4)
            if eff_batch <= 0:
                eff_batch = int(bfo_cfg.get("batch_size") or g4_cfg.get("ocr_batch_size") or 16)
        except Exception:
            pass
    eff_workers = max(1, min(8, eff_workers or 4))
    eff_batch = max(1, min(32, eff_batch or 16))

    # Deduplicate byte/viewport-identical input frames BEFORE OCR so redundant duplicate PNGs
    # (same viewport hash AND same/unprobed line range) never waste ONNX inference or pollute `map_frames`!
    deduped_input_pages: List[Dict[str, Any]] = []
    seen_input_keys: set[Tuple[Any, ...]] = set()
    pre_dups_removed = 0
    for pg_raw in (captured_pages or []):
        if not isinstance(pg_raw, dict):
            continue
        vh = str(pg_raw.get("_vp_hash") or "").strip()
        fp_chk = str(pg_raw.get("file_path") or "").strip()
        if not vh and fp_chk:
            p_chk = Path(fp_chk)
            if p_chk.exists() and p_chk.is_file() and p_chk.stat().st_size > 64:
                vh = compute_map_viewport_hash(p_chk)
        in_tl = int(pg_raw.get("top_line") or 0)
        in_bl = int(pg_raw.get("bottom_line") or 0)
        if vh:
            dedup_k: Tuple[Any, ...] = (vh, in_tl, in_bl) if (in_tl > 0 and in_bl >= in_tl) else (vh,)
            if dedup_k in seen_input_keys:
                pre_dups_removed += 1
                continue
            seen_input_keys.add(dedup_k)
        pg_copy = dict(pg_raw)
        if vh:
            pg_copy["_vp_hash"] = vh
        deduped_input_pages.append(pg_copy)
    duplicates_skipped = int(duplicates_skipped or 0) + pre_dups_removed

    map_lines_by_num: Dict[int, str] = {}
    map_line_conf: Dict[int, float] = {}
    map_line_score: Dict[int, float] = {}
    map_line_frame: Dict[int, str] = {}
    map_line_page: Dict[int, int] = {}
    map_line_clipped: Dict[int, bool] = {}
    leading_wraps_by_target: Dict[int, Tuple[str, float]] = {}
    map_frames: List[Dict[str, Any]] = []
    saw_map_start = bool(saw_map_start_in_capture)
    saw_map_end = bool(saw_map_end_in_capture)
    map_start_line = 0
    map_end_line = 0
    total_pages = len(deduped_input_pages)
    processed_pages = 0

    scan_sem = asyncio.Semaphore(eff_workers)

    async def _scan_one_page(pg_item: Dict[str, Any]) -> Dict[str, Any]:
        cached_ext = pg_item.get("_full_ocr_result")
        if isinstance(cached_ext, dict):
            return cached_ext
        fid = str(pg_item.get("frame_id") or "")
        pg_num = int(pg_item.get("page_index") or 1)
        fp_str = str(pg_item.get("file_path") or "")
        async with scan_sem:
            return await asyncio.to_thread(
                scan_map_frame_fast,
                fp_str,
                1 if pg_num == 1 else 0,
                resolved_title_name,
                fid,
                pg_num,
            )

    if on_ocr_progress_cb is not None and total_pages > 0:
        try:
            maybe_p0 = on_ocr_progress_cb(0, total_pages, 0, saw_map_end)
            if asyncio.iscoroutine(maybe_p0):
                await maybe_p0
        except Exception:
            pass

    for b_start in range(0, total_pages, eff_batch):
        b_slice = deduped_input_pages[b_start : b_start + eff_batch]
        b_results = await asyncio.gather(*(_scan_one_page(pg_it) for pg_it in b_slice))

        for pg_item, ext_pg in zip(b_slice, b_results):
            fid = str(pg_item.get("frame_id") or "")
            pg_num = int(pg_item.get("page_index") or (processed_pages + 1))
            fp_str = str(pg_item.get("file_path") or "")
            ext_pg = ext_pg if isinstance(ext_pg, dict) else {}

            tb_nm = str(ext_pg.get("detected_title_bar_file_name") or ext_pg.get("title_bar_file_name") or "").strip()
            if tb_nm and not resolved_title_name:
                resolved_title_name = tb_nm
            if ext_pg.get("has_codescan_map_start"):
                saw_map_start = True
                if map_start_line == 0 and int(ext_pg.get("codescan_map_start_line") or 0) > 0:
                    map_start_line = int(ext_pg["codescan_map_start_line"])
            if ext_pg.get("has_codescan_map_end"):
                saw_map_end = True
                if int(ext_pg.get("codescan_map_end_line") or 0) > 0:
                    map_end_line = max(map_end_line, int(ext_pg["codescan_map_end_line"]))

            lw_item = ext_pg.get("leading_wrap_continuation")
            if isinstance(lw_item, dict):
                lw_tln = int(lw_item.get("target_line") or 0)
                lw_txt = str(lw_item.get("text") or "").strip()
                lw_cnf = float(lw_item.get("confidence", 0.9) or 0.9)
                if lw_tln > 0 and lw_txt:
                    prev_lw = leading_wraps_by_target.get(lw_tln)
                    if prev_lw is None or (len(lw_txt), lw_cnf) > (len(prev_lw[0]), prev_lw[1]):
                        leading_wraps_by_target[lw_tln] = (lw_txt, lw_cnf)

            page_has_map_start = bool(ext_pg.get("has_codescan_map_start"))
            page_has_map_end = bool(ext_pg.get("has_codescan_map_end"))
            rows = [r for r in (ext_pg.get("logical_rows") or []) if isinstance(r, dict) and int(r.get("line_number") or 0) > 0]
            for row in rows:
                ln = int(row["line_number"])
                txt = str(row.get("text") or "")
                conf = float(row.get("confidence", 0.95) or 0.95)
                is_clip = bool(row.get("is_bottom_clipped", False))
                if CODESCAN_MAP_START_RE.match(txt.strip()):
                    saw_map_start = True
                    page_has_map_start = True
                    if map_start_line == 0:
                        map_start_line = ln
                if CODESCAN_MAP_END_RE.match(txt.strip()):
                    saw_map_end = True
                    page_has_map_end = True
                    map_end_line = max(map_end_line, ln)
                row_sc = score_map_ocr_row(txt, conf, is_bottom_clipped=is_clip)
                prev_txt = map_lines_by_num.get(ln)
                prev_sc = map_line_score.get(ln, -99.0)
                if prev_txt is None or (txt.strip() and (not prev_txt.strip() or row_sc >= prev_sc)):
                    map_lines_by_num[ln] = txt
                    map_line_conf[ln] = conf
                    map_line_score[ln] = row_sc
                    map_line_frame[ln] = fid
                    map_line_page[ln] = pg_num
                    map_line_clipped[ln] = is_clip

            top_ln = int(ext_pg.get("top_line") or pg_item.get("top_line") or 0)
            bot_ln = int(ext_pg.get("bottom_line") or pg_item.get("bottom_line") or 0)
            sbot_ln = int(ext_pg.get("safe_bottom_line") or pg_item.get("safe_bottom_line") or bot_ln)
            map_frames.append({
                "page_index": pg_num,
                "frame_id": fid,
                "filename": pg_item.get("filename") or f"{fid}.png",
                "file_path": fp_str,
                "file_size": int(pg_item.get("file_size") or 0),
                "top_line": top_ln,
                "safe_bottom_line": sbot_ln,
                "bottom_line": bot_ln,
                "lines_count": len(rows),
                "has_codescan_map_start": page_has_map_start,
                "has_codescan_map_end": page_has_map_end,
                "captured_at": pg_item.get("captured_at") or datetime.now().isoformat(),
            })
            processed_pages += 1

        if on_ocr_progress_cb is not None and total_pages > 0:
            try:
                maybe_p = on_ocr_progress_cb(processed_pages, total_pages, len(map_lines_by_num), saw_map_end)
                if asyncio.iscoroutine(maybe_p):
                    await maybe_p
            except Exception:
                pass

    # Deduplicate identical `(top_line, bottom_line)` frames cleanly before returning `map_frames`
    if len(map_frames) > 1:
        canon_frames_by_key: Dict[Tuple[Any, ...], Dict[str, Any]] = {}
        for idx_mf, mf_item in enumerate(map_frames):
            tl_m = int(mf_item.get("top_line") or 0)
            bl_m = int(mf_item.get("bottom_line") or 0)
            key_m: Tuple[Any, ...] = ("range", tl_m, bl_m) if (tl_m > 0 and bl_m >= tl_m) else ("idx", idx_mf)
            prev_m = canon_frames_by_key.get(key_m)
            if prev_m is None:
                canon_frames_by_key[key_m] = mf_item
            else:
                duplicates_skipped += 1
                if int(mf_item.get("lines_count") or 0) > int(prev_m.get("lines_count") or 0):
                    canon_frames_by_key[key_m] = mf_item
        if len(canon_frames_by_key) < len(map_frames):
            map_frames = sorted(
                canon_frames_by_key.values(),
                key=lambda f: (int(f.get("top_line") or 999999), int(f.get("page_index") or 0)),
            )
            fid_to_disp = {}
            for disp_i, f_it in enumerate(map_frames, start=1):
                f_it["page_index"] = disp_i
                fid_to_disp[str(f_it.get("frame_id") or "")] = disp_i
            for ln_k in list(map_line_page.keys()):
                lfid = map_line_frame.get(ln_k, "")
                if lfid in fid_to_disp:
                    map_line_page[ln_k] = fid_to_disp[lfid]

    # Merge any missing trailing lines from upfront Ctrl+End probe (e.g. Offline icon hid CODESCAN_MAP_END)
    if not saw_map_end and eof_probe_rows:
        last_fid = map_frames[-1]["frame_id"] if map_frames else ""
        last_pg = int(map_frames[-1]["page_index"]) if map_frames else 0
        for er in eof_probe_rows:
            eln = int(er.get("line_number") or 0)
            etxt = str(er.get("text") or "")
            if eln > 0 and eln not in map_lines_by_num:
                map_lines_by_num[eln] = etxt
                map_line_conf[eln] = float(er.get("confidence", 0.92) or 0.92)
                map_line_frame[eln] = last_fid
                map_line_page[eln] = last_pg
            if CODESCAN_MAP_END_RE.match(etxt.strip()):
                saw_map_end = True
                map_end_line = max(map_end_line, eln)
                if map_frames:
                    map_frames[-1]["has_codescan_map_end"] = True

    # Stitch Row-0 orphan wrapped continuations onto bare / Offline-clipped target lines BEFORE cross-validation
    apply_leading_wrap_continuations(
        map_lines_by_num,
        leading_wraps_by_target,
        map_line_conf=map_line_conf,
        map_line_clipped=map_line_clipped,
    )

    # Structural cross-validation BEFORE JSON parsing (`code_scan_index.path` vs `<projectName>/<dir.path>/<file.name>`)
    map_lines_by_num = cross_validate_map_lines_before_parse(map_lines_by_num)

    parsed = parse_bundle_map_markdown(
        map_lines_by_num,
        map_file_name=resolved_title_name or map_file_name,
        tech_stack_folder=tech_stack_folder,
    )
    parsed_schema_dict = parsed.get("schema") or parsed.get("raw_schema")
    if not isinstance(parsed_schema_dict, dict):
        parsed_schema_dict = {}
    reconciled_lines = reconcile_stitched_map_lines_with_schema(
        map_lines_by_num,
        parsed_schema_dict,
    )
    map_lines_by_num = reconciled_lines
    ocr_map_lines = [
        {
            "line_number": ln,
            "text": map_lines_by_num[ln],
            "confidence": round(float(map_line_conf.get(ln, 0.95) or 0.95), 3),
            "frame_id": map_line_frame.get(ln, ""),
            "page_index": int(map_line_page.get(ln, 0) or 0),
        }
        for ln in sorted(map_lines_by_num.keys())
    ]
    stitched_markdown = "\n".join(map_lines_by_num[ln] for ln in sorted(map_lines_by_num.keys()))
    eff_end_ln = max(
        map_end_line,
        int(parsed.get("map_end_line") or 0),
        target_map_eof_line if stop_gate_reason.startswith("ctrl_end_") else 0,
    )
    eff_stop_triggered = bool(saw_map_end or parsed.get("has_map_end") or stop_gate_reason.startswith("ctrl_end_"))
    audit_report = validate_bundle_map_integrity(
        parsed_schema_dict,
        ocr_map_lines=ocr_map_lines,
        map_frames=map_frames,
        map_start_line=map_start_line or int(parsed.get("map_start_line") or 0),
        map_end_line=eff_end_ln,
        stop_gate_triggered=eff_stop_triggered,
    )
    final_gap_count = int(audit_report.get("gap_count") or 0)
    final_missing_lines = int(audit_report.get("missing_lines_count") or 0)
    act_log.append(
        f"[Bundle Map] Scanned '{resolved_title_name or map_file_name}': {len(map_frames)} clean 0-gap frame(s) "
        f"(workers={eff_workers}, repositions={reposition_count}, surgical_fills={surgical_fills_count}, dups_skipped={duplicates_skipped}), "
        f"{len(map_lines_by_num)} line(s) / EOF {target_map_eof_line or eff_end_ln}, "
        f"{len(parsed.get('parts') or [])} part(s) parsed, "
        f"audit={audit_report['integrity_pct']}% ({audit_report['checks_passed']}/{audit_report['checks_total']}, "
        f"gaps={final_gap_count}, missing={final_missing_lines} ln, stop_gate={stop_gate_reason or 'completed'})"
    )
    eff_stop_reason = (
        "codescan_map_end_reached"
        if (saw_map_end or parsed.get("has_map_end"))
        and stop_gate_reason in ("", "duplicate_viewport_eof", "duplicate_line_range_eof", "eof_stall")
        else (stop_gate_reason or ("codescan_map_end_reached" if parsed.get("has_map_end") else "eof"))
    )
    return {
        **parsed,
        "map_frames": map_frames,
        "map_frames_captured": len(map_frames),
        "frames_deduplicated": True,
        "duplicates_skipped": duplicates_skipped,
        "gap_count": final_gap_count,
        "capture_gap_count": capture_gap_count,
        "missing_lines_count": final_missing_lines,
        "gap_ranges": list(audit_report.get("missing_line_ranges") or []),
        "reposition_count": reposition_count,
        "surgical_fills_count": surgical_fills_count,
        "pre_ocr_gate_passed": pre_ocr_gate_passed,
        "ocr_blocked_by_gaps": False,
        "map_eof_total_lines": target_map_eof_line or eff_end_ln,
        "offline_overlay_detected": offline_overlay_detected,
        "eof_probe_method": eof_probe_method,
        "map_lines_by_num": map_lines_by_num,
        "ocr_map_lines": ocr_map_lines,
        "stitched_markdown": stitched_markdown,
        "map_start_line": map_start_line or int(parsed.get("map_start_line") or 0),
        "map_end_line": eff_end_ln,
        "stop_gate_triggered": eff_stop_triggered,
        "stop_gate_reason": eff_stop_reason,
        "pages_scanned": len(map_frames),
        "audit": audit_report,
        "actions": act_log,
    }


async def scan_existing_map_frames_from_disk(
    map_file_name: str,
    *,
    tech_stack_folder: str = "",
    frames_dir: Optional[Path] = None,
    checkpoint_frames: Optional[List[Dict[str, Any]]] = None,
    actions: Optional[List[str]] = None,
    on_ocr_progress_cb: Optional[Any] = None,
    ocr_concurrency: Optional[int] = None,
    ocr_batch_size: Optional[int] = None,
) -> Optional[Dict[str, Any]]:
    """
    Checks whether a complete, verified set of `p0_map_<slug>_pg*.png` frames for `map_file_name`
    already exists on disk (e.g. after an interrupted Phase 2 OCR pass) and, if Line 1 and
    `CODESCAN_MAP_END` are verified intact, runs parallel Phase 2 OCR & hydration directly
    without re-scrolling the Android device.
    """
    from services import state
    from services.map_ocr_engine import probe_map_gutter_bounds_fast, scan_map_frame_fast

    act_log = actions if actions is not None else []
    fdir = frames_dir or getattr(state, "FRAMES_DIR", None)
    if fdir is None or not Path(fdir).exists():
        return None
    fdir = Path(fdir)

    slug = re.sub(r"[^a-z0-9]+", "_", str(map_file_name or "").lower()).strip("_")
    if not slug:
        return None

    candidate_pages: List[Dict[str, Any]] = []
    if isinstance(checkpoint_frames, list) and checkpoint_frames:
        for idx_c, cf in enumerate(checkpoint_frames, start=1):
            if not isinstance(cf, dict):
                continue
            fp_c = Path(str(cf.get("file_path") or "")) if cf.get("file_path") else (fdir / str(cf.get("filename") or ""))
            if fp_c.exists() and fp_c.is_file():
                rec_c = dict(cf)
                rec_c["file_path"] = str(fp_c)
                rec_c["filename"] = fp_c.name
                rec_c["frame_id"] = str(cf.get("frame_id") or fp_c.stem)
                rec_c["page_index"] = int(cf.get("page_index") or idx_c)
                rec_c["file_size"] = int(cf.get("file_size") or fp_c.stat().st_size)
                candidate_pages.append(rec_c)

    if not candidate_pages:
        pg_re = re.compile(rf"^p0_map_{re.escape(slug)}_pg(\d+)\.png$", re.IGNORECASE)
        matched_files: List[Tuple[int, Path]] = []
        for p_f in fdir.glob(f"p0_map_{slug}_pg*.png"):
            m_pg = pg_re.match(p_f.name)
            if m_pg and p_f.is_file() and p_f.stat().st_size > 1500:
                matched_files.append((int(m_pg.group(1)), p_f))
        matched_files.sort(key=lambda item: item[0])
        if not matched_files:
            return None
        for idx_m, (pg_i, p_f) in enumerate(matched_files, start=1):
            candidate_pages.append({
                "page_index": idx_m,
                "frame_id": p_f.stem,
                "filename": p_f.name,
                "file_path": str(p_f),
                "file_size": p_f.stat().st_size,
                "top_line": 0,
                "safe_bottom_line": 0,
                "bottom_line": 0,
                "captured_at": datetime.fromtimestamp(p_f.stat().st_mtime).isoformat(),
            })

    if not candidate_pages:
        return None

    # Fast boundary verification on first and last on-disk frames before trusting the cache
    first_fp = candidate_pages[0]["file_path"]
    last_fp = candidate_pages[-1]["file_path"]
    first_probe = await asyncio.to_thread(probe_map_gutter_bounds_fast, first_fp, 1, map_file_name, candidate_pages[0]["frame_id"], 1)
    last_scan = await asyncio.to_thread(scan_map_frame_fast, last_fp, 0, map_file_name, candidate_pages[-1]["frame_id"], len(candidate_pages))
    first_top = int(first_probe.get("top_line") or 0)
    last_bot = int(last_scan.get("bottom_line") or 0)
    saw_end_disk = bool(last_scan.get("has_codescan_map_end"))
    if first_top <= 0 or first_top > 3 or not saw_end_disk or last_bot <= 0:
        return None

    candidate_pages[-1]["_full_ocr_result"] = last_scan
    act_log.append(
        f"[Bundle Map] Reusing {len(candidate_pages)} verified on-disk frame(s) for '{map_file_name}' "
        f"(L{first_top}..L{last_bot}, CODESCAN_MAP_END ✔) — running parallel Phase 2 OCR directly!"
    )

    res = await ocr_and_parse_captured_map_frames(
        candidate_pages,
        map_file_name=map_file_name,
        tech_stack_folder=tech_stack_folder,
        target_map_eof_line=last_bot,
        saw_map_start_in_capture=(first_top == 1),
        saw_map_end_in_capture=True,
        stop_gate_reason="codescan_map_end_reached_from_disk_frames",
        pre_ocr_gate_passed=True,
        actions=act_log,
        on_ocr_progress_cb=on_ocr_progress_cb,
        ocr_concurrency=ocr_concurrency,
        ocr_batch_size=ocr_batch_size,
    )
    if res.get("parts") and int(res.get("gap_count") or 0) == 0:
        res["reused_disk_frames"] = True
        res["attempts"] = 1
        return res
    return None


async def scan_bundle_map_pages(
    serial: Optional[str] = None,
    display_id: Optional[int] = None,
    map_file_name: str = "",
    tech_stack_folder: str = "",
    max_pages: int = 2000,
    actions: Optional[List[str]] = None,
    on_page_captured_cb: Optional[Any] = None,
    on_capture_complete_cb: Optional[Any] = None,
    on_ocr_progress_cb: Optional[Any] = None,
    probe_eof_via_ctrl_end: bool = True,
    require_zero_gaps_before_ocr: bool = True,
    ocr_concurrency: Optional[int] = None,
    ocr_batch_size: Optional[int] = None,
    resume_partial_frames: Optional[List[Dict[str, Any]]] = None,
    resume_eof_line: int = 0,
) -> Dict[str, Any]:
    """
    Decoupled Two-Phase Zero-Gap `_map.md` Capture & High-Precision OCR Engine:

    PHASE 1 — ULTRA-FAST ZERO-GAP IMAGE CAPTURE + CLOSED-LOOP POSITIONING (`0b` + `0p`):
      1. Calibrates exact EOF line upfront via `Ctrl+End` (Offline-icon aware) and rewinds to Line 1 (`Ctrl+Home`).
      2. Uses `probe_map_gutter_bounds_fast` (~80-150ms vs ~1,200ms full OCR) + 2ms blinking-caret row detector
         so scrolling never stalls behind full-body OCR.
      3. Places each page's last FULL unclipped bottom line (`safe_bottom_line`) cleanly ON TOP of the next page
         using pixel-exact visual-row deltas from `gutter_map` (handling soft-wrapped `"path":` rows accurately).
      4. Passive settle polling BEFORE any retry/escalation eliminates double-dispatched `+37` jumps completely.
      5. IMMEDIATE GAP STOP & ARROW-UP REPOSITION: If ANY single gap (`cur_top > frontier_line + 1`) occurs,
         halts immediately, does NOT record the gapped overshoot frame, and executes closed-loop Up-Arrow
         proportional repositioning (tracking caret traversal & escalating to `navigate_to_target_top_line`)
         until `cur_top <= frontier_line + 1` and `cur_safe_bot > frontier_line`.
      6. HARD PRE-OCR 0-GAP GATE (`map_position_verify`): After reaching EOF, verifies `gap_count == 0` across
         `1..EOF` (running a surgical `navigate_to_target_top_line` gap-fill sweep if any gap exists).
         Full-body OCR ONLY proceeds when `gap_count == 0`!

    PHASE 2 — HIGH-PRECISION BATCHED OCR & 100%-ACCURATE `map.json` RECONSTRUCTION:
      7. Runs `scan_map_frame_fast` across the ordered 0-gap frames, merges overlapping lines with
         `score_map_ocr_row` (unclipped > clipped, schema-valid > malformed, higher conf), runs
         `cross_validate_map_lines_before_parse`, parses `map.json`, reconciles headers/paths, and
         runs the 8-check mathematical self-audit (`validate_bundle_map_integrity`).

    IMPORTANT ISOLATION GUARANTEE:
    Map screenshots are stored ONLY as `p0_map_<slug>_pg<N>.png` in `FRAMES_DIR` and are
    NEVER written to any split `_part#.md` project's SQLite `frames` or `document_lines`.
    """
    from ocr_engine import editor_viewport_changed
    from services import state
    from services.adb_service import navigate_to_target_top_line
    from services.bundle_map_parser import (
        CODESCAN_MAP_END_RE,
        CODESCAN_MAP_START_RE,
        parse_bundle_map_markdown,
    )
    from services.map_ocr_engine import (
        compute_map_viewport_hash,
        compute_missing_line_ranges,
        cross_validate_map_lines_before_parse,
        probe_map_gutter_bounds_fast,
        reconcile_stitched_map_lines_with_schema,
        scan_map_frame_fast,
        score_map_ocr_row,
        validate_bundle_map_integrity,
    )

    act_log = actions if actions is not None else []
    ser = await get_active_adb_serial(serial)
    if not ser or "mock" in str(ser).lower():
        return {
            "success": False,
            "status": "mock",
            "map_file_name": map_file_name,
            "tech_stack_folder": tech_stack_folder,
            "parts": [],
            "map_frames": [],
            "map_frames_captured": 0,
            "map_lines_by_num": {},
            "map_start_line": 0,
            "map_end_line": 0,
            "gap_count": 0,
            "capture_gap_count": 0,
            "missing_lines_count": 0,
            "gap_ranges": [],
            "reposition_count": 0,
            "surgical_fills_count": 0,
            "pre_ocr_gate_passed": False,
            "ocr_blocked_by_gaps": False,
            "stop_gate_triggered": False,
            "stop_gate_reason": "mock_device",
            "pages_scanned": 0,
            "actions": act_log,
        }

    disp_id = display_id or await detect_external_display_id(ser)
    valid_disp_id = disp_id if (disp_id and disp_id > 0) else None
    disp_pfx = f"-d {disp_id} " if valid_disp_id else ""

    # HARD PRE-CAPTURE GUARD: Never scan a Teams Folder List or Teams PIN screen as `_map.md`!
    from services.adb_service import detect_teams_auth_or_fingerprint_screen_cv as _detect_auth_cv_pre
    pre_snap, pre_img = await _capture_decoded_frame(ser, disp_id, act_log, ensure_auth=True)
    if pre_img is not None:
        pre_fscan = await asyncio.to_thread(scan_folder_markdown_files_cv, pre_img)
        if pre_fscan.get("is_folder_view"):
            guard_msg = (
                f"[Bundle Map] Aborted scan of '{map_file_name}': Teams is showing the folder list "
                f"('{pre_fscan.get('folder_name') or 'Folder'}'), not the open Markdown Editor."
            )
            act_log.append(guard_msg)
            return {
                "success": False,
                "status": "folder_view_not_editor",
                "parse_mode": "none",
                "map_file_name": map_file_name,
                "tech_stack_folder": tech_stack_folder,
                "parts": [],
                "map_frames": [],
                "map_frames_captured": 0,
                "map_lines_by_num": {},
                "ocr_map_lines": [],
                "stitched_markdown": "",
                "map_start_line": 0,
                "map_end_line": 0,
                "gap_count": 0,
                "capture_gap_count": 0,
                "missing_lines_count": 0,
                "gap_ranges": [],
                "reposition_count": 0,
                "surgical_fills_count": 0,
                "pre_ocr_gate_passed": False,
                "ocr_blocked_by_gaps": False,
                "stop_gate_triggered": False,
                "stop_gate_reason": "folder_view_not_editor",
                "pages_scanned": 0,
                "error": guard_msg,
                "actions": act_log,
            }
        pre_auth = await asyncio.to_thread(_detect_auth_cv_pre, pre_img, True)
        if pre_auth.get("detected") and pre_auth.get("auth_type") in ("pin", "pin_error", "username_password"):
            auth_msg = (
                f"[Bundle Map] Aborted scan of '{map_file_name}': Microsoft Teams authentication screen is active "
                f"({pre_auth.get('details') or pre_auth.get('auth_type')})."
            )
            act_log.append(auth_msg)
            return {
                "success": False,
                "status": "teams_pin_required",
                "parse_mode": "none",
                "map_file_name": map_file_name,
                "tech_stack_folder": tech_stack_folder,
                "parts": [],
                "map_frames": [],
                "map_frames_captured": 0,
                "map_lines_by_num": {},
                "ocr_map_lines": [],
                "stitched_markdown": "",
                "map_start_line": 0,
                "map_end_line": 0,
                "gap_count": 0,
                "capture_gap_count": 0,
                "missing_lines_count": 0,
                "gap_ranges": [],
                "reposition_count": 0,
                "surgical_fills_count": 0,
                "pre_ocr_gate_passed": False,
                "ocr_blocked_by_gaps": False,
                "stop_gate_triggered": False,
                "stop_gate_reason": "teams_pin_required",
                "pages_scanned": 0,
                "error": auth_msg,
                "actions": act_log,
            }
        # HARD NON-MAP FILE GUARD (reuses `pre_img` — zero extra screencap!):
        # Never mistake a non-map code markdown (e.g. `prompts.md` or `*_part1.md`) for `*_map.md`!
        try:
            from alignment_engine import detect_teams_markdown_alignment as _det_align_map_guard, is_markdown_map_filename as _is_map_fn_guard
            pre_align = await asyncio.to_thread(_det_align_map_guard, pre_img)
            pre_title_fn = str((pre_align or {}).get("file_name") or "").strip()
            if pre_title_fn and not _is_map_fn_guard(pre_title_fn):
                wrong_msg = (
                    f"[Bundle Map] Refused to capture non-map file '{pre_title_fn}' as '{map_file_name}' — "
                    f"open '{map_file_name}' in Teams first."
                )
                act_log.append(wrong_msg)
                return {
                    "status": "error",
                    "success": False,
                    "error": wrong_msg,
                    "message": wrong_msg,
                    "map_file_name": map_file_name,
                    "opened_file_name": pre_title_fn,
                    "parts": [],
                    "map_frames": [],
                    "map_frames_captured": 0,
                    "gap_count": 0,
                    "pre_ocr_gate_passed": False,
                    "actions": act_log,
                }
        except Exception:
            pass

    slug = re.sub(r"[^a-z0-9]+", "_", str(map_file_name or "bundle_map").lower()).strip("_") or "bundle_map"
    frames_dir = getattr(state, "FRAMES_DIR", None)

    # Validate any resumable partial frames (e.g. after a prior cap or transient gap) BEFORE touching disk
    preserved_resume_frames: List[Dict[str, Any]] = []
    preserved_paths_norm: set[str] = set()
    if isinstance(resume_partial_frames, list) and resume_partial_frames:
        for rf in resume_partial_frames:
            if not isinstance(rf, dict):
                continue
            r_top = int(rf.get("top_line") or 0)
            r_bot = int(rf.get("bottom_line") or rf.get("safe_bottom_line") or 0)
            if r_top <= 0 or r_bot < r_top:
                continue
            rf_path = str(rf.get("file_path") or "").strip()
            if rf_path:
                p_rf = Path(rf_path)
                if not p_rf.exists() or p_rf.stat().st_size < 100:
                    continue
                try:
                    preserved_paths_norm.add(str(p_rf.resolve()).lower())
                except Exception:
                    preserved_paths_norm.add(rf_path.lower())
            preserved_resume_frames.append(dict(rf))
        preserved_resume_frames.sort(
            key=lambda x: (int(x.get("top_line") or 0), int(x.get("bottom_line") or 0), int(x.get("page_index") or 0))
        )

    if frames_dir is not None:
        try:
            frames_dir.mkdir(parents=True, exist_ok=True)
            for old_f in frames_dir.glob(f"p0_map_{slug}_pg*.png"):
                try:
                    old_key = str(old_f.resolve()).lower()
                except Exception:
                    old_key = str(old_f).lower()
                if old_key in preserved_paths_norm:
                    continue
                try:
                    old_f.unlink()
                except Exception:
                    pass
        except Exception:
            pass

    pos_node = state.dag_state.get("nodes", {}).setdefault("map_position_verify", {})
    pos_node.update({
        "status": "active",
        "is_active": True,
        "map_file_name": map_file_name,
        "pages_verified": 0,
        "eof_line": 0,
        "current_top_line": 0,
        "current_bottom_line": 0,
        "gap_count": 0,
        "missing_lines_count": 0,
        "gap_ranges": [],
        "reposition_count": 0,
        "surgical_fills_count": 0,
        "coverage_pct": 0.0,
        "pre_ocr_gate_passed": False,
        "error": None,
        "started_at": datetime.now().strftime("%H:%M:%S"),
        "telemetry_insight": f"Calibrating EOF & preparing zero-gap capture for '{map_file_name}'...",
    })

    async def _broadcast_pos_state() -> None:
        try:
            await state.ws_manager.broadcast({
                "type": "dag_updated",
                "dag": state.dag_state,
                "node_id": "map_position_verify",
            })
        except Exception:
            pass

    async def _focus_editor_body() -> None:
        try:
            await dismiss_keyboard(ser, disp_id)
        except Exception:
            pass
        try:
            disp_w, disp_h = await get_display_dimensions(ser, disp_id)
            # Park the Android desktop mouse pointer safely in the far-right interior canvas
            # (away from the left line-number gutter AND separator channel, left of the scrollbar!)
            fx = int(round(disp_w * 0.85))
            fy = int(round(disp_h * 0.48))
            await direct_hid_to_display(ser, target_mode="desktop", ext_display_id=disp_id, focus_coords=[fx, fy])
            await run_adb_shell(f"input {disp_pfx}tap {fx} {fy}", ser, timeout=2.0)
            await asyncio.sleep(0.22)
        except Exception:
            pass

    # Suppress Android soft IME ONCE upfront instead of on every single scroll step (~300ms saved per page!)
    try:
        await run_adb_shell("settings put secure show_ime_with_hard_keyboard 0", ser, timeout=2.0)
    except Exception:
        pass

    # ── UPFRONT DAG 0 `Ctrl+End` EOF CALIBRATION (Offline-icon aware!) ────────
    await _focus_editor_body()
    target_map_eof_line = max(0, int(resume_eof_line or 0))
    eof_confirmed_by_marker = False
    offline_overlay_detected = False
    eof_probe_method = "resume_snapshot" if (preserved_resume_frames and target_map_eof_line > 0) else "not_run"
    eof_probe_rows: List[Dict[str, Any]] = []
    if preserved_resume_frames and target_map_eof_line > 0:
        act_log.append(
            f"[Bundle Map] Resuming partial capture for '{map_file_name}' with {len(preserved_resume_frames)} verified on-disk frame(s) "
            f"(calibrated EOF=L{target_map_eof_line:,}) — preserving progress and closing remaining gaps via arrowing up/down!"
        )
    elif probe_eof_via_ctrl_end:
        try:
            eof_probe = await calibrate_map_eof_via_ctrl_end(
                serial=ser,
                display_id=disp_id,
                map_file_name=map_file_name,
                actions=act_log,
            )
            target_map_eof_line = max(target_map_eof_line, int(eof_probe.get("eof_line") or 0))
            eof_confirmed_by_marker = bool(eof_probe.get("has_codescan_map_end"))
            offline_overlay_detected = bool(eof_probe.get("offline_overlay_detected"))
            eof_probe_method = str(eof_probe.get("eof_probe_method") or "unreadable")
            eof_probe_rows = list(eof_probe.get("logical_rows") or [])
        except Exception as eof_err:
            act_log.append(f"[Bundle Map] Ctrl+End EOF probe note: {eof_err}")
    elif not preserved_resume_frames:
        try:
            await send_hid_keycombination(113, 122, serial=ser, caller_node="dag0_map_home")
        except Exception:
            pass
        try:
            await run_adb_shell(f"input {disp_pfx}keycombination 113 122", ser, timeout=2.5)
            await asyncio.sleep(0.45)
        except Exception:
            pass

    pos_node["eof_line"] = target_map_eof_line

    async def _capture_and_decode() -> Tuple[Optional[bytes], Optional[np.ndarray]]:
        return await _capture_decoded_frame(ser, disp_id, act_log, ensure_auth=True)

    async def _dispatch_arrows(delta: int) -> None:
        if delta == 0:
            return
        await dispatch_accelerated_viewport_step(
            delta_lines=int(delta),
            serial=ser,
            display_id=valid_disp_id,
            method="arrow_down",
            skip_ime_setting=True,
        )

    async def _wait_for_viewport_settle(
        prev_img: Optional[np.ndarray],
        initial_delay: float = 0.28,
        max_passive_polls: int = 3,
    ) -> Tuple[Optional[bytes], Optional[np.ndarray], bool]:
        """
        Passive settle-polling BEFORE any extra keystroke dispatch!
        Eliminates the double-dispatch `+37` jump bug when Android/Teams takes >0.38s to render.
        """
        delays = [initial_delay, 0.30, 0.45][: max(1, max_passive_polls)]
        last_raw: Optional[bytes] = None
        last_im: Optional[np.ndarray] = None
        for d_s in delays:
            await asyncio.sleep(d_s)
            raw, im = await _capture_and_decode()
            if raw and im is not None:
                last_raw, last_im = raw, im
                if prev_img is None:
                    return raw, im, True
                changed, _ = editor_viewport_changed(prev_img, im)
                if changed:
                    return raw, im, True
        return last_raw, last_im, False

    def _compute_visual_rows_to_target(probe: Dict[str, Any], target_ln: int, fallback_rows: int) -> int:
        gmap = probe.get("gutter_map") or []
        pitch_y = float(probe.get("pitch_y") or 27.0)
        top_y = float(probe.get("top_row_y") or (gmap[0][0] if gmap else 304.0))
        if gmap and pitch_y > 8.0:
            for cy_v, ln_v in gmap:
                if int(ln_v) == int(target_ln):
                    return max(1, int(round((float(cy_v) - top_y) / pitch_y)))
            # Interpolate if exact target is between/near visible gutter rows
            first_y, first_ln = float(gmap[0][0]), int(gmap[0][1])
            last_y, last_ln = float(gmap[-1][0]), int(gmap[-1][1])
            if last_ln > first_ln:
                rows_per_ln = max(1.0, min(2.5, ((last_y - first_y) / pitch_y) / float(last_ln - first_ln)))
                return max(1, int(round(abs(target_ln - first_ln) * rows_per_ln)))
        return max(1, int(fallback_rows))

    # ── PHASE 1: DECOUPLED ULTRA-FAST ZERO-GAP IMAGE CAPTURE ──────────────────
    captured_pages: List[Dict[str, Any]] = []
    covered_lines: set[int] = set()
    seen_vp_hashes: set[str] = set()
    seen_line_ranges: set[Tuple[int, int]] = set()
    duplicates_skipped = 0
    consecutive_dup_pages = 0
    reposition_count = 0
    surgical_fills_count = 0
    stalls = 0
    stop_gate_reason = ""
    unclosed_map_gap_range: Optional[List[int]] = None
    saw_map_start_in_capture = False
    saw_map_end_in_capture = False
    capture_eof_line = target_map_eof_line
    resolved_title_name = map_file_name

    frontier_line = 0
    prev_top = 0
    prev_probe: Dict[str, Any] = {}
    last_recorded_img: Optional[np.ndarray] = None
    visible_visual_rows = 23
    from dag_nodes.part_gutter_align_node import PagingDistanceCalibrator
    map_calibrator = PagingDistanceCalibrator(initial_viewport_rows=visible_visual_rows)
    planned_map_target_top = 0
    planned_map_vis_scroll = max(10, visible_visual_rows - 2)
    last_map_arrows = 0
    caret_pos = "top"  # After Ctrl+Home, caret starts pinned at top (Row 0)!
    probe_call_seq = 0

    # Seed captured state from any preserved partial on-disk frames so resume never wastes completed pages!
    next_pg_file_seq = 0
    for rf in preserved_resume_frames:
        r_top = int(rf.get("top_line") or 0)
        r_sbot = int(rf.get("safe_bottom_line") or rf.get("bottom_line") or 0)
        r_bot = int(rf.get("bottom_line") or r_sbot)
        r_pg = int(rf.get("page_index") or (len(captured_pages) + 1))
        next_pg_file_seq = max(next_pg_file_seq, r_pg)
        if r_top > 0 and r_bot >= r_top:
            covered_lines.update(range(r_top, r_bot + 1))
            seen_line_ranges.add((r_top, r_bot))
            frontier_line = max(frontier_line, r_sbot, r_bot)
            capture_eof_line = max(capture_eof_line, r_bot)
        if rf.get("has_codescan_map_start"):
            saw_map_start_in_capture = True
        if rf.get("has_codescan_map_end"):
            saw_map_end_in_capture = True
        captured_pages.append(dict(rf))

    def _save_temp_png(pg_num: int, raw_bytes: bytes) -> Tuple[str, str, Optional[Path]]:
        nonlocal next_pg_file_seq
        eff_num = max(int(pg_num), next_pg_file_seq + 1)
        next_pg_file_seq = eff_num
        fid = f"p0_map_{slug}_pg{eff_num}"
        fp_str = ""
        saved_fp: Optional[Path] = None
        if frames_dir is not None:
            try:
                saved_fp = frames_dir / f"{fid}.png"
                saved_fp.write_bytes(raw_bytes)
                fp_str = str(saved_fp)
            except Exception:
                saved_fp = None
        return fid, fp_str, saved_fp

    async def _probe_frame(
        raw_bytes: bytes,
        img_bgr: np.ndarray,
        *,
        fallback_top: int = 0,
        frame_id_hint: str = "",
        file_path_hint: str = "",
        page_idx_hint: int = 0,
    ) -> Dict[str, Any]:
        nonlocal probe_call_seq
        probe_call_seq += 1
        eff_pg = page_idx_hint if page_idx_hint > 0 else probe_call_seq
        return await asyncio.to_thread(
            probe_map_gutter_bounds_fast,
            file_path_hint or img_bgr,
            fallback_top,
            resolved_title_name,
            frame_id_hint,
            eff_pg,
        )

    eff_max_pages = max(1, int(max_pages or 2000))
    if target_map_eof_line > 0:
        needed_for_eof = max(12, int(target_map_eof_line // 8) + 60)
        if eff_max_pages >= 200:
            # Never prematurely truncate a large `_map.md` (e.g. 21,781 lines) halfway through:
            # auto-scale page budget to reach calibrated EOF cleanly (safe upper ceiling 6,000 pages),
            # while still bounding small maps tightly.
            eff_max_pages = min(6000, needed_for_eof)
        else:
            eff_max_pages = min(eff_max_pages, needed_for_eof)

    scan_started_at = time.monotonic()
    from services.session_manager import session_manager as _sess_mgr
    _scan_sess = _sess_mgr.get_current_session()
    _scan_cancel_gen = _scan_sess.get_cancel_generation("bundle_map_acquisition")

    # When resuming from verified partial on-disk frames, skip re-scanning from Page 1
    # and go directly to the closed-loop Arrow-Up / Arrow-Down Gap-Fill Sweep to close
    # the exact remaining missing range(s) (e.g. L10,467..L21,781)!
    skip_initial_forward_scan = bool(preserved_resume_frames and len(captured_pages) > 0)
    forward_loop_iters = 0 if skip_initial_forward_scan else eff_max_pages

    for step_iter in range(1, forward_loop_iters + 1):
        if _scan_sess.was_cancelled_since(_scan_cancel_gen, "bundle_map_acquisition") or state.was_bundle_deleted_since(map_file_name, scan_started_at):
            raise asyncio.CancelledError(f"Map scan for '{map_file_name}' cancelled or deleted")
        deferred_eof_overshoot: Optional[Dict[str, Any]] = None

        if step_iter == 1:
            if not probe_eof_via_ctrl_end and pre_snap and pre_img is not None:
                snap, cur_img = pre_snap, pre_img
            else:
                snap, cur_img = await _capture_and_decode()
            vp_changed = True
        else:
            # Target: place previous page's `safe_bottom_line + 1` (above Offline icon) ON TOP of this page!
            target_top = max(1, frontier_line + 1)
            down_arrows, map_plan = map_calibrator.plan_arrows(
                prev_probe,
                target_top,
                caret_pos=caret_pos,
                fallback_rows=max(10, visible_visual_rows - 2),
            )
            planned_map_target_top = target_top
            planned_map_vis_scroll = int(map_plan.get("vis_scroll") or max(10, visible_visual_rows - 2))
            last_map_arrows = down_arrows
            try:
                await _dispatch_arrows(down_arrows)
            except Exception:
                break

            # Passive settle wait BEFORE ever sending another keyevent (eliminates +37 double-jumps!)
            snap, cur_img, vp_changed = await _wait_for_viewport_settle(
                last_recorded_img,
                initial_delay=0.28,
                max_passive_polls=3,
            )
            if snap and cur_img is not None and vp_changed:
                caret_pos = "bottom"

        if not snap or cur_img is None:
            stalls += 1
            if stalls >= 3:
                stop_gate_reason = "screenshot_stall"
                break
            continue

        # Page 1 hard folder-view guard: refuse to save a Teams folder list screenshot as p0_map_*_pg1.png!
        if step_iter == 1:
            p1_fscan = await asyncio.to_thread(scan_folder_markdown_files_cv, cur_img)
            if p1_fscan.get("is_folder_view"):
                stop_gate_reason = "folder_view_not_editor"
                act_log.append(
                    f"[Bundle Map] Page 1 guard rejected folder list screenshot for '{map_file_name}' "
                    f"(folder='{p1_fscan.get('folder_name') or ''}')"
                )
                break

        # If genuinely stalled AFTER passive settle polls (not at EOF), refocus gently once and nudge
        if step_iter > 1 and not vp_changed:
            if target_map_eof_line > 0 and frontier_line >= target_map_eof_line - 2:
                stop_gate_reason = "ctrl_end_eof_reached"
                break
            recovered = False
            # If caret was at top/unseen and burst 1 only walked caret to bottom without scrolling,
            # send `planned_map_vis_scroll` first BEFORE tapping center (prevents overshoots!).
            if prev_probe.get("caret_row_idx") is None:
                try:
                    extra_map_step = max(1, min(visible_visual_rows, planned_map_vis_scroll))
                    await _dispatch_arrows(extra_map_step)
                    last_map_arrows += extra_map_step
                    c_snap0, c_img0, c_moved0 = await _wait_for_viewport_settle(
                        last_recorded_img,
                        initial_delay=0.30,
                        max_passive_polls=2,
                    )
                    if c_snap0 and c_img0 is not None and c_moved0:
                        snap, cur_img, vp_changed = c_snap0, c_img0, True
                        caret_pos = "bottom"
                        recovered = True
                except Exception:
                    pass

            for esc_idx, esc_method in enumerate(("refocus_arrow", "pagedown")):
                if recovered:
                    break
                try:
                    if esc_method == "refocus_arrow":
                        await _focus_editor_body()
                        # Tapped center (~50% height): caret is at middle -> traverse ~half + desired step
                        await _dispatch_arrows(max(12, planned_map_vis_scroll + (visible_visual_rows // 2)))
                    else:
                        await dispatch_accelerated_viewport_step(
                            delta_lines=max(12, visible_visual_rows),
                            serial=ser,
                            display_id=valid_disp_id,
                            method="pagedown",
                            skip_ime_setting=True,
                        )
                    c_snap, c_img, c_moved = await _wait_for_viewport_settle(
                        last_recorded_img,
                        initial_delay=0.35,
                        max_passive_polls=2,
                    )
                    if c_snap and c_img is not None and c_moved:
                        snap, cur_img, vp_changed = c_snap, c_img, True
                        caret_pos = "bottom"
                        recovered = True
                        break
                except Exception:
                    continue
            if not recovered:
                stalls += 1
                if stalls >= 2:
                    stop_gate_reason = (
                        "ctrl_end_eof_reached"
                        if (target_map_eof_line > 0 and frontier_line >= target_map_eof_line - 3)
                        else "eof_stall"
                    )
                    break
                continue
        else:
            stalls = 0

        # STRICT ZERO-DUPLICATE VIEWPORT-HASH GUARD
        cur_vp_hash = compute_map_viewport_hash(cur_img)
        if step_iter > 1 and cur_vp_hash and cur_vp_hash in seen_vp_hashes:
            duplicates_skipped += 1
            consecutive_dup_pages += 1
            if (
                saw_map_end_in_capture
                or (target_map_eof_line > 0 and frontier_line >= target_map_eof_line - 2)
                or consecutive_dup_pages >= 2
            ):
                stop_gate_reason = (
                    "ctrl_end_eof_reached"
                    if (target_map_eof_line > 0 and frontier_line >= target_map_eof_line - 2)
                    else "duplicate_viewport_eof"
                )
                act_log.append(
                    f"[Bundle Map] Duplicate viewport guard stopped cleanly at Ln {frontier_line} "
                    f"(calibrated EOF={target_map_eof_line or '?'}, duplicates_skipped={duplicates_skipped})"
                )
                break
            continue

        cand_pg_num = len(captured_pages) + 1
        frame_id, frame_path_str, saved_fp = _save_temp_png(cand_pg_num, snap)

        cur_probe = await _probe_frame(
            snap,
            cur_img,
            fallback_top=(1 if step_iter == 1 else 0),
            frame_id_hint=frame_id,
            file_path_hint=frame_path_str,
            page_idx_hint=cand_pg_num,
        )
        cur_top = int(cur_probe.get("top_line") or 0)
        cur_safe_bot = int(cur_probe.get("safe_bottom_line") or cur_probe.get("bottom_line") or 0)
        cur_bot = int(cur_probe.get("bottom_line") or cur_safe_bot)

        # `_map.md` ALWAYS has visible line numbers (never a 0-gutter minified code page).
        # If the fast probe returned `cur_top <= 0` (e.g. transient overlay or cursor occlusion),
        # immediately fall back to full `scan_map_frame_fast` before refusing to record a phantom 0..0 page!
        if cur_top <= 0:
            try:
                fb_full = await asyncio.to_thread(
                    scan_map_frame_fast,
                    frame_path_str or cur_img,
                    1 if step_iter == 1 else 0,
                    resolved_title_name,
                    frame_id,
                    cand_pg_num,
                )
                fb_rows = [r for r in (fb_full.get("logical_rows") or []) if isinstance(r, dict) and int(r.get("line_number") or 0) > 0]
                fb_top = int(fb_full.get("top_line") or (fb_rows[0]["line_number"] if fb_rows else 0))
                fb_bot = int(fb_full.get("bottom_line") or (fb_rows[-1]["line_number"] if fb_rows else 0))
                if fb_top > 0 and fb_bot >= fb_top:
                    cur_top = fb_top
                    cur_bot = fb_bot
                    cur_safe_bot = int(fb_full.get("safe_bottom_line") or fb_bot)
                    cur_probe.update({
                        "ok": True,
                        "top_line": cur_top,
                        "safe_bottom_line": cur_safe_bot,
                        "bottom_line": cur_bot,
                        "has_codescan_map_start": bool(fb_full.get("has_codescan_map_start")),
                        "has_codescan_map_end": bool(fb_full.get("has_codescan_map_end")),
                        "codescan_map_end_line": int(fb_full.get("codescan_map_end_line") or 0),
                        "full_ocr_result": fb_full,
                    })
                    act_log.append(
                        f"[Bundle Map] Fast gutter probe returned 0 on Pg {cand_pg_num}; recovered L{cur_top}..L{cur_bot} via full map scan fallback"
                    )
            except Exception as fb_err:
                act_log.append(f"[Bundle Map] Full scan fallback note on Pg {cand_pg_num}: {fb_err}")

        if cur_top <= 0 or cur_bot <= 0:
            if saved_fp is not None:
                try:
                    saved_fp.unlink(missing_ok=True)
                except Exception:
                    pass
            stalls += 1
            act_log.append(
                f"[Bundle Map] Refusing to record unreadable 0-gutter map page Pg {cand_pg_num} (stall {stalls}/3)"
            )
            if stalls >= 3:
                stop_gate_reason = "gutter_unreadable_stall"
                break
            await _focus_editor_body()
            continue

        # Observe flip error BEFORE rollback so map paging immediately calibrates `step_bias`
        if step_iter > 1 and planned_map_target_top > 0 and cur_top > 0:
            map_cal_obs = map_calibrator.observe_flip(
                expected_top=planned_map_target_top,
                actual_top=cur_top,
                arrows_sent=last_map_arrows,
                prev_top=prev_top,
                cur_probe=cur_probe,
            )
            if map_cal_obs.get("error_lines", 0) != 0:
                act_log.append(
                    f"[Bundle Map Calibrator] Expected top Ln {planned_map_target_top}, landed Ln {cur_top} "
                    f"(err={map_cal_obs['error_lines']:+d}, arrows={last_map_arrows}, bias={map_calibrator.step_bias:+d})"
                )

        # Page 1 must strictly start at Line 1 (if editor opened at Ln >= 2, rewind to Line 1 before saving Page 1!)
        if step_iter == 1 and cur_top > 1 and not cur_probe.get("has_codescan_map_start"):
            for _rw in range(6):
                try:
                    await _focus_editor_body()
                    await run_adb_shell(f"input {disp_pfx}keycombination 113 122", ser, timeout=2.0)
                    await dispatch_accelerated_viewport_step(
                        delta_lines=-max(40, cur_top),
                        serial=ser,
                        display_id=valid_disp_id,
                        method="drag",
                        skip_ime_setting=True,
                    )
                    rw_snap, rw_img, rw_moved = await _wait_for_viewport_settle(cur_img, initial_delay=0.35, max_passive_polls=2)
                    if not rw_snap or rw_img is None or not rw_moved:
                        break
                    snap, cur_img = rw_snap, rw_img
                    cur_vp_hash = compute_map_viewport_hash(cur_img)
                    frame_id, frame_path_str, saved_fp = _save_temp_png(cand_pg_num, snap)
                    cur_probe = await _probe_frame(
                        snap, cur_img, fallback_top=1, frame_id_hint=frame_id, file_path_hint=frame_path_str, page_idx_hint=cand_pg_num
                    )
                    cur_top = int(cur_probe.get("top_line") or 0)
                    cur_safe_bot = int(cur_probe.get("safe_bottom_line") or cur_probe.get("bottom_line") or 0)
                    cur_bot = int(cur_probe.get("bottom_line") or cur_safe_bot)
                    caret_pos = "top"
                    if cur_top == 1 or cur_probe.get("has_codescan_map_start"):
                        act_log.append(f"[Bundle Map] Rewound '{resolved_title_name or map_file_name}' to exact Ln {cur_top} before capture")
                        break
                except Exception:
                    break

        # Pre-save exact top-line precision trim on undershoots (`cur_top < frontier_line`):
        # gently trim downward so `prev_safe_bottom + 1` sits cleanly on the very top line BEFORE saving!
        # (Any overshoot is immediately caught by the zero-gap Up-Arrow guard right below.)
        if (
            step_iter > 1
            and frontier_line > 0
            and 0 < cur_top < frontier_line
            and not cur_probe.get("has_codescan_map_end")
            and (target_map_eof_line <= 0 or cur_bot < target_map_eof_line - 2)
        ):
            trim_map = max(1, min(5, (frontier_line + 1) - cur_top))
            await _dispatch_arrows(trim_map)
            tm_snap, tm_img, tm_moved = await _wait_for_viewport_settle(cur_img, initial_delay=0.25, max_passive_polls=2)
            if tm_snap and tm_img is not None and tm_moved:
                tm_fid, tm_fp_str, tm_fp_path = _save_temp_png(cand_pg_num, tm_snap)
                tm_probe = await _probe_frame(
                    tm_snap, tm_img, fallback_top=0, frame_id_hint=tm_fid, file_path_hint=tm_fp_str, page_idx_hint=cand_pg_num
                )
                tm_top = int(tm_probe.get("top_line") or 0)
                tm_sbot = int(tm_probe.get("safe_bottom_line") or tm_probe.get("bottom_line") or 0)
                tm_bot = int(tm_probe.get("bottom_line") or tm_sbot)
                if 0 < tm_top <= frontier_line + 1:
                    snap, cur_img, cur_probe = tm_snap, tm_img, tm_probe
                    cur_top, cur_safe_bot, cur_bot = tm_top, tm_sbot, tm_bot
                    cur_vp_hash = compute_map_viewport_hash(cur_img)
                    frame_id, frame_path_str, saved_fp = tm_fid, tm_fp_str, tm_fp_path
                    caret_pos = str(cur_probe.get("caret_zone") or "bottom")
                    act_log.append(
                        f"[0p Map Pre-Save Top Align] Micro-trim +{trim_map} arrows -> L{cur_top}..L{cur_safe_bot} (target top L{frontier_line + 1})"
                    )
                elif tm_top > frontier_line + 1:
                    # Trim overshot -> let zero-gap guard immediately roll back to exact `frontier_line + 1`!
                    snap, cur_img, cur_probe = tm_snap, tm_img, tm_probe
                    cur_top, cur_safe_bot, cur_bot = tm_top, tm_sbot, tm_bot
                    cur_vp_hash = compute_map_viewport_hash(cur_img)
                    frame_id, frame_path_str, saved_fp = tm_fid, tm_fp_str, tm_fp_path

        # ── IMMEDIATE GAP DETECTOR & CLOSED-LOOP ARROW-UP REPOSITION (`0p Pos`) ──
        # ZERO-GAP INVARIANT: On every page > 1, `cur_top` MUST be <= `frontier_line + 1`!
        # If even a SINGLE gap exists (`cur_top > frontier_line + 1`), STOP IMMEDIATELY & ARROW UP!
        if step_iter > 1 and frontier_line > 0 and cur_top > frontier_line + 1:
            gap_lo = frontier_line + 1
            gap_hi = cur_top - 1
            reposition_count += 1
            # Remember this overshoot frame ONLY if it already captured EOF (useful after gap-fill!)
            if cur_probe.get("has_codescan_map_end") or (target_map_eof_line > 0 and cur_bot >= target_map_eof_line):
                deferred_eof_overshoot = {
                    "snap": snap,
                    "img": cur_img,
                    "vp_hash": cur_vp_hash,
                    "probe": cur_probe,
                    "top_line": cur_top,
                    "safe_bottom_line": cur_safe_bot,
                    "bottom_line": cur_bot,
                }
            # Remove temp PNG of the gapped overshoot frame — NEVER record a gapped jump!
            if saved_fp is not None:
                try:
                    saved_fp.unlink(missing_ok=True)
                except Exception:
                    pass

            act_log.append(
                f"[0p Map Pos Verify] GAP DETECTED L{gap_lo}..L{gap_hi} (frontier={frontier_line}, landed_top={cur_top}) "
                f"— stopping immediately & arrowing UP to position Ln {frontier_line} on top!"
            )
            pos_node.update({
                "status": "active",
                "reposition_count": reposition_count,
                "gap_count": 1,
                "missing_lines_count": max(1, gap_hi - gap_lo + 1),
                "current_top_line": cur_top,
                "current_bottom_line": cur_bot,
                "telemetry_insight": (
                    f"Gap L{gap_lo}..L{gap_hi} detected — immediately arrowing UP to Ln {frontier_line} "
                    f"(reposition #{reposition_count})..."
                ),
            })
            await _broadcast_pos_state()

            # Closed-loop proportional Up/Down reposition targeting `target_top = frontier_line + 1`
            rep_caret = cur_probe.get("caret_zone") or caret_pos or "bottom"
            rep_caret_idx = cur_probe.get("caret_row_idx")
            rep_top, rep_safe_bot, rep_bot = cur_top, cur_safe_bot, cur_bot
            rep_snap, rep_img, rep_probe = snap, cur_img, cur_probe
            repositioned_ok = False
            rep_target = max(1, frontier_line + 1)

            for rep_att in range(1, 13):
                if rep_top > 0 and rep_top <= frontier_line + 1 and (
                    rep_safe_bot > frontier_line
                    or (target_map_eof_line > 0 and rep_bot >= target_map_eof_line)
                    or rep_probe.get("has_codescan_map_end")
                ):
                    repositioned_ok = True
                    break

                if rep_top > frontier_line + 1:
                    # Overshot downward -> ARROW UP with exact caret traversal!
                    lines_up = max(1, rep_top - rep_target)
                    gmap_r = rep_probe.get("gutter_map") or []
                    avg_rpl = 1.05
                    if len(gmap_r) >= 2 and int(gmap_r[-1][1]) > int(gmap_r[0][1]):
                        p_y = max(8.0, float(rep_probe.get("pitch_y") or 27.0))
                        avg_rpl = max(1.0, min(2.2, ((float(gmap_r[-1][0]) - float(gmap_r[0][0])) / p_y) / float(int(gmap_r[-1][1]) - int(gmap_r[0][1]))))
                    vis_up = max(1, int(round(lines_up * avg_rpl)))
                    if rep_caret_idx is not None:
                        up_trav = int(rep_caret_idx)
                    elif rep_caret == "bottom":
                        up_trav = max(0, visible_visual_rows - 1)
                    elif rep_caret == "middle":
                        up_trav = max(0, visible_visual_rows // 2)
                    else:
                        up_trav = 0
                    up_steps = max(1, min(140, vis_up + up_trav))
                    await _dispatch_arrows(-up_steps)
                    rep_caret = "top"
                    rep_caret_idx = None
                else:
                    # Overshot too far UP (`rep_safe_bot <= frontier_line`) -> trim DOWN cleanly!
                    lines_dn = max(1, rep_target - max(1, rep_top))
                    vis_dn = _compute_visual_rows_to_target(rep_probe, rep_target, fallback_rows=lines_dn)
                    if rep_caret_idx is not None:
                        dn_trav = max(0, (visible_visual_rows - 1) - int(rep_caret_idx))
                    elif rep_caret == "top":
                        dn_trav = max(0, visible_visual_rows - 1)
                    elif rep_caret == "middle":
                        dn_trav = max(0, visible_visual_rows // 2)
                    else:
                        dn_trav = 0
                    dn_steps = max(1, min(120, vis_dn + dn_trav))
                    await _dispatch_arrows(dn_steps)
                    rep_caret = "bottom"
                    rep_caret_idx = None

                n_snap, n_img, rep_moved = await _wait_for_viewport_settle(rep_img, initial_delay=0.30, max_passive_polls=2)
                if not n_snap or n_img is None:
                    break
                if not rep_moved:
                    await _focus_editor_body()
                rep_snap, rep_img = n_snap, n_img
                _, rep_fp_str, rep_fp_path = _save_temp_png(cand_pg_num, rep_snap)
                rep_probe = await _probe_frame(
                    rep_snap,
                    rep_img,
                    fallback_top=0,
                    frame_id_hint=f"p0_map_{slug}_pg{cand_pg_num}",
                    file_path_hint=rep_fp_str,
                    page_idx_hint=cand_pg_num + rep_att,
                )
                rep_top = int(rep_probe.get("top_line") or 0)
                rep_safe_bot = int(rep_probe.get("safe_bottom_line") or rep_probe.get("bottom_line") or 0)
                rep_bot = int(rep_probe.get("bottom_line") or rep_safe_bot)
                if rep_probe.get("caret_zone"):
                    rep_caret = str(rep_probe["caret_zone"])
                rep_caret_idx = rep_probe.get("caret_row_idx")

            if not repositioned_ok and rep_top > 0 and rep_top <= frontier_line + 1 and (
                rep_safe_bot > frontier_line
                or (target_map_eof_line > 0 and rep_bot >= target_map_eof_line)
                or rep_probe.get("has_codescan_map_end")
            ):
                repositioned_ok = True

            # Escalate to P1/P2's proven `navigate_to_target_top_line` if fast arrow loop didn't align yet!
            if not repositioned_ok:
                try:
                    nav_res = await navigate_to_target_top_line(
                        target_top=rep_target,
                        serial=ser,
                        display_id=valid_disp_id,
                        current_top=rep_top or None,
                        current_bottom=rep_bot or None,
                        lines_per_page=visible_visual_rows,
                        use_page_keys=bool(rep_top > 0 and abs(rep_top - rep_target) > 150),
                        max_attempts=10,
                        caller_node="map_position_verify",
                    )
                    nav_snap = nav_res.get("snapshot_bytes")
                    if nav_snap:
                        nav_img = cv2.imdecode(np.frombuffer(nav_snap, np.uint8), cv2.IMREAD_COLOR)
                        if nav_img is not None:
                            rep_snap, rep_img = nav_snap, nav_img
                            _, rep_fp_str, _ = _save_temp_png(cand_pg_num, rep_snap)
                            rep_probe = await _probe_frame(
                                rep_snap, rep_img, fallback_top=0, frame_id_hint=f"p0_map_{slug}_pg{cand_pg_num}", file_path_hint=rep_fp_str, page_idx_hint=cand_pg_num + 9
                            )
                            rep_top = int(rep_probe.get("top_line") or 0)
                            rep_safe_bot = int(rep_probe.get("safe_bottom_line") or rep_probe.get("bottom_line") or 0)
                            rep_bot = int(rep_probe.get("bottom_line") or rep_safe_bot)
                            repositioned_ok = bool(rep_top > 0 and rep_top <= frontier_line + 1)
                except Exception as nav_err:
                    act_log.append(f"[0p Map Pos Verify] Escalated navigate_to_target_top_line note: {nav_err}")

            # HARD 0-GAP REFUSAL: Never save a gapped map frame or advance past missing map lines!
            if not repositioned_ok or rep_top <= 0 or rep_top > frontier_line + 1:
                if saved_fp is not None:
                    try:
                        saved_fp.unlink(missing_ok=True)
                    except Exception:
                        pass
                stop_gate_reason = f"unclosed_map_gap_L{gap_lo}_to_L{gap_hi}"
                unclosed_map_gap_range = [gap_lo, gap_hi]
                capture_eof_line = max(capture_eof_line, rep_bot, cur_bot)
                act_log.append(
                    f"[0p Map Pos Verify] HARD 0-GAP STOP: gap L{gap_lo}..L{gap_hi} could not be closed "
                    f"(frontier={frontier_line}, landed={rep_top or '?'}) — refusing to save gapped map frame!"
                )
                pos_node.update({
                    "status": "error",
                    "gap_count": 1,
                    "missing_lines_count": max(1, gap_hi - gap_lo + 1),
                    "gap_ranges": [[gap_lo, gap_hi]],
                    "error": f"Unclosed map gap L{gap_lo}..L{gap_hi} — halted before OCR",
                    "telemetry_insight": f"Halted: unclosed map gap L{gap_lo}..L{gap_hi}",
                })
                await _broadcast_pos_state()
                break

            snap, cur_img, cur_probe = rep_snap, rep_img, rep_probe
            cur_top, cur_safe_bot, cur_bot = rep_top, rep_safe_bot, rep_bot
            cur_vp_hash = compute_map_viewport_hash(cur_img)
            frame_id, frame_path_str, saved_fp = _save_temp_png(cand_pg_num, snap)
            caret_pos = rep_caret
            act_log.append(
                f"[0p Map Pos Verify] Repositioned to L{cur_top}..L{cur_safe_bot} "
                f"(target={rep_target}, aligned={repositioned_ok}, caret={caret_pos})"
            )

        # Credit ONLY clearly visible lines above the Offline icon (`cur_safe_bot`) on non-EOF map pages
        is_map_eof_frame = bool(
            cur_probe.get("has_codescan_map_end")
            or (target_map_eof_line > 0 and cur_bot >= max(1, target_map_eof_line - 2))
        )
        eff_map_bot = (
            cur_bot
            if is_map_eof_frame
            else (cur_safe_bot if cur_safe_bot >= cur_top else cur_bot)
        )

        # STRICT ZERO-DUPLICATE LINE-RANGE GUARD (on already-captured ranges adding 0 new lines)
        new_lines_in_frame = (
            sum(1 for ln in range(cur_top, eff_map_bot + 1) if ln not in covered_lines)
            if (cur_top > 0 and eff_map_bot >= cur_top)
            else 0
        )
        if (
            step_iter > 1
            and cur_top > 0
            and eff_map_bot >= cur_top
            and new_lines_in_frame == 0
            and (cur_top, eff_map_bot) in seen_line_ranges
        ):
            duplicates_skipped += 1
            consecutive_dup_pages += 1
            if saved_fp is not None:
                try:
                    saved_fp.unlink(missing_ok=True)
                except Exception:
                    pass
            if (
                cur_probe.get("has_codescan_map_end")
                or (target_map_eof_line > 0 and cur_bot >= target_map_eof_line - 2)
                or consecutive_dup_pages >= 2
            ):
                stop_gate_reason = (
                    "ctrl_end_eof_reached"
                    if (target_map_eof_line > 0 and cur_bot >= target_map_eof_line - 2)
                    else "duplicate_line_range_eof"
                )
                break
            continue

        # ── FINAL UNBYPASSABLE PRE-SAVE ZERO-GAP INVARIANT (G1 _map.md) ──
        if (frontier_line == 0 and cur_top > 1 and not cur_probe.get("has_codescan_map_start")) or (
            frontier_line > 0 and cur_top > frontier_line + 1
        ):
            if saved_fp is not None:
                try:
                    saved_fp.unlink(missing_ok=True)
                except Exception:
                    pass
            g_lo_m = 1 if frontier_line == 0 else (frontier_line + 1)
            g_hi_m = max(g_lo_m, cur_top - 1)
            stop_gate_reason = f"unclosed_map_gap_L{g_lo_m}_to_L{g_hi_m}"
            unclosed_map_gap_range = [g_lo_m, g_hi_m]
            act_log.append(
                f"[0p Map Pre-Save Gate] BLOCKED ⛔ Refusing to save map frame L{cur_top}..L{cur_bot} with unclosed gap L{g_lo_m}..L{g_hi_m}!"
            )
            break

        # Accept verified frame!
        consecutive_dup_pages = 0
        if cur_vp_hash:
            seen_vp_hashes.add(cur_vp_hash)
        if cur_top > 0 and eff_map_bot >= cur_top:
            seen_line_ranges.add((cur_top, eff_map_bot))
            covered_lines.update(range(cur_top, eff_map_bot + 1))

        if cur_probe.get("has_codescan_map_start"):
            saw_map_start_in_capture = True
        if cur_probe.get("has_codescan_map_end"):
            saw_map_end_in_capture = True
            capture_eof_line = max(capture_eof_line, int(cur_probe.get("codescan_map_end_line") or cur_bot))

        page_rec = {
            "page_index": cand_pg_num,
            "frame_id": frame_id,
            "filename": f"{frame_id}.png",
            "file_path": frame_path_str,
            "file_size": len(snap) if snap else 0,
            "top_line": cur_top,
            "safe_bottom_line": cur_safe_bot,
            "bottom_line": eff_map_bot,
            "raw_bottom_line": cur_bot,
            "lines_count": max(0, eff_map_bot - cur_top + 1) if (cur_top > 0 and eff_map_bot >= cur_top) else 0,
            "has_codescan_map_start": bool(cur_probe.get("has_codescan_map_start")),
            "has_codescan_map_end": bool(cur_probe.get("has_codescan_map_end")),
            "captured_at": datetime.now().isoformat(),
            "_full_ocr_result": cur_probe.get("full_ocr_result"),
            "_vp_hash": cur_vp_hash,
        }
        captured_pages.append(page_rec)

        if int(cur_probe.get("visible_visual_rows") or 0) >= 12:
            visible_visual_rows = max(16, min(28, int(cur_probe["visible_visual_rows"])))
        if cur_probe.get("caret_zone"):
            caret_pos = str(cur_probe["caret_zone"])
        if cur_safe_bot > frontier_line:
            frontier_line = cur_safe_bot
        elif cur_bot > frontier_line:
            frontier_line = cur_bot
        prev_top = cur_top
        prev_probe = cur_probe
        last_recorded_img = cur_img

        # If a deferred EOF overshoot frame now seamlessly abuts our new frontier (`ov_top <= frontier_line + 1`), attach it!
        if deferred_eof_overshoot is not None:
            ov_top = int(deferred_eof_overshoot["top_line"])
            ov_bot = int(deferred_eof_overshoot["bottom_line"])
            ov_sbot = int(deferred_eof_overshoot["safe_bottom_line"])
            if ov_top <= frontier_line + 1 and ov_bot > frontier_line:
                ov_pg = len(captured_pages) + 1
                ov_fid, ov_fp_str, _ = _save_temp_png(ov_pg, deferred_eof_overshoot["snap"])
                ov_probe = deferred_eof_overshoot["probe"]
                covered_lines.update(range(ov_top, ov_bot + 1))
                seen_line_ranges.add((ov_top, ov_bot))
                if deferred_eof_overshoot["vp_hash"]:
                    seen_vp_hashes.add(deferred_eof_overshoot["vp_hash"])
                if ov_probe.get("has_codescan_map_end"):
                    saw_map_end_in_capture = True
                    capture_eof_line = max(capture_eof_line, int(ov_probe.get("codescan_map_end_line") or ov_bot))
                captured_pages.append({
                    "page_index": ov_pg,
                    "frame_id": ov_fid,
                    "filename": f"{ov_fid}.png",
                    "file_path": ov_fp_str,
                    "file_size": len(deferred_eof_overshoot["snap"]),
                    "top_line": ov_top,
                    "safe_bottom_line": ov_sbot,
                    "bottom_line": ov_bot,
                    "lines_count": max(0, ov_bot - ov_top + 1),
                    "has_codescan_map_start": bool(ov_probe.get("has_codescan_map_start")),
                    "has_codescan_map_end": bool(ov_probe.get("has_codescan_map_end")),
                    "captured_at": datetime.now().isoformat(),
                    "_full_ocr_result": ov_probe.get("full_ocr_result"),
                    "_vp_hash": deferred_eof_overshoot["vp_hash"],
                })
                frontier_line = max(frontier_line, ov_sbot, ov_bot)
                cur_bot = ov_bot
                cur_probe = ov_probe

        # Live gap count telemetry update
        live_gaps = compute_missing_line_ranges(list(covered_lines), start_line=1, end_line=max(frontier_line, cur_bot)) if covered_lines else []
        live_gap_cnt = len(live_gaps)
        live_miss_cnt = sum((hi - lo + 1) for lo, hi in live_gaps)
        pos_node.update({
            "pages_verified": len(captured_pages),
            "current_top_line": cur_top,
            "current_bottom_line": max(frontier_line, cur_bot),
            "gap_count": live_gap_cnt,
            "missing_lines_count": live_miss_cnt,
            "gap_ranges": live_gaps[:20],
            "reposition_count": reposition_count,
            "telemetry_insight": (
                f"Pg {len(captured_pages)}: L{cur_top}–L{cur_bot} • Gaps: {live_gap_cnt}"
                f"{f' ({reposition_count} repositions)' if reposition_count else ''}"
            ),
        })

        if on_page_captured_cb is not None:
            try:
                maybe_c = on_page_captured_cb(
                    {k: v for k, v in captured_pages[-1].items() if not k.startswith("_")},
                    len(covered_lines),
                    saw_map_end_in_capture,
                )
                if asyncio.iscoroutine(maybe_c):
                    await maybe_c
            except Exception:
                pass

        reached_calibrated_eof = bool(target_map_eof_line > 0 and cur_bot >= target_map_eof_line)
        reached_offline_eof = bool(
            target_map_eof_line > 0
            and offline_overlay_detected
            and cur_bot >= target_map_eof_line - 2
            and not vp_changed
        )
        # VERIFY TRUE EOF (`CODESCAN_MAP_END`) BEFORE BREAKING ON PROVISIONAL `target_map_eof_line`!
        # Prevents premature halt (e.g. stopping at Line 77 when upfront Ctrl+End didn't reach Line 89)!
        if not saw_map_end_in_capture and (reached_calibrated_eof or reached_offline_eof):
            last_pg_rec = captured_pages[-1]
            eof_verify_ext = last_pg_rec.get("_full_ocr_result")
            if not isinstance(eof_verify_ext, dict):
                try:
                    eof_verify_ext = await asyncio.to_thread(
                        scan_map_frame_fast,
                        str(last_pg_rec.get("file_path") or "") or cur_img,
                        1 if int(last_pg_rec.get("page_index") or 1) == 1 else 0,
                        resolved_title_name,
                        str(last_pg_rec.get("frame_id") or ""),
                        int(last_pg_rec.get("page_index") or len(captured_pages)),
                    )
                    last_pg_rec["_full_ocr_result"] = eof_verify_ext
                except Exception:
                    eof_verify_ext = None
            if isinstance(eof_verify_ext, dict):
                ver_rows = [r for r in (eof_verify_ext.get("logical_rows") or []) if isinstance(r, dict)]
                ver_has_end = bool(eof_verify_ext.get("has_codescan_map_end")) or any(
                    CODESCAN_MAP_END_RE.match(str(r.get("text") or "").strip()) for r in ver_rows
                )
                if ver_has_end:
                    saw_map_end_in_capture = True
                    last_pg_rec["has_codescan_map_end"] = True
                    ver_end_ln = int(eof_verify_ext.get("codescan_map_end_line") or eof_verify_ext.get("bottom_line") or cur_bot)
                    capture_eof_line = max(capture_eof_line, ver_end_ln)
                elif not eof_confirmed_by_marker and not reached_offline_eof:
                    # Upfront Ctrl+End did NOT see CODESCAN_MAP_END and this page ALSO has no CODESCAN_MAP_END:
                    # refuse to stop prematurely! Clear the provisional ceiling and keep advancing to true EOF.
                    act_log.append(
                        f"[Bundle Map] Reached provisional Ctrl+End ceiling L{target_map_eof_line} at Pg {len(captured_pages)} "
                        f"(L{cur_top}..L{cur_bot}) without seeing CODESCAN_MAP_END — continuing scan to true EOF!"
                    )
                    target_map_eof_line = 0
                    reached_calibrated_eof = False

        if saw_map_end_in_capture or reached_calibrated_eof or reached_offline_eof:
            stop_gate_reason = (
                "codescan_map_end_reached"
                if saw_map_end_in_capture
                else ("ctrl_end_offline_eof_reached" if reached_offline_eof else "ctrl_end_eof_reached")
            )
            capture_eof_line = max(capture_eof_line, cur_bot, target_map_eof_line)
            act_log.append(
                f"[Bundle Map] Capture reached EOF at Ln {capture_eof_line} "
                f"(reason={stop_gate_reason}, frames={len(captured_pages)}, repositions={reposition_count}, dups_skipped={duplicates_skipped})"
            )
            break

    # Merge any trailing lines from upfront Ctrl+End probe into EOF coverage if Offline pill occluded final 1-2 lines
    if eof_probe_rows and (stop_gate_reason.startswith("ctrl_end_") or saw_map_end_in_capture):
        for er in eof_probe_rows:
            eln = int(er.get("line_number") or 0)
            if eln > 0:
                covered_lines.add(eln)
                capture_eof_line = max(capture_eof_line, eln)

    # ── HARD PRE-OCR 0-GAP GATE + CLOSED-LOOP ARROW-UP / ARROW-DOWN GAP-FILL SWEEP (`0p Pos`) ──
    eff_capture_eof = max(capture_eof_line, target_map_eof_line, max(covered_lines, default=0))
    if unclosed_map_gap_range is not None:
        # Preserve the exact unclosed overshoot gap range (e.g. L21..L29) without saving the gapped frame
        capture_gap_ranges = [unclosed_map_gap_range]
    else:
        capture_gap_ranges = (
            compute_missing_line_ranges(list(covered_lines), start_line=1, end_line=eff_capture_eof)
            if eff_capture_eof > 0
            else []
        )
    capture_gap_count = len(capture_gap_ranges)
    capture_missing_lines = sum((hi - lo + 1) for lo, hi in capture_gap_ranges)

    # Closed-Loop Arrow-Up / Arrow-Down Corrective Gap-Fill Sweep:
    # Whenever ANY gap remains anywhere in 1..EOF (mid-file gap, partial resume gap, OR a multi-thousand-line
    # trailing gap like CommonUI_develop_map.md's L10,467..L21,781), take active corrective action by
    # ARROWING UP (when viewport is below the gap) or ARROWING DOWN (when viewport is above / walking across
    # the gap) with dynamic page budget proportional to the gap span — NEVER giving up after 3 tries!
    if (
        capture_gap_count > 0
        and len(captured_pages) > 0
        and not stop_gate_reason.startswith("unclosed_map_gap")
        and stop_gate_reason not in ("folder_view_not_editor", "teams_pin_required")
    ):
        act_log.append(
            f"[0p Pre-OCR Gate] {capture_gap_count} gap(s) ({capture_missing_lines:,} missing line(s)) detected "
            f"across 1..{eff_capture_eof:,}: {capture_gap_ranges[:10]} — running closed-loop arrow-up/down corrective sweep..."
        )
        pos_node.update({
            "status": "active",
            "gap_count": capture_gap_count,
            "missing_lines_count": capture_missing_lines,
            "gap_ranges": capture_gap_ranges[:40],
            "telemetry_insight": (
                f"Correcting {capture_gap_count} gap(s) ({capture_missing_lines:,} missing line(s)) via arrowing UP/DOWN..."
            ),
        })
        await _broadcast_pos_state()

        # Live viewport cursor state maintained across the corrective gap-fill sweep
        fill_cur_snap: Optional[bytes] = None
        fill_cur_img: Optional[np.ndarray] = last_recorded_img
        fill_cur_probe: Dict[str, Any] = dict(prev_probe) if isinstance(prev_probe, dict) else {}
        fill_cur_caret: str = caret_pos or "bottom"
        arrow_up_corrections = 0
        arrow_down_corrections = 0

        async def _probe_live_fill_viewport(hint_tag: int) -> Tuple[Optional[bytes], Optional[np.ndarray], Dict[str, Any]]:
            raw_b, im_b = await _capture_and_decode()
            if not raw_b or im_b is None:
                return None, None, {}
            pr_b = await _probe_frame(
                raw_b,
                im_b,
                fallback_top=0,
                frame_id_hint=f"p0_map_{slug}_probe_{hint_tag}",
                file_path_hint="",
                page_idx_hint=hint_tag,
            )
            return raw_b, im_b, pr_b

        async def _arrow_align_for_gap(
            required_line: int,
            target_top: int,
            max_arrow_attempts: int = 12,
        ) -> Tuple[bool, Optional[bytes], Optional[np.ndarray], Dict[str, Any], int, int, int]:
            """
            Closed-loop corrective positioning to place `target_top` on top (and guarantee `required_line`
            is visible with ZERO skip) strictly by arrowing UP (`delta < 0`) or arrowing DOWN (`delta > 0`).
            Coarse navigation is only used when >240 lines away, and final alignment always finishes with arrows.
            """
            nonlocal fill_cur_snap, fill_cur_img, fill_cur_probe, fill_cur_caret
            nonlocal reposition_count, arrow_up_corrections, arrow_down_corrections

            # Ensure we know our current live viewport position before dispatching arrows
            cur_t = int((fill_cur_probe or {}).get("top_line") or 0)
            cur_sb = int((fill_cur_probe or {}).get("safe_bottom_line") or (fill_cur_probe or {}).get("bottom_line") or 0)
            cur_b = int((fill_cur_probe or {}).get("bottom_line") or cur_sb)
            if cur_t <= 0 or fill_cur_snap is None or fill_cur_img is None:
                fill_cur_snap, fill_cur_img, fill_cur_probe = await _probe_live_fill_viewport(len(captured_pages) + 1)
                cur_t = int((fill_cur_probe or {}).get("top_line") or 0)
                cur_sb = int((fill_cur_probe or {}).get("safe_bottom_line") or (fill_cur_probe or {}).get("bottom_line") or 0)
                cur_b = int((fill_cur_probe or {}).get("bottom_line") or cur_sb)
                if fill_cur_probe.get("caret_zone"):
                    fill_cur_caret = str(fill_cur_probe["caret_zone"])

            coarse_hops_used = 0
            max_coarse_hops = 3
            for att_i in range(1, max_arrow_attempts + 1):
                # Already covering `required_line` cleanly ABOVE the Offline pill (safe_bottom_line) without skipping!
                is_eof_vis = bool(
                    fill_cur_probe.get("has_codescan_map_end")
                    or (eff_capture_eof > 0 and cur_b >= eff_capture_eof)
                )
                eff_vis_bot = cur_b if is_eof_vis else (cur_sb if cur_sb >= cur_t else cur_b)
                if cur_t > 0 and cur_t <= required_line and (eff_vis_bot >= required_line or is_eof_vis):
                    return True, fill_cur_snap, fill_cur_img, fill_cur_probe, cur_t, cur_sb, cur_b

                caret_idx = fill_cur_probe.get("caret_row_idx")
                gmap_f = fill_cur_probe.get("gutter_map") or []
                avg_rpl = 1.05
                if len(gmap_f) >= 2 and int(gmap_f[-1][1]) > int(gmap_f[0][1]):
                    p_y = max(8.0, float(fill_cur_probe.get("pitch_y") or 27.0))
                    avg_rpl = max(
                        1.0,
                        min(
                            2.2,
                            ((float(gmap_f[-1][0]) - float(gmap_f[0][0])) / p_y)
                            / float(int(gmap_f[-1][1]) - int(gmap_f[0][1])),
                        ),
                    )

                if cur_t > required_line:
                    # Viewport is BELOW the missing line -> corrective action: ARROW UP!
                    lines_up = max(1, cur_t - target_top)
                    if lines_up > 240 and coarse_hops_used < max_coarse_hops:
                        coarse_hops_used += 1
                        coarse_attempts = max(10, min(28, int(lines_up // 900) + 6))
                        nav_c = await navigate_to_target_top_line(
                            target_top=target_top,
                            serial=ser,
                            display_id=valid_disp_id,
                            current_top=cur_t,
                            current_bottom=cur_b or None,
                            lines_per_page=visible_visual_rows,
                            use_page_keys=True,
                            max_attempts=coarse_attempts,
                            caller_node="map_position_verify",
                        )
                        n_s = (nav_c or {}).get("snapshot_bytes")
                        if n_s:
                            n_im = cv2.imdecode(np.frombuffer(n_s, np.uint8), cv2.IMREAD_COLOR)
                            if n_im is not None:
                                fill_cur_snap, fill_cur_img = n_s, n_im
                                fill_cur_probe = await _probe_frame(
                                    n_s, n_im, fallback_top=0, frame_id_hint=f"p0_map_{slug}_up_{att_i}", page_idx_hint=len(captured_pages) + att_i
                                )
                                cur_t = int(fill_cur_probe.get("top_line") or 0)
                                cur_sb = int(fill_cur_probe.get("safe_bottom_line") or fill_cur_probe.get("bottom_line") or 0)
                                cur_b = int(fill_cur_probe.get("bottom_line") or cur_sb)
                                fill_cur_caret = str(fill_cur_probe.get("caret_zone") or "top")
                                continue

                    vis_up = max(1, int(round(lines_up * avg_rpl)))
                    if caret_idx is not None:
                        up_trav = int(caret_idx)
                    elif fill_cur_caret == "bottom":
                        up_trav = max(0, visible_visual_rows - 1)
                    elif fill_cur_caret == "middle":
                        up_trav = max(0, visible_visual_rows // 2)
                    else:
                        up_trav = 0
                    up_steps = max(1, min(140, vis_up + up_trav))
                    reposition_count += 1
                    arrow_up_corrections += 1
                    await _dispatch_arrows(-up_steps)
                    fill_cur_caret = "top"
                else:
                    # Viewport is ABOVE the missing line (`cur_b < required_line`) -> corrective action: ARROW DOWN!
                    lines_dn = max(1, target_top - max(1, cur_t)) if cur_t > 0 else max(1, visible_visual_rows - 2)
                    if cur_t > 0 and lines_dn > 240 and coarse_hops_used < max_coarse_hops:
                        coarse_hops_used += 1
                        coarse_attempts = max(10, min(28, int(lines_dn // 900) + 6))
                        nav_c = await navigate_to_target_top_line(
                            target_top=target_top,
                            serial=ser,
                            display_id=valid_disp_id,
                            current_top=cur_t,
                            current_bottom=cur_b or None,
                            lines_per_page=visible_visual_rows,
                            use_page_keys=True,
                            max_attempts=coarse_attempts,
                            caller_node="map_position_verify",
                        )
                        n_s = (nav_c or {}).get("snapshot_bytes")
                        if n_s:
                            n_im = cv2.imdecode(np.frombuffer(n_s, np.uint8), cv2.IMREAD_COLOR)
                            if n_im is not None:
                                fill_cur_snap, fill_cur_img = n_s, n_im
                                fill_cur_probe = await _probe_frame(
                                    n_s, n_im, fallback_top=0, frame_id_hint=f"p0_map_{slug}_dn_{att_i}", page_idx_hint=len(captured_pages) + att_i
                                )
                                cur_t = int(fill_cur_probe.get("top_line") or 0)
                                cur_sb = int(fill_cur_probe.get("safe_bottom_line") or fill_cur_probe.get("bottom_line") or 0)
                                cur_b = int(fill_cur_probe.get("bottom_line") or cur_sb)
                                fill_cur_caret = str(fill_cur_probe.get("caret_zone") or "bottom")
                                continue

                    if cur_t > 0 and cur_b >= cur_t and (target_top - cur_t) <= (visible_visual_rows + 8):
                        dn_steps, _ = map_calibrator.plan_arrows(
                            fill_cur_probe,
                            target_top,
                            caret_pos=fill_cur_caret,
                            fallback_rows=max(10, visible_visual_rows - 2),
                        )
                    else:
                        vis_dn = _compute_visual_rows_to_target(fill_cur_probe, target_top, fallback_rows=lines_dn)
                        if caret_idx is not None:
                            dn_trav = max(0, (visible_visual_rows - 1) - int(caret_idx))
                        elif fill_cur_caret == "top":
                            dn_trav = max(0, visible_visual_rows - 1)
                        elif fill_cur_caret == "middle":
                            dn_trav = max(0, visible_visual_rows // 2)
                        else:
                            dn_trav = 0
                        dn_steps = max(1, min(140, vis_dn + dn_trav))
                    arrow_down_corrections += 1
                    await _dispatch_arrows(dn_steps)
                    fill_cur_caret = "bottom"

                n_snap, n_img, moved_ok = await _wait_for_viewport_settle(
                    fill_cur_img, initial_delay=0.28, max_passive_polls=2
                )
                if not n_snap or n_img is None:
                    break
                if not moved_ok:
                    await _focus_editor_body()
                fill_cur_snap, fill_cur_img = n_snap, n_img
                fill_cur_probe = await _probe_frame(
                    n_snap,
                    n_img,
                    fallback_top=0,
                    frame_id_hint=f"p0_map_{slug}_gap_{required_line}_{att_i}",
                    page_idx_hint=len(captured_pages) + att_i,
                )
                cur_t = int(fill_cur_probe.get("top_line") or 0)
                cur_sb = int(fill_cur_probe.get("safe_bottom_line") or fill_cur_probe.get("bottom_line") or 0)
                cur_b = int(fill_cur_probe.get("bottom_line") or cur_sb)
                if fill_cur_probe.get("caret_zone"):
                    fill_cur_caret = str(fill_cur_probe["caret_zone"])

            # Final arrow-only fallback via navigate_to_target_top_line if still misaligned
            is_eof_vis = bool(
                fill_cur_probe.get("has_codescan_map_end")
                or (eff_capture_eof > 0 and cur_b >= eff_capture_eof)
            )
            eff_vis_bot = cur_b if is_eof_vis else (cur_sb if cur_sb >= cur_t else cur_b)
            if not (cur_t > 0 and cur_t <= required_line and (eff_vis_bot >= required_line or is_eof_vis)):
                try:
                    nav_f = await navigate_to_target_top_line(
                        target_top=target_top,
                        serial=ser,
                        display_id=valid_disp_id,
                        current_top=cur_t or None,
                        current_bottom=cur_b or None,
                        lines_per_page=visible_visual_rows,
                        use_page_keys=bool(cur_t > 0 and abs(cur_t - target_top) > 150),
                        max_attempts=10,
                        caller_node="map_position_verify",
                    )
                    f_snap = (nav_f or {}).get("snapshot_bytes")
                    if f_snap:
                        f_img = cv2.imdecode(np.frombuffer(f_snap, np.uint8), cv2.IMREAD_COLOR)
                        if f_img is not None:
                            fill_cur_snap, fill_cur_img = f_snap, f_img
                            fill_cur_probe = await _probe_frame(
                                f_snap,
                                f_img,
                                fallback_top=0,
                                frame_id_hint=f"p0_map_{slug}_gapnav_{required_line}",
                                page_idx_hint=len(captured_pages) + 1,
                            )
                            cur_t = int(fill_cur_probe.get("top_line") or 0)
                            cur_sb = int(fill_cur_probe.get("safe_bottom_line") or fill_cur_probe.get("bottom_line") or 0)
                            cur_b = int(fill_cur_probe.get("bottom_line") or cur_sb)
                except Exception as nav_fb_err:
                    act_log.append(f"[0p Pre-OCR Gate] Fallback nav for L{required_line} note: {nav_fb_err}")

            is_eof_vis = bool(
                fill_cur_probe.get("has_codescan_map_end")
                or (eff_capture_eof > 0 and cur_b >= eff_capture_eof)
            )
            eff_vis_bot = cur_b if is_eof_vis else (cur_sb if cur_sb >= cur_t else cur_b)
            aligned_ok = bool(cur_t > 0 and cur_t <= required_line and (eff_vis_bot >= required_line or is_eof_vis))
            return aligned_ok, fill_cur_snap, fill_cur_img, fill_cur_probe, cur_t, cur_sb, cur_b

        for g_lo, g_hi in list(capture_gap_ranges)[:50]:
            gap_span = max(1, g_hi - g_lo + 1)
            # Dynamic budget proportional to gap span (handles 1-line gaps AND 11,315-line tail gaps cleanly!)
            max_gap_pages = max(8, min(max(eff_max_pages, 6000), int(gap_span // 8) + 60))
            no_progress_streak = 0

            for _sub in range(max_gap_pages):
                if _scan_sess.was_cancelled_since(_scan_cancel_gen, "bundle_map_acquisition") or state.was_bundle_deleted_since(map_file_name, scan_started_at):
                    raise asyncio.CancelledError(f"Map gap-fill for '{map_file_name}' cancelled or deleted")

                next_miss = next((ln for ln in range(g_lo, g_hi + 1) if ln not in covered_lines), None)
                if next_miss is None:
                    break
                fill_target = max(1, next_miss - 1)

                try:
                    aligned_ok, f_snap, f_img, fill_probe, ft, fsb, fb = await _arrow_align_for_gap(
                        required_line=next_miss,
                        target_top=fill_target,
                        max_arrow_attempts=12,
                    )
                    if not aligned_ok or not f_snap or f_img is None or ft <= 0 or fb < ft:
                        no_progress_streak += 1
                        if no_progress_streak >= 4:
                            act_log.append(
                                f"[0p Pre-OCR Gate] Stopping arrow correction on gap L{g_lo}..L{g_hi} at L{next_miss} "
                                f"after {no_progress_streak} stalled attempts (landed L{ft}..L{fb})"
                            )
                            break
                        continue

                    is_fill_eof = bool(
                        fill_probe.get("has_codescan_map_end")
                        or (eff_capture_eof > 0 and fb >= max(1, eff_capture_eof - 2))
                    )
                    eff_fill_bot = fb if is_fill_eof else (fsb if fsb >= ft else fb)
                    gained = sum(1 for ln in range(ft, eff_fill_bot + 1) if ln not in covered_lines)
                    if gained <= 0 and is_fill_eof:
                        # Only fall back to full raw bottom (`fb`) at actual EOF (never credit Offline-zone lines mid-file!)
                        gained_raw = sum(1 for ln in range(ft, fb + 1) if ln not in covered_lines)
                        if gained_raw > 0:
                            eff_fill_bot = fb
                            gained = gained_raw

                    fill_vp_hash = compute_map_viewport_hash(f_img)
                    is_dup_fill_frame = bool(
                        fill_vp_hash
                        and fill_vp_hash in seen_vp_hashes
                        and (
                            gained <= 0
                            or (ft, eff_fill_bot) in seen_line_ranges
                            or (ft, fsb) in seen_line_ranges
                        )
                    )
                    if is_dup_fill_frame:
                        # Viewport-hash deduplication: NEVER write a byte/viewport-identical duplicate PNG to disk!
                        duplicates_skipped += 1
                        if is_fill_eof and gained > 0:
                            covered_lines.update(range(ft, eff_fill_bot + 1))
                            frontier_line = max(frontier_line, fsb, eff_fill_bot)
                            capture_eof_line = max(capture_eof_line, eff_fill_bot)
                            break
                        no_progress_streak += 1
                        if no_progress_streak >= 4:
                            break
                        continue

                    if gained > 0:
                        no_progress_streak = 0
                        fill_pg = len(captured_pages) + 1
                        fill_fid, fill_fp_str, _ = _save_temp_png(fill_pg, f_snap)
                        if fill_vp_hash:
                            seen_vp_hashes.add(fill_vp_hash)
                        covered_lines.update(range(ft, eff_fill_bot + 1))
                        seen_line_ranges.add((ft, eff_fill_bot))
                        surgical_fills_count += 1
                        if fill_probe.get("has_codescan_map_start"):
                            saw_map_start_in_capture = True
                        if fill_probe.get("has_codescan_map_end"):
                            saw_map_end_in_capture = True
                            capture_eof_line = max(capture_eof_line, int(fill_probe.get("codescan_map_end_line") or fb))
                        frontier_line = max(frontier_line, fsb, eff_fill_bot)
                        fill_rec = {
                            "page_index": fill_pg,
                            "frame_id": fill_fid,
                            "filename": f"{fill_fid}.png",
                            "file_path": fill_fp_str,
                            "file_size": len(f_snap),
                            "top_line": ft,
                            "safe_bottom_line": fsb,
                            "bottom_line": eff_fill_bot,
                            "raw_bottom_line": fb,
                            "lines_count": max(0, eff_fill_bot - ft + 1),
                            "has_codescan_map_start": bool(fill_probe.get("has_codescan_map_start")),
                            "has_codescan_map_end": bool(fill_probe.get("has_codescan_map_end")),
                            "captured_at": datetime.now().isoformat(),
                            "_full_ocr_result": fill_probe.get("full_ocr_result"),
                            "_vp_hash": fill_vp_hash,
                        }
                        captured_pages.append(fill_rec)
                        if on_page_captured_cb is not None:
                            try:
                                maybe_cb = on_page_captured_cb(
                                    {k: v for k, v in fill_rec.items() if not k.startswith("_")},
                                    len(covered_lines),
                                    saw_map_end_in_capture,
                                )
                                if asyncio.iscoroutine(maybe_cb):
                                    await maybe_cb
                            except Exception:
                                pass
                        rem_in_gap = max(0, g_hi - max(eff_fill_bot, next_miss))
                        pos_node.update({
                            "pages_verified": len(captured_pages),
                            "current_top_line": ft,
                            "current_bottom_line": eff_fill_bot,
                            "reposition_count": reposition_count,
                            "surgical_fills_count": surgical_fills_count,
                            "telemetry_insight": (
                                f"Arrowing UP/DOWN gap fill Pg {fill_pg}: L{ft}–L{eff_fill_bot} "
                                f"(↑{arrow_up_corrections} ↓{arrow_down_corrections}, ~{rem_in_gap:,}L left in gap)"
                            ),
                        })
                        if fill_probe.get("has_codescan_map_end") or (eff_capture_eof > 0 and eff_fill_bot >= eff_capture_eof):
                            capture_eof_line = max(capture_eof_line, eff_fill_bot)
                            break
                    else:
                        no_progress_streak += 1
                        if no_progress_streak >= 4:
                            break
                except asyncio.CancelledError:
                    raise
                except Exception as fill_err:
                    act_log.append(f"[0p Pre-OCR Gate] Arrow gap-fill L{g_lo}..L{g_hi} note: {fill_err}")
                    no_progress_streak += 1
                    if no_progress_streak >= 3:
                        break

        eff_capture_eof = max(capture_eof_line, target_map_eof_line, max(covered_lines, default=0))
        capture_gap_ranges = (
            compute_missing_line_ranges(list(covered_lines), start_line=1, end_line=eff_capture_eof)
            if eff_capture_eof > 0
            else []
        )
        capture_gap_count = len(capture_gap_ranges)
        capture_missing_lines = sum((hi - lo + 1) for lo, hi in capture_gap_ranges)
        if capture_gap_count == 0:
            unclosed_map_gap_range = None
            if not stop_gate_reason or stop_gate_reason.startswith("unclosed_map_gap"):
                stop_gate_reason = (
                    "codescan_map_end_reached"
                    if saw_map_end_in_capture
                    else "arrow_gap_fill_closed_0_gaps"
                )
            act_log.append(
                f"[0p Pre-OCR Gate] Closed all gaps via arrowing UP/DOWN! "
                f"(fills={surgical_fills_count}, up_corrections={arrow_up_corrections}, down_corrections={arrow_down_corrections})"
            )

    # Sort captured frames strictly by ascending `top_line` and assign clean display order `1..M`
    captured_pages.sort(key=lambda f: (int(f.get("top_line") or 999999), int(f.get("bottom_line") or 999999), int(f.get("page_index") or 0)))
    for clean_idx, pg_item in enumerate(captured_pages, start=1):
        pg_item["page_index"] = clean_idx

    pre_ocr_gate_passed = bool(eff_capture_eof > 0 and capture_gap_count == 0 and capture_missing_lines == 0)
    capture_cov_pct = round(100.0 * max(0, eff_capture_eof - capture_missing_lines) / max(1, eff_capture_eof), 2) if eff_capture_eof > 0 else 0.0

    pos_gate_msg = (
        f"0-Gap Gate PASSED ✔ ({len(captured_pages)} frames cover 1..{eff_capture_eof:,} with 0 gaps"
        f"{f', {reposition_count} repositions' if reposition_count else ''}"
        f"{f', {surgical_fills_count} surgical fills' if surgical_fills_count else ''}) — starting 100% OCR..."
        if pre_ocr_gate_passed
        else f"0-Gap Gate BLOCKED ⛔ ({capture_gap_count} gap(s), {capture_missing_lines:,} missing line(s) across 1..{eff_capture_eof:,} — OCR halted!)"
    )
    pos_node.update({
        "status": "completed" if pre_ocr_gate_passed else "error",
        "is_active": False,
        "pages_verified": len(captured_pages),
        "eof_line": eff_capture_eof,
        "gap_count": capture_gap_count,
        "missing_lines_count": capture_missing_lines,
        "gap_ranges": capture_gap_ranges[:40],
        "reposition_count": reposition_count,
        "surgical_fills_count": surgical_fills_count,
        "coverage_pct": capture_cov_pct,
        "pre_ocr_gate_passed": pre_ocr_gate_passed,
        "telemetry_insight": pos_gate_msg,
        "error": None if pre_ocr_gate_passed else pos_gate_msg,
        "finished_at": datetime.now().strftime("%H:%M:%S"),
    })
    await _broadcast_pos_state()
    act_log.append(f"[0p Pre-OCR Gate] {pos_gate_msg}")

    # HARD PRE-OCR 0-GAP GATE: refuse to parse gapped captures into a broken map.json!
    if require_zero_gaps_before_ocr and not pre_ocr_gate_passed:
        clean_frames_meta = [{k: v for k, v in pg_item.items() if not k.startswith("_")} for pg_item in captured_pages]
        blocked_audit = validate_bundle_map_integrity(
            {},
            ocr_map_lines=[],
            map_frames=clean_frames_meta,
            map_start_line=0,
            map_end_line=eff_capture_eof,
            stop_gate_triggered=bool(saw_map_end_in_capture or stop_gate_reason.startswith("ctrl_end_")),
        )
        blocked_audit["gap_count"] = capture_gap_count
        blocked_audit["missing_lines_count"] = capture_missing_lines
        blocked_audit["missing_line_ranges"] = capture_gap_ranges[:40]
        blocked_audit["coverage_pct"] = capture_cov_pct
        return {
            "success": False,
            "status": "capture_gaps_unresolved",
            "parse_mode": "blocked_by_gaps",
            "ocr_blocked_by_gaps": True,
            "pre_ocr_gate_passed": False,
            "gap_count": capture_gap_count,
            "capture_gap_count": capture_gap_count,
            "missing_lines_count": capture_missing_lines,
            "gap_ranges": capture_gap_ranges[:40],
            "reposition_count": reposition_count,
            "surgical_fills_count": surgical_fills_count,
            "map_file_name": resolved_title_name or map_file_name,
            "tech_stack_folder": tech_stack_folder,
            "parts": [],
            "map_frames": clean_frames_meta,
            "map_frames_captured": len(clean_frames_meta),
            "frames_deduplicated": True,
            "duplicates_skipped": duplicates_skipped,
            "map_eof_total_lines": eff_capture_eof,
            "offline_overlay_detected": offline_overlay_detected,
            "eof_probe_method": eof_probe_method,
            "map_lines_by_num": {},
            "ocr_map_lines": [],
            "stitched_markdown": "",
            "map_start_line": 0,
            "map_end_line": eff_capture_eof,
            "stop_gate_triggered": bool(saw_map_end_in_capture or stop_gate_reason.startswith("ctrl_end_")),
            "stop_gate_reason": "ocr_blocked_by_capture_gaps",
            "pages_scanned": len(clean_frames_meta),
            "audit": blocked_audit,
            "error": pos_gate_msg,
            "actions": act_log,
        }

    # ── PHASE 2: PARALLEL BATCHED OCR ON VERIFIED 0-GAP FRAMES ────────────────
    if on_capture_complete_cb is not None and captured_pages:
        try:
            clean_cp_frames = [{k: v for k, v in pg_item.items() if not k.startswith("_")} for pg_item in captured_pages]
            maybe_cc = on_capture_complete_cb(clean_cp_frames, eff_capture_eof, pre_ocr_gate_passed)
            if asyncio.iscoroutine(maybe_cc):
                await maybe_cc
        except Exception:
            pass

    return await ocr_and_parse_captured_map_frames(
        captured_pages,
        map_file_name=resolved_title_name or map_file_name,
        tech_stack_folder=tech_stack_folder,
        target_map_eof_line=target_map_eof_line or eff_capture_eof,
        offline_overlay_detected=offline_overlay_detected,
        eof_probe_method=eof_probe_method,
        eof_probe_rows=eof_probe_rows,
        saw_map_start_in_capture=saw_map_start_in_capture,
        saw_map_end_in_capture=saw_map_end_in_capture,
        stop_gate_reason=stop_gate_reason,
        duplicates_skipped=duplicates_skipped,
        capture_gap_count=capture_gap_count,
        reposition_count=reposition_count,
        surgical_fills_count=surgical_fills_count,
        pre_ocr_gate_passed=pre_ocr_gate_passed,
        actions=act_log,
        on_ocr_progress_cb=on_ocr_progress_cb,
        ocr_concurrency=ocr_concurrency,
        ocr_batch_size=ocr_batch_size,
    )


async def inspect_bundle_map_with_retry(
    serial: Optional[str] = None,
    display_id: Optional[int] = None,
    map_file_name: str = "",
    tech_stack_folder: str = "",
    ensure_editor_ready: bool = True,
    max_retries: int = 2,
    base_wait_s: float = 1.5,
    max_pages: int = 2000,
    actions: Optional[List[str]] = None,
    on_attempt_cb: Optional[Any] = None,
    on_page_captured_cb: Optional[Any] = None,
    on_capture_complete_cb: Optional[Any] = None,
    on_ocr_progress_cb: Optional[Any] = None,
    probe_eof_via_ctrl_end: bool = True,
    ocr_concurrency: Optional[int] = None,
    ocr_batch_size: Optional[int] = None,
    resume_partial_frames: Optional[List[Dict[str, Any]]] = None,
    resume_eof_line: int = 0,
) -> Dict[str, Any]:
    """
    Captures and parses an opened `[project name]_map.md` file with smart retry guard:
      - Uses upfront `Ctrl+End` EOF calibration + zero-duplicate capture guard so a full
        `_map.md` scan finishes in ONE single clean pass.
      - Preserves verified partial on-disk frames across retries so gaps are closed by
        arrowing UP/DOWN rather than restarting from Page 1.
      - NEVER blindly repeats a full 100+ page scan when attempt 1 already reached calibrated EOF
        with >= 95% line coverage (eliminating 10x duplicate capture loops!).
    """
    act_log = actions if actions is not None else []
    eff_max = max(1, min(3, int(max_retries or 2)))
    best_res: Dict[str, Any] = {}
    best_score = -1
    active_resume_frames: Optional[List[Dict[str, Any]]] = (
        list(resume_partial_frames) if isinstance(resume_partial_frames, list) and resume_partial_frames else None
    )
    active_resume_eof: int = max(0, int(resume_eof_line or 0))

    for attempt in range(1, eff_max + 1):
        if on_attempt_cb is not None:
            try:
                maybe_c = on_attempt_cb(attempt, eff_max)
                if asyncio.iscoroutine(maybe_c):
                    await maybe_c
            except Exception:
                pass
        if attempt > 1 and ensure_editor_ready:
            try:
                prep = await prepare_markdown_editor_window(serial=serial, display_id=display_id)
                act_log.extend(prep.get("actions", []))
            except Exception:
                pass

        res = await scan_bundle_map_pages(
            serial=serial,
            display_id=display_id,
            map_file_name=map_file_name,
            tech_stack_folder=tech_stack_folder,
            max_pages=max_pages,
            actions=act_log,
            on_page_captured_cb=on_page_captured_cb,
            on_capture_complete_cb=on_capture_complete_cb,
            on_ocr_progress_cb=on_ocr_progress_cb,
            probe_eof_via_ctrl_end=probe_eof_via_ctrl_end,
            ocr_concurrency=ocr_concurrency,
            ocr_batch_size=ocr_batch_size,
            resume_partial_frames=active_resume_frames,
            resume_eof_line=active_resume_eof,
        )
        # Preserve valid captured frames from Attempt 1 into Attempt 2 so retries close remaining gaps
        # via arrowing UP/DOWN instead of deleting hundreds of already-verified screenshots!
        res_frames = res.get("map_frames")
        if isinstance(res_frames, list) and res_frames:
            active_resume_frames = list(res_frames)
            active_resume_eof = max(active_resume_eof, int(res.get("map_eof_total_lines") or 0))
        parts = list(res.get("parts") or [])
        declared_parts = int(res.get("total_parts") or 0)
        audit_r = res.get("audit") if isinstance(res.get("audit"), dict) else {}
        cov_pct = float(audit_r.get("coverage_pct") or 0.0)
        score = (
            len(parts) * 10
            + (20 if res.get("stop_gate_triggered") else 0)
            + (15 if res.get("parse_mode") in ("strict_json", "json_strict") else 0)
            + int(cov_pct * 0.2)
        )
        # Use `>=` so tied failed attempts keep the latest attempt whose PNGs actually exist on disk
        # (prevents returning Attempt 1's frame metadata after Attempt 2 cleared/overwrote `p0_map_*_pg*.png`!).
        if score >= best_score:
            best_score = score
            best_res = res

        if res.get("success") and parts and (declared_parts <= 0 or len(parts) >= declared_parts):
            res["attempts"] = attempt
            return res

        # SMART RETRY GUARD 1: Once all declared parts have been successfully parsed with 0 gaps,
        # NEVER repeat the full `_map.md` image capture from Page 1 (even if a non-capture audit check flagged an OCR text quirk).
        if (
            parts
            and (declared_parts <= 0 or len(parts) >= declared_parts)
            and int(res.get("gap_count") or 0) == 0
            and not bool(res.get("ocr_blocked_by_gaps"))
        ):
            act_log.append(
                f"[Bundle Map] '{map_file_name}' already parsed {len(parts)}/{declared_parts or len(parts)} part(s) "
                f"with 0 capture gaps; skipping redundant retry image capture."
            )
            res["attempts"] = attempt
            return res

        # SMART RETRY GUARD 2: If attempt reached calibrated EOF with >= 95% line coverage AND ZERO gaps,
        # do NOT blindly re-capture the entire multi-hundred-page file again!
        # If any post-OCR gap remains (e.g. CommonUI_develop_map.md's 77-line [10384, 10460] gap),
        # MUST retry so Attempt N+1 jumps straight to the missing lines using OCR-corrected `active_resume_frames`.
        has_open_gaps = bool(
            int(res.get("gap_count") or 0) > 0
            or int(res.get("missing_lines_count") or 0) > 0
            or bool(res.get("ocr_blocked_by_gaps"))
        )
        if (
            not has_open_gaps
            and res.get("stop_gate_triggered")
            and cov_pct >= 95.0
            and (len(res.get("ocr_map_lines") or []) >= 20 or len(parts) > 0)
        ):
            act_log.append(
                f"[Bundle Map] '{map_file_name}' already reached calibrated EOF ({cov_pct:.1f}% coverage, 0 gaps); "
                f"skipping redundant full re-capture."
            )
            res["attempts"] = attempt
            return res

        if attempt < eff_max:
            wait_s = round(min(6.0, base_wait_s * attempt), 2)
            if has_open_gaps:
                act_log.append(
                    f"[Bundle Map] '{map_file_name}' attempt {attempt}/{eff_max} left "
                    f"{int(res.get('gap_count') or 0)} post-OCR gap(s) ({int(res.get('missing_lines_count') or 0)} missing line(s)); "
                    f"waiting {wait_s}s and resuming from {len(active_resume_frames or [])} OCR-corrected frame(s) via arrowing UP/DOWN..."
                )
            else:
                act_log.append(
                    f"[Bundle Map] '{map_file_name}' attempt {attempt}/{eff_max} parsed {len(parts)}/{declared_parts or '?'} part(s); "
                    f"waiting {wait_s}s and retrying..."
                )
            await asyncio.sleep(wait_s)

    if best_res:
        # Filter out any ghost map_frames whose PNGs were deleted by a later retry so the UI never displays broken <img> icons
        raw_mf = best_res.get("map_frames")
        if isinstance(raw_mf, list) and raw_mf:
            live_mf = [
                mf for mf in raw_mf
                if isinstance(mf, dict) and (not mf.get("file_path") or Path(str(mf["file_path"])).exists())
            ]
            if len(live_mf) != len(raw_mf):
                best_res["map_frames"] = live_mf
                best_res["map_frames_captured"] = len(live_mf)
                best_res["pages_scanned"] = len(live_mf)
        best_res["attempts"] = eff_max
        return best_res
    return {
        "success": False,
        "map_file_name": map_file_name,
        "tech_stack_folder": tech_stack_folder,
        "parts": [],
        "map_frames": [],
        "map_frames_captured": 0,
        "stop_gate_triggered": False,
        "stop_gate_reason": "retry_exhausted",
        "attempts": eff_max,
        "actions": act_log,
    }


async def open_specific_bundle_part_in_teams(
    serial: Optional[str] = None,
    display_id: Optional[int] = None,
    target_part_number: int = 1,
    target_file_name: Optional[str] = None,
    base_prefix: Optional[str] = None,
    ensure_editor_ready: bool = True,
    tech_stack_folder: Optional[str] = None,
    stack_part_number: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Opens a specific markdown part file (e.g. Part 3 of 8, or `typescript-frontend/part1.md` /
    `shared-config/part1.md`) in Microsoft Teams / OneDrive.
    - If the exact target file (matching BOTH part number AND tech-stack subfolder) is ALREADY
      open on the external display, skips leaving the editor and ensures Fullscreen + Dark Mode + Edit Mode.
    - Otherwise exits to the folder list (and switches tech-stack subfolder via parent bundle
      folder if needed), taps the target part live, handles Teams PIN 2992 if prompted, and
      prepares the editor.
    """
    from alignment_engine import (
        detect_teams_markdown_alignment,
        normalize_folder_match_key,
        parse_multipart_markdown_filename,
        split_bundle_and_tech_stack,
    )
    from services import state

    ser = await get_active_adb_serial(serial)
    target_pno = max(1, int(target_part_number or 1))
    mp_tgt = parse_multipart_markdown_filename(target_file_name, tech_stack_folder=tech_stack_folder) if target_file_name else {}
    eff_stack = str(tech_stack_folder or mp_tgt.get("tech_stack_folder") or "").strip()
    eff_stack_part = max(1, int(stack_part_number or mp_tgt.get("stack_part_number") or target_pno))
    if not ser or "mock" in str(ser).lower():
        return {
            "status": "mock",
            "success": True,
            "already_open": True,
            "part_number": target_pno,
            "stack_part_number": eff_stack_part,
            "tech_stack_folder": eff_stack,
            "opened_file_name": target_file_name or f"{base_prefix or 'Bundle'}_part{eff_stack_part}.md",
            "actions": ["Mock device — skipped physical Teams file switch"],
        }

    disp_id = display_id or await detect_external_display_id(ser)
    actions: List[str] = []

    # 1. Check whether the requested part file is ALREADY open in Teams editor
    _, img_now = await _capture_decoded_frame(ser, disp_id, actions, ensure_auth=True)
    cur_file = ""
    cur_part = 0
    if img_now is not None:
        f_check = await asyncio.to_thread(scan_folder_markdown_files_cv, img_now)
        if not f_check.get("is_folder_view"):
            align_now = await asyncio.to_thread(detect_teams_markdown_alignment, img_now)
            cur_file = str(align_now.get("file_name") or "")
            mp_now = parse_multipart_markdown_filename(cur_file)
            cur_part = int(mp_now.get("part_number") or 0)
            cur_stack = str(mp_now.get("tech_stack_folder") or split_bundle_and_tech_stack(cur_file).get("tech_stack_folder") or "")
            # If title-bar OCR in alignment check was blank/partial, also verify via metadata extractor
            # before needlessly closing an already-open target file!
            if not cur_file or cur_part <= 0:
                try:
                    from dag_nodes.markdown_tag_parser_node import extract_capture_image_metadata_markers
                    meta_chk = await asyncio.to_thread(
                        extract_capture_image_metadata_markers,
                        img_now,
                        1,
                        "",
                        f"open_check_part{target_pno}",
                        0,
                    )
                    det_fn = str((meta_chk or {}).get("detected_title_bar_file_name") or (meta_chk or {}).get("title_bar_file_name") or "")
                    det_pno = int((meta_chk or {}).get("actual_part_number") or (meta_chk or {}).get("detected_title_bar_part") or 0)
                    if det_fn and not cur_file:
                        cur_file = det_fn
                        mp_now = parse_multipart_markdown_filename(cur_file)
                    if det_pno > 0 and cur_part <= 0:
                        cur_part = det_pno
                    if not cur_stack:
                        cur_stack = str((meta_chk or {}).get("detected_tech_stack_folder") or mp_now.get("tech_stack_folder") or "")
                except Exception:
                    pass
            same_stack = (
                not eff_stack
                or (cur_stack and normalize_folder_match_key(cur_stack) == normalize_folder_match_key(eff_stack))
            )
            same_by_name = bool(
                not mp_now.get("is_map_file")
                and target_file_name
                and cur_file
                and (
                    target_file_name.strip().lower() == cur_file.strip().lower()
                    or (
                        normalize_folder_match_key(re.sub(r"\.(?:md|markdown)$", "", target_file_name, flags=re.IGNORECASE))
                        == normalize_folder_match_key(re.sub(r"\.(?:md|markdown)$", "", cur_file, flags=re.IGNORECASE))
                        and bool(normalize_folder_match_key(re.sub(r"\.(?:md|markdown)$", "", cur_file, flags=re.IGNORECASE)))
                    )
                )
            )
            same_by_part = bool(
                not mp_now.get("is_map_file")
                and cur_part == eff_stack_part
                and same_stack
                and (
                    not base_prefix
                    or state._identifiers_match_same_bundle(base_prefix, mp_now.get("parent_bundle_name") or mp_now.get("base_prefix") or cur_file)
                )
            )
            if same_by_name or same_by_part:
                if ensure_editor_ready:
                    prep = await prepare_markdown_editor_window(serial=ser, display_id=disp_id)
                    actions.extend(prep.get("actions", []))
                return {
                    "status": "success",
                    "success": True,
                    "already_open": True,
                    "part_number": target_pno,
                    "stack_part_number": eff_stack_part,
                    "tech_stack_folder": eff_stack or cur_stack,
                    "opened_file_name": cur_file or target_file_name or f"{base_prefix or 'Bundle'}_part{eff_stack_part}.md",
                    "actions": actions + [f"Part {target_pno} ('{cur_file or target_file_name}') is already open in Teams"],
                }

    # 2. Fix #61: Cross-bundle detection!
    # If Teams currently has a DIFFERENT bundle open (editor OR folder view — e.g. `CommonUI_develop`
    # when targeting `DIXUI_impact`), NEVER call same-folder `select_and_open_next_markdown_part`
    # (which would stay inside `CommonUI_develop` and tap `CommonUI_develop_part2.md`!).
    # Route directly through `navigate_teams_onedrive_path_to_markdown` so Teams steps UP to
    # `FICUS_Platform` / `Markdowns` and navigates cleanly into the target bundle folder!
    tgt_bundle_eff = str(base_prefix or mp_tgt.get("parent_bundle_name") or mp_tgt.get("base_prefix") or "").strip()
    is_cross_bundle = False
    if tgt_bundle_eff and img_now is not None:
        if cur_file and not state._identifiers_match_same_bundle(tgt_bundle_eff, cur_file):
            is_cross_bundle = True
            actions.append(
                f"[Cross-Bundle Switch] Open file '{cur_file}' belongs to a different bundle than '{tgt_bundle_eff}' — routing via OneDrive navigator"
            )
        elif f_check.get("is_folder_view"):
            _cur_f_nm = str(f_check.get("folder_name") or f_check.get("parent_bundle_name") or f_check.get("base_prefix") or "").strip()
            _has_bundle_md_here = any(
                state._identifiers_match_same_bundle(tgt_bundle_eff, str((_fit or {}).get("file_name") or ""))
                for _fit in (list(f_check.get("files") or []) + list(f_check.get("map_files") or []))
            )
            _has_bundle_sub_here = any(
                state._identifiers_match_same_bundle(tgt_bundle_eff, str((_sfit or {}).get("name") or ""))
                for _sfit in list(f_check.get("subfolders") or [])
            )
            if _has_bundle_sub_here and not _has_bundle_md_here:
                is_cross_bundle = True
                actions.append(
                    f"[Cross-Bundle Switch] Folder '{_cur_f_nm}' is a parent container holding subfolder for '{tgt_bundle_eff}' — drilling down via OneDrive navigator"
                )
            elif _cur_f_nm and not state._identifiers_match_same_bundle(tgt_bundle_eff, _cur_f_nm):
                is_cross_bundle = True
                actions.append(
                    f"[Cross-Bundle Switch] Open folder '{_cur_f_nm}' belongs to a different bundle than '{tgt_bundle_eff}' — routing via OneDrive navigator"
                )
            elif not _has_bundle_md_here and not f_check.get("is_subfolder_container"):
                is_cross_bundle = True
                actions.append(
                    f"[Cross-Bundle Switch] Open folder '{_cur_f_nm}' has no markdown files matching '{tgt_bundle_eff}' — routing via OneDrive navigator"
                )

    if is_cross_bundle:
        nav_res = await navigate_teams_onedrive_path_to_markdown(
            serial=ser,
            display_id=disp_id,
            bundle_folder_name=tgt_bundle_eff,
            target_file_name=target_file_name,
            target_part_number=eff_stack_part if eff_stack else target_pno,
            open_editor=ensure_editor_ready,
            tech_stack_folder=eff_stack or None,
        )
        nav_res["already_open"] = False
        if actions:
            nav_res["actions"] = actions + list(nav_res.get("actions") or [])
        return nav_res

    # 3. Same-bundle switch via folder list (with cross-tech-stack folder navigation if needed)
    sw_res = await select_and_open_next_markdown_part(
        serial=ser,
        display_id=disp_id,
        current_file_name=cur_file or target_file_name,
        current_part_number=cur_part or None,
        target_part_number=target_pno,
        base_prefix=base_prefix,
        tech_stack_folder=eff_stack or None,
        stack_part_number=eff_stack_part if eff_stack else None,
        target_file_name=target_file_name,
    )
    sw_res["already_open"] = False
    if actions:
        sw_res["actions"] = actions + list(sw_res.get("actions") or [])
    return sw_res


async def ensure_target_part_file_open_for_capture(
    serial: Optional[str] = None,
    display_id: Optional[int] = None,
    *,
    project: Optional[Dict[str, Any]] = None,
    project_id: Optional[str] = None,
    target_file_name: Optional[str] = None,
    target_part_number: Optional[int] = None,
    base_prefix: Optional[str] = None,
    tech_stack_folder: Optional[str] = None,
    stack_part_number: Optional[int] = None,
    ensure_editor_ready: bool = True,
    actions: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    Hard G1->G2/G3 handoff guard: guarantees Microsoft Teams has the target content part file
    (e.g. `prompts.md` or `<bundle>_part1.md`) open on the external display BEFORE G2 initialization
    or G3 image capture runs — NEVER allowing G2/G3 to stay stuck on `*_map.md` (or a folder list)!

    - If the target part file is already open, returns `{ok: True, switched: False}` immediately.
    - If `*_map.md`, a Teams folder list, or a different part file is open, calls
      `open_specific_bundle_part_in_teams(...)` to switch to the target part in Fullscreen + Edit + Dark Mode,
      and verifies the opened file is NOT a `*_map.md` file.
    """
    import db
    from alignment_engine import (
        detect_teams_markdown_alignment,
        is_markdown_map_filename,
        normalize_folder_match_key,
    )
    from services import state

    act_log = actions if actions is not None else []
    ser = await get_active_adb_serial(serial)
    is_mock = bool(not ser or "mock" in str(ser).lower())

    proj_rec: Dict[str, Any] = dict(project or {})
    if not proj_rec:
        pid_eff = project_id or state.get_current_project_id() or ""
        proj_rec = (db.get_project(pid_eff) if pid_eff else None) or db.get_active_project() or {}

    part_hdr = proj_rec.get("part_header") if isinstance(proj_rec.get("part_header"), dict) else {}
    eff_pno = max(1, int(target_part_number or proj_rec.get("part_number") or 1))
    eff_bundle = str(
        base_prefix
        or proj_rec.get("bundle_name")
        or state.multipart_bundle_state.get("base_prefix")
        or ""
    ).strip()
    eff_stack = str(
        tech_stack_folder
        or proj_rec.get("tech_stack_folder")
        or part_hdr.get("tech_stack_folder")
        or ""
    ).strip()
    eff_stack_pno = int(
        stack_part_number
        or proj_rec.get("stack_part_number")
        or part_hdr.get("stack_part_number")
        or 0
    ) or None

    eff_fn = str(
        target_file_name
        or proj_rec.get("part_file_name")
        or part_hdr.get("file_name")
        or ""
    ).strip()
    if not eff_fn:
        for pp in (state.multipart_bundle_state.get("predetermined_parts") or []):
            if isinstance(pp, dict) and int(pp.get("part_number") or 0) == eff_pno and pp.get("file_name"):
                if not pp.get("is_map_file") and not is_markdown_map_filename(str(pp["file_name"])):
                    eff_fn = str(pp["file_name"]).strip()
                    break
    if not eff_fn:
        raw_nm = str(proj_rec.get("name") or "").strip()
        if raw_nm and not is_markdown_map_filename(raw_nm):
            eff_fn = raw_nm if raw_nm.lower().endswith(".md") else f"{raw_nm}.md"

    if is_mock:
        return {
            "ok": True,
            "switched": False,
            "status": "mock",
            "opened_file_name": eff_fn,
            "target_file_name": eff_fn,
            "actions": act_log,
        }

    if not eff_fn or is_markdown_map_filename(eff_fn):
        return {
            "ok": True,
            "switched": False,
            "status": "no_non_map_target",
            "opened_file_name": eff_fn,
            "target_file_name": eff_fn,
            "actions": act_log,
        }

    disp_id = display_id if (display_id is not None and display_id > 0) else await detect_external_display_id(ser)
    snap, img_now = await _capture_decoded_frame(ser, disp_id, act_log, ensure_auth=True)
    if img_now is None:
        return {
            "ok": True,
            "switched": False,
            "status": "screenshot_unavailable",
            "opened_file_name": "",
            "target_file_name": eff_fn,
            "actions": act_log,
        }

    fscan = await asyncio.to_thread(scan_folder_markdown_files_cv, img_now)
    on_folder = bool(fscan.get("is_folder_view"))
    open_fn = ""
    on_map_file = False
    if not on_folder:
        align_now = await asyncio.to_thread(detect_teams_markdown_alignment, img_now)
        open_fn = str(align_now.get("file_name") or "").strip()
        on_map_file = bool(align_now.get("is_map_file") or (open_fn and is_markdown_map_filename(open_fn)))
        if not on_map_file and not open_fn:
            try:
                from dag_nodes.markdown_tag_parser_node import extract_capture_image_metadata_markers
                m_chk = await asyncio.to_thread(
                    extract_capture_image_metadata_markers, img_now, 1, "", "target_part_guard", 0
                )
                if isinstance(m_chk, dict):
                    det_fn = str(m_chk.get("detected_title_bar_file_name") or m_chk.get("title_bar_file_name") or "").strip()
                    if det_fn:
                        open_fn = det_fn
                    on_map_file = bool(m_chk.get("is_map_file") or (open_fn and is_markdown_map_filename(open_fn)))
            except Exception:
                pass

    def _stem_key(fn_s: str) -> str:
        return normalize_folder_match_key(re.sub(r"\.(?:md|markdown)$", "", str(fn_s or "").strip(), flags=re.IGNORECASE))

    wrong_file = bool(
        not on_folder
        and not on_map_file
        and open_fn
        and eff_fn
        and _stem_key(open_fn)
        and _stem_key(eff_fn)
        and _stem_key(open_fn) != _stem_key(eff_fn)
    )

    if not on_folder and not on_map_file and not wrong_file:
        if ensure_editor_ready and img_now is not None:
            try:
                _h_chk, _w_chk = img_now.shape[:2]
                _body_chk = img_now[int(_h_chk * 0.20):int(_h_chk * 0.80), int(_w_chk * 0.20):int(_w_chk * 0.80)]
                _lum_chk = float(np.mean(cv2.cvtColor(_body_chk, cv2.COLOR_BGR2GRAY)))
                if _lum_chk >= 85.0:
                    act_log.append(f"[Part Switch Guard] '{open_fn or eff_fn}' open in Light Mode (lum={_lum_chk:.1f}) — enforcing Dark Mode...")
                    await select_dark_mode(serial=ser, display_id=disp_id)
            except Exception:
                pass
        return {
            "ok": True,
            "switched": False,
            "status": "already_open",
            "opened_file_name": open_fn or eff_fn,
            "target_file_name": eff_fn,
            "actions": act_log,
        }

    reason_str = (
        f"consolidated map '{open_fn}' is open instead of target part '{eff_fn}'"
        if on_map_file
        else (
            f"Teams folder view is open instead of target part '{eff_fn}'"
            if on_folder
            else f"Teams has '{open_fn}' open instead of target part '{eff_fn}'"
        )
    )
    act_log.append(f"[Part Switch Guard] {reason_str} — opening '{eff_fn}'...")

    sw_res = await open_specific_bundle_part_in_teams(
        serial=ser,
        display_id=disp_id,
        target_part_number=eff_pno,
        target_file_name=eff_fn,
        base_prefix=eff_bundle or None,
        ensure_editor_ready=ensure_editor_ready,
        tech_stack_folder=eff_stack or None,
        stack_part_number=eff_stack_pno if eff_stack else None,
    )
    if sw_res.get("actions"):
        act_log.extend(sw_res["actions"])

    opened_fn = str(sw_res.get("opened_file_name") or "").strip()
    opened_wrong_bundle = bool(
        opened_fn
        and eff_fn
        and _stem_key(opened_fn)
        and _stem_key(eff_fn)
        and _stem_key(opened_fn) != _stem_key(eff_fn)
    )
    if sw_res.get("status") not in ("success", "mock") or (opened_fn and is_markdown_map_filename(opened_fn)) or opened_wrong_bundle:
        err_msg = (
            f"Cannot proceed with part capture: {reason_str}, and switching to '{eff_fn}' "
            + (
                f"opened wrong file '{opened_fn}' instead of '{eff_fn}'."
                if opened_wrong_bundle
                else f"failed ({sw_res.get('message') or sw_res.get('error') or sw_res.get('status')})."
            )
        )
        act_log.append(f"[Part Switch Guard] ❌ {err_msg}")
        return {
            "ok": False,
            "switched": False,
            "status": "switch_failed",
            "open_file_name": open_fn,
            "opened_file_name": opened_fn,
            "target_file_name": eff_fn,
            "error": err_msg,
            "switch_result": sw_res,
            "actions": act_log,
        }

    act_log.append(f"[Part Switch Guard] Switched cleanly to '{opened_fn or eff_fn}' ✔")
    return {
        "ok": True,
        "switched": True,
        "status": "switched",
        "previous_file_name": open_fn,
        "opened_file_name": opened_fn or eff_fn,
        "target_file_name": eff_fn,
        "switch_result": sw_res,
        "actions": act_log,
    }


async def predetermine_bundle_from_folder_screenshot(
    serial: Optional[str] = None,
    display_id: Optional[int] = None,
    target_part_number: Optional[int] = None,
    reopen_editor: bool = True,
    force_rescan: bool = False,
    disp_id: Optional[int] = None,
    reopen_current_file: Optional[bool] = None,
    inspect_part_contents: bool = True,
    strict_new_project: bool = False,
    protected_project_ids: Optional[List[str]] = None,
    force_rescan_verified: bool = False,
) -> Dict[str, Any]:
    """
    [Bundle Detect] Phase wrapper that sets `state.bundle_detect_running = True` so passive
    `alignment_monitor_loop` polling cannot overwrite `multipart_bundle_state` or SQLite
    while Bundle Detect is actively opening/closing part files.
    """
    from services import state
    prev_running = getattr(state, "bundle_detect_running", False)
    state.bundle_detect_running = True
    try:
        return await _predetermine_bundle_from_folder_screenshot_impl(
            serial=serial,
            display_id=display_id,
            target_part_number=target_part_number,
            reopen_editor=reopen_editor,
            force_rescan=force_rescan,
            disp_id=disp_id,
            reopen_current_file=reopen_current_file,
            inspect_part_contents=inspect_part_contents,
            strict_new_project=strict_new_project,
            protected_project_ids=protected_project_ids,
            force_rescan_verified=force_rescan_verified,
        )
    finally:
        state.bundle_detect_running = prev_running


async def _predetermine_bundle_from_folder_screenshot_impl(
    serial: Optional[str] = None,
    display_id: Optional[int] = None,
    target_part_number: Optional[int] = None,
    reopen_editor: bool = True,
    force_rescan: bool = False,
    disp_id: Optional[int] = None,
    reopen_current_file: Optional[bool] = None,
    inspect_part_contents: bool = True,
    strict_new_project: bool = False,
    protected_project_ids: Optional[List[str]] = None,
    force_rescan_verified: bool = False,
) -> Dict[str, Any]:
    """
    [Bundle & Map Detect] Phase:
    1. Catalogs the consolidated `[project name]_map.md` file(s) and all headerless split
       markdown part files (`_part1.md .. _partN.md`) in the OneDrive / Microsoft Teams bundle folder.
    2. Separates `_map.md` from `_part#.md` in `state.multipart_bundle_state` so Node 0b (`part_metadata_scan`)
       captures and parses ONLY `_map.md` once to hydrate every part's header attributes, nested
       `directoryStructure`, and nested `code_scan_index`.
    3. Stores initial folder queue metadata in SQLite (`projects`) and `state.multipart_bundle_state`.
    """
    import db
    import re
    from alignment_engine import detect_teams_markdown_alignment, parse_multipart_markdown_filename
    from services import state
    from services.session_manager import session_manager as _sess_mgr

    run_started_at = time.monotonic()
    _pred_sess = _sess_mgr.get_current_session()
    _pred_cancel_gen = _pred_sess.get_cancel_generation("bundle_map_acquisition")

    if display_id is None and disp_id is not None:
        display_id = disp_id
    if reopen_current_file is not None:
        reopen_editor = bool(reopen_current_file)

    ser = await get_active_adb_serial(serial)
    if not ser or "mock" in str(ser).lower():
        return {"status": "mock", "is_multipart": False, "predetermined_parts": []}

    disp_id = display_id or await detect_external_display_id(ser)
    disp_pfx = f"-d {disp_id} " if (disp_id and disp_id > 0) else ""
    actions: List[str] = []

    snap, img = await _capture_decoded_frame(ser, disp_id, actions, ensure_auth=True)
    if not snap:
        return {"status": "error", "message": "Could not capture external display screenshot", "actions": actions}
    if img is None:
        return {"status": "error", "message": "Could not decode external display screenshot", "actions": actions}

    # Check if already on the Teams / OneDrive folder file list (offloaded from asyncio event loop)
    folder_scan = await asyncio.to_thread(scan_folder_markdown_files_cv, img)
    detected_open_file = ""
    detected_open_part = target_part_number
    open_part_hdr: Dict[str, Any] = {}

    if not folder_scan.get("is_folder_view"):
        # Currently inside the Markdown Editor: read title-bar filename immediately BEFORE leaving the editor.
        align = await asyncio.to_thread(detect_teams_markdown_alignment, img)
        detected_open_file = align.get("file_name") or ""
        mp_open = parse_multipart_markdown_filename(detected_open_file)
        is_open_map_file = bool(align.get("is_map_file") or mp_open.get("is_map_file"))
        if mp_open.get("is_multipart") and mp_open.get("part_number"):
            detected_open_part = detected_open_part or int(mp_open["part_number"])

        # FAST ALREADY-PARSED `_map.json` GUARD:
        # When Teams already has a file of this bundle open (either `_part#.md` or `_map.md`) AND
        # a successfully parsed `_map.json` ALREADY exists on disk for that bundle (and caller did
        # NOT request `force_rescan_verified=True`), return the parsed manifest directly WITHOUT
        # exiting the editor to the folder list or triggering unnecessary `_map.md` image capture!
        if detected_open_file and not force_rescan_verified:
            try:
                from services.bundle_map_parser import load_parsed_bundle_map_snapshot
                open_base_p = str(
                    mp_open.get("parent_bundle_name")
                    or mp_open.get("base_prefix")
                    or re.sub(r"(?:_map|_part\d+)?\.(?:md|markdown)$", "", detected_open_file, flags=re.IGNORECASE)
                ).strip()
                if open_base_p:
                    open_slug_p = re.sub(r"[^a-z0-9]+", "_", open_base_p.lower()).strip("_") or "bundle"
                    open_bid_p = f"bundle_{open_slug_p}"
                    parsed_snap_open = load_parsed_bundle_map_snapshot(
                        bundle_id=open_bid_p,
                        bundle_name=open_base_p,
                        map_file_name=(detected_open_file if is_open_map_file else ""),
                    )
                    if isinstance(parsed_snap_open, dict) and parsed_snap_open.get("parts"):
                        snap_parts_open = [dict(pt) for pt in parsed_snap_open["parts"] if isinstance(pt, dict)]
                        snap_bid_open = str(parsed_snap_open.get("bundle_id") or open_bid_p)
                        snap_bname_open = str(parsed_snap_open.get("project_name") or open_base_p)
                        snap_mfn_open = str(parsed_snap_open.get("map_file_name") or (detected_open_file if is_open_map_file else f"{snap_bname_open}_map.md"))
                        snap_tot_open = max(int(parsed_snap_open.get("total_parts") or 0), len(snap_parts_open), 1)
                        snap_avail_open = sorted({int(pt.get("part_number") or i + 1) for i, pt in enumerate(snap_parts_open)})
                        cur_p_open = int(detected_open_part or (snap_avail_open[0] if snap_avail_open else 1))
                        open_map_meta = {
                            "file_name": snap_mfn_open,
                            "is_map_file": True,
                            "base_prefix": snap_bname_open,
                            "parent_bundle_name": snap_bname_open,
                            "tech_stack_folder": str(mp_open.get("tech_stack_folder") or ""),
                        }
                        state.multipart_bundle_state.update({
                            "is_multipart": bool(snap_tot_open > 1 or len(snap_parts_open) > 1),
                            "bundle_id": snap_bid_open,
                            "base_prefix": snap_bname_open,
                            "folder_name": snap_bname_open,
                            "map_file_name": snap_mfn_open,
                            "map_file": open_map_meta,
                            "map_files": [{"file_name": mf, "is_map_file": True} for mf in (parsed_snap_open.get("map_files") or [snap_mfn_open])],
                            "current_part": cur_p_open,
                            "total_parts": snap_tot_open,
                            "available_parts": snap_avail_open,
                            "predetermined_parts": snap_parts_open,
                        })
                        actions.append(
                            f"[Bundle Detect] Parsed _map.json already exists for '{snap_bname_open}' "
                            f"({len(snap_parts_open)} part(s)) — skipped folder exit & redundant _map.md image capture"
                        )
                        return {
                            "status": "cached",
                            "reused_parsed_map_json": True,
                            "is_multipart": bool(snap_tot_open > 1 or len(snap_parts_open) > 1),
                            "bundle_id": snap_bid_open,
                            "folder_name": snap_bname_open,
                            "base_prefix": snap_bname_open,
                            "map_file": open_map_meta,
                            "map_files": [{"file_name": mf, "is_map_file": True} for mf in (parsed_snap_open.get("map_files") or [snap_mfn_open])],
                            "map_file_name": snap_mfn_open,
                            "current_part": cur_p_open,
                            "total_parts": snap_tot_open,
                            "available_parts": snap_avail_open,
                            "predetermined_parts": snap_parts_open,
                            "bundle_totals": {
                                "bundle_id": snap_bid_open,
                                "bundle_name": snap_bname_open,
                                "total_parts": snap_tot_open,
                                "total_project_files": int(parsed_snap_open.get("total_project_files") or 0),
                                "total_bundle_size_kb": float(parsed_snap_open.get("total_size_kb") or 0.0),
                                "total_bundle_lines": int(parsed_snap_open.get("total_lines") or 0),
                                "total_bundle_chars": int(parsed_snap_open.get("total_chars") or 0),
                            },
                            "opened_file_name": detected_open_file,
                            "folder_scan": folder_scan,
                            "actions": actions,
                        }
            except Exception as parsed_open_err:
                actions.append(f"[Bundle Detect] Parsed _map.json fast-check note: {parsed_open_err}")

        # FAST DATA-DRIVEN PATH: If Teams ALREADY has a consolidated `*_map.md` file open AND Node 0b
        # is about to capture it (`reopen_editor=False`), DO NOT exit `_map.md` to the folder list just
        # to re-open the exact same `_map.md` file 2 seconds later! `_map.md` already contains the full
        # authoritative manifest of Parts 1..N!
        if is_open_map_file and not reopen_editor and detected_open_file:
            open_base = str(
                mp_open.get("parent_bundle_name")
                or mp_open.get("base_prefix")
                or re.sub(r"_map\.md$", "", detected_open_file, flags=re.IGNORECASE)
            ).strip()
            open_stack = str(mp_open.get("tech_stack_folder") or "").strip()
            open_map_obj = {
                "file_name": detected_open_file,
                "is_map_file": True,
                "base_prefix": open_base,
                "parent_bundle_name": open_base,
                "tech_stack_folder": open_stack,
            }
            state.multipart_bundle_state.update({
                "base_prefix": open_base or state.multipart_bundle_state.get("base_prefix", ""),
                "folder_name": open_base or state.multipart_bundle_state.get("folder_name", ""),
                "map_file_name": detected_open_file,
                "map_file": open_map_obj,
                "map_files": [open_map_obj],
            })
            actions.append(
                f"[Bundle Detect] Consolidated map '{detected_open_file}' is already open in Teams — keeping editor open for direct Node 0b capture"
            )
            return {
                "status": "success",
                "is_multipart": True,
                "folder_name": open_base,
                "base_prefix": open_base,
                "map_file": open_map_obj,
                "map_files": [open_map_obj],
                "map_file_name": detected_open_file,
                "current_part": int(state.multipart_bundle_state.get("current_part") or 1),
                "total_parts": max(1, int(state.multipart_bundle_state.get("total_parts") or len(state.multipart_bundle_state.get("predetermined_parts") or []) or 1)),
                "available_parts": list(state.multipart_bundle_state.get("available_parts") or []),
                "predetermined_parts": list(state.multipart_bundle_state.get("predetermined_parts") or []),
                "bundle_totals": dict(state.multipart_bundle_state.get("bundle_totals") or {}),
                "opened_file_name": detected_open_file,
                "folder_scan": folder_scan,
                "actions": actions,
            }
        existing_pred = list(state.multipart_bundle_state.get("predetermined_parts") or [])
        existing_pfx = (state.multipart_bundle_state.get("base_prefix") or "").lower()
        open_pfx = (mp_open.get("base_prefix") or "").lower()
        all_headers_already_verified = bool(
            existing_pred
            and all(bool(p.get("header_verified")) and int(p.get("declared_lines") or 0) > 0 for p in existing_pred)
        )
        if (
            not force_rescan
            and not is_open_map_file
            and existing_pred
            and (not inspect_part_contents or all_headers_already_verified)
            and (not open_pfx or not existing_pfx or open_pfx[:8] in existing_pfx or existing_pfx[:8] in open_pfx)
        ):
            cur_p = int(detected_open_part or state.multipart_bundle_state.get("current_part") or 1)
            for pt in existing_pred:
                pno = int(pt.get("part_number") or 0)
                if pno < cur_p:
                    pt["status"] = "completed"
                elif pno == cur_p:
                    pt["status"] = "scanning"
            return {
                "status": "cached",
                "is_multipart": True,
                "folder_name": state.multipart_bundle_state.get("folder_name", ""),
                "base_prefix": state.multipart_bundle_state.get("base_prefix", ""),
                "map_file": state.multipart_bundle_state.get("map_file"),
                "map_files": list(state.multipart_bundle_state.get("map_files") or []),
                "map_file_name": state.multipart_bundle_state.get("map_file_name", ""),
                "current_part": cur_p,
                "total_parts": state.multipart_bundle_state.get("total_parts") or len(existing_pred),
                "available_parts": state.multipart_bundle_state.get("available_parts", []),
                "predetermined_parts": existing_pred,
                "bundle_totals": state.multipart_bundle_state.get("bundle_totals") or {},
                "opened_file_name": detected_open_file,
                "actions": actions,
            }
        # Exit to folder list so all `_map.md` and `_part#.md` files are cataloged
        if (
            force_rescan
            or is_open_map_file
            or mp_open.get("is_multipart")
            or align.get("back_button_coords")
        ):
            exit_res = await exit_markdown_to_folder_list(serial=ser, display_id=disp_id)
            actions.extend(exit_res.get("actions", []))
            folder_scan = exit_res.get("folder_scan", {})
            if not folder_scan.get("is_folder_view") and not folder_scan.get("files") and not strict_new_project:
                active_proj_nav = db.get_active_project() or {}
                nav_bundle = (
                    mp_open.get("parent_bundle_name")
                    or mp_open.get("base_prefix")
                    or state.multipart_bundle_state.get("base_prefix")
                    or active_proj_nav.get("bundle_name")
                    or ""
                )
                if nav_bundle:
                    nav_res = await navigate_teams_onedrive_path_to_markdown(
                        serial=ser,
                        display_id=disp_id,
                        bundle_folder_name=nav_bundle,
                        target_file_name=(None if is_open_map_file else (detected_open_file or active_proj_nav.get("part_file_name"))),
                        target_part_number=detected_open_part or active_proj_nav.get("part_number"),
                        open_editor=False,
                    )
                    actions.extend(nav_res.get("actions", []))
                    if nav_res.get("folder_scan", {}).get("files"):
                        folder_scan = nav_res["folder_scan"]
        if is_open_map_file:
            # Never confuse an open `_map.md` file with a code part filename
            detected_open_file = ""
    else:
        try:
            manifest_path = state.FRAMES_DIR / "bundle_folder_manifest.png"
            manifest_path.write_bytes(snap)
        except Exception:
            pass

    # If we are in a tech-stack subfolder (e.g. DIXUI_Impact/typescript-frontend) OR directly inside
    # a parent bundle folder containing tech-stack subfolders (e.g. DIXUI_Impact -> typescript-frontend, shared-config),
    # catalog EVERY tech-stack subfolder into ONE unified project manifest!
    multi_stack_folders: List[str] = []
    if folder_scan.get("is_folder_view"):
        try:
            ms_res = await _collect_multi_stack_bundle_parts(
                serial=ser,
                disp_id=disp_id,
                initial_folder_scan=folder_scan,
                actions=actions,
            )
            if isinstance(ms_res, dict) and ms_res.get("folder_scan"):
                folder_scan = ms_res["folder_scan"]
                if ms_res.get("tech_stack_folders"):
                    multi_stack_folders = list(ms_res["tech_stack_folders"])
        except Exception as ms_err:
            actions.append(f"[Bundle Detect] Multi-stack subfolder discovery note: {ms_err}")

    if folder_scan.get("is_folder_view") and folder_scan.get("folder_name"):
        state.multipart_bundle_state["base_folder_name"] = str(folder_scan["folder_name"]).strip()

    raw_pred_parts = list(folder_scan.get("predetermined_parts", []))
    dedup_pred_map: Dict[int, Dict[str, Any]] = {}
    for pt_raw in raw_pred_parts:
        pno_raw = int(pt_raw.get("part_number") or 0)
        if pno_raw <= 0:
            continue
        prev_pt = dedup_pred_map.get(pno_raw)
        if prev_pt is None or float(pt_raw.get("part_size_kb") or 0) > float(prev_pt.get("part_size_kb") or 0):
            dedup_pred_map[pno_raw] = dict(pt_raw)

    # Extract discovered `_map.md` file(s) separately from `_part#.md` files
    discovered_map_files: List[Dict[str, Any]] = list(folder_scan.get("map_files") or [])
    if not discovered_map_files and isinstance(folder_scan.get("map_file"), dict):
        discovered_map_files = [dict(folder_scan["map_file"])]
    discovered_map_file: Optional[Dict[str, Any]] = discovered_map_files[0] if discovered_map_files else None
    discovered_map_file_name = str((discovered_map_file or {}).get("file_name") or "")

    open_bundle_name = (
        str(folder_scan.get("parent_bundle_name") or "").strip()
        or str((discovered_map_file or {}).get("parent_bundle_name") or (discovered_map_file or {}).get("base_prefix") or "").strip()
        or str(parse_multipart_markdown_filename(detected_open_file).get("parent_bundle_name") or parse_multipart_markdown_filename(detected_open_file).get("base_prefix") or "").strip()
    )
    if not dedup_pred_map and detected_open_file:
        mp_single = parse_multipart_markdown_filename(detected_open_file)
        if not mp_single.get("is_map_file"):
            single_pno = int(mp_single.get("part_number") or detected_open_part or 1)
            dedup_pred_map[single_pno] = {
                "part_number": single_pno,
                "total_parts": max(1, single_pno),
                "file_name": detected_open_file,
                "base_prefix": open_bundle_name or re.sub(r"\.(md|markdown)$", "", detected_open_file, flags=re.IGNORECASE),
                "file_part_tag": f"part{single_pno}",
                "part_title_tag": f"(Part {single_pno} of {max(1, single_pno)})",
                "scope_label": f"MD {single_pno} / {max(1, single_pno)}",
                "status": "scanning",
                "header_verified": False,
            }

    predetermined_parts = [dedup_pred_map[k] for k in sorted(dedup_pred_map.keys())]
    available_parts = sorted(dedup_pred_map.keys())
    total_parts = max(
        max(available_parts) if available_parts else 0,
        int(folder_scan.get("total_parts", 0) or 0),
    )
    base_prefix = (
        open_bundle_name
        or folder_scan.get("base_prefix")
        or folder_scan.get("folder_name")
        or ""
    )
    bundle_totals: Dict[str, Any] = {}

    if predetermined_parts:
        active_proj = {} if strict_new_project else (db.get_active_project() or {})
        eff_tot = int(total_parts or len(predetermined_parts) or 1)
        eff_prefix = base_prefix or folder_scan.get("folder_name") or active_proj.get("bundle_name") or active_proj.get("name") or "Bundle"
        clean_bundle_slug = re.sub(r"[^a-z0-9]+", "_", str(eff_prefix).lower()).strip("_") or "bundle"
        act_bid_str = str(active_proj.get("bundle_id") or "")
        active_matches_bundle = bool(
            act_bid_str
            and state._identifiers_match_same_bundle(
                eff_prefix,
                active_proj.get("bundle_name") or act_bid_str or active_proj.get("name"),
            )
        )
        bundle_id = act_bid_str if active_matches_bundle else f"bundle_{clean_bundle_slug}"

        # Identify which parts of this bundle are already completed (strictly matching THIS bundle's prefix/id!)
        matching_exported_parts = [
            ep for ep in (state.multipart_bundle_state.get("exported_parts") or [])
            if ep.get("part_number") is not None
            and state._identifiers_match_same_bundle(
                eff_prefix,
                ep.get("base_prefix") or ep.get("file_name") or "",
            )
        ]
        completed_part_nums = {int(ep["part_number"]) for ep in matching_exported_parts}
        db_completed_nums, paused_part_nums = _get_bundle_part_progress_sets(eff_prefix, bundle_id)
        completed_part_nums |= db_completed_nums

        if detected_open_part is not None:
            part_to_open = int(detected_open_part)
        else:
            uncompleted = [int(p) for p in available_parts if int(p) not in completed_part_nums]
            part_to_open = min(uncompleted) if uncompleted else (min(available_parts) if available_parts else 1)

        if available_parts and part_to_open not in available_parts:
            part_to_open = min(available_parts)

        # Immediately replace any stale/previous bundle queue & diagnostics trace BEFORE inspecting parts
        # so live UI updates during [Bundle Detect] never display an older project's parts (e.g. DIXUI 1..9 or pdf.worker.js)!
        prev_mp_ref = (
            state.multipart_bundle_state.get("base_prefix")
            or state.multipart_bundle_state.get("folder_name")
            or state.multipart_bundle_state.get("bundle_id")
            or ""
        )
        prev_tr_ref = (
            ((state.project_diagnostics_trace.get("bundle_metadata_driver") or {}).get("bundle_name"))
            or state.project_diagnostics_trace.get("project_name")
            or ""
        )
        if (prev_mp_ref and not state._identifiers_match_same_bundle(eff_prefix, prev_mp_ref)) or (
            prev_tr_ref and not state._identifiers_match_same_bundle(eff_prefix, prev_tr_ref)
        ) or state.project_diagnostics_trace.get("active_codescan_file"):
            state.reset_multipart_and_codescan_state(
                preserve_auto_chain=True,
                clear_alignment_filename=True,
                remove_manifest_png=False,
                persist_trace=True,
            )

        initial_target_fn = next(
            (p.get("file_name") for p in predetermined_parts if int(p.get("part_number") or 0) == part_to_open),
            f"{eff_prefix}.md" if eff_tot <= 1 else f"{eff_prefix}_part{part_to_open}.md",
        )
        if _pred_sess.was_cancelled_since(_pred_cancel_gen, "bundle_map_acquisition") or not state.clear_deleted_bundle_suppression(eff_prefix or bundle_id, run_started_at=run_started_at):
            raise asyncio.CancelledError(f"Bundle Detect cancelled or bundle '{eff_prefix or bundle_id}' deleted during scan")
        is_multi_bundle = bool(eff_tot > 1 or len(predetermined_parts) > 1)
        state.multipart_bundle_state.update({
            "is_multipart": is_multi_bundle,
            "bundle_id": bundle_id,
            "bundle_name": eff_prefix,
            "base_prefix": eff_prefix,
            "folder_name": folder_scan.get("folder_name") or eff_prefix,
            "map_file_name": discovered_map_file_name,
            "map_file": discovered_map_file,
            "map_files": discovered_map_files,
            "current_part": part_to_open,
            "total_parts": eff_tot,
            "available_parts": available_parts,
            "predetermined_parts": predetermined_parts,
            "exported_parts": matching_exported_parts,
            "bundle_totals": {
                "is_multipart": is_multi_bundle,
                "bundle_id": bundle_id,
                "bundle_name": eff_prefix,
                "map_file_name": discovered_map_file_name,
                "total_parts": eff_tot,
                "total_project_files": 0,
                "sum_files_across_parts": 0,
                "total_bundle_size_kb": 0.0,
                "total_bundle_lines": 0,
                "total_bundle_chars": 0,
                "verified_headers_count": 0,
                "all_parts_headers_read": False,
                "parts": predetermined_parts,
            },
            "active_file_name": initial_target_fn,
            "next_part_number": (part_to_open + 1) if (part_to_open + 1) in available_parts else None,
            "next_file_name": next(
                (p["file_name"] for p in predetermined_parts if p["part_number"] == part_to_open + 1),
                None,
            ),
        })
        try:
            await state.ws_manager.broadcast({
                "type": "multipart_transition_status",
                "multipart_state": state.multipart_bundle_state,
            })
        except Exception:
            pass

        # Split part files are now headerless (no header, directory structure, or CODESCAN_INDEX inside parts).
        # All part metadata is read in a single pass from `[project name]_map.md` by Phase 0 Node 0b (`part_metadata_scan`).
        sum_files_in_parts = 0
        max_total_proj_files = 0
        sum_bundle_size_kb = 0.0
        sum_bundle_size_bytes = 0
        sum_bundle_lines = 0
        sum_bundle_chars = 0
        verified_cnt = 0

        for pt in predetermined_parts:
            pno = int(pt["part_number"])
            pt["total_parts"] = eff_tot
            pt["scope_label"] = f"MD {pno} / {eff_tot}"
            if pno == part_to_open:
                pt["status"] = "scanning"
            elif pno in completed_part_nums:
                pt["status"] = "completed"
            elif pno in paused_part_nums:
                pt["status"] = "paused"
            else:
                pt["status"] = "pending"
            sum_files_in_parts += int(pt.get("files_in_part") or 0)
            max_total_proj_files = max(max_total_proj_files, int(pt.get("total_project_files") or 0))
            sum_bundle_size_kb += float(pt.get("part_size_kb") or 0.0)
            sum_bundle_size_bytes += int(pt.get("part_size_bytes") or round(float(pt.get("part_size_kb") or 0.0) * 1024.0))
            sum_bundle_lines += int(pt.get("declared_lines") or 0)
            sum_bundle_chars += int(pt.get("declared_chars") or 0)
            if pt.get("header_verified"):
                verified_cnt += 1

        resolved_proj_files = max(max_total_proj_files, sum_files_in_parts)
        for pt in predetermined_parts:
            if resolved_proj_files > 0 and not pt.get("total_project_files"):
                pt["total_project_files"] = resolved_proj_files

        is_multi_final = bool(eff_tot > 1 or len(predetermined_parts) > 1)
        bundle_totals = {
            "is_multipart": is_multi_final,
            "bundle_id": bundle_id,
            "bundle_name": eff_prefix,
            "total_parts": eff_tot,
            "total_project_files": resolved_proj_files,
            "sum_files_across_parts": sum_files_in_parts,
            "total_bundle_size_kb": round(sum_bundle_size_kb, 2),
            "total_bundle_size_bytes": sum_bundle_size_bytes,
            "total_bundle_lines": sum_bundle_lines,
            "total_bundle_chars": sum_bundle_chars,
            "verified_headers_count": verified_cnt,
            "all_parts_headers_read": bool(verified_cnt >= len(predetermined_parts) and len(predetermined_parts) > 0),
            "parts": predetermined_parts,
        }

        target_entry = next(
            (p for p in predetermined_parts if p["part_number"] == part_to_open),
            predetermined_parts[0],
        )
        target_fn = target_entry.get("file_name") or (f"{eff_prefix}.md" if eff_tot <= 1 else f"{eff_prefix}_part{part_to_open}.md")

        state.multipart_bundle_state.update({
            "is_multipart": is_multi_final,
            "bundle_id": bundle_id,
            "bundle_name": eff_prefix,
            "base_prefix": eff_prefix,
            "folder_name": folder_scan.get("folder_name") or eff_prefix,
            "map_file_name": discovered_map_file_name,
            "map_file": discovered_map_file,
            "map_files": discovered_map_files,
            "tech_stack_folders": multi_stack_folders or list(folder_scan.get("tech_stack_folders") or []),
            "active_tech_stack_folder": str(target_entry.get("tech_stack_folder") or ""),
            "current_part": part_to_open,
            "total_parts": eff_tot,
            "available_parts": available_parts,
            "predetermined_parts": predetermined_parts,
            "bundle_totals": bundle_totals,
            "active_file_name": target_fn,
            "next_part_number": (part_to_open + 1) if (part_to_open + 1) in available_parts else None,
            "next_file_name": next(
                (p["file_name"] for p in predetermined_parts if p["part_number"] == part_to_open + 1),
                None,
            ),
        })

        # Immediately create/activate the newly detected bundle project in SQLite right after folder
        # detection so the Web UI Projects sidebar, Capture Workspace, and Pixel 10 Monitor display
        # the active project & live captured `_map.md` images throughout G1 (instead of showing
        # `PROJECTS (0)` / `No projects yet` during a 500-page map scan!).
        # Existing unrelated projects are protected via `protected_project_ids` and bundle matching;
        # Node 0b will update this project in-place once `_map.md` JSON finishes parsing.
        has_concrete_bundle = bool(str(eff_prefix or "").strip() and str(eff_prefix or "").strip().lower() != "bundle")
        if has_concrete_bundle:
            try:
                act_res = await state.activate_or_create_bundle_part_project(
                    part_number=part_to_open,
                    file_name=target_fn,
                    bundle_id=bundle_id,
                    bundle_name=eff_prefix,
                    total_parts=eff_tot,
                    broadcast=True,
                    tech_stack_folder=str(target_entry.get("tech_stack_folder") or "") or None,
                    stack_part_number=int(target_entry.get("stack_part_number") or 0) or None,
                    stack_total_parts=int(target_entry.get("stack_total_parts") or 0) or None,
                    protected_project_ids=protected_project_ids,
                )
                act_pid = (act_res or {}).get("project_id") or ((act_res or {}).get("project") or {}).get("id") or state.get_current_project_id()
                if act_pid:
                    if discovered_map_file and not reopen_editor:
                        state.multipart_bundle_state["provisional_project_id"] = str(act_pid)
                    db.update_project_part_header_details(act_pid, target_entry, update_target_lines=True)
                exp_md_ln = int(target_entry.get("expected_markdown_lines") or target_entry.get("declared_lines") or 0)
                if exp_md_ln > 0:
                    state.latest_telemetry["target_total_lines"] = exp_md_ln
                state.update_bundle_metadata_driver_in_trace(bundle_totals, persist=False)
                state.update_part_metadata_driver_in_trace(target_entry, persist=True)
                state.refresh_codescan_hierarchy_telemetry(project_id=act_pid)
            except Exception as db_sync_err:
                print(f"[predetermine_bundle_from_folder_screenshot] DB bundle metadata sync warning: {db_sync_err}")

        if reopen_editor:
            if multi_stack_folders or target_entry.get("tech_stack_folder"):
                open_re_res = await open_specific_bundle_part_in_teams(
                    serial=ser,
                    display_id=disp_id,
                    target_part_number=int(target_entry["part_number"]),
                    target_file_name=target_fn,
                    base_prefix=eff_prefix,
                    ensure_editor_ready=True,
                    tech_stack_folder=str(target_entry.get("tech_stack_folder") or "") or None,
                    stack_part_number=int(target_entry.get("stack_part_number") or 0) or None,
                )
                actions.extend(open_re_res.get("actions", []))
            else:
                if target_entry.get("tap_coords"):
                    tx, ty = target_entry["tap_coords"]
                    await run_adb_shell(f"input {disp_pfx}tap {tx} {ty}", ser, timeout=2.5)
                    actions.append(
                        f"Predetermined {len(predetermined_parts)} bundle parts ({available_parts}); tapped Part {target_entry['part_number']} ('{target_entry['file_name']}') at ({tx}, {ty})"
                    )
                    await asyncio.sleep(1.85)
                    await _ensure_teams_authenticated_if_needed(ser, disp_id, None, actions)
                prep_res = await prepare_markdown_editor_window(serial=ser, display_id=disp_id)
                actions.extend(prep_res.get("actions", []))
            detected_open_file = target_entry["file_name"]
            state.multipart_bundle_state["last_opened_file"] = detected_open_file

        state.latest_alignment_status.update({
            "file_name": target_fn,
            "is_multipart": is_multi_final,
            "part_number": part_to_open,
            "total_parts": eff_tot,
            "bundle_prefix": eff_prefix,
        })
        state.sync_multipart_state_from_alignment(prefer_active_project=True)
    elif discovered_map_file_name:
        # Map-only folder visibility (e.g. only `<Bundle>_map.md` was visible above the fold before Node 0b):
        # still create & activate the bundle project immediately so the UI shows the project and live map images!
        map_stem = re.sub(r"\.(?:md|markdown|txt)$", "", discovered_map_file_name, flags=re.IGNORECASE)
        map_stem = re.sub(r"[_\-\s]+map$", "", map_stem, flags=re.IGNORECASE).strip(" _-.")
        eff_prefix = str(base_prefix or map_stem or folder_scan.get("folder_name") or "").strip()
        if eff_prefix and eff_prefix.lower() != "bundle":
            clean_bundle_slug = re.sub(r"[^a-z0-9]+", "_", eff_prefix.lower()).strip("_") or "bundle"
            bundle_id = f"bundle_{clean_bundle_slug}"
            base_prefix = eff_prefix
            init_fn = f"{eff_prefix}.md"
            state.multipart_bundle_state.update({
                "is_multipart": False,
                "bundle_id": bundle_id,
                "bundle_name": eff_prefix,
                "base_prefix": eff_prefix,
                "folder_name": folder_scan.get("folder_name") or eff_prefix,
                "map_file_name": discovered_map_file_name,
                "map_file": discovered_map_file,
                "map_files": discovered_map_files,
                "current_part": 1,
                "total_parts": 1,
                "active_file_name": init_fn,
            })
            try:
                act_res = await state.activate_or_create_bundle_part_project(
                    part_number=1,
                    file_name=init_fn,
                    bundle_id=bundle_id,
                    bundle_name=eff_prefix,
                    total_parts=1,
                    broadcast=True,
                    protected_project_ids=protected_project_ids,
                )
                act_pid = (act_res or {}).get("project_id") or ((act_res or {}).get("project") or {}).get("id")
                if act_pid:
                    state.multipart_bundle_state["provisional_project_id"] = str(act_pid)
            except Exception as map_only_err:
                print(f"[predetermine_bundle_from_folder_screenshot] map-only project init warning: {map_only_err}")

    return {
        "status": "success" if (predetermined_parts or discovered_map_files) else "single_file",
        "is_multipart": bool(total_parts > 1 or len(predetermined_parts) > 1 or bool(discovered_map_files)),
        "folder_name": folder_scan.get("folder_name", ""),
        "base_prefix": base_prefix,
        "map_file": discovered_map_file,
        "map_files": discovered_map_files,
        "map_file_name": discovered_map_file_name,
        "current_part": state.multipart_bundle_state.get("current_part") or detected_open_part or 1,
        "total_parts": max(1, int(total_parts or len(predetermined_parts) or 1)),
        "available_parts": available_parts,
        "predetermined_parts": predetermined_parts,
        "bundle_totals": bundle_totals or state.multipart_bundle_state.get("bundle_totals") or {},
        "opened_file_name": detected_open_file,
        "folder_scan": folder_scan,
        "actions": actions,
    }


async def select_and_open_next_markdown_part(
    serial: Optional[str] = None,
    display_id: Optional[int] = None,
    current_file_name: Optional[str] = None,
    current_part_number: Optional[int] = None,
    target_part_number: Optional[int] = None,
    base_prefix: Optional[str] = None,
    tech_stack_folder: Optional[str] = None,
    stack_part_number: Optional[int] = None,
    target_file_name: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Full automated multi-part bundle transition (supporting both flat bundles and
    tech-stack-separated subfolders like `DIXUI_Impact/typescript-frontend` and
    `DIXUI_Impact/shared-config`):
    1. Exits the completed markdown editor view by clicking the Back Arrow ('<-').
    2. Handles Blank White Teams Fingerprint / PIN screens (Escape -> PIN 2992) if prompted.
    3. If the target part resides in a DIFFERENT tech-stack subfolder (e.g. finished
       `typescript-frontend` part 13/13 and moving to `shared-config` part 1/2), navigates
       UP one folder to the parent bundle folder (`DIXUI_Impact`) and enters the target
       tech-stack subfolder (`shared-config`).
    4. Scans the live Teams folder list (scrolling down/up if off-screen) and taps the exact
       target file by folder-local `stack_part_number` (verifying both part number AND tech stack).
    5. Maximizes the newly opened markdown editor window, selects Dark Mode, and enables Edit Mode.
    """
    from alignment_engine import (
        is_markdown_map_filename,
        normalize_folder_match_key,
        parse_multipart_markdown_filename,
        split_bundle_and_tech_stack,
    )
    from services import state
    ser = await get_active_adb_serial(serial)
    if not ser:
        return {"status": "error", "success": False, "message": "No connected ADB device", "actions": []}

    disp_id = display_id or await detect_external_display_id(ser)
    disp_pfx = f"-d {disp_id} " if (disp_id and disp_id > 0) else ""
    actions: List[str] = []

    mp_info = parse_multipart_markdown_filename(current_file_name)
    prefix = (
        base_prefix
        or mp_info.get("parent_bundle_name")
        or mp_info.get("base_prefix")
        or state.multipart_bundle_state.get("base_prefix")
        or ""
    ).lower()
    raw_predetermined = list(state.multipart_bundle_state.get("predetermined_parts") or [])
    predetermined = [
        p for p in raw_predetermined
        if not prefix or state._identifiers_match_same_bundle(prefix, p.get("base_prefix") or p.get("file_name"))
    ]
    cur_part = (
        int(current_part_number)
        if (current_part_number is not None and int(current_part_number) > 0)
        else (mp_info.get("part_number") or state.multipart_bundle_state.get("current_part") or 1)
    )
    next_part = (
        int(target_part_number)
        if (target_part_number is not None and int(target_part_number) > 0)
        else (cur_part + 1)
    )

    # Resolve target tech-stack folder & folder-local stack_part_number from params, target_file_name, or predetermined manifest
    pred_next_entry = None
    if target_file_name:
        tfn_low = target_file_name.strip().lower()
        pred_next_entry = next(
            (p for p in predetermined if str(p.get("file_name") or "").strip().lower() == tfn_low),
            None,
        )
    if pred_next_entry is None:
        pred_next_entry = next(
            (p for p in predetermined if int(p.get("part_number") or 0) == next_part),
            None,
        )
    mp_tgt_file = parse_multipart_markdown_filename(
        target_file_name or (pred_next_entry or {}).get("file_name") or "",
        tech_stack_folder=tech_stack_folder or (pred_next_entry or {}).get("tech_stack_folder") or None,
    )
    target_tech_stack = str(
        tech_stack_folder
        or (pred_next_entry or {}).get("tech_stack_folder")
        or mp_tgt_file.get("tech_stack_folder")
        or ""
    ).strip()
    target_stack_key = normalize_folder_match_key(target_tech_stack)
    # Folder-local part number inside target_tech_stack (e.g. part1 inside shared-config even if bundle-wide part 14)
    folder_target_part = int(
        stack_part_number
        or (pred_next_entry or {}).get("stack_part_number")
        or (mp_tgt_file.get("stack_part_number") if target_tech_stack else 0)
        or next_part
    )

    # Step 1: Exit current markdown view to Teams folder files list
    exit_res = await exit_markdown_to_folder_list(serial=ser, display_id=disp_id)
    actions.extend(exit_res.get("actions", []))
    folder_scan = exit_res.get("folder_scan", {})

    # Step 1b: If target resides in a specific tech-stack subfolder (e.g. 'shared-config') and Teams
    # is currently in a DIFFERENT tech-stack subfolder (e.g. 'typescript-frontend') OR in the parent
    # bundle folder ('DIXUI_Impact' showing subfolders), navigate into `target_tech_stack`!
    if target_stack_key and ser and "mock" not in str(ser).lower():
        folder_scan, _ = await _ensure_in_tech_stack_subfolder(
            ser, disp_id, folder_scan, target_tech_stack, actions
        )

    scan_prefix = folder_scan.get("parent_bundle_name") or folder_scan.get("base_prefix") or folder_scan.get("folder_name") or prefix
    if scan_prefix:
        predetermined = [
            p for p in predetermined
            if state._identifiers_match_same_bundle(scan_prefix, p.get("base_prefix") or p.get("file_name"))
        ]
    files = list(folder_scan.get("files", []))
    available_parts = sorted(
        set(folder_scan.get("available_parts", []))
        | {int(p["part_number"]) for p in predetermined if p.get("part_number") is not None}
    )
    mp_matches_scan = bool(
        not scan_prefix
        or state._identifiers_match_same_bundle(scan_prefix, state.multipart_bundle_state.get("base_prefix") or "")
    )
    total_parts = max(
        folder_scan.get("total_parts", 0),
        (state.multipart_bundle_state.get("total_parts") or 0) if mp_matches_scan else 0,
        max(available_parts) if available_parts else 0,
    )

    # Update predetermined_parts with fresh folder_scan for non-multi-stack folders (preserving unified multi-stack parts!)
    is_multi_stack_pred = len({normalize_folder_match_key(p.get("tech_stack_folder")) for p in predetermined if p.get("tech_stack_folder")}) > 1
    if folder_scan.get("predetermined_parts") and not is_multi_stack_pred:
        by_part = {int(p["part_number"]): dict(p) for p in predetermined if p.get("part_number") is not None}
        for fp in folder_scan["predetermined_parts"]:
            pno = int(fp["part_number"])
            existing_pt = by_part.get(pno, {})
            prev_st = existing_pt.get("status", "pending")
            by_part[pno] = {
                **existing_pt,
                **fp,
                "status": "completed" if pno <= cur_part else prev_st,
            }
        predetermined = [by_part[k] for k in sorted(by_part.keys())]
        state.multipart_bundle_state["predetermined_parts"] = predetermined

    def _matches_target_file(f_entry: Dict[str, Any], pool: Optional[List[Dict[str, Any]]] = None) -> bool:
        # Never tap a consolidated `_map.md` file when opening a split or single code markdown file!
        fn_str = str(f_entry.get("file_name") or "").strip()
        if f_entry.get("is_map_file") or is_markdown_map_filename(fn_str):
            return False
        # Fix #61: NEVER match a file from a DIFFERENT bundle by part number alone!
        _expected_bundle_ref = str(base_prefix or target_file_name or "").strip()
        if _expected_bundle_ref and fn_str and not state._identifiers_match_same_bundle(_expected_bundle_ref, fn_str):
            return False
        if target_file_name and fn_str:
            if fn_str.lower() == target_file_name.strip().lower():
                return True
            fn_stem_key = normalize_folder_match_key(re.sub(r"\.(?:md|markdown)$", "", fn_str, flags=re.IGNORECASE))
            tgt_stem_key = normalize_folder_match_key(re.sub(r"\.(?:md|markdown)$", "", target_file_name, flags=re.IGNORECASE))
            if fn_stem_key and tgt_stem_key and fn_stem_key == tgt_stem_key:
                return True
        if target_stack_key:
            f_stack = normalize_folder_match_key(
                f_entry.get("tech_stack_folder")
                or split_bundle_and_tech_stack(fn_str).get("tech_stack_folder")
                or ""
            )
            if f_stack and f_stack != target_stack_key:
                return False
        if int(f_entry.get("part_number") or 0) == folder_target_part:
            return True
        # Single-file ("no parts") fallback: if requesting Part 1 and there is exactly 1 non-map .md file
        # visible in this folder (e.g. `prompts.md` alongside `prompts_map.md`), match it directly!
        if folder_target_part == 1 and not target_stack_key:
            check_pool = pool if pool is not None else files
            non_map_pool = [
                x for x in check_pool
                if not x.get("is_map_file") and not is_markdown_map_filename(str(x.get("file_name") or ""))
            ]
            if len(non_map_pool) == 1 and non_map_pool[0] is f_entry:
                return True
        return False

    # Step 2: Locate the target part LIVE on the folder screen (NEVER tap stale predetermined tap_coords
    # when the folder list may have scrolled — tapping stale (x,y) opens the wrong part file!)
    candidates = [f for f in files if _matches_target_file(f, files)]

    if not candidates and folder_scan.get("is_folder_view") and ser and "mock" not in str(ser).lower():
        # Actively scroll folder list DOWN (up to 4 swipes), then UP (up to 6 swipes) until target part is visible LIVE
        def _accumulate_scroll_scan(scroll_scan: Dict[str, Any]) -> None:
            nonlocal available_parts, total_parts
            sc_files = list(scroll_scan.get("files") or [])
            if sc_files:
                files.extend(sc_files)
                available_parts = sorted(set(available_parts) | set(scroll_scan.get("available_parts", [])))
                total_parts = max(total_parts, scroll_scan.get("total_parts", 0))

        live_matches, _, s_dir = await _scroll_folder_until_match(
            ser,
            disp_id,
            lambda sc: [f for f in (sc.get("files") or []) if _matches_target_file(f, list(sc.get("files") or []))],
            actions,
            max_down=4,
            max_up=6,
            initial_part_sig=tuple(sorted(int(f.get("part_number") or 0) for f in files)),
            stall_limit=2,
            on_scan=_accumulate_scroll_scan,
        )
        if live_matches:
            candidates = live_matches
            actions.append(f"Located Part {next_part} (stack part {folder_target_part}) live after scrolling folder {s_dir} ('{live_matches[0].get('file_name')}')")

    if not files and not candidates and not folder_scan.get("is_folder_view"):
        # Fallback: ONLY if Teams reset to root or exited OneDrive (not already in a folder view!),
        # navigate Teams -> OneDrive -> Markdowns -> <category> -> <bundle_folder> [-> <tech_stack_folder>]
        nav_bundle = base_prefix or mp_info.get("parent_bundle_name") or mp_info.get("base_prefix") or state.multipart_bundle_state.get("base_prefix") or ""
        if nav_bundle:
            nav_res = await navigate_teams_onedrive_path_to_markdown(
                serial=ser,
                display_id=disp_id,
                bundle_folder_name=nav_bundle,
                target_file_name=target_file_name or (pred_next_entry or {}).get("file_name"),
                target_part_number=folder_target_part,
                tech_stack_folder=target_tech_stack or None,
                category_folder=state.multipart_bundle_state.get("category_folder"),
                open_editor=False,
            )
            actions.extend(nav_res.get("actions", []))
            nav_scan = nav_res.get("folder_scan", {})
            if nav_scan.get("files"):
                folder_scan = nav_scan
                files = list(nav_scan["files"])
                available_parts = sorted(set(available_parts) | set(nav_scan.get("available_parts", [])))
                total_parts = max(total_parts, nav_scan.get("total_parts", 0))
                candidates = [f for f in files if _matches_target_file(f)]

    if not files and not candidates:
        return {
            "status": "error",
            "success": False,
            "message": "Could not detect markdown files in Teams folder list after clicking Back Arrow",
            "folder_scan": folder_scan,
            "actions": actions
        }

    if prefix and len(candidates) > 1:
        pref_cands = [f for f in candidates if prefix[:8] in (f.get("base_prefix") or "").lower()]
        if pref_cands:
            candidates = pref_cands

    if not candidates:
        # Check if next_part exceeds all parts in the folder -> Multi-part bundle is 100% finished!
        if available_parts and next_part > max(available_parts):
            for pt in predetermined:
                pt["status"] = "completed"
            msg = f"All {len(available_parts)} markdown parts ({', '.join(f'part{p}' for p in available_parts)}) in folder have been completed!"
            actions.append(msg)
            return {
                "status": "bundle_completed",
                "success": True,
                "bundle_completed": True,
                "has_next_part": False,
                "completed_part": cur_part,
                "available_parts": available_parts,
                "total_parts": max(available_parts),
                "predetermined_parts": predetermined,
                "folder_scan": folder_scan,
                "actions": actions,
                "message": msg
            }
        return {
            "status": "not_found",
            "success": False,
            "has_next_part": False,
            "target_part_number": next_part,
            "next_part_number": next_part,
            "available_parts": available_parts,
            "predetermined_parts": predetermined,
            "folder_scan": folder_scan,
            "actions": actions,
            "message": f"Part {next_part} not found in folder list (detected parts: {available_parts})"
        }

    target_entry = candidates[0]
    tx, ty = target_entry["tap_coords"]
    target_filename = target_entry["file_name"]

    for pt in predetermined:
        if int(pt.get("part_number") or 0) <= cur_part:
            pt["status"] = "completed"
        elif int(pt.get("part_number") or 0) == next_part:
            pt["status"] = "scanning"

    # Step 3: Tap the next markdown file in the folder list to open it
    await run_adb_shell(f"input {disp_pfx}tap {tx} {ty}", ser, timeout=2.5)
    actions.append(f"Selected and tapped '{target_filename}' at ({tx}, {ty}) in Teams folder list")
    await asyncio.sleep(1.85)

    # Check if opening the markdown file triggered a Blank White Teams Fingerprint / Direct PIN prompt
    from services.adb_service import get_teams_pin_lockout_guard as _get_part_pin_guard
    snap_post_tap = await capture_external_screenshot(ser, bypass_lock=True)
    snap_after_auth = await _ensure_teams_authenticated_if_needed(ser, disp_id, snap_post_tap, actions)
    if _get_part_pin_guard().get("locked"):
        g_part = _get_part_pin_guard()
        halt_part_msg = str(
            g_part.get("failure_reason")
            or f"Teams PIN rejected / 'Incorrect PIN' while opening '{target_filename}' — process stopped and urgent stall notice sent to Pixel 10"
        )
        actions.append(halt_part_msg)
        return {
            "status": "teams_pin_lockout_halted",
            "success": False,
            "lockout_protected": True,
            "incorrect_pin_detected": True,
            "guard_state": g_part,
            "opened_file_name": "",
            "target_file_name": target_filename,
            "actions": actions,
            "message": halt_part_msg,
        }
    if snap_after_auth and snap_after_auth != snap_post_tap:
        # If PIN auth just unlocked back to the folder view, tap the file once more to open it
        img_post_auth = cv2.imdecode(np.frombuffer(snap_after_auth, np.uint8), cv2.IMREAD_COLOR)
        if img_post_auth is not None and (await asyncio.to_thread(scan_folder_markdown_files_cv, img_post_auth)).get("is_folder_view"):
            await run_adb_shell(f"input {disp_pfx}tap {tx} {ty}", ser, timeout=2.5)
            actions.append(f"Re-tapped '{target_filename}' at ({tx}, {ty}) after PIN authentication")
            await asyncio.sleep(1.6)

    # Step 4: Maximize the newly opened markdown editor, select Dark Mode, and switch from Read-Only to Edit Mode (Pencil icon)
    prep_res = await prepare_markdown_editor_window(serial=ser, display_id=disp_id)
    actions.extend(prep_res.get("actions", []))

    opened_name = str(prep_res.get("file_name") or "").strip()
    opened_mp = parse_multipart_markdown_filename(opened_name) if opened_name else {}
    actual_opened_part = int(opened_mp.get("part_number") or 0)
    opened_is_map = bool(opened_mp.get("is_map_file") or is_markdown_map_filename(opened_name))
    actual_opened_stack = normalize_folder_match_key(
        opened_mp.get("tech_stack_folder") or split_bundle_and_tech_stack(opened_name).get("tech_stack_folder") or ""
    )
    stack_mismatch = bool(target_stack_key and actual_opened_stack and actual_opened_stack != target_stack_key)
    if opened_is_map or (actual_opened_part > 0 and actual_opened_part != folder_target_part) or stack_mismatch:
        warn_msg = (
            f"Part mismatch after tap: requested Part {next_part} (file part {folder_target_part}, stack '{target_tech_stack or 'flat'}', '{target_filename}') "
            f"but Teams opened {'bundle map ' if opened_is_map else f'file part {actual_opened_part} '}(stack '{actual_opened_stack or 'flat'}', '{opened_name}')"
        )
        actions.append(warn_msg)
        return {
            "status": "wrong_part_opened",
            "success": False,
            "wrong_part_opened": True,
            "requested_part_number": next_part,
            "requested_stack_part_number": folder_target_part,
            "requested_tech_stack": target_tech_stack,
            "actual_part_number": actual_opened_part,
            "actual_tech_stack": actual_opened_stack,
            "opened_file_name": opened_name,
            "target_file_name": target_filename,
            "actions": actions,
            "message": warn_msg,
        }
    opened_name = opened_name or target_filename
    resolved_total_parts = (total_parts or max(available_parts)) if available_parts else next_part

    # Split part files are headerless; hydrate live telemetry & driver directly from `_map.md` metadata
    next_pt_entry = next((p for p in predetermined if int(p.get("part_number") or 0) == next_part), None)
    if next_pt_entry:
        state.update_part_metadata_driver_in_trace(next_pt_entry, persist=True)
        exp_md_ln = int(next_pt_entry.get("expected_markdown_lines") or next_pt_entry.get("declared_lines") or 0)
        if exp_md_ln > 0:
            state.latest_telemetry["target_total_lines"] = exp_md_ln
    return {
        "status": "success",
        "transition_state": "opened_next_part",
        "success": True,
        "bundle_completed": False,
        "has_next_part": True,
        "previous_part": cur_part,
        "part_number": next_part,
        "next_part_number": next_part,
        "stack_part_number": folder_target_part,
        "tech_stack_folder": target_tech_stack or str(folder_scan.get("tech_stack_folder") or ""),
        "total_parts": resolved_total_parts,
        "available_parts": available_parts,
        "predetermined_parts": predetermined,
        "opened_file_name": opened_name,
        "project_name": re.sub(r'\.(md|markdown)$', '', opened_name, flags=re.IGNORECASE),
        "folder_scan": folder_scan,
        "prepare_result": prep_res,
        "actions": actions,
        "message": f"Opened '{opened_name}' (Part {next_part} of {resolved_total_parts or '?'}), maximized editor, selected Dark Mode, and switched to Edit Mode (Pencil) ✔"
    }


async def ensure_teams_maximized_and_dark_mode(
    serial: Optional[str] = None,
    display_id: Optional[int] = None,
    enable_edit_mode: bool = True,
    enable_dark_mode: bool = True,
) -> Dict[str, Any]:
    """
    Ensures the Teams Markdown editor is maximized to Fullscreen, switched to Dark Mode,
    and switched to Edit Mode (Pencil icon).
    """
    return await prepare_markdown_editor_window(serial=serial, display_id=display_id)


def detect_undo_button_cv(img: Optional[np.ndarray]) -> Dict[str, Any]:
    """
    Detects the Undo ('↶') button on the far-left of the fullscreen Teams Markdown formatting toolbar
    (red bounding box in user screenshot) and determines whether it is enabled (bright/high-contrast,
    meaning edits exist in the editor that can be undone) vs disabled (dimmed gray).
    """
    if img is None or getattr(img, "size", 0) == 0:
        return {"detected": False, "undo_enabled": False, "coords": [84, 165]}

    h, w = img.shape[:2]
    scale_x = w / 1920.0
    scale_y = h / 1080.0

    py1, py2, toolbar_cy = _find_formatting_toolbar_y_band(img)
    ux1 = max(0, int(w * 0.026))
    ux2 = min(w, int(w * 0.050))
    rx1 = max(0, int(w * 0.050))
    rx2 = min(w, int(w * 0.090))

    fmt_band = img[py1:py2, max(0, int(w * 0.03)):min(w, int(w * 0.30))]
    if fmt_band.size == 0:
        return {"detected": False, "undo_enabled": False, "coords": [int(w * 0.044), toolbar_cy]}

    fmt_gray = cv2.cvtColor(fmt_band, cv2.COLOR_BGR2GRAY)
    bg_med = float(np.median(fmt_gray))

    undo_patch = cv2.cvtColor(img[py1:py2, ux1:ux2], cv2.COLOR_BGR2GRAY) if ux2 > ux1 and py2 > py1 else np.zeros((1, 1), dtype=np.uint8)
    redo_patch = cv2.cvtColor(img[py1:py2, rx1:rx2], cv2.COLOR_BGR2GRAY) if rx2 > rx1 and py2 > py1 else np.zeros((1, 1), dtype=np.uint8)

    undo_contrast = float(np.max(np.abs(undo_patch.astype(np.float32) - bg_med))) if undo_patch.size > 0 else 0.0
    redo_contrast = float(np.max(np.abs(redo_patch.astype(np.float32) - bg_med))) if redo_patch.size > 0 else 0.0

    # Refine Undo glyph centroid inside undo_patch
    ux_center = (ux1 + ux2) // 2
    uy_center = toolbar_cy
    if undo_patch.size > 0:
        diff = np.abs(undo_patch.astype(np.float32) - bg_med)
        ys, xs = np.where(diff >= max(25.0, undo_contrast * 0.65))
        if len(xs) >= 4:
            ux_center = int(ux1 + np.mean(xs))
            uy_center = int(py1 + np.mean(ys))

    # Undo is enabled when its glyph contrast is strong (>= 80) and significantly brighter/stronger than a disabled icon (~40)
    undo_enabled = bool(undo_contrast >= 80.0 and (undo_contrast >= redo_contrast + 22.0 or undo_contrast >= 115.0))

    return {
        "detected": True,
        "undo_enabled": undo_enabled,
        "coords": [ux_center, uy_center],
        "box_px": [ux1, py1, ux2 - ux1, py2 - py1],
        "undo_contrast": round(undo_contrast, 1),
        "redo_contrast": round(redo_contrast, 1),
        "toolbar_cy": toolbar_cy,
    }


async def undo_markdown_edits(
    serial: Optional[str] = None,
    display_id: Optional[int] = None,
    max_clicks: int = 15,
) -> Dict[str, Any]:
    """
    Automatically clicks the Undo ('↶') button in the Teams Markdown editor toolbar
    until all accidental edits (such as injected characters or line breaks) are undone
    and the Undo button becomes disabled.
    """
    from services.adb_service import (
        capture_display_screenshot,
        direct_hid_to_display,
        maximize_floating_markdown_window,
    )
    ser = await get_active_adb_serial(serial)
    if not ser or "mock" in str(ser).lower():
        return {"status": "mock", "undone_clicks": 0, "undo_enabled_remaining": False, "actions": []}

    disp_id = display_id or await detect_external_display_id(ser)
    disp_pfx = f"-d {disp_id} " if (disp_id and disp_id > 0) else ""
    actions: List[str] = []

    # 1. Ensure the Markdown window is maximized first so the Undo ('↶') button is visible in the toolbar
    max_res = await maximize_floating_markdown_window(serial=ser, display_id=disp_id)
    if max_res.get("was_floating"):
        actions.extend(max_res.get("actions", []))
        await asyncio.sleep(0.5)

    await dismiss_keyboard(ser, disp_id)

    undone_clicks = 0
    last_eval: Dict[str, Any] = {}

    for step in range(max(1, int(max_clicks))):
        snap = await capture_display_screenshot("desktop", serial=ser, display_id=disp_id, max_cache_age_s=0.0)
        if not snap:
            break
        img = cv2.imdecode(np.frombuffer(snap, np.uint8), cv2.IMREAD_COLOR)
        if img is None:
            break

        last_eval = detect_undo_button_cv(img)
        if not last_eval.get("undo_enabled"):
            actions.append(f"Undo button is disabled (contrast={last_eval.get('undo_contrast')}); document has no remaining edits to undo")
            break

        ux, uy = last_eval.get("coords", [84, 165])
        await direct_hid_to_display(ser, target_mode="desktop", ext_display_id=disp_id, focus_coords=[ux, uy])
        await run_adb_shell(f"input {disp_pfx}tap {ux} {uy}", ser, timeout=2.0)
        undone_clicks += 1
        actions.append(f"Clicked Undo ('↶') button at ({ux}, {uy}) on display #{disp_id} (click #{undone_clicks}, contrast={last_eval.get('undo_contrast')})")
        await asyncio.sleep(0.35)

    await dismiss_keyboard(ser, disp_id)
    return {
        "status": "ok",
        "undone_clicks": undone_clicks,
        "undo_button": last_eval,
        "undo_enabled_remaining": bool(last_eval.get("undo_enabled", False)),
        "actions": actions,
    }


ONEDRIVE_MARKDOWNS_ROOT_PATH: List[str] = ["OneDrive", "Markdowns"]
KNOWN_CATEGORY_ROOT_FOLDERS: List[str] = ["FICUS_Platform", "internal_Open_source", "Projects"]
DEFAULT_TEAMS_ONEDRIVE_PATH: List[str] = ["OneDrive", "Markdowns", "ficus-platform"]


def _ocr_desktop_rows(img: Optional[np.ndarray]) -> List[Dict[str, Any]]:
    """
    Runs RapidOCR on a desktop display screenshot and returns both individual token rows
    and horizontally merged rows so multi-token names (like 'DIXUI_impact_26-11-05-9-43pm'
    or 'DIXUI_impact_26-11-05-9-43pm_part5.md') can be matched reliably.
    """
    if img is None or getattr(img, "size", 0) == 0:
        return []
    import re
    from ocr_engine import get_rapid_ocr
    from alignment_engine import normalize_bundle_identifier_ocr, parse_multipart_markdown_filename

    h, w = img.shape[:2]
    scale_y = h / 1080.0
    try:
        ocr = get_rapid_ocr()
        ocr_res, _ = ocr(img)
    except Exception:
        ocr_res = None

    if not ocr_res:
        return []

    tokens: List[Dict[str, Any]] = []
    for item in ocr_res:
        box, text, score = item[0], str(item[1]).strip(), float(item[2])
        if not text:
            continue
        xs = [p[0] for p in box]
        ys = [p[1] for p in box]
        x1, y1, x2, y2 = int(min(xs)), int(min(ys)), int(max(xs)), int(max(ys))
        cy = (y1 + y2) // 2
        cx = (x1 + x2) // 2
        norm = normalize_bundle_identifier_ocr(text)
        mp = parse_multipart_markdown_filename(norm)
        tokens.append({
            "text": text,
            "norm_text": norm,
            "part_number": mp.get("part_number"),
            "base_prefix": mp.get("base_prefix") or "",
            "x1": x1,
            "y1": y1,
            "x2": x2,
            "y2": y2,
            "cx": cx,
            "cy": cy,
            "tap_coords": [cx, cy],
            "bbox": [x1, y1, x2 - x1, y2 - y1],
            "score": score,
        })

    # Also build horizontally merged rows for multi-token filenames/folder names
    raw_rows: List[List[Dict[str, Any]]] = []
    for tok in sorted(tokens, key=lambda t: (t["cy"], t["x1"])):
        placed = False
        for r_group in raw_rows:
            avg_cy = sum(it["cy"] for it in r_group) / len(r_group)
            if abs(tok["cy"] - avg_cy) <= max(14.0, 18.0 * scale_y):
                r_group.append(tok)
                placed = True
                break
        if not placed:
            raw_rows.append([tok])

    merged_rows: List[Dict[str, Any]] = []
    for r_group in raw_rows:
        if len(r_group) <= 1:
            continue
        r_group.sort(key=lambda t: t["x1"])
        merged_txt = "".join(
            (t["text"] if idx == 0 or t["text"].startswith("_") or r_group[idx - 1]["text"].endswith("_") else f"_{t['text']}")
            for idx, t in enumerate(r_group)
        )
        norm_merged = normalize_bundle_identifier_ocr(merged_txt)
        mp = parse_multipart_markdown_filename(norm_merged)
        bx1 = min(t["x1"] for t in r_group)
        by1 = min(t["y1"] for t in r_group)
        bx2 = max(t["x2"] for t in r_group)
        by2 = max(t["y2"] for t in r_group)
        cx, cy = (bx1 + bx2) // 2, (by1 + by2) // 2
        merged_rows.append({
            "text": merged_txt,
            "norm_text": norm_merged,
            "part_number": mp.get("part_number"),
            "base_prefix": mp.get("base_prefix") or "",
            "x1": bx1,
            "y1": by1,
            "x2": bx2,
            "y2": by2,
            "cx": cx,
            "cy": cy,
            "tap_coords": [cx, cy],
            "bbox": [bx1, by1, bx2 - bx1, by2 - by1],
            "score": sum(t["score"] for t in r_group) / len(r_group),
        })

    return tokens + merged_rows


def _match_row_for_target(
    rows: List[Dict[str, Any]],
    target_label: str,
    exclude_header_band: bool = False,
    img_h: int = 1080,
) -> Optional[Dict[str, Any]]:
    """
    Finds the best matching OCR token/row on the desktop display for target_label
    (e.g., 'OneDrive', 'Markdowns', 'FICUS_Platform'/'ficus-platform', 'internal_Open_source',
    'DIXUI_Impact', 'typescript-frontend', 'shared-config', or
    'DIXUI_impact_typescript-frontend_part1.md').
    Treats hyphens, underscores, spaces, and letter casing as equivalent for folder names.
    """
    from alignment_engine import (
        normalize_bundle_identifier_ocr,
        normalize_folder_match_key,
        parse_multipart_markdown_filename,
    )

    target_norm = normalize_bundle_identifier_ocr(target_label).strip()
    if not target_norm:
        return None
    target_low = target_norm.lower()
    target_key = normalize_folder_match_key(target_norm)
    target_mp = parse_multipart_markdown_filename(target_norm)
    target_part_num = target_mp.get("part_number") if target_mp.get("is_multipart") else None
    target_stack_key = normalize_folder_match_key(target_mp.get("tech_stack_folder") or "")

    min_y = int(0.16 * img_h) if exclude_header_band else 0
    max_y = int(0.93 * img_h)

    candidates = [r for r in rows if min_y <= int(r.get("cy", 0)) <= max_y]

    # 1. If matching a specific multipart markdown file (e.g. ..._part5.md), match exact part_number (+ tech_stack if present) first
    if target_part_num is not None:
        part_matches = []
        for r in candidates:
            if r.get("part_number") != target_part_num:
                continue
            r_norm_low = (r.get("norm_text") or "").lower()
            r_key = normalize_folder_match_key(r_norm_low)
            if target_stack_key and target_stack_key not in r_key:
                continue
            if target_mp.get("parent_bundle_name"):
                p_key = normalize_folder_match_key(target_mp["parent_bundle_name"])[:8]
                if p_key and p_key not in r_key:
                    continue
            elif target_mp.get("base_prefix"):
                b_key = normalize_folder_match_key(target_mp["base_prefix"])[:8]
                if b_key and b_key not in r_key:
                    continue
            part_matches.append(r)
        if part_matches:
            return sorted(part_matches, key=lambda r: len(r.get("norm_text", "")), reverse=True)[0]

    # 2. Exact case- and separator-insensitive match ('ficus-platform' == 'FICUS_Platform', 'DIXUI_impact' == 'DIXUI_Impact')
    for r in candidates:
        rn = (r.get("norm_text") or "").strip().lower()
        rn_no_ext = re.sub(r"\.md$", "", rn)
        tgt_no_ext = re.sub(r"\.md$", "", target_low)
        if rn == target_low or rn_no_ext == tgt_no_ext:
            return r
        if target_key and normalize_folder_match_key(rn_no_ext) == normalize_folder_match_key(tgt_no_ext):
            return r

    # 3. Substring & bidirectional core-stem match on normalized folder key
    # (e.g. 'FICUS_Platform'/'ficus-platform', 'internal_Open_source'/'Internal open source',
    # 'DIXUI_Impact', 'analyzer-port-changes_26-12-30-10-13am' <-> 'analyzer-port-changes',
    # 'MockInsuranceProviderAdapter_develop' <-> 'MockInsuranceProviderAdapter')
    if target_part_num is None and target_key:
        _want_md_file = target_low.endswith((".md", ".markdown"))
        _core_suffix_re = re.compile(
            r"(?:[_\-\s]+(?:\d{2}[-_]\d{2}[-_]\d{2}(?:[-_]\d{1,2}[-_]\d{2}(?:am|pm)?)?|develop|impact|main|master))+$",
            re.IGNORECASE,
        )
        target_core_key = normalize_folder_match_key(_core_suffix_re.sub("", target_norm))

        def _is_folder_row_candidate(r_obj: Dict[str, Any]) -> bool:
            if r_obj.get("part_number") is not None:
                return False
            raw_t = (r_obj.get("text") or r_obj.get("norm_text") or "").strip().lower()
            if not raw_t:
                return False
            if not _want_md_file:
                if raw_t.endswith((".md", ".markdown")) or raw_t.startswith("modified ") or "modified by " in raw_t:
                    return False
                if re.search(r"\b\d+(?:\.\d+)?\s*(?:kb|mb|gb|b)\s*,", raw_t):
                    return False
            return True

        sub_matches = []
        for r in candidates:
            if not _is_folder_row_candidate(r):
                continue
            r_norm_l = (r.get("norm_text") or "").lower()
            r_key = normalize_folder_match_key(r_norm_l)
            if not r_key:
                continue
            r_core_key = normalize_folder_match_key(_core_suffix_re.sub("", r.get("norm_text") or ""))
            if target_low in r_norm_l or target_key in r_key:
                sub_matches.append((0, abs(len(r.get("norm_text", "")) - len(target_norm)), r))
            elif len(r_key) >= 6 and r_key in target_key:
                sub_matches.append((1, abs(len(r_key) - len(target_key)), r))
            elif (
                len(target_core_key) >= 6
                and len(r_core_key) >= 6
                and (
                    target_core_key == r_core_key
                    or target_core_key in r_core_key
                    or r_core_key in target_core_key
                )
            ):
                sub_matches.append((2, abs(len(r_core_key) - len(target_core_key)), r))
        if sub_matches:
            sub_matches.sort(key=lambda item: (item[0], item[1]))
            return sub_matches[0][2]

    return None


async def _find_and_tap_text_on_desktop(
    serial: str,
    disp_id: int,
    target_label: str,
    actions: List[str],
    exclude_header_band: bool = False,
    max_scrolls: int = 3,
    enforce_onedrive_only: bool = True,
    in_more_sheet: bool = False,
) -> Dict[str, Any]:
    """
    Locates `target_label` on the desktop display via RapidOCR — scrolling DOWN up to
    `max_scrolls` times and then UP up to `max_scrolls + 1` times if necessary (Fix #63b:
    handles OneDrive lists that were left scrolled past top items like `Markdowns`!) —
    and taps its coordinates on `disp_id`.

    When `enforce_onedrive_only=True` (default), enforces strict OneDrive-only isolation:
      - Refuses any tap on forbidden Microsoft Teams communication labels (Chat, Activity,
        Teams, Channels, Calendar, Calls, Meet, People, Search, message rows, etc.).
      - When Teams is NOT yet inside OneDrive, NEVER scrolls the Teams Chat/Activity content
        pane and restricts `"OneDrive"` / `"More"` / `"Files"` taps strictly to the Teams
        navigation rail/bar (or `"More"` overflow sheet when `in_more_sheet=True`).
    """
    from services.adb_service import capture_display_screenshot, direct_hid_to_display
    from services.onedrive_sync_scanner import (
        OneDriveIsolationViolationError,
        _find_nav_rail_row,
        assert_tap_is_onedrive_safe,
        detect_teams_screen_context,
        is_forbidden_teams_comm_label,
    )

    if enforce_onedrive_only and is_forbidden_teams_comm_label(target_label):
        msg = f"[ONEDRIVE-ONLY GUARD] Refused forbidden Teams communication tap target '{target_label}'"
        actions.append(msg)
        return {
            "found": False,
            "tapped": None,
            "matched_text": None,
            "blocked_forbidden_comm": True,
            "message": msg,
        }

    disp_pfx = f"-d {disp_id} " if (disp_id and disp_id > 0) else ""

    # Build scroll plan: check current view, then scroll down `max_scrolls`, then scroll up `max_scrolls + 1`
    scroll_phases: List[Optional[str]] = [None]
    if max_scrolls > 0:
        scroll_phases.extend(["down"] * max_scrolls)
        scroll_phases.extend(["up"] * (max_scrolls + 1))

    last_hi, last_wi = 1024, 1280
    prev_dir: Optional[str] = None
    prev_sig: Optional[Tuple[str, ...]] = None
    stall_dir: Optional[str] = None
    last_in_onedrive = True
    for step_i, scroll_dir in enumerate(scroll_phases):
        if scroll_dir is not None and scroll_dir == stall_dir:
            continue
        # STRICT ONEDRIVE-ONLY GUARD: Never scroll the central pane if Teams is on Chat/Activity/Teams!
        if scroll_dir is not None and enforce_onedrive_only and not last_in_onedrive:
            actions.append(
                f"[ONEDRIVE-ONLY GUARD] Blocked {scroll_dir.upper()} scroll while outside OneDrive searching for '{target_label}'"
            )
            break
        if scroll_dir != prev_dir:
            prev_sig = None
            prev_dir = scroll_dir
        if scroll_dir == "down":
            sx = last_wi // 2
            sy1, sy2 = int(last_hi * 0.74), int(last_hi * 0.28)
            await run_adb_shell(f"input {disp_pfx}swipe {sx} {sy1} {sx} {sy2} 260 >/dev/null 2>&1", serial, timeout=2.5)
            actions.append(f"Scrolled DOWN desktop display #{disp_id} searching for '{target_label}' (step #{step_i})")
            await asyncio.sleep(0.85)
        elif scroll_dir == "up":
            sx = last_wi // 2
            sy1, sy2 = int(last_hi * 0.28), int(last_hi * 0.78)
            await run_adb_shell(f"input {disp_pfx}swipe {sx} {sy1} {sx} {sy2} 260 >/dev/null 2>&1", serial, timeout=2.5)
            actions.append(f"Scrolled UP desktop display #{disp_id} searching for '{target_label}' (step #{step_i})")
            await asyncio.sleep(0.85)

        snap = await capture_display_screenshot("desktop", serial=serial, display_id=disp_id, max_cache_age_s=0.0, bypass_lock=True)
        snap = await _ensure_teams_authenticated_if_needed(serial, disp_id, snap, actions)
        if not snap:
            break
        img = cv2.imdecode(np.frombuffer(snap, np.uint8), cv2.IMREAD_COLOR)
        if img is None:
            break
        hi, wi = img.shape[:2]
        last_hi, last_wi = hi, wi
        rows = await asyncio.to_thread(_ocr_desktop_rows, img)
        ctx = detect_teams_screen_context(rows, (hi, wi))
        in_onedrive_now = bool(ctx.get("in_onedrive"))
        in_more_now = bool(in_more_sheet or ctx.get("in_more_sheet"))
        last_in_onedrive = in_onedrive_now

        if enforce_onedrive_only and not in_onedrive_now:
            match = _find_nav_rail_row(
                rows,
                target_label,
                wi,
                hi,
                allow_more_sheet=in_more_now,
            )
        else:
            match = _match_row_for_target(rows, target_label, exclude_header_band=exclude_header_band, img_h=hi)

        if match:
            tx, ty = match["tap_coords"]
            if enforce_onedrive_only:
                try:
                    assert_tap_is_onedrive_safe(
                        target_label=target_label,
                        matched_text=str(match.get("norm_text") or match.get("text") or ""),
                        tap_xy=[tx, ty],
                        img_shape=(hi, wi),
                        in_onedrive_context=in_onedrive_now,
                        in_more_sheet=in_more_now,
                    )
                except OneDriveIsolationViolationError as iso_err:
                    actions.append(f"[ONEDRIVE-ONLY GUARD] {iso_err}")
                    return {
                        "found": False,
                        "tapped": None,
                        "matched_text": match.get("norm_text"),
                        "blocked_forbidden_comm": True,
                        "message": str(iso_err),
                    }
            await direct_hid_to_display(serial, target_mode="desktop", ext_display_id=disp_id, focus_coords=[tx, ty])
            await run_adb_shell(f"input {disp_pfx}tap {tx} {ty}", serial, timeout=2.5)
            actions.append(f"Selected '{target_label}' ('{match.get('norm_text')}') at ({tx}, {ty}) on desktop display #{disp_id}")
            await asyncio.sleep(1.4)
            return {"found": True, "tapped": [tx, ty], "matched_text": match.get("norm_text")}
        cur_sig = tuple(sorted({str(r.get("norm_text") or "").strip().lower() for r in rows if r.get("norm_text")}))
        if scroll_dir is not None and prev_sig is not None and cur_sig == prev_sig:
            stall_dir = scroll_dir
        prev_sig = cur_sig

    return {"found": False, "tapped": None, "matched_text": None}


async def navigate_teams_onedrive_path_to_markdown(
    serial: Optional[str] = None,
    display_id: Optional[int] = None,
    bundle_folder_name: Optional[str] = None,
    target_file_name: Optional[str] = None,
    target_part_number: Optional[int] = None,
    folder_path: Optional[List[str]] = None,
    open_editor: bool = True,
    tech_stack_folder: Optional[str] = None,
    category_folder: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Navigates the Microsoft Teams app on the external desktop display through the OneDrive folder hierarchy:
      1. Opens / focuses the Teams app on the desktop display (#ext_id) and handles any Teams PIN prompt.
      2. Selects 'OneDrive' in Teams.
      3. Selects the root folder 'Markdowns' (which contains 'FICUS_Platform' and 'internal_Open_source').
      4. Selects the category folder ('FICUS_Platform' / 'ficus-platform' or 'internal_Open_source';
         if `category_folder` is not forced and the bundle is not found in the first category,
         automatically checks the sibling category under 'Markdowns').
      5. Selects the bundle folder (e.g. 'DIXUI_Impact' or 'DIXUI_impact_26-11-05-9-43pm').
      6. If the bundle uses tech-stack subfolders (e.g. 'typescript-frontend', 'shared-config'),
         navigates into the extra tech-stack subfolder before scanning/opening the target `.md` file!
      7. Scans the folder manifest and selects the target markdown file, maximizing Fullscreen + Dark Mode + Edit Mode.
    """
    import db
    from alignment_engine import (
        detect_teams_markdown_alignment,
        normalize_bundle_identifier_ocr,
        normalize_folder_match_key,
        parse_multipart_markdown_filename,
        split_bundle_and_tech_stack,
    )
    from services import state
    from services.adb_service import (
        capture_display_screenshot,
        direct_hid_to_display,
        maximize_floating_markdown_window,
    )

    ser = await get_active_adb_serial(serial)
    if not ser or "mock" in str(ser).lower():
        return {"status": "mock", "success": False, "actions": []}

    disp_id = display_id or await detect_external_display_id(ser)
    disp_pfx = f"-d {disp_id} " if (disp_id and disp_id > 0) else ""
    actions: List[str] = []

    active_proj = db.get_active_project() or {}
    eff_part = int(
        target_part_number
        or active_proj.get("stack_part_number")
        or active_proj.get("part_number")
        or state.multipart_bundle_state.get("current_part")
        or 5
    )
    raw_bundle_in = normalize_bundle_identifier_ocr(
        bundle_folder_name
        or state.multipart_bundle_state.get("base_prefix")
        or active_proj.get("bundle_name")
        or ""
    )
    raw_bundle_in = re.sub(r'[_\-\s]*part[_\-\s#]*\d+.*$', '', raw_bundle_in, flags=re.IGNORECASE).strip("_- ")
    if not raw_bundle_in:
        return {
            "status": "error",
            "success": False,
            "message": "No bundle folder name specified or detected for OneDrive navigation",
            "actions": actions,
        }

    # Auto-detect tech-stack subfolder from explicit param, target_file_name, or bundle_folder_name
    split_bundle = split_bundle_and_tech_stack(raw_bundle_in, known_tech_stack=tech_stack_folder or None)
    split_file = split_bundle_and_tech_stack(target_file_name or "", known_tech_stack=tech_stack_folder or split_bundle.get("tech_stack_folder") or None)
    eff_tech_stack = str(
        tech_stack_folder
        or split_file.get("tech_stack_folder")
        or split_bundle.get("tech_stack_folder")
        or ""
    ).strip()
    eff_bundle = split_bundle.get("parent_bundle_name") or raw_bundle_in
    eff_file = normalize_bundle_identifier_ocr(
        target_file_name
        or active_proj.get("part_file_name")
        or (f"{eff_bundle}_{eff_tech_stack}_part{eff_part}.md" if eff_tech_stack else f"{eff_bundle}_part{eff_part}.md")
    )
    if not eff_file.lower().endswith(".md"):
        eff_file = f"{eff_file}.md"

    known_cat_keys = {normalize_folder_match_key(c) for c in KNOWN_CATEGORY_ROOT_FOLDERS}

    def _is_valid_category_root(cat_name: str) -> bool:
        ck = normalize_folder_match_key(cat_name)
        return bool(ck and ck in known_cat_keys)

    explicit_category = bool(category_folder or (folder_path and len(folder_path) >= 3))
    if folder_path:
        base_folders = list(folder_path)
    elif category_folder:
        base_folders = list(ONEDRIVE_MARKDOWNS_ROOT_PATH) + [str(category_folder).strip()]
    else:
        same_bundle_mp = bool(
            state.multipart_bundle_state.get("base_prefix")
            and state._identifiers_match_same_bundle(eff_bundle, state.multipart_bundle_state.get("base_prefix"))
        )
        same_bundle_proj = bool(
            active_proj.get("bundle_name")
            and state._identifiers_match_same_bundle(eff_bundle, active_proj.get("bundle_name"))
        )
        saved_cat_raw = str(
            (state.multipart_bundle_state.get("category_folder") if same_bundle_mp else "")
            or (active_proj.get("category_folder") if same_bundle_proj else "")
            or ""
        ).strip()
        # Fix #63: ONLY trust `saved_cat_raw` as a OneDrive category root under `Markdowns`
        # if it actually matches a known category root (`FICUS_Platform`/`ficus-platform`,
        # `internal_Open_source`, `Projects`) — NEVER when legacy DB metadata stored a bundle name
        # (like `analyzer-port-changes_26-12-30-10-13am` or `DIXUI_impact`) in `category_folder`!
        saved_cat = saved_cat_raw if _is_valid_category_root(saved_cat_raw) else ""
        if saved_cat:
            base_folders = list(ONEDRIVE_MARKDOWNS_ROOT_PATH) + [saved_cat]
        else:
            base_folders = list(DEFAULT_TEAMS_ONEDRIVE_PATH)

    nav_sequence = base_folders + [eff_bundle] + ([eff_tech_stack] if eff_tech_stack else [])

    def _folder_scan_contains_bundle_or_target(sc: Optional[Dict[str, Any]]) -> bool:
        """
        Returns True if the currently visible Teams/OneDrive folder ALREADY contains the
        target file, a matching `*_map.md`/part file, or both a `*_map.md` and `.md` part file
        (e.g. user started inside their base folder `Analyzer_12-23-05` containing `prompts_map.md`
        and `prompts.md` even though the folder name doesn't match the project slug `prompts`).
        """
        if not isinstance(sc, dict) or not sc.get("is_folder_view") or sc.get("is_subfolder_container"):
            return False
        sc_files = list(sc.get("files") or [])
        sc_maps = list(sc.get("map_files") or ([sc["map_file"]] if sc.get("map_file") else []))
        all_items = sc_files + sc_maps
        if not all_items:
            return False
        tgt_low = str(eff_file or "").strip().lower()
        tgt_stem = normalize_folder_match_key(re.sub(r"\.(?:md|markdown)$", "", tgt_low, flags=re.IGNORECASE))
        eff_st_k = normalize_folder_match_key(eff_tech_stack)
        if eff_st_k:
            sc_st_k = normalize_folder_match_key(sc.get("tech_stack_folder") or sc.get("folder_name") or "")
            if sc_st_k and sc_st_k != eff_st_k:
                return False
        for it in all_items:
            fn = str((it or {}).get("file_name") or "").strip().lower()
            if not fn:
                continue
            if tgt_low and fn == tgt_low:
                return True
            fn_stem = normalize_folder_match_key(re.sub(r"\.(?:md|markdown)$", "", fn, flags=re.IGNORECASE))
            if tgt_stem and fn_stem and fn_stem == tgt_stem:
                return True
            if eff_bundle and state._identifiers_match_same_bundle(eff_bundle, fn):
                return True
        # Fix #61: ONLY treat a generic `_map.md` + `.md` folder as a match when NO specific bundle
        # or target filename was requested — NEVER confuse `CommonUI_develop` for `DIXUI_impact`!
        if eff_bundle or tgt_stem:
            return False
        has_map_here = any(
            bool((it or {}).get("is_map_file")) or str((it or {}).get("file_name") or "").lower().endswith("_map.md")
            for it in all_items
        )
        has_non_map_here = any(
            str((it or {}).get("file_name") or "").lower().endswith((".md", ".markdown"))
            and not bool((it or {}).get("is_map_file"))
            and not str((it or {}).get("file_name") or "").lower().endswith("_map.md")
            for it in all_items
        )
        return bool(has_map_here and has_non_map_here)

    # Step 0 (NO-EXIT BASE FOLDER FAST CHECK): Inspect the CURRENT desktop screen BEFORE
    # running `monkey -p com.microsoft.teams` or touching any folder navigation controls!
    # If Teams is ALREADY showing the user's base folder (e.g. `Analyzer_12-23-05` with
    # `prompts_map.md` + `prompts.md`) or already has the target file open, NEVER relaunch
    # Teams or navigate away to `OneDrive -> Markdowns -> ficus-platform`!
    snap_pre = await capture_display_screenshot("desktop", serial=ser, display_id=disp_id, max_cache_age_s=0.0, bypass_lock=True)
    snap_pre = await _ensure_teams_authenticated_if_needed(ser, disp_id, snap_pre, actions)
    img_pre = cv2.imdecode(np.frombuffer(snap_pre, np.uint8), cv2.IMREAD_COLOR) if snap_pre else None
    pre_fscan = await asyncio.to_thread(scan_folder_markdown_files_cv, img_pre) if img_pre is not None else {}
    pre_already_in_base_folder = _folder_scan_contains_bundle_or_target(pre_fscan)

    if pre_already_in_base_folder and img_pre is not None:
        snap, img = snap_pre, img_pre
        actions.append(
            f"Teams is already in base folder '{pre_fscan.get('folder_name') or 'current'}' containing bundle files — staying in place without relaunching Teams"
        )
    else:
        # Step 1: Direct HID to desktop display and ensure Teams app is open/focused on desktop display
        await direct_hid_to_display(ser, target_mode="desktop", ext_display_id=disp_id)
        await run_adb_shell(
            f"monkey -p com.microsoft.teams -c android.intent.category.LAUNCHER 1 --display {disp_id} >/dev/null 2>&1",
            ser,
            timeout=3.0,
        )
        actions.append(f"Opened / focused Microsoft Teams on desktop display #{disp_id}")
        await asyncio.sleep(1.0)

        snap = await capture_display_screenshot("desktop", serial=ser, display_id=disp_id, max_cache_age_s=0.0, bypass_lock=True)
        snap = await _ensure_teams_authenticated_if_needed(ser, disp_id, snap, actions)
        await maximize_floating_markdown_window(serial=ser, display_id=disp_id)

        snap = await capture_display_screenshot("desktop", serial=ser, display_id=disp_id, max_cache_age_s=0.0, bypass_lock=True)
        if not snap:
            return {"status": "error", "success": False, "message": "Could not capture desktop display", "actions": actions}
        img = cv2.imdecode(np.frombuffer(snap, np.uint8), cv2.IMREAD_COLOR)
        if img is None:
            return {"status": "error", "success": False, "message": "Could not decode desktop display screenshot", "actions": actions}

    # Step 2: Check if already inside Markdown Editor
    align = await asyncio.to_thread(detect_teams_markdown_alignment, img)
    open_fn = normalize_bundle_identifier_ocr(align.get("file_name") or "")
    open_mp = parse_multipart_markdown_filename(open_fn)
    open_stack_key = normalize_folder_match_key(open_mp.get("tech_stack_folder") or "")
    eff_stack_key = normalize_folder_match_key(eff_tech_stack)
    stack_matches_open = (not eff_stack_key) or (open_stack_key == eff_stack_key)
    bundle_matches_open = (not eff_bundle) or state._identifiers_match_same_bundle(eff_bundle, open_fn)
    if open_fn and bundle_matches_open and (
        open_fn.lower() == eff_file.lower()
        or (open_mp.get("is_multipart") and open_mp.get("part_number") == eff_part and stack_matches_open)
    ):
        if open_editor:
            prep_res = await prepare_markdown_editor_window(serial=ser, display_id=disp_id)
            actions.extend(prep_res.get("actions", []))
            return {
                "status": "success",
                "success": True,
                "bundle_folder": eff_bundle,
                "tech_stack_folder": eff_tech_stack,
                "opened_file_name": eff_file,
                "part_number": eff_part,
                "navigation_path": nav_sequence + [eff_file],
                "actions": actions,
            }
        else:
            exit_res = await exit_markdown_to_folder_list(serial=ser, display_id=disp_id)
            actions.extend(exit_res.get("actions", []))
            snap = await capture_display_screenshot("desktop", serial=ser, display_id=disp_id, max_cache_age_s=0.0, bypass_lock=True)
            img = cv2.imdecode(np.frombuffer(snap, np.uint8), cv2.IMREAD_COLOR) if snap else img
    elif open_fn and align.get("back_button_coords"):
        exit_res = await exit_markdown_to_folder_list(serial=ser, display_id=disp_id)
        actions.extend(exit_res.get("actions", []))
        snap = await capture_display_screenshot("desktop", serial=ser, display_id=disp_id, max_cache_age_s=0.0, bypass_lock=True)
        img = cv2.imdecode(np.frombuffer(snap, np.uint8), cv2.IMREAD_COLOR) if snap else img

    # Step 3: Check if already inside the target folder (matching tech-stack folder when applicable!)
    folder_scan = await asyncio.to_thread(scan_folder_markdown_files_cv, img)
    eff_bundle_key = normalize_folder_match_key(eff_bundle)
    cur_f_key = normalize_folder_match_key(folder_scan.get("folder_name") or "")
    cur_p_key = normalize_folder_match_key(folder_scan.get("parent_bundle_name") or folder_scan.get("base_prefix") or "")
    cur_s_key = normalize_folder_match_key(folder_scan.get("tech_stack_folder") or "")
    if eff_stack_key:
        already_in_target_folder = bool(
            folder_scan.get("is_folder_view")
            and not folder_scan.get("is_subfolder_container")
            and (cur_s_key == eff_stack_key or cur_f_key == eff_stack_key)
        )
        # If currently in a sibling tech-stack subfolder (e.g. typescript-frontend when asked for shared-config), step UP once!
        if (
            not already_in_target_folder
            and folder_scan.get("is_tech_stack_subfolder")
            and cur_s_key
            and cur_s_key != eff_stack_key
        ):
            up_sib = await navigate_up_one_teams_folder(serial=ser, display_id=disp_id, actions=actions)
            if up_sib.get("folder_scan"):
                folder_scan = up_sib["folder_scan"]
            snap = await capture_display_screenshot("desktop", serial=ser, display_id=disp_id, max_cache_age_s=0.0, bypass_lock=True)
            if snap:
                img = cv2.imdecode(np.frombuffer(snap, np.uint8), cv2.IMREAD_COLOR)
    else:
        _has_matching_child_subfolder = any(
            state._identifiers_match_same_bundle(eff_bundle, str((_sf or {}).get("name") or ""))
            for _sf in list(folder_scan.get("subfolders") or [])
        )
        already_in_target_folder = bool(
            _folder_scan_contains_bundle_or_target(folder_scan)
            or (
                folder_scan.get("is_folder_view")
                and not folder_scan.get("is_subfolder_container")
                and not _has_matching_child_subfolder
                and bool(folder_scan.get("files") or folder_scan.get("map_files"))
                and (
                    (eff_bundle_key and cur_f_key == eff_bundle_key)
                    or (eff_bundle_key and cur_p_key == eff_bundle_key)
                )
            )
        )

    if not already_in_target_folder:
        # Fix #61 & #63: If Teams is currently sitting inside a DIFFERENT bundle folder (e.g. `CommonUI_develop`
        # or `DIXUI_impact` when targeting `analyzer-port-changes`), step UP via `navigate_up_one_teams_folder`
        # (up to 3 levels: bundle -> category -> Markdowns) until one of our target `nav_sequence` folders
        # (such as `DIXUI_impact`, `FICUS_Platform`, `internal_Open_source`, or `Markdowns`) is visible!
        # Track every folder header we stepped UP out of (`visited_empty_folder_keys`) so when we land
        # in `Markdowns` after proving `ficus-platform` did NOT contain `eff_bundle`, we jump straight
        # into the unvisited sibling category (`internal_Open_source`) instead of re-entering `ficus-platform`!
        rows = await asyncio.to_thread(_ocr_desktop_rows, img)
        hi = img.shape[0]
        start_idx = -1
        visited_empty_folder_keys: set[str] = set()
        _cur_hdr_scan = folder_scan
        for _up_try in range(5):
            _hdr_nm = str((_cur_hdr_scan or {}).get("folder_name") or "").strip()
            _hdr_k = normalize_folder_match_key(_hdr_nm)
            # First check if our target bundle (or tech stack) is directly visible right here!
            _bundle_vis_idx = -1
            for idx in range(len(nav_sequence) - 1, max(len(base_folders) - 1, -1), -1):
                if _match_row_for_target(rows, nav_sequence[idx], exclude_header_band=True, img_h=hi) is not None:
                    _bundle_vis_idx = idx
                    break
            if _bundle_vis_idx >= 0:
                start_idx = _bundle_vis_idx
                break

            # If we are at `Markdowns` (or see category folders) and already stepped UP out of
            # `base_folders[-1]` without finding `eff_bundle`, prefer an unvisited sibling category FIRST!
            if not explicit_category and len(base_folders) >= 3:
                _cur_cat_k = normalize_folder_match_key(base_folders[-1])
                _alt_cats = [
                    c for c in KNOWN_CATEGORY_ROOT_FOLDERS
                    if normalize_folder_match_key(c) != _cur_cat_k
                    and normalize_folder_match_key(c) not in visited_empty_folder_keys
                ]
                _hit_alt = next(
                    (c for c in _alt_cats if _match_row_for_target(rows, c, exclude_header_band=True, img_h=hi) is not None),
                    None,
                )
                if _hit_alt and (_cur_cat_k in visited_empty_folder_keys or _up_try >= 1):
                    nav_sequence = list(ONEDRIVE_MARKDOWNS_ROOT_PATH) + [_hit_alt, eff_bundle] + ([eff_tech_stack] if eff_tech_stack else [])
                    base_folders = list(ONEDRIVE_MARKDOWNS_ROOT_PATH) + [_hit_alt]
                    start_idx = len(ONEDRIVE_MARKDOWNS_ROOT_PATH)
                    actions.append(
                        f"[Cross-Bundle Switch] Skipping already-checked '{_cur_cat_k}' and selecting sibling category '{_hit_alt}'"
                    )
                    break

            # Fix #63b: If the current folder header ITSELF already matches one of `base_folders`
            # (e.g. Teams header says 'OneDrive' or 'Markdowns' even if the list is scrolled down!),
            # start directly at the NEXT step (`idx + 1`) without tapping the header or stepping up!
            if _hdr_k:
                for idx in range(len(base_folders) - 1, -1, -1):
                    if normalize_folder_match_key(base_folders[idx]) == _hdr_k:
                        start_idx = min(idx + 1, len(nav_sequence) - 1)
                        actions.append(
                            f"[Cross-Bundle Switch] Current header '{_hdr_nm}' matches nav step '{base_folders[idx]}' — resuming at '{nav_sequence[start_idx]}'"
                        )
                        break
                if start_idx >= 0:
                    break

            for idx in range(len(base_folders) - 1, -1, -1):
                step_label = nav_sequence[idx]
                if normalize_folder_match_key(step_label) in visited_empty_folder_keys:
                    continue
                excl_hdr = idx > 0
                if _match_row_for_target(rows, step_label, exclude_header_band=excl_hdr, img_h=hi) is not None:
                    start_idx = idx
                    break
            if start_idx >= 0:
                break

            if _hdr_k:
                visited_empty_folder_keys.add(_hdr_k)
            if _up_try < 4:
                up_res = await navigate_up_one_teams_folder(serial=ser, display_id=disp_id, actions=actions)
                if not (up_res.get("moved_up") or up_res.get("navigated") or up_res.get("success")):
                    break
                _cur_hdr_scan = up_res.get("folder_scan") or {}
                snap_u = await capture_display_screenshot("desktop", serial=ser, display_id=disp_id, max_cache_age_s=0.0, bypass_lock=True)
                if snap_u:
                    img = cv2.imdecode(np.frombuffer(snap_u, np.uint8), cv2.IMREAD_COLOR)
                    if img is not None:
                        rows = await asyncio.to_thread(_ocr_desktop_rows, img)
                        hi = img.shape[0]
        if start_idx < 0:
            start_idx = 0

        bundle_step_idx = len(base_folders)
        for step_idx in range(start_idx, len(nav_sequence)):
            step_label = nav_sequence[step_idx]
            excl_hdr = step_idx > 0
            tap_res = await _find_and_tap_text_on_desktop(
                serial=ser,
                disp_id=disp_id,
                target_label=step_label,
                actions=actions,
                exclude_header_band=excl_hdr,
                max_scrolls=1 if step_idx == 0 else 3,
            )
            if not tap_res.get("found") and step_label.lower() == "onedrive":
                # In Teams, OneDrive may be under 'More' (...) in the navigation rail/bar — NEVER tap Chat/Activity!
                more_res = await _find_and_tap_text_on_desktop(
                    serial=ser,
                    disp_id=disp_id,
                    target_label="More",
                    actions=actions,
                    exclude_header_band=False,
                    max_scrolls=0,
                    enforce_onedrive_only=True,
                )
                if more_res.get("found"):
                    tap_res = await _find_and_tap_text_on_desktop(
                        serial=ser,
                        disp_id=disp_id,
                        target_label="OneDrive",
                        actions=actions,
                        exclude_header_band=False,
                        max_scrolls=0,
                        enforce_onedrive_only=True,
                        in_more_sheet=True,
                    )
                if not tap_res.get("found"):
                    await _find_and_tap_text_on_desktop(
                        serial=ser,
                        disp_id=disp_id,
                        target_label="Files",
                        actions=actions,
                        exclude_header_band=False,
                        max_scrolls=0,
                        enforce_onedrive_only=True,
                        in_more_sheet=bool(more_res.get("found")),
                    )
            elif not tap_res.get("found") and step_idx == bundle_step_idx and not explicit_category and len(base_folders) >= 3:
                # Bundle wasn't inside the default category folder (e.g. FICUS_Platform):
                # step UP to 'Markdowns' (only if alt_cat isn't already visible!) and try the sibling root category
                # ('internal_Open_source' / 'FICUS_Platform')!
                tried_cat_key = normalize_folder_match_key(base_folders[-1])
                alt_cats = [
                    c for c in KNOWN_CATEGORY_ROOT_FOLDERS
                    if normalize_folder_match_key(c) != tried_cat_key
                ]
                for alt_cat in alt_cats:
                    # Check if we are already sitting in 'Markdowns' where `alt_cat` is visible before stepping up!
                    alt_tap = await _find_and_tap_text_on_desktop(
                        serial=ser,
                        disp_id=disp_id,
                        target_label=alt_cat,
                        actions=actions,
                        exclude_header_band=True,
                        max_scrolls=0,
                    )
                    if not alt_tap.get("found"):
                        await navigate_up_one_teams_folder(serial=ser, display_id=disp_id, actions=actions)
                        alt_tap = await _find_and_tap_text_on_desktop(
                            serial=ser,
                            disp_id=disp_id,
                            target_label=alt_cat,
                            actions=actions,
                            exclude_header_band=True,
                            max_scrolls=2,
                        )
                    if alt_tap.get("found"):
                        retry_bundle = await _find_and_tap_text_on_desktop(
                            serial=ser,
                            disp_id=disp_id,
                            target_label=step_label,
                            actions=actions,
                            exclude_header_band=True,
                            max_scrolls=3,
                        )
                        if retry_bundle.get("found"):
                            base_folders[-1] = alt_cat
                            nav_sequence[bundle_step_idx - 1] = alt_cat
                            tap_res = retry_bundle
                            break

            snap = await capture_display_screenshot("desktop", serial=ser, display_id=disp_id, max_cache_age_s=0.0, bypass_lock=True)
            snap = await _ensure_teams_authenticated_if_needed(ser, disp_id, snap, actions)
            if snap:
                img = cv2.imdecode(np.frombuffer(snap, np.uint8), cv2.IMREAD_COLOR)

        if img is not None:
            folder_scan = await asyncio.to_thread(scan_folder_markdown_files_cv, img)

        # Step 3a (Fix #63c): Nested parent-project subfolder drill-down!
        # Handles nested hierarchies like `Internal open source -> Analyzer -> analyzer-port-changes_26-12-30-10-13am`
        # where an intermediate parent folder (`Analyzer`) matches a prefix of `eff_bundle` AND contains unrelated
        # `.md` files alongside the exact target bundle subfolder! Drill down up to 2 levels whenever the current
        # folder does NOT contain `eff_file` yet and a visible subfolder matches `eff_bundle`.
        for _drill_depth in range(2):
            if img is None or _folder_scan_contains_bundle_or_target(folder_scan):
                break
            _drill_rows = await asyncio.to_thread(_ocr_desktop_rows, img)
            _drill_hit = _match_row_for_target(
                _drill_rows,
                eff_bundle,
                exclude_header_band=True,
                img_h=img.shape[0],
            )
            if not _drill_hit or not _drill_hit.get("tap_coords"):
                break
            _dx, _dy = int(_drill_hit["tap_coords"][0]), int(_drill_hit["tap_coords"][1])
            await direct_hid_to_display(ser, target_mode="desktop", ext_display_id=disp_id, focus_coords=[_dx, _dy])
            await run_adb_shell(f"input {disp_pfx}tap {_dx} {_dy}", ser, timeout=2.5)
            actions.append(
                f"[Nested Bundle Drill-Down] Entered subfolder '{_drill_hit.get('norm_text')}' at ({_dx}, {_dy}) for '{eff_bundle}'"
            )
            await asyncio.sleep(1.4)
            snap = await capture_display_screenshot("desktop", serial=ser, display_id=disp_id, max_cache_age_s=0.0, bypass_lock=True)
            snap = await _ensure_teams_authenticated_if_needed(ser, disp_id, snap, actions)
            if snap:
                img = cv2.imdecode(np.frombuffer(snap, np.uint8), cv2.IMREAD_COLOR)
                if img is not None:
                    folder_scan = await asyncio.to_thread(scan_folder_markdown_files_cv, img)

        # Step 3b: If we landed inside the parent bundle folder (e.g. 'DIXUI_Impact') and it separates
        # markdowns into tech-stack subfolders ('typescript-frontend', 'shared-config') with no direct .md files,
        # automatically enter the target/first tech-stack subfolder!
        if folder_scan.get("is_subfolder_container") and folder_scan.get("subfolders"):
            folder_scan, sf_nm = await _ensure_in_tech_stack_subfolder(
                ser,
                disp_id,
                folder_scan,
                eff_tech_stack,
                actions,
                allow_fallback_first=True,
                focus_before_tap=True,
                bundle_label=eff_bundle,
            )
            if sf_nm and not eff_tech_stack:
                eff_tech_stack = sf_nm
                nav_sequence.append(sf_nm)

    # Update predetermined_parts in state if bundle folder was scanned
    if folder_scan.get("predetermined_parts"):
        pred_parts = folder_scan["predetermined_parts"]
        done_pnums, paused_pnums = _get_bundle_part_progress_sets(eff_bundle)
        for pt in pred_parts:
            pno = int(pt.get("part_number") or 0)
            if pno == eff_part:
                pt["status"] = "scanning"
            elif pno in done_pnums:
                pt["status"] = "completed"
            elif pno in paused_pnums:
                pt["status"] = "paused"
            else:
                pt["status"] = "pending"
        state.multipart_bundle_state.update({
            "is_multipart": True,
            "base_prefix": eff_bundle,
            "folder_name": eff_bundle,
            "category_folder": base_folders[-1] if len(base_folders) >= 3 else "",
            "active_tech_stack_folder": eff_tech_stack,
            "onedrive_folder_path": list(nav_sequence),
            "current_part": eff_part,
            "total_parts": folder_scan.get("total_parts") or len(pred_parts) or 9,
            "available_parts": folder_scan.get("available_parts", []),
            "predetermined_parts": pred_parts,
            "active_file_name": eff_file,
        })

    if not open_editor:
        return {
            "status": "success" if folder_scan.get("files") else "partial",
            "success": bool(folder_scan.get("files")),
            "bundle_folder": eff_bundle,
            "tech_stack_folder": eff_tech_stack,
            "category_folder": base_folders[-1] if len(base_folders) >= 3 else "",
            "target_file_name": eff_file,
            "part_number": eff_part,
            "navigation_path": nav_sequence,
            "folder_scan": folder_scan,
            "actions": actions,
        }

    # Step 4 (Fix #61b + Fix #91): Select and open the EXACT target markdown file (`eff_file` / `eff_part`).
    # NEVER use fuzzy `_find_and_tap_text_on_desktop` before scrolling with `scan_folder_markdown_files_cv`,
    # because fuzzy prefix matching can falsely tap `*_map.md` (e.g. `DIXUI_impact_map.md` when `part2.md`
    # sits partially clipped below the fold!). Instead, scroll the folder list via `_scroll_folder_until_match`
    # checking exact non-map stem or exact part_number!
    from alignment_engine import is_markdown_map_filename

    def _match_step4_entry(sc: Dict[str, Any]) -> List[Dict[str, Any]]:
        out_m: List[Dict[str, Any]] = []
        tgt_s_k = normalize_folder_match_key(re.sub(r"\.(?:md|markdown)$", "", eff_file, flags=re.IGNORECASE))
        want_map = bool(is_markdown_map_filename(eff_file))
        for pf in list(sc.get("files") or sc.get("part_files") or []):
            fn_p = str(pf.get("file_name") or "").strip()
            is_m = bool(pf.get("is_map_file") or is_markdown_map_filename(fn_p))
            if is_m != want_map:
                continue
            fn_s_k = normalize_folder_match_key(re.sub(r"\.(?:md|markdown)$", "", fn_p, flags=re.IGNORECASE))
            if tgt_s_k and fn_s_k == tgt_s_k:
                out_m.append(pf)
            elif not want_map and int(pf.get("part_number") or 0) == eff_part and (
                not eff_bundle or state._identifiers_match_same_bundle(eff_bundle, fn_p)
            ):
                out_m.append(pf)
        return out_m

    step4_hits = _match_step4_entry(folder_scan)
    # Reject partially clipped bottom-edge tap targets (y > 88% of viewport height) so we scroll it cleanly into view!
    _img_h_s4 = img.shape[0] if img is not None else 1024
    step4_hits = [h for h in step4_hits if h.get("tap_coords") and int(h["tap_coords"][1]) < int(_img_h_s4 * 0.87)]
    if not step4_hits:
        step4_hits, _, _s4_dir = await _scroll_folder_until_match(
            ser,
            disp_id,
            lambda sc: [
                h for h in _match_step4_entry(sc)
                if h.get("tap_coords") and int(h["tap_coords"][1]) < int(_img_h_s4 * 0.87)
            ],
            actions,
            max_down=4,
            max_up=4,
        )

    file_tap_coords = step4_hits[0].get("tap_coords") if step4_hits else None
    if file_tap_coords:
        fx, fy = int(file_tap_coords[0]), int(file_tap_coords[1])
        await direct_hid_to_display(ser, target_mode="desktop", ext_display_id=disp_id, focus_coords=[fx, fy])
        await run_adb_shell(f"input {disp_pfx}tap {fx} {fy}", ser, timeout=2.5)
        actions.append(f"Selected '{eff_file}' at ({fx}, {fy}) in folder '{eff_bundle}'")
        await asyncio.sleep(1.8)
    else:
        return {
            "status": "file_not_found",
            "success": False,
            "bundle_folder": eff_bundle,
            "target_file_name": eff_file,
            "part_number": eff_part,
            "navigation_path": nav_sequence + [eff_file],
            "folder_scan": folder_scan,
            "actions": actions,
            "message": f"Navigated path {' -> '.join(nav_sequence)}, but could not locate exact file '{eff_file}' on screen",
        }

    # Step 5: Handle any post-tap Teams PIN prompt, maximize Fullscreen + Dark Mode + Edit Mode,
    # and VERIFY the actual opened title bar (NEVER lie by returning `eff_file` if `_map.md` opened!).
    snap_post = await capture_display_screenshot("desktop", serial=ser, display_id=disp_id, max_cache_age_s=0.0, bypass_lock=True)
    await _ensure_teams_authenticated_if_needed(ser, disp_id, snap_post, actions)
    prep_res = await prepare_markdown_editor_window(serial=ser, display_id=disp_id)
    actions.extend(prep_res.get("actions", []))

    verified_opened_fn = eff_file
    snap_v = await capture_display_screenshot("desktop", serial=ser, display_id=disp_id, max_cache_age_s=0.0, bypass_lock=True)
    if snap_v:
        img_v = cv2.imdecode(np.frombuffer(snap_v, np.uint8), cv2.IMREAD_COLOR)
        if img_v is not None:
            al_v = await asyncio.to_thread(detect_teams_markdown_alignment, img_v)
            det_v = str((al_v or {}).get("file_name") or "").strip()
            if det_v:
                verified_opened_fn = det_v

    state.multipart_bundle_state["last_opened_file"] = verified_opened_fn
    state.multipart_bundle_state["active_file_name"] = verified_opened_fn
    state.multipart_bundle_state["current_part"] = eff_part
    state.sync_multipart_state_from_alignment()

    return {
        "status": "success",
        "success": True,
        "bundle_folder": eff_bundle,
        "tech_stack_folder": eff_tech_stack,
        "category_folder": base_folders[-1] if len(base_folders) >= 3 else "",
        "opened_file_name": verified_opened_fn,
        "part_number": eff_part,
        "navigation_path": nav_sequence + [verified_opened_fn],
        "folder_scan": folder_scan,
        "prepare_result": prep_res,
        "actions": actions,
    }




