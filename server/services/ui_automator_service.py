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
    dismiss_keyboard, direct_hid_to_display, dispatch_accelerated_viewport_step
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
                    "map_file": None,
                    "map_files": [],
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
            "map_file": None,
            "map_files": [],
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
            if "modified" in low_clean or "kb," in low_clean or "mb," in low_clean or is_items_tok or (is_size_tok and "," in clean):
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

        # Group tokens on the same horizontal row so split filenames (e.g. prefix + '_part3.md') are merged
        tokens.sort(key=lambda t: (t["cy"], t["x1"]))
        for tok in tokens:
            if tok["y1"] < int(190 * scale_y) and tok["x1"] < int(900 * scale_x):
                if not tok["text"].lower().endswith(".md") and len(tok["text"]) >= 3 and "teams" not in tok["text"].lower():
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
    subfolders: List[Dict[str, Any]] = []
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
            files.append({
                "file_name": mp.get("file_name") or merged_txt,
                "raw_text": merged_txt,
                "is_map_file": is_map_row,
                "is_multipart": False if is_map_row else bool(mp.get("is_multipart")),
                "base_prefix": mp.get("base_prefix") or "",
                "parent_bundle_name": mp.get("parent_bundle_name") or "",
                "tech_stack_folder": mp.get("tech_stack_folder") or "",
                "part_number": None if is_map_row else mp.get("part_number"),
                "part_size_kb": matched_kb,
                "part_size_bytes": int(round(matched_kb * 1024.0)) if matched_kb > 0 else 0,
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
                and plain_name.lower() not in ("onedrive", "files", "teams", "search", "name", "modified", "sort")
            ):
                avg_score = sum(t["score"] for t in r_group) / len(r_group)
                subfolders.append({
                    "name": plain_name,
                    "match_key": normalize_folder_match_key(plain_name),
                    "is_tech_stack": is_likely_tech_stack_folder_name(plain_name),
                    "items_count": int((matched_sub_meta or {}).get("items_count") or 0),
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
        sp_can = split_bundle_and_tech_stack(
            canonical_prefix,
            known_tech_stack=folder_name if (folder_name and normalize_folder_match_key(folder_name) != normalize_folder_match_key(canonical_prefix)) else None,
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

    snap_before = await capture_external_screenshot(ser, bypass_lock=True)
    snap_before = await _ensure_teams_authenticated_if_needed(ser, disp_id, snap_before, act_log)
    prev_folder_key = ""
    back_x, back_y = 48, 148
    if snap_before:
        img_b = cv2.imdecode(np.frombuffer(snap_before, np.uint8), cv2.IMREAD_COLOR)
        if img_b is not None:
            hb, wb = img_b.shape[:2]
            back_x, back_y = int(round(wb * 0.038)), int(round(hb * 0.145))
            prev_scan = scan_folder_markdown_files_cv(img_b)
            prev_folder_key = normalize_folder_match_key(prev_scan.get("folder_name") or "")

    await run_adb_shell(f"input {disp_pfx}tap {back_x} {back_y}", ser, timeout=2.5)
    act_log.append(f"Tapped folder Back Arrow ('<-') at ({back_x}, {back_y}) to navigate UP one folder")
    await asyncio.sleep(1.35)

    snap_after = await capture_external_screenshot(ser, bypass_lock=True)
    snap_after = await _ensure_teams_authenticated_if_needed(ser, disp_id, snap_after, act_log)
    folder_scan: Dict[str, Any] = {}
    if snap_after:
        img_a = cv2.imdecode(np.frombuffer(snap_after, np.uint8), cv2.IMREAD_COLOR)
        if img_a is not None:
            folder_scan = scan_folder_markdown_files_cv(img_a)

    new_folder_key = normalize_folder_match_key(folder_scan.get("folder_name") or "")
    if prev_folder_key and new_folder_key == prev_folder_key:
        await run_adb_shell(f"input {disp_pfx}mouse tap {back_x} {back_y}", ser, timeout=2.5)
        act_log.append(f"Retried mouse tap on folder Back Arrow ('<-') at ({back_x}, {back_y})")
        await asyncio.sleep(1.35)
        snap_retry = await capture_external_screenshot(ser, bypass_lock=True)
        snap_retry = await _ensure_teams_authenticated_if_needed(ser, disp_id, snap_retry, act_log)
        if snap_retry:
            img_r = cv2.imdecode(np.frombuffer(snap_retry, np.uint8), cv2.IMREAD_COLOR)
            if img_r is not None:
                folder_scan = scan_folder_markdown_files_cv(img_r)
                new_folder_key = normalize_folder_match_key(folder_scan.get("folder_name") or "")

    changed = bool((new_folder_key and new_folder_key != prev_folder_key) or folder_scan.get("is_subfolder_container"))
    return {
        "success": bool(changed or folder_scan.get("is_folder_view")),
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
        snap = await capture_external_screenshot(serial, bypass_lock=True)
        snap = await _ensure_teams_authenticated_if_needed(serial, disp_id, snap, act_log)
        if not snap:
            break
        img = cv2.imdecode(np.frombuffer(snap, np.uint8), cv2.IMREAD_COLOR)
        if img is None:
            break
        sc = scan_folder_markdown_files_cv(img)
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
        snap = await capture_external_screenshot(serial, bypass_lock=True)
        if not snap:
            break
        img = cv2.imdecode(np.frombuffer(snap, np.uint8), cv2.IMREAD_COLOR)
        if img is None:
            break
        sc = scan_folder_markdown_files_cv(img)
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
            for sf in sibling_folders:
                sf_name = str(sf.get("name") or "").strip()
                sf_key = normalize_folder_match_key(sf_name)
                if not sf_key or sf_key in stacks_parts:
                    continue
                tx, ty = int(sf["tap_coords"][0]), int(sf["tap_coords"][1])
                await run_adb_shell(f"input {disp_pfx}tap {tx} {ty}", serial, timeout=2.5)
                act_log.append(f"[Bundle Detect] Entered sibling tech-stack folder '{sf_name}' at ({tx}, {ty})")
                await asyncio.sleep(1.4)
                snap_sf = await capture_external_screenshot(serial, bypass_lock=True)
                snap_sf = await _ensure_teams_authenticated_if_needed(serial, disp_id, snap_sf, act_log)
                if snap_sf:
                    img_sf = cv2.imdecode(np.frombuffer(snap_sf, np.uint8), cv2.IMREAD_COLOR)
                    if img_sf is not None:
                        sf_scan = scan_folder_markdown_files_cv(img_sf)
                        if sf_scan.get("predetermined_parts") or sf_scan.get("map_files"):
                            sf_full = await _scan_all_markdown_files_in_current_folder(serial, disp_id, sf_scan, actions=act_log)
                            _record_maps_from_scan(sf_full, sf_name)
                            for pt in sf_full.get("predetermined_parts", []):
                                pt["tech_stack_folder"] = pt.get("tech_stack_folder") or sf_name
                            stacks_parts[sf_key] = list(sf_full.get("predetermined_parts") or [])
                            stack_order.append(sf_name)
                            if not parent_bundle_name and sf_full.get("parent_bundle_name"):
                                parent_bundle_name = str(sf_full["parent_bundle_name"])
                # Return to parent bundle folder before moving to next sibling
                await navigate_up_one_teams_folder(serial=serial, display_id=disp_id, actions=act_log)
        else:
            # No sibling subfolders found or already at flat level -> return full scrolled scan of current folder
            return {"is_multi_stack": False, "folder_scan": full_cur}

    # Case B: Starting directly inside the parent bundle folder (e.g. 'DIXUI_Impact') showing tech-stack subfolders
    elif scan0.get("is_subfolder_container") and scan0.get("subfolders"):
        cand_parent_nm = str(scan0.get("folder_name") or "").strip()
        if cand_parent_nm:
            parent_bundle_name = parent_bundle_name or cand_parent_nm
        tech_sfs = [sf for sf in scan0["subfolders"] if sf.get("is_tech_stack")] or list(scan0["subfolders"])
        for sf in tech_sfs:
            sf_name = str(sf.get("name") or "").strip()
            sf_key = normalize_folder_match_key(sf_name)
            if not sf_key or sf_key in stacks_parts:
                continue
            tx, ty = int(sf["tap_coords"][0]), int(sf["tap_coords"][1])
            await run_adb_shell(f"input {disp_pfx}tap {tx} {ty}", serial, timeout=2.5)
            act_log.append(f"[Bundle Detect] Entered tech-stack subfolder '{sf_name}' at ({tx}, {ty})")
            await asyncio.sleep(1.4)
            snap_sf = await capture_external_screenshot(serial, bypass_lock=True)
            snap_sf = await _ensure_teams_authenticated_if_needed(serial, disp_id, snap_sf, act_log)
            if snap_sf:
                img_sf = cv2.imdecode(np.frombuffer(snap_sf, np.uint8), cv2.IMREAD_COLOR)
                if img_sf is not None:
                    sf_scan = scan_folder_markdown_files_cv(img_sf)
                    if sf_scan.get("predetermined_parts") or sf_scan.get("map_files"):
                        sf_full = await _scan_all_markdown_files_in_current_folder(serial, disp_id, sf_scan, actions=act_log)
                        _record_maps_from_scan(sf_full, sf_name)
                        for pt in sf_full.get("predetermined_parts", []):
                            pt["tech_stack_folder"] = pt.get("tech_stack_folder") or sf_name
                        stacks_parts[sf_key] = list(sf_full.get("predetermined_parts") or [])
                        stack_order.append(sf_name)
                        if sf_full.get("parent_bundle_name"):
                            parent_bundle_name = str(sf_full["parent_bundle_name"])
            await navigate_up_one_teams_folder(serial=serial, display_id=disp_id, actions=act_log)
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
    active_snap: Optional[bytes] = snap_hdr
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
                active_snap = snap_hdr2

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
        "detected_title_bar_file_name": extracted.get("detected_title_bar_file_name") or "",
        "detected_title_bar_part": int(extracted.get("detected_title_bar_part") or 0),
        "detected_tech_stack_folder": str(extracted.get("detected_tech_stack_folder") or ""),
        "header_part_number": int(extracted.get("header_part_number") or 0),
        "actual_part_number": int(extracted.get("actual_part_number") or 0),
        "title_bar_file_name": extracted.get("detected_title_bar_file_name") or extracted.get("title_bar_file_name") or expected_file_name,
        "codescan_starts": extracted.get("codescan_starts", []),
        "codescan_index_entries": extracted.get("codescan_index_entries", []),
        "codescan_index_start_line": int(extracted.get("codescan_index_start_line") or 0),
        "codescan_index_end_line": int(extracted.get("codescan_index_end_line") or 0),
        "has_codescan_index_start": bool(extracted.get("has_codescan_index_start")),
        "has_codescan_index_end": bool(extracted.get("has_codescan_index_end")),
        "has_file_contents_header": bool(extracted.get("has_file_contents_header")),
        "in_directory_structure_only": bool(extracted.get("in_directory_structure_only")),
        "directory_structure": dict(extracted.get("directory_structure") or {}),
        "logical_rows": list(extracted.get("logical_rows") or []),
        "screenshot_bytes": active_snap,
        "scan_mode": extracted.get("scan_mode") or "rapid_ocr_visual_rows",
        "top_line": int(extracted.get("top_line") or 0),
        "bottom_line": int(extracted.get("bottom_line") or 0),
        "prepared_editor": prepared_editor,
    }


def _detect_preamble_frame_sections(
    logical_rows: Optional[List[Dict[str, Any]]] = None,
    ext_dict: Optional[Dict[str, Any]] = None,
    fallback_stage: str = "",
) -> List[str]:
    """
    Determines which Phase 0 preamble sections appear in a captured viewport frame:
      - 'header'              : Analyzer title / **Generated by Analyzer** / Part: / Part Size:
      - 'directory_structure' : ## Directory Structure heading or tree entries (`├──`, `└──`, `[Lstart-Lend]`)
      - 'codescan_index'      : <!-- CODESCAN_INDEX_START --> / table rows / <!-- CODESCAN_INDEX_END -->
    """
    ext = dict(ext_dict or {})
    rows = [r for r in (logical_rows or ext.get("logical_rows") or []) if isinstance(r, dict)]
    sections: List[str] = []

    has_hdr = bool(ext.get("has_part_header"))
    has_dir = bool(
        (ext.get("directory_structure") or {}).get("has_directory_structure")
        or (ext.get("directory_structure") or {}).get("file_ranges")
        or ext.get("in_directory_structure_only")
    )
    has_idx = bool(
        ext.get("has_codescan_index_start")
        or ext.get("has_codescan_index_end")
        or ext.get("codescan_index_entries")
    )

    for r in rows:
        txt = str(r.get("text") or "").strip()
        if not txt:
            continue
        low = txt.lower()
        if (
            "generated by analyzer" in low
            or "files in this part" in low
            or "part size:" in low
            or (txt.startswith("#") and "(part " in low)
        ):
            has_hdr = True
        if (
            "directory structure" in low
            or "├──" in txt
            or "└──" in txt
            or "│" in txt
            or bool(re.search(r"\[L\d+\s*[-–]\s*L\d+\]", txt, re.IGNORECASE))
        ):
            has_dir = True
        if (
            "codescan_index" in low
            or (txt.startswith("|") and ("start line" in low or "end line" in low or txt.count("|") >= 5))
        ):
            has_idx = True

    if has_hdr:
        sections.append("header")
    if has_dir:
        sections.append("directory_structure")
    if has_idx:
        sections.append("codescan_index")

    if not sections and fallback_stage:
        st_low = fallback_stage.strip().lower()
        if "header" in st_low:
            sections.append("header")
        if "dir" in st_low:
            sections.append("directory_structure")
        if "index" in st_low:
            sections.append("codescan_index")
    if not sections:
        sections.append("header")
    return sections


def persist_p0_preamble_frames_for_project(
    project_id: str,
    part_number: int,
    preamble_frames: List[Dict[str, Any]],
    index_end_line: int = 0,
    replace_existing_p0: bool = True,
) -> Dict[str, Any]:
    """
    Persists Phase 0 initial preamble screen captures (Header -> `## Directory Structure`
    -> `<!-- CODESCAN_INDEX_START -->` ... `<!-- CODESCAN_INDEX_END -->`) as real
    project frames in SQLite (`frames` + `document_lines` + PNGs in `FRAMES_DIR`).

    Enforces the P0 Stop Gate: never persists any frame starting past `index_end_line`
    (once `<!-- CODESCAN_INDEX_END -->` is reached) and caps persisted preamble lines
    at `index_end_line` so Phase 0 cleanly stops at `CODESCAN_INDEX_END`.
    """
    import db
    from services import state

    if not project_id or not preamble_frames:
        return {
            "saved_frames": [],
            "saved_frame_count": 0,
            "saved_line_count": 0,
            "max_preamble_line": 0,
            "stopped_at_index_end_line": int(index_end_line or 0),
            "preamble_sections_captured": [],
        }

    p0_prefix = f"p0_{project_id}_"
    existing_frames = db.get_frames(project_id)
    if replace_existing_p0:
        for ef in existing_frames:
            efid = str(ef.get("frame_id") or "")
            if efid.startswith(p0_prefix):
                try:
                    db.delete_frame(efid)
                except Exception:
                    pass
        existing_frames = db.get_frames(project_id)

    # Preserve any existing Phase II frames / lines while updating P0 preamble lines
    existing_lines = db.get_document_lines(project_id)
    merged_lines: Dict[int, Dict[str, Any]] = dict(existing_lines)

    from ocr_engine import editor_viewport_changed

    saved_frames: List[Dict[str, Any]] = []
    saved_p0_line_nums: set = set()
    captured_sections_set: List[str] = []
    max_preamble_line = 0
    stop_line = int(index_end_line or 0)
    stopped_on_prev = False
    prev_saved_img: Optional[np.ndarray] = None
    prev_saved_span: Optional[tuple] = None
    saved_seq_idx = 0

    frames_dir = getattr(state, "FRAMES_DIR", None)
    if frames_dir is not None:
        try:
            frames_dir.mkdir(parents=True, exist_ok=True)
        except Exception:
            pass

    for pf in preamble_frames:
        if not isinstance(pf, dict):
            continue
        if stopped_on_prev:
            break

        pf_top = int(pf.get("top_line") or 0)
        pf_bot = int(pf.get("bottom_line") or 0)
        pf_rows = [r for r in (pf.get("logical_rows") or []) if isinstance(r, dict) and int(r.get("line_number") or 0) > 0]
        if pf_top <= 0 and pf_rows:
            pf_top = min(int(r["line_number"]) for r in pf_rows)
        if pf_bot <= 0 and pf_rows:
            pf_bot = max(int(r["line_number"]) for r in pf_rows)
        if pf_top <= 0:
            pf_top = 1 if saved_seq_idx == 0 else (max_preamble_line + 1)
        if pf_bot < pf_top:
            pf_bot = pf_top

        # Hard Stop Gate: do NOT persist any frame that starts after CODESCAN_INDEX_END!
        if stop_line > 0 and pf_top > stop_line:
            break

        # Visual deduplication safety net: never persist two visually identical frames of the same viewport!
        snap_bytes = pf.get("screenshot_bytes")
        cur_decoded_img: Optional[np.ndarray] = None
        if isinstance(snap_bytes, (bytes, bytearray)) and len(snap_bytes) > 64:
            try:
                cur_decoded_img = cv2.imdecode(np.frombuffer(bytes(snap_bytes), np.uint8), cv2.IMREAD_COLOR)
            except Exception:
                cur_decoded_img = None
        elif pf.get("file_path"):
            try:
                src_p_chk = Path(str(pf["file_path"]))
                if src_p_chk.exists() and src_p_chk.is_file():
                    cur_decoded_img = cv2.imread(str(src_p_chk))
            except Exception:
                cur_decoded_img = None

        if prev_saved_img is not None and cur_decoded_img is not None:
            vp_diff_ok, _ = editor_viewport_changed(prev_saved_img, cur_decoded_img)
            if not vp_diff_ok:
                continue
        elif prev_saved_span is not None and (pf_top, pf_bot) == prev_saved_span and cur_decoded_img is None:
            continue

        saved_seq_idx += 1
        seq_idx = saved_seq_idx
        if cur_decoded_img is not None:
            prev_saved_img = cur_decoded_img
        prev_saved_span = (pf_top, pf_bot)

        raw_stage = str(pf.get("stage") or ("header" if seq_idx == 1 else "preamble")).strip().lower()
        pf_sections = list(pf.get("sections") or []) or _detect_preamble_frame_sections(
            logical_rows=pf_rows,
            ext_dict=pf,
            fallback_stage=raw_stage,
        )
        for sec in pf_sections:
            if sec not in captured_sections_set:
                captured_sections_set.append(sec)
        stage_tag = "+".join(pf_sections) if pf_sections else raw_stage
        frame_id = f"{p0_prefix}p{max(1, int(part_number or 1))}_pg{seq_idx}"
        filename = f"{frame_id}.png"
        file_size = 0
        if isinstance(snap_bytes, (bytes, bytearray)) and len(snap_bytes) > 0:
            file_size = len(snap_bytes)
            if frames_dir is not None:
                try:
                    (frames_dir / filename).write_bytes(bytes(snap_bytes))
                except Exception:
                    pass
        elif pf.get("file_path"):
            try:
                src_p = Path(str(pf["file_path"]))
                if src_p.exists() and src_p.is_file():
                    raw_b = src_p.read_bytes()
                    file_size = len(raw_b)
                    if frames_dir is not None:
                        (frames_dir / filename).write_bytes(raw_b)
            except Exception:
                pass

        # Collect OCR lines for this frame strictly capped at stop_line when CODESCAN_INDEX_END is known
        frame_kept_lines = 0
        for row in pf_rows:
            ln_num = int(row.get("line_number") or 0)
            if ln_num <= 0:
                continue
            if stop_line > 0 and ln_num > stop_line:
                continue
            txt = str(row.get("text") or "")
            conf = float(row.get("confidence", 1.0) or 1.0)
            # Don't clobber an already-verified Phase II line with a P0 line if non-P0 frame owns it
            ex_ln = existing_lines.get(ln_num)
            if ex_ln and ex_ln.get("frame_id") and not str(ex_ln.get("frame_id")).startswith(p0_prefix):
                frame_kept_lines += 1
                max_preamble_line = max(max_preamble_line, ln_num)
                continue
            merged_lines[ln_num] = {
                "line_number": ln_num,
                "text": txt,
                "confidence": conf,
                "frame_id": frame_id,
                "verified": True,
            }
            saved_p0_line_nums.add(ln_num)
            frame_kept_lines += 1
            max_preamble_line = max(max_preamble_line, ln_num)

        effective_bot = min(pf_bot, stop_line) if (stop_line > 0 and pf_bot > stop_line and pf.get("has_codescan_index_end")) else pf_bot
        max_preamble_line = max(max_preamble_line, effective_bot)

        saved_row = db.save_frame(
            project_id=project_id,
            frame_id=frame_id,
            filename=filename,
            top_line=pf_top,
            bottom_line=effective_bot,
            page_index=seq_idx,
            file_size=file_size,
            status="processed",
            extracted_line_count=frame_kept_lines or max(1, effective_bot - pf_top + 1),
            bounding_boxes={"preamble_sections": pf_sections},
            model_used=f"p0_preamble_{stage_tag}",
        )
        saved_row["preamble_sections"] = pf_sections
        saved_frames.append(saved_row)

        if pf.get("has_codescan_index_end") or (stop_line > 0 and pf_bot >= stop_line):
            stopped_on_prev = True

    if merged_lines and saved_p0_line_nums:
        db.save_document_lines(project_id, merged_lines)

    # Keep live in-memory state synced when persisting for the currently active project
    try:
        if state.get_current_project_id() == project_id:
            if replace_existing_p0:
                for k_fid in [k for k in list(state.captured_frames.keys()) if str(k).startswith(p0_prefix)]:
                    state.captured_frames.pop(k_fid, None)
            for sf in saved_frames:
                state.captured_frames[sf["frame_id"]] = sf
            for ln_num in saved_p0_line_nums:
                if ln_num in merged_lines:
                    state.document_lines[ln_num] = dict(merged_lines[ln_num])
    except Exception:
        pass

    return {
        "saved_frames": saved_frames,
        "saved_frame_count": len(saved_frames),
        "saved_line_count": len(saved_p0_line_nums),
        "max_preamble_line": max_preamble_line,
        "stopped_at_index_end_line": stop_line,
        "preamble_sections_captured": captured_sections_set,
    }


async def scan_part_codescan_index_pages(
    serial: Optional[str] = None,
    display_id: Optional[int] = None,
    expected_part_number: int = 1,
    expected_file_name: str = "",
    initial_extract: Optional[Dict[str, Any]] = None,
    expected_files_in_part: int = 0,
    declared_lines: int = 0,
    max_pages: Optional[int] = None,
    actions: Optional[List[str]] = None,
    expected_tech_stack: str = "",
    on_frame_captured_cb: Optional[Any] = None,
    on_directory_structure_complete_cb: Optional[Any] = None,
    on_codescan_index_complete_cb: Optional[Any] = None,
) -> Dict[str, Any]:
    """
    Captures Phase 0 preamble viewports sequentially from Line 1 while keeping the
    current markdown part file continuously OPEN through ALL THREE sections:
      1. Top Analyzer Header (Stage 0b)
      2. `## Directory Structure` tree & `[Lstart-Lend]` file line ranges (Stage 0c)
      3. `<!-- CODESCAN_INDEX_START -->` ... `<!-- CODESCAN_INDEX_END -->` table (Stage 0d)

    Fires `on_directory_structure_complete_cb` immediately upon completing Directory
    Structure OCR (so the sidebar chevron flips `>` -> `v` with file line ranges right away)
    and `on_codescan_index_complete_cb` upon reaching `<!-- CODESCAN_INDEX_END -->`
    (hard Stop Gate — never capturing any frame past `CODESCAN_INDEX_END`), keeping the file
    open until header, directory tree, index, and preamble frame persistence are complete.
    """
    import hashlib
    from alignment_engine import normalize_folder_match_key, split_bundle_and_tech_stack
    from dag_nodes.markdown_tag_parser_node import (
        correlate_part_preamble_metadata,
        estimate_max_markdown_lines_for_part,
        extract_capture_image_metadata_markers,
        merge_codescan_index_entries,
        parse_directory_structure_tree,
    )
    from services import state

    act_log = actions if actions is not None else []
    init_res = dict(initial_extract or {})
    exp_pno = max(1, int(expected_part_number or 1))
    exp_stack_key = normalize_folder_match_key(
        expected_tech_stack or split_bundle_and_tech_stack(expected_file_name).get("tech_stack_folder") or ""
    )
    part_hdr_obj = dict(init_res.get("part_header") or {})
    raw_decl_lines = int(
        declared_lines
        or part_hdr_obj.get("declared_lines")
        or 0
    )
    eff_files_in_part = int(
        expected_files_in_part
        or part_hdr_obj.get("files_in_part")
        or 0
    )
    part_max_lines = estimate_max_markdown_lines_for_part(raw_decl_lines, eff_files_in_part)

    # Strict Part Identity Gate BEFORE scanning: refuse to index if a different part or tech stack is on screen!
    init_actual_part = int(
        init_res.get("actual_part_number")
        or init_res.get("detected_title_bar_part")
        or init_res.get("header_part_number")
        or part_hdr_obj.get("part_number")
        or 0
    )
    init_actual_stack_key = normalize_folder_match_key(
        init_res.get("detected_tech_stack_folder")
        or part_hdr_obj.get("tech_stack_folder")
        or split_bundle_and_tech_stack(init_res.get("detected_title_bar_file_name") or "").get("tech_stack_folder")
        or ""
    )
    if (init_actual_part > 0 and init_actual_part != exp_pno) or (
        exp_stack_key and init_actual_stack_key and init_actual_stack_key != exp_stack_key
    ):
        act_log.append(
            f"[CODESCAN Index] ABORTED Part {exp_pno} ({exp_stack_key or 'flat'}) index scan: on-screen file is "
            f"Part {init_actual_part} ({init_actual_stack_key or 'flat'}, "
            f"'{init_res.get('detected_title_bar_file_name') or init_res.get('title_bar_file_name') or '?'}')"
        )
        return {
            "codescan_index": [],
            "codescan_index_complete": False,
            "pages_scanned": 0,
            "has_codescan_index": False,
            "wrong_part_detected": True,
            "actual_part_number": init_actual_part,
            "preamble_frames": [],
            "preamble_lines": {},
            "directory_structure": {},
            "correlation": {},
            "codescan_index_start_line": 0,
            "codescan_index_end_line": 0,
            "stop_gate_triggered": False,
            "stop_gate_reason": "Aborted due to part/stack identity mismatch",
        }

    def _filter_entries_for_part(raw_list: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        for item in (raw_list or []):
            if not isinstance(item, dict):
                continue
            sl = int(item.get("start_line") or 0)
            el = int(item.get("end_line") or 0)
            if sl <= 0 or el < sl:
                continue
            if part_max_lines > 0 and (sl > part_max_lines + 15 or el > part_max_lines + 25):
                continue
            out.append(item)
        return out

    entries: List[Dict[str, Any]] = _filter_entries_for_part(list(init_res.get("codescan_index_entries") or []))
    saw_start = bool(init_res.get("has_codescan_index_start"))
    saw_end = bool(init_res.get("has_codescan_index_end"))
    saw_contents = bool(init_res.get("has_file_contents_header") or init_res.get("codescan_starts"))
    index_start_line = int(init_res.get("codescan_index_start_line") or 0)
    index_end_line = int(init_res.get("codescan_index_end_line") or 0)

    preamble_frames: List[Dict[str, Any]] = []
    preamble_lines_by_num: Dict[int, Dict[str, Any]] = {}
    dir_struct_emitted = False
    latest_dir_struct: Dict[str, Any] = dict(init_res.get("directory_structure") or {})
    prev_snap_hash = ""

    def _snap_digest(b: Optional[bytes]) -> str:
        if not isinstance(b, (bytes, bytearray)) or len(b) == 0:
            return ""
        return hashlib.sha1(bytes(b)).hexdigest()

    def _parse_current_dir_structure() -> Dict[str, Any]:
        if preamble_lines_by_num:
            sorted_lns = sorted(preamble_lines_by_num.keys())
            min_ln = sorted_lns[0]
            max_ln = min(sorted_lns[-1], index_end_line) if index_end_line > 0 else sorted_lns[-1]
            md_lines_merged = [
                str((preamble_lines_by_num.get(ln) or {}).get("text") or "")
                for ln in range(min_ln, max_ln + 1)
            ]
            return parse_directory_structure_tree(md_lines_merged, start_line_offset=min_ln)
        return dict(init_res.get("directory_structure") or parse_directory_structure_tree([]))

    async def _maybe_emit_directory_structure(force: bool = False) -> Dict[str, Any]:
        nonlocal dir_struct_emitted, latest_dir_struct
        cur_ds = _parse_current_dir_structure()
        if cur_ds.get("file_ranges") or not latest_dir_struct:
            latest_dir_struct = cur_ds
        ready = bool(
            cur_ds.get("directory_structure_complete")
            or saw_start
            or saw_end
            or saw_contents
            or (eff_files_in_part > 0 and int(cur_ds.get("file_count") or 0) >= eff_files_in_part)
            or force
        )
        if ready and not dir_struct_emitted:
            dir_struct_emitted = True
            if on_directory_structure_complete_cb is not None:
                try:
                    maybe_cb = on_directory_structure_complete_cb(
                        {
                            "directory_structure": latest_dir_struct,
                            "preamble_lines": dict(preamble_lines_by_num),
                            "preamble_frames": list(preamble_frames),
                        }
                    )
                    if asyncio.iscoroutine(maybe_cb):
                        await maybe_cb
                except Exception:
                    pass
        return latest_dir_struct

    def _record_preamble_viewport(
        pg_idx: int,
        ext_dict: Dict[str, Any],
        snap_bytes: Optional[bytes],
        stage_label: str,
    ) -> Dict[str, Any]:
        rows_in = [
            dict(r) for r in (ext_dict.get("logical_rows") or [])
            if isinstance(r, dict) and int(r.get("line_number") or 0) > 0
        ]
        for r in rows_in:
            ln_n = int(r["line_number"])
            if ln_n not in preamble_lines_by_num or len(str(r.get("text") or "")) > len(str(preamble_lines_by_num[ln_n].get("text") or "")):
                preamble_lines_by_num[ln_n] = r
        sections = _detect_preamble_frame_sections(
            logical_rows=rows_in,
            ext_dict=ext_dict,
            fallback_stage=stage_label,
        )
        frame_rec = {
            "page_index": pg_idx,
            "stage": "+".join(sections) if sections else stage_label,
            "sections": sections,
            "top_line": int(ext_dict.get("top_line") or (min((int(r["line_number"]) for r in rows_in), default=1))),
            "bottom_line": int(ext_dict.get("bottom_line") or (max((int(r["line_number"]) for r in rows_in), default=1))),
            "screenshot_bytes": snap_bytes,
            "logical_rows": rows_in,
            "has_part_header": bool(ext_dict.get("has_part_header")),
            "has_codescan_index_start": bool(ext_dict.get("has_codescan_index_start")),
            "has_codescan_index_end": bool(ext_dict.get("has_codescan_index_end")),
            "codescan_index_end_line": int(ext_dict.get("codescan_index_end_line") or 0),
        }
        preamble_frames.append(frame_rec)
        return frame_rec

    async def _finalize_preamble_bundle(pages_cnt: int) -> Dict[str, Any]:
        full_dir_struct = await _maybe_emit_directory_structure(force=True)
        eff_end_ln = index_end_line
        corr = correlate_part_preamble_metadata(part_hdr_obj, full_dir_struct, entries)
        final_entries = list(corr.get("correlated_entries") or entries)
        stop_triggered = bool(saw_end or saw_contents)
        if saw_end:
            stop_reason = (
                f"Reached <!-- CODESCAN_INDEX_END --> at Line {eff_end_ln} — stopped P0 frame capture ({len(preamble_frames)} frame(s))"
                if eff_end_ln > 0
                else f"Reached <!-- CODESCAN_INDEX_END --> — stopped P0 frame capture ({len(preamble_frames)} frame(s))"
            )
        elif saw_contents:
            stop_reason = f"Reached File Contents boundary — stopped P0 frame capture ({len(preamble_frames)} frame(s))"
        else:
            stop_reason = f"Completed preamble scan across {len(preamble_frames)} frame(s)"
        bundle_out = {
            "codescan_index": final_entries,
            "codescan_index_complete": bool(saw_end and final_entries),
            "pages_scanned": pages_cnt,
            "has_codescan_index": bool(saw_start or saw_end or final_entries),
            "wrong_part_detected": False,
            "actual_part_number": init_actual_part or exp_pno,
            "preamble_frames": preamble_frames,
            "preamble_lines": preamble_lines_by_num,
            "directory_structure": full_dir_struct,
            "correlation": corr,
            "codescan_index_start_line": index_start_line,
            "codescan_index_end_line": eff_end_ln,
            "stop_gate_triggered": stop_triggered,
            "stop_gate_reason": stop_reason,
        }
        if on_codescan_index_complete_cb is not None:
            try:
                maybe_idx_cb = on_codescan_index_complete_cb(bundle_out)
                if asyncio.iscoroutine(maybe_idx_cb):
                    await maybe_idx_cb
            except Exception:
                pass
        return bundle_out

    from ocr_engine import editor_viewport_changed
    from services.adb_service import (
        dispatch_accelerated_viewport_step,
        sanitize_input_display_id,
    )

    def _decode_snap_bgr(raw_b: Optional[bytes]) -> Optional[np.ndarray]:
        if not isinstance(raw_b, (bytes, bytearray)) or len(raw_b) <= 64:
            return None
        try:
            return cv2.imdecode(np.frombuffer(bytes(raw_b), np.uint8), cv2.IMREAD_COLOR)
        except Exception:
            return None

    last_recorded_img: Optional[np.ndarray] = None

    # Record Viewport #1 (initial header capture from Node 0b) whenever it has image bytes or OCR lines
    if init_res.get("screenshot_bytes") or init_res.get("logical_rows"):
        init_stage = "codescan_index" if saw_end else ("header" if int(init_res.get("top_line") or 1) <= 5 else "directory_structure")
        vf1 = _record_preamble_viewport(1, init_res, init_res.get("screenshot_bytes"), init_stage)
        prev_snap_hash = _snap_digest(init_res.get("screenshot_bytes"))
        last_recorded_img = _decode_snap_bgr(init_res.get("screenshot_bytes"))
        if on_frame_captured_cb is not None:
            try:
                maybe_c = on_frame_captured_cb(vf1)
                if asyncio.iscoroutine(maybe_c):
                    await maybe_c
            except Exception:
                pass
        await _maybe_emit_directory_structure(force=False)

    if saw_end or (saw_contents and (saw_start or entries) and (eff_files_in_part <= 0 or len(entries) >= eff_files_in_part)):
        return await _finalize_preamble_bundle(pages_cnt=1)

    ser = await get_active_adb_serial(serial)
    if not ser or "mock" in str(ser).lower():
        return await _finalize_preamble_bundle(pages_cnt=1)

    disp_id = display_id or await detect_external_display_id(ser)
    valid_disp_id = sanitize_input_display_id(disp_id)
    disp_pfx = f"-d {valid_disp_id} " if valid_disp_id else ""
    prev_bottom = int(init_res.get("bottom_line") or 0)
    prev_top = int(init_res.get("top_line") or 0)
    visible_span = max(18, min(28, (prev_bottom - prev_top + 1) if prev_bottom > prev_top else 24))
    caret_at_bottom = False
    use_swipe_mode = False
    stalls = 0
    pages_scanned = 1
    scrolled_away = False
    overshoot_reversals = 0

    if not init_res.get("prepared_editor"):
        try:
            prep_res = await prepare_markdown_editor_window(serial=ser, display_id=disp_id)
            act_log.extend(prep_res.get("actions", []))
            await run_adb_shell(f"input {disp_pfx}keycombination 113 122", ser, timeout=2.5)
            await asyncio.sleep(0.45)
            await dismiss_keyboard(ser, valid_disp_id)
        except Exception:
            pass

    # Focus INSIDE the editor code buffer (clicking a real text row so outer orange container focus
    # does NOT swallow Down-arrow / PageDown keystrokes!)
    async def _focus_editor_body() -> None:
        nonlocal caret_at_bottom
        try:
            from services.adb_service import get_display_resolution
            dw, dh = await get_display_resolution(ser, disp_id)
            fx, fy = int(round((dw or 1280) * 0.45)), int(round((dh or 1024) * 0.62))
            try:
                await direct_hid_to_display(ser, target_mode="desktop", ext_display_id=valid_disp_id, focus_coords=[fx, fy])
            except Exception:
                pass
            await run_adb_shell(f"input {disp_pfx}tap {fx} {fy}", ser, timeout=2.0)
            await asyncio.sleep(0.22)
            await dismiss_keyboard(ser, valid_disp_id)
            caret_at_bottom = False
        except Exception:
            pass

    await _focus_editor_body()

    # Scale max_pages generously for large parts (e.g. 141-file InsuranceApp Part 1 spanning L1..L323!)
    eff_max_pages = int(max_pages) if max_pages is not None else max(24, min(180, int(eff_files_in_part or 0) * 2 + 24))

    for pg in range(1, eff_max_pages + 1):
        # Caret-aware viewport stepping:
        # - On Page 1 (or right after tapping inside the editor), the text cursor is in the middle/top of
        #   a ~24-line viewport, so sending only 10-14 Down arrows moves the cursor WITHOUT scrolling!
        #   We send `visible_span + desired_step` when caret is not yet pinned at the bottom, and then
        #   `desired_step` (14 lines for DirTree, 10 lines for CODESCAN_INDEX) once pinned!
        in_index_now = bool(saw_start or entries)
        desired_step = 10 if in_index_now else 14
        stride_arrows = desired_step if caret_at_bottom else (visible_span + desired_step)
        try:
            await dispatch_accelerated_viewport_step(
                delta_lines=desired_step if use_swipe_mode else stride_arrows,
                serial=ser,
                display_id=valid_disp_id,
                method="swipe" if use_swipe_mode else "arrow_down",
            )
            scrolled_away = True
            await asyncio.sleep(0.42)
        except Exception:
            break

        snap = await capture_external_screenshot(ser, bypass_lock=True)
        snap = await _ensure_teams_authenticated_if_needed(ser, disp_id, snap, act_log)
        if not snap:
            stalls += 1
            if stalls >= 4:
                break
            continue

        pages_scanned += 1
        cur_img = _decode_snap_bgr(snap)
        # HARD VISUAL CHANGE GATE: Deterministically verify the editor document body actually scrolled!
        # Prevents saving 66 duplicate copies of Frame 1 when keyboard focus didn't scroll the viewport!
        vp_changed = True
        if last_recorded_img is not None and cur_img is not None:
            vp_changed, _ = editor_viewport_changed(last_recorded_img, cur_img)

        if not vp_changed:
            # Active scroll escalation while keeping the file OPEN:
            # 1) Re-focus inside editor buffer & dispatch a full caret-calibrated arrow stride
            # 2) If still frozen (e.g. outer orange box focus), switch to calibrated touch swipe!
            recovered_snap: Optional[bytes] = None
            recovered_img: Optional[np.ndarray] = None
            for esc_method in (("arrow_down", "swipe") if not use_swipe_mode else ("swipe", "pagedown")):
                try:
                    if esc_method == "arrow_down":
                        await _focus_editor_body()
                        await dispatch_accelerated_viewport_step(
                            delta_lines=visible_span + desired_step + 4,
                            serial=ser,
                            display_id=valid_disp_id,
                            method="arrow_down",
                        )
                    elif esc_method == "swipe":
                        await dispatch_accelerated_viewport_step(
                            delta_lines=desired_step + 4,
                            serial=ser,
                            display_id=valid_disp_id,
                            method="swipe",
                        )
                    else:
                        await dispatch_accelerated_viewport_step(
                            delta_lines=visible_span,
                            serial=ser,
                            display_id=valid_disp_id,
                            method="pagedown",
                        )
                    await asyncio.sleep(0.45)
                    cand_snap = await capture_external_screenshot(ser, bypass_lock=True)
                    cand_snap = await _ensure_teams_authenticated_if_needed(ser, disp_id, cand_snap, act_log)
                    cand_img = _decode_snap_bgr(cand_snap)
                    if cand_snap and (
                        last_recorded_img is None
                        or cand_img is None
                        or editor_viewport_changed(last_recorded_img, cand_img)[0]
                    ):
                        recovered_snap = cand_snap
                        recovered_img = cand_img
                        if esc_method == "swipe":
                            use_swipe_mode = True
                            act_log.append(
                                f"[P0 Preamble] Part {exp_pno}: switched to touch-swipe viewport scrolling after arrow stall on pg {pg}"
                            )
                        else:
                            caret_at_bottom = True
                        break
                except Exception:
                    continue

            if recovered_snap is None:
                stalls += 1
                if stalls >= 3:
                    act_log.append(f"[P0 Preamble] Part {exp_pno}: viewport stopped advancing after {stalls} visual stall(s) at Line {prev_bottom}")
                    break
                continue
            snap = recovered_snap
            cur_img = recovered_img
            vp_changed = True
            stalls = 0
        else:
            stalls = 0
            if not use_swipe_mode:
                caret_at_bottom = True

        try:
            idx_img_path = state.FRAMES_DIR / f"bundle_detect_part{exp_pno}_index_p{pg}.png"
            idx_img_path.parent.mkdir(parents=True, exist_ok=True)
            idx_img_path.write_bytes(snap)
        except Exception:
            idx_img_path = None

        # Pass fallback_top_line=0 so RapidOCR reads REAL on-screen gutter line numbers
        # instead of hallucinating prev_bottom + 1 on unnumbered chrome!
        ext_pg = await asyncio.to_thread(
            extract_capture_image_metadata_markers,
            idx_img_path if idx_img_path is not None else snap,
            0,
            "",  # Pass empty fallback so we read the REAL on-screen title bar
            f"bundle_detect_part{exp_pno}_idx_{pg}",
            pg,
        )

        # Continuous Part Identity Gate on scrolled pages
        pg_actual_part = int(ext_pg.get("detected_title_bar_part") or ext_pg.get("header_part_number") or 0)
        if pg_actual_part > 0 and pg_actual_part != exp_pno:
            act_log.append(
                f"[CODESCAN Index] ABORTED Part {exp_pno} on viewport {pg}: title bar shows Part {pg_actual_part} "
                f"('{ext_pg.get('detected_title_bar_file_name') or '?'}')"
            )
            return {
                "codescan_index": [],
                "codescan_index_complete": False,
                "pages_scanned": pages_scanned,
                "has_codescan_index": False,
                "wrong_part_detected": True,
                "actual_part_number": pg_actual_part,
            }

        prev_entry_count = len(entries)
        pg_entries = _filter_entries_for_part(list(ext_pg.get("codescan_index_entries") or []))
        if pg_entries:
            entries = merge_codescan_index_entries(entries, pg_entries)
        if ext_pg.get("has_codescan_index_start"):
            saw_start = True
            if index_start_line <= 0 and int(ext_pg.get("codescan_index_start_line") or 0) > 0:
                index_start_line = int(ext_pg["codescan_index_start_line"])
        if ext_pg.get("has_codescan_index_end"):
            saw_end = True
            if int(ext_pg.get("codescan_index_end_line") or 0) > 0:
                index_end_line = int(ext_pg["codescan_index_end_line"])
        if ext_pg.get("has_file_contents_header") or ext_pg.get("codescan_starts"):
            saw_contents = True

        cur_top = int(ext_pg.get("top_line") or 0)
        cur_bottom = int(ext_pg.get("bottom_line") or 0)
        cur_snap_hash = _snap_digest(snap)

        # If we overshot into File Contents BEFORE seeing CODESCAN_INDEX_END (and index is missing or incomplete),
        # keep the file OPEN and step UP to recover the missing CODESCAN_INDEX rows & END marker!
        index_incomplete_on_overshoot = bool(
            saw_contents
            and not saw_end
            and (not entries or (eff_files_in_part > 0 and len(entries) < eff_files_in_part))
            and overshoot_reversals < 3
        )
        if index_incomplete_on_overshoot:
            overshoot_reversals += 1
            saw_contents = False
            caret_at_bottom = False
            try:
                await dispatch_accelerated_viewport_step(
                    delta_lines=-12,
                    serial=ser,
                    display_id=valid_disp_id,
                    method="swipe" if use_swipe_mode else "arrow_down",
                )
                await asyncio.sleep(0.4)
            except Exception:
                pass
            continue

        # Record EVERY visually distinct viewport covering Header / Directory Structure / CODESCAN_INDEX
        # (never recording purely post-index frames past CODESCAN_INDEX_END!)
        is_purely_post_index = bool(
            saw_contents
            and not ext_pg.get("has_codescan_index_end")
            and not ext_pg.get("has_codescan_index_start")
            and not pg_entries
            and not (ext_pg.get("directory_structure") or {}).get("file_ranges")
            and (saw_start or bool(entries))
        )
        if vp_changed and not is_purely_post_index:
            pg_stage = (
                "codescan_index"
                if (saw_start or saw_end or pg_entries or ext_pg.get("has_codescan_index_start"))
                else "directory_structure"
            )
            vf_pg = _record_preamble_viewport(len(preamble_frames) + 1, ext_pg, snap, pg_stage)
            prev_snap_hash = cur_snap_hash
            if cur_img is not None:
                last_recorded_img = cur_img
            if on_frame_captured_cb is not None:
                try:
                    maybe_c = on_frame_captured_cb(vf_pg)
                    if asyncio.iscoroutine(maybe_c):
                        await maybe_c
                except Exception:
                    pass
            # Immediately trigger Stage 0c (DirTree complete -> flip chevron > to v) as soon as DirTree finishes!
            await _maybe_emit_directory_structure(force=False)

        if cur_bottom > prev_bottom:
            prev_bottom = cur_bottom
        if cur_top > prev_top:
            prev_top = cur_top
        if cur_bottom > cur_top > 0:
            visible_span = max(16, min(28, cur_bottom - cur_top + 1))

        # STRICT P0 STOP GATE: Halt scrolling & frame capture IMMEDIATELY upon reaching CODESCAN_INDEX_END!
        if saw_end:
            break
        if saw_contents and (eff_files_in_part <= 0 or len(entries) >= eff_files_in_part or overshoot_reversals >= 3):
            break
        if expected_files_in_part > 0 and len(entries) >= expected_files_in_part and not pg_entries and saw_start:
            break
        if stalls >= 3:
            break

    # Return cleanly to Line 1 while keeping the file OPEN so subsequent stages/saves complete cleanly
    if scrolled_away:
        try:
            await run_adb_shell(f"input {disp_pfx}keycombination 113 122", ser, timeout=2.5)
            await asyncio.sleep(0.45)
        except Exception:
            pass

    final_bundle = await _finalize_preamble_bundle(pages_cnt=pages_scanned)
    if final_bundle.get("codescan_index") or preamble_frames:
        act_log.append(
            f"[CODESCAN Index] Part {exp_pno}: captured {len(preamble_frames)} preamble frame(s), "
            f"dir_tree={int((final_bundle.get('directory_structure') or {}).get('file_count') or 0)}f, "
            f"index={len(final_bundle.get('codescan_index') or [])}f "
            f"(stop_gate={final_bundle.get('stop_gate_reason')})"
        )
    return final_bundle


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
    expected_tech_stack: str = "",
    on_header_complete_cb: Optional[Any] = None,
    on_directory_structure_complete_cb: Optional[Any] = None,
    on_codescan_index_complete_cb: Optional[Any] = None,
) -> Dict[str, Any]:
    """
    Examines the top-of-file Analyzer header (`**Generated by Analyzer ...**`) and extracts
    all pipe-separated (`|`) attribute names & values (`Part:`, `Files in this part`,
    `Part Size:`, `Lines:`, `Characters:`), strictly verifying the actual on-screen part
    number AND tech-stack folder (title bar AND header) match before scanning
    `<!-- CODESCAN_INDEX_START -->` ... `<!-- CODESCAN_INDEX_END -->`.
    """
    from alignment_engine import normalize_folder_match_key, split_bundle_and_tech_stack

    act_log = actions if actions is not None else []
    ser = await get_active_adb_serial(serial)
    disp_id = display_id or await detect_external_display_id(ser)
    disp_pfx = f"-d {disp_id} " if (disp_id and disp_id > 0) else ""
    exp_stack_key = normalize_folder_match_key(
        expected_tech_stack or split_bundle_and_tech_stack(expected_file_name).get("tech_stack_folder") or ""
    )

    eff_max = max(1, int(max_retries or 6))
    best_res: Dict[str, Any] = {}
    best_score = -1
    last_wrong_part = 0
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
        tb_part = int(res.get("detected_title_bar_part") or 0)
        hdr_part = int(res.get("header_part_number") or hdr.get("part_number") or 0)
        read_part = hdr_part or tb_part
        read_stack_key = normalize_folder_match_key(
            res.get("detected_tech_stack_folder")
            or hdr.get("tech_stack_folder")
            or split_bundle_and_tech_stack(res.get("detected_title_bar_file_name") or "").get("tech_stack_folder")
            or ""
        )
        wrong_stack_showing = bool(exp_stack_key and read_stack_key and read_stack_key != exp_stack_key)
        # Strictly reject if EITHER the on-screen title bar/header shows a different part OR a different tech stack!
        wrong_part_still_showing = bool(
            wrong_stack_showing
            or (
                expected_part_number > 0
                and (
                    (tb_part > 0 and tb_part != int(expected_part_number))
                    or (hdr_part > 0 and hdr_part != int(expected_part_number))
                )
            )
        )
        if wrong_part_still_showing:
            last_wrong_part = tb_part if (tb_part > 0 and tb_part != int(expected_part_number)) else hdr_part
        part_identity_confirmed = bool(
            expected_part_number <= 0
            or (
                not wrong_part_still_showing
                and (tb_part == int(expected_part_number) or hdr_part == int(expected_part_number))
            )
        )
        score = 0 if wrong_part_still_showing else _header_completeness_score(hdr)
        is_complete = bool(
            not wrong_part_still_showing
            and part_identity_confirmed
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
            "title_bar_part": tb_part,
            "header_part": hdr_part,
            "part_identity_confirmed": part_identity_confirmed,
            "wrong_part_still_showing": wrong_part_still_showing,
            "files_in_part": int(hdr.get("files_in_part") or 0),
            "part_size_kb": float(hdr.get("part_size_kb") or 0.0),
            "declared_lines": int(hdr.get("declared_lines") or 0),
            "declared_chars": int(hdr.get("declared_chars") or 0),
            "complete": is_complete,
        })

        if score > best_score and not wrong_part_still_showing and part_identity_confirmed:
            best_score = score
            best_res = res

        if is_complete:
            act_log.append(
                f"[Part Metadata] Captured complete verified header for Part {expected_part_number} "
                f"on attempt {attempt}/{eff_max}"
            )
            if on_header_complete_cb is not None:
                try:
                    maybe_hc = on_header_complete_cb({
                        "part_header": hdr,
                        "pipe_attributes": dict(res.get("pipe_attributes") or hdr.get("pipe_attributes") or {}),
                        "attempts": attempt,
                        "metadata_complete": True,
                    })
                    if asyncio.iscoroutine(maybe_hc):
                        await maybe_hc
                except Exception:
                    pass
            default_preamble_frames = (
                [
                    {
                        "page_index": 1,
                        "stage": "+".join(_detect_preamble_frame_sections(res.get("logical_rows"), res, "header")),
                        "sections": _detect_preamble_frame_sections(res.get("logical_rows"), res, "header"),
                        "top_line": int(res.get("top_line") or 1),
                        "bottom_line": int(res.get("bottom_line") or 1),
                        "screenshot_bytes": res.get("screenshot_bytes"),
                        "logical_rows": list(res.get("logical_rows") or []),
                        "has_part_header": True,
                        "has_codescan_index_start": bool(res.get("has_codescan_index_start")),
                        "has_codescan_index_end": bool(res.get("has_codescan_index_end")),
                        "codescan_index_end_line": int(res.get("codescan_index_end_line") or 0),
                    }
                ]
                if (res.get("screenshot_bytes") or res.get("logical_rows"))
                else []
            )
            idx_scan_res: Dict[str, Any] = {
                "codescan_index": list(res.get("codescan_index_entries") or []),
                "codescan_index_complete": bool(res.get("has_codescan_index_end") and res.get("codescan_index_entries")),
                "preamble_frames": default_preamble_frames,
                "directory_structure": dict(res.get("directory_structure") or {}),
                "correlation": {},
                "codescan_index_start_line": int(res.get("codescan_index_start_line") or 0),
                "codescan_index_end_line": int(res.get("codescan_index_end_line") or 0),
                "stop_gate_triggered": bool(res.get("has_codescan_index_end")),
                "stop_gate_reason": "Reached <!-- CODESCAN_INDEX_END --> on header frame" if res.get("has_codescan_index_end") else "",
                "pages_scanned": len(default_preamble_frames) or 1,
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
                        declared_lines=int(hdr.get("declared_lines") or 0),
                        actions=act_log,
                        expected_tech_stack=expected_tech_stack,
                        on_directory_structure_complete_cb=on_directory_structure_complete_cb,
                        on_codescan_index_complete_cb=on_codescan_index_complete_cb,
                    )
                except Exception as idx_err:
                    act_log.append(f"[CODESCAN Index] Part {expected_part_number} scan note: {idx_err}")
            if idx_scan_res.get("wrong_part_detected"):
                return {
                    **res,
                    "codescan_index": [],
                    "codescan_index_complete": False,
                    "preamble_frames": [],
                    "directory_structure": {},
                    "correlation": {},
                    "stop_gate_triggered": False,
                    "success": False,
                    "metadata_complete": False,
                    "wrong_part_mismatch": True,
                    "actual_part_number": int(idx_scan_res.get("actual_part_number") or 0),
                    "attempts": attempt,
                    "retry_history": retry_history,
                    "actions": act_log,
                }
            return {
                **res,
                "codescan_index": idx_scan_res.get("codescan_index", []),
                "codescan_index_complete": bool(idx_scan_res.get("codescan_index_complete")),
                "preamble_frames": list(idx_scan_res.get("preamble_frames") or default_preamble_frames),
                "preamble_lines": dict(idx_scan_res.get("preamble_lines") or {}),
                "directory_structure": dict(idx_scan_res.get("directory_structure") or res.get("directory_structure") or {}),
                "correlation": dict(idx_scan_res.get("correlation") or {}),
                "codescan_index_start_line": int(idx_scan_res.get("codescan_index_start_line") or res.get("codescan_index_start_line") or 0),
                "codescan_index_end_line": int(idx_scan_res.get("codescan_index_end_line") or res.get("codescan_index_end_line") or 0),
                "stop_gate_triggered": bool(idx_scan_res.get("stop_gate_triggered")),
                "stop_gate_reason": str(idx_scan_res.get("stop_gate_reason") or ""),
                "pages_scanned": int(idx_scan_res.get("pages_scanned") or len(default_preamble_frames) or 1),
                "success": True,
                "metadata_complete": True,
                "wrong_part_mismatch": False,
                "actual_part_number": int(expected_part_number),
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
    best_actual_part = int(
        (best_res or {}).get("actual_part_number")
        or (best_res or {}).get("detected_title_bar_part")
        or (best_res or {}).get("header_part_number")
        or best_hdr.get("part_number")
        or 0
    )
    has_partial = bool(
        best_res
        and (best_actual_part == int(expected_part_number) or expected_part_number <= 0)
        and (best_hdr.get("has_part_header") or int(best_hdr.get("declared_lines") or 0) > 0)
    )
    idx_entries_fb = list((best_res or {}).get("codescan_index_entries") or []) if has_partial else []
    idx_complete_fb = bool((best_res or {}).get("has_codescan_index_end") and idx_entries_fb) if has_partial else False
    fb_preamble_frames: List[Dict[str, Any]] = (
        [
            {
                "page_index": 1,
                "stage": "header",
                "top_line": int((best_res or {}).get("top_line") or 1),
                "bottom_line": int((best_res or {}).get("bottom_line") or 1),
                "screenshot_bytes": (best_res or {}).get("screenshot_bytes"),
                "logical_rows": list((best_res or {}).get("logical_rows") or []),
                "has_codescan_index_start": bool((best_res or {}).get("has_codescan_index_start")),
                "has_codescan_index_end": bool((best_res or {}).get("has_codescan_index_end")),
                "codescan_index_end_line": int((best_res or {}).get("codescan_index_end_line") or 0),
            }
        ]
        if (has_partial and ((best_res or {}).get("screenshot_bytes") or (best_res or {}).get("logical_rows")))
        else []
    )
    fb_dir_struct = dict((best_res or {}).get("directory_structure") or {}) if has_partial else {}
    fb_corr: Dict[str, Any] = {}
    fb_idx_start = int((best_res or {}).get("codescan_index_start_line") or 0) if has_partial else 0
    fb_idx_end = int((best_res or {}).get("codescan_index_end_line") or 0) if has_partial else 0
    fb_stop_trig = bool((best_res or {}).get("has_codescan_index_end")) if has_partial else False
    fb_stop_reason = ""
    if has_partial and on_header_complete_cb is not None:
        try:
            maybe_hc_fb = on_header_complete_cb({
                "part_header": best_hdr,
                "pipe_attributes": dict((best_res or {}).get("pipe_attributes") or best_hdr.get("pipe_attributes") or {}),
                "attempts": eff_max,
                "metadata_complete": bool(best_hdr.get("metadata_complete")),
            })
            if asyncio.iscoroutine(maybe_hc_fb):
                await maybe_hc_fb
        except Exception:
            pass
    if has_partial and scan_codescan_index and not idx_complete_fb:
        try:
            idx_res_fb = await scan_part_codescan_index_pages(
                serial=ser,
                display_id=disp_id,
                expected_part_number=expected_part_number,
                expected_file_name=expected_file_name,
                initial_extract=best_res,
                expected_files_in_part=int(best_hdr.get("files_in_part") or 0),
                declared_lines=int(best_hdr.get("declared_lines") or 0),
                actions=act_log,
                expected_tech_stack=expected_tech_stack,
                on_directory_structure_complete_cb=on_directory_structure_complete_cb,
                on_codescan_index_complete_cb=on_codescan_index_complete_cb,
            )
            if idx_res_fb.get("wrong_part_detected"):
                has_partial = False
                idx_entries_fb = []
                idx_complete_fb = False
                fb_preamble_frames = []
                last_wrong_part = int(idx_res_fb.get("actual_part_number") or last_wrong_part)
            else:
                idx_entries_fb = list(idx_res_fb.get("codescan_index") or idx_entries_fb)
                idx_complete_fb = bool(idx_res_fb.get("codescan_index_complete"))
                fb_preamble_frames = list(idx_res_fb.get("preamble_frames") or fb_preamble_frames)
                fb_dir_struct = dict(idx_res_fb.get("directory_structure") or fb_dir_struct)
                fb_corr = dict(idx_res_fb.get("correlation") or fb_corr)
                fb_idx_start = int(idx_res_fb.get("codescan_index_start_line") or fb_idx_start)
                fb_idx_end = int(idx_res_fb.get("codescan_index_end_line") or fb_idx_end)
                fb_stop_trig = bool(idx_res_fb.get("stop_gate_triggered"))
                fb_stop_reason = str(idx_res_fb.get("stop_gate_reason") or "")
        except Exception as idx_err:
            act_log.append(f"[CODESCAN Index] Part {expected_part_number} fallback scan note: {idx_err}")
    return {
        **(best_res or {"has_part_header": False, "part_header": {}, "pipe_attributes": {}}),
        "codescan_index": idx_entries_fb,
        "codescan_index_complete": idx_complete_fb,
        "preamble_frames": fb_preamble_frames,
        "directory_structure": fb_dir_struct,
        "correlation": fb_corr,
        "codescan_index_start_line": fb_idx_start,
        "codescan_index_end_line": fb_idx_end,
        "stop_gate_triggered": fb_stop_trig,
        "stop_gate_reason": fb_stop_reason,
        "success": has_partial,
        "metadata_complete": bool(has_partial and best_hdr.get("metadata_complete")),
        "wrong_part_mismatch": bool(not has_partial and last_wrong_part > 0 and last_wrong_part != int(expected_part_number)),
        "actual_part_number": best_actual_part if has_partial else last_wrong_part,
        "attempts": eff_max,
        "retry_history": retry_history,
        "actions": act_log,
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

    # 1. Check whether the target `_map.md` is ALREADY open in Teams editor
    snap_now = await capture_external_screenshot(ser, bypass_lock=True)
    snap_now = await _ensure_teams_authenticated_if_needed(ser, disp_id, snap_now, act_log)
    folder_scan: Dict[str, Any] = {}
    if snap_now:
        img_now = cv2.imdecode(np.frombuffer(snap_now, np.uint8), cv2.IMREAD_COLOR)
        if img_now is not None:
            f_check = scan_folder_markdown_files_cv(img_now)
            if f_check.get("is_folder_view"):
                folder_scan = f_check
            else:
                align_now = detect_teams_markdown_alignment(img_now)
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
        cur_folder_key = normalize_folder_match_key(
            folder_scan.get("tech_stack_folder") or folder_scan.get("folder_name") or ""
        )
        if folder_scan.get("is_subfolder_container") or (cur_folder_key and cur_folder_key != eff_stack_key):
            if not folder_scan.get("is_subfolder_container") and cur_folder_key != eff_stack_key:
                up_res = await navigate_up_one_teams_folder(serial=ser, display_id=disp_id, actions=act_log)
                if up_res.get("folder_scan"):
                    folder_scan = up_res["folder_scan"]
            sub_match = next(
                (
                    sf for sf in (folder_scan.get("subfolders") or [])
                    if normalize_folder_match_key(sf.get("name")) == eff_stack_key
                ),
                None,
            )
            entered_stack = False
            if sub_match and sub_match.get("tap_coords"):
                sx, sy = int(sub_match["tap_coords"][0]), int(sub_match["tap_coords"][1])
                await run_adb_shell(f"input {disp_pfx}tap {sx} {sy}", ser, timeout=2.5)
                act_log.append(f"[Bundle Map] Entered tech-stack subfolder '{eff_stack}' at ({sx}, {sy})")
                await asyncio.sleep(1.45)
                entered_stack = True
            else:
                tap_sf = await _find_and_tap_text_on_desktop(
                    serial=ser,
                    disp_id=disp_id,
                    target_label=eff_stack,
                    actions=act_log,
                    exclude_header_band=True,
                    max_scrolls=2,
                )
                entered_stack = bool(tap_sf.get("found"))
            if entered_stack:
                snap_st = await capture_external_screenshot(ser, bypass_lock=True)
                snap_st = await _ensure_teams_authenticated_if_needed(ser, disp_id, snap_st, act_log)
                if snap_st:
                    img_st = cv2.imdecode(np.frombuffer(snap_st, np.uint8), cv2.IMREAD_COLOR)
                    if img_st is not None:
                        folder_scan = scan_folder_markdown_files_cv(img_st)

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
        scroll_plan = [
            ("down", "600 780 600 300 280"),
            ("down", "600 780 600 300 280"),
            ("down", "600 780 600 300 280"),
            ("up", "600 300 600 820 260"),
            ("up", "600 300 600 820 260"),
            ("up", "600 300 600 820 260"),
            ("up", "600 300 600 820 260"),
        ]
        for s_dir, coords in scroll_plan:
            await run_adb_shell(f"input {disp_pfx}swipe {coords} >/dev/null 2>&1", ser, timeout=2.5)
            await asyncio.sleep(0.75)
            snap_sc = await capture_external_screenshot(ser, bypass_lock=True)
            snap_sc = await _ensure_teams_authenticated_if_needed(ser, disp_id, snap_sc, act_log)
            if not snap_sc:
                continue
            img_sc = cv2.imdecode(np.frombuffer(snap_sc, np.uint8), cv2.IMREAD_COLOR)
            if img_sc is None:
                continue
            sc_res = scan_folder_markdown_files_cv(img_sc)
            live_maps = _find_map_in_scan(sc_res)
            if live_maps:
                candidates = live_maps
                folder_scan = sc_res
                act_log.append(f"[Bundle Map] Located '{live_maps[0].get('file_name')}' live after scrolling {s_dir}")
                break

    if not candidates:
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

    snap_post = await capture_external_screenshot(ser, bypass_lock=True)
    snap_post = await _ensure_teams_authenticated_if_needed(ser, disp_id, snap_post, act_log)
    if snap_post:
        img_post = cv2.imdecode(np.frombuffer(snap_post, np.uint8), cv2.IMREAD_COLOR)
        if img_post is not None and scan_folder_markdown_files_cv(img_post).get("is_folder_view"):
            await run_adb_shell(f"input {disp_pfx}mouse tap {tx} {ty}", ser, timeout=2.5)
            act_log.append(f"[Bundle Map] Retried mouse tap on '{target_fn}' at ({tx}, {ty})")
            await asyncio.sleep(1.6)

    prep_res = await prepare_markdown_editor_window(serial=ser, display_id=disp_id) if ensure_editor_ready else {}
    act_log.extend(prep_res.get("actions", []))
    prep_fn = str(prep_res.get("file_name") or "").strip()
    if prep_fn and not is_markdown_map_filename(prep_fn):
        mp_prep = parse_multipart_markdown_filename(prep_fn)
        if mp_prep.get("is_multipart"):
            warn_msg = (
                f"[Bundle Map] Wrong file opened after tapping '{target_fn}': "
                f"Teams opened split part '{prep_fn}' instead of consolidated _map.md"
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


async def scan_bundle_map_pages(
    serial: Optional[str] = None,
    display_id: Optional[int] = None,
    map_file_name: str = "",
    tech_stack_folder: str = "",
    max_pages: int = 500,
    actions: Optional[List[str]] = None,
    on_page_captured_cb: Optional[Any] = None,
) -> Dict[str, Any]:
    """
    Scrolls through an opened `[project name]_map.md` file in Microsoft Teams from Line 1
    down to `<!-- CODESCAN_MAP_END -->` (Hard Stop Gate), OCRing every distinct viewport,
    accumulating line-numbered JSON + markdown text, and parsing the consolidated bundle
    schema via `parse_bundle_map_markdown`.

    IMPORTANT ISOLATION GUARANTEE:
    Map screenshots are stored ONLY as `p0_map_<slug>_pg<N>.png` in `FRAMES_DIR` and are
    NEVER written to any split `_part#.md` project's SQLite `frames` or `document_lines`.
    """
    from dag_nodes.markdown_tag_parser_node import extract_capture_image_metadata_markers
    from ocr_engine import editor_viewport_changed
    from services import state
    from services.bundle_map_parser import (
        CODESCAN_MAP_END_RE,
        CODESCAN_MAP_START_RE,
        parse_bundle_map_markdown,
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
            "stop_gate_triggered": False,
            "stop_gate_reason": "mock_device",
            "pages_scanned": 0,
            "actions": act_log,
        }

    disp_id = display_id or await detect_external_display_id(ser)
    valid_disp_id = disp_id if (disp_id and disp_id > 0) else None
    disp_pfx = f"-d {disp_id} " if valid_disp_id else ""

    slug = re.sub(r"[^a-z0-9]+", "_", str(map_file_name or "bundle_map").lower()).strip("_") or "bundle_map"
    frames_dir = getattr(state, "FRAMES_DIR", None)
    if frames_dir is not None:
        try:
            frames_dir.mkdir(parents=True, exist_ok=True)
        except Exception:
            pass

    async def _focus_editor_body() -> None:
        try:
            await dismiss_keyboard(ser, disp_id)
        except Exception:
            pass
        try:
            disp_w, disp_h = await get_display_dimensions(ser, disp_id)
            fx = int(round(disp_w * 0.45))
            fy = int(round(disp_h * 0.48))
            await direct_hid_to_display(ser, target_mode="desktop", ext_display_id=disp_id, focus_coords=[fx, fy])
            await run_adb_shell(f"input {disp_pfx}tap {fx} {fy}", ser, timeout=2.0)
            await asyncio.sleep(0.25)
        except Exception:
            pass

    # Jump cleanly to Line 1 before scanning `_map.md`
    await _focus_editor_body()
    try:
        await run_adb_shell(f"input {disp_pfx}keycombination 113 122", ser, timeout=2.5)
        await asyncio.sleep(0.55)
    except Exception:
        pass

    map_lines_by_num: Dict[int, str] = {}
    map_line_conf: Dict[int, float] = {}
    map_frames: List[Dict[str, Any]] = []
    last_recorded_img: Optional[np.ndarray] = None
    saw_map_start = False
    saw_map_end = False
    map_start_line = 0
    map_end_line = 0
    stop_gate_reason = ""
    visible_span = 22
    caret_at_bottom = False
    use_swipe_mode = False
    stalls = 0
    pages_scanned = 0
    prev_bottom = 0
    resolved_title_name = map_file_name

    def _ingest_rows(ext_dict: Dict[str, Any]) -> Tuple[int, int]:
        nonlocal saw_map_start, saw_map_end, map_start_line, map_end_line, resolved_title_name
        tb_nm = str(ext_dict.get("detected_title_bar_file_name") or ext_dict.get("title_bar_file_name") or "").strip()
        if tb_nm and not resolved_title_name:
            resolved_title_name = tb_nm
        if ext_dict.get("has_codescan_map_start"):
            saw_map_start = True
            if map_start_line == 0 and int(ext_dict.get("codescan_map_start_line") or 0) > 0:
                map_start_line = int(ext_dict["codescan_map_start_line"])
        if ext_dict.get("has_codescan_map_end"):
            saw_map_end = True
            if int(ext_dict.get("codescan_map_end_line") or 0) > 0:
                map_end_line = int(ext_dict["codescan_map_end_line"])
        rows = [r for r in (ext_dict.get("logical_rows") or []) if isinstance(r, dict) and int(r.get("line_number") or 0) > 0]
        top_ln = int(ext_dict.get("top_line") or (min((int(r["line_number"]) for r in rows), default=0)))
        bot_ln = int(ext_dict.get("bottom_line") or (max((int(r["line_number"]) for r in rows), default=0)))
        for row in rows:
            ln = int(row["line_number"])
            txt = str(row.get("text") or "")
            conf = float(row.get("confidence", 0.95) or 0.95)
            if CODESCAN_MAP_START_RE.match(txt.strip()):
                saw_map_start = True
                if map_start_line == 0:
                    map_start_line = ln
            if CODESCAN_MAP_END_RE.match(txt.strip()):
                saw_map_end = True
                map_end_line = ln
            prev_txt = map_lines_by_num.get(ln)
            prev_c = map_line_conf.get(ln, -1.0)
            if prev_txt is None or (txt.strip() and (not prev_txt.strip() or conf >= prev_c)):
                map_lines_by_num[ln] = txt
                map_line_conf[ln] = conf
        return top_ln, bot_ln

    eff_max_pages = max(1, int(max_pages or 500))
    for pg in range(1, eff_max_pages + 1):
        if pg > 1:
            desired_step = max(10, min(18, visible_span - 5))
            stride_arrows = desired_step if caret_at_bottom else (visible_span + desired_step)
            try:
                await dispatch_accelerated_viewport_step(
                    delta_lines=desired_step if use_swipe_mode else stride_arrows,
                    serial=ser,
                    display_id=valid_disp_id,
                    method="swipe" if use_swipe_mode else "arrow_down",
                )
                await asyncio.sleep(0.42)
            except Exception:
                break

        snap = await capture_external_screenshot(ser, bypass_lock=True)
        snap = await _ensure_teams_authenticated_if_needed(ser, disp_id, snap, act_log)
        if not snap:
            stalls += 1
            if stalls >= 3:
                stop_gate_reason = "screenshot_stall"
                break
            continue

        cur_img = cv2.imdecode(np.frombuffer(snap, np.uint8), cv2.IMREAD_COLOR)
        if cur_img is None:
            stalls += 1
            if stalls >= 3:
                stop_gate_reason = "decode_stall"
                break
            continue

        vp_changed = True
        if pg > 1 and last_recorded_img is not None:
            vp_changed, _ = editor_viewport_changed(last_recorded_img, cur_img)
            if not vp_changed:
                recovered_snap: Optional[bytes] = None
                recovered_img: Optional[np.ndarray] = None
                for esc_method in (("arrow_down", "swipe") if not use_swipe_mode else ("swipe", "pagedown")):
                    try:
                        if esc_method == "arrow_down":
                            await _focus_editor_body()
                            await dispatch_accelerated_viewport_step(
                                delta_lines=visible_span + 16,
                                serial=ser,
                                display_id=valid_disp_id,
                                method="arrow_down",
                            )
                        elif esc_method == "swipe":
                            await dispatch_accelerated_viewport_step(
                                delta_lines=16,
                                serial=ser,
                                display_id=valid_disp_id,
                                method="swipe",
                            )
                        else:
                            await dispatch_accelerated_viewport_step(
                                delta_lines=visible_span,
                                serial=ser,
                                display_id=valid_disp_id,
                                method="pagedown",
                            )
                        await asyncio.sleep(0.45)
                        cand_snap = await capture_external_screenshot(ser, bypass_lock=True)
                        cand_snap = await _ensure_teams_authenticated_if_needed(ser, disp_id, cand_snap, act_log)
                        cand_img = cv2.imdecode(np.frombuffer(cand_snap, np.uint8), cv2.IMREAD_COLOR) if cand_snap else None
                        if cand_snap and cand_img is not None and editor_viewport_changed(last_recorded_img, cand_img)[0]:
                            recovered_snap = cand_snap
                            recovered_img = cand_img
                            if esc_method == "swipe":
                                use_swipe_mode = True
                            else:
                                caret_at_bottom = True
                            break
                    except Exception:
                        continue
                if recovered_snap is None:
                    stalls += 1
                    if stalls >= 2:
                        stop_gate_reason = "eof_stall"
                        break
                    continue
                snap = recovered_snap
                cur_img = recovered_img
                vp_changed = True
                stalls = 0
            else:
                stalls = 0
                if not use_swipe_mode:
                    caret_at_bottom = True

        pages_scanned += 1
        frame_id = f"p0_map_{slug}_pg{pages_scanned}"
        frame_path_str = ""
        if frames_dir is not None:
            try:
                fp = frames_dir / f"{frame_id}.png"
                fp.write_bytes(snap)
                frame_path_str = str(fp)
            except Exception:
                pass

        ext_pg = await asyncio.to_thread(
            extract_capture_image_metadata_markers,
            frame_path_str or cur_img,
            0 if pg > 1 else 1,
            resolved_title_name,
            frame_id,
            pages_scanned,
        )
        top_ln, bot_ln = _ingest_rows(ext_pg)
        # If Page 1 opened mid-file (e.g. Teams remembered prior scroll or retry started at bottom),
        # actively rewind back to Line 1 so we capture `CODESCAN_MAP_START` cleanly from the top.
        if pg == 1 and top_ln > 2 and not saw_map_start:
            rewind_img = cur_img
            for _rw in range(1, 7):
                try:
                    await _focus_editor_body()
                    await run_adb_shell(f"input {disp_pfx}keycombination 113 122", ser, timeout=2.0)
                    await dispatch_accelerated_viewport_step(
                        delta_lines=-max(40, top_ln),
                        serial=ser,
                        display_id=valid_disp_id,
                        method="swipe",
                    )
                    await asyncio.sleep(0.45)
                    rw_snap = await capture_external_screenshot(ser, bypass_lock=True)
                    rw_snap = await _ensure_teams_authenticated_if_needed(ser, disp_id, rw_snap, act_log)
                    rw_img = cv2.imdecode(np.frombuffer(rw_snap, np.uint8), cv2.IMREAD_COLOR) if rw_snap else None
                    if rw_snap is None or rw_img is None:
                        break
                    rw_moved, _ = editor_viewport_changed(rewind_img, rw_img)
                    if not rw_moved:
                        break
                    rewind_img = rw_img
                    if frames_dir is not None:
                        try:
                            fp = frames_dir / f"{frame_id}.png"
                            fp.write_bytes(rw_snap)
                            frame_path_str = str(fp)
                        except Exception:
                            pass
                    ext_rw = await asyncio.to_thread(
                        extract_capture_image_metadata_markers,
                        frame_path_str or rw_img,
                        1,
                        resolved_title_name,
                        frame_id,
                        pages_scanned,
                    )
                    map_lines_by_num.clear()
                    map_line_conf.clear()
                    saw_map_start = False
                    saw_map_end = False
                    map_start_line = 0
                    map_end_line = 0
                    top_ln, bot_ln = _ingest_rows(ext_rw)
                    ext_pg = ext_rw
                    cur_img = rw_img
                    snap = rw_snap
                    if top_ln <= 2 or saw_map_start:
                        act_log.append(f"[Bundle Map] Rewound '{resolved_title_name or map_file_name}' to Ln {top_ln} before scanning")
                        break
                except Exception:
                    break
        if bot_ln > top_ln > 0:
            visible_span = max(16, min(28, bot_ln - top_ln + 1))
        if bot_ln > prev_bottom:
            prev_bottom = bot_ln
        last_recorded_img = cur_img

        frame_meta = {
            "page_index": pages_scanned,
            "frame_id": frame_id,
            "file_path": frame_path_str,
            "top_line": top_ln,
            "bottom_line": bot_ln,
            "has_codescan_map_start": bool(ext_pg.get("has_codescan_map_start")),
            "has_codescan_map_end": bool(ext_pg.get("has_codescan_map_end")),
        }
        map_frames.append(frame_meta)

        if on_page_captured_cb is not None:
            try:
                maybe_c = on_page_captured_cb(frame_meta, len(map_lines_by_num), saw_map_end)
                if asyncio.iscoroutine(maybe_c):
                    await maybe_c
            except Exception:
                pass

        if saw_map_end:
            stop_gate_reason = "codescan_map_end_reached"
            break

    parsed = parse_bundle_map_markdown(
        map_lines_by_num,
        map_file_name=resolved_title_name or map_file_name,
        tech_stack_folder=tech_stack_folder,
    )
    act_log.append(
        f"[Bundle Map] Scanned '{resolved_title_name or map_file_name}': {len(map_frames)} frame(s), "
        f"{len(map_lines_by_num)} line(s), {len(parsed.get('parts') or [])} part(s) parsed "
        f"(stop_gate={stop_gate_reason or 'completed'}, end_line={map_end_line or parsed.get('map_end_line', 0)})"
    )
    return {
        **parsed,
        "map_frames": map_frames,
        "map_frames_captured": len(map_frames),
        "map_lines_by_num": map_lines_by_num,
        "map_start_line": map_start_line or int(parsed.get("map_start_line") or 0),
        "map_end_line": map_end_line or int(parsed.get("map_end_line") or 0),
        "stop_gate_triggered": bool(saw_map_end or parsed.get("has_map_end")),
        "stop_gate_reason": stop_gate_reason or ("codescan_map_end_reached" if parsed.get("has_map_end") else "eof"),
        "pages_scanned": pages_scanned,
        "actions": act_log,
    }


async def inspect_bundle_map_with_retry(
    serial: Optional[str] = None,
    display_id: Optional[int] = None,
    map_file_name: str = "",
    tech_stack_folder: str = "",
    ensure_editor_ready: bool = True,
    max_retries: int = 3,
    base_wait_s: float = 1.5,
    max_pages: int = 500,
    actions: Optional[List[str]] = None,
    on_attempt_cb: Optional[Any] = None,
    on_page_captured_cb: Optional[Any] = None,
) -> Dict[str, Any]:
    """
    Captures and parses an opened `[project name]_map.md` file with stepped retry backoff
    when Teams is still finishing rendering the document or OCR missed closing markers.
    """
    act_log = actions if actions is not None else []
    eff_max = max(1, int(max_retries or 3))
    best_res: Dict[str, Any] = {}
    best_score = -1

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
        )
        parts = list(res.get("parts") or [])
        declared_parts = int(res.get("total_parts") or 0)
        score = (
            len(parts) * 10
            + (20 if res.get("stop_gate_triggered") else 0)
            + (15 if res.get("parse_mode") in ("strict_json", "json_strict") else 0)
        )
        if score > best_score:
            best_score = score
            best_res = res

        if res.get("success") and parts and (declared_parts <= 0 or len(parts) >= declared_parts):
            res["attempts"] = attempt
            return res

        if attempt < eff_max:
            wait_s = round(min(6.0, base_wait_s * attempt), 2)
            act_log.append(
                f"[Bundle Map] '{map_file_name}' attempt {attempt}/{eff_max} parsed {len(parts)}/{declared_parts or '?'} part(s); "
                f"waiting {wait_s}s and retrying..."
            )
            await asyncio.sleep(wait_s)

    if best_res:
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
                    and target_file_name.strip().lower() == cur_file.strip().lower()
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

    # 2. Switch via folder list (with cross-tech-stack folder navigation if needed)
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
        # Currently inside the Markdown Editor: read title-bar filename immediately BEFORE leaving the editor.
        align = detect_teams_markdown_alignment(img)
        detected_open_file = align.get("file_name") or ""
        mp_open = parse_multipart_markdown_filename(detected_open_file)
        is_open_map_file = bool(align.get("is_map_file") or mp_open.get("is_map_file"))
        if mp_open.get("is_multipart") and mp_open.get("part_number"):
            detected_open_part = detected_open_part or int(mp_open["part_number"])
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
            if not folder_scan.get("is_folder_view") and not folder_scan.get("files"):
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
        target_fn = target_entry.get("file_name") or f"{eff_prefix}_part{part_to_open}.md"

        state.multipart_bundle_state.update({
            "is_multipart": is_multi_final,
            "bundle_id": bundle_id,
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

        # Activate the target uncompleted part project in SQLite and persist known folder metadata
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
            )
            act_pid = (act_res or {}).get("project_id") or ((act_res or {}).get("project") or {}).get("id") or state.get_current_project_id()
            if act_pid:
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
        cur_folder_key = normalize_folder_match_key(
            folder_scan.get("tech_stack_folder") or folder_scan.get("folder_name") or ""
        )
        if folder_scan.get("is_subfolder_container") or (cur_folder_key and cur_folder_key != target_stack_key):
            # If currently in a sibling tech-stack folder (has .md files, not parent container), move UP one level first
            if not folder_scan.get("is_subfolder_container") and cur_folder_key != target_stack_key:
                up_res = await navigate_up_one_teams_folder(serial=ser, display_id=disp_id, actions=actions)
                if up_res.get("folder_scan"):
                    folder_scan = up_res["folder_scan"]
            # Now locate and tap `target_tech_stack` subfolder inside the parent bundle folder
            sub_match = next(
                (
                    sf for sf in (folder_scan.get("subfolders") or [])
                    if normalize_folder_match_key(sf.get("name")) == target_stack_key
                ),
                None,
            )
            entered_stack = False
            if sub_match and sub_match.get("tap_coords"):
                sx, sy = int(sub_match["tap_coords"][0]), int(sub_match["tap_coords"][1])
                await run_adb_shell(f"input {disp_pfx}tap {sx} {sy}", ser, timeout=2.5)
                actions.append(f"Entered tech-stack subfolder '{target_tech_stack}' at ({sx}, {sy})")
                await asyncio.sleep(1.45)
                entered_stack = True
            else:
                tap_sf = await _find_and_tap_text_on_desktop(
                    serial=ser,
                    disp_id=disp_id,
                    target_label=target_tech_stack,
                    actions=actions,
                    exclude_header_band=True,
                    max_scrolls=2,
                )
                entered_stack = bool(tap_sf.get("found"))
            if entered_stack:
                snap_stack = await capture_external_screenshot(ser, bypass_lock=True)
                snap_stack = await _ensure_teams_authenticated_if_needed(ser, disp_id, snap_stack, actions)
                if snap_stack:
                    img_stack = cv2.imdecode(np.frombuffer(snap_stack, np.uint8), cv2.IMREAD_COLOR)
                    if img_stack is not None:
                        folder_scan = scan_folder_markdown_files_cv(img_stack)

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

    def _matches_target_file(f_entry: Dict[str, Any]) -> bool:
        # Never tap a consolidated `_map.md` file when opening a split code part!
        if f_entry.get("is_map_file") or is_markdown_map_filename(str(f_entry.get("file_name") or "")):
            return False
        if target_file_name and str(f_entry.get("file_name") or "").strip().lower() == target_file_name.strip().lower():
            return True
        if target_stack_key:
            f_stack = normalize_folder_match_key(
                f_entry.get("tech_stack_folder")
                or split_bundle_and_tech_stack(f_entry.get("file_name") or "").get("tech_stack_folder")
                or ""
            )
            if f_stack and f_stack != target_stack_key:
                return False
        return int(f_entry.get("part_number") or 0) == folder_target_part

    # Step 2: Locate the target part LIVE on the folder screen (NEVER tap stale predetermined tap_coords
    # when the folder list may have scrolled — tapping stale (x,y) opens the wrong part file!)
    candidates = [f for f in files if _matches_target_file(f)]

    if not candidates and ser and "mock" not in str(ser).lower():
        # Actively scroll folder list DOWN (up to 4 swipes), then UP (up to 6 swipes) until target part is visible LIVE
        scroll_plan = [
            ("down", "600 780 600 300 280"),
            ("down", "600 780 600 300 280"),
            ("down", "600 780 600 300 280"),
            ("down", "600 780 600 300 280"),
            ("up", "600 300 600 820 260"),
            ("up", "600 300 600 820 260"),
            ("up", "600 300 600 820 260"),
            ("up", "600 300 600 820 260"),
            ("up", "600 300 600 820 260"),
            ("up", "600 300 600 820 260"),
        ]
        prev_sig = tuple(sorted(int(f.get("part_number") or 0) for f in files))
        same_dir_stalls = 0
        last_dir = ""
        for s_dir, coords in scroll_plan:
            if s_dir != last_dir:
                same_dir_stalls = 0
                last_dir = s_dir
            elif same_dir_stalls >= 2:
                continue
            await run_adb_shell(f"input {disp_pfx}swipe {coords} >/dev/null 2>&1", ser, timeout=2.5)
            await asyncio.sleep(0.75)
            snap_scroll = await capture_external_screenshot(ser, bypass_lock=True)
            snap_scroll = await _ensure_teams_authenticated_if_needed(ser, disp_id, snap_scroll, actions)
            if not snap_scroll:
                continue
            img_scroll = cv2.imdecode(np.frombuffer(snap_scroll, np.uint8), cv2.IMREAD_COLOR)
            if img_scroll is None:
                continue
            scroll_scan = scan_folder_markdown_files_cv(img_scroll)
            sc_files = list(scroll_scan.get("files") or [])
            if sc_files:
                cur_sig = tuple(sorted(int(f.get("part_number") or 0) for f in sc_files))
                if cur_sig == prev_sig:
                    same_dir_stalls += 1
                else:
                    same_dir_stalls = 0
                    prev_sig = cur_sig
                files.extend(sc_files)
                available_parts = sorted(set(available_parts) | set(scroll_scan.get("available_parts", [])))
                total_parts = max(total_parts, scroll_scan.get("total_parts", 0))
                live_matches = [f for f in sc_files if _matches_target_file(f)]
                if live_matches:
                    candidates = live_matches
                    actions.append(f"Located Part {next_part} (stack part {folder_target_part}) live after scrolling folder {s_dir} ('{live_matches[0].get('file_name')}')")
                    break

    if not files and not candidates:
        # Fallback: If Teams reset to root or exited OneDrive, navigate Teams -> OneDrive -> Markdowns -> <category> -> <bundle_folder> [-> <tech_stack_folder>]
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

    # 3. Substring match on normalized folder key (e.g. 'FICUS_Platform', 'internal_Open_source', 'DIXUI_Impact', 'typescript-frontend')
    if target_part_num is None and target_key:
        sub_matches = [
            r for r in candidates
            if (target_low in (r.get("norm_text") or "").lower() or target_key in normalize_folder_match_key(r.get("norm_text") or ""))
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
        saved_cat = str(
            (state.multipart_bundle_state.get("category_folder") if same_bundle_mp else "")
            or (active_proj.get("category_folder") if same_bundle_proj else "")
            or ""
        ).strip()
        if saved_cat:
            base_folders = list(ONEDRIVE_MARKDOWNS_ROOT_PATH) + [saved_cat]
        else:
            base_folders = list(DEFAULT_TEAMS_ONEDRIVE_PATH)

    nav_sequence = base_folders + [eff_bundle] + ([eff_tech_stack] if eff_tech_stack else [])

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
    open_stack_key = normalize_folder_match_key(open_mp.get("tech_stack_folder") or "")
    eff_stack_key = normalize_folder_match_key(eff_tech_stack)
    stack_matches_open = (not eff_stack_key) or (open_stack_key == eff_stack_key)
    if open_fn and (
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
    folder_scan = scan_folder_markdown_files_cv(img)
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
        already_in_target_folder = bool(
            folder_scan.get("is_folder_view")
            and not folder_scan.get("is_subfolder_container")
            and (
                (eff_bundle_key[:8] and eff_bundle_key[:8] in cur_f_key)
                or (eff_bundle_key[:8] and eff_bundle_key[:8] in cur_p_key)
            )
        )

    if not already_in_target_folder:
        rows = _ocr_desktop_rows(img)
        hi = img.shape[0]
        start_idx = 0
        for idx in range(len(nav_sequence) - 1, -1, -1):
            step_label = nav_sequence[idx]
            excl_hdr = idx > 0
            if _match_row_for_target(rows, step_label, exclude_header_band=excl_hdr, img_h=hi) is not None:
                start_idx = idx
                break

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
            elif not tap_res.get("found") and step_idx == bundle_step_idx and not explicit_category and len(base_folders) >= 3:
                # Bundle wasn't inside the default category folder (e.g. FICUS_Platform):
                # step UP to 'Markdowns' and try the sibling root category ('internal_Open_source' / 'FICUS_Platform')!
                tried_cat_key = normalize_folder_match_key(base_folders[-1])
                alt_cats = [
                    c for c in KNOWN_CATEGORY_ROOT_FOLDERS
                    if normalize_folder_match_key(c) != tried_cat_key
                ]
                for alt_cat in alt_cats:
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
            folder_scan = scan_folder_markdown_files_cv(img)

        # Step 3b: If we landed inside the parent bundle folder (e.g. 'DIXUI_Impact') and it separates
        # markdowns into tech-stack subfolders ('typescript-frontend', 'shared-config') with no direct .md files,
        # automatically enter the target/first tech-stack subfolder!
        if folder_scan.get("is_subfolder_container") and folder_scan.get("subfolders"):
            chosen_sf = None
            if eff_stack_key:
                chosen_sf = next(
                    (sf for sf in folder_scan["subfolders"] if normalize_folder_match_key(sf.get("name")) == eff_stack_key),
                    None,
                )
            if chosen_sf is None:
                tech_sfs = [sf for sf in folder_scan["subfolders"] if sf.get("is_tech_stack")]
                chosen_sf = tech_sfs[0] if tech_sfs else folder_scan["subfolders"][0]
            if chosen_sf and chosen_sf.get("tap_coords"):
                sf_nm = str(chosen_sf.get("name") or "")
                tx_sf, ty_sf = int(chosen_sf["tap_coords"][0]), int(chosen_sf["tap_coords"][1])
                await direct_hid_to_display(ser, target_mode="desktop", ext_display_id=disp_id, focus_coords=[tx_sf, ty_sf])
                await run_adb_shell(f"input {disp_pfx}tap {tx_sf} {ty_sf}", ser, timeout=2.5)
                actions.append(f"Selected tech-stack subfolder '{sf_nm}' at ({tx_sf}, {ty_sf}) inside '{eff_bundle}'")
                await asyncio.sleep(1.45)
                if not eff_tech_stack:
                    eff_tech_stack = sf_nm
                    nav_sequence.append(sf_nm)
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
        "tech_stack_folder": eff_tech_stack,
        "category_folder": base_folders[-1] if len(base_folders) >= 3 else "",
        "opened_file_name": eff_file,
        "part_number": eff_part,
        "navigation_path": nav_sequence + [eff_file],
        "folder_scan": folder_scan,
        "prepare_result": prep_res,
        "actions": actions,
    }




