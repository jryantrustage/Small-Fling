"""
Workspace URI-Resume & Desktop Teams Editor Alignment Service
(`server/services/workspace_resume_service.py`)

Evaluates whether the Android Desktop Mode Teams Markdown editor is still positioned
at the exact project, part, and line specified by the Web Studio URI parameters:
  - Exact match (`exact_match_resume`): restores and resumes where capture left off.
  - Mismatch (`prompt_switch_to_desktop`): returns structured side-by-side comparison
    details so the Web UI prompts whether to switch to the project/part currently opened
    in Teams and continue aligned with the displayed markdown editor content & line.
  - Disconnected / no editor (`device_disconnected`) or active run (`already_running`):
    restores UI state safely without disrupting running pipelines or offline browsing.
"""

from __future__ import annotations

import asyncio
import re
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import db
from alignment_engine import (
    is_markdown_map_filename,
    normalize_bundle_identifier_ocr,
    parse_multipart_markdown_filename,
)
from services import state


def _safe_int(val: Any, default: int = 0) -> int:
    try:
        if val is None or val == "":
            return default
        return int(float(val))
    except Exception:
        return default


def _normalize_md_stem_key(raw_name: Optional[str]) -> str:
    """Canonical lowercase key for comparing markdown filenames & project names across OCR variance."""
    s = normalize_bundle_identifier_ocr(str(raw_name or "")).strip()
    if not s:
        return ""
    s = s.replace("\\", "/").split("/")[-1].strip()
    s = re.sub(r"\.(?:md|markdown|txt)$", "", s, flags=re.IGNORECASE).strip()
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")


def _extract_part_number_from_project(proj: Optional[Dict[str, Any]]) -> int:
    if not isinstance(proj, dict):
        return 1
    pn = _safe_int(proj.get("part_number"), 0)
    if pn > 0:
        return pn
    fn = str(proj.get("part_file_name") or proj.get("name") or "")
    if fn:
        mp = parse_multipart_markdown_filename(fn)
        if _safe_int(mp.get("part_number"), 0) > 0:
            return _safe_int(mp.get("part_number"), 1)
    return 1


def _get_project_capture_frontier(proj: Optional[Dict[str, Any]]) -> Tuple[int, int, bool]:
    """
    Returns `(last_bottom_line, target_total_lines, is_already_complete)` from SQLite
    without triggering any OCR or device I/O.
    """
    if not isinstance(proj, dict) or not proj.get("id"):
        return 0, 0, False
    pid = str(proj["id"])
    max_doc = 0
    max_frame = 0
    try:
        with db.get_connection() as conn:
            r_doc = conn.execute(
                "SELECT MAX(line_number) AS mx FROM document_lines WHERE project_id = ?;",
                (pid,),
            ).fetchone()
            if r_doc and r_doc["mx"] is not None:
                max_doc = _safe_int(r_doc["mx"], 0)
            r_fr = conn.execute(
                "SELECT MAX(bottom_line) AS mx FROM frames WHERE project_id = ?;",
                (pid,),
            ).fetchone()
            if r_fr and r_fr["mx"] is not None:
                max_frame = _safe_int(r_fr["mx"], 0)
    except Exception:
        pass

    proj_max = max(_safe_int(proj.get("max_line"), 0), _safe_int(proj.get("line_count"), 0))
    last_bottom = max(max_doc, max_frame, proj_max)
    target_total = _safe_int(proj.get("target_total_lines"), 0) or _safe_int(proj.get("declared_part_lines"), 0)
    status_low = str(proj.get("status") or "").strip().lower()
    is_complete = bool(
        status_low == "completed"
        or (target_total > 0 and last_bottom > 0 and last_bottom >= target_total - 2)
    )
    return last_bottom, target_total, is_complete


def _resolve_uri_target_project(
    projects: List[Dict[str, Any]],
    *,
    project_id: Optional[str] = None,
    bundle_id: Optional[str] = None,
    part_number: Optional[int] = None,
    file_name: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """Resolves the URI-specified project across session projects (with global DB fallback)."""
    pid = str(project_id or "").strip()
    if pid:
        for pr in projects:
            if str(pr.get("id") or "") == pid:
                return pr
        direct = db.get_project(pid)
        if direct:
            return direct

    bid = str(bundle_id or "").strip()
    pno = _safe_int(part_number, 0)
    if bid:
        same_bundle = [pr for pr in projects if str(pr.get("bundle_id") or "").strip().lower() == bid.lower()]
        if same_bundle:
            if pno > 0:
                for pr in same_bundle:
                    if _extract_part_number_from_project(pr) == pno:
                        return pr
            return same_bundle[0]

    fn_key = _normalize_md_stem_key(file_name)
    if fn_key:
        for pr in projects:
            if _normalize_md_stem_key(pr.get("part_file_name")) == fn_key or _normalize_md_stem_key(pr.get("name")) == fn_key:
                return pr

    return None


def _match_desktop_editor_to_project(
    projects: List[Dict[str, Any]],
    *,
    desktop_file_name: str,
    multipart_info: Optional[Dict[str, Any]] = None,
) -> Tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]]]:
    """
    Matches the live Teams Markdown editor filename against existing SQLite projects.
    Returns `(matched_project, matched_bundle_info)`.
    """
    clean_fn = normalize_bundle_identifier_ocr(desktop_file_name or "").strip()
    if not clean_fn:
        return None, None

    fn_key = _normalize_md_stem_key(clean_fn)
    mp = dict(multipart_info or {}) if isinstance(multipart_info, dict) else {}
    if not mp.get("base_prefix"):
        mp = parse_multipart_markdown_filename(clean_fn)

    det_is_map = bool(mp.get("is_map_file") or is_markdown_map_filename(clean_fn))
    det_part = _safe_int(mp.get("part_number"), 0)
    det_prefix = str(mp.get("parent_bundle_name") or mp.get("base_prefix") or "").strip()
    det_stack = str(mp.get("tech_stack_folder") or "").strip().lower()

    # 1. Exact normalized filename match against `part_file_name` or `name`
    for pr in projects:
        p_fn_key = _normalize_md_stem_key(pr.get("part_file_name"))
        p_nm_key = _normalize_md_stem_key(pr.get("name"))
        if fn_key and (p_fn_key == fn_key or p_nm_key == fn_key):
            return pr, {
                "bundle_id": pr.get("bundle_id"),
                "bundle_name": pr.get("bundle_name") or det_prefix,
                "total_parts": _safe_int(pr.get("total_parts"), 1),
            }

    # 2. Bundle-level match (same bundle stem + same part number, or map file belonging to that bundle)
    bundle_candidates: List[Dict[str, Any]] = []
    if det_prefix:
        for pr in projects:
            p_ref = str(pr.get("bundle_name") or pr.get("bundle_id") or pr.get("part_file_name") or pr.get("name") or "").strip()
            if p_ref and state._identifiers_match_same_bundle(det_prefix, p_ref):
                bundle_candidates.append(pr)

    if bundle_candidates:
        first_b = bundle_candidates[0]
        b_meta = {
            "bundle_id": first_b.get("bundle_id"),
            "bundle_name": first_b.get("bundle_name") or det_prefix,
            "total_parts": max((_safe_int(x.get("total_parts"), 1) for x in bundle_candidates), default=1),
        }
        if det_is_map:
            # Map file belongs to this bundle — return the active/first part of that bundle as context
            act_in_b = next((x for x in bundle_candidates if x.get("is_active")), bundle_candidates[0])
            return act_in_b, b_meta
        eff_det_part = det_part if det_part > 0 else 1
        for pr in bundle_candidates:
            if _extract_part_number_from_project(pr) == eff_det_part:
                p_stack = str(pr.get("tech_stack_folder") or "").strip().lower()
                if not det_stack or not p_stack or det_stack == p_stack:
                    return pr, b_meta
        # Bundle exists, but this specific part row doesn't exist in SQLite yet
        return None, b_meta

    return None, None


def is_line_position_aligned(
    expected_line: int,
    desktop_first_line: int,
    desktop_last_line: int,
    *,
    tolerance_lines: int = 25,
) -> bool:
    """
    Returns True when the Desktop Teams Markdown editor viewport (`desktop_first_line..desktop_last_line`)
    is positioned at or within overlap proximity of where capture left off (`expected_line`).
    """
    first_ln = max(0, int(desktop_first_line or 0))
    last_ln = max(0, int(desktop_last_line or 0))
    exp_ln = max(0, int(expected_line or 0))
    if first_ln <= 0 and last_ln <= 0:
        return False
    if exp_ln <= 1:
        return first_ln <= 5
    eff_last = last_ln if last_ln >= first_ln else first_ln
    # Exact viewport containment: either the last-captured line or the very next resume line is on screen
    if first_ln <= exp_ln <= eff_last:
        return True
    if first_ln <= (exp_ln + 1) <= eff_last:
        return True
    # Overlap margin tolerance (e.g. slight scroll/caret drift of <= tolerance_lines)
    if (
        abs(first_ln - exp_ln) <= tolerance_lines
        or abs(first_ln - (exp_ln + 1)) <= tolerance_lines
        or abs(eff_last - exp_ln) <= tolerance_lines
    ):
        return True
    return False


def _serialize_project_brief(
    proj: Optional[Dict[str, Any]],
    *,
    fallback_bundle_id: Optional[str] = None,
    fallback_bundle_name: Optional[str] = None,
    fallback_part: Optional[int] = None,
    fallback_file_name: Optional[str] = None,
    line_number: int = 0,
    last_bottom_line: int = 0,
    target_total_lines: int = 0,
    is_already_complete: bool = False,
) -> Dict[str, Any]:
    if isinstance(proj, dict):
        return {
            "project_id": str(proj.get("id") or ""),
            "project_name": str(proj.get("name") or ""),
            "bundle_id": str(proj.get("bundle_id") or fallback_bundle_id or ""),
            "bundle_name": str(proj.get("bundle_name") or fallback_bundle_name or proj.get("name") or ""),
            "part_number": _extract_part_number_from_project(proj),
            "total_parts": _safe_int(proj.get("total_parts"), 1),
            "part_file_name": str(proj.get("part_file_name") or fallback_file_name or proj.get("name") or ""),
            "line_number": max(0, int(line_number or 0)),
            "last_bottom_line": max(0, int(last_bottom_line or 0)),
            "target_total_lines": max(0, int(target_total_lines or 0)),
            "is_already_complete": bool(is_already_complete),
        }
    return {
        "project_id": "",
        "project_name": str(fallback_bundle_name or fallback_file_name or ""),
        "bundle_id": str(fallback_bundle_id or ""),
        "bundle_name": str(fallback_bundle_name or ""),
        "part_number": _safe_int(fallback_part, 1),
        "total_parts": 1,
        "part_file_name": str(fallback_file_name or ""),
        "line_number": max(0, int(line_number or 0)),
        "last_bottom_line": max(0, int(last_bottom_line or 0)),
        "target_total_lines": max(0, int(target_total_lines or 0)),
        "is_already_complete": bool(is_already_complete),
    }


async def evaluate_uri_resume_alignment(
    *,
    project_id: Optional[str] = None,
    bundle_id: Optional[str] = None,
    part_number: Optional[int] = None,
    line_number: Optional[int] = None,
    file_name: Optional[str] = None,
    serial: Optional[str] = None,
    alignment_checker: Optional[Callable[..., Any]] = None,
) -> Dict[str, Any]:
    """
    Compares the URI-requested project/part/line against the live Android Desktop Mode
    Teams Markdown editor content & gutter position.

    Decisions:
      - `already_running`: A capture loop or DAG group is already active on the backend.
      - `device_disconnected`: No Android device connected or Teams markdown editor is not open.
      - `exact_match_resume`: Desktop Teams editor matches the URI project, part, and line!
      - `prompt_switch_to_desktop`: Desktop Teams editor shows a different project, part, or line.
    """
    from services.session_manager import session_manager

    sess = session_manager.get_current_session()
    is_running_now = bool(
        getattr(state, "capture_loop_running", False)
        or sess.is_any_dag_running()
    )

    all_projects = db.get_projects() or []
    uri_project = _resolve_uri_target_project(
        all_projects,
        project_id=project_id,
        bundle_id=bundle_id,
        part_number=part_number,
        file_name=file_name,
    )
    if uri_project is None:
        uri_project = db.get_active_project()

    uri_last_bot, uri_target_total, uri_complete = _get_project_capture_frontier(uri_project)
    uri_req_line = _safe_int(line_number, 0)
    expected_line = uri_req_line if uri_req_line > 0 else uri_last_bot
    uri_part_num = _safe_int(part_number, 0) or _extract_part_number_from_project(uri_project)

    uri_target_payload = _serialize_project_brief(
        uri_project,
        fallback_bundle_id=bundle_id,
        fallback_bundle_name=bundle_id,
        fallback_part=uri_part_num,
        fallback_file_name=file_name,
        line_number=expected_line,
        last_bottom_line=uri_last_bot,
        target_total_lines=uri_target_total,
        is_already_complete=uri_complete,
    )

    if is_running_now:
        return {
            "status": "ok",
            "decision": "already_running",
            "should_auto_resume": False,
            "should_prompt_switch": False,
            "uri_target": uri_target_payload,
            "desktop_detected": None,
            "matches": {"project": True, "part": True, "line": True},
            "mismatch_reason": None,
            "mismatch_summary": "A capture/DAG pipeline is already actively running.",
            "recommended_resume_line": max(1, expected_line),
        }

    # Inspect live Android Desktop Mode Teams Markdown editor
    align_fn = alignment_checker
    if align_fn is None:
        from services.adb_service import check_and_update_alignment
        align_fn = check_and_update_alignment

    alignment: Dict[str, Any] = {}
    try:
        res = align_fn(serial=serial, skip_classifiers=True)
        if asyncio.iscoroutine(res):
            alignment = await asyncio.wait_for(res, timeout=9.0)
        elif isinstance(res, dict):
            alignment = res
    except asyncio.TimeoutError:
        alignment = dict(getattr(state, "latest_alignment_status", {}) or {})
    except Exception:
        alignment = dict(getattr(state, "latest_alignment_status", {}) or {})

    if not isinstance(alignment, dict):
        alignment = {}

    status_low = str(alignment.get("status") or "").strip().lower()
    device_connected = bool(
        alignment.get("device_connected", status_low != "device disconnected")
        and status_low != "device disconnected"
    )
    raw_desktop_fn = str(alignment.get("file_name") or "").strip()
    desktop_fn = normalize_bundle_identifier_ocr(raw_desktop_fn) if raw_desktop_fn else ""
    desktop_first_line = _safe_int(alignment.get("first_line_number"), 0)
    desktop_last_line = _safe_int(alignment.get("last_line_number"), 0)
    desktop_mp = alignment.get("multipart_info") if isinstance(alignment.get("multipart_info"), dict) else {}
    if desktop_fn and not desktop_mp.get("base_prefix"):
        desktop_mp = parse_multipart_markdown_filename(desktop_fn)

    desktop_is_map = bool(
        alignment.get("is_map_file")
        or desktop_mp.get("is_map_file")
        or (desktop_fn and is_markdown_map_filename(desktop_fn))
    )

    if not device_connected or not desktop_fn:
        return {
            "status": "ok",
            "decision": "device_disconnected",
            "should_auto_resume": False,
            "should_prompt_switch": False,
            "uri_target": uri_target_payload,
            "desktop_detected": {
                "device_connected": device_connected,
                "is_aligned": bool(alignment.get("is_aligned")),
                "file_name": desktop_fn,
                "first_line": desktop_first_line,
                "last_line": desktop_last_line,
                "is_map_file": desktop_is_map,
                "reason": alignment.get("reason") or ("No Android device connected" if not device_connected else "Teams markdown editor file not detected on desktop display"),
            },
            "matches": {"project": False, "part": False, "line": False},
            "mismatch_reason": None,
            "mismatch_summary": "Desktop Teams editor is not currently open or device is disconnected; restored URL view.",
            "recommended_resume_line": max(1, expected_line),
        }

    # Match desktop editor file to existing project/bundle
    desktop_proj, desktop_bundle_meta = _match_desktop_editor_to_project(
        all_projects,
        desktop_file_name=desktop_fn,
        multipart_info=desktop_mp,
    )
    desk_part_num = _safe_int(desktop_mp.get("part_number"), 0) or (
        _extract_part_number_from_project(desktop_proj) if desktop_proj else 1
    )
    desk_total_parts = _safe_int(desktop_mp.get("total_parts"), 0) or _safe_int(
        (desktop_bundle_meta or {}).get("total_parts"), 1
    )
    desk_bundle_id = str(
        (desktop_proj or {}).get("bundle_id")
        or (desktop_bundle_meta or {}).get("bundle_id")
        or ""
    )
    desk_bundle_name = str(
        (desktop_proj or {}).get("bundle_name")
        or (desktop_bundle_meta or {}).get("bundle_name")
        or desktop_mp.get("parent_bundle_name")
        or desktop_mp.get("base_prefix")
        or Path(desktop_fn).stem
    )
    desk_last_bot, desk_target_total, desk_complete = _get_project_capture_frontier(desktop_proj)

    desktop_detected_payload = {
        "device_connected": True,
        "is_aligned": bool(alignment.get("is_aligned")),
        "file_name": desktop_fn,
        "project_id": str((desktop_proj or {}).get("id") or ""),
        "project_name": str((desktop_proj or {}).get("name") or Path(desktop_fn).stem),
        "bundle_id": desk_bundle_id,
        "bundle_name": desk_bundle_name,
        "part_number": desk_part_num,
        "total_parts": desk_total_parts,
        "first_line": desktop_first_line,
        "last_line": desktop_last_line,
        "last_bottom_line": desk_last_bot,
        "target_total_lines": desk_target_total,
        "is_already_complete": desk_complete,
        "is_map_file": desktop_is_map,
        "matched_existing_project": desktop_proj is not None,
        "matched_existing_bundle": desktop_bundle_meta is not None,
        "tech_stack_folder": str(desktop_mp.get("tech_stack_folder") or (desktop_proj or {}).get("tech_stack_folder") or ""),
    }

    # Evaluate Project, Part, and Line match against URI target
    uri_fn_key = _normalize_md_stem_key(uri_target_payload.get("part_file_name") or uri_target_payload.get("project_name"))
    desk_fn_key = _normalize_md_stem_key(desktop_fn)

    same_project_id = bool(
        uri_project is not None
        and desktop_proj is not None
        and str(uri_project.get("id") or "") == str(desktop_proj.get("id") or "")
    )
    same_bundle = bool(
        (uri_target_payload.get("bundle_id") and desk_bundle_id and uri_target_payload["bundle_id"].lower() == desk_bundle_id.lower())
        or (
            uri_target_payload.get("bundle_name")
            and desk_bundle_name
            and state._identifiers_match_same_bundle(uri_target_payload["bundle_name"], desk_bundle_name)
        )
        or (uri_fn_key and desk_fn_key and uri_fn_key == desk_fn_key)
    )
    project_matches = bool(same_project_id or (same_bundle and not desktop_is_map))
    part_matches = bool(
        same_project_id
        or (same_bundle and not desktop_is_map and uri_part_num == desk_part_num)
        or (uri_fn_key and desk_fn_key and uri_fn_key == desk_fn_key)
    )
    line_matches = is_line_position_aligned(
        expected_line=expected_line,
        desktop_first_line=desktop_first_line,
        desktop_last_line=desktop_last_line,
    )

    if project_matches and part_matches and line_matches:
        resume_ln = (
            max(1, uri_last_bot + 1)
            if (uri_last_bot > 0 and not uri_complete)
            else max(1, desktop_first_line or expected_line or 1)
        )
        return {
            "status": "ok",
            "decision": "exact_match_resume",
            "should_auto_resume": not uri_complete and not desktop_is_map,
            "should_prompt_switch": False,
            "uri_target": uri_target_payload,
            "desktop_detected": desktop_detected_payload,
            "matches": {"project": True, "part": True, "line": True},
            "mismatch_reason": None,
            "mismatch_summary": (
                f"Desktop Teams editor matches '{desktop_fn}' (Part {desk_part_num}) at Lines "
                f"{desktop_first_line:,}–{desktop_last_line:,} (left off at Line {expected_line:,})."
            ),
            "recommended_resume_line": resume_ln,
        }

    # Determine mismatch reason & clear summary for the confirmation prompt
    if not project_matches:
        mismatch_reason = "different_project"
        mismatch_summary = (
            f"Desktop Teams is displaying '{desktop_fn}' (Lines {desktop_first_line:,}–{desktop_last_line:,}), "
            f"which is a different project than the URL target '{uri_target_payload['part_file_name'] or uri_target_payload['project_name']}' "
            f"(Part {uri_part_num}, Line {expected_line:,})."
        )
    elif not part_matches:
        mismatch_reason = "different_part"
        mismatch_summary = (
            f"Desktop Teams is displaying Part {desk_part_num} ('{desktop_fn}', Lines {desktop_first_line:,}–{desktop_last_line:,}), "
            f"whereas the URL targets Part {uri_part_num} (Line {expected_line:,})."
        )
    else:
        mismatch_reason = "different_line"
        mismatch_summary = (
            f"Desktop Teams has '{desktop_fn}' open at Lines {desktop_first_line:,}–{desktop_last_line:,}, "
            f"whereas the URL left off at Line {expected_line:,}."
        )

    aligned_desktop_line = max(1, desktop_first_line if desktop_first_line > 0 else (desk_last_bot + 1 if desk_last_bot > 0 else 1))

    return {
        "status": "ok",
        "decision": "prompt_switch_to_desktop",
        "should_auto_resume": False,
        "should_prompt_switch": True,
        "uri_target": uri_target_payload,
        "desktop_detected": desktop_detected_payload,
        "matches": {
            "project": project_matches,
            "part": part_matches,
            "line": line_matches,
        },
        "mismatch_reason": mismatch_reason,
        "mismatch_summary": mismatch_summary,
        "recommended_resume_line": aligned_desktop_line,
    }


async def execute_resume_align_and_continue(
    *,
    action: str,
    project_id: Optional[str] = None,
    bundle_id: Optional[str] = None,
    bundle_name: Optional[str] = None,
    part_number: Optional[int] = None,
    total_parts: Optional[int] = None,
    file_name: Optional[str] = None,
    desktop_first_line: Optional[int] = None,
    desktop_last_line: Optional[int] = None,
    target_line: Optional[int] = None,
    start_capture: bool = True,
    serial: Optional[str] = None,
    start_loop_fn: Optional[Callable[..., Any]] = None,
) -> Dict[str, Any]:
    """
    Executes the user's or auto-resume choice after `evaluate_uri_resume_alignment`:
      - `resume_uri`: Activates the URI project and resumes capture right where it left off.
      - `switch_to_desktop`: Switches to (or creates/activates) the project & part currently
        opened in Teams and continues capture aligned with `desktop_first_line`.
      - `keep_uri_view_only`: Restores the URI project in the UI without touching Teams or starting capture.
    """
    act_norm = str(action or "keep_uri_view_only").strip().lower()
    if act_norm not in ("resume_uri", "switch_to_desktop", "keep_uri_view_only"):
        raise ValueError(f"Unsupported resume action '{action}'.")

    all_projects = db.get_projects() or []
    target_proj: Optional[Dict[str, Any]] = None

    if act_norm == "switch_to_desktop":
        # 1. Try explicit project_id first, then match by desktop filename/bundle/part
        if project_id:
            target_proj = _resolve_uri_target_project(all_projects, project_id=project_id)
        if target_proj is None and file_name:
            target_proj, b_meta = _match_desktop_editor_to_project(all_projects, desktop_file_name=file_name)
            if target_proj is None:
                # Activate or create the bundle part project matching the opened Teams markdown file
                clean_fn = normalize_bundle_identifier_ocr(file_name)
                mp = parse_multipart_markdown_filename(clean_fn)
                eff_pno = _safe_int(part_number, 0) or _safe_int(mp.get("part_number"), 1)
                eff_tot = _safe_int(total_parts, 0) or _safe_int((b_meta or {}).get("total_parts"), 0) or _safe_int(mp.get("total_parts"), 1)
                eff_bid = str(bundle_id or (b_meta or {}).get("bundle_id") or "").strip() or None
                eff_bname = str(bundle_name or (b_meta or {}).get("bundle_name") or mp.get("parent_bundle_name") or mp.get("base_prefix") or Path(clean_fn).stem).strip()
                act_res = await state.activate_or_create_bundle_part_project(
                    part_number=eff_pno,
                    file_name=clean_fn,
                    bundle_id=eff_bid,
                    bundle_name=eff_bname,
                    total_parts=eff_tot,
                    broadcast=True,
                    tech_stack_folder=str(mp.get("tech_stack_folder") or "").strip() or None,
                    stack_part_number=_safe_int(mp.get("stack_part_number"), 0) or None,
                    stack_total_parts=_safe_int(mp.get("stack_total_parts"), 0) or None,
                )
                target_proj = act_res.get("project") or db.get_active_project()
        if target_proj is not None and target_proj.get("id"):
            pid = str(target_proj["id"])
            db.activate_project(pid)
            state.load_persisted_state()
            target_proj = db.get_project(pid) or target_proj

        # Align resume frontier directly to the Teams Markdown editor's visible top line
        eff_line = max(
            1,
            _safe_int(desktop_first_line, 0)
            or _safe_int(target_line, 0)
            or 1,
        )
        state.sync_resume_frontier_state(override_resume_top_line=eff_line, allow_ocr_wrap_check=False)

        capture_started = False
        start_result: Optional[Dict[str, Any]] = None
        is_map = bool(file_name and is_markdown_map_filename(file_name))
        if start_capture and target_proj is not None and not is_map and not getattr(state, "capture_loop_running", False):
            launcher = start_loop_fn
            if launcher is None:
                from routers.orchestration import start_dag_loop
                launcher = start_dag_loop
            start_payload = {
                "serial": serial,
                "project_id": str(target_proj["id"]),
                "resume_from_line": eff_line,
                "force_fresh_run": False,
                "skip_folder_auto_detect": True,
            }
            sr = launcher(start_payload)
            if asyncio.iscoroutine(sr):
                start_result = await sr
            elif isinstance(sr, dict):
                start_result = sr
            capture_started = bool((start_result or {}).get("status") in ("started", "already_running"))

        msg = (
            f"Switched to '{(target_proj or {}).get('part_file_name') or (target_proj or {}).get('name') or file_name}' "
            f"and {'continuing capture' if capture_started else 'aligned'} at Line {eff_line:,} (matching Teams editor)."
        )
        try:
            state.latest_telemetry["status_message"] = msg
            await state.ws_manager.broadcast({
                "type": "dag_updated",
                "dag": state.dag_state,
                "telemetry": state.latest_telemetry,
            })
        except Exception:
            pass

        return {
            "status": "ok",
            "action": act_norm,
            "project": target_proj,
            "resume_from_line": eff_line,
            "capture_started": capture_started,
            "start_result": start_result,
            "message": msg,
        }

    # `resume_uri` or `keep_uri_view_only`
    target_proj = _resolve_uri_target_project(
        all_projects,
        project_id=project_id,
        bundle_id=bundle_id,
        part_number=part_number,
        file_name=file_name,
    ) or db.get_active_project()

    last_bot, target_tot, is_complete = _get_project_capture_frontier(target_proj)
    eff_line = max(
        1,
        _safe_int(target_line, 0)
        or (last_bot + 1 if (last_bot > 0 and not is_complete) else last_bot)
        or _safe_int(desktop_first_line, 0)
        or 1,
    )

    if target_proj is not None and target_proj.get("id") and act_norm == "resume_uri":
        pid = str(target_proj["id"])
        db.activate_project(pid)
        state.load_persisted_state()
        target_proj = db.get_project(pid) or target_proj
        state.sync_resume_frontier_state(override_resume_top_line=eff_line, allow_ocr_wrap_check=False)

    capture_started = False
    start_result = None
    if (
        act_norm == "resume_uri"
        and start_capture
        and target_proj is not None
        and not is_complete
        and not getattr(state, "capture_loop_running", False)
    ):
        launcher = start_loop_fn
        if launcher is None:
            from routers.orchestration import start_dag_loop
            launcher = start_dag_loop
        start_payload = {
            "serial": serial,
            "project_id": str(target_proj["id"]),
            "resume_from_line": eff_line,
            "force_fresh_run": False,
            "skip_folder_auto_detect": True,
        }
        sr = launcher(start_payload)
        if asyncio.iscoroutine(sr):
            start_result = await sr
        elif isinstance(sr, dict):
            start_result = sr
        capture_started = bool((start_result or {}).get("status") in ("started", "already_running"))

    proj_label = (target_proj or {}).get("part_file_name") or (target_proj or {}).get("name") or project_id or "workspace"
    if act_norm == "resume_uri":
        msg = (
            f"Resumed '{proj_label}' at Line {eff_line:,} (Teams editor position matched)."
            if capture_started
            else f"Restored '{proj_label}' at Line {eff_line:,}" + (" (already 100% complete)." if is_complete else ".")
        )
    else:
        msg = f"Kept URL project '{proj_label}' in view-only mode at Line {eff_line:,}."

    return {
        "status": "ok",
        "action": act_norm,
        "project": target_proj,
        "resume_from_line": eff_line,
        "is_already_complete": is_complete,
        "capture_started": capture_started,
        "start_result": start_result,
        "message": msg,
    }
