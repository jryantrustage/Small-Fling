"""
Dynamic `_map.md` JSON Workflow Driver & Accuracy Engine
(`server/services/map_driven_workflow_service.py`).

Uses the normalized `_map.md` JSON tables (`bundle_maps`, `map_parts`, `map_files`) inside
each session's dynamic database to:
  1. Drive workflow execution (part targets, exact file `[startLine .. endLine]` boundaries,
     expected line/byte/char budgets, and next-file / next-part progression).
  2. Compare EVERY attribute in the `_map.md` JSON (bundle, part, and file level — including
     `totalPartFileBytes`, `partFileBytes`, `partSizeBytes`, `partTotalLines`, `partTotalChars`,
     `filesInPart`, `directoryStructure[].path`, `name`, `startLine`, `endLine`, and
     `code_scan_index.{#, path, lines, bytes}`) against OCR lines and recreated sandbox files.
  3. Determine definitively during the Reproduce stage whether the `_map.md` JSON metadata
     accurately matches the OCR & reproduced markdown, persisting results back to the session DB.
"""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import db
from services.session_db_manager import session_db_manager
from services.session_manager import get_current_session_id


def _exact_lf_crlf_match(expected: int, actual_lf: int, actual_crlf: int) -> Tuple[bool, int, int]:
    from services.file_type_ocr_tuner import exact_lf_crlf_match
    ok, chosen, delta, _ = exact_lf_crlf_match(expected, actual_lf, actual_crlf)
    return ok, chosen, delta


def persist_bundle_map_to_session_db(
    bundle_id: str,
    raw_schema: Dict[str, Any],
    *,
    map_file_name: str = "",
    part_project_ids: Optional[Dict[int, str]] = None,
    session_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Persists full `_map.md` JSON into the active session's dynamic DB and runs pre-capture file value triage."""
    if not isinstance(raw_schema, dict) or not raw_schema:
        return {"stored": False, "reason": "empty_schema"}
    eff_sid = session_id or get_current_session_id()
    res = session_db_manager.upsert_bundle_map_schema(
        bundle_id=bundle_id,
        raw_schema=raw_schema,
        map_file_name=map_file_name,
        part_project_ids=part_project_ids,
        session_id=eff_sid,
    )
    res["stored"] = True

    # Run `_map.md` pre-capture File Value Triage immediately so the user is alerted to any
    # low-value or non-reproducible file types (`.map`, lockfiles, `dist/`, binary assets,
    # massive mock fixtures, heavy icon `.svg`s) BEFORE spending capture/OCR cycles on them!
    try:
        from services import state
        from services.file_value_triage_service import evaluate_files_value_triage
        all_mfs = session_db_manager.get_map_files_for_part(
            bundle_id=bundle_id,
            session_id=eff_sid,
        )
        triage = evaluate_files_value_triage(all_mfs, bundle_id=bundle_id)
        res["value_triage"] = triage
        state.latest_telemetry["value_triage_summary"] = triage.get("summary")
        state.latest_telemetry["value_triage_headline"] = triage.get("headline")
        state.latest_telemetry["value_triage_alerts"] = list(triage.get("alerts") or [])[:100]
    except Exception:
        pass
    return res


def ensure_project_map_files_seeded(
    project_id: str,
    *,
    project: Optional[Dict[str, Any]] = None,
    session_id: Optional[str] = None,
) -> Tuple[str, int, List[Dict[str, Any]]]:
    """
    Ensures the active session's dynamic DB (`map_parts` & `map_files`) has rows for
    `project_id` even if `_map.md` came from SQLite `projects.codescan_index` or a legacy snapshot.
    Returns `(bundle_id, part_index, map_files_rows)`.
    """
    sid = session_id or get_current_session_id()
    proj = project or (db.get_project(project_id) if project_id else None) or {}
    bid = str(proj.get("bundle_id") or "").strip()
    bname = str(proj.get("bundle_name") or proj.get("name") or bid or "Bundle").strip()
    if not bid and bname:
        slug = re.sub(r"[^a-z0-9]+", "_", bname.lower()).strip("_") or "bundle"
        bid = f"bundle_{slug}"
    pno = max(1, int(proj.get("part_number") or 1))

    existing_files = session_db_manager.get_map_files_for_part(
        project_id=project_id,
        bundle_id=bid,
        part_index=pno,
        session_id=sid,
    )
    if existing_files:
        if project_id and any(not f.get("project_id") for f in existing_files):
            session_db_manager.bind_project_to_map_part(bid, pno, project_id, session_id=sid)
            existing_files = session_db_manager.get_map_files_for_part(
                project_id=project_id,
                bundle_id=bid,
                part_index=pno,
                session_id=sid,
            )
        return bid, pno, existing_files

    # Synthesize from project's `codescan_index` (already hydrated from `_map.md`) if map_files not yet seeded
    cs_entries = proj.get("codescan_index") if isinstance(proj.get("codescan_index"), list) else []
    if not cs_entries:
        return bid, pno, []

    dir_groups: Dict[str, List[Dict[str, Any]]] = {}
    sum_lines = 0
    sum_bytes = 0
    for idx_i, ent in enumerate(cs_entries, start=1):
        if not isinstance(ent, dict):
            continue
        fnum = int(ent.get("file_number") or ent.get("#") or idx_i)
        raw_p = str(ent.get("path") or ent.get("normalized_path") or ent.get("short_name") or f"file_{fnum}").strip()
        norm_p = raw_p.replace("\\", "/").lstrip("/")
        short_n = str(ent.get("short_name") or (norm_p.split("/")[-1] if norm_p else raw_p)).strip()
        dpath = str(ent.get("dir_path") or "").strip()
        if not dpath and "/" in norm_p:
            dpath = norm_p.rsplit("/", 1)[0]
        ln_cnt = int(ent.get("lines") or 0)
        sz_bytes = int(ent.get("size") or ent.get("bytes") or 0)
        sum_lines += ln_cnt
        sum_bytes += sz_bytes
        dir_groups.setdefault(dpath, []).append({
            "name": short_n,
            "startLine": int(ent.get("start_line") or ent.get("startLine") or 0),
            "endLine": int(ent.get("end_line") or ent.get("endLine") or 0),
            "code_scan_index": {
                "#": fnum,
                "path": raw_p,
                "lines": ln_cnt,
                "bytes": sz_bytes,
                "chars": int(ent.get("chars") or 0),
                "type": str(ent.get("type") or Path(short_n).suffix.lower()),
            },
        })

    tot_parts = max(1, int(proj.get("total_parts") or 1))
    synth_schema = {
        "schemaVersion": "1.0",
        "projectName": bname,
        "totalParts": tot_parts,
        "totalProjectFiles": max(int(proj.get("total_project_files") or 0), len(cs_entries)),
        "totalSizeBytes": max(int(proj.get("declared_part_size_bytes") or 0), sum_bytes),
        "totalLines": max(int(proj.get("declared_part_lines") or 0), sum_lines),
        "totalChars": int(proj.get("declared_part_chars") or 0),
        "parts": [
            {
                "fileName": str(proj.get("part_file_name") or proj.get("name") or f"{bname}_part{pno}.md"),
                "part": f"{pno} of {tot_parts}",
                "partIndex": pno,
                "totalParts": tot_parts,
                "filesInPart": len(cs_entries),
                "totalProjectFiles": max(int(proj.get("total_project_files") or 0), len(cs_entries)),
                "partSizeBytes": max(int(proj.get("declared_part_size_bytes") or 0), sum_bytes),
                "partFileBytes": int((proj.get("part_header") or {}).get("part_file_bytes") or 0),
                "partTotalLines": max(int(proj.get("declared_part_lines") or 0), sum_lines),
                "partTotalChars": int(proj.get("declared_part_chars") or 0),
                "directoryStructure": [
                    {"path": dp, "files": flist}
                    for dp, flist in dir_groups.items()
                ],
            }
        ],
    }
    session_db_manager.upsert_bundle_map_schema(
        bundle_id=bid,
        raw_schema=synth_schema,
        map_file_name=str((proj.get("part_header") or {}).get("map_file_name") or f"{bname}_map.md"),
        part_project_ids={pno: project_id} if project_id else None,
        session_id=sid,
    )
    seeded = session_db_manager.get_map_files_for_part(
        project_id=project_id,
        bundle_id=bid,
        part_index=pno,
        session_id=sid,
    )
    return bid, pno, seeded


def get_files_completed_by_line(
    project_id: str,
    frontier_line: int,
    *,
    already_queued: Optional[set] = None,
    skipped_file_numbers: Optional[set] = None,
    session_id: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """
    Returns all `_map.md` files from the session DB whose `end_line > 0` has been crossed
    by `frontier_line` (i.e. `frontier_line >= end_line`) and have not been queued/skipped yet.
    Drives immediate file-level background swarm dispatch as capture advances!
    """
    if frontier_line <= 0:
        return []
    _, _, map_files = ensure_project_map_files_seeded(project_id, session_id=session_id)
    queued = already_queued or set()
    skipped = skipped_file_numbers or set()
    ready: List[Dict[str, Any]] = []
    for mf in map_files:
        fnum = int(mf.get("file_number") or 0)
        end_ln = int(mf.get("end_line") or 0)
        if fnum <= 0 or fnum in queued or fnum in skipped:
            continue
        if end_ln > 0 and frontier_line >= end_ln:
            ready.append(mf)
    return ready


def evaluate_map_json_accuracy_vs_ocr(
    project_id: str,
    *,
    reproduced_markdown: Optional[str] = None,
    project: Optional[Dict[str, Any]] = None,
    session_id: Optional[str] = None,
    raise_on_mismatch: bool = False,
) -> Dict[str, Any]:
    """
    Computes the authoritative Part-level and Bundle-level accuracy comparison determining
    whether the `_map.md` JSON data stored in the session's dynamic database matches the
    OCR data, reproduced markdown, and recreated sandbox files!

    Persists updated comparison stats into `map_parts`, `bundle_maps`, and
    `session_reproduced_markdown`.
    """
    sid = session_id or get_current_session_id()
    proj = project or (db.get_project(project_id) if project_id else None) or {}
    bid, pno, map_files = ensure_project_map_files_seeded(project_id, project=proj, session_id=sid)
    part_row = session_db_manager.get_map_part_by_project(
        project_id, bundle_id=bid, part_index=pno, session_id=sid
    ) or {}
    bundle_rec = session_db_manager.get_bundle_map_record(bid, session_id=sid) or {}

    total_files_declared = int(part_row.get("files_in_part") or len(map_files) or 0)
    verified_files = [f for f in map_files if str(f.get("swarm_status") or "") in ("verified", "matched", "mismatch", "partial")]
    accurate_files = [f for f in map_files if int(f.get("map_accurate") or 0) == 1]
    sandbox_recreated = [f for f in map_files if int(f.get("sandbox_exists") or 0) == 1]
    sandbox_matched = [
        f for f in map_files
        if int(f.get("sandbox_exists") or 0) == 1
        and (
            int(f.get("expected_bytes") or 0) <= 0
            or int(f.get("sandbox_bytes") or 0) == int(f.get("expected_bytes") or 0)
            or int(f.get("ocr_bytes") or 0) == int(f.get("expected_bytes") or 0)
        )
        and (
            int(f.get("expected_lines") or 0) <= 0
            or int(f.get("sandbox_lines") or 0) == int(f.get("expected_lines") or 0)
        )
    ]

    ocr_lines_sum = sum(int(f.get("ocr_lines") or 0) for f in verified_files)
    ocr_bytes_sum = sum(int(f.get("ocr_bytes") or 0) for f in verified_files)
    ocr_chars_sum = sum(int(f.get("ocr_chars") or 0) for f in verified_files)
    sandbox_lines_sum = sum(int(f.get("sandbox_lines") or 0) for f in sandbox_recreated)
    sandbox_bytes_sum = sum(int(f.get("sandbox_bytes") or 0) for f in sandbox_recreated)
    sandbox_chars_sum = sum(int(f.get("sandbox_chars") or 0) for f in sandbox_recreated)

    md_text = reproduced_markdown or ""
    md_bytes_lf = len(md_text.encode("utf-8")) if md_text else 0
    md_bytes_crlf = len(md_text.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-8")) if md_text else 0

    decl_part_lines = int(part_row.get("part_total_lines") or 0)
    decl_part_bytes = int(part_row.get("part_size_bytes") or 0)
    decl_part_file_bytes = int(part_row.get("part_file_bytes") or 0)
    decl_part_chars = int(part_row.get("part_total_chars") or 0)

    part_checks: Dict[str, Dict[str, Any]] = {}
    discrepancies: List[str] = []

    def _add_part_check(key: str, expected: int, actual: int, actual_alt: Optional[int] = None, label: str = "") -> None:
        if expected <= 0:
            return
        if actual_alt is not None:
            ok, chosen, delta = _exact_lf_crlf_match(expected, actual, actual_alt)
        else:
            ok = (actual == expected)
            chosen = actual
            delta = actual - expected
        part_checks[key] = {
            "expected": expected,
            "actual": chosen,
            "delta": delta,
            "matched": ok,
        }
        if not ok:
            discrepancies.append(f"{label or key}: _map.md={expected:,} vs OCR/repro={chosen:,} (Δ{delta:+,})")

    if total_files_declared > 0:
        _add_part_check("filesInPart", total_files_declared, len(verified_files), label="filesInPart")
    if decl_part_lines > 0 and verified_files:
        _add_part_check("partTotalLines", decl_part_lines, ocr_lines_sum, sandbox_lines_sum if sandbox_lines_sum else None, label="partTotalLines")
    if decl_part_bytes > 0 and verified_files:
        _add_part_check("partSizeBytes", decl_part_bytes, ocr_bytes_sum, sandbox_bytes_sum if sandbox_bytes_sum else None, label="partSizeBytes")
    if decl_part_file_bytes > 0 and md_text:
        _add_part_check("partFileBytes", decl_part_file_bytes, md_bytes_lf, md_bytes_crlf, label="partFileBytes")
    if decl_part_chars > 0 and verified_files:
        utf8_part_gap = max(0, decl_part_bytes - decl_part_chars) if decl_part_bytes > decl_part_chars else 0
        if utf8_part_gap > 0 and part_checks.get("partSizeBytes", {}).get("matched") and abs(ocr_chars_sum - decl_part_chars) <= utf8_part_gap:
            part_checks["partTotalChars"] = {
                "expected": decl_part_chars,
                "actual": ocr_chars_sum,
                "delta": 0,
                "utf8_overhead_bytes": utf8_part_gap,
                "matched": True,
            }
        else:
            _add_part_check("partTotalChars", decl_part_chars, ocr_chars_sum, sandbox_chars_sum if sandbox_chars_sum else None, label="partTotalChars")

    checks_total = len(part_checks)
    checks_matched = sum(1 for c in part_checks.values() if c["matched"])
    files_all_accurate = bool(map_files and len(accurate_files) == len(map_files))
    part_attrs_all_match = bool(checks_total == 0 or checks_matched == checks_total)

    if not verified_files:
        part_status = "pending"
        part_acc_pct = 0.0
    elif len(verified_files) < len(map_files):
        part_status = "in_progress"
        part_acc_pct = round(100.0 * len(accurate_files) / max(1, len(map_files)), 1)
    elif files_all_accurate and part_attrs_all_match:
        part_status = "accurate"
        part_acc_pct = 100.0
    else:
        part_status = "discrepancy"
        denom = max(1, len(map_files) + checks_total)
        part_acc_pct = round(100.0 * (len(accurate_files) + checks_matched) / denom, 1)

    part_summary = {
        "bundle_id": bid,
        "part_index": pno,
        "project_id": project_id,
        "file_name": str(part_row.get("file_name") or proj.get("part_file_name") or ""),
        "files_declared": total_files_declared,
        "files_verified": len(verified_files),
        "files_accurate": len(accurate_files),
        "ocr_files_actual": len(verified_files),
        "ocr_lines_actual": ocr_lines_sum,
        "ocr_bytes_actual": ocr_bytes_sum,
        "ocr_chars_actual": ocr_chars_sum,
        "sandbox_files_recreated": len(sandbox_recreated),
        "sandbox_files_matched": len(sandbox_matched),
        "map_accuracy_status": part_status,
        "map_accurate": part_status == "accurate",
        "accuracy_pct": part_acc_pct,
        "attribute_comparison": part_checks,
        "discrepancies": discrepancies,
        "updated_at": datetime.now().isoformat(),
    }

    # Aggregate Bundle-level accuracy across all `map_parts` in this bundle
    all_parts = list(bundle_rec.get("parts") or [])
    part_rows_merged: List[Dict[str, Any]] = []
    seen_pnos = set()
    for pr in all_parts:
        idx_i = int(pr.get("part_index") or 0)
        if idx_i == pno:
            part_rows_merged.append({**pr, **part_summary})
        else:
            part_rows_merged.append(pr)
        seen_pnos.add(idx_i)
    if pno not in seen_pnos:
        part_rows_merged.append(part_summary)

    b_files_actual = sum(int(p.get("ocr_files_actual") or 0) for p in part_rows_merged)
    b_lines_actual = sum(int(p.get("ocr_lines_actual") or 0) for p in part_rows_merged)
    b_bytes_actual = sum(int(p.get("ocr_bytes_actual") or 0) for p in part_rows_merged)
    b_chars_actual = sum(int(p.get("ocr_chars_actual") or 0) for p in part_rows_merged)
    b_accurate_parts = sum(1 for p in part_rows_merged if str(p.get("map_accuracy_status") or "") == "accurate")
    b_discrepancy_parts = sum(1 for p in part_rows_merged if str(p.get("map_accuracy_status") or "") == "discrepancy")

    b_decl_parts = int(bundle_rec.get("total_parts") or len(part_rows_merged) or 1)
    b_decl_files = int(bundle_rec.get("total_project_files") or 0)
    b_decl_lines = int(bundle_rec.get("total_lines") or 0)
    b_decl_bytes = int(bundle_rec.get("total_size_bytes") or 0)
    b_decl_chars = int(bundle_rec.get("total_chars") or 0)

    if b_accurate_parts == b_decl_parts and b_decl_parts > 0:
        b_status = "accurate"
        b_pct = 100.0
    elif b_discrepancy_parts > 0:
        b_status = "discrepancy"
        b_pct = round(sum(float(p.get("accuracy_pct") or 0.0) for p in part_rows_merged) / max(1, b_decl_parts), 1)
    elif b_files_actual > 0:
        b_status = "in_progress"
        b_pct = round(sum(float(p.get("accuracy_pct") or 0.0) for p in part_rows_merged) / max(1, b_decl_parts), 1)
    else:
        b_status = "pending"
        b_pct = 0.0

    bundle_summary = {
        "bundle_id": bid,
        "project_name": str(bundle_rec.get("project_name") or proj.get("bundle_name") or ""),
        "schema_version": str(bundle_rec.get("schema_version") or "1.0"),
        "total_parts_declared": b_decl_parts,
        "parts_accurate": b_accurate_parts,
        "parts_discrepancy": b_discrepancy_parts,
        "total_project_files_declared": b_decl_files,
        "total_project_files_actual": b_files_actual,
        "total_lines_declared": b_decl_lines,
        "total_lines_actual": b_lines_actual,
        "total_size_bytes_declared": b_decl_bytes,
        "total_size_bytes_actual": b_bytes_actual,
        "total_part_file_bytes_declared": int(bundle_rec.get("total_part_file_bytes") or 0),
        "total_chars_declared": b_decl_chars,
        "total_chars_actual": b_chars_actual,
        "map_accuracy_status": b_status,
        "map_accurate": b_status == "accurate",
        "accuracy_pct": b_pct,
        "updated_at": datetime.now().isoformat(),
    }

    session_db_manager.update_map_part_and_bundle_accuracy(
        bid,
        pno,
        part_summary,
        bundle_summary,
        session_id=sid,
    )
    if md_text and project_id:
        session_db_manager.save_reproduced_markdown(
            project_id,
            bundle_id=bid,
            part_index=pno,
            file_name=part_summary["file_name"],
            markdown_text=md_text,
            map_accurate=part_summary["map_accurate"],
            accuracy_pct=part_acc_pct,
            comparison={"part": part_summary, "bundle": bundle_summary},
            session_id=sid,
        )

    # Full 4-level nested `_map.md` hierarchy sanity check (Project -> Part -> Directory -> File -> FileType)
    from services.file_type_ocr_tuner import validate_nested_map_hierarchy
    hierarchy_report = validate_nested_map_hierarchy(
        bundle_record=bundle_rec,
        part_record=part_row,
        map_files=map_files,
        reproduced_markdown=md_text,
        project_id=project_id,
        raise_on_mismatch=raise_on_mismatch,
    )

    return {
        "status": "success",
        "session_id": sid,
        "bundle_id": bid,
        "part_index": pno,
        "part_accuracy": part_summary,
        "bundle_accuracy": bundle_summary,
        "hierarchy_validation": hierarchy_report,
        "by_file_type": hierarchy_report.get("by_file_type"),
        "tuning_recommendations": hierarchy_report.get("tuning_recommendations"),
        "files": map_files,
    }
