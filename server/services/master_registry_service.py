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
            if part_pid and updated_idx:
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

        projects_out[pid] = {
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
