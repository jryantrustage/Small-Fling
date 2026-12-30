"""
Master File Registry & G1 Map Diffing Service (`server/services/master_registry_service.py`).

Diffs every parsed `_map.md` (`map.json`) against the persistent cumulative
`platform_master_files` store across the 7 canonical platform projects:
  - Records the map scan (`platform_map_scans`), every part (`platform_map_scan_parts`),
    and every `code_scan_index` file entry (`platform_scan_file_audits`).
  - Matches each file entry against `platform_master_files` where
    `is_100pct_confirmed = 1` (and `verified_100pct = 1`) AND `master_disk_path` exists on disk:
      * Exact match on `lines`, `bytes`, and (when declared > 0) `chars` ->
        `change_status = "unchanged_master_match"`, `auto_skipped = 1`, and marks
        `skipped = True`, `auto_skipped_master = True`, `master_file_id`, and
        `skip_reason = "Unchanged — reusing 100% verified master file"` on the
        corresponding `codescan_index` entry in SQLite and `state.multipart_bundle_state`.
      * Master row exists but any attribute differs -> `change_status = "modified"`,
        `auto_skipped = 0`, `skipped = False`.
      * File does not exist in `platform_master_files` -> `change_status = "new"`,
        `auto_skipped = 0`, `skipped = False`.
      * Master row exists with matching attributes but is not 100% confirmed or missing
        its on-disk copy -> `change_status = "unconfirmed_master"`, `auto_skipped = 0`,
        `skipped = False` (must still be captured to confirm).
  - Returns a structured `master_diff_summary` (`{ unchanged_skipped, modified, new, estimated_lines_saved, ... }`)
    for `bundle_map_summary`, `state.latest_telemetry`, and `codescan_index_updated` WS broadcasts.
"""

from __future__ import annotations

import hashlib
import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import db
from services import state

MASTER_SKIP_REASON = "Unchanged — reusing 100% verified master file"

AST_VALIDATED_EXTENSIONS = frozenset({
    ".ts",
    ".tsx",
    ".js",
    ".jsx",
    ".mjs",
    ".cjs",
    ".mts",
    ".cts",
    ".json",
    ".jsonc",
    ".css",
    ".scss",
    ".less",
})


def _safe_int(val: Any, default: int = 0) -> int:
    try:
        if val is None or val == "":
            return default
        return int(float(val))
    except Exception:
        return default


def _extract_entry_attributes(entry: Dict[str, Any]) -> Tuple[str, int, int, int, int, int, str]:
    """
    Extracts `(raw_path, start_line, end_line, declared_lines, declared_bytes, declared_chars, file_type)`
    tolerating both snake_case (`start_line`, `size`) and camelCase (`startLine`, `bytes`) map keys.
    """
    raw_path = str(
        entry.get("path")
        or entry.get("normalized_path")
        or entry.get("short_name")
        or entry.get("name")
        or ""
    ).strip()
    start_line = _safe_int(entry.get("start_line") if entry.get("start_line") is not None else entry.get("startLine"), 0)
    end_line = _safe_int(entry.get("end_line") if entry.get("end_line") is not None else entry.get("endLine"), 0)
    decl_lines = _safe_int(entry.get("lines"), 0)
    decl_bytes = _safe_int(
        entry.get("bytes") if entry.get("bytes") is not None else entry.get("size"),
        0,
    )
    decl_chars = _safe_int(entry.get("chars"), 0)
    raw_type = str(entry.get("type") or "").strip().lower()
    if not raw_type and raw_path:
        raw_type = Path(raw_path.replace("\\", "/")).suffix.lower()
    return raw_path, start_line, end_line, decl_lines, decl_bytes, decl_chars, raw_type


def is_master_row_confirmed_on_disk(master_row: Optional[Dict[str, Any]]) -> bool:
    """
    Returns True iff the master row has `is_100pct_confirmed = 1` (or `verified_100pct = 1`)
    AND its `master_disk_path` points to an existing file on disk.
    """
    if not isinstance(master_row, dict):
        return False
    is_conf = (
        _safe_int(master_row.get("is_100pct_confirmed"), 0) == 1
        or _safe_int(master_row.get("verified_100pct"), 0) == 1
    )
    if not is_conf:
        return False
    disk_path = str(master_row.get("master_disk_path") or "").strip()
    if not disk_path:
        return False
    try:
        return Path(disk_path).is_file()
    except OSError:
        return False


def classify_map_file_entry(
    entry: Dict[str, Any],
    *,
    bundle_name: str = "",
) -> Dict[str, Any]:
    """
    Classifies a single `code_scan_index` entry against `platform_master_files`.
    Returns a classification dict containing `platform_project_id`, `normalized_path`,
    `change_status`, `auto_skipped`, `master_file_id`, `master_disk_path`, and `estimated_lines_saved`.
    """
    raw_path, start_line, end_line, decl_lines, decl_bytes, decl_chars, file_type = _extract_entry_attributes(entry)
    resolved = db.resolve_platform_project_for_path(raw_path, bundle_name=bundle_name)
    platform_project_id = str((resolved or {}).get("platform_project_id") or "").strip()
    normalized_path = str(
        (resolved or {}).get("normalized_path")
        or db._normalize_platform_rel_path(raw_path)
    ).strip()

    est_lines = max(
        (end_line - start_line + 1) if (start_line > 0 and end_line >= start_line) else 0,
        decl_lines,
    )

    master_row = (
        db.get_master_file(platform_project_id, normalized_path)
        if (platform_project_id and normalized_path)
        else None
    )

    if master_row is None:
        return {
            "platform_project_id": platform_project_id,
            "normalized_path": normalized_path,
            "start_line": start_line,
            "end_line": end_line,
            "scan_lines": decl_lines,
            "scan_bytes": decl_bytes,
            "scan_chars": decl_chars,
            "scan_type": file_type,
            "master_file_id": None,
            "master_disk_path": "",
            "change_status": "new",
            "auto_skipped": 0,
            "estimated_lines_saved": 0,
            "estimated_bytes_saved": 0,
        }

    verified_lines = _safe_int(
        master_row.get("verified_lines") if _safe_int(master_row.get("verified_lines"), 0) > 0 else master_row.get("declared_lines"),
        0,
    )
    verified_bytes = _safe_int(
        master_row.get("verified_bytes") if _safe_int(master_row.get("verified_bytes"), 0) > 0 else master_row.get("declared_bytes"),
        0,
    )
    verified_chars = _safe_int(
        master_row.get("verified_chars") if _safe_int(master_row.get("verified_chars"), 0) > 0 else master_row.get("declared_chars"),
        0,
    )

    lines_match = decl_lines == verified_lines
    bytes_match = decl_bytes == verified_bytes
    chars_match = (decl_chars <= 0) or (decl_chars == verified_chars)
    attrs_match = bool(lines_match and bytes_match and chars_match)

    confirmed_on_disk = is_master_row_confirmed_on_disk(master_row)

    if confirmed_on_disk and attrs_match:
        return {
            "platform_project_id": platform_project_id,
            "normalized_path": normalized_path,
            "start_line": start_line,
            "end_line": end_line,
            "scan_lines": decl_lines,
            "scan_bytes": decl_bytes,
            "scan_chars": decl_chars,
            "scan_type": file_type,
            "master_file_id": str(master_row.get("master_file_id") or ""),
            "master_disk_path": str(master_row.get("master_disk_path") or ""),
            "change_status": "unchanged_master_match",
            "auto_skipped": 1,
            "estimated_lines_saved": est_lines,
            "estimated_bytes_saved": decl_bytes,
        }

    if not attrs_match:
        return {
            "platform_project_id": platform_project_id,
            "normalized_path": normalized_path,
            "start_line": start_line,
            "end_line": end_line,
            "scan_lines": decl_lines,
            "scan_bytes": decl_bytes,
            "scan_chars": decl_chars,
            "scan_type": file_type,
            "master_file_id": str(master_row.get("master_file_id") or ""),
            "master_disk_path": str(master_row.get("master_disk_path") or ""),
            "change_status": "modified",
            "auto_skipped": 0,
            "estimated_lines_saved": 0,
            "estimated_bytes_saved": 0,
        }

    # Master row exists with matching attributes, but is not 100% confirmed or disk file is missing
    return {
        "platform_project_id": platform_project_id,
        "normalized_path": normalized_path,
        "start_line": start_line,
        "end_line": end_line,
        "scan_lines": decl_lines,
        "scan_bytes": decl_bytes,
        "scan_chars": decl_chars,
        "scan_type": file_type,
        "master_file_id": str(master_row.get("master_file_id") or ""),
        "master_disk_path": str(master_row.get("master_disk_path") or ""),
        "change_status": "unconfirmed_master",
        "auto_skipped": 0,
        "estimated_lines_saved": 0,
        "estimated_bytes_saved": 0,
    }


def _apply_classification_to_entry(entry: Dict[str, Any], clf: Dict[str, Any], now_iso: str) -> Dict[str, Any]:
    cp = dict(entry)
    change_status = str(clf.get("change_status") or "new")
    is_auto_skip = bool(int(clf.get("auto_skipped") or 0) == 1)

    cp["platform_project_id"] = str(clf.get("platform_project_id") or "")
    cp["platform_normalized_path"] = str(clf.get("normalized_path") or "")
    cp["change_status"] = change_status
    cp["auto_skipped"] = is_auto_skip
    cp["auto_skipped_master"] = is_auto_skip
    cp["master_file_id"] = clf.get("master_file_id") or None
    if clf.get("master_disk_path"):
        cp["master_disk_path"] = str(clf["master_disk_path"])

    if is_auto_skip:
        cp["skipped"] = True
        cp["skip_reason"] = MASTER_SKIP_REASON
        cp["skipped_at"] = now_iso
        if str(cp.get("verification_status") or "").lower() not in ("matched", "skipped"):
            cp["pre_skip_verification_status"] = str(cp.get("verification_status") or "pending")
        cp["verification_status"] = "skipped"
    else:
        cp["skipped"] = False
        cp["skip_reason"] = ""
        cp.pop("skipped_at", None)
        if str(cp.get("verification_status") or "").lower() == "skipped":
            cp["verification_status"] = "pending"
    return cp


def _sync_skip_flags_into_dir_struct(
    dir_struct: Any,
    updated_entries: List[Dict[str, Any]],
) -> Any:
    """Mirrors `skipped` / `auto_skipped_master` / `change_status` onto `directory_structure.file_ranges`."""
    if not isinstance(dir_struct, dict):
        return dir_struct
    frs = dir_struct.get("file_ranges")
    if not isinstance(frs, list) or not frs:
        return dir_struct

    by_fnum: Dict[int, Dict[str, Any]] = {}
    by_path: Dict[str, Dict[str, Any]] = {}
    for e in updated_entries:
        if not isinstance(e, dict):
            continue
        fnum = _safe_int(e.get("file_number"), 0)
        if fnum > 0:
            by_fnum[fnum] = e
        for k in ("normalized_path", "path"):
            p = db._normalize_platform_rel_path(str(e.get(k) or "")).lower()
            if p:
                by_path[p] = e

    new_frs: List[Dict[str, Any]] = []
    for fr in frs:
        if not isinstance(fr, dict):
            continue
        fr_cp = dict(fr)
        match = by_fnum.get(_safe_int(fr_cp.get("file_number"), 0))
        if match is None:
            for k in ("normalized_path", "path"):
                p = db._normalize_platform_rel_path(str(fr_cp.get(k) or "")).lower()
                if p and p in by_path:
                    match = by_path[p]
                    break
        if match is not None:
            fr_cp["skipped"] = bool(match.get("skipped", False))
            fr_cp["auto_skipped"] = bool(match.get("auto_skipped", False))
            fr_cp["auto_skipped_master"] = bool(match.get("auto_skipped_master", False))
            fr_cp["master_file_id"] = match.get("master_file_id")
            fr_cp["skip_reason"] = str(match.get("skip_reason") or "")
            fr_cp["change_status"] = str(match.get("change_status") or "")
        new_frs.append(fr_cp)

    out_ds = dict(dir_struct)
    out_ds["file_ranges"] = new_frs
    return out_ds


def ingest_map_scan_and_classify(
    *,
    bundle_id: str,
    bundle_name: str,
    map_file_name: str,
    hydrated_parts: List[Dict[str, Any]],
    raw_schema: Optional[Dict[str, Any]] = None,
    map_end_line: int = 0,
    map_frames_captured: int = 0,
    persist_to_sqlite: bool = True,
    sync_state: bool = True,
    update_project_skip_flags: bool = True,
) -> Dict[str, Any]:
    """
    Ingests a G1-verified `_map.md` (`map.json`) scan into the persistent master registry,
    classifies every `code_scan_index` entry across all parts against `platform_master_files`,
    persists `platform_map_scans`, `platform_map_scan_parts`, and `platform_scan_file_audits`,
    updates per-part `codescan_index` entries in SQLite & `state.multipart_bundle_state`,
    and returns `{ scan_id, master_diff_summary, parts, audit_rows_written }`.
    """
    now_iso = datetime.now().isoformat()
    b_id = str(bundle_id or "").strip() or "bundle_unknown"
    b_name = str(bundle_name or "").strip()
    m_fn = str(map_file_name or "").strip()
    pre_scan_id = f"scan_{uuid.uuid4().hex[:16]}"

    unchanged_skipped = 0
    modified_cnt = 0
    new_cnt = 0
    unconfirmed_cnt = 0
    total_files = 0
    est_lines_saved = 0
    est_bytes_saved = 0
    platform_pids_seen: List[str] = []
    per_part_summary: Dict[int, Dict[str, Any]] = {}
    total_audit_rows = 0

    for pt in (hydrated_parts or []):
        if not isinstance(pt, dict):
            continue
        pno = _safe_int(pt.get("part_number"), 1)
        part_pid = str(pt.get("project_id") or "").strip()
        raw_idx = list(pt.get("codescan_index") or [])

        p_unchanged = 0
        p_modified = 0
        p_new = 0
        p_unconfirmed = 0
        p_lines_saved = 0
        p_bytes_saved = 0
        updated_idx: List[Dict[str, Any]] = []
        audit_records_for_part: List[Dict[str, Any]] = []

        for entry in raw_idx:
            if not isinstance(entry, dict):
                continue
            clf = classify_map_file_entry(entry, bundle_name=b_name)
            updated_entry = _apply_classification_to_entry(entry, clf, now_iso)
            updated_idx.append(updated_entry)

            total_files += 1
            st = clf["change_status"]
            if st == "unchanged_master_match":
                unchanged_skipped += 1
                p_unchanged += 1
                est_lines_saved += int(clf["estimated_lines_saved"] or 0)
                est_bytes_saved += int(clf["estimated_bytes_saved"] or 0)
                p_lines_saved += int(clf["estimated_lines_saved"] or 0)
                p_bytes_saved += int(clf["estimated_bytes_saved"] or 0)
            elif st == "modified":
                modified_cnt += 1
                p_modified += 1
            elif st == "unconfirmed_master":
                unconfirmed_cnt += 1
                p_unconfirmed += 1
            else:
                new_cnt += 1
                p_new += 1

            ppid = str(clf.get("platform_project_id") or "")
            if ppid and ppid not in platform_pids_seen:
                platform_pids_seen.append(ppid)

            if ppid and clf.get("normalized_path"):
                audit_records_for_part.append({
                    "platform_project_id": ppid,
                    "normalized_path": clf["normalized_path"],
                    "part_number": pno,
                    "start_line": clf["start_line"],
                    "end_line": clf["end_line"],
                    "scan_lines": clf["scan_lines"],
                    "scan_bytes": clf["scan_bytes"],
                    "scan_chars": clf["scan_chars"],
                    "scan_type": clf["scan_type"],
                    "master_file_id": clf["master_file_id"],
                    "change_status": st,
                    "auto_skipped": clf["auto_skipped"],
                    "created_at": now_iso,
                })

        pt["codescan_index"] = updated_idx
        if pt.get("directory_structure"):
            pt["directory_structure"] = _sync_skip_flags_into_dir_struct(pt["directory_structure"], updated_idx)

        part_all_skipped = bool(updated_idx) and all(bool(e.get("skipped")) for e in updated_idx)
        part_diff_obj = {
            "part_number": pno,
            "project_id": part_pid,
            "total_files": len(updated_idx),
            "unchanged_skipped": p_unchanged,
            "modified": p_modified,
            "new": p_new,
            "unconfirmed_master": p_unconfirmed,
            "estimated_lines_saved": p_lines_saved,
            "estimated_bytes_saved": p_bytes_saved,
            "all_skipped": part_all_skipped,
        }
        pt["master_diff_summary"] = part_diff_obj
        per_part_summary[pno] = part_diff_obj

        if persist_to_sqlite:
            if update_project_skip_flags and part_pid and updated_idx:
                try:
                    db.update_project_codescan_index(part_pid, updated_idx, merge=False)
                except Exception:
                    pass
                if isinstance(pt.get("directory_structure"), dict):
                    try:
                        db.update_project_directory_structure(part_pid, pt["directory_structure"])
                    except Exception:
                        pass
            if audit_records_for_part:
                try:
                    total_audit_rows += db.record_scan_file_audits(
                        b_id,
                        part_pid or f"{b_id}_part{pno}",
                        audit_records_for_part,
                        scan_id=pre_scan_id,
                    )
                except Exception:
                    pass

    master_diff_summary: Dict[str, Any] = {
        "unchanged_skipped": unchanged_skipped,
        "modified": modified_cnt,
        "new": new_cnt,
        "unconfirmed_master": unconfirmed_cnt,
        "total_files": total_files,
        "estimated_lines_saved": est_lines_saved,
        "estimated_bytes_saved": est_bytes_saved,
        "platform_project_ids": platform_pids_seen,
        "per_part": per_part_summary,
        "evaluated_at": now_iso,
    }

    scan_id = ""
    if persist_to_sqlite:
        try:
            scan_id = db.record_platform_map_scan(
                bundle_id=b_id,
                bundle_name=b_name,
                map_file_name=m_fn,
                parts=hydrated_parts,
                master_diff_summary=master_diff_summary,
                map_end_line=map_end_line,
                map_frames_captured=map_frames_captured,
                scan_id=pre_scan_id,
            )
            master_diff_summary["scan_id"] = scan_id
        except Exception:
            pass

    if sync_state:
        try:
            pred = state.multipart_bundle_state.get("predetermined_parts") or []
            by_pno = {_safe_int(pt.get("part_number"), 0): pt for pt in hydrated_parts if isinstance(pt, dict)}
            for pp in pred:
                if not isinstance(pp, dict):
                    continue
                hp = by_pno.get(_safe_int(pp.get("part_number"), 0))
                if hp is not None:
                    pp["codescan_index"] = list(hp.get("codescan_index") or [])
                    if isinstance(hp.get("directory_structure"), dict):
                        pp["directory_structure"] = hp["directory_structure"]
                    pp["master_diff_summary"] = hp.get("master_diff_summary")
            state.multipart_bundle_state["master_diff_summary"] = master_diff_summary
            state.latest_telemetry["master_diff_summary"] = master_diff_summary
        except Exception:
            pass

    return {
        "scan_id": scan_id,
        "master_diff_summary": master_diff_summary,
        "parts": hydrated_parts,
        "audit_rows_written": total_audit_rows,
    }


def _norm_vfs_key(path_str: str) -> str:
    return db._normalize_platform_rel_path(str(path_str or "")).lower()


def _collect_part_project_records(
    project_id: str = "",
    part_project_ids: Optional[List[str]] = None,
) -> List[Dict[str, Any]]:
    """
    Collects SQLite project records for the given `part_project_ids` (or `[project_id]`),
    preserving order and deduplicating by project ID.
    """
    ordered_pids: List[str] = []
    seen: Set[str] = set()
    for pid in list(part_project_ids or []) + ([project_id] if project_id else []):
        p_str = str(pid or "").strip()
        if p_str and p_str not in seen:
            seen.add(p_str)
            ordered_pids.append(p_str)

    records: List[Dict[str, Any]] = []
    for pid in ordered_pids:
        try:
            rec = db.get_project(pid)
            if isinstance(rec, dict):
                records.append(rec)
        except Exception:
            continue
    return records


def _resolve_bundle_context(
    project_id: str = "",
    bundle_id: str = "",
    bundle_name: str = "",
    scan_id: str = "",
    part_project_ids: Optional[List[str]] = None,
) -> Tuple[str, str, str]:
    """Resolves `(bundle_id, bundle_name, scan_id)` from args, SQLite projects, and multipart state."""
    eff_bundle_id = str(bundle_id or "").strip()
    eff_bundle_name = str(bundle_name or "").strip()
    eff_scan_id = str(scan_id or "").strip()

    records = _collect_part_project_records(project_id=project_id, part_project_ids=part_project_ids)
    for rec in records:
        if not eff_bundle_id and rec.get("bundle_id"):
            eff_bundle_id = str(rec.get("bundle_id") or "").strip()
        if not eff_bundle_name and (rec.get("bundle_name") or rec.get("name")):
            eff_bundle_name = str(rec.get("bundle_name") or rec.get("name") or "").strip()
        if eff_bundle_id and eff_bundle_name:
            break

    mp_state = getattr(state, "multipart_bundle_state", {}) or {}
    if not eff_bundle_id and mp_state.get("bundle_id"):
        eff_bundle_id = str(mp_state.get("bundle_id") or "").strip()
    if not eff_bundle_name and mp_state.get("bundle_name"):
        eff_bundle_name = str(mp_state.get("bundle_name") or "").strip()

    if not eff_scan_id:
        mds = mp_state.get("master_diff_summary") if isinstance(mp_state.get("master_diff_summary"), dict) else {}
        if mds.get("scan_id"):
            eff_scan_id = str(mds["scan_id"]).strip()
    if not eff_scan_id:
        try:
            eff_scan_id = str(db.get_latest_map_scan_id(bundle_id=eff_bundle_id) or "").strip()
        except Exception:
            eff_scan_id = ""

    return eff_bundle_id, eff_bundle_name, eff_scan_id


def _build_ast_error_counts_by_path(
    diagnostics: Optional[List[Dict[str, Any]]] = None,
    file_statuses: Optional[Dict[str, Any]] = None,
) -> Dict[str, int]:
    """
    Maps normalized VFS paths (lowercased) to their syntactic/AST error count.
    Only counts syntactic/AST errors (not third-party external semantic diagnostics).
    """
    counts: Dict[str, int] = {}

    if isinstance(file_statuses, dict):
        for fp_k, st_v in file_statuses.items():
            key = _norm_vfs_key(fp_k)
            if not key:
                continue
            if isinstance(st_v, dict):
                err_cnt = _safe_int(st_v.get("errors_count"), 0)
                if st_v.get("compilable") is False and err_cnt <= 0:
                    err_cnt = 1
                counts[key] = max(counts.get(key, 0), err_cnt)

    if isinstance(diagnostics, list):
        diag_tally: Dict[str, int] = {}
        for d in diagnostics:
            if not isinstance(d, dict):
                continue
            if str(d.get("diagnostic_type") or "syntactic").lower() == "semantic":
                continue
            if str(d.get("category") or "error").lower() in ("warning", "suggestion", "message"):
                continue
            key = _norm_vfs_key(d.get("normalized_path") or d.get("file") or d.get("file_path") or "")
            if key:
                diag_tally[key] = diag_tally.get(key, 0) + 1
        for key, cnt in diag_tally.items():
            counts[key] = max(counts.get(key, 0), cnt)

    return counts


def _collect_skipped_keys_from_projects(
    project_id: str = "",
    part_project_ids: Optional[List[str]] = None,
) -> Set[str]:
    """Returns lowercased normalized paths of files marked `skipped` or `auto_skipped_master` in `codescan_index`."""
    skipped_keys: Set[str] = set()
    for rec in _collect_part_project_records(project_id=project_id, part_project_ids=part_project_ids):
        for entry in (rec.get("codescan_index") or []):
            if not isinstance(entry, dict):
                continue
            if entry.get("skipped") or entry.get("auto_skipped_master") or entry.get("auto_skipped"):
                for k in ("normalized_path", "path", "platform_normalized_path"):
                    nk = _norm_vfs_key(str(entry.get(k) or ""))
                    if nk:
                        skipped_keys.add(nk)
    return skipped_keys


def promote_verified_files_to_master(
    vfs_files: List[Dict[str, Any]],
    *,
    project_id: str = "",
    bundle_id: str = "",
    bundle_name: str = "",
    scan_id: str = "",
    diagnostics: Optional[List[Dict[str, Any]]] = None,
    file_statuses: Optional[Dict[str, Any]] = None,
    require_ast_checked: bool = True,
    part_project_ids: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    Two-way sync WRITE-BACK (G4 attribute verification + G5 AST compiler validation).

    Promotes every non-skipped VFS file that meets ALL 100%-confirmation gates into
    `platform_master_files` and writes its verified content to
    `server/storage/master_repo/<platform_id>/<normalized_path>`:
      - Not skipped / not `hydrated_from_master` / not `generated`
      - `markers_paired == True`
      - `lines_matches == True` AND `size_matches == True` AND `chars_matches == True`
      - `ast_error_count == 0` (for TS/TSX/JS/JSX/JSON/CSS files; deferred during G4
        `require_ast_checked=False` until G5 `ast_compiler_validator_node` runs!)

    Computes and persists `content_sha256`, `verified_lines`, `verified_bytes`,
    `verified_chars`, `is_100pct_confirmed = 1`, `confirmed_at`, and `last_verified_scan_id`.
    """
    eff_bundle_id, eff_bundle_name, eff_scan_id = _resolve_bundle_context(
        project_id=project_id,
        bundle_id=bundle_id,
        bundle_name=bundle_name,
        scan_id=scan_id,
        part_project_ids=part_project_ids,
    )
    ast_errors_by_path = _build_ast_error_counts_by_path(diagnostics=diagnostics, file_statuses=file_statuses)
    skipped_index_keys = _collect_skipped_keys_from_projects(project_id=project_id, part_project_ids=part_project_ids)

    promoted_files: List[Dict[str, Any]] = []
    skipped_reused_or_generated = 0
    skipped_unverified_attrs = 0
    skipped_ast_errors = 0
    deferred_for_ast = 0
    skipped_unresolved_platform = 0
    now_iso = datetime.now().isoformat()

    for vf in (vfs_files or []):
        if not isinstance(vf, dict):
            continue

        tag_st = str(vf.get("tag_status") or "").strip().lower()
        if (
            vf.get("hydrated_from_master")
            or vf.get("auto_skipped_master")
            or vf.get("skipped")
            or tag_st in ("master_reused", "generated", "skipped")
        ):
            skipped_reused_or_generated += 1
            continue

        raw_path = str(vf.get("path") or vf.get("normalized_path") or "").strip()
        norm_vfs_path = db._normalize_platform_rel_path(str(vf.get("normalized_path") or raw_path))
        if not norm_vfs_path:
            continue

        norm_key = norm_vfs_path.lower()
        raw_key = _norm_vfs_key(raw_path)
        if norm_key in skipped_index_keys or raw_key in skipped_index_keys:
            skipped_reused_or_generated += 1
            continue

        ext = str(vf.get("ext") or vf.get("type") or Path(norm_vfs_path).suffix or "").strip().lower()
        if ext and not ext.startswith("."):
            ext = "." + ext

        # Gate 1: Paired markers + exact lines/size/chars match
        markers_paired = bool(vf.get("markers_paired", False))
        lines_matches = bool(vf.get("lines_matches", False))
        size_matches = bool(vf.get("size_matches", False))
        chars_matches = bool(vf.get("chars_matches", False))
        if not (markers_paired and lines_matches and size_matches and chars_matches):
            skipped_unverified_attrs += 1
            continue

        # Gate 2: AST validation (strictly enforced for TS/TSX/JS/JSX/JSON/CSS)
        is_ast_ext = ext in AST_VALIDATED_EXTENSIONS
        if is_ast_ext and not require_ast_checked:
            deferred_for_ast += 1
            continue

        ast_err_cnt = max(
            ast_errors_by_path.get(norm_key, 0),
            ast_errors_by_path.get(raw_key, 0),
        )
        if ast_err_cnt > 0:
            skipped_ast_errors += 1
            continue

        # Resolve canonical platform project & relative path
        resolved = db.resolve_platform_project_for_path(raw_path or norm_vfs_path, bundle_name=eff_bundle_name)
        if not resolved or not resolved.get("platform_project_id") or not resolved.get("normalized_path"):
            skipped_unresolved_platform += 1
            continue

        platform_pid = str(resolved["platform_project_id"])
        platform_norm_path = str(resolved["normalized_path"])
        content = "" if vf.get("content") is None else str(vf.get("content"))
        content_sha256 = hashlib.sha256(content.encode("utf-8")).hexdigest()

        # Store the verified attributes matching `_map.md` / `CODESCAN_FILE_START` so the next scan
        # matches `declared_lines == verified_lines`, `declared_bytes == verified_bytes`, `declared_chars == verified_chars`
        verified_lines = _safe_int(vf.get("expected_lines"), 0) or _safe_int(vf.get("actual_lines"), 0) or len(content.splitlines())
        verified_bytes = _safe_int(vf.get("expected_size"), 0) or _safe_int(vf.get("actual_size"), 0) or len(content.encode("utf-8"))
        verified_chars = _safe_int(vf.get("expected_chars"), 0) or _safe_int(vf.get("actual_chars"), 0) or len(content)

        source_pid = str(vf.get("part_project_id") or project_id or "").strip() or None
        upserted = db.upsert_confirmed_master_file(
            platform_pid,
            platform_norm_path,
            content,
            full_path=raw_path or norm_vfs_path,
            file_type=ext,
            declared_lines=verified_lines,
            declared_bytes=verified_bytes,
            declared_chars=verified_chars,
            verified_lines=verified_lines,
            verified_bytes=verified_bytes,
            verified_chars=verified_chars,
            content_sha256=content_sha256,
            verified_100pct=True,
            is_100pct_confirmed=1,
            materialize_to_disk=True,
            source_bundle_id=eff_bundle_id or None,
            source_project_id=source_pid,
            last_verified_scan_id=eff_scan_id or None,
            confirmed_at=now_iso,
        )

        vf["promoted_to_master"] = True
        vf["master_file_id"] = upserted.get("master_file_id")
        vf["master_disk_path"] = upserted.get("master_disk_path")
        vf["platform_project_id"] = platform_pid
        vf["platform_normalized_path"] = platform_norm_path
        vf["content_sha256"] = upserted.get("content_sha256") or content_sha256
        vf["last_verified_scan_id"] = upserted.get("last_verified_scan_id") or eff_scan_id or None

        promoted_files.append({
            "master_file_id": upserted.get("master_file_id"),
            "platform_project_id": platform_pid,
            "normalized_path": platform_norm_path,
            "vfs_path": norm_vfs_path,
            "master_disk_path": upserted.get("master_disk_path"),
            "content_sha256": upserted.get("content_sha256"),
            "verified_lines": verified_lines,
            "verified_bytes": verified_bytes,
            "verified_chars": verified_chars,
            "last_verified_scan_id": upserted.get("last_verified_scan_id"),
            "confirmed_at": upserted.get("confirmed_at"),
            "action": upserted.get("action"),
        })

    return {
        "promoted_count": len(promoted_files),
        "skipped_reused_or_generated_count": skipped_reused_or_generated,
        "skipped_unverified_attrs_count": skipped_unverified_attrs,
        "skipped_ast_errors_count": skipped_ast_errors,
        "deferred_for_ast_count": deferred_for_ast,
        "skipped_unresolved_platform_count": skipped_unresolved_platform,
        "scan_id": eff_scan_id,
        "bundle_id": eff_bundle_id,
        "promoted_files": promoted_files,
        "promoted_at": now_iso,
    }


def _collect_auto_skipped_master_entries(
    *,
    project_id: str = "",
    part_project_ids: Optional[List[str]] = None,
) -> List[Dict[str, Any]]:
    """
    Collects all `codescan_index` entries with `auto_skipped_master == True` and a valid
    `master_file_id` across the target part project(s), merging SQLite project records
    with `state.multipart_bundle_state["predetermined_parts"]` as fallback.
    """
    collected: List[Dict[str, Any]] = []
    seen_entry_keys: Set[str] = set()

    def _add_from_index(idx_list: Any, p_pid: str, p_num: int, b_name: str) -> None:
        if not isinstance(idx_list, list):
            return
        for entry in idx_list:
            if not isinstance(entry, dict):
                continue
            if not entry.get("auto_skipped_master"):
                continue
            mfid = str(entry.get("master_file_id") or "").strip()
            if not mfid:
                continue
            raw_p = str(entry.get("path") or entry.get("normalized_path") or "").strip()
            dedup_key = f"{mfid}|{_norm_vfs_key(raw_p)}"
            if dedup_key in seen_entry_keys:
                continue
            seen_entry_keys.add(dedup_key)
            item = dict(entry)
            item["_source_part_project_id"] = p_pid
            item["_source_part_number"] = p_num
            item["_source_bundle_name"] = b_name
            collected.append(item)

    part_records = _collect_part_project_records(project_id=project_id, part_project_ids=part_project_ids)
    target_bundle_ids: Set[str] = set()
    target_part_nums: Set[int] = set()
    for rec in part_records:
        p_pid = str(rec.get("id") or "")
        p_num = _safe_int(rec.get("part_number"), 1)
        b_name = str(rec.get("bundle_name") or rec.get("name") or "")
        if rec.get("bundle_id"):
            target_bundle_ids.add(str(rec["bundle_id"]))
        if p_num > 0:
            target_part_nums.add(p_num)
        _add_from_index(rec.get("codescan_index"), p_pid, p_num, b_name)

    # Also check `state.multipart_bundle_state["predetermined_parts"]` when it matches the active bundle
    mp_state = getattr(state, "multipart_bundle_state", {}) or {}
    mp_bid = str(mp_state.get("bundle_id") or "").strip()
    mp_bname = str(mp_state.get("bundle_name") or "").strip()
    if mp_bid and (not target_bundle_ids or mp_bid in target_bundle_ids):
        for pp in (mp_state.get("predetermined_parts") or []):
            if not isinstance(pp, dict):
                continue
            pp_pid = str(pp.get("project_id") or "").strip()
            pp_num = _safe_int(pp.get("part_number"), 0)
            if part_project_ids and pp_pid and pp_pid not in part_project_ids:
                continue
            if not part_project_ids and target_part_nums and pp_num and pp_num not in target_part_nums:
                continue
            _add_from_index(pp.get("codescan_index"), pp_pid or project_id, pp_num or 1, mp_bname)

    return collected


def hydrate_master_files_into_vfs(
    vfs_files: List[Dict[str, Any]],
    *,
    project_id: str = "",
    part_project_ids: Optional[List[str]] = None,
    bundle_name: str = "",
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """
    Two-way sync READ-THROUGH HYDRATION for G5 (`markdown_tag_parser_node`,
    `ast_compiler_validator_node`, `sandbox_ide_node`).

    For every `codescan_index` entry with `auto_skipped_master == True` and a valid
    `master_file_id`:
      - Loads the verified file content directly from `master_disk_path` (never expecting
        OCR lines in `document_lines`).
      - Injects it into `vfs_files` with:
          * `hydrated_from_master: True`
          * `all_metrics_match: True`
          * `markers_paired: True`
          * `tag_status: "master_reused"`
    Idempotent: calling repeatedly across Node 10, Node 11, and Node 12 never duplicates entries.
    """
    from dag_nodes.markdown_tag_parser_node import normalize_vfs_path

    combined: List[Dict[str, Any]] = list(vfs_files or [])
    existing_idx_by_key: Dict[str, int] = {}
    for i, vf in enumerate(combined):
        if not isinstance(vf, dict):
            continue
        for k in ("normalized_path", "path"):
            nk = _norm_vfs_key(str(vf.get(k) or ""))
            if nk and nk not in existing_idx_by_key:
                existing_idx_by_key[nk] = i

    auto_entries = _collect_auto_skipped_master_entries(
        project_id=project_id,
        part_project_ids=part_project_ids,
    )

    hydrated_files: List[Dict[str, Any]] = []
    already_present_count = 0
    missing_or_unconfirmed_count = 0

    for entry in auto_entries:
        mfid = str(entry.get("master_file_id") or "").strip()
        raw_path = str(entry.get("path") or entry.get("normalized_path") or "").strip()
        norm_vfs_path = normalize_vfs_path(str(entry.get("normalized_path") or raw_path))
        if not norm_vfs_path:
            continue

        norm_key = _norm_vfs_key(norm_vfs_path)
        raw_key = _norm_vfs_key(raw_path)

        existing_pos = existing_idx_by_key.get(norm_key)
        if existing_pos is None and raw_key:
            existing_pos = existing_idx_by_key.get(raw_key)

        if existing_pos is not None:
            existing_vf = combined[existing_pos]
            if existing_vf.get("hydrated_from_master") or (
                str(existing_vf.get("content") or "").strip() and bool(existing_vf.get("all_metrics_match"))
            ):
                already_present_count += 1
                continue

        master_row = db.get_master_file_by_id(mfid) if mfid else None
        if master_row is None:
            ppid = str(entry.get("platform_project_id") or "").strip()
            pnorm = str(entry.get("platform_normalized_path") or "").strip()
            if not (ppid and pnorm):
                resolved = db.resolve_platform_project_for_path(
                    raw_path,
                    bundle_name=bundle_name or str(entry.get("_source_bundle_name") or ""),
                )
                if resolved:
                    ppid = str(resolved.get("platform_project_id") or "")
                    pnorm = str(resolved.get("normalized_path") or "")
            if ppid and pnorm:
                master_row = db.get_master_file(ppid, pnorm)

        if not is_master_row_confirmed_on_disk(master_row):
            missing_or_unconfirmed_count += 1
            continue

        disk_path = Path(str(master_row["master_disk_path"]))
        try:
            content = disk_path.read_text(encoding="utf-8")
        except OSError:
            missing_or_unconfirmed_count += 1
            continue

        _, start_line, end_line, decl_lines, decl_bytes, decl_chars, entry_ext = _extract_entry_attributes(entry)
        ext = entry_ext or str(master_row.get("file_type") or Path(norm_vfs_path).suffix or "").strip().lower()
        if ext and not ext.startswith("."):
            ext = "." + ext

        verified_lines = (
            decl_lines
            or _safe_int(master_row.get("verified_lines"), 0)
            or _safe_int(master_row.get("declared_lines"), 0)
            or len(content.splitlines())
        )
        verified_bytes = (
            decl_bytes
            or _safe_int(master_row.get("verified_bytes"), 0)
            or _safe_int(master_row.get("declared_bytes"), 0)
            or len(content.encode("utf-8"))
        )
        verified_chars = (
            decl_chars
            or _safe_int(master_row.get("verified_chars"), 0)
            or _safe_int(master_row.get("declared_chars"), 0)
            or len(content)
        )

        file_num = _safe_int(entry.get("file_number"), 0) or (len(combined) + 1)
        short_name = str(entry.get("short_name") or Path(norm_vfs_path).name)
        part_num = _safe_int(entry.get("_source_part_number"), 1)
        part_pid = str(entry.get("_source_part_project_id") or project_id or "")

        distinct_verification = {
            "size": {"expected": verified_bytes, "actual": verified_bytes, "delta": 0, "matches": True},
            "lines": {"expected": verified_lines, "actual": verified_lines, "delta": 0, "matches": True},
            "chars": {"expected": verified_chars, "actual": verified_chars, "delta": 0, "matches": True},
            "start_line": {"expected": start_line, "actual": start_line, "delta": 0, "matches": True},
            "end_line": {"expected": end_line, "actual": end_line, "delta": 0, "matches": True},
            "markers": {
                "start_md_line": start_line,
                "end_md_line": end_line,
                "fence_open_md_line": start_line,
                "fence_close_md_line": end_line,
                "has_start_marker": True,
                "has_end_marker": True,
                "paired": True,
                "has_all_start_attributes": True,
                "hydrated_from_master": True,
            },
            "all_match": True,
            "mismatch_reasons": [],
        }

        hydrated_vfs_entry: Dict[str, Any] = {
            "index": file_num,
            "path": raw_path or norm_vfs_path,
            "normalized_path": norm_vfs_path,
            "short_name": short_name,
            "ext": ext,
            "type": ext,
            "size": verified_bytes,
            "expected_size": verified_bytes,
            "actual_size": verified_bytes,
            "size_delta": 0,
            "size_matches": True,
            "expected_lines": verified_lines,
            "actual_lines": verified_lines,
            "line_count_delta": 0,
            "lines_matches": True,
            "expected_chars": verified_chars,
            "actual_chars": verified_chars,
            "chars_delta": 0,
            "chars_matches": True,
            "expected_start_line": start_line,
            "expected_end_line": end_line,
            "start_line_matches": True,
            "end_line_matches": True,
            "has_start_marker": True,
            "has_end_marker": True,
            "markers_paired": True,
            "all_metrics_match": True,
            "distinct_accuracy_pct": 100.0,
            "distinct_verification": distinct_verification,
            "mismatch_reasons": [],
            "content": content,
            "start_md_line": 0,
            "tag_start_md_line": start_line,
            "header_md_line": start_line,
            "end_md_line": end_line,
            "source_frame_ids": [],
            "tag_status": "master_reused",
            "lifecycle_status": "master_reused",
            "hydrated_from_master": True,
            "auto_skipped_master": True,
            "master_file_id": str(master_row["master_file_id"]),
            "master_disk_path": str(master_row["master_disk_path"]),
            "platform_project_id": str(master_row["platform_project_id"]),
            "platform_normalized_path": str(master_row["normalized_path"]),
            "content_sha256": str(master_row.get("content_sha256") or ""),
            "part_number": part_num,
            "part_project_id": part_pid,
            "skip_reason": MASTER_SKIP_REASON,
        }

        if existing_pos is not None:
            combined[existing_pos] = hydrated_vfs_entry
        else:
            existing_idx_by_key[norm_key] = len(combined)
            if raw_key:
                existing_idx_by_key[raw_key] = len(combined)
            combined.append(hydrated_vfs_entry)

        hydrated_files.append({
            "master_file_id": str(master_row["master_file_id"]),
            "platform_project_id": str(master_row["platform_project_id"]),
            "normalized_path": norm_vfs_path,
            "master_disk_path": str(master_row["master_disk_path"]),
            "verified_lines": verified_lines,
            "verified_bytes": verified_bytes,
            "part_number": part_num,
        })

    # Re-sort combined VFS files deterministically by (part_number, index, normalized_path)
    combined.sort(
        key=lambda vf: (
            _safe_int(vf.get("part_number"), 1),
            _safe_int(vf.get("index"), 999999),
            str(vf.get("normalized_path") or vf.get("path") or ""),
        )
    )

    summary = {
        "hydrated_count": len(hydrated_files),
        "already_present_count": already_present_count,
        "missing_or_unconfirmed_count": missing_or_unconfirmed_count,
        "total_master_hydrated_in_vfs": sum(1 for vf in combined if isinstance(vf, dict) and vf.get("hydrated_from_master")),
        "hydrated_files": hydrated_files,
    }
    return combined, summary


_MANIFEST_WORKSPACE_ROOTS = frozenset({
    "projects",
    "devcode",
    "devanalysis",
    "repos",
    "workspaces",
    "workspace",
    "work",
})
_MANIFEST_SUBROOTS = frozenset({
    "internal-open-source",
    "internal_open_source",
    "ficus_platform",
    "ficus-platform",
})


def _to_manifest_relative_path(raw_path: str, platform_project: Dict[str, Any]) -> str:
    """
    Normalizes a stored file path into a forward-slash, project-relative POSIX path,
    stripping any leading drive letter (`C:/`), workspace root (`Projects/<repo>/`,
    `DevCode/<repo>/`, `DevAnalysis/<subroot>/<repo>/`), or `<repo>/` alias prefix.
    """
    p = str(raw_path or "").strip().replace("\\", "/")
    p = re.sub(r"^[A-Za-z]:/?", "", p)
    p = re.sub(r"/{2,}", "/", p)
    while p.startswith("./"):
        p = p[2:]
    p = p.lstrip("/")
    if not p:
        return ""

    parts = [seg for seg in p.split("/") if seg and seg != "."]
    if not parts:
        return ""

    if len(parts) >= 4 and parts[0].lower() == "users" and parts[2].lower() in _MANIFEST_WORKSPACE_ROOTS:
        parts = parts[2:]

    if len(parts) >= 3 and parts[0].lower() in _MANIFEST_WORKSPACE_ROOTS:
        if len(parts) >= 4 and parts[1].lower() in _MANIFEST_SUBROOTS:
            parts = parts[3:]
        else:
            parts = parts[2:]

    if len(parts) >= 2:
        alias_keys: Set[str] = set()
        for raw_a in [
            platform_project.get("platform_project_id"),
            platform_project.get("slug"),
            platform_project.get("display_name"),
            *(platform_project.get("path_aliases") or []),
        ]:
            a_str = str(raw_a or "").strip()
            if a_str:
                alias_keys.add(a_str.lower())
                compact_a = db._compact_alias_key(a_str)
                if compact_a:
                    alias_keys.add(compact_a)

        first_seg = parts[0]
        first_low = first_seg.lower()
        first_compact = db._compact_alias_key(first_seg)
        first_stripped = db._strip_bundle_suffixes(first_seg)
        first_stripped_compact = db._compact_alias_key(first_stripped)
        if (
            first_low in alias_keys
            or (first_compact and first_compact in alias_keys)
            or (first_stripped and first_stripped.lower() in alias_keys)
            or (first_stripped_compact and first_stripped_compact in alias_keys)
        ):
            parts = parts[1:]

    return "/".join(parts)


def export_acquired_manifest(
    platform_ids: Optional[List[str]] = None,
    confirmed_only: bool = True,
    include_sha256: bool = True,
) -> Dict[str, Any]:
    """
    Exports a deterministic v1.0 acquired-files manifest from `platform_projects` and
    `platform_master_files` so Analyzer can exclude already-verified unchanged files
    during future project/platform scans.
    """
    requested_tokens: List[str] = []
    if platform_ids:
        seen_toks: Set[str] = set()
        for raw_pid in platform_ids:
            for piece in str(raw_pid or "").split(","):
                clean = piece.strip().lower()
                if clean and clean not in seen_toks:
                    seen_toks.add(clean)
                    requested_tokens.append(clean)

    with db.get_connection() as conn:
        db._ensure_platform_master_store_tables(conn)
        raw_projects = [
            db._hydrate_platform_project_row(r)
            for r in conn.execute("SELECT * FROM platform_projects ORDER BY platform_project_id ASC;").fetchall()
        ]

        if requested_tokens:
            selected_projects = [
                p for p in raw_projects
                if str(p.get("platform_project_id") or "").lower() in requested_tokens
                or str(p.get("slug") or "").lower() in requested_tokens
            ]
        else:
            selected_projects = raw_projects

        selected_projects.sort(key=lambda p: str(p.get("platform_project_id") or ""))
        selected_ids = [str(p["platform_project_id"]) for p in selected_projects]

        rows_by_platform: Dict[str, List[Dict[str, Any]]] = {pid: [] for pid in selected_ids}
        if selected_ids:
            placeholders = ",".join("?" for _ in selected_ids)
            confirmed_clause = (
                "AND (is_100pct_confirmed = 1 OR verified_100pct = 1)"
                if confirmed_only
                else ""
            )
            mf_rows = conn.execute(
                f"""
                SELECT
                    platform_project_id,
                    normalized_path,
                    full_path,
                    declared_lines,
                    declared_bytes,
                    declared_chars,
                    verified_lines,
                    verified_bytes,
                    verified_chars,
                    content_sha256,
                    is_100pct_confirmed,
                    verified_100pct,
                    confirmed_at,
                    updated_at
                FROM platform_master_files
                WHERE platform_project_id IN ({placeholders})
                  {confirmed_clause}
                ORDER BY platform_project_id ASC, normalized_path ASC;
                """,
                tuple(selected_ids),
            ).fetchall()
            for r in mf_rows:
                rd = dict(r)
                pid = str(rd.get("platform_project_id") or "")
                if pid in rows_by_platform:
                    rows_by_platform[pid].append(rd)

        # Also compute latest ingested `_map.md` scan coverage per platform project (additive `mapSummary`)
        map_summary_by_platform: Dict[str, Dict[str, Any]] = {}
        if selected_ids:
            dash_rows = db.get_platform_projects_dashboard()
            dash_by_pid = {str(d.get("platform_project_id") or ""): d for d in dash_rows}
            scan_rows_map: Dict[str, Dict[str, Any]] = {
                str(r["scan_id"]): dict(r)
                for r in conn.execute("SELECT * FROM platform_map_scans ORDER BY created_at DESC, rowid DESC;").fetchall()
            }
            audit_stats_by_scan: Dict[Tuple[str, str], Dict[str, int]] = {}
            for ar in conn.execute(
                f"""
                SELECT platform_project_id, scan_id, normalized_path, scan_lines, scan_bytes, scan_chars
                FROM platform_scan_file_audits
                WHERE platform_project_id IN ({placeholders})
                  AND scan_id IS NOT NULL AND scan_id != ''
                ORDER BY created_at DESC, rowid DESC;
                """,
                tuple(selected_ids),
            ).fetchall():
                ap_pid = str(ar["platform_project_id"] or "")
                ap_sid = str(ar["scan_id"] or "")
                np_low = str(ar["normalized_path"] or "").lower()
                st_bucket = audit_stats_by_scan.setdefault((ap_pid, ap_sid), {"_seen": set(), "files": 0, "lines": 0, "bytes": 0, "chars": 0})
                if np_low in st_bucket["_seen"]:
                    continue
                st_bucket["_seen"].add(np_low)
                st_bucket["files"] += 1
                st_bucket["lines"] += _safe_int(ar["scan_lines"], 0)
                st_bucket["bytes"] += _safe_int(ar["scan_bytes"], 0)
                st_bucket["chars"] += _safe_int(ar["scan_chars"], 0)

            for pid in selected_ids:
                d_row = dash_by_pid.get(pid) or {}
                ls = d_row.get("latest_scan_summary") or {}
                sid = str(ls.get("scan_id") or "").strip()
                if not sid:
                    continue
                sc_rec = scan_rows_map.get(sid) or {}
                a_stat = audit_stats_by_scan.get((pid, sid)) or {}
                map_total_files = _safe_int(ls.get("total_files"), 0) or _safe_int(a_stat.get("files"), 0)
                unch_skipped = _safe_int(ls.get("unchanged_skipped"), 0)
                map_summary_by_platform[pid] = {
                    "scanId": sid,
                    "bundleId": ls.get("bundle_id") or sc_rec.get("bundle_id"),
                    "bundleName": ls.get("bundle_name") or sc_rec.get("bundle_name"),
                    "mapFileName": ls.get("map_file_name") or sc_rec.get("map_file_name"),
                    "totalParts": _safe_int(sc_rec.get("total_parts"), 0),
                    "mapTotalFiles": map_total_files,
                    "mapTotalLines": _safe_int(a_stat.get("lines"), 0),
                    "mapTotalBytes": _safe_int(a_stat.get("bytes"), 0),
                    "mapTotalChars": _safe_int(a_stat.get("chars"), 0),
                    "confirmedFiles": _safe_int(d_row.get("confirmed_100pct_count"), 0),
                    "remainingFiles": max(0, map_total_files - unch_skipped),
                    "unchangedSkipped": unch_skipped,
                    "modifiedFiles": _safe_int(ls.get("modified"), 0),
                    "newFiles": _safe_int(ls.get("new"), 0),
                    "estimatedLinesSaved": _safe_int(ls.get("estimated_lines_saved"), 0),
                    "lastScanAt": ls.get("created_at") or d_row.get("last_scan_at"),
                }

    exported_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
    projects_out: Dict[str, Dict[str, Any]] = {}
    total_files = 0
    total_lines = 0
    total_bytes = 0

    for proj in selected_projects:
        pid = str(proj["platform_project_id"])
        raw_aliases = proj.get("path_aliases") or []
        aliases = [str(a).strip() for a in raw_aliases if str(a or "").strip()]

        # Deduplicate & normalize every file path to deterministic POSIX project-relative key
        candidate_files: Dict[str, Tuple[int, str, Dict[str, Any]]] = {}
        for row in rows_by_platform.get(pid, []):
            raw_norm = str(row.get("normalized_path") or "").strip()
            raw_source = raw_norm or str(row.get("full_path") or "").strip()
            rel_path = _to_manifest_relative_path(raw_source, proj)
            if not rel_path:
                continue

            is_conf_flag = 1 if (
                _safe_int(row.get("is_100pct_confirmed"), 0) == 1
                or _safe_int(row.get("verified_100pct"), 0) == 1
            ) else 0
            v_lines = _safe_int(row.get("verified_lines"), 0) or _safe_int(row.get("declared_lines"), 0)
            v_bytes = _safe_int(row.get("verified_bytes"), 0) or _safe_int(row.get("declared_bytes"), 0)
            v_chars = _safe_int(row.get("verified_chars"), 0) or _safe_int(row.get("declared_chars"), 0)

            file_entry: Dict[str, Any] = {
                "lines": v_lines,
                "bytes": v_bytes,
                "chars": v_chars,
            }
            if include_sha256:
                file_entry["sha256"] = str(row.get("content_sha256") or "")
            file_entry["confirmedAt"] = row.get("confirmed_at") or None
            if raw_norm and raw_norm != rel_path:
                file_entry["normalized_path"] = raw_norm

            sort_ts = str(row.get("updated_at") or row.get("confirmed_at") or "")
            prev = candidate_files.get(rel_path)
            if prev is None or (is_conf_flag, sort_ts) >= (prev[0], prev[1]):
                candidate_files[rel_path] = (is_conf_flag, sort_ts, file_entry)

        sorted_files: Dict[str, Dict[str, Any]] = {}
        for rel_key in sorted(candidate_files.keys()):
            entry_obj = candidate_files[rel_key][2]
            sorted_files[rel_key] = entry_obj
            total_files += 1
            total_lines += int(entry_obj.get("lines") or 0)
            total_bytes += int(entry_obj.get("bytes") or 0)

        proj_payload: Dict[str, Any] = {
            "platformId": pid,
            "displayName": str(proj.get("display_name") or pid),
            "parentProjectId": proj.get("parent_project_id"),
            "repoKind": str(proj.get("repo_kind") or "microservice"),
            "relationType": str(proj.get("relation_type") or "manual"),
            "packageName": str(proj.get("package_name") or ""),
            "aliases": aliases,
            "fileCount": len(sorted_files),
            "files": sorted_files,
        }
        if pid in map_summary_by_platform:
            proj_payload["mapSummary"] = map_summary_by_platform[pid]
        projects_out[pid] = proj_payload

    return {
        "schemaVersion": "1.0",
        "generatedBy": "Small-Fling (Rehydrate)",
        "exportedAt": exported_at,
        "confirmedOnly": bool(confirmed_only),
        "totalProjects": len(projects_out),
        "totalFiles": total_files,
        "totalLines": total_lines,
        "totalBytes": total_bytes,
        "projects": projects_out,
    }


def _dedupe_codescan_entries(entries: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Deduplicates `codescan_index` entries by normalized path while preserving file order."""
    out: List[Dict[str, Any]] = []
    seen: Set[str] = set()
    for e in entries or []:
        if not isinstance(e, dict):
            continue
        raw_p = str(e.get("path") or e.get("normalized_path") or "").strip()
        if not raw_p:
            continue
        key = _norm_vfs_key(raw_p)
        if not key or key in seen:
            continue
        seen.add(key)
        out.append(dict(e))
    return out


def _recover_missing_part_entries_from_bundle_md(
    bundle_id: str,
    bundle_name: str,
    existing_part_numbers: Set[int],
    total_parts: int,
) -> List[Dict[str, Any]]:
    """
    Recovers metadata for any missing part number (e.g. a skipped large single-file part
    whose `projects` row was removed) from exported bundle markdown files under
    `<repo_root>/storage/bundles/<bundle_id>/*_part<N>.md`.
    """
    if total_parts <= 1 or len(existing_part_numbers) >= total_parts:
        return []

    from dag_nodes.markdown_tag_parser_node import (
        CODESCAN_START_RESILIENT_RE,
        parse_codescan_start_attributes,
    )

    repo_root = Path(__file__).resolve().parents[2]
    candidate_dirs = [
        repo_root / "storage" / "bundles" / bundle_id,
        Path(__file__).resolve().parents[1] / "storage" / "bundles" / bundle_id,
    ]
    recovered_parts: List[Dict[str, Any]] = []

    for pno in range(1, total_parts + 1):
        if pno in existing_part_numbers:
            continue
        found_md: Optional[Path] = None
        for cdir in candidate_dirs:
            if not cdir.is_dir():
                continue
            matches = sorted(cdir.glob(f"*_part{pno}.md"))
            if matches:
                found_md = matches[0]
                break
        if found_md is None:
            continue

        entries: List[Dict[str, Any]] = []
        try:
            text = found_md.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue

        fnum = 0
        for raw_ln in text.splitlines():
            if not CODESCAN_START_RESILIENT_RE.match(raw_ln):
                continue
            attrs = parse_codescan_start_attributes(raw_ln)
            fp = str(attrs.get("path") or "").strip()
            if not fp:
                continue
            fnum += 1
            ext = str(attrs.get("type") or Path(fp.replace("\\", "/")).suffix or "").strip().lower()
            if ext and not ext.startswith("."):
                ext = "." + ext
            decl_lines = _safe_int(attrs.get("lines"), 0)
            decl_bytes = _safe_int(attrs.get("size"), 0)
            decl_chars = _safe_int(attrs.get("chars"), 0)
            s_ln = _safe_int(attrs.get("start_line") or attrs.get("startLine"), 0)
            e_ln = _safe_int(attrs.get("end_line") or attrs.get("endLine"), 0)
            entries.append({
                "file_number": fnum,
                "path": fp,
                "normalized_path": db._normalize_platform_rel_path(fp),
                "short_name": Path(fp.replace("\\", "/")).name,
                "start_line": s_ln,
                "end_line": e_ln,
                "lines": decl_lines,
                "size": decl_bytes,
                "bytes": decl_bytes,
                "chars": decl_chars,
                "type": ext,
                "source": "recovered_bundle_md",
            })

        if entries:
            recovered_parts.append({
                "part_number": pno,
                "project_id": "",
                "file_name": found_md.name,
                "files_in_part": len(entries),
                "declared_lines": sum(_safe_int(e.get("lines"), 0) for e in entries),
                "declared_bytes": sum(_safe_int(e.get("bytes") or e.get("size"), 0) for e in entries),
                "declared_chars": sum(_safe_int(e.get("chars"), 0) for e in entries),
                "codescan_index": _dedupe_codescan_entries(entries),
            })

    return recovered_parts


def _extract_ast_error_keys(ast_result: Dict[str, Any]) -> Set[str]:
    err_keys: Set[str] = set()
    for d in (ast_result.get("diagnostics") or []):
        if not isinstance(d, dict):
            continue
        if str(d.get("diagnostic_type") or "syntactic").lower() == "semantic":
            continue
        if str(d.get("category") or "error").lower() in ("warning", "suggestion", "message"):
            continue
        p = _norm_vfs_key(str(d.get("normalized_path") or d.get("file") or d.get("file_path") or ""))
        if p:
            err_keys.add(p)
    for fp, st in (ast_result.get("file_statuses") or {}).items():
        if isinstance(st, dict) and (_safe_int(st.get("errors_count"), 0) > 0 or st.get("compilable") is False):
            p = _norm_vfs_key(str(fp))
            if p:
                err_keys.add(p)
    return err_keys


def sync_existing_bundles_to_master_registry(
    bundle_ids: Optional[List[str]] = None,
    *,
    run_ast_validation: bool = True,
    run_hierarchy_discovery: bool = True,
) -> Dict[str, Any]:
    """
    Backfills & synchronizes existing captured bundles (their `_map.md` / `map.json` content,
    deduplicated `codescan_index`, and 100%-attribute-verified + AST-clean files from
    `document_lines` and `vfs_files`) into the persistent Platform Master Registry:
      1. Promotes every 100%-confirmed, AST-clean file into `platform_master_files` and
         materializes its verified copy to `server/storage/data/master_repo/<platform_id>/...`.
      2. Ingests each bundle's full map inventory into `platform_map_scans`,
         `platform_map_scan_parts`, and `platform_scan_file_audits` (classifying confirmed
         files as `unchanged_master_match` / `auto_skipped=1` and unconfirmed files as `new`
         without clobbering `verification_status` on already-captured part rows).
      3. Repairs stale `projects` part counts (`declared_files_in_part`, `total_project_files`),
         cleans duplicate `codescan_index` entries, and refreshes `bundle_maps/*_map.json`
         `project_id` links + `master_diff_summary`.
      4. Optionally runs `platform_hierarchy_service.discover_platform_hierarchy_from_sources()`
         so the `DIXUI`-rooted architecture tree reflects newly confirmed repositories.
    """
    from dag_nodes.markdown_tag_parser_node import verify_codescan_file_markers_and_metrics
    from services.bundle_map_parser import get_bundle_maps_dir

    requested_bids: Optional[Set[str]] = None
    if bundle_ids:
        requested_bids = {str(b).strip().lower() for b in bundle_ids if str(b or "").strip()}

    with db.get_connection() as conn:
        db._ensure_platform_master_store_tables(conn)
        proj_rows = [
            dict(r)
            for r in conn.execute(
                """
                SELECT *
                FROM projects
                WHERE bundle_id IS NOT NULL AND bundle_id != ''
                ORDER BY bundle_id ASC, part_number ASC, id ASC;
                """
            ).fetchall()
        ]

    bundles_map: Dict[str, List[Dict[str, Any]]] = {}
    for pr in proj_rows:
        bid = str(pr.get("bundle_id") or "").strip()
        if not bid:
            continue
        if requested_bids is not None and bid.lower() not in requested_bids:
            continue
        bundles_map.setdefault(bid, []).append(pr)

    maps_dir = get_bundle_maps_dir()
    bundle_reports: List[Dict[str, Any]] = []
    total_promoted = 0
    total_map_files_ingested = 0

    for bid in sorted(bundles_map.keys()):
        part_rows = bundles_map[bid]
        bundle_name = str(
            next((r.get("bundle_name") for r in part_rows if r.get("bundle_name")), "")
            or next((r.get("name") for r in part_rows if r.get("name")), bid)
        ).strip()

        # Load persisted `bundle_maps/<bundle_id>_map.json` if available
        snap_path = maps_dir / f"{re.sub(r'[^a-zA-Z0-9_.-]+', '_', bid)}_map.json"
        snap_data: Optional[Dict[str, Any]] = None
        if snap_path.is_file():
            try:
                loaded = json.loads(snap_path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    snap_data = loaded
            except Exception:
                snap_data = None

        snap_parts_by_pno: Dict[int, Dict[str, Any]] = {}
        if isinstance(snap_data, dict):
            for sp in (snap_data.get("parts") or []):
                if isinstance(sp, dict):
                    pno_s = _safe_int(sp.get("part_number"), 0)
                    if pno_s > 0:
                        snap_parts_by_pno[pno_s] = sp

        map_file_name = str((snap_data or {}).get("map_file_name") or "").strip()
        map_end_line = _safe_int((snap_data or {}).get("map_end_line"), 0)
        map_frames_captured = _safe_int((snap_data or {}).get("map_frames_captured"), 0)
        declared_total_parts = max(
            _safe_int((snap_data or {}).get("total_parts"), 0),
            max((_safe_int(r.get("total_parts"), 1) for r in part_rows), default=1),
            len(part_rows),
        )

        # Build clean per-part map records + link snapshot parts to SQLite project IDs
        hydrated_parts_by_pno: Dict[int, Dict[str, Any]] = {}
        part_project_ids: List[str] = []
        stored_candidates_100: Dict[str, Dict[str, Any]] = {}
        fresh_candidates_100: Dict[str, Dict[str, Any]] = {}

        with db.get_connection() as conn:
            for pr in part_rows:
                pid = str(pr["id"])
                part_project_ids.append(pid)
                pno = _safe_int(pr.get("part_number"), 1)
                sp = snap_parts_by_pno.get(pno) or {}

                # Prefer snapshot codescan_index when complete; fall back to deduplicated DB index
                snap_ci = _dedupe_codescan_entries(sp.get("codescan_index") or [])
                db_ci_raw = db._safe_json_loads(pr.get("codescan_index_json"), [])
                db_ci = _dedupe_codescan_entries(db_ci_raw if isinstance(db_ci_raw, list) else [])
                eff_ci = snap_ci if (snap_ci and len(snap_ci) >= len(db_ci)) else (db_ci or snap_ci)

                # Clean duplicate codescan_index entries on SQLite project row if DB had dupes
                if isinstance(db_ci_raw, list) and len(db_ci_raw) > len(eff_ci) and eff_ci:
                    try:
                        db.update_project_codescan_index(pid, eff_ci, merge=False)
                    except Exception:
                        pass

                part_hdr = db._safe_json_loads(pr.get("part_header_json"), {})
                if not map_file_name and isinstance(part_hdr, dict) and part_hdr.get("map_file_name"):
                    map_file_name = str(part_hdr["map_file_name"]).strip()
                if map_frames_captured <= 0 and isinstance(part_hdr, dict) and part_hdr.get("map_frames_captured"):
                    map_frames_captured = _safe_int(part_hdr.get("map_frames_captured"), 0)

                decl_lines = _safe_int(sp.get("declared_lines") or pr.get("declared_part_lines"), 0) or sum(
                    _safe_int(e.get("lines"), 0) for e in eff_ci
                )
                decl_bytes = _safe_int(sp.get("declared_bytes") or sp.get("part_file_bytes") or pr.get("declared_part_size_bytes"), 0) or sum(
                    _safe_int(e.get("bytes") or e.get("size"), 0) for e in eff_ci
                )
                decl_chars = _safe_int(sp.get("declared_chars") or pr.get("declared_part_chars"), 0) or sum(
                    _safe_int(e.get("chars"), 0) for e in eff_ci
                )
                part_file_name = str(pr.get("part_file_name") or sp.get("file_name") or f"{bundle_name}_part{pno}.md")

                hydrated_parts_by_pno[pno] = {
                    "part_number": pno,
                    "project_id": pid,
                    "file_name": part_file_name,
                    "files_in_part": len(eff_ci),
                    "declared_lines": decl_lines,
                    "declared_bytes": decl_bytes,
                    "declared_chars": decl_chars,
                    "codescan_index": eff_ci,
                }

                # Collect stored 100%-attribute-verified VFS candidates
                for vr in conn.execute("SELECT * FROM vfs_files WHERE project_id = ?;", (pid,)).fetchall():
                    meta = db._safe_json_loads(vr["metadata_json"], {})
                    vf = dict(meta) if isinstance(meta, dict) else {}
                    vf.update({
                        "project_id": pid,
                        "part_project_id": pid,
                        "part_number": pno,
                        "path": vr["path"],
                        "normalized_path": vr["normalized_path"],
                        "ext": vr["ext"],
                        "content": vr["content"],
                        "tag_status": vr["tag_status"],
                        "expected_lines": vr["expected_lines"] or vf.get("expected_lines") or 0,
                        "actual_lines": vr["actual_lines"] or vf.get("actual_lines") or 0,
                        "expected_chars": vr["expected_chars"] or vf.get("expected_chars") or 0,
                        "actual_chars": vr["actual_chars"] or vf.get("actual_chars") or 0,
                    })
                    if (
                        vf.get("markers_paired")
                        and vf.get("lines_matches")
                        and vf.get("size_matches")
                        and vf.get("chars_matches")
                    ):
                        nk = _norm_vfs_key(str(vf.get("normalized_path") or vf.get("path") or ""))
                        if nk:
                            stored_candidates_100[nk] = vf

                # Also freshly parse `document_lines` against the deduplicated `codescan_index`
                dl_rows = conn.execute(
                    "SELECT line_number, line_text FROM document_lines WHERE project_id = ? ORDER BY line_number ASC;",
                    (pid,),
                ).fetchall()
                if dl_rows and eff_ci:
                    dl_map = {int(r["line_number"]): str(r["line_text"] or "") for r in dl_rows}
                    max_ln = max(dl_map.keys())
                    md_lines = [dl_map.get(i, "") for i in range(1, max_ln + 1)]
                    try:
                        parsed = verify_codescan_file_markers_and_metrics(md_lines, eff_ci)
                        for vf in (parsed.get("vfs_files") or []):
                            if (
                                isinstance(vf, dict)
                                and vf.get("markers_paired")
                                and vf.get("lines_matches")
                                and vf.get("size_matches")
                                and vf.get("chars_matches")
                            ):
                                vf_cp = dict(vf)
                                vf_cp["project_id"] = pid
                                vf_cp["part_project_id"] = pid
                                vf_cp["part_number"] = pno
                                nk = _norm_vfs_key(str(vf_cp.get("normalized_path") or vf_cp.get("path") or ""))
                                if nk:
                                    fresh_candidates_100[nk] = vf_cp
                    except Exception:
                        pass

        # Include any parts present in snapshot or recovered bundle markdown that are missing from `projects`
        for pno_s, sp in snap_parts_by_pno.items():
            if pno_s not in hydrated_parts_by_pno:
                s_ci = _dedupe_codescan_entries(sp.get("codescan_index") or [])
                hydrated_parts_by_pno[pno_s] = {
                    "part_number": pno_s,
                    "project_id": str(sp.get("project_id") or ""),
                    "file_name": str(sp.get("file_name") or f"{bundle_name}_part{pno_s}.md"),
                    "files_in_part": len(s_ci),
                    "declared_lines": _safe_int(sp.get("declared_lines"), 0) or sum(_safe_int(e.get("lines"), 0) for e in s_ci),
                    "declared_bytes": _safe_int(sp.get("declared_bytes"), 0) or sum(_safe_int(e.get("bytes") or e.get("size"), 0) for e in s_ci),
                    "declared_chars": _safe_int(sp.get("declared_chars"), 0) or sum(_safe_int(e.get("chars"), 0) for e in s_ci),
                    "codescan_index": s_ci,
                }

        for rec_pt in _recover_missing_part_entries_from_bundle_md(
            bid,
            bundle_name,
            set(hydrated_parts_by_pno.keys()),
            declared_total_parts,
        ):
            pno_r = _safe_int(rec_pt.get("part_number"), 0)
            if pno_r > 0 and pno_r not in hydrated_parts_by_pno:
                hydrated_parts_by_pno[pno_r] = rec_pt

        hydrated_parts = [hydrated_parts_by_pno[k] for k in sorted(hydrated_parts_by_pno.keys())]
        bundle_total_files = sum(len(pt.get("codescan_index") or []) for pt in hydrated_parts)
        if not map_file_name:
            map_file_name = f"{bundle_name}_map.md"

        # Repair stale `declared_files_in_part=0` or `total_project_files=0` on SQLite `projects`
        with db.get_connection() as conn:
            for pt in hydrated_parts:
                p_pid = str(pt.get("project_id") or "").strip()
                if not p_pid:
                    continue
                f_cnt = len(pt.get("codescan_index") or [])
                if f_cnt > 0:
                    conn.execute(
                        """
                        UPDATE projects
                        SET declared_files_in_part = CASE WHEN COALESCE(declared_files_in_part, 0) = 0 THEN ? ELSE declared_files_in_part END,
                            total_project_files = CASE WHEN COALESCE(total_project_files, 0) = 0 THEN ? ELSE total_project_files END
                        WHERE id = ?;
                        """,
                        (f_cnt, bundle_total_files, p_pid),
                    )
            conn.commit()

        # AST-validate both fresh and stored 100%-attribute candidates and pick the AST-clean winner per file
        fresh_errs: Set[str] = set()
        stored_errs: Set[str] = set()
        if run_ast_validation:
            try:
                from dag_nodes.ast_compiler_validator_node import _ts_worker_client
                if fresh_candidates_100:
                    fresh_errs = _extract_ast_error_keys(
                        _ts_worker_client.validate_files_sync(list(fresh_candidates_100.values()), syntactic_only=True)
                    )
                if stored_candidates_100:
                    stored_errs = _extract_ast_error_keys(
                        _ts_worker_client.validate_files_sync(list(stored_candidates_100.values()), syntactic_only=True)
                    )
            except Exception:
                pass

        selected_clean_vfs: List[Dict[str, Any]] = []
        chosen_keys: Set[str] = set()
        for nk, vf in fresh_candidates_100.items():
            if nk not in fresh_errs:
                selected_clean_vfs.append(vf)
                chosen_keys.add(nk)
        for nk, vf in stored_candidates_100.items():
            if nk not in chosen_keys and nk not in stored_errs:
                selected_clean_vfs.append(vf)
                chosen_keys.add(nk)

        # Promote all 100%-confirmed, AST-clean files into `platform_master_files` & `master_repo/`
        promo_res = promote_verified_files_to_master(
            selected_clean_vfs,
            project_id=part_project_ids[-1] if part_project_ids else "",
            bundle_id=bid,
            bundle_name=bundle_name,
            diagnostics=[],
            file_statuses={},
            require_ast_checked=True,
            part_project_ids=part_project_ids,
        )
        total_promoted += int(promo_res.get("promoted_count") or 0)

        # Ingest the bundle's full map inventory & classify every map file against the updated master store
        ingest_res = ingest_map_scan_and_classify(
            bundle_id=bid,
            bundle_name=bundle_name,
            map_file_name=map_file_name,
            hydrated_parts=hydrated_parts,
            map_end_line=map_end_line,
            map_frames_captured=map_frames_captured,
            persist_to_sqlite=True,
            sync_state=False,
            update_project_skip_flags=False,
        )
        mds = ingest_res.get("master_diff_summary") or {}
        total_map_files_ingested += int(mds.get("total_files") or 0)

        # Keep existing `bundle_maps/<bundle_id>_map.json` snapshot in sync with `project_id`s and `master_diff_summary`
        if isinstance(snap_data, dict) and snap_path.is_file():
            try:
                pid_by_pno = {
                    _safe_int(pt.get("part_number"), 0): str(pt.get("project_id") or "")
                    for pt in hydrated_parts
                }
                for sp in (snap_data.get("parts") or []):
                    if isinstance(sp, dict):
                        pno_s = _safe_int(sp.get("part_number"), 0)
                        if pno_s in pid_by_pno and pid_by_pno[pno_s] and not sp.get("project_id"):
                            sp["project_id"] = pid_by_pno[pno_s]
                snap_data["master_diff_summary"] = mds
                snap_path.write_text(json.dumps(snap_data, indent=2, ensure_ascii=False), encoding="utf-8")
            except Exception:
                pass

        bundle_reports.append({
            "bundle_id": bid,
            "bundle_name": bundle_name,
            "map_file_name": map_file_name,
            "scan_id": ingest_res.get("scan_id"),
            "parts_count": len(hydrated_parts),
            "map_total_files": int(mds.get("total_files") or 0),
            "promoted_count": int(promo_res.get("promoted_count") or 0),
            "unchanged_master_matched": int(mds.get("unchanged_skipped") or 0),
            "modified_count": int(mds.get("modified") or 0),
            "remaining_new_count": int(mds.get("new") or 0),
            "unconfirmed_master_count": int(mds.get("unconfirmed_master") or 0),
            "estimated_lines_saved": int(mds.get("estimated_lines_saved") or 0),
            "platform_project_ids": list(mds.get("platform_project_ids") or []),
            "audit_rows_written": int(ingest_res.get("audit_rows_written") or 0),
        })

    hierarchy_discovery: Optional[Dict[str, Any]] = None
    if run_hierarchy_discovery:
        try:
            from services import platform_hierarchy_service as phs
            hierarchy_discovery = phs.discover_platform_hierarchy_from_sources()
        except Exception:
            hierarchy_discovery = None

    manifest_preview = export_acquired_manifest(confirmed_only=True, include_sha256=False)

    return {
        "bundles_synced": len(bundle_reports),
        "total_promoted": total_promoted,
        "total_map_files_ingested": total_map_files_ingested,
        "bundles": bundle_reports,
        "manifest_summary": {
            "totalProjects": manifest_preview["totalProjects"],
            "totalFiles": manifest_preview["totalFiles"],
            "totalLines": manifest_preview["totalLines"],
            "totalBytes": manifest_preview["totalBytes"],
            "exportedAt": manifest_preview["exportedAt"],
        },
        "hierarchy_discovered_count": int((hierarchy_discovery or {}).get("created_count") or 0),
    }
