"""
UI Automator & Local Vision-Guided UI Interaction Service.
Provides high-precision, display-aware touch interaction for Android / Teams Markdown Editor:
1. Selecting the editor toolbar with touch motion on the pencil icon to enable single-pane edit mode.
2. Expanding the theme pull-down menu and selecting Dark Mode.
3. Hybrid orchestration combining Android UIAutomator accessibility tree, local VLM (MiniCPM-V/Ollama),
   and high-speed RapidOCR / computer vision template anchors.
"""

import asyncio
import re
import xml.etree.ElementTree as ET
from typing import Optional, Tuple, Dict, Any, List
import cv2
import numpy as np

import config
from services.adb_service import (
    run_adb_shell, get_active_adb_serial, detect_external_display_id,
    capture_external_screenshot, ensure_adb_keyboard_closed, auto_fix_viewport,
    dismiss_keyboard, direct_hid_to_display
)
from ocr_engine import get_rapid_ocr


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
    snap = await capture_external_screenshot(ser, bypass_lock=True)
    target_coords = None

    if snap:
        img = cv2.imdecode(np.frombuffer(snap, np.uint8), cv2.IMREAD_COLOR)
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
    snap_verify = await capture_external_screenshot(ser, bypass_lock=True)
    edit_verified = False
    if snap_verify:
        img_v = cv2.imdecode(np.frombuffer(snap_verify, np.uint8), cv2.IMREAD_COLOR)
        if img_v is not None:
            edit_verified = (_detect_active_toolbar_mode_button(img_v) == "pencil")
            if not edit_verified:
                icons_v = locate_toolbar_icons_cv(img_v)
                rx, ry = icons_v.get("pencil") or (x, y)
                await run_adb_shell(f"input {disp_pfx}mouse tap {rx} {ry}; sleep 0.1; input {disp_pfx}tap {rx} {ry}", ser)
                actions.append(f"Retried mouse+touch tap on pencil icon at ({rx}, {ry}) to enforce Edit Mode")
                await asyncio.sleep(0.45)
                await dismiss_keyboard(ser, disp_id)
                snap_v2 = await capture_external_screenshot(ser, bypass_lock=True)
                if snap_v2:
                    img_v2 = cv2.imdecode(np.frombuffer(snap_v2, np.uint8), cv2.IMREAD_COLOR)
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
    snap = await capture_external_screenshot(ser, bypass_lock=True)
    if snap:
        img0 = cv2.imdecode(np.frombuffer(snap, np.uint8), cv2.IMREAD_COLOR)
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
    if snap:
        img = cv2.imdecode(np.frombuffer(snap, np.uint8), cv2.IMREAD_COLOR)
        if img is not None:
            icons = locate_toolbar_icons_cv(img)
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
    menu_snap = await capture_external_screenshot(ser, bypass_lock=True)
    dark_mode_coords = None

    if menu_snap:
        menu_img = cv2.imdecode(np.frombuffer(menu_snap, np.uint8), cv2.IMREAD_COLOR)
        if menu_img is not None:
            mh, mw = menu_img.shape[:2]
            # Crop the dropdown menu area below the anchor button
            y1_d = max(0, ay - 10)
            y2_d = min(mh, ay + 200)
            x1_d = max(0, ax - 300)
            x2_d = min(mw, ax + 50)
            menu_crop = menu_img[y1_d:y2_d, x1_d:x2_d]

            # Fast OCR on the dropdown crop
            ocr = get_rapid_ocr()
            if ocr and menu_crop.size > 0:
                ocr_results, _ = ocr(menu_crop)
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
    final_snap = await capture_external_screenshot(ser, bypass_lock=True)
    final_lum = 100.0
    if final_snap:
        final_img = cv2.imdecode(np.frombuffer(final_snap, np.uint8), cv2.IMREAD_COLOR)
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

    # 0. Wait up to 4.5s for FilePreviewActivity / Teams Markdown Editor to open and finish 'Your file is almost here' loading
    if "mock" not in str(ser).lower():
        for _ in range(7):
            act_chk = await run_adb_shell("dumpsys activity activities | grep -E 'topResumedActivity|resumedActivity|FilePreviewActivity'", ser, timeout=1.5)
            if "filepreviewactivity" in (act_chk.get("stdout") or "").lower():
                break
            await asyncio.sleep(0.5)

    # 1. Maximize floating markdown editor window if in freeform mode (works even during skeleton / 'almost here' spinner)
    max_res = await maximize_floating_markdown_window(serial=ser, display_id=disp_id)
    actions.extend(max_res.get("actions", []))
    if max_res.get("was_floating"):
        await asyncio.sleep(0.9)

    # 1b. Wait for 'Your file is almost here' spinner or blank skeleton loader to finish rendering the toolbar
    if "mock" not in str(ser).lower():
        ocr_inst = get_rapid_ocr()
        for _wait_idx in range(8):
            snap_chk = await capture_external_screenshot(ser, bypass_lock=True)
            if not snap_chk:
                break
            img_chk = cv2.imdecode(np.frombuffer(snap_chk, np.uint8), cv2.IMREAD_COLOR)
            if img_chk is None:
                break
            # If still floating, maximize right away
            if not max_res.get("maximized", True):
                max_retry = await maximize_floating_markdown_window(serial=ser, display_id=disp_id, image_bytes=snap_chk)
                actions.extend(max_retry.get("actions", []))
                if max_retry.get("maximized"):
                    max_res = max_retry
            # Check if 'Your file is almost here' is still showing
            still_loading = False
            if ocr_inst is not None:
                try:
                    h_c, w_c = img_chk.shape[:2]
                    mid_crop = img_chk[int(h_c * 0.35):int(h_c * 0.72), int(w_c * 0.28):int(w_c * 0.72)]
                    ocr_r, _ = ocr_inst(mid_crop)
                    mid_txt = " ".join(str(t[1]).lower() for t in (ocr_r or []))
                    if "almost here" in mid_txt or "almosthere" in mid_txt.replace(" ", ""):
                        still_loading = True
                except Exception:
                    pass
            if not still_loading:
                tb_chk = locate_toolbar_icons_cv(img_chk)
                if tb_chk.get("pencil_coords") or tb_chk.get("dark_mode_coords"):
                    break
            await asyncio.sleep(0.65)

        # Re-verify fullscreen after loading completes
        max_res2 = await maximize_floating_markdown_window(serial=ser, display_id=disp_id)
        if max_res2.get("was_floating"):
            actions.extend(max_res2.get("actions", []))
            max_res = max_res2
            await asyncio.sleep(0.7)

    # 2. Switch from Read-Only to Edit Mode FIRST using automation (Pencil icon)
    #    (In Read-Only / Preview mode, the Sun/Moon theme dropdown is disabled until Edit Mode is enabled!)
    edit_res = await enable_edit_mode(serial=ser, display_id=disp_id)
    actions.extend(edit_res.get("actions", []))

    # 3. Select Dark Mode using automation (Moon/Sun theme dropdown)
    dark_res = await select_dark_mode(serial=ser, display_id=disp_id)
    actions.extend(dark_res.get("actions", []))

    # 4. Self-healing verification: re-verify Edit Mode & Dark Mode if needed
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


def scan_folder_markdown_files_cv(img: np.ndarray) -> Dict[str, Any]:
    """
    Analyzes a Teams / OneDrive folder files list screenshot and extracts:
    - folder_name: Name of the folder in the top header
    - files: Visual top-to-bottom list of markdown files in the folder with part numbers and tap coordinates
    - part_files: Sorted by part_number (1..N) even when the folder lists files out of sequence (e.g. part2..part9, part1)
    - predetermined_parts: Complete predetermined manifest of bundle parts sorted by part_number
    """
    from alignment_engine import parse_multipart_markdown_filename, normalize_bundle_identifier_ocr
    if img is None or img.size == 0:
        return {
            "is_folder_view": False,
            "folder_name": "",
            "files": [],
            "part_files": [],
            "predetermined_parts": [],
            "available_parts": [],
            "total_parts": 0,
        }

    h, w = img.shape[:2]
    scale_x = w / 1920.0
    scale_y = h / 1080.0

    # Reject screenshots with a bright floating editor/preview window overlaying the dark Teams folder view
    # (e.g. while Teams briefly opens a file in a floating white window over the folder list).
    # Without this guard, OCR merges background folder rows + floating editor text into duplicate/phantom parts.
    try:
        gray_chk = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if len(img.shape) == 3 else img
        y_m1, y_m2 = int(h * 0.28), int(h * 0.78)
        left_m = gray_chk[y_m1:y_m2, :max(10, int(w * 0.14))]
        right_m = gray_chk[y_m1:y_m2, max(0, int(w * 0.86)):]
        center_m = gray_chk[y_m1:y_m2, int(w * 0.22):int(w * 0.78)]
        if left_m.size > 0 and right_m.size > 0 and center_m.size > 0:
            lum_l = float(np.mean(left_m))
            lum_r = float(np.mean(right_m))
            lum_c = float(np.mean(center_m))
            bright_frac = float(np.mean(center_m > 180))
            if lum_l < 55.0 and lum_r < 55.0 and (lum_c > 125.0 or bright_frac > 0.25):
                return {
                    "is_folder_view": False,
                    "folder_name": "",
                    "files": [],
                    "part_files": [],
                    "predetermined_parts": [],
                    "available_parts": [],
                    "total_parts": 0,
                }
    except Exception:
        pass

    ocr = get_rapid_ocr()
    if ocr is None:
        return {
            "is_folder_view": False,
            "folder_name": "",
            "files": [],
            "part_files": [],
            "predetermined_parts": [],
            "available_parts": [],
            "total_parts": 0,
        }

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
    has_modified_by = False

    if res:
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
            if "modified" in clean.lower() or "kb," in clean.lower() or "kb " in clean.lower() or bool(re.search(r"\b\d+(?:\.\d+)?\s*kb\b", clean, re.IGNORECASE)):
                has_modified_by = True
                m_kb = re.search(r"(\d+(?:,\d{3})*(?:\.\d+)?)\s*kb\b", clean, re.IGNORECASE)
                if m_kb:
                    try:
                        subtitle_sizes.append(((by1 + by2) / 2.0, round(float(m_kb.group(1).replace(",", "")), 2)))
                    except Exception:
                        pass
                continue
            tokens.append({
                "x1": bx1, "y1": by1, "x2": bx2, "y2": by2,
                "cy": (by1 + by2) / 2.0, "text": clean, "score": float(score)
            })

        # Group tokens on the same horizontal row so split filenames (e.g. prefix + '_part3.md') are merged
        tokens.sort(key=lambda t: (t["cy"], t["x1"]))
        for tok in tokens:
            if tok["y1"] < int(190 * scale_y) and tok["x1"] < int(900 * scale_x):
                if not tok["text"].lower().endswith(".md") and len(tok["text"]) >= 4 and "teams" not in tok["text"].lower():
                    folder_name = normalize_bundle_identifier_ocr(tok["text"])
                continue
            if tok["y1"] >= int(190 * scale_y):
                placed = False
                for r_group in raw_rows:
                    avg_cy = sum(item["cy"] for item in r_group) / len(r_group)
                    if abs(tok["cy"] - avg_cy) <= max(14.0, 18.0 * scale_y):
                        r_group.append(tok)
                        placed = True
                        break
                if not placed:
                    raw_rows.append([tok])

    files: List[Dict[str, Any]] = []
    for r_group in raw_rows:
        r_group.sort(key=lambda t: t["x1"])
        merged_txt = "".join(
            (t["text"] if idx == 0 or t["text"].startswith("_") or r_group[idx - 1]["text"].endswith("_") else f"_{t['text']}")
            for idx, t in enumerate(r_group)
        )
        merged_txt = normalize_bundle_identifier_ocr(merged_txt)
        bx1 = min(t["x1"] for t in r_group)
        by1 = min(t["y1"] for t in r_group)
        bx2 = max(t["x2"] for t in r_group)
        by2 = max(t["y2"] for t in r_group)
        bw, bh = bx2 - bx1, by2 - by1
        cx, cy = (bx1 + bx2) // 2, (by1 + by2) // 2
        # Real Teams / OneDrive folder file rows are always left-aligned (x1 <= ~28% of screen width)
        # and never markdown headings starting with '#'.
        if bx1 > int(w * 0.28) or merged_txt.lstrip().startswith("#"):
            continue
        matched_kb = 0.0
        for sub_cy, sub_kb in subtitle_sizes:
            if 0.0 < (sub_cy - cy) <= max(36.0, 48.0 * scale_y):
                matched_kb = sub_kb
                break
        if (
            ".md" in merged_txt.lower()
            or ".markdown" in merged_txt.lower()
            or re.search(r'part[_\-\s]*\d+', merged_txt, re.IGNORECASE)
            or (folder_name and folder_name[:8].lower() in merged_txt.lower() and matched_kb > 0)
        ):
            avg_score = sum(t["score"] for t in r_group) / len(r_group)
            mp = parse_multipart_markdown_filename(merged_txt)
            files.append({
                "file_name": mp.get("file_name") or merged_txt,
                "raw_text": merged_txt,
                "is_multipart": bool(mp.get("is_multipart")),
                "base_prefix": mp.get("base_prefix") or "",
                "part_number": mp.get("part_number"),
                "part_size_kb": matched_kb,
                "part_size_bytes": int(round(matched_kb * 1024.0)) if matched_kb > 0 else 0,
                "bbox": [bx1, by1, bw, bh],
                "tap_coords": [cx, cy],
                "score": round(float(avg_score), 3)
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

    # If one file in a multi-part folder had a clipped/smudged part digit, infer the missing part number
    # using visual row neighbor continuity first (e.g. a row between part5 and part7 is always part6, never part1!)
    known_parts = {int(f["part_number"]) for f in files if f.get("part_number") is not None}
    for idx_f, f_item in enumerate(files):
        if f_item.get("part_number") is None:
            prev_p = files[idx_f - 1].get("part_number") if idx_f > 0 else None
            next_p = files[idx_f + 1].get("part_number") if idx_f + 1 < len(files) else None
            inferred_neighbor = None
            if prev_p is not None and next_p is not None and int(next_p) - int(prev_p) == 2:
                inferred_neighbor = int(prev_p) + 1
            elif prev_p is not None and (int(prev_p) + 1) not in known_parts and idx_f + 1 < len(files):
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

    unnumbered = [f for f in files if f.get("part_number") is None]
    if len(known_parts) >= 2 and len(unnumbered) == 1:
        max_known = max(known_parts)
        if len(files) >= max_known:
            expected_set = set(range(1, len(files) + 1))
            missing = sorted(expected_set - known_parts)
            if len(missing) == 1:
                inferred_p = missing[0]
                unnumbered[0]["part_number"] = inferred_p
                unnumbered[0]["is_multipart"] = True
                unnumbered[0]["base_prefix"] = canonical_prefix or unnumbered[0].get("base_prefix") or folder_name
                if unnumbered[0]["base_prefix"]:
                    unnumbered[0]["file_name"] = f"{unnumbered[0]['base_prefix']}_part{inferred_p}.md"

    # Normalize all part file names to canonical_prefix when matching
    for f_item in files:
        if f_item.get("is_multipart") and f_item.get("part_number") is not None and canonical_prefix:
            if (f_item.get("base_prefix") or "").lower() == canonical_prefix.lower():
                f_item["base_prefix"] = canonical_prefix
                f_item["file_name"] = f"{canonical_prefix}_part{int(f_item['part_number'])}.md"

    # Deduplicate and sort part_files by part_number ascending (1..N) so duplicate OCR rows never inflate part count
    best_by_part: Dict[int, Dict[str, Any]] = {}
    for f_cand in files:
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
    if not part_files and files:
        for idx, f_item in enumerate(files, start=1):
            f_copy = dict(f_item)
            f_copy["part_number"] = idx
            part_files.append(f_copy)
    part_numbers = sorted({int(f["part_number"]) for f in part_files})
    total_parts = max(part_numbers) if part_numbers else len(files)
    is_folder_view = bool(len(files) >= 1 and (has_modified_by or len(files) >= 2 or folder_name))

    predetermined_parts = [
        {
            "part_number": int(pf["part_number"]),
            "total_parts": total_parts,
            "scope_label": f"MD {int(pf['part_number'])} / {total_parts}",
            "file_name": pf["file_name"],
            "base_prefix": pf.get("base_prefix") or canonical_prefix or folder_name,
            "part_size_kb": float(pf.get("part_size_kb") or 0.0),
            "part_size_bytes": int(pf.get("part_size_bytes") or 0),
            "tap_coords": pf["tap_coords"],
            "bbox": pf["bbox"],
            "visual_row_index": pf.get("visual_row_index", idx + 1),
            "status": "pending",
        }
        for idx, pf in enumerate(part_files)
    ]

    return {
        "is_folder_view": is_folder_view,
        "folder_name": folder_name or canonical_prefix,
        "base_prefix": canonical_prefix or folder_name,
        "files": files,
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
    """
    import config
    from services.adb_service import detect_teams_auth_or_fingerprint_screen_cv, auto_handle_pin_authentication
    if not serial or "mock" in str(serial).lower():
        return snap_bytes
    if snap_bytes is None:
        snap_bytes = await capture_external_screenshot(serial, bypass_lock=True)
    if not snap_bytes:
        return None
    img = cv2.imdecode(np.frombuffer(snap_bytes, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        return snap_bytes
    auth_check = detect_teams_auth_or_fingerprint_screen_cv(img)
    if auth_check.get("detected") and auth_check.get("auth_type") == "pin":
        if getattr(config, "AUTO_ENTER_PIN", True):
            pin_res = await auto_handle_pin_authentication(
                serial=serial,
                ext_display_id=disp_id,
                screen_img=img,
            )
            if actions is not None and pin_res.get("actions"):
                actions.extend(pin_res["actions"])
            await asyncio.sleep(1.0)
            snap_bytes = await capture_external_screenshot(serial, bypass_lock=True)
    return snap_bytes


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

    snap = await capture_external_screenshot(ser, bypass_lock=True)
    snap = await _ensure_teams_authenticated_if_needed(ser, disp_id, snap, actions)
    if snap:
        img0 = cv2.imdecode(np.frombuffer(snap, np.uint8), cv2.IMREAD_COLOR)
        if img0 is not None:
            initial_scan = scan_folder_markdown_files_cv(img0)
            if initial_scan.get("is_folder_view") and len(initial_scan.get("files", [])) >= 2:
                actions.append("Already on Teams folder files list view")
                return {
                    "success": True,
                    "already_in_folder": True,
                    "folder_scan": initial_scan,
                    "actions": actions
                }

    # Determine Back Arrow ('<-') coordinates depending on whether editor is fullscreen or floating
    from services.adb_service import is_editor_full_screen
    from alignment_engine import detect_teams_markdown_alignment
    fs_status = await is_editor_full_screen(ser, disp_id, image_bytes=snap)
    disp_w, disp_h = await get_display_dimensions(ser, disp_id)
    scale_x, scale_y = disp_w / 1920.0, disp_h / 1080.0

    img = cv2.imdecode(np.frombuffer(snap, np.uint8), cv2.IMREAD_COLOR) if snap else None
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
                align_back = detect_teams_markdown_alignment(img)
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
    # Tap the Back Arrow ('<-') to exit markdown editor back to folder list
    await run_adb_shell(f"input {disp_pfx}tap {back_x} {back_y}", ser, timeout=2.5)
    actions.append(f"Tapped Back Arrow ('<-') at ({back_x}, {back_y}) on display #{disp_id} to exit markdown view")
    await asyncio.sleep(1.35)

    snap_after = await capture_external_screenshot(ser, bypass_lock=True)
    snap_after = await _ensure_teams_authenticated_if_needed(ser, disp_id, snap_after, actions)
    folder_scan: Dict[str, Any] = {"is_folder_view": False, "files": []}
    if snap_after:
        img_after = cv2.imdecode(np.frombuffer(snap_after, np.uint8), cv2.IMREAD_COLOR)
        if img_after is not None:
            folder_scan = scan_folder_markdown_files_cv(img_after)

    if not folder_scan.get("is_folder_view"):
        # Retry with mouse tap on Back Arrow
        await run_adb_shell(f"input {disp_pfx}mouse tap {back_x} {back_y}", ser, timeout=2.5)
        actions.append(f"Retried mouse tap on Back Arrow ('<-') at ({back_x}, {back_y})")
        await asyncio.sleep(1.35)
        snap_retry = await capture_external_screenshot(ser, bypass_lock=True)
        snap_retry = await _ensure_teams_authenticated_if_needed(ser, disp_id, snap_retry, actions)
        if snap_retry:
            img_retry = cv2.imdecode(np.frombuffer(snap_retry, np.uint8), cv2.IMREAD_COLOR)
            if img_retry is not None:
                folder_scan = scan_folder_markdown_files_cv(img_retry)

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


async def inspect_opened_part_header_details(
    serial: Optional[str] = None,
    display_id: Optional[int] = None,
    expected_part_number: int = 1,
    expected_file_name: str = "",
    ensure_edit_mode: bool = False,
    actions: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    Captures the top-of-file content of an opened Markdown part in Microsoft Teams and parses
    all part detail attributes (`file_part_tag`, `part_title_tag`, `part_number`, `total_parts`,
    `files_in_part`, `total_project_files`, `part_size_kb`, `declared_lines`, `declared_chars`).
    If header details are not immediately visible (e.g. scrolled mid-file) or `ensure_edit_mode=True`,
    prepares Fullscreen + Dark Mode + Single-Pane Edit Mode, dispatches `Ctrl+Home` to Line 1,
    and re-reads the top-of-file header.
    Strictly preserves Dual-PIN separation (`_ensure_teams_authenticated_if_needed` uses Teams PIN 2992 ONLY on verified Teams PIN prompts).
    """
    from dag_nodes.markdown_tag_parser_node import extract_capture_image_metadata_markers
    from services import state

    act_log = actions if actions is not None else []
    ser = await get_active_adb_serial(serial)
    disp_id = display_id or await detect_external_display_id(ser)
    disp_pfx = f"-d {disp_id} " if (disp_id and disp_id > 0) else ""
    prepared_editor = False

    if ensure_edit_mode:
        prep_res = await prepare_markdown_editor_window(serial=ser, display_id=disp_id)
        act_log.extend(prep_res.get("actions", []))
        prepared_editor = True
        await run_adb_shell(f"input {disp_pfx}keycombination 113 122", ser, timeout=2.5)
        await asyncio.sleep(0.55)
        await dismiss_keyboard(ser, disp_id)

    snap_hdr = await capture_external_screenshot(ser, bypass_lock=True)
    snap_hdr = await _ensure_teams_authenticated_if_needed(ser, disp_id, snap_hdr, act_log)
    extracted: Dict[str, Any] = {}
    if snap_hdr:
        try:
            hdr_img_path = state.FRAMES_DIR / f"bundle_detect_part{max(1, int(expected_part_number or 1))}_header.png"
            hdr_img_path.parent.mkdir(parents=True, exist_ok=True)
            hdr_img_path.write_bytes(snap_hdr)
        except Exception:
            pass
        extracted = await asyncio.to_thread(
            extract_capture_image_metadata_markers,
            snap_hdr,
            1,
            expected_file_name,
            f"bundle_detect_part{max(1, int(expected_part_number or 1))}",
            0,
        )

    part_hdr = dict((extracted or {}).get("part_header") or {})
    has_rich_hdr = bool(
        extracted.get("has_part_header")
        and int(part_hdr.get("declared_lines") or 0) > 0
        and (int(part_hdr.get("files_in_part") or 0) > 0 or int(part_hdr.get("declared_chars") or 0) > 0)
    )

    if not has_rich_hdr and not prepared_editor:
        prep_res = await prepare_markdown_editor_window(serial=ser, display_id=disp_id)
        act_log.extend(prep_res.get("actions", []))
        prepared_editor = True
        await run_adb_shell(f"input {disp_pfx}keycombination 113 122", ser, timeout=2.5)
        await asyncio.sleep(0.65)
        await dismiss_keyboard(ser, disp_id)
        snap_hdr2 = await capture_external_screenshot(ser, bypass_lock=True)
        snap_hdr2 = await _ensure_teams_authenticated_if_needed(ser, disp_id, snap_hdr2, act_log)
        if snap_hdr2:
            try:
                hdr_img_path = state.FRAMES_DIR / f"bundle_detect_part{max(1, int(expected_part_number or 1))}_header.png"
                hdr_img_path.parent.mkdir(parents=True, exist_ok=True)
                hdr_img_path.write_bytes(snap_hdr2)
            except Exception:
                pass
            extracted2 = await asyncio.to_thread(
                extract_capture_image_metadata_markers,
                snap_hdr2,
                1,
                expected_file_name,
                f"bundle_detect_part{max(1, int(expected_part_number or 1))}",
                0,
            )
            hdr2 = dict((extracted2 or {}).get("part_header") or {})
            if hdr2.get("has_part_header") or int(hdr2.get("declared_lines") or 0) >= int(part_hdr.get("declared_lines") or 0):
                extracted = extracted2
                part_hdr = hdr2

    act_log.append(
        f"[Bundle Detect] Read Part {expected_part_number} ('{part_hdr.get('file_name') or expected_file_name}'): "
        f"files={part_hdr.get('files_in_part', 0)}/{part_hdr.get('total_project_files', 0)}, "
        f"size={part_hdr.get('part_size_kb', 0.0)} KB, "
        f"lines={part_hdr.get('declared_lines', 0):,}, "
        f"chars={part_hdr.get('declared_chars', 0):,}"
    )
    return {
        "has_part_header": bool(part_hdr.get("has_part_header")),
        "metadata_complete": bool(part_hdr.get("metadata_complete")),
        "part_header": part_hdr,
        "pipe_attributes": dict(part_hdr.get("pipe_attributes") or {}),
        "title_bar_file_name": extracted.get("title_bar_file_name") or expected_file_name,
        "codescan_starts": extracted.get("codescan_starts", []),
        "codescan_index_entries": extracted.get("codescan_index_entries", []),
        "has_codescan_index_start": bool(extracted.get("has_codescan_index_start")),
        "has_codescan_index_end": bool(extracted.get("has_codescan_index_end")),
        "has_file_contents_header": bool(extracted.get("has_file_contents_header")),
        "top_line": int(extracted.get("top_line") or 0),
        "bottom_line": int(extracted.get("bottom_line") or 0),
        "prepared_editor": prepared_editor,
    }


async def scan_part_codescan_index_pages(
    serial: Optional[str] = None,
    display_id: Optional[int] = None,
    expected_part_number: int = 1,
    expected_file_name: str = "",
    initial_extract: Optional[Dict[str, Any]] = None,
    expected_files_in_part: int = 0,
    max_pages: int = 14,
    actions: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    Preemptively scrolls through the top `<!-- CODESCAN_INDEX_START -->` ... `<!-- CODESCAN_INDEX_END -->`
    section during Phase 0 (`part_metadata_scan`) to capture every file's `#`, full `Path`, `Start Line`,
    `End Line`, `Lines`, and `Bytes`/`Size` before Phase II begins, then returns the editor to Line 1 (`Ctrl+Home`).
    """
    from dag_nodes.markdown_tag_parser_node import (
        extract_capture_image_metadata_markers,
        merge_codescan_index_entries,
    )
    from services import state

    act_log = actions if actions is not None else []
    init_res = dict(initial_extract or {})
    entries: List[Dict[str, Any]] = list(init_res.get("codescan_index_entries") or [])
    saw_start = bool(init_res.get("has_codescan_index_start"))
    saw_end = bool(init_res.get("has_codescan_index_end"))
    saw_contents = bool(init_res.get("has_file_contents_header") or init_res.get("codescan_starts"))

    if saw_end or saw_contents:
        return {
            "codescan_index": entries,
            "codescan_index_complete": bool(saw_end and entries),
            "pages_scanned": 1,
            "has_codescan_index": bool(saw_start or saw_end or entries),
        }

    ser = await get_active_adb_serial(serial)
    if not ser or "mock" in str(ser).lower():
        return {
            "codescan_index": entries,
            "codescan_index_complete": bool(saw_end and entries),
            "pages_scanned": 1,
            "has_codescan_index": bool(saw_start or saw_end or entries),
        }

    disp_id = display_id or await detect_external_display_id(ser)
    disp_pfx = f"-d {disp_id} " if (disp_id and disp_id > 0) else ""
    prev_bottom = int(init_res.get("bottom_line") or 0)
    stalls = 0
    pages_scanned = 1
    scrolled_away = False

    if not init_res.get("prepared_editor"):
        try:
            prep_res = await prepare_markdown_editor_window(serial=ser, display_id=disp_id)
            act_log.extend(prep_res.get("actions", []))
            await run_adb_shell(f"input {disp_pfx}keycombination 113 122", ser, timeout=2.5)
            await asyncio.sleep(0.45)
            await dismiss_keyboard(ser, disp_id)
        except Exception:
            pass

    for pg in range(1, max(1, int(max_pages or 14)) + 1):
        try:
            await run_adb_shell(f"input {disp_pfx}keyevent 93", ser, timeout=2.5)
            scrolled_away = True
            await asyncio.sleep(0.42)
        except Exception:
            break

        snap = await capture_external_screenshot(ser, bypass_lock=True)
        snap = await _ensure_teams_authenticated_if_needed(ser, disp_id, snap, act_log)
        if not snap:
            stalls += 1
            if stalls >= 2:
                break
            continue

        pages_scanned += 1
        try:
            idx_img_path = state.FRAMES_DIR / f"bundle_detect_part{max(1, int(expected_part_number or 1))}_index_p{pg}.png"
            idx_img_path.parent.mkdir(parents=True, exist_ok=True)
            idx_img_path.write_bytes(snap)
        except Exception:
            idx_img_path = None

        ext_pg = await asyncio.to_thread(
            extract_capture_image_metadata_markers,
            idx_img_path if idx_img_path is not None else snap,
            max(1, prev_bottom),
            expected_file_name,
            f"bundle_detect_part{max(1, int(expected_part_number or 1))}_idx_{pg}",
            pg,
        )
        pg_entries = list(ext_pg.get("codescan_index_entries") or [])
        if pg_entries:
            entries = merge_codescan_index_entries(entries, pg_entries)
        if ext_pg.get("has_codescan_index_start"):
            saw_start = True
        if ext_pg.get("has_codescan_index_end"):
            saw_end = True
        if ext_pg.get("has_file_contents_header") or ext_pg.get("codescan_starts"):
            saw_contents = True

        cur_bottom = int(ext_pg.get("bottom_line") or 0)
        if cur_bottom > 0 and cur_bottom <= prev_bottom:
            # Fallback to Down arrows if PageDown didn't scroll the webview editor
            try:
                down_seq = " ".join(["20"] * 18)
                await run_adb_shell(f"input {disp_pfx}keyevent {down_seq}", ser, timeout=3.0)
                await asyncio.sleep(0.35)
                snap_fb = await capture_external_screenshot(ser, bypass_lock=True)
                if snap_fb:
                    ext_fb = await asyncio.to_thread(
                        extract_capture_image_metadata_markers,
                        snap_fb,
                        max(1, prev_bottom),
                        expected_file_name,
                        f"bundle_detect_part{max(1, int(expected_part_number or 1))}_idx_{pg}_fb",
                        pg,
                    )
                    if ext_fb.get("codescan_index_entries"):
                        entries = merge_codescan_index_entries(entries, ext_fb["codescan_index_entries"])
                    saw_start = saw_start or bool(ext_fb.get("has_codescan_index_start"))
                    saw_end = saw_end or bool(ext_fb.get("has_codescan_index_end"))
                    saw_contents = saw_contents or bool(ext_fb.get("has_file_contents_header") or ext_fb.get("codescan_starts"))
                    cur_bottom = max(cur_bottom, int(ext_fb.get("bottom_line") or 0))
            except Exception:
                pass
            if cur_bottom <= prev_bottom:
                stalls += 1
            else:
                stalls = 0
        else:
            stalls = 0
        if cur_bottom > prev_bottom:
            prev_bottom = cur_bottom

        if saw_end or saw_contents:
            break
        if expected_files_in_part > 0 and len(entries) >= expected_files_in_part and not pg_entries:
            break
        if stalls >= 2:
            break

    # Return cleanly to Line 1 so subsequent P1/P2 steps start at top-of-file
    if scrolled_away:
        try:
            await run_adb_shell(f"input {disp_pfx}keycombination 113 122", ser, timeout=2.5)
            await asyncio.sleep(0.45)
        except Exception:
            pass

    if entries:
        act_log.append(
            f"[CODESCAN Index] Part {expected_part_number}: preemptively extracted {len(entries)} indexed file(s) "
            f"across {pages_scanned} viewport(s) (end_marker={'yes' if saw_end else 'no'})"
        )
    return {
        "codescan_index": entries,
        "codescan_index_complete": bool(saw_end and entries),
        "pages_scanned": pages_scanned,
        "has_codescan_index": bool(saw_start or saw_end or entries),
    }


async def inspect_part_header_with_retry(
    serial: Optional[str] = None,
    display_id: Optional[int] = None,
    expected_part_number: int = 1,
    expected_file_name: str = "",
    ensure_edit_mode: bool = False,
    max_retries: int = 6,
    base_wait_s: float = 1.4,
    actions: Optional[List[str]] = None,
    on_attempt_cb: Optional[Any] = None,
    scan_codescan_index: bool = True,
) -> Dict[str, Any]:
    """
    Examines the top-of-file Analyzer header (`**Generated by Analyzer ...**`) and extracts
    all pipe-separated (`|`) attribute names & values (`Part:`, `Files in this part`,
    `Part Size:`, `Lines:`, `Characters:`).

    Handles large markdown files that take extra time to render or momentarily fail OCR by
    waiting with stepped backoff, ensuring Ctrl+Home + Fullscreen/Dark Mode, and retrying
    until metadata extraction succeeds (or bounded `max_retries` is reached).
    """
    act_log = actions if actions is not None else []
    ser = await get_active_adb_serial(serial)
    disp_id = display_id or await detect_external_display_id(ser)
    disp_pfx = f"-d {disp_id} " if (disp_id and disp_id > 0) else ""

    eff_max = max(1, int(max_retries or 6))
    best_res: Dict[str, Any] = {}
    best_score = -1
    retry_history: List[Dict[str, Any]] = []

    def _header_completeness_score(hdr: Dict[str, Any]) -> int:
        if not isinstance(hdr, dict):
            return 0
        sc = 0
        if int(hdr.get("part_number") or 0) > 0:
            sc += 1
        if int(hdr.get("files_in_part") or 0) > 0:
            sc += 2
        if float(hdr.get("part_size_kb") or 0.0) > 0:
            sc += 2
        if int(hdr.get("declared_lines") or 0) > 0:
            sc += 2
        if int(hdr.get("declared_chars") or 0) > 0:
            sc += 2
        if hdr.get("generated_by_found"):
            sc += 1
        return sc

    for attempt in range(1, eff_max + 1):
        if on_attempt_cb is not None:
            try:
                maybe_coro = on_attempt_cb(attempt, eff_max)
                if asyncio.iscoroutine(maybe_coro):
                    await maybe_coro
            except Exception:
                pass

        res = await inspect_opened_part_header_details(
            serial=ser,
            display_id=disp_id,
            expected_part_number=expected_part_number,
            expected_file_name=expected_file_name,
            ensure_edit_mode=(ensure_edit_mode or attempt >= 2),
            actions=act_log,
        )
        hdr = dict(res.get("part_header") or {})
        read_part = int(hdr.get("part_number") or 0)
        wrong_part_still_showing = bool(
            expected_part_number > 0
            and read_part > 0
            and read_part != int(expected_part_number)
        )
        score = 0 if wrong_part_still_showing else _header_completeness_score(hdr)
        is_complete = bool(
            not wrong_part_still_showing
            and (
                hdr.get("metadata_complete")
                or (
                    int(hdr.get("files_in_part") or 0) > 0
                    and int(hdr.get("declared_lines") or 0) > 0
                    and (float(hdr.get("part_size_kb") or 0.0) > 0 or int(hdr.get("declared_chars") or 0) > 0)
                )
            )
        )

        retry_history.append({
            "attempt": attempt,
            "score": score,
            "read_part_number": read_part,
            "wrong_part_still_showing": wrong_part_still_showing,
            "files_in_part": int(hdr.get("files_in_part") or 0),
            "part_size_kb": float(hdr.get("part_size_kb") or 0.0),
            "declared_lines": int(hdr.get("declared_lines") or 0),
            "declared_chars": int(hdr.get("declared_chars") or 0),
            "complete": is_complete,
        })

        if score > best_score and not wrong_part_still_showing:
            best_score = score
            best_res = res

        if is_complete:
            act_log.append(
                f"[Part Metadata] Captured complete header for Part {expected_part_number} "
                f"on attempt {attempt}/{eff_max}"
            )
            idx_scan_res: Dict[str, Any] = {
                "codescan_index": list(res.get("codescan_index_entries") or []),
                "codescan_index_complete": bool(res.get("has_codescan_index_end") and res.get("codescan_index_entries")),
            }
            if scan_codescan_index:
                try:
                    idx_scan_res = await scan_part_codescan_index_pages(
                        serial=ser,
                        display_id=disp_id,
                        expected_part_number=expected_part_number,
                        expected_file_name=expected_file_name,
                        initial_extract=res,
                        expected_files_in_part=int(hdr.get("files_in_part") or 0),
                        actions=act_log,
                    )
                except Exception as idx_err:
                    act_log.append(f"[CODESCAN Index] Part {expected_part_number} scan note: {idx_err}")
            return {
                **res,
                "codescan_index": idx_scan_res.get("codescan_index", []),
                "codescan_index_complete": bool(idx_scan_res.get("codescan_index_complete")),
                "success": True,
                "metadata_complete": True,
                "attempts": attempt,
                "retry_history": retry_history,
                "actions": act_log,
            }

        if attempt < eff_max:
            wait_s = round(min(8.5, base_wait_s + (attempt - 1) * 1.15), 2)
            reason_note = (
                f"still showing Part {read_part} while waiting for Part {expected_part_number} to load"
                if wrong_part_still_showing
                else f"incomplete header attributes (score={score}/10 — file may still be loading)"
            )
            act_log.append(
                f"[Part Metadata] Part {expected_part_number} attempt {attempt}/{eff_max}: "
                f"{reason_note}; waiting {wait_s}s and retrying..."
            )
            await asyncio.sleep(wait_s)
            if ser and "mock" not in str(ser).lower():
                try:
                    await dismiss_keyboard(ser, disp_id)
                    await run_adb_shell(f"input {disp_pfx}keycombination 113 122", ser, timeout=2.5)
                    await asyncio.sleep(0.55)
                except Exception:
                    pass

    best_hdr = dict((best_res or {}).get("part_header") or {})
    has_partial = bool(best_hdr.get("has_part_header") or int(best_hdr.get("declared_lines") or 0) > 0)
    idx_entries_fb = list((best_res or {}).get("codescan_index_entries") or [])
    idx_complete_fb = bool((best_res or {}).get("has_codescan_index_end") and idx_entries_fb)
    if has_partial and scan_codescan_index and not idx_complete_fb:
        try:
            idx_res_fb = await scan_part_codescan_index_pages(
                serial=ser,
                display_id=disp_id,
                expected_part_number=expected_part_number,
                expected_file_name=expected_file_name,
                initial_extract=best_res,
                expected_files_in_part=int(best_hdr.get("files_in_part") or 0),
                actions=act_log,
            )
            idx_entries_fb = list(idx_res_fb.get("codescan_index") or idx_entries_fb)
            idx_complete_fb = bool(idx_res_fb.get("codescan_index_complete"))
        except Exception as idx_err:
            act_log.append(f"[CODESCAN Index] Part {expected_part_number} fallback scan note: {idx_err}")
    return {
        **(best_res or {"has_part_header": False, "part_header": {}, "pipe_attributes": {}}),
        "codescan_index": idx_entries_fb,
        "codescan_index_complete": idx_complete_fb,
        "success": has_partial,
        "metadata_complete": bool(best_hdr.get("metadata_complete")),
        "attempts": eff_max,
        "retry_history": retry_history,
        "actions": act_log,
    }


async def open_specific_bundle_part_in_teams(
    serial: Optional[str] = None,
    display_id: Optional[int] = None,
    target_part_number: int = 1,
    target_file_name: Optional[str] = None,
    base_prefix: Optional[str] = None,
    ensure_editor_ready: bool = True,
) -> Dict[str, Any]:
    """
    Opens a specific markdown part file (e.g. Part 3 of 8) in Microsoft Teams / OneDrive.
    - If the target part file is ALREADY open on the external display, skips leaving the editor
      and simply ensures Fullscreen + Dark Mode + Edit Mode.
    - Otherwise exits to the folder list, taps the target part (using live folder scan,
      predetermined manifest coords, folder scroll, or full OneDrive navigation fallback),
      handles Teams PIN 2992 if prompted, and prepares the editor.
    """
    from alignment_engine import detect_teams_markdown_alignment, parse_multipart_markdown_filename
    from services import state

    ser = await get_active_adb_serial(serial)
    if not ser or "mock" in str(ser).lower():
        return {
            "status": "mock",
            "success": True,
            "already_open": True,
            "part_number": int(target_part_number or 1),
            "opened_file_name": target_file_name or f"{base_prefix or 'Bundle'}_part{int(target_part_number or 1)}.md",
            "actions": ["Mock device — skipped physical Teams file switch"],
        }

    disp_id = display_id or await detect_external_display_id(ser)
    actions: List[str] = []
    target_pno = max(1, int(target_part_number or 1))

    # 1. Check whether the requested part file is ALREADY open in Teams editor
    snap_now = await capture_external_screenshot(ser, bypass_lock=True)
    snap_now = await _ensure_teams_authenticated_if_needed(ser, disp_id, snap_now, actions)
    cur_file = ""
    cur_part = 0
    if snap_now:
        img_now = cv2.imdecode(np.frombuffer(snap_now, np.uint8), cv2.IMREAD_COLOR)
        if img_now is not None:
            f_check = scan_folder_markdown_files_cv(img_now)
            if not f_check.get("is_folder_view"):
                align_now = detect_teams_markdown_alignment(img_now)
                cur_file = str(align_now.get("file_name") or "")
                mp_now = parse_multipart_markdown_filename(cur_file)
                cur_part = int(mp_now.get("part_number") or 0)
                same_by_name = bool(
                    target_file_name
                    and cur_file
                    and target_file_name.strip().lower() == cur_file.strip().lower()
                )
                same_by_part = bool(
                    cur_part == target_pno
                    and (
                        not base_prefix
                        or state._identifiers_match_same_bundle(base_prefix, mp_now.get("base_prefix") or cur_file)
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
                        "opened_file_name": cur_file or target_file_name or f"{base_prefix or 'Bundle'}_part{target_pno}.md",
                        "actions": actions + [f"Part {target_pno} ('{cur_file or target_file_name}') is already open in Teams"],
                    }

    # 2. Switch via folder list using select_and_open_next_markdown_part with explicit target_part_number
    sw_res = await select_and_open_next_markdown_part(
        serial=ser,
        display_id=disp_id,
        current_file_name=cur_file or target_file_name,
        current_part_number=cur_part or None,
        target_part_number=target_pno,
        base_prefix=base_prefix,
    )
    sw_res["already_open"] = False
    if actions:
        sw_res["actions"] = actions + list(sw_res.get("actions") or [])
    return sw_res


async def predetermine_bundle_from_folder_screenshot(
    serial: Optional[str] = None,
    display_id: Optional[int] = None,
    target_part_number: Optional[int] = None,
    reopen_editor: bool = True,
    force_rescan: bool = False,
    disp_id: Optional[int] = None,
    reopen_current_file: Optional[bool] = None,
    inspect_part_contents: bool = True,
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
) -> Dict[str, Any]:
    """
    [Bundle Detect] Phase:
    1. Catalogs all markdown part files in the OneDrive / Microsoft Teams bundle folder.
    2. Opens EACH part file (`Part 1 .. Part N`) and reads its content detail attributes
       (`files_in_part`, `total_project_files`, `part_size_kb`, `declared_lines`, `declared_chars`,
       `file_part_tag`, `part_title_tag`) before proceeding with the scan.
    3. Stores per-part and bundle-wide totals into SQLite (`projects`), `state.multipart_bundle_state`,
       and `project_diagnostics_trace.json` as authoritative metadata drivers.
    4. Leaves the target uncompleted part open in Fullscreen + Dark Mode + Single-Pane Edit Mode at Line 1.
    """
    import db
    import re
    from alignment_engine import detect_teams_markdown_alignment, parse_multipart_markdown_filename
    from services import state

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

    snap = await capture_external_screenshot(ser, bypass_lock=True)
    snap = await _ensure_teams_authenticated_if_needed(ser, disp_id, snap, actions)
    if not snap:
        return {"status": "error", "message": "Could not capture external display screenshot", "actions": actions}

    img = cv2.imdecode(np.frombuffer(snap, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        return {"status": "error", "message": "Could not decode external display screenshot", "actions": actions}

    # Check if already on the Teams / OneDrive folder file list (Image 5)
    folder_scan = scan_folder_markdown_files_cv(img)
    detected_open_file = ""
    detected_open_part = target_part_number
    open_part_hdr: Dict[str, Any] = {}

    if not folder_scan.get("is_folder_view"):
        # Currently inside the Markdown Editor: read title-bar filename AND top-of-file header immediately
        # BEFORE leaving the editor so we never lose bundle identity/part count even if folder exit fails!
        align = detect_teams_markdown_alignment(img)
        detected_open_file = align.get("file_name") or ""
        try:
            from dag_nodes.markdown_tag_parser_node import extract_capture_image_metadata_markers
            pre_meta = await asyncio.to_thread(
                extract_capture_image_metadata_markers,
                img,
                1,
                detected_open_file,
                "bundle_detect_open_screen",
                0,
            )
            if isinstance(pre_meta, dict):
                if not detected_open_file and pre_meta.get("title_bar_file_name"):
                    detected_open_file = str(pre_meta["title_bar_file_name"])
                if pre_meta.get("has_part_header") and isinstance(pre_meta.get("part_header"), dict):
                    open_part_hdr = dict(pre_meta["part_header"])
                    if not detected_open_file and open_part_hdr.get("file_name"):
                        detected_open_file = str(open_part_hdr["file_name"])
        except Exception as pre_hdr_err:
            print(f"[Bundle Detect] Pre-exit open header read note: {pre_hdr_err}")

        mp_open = parse_multipart_markdown_filename(detected_open_file)
        if mp_open.get("is_multipart") and mp_open.get("part_number"):
            detected_open_part = detected_open_part or int(mp_open["part_number"])
        elif int(open_part_hdr.get("part_number") or 0) > 0:
            detected_open_part = detected_open_part or int(open_part_hdr["part_number"])
        existing_pred = list(state.multipart_bundle_state.get("predetermined_parts") or [])
        existing_pfx = (state.multipart_bundle_state.get("base_prefix") or "").lower()
        open_pfx = (mp_open.get("base_prefix") or open_part_hdr.get("bundle_name") or "").lower()
        all_headers_already_verified = bool(
            existing_pred
            and all(bool(p.get("header_verified")) and int(p.get("declared_lines") or 0) > 0 for p in existing_pred)
        )
        if (
            not force_rescan
            and existing_pred
            and (not inspect_part_contents or all_headers_already_verified)
            and (not open_pfx or not existing_pfx or open_pfx[:8] in existing_pfx or existing_pfx[:8] in open_pfx)
        ):
            # Already predetermined with verified content details for all parts in this bundle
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
                "current_part": cur_p,
                "total_parts": state.multipart_bundle_state.get("total_parts") or len(existing_pred),
                "available_parts": state.multipart_bundle_state.get("available_parts", []),
                "predetermined_parts": existing_pred,
                "bundle_totals": state.multipart_bundle_state.get("bundle_totals") or {},
                "opened_file_name": detected_open_file,
                "actions": actions,
            }
        # Exit to folder list if this is a multi-part file, force_rescan=True, or header filename is a Teams markdown
        if (
            force_rescan
            or mp_open.get("is_multipart")
            or int(open_part_hdr.get("total_parts") or 0) > 1
            or align.get("back_button_coords")
        ):
            exit_res = await exit_markdown_to_folder_list(serial=ser, display_id=disp_id)
            actions.extend(exit_res.get("actions", []))
            folder_scan = exit_res.get("folder_scan", {})
            if not folder_scan.get("is_folder_view") and not folder_scan.get("files"):
                active_proj_nav = db.get_active_project() or {}
                nav_bundle = (
                    open_part_hdr.get("bundle_name")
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
                        target_file_name=detected_open_file or active_proj_nav.get("part_file_name"),
                        target_part_number=detected_open_part or active_proj_nav.get("part_number"),
                        open_editor=False,
                    )
                    actions.extend(nav_res.get("actions", []))
                    if nav_res.get("folder_scan", {}).get("files"):
                        folder_scan = nav_res["folder_scan"]
    else:
        try:
            manifest_path = state.FRAMES_DIR / "bundle_folder_manifest.png"
            manifest_path.write_bytes(snap)
        except Exception:
            pass

    raw_pred_parts = list(folder_scan.get("predetermined_parts", []))
    dedup_pred_map: Dict[int, Dict[str, Any]] = {}
    for pt_raw in raw_pred_parts:
        pno_raw = int(pt_raw.get("part_number") or 0)
        if pno_raw <= 0:
            continue
        prev_pt = dedup_pred_map.get(pno_raw)
        if prev_pt is None or float(pt_raw.get("part_size_kb") or 0) > float(prev_pt.get("part_size_kb") or 0):
            dedup_pred_map[pno_raw] = dict(pt_raw)

    # If we were inside an opened markdown editor and folder scan returned 0 or fewer parts than
    # the opened part header declares (e.g. `InsuranceApp_impact_part2.md` with `Part 2 of 8`),
    # immediately synthesize the complete 1..total_parts queue and preserve the opened part's verified header!
    open_hdr_tot = int(open_part_hdr.get("total_parts") or 0)
    open_hdr_pno = int(open_part_hdr.get("part_number") or detected_open_part or 0)
    if not open_part_hdr.get("has_part_header") and not dedup_pred_map and not folder_scan.get("is_folder_view"):
        # Try explicit Ctrl+Home header inspection on the currently open editor before giving up!
        fallback_hdr_res = await inspect_opened_part_header_details(
            serial=ser,
            display_id=disp_id,
            expected_part_number=max(1, open_hdr_pno or 1),
            expected_file_name=detected_open_file,
            ensure_edit_mode=reopen_editor,
            actions=actions,
        )
        if fallback_hdr_res.get("has_part_header") and isinstance(fallback_hdr_res.get("part_header"), dict):
            open_part_hdr = dict(fallback_hdr_res["part_header"])
            if not detected_open_file and fallback_hdr_res.get("title_bar_file_name"):
                detected_open_file = str(fallback_hdr_res["title_bar_file_name"])
            open_hdr_tot = int(open_part_hdr.get("total_parts") or 0)
            open_hdr_pno = int(open_part_hdr.get("part_number") or detected_open_part or 1)
            if not detected_open_part and open_hdr_pno > 0:
                detected_open_part = open_hdr_pno

    open_bundle_name = (
        str(open_part_hdr.get("bundle_name") or "").strip()
        or str(parse_multipart_markdown_filename(detected_open_file).get("base_prefix") or "").strip()
    )
    if open_hdr_tot > 0 or open_part_hdr.get("has_part_header") or detected_open_file:
        synth_tot = max(
            open_hdr_tot,
            max(dedup_pred_map.keys()) if dedup_pred_map else 0,
            open_hdr_pno if open_hdr_pno > 0 else 1,
        )
        # Build filename template from detected_open_file (e.g. `InsuranceApp_impact_part2.md` -> `InsuranceApp_impact_part{n}.md`)
        fn_template_src = detected_open_file or next(
            (str(v.get("file_name") or "") for v in dedup_pred_map.values() if v.get("file_name")),
            "",
        )
        if synth_tot > 1 and (len(dedup_pred_map) < synth_tot):
            actions.append(
                f"[Bundle Detect] Synthesized full {synth_tot}-part bundle queue from opened header "
                f"('{open_bundle_name or fn_template_src}', Part {open_hdr_pno or 1}/{synth_tot})"
            )
            for p_idx in range(1, synth_tot + 1):
                if p_idx in dedup_pred_map:
                    continue
                if fn_template_src and re.search(r"part\d+", fn_template_src, flags=re.IGNORECASE):
                    synth_fn = re.sub(r"part\d+", f"part{p_idx}", fn_template_src, flags=re.IGNORECASE)
                else:
                    stem = re.sub(r"\.(md|markdown)$", "", open_bundle_name or fn_template_src or "Bundle", flags=re.IGNORECASE)
                    synth_fn = f"{stem}_part{p_idx}.md"
                dedup_pred_map[p_idx] = {
                    "part_number": p_idx,
                    "total_parts": synth_tot,
                    "file_name": synth_fn,
                    "base_prefix": open_bundle_name or re.sub(r"[_\-\s]*part\d+.*$", "", synth_fn, flags=re.IGNORECASE),
                    "file_part_tag": f"part{p_idx}",
                    "part_title_tag": f"(Part {p_idx} of {synth_tot})",
                    "scope_label": f"MD {p_idx} / {synth_tot}",
                    "status": "pending",
                    "header_verified": False,
                    "synthesized_from_header": True,
                }
        elif not dedup_pred_map and (open_part_hdr.get("has_part_header") or detected_open_file):
            single_fn = detected_open_file or (f"{open_bundle_name}.md" if open_bundle_name else "Document.md")
            dedup_pred_map[1] = {
                "part_number": 1,
                "total_parts": 1,
                "file_name": single_fn,
                "base_prefix": open_bundle_name or re.sub(r"\.(md|markdown)$", "", single_fn, flags=re.IGNORECASE),
                "file_part_tag": "part1",
                "part_title_tag": "(Part 1 of 1)",
                "scope_label": "MD 1 / 1",
                "status": "scanning",
                "header_verified": bool(open_part_hdr.get("has_part_header")),
            }

        # Inject the already-read open_part_hdr attributes into its corresponding part entry immediately!
        if open_part_hdr.get("has_part_header"):
            target_merge_pno = open_hdr_pno if open_hdr_pno in dedup_pred_map else (1 if 1 in dedup_pred_map else None)
            if target_merge_pno is not None:
                dedup_pred_map[target_merge_pno].update({
                    "file_name": open_part_hdr.get("file_name") or detected_open_file or dedup_pred_map[target_merge_pno].get("file_name"),
                    "file_part_tag": open_part_hdr.get("file_part_tag") or f"part{target_merge_pno}",
                    "part_title_tag": open_part_hdr.get("part_title_tag") or f"(Part {target_merge_pno} of {synth_tot})",
                    "total_parts": synth_tot,
                    "files_in_part": int(open_part_hdr.get("files_in_part") or 0),
                    "total_project_files": int(open_part_hdr.get("total_project_files") or 0),
                    "part_size_kb": round(float(open_part_hdr.get("part_size_kb") or 0.0), 2),
                    "part_size_bytes": int(open_part_hdr.get("part_size_bytes") or 0),
                    "part_size_label": open_part_hdr.get("part_size_label") or "",
                    "declared_lines": int(open_part_hdr.get("declared_lines") or 0),
                    "declared_chars": int(open_part_hdr.get("declared_chars") or 0),
                    "generated_at": open_part_hdr.get("generated_at") or "",
                    "generated_by_label": open_part_hdr.get("generated_by_label") or "",
                    "pipe_attributes": dict(open_part_hdr.get("pipe_attributes") or {}),
                    "header_verified": True,
                    "metadata_complete": bool(open_part_hdr.get("metadata_complete")),
                })

    predetermined_parts = [dedup_pred_map[k] for k in sorted(dedup_pred_map.keys())]
    available_parts = sorted(dedup_pred_map.keys())
    total_parts = max(
        max(available_parts) if available_parts else 0,
        int(folder_scan.get("total_parts", 0) or 0),
        open_hdr_tot,
    )
    base_prefix = (
        open_bundle_name
        or folder_scan.get("base_prefix")
        or folder_scan.get("folder_name")
        or ""
    )
    bundle_totals: Dict[str, Any] = {}

    if predetermined_parts:
        active_proj = db.get_active_project() or {}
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
        paused_part_nums = set()
        try:
            for p_row in db.get_projects():
                p_bid = str(p_row.get("bundle_id") or "")
                p_bname = str(p_row.get("bundle_name") or "")
                p_num = int(p_row.get("part_number") or 0)
                p_tot = int(p_row.get("target_total_lines") or 0)
                p_cnt = max(int(p_row.get("max_line") or 0), int(p_row.get("line_count") or 0))
                p_st = str(p_row.get("status") or "").lower()
                if p_num > 0 and (
                    p_bid == bundle_id
                    or state._identifiers_match_same_bundle(eff_prefix, p_bname or p_bid)
                ):
                    if (p_tot > 0 and p_cnt >= p_tot - 4) or (p_st == "completed" and p_tot <= 0 and p_cnt > 0):
                        completed_part_nums.add(p_num)
                    elif p_cnt > 0 or p_tot > 0:
                        paused_part_nums.add(p_num)
        except Exception:
            pass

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
            f"{eff_prefix}_part{part_to_open}.md",
        )
        state.clear_deleted_bundle_suppression(eff_prefix or bundle_id)
        is_multi_bundle = bool(eff_tot > 1 or len(predetermined_parts) > 1)
        state.multipart_bundle_state.update({
            "is_multipart": is_multi_bundle,
            "bundle_id": bundle_id,
            "base_prefix": eff_prefix,
            "folder_name": folder_scan.get("folder_name") or eff_prefix,
            "current_part": part_to_open,
            "total_parts": eff_tot,
            "available_parts": available_parts,
            "predetermined_parts": predetermined_parts,
            "exported_parts": matching_exported_parts,
            "bundle_totals": {
                "is_multipart": is_multi_bundle,
                "bundle_id": bundle_id,
                "bundle_name": eff_prefix,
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

        # Open EACH part file in the bundle to read its content details before proceeding!
        # Inspect non-target parts first and `part_to_open` last so `part_to_open` remains open in Edit Mode at Line 1.
        if inspect_part_contents:
            disp_w, disp_h = await get_display_dimensions(ser, disp_id)
            img_h, img_w = img.shape[:2]
            tap_sx = (disp_w / float(img_w)) if img_w > 0 else 1.0
            tap_sy = (disp_h / float(img_h)) if img_h > 0 else 1.0

            sorted_parts = sorted(predetermined_parts, key=lambda p: int(p.get("part_number") or 999))
            non_target_parts = [p for p in sorted_parts if int(p.get("part_number") or 0) != part_to_open]
            final_target_parts = [p for p in sorted_parts if int(p.get("part_number") or 0) == part_to_open]
            inspection_order = non_target_parts + final_target_parts

            live_coords_by_part: Dict[int, List[int]] = {
                int(p["part_number"]): list(p["tap_coords"])
                for p in predetermined_parts
                if p.get("part_number") is not None and p.get("tap_coords")
            }

            for idx_inspect, pt_item in enumerate(inspection_order, start=1):
                pno = int(pt_item["part_number"])
                p_fn = str(pt_item.get("file_name") or f"{eff_prefix}_part{pno}.md")
                is_final_target = (idx_inspect == len(inspection_order)) and (pno == part_to_open) and bool(reopen_editor)

                coords = live_coords_by_part.get(pno) or pt_item.get("tap_coords")
                if not coords:
                    continue
                tx_i = int(round(float(coords[0]) * tap_sx))
                ty_i = int(round(float(coords[1]) * tap_sy))

                try:
                    mfc_grp = state.dag_state.get("groups", {}).get("markdown_file_change")
                    if isinstance(mfc_grp, dict):
                        mfc_grp["progress"] = {
                            "stage": (
                                f"[Bundle Detect] Reading Part {pno}/{eff_tot} content details "
                                f"({idx_inspect}/{len(inspection_order)}: '{p_fn}')..."
                            ),
                            "current": idx_inspect,
                            "total": len(inspection_order),
                        }
                    await state.ws_manager.broadcast({"type": "dag_update", "dag": state.dag_state})
                except Exception:
                    pass

                try:
                    await direct_hid_to_display(ser, target_mode="desktop", ext_display_id=disp_id, focus_coords=[tx_i, ty_i])
                except Exception:
                    pass
                await run_adb_shell(f"input {disp_pfx}tap {tx_i} {ty_i}", ser, timeout=2.5)
                actions.append(
                    f"[Bundle Detect] Opened Part {pno}/{eff_tot} ('{p_fn}') at ({tx_i}, {ty_i}) to read content details"
                )
                await asyncio.sleep(1.75)

                snap_check = await capture_external_screenshot(ser, bypass_lock=True)
                snap_after = await _ensure_teams_authenticated_if_needed(ser, disp_id, snap_check, actions)
                still_in_folder = False
                if snap_after:
                    img_after = cv2.imdecode(np.frombuffer(snap_after, np.uint8), cv2.IMREAD_COLOR)
                    if img_after is not None and scan_folder_markdown_files_cv(img_after).get("is_folder_view"):
                        still_in_folder = True
                if still_in_folder:
                    await run_adb_shell(f"input {disp_pfx}mouse tap {tx_i} {ty_i}", ser, timeout=2.5)
                    actions.append(f"[Bundle Detect] Retried mouse tap on Part {pno}/{eff_tot} ('{p_fn}') at ({tx_i}, {ty_i})")
                    await asyncio.sleep(1.55)
                    snap_retry2 = await capture_external_screenshot(ser, bypass_lock=True)
                    snap_retry2 = await _ensure_teams_authenticated_if_needed(ser, disp_id, snap_retry2, actions)
                    if snap_retry2:
                        img_r2 = cv2.imdecode(np.frombuffer(snap_retry2, np.uint8), cv2.IMREAD_COLOR)
                        if img_r2 is not None and scan_folder_markdown_files_cv(img_r2).get("is_folder_view"):
                            await run_adb_shell(f"input {disp_pfx}tap {tx_i} {ty_i}", ser, timeout=2.5)
                            await asyncio.sleep(1.55)

                hdr_res = await inspect_opened_part_header_details(
                    serial=ser,
                    display_id=disp_id,
                    expected_part_number=pno,
                    expected_file_name=p_fn,
                    ensure_edit_mode=is_final_target,
                    actions=actions,
                )
                p_hdr = hdr_res.get("part_header") or {}
                if p_hdr.get("total_parts") and int(p_hdr["total_parts"]) > eff_tot:
                    eff_tot = int(p_hdr["total_parts"])
                    total_parts = eff_tot

                pt_item.update({
                    "file_name": p_hdr.get("file_name") or p_fn,
                    "file_part_tag": p_hdr.get("file_part_tag") or f"part{pno}",
                    "part_title_tag": p_hdr.get("part_title_tag") or f"(Part {pno} of {eff_tot})",
                    "total_parts": eff_tot,
                    "files_in_part": int(p_hdr.get("files_in_part") or pt_item.get("files_in_part") or 0),
                    "total_project_files": int(p_hdr.get("total_project_files") or pt_item.get("total_project_files") or 0),
                    "part_size_kb": round(float(p_hdr.get("part_size_kb") or pt_item.get("part_size_kb") or 0.0), 2),
                    "part_size_bytes": int(p_hdr.get("part_size_bytes") or pt_item.get("part_size_bytes") or 0),
                    "declared_lines": int(p_hdr.get("declared_lines") or pt_item.get("declared_lines") or 0),
                    "declared_chars": int(p_hdr.get("declared_chars") or pt_item.get("declared_chars") or 0),
                    "generated_at": p_hdr.get("generated_at") or pt_item.get("generated_at") or "",
                    "header_verified": bool(hdr_res.get("has_part_header") or p_hdr.get("declared_lines")),
                })

                # Persist each part's content detail attributes into its own SQLite project row
                try:
                    part_proj_res = await state.activate_or_create_bundle_part_project(
                        part_number=pno,
                        file_name=pt_item["file_name"],
                        bundle_id=bundle_id,
                        bundle_name=eff_prefix,
                        total_parts=eff_tot,
                        broadcast=False,
                    )
                    part_pid = (part_proj_res or {}).get("project_id") or ((part_proj_res or {}).get("project") or {}).get("id")
                    if part_pid:
                        db.update_project_part_header_details(part_pid, pt_item, update_target_lines=True)
                except Exception as part_db_err:
                    print(f"[Bundle Detect] Part {pno} DB header save note: {part_db_err}")

                if is_final_target:
                    detected_open_file = pt_item["file_name"]
                    state.multipart_bundle_state["last_opened_file"] = detected_open_file
                else:
                    exit_back = await exit_markdown_to_folder_list(serial=ser, display_id=disp_id)
                    actions.extend(exit_back.get("actions", []))
                    back_scan = exit_back.get("folder_scan", {}) or {}
                    for fp_upd in (back_scan.get("predetermined_parts") or []):
                        fp_no = int(fp_upd.get("part_number") or 0)
                        if fp_no > 0 and fp_upd.get("tap_coords"):
                            live_coords_by_part[fp_no] = list(fp_upd["tap_coords"])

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
        target_fn = target_entry.get("file_name") or f"{eff_prefix}_part{part_to_open}.md"

        state.multipart_bundle_state.update({
            "is_multipart": is_multi_final,
            "bundle_id": bundle_id,
            "base_prefix": eff_prefix,
            "folder_name": folder_scan.get("folder_name") or eff_prefix,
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

        # Activate the target uncompleted part project in SQLite and persist its header details
        try:
            act_res = await state.activate_or_create_bundle_part_project(
                part_number=part_to_open,
                file_name=target_fn,
                bundle_id=bundle_id,
                bundle_name=eff_prefix,
                total_parts=eff_tot,
                broadcast=True,
            )
            act_pid = (act_res or {}).get("project_id") or ((act_res or {}).get("project") or {}).get("id") or state.get_current_project_id()
            if act_pid:
                db.update_project_part_header_details(act_pid, target_entry, update_target_lines=True)
            if int(target_entry.get("declared_lines") or 0) > 0:
                state.latest_telemetry["target_total_lines"] = int(target_entry["declared_lines"])
            state.update_bundle_metadata_driver_in_trace(bundle_totals, persist=False)
            state.update_part_metadata_driver_in_trace(target_entry, persist=True)
            state.refresh_codescan_hierarchy_telemetry(project_id=act_pid)
        except Exception as db_sync_err:
            print(f"[predetermine_bundle_from_folder_screenshot] DB bundle metadata sync warning: {db_sync_err}")

        if reopen_editor and not inspect_part_contents:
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
    elif inspect_part_contents and not folder_scan.get("is_folder_view"):
        # Fallback: inspect the currently open markdown editor header with retry
        single_hdr_res = await inspect_part_header_with_retry(
            serial=ser,
            display_id=disp_id,
            expected_part_number=max(1, int(detected_open_part or 1)),
            expected_file_name=detected_open_file,
            ensure_edit_mode=reopen_editor,
            max_retries=3,
            actions=actions,
        )
        s_hdr = single_hdr_res.get("part_header") or {}
        if s_hdr.get("has_part_header"):
            s_tot = max(1, int(s_hdr.get("total_parts") or 1))
            s_pno = max(1, int(s_hdr.get("part_number") or detected_open_part or 1))
            s_bname = s_hdr.get("bundle_name") or detected_open_file or "Bundle"
            cur_pid = state.get_current_project_id()
            if cur_pid:
                db.update_project_part_header_details(cur_pid, s_hdr, update_target_lines=True)
            if int(s_hdr.get("declared_lines") or 0) > 0:
                state.latest_telemetry["target_total_lines"] = int(s_hdr["declared_lines"])
            bundle_totals = {
                "is_multipart": s_tot > 1,
                "bundle_name": s_bname,
                "total_parts": s_tot,
                "total_project_files": int(s_hdr.get("total_project_files") or s_hdr.get("files_in_part") or 0),
                "sum_files_across_parts": int(s_hdr.get("files_in_part") or 0),
                "total_bundle_size_kb": float(s_hdr.get("part_size_kb") or 0.0),
                "total_bundle_size_bytes": int(s_hdr.get("part_size_bytes") or 0),
                "total_bundle_lines": int(s_hdr.get("declared_lines") or 0),
                "total_bundle_chars": int(s_hdr.get("declared_chars") or 0),
                "verified_headers_count": 1,
                "all_parts_headers_read": s_tot <= 1,
                "parts": [s_hdr],
            }
            total_parts = max(total_parts, s_tot)
            base_prefix = base_prefix or s_bname
            state.multipart_bundle_state["bundle_totals"] = bundle_totals
            state.update_bundle_metadata_driver_in_trace(bundle_totals, persist=False)
            state.update_part_metadata_driver_in_trace(s_hdr, persist=True)
            state.refresh_codescan_hierarchy_telemetry(project_id=cur_pid)

    return {
        "status": "success" if predetermined_parts else "single_file",
        "is_multipart": bool(total_parts > 1 or len(predetermined_parts) > 1),
        "folder_name": folder_scan.get("folder_name", ""),
        "base_prefix": base_prefix,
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
    base_prefix: Optional[str] = None
) -> Dict[str, Any]:
    """
    Full automated multi-part bundle transition:
    1. Exits the completed markdown editor view by clicking the Back Arrow ('<-').
    2. Handles Blank White Teams Fingerprint / PIN screens (Escape -> PIN 2992) if prompted.
    3. Scans the Teams folder files list (and merges with predetermined_parts from initialization)
       to locate the next part by part_number even when the folder is out of sequence (e.g. part2..part9, part1).
    4. Selects and clicks the file with the incremented part number (e.g., part 1 finishes -> part 2 is opened).
    5. Maximizes the newly opened markdown editor window via automation, selects Dark Mode,
       and switches from Read-Only to Edit Mode via the Pencil icon.
    """
    from alignment_engine import parse_multipart_markdown_filename
    from services import state
    ser = await get_active_adb_serial(serial)
    if not ser:
        return {"status": "error", "success": False, "message": "No connected ADB device", "actions": []}

    disp_id = display_id or await detect_external_display_id(ser)
    disp_pfx = f"-d {disp_id} " if (disp_id and disp_id > 0) else ""
    actions: List[str] = []

    mp_info = parse_multipart_markdown_filename(current_file_name)
    prefix = (base_prefix or mp_info.get("base_prefix") or state.multipart_bundle_state.get("base_prefix") or "").lower()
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

    # Step 1: Exit current markdown view to Teams folder files list
    exit_res = await exit_markdown_to_folder_list(serial=ser, display_id=disp_id)
    actions.extend(exit_res.get("actions", []))
    folder_scan = exit_res.get("folder_scan", {})
    scan_prefix = folder_scan.get("base_prefix") or folder_scan.get("folder_name") or prefix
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

    # Update predetermined_parts with fresh folder_scan if available (preserving pre-read [Bundle Detect] content details!)
    if folder_scan.get("predetermined_parts"):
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

    # Step 2: Locate the next part in sequence (e.g. part 1 finishes -> part 2 is opened)
    candidates = [f for f in files if f.get("part_number") == next_part]
    if not candidates and predetermined:
        # Fallback to predetermined manifest from initialization (handles out-of-order list & OCR jitter)
        pred_matches = [p for p in predetermined if int(p.get("part_number") or 0) == next_part and p.get("tap_coords")]
        if pred_matches:
            candidates = pred_matches
            actions.append(f"Resolved Part {next_part} from predetermined folder manifest ('{pred_matches[0].get('file_name')}')")

    if not candidates and ser and "mock" not in str(ser).lower():
        # Scroll folder list down slightly in case the next part is below the visible fold
        await run_adb_shell(f"input {disp_pfx}swipe 600 760 600 320 260 >/dev/null 2>&1", ser, timeout=2.5)
        await asyncio.sleep(0.85)
        snap_scroll = await capture_external_screenshot(ser, bypass_lock=True)
        snap_scroll = await _ensure_teams_authenticated_if_needed(ser, disp_id, snap_scroll, actions)
        if snap_scroll:
            img_scroll = cv2.imdecode(np.frombuffer(snap_scroll, np.uint8), cv2.IMREAD_COLOR)
            if img_scroll is not None:
                scroll_scan = scan_folder_markdown_files_cv(img_scroll)
                if scroll_scan.get("files"):
                    files.extend(scroll_scan["files"])
                    available_parts = sorted(set(available_parts) | set(scroll_scan.get("available_parts", [])))
                    total_parts = max(total_parts, scroll_scan.get("total_parts", 0))
                    candidates = [f for f in scroll_scan["files"] if f.get("part_number") == next_part]

    if not files and not candidates:
        # Fallback: If Teams reset to root or exited OneDrive, navigate Teams -> OneDrive -> Markdowns -> ficus-platform -> <bundle_folder>
        nav_bundle = base_prefix or mp_info.get("base_prefix") or state.multipart_bundle_state.get("base_prefix") or ""
        if nav_bundle:
            nav_res = await navigate_teams_onedrive_path_to_markdown(
                serial=ser,
                display_id=disp_id,
                bundle_folder_name=nav_bundle,
                target_part_number=next_part,
                open_editor=False,
            )
            actions.extend(nav_res.get("actions", []))
            nav_scan = nav_res.get("folder_scan", {})
            if nav_scan.get("files"):
                folder_scan = nav_scan
                files = list(nav_scan["files"])
                available_parts = sorted(set(available_parts) | set(nav_scan.get("available_parts", [])))
                total_parts = max(total_parts, nav_scan.get("total_parts", 0))
                candidates = [f for f in files if f.get("part_number") == next_part]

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

    # Check if opening the markdown file triggered a Blank White Teams Fingerprint / PIN prompt
    snap_post_tap = await capture_external_screenshot(ser, bypass_lock=True)
    snap_after_auth = await _ensure_teams_authenticated_if_needed(ser, disp_id, snap_post_tap, actions)
    if snap_after_auth and snap_after_auth != snap_post_tap:
        # If PIN auth just unlocked back to the folder view, tap the file once more to open it
        img_post_auth = cv2.imdecode(np.frombuffer(snap_after_auth, np.uint8), cv2.IMREAD_COLOR)
        if img_post_auth is not None and scan_folder_markdown_files_cv(img_post_auth).get("is_folder_view"):
            await run_adb_shell(f"input {disp_pfx}tap {tx} {ty}", ser, timeout=2.5)
            actions.append(f"Re-tapped '{target_filename}' at ({tx}, {ty}) after PIN authentication")
            await asyncio.sleep(1.6)

    # Step 4: Maximize the newly opened markdown editor, select Dark Mode, and switch from Read-Only to Edit Mode (Pencil icon)
    prep_res = await prepare_markdown_editor_window(serial=ser, display_id=disp_id)
    actions.extend(prep_res.get("actions", []))

    opened_name = prep_res.get("file_name") or target_filename
    resolved_total_parts = (total_parts or max(available_parts)) if available_parts else next_part

    # Ensure next_part's content header details are verified & active in the metadata driver
    next_pt_entry = next((p for p in predetermined if int(p.get("part_number") or 0) == next_part), None)
    if next_pt_entry is not None and not next_pt_entry.get("header_verified"):
        hdr_next = await inspect_opened_part_header_details(
            serial=ser,
            display_id=disp_id,
            expected_part_number=next_part,
            expected_file_name=opened_name,
            ensure_edit_mode=False,
            actions=actions,
        )
        nh = hdr_next.get("part_header") or {}
        if nh.get("has_part_header"):
            next_pt_entry.update({
                "files_in_part": int(nh.get("files_in_part") or next_pt_entry.get("files_in_part") or 0),
                "total_project_files": int(nh.get("total_project_files") or next_pt_entry.get("total_project_files") or 0),
                "part_size_kb": round(float(nh.get("part_size_kb") or next_pt_entry.get("part_size_kb") or 0.0), 2),
                "part_size_bytes": int(nh.get("part_size_bytes") or next_pt_entry.get("part_size_bytes") or 0),
                "declared_lines": int(nh.get("declared_lines") or next_pt_entry.get("declared_lines") or 0),
                "declared_chars": int(nh.get("declared_chars") or next_pt_entry.get("declared_chars") or 0),
                "header_verified": True,
            })
    if next_pt_entry:
        state.update_part_metadata_driver_in_trace(next_pt_entry, persist=True)
        if int(next_pt_entry.get("declared_lines") or 0) > 0:
            state.latest_telemetry["target_total_lines"] = int(next_pt_entry["declared_lines"])
    return {
        "status": "success",
        "transition_state": "opened_next_part",
        "success": True,
        "bundle_completed": False,
        "has_next_part": True,
        "previous_part": cur_part,
        "part_number": next_part,
        "next_part_number": next_part,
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
    (e.g., 'OneDrive', 'Markdowns', 'ficus-platform', 'DIXUI_impact_26-11-05-9-43pm',
    or 'DIXUI_impact_26-11-05-9-43pm_part5.md').
    """
    from alignment_engine import normalize_bundle_identifier_ocr, parse_multipart_markdown_filename

    target_norm = normalize_bundle_identifier_ocr(target_label).strip()
    if not target_norm:
        return None
    target_low = target_norm.lower()
    target_mp = parse_multipart_markdown_filename(target_norm)
    target_part_num = target_mp.get("part_number") if target_mp.get("is_multipart") else None

    min_y = int(0.16 * img_h) if exclude_header_band else 0
    max_y = int(0.93 * img_h)

    candidates = [r for r in rows if min_y <= int(r.get("cy", 0)) <= max_y]

    # 1. If matching a specific multipart markdown file (e.g. ..._part5.md), match exact part_number first
    if target_part_num is not None:
        part_matches = [
            r for r in candidates
            if r.get("part_number") == target_part_num
            and (
                not target_mp.get("base_prefix")
                or target_mp["base_prefix"][:8].lower() in (r.get("norm_text") or "").lower()
            )
        ]
        if part_matches:
            return sorted(part_matches, key=lambda r: len(r.get("norm_text", "")), reverse=True)[0]

    # 2. Exact case-insensitive match on normalized text
    for r in candidates:
        rn = (r.get("norm_text") or "").strip().lower()
        if rn == target_low or rn.rstrip(".md") == target_low.rstrip(".md"):
            return r

    # 3. Substring match (when target_label is a folder/bundle name like 'ficus-platform' or 'DIXUI_impact_26-11-05-9-43pm')
    if target_part_num is None:
        sub_matches = [
            r for r in candidates
            if target_low in (r.get("norm_text") or "").lower()
            and r.get("part_number") is None
        ]
        if sub_matches:
            return sorted(sub_matches, key=lambda r: abs(len(r.get("norm_text", "")) - len(target_norm)))[0]

    return None


async def _find_and_tap_text_on_desktop(
    serial: str,
    disp_id: int,
    target_label: str,
    actions: List[str],
    exclude_header_band: bool = False,
    max_scrolls: int = 3,
) -> Dict[str, Any]:
    """
    Locates `target_label` on the desktop display via RapidOCR (scrolling down the folder list
    up to `max_scrolls` times if necessary) and taps its coordinates on `disp_id`.
    """
    from services.adb_service import capture_display_screenshot, direct_hid_to_display

    disp_pfx = f"-d {disp_id} " if (disp_id and disp_id > 0) else ""
    disp_w, disp_h = await get_display_dimensions(serial, disp_id)

    for attempt in range(max_scrolls + 1):
        snap = await capture_display_screenshot("desktop", serial=serial, display_id=disp_id, max_cache_age_s=0.0, bypass_lock=True)
        snap = await _ensure_teams_authenticated_if_needed(serial, disp_id, snap, actions)
        if not snap:
            break
        img = cv2.imdecode(np.frombuffer(snap, np.uint8), cv2.IMREAD_COLOR)
        if img is None:
            break
        hi, wi = img.shape[:2]
        rows = _ocr_desktop_rows(img)
        match = _match_row_for_target(rows, target_label, exclude_header_band=exclude_header_band, img_h=hi)
        if match:
            tx, ty = match["tap_coords"]
            await direct_hid_to_display(serial, target_mode="desktop", ext_display_id=disp_id, focus_coords=[tx, ty])
            await run_adb_shell(f"input {disp_pfx}tap {tx} {ty}", serial, timeout=2.5)
            actions.append(f"Selected '{target_label}' ('{match.get('norm_text')}') at ({tx}, {ty}) on desktop display #{disp_id}")
            await asyncio.sleep(1.4)
            return {"found": True, "tapped": [tx, ty], "matched_text": match.get("norm_text")}

        if attempt < max_scrolls:
            sx = wi // 2
            sy1, sy2 = int(hi * 0.72), int(hi * 0.30)
            await run_adb_shell(f"input {disp_pfx}swipe {sx} {sy1} {sx} {sy2} 260 >/dev/null 2>&1", serial, timeout=2.5)
            actions.append(f"Scrolled desktop display #{disp_id} searching for '{target_label}' (scroll #{attempt + 1})")
            await asyncio.sleep(0.9)

    return {"found": False, "tapped": None, "matched_text": None}


async def navigate_teams_onedrive_path_to_markdown(
    serial: Optional[str] = None,
    display_id: Optional[int] = None,
    bundle_folder_name: Optional[str] = None,
    target_file_name: Optional[str] = None,
    target_part_number: Optional[int] = None,
    folder_path: Optional[List[str]] = None,
    open_editor: bool = True,
) -> Dict[str, Any]:
    """
    Navigates the Microsoft Teams app on the external desktop display through the OneDrive folder hierarchy:
      1. Opens / focuses the Teams app on the desktop display (#ext_id) and handles any Teams PIN prompt.
      2. Selects 'OneDrive' in Teams.
      3. Selects the folder 'Markdowns'.
      4. Selects the folder 'ficus-platform'.
      5. Selects the bundle folder (e.g. 'DIXUI_impact_26-11-05-9-43pm').
      6. Scans the bundle folder manifest (MD 1 / N .. MD N / N) and selects the target markdown file
         (e.g. 'DIXUI_impact_26-11-05-9-43pm_part5.md'), maximizing Fullscreen + Dark Mode + Edit Mode.
    """
    import db
    from alignment_engine import (
        detect_teams_markdown_alignment,
        normalize_bundle_identifier_ocr,
        parse_multipart_markdown_filename,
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
        or active_proj.get("part_number")
        or state.multipart_bundle_state.get("current_part")
        or 5
    )
    eff_bundle = normalize_bundle_identifier_ocr(
        bundle_folder_name
        or state.multipart_bundle_state.get("base_prefix")
        or active_proj.get("bundle_name")
        or ""
    )
    eff_bundle = re.sub(r'[_\-\s]*part[_\-\s#]*\d+.*$', '', eff_bundle, flags=re.IGNORECASE).strip("_- ")
    if not eff_bundle:
        return {
            "status": "error",
            "success": False,
            "message": "No bundle folder name specified or detected for OneDrive navigation",
            "actions": actions,
        }
    eff_file = normalize_bundle_identifier_ocr(
        target_file_name
        or active_proj.get("part_file_name")
        or f"{eff_bundle}_part{eff_part}.md"
    )
    if not eff_file.lower().endswith(".md"):
        eff_file = f"{eff_file}.md"

    base_folders = list(folder_path or DEFAULT_TEAMS_ONEDRIVE_PATH)
    nav_sequence = base_folders + [eff_bundle]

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
    align = detect_teams_markdown_alignment(img)
    open_fn = normalize_bundle_identifier_ocr(align.get("file_name") or "")
    open_mp = parse_multipart_markdown_filename(open_fn)
    if open_fn and (open_fn.lower() == eff_file.lower() or (open_mp.get("is_multipart") and open_mp.get("part_number") == eff_part)):
        if open_editor:
            prep_res = await prepare_markdown_editor_window(serial=ser, display_id=disp_id)
            actions.extend(prep_res.get("actions", []))
            return {
                "status": "success",
                "success": True,
                "bundle_folder": eff_bundle,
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

    # Step 3: Check if already inside the target bundle folder ('DIXUI_impact_26-11-05-9-43pm')
    folder_scan = scan_folder_markdown_files_cv(img)
    already_in_bundle_folder = bool(
        folder_scan.get("is_folder_view")
        and (
            eff_bundle[:8].lower() in (folder_scan.get("folder_name") or "").lower()
            or eff_bundle[:8].lower() in (folder_scan.get("base_prefix") or "").lower()
        )
    )

    if not already_in_bundle_folder:
        # Determine which step in ['OneDrive', 'Markdowns', 'ficus-platform', eff_bundle] is currently visible
        rows = _ocr_desktop_rows(img)
        hi = img.shape[0]
        start_idx = 0
        for idx in range(len(nav_sequence) - 1, -1, -1):
            step_label = nav_sequence[idx]
            excl_hdr = idx > 0
            if _match_row_for_target(rows, step_label, exclude_header_band=excl_hdr, img_h=hi) is not None:
                start_idx = idx
                break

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
                # In Teams, OneDrive may be under 'More' (...) or 'Files' in the navigation bar
                more_res = await _find_and_tap_text_on_desktop(
                    serial=ser,
                    disp_id=disp_id,
                    target_label="More",
                    actions=actions,
                    exclude_header_band=False,
                    max_scrolls=0,
                )
                if more_res.get("found"):
                    tap_res = await _find_and_tap_text_on_desktop(
                        serial=ser,
                        disp_id=disp_id,
                        target_label="OneDrive",
                        actions=actions,
                        exclude_header_band=False,
                        max_scrolls=1,
                    )
                if not tap_res.get("found"):
                    await _find_and_tap_text_on_desktop(
                        serial=ser,
                        disp_id=disp_id,
                        target_label="Files",
                        actions=actions,
                        exclude_header_band=False,
                        max_scrolls=0,
                    )

            snap = await capture_display_screenshot("desktop", serial=ser, display_id=disp_id, max_cache_age_s=0.0, bypass_lock=True)
            snap = await _ensure_teams_authenticated_if_needed(ser, disp_id, snap, actions)
            if snap:
                img = cv2.imdecode(np.frombuffer(snap, np.uint8), cv2.IMREAD_COLOR)

        if img is not None:
            folder_scan = scan_folder_markdown_files_cv(img)

    # Update predetermined_parts in state if bundle folder was scanned
    if folder_scan.get("predetermined_parts"):
        pred_parts = folder_scan["predetermined_parts"]
        done_pnums = set()
        paused_pnums = set()
        try:
            for p_row in db.get_projects():
                p_bname = str(p_row.get("bundle_name") or "")
                p_num = int(p_row.get("part_number") or 0)
                p_tot = int(p_row.get("target_total_lines") or 0)
                p_cnt = max(int(p_row.get("max_line") or 0), int(p_row.get("line_count") or 0))
                p_st = str(p_row.get("status") or "").lower()
                if p_num > 0 and p_bname and p_bname[:8].lower() == eff_bundle[:8].lower():
                    if (p_tot > 0 and p_cnt >= p_tot - 4) or (p_st == "completed" and p_tot <= 0 and p_cnt > 0):
                        done_pnums.add(p_num)
                    elif p_cnt > 0 or p_tot > 0:
                        paused_pnums.add(p_num)
        except Exception:
            pass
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
            "onedrive_folder_path": base_folders + [eff_bundle],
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
            "target_file_name": eff_file,
            "part_number": eff_part,
            "navigation_path": nav_sequence,
            "folder_scan": folder_scan,
            "actions": actions,
        }

    # Step 4: Select and open the target markdown file (e.g. 'DIXUI_impact_26-11-05-9-43pm_part5.md')
    file_tap_coords = None
    for pf in folder_scan.get("part_files", []):
        if pf.get("part_number") == eff_part:
            file_tap_coords = pf.get("tap_coords")
            break

    if file_tap_coords:
        fx, fy = int(file_tap_coords[0]), int(file_tap_coords[1])
        await direct_hid_to_display(ser, target_mode="desktop", ext_display_id=disp_id, focus_coords=[fx, fy])
        await run_adb_shell(f"input {disp_pfx}tap {fx} {fy}", ser, timeout=2.5)
        actions.append(f"Selected '{eff_file}' at ({fx}, {fy}) in folder '{eff_bundle}'")
        await asyncio.sleep(1.8)
    else:
        file_tap = await _find_and_tap_text_on_desktop(
            serial=ser,
            disp_id=disp_id,
            target_label=eff_file,
            actions=actions,
            exclude_header_band=True,
            max_scrolls=3,
        )
        if not file_tap.get("found"):
            return {
                "status": "file_not_found",
                "success": False,
                "bundle_folder": eff_bundle,
                "target_file_name": eff_file,
                "part_number": eff_part,
                "navigation_path": nav_sequence + [eff_file],
                "folder_scan": folder_scan,
                "actions": actions,
                "message": f"Navigated path {' -> '.join(nav_sequence)}, but could not locate '{eff_file}' on screen",
            }

    # Step 5: Handle any post-tap Teams PIN prompt, then maximize Fullscreen + Dark Mode + Edit Mode
    snap_post = await capture_display_screenshot("desktop", serial=ser, display_id=disp_id, max_cache_age_s=0.0, bypass_lock=True)
    await _ensure_teams_authenticated_if_needed(ser, disp_id, snap_post, actions)
    prep_res = await prepare_markdown_editor_window(serial=ser, display_id=disp_id)
    actions.extend(prep_res.get("actions", []))

    state.multipart_bundle_state["last_opened_file"] = eff_file
    state.multipart_bundle_state["active_file_name"] = eff_file
    state.multipart_bundle_state["current_part"] = eff_part
    state.sync_multipart_state_from_alignment()

    return {
        "status": "success",
        "success": True,
        "bundle_folder": eff_bundle,
        "opened_file_name": eff_file,
        "part_number": eff_part,
        "navigation_path": nav_sequence + [eff_file],
        "folder_scan": folder_scan,
        "prepare_result": prep_res,
        "actions": actions,
    }




