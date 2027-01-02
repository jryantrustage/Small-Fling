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
        if one_bar_cols >= int(0.70 * n_inked) and v_span <= 5:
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

    # Horizontal dash `-` (short height in middle of row) — MUST be checked BEFORE backtick `` ` ``
    # so standalone SQL `--` comments (`h_span <= 3` at vertical mid-height) are never decoded as `` `` ``!
    if h_span <= max(3, int(round(3 * scale))) and w_span >= max(4, int(round(4 * scale))) and int(sh * 0.30) <= ymin <= int(sh * 0.68):
        return "-"

    # Backtick `` ` `` (upper-half stroke strictly in the top ~48% of the row, MUST slant down-right `\`
    # with width >= 4px so vertical narrow single quote `'` (`w <= 3px`) is NEVER misclassified as `` ` ``!)
    if h_span <= max(6, int(round(6 * scale))) and ymax <= int(sh * 0.48) and max(4, int(round(4 * scale))) <= w_span <= max(8, int(round(8 * scale))):
        ys_bt, xs_bt = np.where(sub[ymin : ymax + 1, :])
        if len(ys_bt) >= 4:
            mid_bt = 0.5 * (int(ys_bt.min()) + int(ys_bt.max()))
            top_bt = xs_bt[ys_bt <= mid_bt]
            bot_bt = xs_bt[ys_bt >= mid_bt]
            if len(top_bt) and len(bot_bt) and (float(np.mean(bot_bt)) - float(np.mean(top_bt))) >= 0.7:
                return "`"

    # Narrow punctuation `,`, `.`, `;`, `:` (NOTE: `.` and `,` sit in the lower half `ymin >= 0.48*sh`;
    # a narrow tick in the upper half `ymax <= 0.50*sh` is a single quote `'`, NEVER a period `.`!)
    if w_span <= max(5, int(round(5 * scale))) and h_span <= max(16, int(round(16 * scale))):
        crop_p = sub[ymin : ymax + 1, :]
        row_ink = crop_p.any(axis=1)
        if not row_ink.all() and h_span >= max(8, int(round(8 * scale))):
            # `;` descends further down than `:`
            return ";" if (h_span >= max(11, int(round(11 * scale))) or ymax >= int(sh * 0.78)) else ":"
        if ymin >= int(sh * 0.48):
            return "," if h_span >= max(5, int(round(5 * scale))) else "."
        return ";" if h_span >= max(11, int(round(11 * scale))) else ""

    # Angle brackets `>` and `<` (chevron pointing right/left: ~8..12px tall, ~6..10px wide,
    # top & bottom rows have ink on one side while mid row has ink exclusively on the opposite side!)
    # MUST be checked BEFORE `*` so `>` in `>=` / `=>` is never misclassified as `*`!
    if (
        max(7, int(round(7 * scale))) <= h_span <= max(13, int(round(13 * scale)))
        and max(5, int(round(5 * scale))) <= w_span <= max(11, int(round(11 * scale)))
        and int(sh * 0.14) <= ymin <= int(sh * 0.45)
        and ymax <= int(sh * 0.80)
    ):
        crop_a = sub[ymin : ymax + 1, :]
        if crop_a.any(axis=1).all():
            ah, aw = crop_a.shape
            top_ax = np.where(crop_a[: max(2, ah // 4), :])[1]
            bot_ax = np.where(crop_a[min(ah - 2, ah - max(2, ah // 4)) :, :])[1]
            mid_ax = np.where(crop_a[ah // 3 : max(ah // 3 + 1, ah - ah // 3), :])[1]
            if len(top_ax) and len(bot_ax) and len(mid_ax):
                tm, bm, mm = float(np.mean(top_ax)), float(np.mean(bot_ax)), float(np.mean(mid_ax))
                # `>`: top & bottom left, mid right, hollow left center (`crop_a[ah//2, :aw//3]` empty)
                if (
                    mm - tm >= max(2.0, 0.25 * aw)
                    and mm - bm >= max(2.0, 0.25 * aw)
                    and int(np.count_nonzero(crop_a[ah // 2, : max(1, aw // 3)])) == 0
                    and int(np.count_nonzero(crop_a[0, aw // 2 :])) == 0
                    and int(np.count_nonzero(crop_a[-1, aw // 2 :])) == 0
                ):
                    return ">"
                # `<`: top & bottom right, mid left, hollow right center
                if (
                    tm - mm >= max(2.0, 0.25 * aw)
                    and bm - mm >= max(2.0, 0.25 * aw)
                    and int(np.count_nonzero(crop_a[ah // 2, aw - max(1, aw // 3) :])) == 0
                    and int(np.count_nonzero(crop_a[0, : max(1, aw // 2)])) == 0
                    and int(np.count_nonzero(crop_a[-1, : max(1, aw // 2)])) == 0
                ):
                    return "<"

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

        # Hash `#`: two horizontal crossbars (~28%..42% & ~60%..75% height) spanning >= 65% of width,
        # plus two distinct vertical strokes at top and bottom rows (`h_span >= 12`, `w_span in 7..13`).
        if max(7, int(round(7 * scale))) <= cw <= max(13, int(round(13 * scale))) and ch >= max(12, int(round(12 * scale))):
            row_w = np.count_nonzero(crop, axis=1)
            upper_bar = int(row_w[int(ch * 0.22) : int(ch * 0.48)].max()) if ch >= 10 else 0
            lower_bar = int(row_w[int(ch * 0.54) : int(ch * 0.80)].max()) if ch >= 10 else 0
            if upper_bar >= max(5, int(cw * 0.68)) and lower_bar >= max(5, int(cw * 0.68)):
                def _h_runs(r_arr: np.ndarray) -> int:
                    cnt_r, in_r = 0, False
                    for vv in r_arr:
                        if vv and not in_r:
                            cnt_r += 1
                            in_r = True
                        elif not vv and in_r:
                            in_r = False
                    return cnt_r
                top_runs = max(_h_runs(crop[r_i, :]) for r_i in range(0, max(1, int(ch * 0.22))))
                bot_runs = max(_h_runs(crop[r_i, :]) for r_i in range(min(ch - 1, int(ch * 0.78)), ch))
                mid_runs = max(_h_runs(crop[r_i, :]) for r_i in range(int(ch * 0.42), max(int(ch * 0.42) + 1, int(ch * 0.60))))
                if top_runs == 2 and bot_runs == 2 and mid_runs == 2:
                    return "#"

        # Prefer our verified connected-component delimiter classifier for `{`, `}`, `[`, `]`, `(`, `)`
        # so standalone `);` / `]);` / `},` / `};` NEVER misclassify curved `)` as square `]`!
        # Guard width (`cw <= 9.5*scale`) so wide uppercase letters (`A`, `C`, `D`, `K`, `L`, `O`, `R`) never match delimiters.
        if cw <= max(9, int(round(9.5 * scale))):
            cc_tok = _classify_delimiter_glyph_cc(sub, scale=scale)
            if cc_tok:
                return cc_tok

        # Brackets & braces & parentheses: inspect horizontal x-profile across 5 bands (top, q1, mid, q3, bot)
        if cw > max(9, int(round(9.5 * scale))) or ch < max(14, int(round(14.0 * scale))):
            return ""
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

    # `=` (two horizontal bars with a completely blank horizontal gap in the middle)
    # NOTE: Never use a catch-all `return ">"` here, because lowercase letters (`r`, `e`, `s`, `n`, `a`, `c`)
    # share the exact same 5..12px width & 8..12px height bounding box!
    if max(5, int(round(5 * scale))) <= w_span <= max(12, int(round(12 * scale))) and max(4, int(round(4 * scale))) <= h_span <= max(12, int(round(12 * scale))):
        crop = sub[ymin : ymax + 1, :]
        row_ink = crop.any(axis=1)
        if not row_ink.all() and h_span <= max(9, int(round(9 * scale))):
            # Verify both top & bottom bars span at least 70% of width (true `=`, not `:` or `;`)
            top_w = int(np.count_nonzero(crop[0, :]))
            bot_w = int(np.count_nonzero(crop[-1, :]))
            if top_w >= max(4, int(w_span * 0.65)) and bot_w >= max(4, int(w_span * 0.65)):
                return "="
        return ""

    return ""


def _split_mixed_banner_spans(
    seg_fg: np.ndarray,
    base_sx1: int,
    char_pitch_x: float = 11.51,
) -> Optional[List[Tuple[int, int]]]:
    """
    Splits a mixed text-in-banner row (e.g. `// --------- Middleware --------- //`)
    into separate horizontal sub-spans so the pure `---`/`===` runs and `//` delimiters
    are decoded deterministically at exact monospace width while ONLY the centered label
    text goes to RapidOCR.
    """
    if seg_fg is None or seg_fg.size == 0:
        return None
    sh, sw = seg_fg.shape
    scale = char_pitch_x / 11.51
    if sw < int(round(20 * char_pitch_x)):
        return None
    xs = np.where(seg_fg.any(axis=0))[0]
    if len(xs) < 40:
        return None
    sp_gap = max(6, int(round(0.62 * char_pitch_x)))
    spans: List[Tuple[int, int]] = []
    s0 = int(xs[0])
    prev_x = s0
    for xv in xs[1:]:
        xi = int(xv)
        if xi - prev_x > sp_gap:
            spans.append((s0, prev_x))
            s0 = xi
        prev_x = xi
    spans.append((s0, prev_x))
    if not (3 <= len(spans) <= 7):
        return None
    banner_runs = 0
    for a, b in spans:
        if (b - a + 1) >= int(round(5.0 * char_pitch_x)):
            b_dec = _detect_repeated_banner_segment(seg_fg[:, a : b + 1], char_pitch_x=char_pitch_x)
            if b_dec and len(b_dec) >= 5 and set(b_dec) <= {"-", "=", "_"}:
                banner_runs += 1
    if banner_runs >= 1:
        return [(base_sx1 + a, base_sx1 + b) for a, b in spans]
    return None


def _detect_color_emoji_in_span(
    c_bgr: np.ndarray,
    c_fg: np.ndarray,
    sx1: int,
    sx2: int,
    *,
    char_pitch_x: float = 11.51,
) -> Optional[Tuple[int, int, str]]:
    """
    Detects and classifies Noto Color Emojis embedded inside Teams dark-mode string literals
    (e.g. `🔄`, `📝`, `📄`, `🌐`, `✅`, `📍`, `❌`, `⚠️`, `⏭️`) directly from their orthogonal
    HSV/RGB pixel fingerprints BEFORE RapidOCR runs, preventing OCR garbage (`A   `, `国    `,
    `*↑`, `E`, `X`, `@`) and restoring exact UTF-8 bytes!

    Checks row-level `c_bgr` to the right of the emoji for warm-orange string-literal ink so even
    VS16 emojis (`⚠️`, `⏭️`) whose 27px trailing gap exceeds `gap_thr` (splitting them into their
    own segment) are detected with 100% accuracy and zero false positives on non-string rows.
    """
    if c_bgr is None or c_fg is None or (sx2 - sx1 + 1) < int(round(0.8 * char_pitch_x)):
        return None
    scale = char_pitch_x / 11.51
    sc_area = max(0.5, scale * scale)
    # Inspect the span itself + check the full row right of sx1 for orange string ink
    row_tail_bgr = c_bgr[:, sx1:]
    row_tail_fg = c_fg[:, sx1:]
    if row_tail_bgr.size == 0 or row_tail_bgr.shape[1] < 36:
        return None
    hsv_row = cv2.cvtColor(row_tail_bgr, cv2.COLOR_BGR2HSV)
    Hr, Sr, Vr = hsv_row[:, :, 0], hsv_row[:, :, 1], hsv_row[:, :, 2]

    # Fast-exit guard: row must contain Teams dark-mode orange string-literal ink
    orange_row = row_tail_fg & (Hr >= 7) & (Hr <= 23) & (Sr >= 85) & (Sr <= 178) & (Vr >= 105) & (Vr <= 230)
    if int(np.count_nonzero(orange_row)) < int(round(28 * sc_area)):
        return None

    span_w = sx2 - sx1 + 1
    sub_fg = row_tail_fg[:, :span_w]
    H, S, V = Hr[:, :span_w], Sr[:, :span_w], Vr[:, :span_w]

    green = sub_fg & (H >= 40) & (H <= 85) & (S >= 100) & (V >= 80)
    blue = sub_fg & (H >= 92) & (H <= 135) & (S >= 95) & (V >= 80)
    red = sub_fg & ((H <= 6) | (H >= 170)) & (S >= 120) & (V >= 90)
    yellow = sub_fg & (H >= 20) & (H <= 36) & (S >= 130) & (V >= 180)
    white = sub_fg & (S <= 30) & (V >= 180)

    em_mask = green | blue | red | yellow | white
    col_cnt = em_mask.sum(axis=0)
    win_w = min(span_w, max(18, int(round(24 * scale))))
    if len(col_cnt) < max(10, int(round(10 * scale))):
        return None
    win_s = np.convolve(col_cnt, np.ones(win_w, dtype=np.int32), mode="valid")
    best_x = int(np.argmax(win_s))
    if int(win_s[best_x]) < int(round(60 * sc_area)):
        return None

    bx2 = best_x + win_w
    g_cnt = int(np.count_nonzero(green[:, best_x:bx2]))
    b_cnt = int(np.count_nonzero(blue[:, best_x:bx2]))
    r_cnt = int(np.count_nonzero(red[:, best_x:bx2]))
    y_cnt = int(np.count_nonzero(yellow[:, best_x:bx2]))
    w_cnt = int(np.count_nonzero(white[:, best_x:bx2]))

    # Must have orange string text to the right of the emoji icon on the SAME row
    if bx2 >= row_tail_bgr.shape[1] - 4 or int(np.count_nonzero(orange_row[:, bx2:])) < int(round(20 * sc_area)):
        return None

    red_box = red[:, best_x:bx2]
    row_h_em = max(1, red_box.shape[0])
    red_upper_cnt = int(np.count_nonzero(red_box[: max(1, int(row_h_em * 0.60)), :]))
    red_ys = np.where(red_box.any(axis=1))[0]
    red_v_span = int(red_ys.max() - red_ys.min() + 1) if len(red_ys) > 0 else 0
    # Android red spellcheck squiggles sit strictly along the bottom baseline (`y >= 0.72 * row_h`,
    # `red_upper_cnt == 0`, tiny vertical span) — NEVER misclassify a spellcheck underline as `📍` or `❌`!
    red_is_real_emoji = bool(
        red_upper_cnt >= int(round(30 * sc_area))
        and red_v_span >= max(6, int(round(row_h_em * 0.35)))
    )

    emoji_ch = ""
    if g_cnt >= int(round(200 * sc_area)):
        emoji_ch = "\u2705"          # ✅
    elif y_cnt >= int(round(140 * sc_area)) and w_cnt < int(round(40 * sc_area)):
        emoji_ch = "\u26a0\ufe0f"    # ⚠️
    elif red_is_real_emoji and r_cnt >= int(round(150 * sc_area)) and w_cnt < int(round(40 * sc_area)):
        emoji_ch = "\u274c"          # ❌
    elif red_is_real_emoji and int(round(50 * sc_area)) <= r_cnt < int(round(150 * sc_area)) and b_cnt < 20 and g_cnt < 20 and y_cnt < 20 and w_cnt < int(round(40 * sc_area)):
        emoji_ch = "\U0001f4cd"      # 📍
    elif b_cnt >= int(round(180 * sc_area)) and w_cnt < int(round(20 * sc_area)):
        emoji_ch = "\U0001f310"      # 🌐
    elif b_cnt >= int(round(180 * sc_area)) and w_cnt >= int(round(30 * sc_area)):
        # Distinguish ⏭️ (vertical white bar on right third, max_vrun >= 7) vs 🔄 (curved arrows, <= 5)
        exs_b = np.where(em_mask[:, best_x:bx2].any(axis=0))[0]
        if len(exs_b) > 0:
            w_box = white[:, best_x + int(exs_b.min()) : best_x + int(exs_b.max()) + 1]
            r_third = w_box[:, int(w_box.shape[1] * 0.65) :]
            max_vr = 0
            for c_i in range(r_third.shape[1]):
                vr = 0
                for vv in r_third[:, c_i]:
                    vr = (vr + 1) if vv else 0
                    if vr > max_vr:
                        max_vr = vr
            emoji_ch = "\u23ed\ufe0f" if max_vr >= max(6, int(round(7 * scale))) else "\U0001f504"
    elif w_cnt >= int(round(140 * sc_area)) and (y_cnt >= int(round(15 * sc_area)) or r_cnt >= int(round(10 * sc_area))):
        emoji_ch = "\U0001f4dd"      # 📝
    elif w_cnt >= int(round(165 * sc_area)) and y_cnt == 0 and r_cnt == 0 and b_cnt == 0 and g_cnt == 0:
        emoji_ch = "\U0001f4c4"      # 📄

    if not emoji_ch:
        return None

    exs = np.where(em_mask[:, best_x:bx2].any(axis=0))[0]
    if len(exs) == 0:
        return None
    ex1 = sx1 + best_x + int(exs.min())
    ex2 = sx1 + best_x + int(exs.max())
    return ex1, ex2, emoji_ch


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

    # Single double-quote `"` standing alone (2 upper-half vertical ticks within 1 monospace cell)
    # MUST be checked before per-component decoding so `"` is never split into two backticks `` `` ``!
    if (
        len(merged) == 2
        and span_w <= max(10, int(round(10.0 * scale)))
        and (int(ys_all.max()) - int(ys_all.min()) + 1) <= max(8, int(round(8 * scale)))
        and int(ys_all.max()) <= int(sh * 0.50)
    ):
        return '"'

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
    # Whitelist ONLY clean punctuation/comment/brace/fence patterns so we never mis-decode letters
    # (e.g. 2-letter quoted strings like `'DE',`, `'FL',`, `'IL',`, `'KY',` must NEVER decode as `.)}. ,` or `.((. ,`!).
    if "`" in decoded and decoded != "```" and not re.fullmatch(r"`[),;:\]]{0,3}", decoded):
        return ""
    if "." in decoded and decoded not in (".", "..", "..."):
        return ""
    if re.fullmatch(
        r"(?:```|---|--|<>|</>|//|/\*\*|\*/|\*|#{1,4}|=>|>=|<=|\.{1,3}|[=:;,\-\"]|`[),;:\]]{0,3}|[\[\]{}()]{1,5}[,;:]?|\}[,;\)]?\s*[\{\(\[]|[)\]}]\s*=>\s*\{)",
        decoded,
    ):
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
    # Entire ASCII fullwidth block (`0xFF01..0xFF5E`, e.g. `＃` -> `#`, `，` -> `,`, `：` -> `:`)
    **{chr(cp): chr(cp - 0xFEE0) for cp in range(0xFF01, 0xFF5F)},
    "\u201c": '"',
    "\u201d": '"',
    "\u2018": "'",
    "\u2019": "'",
    "\u2032": "`",
    "\u300c": "[",
    "\u300d": "]",
    "\u3010": "(",
    "\u3011": ")",
})


def _classify_delimiter_glyph_cc(
    cell: np.ndarray,
    scale: float = 1.0,
) -> str:
    """
    Connected-component monospace delimiter classifier distinguishing `{`, `}`, `(`, `)`, `[`, `]`.
    Isolates the largest foreground component inside the cell (eliminating 1-2px neighbor bleed)
    and separates braces (`{`/`}` have a sharp >= 1.8px center beak jumping out from straight
    upper & lower vertical stems) from parens (`(`/`)` are smooth convex arcs with <= 1.3px
    mid-to-stem delta) and square brackets (`[`/`]` have a flat vertical edge + top/bottom hooks).
    """
    if cell is None or cell.size == 0:
        return ""
    u8 = cell.astype(np.uint8)
    n_lab, labels, stats, _ = cv2.connectedComponentsWithStats(u8, connectivity=8)
    if n_lab <= 1:
        return ""
    # Pick largest non-background component that spans vertically (not a tiny neighbor speck on border)
    best_lbl = 0
    best_area = 0
    for lbl in range(1, n_lab):
        area = int(stats[lbl, cv2.CC_STAT_AREA])
        bh = int(stats[lbl, cv2.CC_STAT_HEIGHT])
        if bh >= max(10, int(round(11.0 * scale))) and area > best_area:
            best_area = area
            best_lbl = lbl
    if best_lbl == 0:
        return ""

    comp = (labels == best_lbl)
    ys = np.where(comp.any(axis=1))[0]
    xs = np.where(comp.any(axis=0))[0]
    if len(ys) < max(11, int(round(12.0 * scale))) or len(xs) < 2:
        return ""
    y_top, y_bot = int(ys.min()), int(ys.max())
    ch_h = y_bot - y_top + 1
    ch_w = int(xs.max()) - int(xs.min()) + 1
    if ch_w > max(10, int(round(10.5 * scale))):
        return ""

    sub = comp[y_top : y_bot + 1, int(xs.min()) : int(xs.max()) + 1]
    row_l: List[float] = []
    row_r: List[float] = []
    for r_i in range(ch_h):
        rxs = np.where(sub[r_i])[0]
        if len(rxs) == 0:
            row_l.append(float("nan"))
            row_r.append(float("nan"))
        else:
            row_l.append(float(rxs.min()))
            row_r.append(float(rxs.max()))

    def _med(vals: List[float]) -> Optional[float]:
        clean = [v for v in vals if not np.isnan(v)]
        return float(np.median(clean)) if clean else None

    def _min(vals: List[float]) -> Optional[float]:
        clean = [v for v in vals if not np.isnan(v)]
        return float(np.min(clean)) if clean else None

    def _max(vals: List[float]) -> Optional[float]:
        clean = [v for v in vals if not np.isnan(v)]
        return float(np.max(clean)) if clean else None

    i_t2 = max(1, int(round(0.14 * ch_h)))
    i_u1, i_u2 = max(1, int(round(0.20 * ch_h))), max(2, int(round(0.39 * ch_h)))
    i_m1, i_m2 = max(2, int(round(0.43 * ch_h))), max(3, int(round(0.60 * ch_h)))
    i_l1, i_l2 = max(3, int(round(0.62 * ch_h))), max(4, int(round(0.81 * ch_h)))
    i_b1 = min(ch_h - 1, int(round(0.84 * ch_h)))

    top_l, top_r = _min(row_l[:i_t2]), _max(row_r[:i_t2])
    up_l, up_r = _med(row_l[i_u1:i_u2]), _med(row_r[i_u1:i_u2])
    mid_l, mid_r = _min(row_l[i_m1:i_m2]), _max(row_r[i_m1:i_m2])
    lo_l, lo_r = _med(row_l[i_l1:i_l2]), _med(row_r[i_l1:i_l2])
    bot_l, bot_r = _min(row_l[i_b1:]), _max(row_r[i_b1:])
    if None in (top_l, top_r, up_l, up_r, mid_l, mid_r, lo_l, lo_r, bot_l, bot_r):
        return ""

    # 1. Braces `{` and `}`: sharp outward beak at mid-height relative to straight upper & lower stems!
    left_beak_up = up_l - mid_l
    left_beak_lo = lo_l - mid_l
    if left_beak_up >= 1.8 * scale and left_beak_lo >= 1.8 * scale and (top_r - up_l) >= 1.5 * scale:
        return "{"

    right_beak_up = mid_r - up_r
    right_beak_lo = mid_r - lo_r
    if right_beak_up >= 1.8 * scale and right_beak_lo >= 1.8 * scale and (up_r - top_l) >= 1.5 * scale:
        return "}"

    # 2. Square brackets `[` and `]`: outer vertical edge is flat ALL THE WAY from row 0 to bottom row
    #    (unlike `(`/`)` whose top/bottom tips curve away by >= 2px!) + protruding top & bottom hooks!
    body_l = [v for v in row_l[i_t2:i_b1] if not np.isnan(v)]
    body_r = [v for v in row_r[i_t2:i_b1] if not np.isnan(v)]
    if body_l and body_r:
        flat_l = (max(body_l) - min(body_l)) <= 1.0 * scale and abs(top_l - mid_l) <= 0.9 * scale and abs(bot_l - mid_l) <= 0.9 * scale
        flat_r = (max(body_r) - min(body_r)) <= 1.0 * scale and abs(mid_r - top_r) <= 0.9 * scale and abs(mid_r - bot_r) <= 0.9 * scale
        mid_med_r = _med(row_r[i_u1:i_l2])
        mid_med_l = _med(row_l[i_u1:i_l2])
        if flat_l and mid_med_r is not None and (top_r - mid_med_r) >= 1.8 * scale and (bot_r - mid_med_r) >= 1.8 * scale:
            return "["
        if flat_r and mid_med_l is not None and (mid_med_l - top_l) >= 1.8 * scale and (mid_med_l - bot_l) >= 1.8 * scale:
            return "]"

    # 3. Smooth convex parens `(` and `)`: gradual curve with NO sharp beak from stems!
    if (
        (top_l - mid_l) >= 1.8 * scale
        and (bot_l - mid_l) >= 1.8 * scale
        and left_beak_up <= 1.35 * scale
        and left_beak_lo <= 1.35 * scale
        and (mid_r - up_r) <= 1.0 * scale
    ):
        return "("

    if (
        (mid_r - top_r) >= 1.8 * scale
        and (mid_r - bot_r) >= 1.8 * scale
        and right_beak_up <= 1.35 * scale
        and right_beak_lo <= 1.35 * scale
        and (up_l - mid_l) <= 1.0 * scale
    ):
        return ")"

    return ""


def _decode_short_symbol_cluster(seg_diff: Optional[np.ndarray], char_pitch_x: float = 11.51) -> str:
    """
    Fallback geometric decoder invoked ONLY when all RapidOCR recognition passes return empty `""`
    on a compact 2-3 character symbol cluster (e.g. PowerShell `@{`, `@(`, TS `})`, `);`, `],`, `};`).
    Splits the foreground mask into character-width cells along vertical ink valleys / pitch grid
    and decodes `@` + bracket/brace/paren/semicolon/comma glyphs.
    """
    if seg_diff is None or seg_diff.size == 0 or char_pitch_x <= 1.0:
        return ""
    fg = seg_diff > 22
    ink_px = int(np.count_nonzero(fg))
    if ink_px < 25:
        return ""
    xs = np.where(fg.any(axis=0))[0]
    if len(xs) == 0:
        return ""
    x0, x1 = int(xs.min()), int(xs.max())
    w = x1 - x0 + 1
    scale = char_pitch_x / 11.51
    if w < int(round(1.25 * char_pitch_x)) or w > int(round(3.6 * char_pitch_x)):
        return ""
    sub = fg[:, x0 : x1 + 1]
    n_cells = max(2, min(3, int(round(w / max(6.0, char_pitch_x)))))
    # Locate vertical split boundaries (prefer zero-ink columns near cell boundaries)
    col_sums = sub.sum(axis=0)
    cuts = [0]
    for k in range(1, n_cells):
        ideal = int(round(k * (w / float(n_cells))))
        lo_c = max(cuts[-1] + 4, ideal - 3)
        hi_c = min(w - 4, ideal + 3)
        if hi_c >= lo_c:
            best_c = int(lo_c + np.argmin(col_sums[lo_c : hi_c + 1]))
        else:
            best_c = ideal
        cuts.append(best_c)
    cuts.append(w)

    decoded: List[str] = []
    for k in range(len(cuts) - 1):
        c1, c2 = cuts[k], cuts[k + 1]
        if c2 <= c1 + 2:
            return ""
        cell = sub[:, c1:c2]
        c_ink = int(np.count_nonzero(cell))
        if c_ink < 6:
            return ""
        # 1. Try existing single-punctuation geometric decoder first (`{`, `}`, `(`, `)`, `[`, `]`, `;`, `,`, etc.)
        g = decode_extended_code_glyphs(cell, char_pitch_x=char_pitch_x)
        if g and len(g) == 1:
            decoded.append(g)
            continue
        # 2. Detect `@` glyph: dense, tall, wide closed spiral (single large component + internal hole)
        ys_c = np.where(cell.any(axis=1))[0]
        xs_c = np.where(cell.any(axis=0))[0]
        if len(ys_c) >= max(11, int(round(12.0 * scale))) and len(xs_c) >= max(8, int(round(8.5 * scale))):
            ch_h = int(ys_c.max()) - int(ys_c.min()) + 1
            ch_w = int(xs_c.max()) - int(xs_c.min()) + 1
            fill = c_ink / float(max(1, ch_h * ch_w))
            if fill >= 0.36 and ch_w >= max(8, int(round(8.5 * scale))) and ch_h >= max(12, int(round(12.5 * scale))):
                decoded.append("@")
                continue
        return ""
    return "".join(decoded) if len(decoded) == n_cells else ""


def _recover_collapsed_inline_banner_runs(
    text: str,
    seg_diff: np.ndarray,
    seg_bgr: Optional[np.ndarray],
    bg_bgr: np.ndarray,
    rec_fn: Any,
    char_pitch_x: float = 11.51,
) -> str:
    """
    Recovers long repeated `===...===` / `---...---` / `___...___` banner runs embedded
    INSIDE a larger quoted or prefixed segment (e.g. `Write-Host "===========...===`n"`)
    whose exact character count PP-OCR CTC recognizers collapse into 2-4 garbage chars!
    Triggers ONLY when monospace pixel-width deficit is >= 5.0 chars.
    """
    if not text or seg_diff is None or seg_diff.size == 0 or char_pitch_x <= 1.0:
        return text
    sh, sw = seg_diff.shape
    scale = char_pitch_x / 11.51
    fg = seg_diff > 22
    xs_all = np.where(fg.any(axis=0))[0]
    if len(xs_all) < int(round(12 * char_pitch_x)):
        return text
    min_x, max_x = int(xs_all.min()), int(xs_all.max())

    # Scan columns for contiguous horizontal runs of pure 2-bar (`=`) or 1-bar (`-`/`_`) ink!
    col_bar_kind: List[str] = [""] * sw
    for x in range(min_x, max_x + 1):
        ys = np.where(fg[:, x])[0]
        if len(ys) == 0:
            col_bar_kind[x] = "."
            continue
        ymin, ymax = int(ys.min()), int(ys.max())
        vspan = ymax - ymin + 1
        if vspan > max(12, int(round(sh * 0.48))):
            continue
        col_v = fg[ymin : ymax + 1, x]
        runs = 0
        in_r = False
        for v in col_v:
            if v and not in_r:
                runs += 1
                in_r = True
            elif not v and in_r:
                in_r = False
        if runs == 2 and 4 <= vspan <= 11:
            col_bar_kind[x] = "="
        elif runs == 1 and vspan <= 5:
            if ymin >= int(sh * 0.68):
                col_bar_kind[x] = "_"
            elif int(sh * 0.25) <= ymin <= int(sh * 0.66):
                col_bar_kind[x] = "-"

    # Find longest contiguous runs of each bar character (tolerating 1-5px inter-character gaps)
    banner_spans: List[Tuple[int, int, str]] = []
    min_run_px = int(round(7.5 * char_pitch_x))
    for ch_b in ("=", "-", "_"):
        x = min_x
        while x <= max_x:
            if col_bar_kind[x] != ch_b:
                x += 1
                continue
            r_start = x
            last_hit = x
            x += 1
            while x <= max_x:
                if col_bar_kind[x] == ch_b:
                    last_hit = x
                    x += 1
                elif col_bar_kind[x] == "." and (x - last_hit) <= max(6, int(round(6 * scale))):
                    x += 1
                else:
                    break
            if (last_hit - r_start + 1) >= min_run_px:
                banner_spans.append((r_start, last_hit, ch_b))
    if not banner_spans:
        return text

    banner_spans.sort(key=lambda s: s[0])
    # Reconstruct segment as alternating [non-banner OCR piece] + [exact-width banner run]
    pieces: List[Tuple[int, int, str]] = []  # (x1, x2, exact_or_empty)
    cursor = min_x
    for bs, be, bch in banner_spans:
        if bs > cursor + 2:
            pieces.append((cursor, bs - 1, ""))
        est_n = max(6, int(round((be - bs + 1 + 3.0 * scale) / char_pitch_x)))
        pieces.append((bs, be, bch * est_n))
        cursor = be + 1
    if cursor <= max_x - 2:
        pieces.append((cursor, max_x, ""))

    if seg_bgr is None or rec_fn is None:
        return text

    out_parts: List[Tuple[int, str]] = []
    ocr_crops: List[np.ndarray] = []
    ocr_slots: List[int] = []
    for px1, px2, fixed_s in pieces:
        sub_fg = fg[:, px1 : px2 + 1]
        sub_xs = np.where(sub_fg.any(axis=0))[0]
        if len(sub_xs) == 0:
            continue
        ax1 = px1 + int(sub_xs.min())
        ax2 = px1 + int(sub_xs.max())
        if fixed_s:
            out_parts.append((ax1, fixed_s))
        else:
            rx1 = max(0, ax1 - 3)
            rx2 = min(seg_bgr.shape[1], ax2 + 4)
            ocr_slots.append(len(out_parts))
            out_parts.append((ax1, ""))
            ocr_crops.append(_preprocess_dark_row_for_rec(seg_bgr[:, rx1:rx2], bg_bgr))

    if ocr_crops:
        rec_out = _run_rec_width_bucketed(rec_fn, ocr_crops, max_ratio=1.6, max_batch=6)
        for idx_o, slot_i in enumerate(ocr_slots):
            if idx_o < len(rec_out):
                t_p = str(rec_out[idx_o][0] or "").strip().translate(_CODE_SMART_TO_ASCII)
                out_parts[slot_i] = (out_parts[slot_i][0], t_p)

    rebuilt = ""
    for ax1, p_txt in out_parts:
        if not p_txt:
            continue
        rel_col = max(0, int(round((ax1 - min_x) / char_pitch_x)))
        if not rebuilt:
            rebuilt = p_txt
        else:
            pad = max(0, rel_col - len(rebuilt))
            rebuilt += (" " * pad) + p_txt
    if rebuilt and len(rebuilt) >= len(text) + 4:
        return rebuilt
    return text


def _verify_brace_vs_paren_in_segment(
    text: str,
    seg_diff: np.ndarray,
    char_pitch_x: float = 11.51,
    *,
    allow_f_t_brace: bool = True,
) -> str:
    """
    Uses exact connected-component monospace glyph geometry (`_classify_delimiter_glyph_cc`)
    to fix PP-OCR's dark-mode confusion across `{`, `}`, `(`, `)`, `[`, `]` AND block-open
    `f`/`t` -> `{` (`import type t`, `import express, f`, `"devDependencies": f`, `${f`)!
    Strictly gated on monospace character-cell alignment.
    """
    if not text or seg_diff is None or seg_diff.size == 0:
        return text
    stripped = text.strip()
    check_delims = ("(", ")", "{", "}", "[", "]", "↑", "←", "→")
    has_delim = any(ch in stripped for ch in check_delims)
    has_ft_boundary = bool(
        allow_f_t_brace
        and (
            stripped.endswith((" f", " t", ",f", ",t", ":f", ":t", "(f", "(t"))
            or stripped in ("f", "t")
            or "${f" in stripped
            or "${t" in stripped
            or "(t " in stripped
            or "(f " in stripped
        )
    )
    has_bracket_glyph_cand = any(
        tok in stripped
        for tok in ("{0", "Jl", "jl", "JJ", "J)", "J]", "]l", "[l", "[1", "1)", "1,", "1;")
    )
    if not has_delim and not has_ft_boundary and not has_bracket_glyph_cand:
        return text

    fg = seg_diff > 22
    xs_all = np.where(fg.any(axis=0))[0]
    if len(xs_all) < 6:
        return text

    est_chars = _estimate_monospace_char_count(seg_diff, stripped, char_pitch_x=char_pitch_x)
    # Allow tiny cumulative pitch drift on long 70+ char lines (~0.025 chars/char)
    max_len_err = max(0.85, 0.025 * len(stripped))
    if est_chars is None or abs(est_chars - len(stripped)) >= max_len_err:
        return text

    span = float(xs_all.max() - xs_all.min() + 1)
    scale = char_pitch_x / 11.51
    if len(stripped) == 1:
        est_pitch = char_pitch_x
    else:
        end_pad = (5.8 if stripped.endswith((",", ".", ";", ":")) else 7.8) * scale
        est_pitch = (span - end_pad) / max(1, len(stripped) - 1)
        if not (0.90 * char_pitch_x <= est_pitch <= 1.10 * char_pitch_x):
            return text

    x0 = float(xs_all.min()) - (2.0 * scale if stripped.startswith(('"', "'", "`", "(", "{", "[")) else 1.2 * scale)
    out = list(stripped)
    changed = False
    n_s = len(stripped)
    for i, ch in enumerate(stripped):
        prev_c = stripped[i - 1] if i > 0 else " "
        next_c = stripped[i + 1] if i + 1 < n_s else " "
        is_ft_cand = False
        if allow_f_t_brace and ch in ("f", "t"):
            if prev_c in (" ", ",", ":", "(", "{", "$") and next_c in (" ", "", "\t"):
                is_ft_cand = True
        is_close_brace_zero = ch == "0" and prev_c == "{" and next_c in (")", ",", ";", " ", "")
        is_close_bracket_glyph = (
            ch in ("J", "j", "l", "1")
            and (
                next_c in (")", ",", ";", "]", "}", " ", "\t", "")
                or (prev_c in ("[", "]", "'", '"', "`", "J", "j") and not next_c.isalnum())
            )
            and not prev_c.isalpha()
            and not next_c.isalpha()
        )
        if ch not in check_delims and not is_ft_cand and not is_close_brace_zero and not is_close_bracket_glyph:
            continue
        cx1 = max(0, int(round(x0 + i * est_pitch - 0.8 * scale)))
        cx2 = min(fg.shape[1], int(round(x0 + (i + 1) * est_pitch + 0.8 * scale)))
        if cx2 <= cx1 + 3:
            continue
        cell = fg[:, cx1:cx2]
        tok = _classify_delimiter_glyph_cc(cell, scale=scale)
        if not tok:
            tok = _decode_single_punct_glyph(cell, fg.shape[0], scale=scale)
        if not tok:
            continue
        if is_ft_cand:
            if tok == "{":
                out[i] = "{"
                changed = True
        elif is_close_brace_zero:
            if tok == "}":
                out[i] = "}"
                changed = True
        elif is_close_bracket_glyph:
            if tok == "]":
                out[i] = "]"
                changed = True
        elif ch in ("(", "↑", "←") and tok in ("{", "["):
            out[i] = tok
            changed = True
        elif ch in (")", "→") and tok in ("}", "]"):
            out[i] = tok
            changed = True
        elif ch == "{" and tok in ("(", "["):
            out[i] = tok
            changed = True
        elif ch == "}" and tok in (")", "]"):
            out[i] = tok
            changed = True
        elif ch == "[" and tok in ("{", "("):
            out[i] = tok
            changed = True
        elif ch == "]" and tok in ("}", ")"):
            out[i] = tok
            changed = True

    joined = "".join(out)
    # Fix `${ident)` -> `${ident}` when opening `{` is present without matching `}`
    joined = re.sub(r"\$\{([A-Za-z_][A-Za-z0-9_.-]*)\)", r"${\1}", joined)
    if not changed and joined == stripped:
        return text
    leading_ws = text[: len(text) - len(text.lstrip())]
    trailing_ws = text[len(text.rstrip()) :]
    return leading_ws + joined + trailing_ws


def _verify_exclamation_vs_I(
    text: str,
    seg_diff: np.ndarray,
    *,
    char_pitch_x: float,
) -> str:
    """
    Distinguishes `!` from `I` / `l` / `|` using exact monospace cell vertical topology:
      - `!` has TWO vertically separated ink runs: a tall upper stem followed by a blank
        gap and a small bottom dot near baseline.
      - `i` has the small dot on TOP and tall stem on BOTTOM (never matches `!`).
      - `I` / `l` / `|` has a SINGLE continuous vertical stem (never matches `!`).
    Fixes `.prettierignore`/`.gitignore` (`Isrc/` -> `!src/`) and TS/JS/PS1 `!` negation.
    """
    if not text or seg_diff is None or seg_diff.size == 0:
        return text
    stripped = text.strip()
    if not any(ch in stripped for ch in ("I", "l", "|")):
        return text

    fg = seg_diff > 22
    xs_all = np.where(fg.any(axis=0))[0]
    if len(xs_all) < 4:
        return text

    est_chars = _estimate_monospace_char_count(seg_diff, stripped, char_pitch_x=char_pitch_x)
    if est_chars is None or abs(est_chars - len(stripped)) >= 0.70:
        return text

    span = float(xs_all.max() - xs_all.min() + 1)
    scale = char_pitch_x / 11.51
    if len(stripped) == 1:
        est_pitch = char_pitch_x
    else:
        end_pad = (5.8 if stripped.endswith((",", ".", ";", ":")) else 7.8) * scale
        est_pitch = (span - end_pad) / max(1, len(stripped) - 1)
        if not (0.90 * char_pitch_x <= est_pitch <= 1.10 * char_pitch_x):
            return text

    x0 = float(xs_all.min()) - (2.0 * scale if stripped.startswith(('"', "'", "`", "!", "I", "l", "|")) else 1.2 * scale)
    out = list(stripped)
    changed = False
    for i, ch in enumerate(stripped):
        if ch not in ("I", "l", "|"):
            continue
        cx1 = max(0, int(round(x0 + i * est_pitch - 0.5 * scale)))
        cx2 = min(fg.shape[1], int(round(x0 + (i + 1) * est_pitch + 0.5 * scale)))
        if cx2 <= cx1 + 2:
            continue
        cell = fg[:, cx1:cx2]
        row_has = cell.any(axis=1)
        ys = np.where(row_has)[0]
        if len(ys) < 6:
            continue
        col_has = cell.any(axis=0)
        xs_c = np.where(col_has)[0]
        if len(xs_c) == 0 or (int(xs_c.max()) - int(xs_c.min()) + 1) > max(5, int(round(5.2 * scale))):
            continue
        # Extract contiguous vertical ink runs inside this monospace cell
        runs: List[Tuple[int, int]] = []
        in_r = False
        r0 = 0
        for y_i in range(len(row_has)):
            if row_has[y_i] and not in_r:
                in_r = True
                r0 = y_i
            elif not row_has[y_i] and in_r:
                in_r = False
                runs.append((r0, y_i - 1))
        if in_r:
            runs.append((r0, len(row_has) - 1))
        if len(runs) == 2:
            top_h = runs[0][1] - runs[0][0] + 1
            bot_h = runs[1][1] - runs[1][0] + 1
            gap_h = runs[1][0] - runs[0][1] - 1
            # Upper stem is taller than lower dot, small dot at bottom, clear blank gap between them
            if top_h >= max(5, int(round(5.5 * scale))) and 1 <= bot_h <= max(4, int(round(4.0 * scale))) and gap_h >= 1 and top_h >= bot_h * 1.6:
                out[i] = "!"
                changed = True

    if not changed:
        return text
    leading_ws = text[: len(text) - len(text.lstrip())]
    trailing_ws = text[len(text.rstrip()) :]
    return leading_ws + "".join(out) + trailing_ws


def _run_rec_width_bucketed(
    rec_fn: Any,
    crops: List[np.ndarray],
    *,
    max_ratio: float = 1.60,
    max_batch: int = 6,
) -> List[Tuple[str, float]]:
    """
    Runs RapidOCR `text_recognizer` in width-sorted buckets so a single 1300px wide line
    never pads 20 short 150px lines to 1300px width (eliminating ~2.4x wasted ONNX compute).
    """
    if not crops:
        return []
    n = len(crops)
    if n <= 2:
        raw_r, _ = rec_fn(crops)
        return [(str(r[0] or ""), float(r[1] or 0.0)) for r in (raw_r or [])]

    order = sorted(range(n), key=lambda idx: int(crops[idx].shape[1]))
    results: List[Tuple[str, float]] = [("", 0.0)] * n
    cur_bucket: List[int] = []
    bucket_min_w = 0

    def _flush(b_idxs: List[int]) -> None:
        if not b_idxs:
            return
        sub_imgs = [crops[idx] for idx in b_idxs]
        raw_r, _ = rec_fn(sub_imgs)
        if raw_r:
            for k_i, orig_idx in enumerate(b_idxs):
                if k_i < len(raw_r):
                    results[orig_idx] = (str(raw_r[k_i][0] or ""), float(raw_r[k_i][1] or 0.0))

    for idx in order:
        w_c = int(crops[idx].shape[1])
        if not cur_bucket:
            cur_bucket = [idx]
            bucket_min_w = max(1, w_c)
        elif len(cur_bucket) < max_batch and w_c <= int(bucket_min_w * max_ratio):
            cur_bucket.append(idx)
        else:
            _flush(cur_bucket)
            cur_bucket = [idx]
            bucket_min_w = max(1, w_c)
    _flush(cur_bucket)
    return results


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
        fnum = int(mf.get("file_number") or mf.get("index") or 0)
        fpath = str(mf.get("full_path") or mf.get("normalized_path") or mf.get("path") or "").strip()
        if fnum > 0 and fpath and (s.startswith("#") or str(fnum) in s or Path(fpath).name.lower() in s.lower()):
            return f"### {fnum}. `{fpath}`", True
        return raw_text, False

    if role == "start_marker":
        if "codescan" in low_ns or "startline" in low_ns or "path=" in low_ns or "<!--" in low_ns or "<1--" in low_ns:
            fpath = str(mf.get("full_path") or mf.get("normalized_path") or mf.get("path") or "").strip()
            ext = str(mf.get("file_type") or mf.get("type") or Path(fpath).suffix.lower() or "")
            sz = int(mf.get("expected_bytes") or mf.get("size") or mf.get("bytes") or 0)
            lns = int(mf.get("expected_lines") or mf.get("lines") or 0)
            chars = int(mf.get("expected_chars") or mf.get("chars") or sz)
            sl = int(mf.get("start_line") or mf.get("startLine") or ln)
            el = int(mf.get("end_line") or mf.get("endLine") or 0)
            if fpath and el >= sl:
                return (
                    f'<!-- CODESCAN_FILE_START path="{fpath}" type="{ext}" size="{sz}" '
                    f'lines="{lns}" chars="{chars}" startLine="{sl}" endLine="{el}" -->'
                ), True
        return raw_text, False

    if role == "open_fence":
        from services.file_type_stitcher import _EXT_TO_CANONICAL_FENCE_LANG
        fpath = str(mf.get("full_path") or mf.get("normalized_path") or mf.get("path") or "").strip()
        ext = str(mf.get("file_type") or mf.get("type") or Path(fpath).suffix.lower() or "").lower()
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
                if use_cache:
                    map_sig = len(map_files) if map_files else 0
                    cache_key = (p_cand.name, int(st.st_size), int(st.st_mtime_ns), map_sig)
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
    baked_stamp: Optional[Dict[str, Any]] = None
    if img_path is not None:
        try:
            from services.wrap_gutter_stamp_service import read_wrap_stamp_from_png
            baked_stamp = read_wrap_stamp_from_png(img_path)
        except Exception:
            baked_stamp = None
    is_zero_gutter_wrap_frame = bool(
        geom.get("bg_gray", 255) < 68
        and h >= 500
        and (
            geom.get("has_baked_wrap_stamp")
            or (isinstance(baked_stamp, dict) and baked_stamp.get("is_zero_gutter"))
            or (not geom.get("has_gutter_column"))
        )
    )
    is_dark_editor = bool(geom.get("bg_gray", 255) < 68 and (geom.get("has_gutter_column") or is_zero_gutter_wrap_frame) and h >= 500)
    ocr = get_rapid_ocr()
    rec_fn = getattr(ocr, "text_recognizer", None) if ocr is not None else None

    if not is_dark_editor or rec_fn is None:
        if img_path is not None:
            fb = worker_scan_image(str(img_path))
            if isinstance(fb, dict):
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
    stamped_x2 = int((baked_stamp or {}).get("stamped_gutter_x2") or geom.get("gutter_right") or 0)
    raw_col0 = float((baked_stamp or {}).get("code_left_x") or geom["code_left_x"])
    x_code_start = int(geom["x_code_start"])
    if is_zero_gutter_wrap_frame and stamped_x2 > 0:
        # On 5-digit line numbers (`10000+`), the 5th gutter digit extends past `stamped_x2` (88px)
        # up to ~100px, while col-0 code starts at `raw_col0` (~111px). Guard `x_code_start` at
        # `raw_col0 - 6` so the 5th gutter digit NEVER bleeds into column 0 of the code crop!
        x_code_start = max(
            x_code_start,
            stamped_x2 + int(round(6 * scale_x)),
            int(round(raw_col0 - 6.0 * scale_x)),
        )
    gutter_right_x = int(geom.get("gutter_right") or (x_code_start - int(round(6 * scale_x))))
    # Belt-and-suspenders col-0 clamp: never let an all-indented frame shift col-0 right!
    code_col0_x = (
        float(gutter_right_x) + 14.0 * scale_x
        if (not is_zero_gutter_wrap_frame and raw_col0 > float(gutter_right_x) + 18.0 * scale_x)
        else raw_col0
    )
    x_code_end = compute_editor_code_x_end(w, x_code_start, scale_x)
    body_y1 = max(0, int(round(294 * scale_y)))
    # Android taskbar + white divider line sits at `y = h - 78` (946 on 1280x1024); keep `body_y2`
    # at `h - 81` (943) so the full 24th editor row (`y = 916..939`, 20px tall) is captured unclipped
    # instead of sliced in half at `h - 94` (930) and discarded by the partial-edge guard!
    body_y2 = min(h, h - int(round(81 * scale_y)))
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

    body_clean_roi = img_bgr[body_y1 : min(h, h - int(round(81 * scale_y))), x_code_start:x_code_end]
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
    # On baked wrap-stamp frames (`stamped_x2` ~ 88px), check the unoccluded 5th-digit gutter strip
    # between `stamped_x2 + 1` and `x_code_start - 2` (`x = 89..103`) BEFORE zeroing `diff_gut`.
    # On `+PD1` first-wrap frames that still have normal lines (`10477..10488`) above the wrapped line
    # (`10489`), those normal rows + the root row of `10489` have real digit ink in this strip while
    # the wrapped continuation rows below have ZERO ink!
    diff_stamp_edge_strip: Optional[np.ndarray] = None
    if is_zero_gutter_wrap_frame and stamped_x2 > 0:
        _st_x1 = stamped_x2 + max(1, int(round(1 * scale_x)))
        _st_x2 = x_code_start - max(1, int(round(2 * scale_x)))
        if _st_x2 > _st_x1 + 3 and _st_x2 <= w:
            _strip_slice = img_bgr[body_y1:body_y2, _st_x1:_st_x2]
            diff_stamp_edge_strip = np.max(
                np.abs(_strip_slice.astype(np.int16) - bg_bgr.reshape(1, 1, 3).astype(np.int16)),
                axis=2,
            )
            if gutter_badge_rel_y < diff_stamp_edge_strip.shape[0]:
                diff_stamp_edge_strip[gutter_badge_rel_y:, :] = 0

    if is_zero_gutter_wrap_frame:
        # Zero-gutter / baked place-stamp frame: ignore the painted left-gutter stamp completely
        diff_gut[:, :] = 0
    elif gutter_badge_rel_y < diff_gut.shape[0]:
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

    # Drop vertically half-clipped partial wrapped rows sliced right against the top/bottom viewport boundary
    # (`by2 == body_h` or `by1 == 0` with height < 13px — normal full monospace rows are 18–20px tall;
    # uppercase/body lines sitting right above the bottom taskbar divider can be 14–15px tall and MUST be kept!).
    # Without this guard, PP-OCR hallucinates `----+-++--..--` on the top 5px slice of Row 24,
    # corrupting wrapped-page overlap anchors and injecting noise into stitched mega-lines!
    _min_edge_h = int(round(13 * scale_y))
    _body_h = len(row_has_ink)
    while bands and bands[-1][1] >= (_body_h - 1) and (bands[-1][1] - bands[-1][0]) < _min_edge_h:
        _b1_e, _b2_e = bands[-1]
        _has_g_e = (not is_zero_gutter_wrap_frame) and (int(np.count_nonzero(diff_gut[_b1_e:_b2_e, :] > 22)) >= 12)
        if _has_g_e:
            break
        bands.pop()
    _top_clip_lim = int(round(6 * scale_y)) if is_zero_gutter_wrap_frame else 1
    while bands and bands[0][0] <= _top_clip_lim and (bands[0][1] - bands[0][0]) < _min_edge_h:
        _b1_e, _b2_e = bands[0]
        _has_g_e = (not is_zero_gutter_wrap_frame) and (int(np.count_nonzero(diff_gut[_b1_e:_b2_e, :] > 22)) >= 12)
        if _has_g_e:
            break
        bands.pop(0)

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
        if row_meta:
            sy1 = max(sy1, int(row_meta[-1]["y_bottom"]))
        sy2 = min(body_y2, int(round(cy + half_h + 1)))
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
                meta_item["code_right_x"] = x_code_start + ix2_all
                # Compute width of the first unbroken non-whitespace token (used for exact
                # browser soft-wrap physics below `offline_gutter_y`, e.g. long URL/template/call tokens!).
                # Narrow punctuation (`'`, `.`, `(`, `)`) inside a token leaves ~8-10px (~0.85*pitch)
                # white space to neighbors, whereas an actual space char leaves >=1.25*pitch (~15px).
                _word_gap_px = max(8, int(round(1.15 * char_pitch_x)))
                _fw_end = int(xs[0])
                for _xv in xs[1:]:
                    _xvi = int(_xv)
                    if _xvi - _fw_end > _word_gap_px:
                        break
                    _fw_end = _xvi
                meta_item["first_word_px"] = (_fw_end - int(xs[0]) + 1) + (
                    (ix1_all - col_off) if col_off == 0 else col_off
                )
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

                # Expand any mixed text-in-banner segment (`// ---- Middleware ---- //`) AND any
                # string-literal Noto Color Emoji (`🔄`, `📝`, `📄`, `🌐`, `✅`, `📍`, `❌`, `⚠️`, `⏭️`)
                # into clean pre-decoded sub-spans so RapidOCR never hallucinates emoji garbage!
                expanded_spans: List[Tuple[int, int, str]] = []
                for sx1, sx2 in seg_spans:
                    sx1_c = max(col_off, sx1)
                    sx2_c = min(c_bgr.shape[1] - 1, sx2)
                    if sx2_c < sx1_c:
                        continue
                    sub_fg_chk = c_fg[:, sx1_c : sx2_c + 1]
                    if not decode_extended_code_glyphs(sub_fg_chk, char_pitch_x=char_pitch_x):
                        em_hit = _detect_color_emoji_in_span(c_bgr, c_fg, sx1_c, sx2_c, char_pitch_x=char_pitch_x)
                        if em_hit is not None:
                            ex1, ex2, em_ch = em_hit
                            # Locate tight foreground bounds immediately left & right of emoji icon
                            l_xs = np.where(c_fg[:, sx1_c : max(sx1_c, ex1 - 1)].any(axis=0))[0]
                            r_xs = np.where(c_fg[:, min(sx2_c + 1, ex2 + 2) : sx2_c + 1].any(axis=0))[0]
                            if len(l_xs) > 0:
                                lx1 = sx1_c + int(l_xs.min())
                                lx2 = sx1_c + int(l_xs.max())
                                # If prefix is a standalone 1-char opening quote `'` or `` ` `` right before
                                # the emoji (e.g. `'⚠️ ...` or `` `📍 ... ``), decode deterministically!
                                l_pre_tok = ""
                                if (lx2 - lx1 + 1) <= max(8, int(round(8 * scale_x))):
                                    l_sub_fg = c_fg[:, lx1 : lx2 + 1]
                                    l_ys = np.where(l_sub_fg.any(axis=1))[0]
                                    if len(l_ys) > 0 and int(l_ys.max()) <= int(c_fg.shape[0] * 0.50) and (int(l_ys.max()) - int(l_ys.min()) + 1) <= max(7, int(round(7 * scale_y))):
                                        g_bt = decode_extended_code_glyphs(l_sub_fg, char_pitch_x=char_pitch_x)
                                        l_pre_tok = g_bt if g_bt in ("`", '"') else "'"
                                expanded_spans.append((lx1, lx2, l_pre_tok))
                            expanded_spans.append((ex1, ex2, f"__EMOJI__{em_ch}"))
                            if len(r_xs) > 0:
                                rx_base = min(sx2_c + 1, ex2 + 2)
                                expanded_spans.append((rx_base + int(r_xs.min()), rx_base + int(r_xs.max()), ""))
                            continue
                        banner_split = _split_mixed_banner_spans(sub_fg_chk, sx1_c, char_pitch_x=char_pitch_x)
                        if banner_split:
                            expanded_spans.extend((ba, bb, "") for ba, bb in banner_split)
                            continue
                    expanded_spans.append((sx1_c, sx2_c, ""))

                for sx1_c, sx2_c, pre_tok in expanded_spans:
                    if sx2_c < sx1_c:
                        continue
                    abs_x1 = x_code_start + sx1_c
                    col_idx = max(0, int(round((abs_x1 - code_col0_x) / max(1.0, char_pitch_x))))
                    seg_fg_slice = c_fg[:, sx1_c : sx2_c + 1]
                    is_em_seg = pre_tok.startswith("__EMOJI__")
                    if is_em_seg:
                        geom_dec = pre_tok[len("__EMOJI__") :]
                    elif pre_tok:
                        geom_dec = pre_tok
                    else:
                        geom_dec = decode_extended_code_glyphs(seg_fg_slice, char_pitch_x=char_pitch_x)

                    seg_obj: Dict[str, Any] = {
                        "rm_idx": rm_idx,
                        "col_idx": col_idx,
                        "sx1": sx1_c,
                        "sx2": sx2_c,
                        "geom_decoded": geom_dec,
                        "is_color_emoji": is_em_seg,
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
                        seg_crops.append(
                            _preprocess_dark_row_for_rec(
                                sub_bgr,
                                bg_bgr,
                                is_italic=is_it,
                                min_pad_width=220,
                            )
                        )
                        seg_meta.append(seg_obj)
                    meta_item["segments"].append(seg_obj)

        row_meta.append(meta_item)

    # Check if this is a 0-gutter wrapped continuation frame (all rows above offline_gutter_y have 0 gutter ink)
    is_full_zero_gutter_wrap = bool(is_zero_gutter_wrap_frame or len(gut_crops) == 0)
    if is_full_zero_gutter_wrap and fallback_top_line <= 0 and not (isinstance(baked_stamp, dict) and baked_stamp.get("parent_line")):
        m_fn_z = re.search(r"frame_(\d+)_(\d+)", img_path.name) if img_path is not None else None
        if m_fn_z and int(m_fn_z.group(1)) > 0:
            fallback_top_line = int(m_fn_z.group(1))
        elif img_path is not None:
            fb = worker_scan_image(str(img_path))
            if isinstance(fb, dict):
                fb["scan_mode"] = "fallback_zero_gutter_wrap"
                return fb

    # 4A. Solve exact 1-based logical line numbers FIRST from gutter crops!
    #     Fast monotonic endpoint optimization (Fix #36): when >= 6 gutter rows exist, OCR ONLY the
    #     4 boundary rows `[0, 1, -2, -1]` first. If all 4 parse cleanly AND `g0+1==g1`, `g_m2+1==g_m1`,
    #     and `(g_m1 - g0) == (N - 1)`, the sequence is 100% mathematically guaranteed consecutive (`g0 + i`),
    #     saving ~18-20 redundant ONNX gutter CRNN calls per frame with ZERO accuracy loss!
    gut_res: List[Tuple[str, float]] = []
    if gut_crops and not is_full_zero_gutter_wrap:
        _n_gut = len(gut_crops)
        _fast_gut_ok = False
        if _n_gut >= 6:
            _ep_idxs = [0, 1, _n_gut - 2, _n_gut - 1]
            _ep_res = _run_rec_width_bucketed(rec_fn, [gut_crops[i] for i in _ep_idxs], max_ratio=1.8, max_batch=4)
            _ep_nums: List[int] = []
            for _gt, _gc in _ep_res:
                _cl = _clean_gutter_digits(_gt)
                if _RE_GUTTER_DIGITS.match(_cl) and 0 < int(_cl) < 500000:
                    _ep_nums.append(int(_cl))
                else:
                    _ep_nums.append(-1)
            if (
                len(_ep_nums) == 4
                and all(v > 0 for v in _ep_nums)
                and _ep_nums[1] == _ep_nums[0] + 1
                and _ep_nums[3] == _ep_nums[2] + 1
                and (_ep_nums[3] - _ep_nums[0]) == (_n_gut - 1)
            ):
                _g_base = _ep_nums[0]
                gut_res = [(str(_g_base + i), 0.999) for i in range(_n_gut)]
                _fast_gut_ok = True
        if not _fast_gut_ok:
            gut_res = _run_rec_width_bucketed(rec_fn, gut_crops, max_ratio=1.8, max_batch=12)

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
    forced_word_wrap_rm: set = set()
    stamped_prefix_root_slot: Optional[int] = None
    next_slot = 0
    if is_full_zero_gutter_wrap:
        # Check if this stamped wrap frame is a `+PD1` first-wrap frame containing normal lines
        # (`0..k-1`) + the wrapped line root (`k`) above wrapped continuation rows (`k+1..end`),
        # detected via unoccluded 5th-digit gutter ink in `diff_stamp_edge_strip`!
        _strip_has_prefix = False
        _strip_k_root = -1
        if diff_stamp_edge_strip is not None and len(row_meta) >= 3:
            _above_idxs = [i for i, rm in enumerate(row_meta) if rm["above_offline_gutter"]]
            _strip_hits = []
            for i in _above_idxs:
                _ry1 = max(0, int(row_meta[i]["y_top"]) - body_y1)
                _ry2 = min(diff_stamp_edge_strip.shape[0], int(row_meta[i]["y_bottom"]) - body_y1)
                _s_px = int(np.count_nonzero(diff_stamp_edge_strip[_ry1:_ry2, :] > 22)) if _ry2 > _ry1 else 0
                _strip_hits.append((i, _s_px >= 8))
            if _strip_hits and _strip_hits[0][1]:
                _last_hit = -1
                for _i_h, _hit in _strip_hits:
                    if _hit:
                        _last_hit = _i_h
                    else:
                        break
                # Ensure remaining rows above offline_gutter_y after `_last_hit` have NO strip ink
                _rest_clean = all(not _hit for _i_h, _hit in _strip_hits if _i_h > _last_hit)
                if 0 <= _last_hit < len(row_meta) - 1 and _rest_clean:
                    _strip_has_prefix = True
                    _strip_k_root = _last_hit
        if _strip_has_prefix:
            stamped_prefix_root_slot = _strip_k_root
            for rm_idx, rm in enumerate(row_meta):
                if rm_idx <= _strip_k_root:
                    is_wrapped_rm[rm_idx] = False
                    logical_slot_of_rm[rm_idx] = next_slot
                    next_slot += 1
                else:
                    is_wrapped_rm[rm_idx] = True
        else:
            _zg_tail_exited = False
            for rm_idx, rm in enumerate(row_meta):
                if not rm["above_offline_gutter"]:
                    _cur_fc = int((rm.get("segments") or [{}])[0].get("col_idx", 99)) if rm.get("segments") else 99
                    _prev_rm_z = row_meta[rm_idx - 1] if rm_idx > 0 else None
                    _prev_rx_z = int(_prev_rm_z.get("code_right_x") or 0) if _prev_rm_z else 0
                    _prev_reached_z = bool(
                        _prev_rm_z is not None
                        and (not _prev_rm_z.get("is_blank"))
                        and _prev_rx_z >= (x_code_end - 24.0 * char_pitch_x)
                    )
                    _masked_by_pill_z = bool(has_wide_offline_pill and float(rm.get("cy") or 0.0) >= offline_badge_y)
                    # Only exit the wrapped line below `offline_gutter_y` if `prev_rm` actually ended short
                    # of the right margin (the wrapped line finished!) AND `cur_rm` is genuinely indented
                    # (not merely pushed right because the bottom-left `"Offline"` pill masked cols 0..3!).
                    if _zg_tail_exited or ((not _prev_reached_z) and (not _masked_by_pill_z) and _cur_fc >= 2):
                        _zg_tail_exited = True
                        is_wrapped_rm[rm_idx] = False
                        logical_slot_of_rm[rm_idx] = next_slot
                        next_slot += 1
                        continue
                is_wrapped_rm[rm_idx] = True
    else:
        for rm_idx, rm in enumerate(row_meta):
            if rm["above_offline_gutter"]:
                if rm["has_gutter_ink"]:
                    logical_slot_of_rm[rm_idx] = next_slot
                    is_wrapped_rm[rm_idx] = False
                    next_slot += 1
                else:
                    is_wrapped_rm[rm_idx] = True
            else:
                # Below `offline_gutter_y`, gutter digits can be occluded by the bottom-left cloud/offline icon.
                # A row below `offline_gutter_y` can ONLY be a soft-wrapped continuation of `prev_rm` if
                # `prev_rm` actually reached near the right viewport margin (or `cur_rm`'s first contiguous
                # token is wider than the remaining space on `prev_rm`!). Otherwise (e.g. `prev_rm` was a
                # short wrapped tail `'../../ProductConfigUtils.js';` ending at 35% width), `cur_rm` is
                # unambiguously the NEXT logical line whose gutter digits are hidden behind the cloud pill!
                prev_was_wrap = bool(rm_idx > 0 and is_wrapped_rm.get(rm_idx - 1, False))
                cur_first_col = int((rm.get("segments") or [{}])[0].get("col_idx", 99)) if rm.get("segments") else 99
                prev_rm = row_meta[rm_idx - 1] if rm_idx > 0 else None
                prev_first_col = int((prev_rm.get("segments") or [{}])[0].get("col_idx", 99)) if (prev_rm and prev_rm.get("segments")) else 99
                prev_right_x = int(prev_rm.get("code_right_x") or 0) if prev_rm else 0
                prev_reached_margin = bool(
                    prev_rm is not None
                    and (not prev_rm.get("is_blank"))
                    and prev_right_x >= (x_code_end - 22.0 * char_pitch_x)
                )
                cur_first_word_px = float(rm.get("first_word_px") or 0.0)
                # Teams Markdown editor soft-wraps ~10 monospace columns left of `x_code_end` (~1160px on 1280px).
                wrap_margin_x = float(x_code_end) - 10.0 * char_pitch_x
                prev_rem_px = max(0.0, wrap_margin_x - float(prev_right_x)) if prev_right_x > 0 else 9999.0
                _masked_by_pill_row = bool(has_wide_offline_pill and float(rm.get("cy") or 0.0) >= offline_badge_y)
                cur_word_forced_wrap = bool(
                    prev_rm is not None
                    and (not prev_rm.get("is_blank"))
                    and prev_right_x > 0
                    and cur_first_word_px >= max(6.0 * char_pitch_x, prev_rem_px - 2.0 * char_pitch_x)
                    and cur_first_col <= (6 if _masked_by_pill_row else 1)
                )
                prev_indented_full_wrap = bool(
                    prev_rm is not None
                    and (not prev_rm.get("is_blank"))
                    and (prev_first_col >= 2 or prev_was_wrap)
                    and cur_first_col <= (6 if _masked_by_pill_row else 0)
                    and prev_right_x >= (x_code_end - 26.0 * char_pitch_x)
                )
                _has_blank_row_gap = bool(
                    prev_rm is not None
                    and (not prev_rm.get("is_blank"))
                    and (float(rm.get("cy") or 0.0) - float(prev_rm.get("cy") or 0.0)) >= 1.65 * pitch_y
                )
                if ((not _has_blank_row_gap) and ((prev_was_wrap and prev_reached_margin) or prev_indented_full_wrap or cur_word_forced_wrap) and (not rm["is_blank"]) and cur_first_col <= (6 if (cur_word_forced_wrap or _masked_by_pill_row) else 1)):
                    is_wrapped_rm[rm_idx] = True
                    if cur_word_forced_wrap and not (prev_was_wrap and prev_reached_margin) and not prev_indented_full_wrap:
                        forced_word_wrap_rm.add(rm_idx)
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
    best_gutter_consensus = 0
    if is_full_zero_gutter_wrap:
        stamp_pl = int((baked_stamp or {}).get("parent_line") or 0)
        parent_ln_w = stamp_pl if stamp_pl > 0 else (int(fallback_top_line) if fallback_top_line > 0 else 0)
        if parent_ln_w > 0:
            if stamped_prefix_root_slot is not None:
                base_ln = max(1, parent_ln_w - stamped_prefix_root_slot)
            else:
                base_ln = parent_ln_w
    elif base_candidates:
        counts = Counter(base_candidates)
        best_base, best_cnt = counts.most_common(1)[0]
        best_gutter_consensus = int(best_cnt)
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
                    c_base, c_cnt = Counter(corr_bases).most_common(1)[0]
                    base_ln = int(c_base)
                    best_gutter_consensus = int(c_cnt)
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

    map_by_line, _map_spans = build_map_boundary_lookup(map_files)

    # Resolve per-row FileTypeOcrTuningConfig directly from `_map.md` `map_spans`!
    from services.file_type_ocr_tuner import get_ocr_tuning_for_file

    def _lookup_map_file_for_line(ln_q: int) -> Optional[Dict[str, Any]]:
        for sp_s, sp_e, sp_mf in _map_spans:
            if sp_s <= ln_q <= sp_e:
                return sp_mf
        return None

    rm_tuning_cfg: Dict[int, Any] = {}
    rm_map_file: Dict[int, Optional[Dict[str, Any]]] = {}
    last_resolved_mf: Optional[Dict[str, Any]] = _lookup_map_file_for_line(base_ln) if is_full_zero_gutter_wrap else None
    for rm_idx, rm in enumerate(row_meta):
        slot_i = logical_slot_of_rm.get(rm_idx)
        if slot_i is not None:
            cand_ln_t = base_ln + slot_i
            mf_t = _lookup_map_file_for_line(cand_ln_t)
            last_resolved_mf = mf_t
        else:
            mf_t = last_resolved_mf
        rm_map_file[rm_idx] = mf_t
        if mf_t is not None:
            fp_t = str(mf_t.get("full_path") or mf_t.get("normalized_path") or mf_t.get("name") or "")
            ft_t = str(mf_t.get("file_type") or Path(fp_t).suffix.lower() or "")
            rm_tuning_cfg[rm_idx] = get_ocr_tuning_for_file(fp_t, ft_t)
        else:
            rm_tuning_cfg[rm_idx] = None

    # Identify rows above `offline_gutter_y` whose logical line is a confirmed `_map.md` wrapper
    # (when gutter consensus >= 3 and row has real ink). Skipping ONNX on these removes the widest
    # `<!-- CODESCAN_FILE_START ... -->` 1336px crops & avoids wasted retries!
    map_prelocked_rm: Dict[int, str] = {}
    if map_by_line and best_gutter_consensus >= 3:
        prev_was_start_wrapper = False
        for rm_idx, rm in enumerate(row_meta):
            if rm["is_blank"]:
                prev_was_start_wrapper = False
                continue
            if is_wrapped_rm.get(rm_idx, False):
                if prev_was_start_wrapper:
                    map_prelocked_rm[rm_idx] = ""
                continue
            prev_was_start_wrapper = False
            if not rm["above_offline_gutter"]:
                continue
            slot_i = logical_slot_of_rm.get(rm_idx)
            if slot_i is None:
                continue
            cand_ln = base_ln + slot_i
            entry = map_by_line.get(cand_ln)
            if not entry:
                continue
            role = str(entry.get("_role") or "")
            mf = entry.get("_file") or {}
            fpath = str(mf.get("full_path") or mf.get("normalized_path") or mf.get("path") or "").strip()
            ext = str(mf.get("file_type") or mf.get("type") or Path(fpath).suffix.lower() or "").lower()
            fnum_pre = int(mf.get("file_number") or mf.get("index") or 0)
            if role == "heading" and fpath and fnum_pre > 0:
                map_prelocked_rm[rm_idx] = f"### {fnum_pre}. `{fpath}`"
            elif role == "start_marker" and fpath:
                sz = int(mf.get("expected_bytes") or mf.get("size") or mf.get("bytes") or 0)
                lns = int(mf.get("expected_lines") or mf.get("lines") or 0)
                chars = int(mf.get("expected_chars") or mf.get("chars") or sz)
                sl = int(mf.get("start_line") or mf.get("startLine") or cand_ln)
                el = int(mf.get("end_line") or mf.get("endLine") or 0)
                if el >= sl:
                    map_prelocked_rm[rm_idx] = (
                        f'<!-- CODESCAN_FILE_START path="{fpath}" type="{ext}" size="{sz}" '
                        f'lines="{lns}" chars="{chars}" startLine="{sl}" endLine="{el}" -->'
                    )
                    prev_was_start_wrapper = True
            elif role == "open_fence":
                from services.file_type_stitcher import _EXT_TO_CANONICAL_FENCE_LANG
                canon_lang = _EXT_TO_CANONICAL_FENCE_LANG.get(ext, ext.lstrip("."))
                map_prelocked_rm[rm_idx] = f"```{canon_lang}"
            elif role == "close_fence":
                map_prelocked_rm[rm_idx] = "```"
            elif role == "end_marker":
                map_prelocked_rm[rm_idx] = "<!-- CODESCAN_FILE_END -->"

    # 4B. Execute width-bucketed batched ONNX recognition ONLY on non-prelocked code segments!
    active_seg_indices: List[int] = []
    active_seg_crops: List[np.ndarray] = []
    for si, so in enumerate(seg_meta):
        rm_i = int(so.get("rm_idx", -1))
        if rm_i in map_prelocked_rm:
            so["text"] = map_prelocked_rm[rm_i] if (row_meta[rm_i]["segments"] and row_meta[rm_i]["segments"][0] is so) else ""
            so["confidence"] = 0.999
            so["seg_diff"] = None
            so["seg_bgr"] = None
            continue
        active_seg_indices.append(si)
        active_seg_crops.append(seg_crops[si])

    seg_res_active: List[Tuple[str, float]] = (
        _run_rec_width_bucketed(rec_fn, active_seg_crops, max_ratio=1.60, max_batch=12)
        if active_seg_crops
        else []
    )

    # Attach first-pass recognition results & identify low-confidence or monospace-width-mismatched retries
    retry_idxs: List[int] = []
    retry_crops_sharp: List[np.ndarray] = []

    for pos_i, si in enumerate(active_seg_indices):
        s_txt, s_conf = seg_res_active[pos_i] if pos_i < len(seg_res_active) else ("", 0.0)
        so = seg_meta[si]
        so["text"] = s_txt.strip()
        so["confidence"] = s_conf

    # Detect 16-byte Fiddler/xxd hexdump wrap frames (e.g. `00000b30: D1 69 22 52 ...  .i\"R...`):
    # the right-hand ASCII preview column is 100% deterministically regenerated from the 16 hex bytes
    # by `_repair_embedded_hexdump_json_line`, so skipping multi-contrast / token-split retries on
    # non-hex ASCII preview segments yields a 5-6x speedup with ZERO accuracy loss!
    _hex_row_re = re.compile(r"[0-9a-fA-FOolISZG]{7,8}:\s*[0-9A-Fa-fOolISZG]{2}\s+[0-9A-Fa-fOolISZG]{2}")
    _hex_run_re = re.compile(r"(?:^|\s)[0-9A-Fa-fOolISZG]{2}(?:\s+[0-9A-Fa-fOolISZG]{2}){2,}(?:\s|$)")
    _is_hexdump_frame = sum(1 for si in active_seg_indices if _hex_row_re.search(seg_meta[si]["text"])) >= 4
    _hexdump_skip_retry_sis: set = set()

    for pos_i, si in enumerate(active_seg_indices):
        so = seg_meta[si]
        s_clean = so["text"]
        s_conf = so["confidence"]
        if _is_hexdump_frame and s_clean and (not _hex_row_re.search(s_clean)) and (not _hex_run_re.search(s_clean)):
            _hexdump_skip_retry_sis.add(si)
            continue
        est_c = _estimate_monospace_char_count(so.get("seg_diff"), s_clean, char_pitch_x=char_pitch_x)
        delta_w = abs(est_c - len(s_clean)) if est_c is not None else 0.0
        # Trigger speculative multi-contrast retry only on genuinely low-confidence or >=1.15-char width-drifted
        # segments; any subtle sub-char mismatch is caught with 0 wasted work by `_map.md`-guided closed-loop re-OCR!
        width_mismatch = bool(est_c is not None and (delta_w >= (1.60 if _is_hexdump_frame else 0.90) or (s_conf < 0.90 and delta_w >= (1.20 if _is_hexdump_frame else 0.65))))
        rm_i_retry = int(so.get("rm_idx", -1))
        in_map_file_body = (not map_by_line) or (rm_map_file.get(rm_i_retry) is not None)
        # Skip speculative full-width Pass-2/Pass-3 retries on wide unbroken Base64/PEM/token rows
        # (`>=62` chars, `<=2` spaces, width-drifted) that go straight into 4C chunked recovery anyway!
        _going_to_4c_chunk = bool(
            est_c is not None
            and est_c >= 62.0
            and abs(est_c - len(s_clean)) >= 0.70
            and s_clean.count(" ") <= 2
            and '\\"' not in s_clean
            and '":' not in s_clean
        )
        needs_retry = bool(
            in_map_file_body
            and (not _going_to_4c_chunk)
            and (s_conf < (0.80 if _is_hexdump_frame else 0.85) or width_mismatch or not s_clean)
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
                    min_pad_width=220,
                )
            )

    if retry_idxs:
        sharp_res = _run_rec_width_bucketed(rec_fn, retry_crops_sharp, max_ratio=1.60, max_batch=12)
        raw_retry_idxs: List[int] = []
        raw_retry_crops: List[np.ndarray] = []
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
            if sharp_res and k_i < len(sharp_res):
                a_t = str(sharp_res[k_i][0] or "").strip()
                a_c = float(sharp_res[k_i][1] or 0.0)
                a_sc = _cand_score(a_t, a_c)
                if a_sc > best_sc + 0.015:
                    best_t, best_c, best_sc = a_t, a_c, a_sc
            so["text"] = best_t
            so["confidence"] = best_c

            # Only escalate to `raw` contrast retry if `sharp` still didn't produce a confident width match!
            # On 16-byte hexdump frames, skip the 3rd (`raw`) ONNX pass since `_hex_fix` + `sharp` already covers hex digits.
            still_bad = bool(
                (not _is_hexdump_frame)
                and (
                    best_c < 0.86
                    or not best_t
                    or (est_c is not None and abs(est_c - len(best_t)) >= 1.10)
                )
            )
            if still_bad and so.get("seg_bgr") is not None:
                raw_retry_idxs.append(si)
                raw_retry_crops.append(
                    _preprocess_dark_row_for_rec(
                        so["seg_bgr"],
                        bg_bgr,
                        is_italic=bool(so.get("is_italic")),
                        contrast_mode="raw",
                    )
                )

        if raw_retry_idxs:
            raw_res = _run_rec_width_bucketed(rec_fn, raw_retry_crops, max_ratio=1.60, max_batch=6)
            for k_i, si in enumerate(raw_retry_idxs):
                so = seg_meta[si]
                cur_t, cur_c = so["text"], so["confidence"]
                s_diff = so.get("seg_diff")
                est_c = _estimate_monospace_char_count(s_diff, cur_t, char_pitch_x=char_pitch_x)

                def _cand_score2(t_cand: str, c_cand: float) -> float:
                    if not t_cand:
                        return -1.0
                    sc = float(c_cand)
                    if est_c is not None:
                        sc -= 0.14 * min(3.0, abs(est_c - len(t_cand)))
                    return sc

                if raw_res and k_i < len(raw_res):
                    a_t = str(raw_res[k_i][0] or "").strip()
                    a_c = float(raw_res[k_i][1] or 0.0)
                    if _cand_score2(a_t, a_c) > _cand_score2(cur_t, cur_c) + 0.015:
                        so["text"] = a_t
                        so["confidence"] = a_c

    # 4B-bis. Short symbol-heavy multi-token recovery (e.g. `) => {` collapsed to `"`, or `>= 2) {`
    # collapsed to `)` by PP-OCRv4 CTC): when a short segment (`3.0 <= est_c <= 24.0`) has a huge
    # width deficit (`est_c - len(text) >= 2.2`) and contains internal single-space word gaps,
    # split into individual word tokens, decode pure symbols deterministically, and OCR the rest!
    tok_split_jobs: List[Tuple[int, float, List[Tuple[int, int, str, Optional[int]]]]] = []
    tok_split_crops: List[np.ndarray] = []
    for si in active_seg_indices:
        if si in _hexdump_skip_retry_sis:
            continue
        so = seg_meta[si]
        s_bgr = so.get("seg_bgr")
        s_diff = so.get("seg_diff")
        cur_t = str(so.get("text") or "")
        if s_bgr is None or s_diff is None:
            continue
        est_c = _estimate_monospace_char_count(s_diff, cur_t or "a", char_pitch_x=char_pitch_x)
        if est_c is None or not (3.0 <= est_c <= 24.0) or (est_c - len(cur_t)) < 2.2:
            continue
        fg_s = s_diff > 22
        xs_s = np.where(fg_s.any(axis=0))[0]
        if len(xs_s) < int(round(2.5 * char_pitch_x)):
            continue
        w_gap_t = max(7, int(round(0.72 * char_pitch_x)))
        w_spans: List[Tuple[int, int]] = []
        ws0 = int(xs_s[0])
        wpx = ws0
        for xv_w in xs_s[1:]:
            xi_w = int(xv_w)
            if xi_w - wpx > w_gap_t:
                w_spans.append((ws0, wpx))
                ws0 = xi_w
            wpx = xi_w
        w_spans.append((ws0, wpx))
        if not (2 <= len(w_spans) <= 6):
            continue
        job_parts: List[Tuple[int, int, str, Optional[int]]] = []
        for wa_x, wb_x in w_spans:
            g_tok = decode_extended_code_glyphs(fg_s[:, wa_x : wb_x + 1], char_pitch_x=char_pitch_x)
            if g_tok:
                job_parts.append((wa_x, wb_x, g_tok, None))
            else:
                crop_idx_t = len(tok_split_crops)
                rx_a = max(0, wa_x - 6)
                rx_b = min(s_bgr.shape[1], wb_x + 7)
                tok_split_crops.append(
                    _preprocess_dark_row_for_rec(s_bgr[:, rx_a:rx_b], bg_bgr, is_italic=bool(so.get("is_italic")), contrast_mode="default")
                )
                tok_split_crops.append(
                    _preprocess_dark_row_for_rec(s_bgr[:, rx_a:rx_b], bg_bgr, is_italic=bool(so.get("is_italic")), contrast_mode="sharp")
                )
                job_parts.append((wa_x, wb_x, "", crop_idx_t))
        tok_split_jobs.append((si, float(est_c), job_parts))

    if tok_split_jobs:
        tok_split_res = _run_rec_width_bucketed(rec_fn, tok_split_crops, max_ratio=1.8, max_batch=12) if tok_split_crops else []
        for si, est_c, job_parts in tok_split_jobs:
            so = seg_meta[si]
            cur_t = str(so.get("text") or "")
            built: List[str] = []
            prev_end_x: Optional[int] = None
            for wa_x, wb_x, g_tok, c_idx in job_parts:
                t_piece = g_tok
                if not t_piece and c_idx is not None and c_idx < len(tok_split_res):
                    w_est_tok = max(1.0, (wb_x - wa_x + 1) / max(1.0, char_pitch_x))
                    cand_a = (str(tok_split_res[c_idx][0] or "").strip(), float(tok_split_res[c_idx][1] or 0.0))
                    cand_b = (
                        (str(tok_split_res[c_idx + 1][0] or "").strip(), float(tok_split_res[c_idx + 1][1] or 0.0))
                        if (c_idx + 1) < len(tok_split_res)
                        else ("", 0.0)
                    )
                    best_p = max(
                        [cand_a, cand_b],
                        key=lambda kv: (-9.0 if not kv[0] else kv[1] - 0.30 * abs(w_est_tok - len(kv[0]))),
                    )
                    t_piece = best_p[0]
                if not t_piece:
                    continue
                if prev_end_x is not None:
                    n_sp = max(1, int(round((wa_x - prev_end_x) / max(1.0, char_pitch_x) - 0.35)))
                    built.append(" " * min(4, n_sp))
                built.append(t_piece)
                prev_end_x = wb_x
            joined_tok = "".join(built).strip()
            if joined_tok and abs(est_c - len(joined_tok)) + 0.5 < abs(est_c - len(cur_t)):
                so["text"] = joined_tok
                so["confidence"] = max(float(so.get("confidence") or 0.0), 0.90)

    # 4C. Wide-segment chunked monospace recovery: when a single unbroken wide segment (`>= 62` chars,
    # e.g. 97-char PEM/Base64/JWT/long-URL wrapped rows) still has a monospace width deficit `>= 0.85`
    # chars after sharp/raw retries (PP-OCRv4 CTC drops on >750px wide crops), split the segment crop
    # at clean monospace character boundaries into ~30-char chunks and re-recognize in one batch!
    chunk_seg_jobs: List[Tuple[int, float, List[Tuple[int, int]]]] = []
    chunk_crops_batch: List[np.ndarray] = []
    for si in active_seg_indices:
        if si in _hexdump_skip_retry_sis:
            continue
        so = seg_meta[si]
        s_bgr = so.get("seg_bgr")
        s_diff = so.get("seg_diff")
        cur_t = str(so.get("text") or "")
        if s_bgr is None or s_diff is None or not cur_t:
            continue
        # Restrict 3-contrast chunked recovery strictly to dense unbroken Base64/PEM/JWT/token rows
        # (<= 2 spaces and NOT escaped JSON payloads containing `\"` or `":`), where PP-OCRv4 CTC
        # drops 1-2 chars on >750px wide crops; escaped JSON rows run 6x faster via normal 4A/4B!
        if cur_t.count(" ") > 2 or '\\"' in cur_t or '":' in cur_t:
            continue
        est_c = _estimate_monospace_char_count(s_diff, cur_t, char_pitch_x=char_pitch_x)
        if est_c is None or est_c < 62.0 or abs(est_c - len(cur_t)) < 0.70:
            continue
        col_ink = np.count_nonzero(s_diff > 22, axis=0)
        ink_xs = np.where(col_ink > 0)[0]
        if len(ink_xs) < int(round(58.0 * char_pitch_x)):
            continue
        x_lo, x_hi = int(ink_xs[0]), int(ink_xs[-1]) + 1
        n_chars_est = max(62, int(round(est_c)))
        n_chunks = max(2, min(4, int(round(n_chars_est / 24.0))))
        chars_per_chunk = n_chars_est / float(n_chunks)
        eff_pitch = (x_hi - x_lo) / float(n_chars_est)
        if not (0.85 * char_pitch_x <= eff_pitch <= 1.15 * char_pitch_x):
            continue
        cuts = [max(0, x_lo - 3)]
        for ci in range(1, n_chunks):
            # Snap cut strictly to an INTEGER monospace character boundary so we NEVER slice through a glyph!
            cut_char_idx = int(round(ci * chars_per_chunk))
            target_x = int(round((x_lo - 1.0) + cut_char_idx * eff_pitch))
            win_a = max(cuts[-1] + 20, target_x - 4)
            win_b = min(s_bgr.shape[1] - 20, target_x + 5)
            if win_b <= win_a:
                cuts = []
                break
            best_cut = win_a + int(np.argmin(col_ink[win_a:win_b]))
            cuts.append(best_cut)
        if len(cuts) != n_chunks:
            continue
        cuts.append(min(s_bgr.shape[1], x_hi + 4))
        spans_c = [(cuts[ci], cuts[ci + 1]) for ci in range(n_chunks)]
        start_idx_b = len(chunk_crops_batch)
        # Fix #37: Run ONLY `"default"` contrast across chunks first (3x fewer CRNN calls on Base64/PEM
        # wrap frames!), then batch-retry `"sharp"` ONLY on individual deficient chunks (`abs(est-len)>=0.55` or `conf<0.88`).
        for ca, cb in spans_c:
            chunk_crops_batch.append(
                _preprocess_dark_row_for_rec(
                    s_bgr[:, ca:cb],
                    bg_bgr,
                    is_italic=bool(so.get("is_italic")),
                    contrast_mode="default",
                )
            )
        chunk_seg_jobs.append((si, float(est_c), [(start_idx_b + ci, cb - ca, ca, cb) for ci, (ca, cb) in enumerate(spans_c)]))

    if chunk_crops_batch:
        chunk_res = _run_rec_width_bucketed(rec_fn, chunk_crops_batch, max_ratio=1.60, max_batch=12)
        # Identify ONLY the individual chunks that need a `"sharp"` contrast retry
        sharp_retry_jobs: List[Tuple[int, int, int, int, Optional[float]]] = []
        sharp_retry_crops: List[np.ndarray] = []
        chunk_best: Dict[int, Tuple[str, float]] = {}
        chunk_sub_est: Dict[int, Optional[float]] = {}
        for si, est_c, idx_spans in chunk_seg_jobs:
            so = seg_meta[si]
            s_diff = so.get("seg_diff")
            s_bgr = so.get("seg_bgr")
            for b_i, _w_c, ca, cb in idx_spans:
                t0_c = str(chunk_res[b_i][0] or "").strip() if b_i < len(chunk_res) else ""
                c0_c = float(chunk_res[b_i][1] or 0.0) if b_i < len(chunk_res) else 0.0
                chunk_best[b_i] = (t0_c, c0_c)
                sub_est = _estimate_monospace_char_count(s_diff[:, ca:cb], t0_c or "a", char_pitch_x=char_pitch_x) if s_diff is not None else None
                chunk_sub_est[b_i] = sub_est
                if s_bgr is not None and (not t0_c or c0_c < 0.88 or (sub_est is not None and abs(sub_est - len(t0_c)) >= 0.55)):
                    sharp_retry_jobs.append((b_i, si, ca, cb, sub_est))
                    sharp_retry_crops.append(
                        _preprocess_dark_row_for_rec(
                            s_bgr[:, ca:cb],
                            bg_bgr,
                            is_italic=bool(so.get("is_italic")),
                            contrast_mode="sharp",
                        )
                    )
        if sharp_retry_crops:
            sharp_c_res = _run_rec_width_bucketed(rec_fn, sharp_retry_crops, max_ratio=1.60, max_batch=12)
            for j_s, (b_i, _si_s, _ca_s, _cb_s, sub_est) in enumerate(sharp_retry_jobs):
                if j_s >= len(sharp_c_res):
                    continue
                t1_c = str(sharp_c_res[j_s][0] or "").strip()
                c1_c = float(sharp_c_res[j_s][1] or 0.0)
                t0_c, c0_c = chunk_best[b_i]
                def _ch_sc(t_v: str, c_v: float, se_v: Optional[float] = sub_est) -> float:
                    if not t_v:
                        return -9.0
                    sc_v = c_v
                    if se_v is not None:
                        sc_v -= 0.35 * min(3.0, abs(se_v - len(t_v)))
                    return sc_v
                if _ch_sc(t1_c, c1_c) > _ch_sc(t0_c, c0_c) + 0.01:
                    chunk_best[b_i] = (t1_c, c1_c)

        for si, est_c, idx_spans in chunk_seg_jobs:
            so = seg_meta[si]
            cur_t = str(so.get("text") or "")
            s_diff = so.get("seg_diff")
            s_bgr = so.get("seg_bgr")
            parts_t: List[str] = []
            confs_t: List[float] = []
            for b_i, _w_c, ca, cb in idx_spans:
                best_ct, best_cc = chunk_best.get(b_i, ("", 0.0))
                sub_est = chunk_sub_est.get(b_i)
                # If a ~24-char chunk STILL dropped >=1 char (e.g. `ii` CTC collapse inside dense Base64),
                # bisect JUST that deficient chunk at an integer monospace boundary (~12 chars each)!
                if (
                    sub_est is not None
                    and (sub_est - len(best_ct)) >= 0.65
                    and s_bgr is not None
                    and s_diff is not None
                    and (cb - ca) >= int(round(14.0 * char_pitch_x))
                ):
                    sub_ink = np.count_nonzero(s_diff[:, ca:cb] > 22, axis=0)
                    sub_ixs = np.where(sub_ink > 0)[0]
                    if len(sub_ixs) >= int(round(12.0 * char_pitch_x)):
                        sx_lo, sx_hi = int(sub_ixs[0]), int(sub_ixs[-1]) + 1
                        n_sub_ch = max(12, int(round(sub_est)))
                        sub_p = (sx_hi - sx_lo) / float(n_sub_ch)
                        mid_t = int(round((sx_lo - 1.0) + (n_sub_ch // 2) * sub_p))
                        wa = max(sx_lo + 12, mid_t - 4)
                        wb = min(sx_hi - 12, mid_t + 5)
                        if wb > wa:
                            m_cut = ca + wa + int(np.argmin(sub_ink[wa:wb]))
                            bi_crops = [
                                _preprocess_dark_row_for_rec(s_bgr[:, ca:m_cut], bg_bgr, is_italic=bool(so.get("is_italic")), contrast_mode="default"),
                                _preprocess_dark_row_for_rec(s_bgr[:, m_cut:cb], bg_bgr, is_italic=bool(so.get("is_italic")), contrast_mode="default"),
                            ]
                            bi_res = _run_rec_width_bucketed(rec_fn, bi_crops, max_ratio=1.60, max_batch=4)
                            if len(bi_res) == 2:
                                bi_t = str(bi_res[0][0] or "").strip() + str(bi_res[1][0] or "").strip()
                                bi_c = 0.5 * (float(bi_res[0][1] or 0.0) + float(bi_res[1][1] or 0.0))
                                if bi_t and abs(sub_est - len(bi_t)) + 0.15 < abs(sub_est - len(best_ct)):
                                    best_ct, best_cc = bi_t, bi_c
                parts_t.append(best_ct)
                confs_t.append(best_cc)
            joined_t = "".join(parts_t)
            if joined_t and abs(est_c - len(joined_t)) + 0.10 < abs(est_c - len(cur_t)):
                so["text"] = joined_t
                if confs_t:
                    so["confidence"] = round(sum(confs_t) / len(confs_t), 3)

    # Apply file-type-driven pixel verifiers to every recognized segment
    for so in seg_meta:
        s_diff = so.get("seg_diff")
        t_cur = str(so.get("text") or "")
        if not t_cur and s_diff is not None:
            sc_fallback = _decode_short_symbol_cluster(s_diff, char_pitch_x=char_pitch_x)
            if sc_fallback:
                t_cur = sc_fallback
                so["text"] = t_cur
                so["confidence"] = 0.96
        rm_i_s = int(so.get("rm_idx", -1))
        t_cfg = rm_tuning_cfg.get(rm_i_s)
        if t_cur:
            t_cur = t_cur.translate(_CODE_SMART_TO_ASCII)
            if "http" in t_cur:
                t_cur = re.sub(r"\b(https?):\s*/\s*/", r"\1://", t_cur)
        if t_cur and s_diff is not None:
            if t_cfg is None or t_cfg.verify_underscores:
                t_cur = _restore_monospace_underscores(t_cur, s_diff, char_pitch_x=char_pitch_x)
            if t_cfg is None or t_cfg.verify_letter_case:
                t_cur = verify_code_segment_letter_case(t_cur, s_diff, char_pitch_x=char_pitch_x)
            if t_cfg is None or t_cfg.verify_exclamation_vs_I:
                t_cur = _verify_exclamation_vs_I(t_cur, s_diff, char_pitch_x=char_pitch_x)
            if t_cfg is None or t_cfg.verify_backticks_vs_quotes:
                t_cur = _verify_backtick_vs_single_quote(t_cur, s_diff, char_pitch_x=char_pitch_x)
            if t_cfg is None or t_cfg.verify_delimiters_cc:
                t_cur = _verify_brace_vs_paren_in_segment(
                    t_cur,
                    s_diff,
                    char_pitch_x=char_pitch_x,
                    allow_f_t_brace=(True if t_cfg is None else bool(t_cfg.verify_brace_from_f_t)),
                )
            # Trailing period -> comma repair when bottom-baseline comma ink is confirmed (e.g. `].`, `".`, `}.`, `true.`, `120.`, or `error.` inside an open `(` call)
            if (
                (t_cfg is None or t_cfg.verify_trailing_comma_vs_period)
                and t_cur.endswith(".")
                and (
                    re.search(r'(?:[\]"}0-9]|true|false|null)\.$', t_cur)
                    or (t_cur.count("(") > t_cur.count(")") and re.search(r"[A-Za-z0-9_$]\.$", t_cur))
                )
                and _row_has_trailing_comma_ink(s_diff)
            ):
                t_cur = t_cur[:-1] + ","
            est_m_chars = _estimate_monospace_char_count(s_diff, t_cur, char_pitch_x=char_pitch_x)
            # Recover pure repeated symbol banners (`####...####`, `****...****`, `====...====`, `----...----`),
            # including PP-OCRv4 CJK star hallucinations (`*★☆大夫天太`) for long `****...****` comment dividers!
            _is_cjk_star_banner = bool(
                len(t_cur) >= 6
                and set(t_cur) <= set("*★☆大夫天太 ")
                and sum(1 for c in t_cur if c in "*★☆大夫天太") >= max(5, int(0.8 * len(t_cur)))
                and any(c in "★☆大夫天太" for c in t_cur)
            )
            if _is_cjk_star_banner and est_m_chars is not None and est_m_chars >= 6.0:
                t_cur = "*" * int(round(est_m_chars))
                est_m_chars = float(len(t_cur))
            elif (
                est_m_chars is not None
                and len(t_cur) >= 5
                and len(set(t_cur)) == 1
                and t_cur[0] in "#*-=_"
                and abs(est_m_chars - len(t_cur)) >= 1.5
            ):
                t_cur = t_cur[0] * max(len(t_cur), int(round(est_m_chars)))
                est_m_chars = float(len(t_cur))
            # Recover inline repeated horizontal banners (`===...===` / `---...---`) collapsed by CTC inside quotes/strings!
            if est_m_chars is not None and (est_m_chars - len(t_cur)) >= 5.0 and so.get("seg_bgr") is not None:
                t_ban = _recover_collapsed_inline_banner_runs(
                    t_cur,
                    s_diff,
                    so.get("seg_bgr"),
                    bg_bgr,
                    rec_fn,
                    char_pitch_x=char_pitch_x,
                )
                if t_ban and t_ban != t_cur:
                    t_cur = t_ban
                    est_m_chars = _estimate_monospace_char_count(s_diff, t_cur, char_pitch_x=char_pitch_x)
            # Monospace width-verified single-space recovery (`if (x){` -> `if (x) {`, `}else` -> `} else`, `:{` -> `: {`, `try{` -> `try {`, `param(` -> `param (`, `EXISTS(` -> `EXISTS (`, `VALUES(` -> `VALUES (`)
            if est_m_chars is not None and (est_m_chars - len(t_cur)) >= 0.70:
                t_sp = t_cur
                for pat_old, pat_new in (
                    ("){", ") {"),
                    ("}else", "} else"),
                    ("',(", "', ("),
                    ("try{", "try {"),
                    (":{", ": {"),
                    ("param(", "param ("),
                    ("EXISTS(", "EXISTS ("),
                    ("VALUES(", "VALUES ("),
                    ('" ="', '" = "'),
                ):
                    if pat_old in t_sp and (est_m_chars - len(t_sp)) >= 0.70:
                        t_sp = t_sp.replace(pat_old, pat_new, 1)
                if t_sp != t_cur:
                    t_cur = t_sp
            # Monospace width-verified CTC repeated-zero & Markdown heading `#` recovery
            # (`"coverage": 1000,` -> `10000,`; `"fieldLabel": "# Section 1"` -> `"## Section 1"`; `N'## ` -> `N'### `)
            if est_m_chars is not None and 0.85 <= (est_m_chars - len(t_cur)) <= 2.35:
                m_zrun = re.search(r'(:\s*[1-9]\d*)(0{3,})(,?)$', t_cur)
                if m_zrun:
                    n_add_z = max(1, min(2, int(round(est_m_chars - len(t_cur)))))
                    t_cur = t_cur[: m_zrun.end(2)] + ("0" * n_add_z) + m_zrun.group(3)
                else:
                    m_hrun = re.search(r"""(["'])(#{1,4})(\s+[A-Z])""", t_cur)
                    if m_hrun:
                        n_add_h = max(1, min(2, int(round(est_m_chars - len(t_cur)))))
                        t_cur = t_cur[: m_hrun.end(2)] + ("#" * n_add_h) + t_cur[m_hrun.end(2) :]
            # Collapse RapidOCR doubled opening quote on JSON property segments (`"description": ""Diabetes` -> `"description": "Diabetes`)
            # BEFORE `_assemble_visual_row` computes `pad = max(1, col_i - len(buf))`, preserving exact multi-space internal gaps!
            if '""' in t_cur and re.match(r'^"[A-Za-z0-9_$-]+"\s*:\s*""[^",\s]', t_cur):
                t_cur = re.sub(r'^("[A-Za-z0-9_$-]+"\s*:\s*)""([^",\s])', r'\1"\2', t_cur, count=1)
            so["text"] = t_cur
            so["est_monospace_chars"] = est_m_chars
        # Release pixel arrays immediately to keep peak RAM tiny
        so["seg_diff"] = None
        so["seg_bgr"] = None

    # 6. Reassemble each visual row from its monospace segments, then merge wrapped continuation rows
    def _assemble_visual_row(rm_item: Dict[str, Any]) -> Tuple[str, float]:
        rm_i_loc = int(rm_item.get("rm_idx", -1))
        if rm_i_loc in map_prelocked_rm:
            return map_prelocked_rm[rm_i_loc], 0.999
        if rm_item["is_blank"] or not rm_item["segments"]:
            return "", 1.0
        buf = ""
        confs: List[float] = []
        prev_was_emoji = False
        prev_sx2 = 0
        for seg in rm_item["segments"]:
            t_seg = str(seg.get("text") or "")
            if not t_seg:
                continue
            col_i = int(seg.get("col_idx") or 0)
            sx1_s = int(seg.get("sx1") or 0)
            sx2_s = int(seg.get("sx2") or 0)
            is_em = bool(seg.get("is_color_emoji"))
            if not buf:
                buf = (" " * col_i) + t_seg
            elif is_em and buf.endswith(("'", '"', "`", "*", "(", ")")):
                buf += t_seg
            elif prev_was_emoji:
                # Measure exact monospace gap after color emoji (1 space ~15-18px, 2 spaces ~27-28px!)
                em_gap = sx1_s - prev_sx2
                n_em_sp = 2 if em_gap >= int(round(2.05 * char_pitch_x)) else 1
                buf += (" " * n_em_sp) + t_seg
            else:
                pad = max(1, col_i - len(buf))
                buf += (" " * pad) + t_seg
            prev_was_emoji = is_em
            prev_sx2 = sx2_s
            confs.append(float(seg.get("confidence") or 0.95))
        avg_c = round(sum(confs) / len(confs), 3) if confs else 0.95
        return buf, avg_c

    def _wrap_sep_for_pair(prev_s: str, cur_s: str, prev_right_x: int) -> str:
        """Returns exact word-wrap separator (`' '` or `''`) using Teams dark-mode wrap physics."""
        if not prev_s or not cur_s:
            return ""
        # If `cur_s` already begins with visible leading indent spaces (e.g. pretty-printed escaped JSON
        # inside Postman `"body"` wrapping after `\n`!), NEVER insert an extra space before it!
        if cur_s.startswith(" "):
            return ""
        is_prose_or_str = bool(
            prev_s.lstrip().startswith(("#", "*", "//", "--", '"', "'"))
            or ('"' in prev_s and prev_s.count('"') % 2 == 1)
            or ("'" in prev_s and prev_s.count("'") % 2 == 1)
            or prev_s.count(" ") >= 4
        )
        # An English sentence period at the end of a wrapped prose/SQL string row (`... claim.` + `I understand`
        # or `... original.` + `and I`) is sentence punctuation, NOT a code dot-member operator!
        is_sentence_period_wrap = bool(
            is_prose_or_str
            and prev_s.endswith(".")
            and re.search(r"[a-z]{3,}\.$", prev_s)
            and re.match(r"^(?:I(?:\s|$)|[A-Z][a-z]{2,}\b|and\b|or\b|the\b|however\b|for\b)", cur_s)
        )
        no_space_tail = (
            prev_s.endswith(("/", "-", ".", "_", "(", "[", "{", "\\", "`", "?", "&", "="))
            and not is_sentence_period_wrap
        )
        is_comment_dotfile_head = bool(
            prev_s.lstrip().startswith(("#", "//", "*"))
            and re.match(r"^\.[a-z][a-z0-9_-]*(?:\s|$)", cur_s)
        )
        no_space_head = cur_s.startswith((".", ",", ";", ":", ")", "]", "}")) and not is_comment_dotfile_head
        margin_chars = 0.90 if is_prose_or_str else 1.85
        broke_early_on_space = bool(
            prev_right_x > 0
            and prev_right_x < (x_code_end - margin_chars * char_pitch_x)
        )
        if _CODESCAN_START_PREFIX_RE.search(prev_s) or is_sentence_period_wrap:
            return " "
        # Fix #89a: Unbroken zero-space tokens (long CSV strings, Base64/JWT tokens, long URLs)
        # ONLY soft-wrap mid-token when the unbroken token exceeds viewport width -> NEVER inject `" "`!
        _last_sp_idx = prev_s.rfind(" ")
        _tail_no_sp = prev_s[_last_sp_idx + 1 :] if _last_sp_idx >= 0 else prev_s
        if len(_tail_no_sp) >= 48 and not prev_s.endswith((",", ";", ":", '"', "'")):
            return ""
        # Compact single-quoted JSON array string (`'[{"fieldCode":"A"},` + `{"fieldCode":"B"}]'`) has no spaces after `,`
        if prev_s.endswith("},") and cur_s.startswith('{"') and " " not in prev_s.strip():
            return ""
        if no_space_tail or no_space_head:
            return ""
        if prev_s.endswith(('"', ",", ";")) or broke_early_on_space:
            return " "
        return ""

    def _join_wrapped_chunk_pair(prev_s: str, cur_s: str, prev_right_x: int) -> str:
        """Joins two consecutive wrapped visual rows using exact Teams dark-mode word-wrap physics."""
        if not prev_s:
            return cur_s
        if not cur_s:
            return prev_s
        sep = _wrap_sep_for_pair(prev_s, cur_s, prev_right_x)
        return (prev_s.rstrip() + sep + cur_s) if sep else (prev_s + cur_s)

    def _mark_last_vrow_trail_space(vrows_list: List[str], last_rx: int, context_text: str) -> None:
        """Preserves a pixel-measured trailing space marker on the final visual row of a wrapped page."""
        if not vrows_list or last_rx <= 0:
            return
        last_s = vrows_list[-1].rstrip()
        if not last_s:
            return
        sep_end = _wrap_sep_for_pair(context_text or last_s, "a", last_rx)
        if sep_end == " ":
            vrows_list[-1] = last_s + " "

    logical_rows: List[Dict[str, Any]] = []
    leading_wrapped_chunks: List[Tuple[str, int]] = []
    slot_cursor = 0
    gutter_bboxes_out: Dict[str, Any] = {}
    line_bboxes_out: Dict[str, Any] = {}

    for rm_idx, rm in enumerate(row_meta):
        row_txt, row_conf = _assemble_visual_row(rm)
        is_wrap = bool(is_wrapped_rm.get(rm_idx, False))

        # Post-OCR safety guard for `cur_word_forced_wrap` rows below `offline_gutter_y` (where the
        # bottom-left cloud icon covers gutter digits): ONLY allow merging `cur_rm` onto `prev_row`
        # when `prev_row` genuinely ends with an OPEN / unclosed construct (unclosed string quote,
        # unclosed `<!--` tag, or trailing operator/punctuation like `:`, `=`, `(`, `[`, `{`, `+`, `,`),
        # AND `cur_rm` does NOT look like a brand-new banner (`// ===`), statement, or `KEY=VALUE` line!
        if is_wrap and rm_idx in forced_word_wrap_rm and logical_rows:
            prev_s_chk = logical_rows[-1]["text"].strip()
            cur_s_chk = row_txt.strip()
            _unclosed_quote = (
                (prev_s_chk.count('"') % 2 == 1)
                or (prev_s_chk.count("'") % 2 == 1)
                or (prev_s_chk.count("`") % 2 == 1)
            )
            _open_construct = bool(
                _unclosed_quote
                or (prev_s_chk.count("(") > prev_s_chk.count(")"))
                or (prev_s_chk.count("[") > prev_s_chk.count("]"))
                or (_CODESCAN_START_PREFIX_RE.search(prev_s_chk) and "-->" not in prev_s_chk)
                or (
                    prev_s_chk.endswith((":", "=", "(", "[", "{", "+", "?", "&&", "||", "=>", "\\", "/", ","))
                    and not prev_s_chk.endswith("//")
                    and not prev_s_chk.endswith("*/")
                )
                or re.search(r"\b(?:from|import|export|return|await|extends|implements|const|let|var|case|typeof)\s*$", prev_s_chk)
            )
            _cur_looks_new_line = bool(
                cur_s_chk.startswith(("//", "/*", "*", "<!--", "###", "```", "export ", "import ", "const ", "let ", "var ", "function ", "return ", "if (", "else", "router.", "res.", "req."))
                or re.match(r"^[A-Za-z_][A-Za-z0-9_]{2,}=", cur_s_chk)
                or re.match(r"^[=\-_]{6,}", cur_s_chk)
            )
            if (not _open_construct) or _cur_looks_new_line:
                is_wrap = False

        # Below `offline_gutter_y`, detect wrapped continuation of an unclosed `<!-- CODESCAN_FILE_START ...`
        # tag OR an unclosed multi-line escaped JSON string property (`"raw": "{\r\n...`, `"body": "{\n...`)
        # whose wrapped continuation rows naturally begin with 4–16 leading indent spaces!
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
            elif (
                cur_s
                and re.match(r'^"[A-Za-z0-9_$-]+"\s*:\s*"', prev_s)
                and (len(re.findall(r'(?<!\\)"', prev_s)) % 2 == 1)
                and ('\\"' in cur_s or "\\r\\n" in cur_s or "\\n" in cur_s or cur_s.startswith(("{", "[", "},", "],", '",')))
            ):
                is_wrap = True

        if is_wrap:
            if not logical_rows:
                if row_txt.strip():
                    leading_wrapped_chunks.append((row_txt, int(rm.get("code_right_x") or 0)))
                continue
            prev_row = logical_rows[-1]
            if row_txt.strip():
                prev_s = prev_row["text"]
                # Preserve visible leading indent spaces on wrapped continuation rows ONLY inside escaped
                # JSON strings (`\"` / `\n`) so pretty-printed Postman `"body"` / `"raw"` indent survives!
                _preserve_lead_sp = bool(
                    row_txt.startswith(" ")
                    and ('\\"' in prev_s or "\\n" in prev_s or "\\r\\n" in prev_s)
                    and ('\\"' in row_txt or "\\n" in row_txt or row_txt.lstrip().startswith(("{", "}", "[", "]")))
                )
                cur_s = row_txt.rstrip() if _preserve_lead_sp else row_txt.strip()
                prev_right_x = int(prev_row.get("last_visual_right_x") or 0)
                sep_used = _wrap_sep_for_pair(prev_s, cur_s, prev_right_x)
                # Stamp pixel-measured trailing space onto the previous visual row slice so
                # multi-page `stitch_wrapped_page_chunks` preserves exact space vs mid-word breaks!
                if sep_used == " " and prev_row["visual_row_texts"]:
                    prev_row["visual_row_texts"][-1] = prev_row["visual_row_texts"][-1].rstrip() + " "
                prev_row["text"] = (prev_s.rstrip() + sep_used + cur_s) if sep_used else (prev_s + cur_s)
                # Fix #89a: When a logical line's first visual row contained ONLY leading indent spaces
                # (CodeMirror wrapped a long unbroken token onto Row 2, leaving Row 1 blank), clear
                # `blank_locked` / `is_blank` as soon as continuation text attaches so `ocr_service.py`
                # never wipes the wrapped string back to `""`!
                prev_row["blank_locked"] = False
                prev_row["is_blank"] = False
                prev_row["is_wrapped"] = True
                prev_row["wrapped_line_count"] = int(prev_row.get("wrapped_line_count") or 1) + 1
                prev_row["y_bottom"] = max(int(prev_row["y_bottom"]), int(rm["y_bottom"]))
                if int(rm["y_bottom"]) >= h - int(round(164 * scale_y)):
                    prev_row["in_offline_pill_zone"] = True
                if rm.get("code_right_x"):
                    prev_row["last_visual_right_x"] = int(rm["code_right_x"])
                if prev_row["visual_row_texts"] == [""] and not prev_s.strip():
                    prev_row["visual_row_texts"] = [cur_s]
                else:
                    prev_row["visual_row_texts"].append(cur_s)
            continue

        ln_num = base_ln + slot_cursor
        slot_cursor += 1
        t_cfg_row = rm_tuning_cfg.get(rm_idx)
        mf_row = rm_map_file.get(rm_idx)
        seg_ests = [float(s["est_monospace_chars"]) for s in (rm.get("segments") or []) if s.get("est_monospace_chars") is not None]
        row_est_chars = round(sum(seg_ests), 2) if (len(seg_ests) == 1) else None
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
            "last_visual_right_x": int(rm.get("code_right_x") or 0),
            "in_offline_pill_zone": bool(int(rm["y_bottom"]) >= h - int(round(164 * scale_y))),
            "est_monospace_chars": row_est_chars,
            "file_type": str((mf_row or {}).get("file_type") or ""),
            "tuning_profile": str(t_cfg_row.profile_id if t_cfg_row is not None else ""),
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
                r["in_offline_pill_zone"] = False
                r["is_blank"] = not bool(txt_i.strip())
                r["blank_locked"] = False
                map_locked_count += 1
        r["text"] = txt_i
        r["row_slice_text"] = txt_i

    # Full-page zero-gutter wrapped continuation frame (`_wrap####` / baked wrap stamp):
    # Emit a single `is_wrapped_continuation=True` record on `base_ln` with full `visual_row_texts`!
    if is_full_zero_gutter_wrap and leading_wrapped_chunks:
        joined_full_wrap = ""
        prev_rx_w = 0
        vrows_clean: List[str] = []
        _is_escaped_json_wrap = any(('\\"' in rt or "\\n" in rt) for rt, _ in leading_wrapped_chunks[:6])
        for r_t, r_x in leading_wrapped_chunks:
            if not r_t.strip():
                continue
            rs = r_t.rstrip() if (_is_escaped_json_wrap and r_t.startswith(" ")) else r_t.strip()
            if vrows_clean:
                sep_w = _wrap_sep_for_pair(joined_full_wrap, rs, prev_rx_w)
                if sep_w == " ":
                    vrows_clean[-1] = vrows_clean[-1].rstrip() + " "
                joined_full_wrap = (joined_full_wrap.rstrip() + sep_w + rs) if sep_w else (joined_full_wrap + rs)
            else:
                joined_full_wrap = rs
            vrows_clean.append(rs)
            prev_rx_w = r_x
        _mark_last_vrow_trail_space(vrows_clean, prev_rx_w, joined_full_wrap)
        mf_w = _lookup_map_file_for_line(base_ln)
        t_cfg_w = (
            get_ocr_tuning_for_file(
                str(mf_w.get("full_path") or mf_w.get("normalized_path") or mf_w.get("name") or ""),
                str(mf_w.get("file_type") or ""),
            )
            if mf_w is not None
            else None
        )
        wrap_row_obj: Dict[str, Any] = {
            "line_number": base_ln,
            "gutter_number": base_ln,
            "text": joined_full_wrap,
            "row_slice_text": joined_full_wrap,
            "is_blank": False,
            "blank_locked": False,
            "ink_px": sum(int(rm_x.get("ink_px") or 0) for rm_x in row_meta),
            "confidence": 0.98,
            "is_wrapped": True,
            "is_wrapped_continuation": True,
            "wrapped_line_count": len(vrows_clean),
            "y_top": int(row_meta[0]["y_top"]) if row_meta else body_y1,
            "y_bottom": int(row_meta[-1]["y_bottom"]) if row_meta else body_y2,
            "in_offline_pill_zone": False,
            "file_type": str((mf_w or {}).get("file_type") or ""),
            "tuning_profile": str(t_cfg_w.profile_id if t_cfg_w is not None else ""),
            "status": "verified",
            "position_verified": True,
            "shift_detected": False,
            "row_alignment_score": 1.0,
            "visual_row_texts": vrows_clean,
        }
        bboxes_payload_w = {
            "gutter_boxes": {},
            "line_boxes": {},
            "image_width": w,
            "image_height": h,
        }
        result_w: Dict[str, Any] = {
            "status": "success",
            "top_line": base_ln,
            "bottom_line": base_ln,
            "lines": [wrap_row_obj],
            "lines_count": 1,
            "image_width": w,
            "image_height": h,
            "bounding_boxes": bboxes_payload_w,
            "is_wrapped_continuation": True,
            "leading_wrapped_continuation": None,
            "wrap_stamp": baked_stamp,
            "line_position_verification": {
                "verified": True,
                "total_lines": 1,
                "verified_count": 1,
                "verified_lines_count": 1,
                "shifted_count": 0,
                "repaired_count": 0,
                "repaired_lines_count": 0,
                "lines": [wrap_row_obj],
                "bounding_boxes": bboxes_payload_w,
            },
            "map_locked_lines": 0,
            "model_used": "Dark-Mode Batched Monospace RapidOCR (Zero-Gutter Wrap)",
            "scan_mode": "part_fast_dark_monospace",
        }
        if cache_key is not None:
            with _PART_FRAME_CACHE_LOCK:
                _PART_FRAME_CACHE[cache_key] = json.loads(json.dumps(result_w))
                _PART_FRAME_CACHE.move_to_end(cache_key)
                while len(_PART_FRAME_CACHE) > _PART_FRAME_CACHE_MAX:
                    _PART_FRAME_CACHE.popitem(last=False)
        return result_w

    # Mark trailing-space break on the final visual row of any wrapped logical row so cross-page stitching preserves it
    for lr_w in logical_rows:
        if lr_w.get("is_wrapped") and lr_w.get("visual_row_texts"):
            _mark_last_vrow_trail_space(lr_w["visual_row_texts"], int(lr_w.get("last_visual_right_x") or 0), lr_w.get("text") or "")

    # If the very bottom row is below `offline_gutter_y` AND clipped (`y_bottom >= h - 96`),
    # only keep it if it's non-empty or a known wrapper line (prevents trailing blank ghost lines)
    if logical_rows and logical_rows[-1]["y_top"] >= offline_gutter_y and logical_rows[-1]["is_blank"]:
        logical_rows.pop()

    top_ln = int(logical_rows[0]["line_number"]) if logical_rows else 0
    bot_ln = int(logical_rows[-1]["line_number"]) if logical_rows else 0

    leading_cont_obj = None
    prev_ln_map_entry = map_by_line.get(top_ln - 1) if (map_by_line and top_ln > 1) else None
    prev_ln_is_locked_wrapper = bool(
        isinstance(prev_ln_map_entry, dict)
        and str(prev_ln_map_entry.get("_role") or "") in ("start_marker", "heading", "end_marker")
    )
    if leading_wrapped_chunks and top_ln > 1 and not prev_ln_is_locked_wrapper:
        lead_joined = ""
        lead_prev_rx = 0
        lead_vrows: List[str] = []
        for l_txt, l_rx in leading_wrapped_chunks:
            ls = l_txt.strip()
            if not ls:
                continue
            if lead_vrows:
                sep_l = _wrap_sep_for_pair(lead_joined, ls, lead_prev_rx)
                if sep_l == " ":
                    lead_vrows[-1] = lead_vrows[-1].rstrip() + " "
                lead_joined = (lead_joined.rstrip() + sep_l + ls) if sep_l else (lead_joined + ls)
            else:
                lead_joined = ls
            lead_vrows.append(ls)
            lead_prev_rx = l_rx
        # Also guard when `map_files` wasn't passed: never emit a pure truncated `CODESCAN_FILE_START` wrap tail
        # (`lines="6" chars="122" startLine="..." endLine="..." -->`) as a continuation that could overwrite a full tag!
        is_truncated_start_tail = bool(
            lead_joined
            and "-->" in lead_joined
            and "CODESCAN_FILE_START" not in lead_joined.upper()
            and ("startLine=" in lead_joined or "endLine=" in lead_joined)
            and re.match(r'^(?:path|type|size|lines|chars|startLine|endLine)\s*=', lead_joined)
        )
        if lead_joined and not is_truncated_start_tail:
            leading_cont_obj = {
                "line_number": top_ln - 1,
                "text": lead_joined,
                "visual_row_texts": lead_vrows,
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
