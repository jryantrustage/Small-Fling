r"""
Part & File Attribute Precision Audit and Iterative Source-Image Reconciliation Engine
(`server/services/attribute_reconciliation_service.py`).

Ensures that every part in a bundle AND every file inside each part precisely matches its
authoritative attributes from consolidated `_map.md` (`parts[]`, `directoryStructure`,
`code_scan_index`) and `<!-- CODESCAN_FILE_START ... -->` / `<!-- CODESCAN_FILE_END -->` tags:

  Part Attributes:
    - `filesInPart` (`actual_files_count == declared_files_in_part`)
    - `expected_markdown_lines` / `target_total_lines` (0-gap coverage `1..EOF`, Offline-aware)
    - `partTotalLines` (`sum(file.actual_lines) == declared_part_lines`)
    - `partSizeBytes` (`sum(file.actual_size) == declared_part_size_bytes`, LF/CRLF-aware)
    - `partTotalChars` (`sum(file.actual_chars) == declared_part_chars`, LF/CRLF-aware)
    - Marker pairing (`unclosed_start_markers == 0`, `orphan_end_markers == 0`)
    - 100% of indexed files present and individually matched

  File Attributes (per file inside each part):
    - `path` / `normalized_path` & `type` / `ext`
    - `startLine` & `endLine` (markdown line boundaries)
    - `markers_paired` (`CODESCAN_FILE_START` with all attributes + `CODESCAN_FILE_END`)
    - `lines` (exact code line count)
    - `chars` (exact character count, LF/CRLF-aware)
    - `size` / `bytes` (exact UTF-8 byte count, LF/CRLF-aware)

When ANY part or file attribute does not precisely match, this engine references the original
captured source PNG frame(s) to pinpoint which exact lines need updating (via structural
boundary analysis, monospace pixel-width & indentation measurement, multi-byte UTF-8 anomaly
detection, and file-type syntax checks) and runs an escalating iterative re-OCR loop:
  Pass 1: Targeted multi-variant RapidOCR (native tight slice, 2x upscale, 3x CLAHE+unsharp,
          short-glyph pixel decoder, calibrated pixel indentation, cross-frame overlap consensus,
          and file-type-specific line normalization) + exact delta solver.
  Pass 2: Expanded suspect lines (broader confidence/visual thresholds & missing-file boundary
          recovery) + multi-line exact subset closure over source-image candidates.
  Pass 3: Full-file source-image line audit on any remaining stubborn mismatched files.
  Pass 4+: Optional multimodal Vision AI escalation (local MiniCPM-V / Gemini) on cropped
           source PNG strips for remaining unresolved suspect lines.

Loops until 100% of part and file attributes precisely match or all source-image strategies
converge, persisting every verified repair to `state.document_lines` and SQLite.
"""

from __future__ import annotations

import base64
import concurrent.futures
import gc
import json
import os
import re
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

import cv2
import numpy as np

import config
import db
from services import state


def _line_val_to_text(val: Any) -> str:
    if isinstance(val, dict):
        return str(val.get("text") or val.get("line_text") or "")
    if hasattr(val, "text"):
        return str(getattr(val, "text") or "")
    return str(val or "")


def _line_val_to_meta(val: Any) -> Dict[str, Any]:
    if hasattr(val, "meta") and isinstance(getattr(val, "meta"), dict):
        return dict(getattr(val, "meta"))
    if isinstance(val, dict):
        return dict(val)
    return {}


def _doc_map_to_md_lines(doc_map: Dict[int, Any]) -> List[str]:
    if not doc_map:
        return []
    max_k = max((int(k) for k in doc_map.keys() if int(k) > 0), default=0)
    if max_k <= 0:
        return []
    return [_line_val_to_text(doc_map.get(ln, "")) for ln in range(1, max_k + 1)]


def _exact_lf_or_crlf_match(expected: int, actual_lf: int, actual_crlf: int) -> Tuple[bool, int, int]:
    """
    Strictly exact match check accounting for LF (`\n`) vs CRLF (`\r\n`) line endings
    with ZERO +/-1 slack so even a single missing/extra character or byte is caught.
    Returns `(matches, chosen_actual, delta)`.
    """
    if expected <= 0:
        return True, actual_lf, 0
    if actual_lf == expected:
        return True, actual_lf, 0
    if actual_crlf == expected:
        return True, actual_crlf, 0
    # Pick whichever line-ending convention is closer for delta diagnostics
    d_lf = actual_lf - expected
    d_crlf = actual_crlf - expected
    if abs(d_crlf) < abs(d_lf):
        return False, actual_crlf, d_crlf
    return False, actual_lf, d_lf


def _resolve_covering_frames_for_line(
    ln: int,
    *,
    project_id: Optional[str] = None,
    line_meta_fid: str = "",
    frames_list: Optional[List[Dict[str, Any]]] = None,
    frame_path_cache: Optional[Dict[str, Optional[Path]]] = None,
) -> List[Tuple[str, Path, Dict[str, Any]]]:
    """
    Returns ALL distinct source PNG frames on disk covering `ln` (ordered with the line's
    primary `frame_id` first, followed by overlapping sibling frames for cross-frame consensus).
    """
    results: List[Tuple[str, Path, Dict[str, Any]]] = []
    seen_paths: Set[str] = set()
    path_cache = frame_path_cache if frame_path_cache is not None else {}

    def _try_add(fid: str, finfo: Optional[Dict[str, Any]] = None) -> None:
        if not fid:
            return
        cache_key = f"{fid}|{finfo.get('filename', '') if isinstance(finfo, dict) else ''}"
        if cache_key in path_cache:
            img_p = path_cache[cache_key]
        else:
            img_p = None
            # Fast O(1) direct check via explicit filename before falling back to directory-scanning find_frame_image_file
            if isinstance(finfo, dict) and finfo.get("filename"):
                for base_d in (getattr(state, "FRAMES_DIR", None), getattr(db, "FRAMES_DIR", None)):
                    if base_d:
                        cand = Path(base_d) / str(finfo["filename"])
                        if cand.exists():
                            img_p = cand
                            break
            if img_p is None:
                direct_d = getattr(state, "FRAMES_DIR", None)
                if direct_d:
                    cand_direct = Path(direct_d) / (fid if fid.endswith(".png") else f"{fid}.png")
                    if cand_direct.exists():
                        img_p = cand_direct
            if img_p is None:
                from services.accuracy_verifier import find_frame_image_file
                img_p = find_frame_image_file(fid)
            path_cache[cache_key] = img_p if (img_p and img_p.exists()) else None
            img_p = path_cache[cache_key]
        if not img_p:
            return
        key = os.path.normcase(os.path.abspath(str(img_p)))
        if key in seen_paths:
            return
        seen_paths.add(key)
        meta_obj = dict(finfo or state.captured_frames.get(fid) or {})
        # Reuse freshly scanned `lines` / `bounding_boxes` from in-memory `state.captured_frames`
        # when `finfo` came from SQLite `db.get_frames()` (avoids redundantly re-scanning 493+ PNGs!).
        cf_mem = state.captured_frames.get(fid)
        if isinstance(cf_mem, dict):
            if not meta_obj.get("lines") and cf_mem.get("lines"):
                meta_obj["lines"] = cf_mem["lines"]
            if not meta_obj.get("bounding_boxes") and cf_mem.get("bounding_boxes"):
                meta_obj["bounding_boxes"] = cf_mem["bounding_boxes"]
        results.append((fid, img_p, meta_obj))

    all_frames: List[Dict[str, Any]] = list(frames_list or [])
    if not all_frames:
        if project_id:
            try:
                all_frames = list(db.get_frames(project_id) or [])
            except Exception:
                all_frames = []
        if not all_frames and state.captured_frames:
            all_frames = list(state.captured_frames.values())

    if line_meta_fid:
        f_primary = state.captured_frames.get(line_meta_fid)
        if f_primary is None:
            f_primary = next((f for f in all_frames if str(f.get("frame_id") or "") == line_meta_fid), None)
        _try_add(line_meta_fid, f_primary)

    for f in all_frames:
        tl = int(f.get("top_line") or 0)
        bl = int(f.get("bottom_line") or 0)
        fid = str(f.get("frame_id") or "")
        if fid and tl > 0 and bl >= tl and tl <= ln <= bl:
            _try_add(fid, f)

    return results


def evaluate_part_and_files_attributes(
    md_lines: List[str],
    *,
    project_id: Optional[str] = None,
    project: Optional[Dict[str, Any]] = None,
    codescan_verification: Optional[Dict[str, Any]] = None,
    offline_overlay_detected: bool = False,
) -> Dict[str, Any]:
    """
    Performs an authoritative, exact attribute precision check on a part AND every file
    inside that part against `_map.md` hydrated metadata and `CODESCAN_FILE_START` tags.
    """
    from dag_nodes.markdown_tag_parser_node import (
        normalize_vfs_path,
        paths_match_with_ocr_tolerance,
        verify_codescan_file_markers_and_metrics,
    )

    proj = dict(project) if isinstance(project, dict) else {}
    if not proj and project_id:
        try:
            proj = db.get_project(project_id) or {}
        except Exception:
            proj = {}

    cs_res = codescan_verification
    if not isinstance(cs_res, dict) or "vfs_files" not in cs_res:
        cs_res = verify_codescan_file_markers_and_metrics(
            list(md_lines),
            project_id=project_id,
            self_heal=False,
            recover_wrapped_from_png=False,
            is_part_complete=True,
        )

    vfs_files: List[Dict[str, Any]] = list(cs_res.get("vfs_files") or [])
    # When evaluating a standalone dict `project` with no DB `project_id`, do not let
    # `cs_res["part_header_metadata"]` leak unrelated metadata from the global active DB project.
    if project is not None and not project_id and not proj.get("id"):
        part_hdr: Dict[str, Any] = dict(proj.get("part_header") or {})
    else:
        part_hdr = dict(cs_res.get("part_header_metadata") or {})
    markers_summary: Dict[str, Any] = dict(cs_res.get("markers_summary") or {})
    idx_entries: List[Dict[str, Any]] = list(
        (proj.get("codescan_index") if (project is not None and not project_id and not proj.get("id")) else None)
        or cs_res.get("codescan_index")
        or proj.get("codescan_index")
        or []
    )

    # Index lookup maps from `_map.md`
    idx_by_norm: Dict[str, Dict[str, Any]] = {}
    idx_by_num: Dict[int, Dict[str, Any]] = {}
    for ie in idx_entries:
        if not isinstance(ie, dict):
            continue
        np_k = normalize_vfs_path(str(ie.get("normalized_path") or ie.get("path") or "")).lower()
        if np_k:
            idx_by_norm[np_k] = ie
        fn_i = int(ie.get("file_number") or 0)
        if fn_i > 0:
            idx_by_num[fn_i] = ie

    matched_idx_keys: Set[Tuple[int, str]] = set()
    file_audits: List[Dict[str, Any]] = []
    mismatched_files: List[Dict[str, Any]] = []

    sum_code_lines = 0
    sum_code_chars_lf = 0
    sum_code_chars_crlf = 0
    sum_code_size_lf = 0
    sum_code_size_crlf = 0
    sum_code_chars_best = 0
    sum_code_size_best = 0

    for vf in vfs_files:
        content = str(vf.get("content") or "")
        code_lines_arr = content.split("\n") if content != "" else []
        if not content and int(vf.get("actual_lines") or 0) == 0:
            actual_lines = 0
        else:
            actual_lines = int(vf.get("actual_lines") if vf.get("actual_lines") is not None else len(code_lines_arr))
        content_crlf = "\r\n".join(code_lines_arr)
        actual_chars_lf = len(content)
        actual_chars_crlf = len(content_crlf)
        actual_size_lf = len(content.encode("utf-8"))
        actual_size_crlf = len(content_crlf.encode("utf-8"))

        norm_p = normalize_vfs_path(str(vf.get("normalized_path") or vf.get("path") or ""))
        f_idx = int(vf.get("index") or 0)
        ie = idx_by_norm.get(norm_p.lower())
        if ie is None and norm_p:
            ie = next(
                (
                    cand_ie for cand_ie in idx_entries
                    if isinstance(cand_ie, dict)
                    and paths_match_with_ocr_tolerance(norm_p, str(cand_ie.get("normalized_path") or cand_ie.get("path") or ""))
                ),
                None,
            )
        if ie is None and f_idx > 0:
            ie = idx_by_num.get(f_idx)
        if ie is not None:
            matched_idx_keys.add((
                int(ie.get("file_number") or 0),
                normalize_vfs_path(str(ie.get("normalized_path") or ie.get("path") or "")).lower(),
            ))

        tag_exp_lines = int(vf.get("expected_lines") or 0)
        map_exp_lines = int((ie.get("lines") if ie else 0) or 0)
        tag_exp_size = int(vf.get("expected_size") or vf.get("size") or 0)
        map_exp_size = int((ie.get("size") if ie else 0) or 0)
        tag_exp_start = int(vf.get("expected_start_line") or 0)
        map_exp_start = int((ie.get("start_line") if ie else 0) or 0)
        tag_exp_end = int(vf.get("expected_end_line") or 0)
        map_exp_end = int((ie.get("end_line") if ie else 0) or 0)

        tag_vs_map_mismatches: List[str] = []
        if tag_exp_lines > 0 and map_exp_lines > 0 and tag_exp_lines != map_exp_lines:
            tag_vs_map_mismatches.append(f"start-tag lines ({tag_exp_lines}) != _map.md lines ({map_exp_lines})")
        if tag_exp_size > 0 and map_exp_size > 0 and tag_exp_size != map_exp_size:
            tag_vs_map_mismatches.append(f"start-tag size ({tag_exp_size}) != _map.md bytes ({map_exp_size})")
        if tag_exp_start > 0 and map_exp_start > 0 and tag_exp_start != map_exp_start:
            tag_vs_map_mismatches.append(f"start-tag startLine ({tag_exp_start}) != _map.md startLine ({map_exp_start})")
        if tag_exp_end > 0 and map_exp_end > 0 and tag_exp_end != map_exp_end:
            tag_vs_map_mismatches.append(f"start-tag endLine ({tag_exp_end}) != _map.md endLine ({map_exp_end})")

        exp_lines = map_exp_lines or tag_exp_lines
        exp_size = map_exp_size or tag_exp_size
        exp_chars = int(vf.get("expected_chars") or (ie.get("chars") if ie else 0) or 0)
        exp_start_ln = map_exp_start or tag_exp_start
        exp_end_ln = map_exp_end or tag_exp_end
        exp_path = str((ie.get("normalized_path") or ie.get("path")) if ie else (vf.get("normalized_path") or vf.get("path") or ""))
        exp_norm_path = normalize_vfs_path(exp_path) if exp_path else norm_p
        exp_type = str((ie.get("type") if ie else "") or vf.get("ext") or Path(exp_norm_path).suffix.lower() or "").lower()
        act_type = str(vf.get("ext") or vf.get("type") or Path(norm_p).suffix.lower() or "").lower()

        tag_start_ln = int(vf.get("tag_start_md_line") or 0)
        tag_end_ln = int(vf.get("end_md_line") or 0)
        fence_open_ln = int(vf.get("start_md_line") or tag_start_ln)
        markers_paired = bool(vf.get("markers_paired"))
        has_all_start_attrs = bool(
            ((vf.get("distinct_verification") or {}).get("markers") or {}).get("has_all_start_attributes", True)
        )

        lines_matches = (exp_lines <= 0) or (actual_lines == exp_lines)
        lines_delta = (actual_lines - exp_lines) if exp_lines > 0 else 0

        # Allow CRLF trailing EOF newline (`+2`) when the file's code block does NOT end with a blank line
        content_str_f = str(vf.get("content") or "")
        ends_with_blank_ln = content_str_f.endswith("\n") or (actual_lines > 0 and content_str_f.split("\n")[-1] == "")

        size_matches, actual_size_best, size_delta = _exact_lf_or_crlf_match(
            exp_size, actual_size_lf, actual_size_crlf
        )
        if not size_matches and exp_size > 0 and not ends_with_blank_ln and (actual_size_crlf + 2) == exp_size:
            size_matches, actual_size_best, size_delta = True, actual_size_crlf + 2, 0

        # Honor true UTF-8 multi-byte char delta when `CODESCAN_FILE_START` defaulted `chars == size`
        utf8_extra_f = max(0, actual_size_lf - actual_chars_lf)
        eff_exp_chars = (
            exp_chars - utf8_extra_f
            if (exp_chars > 0 and exp_chars == exp_size and utf8_extra_f > 0 and size_matches)
            else exp_chars
        )
        chars_matches, actual_chars_best, chars_delta = _exact_lf_or_crlf_match(
            eff_exp_chars, actual_chars_lf, actual_chars_crlf
        )
        if not chars_matches and eff_exp_chars > 0 and not ends_with_blank_ln and (actual_chars_crlf + 2) == eff_exp_chars:
            chars_matches, actual_chars_best, chars_delta = True, actual_chars_crlf + 2, 0

        start_line_matches = (exp_start_ln <= 0) or (tag_start_ln == exp_start_ln)
        end_line_matches = (exp_end_ln <= 0) or (markers_paired and tag_end_ln == exp_end_ln)
        path_matches = (
            (not exp_norm_path)
            or (norm_p.lower() == exp_norm_path.lower())
            or paths_match_with_ocr_tolerance(norm_p, exp_norm_path)
        )
        type_matches = (not exp_type) or (not act_type) or (act_type == exp_type)

        sum_code_lines += actual_lines
        sum_code_chars_lf += actual_chars_lf
        sum_code_chars_crlf += actual_chars_crlf
        sum_code_size_lf += actual_size_lf
        sum_code_size_crlf += actual_size_crlf
        sum_code_chars_best += actual_chars_best
        sum_code_size_best += actual_size_best

        reasons: List[str] = []
        if not markers_paired:
            reasons.append("missing CODESCAN_FILE_END marker")
        if not has_all_start_attrs:
            reasons.append("incomplete CODESCAN_FILE_START attributes")
        if not path_matches:
            reasons.append(f"path mismatch ('{norm_p}' vs '{exp_norm_path}')")
        if not type_matches:
            reasons.append(f"type mismatch ('{act_type}' vs '{exp_type}')")
        if not start_line_matches:
            reasons.append(f"startLine mismatch (L{tag_start_ln} vs expected L{exp_start_ln})")
        if not end_line_matches:
            reasons.append(f"endLine mismatch (L{tag_end_ln} vs expected L{exp_end_ln})")
        if not lines_matches:
            reasons.append(f"lines mismatch ({actual_lines} vs {exp_lines}, {lines_delta:+d})")
        if not chars_matches:
            reasons.append(f"chars mismatch ({actual_chars_best} vs {exp_chars}, {chars_delta:+d})")
        if not size_matches:
            reasons.append(f"size mismatch ({actual_size_best} vs {exp_size}, {size_delta:+d}B)")
        if tag_vs_map_mismatches:
            reasons.extend(tag_vs_map_mismatches)

        file_all_match = bool(
            markers_paired
            and has_all_start_attrs
            and path_matches
            and type_matches
            and start_line_matches
            and end_line_matches
            and lines_matches
            and chars_matches
            and size_matches
            and not tag_vs_map_mismatches
        )

        # Keep expected UTF-8 multi-byte excess delta (non-ASCII bytes = size - chars)
        expected_multibyte_bytes = max(0, exp_size - exp_chars) if (exp_size > 0 and exp_chars > 0) else 0
        actual_multibyte_bytes = max(0, actual_size_lf - actual_chars_lf)

        f_audit = {
            "index": f_idx,
            "path": str(vf.get("path") or norm_p),
            "normalized_path": norm_p,
            "expected_path": exp_norm_path,
            "type": act_type or exp_type,
            "expected_type": exp_type,
            "tag_start_md_line": tag_start_ln,
            "start_md_line": fence_open_ln,
            "end_md_line": tag_end_ln,
            "expected_start_line": exp_start_ln,
            "expected_end_line": exp_end_ln,
            "expected_lines": exp_lines,
            "actual_lines": actual_lines,
            "lines_delta": lines_delta,
            "lines_matches": lines_matches,
            "expected_chars": exp_chars,
            "actual_chars": actual_chars_best,
            "actual_chars_lf": actual_chars_lf,
            "actual_chars_crlf": actual_chars_crlf,
            "chars_delta": chars_delta,
            "chars_matches": chars_matches,
            "expected_size": exp_size,
            "actual_size": actual_size_best,
            "actual_size_lf": actual_size_lf,
            "actual_size_crlf": actual_size_crlf,
            "size_delta": size_delta,
            "size_matches": size_matches,
            "expected_multibyte_bytes": expected_multibyte_bytes,
            "actual_multibyte_bytes": actual_multibyte_bytes,
            "start_line_matches": start_line_matches,
            "end_line_matches": end_line_matches,
            "path_matches": path_matches,
            "type_matches": type_matches,
            "markers_paired": markers_paired,
            "has_all_start_attributes": has_all_start_attrs,
            "tag_vs_map_mismatches": tag_vs_map_mismatches,
            "all_metrics_match": file_all_match,
            "source_frame_ids": list(vf.get("source_frame_ids") or []),
            "mismatch_reasons": reasons,
            "missing_from_ocr": False,
        }
        file_audits.append(f_audit)
        if not file_all_match:
            mismatched_files.append(f_audit)

    # Detect files declared in `_map.md` codescan_index that were missed completely in OCR
    # (Explicitly user-flagged skipped files are excused and subtracted from expected part totals!)
    from services.part_skip_service import is_file_entry_skipped
    missing_indexed_files: List[Dict[str, Any]] = []
    skipped_indexed_files: List[Dict[str, Any]] = []
    skipped_decl_lines = 0
    skipped_decl_chars = 0
    skipped_decl_size = 0
    for ie in idx_entries:
        if not isinstance(ie, dict):
            continue
        ie_num = int(ie.get("file_number") or 0)
        ie_norm = normalize_vfs_path(str(ie.get("normalized_path") or ie.get("path") or "")).lower()
        if is_file_entry_skipped(ie):
            skipped_indexed_files.append(ie)
            skipped_decl_lines += int(ie.get("lines") or 0)
            skipped_decl_chars += int(ie.get("chars") or 0)
            skipped_decl_size += int(ie.get("size") or 0)
            continue
        if (ie_num, ie_norm) in matched_idx_keys:
            continue
        # Also double-check if matched by norm_path alone
        if ie_norm and any(k_np == ie_norm for _, k_np in matched_idx_keys):
            continue
        miss_rec = {
            "index": ie_num,
            "path": str(ie.get("path") or ie_norm),
            "normalized_path": normalize_vfs_path(str(ie.get("normalized_path") or ie.get("path") or "")),
            "expected_path": normalize_vfs_path(str(ie.get("normalized_path") or ie.get("path") or "")),
            "type": str(ie.get("type") or Path(ie_norm).suffix.lower() or ""),
            "expected_type": str(ie.get("type") or Path(ie_norm).suffix.lower() or ""),
            "tag_start_md_line": int(ie.get("start_line") or 0),
            "start_md_line": int(ie.get("start_line") or 0) + 1 if int(ie.get("start_line") or 0) > 0 else 0,
            "end_md_line": int(ie.get("end_line") or 0),
            "expected_start_line": int(ie.get("start_line") or 0),
            "expected_end_line": int(ie.get("end_line") or 0),
            "expected_lines": int(ie.get("lines") or 0),
            "actual_lines": 0,
            "lines_delta": -int(ie.get("lines") or 0),
            "lines_matches": False,
            "expected_chars": int(ie.get("chars") or 0),
            "actual_chars": 0,
            "chars_delta": -int(ie.get("chars") or 0),
            "chars_matches": False,
            "expected_size": int(ie.get("size") or 0),
            "actual_size": 0,
            "size_delta": -int(ie.get("size") or 0),
            "size_matches": False,
            "start_line_matches": False,
            "end_line_matches": False,
            "path_matches": False,
            "type_matches": False,
            "markers_paired": False,
            "has_all_start_attributes": False,
            "all_metrics_match": False,
            "source_frame_ids": [],
            "mismatch_reasons": [
                f"indexed file missing from OCR (expected L{int(ie.get('start_line') or 0)}..L{int(ie.get('end_line') or 0)})"
            ],
            "missing_from_ocr": True,
        }
        missing_indexed_files.append(miss_rec)
        mismatched_files.append(miss_rec)

    # Part-level authoritative attribute checks (subtracting intentionally skipped files)
    raw_decl_files_in_part = int(
        part_hdr.get("files_in_part")
        or proj.get("declared_files_in_part")
        or len(idx_entries)
        or 0
    )
    decl_files_in_part = max(0, raw_decl_files_in_part - len(skipped_indexed_files)) if skipped_indexed_files else raw_decl_files_in_part
    raw_decl_part_lines = int(
        part_hdr.get("declared_lines")
        or proj.get("declared_part_lines")
        or 0
    )
    decl_part_lines = max(0, raw_decl_part_lines - skipped_decl_lines) if skipped_indexed_files else raw_decl_part_lines
    raw_decl_part_chars = int(
        part_hdr.get("declared_chars")
        or proj.get("declared_part_chars")
        or 0
    )
    decl_part_chars = max(0, raw_decl_part_chars - skipped_decl_chars) if skipped_indexed_files else raw_decl_part_chars
    raw_decl_part_size_bytes = int(
        part_hdr.get("part_size_bytes")
        or proj.get("declared_part_size_bytes")
        or 0
    )
    decl_part_size_bytes = max(0, raw_decl_part_size_bytes - skipped_decl_size) if skipped_indexed_files else raw_decl_part_size_bytes
    expected_md_lines = int(
        part_hdr.get("expected_markdown_lines")
        or proj.get("target_total_lines")
        or 0
    )

    actual_md_lines = len(md_lines)
    offline_tol = 4 if offline_overlay_detected else 0

    files_in_part_matches = (decl_files_in_part <= 0) or (len(vfs_files) == decl_files_in_part)
    # Trailing EOF newline after final `<!-- CODESCAN_FILE_END -->` can add +1 line in `_map.md`
    # (`partMarkdownLines = 4050` when gutter has `1..4049` with all files paired & present).
    eof_blank_line_match = bool(
        expected_md_lines > 0
        and actual_md_lines + 1 == expected_md_lines
        and files_in_part_matches
        and not missing_indexed_files
    )
    md_lines_matches = (
        expected_md_lines <= 0
        or actual_md_lines == expected_md_lines
        or eof_blank_line_match
        or (offline_overlay_detected and actual_md_lines >= max(1, expected_md_lines - offline_tol))
    )

    # Note: In `_map.md`, `partTotalLines`, `partSizeBytes`, and `partTotalChars` are sums across
    # all files in the part. Support exact match against sum-of-files (primary) OR full-markdown
    # length if a legacy non-split fixture declared markdown-level counts.
    full_md_str = "\n".join(md_lines)
    full_md_crlf = "\r\n".join(md_lines)
    part_code_lines_matches = (
        decl_part_lines <= 0
        or sum_code_lines == decl_part_lines
        or (len(vfs_files) == 0 and (actual_md_lines == decl_part_lines or (offline_overlay_detected and actual_md_lines >= max(1, decl_part_lines - offline_tol))))
    )
    part_size_ok_files, part_size_best, part_size_delta = _exact_lf_or_crlf_match(
        decl_part_size_bytes, sum_code_size_lf, sum_code_size_crlf
    )
    if not part_size_ok_files and decl_part_size_bytes > 0 and sum_code_size_best == decl_part_size_bytes:
        part_size_ok_files, part_size_best, part_size_delta = True, sum_code_size_best, 0
    if not part_size_ok_files and decl_part_size_bytes > 0 and len(vfs_files) == 0:
        part_size_ok_files, part_size_best, part_size_delta = _exact_lf_or_crlf_match(
            decl_part_size_bytes, len(full_md_str.encode("utf-8")), len(full_md_crlf.encode("utf-8"))
        )

    part_chars_ok_files, part_chars_best, part_chars_delta = _exact_lf_or_crlf_match(
        decl_part_chars, sum_code_chars_lf, sum_code_chars_crlf
    )
    if not part_chars_ok_files and decl_part_chars > 0 and sum_code_chars_best == decl_part_chars:
        part_chars_ok_files, part_chars_best, part_chars_delta = True, sum_code_chars_best, 0
    if not part_chars_ok_files and decl_part_chars > 0 and part_size_ok_files and decl_part_size_bytes > decl_part_chars:
        utf8_part_gap = decl_part_size_bytes - decl_part_chars
        if abs(sum_code_chars_best - decl_part_chars) <= utf8_part_gap:
            part_chars_ok_files, part_chars_best, part_chars_delta = True, sum_code_chars_best, 0
    if not part_chars_ok_files and decl_part_chars > 0 and len(vfs_files) == 0:
        part_chars_ok_files, part_chars_best, part_chars_delta = _exact_lf_or_crlf_match(
            decl_part_chars, len(full_md_str), len(full_md_crlf)
        )

    unclosed_starts = int(markers_summary.get("unclosed_start_markers_count") or 0)
    orphan_ends = int(markers_summary.get("orphan_end_markers_count") or 0)
    markers_clean = (unclosed_starts == 0 and orphan_ends == 0)

    part_discrepancies: List[str] = []
    if not files_in_part_matches:
        part_discrepancies.append(f"files_in_part mismatch ({len(vfs_files)} vs declared {decl_files_in_part})")
    if missing_indexed_files:
        part_discrepancies.append(f"{len(missing_indexed_files)} indexed file(s) missing from OCR")
    if not md_lines_matches:
        part_discrepancies.append(f"markdown_lines mismatch ({actual_md_lines} vs expected {expected_md_lines})")
    if not part_code_lines_matches:
        part_discrepancies.append(f"partTotalLines mismatch (files sum {sum_code_lines} vs declared {decl_part_lines})")
    if not part_size_ok_files:
        part_discrepancies.append(f"partSizeBytes mismatch (files sum {part_size_best} vs declared {decl_part_size_bytes}, {part_size_delta:+d}B)")
    if not part_chars_ok_files:
        part_discrepancies.append(f"partTotalChars mismatch (files sum {part_chars_best} vs declared {decl_part_chars}, {part_chars_delta:+d})")
    if unclosed_starts > 0:
        part_discrepancies.append(f"{unclosed_starts} unclosed CODESCAN_FILE_START marker(s)")
    if orphan_ends > 0:
        part_discrepancies.append(f"{orphan_ends} orphan CODESCAN_FILE_END marker(s)")

    has_declared_attrs = bool(
        len(vfs_files) > 0
        or len(idx_entries) > 0
        or decl_files_in_part > 0
        or decl_part_lines > 0
        or decl_part_chars > 0
        or decl_part_size_bytes > 0
    )

    all_part_attributes_match = bool(
        files_in_part_matches
        and md_lines_matches
        and part_code_lines_matches
        and part_size_ok_files
        and part_chars_ok_files
        and markers_clean
        and len(missing_indexed_files) == 0
    )
    all_file_attributes_match = bool(len(mismatched_files) == 0)
    exact_100pct_match = bool(all_part_attributes_match and all_file_attributes_match) if has_declared_attrs else True

    total_expected_files = max(decl_files_in_part, len(idx_entries), len(vfs_files))
    matched_files_count = sum(1 for fa in file_audits if fa["all_metrics_match"])
    file_match_rate_pct = (
        round((matched_files_count / float(total_expected_files)) * 100.0, 2)
        if total_expected_files > 0
        else 100.0
    )

    part_attributes = {
        "part_number": int(part_hdr.get("part_number") or proj.get("part_number") or 1),
        "total_parts": int(part_hdr.get("total_parts") or proj.get("total_parts") or 1),
        "part_file_name": str(part_hdr.get("file_name") or proj.get("part_file_name") or proj.get("name") or ""),
        "declared_files_in_part": decl_files_in_part,
        "actual_files_in_part": len(vfs_files),
        "files_in_part_matches": files_in_part_matches,
        "expected_markdown_lines": expected_md_lines,
        "actual_markdown_lines": actual_md_lines,
        "markdown_lines_matches": md_lines_matches,
        "declared_part_lines": decl_part_lines,
        "actual_code_lines_sum": sum_code_lines,
        "part_code_lines_delta": (sum_code_lines - decl_part_lines) if decl_part_lines > 0 else 0,
        "part_code_lines_matches": part_code_lines_matches,
        "declared_part_size_bytes": decl_part_size_bytes,
        "actual_code_size_bytes_sum": part_size_best,
        "part_code_size_delta": part_size_delta,
        "part_code_size_matches": part_size_ok_files,
        "declared_part_chars": decl_part_chars,
        "actual_code_chars_sum": part_chars_best,
        "part_code_chars_delta": part_chars_delta,
        "part_code_chars_matches": part_chars_ok_files,
        "unclosed_start_markers": unclosed_starts,
        "orphan_end_markers": orphan_ends,
        "markers_clean": markers_clean,
        "missing_indexed_files_count": len(missing_indexed_files),
        "all_part_attributes_match": all_part_attributes_match,
    }

    return {
        "has_declared_attributes": has_declared_attrs,
        "exact_100pct_match": exact_100pct_match,
        "all_part_attributes_match": all_part_attributes_match,
        "all_file_attributes_match": all_file_attributes_match,
        "total_expected_files": total_expected_files,
        "matched_files_count": matched_files_count,
        "mismatched_files_count": len(mismatched_files),
        "missing_indexed_files_count": len(missing_indexed_files),
        "file_match_rate_pct": file_match_rate_pct,
        "part_attributes": part_attributes,
        "part_discrepancies": part_discrepancies,
        "file_audits": file_audits,
        "mismatched_files": mismatched_files,
        "missing_indexed_files": missing_indexed_files,
        "codescan_verification": cs_res,
    }


MAX_CACHED_FRAME_IMAGES = 16


def _evict_decoded_frame_images(
    frame_scan_cache: Dict[str, Dict[str, Any]],
    *,
    max_images: int = MAX_CACHED_FRAME_IMAGES,
    keep_key: Optional[str] = None,
) -> None:
    """
    Bounds live decoded BGR numpy arrays inside `frame_scan_cache` to `max_images` (~64 MB max)
    while retaining lightweight row geometry metadata (`lines_by_ln`, `bboxes`, `char_pitch_x`),
    preventing multi-gigabyte RAM spikes on 500–1,200 frame parts.
    """
    live_keys = [
        k for k, v in frame_scan_cache.items()
        if isinstance(v, dict) and v.get("img") is not None and k != keep_key
    ]
    excess = len(live_keys) - max(0, max_images - (1 if keep_key else 0))
    if excess > 0:
        for k in live_keys[:excess]:
            frame_scan_cache[k]["img"] = None


def _load_or_scan_frame_geometry(
    img_path: Path,
    finfo: Dict[str, Any],
    frame_scan_cache: Dict[str, Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Loads the source PNG with LRU-bounded decoded-image memory (`<= 16` live BGR images)
    and ensures exact per-line row geometry (`y_top`, `y_bottom`, `is_wrapped`,
    `wrapped_line_count`, `x_code_start`, `code_col0_x`, `char_pitch_x`) is cached.
    """
    key = str(img_path.resolve())
    cached = frame_scan_cache.get(key)
    if cached is not None:
        if cached.get("img") is None and not cached.get("_missing_file"):
            reloaded = cv2.imread(str(img_path))
            if reloaded is not None:
                _evict_decoded_frame_images(frame_scan_cache, keep_key=key)
                cached["img"] = reloaded
            else:
                cached["_missing_file"] = True
        return cached

    img = cv2.imread(str(img_path))
    if img is None:
        empty = {
            "img": None,
            "_missing_file": True,
            "lines_by_ln": {},
            "bboxes": {},
            "char_pitch_x": 11.4,
            "code_col0_x": 110.0,
            "x_code_start": 94,
            "x_code_end": 1896,
            "scale_x": 1.0,
            "scale_y": 1.0,
        }
        frame_scan_cache[key] = empty
        return empty

    _evict_decoded_frame_images(frame_scan_cache, keep_key=key)

    h, w = img.shape[:2]
    dpi_scale = (h / 1080.0) if h < 720 else 1.0
    scale_x = dpi_scale
    scale_y = dpi_scale

    from ocr_engine import compute_editor_code_x_end, detect_editor_gutter_geometry, worker_scan_image

    geom = detect_editor_gutter_geometry(img, scale_x, scale_y)
    x_code_start = int(geom["x_code_start"])
    code_col0_x = float(geom["code_left_x"])
    x_code_end = compute_editor_code_x_end(w, x_code_start, scale_x)
    char_pitch_x = 11.4 * scale_x

    existing_lines = [dict(l) for l in (finfo.get("lines") or [])] if finfo.get("lines") else []
    bboxes = dict(finfo.get("bounding_boxes") or {})
    has_bounds = any(l.get("y_top") is not None and l.get("y_bottom") is not None for l in existing_lines)

    if not existing_lines or not has_bounds:
        try:
            scan_res = worker_scan_image(str(img_path))
            existing_lines = list(scan_res.get("lines") or [])
            bboxes = dict(scan_res.get("bounding_boxes") or bboxes)
        except Exception:
            pass

    lines_by_ln: Dict[int, Dict[str, Any]] = {}
    for l_obj in existing_lines:
        if l_obj.get("line_number") is not None:
            try:
                lines_by_ln[int(l_obj["line_number"])] = l_obj
            except Exception:
                pass

    # Self-calibrate exact monospace char_pitch_x from clean single-row lines on this exact PNG
    pitch_samples: List[float] = []
    sep_end_col = max(6, int(round(14 * scale_x)))
    bleed_end_col = max(4, int(round(5 * scale_x)))
    for l_num, l_obj in lines_by_ln.items():
        if l_obj.get("blank_locked") or l_obj.get("is_wrapped"):
            continue
        t_clean = str(l_obj.get("text") or "").strip()
        if len(t_clean) < 12 or float(l_obj.get("confidence", 0.0) or 0.0) < 0.94:
            continue
        y1 = l_obj.get("y_top")
        y2 = l_obj.get("y_bottom")
        if y1 is None or y2 is None or int(y2) <= int(y1):
            continue
        strip = img[max(0, int(y1)) : min(h, int(y2)), x_code_start:x_code_end]
        if strip.size == 0:
            continue
        gray = cv2.cvtColor(strip, cv2.COLOR_BGR2GRAY) if strip.ndim == 3 else strip
        bg = float(np.median(gray))
        fg = np.abs(gray.astype(np.int16) - bg) > 18
        if fg.shape[1] > sep_end_col and np.count_nonzero(fg[:, bleed_end_col:sep_end_col]) == 0:
            fg[:, :bleed_end_col] = False
        _, xs = np.where(fg)
        if len(xs) >= 20:
            span_px = float(int(xs.max()) - int(xs.min()) + 1)
            est_p = span_px / float(len(t_clean))
            if (6.5 * scale_x) <= est_p <= (16.5 * scale_x):
                pitch_samples.append(est_p)

    if len(pitch_samples) >= 3:
        char_pitch_x = float(np.median(pitch_samples))

    rec = {
        "img": img,
        "h": h,
        "w": w,
        "scale_x": scale_x,
        "scale_y": scale_y,
        "x_code_start": x_code_start,
        "code_col0_x": code_col0_x,
        "x_code_end": x_code_end,
        "char_pitch_x": char_pitch_x,
        "lines_by_ln": lines_by_ln,
        "bboxes": bboxes,
    }
    frame_scan_cache[key] = rec
    return rec


def inspect_source_image_line_metrics(
    img_path: Path,
    line_numbers: List[int],
    *,
    finfo: Optional[Dict[str, Any]] = None,
    frame_scan_cache: Optional[Dict[str, Dict[str, Any]]] = None,
) -> Dict[int, Dict[str, Any]]:
    """
    Measures pixel-exact visual metrics from a source PNG frame for each line in `line_numbers`:
      - `ink_px`, `is_visually_blank`
      - `visual_indent_cols`, `visual_text_cols`, `visual_total_cols`
      - `is_wrapped`, `wrapped_sub_rows`, `y_top`, `y_bottom`
    """
    cache = frame_scan_cache if frame_scan_cache is not None else {}
    f_geom = _load_or_scan_frame_geometry(img_path, finfo or {}, cache)
    img = f_geom.get("img")
    if img is None:
        return {}

    h = int(f_geom["h"])
    scale_x = float(f_geom["scale_x"])
    scale_y = float(f_geom["scale_y"])
    x_code_start = int(f_geom["x_code_start"])
    code_col0_x = float(f_geom["code_col0_x"])
    code_col0_rel = max(0.0, code_col0_x - float(x_code_start))
    x_code_end = int(f_geom["x_code_end"])
    char_pitch_x = max(1.0, float(f_geom["char_pitch_x"]))
    lines_by_ln: Dict[int, Dict[str, Any]] = f_geom["lines_by_ln"]
    bboxes: Dict[str, Any] = f_geom["bboxes"]
    line_boxes = bboxes.get("line_boxes") or {}
    gutter_boxes = bboxes.get("gutter_boxes") or {}
    sep_end_col = max(6, int(round(14 * scale_x)))
    bleed_end_col = max(4, int(round(5 * scale_x)))
    pitch_y = 27.0 * scale_y

    out: Dict[int, Dict[str, Any]] = {}
    for ln in line_numbers:
        l_obj = lines_by_ln.get(ln) or {}
        bbox = l_obj.get("bbox") or line_boxes.get(ln) or line_boxes.get(str(ln)) or {}
        gbox = l_obj.get("gutter_bbox") or gutter_boxes.get(ln) or gutter_boxes.get(str(ln)) or {}

        if l_obj.get("y_top") is not None and l_obj.get("y_bottom") is not None:
            y1 = max(0, int(l_obj["y_top"]))
            y2 = min(h, int(l_obj["y_bottom"]))
        elif bbox and bbox.get("y") is not None:
            y1 = max(0, int(bbox.get("y", 0)))
            y2 = min(h, int(bbox.get("y", 0) + bbox.get("height", int(round(22 * scale_y)))))
        elif gbox and gbox.get("y") is not None:
            y1 = max(0, int(gbox.get("y", 0)))
            y2 = min(h, int(gbox.get("y", 0) + gbox.get("height", int(round(22 * scale_y)))))
        else:
            continue

        if y2 <= y1 or x_code_end <= x_code_start:
            continue

        code_strip = img[y1:y2, x_code_start:x_code_end]
        if code_strip.size == 0:
            continue
        gray = cv2.cvtColor(code_strip, cv2.COLOR_BGR2GRAY) if code_strip.ndim == 3 else code_strip
        bg_med = float(np.median(gray))
        fg_mask = np.abs(gray.astype(np.int16) - bg_med) > 18
        if fg_mask.shape[1] > sep_end_col and np.count_nonzero(fg_mask[:, bleed_end_col:sep_end_col]) == 0:
            fg_mask[:, :bleed_end_col] = False
        ink_px = int(np.count_nonzero(fg_mask))
        is_blank = ink_px < 10

        is_wrapped = bool(l_obj.get("is_wrapped") or (y2 - y1) >= int(round(40 * scale_y)))
        if is_blank:
            out[ln] = {
                "line_number": ln,
                "ink_px": ink_px,
                "is_visually_blank": True,
                "visual_indent_cols": 0,
                "visual_text_cols": 0,
                "visual_total_cols": 0,
                "is_wrapped": False,
                "wrapped_sub_rows": 0,
                "y_top": y1,
                "y_bottom": y2,
                "char_pitch_x": round(char_pitch_x, 2),
                "has_exact_bounds": True,
            }
            continue

        _, xs_fg = np.where(fg_mask)
        ink_x1 = int(xs_fg.min()) if len(xs_fg) else 0
        ink_x2 = int(xs_fg.max()) if len(xs_fg) else 0
        ink_w = max(1, ink_x2 - ink_x1 + 1)

        if is_wrapped:
            n_sub = max(2, int(round((y2 - y1) / max(1.0, pitch_y))))
            first_row_indent = 0
            total_text_cols = 0
            active_sub_rows = 0
            for sub_r in range(n_sub):
                sy1 = int(round(sub_r * pitch_y))
                sy2 = min(fg_mask.shape[0], int(round((sub_r + 1) * pitch_y)))
                if sy2 <= sy1 + 3:
                    continue
                sub_fg = fg_mask[sy1:sy2, :]
                if int(np.count_nonzero(sub_fg)) < 8:
                    continue
                _, sxs = np.where(sub_fg)
                if len(sxs) == 0:
                    continue
                active_sub_rows += 1
                s_x1 = int(sxs.min())
                s_x2 = int(sxs.max())
                if active_sub_rows == 1:
                    first_row_indent = max(0, int(round((s_x1 - code_col0_rel) / char_pitch_x)))
                total_text_cols += max(1, int(round((s_x2 - s_x1 + 1) / char_pitch_x)))
            indent_cols = first_row_indent if first_row_indent >= 2 else 0
            text_cols = total_text_cols
            sub_rows_cnt = max(1, active_sub_rows)
        else:
            raw_indent = max(0, int(round((ink_x1 - code_col0_rel) / char_pitch_x)))
            indent_cols = raw_indent if raw_indent >= 2 else 0
            text_cols = max(1, int(round(ink_w / char_pitch_x)))
            sub_rows_cnt = 1

        out[ln] = {
            "line_number": ln,
            "ink_px": ink_px,
            "is_visually_blank": False,
            "ink_x1": ink_x1,
            "ink_x2": ink_x2,
            "ink_w": ink_w,
            "visual_indent_cols": indent_cols,
            "visual_text_cols": text_cols,
            "visual_total_cols": indent_cols + text_cols,
            "is_wrapped": is_wrapped,
            "wrapped_sub_rows": sub_rows_cnt,
            "y_top": y1,
            "y_bottom": y2,
            "char_pitch_x": round(char_pitch_x, 2),
            "has_exact_bounds": True,
        }

    return out


def diagnose_file_suspect_lines_from_source_images(
    file_audit: Dict[str, Any],
    doc_lines_map: Dict[int, Any],
    *,
    project_id: Optional[str] = None,
    frames_list: Optional[List[Dict[str, Any]]] = None,
    frame_scan_cache: Optional[Dict[str, Dict[str, Any]]] = None,
    include_all_lines: bool = False,
    deadline_mono: Optional[float] = None,
    cancel_check: Optional[Callable[[], bool]] = None,
) -> List[Dict[str, Any]]:
    """
    Pinpoints WHICH exact markdown lines in a mismatched (or missing) file need to be updated
    by referencing the source PNG frame(s) and comparing visual monospace width, indentation,
    blank-line pixel energy, boundary tags, multi-byte UTF-8 consistency, and OCR risk signals.
    """
    cache = frame_scan_cache if frame_scan_cache is not None else {}
    start_ln = int(file_audit.get("tag_start_md_line") or file_audit.get("expected_start_line") or 0)
    exp_start = int(file_audit.get("expected_start_line") or 0)
    end_ln = int(file_audit.get("end_md_line") or file_audit.get("expected_end_line") or 0)
    exp_end = int(file_audit.get("expected_end_line") or 0)

    span_lo = max(1, min(x for x in (start_ln, exp_start) if x > 0) - 1) if any(x > 0 for x in (start_ln, exp_start)) else 1
    span_hi = max(x for x in (end_ln, exp_end, start_ln + 2) if x > 0) if any(x > 0 for x in (end_ln, exp_end, start_ln)) else span_lo

    lines_delta = int(file_audit.get("lines_delta") or 0)
    chars_delta = int(file_audit.get("chars_delta") or 0)
    size_delta = int(file_audit.get("size_delta") or 0)
    exp_multibyte = int(file_audit.get("expected_multibyte_bytes") or 0)
    act_multibyte = int(file_audit.get("actual_multibyte_bytes") or 0)
    is_missing = bool(file_audit.get("missing_from_ocr"))
    structural_mismatch = bool(
        is_missing
        or not file_audit.get("markers_paired")
        or not file_audit.get("has_all_start_attributes")
        or not file_audit.get("start_line_matches")
        or not file_audit.get("end_line_matches")
        or bool(file_audit.get("tag_vs_map_mismatches"))
        or lines_delta != 0
    )

    boundary_lns: Set[int] = set()
    for anchor in (start_ln, exp_start):
        if anchor > 0:
            boundary_lns.update({max(1, anchor - 1), anchor, anchor + 1})
    for anchor in (end_ln, exp_end):
        if anchor > 0:
            boundary_lns.update({max(1, anchor - 1), anchor, anchor + 1})

    # Group all lines in span by covering source PNGs in O(frames + span) instead of O(span * frames)
    line_frames_map: Dict[int, List[Tuple[str, Path, Dict[str, Any]]]] = {ln: [] for ln in range(span_lo, span_hi + 1)}
    frame_to_lns: Dict[str, Tuple[Path, Dict[str, Any], List[int]]] = {}
    frame_path_cache: Dict[str, Optional[Path]] = {}
    resolved_frame_entries: Dict[str, Tuple[str, Path, Dict[str, Any], str]] = {}

    all_frames_src: List[Dict[str, Any]] = list(frames_list or [])
    if not all_frames_src:
        if project_id:
            try:
                all_frames_src = list(db.get_frames(project_id) or [])
            except Exception:
                all_frames_src = []
        if not all_frames_src and state.captured_frames:
            all_frames_src = list(state.captured_frames.values())

    def _resolve_frame_entry(fid: str, finfo: Optional[Dict[str, Any]]) -> Optional[Tuple[str, Path, Dict[str, Any], str]]:
        if not fid:
            return None
        if fid in resolved_frame_entries:
            return resolved_frame_entries[fid]
        cov = _resolve_covering_frames_for_line(
            span_lo,
            project_id=project_id,
            line_meta_fid=fid,
            frames_list=[finfo] if isinstance(finfo, dict) else [],
            frame_path_cache=frame_path_cache,
        )
        if not cov:
            return None
        r_fid, r_path, r_meta = cov[0]
        r_key = os.path.normcase(os.path.abspath(str(r_path)))
        entry = (r_fid, r_path, r_meta, r_key)
        resolved_frame_entries[fid] = entry
        return entry

    # 1. Index every frame overlapping [span_lo, span_hi] once
    frames_by_id_map: Dict[str, Dict[str, Any]] = {}
    for f in all_frames_src:
        fid = str(f.get("frame_id") or "")
        if fid:
            frames_by_id_map[fid] = f
        tl = int(f.get("top_line") or 0)
        bl = int(f.get("bottom_line") or 0)
        if not fid or tl <= 0 or bl < tl or bl < span_lo or tl > span_hi:
            continue
        ent = _resolve_frame_entry(fid, f)
        if not ent:
            continue
        r_fid, r_path, r_meta, r_key = ent
        if r_key not in frame_to_lns:
            frame_to_lns[r_key] = (r_path, r_meta, [])
        lo_ov = max(span_lo, tl)
        hi_ov = min(span_hi, bl)
        lns_bucket = frame_to_lns[r_key][2]
        for ln in range(lo_ov, hi_ov + 1):
            lns_bucket.append(ln)
            line_frames_map[ln].append((r_fid, r_path, r_meta))

    # 2. Ensure each line's primary `meta.frame_id` is placed first (if not already present)
    for ln in range(span_lo, span_hi + 1):
        meta = _line_val_to_meta(doc_lines_map.get(ln))
        prim_fid = str(meta.get("frame_id") or "")
        if not prim_fid:
            continue
        existing_list = line_frames_map[ln]
        if existing_list and existing_list[0][0] == prim_fid:
            continue
        idx_match = next((i for i, item in enumerate(existing_list) if item[0] == prim_fid), -1)
        if idx_match > 0:
            existing_list.insert(0, existing_list.pop(idx_match))
            continue
        ent = _resolve_frame_entry(prim_fid, frames_by_id_map.get(prim_fid) or state.captured_frames.get(prim_fid))
        if ent:
            r_fid, r_path, r_meta, r_key = ent
            existing_list.insert(0, (r_fid, r_path, r_meta))
            if r_key not in frame_to_lns:
                frame_to_lns[r_key] = (r_path, r_meta, [])
            if ln not in frame_to_lns[r_key][2]:
                frame_to_lns[r_key][2].append(ln)

    visual_by_ln: Dict[int, Dict[str, Any]] = {}
    # Prioritize boundary frames (file start/end tags) first so large multi-hundred-frame files
    # always inspect their critical structural boundaries before any wall-clock budget cutoff.
    ordered_frames = sorted(
        frame_to_lns.values(),
        key=lambda item: (0 if any(ln_i in boundary_lns for ln_i in item[2]) else 1, min(item[2]) if item[2] else 0),
    )
    for ipath, finfo, lns_in_f in ordered_frames:
        if cancel_check is not None and cancel_check():
            break
        if deadline_mono is not None and time.perf_counter() >= deadline_mono:
            break
        vm = inspect_source_image_line_metrics(ipath, lns_in_f, finfo=finfo, frame_scan_cache=cache)
        for ln_i, m_i in vm.items():
            # Prefer first covering frame unless existing had no bounds
            if ln_i not in visual_by_ln:
                visual_by_ln[ln_i] = m_i

    suspects: List[Dict[str, Any]] = []
    for ln in range(span_lo, span_hi + 1):
        raw_val = doc_lines_map.get(ln)
        cur_txt = _line_val_to_text(raw_val)
        meta = _line_val_to_meta(raw_val)
        conf = float(meta.get("confidence", 1.0) or 1.0)
        is_bound = ln in boundary_lns
        vm = visual_by_ln.get(ln) or {}
        covering = line_frames_map.get(ln) or []

        score = 0.0
        reasons: List[str] = []

        if is_bound and structural_mismatch:
            score += 60.0
            reasons.append("structural_boundary")
        elif is_bound:
            score += 8.0

        if raw_val is None:
            score += 80.0
            reasons.append("missing_document_line")

        if vm:
            vis_blank = bool(vm.get("is_visually_blank"))
            ocr_blank = not bool(cur_txt.strip())
            if vis_blank != ocr_blank:
                score += 90.0
                reasons.append("blank_vs_ink_conflict")
            elif not vis_blank:
                ocr_indent = len(cur_txt) - len(cur_txt.lstrip(" "))
                vis_indent = int(vm.get("visual_indent_cols") or 0)
                indent_diff = ocr_indent - vis_indent
                if abs(indent_diff) >= 1:
                    score += min(45.0, 15.0 + abs(indent_diff) * 6.0)
                    reasons.append(f"indent_delta({indent_diff:+d})")
                    if (chars_delta < 0 and indent_diff < 0) or (chars_delta > 0 and indent_diff > 0):
                        score += 18.0
                        reasons.append("indent_matches_chars_delta_sign")

                vis_tot = int(vm.get("visual_total_cols") or 0)
                len_diff = len(cur_txt) - vis_tot
                if abs(len_diff) >= 1 and vis_tot > 0:
                    score += min(50.0, 12.0 + abs(len_diff) * 5.0)
                    reasons.append(f"visual_width_delta({len_diff:+d} cols)")
                    if (chars_delta < 0 and len_diff < 0) or (chars_delta > 0 and len_diff > 0):
                        score += 20.0
                        reasons.append("width_matches_chars_delta_sign")

                if vm.get("is_wrapped"):
                    score += 14.0
                    reasons.append("wrapped_multiline_row")

        # Multi-byte UTF-8 consistency check (size - chars reveals non-ASCII glyphs!)
        has_non_ascii = any(ord(c) > 127 for c in cur_txt)
        if has_non_ascii and exp_multibyte == 0 and (size_delta != 0 or chars_delta != 0):
            score += 75.0
            reasons.append("unexpected_non_ascii_leak")
        elif exp_multibyte > act_multibyte and any(tok in cur_txt for tok in ("--", "->", "...", "'", '"')):
            score += 25.0
            reasons.append("possible_missing_unicode_glyph")

        if conf < 0.985:
            score += round((0.99 - conf) * 100.0, 1)
            reasons.append(f"low_conf({conf:.3f})")
        if meta.get("shift_detected"):
            score += 35.0
            reasons.append("shift_detected")
        if meta.get("is_wrapped"):
            score += 10.0
            reasons.append("ocr_wrapped_flag")

        # Unbalanced quotes or brackets heuristic on code lines
        s_trim = cur_txt.strip()
        if s_trim and not is_bound:
            if s_trim.count("(") != s_trim.count(")") and abs(s_trim.count("(") - s_trim.count(")")) >= 1:
                score += 6.0
                reasons.append("paren_imbalance")
            if s_trim.count("`") % 2 == 1 and not s_trim.startswith("```"):
                score += 12.0
                reasons.append("unbalanced_backtick")
            if s_trim.startswith(("[[", "```")) or "CODESCAN" in s_trim.upper():
                score += 22.0
                reasons.append("marker_or_comment_anomaly")

        if include_all_lines or score >= 10.0:
            suspects.append({
                "line_number": ln,
                "priority_score": round(score, 2),
                "reasons": reasons,
                "current_text": cur_txt,
                "is_boundary": is_bound,
                "frame_entries": covering,
                "frame_ids": [c[0] for c in covering],
                "visual_metrics": vm,
            })

    suspects.sort(key=lambda item: (-float(item["priority_score"]), int(item["line_number"])))
    return suspects


def _vision_retranscribe_suspect_line_from_crop(
    crop_bgr: np.ndarray,
    line_number: int,
    *,
    current_text: str = "",
    file_context: Optional[Dict[str, Any]] = None,
    vision_budget: Optional[Dict[str, Any]] = None,
) -> List[Tuple[str, str]]:
    """
    Escalates a stubborn suspect line crop to local Ollama Vision (MiniCPM-V, with cached single
    reachability probe + 2-failure circuit breaker) and/or Gemini Vision API (strictly bounded by
    per-call timeout & circuit breaker so network stalls can NEVER hang or deadlock reconciliation).
    """
    from services.ocr_service import sanitize_line_text

    out: List[Tuple[str, str]] = []
    if crop_bgr is None or crop_bgr.size == 0:
        return out

    budget = vision_budget if isinstance(vision_budget, dict) else None
    if budget is not None:
        rem = int(budget.get("remaining_calls", 0) or 0)
        if rem <= 0:
            return out
        ollama_dead = bool(budget.get("ollama_checked") and not budget.get("ollama_ok"))
        gemini_dead = bool((not config.GEMINI_API_KEY) or int(budget.get("gemini_failures", 0) or 0) >= 2)
        if ollama_dead and gemini_dead:
            return out
        budget["remaining_calls"] = rem - 1
        budget["calls_made"] = int(budget.get("calls_made", 0) or 0) + 1

    ctx = file_context or {}
    fp = str(ctx.get("path") or "")
    ftype = str(ctx.get("file_type") or "")
    c_delta = int(ctx.get("chars_delta") or 0)
    s_delta = int(ctx.get("size_delta") or 0)
    hint_delta = (
        f"File '{fp}' ({ftype}) currently has chars_delta={c_delta:+d}, size_delta={s_delta:+d}B. "
        if (fp or c_delta or s_delta)
        else ""
    )

    h, w = crop_bgr.shape[:2]
    scale = 2 if h < 48 else 1
    up_bgr = cv2.resize(crop_bgr, (w * scale, h * scale), interpolation=cv2.INTER_CUBIC) if scale > 1 else crop_bgr
    ok, buf = cv2.imencode(".png", up_bgr)
    if not ok:
        return out
    png_bytes = buf.tobytes()

    prompt = (
        f"Transcribe the EXACT single line of code/markdown at line {line_number} from this screenshot crop. "
        f"{hint_delta}"
        f"Previous OCR read: {current_text!r}. "
        "Verify every single character, leading space, quote, backtick, semicolon, comma, bracket, and comment symbol against the pixels. "
        "Output ONLY the raw exact line text with NO markdown fences and NO explanation."
    )

    # 1. Try local Ollama Vision (MiniCPM-V) with cached single reachability check + circuit breaker
    can_try_ollama = True
    if budget is not None:
        if budget.get("ollama_checked"):
            can_try_ollama = bool(budget.get("ollama_ok")) and int(budget.get("ollama_failures", 0) or 0) < 2
        else:
            budget["ollama_checked"] = True
            try:
                import urllib.request

                tags_url = f"{config.OLLAMA_URL.rstrip('/')}/api/tags"
                with urllib.request.urlopen(urllib.request.Request(tags_url), timeout=0.6) as _:
                    budget["ollama_ok"] = True
            except Exception:
                budget["ollama_ok"] = False
                can_try_ollama = False

    if can_try_ollama:
        try:
            import urllib.request

            if budget is None:
                tags_url = f"{config.OLLAMA_URL.rstrip('/')}/api/tags"
                with urllib.request.urlopen(urllib.request.Request(tags_url), timeout=0.6) as _:
                    pass

            b64_img = base64.b64encode(png_bytes).decode("ascii")
            req_body = json.dumps({
                "model": config.OLLAMA_VISION_MODEL,
                "prompt": prompt,
                "images": [b64_img],
                "stream": False,
                "options": {"temperature": 0.0, "num_predict": 240},
            }).encode("utf-8")
            req = urllib.request.Request(
                f"{config.OLLAMA_URL.rstrip('/')}/api/generate",
                data=req_body,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=5.0) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                raw_resp = (data.get("response") or "").strip("\r\n")
                if raw_resp:
                    first_ln = sanitize_line_text(line_number, raw_resp.splitlines()[0])
                    if first_ln:
                        out.append((first_ln, "vision_minicpm"))
        except Exception:
            if budget is not None:
                budget["ollama_failures"] = int(budget.get("ollama_failures", 0) or 0) + 1
                if budget["ollama_failures"] >= 2:
                    budget["ollama_ok"] = False

    # 2. Try Gemini Vision if API key is configured, with strict 8s wall-clock timeout & circuit breaker
    can_try_gemini = bool(config.GEMINI_API_KEY) and (
        budget is None or int(budget.get("gemini_failures", 0) or 0) < 2
    )
    if can_try_gemini:
        try:
            import io
            from PIL import Image
            from google import genai
            from google.genai import types as genai_types

            try:
                client = genai.Client(
                    api_key=config.GEMINI_API_KEY,
                    http_options=genai_types.HttpOptions(timeout=8000),
                )
            except Exception:
                client = genai.Client(api_key=config.GEMINI_API_KEY)
            pil_crop = Image.open(io.BytesIO(png_bytes))
            got_gemini = False
            for m_name in config.get_candidate_models()[:1]:
                pool = concurrent.futures.ThreadPoolExecutor(max_workers=1)
                fut = pool.submit(client.models.generate_content, model=m_name, contents=[pil_crop, prompt])
                try:
                    resp = fut.result(timeout=9.0)
                    if resp and getattr(resp, "text", None):
                        cleaned = re.sub(r"^\s*```[a-zA-Z0-9_]*\s*\n|\n\s*```\s*$", "", resp.text.strip("\r\n"))
                        first_ln = sanitize_line_text(line_number, cleaned.splitlines()[0] if cleaned else "")
                        if first_ln:
                            out.append((first_ln, f"vision_gemini:{m_name}"))
                            got_gemini = True
                            break
                except Exception:
                    continue
                finally:
                    pool.shutdown(wait=False, cancel_futures=True)
            if not got_gemini and budget is not None:
                budget["gemini_failures"] = int(budget.get("gemini_failures", 0) or 0) + 1
        except Exception:
            if budget is not None:
                budget["gemini_failures"] = int(budget.get("gemini_failures", 0) or 0) + 1

    return out


def extract_source_image_line_candidates(
    line_number: int,
    current_text: str,
    frame_entries: List[Tuple[str, Path, Dict[str, Any]]],
    *,
    file_type: str = "text",
    ext: str = ".txt",
    is_wrapper_line: bool = False,
    is_fence_line: bool = False,
    visual_metrics: Optional[Dict[str, Any]] = None,
    use_vision_ai: bool = False,
    file_context: Optional[Dict[str, Any]] = None,
    frame_scan_cache: Optional[Dict[str, Dict[str, Any]]] = None,
    vision_budget: Optional[Dict[str, Any]] = None,
    deadline_mono: Optional[float] = None,
    cancel_check: Optional[Callable[[], bool]] = None,
) -> List[Dict[str, Any]]:
    """
    Reads the exact line strip from ALL covering source PNG frames using an escalating
    multi-variant OCR ensemble (NEVER biasing toward `current_text`!) and returns deduplicated
    source-image-grounded candidates with method provenance and visual consistency scores.
    """
    from ocr_engine import (
        _normalize_codescan_tags,
        _recognize_row_slice_cached,
        decode_short_code_glyphs,
        get_rapid_ocr,
        join_wrapped_row_slices,
    )
    from services.file_type_stitcher import stitch_and_normalize_line_for_file_type
    from services.ocr_service import rescan_lines_on_image_sync, sanitize_line_text

    cache = frame_scan_cache if frame_scan_cache is not None else {}
    raw_candidates: List[Tuple[str, str, str]] = []  # (text, method, frame_id)
    vm = dict(visual_metrics or {})

    all_frames_blank = bool(frame_entries)
    ocr = get_rapid_ocr()

    for fid, img_path, finfo in frame_entries:
        if cancel_check is not None and cancel_check():
            break
        if deadline_mono is not None and time.perf_counter() >= deadline_mono:
            break
        f_geom = _load_or_scan_frame_geometry(img_path, finfo, cache)
        img = f_geom.get("img")
        if img is None:
            all_frames_blank = False
            continue

        h = int(f_geom["h"])
        scale_x = float(f_geom["scale_x"])
        scale_y = float(f_geom["scale_y"])
        x_code_start = int(f_geom["x_code_start"])
        code_col0_x = float(f_geom["code_col0_x"])
        code_col0_rel = max(0.0, code_col0_x - float(x_code_start))
        x_code_end = int(f_geom["x_code_end"])
        char_pitch_x = max(1.0, float(f_geom["char_pitch_x"]))
        lines_by_ln = f_geom["lines_by_ln"]
        bboxes = f_geom["bboxes"]
        l_obj = dict(lines_by_ln.get(line_number) or {"line_number": line_number, "gutter_number": line_number, "text": current_text})

        l_metrics = inspect_source_image_line_metrics(img_path, [line_number], finfo=finfo, frame_scan_cache=cache).get(line_number)
        if not l_metrics:
            all_frames_blank = False
            continue
        if not vm:
            vm = dict(l_metrics)

        if l_metrics.get("is_visually_blank"):
            raw_candidates.append(("", "pixel_blank_gate", fid))
            continue

        all_frames_blank = False
        y1 = int(l_metrics["y_top"])
        y2 = int(l_metrics["y_bottom"])
        code_strip = img[y1:y2, x_code_start:x_code_end]
        if code_strip.size == 0:
            continue

        gray_strip = cv2.cvtColor(code_strip, cv2.COLOR_BGR2GRAY) if code_strip.ndim == 3 else code_strip
        bg_med = float(np.median(gray_strip))
        bg_val = int(round(bg_med))
        bleed_end_col = max(4, int(round(5 * scale_x)))
        sep_end_col = max(6, int(round(14 * scale_x)))
        fg_mask = np.abs(gray_strip.astype(np.int16) - bg_med) > 18
        if fg_mask.shape[1] > sep_end_col and np.count_nonzero(fg_mask[:, bleed_end_col:sep_end_col]) == 0:
            fg_mask[:, :bleed_end_col] = False

        vis_indent_cols = int(l_metrics.get("visual_indent_cols") or 0)
        indent_prefix = " " * vis_indent_cols
        is_wrapped = bool(l_metrics.get("is_wrapped"))

        # Variant 1: Standard high-precision row slice rescan
        try:
            rescanned_list, _ = rescan_lines_on_image_sync(
                image_path=img_path,
                line_numbers=[line_number],
                existing_lines=[dict(l_obj)],
                existing_bboxes=bboxes,
            )
            if rescanned_list:
                r1 = str(rescanned_list[0].get("text") or "")
                if r1:
                    raw_candidates.append((r1, "tight_rapidocr", fid))
        except Exception:
            pass

        # Variant 2: Short-glyph pixel decoder (for `{`, `}`, `);`, `};`, `],`, etc.)
        ink_w = int(l_metrics.get("ink_w") or 0)
        ink_x1 = int(l_metrics.get("ink_x1") or 0)
        ink_x2 = int(l_metrics.get("ink_x2") or 0)
        if not is_wrapped and 0 < ink_w <= int(round(68 * scale_x)):
            try:
                sg = decode_short_code_glyphs(fg_mask[:, ink_x1 : ink_x2 + 1])
                if sg:
                    raw_candidates.append((indent_prefix + sg, "short_glyph_decoder", fid))
            except Exception:
                pass

        # Variant 3 & 4: 2x bicubic upscale AND 3x CLAHE + unsharp mask upscale
        if ocr is not None:
            clean_crop = code_strip[:, max(bleed_end_col, ink_x1 - 6) : min(code_strip.shape[1], ink_x2 + 8)]
            if clean_crop.size == 0:
                clean_crop = code_strip[:, bleed_end_col:] if code_strip.shape[1] > bleed_end_col else code_strip
            pad_px = 10
            padded = cv2.copyMakeBorder(
                clean_crop, pad_px, pad_px, pad_px, pad_px, cv2.BORDER_CONSTANT, value=(bg_val, bg_val, bg_val)
            )

            # 2x Bicubic upscale (handles wrapped multi-row OR single-row cleanly)
            try:
                if is_wrapped:
                    pitch_y = 27.0 * scale_y
                    n_sub = max(2, int(round((y2 - y1) / max(1.0, pitch_y))))
                    sub_parts_2x: List[str] = []
                    for sub_r in range(n_sub):
                        sy1 = max(y1, int(round(y1 + sub_r * pitch_y)))
                        sy2 = min(y2, int(round(y1 + (sub_r + 1) * pitch_y)))
                        if sy2 <= sy1 + 4:
                            continue
                        sub_s = img[sy1:sy2, x_code_start:x_code_end]
                        if sub_s.size == 0:
                            continue
                        sg_s = cv2.cvtColor(sub_s, cv2.COLOR_BGR2GRAY) if sub_s.ndim == 3 else sub_s
                        sfg_s = np.abs(sg_s.astype(np.int16) - float(np.median(sg_s))) > 18
                        if int(np.count_nonzero(sfg_s)) < 8:
                            continue
                        _, sxs = np.where(sfg_s)
                        if len(sxs) == 0:
                            continue
                        st = sub_s[:, max(0, int(sxs.min()) - 6) : min(sub_s.shape[1], int(sxs.max()) + 8)]
                        st_up = cv2.resize(st, None, fx=2.0, fy=2.0, interpolation=cv2.INTER_CUBIC)
                        s_txt, _ = _recognize_row_slice_cached(ocr, st_up)
                        if s_txt:
                            sub_parts_2x.append(s_txt)
                    if sub_parts_2x:
                        t_w2 = sanitize_line_text(line_number, indent_prefix + join_wrapped_row_slices(sub_parts_2x))
                        if t_w2:
                            raw_candidates.append((t_w2, "upscale_2x_wrapped", fid))
                else:
                    up2 = cv2.resize(padded, None, fx=2.0, fy=2.0, interpolation=cv2.INTER_CUBIC)
                    rec2, _ = _recognize_row_slice_cached(ocr, up2)
                    if rec2:
                        raw_candidates.append((sanitize_line_text(line_number, indent_prefix + rec2), "upscale_2x_rec", fid))
                    det2, _ = ocr(up2)
                    if det2:
                        sorted_w2 = sorted(det2, key=lambda r: float(np.min(np.array(r[0])[:, 0])))
                        body2 = " ".join(str(r[1]).strip() for r in sorted_w2 if str(r[1]).strip())
                        if body2:
                            raw_candidates.append((sanitize_line_text(line_number, indent_prefix + body2), "upscale_2x_det", fid))
            except Exception:
                pass

            # 3x Bicubic + CLAHE + Unsharp Mask (recovers eroded thin symbols & punctuation)
            if not is_wrapped:
                try:
                    up3 = cv2.resize(padded, None, fx=3.0, fy=3.0, interpolation=cv2.INTER_CUBIC)
                    gray3 = cv2.cvtColor(up3, cv2.COLOR_BGR2GRAY) if up3.ndim == 3 else up3
                    clahe = cv2.createCLAHE(clipLimit=2.2, tileGridSize=(8, 8))
                    enh3 = clahe.apply(gray3)
                    blur3 = cv2.GaussianBlur(enh3, (0, 0), 1.0)
                    sharp3 = cv2.addWeighted(enh3, 1.35, blur3, -0.35, 0)
                    sharp3_bgr = cv2.cvtColor(sharp3, cv2.COLOR_GRAY2BGR)
                    rec3, _ = _recognize_row_slice_cached(ocr, sharp3_bgr)
                    if rec3:
                        raw_candidates.append((sanitize_line_text(line_number, indent_prefix + rec3), "upscale_3x_clahe", fid))
                except Exception:
                    pass

        # Variant 5: Optional Multimodal Vision AI Escalation on cropped strip (strictly budgeted)
        if use_vision_ai:
            vis_strip = img[max(0, y1 - 2) : min(h, y2 + 2), max(0, x_code_start - 4) : x_code_end]
            for v_txt, v_method in _vision_retranscribe_suspect_line_from_crop(
                vis_strip,
                line_number,
                current_text=current_text,
                file_context=file_context,
                vision_budget=vision_budget,
            ):
                raw_candidates.append((v_txt, v_method, fid))

    if all_frames_blank and frame_entries:
        return [{
            "text": "",
            "method": "pixel_blank_gate",
            "frame_id": frame_entries[0][0],
            "blank_locked": True,
            "visual_error": 0,
            "consensus_votes": len(frame_entries),
        }]

    # Expand with file-type-specific normalization & calibrated pixel-indent alignment on source-image reads
    expanded: List[Tuple[str, str, str]] = []
    vis_indent = int(vm.get("visual_indent_cols") or 0) if vm else 0
    for cand_txt, meth, fid in raw_candidates:
        if cand_txt is None:
            continue
        cleaned = _normalize_codescan_tags(cand_txt.rstrip("\r\n")) if is_wrapper_line else cand_txt.rstrip("\r\n")
        expanded.append((cleaned, meth, fid))

        # Apply file-type-specific line normalization
        ft_txt, ft_fixes = stitch_and_normalize_line_for_file_type(
            cleaned,
            file_type=file_type,
            ext=ext,
            is_wrapper_line=is_wrapper_line,
            is_fence_line=is_fence_line,
        )
        if ft_txt != cleaned and ft_fixes:
            expanded.append((ft_txt, f"{meth}+file_type_norm", fid))

        # Pixel-calibrated leading indentation alignment (only using visual ink col measured from source PNG!)
        if vm and not vm.get("is_visually_blank") and cleaned.strip():
            stripped_body = cleaned.lstrip(" ")
            cur_ind = len(cleaned) - len(stripped_body)
            if cur_ind != vis_indent:
                expanded.append(((" " * vis_indent) + stripped_body, f"{meth}+pixel_indent", fid))
            if ft_txt.strip() and (len(ft_txt) - len(ft_txt.lstrip(" "))) != vis_indent:
                expanded.append(((" " * vis_indent) + ft_txt.lstrip(" "), f"{meth}+ft_pixel_indent", fid))

    # Deduplicate and score candidates by consensus count + visual column accuracy
    by_text: Dict[str, Dict[str, Any]] = {}
    vis_tot = int(vm.get("visual_total_cols") or 0) if vm else 0
    for txt, meth, fid in expanded:
        entry = by_text.get(txt)
        vis_err = abs(len(txt) - vis_tot) if vis_tot > 0 else 0
        if entry is None:
            by_text[txt] = {
                "text": txt,
                "method": meth,
                "methods": [meth],
                "frame_id": fid,
                "blank_locked": (txt == "" and bool(vm.get("is_visually_blank"))),
                "visual_error": vis_err,
                "consensus_votes": 1,
            }
        else:
            entry["consensus_votes"] += 1
            if meth not in entry["methods"]:
                entry["methods"].append(meth)

    cand_list = list(by_text.values())
    cand_list.sort(
        key=lambda c: (
            -int(c["consensus_votes"]),
            int(c["visual_error"]),
            0 if "vision_" in str(c["method"]) else (1 if "3x" in str(c["method"]) else 2),
        )
    )
    return cand_list


def _solve_exact_multiline_delta_combo(
    line_choices: List[Tuple[int, str, List[Dict[str, Any]]]],
    target_d_chars: int,
    target_d_bytes: int,
    *,
    max_lines: int = 8,
    max_cands_per_line: int = 4,
) -> Optional[List[Tuple[int, Dict[str, Any]]]]:
    """
    Bounded DP / exact subset solver over source-image-derived line candidates.
    Finds the highest-consensus combination of source-image repairs across up to `max_lines`
    suspect lines whose total `(delta_chars, delta_bytes)` EXACTLY cancels the file's
    `(-chars_delta, -size_delta)`!
    NEVER invents synthetic text — every candidate comes strictly from source-image OCR!
    """
    items = line_choices[:max_lines]
    # DP state: `(dc, db) -> (score_tuple, chosen_list)`
    dp: Dict[Tuple[int, int], Tuple[Tuple[int, int, int], List[Tuple[int, Dict[str, Any]]]]] = {
        (0, 0): ((0, 0, 0), [])
    }

    for ln, old_txt, cands in items:
        old_c = len(old_txt)
        old_b = len(old_txt.encode("utf-8"))
        # Option 0: leave line unchanged
        next_dp = dict(dp)
        # Options 1..K: apply one source-image candidate for this line
        top_cands = [c for c in cands if c.get("text") != old_txt][:max_cands_per_line]
        for cand in top_cands:
            c_txt = str(cand.get("text") or "")
            dc = len(c_txt) - old_c
            db_v = len(c_txt.encode("utf-8")) - old_b
            votes = int(cand.get("consensus_votes") or 1)
            vis_err = int(cand.get("visual_error") or 0)
            for (prev_dc, prev_db), (prev_sc, prev_picks) in dp.items():
                ndc = prev_dc + dc
                ndb = prev_db + db_v
                # Bound search window tightly around target deltas
                if abs(ndc) > abs(target_d_chars) + 60 or abs(ndb) > abs(target_d_bytes) + 80:
                    continue
                # Score tuple: maximize consensus votes, minimize visual error, minimize # changed lines
                new_sc = (prev_sc[0] + votes, prev_sc[1] - vis_err, prev_sc[2] - 1)
                existing = next_dp.get((ndc, ndb))
                if existing is None or new_sc > existing[0]:
                    next_dp[(ndc, ndb)] = (new_sc, prev_picks + [(ln, cand)])
        dp = next_dp

    hit = dp.get((target_d_chars, target_d_bytes))
    if hit and hit[1]:
        return hit[1]
    return None


def _select_converging_updates_for_file(
    file_audit: Dict[str, Any],
    suspect_candidates: List[Tuple[int, str, bool, List[Dict[str, Any]]]],
    *,
    allow_greedy_step: bool = True,
) -> List[Tuple[int, Dict[str, Any], str]]:
    """
    Selects which source-image candidates to apply for a mismatched file:
      1. Always applies unambiguous blank-gate or boundary/wrapper repairs.
      2. Checks exact single-line closure `(dc, db) == (-chars_delta, -size_delta)` (LF or CRLF).
      3. Checks exact multi-line DP closure across top source-image candidates.
      4. Optionally applies best monotonic greedy step strictly reducing `|chars_delta| + |size_delta|`.
    Returns `[(line_number, chosen_candidate, selection_reason)]`.
    """
    chosen: List[Tuple[int, Dict[str, Any], str]] = []
    chosen_lns: Set[int] = set()

    exp_chars = int(file_audit.get("expected_chars") or 0)
    exp_size = int(file_audit.get("expected_size") or 0)
    lines_delta = int(file_audit.get("lines_delta") or 0)
    chars_delta = int(file_audit.get("chars_delta") or 0)
    size_delta = int(file_audit.get("size_delta") or 0)
    structural_issue = bool(
        file_audit.get("missing_from_ocr")
        or not file_audit.get("markers_paired")
        or not file_audit.get("has_all_start_attributes")
        or not file_audit.get("start_line_matches")
        or not file_audit.get("end_line_matches")
        or bool(file_audit.get("tag_vs_map_mismatches"))
        or lines_delta != 0
    )

    # Step 1: Boundary/structural, blank-gate, or missing-ink repairs always go first
    remaining_for_delta: List[Tuple[int, str, List[Dict[str, Any]]]] = []
    for ln, old_txt, is_bound, cands in suspect_candidates:
        if not cands:
            continue
        top = cands[0]
        top_txt = str(top.get("text") or "")
        if top.get("blank_locked") and old_txt.strip():
            chosen.append((ln, top, "pixel_blank_gate_repair"))
            chosen_lns.add(ln)
            continue
        if not old_txt.strip() and top_txt.strip() and not top.get("blank_locked"):
            chosen.append((ln, top, "missing_ink_line_source_reocr"))
            chosen_lns.add(ln)
            continue
        if is_bound and structural_issue:
            diff_cands = [c for c in cands if c.get("text") != old_txt]
            if diff_cands:
                # Prefer a candidate that restores CODESCAN tag, heading, or code fence cleanly
                best_b = max(
                    diff_cands,
                    key=lambda c: (
                        1 if ("CODESCAN_FILE_" in str(c.get("text") or "") or str(c.get("text") or "").strip().startswith(("### ", "```"))) else 0,
                        int(c.get("consensus_votes") or 1),
                        -int(c.get("visual_error") or 0),
                    ),
                )
                chosen.append((ln, best_b, "structural_boundary_source_reocr"))
                chosen_lns.add(ln)
                continue
        if structural_issue and top_txt != old_txt and (
            "CODESCAN_FILE_" in top_txt or top_txt.strip().startswith(("### ", "```"))
        ):
            chosen.append((ln, top, "interior_marker_source_reocr"))
            chosen_lns.add(ln)
            continue
        if not is_bound:
            remaining_for_delta.append((ln, old_txt, cands))

    if chosen:
        # Re-verify structure right away after structural/blank-gate fixes before running char/byte delta solver!
        return chosen
    if structural_issue:
        # If boundary lines were clean yet structural mismatch persists, apply top differing source-image reads
        for ln, old_txt, cands in remaining_for_delta[:6]:
            diff_c = [c for c in cands if str(c.get("text") or "") != old_txt]
            if diff_c:
                chosen.append((ln, diff_c[0], "structural_body_source_reocr"))
        return chosen
    if exp_chars <= 0 and exp_size <= 0:
        return chosen

    # Target deltas to cancel (prioritize LF exact closure — both single-line AND multi-line DP —
    # strictly before trying CRLF so a multi-line LF error cannot accidentally collide with CRLF!)
    target_pairs: List[Tuple[int, int]] = []
    if exp_chars > 0 and exp_size > 0:
        lf_dc = exp_chars - int(file_audit.get("actual_chars_lf") or 0)
        lf_db = exp_size - int(file_audit.get("actual_size_lf") or 0)
        target_pairs.append((lf_dc, lf_db))
        crlf_dc = exp_chars - int(file_audit.get("actual_chars_crlf") or 0)
        crlf_db = exp_size - int(file_audit.get("actual_size_crlf") or 0)
        if (crlf_dc, crlf_db) not in target_pairs:
            target_pairs.append((crlf_dc, crlf_db))
    elif exp_size > 0:
        lf_db = exp_size - int(file_audit.get("actual_size_lf") or 0)
        target_pairs.append((0, lf_db))
        crlf_db = exp_size - int(file_audit.get("actual_size_crlf") or 0)
        if (0, crlf_db) not in target_pairs:
            target_pairs.append((0, crlf_db))
    elif exp_chars > 0:
        lf_dc = exp_chars - int(file_audit.get("actual_chars_lf") or 0)
        target_pairs.append((lf_dc, 0))
        crlf_dc = exp_chars - int(file_audit.get("actual_chars_crlf") or 0)
        if (crlf_dc, 0) not in target_pairs:
            target_pairs.append((crlf_dc, 0))

    # Step 2 & 3: For each EOL target (LF first, then CRLF), try Single-Line Closure then Multi-Line DP Closure
    for tgt_dc, tgt_db in target_pairs:
        if tgt_dc == 0 and tgt_db == 0:
            continue
        # Step 2: Single-line exact closure for this EOL target
        best_single: Optional[Tuple[Tuple[int, int], int, Dict[str, Any]]] = None
        for ln, old_txt, cands in remaining_for_delta:
            old_c = len(old_txt)
            old_b = len(old_txt.encode("utf-8"))
            for cand in cands:
                c_txt = str(cand.get("text") or "")
                if c_txt == old_txt:
                    continue
                dc = len(c_txt) - old_c
                db_v = len(c_txt.encode("utf-8")) - old_b
                chars_hit = (exp_chars <= 0) or (dc == tgt_dc)
                size_hit = (exp_size <= 0) or (db_v == tgt_db)
                if chars_hit and size_hit:
                    sc = (int(cand.get("consensus_votes") or 1), -int(cand.get("visual_error") or 0))
                    if best_single is None or sc > best_single[0]:
                        best_single = (sc, ln, cand)
        if best_single is not None:
            return [(best_single[1], best_single[2], "exact_single_line_attribute_closure")]

        # Step 3: Multi-line DP exact closure for this EOL target before falling through to CRLF!
        if exp_chars > 0 or exp_size > 0:
            combo = _solve_exact_multiline_delta_combo(
                remaining_for_delta,
                target_d_chars=tgt_dc,
                target_d_bytes=tgt_db,
                max_lines=8,
                max_cands_per_line=4,
            )
            if combo:
                return [(ln, cand, "exact_multiline_attribute_closure") for ln, cand in combo]

    # Step 4: Monotonic greedy improvement (strictly reduces |chars_delta| + |size_delta| using top source-image reads)
    if allow_greedy_step:
        rem_dc = chars_delta
        rem_db = size_delta
        greedy_picks: List[Tuple[int, Dict[str, Any], str]] = []
        for ln, old_txt, cands in remaining_for_delta:
            old_c = len(old_txt)
            old_b = len(old_txt.encode("utf-8"))
            cur_err = (abs(rem_dc) if exp_chars > 0 else 0) + (abs(rem_db) if exp_size > 0 else 0)
            best_c = None
            best_gain = 0
            for cand in cands[:4]:
                c_txt = str(cand.get("text") or "")
                if c_txt == old_txt:
                    continue
                dc = len(c_txt) - old_c
                db_v = len(c_txt.encode("utf-8")) - old_b
                new_dc = rem_dc + dc
                new_db = rem_db + db_v
                new_err = (abs(new_dc) if exp_chars > 0 else 0) + (abs(new_db) if exp_size > 0 else 0)
                gain = cur_err - new_err
                # Also accept same-length character fix if top candidate has strong source-image consensus (e.g., 0 vs O)
                if gain > best_gain:
                    best_gain = gain
                    best_c = (cand, new_dc, new_db)
            if best_c is not None and best_gain > 0:
                cand_obj, rem_dc, rem_db = best_c
                greedy_picks.append((ln, cand_obj, f"monotonic_delta_reduction(-{best_gain})"))
                if (exp_chars <= 0 or rem_dc == 0) and (exp_size <= 0 or rem_db == 0):
                    break
        if greedy_picks:
            return greedy_picks

        # Same-length substitution check (e.g., high-consensus Vision AI or 3x CLAHE disagrees with OCR on same length)
        for ln, old_txt, cands in remaining_for_delta[:6]:
            for cand in cands[:2]:
                c_txt = str(cand.get("text") or "")
                if c_txt and c_txt != old_txt and (
                    "vision_" in str(cand.get("method") or "")
                    or int(cand.get("consensus_votes") or 0) >= 2
                ):
                    if len(c_txt.encode("utf-8")) != len(old_txt.encode("utf-8")) or "vision_" in str(cand.get("method") or ""):
                        return [(ln, cand, "source_image_consensus_refinement")]

    return []


def reconcile_part_attributes_from_source_images(
    project_id: Optional[str] = None,
    *,
    max_iterations: int = 5,
    use_vision_ai: bool = True,
    expand_to_all_file_lines_on_stubborn: bool = True,
    max_lines_per_file_per_pass: int = 40,
    max_wall_seconds: float = 90.0,
    max_vision_calls: int = 12,
    offline_overlay_detected: bool = False,
    custom_line_reocr_fn: Optional[Callable[[int, str, Dict[str, Any], int], List[Dict[str, Any]]]] = None,
    progress_cb: Optional[Callable[[Dict[str, Any]], None]] = None,
) -> Dict[str, Any]:
    """
    Closed-loop iterative source-image reconciliation engine for a single part project:
      1. Evaluates EVERY part attribute and EVERY file attribute against `_map.md` & `CODESCAN_FILE_START`.
      2. Whenever any part or file attribute does not precisely match, references the source PNG frame(s)
         to determine which exact lines need updating and applies verified multi-variant source-image OCR
         (escalating to full-file inspection and Vision AI if needed).
      3. Loops until 100% of part and file attributes precisely match or all source-image strategies
         converge, persisting updated lines to `state.document_lines` and SQLite.
    """
    from services.file_type_stitcher import (
        resolve_line_file_type_map,
        stitch_and_normalize_lines_by_file_type,
    )

    t0 = time.perf_counter()
    pid = str(project_id or state.get_current_project_id() or "").strip()
    proj = (db.get_project(pid) if pid else None) or db.get_active_project() or {}
    eff_pid = str(proj.get("id") or pid)

    # Ensure active project lines are loaded
    if eff_pid and state.get_current_project_id() != eff_pid:
        try:
            db.activate_project(eff_pid)
            state.load_persisted_state()
        except Exception:
            pass

    if not state.document_lines and eff_pid:
        try:
            db_lines = db.get_document_lines(eff_pid)
            for k, v in db_lines.items():
                state.document_lines[int(k)] = state.MasterLine(
                    str(v.get("text") or ""),
                    line_number=int(k),
                    gutter_number=int(k),
                    confidence=float(v.get("confidence", 0.99) or 0.99),
                    frame_id=v.get("frame_id") or "",
                    status="verified" if v.get("verified") else "ok",
                )
        except Exception:
            pass

    frames_list: List[Dict[str, Any]] = []
    if eff_pid:
        try:
            frames_list = list(db.get_frames(eff_pid) or [])
        except Exception:
            frames_list = []
    if not frames_list and state.captured_frames:
        frames_list = list(state.captured_frames.values())

    md_lines = _doc_map_to_md_lines(state.document_lines)
    initial_eval = evaluate_part_and_files_attributes(
        md_lines,
        project_id=eff_pid or None,
        project=proj,
        offline_overlay_detected=offline_overlay_detected,
    )

    if initial_eval["exact_100pct_match"]:
        dur_ms = max(1, int((time.perf_counter() - t0) * 1000))
        return {
            "status": "matched",
            "project_id": eff_pid,
            "exact_100pct_match": True,
            "all_part_attributes_match": True,
            "all_file_attributes_match": True,
            "iterations_run": 0,
            "total_lines_updated": 0,
            "total_files_reconciled": 0,
            "repairs": [],
            "iteration_history": [],
            "initial_evaluation": _compact_eval_summary(initial_eval),
            "final_evaluation": _compact_eval_summary(initial_eval),
            "part_attributes": initial_eval["part_attributes"],
            "part_discrepancies": [],
            "unresolved_files": [],
            "duration_ms": dur_ms,
            "message": (
                f"100% Part & File Attributes Matched ({initial_eval['matched_files_count']}/{initial_eval['total_expected_files']} files exact)"
            ),
        }

    frame_scan_cache: Dict[str, Dict[str, Any]] = {}
    all_repairs: List[Dict[str, Any]] = []
    iteration_history: List[Dict[str, Any]] = []
    reconciled_file_paths: Set[str] = set()
    dirty_line_nums: Set[int] = set()

    cur_eval = initial_eval
    eff_max_iters = max(1, int(max_iterations or 5))
    eff_max_wall_s = float(max_wall_seconds) if (max_wall_seconds is not None and float(max_wall_seconds) > 0) else 0.0
    deadline_mono = (t0 + eff_max_wall_s) if eff_max_wall_s > 0 else None
    vision_budget: Dict[str, Any] = {
        "remaining_calls": max(0, int(max_vision_calls or 0)) if use_vision_ai else 0,
        "calls_made": 0,
        "ollama_checked": False,
        "ollama_ok": False,
        "ollama_failures": 0,
        "gemini_failures": 0,
    }
    budget_exhausted = False
    vision_tried = False
    full_file_tried = False
    iterations_run = 0

    def _is_budget_or_cancelled() -> bool:
        nonlocal budget_exhausted
        if eff_pid and state.is_project_id_deleted(eff_pid):
            return True
        if eff_max_wall_s > 0 and (time.perf_counter() - t0) >= eff_max_wall_s:
            budget_exhausted = True
            return True
        return False

    try:
      for it in range(1, eff_max_iters + 1):
        if _is_budget_or_cancelled():
            break
        iterations_run = it
        mismatched = list(cur_eval.get("mismatched_files") or [])
        if not mismatched and cur_eval["exact_100pct_match"]:
            break

        # Escalation schedule across iterations:
        #   Iter 1: Targeted high-priority suspects + multi-variant RapidOCR + pixel-indent + file-type norm
        #   Iter 2: Broader suspects + full-file scan if small or still mismatched
        #   Iter 3+: Full-file scan + bounded Vision AI escalation (if enabled)
        include_all_for_pass = bool(expand_to_all_file_lines_on_stubborn and (it >= 2 or full_file_tried))
        enable_vision_for_pass = bool(use_vision_ai and (it >= 3 or (it >= 2 and full_file_tried)))
        if include_all_for_pass:
            full_file_tried = True
        if enable_vision_for_pass:
            vision_tried = True

        line_type_map = resolve_line_file_type_map(state.document_lines, project=proj)
        iter_updates = 0
        iter_files_touched = 0

        for fa in mismatched:
            if _is_budget_or_cancelled():
                break
            fp_label = str(fa.get("normalized_path") or fa.get("path") or "")
            suspects = diagnose_file_suspect_lines_from_source_images(
                fa,
                state.document_lines,
                project_id=eff_pid or None,
                frames_list=frames_list,
                frame_scan_cache=frame_scan_cache,
                include_all_lines=include_all_for_pass,
                deadline_mono=deadline_mono,
                cancel_check=_is_budget_or_cancelled,
            )
            if not suspects:
                # Fallback: inspect lines inside the file's expected range directly
                s_lo = max(1, int(fa.get("expected_start_line") or fa.get("tag_start_md_line") or 1))
                s_hi = max(s_lo, int(fa.get("expected_end_line") or fa.get("end_md_line") or s_lo))
                for ln_fb in range(s_lo, min(s_hi, s_lo + max_lines_per_file_per_pass) + 1):
                    meta_fb = _line_val_to_meta(state.document_lines.get(ln_fb))
                    cov_fb = _resolve_covering_frames_for_line(
                        ln_fb,
                        project_id=eff_pid or None,
                        line_meta_fid=str(meta_fb.get("frame_id") or ""),
                        frames_list=frames_list,
                    )
                    suspects.append({
                        "line_number": ln_fb,
                        "priority_score": 5.0,
                        "reasons": ["fallback_span_scan"],
                        "current_text": _line_val_to_text(state.document_lines.get(ln_fb)),
                        "is_boundary": ln_fb in (s_lo, s_lo + 1, s_hi - 1, s_hi),
                        "frame_entries": cov_fb,
                        "frame_ids": [c[0] for c in cov_fb],
                        "visual_metrics": {},
                    })

            cap_limit = max_lines_per_file_per_pass if not include_all_for_pass else max(max_lines_per_file_per_pass * 2, 120)
            suspect_cands: List[Tuple[int, str, bool, List[Dict[str, Any]]]] = []

            for susp in suspects[:cap_limit]:
                if _is_budget_or_cancelled():
                    break
                ln = int(susp["line_number"])
                cur_txt = str(susp.get("current_text") or "")
                is_bound = bool(susp.get("is_boundary"))
                lt_ctx = line_type_map.get(ln) or {}
                f_type = str(lt_ctx.get("file_type") or "text")
                f_ext = str(lt_ctx.get("ext") or fa.get("type") or ".txt")
                is_wrap_ln = bool(lt_ctx.get("is_wrapper_line") or is_bound)
                is_fence_ln = bool(lt_ctx.get("is_fence_line"))

                if custom_line_reocr_fn is not None:
                    cands = list(custom_line_reocr_fn(ln, cur_txt, fa, it) or [])
                else:
                    cands = extract_source_image_line_candidates(
                        line_number=ln,
                        current_text=cur_txt,
                        frame_entries=susp.get("frame_entries") or [],
                        file_type=f_type,
                        ext=f_ext,
                        is_wrapper_line=is_wrap_ln,
                        is_fence_line=is_fence_ln,
                        visual_metrics=susp.get("visual_metrics"),
                        use_vision_ai=enable_vision_for_pass,
                        file_context={
                            "path": fp_label,
                            "file_type": f_type,
                            "chars_delta": fa.get("chars_delta", 0),
                            "size_delta": fa.get("size_delta", 0),
                            "lines_delta": fa.get("lines_delta", 0),
                        },
                        frame_scan_cache=frame_scan_cache,
                        vision_budget=vision_budget,
                        deadline_mono=deadline_mono,
                        cancel_check=_is_budget_or_cancelled,
                    )
                if cands:
                    suspect_cands.append((ln, cur_txt, is_bound, cands))

            picks = _select_converging_updates_for_file(
                fa,
                suspect_cands,
                allow_greedy_step=True,
            )
            if not picks:
                continue

            file_touched = False
            now_iso = datetime.now().isoformat()
            for ln, cand_obj, sel_reason in picks:
                new_txt = str(cand_obj.get("text") or "")
                old_entry = state.document_lines.get(ln)
                old_txt = _line_val_to_text(old_entry)
                old_meta_chk = _line_val_to_meta(old_entry)
                if new_txt == old_txt and old_entry is not None:
                    continue
                # Safety guard: NEVER allow single-row source-image re-OCR to truncate an already-assembled
                # multi-row wrapped line (`is_wrapped=True`), replace a non-blank line with an unrelated shifted
                # crop (`sim < 0.35`), or strip ALL leading spaces from an indented line!
                if old_meta_chk.get("is_wrapped") and old_txt.strip() and len(new_txt) < int(len(old_txt) * 0.78):
                    continue
                if old_txt.strip() and new_txt.strip() and sel_reason not in ("structural_boundary_source_reocr", "interior_marker_source_reocr"):
                    from difflib import SequenceMatcher as _G45SM
                    if _G45SM(None, old_txt.strip().lower(), new_txt.strip().lower(), autojunk=False).ratio() < 0.35:
                        continue
                old_ind_chk = len(old_txt) - len(old_txt.lstrip(" "))
                new_ind_chk = len(new_txt) - len(new_txt.lstrip(" "))
                if old_ind_chk >= 2 and new_ind_chk == 0 and new_txt.strip() and old_txt.strip():
                    new_txt = (" " * old_ind_chk) + new_txt.lstrip(" ")
                new_meta = _line_val_to_meta(old_entry)
                new_meta.update({
                    "line_number": ln,
                    "gutter_number": ln,
                    "is_blank": not bool(new_txt.strip()),
                    "blank_locked": bool(cand_obj.get("blank_locked")),
                    "status": "verified",
                    "confidence": 0.995,
                    "reconciled_from_source_image": True,
                    "reconciliation_iteration": it,
                    "reconciliation_method": str(cand_obj.get("method") or "source_image"),
                    "reconciliation_reason": sel_reason,
                    "frame_id": str(cand_obj.get("frame_id") or new_meta.get("frame_id") or ""),
                    "updated_at": now_iso,
                })
                state.document_lines[ln] = state.MasterLine(new_txt, **new_meta)
                dirty_line_nums.add(ln)
                iter_updates += 1
                file_touched = True
                all_repairs.append({
                    "iteration": it,
                    "file_path": fp_label,
                    "line_number": ln,
                    "frame_id": new_meta["frame_id"],
                    "method": new_meta["reconciliation_method"],
                    "reason": sel_reason,
                    "before": old_txt[:160],
                    "after": new_txt[:160],
                })
            if file_touched:
                iter_files_touched += 1
                reconciled_file_paths.add(fp_label)

        # Re-run file-type-specific line normalization on updated lines before re-auditing
        if iter_updates > 0:
            stitch_and_normalize_lines_by_file_type(state.document_lines, project=proj)

        md_lines = _doc_map_to_md_lines(state.document_lines)
        cur_eval = evaluate_part_and_files_attributes(
            md_lines,
            project_id=eff_pid or None,
            project=proj,
            offline_overlay_detected=offline_overlay_detected,
        )

        iter_rec = {
            "iteration": it,
            "lines_updated": iter_updates,
            "files_touched": iter_files_touched,
            "used_full_file_scan": include_all_for_pass,
            "used_vision_ai": enable_vision_for_pass,
            "vision_calls_made": int(vision_budget.get("calls_made", 0)),
            "budget_exhausted": budget_exhausted,
            "matched_files_count": cur_eval["matched_files_count"],
            "total_expected_files": cur_eval["total_expected_files"],
            "mismatched_files_count": cur_eval["mismatched_files_count"],
            "all_part_attributes_match": cur_eval["all_part_attributes_match"],
            "exact_100pct_match": cur_eval["exact_100pct_match"],
        }
        iteration_history.append(iter_rec)
        if progress_cb is not None:
            try:
                progress_cb(iter_rec)
            except Exception:
                pass

        if cur_eval["exact_100pct_match"] or budget_exhausted:
            break

        # Early convergence stop if no updates were possible even after escalating to all strategies
        if iter_updates == 0:
            can_escalate_more = (
                (expand_to_all_file_lines_on_stubborn and not full_file_tried)
                or (use_vision_ai and not vision_tried and int(vision_budget.get("remaining_calls", 0)) > 0)
            )
            if not can_escalate_more:
                break
            if not full_file_tried and expand_to_all_file_lines_on_stubborn:
                full_file_tried = True
            elif not vision_tried and use_vision_ai:
                vision_tried = True

      # Persist all reconciled lines to disk & SQLite
      if dirty_line_nums:
        try:
            state.save_persisted_state()
        except Exception:
            pass
        if eff_pid:
            try:
                batch_dirty = []
                for r_ln in sorted(dirty_line_nums):
                    ml = state.document_lines.get(r_ln)
                    if ml is not None:
                        d_ml = ml.to_dict() if hasattr(ml, "to_dict") else (ml if isinstance(ml, dict) else {"text": str(ml)})
                        batch_dirty.append({
                            "line_number": int(r_ln),
                            "text": str(d_ml.get("text") or ""),
                            "confidence": float(d_ml.get("confidence", 0.995) or 0.995),
                            "frame_id": d_ml.get("frame_id"),
                            "verified": True,
                        })
                if batch_dirty:
                    db.save_dirty_state_transaction(
                        eff_pid,
                        dirty_lines=batch_dirty,
                        deleted_lines=[],
                        cleared=False,
                        dirty_frames=[],
                        deleted_frames=[],
                        telemetry=None,
                    )
            except Exception:
                pass

      # For any still-unresolved files, attach pinpointed suspect line numbers (skip expensive
      # post-loop PNG re-reads when time budget is already exhausted so bundle reproduction never stalls!)
      unresolved_files: List[Dict[str, Any]] = []
      for u_fa in (cur_eval.get("mismatched_files") or []):
        if budget_exhausted or (eff_max_wall_s > 0 and (time.perf_counter() - t0) >= eff_max_wall_s):
            unresolved_files.append({**u_fa, "pinpointed_suspect_lines": []})
            continue
        u_susp = diagnose_file_suspect_lines_from_source_images(
            u_fa,
            state.document_lines,
            project_id=eff_pid or None,
            frames_list=frames_list,
            frame_scan_cache=frame_scan_cache,
            include_all_lines=False,
        )
        unresolved_files.append({
            **u_fa,
            "pinpointed_suspect_lines": [
                {
                    "line_number": s["line_number"],
                    "priority_score": s["priority_score"],
                    "reasons": s["reasons"],
                    "frame_ids": s["frame_ids"],
                }
                for s in u_susp[:12]
            ],
        })
    finally:
      # Immediately release all decoded PNG numpy arrays from RAM before returning!
      frame_scan_cache.clear()
      gc.collect()

    dur_ms = max(1, int((time.perf_counter() - t0) * 1000))
    exact_ok = bool(cur_eval["exact_100pct_match"])
    budget_note = f" [wall-clock budget {eff_max_wall_s:.0f}s reached — proceeding to export]" if budget_exhausted else ""
    msg = (
        f"100% Part & File Attributes Reconciled ✔ ({cur_eval['matched_files_count']}/{cur_eval['total_expected_files']} files exact, "
        f"{len(all_repairs)} line(s) updated from source images in {iterations_run} pass(es) · {round(dur_ms / 1000.0, 2)}s)"
        if exact_ok
        else (
            f"Attribute reconciliation converged with {len(unresolved_files)} unresolved file(s) & "
            f"{len(cur_eval['part_discrepancies'])} part discrepancy(ies) after {iterations_run} pass(es) "
            f"({len(all_repairs)} line(s) repaired · {round(dur_ms / 1000.0, 2)}s){budget_note}"
        )
    )

    return {
        "status": "matched" if exact_ok else "partial",
        "project_id": eff_pid,
        "exact_100pct_match": exact_ok,
        "all_part_attributes_match": bool(cur_eval["all_part_attributes_match"]),
        "all_file_attributes_match": bool(cur_eval["all_file_attributes_match"]),
        "iterations_run": iterations_run,
        "budget_exhausted": budget_exhausted,
        "vision_calls_made": int(vision_budget.get("calls_made", 0)),
        "total_lines_updated": len(all_repairs),
        "total_files_reconciled": len(reconciled_file_paths),
        "repairs": all_repairs[:150],
        "iteration_history": iteration_history,
        "initial_evaluation": _compact_eval_summary(initial_eval),
        "final_evaluation": _compact_eval_summary(cur_eval),
        "part_attributes": cur_eval["part_attributes"],
        "part_discrepancies": cur_eval["part_discrepancies"],
        "unresolved_files": unresolved_files,
        "codescan_verification": cur_eval["codescan_verification"],
        "duration_ms": dur_ms,
        "message": msg,
    }


def _compact_eval_summary(ev: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "exact_100pct_match": bool(ev.get("exact_100pct_match")),
        "all_part_attributes_match": bool(ev.get("all_part_attributes_match")),
        "all_file_attributes_match": bool(ev.get("all_file_attributes_match")),
        "total_expected_files": int(ev.get("total_expected_files") or 0),
        "matched_files_count": int(ev.get("matched_files_count") or 0),
        "mismatched_files_count": int(ev.get("mismatched_files_count") or 0),
        "missing_indexed_files_count": int(ev.get("missing_indexed_files_count") or 0),
        "file_match_rate_pct": float(ev.get("file_match_rate_pct") or 0.0),
        "part_discrepancies": list(ev.get("part_discrepancies") or []),
    }


def reconcile_bundle_attributes_from_source_images(
    *,
    bundle_id: Optional[str] = None,
    project_ids: Optional[List[str]] = None,
    max_iterations: int = 5,
    use_vision_ai: bool = True,
    custom_line_reocr_fn: Optional[Callable[[int, str, Dict[str, Any], int], List[Dict[str, Any]]]] = None,
    progress_cb: Optional[Callable[[Dict[str, Any]], None]] = None,
) -> Dict[str, Any]:
    """
    Runs iterative source-image attribute reconciliation across EVERY part `1..N` in a bundle
    and validates bundle-level aggregate totals (`total_parts`, `total_project_files`,
    `total_lines`, `total_size_bytes`, `total_chars`) as well as every part & file.
    """
    t0 = time.perf_counter()
    target_projects: List[Dict[str, Any]] = []
    if project_ids:
        for pid_i in project_ids:
            pr = db.get_project(str(pid_i))
            if pr:
                target_projects.append(pr)
    elif bundle_id:
        target_projects = db.get_bundle_projects(str(bundle_id))
    else:
        act = db.get_active_project() or {}
        if act.get("bundle_id"):
            target_projects = db.get_bundle_projects(str(act["bundle_id"]))
        elif act.get("id"):
            target_projects = [act]

    target_projects.sort(key=lambda p: (int(p.get("part_number") or 999), p.get("created_at") or ""))
    if not target_projects:
        return {
            "status": "error",
            "exact_100pct_match": False,
            "all_parts_100pct_matched": False,
            "total_parts": 0,
            "matched_parts_count": 0,
            "per_part_reports": [],
            "bundle_discrepancies": ["No bundle part projects found"],
            "message": "No bundle part projects found for attribute reconciliation.",
        }

    per_part_reports: List[Dict[str, Any]] = []
    matched_parts = 0
    total_files_matched = 0
    total_files_expected = 0
    total_lines_updated = 0

    sum_actual_files = 0
    sum_declared_files = 0
    sum_actual_code_lines = 0
    sum_declared_code_lines = 0
    sum_actual_size_bytes = 0
    sum_declared_size_bytes = 0
    sum_actual_chars = 0
    sum_declared_chars = 0

    for p_row in target_projects:
        pid = str(p_row.get("id") or "")
        if not pid:
            continue
        rep = reconcile_part_attributes_from_source_images(
            project_id=pid,
            max_iterations=max_iterations,
            use_vision_ai=use_vision_ai,
            custom_line_reocr_fn=custom_line_reocr_fn,
            progress_cb=progress_cb,
        )
        pa = rep.get("part_attributes") or {}
        fe = rep.get("final_evaluation") or {}

        if rep.get("exact_100pct_match"):
            matched_parts += 1
        total_files_matched += int(fe.get("matched_files_count") or 0)
        total_files_expected += int(fe.get("total_expected_files") or 0)
        total_lines_updated += int(rep.get("total_lines_updated") or 0)

        sum_actual_files += int(pa.get("actual_files_in_part") or 0)
        sum_declared_files += int(pa.get("declared_files_in_part") or 0)
        sum_actual_code_lines += int(pa.get("actual_code_lines_sum") or 0)
        sum_declared_code_lines += int(pa.get("declared_part_lines") or 0)
        sum_actual_size_bytes += int(pa.get("actual_code_size_bytes_sum") or 0)
        sum_declared_size_bytes += int(pa.get("declared_part_size_bytes") or 0)
        sum_actual_chars += int(pa.get("actual_code_chars_sum") or 0)
        sum_declared_chars += int(pa.get("declared_part_chars") or 0)

        per_part_reports.append({
            "project_id": pid,
            "part_number": int(p_row.get("part_number") or pa.get("part_number") or 1),
            "part_file_name": str(p_row.get("part_file_name") or p_row.get("name") or ""),
            "status": rep["status"],
            "exact_100pct_match": bool(rep["exact_100pct_match"]),
            "iterations_run": int(rep["iterations_run"]),
            "total_lines_updated": int(rep["total_lines_updated"]),
            "part_attributes": pa,
            "part_discrepancies": rep["part_discrepancies"],
            "unresolved_files_count": len(rep.get("unresolved_files") or []),
            "unresolved_files": rep.get("unresolved_files") or [],
            "repairs": rep.get("repairs") or [],
            "message": rep.get("message") or "",
        })

    bundle_discrepancies: List[str] = []
    if sum_declared_files > 0 and sum_actual_files != sum_declared_files:
        bundle_discrepancies.append(f"Bundle files mismatch ({sum_actual_files} vs declared {sum_declared_files})")
    if sum_declared_code_lines > 0 and sum_actual_code_lines != sum_declared_code_lines:
        bundle_discrepancies.append(f"Bundle totalLines mismatch ({sum_actual_code_lines} vs declared {sum_declared_code_lines})")
    if sum_declared_size_bytes > 0 and sum_actual_size_bytes != sum_declared_size_bytes:
        bundle_discrepancies.append(f"Bundle totalSizeBytes mismatch ({sum_actual_size_bytes} vs declared {sum_declared_size_bytes})")
    if sum_declared_chars > 0 and sum_actual_chars != sum_declared_chars:
        bundle_discrepancies.append(f"Bundle totalChars mismatch ({sum_actual_chars} vs declared {sum_declared_chars})")

    all_parts_ok = bool(per_part_reports and matched_parts == len(per_part_reports) and not bundle_discrepancies)
    dur_ms = max(1, int((time.perf_counter() - t0) * 1000))
    msg = (
        f"100% Bundle, Part & File Attributes Matched ✔ ({matched_parts}/{len(per_part_reports)} parts · "
        f"{total_files_matched}/{total_files_expected} files exact · {total_lines_updated} line(s) reconciled · {round(dur_ms / 1000.0, 2)}s)"
        if all_parts_ok
        else (
            f"Bundle reconciliation: {matched_parts}/{len(per_part_reports)} parts 100% matched "
            f"({total_files_matched}/{total_files_expected} files exact · {total_lines_updated} line(s) updated)"
        )
    )

    return {
        "status": "matched" if all_parts_ok else "partial",
        "bundle_id": bundle_id or target_projects[0].get("bundle_id"),
        "exact_100pct_match": all_parts_ok,
        "all_parts_100pct_matched": all_parts_ok,
        "total_parts": len(per_part_reports),
        "matched_parts_count": matched_parts,
        "total_files_expected": total_files_expected,
        "total_files_matched": total_files_matched,
        "total_lines_updated": total_lines_updated,
        "bundle_totals": {
            "declared_files": sum_declared_files,
            "actual_files": sum_actual_files,
            "declared_code_lines": sum_declared_code_lines,
            "actual_code_lines": sum_actual_code_lines,
            "declared_size_bytes": sum_declared_size_bytes,
            "actual_size_bytes": sum_actual_size_bytes,
            "declared_chars": sum_declared_chars,
            "actual_chars": sum_actual_chars,
        },
        "bundle_discrepancies": bundle_discrepancies,
        "per_part_reports": per_part_reports,
        "duration_ms": dur_ms,
        "message": msg,
    }
