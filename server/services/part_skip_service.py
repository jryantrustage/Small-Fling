"""
Data-Driven File Skip Planner & Persistence Service (`server/services/part_skip_service.py`).

Uses consolidated `_map.md` `codescan_index` attributes (`path`, `start_line`, `end_line`,
`lines`, `chars`, `size`) to:
  1. Persist per-file `skipped` flags across SQLite `projects.codescan_index_json`,
     in-memory `state.multipart_bundle_state["predetermined_parts"]`,
     `state.latest_telemetry`, and on-disk `bundle_maps/*_map.json` snapshots.
  2. Compute exact skipped line ranges (`[start_line, end_line]`) excised from 0-gap
     capture & OCR coverage checks.
  3. Determine the exact next non-skipped file's start line (or part EOF completion when
     all remaining files in the part are skipped) so the G3 capture loop jumps directly
     to the next file's `CODESCAN_FILE_START` marker and continues seamlessly.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import db
from services import state


def normalize_skip_file_path(raw: Any) -> str:
    s = str(raw or "").strip().replace("\\", "/")
    while s.startswith("./"):
        s = s[2:]
    return s.lstrip("/").lower()


def _entry_matches_target(
    entry: Dict[str, Any],
    *,
    norm_path: str = "",
    file_number: int = 0,
) -> bool:
    if not isinstance(entry, dict):
        return False
    if norm_path:
        for cand in (entry.get("normalized_path"), entry.get("path"), entry.get("short_name"), entry.get("name")):
            c_norm = normalize_skip_file_path(cand)
            if c_norm and (c_norm == norm_path or c_norm.endswith(f"/{norm_path}") or norm_path.endswith(f"/{c_norm}")):
                return True
    if file_number > 0 and int(entry.get("file_number") or 0) == file_number:
        return True
    return False


def get_effective_codescan_index(
    project: Optional[Dict[str, Any]] = None,
    codescan_index: Optional[List[Dict[str, Any]]] = None,
) -> List[Dict[str, Any]]:
    """
    Returns ordered file entries from `codescan_index` (or synthesizes them from
    `directory_structure.file_ranges` if `codescan_index` is empty).
    """
    raw: List[Dict[str, Any]] = []
    if isinstance(codescan_index, list) and codescan_index:
        raw = [dict(e) for e in codescan_index if isinstance(e, dict)]
    elif isinstance(project, dict):
        proj_idx = project.get("codescan_index")
        if isinstance(proj_idx, list) and proj_idx:
            raw = [dict(e) for e in proj_idx if isinstance(e, dict)]
        else:
            ds = project.get("directory_structure")
            frs = ds.get("file_ranges") if isinstance(ds, dict) else None
            if isinstance(frs, list) and frs:
                for i, fr in enumerate(frs, start=1):
                    if not isinstance(fr, dict):
                        continue
                    raw.append({
                        "file_number": int(fr.get("file_number") or i),
                        "path": str(fr.get("path") or fr.get("short_name") or ""),
                        "normalized_path": str(fr.get("normalized_path") or fr.get("path") or fr.get("short_name") or ""),
                        "short_name": str(fr.get("short_name") or fr.get("path") or ""),
                        "start_line": int(fr.get("start_line") or 0),
                        "end_line": int(fr.get("end_line") or 0),
                        "lines": int(fr.get("lines") or 0),
                        "size": int(fr.get("size") or 0),
                        "chars": int(fr.get("chars") or 0),
                        "skipped": bool(fr.get("skipped", False) or fr.get("auto_skipped", False) or fr.get("auto_skipped_master", False)),
                        "auto_skipped": bool(fr.get("auto_skipped", False)),
                        "auto_skipped_master": bool(fr.get("auto_skipped_master", False)),
                        "master_file_id": fr.get("master_file_id"),
                        "skip_reason": str(fr.get("skip_reason") or ""),
                        "change_status": str(fr.get("change_status") or ""),
                    })

    return sorted(
        raw,
        key=lambda e: (
            int(e.get("start_line") or e.get("startLine") or 0) or 9999999,
            int(e.get("file_number") or 0) or 9999999,
            str(e.get("path") or ""),
        ),
    )


def _entry_bounds(entry: Dict[str, Any]) -> Tuple[int, int]:
    s_ln = int(entry.get("start_line") or entry.get("startLine") or entry.get("dir_start_line") or 0)
    e_ln = int(entry.get("end_line") or entry.get("endLine") or entry.get("dir_end_line") or 0)
    if s_ln > 0 and e_ln < s_ln:
        decl_l = int(entry.get("lines") or 0)
        e_ln = s_ln + max(0, decl_l) if decl_l > 0 else s_ln
    return s_ln, e_ln


def is_file_entry_skipped(entry: Any) -> bool:
    if not isinstance(entry, dict):
        return False
    return (
        bool(entry.get("skipped"))
        or bool(entry.get("auto_skipped"))
        or bool(entry.get("auto_skipped_master"))
        or str(entry.get("verification_status") or "").lower() == "skipped"
    )


def is_entire_part_skipped(
    project: Optional[Dict[str, Any]] = None,
    codescan_index: Optional[List[Dict[str, Any]]] = None,
) -> bool:
    entries = get_effective_codescan_index(project=project, codescan_index=codescan_index)
    return bool(entries) and all(is_file_entry_skipped(e) for e in entries)


def get_skipped_file_paths(
    project: Optional[Dict[str, Any]] = None,
    codescan_index: Optional[List[Dict[str, Any]]] = None,
) -> List[str]:
    entries = get_effective_codescan_index(project=project, codescan_index=codescan_index)
    out: List[str] = []
    for e in entries:
        if is_file_entry_skipped(e):
            p = str(e.get("normalized_path") or e.get("path") or e.get("short_name") or "").strip()
            if p:
                out.append(p)
    return out


def extract_skipped_line_ranges(
    project: Optional[Dict[str, Any]] = None,
    *,
    codescan_index: Optional[List[Dict[str, Any]]] = None,
    target_total_lines: int = 0,
) -> List[Tuple[int, int]]:
    r"""
    Computes merged inclusive `[start_line, end_line]` ranges for all skipped files in a part.
    Includes the 1-3 line markdown header/blank preamble immediately above a skipped file's
    `start_line` (e.g. `### 1. \`file\`` on lines 1..2 when File 1 starts at line 3) and
    extends to `target_total_lines` when no non-skipped files follow after the last skipped file.
    """
    entries = get_effective_codescan_index(project=project, codescan_index=codescan_index)
    if not entries:
        return []

    eff_target = int(target_total_lines or 0)
    if eff_target <= 0 and isinstance(project, dict):
        part_hdr = project.get("part_header") if isinstance(project.get("part_header"), dict) else {}
        eff_target = int(
            project.get("target_total_lines")
            or part_hdr.get("expected_markdown_lines")
            or project.get("declared_part_lines")
            or 0
        )

    raw_ranges: List[Tuple[int, int]] = []
    n = len(entries)
    for idx, entry in enumerate(entries):
        if not is_file_entry_skipped(entry):
            continue
        s_ln, e_ln = _entry_bounds(entry)
        if s_ln <= 0 and eff_target > 0 and n == 1:
            s_ln, e_ln = 1, eff_target
        if s_ln <= 0 or e_ln < s_ln:
            continue

        # Excuse markdown preamble lines before the first file (e.g., lines 1..start_line-1 when File 1 is skipped)
        if idx == 0:
            lo = 1 if s_ln <= 15 else max(1, s_ln - 2)
        else:
            prev_s, prev_e = _entry_bounds(entries[idx - 1])
            if prev_e > 0 and s_ln > prev_e:
                lo = prev_e + 1
            else:
                lo = max(1, s_ln - 2)

        # Find whether any non-skipped file exists after this entry
        next_non_skipped = None
        for j in range(idx + 1, n):
            if not is_file_entry_skipped(entries[j]):
                next_non_skipped = entries[j]
                break

        if next_non_skipped is None:
            hi = max(e_ln, eff_target) if eff_target > 0 else e_ln
        else:
            next_s, _ = _entry_bounds(next_non_skipped)
            if idx + 1 < n and is_file_entry_skipped(entries[idx + 1]):
                next_adj_s, _ = _entry_bounds(entries[idx + 1])
                hi = max(e_ln, next_adj_s - 1) if next_adj_s > e_ln else e_ln
            else:
                # Leave the next non-skipped file's heading (`### N.` ~2 lines before its `start_line`) intact
                hi = min(e_ln, max(lo, next_s - 1)) if next_s > 0 else e_ln

        raw_ranges.append((max(1, lo), max(lo, hi)))

    if not raw_ranges:
        return []

    raw_ranges.sort(key=lambda r: (r[0], r[1]))
    merged: List[Tuple[int, int]] = [raw_ranges[0]]
    for lo, hi in raw_ranges[1:]:
        p_lo, p_hi = merged[-1]
        if lo <= p_hi + 2:
            merged[-1] = (p_lo, max(p_hi, hi))
        else:
            merged.append((lo, hi))
    return merged


def expand_skipped_lines_set(skipped_ranges: Optional[List[Tuple[int, int]]]) -> Set[int]:
    out: Set[int] = set()
    for lo, hi in (skipped_ranges or []):
        if int(lo) > 0 and int(hi) >= int(lo):
            out.update(range(int(lo), int(hi) + 1))
    return out


def resolve_active_file_for_line(
    line_number: int,
    *,
    project: Optional[Dict[str, Any]] = None,
    codescan_index: Optional[List[Dict[str, Any]]] = None,
) -> Optional[Dict[str, Any]]:
    r"""
    Resolves the exact `_map.md` `codescan_index` entry covering `line_number`
    (with a small 2-line pre-header tolerance for `### N. \`path\`` lines immediately
    before `CODESCAN_FILE_START`).
    """
    ln = int(line_number or 0)
    if ln <= 0:
        return None
    entries = get_effective_codescan_index(project=project, codescan_index=codescan_index)
    if not entries:
        return None

    best_nearest: Optional[Dict[str, Any]] = None
    for idx, e in enumerate(entries):
        s_ln, e_ln = _entry_bounds(e)
        if s_ln <= 0:
            continue
        prev_e = _entry_bounds(entries[idx - 1])[1] if idx > 0 else 0
        eff_lo = (prev_e + 1) if (prev_e > 0 and s_ln - prev_e <= 4) else max(1, s_ln - 2)
        if eff_lo <= ln <= e_ln:
            return e
        if s_ln <= ln:
            best_nearest = e
    return best_nearest


def plan_skip_jump_from_line(
    current_or_next_line: int,
    *,
    project: Optional[Dict[str, Any]] = None,
    codescan_index: Optional[List[Dict[str, Any]]] = None,
    target_total_lines: int = 0,
) -> Optional[Dict[str, Any]]:
    """
    Determines whether `current_or_next_line` enters or sits inside a file flagged `skipped=True`.
    If so, inspects `_map.md` file markers (`start_line`, `end_line`) to compute either:
      - `action == "jump_to_next_file"`: exact `next_start_line` where the next non-skipped
        file begins (preserving its `### N.` heading and `<!-- CODESCAN_FILE_START ... -->` marker), OR
      - `action == "finish_part_eof"`: all remaining files in this part are skipped, so capture
        can complete this part immediately and advance to the next part!
    """
    ln = max(1, int(current_or_next_line or 1))
    entries = get_effective_codescan_index(project=project, codescan_index=codescan_index)
    if not entries:
        return None

    eff_target = int(target_total_lines or 0)
    if eff_target <= 0 and isinstance(project, dict):
        part_hdr = project.get("part_header") if isinstance(project.get("part_header"), dict) else {}
        eff_target = int(
            project.get("target_total_lines")
            or part_hdr.get("expected_markdown_lines")
            or project.get("declared_part_lines")
            or 0
        )

    matched_idx = -1
    for idx, entry in enumerate(entries):
        if not is_file_entry_skipped(entry):
            continue
        s_ln, e_ln = _entry_bounds(entry)
        if s_ln <= 0 and len(entries) == 1 and eff_target > 0:
            s_ln, e_ln = 1, eff_target
        if s_ln <= 0 or e_ln < s_ln:
            continue
        if idx == 0:
            lo = 1 if s_ln <= 15 else max(1, s_ln - 2)
        else:
            prev_e = _entry_bounds(entries[idx - 1])[1]
            lo = (prev_e + 1) if (prev_e > 0 and s_ln > prev_e) else max(1, s_ln - 2)
        if lo <= ln <= e_ln:
            matched_idx = idx
            break

    if matched_idx < 0:
        return None

    # Gather contiguous skipped files starting at `matched_idx`
    skipped_block: List[Dict[str, Any]] = []
    block_lo = 1 if matched_idx == 0 and _entry_bounds(entries[0])[0] <= 15 else max(1, _entry_bounds(entries[matched_idx])[0] - 2)
    if matched_idx > 0:
        prev_e = _entry_bounds(entries[matched_idx - 1])[1]
        if prev_e > 0:
            block_lo = prev_e + 1
    block_hi = _entry_bounds(entries[matched_idx])[1]
    next_non_skipped: Optional[Dict[str, Any]] = None

    for j in range(matched_idx, len(entries)):
        ej = entries[j]
        if is_file_entry_skipped(ej):
            skipped_block.append(ej)
            _, ej_end = _entry_bounds(ej)
            if ej_end > block_hi:
                block_hi = ej_end
        else:
            next_non_skipped = ej
            break

    max_skipped_chars = max((int(e.get("chars") or e.get("size") or 0) for e in skipped_block), default=0)
    skipped_names = [
        str(e.get("short_name") or Path(str(e.get("path") or "file")).name)
        for e in skipped_block
    ]

    if next_non_skipped is None:
        final_hi = max(block_hi, eff_target) if eff_target > 0 else block_hi
        return {
            "should_skip": True,
            "action": "finish_part_eof",
            "skipped_files": skipped_block,
            "skipped_names": skipped_names,
            "skip_start_line": max(1, block_lo),
            "skip_end_line": max(block_lo, final_hi),
            "max_skipped_chars": max_skipped_chars,
            "next_file": None,
            "next_start_line": 0,
            "next_file_marker_start_line": 0,
            "all_remaining_skipped": True,
        }

    next_marker_start, next_marker_end = _entry_bounds(next_non_skipped)
    # Land right on the heading / start tag of the next non-skipped file (never before skipped block_hi + 1)
    next_target = max(block_hi + 1, next_marker_start - 2) if next_marker_start > 2 else max(block_hi + 1, next_marker_start)
    if next_marker_start > 0 and next_target > next_marker_start:
        next_target = next_marker_start

    return {
        "should_skip": True,
        "action": "jump_to_next_file",
        "skipped_files": skipped_block,
        "skipped_names": skipped_names,
        "skip_start_line": max(1, block_lo),
        "skip_end_line": max(block_lo, min(block_hi, next_target - 1) if next_target > block_lo else block_hi),
        "max_skipped_chars": max_skipped_chars,
        "next_file": next_non_skipped,
        "next_file_name": str(next_non_skipped.get("short_name") or Path(str(next_non_skipped.get("path") or "file")).name),
        "next_start_line": next_target,
        "next_file_marker_start_line": next_marker_start,
        "next_file_end_line": next_marker_end,
        "all_remaining_skipped": False,
    }


def _compute_index_summary(entries: List[Dict[str, Any]]) -> Dict[str, Any]:
    matched = sum(1 for e in entries if isinstance(e, dict) and not is_file_entry_skipped(e) and e.get("verification_status") == "matched")
    mismatch = sum(1 for e in entries if isinstance(e, dict) and not is_file_entry_skipped(e) and e.get("verification_status") == "mismatch")
    skipped = sum(1 for e in entries if isinstance(e, dict) and is_file_entry_skipped(e))
    pending = max(0, len(entries) - matched - mismatch - skipped)
    return {
        "total": len(entries),
        "matched": matched,
        "mismatch": mismatch,
        "skipped": skipped,
        "pending": pending,
        "has_index": len(entries) > 0,
    }


def _apply_skip_flag_to_entry_list(
    entries: List[Dict[str, Any]],
    *,
    norm_path: str,
    file_number: int,
    skipped: bool,
    reason: str = "",
) -> Tuple[List[Dict[str, Any]], Optional[Dict[str, Any]]]:
    updated_list: List[Dict[str, Any]] = []
    matched_entry: Optional[Dict[str, Any]] = None
    now_iso = datetime.now().isoformat()
    for item in entries:
        if not isinstance(item, dict):
            continue
        cp = dict(item)
        if _entry_matches_target(cp, norm_path=norm_path, file_number=file_number):
            cp["skipped"] = bool(skipped)
            if skipped:
                cp["skip_reason"] = reason or cp.get("skip_reason") or "Flagged to skip by user"
                cp["skipped_at"] = now_iso
                if str(cp.get("verification_status") or "").lower() not in ("matched",):
                    cp["pre_skip_verification_status"] = str(cp.get("verification_status") or "pending")
                cp["verification_status"] = "skipped"
            else:
                cp["skip_reason"] = ""
                cp.pop("skipped_at", None)
                prev_st = str(cp.pop("pre_skip_verification_status", "") or "").strip()
                if str(cp.get("verification_status") or "").lower() == "skipped":
                    cp["verification_status"] = prev_st if prev_st in ("pending", "matched", "partial", "mismatch", "error") else "pending"
            matched_entry = cp
        updated_list.append(cp)
    return updated_list, matched_entry


def _persist_skip_to_bundle_map_snapshot(
    *,
    bundle_id: str,
    part_number: int,
    norm_path: str,
    file_number: int,
    skipped: bool,
    reason: str = "",
) -> bool:
    if not bundle_id:
        return False
    try:
        from services.bundle_map_parser import get_bundle_maps_dir, invalidate_bundle_map_summaries_cache
        maps_dir = get_bundle_maps_dir()
        if not maps_dir.exists():
            return False
        candidates = list(maps_dir.glob("*_map.json"))
        b_low = bundle_id.strip().lower()
        modified = False
        for snap_path in candidates:
            try:
                raw = json.loads(snap_path.read_text(encoding="utf-8"))
            except Exception:
                continue
            if not isinstance(raw, dict):
                continue
            snap_bid = str(raw.get("bundle_id") or "").strip().lower()
            snap_stem = snap_path.stem.replace("_map", "").strip().lower()
            if snap_bid != b_low and snap_stem != b_low and b_low not in snap_stem:
                continue
            parts = raw.get("parts")
            if not isinstance(parts, list):
                continue
            file_changed = False
            for pt in parts:
                if not isinstance(pt, dict):
                    continue
                if part_number > 0 and int(pt.get("part_number") or 0) != part_number:
                    continue
                idx_list = pt.get("codescan_index")
                if isinstance(idx_list, list) and idx_list:
                    new_idx, hit = _apply_skip_flag_to_entry_list(
                        idx_list,
                        norm_path=norm_path,
                        file_number=file_number,
                        skipped=skipped,
                        reason=reason,
                    )
                    if hit is not None:
                        pt["codescan_index"] = new_idx
                        pt["codescan_index_summary"] = _compute_index_summary(new_idx)
                        file_changed = True
            if file_changed:
                snap_path.write_text(json.dumps(raw, indent=2), encoding="utf-8")
                modified = True
        if modified:
            invalidate_bundle_map_summaries_cache()
        return modified
    except Exception:
        return False


def set_file_skip_flag(
    *,
    file_path: str = "",
    file_number: int = 0,
    skipped: bool = True,
    reason: str = "",
    project_id: Optional[str] = None,
    bundle_id: Optional[str] = None,
    part_number: int = 0,
) -> Dict[str, Any]:
    """
    Persists a file's `skipped` flag across SQLite, `multipart_bundle_state`, live `telemetry`,
    and on-disk `bundle_maps/*_map.json` so both active and queued parts respect the skip flag.
    """
    norm_path = normalize_skip_file_path(file_path)
    proj: Optional[Dict[str, Any]] = None
    if project_id:
        proj = db.get_project(project_id)
    if proj is None and bundle_id and part_number > 0:
        for p in db.get_projects():
            if (
                str(p.get("bundle_id") or "").strip().lower() == str(bundle_id).strip().lower()
                and int(p.get("part_number") or 0) == int(part_number)
            ):
                proj = p
                break

    eff_pid = str((proj.get("id") if isinstance(proj, dict) else "") or project_id or "").strip()
    eff_bid = str(bundle_id or (proj.get("bundle_id") if isinstance(proj, dict) else "") or state.multipart_bundle_state.get("bundle_id") or "").strip()
    eff_part_no = int(part_number or (proj.get("part_number") if isinstance(proj, dict) else 0) or 0)

    updated_entries: List[Dict[str, Any]] = []
    matched_entry: Optional[Dict[str, Any]] = None

    # 1. Update SQLite part project row if it exists
    if proj is not None:
        base_entries = get_effective_codescan_index(project=proj)
        updated_entries, matched_entry = _apply_skip_flag_to_entry_list(
            base_entries,
            norm_path=norm_path,
            file_number=int(file_number or 0),
            skipped=bool(skipped),
            reason=reason,
        )
        if matched_entry is not None:
            db.update_project_codescan_index(eff_pid, updated_entries, merge=False)

    # 2. Update in-memory `multipart_bundle_state["predetermined_parts"]` (handles queued parts too!)
    mp_parts = state.multipart_bundle_state.get("predetermined_parts") or []
    for pp in mp_parts:
        if not isinstance(pp, dict):
            continue
        pp_num = int(pp.get("part_number") or 0)
        if eff_part_no > 0 and pp_num != eff_part_no:
            continue
        pp_idx = pp.get("codescan_index")
        if isinstance(pp_idx, list) and pp_idx:
            new_pp_idx, pp_hit = _apply_skip_flag_to_entry_list(
                pp_idx,
                norm_path=norm_path,
                file_number=int(file_number or 0),
                skipped=bool(skipped),
                reason=reason,
            )
            if pp_hit is not None:
                pp["codescan_index"] = new_pp_idx
                pp["codescan_index_summary"] = _compute_index_summary(new_pp_idx)
                if not updated_entries:
                    updated_entries = new_pp_idx
                if matched_entry is None:
                    matched_entry = pp_hit

    # 3. Update live `latest_telemetry`, `orchestration_state`, and `multipart_bundle_state`
    # across ALL active sessions targeting this project or bundle (so multi-session Web UI tabs
    # and a running G3 loop in another session react immediately to a mobile/Web skip!)
    summary_live = _compute_index_summary(updated_entries) if updated_entries else _compute_index_summary([])
    if updated_entries and eff_pid and eff_pid == state.get_current_project_id():
        state.latest_telemetry["codescan_index"] = updated_entries
        state.latest_telemetry["codescan_index_summary"] = summary_live
        state.orchestration_state["codescan_index"] = updated_entries
        acf = state.latest_telemetry.get("active_codescan_file")
        if isinstance(acf, dict) and _entry_matches_target(acf, norm_path=norm_path, file_number=int(file_number or 0)):
            acf["skipped"] = bool(skipped)

    try:
        from services.session_manager import session_manager
        eff_bid_low = eff_bid.lower()
        for sess_ctx in list(getattr(session_manager, "_sessions", {}).values()):
            sess_mp = getattr(sess_ctx, "multipart_bundle_state", None)
            if isinstance(sess_mp, dict):
                sess_bid = str(sess_mp.get("bundle_id") or "").strip().lower()
                if not eff_bid_low or not sess_bid or sess_bid == eff_bid_low:
                    for pp in (sess_mp.get("predetermined_parts") or []):
                        if not isinstance(pp, dict):
                            continue
                        if eff_part_no > 0 and int(pp.get("part_number") or 0) != eff_part_no:
                            continue
                        pp_idx = pp.get("codescan_index")
                        if isinstance(pp_idx, list) and pp_idx:
                            new_pp_idx, pp_hit = _apply_skip_flag_to_entry_list(
                                pp_idx,
                                norm_path=norm_path,
                                file_number=int(file_number or 0),
                                skipped=bool(skipped),
                                reason=reason,
                            )
                            if pp_hit is not None:
                                pp["codescan_index"] = new_pp_idx
                                pp["codescan_index_summary"] = _compute_index_summary(new_pp_idx)
                                if not updated_entries:
                                    updated_entries = new_pp_idx
                                if matched_entry is None:
                                    matched_entry = pp_hit
            sess_pid = str(getattr(sess_ctx, "active_project_id", "") or "").strip()
            if updated_entries and eff_pid and sess_pid == eff_pid:
                sess_tel = getattr(sess_ctx, "latest_telemetry", None)
                if isinstance(sess_tel, dict):
                    sess_tel["codescan_index"] = list(updated_entries)
                    sess_tel["codescan_index_summary"] = dict(summary_live)
                    sess_acf = sess_tel.get("active_codescan_file")
                    if isinstance(sess_acf, dict) and _entry_matches_target(sess_acf, norm_path=norm_path, file_number=int(file_number or 0)):
                        sess_acf["skipped"] = bool(skipped)
                sess_orch = getattr(sess_ctx, "orchestration_state", None)
                if isinstance(sess_orch, dict):
                    sess_orch["codescan_index"] = list(updated_entries)
    except Exception:
        pass

    # 4. Update on-disk `bundle_maps/*_map.json` snapshot so queued parts inherit the flag even after restart
    if eff_bid:
        _persist_skip_to_bundle_map_snapshot(
            bundle_id=eff_bid,
            part_number=eff_part_no,
            norm_path=norm_path,
            file_number=int(file_number or 0),
            skipped=bool(skipped),
            reason=reason,
        )

    summary = _compute_index_summary(updated_entries)
    skip_plan_preview = (
        plan_skip_jump_from_line(
            int(matched_entry.get("start_line") or 1),
            codescan_index=updated_entries,
            target_total_lines=int((proj or {}).get("target_total_lines") or 0),
        )
        if (matched_entry is not None and skipped)
        else None
    )

    return {
        "updated": matched_entry is not None,
        "project_id": eff_pid or None,
        "bundle_id": eff_bid or None,
        "part_number": eff_part_no,
        "skipped": bool(skipped),
        "file": matched_entry,
        "codescan_index": updated_entries,
        "codescan_index_summary": summary,
        "skipped_files": get_skipped_file_paths(codescan_index=updated_entries),
        "skip_plan": skip_plan_preview,
    }
