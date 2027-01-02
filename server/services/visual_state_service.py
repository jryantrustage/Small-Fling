"""
Visual state inspection and pre-navigation safety service.
Ensures no rogue HID keystrokes are sent if the viewport has navigated away
from the active markdown viewer to a file list, directory, or blank pane.
"""

import asyncio
import base64
import hashlib
import json
import re
import threading
import time
import cv2
import numpy as np
import requests
from typing import Dict, Any, Optional, Tuple, Union
import config
from services.adb_service import (
    run_adb_shell, get_active_adb_serial, detect_external_display_id,
    capture_external_screenshot, auto_fix_viewport, is_ime_visible, dismiss_keyboard
)
from ocr_engine import fast_detect_gutter_bounds

OLLAMA_API = "http://localhost:11434/api/generate"
OLLAMA_GENERATE_API = OLLAMA_API

_VQA_CACHE_LOCK = threading.Lock()
_VQA_VIEWPORT_CACHE: Dict[str, Tuple[float, Dict[str, Any]]] = {}
_VQA_VIEWPORT_CACHE_TTL_S = 30.0
_OLLAMA_BACKOFF_UNTIL = 0.0
_MARKDOWN_VIEW_PROMPT = (
    "Look at this screen capture. Is the markdown document viewer currently open "
    "and visible, or has it navigated away to a list, blank pane, or directory?\n"
    'Answer with a single JSON object: {"markdown_open": true|false}'
)


def _parse_vlm_json(raw: str) -> Dict[str, Any]:
    """Parses a JSON object from a VLM text response, falling back to regex extraction."""
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {}
    except Exception:
        m = re.search(r"\{.*\}", raw, re.DOTALL)
        if m:
            try:
                parsed = json.loads(m.group(0))
                return parsed if isinstance(parsed, dict) else {}
            except Exception:
                pass
    return {}


def _visual_frame_fingerprint(image_bytes: bytes) -> str:
    """Fast perceptual hash (~0.5ms) of a 32x18 quantized grayscale thumbnail so unchanged frames skip VLM calls."""
    try:
        arr = np.frombuffer(image_bytes, dtype=np.uint8)
        img = cv2.imdecode(arr, cv2.IMREAD_GRAYSCALE)
        if img is not None and img.size > 0:
            small = cv2.resize(img, (32, 18), interpolation=cv2.INTER_AREA)
            quant = (small // 16).astype(np.uint8)
            return hashlib.blake2b(quant.tobytes(), digest_size=12).hexdigest()
    except Exception:
        pass
    return hashlib.blake2b(image_bytes[:8192], digest_size=12).hexdigest()


def query_visual_model(
    image_bytes: Union[bytes, str],
    prompt: str,
    model: Optional[str] = None,
    max_tokens: int = 50,
    format_type: Optional[str] = "json",
    timeout_s: float = 6.0,
) -> str:
    """Dispatches a fast, downscaled, low-token visual question to local Ollama (always call off-loop!)."""
    global _OLLAMA_BACKOFF_UNTIL
    if time.monotonic() < _OLLAMA_BACKOFF_UNTIL:
        return ""
    model_name = model or config.OLLAMA_VISION_MODEL or "minicpm-v"
    raw_b64 = image_bytes if isinstance(image_bytes, str) else base64.b64encode(image_bytes).decode("utf-8")
    base64_frame = optimize_frame_for_vlm(raw_b64, max_dim=768)
    payload = {
        "model": model_name,
        "prompt": prompt,
        "images": [base64_frame],
        "format": "json" if format_type == "json" else format_type,
        "stream": False,
        "options": {
            "temperature": 0.0,
            "num_predict": max_tokens
        }
    }
    if not format_type:
        payload.pop("format", None)

    try:
        resp = requests.post(OLLAMA_GENERATE_API, json=payload, timeout=timeout_s)
        if resp.status_code >= 500:
            _OLLAMA_BACKOFF_UNTIL = time.monotonic() + 180.0
            print(f"[VisualModel] HTTP {resp.status_code} on {model_name} — backing off 180s")
            return ""
        res = resp.json()
        return res.get("response", "").strip()
    except Exception as e:
        # Avoid hammering an unresponsive/offline/500-failing Ollama daemon every few seconds
        _OLLAMA_BACKOFF_UNTIL = time.monotonic() + 180.0
        print(f"[VisualModel] Query error on {model_name} (backing off 180s): {e}")
        return ""


def optimize_frame_for_vlm(base64_frame: str, max_dim: int = 768) -> str:
    """Downscales full HD screenshot to lightweight JPEG thumbnail for fast VLM inference."""
    try:
        import io
        from PIL import Image
        raw_bytes = base64.b64decode(base64_frame)
        img = Image.open(io.BytesIO(raw_bytes))
        if img.width > max_dim or img.height > max_dim:
            img.thumbnail((max_dim, max_dim))
            img = img.convert("RGB")
            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=80)
            return base64.b64encode(buf.getvalue()).decode("utf-8")
    except Exception:
        pass
    return base64_frame


def is_markdown_view_active(base64_frame: str, model: Optional[str] = None) -> bool:
    """
    Lightweight visual check to verify if the viewport is currently displaying
    the markdown editor/viewer before issuing scroll keystrokes.
    """
    model_name = model or config.OLLAMA_VISION_MODEL or "minicpm-v:latest"
    raw_resp = query_visual_model(
        base64_frame,
        _MARKDOWN_VIEW_PROMPT,
        model=model_name,
        max_tokens=50,
        format_type="json",
        timeout_s=20.0,
    )
    if not raw_resp:
        return False
    data = _parse_vlm_json(raw_resp)
    if data:
        return bool(data.get("markdown_open", data.get("is_viewer_active", False)))
    # PaliGemma direct token response fallback (e.g. "yes", "true")
    lowered = raw_resp.lower()
    if "false" in lowered or "no" in lowered:
        return False
    return any(w in lowered for w in ("true", "yes", "open", "viewer"))


def classify_editor_viewport(image_bytes: bytes, model: Optional[str] = None) -> Dict[str, Any]:
    """
    Evaluates whether the viewport contains the active markdown viewer/document reader
    or has navigated away to a desktop wallpaper, folder browser, or blank pane.
    Caches unchanged frames for 30s so background alignment polling does not stall Ollama.
    """
    fp = _visual_frame_fingerprint(image_bytes)
    now_m = time.monotonic()
    with _VQA_CACHE_LOCK:
        hit = _VQA_VIEWPORT_CACHE.get(fp)
        if hit and (now_m - hit[0] < _VQA_VIEWPORT_CACHE_TTL_S):
            return dict(hit[1])

    raw = query_visual_model(image_bytes, _MARKDOWN_VIEW_PROMPT, model=model, max_tokens=50, format_type="json", timeout_s=6.0)
    parsed = _parse_vlm_json(raw)

    is_viewer = parsed.get("markdown_open", parsed.get("is_viewer_active"))
    state_label = parsed.get("viewport_state", "unknown")

    if is_viewer is None:
        # Fallback keyword matching if JSON parse failed
        raw_lower = raw.lower()
        is_viewer = any(k in raw_lower for k in ["viewer", "document", "editor", "true"])
        if is_viewer:
            state_label = "viewer"
        elif any(k in raw_lower for k in ["file_browser", "directory", "list"]):
            state_label = "directory"
        elif any(k in raw_lower for k in ["blank", "desktop", "wallpaper"]):
            state_label = "blank"
        else:
            state_label = "unknown"

    result = {
        "status": "success" if raw else "timeout",
        "state": state_label,
        "is_viewer_active": bool(is_viewer),
        "raw_response": raw,
        "parsed": parsed
    }
    with _VQA_CACHE_LOCK:
        _VQA_VIEWPORT_CACHE[fp] = (now_m, dict(result))
        if len(_VQA_VIEWPORT_CACHE) > 32:
            oldest_k = min(_VQA_VIEWPORT_CACHE.keys(), key=lambda k: _VQA_VIEWPORT_CACHE[k][0])
            _VQA_VIEWPORT_CACHE.pop(oldest_k, None)
    return result


async def verify_viewport_before_keystroke(serial: Optional[str] = None, image_bytes: Optional[bytes] = None) -> Tuple[bool, str, Dict[str, Any]]:
    """
    Lightweight visual check invoked before issuing scroll keystrokes (e.g. down arrows).
    Prevents rogue HID events from derailing the run if the viewport navigated away.
    Returns: (is_safe_to_scroll, reason, details)
    """
    ser = await get_active_adb_serial(serial)
    if not ser:
        return False, "No active device connected via ADB", {"connected": False}

    if ser and "mock" in str(ser).lower():
        return True, "Mock device verified", {"tier": "mock"}

    snap = image_bytes or await capture_external_screenshot(ser, max_cache_age_s=0.25, bypass_lock=True)
    if not snap:
        return False, "Unable to capture external display screenshot for pre-scroll visual check", {"captured": False}

    # 1. Tier 1 (Ultra-fast CV gutter check, offloaded off event loop): If line numbers are present in left gutter, it is 100% in editor
    def _decode_and_gutter(raw_b: bytes):
        nparr = np.frombuffer(raw_b, np.uint8)
        im = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        if im is None:
            return (0, 0)
        return fast_detect_gutter_bounds(im, dpi_factor=1.0)

    t_top, t_bot = await asyncio.to_thread(_decode_and_gutter, snap)
    if t_top > 0 or t_bot > 0:
        return True, f"Markdown editor verified via gutter bounds (Ln {t_top} -> {t_bot})", {"tier": "fast_cv", "top": t_top, "bottom": t_bot}

    # 2. Check if soft keyboard is currently covering the view
    ime_visible = await is_ime_visible(ser)
    if ime_visible:
        disp_id = await detect_external_display_id(ser)
        await auto_fix_viewport(ser, disp_id)
        # Re-check after auto-fix
        if await is_ime_visible(ser):
            return False, "Soft keyboard is active on screen; keystrokes prevented to avoid text disruption", {"keyboard_open": True}

    # 3. Tier 2 (Visual Model VQA via Ollama, offloaded off event loop): Verify if screen is in viewer or directory
    vqa_res = await asyncio.to_thread(classify_editor_viewport, snap)
    if vqa_res.get("is_viewer_active"):
        return True, "Markdown editor verified via visual model inspection", {"tier": "vqa", "vqa_res": vqa_res}

    state = vqa_res.get("state", "unknown")
    if state in ("directory", "list"):
        return False, "Viewport has navigated away to a file list/directory; scroll keystrokes suppressed", {"tier": "vqa", "state": state, "vqa_res": vqa_res}
    elif state == "blank":
        return False, "Viewport displays blank pane or inactive window; scroll keystrokes suppressed", {"tier": "vqa", "state": state, "vqa_res": vqa_res}

    # If VQA was ambiguous or timed out, allow if Teams activity is confirmed active in window manager
    win_chk = await run_adb_shell("dumpsys window | grep -E 'mFocusedApp.*FilePreviewActivity'", ser, timeout=1.5)
    if "FilePreviewActivity" in (win_chk.get("stdout") or ""):
        return True, "Teams FilePreviewActivity verified focused in window manager", {"tier": "window_manager"}

    return False, f"Viewport check failed (state: {state}); keystrokes suppressed to prevent rogue HID actions", {"tier": "vqa", "state": state}


async def assert_markdown_open(serial: Optional[str] = None, image_bytes: Optional[bytes] = None) -> Tuple[bool, str, Dict[str, Any]]:
    """
    Pre-Scroll Assertion:
    Evaluates whether the markdown document viewer is currently open and visible
    before dispatching an arrow-down or page-down keystroke.
    """
    return await verify_viewport_before_keystroke(serial, image_bytes)


async def run_editor_recovery_node(
    serial: Optional[str] = None,
    display_id: Optional[int] = None,
    file_target_coords: Optional[Tuple[int, int]] = None
) -> Dict[str, Any]:
    """
    Recovery node diverted to when pre-scroll assertion fails (markdown_open == False).
    Suppresses virtual keyboard and brings Teams task to front.
    NEVER taps or selects files in directories to avoid navigating out of user's active file.
    """
    ser = await get_active_adb_serial(serial)
    if not ser:
        return {"success": False, "markdown_open": False, "reason": "No ADB device connected"}

    if ser and "mock" in str(ser).lower():
        return {"success": True, "markdown_open": True, "reason": "Mock device verified"}

    raw_disp = display_id if (display_id is not None and display_id > 0) else await detect_external_display_id(ser)
    disp_id = raw_disp if (isinstance(raw_disp, int) and 0 < raw_disp <= 255) else None
    actions = []

    # 1. Soft keyboard suppression if open
    await dismiss_keyboard(ser, disp_id)
    actions.append("Suppressed on-screen keyboard policy")

    # 2. Bring Markdown Viewer (FilePreviewActivity) or Teams task to front on external display
    try:
        res_act = await run_adb_shell("dumpsys activity activities | grep -E 'ActivityRecord\\{.*FilePreviewActivity.*t[0-9]+'", ser, timeout=2.5)
        out_act = res_act.get("stdout", "") if res_act.get("status") == "ok" else ""
        m_md = re.search(r'FilePreviewActivity\s+t(\d+)', out_act)
        if m_md:
            task_id = m_md.group(1)
            await run_adb_shell(f"cmd activity task to-front {task_id}", ser)
            actions.append(f"Brought Markdown Viewer task #{task_id} to front")
        else:
            res_tasks = await run_adb_shell("dumpsys activity tasks | grep -E 'Task\\{.*com\\.microsoft\\.teams'", ser, timeout=2.5)
            out_tasks = res_tasks.get("stdout", "") if res_tasks.get("status") == "ok" else ""
            if out_tasks:
                m_t = re.search(r'#(\d+)\s+type=', out_tasks)
                if m_t:
                    task_id = m_t.group(1)
                    await run_adb_shell(f"cmd activity task to-front {task_id}", ser)
                    actions.append(f"Brought Teams task #{task_id} to front")
    except Exception:
        pass

    await asyncio.sleep(0.3)

    # 3. Re-check pre-scroll assertion
    is_safe, reason, details = await assert_markdown_open(ser)

    return {
        "success": is_safe,
        "markdown_open": is_safe,
        "reason": reason,
        "actions_taken": actions,
        "details": details
    }


async def recover_viewport(file_target_coords: Tuple[int, int] = (120, 340), serial: Optional[str] = None, display_id: Optional[int] = None) -> bool:
    """Convenience helper to refocus and reopen the markdown viewer using target coordinates."""
    res = await run_editor_recovery_node(serial=serial, display_id=display_id, file_target_coords=file_target_coords)
    return bool(res.get("success", False))
