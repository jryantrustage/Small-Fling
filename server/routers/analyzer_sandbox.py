"""
FastAPI Router (`server/routers/analyzer_sandbox.py`) for Post-Capture Analyzer & Sandbox Monaco VFS.

Endpoints:
  - `GET /api/analyzer/workspace/{project_id}`:
      Returns the VFS file tree, file contents, tag parse report, compiler diagnostics,
      and `global_md_line -> frame_id` mapping.
  - `POST /api/analyzer/workspace/{project_id}/file`:
      Saves edits made in Monaco back to both the sandbox VFS and the corresponding
      `state.document_lines` range, then re-runs incremental TypeScript AST validation.
  - `POST /api/analyzer/workspace/{project_id}/verify-line-from-frame`:
      Given a `global_md_line`, returns the cropped PNG slice from the original screen capture
      alongside the current OCR text and VLM re-transcription.
"""

import asyncio
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Query, Response

import db
from dag_nodes.sandbox_ide_node import (
    _sanitize_rel_path,
    build_line_to_frame_source_map,
    build_vfs_hierarchy_tree,
)
from routers.orchestration import execute_dag_group_post_capture_analyzer
from services import state
from services.accuracy_verifier import resolve_project_id
from services.analyzer_bridge import (
    DEFAULT_TSCONFIG,
    analyzer_bridge,
    verify_line_from_frame_slice_sync,
)

from services.ocr_post_processor import serialize_pre_compile_report_public

router = APIRouter(tags=["Analyzer Sandbox & Monaco VFS"])


def _compact_vfs_tree(nodes: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Strip bloated per-file diagnostic arrays from vfs_tree nodes while keeping error counts & attributes."""
    out: List[Dict[str, Any]] = []
    for n in (nodes or []):
        if not isinstance(n, dict):
            continue
        item = {k: v for k, v in n.items() if k not in ("diagnostics", "children")}
        if "diagnostics" in n and isinstance(n["diagnostics"], list):
            item.setdefault("error_count", len(n["diagnostics"]))
            item.setdefault("diagnostic_count", len(n["diagnostics"]))
        if isinstance(n.get("children"), list):
            item["children"] = _compact_vfs_tree(n["children"])
        out.append(item)
    return out


def _compact_hierarchical_line_map(hmap: Dict[str, Any]) -> Dict[str, Any]:
    """
    Return the high-level Bundle -> Part -> File hierarchy for the UI without serializing
    45,000+ per-line entries (which would exceed 125 MB in JSON). Per-frame and per-file
    line maps are served on-demand in <2ms via /frame-correlations and /reproduced-markdown-block.
    """
    if not isinstance(hmap, dict):
        return {}
    return {
        "bundle": hmap.get("bundle") or {},
        "parts": hmap.get("parts") or [],
        "by_frame_count": len(hmap.get("by_frame_id") or {}),
        "compact": True,
    }


def _compact_diff_files(diff_files: List[Dict[str, Any]], max_lines_per_file: int = 40) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for df in (diff_files or []):
        if not isinstance(df, dict):
            continue
        chg = df.get("changed_lines") or []
        ud = str(df.get("unified_diff") or "")
        item = dict(df)
        item["total_changed_lines"] = len(chg)
        if len(chg) > max_lines_per_file:
            item["changed_lines"] = chg[:max_lines_per_file]
            item["changed_lines_truncated"] = True
        if len(ud) > 4096:
            item["unified_diff"] = ud[:4096] + "\n... (unified diff truncated for UI performance) ..."
        out.append(item)
    return out


def _slim_diagnostic(d: Dict[str, Any]) -> Dict[str, Any]:
    """Strip bloated file-level `frame_ids` list (up to 10KB/diag) while preserving exact line `frame_id`."""
    if not isinstance(d, dict):
        return d
    return {k: v for k, v in d.items() if k != "frame_ids"}


def _slim_file_statuses(fs_map: Any) -> Dict[str, Any]:
    if not isinstance(fs_map, dict):
        return {}
    out: Dict[str, Any] = {}
    for fp, info in fs_map.items():
        if isinstance(info, dict):
            out[fp] = {
                k: v
                for k, v in info.items()
                if k not in ("diagnostics", "syntactic_diagnostics", "semantic_diagnostics")
            }
        else:
            out[fp] = info
    return out


def _compact_pre_compile_report(report: Dict[str, Any]) -> Dict[str, Any]:
    if not isinstance(report, dict):
        return {}
    out = {
        k: v
        for k, v in report.items()
        if k not in ("diff_files", "fixes") and not str(k).startswith("_")
    }
    fixes = report.get("fixes") or []
    out["total_fixes_count"] = len(fixes)
    out["fixes"] = fixes[:150]
    return out


def _format_workspace_response(project_id: str, ws: Dict[str, Any]) -> Dict[str, Any]:
    vfs_files: List[Dict[str, Any]] = ws.get("vfs_files") or []
    # Strip duplicate raw_content from HTTP vfs_files list (still retained in RAM on ws["vfs_files"])
    public_vfs_files = [
        {k: v for k, v in f.items() if k != "raw_content"}
        for f in vfs_files
        if isinstance(f, dict)
    ]
    comp_summary_raw = ws.get("compilation_summary") or {
        "total_files": len(vfs_files),
        "compilable_files": len(vfs_files),
        "syntax_errors_count": 0,
        "semantic_errors_count": 0,
        "auto_healed_lines_count": 0,
        "diagnostics": [],
        "syntactic_diagnostics": [],
        "semantic_diagnostics": [],
    }
    raw_diags = comp_summary_raw.get("diagnostics") or []
    raw_syn = comp_summary_raw.get("syntactic_diagnostics") or raw_diags
    raw_sem = comp_summary_raw.get("semantic_diagnostics") or []
    MAX_HTTP_DIAGS = 400
    capped_diags = [_slim_diagnostic(d) for d in raw_diags[:MAX_HTTP_DIAGS]]
    capped_syn = [_slim_diagnostic(d) for d in raw_syn[:MAX_HTTP_DIAGS]]
    capped_sem = [_slim_diagnostic(d) for d in raw_sem[:MAX_HTTP_DIAGS]]

    # Exact per-file AST error counts across ALL diagnostics (never affected by MAX_HTTP_DIAGS cap)
    file_diagnostics_counts: Dict[str, int] = {}
    for d in raw_diags:
        if isinstance(d, dict):
            fp_k = _sanitize_rel_path(d.get("normalized_path") or d.get("file") or "")
            if fp_k:
                file_diagnostics_counts[fp_k] = file_diagnostics_counts.get(fp_k, 0) + 1

    # Build slim compilation_summary without duplicated 13K diagnostic lists or bloated file_statuses
    comp_summary = {
        k: v
        for k, v in comp_summary_raw.items()
        if k not in ("diagnostics", "syntactic_diagnostics", "semantic_diagnostics", "diagnostics_by_file", "file_statuses")
    }
    comp_summary["file_statuses"] = _slim_file_statuses(comp_summary_raw.get("file_statuses"))
    comp_summary["total_diagnostics_count"] = len(raw_diags)
    comp_summary["diagnostics_truncated"] = len(raw_diags) > MAX_HTTP_DIAGS
    comp_summary["diagnostics"] = capped_diags

    repaired_tags = ws.get("repaired_tags") or []
    line_count_mismatches = ws.get("line_count_mismatches") or []
    size_mismatches = ws.get("size_mismatches") or []
    chars_mismatches = ws.get("chars_mismatches") or []
    metric_mismatches = ws.get("metric_mismatches") or []
    markers_summary = ws.get("markers_summary") or {}
    distinct_metrics_summary = ws.get("distinct_metrics_summary") or {}
    dir_tree = ws.get("directory_tree") or {}

    non_gen_files = [f for f in vfs_files if f.get("tag_status") != "generated"]
    if not distinct_metrics_summary and non_gen_files:
        distinct_metrics_summary = {
            "total_files": len(non_gen_files),
            "size_matched_count": sum(1 for f in non_gen_files if f.get("size_matches")),
            "size_mismatched_count": sum(1 for f in non_gen_files if not f.get("size_matches")),
            "lines_matched_count": sum(1 for f in non_gen_files if f.get("lines_matches")),
            "lines_mismatched_count": sum(1 for f in non_gen_files if not f.get("lines_matches")),
            "chars_matched_count": sum(1 for f in non_gen_files if f.get("chars_matches")),
            "chars_mismatched_count": sum(1 for f in non_gen_files if not f.get("chars_matches")),
            "markers_paired_count": sum(1 for f in non_gen_files if f.get("markers_paired", True)),
            "all_three_matched_count": sum(
                1 for f in non_gen_files
                if f.get("size_matches") and f.get("lines_matches") and f.get("chars_matches")
            ),
            "fully_verified_count": sum(1 for f in non_gen_files if f.get("all_metrics_match")),
        }

    tag_parse_report = {
        "total_files": len(non_gen_files),
        "total_vfs_files_with_generated": len(vfs_files),
        "repaired_tags_count": len(repaired_tags),
        "repaired_tags": repaired_tags[:100],
        "line_count_mismatches_count": len(line_count_mismatches),
        "line_count_mismatches": line_count_mismatches[:100],
        "size_mismatches_count": len(size_mismatches),
        "size_mismatches": size_mismatches[:100],
        "chars_mismatches_count": len(chars_mismatches),
        "chars_mismatches": chars_mismatches[:100],
        "metric_mismatches_count": len(metric_mismatches),
        "metric_mismatches": metric_mismatches[:100],
        "markers_summary": markers_summary,
        "distinct_metrics_summary": distinct_metrics_summary,
        "directory_tree": dir_tree,
        "sources": ws.get("sources") or [],
    }

    pre_compile_raw_pub = serialize_pre_compile_report_public(ws.get("pre_compile_report"))
    pre_compile_public = _compact_pre_compile_report(pre_compile_raw_pub)
    hier_map_full = ws.get("hierarchical_line_map") or ws.get("line_to_frame_map") or {}
    compact_hier_map = _compact_hierarchical_line_map(hier_map_full)
    dual_scores = ws.get("ocr_and_correction_scores") or pre_compile_raw_pub.get("scores") or {}
    diff_files_raw = ws.get("diff_files") or pre_compile_raw_pub.get("diff_files") or []
    diff_files = _compact_diff_files(diff_files_raw)
    filename_repairs = ws.get("filename_repairs") or pre_compile_raw_pub.get("filename_repairs") or []
    structural_anomalies = ws.get("structural_anomalies") or pre_compile_raw_pub.get("structural_anomalies") or []
    bundle_attr_audit = ws.get("bundle_attribute_audit") or pre_compile_raw_pub.get("bundle_attribute_audit") or {}
    root_cause_analyses = ws.get("root_cause_analyses") or []

    # Exclude heavy keys from spread so they cannot bloat the HTTP payload
    HEAVY_EXCLUDES = {
        "pre_compile_report", "hierarchical_line_map", "line_to_frame_map",
        "compilation_summary", "vfs_tree", "vfs_files", "files", "diff_files",
        "compiler_diagnostics", "syntactic_diagnostics", "semantic_diagnostics",
        "global_md_line_to_frame_id", "diagnostics_by_file",
    }
    safe_ws = {
        k: v
        for k, v in ws.items()
        if k not in HEAVY_EXCLUDES and not str(k).startswith("_")
    }
    return {
        **safe_ws,
        "status": "ok",
        "project_id": project_id,
        "vfs_tree": _compact_vfs_tree(ws.get("vfs_tree") or []),
        "vfs_files": public_vfs_files,
        "tag_parse_report": tag_parse_report,
        "compiler_diagnostics": capped_diags,
        "syntactic_diagnostics": capped_syn,
        "semantic_diagnostics": capped_sem,
        "file_diagnostics_counts": file_diagnostics_counts,
        "compilation_summary": comp_summary,
        "hierarchical_line_map": compact_hier_map,
        "pre_compile_report": pre_compile_public,
        "diff_files": diff_files,
        "filename_repairs": filename_repairs,
        "structural_anomalies": structural_anomalies,
        "ocr_and_correction_scores": dual_scores,
        "bundle_attribute_audit": bundle_attr_audit,
        "root_cause_analyses": root_cause_analyses,
    }


_workspace_response_cache: Dict[str, tuple] = {}
_workspace_json_bytes_cache: Dict[str, tuple] = {}


def _format_workspace_response_cached(project_id: str, ws: Dict[str, Any]) -> Dict[str, Any]:
    stamp = (
        ws.get("parsed_at"),
        ws.get("validated_at"),
        ws.get("materialized_at"),
        len(ws.get("vfs_files") or []),
    )
    cached = _workspace_response_cache.get(project_id)
    if cached and cached[0] == stamp:
        return cached[1]
    res = _format_workspace_response(project_id, ws)
    if len(_workspace_response_cache) >= 8:
        _workspace_response_cache.pop(next(iter(_workspace_response_cache)), None)
    _workspace_response_cache[project_id] = (stamp, res)
    return res


def _format_workspace_response_bytes_cached(project_id: str, ws: Dict[str, Any]) -> bytes:
    """Pre-encode large workspace JSON off the asyncio event loop so FastAPI never stalls in jsonable_encoder."""
    stamp = (
        ws.get("parsed_at"),
        ws.get("validated_at"),
        ws.get("materialized_at"),
        len(ws.get("vfs_files") or []),
    )
    cached = _workspace_json_bytes_cache.get(project_id)
    if cached and cached[0] == stamp:
        return cached[1]
    payload = _format_workspace_response_cached(project_id, ws)
    raw_bytes = json.dumps(payload, ensure_ascii=False, default=str).encode("utf-8")
    if len(_workspace_json_bytes_cache) >= 8:
        _workspace_json_bytes_cache.pop(next(iter(_workspace_json_bytes_cache)), None)
    _workspace_json_bytes_cache[project_id] = (stamp, raw_bytes)
    return raw_bytes


@router.get("/api/analyzer/workspace")
@router.get("/api/analyzer/workspace/{project_id}")
async def get_analyzer_workspace_endpoint(
    project_id: Optional[str] = None,
    refresh: bool = False,
):
    """
    Returns the VFS file tree, file contents, tag parse report, compiler diagnostics,
    and `global_md_line -> frame_id` mapping.
    """
    pid = resolve_project_id(project_id)
    workspaces = getattr(state, "analyzer_workspaces", {}) or {}
    ws = workspaces.get(pid) or workspaces.get(project_id or "")

    if refresh or not ws or not ws.get("vfs_tree"):
        _workspace_response_cache.pop(pid, None)
        _workspace_json_bytes_cache.pop(pid, None)
        await execute_dag_group_post_capture_analyzer(project_id=pid)
        workspaces = getattr(state, "analyzer_workspaces", {}) or {}
        ws = workspaces.get(pid) or workspaces.get("default") or {}

    raw_bytes = await asyncio.to_thread(_format_workspace_response_bytes_cached, pid, ws)
    return Response(content=raw_bytes, media_type="application/json")


@router.post("/api/analyzer/workspace/{project_id}/file")
@router.put("/api/analyzer/workspace/{project_id}/file")
@router.post("/api/analyzer/workspace/{project_id}")
async def save_analyzer_workspace_file_endpoint(
    project_id: str,
    payload: Dict[str, Any],
):
    """
    Saves edits made in Monaco back to both the sandbox VFS and the corresponding
    `state.document_lines` range, then re-runs incremental TypeScript AST validation.
    """
    pid = resolve_project_id(project_id)
    safe_project_id = re.sub(r"[^a-zA-Z0-9_\-.]", "_", pid or "default") or "default"

    raw_file_path = (payload.get("normalized_path") or payload.get("path") or payload.get("file") or "").strip()
    new_content = payload.get("content")
    sync_doc_lines = bool(payload.get("sync_document_lines", True))
    include_semantic = bool(payload.get("include_semantic", False))

    if not raw_file_path or new_content is None:
        # Full workspace rebuild requested
        res = await execute_dag_group_post_capture_analyzer(project_id=pid, payload=payload)
        ws = (getattr(state, "analyzer_workspaces", {}) or {}).get(pid) or {}
        formatted = _format_workspace_response(pid, ws)
        formatted["pipeline_result"] = res
        return formatted

    workspaces = getattr(state, "analyzer_workspaces", {}) or {}
    ws = workspaces.get(pid) or workspaces.get(safe_project_id)
    if not ws or not ws.get("vfs_files"):
        await execute_dag_group_post_capture_analyzer(project_id=pid)
        ws = (getattr(state, "analyzer_workspaces", {}) or {}).get(pid) or {}

    vfs_files: List[Dict[str, Any]] = list(ws.get("vfs_files") or [])
    norm_target = _sanitize_rel_path(raw_file_path)

    matched_entry: Optional[Dict[str, Any]] = None
    for f_entry in vfs_files:
        f_norm = _sanitize_rel_path(f_entry.get("normalized_path") or f_entry.get("path") or "")
        if f_norm == norm_target or f_entry.get("path") == raw_file_path:
            matched_entry = f_entry
            break

    new_content_str = str(new_content)
    new_lines = new_content_str.split("\n")
    updated_md_lines: List[int] = []

    if matched_entry is not None:
        start_md_line = int(matched_entry.get("start_md_line") or 0)
        old_actual_lines = int(matched_entry.get("actual_lines") or 0)
        matched_entry["content"] = new_content_str
        matched_entry["actual_lines"] = len(new_lines)
        matched_entry["actual_chars"] = len(new_content_str)
        expected_lines = int(matched_entry.get("expected_lines") or 0)
        matched_entry["line_count_delta"] = (len(new_lines) - expected_lines) if expected_lines > 0 else 0

        if start_md_line > 0 and sync_doc_lines:
            # Update the corresponding range in state.document_lines and SQLite
            default_fid = (
                matched_entry["source_frame_ids"][0]
                if matched_entry.get("source_frame_ids")
                else ""
            )
            max_span = max(old_actual_lines, len(new_lines))
            now_iso = datetime.now().isoformat()
            batch_dirty_lines = []
            for idx in range(1, len(new_lines) + 1):
                g_ln = start_md_line + idx
                ln_txt = new_lines[idx - 1]
                existing_ml = state.document_lines.get(g_ln)
                meta = (
                    getattr(existing_ml, "meta", {}).copy()
                    if (existing_ml and hasattr(existing_ml, "meta"))
                    else (dict(existing_ml) if isinstance(existing_ml, dict) else {})
                )
                fid = str(meta.get("frame_id") or default_fid)
                meta.update({
                    "line_number": g_ln,
                    "gutter_number": g_ln,
                    "frame_id": fid,
                    "status": "verified",
                    "edited_in_monaco": True,
                    "updated_at": now_iso,
                })
                state.document_lines[g_ln] = state.MasterLine(ln_txt, **meta)
                updated_md_lines.append(g_ln)
                batch_dirty_lines.append({
                    "line_number": g_ln,
                    "text": ln_txt,
                    "confidence": 1.0,
                    "frame_id": fid,
                    "verified": True,
                })
            if pid and pid != state.get_current_project_id() and batch_dirty_lines:
                try:
                    db.save_dirty_state_transaction(
                        pid,
                        dirty_lines=batch_dirty_lines,
                        deleted_lines=[],
                        cleared=False,
                        dirty_frames=[],
                        deleted_frames=[],
                        telemetry=None,
                    )
                except Exception:
                    pass
    else:
        matched_entry = {
            "index": len(vfs_files) + 1,
            "path": norm_target,
            "normalized_path": norm_target,
            "ext": Path(norm_target).suffix.lower(),
            "expected_lines": len(new_lines),
            "actual_lines": len(new_lines),
            "line_count_delta": 0,
            "content": new_content_str,
            "start_md_line": 0,
            "end_md_line": 0,
            "source_frame_ids": [],
            "tag_status": "edited",
        }
        vfs_files.append(matched_entry)

    # Materialize edited file to physical sandbox directory on disk
    project_root = Path(__file__).resolve().parent.parent.parent
    sandbox_dir = project_root / "server" / "storage" / "sandbox" / safe_project_id
    sandbox_dir.mkdir(parents=True, exist_ok=True)
    dest_file = (sandbox_dir / norm_target).resolve()
    if str(dest_file).startswith(str(sandbox_dir.resolve())):
        dest_file.parent.mkdir(parents=True, exist_ok=True)
        await asyncio.to_thread(dest_file.write_text, new_content_str, "utf-8")

    # Extract tsconfig from VFS if present
    tsconfig_obj = DEFAULT_TSCONFIG
    for f_item in vfs_files:
        if _sanitize_rel_path(f_item.get("normalized_path") or f_item.get("path") or "") == "tsconfig.json":
            try:
                tsconfig_obj = json.loads(f_item.get("content") or "{}")
            except Exception:
                tsconfig_obj = DEFAULT_TSCONFIG
            break

    # Re-run incremental TypeScript AST & semantic validation via analyzer_bridge
    ts_res = await analyzer_bridge.validate_files(
        files=vfs_files,
        tsconfig=tsconfig_obj,
        include_semantic_in_diagnostics=include_semantic,
        project_id=pid,
    )

    prev_comp = ws.get("compilation_summary") or {}
    compilation_summary = {
        "total_files": int(ts_res.get("total_files", len(vfs_files))),
        "compilable_files": int(ts_res.get("compilable_files", 0)),
        "syntax_errors_count": int(ts_res.get("syntax_errors_count", 0)),
        "semantic_errors_count": int(ts_res.get("semantic_errors_count", 0)),
        "auto_healed_lines_count": int(prev_comp.get("auto_healed_lines_count", 0)),
        "healed_lines": prev_comp.get("healed_lines", []),
        "typescript_version": ts_res.get("typescript_version", ""),
        "diagnostics": ts_res.get("diagnostics", []),
        "syntactic_diagnostics": ts_res.get("syntactic_diagnostics", []),
        "semantic_diagnostics": ts_res.get("semantic_diagnostics", []),
        "file_statuses": ts_res.get("file_statuses", {}),
    }

    diagnostics_by_file: Dict[str, List[Dict[str, Any]]] = {}
    for diag in compilation_summary["diagnostics"]:
        fp = _sanitize_rel_path(diag.get("normalized_path") or diag.get("file") or "")
        if fp:
            diagnostics_by_file.setdefault(fp, []).append(diag)

    vfs_tree = build_vfs_hierarchy_tree(vfs_files, diagnostics_by_file)
    source_map = build_line_to_frame_source_map(vfs_files)

    ws.update({
        "updated_at": datetime.now().isoformat(),
        "vfs_files": vfs_files,
        "vfs_tree": vfs_tree,
        "compilation_summary": compilation_summary,
        "line_to_frame_map": source_map,
        "_vfs_dirty": True,
    })
    state.analyzer_workspaces[pid] = ws
    state.analyzer_workspaces[safe_project_id] = ws
    if pid:
        try:
            db.save_vfs_files(pid, vfs_files)
            ws["_vfs_dirty"] = False
        except Exception:
            pass

    try:
        await asyncio.to_thread(state.save_persisted_state)
    except Exception:
        pass

    _workspace_response_cache.pop(pid, None)
    _workspace_json_bytes_cache.pop(pid, None)
    formatted = await asyncio.to_thread(_format_workspace_response_cached, pid, ws)
    formatted["updated_file"] = norm_target
    formatted["updated_global_md_lines"] = updated_md_lines
    formatted["file_diagnostics"] = diagnostics_by_file.get(norm_target, [])
    return formatted


@router.post("/api/analyzer/workspace/{project_id}/verify-line-from-frame")
async def verify_line_from_frame_endpoint(
    project_id: str,
    payload: Optional[Dict[str, Any]] = None,
    global_md_line: Optional[int] = Query(None),
    frame_id: Optional[str] = Query(None),
    run_vlm: bool = Query(True),
    apply_patch: bool = Query(False),
):
    """
    Given a `global_md_line`, returns the cropped PNG slice from the original screen capture
    alongside the current OCR text and VLM re-transcription.
    """
    payload = payload or {}
    target_md_line = payload.get("global_md_line") if "global_md_line" in payload else global_md_line
    if target_md_line is None:
        target_md_line = payload.get("line_number") or payload.get("line")
    if target_md_line is None or int(target_md_line) <= 0:
        raise HTTPException(status_code=400, detail="Valid 'global_md_line' (>= 1) is required.")

    fid_override = payload.get("frame_id") or frame_id
    should_run_vlm = bool(payload.get("run_vlm", run_vlm))
    should_apply = bool(payload.get("apply_patch", apply_patch))

    res = await asyncio.to_thread(
        verify_line_from_frame_slice_sync,
        project_id=project_id,
        global_md_line=int(target_md_line),
        frame_id_override=fid_override,
        run_vlm=should_run_vlm,
        apply_patch=should_apply,
    )
    return res


@router.post("/api/analyzer/workspace/{project_id}/run-pre-compile-fixes")
async def run_pre_compile_fixes_endpoint(
    project_id: str,
    payload: Optional[Dict[str, Any]] = None,
):
    """
    Runs the full Phase 3 pre-compile OCR validation, hierarchical Part->File->Line<->Gutter
    correlation, auto-substitution, AST compile-check, diff generation, and dual scoring pipeline.
    """
    pid = resolve_project_id(project_id)
    req_payload = dict(payload or {})
    req_payload["project_id"] = pid
    pipeline_res = await execute_dag_group_post_capture_analyzer(project_id=pid, payload=req_payload)
    ws = (getattr(state, "analyzer_workspaces", {}) or {}).get(pid) or (getattr(state, "analyzer_workspaces", {}) or {}).get("default") or {}
    _workspace_response_cache.pop(pid, None)
    _workspace_json_bytes_cache.pop(pid, None)
    formatted = await asyncio.to_thread(_format_workspace_response_cached, pid, ws)
    formatted["pipeline_result"] = {
        "status": pipeline_res.get("status"),
        "project_id": pid,
    }
    return formatted


@router.get("/api/analyzer/workspace/{project_id}/line-correlation")
async def get_line_correlation_endpoint(
    project_id: str,
    file_path: Optional[str] = Query(None),
    file_line: Optional[int] = Query(None),
    bundle_line: Optional[int] = Query(None),
    part_number: Optional[int] = Query(None),
    part_line: Optional[int] = Query(None),
    frame_id: Optional[str] = Query(None),
):
    """
    Correlates between:
      - VFS file line `(file_path, file_line)`
      - Bundle global markdown line `bundle_line`
      - Bundle part line `(part_number, part_line)`
      - Source image frame & physical gutter `frame_id`
    """
    pid = resolve_project_id(project_id)
    workspaces = getattr(state, "analyzer_workspaces", {}) or {}
    ws = workspaces.get(pid) or workspaces.get(project_id) or workspaces.get("default") or {}
    if not ws.get("hierarchical_line_map"):
        await execute_dag_group_post_capture_analyzer(project_id=pid)
        ws = (getattr(state, "analyzer_workspaces", {}) or {}).get(pid) or {}

    hmap = ws.get("hierarchical_line_map") or ws.get("line_to_frame_map") or {}
    record = None

    if file_path and file_line:
        norm = _sanitize_rel_path(file_path)
        file_lines_map = (hmap.get("by_file") or {}).get(norm) or {}
        record = file_lines_map.get(int(file_line)) or file_lines_map.get(str(file_line))
    elif bundle_line:
        bmap = hmap.get("by_bundle_line") or hmap.get("by_md_line") or {}
        record = bmap.get(int(bundle_line)) or bmap.get(str(bundle_line))
    elif part_number and part_line:
        pmap = hmap.get("by_part_line") or {}
        record = pmap.get(f"part{int(part_number)}:{int(part_line)}")
    elif frame_id:
        fmap = hmap.get("by_frame") or {}
        return {
            "status": "ok",
            "project_id": pid,
            "frame_correlation": fmap.get(frame_id),
            "bundle": hmap.get("bundle") or {},
        }

    return {
        "status": "ok",
        "project_id": pid,
        "correlation": record,
        "bundle": hmap.get("bundle") or {},
    }


@router.get("/api/analyzer/workspace/{project_id}/reproduced-markdown-block")
async def get_reproduced_markdown_block_endpoint(
    project_id: str,
    file_path: str = Query(...),
    max_lines: int = Query(400),
    focus_file_line: Optional[int] = Query(default=None),
    focus_bundle_line: Optional[int] = Query(default=None),
):
    """
    Returns the exact Reproduced Markdown block (`### N.`, `CODESCAN_FILE_START`, code fence,
    code lines, closing fence, `CODESCAN_FILE_END`) for a given VFS `file_path`, with EVERY
    line correlated to:
      - `part_number`, `part_line` (Original Gutter `#` in that Part's PNG frame)
      - `bundle_line` (Global stitched markdown line `#`)
      - `file_line` (1-based CODESCAN VFS file line `#`, null for marker/fence rows)
      - `frame_id`, `page_index`, `has_fix`, `has_ts_error`, `vfs_text`
    Supports optional `focus_file_line` / `focus_bundle_line` window centering for large files,
    and powers bidirectional Reproduced Markdown <-> OCR Line Inspector selection sync.
    """
    pid = resolve_project_id(project_id)
    workspaces = getattr(state, "analyzer_workspaces", {}) or {}
    ws = workspaces.get(pid) or workspaces.get(project_id) or workspaces.get("default") or {}
    if not ws.get("vfs_files"):
        await execute_dag_group_post_capture_analyzer(project_id=pid)
        ws = (getattr(state, "analyzer_workspaces", {}) or {}).get(pid) or workspaces.get("default") or {}

    norm_target = _sanitize_rel_path(file_path)
    vfs_entry = next(
        (
            f
            for f in (ws.get("vfs_files") or [])
            if _sanitize_rel_path(f.get("normalized_path") or f.get("path") or "") == norm_target
        ),
        None,
    )
    if not vfs_entry:
        raise HTTPException(status_code=404, detail=f"VFS file '{file_path}' not found in workspace.")

    hmap = ws.get("hierarchical_line_map") or {}
    file_hmap = (hmap.get("by_file") or {}).get(norm_target) or {}
    stitched_md: List[str] = ws.get("_stitched_md_lines") or []
    vfs_lines = (vfs_entry.get("content") or "").split("\n")
    raw_lines = (vfs_entry.get("raw_content") or vfs_entry.get("content") or "").split("\n")

    tag_start = int(vfs_entry.get("tag_start_md_line") or vfs_entry.get("start_md_line") or 1)
    content_start = int(vfs_entry.get("start_md_line") or tag_start) + 1
    end_md = int(vfs_entry.get("end_md_line") or (content_start + len(vfs_lines)))
    part_num = int(vfs_entry.get("part_number") or 1)
    part_start_offset = 0
    part_pid_default = ""
    for seg in (hmap.get("parts") or []):
        if int(seg.get("part_number") or 0) == part_num:
            part_start_offset = int(seg.get("bundle_start_line") or 1) - 1
            part_pid_default = str(seg.get("project_id") or "")
            break
    if not part_pid_default:
        part_pid_default = str((ws.get("_part_project_ids") or {}).get(part_num) or (ws.get("_part_project_ids") or {}).get(str(part_num)) or "")

    l2f_raw = ws.get("line_to_frame_map") or {}
    l2f_by_md = l2f_raw.get("by_md_line") if isinstance(l2f_raw, dict) and isinstance(l2f_raw.get("by_md_line"), dict) else (l2f_raw if isinstance(l2f_raw, dict) else {})
    g2f_map = ws.get("global_md_line_to_frame") or ws.get("global_md_line_to_frame_id") or {}
    src_frames: List[str] = list(vfs_entry.get("source_frame_ids") or [])
    parsed_src_frames: List[tuple] = []
    for sfid in src_frames:
        m = re.match(r"^frame_(\d+)_(\d+)", str(sfid))
        if m:
            parsed_src_frames.append((int(m.group(1)), int(m.group(2)), str(sfid)))

    def _resolve_frame_meta(b_ln: int, p_ln: int, h_rec: Optional[Dict[str, Any]]) -> tuple:
        fid = str((h_rec or {}).get("frame_id") or "")
        pg = int((h_rec or {}).get("page_index") or 0)
        ppid = str((h_rec or {}).get("part_project_id") or part_pid_default or "")
        if not fid:
            lrec = l2f_by_md.get(b_ln) or l2f_by_md.get(str(b_ln)) or g2f_map.get(b_ln) or g2f_map.get(str(b_ln))
            if isinstance(lrec, dict):
                fid = str(lrec.get("frame_id") or "")
                pg = pg or int(lrec.get("page_index") or 0)
            elif isinstance(lrec, str):
                fid = lrec
        if not fid and parsed_src_frames:
            for t_lo, t_hi, sfid in parsed_src_frames:
                if t_lo <= p_ln <= t_hi:
                    fid = sfid
                    break
        if not fid and src_frames:
            fid = str(src_frames[-1] if b_ln >= end_md else src_frames[0])
        return fid, pg, ppid

    err_lines = {
        int(d.get("file_line") or d.get("line") or 0)
        for d in ((ws.get("compilation_summary") or {}).get("diagnostics") or [])
        if _sanitize_rel_path(d.get("normalized_path") or d.get("file") or "") == norm_target
    }

    span_start = max(1, tag_start - 2)
    span_end = min(len(stitched_md), max(end_md + 1, content_start + len(vfs_lines) + 1)) if stitched_md else end_md + 1
    win_cap = max(40, int(max_lines))

    win_start = span_start
    win_end = min(span_end, span_start + win_cap - 1)
    target_focus_b_ln: Optional[int] = None
    if focus_bundle_line is not None and int(focus_bundle_line) > 0:
        target_focus_b_ln = int(focus_bundle_line)
    elif focus_file_line is not None and int(focus_file_line) > 0:
        target_focus_b_ln = content_start + int(focus_file_line) - 1

    if target_focus_b_ln is not None and span_end > span_start and (target_focus_b_ln < win_start or target_focus_b_ln > win_end):
        clamped_focus = max(span_start, min(span_end, target_focus_b_ln))
        win_start = max(span_start, min(max(span_start, span_end - win_cap + 1), clamped_focus - win_cap // 2))
        win_end = min(span_end, win_start + win_cap - 1)

    rows: List[Dict[str, Any]] = []
    if stitched_md and span_start <= span_end:
        for b_ln in range(win_start, win_end + 1):
            raw_txt = stitched_md[b_ln - 1]
            st_t = raw_txt.strip()
            p_ln = max(1, b_ln - part_start_offset)
            f_ln: Optional[int] = None
            kind = "context"
            vfs_txt: Optional[str] = None
            h_rec = None

            if "CODESCAN_FILE_START" in st_t:
                kind = "start_tag"
            elif "CODESCAN_FILE_END" in st_t:
                kind = "end_tag"
            elif re.match(r"^#{2,4}\s*[\doOlI]+\.", st_t):
                kind = "heading"
            elif b_ln == content_start - 1 and st_t:
                kind = "fence_open"
            elif b_ln >= content_start and (b_ln - content_start + 1) <= len(vfs_lines):
                f_ln = b_ln - content_start + 1
                kind = "code"
                vfs_txt = vfs_lines[f_ln - 1]
                h_rec = file_hmap.get(f_ln) or file_hmap.get(str(f_ln))
            elif st_t.startswith("```"):
                kind = "fence_close"

            if h_rec is None:
                h_rec = (hmap.get("by_bundle_line") or {}).get(b_ln) or (hmap.get("by_bundle_line") or {}).get(str(b_ln))

            res_p_ln = int((h_rec or {}).get("part_line") or p_ln)
            res_gutter_ln = int((h_rec or {}).get("image_gutter_line") or res_p_ln)
            res_fid, res_pg, res_ppid = _resolve_frame_meta(b_ln, res_p_ln, h_rec)

            rows.append({
                "bundle_line": b_ln,
                "part_number": part_num,
                "part_line": res_p_ln,
                "image_gutter_line": res_gutter_ln,
                "file_line": f_ln,
                "kind": kind,
                "raw_text": raw_txt,
                "vfs_text": vfs_txt,
                "changed": bool(vfs_txt is not None and vfs_txt != raw_txt),
                "frame_id": res_fid,
                "page_index": res_pg,
                "part_project_id": res_ppid,
                "has_fix": bool((h_rec or {}).get("fix_count") or (vfs_txt is not None and vfs_txt != raw_txt)),
                "has_ts_error": bool(f_ln and f_ln in err_lines),
            })
    else:
        # Fallback synthesis from raw_content + vfs_lines when stitched markdown wasn't kept in memory
        start_idx_l = 1
        if focus_file_line is not None and int(focus_file_line) > win_cap:
            start_idx_l = max(1, min(max(1, len(vfs_lines) - win_cap + 1), int(focus_file_line) - win_cap // 2))
        elif focus_bundle_line is not None and int(focus_bundle_line) >= content_start + win_cap:
            approx_fl = int(focus_bundle_line) - content_start + 1
            start_idx_l = max(1, min(max(1, len(vfs_lines) - win_cap + 1), approx_fl - win_cap // 2))
        end_idx_l = min(len(vfs_lines), start_idx_l + win_cap - 1)

        if start_idx_l == 1:
            tag_p_ln = max(1, tag_start - part_start_offset)
            tag_fid, tag_pg, tag_ppid = _resolve_frame_meta(tag_start, tag_p_ln, None)
            rows.append({
                "bundle_line": tag_start,
                "part_number": part_num,
                "part_line": tag_p_ln,
                "image_gutter_line": tag_p_ln,
                "file_line": None,
                "kind": "start_tag",
                "raw_text": f'<!-- CODESCAN_FILE_START path="{vfs_entry.get("path")}" type="{vfs_entry.get("ext")}" size="{vfs_entry.get("expected_size", 0)}" lines="{vfs_entry.get("expected_lines", 0)}" chars="{vfs_entry.get("expected_chars", 0)}" -->',
                "vfs_text": None,
                "changed": False,
                "frame_id": tag_fid,
                "page_index": tag_pg,
                "part_project_id": tag_ppid,
                "has_fix": False,
                "has_ts_error": False,
            })
        for idx_l in range(start_idx_l, end_idx_l + 1):
            v_txt = vfs_lines[idx_l - 1]
            b_ln = content_start + idx_l - 1
            h_rec = file_hmap.get(idx_l) or file_hmap.get(str(idx_l)) or {}
            r_txt = raw_lines[idx_l - 1] if (idx_l - 1) < len(raw_lines) else v_txt
            p_ln = int(h_rec.get("part_line") or max(1, b_ln - part_start_offset))
            res_fid, res_pg, res_ppid = _resolve_frame_meta(b_ln, p_ln, h_rec)
            rows.append({
                "bundle_line": b_ln,
                "part_number": part_num,
                "part_line": p_ln,
                "image_gutter_line": int(h_rec.get("image_gutter_line") or p_ln),
                "file_line": idx_l,
                "kind": "code",
                "raw_text": r_txt,
                "vfs_text": v_txt,
                "changed": v_txt != r_txt,
                "frame_id": res_fid,
                "page_index": res_pg,
                "part_project_id": res_ppid,
                "has_fix": bool(h_rec.get("fix_count") or v_txt != r_txt),
                "has_ts_error": idx_l in err_lines,
            })
        win_start = rows[0]["bundle_line"] if rows else span_start
        win_end = rows[-1]["bundle_line"] if rows else span_end

    return {
        "status": "ok",
        "project_id": pid,
        "file_path": norm_target,
        "part_number": part_num,
        "tag_start_md_line": tag_start,
        "end_md_line": end_md,
        "window_start_bundle_line": win_start,
        "window_end_bundle_line": win_end,
        "expected_size": int(vfs_entry.get("expected_size") or vfs_entry.get("size") or 0),
        "actual_size": int(vfs_entry.get("actual_size") or 0),
        "expected_lines": int(vfs_entry.get("expected_lines") or 0),
        "actual_lines": int(vfs_entry.get("actual_lines") or len(vfs_lines)),
        "expected_chars": int(vfs_entry.get("expected_chars") or 0),
        "actual_chars": int(vfs_entry.get("actual_chars") or 0),
        "total_file_lines": len(vfs_lines),
        "truncated": len(vfs_lines) > win_cap,
        "rows": rows,
    }


@router.get("/api/analyzer/workspace/{project_id}/frame-correlations")
async def get_frame_or_file_correlations_endpoint(
    project_id: str,
    frame_id: Optional[str] = Query(default=None),
    part_project_id: Optional[str] = Query(default=None),
    top_line: Optional[int] = Query(default=None),
    bottom_line: Optional[int] = Query(default=None),
    file_path: Optional[str] = Query(default=None),
):
    """
    Ultra-fast (~2-10 KB, <2ms) on-demand line correlation lookup for:
      - Active frame in OCR Line Inspector (`frame_id` + `part_project_id` + `top_line..bottom_line`)
      - Active file in VFS Code Editor (`file_path`)
    Avoids transferring 45,000+ line records over HTTP on every workspace load.
    """
    pid = resolve_project_id(project_id)
    workspaces = getattr(state, "analyzer_workspaces", {}) or {}
    ws = workspaces.get(pid) or workspaces.get(project_id) or workspaces.get("default") or {}
    hmap = ws.get("hierarchical_line_map") or {}
    dual_scores = ws.get("ocr_and_correction_scores") or {}

    # Lightweight score header without huge per_file_scores map
    slim_scores = None
    if isinstance(dual_scores, dict) and dual_scores.get("raw_ocr_score_pct") is not None:
        slim_scores = {
            k: v
            for k, v in dual_scores.items()
            if k != "per_file_scores"
        }

    lines_by_gutter: Dict[str, Any] = {}
    if top_line is not None and bottom_line is not None and bottom_line >= top_line:
        by_part = hmap.get("by_part_line") or {}
        by_bundle = hmap.get("by_bundle_line") or hmap.get("by_md_line") or {}
        by_frame = hmap.get("by_frame") or hmap.get("by_frame_id") or {}
        # Resolve part_number from frame_id first, then part_project_id
        target_part_num: Optional[int] = None
        if frame_id:
            f_meta = by_frame.get(frame_id)
            if isinstance(f_meta, dict) and f_meta.get("part_number"):
                target_part_num = int(f_meta["part_number"])
        if target_part_num is None and part_project_id:
            for p_num_k, p_pid in (ws.get("_part_project_ids") or {}).items():
                if str(p_pid) == str(part_project_id):
                    target_part_num = int(p_num_k)
                    break
        if target_part_num is None and part_project_id:
            for seg in (hmap.get("parts") or []):
                if str(seg.get("project_id") or "") == str(part_project_id) and seg.get("part_number"):
                    target_part_num = int(seg["part_number"])
                    break

        lo = max(1, int(top_line))
        hi = min(lo + 200, int(bottom_line))
        for ln in range(lo, hi + 1):
            rec = None
            if target_part_num is not None:
                rec = by_part.get(f"part{target_part_num}:{ln}") or by_part.get(f"{target_part_num}:{ln}")
            else:
                rec = (
                    by_part.get(f"part2:{ln}")
                    or by_part.get(f"part1:{ln}")
                    or by_part.get(f"2:{ln}")
                    or by_part.get(f"1:{ln}")
                    or by_bundle.get(ln)
                    or by_bundle.get(str(ln))
                )
            if isinstance(rec, dict):
                lines_by_gutter[str(ln)] = {
                    k: v
                    for k, v in rec.items()
                    if k not in ("gutter_bbox", "line_bbox", "code_bbox")
                }

    file_lines: Dict[str, Any] = {}
    if file_path:
        norm_fp = _sanitize_rel_path(file_path)
        raw_fl = (hmap.get("by_file") or {}).get(norm_fp) or {}
        for fl_k, rec in raw_fl.items():
            if isinstance(rec, dict):
                file_lines[str(fl_k)] = {
                    k: v
                    for k, v in rec.items()
                    if k not in ("gutter_bbox", "line_bbox", "code_bbox")
                }

    return {
        "status": "ok",
        "project_id": pid,
        "lines_by_gutter": lines_by_gutter,
        "file_lines": file_lines,
        "ocr_and_correction_scores": slim_scores,
    }


def _compute_file_accuracy_and_variance(
    *,
    expected_size: int,
    actual_size: int,
    expected_lines: int,
    actual_lines: int,
    expected_chars: int,
    actual_chars: int,
    markers_paired: bool,
    size_matches: bool,
    lines_matches: bool,
    chars_matches: bool,
    ast_error_count: int,
    has_images: bool,
    ocr_parsed: bool,
) -> Dict[str, Any]:
    """Computes deterministic reproduction accuracy %, variance %, variance tags, 100%-parsed flag, and canonical status."""
    variance_kinds: List[str] = []
    if ocr_parsed:
        if not markers_paired:
            variance_kinds.append("markers")
        if expected_lines > 0 and not lines_matches:
            variance_kinds.append("lines")
        if expected_size > 0 and not size_matches:
            variance_kinds.append("size")
        if expected_chars > 0 and not chars_matches:
            variance_kinds.append("chars")
    if ast_error_count > 0:
        variance_kinds.append("ast")

    parsed_100pct = bool(
        ocr_parsed
        and markers_paired
        and (expected_lines <= 0 or lines_matches)
        and (expected_size <= 0 or size_matches)
        and (expected_chars <= 0 or chars_matches)
    )

    if not ocr_parsed:
        accuracy_pct = 0.0
    else:
        ratios: List[float] = []
        if expected_lines > 0:
            ratios.append(max(0.0, 1.0 - abs(actual_lines - expected_lines) / float(expected_lines)))
        if expected_size > 0:
            ratios.append(max(0.0, 1.0 - abs(actual_size - expected_size) / float(expected_size)))
        if expected_chars > 0:
            ratios.append(max(0.0, 1.0 - abs(actual_chars - expected_chars) / float(expected_chars)))
        if not ratios:
            accuracy_pct = 100.0 if markers_paired else 50.0
        else:
            raw_acc = (sum(ratios) / len(ratios)) * 100.0
            if not markers_paired:
                raw_acc *= 0.85
            accuracy_pct = round(max(0.0, min(100.0, raw_acc)), 2)

    variance_pct = round(max(0.0, 100.0 - accuracy_pct), 2)

    if parsed_100pct and ast_error_count == 0:
        status = "success"
    elif ocr_parsed and (variance_kinds or not parsed_100pct):
        status = "failure"
    elif ocr_parsed:
        status = "ocr_parsed"
    elif has_images:
        status = "images"
    else:
        status = "pending"

    return {
        "parsed_100pct": parsed_100pct,
        "accuracy_pct": accuracy_pct,
        "variance_pct": variance_pct,
        "variance_kinds": variance_kinds,
        "status": status,
    }


@router.get("/api/analyzer/workspace/{project_id}/file-ast")
async def get_selected_file_ast_endpoint(
    project_id: str,
    file_path: str = Query(..., description="Normalized relative VFS path"),
):
    """
    Returns isolated AST parsing diagnostics, raw OCR pre-fix text (for Monaco DiffView),
    and 100%-parsed verification attributes strictly scoped to the selected `file_path`.
    """
    pid = resolve_project_id(project_id)
    workspaces = getattr(state, "analyzer_workspaces", {}) or {}
    ws = workspaces.get(pid) or workspaces.get(project_id) or workspaces.get("default") or {}
    if not ws.get("vfs_files"):
        await execute_dag_group_post_capture_analyzer(project_id=pid)
        ws = (getattr(state, "analyzer_workspaces", {}) or {}).get(pid) or workspaces.get("default") or {}

    norm_target = _sanitize_rel_path(file_path)
    vfs_entry = next(
        (
            f
            for f in (ws.get("vfs_files") or [])
            if _sanitize_rel_path(f.get("normalized_path") or f.get("path") or "") == norm_target
        ),
        None,
    )
    if not vfs_entry:
        raise HTTPException(status_code=404, detail=f"VFS file '{file_path}' not found in workspace.")

    comp_raw = ws.get("compilation_summary") or {}
    all_diags = comp_raw.get("diagnostics") or []
    all_syn = comp_raw.get("syntactic_diagnostics") or all_diags
    all_sem = comp_raw.get("semantic_diagnostics") or []

    file_diags = [
        _slim_diagnostic(d)
        for d in all_diags
        if isinstance(d, dict) and _sanitize_rel_path(d.get("normalized_path") or d.get("file") or "") == norm_target
    ]
    file_syn = [
        _slim_diagnostic(d)
        for d in all_syn
        if isinstance(d, dict) and _sanitize_rel_path(d.get("normalized_path") or d.get("file") or "") == norm_target
    ]
    file_sem = [
        _slim_diagnostic(d)
        for d in all_sem
        if isinstance(d, dict) and _sanitize_rel_path(d.get("normalized_path") or d.get("file") or "") == norm_target
    ]

    content = str(vfs_entry.get("content") or "")
    raw_content = str(vfs_entry.get("raw_content") if vfs_entry.get("raw_content") is not None else content)
    exp_size = int(vfs_entry.get("expected_size") or vfs_entry.get("size") or 0)
    act_size = int(vfs_entry.get("actual_size") or len(content.encode("utf-8")))
    exp_lines = int(vfs_entry.get("expected_lines") or 0)
    act_lines = int(vfs_entry.get("actual_lines") or (len(content.split("\n")) if content else 0))
    exp_chars = int(vfs_entry.get("expected_chars") or 0)
    act_chars = int(vfs_entry.get("actual_chars") or len(content))
    markers_paired = bool(vfs_entry.get("markers_paired", True))
    size_matches = bool(vfs_entry.get("size_matches", exp_size <= 0 or act_size == exp_size))
    lines_matches = bool(vfs_entry.get("lines_matches", exp_lines <= 0 or act_lines == exp_lines))
    chars_matches = bool(vfs_entry.get("chars_matches", exp_chars <= 0 or act_chars == exp_chars))

    metrics = _compute_file_accuracy_and_variance(
        expected_size=exp_size,
        actual_size=act_size,
        expected_lines=exp_lines,
        actual_lines=act_lines,
        expected_chars=exp_chars,
        actual_chars=act_chars,
        markers_paired=markers_paired,
        size_matches=size_matches,
        lines_matches=lines_matches,
        chars_matches=chars_matches,
        ast_error_count=len(file_diags),
        has_images=bool(vfs_entry.get("source_frame_ids")),
        ocr_parsed=True,
    )

    return {
        "status": "ok",
        "project_id": pid,
        "file_path": norm_target,
        "content": content,
        "raw_content": raw_content,
        "has_diff": raw_content != content,
        "diagnostics": file_diags,
        "syntactic_diagnostics": file_syn,
        "semantic_diagnostics": file_sem,
        "ast_error_count": len(file_diags),
        **metrics,
    }


def _build_bundle_markdown_dataset_sync(pid: str, ws: Dict[str, Any]) -> Dict[str, Any]:
    """
    Constructs a unified Bundle Markdown dataset merging:
      - Active project + all sibling bundle parts (from SQLite `db.get_projects()`)
      - Authoritative `_map.md` metadata & parts index (`bundle_map_parser`)
      - Hydrated VFS files & per-file AST diagnostics (`ws["vfs_files"]`, `ws["compilation_summary"]`)
    Powers VFS Tree, Monaco Editor, and Bundle Table View with exact Project -> Part -> File rollups.
    """
    all_projects = db.get_projects() or []
    cur_proj = next((p for p in all_projects if p.get("id") == pid), None) or (all_projects[0] if all_projects else None)
    bundle_id = str((cur_proj or {}).get("bundle_id") or "").strip()
    bundle_name = str((cur_proj or {}).get("bundle_name") or (cur_proj or {}).get("name") or pid).strip()

    if bundle_id:
        bundle_parts_projs = [p for p in all_projects if str(p.get("bundle_id") or "").strip() == bundle_id]
    elif cur_proj:
        bundle_parts_projs = [cur_proj]
    else:
        bundle_parts_projs = []
    bundle_parts_projs.sort(key=lambda p: (int(p.get("part_number") or 1), str(p.get("id") or "")))

    # Build lookup of hydrated VFS files & exact AST diagnostics by normalized path
    vfs_files = [f for f in (ws.get("vfs_files") or []) if isinstance(f, dict) and f.get("tag_status") != "generated"]
    vfs_by_path: Dict[str, Dict[str, Any]] = {}
    for vf in vfs_files:
        np = _sanitize_rel_path(vf.get("normalized_path") or vf.get("path") or "")
        if np:
            vfs_by_path[np.lower()] = vf

    comp_raw = ws.get("compilation_summary") or {}
    all_diags = comp_raw.get("diagnostics") or []
    diag_count_by_path: Dict[str, int] = {}
    for d in all_diags:
        if isinstance(d, dict):
            dp = _sanitize_rel_path(d.get("normalized_path") or d.get("file") or "").lower()
            if dp:
                diag_count_by_path[dp] = diag_count_by_path.get(dp, 0) + 1

    # Optionally hydrate queued/unscanned parts from `_map.md` artifact if available
    map_parts_by_num: Dict[int, Dict[str, Any]] = {}
    if bundle_id:
        try:
            from services.bundle_map_parser import resolve_bundle_map_artifact
            art = resolve_bundle_map_artifact(bundle_id, bundle_name, "")
            for mp in (art.get("parts") or []):
                pno = int(mp.get("part_number") or mp.get("partIndex") or 0)
                if pno > 0:
                    map_parts_by_num[pno] = mp
        except Exception:
            pass

    rows: List[Dict[str, Any]] = []
    seen_row_keys: set[str] = set()
    parts_meta: Dict[int, Dict[str, Any]] = {}

    # 1. Hydrate from every bundle part's codescan_index merged with VFS & AST diagnostics
    total_parts_hint = max(
        len(bundle_parts_projs),
        max(map_parts_by_num.keys(), default=0),
        max((int(p.get("total_parts") or 1) for p in bundle_parts_projs), default=1),
    )

    part_proj_by_num: Dict[int, Dict[str, Any]] = {}
    for bp in bundle_parts_projs:
        pno = int(bp.get("part_number") or 1)
        part_proj_by_num[pno] = bp

    all_part_nums = sorted(set(part_proj_by_num.keys()) | set(map_parts_by_num.keys()) | {1})
    for pno in all_part_nums:
        bp = part_proj_by_num.get(pno)
        mp = map_parts_by_num.get(pno)
        part_pid = str((bp or {}).get("id") or "")
        part_file_name = str(
            (bp or {}).get("part_file_name")
            or (mp or {}).get("file_name")
            or (mp or {}).get("fileName")
            or (bp or {}).get("name")
            or f"{bundle_name}_part{pno}.md"
        )
        part_frames_count = int((bp or {}).get("frame_count") or 0)
        parts_meta[pno] = {
            "part_number": pno,
            "total_parts": total_parts_hint,
            "part_project_id": part_pid,
            "part_file_name": part_file_name,
            "part_frames_count": part_frames_count,
        }

        cs_entries: List[Dict[str, Any]] = []
        if bp and isinstance(bp.get("codescan_index"), list) and bp["codescan_index"]:
            cs_entries = bp["codescan_index"]
        elif mp and isinstance(mp.get("codescan_index"), list) and mp["codescan_index"]:
            cs_entries = mp["codescan_index"]

        for idx_e, entry in enumerate(cs_entries):
            if not isinstance(entry, dict):
                continue
            raw_p = str(entry.get("normalized_path") or entry.get("path") or entry.get("short_name") or "").strip()
            norm_p = _sanitize_rel_path(raw_p)
            if not norm_p:
                continue
            low_p = norm_p.lower()
            seen_row_keys.add(low_p)

            vf = vfs_by_path.get(low_p)
            short_name = str(entry.get("short_name") or norm_p.split("/")[-1] or norm_p)
            dir_path = "/".join(norm_p.split("/")[:-1]) if "/" in norm_p else "(root)"
            ext = str(entry.get("type") or (vf.get("ext") if vf else "") or Path(short_name).suffix or "(none)").lower()
            if ext and not ext.startswith(".") and ext != "(none)":
                ext = f".{ext}"

            exp_lines = int(entry.get("lines") or (vf.get("expected_lines") if vf else 0) or 0)
            exp_size = int(entry.get("size") or (vf.get("expected_size") if vf else 0) or 0)
            exp_chars = int(entry.get("chars") or (vf.get("expected_chars") if vf else 0) or exp_size)

            src_frames = list(
                (vf.get("source_frame_ids") if vf and vf.get("source_frame_ids") else None)
                or entry.get("source_frame_ids")
                or []
            )
            has_images = len(src_frames) > 0
            ocr_parsed = bool(
                vf is not None
                or entry.get("scanned")
                or str(entry.get("verification_status") or "").lower() in ("matched", "partial", "mismatch", "error")
            )

            if vf is not None:
                act_lines = int(vf.get("actual_lines") or 0)
                act_size = int(vf.get("actual_size") or len(str(vf.get("content") or "").encode("utf-8")))
                act_chars = int(vf.get("actual_chars") or len(str(vf.get("content") or "")))
                markers_paired = bool(vf.get("markers_paired", True))
                size_matches = bool(vf.get("size_matches", exp_size <= 0 or act_size == exp_size))
                lines_matches = bool(vf.get("lines_matches", exp_lines <= 0 or act_lines == exp_lines))
                chars_matches = bool(vf.get("chars_matches", exp_chars <= 0 or act_chars == exp_chars))
                pre_fixes = int(vf.get("pre_compile_fixes_count") or 0)
                mismatch_reasons = list(vf.get("mismatch_reasons") or entry.get("mismatch_reasons") or [])
                start_md_line = int(vf.get("tag_start_md_line") or vf.get("start_md_line") or entry.get("start_line") or 0)
                end_md_line = int(vf.get("end_md_line") or entry.get("end_line") or 0)
            else:
                act_lines = int(entry.get("actual_lines") or 0)
                act_size = int(entry.get("actual_size") or 0)
                act_chars = int(entry.get("actual_chars") or 0)
                markers_paired = bool(entry.get("markers_paired", False))
                vs_low = str(entry.get("verification_status") or "").lower()
                size_matches = bool(vs_low == "matched" or (ocr_parsed and exp_size > 0 and act_size == exp_size))
                lines_matches = bool(vs_low == "matched" or (ocr_parsed and exp_lines > 0 and act_lines == exp_lines))
                chars_matches = bool(vs_low == "matched" or (ocr_parsed and (exp_chars <= 0 or act_chars == exp_chars)))
                pre_fixes = 0
                mismatch_reasons = list(entry.get("mismatch_reasons") or [])
                start_md_line = int(entry.get("start_line") or 0)
                end_md_line = int(entry.get("end_line") or 0)

            ast_errs = int(diag_count_by_path.get(low_p, 0))
            computed = _compute_file_accuracy_and_variance(
                expected_size=exp_size,
                actual_size=act_size,
                expected_lines=exp_lines,
                actual_lines=act_lines,
                expected_chars=exp_chars,
                actual_chars=act_chars,
                markers_paired=markers_paired,
                size_matches=size_matches,
                lines_matches=lines_matches,
                chars_matches=chars_matches,
                ast_error_count=ast_errs,
                has_images=has_images,
                ocr_parsed=ocr_parsed,
            )

            rows.append({
                "id": f"p{pno}:{norm_p}",
                "file_number": int(entry.get("file_number") or (idx_e + 1)),
                "bundle_id": bundle_id or pid,
                "bundle_name": bundle_name,
                "part_number": pno,
                "total_parts": total_parts_hint,
                "part_project_id": part_pid,
                "part_file_name": part_file_name,
                "path": norm_p,
                "normalized_path": norm_p,
                "short_name": short_name,
                "dir_path": dir_path,
                "ext": ext,
                "expected_lines": exp_lines,
                "actual_lines": act_lines,
                "lines_delta": (act_lines - exp_lines) if ocr_parsed else 0,
                "lines_matches": lines_matches,
                "expected_size": exp_size,
                "actual_size": act_size,
                "size_delta": (act_size - exp_size) if ocr_parsed else 0,
                "size_matches": size_matches,
                "expected_chars": exp_chars,
                "actual_chars": act_chars,
                "chars_delta": (act_chars - exp_chars) if ocr_parsed else 0,
                "chars_matches": chars_matches,
                "markers_paired": markers_paired,
                "images_count": len(src_frames),
                "has_images": has_images,
                "ocr_parsed": ocr_parsed,
                "has_vfs_content": vf is not None,
                "ast_error_count": ast_errs,
                "pre_compile_fixes_count": pre_fixes,
                "start_md_line": start_md_line,
                "end_md_line": end_md_line,
                "source_frame_ids": src_frames[:8],
                "mismatch_reasons": mismatch_reasons[:4],
                **computed,
            })

    # 2. Include any hydrated VFS files not listed in codescan_index (e.g. single-file markdown or ad-hoc VFS)
    for idx_v, vf in enumerate(vfs_files):
        norm_p = _sanitize_rel_path(vf.get("normalized_path") or vf.get("path") or "")
        if not norm_p or norm_p.lower() in seen_row_keys:
            continue
        low_p = norm_p.lower()
        seen_row_keys.add(low_p)
        pno = int(vf.get("part_number") or 1)
        short_name = norm_p.split("/")[-1] or norm_p
        dir_path = "/".join(norm_p.split("/")[:-1]) if "/" in norm_p else "(root)"
        ext = str(vf.get("ext") or Path(short_name).suffix or "(none)").lower()
        if ext and not ext.startswith(".") and ext != "(none)":
            ext = f".{ext}"

        content = str(vf.get("content") or "")
        exp_lines = int(vf.get("expected_lines") or 0)
        act_lines = int(vf.get("actual_lines") or (len(content.split("\n")) if content else 0))
        exp_size = int(vf.get("expected_size") or vf.get("size") or 0)
        act_size = int(vf.get("actual_size") or len(content.encode("utf-8")))
        exp_chars = int(vf.get("expected_chars") or 0)
        act_chars = int(vf.get("actual_chars") or len(content))
        markers_paired = bool(vf.get("markers_paired", True))
        size_matches = bool(vf.get("size_matches", exp_size <= 0 or act_size == exp_size))
        lines_matches = bool(vf.get("lines_matches", exp_lines <= 0 or act_lines == exp_lines))
        chars_matches = bool(vf.get("chars_matches", exp_chars <= 0 or act_chars == exp_chars))
        src_frames = list(vf.get("source_frame_ids") or [])
        ast_errs = int(diag_count_by_path.get(low_p, 0))
        computed = _compute_file_accuracy_and_variance(
            expected_size=exp_size,
            actual_size=act_size,
            expected_lines=exp_lines,
            actual_lines=act_lines,
            expected_chars=exp_chars,
            actual_chars=act_chars,
            markers_paired=markers_paired,
            size_matches=size_matches,
            lines_matches=lines_matches,
            chars_matches=chars_matches,
            ast_error_count=ast_errs,
            has_images=len(src_frames) > 0,
            ocr_parsed=True,
        )
        pm = parts_meta.get(pno) or {
            "part_number": pno,
            "total_parts": total_parts_hint,
            "part_project_id": pid,
            "part_file_name": f"{bundle_name}_part{pno}.md",
        }
        rows.append({
            "id": f"p{pno}:{norm_p}",
            "file_number": int(vf.get("index") or (idx_v + 1)),
            "bundle_id": bundle_id or pid,
            "bundle_name": bundle_name,
            "part_number": pno,
            "total_parts": total_parts_hint,
            "part_project_id": pm.get("part_project_id") or pid,
            "part_file_name": pm.get("part_file_name") or f"{bundle_name}_part{pno}.md",
            "path": norm_p,
            "normalized_path": norm_p,
            "short_name": short_name,
            "dir_path": dir_path,
            "ext": ext,
            "expected_lines": exp_lines,
            "actual_lines": act_lines,
            "lines_delta": act_lines - exp_lines if exp_lines > 0 else 0,
            "lines_matches": lines_matches,
            "expected_size": exp_size,
            "actual_size": act_size,
            "size_delta": act_size - exp_size if exp_size > 0 else 0,
            "size_matches": size_matches,
            "expected_chars": exp_chars,
            "actual_chars": act_chars,
            "chars_delta": act_chars - exp_chars if exp_chars > 0 else 0,
            "chars_matches": chars_matches,
            "markers_paired": markers_paired,
            "images_count": len(src_frames),
            "has_images": len(src_frames) > 0,
            "ocr_parsed": True,
            "has_vfs_content": True,
            "ast_error_count": ast_errs,
            "pre_compile_fixes_count": int(vf.get("pre_compile_fixes_count") or 0),
            "start_md_line": int(vf.get("tag_start_md_line") or vf.get("start_md_line") or 0),
            "end_md_line": int(vf.get("end_md_line") or 0),
            "source_frame_ids": src_frames[:8],
            "mismatch_reasons": list(vf.get("mismatch_reasons") or [])[:4],
            **computed,
        })

    return {
        "status": "ok",
        "project_id": pid,
        "bundle_id": bundle_id or pid,
        "bundle_name": bundle_name,
        "total_parts": total_parts_hint,
        "parts": [parts_meta[k] for k in sorted(parts_meta.keys())],
        "rows": rows,
        "total_rows": len(rows),
    }


@router.get("/api/analyzer/workspace/{project_id}/bundle-dataset")
async def get_analyzer_bundle_dataset_endpoint(project_id: str):
    """
    Unified Bundle Markdown dataset (Project -> Parts -> Files) with hydration attributes,
    accuracy variances, rollups, and per-file AST error counts powering VFS, Monaco & Table View.
    """
    pid = resolve_project_id(project_id)
    workspaces = getattr(state, "analyzer_workspaces", {}) or {}
    ws = workspaces.get(pid) or workspaces.get(project_id) or workspaces.get("default") or {}
    if not ws.get("vfs_files"):
        await execute_dag_group_post_capture_analyzer(project_id=pid)
        ws = (getattr(state, "analyzer_workspaces", {}) or {}).get(pid) or workspaces.get("default") or {}
    data = await asyncio.to_thread(_build_bundle_markdown_dataset_sync, pid, ws)
    return data

