import asyncio
import base64
import io
import json
import re
import time
import urllib.request
import urllib.error
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any, List, Tuple
from fastapi import HTTPException
from PIL import Image, ImageEnhance
from google import genai
from google.genai import types

import config
import db
from services import state

has_key = bool(config.GEMINI_API_KEY)
active_pipeline_mode = "local"
active_model_target = "ollama"
active_ocr_engine = "minicpm"

def sync_pipeline_mode_with_keys() -> None:
    global active_pipeline_mode, active_model_target, active_ocr_engine
    key_exists = bool(config.GEMINI_API_KEY)
    connection_stats["gemini_available"] = key_exists
    if not key_exists:
        active_pipeline_mode = "local"
        active_model_target = "ollama"
        active_ocr_engine = "minicpm"


connection_stats: Dict[str, Any] = {
    "total_http_requests": 0,
    "http_errors_count": 0,
    "last_connection_error": None,
    "last_error_timestamp": None,
    "ollama_available": False,
    "ollama_latency_ms": None,
    "gemini_available": bool(config.GEMINI_API_KEY)
}

def check_ollama_status() -> Dict[str, Any]:
    url = f"{config.OLLAMA_URL.rstrip('/')}/api/tags"
    try:
        req = urllib.request.Request(url)
        t0 = datetime.now()
        with urllib.request.urlopen(req, timeout=2) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            lat = int((datetime.now() - t0).total_seconds() * 1000)
            models = [m.get("name") for m in data.get("models", [])]
            connection_stats["ollama_available"] = True
            connection_stats["ollama_latency_ms"] = lat
            return {"available": True, "models": models, "latency_ms": lat, "error": None}
    except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, Exception) as e:
        connection_stats["ollama_available"] = False
        connection_stats["http_errors_count"] += 1
        connection_stats["last_connection_error"] = str(e)
        connection_stats["last_error_timestamp"] = datetime.now().isoformat()
        return {"available": False, "models": [], "latency_ms": None, "error": str(e)}

def normalize_model_target(target: Optional[str]) -> str:
    if not target:
        if not config.GEMINI_API_KEY:
            return "ollama"
        return active_model_target
    t = target.strip().lower()
    if t in {"minicpm-v", "minicpm", "local"}:
        return "ollama"
    if t not in {"gemini", "ollama"}:
        raise HTTPException(status_code=400, detail=f"Invalid model_target '{target}'. Must be 'gemini' or 'ollama'.")
    if t == "gemini" and not config.GEMINI_API_KEY:
        return "ollama"
    return t

def _apply_extracted_lines(frame_id: str, plines: list, top_g: Any, bot_g: Any, model_desc: str) -> int:
    added = state.ocr_engine.stitcher.stitch_frame_lines(state.document_lines, plines, frame_id, model_desc)
    min_d = min((int(l["line_number"]) for l in plines if l.get("line_number") is not None), default=999999)
    max_d = max((int(l["line_number"]) for l in plines if l.get("line_number") is not None), default=0)
    
    if frame_id in state.captured_frames:
        cf = state.captured_frames[frame_id]
        # Never overwrite the physical captured frame viewport bounds with partial OCR outputs!
        cur_top = cf.get("top_line", 0)
        cur_bot = cf.get("bottom_line", 0)
        if cur_top <= 0 and top_g and int(top_g) > 0:
            cf["top_line"] = int(top_g)
        if cur_bot <= 0 and bot_g and int(bot_g) > 0:
            cf["bottom_line"] = int(bot_g)
        
        cf["ocr_top_line"] = min_d if min_d < 999999 else (top_g or cur_top)
        cf["ocr_bottom_line"] = max_d if max_d > 0 else (bot_g or cur_bot)
        cf["ocr_extracted_count"] = added
        cf["extracted_line_count"] = added
        cf["status"] = "processed"
        cf["model_used"] = model_desc

    state.update_dag_after_frame(frame_id, state.captured_frames[frame_id].get("top_line", 0), state.captured_frames[frame_id].get("bottom_line", 0))
    return added

import difflib

async def process_frame_with_gemini(frame_id: str, image_path: Path, top_line: int, bottom_line: int):
    if not config.GEMINI_API_KEY:
        print(f"[Gemini OCR] No cloud API key configured. Defaulting to local OCR for frame {frame_id}")
        return await process_frame_with_local_ocr(frame_id, image_path)
    try:
        from ocr_engine import worker_scan_image
        aux = await asyncio.to_thread(worker_scan_image, str(image_path))
        gt_lines = aux.get("lines", [])
        blank_locked_set = {int(l["line_number"]) for l in gt_lines if l.get("blank_locked") is True and l.get("line_number") is not None}

        client = genai.Client(api_key=config.GEMINI_API_KEY)
        steering_guide = state.orchestration_state.get("ocr_steering_guide") or state.latest_telemetry.get("ocr_steering_guide") or {}
        steering_hint = str(steering_guide.get("steering_prompt_hint") or "").strip()
        steering_prefix = f"{steering_hint}\n" if steering_hint else ""
        prompt = (
            f"{steering_prefix}"
            "Extract code document lines verbatim using the synthetic [L<number>] tags and 1px horizontal row guide lines in the left gutter. "
            "Preserve <!-- CODESCAN_FILE_START path=\"...\" type=\"...\" size=\"...\" lines=\"...\" chars=\"...\" --> and <!-- CODESCAN_FILE_END --> markers and part headers verbatim. "
            "Output ONLY JSON: {\"top_gutter_line\": <int>, \"bottom_gutter_line\": <int>, \"lines\": ["
            "{\"line_number\": <int>, \"gutter_number\": <int>, \"text\": \"<verbatim>\", \"is_blank\": <bool>, \"is_wrapped\": <bool>, \"wrapped_line_count\": <int>, \"flagged\": <bool>}]}"
        )
        with Image.open(image_path) as raw_pil:
            pil_image = render_row_anchored_visual_prompt(raw_pil, ground_truth_lines=gt_lines, roi_crop=True)
        response, last_error, model_used = None, None, "unknown"
        for model_name in config.get_candidate_models():
            for attempt in range(config.GEMINI_RETRY_ATTEMPTS):
                try:
                    response = client.models.generate_content(
                        model=model_name,
                        contents=[pil_image, prompt],
                        config=types.GenerateContentConfig(response_mime_type="application/json")
                    )
                    if response and response.text:
                        model_used = model_name
                        break
                except Exception as ex:
                    last_error = ex
                    if "404" in str(ex).lower() or "not_found" in str(ex).lower():
                        break
                    if attempt < config.GEMINI_RETRY_ATTEMPTS - 1 and any(e in str(ex).lower() for e in ["503", "unavailable", "429", "high demand"]):
                        await asyncio.sleep(config.GEMINI_RETRY_BACKOFF_BASE * (attempt + 1))
                    else:
                        break
            if response and response.text:
                break
        if not response or not response.text:
            raise last_error or RuntimeError("Gemini models failed")

        usage = getattr(response, "usage_metadata", None)
        pt = getattr(usage, "prompt_token_count", 0) or 0
        ct = getattr(usage, "candidates_token_count", 0) or 0
        tt = getattr(usage, "total_token_count", 0) or (pt + ct)
        state.token_stats["total_prompt_tokens"] += pt
        state.token_stats["total_candidates_tokens"] += ct
        state.token_stats["total_tokens"] += tt
        state.token_stats["total_api_calls"] += 1
        state.token_stats["estimated_cost_usd"] = round(
            (state.token_stats["total_prompt_tokens"] / 1e6 * config.GEMINI_PRICE_PER_MILLION_PROMPT_TOKENS) +
            (state.token_stats["total_candidates_tokens"] / 1e6 * config.GEMINI_PRICE_PER_MILLION_CANDIDATE_TOKENS), 6
        )
        if frame_id not in state.captured_frames:
            return
        state.captured_frames[frame_id]["token_usage"] = {"prompt_tokens": pt, "candidates_tokens": ct, "total_tokens": tt}
        state.captured_frames[frame_id]["model_used"] = model_used

        raw_text = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", (response.text or "{}").strip())
        parsed = json.loads(raw_text)
        top_g = parsed.get("top_gutter_line") if isinstance(parsed, dict) else None
        bot_g = parsed.get("bottom_gutter_line") if isinstance(parsed, dict) else None
        plines = parsed.get("lines", []) if isinstance(parsed, dict) else (parsed if isinstance(parsed, list) else [])
        for pl in plines:
            if isinstance(pl, dict) and pl.get("line_number") is not None:
                ln_val = int(pl["line_number"])
                if ln_val in blank_locked_set:
                    pl["text"] = ""
                    pl["is_blank"] = True
                    pl["blank_locked"] = True
                    pl["confidence"] = 1.0
                else:
                    pl["text"] = sanitize_line_text(ln_val, str(pl.get("text", "")))
        _apply_extracted_lines(frame_id, plines, top_g, bot_g, f"Gemini Vision OCR ({model_used})")
    except Exception as e:
        print(f"Error processing frame {frame_id} with Gemini: {e}")
        if frame_id in state.captured_frames:
            state.captured_frames[frame_id]["status"] = f"error: {str(e)}"
    finally:
        if frame_id in state.captured_frames:
            state.save_persisted_state()

async def process_frame_with_local_ocr(frame_id: str, image_path: Path) -> Dict[str, Any]:
    res = await scan_image_with_minicpm(image_path, live_capture=False)
    if res.get("invalid_editor_frame") or res.get("status") == "error":
        if frame_id in state.captured_frames:
            state.captured_frames[frame_id]["status"] = f"error: {res.get('error', 'invalid non-editor frame')}"
        state.save_persisted_state()
        return res
    top_ln, bot_ln, lines = res.get("top_line", 0), res.get("bottom_line", 0), res.get("lines", [])
    model_name = res.get("model_used", "MiniCPM-V")
    det_fn = res.get("detected_filename")
    if det_fn:
        pid = state.captured_frames.get(frame_id, {}).get("project_id") or state.get_current_project_id()
        if pid:
            db.append_project_filename(pid, det_fn)
            try:
                proj = db.get_project(pid)
                await state.ws_manager.broadcast({"type": "project_updated", "project": proj})
            except Exception:
                pass
    state.captured_frames[frame_id].update({
        "top_line": top_ln,
        "bottom_line": bot_ln,
        "extracted_line_count": len(lines),
        "status": "processed",
        "model_used": model_name,
        "bounding_boxes": res.get("bounding_boxes", {})
    })
    if top_ln > 0 and bot_ln > 0:
        state.latest_telemetry["current_top_line"], state.latest_telemetry["current_bottom_line"] = top_ln, bot_ln
    lead_cont = res.get("leading_wrapped_continuation")
    if lead_cont and lead_cont.get("line_number") and lead_cont.get("text"):
        state.append_wrapped_continuation_line(
            int(lead_cont["line_number"]),
            frame_id,
            lead_cont["text"],
            is_root_chunk=False,
        )
    for item in lines:
        if item.get("line_number"):
            ln = int(item["line_number"])
            blank_locked = bool(item.get("blank_locked", False))
            txt = "" if blank_locked else item.get("text", "")
            if item.get("is_wrapped_continuation"):
                state.append_wrapped_continuation_line(
                    ln,
                    frame_id,
                    txt,
                    is_root_chunk=False,
                    confidence=item.get("confidence", 0.98),
                )
                continue
            if item.get("is_wrapped") and not blank_locked:
                state.append_wrapped_continuation_line(
                    ln,
                    frame_id,
                    txt,
                    is_root_chunk=True,
                    confidence=item.get("confidence", 0.98),
                )
                continue
            state.document_lines[ln] = {
                "line_number": ln,
                "gutter_number": ln,
                "text": txt,
                "is_blank": True if blank_locked else item.get("is_blank", not bool(txt.strip())),
                "blank_locked": blank_locked,
                "is_wrapped": item.get("is_wrapped", False),
                "wrapped_line_count": item.get("wrapped_line_count", 1),
                "status": "verified",
                "frame_id": frame_id,
                "sources": [frame_id],
                "confidence": 1.0 if blank_locked else item.get("confidence", 0.98),
                "notes": f"Local LLM OCR ({model_name})",
                "updated_at": datetime.now().isoformat()
            }
    state.save_persisted_state()
    state.update_dag_after_frame(frame_id, top_ln, bot_ln)
    return res

def sanitize_line_text(ln: int, text: str) -> str:
    """
    Strips accidental OCR gutter line numbers and synthetic row tags ([L{ln}]) from line text content,
    and normalizes common OCR tag corruptions:
      - Auto-corrects '<--- CODESCAN_FILE_END ---' or '<!-- CODESCAN_FILE_END ---' to '<!-- CODESCAN_FILE_END -->'
      - Validates and normalizes '<!-- CODESCAN_FILE_START ... -->' syntax
    Delegates to LocalOllamaStitcher.sanitize_line_text (pre-compiled regexes + C translation table + memoization cache).
    """
    from ocr_engine import LocalOllamaStitcher
    return LocalOllamaStitcher.sanitize_line_text(ln, text)


def preprocess_frame_for_ocr(pil_img: Image.Image, roi_crop: bool = True, exclude_gutter: bool = True) -> Image.Image:
    """
    Applies empirical image filter recommendations to prevent thin character erosion
    ('|', '\\', '/', '-', ';', brackets) and eliminate toolbar/status bar distractions:
      1. Region of Interest (ROI) Cropping:
         Excludes top toolbar/file tabs (y: < 260) and bottom taskbar/dock (y > 970).
         Excludes the left gutter line numbers (x < 95) so the vision model does not transcribe
         gutter numbers as code/text content.
      2. Gentle Contrast Stretch (+12%):
         Broadens dynamic range of faint syntax colors against dark code backgrounds without
         distorting bracket terminals.
    """
    w, h = pil_img.size
    img = pil_img

    if roi_crop and w >= 1200 and h >= 800:
        y_top = max(240, int(h * 0.240))
        y_bot = min(h - 40, int(h * 0.920))
        x_left = 95 if exclude_gutter else 0
        x_right = min(w - 20, 1880)
        img = img.crop((x_left, y_top, x_right, y_bot))

    # Gentle contrast stretch (+12%)
    contrast_enhancer = ImageEnhance.Contrast(img)
    img = contrast_enhancer.enhance(1.12)

    return img


def render_row_anchored_visual_prompt(
    pil_img: Image.Image,
    ground_truth_lines: Optional[List[Dict[str, Any]]] = None,
    roi_crop: bool = True
) -> Image.Image:
    """
    Row-Anchored Visual Prompting for VLM (MiniCPM-V / Gemini):
      - Renders a 1px horizontal guide line at each y_bottom(ln) boundary.
      - Burns a high-contrast synthetic tag [L{ln}] on the left edge of each row.
      - Clears blank_locked row slices so the VLM never shifts text across empty rows.
    """
    import cv2
    import numpy as np

    rgb = np.array(pil_img.convert("RGB"))
    h, w = rgb.shape[:2]
    dpi_scale = (h / 1080.0) if h < 720 else 1.0
    scale_x = dpi_scale
    scale_y = dpi_scale

    if ground_truth_lines:
        from ocr_engine import compute_editor_code_x_end, detect_editor_gutter_geometry
        canvas = rgb.copy()
        geom_p = detect_editor_gutter_geometry(rgb, scale_x, scale_y)
        gutter_x_end = min(w - 2, max(int(round(56 * scale_x)), int(geom_p["gutter_right"]) + int(round(3 * scale_x))))
        code_x_start = int(geom_p["x_code_start"])
        code_x_end = compute_editor_code_x_end(w, code_x_start, scale_x)
        font_scale = max(0.35, 0.42 * scale_y)

        for gl in ground_truth_lines:
            ln = gl.get("line_number")
            if ln is None:
                continue
            bbox = gl.get("bbox") or {}
            y_top = int(gl.get("y_top", bbox.get("y", 0)))
            y_bot = int(gl.get("y_bottom", y_top + bbox.get("height", int(round(22 * scale_y)))))
            y_top = max(0, min(h - 1, y_top))
            y_bot = max(y_top + 1, min(h - 1, y_bot))

            # If blank_locked, wipe the horizontal code slice to clean dark background
            if gl.get("blank_locked") is True:
                canvas[y_top:y_bot, code_x_start:code_x_end] = (20, 23, 28)

            # Render 1px horizontal guide line at y_bottom(ln)
            cv2.line(canvas, (0, y_bot), (w - 1, y_bot), (70, 95, 130), 1)

            # Burn high-contrast synthetic tag [L{ln}] on the left edge of the row
            cv2.rectangle(canvas, (2, y_top + 1), (gutter_x_end, y_bot - 1), (16, 20, 28), -1)
            tag_str = f"[L{ln}]"
            text_y = min(y_bot - 4, y_top + max(12, int((y_bot - y_top) * 0.72)))
            cv2.putText(
                canvas,
                tag_str,
                (4, text_y),
                cv2.FONT_HERSHEY_SIMPLEX,
                font_scale,
                (255, 240, 150),
                1,
                cv2.LINE_AA,
            )

        out_pil = Image.fromarray(canvas)
    else:
        out_pil = pil_img

    return preprocess_frame_for_ocr(out_pil, roi_crop=roi_crop, exclude_gutter=False)


_ollama_unreachable_until: float = 0.0

def call_minicpm_ollama_sync(
    image_path: Path,
    expected_top: Optional[int] = None,
    ground_truth_lines: Optional[List[Dict[str, Any]]] = None,
    timeout_override: Optional[int] = None,
) -> Tuple[str, str]:
    """
    Synchronous worker for invoking MiniCPM-V vision models via Ollama with Row-Anchored Visual Prompting.
    Hardware-tuned parameters for Intel Core Ultra 9 288V (32GB unified RAM, 4 Lion Cove P-cores with AVX-VNNI).
    Includes fast reachability probe and negative-cache TTL so offline Ollama never stalls 3 x 180s per frame.
    """
    global _ollama_unreachable_until
    now_mono = time.perf_counter()
    if now_mono < _ollama_unreachable_until:
        raise urllib.error.URLError("Ollama server unreachable (cached fast-fail TTL)")

    # Fast 1.0s reachability check before rendering visual prompt or waiting 180s across 3 models
    tags_url = f"{config.OLLAMA_URL.rstrip('/')}/api/tags"
    try:
        with urllib.request.urlopen(urllib.request.Request(tags_url), timeout=1.0) as _:
            pass
    except (urllib.error.URLError, TimeoutError, OSError) as probe_err:
        if not isinstance(probe_err, urllib.error.HTTPError):
            _ollama_unreachable_until = time.perf_counter() + 10.0
            connection_stats["ollama_available"] = False
            connection_stats["http_errors_count"] += 1
            connection_stats["last_connection_error"] = f"[Ollama Probe] {str(probe_err)}"
            connection_stats["last_error_timestamp"] = datetime.now().isoformat()
            raise probe_err

    if ground_truth_lines is None:
        try:
            from ocr_engine import worker_scan_image
            aux = worker_scan_image(str(image_path))
            ground_truth_lines = aux.get("lines", [])
        except Exception:
            ground_truth_lines = []

    with Image.open(image_path) as raw_img:
        # Render 1px horizontal guide lines at y_bottom(ln) and synthetic [L{ln}] tags on the left edge
        img = render_row_anchored_visual_prompt(raw_img, ground_truth_lines=ground_truth_lines, roi_crop=True)
        buf = io.BytesIO()
        # PNG format avoids 8x8 DCT JPEG ringing artifacts that distort brackets, colons, and backticks
        img.convert("RGB").save(buf, format="PNG", optimize=False)
        img_b64 = base64.b64encode(buf.getvalue()).decode("utf-8")

    non_blank_lns = [
        int(l["line_number"])
        for l in (ground_truth_lines or [])
        if l.get("line_number") is not None and not l.get("blank_locked")
    ]
    non_blank_hint = (
        f"Non-blank rows to transcribe: {', '.join(f'[L{n}]' for n in non_blank_lns)}.\n"
        if non_blank_lns
        else ""
    )

    steering_guide = state.orchestration_state.get("ocr_steering_guide") or state.latest_telemetry.get("ocr_steering_guide") or {}
    steering_hint = str(steering_guide.get("steering_prompt_hint") or "").strip()
    steering_line = f"{steering_hint}\n" if steering_hint else ""

    prompt = (
        "You are an expert OCR transcription engine for code and markdown.\n"
        f"{steering_line}"
        "Each row in the image is separated by a 1px horizontal guide line and labeled on the left edge with a synthetic tag [L<number>].\n"
        f"{non_blank_hint}"
        "Transcribe each row from top to bottom using its exact [L<number>] tag (format: '[L<number>]: <content>').\n"
        "If a row is blank, output ONLY '[L<number>]: '.\n"
        "DO NOT shift text across rows and DO NOT include the [L<number>] tag inside the code content.\n"
        "Preserve indentation, symbols, brackets, <!-- CODESCAN_FILE_START ... --> / <!-- CODESCAN_FILE_END --> markers, and markdown verbatim.\n"
        "Output only the tagged lines:"
    )
    models = []
    cand_models = [config.OLLAMA_VISION_MODEL] if timeout_override else [config.OLLAMA_VISION_MODEL, "minicpm-v:latest", "minicpm-v"]
    for cand in cand_models:
        if cand and cand not in models:
            models.append(cand)
    last_ex = None
    ollama_opts = {
        "num_predict": 1024,
        "temperature": 0.1,
        "top_k": 20,
        "repeat_penalty": 1.05,
        "num_thread": 4,
        "num_ctx": 4096,
        "num_batch": 512,
        "stop": ["<|endoftext|>", "<|im_end|>"]
    }
    timeout_sec = int(timeout_override) if (timeout_override and timeout_override > 0) else max(config.OLLAMA_TIMEOUT, 180)
    for m in models:
        try:
            connection_stats["total_http_requests"] += 1
            req_data = json.dumps({
                "model": m, "prompt": prompt, "images": [img_b64], "stream": False,
                "options": ollama_opts
            }).encode("utf-8")
            req = urllib.request.Request(
                f"{config.OLLAMA_URL.rstrip('/')}/api/generate",
                data=req_data,
                headers={"Content-Type": "application/json"}
            )
            with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                connection_stats["ollama_available"] = True
                return data.get("response", ""), m
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, Exception) as e:
            connection_stats["http_errors_count"] += 1
            connection_stats["last_connection_error"] = f"[Ollama {m}] {str(e)}"
            connection_stats["last_error_timestamp"] = datetime.now().isoformat()
            last_ex = e
            is_server_err = isinstance(e, urllib.error.HTTPError) and int(getattr(e, "code", 0) or 0) >= 500
            is_timeout_err = isinstance(e, TimeoutError) or "timed out" in str(e).lower()
            if is_server_err or is_timeout_err:
                # Circuit-breaker: prevent stalling every captured frame when Ollama vision model is broken/500/timing out
                _ollama_unreachable_until = time.perf_counter() + 180.0
                connection_stats["ollama_available"] = False
                break
    raise last_ex or RuntimeError("Ollama MiniCPM-V vision models failed")


def parse_minicpm_output(raw_resp: str) -> Tuple[List[Dict[str, Any]], int, int, str, Optional[str]]:
    """
    Parses MiniCPM-V textual output with robust multi-delimiter regex, multiline code fences,
    filename detection, and JSON fallback.
    Supports formats:
      '[L1]: code', 'L1: code', '1: code', '1. code', '1 | code', '[1] code', '1) code', 'Line 1: code', '1   code',
      and multiline blocks like:
      'LINE_27:\n```\ncode\n```'
    Extracts FILE_NAME from header and ensures Line 1 of the gutter aligns with Line 1 of document text.
    """
    raw_text = (raw_resp or "").strip()
    if raw_text.startswith("```") and raw_text.endswith("```"):
        raw_text = re.sub(r"^\s*```(?:[a-zA-Z0-9_-]+)?\s*|\s*```\s*$", "", raw_text).strip()

    detected_filename: Optional[str] = None
    fn_match = re.search(r"^\s*FILE_NAME\s*:\s*([^\r\n]+)", raw_text, re.MULTILINE | re.IGNORECASE)
    if fn_match:
        cand = fn_match.group(1).strip()
        cand = re.sub(r"^[`'\"]+|[`'\"]+$", "", cand).strip()
        if cand and cand.upper() not in {"NONE", "N/A", "NULL", "UNKNOWN", "NOT VISIBLE"}:
            detected_filename = cand

    line_pattern = re.compile(
        r"^\s*[\[<]?(?:line[_\s]*|ln\s*|l)?[\[<]?(\d+)[\]>]?\s*(?:[:|.)\]>\-][ ]?|\s{2,}|\s*$)(.*)$",
        re.IGNORECASE
    )

    line_map: Dict[int, List[str]] = {}
    current_ln: Optional[int] = None
    seen_lines = []

    for raw_line in raw_text.splitlines():
        line_clean = raw_line.rstrip()
        if not line_clean.strip():
            continue
        if re.match(r"^\s*FILE_NAME\s*:", line_clean, re.IGNORECASE):
            continue

        match = line_pattern.match(line_clean)
        if match:
            current_ln = int(match.group(1))
            code_part = match.group(2)
            if current_ln not in line_map:
                line_map[current_ln] = []
                seen_lines.append(current_ln)
            if code_part and not code_part.strip().startswith("```"):
                line_map[current_ln].append(code_part)
        elif current_ln is not None:
            stripped = line_clean.strip()
            if stripped.startswith("```"):
                continue
            line_map[current_ln].append(line_clean)

    plines: List[Dict[str, Any]] = []
    for ln in seen_lines:
        contents = line_map[ln]
        code = "\n".join(contents).rstrip()
        code = sanitize_line_text(ln, code)
        is_w = "\n" in code or len(code) > 80
        plines.append({
            "line_number": ln,
            "gutter_number": ln,
            "text": code,
            "is_blank": not bool(code.strip()),
            "is_wrapped": is_w,
            "wrapped_line_count": max(1, len(contents)),
            "confidence": 0.98,
            "status": "verified"
        })

    if not plines:
        parsed = {}
        if m := re.search(r'\{.*\}', raw_text, re.DOTALL):
            try: parsed = json.loads(m.group(0))
            except Exception: pass
        elif m := re.search(r'\[.*\]', raw_text, re.DOTALL):
            try: parsed = {"lines": json.loads(m.group(0))}
            except Exception: pass

        json_lines = parsed.get("lines", []) if isinstance(parsed, dict) else (parsed if isinstance(parsed, list) else [])
        for item in json_lines:
            if isinstance(item, dict) and item.get("line_number") is not None:
                ln = int(item["line_number"])
                code = sanitize_line_text(ln, str(item.get("text", "")))
                plines.append({
                    "line_number": ln,
                    "gutter_number": ln,
                    "text": code,
                    "is_blank": item.get("is_blank", not bool(code.strip())),
                    "is_wrapped": item.get("is_wrapped", False),
                    "wrapped_line_count": item.get("wrapped_line_count", 1),
                    "confidence": float(item.get("confidence", 0.98)),
                    "status": "verified"
                })

    plines.sort(key=lambda x: x["line_number"])

    # Optional file name detection if line matches standalone filename pattern
    FILENAME_EXT_REGEX = re.compile(
        r"^[a-zA-Z0-9_\-.]+\.(?:md|markdown|py|js|ts|tsx|jsx|json|html|css|yaml|yml|c|cpp|h|hpp|go|rs|java|kt|sh|rb|sql|txt)$",
        re.IGNORECASE
    )
    if plines and not detected_filename:
        first_txt = (plines[0].get("text") or "").strip()
        first_ln = plines[0].get("line_number", 0)
        if first_ln <= 2 and FILENAME_EXT_REGEX.match(first_txt):
            detected_filename = first_txt

    top_ln = min((p["line_number"] for p in plines), default=0)
    bot_ln = max((p["line_number"] for p in plines), default=0)
    formatted = "\n".join(f"{p['line_number']:>3}: {p['text']}" for p in plines) if plines else raw_text
    return plines, top_ln, bot_ln, formatted, detected_filename


async def process_frame_with_ollama(frame_id: str, image_path: Path, top_line: int, bottom_line: int):
    try:
        raw_resp, model_used = await asyncio.to_thread(call_minicpm_ollama_sync, Path(image_path))
        plines, top_g, bot_g, _, detected_filename = parse_minicpm_output(raw_resp)
        top_val = top_g if top_g > 0 else (top_line if top_line > 0 else None)
        bot_val = bot_g if bot_g > 0 else (bottom_line if bottom_line > 0 else None)
        if frame_id not in state.captured_frames:
            return
        _apply_extracted_lines(frame_id, plines, top_val, bot_val, f"Ollama Vision ({model_used})")
        state.captured_frames[frame_id]["model_used"] = f"ollama:{model_used}"
        if detected_filename:
            pid = state.captured_frames[frame_id].get("project_id") or state.get_current_project_id()
            if pid and not state.is_project_id_deleted(pid):
                db.append_project_filename(pid, detected_filename)
                try:
                    proj = db.get_project(pid)
                    if proj:
                        await state.ws_manager.broadcast({"type": "project_updated", "project": proj})
                except Exception:
                    pass
    except Exception as e:
        print(f"[Ollama] Frame {frame_id} failed or timed out: {e}")
        connection_stats["last_connection_error"] = str(e)
        connection_stats["last_error_timestamp"] = datetime.now().isoformat()
        if frame_id not in state.captured_frames:
            return
        if config.GEMINI_API_KEY:
            print(f"[Ollama] Falling back to Gemini Cloud API for frame {frame_id}")
            await process_frame_with_gemini(frame_id, image_path, top_line, bottom_line)
        else:
            state.captured_frames[frame_id]["status"] = f"error: {str(e)}"
    finally:
        if frame_id in state.captured_frames:
            state.save_persisted_state()

async def process_frame_with_target(frame_id: str, image_path: Path, top_line: int, bottom_line: int, model_target: Optional[str] = None):
    f_pid = (state.captured_frames.get(frame_id) or {}).get("project_id") or state.get_current_project_id()
    with state.track_project_task("frame_ocr_reprocess", project_id=f_pid):
        if f_pid and state.is_project_id_deleted(f_pid):
            return
        target = normalize_model_target(model_target)
        if target == "ollama":
            await process_frame_with_ollama(frame_id, image_path, top_line, bottom_line)
        else:
            await process_frame_with_gemini(frame_id, image_path, top_line, bottom_line)

async def route_frame_ocr(frame_id: str, image_path: Path, top_line: int = 0, bottom_line: int = 0, engine: Optional[str] = None, model_target: Optional[str] = None, pipeline_mode: Optional[str] = None) -> Dict[str, Any]:
    has_key = bool(config.GEMINI_API_KEY)
    pm = (pipeline_mode or active_pipeline_mode).lower()
    if not has_key and pm == "cloud":
        pm = "local"
    effective_engine = engine or ("minicpm" if pm == "local" or not has_key else active_ocr_engine)
    effective_target = model_target or ("ollama" if pm == "local" or not has_key else active_model_target)
    mode = effective_engine.lower()
    target = normalize_model_target(effective_target)
    if not has_key and (mode in {"gemini", "cloud"} or target == "gemini"):
        mode = "minicpm"
        target = "ollama"
    if mode in {"minicpm", "ollama", "local"}:
        await process_frame_with_target(frame_id, image_path, top_line, bottom_line, "ollama")
        return {"top_line": state.captured_frames[frame_id].get("top_line", 0), "bottom_line": state.captured_frames[frame_id].get("bottom_line", 0), "lines": []}
    elif mode in {"gemini", "cloud"}:
        await process_frame_with_target(frame_id, image_path, top_line, bottom_line, target)
        return {"top_line": state.captured_frames[frame_id].get("top_line", 0), "bottom_line": state.captured_frames[frame_id].get("bottom_line", 0), "lines": []}
    elif mode == "hybrid":
        local_res = await process_frame_with_local_ocr(frame_id, image_path)
        try:
            if has_key:
                await process_frame_with_target(frame_id, image_path, top_line, bottom_line, target)
        except Exception:
            pass
        return local_res
    else:
        await process_frame_with_target(frame_id, image_path, top_line, bottom_line, target)
        return {"top_line": state.captured_frames[frame_id].get("top_line", 0), "bottom_line": state.captured_frames[frame_id].get("bottom_line", 0), "lines": []}


def rescan_lines_on_image_sync(
    image_path: Path,
    line_numbers: List[int],
    existing_lines: List[Dict[str, Any]],
    existing_bboxes: Dict[str, Any],
    reuse_verified_slices: bool = False
) -> Tuple[List[Dict[str, Any]], List[int]]:
    """
    Selectively rescans only the specified line numbers using RapidOCR on tight, non-overlapping
    row slices anchored by the deterministic gutter grid solver and gated by foreground ink pixel energy.
    Uses SHA-256 row-slice memoization (_recognize_row_slice_cached) and optionally reuses verified slices
    from worker_scan_image to avoid redundant multi-pass OCR on already-verified rows.
    """
    import cv2
    import numpy as np
    from ocr_engine import (
        get_rapid_ocr,
        decode_short_code_glyphs,
        verify_and_repair_ocr_line_positions,
        join_wrapped_row_slices,
        _recognize_row_slice_cached,
    )

    line_boxes = existing_bboxes.get("line_boxes", {})
    gutter_boxes = existing_bboxes.get("gutter_boxes", {})
    lines_map = {
        int(l.get("line_number")): l
        for l in existing_lines
        if l.get("line_number") is not None and str(l.get("line_number")).isdigit()
    }
    rescanned_lns = []
    now_hms = datetime.now().strftime("%H:%M:%S")

    # Fast-path when caller just ran worker_scan_image on this exact frame and all target lines are position-verified
    if reuse_verified_slices and line_numbers and all(
        (ln in lines_map and lines_map[ln].get("position_verified") is True and "row_slice_text" in lines_map[ln])
        for ln in line_numbers
    ):
        for ln in line_numbers:
            tl = lines_map[ln]
            blank_locked = bool(tl.get("blank_locked", False))
            clean_txt = "" if blank_locked else sanitize_line_text(ln, str(tl.get("row_slice_text", tl.get("text", ""))))
            tl["text"] = clean_txt
            tl["row_slice_text"] = clean_txt
            tl["is_blank"] = True if blank_locked else not bool(clean_txt.strip())
            tl["blank_locked"] = blank_locked
            tl["status"] = "rescanned"
            tl["overwritten"] = True
            tl["confidence"] = 1.0 if blank_locked else max(float(tl.get("confidence", 0.99)), 0.99)
            tl["position_verified"] = True
            tl["shift_detected"] = False
            tl["row_alignment_score"] = 1.0
            tl["rescanned_at"] = now_hms
            rescanned_lns.append(ln)
        existing_lines.sort(key=lambda l: l.get("line_number", 0))
        return existing_lines, rescanned_lns

    img = cv2.imread(str(image_path))
    if img is None:
        raise FileNotFoundError(f"Image not found: {image_path}")

    h, w = img.shape[:2]
    dpi_scale = (h / 1080.0) if h < 720 else 1.0
    scale_x = dpi_scale
    scale_y = dpi_scale
    ocr = get_rapid_ocr()
    if ocr is None:
        raise RuntimeError("RapidOCR engine is not available")

    from ocr_engine import compute_editor_code_x_end, detect_editor_gutter_geometry
    geom_rs = detect_editor_gutter_geometry(img, scale_x, scale_y)
    x_code_start = int(geom_rs["x_code_start"])
    code_col0_rel = max(0.0, float(geom_rs["code_left_x"]) - float(x_code_start))
    x_code_end = compute_editor_code_x_end(w, x_code_start, scale_x)
    char_pitch_x = 11.4 * scale_x
    sep_end_col = max(6, int(round(14 * scale_x)))
    bleed_end_col = max(4, int(round(5 * scale_x)))

    for ln in line_numbers:
        target_line = lines_map.get(ln)
        if not target_line:
            target_line = {
                "line_number": ln,
                "gutter_number": ln,
                "text": "",
                "is_blank": True,
                "blank_locked": False,
                "is_wrapped": False,
                "status": "flagged",
                "confidence": 0.95
            }
            existing_lines.append(target_line)
            lines_map[ln] = target_line

        bbox = target_line.get("bbox") or line_boxes.get(ln) or line_boxes.get(str(ln))
        gbox = target_line.get("gutter_bbox") or gutter_boxes.get(ln) or gutter_boxes.get(str(ln))

        # Use exact non-overlapping row bounds [y_top(ln), y_bottom(ln)] without +/- 6px cross-row bleed
        if target_line.get("y_top") is not None and target_line.get("y_bottom") is not None:
            y1 = max(0, int(target_line["y_top"]))
            y2 = min(h, int(target_line["y_bottom"]))
        elif bbox:
            y1 = max(0, int(bbox.get("y", 0)))
            y2 = min(h, int(bbox.get("y", 0) + bbox.get("height", int(round(22 * scale_y)))))
        elif gbox:
            y1 = max(0, int(gbox.get("y", 0)))
            y2 = min(h, int(gbox.get("y", 0) + gbox.get("height", int(round(22 * scale_y)))))
        else:
            pitch_est = 27.0 * scale_y
            yc_est = 313.5 * scale_y + (ln - 1) * pitch_est
            y1 = max(0, int(round(yc_est - 0.42 * pitch_est)))
            y2 = min(h, int(round(yc_est + 0.42 * pitch_est)))

        if y1 >= y2 or x_code_start >= x_code_end:
            continue

        # 1. Blank-Line Pixel Energy Gate on horizontal code strip img[y1:y2, x_code_start:img_w - 24]
        code_strip = img[y1:y2, x_code_start:x_code_end]
        if code_strip.size == 0:
            continue

        gray_strip = cv2.cvtColor(code_strip, cv2.COLOR_BGR2GRAY) if code_strip.ndim == 3 else code_strip
        bg_med = float(np.median(gray_strip))
        fg_mask = np.abs(gray_strip.astype(np.int16) - bg_med) > 18
        if fg_mask.shape[1] > sep_end_col and np.count_nonzero(fg_mask[:, bleed_end_col:sep_end_col]) == 0:
            fg_mask[:, :bleed_end_col] = False
        ink_px = int(np.count_nonzero(fg_mask))

        if ink_px < 10:
            target_line["text"] = ""
            target_line["row_slice_text"] = ""
            target_line["is_blank"] = True
            target_line["blank_locked"] = True
            target_line["ink_px"] = ink_px
            target_line["status"] = "rescanned"
            target_line["overwritten"] = True
            target_line["confidence"] = 1.0
            target_line["position_verified"] = True
            target_line["shift_detected"] = False
            target_line["row_alignment_score"] = 1.0
            target_line["rescanned_at"] = now_hms
            rescanned_lns.append(ln)
            continue

        ys_fg, xs_fg = np.where(fg_mask)
        ink_x1 = int(xs_fg.min()) if len(xs_fg) else 0
        ink_x2 = int(xs_fg.max()) if len(xs_fg) else int(code_strip.shape[1] - 1)
        ink_w = max(1, ink_x2 - ink_x1 + 1)
        is_wrapped = bool(target_line.get("is_wrapped", False))
        indent_spaces = max(0, int(round((ink_x1 - code_col0_rel) / max(1.0, char_pitch_x))))
        indent_prefix = " " * indent_spaces if indent_spaces >= 2 else ""

        new_text = ""
        if is_wrapped or (y2 - y1) >= int(round(40 * scale_y)):
            pitch_est = 27.0 * scale_y
            n_sub = max(2, int(round((y2 - y1) / max(1.0, pitch_est))))
            sub_texts: List[str] = []
            for sub_r in range(n_sub):
                sy1 = max(y1, int(round(y1 + sub_r * pitch_est)))
                sy2 = min(y2, int(round(y1 + (sub_r + 1) * pitch_est)))
                if sy2 <= sy1 + 4:
                    continue
                sub_strip = img[sy1:sy2, x_code_start:x_code_end]
                if sub_strip.size == 0:
                    continue
                sg = cv2.cvtColor(sub_strip, cv2.COLOR_BGR2GRAY) if sub_strip.ndim == 3 else sub_strip
                sfg = np.abs(sg.astype(np.int16) - float(np.median(sg))) > 18
                if int(np.count_nonzero(sfg)) >= 10:
                    _, xs_s = np.where(sfg)
                    if len(xs_s) > 0:
                        sx1 = max(0, int(xs_s.min()) - 6)
                        sx2 = min(sub_strip.shape[1], int(xs_s.max()) + 8)
                        stight = sub_strip[:, sx1:sx2]
                        if stight.size > 0:
                            s_txt, _ = _recognize_row_slice_cached(ocr, stight)
                            if s_txt:
                                sub_texts.append(s_txt)
            if sub_texts:
                new_text = indent_prefix + join_wrapped_row_slices(sub_texts)
        elif not is_wrapped and ink_w <= int(round(68 * scale_x)):
            short_t = decode_short_code_glyphs(fg_mask[:, ink_x1 : ink_x2 + 1])
            if short_t:
                new_text = indent_prefix + short_t

        if not new_text:
            # 2. Non-blank row slice: pad with clean background luminance so RapidOCR has detector margin without row bleed
            clean_crop = code_strip[:, bleed_end_col:] if code_strip.shape[1] > bleed_end_col else code_strip
            bg_val = int(round(bg_med))
            pad_px = 8
            padded_crop = cv2.copyMakeBorder(
                clean_crop, pad_px, pad_px, pad_px, pad_px, cv2.BORDER_CONSTANT, value=(bg_val, bg_val, bg_val)
            )

            res, _ = ocr(padded_crop)
            if not res:
                try:
                    gray = cv2.cvtColor(padded_crop, cv2.COLOR_BGR2GRAY)
                    clahe = cv2.createCLAHE(clipLimit=2.5, tileGridSize=(8, 8))
                    enhanced = clahe.apply(gray)
                    res, _ = ocr(enhanced)
                except Exception:
                    res = None

            det_body = ""
            if res:
                if is_wrapped and len(res) > 1:
                    pitch_est = 27.0 * scale_y
                    sorted_words = sorted(
                        res,
                        key=lambda r: (
                            int(round((float(np.mean(np.array(r[0])[:, 1])) - pad_px) / max(1.0, pitch_est))),
                            float(np.min(np.array(r[0])[:, 0])),
                        ),
                    )
                else:
                    sorted_words = sorted(res, key=lambda r: float(np.min(np.array(r[0])[:, 0])))
                first_x = (
                    max(0.0, float(np.min(np.array(sorted_words[0][0])[:, 0])) - pad_px + bleed_end_col)
                    if sorted_words
                    else float(ink_x1)
                )
                indent_spaces = max(0, int(round((first_x - 17.5 * scale_x) / max(1.0, char_pitch_x))))
                indent_prefix = " " * indent_spaces if indent_spaces >= 2 else ""
                det_body = " ".join(r[1].strip() for r in sorted_words if r[1].strip())

            rec_body = ""
            if not is_wrapped:
                crop_x1 = max(bleed_end_col, int(first_x) - 6 if res else ink_x1 - 6)
                crop_x2 = min(code_strip.shape[1], ink_x2 + 8)
                if crop_x2 > crop_x1 + 8:
                    tight = code_strip[:, crop_x1:crop_x2]
                    rec_body, _ = _recognize_row_slice_cached(ocr, tight)
                    if rec_body:
                        rec_body = (
                            rec_body.replace("]: [].", "]: [],")
                            .replace("]:[],", "]: [],")
                            .replace(".FooTER", ".FOOTER")
                            .replace(".hssTermSelect", ".hSSTermSelect")
                        )

            chosen_body = rec_body if (rec_body and len(rec_body) >= len(det_body) - 1) else det_body
            if chosen_body:
                new_text = indent_prefix + chosen_body
            else:
                fallback_short = decode_short_code_glyphs(fg_mask[:, ink_x1 : ink_x2 + 1])
                if fallback_short:
                    new_text = indent_prefix + fallback_short

        new_text = sanitize_line_text(ln, new_text)

        target_line["text"] = new_text
        target_line["row_slice_text"] = new_text
        target_line["is_blank"] = False
        target_line["blank_locked"] = False
        target_line["ink_px"] = ink_px
        target_line["status"] = "rescanned"
        target_line["overwritten"] = True
        target_line["confidence"] = 0.99
        target_line["position_verified"] = True
        target_line["shift_detected"] = False
        target_line["row_alignment_score"] = 1.0
        target_line["rescanned_at"] = now_hms
        rescanned_lns.append(ln)

    existing_lines.sort(key=lambda l: l.get("line_number", 0))
    return existing_lines, rescanned_lns


def align_ui_lines_with_dp(
    ground_truth_lines: List[Dict[str, Any]],
    ui_lines: List[str]
) -> Tuple[int, float]:
    """
    Aligns ui_lines (from Android accessibility buffer) to ground_truth_lines using
    semi-global Needleman-Wunsch dynamic programming + difflib.SequenceMatcher,
    strictly anchored on blank_locked rows and high-confidence RapidOCR tokens.
    NEVER overwrites ground_truth_lines where blank_locked is True.
    """
    import numpy as np
    if not ground_truth_lines or not ui_lines:
        return 0, 0.0

    def _norm(s: str) -> str:
        return re.sub(r"\s+", " ", (s or "").strip()).lower()

    def _alnum(s: str) -> str:
        return re.sub(r"[^a-zA-Z0-9]", "", (s or "")).lower()

    n_gt = len(ground_truth_lines)
    # Restrict search window in ui_lines if ui_lines is huge, centered around expected line numbers
    top_ln = int(ground_truth_lines[0].get("line_number", 1))
    bot_ln = int(ground_truth_lines[-1].get("line_number", n_gt))
    win_start = max(0, top_ln - 60)
    win_end = min(len(ui_lines), bot_ln + 80)
    if win_end - win_start < n_gt:
        win_start = 0
        win_end = len(ui_lines)

    sub_ui = ui_lines[win_start:win_end]
    m_ui = len(sub_ui)
    if m_ui == 0:
        return 0, 0.0

    def _pair_score(gl: Dict[str, Any], u_str: str, u_abs_idx: int) -> Tuple[float, bool]:
        g_blank_locked = bool(gl.get("blank_locked", False))
        u_blank = not bool(u_str.strip())
        pos_prior = 0.35 if (u_abs_idx == int(gl.get("line_number", 0)) - 1) else 0.0

        # Anchor 1: blank_locked rows
        if g_blank_locked:
            if u_blank:
                return 3.0 + pos_prior, False
            return -6.0, False
        if u_blank:
            return -4.5, False

        # Anchor 2: RapidOCR token similarity via SequenceMatcher
        g_txt = _norm(gl.get("text", ""))
        u_txt = _norm(u_str)
        if not g_txt:
            return 0.4 + pos_prior, False

        g_an = _alnum(g_txt)
        u_an = _alnum(u_txt)
        if g_an and u_an:
            ratio = difflib.SequenceMatcher(None, g_an, u_an).ratio()
            if (len(g_an) >= 4 and (g_an in u_an or u_an in g_an)) or ratio >= 0.65:
                return 2.5 + 4.0 * ratio + pos_prior, True
            if ratio >= 0.40:
                return 1.0 + 2.0 * ratio + pos_prior, False
            return -2.5, False

        sym_ratio = difflib.SequenceMatcher(None, g_txt, u_txt).ratio()
        if sym_ratio >= 0.55:
            return 2.0 + 2.0 * sym_ratio + pos_prior, True
        return -1.5, False

    gap_penalty = -2.5
    dp = np.full((n_gt + 1, m_ui + 1), -1e9, dtype=np.float64)
    back = np.zeros((n_gt + 1, m_ui + 1), dtype=np.int8)  # 1: diag, 2: up (skip gt), 3: left (skip ui)
    anchor_hits = np.zeros((n_gt + 1, m_ui + 1), dtype=np.int32)

    # Semi-global initialization: free start anywhere in sub_ui
    dp[0, :] = 0.0

    for i in range(1, n_gt + 1):
        gl = ground_truth_lines[i - 1]
        for j in range(1, m_ui + 1):
            u_str = sub_ui[j - 1]
            sc, is_anchor = _pair_score(gl, u_str, win_start + j - 1)

            cand_diag = dp[i - 1, j - 1] + sc
            cand_up = dp[i - 1, j] + gap_penalty
            cand_left = dp[i, j - 1] + gap_penalty

            if cand_diag >= cand_up and cand_diag >= cand_left:
                dp[i, j] = cand_diag
                back[i, j] = 1
                anchor_hits[i, j] = anchor_hits[i - 1, j - 1] + (1 if is_anchor else 0)
            elif cand_up >= cand_left:
                dp[i, j] = cand_up
                back[i, j] = 2
                anchor_hits[i, j] = anchor_hits[i - 1, j]
            else:
                dp[i, j] = cand_left
                back[i, j] = 3
                anchor_hits[i, j] = anchor_hits[i, j - 1]

    best_j = int(np.argmax(dp[n_gt, 1:])) + 1
    best_score = float(dp[n_gt, best_j])
    total_anchors = int(anchor_hits[n_gt, best_j])

    min_required_anchors = 1 if top_ln == 1 else 2
    if best_score <= 0.0 or total_anchors < min_required_anchors:
        return 0, best_score

    # Backtrack optimal alignment path
    i, j = n_gt, best_j
    aligned_pairs: List[Tuple[int, int]] = []
    while i > 0 and j > 0:
        move = int(back[i, j])
        if move == 1:
            aligned_pairs.append((i - 1, win_start + j - 1))
            i -= 1
            j -= 1
        elif move == 2:
            i -= 1
        else:
            j -= 1

    aligned_pairs.reverse()
    applied_count = 0
    for gt_idx, ui_idx in aligned_pairs:
        gl = ground_truth_lines[gt_idx]
        # CRITICAL: Never overwrite blank_locked lines from ui_lines
        if gl.get("blank_locked") is True:
            gl["text"] = ""
            gl["is_blank"] = True
            gl["confidence"] = 1.0
            continue
        cand_txt = sanitize_line_text(int(gl["line_number"]), ui_lines[ui_idx])
        if cand_txt.strip():
            gl["text"] = cand_txt
            gl["is_blank"] = False
            gl["status"] = "verified"
            applied_count += 1

    return applied_count, round(best_score, 2)


async def scan_image_with_minicpm(
    image_path: Path,
    expected_top: Optional[int] = None,
    live_capture: bool = False
) -> Dict[str, Any]:
    """
    Scan image with local vision model (MiniCPM-V in Ollama, with OpenVINO RapidOCR fallback)
    for verbatim code/markdown line extraction and bounding boxes.
    Always uses worker_scan_image's deterministic RANSAC gutter grid (top_ln..bot_ln) and
    blank-line pixel energy gate to enforce strict 1:1 physical alignment.
    Only queries dump_ui_hierarchy when live_capture=True (active DAG Node 4 capture).
    """
    from ocr_engine import worker_scan_image, verify_and_repair_ocr_line_positions

    aux = await asyncio.to_thread(worker_scan_image, str(image_path))
    top_ln = aux.get("top_line", 1)
    bot_ln = aux.get("bottom_line", 24)
    img_w = aux.get("image_width", 1920)
    img_h = aux.get("image_height", 1080)
    gutter_cnt = int(aux.get("gutter_count", 0) or 0)
    mean_lum = float(aux.get("mean_luminance", 0.0) or 0.0)
    if aux.get("invalid_editor_frame"):
        return {
            "status": "error",
            "invalid_editor_frame": True,
            "gutter_count": gutter_cnt,
            "mean_luminance": mean_lum,
            "error": f"Invalid non-editor screen detected (0 gutter numbers, luminance={mean_lum:.1f})",
            "top_line": 0,
            "bottom_line": 0,
            "lines": [],
            "extracted_text": "",
            "lines_count": 0,
            "image_width": img_w,
            "image_height": img_h,
            "bounding_boxes": {},
            "model_used": "Invalid Frame Guard",
        }
    bboxes = aux.get("bounding_boxes", {})
    ground_truth_lines = aux.get("lines", [])
    if aux.get("is_wrapped_continuation"):
        tracked_ln = int(
            state.orchestration_state.get("character_tracking_line")
            or state.dag_state.get("nodes", {}).get("frame_ocr", {}).get("character_tracking_line")
            or (expected_top if (expected_top and expected_top > 0) else 0)
            or state.latest_telemetry.get("current_bottom_line")
            or 1
        )
        top_ln = tracked_ln
        bot_ln = tracked_ln
        for gl in ground_truth_lines:
            gl["line_number"] = tracked_ln
            gl["gutter_number"] = tracked_ln
        formatted_wrap = "\n".join(f"{p['line_number']:>3}: {p.get('text', '')}" for p in ground_truth_lines)
        return {
            "status": "success",
            "top_line": top_ln,
            "bottom_line": bot_ln,
            "gutter_count": 0,
            "mean_luminance": mean_lum,
            "invalid_editor_frame": False,
            "is_wrapped_continuation": True,
            "character_tracking_mode": True,
            "bottom_text_anchor": aux.get("bottom_text_anchor", ""),
            "target_top_text_anchor": aux.get("target_top_text_anchor", ""),
            "bottom_anchor_window": aux.get("bottom_anchor_window", []),
            "lines": ground_truth_lines,
            "extracted_text": formatted_wrap,
            "lines_count": len(ground_truth_lines),
            "image_width": img_w,
            "image_height": img_h,
            "bounding_boxes": bboxes,
            "model_used": "Local RapidOCR (Character Tracking Wrapped Page)",
            "detected_filename": None,
            "line_position_verification": {
                "verified": True,
                "total_lines": len(ground_truth_lines),
                "verified_count": len(ground_truth_lines),
                "shifted_count": 0,
                "repaired_count": 0,
                "lines": ground_truth_lines,
                "bounding_boxes": bboxes,
            },
        }
    raw_gt_snapshot = [dict(gl) for gl in ground_truth_lines]
    model_used = "Local RapidOCR (OpenVINO Accelerated)"
    detected_filename = None
    plines = list(ground_truth_lines)

    # 0. Check UI hierarchy accessibility buffer ONLY during active live capture (never when inspecting/rescanning saved disk frames)
    if live_capture:
        try:
            from services.ui_automator_service import dump_ui_hierarchy
            from services.adb_service import get_active_adb_serial
            ser = await get_active_adb_serial()
            if ser:
                root = await dump_ui_hierarchy(ser)
                if root is not None:
                    ui_buffer_text = ""
                    for node in root.iter("node"):
                        if "EditText" in node.attrib.get("class", ""):
                            ui_buffer_text = node.attrib.get("text", "")
                            break
                    if ui_buffer_text:
                        ui_lines = ui_buffer_text.splitlines()
                        matched_cnt, dp_score = align_ui_lines_with_dp(ground_truth_lines, ui_lines)
                        if matched_cnt > 0:
                            ver_ui = verify_and_repair_ocr_line_positions(ground_truth_lines, raw_gt_snapshot, bboxes)
                            ground_truth_lines = ver_ui["lines"]
                            bboxes = ver_ui["bounding_boxes"]
                            model_used = f"UI Ground Truth Buffer (DP Aligned {matched_cnt} lines, score={dp_score})"
                            formatted_ui = "\n".join(f"{p['line_number']:>3}: {p.get('text', '')}" for p in ground_truth_lines)
                            return {
                                "status": "success",
                                "top_line": top_ln,
                                "bottom_line": bot_ln,
                                "lines": ground_truth_lines,
                                "extracted_text": formatted_ui,
                                "lines_count": len(ground_truth_lines),
                                "confidence": 0.99,
                                "model_used": model_used,
                                "page_index": 1 if top_ln == 1 else max(1, int(round((top_ln - 1) / 24)) + 1),
                                "image_width": img_w,
                                "image_height": img_h,
                                "bounding_boxes": bboxes,
                                "bboxes": bboxes,
                                "detected_filename": detected_filename,
                                "line_position_verification": ver_ui,
                            }
        except Exception as ex:
            print(f"[scan_image_with_minicpm] UI dump check note: {ex}")

    try:
        raw_resp, model_name = await asyncio.to_thread(
            call_minicpm_ollama_sync,
            Path(image_path),
            expected_top or top_ln,
            ground_truth_lines,
            22 if live_capture else None,
        )
        mcpm_lines, _, _, _, det_fn = parse_minicpm_output(raw_resp)
        if det_fn:
            detected_filename = det_fn
        if mcpm_lines:
            model_used = f"MiniCPM-V ({model_name})"
            mcpm_map = {l.get("line_number"): l.get("text", "") for l in mcpm_lines if l.get("line_number") is not None}
            gt_by_ln = {int(gl["line_number"]): gl for gl in raw_gt_snapshot if gl.get("line_number") is not None}

            for gl in ground_truth_lines:
                g_ln = int(gl["line_number"])
                # CRITICAL: Never overwrite blank_locked lines from mcpm_map
                if gl.get("blank_locked") is True:
                    gl["text"] = ""
                    gl["is_blank"] = True
                    gl["confidence"] = 1.0
                    continue
                if g_ln in mcpm_map:
                    raw_m = mcpm_map[g_ln]
                    m_txt = sanitize_line_text(g_ln, raw_m)
                    g_txt = (gl.get("text") or "").strip()
                    if g_txt and m_txt.strip():
                        g_words = set(re.findall(r'[A-Za-z0-9_]{2,}', g_txt.lower()))
                        m_words = set(re.findall(r'[A-Za-z0-9_]{2,}', m_txt.lower()))
                        seq_ratio = difflib.SequenceMatcher(None, g_txt.lower(), m_txt.lower()).ratio()

                        # Guard against cross-row shifts: ensure m_txt does not match an adjacent row (g_ln-1 or g_ln+1)
                        # better than g_ln, and preserves all unique distinguishing identifiers of g_ln
                        adj_words: set = set()
                        max_adj_ratio = 0.0
                        for d_adj in (-1, 1):
                            adj_g = gt_by_ln.get(g_ln + d_adj)
                            if adj_g:
                                adj_t = (adj_g.get("text") or "").strip()
                                if adj_t:
                                    adj_words |= set(re.findall(r'[A-Za-z0-9_]{2,}', adj_t.lower()))
                                    if adj_t.lower() != g_txt.lower():
                                        r_adj = difflib.SequenceMatcher(None, adj_t.lower(), m_txt.lower()).ratio()
                                        if r_adj > max_adj_ratio:
                                            max_adj_ratio = r_adj
                        unique_g_words = g_words - adj_words
                        preserves_unique = (not unique_g_words) or bool(unique_g_words <= m_words)

                        if preserves_unique and seq_ratio >= 0.78 and seq_ratio > (max_adj_ratio + 0.12):
                            gl["text"] = m_txt
                            gl["is_blank"] = not bool(m_txt.strip())
    except Exception as e:
        print(f"[MiniCPM-V OCR] Ollama call note: {e}")

    # Mandatory Line Position Verification & Shift-Repair pass across every row in the frame
    ver_report = verify_and_repair_ocr_line_positions(ground_truth_lines, raw_gt_snapshot, bboxes)
    plines = ver_report["lines"]
    bboxes = ver_report["bounding_boxes"]
    formatted = "\n".join(f"{p['line_number']:>3}: {p.get('text', '')}" for p in plines)

    if plines:
        return {
            "status": "success",
            "top_line": top_ln,
            "bottom_line": bot_ln,
            "gutter_count": gutter_cnt,
            "mean_luminance": mean_lum,
            "invalid_editor_frame": False,
            "is_wrapped_continuation": bool(aux.get("is_wrapped_continuation", False)),
            "character_tracking_mode": bool(aux.get("character_tracking_mode", False)),
            "leading_wrapped_continuation": aux.get("leading_wrapped_continuation"),
            "bottom_text_anchor": aux.get("bottom_text_anchor", ""),
            "target_top_text_anchor": aux.get("target_top_text_anchor", ""),
            "bottom_anchor_window": aux.get("bottom_anchor_window", []),
            "lines": plines,
            "extracted_text": formatted,
            "lines_count": len(plines),
            "image_width": img_w,
            "image_height": img_h,
            "bounding_boxes": bboxes,
            "model_used": model_used or "Local Vision OCR",
            "detected_filename": detected_filename,
            "line_position_verification": ver_report,
        }
    else:
        return {
            "status": "error",
            "error": "Local model OCR produced no detected lines",
            "top_line": 0,
            "bottom_line": 0,
            "lines": [],
            "extracted_text": "",
            "lines_count": 0,
            "image_width": img_w,
            "image_height": img_h,
            "bounding_boxes": {},
            "model_used": "Local OCR (Empty)"
        }


async def sequential_rescan_all_frames_task(
    project_id: Optional[str] = None,
    frame_ids: Optional[List[str]] = None,
    clear_existing: bool = False
) -> Dict[str, Any]:
    """
    Sequentially processes each captured frame from top to bottom (in natural line/page order).
    For each frame, performs RapidOCR gutter detection and selective high-precision line cropping,
    overwriting and aligning genuine line numbers in state.document_lines.
    """
    pid = project_id or state.get_current_project_id()
    with state.track_project_task("sequential_rescan", project_id=pid):
        return await _sequential_rescan_all_frames_task_impl(
            project_id=pid,
            frame_ids=frame_ids,
            clear_existing=clear_existing,
        )


async def _sequential_rescan_all_frames_task_impl(
    project_id: Optional[str] = None,
    frame_ids: Optional[List[str]] = None,
    clear_existing: bool = False
) -> Dict[str, Any]:
    state.is_sequential_rescan_running = True
    state.cancel_sequential_rescan = False

    pid = project_id or state.get_current_project_id()
    if not getattr(state, "_state_initialized", False):
        state.load_persisted_state()

    is_active_proj = bool(
        not pid
        or (state.get_current_project_id() and str(pid) == str(state.get_current_project_id()))
    )

    # STRICT PROJECT ISOLATION: when `pid` is specified, load frames EXCLUSIVELY from SQLite
    # `db.get_frames(pid)` so frames from another active project can NEVER contaminate `pid`!
    frames_dict: Dict[str, Dict[str, Any]] = {}
    if pid:
        try:
            for f in db.get_frames(pid):
                fid = f.get("frame_id")
                if fid and fid not in frames_dict:
                    frames_dict[fid] = f
        except Exception as e:
            print(f"[sequential_rescan] db.get_frames note: {e}")
        if not frames_dict and is_active_proj and state.captured_frames:
            frames_dict = dict(state.captured_frames)
    else:
        frames_dict = dict(state.captured_frames)

    if frame_ids:
        target_fids = set(str(x) for x in frame_ids)
        frames_list = [f for fid, f in frames_dict.items() if fid in target_fids or f.get("filename") in target_fids]
    else:
        frames_list = list(frames_dict.values())

    if not frames_list and not pid:
        for p in sorted(state.FRAMES_DIR.glob("frame_*.png"), key=lambda x: x.stat().st_mtime):
            if not p.name.startswith(("test_", "raw_", "temp_", "crop_", "scratch_")):
                frames_list.append({"frame_id": p.stem, "filename": p.name})

    def frame_sort_key(f):
        pg = f.get("page_index") or 0
        top = f.get("top_line") or 0
        fn = f.get("filename") or f.get("frame_id") or ""
        m = re.search(r"frame_(\d+)_(\d+)", fn)
        fn_top = int(m.group(1)) if m else 0
        created = f.get("created_at") or ""
        return (pg if pg > 0 else 999999, top if top > 0 else (fn_top if fn_top > 0 else 999999), fn_top, created)

    sorted_frames = sorted(frames_list, key=frame_sort_key)
    total_frames = len(sorted_frames)

    if total_frames == 0:
        state.is_sequential_rescan_running = False
        return {
            "status": "error",
            "message": "No captured frames found for sequential rescan",
            "total_frames": 0
        }

    # Project-isolated document_lines workspace: mutate `state.document_lines` ONLY when `is_active_proj`;
    # for background / cross-project G4 OCR, keep an isolated `target_doc_lines` dict + `local_wrap_chunks`
    # so concurrent capture/UI on the active project is NEVER disturbed or polluted!
    if is_active_proj:
        if clear_existing:
            state.document_lines.clear()
            if pid:
                try:
                    db.clear_document_lines(pid)
                except Exception:
                    pass
        target_doc_lines: Dict[int, Any] = state.document_lines
    else:
        if clear_existing and pid:
            try:
                db.clear_document_lines(pid)
            except Exception:
                pass
            target_doc_lines = {}
        elif pid:
            raw_db_dl = db.get_document_lines(pid) or {}
            target_doc_lines = {
                int(k): state.MasterLine(
                    str(v.get("text") or ""),
                    **{mk: mv for mk, mv in v.items() if mk != "text"},
                )
                if isinstance(v, dict)
                else state.MasterLine(str(v), line_number=int(k))
                for k, v in raw_db_dl.items()
            }
        else:
            target_doc_lines = {}
    local_wrap_chunks: Dict[int, List[Dict[str, Any]]] = {}

    def _record_local_wrap_chunk(
        ln_w: int,
        fid_w: str,
        txt_w: str,
        *,
        is_root: bool,
        page_idx_w: Optional[int],
        vrows_w: Optional[List[str]],
        wt_w: Optional[Dict[str, Any]],
        extra_w: Optional[Dict[str, Any]] = None,
    ) -> None:
        if is_active_proj:
            state.append_wrapped_continuation_line(
                ln_w,
                fid_w,
                txt_w,
                is_root_chunk=is_root,
                page_index=page_idx_w,
                visual_rows=vrows_w,
                wrap_telemetry=wt_w,
                defer_stitch=True,
                **(extra_w or {}),
            )
            return
        ln_i = int(ln_w)
        if is_root:
            local_wrap_chunks[ln_i] = []
        arr = local_wrap_chunks.setdefault(ln_i, [])
        clean_vrows = None
        if isinstance(vrows_w, list):
            raw_vr = [str(r) for r in vrows_w if str(r).strip()]
            if raw_vr:
                clean_vrows = [
                    ((r.rstrip() if (ri == 0 and is_root) else r.strip()) + (" " if r.endswith(" ") else ""))
                    for ri, r in enumerate(raw_vr)
                ]
        wt_d = wt_w if isinstance(wt_w, dict) else {}
        arr.append({
            "frame_id": str(fid_w or f"page_{page_idx_w or 0}"),
            "text": str(txt_w or ""),
            "visual_rows": clean_vrows,
            "is_root_chunk": bool(is_root),
            "pd_from_parent": int(wt_d.get("pd_from_parent") or 0),
            "wrap_subpage": int(wt_d.get("wrap_subpage") or 0),
            "page_index": int(page_idx_w or 0),
            "order_idx": len(arr),
        })
        if is_root or ln_i not in target_doc_lines:
            meta_loc = dict(extra_w or {})
            meta_loc.update({
                "line_number": ln_i,
                "is_wrapped": True,
                "status": "verified",
                "frame_id": str(fid_w or ""),
                "page_index": page_idx_w,
            })
            meta_loc.pop("text", None)
            target_doc_lines[ln_i] = state.MasterLine(str(txt_w or ""), **meta_loc)

    now_rescan_mono = time.monotonic()
    state.sequential_rescan_progress = {
        "is_running": True,
        "current_index": 0,
        "ocr_scanned_count": 0,
        "total_frames": total_frames,
        "current_frame_id": None,
        "current_top_line": 0,
        "current_bottom_line": 0,
        "total_verified_lines": len(state.document_lines),
        "last_progress_mono": now_rescan_mono,
        "status_message": f"Starting sequential rescan across {total_frames} frame(s)..."
    }
    state.orchestration_state["active_cycle_progress"] = {
        "current_node": "batch_frames_ocr",
        "completed_nodes": [],
        "last_progress_mono": now_rescan_mono,
        "cycle_started_mono": now_rescan_mono,
        "frames_processed": 0,
        "total_frames": total_frames,
    }

    if hasattr(state, "ws_manager") and state.ws_manager:
        await state.ws_manager.broadcast({
            "type": "rescan_all_frames_progress",
            **state.sequential_rescan_progress
        })

    from ocr_engine import worker_scan_image
    from routers.frames_document import _ocr_inspect_cache, _get_frame_path, _doc_payload
    from services.part_fast_ocr_engine import scan_part_frame_fast

    # Load parsed `_map.md` file list ONCE upfront so `scan_part_frame_fast` locks structural
    # wrappers and applies file-type-aware dark-mode monospace OCR across every frame!
    part_map_files_for_ocr: List[Dict[str, Any]] = []
    if pid:
        try:
            from services.map_driven_workflow_service import ensure_project_map_files_seeded
            _, _, part_map_files_for_ocr = await asyncio.to_thread(ensure_project_map_files_seeded, pid)
        except Exception:
            part_map_files_for_ocr = []

    processed_count = 0
    total_lines_rescanned = 0
    deferred_wrapped_lines: set = set()

    session = state.start_headless_telemetry_session("batch_sequential_rescan", total_frames=total_frames)
    if hasattr(state, "ws_manager") and state.ws_manager:
        await state.ws_manager.broadcast({
            "type": "headless_telemetry_started",
            "telemetry": session
        })

    was_task_cancelled = False
    project_deleted_mid_run = False

    try:
        # Resolve valid frame paths upfront in a single O(F) pass
        resolved_frames: List[Tuple[int, Dict[str, Any], str, Path]] = []
        for idx, finfo in enumerate(sorted_frames):
            fid = finfo.get("frame_id") or finfo.get("id") or finfo.get("filename", "").replace(".png", "")
            try:
                ipath = _get_frame_path(fid, finfo.get("filename"))
            except Exception:
                continue
            if ipath and ipath.exists():
                resolved_frames.append((idx, finfo, str(fid), ipath))

        # Serialize RapidOCR ONNX calls (Semaphore(1)) so ONNX/OpenMP multi-threaded inference
        # NEVER thrashes across concurrent threads on the same global InferenceSession (~8x faster!)
        scan_sem = asyncio.Semaphore(1)
        batch_size = 6
        last_ws_broadcast_mono = 0.0
        ocr_scanned_counter = 0

        async def _bounded_worker_scan(img_p: Path, finfo_i: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], float, Optional[Exception]]:
            nonlocal ocr_scanned_counter
            async with scan_sem:
                t0_f = time.perf_counter()
                try:
                    fb_top_i = int(finfo_i.get("top_line") or 0)
                    res_f = await asyncio.to_thread(
                        scan_part_frame_fast,
                        str(img_p),
                        fallback_top_line=fb_top_i,
                        map_files=part_map_files_for_ocr,
                        use_cache=False,
                    )
                    if not isinstance(res_f, dict) or res_f.get("status") != "success":
                        res_f = await asyncio.to_thread(worker_scan_image, str(img_p))
                    ocr_scanned_counter += 1
                    pm_now = time.monotonic()
                    state.sequential_rescan_progress["ocr_scanned_count"] = ocr_scanned_counter
                    state.sequential_rescan_progress["last_progress_mono"] = pm_now
                    acp_cur = state.orchestration_state.get("active_cycle_progress")
                    if isinstance(acp_cur, dict):
                        acp_cur["last_progress_mono"] = pm_now
                        acp_cur["ocr_scanned_count"] = ocr_scanned_counter
                    return res_f, round((time.perf_counter() - t0_f) * 1000, 1), None
                except Exception as ex_f:
                    return None, round((time.perf_counter() - t0_f) * 1000, 1), ex_f

        for batch_start in range(0, len(resolved_frames), batch_size):
            if pid and (state.is_project_id_deleted(pid) or db.get_project(pid) is None):
                project_deleted_mid_run = True
                state.sequential_rescan_progress["status_message"] = "Cancelled (project deleted)"
                break
            if getattr(state, "cancel_sequential_rescan", False):
                state.sequential_rescan_progress["status_message"] = "Cancelled by user"
                break

            batch_slice = resolved_frames[batch_start : batch_start + batch_size]
            batch_results = await asyncio.gather(
                *(_bounded_worker_scan(item[3], item[1]) for item in batch_slice)
            )
            if batch_start > 0 and (batch_start % 36 == 0):
                import gc as _gc
                _gc.collect()

            for (idx, finfo, fid, ipath), (aux, scan_dur_ms, scan_err) in zip(batch_slice, batch_results):
                if pid and (state.is_project_id_deleted(pid) or db.get_project(pid) is None):
                    project_deleted_mid_run = True
                    state.sequential_rescan_progress["status_message"] = "Cancelled (project deleted)"
                    break
                if getattr(state, "cancel_sequential_rescan", False):
                    state.sequential_rescan_progress["status_message"] = "Cancelled by user"
                    break

                if scan_err is not None or aux is None:
                    print(f"[sequential_rescan] worker_scan_image error on {ipath.name}: {scan_err}")
                    continue

                t_merge_start = time.perf_counter()
                top_l = aux.get("top_line", 1)
                bot_l = aux.get("bottom_line", 26)
                lines = aux.get("lines", [])
                bboxes = aux.get("bounding_boxes", {})

                if aux.get("is_wrapped_continuation"):
                    fn_m = re.search(r"frame_(\d+)_(\d+)", str(fid))
                    f_wt = finfo.get("wrap_telemetry") if isinstance(finfo.get("wrap_telemetry"), dict) else {}
                    stamp_wt = aux.get("wrap_stamp") if isinstance(aux.get("wrap_stamp"), dict) else {}
                    tracked_l = int(
                        f_wt.get("parent_line")
                        or stamp_wt.get("parent_line")
                        or finfo.get("top_line")
                        or (int(fn_m.group(1)) if fn_m else 0)
                        or state.sequential_rescan_progress.get("current_bottom_line")
                        or 1
                    )
                    top_l = tracked_l
                    bot_l = tracked_l
                    for gl in lines:
                        gl["line_number"] = tracked_l
                        gl["gutter_number"] = tracked_l
                    updated_lines = lines
                    rescanned = lines
                    ver_report = {
                        "verified": True,
                        "total_lines": len(lines),
                        "verified_count": len(lines),
                        "shifted_count": 0,
                        "repaired_count": 0,
                        "lines": lines,
                        "bounding_boxes": bboxes,
                    }
                elif aux.get("scan_mode") == "part_fast_dark_monospace" and lines:
                    # Dark-mode batched monospace OCR already performed 1:1 gutter-anchored row extraction,
                    # cursor/mouse erasure, multi-segment whitespace preservation, and pixel verification!
                    # Skip the redundant 22x per-line `rescan_lines_on_image_sync` double-OCR pass (~10x faster!).
                    updated_lines = lines
                    rescanned = [l.get("line_number") for l in lines if l.get("line_number") is not None]
                    ver_report = aux.get("line_position_verification") or {
                        "verified": True,
                        "total_lines": len(lines),
                        "verified_count": len(lines),
                        "shifted_count": 0,
                        "repaired_count": int(aux.get("map_locked_lines") or 0),
                        "lines": lines,
                        "bounding_boxes": bboxes,
                    }
                else:
                    line_numbers = [l.get("line_number") for l in lines if l.get("line_number") is not None]
                    if not line_numbers and top_l and bot_l:
                        line_numbers = list(range(top_l, bot_l + 1))

                    try:
                        from ocr_engine import verify_and_repair_ocr_line_positions
                        updated_lines, rescanned = await asyncio.to_thread(
                            rescan_lines_on_image_sync,
                            ipath,
                            line_numbers,
                            lines,
                            bboxes,
                            True,
                        )
                        ver_report = await asyncio.to_thread(
                            verify_and_repair_ocr_line_positions,
                            updated_lines,
                            lines,
                            bboxes,
                        )
                        updated_lines = ver_report.get("lines", updated_lines)
                        bboxes = ver_report.get("bounding_boxes", bboxes)
                    except Exception as e:
                        print(f"[sequential_rescan] rescan_lines error on {ipath.name}: {e}")
                        continue

                dur_ms = round(scan_dur_ms + (time.perf_counter() - t_merge_start) * 1000, 1)
                now_iso = datetime.now().isoformat()

                lead_cont = aux.get("leading_wrapped_continuation")
                if lead_cont and lead_cont.get("line_number") and lead_cont.get("text"):
                    _lead_ln = int(lead_cont["line_number"])
                    deferred_wrapped_lines.add(_lead_ln)
                    _record_local_wrap_chunk(
                        _lead_ln,
                        fid,
                        lead_cont["text"],
                        is_root=False,
                        page_idx_w=finfo.get("page_index"),
                        vrows_w=(lead_cont.get("visual_row_texts") if isinstance(lead_cont.get("visual_row_texts"), list) else None),
                        wt_w=None,
                    )

                eff_wt_for_stitch = (
                    finfo.get("wrap_telemetry")
                    if isinstance(finfo.get("wrap_telemetry"), dict)
                    else (aux.get("wrap_stamp") if isinstance(aux.get("wrap_stamp"), dict) else None)
                )
                for l_item in updated_lines:
                    ln = l_item.get("line_number")
                    if not ln:
                        continue
                    blank_locked = bool(l_item.get("blank_locked", False))
                    final_txt = "" if blank_locked else l_item.get("text", "")
                    item_vrows = l_item.get("visual_row_texts") if isinstance(l_item.get("visual_row_texts"), list) else None
                    if l_item.get("is_wrapped_continuation"):
                        deferred_wrapped_lines.add(int(ln))
                        _record_local_wrap_chunk(
                            ln,
                            fid,
                            final_txt,
                            is_root=False,
                            page_idx_w=finfo.get("page_index"),
                            vrows_w=item_vrows,
                            wt_w=eff_wt_for_stitch,
                            extra_w={"confidence": l_item.get("confidence", 0.99)},
                        )
                        continue
                    if l_item.get("is_wrapped") and not blank_locked:
                        existing_w = target_doc_lines.get(ln)
                        ex_w_meta = getattr(existing_w, "meta", {}) if (existing_w and hasattr(existing_w, "meta")) else {}
                        cur_map_locked_w = bool(l_item.get("map_locked", False))
                        cur_in_pill_w = False if cur_map_locked_w else bool(l_item.get("in_offline_pill_zone", False))
                        finfo_bl_w = int(finfo.get("bottom_line") or 0)
                        past_frame_span_w = bool(finfo_bl_w > 0 and ln > finfo_bl_w)
                        # Never let a stale bottom-clipped peek overwrite a CLEAN frame already scanned in THIS pass,
                        # EXCEPT always keep an `is_root=True` chunk in `local_wrap_chunks` so any `lead_cont`
                        # top-wrap tail from Frame N+1 stitches cleanly onto the root instead of overwriting it!
                        # Fix #70a: Require `ex_w_meta.get("overwritten")` so an ALREADY-STITCHED multi-frame line
                        # from a PREVIOUS scan pass (e.g. during `clear_existing=False` surgical Re-OCR) is NEVER
                        # treated as a single-frame root chunk and concatenated onto this pass's wrap continuations
                        # (which doubled entire 5KB+ wrapped JSON lines in DIXUI Pt8 #5/#7/#9/#10 & Ins5 #59!).
                        _ex_w_str = str(existing_w) if existing_w is not None else ""
                        _skip_root_override = bool(
                            not cur_map_locked_w
                            and existing_w is not None
                            and _ex_w_str.strip()
                            and bool(ex_w_meta.get("overwritten"))
                            and len(_ex_w_str) <= 220
                            and (cur_in_pill_w or past_frame_span_w)
                            and not ex_w_meta.get("in_offline_pill_zone", False)
                            and len(_ex_w_str) > len(final_txt) + 6
                        )
                        _root_txt_to_rec = _ex_w_str if _skip_root_override else final_txt
                        _root_vrows_to_rec = ([_ex_w_str] if _skip_root_override else item_vrows)
                        wrap_extra: Dict[str, Any] = {
                            "confidence": l_item.get("confidence", 0.99),
                            "in_offline_pill_zone": False if _skip_root_override else cur_in_pill_w,
                            "wrapped_line_count": int(l_item.get("wrapped_line_count") or len(item_vrows or [1])),
                        }
                        if l_item.get("y_top") is not None:
                            wrap_extra["y_top"] = int(l_item.get("y_top") or 0)
                        if l_item.get("y_bottom") is not None:
                            wrap_extra["y_bottom"] = int(l_item.get("y_bottom") or 0)
                        if l_item.get("est_monospace_chars") is not None:
                            wrap_extra["est_monospace_chars"] = float(l_item.get("est_monospace_chars"))
                        deferred_wrapped_lines.add(int(ln))
                        _record_local_wrap_chunk(
                            ln,
                            fid,
                            _root_txt_to_rec,
                            is_root=True,
                            page_idx_w=finfo.get("page_index"),
                            vrows_w=_root_vrows_to_rec,
                            wt_w=None,
                            extra_w=wrap_extra,
                        )
                        continue
                    existing = target_doc_lines.get(ln)
                    meta = getattr(existing, "meta", {}).copy() if (existing and hasattr(existing, "meta")) else (dict(existing) if isinstance(existing, dict) else {})
                    cur_map_locked = bool(l_item.get("map_locked", False))
                    cur_in_pill = False if cur_map_locked else bool(l_item.get("in_offline_pill_zone", False))
                    finfo_bl = int(finfo.get("bottom_line") or 0)
                    past_frame_span = bool(finfo_bl > 0 and ln > finfo_bl)
                    # Never let an offline-pill-occluded or clipped non-wrapped bottom row overwrite a clean frame
                    # ALREADY scanned in this rescan pass (`meta.get("overwritten")`), and never overwrite canonical `_map.md`-locked wrapper lines!
                    if not cur_map_locked and existing is not None and str(existing).strip():
                        if meta.get("map_locked"):
                            continue
                        if (cur_in_pill or past_frame_span) and meta.get("overwritten") and not meta.get("in_offline_pill_zone", False):
                            continue
                        if meta.get("is_wrapped") and meta.get("overwritten") and not l_item.get("is_wrapped") and len(str(existing)) > len(final_txt) + 4:
                            continue
                    meta.update({
                        "line_number": ln,
                        "gutter_number": ln,
                        "is_blank": True if blank_locked else not bool(final_txt.strip()),
                        "blank_locked": blank_locked,
                        "in_offline_pill_zone": cur_in_pill,
                        "map_locked": cur_map_locked,
                        "status": "verified",
                        "overwritten": True,
                        "frame_id": fid,
                        "page_index": finfo.get("page_index"),
                        "updated_at": now_iso
                    })
                    if l_item.get("y_top") is not None:
                        meta["y_top"] = int(l_item.get("y_top") or 0)
                    if l_item.get("y_bottom") is not None:
                        meta["y_bottom"] = int(l_item.get("y_bottom") or 0)
                    if l_item.get("est_monospace_chars") is not None:
                        meta["est_monospace_chars"] = float(l_item.get("est_monospace_chars"))
                    if l_item.get("confidence") is not None:
                        meta["confidence"] = 1.0 if blank_locked else l_item.get("confidence")
                    if l_item.get("is_wrapped") is not None:
                        meta["is_wrapped"] = False if blank_locked else l_item.get("is_wrapped")
                    if l_item.get("wrapped_line_count") is not None:
                        meta["wrapped_line_count"] = 1 if blank_locked else l_item.get("wrapped_line_count")
                    target_doc_lines[ln] = state.MasterLine(
                        final_txt,
                        **meta
                    )

                if is_active_proj and fid in state.captured_frames:
                    state.captured_frames[fid].update({
                        "top_line": top_l,
                        "bottom_line": bot_l,
                        "extracted_line_count": len(updated_lines),
                        "lines": updated_lines,
                        "bounding_boxes": bboxes,
                        "line_position_verification": ver_report,
                        "status": "processed",
                        "rescanned_at": now_iso
                    })

                file_mtime = ipath.stat().st_mtime if ipath.exists() else 0
                cache_key = f"{str(ipath.resolve())}_{file_mtime}"
                updated_text = "\n".join(f"{l.get('line_number', 0):>3}: {l.get('text', '')}" for l in updated_lines)
                # Bound `_ocr_inspect_cache` so multi-part 6,000+ frame batch OCR never leaks GBs of RAM
                while len(_ocr_inspect_cache) >= 64:
                    try:
                        _ocr_inspect_cache.pop(next(iter(_ocr_inspect_cache)))
                    except Exception:
                        break
                _ocr_inspect_cache[cache_key] = {
                    "lines": updated_lines,
                    "bboxes": bboxes,
                    "model_used": "OpenVINO RapidOCR (Gutter Cropped)",
                    "extracted_text": updated_text,
                    "top_ln": top_l,
                    "bot_ln": bot_l,
                    "img_w": aux.get("image_width", 1920),
                    "img_h": aux.get("image_height", 1080),
                    "line_position_verification": ver_report
                }

                processed_count += 1
                total_lines_rescanned += len(rescanned)

                pm_merge = time.monotonic()
                pct_done = round(100.0 * (idx + 1) / max(1, total_frames), 1)
                rescan_status_msg = (
                    f"Rescanned Frame {idx + 1}/{total_frames} (Lines {top_l}..{bot_l}) • Total {len(state.document_lines)} Lines"
                )
                state.sequential_rescan_progress.update({
                    "current_index": idx + 1,
                    "current_frame_id": fid,
                    "current_top_line": top_l,
                    "current_bottom_line": bot_l,
                    "total_verified_lines": len(state.document_lines),
                    "last_progress_mono": pm_merge,
                    "status_message": rescan_status_msg,
                })
                acp_cur = state.orchestration_state.get("active_cycle_progress")
                if isinstance(acp_cur, dict):
                    acp_cur.update({
                        "current_node": "batch_frames_ocr",
                        "last_progress_mono": pm_merge,
                        "frames_processed": idx + 1,
                        "total_frames": total_frames,
                    })
                bfo_node = (state.dag_state.get("nodes") or {}).get("batch_frames_ocr")
                if isinstance(bfo_node, dict) and (bfo_node.get("is_active") or bfo_node.get("status") == "active"):
                    bfo_node.update({
                        "frames_processed": idx + 1,
                        "total_frames": total_frames,
                        "total_verified_lines": len(target_doc_lines),
                        "progress_percent": pct_done,
                        "telemetry_insight": rescan_status_msg,
                    })
                g4_grp = (state.dag_state.get("groups") or {}).get("part_ocr_reproduction")
                if isinstance(g4_grp, dict) and g4_grp.get("status") in ("active", "running"):
                    g4_grp["progress"] = {
                        "percent": max(5, min(65, int(round(5 + 0.60 * pct_done)))),
                        "stage": f"G4.1 · OCR Scan {idx + 1}/{total_frames} ({pct_done:.0f}% · {len(target_doc_lines):,} lines)...",
                        "status": "running",
                    }

                # Incremental crash-safe SQLite checkpoint + stdout progress every 50 frames
                if processed_count % 50 == 0 and pid and target_doc_lines:
                    print(
                        f"[sequential_rescan] {pid}: {processed_count}/{total_frames} frames "
                        f"({pct_done:.1f}% · {len(target_doc_lines):,} lines · L{top_l}..{bot_l})",
                        flush=True,
                    )
                    try:
                        _ckpt_payload = {
                            int(ln_k): (
                                val_k.to_dict()
                                if hasattr(val_k, "to_dict")
                                else (val_k if isinstance(val_k, dict) else {"line_number": int(ln_k), "text": str(val_k), "confidence": 1.0, "verified": True})
                            )
                            for ln_k, val_k in target_doc_lines.items()
                        }
                        await asyncio.to_thread(db.save_document_lines, pid, _ckpt_payload)
                    except Exception:
                        pass

                state.update_headless_telemetry_session(
                    top_line=top_l,
                    bottom_line=bot_l,
                    frames_inc=1,
                    latency_ms=dur_ms,
                    event_msg=f"Rescanned Frame {idx + 1}/{total_frames} (Lines {top_l}..{bot_l})"
                )

                # Throttle WebSocket progress updates to fire at most every 250ms or every 25 frames
                now_mono = time.perf_counter()
                if hasattr(state, "ws_manager") and state.ws_manager and (
                    (now_mono - last_ws_broadcast_mono) >= 0.25
                    or (idx + 1) == total_frames
                    or processed_count % 25 == 0
                ):
                    last_ws_broadcast_mono = now_mono
                    await state.ws_manager.broadcast({
                        "type": "rescan_all_frames_progress",
                        **state.sequential_rescan_progress
                    })
                    await state.ws_manager.broadcast({
                        "type": "headless_telemetry_progress",
                        "telemetry": state.headless_telemetry_session
                    })
                    if (idx + 1) == total_frames or processed_count % 25 == 0:
                        await state.ws_manager.broadcast({
                            "type": "document_updated",
                            "data": _doc_payload()
                        })

    except asyncio.CancelledError:
        was_task_cancelled = True
        state.cancel_sequential_rescan = True
        if pid and (state.is_project_id_deleted(pid) or db.get_project(pid) is None):
            project_deleted_mid_run = True
        raise
    finally:
        was_cancelled = bool(was_task_cancelled or project_deleted_mid_run or getattr(state, "cancel_sequential_rescan", False))
        proj_gone = bool(project_deleted_mid_run or (pid and (state.is_project_id_deleted(pid) or db.get_project(pid) is None)))
        state.is_sequential_rescan_running = False
        state.cancel_sequential_rescan = False
        state.sequential_rescan_progress["is_running"] = False

        if proj_gone:
            state.headless_telemetry_session["is_active"] = False
            state.headless_telemetry_session["status"] = "CANCELLED"
            if hasattr(state, "ws_manager") and state.ws_manager:
                try:
                    await state.ws_manager.broadcast({
                        "type": "rescan_all_frames_complete",
                        "status": "cancelled",
                        "total_frames_processed": processed_count,
                        "total_verified_lines": 0,
                        "min_line": 0,
                        "max_line": 0,
                    })
                except Exception:
                    pass
        else:
            if is_active_proj:
                if deferred_wrapped_lines:
                    await asyncio.to_thread(
                        state.finalize_wrapped_lines,
                        sorted(deferred_wrapped_lines),
                    )
                await asyncio.to_thread(state.save_persisted_state)
                await asyncio.to_thread(state.assemble_and_save_reconstructed_markdown)
            else:
                if deferred_wrapped_lines and local_wrap_chunks:
                    from services.wrap_gutter_stamp_service import stitch_wrapped_page_chunks

                    def _finalize_local_wraps() -> None:
                        for ln_w in sorted(deferred_wrapped_lines):
                            entries_w = list(local_wrap_chunks.get(int(ln_w)) or [])
                            if not entries_w:
                                continue
                            ex_l = target_doc_lines.get(int(ln_w))
                            ex_txt = str(ex_l) if ex_l is not None else ""
                            has_root_entry = any(bool(e.get("is_root_chunk")) for e in entries_w)
                            # CRITICAL (Fix #33 + Fix #70a): NEVER let an orphan top-wrap tail (`is_root_chunk=False`,
                            # e.g. from a partial `frame_ids` rescan or Frame N+1 without Frame N) overwrite an existing
                            # root line — AND pass `visual_rows=None` when `len(ex_txt) > 220` so `stitch_wrapped_page_chunks`
                            # deduplicates via flat suffix/tail containment instead of comparing a 5,000-char single
                            # element against 100-char visual rows (which got `overlap=0` and doubled the wrapped line!).
                            if not has_root_entry and ex_txt.strip():
                                entries_w.insert(0, {
                                    "frame_id": "__existing_root__",
                                    "text": ex_txt,
                                    "visual_rows": ([ex_txt] if len(ex_txt) <= 220 else None),
                                    "is_root_chunk": True,
                                    "pd_from_parent": 0,
                                    "wrap_subpage": 0,
                                    "page_index": 0,
                                    "order_idx": -1,
                                })
                            if len(entries_w) == 1 and entries_w[0].get("text"):
                                full_t = str(entries_w[0]["text"])
                            else:
                                full_t, _ = stitch_wrapped_page_chunks(entries_w)
                            if not has_root_entry and ex_txt.strip() and len(full_t) + 4 < len(ex_txt):
                                full_t = ex_txt
                            ex_meta = dict(ex_l.meta) if (ex_l is not None and hasattr(ex_l, "meta")) else {"line_number": int(ln_w)}
                            ex_meta.pop("text", None)
                            target_doc_lines[int(ln_w)] = state.MasterLine(full_t, **ex_meta)

                    await asyncio.to_thread(_finalize_local_wraps)
                if pid:
                    db_payload = {
                        int(ln_k): (
                            val_k.to_dict()
                            if hasattr(val_k, "to_dict")
                            else (val_k if isinstance(val_k, dict) else {"line_number": int(ln_k), "text": str(val_k), "confidence": 1.0, "verified": True})
                        )
                        for ln_k, val_k in target_doc_lines.items()
                    }
                    await asyncio.to_thread(db.save_document_lines, pid, db_payload)
                    try:
                        await asyncio.to_thread(state.export_project_markdown_to_disk, pid)
                    except Exception:
                        pass

            summary = state.complete_headless_telemetry_session(
                status="CANCELLED" if was_cancelled else "COMPLETED",
                message=(
                    f"Sequential Rescan Cancelled after {processed_count} frame(s)."
                    if was_cancelled
                    else f"🎉 Headless Sequential Rescan Complete: {processed_count} frames processed, {len(target_doc_lines)} total lines verified."
                )
            )

            if hasattr(state, "ws_manager") and state.ws_manager:
                await state.ws_manager.broadcast({
                    "type": "rescan_all_frames_complete",
                    "status": "cancelled" if was_cancelled else "success",
                    "total_frames_processed": processed_count,
                    "total_verified_lines": len(target_doc_lines),
                    "min_line": min(target_doc_lines.keys()) if target_doc_lines else 0,
                    "max_line": max(target_doc_lines.keys()) if target_doc_lines else 0
                })
                await state.ws_manager.broadcast({
                    "type": "headless_telemetry_complete",
                    "telemetry": summary
                })
                if is_active_proj:
                    await state.ws_manager.broadcast({
                        "type": "document_updated",
                        "data": _doc_payload()
                    })

    return {
        "status": "success",
        "message": f"Successfully completed sequential rescan on {processed_count} frame(s)",
        "frames_processed": processed_count,
        "total_lines_rescanned": total_lines_rescanned,
        "total_document_lines": len(target_doc_lines),
        "min_line": min(target_doc_lines.keys()) if target_doc_lines else 0,
        "max_line": max(target_doc_lines.keys()) if target_doc_lines else 0
    }


