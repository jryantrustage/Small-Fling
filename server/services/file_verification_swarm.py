"""
File-Level Background Verification Agent Swarm (`server/services/file_verification_swarm.py`).

Driven directly by the normalized `_map.md` JSON tables (`bundle_maps`, `map_parts`, `map_files`)
inside each session's dynamic database!

When a file marker (`### N. `<path>`` / `CODESCAN_FILE_START`..`END`) is detected OR capture
crosses a file's `_map.md` `[startLine .. endLine]` range, the swarm spawns a bounded background
worker executing 3 specialized agents per file:

  1. **OCR Agent**: Locates all covering captured frames for `[startLine .. endLine]` from the
     session database (`frames` + `frame_images` `BYTEA`/`BLOB` / disk cache), runs RapidOCR
     only on frames not yet OCR'd into `state.document_lines`, and extracts the file's markdown
     lines and boundary markers (`CODESCAN_FILE_START` / `CODESCAN_FILE_END`).
  2. **Sandbox Recreation Agent**: Extracts the exact code payload between markers, writes the
     recreated file directly to the session's isolated sandbox directory
     (`server/storage/sandbox/<session_id>/<project_id>/<normalized_path>`), upserts `vfs_files`,
     and measures disk/content stats (`sandbox_exists`, `sandbox_lines`, `sandbox_bytes`,
     `sandbox_chars`, `sandbox_sha256`).
  3. **`_map.md` Attribute Comparison & Accuracy Agent**: Compares EVERY attribute from the
     `_map.md` JSON (`#`, `dir_path`, `name`, `path`, `startLine`, `endLine`, `lines`, `bytes`,
     `chars`, `markers`, `sandbox`) against OCR + recreated sandbox file, computes statistical
     comparison badges (`compared`, `matched`, `mismatched`, `accuracy_pct`, `map_accurate`,
     `sandbox_matched`), persists to `map_files` + `file_verification_runs` + `projects.codescan_index`,
     and broadcasts `file_swarm_verified` + `codescan_index_updated` so the left sidebar file chip
     updates immediately!

Coordination modes:
  - **Default (Pipelined + Part/Bundle Gate)**: Files verify concurrently in the background as
    capture moves forward; `wait_for_project_files(project_id)` gates moving to the next part or
    completing the bundle until every file's background swarm finishes and updates its sidebar chip.
  - **Strict Per-File Barrier (`strict_per_file_swarm_gate=True`)**: Awaits the completed file's
    swarm verification and sidebar chip update BEFORE capture advances to the next file.
"""

from __future__ import annotations

import ast
import asyncio
import hashlib
import json
import logging
import os
import re
import threading
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import config
import db
from dag_nodes.markdown_tag_parser_node import (
    CODESCAN_END_RESILIENT_RE,
    CODESCAN_START_RESILIENT_RE,
    normalize_vfs_path,
    parse_codescan_start_attributes,
    parse_file_heading_line,
)
from services import state
from services.file_type_stitcher import classify_file_type, stitch_and_normalize_line_for_file_type
from services.file_value_triage_service import (
    assess_file_reproduction_value,
    normalize_file_extension,
    resolve_file_type_swarm_profile,
)
from services.frame_image_store import fetch_frame_highres_from_db
from services.map_driven_workflow_service import (
    _exact_lf_crlf_match,
    ensure_project_map_files_seeded,
    evaluate_map_json_accuracy_vs_ocr,
)
from services.session_db_manager import session_db_manager
from services.session_manager import (
    DEFAULT_SESSION_ID,
    get_current_session_id,
    reset_current_session_id,
    sanitize_session_id,
    set_current_session_id,
)

logger = logging.getLogger("rehydrate")

# Serializes read-modify-write updates to SQLite `projects.codescan_index` across concurrent
# `FileVerificationSwarmCoordinator` file workers (prevents lost updates under max_concurrency > 1).
_CODESCAN_INDEX_SYNC_LOCK = threading.Lock()


def _sanitize_sandbox_rel_path(rel_path: str) -> str:
    cleaned = (rel_path or "").strip().replace("\\", "/").lstrip("/")
    parts = [p for p in cleaned.split("/") if p not in ("", ".", "..")]
    return "/".join(parts)


def _doc_line_text(val: Any) -> str:
    if isinstance(val, dict):
        return str(val.get("text") or val.get("line_text") or "")
    if hasattr(val, "text"):
        return str(getattr(val, "text") or "")
    return str(val or "")


def _extract_file_code_body(
    ordered_lines: List[Tuple[int, str]],
    *,
    map_file: Optional[Dict[str, Any]] = None,
) -> Tuple[Optional[int], Optional[int], Dict[str, Any], str, bool, bool, List[Tuple[int, str]]]:
    """
    Parses ordered `(md_line, text)` lines for one file range and returns:
      `(start_md_line, end_md_line, start_attrs, code_body, has_start, has_end, body_line_pairs)`
    Uses `_map.md` `[start_line, end_line, expected_lines]` when available so embedded
    `.md` fences and intentional trailing blank lines are preserved 100% accurately.
    """
    start_md_line: Optional[int] = None
    end_md_line: Optional[int] = None
    start_attrs: Dict[str, Any] = {}
    has_start = False
    has_end = False
    heading_line: Optional[int] = None
    heading_info: Dict[str, Any] = {}

    start_idx = -1
    end_idx = -1
    n = len(ordered_lines)

    mf = map_file if isinstance(map_file, dict) else {}
    exp_start = int(mf.get("start_line") or mf.get("startLine") or 0)
    exp_end = int(mf.get("end_line") or mf.get("endLine") or 0)
    exp_lines = int(mf.get("expected_lines") or mf.get("lines") or 0)
    file_ext = normalize_file_extension(str(mf.get("full_path") or mf.get("name") or ""), str(mf.get("file_type") or ""))
    is_embedded_md = file_ext in (".md", ".markdown", ".mdx")

    for i, (ln, txt) in enumerate(ordered_lines):
        s = txt.strip()
        if heading_line is None and not has_start:
            hd = parse_file_heading_line(s)
            if hd:
                heading_line = ln
                heading_info = hd
        if not has_start and CODESCAN_START_RESILIENT_RE.search(s):
            has_start = True
            start_md_line = ln
            start_idx = i
            # Join up to 3 lines in case START tag wrapped across lines
            combined = s
            j = i
            while "-->" not in combined and j + 1 < min(n, i + 4):
                j += 1
                combined += " " + ordered_lines[j][1].strip()
                start_idx = j
            start_attrs = parse_codescan_start_attributes(combined) or {}
            continue
        if has_start and CODESCAN_END_RESILIENT_RE.search(s):
            has_end = True
            end_md_line = ln
            end_idx = i
            break

    # Extract code lines strictly inside outer fences (preserving nested fences inside `.md` files!)
    body_pairs: List[Tuple[int, str]] = []
    if has_start and start_idx >= 0:
        stop_at = end_idx if (has_end and end_idx > start_idx) else n
        raw_pairs = ordered_lines[start_idx + 1 : stop_at]

        # Strip any leaked wrapped continuation tail of `<!-- CODESCAN_FILE_START ... -->`
        # (e.g. `="2851" lines="64" chars="2851" startLine="6587" endLine="6654" -->`) that was
        # assigned the line right after START instead of merging onto START.
        while raw_pairs:
            head_s = raw_pairs[0][1].strip()
            if (
                "-->" in head_s
                and ("startLine=" in head_s or "endLine=" in head_s or 'lines="' in head_s or 'chars="' in head_s)
                and not head_s.startswith("```")
            ):
                raw_pairs = raw_pairs[1:]
            else:
                break

        _BARE_FENCE_LANG_RE = re.compile(
            r"""^(?:`{1,4}|["'\u2018\u2019\u201c\u201d\u2032.,~^\\>\]\[|]{0,5})"""
            r"""(?:typescript|tsx|ts|mts|cts|javascript|jsx|js|mjs|cjs|jsonc|json|css|scss|sass|less|"""
            r"""html|htm|xml|svg|markdown|mdx|md|yaml|yml|sql|sh|bash|zsh|shell|powershell|pwsh|ps1|"""
            r"""bat|cmd|python|py|text|plaintext|txt|env|dotenv|ini|toml|cfg|conf|properties|"""
            r"""ignore|gitignore|prettierignore|dockerignore|dockerfile|makefile|vue|svelte|graphql|gql)$""",
            re.IGNORECASE,
        )

        fence_open = -1
        fence_close = -1
        if is_embedded_md:
            # For embedded `.md` files, ONLY the very first line after START and very last line before END are outer fences!
            if raw_pairs and (raw_pairs[0][1].strip().startswith("```") or _BARE_FENCE_LANG_RE.match(raw_pairs[0][1].strip())):
                fence_open = 0
            if len(raw_pairs) >= 2 and raw_pairs[-1][1].strip().startswith("```"):
                fence_close = len(raw_pairs) - 1
        else:
            # 1. Search ONLY the top 2 lines after START for the opening fence (prevents the closing ```
            #    at the bottom of the file from EVER being mis-identified as `fence_open` and returning 0 lines!)
            top_scan_limit = min(len(raw_pairs) - 1, 2) if len(raw_pairs) >= 2 else len(raw_pairs)
            for idx_s in range(top_scan_limit):
                s_top = raw_pairs[idx_s][1].strip()
                if s_top.startswith("```") or _BARE_FENCE_LANG_RE.match(s_top):
                    fence_open = idx_s
                    break
            # 2. Search ONLY the bottom 3 lines before END for the closing fence (from bottom up)
            bot_scan_start = max(fence_open + 1, len(raw_pairs) - 3)
            for idx_s in range(len(raw_pairs) - 1, bot_scan_start - 1, -1):
                s_bot = raw_pairs[idx_s][1].strip()
                if s_bot.startswith("```") or s_bot in ("'''", '"""', "```ts", "```json"):
                    fence_close = idx_s
                    break
            # 3. Structural `_map.md` fallback when OCR completely garbled opening fence (e.g. `>>]` on line start+1)
            if fence_open < 0 and fence_close > 0 and raw_pairs:
                cand_first = raw_pairs[0][1].strip()
                # If dropping row 0 produces the exact `_map.md` line count (or row 0 is a short <=6-char garbled fence)
                if (exp_lines > 0 and (fence_close - 1) == exp_lines) or (len(cand_first) <= 6 and not re.search(r"[A-Za-z0-9_]{4,}", cand_first)):
                    fence_open = 0

        if fence_open >= 0 and fence_close > fence_open:
            body_pairs = raw_pairs[fence_open + 1 : fence_close]
        elif fence_close > 0:
            body_pairs = raw_pairs[:fence_close]
        elif fence_open >= 0:
            body_pairs = raw_pairs[fence_open + 1 :]
            if exp_lines <= 0 or len(body_pairs) > exp_lines:
                while body_pairs and body_pairs[-1][1].strip() == "" and (exp_lines <= 0 or len(body_pairs) > exp_lines):
                    body_pairs.pop()
        else:
            body_pairs = raw_pairs
    elif exp_start > 0 and exp_end > exp_start and (exp_end - exp_start + 1) - exp_lines == 4 and ordered_lines:
        # `_map.md` exact 4-wrapper-line structural extraction when marker text was degraded
        body_lo = exp_start + 2
        body_hi = exp_end - 2
        body_pairs = [(ln, txt) for ln, txt in ordered_lines if body_lo <= ln <= body_hi]
    else:
        # Fallback if markers missing: take everything inside first fenced block
        in_fence = False
        for ln, txt in ordered_lines:
            if txt.strip().startswith("```"):
                if not in_fence:
                    in_fence = True
                    continue
                else:
                    break
            if in_fence:
                body_pairs.append((ln, txt))

    if heading_info and not start_attrs.get("path"):
        start_attrs["path"] = heading_info.get("path", "")
    if heading_info and not start_attrs.get("file_number"):
        start_attrs["file_number"] = heading_info.get("file_number", 0)

    # Prefer `start_md_line` (the `CODESCAN_FILE_START` line, matching `_map.md` `startLine` with Δ=0!)
    # rather than `heading_line` (`startLine - 2`), preventing guaranteed off-by-2 false mismatches!
    eff_start = start_md_line or heading_line or (ordered_lines[0][0] if ordered_lines else None)
    eff_end = end_md_line or (ordered_lines[-1][0] if ordered_lines else None)
    code_body = "\n".join(txt for _, txt in body_pairs)
    return eff_start, eff_end, start_attrs, code_body, has_start, has_end, body_pairs


def _run_file_ocr_agent_sync(
    project_id: str,
    map_file: Dict[str, Any],
    *,
    session_id: str,
    run_rapidocr_on_missing: bool = True,
    force_rescan_frames: bool = False,
    part_map_files: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """
    Agent 1 (`_map.md`-Guided Fast Dark-Mode Monospace OCR Agent):
    Gathers markdown lines for `[start_line .. end_line]` from `state.document_lines` / DB,
    and if lines are not yet OCR'd, locates covering captured frames (`frames` + `frame_images`
    high-res PNGs from the session DB / disk cache) and runs our `_map.md`-guided dark-mode
    batched monospace scanner (`scan_part_frame_fast`, with `worker_scan_image` fallback)!
    """
    start_ln = int(map_file.get("start_line") or 0)
    end_ln = int(map_file.get("end_line") or 0)
    lo = max(1, start_ln - 2) if start_ln > 0 else 1
    hi = max(lo, end_ln + 2) if end_ln >= start_ln and end_ln > 0 else (lo + max(int(map_file.get("expected_lines") or 20), 20) + 6)

    # Locate all covering frames for [start_ln .. end_ln]
    all_frames: List[Dict[str, Any]] = []
    if project_id:
        try:
            all_frames = db.get_frames(project_id, include_boxes=False) or []
        except Exception:
            all_frames = []
    if not all_frames and state.captured_frames:
        all_frames = [
            f for f in state.captured_frames.values()
            if isinstance(f, dict) and (not project_id or not f.get("project_id") or f.get("project_id") == project_id)
        ]

    covering_frames: List[Dict[str, Any]] = []
    for f in all_frames:
        tl = int(f.get("top_line") or 0)
        bl = int(f.get("bottom_line") or 0)
        if tl > 0 and bl >= tl and not (bl < lo or tl > hi):
            covering_frames.append(f)
    covering_frames.sort(key=lambda r: (int(r.get("page_index") or 0), int(r.get("top_line") or 0)))
    covering_fids = [str(f.get("frame_id") or "") for f in covering_frames if f.get("frame_id")]

    # Collect currently verified lines from state.document_lines (ONLY if project_id matches active project!)
    # or strictly from SQLite `db.get_document_lines(project_id)` to guarantee 0 cross-project line bleed!
    is_active_proj = bool(
        not project_id
        or (state.get_current_project_id() and str(project_id) == str(state.get_current_project_id()))
    )
    line_map: Dict[int, str] = {}
    line_diagnostics: Dict[int, Dict[str, Any]] = {}
    if is_active_proj:
        for ln in range(lo, hi + 1):
            if ln in state.document_lines:
                dl_entry = state.document_lines[ln]
                line_map[ln] = _doc_line_text(dl_entry)
                dl_meta = getattr(dl_entry, "meta", None) if hasattr(dl_entry, "meta") else (dl_entry if isinstance(dl_entry, dict) else None)
                if isinstance(dl_meta, dict):
                    line_diagnostics[ln] = {
                        "frame_id": str(dl_meta.get("frame_id") or ""),
                        "y_top": int(dl_meta.get("y_top") or 0),
                        "y_bottom": int(dl_meta.get("y_bottom") or 0),
                        "confidence": float(dl_meta.get("confidence", 0.98) or 0.98),
                        "est_monospace_chars": dl_meta.get("est_monospace_chars"),
                        "in_offline_pill_zone": bool(dl_meta.get("in_offline_pill_zone", False)),
                    }
    if (not is_active_proj or len(line_map) < max(1, (end_ln - start_ln + 1))) and project_id:
        try:
            db_lines = db.get_document_lines(project_id) or {}
            for ln in range(lo, hi + 1):
                if ln not in line_map and ln in db_lines:
                    line_map[ln] = _doc_line_text(db_lines[ln])
                    if isinstance(db_lines[ln], dict) and ln not in line_diagnostics:
                        line_diagnostics[ln] = {
                            "frame_id": str(db_lines[ln].get("frame_id") or ""),
                            "y_top": 0,
                            "y_bottom": 0,
                            "confidence": 0.98,
                            "est_monospace_chars": None,
                            "in_offline_pill_zone": False,
                        }
        except Exception:
            pass

    # Enrich missing pixel geometry (`y_top`, `y_bottom`, `est_monospace_chars`, `frame_id`)
    # from `state.captured_frames` even when `run_rapidocr_on_missing=False`, so closed-loop
    # targeted re-OCR & whitespace reconciliation always have exact source-PNG crop coordinates!
    for cf in covering_frames:
        fid_c = str(cf.get("frame_id") or "")
        st_cf = state.captured_frames.get(fid_c) if fid_c else None
        cf_lines = (st_cf.get("lines") if isinstance(st_cf, dict) else None) or cf.get("lines") or []
        for item_c in cf_lines:
            if not isinstance(item_c, dict):
                continue
            ln_c = int(item_c.get("line_number") or 0)
            if not (lo <= ln_c <= hi):
                continue
            prev_d = line_diagnostics.get(ln_c)
            if prev_d is None or int(prev_d.get("y_bottom") or 0) <= int(prev_d.get("y_top") or 0):
                line_diagnostics[ln_c] = {
                    "frame_id": fid_c or (prev_d.get("frame_id") if prev_d else ""),
                    "y_top": int(item_c.get("y_top") or 0),
                    "y_bottom": int(item_c.get("y_bottom") or 0),
                    "confidence": float(item_c.get("confidence", 0.98) or 0.98),
                    "est_monospace_chars": item_c.get("est_monospace_chars"),
                    "in_offline_pill_zone": bool(item_c.get("in_offline_pill_zone", False)),
                }

    # If lines are still missing and covering frames exist, run `_map.md`-guided fast dark-mode monospace OCR!
    frames_ocr_ran: List[str] = []
    ocr_errors: List[str] = []
    frames_by_id: Dict[str, str] = {}
    for cf in covering_frames:
        fid = str(cf.get("frame_id") or "")
        fn = str(cf.get("filename") or f"{fid}.png")
        img_path = state.FRAMES_DIR / fn
        if fid and img_path.exists():
            frames_by_id[fid] = str(img_path)
    expected_span = max(0, (end_ln - start_ln + 1)) if (start_ln > 0 and end_ln >= start_ln) else 0
    if force_rescan_frames:
        line_map.clear()
        line_diagnostics.clear()
        # Clear stale wrapped chunks in `state.document_lines` ONLY when this is the active project!
        if is_active_proj:
            for _clr_ln in range(lo, hi + 1):
                state.document_lines.pop(_clr_ln, None)
    if run_rapidocr_on_missing and covering_frames and (force_rescan_frames or expected_span == 0 or len(line_map) < expected_span):
        try:
            from services.part_fast_ocr_engine import scan_part_frame_fast
        except Exception as imp_exc:
            logger.warning("[file_verification_swarm] Unable to import scan_part_frame_fast: %s", imp_exc)
            scan_part_frame_fast = None

        if scan_part_frame_fast is not None:
            eff_map_files = list(part_map_files or [map_file])
            line_occluded: Dict[int, bool] = {}
            local_wrap_chunks: Dict[int, List[str]] = {}
            for cf in covering_frames:
                fid = str(cf.get("frame_id") or "")
                fn = str(cf.get("filename") or f"{fid}.png")
                img_path = state.FRAMES_DIR / fn
                if not img_path.exists():
                    # Pull high-res PNG straight from the session DB `frame_images`!
                    blob = fetch_frame_highres_from_db(fid, session_id=session_id)
                    if blob and blob.get("data"):
                        img_path.parent.mkdir(parents=True, exist_ok=True)
                        img_path.write_bytes(blob["data"])
                if not img_path.exists():
                    continue
                frames_by_id[fid] = str(img_path)
                try:
                    fb_top = int(cf.get("top_line") or 0)
                    ocr_out = scan_part_frame_fast(
                        str(img_path),
                        fallback_top_line=fb_top,
                        map_files=eff_map_files,
                        use_cache=True,
                    )
                    extracted = (ocr_out or {}).get("lines") or []
                    img_h_eff = int((ocr_out or {}).get("image_height") or 1080)
                    lead_cont = (ocr_out or {}).get("leading_wrapped_continuation")
                    if isinstance(lead_cont, dict) and lead_cont.get("line_number") and lead_cont.get("text"):
                        lc_ln = int(lead_cont["line_number"])
                        lc_txt = str(lead_cont["text"]).strip()
                        lc_vrows = lead_cont.get("visual_row_texts") if isinstance(lead_cont.get("visual_row_texts"), list) else None
                        if lo <= lc_ln <= hi and lc_txt:
                            if is_active_proj:
                                stitched_lc = state.append_wrapped_continuation_line(
                                    lc_ln,
                                    fid,
                                    lc_txt,
                                    is_root_chunk=False,
                                    page_index=cf.get("page_index"),
                                    visual_rows=lc_vrows,
                                    defer_stitch=True,
                                )
                                new_lc_txt = str((stitched_lc or {}).get("text") or _doc_line_text(state.document_lines.get(lc_ln)))
                            else:
                                chunks = local_wrap_chunks.setdefault(lc_ln, [line_map[lc_ln]] if lc_ln in line_map and line_map[lc_ln].strip() else [])
                                if not chunks or lc_txt not in chunks[-1]:
                                    chunks.append(lc_txt)
                                new_lc_txt = " ".join(c.strip() for c in chunks if c.strip())
                            if new_lc_txt:
                                line_map[lc_ln] = new_lc_txt
                    for item in extracted:
                        if not isinstance(item, dict):
                            continue
                        ln_i = int(item.get("line_number") or 0)
                        txt_i = str(item.get("text") or "")
                        yb_i = int(item.get("y_bottom") or 0)
                        is_occ = bool(item.get("in_offline_pill_zone") or (yb_i > 0 and yb_i >= img_h_eff - 164))
                        is_wrap_cont_i = bool(item.get("is_wrapped_continuation"))
                        is_wrap_i = bool(item.get("is_wrapped"))
                        vrows_i = item.get("visual_row_texts") if isinstance(item.get("visual_row_texts"), list) else None
                        if ln_i > 0 and is_wrap_cont_i and txt_i.strip():
                            if is_active_proj:
                                stitched_w = state.append_wrapped_continuation_line(
                                    ln_i,
                                    fid,
                                    txt_i,
                                    is_root_chunk=False,
                                    page_index=cf.get("page_index"),
                                    visual_rows=vrows_i,
                                    wrap_telemetry=(cf.get("wrap_telemetry") if isinstance(cf.get("wrap_telemetry"), dict) else (ocr_out or {}).get("wrap_stamp")),
                                    defer_stitch=True,
                                )
                                new_w_txt = str((stitched_w or {}).get("text") or _doc_line_text(state.document_lines.get(ln_i)))
                            else:
                                chunks = local_wrap_chunks.setdefault(ln_i, [line_map[ln_i]] if ln_i in line_map and line_map[ln_i].strip() else [])
                                if not chunks or txt_i.strip() not in chunks[-1]:
                                    chunks.append(txt_i.strip())
                                new_w_txt = " ".join(c.strip() for c in chunks if c.strip())
                            if lo <= ln_i <= hi and new_w_txt:
                                line_map[ln_i] = new_w_txt
                                line_occluded[ln_i] = False
                            continue
                        if ln_i > 0:
                            # Prefer clean (non-offline-pill-occluded) overlap readings AND full multi-row wrapped lines
                            # over truncated 1-row bottom-of-screen peeks! Never let an occluded bottom-of-screen false-wrap
                            # block a clean unoccluded reading on the next frame!
                            prev_occ = line_occluded.get(ln_i, False)
                            prev_len = len(line_map.get(ln_i, ""))
                            prev_is_wrap = bool(
                                (
                                    is_active_proj
                                    and ln_i in state.document_lines
                                    and hasattr(state.document_lines[ln_i], "meta")
                                    and state.document_lines[ln_i].meta.get("is_wrapped")
                                )
                                or (not is_active_proj and ln_i in local_wrap_chunks)
                            )
                            prev_in_span = bool((line_diagnostics.get(ln_i) or {}).get("in_frame_span", True))
                            cf_tl = int(cf.get("top_line") or 0)
                            cf_bl = int(cf.get("bottom_line") or 0)
                            cur_in_span = bool(cf_tl <= ln_i <= cf_bl) if (cf_tl > 0 and cf_bl > 0) else True
                            better_occ_anchor = bool(
                                prev_occ and is_occ and (not prev_in_span) and cur_in_span
                            )
                            is_richer_wrap = bool(is_wrap_i and len(txt_i) > prev_len + 12)
                            would_truncate_wrap = bool(prev_is_wrap and (not is_wrap_i) and prev_len > len(txt_i) + 4 and (not prev_occ or is_occ))
                            should_take = (
                                not would_truncate_wrap
                                and (
                                    ln_i not in line_map
                                    or (prev_occ and not is_occ)
                                    or better_occ_anchor
                                    or is_richer_wrap
                                    or (not is_occ and not line_map[ln_i].strip() and txt_i.strip())
                                )
                            )
                            if lo <= ln_i <= hi and should_take:
                                if is_wrap_i:
                                    if is_active_proj:
                                        stitched_root = state.append_wrapped_continuation_line(
                                            ln_i,
                                            fid,
                                            txt_i,
                                            is_root_chunk=True,
                                            page_index=cf.get("page_index"),
                                            visual_rows=vrows_i,
                                            confidence=float(item.get("confidence", 0.98) or 0.98),
                                            in_offline_pill_zone=is_occ,
                                            defer_stitch=True,
                                        )
                                        eff_txt_w = str((stitched_root or {}).get("text") or txt_i)
                                    else:
                                        local_wrap_chunks[ln_i] = [txt_i]
                                        eff_txt_w = txt_i
                                else:
                                    eff_txt_w = txt_i
                                    if is_active_proj:
                                        state.document_lines[ln_i] = state.MasterLine(
                                            txt_i,
                                            line_number=ln_i,
                                            gutter_number=ln_i,
                                            confidence=float(item.get("confidence", 0.98) or 0.98),
                                            frame_id=fid,
                                            page_index=cf.get("page_index"),
                                            visual_row_texts=vrows_i,
                                            status="verified",
                                        )
                                line_map[ln_i] = eff_txt_w
                                line_occluded[ln_i] = is_occ
                                line_diagnostics[ln_i] = {
                                    "frame_id": fid,
                                    "y_top": int(item.get("y_top") or 0),
                                    "y_bottom": yb_i,
                                    "in_frame_span": cur_in_span,
                                    "confidence": float(item.get("confidence", 0.98) or 0.98),
                                    "est_monospace_chars": item.get("est_monospace_chars"),
                                    "in_offline_pill_zone": is_occ,
                                }
                                if project_id:
                                    try:
                                        db.save_document_line(project_id, ln_i, eff_txt_w, confidence=1.0, frame_id=fid, verified=True)
                                    except Exception:
                                        pass
                            elif is_active_proj and (ln_i not in state.document_lines) and not would_truncate_wrap:
                                state.document_lines[ln_i] = state.MasterLine(
                                    txt_i,
                                    line_number=ln_i,
                                    gutter_number=ln_i,
                                    confidence=float(item.get("confidence", 0.98) or 0.98),
                                    frame_id=fid,
                                    status="verified",
                                )
                                if project_id:
                                    try:
                                        db.save_document_line(project_id, ln_i, txt_i, confidence=1.0, frame_id=fid, verified=True)
                                    except Exception:
                                        pass
                    frames_ocr_ran.append(fid)
                except Exception as ocr_exc:
                    err_msg = f"{fid}: {ocr_exc}"
                    ocr_errors.append(err_msg)
                    logger.warning("[file_verification_swarm] Fast OCR error on %s: %s", fid, ocr_exc)
        # Finalize all deferred multi-page wrapped lines in O(K) single pass & persist cleanly
        if is_active_proj:
            finalized_wraps = state.finalize_wrapped_lines(
                [ln_w for ln_w in state.document_lines.keys() if lo <= int(ln_w) <= hi]
            )
            for _fln, _ftxt in finalized_wraps.items():
                if _ftxt and lo <= int(_fln) <= hi:
                    line_map[int(_fln)] = _ftxt
                    if project_id:
                        try:
                            _fid_w = str((line_diagnostics.get(int(_fln)) or {}).get("frame_id") or "")
                            db.save_document_line(project_id, int(_fln), _ftxt, confidence=1.0, frame_id=_fid_w, verified=True)
                        except Exception:
                            pass
        elif local_wrap_chunks and project_id:
            for _fln, _chunks in local_wrap_chunks.items():
                _ftxt = " ".join(c.strip() for c in _chunks if c.strip())
                if _ftxt and lo <= int(_fln) <= hi:
                    line_map[int(_fln)] = _ftxt
                    try:
                        _fid_w = str((line_diagnostics.get(int(_fln)) or {}).get("frame_id") or "")
                        db.save_document_line(project_id, int(_fln), _ftxt, confidence=1.0, frame_id=_fid_w, verified=True)
                    except Exception:
                        pass
    else:
        for cf in covering_frames:
            fid = str(cf.get("frame_id") or "")
            fn = str(cf.get("filename") or f"{fid}.png")
            img_path = state.FRAMES_DIR / fn
            if fid and img_path.exists():
                frames_by_id[fid] = str(img_path)

    ordered_lines = sorted(line_map.items(), key=lambda kv: kv[0])
    eff_start, eff_end, start_attrs, code_body, has_start, has_end, body_pairs = _extract_file_code_body(
        ordered_lines,
        map_file=map_file,
    )
    body_lines_list = code_body.split("\n") if (code_body != "" or len(body_pairs) > 0) else []
    if len(body_pairs) > 0:
        body_lines_list = [txt for _, txt in body_pairs]
    ocr_lines_cnt = len(body_lines_list)
    ocr_bytes_lf = len(code_body.encode("utf-8"))
    ocr_bytes_crlf = len(code_body.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-8"))
    ocr_chars_lf = len(code_body)
    ocr_chars_crlf = len(code_body.replace("\r\n", "\n").replace("\n", "\r\n"))

    return {
        "agent": "ocr_agent",
        "covering_frame_ids": covering_fids,
        "frames_ocr_ran": frames_ocr_ran,
        "ocr_errors": ocr_errors,
        "frames_by_id": frames_by_id,
        "line_diagnostics": line_diagnostics,
        "lines_collected": len(ordered_lines),
        "ocr_start_line": int(eff_start or 0),
        "ocr_end_line": int(eff_end or 0),
        "has_start_marker": has_start,
        "has_end_marker": has_end,
        "markers_paired": bool(has_start and has_end),
        "start_attrs": start_attrs,
        "code_body": code_body,
        "body_pairs": body_pairs,
        "ocr_lines": ocr_lines_cnt,
        "ocr_bytes_lf": ocr_bytes_lf,
        "ocr_bytes_crlf": ocr_bytes_crlf,
        "ocr_chars_lf": ocr_chars_lf,
        "ocr_chars_crlf": ocr_chars_crlf,
    }


def _run_filetype_specialist_agent_sync(
    project_id: str,
    map_file: Dict[str, Any],
    ocr_result: Dict[str, Any],
    *,
    enable_closed_loop_reocr: bool = True,
) -> Dict[str, Any]:
    """
    Agent 2 (Data-Driven File-Type Specialist, Syntax Validator & Closed-Loop Targeted Re-OCR Agent):
    Routes each file according to its `_map.md` extension/profile via `file_type_ocr_tuner.py`,
    applies profile-driven repairs + syntax validation, and when `_map.md` bytes or syntax still
    diverge, invokes closed-loop targeted multi-contrast re-OCR on ONLY the pinpointed suspect
    lines from the source PNG!
    """
    from services.file_type_ocr_tuner import (
        apply_filetype_tuning_rules,
        diagnose_file_mismatch_from_sandbox,
        exact_lf_crlf_match,
        get_ocr_tuning_for_file,
        reconcile_whitespace_encoding_with_map,
        run_closed_loop_targeted_reocr,
        validate_file_syntax_for_tuning,
    )

    full_path = str(map_file.get("full_path") or map_file.get("normalized_path") or map_file.get("name") or "")
    ext = normalize_file_extension(full_path, str(map_file.get("file_type") or ""))
    profile = resolve_file_type_swarm_profile(full_path, ext)
    profile_id = profile["profile_id"]
    tuning_cfg = get_ocr_tuning_for_file(full_path, ext)
    canonical_ft, canonical_ext = classify_file_type(full_path, ext)

    body_pairs: List[Tuple[int, str]] = list(ocr_result.get("body_pairs") or [])
    if not body_pairs:
        return {
            "agent": "filetype_specialist_agent",
            "swarm_profile": profile_id,
            "swarm_profile_label": profile["label"],
            "tuning_config": tuning_cfg.to_dict(),
            "fixes_applied": 0,
            "fix_details": [],
            "closed_loop_reocr_fixes": 0,
            "syntax_valid": None,
            "syntax_error": "",
            "diagnostic": None,
            "updated_body": str(ocr_result.get("code_body") or ""),
        }

    lines_work = [txt for _, txt in body_pairs]
    line_nums = [ln for ln, _ in body_pairs]
    raw_lines_snapshot = list(lines_work)
    raw_body_snap = "\n".join(raw_lines_snapshot)
    exp_lines_mf = int(map_file.get("expected_lines") or 0)
    exp_bytes_mf = int(map_file.get("expected_bytes") or 0)
    # Fix #46 Zero-Regression Pre-Check: if persisted `document_lines` ALREADY passes
    # 100% syntax validation AND exact line/byte match against `_map.json`, NEVER mutate it!
    raw_syn_ok, _, _ = validate_file_syntax_for_tuning(raw_body_snap, tuning_cfg, ext=ext)
    _raw_lf_b = len(raw_body_snap.encode("utf-8"))
    _raw_crlf_b = len(raw_body_snap.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-8"))
    _raw_exact_b = bool(exp_bytes_mf <= 0 or exact_lf_crlf_match(exp_bytes_mf, _raw_lf_b, _raw_crlf_b)[0])
    if (
        raw_syn_ok is True
        and (exp_lines_mf <= 0 or len(raw_lines_snapshot) == exp_lines_mf)
        and _raw_exact_b
    ):
        ocr_result["syntax_valid"] = True
        ocr_result["syntax_error"] = ""
        ocr_result["tuning_diagnostic"] = diagnose_file_mismatch_from_sandbox(
            map_file,
            raw_body_snap,
            list(zip(line_nums, raw_lines_snapshot)),
            line_diagnostics=ocr_result.get("line_diagnostics") or {},
            syntax_valid=True,
            syntax_error="",
            syntax_error_line=None,
        )
        return {
            "agent": "filetype_specialist_agent",
            "swarm_profile": profile_id,
            "swarm_profile_label": profile["label"],
            "tuning_config": tuning_cfg.to_dict(),
            "fixes_applied": 0,
            "fix_details": [],
            "closed_loop_reocr_fixes": 0,
            "syntax_valid": True,
            "syntax_error": "",
            "diagnostic": ocr_result["tuning_diagnostic"],
            "updated_body": raw_body_snap,
            "already_exact_preserved": True,
        }
    fixes: List[Dict[str, Any]] = []

    # 1. File-type baseline stitcher normalization (skipped for verbatim dotfiles/markdown,
    #    JSDoc comment lines, and TS/JS template literals containing `` ` `` or `${` so backticks
    #    aren't flattened into quotes before the file-type tuner runs!)
    if not tuning_cfg.skip_baseline_stitch:
        for idx, txt in enumerate(lines_work):
            s_t = txt.lstrip()
            if not s_t or (
                profile_id == "typescript_js"
                and (s_t.startswith(("*", "/**")) or "`" in s_t or "${" in s_t)
            ):
                continue
            repaired, sub_fixes = stitch_and_normalize_line_for_file_type(
                txt,
                file_type=canonical_ft,
                ext=canonical_ext,
                is_wrapper_line=False,
                is_fence_line=False,
            )
            if repaired != txt and sub_fixes:
                fixes.append({
                    "line_number": line_nums[idx],
                    "rule_id": sub_fixes[0].get("rule_id", "FT_STITCH"),
                    "before": txt[:120],
                    "after": repaired[:120],
                })
                lines_work[idx] = repaired

    # 2. Data-driven per-file-type deterministic tuning repairs (`file_type_ocr_tuner.py`)
    lines_work, tuner_fixes = apply_filetype_tuning_rules(
        lines_work,
        line_nums,
        tuning_cfg,
        full_path=full_path,
        ext=ext,
    )
    fixes.extend(tuner_fixes)

    # 2B. Bounded 2nd convergence pass when Pass 1 applied fixes and syntax isn't yet valid
    #     (handles chained interactions like styled-components opener/closer + template interpolation
    #      or multiline JSX tag repair in a single verification pass!)
    if tuner_fixes:
        _syn_p1_ok, _, _ = validate_file_syntax_for_tuning("\n".join(lines_work), tuning_cfg, ext=ext)
        if _syn_p1_ok is False:
            lines_work, tuner_fixes_p2 = apply_filetype_tuning_rules(
                lines_work,
                line_nums,
                tuning_cfg,
                full_path=full_path,
                ext=ext,
            )
            if tuner_fixes_p2:
                fixes.extend(tuner_fixes_p2)

    # Fix #46 Monotonic Syntax Rollback: if raw persisted lines were syntax-valid (`raw_syn_ok is True`)
    # and deterministic tuning rules introduced a syntax error (`_post_tune_ok is False`), roll back
    # to `raw_lines_snapshot` so NO tuner rule can ever regress a syntax-valid file!
    if fixes and raw_syn_ok is True:
        _post_tune_ok, _, _ = validate_file_syntax_for_tuning("\n".join(lines_work), tuning_cfg, ext=ext)
        if _post_tune_ok is False:
            lines_work = list(raw_lines_snapshot)
            fixes = []

    # 3. Closed-loop `_map.md`-guided targeted re-OCR if byte count or syntax still mismatches!
    reocr_fixes: List[Dict[str, Any]] = []
    if enable_closed_loop_reocr and ocr_result.get("frames_by_id"):
        repaired_pairs, reocr_fixes = run_closed_loop_targeted_reocr(
            map_file,
            list(zip(line_nums, lines_work)),
            ocr_result.get("line_diagnostics") or {},
            frames_by_id=ocr_result.get("frames_by_id") or {},
        )
        if reocr_fixes:
            lines_work = [t for _, t in repaired_pairs]
            fixes.extend(reocr_fixes)

    # 3B. Reconcile visually-indistinguishable whitespace encodings (literal `\t` tab stops &
    #     invisible 0-pixel spaces on interior/trailing blank lines) when syntax & line counts are 100% exact!
    lines_work, ws_fixes = reconcile_whitespace_encoding_with_map(
        lines_work,
        line_nums,
        map_file,
        tuning_cfg,
        ext=ext,
        line_diagnostics=ocr_result.get("line_diagnostics") or {},
    )
    if ws_fixes:
        fixes.extend(ws_fixes)

    # 4. Syntax / structural validation per file-type tuning profile
    updated_body = "\n".join(lines_work)
    syntax_valid, syntax_error, syntax_error_line = validate_file_syntax_for_tuning(
        updated_body,
        tuning_cfg,
        ext=ext,
    )

    # 5. Build Sandbox/VFS diagnostic report for immediate OCR tuning feedback
    diag_report = diagnose_file_mismatch_from_sandbox(
        map_file,
        updated_body,
        list(zip(line_nums, lines_work)),
        line_diagnostics=ocr_result.get("line_diagnostics") or {},
        syntax_valid=syntax_valid,
        syntax_error=syntax_error,
        syntax_error_line=syntax_error_line,
    )

    # 6. Persist specialist & closed-loop improvements back to `state.document_lines` (ONLY if active project!) & SQLite!
    if fixes:
        is_active_proj_fix = bool(
            not project_id
            or (state.get_current_project_id() and str(project_id) == str(state.get_current_project_id()))
        )
        seen_fix_lns = set()
        for fix_item in fixes:
            ln_fix = int(fix_item["line_number"])
            if ln_fix in seen_fix_lns or ln_fix not in line_nums:
                continue
            seen_fix_lns.add(ln_fix)
            idx_pos = line_nums.index(ln_fix)
            new_val = lines_work[idx_pos]
            fid_keep = str(((ocr_result.get("line_diagnostics") or {}).get(ln_fix) or {}).get("frame_id") or "")
            if is_active_proj_fix:
                existing_ml = state.document_lines.get(ln_fix)
                if existing_ml is not None and hasattr(existing_ml, "meta"):
                    fid_keep = fid_keep or str(existing_ml.meta.get("frame_id") or "")
                    meta_new = dict(existing_ml.meta)
                    meta_new["specialist_fix"] = fix_item["rule_id"]
                    state.document_lines[ln_fix] = state.MasterLine(new_val, **meta_new)
                else:
                    state.document_lines[ln_fix] = new_val
            if project_id:
                try:
                    db.save_document_line(project_id, ln_fix, new_val, confidence=1.0, frame_id=fid_keep, verified=True)
                except Exception:
                    pass

        ocr_result["code_body"] = updated_body
        ocr_result["body_pairs"] = list(zip(line_nums, lines_work))
        ocr_result["ocr_lines"] = len(lines_work)
        ocr_result["ocr_bytes_lf"] = len(updated_body.encode("utf-8"))
        ocr_result["ocr_bytes_crlf"] = len(updated_body.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-8"))
        ocr_result["ocr_chars_lf"] = len(updated_body)
        ocr_result["ocr_chars_crlf"] = len(updated_body.replace("\r\n", "\n").replace("\n", "\r\n"))

    ocr_result["syntax_valid"] = syntax_valid
    ocr_result["syntax_error"] = syntax_error
    ocr_result["tuning_diagnostic"] = diag_report

    return {
        "agent": "filetype_specialist_agent",
        "swarm_profile": profile_id,
        "swarm_profile_label": profile["label"],
        "tuning_config": tuning_cfg.to_dict(),
        "fixes_applied": len(fixes),
        "closed_loop_reocr_fixes": len(reocr_fixes),
        "fix_details": fixes[:25],
        "syntax_valid": syntax_valid,
        "syntax_error": syntax_error,
        "diagnostic": diag_report,
        "updated_body": updated_body,
    }


def _run_sandbox_recreation_agent_sync(
    project_id: str,
    map_file: Dict[str, Any],
    ocr_result: Dict[str, Any],
    *,
    session_id: str,
) -> Dict[str, Any]:
    """
    Agent 2 (Sandbox Recreation Agent):
    Materializes the recreated file into `STORAGE_DIR/sandbox/<session_id>/<project_id>/<normalized_path>`,
    persists to `vfs_files`, and measures exact on-disk file metrics (`lines`, `bytes`, `chars`, `sha256`).
    """
    raw_path = str(
        map_file.get("normalized_path")
        or map_file.get("full_path")
        or (ocr_result.get("start_attrs") or {}).get("path")
        or map_file.get("name")
        or ""
    ).strip()
    rel_path = _sanitize_sandbox_rel_path(raw_path)
    if not rel_path:
        return {
            "agent": "sandbox_agent",
            "sandbox_exists": False,
            "sandbox_path": "",
            "sandbox_lines": 0,
            "sandbox_bytes": 0,
            "sandbox_bytes_crlf": 0,
            "sandbox_chars": 0,
            "sandbox_sha256": "",
            "error": "empty_relative_path",
        }

    safe_sid = sanitize_session_id(session_id)
    safe_pid = re.sub(r"[^a-zA-Z0-9_.\-]+", "_", project_id or "default")
    sandbox_root = config.STORAGE_DIR / "sandbox" / safe_sid / safe_pid
    target_path = sandbox_root / rel_path

    code_body = str(ocr_result.get("code_body") or "")
    exp_lines = int(map_file.get("expected_lines") or 0)
    lines_collected = int(ocr_result.get("lines_collected") or 0)

    # Guard against overwriting sandbox with 0-byte empty stubs when OCR has not yet scanned this file's frames!
    if lines_collected == 0 and exp_lines > 0 and not code_body:
        return {
            "agent": "sandbox_agent",
            "sandbox_exists": target_path.exists() and target_path.stat().st_size > 0,
            "sandbox_path": str(target_path),
            "sandbox_rel_path": rel_path,
            "sandbox_lines": 0,
            "sandbox_bytes": 0,
            "sandbox_bytes_crlf": 0,
            "sandbox_chars": 0,
            "sandbox_sha256": "",
            "skipped_empty_ocr": True,
        }

    target_path.parent.mkdir(parents=True, exist_ok=True)
    # Write normalized LF bytes to sandbox disk
    encoded_lf = code_body.encode("utf-8")
    target_path.write_bytes(encoded_lf)

    disk_bytes = target_path.read_bytes()
    disk_text = disk_bytes.decode("utf-8", errors="replace")
    disk_lines = len(disk_text.split("\n")) if disk_text != "" else 0
    disk_bytes_crlf = len(disk_text.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-8"))
    disk_chars = len(disk_text)
    sha256 = hashlib.sha256(disk_bytes).hexdigest()

    # Also persist into SQLite `vfs_files` so Sandbox IDE reflects the recreated file immediately!
    if project_id:
        try:
            db.save_vfs_files(
                project_id,
                [
                    {
                        "path": str(map_file.get("full_path") or rel_path),
                        "normalized_path": rel_path,
                        "ext": str(map_file.get("file_type") or Path(rel_path).suffix.lower()),
                        "content": disk_text,
                        "start_md_line": int(ocr_result.get("ocr_start_line") or map_file.get("start_line") or 0),
                        "end_md_line": int(ocr_result.get("ocr_end_line") or map_file.get("end_line") or 0),
                        "expected_lines": int(map_file.get("expected_lines") or 0),
                        "actual_lines": disk_lines,
                        "expected_chars": int(map_file.get("expected_chars") or 0),
                        "actual_chars": disk_chars,
                        "tag_status": "verified" if ocr_result.get("markers_paired") else "partial",
                        "source_frame_ids": list(ocr_result.get("covering_frame_ids") or []),
                        "metadata": {
                            "sandbox_path": str(target_path),
                            "sandbox_bytes": len(disk_bytes),
                            "sandbox_sha256": sha256,
                            "file_number": int(map_file.get("file_number") or 0),
                        },
                    }
                ],
                replace_existing=False,
            )
        except Exception:
            pass

    return {
        "agent": "sandbox_agent",
        "sandbox_exists": target_path.exists(),
        "sandbox_path": str(target_path),
        "sandbox_rel_path": rel_path,
        "sandbox_lines": disk_lines,
        "sandbox_bytes": len(disk_bytes),
        "sandbox_bytes_crlf": disk_bytes_crlf,
        "sandbox_chars": disk_chars,
        "sandbox_sha256": sha256,
    }


def _run_attribute_comparison_agent_sync(
    map_file: Dict[str, Any],
    ocr_result: Dict[str, Any],
    sandbox_result: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Agent 3 (`_map.md` Attribute Comparison & Accuracy Agent):
    Compares EVERY `_map.md` JSON attribute for the file (`#`, `dir_path`, `name`, `path`,
    `startLine`, `endLine`, `lines`, `bytes`, `markers`, `sandbox`) against OCR + recreated
    sandbox file, producing detailed comparison statistics for the left sidebar file chip!
    """
    exp_fnum = int(map_file.get("file_number") or 0)
    exp_dir = str(map_file.get("dir_path") or "").strip().replace("\\", "/")
    exp_name = str(map_file.get("name") or "").strip()
    exp_path = str(map_file.get("full_path") or map_file.get("normalized_path") or "").strip().replace("\\", "/")
    exp_start = int(map_file.get("start_line") or 0)
    exp_end = int(map_file.get("end_line") or 0)
    exp_lines = int(map_file.get("expected_lines") or 0)
    exp_bytes = int(map_file.get("expected_bytes") or 0)
    exp_chars = int(map_file.get("expected_chars") or 0)

    start_attrs = ocr_result.get("start_attrs") or {}
    det_path = str(start_attrs.get("path") or "").strip().replace("\\", "/")
    det_name = det_path.split("/")[-1] if det_path else (sandbox_result.get("sandbox_rel_path", "").split("/")[-1] if sandbox_result.get("sandbox_rel_path") else "")
    det_dir = det_path.rsplit("/", 1)[0] if "/" in det_path else ""
    det_fnum = int(start_attrs.get("file_number") or 0)
    det_start = int(ocr_result.get("ocr_start_line") or 0)
    det_end = int(ocr_result.get("ocr_end_line") or 0)
    det_lines = int(ocr_result.get("ocr_lines") or 0)
    sbx_exists = bool(sandbox_result.get("sandbox_exists"))
    sbx_lines = int(sandbox_result.get("sandbox_lines") or 0)
    sbx_bytes_lf = int(sandbox_result.get("sandbox_bytes") or 0)
    sbx_bytes_crlf = int(sandbox_result.get("sandbox_bytes_crlf") or sbx_bytes_lf)
    sbx_chars = int(sandbox_result.get("sandbox_chars") or 0)

    attribute_checks: Dict[str, Dict[str, Any]] = {}
    mismatch_reasons: List[str] = []

    # 1. File Number (`#`)
    if exp_fnum > 0:
        fnum_ok = (det_fnum == exp_fnum) if det_fnum > 0 else bool(ocr_result.get("markers_paired"))
        attribute_checks["file_number"] = {
            "expected": exp_fnum,
            "actual": det_fnum or exp_fnum,
            "delta": (det_fnum - exp_fnum) if det_fnum > 0 else 0,
            "matched": fnum_ok,
        }
        if not fnum_ok:
            mismatch_reasons.append(f"file # mismatch (map={exp_fnum} vs ocr={det_fnum})")

    # 2. Directory path (`directoryStructure[].path`)
    if exp_dir:
        norm_exp_dir = exp_dir.strip("/").lower()
        norm_det_dir = det_dir.strip("/").lower()
        dir_ok = bool(
            norm_det_dir == norm_exp_dir
            or norm_det_dir.endswith(f"/{norm_exp_dir}")
            or (not norm_det_dir and sbx_exists)
        )
        attribute_checks["dir_path"] = {
            "expected": exp_dir,
            "actual": det_dir or exp_dir,
            "matched": dir_ok,
        }
        if not dir_ok:
            mismatch_reasons.append(f"dir mismatch (map={exp_dir} vs ocr={det_dir})")

    # 3. File Name (`name`)
    if exp_name:
        name_ok = bool(det_name and det_name.lower() == exp_name.lower())
        attribute_checks["name"] = {
            "expected": exp_name,
            "actual": det_name or "",
            "matched": name_ok,
        }
        if not name_ok:
            mismatch_reasons.append(f"name mismatch (map={exp_name} vs ocr={det_name})")

    # 4. Path (`code_scan_index.path`)
    if exp_path:
        p_exp_n = normalize_vfs_path(exp_path).lower()
        p_det_n = normalize_vfs_path(det_path).lower() if det_path else ""
        path_ok = bool(p_det_n and (p_det_n == p_exp_n or p_det_n.endswith(f"/{p_exp_n}") or p_exp_n.endswith(f"/{p_det_n}")))
        attribute_checks["path"] = {
            "expected": exp_path,
            "actual": det_path or "",
            "matched": path_ok,
        }
        if not path_ok:
            mismatch_reasons.append(f"path mismatch (map={exp_path} vs ocr={det_path or 'missing'})")

    # 5. Start MD Line (`startLine`)
    if exp_start > 0:
        start_delta = (det_start - exp_start) if det_start > 0 else -exp_start
        # Allow heading vs START tag offset of 0..1 line when heading is right above START marker
        start_ok = bool(det_start > 0 and abs(start_delta) <= 1)
        attribute_checks["start_line"] = {
            "expected": exp_start,
            "actual": det_start,
            "delta": start_delta,
            "matched": start_ok,
        }
        if not start_ok:
            mismatch_reasons.append(f"startLine mismatch (map=L{exp_start} vs ocr=L{det_start})")

    # 6. End MD Line (`endLine`)
    if exp_end > 0:
        end_delta = (det_end - exp_end) if det_end > 0 else -exp_end
        end_ok = bool(det_end > 0 and abs(end_delta) <= 1)
        attribute_checks["end_line"] = {
            "expected": exp_end,
            "actual": det_end,
            "delta": end_delta,
            "matched": end_ok,
        }
        if not end_ok:
            mismatch_reasons.append(f"endLine mismatch (map=L{exp_end} vs ocr=L{det_end})")

    # 7. Code Lines (`code_scan_index.lines`)
    lines_ok = (det_lines == exp_lines and sbx_lines == exp_lines) if exp_lines > 0 else True
    lines_delta = det_lines - exp_lines if exp_lines > 0 else 0
    attribute_checks["lines"] = {
        "expected": exp_lines,
        "actual": det_lines,
        "sandbox_actual": sbx_lines,
        "delta": lines_delta,
        "matched": lines_ok,
    }
    if not lines_ok:
        mismatch_reasons.append(f"lines mismatch (map={exp_lines} vs ocr={det_lines}, sbx={sbx_lines})")

    # 8. Byte Size (`code_scan_index.bytes`, allowing LF/CRLF and optional EOF newline)
    from services.file_type_ocr_tuner import exact_lf_crlf_match as _exact_eol_match

    bytes_ok, chosen_bytes, bytes_delta, bytes_eol_mode = _exact_eol_match(
        exp_bytes,
        int(ocr_result.get("ocr_bytes_lf") or 0),
        int(ocr_result.get("ocr_bytes_crlf") or 0),
    )
    sbx_bytes_ok, chosen_sbx_bytes, _, _ = _exact_eol_match(exp_bytes, sbx_bytes_lf, sbx_bytes_crlf)
    bytes_both_ok = bool(bytes_ok and sbx_bytes_ok)
    attribute_checks["size"] = {
        "expected": exp_bytes,
        "actual": chosen_bytes,
        "sandbox_actual": chosen_sbx_bytes,
        "delta": bytes_delta,
        "eol_mode": bytes_eol_mode,
        "matched": bytes_both_ok,
    }
    if not bytes_both_ok:
        mismatch_reasons.append(f"bytes mismatch (map={exp_bytes}B vs ocr={chosen_bytes}B, sbx={chosen_sbx_bytes}B, delta={bytes_delta:+d})")

    # 9. Chars (only enforced if declared > 0; honor true UTF-8 multi-byte char delta when `expected_chars`
    #    was defaulted from `expected_bytes` — e.g. `eslint.config.ts` has 2537 bytes / 2535 chars for `—`!)
    if exp_chars > 0:
        utf8_extra = max(0, int(ocr_result.get("ocr_bytes_lf") or 0) - int(ocr_result.get("ocr_chars_lf") or 0))
        start_chars_decl = int(start_attrs.get("chars") or 0)
        eff_exp_chars = (
            start_chars_decl
            if (start_chars_decl > 0 and start_chars_decl != exp_bytes)
            else (exp_chars - utf8_extra if (exp_chars == exp_bytes and utf8_extra > 0 and bytes_ok) else exp_chars)
        )
        chars_ok, chosen_chars, chars_delta, _ = _exact_eol_match(
            eff_exp_chars,
            int(ocr_result.get("ocr_chars_lf") or 0),
            int(ocr_result.get("ocr_chars_crlf") or 0),
        )
        attribute_checks["chars"] = {
            "expected": eff_exp_chars,
            "actual": chosen_chars,
            "sandbox_actual": sbx_chars,
            "delta": chars_delta,
            "matched": chars_ok,
        }
        if not chars_ok:
            mismatch_reasons.append(f"chars mismatch (map={eff_exp_chars} vs ocr={chosen_chars})")
    else:
        # Honor the same EOL convention (`crlf`, `crlf_eof`, `lf_eof`, `lf`) matched by `bytes`
        # so part-level `sum(ocr_chars)` accurately matches `_map.md` `partTotalChars`!
        c_lf = int(ocr_result.get("ocr_chars_lf") or 0)
        c_crlf = int(ocr_result.get("ocr_chars_crlf") or 0)
        if bytes_eol_mode == "crlf_eof":
            chosen_chars = c_crlf + 2
        elif bytes_eol_mode == "crlf":
            chosen_chars = c_crlf
        elif bytes_eol_mode == "lf_eof":
            chosen_chars = c_lf + 1
        else:
            chosen_chars = c_lf

    # 10. Boundary Markers Paired (`CODESCAN_FILE_START` + `CODESCAN_FILE_END`)
    markers_ok = bool(ocr_result.get("markers_paired"))
    attribute_checks["markers"] = {
        "expected": "2/2",
        "actual": "2/2" if markers_ok else ("1/2" if ocr_result.get("has_start_marker") else "0/2"),
        "matched": markers_ok,
    }
    if not markers_ok:
        mismatch_reasons.append("CODESCAN_FILE_START/END markers not paired")

    # 11. Sandbox File Recreated & Verified on Disk
    sandbox_matched = bool(sbx_exists and lines_ok and sbx_bytes_ok)
    attribute_checks["sandbox"] = {
        "expected": f"{exp_lines}L/{exp_bytes}B" if exp_bytes > 0 else "recreated",
        "actual": f"{sbx_lines}L/{chosen_sbx_bytes}B" if sbx_exists else "missing",
        "matched": sandbox_matched,
    }
    if not sandbox_matched:
        mismatch_reasons.append(f"sandbox verification mismatch (exists={sbx_exists}, sbx={sbx_lines}L/{chosen_sbx_bytes}B)")

    # 12. File-Type Syntax Integrity (JSON/JSONC, TS/JS delimiters, Python AST, YAML, PS1)
    syn_valid = ocr_result.get("syntax_valid")
    if syn_valid is not None:
        attribute_checks["syntax_valid"] = {
            "expected": True,
            "actual": bool(syn_valid),
            "error": str(ocr_result.get("syntax_error") or ""),
            "matched": bool(syn_valid),
        }
        if not syn_valid:
            mismatch_reasons.append(f"syntax invalid ({str(ocr_result.get('syntax_error') or 'parse error')[:100]})")

    compared_cnt = len(attribute_checks)
    matched_cnt = sum(1 for c in attribute_checks.values() if c.get("matched"))
    mismatched_cnt = compared_cnt - matched_cnt
    acc_pct = round(100.0 * matched_cnt / max(1, compared_cnt), 1)
    all_matched = bool(compared_cnt > 0 and mismatched_cnt == 0)

    ver_status = "matched" if all_matched else ("partial" if matched_cnt >= max(1, compared_cnt // 2) else "mismatch")

    return {
        "agent": "attribute_compare_agent",
        "verification_status": ver_status,
        "swarm_status": "verified" if all_matched else ver_status,
        "map_accurate": all_matched,
        "sandbox_matched": sandbox_matched,
        "attributes_compared": compared_cnt,
        "attributes_matched": matched_cnt,
        "attributes_mismatched": mismatched_cnt,
        "accuracy_pct": acc_pct,
        "chosen_bytes": chosen_bytes,
        "chosen_chars": chosen_chars,
        "attribute_checks": attribute_checks,
        "mismatch_reasons": mismatch_reasons,
    }


class FileVerificationSwarmCoordinator:
    """
    Session-aware bounded background agent swarm verifying files as soon as their
    markers / `_map.md` `[startLine .. endLine]` spans are captured.
    """

    def __init__(self, max_concurrency: int = 3) -> None:
        self._max_concurrency = max(1, int(max_concurrency))
        self._tasks: Dict[Tuple[str, str, int], asyncio.Task] = {}
        self._semaphores: Dict[int, asyncio.Semaphore] = {}

    def _get_semaphore(self) -> asyncio.Semaphore:
        loop_id = id(asyncio.get_running_loop())
        sem = self._semaphores.get(loop_id)
        if sem is None:
            sem = asyncio.Semaphore(self._max_concurrency)
            self._semaphores[loop_id] = sem
        return sem

    def _merge_entry_into_project_codescan_index(
        self,
        project_id: str,
        map_file: Dict[str, Any],
        ocr_res: Dict[str, Any],
        sbx_res: Dict[str, Any],
        cmp_res: Dict[str, Any],
        *,
        duration_ms: int,
        specialist_res: Optional[Dict[str, Any]] = None,
        triage_res: Optional[Dict[str, Any]] = None,
    ) -> Optional[Dict[str, Any]]:
        """Updates SQLite `projects.codescan_index` + live telemetry for instant sidebar chip rendering."""
        if not project_id:
            return None
        with _CODESCAN_INDEX_SYNC_LOCK:
            return self._sync_file_verification_to_codescan_index_locked(
                project_id,
                map_file,
                ocr_res,
                sbx_res,
                cmp_res,
                duration_ms=duration_ms,
                specialist_res=specialist_res,
                triage_res=triage_res,
            )

    def _sync_file_verification_to_codescan_index_locked(
        self,
        project_id: str,
        map_file: Dict[str, Any],
        ocr_res: Dict[str, Any],
        sbx_res: Dict[str, Any],
        cmp_res: Dict[str, Any],
        *,
        duration_ms: int,
        specialist_res: Optional[Dict[str, Any]] = None,
        triage_res: Optional[Dict[str, Any]] = None,
    ) -> Optional[Dict[str, Any]]:
        proj = db.get_project(project_id)
        if not proj:
            return None
        existing = list(proj.get("codescan_index") or [])
        target_fnum = int(map_file.get("file_number") or 0)
        target_norm = str(map_file.get("normalized_path") or map_file.get("full_path") or "").strip().replace("\\", "/").lower()
        now_iso = datetime.now().isoformat()

        spec = specialist_res or {}
        triage = triage_res or {}
        awaiting_ocr = bool(sbx_res.get("skipped_empty_ocr"))
        eff_ver_status = "pending" if awaiting_ocr else cmp_res["verification_status"]
        eff_swarm_status = "awaiting_ocr" if awaiting_ocr else cmp_res["swarm_status"]

        swarm_stats = {
            "status": eff_swarm_status,
            "compared": cmp_res["attributes_compared"],
            "matched": cmp_res["attributes_matched"],
            "mismatched": cmp_res["attributes_mismatched"],
            "accuracy_pct": 0.0 if awaiting_ocr else cmp_res["accuracy_pct"],
            "map_accurate": False if awaiting_ocr else cmp_res["map_accurate"],
            "sandbox_exists": bool(sbx_res.get("sandbox_exists")),
            "sandbox_path": str(sbx_res.get("sandbox_rel_path") or sbx_res.get("sandbox_path") or ""),
            "sandbox_lines": int(sbx_res.get("sandbox_lines") or 0),
            "sandbox_bytes": int(sbx_res.get("sandbox_bytes") or 0),
            "sandbox_chars": int(sbx_res.get("sandbox_chars") or 0),
            "sandbox_matched": False if awaiting_ocr else bool(cmp_res.get("sandbox_matched")),
            "swarm_profile": str(spec.get("swarm_profile") or triage.get("swarm_profile") or ""),
            "swarm_profile_label": str(spec.get("swarm_profile_label") or triage.get("swarm_profile_label") or ""),
            "specialist_fixes": int(spec.get("fixes_applied") or 0),
            "syntax_valid": spec.get("syntax_valid"),
            "syntax_error": str(spec.get("syntax_error") or ""),
            "value_tier": str(triage.get("value_tier") or "high"),
            "value_alert": bool(triage.get("should_alert", False)),
            "value_alert_category": str(triage.get("alert_category") or ""),
            "value_alert_reason": str(triage.get("reason") or ""),
            "value_recommended_action": str(triage.get("recommended_action") or "keep"),
            "duration_ms": duration_ms,
            "completed_at": now_iso,
        }

        patch_fields = {
            "file_number": target_fnum,
            "path": str(map_file.get("full_path") or map_file.get("normalized_path") or ""),
            "normalized_path": str(map_file.get("normalized_path") or map_file.get("full_path") or ""),
            "short_name": str(map_file.get("name") or ""),
            "dir_path": str(map_file.get("dir_path") or ""),
            "start_line": int(map_file.get("start_line") or 0),
            "end_line": int(map_file.get("end_line") or 0),
            "lines": int(map_file.get("expected_lines") or 0),
            "size": int(map_file.get("expected_bytes") or 0),
            "chars": int(map_file.get("expected_chars") or 0),
            "type": str(map_file.get("file_type") or ""),
            "scanned": not awaiting_ocr,
            "markers_paired": bool(ocr_res.get("markers_paired")),
            "start_marker_detected": bool(ocr_res.get("has_start_marker")),
            "actual_start_line": int(ocr_res.get("ocr_start_line") or 0),
            "actual_end_line": int(ocr_res.get("ocr_end_line") or 0),
            "actual_lines": int(ocr_res.get("ocr_lines") or 0),
            "actual_size": int(cmp_res.get("chosen_bytes") or 0),
            "actual_chars": int(cmp_res.get("chosen_chars") or 0),
            "verification_status": eff_ver_status,
            "attribute_checks": cmp_res["attribute_checks"],
            "mismatch_reasons": [] if awaiting_ocr else cmp_res["mismatch_reasons"],
            "source_frame_ids": list(ocr_res.get("covering_frame_ids") or []),
            "swarm_status": eff_swarm_status,
            "swarm_stats": swarm_stats,
            "value_triage": triage if triage.get("should_alert") else None,
        }

        updated_entry: Optional[Dict[str, Any]] = None
        for i, ent in enumerate(existing):
            if not isinstance(ent, dict):
                continue
            ent_fnum = int(ent.get("file_number") or 0)
            ent_norm = str(ent.get("normalized_path") or ent.get("path") or "").strip().replace("\\", "/").lower()
            if (target_fnum > 0 and ent_fnum == target_fnum) or (target_norm and ent_norm == target_norm):
                merged = {**ent, **patch_fields}
                existing[i] = merged
                updated_entry = merged
                break
        if updated_entry is None:
            updated_entry = dict(patch_fields)
            existing.append(updated_entry)
            existing.sort(key=lambda e: int(e.get("file_number") or 0))

        db.update_project_codescan_index(project_id, existing, merge=False)
        summary = {
            "total": len(existing),
            "matched": sum(1 for e in existing if e.get("verification_status") == "matched"),
            "mismatch": sum(1 for e in existing if e.get("verification_status") in ("mismatch", "error", "partial")),
            "skipped": sum(1 for e in existing if e.get("skipped") or e.get("verification_status") == "skipped"),
            "pending": sum(1 for e in existing if e.get("verification_status") in ("pending", "undetermined")),
            "has_index": len(existing) > 0,
        }
        if not state.get_current_project_id() or str(project_id) == str(state.get_current_project_id()):
            state.latest_telemetry["codescan_index"] = existing
            state.latest_telemetry["codescan_index_summary"] = summary
            state.latest_telemetry["codescan_index_project_id"] = project_id
        return {"entry": updated_entry, "codescan_index": existing, "summary": summary}

    async def verify_single_file(
        self,
        project_id: str,
        map_file: Dict[str, Any],
        *,
        session_id: Optional[str] = None,
        run_rapidocr_on_missing: bool = True,
        broadcast: bool = True,
        raise_on_mismatch: bool = False,
        fast_deterministic_only: bool = False,
    ) -> Dict[str, Any]:
        """Executes the full 3-agent swarm (OCR -> Sandbox -> Attribute Compare) for ONE file."""
        sid = sanitize_session_id(session_id or get_current_session_id())
        t0 = time.perf_counter()
        tok = set_current_session_id(sid)
        try:
            bundle_id = str(map_file.get("bundle_id") or "")
            part_index = int(map_file.get("part_index") or 1)
            file_number = int(map_file.get("file_number") or 0)
            file_path = str(map_file.get("full_path") or map_file.get("normalized_path") or map_file.get("name") or "")

            # Mark in-progress in session DB & notify sidebar chip immediately
            if bundle_id and file_number > 0:
                try:
                    session_db_manager.update_map_file_verification(
                        bundle_id,
                        part_index,
                        file_number,
                        {"project_id": project_id, "swarm_status": "verifying"},
                        session_id=sid,
                    )
                except Exception:
                    pass

            sem = self._get_semaphore()
            # Fetch full part `_map.md` file list once so Fast OCR can lock sibling file wrappers on shared frames
            part_map_files_all: List[Dict[str, Any]] = []
            try:
                _, _, part_map_files_all = ensure_project_map_files_seeded(project_id, session_id=sid)
            except Exception:
                part_map_files_all = [map_file]

            async with sem:
                # Agent 1: `_map.md`-Guided Fast Dark-Mode Monospace OCR Agent
                ocr_res = await asyncio.to_thread(
                    _run_file_ocr_agent_sync,
                    project_id,
                    map_file,
                    session_id=sid,
                    run_rapidocr_on_missing=run_rapidocr_on_missing,
                    part_map_files=part_map_files_all,
                )
                # Agent 0/2: File-Type Specialist Post-Processor + Value Triage Agent
                specialist_res = await asyncio.to_thread(
                    _run_filetype_specialist_agent_sync,
                    project_id,
                    map_file,
                    ocr_res,
                    enable_closed_loop_reocr=(not fast_deterministic_only),
                )
                triage_res = await asyncio.to_thread(
                    assess_file_reproduction_value,
                    map_file,
                    content_sample=str(ocr_res.get("code_body") or "")[:4096],
                )
                # Agent 3: Guarded Sandbox Recreation Agent (never overwrites with 0-byte empty OCR stubs!)
                sbx_res = await asyncio.to_thread(
                    _run_sandbox_recreation_agent_sync,
                    project_id,
                    map_file,
                    ocr_res,
                    session_id=sid,
                )
                # Agent 4: `_map.md` Attribute Comparison & Accuracy Agent
                cmp_res = await asyncio.to_thread(
                    _run_attribute_comparison_agent_sync,
                    map_file,
                    ocr_res,
                    sbx_res,
                )

                # Closed-Loop Stale-Line Escalation: if initial verification from cached SQLite `document_lines`
                # failed (`not map_accurate`) and we did NOT freshly scan this file's covering frames in this pass
                # (so `y_top`/`y_bottom`/`est_monospace_chars` were missing), automatically rescan the covering
                # frames with our latest `_map.md`-guided dark-mode monospace OCR + closed-loop targeted re-OCR!
                if (
                    run_rapidocr_on_missing
                    and not fast_deterministic_only
                    and not cmp_res.get("map_accurate")
                    and not ocr_res.get("frames_ocr_ran")
                    and ocr_res.get("covering_frame_ids")
                    and len(ocr_res.get("covering_frame_ids") or []) <= 120
                ):
                    ocr_res_fresh = await asyncio.to_thread(
                        _run_file_ocr_agent_sync,
                        project_id,
                        map_file,
                        session_id=sid,
                        run_rapidocr_on_missing=True,
                        force_rescan_frames=True,
                        part_map_files=part_map_files_all,
                    )
                    spec_fresh = await asyncio.to_thread(
                        _run_filetype_specialist_agent_sync,
                        project_id,
                        map_file,
                        ocr_res_fresh,
                    )
                    sbx_fresh = await asyncio.to_thread(
                        _run_sandbox_recreation_agent_sync,
                        project_id,
                        map_file,
                        ocr_res_fresh,
                        session_id=sid,
                    )
                    cmp_fresh = await asyncio.to_thread(
                        _run_attribute_comparison_agent_sync,
                        map_file,
                        ocr_res_fresh,
                        sbx_fresh,
                    )
                    # Accept the fresh rescan whenever it matches or improves accuracy / byte delta
                    old_d = abs(int(cmp_res.get("chosen_bytes", 0)) - int(map_file.get("expected_bytes") or 0))
                    new_d = abs(int(cmp_fresh.get("chosen_bytes", 0)) - int(map_file.get("expected_bytes") or 0))
                    if cmp_fresh.get("map_accurate") or (cmp_fresh.get("accuracy_pct", 0) >= cmp_res.get("accuracy_pct", 0) and new_d <= old_d):
                        ocr_res, specialist_res, sbx_res, cmp_res = ocr_res_fresh, spec_fresh, sbx_fresh, cmp_fresh

            dur_ms = max(1, int((time.perf_counter() - t0) * 1000))
            awaiting_ocr = bool(sbx_res.get("skipped_empty_ocr"))
            eff_swarm_status = "awaiting_ocr" if awaiting_ocr else cmp_res["swarm_status"]

            # Persist per-file comparison stats into dynamic session DB (`map_files` + `file_verification_runs`)
            if bundle_id and file_number > 0:
                await asyncio.to_thread(
                    session_db_manager.update_map_file_verification,
                    bundle_id,
                    part_index,
                    file_number,
                    {
                        "project_id": project_id,
                        "swarm_status": eff_swarm_status,
                        "ocr_start_line": ocr_res["ocr_start_line"],
                        "ocr_end_line": ocr_res["ocr_end_line"],
                        "ocr_lines": ocr_res["ocr_lines"],
                        "ocr_bytes": cmp_res["chosen_bytes"],
                        "ocr_chars": cmp_res["chosen_chars"],
                        "ocr_path": str((ocr_res.get("start_attrs") or {}).get("path") or ""),
                        "markers_paired": ocr_res["markers_paired"],
                        "sandbox_path": sbx_res.get("sandbox_path", ""),
                        "sandbox_exists": sbx_res.get("sandbox_exists", False),
                        "sandbox_lines": sbx_res.get("sandbox_lines", 0),
                        "sandbox_bytes": sbx_res.get("sandbox_bytes", 0),
                        "sandbox_chars": sbx_res.get("sandbox_chars", 0),
                        "sandbox_sha256": sbx_res.get("sandbox_sha256", ""),
                        "map_accurate": False if awaiting_ocr else cmp_res["map_accurate"],
                        "attributes_compared": cmp_res["attributes_compared"],
                        "attributes_matched": 0 if awaiting_ocr else cmp_res["attributes_matched"],
                        "attributes_mismatched": cmp_res["attributes_mismatched"],
                        "accuracy_pct": 0.0 if awaiting_ocr else cmp_res["accuracy_pct"],
                        "attribute_comparison": cmp_res["attribute_checks"],
                        "source_frame_ids": ocr_res["covering_frame_ids"],
                        "mismatch_reasons": [] if awaiting_ocr else cmp_res["mismatch_reasons"],
                    },
                    session_id=sid,
                )

            run_id = f"swarm_{project_id}_{file_number}_{uuid.uuid4().hex[:8]}"
            await asyncio.to_thread(
                session_db_manager.record_file_verification_run,
                {
                    "run_id": run_id,
                    "project_id": project_id,
                    "bundle_id": bundle_id,
                    "part_index": part_index,
                    "file_number": file_number,
                    "file_path": file_path,
                    "status": eff_swarm_status,
                    "ocr_agent": {k: v for k, v in ocr_res.items() if k not in ("code_body", "body_pairs")},
                    "sandbox_agent": sbx_res,
                    "attribute_compare": {
                        **cmp_res,
                        "specialist": {k: v for k, v in specialist_res.items() if k != "updated_body"},
                        "value_triage": triage_res,
                    },
                    "map_accuracy": {
                        "map_accurate": False if awaiting_ocr else cmp_res["map_accurate"],
                        "accuracy_pct": 0.0 if awaiting_ocr else cmp_res["accuracy_pct"],
                    },
                    "duration_ms": dur_ms,
                },
                session_id=sid,
            )

            # Update SQLite `projects.codescan_index` + live telemetry for left sidebar file chips
            merged_cs = await asyncio.to_thread(
                self._merge_entry_into_project_codescan_index,
                project_id,
                map_file,
                ocr_res,
                sbx_res,
                cmp_res,
                duration_ms=dur_ms,
                specialist_res=specialist_res,
                triage_res=triage_res,
            )

            # Roll up Part & Bundle accuracy against `_map.md` JSON
            accuracy_rollup = await asyncio.to_thread(
                evaluate_map_json_accuracy_vs_ocr,
                project_id,
                session_id=sid,
            )

            result = {
                "status": "success",
                "run_id": run_id,
                "session_id": sid,
                "project_id": project_id,
                "bundle_id": bundle_id,
                "part_index": part_index,
                "file_number": file_number,
                "file_path": file_path,
                "verification_status": "pending" if awaiting_ocr else cmp_res["verification_status"],
                "swarm_status": eff_swarm_status,
                "swarm_profile": specialist_res.get("swarm_profile"),
                "specialist": {k: v for k, v in specialist_res.items() if k != "updated_body"},
                "value_triage": triage_res,
                "map_accurate": False if awaiting_ocr else cmp_res["map_accurate"],
                "sandbox_matched": False if awaiting_ocr else cmp_res["sandbox_matched"],
                "attributes_compared": cmp_res["attributes_compared"],
                "attributes_matched": 0 if awaiting_ocr else cmp_res["attributes_matched"],
                "attributes_mismatched": cmp_res["attributes_mismatched"],
                "accuracy_pct": 0.0 if awaiting_ocr else cmp_res["accuracy_pct"],
                "attribute_checks": cmp_res["attribute_checks"],
                "mismatch_reasons": [] if awaiting_ocr else cmp_res["mismatch_reasons"],
                "sandbox": sbx_res,
                "entry": (merged_cs or {}).get("entry"),
                "part_accuracy": accuracy_rollup.get("part_accuracy"),
                "bundle_accuracy": accuracy_rollup.get("bundle_accuracy"),
                "duration_ms": dur_ms,
            }

            if broadcast:
                try:
                    await state.ws_manager.broadcast({
                        "type": "file_swarm_verified",
                        "project_id": project_id,
                        "bundle_id": bundle_id,
                        "part_index": part_index,
                        "file_number": file_number,
                        "file_path": file_path,
                        "entry": (merged_cs or {}).get("entry"),
                        "codescan_index": (merged_cs or {}).get("codescan_index"),
                        "codescan_index_summary": (merged_cs or {}).get("summary"),
                        "part_accuracy": accuracy_rollup.get("part_accuracy"),
                        "bundle_accuracy": accuracy_rollup.get("bundle_accuracy"),
                    })
                    if merged_cs:
                        await state.ws_manager.broadcast({
                            "type": "codescan_index_updated",
                            "project_id": project_id,
                            "codescan_index": merged_cs["codescan_index"],
                            "codescan_index_summary": merged_cs["summary"],
                        })
                except Exception:
                    pass

            if raise_on_mismatch and not result["map_accurate"]:
                from services.file_type_ocr_tuner import MapAttributeMismatchError
                reasons_str = "; ".join(result.get("mismatch_reasons") or ["attribute mismatch"])
                raise MapAttributeMismatchError(
                    f"_map.md attribute mismatch for file #{file_number} '{file_path}': {reasons_str}",
                    scope="file",
                    project_id=project_id,
                    bundle_id=bundle_id,
                    part_index=part_index,
                    mismatches=[{
                        "level": "file",
                        "file_number": file_number,
                        "path": file_path,
                        "file_type": str(map_file.get("file_type") or ""),
                        "reasons": result.get("mismatch_reasons") or [],
                        "attribute_checks": result.get("attribute_checks") or {},
                        "diagnostic": (specialist_res or {}).get("diagnostic"),
                    }],
                )

            return result
        finally:
            reset_current_session_id(tok)

    def enqueue_file(
        self,
        project_id: str,
        map_file: Dict[str, Any],
        *,
        session_id: Optional[str] = None,
        run_rapidocr_on_missing: bool = True,
        broadcast: bool = True,
        fast_deterministic_only: bool = False,
    ) -> asyncio.Task:
        """Schedules a single file verification agent swarm task in the background."""
        sid = sanitize_session_id(session_id or get_current_session_id())
        fnum = int(map_file.get("file_number") or 0)
        key = (sid, project_id, fnum)
        existing = self._tasks.get(key)
        if existing is not None and not existing.done():
            return existing

        task = asyncio.create_task(
            self.verify_single_file(
                project_id,
                map_file,
                session_id=sid,
                run_rapidocr_on_missing=run_rapidocr_on_missing,
                broadcast=broadcast,
                fast_deterministic_only=fast_deterministic_only,
            )
        )
        self._tasks[key] = task

        def _cleanup(done_t: asyncio.Task) -> None:
            if self._tasks.get(key) is done_t:
                self._tasks.pop(key, None)

        task.add_done_callback(_cleanup)
        return task

    async def verify_project_files(
        self,
        project_id: str,
        *,
        file_numbers: Optional[List[int]] = None,
        session_id: Optional[str] = None,
        run_rapidocr_on_missing: bool = True,
        broadcast: bool = True,
        raise_on_mismatch: bool = False,
        fast_deterministic_only: bool = False,
        skip_already_matched: bool = False,
    ) -> Dict[str, Any]:
        """Runs the bounded background swarm across all (or selected) `_map.md` files of a part."""
        sid = sanitize_session_id(session_id or get_current_session_id())
        bid, pno, map_files = ensure_project_map_files_seeded(project_id, session_id=sid)
        if file_numbers is not None:
            allowed = {int(n) for n in file_numbers}
            targets = [mf for mf in map_files if int(mf.get("file_number") or 0) in allowed]
        else:
            targets = list(map_files)
        if skip_already_matched:
            p_row_skip = db.get_project(project_id) or {}
            matched_nums = {
                int(e.get("file_number") or 0)
                for e in (p_row_skip.get("codescan_index") or [])
                if isinstance(e, dict) and str(e.get("verification_status") or "").lower() == "matched"
            }
            targets = [mf for mf in targets if int(mf.get("file_number") or 0) not in matched_nums]

        tasks = [
            self.enqueue_file(
                project_id,
                mf,
                session_id=sid,
                run_rapidocr_on_missing=run_rapidocr_on_missing,
                broadcast=broadcast,
                fast_deterministic_only=fast_deterministic_only,
            )
            for mf in targets
        ]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        clean_results: List[Dict[str, Any]] = []
        errors: List[str] = []
        for r in results:
            if isinstance(r, Exception):
                errors.append(str(r))
            elif isinstance(r, dict):
                clean_results.append(r)

        accuracy = await asyncio.to_thread(
            evaluate_map_json_accuracy_vs_ocr,
            project_id,
            session_id=sid,
            raise_on_mismatch=raise_on_mismatch,
        )
        return {
            "status": "success" if not errors else "partial",
            "session_id": sid,
            "project_id": project_id,
            "bundle_id": bid,
            "part_index": pno,
            "files_processed": len(clean_results),
            "files_matched": sum(1 for r in clean_results if r.get("map_accurate")),
            "errors": errors,
            "results": clean_results,
            "part_accuracy": accuracy.get("part_accuracy"),
            "bundle_accuracy": accuracy.get("bundle_accuracy"),
            "hierarchy_validation": accuracy.get("hierarchy_validation"),
        }

    async def wait_for_project_files(
        self,
        project_id: str,
        *,
        session_id: Optional[str] = None,
        timeout_s: float = 120.0,
    ) -> Dict[str, Any]:
        """
        Part/Bundle Gate: awaits all in-flight file verification swarm tasks for `project_id`
        before allowing transition to the next part or bundle completion!
        """
        sid = sanitize_session_id(session_id or get_current_session_id())
        pending = [
            t for (t_sid, t_pid, _), t in list(self._tasks.items())
            if t_sid == sid and t_pid == project_id and not t.done()
        ]
        if not pending:
            return {"waited": 0, "completed": 0, "timed_out": False}
        done, not_done = await asyncio.wait(pending, timeout=max(1.0, float(timeout_s)))
        return {
            "waited": len(pending),
            "completed": len(done),
            "timed_out": len(not_done) > 0,
            "still_pending": len(not_done),
        }

    def purge_project(self, project_id: str, *, session_id: Optional[str] = None) -> int:
        """Cancels and removes all in-flight background verification swarm tasks for `project_id`."""
        if not project_id:
            return 0
        eff_sid = sanitize_session_id(session_id) if session_id else None
        cancelled = 0
        for key, task in list(self._tasks.items()):
            t_sid, t_pid, _ = key
            if t_pid == project_id and (eff_sid is None or t_sid == eff_sid):
                self._tasks.pop(key, None)
                if not task.done():
                    task.cancel()
                    cancelled += 1
        try:
            from services.part_fast_ocr_engine import clear_part_frame_cache
            clear_part_frame_cache()
        except Exception:
            pass
        return cancelled

    def purge_session(self, session_id: str) -> int:
        """Cancels and removes all in-flight background verification swarm tasks for `session_id`."""
        eff_sid = sanitize_session_id(session_id)
        cancelled = 0
        for key, task in list(self._tasks.items()):
            t_sid, _, _ = key
            if t_sid == eff_sid:
                self._tasks.pop(key, None)
                if not task.done():
                    task.cancel()
                    cancelled += 1
        try:
            from services.part_fast_ocr_engine import clear_part_frame_cache
            clear_part_frame_cache()
        except Exception:
            pass
        return cancelled

    def get_project_swarm_status(
        self,
        project_id: str,
        *,
        session_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        sid = sanitize_session_id(session_id or get_current_session_id())
        bid, pno, map_files = ensure_project_map_files_seeded(project_id, session_id=sid)
        inflight = [
            fnum for (t_sid, t_pid, fnum), t in list(self._tasks.items())
            if t_sid == sid and t_pid == project_id and not t.done()
        ]
        return {
            "session_id": sid,
            "project_id": project_id,
            "bundle_id": bid,
            "part_index": pno,
            "inflight_file_numbers": sorted(inflight),
            "inflight_count": len(inflight),
            "total_files": len(map_files),
            "verified_files": sum(1 for f in map_files if str(f.get("swarm_status") or "") in ("verified", "matched", "mismatch", "partial")),
            "accurate_files": sum(1 for f in map_files if int(f.get("map_accurate") or 0) == 1),
            "sandbox_recreated_files": sum(1 for f in map_files if int(f.get("sandbox_exists") or 0) == 1),
            "files": map_files,
        }


file_verification_swarm = FileVerificationSwarmCoordinator(max_concurrency=3)
