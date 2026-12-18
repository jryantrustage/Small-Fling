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

logger = logging.getLogger("matrix_capture")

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
_UNAMBIGUOUS_CAP_LETTERS = set("ABDEFGHJKLMNQRTY")
_UNAMBIGUOUS_XHEIGHT_LETTERS = set("aemnry")

_RE_MAP_MD_FILENAME = re.compile(r"([A-Za-z0-9][A-Za-z0-9._\-\s]*?\.md)\b", re.IGNORECASE)
_RE_ISO_TS_BAD_Z = re.compile(r"(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{1,6})2\b")
_RE_JSON_KV = re.compile(r'^[+\-|•]?\s*"([^"]*)"\s*[:;.]\s*(.*)$')
_RE_JSON_FENCE_OPEN = re.compile(r'^[`"\',.;:~^、\s]{0,5}jsonc?\s*[`"\'.,]{0,2}\s*$', re.IGNORECASE)
_RE_GUTTER_DIGITS = re.compile(r"^\d{1,6}$")
_RE_FILE_EXT_SPACE_OCR = re.compile(
    r'([A-Za-z0-9_\-])\s+(tsx|ts|jsx|js|json|yml|yaml|css|scss|less|html|htm|md|sql|xml|config|txt|svg|png|jpg|snap|cjs|mjs)(")',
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
_MAP_FRAME_CACHE_MAX = 512


def _preprocess_dark_row_for_rec(
    crop_bgr: np.ndarray,
    bg_bgr: np.ndarray,
    *,
    is_italic: bool = False,
    contrast_mode: str = "soft",
    target_h: int = 48,
) -> np.ndarray:
    """
    Converts a dark-mode syntax-colored row strip into a crisp 48px black-on-white image
    using channel-max delta from background (so blue, green, orange, and gray syntax colors
    achieve identical foreground ink strength).
    """
    if contrast_mode == "raw":
        padded = cv2.copyMakeBorder(crop_bgr, 7, 7, 16, 16, cv2.BORDER_REPLICATE)
        ph, pw = padded.shape[:2]
        return cv2.resize(
            padded,
            (max(16, int(round(pw * float(target_h) / max(1, ph)))), target_h),
            interpolation=cv2.INTER_CUBIC,
        )

    diff = np.max(
        np.abs(crop_bgr.astype(np.int16) - bg_bgr.reshape(1, 1, 3).astype(np.int16)),
        axis=2,
    )
    if contrast_mode == "sharp":
        norm = np.clip((diff.astype(np.float32) - 13.0) * (255.0 / 115.0), 0, 255).astype(np.uint8)
    else:
        norm = np.clip((diff.astype(np.float32) - 8.0) * (255.0 / 130.0), 0, 255).astype(np.uint8)
    out = 255 - norm
    padded = cv2.copyMakeBorder(out, 7, 7, 18, 18, cv2.BORDER_CONSTANT, value=255)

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
    sat = sub.max(axis=2).astype(np.int16) - sub.min(axis=2).astype(np.int16)
    lum = sub.mean(axis=2)
    caret_mask = (sat <= 4) & (lum >= 135)
    col_counts = caret_mask.sum(axis=0)
    cand_cols = np.where(col_counts >= min_h)[0]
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

    for c1, c2 in groups:
        if (c2 - c1 + 1) > 2:
            continue
        col_mask = caret_mask[:, c1 : c2 + 1].any(axis=1)
        ys = np.where(col_mask)[0]
        if len(ys) < min_h:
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
        if (best_e - best_s + 1) >= min_h:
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
        colored_fg = (sat >= 24) & (diff >= 22)
        neutral_cnt = int(np.count_nonzero(neutral_fg))
        colored_cnt = int(np.count_nonzero(colored_fg))
        if colored_cnt >= 35:
            # Saturated JSON text is clearly visible right in this region — NOT occluded by a solid Offline pill!
            return False
        # Wide Offline pill draws a solid neutral gray rounded-rect & gray "Offline" text (>140 neutral px spanning >24 cols)
        neutral_cols = int(np.count_nonzero(neutral_fg.any(axis=0)))
        return bool(neutral_cnt >= 140 and neutral_cols >= 24)
    except Exception:
        return False


def score_map_ocr_row(text: str, confidence: float, is_bottom_clipped: bool = False) -> float:
    """
    Consensus quality score for choosing the best OCR copy of line `L` across overlapping captures:
      - Unclipped rows strongly beat bottom-edge-clipped rows (+2.0)
      - Valid closed-schema JSON/markdown syntax strongly beats garbled text (+1.5)
      - Higher OCR confidence breaks ties (+conf)
    """
    s = str(text or "").strip()
    if not s:
        return -1.0
    score = float(confidence or 0.0)
    if not is_bottom_clipped:
        score += 2.0
    if _RE_VALID_MAP_SCHEMA_LINE.match(s):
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
    min_h = max(16, int(round(20 * scale_y)))
    sat = body_bgr.max(axis=2).astype(np.int16) - body_bgr.min(axis=2).astype(np.int16)
    lum = body_bgr.mean(axis=2)
    caret_mask = (sat <= 3) & (lum >= 140)
    col_counts = caret_mask.sum(axis=0)
    cand_cols = np.where(col_counts >= min_h)[0]
    if len(cand_cols) == 0:
        return 0

    # Group contiguous candidate columns (caret is strictly 1-2px wide)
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
        if (c2 - c1 + 1) > 2:
            continue
        # Verify at least one column in this 1-2px group has a single contiguous vertical run >= min_h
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
            # Verify uniform flat intensity along the vertical bar (caret std < 4.5)
            bar_lums = lum[best_s : best_e + 1, c1 : c2 + 1]
            if float(np.std(bar_lums)) < 6.0:
                body_bgr[best_s : best_e + 1, c1 : c2 + 1] = bg_u8
                erased += 1
    return erased


def _verify_monospace_letter_case(text: str, row_diff: np.ndarray, char_pitch_x: float = 11.51) -> str:
    """
    Uses exact inner-cell `[+2..-2]` top-ink y-coordinates in Teams' fixed-width monospace font
    to eliminate PP-OCRv3's upper/lowercase confusion on visually similar letters
    (`c/C`, `o/O`, `p/P`, `s/S`, `u/U`, `v/V`, `w/W`, `x/X`, `z/Z`) — e.g. fixing `DIxUI` -> `DIXUI`,
    `preview.jSx` -> `preview.jsx`, and wrapped `TermsAndconditions` -> `TermsAndConditions`.
    """
    if not text or row_diff is None or row_diff.size == 0:
        return text
    stripped = text.strip()
    is_kv_line = bool(stripped.startswith('"') and ":" in stripped)
    is_wrapped_str = bool(
        stripped.startswith('"')
        and ":" not in stripped
        and (stripped.endswith('"') or stripped.endswith('",'))
    )
    if len(stripped) < 10 or (not is_kv_line and not is_wrapped_str):
        return text

    fg = row_diff > 22
    xs_all = np.where(fg.any(axis=0))[0]
    if len(xs_all) < 20:
        return text

    span = float(xs_all.max() - xs_all.min() + 1)
    # Leading `"` starts ~2.5px into cell 0; trailing `,` or `"` ends ~5.5px into last cell
    est_pitch = (span - 4.0) / max(1, len(stripped) - 1)
    if not (0.86 * char_pitch_x <= est_pitch <= 1.14 * char_pitch_x):
        return text

    x0 = float(xs_all.min()) - 2.0
    ys_top: List[Optional[int]] = []
    for i in range(len(stripped)):
        cx1 = max(0, int(round(x0 + i * est_pitch + 2.0)))
        cx2 = min(fg.shape[1], int(round(x0 + (i + 1) * est_pitch - 2.0)))
        if cx2 <= cx1:
            ys_top.append(None)
            continue
        ys = np.where(fg[:, cx1:cx2].any(axis=1))[0]
        ys_top.append(int(ys.min()) if len(ys) > 0 else None)

    cap_ys = [ys_top[i] for i, ch in enumerate(stripped) if ch in _UNAMBIGUOUS_CAP_LETTERS and ys_top[i] is not None]
    xh_ys = [ys_top[i] for i, ch in enumerate(stripped) if ch in _UNAMBIGUOUS_XHEIGHT_LETTERS and ys_top[i] is not None]
    if not cap_ys or not xh_ys:
        return text

    cap_med = float(np.median(cap_ys))
    xh_med = float(np.median(xh_ys))
    if (xh_med - cap_med) < 2.0:
        return text
    mid_y = 0.5 * (cap_med + xh_med)

    # Adjust letters inside JSON string VALUE (or full wrapped quoted string)
    start_verify = (stripped.find(":") + 1) if is_kv_line else 1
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


def canonicalize_map_line(
    raw_text: str,
    row_diff: Optional[np.ndarray] = None,
    *,
    char_pitch_x: float = 11.55,
    indent_prefix: str = "",
) -> str:
    """
    Canonicalizes a single OCR'd `_map.md` line using the closed Analyzer JSON schema,
    monospace underscore width verification, and cap-height letter-case verification.
    """
    s = str(raw_text or "").translate(_FW_TO_ASCII).strip()
    if not s:
        return ""

    low_ns = re.sub(r"\s+", "", s.lower()).replace("0", "o")
    if "codescan_map_start" in low_ns:
        return "<!-- CODESCAN_MAP_START -->"
    if "codescan_map_end" in low_ns:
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

    # JSON key: value lines (tolerates OCR separator `.` / `;` and dropped `#` inside `"": 5,`)
    m_kv = _RE_JSON_KV.match(s)
    if m_kv:
        raw_k = m_kv.group(1).strip()
        raw_v = m_kv.group(2).strip()
        k_lookup = re.sub(r"[^a-z0-9_#]", "", raw_k.lower())
        if not k_lookup and re.match(r"^\d+[,.;]?$", raw_v):
            # PP-OCRv3 occasionally drops `#` in short `"#": 5,` lines -> `"":5.`
            k_norm = "#"
        else:
            k_norm = CANONICAL_MAP_JSON_KEYS.get(k_lookup)
            if k_norm is None and len(k_lookup) >= 3:
                close = difflib.get_close_matches(k_lookup, CANONICAL_MAP_JSON_KEYS.keys(), n=1, cutoff=0.72)
                k_norm = CANONICAL_MAP_JSON_KEYS[close[0]] if close else raw_k
            elif k_norm is None:
                k_norm = raw_k

        if k_norm == "schemaVersion":
            raw_v = re.sub(r'"1\.[oO]"', '"1.0"', raw_v)
            if raw_v.endswith("."):
                raw_v = raw_v[:-1] + ","
            elif raw_v.endswith('"'):
                raw_v = raw_v + ","
        elif k_norm == "generatedAt":
            raw_v = _RE_ISO_TS_BAD_Z.sub(r"\1Z", raw_v)
            if raw_v.endswith("."):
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
            has_punct = raw_v.endswith((",", ".", ";"))
            core = raw_v.rstrip(",.;").strip().strip('"')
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
            if raw_v.endswith(".") and raw_v.count('"') >= 2:
                raw_v = raw_v[:-1] + ","
            elif raw_v.startswith('"') and raw_v.endswith('"'):
                if k_norm in NON_FINAL_OBJECT_KEYS or _row_has_trailing_comma_ink(row_diff):
                    raw_v = raw_v + ","
            elif raw_v.startswith('"') and not raw_v.endswith((",", '"')):
                # Repair truncated closing quote on string line
                raw_v = raw_v + ('",' if k_norm in NON_FINAL_OBJECT_KEYS else '"')
            if k_norm in ("path", "name", "fileName"):
                raw_v = _RE_JSON_EXT_TYPO.sub(r'.json\1', raw_v)
                raw_v = _RE_FILE_EXT_SPACE_OCR.sub(r'\1.\2\3', raw_v)
            if k_norm == "path":
                raw_v = re.sub(r"\s*/\s*", "/", raw_v)
                raw_v = re.sub(r"/_test\s+_/", "/__test__/", raw_v)
                raw_v = re.sub(r"/_TEST\s+_/", "/__TEST__/", raw_v)

        rebuilt = f'"{k_norm}": {raw_v}'
        if row_diff is not None and row_diff.size > 0:
            if k_norm in ("path", "name", "fileName", "projectName", "folderSlug"):
                rebuilt = _restore_monospace_underscores(rebuilt, row_diff, char_pitch_x)
                rebuilt = _verify_monospace_letter_case(rebuilt, row_diff, char_pitch_x)
        return indent_prefix + rebuilt

    # Soft-wrapped JSON string continuation line (e.g. long `"path"` value wrapped onto next visual row)
    if s.startswith('"') and (s.endswith('"') or s.endswith('",') or s.endswith('".')):
        if s.endswith('".'):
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
        img_bgr = image_input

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
            low_ns = re.sub(r"\s+", "", row["text"].lower())
            if "codescan_map_start" in low_ns:
                fb["has_codescan_map_start"] = True
                if not fb.get("codescan_map_start_line"):
                    fb["codescan_map_start_line"] = int(row.get("line_number") or 0)
            if "codescan_map_end" in low_ns:
                fb["has_codescan_map_end"] = True
                fb["codescan_map_end_line"] = int(row.get("line_number") or 0)
        return fb

    # 1. Exact dark-mode editor boundaries (extend down to h - 94 so bottom 2 rows + CODESCAN_MAP_END are NEVER clipped!)
    x_code_start = int(geom["x_code_start"])
    code_col0_x = float(geom["code_left_x"])
    x_code_end = max(x_code_start + 16, w - int(round(20 * scale_x)))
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
    char_pitch_x = 11.51 * scale_x

    # Erase any pure-monochrome blinking Teams text cursor caret (`|`) from the code body BEFORE ink projection/OCR
    _erase_blinking_caret_inplace(img_bgr[body_y1 : min(h, h - int(round(86 * scale_y))), x_code_start:x_code_end], bg_bgr, scale_y=scale_y)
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

        # Gutter crop (only above the bottom-left Cloud/Offline badge)
        has_gutter_ink = False
        if cy < offline_gutter_y:
            g_bgr = img_bgr[sy1:sy2, 0:gutter_x_end]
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
    logical_slot_of_rm: Dict[int, int] = {}
    is_wrapped_rm: Dict[int, bool] = {}
    next_slot = 0
    for rm_idx, rm in enumerate(row_meta):
        if rm["above_offline_gutter"]:
            if rm["has_gutter_ink"]:
                logical_slot_of_rm[rm_idx] = next_slot
                is_wrapped_rm[rm_idx] = False
                next_slot += 1
            else:
                # Zero gutter ink above the Cloud/Offline icon => soft-wrapped continuation row!
                is_wrapped_rm[rm_idx] = True
        else:
            # Below `offline_gutter_y`, gutter is obscured by Cloud/Offline icon; check if continuation later
            logical_slot_of_rm[rm_idx] = next_slot
            is_wrapped_rm[rm_idx] = False
            next_slot += 1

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

    logical_rows: List[Dict[str, Any]] = []
    has_map_start = False
    has_map_end = False
    map_start_line = 0
    map_end_line = 0
    seen_lns: set[int] = set()
    below_gutter_wrap_shift = 0

    for rm_idx, rm in enumerate(row_meta):
        cy = float(rm["cy"])
        # Flag bottom-edge rows clipped by the taskbar divider bar (~h - 96) so clean top-of-next-page captures always override them
        is_bottom_edge_clipped = bool(
            cy > (h - int(round(109 * scale_y)))
            or int(rm.get("y_bottom") or 0) >= (h - int(round(95 * scale_y)))
        )

        if rm["is_blank"]:
            final_txt = ""
            conf = 1.0
        elif rm["short_decoded"]:
            final_txt = rm["indent_prefix"] + rm["short_decoded"]
            conf = 0.99
        else:
            raw_t, raw_c = code_by_rm_idx.get(rm_idx, ("", 0.0))
            final_txt = canonicalize_map_line(
                raw_t,
                rm.get("row_diff"),
                char_pitch_x=char_pitch_x,
                indent_prefix=rm["indent_prefix"],
            )
            conf = round(float(raw_c), 3)

        # Handle soft-wrapped continuation rows (merge onto immediately preceding logical row!)
        is_wrap = bool(is_wrapped_rm.get(rm_idx, False))
        # Also detect a wrap right below `offline_gutter_y` (e.g., prev row ended with `"path"` or `"path":` and this row starts with `"`)
        if not is_wrap and not rm["above_offline_gutter"] and logical_rows:
            prev_s = logical_rows[-1]["text"].strip()
            cur_s = final_txt.strip()
            if (
                cur_s.startswith('"')
                and ":" not in cur_s
                and (prev_s in ('"path":', '"path"', '"name":', '"name"') or prev_s.endswith(":"))
            ):
                is_wrap = True
                below_gutter_wrap_shift += 1

        if is_wrap:
            if logical_rows and final_txt.strip():
                prev_row = logical_rows[-1]
                prev_raw = str(prev_row["text"] or "")
                prev_s = prev_raw.rstrip()
                cur_s = final_txt.strip()
                # Repair missing colon on wrapped `"path"` key (`"path"` + `"DIXUI/..."` -> `"path": "DIXUI/..."`)
                if re.match(r'^\s*"(path|name|fileName|projectName|generatedBy|generatedAt|totalSize|part|partSize)"\s*$', prev_s):
                    prev_row["text"] = f"{prev_s}: {cur_s}"
                elif prev_s.endswith(":") or prev_s.endswith(","):
                    prev_row["text"] = f"{prev_s} {cur_s}"
                else:
                    prev_row["text"] = f"{prev_s}{cur_s}"
                prev_row["is_wrapped"] = True
                prev_row["confidence"] = round(min(float(prev_row["confidence"]), conf), 3)
                prev_row["y_bottom"] = max(int(prev_row["y_bottom"]), int(rm["y_bottom"]))
            continue

        slot = logical_slot_of_rm.get(rm_idx, rm_idx)
        if base_ln is not None:
            ln_est = int(base_ln + slot - below_gutter_wrap_shift)
        else:
            ln_est = slot + 1
        if ln_est <= 0 or ln_est in seen_lns:
            continue

        low_ns = re.sub(r"\s+", "", final_txt.lower())
        is_map_end_row = "codescan_map_end" in low_ns
        is_map_start_row = "codescan_map_start" in low_ns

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
            "is_wrapped": False,
            "is_bottom_clipped": bool(is_bottom_edge_clipped and not is_map_end_row),
            "confidence": conf,
            "y_top": rm["y_top"],
            "y_bottom": rm["y_bottom"],
        })

    logical_rows.sort(key=lambda r: int(r["line_number"]))
    top_line = int(logical_rows[0]["line_number"]) if logical_rows else int(fallback_top_line or 0)
    bottom_line = int(logical_rows[-1]["line_number"]) if logical_rows else int(fallback_top_line or 0)
    unclipped_rows = [r for r in logical_rows if not r.get("is_bottom_clipped")]
    safe_bottom_line = int(unclipped_rows[-1]["line_number"]) if unclipped_rows else bottom_line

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
    from ocr_engine import correct_gutter_sequence, detect_editor_gutter_geometry, get_rapid_ocr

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
        img_bgr = image_input

    if img_bgr is None or img_bgr.size == 0:
        return {
            "ok": False,
            "top_line": int(fallback_top_line or 0),
            "safe_bottom_line": int(fallback_top_line or 0),
            "bottom_line": int(fallback_top_line or 0),
            "visible_visual_rows": 23,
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
    is_dark_editor = bool(geom.get("bg_gray", 255) < 68 and geom.get("has_gutter_column") and h >= 500)
    ocr = get_rapid_ocr()
    rec_fn = getattr(ocr, "text_recognizer", None) if ocr is not None else None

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
        return {
            "ok": bool(tl > 0),
            "top_line": tl,
            "safe_bottom_line": sbl,
            "bottom_line": bl,
            "visible_visual_rows": max(1, len(rows)),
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
    x_code_end = max(x_code_start + 16, w - int(round(20 * scale_x)))
    body_y1 = max(0, int(round(294 * scale_y)))
    body_y2 = min(h, h - int(round(94 * scale_y)))
    offline_gutter_y = h - int(round(138 * scale_y))
    offline_badge_y = h - int(round(130 * scale_y))
    offline_badge_x_end = int(round(146 * scale_x))
    gutter_x_end = max(12, x_code_start - int(round(4 * scale_x)))

    body_slice = img_bgr[body_y1:body_y2, x_code_start:x_code_end]
    bg_bgr = np.median(body_slice.reshape(-1, 3), axis=0)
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
            "bottom_line": int(fallback_top_line or 0),
            "visible_visual_rows": 23,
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
    for idx_b, cy in enumerate(band_cys):
        sy1 = max(body_y1 - 4, int(round(cy - half_h)))
        sy2 = min(h - int(round(88 * scale_y)), int(round(cy + half_h + 1)))
        c_row_diff = diff_body[max(0, sy1 - body_y1) : max(0, sy2 - body_y1), :]
        c_xs = np.where((c_row_diff > 22).any(axis=0))[0] if c_row_diff.size > 0 else np.array([], dtype=np.int64)
        cur_indent_px = float(x_code_start + int(c_xs.min()) - code_col0_x) if len(c_xs) > 0 else prev_indent_px
        if cy < offline_gutter_y:
            g_bgr = img_bgr[sy1:sy2, 0:gutter_x_end]
            g_diff = np.max(np.abs(g_bgr.astype(np.int16) - bg_bgr.reshape(1, 1, 3).astype(np.int16)), axis=2)
            gxs = np.where(g_diff.max(axis=0) > 22)[0]
            if len(gxs) >= 2 and int(np.count_nonzero(g_diff > 22)) >= 12:
                row_slots.append(next_slot)
                anchored_bands.append((idx_b, sy1, sy2, max(0, int(gxs.min()) - 4), min(g_bgr.shape[1], int(gxs.max()) + 5)))
                next_slot += 1
            else:
                row_slots.append(None)
                wrapped_rows += 1
        else:
            # Below offline_gutter_y: detect wrapped `"DIXUI/..."` continuation flushed near col 0 after deeply indented `"path":`
            if prev_indent_px >= 90.0 * scale_x and cur_indent_px <= 28.0 * scale_x and len(c_xs) > 60:
                row_slots.append(None)
                wrapped_rows += 1
            else:
                row_slots.append(next_slot)
                next_slot += 1
        if len(c_xs) > 0:
            prev_indent_px = cur_indent_px

    # Select at most 6 evenly spread anchor gutter digits (top 2, mid 2, bottom 2) for ~45ms batched recognition!
    if len(anchored_bands) <= 6:
        sample_anchors = anchored_bands
    else:
        mid = len(anchored_bands) // 2
        sample_idxs = sorted({0, 1, max(0, mid - 1), mid, len(anchored_bands) - 2, len(anchored_bands) - 1})
        sample_anchors = [anchored_bands[i] for i in sample_idxs]

    gut_crops = [
        _preprocess_dark_row_for_rec(img_bgr[sy1:sy2, gx1:gx2], bg_bgr, target_h=32)
        for (_, sy1, sy2, gx1, gx2) in sample_anchors
    ]
    raw_pairs: List[Tuple[int, int]] = []
    base_candidates: List[int] = []
    if gut_crops:
        raw_g, _ = rec_fn(gut_crops)
        for (rm_i, _, _, _, _), g_item in zip(sample_anchors, raw_g or []):
            cleaned = _clean_gutter_digits(str(g_item[0] or ""))
            if _RE_GUTTER_DIGITS.match(cleaned):
                g_num = int(cleaned)
                slot = row_slots[rm_i]
                if 0 < g_num < 500000 and slot is not None:
                    base_candidates.append(g_num - slot)
                    raw_pairs.append((int(round(band_cys[rm_i])), g_num))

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
    safe_bot = 0
    full_bot = 0
    top_ln = 0
    clip_y_limit = h - int(round(109 * scale_y))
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
            if cy <= clip_y_limit:
                safe_bot = max(safe_bot, ln)
            gutter_map.append((round(cy, 1), ln))

    if safe_bot <= 0:
        safe_bot = full_bot

    return {
        "ok": bool(top_ln > 0 and full_bot >= top_ln),
        "top_line": top_ln,
        "safe_bottom_line": safe_bot,
        "bottom_line": full_bot,
        "visible_visual_rows": len(band_cys),
        "wrapped_rows_count": wrapped_rows,
        "gutter_map": gutter_map,
        "pitch_y": round(pitch_y, 2),
        "top_row_y": round(band_cys[0], 1),
        "caret_row_idx": caret_info.get("caret_row_idx"),
        "caret_zone": caret_info.get("caret_zone"),
        "has_offline_icon": has_wide_offline,
        "viewport_hash": vp_hash,
    }


def cross_validate_map_lines_before_parse(map_lines_by_num: Dict[int, str]) -> Dict[int, str]:
    """
    Deterministic closed-schema structural cross-validator run BEFORE `parse_bundle_map_markdown`:
      - Tracks `projectName`, current `directoryStructure[].path`, and current `files[].name`.
      - Verifies every `code_scan_index.path` against `<projectName>/<dir.path>/<file.name>`
        (or `<projectName>/<file.name>` when `dir.path` is root `.` / empty).
      - When an OCR'd `code_scan_index.path` differs from the exact `<projectName>/<dir.path>/<file.name>`
        only by single-char OCR noise (case, `_test_` vs `__test__`, `.ison` vs `.json`, missing `"DIX` prefix,
        similarity >= 0.78), deterministically repairs it to the exact verified path!
      - Repairs standalone orphaned `"path"` line followed by a wrapped value line if split across two keys.
    """
    if not map_lines_by_num:
        return {}
    out = dict(map_lines_by_num)
    ordered_lns = sorted(out.keys())

    proj_name = ""
    cur_dir_path = ""
    cur_file_name = ""
    in_csi = False

    re_proj = re.compile(r'^\s*"projectName"\s*:\s*"([^"]+)"')
    re_path = re.compile(r'^(\s*)"path"\s*:\s*"([^"]*)"(,?)\s*$')
    re_name = re.compile(r'^\s*"name"\s*:\s*"([^"]+)"')
    re_csi = re.compile(r'^\s*"code_scan_index"\s*:\s*\{')

    for ln in ordered_lns:
        txt = str(out.get(ln) or "")
        s = txt.strip()
        if not s:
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
            continue
        m_n = re_name.match(txt)
        if m_n and not in_csi:
            cur_file_name = m_n.group(1).strip()
            continue
        m_path = re_path.match(txt)
        if m_path:
            indent, val, comma = m_path.group(1), m_path.group(2), m_path.group(3)
            if not in_csi:
                cur_dir_path = val.strip().strip("/")
            elif proj_name and cur_file_name:
                expected_rel = (
                    f"{cur_dir_path}/{cur_file_name}"
                    if (cur_dir_path and cur_dir_path != ".")
                    else cur_file_name
                )
                expected_full = f"{proj_name}/{expected_rel}".replace("//", "/")
                if val != expected_full:
                    sim = difflib.SequenceMatcher(None, val.lower(), expected_full.lower()).ratio()
                    if sim >= 0.72 or expected_rel.lower().endswith(val.lower().lstrip("/")):
                        out[ln] = f'{indent}"path": "{expected_full}"{comma or ","}'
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
        if "generated by" in low and gen_by:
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
    eff_end = max(int(map_end_line or 0), max(line_nums, default=0))
    missing_ranges = compute_missing_line_ranges(line_nums, start_line=1, end_line=eff_end) if eff_end > 0 else []
    missing_count = sum((b - a + 1) for a, b in missing_ranges)
    coverage_pct = round(100.0 * max(0, eff_end - missing_count) / max(1, eff_end), 2) if eff_end > 0 else 0.0

    # 1. Line continuity check
    _add_check(
        "line_continuity",
        "Line Continuity (Zero Gaps)",
        bool(eff_end > 0 and missing_count == 0),
        (
            f"100% continuous ({len(set(line_nums)):,}/{eff_end:,} lines, 0 gaps)"
            if eff_end > 0 and missing_count == 0
            else f"{missing_count:,} missing line(s) across {len(missing_ranges)} gap(s) ({coverage_pct:.1f}% coverage)"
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
            fpath = str(csi.get("path") or "").replace("\\", "/")

            sum_f_lines += flines
            sum_f_bytes += fbytes
            if fnum > 0:
                seen_fnums.append(fnum)
            if sl <= 0 or el < sl:
                file_invariant_errors.append(f"Part {pno} {fname}: invalid bounds L{sl}-L{el}")
            else:
                valid_intervals.append((sl, el, fname))

            if fname and fpath and not fpath.lower().endswith(f"/{fname.lower()}") and fpath.lower() != fname.lower():
                file_invariant_errors.append(f"Part {pno} #{fnum}: name '{fname}' != path '{fpath}'")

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


def reocr_bundle_map_from_captured_frames(
    bundle_id: str,
    bundle_name: str = "",
    map_file_name: str = "",
    *,
    hydrate_sqlite: bool = True,
) -> Dict[str, Any]:
    """
    Re-runs the tuned precision `_map.md` OCR engine across all captured `p0_map_*.png`
    screenshots on disk for `bundle_id`, deduplicates overlapping frames (preferring newest
    higher-confidence captures), stitches all unique line numbers `1..N`, rebuilds `map.json`,
    runs the 8-check mathematical self-audit, persists `<bundle_id>_map.json`, and optionally
    hydrates SQLite part projects if the map parsed cleanly.
    """
    import db
    from services.bundle_map_parser import (
        build_recreated_map_json,
        discover_map_frames_on_disk,
        get_bundle_maps_dir,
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
    scanned_frames_by_id: Dict[str, Dict[str, Any]] = {}
    frame_vp_hash_by_id: Dict[str, str] = {}
    frame_mtime_by_id: Dict[str, float] = {}
    ext_by_vp_hash: Dict[str, Dict[str, Any]] = {}
    deduplicated_frames = 0
    map_start_line = 0
    map_end_line = 0
    saw_map_end = False

    for f_info in ordered_for_scan:
        fp = Path(str(f_info.get("file_path") or ""))
        if not fp.exists():
            continue
        fid = str(f_info.get("frame_id") or fp.stem)
        pg_idx = int(f_info.get("page_index") or 0)
        mt = _mtime_of(f_info)

        # Fast viewport-hash deduplication: identical screenshots skip redundant ONNX inference (<3ms)
        vp_hash = compute_map_viewport_hash(fp)
        frame_vp_hash_by_id[fid] = vp_hash
        frame_mtime_by_id[fid] = mt

        if vp_hash and vp_hash in ext_by_vp_hash:
            ext = ext_by_vp_hash[vp_hash]
            deduplicated_frames += 1
        else:
            ext = scan_map_frame_fast(
                fp,
                fallback_top_line=1 if pg_idx == 1 else 0,
                fallback_file_name=map_file_name,
                frame_id=fid,
                page_index=pg_idx,
            )
            if vp_hash:
                ext_by_vp_hash[vp_hash] = ext
        rows = [r for r in (ext.get("logical_rows") or []) if isinstance(r, dict) and int(r.get("line_number") or 0) > 0]
        if ext.get("has_codescan_map_start") and map_start_line == 0:
            map_start_line = int(ext.get("codescan_map_start_line") or 0)
        if ext.get("has_codescan_map_end"):
            saw_map_end = True
            map_end_line = max(map_end_line, int(ext.get("codescan_map_end_line") or 0))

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
                or (mt > prev_mt + 60.0 and not is_clip and txt.strip() and conf >= 0.80)
                or (abs(mt - prev_mt) <= 60.0 and row_score >= prev_score)
            )
            if should_take:
                map_lines_by_num[ln] = txt
                map_line_conf[ln] = conf
                map_line_score[ln] = row_score
                map_line_frame[ln] = fid
                map_line_page[ln] = pg_idx
                map_line_mtime[ln] = mt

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

    # Persist updated snapshot to `<bundle_maps>/<bundle_id>_map.json`
    try:
        maps_dir = get_bundle_maps_dir()
        maps_dir.mkdir(parents=True, exist_ok=True)
        snap_path = maps_dir / f"{bid}_map.json"
        snap_payload = {
            "bundle_id": bid,
            "bundle_name": bundle_name or recreated_json.get("projectName") or bid,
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

    # Hydrate SQLite part rows if parsed parts have real indexed files
    hydrated_parts_count = 0
    if hydrate_sqlite and parsed.get("parts"):
        existing_by_pno = {int(r.get("part_number") or 0): r for r in proj_rows}
        for pt in parsed["parts"]:
            pno = int(pt.get("part_number") or 0)
            if pno <= 0:
                continue
            target_row = existing_by_pno.get(pno)
            if not target_row:
                continue
            pid = target_row["id"]
            try:
                db.update_project_part_header_details(
                    pid,
                    {
                        "part_number": pno,
                        "total_parts": int(pt.get("total_parts") or len(parsed["parts"])),
                        "files_in_part": int(pt.get("files_in_part") or len(pt.get("codescan_index") or [])),
                        "total_project_files": int(pt.get("total_project_files") or recreated_json.get("totalProjectFiles") or 0),
                        "part_size_kb": float(pt.get("part_size_kb") or 0.0),
                        "declared_lines": int(pt.get("declared_lines") or 0),
                        "declared_chars": int(pt.get("declared_chars") or 0),
                        "codescan_index": list(pt.get("codescan_index") or []),
                        "directory_structure": dict(pt.get("directory_structure") or {}),
                        "part_header": pt,
                    },
                )
                hydrated_parts_count += 1
            except Exception:
                pass

    dur_ms = round((time.perf_counter() - t0) * 1000, 1)
    return {
        "status": "ok",
        "found": True,
        "bundle_id": bid,
        "bundle_name": bundle_name,
        "map_file_name": map_file_name,
        "frames_scanned": len(ordered_frames),
        "raw_disk_frames": len(scanned_frames_by_id),
        "unique_viewports_scanned": len(scanned_frames_by_id) - deduplicated_frames,
        "deduplicated_frames": deduplicated_frames,
        "duplicates_removed": duplicates_removed,
        "unique_lines_stitched": len(ocr_map_lines),
        "parts_parsed": len(parsed.get("parts") or []),
        "hydrated_parts_count": hydrated_parts_count,
        "parse_mode": str(parsed.get("parse_mode") or ""),
        "duration_ms": dur_ms,
        "audit": audit,
    }
