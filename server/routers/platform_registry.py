"""
FastAPI Router: Platform Master File Registry & Cross-Scan Diff API
(`server/routers/platform_registry.py`)

Exposes cumulative platform master store visibility and override controls across
the 7 canonical platform projects:
  1. GET  /api/platform/projects
  2. GET  /api/platform/projects/{platform_id}/files
  3. GET  /api/platform/scans/{scan_id}/diff
  4. POST /api/platform/projects/{platform_id}/files/override-skip
"""

import asyncio
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from fastapi import APIRouter, HTTPException, Query, Response
from pydantic import BaseModel

import db
from services import master_registry_service as mrs
from services import state

router = APIRouter(tags=["Platform Registry"])

_VALID_FILE_STATUS_FILTERS = frozenset({"all", "confirmed", "modified", "new", "auto_skipped"})


class OverrideSkipRequest(BaseModel):
    normalized_path: str
    project_id: Optional[str] = None
    force_recapture: bool = True
    force_confirm: bool = False
    scan_id: Optional[str] = None


def _canonicalize_path_for_platform(platform_project_id: str, raw_path: str) -> str:
    """
    Normalizes an incoming `normalized_path` so both platform-relative paths
    (`src/types.ts`) and root-prefixed VFS paths (`InsuranceApp/src/types.ts`)
    resolve cleanly to the platform-relative `normalized_path` (`src/types.ts`).
    """
    cleaned = db._normalize_platform_rel_path(str(raw_path or ""))
    if not cleaned:
        return ""
    resolved = db.resolve_platform_project_for_path(cleaned)
    if (
        isinstance(resolved, dict)
        and str(resolved.get("platform_project_id") or "") == platform_project_id
        and str(resolved.get("normalized_path") or "").strip()
    ):
        return str(resolved["normalized_path"]).strip()
    return cleaned


def _entry_matches_platform_path(
    entry: Dict[str, Any],
    *,
    platform_project_id: str,
    canonical_rel_path: str,
    raw_norm_path: str,
) -> bool:
    """Checks whether a `codescan_index` or `vfs_files` entry matches the target file path."""
    if not isinstance(entry, dict):
        return False
    target_canon_low = canonical_rel_path.lower()
    target_raw_low = raw_norm_path.lower()

    for key in ("platform_normalized_path", "normalized_path", "path"):
        val = db._normalize_platform_rel_path(str(entry.get(key) or ""))
        if not val:
            continue
        val_low = val.lower()
        if val_low == target_canon_low or val_low == target_raw_low:
            return True
        if _canonicalize_path_for_platform(platform_project_id, val).lower() == target_canon_low:
            return True
    return False


def _locate_vfs_file_for_override(
    *,
    platform_project_id: str,
    canonical_rel_path: str,
    raw_norm_path: str,
    project_id: Optional[str] = None,
) -> Tuple[Optional[str], Optional[Dict[str, Any]], Optional[List[Dict[str, Any]]]]:
    """
    Locates a VFS file dict for manual confirmation/promotion across:
      1. `state.analyzer_workspaces[project_id]["vfs_files"]`
      2. `db.get_vfs_files(project_id)`
      3. Fallback across all projects when `project_id` is omitted.
    Returns `(resolved_project_id, matched_vfs_entry, full_vfs_list)`.
    """
    candidate_pids: List[str] = []
    if project_id and str(project_id).strip():
        candidate_pids.append(str(project_id).strip())
    else:
        cur_pid = str(state.get_current_project_id() or "").strip()
        if cur_pid:
            candidate_pids.append(cur_pid)
        for proj in db.get_projects() or []:
            pid = str(proj.get("id") or "").strip()
            if pid and pid not in candidate_pids:
                candidate_pids.append(pid)

    ws_map = getattr(state, "analyzer_workspaces", {}) or {}
    for pid in candidate_pids:
        ws_vfs = (ws_map.get(pid) or {}).get("vfs_files")
        if isinstance(ws_vfs, list) and ws_vfs:
            for vf in ws_vfs:
                if _entry_matches_platform_path(
                    vf,
                    platform_project_id=platform_project_id,
                    canonical_rel_path=canonical_rel_path,
                    raw_norm_path=raw_norm_path,
                ):
                    return pid, vf, ws_vfs

        db_vfs = db.get_vfs_files(pid)
        if db_vfs:
            for vf in db_vfs:
                if _entry_matches_platform_path(
                    vf,
                    platform_project_id=platform_project_id,
                    canonical_rel_path=canonical_rel_path,
                    raw_norm_path=raw_norm_path,
                ):
                    return pid, vf, db_vfs

    return project_id, None, None


@router.get("/api/platform/projects")
async def list_platform_projects():
    """
    Returns all 7 seeded `platform_projects` with rolled-up cumulative stats:
    `total_master_files`, `confirmed_100pct_count`, `total_lines`, `total_bytes`,
    `last_scan_at`, and `latest_scan_summary` (`unchanged_skipped`, `modified`, `new`).
    """
    projects = await asyncio.to_thread(db.get_platform_projects_dashboard)
    totals = {
        "total_master_files": sum(int(p.get("total_master_files") or 0) for p in projects),
        "confirmed_100pct_count": sum(int(p.get("confirmed_100pct_count") or 0) for p in projects),
        "total_lines": sum(int(p.get("total_lines") or 0) for p in projects),
        "total_bytes": sum(int(p.get("total_bytes") or 0) for p in projects),
    }
    return {
        "status": "ok",
        "count": len(projects),
        "projects": projects,
        "totals": totals,
    }


@router.get("/api/platform/export-manifest")
async def export_platform_acquired_manifest(
    platform_id: Optional[List[str]] = Query(
        None,
        description="Optional platform_id(s), comma-separated or repeatable; omit to export all 7 platforms.",
    ),
    confirmed_only: bool = Query(True, description="Include only 100%-confirmed master files when true."),
    include_sha256: bool = Query(True, description="Include content sha256 digest for each file when true."),
    download: bool = Query(False, description="When true, returns attachment Content-Disposition JSON file."),
):
    """
    Exports the v1.0 acquired-files manifest of verified master file attributes so
    Analyzer can skip unchanged files during project/platform scans.
    """
    parsed_ids: List[str] = []
    if platform_id:
        seen_ids = set()
        for raw_item in platform_id:
            for part in str(raw_item or "").split(","):
                clean = part.strip()
                if clean and clean.lower() not in seen_ids:
                    seen_ids.add(clean.lower())
                    parsed_ids.append(clean)

    resolved_canonical_ids: List[str] = []
    if parsed_ids:
        for pid_tok in parsed_ids:
            proj_row = await asyncio.to_thread(db.get_platform_project, pid_tok)
            if proj_row is None:
                raise HTTPException(
                    status_code=404,
                    detail=f"Platform project '{pid_tok}' not found.",
                )
            cid = str(proj_row["platform_project_id"])
            if cid not in resolved_canonical_ids:
                resolved_canonical_ids.append(cid)

    manifest = await asyncio.to_thread(
        mrs.export_acquired_manifest,
        platform_ids=resolved_canonical_ids or None,
        confirmed_only=confirmed_only,
        include_sha256=include_sha256,
    )

    if download:
        if not resolved_canonical_ids:
            scope_slug = "all"
        elif len(resolved_canonical_ids) == 1:
            scope_slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", resolved_canonical_ids[0])
        else:
            joined = "_".join(sorted(resolved_canonical_ids))
            scope_slug = (
                re.sub(r"[^a-zA-Z0-9_-]+", "_", joined)
                if len(joined) <= 48
                else f"{len(resolved_canonical_ids)}_platforms"
            )
        date_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        filename = f"rehydrate_acquired_manifest_{scope_slug}_{date_str}.json"
        body_json = json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"
        return Response(
            content=body_json,
            media_type="application/json",
            headers={
                "Content-Disposition": f'attachment; filename="{filename}"',
            },
        )

    return manifest


@router.get("/api/platform/projects/{platform_id}/files")
async def list_platform_project_files(
    platform_id: str,
    status: str = Query("all", description="Filter: all | confirmed | modified | new | auto_skipped"),
    search: str = Query("", description="Case-insensitive substring filter"),
    scan_id: Optional[str] = Query(None, description="Optional map scan_id to scope/overlay"),
):
    """
    Returns the cumulative file list for a platform project with filtering by
    `status` (`all` | `confirmed` | `modified` | `new` | `auto_skipped`),
    `search`, and `scan_id`.
    """
    status_norm = str(status or "all").strip().lower()
    if status_norm not in _VALID_FILE_STATUS_FILTERS:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Invalid status '{status}'. Must be one of: "
                f"{', '.join(sorted(_VALID_FILE_STATUS_FILTERS))}."
            ),
        )

    platform_proj = await asyncio.to_thread(db.get_platform_project, platform_id)
    if platform_proj is None:
        raise HTTPException(
            status_code=404,
            detail=f"Platform project '{platform_id}' not found.",
        )

    ppid = str(platform_proj["platform_project_id"])
    files = await asyncio.to_thread(
        db.get_platform_project_files,
        ppid,
        status=status_norm,
        search=search,
        scan_id=scan_id,
    )
    return {
        "status": "ok",
        "platform_project_id": ppid,
        "platform_project": platform_proj,
        "filter": {
            "status": status_norm,
            "search": search,
            "scan_id": scan_id,
        },
        "count": len(files),
        "files": files,
    }


@router.get("/api/platform/scans/{scan_id}/diff")
async def get_platform_scan_diff_endpoint(scan_id: str):
    """
    Returns the full attribute-level comparison between an ingested `_map.md` scan
    and `platform_master_files`, including `lines_delta`, `bytes_delta`, and
    `chars_delta` for modified files.
    """
    diff_payload = await asyncio.to_thread(db.get_platform_scan_diff, scan_id)
    if diff_payload is None:
        raise HTTPException(
            status_code=404,
            detail=f"Platform map scan '{scan_id}' not found.",
        )
    return {
        "status": "ok",
        **diff_payload,
    }


@router.post("/api/platform/projects/{platform_id}/files/override-skip")
async def override_platform_file_skip(
    platform_id: str,
    req: OverrideSkipRequest,
):
    """
    Two-mode file override endpoint:
      - `force_recapture = True`: Unskips an auto-skipped master file on the project's
        `codescan_index` (and `directory_structure.file_ranges` / `multipart_bundle_state` /
        `platform_scan_file_audits`), forcing G3 (`part_capture_alignment`) to capture it.
      - `force_recapture = False`: Manually confirms and promotes a verified VFS file from
        `project_id` into `platform_master_files` and writes its verified copy to
        `server/storage/master_repo/<platform_id>/<normalized_path>`.
    """
    platform_proj = await asyncio.to_thread(db.get_platform_project, platform_id)
    if platform_proj is None:
        raise HTTPException(
            status_code=404,
            detail=f"Platform project '{platform_id}' not found.",
        )
    ppid = str(platform_proj["platform_project_id"])
    raw_norm = db._normalize_platform_rel_path(req.normalized_path)
    if not raw_norm:
        raise HTTPException(status_code=400, detail="normalized_path is required.")
    canonical_rel = _canonicalize_path_for_platform(ppid, raw_norm)

    if req.force_recapture:
        def _unskip_sync() -> Dict[str, Any]:
            target_projects: List[Dict[str, Any]] = []
            if req.project_id and str(req.project_id).strip():
                rec = db.get_project(str(req.project_id).strip())
                if rec is None:
                    raise HTTPException(
                        status_code=404,
                        detail=f"Project '{req.project_id}' not found.",
                    )
                target_projects.append(rec)
            else:
                target_projects = list(db.get_projects() or [])

            matched_proj: Optional[Dict[str, Any]] = None
            updated_idx: List[Dict[str, Any]] = []
            matched_entry: Optional[Dict[str, Any]] = None

            for proj in target_projects:
                idx_list = proj.get("codescan_index")
                if not isinstance(idx_list, list) or not idx_list:
                    continue
                found_here = False
                new_idx: List[Dict[str, Any]] = []
                for entry in idx_list:
                    if not isinstance(entry, dict):
                        continue
                    cp = dict(entry)
                    if not found_here and _entry_matches_platform_path(
                        cp,
                        platform_project_id=ppid,
                        canonical_rel_path=canonical_rel,
                        raw_norm_path=raw_norm,
                    ):
                        cp["skipped"] = False
                        cp["auto_skipped"] = False
                        cp["auto_skipped_master"] = False
                        cp["force_recapture"] = True
                        cp["skip_reason"] = ""
                        cp.pop("skipped_at", None)
                        if str(cp.get("verification_status") or "").lower() == "skipped":
                            cp["verification_status"] = "pending"
                        matched_entry = cp
                        found_here = True
                    new_idx.append(cp)
                if found_here:
                    matched_proj = proj
                    updated_idx = new_idx
                    break

            if matched_proj is None or matched_entry is None:
                raise HTTPException(
                    status_code=404,
                    detail=(
                        f"File '{canonical_rel}' was not found in codescan_index"
                        + (f" for project '{req.project_id}'." if req.project_id else ".")
                    ),
                )

            target_pid = str(matched_proj["id"])
            db.update_project_codescan_index(target_pid, updated_idx, merge=False)

            updated_ds = None
            if isinstance(matched_proj.get("directory_structure"), dict):
                updated_ds = mrs._sync_skip_flags_into_dir_struct(
                    matched_proj["directory_structure"],
                    updated_idx,
                )
                db.update_project_directory_structure(target_pid, updated_ds)

            # Sync in-memory multipart state & telemetry so active G3 / UI reflect immediately
            try:
                for pp in (state.multipart_bundle_state.get("predetermined_parts") or []):
                    if not isinstance(pp, dict):
                        continue
                    if (
                        str(pp.get("project_id") or "") == target_pid
                        or (
                            matched_proj.get("part_number")
                            and int(pp.get("part_number") or 0) == int(matched_proj["part_number"])
                            and str(state.multipart_bundle_state.get("bundle_id") or "")
                            == str(matched_proj.get("bundle_id") or "")
                        )
                    ):
                        pp["codescan_index"] = list(updated_idx)
                        if isinstance(updated_ds, dict):
                            pp["directory_structure"] = updated_ds
                if str(state.get_current_project_id() or "") == target_pid:
                    state.latest_telemetry["codescan_index"] = list(updated_idx)
            except Exception:
                pass

            audits_updated = db.update_scan_audit_auto_skip(
                ppid,
                canonical_rel,
                False,
                project_id=target_pid,
            )

            return {
                "project_id": target_pid,
                "bundle_id": str(matched_proj.get("bundle_id") or ""),
                "part_number": matched_proj.get("part_number"),
                "updated_entry": matched_entry,
                "updated_index": updated_idx,
                "audits_updated": audits_updated,
            }

        unskip_res = await asyncio.to_thread(_unskip_sync)
        try:
            await state.ws_manager.broadcast({
                "type": "codescan_index_updated",
                "project_id": unskip_res["project_id"],
                "part_number": unskip_res["part_number"],
                "codescan_index": unskip_res["updated_index"],
                "reason": "platform_registry_force_recapture",
            })
        except Exception:
            pass

        return {
            "status": "ok",
            "action": "force_recapture_unskipped",
            "platform_project_id": ppid,
            "normalized_path": canonical_rel,
            "project_id": unskip_res["project_id"],
            "force_recapture": True,
            "updated_entry": unskip_res["updated_entry"],
            "audits_updated": unskip_res["audits_updated"],
        }

    # force_recapture == False -> manually confirm & promote a verified VFS file into platform_master_files
    def _manual_promote_sync() -> Dict[str, Any]:
        resolved_pid, vf, full_vfs_list = _locate_vfs_file_for_override(
            platform_project_id=ppid,
            canonical_rel_path=canonical_rel,
            raw_norm_path=raw_norm,
            project_id=req.project_id,
        )
        if vf is None:
            raise HTTPException(
                status_code=404,
                detail=(
                    f"No VFS file found for '{canonical_rel}'"
                    + (f" in project '{req.project_id}'." if req.project_id else ".")
                ),
            )

        failed_checks: List[str] = []
        if not req.force_confirm:
            for flag_key, label in (
                ("markers_paired", "markers_paired"),
                ("lines_matches", "lines_matches"),
                ("size_matches", "size_matches"),
                ("chars_matches", "chars_matches"),
            ):
                if flag_key in vf and vf.get(flag_key) is False:
                    failed_checks.append(label)
        if failed_checks:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"VFS file '{canonical_rel}' failed verification gates ({', '.join(failed_checks)}); "
                    "pass force_confirm=true to override."
                ),
            )

        content = "" if vf.get("content") is None else str(vf.get("content"))
        content_sha256 = hashlib.sha256(content.encode("utf-8")).hexdigest()
        raw_vfs_path = str(vf.get("path") or vf.get("normalized_path") or canonical_rel)
        ext = str(vf.get("ext") or vf.get("type") or Path(canonical_rel).suffix or "").strip().lower()
        if ext and not ext.startswith("."):
            ext = "." + ext

        v_lines = (
            mrs._safe_int(vf.get("expected_lines"), 0)
            or mrs._safe_int(vf.get("actual_lines"), 0)
            or len(content.splitlines())
        )
        v_bytes = (
            mrs._safe_int(vf.get("expected_size"), 0)
            or mrs._safe_int(vf.get("actual_size"), 0)
            or len(content.encode("utf-8"))
        )
        v_chars = (
            mrs._safe_int(vf.get("expected_chars"), 0)
            or mrs._safe_int(vf.get("actual_chars"), 0)
            or len(content)
        )

        proj_rec = db.get_project(resolved_pid) if resolved_pid else None
        b_id = str((proj_rec or {}).get("bundle_id") or "")
        eff_scan_id = (
            str(req.scan_id or "").strip()
            or str(db.get_latest_map_scan_id(bundle_id=b_id) or "").strip()
            or None
        )
        now_iso = datetime.now().isoformat()

        upserted = db.upsert_confirmed_master_file(
            ppid,
            canonical_rel,
            content,
            full_path=raw_vfs_path,
            file_type=ext,
            declared_lines=v_lines,
            declared_bytes=v_bytes,
            declared_chars=v_chars,
            verified_lines=v_lines,
            verified_bytes=v_bytes,
            verified_chars=v_chars,
            content_sha256=content_sha256,
            verified_100pct=True,
            is_100pct_confirmed=1,
            materialize_to_disk=True,
            source_bundle_id=b_id or None,
            source_project_id=resolved_pid or None,
            last_verified_scan_id=eff_scan_id,
            confirmed_at=now_iso,
        )

        # Annotate VFS entry & persist updated VFS list
        vf["promoted_to_master"] = True
        vf["master_file_id"] = upserted.get("master_file_id")
        vf["master_disk_path"] = upserted.get("master_disk_path")
        vf["platform_project_id"] = ppid
        vf["platform_normalized_path"] = canonical_rel
        vf["content_sha256"] = upserted.get("content_sha256") or content_sha256
        if resolved_pid and isinstance(full_vfs_list, list):
            try:
                db.save_vfs_files(resolved_pid, full_vfs_list)
            except Exception:
                pass

        # Mirror master_file_id onto the project's codescan_index entry if present
        if proj_rec and isinstance(proj_rec.get("codescan_index"), list):
            idx_changed = False
            new_idx: List[Dict[str, Any]] = []
            for entry in proj_rec["codescan_index"]:
                if not isinstance(entry, dict):
                    continue
                cp = dict(entry)
                if _entry_matches_platform_path(
                    cp,
                    platform_project_id=ppid,
                    canonical_rel_path=canonical_rel,
                    raw_norm_path=raw_norm,
                ):
                    cp["master_file_id"] = upserted.get("master_file_id")
                    cp["master_disk_path"] = upserted.get("master_disk_path")
                    idx_changed = True
                new_idx.append(cp)
            if idx_changed and resolved_pid:
                try:
                    db.update_project_codescan_index(resolved_pid, new_idx, merge=False)
                except Exception:
                    pass

        return {
            "project_id": resolved_pid,
            "master_file": {
                "master_file_id": upserted.get("master_file_id"),
                "platform_project_id": ppid,
                "normalized_path": upserted.get("normalized_path"),
                "full_path": upserted.get("full_path"),
                "dir_path": upserted.get("dir_path"),
                "ext": upserted.get("file_type"),
                "master_disk_path": upserted.get("master_disk_path"),
                "content_sha256": upserted.get("content_sha256"),
                "verified_lines": int(upserted.get("verified_lines") or 0),
                "verified_bytes": int(upserted.get("verified_bytes") or 0),
                "verified_chars": int(upserted.get("verified_chars") or 0),
                "is_100pct_confirmed": bool(int(upserted.get("is_100pct_confirmed") or 0) == 1),
                "confirmed_at": upserted.get("confirmed_at"),
                "last_verified_scan_id": upserted.get("last_verified_scan_id"),
                "action": upserted.get("action"),
            },
        }

    promo_res = await asyncio.to_thread(_manual_promote_sync)
    return {
        "status": "ok",
        "action": "manually_promoted_to_master",
        "platform_project_id": ppid,
        "normalized_path": canonical_rel,
        "project_id": promo_res["project_id"],
        "force_recapture": False,
        "master_file": promo_res["master_file"],
    }
