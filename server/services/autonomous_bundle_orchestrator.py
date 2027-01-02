"""
Autonomous All-Bundles Continuous DAG Orchestrator (`server/services/autonomous_bundle_orchestrator.py`).

Drives ALL `_map.json` bundles and parts end-to-end without manual operator intervention until:
  1. Every part declared in every bundle's `_map.json` exists in DB, has 0-gap lossless PNG
     image capture covering `1..EOF`, and has clean isolated per-project `document_lines`.
  2. Every file declared in every `_map.json` part manifest is 100% OCR verified against all
     manifest attributes (`lines`, `bytes`/`size`, `chars`, `startLine`, `endLine`,
     `markers_paired`, and language syntax/AST validation).

Self-healing built-in safeguards:
  - Manifest & part reconciliation: automatically creates missing part rows (e.g. `DIXUI_impact_part2.md`)
    from each bundle's authoritative `_map.json`.
  - Misfiled-frame detection & re-homing: checks frame header titles so frames accidentally captured
    into a sibling bundle's same part number are moved cleanly to the true owning project.
  - Cross-bundle disk-export hygiene: detects & removes stale `.md` files in `storage/bundles/<bundle>/`
    whose contents belong to a different bundle.
  - Cross-project `document_lines` pollution detector: if persisted `document_lines` contains foreign
    content or missing markers while frames are 0-gap complete, runs a clean `clear_existing=True`
    G4 batch OCR rescan + file-type tuning + closed-loop verification swarm + G5 AST analyzer.
  - Lockout-safe passive PIN wait: if the Teams PIN 2992 single-try lockout guard trips, pauses
    capture with ZERO automated keystrokes and resumes automatically once `probe_desktop_pin_resolved_readonly`
    confirms Pixel 8 Desktop is unlocked and back in the Markdown editor.
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import db
from services import state
from services.part_decoupled_capture_service import (
    assess_part_completion_state,
    run_decoupled_part_capture_group,
    run_decoupled_part_ocr_reproduction_group,
)
from services.session_manager import (
    DEFAULT_SESSION_ID,
    get_current_session_id,
    reset_current_session_id,
    sanitize_session_id,
    set_current_session_id,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
STORAGE_BUNDLES_DIR = PROJECT_ROOT / "storage" / "bundles"

_autonomous_state: Dict[str, Any] = {
    "running": False,
    "stop_requested": False,
    "session_id": DEFAULT_SESSION_ID,
    "started_at": None,
    "finished_at": None,
    "current_phase": "idle",
    "current_bundle_id": None,
    "current_project_id": None,
    "current_part_file": None,
    "current_action": "Standby",
    "waiting_for_manual_pin": False,
    "reconciliation": None,
    "completed_actions": [],
    "errors": [],
    "matrix": None,
}
_autonomous_task: Optional[asyncio.Task] = None


def get_autonomous_orchestrator_status(*, include_matrix: bool = True) -> Dict[str, Any]:
    out = dict(_autonomous_state)
    if include_matrix:
        try:
            out["matrix"] = compute_all_bundles_verification_matrix()
        except Exception as exc:
            out["matrix_error"] = str(exc)
    return out


def request_stop_autonomous_orchestrator() -> Dict[str, Any]:
    global _autonomous_task
    _autonomous_state["stop_requested"] = True
    _autonomous_state["current_action"] = "Stop requested by operator"
    if _autonomous_task is not None and not _autonomous_task.done():
        _autonomous_task.cancel()
    return get_autonomous_orchestrator_status(include_matrix=False)


def _normalize_bundle_prefix(name: str) -> str:
    s = re.sub(r"^bundle_", "", str(name or "").strip(), flags=re.IGNORECASE)
    s = re.sub(r"_(?:develop|impact|main|master|part\d+|map).*$", "", s, flags=re.IGNORECASE)
    return re.sub(r"[^a-z0-9]+", "", s.lower())


def _extract_codescan_index_from_map_part(part_obj: Dict[str, Any], bundle_name: str = "") -> List[Dict[str, Any]]:
    """Builds a canonical `codescan_index` list from a `recreated_map_json` part entry."""
    entries: List[Dict[str, Any]] = []
    dir_struct = part_obj.get("directoryStructure") or part_obj.get("directory_structure") or []
    seq = 0

    def _walk(node: Any, parent_dir: str = "") -> None:
        nonlocal seq
        if isinstance(node, list):
            for item in node:
                _walk(item, parent_dir)
            return
        if not isinstance(node, dict):
            return
        cur_dir = str(node.get("path") or node.get("dirPath") or parent_dir or "").strip()
        for f in (node.get("files") or []):
            if not isinstance(f, dict):
                continue
            seq += 1
            csi = f.get("code_scan_index") if isinstance(f.get("code_scan_index"), dict) else {}
            fnum = int(csi.get("#") or f.get("file_number") or seq)
            fname = str(f.get("name") or f.get("file_name") or "").strip()
            fpath = str(csi.get("path") or f.get("path") or f.get("full_path") or "").strip()
            if not fpath:
                prefix = f"{bundle_name}/" if bundle_name and not cur_dir.lower().startswith(bundle_name.lower()) else ""
                fpath = f"{prefix}{cur_dir}/{fname}".replace("//", "/").lstrip("/")
            ext = Path(fname or fpath).suffix.lower()
            s_ln = int(f.get("startLine") or f.get("start_line") or 0)
            e_ln = int(f.get("endLine") or f.get("end_line") or 0)
            decl_lines = int(csi.get("lines") or f.get("lines") or 0)
            decl_bytes = int(csi.get("bytes") or csi.get("size") or f.get("bytes") or f.get("size") or 0)
            decl_chars = int(csi.get("chars") or f.get("chars") or decl_bytes)
            entries.append({
                "file_number": fnum,
                "name": fname,
                "path": fpath,
                "normalized_path": fpath.replace("\\", "/"),
                "dir_path": cur_dir,
                "type": ext,
                "startLine": s_ln,
                "endLine": e_ln,
                "start_line": s_ln,
                "end_line": e_ln,
                "lines": decl_lines,
                "size": decl_bytes,
                "bytes": decl_bytes,
                "chars": decl_chars,
                "verification_status": "pending",
                "mismatch_reasons": [],
            })
        for sub in (node.get("subdirectories") or node.get("children") or node.get("directories") or []):
            _walk(sub, cur_dir)

    _walk(dir_struct)
    return entries


def _detect_frame_header_filename(frame_row: Dict[str, Any]) -> str:
    """Reads the Teams Markdown editor header filename from a captured PNG frame (top title bar)."""
    fname = str(frame_row.get("filename") or "").strip()
    if not fname:
        return ""
    fp = Path(fname)
    if not fp.is_absolute():
        fp = PROJECT_ROOT / "server" / "storage" / "frames" / fname
    if not fp.exists():
        return ""
    try:
        import cv2
        img = cv2.imread(str(fp), cv2.IMREAD_COLOR)
        if img is None or img.size == 0:
            return ""
        from alignment_engine import detect_teams_markdown_alignment
        al = detect_teams_markdown_alignment(img)
        return str((al or {}).get("file_name") or "").strip()
    except Exception:
        return ""


def _move_frames_between_projects_in_db(source_pid: str, target_pid: str) -> int:
    """Atomically moves captured frames from `source_pid` to `target_pid` in SQLite."""
    conn = db.get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM frames WHERE project_id = ?", (source_pid,))
        row = cur.fetchone()
        cnt = int(row[0] if row else 0)
        if cnt <= 0:
            return 0
        cur.execute("UPDATE frames SET project_id = ? WHERE project_id = ?", (target_pid, source_pid))
        cur.execute("DELETE FROM document_lines WHERE project_id = ?", (source_pid,))
        conn.commit()
        return cnt
    finally:
        conn.close()


def reconcile_all_bundle_manifests(*, auto_rehome_misfiled_frames: bool = True) -> Dict[str, Any]:
    """
    Audits ALL `_map.json` manifests in the database and repairs structural/hygiene gaps automatically:
      1. Purges cross-bundle contaminated `.md` exports in `storage/bundles/<bundle_id>/`.
      2. Re-homes misfiled frames when frame 1's actual Teams title bar belongs to a different
         0-frame project in SQLite (e.g. `CommonUI_develop_part3.md` captured into `analyzer-port-changes_part3`).
      3. Creates any missing part project rows declared in each bundle's `recreated_map_json`
         (e.g. `DIXUI_impact_part2.md`) with exact `codescan_index` & `target_total_lines`.
    """
    from services.bundle_map_parser import resolve_bundle_map_artifact

    projects = db.get_projects() or []
    by_bundle: Dict[str, List[Dict[str, Any]]] = {}
    by_part_file_low: Dict[str, Dict[str, Any]] = {}
    for p in projects:
        bid = str(p.get("bundle_id") or "").strip()
        if bid:
            by_bundle.setdefault(bid, []).append(p)
        pfn = str(p.get("part_file_name") or "").strip().lower()
        if pfn:
            by_part_file_low[pfn] = p

    purged_disk_files: List[str] = []
    rehomed_frames: List[Dict[str, Any]] = []
    created_parts: List[Dict[str, Any]] = []

    # 1. Purge stale cross-bundle contaminated disk `.md` files in `storage/bundles/<bundle_id>/`
    if STORAGE_BUNDLES_DIR.exists():
        for bdir in STORAGE_BUNDLES_DIR.iterdir():
            if not bdir.is_dir():
                continue
            b_norm = _normalize_bundle_prefix(bdir.name)
            if not b_norm:
                continue
            for md_f in bdir.glob("*.md"):
                if "_map" in md_f.name.lower():
                    continue
                try:
                    head = md_f.read_text(encoding="utf-8-sig", errors="replace")[:1200]
                except Exception:
                    continue
                fn_norm = _normalize_bundle_prefix(md_f.stem)
                contaminated = False
                # Filename itself belongs to another bundle (e.g. `bundle_dixui_impact/CommonUI_develop_part2.md`)
                if fn_norm and b_norm not in fn_norm and fn_norm not in b_norm:
                    contaminated = True
                # Or first heading / CODESCAN_FILE_START path clearly belongs to another bundle
                if not contaminated:
                    m_hdr = re.search(r'(?:###\s*\d+\.\s*`|path=")([^"`\n]+)', head)
                    if m_hdr:
                        first_path = m_hdr.group(1).replace("\\", "/")
                        first_root = first_path.split("/")[0].lower()
                        if first_root and len(first_root) >= 4 and first_root not in ("src", "server", "app", "c:", "devanalysis"):
                            fr_norm = re.sub(r"[^a-z0-9]+", "", first_root)
                            if fr_norm and fr_norm not in b_norm and b_norm not in fr_norm:
                                contaminated = True
                if contaminated:
                    try:
                        md_f.unlink()
                        purged_disk_files.append(str(md_f))
                    except Exception:
                        pass

    # 2. Detect & re-home misfiled frames (check first frame's Teams title bar when a project has frames
    #    whose max_bottom != target or whose OCR isn't verified yet)
    if auto_rehome_misfiled_frames:
        for p in list(projects):
            pid = str(p.get("id") or "")
            expected_fn = str(p.get("part_file_name") or "").strip()
            if not pid or not expected_fn:
                continue
            frs = db.get_frames(pid)
            if not frs:
                continue
            frs_sorted = sorted(frs, key=lambda x: (int(x.get("top_line") or 0), int(x.get("page_index") or 0)))
            actual_fn = _detect_frame_header_filename(frs_sorted[0])
            if not actual_fn:
                continue
            if actual_fn.lower() == expected_fn.lower():
                continue
            target_proj = by_part_file_low.get(actual_fn.lower())
            if not target_proj:
                continue
            target_pid = str(target_proj.get("id") or "")
            if not target_pid or target_pid == pid:
                continue
            target_existing = db.get_frames(target_pid)
            if len(target_existing) == 0:
                moved = _move_frames_between_projects_in_db(pid, target_pid)
                if moved > 0:
                    rehomed_frames.append({
                        "moved_count": moved,
                        "from_project_id": pid,
                        "from_part_file": expected_fn,
                        "to_project_id": target_pid,
                        "to_part_file": actual_fn,
                    })

    # 3. Ensure every part declared in each bundle's `_map.json` exists as a SQLite project row!
    for bid, plist in sorted(by_bundle.items()):
        existing_pnos = {int(p.get("part_number") or 0) for p in plist}
        sample_p = plist[0]
        bname = str(sample_p.get("bundle_name") or bid.replace("bundle_", "")).strip()
        try:
            mp = resolve_bundle_map_artifact(bid, bname, "")
        except Exception:
            mp = {}
        recreated = mp.get("recreated_map_json") if isinstance(mp, dict) else None
        if not isinstance(recreated, dict):
            continue
        map_parts = recreated.get("parts") or []
        total_parts = int(recreated.get("totalParts") or len(map_parts) or 1)
        for pt in map_parts:
            if not isinstance(pt, dict):
                continue
            pno = int(pt.get("partIndex") or pt.get("partNumber") or pt.get("part_number") or 0)
            if pno <= 0 or pno in existing_pnos:
                continue
            pfn = str(pt.get("fileName") or pt.get("file_name") or f"{bname}_part{pno}.md").strip()
            cs_idx = _extract_codescan_index_from_map_part(pt, bundle_name=bname)
            max_end = max((int(e.get("endLine") or 0) for e in cs_idx), default=0)
            part_code_lines = int(pt.get("partTotalLines") or 0)
            exp_md_lines = max(max_end + 1 if max_end > 0 else 0, part_code_lines)
            part_bytes = int(pt.get("partSizeBytes") or pt.get("partFileBytes") or 0)
            part_chars = int(pt.get("partTotalChars") or part_bytes)
            proj_name = re.sub(r"\.md$", "", pfn, flags=re.IGNORECASE)
            part_header = {
                "file_name": pfn,
                "part_number": pno,
                "total_parts": total_parts,
                "files_in_part": len(cs_idx) or int(pt.get("filesInPart") or 0),
                "total_project_files": int(recreated.get("totalProjectFiles") or 0),
                "expected_markdown_lines": exp_md_lines,
                "declared_lines": part_code_lines,
                "part_size_bytes": part_bytes,
                "part_size_kb": round(part_bytes / 1024.0, 2) if part_bytes > 0 else 0.0,
                "declared_chars": part_chars,
            }
            created_row = db.create_project(
                name=proj_name,
                bundle_id=bid,
                bundle_name=bname,
                part_number=pno,
                total_parts=total_parts,
                part_file_name=pfn,
                target_total_lines=exp_md_lines,
                category_folder=str(sample_p.get("category_folder") or ""),
            )
            new_pid = str((created_row or {}).get("id") or "")
            if not new_pid:
                continue
            try:
                db.update_project_codescan_index(new_pid, cs_idx)
            except Exception:
                pass
            try:
                db.update_project_part_header_details(new_pid, part_header, update_target_lines=True)
            except Exception:
                pass
            created_parts.append({
                "bundle_id": bid,
                "part_number": pno,
                "project_id": new_pid,
                "part_file_name": pfn,
                "files_count": len(cs_idx),
                "target_total_lines": exp_md_lines,
            })

    return {
        "status": "ok",
        "purged_disk_files": purged_disk_files,
        "rehomed_frames": rehomed_frames,
        "created_parts": created_parts,
    }


def _detect_document_lines_pollution(project: Dict[str, Any], doc_lines: Dict[int, Any]) -> Tuple[bool, str]:
    """
    Detects whether persisted `document_lines` for `project` contains cross-project line bleed
    (e.g. Postman JSON lines from Part 7 bleeding into TypeScript controllers in Part 3, or
    missing `CODESCAN_FILE_START` wrappers on files expected in `codescan_index`).
    """
    if not doc_lines:
        return False, ""
    cs = project.get("codescan_index") or []
    if not isinstance(cs, list) or not cs:
        return False, ""
    # Check if expected first file's path matches line 1..5 AND check for foreign Postman JSON lines inside non-JSON files
    is_json_part = all(str(e.get("path") or "").lower().endswith(".json") for e in cs[:5] if isinstance(e, dict))
    if not is_json_part:
        foreign_hits = 0
        for ln in range(1, min(600, max(doc_lines.keys()) + 1)):
            v = doc_lines.get(ln)
            txt = str(v.get("text") if isinstance(v, dict) else (v or ""))
            if '"_postman_id":' in txt or '"{{ipaHost}}' in txt:
                foreign_hits += 1
                if foreign_hits >= 2:
                    return True, f"Detected cross-project Postman JSON bleed ({foreign_hits}+ lines) inside non-JSON part"
    # Check if multiple files reported "file missing from OCR output" despite 0-gap frames
    missing_from_ocr = sum(
        1
        for e in cs
        if isinstance(e, dict)
        and any("missing from ocr output" in str(r).lower() for r in (e.get("mismatch_reasons") or []))
    )
    if missing_from_ocr >= 2:
        return True, f"{missing_from_ocr} file(s) reported missing from OCR output despite 0-gap frames"
    return False, ""


def compute_all_bundles_verification_matrix() -> Dict[str, Any]:
    """Computes complete capture + OCR + `_map.json` attribute verification matrix across ALL bundles."""
    projects = db.get_projects() or []
    bundles_map: Dict[str, Dict[str, Any]] = {}

    tot_parts = 0
    cap_parts = 0
    ver_parts = 0
    tot_files = 0
    matched_files = 0
    partial_files = 0
    mismatch_files = 0
    pending_files = 0
    skipped_files = 0

    for p in sorted(projects, key=lambda x: (str(x.get("bundle_id") or ""), int(x.get("part_number") or 0))):
        pid = str(p.get("id") or "")
        bid = str(p.get("bundle_id") or p.get("name") or pid)
        bname = str(p.get("bundle_name") or bid.replace("bundle_", ""))
        pno = int(p.get("part_number") or 1)
        tp = int(p.get("total_parts") or 1)
        pfn = str(p.get("part_file_name") or p.get("name") or pid)

        frames = db.get_frames(pid)
        doc_lines = db.get_document_lines(pid)
        cs = p.get("codescan_index") if isinstance(p.get("codescan_index"), list) else []
        max_idx_end = max((int(e.get("endLine") or e.get("end_line") or 0) for e in cs if isinstance(e, dict)), default=0)
        t_lines = int(p.get("target_total_lines") or p.get("total_lines") or max_idx_end or 0)

        covered: set[int] = set()
        max_b = 0
        for f in frames:
            t_l = int(f.get("top_line") or 0)
            b_l = int(f.get("bottom_line") or 0)
            if t_l > 0 and b_l >= t_l:
                covered.update(range(t_l, b_l + 1))
                if b_l > max_b:
                    max_b = b_l
        gap_count = 0
        if max_b > 0:
            missing_l = set(range(1, max_b + 1)) - covered
            if missing_l:
                # Count contiguous missing spans
                s_miss = sorted(missing_l)
                gap_count = 1 + sum(1 for a, b in zip(s_miss, s_miss[1:]) if b != a + 1)

        eff_target = max(t_lines, max_idx_end)
        capture_complete = bool(len(frames) > 0 and gap_count == 0 and eff_target > 0 and max_b >= max(1, eff_target - 3))

        f_matched = f_partial = f_mismatch = f_pending = f_skipped = 0
        for e in cs:
            if not isinstance(e, dict):
                continue
            st = str(e.get("verification_status") or e.get("status") or "pending").lower()
            if st == "skipped" or e.get("skipped"):
                f_skipped += 1
            elif st in ("matched", "verified", "ok"):
                f_matched += 1
            elif st == "partial":
                f_partial += 1
            elif st == "mismatch":
                f_mismatch += 1
            else:
                f_pending += 1

        f_total = len(cs)
        non_skipped = max(0, f_total - f_skipped)
        ocr_verified_100pct = bool(capture_complete and len(doc_lines) > 0 and non_skipped > 0 and f_matched == non_skipped)

        if not capture_complete:
            next_action = "capture"
        elif len(doc_lines) == 0:
            next_action = "ocr_and_verify"
        elif not ocr_verified_100pct:
            polluted, _ = _detect_document_lines_pollution(p, doc_lines)
            next_action = "clean_reocr_and_verify" if polluted else "verify_and_heal"
        else:
            next_action = "complete"

        tot_parts += 1
        if capture_complete:
            cap_parts += 1
        if ocr_verified_100pct:
            ver_parts += 1
        tot_files += f_total
        matched_files += f_matched
        partial_files += f_partial
        mismatch_files += f_mismatch
        pending_files += f_pending
        skipped_files += f_skipped

        b_entry = bundles_map.setdefault(bid, {
            "bundle_id": bid,
            "bundle_name": bname,
            "total_parts": tp,
            "captured_parts": 0,
            "verified_100pct_parts": 0,
            "total_files": 0,
            "matched_files": 0,
            "parts": [],
        })
        b_entry["total_parts"] = max(b_entry["total_parts"], tp)
        if capture_complete:
            b_entry["captured_parts"] += 1
        if ocr_verified_100pct:
            b_entry["verified_100pct_parts"] += 1
        b_entry["total_files"] += f_total
        b_entry["matched_files"] += f_matched
        b_entry["parts"].append({
            "project_id": pid,
            "part_number": pno,
            "total_parts": tp,
            "part_file_name": pfn,
            "frames_count": len(frames),
            "max_frame_bottom": max_b,
            "target_total_lines": eff_target,
            "gap_count": gap_count,
            "doc_lines_count": len(doc_lines),
            "capture_complete": capture_complete,
            "files_total": f_total,
            "files_matched": f_matched,
            "files_partial": f_partial,
            "files_mismatch": f_mismatch,
            "files_pending": f_pending,
            "files_skipped": f_skipped,
            "ocr_verified_100pct": ocr_verified_100pct,
            "next_action": next_action,
        })

    return {
        "computed_at": datetime.now().isoformat(),
        "total_bundles": len(bundles_map),
        "total_parts": tot_parts,
        "captured_parts": cap_parts,
        "verified_100pct_parts": ver_parts,
        "all_captured": bool(tot_parts > 0 and cap_parts == tot_parts),
        "all_verified_100pct": bool(tot_parts > 0 and ver_parts == tot_parts),
        "total_files": tot_files,
        "matched_files": matched_files,
        "partial_files": partial_files,
        "mismatch_files": mismatch_files,
        "pending_files": pending_files,
        "skipped_files": skipped_files,
        "match_pct": round((matched_files / max(1, tot_files - skipped_files)) * 100.0, 2),
        "bundles": list(bundles_map.values()),
    }


async def _wait_for_manual_pin_resolution_if_locked(serial: Optional[str], max_wait_s: float = 1800.0) -> bool:
    """
    If Teams PIN single-try lockout guard tripped, passively monitors Pixel 8 Desktop
    read-only (ZERO HID keystrokes!) until the operator finishes entering the PIN.
    """
    from services import adb_service as adb
    from services import device_monitor_service as dms

    guard = adb.get_teams_pin_lockout_guard()
    if not guard.get("locked") and not state.orchestration_state.get("teams_pin_incorrect_halted"):
        return True

    _autonomous_state["waiting_for_manual_pin"] = True
    _autonomous_state["current_action"] = "Waiting passively (read-only) for manual Teams PIN unlock on Pixel 8..."
    t0 = time.monotonic()
    try:
        while (time.monotonic() - t0) < max_wait_s:
            if _autonomous_state.get("stop_requested"):
                return False
            probe = await adb.probe_desktop_pin_resolved_readonly(serial=serial)
            if probe.get("resolved") or (probe.get("checked") and probe.get("unlocked")):
                adb._mark_teams_pin_verified_unlocked("desktop")
                adb.reset_teams_pin_lockout_guard("Autonomous orchestrator detected manual Teams PIN unlock")
                state.orchestration_state["teams_pin_incorrect_halted"] = False
                state.orchestration_state["pipeline_halted_unexpectedly"] = False
                state.orchestration_state["manual_attention_required"] = False
                try:
                    ev = dms.evaluate_data_driven_progress(readonly=True)
                    await dms.send_recovery_clear_to_secondary(
                        ev,
                        resolution_summary="Teams PIN resolved — Autonomous All-Bundles Orchestrator continuing",
                    )
                except Exception:
                    pass
                return True
            await asyncio.sleep(4.0)
        return False
    finally:
        _autonomous_state["waiting_for_manual_pin"] = False


async def run_autonomous_all_bundles_pipeline(
    *,
    session_id: Optional[str] = None,
    bundle_ids: Optional[List[str]] = None,
    run_capture: bool = True,
    run_ocr_and_verify: bool = True,
    max_passes: int = 3,
    serial: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Executes the full autonomous multi-bundle workflow:
      1. Reconciles `_map.json` manifests (missing parts + misfiled frames + stale disk cleanup).
      2. Runs isolated G4 OCR + File-Type Tuning + File Verification Swarm + G5 AST Analyzer
         across all already-captured parts.
      3. Runs G2 -> G3 0-gap live Pixel 8 capture across all remaining uncaptured parts,
         immediately running G4 + File-Swarm + G5 after each part completes.
    """
    from routers.dag_helpers import execute_dag_group_post_capture_analyzer, run_decoupled_continuous_part_worker
    from services.file_verification_swarm import file_verification_swarm

    eff_sid = sanitize_session_id(session_id) if session_id else (get_current_session_id() or DEFAULT_SESSION_ID)
    tok = set_current_session_id(eff_sid)

    _autonomous_state.update({
        "running": True,
        "stop_requested": False,
        "session_id": eff_sid,
        "started_at": datetime.now().isoformat(),
        "finished_at": None,
        "current_phase": "reconcile_manifests",
        "current_action": "Reconciling all _map.json manifests, misfiled frames, and disk exports...",
        "completed_actions": [],
        "errors": [],
    })

    try:
        rec = await asyncio.to_thread(reconcile_all_bundle_manifests, auto_rehome_misfiled_frames=True)
        _autonomous_state["reconciliation"] = rec
        _autonomous_state["completed_actions"].append(
            f"Reconciled manifests: {len(rec['created_parts'])} created part(s), "
            f"{len(rec['rehomed_frames'])} re-homed frame group(s), {len(rec['purged_disk_files'])} purged stale export(s)"
        )

        allowed_bundles = set(bundle_ids) if bundle_ids else None

        for pass_num in range(1, max(1, int(max_passes)) + 1):
            if _autonomous_state.get("stop_requested"):
                break
            matrix = await asyncio.to_thread(compute_all_bundles_verification_matrix)
            _autonomous_state["matrix"] = matrix
            if matrix.get("all_verified_100pct"):
                _autonomous_state["current_action"] = "All bundles 100% captured & OCR attribute verified ✔"
                break

            # --- TRACK B: Isolated G4 OCR + File-Type Tuner + File Verification Swarm + G5 on ALL captured parts ---
            if run_ocr_and_verify:
                _autonomous_state["current_phase"] = f"pass_{pass_num}_ocr_verify"
                for b in matrix.get("bundles", []):
                    if allowed_bundles and b["bundle_id"] not in allowed_bundles:
                        continue
                    for pt in b.get("parts", []):
                        if _autonomous_state.get("stop_requested"):
                            break
                        if not pt["capture_complete"] or pt["ocr_verified_100pct"]:
                            continue
                        pid = pt["project_id"]
                        pfn = pt["part_file_name"]
                        act = pt["next_action"]
                        _autonomous_state.update({
                            "current_bundle_id": b["bundle_id"],
                            "current_project_id": pid,
                            "current_part_file": pfn,
                            "current_action": f"Pass {pass_num} OCR/Verify ({act}): {pfn}",
                        })
                        try:
                            need_clean_reocr = act in ("ocr_and_verify", "clean_reocr_and_verify")
                            tot_target_l = int(pt.get("target_total_lines") or 0)
                            doc_existing_l = int(pt.get("doc_lines_count") or 0)
                            # Fix #56: Smart Live-OCR Tier-1-First Bypass!
                            # When live capture already populated >=85% of document_lines (e.g. CommonUI Pt6
                            # with 26,253/26,617 lines), run fast Tier-1 deterministic verification FIRST (~60s)
                            # to lock in all already-100%-exact files, then surgically re-OCR ONLY frames covering
                            # still-unmatched files instead of wasting 75 min wiping and re-OCR'ing every frame!
                            if (
                                need_clean_reocr
                                and tot_target_l > 0
                                and doc_existing_l >= int(tot_target_l * 0.85)
                                and act != "clean_reocr_and_verify"
                            ):
                                await file_verification_swarm.verify_project_files(
                                    pid,
                                    run_rapidocr_on_missing=False,
                                    broadcast=True,
                                    fast_deterministic_only=True,
                                    skip_already_matched=True,
                                )
                                p_mid = await asyncio.to_thread(db.get_project, pid) or {}
                                cs_mid = p_mid.get("codescan_index") if isinstance(p_mid.get("codescan_index"), list) else []
                                rem_entries = [
                                    e for e in cs_mid
                                    if isinstance(e, dict)
                                    and int(e.get("file_number") or 0) > 0
                                    and str(e.get("verification_status") or "").lower() not in ("matched", "verified", "ok", "skipped")
                                ]
                                if rem_entries:
                                    from services.ocr_service import sequential_rescan_all_frames_task
                                    frs_mid = await asyncio.to_thread(db.get_frames, pid, False) or []
                                    # Fix #82: Missing-Lines-First Surgical Pickup!
                                    # When live OCR already populated >=85% of lines cleanly (e.g. analyzer_pt3 15,124/15,521 -> only 24/860 frames missing!),
                                    # OCR ONLY the frames covering missing lines first (up to 36x faster than rescanning all 860 frames!).
                                    doc_mid = await asyncio.to_thread(db.get_document_lines, pid) or {}
                                    miss_lns = [ln for ln in range(1, tot_target_l + 1) if ln not in doc_mid]
                                    miss_fids = [
                                        str(f.get("frame_id") or "")
                                        for f in frs_mid
                                        if str(f.get("frame_id") or "")
                                        and int(f.get("top_line") or 0) > 0
                                        and any(
                                            int(f.get("top_line") or 0) <= ln <= int(f.get("bottom_line") or 0)
                                            for ln in miss_lns
                                        )
                                    ] if miss_lns else []
                                    if miss_fids and len(miss_fids) < max(10, int(len(frs_mid) * 0.5)):
                                        surg_fids = miss_fids
                                    else:
                                        rem_ranges = [
                                            (
                                                int(e.get("startLine") or e.get("start_line") or 0) - 2,
                                                int(e.get("endLine") or e.get("end_line") or 0) + 2,
                                            )
                                            for e in rem_entries
                                        ]
                                        surg_fids = [
                                            str(f.get("frame_id") or "")
                                            for f in frs_mid
                                            if str(f.get("frame_id") or "")
                                            and int(f.get("top_line") or 0) > 0
                                            and any(
                                                not (int(f.get("bottom_line") or 0) < s or int(f.get("top_line") or 0) > e)
                                                for s, e in rem_ranges
                                            )
                                        ]
                                    if surg_fids:
                                        await sequential_rescan_all_frames_task(
                                            project_id=pid,
                                            frame_ids=surg_fids,
                                            clear_existing=False,
                                        )
                            elif need_clean_reocr:
                                await run_decoupled_part_ocr_reproduction_group(
                                    project_id=pid,
                                    clear_existing=(act == "clean_reocr_and_verify"),
                                    force_reocr=True,
                                    auto_export_markdown=True,
                                )
                            await file_verification_swarm.verify_project_files(
                                pid,
                                run_rapidocr_on_missing=True,
                                broadcast=True,
                                skip_already_matched=True,
                            )
                            await execute_dag_group_post_capture_analyzer(project_id=pid)
                            _autonomous_state["completed_actions"].append(f"OCR+Swarm+G5 completed: {pfn}")
                        except Exception as v_exc:
                            _autonomous_state["errors"].append(f"{pfn} ({act}): {v_exc}")

            # --- TRACK A: Live Pixel 8 Capture for all uncaptured / gapped parts ---
            # Smart priority ordering: capture normal source-code parts first and defer ultra-long
            # single-line wrapped base64/minified blobs (e.g. >50KB/line) to the end of the queue so
            # 1 base64 fixture never blocks 10 source-code parts from completing!
            if run_capture:
                _autonomous_state["current_phase"] = f"pass_{pass_num}_capture"
                matrix_cap = await asyncio.to_thread(compute_all_bundles_verification_matrix)
                _autonomous_state["matrix"] = matrix_cap
                cap_candidates: List[Tuple[int, int, str, Dict[str, Any]]] = []
                for b in matrix_cap.get("bundles", []):
                    if allowed_bundles and b["bundle_id"] not in allowed_bundles:
                        continue
                    for pt in b.get("parts", []):
                        if pt["capture_complete"]:
                            continue
                        p_row_c = db.get_project(pt["project_id"]) or {}
                        cs_c = p_row_c.get("codescan_index") if isinstance(p_row_c.get("codescan_index"), list) else []
                        cs_bytes = sum(int(e.get("bytes") or e.get("size") or e.get("chars") or 0) for e in cs_c if isinstance(e, dict))
                        decl_b = max(int(p_row_c.get("declared_part_bytes") or 0), cs_bytes)
                        t_lns = max(1, int(pt.get("target_total_lines") or 1))
                        if t_lns <= 25 and decl_b >= 200_000:
                            blob_tier = 2
                        elif any(
                            (int(e.get("bytes") or e.get("size") or e.get("chars") or 0) / max(1, int(e.get("lines") or 1))) >= 2000
                            or (int(e.get("bytes") or e.get("size") or e.get("chars") or 0) >= 50_000 and int(e.get("lines") or 1) <= 20)
                            for e in cs_c
                            if isinstance(e, dict)
                        ):
                            blob_tier = 1
                        else:
                            blob_tier = 0
                        cap_candidates.append((
                            blob_tier,
                            t_lns,
                            b["bundle_id"],
                            pt,
                        ))
                cap_candidates.sort(key=lambda item: (item[0], item[1]))
                for _blob_rank, _t_lns, b_id_c, pt in cap_candidates:
                        if _autonomous_state.get("stop_requested"):
                            break
                        pid = pt["project_id"]
                        pfn = pt["part_file_name"]
                        _autonomous_state.update({
                            "current_bundle_id": b_id_c,
                            "current_project_id": pid,
                            "current_part_file": pfn,
                            "current_action": f"Pass {pass_num} Capture G2->G3: {pfn}",
                        })
                        try:
                            if not await _wait_for_manual_pin_resolution_if_locked(serial):
                                break
                            await asyncio.to_thread(db.activate_project, pid)
                            await asyncio.to_thread(state.load_persisted_state)
                            cap_payload_orch = {
                                "capture_all_parts_before_ocr": False,
                                "per_part_ocr": bool(run_ocr_and_verify),
                                "capture_only": not bool(run_ocr_and_verify),
                                "auto_handoff_to_ocr_group": bool(run_ocr_and_verify),
                                "single_part_only": True,
                                "skip_completed_parts": True,
                            }
                            cap_res = await run_decoupled_continuous_part_worker(
                                serial=serial,
                                project_id=pid,
                                payload=cap_payload_orch,
                            )
                            if cap_res.get("lockout_protected"):
                                _autonomous_state["errors"].append(f"{pfn}: Teams PIN lockout tripped — waiting passively")
                                unlocked = await _wait_for_manual_pin_resolution_if_locked(serial)
                                if unlocked:
                                    cap_res = await run_decoupled_continuous_part_worker(
                                        serial=serial,
                                        project_id=pid,
                                        payload=cap_payload_orch,
                                    )
                            # Immediately run file-swarm + G5 verification on the newly captured part
                            if run_ocr_and_verify:
                                await file_verification_swarm.verify_project_files(
                                    pid,
                                    run_rapidocr_on_missing=True,
                                    broadcast=True,
                                )
                                await execute_dag_group_post_capture_analyzer(project_id=pid)
                            _autonomous_state["completed_actions"].append(f"Captured+Verified: {pfn}")
                        except Exception as c_exc:
                            _autonomous_state["errors"].append(f"{pfn} capture: {c_exc}")

        final_matrix = await asyncio.to_thread(compute_all_bundles_verification_matrix)
        _autonomous_state["matrix"] = final_matrix
        _autonomous_state["current_phase"] = "completed" if final_matrix.get("all_verified_100pct") else "finished_with_residuals"
        _autonomous_state["current_action"] = (
            f"Finished: {final_matrix['captured_parts']}/{final_matrix['total_parts']} parts captured · "
            f"{final_matrix['matched_files']}/{final_matrix['total_files']} files 100% attribute matched ({final_matrix['match_pct']}%)"
        )
        return get_autonomous_orchestrator_status(include_matrix=False)
    finally:
        _autonomous_state["running"] = False
        _autonomous_state["finished_at"] = datetime.now().isoformat()
        reset_current_session_id(tok)


def start_autonomous_all_bundles_background(**kwargs: Any) -> Dict[str, Any]:
    global _autonomous_task
    if _autonomous_task is not None and not _autonomous_task.done():
        return {
            "status": "already_running",
            **get_autonomous_orchestrator_status(include_matrix=False),
        }
    _autonomous_task = asyncio.create_task(run_autonomous_all_bundles_pipeline(**kwargs))
    return {
        "status": "started",
        **get_autonomous_orchestrator_status(include_matrix=False),
    }
