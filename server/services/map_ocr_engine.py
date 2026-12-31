"""
High-Precision `_map.md` OCR, Monospace Geometric Verification, Mathematical Self-Audit,
and Capture-Rebuild Engine.

Designed specifically to achieve 100% character accuracy on consolidated `[project]_map.md`
bundles (which police every downstream split-part OCR validity check):
  1. Channel-max dark-mode color-invariant extraction (`max(|C - bg|)` across RGB) so blue
     headings, green italic blockquotes, orange JSON strings, and gray braces all extract at
     identical crisp black-on-white contrast.
  2. Single batched `ocr.text_recognizer` call per frame (~0.8-1.2s/frame vs ~16s previously)
     using exact RANSAC gutter line grid + horizontal ink projection.
  3. Full bottom-row recovery down to `h - 94` (masking only the bottom-left `Offline` /
     `Cloud` pill rectangle `x < 158` on `y > h - 145`) so `<!-- CODESCAN_MAP_END -->` and
     the final 2 rows of every screen are never clipped.
  4. Deterministic geometric decoders:
     - `decode_short_code_glyphs` for `{`, `}`, `},`, `[`, `]`, `],`, ```` ``` ````, `---`
     - Italic de-shear (`shear=+0.21`) for green italic Markdown header lines `> ...`
     - Monospace pixel-width underscore restorer (`_TEST_` -> `__TEST__`)
     - Inner-cell cap-height vs x-height letter-case verifier (`DIxUI` -> `DIXUI`)
     - Closed-schema `_map.md` JSON key/punctuation/timestamp canonicalizer
  5. Mathematical self-audit (`validate_bundle_map_integrity`) verifying line continuity,
     header<->JSON equivalence, part counts, file counts, line sums, byte sums, char sums,
     monotonic `#` / `[startLine, endLine]` bounds, and `<dir.path>/<file.name>` path consistency.
"""

from __future__ import annotations

import difflib
import hashlib
import json
import logging
import re
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np

logger = logging.getLogger("rehydrate")

# Closed set of canonical camelCase JSON keys emitted by Analyzer in `[project]_map.md`
CANONICAL_MAP_JSON_KEYS: Dict[str, str] = {
    "schemaversion": "schemaVersion",
    "projectname": "projectName",
    "generatedby": "generatedBy",
    "generatedat": "generatedAt",
    "totalparts": "totalParts",
    "totalprojectfiles": "totalProjectFiles",
    "totalsize": "totalSize",
    "totalsizebytes": "totalSizeBytes",
    "totalpartfilebytes": "totalPartFileBytes",
    "totallines": "totalLines",
    "totalchars": "totalChars",
    "parts": "parts",
    "filename": "fileName",
    "part": "part",
    "partindex": "partIndex",
    "filesinpart": "filesInPart",
    "partsize": "partSize",
    "partsizebytes": "partSizeBytes",
    "partfilebytes": "partFileBytes",
    "parttotallines": "partTotalLines",
    "parttotalchars": "partTotalChars",
    "directorystructure": "directoryStructure",
    "path": "path",
    "nath": "path",
    "rath": "path",
    "oath": "path",
    "patth": "path",
    "files": "files",
    "name": "name",
    "startline": "startLine",
    "endline": "endLine",
    "code_scan_index": "code_scan_index",
    "codescanindex": "code_scan_index",
    "codescanindev": "code_scan_index",
    "#": "#",
    "lines": "lines",
    "bytes": "bytes",
    "rvtes": "bytes",
    "bvtes": "bytes",
    "hvtes": "bytes",
    "byts": "bytes",
    "folderslug": "folderSlug",
    "techstack": "techStack",
    "techstackfolder": "techStackFolder",
}

INT_MAP_JSON_KEYS = {
    "totalParts",
    "totalProjectFiles",
    "totalSizeBytes",
    "totalPartFileBytes",
    "totalLines",
    "totalChars",
    "partIndex",
    "filesInPart",
    "partSizeBytes",
    "partFileBytes",
    "partTotalLines",
    "partTotalChars",
    "startLine",
    "endLine",
    "#",
    "lines",
    "bytes",
}

# Keys that are ALWAYS followed by another sibling property in Analyzer's JSON object layout
NON_FINAL_OBJECT_KEYS = {
    "schemaVersion",
    "projectName",
    "generatedBy",
    "generatedAt",
    "totalParts",
    "totalProjectFiles",
    "totalSize",
    "totalSizeBytes",
    "totalPartFileBytes",
    "totalLines",
    "totalChars",
    "fileName",
    "part",
    "partIndex",
    "filesInPart",
    "partSize",
    "partSizeBytes",
    "partFileBytes",
    "partTotalLines",
    "partTotalChars",
    "path",
    "name",
    "startLine",
    "endLine",
    "#",
    "lines",
}

_FW_TO_ASCII = str.maketrans({
    "：": ":",
    "，": ",",
    "；": ";",
    "．": ".",
    "［": "[",
    "］": "]",
    "｛": "{",
    "｝": "}",
    "＂": '"',
    "“": '"',
    "”": '"',
    "‘": "'",
    "’": "'",
    "（": "(",
    "）": ")",
    "０": "0",
    "１": "1",
    "２": "2",
    "３": "3",
    "４": "4",
    "５": "5",
    "６": "6",
    "７": "7",
    "８": "8",
    "９": "9",
})

_DIGIT_OCR_FIX = str.maketrans({
    "o": "0",
    "O": "0",
    "l": "1",
    "I": "1",
    "|": "1",
    "s": "5",
    "S": "5",
    "B": "8",
    "g": "8",
    "q": "9",
    "Z": "2",
})

_CASE_AMBIGUOUS_LETTERS = set("copsuvwxzCOPSVWXZU")
_UNAMBIGUOUS_CAP_LETTERS = set("ABDEFGHIJKLMNQRTY")
_CAP_HEIGHT_FALLBACK_CHARS = set('"0123456789t')
_UNAMBIGUOUS_XHEIGHT_LETTERS = set("aemnry")

_RE_MAP_MD_FILENAME = re.compile(r"([A-Za-z0-9][A-Za-z0-9._\-\s]*?\.md)\b", re.IGNORECASE)
_RE_ISO_TS_BAD_Z = re.compile(r"(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{1,6})2\b")
_RE_JSON_KV = re.compile(r'^[+\-|•·*]+\s*"([^"]*)"\s*[:;.\-]\s*(.*)$|^\s*"([^"]*)"\s*[:;.\-]\s*(.*)$')
_RE_JSON_KV_NO_COLON = re.compile(r'^[+\-|•·*]?\s*"([^"]+)"\s*(?:\s+|(?=\d|"))([\-+]?\d+[,.;]?|".*|[\[\{].*)$')
_RE_URL_OCR_ONE = re.compile(r"([A-Za-z]*[Uu]r)1(?=[A-Z.])")
_RE_JSON_FENCE_OPEN = re.compile(r'^[`"\',.;:~^、\s]{0,5}jsonc?\s*[`"\'.,]{0,2}\s*$', re.IGNORECASE)
_RE_GUTTER_DIGITS = re.compile(r"^\d{1,6}$")
_RE_FILE_EXT_SPACE_OCR = re.compile(
    r'([A-Za-z0-9_\-])(?:\s+|\.\s+)(tsx|ts|jsx|js|json|yml|yaml|css|scss|less|html|htm|md|sql|xml|config|txt|svg|png|jpg|snap|cjs|mjs)(")',
    re.IGNORECASE,
)
_RE_JSON_EXT_TYPO = re.compile(r'\.(?:ison|j5on|js0n|jso[nm])(")', re.IGNORECASE)
_RE_VALID_MAP_SCHEMA_LINE = re.compile(
    r'^(?:\{|\[|\},?|\],?|```(?:json)?|<!--\s*CODESCAN_MAP_(?:START|END)\s*-->|#\s+\S|>\s+\S|'
    r'"(?:schemaVersion|projectName|generatedBy|generatedAt|totalParts|totalProjectFiles|totalSize|'
    r'totalSizeBytes|totalPartFileBytes|totalLines|totalChars|parts|fileName|part|partIndex|'
    r'filesInPart|partSize|partSizeBytes|partFileBytes|partTotalLines|partTotalChars|'
    r'directoryStructure|path|files|name|startLine|endLine|code_scan_index|#|lines|bytes|'
    r'folderSlug|techStack|techStackFolder)"\s*:\s*.+)$'
)

# Bounded memoization cache for fast map frame scans keyed by (filename, sha256)
_MAP_FRAME_CACHE_LOCK = threading.Lock()
_MAP_FRAME_CACHE: Dict[Tuple[str, str], Dict[str, Any]] = {}
_MAP_FRAME_CACHE_MAX = 96


def _suppress_red_spellcheck_squiggles_in_bgr(
    bgr: np.ndarray,
    bg_bgr: np.ndarray,
    *,
    inplace: bool = False,
) -> np.ndarray:
    """
    Suppresses Teams Android's bright pure-red wavy spellcheck underlines (`#e30404` / `#c70808`)
    rendered directly beneath camelCase identifiers (`CommonUI`, `DynamicForm`, `fieldDefinitions`,
    `TaskDocUpload`) while leaving 100% of normal orange JSON string text (`R≈223, G≈142, B≈100`)
    completely untouched!

    Empirical dark-mode separation (`bg ≈ [31, 31, 31]`):
      - Pure red squiggle on dark background: `R - max(G, B) >= 38` AND `G <= bg_g + 4` AND `B <= bg_b + 4`
        (the red underline actually darkens G & B below background while spiking R!).
      - High-saturation red squiggle overlapping lower glyph descenders (`y`, `F`, `g`):
        `R - max(G, B) >= 75` AND `G < 90` AND `B < 90` (normal orange JSON pixels with `G < 90`
        always have `R - G <= 55`; bright orange has `G >= 105, B >= 75`). Recover natural orange
        stroke intensity from the uncontaminated green channel so descenders stay intact.
    """
    if bgr is None or bgr.size == 0 or bgr.ndim != 3:
        return bgr
    bg_lum = float(np.mean(bg_bgr))
    if bg_lum >= 85.0:
        return bgr
    out = bgr if inplace else bgr.copy()
    b = out[:, :, 0].astype(np.int16)
    g = out[:, :, 1].astype(np.int16)
    r = out[:, :, 2].astype(np.int16)
    bg_b = int(round(float(bg_bgr[0])))
    bg_g = int(round(float(bg_bgr[1])))
    bg_r = int(round(float(bg_bgr[2])))
    max_gb = np.maximum(g, b)

    pure_red = (r - max_gb >= 38) & (g <= bg_g + 4) & (b <= bg_b + 4)
    overlap_red = (~pure_red) & (r - max_gb >= 75) & (g < 90) & (b < 90)

    if np.any(pure_red):
        out[pure_red] = np.clip(np.round(bg_bgr), 0, 255).astype(np.uint8)
    if np.any(overlap_red):
        g_excess = np.maximum(0, g[overlap_red] - bg_g)
        out[overlap_red, 2] = np.clip(bg_r + np.round(g_excess * 1.72), 0, 255).astype(np.uint8)
        out[overlap_red, 1] = np.clip(g[overlap_red], 0, 255).astype(np.uint8)
        out[overlap_red, 0] = np.clip(b[overlap_red], 0, 255).astype(np.uint8)
    return out


def _preprocess_dark_row_for_rec(
    crop_bgr: np.ndarray,
    bg_bgr: np.ndarray,
    *,
    is_italic: bool = False,
    contrast_mode: str = "soft",
    target_h: int = 48,
    min_pad_width: int = 0,
) -> np.ndarray:
    """
    Converts a dark-mode syntax-colored row strip into a crisp 48px black-on-white image
    using channel-max delta from background (so blue, green, orange, and gray syntax colors
    achieve identical foreground ink strength).
    When `min_pad_width > 0` is set for short code tokens (e.g. `'AR',`, `'',`, `1,`, `) => {`),
    adds extra horizontal white margin so PP-OCR's CTC receptive field never crushes edge glyphs.
    """
    clean_bgr = _suppress_red_spellcheck_squiggles_in_bgr(crop_bgr, bg_bgr, inplace=False)
    if contrast_mode == "raw":
        padded = cv2.copyMakeBorder(clean_bgr, 7, 7, 16, 16, cv2.BORDER_REPLICATE)
        ph, pw = padded.shape[:2]
        return cv2.resize(
            padded,
            (max(16, int(round(pw * float(target_h) / max(1, ph)))), target_h),
            interpolation=cv2.INTER_CUBIC,
        )

    diff = np.max(
        np.abs(clean_bgr.astype(np.int16) - bg_bgr.reshape(1, 1, 3).astype(np.int16)),
        axis=2,
    )
    if contrast_mode == "sharp":
        norm = np.clip((diff.astype(np.float32) - 13.0) * (255.0 / 115.0), 0, 255).astype(np.uint8)
    else:
        norm = np.clip((diff.astype(np.float32) - 8.0) * (255.0 / 130.0), 0, 255).astype(np.uint8)
    out = 255 - norm
    if min_pad_width > 0 and out.shape[1] < min_pad_width:
        pad_l = 32
        pad_r = max(32, min_pad_width - int(out.shape[1]))
    else:
        pad_l = 18
        pad_r = 18
    padded = cv2.copyMakeBorder(out, 7, 7, pad_l, pad_r, cv2.BORDER_CONSTANT, value=255)

    if is_italic:
        # Un-slant Teams' italic blockquote font (~12 deg forward lean) so italic `8` & `|` read cleanly
        ph, pw = padded.shape[:2]
        shear = 0.21
        mat = np.array([[1.0, shear, -shear * ph * 0.5], [0.0, 1.0, 0.0]], dtype=np.float32)
        padded = cv2.warpAffine(
            padded,
            mat,
            (pw + 8, ph),
            borderMode=cv2.BORDER_CONSTANT,
            borderValue=255,
        )

    ph, pw = padded.shape[:2]
    new_w = max(16, int(round(pw * float(target_h) / max(1, ph))))
    resized = cv2.resize(padded, (new_w, target_h), interpolation=cv2.INTER_CUBIC)
    return cv2.cvtColor(resized, cv2.COLOR_GRAY2BGR)


def _is_green_italic_blockquote_row(row_bgr: np.ndarray, bg_bgr: np.ndarray) -> bool:
    """Detects Teams Markdown green italic blockquote lines (`> **Generated by ...**`)."""
    diff = np.max(
        np.abs(row_bgr.astype(np.int16) - bg_bgr.reshape(1, 1, 3).astype(np.int16)),
        axis=2,
    )
    fg = diff > 24
    fg_px = int(np.count_nonzero(fg))
    if fg_px < 18:
        return False
    fg_bgr = row_bgr[fg]
    # Green channel dominantly higher than both blue & red channels
    green_dom = (fg_bgr[:, 1].astype(np.int16) - fg_bgr[:, 2].astype(np.int16) >= 14) & (
        fg_bgr[:, 1].astype(np.int16) - fg_bgr[:, 0].astype(np.int16) >= 10
    )
    return float(np.count_nonzero(green_dom)) / float(fg_px) >= 0.42


def _measure_underscore_runs(row_diff: np.ndarray, char_pitch_x: float = 11.55) -> List[Tuple[int, int, int, int]]:
    """
    Detects contiguous baseline underscore pixel runs (`y_rel` in lower 68%..96% with zero
    ink in upper 65%) and converts pixel width into exact monospace underscore count.
    """
    rh, rw = row_diff.shape[:2]
    if rh < 10 or rw < 6:
        return []
    fg = row_diff > 22
    upper = fg[: int(rh * 0.65), :]
    lower = fg[int(rh * 0.68) : int(rh * 0.97), :]
    col_is_us = lower.any(axis=0) & (~upper.any(axis=0))

    runs: List[Tuple[int, int, int, int]] = []
    in_r = False
    x0 = 0
    for x in range(rw):
        if col_is_us[x] and not in_r:
            in_r = True
            x0 = x
        elif not col_is_us[x] and in_r:
            in_r = False
            w_run = x - x0
            if w_run >= 6:  # Single `_` is ~9-11px wide; commas/periods are <=4px wide
                cnt = max(1, int(round(w_run / max(8.0, char_pitch_x))))
                runs.append((x0, x - 1, w_run, cnt))
    if in_r and (rw - x0) >= 6:
        w_run = rw - x0
        cnt = max(1, int(round(w_run / max(8.0, char_pitch_x))))
        runs.append((x0, rw - 1, w_run, cnt))
    return runs


def _restore_monospace_underscores(text: str, row_diff: np.ndarray, char_pitch_x: float = 11.55) -> str:
    """Restores collapsed double/triple underscores (`_TEST_` -> `__TEST__`) from exact pixel width."""
    if "_" not in text or row_diff is None or row_diff.size == 0:
        return text
    runs = _measure_underscore_runs(row_diff, char_pitch_x)
    if not runs:
        return text
    if ":" in text and text.lstrip().startswith('"'):
        k_part, v_part = text.split(":", 1)
        key_us_groups = len(re.findall(r"_+", k_part))
        val_runs = runs[key_us_groups:]
        val_groups = list(re.finditer(r"_+", v_part))
        if len(val_runs) == len(val_groups) and val_runs:
            out: List[str] = []
            last = 0
            for m, (_, _, _, cnt) in zip(val_groups, val_runs):
                out.append(v_part[last : m.start()])
                out.append("_" * cnt)
                last = m.end()
            out.append(v_part[last:])
            return k_part + ":" + "".join(out)
    else:
        groups = list(re.finditer(r"_+", text))
        if len(runs) == len(groups) and runs:
            out = []
            last = 0
            for m, (_, _, _, cnt) in zip(groups, runs):
                out.append(text[last : m.start()])
                out.append("_" * cnt)
                last = m.end()
            out.append(text[last:])
            return "".join(out)
    return text


def detect_editor_caret_row(
    img_bgr: np.ndarray,
    *,
    x_code_start: int,
    x_code_end: int,
    body_y1: int,
    body_y2: int,
    band_cys: List[float],
    scale_y: float = 1.0,
) -> Dict[str, Any]:
    """
    Locates Teams' pure-monochrome blinking cursor caret (`|`, 1-2px wide, >=16px tall,
    R==G==B >= 140) in <2ms so closed-loop scroll positioning knows the EXACT visual row
    of the caret (`top`, `middle`, or `bottom`) without guessing traversal arrows!
    """
    if img_bgr is None or img_bgr.size == 0 or not band_cys:
        return {"detected": False, "caret_row_idx": None, "caret_zone": None, "caret_y": None}
    sub = img_bgr[body_y1:body_y2, x_code_start:x_code_end]
    if sub.size == 0:
        return {"detected": False, "caret_row_idx": None, "caret_zone": None, "caret_y": None}

    min_h = max(15, int(round(19 * scale_y)))
    min_h_bottom_clipped = max(10, int(round(11 * scale_y)))
    sat = sub.max(axis=2).astype(np.int16) - sub.min(axis=2).astype(np.int16)
    lum = sub.mean(axis=2)
    caret_mask = (sat <= 4) & (lum >= 135)
    col_counts = caret_mask.sum(axis=0)
    cand_cols = np.where(col_counts >= min_h_bottom_clipped)[0]
    if len(cand_cols) == 0:
        return {"detected": False, "caret_row_idx": None, "caret_zone": None, "caret_y": None}

    groups: List[Tuple[int, int]] = []
    g0 = int(cand_cols[0])
    prev = g0
    for c in cand_cols[1:]:
        ci = int(c)
        if ci == prev + 1:
            prev = ci
        else:
            groups.append((g0, prev))
            g0 = prev = ci
    groups.append((g0, prev))

    sub_h = sub.shape[0]
    for c1, c2 in groups:
        if (c2 - c1 + 1) > 2:
            continue
        col_mask = caret_mask[:, c1 : c2 + 1].any(axis=1)
        ys = np.where(col_mask)[0]
        if len(ys) < min_h_bottom_clipped:
            continue
        run_s = run_e = best_s = best_e = int(ys[0])
        for y in ys[1:]:
            yi = int(y)
            if yi == run_e + 1:
                run_e = yi
            else:
                if (run_e - run_s) > (best_e - best_s):
                    best_s, best_e = run_s, run_e
                run_s = run_e = yi
        if (run_e - run_s) > (best_e - best_s):
            best_s, best_e = run_s, run_e
        run_len = best_e - best_s + 1
        touches_bottom = best_e >= max(0, sub_h - int(round(10 * scale_y)))
        req_len = min_h_bottom_clipped if touches_bottom else min_h
        if run_len >= req_len:
            bar_lums = lum[best_s : best_e + 1, c1 : c2 + 1]
            if float(np.std(bar_lums)) < 7.5:
                abs_cy = body_y1 + 0.5 * (best_s + best_e)
                nearest_idx = min(range(len(band_cys)), key=lambda i: abs(band_cys[i] - abs_cy))
                n_rows = len(band_cys)
                if nearest_idx <= 1:
                    zone = "top"
                elif nearest_idx >= max(2, n_rows - 2):
                    zone = "bottom"
                else:
                    zone = "middle"
                return {
                    "detected": True,
                    "caret_row_idx": int(nearest_idx),
                    "caret_zone": zone,
                    "caret_y": round(abs_cy, 1),
                    "caret_x": int(x_code_start + c1),
                }

    return {"detected": False, "caret_row_idx": None, "caret_zone": None, "caret_y": None}


def _detect_monochrome_wide_offline_pill(
    img_bgr: np.ndarray,
    *,
    offline_badge_y: int,
    x_code_start: int,
    offline_badge_x_end: int,
    bg_bgr: np.ndarray,
    scale_y: float = 1.0,
) -> bool:
    """
    Accurately detects whether the wide bottom-left Teams `Offline` text pill actually
    overlaps into the code column (`x_code_start .. offline_badge_x_end`), strictly requiring
    MONOCHROME neutral gray pill border/fill pixels (`sat <= 12`) so saturated orange JSON
    strings like `"DIXUI/src/..."` on wrapped `"path":` rows are NEVER misclassified and erased!
    """
    try:
        h = img_bgr.shape[0]
        y2 = min(h, h - int(round(98 * scale_y)))
        x2 = max(x_code_start + 4, offline_badge_x_end)
        pill_roi = img_bgr[offline_badge_y:y2, x_code_start:x2]
        if pill_roi.size == 0:
            return False
        sat = pill_roi.max(axis=2).astype(np.int16) - pill_roi.min(axis=2).astype(np.int16)
        diff = np.max(
            np.abs(pill_roi.astype(np.int16) - bg_bgr.reshape(1, 1, 3).astype(np.int16)),
            axis=2,
        )
        # Orange/green/blue JSON syntax text has sat >= 35; neutral dark-gray Offline pill has sat <= 12
        neutral_fg = (sat <= 12) & (diff >= 16)
        neutral_fill = (sat <= 12) & (diff >= 10)
        colored_fg = (sat >= 24) & (diff >= 22)
        neutral_cnt = int(np.count_nonzero(neutral_fg))
        neutral_cols = int(np.count_nonzero(neutral_fg.any(axis=0)))
        neutral_fill_cnt = int(np.count_nonzero(neutral_fill))
        neutral_fill_cols = int(np.count_nonzero(neutral_fill.any(axis=0)))
        colored_cnt = int(np.count_nonzero(colored_fg))

        # High-confidence red-slashed Offline cloud icon check in left pill box (x=24..x_code_start)
        # Disambiguates genuine Teams Offline pill even when wrapped orange JSON sits right beside it!
        left_x1 = max(0, int(round(24 * scale_y)))
        left_y1 = max(0, h - int(round(136 * scale_y)))
        left_y2 = min(h, h - int(round(94 * scale_y)))
        left_roi = img_bgr[left_y1:left_y2, left_x1:max(left_x1 + 4, x_code_start)]
        red_slash_cnt = 0
        if left_roi.size > 0:
            r_ch = left_roi[:, :, 2].astype(np.int16)
            b_ch = left_roi[:, :, 0].astype(np.int16)
            red_slash_cnt = int(np.count_nonzero(((r_ch - b_ch) > 30) & (r_ch > 100)))
        if red_slash_cnt >= 40 and neutral_fill_cnt >= 350 and neutral_fill_cols >= 18:
            return True

        if colored_cnt >= 35:
            # Saturated JSON text is clearly visible right in this region — NOT occluded by a solid Offline pill!
            return False
        # Wide Offline pill draws a solid neutral gray rounded-rect & gray "Offline" text
        # (1280x1024 yields neutral_cnt~180, neutral_cols~23, neutral_fill_cnt~1160, neutral_fill_cols~37)
        return bool(
            (neutral_cnt >= 130 and neutral_cols >= 18)
            or (neutral_fill_cnt >= 500 and neutral_fill_cols >= 22)
        )
    except Exception:
        return False


def _is_strictly_valid_map_json_line(s: str) -> bool:
    """Checks that a canonicalized `_map.md` line has strictly valid JSON/Markdown syntax."""
    if not s or not _RE_VALID_MAP_SCHEMA_LINE.match(s):
        return False
    if s.startswith('"') and ":" in s:
        _, val = s.split(":", 1)
        v = val.strip()
        if not v:
            return False
        if v.startswith('"'):
            # Must have exactly 2 quotes and end with `"` or `",` (no mid-string `", ` and no trailing `":` / `".`)
            return bool(v.count('"') == 2 and (v.endswith('"') or v.endswith('",')))
        if v in ("[", "{", "[]", "[],"):
            return True
        return bool(re.match(r"^-?\d+,?$", v))
    return True


def score_map_ocr_row(text: str, confidence: float, is_bottom_clipped: bool = False) -> float:
    """
    Consensus quality score for choosing the best OCR copy of line `L` across overlapping captures:
      - Unclipped rows strongly beat bottom-edge-clipped rows (+2.0)
      - Strictly valid closed-schema JSON/markdown syntax strongly beats malformed text (+1.5)
      - Higher OCR confidence breaks ties (+conf)
    """
    s = str(text or "").strip()
    if not s:
        return -1.0
    score = float(confidence or 0.0)
    if not is_bottom_clipped:
        score += 2.0
    if _is_strictly_valid_map_json_line(s):
        score += 1.5
    return round(score, 4)


def _erase_blinking_caret_inplace(body_bgr: np.ndarray, bg_bgr: np.ndarray, scale_y: float = 1.0) -> int:
    """
    Erases Teams' pure-monochrome full-height blinking text cursor caret (`|`, 1-2px wide,
    >= 20px tall, uniform gray/white R==G==B >= 140) in-place before OCR so it is never
    misread as a trailing `1`, `l`, or `|` (e.g. `20164,|` -> `201641,`).
    """
    if body_bgr is None or body_bgr.size == 0:
        return 0
    bh, bw = body_bgr.shape[:2]
    min_h = max(16, int(round(19 * scale_y)))
    sat = body_bgr.max(axis=2).astype(np.int16) - body_bgr.min(axis=2).astype(np.int16)
    lum = body_bgr.mean(axis=2)
    caret_mask = (sat <= 6) & (lum >= 120)
    col_counts = caret_mask.sum(axis=0)
    cand_cols = np.where(col_counts >= min_h)[0]
    if len(cand_cols) == 0:
        return 0

    # Group contiguous candidate columns (caret is strictly 1-3px wide including 1px AA)
    groups: List[Tuple[int, int]] = []
    g0 = int(cand_cols[0])
    prev = g0
    for c in cand_cols[1:]:
        ci = int(c)
        if ci == prev + 1:
            prev = ci
        else:
            groups.append((g0, prev))
            g0 = prev = ci
    groups.append((g0, prev))

    erased = 0
    bg_u8 = np.clip(np.round(bg_bgr), 0, 255).astype(np.uint8)
    for c1, c2 in groups:
        if (c2 - c1 + 1) > 3:
            continue
        # Verify at least one column in this 1-3px group has a single contiguous vertical run >= min_h
        col_mask = caret_mask[:, c1 : c2 + 1].any(axis=1)
        ys = np.where(col_mask)[0]
        if len(ys) < min_h:
            continue
        # Find longest contiguous vertical run
        run_s = int(ys[0])
        run_e = int(ys[0])
        best_s, best_e = run_s, run_e
        for y in ys[1:]:
            yi = int(y)
            if yi == run_e + 1:
                run_e = yi
            else:
                if (run_e - run_s) > (best_e - best_s):
                    best_s, best_e = run_s, run_e
                run_s = run_e = yi
        if (run_e - run_s) > (best_e - best_s):
            best_s, best_e = run_s, run_e
        if (best_e - best_s + 1) >= min_h:
            # Verify the brightest core column has uniform flat intensity along the vertical bar
            # AND is horizontally isolated from adjacent bright characters on at least one side
            inner_s = best_s + 1 if (best_e - best_s) >= 4 else best_s
            inner_e = best_e - 1 if (best_e - best_s) >= 4 else best_e
            col_means = [float(lum[inner_s : inner_e + 1, cc].mean()) for cc in range(c1, c2 + 1)]
            peak_c = c1 + int(np.argmax(col_means))
            bar_lums = lum[inner_s : inner_e + 1, peak_c]
            left_clear = (c1 == 0) or (float(lum[inner_s : inner_e + 1, max(0, c1 - 2) : c1].max()) < 90.0)
            right_clear = (c2 + 1 >= bw) or (float(lum[inner_s : inner_e + 1, c2 + 1 : min(bw, c2 + 3)].max()) < 90.0)
            if float(np.std(bar_lums)) < 14.0 and left_clear and right_clear:
                body_bgr[best_s : best_e + 1, c1 : c2 + 1] = bg_u8
                erased += 1
    return erased


def _detect_and_erase_android_mouse_pointers_inplace(
    body_bgr: np.ndarray,
    bg_bgr: np.ndarray,
    *,
    scale_x: float = 1.0,
    scale_y: float = 1.0,
) -> List[Tuple[int, int, int, int]]:
    """
    Detects and erases parked Android Desktop monochrome mouse pointer arrows in-place
    and returns their relative bounding boxes `[(x1, y1, x2, y2), ...]` inside `body_bgr`.
    Strictly preserves colored syntax text (`sat >= 22`) so adjacent orange JSON strings,
    green numbers, and blue headings remain intact while preventing the pointer from
    bridging rows or poisoning the gutter separator channel.
    """
    if body_bgr is None or body_bgr.size == 0:
        return []
    # Only applies to dark-mode editors whose background is dark gray (`bg_lum >= 20`)
    bg_lum = float(np.mean(bg_bgr))
    if bg_lum < 18.0 or bg_lum > 85.0:
        return []
    lum = body_bgr.mean(axis=2)
    sat = body_bgr.max(axis=2).astype(np.int16) - body_bgr.min(axis=2).astype(np.int16)
    black_core = ((lum <= max(14.0, bg_lum - 14.0)) & (sat <= 12)).astype(np.uint8)
    if int(np.count_nonzero(black_core)) < 20:
        return []

    nl, labels, stats, _ = cv2.connectedComponentsWithStats(black_core)
    if nl <= 1:
        return []

    min_area = max(18, int(round(20 * scale_x * scale_y)))
    max_w = max(24, int(round(44 * scale_x)))
    max_h = max(26, int(round(50 * scale_y)))
    bg_u8 = np.clip(np.round(bg_bgr), 0, 255).astype(np.uint8)
    k_sz = max(7, int(round(9 * max(scale_x, scale_y))) | 1)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k_sz, k_sz))
    bboxes: List[Tuple[int, int, int, int]] = []

    for lbl in range(1, nl):
        bx, by, bw, bh, area = stats[lbl]
        if area < min_area or bw > max_w or bh > max_h:
            continue
        comp_mask = (labels == lbl).astype(np.uint8)
        dil = cv2.dilate(comp_mask, kernel, iterations=1) > 0
        white_rim = dil & (lum >= 115.0) & (sat <= 18)
        if int(np.count_nonzero(white_rim)) < 16:
            continue
        # Also expand 2px around the detected white rim so sharp pointed arrow tips and
        # outer anti-aliased corner halos (lum 53..70) are 100% erased while preserving
        # adjacent colored syntax text (`sat >= 17`).
        rim_halo = cv2.dilate(white_rim.astype(np.uint8), np.ones((5, 5), dtype=np.uint8), iterations=1) > 0
        erase_mask = (
            (comp_mask > 0)
            | ((dil | rim_halo) & (sat <= 16) & (np.abs(lum - bg_lum) >= 6.0))
            | (dil & (sat <= 20) & ((lum >= 100.0) | (lum <= 22.0)))
        )
        body_bgr[erase_mask] = bg_u8
        ys_m, xs_m = np.where(erase_mask)
        if len(xs_m) > 0:
            bboxes.append((int(xs_m.min()), int(ys_m.min()), int(xs_m.max()), int(ys_m.max())))
        else:
            bboxes.append((int(bx), int(by), int(bx + bw), int(by + bh)))
    return bboxes


def _erase_android_mouse_pointer_inplace(
    body_bgr: np.ndarray,
    bg_bgr: np.ndarray,
    *,
    scale_x: float = 1.0,
    scale_y: float = 1.0,
) -> int:
    """
    Detects and erases a parked Android Desktop monochrome mouse pointer arrow
    (compact 12..44px x 14..50px solid near-black core `lum <= 14, sat <= 12` surrounded
    by a crisp neutral-white outline `lum >= 115, sat <= 18`) in-place before row banding
    and OCR. Strictly preserves colored syntax text (`sat >= 22`) so adjacent orange JSON
    strings, green numbers, and blue headings remain intact while preventing the pointer
    from bridging two adjacent rows into one garbled band!
    """
    return len(
        _detect_and_erase_android_mouse_pointers_inplace(
            body_bgr, bg_bgr, scale_x=scale_x, scale_y=scale_y
        )
    )


def _reconcile_occluded_gutter_rows(
    row_slots: List[Optional[int]],
    band_cys: List[float],
    rm_to_raw_gut: Dict[int, int],
    above_offline_flags: List[bool],
    gutter_pointer_y_ranges: List[Tuple[float, float]],
    pitch_y: float = 27.0,
) -> Tuple[List[Optional[int]], int]:
    """
    Prevents a gutter digit occluded/erased by a parked mouse pointer (e.g. digit `5` erased
    while digits `4` and `6` remain crisp) from being misclassified as a soft-wrapped
    continuation row — which would otherwise shift all preceding lines by +1 (`top_line=2`
    instead of `1`) and concatenate line 5 onto line 4!

    Two exact proofs:
      1. Bracketing missing-number proof: between any two consecutive recognized gutter anchors
         `(r_a, n_a)` and `(r_b, n_b)` with `n_b > n_a`, if `(n_b - n_a - 1)` exceeds the number
         of currently anchored rows strictly between them, the missing logical line count MUST
         come from the un-anchored rows between `r_a` and `r_b` (promoted 1-to-1 when counts match,
         or prioritized by overlap with `gutter_pointer_y_ranges`).
      2. Edge pointer-overlap proof: an un-anchored row outside the recognized anchor bracket
         whose `cy` directly overlaps a detected mouse pointer in the gutter column is promoted.
    """
    n_rows = len(row_slots)
    if n_rows == 0:
        return list(row_slots), 0

    promoted: set[int] = set()
    pad_y = max(6.0, 0.35 * float(pitch_y or 27.0))

    def _overlaps_gutter_pointer(cy_v: float) -> bool:
        return any((py1 - pad_y) <= cy_v <= (py2 + pad_y) for py1, py2 in gutter_pointer_y_ranges)

    def _dist_to_gutter_pointer(cy_v: float) -> float:
        if not gutter_pointer_y_ranges:
            return 1e9
        return min(
            0.0 if py1 <= cy_v <= py2 else min(abs(cy_v - py1), abs(cy_v - py2))
            for py1, py2 in gutter_pointer_y_ranges
        )

    anchors = sorted(
        [(idx, int(num)) for idx, num in rm_to_raw_gut.items() if 0 <= idx < n_rows and int(num) > 0],
        key=lambda kv: kv[0],
    )

    # 1. Bracketing missing-number proof across consecutive recognized gutter anchors
    for ai in range(len(anchors) - 1):
        r_a, n_a = anchors[ai]
        r_b, n_b = anchors[ai + 1]
        if r_b <= r_a + 1 or n_b <= n_a:
            continue
        # Guard against single-row OCR typo spikes (e.g. `14` misread as `141`)
        if (n_b - n_a) > (r_b - r_a):
            continue
        k_anchored_between = sum(1 for r in range(r_a + 1, r_b) if row_slots[r] is not None)
        unanchored_between = [
            r for r in range(r_a + 1, r_b)
            if row_slots[r] is None and (r < len(above_offline_flags) and above_offline_flags[r])
        ]
        missing_logical = (n_b - n_a - 1) - k_anchored_between
        if missing_logical <= 0 or not unanchored_between:
            continue
        if missing_logical >= len(unanchored_between):
            promoted.update(unanchored_between)
        else:
            # Prefer rows overlapping a detected gutter mouse pointer, then closest to pointer
            ranked = sorted(
                unanchored_between,
                key=lambda r: (0 if _overlaps_gutter_pointer(band_cys[r]) else 1, _dist_to_gutter_pointer(band_cys[r]), r),
            )
            promoted.update(ranked[:missing_logical])

    # 2. Edge pointer-overlap proof (mouse pointer sitting on top-most or bottom-most guttered row)
    if gutter_pointer_y_ranges:
        first_anchor_r = anchors[0][0] if anchors else n_rows
        last_anchor_r = anchors[-1][0] if anchors else -1
        for r in range(n_rows):
            if row_slots[r] is not None or r in promoted:
                continue
            if not (r < len(above_offline_flags) and above_offline_flags[r]):
                continue
            if (r < first_anchor_r or r > last_anchor_r) and _overlaps_gutter_pointer(band_cys[r]):
                promoted.add(r)

    if not promoted:
        return list(row_slots), 0

    new_slots: List[Optional[int]] = []
    next_slot = 0
    for r in range(n_rows):
        if row_slots[r] is not None or r in promoted:
            new_slots.append(next_slot)
            next_slot += 1
        else:
            new_slots.append(None)
    return new_slots, len(promoted)


def _split_oversized_row_bands(
    raw_bands: List[Tuple[int, int]],
    diff_gut: np.ndarray,
    diff_body: np.ndarray,
    scale_y: float = 1.0,
) -> List[Tuple[int, int]]:
    """
    Prevents any tall bridged band (`bh >= 34 * scale_y`, e.g. from a lingering cursor,
    caret, or overlay spanning two adjacent rows) from merging two logical lines into one
    garbled OCR strip. Splits using cleanly separated left-gutter digit bands first, with
    a fallback to local minimum body-ink valleys at ~27px pitch.
    """
    max_single_h = max(28, int(round(34 * scale_y)))
    pitch_nom = 27.0 * scale_y
    out: List[Tuple[int, int]] = []

    for by1, by2 in raw_bands:
        bh = by2 - by1
        if bh < max_single_h:
            out.append((by1, by2))
            continue

        # 1. Check cleanly separated gutter digit sub-bands inside [by1:by2]
        g_sub = np.count_nonzero(diff_gut[by1:by2, :] > 22, axis=1) >= 2 if diff_gut.size > 0 else np.array([], dtype=bool)
        g_bands: List[Tuple[int, int]] = []
        in_g, gy0 = False, 0
        for gi in range(len(g_sub)):
            if g_sub[gi] and not in_g:
                in_g, gy0 = True, gi
            elif not g_sub[gi] and in_g:
                in_g = False
                if gi - gy0 >= 4:
                    g_bands.append((by1 + gy0, by1 + gi))
        if in_g and (len(g_sub) - gy0) >= 4:
            g_bands.append((by1 + gy0, by2))

        if len(g_bands) >= 2:
            # Split cleanly at the midpoints between consecutive gutter digit bands
            cuts = [by1]
            for gi in range(len(g_bands) - 1):
                cuts.append(int(round(0.5 * (g_bands[gi][1] + g_bands[gi + 1][0]))))
            cuts.append(by2)
            for ci in range(len(cuts) - 1):
                s1, s2 = cuts[ci], cuts[ci + 1]
                if s2 - s1 >= 4:
                    out.append((s1, s2))
            continue

        # 2. Fallback: split by body-ink local minima near multiples of nominal pitch_y (~27px)
        k_rows = max(2, int(round(float(bh) / max(12.0, pitch_nom))))
        b_counts = np.count_nonzero(diff_body[by1:by2, :] > 22, axis=1) if diff_body.size > 0 else np.zeros(bh, dtype=np.int32)
        cuts = [by1]
        for seg_i in range(1, k_rows):
            est = int(round(seg_i * (float(bh) / float(k_rows))))
            lo = max(4, est - int(round(7 * scale_y)))
            hi = min(bh - 4, est + int(round(7 * scale_y)))
            if hi > lo and len(b_counts) >= hi:
                min_rel = lo + int(np.argmin(b_counts[lo:hi]))
            else:
                min_rel = est
            cuts.append(by1 + min_rel)
        cuts.append(by2)
        for ci in range(len(cuts) - 1):
            s1, s2 = cuts[ci], cuts[ci + 1]
            if s2 - s1 >= 4:
                out.append((s1, s2))

    return out


def _estimate_monospace_char_count(
    row_diff: Optional[np.ndarray],
    text_hint: str = "",
    char_pitch_x: float = 11.51,
) -> Optional[float]:
    """
    Estimates the exact character count of a single Teams monospace code row from its
    horizontal foreground ink pixel span (`span = x_max - x_min + 1`).
    Calibrated on Teams Dark Mode (`char_pitch_x ≈ 11.51px`):
      - Comma-terminated rows (`"partFileBytes": 344489,`): end_pad ≈ 5.8px
      - Non-comma rows (`"bytes": 4632`, `...custom-`): end_pad ≈ 7.8px
    Yields accuracy within ±0.22 chars on 100% of intact lines, catching every single
    PP-OCRv3 CTC dropped/duplicated character (`34489` vs `344489`, `999` vs `9999`,
    `mailConsentModal` vs `EmailConsentModal`, `sSummaryPage` vs `SummaryPage`).
    """
    if row_diff is None or row_diff.size == 0 or char_pitch_x <= 1.0:
        return None
    fg = row_diff > 22
    xs = np.where(fg.any(axis=0))[0]
    if len(xs) < 12:
        return None
    span = float(xs.max() - xs.min() + 1)
    scale = char_pitch_x / 11.51
    stripped = str(text_hint or "").strip()
    end_pad = (5.8 if stripped.endswith((",", ".", ";", ":")) else 7.8) * scale
    return (span - end_pad) / char_pitch_x + 1.0


def _verify_monospace_letter_case(text: str, row_diff: np.ndarray, char_pitch_x: float = 11.51) -> str:
    """
    Uses exact inner-cell `[+2..-2]` top-ink y-coordinates in Teams' fixed-width monospace font
    to eliminate PP-OCRv3's upper/lowercase confusion on visually similar letters
    (`c/C`, `o/O`, `p/P`, `s/S`, `u/U`, `v/V`, `w/W`, `x/X`, `z/Z`) — e.g. fixing `DIxUI` -> `DIXUI`,
    `preview.jSx` -> `preview.jsx`, and wrapped `TermsAndconditions` -> `TermsAndConditions`.

    Strictly verifies that `len(stripped)` matches the monospace pixel-width character count
    within `±0.45` chars BEFORE adjusting any letter case so a dropped/inserted character can
    NEVER shift the character-cell grid and corrupt casing (`mailCOnsentMOdal`, `cUstom-`).
    """
    if not text or row_diff is None or row_diff.size == 0:
        return text
    stripped = text.strip()
    is_kv_line = bool(stripped.startswith('"') and ":" in stripped)
    is_wrapped_str = bool(
        not is_kv_line
        and (
            stripped.startswith('"')
            or stripped.endswith('"')
            or stripped.endswith('",')
            or stripped.endswith('".')
            or stripped.endswith('":')
        )
    )
    if len(stripped) < 10 or (not is_kv_line and not is_wrapped_str):
        return text

    fg = row_diff > 22
    xs_all = np.where(fg.any(axis=0))[0]
    if len(xs_all) < 20:
        return text

    est_chars = _estimate_monospace_char_count(row_diff, stripped, char_pitch_x=char_pitch_x)
    if est_chars is None or abs(est_chars - len(stripped)) >= 0.45:
        # Length disagrees with pixel span (dropped or extra char) — do NOT shift-corrupt casing!
        return text

    span = float(xs_all.max() - xs_all.min() + 1)
    scale = char_pitch_x / 11.51
    end_pad = (5.8 if stripped.endswith((",", ".", ";", ":")) else 7.8) * scale
    est_pitch = (span - end_pad) / max(1, len(stripped) - 1)
    if not (0.94 * char_pitch_x <= est_pitch <= 1.06 * char_pitch_x):
        return text

    x0 = float(xs_all.min()) - (2.0 * scale if stripped.startswith('"') else 1.2 * scale)
    ys_top: List[Optional[int]] = []
    for i in range(len(stripped)):
        # Use 1.2px inner margin (not 2.0px) so wide-top capitals (`W`, `V`, `X`) keep their outer top stems!
        cx1 = max(0, int(round(x0 + i * est_pitch + 1.2 * scale)))
        cx2 = min(fg.shape[1], int(round(x0 + (i + 1) * est_pitch - 1.2 * scale)))
        if cx2 <= cx1:
            ys_top.append(None)
            continue
        ys = np.where(fg[:, cx1:cx2].any(axis=1))[0]
        ys_top.append(int(ys.min()) if len(ys) > 0 else None)

    cap_ys = [ys_top[i] for i, ch in enumerate(stripped) if ch in _UNAMBIGUOUS_CAP_LETTERS and ys_top[i] is not None]
    xh_ys = [ys_top[i] for i, ch in enumerate(stripped) if ch in _UNAMBIGUOUS_XHEIGHT_LETTERS and ys_top[i] is not None]
    if not xh_ys:
        return text
    if not cap_ys:
        # Lines like `"name": "VoiceSignatureService.ts",` or `"path": "src/entities/Organization",`
        # contain ONLY case-ambiguous uppercase letters (`O, S, P, V, C`). In Teams' monospace font,
        # double quotes `"`, digits `0-9`, and `t` sit at exact cap-height (identical top-y to `O/S/P/V/C`)!
        cap_ys = [ys_top[i] for i, ch in enumerate(stripped) if ch in _CAP_HEIGHT_FALLBACK_CHARS and ys_top[i] is not None]
    xh_med = float(np.median(xh_ys))
    if cap_ys:
        cap_med = float(np.median(cap_ys))
    else:
        cap_med = xh_med - (3.0 * scale)
    if (xh_med - cap_med) < 2.0:
        return text
    mid_y = 0.5 * (cap_med + xh_med)

    # Adjust letters inside JSON string VALUE (or full wrapped string segment)
    start_verify = (stripped.find(":") + 1) if is_kv_line else (1 if stripped.startswith('"') else 0)
    out = list(stripped)
    for i in range(start_verify, len(stripped)):
        ch = stripped[i]
        yt = ys_top[i]
        if ch in _CASE_AMBIGUOUS_LETTERS and yt is not None:
            if yt <= mid_y - 0.35:
                out[i] = ch.upper()
            elif yt >= mid_y + 0.35:
                out[i] = ch.lower()

    leading_ws = text[: len(text) - len(text.lstrip())]
    return leading_ws + "".join(out)


def _row_has_trailing_comma_ink(row_diff: np.ndarray) -> bool:
    """Checks if the rightmost ink cluster in a JSON row is a low-baseline comma `,`."""
    if row_diff is None or row_diff.size == 0:
        return False
    rh, rw = row_diff.shape[:2]
    fg = row_diff > 22
    xs = np.where(fg.any(axis=0))[0]
    if len(xs) == 0:
        return False
    x_end = int(xs.max())
    x_start = max(0, x_end - 5)
    tail = fg[:, x_start : x_end + 1]
    ys = np.where(tail.any(axis=1))[0]
    if len(ys) == 0:
        return False
    # A comma sits purely in the lower half of the row (y_min >= 52% of row height)
    return int(ys.min()) >= int(rh * 0.50) and int(ys.max()) >= int(rh * 0.65)


def _resolve_canonical_map_key(raw_k: str, raw_v: str = "") -> Optional[str]:
    """Resolves an OCR'd JSON key name to its canonical closed-schema key, or None if unrecognized."""
    k_lookup = re.sub(r"[^a-z0-9_#]", "", str(raw_k or "").strip().lower())
    v_str = str(raw_v or "").strip()
    if not k_lookup:
        if re.match(r"^\d+[,.;:]?$", v_str):
            return "#"
        return None
    if k_lookup in CANONICAL_MAP_JSON_KEYS:
        return CANONICAL_MAP_JSON_KEYS[k_lookup]
    # Cursor-clipped left edges of `"bytes": N` (`"rvtes"`, `"vtes"`, `"utes"`, etc.) and `"path": "..."` (`"rath"`, `"ath"`)
    if re.match(r"^[a-z]{1,4}tes$", k_lookup) and re.match(r"^\d+[,.;:]?$", v_str):
        return "bytes"
    if re.match(r"^[a-z]?ath$", k_lookup) and v_str.startswith('"'):
        return "path"
    if len(k_lookup) >= 3:
        close = difflib.get_close_matches(k_lookup, CANONICAL_MAP_JSON_KEYS.keys(), n=1, cutoff=0.72)
        if close:
            return CANONICAL_MAP_JSON_KEYS[close[0]]
    return None


def canonicalize_map_line(
    raw_text: str,
    row_diff: Optional[np.ndarray] = None,
    *,
    char_pitch_x: float = 11.55,
    indent_prefix: str = "",
    allow_close_unterminated: bool = True,
) -> str:
    """
    Canonicalizes a single (or post-merge complete logical) `_map.md` line using the closed
    Analyzer JSON schema, monospace underscore width verification, and cap-height letter-case
    verification.

    Set `allow_close_unterminated=False` when processing an intermediate visual row whose next
    visual row is a soft-wrapped continuation so a premature closing `",` is NEVER injected mid-string.
    """
    s = str(raw_text or "").translate(_FW_TO_ASCII).strip()
    if not s:
        return ""

    low_ns = re.sub(r"\s+", "", s.lower()).replace("0", "o")
    if "codescan_map_start" in low_ns or "scan_map_start" in low_ns:
        return "<!-- CODESCAN_MAP_START -->"
    if "codescan_map_end" in low_ns or "scan_map_end" in low_ns:
        return "<!-- CODESCAN_MAP_END -->"

    # Markdown fenced JSON open/close
    if _RE_JSON_FENCE_OPEN.match(s):
        return "```json"
    if s in ("```", "``", "'''", '"""') and row_diff is not None and row_diff.shape[1] <= 48:
        return "```"

    # Top-level Markdown Heading (# Project (Bundle Map))
    if s.startswith("#"):
        s = re.sub(r"^#\s*", "# ", s)
        return s

    # Markdown blockquote header lines (Lines 3-5: italic green in Teams)
    if s.startswith(">") or re.match(r"^\*\*Generated by\b", s, re.IGNORECASE):
        if not s.startswith(">"):
            s = "> " + s
        # Repair italic `|` misread as `/`, `1`, `I`, or `l` between bold segments
        s = re.sub(r"(\*\*)\s*[/|1Il]\s*", r"\1 | ", s)
        # Repair bold numeric tokens where italic `8` was misread as `g` or spaces crept inside digits
        def _clean_bold_num(m: re.Match) -> str:
            val = m.group(2).translate(_DIGIT_OCR_FIX).strip()
            val = re.sub(r"(\d)\s+(\d)", r"\1\2", val)
            return m.group(1) + val + m.group(3)

        s = re.sub(
            r"(\b(?:Total Parts|Total Project Files|Total Lines|Total Characters)\s*:\s*\*\*)([^*]+)(\*\*)",
            _clean_bold_num,
            s,
            flags=re.IGNORECASE,
        )
        s = _RE_ISO_TS_BAD_Z.sub(r"\1Z", s)
        return s

    # Pure structural JSON delimiter lines
    if s in ("{", "}", "},", "[", "]", "],"):
        return indent_prefix + s

    # Strip stray leading pointer/hover bullets (`·`, `•`, `*`) immediately before a JSON key quote
    s = re.sub(r'^[·•*]+\s*(?=")', "", s)
    # Normalize cursor-corrupted empty/quote-only `"#"` key like `""":30,` -> `"": 30,`
    s = re.sub(r'^"["#]+"\s*([:;.\-])\s*(\d+)', r'"#"\1 \2', s)

    # JSON key: value lines (tolerates OCR separator `.` / `;` / `-`, dropped `#` in `"": 5,`,
    # AND dropped colon `:` in closed-schema lines like `"#" 111.`, `"partIndex"5,`, `"rath""..."`)
    raw_k_m: Optional[str] = None
    raw_v_m: Optional[str] = None
    m_kv = _RE_JSON_KV.match(s)
    if m_kv:
        raw_k_m = (m_kv.group(1) if m_kv.group(1) is not None else m_kv.group(3)) or ""
        raw_v_m = (m_kv.group(2) if m_kv.group(2) is not None else m_kv.group(4)) or ""
        # Only accept `-` separator when key resolves to a canonical map key (prevents mangling non-KV lines)
        if re.match(r'^[+\-|•·*]?\s*"[^"]*"\s*-', s) and _resolve_canonical_map_key(raw_k_m, raw_v_m) is None:
            raw_k_m, raw_v_m = None, None
    if raw_k_m is None:
        cand_nc = _RE_JSON_KV_NO_COLON.match(s)
        if cand_nc and _resolve_canonical_map_key(cand_nc.group(1), cand_nc.group(2)) is not None:
            raw_k_m, raw_v_m = cand_nc.group(1), cand_nc.group(2)

    if raw_k_m is not None:
        raw_k = raw_k_m.strip()
        raw_v = (raw_v_m or "").strip()
        k_norm = _resolve_canonical_map_key(raw_k, raw_v) or raw_k

        if k_norm == "schemaVersion":
            raw_v = re.sub(r'"1\.[oO]"', '"1.0"', raw_v)
            if raw_v.endswith((".", ":", ";")):
                raw_v = raw_v[:-1] + ","
            elif raw_v.endswith('"'):
                raw_v = raw_v + ","
        elif k_norm == "generatedAt":
            raw_v = _RE_ISO_TS_BAD_Z.sub(r"\1Z", raw_v)
            if raw_v.endswith((".", ":", ";")):
                raw_v = raw_v[:-1] + ","
            elif raw_v.endswith('"'):
                raw_v = raw_v + ","
        elif k_norm in ("parts", "directoryStructure", "files"):
            if raw_v in ("[", "［", "l", "I", "-"):
                raw_v = "["
            elif raw_v in ("[]", "[],"):
                raw_v = raw_v
        elif k_norm == "code_scan_index":
            raw_v = "{"
        elif k_norm in INT_MAP_JSON_KEYS:
            has_punct = raw_v.endswith((",", ".", ";", ":"))
            core = raw_v.rstrip(",.;:").strip().strip('"')
            fixed_digits = core.translate(_DIGIT_OCR_FIX)
            fixed_digits = re.sub(r"[^0-9]", "", fixed_digits)
            if fixed_digits:
                if has_punct or k_norm in NON_FINAL_OBJECT_KEYS:
                    raw_v = f"{fixed_digits},"
                elif k_norm == "bytes":
                    raw_v = fixed_digits
                else:
                    raw_v = f"{fixed_digits}," if _row_has_trailing_comma_ink(row_diff) else fixed_digits
        else:
            # String value (projectName, generatedBy, totalSize, fileName, part, partSize, path, name, folderSlug)
            # Strip trailing cursor/hover debris appended after a valid closed string value
            # (e.g., `"kube-configmap.yml",c-`, `"AgentLicense.ts","`, `"3506870_TAWL2_CA_AA_Rx.sql","-"`,
            # `"Notificationcontext.ts"...`, `"src/services",?`).
            if raw_v.startswith('"') and raw_v.count('"') >= 2:
                m_trail_junk = re.match(
                    r'^("[^"]+")\s*(?:[,.:;]\s*["\',.:;\-?_~`|•·*cCsSoO0]{1,6}|["\',.:;\-?_~`|•·*]{2,6})\s*$',
                    raw_v,
                )
                if m_trail_junk:
                    raw_v = m_trail_junk.group(1) + (
                        "," if (k_norm in NON_FINAL_OBJECT_KEYS or _row_has_trailing_comma_ink(row_diff)) else ""
                    )

            # Repair mid-string stray `", ` or `". ` artifacts if any crept into a path
            if k_norm == "path" and raw_v.count('"') >= 3:
                m_split_p = re.match(r'^"([^"]*?)"\s*[,.:;]\s+([^"]+)"([,.:;]?)$', raw_v)
                if m_split_p:
                    raw_v = f'"{m_split_p.group(1)}{m_split_p.group(2)}"{m_split_p.group(3) or ","}'

            # Normalize trailing `":`, `";`, or `".` misread from `",`
            if raw_v.endswith((".", ":", ";")) and raw_v.count('"') >= 2 and raw_v[:-1].endswith('"'):
                raw_v = raw_v[:-1] + ("," if (k_norm in NON_FINAL_OBJECT_KEYS or _row_has_trailing_comma_ink(row_diff)) else "")
            elif raw_v.startswith('"') and raw_v.endswith('"') and raw_v.count('"') >= 2:
                if k_norm in NON_FINAL_OBJECT_KEYS or _row_has_trailing_comma_ink(row_diff):
                    raw_v = raw_v + ","
            elif allow_close_unterminated and raw_v.startswith('"') and not raw_v.endswith((",", '"')):
                # Repair truncated closing quote ONLY when this is the final complete logical line
                raw_v = raw_v + ('",' if k_norm in NON_FINAL_OBJECT_KEYS else '"')

            if k_norm in ("path", "name", "fileName"):
                raw_v = _RE_JSON_EXT_TYPO.sub(r'.json\1', raw_v)
                raw_v = _RE_FILE_EXT_SPACE_OCR.sub(r'\1.\2\3', raw_v)
                raw_v = _RE_URL_OCR_ONE.sub(r'\1l', raw_v)
                if k_norm == "name":
                    raw_v = re.sub(r'^",([A-Za-z][A-Za-z0-9._-]*")', r'".\1', raw_v)
            if k_norm == "path":
                raw_v = re.sub(r"\s*/\s*", "/", raw_v)
                raw_v = re.sub(r"/_test\s+_/", "/__test__/", raw_v)
                raw_v = re.sub(r"/_TEST\s+_/", "/__TEST__/", raw_v)

        rebuilt = f'"{k_norm}": {raw_v}' if raw_v else f'"{k_norm}":'
        if row_diff is not None and row_diff.size > 0:
            if k_norm in ("path", "name", "fileName", "projectName", "folderSlug"):
                rebuilt = _restore_monospace_underscores(rebuilt, row_diff, char_pitch_x)
                rebuilt = _verify_monospace_letter_case(rebuilt, row_diff, char_pitch_x)
        return indent_prefix + rebuilt

    # Soft-wrapped JSON string continuation line (either starting with `"` or tail fragment ending with `"`, `",`, `":`, `".`, `";`)
    if (
        s.startswith('"')
        or s.endswith('"')
        or s.endswith('",')
        or s.endswith('".')
        or s.endswith('":')
        or s.endswith('";')
    ):
        if s.endswith(('".', '":', '";')):
            s = s[:-1] + ","
        s = _RE_JSON_EXT_TYPO.sub(r'.json\1', s)
        s = _RE_FILE_EXT_SPACE_OCR.sub(r'\1.\2\3', s)
        s = re.sub(r"\s*/\s*", "/", s)
        s = re.sub(r"/_test\s+_/", "/__test__/", s)
        s = re.sub(r"/_TEST\s+_/", "/__TEST__/", s)
        if row_diff is not None and row_diff.size > 0:
            s = _restore_monospace_underscores(s, row_diff, char_pitch_x)
            s = _verify_monospace_letter_case(s, row_diff, char_pitch_x)

    return indent_prefix + s


def _clean_gutter_digits(raw: str) -> str:
    s = str(raw or "").translate(_FW_TO_ASCII).strip()
    s = s.translate(_DIGIT_OCR_FIX)
    return re.sub(r"\D+", "", s)


def scan_map_frame_fast(
    image_input: Any,
    fallback_top_line: int = 0,
    fallback_file_name: str = "",
    frame_id: str = "",
    page_index: int = 0,
) -> Dict[str, Any]:
    """
    High-precision, batched (~1s/frame) OCR scanner dedicated to `[project]_map.md` frames.
    Returns the same structured contract as `extract_capture_image_metadata_markers`
    (`logical_rows`, `top_line`, `bottom_line`, `has_codescan_map_start`, `has_codescan_map_end`,
    `codescan_map_start_line`, `codescan_map_end_line`, `detected_title_bar_file_name`, `scan_mode`).
    """
    from ocr_engine import (
        compute_editor_code_x_end,
        correct_gutter_sequence,
        decode_short_code_glyphs,
        detect_editor_gutter_geometry,
        get_rapid_ocr,
    )

    img_path: Optional[Path] = None
    img_bgr: Optional[np.ndarray] = None
    cache_key: Optional[Tuple[str, str]] = None

    if isinstance(image_input, (str, Path)):
        p_cand = Path(str(image_input))
        if p_cand.exists() and p_cand.is_file():
            img_path = p_cand
            try:
                raw_b = p_cand.read_bytes()
                cache_key = (p_cand.name, hashlib.sha256(raw_b).hexdigest())
                with _MAP_FRAME_CACHE_LOCK:
                    cached = _MAP_FRAME_CACHE.get(cache_key)
                if cached is not None:
                    return json.loads(json.dumps(cached))
                img_bgr = cv2.imdecode(np.frombuffer(raw_b, dtype=np.uint8), cv2.IMREAD_COLOR)
            except Exception:
                img_bgr = cv2.imread(str(p_cand))
    elif isinstance(image_input, (bytes, bytearray)) and len(image_input) > 64:
        img_bgr = cv2.imdecode(np.frombuffer(image_input, dtype=np.uint8), cv2.IMREAD_COLOR)
    elif isinstance(image_input, np.ndarray):
        img_bgr = image_input.copy()

    if img_bgr is None or img_bgr.size == 0:
        return {
            "is_map_file": True,
            "has_codescan_map_start": False,
            "has_codescan_map_end": False,
            "codescan_map_start_line": 0,
            "codescan_map_end_line": 0,
            "detected_title_bar_file_name": "",
            "detected_title_bar_part": 0,
            "actual_part_number": 0,
            "title_bar_file_name": fallback_file_name or "",
            "codescan_starts": [],
            "codescan_ends": [],
            "logical_rows": [],
            "top_line": int(fallback_top_line or 0),
            "bottom_line": int(fallback_top_line or 0),
            "logical_rows_count": 0,
            "scan_mode": "unavailable",
        }

    h, w = img_bgr.shape[:2]
    dpi_scale = (h / 1080.0) if h < 720 else 1.0
    scale_x = dpi_scale
    scale_y = dpi_scale

    geom = detect_editor_gutter_geometry(img_bgr, scale_x, scale_y)
    is_dark_editor = bool(geom.get("bg_gray", 255) < 68 and geom.get("has_gutter_column") and h >= 500)
    ocr = get_rapid_ocr()
    rec_fn = getattr(ocr, "text_recognizer", None) if ocr is not None else None

    if not is_dark_editor or rec_fn is None:
        # Non-dark-mode or test-synthetic image: fall back cleanly to universal extractor + canonicalizer
        from dag_nodes.markdown_tag_parser_node import extract_capture_image_metadata_markers

        fb = extract_capture_image_metadata_markers(
            str(img_path) if img_path is not None else img_bgr,
            fallback_top_line=fallback_top_line,
            fallback_file_name=fallback_file_name,
            frame_id=frame_id,
            page_index=page_index,
        )
        for row in fb.get("logical_rows") or []:
            row["text"] = canonicalize_map_line(row.get("text") or "")
            low_ns = re.sub(r"\s+", "", row["text"].lower()).replace("0", "o")
            if "codescan_map_start" in low_ns or "scan_map_start" in low_ns:
                fb["has_codescan_map_start"] = True
                if not fb.get("codescan_map_start_line"):
                    fb["codescan_map_start_line"] = int(row.get("line_number") or 0)
            if "codescan_map_end" in low_ns or "scan_map_end" in low_ns:
                fb["has_codescan_map_end"] = True
                fb["codescan_map_end_line"] = int(row.get("line_number") or 0)
        return fb

    # 1. Exact dark-mode editor boundaries (extend down to h - 94 so bottom 2 rows + CODESCAN_MAP_END are NEVER clipped,
    #    and strictly exclude the right-edge Teams scrollbar track `x >= w - 54` so the traveling thumb dot `•` never merges rows or stretches braces!)
    x_code_start = int(geom["x_code_start"])
    code_col0_x = float(geom["code_left_x"])
    x_code_end = compute_editor_code_x_end(w, x_code_start, scale_x)
    body_y1 = max(0, int(round(294 * scale_y)))
    body_y2 = min(h, h - int(round(94 * scale_y)))
    # The floating bottom-left Cloud/Offline pill sits at y >= h - 136 (gutter) and extends into
    # code column x < 146 ONLY when the wider "Offline" text pill is visible (y >= h - 132).
    offline_gutter_y = h - int(round(138 * scale_y))
    offline_badge_y = h - int(round(130 * scale_y))
    offline_badge_x_end = int(round(146 * scale_x))
    # Detect whether the wide "Offline" badge is actually painted into the code column
    # (strictly checks monochrome neutral gray pill pixels so orange JSON strings like `"DIX` are NEVER erased!)
    body_slice = img_bgr[body_y1:body_y2, x_code_start:x_code_end]
    bg_bgr = np.median(body_slice.reshape(-1, 3), axis=0)
    has_wide_offline_pill = _detect_monochrome_wide_offline_pill(
        img_bgr,
        offline_badge_y=offline_badge_y,
        x_code_start=x_code_start,
        offline_badge_x_end=offline_badge_x_end,
        bg_bgr=bg_bgr,
        scale_y=scale_y,
    )
    # Also detect bottom-left Teams Offline/Cloud-sync overlay in the gutter zone (even when
    # the narrow Cloud icon doesn't cross x_code_start) so Offline-band rows are flagged clipped.
    offline_overlay_detected = bool(has_wide_offline_pill)
    if not offline_overlay_detected:
        try:
            ov_x1 = max(0, int(round(20 * scale_x)))
            ov_y1 = max(0, h - int(round(138 * scale_y)))
            ov_y2 = min(h, h - int(round(92 * scale_y)))
            ov_roi = img_bgr[ov_y1:ov_y2, ov_x1:max(ov_x1 + 4, x_code_start)]
            if ov_roi.size > 0:
                ov_r = ov_roi[:, :, 2].astype(np.int16)
                ov_b = ov_roi[:, :, 0].astype(np.int16)
                ov_sat = ov_roi.max(axis=2).astype(np.int16) - ov_roi.min(axis=2).astype(np.int16)
                ov_diff = np.max(
                    np.abs(ov_roi.astype(np.int16) - bg_bgr.reshape(1, 1, 3).astype(np.int16)),
                    axis=2,
                )
                red_slash_ov = int(np.count_nonzero(((ov_r - ov_b) > 30) & (ov_r > 100)))
                neutral_pill_ov = int(np.count_nonzero((ov_sat <= 12) & (ov_diff >= 10)))
                if red_slash_ov >= 35 or neutral_pill_ov >= 450:
                    offline_overlay_detected = True
        except Exception:
            pass
    char_pitch_x = 11.51 * scale_x

    # Erase any parked Android mouse pointer arrow across BOTH gutter and code body (`0 : x_code_end`),
    # pure-monochrome blinking Teams cursor caret (`|`), AND pure-red spellcheck squiggly underlines
    # from the code body BEFORE ink projection/OCR so none can bridge rows or corrupt camelCase tokens!
    full_clean_y2 = min(h, h - int(round(86 * scale_y)))
    erased_ptr_rel = _detect_and_erase_android_mouse_pointers_inplace(
        img_bgr[body_y1:full_clean_y2, 0:x_code_end], bg_bgr, scale_x=scale_x, scale_y=scale_y
    )
    gutter_pointer_y_ranges: List[Tuple[float, float]] = [
        (float(body_y1 + py1), float(body_y1 + py2))
        for (px1, py1, px2, py2) in erased_ptr_rel
        if px1 < x_code_start
    ]
    for gpb in (geom.get("mouse_pointer_bboxes") or []):
        if isinstance(gpb, (list, tuple)) and len(gpb) >= 4 and int(gpb[0]) < x_code_start:
            gutter_pointer_y_ranges.append((float(gpb[1]), float(gpb[3])))
    body_clean_roi = img_bgr[body_y1:full_clean_y2, x_code_start:x_code_end]
    _erase_blinking_caret_inplace(body_clean_roi, bg_bgr, scale_y=scale_y)
    _suppress_red_spellcheck_squiggles_in_bgr(body_clean_roi, bg_bgr, inplace=True)
    body_slice = img_bgr[body_y1:body_y2, x_code_start:x_code_end]

    # 2. Detect Teams title-bar filename cheaply (single tight crop, no full-frame DBNet!)
    detected_title_bar_file_name = ""
    if not fallback_file_name:
        try:
            y_bar1 = max(0, int(round(h * 0.11)))
            y_bar2 = min(h, int(round(h * 0.18)))
            bar_crop = img_bgr[y_bar1:y_bar2, int(round(w * 0.06)) : int(round(w * 0.65))]
            bar_diff = np.max(np.abs(bar_crop.astype(np.int16) - np.median(bar_crop.reshape(-1, 3), axis=0)), axis=2)
            bxs = np.where(bar_diff.max(axis=0) > 28)[0]
            if len(bxs) > 10:
                b_sub = bar_crop[:, max(0, int(bxs.min()) - 4) : min(bar_crop.shape[1], int(bxs.max()) + 6)]
                b_rec, _ = rec_fn([_preprocess_dark_row_for_rec(b_sub, np.median(bar_crop.reshape(-1, 3), axis=0))])
                if b_rec and b_rec[0][0]:
                    m_fn = _RE_MAP_MD_FILENAME.search(str(b_rec[0][0]))
                    if m_fn:
                        detected_title_bar_file_name = m_fn.group(1).strip()
        except Exception:
            pass
    title_bar_file_name = detected_title_bar_file_name or (fallback_file_name or "").strip()

    # 3. Horizontal ink projection across gutter & code body to locate every visual row band
    diff_body = np.max(
        np.abs(body_slice.astype(np.int16) - bg_bgr.reshape(1, 1, 3).astype(np.int16)),
        axis=2,
    )
    # Exclude bottom-left Offline pill from body ink projection ONLY when the wide Offline pill is actually present
    badge_rel_y = max(0, offline_badge_y - body_y1)
    gutter_badge_rel_y = max(0, offline_gutter_y - body_y1)
    badge_rel_x = max(0, offline_badge_x_end - x_code_start) if has_wide_offline_pill else 0
    if badge_rel_y < diff_body.shape[0] and badge_rel_x > 0:
        diff_body[badge_rel_y:, :badge_rel_x] = 0

    gutter_x_end = max(12, x_code_start - int(round(4 * scale_x)))
    gutter_slice = img_bgr[body_y1:body_y2, 0:gutter_x_end]
    diff_gut = np.max(
        np.abs(gutter_slice.astype(np.int16) - bg_bgr.reshape(1, 1, 3).astype(np.int16)),
        axis=2,
    )
    if gutter_badge_rel_y < diff_gut.shape[0]:
        diff_gut[gutter_badge_rel_y:, :] = 0

    row_has_ink = (np.count_nonzero(diff_body > 22, axis=1) >= 2) | (np.count_nonzero(diff_gut > 22, axis=1) >= 2)
    raw_bands: List[Tuple[int, int]] = []
    in_b = False
    y0 = 0
    for y_i in range(len(row_has_ink)):
        if row_has_ink[y_i] and not in_b:
            in_b = True
            y0 = y_i
        elif not row_has_ink[y_i] and in_b:
            in_b = False
            if y_i - y0 >= 4:
                raw_bands.append((y0, y_i))
    if in_b and (len(row_has_ink) - y0) >= 4:
        raw_bands.append((y0, len(row_has_ink)))

    # Split any oversized band (>= 34px tall) bridged by an overlay/cursor along gutter digit anchors
    raw_bands = _split_oversized_row_bands(raw_bands, diff_gut, diff_body, scale_y=scale_y)

    # Merge micro-split glyph bands (e.g., quotes/backticks/descenders separated by <=6px within a 23px row)
    bands: List[Tuple[int, int]] = []
    for by1, by2 in raw_bands:
        if bands and (by1 - bands[-1][1]) <= 6 and (by2 - bands[-1][0]) <= int(round(23 * scale_y)):
            bands[-1] = (bands[-1][0], by2)
        else:
            bands.append((by1, by2))

    if not bands:
        return {
            "is_map_file": True,
            "has_codescan_map_start": False,
            "has_codescan_map_end": False,
            "codescan_map_start_line": 0,
            "codescan_map_end_line": 0,
            "detected_title_bar_file_name": detected_title_bar_file_name,
            "detected_title_bar_part": 0,
            "actual_part_number": 0,
            "title_bar_file_name": title_bar_file_name,
            "codescan_starts": [],
            "codescan_ends": [],
            "logical_rows": [],
            "top_line": int(fallback_top_line or 0),
            "bottom_line": int(fallback_top_line or 0),
            "logical_rows_count": 0,
            "scan_mode": "map_fast_empty",
        }

    # 4. Prepare batched gutter crops & code crops in a single pass
    default_pitch_y = 27.0 * scale_y
    band_cys = [body_y1 + 0.5 * (b1 + b2) for b1, b2 in bands]
    diffs_y = [band_cys[i + 1] - band_cys[i] for i in range(len(band_cys) - 1) if 20.0 * scale_y <= (band_cys[i + 1] - band_cys[i]) <= 34.0 * scale_y]
    pitch_y = float(np.median(diffs_y)) if diffs_y else default_pitch_y

    gut_crops: List[np.ndarray] = []
    gut_band_idxs: List[int] = []

    code_crops: List[np.ndarray] = []
    code_band_idxs: List[int] = []
    row_meta: List[Dict[str, Any]] = []

    half_h = int(round(0.49 * pitch_y))

    for idx_b, cy in enumerate(band_cys):
        sy1 = max(body_y1 - 4, int(round(cy - half_h)))
        sy2 = min(h - int(round(88 * scale_y)), int(round(cy + half_h + 1)))
        if sy2 <= sy1 + 6:
            continue

        # Gutter crop (only above the bottom-left Cloud/Offline badge; require tight-band ink >= 12px
        # so an adjacent row's hover/cursor icon extending 1-4px into cy±half_h never creates a phantom
        # gutter hit on a soft-wrapped continuation row!)
        has_gutter_ink = False
        if cy < offline_gutter_y:
            b1_rel, b2_rel = bands[idx_b]
            tight_gut_px = int(np.count_nonzero(diff_gut[b1_rel:b2_rel, :] > 22))
            if tight_gut_px >= 12:
                gy1 = max(sy1, body_y1 + b1_rel - 1)
                gy2 = min(sy2, body_y1 + b2_rel + 1)
                if gy2 <= gy1 + 4:
                    gy1, gy2 = sy1, sy2
                g_bgr = img_bgr[gy1:gy2, 0:gutter_x_end]
                g_diff = np.max(np.abs(g_bgr.astype(np.int16) - bg_bgr.reshape(1, 1, 3).astype(np.int16)), axis=2)
                gxs = np.where(g_diff.max(axis=0) > 22)[0]
                if len(gxs) >= 2 and int(np.count_nonzero(g_diff > 22)) >= 12:
                    has_gutter_ink = True
                    gx1 = max(0, int(gxs.min()) - 4)
                    gx2 = min(g_bgr.shape[1], int(gxs.max()) + 5)
                    gut_crops.append(_preprocess_dark_row_for_rec(g_bgr[:, gx1:gx2], bg_bgr))
                    gut_band_idxs.append(len(row_meta))

        # Code strip crop
        c_bgr = img_bgr[sy1:sy2, x_code_start:x_code_end]
        c_diff = np.max(np.abs(c_bgr.astype(np.int16) - bg_bgr.reshape(1, 1, 3).astype(np.int16)), axis=2)
        col_off = 0
        if cy >= offline_badge_y and badge_rel_x > 0:
            c_diff[:, :badge_rel_x] = 0
            col_off = badge_rel_x

        c_fg = c_diff > 22
        ink_px = int(np.count_nonzero(c_fg))
        meta_item: Dict[str, Any] = {
            "band_idx": idx_b,
            "cy": cy,
            "y_top": sy1,
            "y_bottom": sy2,
            "ink_px": ink_px,
            "has_gutter_ink": has_gutter_ink,
            "above_offline_gutter": bool(cy < offline_gutter_y),
            "is_blank": ink_px < 10,
            "short_decoded": "",
            "indent_prefix": "",
            "row_diff": None,
            "row_bgr": None,
            "is_italic": False,
        }

        if ink_px >= 10:
            xs = np.where(c_fg.any(axis=0))[0]
            if len(xs) > 0:
                ix1 = max(col_off, int(xs.min()))
                ix2 = min(c_bgr.shape[1] - 1, int(xs.max()))
                ink_w = ix2 - ix1 + 1
                abs_x1 = x_code_start + ix1
                indent_spaces = max(0, int(round((abs_x1 - code_col0_x) / max(1.0, char_pitch_x))))
                meta_item["indent_prefix"] = " " * indent_spaces if indent_spaces >= 2 else ""

                # Deterministic geometric decode for short 1..5 char punctuation/brace/fence rows!
                if ink_w <= int(round(62 * scale_x)):
                    short_dec = decode_short_code_glyphs(c_fg[:, ix1 : ix2 + 1])
                    if short_dec in ("{", "}", "},", "[", "]", "],", "```", "---"):
                        meta_item["short_decoded"] = short_dec

                if not meta_item["short_decoded"]:
                    rx1 = max(col_off, ix1 - 4)
                    rx2 = min(c_bgr.shape[1], ix2 + 6)
                    sub_bgr = c_bgr[:, rx1:rx2]
                    sub_diff = c_diff[:, rx1:rx2]
                    is_it = bool(cy < body_y1 + 6 * pitch_y and _is_green_italic_blockquote_row(sub_bgr, bg_bgr))
                    meta_item["row_diff"] = sub_diff
                    meta_item["row_bgr"] = sub_bgr
                    meta_item["is_italic"] = is_it
                    code_crops.append(_preprocess_dark_row_for_rec(sub_bgr, bg_bgr, is_italic=is_it))
                    code_band_idxs.append(len(row_meta))

        row_meta.append(meta_item)

    # 5. Execute ONLY TWO batched ONNX text_recognizer calls for the ENTIRE frame (~0.8-1.2s total!)
    gut_res: List[Tuple[str, float]] = []
    if gut_crops:
        raw_g, _ = rec_fn(gut_crops)
        gut_res = [(str(r[0] or ""), float(r[1] or 0.0)) for r in (raw_g or [])]

    code_res: List[Tuple[str, float]] = []
    if code_crops:
        raw_c, _ = rec_fn(code_crops)
        code_res = [(str(r[0] or ""), float(r[1] or 0.0)) for r in (raw_c or [])]

    # Selective 2nd-pass dual-contrast verification ONLY for genuinely low-confidence rows (< 0.82)
    retry_idxs: List[int] = []
    retry_crops: List[np.ndarray] = []
    for ci, (r_txt, r_conf) in enumerate(code_res):
        if r_conf < 0.82:
            rm = row_meta[code_band_idxs[ci]]
            if rm.get("row_bgr") is not None:
                retry_idxs.append(ci)
                retry_crops.append(
                    _preprocess_dark_row_for_rec(
                        rm["row_bgr"],
                        bg_bgr,
                        is_italic=bool(rm.get("is_italic")),
                        contrast_mode="raw",
                    )
                )
    if retry_crops:
        alt_res, _ = rec_fn(retry_crops)
        for ci, (a_txt, a_conf) in zip(retry_idxs, alt_res or []):
            a_s = str(a_txt or "").strip()
            a_c = float(a_conf or 0.0)
            if a_s and a_c > code_res[ci][1] + 0.015:
                code_res[ci] = (a_s, a_c)

    # 6. Solve exact 1-based line numbers WITH full support for soft-wrapped continuation rows!
    #    Every visual row above `offline_gutter_y` WITH gutter ink is a logical line (`+1` each);
    #    every visual row above `offline_gutter_y` WITHOUT gutter ink is a soft-wrapped continuation
    #    of the immediately preceding logical line and MUST NOT increment line numbers!
    raw_gutter_pairs: List[Tuple[int, int]] = []
    rm_to_raw_gut: Dict[int, int] = {}
    for rm_i, (g_txt, g_conf) in zip(gut_band_idxs, gut_res):
        cleaned = _clean_gutter_digits(g_txt)
        if _RE_GUTTER_DIGITS.match(cleaned):
            g_num = int(cleaned)
            if 0 < g_num < 500000:
                cy_int = int(round(row_meta[rm_i]["cy"]))
                raw_gutter_pairs.append((cy_int, g_num))
                rm_to_raw_gut[rm_i] = g_num

    # Assign monotonic logical-slot index (0, 1, 2, ...) ONLY to non-wrapped rows
    initial_slots: List[Optional[int]] = []
    above_flags: List[bool] = []
    rm_cys: List[float] = []
    next_slot = 0
    for rm_idx, rm in enumerate(row_meta):
        rm_cys.append(float(rm["cy"]))
        above_flags.append(bool(rm["above_offline_gutter"]))
        if rm["above_offline_gutter"]:
            if rm["has_gutter_ink"]:
                initial_slots.append(next_slot)
                next_slot += 1
            else:
                # Zero gutter ink above the Cloud/Offline icon => soft-wrapped continuation (unless pointer-occluded)
                initial_slots.append(None)
        else:
            # Below `offline_gutter_y`, gutter is obscured by Cloud/Offline icon; check if continuation later
            initial_slots.append(next_slot)
            next_slot += 1

    # Reconcile any gutter digit occluded by a parked mouse pointer (e.g. digit 5 erased between 4 and 6)
    reconciled_slots, _ = _reconcile_occluded_gutter_rows(
        initial_slots,
        rm_cys,
        rm_to_raw_gut,
        above_flags,
        gutter_pointer_y_ranges,
        pitch_y=pitch_y,
    )
    logical_slot_of_rm: Dict[int, int] = {}
    is_wrapped_rm: Dict[int, bool] = {}
    for rm_idx, sl_val in enumerate(reconciled_slots):
        if sl_val is not None:
            logical_slot_of_rm[rm_idx] = sl_val
            is_wrapped_rm[rm_idx] = False
        else:
            is_wrapped_rm[rm_idx] = True

    # Consensus solve `base_ln = g_num - logical_slot` across all gutter-anchored rows (100% immune to wrapped rows & single OCR glitches!)
    base_candidates: List[int] = [
        g_num - logical_slot_of_rm[rm_i]
        for rm_i, g_num in rm_to_raw_gut.items()
        if rm_i in logical_slot_of_rm
    ]
    base_ln: Optional[int] = None
    if base_candidates:
        from collections import Counter
        # Pick the modal `base_ln` (or fallback to correct_gutter_sequence if tied)
        counts = Counter(base_candidates)
        best_base, best_cnt = counts.most_common(1)[0]
        if best_cnt >= 2 or len(base_candidates) == 1:
            base_ln = int(best_base)
        else:
            corrected_pairs = correct_gutter_sequence(raw_gutter_pairs, min_content_y=body_y1)
            if corrected_pairs:
                cy_to_corr = {int(p[0]): int(p[1]) for p in corrected_pairs}
                corr_bases = [
                    cy_to_corr[int(round(row_meta[rm_i]["cy"]))] - logical_slot_of_rm[rm_i]
                    for rm_i in rm_to_raw_gut
                    if rm_i in logical_slot_of_rm and int(round(row_meta[rm_i]["cy"])) in cy_to_corr
                ]
                if corr_bases:
                    base_ln = int(Counter(corr_bases).most_common(1)[0][0])
            if base_ln is None:
                base_ln = int(np.median(base_candidates))
    elif fallback_top_line > 0:
        base_ln = int(fallback_top_line)

    # Map code recognition results back to row_meta
    code_by_rm_idx: Dict[int, Tuple[str, float]] = {}
    for ci, rm_idx in enumerate(code_band_idxs):
        if ci < len(code_res):
            code_by_rm_idx[rm_idx] = code_res[ci]

    def _is_below_gutter_continuation(
        prev_acc_raw: str,
        prev_indent_len: int,
        cur_raw_s: str,
        cur_indent_len: int,
    ) -> bool:
        """
        Determines whether a visual row below `offline_gutter_y` (where the Cloud/Offline
        icon obscures the line-number gutter) is a soft-wrapped continuation of the
        immediately preceding logical line.
        Handles ALL 3 Teams wrap shapes:
          1. Key-only row (`"path":` / `"path"`) followed by `"DIXUI/..."`
          2. Open/unclosed string (`"path": "DIXUI/.../custom-` or `"...stori`) followed by
             unquoted tail (`handlers/foo.ts",` or `es.tsx",`)
          3. Deeply indented `"path"` / `"name"` row followed by a col-0 tail fragment
        """
        if not cur_raw_s:
            return False
        if cur_raw_s in ("{", "}", "},", "[", "]", "],", "```", "```json"):
            return False
        low_ns = re.sub(r"\s+", "", cur_raw_s.lower()).replace("0", "o")
        if "codescan_map_" in low_ns or "scan_map_" in low_ns:
            return False
        # Never swallow a recognized canonical JSON property (`"lines": 68,`, `"#": 31,`, etc.)
        # or a clipped numeric KV line like `"ines":78.`
        m_c = _RE_JSON_KV.match(cur_raw_s)
        if m_c and _resolve_canonical_map_key(m_c.group(1), m_c.group(2)) is not None:
            return False
        m_nc = _RE_JSON_KV_NO_COLON.match(cur_raw_s)
        if m_nc and _resolve_canonical_map_key(m_nc.group(1), m_nc.group(2)) is not None:
            return False
        if re.match(r'^"[^"]{2,24}"\s*[:;.\-]\s*\d+[,.;:]?\s*$', cur_raw_s):
            return False

        prev_s = str(prev_acc_raw or "").strip()
        if not prev_s:
            return False
        # Never swallow another row once `prev_s` is ALREADY a complete closed `"key": "value",` line!
        if prev_s.startswith('"') and ":" in prev_s and prev_s.count('"') >= 4 and (prev_s.count('"') % 2 == 0) and prev_s.endswith(('"', '",', '".', '":', '";')):
            return False
        # 1. Key-only previous line (`"path":`, `"path"`, `"name":`, `"name"`, or any dangling `:`)
        #    Recognize continuation EVEN WHEN the Offline pill masked the opening `"Co` and shifted
        #    `ix1` right (`indent_spaces` inflated to 3..10), leaving e.g. `mmonUI/.../SSN.tsx",`!
        is_key_only_prev = bool(
            prev_s in ('"path":', '"path"', '"name":', '"name"', '"fileName":', '"fileName"')
            or (prev_s.endswith(":") and prev_s.startswith('"'))
        )
        if is_key_only_prev:
            if cur_raw_s.startswith('"'):
                return True
            if (
                cur_raw_s.endswith(('"', '",', '".', '":', '";'))
                or "/" in cur_raw_s
                or "\\" in cur_raw_s
                or (
                    cur_indent_len <= (10 if offline_overlay_detected else 4)
                    and not cur_raw_s.startswith(("{", "}", "[", "]", "#", ">", "`", "<"))
                )
            ):
                return True
        # 2. Previous logical line has an UNCLOSED double-quoted string (odd number of `"` chars)
        if prev_s.startswith('"') and (prev_s.count('"') % 2 == 1):
            return True
        # 3. Deeply indented `"path"`/`"name"` row followed by left-flushed (or Offline-masked) non-structural tail
        max_cont_indent = 10 if offline_overlay_detected else 2
        if (
            prev_indent_len >= 8
            and (cur_indent_len <= max_cont_indent or (not cur_raw_s.startswith('"') and cur_raw_s.endswith(('"', '",', '".', '":', '";'))))
            and prev_s.startswith(('"path"', '"name"', '"fileName"'))
            and not cur_raw_s.startswith(("{", "}", "[", "]", "#", ">", "`", "<"))
        ):
            return True
        return False

    def _retry_monospace_width_mismatch(
        canon_line: str,
        raw_conf: float,
        rm_item: Dict[str, Any],
    ) -> Tuple[str, float]:
        """
        Detects PP-OCRv3 CTC character drops/insertions (`34489` vs `344489`, `999` vs `9999`,
        `mailConsentModal` vs `EmailConsentModal`, `sSummaryPage` vs `SummaryPage`,
        `cInsurance...` vs `ccInsurance...`) by comparing `len(canon_stripped)` against the
        exact monospace ink pixel span (`±0.55` chars). Only triggers on the ~0.2% of lines
        with an actual width mismatch and runs unbatched value-only + full-row retries so
        batch padding can never distort recognition.
        """
        r_diff = rm_item.get("row_diff")
        r_bgr = rm_item.get("row_bgr")
        if r_diff is None or r_bgr is None or r_diff.size == 0 or r_bgr.size == 0:
            return canon_line, raw_conf
        c_strip = canon_line.strip()
        if not c_strip.startswith('"') or ":" not in c_strip:
            return canon_line, raw_conf
        est_chars = _estimate_monospace_char_count(r_diff, c_strip, char_pitch_x=char_pitch_x)
        if est_chars is None or abs(est_chars - len(c_strip)) < 0.55:
            return canon_line, raw_conf

        colon_pos = c_strip.find(":")
        k_norm = c_strip[1:colon_pos].strip().strip('"')
        if (
            k_norm in ("parts", "directoryStructure", "files", "code_scan_index")
            or (k_norm not in CANONICAL_MAP_JSON_KEYS.values() and k_norm != "#")
        ):
            return canon_line, raw_conf

        fg_local = r_diff > 22
        xs_local = np.where(fg_local.any(axis=0))[0]
        if len(xs_local) < 10:
            return canon_line, raw_conf
        # Guard against an isolated cursor/hover bullet speck far to the left of the actual text
        # (e.g. a 3-8px dot separated by >= 24px of blank space before `"lines": 43,`) inflating
        # `est_chars` and triggering a false width-mismatch retry!
        if len(xs_local) >= 2:
            x_gaps = np.where(np.diff(xs_local) >= int(round(24 * scale_x)))[0]
            if len(x_gaps) > 0:
                last_gap_idx = int(x_gaps[-1])
                left_span = int(xs_local[last_gap_idx] - xs_local[0] + 1)
                right_start = int(xs_local[last_gap_idx + 1])
                right_span = int(xs_local[-1] - right_start + 1)
                if left_span <= int(round(22 * scale_x)) and right_span >= int(round(40 * scale_x)):
                    r_diff = r_diff[:, right_start:]
                    r_bgr = r_bgr[:, right_start:]
                    est_trimmed = _estimate_monospace_char_count(r_diff, c_strip, char_pitch_x=char_pitch_x)
                    if est_trimmed is None or abs(est_trimmed - len(c_strip)) < 0.55:
                        return canon_line, raw_conf
                    xs_local = np.where((r_diff > 22).any(axis=0))[0]
                    if len(xs_local) < 10:
                        return canon_line, raw_conf
        ink_x0 = int(xs_local.min())

        candidates: List[Tuple[str, float]] = [(canon_line, float(raw_conf))]
        # Run targeted retries individually so batch width-padding from wide lines never distorts glyphs
        vx1 = max(0, ink_x0 + int(round((colon_pos + 2) * char_pitch_x)) - int(round(5 * scale_x)))
        retry_specs: List[Tuple[str, np.ndarray]] = [
            ("full", _preprocess_dark_row_for_rec(r_bgr, bg_bgr, contrast_mode="raw")),
        ]
        if r_bgr.shape[1] - vx1 >= int(round(8 * scale_x)):
            v_bgr = r_bgr[:, vx1:]
            retry_specs.append(("val", _preprocess_dark_row_for_rec(v_bgr, bg_bgr, contrast_mode="raw")))
            retry_specs.append(("val", _preprocess_dark_row_for_rec(v_bgr, bg_bgr, contrast_mode="soft")))

        for kind_r, crop_r in retry_specs:
            try:
                res_r, _ = rec_fn([crop_r])
                if not (res_r and res_r[0][0]):
                    continue
                raw_cand = str(res_r[0][0]).translate(_FW_TO_ASCII).strip()
                if not raw_cand:
                    continue
                line_in = raw_cand if kind_r == "full" else f'"{k_norm}": {raw_cand}'
                ft = canonicalize_map_line(
                    line_in,
                    r_diff,
                    char_pitch_x=char_pitch_x,
                    indent_prefix=rm_item["indent_prefix"],
                    allow_close_unterminated=True,
                )
                candidates.append((ft, float(res_r[0][1] or 0.0)))
            except Exception:
                pass

        def _cand_rank(item: Tuple[str, float]) -> Tuple[int, float, float]:
            txt_c, cnf_c = item
            s_c = txt_c.strip()
            e_c = _estimate_monospace_char_count(r_diff, s_c, char_pitch_x=char_pitch_x)
            err = abs(e_c - len(s_c)) if e_c is not None else 9.0
            exact_width = 1 if err < 0.48 else 0
            valid_schema = 1 if _RE_VALID_MAP_SCHEMA_LINE.match(s_c) else 0
            # Maximize exact_width, valid_schema, negative err, confidence
            return (exact_width * 2 + valid_schema, -round(err, 2), cnf_c)

        best_txt, best_conf = max(candidates, key=_cand_rank)
        return best_txt, round(float(best_conf), 3)

    # 7. Group visual rows into logical lines FIRST (before closing quotes & canonicalizing!)
    #    so soft-wrapped hyphen/mid-word continuations (`custom-` + `handlers/...`, `.stori` + `es.tsx",`)
    #    NEVER have a premature `",` injected mid-string!
    #    Also preserve any Row-0 orphan wrapped continuation appearing ABOVE the first numbered line
    #    of this frame (e.g. clean unoccluded `"CommonUI/src/..."` value for `top_line - 1`)!
    logical_groups: List[Dict[str, Any]] = []
    leading_wrap_pieces: List[Tuple[int, str, float]] = []
    below_gutter_wrap_shift = 0
    offline_zone_y_thresh = float(offline_gutter_y) - 4.0 * scale_y
    for rm_idx, rm in enumerate(row_meta):
        cy = float(rm["cy"])
        is_bottom_edge_clipped = bool(
            cy > (h - int(round(109 * scale_y)))
            or int(rm.get("y_bottom") or 0) >= (h - int(round(95 * scale_y)))
        )
        is_in_offline_zone = bool(
            offline_overlay_detected
            and (cy >= offline_zone_y_thresh or float(rm.get("y_bottom") or 0) >= offline_zone_y_thresh)
        )
        if rm["is_blank"]:
            piece_raw = ""
            piece_conf = 1.0
            piece_kind = "blank"
        elif rm["short_decoded"]:
            piece_raw = rm["short_decoded"]
            piece_conf = 0.99
            piece_kind = "short"
        else:
            raw_t, raw_c = code_by_rm_idx.get(rm_idx, ("", 0.0))
            piece_raw = str(raw_t or "").translate(_FW_TO_ASCII).strip()
            piece_conf = round(float(raw_c), 3)
            piece_kind = "ocr"

        is_wrap = bool(is_wrapped_rm.get(rm_idx, False))
        if not is_wrap and not rm["above_offline_gutter"] and logical_groups and piece_kind == "ocr":
            prev_g = logical_groups[-1]
            if _is_below_gutter_continuation(
                prev_g["acc_raw"],
                len(prev_g["indent_prefix"]),
                piece_raw,
                len(rm["indent_prefix"]),
            ):
                is_wrap = True
                below_gutter_wrap_shift += 1

        if is_wrap:
            if logical_groups and piece_raw:
                grp = logical_groups[-1]
                grp["members"].append((rm_idx, piece_raw, piece_conf, piece_kind))
                prev_acc = grp["acc_raw"].rstrip()
                if prev_acc.endswith(":"):
                    if not piece_raw.startswith('"') and (
                        piece_raw.endswith(('"', '",', '".', '":', '";')) or "/" in piece_raw or "\\" in piece_raw
                    ):
                        grp["acc_raw"] = f'{prev_acc} "{piece_raw}'
                    else:
                        grp["acc_raw"] = f"{prev_acc} {piece_raw}"
                else:
                    grp["acc_raw"] = f"{prev_acc}{piece_raw}"
                grp["y_bottom"] = max(int(grp["y_bottom"]), int(rm["y_bottom"]))
                grp["is_wrapped"] = True
                if is_bottom_edge_clipped:
                    grp["tail_clipped"] = True
                if is_in_offline_zone:
                    grp["in_offline_zone"] = True
            elif not logical_groups and piece_raw and piece_kind == "ocr":
                # Row-0 orphan wrapped continuation belonging to `top_line - 1`
                leading_wrap_pieces.append((rm_idx, piece_raw, piece_conf))
            continue

        logical_groups.append({
            "head_rm_idx": rm_idx,
            "slot": logical_slot_of_rm.get(rm_idx, rm_idx),
            "below_shift": below_gutter_wrap_shift,
            "indent_prefix": rm["indent_prefix"],
            "y_top": rm["y_top"],
            "y_bottom": rm["y_bottom"],
            "is_bottom_clipped": is_bottom_edge_clipped,
            "in_offline_zone": is_in_offline_zone,
            "tail_clipped": is_bottom_edge_clipped,
            "is_wrapped": False,
            "acc_raw": piece_raw,
            "members": [(rm_idx, piece_raw, piece_conf, piece_kind)],
        })

    # 8. Canonicalize each complete logical line (running per-strip monospace verification BEFORE merging)
    logical_rows: List[Dict[str, Any]] = []
    has_map_start = False
    has_map_end = False
    map_start_line = 0
    map_end_line = 0
    seen_lns: set[int] = set()

    for g_idx, grp in enumerate(logical_groups):
        members = grp["members"]
        indent_prefix = grp["indent_prefix"]
        is_bottom_edge_clipped = bool(grp["is_bottom_clipped"])
        is_in_offline_zone = bool(grp.get("in_offline_zone"))

        if len(members) == 1:
            m_rm_idx, m_raw, m_conf, m_kind = members[0]
            m_rm = row_meta[m_rm_idx]
            if m_kind == "blank":
                final_txt = ""
                conf = 1.0
            elif m_kind == "short":
                final_txt = indent_prefix + m_raw
                conf = 0.99
            else:
                # If this is the very last visual line on the screen AND its string is unclosed or key-only
                # (e.g., `"path": "DIXUI/.../custom-` with Row 2 scrolled below the taskbar), mark clipped so
                # the next page (which shows all wrapped rows cleanly at top) always beats it!
                if g_idx == len(logical_groups) - 1 and m_raw.startswith('"'):
                    if (m_raw.count('"') % 2 == 1) or m_raw.endswith(":") or m_raw in ('"path"', '"name"'):
                        is_bottom_edge_clipped = True
                final_txt = canonicalize_map_line(
                    m_raw,
                    m_rm.get("row_diff"),
                    char_pitch_x=char_pitch_x,
                    indent_prefix=indent_prefix,
                    allow_close_unterminated=True,
                )
                conf = m_conf
                if not is_bottom_edge_clipped:
                    final_txt, conf = _retry_monospace_width_mismatch(final_txt, conf, m_rm)
        else:
            # Multi-row soft-wrapped logical line:
            # Verify monospace underscores & letter-case per physical visual strip WITHOUT closing quotes prematurely,
            # then concatenate strips cleanly and run canonicalize_map_line ONCE on the complete logical line!
            cleaned_pieces: List[str] = []
            min_conf = 1.0
            for p_idx, (m_rm_idx, m_raw, m_conf, m_kind) in enumerate(members):
                m_rm = row_meta[m_rm_idx]
                min_conf = min(min_conf, float(m_conf))
                if not m_raw:
                    continue
                if p_idx == 0:
                    # Normalize key & spacing only; NEVER inject premature closing `",` on row 0!
                    piece_clean = canonicalize_map_line(
                        m_raw,
                        m_rm.get("row_diff"),
                        char_pitch_x=char_pitch_x,
                        indent_prefix="",
                        allow_close_unterminated=False,
                    )
                else:
                    piece_clean = m_raw
                    r_diff_p = m_rm.get("row_diff")
                    if r_diff_p is not None and r_diff_p.size > 0:
                        piece_clean = _restore_monospace_underscores(piece_clean, r_diff_p, char_pitch_x)
                        piece_clean = _verify_monospace_letter_case(piece_clean, r_diff_p, char_pitch_x)
                cleaned_pieces.append(piece_clean.strip())

            merged_raw = cleaned_pieces[0] if cleaned_pieces else ""
            for nxt_piece in cleaned_pieces[1:]:
                if re.match(
                    r'^"(path|name|fileName|projectName|generatedBy|generatedAt|totalSize|part|partSize)"\s*$',
                    merged_raw,
                ):
                    if not nxt_piece.startswith('"') and (
                        nxt_piece.endswith(('"', '",', '".', '":', '";')) or "/" in nxt_piece or "\\" in nxt_piece
                    ):
                        nxt_piece = '"' + nxt_piece
                    merged_raw = f"{merged_raw}: {nxt_piece}"
                elif merged_raw.endswith(":"):
                    # Restore leading `"` cleanly if Offline pill clipped opening `"Co` -> `mmonUI/.../SSN.tsx",`
                    if not nxt_piece.startswith('"') and (
                        nxt_piece.endswith(('"', '",', '".', '":', '";')) or "/" in nxt_piece or "\\" in nxt_piece
                    ):
                        nxt_piece = '"' + nxt_piece
                    merged_raw = f"{merged_raw} {nxt_piece}"
                else:
                    # Direct concatenation with ZERO space or injected quote (e.g. `custom-` + `handlers/...`)
                    merged_raw = f"{merged_raw}{nxt_piece}"

            # If this wrapped group is at the very bottom and still unclosed, mark clipped
            if g_idx == len(logical_groups) - 1 and merged_raw.startswith('"') and (merged_raw.count('"') % 2 == 1):
                is_bottom_edge_clipped = True

            final_txt = canonicalize_map_line(
                merged_raw,
                None,
                char_pitch_x=char_pitch_x,
                indent_prefix=indent_prefix,
                allow_close_unterminated=True,
            )
            conf = round(min_conf, 3)

        slot = grp["slot"]
        if base_ln is not None:
            ln_est = int(base_ln + slot - grp["below_shift"])
        else:
            ln_est = slot + 1
        if ln_est <= 0 or ln_est in seen_lns:
            continue

        low_ns = re.sub(r"\s+", "", final_txt.lower()).replace("0", "o")
        is_map_end_row = ("codescan_map_end" in low_ns or "scan_map_end" in low_ns)
        is_map_start_row = ("codescan_map_start" in low_ns or "scan_map_start" in low_ns)

        # Skip garbled partial row clipped right at the Android taskbar unless it is a valid marker/JSON line
        if is_bottom_edge_clipped and not is_map_end_row and not is_map_start_row and not _RE_VALID_MAP_SCHEMA_LINE.match(final_txt.strip()):
            continue

        if is_map_start_row:
            has_map_start = True
            if map_start_line == 0:
                map_start_line = ln_est
        if is_map_end_row:
            has_map_end = True
            map_end_line = ln_est

        seen_lns.add(ln_est)
        logical_rows.append({
            "line_number": ln_est,
            "text": final_txt,
            "is_wrapped": bool(grp["is_wrapped"]),
            "is_bottom_clipped": bool((is_bottom_edge_clipped or is_in_offline_zone) and not is_map_end_row),
            "confidence": conf,
            "y_top": grp["y_top"],
            "y_bottom": grp["y_bottom"],
        })

    logical_rows.sort(key=lambda r: int(r["line_number"]))
    top_line = int(logical_rows[0]["line_number"]) if logical_rows else int(fallback_top_line or 0)
    bottom_line = int(logical_rows[-1]["line_number"]) if logical_rows else int(fallback_top_line or 0)
    unclipped_rows = [r for r in logical_rows if not r.get("is_bottom_clipped")]
    safe_bottom_line = int(unclipped_rows[-1]["line_number"]) if unclipped_rows else bottom_line

    # Assemble Row-0 orphan wrapped continuation (clean unoccluded value for `top_line - 1`)
    leading_wrap_continuation: Optional[Dict[str, Any]] = None
    if leading_wrap_pieces and top_line > 1:
        lw_clean_parts: List[str] = []
        lw_min_conf = 1.0
        for lw_rm_idx, lw_raw, lw_conf in leading_wrap_pieces:
            lw_min_conf = min(lw_min_conf, float(lw_conf))
            lw_txt = str(lw_raw or "").strip()
            if not lw_txt:
                continue
            lw_diff = row_meta[lw_rm_idx].get("row_diff")
            if lw_diff is not None and lw_diff.size > 0:
                lw_txt = _restore_monospace_underscores(lw_txt, lw_diff, char_pitch_x)
                lw_txt = _verify_monospace_letter_case(lw_txt, lw_diff, char_pitch_x)
            lw_clean_parts.append(lw_txt)
        lw_joined = "".join(lw_clean_parts).strip()
        if lw_joined:
            if lw_joined.endswith(('".', '":', '";')):
                lw_joined = lw_joined[:-1] + ","
            lw_joined = _RE_JSON_EXT_TYPO.sub(r'.json\1', lw_joined)
            lw_joined = _RE_FILE_EXT_SPACE_OCR.sub(r'\1.\2\3', lw_joined)
            lw_joined = re.sub(r"\s*/\s*", "/", lw_joined)
            lw_joined = re.sub(r"/_test\s+_/", "/__test__/", lw_joined)
            lw_joined = re.sub(r"/_TEST\s+_/", "/__TEST__/", lw_joined)
            leading_wrap_continuation = {
                "target_line": int(top_line - 1),
                "text": lw_joined,
                "confidence": round(float(lw_min_conf), 3),
            }

    result = {
        "is_map_file": True,
        "has_codescan_map_start": has_map_start,
        "has_codescan_map_end": has_map_end,
        "codescan_map_start_line": map_start_line,
        "codescan_map_end_line": map_end_line,
        "detected_title_bar_file_name": detected_title_bar_file_name,
        "detected_title_bar_part": 0,
        "actual_part_number": 0,
        "title_bar_file_name": title_bar_file_name,
        "codescan_starts": [],
        "codescan_ends": [],
        "logical_rows": logical_rows,
        "leading_wrap_continuation": leading_wrap_continuation,
        "offline_overlay_detected": offline_overlay_detected,
        "top_line": top_line,
        "bottom_line": bottom_line,
        "safe_bottom_line": safe_bottom_line,
        "logical_rows_count": len(logical_rows),
        "scan_mode": "map_fast_batched",
        "pitch_y": round(pitch_y, 2),
    }

    if cache_key is not None:
        with _MAP_FRAME_CACHE_LOCK:
            if len(_MAP_FRAME_CACHE) >= _MAP_FRAME_CACHE_MAX:
                _MAP_FRAME_CACHE.clear()
            _MAP_FRAME_CACHE[cache_key] = json.loads(json.dumps(result))

    return result


def probe_map_gutter_bounds_fast(
    image_input: Any,
    fallback_top_line: int = 0,
    fallback_file_name: str = "",
    frame_id: str = "",
    page_index: int = 0,
) -> Dict[str, Any]:
    """
    Ultra-fast (~80–150ms, ~10x faster than full-frame OCR) gutter-only line tracker
    and caret-row detector designed for the decoupled P0 `_map.md` Image Capture Phase:
      - Reads ONLY up to 6 anchor gutter digits (top 2, mid 2, bottom 2) in one tiny batch
      - Tracks soft-wrapped continuation rows (0 gutter ink above Cloud/Offline pill)
      - Detects the exact blinking Teams text caret visual row (`caret_row_idx`, `caret_zone`)
      - Distinguishes `safe_bottom_line` (last FULL unclipped row) from `bottom_line`
      - Returns exact `(y_center, line_number)` `gutter_map` for pixel-exact visual-row scrolling!
    """
    from collections import Counter
    from ocr_engine import compute_editor_code_x_end, correct_gutter_sequence, detect_editor_gutter_geometry, get_rapid_ocr

    img_path: Optional[Path] = None
    img_bgr: Optional[np.ndarray] = None
    if isinstance(image_input, (str, Path)):
        p_cand = Path(str(image_input))
        if p_cand.exists() and p_cand.is_file():
            img_path = p_cand
            img_bgr = cv2.imread(str(p_cand))
    elif isinstance(image_input, (bytes, bytearray)) and len(image_input) > 64:
        img_bgr = cv2.imdecode(np.frombuffer(image_input, dtype=np.uint8), cv2.IMREAD_COLOR)
    elif isinstance(image_input, np.ndarray):
        img_bgr = image_input.copy()

    if img_bgr is None or img_bgr.size == 0:
        return {
            "ok": False,
            "top_line": int(fallback_top_line or 0),
            "safe_bottom_line": int(fallback_top_line or 0),
            "last_visible_gutter_line": int(fallback_top_line or 0),
            "bottom_line": int(fallback_top_line or 0),
            "visible_visual_rows": 23,
            "visible_gutter_rows_count": 0,
            "next_top_visual_row_idx": None,
            "offline_gutter_y": 0,
            "wrapped_rows_count": 0,
            "gutter_map": [],
            "pitch_y": 27.0,
            "top_row_y": 304.0,
            "caret_row_idx": None,
            "caret_zone": None,
            "has_offline_icon": False,
            "viewport_hash": "",
        }

    h, w = img_bgr.shape[:2]
    dpi_scale = (h / 1080.0) if h < 720 else 1.0
    scale_x = dpi_scale
    scale_y = dpi_scale
    vp_hash = compute_map_viewport_hash(img_bgr)

    geom = detect_editor_gutter_geometry(img_bgr, scale_x, scale_y)
    is_dark_bg = bool(geom.get("bg_gray", 255) < 68 and h >= 500)
    is_dark_editor = bool(is_dark_bg and geom.get("has_gutter_column"))
    is_dark_zero_gutter = bool(is_dark_bg and not geom.get("has_gutter_column"))
    ocr = get_rapid_ocr()
    rec_fn = getattr(ocr, "text_recognizer", None) if ocr is not None else None

    # Dark-mode 0-gutter wrapped continuation screen (e.g. long minified JSON/base64 line spanning full viewport):
    # NEVER fall back to `scan_map_frame_fast` (which fabricates `1..25` via `slot + 1`)!
    # Return `top_line=0, bottom_line=0, is_zero_gutter_dark_editor=True` so `part_wrap_align`
    # classifies it as a 0-gutter wrapped continuation of the active `frontier_line`!
    if is_dark_zero_gutter:
        x_cs = max(0, int(geom.get("x_code_start") or int(round(105 * scale_x))))
        x_ce = compute_editor_code_x_end(w, x_cs, scale_x)
        by1 = max(0, int(round(294 * scale_y)))
        by2 = min(h, h - int(round(94 * scale_y)))
        bslice = img_bgr[by1:by2, x_cs:x_ce]
        bg_z = np.median(bslice.reshape(-1, 3), axis=0) if bslice.size > 0 else np.array([31, 31, 31], dtype=np.float32)
        dbz = np.max(np.abs(bslice.astype(np.int16) - bg_z.reshape(1, 1, 3).astype(np.int16)), axis=2) if bslice.size > 0 else np.zeros((0, 0), dtype=np.int16)
        r_ink = np.count_nonzero(dbz > 22, axis=1) >= 2 if dbz.size > 0 else np.array([], dtype=bool)
        z_raw: List[Tuple[int, int]] = []
        in_z, zy0 = False, 0
        for yi in range(len(r_ink)):
            if r_ink[yi] and not in_z:
                in_z, zy0 = True, yi
            elif not r_ink[yi] and in_z:
                in_z = False
                if yi - zy0 >= 4:
                    z_raw.append((zy0, yi))
        if in_z and (len(r_ink) - zy0) >= 4:
            z_raw.append((zy0, len(r_ink)))
        z_bands: List[Tuple[int, int]] = []
        for zb1, zb2 in z_raw:
            if z_bands and (zb1 - z_bands[-1][1]) <= 6 and (zb2 - z_bands[-1][0]) <= int(round(23 * scale_y)):
                z_bands[-1] = (z_bands[-1][0], zb2)
            else:
                z_bands.append((zb1, zb2))
        z_cys = [by1 + 0.5 * (b1 + b2) for b1, b2 in z_bands]
        z_caret = detect_editor_caret_row(
            img_bgr,
            x_code_start=x_cs,
            x_code_end=x_ce,
            body_y1=by1,
            body_y2=min(h, h - int(round(86 * scale_y))),
            band_cys=z_cys,
            scale_y=scale_y,
        )
        return {
            "ok": False,
            "top_line": 0,
            "safe_bottom_line": 0,
            "last_visible_gutter_line": 0,
            "bottom_line": 0,
            "visible_visual_rows": len(z_cys) or 23,
            "visible_gutter_rows_count": 0,
            "next_top_visual_row_idx": None,
            "offline_gutter_y": h - int(round(138 * scale_y)),
            "wrapped_rows_count": len(z_cys),
            "bottom_wrapped_extra_rows": len(z_cys),
            "is_zero_gutter_dark_editor": True,
            "gutter_map": [],
            "pitch_y": round(27.0 * scale_y, 2),
            "top_row_y": round(z_cys[0], 1) if z_cys else round(304.0 * scale_y, 1),
            "caret_row_idx": z_caret.get("caret_row_idx"),
            "caret_zone": z_caret.get("caret_zone"),
            "has_offline_icon": False,
            "viewport_hash": vp_hash,
        }

    if not is_dark_editor or rec_fn is None:
        # Synthetic/light-mode fallback (keeps mock/unit tests 100% compatible)
        full = scan_map_frame_fast(
            str(img_path) if img_path is not None else img_bgr,
            fallback_top_line=fallback_top_line,
            fallback_file_name=fallback_file_name,
            frame_id=frame_id,
            page_index=page_index,
        )
        rows = [r for r in (full.get("logical_rows") or []) if int(r.get("line_number") or 0) > 0]
        tl = int(full.get("top_line") or (rows[0]["line_number"] if rows else fallback_top_line or 0))
        bl = int(full.get("bottom_line") or (rows[-1]["line_number"] if rows else tl))
        sbl = int(full.get("safe_bottom_line") or bl)
        gmap = [(float(r.get("y_top") or (304 + i * 27)), int(r["line_number"])) for i, r in enumerate(rows)]
        synth_next_idx: Optional[int] = None
        if rows and sbl > 0:
            for idx_r, r_item in enumerate(rows):
                if int(r_item["line_number"]) > sbl:
                    synth_next_idx = idx_r
                    break
            if synth_next_idx is None:
                synth_next_idx = len(rows)
        return {
            "ok": bool(tl > 0),
            "top_line": tl,
            "safe_bottom_line": sbl,
            "last_visible_gutter_line": sbl,
            "bottom_line": bl,
            "visible_visual_rows": max(1, len(rows)),
            "visible_gutter_rows_count": len(rows),
            "next_top_visual_row_idx": synth_next_idx,
            "offline_gutter_y": h - int(round(138 * scale_y)),
            "wrapped_rows_count": sum(1 for r in rows if r.get("is_wrapped")),
            "gutter_map": gmap,
            "pitch_y": float(full.get("pitch_y") or 27.0),
            "top_row_y": gmap[0][0] if gmap else 304.0,
            "caret_row_idx": None,
            "caret_zone": None,
            "has_offline_icon": False,
            "viewport_hash": vp_hash,
            "has_codescan_map_start": bool(full.get("has_codescan_map_start")),
            "has_codescan_map_end": bool(full.get("has_codescan_map_end")),
            "codescan_map_end_line": int(full.get("codescan_map_end_line") or 0),
            "full_ocr_result": full,
        }

    x_code_start = int(geom["x_code_start"])
    x_code_end = compute_editor_code_x_end(w, x_code_start, scale_x)
    body_y1 = max(0, int(round(294 * scale_y)))
    body_y2 = min(h, h - int(round(94 * scale_y)))
    offline_gutter_y = h - int(round(138 * scale_y))
    offline_badge_y = h - int(round(130 * scale_y))
    offline_badge_x_end = int(round(146 * scale_x))
    gutter_x_end = max(12, x_code_start - int(round(4 * scale_x)))

    body_slice = img_bgr[body_y1:body_y2, x_code_start:x_code_end]
    bg_bgr = np.median(body_slice.reshape(-1, 3), axis=0)
    probe_ptr_rel = _detect_and_erase_android_mouse_pointers_inplace(
        img_bgr[body_y1 : min(h, h - int(round(86 * scale_y))), 0:x_code_end],
        bg_bgr,
        scale_x=scale_x,
        scale_y=scale_y,
    )
    probe_gutter_ptr_y: List[Tuple[float, float]] = [
        (float(body_y1 + py1), float(body_y1 + py2))
        for (px1, py1, px2, py2) in probe_ptr_rel
        if px1 < x_code_start
    ]
    for gpb in (geom.get("mouse_pointer_bboxes") or []):
        if isinstance(gpb, (list, tuple)) and len(gpb) >= 4 and int(gpb[0]) < x_code_start:
            probe_gutter_ptr_y.append((float(gpb[1]), float(gpb[3])))
    body_slice = img_bgr[body_y1:body_y2, x_code_start:x_code_end]
    has_wide_offline = _detect_monochrome_wide_offline_pill(
        img_bgr,
        offline_badge_y=offline_badge_y,
        x_code_start=x_code_start,
        offline_badge_x_end=offline_badge_x_end,
        bg_bgr=bg_bgr,
        scale_y=scale_y,
    )

    diff_body = np.max(np.abs(body_slice.astype(np.int16) - bg_bgr.reshape(1, 1, 3).astype(np.int16)), axis=2)
    badge_rel_y = max(0, offline_badge_y - body_y1)
    gutter_badge_rel_y = max(0, offline_gutter_y - body_y1)
    if has_wide_offline and badge_rel_y < diff_body.shape[0]:
        diff_body[badge_rel_y:, : max(0, offline_badge_x_end - x_code_start)] = 0

    gutter_slice = img_bgr[body_y1:body_y2, 0:gutter_x_end]
    diff_gut = np.max(np.abs(gutter_slice.astype(np.int16) - bg_bgr.reshape(1, 1, 3).astype(np.int16)), axis=2)
    if gutter_badge_rel_y < diff_gut.shape[0]:
        diff_gut[gutter_badge_rel_y:, :] = 0

    row_has_ink = (np.count_nonzero(diff_body > 22, axis=1) >= 2) | (np.count_nonzero(diff_gut > 22, axis=1) >= 2)
    raw_bands: List[Tuple[int, int]] = []
    in_b = False
    y0 = 0
    for y_i in range(len(row_has_ink)):
        if row_has_ink[y_i] and not in_b:
            in_b = True
            y0 = y_i
        elif not row_has_ink[y_i] and in_b:
            in_b = False
            if y_i - y0 >= 4:
                raw_bands.append((y0, y_i))
    if in_b and (len(row_has_ink) - y0) >= 4:
        raw_bands.append((y0, len(row_has_ink)))

    raw_bands = _split_oversized_row_bands(raw_bands, diff_gut, diff_body, scale_y=scale_y)

    bands: List[Tuple[int, int]] = []
    for by1, by2 in raw_bands:
        if bands and (by1 - bands[-1][1]) <= 6 and (by2 - bands[-1][0]) <= int(round(23 * scale_y)):
            bands[-1] = (bands[-1][0], by2)
        else:
            bands.append((by1, by2))

    if not bands:
        return {
            "ok": False,
            "top_line": int(fallback_top_line or 0),
            "safe_bottom_line": int(fallback_top_line or 0),
            "last_visible_gutter_line": int(fallback_top_line or 0),
            "bottom_line": int(fallback_top_line or 0),
            "visible_visual_rows": 23,
            "visible_gutter_rows_count": 0,
            "next_top_visual_row_idx": None,
            "offline_gutter_y": offline_gutter_y,
            "wrapped_rows_count": 0,
            "gutter_map": [],
            "pitch_y": 27.0 * scale_y,
            "top_row_y": 304.0 * scale_y,
            "caret_row_idx": None,
            "caret_zone": None,
            "has_offline_icon": has_wide_offline,
            "viewport_hash": vp_hash,
        }

    default_pitch_y = 27.0 * scale_y
    band_cys = [body_y1 + 0.5 * (b1 + b2) for b1, b2 in bands]
    diffs_y = [
        band_cys[i + 1] - band_cys[i]
        for i in range(len(band_cys) - 1)
        if 20.0 * scale_y <= (band_cys[i + 1] - band_cys[i]) <= 34.0 * scale_y
    ]
    pitch_y = float(np.median(diffs_y)) if diffs_y else default_pitch_y
    half_h = int(round(0.49 * pitch_y))

    # Locate blinking cursor caret visual row in <2ms (extend down to h-86 so bottom-row carets are caught too!)
    caret_info = detect_editor_caret_row(
        img_bgr,
        x_code_start=x_code_start,
        x_code_end=x_code_end,
        body_y1=body_y1,
        body_y2=min(h, h - int(round(86 * scale_y))),
        band_cys=band_cys,
        scale_y=scale_y,
    )

    # Identify logical slot index for each visual band & collect gutter-anchored band indices
    row_slots: List[Optional[int]] = []
    anchored_bands: List[Tuple[int, int, int, int, int]] = []  # (rm_idx, sy1, sy2, gx1, gx2)
    wrapped_rows = 0
    next_slot = 0
    # Check whether a row below `offline_gutter_y` is a left-flushed wrapped string continuation (indent < 3 chars while previous row was indented >= 8 chars)
    code_col0_x = float(geom["code_left_x"])
    prev_indent_px = 0.0
    left_band_px = int(round(48 * scale_x))
    caret_row_detected = caret_info.get("caret_row_idx")
    for idx_b, cy in enumerate(band_cys):
        sy1 = max(body_y1 - 4, int(round(cy - half_h)))
        sy2 = min(h - int(round(88 * scale_y)), int(round(cy + half_h + 1)))
        c_row_diff = diff_body[max(0, sy1 - body_y1) : max(0, sy2 - body_y1), :]
        c_xs = np.where((c_row_diff > 22).any(axis=0))[0] if c_row_diff.size > 0 else np.array([], dtype=np.int64)
        # Exclude a thin 1-4px vertical cursor caret `|` at col 0 from indent measurement so an
        # indented JSON/code line with the caret at col 0 is NEVER misclassified as a left-flushed wrap!
        left_cols_cnt = int(np.count_nonzero(c_xs <= left_band_px)) if len(c_xs) > 0 else 0
        c_xs_text = c_xs[c_xs > left_band_px] if (0 < left_cols_cnt <= 5 and len(c_xs) > left_cols_cnt) else c_xs
        cur_indent_px = float(x_code_start + int(c_xs_text.min()) - code_col0_x) if len(c_xs_text) > 0 else prev_indent_px
        if cy < offline_gutter_y:
            b1_rel, b2_rel = bands[idx_b]
            tight_gut_px = int(np.count_nonzero(diff_gut[b1_rel:b2_rel, :] > 22))
            if tight_gut_px >= 12:
                gy1 = max(sy1, body_y1 + b1_rel - 1)
                gy2 = min(sy2, body_y1 + b2_rel + 1)
                if gy2 <= gy1 + 4:
                    gy1, gy2 = sy1, sy2
                g_bgr = img_bgr[gy1:gy2, 0:gutter_x_end]
                g_diff = np.max(np.abs(g_bgr.astype(np.int16) - bg_bgr.reshape(1, 1, 3).astype(np.int16)), axis=2)
                gxs = np.where(g_diff.max(axis=0) > 22)[0]
            else:
                gy1, gy2 = sy1, sy2
                g_bgr = img_bgr[sy1:sy2, 0:gutter_x_end]
                g_diff = np.zeros((0, 0), dtype=np.int16)
                gxs = np.array([], dtype=np.int64)
            if tight_gut_px >= 12 and len(gxs) >= 2 and int(np.count_nonzero(g_diff > 22)) >= 12:
                row_slots.append(next_slot)
                anchored_bands.append((idx_b, gy1, gy2, max(0, int(gxs.min()) - 4), min(g_bgr.shape[1], int(gxs.max()) + 5)))
                next_slot += 1
            else:
                row_slots.append(None)
                wrapped_rows += 1
        else:
            # Below offline_gutter_y:
            # 1) If the immediately preceding row above offline_gutter_y was ALREADY a 0-gutter wrapped
            #    continuation (e.g. a long minified JSON string starting on Ln 16734 and spilling past y=886),
            #    keep attaching rows below offline_gutter_y as wrapped continuations instead of inventing
            #    phantom line numbers (16735, 16736)!
            # 2) Also detect genuine left-flushed wrapped continuation after deeply indented `"path":`,
            #    requiring `left_cols_cnt >= 10` real ink columns near col 0 (never triggered by a 2px caret `|`)!
            prev_was_wrapped = bool(row_slots and row_slots[-1] is None)
            is_real_left_flushed_wrap = bool(
                prev_indent_px >= 90.0 * scale_x
                and cur_indent_px <= 28.0 * scale_x
                and left_cols_cnt >= 10
                and len(c_xs) >= 18
                and not (caret_row_detected == idx_b and left_cols_cnt < 12)
            )
            if (prev_was_wrapped and len(c_xs) >= 18) or is_real_left_flushed_wrap:
                row_slots.append(None)
                wrapped_rows += 1
                # Keep `prev_indent_px` from the parent indented line so multi-line wraps attach cleanly!
                continue
            else:
                row_slots.append(next_slot)
                next_slot += 1
        if len(c_xs) > 0:
            prev_indent_px = cur_indent_px

    # Select evenly spread anchor gutter digits (top 2, mid 2, bottom 2) PLUS bracketing anchors
    # immediately above & below any un-anchored band overlapping a gutter mouse pointer so
    # `_reconcile_occluded_gutter_rows` ALWAYS detects and restores occluded gutter numbers!
    if len(anchored_bands) <= 6:
        sample_anchors = anchored_bands
    else:
        mid = len(anchored_bands) // 2
        sample_idxs = {0, 1, max(0, mid - 1), mid, len(anchored_bands) - 2, len(anchored_bands) - 1}
        if probe_gutter_ptr_y:
            anch_band_positions = [ab[0] for ab in anchored_bands]
            pad_p = max(8.0, 0.4 * pitch_y)
            for idx_u, sl_u in enumerate(row_slots):
                if sl_u is None and band_cys[idx_u] < offline_gutter_y:
                    if any((py1 - pad_p) <= band_cys[idx_u] <= (py2 + pad_p) for py1, py2 in probe_gutter_ptr_y):
                        prev_ai = max((i for i, bpos in enumerate(anch_band_positions) if bpos < idx_u), default=None)
                        next_ai = min((i for i, bpos in enumerate(anch_band_positions) if bpos > idx_u), default=None)
                        if prev_ai is not None:
                            sample_idxs.add(prev_ai)
                        if next_ai is not None:
                            sample_idxs.add(next_ai)
        sample_anchors = [anchored_bands[i] for i in sorted(sample_idxs)]

    gut_crops = [
        _preprocess_dark_row_for_rec(img_bgr[sy1:sy2, gx1:gx2], bg_bgr, target_h=32)
        for (_, sy1, sy2, gx1, gx2) in sample_anchors
    ]
    raw_pairs: List[Tuple[int, int]] = []
    rm_to_raw_gut_probe: Dict[int, int] = {}
    if gut_crops:
        raw_g, _ = rec_fn(gut_crops)
        for (rm_i, _, _, _, _), g_item in zip(sample_anchors, raw_g or []):
            cleaned = _clean_gutter_digits(str(g_item[0] or ""))
            if _RE_GUTTER_DIGITS.match(cleaned):
                g_num = int(cleaned)
                if 0 < g_num < 500000:
                    rm_to_raw_gut_probe[rm_i] = g_num
                    raw_pairs.append((int(round(band_cys[rm_i])), g_num))

    # Reconcile any gutter digit occluded by a parked mouse pointer BEFORE solving `base_ln`
    above_flags_probe = [bool(cy < offline_gutter_y) for cy in band_cys]
    row_slots, promoted_cnt = _reconcile_occluded_gutter_rows(
        row_slots,
        band_cys,
        rm_to_raw_gut_probe,
        above_flags_probe,
        probe_gutter_ptr_y,
        pitch_y=pitch_y,
    )
    if promoted_cnt > 0:
        wrapped_rows = max(0, wrapped_rows - promoted_cnt)

    base_candidates: List[int] = [
        g_num - int(row_slots[rm_i])
        for rm_i, g_num in rm_to_raw_gut_probe.items()
        if rm_i < len(row_slots) and row_slots[rm_i] is not None
    ]

    base_ln: Optional[int] = None
    if base_candidates:
        counts = Counter(base_candidates)
        best_base, best_cnt = counts.most_common(1)[0]
        if best_cnt >= 2 or len(base_candidates) == 1:
            base_ln = int(best_base)
        else:
            corr = correct_gutter_sequence(raw_pairs, min_content_y=body_y1)
            if corr:
                cy_to_c = {int(p[0]): int(p[1]) for p in corr}
                cb = [
                    cy_to_c[int(round(band_cys[rm_i]))] - int(row_slots[rm_i])
                    for (rm_i, _, _, _, _) in sample_anchors
                    if row_slots[rm_i] is not None and int(round(band_cys[rm_i])) in cy_to_c
                ]
                if cb:
                    base_ln = int(Counter(cb).most_common(1)[0][0])
            if base_ln is None:
                base_ln = int(np.median(base_candidates))
    elif fallback_top_line > 0:
        base_ln = int(fallback_top_line)

    gutter_map: List[Tuple[float, int]] = []
    last_visible_gutter_line = 0
    last_visible_gutter_band_idx: Optional[int] = None
    visible_gutter_rows_count = 0
    safe_bot = 0
    full_bot = 0
    top_ln = 0
    clip_y_limit = h - int(round(109 * scale_y))
    # Strictly exclude lines covered by the bottom-left Teams Offline/Cloud-Sync icon (`cy >= offline_gutter_y`)
    # so `safe_bottom_line` ONLY counts clearly visible gutter lines above the offline icon!
    safe_y_limit = min(float(offline_gutter_y), float(clip_y_limit))
    if base_ln is not None:
        for idx_b, cy in enumerate(band_cys):
            slot = row_slots[idx_b]
            if slot is None:
                continue
            ln = int(base_ln + slot)
            if ln <= 0:
                continue
            if top_ln == 0:
                top_ln = ln
            full_bot = max(full_bot, ln)
            if cy < safe_y_limit:
                visible_gutter_rows_count += 1
                if ln >= last_visible_gutter_line:
                    last_visible_gutter_line = ln
                    last_visible_gutter_band_idx = idx_b
            gutter_map.append((round(cy, 1), ln))

    safe_bot = last_visible_gutter_line if last_visible_gutter_line > 0 else full_bot

    # Compute the EXACT 0-based visual row index of `safe_bottom_line + 1` (skipping any soft-wrapped
    # continuation rows belonging to `safe_bottom_line`). Scrolling down by `next_top_visual_row_idx`
    # visual rows places `safe_bottom_line + 1` accurately at visual row 0 (top of the next page)!
    next_top_visual_row_idx: Optional[int] = None
    if last_visible_gutter_band_idx is not None:
        j_next = last_visible_gutter_band_idx + 1
        while j_next < len(row_slots) and row_slots[j_next] is None:
            j_next += 1
        # If `safe_bottom_line` itself wraps all the way off the bottom (`j_next >= len(band_cys)`),
        # keep at least 1 wrapped row on screen (`len(band_cys) - 1`) so zero wrapped text is skipped.
        next_top_visual_row_idx = min(j_next, max(1, len(band_cys) - 1)) if j_next >= len(band_cys) else j_next
    elif band_cys:
        next_top_visual_row_idx = max(1, len(band_cys) - 2)

    # Count trailing wrapped continuation rows below the last guttered logical line so `part_wrap_align`
    # immediately detects bottom-wrapped spillover (e.g. minified JSON starting on Ln 16734).
    bottom_wrapped_extra_rows = 0
    for rs_val in reversed(row_slots):
        if rs_val is None:
            bottom_wrapped_extra_rows += 1
        else:
            break

    return {
        "ok": bool(top_ln > 0 and full_bot >= top_ln),
        "top_line": top_ln,
        "safe_bottom_line": safe_bot,
        "last_visible_gutter_line": last_visible_gutter_line or safe_bot,
        "bottom_line": full_bot,
        "visible_visual_rows": len(band_cys),
        "visible_gutter_rows_count": visible_gutter_rows_count,
        "next_top_visual_row_idx": next_top_visual_row_idx,
        "offline_gutter_y": offline_gutter_y,
        "wrapped_rows_count": wrapped_rows,
        "bottom_wrapped_extra_rows": bottom_wrapped_extra_rows,
        "is_zero_gutter_dark_editor": False,
        "gutter_map": gutter_map,
        "pitch_y": round(pitch_y, 2),
        "top_row_y": round(band_cys[0], 1),
        "caret_row_idx": caret_info.get("caret_row_idx"),
        "caret_zone": caret_info.get("caret_zone"),
        "has_offline_icon": has_wide_offline,
        "viewport_hash": vp_hash,
    }


def _is_digit_subsequence(short_digits: str, full_digits: str) -> bool:
    """Returns True if every digit of `short_digits` appears in order inside `full_digits`."""
    it = iter(full_digits)
    return all(ch in it for ch in short_digits)


_OCR_SQUIGGLE_CONFUSION_PAIRS = frozenset({
    ("x", "y"), ("y", "x"),
    ("e", "f"), ("f", "e"),
    ("a", "o"), ("o", "a"),
    ("e", "c"), ("c", "e"),
    ("t", "f"), ("f", "t"),
    ("i", "l"), ("l", "i"),
    ("1", "l"), ("l", "1"),
    ("0", "o"), ("o", "0"),
    ("u", "v"), ("v", "u"),
    ("d", "o"), ("o", "d"),
    ("n", "m"), ("m", "n"),
    ("g", "q"), ("q", "g"),
    ("p", "q"), ("q", "p"),
    ("e", "a"), ("a", "e"),
    ("s", "5"), ("5", "s"),
    ("i", "1"), ("1", "i"),
    ("r", "n"), ("n", "r"),
    ("h", "n"), ("n", "h"),
    ("c", "o"), ("o", "c"),
})


def _levenshtein_distance(a: str, b: str) -> int:
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        curr = [i]
        for j, cb in enumerate(b, 1):
            curr.append(min(prev[j] + 1, curr[j - 1] + 1, prev[j - 1] + (0 if ca == cb else 1)))
        prev = curr
    return prev[-1]


def apply_leading_wrap_continuations(
    map_lines_by_num: Dict[int, str],
    leading_wraps_by_target: Dict[int, Tuple[str, float]],
    *,
    map_line_conf: Optional[Dict[int, float]] = None,
    map_line_clipped: Optional[Dict[int, bool]] = None,
) -> int:
    """
    Stitches Row-0 orphan soft-wrapped continuations captured at the top of Frame N+1
    (e.g. clean unoccluded `"CommonUI/src/..."` on `pg914.png`, `pg972.png`, `pg1166.png`)
    onto `target_line = top_line - 1` when `target_line` is:
      1. A bare dangling key ending in `:` (e.g. `                "path":`)
      2. An unclosed string (`count('"') % 2 == 1`) that the continuation completes
      3. An `Offline`-pill-clipped `"path"`/`"name"` line whose quoted value is a clipped
         suffix of the clean unoccluded continuation (e.g. `"ommonUI/..."` -> `"CommonUI/..."`).
    Returns the number of lines repaired/upgraded.
    """
    if not map_lines_by_num or not leading_wraps_by_target:
        return 0
    repaired = 0
    re_bare_kv = re.compile(r'^(\s*)"([A-Za-z0-9_#]+)"\s*:\s*,?\s*$')
    re_kv_str = re.compile(r'^(\s*)"([A-Za-z0-9_#]+)"\s*:\s*"([^"]*)"([,.:;]?)\s*$')

    for target_ln, (wrap_raw, wrap_conf) in sorted(leading_wraps_by_target.items()):
        w_txt = str(wrap_raw or "").strip()
        if not w_txt or target_ln not in map_lines_by_num:
            continue
        existing = str(map_lines_by_num.get(target_ln) or "")
        ex_s = existing.strip()
        if not ex_s:
            continue
        indent = existing[: len(existing) - len(existing.lstrip())]

        # Case 1: Bare dangling key ending in `:` (e.g. `"path":`)
        m_bare = re_bare_kv.match(existing)
        if m_bare:
            k_name = m_bare.group(2)
            w_val = w_txt
            if not w_val.startswith('"') and (
                w_val.endswith(('"', '",', '".', '":', '";')) or "/" in w_val or "\\" in w_val
            ):
                w_val = '"' + w_val
            merged = canonicalize_map_line(
                f'"{k_name}": {w_val}',
                indent_prefix=indent,
                allow_close_unterminated=True,
            )
            map_lines_by_num[target_ln] = merged
            if map_line_conf is not None:
                map_line_conf[target_ln] = max(float(map_line_conf.get(target_ln, 0.0) or 0.0), float(wrap_conf or 0.9))
            if map_line_clipped is not None:
                map_line_clipped[target_ln] = False
            repaired += 1
            continue

        # Case 2: Unclosed quoted string on `target_line` (odd quote count)
        if ex_s.startswith('"') and (ex_s.count('"') % 2 == 1) and not w_txt.startswith('"'):
            merged = canonicalize_map_line(
                f"{ex_s}{w_txt}",
                indent_prefix=indent,
                allow_close_unterminated=True,
            )
            map_lines_by_num[target_ln] = merged
            if map_line_conf is not None:
                map_line_conf[target_ln] = max(float(map_line_conf.get(target_ln, 0.0) or 0.0), float(wrap_conf or 0.9))
            if map_line_clipped is not None:
                map_line_clipped[target_ln] = False
            repaired += 1
            continue

        # Case 3: Existing `"path"`/`"name"`/`"fileName"` value came from an Offline-clipped row
        # and the clean Row-0 continuation starts with `"` and ends with `"`/`",` and is strictly
        # cleaner/longer (e.g. `ommonUI/...` or `mmonUI/...` -> `CommonUI/...`)!
        m_kv = re_kv_str.match(existing)
        if m_kv and m_kv.group(2) in ("path", "name", "fileName") and w_txt.startswith('"') and w_txt.endswith(('"', '",')):
            ex_val = m_kv.group(3)
            w_inner = w_txt.rstrip(",")[1:-1] if len(w_txt.rstrip(",")) >= 2 else ""
            was_clipped = bool(map_line_clipped.get(target_ln, False)) if map_line_clipped is not None else False
            is_clipped_suffix = bool(
                w_inner
                and ex_val
                and len(w_inner) > len(ex_val)
                and (
                    w_inner.lower().endswith(ex_val.lower())
                    or (
                        "/" in ex_val
                        and "/" in w_inner
                        and ex_val.split("/", 1)[1].lower() == w_inner.split("/", 1)[1].lower()
                        and w_inner.split("/", 1)[0].lower().endswith(ex_val.split("/", 1)[0].lower())
                    )
                )
            )
            if is_clipped_suffix or (was_clipped and w_inner and difflib.SequenceMatcher(None, ex_val.lower(), w_inner.lower()).ratio() >= 0.72):
                merged = canonicalize_map_line(
                    f'"{m_kv.group(2)}": {w_txt}',
                    indent_prefix=indent,
                    allow_close_unterminated=True,
                )
                map_lines_by_num[target_ln] = merged
                if map_line_conf is not None:
                    map_line_conf[target_ln] = max(float(map_line_conf.get(target_ln, 0.0) or 0.0), float(wrap_conf or 0.9))
                if map_line_clipped is not None:
                    map_line_clipped[target_ln] = False
                repaired += 1
    return repaired


def cross_validate_map_lines_before_parse(map_lines_by_num: Dict[int, str]) -> Dict[int, str]:
    """
    Deterministic closed-schema structural cross-validator run BEFORE `parse_bundle_map_markdown`:
      - Repairs any residual missing-colon integer lines (`"#" 111.` -> `"#": 111,`, `"#" 31,` -> `"#": 31,`),
        bare value-less `"path":` lines, and malformed trailing `":` / `".` / mid-string `", ` on `"path"` / `"name"` lines.
      - Runs a directory-block majority-vote + bundle-wide canonical path-segment frequency pre-pass
        so red-squiggle directory drifts (`DxnamicEorm` / `DxnamicEarm` -> `DynamicForm`) are repaired
        BOTH on `directoryStructure[].path` AND across every child `code_scan_index.path` instead of
        blindly overwriting clean child paths!
      - Repairs Windows `\\` backslash OCR corruptions (`C:\\DevAnalysis\\...` OCR'd as `c:\\DevAnalysisll...\\IdebugProxy.ts`)
        from the bundle's majority Windows drive prefix + clean `directoryStructure[].path` + `files[].name`.
      - Tracks `projectName`, current `directoryStructure[].path`, current `files[].name`,
        `startLine`, and `endLine`.
      - Performs **bidirectional** `"name"` <-> `code_scan_index.path` cross-validation.
      - Cross-checks impossible bounds (`endLine < startLine`, e.g. `999 < 9771`) against
        Analyzer's deterministic `startLine + lines + 3` formula when OCR digits are an exact
        subsequence (e.g. `999` -> `9999`).
    """
    if not map_lines_by_num:
        return {}
    from collections import Counter

    out = dict(map_lines_by_num)
    ordered_lns = sorted(out.keys())

    # Pass 0: Re-canonicalize any residual cursor-clipped KV lines (`"rvtes": N`, `"files"-[`,
    # `"rath""..."`, `""":30,`, `"partIndex"5,`, `·"lines": 43,`, `Ur1` -> `Url`) so cached or
    # partially-occluded lines enter structural recovery cleanly.
    for ln in ordered_lns:
        raw_t = str(out.get(ln) or "")
        s0 = raw_t.strip()
        if not s0:
            continue
        if not _RE_VALID_MAP_SCHEMA_LINE.match(s0) or _RE_URL_OCR_ONE.search(s0):
            ind0 = raw_t[: len(raw_t) - len(raw_t.lstrip())]
            cand0 = canonicalize_map_line(s0, indent_prefix=ind0, allow_close_unterminated=True)
            if cand0 and (
                _RE_VALID_MAP_SCHEMA_LINE.match(cand0.strip())
                or (_RE_URL_OCR_ONE.search(s0) and not _RE_URL_OCR_ONE.search(cand0))
            ):
                out[ln] = cand0

    # Pass 1: Closed-schema structural delimiter recovery for 1-line and 2-line cursor-occluded runs
    # inside the JSON `{ ... }` body (e.g., parked Android mouse pointer over monochrome gray braces
    # leaving `""`, `→`, `←`, `一`, `』`, `,"`, `}"`, `}:"`, `:"`, `。"`, `、"`, `"`, or `)`).
    json_start_ln = next((ln for ln in ordered_lns if str(out.get(ln) or "").strip() == "{"), 0)
    json_end_ln = next((ln for ln in reversed(ordered_lns) if str(out.get(ln) or "").strip() == "}"), 0)
    if json_start_ln > 0 and json_end_ln > json_start_ln:
        json_lns = [ln for ln in ordered_lns if json_start_ln <= ln <= json_end_ln]
        re_bytes_line = re.compile(r'^"bytes"\s*:\s*\d+$')
        re_endline_line = re.compile(r'^"endLine"\s*:\s*\d+,$')
        re_hash_line = re.compile(r'^"#"\s*:\s*\d+,$')
        idx_j = 0
        while idx_j < len(json_lns):
            s_cur = str(out.get(json_lns[idx_j]) or "").strip()
            if s_cur and _RE_VALID_MAP_SCHEMA_LINE.match(s_cur):
                idx_j += 1
                continue
            j_end = idx_j
            while j_end < len(json_lns):
                sj = str(out.get(json_lns[j_end]) or "").strip()
                if sj and _RE_VALID_MAP_SCHEMA_LINE.match(sj):
                    break
                j_end += 1
            run = json_lns[idx_j:j_end]
            # Only repair contiguous 1-line or 2-line runs with adjacent valid anchors
            if len(run) == 1:
                r0 = run[0]
                p1 = str(out.get(r0 - 1) or "").strip()
                n1 = str(out.get(r0 + 1) or "").strip()
                if re_bytes_line.match(p1) and n1 in ("}", "},"):
                    out[r0] = "              }"
                elif (p1 in ("{", "},", "[", "],") or p1.endswith("[")) and n1.startswith(('"path":', '"name":', '"fileName":')):
                    if n1.startswith('"name":'):
                        out[r0] = "            {"
                    elif n1.startswith('"fileName":'):
                        out[r0] = "    {"
                    else:
                        out[r0] = "        {"
                elif p1 == "}" and n1.startswith('"path":'):
                    out[r0] = "        {"
                elif re_endline_line.match(p1) and re_hash_line.match(n1):
                    out[r0] = '              "code_scan_index": {'
            elif len(run) == 2 and run[1] == run[0] + 1:
                r0, r1 = run
                p1 = str(out.get(r0 - 1) or "").strip()
                p2 = str(out.get(r0 - 2) or "").strip()
                n1 = str(out.get(r1 + 1) or "").strip()
                n2 = str(out.get(r1 + 2) or "").strip()
                if re_bytes_line.match(p1):
                    if n1 == "{":
                        out[r0] = "              }"
                        out[r1] = "            },"
                    elif n1 == "]":
                        out[r0] = "              }"
                        out[r1] = "            }"
                elif p1 == "}" and re_bytes_line.match(p2) and n1.startswith('"name":'):
                    out[r0] = "            },"
                    out[r1] = "            {"
                elif p1 == "}" and re_bytes_line.match(p2) and n1 in ("},", "}"):
                    out[r0] = "            }"
                    out[r1] = "          ]"
                elif p1 == "]" and n1.startswith('"path":'):
                    out[r0] = "        },"
                    out[r1] = "        {"
                elif p1 == "}" and p2 == "}" and n1 == "{" and n2.startswith('"path":'):
                    out[r0] = "          ]"
                    out[r1] = "        },"
                elif p1 == "}" and p2 == "]" and n1 == "{" and n2.startswith('"fileName":'):
                    out[r0] = "      ]"
                    out[r1] = "    },"
                elif p1 == "]" and p2 == "}" and n1 == "{" and n2.startswith('"fileName":'):
                    out[r0] = "      ]"
                    out[r1] = "    },"
            idx_j = j_end

    re_proj = re.compile(r'^\s*"projectName"\s*:\s*"([^"]+)"')
    re_path_strict = re.compile(r'^(\s*)"path"\s*:\s*"([^"]*)"([,.:;]?)\s*$')
    re_path_relaxed = re.compile(r'^(\s*)"path"\s*:\s*"(.+?)\s*$')
    re_path_bare = re.compile(r'^(\s*)"path"\s*:\s*,?\s*$')
    re_name = re.compile(r'^(\s*)"name"\s*:\s*"([^"]+)"([,.:;]?)\s*$')
    re_csi = re.compile(r'^\s*"code_scan_index"\s*:\s*\{')
    re_start_line = re.compile(r'^\s*"startLine"\s*:\s*(\d+)')
    re_end_line = re.compile(r'^(\s*)"endLine"\s*:\s*(\d+)')
    re_lines = re.compile(r'^\s*"lines"\s*:\s*(\d+)')
    re_no_colon_hash = re.compile(r'^(\s*)"#"\s+(\d+)\s*[,.:;]?\s*$')
    re_win_drive = re.compile(r'^([A-Za-z]):([\\/])')

    def _clean_path_val(raw_tail: str) -> str:
        # Collapse mid-string `", ` / `". ` wrap glitch and strip trailing quote + punctuation
        v = re.sub(r'"\s*[,.:;]\s+', "", raw_tail)
        v = re.sub(r'"\s*[,.:;]?\s*$', "", v)
        v = re.sub(r"\s*/\s*", "/", v)
        v = re.sub(r"\.\s+(json|tsx|ts|jsx|js|yml|yaml|css|scss|md|sql|html)\b", r".\1", v, flags=re.IGNORECASE)
        return v.strip()

    # Pass 1.5: Directory-block majority-vote + bundle-wide canonical path-segment frequency table
    # AND bundle path-style detection (Windows `C:\\...` vs POSIX `<projectName>/...` vs relative).
    pre_proj_name = ""
    pre_in_csi = False
    dir_blocks: List[Dict[str, Any]] = []
    cur_blk: Optional[Dict[str, Any]] = None
    pre_cur_fname = ""
    win_drive_counts: Counter = Counter()
    total_csi_paths = 0
    proj_prefixed_csi_paths = 0
    posix_csi_paths = 0

    for ln in ordered_lns:
        txt = str(out.get(ln) or "")
        s = txt.strip()
        if not s:
            continue
        m_p = re_proj.match(txt)
        if m_p:
            pre_proj_name = m_p.group(1).strip()
            continue
        if re_csi.match(txt):
            pre_in_csi = True
            continue
        if s in ("}", "},"):
            if pre_in_csi:
                pre_in_csi = False
            else:
                pre_cur_fname = ""
            continue
        if not pre_in_csi:
            m_n = re_name.match(txt)
            if m_n:
                pre_cur_fname = m_n.group(2).strip()
                continue
            m_dp = re_path_strict.match(txt)
            m_dp_bare = None if m_dp else re_path_bare.match(txt)
            if m_dp or m_dp_bare:
                cur_blk = {
                    "ln": ln,
                    "indent": (m_dp or m_dp_bare).group(1),
                    "raw_dir": m_dp.group(2).strip().strip("/") if m_dp else "",
                    "child_dirs": [],
                }
                dir_blocks.append(cur_blk)
                continue
        else:
            m_ps = re_path_strict.match(txt)
            m_pr = None if m_ps else re_path_relaxed.match(txt)
            if m_ps or m_pr:
                val_c = m_ps.group(2).strip() if m_ps else _clean_path_val(m_pr.group(2))
                if not val_c:
                    continue
                total_csi_paths += 1
                m_wd = re_win_drive.match(val_c)
                if m_wd:
                    win_drive_counts[m_wd.group(1).upper()] += 1
                else:
                    posix_csi_paths += 1
                    norm_v = val_c.replace("\\", "/")
                    if pre_proj_name and norm_v.lower().startswith(pre_proj_name.lower() + "/"):
                        proj_prefixed_csi_paths += 1
                    if cur_blk is not None and "/" in norm_v:
                        v_no_proj = norm_v
                        if pre_proj_name and v_no_proj.lower().startswith(pre_proj_name.lower() + "/"):
                            v_no_proj = v_no_proj[len(pre_proj_name) + 1 :]
                        # Strip Offline-clipped project prefixes (`mmonUI/...`, `ommonUI/...`) so clean inner dirs still vote!
                        first_seg = norm_v.split("/", 1)[0]
                        if (
                            pre_proj_name
                            and first_seg.lower() != pre_proj_name.lower()
                            and len(first_seg) >= 3
                            and pre_proj_name.lower().endswith(first_seg.lower())
                        ):
                            v_no_proj = norm_v[len(first_seg) + 1 :]
                        if "/" in v_no_proj:
                            c_dir, c_base = v_no_proj.rsplit("/", 1)
                            # Only count children whose tail looks like a real filename
                            if c_dir and (not pre_cur_fname or c_base.lower() == pre_cur_fname.lower() or "." in c_base):
                                cur_blk["child_dirs"].append(c_dir.strip("/"))

    bundle_uses_win_paths = bool(
        total_csi_paths > 0
        and sum(win_drive_counts.values()) >= max(1, int(total_csi_paths * 0.5))
    )
    bundle_win_drive = f"{win_drive_counts.most_common(1)[0][0]}:" if win_drive_counts else ""
    bundle_uses_proj_prefix = bool(
        not bundle_uses_win_paths
        and pre_proj_name
        and (posix_csi_paths == 0 or proj_prefixed_csi_paths >= max(1, int(posix_csi_paths * 0.4)))
    )

    # Layer 1: Per-directory-block majority vote (declared dir_path vs child code_scan_index dirs)
    # Require >=2 independent agreeing children (`top_cnt >= 2 and top_cnt > raw_cnt`) and
    # non-case-only difference (so a single corrupted child or uppercase-glitched children like
    # `OrganiSms`/`_teSt` NEVER overwrite a clean `directoryStructure[].path` header!).
    for blk in dir_blocks:
        raw_dir = blk["raw_dir"]
        c_dirs = [cd for cd in blk["child_dirs"] if cd]
        consensus_dir = raw_dir
        if not raw_dir and c_dirs:
            consensus_dir = Counter(c_dirs).most_common(1)[0][0]
        elif raw_dir and raw_dir != "." and c_dirs:
            top_cd, top_cnt = Counter(c_dirs).most_common(1)[0]
            raw_cnt = sum(1 for cd in c_dirs if cd == raw_dir)
            if (
                top_cd != raw_dir
                and top_cd.lower() != raw_dir.lower()
                and top_cd.count("/") == raw_dir.count("/")
                and top_cnt >= 2
                and top_cnt > raw_cnt
                and not ("__" in raw_dir and "__" not in top_cd)
            ):
                sim_d = difflib.SequenceMatcher(None, raw_dir.lower(), top_cd.lower()).ratio()
                if sim_d >= 0.72:
                    consensus_dir = top_cd
        blk["consensus_dir"] = consensus_dir

    # Layer 2: Bundle-wide canonical path-segment frequency table across ALL directory blocks & children
    dir_block_seg_counts: Counter = Counter()
    all_seg_counts: Counter = Counter()
    for blk in dir_blocks:
        c_dir = blk.get("consensus_dir") or ""
        if c_dir and c_dir != ".":
            for seg in c_dir.split("/"):
                if seg:
                    dir_block_seg_counts[seg] += 1
                    all_seg_counts[seg] += 1
        for cd in blk["child_dirs"]:
            for seg in cd.split("/"):
                if seg:
                    all_seg_counts[seg] += 1

    def _is_ocr_squiggle_confusion_match(rare_s: str, canon_s: str) -> bool:
        if rare_s == canon_s:
            return False
        rl, cl = rare_s.lower(), canon_s.lower()
        # Never collapse singular/plural folders (`Form` vs `Forms`, `_tests_` vs `__test__`)
        r_core, c_core = rl.strip("_"), cl.strip("_")
        if r_core + "s" == c_core or c_core + "s" == r_core:
            return False
        # Never collapse versioned/numbered folders (`v1` vs `v2`, `Step1` vs `Step2`)
        r_digs = re.sub(r"\D+", "", rare_s)
        c_digs = re.sub(r"\D+", "", canon_s)
        if r_digs != c_digs and not (
            (len(r_digs) <= 1 and len(c_digs) == 0 and "1" in rare_s)
            or (len(c_digs) <= 1 and len(r_digs) == 0 and "1" in canon_s)
        ):
            return False
        if abs(len(rare_s) - len(canon_s)) > 1:
            return False
        ed = _levenshtein_distance(rare_s, canon_s)
        sim = difflib.SequenceMatcher(None, rl, cl).ratio()
        if ed <= 2 and sim >= 0.78:
            return True
        if len(rare_s) == len(canon_s) and len(rare_s) >= 8 and ed == 3 and sim >= 0.72:
            diffs = [(a.lower(), b.lower()) for a, b in zip(rare_s, canon_s) if a != b]
            if diffs and all((a == b or (a, b) in _OCR_SQUIGGLE_CONFUSION_PAIRS) for a, b in diffs):
                return True
        return False

    canonical_seg_map: Dict[str, str] = {}
    all_dir_segs = list(dir_block_seg_counts.keys())
    for seg, d_cnt in dir_block_seg_counts.items():
        if len(seg) < 5 or d_cnt > 3:
            continue
        best_canon = ""
        best_rank = (-999, -1, 0.0)
        for cand in all_dir_segs:
            if cand == seg:
                continue
            c_dcnt = dir_block_seg_counts[cand]
            c_acnt = all_seg_counts[cand]
            # Candidate must be strongly better supported in distinct directory blocks (or >=5x total occurrences,
            # or an exact same-length red-squiggle OCR-pair match for a 1-off segment vs >=3 clean occurrences)
            strong_dir_support = bool(c_dcnt >= max(4, d_cnt * 2))
            strong_total_support = bool(c_dcnt >= 2 and c_acnt >= max(10, all_seg_counts[seg] * 5))
            exact_squiggle_support = bool(
                d_cnt == 1
                and all_seg_counts[seg] == 1
                and c_acnt >= 3
                and len(seg) == len(cand)
                and len(seg) >= 7
                and all((a == b or (a.lower(), b.lower()) in _OCR_SQUIGGLE_CONFUSION_PAIRS) for a, b in zip(seg, cand))
            )
            if not (strong_dir_support or strong_total_support or exact_squiggle_support):
                continue
            if not _is_ocr_squiggle_confusion_match(seg, cand):
                continue
            ed = _levenshtein_distance(seg, cand)
            sim = difflib.SequenceMatcher(None, seg.lower(), cand.lower()).ratio()
            rank = (-ed, c_dcnt, sim)
            if rank > best_rank:
                best_rank = rank
                best_canon = cand
        if best_canon:
            canonical_seg_map[seg] = best_canon

    # Apply Layer 1 + Layer 2 canonical directory paths directly back to `directoryStructure[].path` lines
    for blk in dir_blocks:
        c_dir = blk.get("consensus_dir") or ""
        if c_dir and c_dir != "." and canonical_seg_map:
            c_dir = "/".join(canonical_seg_map.get(seg, seg) for seg in c_dir.split("/"))
        if c_dir and c_dir != blk["raw_dir"]:
            out[blk["ln"]] = f'{blk["indent"]}"path": "{c_dir}",'

    proj_name = ""
    cur_dir_path = ""
    cur_dir_path_ln = 0
    cur_dir_path_indent = ""
    cur_file_name = ""
    cur_file_name_ln = 0
    cur_file_name_indent = ""
    cur_start_line = 0
    cur_end_line = 0
    cur_end_line_ln = 0
    cur_end_line_indent = ""
    in_csi = False

    def _name_is_single_char_glitch_of(name_val: str, csi_base: str, dir_path: str) -> bool:
        if not name_val or not csi_base or name_val == csi_base:
            return False
        # Do not trust a `csi_base` that looks garbled, truncated, or contains spaces/1-for-l typos
        if " " in csi_base or "." not in csi_base or csi_base.endswith(("-", "/")) or re.search(r"[-_]1[a-z]{2,}", csi_base):
            return False
        nl, cl = name_val.lower(), csi_base.lower()
        # Case 1: `"name"` dropped the very first character of `csi_base` (e.g. `mailCOnsentMOdal` vs `EmailConsentModal`,
        # `XternalFOoter` vs `ExternalFooter`, `cInsurance...` vs `ccInsurance...`)
        if len(csi_base) == len(name_val) + 1 and cl[1:] == nl:
            dir_base = dir_path.rsplit("/", 1)[-1].lower() if dir_path else ""
            # Confirmed if csi_base starts with dir_base OR starts with doubled char (`cc`) OR name had odd shifted caps
            if (
                (dir_base and cl.startswith(dir_base))
                or (len(cl) >= 2 and cl[0] == cl[1])
                or bool(re.search(r"[A-Z]{2}[a-z]", name_val))
            ):
                return True
        # Case 2: `"name"` stuttered an extra duplicate first character (`sSummaryPage` vs `SummaryPage`)
        if len(name_val) == len(csi_base) + 1 and nl[1:] == cl and nl[0] == nl[1]:
            return True
        return False

    def _build_expected_csi_path(dir_path: str, file_name: str, win_drive_override: str = "") -> str:
        rel_p = f"{dir_path}/{file_name}" if (dir_path and dir_path != ".") else file_name
        eff_drive = win_drive_override or (bundle_win_drive if bundle_uses_win_paths else "")
        if eff_drive:
            # Valid JSON escaped Windows backslashes (`\\` in raw JSON text -> `\` after json.loads)
            win_rel = "\\\\".join(seg for seg in rel_p.replace("\\", "/").split("/") if seg)
            return f"{eff_drive}\\\\{win_rel}"
        if proj_name and bundle_uses_proj_prefix:
            return f"{proj_name}/{rel_p}".replace("//", "/")
        if proj_name and not rel_p.lower().startswith(proj_name.lower() + "/"):
            return f"{proj_name}/{rel_p}".replace("//", "/")
        return rel_p.replace("//", "/")

    for ln in ordered_lns:
        txt = str(out.get(ln) or "")
        s = txt.strip()
        if not s:
            continue

        # Repair residual missing-colon `"#"` line (e.g. `"#" 111.` -> `"#": 111,`)
        m_nh = re_no_colon_hash.match(txt)
        if m_nh:
            out[ln] = f'{m_nh.group(1)}"#": {m_nh.group(2)},'
            continue

        m_p = re_proj.match(txt)
        if m_p:
            proj_name = m_p.group(1).strip()
            continue
        if re_csi.match(txt):
            in_csi = True
            continue
        if s in ("}", "},"):
            if in_csi:
                in_csi = False
            else:
                # Exiting a file/directory/part object: clear per-file state so a corrupted `"name"`
                # in the NEXT file can NEVER inherit the PREVIOUS file's `cur_file_name` and poison
                # `code_scan_index.path`!
                cur_file_name = ""
                cur_file_name_ln = 0
                cur_start_line = 0
                cur_end_line = 0
                cur_end_line_ln = 0
            continue
        if s == "{" and not in_csi:
            cur_file_name = ""
            cur_file_name_ln = 0
            cur_start_line = 0
            cur_end_line = 0
            cur_end_line_ln = 0
            continue

        if not in_csi:
            m_n = re_name.match(txt)
            if m_n:
                cur_file_name_indent = m_n.group(1)
                cur_file_name = m_n.group(2).strip()
                cur_file_name_ln = ln
                if m_n.group(3) in (":", ".", ";") or not m_n.group(3):
                    out[ln] = f'{cur_file_name_indent}"name": "{cur_file_name}",'
                continue
            m_sl = re_start_line.match(txt)
            if m_sl:
                cur_start_line = int(m_sl.group(1))
                continue
            m_el = re_end_line.match(txt)
            if m_el:
                cur_end_line_indent = m_el.group(1)
                cur_end_line = int(m_el.group(2))
                cur_end_line_ln = ln
                continue
            m_dp = re_path_strict.match(txt)
            if m_dp:
                cur_dir_path_indent = m_dp.group(1)
                cur_dir_path = m_dp.group(2).strip().strip("/")
                cur_dir_path_ln = ln
                if m_dp.group(3) in (":", ".", ";") or not m_dp.group(3):
                    out[ln] = f'{cur_dir_path_indent}"path": "{m_dp.group(2).strip()}",'
                continue
        else:
            # Inside `code_scan_index`:
            m_fl = re_lines.match(txt)
            if m_fl:
                flines = int(m_fl.group(1))
                if cur_start_line > 0 and cur_end_line_ln > 0 and flines >= 0:
                    exp_end = cur_start_line + flines + 3
                    exp_lines_from_bounds = cur_end_line - cur_start_line - 3
                    if (
                        cur_end_line >= cur_start_line + 3
                        and flines != exp_lines_from_bounds
                        and abs(flines - exp_lines_from_bounds) > 12
                        and (
                            _is_digit_subsequence(str(exp_lines_from_bounds), str(flines))
                            or _is_digit_subsequence(str(flines), str(exp_lines_from_bounds))
                        )
                        and not (
                            _is_digit_subsequence(str(cur_end_line), str(exp_end))
                            and cur_end_line < cur_start_line
                        )
                    ):
                        # `startLine` & `endLine` are consistent while `"lines"` suffered a spurious/dropped digit!
                        ln_ind = txt[: len(txt) - len(txt.lstrip())]
                        out[ln] = f'{ln_ind}"lines": {exp_lines_from_bounds},'
                    elif exp_end >= cur_start_line and (
                        cur_end_line < cur_start_line
                        or abs(cur_end_line - exp_end) > 12
                    ):
                        # Repair BOTH dropped-digit (`999` vs `9999`) AND spurious extra-digit (`10481` vs `1048`)
                        # endLine OCR glitches whenever the observed digits and expected digits are an exact subsequence
                        if _is_digit_subsequence(str(cur_end_line), str(exp_end)) or _is_digit_subsequence(str(exp_end), str(cur_end_line)):
                            out[cur_end_line_ln] = f'{cur_end_line_indent}"endLine": {exp_end},'
                            cur_end_line = exp_end
                continue

            # Repair bare value-less `"path":` lines deterministically from tracked project/dir/file!
            m_pb = re_path_bare.match(txt)
            if m_pb and cur_file_name and (proj_name or cur_dir_path):
                expected_bare = _build_expected_csi_path(cur_dir_path, cur_file_name)
                out[ln] = f'{m_pb.group(1)}"path": "{expected_bare}",'
                continue

            m_ps = re_path_strict.match(txt)
            m_pr = None if m_ps else re_path_relaxed.match(txt)
            if m_ps or m_pr:
                indent = (m_ps or m_pr).group(1)
                val_clean = m_ps.group(2).strip() if m_ps else _clean_path_val(m_pr.group(2))
                had_syntax_glitch = bool(m_pr is not None or (m_ps is not None and m_ps.group(3) != ","))

                # Windows `\\` backslash OCR corruption repair (e.g. `c:\DevAnalysisll...\server\IdebugProxy.ts`)
                m_val_win = re_win_drive.match(val_clean)
                is_win_val = bool(m_val_win is not None or (bundle_uses_win_paths and cur_dir_path and cur_file_name))
                if is_win_val and cur_file_name:
                    eff_drive = f"{m_val_win.group(1).upper()}:" if m_val_win else (bundle_win_drive or "C:")
                    expected_win = _build_expected_csi_path(cur_dir_path, cur_file_name, win_drive_override=eff_drive)
                    if val_clean != expected_win or had_syntax_glitch:
                        # Compare normalized alphanumeric skeletons to confirm this is the same path with `\\` OCR noise
                        val_skel = re.sub(r"[^a-z0-9.]+", "", val_clean.lower())
                        exp_skel = re.sub(r"[^a-z0-9.]+", "", expected_win.lower())
                        win_sim = difflib.SequenceMatcher(None, val_skel, exp_skel).ratio() if (val_skel and exp_skel) else 0.0
                        if win_sim >= 0.62 or not val_clean or val_clean.lower().endswith(cur_file_name.lower()):
                            out[ln] = f'{indent}"path": "{expected_win}",'
                            continue

                if proj_name and cur_file_name:
                    csi_base = val_clean.rsplit("/", 1)[-1] if "/" in val_clean else val_clean
                    # Bidirectional check 0: leading comma-for-dot on dotfiles (`,env` vs `.env`)
                    if cur_file_name_ln > 0 and cur_file_name.startswith(",") and csi_base.startswith(".") and cur_file_name[1:] == csi_base[1:]:
                        cur_file_name = csi_base
                        out[cur_file_name_ln] = f'{cur_file_name_indent}"name": "{cur_file_name}",'
                    # Bidirectional check 1: if `"name"` had a 1-char drop/stutter while `csi_base` is clean, repair `"name"`!
                    elif cur_file_name_ln > 0 and _name_is_single_char_glitch_of(cur_file_name, csi_base, cur_dir_path):
                        cur_file_name = csi_base
                        out[cur_file_name_ln] = f'{cur_file_name_indent}"name": "{cur_file_name}",'
                    # Bidirectional check 2: if `"name"` and `csi_base` differ ONLY in `1` vs `l` and `csi_base`
                    # has letter `l` where `"name"` has mid-word digit `1` (e.g. `D1xUSPSApiClient.ts` vs `DlxUSPSApiClient.ts`),
                    # prefer the cleaner `csi_base`!
                    elif (
                        cur_file_name_ln > 0
                        and csi_base
                        and cur_file_name != csi_base
                        and len(cur_file_name) == len(csi_base)
                        and cur_file_name.replace("1", "l").lower() == csi_base.replace("1", "l").lower()
                        and len(re.findall(r"[A-Za-z]1[A-Za-z]", cur_file_name)) > len(re.findall(r"[A-Za-z]1[A-Za-z]", csi_base))
                    ):
                        cur_file_name = csi_base
                        out[cur_file_name_ln] = f'{cur_file_name_indent}"name": "{cur_file_name}",'
                    # Bidirectional check 3: if `"name"` and `csi_base` differ ONLY in letter-case and `csi_base`
                    # has pixel-verified uppercase letters (from `"path"` which includes `proj_name`) that `"name"` missed,
                    # preserve the cleaner PascalCase/camelCase `csi_base`!
                    elif (
                        cur_file_name_ln > 0
                        and csi_base
                        and cur_file_name != csi_base
                        and cur_file_name.lower() == csi_base.lower()
                        and sum(1 for c in csi_base if c.isupper()) > sum(1 for c in cur_file_name if c.isupper())
                        and not any(c in _UNAMBIGUOUS_CAP_LETTERS for c in cur_file_name)
                    ):
                        cur_file_name = csi_base
                        out[cur_file_name_ln] = f'{cur_file_name_indent}"name": "{cur_file_name}",'

                    # Bidirectional check 4: repair case-only lowercase drift on `directoryStructure[].path` from `code_scan_index.path`
                    if cur_dir_path_ln > 0 and cur_dir_path and cur_dir_path != "." and "/" in val_clean:
                        val_no_proj = val_clean
                        if val_no_proj.lower().startswith(proj_name.lower() + "/"):
                            val_no_proj = val_no_proj[len(proj_name) + 1 :]
                        csi_dir = val_no_proj.rsplit("/", 1)[0] if "/" in val_no_proj else ""
                        if (
                            csi_dir
                            and csi_dir != cur_dir_path
                            and csi_dir.lower() == cur_dir_path.lower()
                            and sum(1 for c in csi_dir if c.isupper()) > sum(1 for c in cur_dir_path if c.isupper())
                            and not any(c in _UNAMBIGUOUS_CAP_LETTERS for c in cur_dir_path)
                        ):
                            cur_dir_path = csi_dir
                            out[cur_dir_path_ln] = f'{cur_dir_path_indent}"path": "{cur_dir_path}",'

                    expected_rel = (
                        f"{cur_dir_path}/{cur_file_name}"
                        if (cur_dir_path and cur_dir_path != ".")
                        else cur_file_name
                    )
                    expected_full = f"{proj_name}/{expected_rel}".replace("//", "/")

                    if val_clean != expected_full or had_syntax_glitch:
                        vl = val_clean.lower()
                        el = expected_full.lower()
                        sim = difflib.SequenceMatcher(None, vl, el).ratio()
                        # Match by similarity, suffix match (including Offline-clipped prefixes like `mmonUI/...`),
                        # OR truncated wrap prefix match (e.g. `...cUstom-`, `...stori`)
                        is_prefix_trunc = bool(len(vl) >= 16 and el.startswith(vl))
                        is_suffix_match = bool(
                            len(vl) >= 8
                            and (
                                expected_rel.lower().endswith(vl.lstrip("/"))
                                or el.endswith(vl.lstrip("/"))
                            )
                        )
                        if sim >= 0.68 or is_prefix_trunc or is_suffix_match:
                            out[ln] = f'{indent}"path": "{expected_full}",'
                        elif had_syntax_glitch:
                            out[ln] = f'{indent}"path": "{val_clean}",'
                elif had_syntax_glitch:
                    out[ln] = f'{indent}"path": "{val_clean}",'
    return out


def compute_map_viewport_hash(img_or_path: Any) -> str:
    """
    Computes a fast (<3ms) MD5 hash over ONLY the Teams Markdown editor gutter + code canvas
    (`[20%:91%, 0:95%]`), completely ignoring the Android status bar clock (`11:28` -> `11:29`)
    and bottom taskbar so duplicate pages are detected with 100% precision.
    """
    try:
        img = None
        if isinstance(img_or_path, (str, Path)):
            img = cv2.imread(str(img_or_path), cv2.IMREAD_GRAYSCALE)
        elif isinstance(img_or_path, (bytes, bytearray)) and len(img_or_path) > 64:
            img = cv2.imdecode(np.frombuffer(img_or_path, dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
        elif isinstance(img_or_path, np.ndarray) and img_or_path.size > 0:
            img = cv2.cvtColor(img_or_path, cv2.COLOR_BGR2GRAY) if img_or_path.ndim == 3 else img_or_path
        if img is None or img.size == 0:
            return ""
        ih, iw = img.shape[:2]
        roi = img[int(ih * 0.20) : int(ih * 0.91), 0 : int(iw * 0.95)]
        if roi.size == 0:
            roi = img
        return hashlib.md5(roi.tobytes()).hexdigest()
    except Exception:
        return ""


def probe_map_eof_line_from_image(
    image_input: Any,
    fallback_file_name: str = "",
) -> Dict[str, Any]:
    """
    Determines the exact EOF total line number of an open `[project]_map.md` file after
    dispatching `Ctrl+End` — explicitly handling the Teams Markdown Editor bottom-left
    `Offline` / `Cloud` overlay icon that frequently occludes the last 1–3 gutter numbers:
      1. Runs `scan_map_frame_fast()` which solves exact gutter consensus ABOVE the badge
         and counts every non-wrapped code row BELOW the badge down to `h - 94`.
      2. Checks `detect_offline_editor_overlay(..., use_ocr=False)` (<5ms CV check).
      3. If `<!-- CODESCAN_MAP_END -->` is visible, uses its exact line number directly.
      4. If the wide `Offline` icon occluded the final 1–2 structural closing lines
         (so the last visible row is `}` or ```` ``` ````), extrapolates exact EOF (`+2` or `+1`)
         from the canonical Analyzer map trailer (`}` -> ```` ``` ```` -> `<!-- CODESCAN_MAP_END -->`).
    """
    offline_detected = False
    try:
        from ocr_engine import detect_offline_editor_overlay
        ov = detect_offline_editor_overlay(image_input, use_ocr=False)
        offline_detected = bool(ov.get("detected") or ov.get("offline_detected"))
    except Exception:
        offline_detected = False

    ext = scan_map_frame_fast(
        image_input,
        fallback_top_line=0,
        fallback_file_name=fallback_file_name,
        frame_id="p0_map_eof_probe",
        page_index=0,
    )
    rows = [r for r in (ext.get("logical_rows") or []) if isinstance(r, dict) and int(r.get("line_number") or 0) > 0]
    top_ln = int(ext.get("top_line") or (min((int(r["line_number"]) for r in rows), default=0)))
    bot_ln = int(ext.get("bottom_line") or (max((int(r["line_number"]) for r in rows), default=0)))
    has_end = bool(ext.get("has_codescan_map_end"))
    end_ln = int(ext.get("codescan_map_end_line") or 0)

    eof_line = bot_ln
    method = "gutter_direct"
    if has_end and end_ln > 0:
        eof_line = max(bot_ln, end_ln)
        method = "codescan_map_end_marker"
    elif bot_ln > 0 and offline_detected:
        # Check whether the wide `Offline` pill hid the final closing fence or `CODESCAN_MAP_END`
        last_non_blank = next((str(r.get("text") or "").strip() for r in reversed(rows) if str(r.get("text") or "").strip()), "")
        if last_non_blank == "```":
            eof_line = bot_ln + 1
            method = "offline_icon_extrapolated_from_fence"
        elif last_non_blank == "}":
            eof_line = bot_ln + 2
            method = "offline_icon_extrapolated_from_brace"
        else:
            eof_line = bot_ln
            method = "gutter_extrapolated_past_offline_icon"
    elif bot_ln <= 0:
        method = "unreadable"

    return {
        "eof_line": int(eof_line),
        "top_line": int(top_ln),
        "bottom_line": int(bot_ln),
        "has_codescan_map_end": has_end,
        "codescan_map_end_line": end_ln,
        "offline_overlay_detected": offline_detected,
        "eof_probe_method": method,
        "logical_rows": rows,
        "detected_title_bar_file_name": str(ext.get("detected_title_bar_file_name") or ""),
        "viewport_hash": compute_map_viewport_hash(image_input),
    }


def compute_missing_line_ranges(
    line_numbers: List[int],
    start_line: int = 1,
    end_line: int = 0,
) -> List[List[int]]:
    """Returns inclusive `[gap_start, gap_end]` intervals missing from `start_line..end_line`."""
    present = sorted({int(n) for n in line_numbers if int(n) > 0})
    if not present:
        return [[start_line, end_line]] if end_line >= start_line else []
    lo = max(1, int(start_line or present[0]))
    hi = max(int(end_line or 0), present[-1])
    present_set = set(present)
    gaps: List[List[int]] = []
    cur_start: Optional[int] = None
    for ln in range(lo, hi + 1):
        if ln not in present_set:
            if cur_start is None:
                cur_start = ln
        else:
            if cur_start is not None:
                gaps.append([cur_start, ln - 1])
                cur_start = None
    if cur_start is not None:
        gaps.append([cur_start, hi])
    return gaps


def reconcile_stitched_map_lines_with_schema(
    map_lines_by_num: Dict[int, str],
    recreated_map_json: Dict[str, Any],
) -> Dict[int, str]:
    """
    Cross-reconciles stitched `_map.md` lines against the parsed `map.json` schema:
      - Repairs italic blockquote header Lines 3-5 if italic OCR misread a bold number or pipe
        while the non-italic JSON header fields (`totalParts`, `totalProjectFiles`, `totalLines`,
        `totalChars`, `totalSize`, `generatedBy`, `generatedAt`) parsed cleanly.
      - Cross-reconciles `code_scan_index.path` root prefix case against `projectName`.
    """
    if not map_lines_by_num or not isinstance(recreated_map_json, dict):
        return dict(map_lines_by_num or {})

    out = dict(map_lines_by_num)
    proj_name = str(recreated_map_json.get("projectName") or "").strip()
    gen_by = str(recreated_map_json.get("generatedBy") or "").strip()
    gen_at = str(recreated_map_json.get("generatedAt") or "").strip()
    tot_parts = int(recreated_map_json.get("totalParts") or 0)
    tot_files = int(recreated_map_json.get("totalProjectFiles") or 0)
    tot_size = str(recreated_map_json.get("totalSize") or "").strip()
    tot_lines = int(recreated_map_json.get("totalLines") or 0)
    tot_chars = int(recreated_map_json.get("totalChars") or 0)

    for ln in range(1, 7):
        txt = out.get(ln)
        if not txt:
            continue
        low = txt.lower()
        if ln == 1 and txt.lstrip().startswith("#") and "(bundle map)" in low and proj_name:
            out[ln] = f"# {proj_name} (Bundle Map)"
        elif "generated by" in low and gen_by:
            out[ln] = f"> **Generated by {gen_by}** | {gen_at}" if gen_at else f"> **Generated by {gen_by}**"
        elif "total parts:" in low and tot_parts > 0:
            out[ln] = f"> Total Parts: **{tot_parts}** | Total Project Files: **{tot_files:,}**" if tot_files >= 1000 else f"> Total Parts: **{tot_parts}** | Total Project Files: **{tot_files}**"
        elif "total size:" in low and tot_size and tot_lines > 0:
            out[ln] = f"> Total Size: **{tot_size}** | Total Lines: **{tot_lines:,}** | Total Characters: **{tot_chars:,}**"

    if proj_name:
        # Ensure consistent project root casing in JSON `"path": "<projectName>/..."` lines
        pfx_re = re.compile(
            r'^(\s*"path"\s*:\s*")(' + re.escape(proj_name) + r')([/\\])',
            re.IGNORECASE,
        )
        for ln, txt in list(out.items()):
            if '"path"' in txt:
                out[ln] = pfx_re.sub(lambda m: f"{m.group(1)}{proj_name}{m.group(3)}", txt)

    return out


def validate_bundle_map_integrity(
    recreated_map_json: Optional[Dict[str, Any]],
    ocr_map_lines: Optional[List[Dict[str, Any]]] = None,
    map_frames: Optional[List[Dict[str, Any]]] = None,
    *,
    map_start_line: int = 0,
    map_end_line: int = 0,
    stop_gate_triggered: bool = False,
) -> Dict[str, Any]:
    """
    Mathematical self-audit proving `_map.md` -> `map.json` is 100% consistent before
    allowing it to police downstream `_part#.md` OCR verification checks.
    """
    checks: List[Dict[str, Any]] = []
    discrepancies: List[str] = []
    warnings: List[str] = []

    def _add_check(check_id: str, label: str, passed: bool, detail: str, severity: str = "error") -> None:
        checks.append({
            "id": check_id,
            "label": label,
            "passed": bool(passed),
            "detail": detail,
            "severity": "ok" if passed else severity,
        })
        if not passed:
            if severity == "warning":
                warnings.append(f"{label}: {detail}")
            else:
                discrepancies.append(f"{label}: {detail}")

    lines_list = [r for r in (ocr_map_lines or []) if isinstance(r, dict) and int(r.get("line_number") or 0) > 0]
    line_nums = [int(r["line_number"]) for r in lines_list]
    used_frame_spans = False
    if not line_nums and map_frames:
        # When OCR hasn't completed yet (pending_ocr / blocked_by_gaps / live capture), derive line continuity
        # from captured frame spans (`top_line..bottom_line`) instead of falsely reporting 0/EOF (100% missing)!
        frame_covered: set[int] = set()
        for mf in map_frames:
            if not isinstance(mf, dict):
                continue
            ft = int(mf.get("top_line") or 0)
            fb = int(mf.get("bottom_line") or mf.get("safe_bottom_line") or 0)
            if ft > 0 and fb >= ft and (fb - ft) <= 200:
                frame_covered.update(range(ft, fb + 1))
        if frame_covered:
            line_nums = sorted(frame_covered)
            used_frame_spans = True
    eff_end = max(int(map_end_line or 0), max(line_nums, default=0))
    missing_ranges = compute_missing_line_ranges(line_nums, start_line=1, end_line=eff_end) if eff_end > 0 else []
    missing_count = sum((b - a + 1) for a, b in missing_ranges)
    coverage_pct = round(100.0 * max(0, eff_end - missing_count) / max(1, eff_end), 2) if eff_end > 0 else 0.0

    # 1. Line continuity check
    _add_check(
        "line_continuity",
        "Line Continuity (Zero Gaps)",
        bool(eff_end > 0 and missing_count == 0 and not used_frame_spans),
        (
            f"100% continuous ({len(set(line_nums)):,}/{eff_end:,} lines, 0 gaps)"
            if eff_end > 0 and missing_count == 0 and not used_frame_spans
            else (
                f"Capture covers {len(set(line_nums)):,}/{eff_end:,} lines ({coverage_pct:.1f}%, {len(missing_ranges)} gap(s)) — awaiting OCR"
                if used_frame_spans
                else f"{missing_count:,} missing line(s) across {len(missing_ranges)} gap(s) ({coverage_pct:.1f}% coverage)"
            )
        ),
    )

    # 2. Stop gate check
    _add_check(
        "map_end_stop_gate",
        "CODESCAN_MAP_END Stop Gate",
        bool(stop_gate_triggered),
        f"Reached at Line {map_end_line}" if stop_gate_triggered else "CODESCAN_MAP_END marker not captured yet",
    )

    schema = recreated_map_json if isinstance(recreated_map_json, dict) else {}
    parts = [p for p in (schema.get("parts") or []) if isinstance(p, dict)]

    # 3. Parts count & sequential indexing
    decl_parts = int(schema.get("totalParts") or 0)
    part_indices = [int(p.get("partIndex") or 0) for p in parts]
    expected_indices = list(range(1, decl_parts + 1)) if decl_parts > 0 else []
    parts_ok = bool(decl_parts > 0 and len(parts) == decl_parts and sorted(part_indices) == expected_indices)
    _add_check(
        "parts_completeness",
        "Parts Completeness",
        parts_ok,
        f"{len(parts)}/{decl_parts} parts indexed sequentially" if parts_ok else f"Parsed {len(parts)} parts vs declared totalParts={decl_parts}",
    )

    # 4. Project file count checksum
    decl_total_files = int(schema.get("totalProjectFiles") or 0)
    sum_part_files_decl = sum(int(p.get("filesInPart") or 0) for p in parts)
    actual_flattened_files = 0
    part_file_mismatches: List[str] = []
    part_line_mismatches: List[str] = []
    part_byte_mismatches: List[str] = []
    file_invariant_errors: List[str] = []

    for pt in parts:
        pno = int(pt.get("partIndex") or 0)
        pt_decl_f = int(pt.get("filesInPart") or 0)
        pt_decl_lines = int(pt.get("partTotalLines") or 0)
        pt_decl_bytes = int(pt.get("partSizeBytes") or 0)

        flat_files: List[Tuple[str, Dict[str, Any]]] = []
        for dg in (pt.get("directoryStructure") or []):
            if not isinstance(dg, dict):
                continue
            dpath = str(dg.get("path") or "").strip().strip("/\\")
            for f_obj in (dg.get("files") or []):
                if isinstance(f_obj, dict):
                    flat_files.append((dpath, f_obj))

        actual_flattened_files += len(flat_files)
        if pt_decl_f > 0 and len(flat_files) != pt_decl_f:
            part_file_mismatches.append(f"Part {pno}: {len(flat_files)}/{pt_decl_f} files")

        sum_f_lines = 0
        sum_f_bytes = 0
        seen_fnums: List[int] = []
        valid_intervals: List[Tuple[int, int, str]] = []
        for dpath, f_obj in flat_files:
            csi = f_obj.get("code_scan_index") if isinstance(f_obj.get("code_scan_index"), dict) else {}
            fnum = int(csi.get("#") or 0)
            flines = int(csi.get("lines") or 0)
            fbytes = int(csi.get("bytes") or 0)
            sl = int(f_obj.get("startLine") or 0)
            el = int(f_obj.get("endLine") or 0)
            fname = str(f_obj.get("name") or "").strip()
            fpath = str(csi.get("path") or "").strip().replace("\\", "/")
            fpath_norm = re.sub(r"^\./+", "", re.sub(r"/+", "/", re.sub(r"^[A-Za-z]:/+", "", fpath))).strip("/")
            dpath_norm = re.sub(r"^\./+", "", re.sub(r"/+", "/", re.sub(r"^[A-Za-z]:/+", "", dpath.replace("\\", "/")))).strip("/")

            sum_f_lines += flines
            sum_f_bytes += fbytes
            if fnum > 0:
                seen_fnums.append(fnum)
            if sl <= 0 or el < sl:
                file_invariant_errors.append(f"Part {pno} {fname}: invalid bounds L{sl}-L{el}")
            else:
                valid_intervals.append((sl, el, fname))

            if not fname or not fpath or fpath.endswith(("/", ":")):
                file_invariant_errors.append(f"Part {pno} #{fnum}: missing or dangling path/name (name='{fname}', path='{fpath}')")
            else:
                if not fpath_norm.lower().endswith(f"/{fname.lower()}") and fpath_norm.lower() != fname.lower():
                    file_invariant_errors.append(f"Part {pno} #{fnum}: name '{fname}' != path '{fpath}'")
                elif dpath_norm and dpath_norm.lower() not in (".", "root"):
                    expected_dir_file = f"{dpath_norm}/{fname}".lower()
                    if not (
                        fpath_norm.lower().endswith(f"/{expected_dir_file}")
                        or fpath_norm.lower() == expected_dir_file
                    ):
                        file_invariant_errors.append(
                            f"Part {pno} #{fnum}: path '{fpath}' != dir '{dpath}' + name '{fname}'"
                        )

        # Check pairwise non-overlap in actual file startLine order (directoryStructure groups alphabetically by folder)
        valid_intervals.sort(key=lambda iv: (iv[0], iv[1]))
        prev_end = 0
        for sl, el, fname in valid_intervals:
            if prev_end > 0 and sl <= prev_end:
                file_invariant_errors.append(f"Part {pno} {fname}: overlapping startLine L{sl} <= prev L{prev_end}")
            prev_end = max(prev_end, el)

        if pt_decl_lines > 0 and flat_files and sum_f_lines != pt_decl_lines:
            part_line_mismatches.append(f"Part {pno}: sum(lines)={sum_f_lines:,} != {pt_decl_lines:,}")
        if pt_decl_bytes > 0 and flat_files and sum_f_bytes != pt_decl_bytes:
            part_byte_mismatches.append(f"Part {pno}: sum(bytes)={sum_f_bytes:,} != {pt_decl_bytes:,}")
        if seen_fnums and len(seen_fnums) == len(flat_files):
            expected_nums = list(range(1, len(flat_files) + 1))
            if sorted(seen_fnums) != expected_nums:
                file_invariant_errors.append(f"Part {pno}: file '#' sequence non-contiguous ({len(seen_fnums)} entries)")

    files_ok = bool(
        decl_total_files > 0
        and sum_part_files_decl == decl_total_files
        and actual_flattened_files == decl_total_files
        and not part_file_mismatches
    )
    _add_check(
        "file_count_checksum",
        "File Count Checksum",
        files_ok,
        (
            f"{actual_flattened_files:,}/{decl_total_files:,} files verified across all {len(parts)} parts"
            if files_ok
            else f"Flattened={actual_flattened_files:,}, sum(filesInPart)={sum_part_files_decl:,}, declared={decl_total_files:,}"
            + (f" ({'; '.join(part_file_mismatches[:3])})" if part_file_mismatches else "")
        ),
    )

    # 5. Bundle & per-part line-count checksum
    decl_total_lines = int(schema.get("totalLines") or 0)
    sum_part_lines = sum(int(p.get("partTotalLines") or 0) for p in parts)
    lines_ok = bool(decl_total_lines > 0 and sum_part_lines == decl_total_lines and not part_line_mismatches)
    _add_check(
        "line_count_checksum",
        "Line Count Checksum",
        lines_ok,
        (
            f"sum(partTotalLines)={sum_part_lines:,} == totalLines={decl_total_lines:,}"
            if lines_ok
            else f"sum(partTotalLines)={sum_part_lines:,} vs totalLines={decl_total_lines:,}"
            + (f" ({'; '.join(part_line_mismatches[:3])})" if part_line_mismatches else "")
        ),
    )

    # 6. Bundle & per-part byte-size checksum
    decl_total_bytes = int(schema.get("totalSizeBytes") or 0)
    sum_part_bytes = sum(int(p.get("partSizeBytes") or 0) for p in parts)
    bytes_ok = bool(decl_total_bytes > 0 and sum_part_bytes == decl_total_bytes and not part_byte_mismatches)
    _add_check(
        "byte_size_checksum",
        "Byte Size Checksum",
        bytes_ok,
        (
            f"sum(partSizeBytes)={sum_part_bytes:,} == totalSizeBytes={decl_total_bytes:,}"
            if bytes_ok
            else f"sum(partSizeBytes)={sum_part_bytes:,} vs totalSizeBytes={decl_total_bytes:,}"
            + (f" ({'; '.join(part_byte_mismatches[:3])})" if part_byte_mismatches else "")
        ),
    )

    # 7. Bundle totalChars checksum
    decl_total_chars = int(schema.get("totalChars") or 0)
    sum_part_chars = sum(int(p.get("partTotalChars") or 0) for p in parts)
    chars_ok = bool(decl_total_chars > 0 and sum_part_chars == decl_total_chars)
    _add_check(
        "char_count_checksum",
        "Character Count Checksum",
        chars_ok,
        f"sum(partTotalChars)={sum_part_chars:,} == totalChars={decl_total_chars:,}"
        if chars_ok
        else f"sum(partTotalChars)={sum_part_chars:,} vs totalChars={decl_total_chars:,}",
    )

    # 8. Per-file structural invariants (startLine/endLine/name/path)
    _add_check(
        "file_invariants",
        "Per-File Bounds & Path Consistency",
        bool(actual_flattened_files > 0 and not file_invariant_errors),
        (
            f"All {actual_flattened_files:,} files have valid monotonic bounds & matching paths"
            if actual_flattened_files > 0 and not file_invariant_errors
            else ("; ".join(file_invariant_errors[:5]) or "No files extracted")
        ),
    )

    checks_total = len(checks)
    checks_passed = sum(1 for c in checks if c["passed"])
    integrity_pct = round(100.0 * checks_passed / max(1, checks_total), 1)
    passed_all = bool(checks_passed == checks_total and checks_total > 0)

    return {
        "passed": passed_all,
        "integrity_pct": integrity_pct,
        "checks_passed": checks_passed,
        "checks_total": checks_total,
        "coverage_pct": coverage_pct,
        "total_expected_lines": eff_end,
        "captured_unique_lines": len(set(line_nums)),
        "gap_count": len(missing_ranges),
        "missing_lines_count": missing_count,
        "missing_line_ranges": missing_ranges[:40],
        "discrepancies": discrepancies,
        "warnings": warnings,
        "checks": checks,
    }


def evaluate_map_integrity_gate(
    audit_report: Optional[Dict[str, Any]],
    *,
    gap_count: int = 0,
    missing_lines_count: int = 0,
    pre_ocr_gate_passed: bool = True,
    ocr_blocked_by_gaps: bool = False,
    stop_gate_triggered: bool = False,
    parse_mode: str = "",
    verified_parts_count: int = 0,
    total_parts: int = 0,
    map_file_name: str = "_map.md",
) -> Dict[str, Any]:
    """
    Hard fail-closed G1 -> G2/G3 readiness gate for `_map.md`:
    Requires 100% image capture coverage (0 gaps, 0 missing lines), `CODESCAN_MAP_END`
    stop gate reached, clean full JSON parse across all parts, AND 100% mathematical
    self-audit pass (`audit.passed == True`, all 8/8 checks passing) before G2 or G3
    are permitted to run.
    """
    reasons: List[str] = []
    aud = audit_report if isinstance(audit_report, dict) else {}
    aud_gaps = int(aud.get("gap_count") or 0)
    aud_miss = int(aud.get("missing_lines_count") or 0)
    eff_gaps = max(int(gap_count or 0), aud_gaps)
    eff_miss = max(int(missing_lines_count or 0), aud_miss)
    cov_pct = float(aud.get("coverage_pct") if aud.get("coverage_pct") is not None else (100.0 if eff_gaps == 0 else 0.0))

    if ocr_blocked_by_gaps or not pre_ocr_gate_passed or eff_gaps > 0 or eff_miss > 0:
        reasons.append(
            f"Incomplete _map.md capture ({eff_gaps} gap(s), {eff_miss:,} missing line(s), {cov_pct:.1f}% coverage — 100% required)"
        )
    elif aud and cov_pct < 100.0:
        reasons.append(f"Incomplete _map.md line coverage ({cov_pct:.1f}% < 100.0%)")

    if not stop_gate_triggered:
        reasons.append("CODESCAN_MAP_END stop gate not reached")

    norm_pm = str(parse_mode or "").strip().lower()
    if norm_pm in ("none", "partial_parts_recovery", "partial_capture_error", "blocked_by_gaps"):
        reasons.append(f"Incomplete _map.md JSON parse mode ('{norm_pm}')")

    if int(verified_parts_count or 0) <= 0 or (int(total_parts or 0) > 0 and int(verified_parts_count or 0) < int(total_parts or 0)):
        reasons.append(f"Only {int(verified_parts_count or 0)}/{int(total_parts or 0)} part(s) verified from _map.md")

    checks = aud.get("checks") if isinstance(aud.get("checks"), list) else []
    if checks and not bool(aud.get("passed")):
        cp = int(aud.get("checks_passed") or 0)
        ct = int(aud.get("checks_total") or len(checks))
        pct = float(aud.get("integrity_pct") or 0.0)
        discs = [str(d) for d in (aud.get("discrepancies") or []) if d]
        disc_tail = f" ({'; '.join(discs[:3])})" if discs else ""
        reasons.append(f"Audit {pct:.1f}% ({cp}/{ct} checks passed — 100% required){disc_tail}")

    passed = len(reasons) == 0
    summary = (
        f"_map.md '{map_file_name}' passed 100% integrity gate (0 gaps, {int(aud.get('checks_passed') or 0)}/{int(aud.get('checks_total') or 0)} audit checks)"
        if passed
        else (
            f"G1 _map.md 100% integrity gate FAILED for '{map_file_name}' — blocking G2/G3: "
            + " | ".join(reasons)
        )
    )
    return {
        "passed": passed,
        "reasons": reasons,
        "reason": summary,
        "map_file_name": map_file_name,
        "gap_count": eff_gaps,
        "missing_lines_count": eff_miss,
        "coverage_pct": cov_pct,
        "stop_gate_triggered": bool(stop_gate_triggered),
        "audit_passed": bool(aud.get("passed")) if checks else passed,
        "checks_passed": int(aud.get("checks_passed") or 0),
        "checks_total": int(aud.get("checks_total") or len(checks)),
        "integrity_pct": float(aud.get("integrity_pct") or (100.0 if passed else 0.0)),
    }


def reocr_bundle_map_from_captured_frames(
    bundle_id: str,
    bundle_name: str = "",
    map_file_name: str = "",
    *,
    hydrate_sqlite: bool = True,
    targeted_only: bool = False,
) -> Dict[str, Any]:
    """
    Re-runs the tuned precision `_map.md` OCR engine across all captured `p0_map_*.png`
    screenshots on disk for `bundle_id` (or ONLY suspect + neighbor frames when `targeted_only=True`
    and an existing 100%-continuous snapshot already exists), deduplicates overlapping frames,
    stitches Row-0 `leading_wrap_continuation`s and all unique line numbers `1..N`, cross-validates,
    rebuilds `map.json`, runs the 8-check mathematical self-audit, persists `<bundle_id>_map.json`,
    invalidates summaries cache, hydrates SQLite part projects, syncs the dynamic session DB, and
    updates `state.multipart_bundle_state["bundle_map_summary"]` when matching.
    """
    import db
    from services.bundle_map_parser import (
        build_recreated_map_json,
        discover_map_frames_on_disk,
        get_bundle_maps_dir,
        invalidate_bundle_map_summaries_cache,
        parse_bundle_map_markdown,
    )

    t0 = time.perf_counter()
    bid = str(bundle_id or "").strip()
    proj_rows = db.get_bundle_projects(bid) if bid else []
    if not bundle_name and proj_rows:
        bundle_name = str(proj_rows[0].get("bundle_name") or proj_rows[0].get("name") or bid)
    if not map_file_name and bundle_name:
        clean_bn = re.sub(r"\.md$", "", bundle_name, flags=re.IGNORECASE).strip()
        map_file_name = clean_bn if clean_bn.lower().endswith("_map") else f"{clean_bn}_map.md"
        if not map_file_name.lower().endswith(".md"):
            map_file_name += ".md"

    disk_frames = discover_map_frames_on_disk(
        bundle_id=bid,
        bundle_name=bundle_name,
        map_file_name=map_file_name,
    )
    if not disk_frames:
        return {
            "status": "no_frames",
            "found": False,
            "bundle_id": bid,
            "message": f"No captured p0_map_*.png frames found on disk for {bundle_name or bid}",
        }

    # Sort frames chronologically oldest -> newest so newer runs naturally win on overlapping lines
    def _mtime_of(f: Dict[str, Any]) -> float:
        try:
            fp = Path(str(f.get("file_path") or ""))
            return fp.stat().st_mtime if fp.exists() else 0.0
        except Exception:
            return 0.0

    ordered_for_scan = sorted(disk_frames, key=lambda f: (_mtime_of(f), int(f.get("page_index") or 0)))

    map_lines_by_num: Dict[int, str] = {}
    map_line_conf: Dict[int, float] = {}
    map_line_score: Dict[int, float] = {}
    map_line_frame: Dict[int, str] = {}
    map_line_page: Dict[int, int] = {}
    map_line_mtime: Dict[int, float] = {}
    map_line_clipped: Dict[int, bool] = {}
    leading_wraps_by_target: Dict[int, Tuple[str, float]] = {}
    scanned_frames_by_id: Dict[str, Dict[str, Any]] = {}
    frame_vp_hash_by_id: Dict[str, str] = {}
    frame_mtime_by_id: Dict[str, float] = {}
    ext_by_vp_hash: Dict[str, Dict[str, Any]] = {}
    deduplicated_frames = 0
    map_start_line = 0
    map_end_line = 0
    saw_map_end = False
    used_targeted_mode = False

    # Fast targeted mode: when requested (or automatically on large >200-frame bundles whose
    # existing snapshot already has 100% continuous `ocr_map_lines` with <=60 suspect lines),
    # seed from snapshot and re-OCR ONLY suspect frames + their immediate neighbor frames!
    existing_snap_path = get_bundle_maps_dir() / f"{bid}_map.json"
    frames_to_scan = ordered_for_scan
    if existing_snap_path.exists() and (targeted_only or len(ordered_for_scan) > 200):
        try:
            prev_snap = json.loads(existing_snap_path.read_text(encoding="utf-8"))
            prev_lines = [
                r for r in (prev_snap.get("ocr_map_lines") or [])
                if isinstance(r, dict) and int(r.get("line_number") or 0) > 0
            ]
            prev_eof = max(
                int(prev_snap.get("map_eof_total_lines") or 0),
                int(prev_snap.get("map_end_line") or 0),
                max((int(r["line_number"]) for r in prev_lines), default=0),
            )
            prev_gaps = (
                compute_missing_line_ranges([int(r["line_number"]) for r in prev_lines], start_line=1, end_line=prev_eof)
                if (prev_lines and prev_eof > 0)
                else [[1, 1]]
            )
            if prev_lines and prev_eof > 0 and len(prev_gaps) == 0:
                suspect_lns: set[int] = set()
                re_bare_p = re.compile(r'^\s*"path"\s*:\s*,?\s*$')
                re_csi_t = re.compile(r'^\s*"code_scan_index"\s*:\s*\{')
                in_csi_t = False
                for r in sorted(prev_lines, key=lambda x: int(x["line_number"])):
                    ln_p = int(r["line_number"])
                    txt_p = str(r.get("text") or "")
                    s_p = txt_p.strip()
                    if not s_p:
                        continue
                    if re_csi_t.match(txt_p):
                        in_csi_t = True
                    elif s_p in ("}", "},") and in_csi_t:
                        in_csi_t = False
                    if (
                        (not _RE_VALID_MAP_SCHEMA_LINE.match(s_p) and not s_p.startswith(("# ", "> ")))
                        or re_bare_p.match(txt_p)
                        or (not in_csi_t and "dxnamic" in s_p.lower())
                        or (s_p.startswith('"') and s_p.count('"') % 2 == 1)
                    ):
                        suspect_lns.add(ln_p)
                if targeted_only or len(suspect_lns) <= 60:
                    used_targeted_mode = True
                    map_start_line = int(prev_snap.get("map_start_line") or 0)
                    map_end_line = int(prev_snap.get("map_end_line") or prev_eof)
                    saw_map_end = bool(prev_snap.get("stop_gate_triggered"))
                    for r in prev_lines:
                        ln_p = int(r["line_number"])
                        txt_p = str(r.get("text") or "")
                        conf_p = float(r.get("confidence", 0.95) or 0.95)
                        fid_p = str(r.get("frame_id") or "")
                        pg_p = int(r.get("page_index") or 0)
                        map_lines_by_num[ln_p] = txt_p
                        map_line_conf[ln_p] = conf_p
                        map_line_score[ln_p] = score_map_ocr_row(txt_p, conf_p, is_bottom_clipped=(ln_p in suspect_lns))
                        map_line_frame[ln_p] = fid_p
                        map_line_page[ln_p] = pg_p
                        map_line_mtime[ln_p] = 0.0
                        map_line_clipped[ln_p] = bool(ln_p in suspect_lns)

                    # Seed frame metadata from snapshot + map disk frames by frame_id and page_index
                    prev_frames_by_fid = {
                        str(mf.get("frame_id") or ""): dict(mf)
                        for mf in (prev_snap.get("map_frames") or [])
                        if isinstance(mf, dict) and mf.get("frame_id")
                    }
                    disk_by_fid = {str(df.get("frame_id") or Path(str(df.get("file_path") or "")).stem): df for df in ordered_for_scan}
                    disk_by_pg = {int(df.get("page_index") or 0): df for df in ordered_for_scan if int(df.get("page_index") or 0) > 0}
                    for fid_d, df_d in disk_by_fid.items():
                        pf_m = prev_frames_by_fid.get(fid_d)
                        if pf_m is not None:
                            scanned_frames_by_id[fid_d] = {**df_d, **pf_m, "file_path": df_d.get("file_path") or pf_m.get("file_path")}
                        else:
                            scanned_frames_by_id[fid_d] = dict(df_d)
                        frame_mtime_by_id[fid_d] = _mtime_of(df_d)

                    target_fids: set[str] = set()
                    for s_ln in suspect_lns:
                        s_fid = map_line_frame.get(s_ln, "")
                        if s_fid and s_fid in disk_by_fid:
                            target_fids.add(s_fid)
                        # Include any snapshot frame whose [top_line..bottom_line] covers s_ln or s_ln+1
                        for fid_k, mf_k in scanned_frames_by_id.items():
                            tl_k = int(mf_k.get("top_line") or 0)
                            bl_k = int(mf_k.get("bottom_line") or 0)
                            if tl_k > 0 and bl_k >= tl_k and (tl_k - 1) <= s_ln <= (bl_k + 1):
                                target_fids.add(fid_k)
                    # Add immediate neighbor page indices (±2) to catch Row-0 leading_wrap_continuation frames!
                    expanded_fids = set(target_fids)
                    for tfid in list(target_fids):
                        t_pg = int((disk_by_fid.get(tfid) or {}).get("page_index") or 0)
                        if t_pg > 0:
                            for off in (-2, -1, 1, 2):
                                nb = disk_by_pg.get(t_pg + off)
                                if nb:
                                    expanded_fids.add(str(nb.get("frame_id") or Path(str(nb.get("file_path") or "")).stem))
                    frames_to_scan = [
                        df for df in ordered_for_scan
                        if str(df.get("frame_id") or Path(str(df.get("file_path") or "")).stem) in expanded_fids
                    ]
        except Exception as tgt_err:
            logger.debug(f"[map_ocr_engine] Targeted re-OCR fallback to full scan for {bid}: {tgt_err}")
            used_targeted_mode = False
            frames_to_scan = ordered_for_scan
            map_lines_by_num.clear()
            map_line_conf.clear()
            map_line_score.clear()
            map_line_frame.clear()
            map_line_page.clear()
            map_line_mtime.clear()
            map_line_clipped.clear()
            scanned_frames_by_id.clear()
            frame_mtime_by_id.clear()

    # Phase A: Fast viewport-hash deduplication (<3ms per PNG) so identical screenshots skip ONNX inference
    pending_frames: List[Tuple[Dict[str, Any], Path, str, int, float, str]] = []
    unique_jobs: Dict[str, Tuple[Path, str, int]] = {}
    for f_info in frames_to_scan:
        fp = Path(str(f_info.get("file_path") or ""))
        if not fp.exists():
            continue
        fid = str(f_info.get("frame_id") or fp.stem)
        pg_idx = int(f_info.get("page_index") or 0)
        mt = _mtime_of(f_info)
        vp_hash = compute_map_viewport_hash(fp)
        frame_vp_hash_by_id[fid] = vp_hash
        frame_mtime_by_id[fid] = mt
        pending_frames.append((f_info, fp, fid, pg_idx, mt, vp_hash))
        job_key = vp_hash or f"__fid_{fid}"
        if job_key not in unique_jobs:
            unique_jobs[job_key] = (fp, fid, pg_idx)
        else:
            deduplicated_frames += 1

    # Phase B: Execute OCR over unique viewports (bounded 4-worker parallel pool for large bundles)
    def _run_one_job(item: Tuple[str, Tuple[Path, str, int]]) -> Tuple[str, Dict[str, Any]]:
        jkey, (jfp, jfid, jpg) = item
        res_ext = scan_map_frame_fast(
            jfp,
            fallback_top_line=1 if jpg == 1 else 0,
            fallback_file_name=map_file_name,
            frame_id=jfid,
            page_index=jpg,
        )
        return jkey, res_ext

    if len(unique_jobs) > 4:
        import os as _os
        from concurrent.futures import ThreadPoolExecutor
        workers = min(4, max(1, (_os.cpu_count() or 4) // 2))
        with ThreadPoolExecutor(max_workers=workers, thread_name_prefix="map_reocr") as pool:
            for jkey, res_ext in pool.map(_run_one_job, list(unique_jobs.items())):
                ext_by_vp_hash[jkey] = res_ext
    else:
        for item in unique_jobs.items():
            jkey, res_ext = _run_one_job(item)
            ext_by_vp_hash[jkey] = res_ext

    for f_info, fp, fid, pg_idx, mt, vp_hash in pending_frames:
        ext = ext_by_vp_hash.get(vp_hash or f"__fid_{fid}") or {}
        rows = [r for r in (ext.get("logical_rows") or []) if isinstance(r, dict) and int(r.get("line_number") or 0) > 0]
        if ext.get("has_codescan_map_start") and map_start_line == 0:
            map_start_line = int(ext.get("codescan_map_start_line") or 0)
        if ext.get("has_codescan_map_end"):
            saw_map_end = True
            map_end_line = max(map_end_line, int(ext.get("codescan_map_end_line") or 0))

        lw_item = ext.get("leading_wrap_continuation")
        if isinstance(lw_item, dict):
            lw_tln = int(lw_item.get("target_line") or 0)
            lw_txt = str(lw_item.get("text") or "").strip()
            lw_cnf = float(lw_item.get("confidence", 0.9) or 0.9)
            if lw_tln > 0 and lw_txt:
                prev_lw = leading_wraps_by_target.get(lw_tln)
                if prev_lw is None or (len(lw_txt), lw_cnf) > (len(prev_lw[0]), prev_lw[1]):
                    leading_wraps_by_target[lw_tln] = (lw_txt, lw_cnf)

        for r in rows:
            ln = int(r["line_number"])
            txt = str(r.get("text") or "")
            conf = float(r.get("confidence", 0.95) or 0.95)
            is_clip = bool(r.get("is_bottom_clipped", False))
            row_score = score_map_ocr_row(txt, conf, is_bottom_clipped=is_clip)
            prev_txt = map_lines_by_num.get(ln)
            prev_score = map_line_score.get(ln, -99.0)
            prev_mt = map_line_mtime.get(ln, -1.0)
            # Prefer unclipped + schema-valid lines over clipped/malformed lines, then newer runs, then higher score
            should_take = (
                prev_txt is None
                or (txt.strip() and not prev_txt.strip())
                or (used_targeted_mode and row_score > prev_score)
                or (not used_targeted_mode and mt > prev_mt + 60.0 and not is_clip and txt.strip() and conf >= 0.80)
                or (not used_targeted_mode and abs(mt - prev_mt) <= 60.0 and row_score >= prev_score)
            )
            if should_take:
                map_lines_by_num[ln] = txt
                map_line_conf[ln] = conf
                map_line_score[ln] = row_score
                map_line_frame[ln] = fid
                map_line_page[ln] = pg_idx
                map_line_mtime[ln] = mt
                map_line_clipped[ln] = is_clip

        scanned_frames_by_id[fid] = {
            **f_info,
            "top_line": int(ext.get("top_line") or 0),
            "bottom_line": int(ext.get("bottom_line") or 0),
            "safe_bottom_line": int(ext.get("safe_bottom_line") or ext.get("bottom_line") or 0),
            "lines_count": len(rows),
            "has_codescan_map_start": bool(ext.get("has_codescan_map_start")),
            "has_codescan_map_end": bool(ext.get("has_codescan_map_end")),
            "scan_mode": str(ext.get("scan_mode") or "map_fast_batched"),
        }

    # Stitch any Row-0 orphan wrapped continuations onto bare / Offline-clipped target lines BEFORE cross-validation
    apply_leading_wrap_continuations(
        map_lines_by_num,
        leading_wraps_by_target,
        map_line_conf=map_line_conf,
        map_line_clipped=map_line_clipped,
    )

    # Structural pre-parse path cross-validation (`code_scan_index.path` vs `<projectName>/<dir.path>/<file.name>`)
    map_lines_by_num = cross_validate_map_lines_before_parse(map_lines_by_num)

    # Parse stitched OCR lines into canonical map.json
    parsed = parse_bundle_map_markdown(
        map_lines_by_num,
        map_file_name=map_file_name,
    )
    parsed_schema = parsed.get("schema")
    if isinstance(parsed_schema, dict) and parsed_schema.get("parts"):
        recreated_json = parsed_schema
    else:
        recreated_json = build_recreated_map_json(
            project_name=str(parsed.get("project_name") or bundle_name or bid),
            parts=list(parsed.get("parts") or []),
            generated_by=str(parsed.get("generated_by") or "Analyzer"),
            generated_at=str(parsed.get("generated_at") or ""),
        )
        # Preserve real OCR'd top-level header fields even if legacy gapped captures broke `"parts"` JSON
        partial_hdr = parsed.get("partial_header") if isinstance(parsed.get("partial_header"), dict) else {}
        if partial_hdr:
            for k in (
                "schemaVersion",
                "projectName",
                "generatedBy",
                "generatedAt",
                "totalParts",
                "totalProjectFiles",
                "totalSize",
                "totalSizeBytes",
                "totalPartFileBytes",
                "totalLines",
                "totalChars",
            ):
                if partial_hdr.get(k) not in (None, "", 0):
                    recreated_json[k] = partial_hdr[k]

    # Cross-reconcile italic header lines & root prefix casing with verified JSON fields
    reconciled_lines = reconcile_stitched_map_lines_with_schema(map_lines_by_num, recreated_json)

    # Deduplicate overlapping/repeated captures so the UI filmstrip only contains ONE canonical frame
    # per unique `(top_line, bottom_line)` (or viewport hash), keeping the newest/richest capture!
    canonical_by_key: Dict[Tuple[Any, ...], Dict[str, Any]] = {}
    for fid, f_meta in scanned_frames_by_id.items():
        tl = int(f_meta.get("top_line") or 0)
        bl = int(f_meta.get("bottom_line") or 0)
        vh = frame_vp_hash_by_id.get(fid, "")
        key: Tuple[Any, ...] = ("range", tl, bl) if (tl > 0 and bl >= tl) else ("hash", vh or fid)
        prev = canonical_by_key.get(key)
        if prev is None:
            canonical_by_key[key] = dict(f_meta)
        else:
            prev_fid = str(prev.get("frame_id") or "")
            # Prefer more extracted lines, then newer mtime
            cur_score = (int(f_meta.get("lines_count") or 0), frame_mtime_by_id.get(fid, 0.0))
            prev_score = (int(prev.get("lines_count") or 0), frame_mtime_by_id.get(prev_fid, 0.0))
            if cur_score > prev_score:
                canonical_by_key[key] = dict(f_meta)

    ordered_frames = sorted(
        canonical_by_key.values(),
        key=lambda f: (int(f.get("top_line") or 999999), int(f.get("page_index") or 0)),
    )
    duplicates_removed = max(0, len(scanned_frames_by_id) - len(ordered_frames))

    # Re-index display page order cleanly `1..K` by ascending `top_line` and map each line's badge cleanly
    fid_to_canon_pg: Dict[str, int] = {}
    for disp_idx, f_item in enumerate(ordered_frames, start=1):
        f_item["page_index"] = disp_idx
        fid_to_canon_pg[str(f_item.get("frame_id") or "")] = disp_idx

    def _canon_page_for_line(ln: int) -> Tuple[str, int]:
        orig_fid = map_line_frame.get(ln, "")
        if orig_fid in fid_to_canon_pg:
            return orig_fid, fid_to_canon_pg[orig_fid]
        for f_item in ordered_frames:
            tl = int(f_item.get("top_line") or 0)
            bl = int(f_item.get("bottom_line") or 0)
            if tl > 0 and bl >= tl and tl <= ln <= bl:
                return str(f_item.get("frame_id") or ""), int(f_item["page_index"])
        return orig_fid, int(map_line_page.get(ln, 0) or 0)

    ocr_map_lines = []
    for ln in sorted(reconciled_lines.keys()):
        c_fid, c_pg = _canon_page_for_line(ln)
        ocr_map_lines.append({
            "line_number": ln,
            "text": reconciled_lines[ln],
            "confidence": round(float(map_line_conf.get(ln, 0.95) or 0.95), 3),
            "frame_id": c_fid,
            "page_index": c_pg,
        })
    stitched_markdown = "\n".join(reconciled_lines[ln] for ln in sorted(reconciled_lines.keys()))

    audit = validate_bundle_map_integrity(
        recreated_json,
        ocr_map_lines=ocr_map_lines,
        map_frames=ordered_frames,
        map_start_line=map_start_line or int(parsed.get("map_start_line") or 0),
        map_end_line=map_end_line or int(parsed.get("map_end_line") or 0),
        stop_gate_triggered=bool(saw_map_end or parsed.get("has_map_end")),
    )

    # Prefer authoritative `_map.md` projectName / fileName over OCR-glitched folder names (e.g. `Mocklnsurance` -> `MockInsurance`)
    from alignment_engine import normalize_bundle_identifier_ocr
    auth_proj_name = str(recreated_json.get("projectName") or "").strip()
    if auth_proj_name and bundle_name:
        bn_norm = normalize_bundle_identifier_ocr(bundle_name)
        if re.sub(r"[lI1]", "i", bn_norm.lower()).startswith(re.sub(r"[lI1]", "i", auth_proj_name.lower())):
            suffix_part = bn_norm[len(auth_proj_name):]
            bundle_name = auth_proj_name + suffix_part if suffix_part else auth_proj_name
    elif auth_proj_name and not bundle_name:
        bundle_name = auth_proj_name

    # Persist updated snapshot to `<bundle_maps>/<bundle_id>_map.json`
    try:
        maps_dir = get_bundle_maps_dir()
        maps_dir.mkdir(parents=True, exist_ok=True)
        snap_path = maps_dir / f"{bid}_map.json"
        snap_payload = {
            "bundle_id": bid,
            "bundle_name": bundle_name or auth_proj_name or bid,
            "map_file_name": map_file_name,
            "map_files": [map_file_name],
            "captured_at": datetime.now().isoformat(),
            "parse_mode": str(parsed.get("parse_mode") or "reocr_rebuilt"),
            "ocr_lines_source": "captured_ocr",
            "map_size_bytes": len(stitched_markdown.encode("utf-8")),
            "map_frames_captured": len(ordered_frames),
            "frames_deduplicated": True,
            "duplicates_removed": duplicates_removed,
            "gap_count": int(audit.get("gap_count") or 0),
            "capture_gap_count": int(audit.get("gap_count") or 0),
            "missing_lines_count": int(audit.get("missing_lines_count") or 0),
            "gap_ranges": list(audit.get("missing_line_ranges") or []),
            "pre_ocr_gate_passed": bool(int(audit.get("gap_count") or 0) == 0),
            "map_eof_total_lines": max(map_end_line, max(reconciled_lines.keys(), default=0)),
            "map_start_line": map_start_line or int(parsed.get("map_start_line") or 0),
            "map_end_line": map_end_line or int(parsed.get("map_end_line") or 0),
            "stop_gate_triggered": bool(saw_map_end or parsed.get("has_map_end")),
            "stop_gate_reason": "codescan_map_end_reached" if (saw_map_end or parsed.get("has_map_end")) else "partial_captures",
            "total_parts": int(recreated_json.get("totalParts") or len(parsed.get("parts") or [])),
            "total_project_files": int(recreated_json.get("totalProjectFiles") or parsed.get("total_project_files") or 0),
            "total_size_bytes": int(recreated_json.get("totalSizeBytes") or parsed.get("total_size_bytes") or 0),
            "total_lines": int(recreated_json.get("totalLines") or parsed.get("total_lines") or 0),
            "total_chars": int(recreated_json.get("totalChars") or parsed.get("total_chars") or 0),
            "parts": list(parsed.get("parts") or []),
            "raw_schema": recreated_json,
            "map_frames": ordered_frames,
            "ocr_map_lines": ocr_map_lines,
            "stitched_markdown": stitched_markdown,
            "audit": audit,
        }
        snap_path.write_text(json.dumps(snap_payload, indent=2), encoding="utf-8")
        try:
            from services.bundle_map_parser import invalidate_bundle_map_summaries_cache
            invalidate_bundle_map_summaries_cache()
        except Exception:
            pass
    except Exception as e:
        logger.warning(f"[map_ocr_engine] Failed saving rebuilt snapshot for {bid}: {e}")

    # Hydrate ALL parsed parts (1..N) in SQLite, creating any missing part rows & persisting codescan_index + directory_structure
    hydrated_parts_count = 0
    created_parts_count = 0
    if hydrate_sqlite and parsed.get("parts"):
        hyd_res = hydrate_bundle_parts_in_sqlite(
            bundle_id=bid,
            bundle_name=bundle_name or str(recreated_json.get("projectName") or bid),
            parsed_parts=list(parsed.get("parts") or []),
            recreated_json=recreated_json,
        )
        hydrated_parts_count = int(hyd_res.get("hydrated_parts_count") or 0)
        created_parts_count = int(hyd_res.get("created_parts_count") or 0)

    # Best-effort sync into dynamic session DB (`bundle_maps`, `map_parts`, `map_files`)
    try:
        if isinstance(recreated_json, dict) and recreated_json.get("parts"):
            from services.session_db_manager import session_db_manager
            part_pid_map: Dict[int, str] = {}
            for prow in (db.get_bundle_projects(bid) or []):
                pno_r = int(prow.get("part_number") or 0)
                pid_r = str(prow.get("id") or "").strip()
                if pno_r > 0 and pid_r:
                    part_pid_map[pno_r] = pid_r
            session_db_manager.upsert_bundle_map_schema(
                bid,
                recreated_json,
                map_file_name=map_file_name,
                part_project_ids=part_pid_map or None,
            )
    except Exception as sdb_err:
        logger.debug(f"[map_ocr_engine] Session DB upsert note for {bid}: {sdb_err}")

    # Best-effort sync live `state.multipart_bundle_state["bundle_map_summary"]` if it tracks this bundle
    try:
        from services import state
        mp_state = getattr(state, "multipart_bundle_state", None)
        if isinstance(mp_state, dict):
            cur_bms = mp_state.get("bundle_map_summary")
            cur_bid = str(mp_state.get("bundle_id") or (cur_bms.get("bundle_id") if isinstance(cur_bms, dict) else "") or "").strip()
            cur_mfn = str(mp_state.get("map_file_name") or (cur_bms.get("map_file_name") if isinstance(cur_bms, dict) else "") or "").strip()
            same_bundle = bool(cur_bid and cur_bid.lower() == bid.lower())
            if not same_bundle and hasattr(state, "_identifiers_match_same_bundle"):
                same_bundle = bool(
                    (cur_bid and state._identifiers_match_same_bundle(cur_bid, bid))
                    or (cur_mfn and map_file_name and state._identifiers_match_same_bundle(cur_mfn, map_file_name))
                )
            if same_bundle:
                eff_parts = list(parsed.get("parts") or [])
                eff_tot_parts = int(recreated_json.get("totalParts") or len(eff_parts) or 0)
                eff_gate = evaluate_map_integrity_gate(
                    audit,
                    gap_count=int(audit.get("gap_count") or 0),
                    missing_lines_count=int(audit.get("missing_lines_count") or 0),
                    pre_ocr_gate_passed=bool(int(audit.get("gap_count") or 0) == 0),
                    ocr_blocked_by_gaps=False,
                    stop_gate_triggered=bool(saw_map_end or parsed.get("has_map_end")),
                    parse_mode=str(parsed.get("parse_mode") or ""),
                    verified_parts_count=len(eff_parts),
                    total_parts=eff_tot_parts,
                    map_file_name=map_file_name,
                )
                updated_bms = dict(cur_bms) if isinstance(cur_bms, dict) else {}
                md_bytes = len(stitched_markdown.encode("utf-8"))
                updated_bms.update({
                    "bundle_id": bid,
                    "bundle_name": bundle_name or auth_proj_name or bid,
                    "map_file_name": map_file_name,
                    "map_snapshot_file": f"{bid}_map.json",
                    "map_size_bytes": md_bytes,
                    "map_size_kb": round(md_bytes / 1024.0, 1) if md_bytes > 0 else 0.0,
                    "map_frames_captured": len(ordered_frames),
                    "stitched_lines_count": len(ocr_map_lines),
                    "map_start_line": map_start_line or int(parsed.get("map_start_line") or 0),
                    "map_end_line": map_end_line or int(parsed.get("map_end_line") or 0),
                    "map_eof_total_lines": max(map_end_line, max(reconciled_lines.keys(), default=0)),
                    "gap_count": int(audit.get("gap_count") or 0),
                    "capture_gap_count": int(audit.get("gap_count") or 0),
                    "missing_lines_count": int(audit.get("missing_lines_count") or 0),
                    "gap_ranges": list(audit.get("missing_line_ranges") or []),
                    "pre_ocr_gate_passed": bool(int(audit.get("gap_count") or 0) == 0),
                    "ocr_blocked_by_gaps": False,
                    "stop_gate_triggered": bool(saw_map_end or parsed.get("has_map_end")),
                    "parse_mode": str(parsed.get("parse_mode") or ""),
                    "total_parts": eff_tot_parts,
                    "verified_parts_count": len(eff_parts),
                    "failed_parts_count": max(0, eff_tot_parts - len(eff_parts)),
                    "total_project_files": int(recreated_json.get("totalProjectFiles") or parsed.get("total_project_files") or 0),
                    "total_bundle_size_bytes": int(recreated_json.get("totalSizeBytes") or parsed.get("total_size_bytes") or 0),
                    "total_bundle_lines": int(recreated_json.get("totalLines") or parsed.get("total_lines") or 0),
                    "total_bundle_chars": int(recreated_json.get("totalChars") or parsed.get("total_chars") or 0),
                    "audit": audit,
                    "map_integrity_passed": bool(eff_gate.get("passed")),
                    "map_integrity_gate": eff_gate,
                    "captured_at": datetime.now().isoformat(),
                })
                mp_state["bundle_map_summary"] = updated_bms
    except Exception as st_err:
        logger.debug(f"[map_ocr_engine] Live bundle_map_summary sync note for {bid}: {st_err}")

    try:
        invalidate_bundle_map_summaries_cache()
    except Exception:
        pass

    dur_ms = round((time.perf_counter() - t0) * 1000, 1)
    return {
        "status": "ok",
        "found": True,
        "bundle_id": bid,
        "bundle_name": bundle_name,
        "map_file_name": map_file_name,
        "targeted_mode": used_targeted_mode,
        "frames_reocr_count": len(frames_to_scan),
        "frames_scanned": len(ordered_frames),
        "raw_disk_frames": len(scanned_frames_by_id),
        "unique_viewports_scanned": len(frames_to_scan) - deduplicated_frames,
        "deduplicated_frames": deduplicated_frames,
        "duplicates_removed": duplicates_removed,
        "unique_lines_stitched": len(ocr_map_lines),
        "parts_parsed": len(parsed.get("parts") or []),
        "hydrated_parts_count": hydrated_parts_count,
        "created_parts_count": created_parts_count,
        "parse_mode": str(parsed.get("parse_mode") or ""),
        "duration_ms": dur_ms,
        "audit": audit,
    }


def hydrate_bundle_parts_in_sqlite(
    bundle_id: str,
    bundle_name: str,
    parsed_parts: List[Dict[str, Any]],
    recreated_json: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Ensures EVERY parsed part (`1..totalParts`) from `_map.md` has a SQLite row in `projects`
    (creating any missing parts that failed earlier partial parses) and hydrates ALL four
    SQLite metadata structures:
      1. `update_project_part_header_details` (counts, sizes, declared lines/chars, target lines)
      2. `update_project_codescan_index` (`projects.codescan_index_json` with all part files)
      3. `update_project_directory_structure` (`projects.directory_structure_json` + `p0_verification_json`)
      4. `update_project_bundle_metadata` (consistent `bundle_id`, `bundle_name`, `total_parts`, `part_file_name`)
    Preserves the user's currently active project selection.
    """
    import db

    bid = str(bundle_id or "").strip()
    parts = [p for p in (parsed_parts or []) if isinstance(p, dict) and int(p.get("part_number") or 0) > 0]
    if not bid or not parts:
        return {"hydrated_parts_count": 0, "created_parts_count": 0, "part_ids": []}

    prev_active = db.get_active_project() or {}
    prev_active_id = str(prev_active.get("id") or "").strip()
    proj_rows = db.get_bundle_projects(bid)
    existing_by_pno = {int(r.get("part_number") or 0): r for r in proj_rows}
    tpl = proj_rows[0] if proj_rows else prev_active

    # Repair authoritative bundle_name / project name when `_map.md` parsed cleanly
    from alignment_engine import normalize_bundle_identifier_ocr
    auth_schema_proj = str((recreated_json or {}).get("projectName") or "").strip()
    raw_bname = (
        str(bundle_name or "").strip()
        or str((tpl or {}).get("bundle_name") or "").strip()
        or auth_schema_proj
        or bid
    )
    eff_bname = normalize_bundle_identifier_ocr(raw_bname)
    if auth_schema_proj and re.sub(r"[lI1]", "i", eff_bname.lower()).startswith(re.sub(r"[lI1]", "i", auth_schema_proj.lower())):
        eff_bname = auth_schema_proj + eff_bname[len(auth_schema_proj):]
    eff_total_parts = max(
        int((recreated_json or {}).get("totalParts") or 0),
        len(parts),
        max(int(p.get("total_parts") or 0) for p in parts),
    )
    eff_total_proj_files = int((recreated_json or {}).get("totalProjectFiles") or 0) or sum(
        int(p.get("files_in_part") or len(p.get("codescan_index") or [])) for p in parts
    )

    hydrated_parts_count = 0
    created_parts_count = 0
    part_ids: List[str] = []

    for pt in sorted(parts, key=lambda p: int(p.get("part_number") or 0)):
        pno = int(pt.get("part_number") or 0)
        part_fn = str(pt.get("file_name") or f"{eff_bname}_part{pno}.md").strip()
        clean_proj_name = re.sub(r"\.(md|markdown)$", "", part_fn, flags=re.IGNORECASE).strip() or f"{eff_bname}_part{pno}"
        tech_stack = str(pt.get("tech_stack_folder") or (tpl or {}).get("tech_stack_folder") or "").strip()
        stack_pno = int(pt.get("stack_part_number") or pno)
        stack_tot = int(pt.get("stack_total_parts") or eff_total_parts)
        cat_folder = str((tpl or {}).get("category_folder") or "").strip()

        target_row = existing_by_pno.get(pno)
        if not target_row and pno == 1 and len(parts) == 1 and len(proj_rows) == 1:
            target_row = proj_rows[0]
        if not target_row:
            try:
                stack_tag = f" [{tech_stack}]" if tech_stack else ""
                target_row = db.create_project(
                    name=clean_proj_name,
                    description=f"Multi-Part Bundle Part {pno}/{eff_total_parts}{stack_tag} ({part_fn})",
                    target_total_lines=int(pt.get("expected_markdown_lines") or pt.get("declared_lines") or 0),
                    device_model=str((tpl or {}).get("device_model") or "pixel_8"),
                    device_name=str((tpl or {}).get("device_name") or ""),
                    device_serial=str((tpl or {}).get("device_serial") or ""),
                    target_dpi=int((tpl or {}).get("target_dpi") or 220),
                    display_width=int((tpl or {}).get("display_width") or 1920),
                    display_height=int((tpl or {}).get("display_height") or 1080),
                    display_id=int((tpl or {}).get("display_id") or 0),
                    lines_per_page=int((tpl or {}).get("lines_per_page") or 49),
                    step_size=int((tpl or {}).get("step_size") or 48),
                    scroll_padding_lines=int((tpl or {}).get("scroll_padding_lines") if (tpl or {}).get("scroll_padding_lines") is not None else 4),
                    arrow_count_init=int((tpl or {}).get("arrow_count_init") or 56),
                    arrow_count_step=int((tpl or {}).get("arrow_count_step") or 28),
                    settle_delay_ms=int((tpl or {}).get("settle_delay_ms") or 50),
                    lock_device=bool((tpl or {}).get("lock_device", False)),
                    hid_config_json=str((tpl or {}).get("hid_config_json") or "{}"),
                    bundle_id=bid,
                    bundle_name=eff_bname,
                    part_number=pno,
                    total_parts=eff_total_parts,
                    part_file_name=part_fn,
                    tech_stack_folder=tech_stack,
                    stack_part_number=stack_pno,
                    stack_total_parts=stack_tot,
                    category_folder=cat_folder,
                )
                if target_row and target_row.get("id"):
                    existing_by_pno[pno] = target_row
                    created_parts_count += 1
            except Exception as ce:
                logger.warning(f"[map_ocr_engine] Failed creating missing SQLite row for {bid} part {pno}: {ce}")
                continue

        pid = str((target_row or {}).get("id") or "").strip()
        if not pid:
            continue

        try:
            # Repair OCR-glitched project row name (e.g. `MocklnsuranceProviderAdapter_develop` -> `MockInsuranceProviderAdapter_develop`)
            existing_name = str((target_row or {}).get("name") or "").strip()
            if (
                existing_name
                and clean_proj_name
                and existing_name != clean_proj_name
                and re.sub(r"[lI1]", "i", existing_name.lower()) == re.sub(r"[lI1]", "i", clean_proj_name.lower())
            ):
                db.update_project_name(pid, clean_proj_name)
            db.update_project_bundle_metadata(
                project_id=pid,
                bundle_id=bid,
                bundle_name=eff_bname,
                part_number=pno,
                total_parts=eff_total_parts,
                part_file_name=part_fn,
                tech_stack_folder=tech_stack,
                stack_part_number=stack_pno,
                stack_total_parts=stack_tot,
                category_folder=cat_folder,
            )
            csi_entries = list(pt.get("codescan_index") or [])
            dir_struct = dict(pt.get("directory_structure") or {})
            p0_ver = dict(pt.get("p0_verification") or {})
            db.update_project_part_header_details(
                pid,
                {
                    "part_number": pno,
                    "total_parts": eff_total_parts,
                    "part_file_name": part_fn,
                    "file_name": part_fn,
                    "files_in_part": int(pt.get("files_in_part") or len(csi_entries)),
                    "total_project_files": int(pt.get("total_project_files") or eff_total_proj_files),
                    "part_size_kb": float(pt.get("part_size_kb") or 0.0),
                    "part_size_bytes": int(pt.get("part_size_bytes") or 0),
                    "declared_lines": int(pt.get("declared_lines") or 0),
                    "declared_chars": int(pt.get("declared_chars") or 0),
                    "expected_markdown_lines": int(pt.get("expected_markdown_lines") or 0),
                    "force_target_lines": bool(int((target_row or {}).get("line_count") or 0) == 0),
                    "source": "bundle_map",
                    "map_file_name": str(pt.get("map_file_name") or ""),
                },
            )
            if csi_entries:
                db.update_project_codescan_index(pid, csi_entries, merge=False)
            if dir_struct or p0_ver:
                db.update_project_directory_structure(pid, dir_struct, p0_verification=p0_ver)
            hydrated_parts_count += 1
            part_ids.append(pid)
        except Exception as he:
            logger.warning(f"[map_ocr_engine] Failed hydrating SQLite row {pid} (part {pno}): {he}")

    if prev_active_id and created_parts_count > 0:
        try:
            db.activate_project(prev_active_id)
        except Exception:
            pass

    return {
        "hydrated_parts_count": hydrated_parts_count,
        "created_parts_count": created_parts_count,
        "part_ids": part_ids,
    }
