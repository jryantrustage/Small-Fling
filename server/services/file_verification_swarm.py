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

import asyncio
import hashlib
import os
import re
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
) -> Tuple[Optional[int], Optional[int], Dict[str, Any], str, bool, bool]:
    """
    Parses ordered `(md_line, text)` lines for one file range and returns:
      `(start_md_line, end_md_line, start_attrs, code_body, has_start, has_end)`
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

    for i, (ln, txt) in enumerate(ordered_lines):
        s = txt.strip()
        if heading_line is None:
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

    # Extract code lines strictly inside fences (or directly between START and END markers)
    body_lines: List[str] = []
    if has_start and start_idx >= 0:
        stop_at = end_idx if (has_end and end_idx > start_idx) else n
        raw_slice = [ordered_lines[k][1] for k in range(start_idx + 1, stop_at)]
        # Strip optional opening/closing markdown code fences (```lang ... ```)
        fence_open = -1
        fence_close = -1
        for idx_s, line_s in enumerate(raw_slice):
            if line_s.strip().startswith("```"):
                if fence_open < 0:
                    fence_open = idx_s
                else:
                    fence_close = idx_s
        if fence_open >= 0 and fence_close > fence_open:
            body_lines = raw_slice[fence_open + 1 : fence_close]
        elif fence_open >= 0:
            body_lines = raw_slice[fence_open + 1 :]
            while body_lines and body_lines[-1].strip() == "":
                body_lines.pop()
        else:
            body_lines = raw_slice
    else:
        # Fallback if markers missing: take everything inside first fenced block
        in_fence = False
        for _, txt in ordered_lines:
            if txt.strip().startswith("```"):
                if not in_fence:
                    in_fence = True
                    continue
                else:
                    break
            if in_fence:
                body_lines.append(txt)

    if heading_info and not start_attrs.get("path"):
        start_attrs["path"] = heading_info.get("path", "")
    if heading_info and not start_attrs.get("file_number"):
        start_attrs["file_number"] = heading_info.get("file_number", 0)

    eff_start = heading_line or start_md_line or (ordered_lines[0][0] if ordered_lines else None)
    eff_end = end_md_line or (ordered_lines[-1][0] if ordered_lines else None)
    code_body = "\n".join(body_lines)
    return eff_start, eff_end, start_attrs, code_body, has_start, has_end


def _run_file_ocr_agent_sync(
    project_id: str,
    map_file: Dict[str, Any],
    *,
    session_id: str,
    run_rapidocr_on_missing: bool = True,
) -> Dict[str, Any]:
    """
    Agent 1 (File OCR Agent):
    Gathers markdown lines for `[start_line .. end_line]` from `state.document_lines` / DB,
    and if lines are not yet OCR'd, locates covering captured frames (`frames` + `frame_images`
    high-res PNGs from the session DB / disk cache) and runs RapidOCR on ONLY those frames!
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

    # Collect currently verified lines from state.document_lines or SQLite document_lines
    line_map: Dict[int, str] = {}
    for ln in range(lo, hi + 1):
        if ln in state.document_lines:
            line_map[ln] = _doc_line_text(state.document_lines[ln])
    if len(line_map) < max(1, (end_ln - start_ln + 1)) and project_id:
        try:
            db_lines = db.get_document_lines(project_id) or {}
            for ln in range(lo, hi + 1):
                if ln not in line_map and ln in db_lines:
                    line_map[ln] = _doc_line_text(db_lines[ln])
        except Exception:
            pass

    # If lines are still missing and covering frames exist, run targeted RapidOCR on those frames
    frames_ocr_ran: List[str] = []
    expected_span = max(0, (end_ln - start_ln + 1)) if (start_ln > 0 and end_ln >= start_ln) else 0
    if run_rapidocr_on_missing and covering_frames and (expected_span == 0 or len(line_map) < expected_span):
        try:
            from ocr_engine import scan_frame_with_rapidocr
        except Exception:
            scan_frame_with_rapidocr = None

        if scan_frame_with_rapidocr is not None:
            for cf in covering_frames:
                fid = str(cf.get("frame_id") or "")
                fn = str(cf.get("filename") or f"{fid}.png")
                img_path = state.FRAMES_DIR / fn
                temp_restored = False
                if not img_path.exists():
                    # Pull high-res PNG straight from the session DB `frame_images`!
                    blob = fetch_frame_highres_from_db(fid, session_id=session_id)
                    if blob and blob.get("data"):
                        img_path.parent.mkdir(parents=True, exist_ok=True)
                        img_path.write_bytes(blob["data"])
                        temp_restored = True
                if not img_path.exists():
                    continue
                try:
                    ocr_out = scan_frame_with_rapidocr(str(img_path))
                    extracted = (ocr_out or {}).get("lines") or []
                    for item in extracted:
                        if not isinstance(item, dict):
                            continue
                        ln_i = int(item.get("line_number") or 0)
                        txt_i = str(item.get("text") or "")
                        if ln_i > 0:
                            if lo <= ln_i <= hi and ln_i not in line_map:
                                line_map[ln_i] = txt_i
                            if ln_i not in state.document_lines:
                                state.document_lines[ln_i] = txt_i
                                if project_id:
                                    try:
                                        db.save_document_line(project_id, ln_i, txt_i, True, frame_id=fid)
                                    except Exception:
                                        pass
                    frames_ocr_ran.append(fid)
                except Exception:
                    pass
                finally:
                    if temp_restored:
                        # Keep disk cache warm for subsequent sibling files on same frame
                        pass

    ordered_lines = sorted(line_map.items(), key=lambda kv: kv[0])
    eff_start, eff_end, start_attrs, code_body, has_start, has_end = _extract_file_code_body(ordered_lines)
    body_lines_list = code_body.split("\n") if code_body != "" else []
    ocr_lines_cnt = len(body_lines_list)
    ocr_bytes_lf = len(code_body.encode("utf-8"))
    ocr_bytes_crlf = len(code_body.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-8"))
    ocr_chars_lf = len(code_body)
    ocr_chars_crlf = len(code_body.replace("\r\n", "\n").replace("\n", "\r\n"))

    return {
        "agent": "ocr_agent",
        "covering_frame_ids": covering_fids,
        "frames_ocr_ran": frames_ocr_ran,
        "lines_collected": len(ordered_lines),
        "ocr_start_line": int(eff_start or 0),
        "ocr_end_line": int(eff_end or 0),
        "has_start_marker": has_start,
        "has_end_marker": has_end,
        "markers_paired": bool(has_start and has_end),
        "start_attrs": start_attrs,
        "code_body": code_body,
        "ocr_lines": ocr_lines_cnt,
        "ocr_bytes_lf": ocr_bytes_lf,
        "ocr_bytes_crlf": ocr_bytes_crlf,
        "ocr_chars_lf": ocr_chars_lf,
        "ocr_chars_crlf": ocr_chars_crlf,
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
    target_path.parent.mkdir(parents=True, exist_ok=True)

    code_body = str(ocr_result.get("code_body") or "")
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

    # 8. Byte Size (`code_scan_index.bytes`)
    bytes_ok, chosen_bytes, bytes_delta = _exact_lf_crlf_match(
        exp_bytes,
        int(ocr_result.get("ocr_bytes_lf") or 0),
        int(ocr_result.get("ocr_bytes_crlf") or 0),
    )
    sbx_bytes_ok, chosen_sbx_bytes, _ = _exact_lf_crlf_match(exp_bytes, sbx_bytes_lf, sbx_bytes_crlf)
    bytes_both_ok = bool(bytes_ok and sbx_bytes_ok)
    attribute_checks["size"] = {
        "expected": exp_bytes,
        "actual": chosen_bytes,
        "sandbox_actual": chosen_sbx_bytes,
        "delta": bytes_delta,
        "matched": bytes_both_ok,
    }
    if not bytes_both_ok:
        mismatch_reasons.append(f"bytes mismatch (map={exp_bytes}B vs ocr={chosen_bytes}B, sbx={chosen_sbx_bytes}B)")

    # 9. Chars (only enforced if declared > 0)
    if exp_chars > 0:
        chars_ok, chosen_chars, chars_delta = _exact_lf_crlf_match(
            exp_chars,
            int(ocr_result.get("ocr_chars_lf") or 0),
            int(ocr_result.get("ocr_chars_crlf") or 0),
        )
        attribute_checks["chars"] = {
            "expected": exp_chars,
            "actual": chosen_chars,
            "sandbox_actual": sbx_chars,
            "delta": chars_delta,
            "matched": chars_ok,
        }
        if not chars_ok:
            mismatch_reasons.append(f"chars mismatch (map={exp_chars} vs ocr={chosen_chars})")
    else:
        chosen_chars = int(ocr_result.get("ocr_chars_lf") or 0)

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
    ) -> Optional[Dict[str, Any]]:
        """Updates SQLite `projects.codescan_index` + live telemetry for instant sidebar chip rendering."""
        if not project_id:
            return None
        proj = db.get_project(project_id)
        if not proj:
            return None
        existing = list(proj.get("codescan_index") or [])
        target_fnum = int(map_file.get("file_number") or 0)
        target_norm = str(map_file.get("normalized_path") or map_file.get("full_path") or "").strip().replace("\\", "/").lower()
        now_iso = datetime.now().isoformat()

        swarm_stats = {
            "status": cmp_res["swarm_status"],
            "compared": cmp_res["attributes_compared"],
            "matched": cmp_res["attributes_matched"],
            "mismatched": cmp_res["attributes_mismatched"],
            "accuracy_pct": cmp_res["accuracy_pct"],
            "map_accurate": cmp_res["map_accurate"],
            "sandbox_exists": bool(sbx_res.get("sandbox_exists")),
            "sandbox_path": str(sbx_res.get("sandbox_rel_path") or sbx_res.get("sandbox_path") or ""),
            "sandbox_lines": int(sbx_res.get("sandbox_lines") or 0),
            "sandbox_bytes": int(sbx_res.get("sandbox_bytes") or 0),
            "sandbox_chars": int(sbx_res.get("sandbox_chars") or 0),
            "sandbox_matched": bool(cmp_res.get("sandbox_matched")),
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
            "scanned": True,
            "markers_paired": bool(ocr_res.get("markers_paired")),
            "start_marker_detected": bool(ocr_res.get("has_start_marker")),
            "actual_start_line": int(ocr_res.get("ocr_start_line") or 0),
            "actual_end_line": int(ocr_res.get("ocr_end_line") or 0),
            "actual_lines": int(ocr_res.get("ocr_lines") or 0),
            "actual_size": int(cmp_res.get("chosen_bytes") or 0),
            "actual_chars": int(cmp_res.get("chosen_chars") or 0),
            "verification_status": cmp_res["verification_status"],
            "attribute_checks": cmp_res["attribute_checks"],
            "mismatch_reasons": cmp_res["mismatch_reasons"],
            "source_frame_ids": list(ocr_res.get("covering_frame_ids") or []),
            "swarm_status": cmp_res["swarm_status"],
            "swarm_stats": swarm_stats,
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
            async with sem:
                # Agent 1: OCR Agent
                ocr_res = await asyncio.to_thread(
                    _run_file_ocr_agent_sync,
                    project_id,
                    map_file,
                    session_id=sid,
                    run_rapidocr_on_missing=run_rapidocr_on_missing,
                )
                # Agent 2: Sandbox Recreation Agent
                sbx_res = await asyncio.to_thread(
                    _run_sandbox_recreation_agent_sync,
                    project_id,
                    map_file,
                    ocr_res,
                    session_id=sid,
                )
                # Agent 3: Attribute Comparison & `_map.md` Accuracy Agent
                cmp_res = await asyncio.to_thread(
                    _run_attribute_comparison_agent_sync,
                    map_file,
                    ocr_res,
                    sbx_res,
                )

            dur_ms = max(1, int((time.perf_counter() - t0) * 1000))

            # Persist per-file comparison stats into dynamic session DB (`map_files` + `file_verification_runs`)
            if bundle_id and file_number > 0:
                await asyncio.to_thread(
                    session_db_manager.update_map_file_verification,
                    bundle_id,
                    part_index,
                    file_number,
                    {
                        "project_id": project_id,
                        "swarm_status": cmp_res["swarm_status"],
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
                        "map_accurate": cmp_res["map_accurate"],
                        "attributes_compared": cmp_res["attributes_compared"],
                        "attributes_matched": cmp_res["attributes_matched"],
                        "attributes_mismatched": cmp_res["attributes_mismatched"],
                        "accuracy_pct": cmp_res["accuracy_pct"],
                        "attribute_comparison": cmp_res["attribute_checks"],
                        "source_frame_ids": ocr_res["covering_frame_ids"],
                        "mismatch_reasons": cmp_res["mismatch_reasons"],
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
                    "status": cmp_res["swarm_status"],
                    "ocr_agent": {k: v for k, v in ocr_res.items() if k != "code_body"},
                    "sandbox_agent": sbx_res,
                    "attribute_compare": cmp_res,
                    "map_accuracy": {
                        "map_accurate": cmp_res["map_accurate"],
                        "accuracy_pct": cmp_res["accuracy_pct"],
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
                "verification_status": cmp_res["verification_status"],
                "swarm_status": cmp_res["swarm_status"],
                "map_accurate": cmp_res["map_accurate"],
                "sandbox_matched": cmp_res["sandbox_matched"],
                "attributes_compared": cmp_res["attributes_compared"],
                "attributes_matched": cmp_res["attributes_matched"],
                "attributes_mismatched": cmp_res["attributes_mismatched"],
                "accuracy_pct": cmp_res["accuracy_pct"],
                "attribute_checks": cmp_res["attribute_checks"],
                "mismatch_reasons": cmp_res["mismatch_reasons"],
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
    ) -> Dict[str, Any]:
        """Runs the bounded background swarm across all (or selected) `_map.md` files of a part."""
        sid = sanitize_session_id(session_id or get_current_session_id())
        bid, pno, map_files = ensure_project_map_files_seeded(project_id, session_id=sid)
        if file_numbers is not None:
            allowed = {int(n) for n in file_numbers}
            targets = [mf for mf in map_files if int(mf.get("file_number") or 0) in allowed]
        else:
            targets = list(map_files)

        tasks = [
            self.enqueue_file(
                project_id,
                mf,
                session_id=sid,
                run_rapidocr_on_missing=run_rapidocr_on_missing,
                broadcast=broadcast,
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
