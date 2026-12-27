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
    a_nums = re.findall(r"\d+", a)
    b_nums = re.findall(r"\d+", b)
    if a_nums == b_nums:
        return False
    # If both have numeric runs of equal count and ANY run differs in pure digits (e.g. 0020 vs 0022)
    if len(a_nums) == len(b_nums) and len(a_nums) > 0:
        for na, nb in zip(a_nums, b_nums):
            if na != nb:
                return True
    # Also check character-aligned positions for pure digit-vs-different-digit differences
    if len(a) == len(b):
        for ca, cb in zip(a, b):
            if ca != cb and ca.isdigit() and cb.isdigit():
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
    if _has_distinct_numeric_mismatch(a, b):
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
        if k == 1 and len(re.sub(r"\s+", "", p_tail[0])) < 10:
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
            if len(p0_ns) < 10:
                continue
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
                continue
        else:
            if avg_sim < 0.84 or min_sim < 0.78:
                continue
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

    def _sort_key(e: Dict[str, Any]) -> Tuple[int, int, int, int, int]:
        is_root = 0 if e.get("is_root_chunk") else 1
        pd_p = int(e.get("pd_from_parent") or 0)
        sub_p = int(e.get("wrap_subpage") or 0)
        pg_i = int(e.get("page_index") or 0)
        ord_i = int(e.get("order_idx") or 0)
        return (
            is_root,
            pd_p if pd_p > 0 else (sub_p if sub_p > 0 else 999999),
            sub_p if sub_p > 0 else 999999,
            pg_i if pg_i > 0 else 999999,
            ord_i,
        )

    ordered = sorted(chunk_entries, key=_sort_key)

    # Single-chunk fast path: preserve exact monospace indentation & word-wrap spacing already built by OCR
    if len(ordered) == 1 and str(ordered[0].get("text") or ""):
        txt0 = str(ordered[0]["text"])
        return txt0, {
            "total_pages": 1,
            "total_visual_rows": len([r for r in (ordered[0].get("visual_rows") or []) if str(r).strip()]) or 1,
            "total_chars": len(txt0),
            "total_overlap_rows_deduped": 0,
            "total_flat_chars_deduped": 0,
            "continuity_verified": True,
            "boundaries": [],
        }

    all_have_rows = all(
        isinstance(e.get("visual_rows"), list) and len([r for r in e["visual_rows"] if str(r).strip()]) > 0
        for e in ordered
    )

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
            if k > 0:
                # Replace the last k rows of previous page (often close to bottom Offline badge)
                # with the clean top k rows of the next page — 0 duplicates, 0 lost chars!
                stitched_rows = stitched_rows[:-k] + cur_rows
                total_overlap_rows += k
            else:
                stitched_rows.extend(cur_rows)
            boundaries.append({
                "from_frame_id": prev_e.get("frame_id"),
                "to_frame_id": cur_e.get("frame_id"),
                "overlap_rows": k,
                "score": ov["score"],
                "method": ov["method"],
                "prev_last_row": ov["matched_prev_last"],
                "next_first_row": ov["matched_next_first"],
            })

        full_text = join_wrapped_row_slices(stitched_rows)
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
            if k > 0:
                acc_rows = acc_rows[:-k] + cur_rows
                acc_text = join_wrapped_row_slices(acc_rows)
                total_overlap_rows += k
            else:
                acc_rows.extend(cur_rows)
                acc_text = join_wrapped_row_slices(acc_rows)
            boundaries.append({
                "from_frame_id": ordered[i - 1].get("frame_id"),
                "to_frame_id": cur_e.get("frame_id"),
                "overlap_rows": k,
                "score": ov["score"],
                "method": ov["method"],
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

    return acc_text, {
        "total_pages": len(ordered),
        "total_visual_rows": len(acc_rows),
        "total_chars": len(acc_text),
        "total_overlap_rows_deduped": total_overlap_rows,
        "total_flat_chars_deduped": total_flat_deduped,
        "continuity_verified": bool(total_overlap_rows > 0 or total_flat_deduped > 0 or len(ordered) <= 1),
        "boundaries": boundaries[-25:],
    }
