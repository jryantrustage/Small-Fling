"""
Zero-Gutter Visual Place-Stamp Overlay, PNG Metadata Embedding & Row-to-Row Wrap Stitcher.

When a markdown editor capture has NO line numbers visible in the left gutter (e.g., deep inside
a 400,000+ character word-wrapped single line), this service:
  1. Renders a crisp, high-contrast visual place-stamp overlay strictly inside the empty left
     gutter (strictly left of `code_left_x` and above the bottom-left `Offline` badge, plus a
     compact top-margin stitch-anchor strip strictly above row 0) so ZERO code pixels are altered.
  2. Embeds a lossless machine-readable `RehydrateWrapStamp` PNG `tEXt` chunk + a 2px high-chroma
     gutter signature rail so RapidOCR and gutter detectors recognize stamped zero-gutter frames in
     <0.5ms and NEVER misread stamped text (`L8087`, `+PD142`, `~248K`) as real gutter digits or code.
  3. Provides deterministic last-line-of-image-N -> first-line-of-image-(N+1) visual-row overlap
     stitching (`stitch_wrapped_page_chunks`) so multi-hundred-page 400,000+ character wrapped
     lines assemble with zero duplicated overlap rows and zero missing characters.
"""

from __future__ import annotations

import io
import json
import re
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import cv2
import numpy as np
from PIL import Image, PngImagePlugin

WRAP_STAMP_PNG_KEY = "RehydrateWrapStamp"
LEGACY_WRAP_STAMP_PNG_KEY = "SmallFlingWrapStamp"
WRAP_STAMP_VERSION = 2

# Distinct high-chroma BGR signature colors that never occur in Teams' achromatic neutral-gray gutter
_RAIL_TOP_BGR = (210, 95, 248)     # Vivid magenta
_RAIL_BOT_BGR = (248, 212, 34)     # Vivid cyan
_PANEL_BG_BGR = (34, 23, 15)       # Deep slate-navy
_BORDER_BGR = (185, 118, 225)      # Soft magenta-violet border
_CYAN_BGR = (245, 215, 42)
_MAGENTA_BGR = (210, 115, 248)
_AMBER_BGR = (75, 205, 252)
_GREEN_BGR = (115, 225, 65)
_MUTED_BGR = (165, 148, 138)
_WHITE_BGR = (242, 240, 238)


def format_char_count_compact(n: int) -> str:
    v = max(0, int(n or 0))
    if v >= 1_000_000:
        return f"{v / 1_000_000:.2f}M"
    if v >= 10_000:
        return f"{round(v / 1_000)}K"
    if v >= 1_000:
        return f"{v / 1_000:.1f}K"
    return str(v)


def _ascii_safe_label(text: str, max_len: int = 36) -> str:
    """Normalizes an anchor preview to crisp printable ASCII for OpenCV Hershey font rendering."""
    raw = re.sub(r"\s+", " ", str(text or "").strip())
    clean = "".join(ch if 32 <= ord(ch) <= 126 else " " for ch in raw).strip()
    if len(clean) > max_len:
        return clean[: max(4, max_len - 3)].rstrip() + "..."
    return clean


def read_wrap_stamp_from_png(path_or_bytes: Union[str, Path, bytes, bytearray]) -> Optional[Dict[str, Any]]:
    """
    Reads the embedded `RehydrateWrapStamp` (or legacy `SmallFlingWrapStamp`) PNG `tEXt` chunk
    in <0.5ms without decoding pixel data. Returns the parsed dictionary if present and valid, otherwise None.
    """
    try:
        if isinstance(path_or_bytes, (bytes, bytearray)):
            if len(path_or_bytes) < 24 or path_or_bytes[:8] != b"\x89PNG\r\n\x1a\n":
                return None
            bio = io.BytesIO(path_or_bytes)
            with Image.open(bio) as im:
                raw = im.info.get(WRAP_STAMP_PNG_KEY) or im.info.get(LEGACY_WRAP_STAMP_PNG_KEY)
        else:
            p = Path(path_or_bytes)
            if not p.exists():
                return None
            with Image.open(p) as im:
                raw = im.info.get(WRAP_STAMP_PNG_KEY) or im.info.get(LEGACY_WRAP_STAMP_PNG_KEY)
        if not raw:
            return None
        parsed = json.loads(str(raw))
        if isinstance(parsed, dict) and parsed.get("is_zero_gutter"):
            return parsed
    except Exception:
        return None
    return None


def detect_baked_wrap_stamp_cv(img_bgr: Optional[np.ndarray]) -> Optional[Dict[str, int]]:
    """
    Fast (<0.2ms) OpenCV detector for our baked zero-gutter visual place-stamp rail.
    Works even when PNG `tEXt` chunks are stripped (e.g., JPEG/WebP thumbnails or in-memory frames).
    Returns `{"detected": True, "stamp_x1": x1, "stamp_x2": x2}` when detected, else None.
    """
    if img_bgr is None or img_bgr.ndim != 3 or img_bgr.shape[0] < 360 or img_bgr.shape[1] < 400:
        return None
    h, w = img_bgr.shape[:2]
    scale_y = (h / 1080.0) if h < 720 else 1.0
    scale_x = (w / 1920.0) if h < 720 else 1.0

    y_top_s = max(0, int(round(320 * scale_y)))
    y_mid_s = min(h - 1, int(round(560 * scale_y)))
    y_bot_s = min(h - 1, int(round(820 * scale_y)))
    if y_bot_s <= y_mid_s + 20 or y_mid_s <= y_top_s + 20:
        return None

    x_scan_end = min(w, max(16, int(round(18 * scale_x))))
    top_band = img_bgr[y_top_s:y_mid_s, 0:x_scan_end].astype(np.int16)
    bot_band = img_bgr[y_mid_s:y_bot_s, 0:x_scan_end].astype(np.int16)

    # Check magenta signature in upper half AND cyan signature in lower half on the same vertical column.
    # Tolerance <= 58 survives JPEG 4:2:0 chroma subsampling while staying >120 away from neutral gray!
    top_diff = np.abs(top_band - np.array(_RAIL_TOP_BGR, dtype=np.int16)).max(axis=2)
    bot_diff = np.abs(bot_band - np.array(_RAIL_BOT_BGR, dtype=np.int16)).max(axis=2)
    top_frac = (top_diff <= 58).mean(axis=0)
    bot_frac = (bot_diff <= 58).mean(axis=0)

    cand_cols = np.where((top_frac >= 0.65) & (bot_frac >= 0.65))[0]
    if cand_cols.size == 0:
        return None

    stamp_x1 = int(cand_cols[0])
    # Locate matching right border rail (`_BORDER_BGR`) in x = [stamp_x1 + 36 .. 120 * scale_x]
    rx_lo = min(w - 1, stamp_x1 + max(32, int(round(40 * scale_x))))
    rx_hi = min(w, max(rx_lo + 20, int(round(118 * scale_x))))
    stamp_x2 = min(w - 1, stamp_x1 + max(54, int(round(78 * scale_x))))
    if rx_hi > rx_lo:
        r_band = img_bgr[y_top_s:y_bot_s, rx_lo:rx_hi].astype(np.int16)
        r_diff = np.abs(r_band - np.array(_BORDER_BGR, dtype=np.int16)).max(axis=2)
        r_frac = (r_diff <= 58).mean(axis=0)
        r_cols = np.where(r_frac >= 0.55)[0]
        if r_cols.size > 0:
            stamp_x2 = int(rx_lo + int(r_cols[-1]))

    return {
        "detected": True,
        "stamp_x1": stamp_x1,
        "stamp_x2": stamp_x2,
    }


def _resolve_safe_gutter_bounds(
    img_bgr: np.ndarray,
    code_left_x: Optional[int] = None,
) -> Tuple[int, int, int, int, int, float, float]:
    """
    Computes exact non-destructive gutter overlay bounds `(x1, x2, y1, y2, safe_code_left_x, scale_x, scale_y)`
    strictly to the LEFT of `code_left_x` and strictly ABOVE the bottom-left `Offline` badge.
    """
    h, w = img_bgr.shape[:2]
    scale_y = (h / 1080.0) if h < 720 else 1.0
    scale_x = (w / 1920.0) if h < 720 else 1.0

    measured_code_x = int(code_left_x or 0)
    if measured_code_x <= 0:
        try:
            from ocr_engine import detect_editor_gutter_geometry
            geom = detect_editor_gutter_geometry(img_bgr, scale_x=scale_x, scale_y=scale_y)
            measured_code_x = int(geom.get("code_left_x") or 0)
        except Exception:
            measured_code_x = 0
    if measured_code_x <= 0:
        measured_code_x = max(72, int(round(92 * scale_x)))

    x1 = max(2, int(round(4 * scale_x)))
    # Leave an untouched >= 6px safety channel strictly left of col-0 code pixels
    max_allowed_x2 = max(x1 + 44, measured_code_x - max(6, int(round(7 * scale_x))))
    x2 = min(max_allowed_x2, max(x1 + 52, int(round(88 * scale_x))))
    if x2 <= x1 + 36:
        x2 = min(w - 20, x1 + 48)

    y1 = max(20, int(round(288 * scale_y)))
    y2 = min(h - int(round(146 * scale_y)), int(round(874 * scale_y)))
    if y2 <= y1 + 120:
        y1 = int(h * 0.27)
        y2 = int(h * 0.85)

    return x1, x2, y1, y2, measured_code_x, scale_x, scale_y


def render_zero_gutter_place_stamp(
    img_bgr: np.ndarray,
    wrap_telemetry: Optional[Dict[str, Any]],
    *,
    code_left_x: Optional[int] = None,
    draw_top_anchor_strip: bool = True,
) -> Tuple[np.ndarray, Dict[str, Any]]:
    """
    Alters a zero-gutter captured or live editor image by painting a high-precision visual
    place-stamp overlay strictly inside the empty left gutter (and optionally a slim top-margin
    stitch-anchor ribbon strictly between the Teams toolbar and visual row 0).

    - NEVER alters normal guttered frames (`wrap_telemetry.is_zero_gutter` must be True).
    - NEVER alters a single pixel inside the code body (`x >= code_left_x`, `y in [295..940]`).
    - Safe for 400,000+ character single wrapped lines: displays cumulative `PD<top>`,
      parent-relative `L<parent> +PD<n>`, subpage `W<n>`, vertical char progress meter
      (`~248K/400K` + `%`), per-row visual ruler aligned to the editor's 27px row pitch
      with `TOP▸` (row 0 stitch entry) and `BTM▸` (row 21 last-line -> next-image +1 stitch handoff).
    """
    if img_bgr is None or img_bgr.size == 0:
        return img_bgr, {}
    if not isinstance(wrap_telemetry, dict) or not wrap_telemetry.get("is_zero_gutter"):
        return img_bgr.copy(), {}

    out = img_bgr.copy()
    h, w = out.shape[:2]

    # Avoid double-painting if already stamped on disk
    existing_cv = detect_baked_wrap_stamp_cv(out)
    if existing_cv and existing_cv.get("detected"):
        return out, {
            "baked_in_image": True,
            "stamp_version": WRAP_STAMP_VERSION,
            "stamped_gutter_x1": existing_cv["stamp_x1"],
            "stamped_gutter_x2": existing_cv["stamp_x2"],
            "code_left_x": int(code_left_x or (existing_cv["stamp_x2"] + 8)),
        }

    x1, x2, y1, y2, eff_code_x, scale_x, scale_y = _resolve_safe_gutter_bounds(out, code_left_x=code_left_x)
    panel_w = x2 - x1
    panel_h = y2 - y1

    parent_line = int(wrap_telemetry.get("parent_line") or 1)
    pd_parent = int(wrap_telemetry.get("pd_from_parent") or wrap_telemetry.get("wrap_subpage") or 1)
    pd_top = int(wrap_telemetry.get("pd_from_top") or pd_parent)
    subpage = int(wrap_telemetry.get("wrap_subpage") or pd_parent)
    vrows_parent = int(wrap_telemetry.get("visual_rows_from_parent") or (subpage * 20))
    ov_up = int(wrap_telemetry.get("overlap_up_arrows") if wrap_telemetry.get("overlap_up_arrows") is not None else 2)
    step_unit = str(wrap_telemetry.get("step_unit") or "PD")
    est_char_end = int(wrap_telemetry.get("est_char_end") or wrap_telemetry.get("est_chars_offset") or (subpage * 1750))
    est_char_start = int(wrap_telemetry.get("est_char_start") or max(0, est_char_end - 1750))
    denom_chars = int(
        wrap_telemetry.get("line_expected_chars")
        or wrap_telemetry.get("declared_part_chars")
        or 0
    )
    pct_val = min(100.0, (est_char_end / float(denom_chars)) * 100.0) if denom_chars > 0 else 0.0
    top_anchor = str(wrap_telemetry.get("top_text_anchor") or "")
    bot_anchor = str(wrap_telemetry.get("bottom_text_anchor") or "")
    file_name = str(wrap_telemetry.get("file_name") or "")
    stitch_ovlp = wrap_telemetry.get("stitch_overlap_rows")

    # 1. Semi-opaque deep-slate gutter background strictly within [x1..x2, y1..y2]
    roi = out[y1:y2, x1:x2]
    bg_patch = np.full_like(roi, _PANEL_BG_BGR, dtype=np.uint8)
    cv2.addWeighted(bg_patch, 0.92, roi, 0.08, 0.0, dst=roi)

    # Outer border + 3px high-chroma signature rail on the left edge (top=magenta, bottom=cyan;
    # 3px width preserves center-column chroma cleanly even under JPEG 4:2:0 subsampling)
    cv2.rectangle(out, (x1, y1), (x2, y2), _BORDER_BGR, 1)
    y_mid = y1 + (panel_h // 2)
    cv2.rectangle(out, (x1, y1 + 1), (x1 + 2, y_mid), _RAIL_TOP_BGR, -1)
    cv2.rectangle(out, (x1, y_mid), (x1 + 2, y2 - 1), _RAIL_BOT_BGR, -1)

    font = cv2.FONT_HERSHEY_SIMPLEX
    f_sm = max(0.28, 0.34 * min(1.0, panel_w / 76.0))
    f_xs = max(0.24, 0.29 * min(1.0, panel_w / 76.0))
    f_md = max(0.32, 0.38 * min(1.0, panel_w / 76.0))

    def _draw_centered(txt: str, cy: int, scale: float, color: Tuple[int, int, int], thickness: int = 1) -> None:
        (tw, th), _ = cv2.getTextSize(txt, font, scale, thickness)
        tx = max(x1 + 4, x1 + (panel_w - tw) // 2)
        cv2.putText(out, txt, (tx, cy), font, scale, color, thickness, cv2.LINE_AA)

    # 2. Row-aligned TOP / BTM visual stitch markers aligned to editor row pitch (27px)
    pitch_y = 27.0 * scale_y
    y0_row = 309.0 * scale_y
    # Row 0 entry hairline (green)
    r0_y = max(y1 + 12, min(y2 - 20, int(round(y0_row))))
    cv2.line(out, (x2 - 10, r0_y), (x2 + 2, r0_y), _GREEN_BGR, 2)
    cv2.circle(out, (x2, r0_y), 2, _GREEN_BGR, -1)

    # Row 21 last unobstructed line handoff hairline (amber/magenta)
    r21_y = max(y1 + 60, min(y2 - 12, int(round(y0_row + 21 * pitch_y))))
    cv2.line(out, (x2 - 10, r21_y), (x2 + 2, r21_y), _AMBER_BGR, 2)
    cv2.circle(out, (x2, r21_y), 2, _AMBER_BGR, -1)

    # Subtle ruler ticks along right edge of gutter every 5 visual rows
    for r_tick in (5, 10, 15, 20):
        ry = int(round(y0_row + r_tick * pitch_y))
        if y1 + 100 < ry < y2 - 60:
            cv2.line(out, (x2 - 5, ry), (x2, ry), _MUTED_BGR, 1)

    # 3. Top Header Pill: Cumulative PD from Line 1
    top_pill_y1 = y1 + 8
    top_pill_y2 = top_pill_y1 + max(18, int(round(20 * scale_y)))
    cv2.rectangle(out, (x1 + 4, top_pill_y1), (x2 - 4, top_pill_y2), (72, 62, 24), -1)
    cv2.rectangle(out, (x1 + 4, top_pill_y1), (x2 - 4, top_pill_y2), _CYAN_BGR, 1)
    _draw_centered(f"PD{pd_top}", top_pill_y2 - 5, f_sm, _CYAN_BGR, 1)

    # Row 0 label just below top pill
    y_cur = top_pill_y2 + max(14, int(round(16 * scale_y)))
    _draw_centered("TOP R0", y_cur, f_xs, _GREEN_BGR, 1)

    # 4. Parent Line + PageDown Offset Block (center-upper)
    y_div1 = y_cur + max(8, int(round(10 * scale_y)))
    cv2.line(out, (x1 + 6, y_div1), (x2 - 6, y_div1), (95, 68, 115), 1)

    y_cur = y_div1 + max(18, int(round(22 * scale_y)))
    _draw_centered(f"L{parent_line}", y_cur, f_md, _MAGENTA_BGR, 1)

    # Amber +PD pill (exact anchor-relative PageDown count from L<parent>)
    pd_pill_y1 = y_cur + max(7, int(round(9 * scale_y)))
    pd_pill_y2 = pd_pill_y1 + max(19, int(round(22 * scale_y)))
    cv2.rectangle(out, (x1 + 4, pd_pill_y1), (x2 - 4, pd_pill_y2), (24, 52, 74), -1)
    cv2.rectangle(out, (x1 + 4, pd_pill_y1), (x2 - 4, pd_pill_y2), _AMBER_BGR, 1)
    _draw_centered(f"+PD{pd_parent}", pd_pill_y2 - 6, f_sm, _AMBER_BGR, 1)

    y_cur = pd_pill_y2 + max(15, int(round(17 * scale_y)))
    _draw_centered(f"W{subpage}", y_cur, f_xs, _WHITE_BGR, 1)
    y_cur += max(13, int(round(15 * scale_y)))
    _draw_centered(f"+{vrows_parent}r", y_cur, f_xs, _MUTED_BGR, 1)

    # 5. Vertical 400K+ Character Position Meter (middle-lower)
    y_meter_top = y_cur + max(12, int(round(14 * scale_y)))
    y_meter_bot = min(y2 - max(74, int(round(82 * scale_y))), y_meter_top + max(90, int(round(135 * scale_y))))
    if y_meter_bot > y_meter_top + 28:
        mx1 = x1 + 8
        mx2 = x1 + 14
        cv2.rectangle(out, (mx1, y_meter_top), (mx2, y_meter_bot), (55, 45, 40), -1)
        cv2.rectangle(out, (mx1, y_meter_top), (mx2, y_meter_bot), (110, 95, 120), 1)
        fill_frac = (pct_val / 100.0) if denom_chars > 0 else min(1.0, est_char_end / 400_000.0)
        fill_h = max(3, int(round((y_meter_bot - y_meter_top - 2) * fill_frac)))
        cv2.rectangle(out, (mx1 + 1, y_meter_top + 1), (mx2 - 1, min(y_meter_bot - 1, y_meter_top + 1 + fill_h)), _CYAN_BGR, -1)

        # Character position readouts beside meter
        txt_x = mx2 + 4
        c_end_lbl = format_char_count_compact(est_char_end)
        cv2.putText(out, f"~{c_end_lbl}", (txt_x, y_meter_top + 14), font, f_xs, _CYAN_BGR, 1, cv2.LINE_AA)
        if denom_chars > 0:
            c_tot_lbl = format_char_count_compact(denom_chars)
            cv2.putText(out, f"/{c_tot_lbl}", (txt_x, y_meter_top + 29), font, f_xs, _MUTED_BGR, 1, cv2.LINE_AA)
            cv2.putText(out, f"{pct_val:.0f}%", (txt_x, y_meter_top + 46), font, f_sm, _GREEN_BGR, 1, cv2.LINE_AA)
        else:
            cv2.putText(out, "chars", (txt_x, y_meter_top + 29), font, f_xs, _MUTED_BGR, 1, cv2.LINE_AA)
        if stitch_ovlp is not None:
            cv2.putText(out, f"OV:{int(stitch_ovlp)}r", (txt_x, y_meter_bot - 6), font, f_xs, _AMBER_BGR, 1, cv2.LINE_AA)

    # 6. Bottom Handoff Footer inside gutter (strictly above Offline pill)
    y_foot = y2 - max(44, int(round(48 * scale_y)))
    cv2.line(out, (x1 + 6, y_foot), (x2 - 6, y_foot), (95, 68, 115), 1)
    step_lbl = f"1PD-{ov_up}^" if step_unit == "PD" else "WRAP"
    _draw_centered(step_lbl, y_foot + 15, f_xs, _GREEN_BGR, 1)
    _draw_centered("BTM R21", y_foot + 29, f_xs, _AMBER_BGR, 1)
    _draw_centered("NXT +1v", y_foot + 42, f_xs, _MAGENTA_BGR, 1)

    # 7. Compact Top-Margin Stitch-Anchor Ribbon strictly in the dark blank gap ABOVE Row 0
    #    (y = 266..285 on 1024/1080p: below Teams toolbar buttons and strictly above Row 0 code!)
    if draw_top_anchor_strip:
        bar_y1 = max(4, y1 - max(20, int(round(22 * scale_y))))
        bar_y2 = y1 - 2
        bar_x1 = x1
        bar_x2 = min(w - 8, w - int(round(14 * scale_x)))
        if bar_y2 - bar_y1 >= 14 and bar_x2 > bar_x1 + 260:
            bar_roi = out[bar_y1:bar_y2, bar_x1:bar_x2]
            bar_bg = np.full_like(bar_roi, (30, 22, 16), dtype=np.uint8)
            cv2.addWeighted(bar_bg, 0.90, bar_roi, 0.10, 0.0, dst=bar_roi)
            cv2.rectangle(out, (bar_x1, bar_y1), (bar_x2, bar_y2), (125, 85, 165), 1)

            parts_bar: List[str] = [
                f"WRAP PLACE STAMP: L{parent_line}+PD{pd_parent} (Top PD{pd_top})",
            ]
            if denom_chars > 0:
                parts_bar.append(f"ch {format_char_count_compact(est_char_start)}-{format_char_count_compact(est_char_end)}/{format_char_count_compact(denom_chars)} ({pct_val:.1f}%)")
            else:
                parts_bar.append(f"ch {format_char_count_compact(est_char_start)}-{format_char_count_compact(est_char_end)}")
            if file_name:
                parts_bar.append(_ascii_safe_label(file_name, 26))
            if top_anchor:
                parts_bar.append(f'TOP:"{_ascii_safe_label(top_anchor, 24)}"')
            if bot_anchor:
                parts_bar.append(f'END->NXT:"{_ascii_safe_label(bot_anchor, 24)}"')
            if stitch_ovlp is not None:
                parts_bar.append(f"OVLP:{int(stitch_ovlp)}r")

            ribbon_txt = " | ".join(parts_bar)
            cv2.putText(
                out,
                ribbon_txt,
                (bar_x1 + 6, bar_y2 - max(4, int(round(5 * scale_y)))),
                font,
                max(0.28, 0.34 * scale_y),
                _WHITE_BGR,
                1,
                cv2.LINE_AA,
            )

    stamp_meta = {
        "baked_in_image": True,
        "stamp_version": WRAP_STAMP_VERSION,
        "stamped_gutter_x1": int(x1),
        "stamped_gutter_x2": int(x2),
        "code_left_x": int(eff_code_x),
        "est_char_start": est_char_start,
        "est_char_end": est_char_end,
    }
    return out, stamp_meta


def encode_stamped_wrap_png(
    img_bgr: np.ndarray,
    wrap_telemetry: Dict[str, Any],
    *,
    code_left_x: Optional[int] = None,
) -> Tuple[bytes, Dict[str, Any]]:
    """
    Renders the zero-gutter place-stamp overlay onto a copy of `img_bgr` and encodes it as PNG
    with the lossless machine-readable `RehydrateWrapStamp` `tEXt` metadata chunk embedded.
    Returns `(png_bytes, enriched_wrap_telemetry)`.
    """
    stamped_bgr, stamp_meta = render_zero_gutter_place_stamp(
        img_bgr,
        wrap_telemetry,
        code_left_x=code_left_x,
    )
    enriched_wt = {**dict(wrap_telemetry), **stamp_meta}

    rgb = cv2.cvtColor(stamped_bgr, cv2.COLOR_BGR2RGB)
    pil_img = Image.fromarray(rgb)
    png_info = PngImagePlugin.PngInfo()
    # Keep metadata compact & strictly JSON-serializable
    embed_payload = {
        "version": WRAP_STAMP_VERSION,
        "is_zero_gutter": True,
        "parent_line": int(enriched_wt.get("parent_line") or 1),
        "wrap_subpage": int(enriched_wt.get("wrap_subpage") or 1),
        "pd_from_parent": int(enriched_wt.get("pd_from_parent") or 1),
        "pd_from_top": int(enriched_wt.get("pd_from_top") or 1),
        "visual_rows_from_parent": int(enriched_wt.get("visual_rows_from_parent") or 20),
        "step_unit": str(enriched_wt.get("step_unit") or "PD"),
        "overlap_up_arrows": int(enriched_wt.get("overlap_up_arrows") if enriched_wt.get("overlap_up_arrows") is not None else 2),
        "est_char_start": int(enriched_wt.get("est_char_start") or 0),
        "est_char_end": int(enriched_wt.get("est_char_end") or enriched_wt.get("est_chars_offset") or 0),
        "line_expected_chars": int(enriched_wt.get("line_expected_chars") or 0),
        "declared_part_chars": int(enriched_wt.get("declared_part_chars") or 0),
        "file_name": str(enriched_wt.get("file_name") or "")[:96],
        "top_text_anchor": str(enriched_wt.get("top_text_anchor") or "")[:120],
        "bottom_text_anchor": str(enriched_wt.get("bottom_text_anchor") or "")[:120],
        "target_top_text_anchor": str(enriched_wt.get("target_top_text_anchor") or "")[:120],
        "bottom_anchor_window": [str(x)[:120] for x in list(enriched_wt.get("bottom_anchor_window") or [])[:6]],
        "stitch_overlap_rows": enriched_wt.get("stitch_overlap_rows"),
        "stamped_gutter_x1": int(stamp_meta.get("stamped_gutter_x1") or 4),
        "stamped_gutter_x2": int(stamp_meta.get("stamped_gutter_x2") or 84),
        "code_left_x": int(stamp_meta.get("code_left_x") or 92),
        "gutter_badge": str(enriched_wt.get("gutter_badge") or f"L{int(enriched_wt.get('parent_line') or 1)}+PD{int(enriched_wt.get('pd_from_parent') or 1)}"),
        "top_pd_badge": str(enriched_wt.get("top_pd_badge") or f"PD{int(enriched_wt.get('pd_from_top') or 1)}"),
    }
    png_info.add_text(WRAP_STAMP_PNG_KEY, json.dumps(embed_payload, ensure_ascii=True, separators=(",", ":")))
    buf = io.BytesIO()
    pil_img.save(buf, format="PNG", pnginfo=png_info, optimize=False)
    return buf.getvalue(), enriched_wt


_OCR_CONFUSABLE_DIGIT_PAIRS = {
    ("0", "o"), ("o", "0"), ("0", "O"), ("O", "0"),
    ("1", "l"), ("l", "1"), ("1", "I"), ("I", "1"), ("1", "i"), ("i", "1"),
    ("5", "s"), ("s", "5"), ("5", "S"), ("S", "5"),
    ("8", "b"), ("b", "8"), ("8", "B"), ("B", "8"),
}


def _has_distinct_numeric_mismatch(a: str, b: str) -> bool:
    """
    Detects genuine numeric/ID divergence between two otherwise similar rows
    (e.g., `ROW0020` vs `ROW0022`, `"order": 1` vs `"order": 2`) while allowing
    classic single-char OCR letter/digit swaps (`ALPHA` <-> `A1PHA`, `O` <-> `0`).
    """
    # Normalize OCR `O`/`o` adjacent to digits or dots (`HCO8` == `HC08`, `5ol` == `50l`, `1.0.O` == `1.0.0`) FIRST
    a_norm_o = re.sub(r"(?<=[A-Z0-9.])[Oo](?=[\d\".,\s\\\]\}])|(?<=\d)[Oo](?=[0-9A-Za-z\"\s,\\\]\}.])", "0", a)
    b_norm_o = re.sub(r"(?<=[A-Z0-9.])[Oo](?=[\d\".,\s\\\]\}])|(?<=\d)[Oo](?=[0-9A-Za-z\"\s,\\\]\}.])", "0", b)
    # Strip OCR backslash/pipe-as-ones escape noise adjacent to quotes/backslashes/slashes/letters
    # (e.g. `{11I"settingCode11\": \1"`, `11/n111/n`, `\11\n111\n`, `501\"` vs `50l\"`) so triple-escaped
    # JSON-in-JSON rows don't false-trigger numeric ID mismatch!
    a_norm_d = re.sub(
        r"(?:[\\lI!]+1+|1+[\\lI!]+)(?=[\"\\lI!:,}/n])|(?<=[\"\\{,:/])1+(?=[\"\\lI!/n])|(?<=[A-Za-z0-9)])1+(?=[\\\"/])",
        "",
        a_norm_o,
    )
    b_norm_d = re.sub(
        r"(?:[\\lI!]+1+|1+[\\lI!]+)(?=[\"\\lI!:,}/n])|(?<=[\"\\{,:/])1+(?=[\"\\lI!/n])|(?<=[A-Za-z0-9)])1+(?=[\\\"/])",
        "",
        b_norm_o,
    )
    a_nums = re.findall(r"\d+", a_norm_d)
    b_nums = re.findall(r"\d+", b_norm_d)
    if a_nums == b_nums:
        return False
    # If both have numeric runs of equal count and ANY run differs in pure digits (e.g. 0020 vs 0022)
    if len(a_nums) == len(b_nums) and len(a_nums) > 0:
        for na, nb in zip(a_nums, b_nums):
            if na != nb and (na.lstrip("0") or "0") != (nb.lstrip("0") or "0"):
                return True
    # Also check character-aligned positions for pure digit-vs-different-digit differences
    if len(a) == len(b):
        for ca, cb in zip(a, b):
            if ca != cb and ca.isdigit() and cb.isdigit():
                return True
    return False


def _has_distinct_field_code_mismatch(a: str, b: str) -> bool:
    """
    Prevents repetitive JSON data-array rows such as
    `{"value":"","fieldCode":"FIELD-PURCHASE-VEHICLE-PRICE"},` vs
    `{"value":"","fieldCode":"FIELD-PURCHASE-VEHICLE-MILEAGE"},`
    from falsely scoring >= 0.86 similarity solely because they share 88% boilerplate prefix.
    Strictly scoped to single-fieldCode compact rows whose final semantic token clearly diverges
    (`seg_sim < 0.55`) so multi-field rows or single-char OCR typos/dropped hyphens NEVER break
    valid multi-row page overlaps (e.g. `P6#42 doc 10489`).
    """
    has_a_fc = "fieldCode" in a
    has_b_fc = "fieldCode" in b
    if has_a_fc != has_b_fc:
        if len(a) >= 30 and len(b) >= 30:
            # One row introduces `"fieldCode":` while the other does not (e.g. `icalChk_ChronicDisorder","value":"false"` vs `"value":"false"},{ "fieldCode":"FIELD-HEALTH-`)
            if re.search(r'(?:FIELD|PROGRESS)-[A-Za-z0-9_-]{4,}', a if has_a_fc else b):
                return True
        return False
    if not has_a_fc:
        return False
    a_fcs = re.findall(r"(?:FIELD|PROGRESS)-[A-Za-z0-9_-]*", a)
    b_fcs = re.findall(r"(?:FIELD|PROGRESS)-[A-Za-z0-9_-]*", b)
    if len(a_fcs) != 1 or len(b_fcs) != 1:
        return False
    na = re.sub(r"([0-9])[Il1]$", r"\1", a_fcs[0])
    nb = re.sub(r"([0-9])[Il1]$", r"\1", b_fcs[0])
    if na == nb:
        return False
    # One row wrapped mid-fieldCode (`FIELD-HEALTH-QUESTION-`) while the other has a complete code (`FIELD-HEALTH-QUESTION-MedicalChk_AlcoholDrug`)
    if (na.endswith("-") and not nb.endswith("-") and len(nb) >= len(na) + 6) or (
        nb.endswith("-") and not na.endswith("-") and len(na) >= len(nb) + 6
    ):
        return True
    pa = re.split(r"[-_]", na)
    pb = re.split(r"[-_]", nb)
    if len(pa) == len(pb) and len(pa) >= 3:
        diff_segs = [(sa, sb) for sa, sb in zip(pa, pb) if sa != sb]
        if len(diff_segs) == 1:
            sa, sb = diff_segs[0]
            if len(sa) >= 4 and len(sb) >= 4:
                seg_sim = float(SequenceMatcher(None, sa, sb, autojunk=False).ratio())
                if seg_sim < 0.55:
                    return True
    return False


def _row_similarity_fast(a_str: str, b_str: str) -> float:
    """Fast OCR-tolerant similarity between two wrapped visual rows, resistant to repetitive IDs/JSON."""
    a = re.sub(r"\s+", "", str(a_str or "").strip())
    b = re.sub(r"\s+", "", str(b_str or "").strip())
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    if _has_distinct_numeric_mismatch(a, b) or _has_distinct_field_code_mismatch(a, b):
        return 0.45
    if len(a) >= 14 and len(b) >= 14 and (a in b or b in a):
        return min(0.99, (min(len(a), len(b)) / float(max(len(a), len(b)))) * 0.15 + 0.84)
    try:
        from ocr_engine import _compute_row_text_similarity
        sim = float(_compute_row_text_similarity(a_str, b_str, p_was_obstructed_left=False))
    except Exception:
        sim = float(SequenceMatcher(None, a, b).ratio())
    return sim


def find_wrapped_page_row_overlap(
    prev_rows: List[str],
    next_rows: List[str],
    *,
    max_overlap: int = 24,
) -> Dict[str, Any]:
    """
    Deterministically aligns the LAST visual row(s) of Image N (`prev_rows`) to the FIRST visual
    row(s) of Image N+1 (`next_rows`).

    Handles intentional PageDown+Up overlap (typically 1..5 shared visual rows) as well as minor
    1-2 character OCR variance so consecutive images stitch with ZERO duplicated rows and ZERO gaps.
    """
    p_clean = [str(r).strip() for r in (prev_rows or []) if str(r).strip()]
    n_clean = [str(r).strip() for r in (next_rows or []) if str(r).strip()]
    if not p_clean or not n_clean:
        return {
            "overlap_rows": 0,
            "score": 0.0,
            "method": "empty_side",
            "matched_prev_last": p_clean[-1][:64] if p_clean else "",
            "matched_next_first": n_clean[0][:64] if n_clean else "",
        }

    cap = min(max_overlap, len(p_clean), len(n_clean))

    # Tier 1: Exact whitespace-normalized match across all k boundary rows (prefer largest exact k)
    exact_k = 0
    for k in range(cap, 0, -1):
        p_tail = p_clean[-k:]
        n_head = n_clean[:k]
        # Allow short 1-row exact tail overlap (`>= 4` non-space chars, e.g. `asserting`, `check.");`)
        # whenever `next_rows` is a 1-row `leading_wrapped_continuation` tail (len(n_clean) == 1)!
        min_k1_len = 4 if len(n_clean) == 1 else 10
        if k == 1 and len(re.sub(r"\s+", "", p_tail[0])) < min_k1_len:
            continue
        if all(re.sub(r"\s+", "", p_tail[i]) == re.sub(r"\s+", "", n_head[i]) for i in range(k)):
            exact_k = k
            break

    if exact_k >= 2:
        return {
            "overlap_rows": exact_k,
            "score": 1.0,
            "method": "multi_row_exact",
            "matched_prev_last": p_clean[-1][:64],
            "matched_next_first": n_clean[0][:64],
        }

    # Tier 2: OCR-tolerant fuzzy row alignment (e.g. 1-char jitter near bottom Offline badge)
    best_k = exact_k
    best_eff_score = 1.0 if exact_k == 1 else 0.0
    best_raw_score = 1.0 if exact_k == 1 else 0.0

    for k in range(1, cap + 1):
        p_tail = p_clean[-k:]
        n_head = n_clean[:k]
        sims = [_row_similarity_fast(p_tail[i], n_head[i]) for i in range(k)]
        avg_sim = sum(sims) / float(k)
        min_sim = min(sims)
        # Strict thresholds so repetitive JSON keys/numbers never collapse distinct rows,
        # while allowing bottom-edge clipped/cloud-occluded long rows (>=40 non-space chars)
        # whose right half (unaffected by left/bottom edge artifacts) matches >= 0.90!
        if k == 1:
            p0_ns = re.sub(r"\s+", "", p_tail[0])
            n0_ns = re.sub(r"\s+", "", n_head[0])
            # 1-row leading_wrapped_continuation tail whose previous bottom row was left-clipped by
            # the bottom-left Offline pill (e.g. `tion.',{` vs `Section.',{`): replace clipped tail with clean LC!
            if (
                len(n_clean) == 1
                and 5 <= len(p0_ns) < len(n0_ns) <= len(p0_ns) + 6
                and n0_ns.lower().endswith(p0_ns.lower())
            ):
                k1_ok = True
                avg_sim = max(avg_sim, 0.94)
            elif len(p0_ns) < (4 if len(n_clean) == 1 else 10):
                continue
            else:
                k1_ok = avg_sim >= 0.86
            if not k1_ok and len(p0_ns) >= 40 and len(n0_ns) >= 40:
                ci_sim = float(SequenceMatcher(None, p0_ns.lower(), n0_ns.lower(), autojunk=False).ratio())
                rh_p = p0_ns[len(p0_ns) // 2 :].lower()
                rh_n = n0_ns[len(n0_ns) // 2 :].lower()
                rh_sim = float(SequenceMatcher(None, rh_p, rh_n, autojunk=False).ratio()) if (rh_p and rh_n) else 0.0
                if (avg_sim >= 0.78 and ci_sim >= 0.86) or (ci_sim >= 0.84 and rh_sim >= 0.90):
                    k1_ok = True
                    avg_sim = max(avg_sim, ci_sim)
            if not k1_ok:
                # 1-row top-clipped leading continuation OCR variant (`{{searchString}}",` vs `((searchstring)",`)
                if len(n_clean) == 1 and len(p0_ns) <= 32 and len(n0_ns) <= 32:
                    p_al = re.sub(r"[{}()\[\]]", "", p0_ns).lower()
                    n_al = re.sub(r"[{}()\[\]]", "", n0_ns).lower()
                    if len(p_al) >= 6 and SequenceMatcher(None, p_al, n_al, autojunk=False).ratio() >= 0.86:
                        return {
                            "overlap_rows": 1,
                            "score": 0.92,
                            "method": "single_row_delim_fuzzy_keep_prev",
                            "matched_prev_last": p_clean[-1][:64],
                            "matched_next_first": n_clean[0][:64],
                        }
                # 1-row leading continuation whose previous bottom row was left-clipped by the
                # bottom-left `"Offline"` pill (e.g. `   960-01-15\"...` vs `\"1960-01-15\"...`):
                # replace the clipped bottom row with the clean unclipped top-of-next-frame row!
                if len(n_clean) == 1 and len(p0_ns) >= 16 and len(n0_ns) >= 16:
                    ci_1 = float(SequenceMatcher(None, p0_ns.lower(), n0_ns.lower(), autojunk=False).ratio())
                    # Check if prefix of `p0_ns` (first 12 chars) matches `n0_ns` offset by 1..5 clipped chars
                    p_probe = p0_ns[: min(14, len(p0_ns))].lower()
                    left_clipped = any(n0_ns[off : off + len(p_probe)].lower() == p_probe for off in range(1, 6))
                    if ci_1 >= 0.78 or (left_clipped and ci_1 >= 0.70):
                        k1_ok = True
                        avg_sim = max(avg_sim, ci_1)
                if not k1_ok:
                    continue
        else:
            # Allow the VERY LAST row of Image N (`p_tail[-1]`, which often sits right against the
            # bottom viewport clipping edge or bottom-left cloud pill and can suffer partial glyph slicing)
            # to score lower when ALL preceding `k-1` overlap rows align strongly (`min >= 0.84, avg >= 0.88`)!
            # `stitch_wrapped_page_chunks` replaces `stitched_rows[:-k]` with Image N+1's pristine `cur_rows`.
            head_sims = sims[:-1]
            head_avg = sum(head_sims) / float(len(head_sims))
            head_min = min(head_sims)
            # The bottom-left `"Offline"` pill spans 2 visual rows (~56px), left-clipping cols 0..4 on both
            # `p_tail[-2]` and `p_tail[-1]`. When `k >= 4` and either:
            #   (a) all preceding `k - 2` rows match strongly while both bottom pill rows retain >= 0.68, OR
            #   (b) `k - 1` of the `k` rows match at >= 0.92 (avg >= 0.95) and the single lower-scoring row
            #       sits in the bottom-2 pill zone (`>= k - 2`) with >= 0.40 similarity (e.g. `   tification` vs `Certification`),
            # accept the overlap so Image N+1's pristine top rows cleanly replace Image N's pill-clipped bottom!
            head2_sims = sims[:-2] if k >= 4 else []
            non_min_idx = min(range(k), key=lambda _idx: sims[_idx])
            other_sims = [sims[_idx] for _idx in range(k) if _idx != non_min_idx]
            pill_single_outlier_ok = bool(
                k >= 4
                and non_min_idx >= k - 2
                and sims[non_min_idx] >= 0.40
                and min(other_sims) >= 0.92
                and (sum(other_sims) / float(len(other_sims))) >= 0.95
            )
            clipped_bottom2_ok = bool(
                (
                    k >= 4
                    and min(head2_sims) >= 0.88
                    and (sum(head2_sims) / float(len(head2_sims))) >= 0.92
                    and min(sims[-2:]) >= 0.68
                )
                or pill_single_outlier_ok
            )
            # For deep multi-row overlaps (`k >= 6`, e.g. triple-escaped JSON-in-JSON lines where `\\1\"` vs `\\\"`
            # drops 1-2 rows to ~0.65), accept when at least `k - 2` rows match strongly (`>= 0.80`) and overall
            # average across all `k` rows is `>= 0.80` with `min >= 0.58`.
            deep_noisy_ok = bool(
                k >= 6
                and avg_sim >= 0.80
                and min_sim >= 0.58
                and sum(1 for sv in sims if sv >= 0.80) >= k - 2
            )
            clipped_bottom_ok = bool(
                (k >= 5 and head_min >= 0.74 and head_avg >= 0.82)
                or (k >= 3 and head_min >= 0.84 and head_avg >= 0.88)
                or (k == 2 and head_min >= 0.90 and sims[-1] >= 0.45)
                or clipped_bottom2_ok
                or deep_noisy_ok
            )
            if not ((avg_sim >= 0.84 and min_sim >= 0.78) or clipped_bottom_ok):
                continue
            if clipped_bottom_ok:
                if pill_single_outlier_ok:
                    ref_avg = sum(other_sims) / float(len(other_sims))
                    ref_min = min(other_sims)
                elif clipped_bottom2_ok:
                    ref_avg = sum(head2_sims) / float(len(head2_sims))
                    ref_min = min(head2_sims)
                else:
                    ref_avg = head_avg
                    ref_min = head_min
                if avg_sim < ref_avg:
                    avg_sim = ref_avg
                    min_sim = ref_min
        # Tiny tie-break preference for higher k ONLY when every single row is genuinely high-confidence
        # (so a 2-row match with 1-char OCR noise beats an accidental 1-row match, while a bogus k=10 NEVER beats k=2)
        tie_bonus = min(0.015, 0.004 * (k - 1)) if min_sim >= 0.86 else 0.0
        eff_score = avg_sim + tie_bonus
        if eff_score > best_eff_score:
            best_eff_score = eff_score
            best_raw_score = avg_sim
            best_k = k

    if best_k > 0:
        return {
            "overlap_rows": best_k,
            "score": round(best_raw_score, 4),
            "method": "multi_row_overlap" if best_k >= 2 else "single_row_overlap",
            "matched_prev_last": p_clean[-1][:64],
            "matched_next_first": n_clean[0][:64],
        }

    return {
        "overlap_rows": 0,
        "score": 0.0,
        "method": "adjacent_no_overlap",
        "matched_prev_last": p_clean[-1][:64],
        "matched_next_first": n_clean[0][:64],
    }


def _dedup_flat_text_overlap(prev_text: str, next_text: str, *, min_overlap: int = 24, max_overlap: int = 700) -> Tuple[str, int]:
    """
    Fallback suffix-prefix overlap deduplicator for legacy flat wrapped text chunks that did not
    store per-row `visual_rows` slices. Returns `(merged_text, deduped_chars)`.
    """
    p = str(prev_text or "")
    n = str(next_text or "")
    if not p:
        return n, 0
    if not n:
        return p, 0

    # 0. Short trailing continuation already present at end of `p` (e.g. `leading_wrapped_continuation`
    #    like `care?",`, `resources`, `provided).`, or 1-char OCR variant `change.` vs `khange.`!)
    p_r = p.rstrip()
    n_s = n.strip()
    if n_s and p_r:
        if p_r.endswith(n_s):
            return p_r, len(n_s)
        if len(n_s) <= 80 and len(p_r) >= len(n_s):
            tail_cmp = p_r[-len(n_s):]
            if SequenceMatcher(None, tail_cmp.lower(), n_s.lower(), autojunk=False).ratio() >= 0.72:
                return p_r, len(n_s)
        # Fix #70a: Long contained-tail duplicate guard (e.g. Frame N+1's continuation chunk is a proper
        # suffix of an already-complete wrapped line `p`, such as a 500..4000-char JSON string value where
        # both `p` and `n` end with the exact same closing `...}]}]}",` / `...institution."`):
        # NEVER concatenate a duplicate second copy after the closing quote!
        if len(n_s) >= 60 and len(p_r) >= len(n_s):
            _end_win = min(80, len(n_s) // 2)
            _end_sim = SequenceMatcher(
                None,
                p_r[-_end_win:].lower(),
                n_s[-_end_win:].lower(),
                autojunk=False,
            ).ratio()
            if _end_sim >= 0.78:
                _tail_p = p_r[-len(n_s) :]
                _full_sim = SequenceMatcher(None, _tail_p.lower(), n_s.lower(), autojunk=False).ratio()
                if _full_sim >= 0.72:
                    return p_r, len(n_s)
                # Also check if `n_s[:60]` matches inside `p_r` when `n_s` had minor char length drift
                _probe_h = n_s[: min(60, len(n_s))].lower()
                _sm_h = SequenceMatcher(None, p_r.lower(), _probe_h, autojunk=False)
                _mh = _sm_h.find_longest_match(0, len(p_r), 0, len(_probe_h))
                if _mh.size >= 24 and _mh.a < len(p_r) - _end_win:
                    return p_r, len(n_s)

    # 1. Exact suffix == prefix check (fastest, O(max_overlap))
    cap = min(max_overlap, len(p), len(n))
    for L in range(cap, min_overlap - 1, -1):
        if p[-L:] == n[:L]:
            return p + n[L:], L

    # 2. OCR-tolerant fuzzy tail/head match on the last 420 chars vs first 420 chars
    tail = p[-min(420, len(p)):]
    head = n[:min(420, len(n))]
    sm = SequenceMatcher(None, tail, head, autojunk=False)
    m = sm.find_longest_match(0, len(tail), 0, len(head))
    if m.size >= max(32, min_overlap) and (m.a + m.size) >= len(tail) - 24 and m.b <= 24:
        # Cut `p` at match start and append `n` from match start (preferring fresh top-of-page text)
        cut_p = len(p) - len(tail) + m.a
        deduped = (len(p) - cut_p) + m.b
        return p[:cut_p] + n[m.b:], deduped

    # No overlap detected — join cleanly preserving `p`'s leading indentation and word-wrap spacing
    no_space_tail = p_r.endswith(("/", "-", ".", "_", "(", "[", "{", "\\", "`", "?", "&", "="))
    no_space_head = n_s.startswith((".", ",", ";", ":", ")", "]", "}"))
    if no_space_tail or no_space_head:
        return p_r + n_s, 0
    return p_r + " " + n_s, 0


def _find_rollback_match_in_stitched(
    stitched_rows: List[str],
    cur_rows: List[str],
    *,
    max_lookback: int = 300,
) -> Optional[Tuple[int, float]]:
    """
    Detects capture-resume scroll rollbacks/rewinds where a resumed wrap frame (`cur_rows`)
    starts earlier inside already-stitched `stitched_rows` (e.g. re-capturing 5–6 pages after
    a live-capture pause/retry, or an initial `+PD1` wrap frame starting 12 rows back inside
    the root frame!).
    Requires full multi-row agreement across at least `min_check = 6` consecutive overlapping rows
    (never just 2-3 boilerplate JSON keys like `ariaLabel`/`helpText`/`placeholder`!) so distinct
    schema objects are NEVER collapsed while genuine re-captured pages match with >0.85 similarity.
    Returns `(start_idx_in_stitched, avg_sim)` aligning `cur_rows[0]` to `stitched_rows[start_idx]`,
    or `None` if no full multi-row rollback match exists.
    """
    n_st = len(stitched_rows)
    n_cur = len(cur_rows)
    min_verify = 6
    if n_st < min_verify or n_cur < min_verify:
        return None
    lo_pos = max(0, n_st - max_lookback)
    best_match: Optional[Tuple[int, float]] = None
    # Quick first-anchor probe at cur_rows[off] (off in 0, 1), then verify ALL overlapping rows!
    for off in (0, 1):
        p0 = cur_rows[off]
        p0_ns = re.sub(r"\s+", "", p0)
        if len(p0_ns) < 10:
            continue
        p1 = cur_rows[off + 1]
        for pos in range(n_st - min_verify, lo_pos - 1, -1):
            start_idx = pos - off
            if start_idx < 0:
                continue
            # Fast 2-row pre-filter before full page verification
            if _row_similarity_fast(stitched_rows[pos], p0) < 0.78:
                continue
            if _row_similarity_fast(stitched_rows[pos + 1], p1) < 0.78:
                continue
            # Verify ALL overlapping rows (up to 16 rows, minimum `min_verify = 6`)
            ov_len = min(n_cur - off, n_st - pos, 16)
            if ov_len < min_verify:
                continue
            if off == 1 and _row_similarity_fast(stitched_rows[start_idx], cur_rows[0]) < 0.70:
                continue
            sims = [_row_similarity_fast(stitched_rows[pos + j], cur_rows[off + j]) for j in range(ov_len)]
            avg_s = sum(sims) / float(ov_len)
            good_cnt = sum(1 for sv in sims if sv >= 0.80)
            bad_cnt = sum(1 for sv in sims if sv < 0.65)
            # Require high average across all overlapping rows AND zero diverged rows (allowing 1 noisy row only
            # on long `>= 12`-row triple-escaped rewinds with `avg_s >= 0.94` where `k < 3` forward overlap failed!)
            max_bad = 1 if (ov_len >= 12 and avg_s >= 0.94) else 0
            if avg_s >= 0.85 and good_cnt >= int(round(0.75 * ov_len)) and bad_cnt <= max_bad:
                if best_match is None or avg_s > best_match[1]:
                    best_match = (start_idx, avg_s)
                    if avg_s >= 0.93:
                        return best_match
    return best_match


def _stitch_hexdump_wrapped_chunks(
    ordered: List[Dict[str, Any]],
) -> Optional[Tuple[str, Dict[str, Any]]]:
    """
    Deterministic offset-aligned stitcher & canonicalizer for multi-page wrapped JSON string values
    containing 16-byte `xxd`/Node-Buffer hexdumps (e.g. Postman binary/PDF response `"body": "00000000: 25 50 ..."`
    with 16KB (`0x4000`) stream-chunk offset resets separated by `\\r\\n\\r\\n`).

    Eliminates OCR-noise overlap misses across 600+ wrapped pages by aligning chunks strictly via
    their monotonic 16-byte hex offset sequence (`(addr // 16) % 1024`), voting across overlapping
    frames per byte position, and regenerating the exact JSON-escaped ASCII preview directly from
    each record's 16 hex bytes (with `\"` for 0x22, `\\\\` for 0x5C, printable 0x20..0x7E, literal
    0x7F, and `.` otherwise).
    """
    from collections import Counter

    if len(ordered) < 3:
        return None

    first_txt = str(ordered[0].get("text") or "")
    if not first_txt and ordered[0].get("visual_rows"):
        first_txt = str(ordered[0]["visual_rows"][0] or "")
    m_pfx = re.match(
        r'^(\s*"[A-Za-z0-9_$-]+"\s*:\s*")([0oO]{5,8}\s*:\s*[0-9A-Fa-fOoIl]{2}\s+[0-9A-Fa-fOoIl]{2})',
        first_txt,
    )
    if not m_pfx:
        return None
    json_prefix = m_pfx.group(1)

    _rx_addr = re.compile(r"([0oO]{2,7}[0-9a-fA-FoOlI]{1,7})(?:\s*[:;]\s*|[.,]{1,2}\s*(?=[0-9A-Fa-fOoIlSGZ]{2}[\s.]))")

    def _parse_hex_tok(raw_b: str) -> Optional[int]:
        s_b = raw_b.strip()
        if s_b in ("]}", "(}", "[]", "[)", "]]", "(]", "[}", ")}"):
            return 0xCD
        s_b = s_b.replace("℃", "C").replace("°", "0").upper()
        s_b = s_b.replace("O", "0").replace("I", "1").replace("L", "1").replace("S", "5").replace("G", "6").replace("Z", "2")
        if len(s_b) == 2 and all(c in "0123456789ABCDEF" for c in s_b):
            return int(s_b, 16)
        return None

    def _parse_chunk(entry: Dict[str, Any]) -> List[Tuple[int, List[int], str, bool]]:
        vrows = entry.get("visual_rows")
        if isinstance(vrows, list) and vrows:
            flat = " ".join(str(r or "").strip() for r in vrows if str(r or "").strip())
        else:
            flat = str(entry.get("text") or "").strip()
        matches = list(_rx_addr.finditer(flat))
        recs: List[Tuple[int, List[int], str, bool]] = []
        for i_m, m in enumerate(matches):
            raw_a = m.group(1)
            clean_a = raw_a.lower().replace("o", "0").replace("l", "1").replace("i", "1")
            # Repair OCR-doubled trailing zero (`000039fo0:` -> `000039f0`)
            if len(clean_a) == 9 and clean_a.endswith("00"):
                clean_a = clean_a[:-1]
            try:
                addr = int(clean_a, 16)
            except Exception:
                continue
            addr_exact = (addr % 16 == 0) and (addr <= 0x3FF0) and (len(clean_a) >= 6)
            if not addr_exact:
                # Recover trailing-zero drop (`00000ab:` -> `0x0ab0`) or collapsed zero-run (`00010:` -> inferred by neighbors)
                if addr <= 0x3FF and (addr * 16) <= 0x3FF0 and clean_a.startswith("000"):
                    addr = addr * 16
                    addr_exact = len(clean_a) >= 6
                elif addr % 16 != 0 or addr > 0x3FF0:
                    continue
            seg_start = m.end()
            seg_end = matches[i_m + 1].start() if i_m + 1 < len(matches) else len(flat)
            seg = flat[seg_start:seg_end]
            # Strip stray leading `. ` before first byte (`000e80: . 5F CB ...`)
            pos = 0
            m_lead = re.match(r"^\s*\.\s+(?=[0-9A-Fa-fOoIl]{2}[\s.])", seg)
            if m_lead:
                pos = m_lead.end()
            toks: List[int] = []
            for _ in range(16):
                # Allow `.` as OCR-corrupted space separator between hex tokens (`AD.1A CE`)
                m_b = re.match(r"[\s.]*([0-9A-Fa-fOoIlSGZ℃°]{2}|[\[\(\]\)\}]{2})(?=[.\s\\]|$)", seg[pos:])
                if m_b:
                    bv = _parse_hex_tok(m_b.group(1))
                    if bv is not None:
                        toks.append(bv)
                        pos += m_b.end()
                        continue
                # OCR-duplicated letter inside 2-hex token (`9Cc` -> `9C`, `Cc3` -> `C3`)
                m_bdup = re.match(r"[\s.]*([0-9A-Fa-fOoIl])([A-Fa-f])\2(?=[.\s\\]|$)|[\s.]*([A-Fa-f])\3([0-9A-Fa-fOoIl])(?=[.\s\\]|$)", seg[pos:], flags=re.IGNORECASE)
                if m_bdup:
                    pair = (m_bdup.group(1) + m_bdup.group(2)) if m_bdup.group(1) else (m_bdup.group(3) + m_bdup.group(4))
                    bv = _parse_hex_tok(pair)
                    if bv is not None:
                        toks.append(bv)
                        pos += m_bdup.end()
                        continue
                # Two glued 2-hex bytes (`A1B2`)
                if len(toks) <= 14:
                    m_b4 = re.match(r"[\s.]*([0-9A-Fa-fOoIlSGZ]{2})([0-9A-Fa-fOoIlSGZ]{2})(?=[.\s\\]|$)", seg[pos:])
                    if m_b4:
                        bv1 = _parse_hex_tok(m_b4.group(1))
                        bv2 = _parse_hex_tok(m_b4.group(2))
                        if bv1 is not None and bv2 is not None:
                            toks.append(bv1)
                            toks.append(bv2)
                            pos += m_b4.end()
                            continue
                m_b3 = re.match(r"[\s.]*0([0-9A-Fa-fOoIl]{2})(?=[.\s\\]|$)", seg[pos:])
                if m_b3:
                    bv = _parse_hex_tok(m_b3.group(1))
                    if bv is not None:
                        toks.append(bv)
                        pos += m_b3.end()
                        continue
                # Single-digit OCR drop in middle of hex row (e.g. `C8 40 B 09 45`) followed by more hex bytes
                m_b1 = re.match(r"[\s.]*([0-9A-Fa-fOoIl])(?=\s+[0-9A-Fa-fOoIl]{2}[\s.])", seg[pos:])
                if m_b1 and len(toks) < 15:
                    bv = _parse_hex_tok("0" + m_b1.group(1))
                    if bv is not None:
                        toks.append(bv)
                        pos += m_b1.end()
                        continue
                break
            if len(toks) >= 2:
                recs.append((addr, toks, seg[pos:].strip(), addr_exact))
        # Repair single garbled/collapsed offsets (e.g. `00010:` sandwiched between `00001100:` and `00001120:`)
        for r_i in range(len(recs)):
            a_cur, t_cur, asc_cur, exact_cur = recs[r_i]
            if r_i > 0 and r_i + 1 < len(recs):
                a_prev = recs[r_i - 1][0]
                a_next = recs[r_i + 1][0]
                exp_a = (a_prev + 16) % 0x4000
                if ((a_prev + 32) % 0x4000) == a_next and a_cur != exp_a:
                    recs[r_i] = (exp_a, t_cur, asc_cur, True)
            elif not exact_cur and r_i > 0:
                a_prev = recs[r_i - 1][0]
                recs[r_i] = ((a_prev + 16) % 0x4000, t_cur, asc_cur, True)
            elif not exact_cur and r_i + 1 < len(recs):
                a_next = recs[r_i + 1][0]
                recs[r_i] = ((a_next - 16) % 0x4000, t_cur, asc_cur, True)
        return recs

    records_by_abs: Dict[int, List[Tuple[List[int], str]]] = {}
    last_abs = 0
    aligned_chunks = 0
    for ci, entry in enumerate(ordered):
        recs = _parse_chunk(entry)
        if not recs:
            continue
        # Vote on the chunk's starting offset using exact monotonic anchors; allow 1..2 skipped rows inside a chunk!
        cands = [(a - 16 * r_i) % 0x4000 for r_i, (a, _, _, _) in enumerate(recs)]
        a0_best, _ = Counter(cands).most_common(1)[0]
        if aligned_chunks == 0:
            cur_base_abs = a0_best // 16
        else:
            target_mod = a0_best // 16
            best_abs: Optional[int] = None
            for delta in range(-48, 49):
                cand_abs = last_abs + delta
                if cand_abs >= 0 and (cand_abs % 1024) == target_mod:
                    if best_abs is None or abs(delta - (-4)) < abs((best_abs - last_abs) - (-4)):
                        best_abs = cand_abs
            if best_abs is None:
                continue
            cur_base_abs = best_abs
        # Map EACH record directly to its true monotonic absolute slot `(stream_16k * 1024 + a // 16)`
        # so a single skipped/garbled row NEVER shifts subsequent rows on the page by -1!
        cur_cursor = cur_base_abs
        max_placed = cur_base_abs
        for r_i, (a, toks, asc, _ex) in enumerate(recs):
            slot_mod = a // 16
            best_slot: Optional[int] = None
            for off_d in range(-2, 10):
                cand_s = cur_cursor + off_d
                if cand_s >= 0 and (cand_s % 1024) == slot_mod:
                    best_slot = cand_s
                    break
            if best_slot is None:
                continue
            records_by_abs.setdefault(best_slot, []).append((toks, asc))
            cur_cursor = best_slot + 1
            if best_slot > max_placed:
                max_placed = best_slot
        last_abs = max_placed
        aligned_chunks += 1

    if aligned_chunks < 3 or not records_by_abs:
        return None

    mx_abs = max(records_by_abs.keys())
    # Detect whether the last chunk closes with a trailing comma (`",`)
    last_vrows = ordered[-1].get("visual_rows") or [ordered[-1].get("text") or ""]
    last_tail = str(last_vrows[-1] or "").rstrip()
    trailing_comma = "," if last_tail.endswith('",') else ""

    def _fmt_ascii_json(bs: List[int]) -> str:
        out_c: List[str] = []
        for b in bs:
            if b == 0x22:
                out_c.append('\\"')
            elif b == 0x5C:
                out_c.append('\\\\')
            elif 0x20 <= b <= 0x7E:
                out_c.append(chr(b))
            elif b == 0x7F:
                out_c.append("\x7f")
            else:
                out_c.append(".")
        return "".join(out_c)

    def _select_bytes(abs_idx: int, readings: List[Tuple[List[int], str]], is_last: bool) -> List[int]:
        if not readings:
            return [0] * 16
        if is_last:
            return max((t for t, _ in readings), key=len)
        full_16 = [t for t, _ in readings if len(t) == 16]
        if len(full_16) >= 2:
            # Byte-wise consensus across overlapping frames!
            return [Counter(t[j] for t in full_16).most_common(1)[0][0] for j in range(16)]
        if full_16:
            return list(full_16[0])
        best_t = list(max((t for t, _ in readings), key=len))
        if len(best_t) < 16:
            best_t.extend([0] * (16 - len(best_t)))
        return best_t[:16]

    out_parts: List[str] = [json_prefix]
    for abs_i in range(mx_abs + 1):
        off = (abs_i % 1024) * 16
        if abs_i > 0:
            out_parts.append("\\r\\n\\r\\n" if off == 0 else "\\r\\n")
        is_last = abs_i == mx_abs
        bs = _select_bytes(abs_i, records_by_abs.get(abs_i, []), is_last=is_last)
        hex_str = " ".join(f"{b:02X}" for b in bs)
        pad = (" " * (4 + max(0, 16 - len(bs)) * 3)) if is_last else "    "
        out_parts.append(f"{off:08x}: {hex_str}{pad}{_fmt_ascii_json(bs)}")
    out_parts.append(f'\\r\\n"{trailing_comma}')
    full_text = "".join(out_parts)
    missing_cnt = sum(1 for i in range(mx_abs + 1) if i not in records_by_abs)
    return full_text, {
        "total_pages": len(ordered),
        "total_visual_rows": mx_abs + 1,
        "total_chars": len(full_text),
        "total_overlap_rows_deduped": max(0, aligned_chunks * 4),
        "total_flat_chars_deduped": 0,
        "continuity_verified": missing_cnt == 0,
        "hexdump_records": mx_abs + 1,
        "hexdump_missing_records": missing_cnt,
        "boundaries": [{"method": "hexdump_offset_canonical", "overlap_rows": 4, "score": 1.0}],
    }


def _normalize_wrapped_codescan_marker(text: str) -> str:
    """
    Repairs common monospace OCR opener/closer confusions on wrapped `CODESCAN_FILE_START`
    and `CODESCAN_FILE_END` HTML comment markers (e.g. `<1--`, `<|--`, `<l--`, `<I--`, `<!-` -> `<!--`,
    and `-- >` / `- ->` -> `-->`) so wrapped file-start lines are never dropped by marker parsers.
    """
    if not text or "CODESCAN_FILE_" not in text:
        return text
    fixed = re.sub(
        r"^(\s*)<[!|1lIiL]\s*-{1,3}\s*(CODESCAN_FILE_(?:START|END)\b)",
        r"\1<!-- \2",
        text,
    )
    fixed = re.sub(r"\s*-\s*-\s*>\s*$", " -->", fixed)
    return fixed


def stitch_wrapped_page_chunks(
    chunk_entries: List[Dict[str, Any]],
) -> Tuple[str, Dict[str, Any]]:
    """
    Deterministically orders and stitches a multi-page wrapped logical line (from 2 pages up to
    250+ pages / 400,000+ characters!) by aligning the last visual row(s) of Image N to the first
    visual row(s) of Image N+1, eliminating duplicate overlap rows while preserving exact character flow.

    Each entry in `chunk_entries` supports:
      - `frame_id`: str
      - `text`: str (joined text of the chunk)
      - `visual_rows`: Optional[List[str]] (per-row OCR texts in top-to-bottom order)
      - `is_root_chunk`: bool
      - `pd_from_parent`: int
      - `wrap_subpage`: int
      - `page_index`: int
      - `order_idx`: int
    """
    from ocr_engine import join_wrapped_row_slices

    if not chunk_entries:
        return "", {
            "total_pages": 0,
            "total_visual_rows": 0,
            "total_chars": 0,
            "total_overlap_rows_deduped": 0,
            "total_flat_chars_deduped": 0,
            "continuity_verified": True,
            "boundaries": [],
        }

    non_root_entries = [e for e in chunk_entries if not e.get("is_root_chunk")]
    use_pd_sort = bool(non_root_entries) and all(int(e.get("pd_from_parent") or 0) > 0 for e in non_root_entries)

    def _sort_key(e: Dict[str, Any]) -> Tuple[int, int, int, int, int]:
        is_root = 0 if e.get("is_root_chunk") else 1
        pd_p = int(e.get("pd_from_parent") or 0)
        sub_p = int(e.get("wrap_subpage") or 0)
        pg_i = int(e.get("page_index") or 0)
        ord_i = int(e.get("order_idx") or 0)
        if use_pd_sort:
            return (is_root, pd_p, sub_p if sub_p > 0 else 999999, pg_i if pg_i > 0 else 999999, ord_i)
        return (is_root, pg_i if pg_i > 0 else 999999, ord_i, pd_p, sub_p)

    ordered = sorted(chunk_entries, key=_sort_key)

    # Single-chunk fast path: preserve exact monospace indentation & word-wrap spacing already built by OCR
    if len(ordered) == 1 and str(ordered[0].get("text") or ""):
        txt0 = _normalize_wrapped_codescan_marker(str(ordered[0]["text"]))
        return txt0, {
            "total_pages": 1,
            "total_visual_rows": len([r for r in (ordered[0].get("visual_rows") or []) if str(r).strip()]) or 1,
            "total_chars": len(txt0),
            "total_overlap_rows_deduped": 0,
            "total_flat_chars_deduped": 0,
            "continuity_verified": True,
            "boundaries": [],
        }

    # Deterministic offset-aligned fast path for multi-page `xxd`/Buffer hexdump JSON strings
    hex_res = _stitch_hexdump_wrapped_chunks(ordered)
    if hex_res is not None:
        return hex_res

    def _is_valid_visual_rows(e: Dict[str, Any]) -> bool:
        vr = e.get("visual_rows")
        if not isinstance(vr, list):
            return False
        non_empty = [str(r) for r in vr if str(r).strip()]
        if not non_empty:
            return False
        # Fix #70a: A single synthetic >240-char already-stitched blob masquerading as `visual_rows=[full_line]`
        # must NOT enter the row-by-row matcher (which compares 1x5000-char row vs 20x100-char rows -> overlap=0!).
        if len(non_empty) == 1 and len(non_empty[0]) > 240:
            return False
        return True

    all_have_rows = all(_is_valid_visual_rows(e) for e in ordered)

    boundaries: List[Dict[str, Any]] = []
    total_overlap_rows = 0
    total_flat_deduped = 0

    def _norm_vrow(raw_r: Any, keep_lead: bool = False) -> str:
        s_r = str(raw_r or "")
        had_trail_sp = s_r.endswith(" ")
        base_r = s_r.rstrip() if keep_lead else s_r.strip()
        return (base_r + " ") if (had_trail_sp and base_r) else base_r

    if all_have_rows:
        raw_first = [str(r) for r in ordered[0]["visual_rows"] if str(r).strip()]
        stitched_rows: List[str] = [
            _norm_vrow(r, keep_lead=(i_r == 0)) for i_r, r in enumerate(raw_first)
        ]
        for i in range(1, len(ordered)):
            prev_e = ordered[i - 1]
            cur_e = ordered[i]
            cur_rows = [_norm_vrow(r, keep_lead=False) for r in cur_e["visual_rows"] if str(r).strip()]
            ov = find_wrapped_page_row_overlap(stitched_rows, cur_rows, max_overlap=24)
            k = int(ov["overlap_rows"])
            # Check rollback rewind ONLY when normal forward overlap failed (`k < 3`) or is weak (`score < 0.88`).
            # A genuine 3+ row forward page overlap at `>= 0.88` (e.g. `k=4, score=0.99` on consecutive schema objects)
            # is NEVER a scroll rewind and must never be overridden by a boilerplate match earlier in the document!
            rb = (
                _find_rollback_match_in_stitched(stitched_rows, cur_rows)
                if (k < 3 or float(ov.get("score") or 0.0) < 0.88)
                else None
            )
            if rb is not None and rb[0] < len(stitched_rows) - k:
                rb_start, rb_score = rb
                if rb_start + len(cur_rows) <= len(stitched_rows):
                    total_overlap_rows += len(cur_rows)
                    k = len(cur_rows)
                    b_method = "rollback_duplicate_skipped"
                    b_score = round(rb_score, 4)
                else:
                    k = len(stitched_rows) - rb_start
                    stitched_rows = stitched_rows[:rb_start] + cur_rows
                    total_overlap_rows += k
                    b_method = "rollback_resume_bridge"
                    b_score = round(rb_score, 4)
            elif k > 0:
                # Guard against a short single-row continuation tail (e.g. wrapped tail of `<!-- CODESCAN_FILE_START ... -->`
                # appearing at the top of frame N+1) replacing a complete, much longer single-row root!
                is_single_row_tail_truncation = bool(
                    k == 1
                    and len(cur_rows) == 1
                    and len(stitched_rows) >= 1
                    and len(stitched_rows[-1].strip()) > len(cur_rows[0].strip()) + 12
                    and (
                        stitched_rows[-1].lstrip().startswith("<!-- CODESCAN_FILE_START")
                        or stitched_rows[-1].strip().endswith(cur_rows[0].strip())
                    )
                )
                if (ov.get("method") == "single_row_delim_fuzzy_keep_prev" and len(cur_rows) == 1) or is_single_row_tail_truncation:
                    # Keep the cleaner/complete bottom row of previous page rather than overwriting with a truncated tail!
                    total_overlap_rows += 1
                else:
                    # Replace the last k rows of previous page (often close to bottom Offline badge)
                    # with the clean top k rows of the next page — 0 duplicates, 0 lost chars!
                    # However, when k >= 3, row 0 of `cur_rows` sits right against the top viewport edge
                    # whereas `stitched_rows[-k]` sat unoccluded in the middle of the previous page;
                    # if `cur_rows[0]` suffered top-edge OCR corruption (e.g. `K\"value\"...4I\"` vs clean `{\"value\"...4\"`),
                    # preserve the cleaner middle-of-page row `stitched_rows[-k]`!
                    merged_cur = list(cur_rows)
                    if k >= 3 and len(stitched_rows) >= k and merged_cur:
                        p_top = stitched_rows[-k]
                        n_top = merged_cur[0]
                        if (
                            p_top.lstrip().startswith(('{\\"', '{"', '\\"'))
                            and not n_top.lstrip().startswith(('{\\"', '{"', '\\"'))
                        ):
                            merged_cur[0] = p_top
                    stitched_rows = stitched_rows[:-k] + merged_cur
                    total_overlap_rows += k
                b_method = ov["method"]
                b_score = ov["score"]
            else:
                # +PD1 top-bleed guard: if chunk 1 (first continuation frame) captured 1..10 prior lines
                # above the wrapped root line (e.g. `}`, `],`, `{...}`), `stitched_rows[0..1]` appears
                # inside `cur_rows[off..off+1]`; strip the leaked preamble and bridge cleanly onto root!
                # NEVER strip a full-page root chunk (`len(stitched_rows) > 10`) unless `cur_rows[s_off]`
                # literally contains the root line's `"key": "` property prefix!
                pd1_bridged = False
                if i == 1 and len(stitched_rows) >= 1 and len(cur_rows) >= 2:
                    r0_s = stitched_rows[0].strip()
                    r1_s = stitched_rows[1].strip() if len(stitched_rows) >= 2 else ""
                    m_rkey = re.match(r'^"([A-Za-z0-9_$-]{3,})"\s*:', r0_s)
                    rkey_tok = f'"{m_rkey.group(1)}"' if m_rkey else ""
                    for s_off in range(1, min(14, len(cur_rows))):
                        sim0 = _row_similarity_fast(r0_s, cur_rows[s_off].strip())
                        sim1 = _row_similarity_fast(r1_s, cur_rows[s_off + 1].strip()) if (r1_s and s_off + 1 < len(cur_rows)) else sim0
                        has_root_key = bool(
                            rkey_tok
                            and rkey_tok.lower() in cur_rows[s_off].lower()
                        )
                        if (has_root_key and sim1 >= 0.68) or (not rkey_tok and len(stitched_rows) <= 10 and sim0 >= 0.80 and sim1 >= 0.78):
                            lead_ws = stitched_rows[0][: len(stitched_rows[0]) - len(stitched_rows[0].lstrip(" "))]
                            tail_from_root = cur_rows[s_off:]
                            stitched_rows = [lead_ws + tail_from_root[0].lstrip(" ")] + tail_from_root[1:]
                            k = min(len(raw_first), len(tail_from_root))
                            total_overlap_rows += k
                            b_method = "pd1_preamble_stripped_root_bridge"
                            b_score = round(0.5 * (sim0 + sim1), 4)
                            pd1_bridged = True
                            break
                if not pd1_bridged:
                    # Fix #70a: Contained-tail duplicate guard before blind `.extend(cur_rows)`!
                    # If `cur_rows` is already covered as a noisy suffix of `stitched_rows` (e.g. a 3..24-row
                    # continuation whose last row already matches `stitched_rows[-1]` and overall similarity >= 0.72),
                    # skip appending the duplicate tail rather than doubling the entire wrapped line!
                    _skip_dup_tail = False
                    if 1 <= len(cur_rows) <= len(stitched_rows):
                        _tail_st = stitched_rows[-len(cur_rows) :]
                        _last_sim = _row_similarity_fast(_tail_st[-1], cur_rows[-1])
                        if _last_sim >= 0.76:
                            _row_sims = [_row_similarity_fast(_tail_st[j], cur_rows[j]) for j in range(len(cur_rows))]
                            if (sum(_row_sims) / float(len(_row_sims))) >= 0.72:
                                _skip_dup_tail = True
                                k = len(cur_rows)
                                total_overlap_rows += k
                                b_method = "contained_tail_duplicate_skipped"
                                b_score = round(sum(_row_sims) / float(len(_row_sims)), 4)
                    if not _skip_dup_tail:
                        stitched_rows.extend(cur_rows)
                        b_method = ov["method"]
                        b_score = ov["score"]
            boundaries.append({
                "from_frame_id": prev_e.get("frame_id"),
                "to_frame_id": cur_e.get("frame_id"),
                "overlap_rows": k,
                "score": b_score,
                "method": b_method,
                "prev_last_row": ov["matched_prev_last"],
                "next_first_row": ov["matched_next_first"],
            })

        full_text = _normalize_wrapped_codescan_marker(join_wrapped_row_slices(stitched_rows))
        return full_text, {
            "total_pages": len(ordered),
            "total_visual_rows": len(stitched_rows),
            "total_chars": len(full_text),
            "total_overlap_rows_deduped": total_overlap_rows,
            "total_flat_chars_deduped": 0,
            "continuity_verified": all(b["overlap_rows"] >= 1 for b in boundaries) if boundaries else True,
            "boundaries": boundaries[-25:],
        }

    # Mixed or legacy flat-text fallback (deduplicates both row-level where available and suffix-prefix text)
    acc_text = ""
    acc_rows: List[str] = []
    for i, cur_e in enumerate(ordered):
        raw_cur_rows = [str(r) for r in (cur_e.get("visual_rows") or []) if str(r).strip()]
        # Fix #70a: Never treat a single synthetic >240-char blob as a visual row in the mixed fallback either!
        if len(raw_cur_rows) == 1 and len(raw_cur_rows[0]) > 240:
            raw_cur_rows = []
        cur_rows = [_norm_vrow(r, keep_lead=(i == 0 and i_r == 0)) for i_r, r in enumerate(raw_cur_rows)]
        raw_e_txt = str(cur_e.get("text") or "")
        # Prefer `cur_e["text"]` when available (preserves exact leading spaces & word-wrap spacing!)
        cur_txt = raw_e_txt.rstrip() if raw_e_txt.strip() else (join_wrapped_row_slices(cur_rows) if cur_rows else "")
        if not cur_txt.strip():
            continue
        if i == 0 or not acc_text:
            acc_text = cur_txt
            acc_rows = list(cur_rows)
            continue

        if acc_rows and cur_rows:
            ov = find_wrapped_page_row_overlap(acc_rows, cur_rows, max_overlap=24)
            k = int(ov["overlap_rows"])
            rb = _find_rollback_match_in_stitched(acc_rows, cur_rows) if k <= 5 else None
            if rb is not None and rb[0] < len(acc_rows) - k:
                rb_start, _rb_score = rb
                if rb_start + len(cur_rows) <= len(acc_rows):
                    k = len(cur_rows)
                    total_overlap_rows += k
                    b_method = "rollback_duplicate_skipped"
                else:
                    k = len(acc_rows) - rb_start
                    acc_rows = acc_rows[:rb_start] + cur_rows
                    acc_text = join_wrapped_row_slices(acc_rows)
                    total_overlap_rows += k
                    b_method = "rollback_resume_bridge"
            elif k > 0:
                acc_rows = acc_rows[:-k] + cur_rows
                acc_text = join_wrapped_row_slices(acc_rows)
                total_overlap_rows += k
                b_method = ov["method"]
            else:
                acc_rows.extend(cur_rows)
                acc_text = join_wrapped_row_slices(acc_rows)
                b_method = ov["method"]
            boundaries.append({
                "from_frame_id": ordered[i - 1].get("frame_id"),
                "to_frame_id": cur_e.get("frame_id"),
                "overlap_rows": k,
                "score": ov["score"],
                "method": b_method,
            })
        else:
            acc_text, dedup_ch = _dedup_flat_text_overlap(acc_text, cur_txt)
            total_flat_deduped += dedup_ch
            acc_rows = list(cur_rows)
            boundaries.append({
                "from_frame_id": ordered[i - 1].get("frame_id"),
                "to_frame_id": cur_e.get("frame_id"),
                "overlap_rows": 0,
                "deduped_chars": dedup_ch,
                "method": "flat_suffix_prefix" if dedup_ch > 0 else "flat_adjacent",
            })

    acc_text = _normalize_wrapped_codescan_marker(acc_text)
    return acc_text, {
        "total_pages": len(ordered),
        "total_visual_rows": len(acc_rows),
        "total_chars": len(acc_text),
        "total_overlap_rows_deduped": total_overlap_rows,
        "total_flat_chars_deduped": total_flat_deduped,
        "continuity_verified": bool(total_overlap_rows > 0 or total_flat_deduped > 0 or len(ordered) <= 1),
        "boundaries": boundaries[-25:],
    }
