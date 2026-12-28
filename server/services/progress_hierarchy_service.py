"""
Hierarchical Progress & Session Project Summary Service
(`server/services/progress_hierarchy_service.py`).

Computes phase-by-phase reproduction progress across the full 3-level hierarchy:
  1. Overall Project / Bundle Reproduction
  2. Overall Project Parts Reproduction (rollup + per-part)
  3. Overall Files of Part Reproduction (rollup + per-file)

Broken down by workflow phase:
  - `image_capture` (Image Capture)
  - `ocr_inspect`   (OCR Inspect)
  - `sandbox_ide`   (Sandbox IDE)

Also powers the Session Manager pull-down with per-session project names and
accurate completion percentages.
"""

from __future__ import annotations

import copy
import json
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import db
from services.session_db_manager import session_db_manager
from services.session_manager import DEFAULT_SESSION_ID, get_current_session_id, sanitize_session_id

_SESSION_SUMMARY_CACHE_LOCK = threading.Lock()
_SESSION_SUMMARY_CACHE: Dict[Tuple[Any, ...], Tuple[float, Dict[str, Any]]] = {}
_SESSION_SUMMARY_CACHE_TTL_S = 2.5


def _db_file_sig(path_obj: Path) -> Tuple[int, int, int, int]:
    try:
        st = path_obj.stat() if path_obj.exists() else None
        wal = Path(str(path_obj) + "-wal")
        wst = wal.stat() if wal.exists() else None
        return (
            int(st.st_mtime_ns) if st else 0,
            int(st.st_size) if st else 0,
            int(wst.st_mtime_ns) if wst else 0,
            int(wst.st_size) if wst else 0,
        )
    except Exception:
        return (0, 0, 0, 0)


def _clamp_pct(val: float) -> float:
    return round(max(0.0, min(100.0, float(val))), 1)


def _pct(done: float, total: float) -> float:
    if total <= 0:
        return 0.0
    return _clamp_pct(100.0 * float(done) / float(total))


def _phase_status(pct: float, total: int = 0) -> str:
    if total <= 0 and pct <= 0.0:
        return "pending"
    if pct >= 99.5:
        return "completed"
    if pct > 0.0:
        return "in_progress"
    return "pending"


def _safe_json(raw: Any, default: Any) -> Any:
    if raw is None or raw == "":
        return default
    if isinstance(raw, (dict, list)):
        return raw
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, type(default)) else default
    except Exception:
        return default


def _collect_sqlite_metrics_for_projects(project_ids: List[str]) -> Dict[str, Dict[str, Any]]:
    """Batch-collects frame bounds, OCR document line counts, and VFS file maps from SQLite."""
    out: Dict[str, Dict[str, Any]] = {
        pid: {
            "frame_count": 0,
            "max_frame_bottom_line": 0,
            "frame_ranges": [],
            "ocr_line_count": 0,
            "ocr_verified_line_count": 0,
            "ocr_line_numbers": set(),
            "vfs_files": {},
        }
        for pid in project_ids
    }
    if not project_ids:
        return out

    placeholders = ",".join("?" for _ in project_ids)
    try:
        with db.get_connection() as conn:
            c = conn.cursor()
            # 1. Frames
            try:
                for r in c.execute(
                    f"SELECT project_id, top_line, bottom_line FROM frames WHERE project_id IN ({placeholders});",
                    tuple(project_ids),
                ).fetchall():
                    pid = str(r["project_id"])
                    rec = out.get(pid)
                    if rec is None:
                        continue
                    rec["frame_count"] += 1
                    top_ln = int(r["top_line"] or 0)
                    bot_ln = int(r["bottom_line"] or 0)
                    if bot_ln > rec["max_frame_bottom_line"]:
                        rec["max_frame_bottom_line"] = bot_ln
                    if top_ln > 0 or bot_ln > 0:
                        rec["frame_ranges"].append((min(top_ln or bot_ln, bot_ln or top_ln), max(top_ln, bot_ln)))
            except sqlite3.OperationalError:
                pass

            # 2. OCR Document lines
            try:
                for r in c.execute(
                    f"SELECT project_id, line_number, is_verified FROM document_lines WHERE project_id IN ({placeholders});",
                    tuple(project_ids),
                ).fetchall():
                    pid = str(r["project_id"])
                    rec = out.get(pid)
                    if rec is None:
                        continue
                    ln = int(r["line_number"] or 0)
                    rec["ocr_line_count"] += 1
                    if int(r["is_verified"] or 0) == 1:
                        rec["ocr_verified_line_count"] += 1
                    if ln > 0:
                        rec["ocr_line_numbers"].add(ln)
            except sqlite3.OperationalError:
                pass

            # 3. Sandbox VFS files
            try:
                for r in c.execute(
                    f"SELECT project_id, path, normalized_path, actual_lines, expected_lines, tag_status, LENGTH(content) AS content_len "
                    f"FROM vfs_files WHERE project_id IN ({placeholders});",
                    tuple(project_ids),
                ).fetchall():
                    pid = str(r["project_id"])
                    rec = out.get(pid)
                    if rec is None:
                        continue
                    norm_p = str(r["normalized_path"] or r["path"] or "").strip().replace("\\", "/").lstrip("/").lower()
                    raw_p = str(r["path"] or "").strip().replace("\\", "/").lstrip("/").lower()
                    info = {
                        "actual_lines": int(r["actual_lines"] or 0),
                        "expected_lines": int(r["expected_lines"] or 0),
                        "tag_status": str(r["tag_status"] or ""),
                        "content_len": int(r["content_len"] or 0),
                    }
                    if norm_p:
                        rec["vfs_files"][norm_p] = info
                    if raw_p:
                        rec["vfs_files"][raw_p] = info
            except sqlite3.OperationalError:
                pass
    except Exception:
        pass
    return out


def _range_covered_lines(ranges: List[Tuple[int, int]], start_ln: int, end_ln: int) -> int:
    if start_ln <= 0 or end_ln < start_ln or not ranges:
        return 0
    clipped: List[Tuple[int, int]] = []
    for lo, hi in ranges:
        if hi < start_ln or lo > end_ln:
            continue
        clipped.append((max(start_ln, lo), min(end_ln, hi)))
    if not clipped:
        return 0
    clipped.sort()
    merged_lo, merged_hi = clipped[0]
    total = 0
    for lo, hi in clipped[1:]:
        if lo <= merged_hi + 1:
            merged_hi = max(merged_hi, hi)
        else:
            total += (merged_hi - merged_lo + 1)
            merged_lo, merged_hi = lo, hi
    total += (merged_hi - merged_lo + 1)
    return total


def _compute_file_phase_progress(
    f_entry: Dict[str, Any],
    *,
    frame_ranges: List[Tuple[int, int]],
    max_frame_bottom: int,
    ocr_line_numbers: set[int],
    vfs_files: Dict[str, Dict[str, Any]],
) -> Dict[str, Any]:
    fnum = int(f_entry.get("file_number") or 0)
    full_path = str(f_entry.get("full_path") or f_entry.get("path") or "").strip()
    norm_path = str(f_entry.get("normalized_path") or full_path).strip().replace("\\", "/").lstrip("/")
    name = str(f_entry.get("name") or (norm_path.split("/")[-1] if norm_path else f"file_{fnum}")).strip()
    dir_path = str(f_entry.get("dir_path") or ("/".join(norm_path.split("/")[:-1]) if "/" in norm_path else "")).strip()

    start_ln = int(f_entry.get("start_line") or f_entry.get("startLine") or 0)
    end_ln = int(f_entry.get("end_line") or f_entry.get("endLine") or 0)
    exp_lines = int(f_entry.get("expected_lines") or f_entry.get("lines") or 0)
    exp_bytes = int(f_entry.get("expected_bytes") or f_entry.get("size") or f_entry.get("bytes") or 0)
    exp_chars = int(f_entry.get("expected_chars") or f_entry.get("chars") or exp_bytes)
    span_lines = max(1, end_ln - start_ln + 1) if (start_ln > 0 and end_ln >= start_ln) else max(1, exp_lines)

    swarm_stats = f_entry.get("swarm_stats") if isinstance(f_entry.get("swarm_stats"), dict) else {}
    swarm_status = str(f_entry.get("swarm_status") or f_entry.get("verification_status") or "pending").lower()
    is_skipped = bool(f_entry.get("skipped")) or swarm_status == "skipped"
    skip_reason = str(f_entry.get("skip_reason") or "").strip()
    mismatch_reasons = f_entry.get("mismatch_reasons") if isinstance(f_entry.get("mismatch_reasons"), list) else []
    ext_low = ("." + name.rsplit(".", 1)[-1].lower()) if "." in name else name.lower()
    tuning_profile = str(f_entry.get("tuning_profile") or swarm_stats.get("tuning_profile") or "")
    if not tuning_profile:
        try:
            from services.file_type_ocr_tuner import get_ocr_tuning_for_file
            tuning_profile = get_ocr_tuning_for_file(full_path or name, file_type=ext_low).profile_id
        except Exception:
            tuning_profile = ""

    # 1. Image Capture phase for this file
    cov_lines = 0
    if start_ln > 0 and end_ln >= start_ln:
        cov_lines = _range_covered_lines(frame_ranges, start_ln, end_ln)
        if cov_lines == 0 and max_frame_bottom >= end_ln and frame_ranges:
            cov_lines = span_lines
        cap_pct = _pct(cov_lines, span_lines)
    else:
        cap_pct = 100.0 if (frame_ranges or int(f_entry.get("ocr_lines") or 0) > 0) else 0.0
        cov_lines = span_lines if cap_pct >= 99.5 else 0

    # 2. OCR Inspect phase for this file
    ocr_lines_val = int(f_entry.get("ocr_lines") or 0)
    ocr_bytes_val = int(f_entry.get("ocr_bytes") or 0)
    ocr_chars_val = int(f_entry.get("ocr_chars") or 0)
    markers_paired = bool(f_entry.get("markers_paired"))
    if ocr_lines_val <= 0 and start_ln > 0 and end_ln >= start_ln and ocr_line_numbers:
        ocr_in_span = sum(1 for ln in range(start_ln, end_ln + 1) if ln in ocr_line_numbers)
        ocr_pct = _pct(ocr_in_span, span_lines)
        ocr_done_units = ocr_in_span
        ocr_total_units = span_lines
    elif exp_lines > 0:
        if markers_paired and ocr_lines_val >= exp_lines:
            ocr_pct = 100.0
        elif ocr_lines_val > 0:
            ocr_pct = _pct(min(ocr_lines_val, exp_lines), exp_lines)
        elif swarm_status in ("verified", "matched"):
            ocr_pct = 100.0
        else:
            ocr_pct = 0.0
        ocr_done_units = min(ocr_lines_val, exp_lines) if ocr_lines_val > 0 else (exp_lines if ocr_pct >= 99.5 else 0)
        ocr_total_units = exp_lines
    else:
        ocr_pct = 100.0 if (markers_paired or swarm_status in ("verified", "matched")) else 0.0
        ocr_done_units = 1 if ocr_pct >= 99.5 else 0
        ocr_total_units = 1

    # 3. Sandbox IDE phase for this file
    vfs_hit = vfs_files.get(norm_path.lower()) or vfs_files.get(full_path.lower())
    sbx_exists = bool(
        int(f_entry.get("sandbox_exists") or 0) == 1
        or swarm_stats.get("sandbox_exists")
        or (vfs_hit is not None)
    )
    sbx_matched = bool(
        int(f_entry.get("map_accurate") or 0) == 1
        or swarm_stats.get("sandbox_matched")
        or swarm_stats.get("map_accurate")
        or (vfs_hit and str(vfs_hit.get("tag_status") or "").lower() == "verified")
    )
    sbx_lines_val = int(f_entry.get("sandbox_lines") or (vfs_hit.get("actual_lines") if vfs_hit else 0) or 0)
    sbx_bytes_val = int(f_entry.get("sandbox_bytes") or (vfs_hit.get("content_len") if vfs_hit else 0) or 0)
    acc_pct = float(f_entry.get("accuracy_pct") or swarm_stats.get("accuracy_pct") or (100.0 if sbx_matched else 0.0))
    syntax_valid_raw = f_entry.get("syntax_valid")
    if syntax_valid_raw is None and isinstance(swarm_stats, dict):
        syntax_valid_raw = swarm_stats.get("syntax_valid")
    if sbx_exists and sbx_matched:
        sbx_pct = 100.0
    elif sbx_exists:
        sbx_pct = _clamp_pct(acc_pct if acc_pct > 0 else 75.0)
    else:
        sbx_pct = 0.0

    overall_pct = _clamp_pct((cap_pct + ocr_pct + sbx_pct) / 3.0)
    return {
        "file_number": fnum,
        "name": name,
        "dir_path": dir_path,
        "path": full_path or norm_path,
        "normalized_path": norm_path,
        "extension": ext_low,
        "tuning_profile": tuning_profile,
        "start_line": start_ln,
        "end_line": end_ln,
        "expected_lines": exp_lines,
        "expected_bytes": exp_bytes,
        "expected_chars": exp_chars,
        "ocr_lines": ocr_lines_val or ocr_done_units,
        "ocr_bytes": ocr_bytes_val,
        "ocr_chars": ocr_chars_val,
        "sandbox_lines": sbx_lines_val,
        "sandbox_bytes": sbx_bytes_val,
        "markers_paired": markers_paired,
        "syntax_valid": syntax_valid_raw,
        "accuracy_pct": round(acc_pct, 1),
        "skipped": is_skipped,
        "skip_reason": skip_reason,
        "mismatch_reasons": [str(m) for m in mismatch_reasons[:6]],
        "swarm_status": "skipped" if is_skipped else swarm_status,
        "overall_pct": overall_pct,
        "phases": {
            "image_capture": {
                "pct": cap_pct,
                "completed": cov_lines,
                "total": span_lines,
                "status": _phase_status(cap_pct, span_lines),
            },
            "ocr_inspect": {
                "pct": ocr_pct,
                "completed": ocr_done_units,
                "total": ocr_total_units,
                "markers_paired": markers_paired,
                "status": _phase_status(ocr_pct, ocr_total_units),
            },
            "sandbox_ide": {
                "pct": sbx_pct,
                "completed": 1 if sbx_matched else 0,
                "total": 1,
                "recreated": sbx_exists,
                "matched": sbx_matched,
                "accuracy_pct": round(acc_pct, 1),
                "status": _phase_status(sbx_pct, 1),
            },
        },
    }


def _compute_part_progress(
    proj: Dict[str, Any],
    *,
    sql_metrics: Dict[str, Any],
    session_id: str,
    include_files: bool = True,
) -> Dict[str, Any]:
    pid = str(proj.get("id") or "")
    bid = str(proj.get("bundle_id") or "")
    pno = int(proj.get("part_number") or 0)
    tot_parts = int(proj.get("total_parts") or 1)
    name = str(proj.get("name") or pid)
    file_name = str(proj.get("part_file_name") or name)

    target_lines = int(
        proj.get("target_total_lines")
        or proj.get("declared_part_lines")
        or proj.get("declared_lines")
        or 0
    )
    frame_count = int(sql_metrics["frame_count"]) if "frame_count" in sql_metrics else int(proj.get("frame_count") or 0)
    max_bot = int(sql_metrics.get("max_frame_bottom_line") or 0)
    frame_ranges: List[Tuple[int, int]] = sql_metrics.get("frame_ranges") or []
    ocr_line_count = int(sql_metrics["ocr_line_count"]) if "ocr_line_count" in sql_metrics else int(proj.get("line_count") or 0)
    ocr_line_numbers: set[int] = sql_metrics.get("ocr_line_numbers") or set()
    vfs_files: Dict[str, Dict[str, Any]] = sql_metrics.get("vfs_files") or {}

    # Gather file inventory: prefer session DB `map_files`, fall back to `projects.codescan_index`
    raw_files: List[Dict[str, Any]] = []
    if session_db_manager._session_db_exists(session_id):
        try:
            raw_files = session_db_manager.get_map_files_for_part(
                project_id=pid,
                bundle_id=bid,
                part_index=pno,
                session_id=session_id,
            )
        except Exception:
            raw_files = []

    if not raw_files:
        cs_list = proj.get("codescan_index")
        if isinstance(cs_list, str):
            cs_list = _safe_json(cs_list, [])
        if isinstance(cs_list, list):
            for idx, entry in enumerate(cs_list, start=1):
                if not isinstance(entry, dict):
                    continue
                raw_files.append({
                    "file_number": int(entry.get("file_number") or entry.get("#") or idx),
                    "name": entry.get("name") or entry.get("short_name") or "",
                    "dir_path": entry.get("dir_path") or "",
                    "full_path": entry.get("path") or "",
                    "normalized_path": entry.get("normalized_path") or entry.get("path") or "",
                    "start_line": int(entry.get("start_line") or entry.get("startLine") or 0),
                    "end_line": int(entry.get("end_line") or entry.get("endLine") or 0),
                    "expected_lines": int(entry.get("lines") or 0),
                    "expected_bytes": int(entry.get("size") or entry.get("bytes") or 0),
                    "swarm_status": entry.get("swarm_status") or entry.get("verification_status") or "pending",
                    "swarm_stats": entry.get("swarm_stats") or {},
                    "ocr_lines": int((entry.get("attribute_checks") or {}).get("lines", {}).get("actual") or 0)
                    if isinstance(entry.get("attribute_checks"), dict)
                    else 0,
                    "markers_paired": bool((entry.get("attribute_checks") or {}).get("markers", {}).get("matched"))
                    if isinstance(entry.get("attribute_checks"), dict)
                    else False,
                    "sandbox_exists": 1 if (entry.get("swarm_stats") or {}).get("sandbox_exists") else 0,
                    "map_accurate": 1 if (entry.get("swarm_stats") or {}).get("map_accurate") else 0,
                    "accuracy_pct": float((entry.get("swarm_stats") or {}).get("accuracy_pct") or 0.0),
                })

    files_progress: List[Dict[str, Any]] = []
    for rf in raw_files:
        files_progress.append(
            _compute_file_phase_progress(
                rf,
                frame_ranges=frame_ranges,
                max_frame_bottom=max_bot,
                ocr_line_numbers=ocr_line_numbers,
                vfs_files=vfs_files,
            )
        )

    # Reconcile `target_lines` against `_map.md` authoritative `max(end_line)` so neither a stale
    # inflated target (e.g. 10,718 vs true EOF 4,048) nor an under-estimated code-only count
    # (e.g. Part 7 901 vs endLine 907) distorts Image Capture / OCR percentages!
    max_file_end = max((int(rf.get("end_line") or 0) for rf in raw_files), default=0)
    if max_file_end > 0:
        if target_lines <= 0 or target_lines > max_file_end + 15 or target_lines < max_file_end + 1:
            target_lines = max_file_end + 1

    # Part-level Image Capture %
    if target_lines > 0:
        cap_lines_done = _range_covered_lines(frame_ranges, 1, target_lines)
        if cap_lines_done == 0 and max_bot > 0:
            cap_lines_done = min(max_bot, target_lines)
        part_cap_pct = _pct(cap_lines_done, target_lines)
        part_cap_total = target_lines
    elif str(proj.get("status") or "").lower() == "completed" and frame_count > 0:
        part_cap_pct = 100.0
        cap_lines_done = max_bot or frame_count
        part_cap_total = cap_lines_done
    elif frame_count > 0:
        cap_lines_done = max_bot or frame_count
        part_cap_total = max(cap_lines_done, 1)
        part_cap_pct = 100.0 if files_progress and all(f["phases"]["image_capture"]["pct"] >= 99.5 for f in files_progress) else (
            _clamp_pct(sum(f["phases"]["image_capture"]["pct"] for f in files_progress) / len(files_progress))
            if files_progress
            else 50.0
        )
    else:
        cap_lines_done = 0
        part_cap_total = target_lines
        part_cap_pct = 0.0

    # Part-level OCR Inspect %
    if target_lines > 0:
        ocr_done = min(ocr_line_count, target_lines)
        part_ocr_pct = _pct(ocr_done, target_lines)
        part_ocr_total = target_lines
    elif files_progress:
        part_ocr_pct = _clamp_pct(sum(f["phases"]["ocr_inspect"]["pct"] for f in files_progress) / len(files_progress))
        ocr_done = sum(1 for f in files_progress if f["phases"]["ocr_inspect"]["pct"] >= 99.5)
        part_ocr_total = len(files_progress)
    elif ocr_line_count > 0:
        part_ocr_pct = 100.0 if str(proj.get("status") or "").lower() == "completed" else 50.0
        ocr_done = ocr_line_count
        part_ocr_total = ocr_line_count
    else:
        ocr_done = 0
        part_ocr_total = target_lines
        part_ocr_pct = 0.0

    # Part-level Sandbox IDE %
    declared_files_total = max(len(files_progress), int(proj.get("declared_files_in_part") or proj.get("files_in_part") or 0))
    if files_progress:
        part_sbx_pct = _clamp_pct(sum(f["phases"]["sandbox_ide"]["pct"] for f in files_progress) / len(files_progress))
        sbx_recreated = sum(1 for f in files_progress if f["phases"]["sandbox_ide"]["recreated"])
        sbx_matched = sum(1 for f in files_progress if f["phases"]["sandbox_ide"]["matched"])
        sbx_total = len(files_progress)
    elif declared_files_total > 0:
        sbx_recreated = len(vfs_files) // 2 if vfs_files else 0
        # Count distinct normalized paths in vfs_files
        sbx_recreated = len({k for k in vfs_files.keys()})
        sbx_recreated = min(sbx_recreated, declared_files_total)
        sbx_matched = sum(1 for v in vfs_files.values() if str(v.get("tag_status") or "").lower() == "verified")
        sbx_matched = min(sbx_matched, declared_files_total)
        sbx_total = declared_files_total
        part_sbx_pct = _pct(sbx_recreated, sbx_total)
    elif vfs_files:
        sbx_recreated = len(vfs_files)
        sbx_matched = sum(1 for v in vfs_files.values() if str(v.get("tag_status") or "").lower() == "verified")
        sbx_total = sbx_recreated
        part_sbx_pct = 100.0 if sbx_matched >= sbx_total else 75.0
    else:
        sbx_recreated = 0
        sbx_matched = 0
        sbx_total = declared_files_total
        part_sbx_pct = 0.0

    files_total = len(files_progress)
    files_cap_done = sum(1 for f in files_progress if f["phases"]["image_capture"]["pct"] >= 99.5)
    files_ocr_done = sum(1 for f in files_progress if f["phases"]["ocr_inspect"]["pct"] >= 99.5)
    files_sbx_done = sum(1 for f in files_progress if f["phases"]["sandbox_ide"]["pct"] >= 99.5)
    files_skipped = sum(1 for f in files_progress if f.get("skipped"))
    files_matched = sum(
        1 for f in files_progress
        if not f.get("skipped") and (f["phases"]["sandbox_ide"]["matched"] or f.get("swarm_status") in ("verified", "matched"))
    )
    files_mismatch = sum(
        1 for f in files_progress
        if not f.get("skipped") and (f.get("swarm_status") == "mismatch" or bool(f.get("mismatch_reasons")))
    )
    dirs_count = len({str(f.get("dir_path") or "") for f in files_progress})
    part_declared_bytes = int(
        proj.get("declared_part_bytes")
        or sum(int(f.get("expected_bytes") or 0) for f in files_progress)
    )
    part_declared_chars = int(
        proj.get("declared_part_chars")
        or sum(int(f.get("expected_chars") or f.get("expected_bytes") or 0) for f in files_progress)
    )

    overall_pct = _clamp_pct((part_cap_pct + part_ocr_pct + part_sbx_pct) / 3.0)

    out: Dict[str, Any] = {
        "project_id": pid,
        "bundle_id": bid,
        "bundle_name": str(proj.get("bundle_name") or ""),
        "part_number": pno or 1,
        "total_parts": tot_parts,
        "name": name,
        "file_name": file_name,
        "status": str(proj.get("status") or "active"),
        "is_active": bool(int(proj.get("is_active") or 0) == 1),
        "target_total_lines": target_lines,
        "verified_lines_count": ocr_line_count,
        "declared_bytes": part_declared_bytes,
        "declared_chars": part_declared_chars,
        "frame_count": frame_count,
        "matched_files_count": files_matched,
        "mismatch_files_count": files_mismatch,
        "skipped_files_count": files_skipped,
        "directories_count": dirs_count,
        "overall_pct": overall_pct,
        "phases": {
            "image_capture": {
                "pct": part_cap_pct,
                "completed": cap_lines_done,
                "total": part_cap_total,
                "frames_count": frame_count,
                "status": _phase_status(part_cap_pct, part_cap_total),
            },
            "ocr_inspect": {
                "pct": part_ocr_pct,
                "completed": ocr_done,
                "total": part_ocr_total,
                "status": _phase_status(part_ocr_pct, part_ocr_total),
            },
            "sandbox_ide": {
                "pct": part_sbx_pct,
                "completed": sbx_matched,
                "recreated": sbx_recreated,
                "total": sbx_total,
                "status": _phase_status(part_sbx_pct, sbx_total),
            },
        },
        "files_reproduction": {
            "total_files": files_total,
            "overall_pct": _clamp_pct(sum(f["overall_pct"] for f in files_progress) / files_total) if files_total else overall_pct,
            "phases": {
                "image_capture": {
                    "pct": _pct(files_cap_done, files_total) if files_total else part_cap_pct,
                    "completed": files_cap_done,
                    "total": files_total,
                    "status": _phase_status(_pct(files_cap_done, files_total) if files_total else part_cap_pct, files_total),
                },
                "ocr_inspect": {
                    "pct": _pct(files_ocr_done, files_total) if files_total else part_ocr_pct,
                    "completed": files_ocr_done,
                    "total": files_total,
                    "status": _phase_status(_pct(files_ocr_done, files_total) if files_total else part_ocr_pct, files_total),
                },
                "sandbox_ide": {
                    "pct": _pct(files_sbx_done, files_total) if files_total else part_sbx_pct,
                    "completed": files_sbx_done,
                    "total": files_total,
                    "status": _phase_status(_pct(files_sbx_done, files_total) if files_total else part_sbx_pct, files_total),
                },
            },
        },
    }
    if include_files:
        out["files"] = files_progress
    return out


def build_dynamic_session_description(
    *,
    unique_bundles: List[Dict[str, Any]],
    overall_pct: float = 0.0,
    capture_pct: float = 0.0,
    ocr_pct: float = 0.0,
    sandbox_pct: float = 0.0,
    total_parts: int = 0,
    total_files: int = 0,
    running_group_codes: Optional[List[str]] = None,
    is_running: bool = False,
    is_halted: bool = False,
    is_stalled: bool = False,
    halted_node_label: str = "",
    active_project_name: str = "",
) -> Dict[str, str]:
    """
    Dynamically generates both a rich human-readable session `description` and a compact
    `short_description` describing the unique projects/bundles in the session and their
    live capture / OCR / sandbox reproduction progress.
    Used across BOTH the Rehydrate Web UI and the Android Rehydrate App.
    """
    groups = [str(g).strip() for g in (running_group_codes or []) if str(g).strip()]
    ov_i = int(round(max(0.0, min(100.0, float(overall_pct or 0.0)))))
    cap_i = int(round(max(0.0, min(100.0, float(capture_pct or 0.0)))))
    ocr_i = int(round(max(0.0, min(100.0, float(ocr_pct or 0.0)))))
    sbx_i = int(round(max(0.0, min(100.0, float(sandbox_pct or 0.0)))))

    state_prefix = ""
    if is_halted:
        node_s = f" on {halted_node_label}" if halted_node_label else ""
        state_prefix = f"HALTED{node_s}"
    elif is_stalled:
        state_prefix = "STALLED"
    elif groups:
        state_prefix = f"Running {'/'.join(groups)}"
    elif is_running:
        state_prefix = "Running"

    n_bundles = len(unique_bundles)
    if n_bundles == 0:
        if active_project_name and active_project_name != "No Project":
            desc = f"{state_prefix + ' · ' if state_prefix else ''}{active_project_name} · Initializing metadata"
            short = f"{active_project_name} · Init"
        elif state_prefix:
            desc = f"{state_prefix} · Discovering projects & _map.md"
            short = f"{state_prefix} · Scanning"
        else:
            desc = "Standby · No projects in session yet — ready for capture"
            short = "Standby · 0 projects"
        return {"description": desc, "short_description": short}

    if n_bundles == 1:
        b = unique_bundles[0]
        bname = str(b.get("name") or b.get("bundle_name") or "Project").strip()
        b_parts = max(int(b.get("parts_count") or 0), int(b.get("total_parts") or 0), total_parts, 1)
        b_done_parts = int(b.get("completed_parts") or 0)
        b_files = max(int(b.get("files_count") or 0), total_files)
        pt_tag = f"{b_done_parts}/{b_parts} pts" if b_parts > 1 else "1 pt"
        fl_tag = f" · {b_files}f" if b_files > 0 else ""
        phase_str = f"Cap {cap_i}% · OCR {ocr_i}% · SBX {sbx_i}%"
        head = f"{state_prefix} · " if state_prefix else ""
        desc = f"{head}{bname} ({pt_tag}{fl_tag}) — {ov_i}% overall ({phase_str})"
        short = f"{bname} · {ov_i}% ({' '.join(groups) if groups else f'{b_files}f' if b_files else pt_tag})"
        return {"description": desc, "short_description": short}

    # Multiple unique projects in this session: highlight top 2-3 by active/progress
    shown = []
    for b in unique_bundles[:3]:
        bn = str(b.get("name") or b.get("bundle_name") or "Project").strip()
        bp = int(round(float(b.get("completion_pct") or b.get("overall_pct") or 0.0)))
        shown.append(f"{bn} {bp}%")
    extra = f" +{n_bundles - 3} more" if n_bundles > 3 else ""
    proj_list_str = ", ".join(shown) + extra
    totals_str = f"{total_parts}p/{total_files}f" if total_files > 0 else f"{total_parts}p"
    phase_str = f"Cap {cap_i}% · OCR {ocr_i}% · SBX {sbx_i}%"
    head = f"{state_prefix} · " if state_prefix else ""
    desc = f"{head}{n_bundles} projects ({proj_list_str}) · {ov_i}% overall ({phase_str}) · {totals_str}"
    short = f"{n_bundles} projects · {ov_i}% avg · {totals_str}"
    return {"description": desc, "short_description": short}


def compute_session_projects_summary(
    session_id: Optional[str] = None,
    *,
    active_project_id: Optional[str] = None,
    running_group_codes: Optional[List[str]] = None,
    is_running: bool = False,
    is_halted: bool = False,
    is_stalled: bool = False,
    halted_node_label: str = "",
) -> Dict[str, Any]:
    """
    Computes project names, deduplicated unique bundle summaries, phase rollups,
    completion percentages, and a dynamic session description for BOTH the Web UI
    Session Manager and the Android Rehydrate App.
    Strictly scoped to projects owned by `session_id` (plus `active_project_id` if set).
    """
    sid = sanitize_session_id(session_id or get_current_session_id())
    main_sig = _db_file_sig(Path(db.DB_PATH))
    sess_sig = (
        _db_file_sig(session_db_manager._session_sqlite_path(sid))
        if session_db_manager.resolve_backend() == "sqlite"
        else (0, 0, 0, 0)
    )
    cache_key = (
        sid,
        str(active_project_id or ""),
        tuple(running_group_codes or ()),
        bool(is_running),
        bool(is_halted),
        bool(is_stalled),
        str(halted_node_label or ""),
        str(db.DB_PATH),
        main_sig,
        sess_sig,
    )
    now_m = time.monotonic()
    with _SESSION_SUMMARY_CACHE_LOCK:
        hit = _SESSION_SUMMARY_CACHE.get(cache_key)
        if hit is not None and (now_m - hit[0]) < _SESSION_SUMMARY_CACHE_TTL_S:
            return copy.deepcopy(hit[1])

    owned = db.get_projects_by_session(sid)
    by_id: Dict[str, Dict[str, Any]] = {str(p["id"]): p for p in owned if p.get("id")}

    # Also include projects recorded inside this session's dynamic DB
    if session_db_manager._session_db_exists(sid):
        try:
            for sp in session_db_manager.list_session_projects(sid):
                spid = str(sp.get("project_id") or "")
                if spid and spid not in by_id:
                    full_p = db.get_project(spid)
                    if full_p:
                        by_id[spid] = full_p
        except Exception:
            pass

    if active_project_id and active_project_id not in by_id:
        act_p = db.get_project(active_project_id)
        if act_p:
            by_id[active_project_id] = act_p

    # Hydrate full project dicts (with codescan_index) cleanly
    projs = [db.get_project(pid) or p for pid, p in by_id.items()]
    projs = [p for p in projs if p and p.get("id")]
    pids = [str(p["id"]) for p in projs]
    sql_map = _collect_sqlite_metrics_for_projects(pids)

    items: List[Dict[str, Any]] = []
    by_bundle: Dict[str, List[Dict[str, Any]]] = {}
    total_lines_all = 0
    total_bytes_all = 0
    total_frames_all = 0
    total_files_all = 0

    for p in projs:
        pid = str(p["id"])
        part_prog = _compute_part_progress(
            p,
            sql_metrics=sql_map.get(pid, {}),
            session_id=sid,
            include_files=False,
        )
        is_act = bool(active_project_id == pid) if active_project_id else part_prog["is_active"]
        f_cnt = int(part_prog["files_reproduction"]["total_files"] or 0)
        total_files_all += f_cnt
        total_lines_all += int(part_prog.get("target_total_lines") or 0)
        total_bytes_all += int(part_prog.get("declared_bytes") or 0)
        total_frames_all += int(part_prog.get("frame_count") or 0)

        entry = {
            "project_id": pid,
            "name": part_prog["name"],
            "file_name": part_prog["file_name"],
            "bundle_id": part_prog["bundle_id"],
            "bundle_name": part_prog["bundle_name"],
            "part_number": part_prog["part_number"],
            "total_parts": part_prog["total_parts"],
            "status": part_prog["status"],
            "is_active": is_act,
            "files_count": f_cnt,
            "frame_count": int(part_prog.get("frame_count") or 0),
            "target_total_lines": int(part_prog.get("target_total_lines") or 0),
            "declared_bytes": int(part_prog.get("declared_bytes") or 0),
            "completion_pct": part_prog["overall_pct"],
            "capture_pct": part_prog["phases"]["image_capture"]["pct"],
            "ocr_pct": part_prog["phases"]["ocr_inspect"]["pct"],
            "sandbox_pct": part_prog["phases"]["sandbox_ide"]["pct"],
        }
        items.append(entry)
        bkey = part_prog["bundle_id"].strip() or f"standalone_{pid}"
        by_bundle.setdefault(bkey, []).append(entry)

    items.sort(key=lambda x: (0 if x["is_active"] else 1, x["bundle_name"] or x["name"], x["part_number"]))

    # Roll up unique projects/bundles inside this session
    unique_bundles: List[Dict[str, Any]] = []
    for bkey, bparts in by_bundle.items():
        bparts.sort(key=lambda x: x["part_number"])
        rep = bparts[0]
        bname = rep["bundle_name"] or rep["name"]
        exp_parts = max(len(bparts), max((int(bp["total_parts"] or 1) for bp in bparts), default=1))
        denom = max(1, exp_parts)
        b_cap = _clamp_pct(sum(bp["capture_pct"] for bp in bparts) / denom)
        b_ocr = _clamp_pct(sum(bp["ocr_pct"] for bp in bparts) / denom)
        b_sbx = _clamp_pct(sum(bp["sandbox_pct"] for bp in bparts) / denom)
        b_ov = _clamp_pct((b_cap + b_ocr + b_sbx) / 3.0)
        unique_bundles.append({
            "bundle_id": bkey,
            "name": bname,
            "is_active": any(bp["is_active"] for bp in bparts),
            "parts_count": len(bparts),
            "total_parts": exp_parts,
            "completed_parts": sum(1 for bp in bparts if bp["completion_pct"] >= 99.5),
            "files_count": sum(int(bp["files_count"] or 0) for bp in bparts),
            "frame_count": sum(int(bp["frame_count"] or 0) for bp in bparts),
            "total_lines": sum(int(bp["target_total_lines"] or 0) for bp in bparts),
            "total_bytes": sum(int(bp["declared_bytes"] or 0) for bp in bparts),
            "completion_pct": b_ov,
            "capture_pct": b_cap,
            "ocr_pct": b_ocr,
            "sandbox_pct": b_sbx,
        })
    unique_bundles.sort(key=lambda b: (0 if b["is_active"] else 1, -b["completion_pct"], b["name"].lower()))

    overall_avg = _clamp_pct(sum(x["completion_pct"] for x in items) / len(items)) if items else 0.0
    cap_avg = _clamp_pct(sum(x["capture_pct"] for x in items) / len(items)) if items else 0.0
    ocr_avg = _clamp_pct(sum(x["ocr_pct"] for x in items) / len(items)) if items else 0.0
    sbx_avg = _clamp_pct(sum(x["sandbox_pct"] for x in items) / len(items)) if items else 0.0
    total_parts_declared = sum(int(b["total_parts"] or 1) for b in unique_bundles)

    act_name = next((x["bundle_name"] or x["name"] for x in items if x["is_active"]), "")
    desc_pair = build_dynamic_session_description(
        unique_bundles=unique_bundles,
        overall_pct=overall_avg,
        capture_pct=cap_avg,
        ocr_pct=ocr_avg,
        sandbox_pct=sbx_avg,
        total_parts=total_parts_declared or len(items),
        total_files=total_files_all,
        running_group_codes=running_group_codes,
        is_running=is_running,
        is_halted=is_halted,
        is_stalled=is_stalled,
        halted_node_label=halted_node_label,
        active_project_name=act_name,
    )

    result = {
        "session_id": sid,
        "projects_count": len(items),
        "bundles_count": len(unique_bundles),
        "total_parts": total_parts_declared or len(items),
        "total_files": total_files_all,
        "total_lines": total_lines_all,
        "total_bytes": total_bytes_all,
        "total_frames": total_frames_all,
        "overall_completion_pct": overall_avg,
        "capture_pct": cap_avg,
        "ocr_pct": ocr_avg,
        "sandbox_pct": sbx_avg,
        "description": desc_pair["description"],
        "short_description": desc_pair["short_description"],
        "unique_bundles": unique_bundles,
        "projects": items,
    }
    with _SESSION_SUMMARY_CACHE_LOCK:
        if len(_SESSION_SUMMARY_CACHE) >= 32:
            _SESSION_SUMMARY_CACHE.clear()
        _SESSION_SUMMARY_CACHE[cache_key] = (now_m, copy.deepcopy(result))
    return result


def compute_project_hierarchy_progress(
    *,
    session_id: Optional[str] = None,
    project_id: Optional[str] = None,
    bundle_id: Optional[str] = None,
    scope: str = "all",
) -> Dict[str, Any]:
    """
    Computes the full 3-level hierarchical reproduction progress matrix by phase
    (`image_capture`, `ocr_inspect`, `sandbox_ide`):
      - `overall_reproduction`: global rollup across all matching projects
      - `bundles[]`: per-project/bundle rollup -> `parts_reproduction` -> `parts[]` -> `files_reproduction` -> `files[]`
    """
    sid = sanitize_session_id(session_id or get_current_session_id())

    if project_id:
        p_one = db.get_project(project_id)
        if not p_one:
            projects_list: List[Dict[str, Any]] = []
        elif p_one.get("bundle_id"):
            projects_list = [db.get_project(bp["id"]) or bp for bp in db.get_bundle_projects(str(p_one["bundle_id"]))]
        else:
            projects_list = [p_one]
    elif bundle_id:
        projects_list = [db.get_project(bp["id"]) or bp for bp in db.get_bundle_projects(bundle_id)]
    elif scope == "session":
        projects_list = [db.get_project(p["id"]) or p for p in db.get_projects_by_session(sid)]
    else:
        projects_list = db.get_projects()

    projects_list = [p for p in projects_list if p and p.get("id")]
    pids = [str(p["id"]) for p in projects_list]
    sql_map = _collect_sqlite_metrics_for_projects(pids)

    # Group into bundles (or standalone single-part projects)
    grouped: Dict[str, List[Dict[str, Any]]] = {}
    for p in projects_list:
        key = str(p.get("bundle_id") or "").strip() or f"single::{p['id']}"
        grouped.setdefault(key, []).append(p)

    bundle_entries: List[Dict[str, Any]] = []
    all_parts_flat: List[Dict[str, Any]] = []
    all_files_flat: List[Dict[str, Any]] = []

    for g_key, members in grouped.items():
        members.sort(key=lambda m: (int(m.get("part_number") or 0), str(m.get("name") or "")))
        is_bundle = not g_key.startswith("single::")
        b_id = g_key if is_bundle else str(members[0]["id"])
        b_name = str(members[0].get("bundle_name") or members[0].get("name") or b_id)

        part_nodes: List[Dict[str, Any]] = []
        for m in members:
            mpid = str(m["id"])
            p_node = _compute_part_progress(
                m,
                sql_metrics=sql_map.get(mpid, {}),
                session_id=sid,
                include_files=True,
            )
            part_nodes.append(p_node)
            all_parts_flat.append(p_node)
            all_files_flat.extend(p_node.get("files") or [])

        # Determine declared total parts from bundle_maps or project rows
        expected_parts = max(
            len(part_nodes),
            max((int(m.get("total_parts") or 1) for m in members), default=1),
        )
        b_map_rec = None
        if is_bundle and session_db_manager._session_db_exists(sid):
            try:
                b_map_rec = session_db_manager.get_bundle_map_record(b_id, session_id=sid)
                if b_map_rec:
                    expected_parts = max(expected_parts, int(b_map_rec.get("total_parts") or 0))
            except Exception:
                b_map_rec = None

        # Aggregate phases across parts (accounting for queued/uncreated parts as 0%)
        denom_parts = max(1, expected_parts)
        b_cap_pct = _clamp_pct(sum(pn["phases"]["image_capture"]["pct"] for pn in part_nodes) / denom_parts)
        b_ocr_pct = _clamp_pct(sum(pn["phases"]["ocr_inspect"]["pct"] for pn in part_nodes) / denom_parts)
        b_sbx_pct = _clamp_pct(sum(pn["phases"]["sandbox_ide"]["pct"] for pn in part_nodes) / denom_parts)
        b_overall_pct = _clamp_pct((b_cap_pct + b_ocr_pct + b_sbx_pct) / 3.0)

        parts_cap_done = sum(1 for pn in part_nodes if pn["phases"]["image_capture"]["pct"] >= 99.5)
        parts_ocr_done = sum(1 for pn in part_nodes if pn["phases"]["ocr_inspect"]["pct"] >= 99.5)
        parts_sbx_done = sum(1 for pn in part_nodes if pn["phases"]["sandbox_ide"]["pct"] >= 99.5)
        parts_fully_done = sum(1 for pn in part_nodes if pn["overall_pct"] >= 99.5)

        b_files = [f for pn in part_nodes for f in (pn.get("files") or [])]
        b_files_total = max(
            len(b_files),
            int((b_map_rec or {}).get("total_project_files") or 0),
        )
        b_files_cap_done = sum(1 for f in b_files if f["phases"]["image_capture"]["pct"] >= 99.5)
        b_files_ocr_done = sum(1 for f in b_files if f["phases"]["ocr_inspect"]["pct"] >= 99.5)
        b_files_sbx_done = sum(1 for f in b_files if f["phases"]["sandbox_ide"]["pct"] >= 99.5)

        bundle_entries.append({
            "bundle_id": b_id,
            "name": b_name,
            "is_bundle": is_bundle,
            "is_active": any(pn["is_active"] for pn in part_nodes),
            "overall_pct": b_overall_pct,
            "phases": {
                "image_capture": {
                    "pct": b_cap_pct,
                    "completed": sum(pn["phases"]["image_capture"]["completed"] for pn in part_nodes),
                    "total": sum(pn["phases"]["image_capture"]["total"] for pn in part_nodes),
                    "frames_count": sum(pn["phases"]["image_capture"]["frames_count"] for pn in part_nodes),
                    "status": _phase_status(b_cap_pct, denom_parts),
                },
                "ocr_inspect": {
                    "pct": b_ocr_pct,
                    "completed": sum(pn["phases"]["ocr_inspect"]["completed"] for pn in part_nodes),
                    "total": sum(pn["phases"]["ocr_inspect"]["total"] for pn in part_nodes),
                    "status": _phase_status(b_ocr_pct, denom_parts),
                },
                "sandbox_ide": {
                    "pct": b_sbx_pct,
                    "completed": sum(pn["phases"]["sandbox_ide"]["completed"] for pn in part_nodes),
                    "recreated": sum(pn["phases"]["sandbox_ide"]["recreated"] for pn in part_nodes),
                    "total": max(sum(pn["phases"]["sandbox_ide"]["total"] for pn in part_nodes), b_files_total),
                    "status": _phase_status(b_sbx_pct, denom_parts),
                },
            },
            "parts_reproduction": {
                "completed_parts": parts_fully_done,
                "created_parts": len(part_nodes),
                "total_parts": expected_parts,
                "overall_pct": b_overall_pct,
                "phases": {
                    "image_capture": {
                        "pct": _pct(parts_cap_done, expected_parts),
                        "completed": parts_cap_done,
                        "total": expected_parts,
                        "status": _phase_status(_pct(parts_cap_done, expected_parts), expected_parts),
                    },
                    "ocr_inspect": {
                        "pct": _pct(parts_ocr_done, expected_parts),
                        "completed": parts_ocr_done,
                        "total": expected_parts,
                        "status": _phase_status(_pct(parts_ocr_done, expected_parts), expected_parts),
                    },
                    "sandbox_ide": {
                        "pct": _pct(parts_sbx_done, expected_parts),
                        "completed": parts_sbx_done,
                        "total": expected_parts,
                        "status": _phase_status(_pct(parts_sbx_done, expected_parts), expected_parts),
                    },
                },
            },
            "files_reproduction": {
                "total_files": b_files_total,
                "overall_pct": _clamp_pct(
                    (
                        _pct(b_files_cap_done, b_files_total)
                        + _pct(b_files_ocr_done, b_files_total)
                        + _pct(b_files_sbx_done, b_files_total)
                    ) / 3.0
                ) if b_files_total > 0 else b_overall_pct,
                "phases": {
                    "image_capture": {
                        "pct": _pct(b_files_cap_done, b_files_total) if b_files_total else b_cap_pct,
                        "completed": b_files_cap_done,
                        "total": b_files_total,
                        "status": _phase_status(_pct(b_files_cap_done, b_files_total) if b_files_total else b_cap_pct, b_files_total),
                    },
                    "ocr_inspect": {
                        "pct": _pct(b_files_ocr_done, b_files_total) if b_files_total else b_ocr_pct,
                        "completed": b_files_ocr_done,
                        "total": b_files_total,
                        "status": _phase_status(_pct(b_files_ocr_done, b_files_total) if b_files_total else b_ocr_pct, b_files_total),
                    },
                    "sandbox_ide": {
                        "pct": _pct(b_files_sbx_done, b_files_total) if b_files_total else b_sbx_pct,
                        "completed": b_files_sbx_done,
                        "total": b_files_total,
                        "status": _phase_status(_pct(b_files_sbx_done, b_files_total) if b_files_total else b_sbx_pct, b_files_total),
                    },
                },
            },
            "parts": part_nodes,
        })

    bundle_entries.sort(key=lambda b: (0 if b["is_active"] else 1, b["name"].lower()))

    # Global Overall Reproduction Rollup across all projects/bundles
    n_b = len(bundle_entries)
    g_cap_pct = _clamp_pct(sum(b["phases"]["image_capture"]["pct"] for b in bundle_entries) / n_b) if n_b else 0.0
    g_ocr_pct = _clamp_pct(sum(b["phases"]["ocr_inspect"]["pct"] for b in bundle_entries) / n_b) if n_b else 0.0
    g_sbx_pct = _clamp_pct(sum(b["phases"]["sandbox_ide"]["pct"] for b in bundle_entries) / n_b) if n_b else 0.0
    g_overall_pct = _clamp_pct((g_cap_pct + g_ocr_pct + g_sbx_pct) / 3.0) if n_b else 0.0

    tot_parts_all = sum(b["parts_reproduction"]["total_parts"] for b in bundle_entries)
    tot_files_all = sum(b["files_reproduction"]["total_files"] for b in bundle_entries)

    desc_pair = build_dynamic_session_description(
        unique_bundles=[
            {
                "bundle_id": b["bundle_id"],
                "name": b["name"],
                "parts_count": b["parts_reproduction"]["created_parts"],
                "total_parts": b["parts_reproduction"]["total_parts"],
                "completed_parts": b["parts_reproduction"]["completed_parts"],
                "files_count": b["files_reproduction"]["total_files"],
                "overall_pct": b["overall_pct"],
            }
            for b in bundle_entries
        ],
        overall_pct=g_overall_pct,
        capture_pct=g_cap_pct,
        ocr_pct=g_ocr_pct,
        sandbox_pct=g_sbx_pct,
        total_parts=tot_parts_all,
        total_files=tot_files_all,
    )

    return {
        "session_id": sid,
        "session_description": desc_pair["description"],
        "session_short_description": desc_pair["short_description"],
        "projects_count": len(projects_list),
        "bundles_count": n_b,
        "overall_reproduction": {
            "overall_pct": g_overall_pct,
            "total_projects": n_b,
            "total_parts": tot_parts_all,
            "total_files": tot_files_all,
            "phases": {
                "image_capture": {
                    "pct": g_cap_pct,
                    "completed": sum(b["phases"]["image_capture"]["completed"] for b in bundle_entries),
                    "total": sum(b["phases"]["image_capture"]["total"] for b in bundle_entries),
                    "frames_count": sum(b["phases"]["image_capture"]["frames_count"] for b in bundle_entries),
                    "status": _phase_status(g_cap_pct, n_b),
                },
                "ocr_inspect": {
                    "pct": g_ocr_pct,
                    "completed": sum(b["phases"]["ocr_inspect"]["completed"] for b in bundle_entries),
                    "total": sum(b["phases"]["ocr_inspect"]["total"] for b in bundle_entries),
                    "status": _phase_status(g_ocr_pct, n_b),
                },
                "sandbox_ide": {
                    "pct": g_sbx_pct,
                    "completed": sum(b["phases"]["sandbox_ide"]["completed"] for b in bundle_entries),
                    "recreated": sum(b["phases"]["sandbox_ide"]["recreated"] for b in bundle_entries),
                    "total": sum(b["phases"]["sandbox_ide"]["total"] for b in bundle_entries),
                    "status": _phase_status(g_sbx_pct, n_b),
                },
            },
        },
        "bundles": bundle_entries,
    }
