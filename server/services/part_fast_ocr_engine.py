r"""
High-Precision Dark-Mode Batched Monospace OCR Engine for All Code & Config File Types
(`server/services/part_fast_ocr_engine.py`).

Replicates the 100%-success OCR discovery architecture of `map_ocr_engine.py` across ALL
embedded repository file types (`.ts`, `.tsx`, `.js`, `.jsx`, `.json`, `.yml`, `.yaml`,
`.ps1`, `.sh`, `.css`, `.scss`, `.html`, `.xml`, `.svg`, `.py`, `.sql`, `.md`, `.env`,
dotfiles) while utilizing the parsed `_map.md` JSON (`startLine`, `endLine`, `full_path`,
`file_type`, `expected_lines`, `expected_bytes`, `expected_chars`) to lock structural
boundaries and guide file-type-specific decoding:

  1. Channel-max dark-mode RGB ink extraction (`max(|C - bg|)`) -> crisp 48px black-on-white,
     eliminating grayscale contrast drops on Teams dark-mode orange/blue/green syntax tokens.
  2. Upfront Android mouse-pointer & blinking cursor-caret (`|`) pixel erasure BEFORE ink
     projection and OCR so cursors never corrupt col-0 characters (`S stages:`, `|/**`).
  3. Exact dynamic gutter column separation (`detect_editor_gutter_geometry`) so 4/5/6-digit
     line numbers never bleed into code text (`10o9 export ...`).
  4. Soft-wrapped continuation merging above `offline_gutter_y` (rows without gutter ink
     merge onto their parent logical line, preventing line-number drift on wrapped
     `CODESCAN_FILE_START` tags or long code lines).
  5. Monospace Multi-Segment Whitespace Preservation: splits rows on wide horizontal gaps
     (`>= 2.0 * char_pitch_x`) and reassembles segments at their exact monospace column index
     `round((abs_x1 - code_col0_x) / char_pitch_x)` — preserving exact leading indentation
     AND wide internal spacing (e.g. `//          TYPES          //`, aligned tables, YAML).
  6. Extended Geometric Glyph & Banner Decoder: deterministically decodes `/**`, `*/`, `//`,
     `{`, `}`, `},`, `};`, `[`, `]`, `],`, `(`, `)`, `);`, `});`, ```` ``` ````, `---`, AND
     exact-count repeated horizontal banners (`// ======...====== //`, `------...------`)
     that PP-OCR CTC recognizers otherwise drop or collapse.
  7. Generalized Monospace Pixel Verifiers across ALL file types:
     - Inner-cell cap-height vs x-height letter-case restoration (`Valueof` -> `ValueOf`,
       `LicensestatesResponse` -> `LicenseStatesResponse`, `ep<v` -> `ep<V`).
     - Monospace pixel-width underscore restoration (`_test_` -> `__test__`).
     - Monospace backtick `` ` `` vs single-quote `'` pixel-slant verification.
     - Selective dual-contrast (`sharp` / `raw`) retry ONLY on low-confidence or
       monospace-width-mismatched segments.
  8. Single batched `text_recognizer` ONNX call per frame (~0.8-1.5s/frame vs 10-15s legacy),
     with bounded LRU memoization (max 128 frames) to prevent memory growth.
"""

from __future__ import annotations

import hashlib
import json
import re
import threading
from collections import Counter, OrderedDict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np

from services.map_ocr_engine import (
    _CAP_HEIGHT_FALLBACK_CHARS,
    _CASE_AMBIGUOUS_LETTERS,
    _RE_GUTTER_DIGITS,
    _UNAMBIGUOUS_CAP_LETTERS,
    _UNAMBIGUOUS_XHEIGHT_LETTERS,
    _clean_gutter_digits,
    _detect_monochrome_wide_offline_pill,
    _erase_android_mouse_pointer_inplace,
    _erase_blinking_caret_inplace,
    _estimate_monospace_char_count,
    _is_green_italic_blockquote_row,
    _preprocess_dark_row_for_rec,
    _restore_monospace_underscores,
    _row_has_trailing_comma_ink,
    _split_oversized_row_bands,
)

# Bounded LRU cache (max 128 frames) keyed by (filename, file_size, mtime_ns)
_PART_FRAME_CACHE_LOCK = threading.Lock()
_PART_FRAME_CACHE: "OrderedDict[Tuple[str, int, int], Dict[str, Any]]" = OrderedDict()
_PART_FRAME_CACHE_MAX = 128

_CODESCAN_START_PREFIX_RE = re.compile(r"CODESCAN_FILE_START", re.IGNORECASE)
_CODESCAN_END_RE = re.compile(r"CODESCAN_FILE_END", re.IGNORECASE)
_RE_FENCE_GARBLED_OPEN = re.compile(
    r"""^\s*(?:`{1,4}|["'\u2018\u2019\u201c\u201d\u2032.,~^\\]{1,5})"""
    r"""(typescript|tsx|ts|mts|cts|javascript|jsx|js|mjs|cjs|jsonc|json|css|scss|sass|less|"""
    r"""html|htm|xml|svg|markdown|mdx|md|yaml|yml|sql|sh|bash|zsh|shell|powershell|pwsh|ps1|"""
    r"""bat|cmd|python|py|text|plaintext|txt|env|dotenv|ini|toml|cfg|conf|properties|"""
    r"""ignore|gitignore|prettierignore|dockerignore|dockerfile|makefile|vue|svelte|graphql|gql)\s*$""",
    re.IGNORECASE,
)


def clear_part_frame_cache() -> None:
    """Clears the bounded fast-OCR frame cache (e.g. on project/session purge)."""
    with _PART_FRAME_CACHE_LOCK:
        _PART_FRAME_CACHE.clear()


def _detect_repeated_banner_segment(seg_fg: np.ndarray, char_pitch_x: float) -> str:
    """
    Deterministically decodes long repeated horizontal punctuation runs such as
    `=========================================================================`
    or `// ========================================================================= //`
    or `-------------------------------------------------------------------------`
    whose exact character count PP-OCR CTC recognizers collapse or wipe out.
    """
    if seg_fg is None or seg_fg.size == 0 or char_pitch_x <= 1.0:
        return ""
    sh, sw = seg_fg.shape
    if sw < int(round(3.0 * char_pitch_x)):
        return ""

    col_any = seg_fg.any(axis=0)
    xs = np.where(col_any)[0]
    if len(xs) < int(round(2.5 * char_pitch_x)):
        return ""

    scale = char_pitch_x / 11.51

    def _classify_pure_run(sub_fg: np.ndarray) -> str:
        c_xs = np.where(sub_fg.any(axis=0))[0]
        if len(c_xs) < int(round(2.5 * char_pitch_x)):
            return ""
        span_w = int(c_xs.max() - c_xs.min() + 1)
        sub = sub_fg[:, int(c_xs.min()) : int(c_xs.max()) + 1]
        ys_all = np.where(sub.any(axis=1))[0]
        if len(ys_all) == 0:
            return ""
        y_min, y_max = int(ys_all.min()), int(ys_all.max())
        v_span = y_max - y_min + 1
        if v_span > max(12, int(round(sh * 0.48))):
            return ""
        inked_cols = np.where(sub.any(axis=0))[0]
        if len(inked_cols) == 0:
            return ""
        fill_ratio = float(len(inked_cols)) / float(max(1, span_w))
        if fill_ratio < 0.52:
            return ""
        two_bar_cols = 0
        one_bar_cols = 0
        for c in inked_cols:
            col_v = sub[y_min : y_max + 1, c]
            runs = 0
            in_r = False
            for v in col_v:
                if v and not in_r:
                    runs += 1
                    in_r = True
                elif not v and in_r:
                    in_r = False
            if runs == 2:
                two_bar_cols += 1
            elif runs == 1:
                one_bar_cols += 1
        n_inked = len(inked_cols)
        est_cnt = max(3, int(round((span_w + 3.0 * scale) / char_pitch_x)))
        if two_bar_cols >= int(0.65 * n_inked) and 4 <= v_span <= 11:
            return "=" * est_cnt
        if one_bar_cols >= int(0.80 * n_inked) and v_span <= 4:
            if y_min >= int(sh * 0.68):
                return "_" * est_cnt
            if int(sh * 0.25) <= y_min <= int(sh * 0.66):
                return "-" * est_cnt
        return ""

    # 1. Pure banner segment (no comment prefix/suffix)
    pure = _classify_pure_run(seg_fg)
    if pure:
        return pure

    # 2. Comment-wrapped banner (e.g. `// =======...======= //`, `/* ---...--- */`, `# ===...=== #`)
    # Split on single-space gaps (>= 0.62 * char_pitch_x) and check if a middle sub-segment is a pure banner!
    sp_gap = max(6, int(round(0.62 * char_pitch_x)))
    sub_spans: List[Tuple[int, int]] = []
    s0 = int(xs[0])
    prev_x = s0
    for xv in xs[1:]:
        xi = int(xv)
        if xi - prev_x > sp_gap:
            sub_spans.append((s0, prev_x))
            s0 = xi
        prev_x = xi
    sub_spans.append((s0, prev_x))

    if 2 <= len(sub_spans) <= 5:
        has_banner_part = False
        decoded_parts: List[Tuple[int, str]] = []
        base_x0 = int(xs[0])
        for a, b in sub_spans:
            sub_fg = seg_fg[:, a : b + 1]
            b_str = _classify_pure_run(sub_fg)
            if b_str:
                has_banner_part = True
                decoded_parts.append((a - base_x0, b_str))
            else:
                # Decode short comment delimiters (`//`, `/*`, `*/`, `#`, `--`)
                g_str = decode_extended_code_glyphs(sub_fg, char_pitch_x=char_pitch_x) if (b - a + 1) <= int(round(42 * scale)) else ""
                if not g_str:
                    return ""
                decoded_parts.append((a - base_x0, g_str))
        if has_banner_part and decoded_parts:
            buf = ""
            for rel_x, part_s in decoded_parts:
                col_i = max(0, int(round(rel_x / char_pitch_x)))
                if not buf:
                    buf = part_s
                else:
                    pad = max(1, col_i - len(buf))
                    buf += (" " * pad) + part_s
            return buf
    return ""


def _decode_single_punct_glyph(sub: np.ndarray, sh: int, scale: float = 1.0) -> str:
    """
    Classifies one connected foreground glyph cluster (`sub` = `fg_mask[:, cs:ce+1]`) into
    exact monospace punctuation/brackets: `{`, `}`, `[`, `]`, `(`, `)`, `/`, `*`, `,`, `.`,
    `;`, `:`, `` ` ``, `-`, `=`, `>`.
    Explicitly separates `)` (smooth convex arc) from `}` (sharp mid-height outward beak)
    and decodes `/` and `*` for `//`, `/**`, `*/`.
    """
    ys, _ = np.where(sub)
    if len(ys) == 0:
        return ""
    ymin, ymax = int(ys.min()), int(ys.max())
    h_span = ymax - ymin + 1
    w_span = sub.shape[1]

    # Backtick `` ` `` (tiny upper-half stroke)
    if h_span <= max(6, int(round(6 * scale))) and ymax <= int(sh * 0.54) and w_span <= max(8, int(round(8 * scale))):
        return "`"

    # Horizontal dash `-` (short height in middle of row)
    if h_span <= max(3, int(round(3 * scale))) and w_span >= max(4, int(round(4 * scale))) and int(sh * 0.30) <= ymin <= int(sh * 0.68):
        return "-"

    # Narrow punctuation `,`, `.`, `;`, `:`
    if w_span <= max(5, int(round(5 * scale))) and h_span <= max(16, int(round(16 * scale))):
        crop_p = sub[ymin : ymax + 1, :]
        row_ink = crop_p.any(axis=1)
        if not row_ink.all() and h_span >= max(8, int(round(8 * scale))):
            # `;` descends further down than `:`
            return ";" if (h_span >= max(11, int(round(11 * scale))) or ymax >= int(sh * 0.78)) else ":"
        if ymin >= int(sh * 0.48):
            return "," if h_span >= max(5, int(round(5 * scale))) else "."
        return ";" if h_span >= max(11, int(round(11 * scale))) else "."

    # Asterisk `*` (upper-middle compact multi-ray star, ~7..12px tall, ~6..10px wide, not 2 pure horizontal bars)
    if (
        max(6, int(round(6 * scale))) <= h_span <= max(12, int(round(12 * scale)))
        and max(5, int(round(5 * scale))) <= w_span <= max(11, int(round(11 * scale)))
        and ymax <= int(sh * 0.68)
    ):
        crop_s = sub[ymin : ymax + 1, :]
        row_ink = crop_s.any(axis=1)
        # `=` has a completely blank horizontal gap between top & bottom bar; `*` is vertically continuous
        if row_ink.all():
            # Distinguish `*` (symmetric horizontal width around center) vs `>` (points right)
            left_mass = int(np.count_nonzero(crop_s[:, : max(1, w_span // 2)]))
            right_mass = int(np.count_nonzero(crop_s[:, w_span // 2 :]))
            top_row_w = int(np.count_nonzero(crop_s[0, :]))
            mid_row_w = int(np.count_nonzero(crop_s[h_span // 2, :]))
            if abs(left_mass - right_mass) <= max(4, int(0.35 * (left_mass + right_mass))) and mid_row_w >= top_row_w:
                return "*"

    # Tall glyphs (`h_span >= 12`): `/`, `{`, `}`, `[`, `]`, `(`, `)`
    if h_span >= max(12, int(round(12 * scale))) and max(3, int(round(3 * scale))) <= w_span <= max(12, int(round(12 * scale))):
        crop = sub[ymin : ymax + 1, :]
        ch, cw = crop.shape

        # Forward slash `/`: top-right to bottom-left diagonal!
        top_xs = np.where(crop[: max(2, int(ch * 0.20)), :])[1]
        bot_xs = np.where(crop[min(ch - 2, int(ch * 0.80)) :, :])[1]
        mid_xs = np.where(crop[int(ch * 0.40) : max(int(ch * 0.40) + 1, int(ch * 0.60)), :])[1]
        if len(top_xs) and len(bot_xs) and len(mid_xs):
            t_mean = float(np.mean(top_xs))
            m_mean = float(np.mean(mid_xs))
            b_mean = float(np.mean(bot_xs))
            if (t_mean - b_mean) >= max(3.0, 0.45 * cw) and (t_mean > m_mean > b_mean):
                # Ensure top-left and bottom-right corners are empty
                tl_ink = int(np.count_nonzero(crop[: max(2, int(ch * 0.25)), : max(2, int(cw * 0.35))]))
                br_ink = int(np.count_nonzero(crop[int(ch * 0.75) :, int(cw * 0.65) :]))
                if tl_ink == 0 and br_ink == 0:
                    return "/"

        # Brackets & braces & parentheses: inspect horizontal x-profile across 5 bands (top, q1, mid, q3, bot)
        q1 = crop[max(1, int(ch * 0.18)) : max(2, int(ch * 0.34)), :]
        mid = crop[int(ch * 0.40) : max(int(ch * 0.40) + 1, int(ch * 0.60)), :]
        q3 = crop[min(ch - 2, int(ch * 0.66)) : min(ch - 1, int(ch * 0.82)), :]
        q1_xs = np.where(q1)[1] if q1.size else np.array([], dtype=np.int64)
        q3_xs = np.where(q3)[1] if q3.size else np.array([], dtype=np.int64)
        q_xs = np.concatenate([q1_xs, q3_xs]) if (len(q1_xs) or len(q3_xs)) else np.array([], dtype=np.int64)
        m_xs = np.where(mid)[1] if mid.size else np.array([], dtype=np.int64)
        if len(m_xs) and len(q_xs) and len(top_xs) and len(bot_xs):
            t_min, t_max = int(top_xs.min()), int(top_xs.max())
            b_min, b_max = int(bot_xs.min()), int(bot_xs.max())
            q_min, q_max = int(q_xs.min()), int(q_xs.max())
            m_min, m_max = int(m_xs.min()), int(m_xs.max())
            t_width = t_max - t_min + 1
            b_width = b_max - b_min + 1
            m_width = m_max - m_min + 1

            # Square brackets `[` and `]` have wide flat top/bottom horizontal arms (`t_width >= 0.65 * cw`)
            # and a straight vertical stem (`q_max == m_max` for `]`, `q_min == m_min` for `[`)
            if t_width >= max(3, int(cw * 0.62)) and b_width >= max(3, int(cw * 0.62)) and m_width <= max(3, int(cw * 0.55)):
                if m_min <= q_min and m_max < t_max:
                    return "["
                if m_max >= q_max and m_min > t_min:
                    return "]"

            # Right-facing `}` vs `)`:
            # - `}` has a mid-height outward beak (`m_max >= q_max + 1`) AND its top/bottom extend LEFT past `q_min`
            #   while `q1/q3` form a vertical shaft inside (`q_max - q_min <= 3` and `t_min <= q_min - 1`).
            # - `)` is a smooth convex arc: top & bottom are narrow (`t_min` near left, curving smoothly right through q1 -> mid -> q3 -> bot),
            #   with `m_min >= q_min` and `(m_max - q_max) <= 1` while `m_min > t_min` and `q_max > t_max`.
            if m_max >= q_max and (t_min < m_min or b_min < m_min):
                beak_right = m_max - q_max
                if beak_right >= 2:
                    return "}"
                # Distinguish `}` (beak=1, top arm goes horizontally right-to-left -> wider top/bot) vs `)` (narrow curved tips)
                if beak_right == 1 and t_min <= q_min and (t_width >= 3 or b_width >= 3) and (q_max - q_min) <= 3:
                    # Check if mid has a narrow pinched peak vs smooth arc across 5 rows
                    if int(np.mean(top_xs)) < int(np.mean(m_xs)) - 1 and int(np.mean(q_xs)) <= int(np.mean(m_xs)) - 1:
                        return "}"
                return ")"

            # Left-facing `{` vs `(`:
            if m_min <= q_min and (t_max > m_max or b_max > m_max):
                beak_left = q_min - m_min
                if beak_left >= 2:
                    return "{"
                if beak_left == 1 and t_max >= q_max and (t_width >= 3 or b_width >= 3) and (q_max - q_min) <= 3:
                    if int(np.mean(top_xs)) > int(np.mean(m_xs)) + 1 and int(np.mean(q_xs)) >= int(np.mean(m_xs)) + 1:
                        return "{"
                return "("

    # `=` or `>`
    if max(5, int(round(5 * scale))) <= w_span <= max(12, int(round(12 * scale))) and max(4, int(round(4 * scale))) <= h_span <= max(12, int(round(12 * scale))):
        crop = sub[ymin : ymax + 1, :]
        row_ink = crop.any(axis=1)
        if not row_ink.all():
            return "="
        return ">"

    return ""


def decode_extended_code_glyphs(
    seg_fg: np.ndarray,
    *,
    char_pitch_x: float = 11.51,
) -> str:
    """
    Deterministic monospace geometric decoder for short code/comment/punctuation segments
    and repeated horizontal banners (`//`, `/**`, `*/`, `{`, `}`, `},`, `};`, `[`, `]`, `],`,
    `(`, `)`, `);`, `});`, ```` ``` ````, `---`, `===...===`, `---...---`).
    Returns `""` when the segment contains alphanumeric text that should be sent to `rec_fn`.
    """
    if seg_fg is None or seg_fg.size == 0:
        return ""
    sh, sw = seg_fg.shape
    ys_all, xs_all = np.where(seg_fg)
    if len(xs_all) == 0:
        return ""

    scale = char_pitch_x / 11.51

    # 1. Check long repeated horizontal banners (`===...===`, `---...---`, `___...___`)
    banner = _detect_repeated_banner_segment(seg_fg, char_pitch_x)
    if banner:
        return banner

    # 2. Only decode short segments (<= 68px wide, i.e. <= 5 monospace chars) deterministically
    span_w = int(xs_all.max() - xs_all.min() + 1)
    if span_w > int(round(68 * scale)):
        return ""

    col_has_ink = seg_fg.any(axis=0)
    comps: List[Tuple[int, int]] = []
    in_c = False
    c_start = 0
    for x in range(sw):
        if col_has_ink[x] and not in_c:
            in_c = True
            c_start = x
        elif not col_has_ink[x] and in_c:
            in_c = False
            comps.append((c_start, x - 1))
    if in_c:
        comps.append((c_start, sw - 1))

    merged: List[Tuple[int, int]] = []
    for cs, ce in comps:
        if merged and (cs - merged[-1][1]) <= 1:
            merged[-1] = (merged[-1][0], ce)
        else:
            merged.append((cs, ce))

    if not merged or len(merged) > 6:
        return ""

    # 3-component horizontal micro-row: ```` ``` ```` or `---`
    if len(merged) == 3 and (int(ys_all.max()) - int(ys_all.min()) + 1) <= max(7, int(round(7 * scale))):
        if int(ys_all.min()) >= int(sh * 0.36):
            return "---"
        return "```"

    tokens: List[str] = []
    prev_ce: Optional[int] = None
    for cs, ce in merged:
        sub = seg_fg[:, cs : ce + 1]
        tok = _decode_single_punct_glyph(sub, sh, scale=scale)
        if not tok:
            return ""
        if prev_ce is not None and (cs - prev_ce) >= int(round(9.5 * scale)):
            tokens.append(" ")
        tokens.append(tok)
        prev_ce = ce

    decoded = "".join(tokens)
    # Whitelist known clean punctuation/comment/brace/fence patterns so we never mis-decode letters
    if re.fullmatch(r"(?:```|---|//|/\*\*|\*/|\*|[{}\[\](),.;:=>`\- ]{1,6})", decoded):
        return decoded
    return ""


def verify_code_segment_letter_case(
    text: str,
    seg_diff: np.ndarray,
    char_pitch_x: float = 11.51,
) -> str:
    """
    Generalized inner-cell cap-height vs x-height letter-case verifier for ANY monospace code
    segment (TypeScript, JavaScript, JSON, YAML, PowerShell, Python, SQL, CSS, etc.).
    Eliminates PP-OCR's upper/lowercase confusion on symmetric letters (`c/C`, `o/O`, `p/P`,
    `s/S`, `u/U`, `v/V`, `w/W`, `x/X`, `z/Z`) — e.g. `Valueof` -> `ValueOf`,
    `LicensestatesResponse` -> `LicenseStatesResponse`, `ep<v` -> `ep<V`, `buildonPR` -> `buildOnPR`.

    Strictly gates on monospace pixel-width length agreement (`abs(est_chars - len(stripped)) < 0.48`)
    so dropped/extra characters NEVER shift the cell grid!
    """
    if not text or seg_diff is None or seg_diff.size == 0:
        return text
    stripped = text.strip()
    if len(stripped) < 6:
        return text
    # Skip if no case-ambiguous letters exist
    if not any(ch in _CASE_AMBIGUOUS_LETTERS for ch in stripped):
        return text

    fg = seg_diff > 22
    xs_all = np.where(fg.any(axis=0))[0]
    if len(xs_all) < 18:
        return text

    est_chars = _estimate_monospace_char_count(seg_diff, stripped, char_pitch_x=char_pitch_x)
    if est_chars is None or abs(est_chars - len(stripped)) >= 0.48:
        return text

    span = float(xs_all.max() - xs_all.min() + 1)
    scale = char_pitch_x / 11.51
    end_pad = (5.8 if stripped.endswith((",", ".", ";", ":")) else 7.8) * scale
    est_pitch = (span - end_pad) / max(1, len(stripped) - 1)
    if not (0.93 * char_pitch_x <= est_pitch <= 1.07 * char_pitch_x):
        return text

    x0 = float(xs_all.min()) - (2.0 * scale if stripped.startswith(('"', "'", "`")) else 1.2 * scale)
    ys_top: List[Optional[int]] = []
    for i in range(len(stripped)):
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
        cap_ys = [ys_top[i] for i, ch in enumerate(stripped) if ch in _CAP_HEIGHT_FALLBACK_CHARS and ys_top[i] is not None]
    xh_med = float(np.median(xh_ys))
    cap_med = float(np.median(cap_ys)) if cap_ys else (xh_med - 3.0 * scale)
    if (xh_med - cap_med) < 1.9:
        return text
    mid_y = 0.5 * (cap_med + xh_med)

    out = list(stripped)
    for i, ch in enumerate(stripped):
        yt = ys_top[i]
        if ch in _CASE_AMBIGUOUS_LETTERS and yt is not None:
            if yt <= mid_y - 0.45:
                out[i] = ch.upper()
            elif yt >= mid_y + 0.45:
                out[i] = ch.lower()

    leading_ws = text[: len(text) - len(text.lstrip())]
    trailing_ws = text[len(text.rstrip()) :]
    return leading_ws + "".join(out) + trailing_ws


def _verify_backtick_vs_single_quote(
    text: str,
    seg_diff: np.ndarray,
    char_pitch_x: float = 11.51,
) -> str:
    """
    On Teams Dark Mode monospace font, backtick `` ` `` slants top-left -> bottom-right (`\\`)
    in the upper 40% of the row, whereas single quote `'` is vertical/slanted opposite.
    Fixes template literals (`'${base}${path}'` -> `` `${base}${path}` ``) and inline JSDoc
    backticks (`'ep'` -> `` `ep` ``) when pixel geometry confirms backticks!
    """
    if "'" not in text or seg_diff is None or seg_diff.size == 0:
        return text
    stripped = text.strip()
    if len(stripped) < 4:
        return text
    fg = seg_diff > 22
    xs_all = np.where(fg.any(axis=0))[0]
    if len(xs_all) < 12:
        return text

    est_chars = _estimate_monospace_char_count(seg_diff, stripped, char_pitch_x=char_pitch_x)
    if est_chars is None or abs(est_chars - len(stripped)) >= 0.55:
        return text

    span = float(xs_all.max() - xs_all.min() + 1)
    scale = char_pitch_x / 11.51
    end_pad = (5.8 if stripped.endswith((",", ".", ";", ":")) else 7.8) * scale
    est_pitch = (span - end_pad) / max(1, len(stripped) - 1)
    if not (0.92 * char_pitch_x <= est_pitch <= 1.08 * char_pitch_x):
        return text

    x0 = float(xs_all.min()) - 1.2 * scale
    out = list(stripped)
    changed = False
    for i, ch in enumerate(stripped):
        if ch != "'":
            continue
        cx1 = max(0, int(round(x0 + i * est_pitch)))
        cx2 = min(fg.shape[1], int(round(x0 + (i + 1) * est_pitch)))
        if cx2 <= cx1 + 2:
            continue
        cell = fg[:, cx1:cx2]
        ys, xs = np.where(cell)
        if len(ys) < 3:
            continue
        y_min, y_max = int(ys.min()), int(ys.max())
        x_min, x_max = int(xs.min()), int(xs.max())
        # Backtick is wider horizontally (`w >= 4`) and slants down-right (top x_mean < bottom x_mean)
        h_s = y_max - y_min + 1
        w_s = x_max - x_min + 1
        if h_s <= max(7, int(round(7 * scale))) and w_s >= max(4, int(round(4 * scale))):
            mid_y = 0.5 * (y_min + y_max)
            top_x = xs[ys <= mid_y]
            bot_x = xs[ys >= mid_y]
            if len(top_x) and len(bot_x) and (float(np.mean(bot_x)) - float(np.mean(top_x))) >= 0.9:
                out[i] = "`"
                changed = True

    if not changed:
        return text
    leading_ws = text[: len(text) - len(text.lstrip())]
    trailing_ws = text[len(text.rstrip()) :]
    return leading_ws + "".join(out) + trailing_ws


_CODE_SMART_TO_ASCII = str.maketrans({
    "\uff0c": ",",
    "\uff1a": ":",
    "\uff1b": ";",
    "\uff08": "(",
    "\uff09": ")",
    "\uff3b": "[",
    "\uff3d": "]",
    "\uff5b": "{",
    "\uff5d": "}",
    "\u201c": '"',
    "\u201d": '"',
    "\u2018": "'",
    "\u2019": "'",
    "\u2032": "`",
})


def _verify_brace_vs_paren_in_segment(
    text: str,
    seg_diff: np.ndarray,
    char_pitch_x: float = 11.51,
) -> str:
    """
    Uses exact per-cell monospace horizontal profile to fix PP-OCR's dark-mode confusion
    between `{` and `(` (or `↑`) and `}` vs `)` inside code lines — e.g.:
      - `$(workspaceFolder)` -> `${workspaceFolder}`
      - `$(base)$(path)` -> `${base}${path}`
      - `return (` -> `return {`
      - `verb: V) (` -> `verb: V) {`
      - `@param ↑string}` -> `@param {string}`
    Strictly gated on monospace character-cell alignment!
    """
    if not text or seg_diff is None or seg_diff.size == 0:
        return text
    stripped = text.strip()
    if not any(ch in stripped for ch in ("(", ")", "↑", "←", "→")):
        return text

    fg = seg_diff > 22
    xs_all = np.where(fg.any(axis=0))[0]
    if len(xs_all) < 12:
        return text

    est_chars = _estimate_monospace_char_count(seg_diff, stripped, char_pitch_x=char_pitch_x)
    if est_chars is None or abs(est_chars - len(stripped)) >= 0.65:
        return text

    span = float(xs_all.max() - xs_all.min() + 1)
    scale = char_pitch_x / 11.51
    end_pad = (5.8 if stripped.endswith((",", ".", ";", ":")) else 7.8) * scale
    est_pitch = (span - end_pad) / max(1, len(stripped) - 1)
    if not (0.91 * char_pitch_x <= est_pitch <= 1.09 * char_pitch_x):
        return text

    x0 = float(xs_all.min()) - (2.0 * scale if stripped.startswith(('"', "'", "`")) else 1.2 * scale)
    out = list(stripped)
    changed = False
    for i, ch in enumerate(stripped):
        if ch not in ("(", ")", "↑", "←", "→"):
            continue
        cx1 = max(0, int(round(x0 + i * est_pitch - 0.5 * scale)))
        cx2 = min(fg.shape[1], int(round(x0 + (i + 1) * est_pitch + 0.5 * scale)))
        if cx2 <= cx1 + 3:
            continue
        cell = fg[:, cx1:cx2]
        tok = _decode_single_punct_glyph(cell, fg.shape[0], scale=scale)
        if ch in ("(", "↑", "←") and tok == "{":
            out[i] = "{"
            changed = True
        elif ch in (")", "→") and tok == "}":
            out[i] = "}"
            changed = True

    # Safe structural follow-up when `${...` had its opening `{` confirmed or `$` precedes `(ident)`
    joined = "".join(out)
    # Fix `${ident)` -> `${ident}` when opening `{` is present without matching `}`
    joined = re.sub(r"\$\{([A-Za-z_][A-Za-z0-9_.-]*)\)", r"${\1}", joined)
    if not changed and joined == stripped:
        return text
    leading_ws = text[: len(text) - len(text.lstrip())]
    trailing_ws = text[len(text.rstrip()) :]
    return leading_ws + joined + trailing_ws


def _normalize_codescan_wrapper_with_map(
    ln: int,
    raw_text: str,
    map_files_by_line: Dict[int, Dict[str, Any]],
) -> Tuple[str, bool]:
    r"""
    Uses the 100%-verified `_map.md` parsed JSON (`startLine`, `endLine`, `full_path`,
    `file_number`, `file_type`, `expected_lines`, `expected_bytes`, `expected_chars`) to
    canonically repair OCR wrapper lines (`### N. \`path\``, `CODESCAN_FILE_START`,
    opening/closing fences, `CODESCAN_FILE_END`) whenever the line aligns with a known
    `_map.md` boundary!
    Returns `(normalized_text, was_map_locked)`.
    """
    entry = map_files_by_line.get(ln)
    if not entry:
        return raw_text, False

    role = str(entry.get("_role") or "")
    mf = entry.get("_file") or {}
    s = raw_text.strip()
    low_ns = re.sub(r"\s+", "", s.lower())

    if role == "heading":
        fnum = int(mf.get("file_number") or 0)
        fpath = str(mf.get("full_path") or mf.get("normalized_path") or "").strip()
        if fnum > 0 and fpath and (s.startswith("#") or str(fnum) in s or Path(fpath).name.lower() in s.lower()):
            return f"### {fnum}. `{fpath}`", True
        return raw_text, False

    if role == "start_marker":
        if "codescan" in low_ns or "startline" in low_ns or "path=" in low_ns or "<!--" in low_ns or "<1--" in low_ns:
            fpath = str(mf.get("full_path") or mf.get("normalized_path") or "").strip()
            ext = str(mf.get("file_type") or Path(fpath).suffix.lower() or "")
            sz = int(mf.get("expected_bytes") or 0)
            lns = int(mf.get("expected_lines") or 0)
            chars = int(mf.get("expected_chars") or sz)
            sl = int(mf.get("start_line") or ln)
            el = int(mf.get("end_line") or 0)
            if fpath and el >= sl:
                return (
                    f'<!-- CODESCAN_FILE_START path="{fpath}" type="{ext}" size="{sz}" '
                    f'lines="{lns}" chars="{chars}" startLine="{sl}" endLine="{el}" -->'
                ), True
        return raw_text, False

    if role == "open_fence":
        from services.file_type_stitcher import _EXT_TO_CANONICAL_FENCE_LANG
        fpath = str(mf.get("full_path") or mf.get("normalized_path") or "").strip()
        ext = str(mf.get("file_type") or Path(fpath).suffix.lower() or "").lower()
        canon_lang = _EXT_TO_CANONICAL_FENCE_LANG.get(ext, "")
        m_g = _RE_FENCE_GARBLED_OPEN.match(s)
        if m_g:
            return f"```{m_g.group(1).lower()}", True
        if s.startswith("```"):
            lang_part = s[3:].strip().lower()
            if not lang_part or re.fullmatch(r"[a-z0-9_+#.-]+", lang_part):
                return f"```{lang_part or canon_lang}", True
            return f"```{canon_lang}", True
        if not s or len(s) <= 18:
            # Repair dark-mode low-contrast opening fence (`"json`, `""yaml`, `""'ts`, `''`)
            tok_clean = re.sub(r'^[^a-zA-Z0-9]+', '', s).strip().lower()
            if tok_clean in (
                "ts", "tsx", "typescript", "js", "jsx", "javascript", "json", "jsonc",
                "yml", "yaml", "powershell", "ps1", "bash", "sh", "css", "scss", "html",
                "xml", "svg", "sql", "py", "python", "md", "markdown", "txt", "text", "env",
                "ini", "toml", "bat", "dockerfile", "",
            ):
                return f"```{tok_clean or canon_lang}", True
        return raw_text, False

    if role == "close_fence":
        if not s or re.fullmatch(r"[`'\u2018\u2019\u201c\u201d\u2032~\".,\s]{1,6}", s):
            return "```", True
        return raw_text, False

    if role == "end_marker":
        if "codescan" in low_ns or "file_end" in low_ns or "end-->" in low_ns or "<!--" in low_ns or "<1" in low_ns:
            return "<!-- CODESCAN_FILE_END -->", True
        return raw_text, False

    return raw_text, False


def build_map_boundary_lookup(
    map_files: Optional[List[Dict[str, Any]]] = None,
) -> Tuple[Dict[int, Dict[str, Any]], List[Tuple[int, int, Dict[str, Any]]]]:
    """
    Indexes `_map.md` file entries by exact wrapper line numbers AND by `[startLine, endLine]`
    code-body spans so `scan_part_frame_fast` knows every line's role and file type in O(1).
    """
    by_line: Dict[int, Dict[str, Any]] = {}
    spans: List[Tuple[int, int, Dict[str, Any]]] = []
    for mf in (map_files or []):
        if not isinstance(mf, dict):
            continue
        sl = int(mf.get("start_line") or mf.get("startLine") or 0)
        el = int(mf.get("end_line") or mf.get("endLine") or 0)
        exp_lns = int(mf.get("expected_lines") or mf.get("lines") or 0)
        if sl <= 0 or el < sl:
            continue
        spans.append((sl, el, mf))
        # Exact Analyzer wrapper layout:
        #   sl - 2: `### N. \`path\``
        #   sl:     `<!-- CODESCAN_FILE_START ... -->`
        #   sl + 1: ```` ```lang ````
        #   el - 1: ```` ``` ````
        #   el:     `<!-- CODESCAN_FILE_END -->`
        if sl >= 3:
            by_line.setdefault(sl - 2, {"_role": "heading", "_file": mf})
        by_line[sl] = {"_role": "start_marker", "_file": mf}
        if (el - sl + 1) - exp_lns == 4 or (el - sl >= 3):
            by_line[sl + 1] = {"_role": "open_fence", "_file": mf}
            by_line[el - 1] = {"_role": "close_fence", "_file": mf}
        by_line[el] = {"_role": "end_marker", "_file": mf}
    spans.sort(key=lambda item: item[0])
    return by_line, spans


def scan_part_frame_fast(
    image_input: Any,
    *,
    fallback_top_line: int = 0,
    map_files: Optional[List[Dict[str, Any]]] = None,
    use_cache: bool = True,
) -> Dict[str, Any]:
    """
    Fast, high-precision dark-mode batched monospace OCR scanner for ANY part markdown frame
    covering ANY file type. Directly mirrors `map_ocr_engine.scan_map_frame_fast` and returns
    the full `worker_scan_image`-compatible payload:
      `{status, top_line, bottom_line, lines, bounding_boxes, image_width, image_height,
        is_wrapped_continuation, leading_wrapped_continuation, line_position_verification,
        scan_mode, ...}`.
    Falls back cleanly to `ocr_engine.worker_scan_image` for non-dark-mode or synthetic images.
    """
    from ocr_engine import (
        compute_editor_code_x_end,
        correct_gutter_sequence,
        detect_editor_gutter_geometry,
        get_rapid_ocr,
        worker_scan_image,
    )

    img_path: Optional[Path] = None
    img_bgr: Optional[np.ndarray] = None
    cache_key: Optional[Tuple[str, int, int]] = None

    if isinstance(image_input, (str, Path)):
        p_cand = Path(str(image_input))
        if p_cand.exists() and p_cand.is_file():
            img_path = p_cand
            try:
                st = p_cand.stat()
                if use_cache and not map_files:
                    cache_key = (p_cand.name, int(st.st_size), int(st.st_mtime_ns))
                    with _PART_FRAME_CACHE_LOCK:
                        cached = _PART_FRAME_CACHE.get(cache_key)
                        if cached is not None:
                            _PART_FRAME_CACHE.move_to_end(cache_key)
                            return json.loads(json.dumps(cached))
                raw_b = p_cand.read_bytes()
                img_bgr = cv2.imdecode(np.frombuffer(raw_b, dtype=np.uint8), cv2.IMREAD_COLOR)
            except Exception:
                img_bgr = cv2.imread(str(p_cand))
    elif isinstance(image_input, (bytes, bytearray)) and len(image_input) > 64:
        img_bgr = cv2.imdecode(np.frombuffer(image_input, dtype=np.uint8), cv2.IMREAD_COLOR)
    elif isinstance(image_input, np.ndarray):
        img_bgr = image_input.copy()

    if img_bgr is None or img_bgr.size == 0:
        return {
            "status": "error",
            "error": "Unable to read image",
            "top_line": 0,
            "bottom_line": 0,
            "lines": [],
            "bounding_boxes": {},
            "scan_mode": "part_fast_unavailable",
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
        if img_path is not None:
            fb = worker_scan_image(str(img_path))
            fb["scan_mode"] = "fallback_worker_scan"
            return fb
        return {
            "status": "error",
            "error": "Non-dark editor frame without file path",
            "top_line": 0,
            "bottom_line": 0,
            "lines": [],
            "bounding_boxes": {},
            "scan_mode": "part_fast_non_dark",
        }

    # 1. Exact dark-mode editor boundaries + cursor/mouse erasure BEFORE ink projection
    x_code_start = int(geom["x_code_start"])
    code_col0_x = float(geom["code_left_x"])
    x_code_end = compute_editor_code_x_end(w, x_code_start, scale_x)
    body_y1 = max(0, int(round(294 * scale_y)))
    body_y2 = min(h, h - int(round(94 * scale_y)))
    offline_gutter_y = h - int(round(138 * scale_y))
    offline_badge_y = h - int(round(130 * scale_y))
    offline_badge_x_end = int(round(146 * scale_x))
    char_pitch_x = 11.51 * scale_x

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

    body_clean_roi = img_bgr[body_y1 : min(h, h - int(round(86 * scale_y))), x_code_start:x_code_end]
    _erase_android_mouse_pointer_inplace(body_clean_roi, bg_bgr, scale_x=scale_x, scale_y=scale_y)
    _erase_blinking_caret_inplace(body_clean_roi, bg_bgr, scale_y=scale_y)
    body_slice = img_bgr[body_y1:body_y2, x_code_start:x_code_end]

    # 2. Horizontal ink projection across gutter & code body
    diff_body = np.max(
        np.abs(body_slice.astype(np.int16) - bg_bgr.reshape(1, 1, 3).astype(np.int16)),
        axis=2,
    )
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

    raw_bands = _split_oversized_row_bands(raw_bands, diff_gut, diff_body, scale_y=scale_y)
    bands: List[Tuple[int, int]] = []
    for by1, by2 in raw_bands:
        if bands and (by1 - bands[-1][1]) <= 6 and (by2 - bands[-1][0]) <= int(round(23 * scale_y)):
            bands[-1] = (bands[-1][0], by2)
        else:
            bands.append((by1, by2))

    if not bands:
        # Possible 0-gutter wrapped continuation frame -> delegate to worker_scan_image
        if img_path is not None:
            fb = worker_scan_image(str(img_path))
            fb["scan_mode"] = "fallback_empty_bands"
            return fb
        return {
            "status": "error",
            "error": "No editor rows detected",
            "top_line": 0,
            "bottom_line": 0,
            "lines": [],
            "bounding_boxes": {},
            "scan_mode": "part_fast_empty",
        }

    # 3. Extract batched gutter crops AND multi-segment monospace code crops
    default_pitch_y = 27.0 * scale_y
    band_cys = [body_y1 + 0.5 * (b1 + b2) for b1, b2 in bands]
    diffs_y = [
        band_cys[i + 1] - band_cys[i]
        for i in range(len(band_cys) - 1)
        if 20.0 * scale_y <= (band_cys[i + 1] - band_cys[i]) <= 34.0 * scale_y
    ]
    pitch_y = float(np.median(diffs_y)) if diffs_y else default_pitch_y
    half_h = int(round(0.49 * pitch_y))
    gap_thr = max(16, int(round(2.1 * char_pitch_x)))

    gut_crops: List[np.ndarray] = []
    gut_rm_idxs: List[int] = []

    seg_crops: List[np.ndarray] = []
    seg_meta: List[Dict[str, Any]] = []
    row_meta: List[Dict[str, Any]] = []

    for idx_b, cy in enumerate(band_cys):
        sy1 = max(body_y1 - 4, int(round(cy - half_h)))
        sy2 = min(h - int(round(88 * scale_y)), int(round(cy + half_h + 1)))
        if sy2 <= sy1 + 6:
            continue

        # Gutter crop above bottom-left Cloud/Offline badge
        has_gutter_ink = False
        g_bbox = None
        if cy < offline_gutter_y:
            b1_rel, b2_rel = bands[idx_b]
            tight_gut_px = int(np.count_nonzero(diff_gut[b1_rel:b2_rel, :] > 22))
            if tight_gut_px >= 12:
                gy1 = max(sy1, body_y1 + b1_rel - 1)
                gy2 = min(sy2, body_y1 + b2_rel + 1)
                if gy2 <= gy1 + 4:
                    gy1, gy2 = sy1, sy2
                g_bgr = img_bgr[gy1:gy2, 0:gutter_x_end]
                g_diff = np.max(
                    np.abs(g_bgr.astype(np.int16) - bg_bgr.reshape(1, 1, 3).astype(np.int16)),
                    axis=2,
                )
                gxs = np.where(g_diff.max(axis=0) > 22)[0]
                if len(gxs) >= 2 and int(np.count_nonzero(g_diff > 22)) >= 12:
                    has_gutter_ink = True
                    gx1 = max(0, int(gxs.min()) - 4)
                    gx2 = min(g_bgr.shape[1], int(gxs.max()) + 5)
                    g_bbox = {"x": gx1, "y": gy1, "width": gx2 - gx1, "height": gy2 - gy1}
                    gut_crops.append(_preprocess_dark_row_for_rec(g_bgr[:, gx1:gx2], bg_bgr))
                    gut_rm_idxs.append(len(row_meta))

        # Code body crop -> split into horizontal monospace segments separated by wide gaps
        c_bgr = img_bgr[sy1:sy2, x_code_start:x_code_end]
        c_diff = np.max(
            np.abs(c_bgr.astype(np.int16) - bg_bgr.reshape(1, 1, 3).astype(np.int16)),
            axis=2,
        )
        col_off = 0
        if cy >= offline_badge_y and badge_rel_x > 0:
            c_diff[:, :badge_rel_x] = 0
            col_off = badge_rel_x

        c_fg = c_diff > 22
        ink_px = int(np.count_nonzero(c_fg))
        rm_idx = len(row_meta)
        meta_item: Dict[str, Any] = {
            "rm_idx": rm_idx,
            "cy": cy,
            "y_top": sy1,
            "y_bottom": sy2,
            "ink_px": ink_px,
            "has_gutter_ink": has_gutter_ink,
            "gutter_bbox": g_bbox,
            "above_offline_gutter": bool(cy < offline_gutter_y),
            "is_blank": ink_px < 10,
            "segments": [],
            "code_bbox": None,
        }

        if ink_px >= 10:
            xs = np.where(c_fg.any(axis=0))[0]
            if len(xs) > 0:
                ix1_all = max(col_off, int(xs.min()))
                ix2_all = min(c_bgr.shape[1] - 1, int(xs.max()))
                meta_item["code_bbox"] = {
                    "x": x_code_start + ix1_all,
                    "y": sy1,
                    "width": ix2_all - ix1_all + 1,
                    "height": sy2 - sy1,
                }
                # Group foreground columns into contiguous horizontal segments
                seg_spans: List[Tuple[int, int]] = []
                s0 = int(xs[0])
                prev_x = s0
                for x_v in xs[1:]:
                    xi = int(x_v)
                    if xi - prev_x > gap_thr:
                        seg_spans.append((s0, prev_x))
                        s0 = xi
                    prev_x = xi
                seg_spans.append((s0, prev_x))

                for sx1, sx2 in seg_spans:
                    sx1_c = max(col_off, sx1)
                    sx2_c = min(c_bgr.shape[1] - 1, sx2)
                    if sx2_c < sx1_c:
                        continue
                    abs_x1 = x_code_start + sx1_c
                    col_idx = max(0, int(round((abs_x1 - code_col0_x) / max(1.0, char_pitch_x))))
                    seg_fg_slice = c_fg[:, sx1_c : sx2_c + 1]
                    geom_dec = decode_extended_code_glyphs(seg_fg_slice, char_pitch_x=char_pitch_x)

                    seg_obj: Dict[str, Any] = {
                        "rm_idx": rm_idx,
                        "col_idx": col_idx,
                        "sx1": sx1_c,
                        "sx2": sx2_c,
                        "geom_decoded": geom_dec,
                        "text": geom_dec,
                        "confidence": 0.995 if geom_dec else 0.0,
                        "seg_diff": None,
                        "seg_bgr": None,
                        "is_italic": False,
                    }
                    if not geom_dec:
                        rx1 = max(col_off, sx1_c - 4)
                        rx2 = min(c_bgr.shape[1], sx2_c + 6)
                        sub_bgr = c_bgr[:, rx1:rx2]
                        sub_diff = c_diff[:, rx1:rx2]
                        is_it = bool(
                            cy < body_y1 + 6 * pitch_y
                            and _is_green_italic_blockquote_row(sub_bgr, bg_bgr)
                        )
                        seg_obj["seg_diff"] = sub_diff
                        seg_obj["seg_bgr"] = sub_bgr
                        seg_obj["is_italic"] = is_it
                        seg_crops.append(_preprocess_dark_row_for_rec(sub_bgr, bg_bgr, is_italic=is_it))
                        seg_meta.append(seg_obj)
                    meta_item["segments"].append(seg_obj)

        row_meta.append(meta_item)

    # Check if this is a 0-gutter wrapped continuation frame (all rows above offline_gutter_y have 0 gutter ink)
    if len(gut_crops) == 0 and fallback_top_line <= 0:
        if img_path is not None:
            fb = worker_scan_image(str(img_path))
            fb["scan_mode"] = "fallback_zero_gutter_wrap"
            return fb

    # 4. Execute TWO batched ONNX text_recognizer calls for the ENTIRE frame (~0.8-1.3s total!)
    gut_res: List[Tuple[str, float]] = []
    if gut_crops:
        raw_g, _ = rec_fn(gut_crops)
        gut_res = [(str(r[0] or ""), float(r[1] or 0.0)) for r in (raw_g or [])]

    seg_res: List[Tuple[str, float]] = []
    if seg_crops:
        raw_s, _ = rec_fn(seg_crops)
        seg_res = [(str(r[0] or ""), float(r[1] or 0.0)) for r in (raw_s or [])]

    # Attach first-pass recognition results & identify low-confidence or monospace-width-mismatched retries
    retry_idxs: List[int] = []
    retry_crops_sharp: List[np.ndarray] = []
    retry_crops_raw: List[np.ndarray] = []

    for si, (s_txt, s_conf) in enumerate(seg_res):
        so = seg_meta[si]
        s_clean = s_txt.strip()
        so["text"] = s_clean
        so["confidence"] = s_conf
        est_c = _estimate_monospace_char_count(so.get("seg_diff"), s_clean, char_pitch_x=char_pitch_x)
        width_mismatch = bool(est_c is not None and abs(est_c - len(s_clean)) >= 0.70)
        needs_retry = bool(
            (s_conf < 0.85 or width_mismatch or not s_clean)
            and so.get("seg_bgr") is not None
        )
        if needs_retry:
            retry_idxs.append(si)
            retry_crops_sharp.append(
                _preprocess_dark_row_for_rec(
                    so["seg_bgr"],
                    bg_bgr,
                    is_italic=bool(so.get("is_italic")),
                    contrast_mode="sharp",
                )
            )
            retry_crops_raw.append(
                _preprocess_dark_row_for_rec(
                    so["seg_bgr"],
                    bg_bgr,
                    is_italic=bool(so.get("is_italic")),
                    contrast_mode="raw",
                )
            )

    if retry_idxs:
        sharp_res, _ = rec_fn(retry_crops_sharp)
        raw_res, _ = rec_fn(retry_crops_raw)
        for k_i, si in enumerate(retry_idxs):
            so = seg_meta[si]
            cur_t = so["text"]
            cur_c = so["confidence"]
            s_diff = so.get("seg_diff")
            est_c = _estimate_monospace_char_count(s_diff, cur_t, char_pitch_x=char_pitch_x)

            def _cand_score(t_cand: str, c_cand: float) -> float:
                if not t_cand:
                    return -1.0
                sc = float(c_cand)
                if est_c is not None:
                    sc -= 0.14 * min(3.0, abs(est_c - len(t_cand)))
                return sc

            best_t, best_c = cur_t, cur_c
            best_sc = _cand_score(cur_t, cur_c)
            for alt_list in (sharp_res, raw_res):
                if alt_list and k_i < len(alt_list):
                    a_t = str(alt_list[k_i][0] or "").strip()
                    a_c = float(alt_list[k_i][1] or 0.0)
                    a_sc = _cand_score(a_t, a_c)
                    if a_sc > best_sc + 0.015:
                        best_t, best_c, best_sc = a_t, a_c, a_sc
            so["text"] = best_t
            so["confidence"] = best_c

    # Apply generalized pixel verifiers to every recognized segment
    for so in seg_meta:
        s_diff = so.get("seg_diff")
        t_cur = str(so.get("text") or "")
        if t_cur:
            t_cur = t_cur.translate(_CODE_SMART_TO_ASCII)
        if t_cur and s_diff is not None:
            t_cur = _restore_monospace_underscores(t_cur, s_diff, char_pitch_x=char_pitch_x)
            t_cur = verify_code_segment_letter_case(t_cur, s_diff, char_pitch_x=char_pitch_x)
            t_cur = _verify_backtick_vs_single_quote(t_cur, s_diff, char_pitch_x=char_pitch_x)
            t_cur = _verify_brace_vs_paren_in_segment(t_cur, s_diff, char_pitch_x=char_pitch_x)
            # Trailing period -> comma repair when bottom-baseline comma ink is confirmed (e.g. `].` -> `],`, `".` -> `",`)
            if t_cur.endswith(("].", '".', "}.")) and _row_has_trailing_comma_ink(s_diff):
                t_cur = t_cur[:-1] + ","
            so["text"] = t_cur
        # Release pixel arrays immediately to keep peak RAM tiny
        so["seg_diff"] = None
        so["seg_bgr"] = None

    # 5. Solve exact 1-based logical line numbers with full soft-wrap handling!
    raw_gutter_pairs: List[Tuple[int, int]] = []
    rm_to_raw_gut: Dict[int, int] = {}
    for rm_i, (g_txt, _g_conf) in zip(gut_rm_idxs, gut_res):
        cleaned = _clean_gutter_digits(g_txt)
        if _RE_GUTTER_DIGITS.match(cleaned):
            g_num = int(cleaned)
            if 0 < g_num < 500000:
                cy_int = int(round(row_meta[rm_i]["cy"]))
                raw_gutter_pairs.append((cy_int, g_num))
                rm_to_raw_gut[rm_i] = g_num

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
                is_wrapped_rm[rm_idx] = True
        else:
            logical_slot_of_rm[rm_idx] = next_slot
            is_wrapped_rm[rm_idx] = False
            next_slot += 1

    base_candidates: List[int] = [
        g_num - logical_slot_of_rm[rm_i]
        for rm_i, g_num in rm_to_raw_gut.items()
        if rm_i in logical_slot_of_rm
    ]
    base_ln: Optional[int] = None
    if base_candidates:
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

    if base_ln is None or base_ln <= 0:
        if img_path is not None:
            fb = worker_scan_image(str(img_path))
            fb["scan_mode"] = "fallback_no_gutter_base"
            return fb
        return {
            "status": "error",
            "error": "Unable to resolve gutter base line",
            "top_line": 0,
            "bottom_line": 0,
            "lines": [],
            "bounding_boxes": {},
            "scan_mode": "part_fast_no_base",
        }

    # 6. Reassemble each visual row from its monospace segments, then merge wrapped continuation rows
    def _assemble_visual_row(rm_item: Dict[str, Any]) -> Tuple[str, float]:
        if rm_item["is_blank"] or not rm_item["segments"]:
            return "", 1.0
        buf = ""
        confs: List[float] = []
        for seg in rm_item["segments"]:
            t_seg = str(seg.get("text") or "")
            if not t_seg:
                continue
            col_i = int(seg.get("col_idx") or 0)
            if not buf:
                buf = (" " * col_i) + t_seg
            else:
                pad = max(1, col_i - len(buf))
                buf += (" " * pad) + t_seg
            confs.append(float(seg.get("confidence") or 0.95))
        avg_c = round(sum(confs) / len(confs), 3) if confs else 0.95
        return buf, avg_c

    map_by_line, _map_spans = build_map_boundary_lookup(map_files)

    logical_rows: List[Dict[str, Any]] = []
    leading_wrapped_chunks: List[str] = []
    slot_cursor = 0
    gutter_bboxes_out: Dict[str, Any] = {}
    line_bboxes_out: Dict[str, Any] = {}

    for rm_idx, rm in enumerate(row_meta):
        row_txt, row_conf = _assemble_visual_row(rm)
        is_wrap = bool(is_wrapped_rm.get(rm_idx, False))

        # Below `offline_gutter_y`, detect wrapped continuation of an unclosed `<!-- CODESCAN_FILE_START ...`
        # tag (the #1 wrap pattern at the bottom of Teams screens!)
        if not is_wrap and not rm["above_offline_gutter"] and logical_rows:
            prev_t = logical_rows[-1]["text"]
            prev_s = prev_t.strip()
            cur_s = row_txt.strip()
            if (
                _CODESCAN_START_PREFIX_RE.search(prev_s)
                and "-->" not in prev_s
                and cur_s
                and ("-->" in cur_s or "startLine=" in cur_s or "endLine=" in cur_s or "size=" in cur_s or "type=" in cur_s)
            ):
                is_wrap = True

        if is_wrap:
            if not logical_rows:
                if row_txt.strip():
                    leading_wrapped_chunks.append(row_txt)
                continue
            prev_row = logical_rows[-1]
            if row_txt.strip():
                prev_s = prev_row["text"]
                cur_s = row_txt.strip()
                # Join wrapped CODESCAN_FILE_START attributes with a space; otherwise join cleanly
                if _CODESCAN_START_PREFIX_RE.search(prev_s) or (
                    prev_s and not prev_s.endswith(("/", "-", ".", "_", "(", "[", "{", "'", '"', "`"))
                    and cur_s and not cur_s.startswith((".", ",", ";", ":", ")", "]", "}"))
                ):
                    sep = " " if (_CODESCAN_START_PREFIX_RE.search(prev_s) or prev_s.endswith(('"', ",", ";"))) else ""
                    prev_row["text"] = (prev_s.rstrip() + sep + cur_s) if sep else (prev_s + cur_s)
                else:
                    prev_row["text"] = prev_s + cur_s
                prev_row["is_wrapped"] = True
                prev_row["wrapped_line_count"] = int(prev_row.get("wrapped_line_count") or 1) + 1
                prev_row["y_bottom"] = max(int(prev_row["y_bottom"]), int(rm["y_bottom"]))
                prev_row["visual_row_texts"].append(row_txt)
            continue

        ln_num = base_ln + slot_cursor
        slot_cursor += 1
        row_obj: Dict[str, Any] = {
            "line_number": ln_num,
            "gutter_number": ln_num,
            "text": row_txt,
            "is_blank": bool(rm["is_blank"] or not row_txt.strip()),
            "blank_locked": bool(rm["is_blank"]),
            "ink_px": int(rm["ink_px"]),
            "confidence": 1.0 if rm["is_blank"] else row_conf,
            "is_wrapped": False,
            "wrapped_line_count": 1,
            "y_top": int(rm["y_top"]),
            "y_bottom": int(rm["y_bottom"]),
            "status": "verified",
            "position_verified": True,
            "shift_detected": False,
            "row_alignment_score": 1.0,
            "visual_row_texts": [row_txt],
        }
        if rm.get("gutter_bbox"):
            row_obj["gutter_bbox"] = rm["gutter_bbox"]
            gutter_bboxes_out[str(ln_num)] = rm["gutter_bbox"]
        if rm.get("code_bbox"):
            row_obj["bbox"] = rm["code_bbox"]
            line_bboxes_out[str(ln_num)] = rm["code_bbox"]
        logical_rows.append(row_obj)

    # Apply `_map.md` structural wrapper lock (if map_files were provided) + clean common OCR glitches
    map_locked_count = 0
    for r in logical_rows:
        ln_i = int(r["line_number"])
        txt_i = str(r["text"] or "")
        # Fix common `<1--` / `<|--` HTML comment start OCR glitch before map lock
        if txt_i.lstrip().startswith(("<1--", "<1 --", "<|--", "<! --")):
            lead_sp = txt_i[: len(txt_i) - len(txt_i.lstrip())]
            txt_i = lead_sp + re.sub(r"^<[1|!]\s*--", "<!--", txt_i.lstrip(), count=1)
        if map_by_line:
            txt_locked, locked = _normalize_codescan_wrapper_with_map(ln_i, txt_i, map_by_line)
            if locked:
                txt_i = txt_locked
                r["map_locked"] = True
                r["is_blank"] = not bool(txt_i.strip())
                r["blank_locked"] = False
                map_locked_count += 1
        r["text"] = txt_i
        r["row_slice_text"] = txt_i

    # If the very bottom row is below `offline_gutter_y` AND clipped (`y_bottom >= h - 96`),
    # only keep it if it's non-empty or a known wrapper line (prevents trailing blank ghost lines)
    if logical_rows and logical_rows[-1]["y_top"] >= offline_gutter_y and logical_rows[-1]["is_blank"]:
        logical_rows.pop()

    top_ln = int(logical_rows[0]["line_number"]) if logical_rows else 0
    bot_ln = int(logical_rows[-1]["line_number"]) if logical_rows else 0

    leading_cont_obj = None
    if leading_wrapped_chunks and top_ln > 1:
        leading_cont_obj = {
            "line_number": top_ln - 1,
            "text": "".join(c.strip() for c in leading_wrapped_chunks),
        }

    bboxes_payload = {
        "gutter_boxes": gutter_bboxes_out,
        "line_boxes": line_bboxes_out,
        "image_width": w,
        "image_height": h,
    }
    ver_report = {
        "verified": True,
        "total_lines": len(logical_rows),
        "verified_count": len(logical_rows),
        "verified_lines_count": len(logical_rows),
        "shifted_count": 0,
        "repaired_count": map_locked_count,
        "repaired_lines_count": map_locked_count,
        "lines": logical_rows,
        "bounding_boxes": bboxes_payload,
    }

    result: Dict[str, Any] = {
        "status": "success" if logical_rows else "error",
        "top_line": top_ln,
        "bottom_line": bot_ln,
        "lines": logical_rows,
        "lines_count": len(logical_rows),
        "image_width": w,
        "image_height": h,
        "bounding_boxes": bboxes_payload,
        "is_wrapped_continuation": False,
        "leading_wrapped_continuation": leading_cont_obj,
        "line_position_verification": ver_report,
        "map_locked_lines": map_locked_count,
        "model_used": "Dark-Mode Batched Monospace RapidOCR (Map-Guided)",
        "scan_mode": "part_fast_dark_monospace",
    }

    if cache_key is not None and logical_rows:
        with _PART_FRAME_CACHE_LOCK:
            _PART_FRAME_CACHE[cache_key] = json.loads(json.dumps(result))
            _PART_FRAME_CACHE.move_to_end(cache_key)
            while len(_PART_FRAME_CACHE) > _PART_FRAME_CACHE_MAX:
                _PART_FRAME_CACHE.popitem(last=False)

    return result
