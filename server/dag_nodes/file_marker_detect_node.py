r"""
Node 5b: File Heading & CODESCAN Marker Detect (Phase II — between 5. Line Pos Verify and 6. Pacer Down).

Inspects the verified OCR lines of each captured page during the DAG 2 loop:
1. Tracks `## File Contents` section entry and compares detected files against the
   part's `filesInPart` metadata hydrated from the consolidated `_map.md` file.
2. Detects file heading lines starting with three pound signs `###` followed by a
   file number, a period `.`, a space, and backticks around the file path/name
   (e.g. ``### 235. `InsuranceProviderAdapter/src/services/MockQuoteTobaccoResponse.ts` ``).
3. Captures the subsequent `<!-- CODESCAN_FILE_START ... -->` attributes (`path`/`patth`,
   `type`, `size`, `lines`, `chars`), including wrapped or cross-frame start markers.
4. Links every detected marker to its source screen capture (`frame_id`, `image_filename`,
   `page_index`, `md_line`) so an improved AI model can inspect/re-OCR the exact screenshot
   when attributes are degraded.
5. Maintains live, always-queryable `current_scan_page` (which part & page of the bundle
   is currently being scanned) and `active_file_marker` (`path`, `type`, `size`, `lines`,
   `chars`) throughout the entire DAG 2 capture loop.
"""

import asyncio
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from dag_nodes.base import BaseDagNode, DagBlackboard, NodeExecutionResult
from dag_nodes.markdown_tag_parser_node import (
    CODESCAN_END_RESILIENT_RE,
    CODESCAN_START_RESILIENT_RE,
    FILE_CONTENTS_SECTION_RE,
    merge_codescan_index_entries,
    normalize_vfs_path,
    parse_codescan_start_attributes,
    parse_file_heading_line,
    verify_codescan_file_markers_and_metrics,
)


def _extract_ordered_lines_for_frame(
    blackboard: DagBlackboard,
    state_mod: Any,
    top_line: int,
    bottom_line: int,
) -> List[Tuple[int, str]]:
    """
    Collects ordered `(line_number, text)` pairs for the current frame from explicit
    payload/metadata lines first, falling back to `state.document_lines` within
    `[top_line .. bottom_line]`.
    """
    payload = blackboard.payload or {}
    meta = blackboard.metadata or {}

    raw_lines = payload.get("lines") or meta.get("frame_lines")
    if isinstance(raw_lines, list) and raw_lines:
        out: List[Tuple[int, str]] = []
        for idx, item in enumerate(raw_lines):
            if isinstance(item, dict):
                ln = int(item.get("line_number") or item.get("md_line") or (max(1, top_line) + idx))
                txt = str(item.get("text") or "")
                out.append((ln, txt))
            elif isinstance(item, (tuple, list)) and len(item) >= 2:
                out.append((int(item[0]), str(item[1] or "")))
            else:
                out.append((max(1, top_line) + idx, str(item or "")))
        out.sort(key=lambda pair: pair[0])
        return out

    doc_lines: Dict[int, str] = getattr(state_mod, "document_lines", {}) or {}
    if not doc_lines:
        return []

    if top_line > 0 and bottom_line >= top_line:
        return [
            (ln, str(doc_lines[ln]))
            for ln in range(top_line, bottom_line + 1)
            if ln in doc_lines
        ]

    # Fallback: take the last 60 assembled lines in ascending order
    all_keys = sorted(doc_lines.keys())
    tail_keys = all_keys[-60:]
    return [(ln, str(doc_lines[ln])) for ln in tail_keys]


class FileMarkerDetectNode(BaseDagNode):
    id = "file_marker_detect"
    step = "5b"
    group = "position_navigation"
    category = "position_navigation"
    short_name = "File Marker"
    accent_color = "#22d3ee"
    title = "5b. File Marker & CODESCAN Attributes"
    description = (
        "Detects `### <num>. `<path>`` file headings after `## File Contents`, captures "
        "`<!-- CODESCAN_FILE_START -->` attributes (`path`/`patth`, `type`, `size`, `lines`, `chars`), "
        "links each marker to its screenshot frame for AI re-OCR, and publishes live active page & file details."
    )
    default_position = {"x": 1520.0, "y": 140.0}
    default_config = {
        "track_file_contents_section": True,
        "allow_cross_frame_heading_link": True,
        "flag_incomplete_for_ai_recheck": True,
        "max_catalog_items": 500,
    }

    def get_default_config(self) -> Dict[str, Any]:
        return dict(self.default_config)

    async def execute_core(self, blackboard: DagBlackboard) -> NodeExecutionResult:
        import db
        from services import state

        t_start = time.perf_counter()
        now_dt = datetime.now()
        now_iso = now_dt.isoformat()
        payload = dict(blackboard.payload or {})
        cfg = {**self.get_default_config(), **(blackboard.config or {})}

        node_state = state.dag_state.setdefault("nodes", {}).setdefault(self.id, {})
        focr_state = state.dag_state.get("nodes", {}).get("frame_ocr", {}) or {}
        facq_state = state.dag_state.get("nodes", {}).get("frame_acquire", {}) or {}

        # Resolve current frame / page bounds
        top_line = int(
            payload.get("top_line")
            or blackboard.top_line
            or focr_state.get("top_line")
            or state.latest_telemetry.get("current_top_line")
            or 0
        )
        bottom_line = int(
            payload.get("bottom_line")
            or blackboard.bottom_line
            or focr_state.get("bottom_line")
            or state.latest_telemetry.get("current_bottom_line")
            or 0
        )
        frame_id = str(
            payload.get("frame_id")
            or blackboard.frame_id
            or facq_state.get("frame_id")
            or state.orchestration_state.get("last_acquired_frame_id")
            or ""
        )
        frame_info = (getattr(state, "captured_frames", {}) or {}).get(frame_id) or {}
        image_filename = str(
            payload.get("image_filename")
            or frame_info.get("filename")
            or facq_state.get("filename")
            or (Path(str(blackboard.current_image_path)).name if blackboard.current_image_path else "")
            or ""
        )
        page_index = int(
            payload.get("page_index")
            or blackboard.page_index
            or frame_info.get("page_index")
            or facq_state.get("page")
            or state.latest_telemetry.get("current_page")
            or max(1, len(getattr(state, "captured_frames", {}) or {}))
        )

        # Resolve active bundle & part metadata (hydrated from consolidated `_map.md` in Phase 0)
        pid = blackboard.project_id or payload.get("project_id") or state.get_current_project_id() or ""
        active_proj = (db.get_project(pid) if pid else None) or db.get_active_project() or {}
        mp_state = dict(getattr(state, "multipart_bundle_state", {}) or {})
        diag_trace = dict(getattr(state, "project_diagnostics_trace", {}) or {})
        raw_part_drv = dict(diag_trace.get("part_metadata_driver") or {})
        eff_pid_s = str(pid or active_proj.get("id") or "").strip()
        proj_bid_s = str(active_proj.get("bundle_id") or "").strip()
        proj_pno_i = int(active_proj.get("part_number") or 0)
        diag_pid_s = str(diag_trace.get("project_id") or "").strip()
        drv_bid_s = str(raw_part_drv.get("bundle_id") or "").strip()
        drv_pno_i = int(raw_part_drv.get("part_number") or 0)
        part_drv_matches = bool(
            raw_part_drv
            and (
                (not eff_pid_s)
                or (
                    ((not diag_pid_s) or diag_pid_s == eff_pid_s)
                    and ((not drv_bid_s) or (proj_bid_s and drv_bid_s == proj_bid_s))
                    and ((not proj_pno_i) or drv_pno_i in (0, proj_pno_i))
                )
            )
        )
        part_drv = raw_part_drv if part_drv_matches else {}
        mp_bid_s = str(mp_state.get("bundle_id") or "").strip()
        if eff_pid_s and mp_bid_s and mp_bid_s != proj_bid_s:
            mp_state = {}

        part_number = int(
            payload.get("part_number")
            or active_proj.get("part_number")
            or mp_state.get("current_part")
            or part_drv.get("part_number")
            or 1
        )
        total_parts = int(
            payload.get("total_parts")
            or active_proj.get("total_parts")
            or mp_state.get("total_parts")
            or part_drv.get("total_parts")
            or 1
        )
        pred_parts = list(mp_state.get("predetermined_parts") or [])
        pred_match = next(
            (p for p in pred_parts if int(p.get("part_number") or 0) == part_number),
            {},
        )
        part_file_name = str(
            payload.get("part_file_name")
            or active_proj.get("part_file_name")
            or pred_match.get("file_name")
            or mp_state.get("active_file_name")
            or state.latest_alignment_status.get("file_name")
            or active_proj.get("name")
            or ""
        )
        bundle_name = str(
            payload.get("bundle_name")
            or active_proj.get("bundle_name")
            or mp_state.get("base_prefix")
            or part_drv.get("bundle_name")
            or active_proj.get("name")
            or "Bundle"
        )
        files_in_part = int(
            payload.get("files_in_part")
            or active_proj.get("declared_files_in_part")
            or pred_match.get("files_in_part")
            or part_drv.get("files_in_part")
            or 0
        )
        target_total_lines = int(
            blackboard.total_lines
            or active_proj.get("target_total_lines")
            or active_proj.get("declared_part_lines")
            or pred_match.get("declared_lines")
            or state.latest_telemetry.get("target_total_lines")
            or 0
        )

        # Reset part-scoped catalog if the active project or part number changed.
        # Split part files are headerless and begin directly at `### 1.` on Line 1,
        # so `in_file_contents` defaults to True immediately.
        prev_project_id = str(node_state.get("project_id") or "")
        prev_part_number = int(node_state.get("part_number") or 0)
        part_changed = bool(
            (pid and prev_project_id and pid != prev_project_id)
            or (prev_part_number > 0 and prev_part_number != part_number)
        )
        if part_changed:
            catalog: List[Dict[str, Any]] = []
            active_marker: Optional[Dict[str, Any]] = None
            pending_heading: Optional[Dict[str, Any]] = None
            in_file_contents = True
            file_contents_start_line = 1
        else:
            catalog = list(node_state.get("detected_file_markers") or [])
            active_marker = dict(node_state["active_file_marker"]) if isinstance(node_state.get("active_file_marker"), dict) else None
            pending_heading = dict(node_state["pending_file_heading"]) if isinstance(node_state.get("pending_file_heading"), dict) else None
            in_file_contents = bool(node_state.get("in_file_contents_section", True))
            file_contents_start_line = int(node_state.get("file_contents_start_line") or 1)

        ordered_lines = _extract_ordered_lines_for_frame(blackboard, state, top_line, bottom_line)
        if ordered_lines and top_line <= 0:
            top_line = ordered_lines[0][0]
        if ordered_lines and bottom_line <= 0:
            bottom_line = ordered_lines[-1][0]

        new_headings_on_frame: List[Dict[str, Any]] = []
        new_markers_on_frame: List[Dict[str, Any]] = []
        closed_markers_on_frame: List[Dict[str, Any]] = []

        # Load authoritative CODESCAN_INDEX manifest hydrated from `_map.md` in Phase 0 (SQLite / multipart state)
        codescan_index: List[Dict[str, Any]] = merge_codescan_index_entries(
            active_proj.get("codescan_index") if isinstance(active_proj.get("codescan_index"), list) else [],
            pred_match.get("codescan_index") if isinstance(pred_match.get("codescan_index"), list) else [],
        )
        codescan_index_dirty = False
        if files_in_part <= 0 and len(codescan_index) > 0:
            files_in_part = len(codescan_index)

        idx = 0
        n_lines = len(ordered_lines)
        while idx < n_lines:
            ln_num, raw_txt = ordered_lines[idx]
            stripped = raw_txt.strip()

            # 1. Track entry into `## File Contents`
            if FILE_CONTENTS_SECTION_RE.match(stripped):
                in_file_contents = True
                if file_contents_start_line <= 0:
                    file_contents_start_line = ln_num
                idx += 1
                continue

            # 2. Detect `### <num>. `<path/filename>`` heading line
            heading = parse_file_heading_line(stripped)
            if heading is not None:
                in_file_contents = True
                pending_heading = {
                    "file_number": int(heading["file_number"]),
                    "path": heading["path"],
                    "normalized_path": heading["normalized_path"],
                    "strict_backtick_match": bool(heading["strict_backtick_match"]),
                    "md_line": ln_num,
                    "frame_id": frame_id,
                    "image_filename": image_filename,
                    "page_index": page_index,
                    "raw_line": stripped,
                }
                new_headings_on_frame.append(dict(pending_heading))
                idx += 1
                continue

            # 3. Detect `<!-- CODESCAN_FILE_START ... -->` (supporting wrapped continuation lines)
            if CODESCAN_START_RESILIENT_RE.match(stripped):
                combined = stripped
                end_idx = idx
                is_wrapped = False
                if "-->" not in combined:
                    look = idx + 1
                    while look < min(n_lines, idx + 4):
                        nxt_txt = ordered_lines[look][1].strip()
                        if not nxt_txt or nxt_txt.startswith("```") or parse_file_heading_line(nxt_txt):
                            break
                        combined = f"{combined} {nxt_txt}"
                        end_idx = look
                        is_wrapped = True
                        if "-->" in nxt_txt:
                            break
                        look += 1

                # Only associate pending_heading if it's reasonably close (within 8 lines or cross-frame carryover)
                matched_heading = None
                if pending_heading is not None:
                    h_ln = int(pending_heading.get("md_line") or 0)
                    if h_ln <= 0 or abs(ln_num - h_ln) <= 8 or bool(cfg.get("allow_cross_frame_heading_link", True)):
                        matched_heading = pending_heading

                fallback_p = str((matched_heading or {}).get("path") or "")
                parsed_attrs = parse_codescan_start_attributes(combined, fallback_path=fallback_p)

                # Cross-reference preemptive CODESCAN_INDEX entry by file_number, normalized_path, or line number
                matched_idx_entry = None
                cand_fnum = int((matched_heading or {}).get("file_number") or 0)
                cand_np = str(parsed_attrs.get("normalized_path") or "").strip().lower()
                for idx_e in codescan_index:
                    e_fn = int(idx_e.get("file_number") or 0)
                    e_np = str(idx_e.get("normalized_path") or "").strip().lower()
                    e_sl = int(idx_e.get("start_line") or 0)
                    if (cand_np and e_np == cand_np) or (cand_fnum > 0 and e_fn == cand_fnum) or (e_sl > 0 and abs(e_sl - ln_num) <= 2):
                        matched_idx_entry = idx_e
                        break

                raw_path = str(parsed_attrs.get("path") or fallback_p or (matched_idx_entry.get("path") if matched_idx_entry else "") or "")
                norm_path = str(parsed_attrs.get("normalized_path") or normalize_vfs_path(raw_path))
                short_name = Path(norm_path).name if norm_path else ""
                has_all = bool(parsed_attrs.get("has_all_attributes"))
                needs_recheck = bool(cfg.get("flag_incomplete_for_ai_recheck", True) and not has_all)
                exp_start_ln = int(parsed_attrs.get("start_line") or (matched_idx_entry.get("start_line") if matched_idx_entry else 0) or ln_num)
                exp_end_ln = int(parsed_attrs.get("end_line") or (matched_idx_entry.get("end_line") if matched_idx_entry else 0) or 0)

                if matched_idx_entry is not None:
                    if parsed_attrs.get("type"):
                        matched_idx_entry["type"] = str(parsed_attrs["type"])
                    if int(parsed_attrs.get("chars") or 0) > 0:
                        matched_idx_entry["chars"] = int(parsed_attrs["chars"])
                    matched_idx_entry["start_marker_detected"] = True
                    codescan_index_dirty = True

                marker_entry: Dict[str, Any] = {
                    "file_number": int((matched_heading or {}).get("file_number") or (matched_idx_entry.get("file_number") if matched_idx_entry else 0) or 0) or None,
                    "heading_path": str((matched_heading or {}).get("path") or ""),
                    "heading_md_line": int((matched_heading or {}).get("md_line") or 0) or None,
                    "heading_frame_id": str((matched_heading or {}).get("frame_id") or frame_id),
                    "path": raw_path,
                    "patth": raw_path,
                    "raw_path_attr_name": str(parsed_attrs.get("raw_path_attr_name") or "path"),
                    "normalized_path": norm_path,
                    "short_name": short_name,
                    "type": str(parsed_attrs.get("type") or ""),
                    "size": int(parsed_attrs.get("size") or (matched_idx_entry.get("size") if matched_idx_entry else 0) or 0),
                    "lines": int(parsed_attrs.get("lines") or (matched_idx_entry.get("lines") if matched_idx_entry else 0) or 0),
                    "chars": int(parsed_attrs.get("chars") or 0),
                    "start_line": exp_start_ln,
                    "end_line": exp_end_ln,
                    "has_all_attributes": has_all,
                    "needs_ai_recheck": needs_recheck,
                    "is_wrapped": is_wrapped,
                    "canonical_tag": str(parsed_attrs.get("canonical_tag") or ""),
                    "raw_marker_text": combined,
                    "md_line": ln_num,
                    "marker_md_line": ln_num,
                    "frame_id": frame_id,
                    "image_filename": image_filename,
                    "image_url": f"/frames/{image_filename}" if image_filename else "",
                    "page_index": page_index,
                    "part_number": part_number,
                    "total_parts": total_parts,
                    "part_file_name": part_file_name,
                    "bundle_name": bundle_name,
                    "status": "scanning_active",
                    "detected_at": now_iso,
                }

                # Upsert into per-part catalog (deduplicate by file_number or normalized_path + line)
                updated_existing = False
                for existing in catalog:
                    same_num = bool(
                        marker_entry["file_number"]
                        and existing.get("file_number") == marker_entry["file_number"]
                    )
                    same_path = bool(
                        norm_path
                        and str(existing.get("normalized_path") or "") == norm_path
                        and abs(int(existing.get("md_line") or 0) - ln_num) <= 4
                    )
                    if same_num or same_path:
                        existing.update({k: v for k, v in marker_entry.items() if v not in (None, "", 0) or k in ("has_all_attributes", "needs_ai_recheck", "status")})
                        updated_existing = True
                        break
                if not updated_existing:
                    catalog.append(marker_entry)
                    max_cat = int(cfg.get("max_catalog_items", 500) or 500)
                    if len(catalog) > max_cat:
                        catalog = catalog[-max_cat:]

                active_marker = dict(marker_entry)
                new_markers_on_frame.append(dict(marker_entry))
                pending_heading = None

                # Persist to project_diagnostics_trace.json for downstream scoring & AI re-OCR
                try:
                    state.record_code_scan_start_trace(
                        marker_entry,
                        frame_id=frame_id,
                        page_index=page_index,
                        md_line=ln_num,
                        part_number=part_number,
                        source_node=self.id,
                        persist=True,
                    )
                except Exception:
                    pass

                idx = end_idx + 1
                continue

            # 4. Detect `<!-- CODESCAN_FILE_END -->`
            if CODESCAN_END_RESILIENT_RE.match(stripped):
                end_rec = {
                    "md_line": ln_num,
                    "frame_id": frame_id,
                    "page_index": page_index,
                    "raw_text": stripped,
                }
                closed_markers_on_frame.append(end_rec)
                if active_marker is not None:
                    active_marker["end_md_line"] = ln_num
                    active_marker["end_frame_id"] = frame_id
                    active_marker["status"] = "captured"
                    for existing in catalog:
                        if (
                            (active_marker.get("file_number") and existing.get("file_number") == active_marker.get("file_number"))
                            or (active_marker.get("normalized_path") and existing.get("normalized_path") == active_marker.get("normalized_path"))
                        ):
                            existing["end_md_line"] = ln_num
                            existing["end_frame_id"] = frame_id
                            existing["status"] = "captured"
                            break
                idx += 1
                continue

            idx += 1

        # If a `### N. \`path\`` heading was detected at the very bottom of this frame without
        # `<!-- CODESCAN_FILE_START` yet, keep `pending_heading` for the next frame AND expose it cleanly
        catalog.sort(key=lambda item: (int(item.get("md_line") or 0), int(item.get("file_number") or 0)))

        # Preemptively determine expected file for current frame range & verify completed files via VFS immediately
        expected_file_for_frame = None
        if codescan_index and bottom_line > 0:
            for idx_e in codescan_index:
                e_sl = int(idx_e.get("start_line") or 0)
                e_el = int(idx_e.get("end_line") or 0)
                if e_sl > 0 and e_el >= e_sl and e_sl <= bottom_line and e_el >= max(1, top_line):
                    expected_file_for_frame = idx_e
                    break

        crossed_indexed_file_end = bool(
            codescan_index
            and bottom_line > 0
            and any(
                e.get("verification_status") == "pending"
                and int(e.get("end_line") or 0) > 0
                and bottom_line >= int(e.get("end_line") or 0)
                for e in codescan_index
            )
        )
        codescan_index_summary: Dict[str, Any] = {
            "total": len(codescan_index),
            "matched": sum(1 for e in codescan_index if e.get("verification_status") == "matched"),
            "mismatch": sum(1 for e in codescan_index if e.get("verification_status") == "mismatch"),
            "pending": sum(1 for e in codescan_index if e.get("verification_status") not in ("matched", "mismatch")),
            "has_index": len(codescan_index) > 0,
        }
        verified_file_just_now = False

        if (closed_markers_on_frame or crossed_indexed_file_end) and getattr(state, "document_lines", None):
            try:
                max_doc_ln = max(int(k) for k in state.document_lines.keys())
                doc_arr: List[str] = []
                for ln_i in range(1, max_doc_ln + 1):
                    v_i = state.document_lines.get(ln_i, "")
                    doc_arr.append(v_i.get("text", "") if isinstance(v_i, dict) else (v_i.text if hasattr(v_i, "text") else str(v_i)))
                cs_verify = await asyncio.to_thread(
                    verify_codescan_file_markers_and_metrics,
                    doc_arr,
                    project_id=pid or None,
                    self_heal=False,
                    recover_wrapped_from_png=False,
                    preemptive_codescan_index=codescan_index,
                    is_part_complete=bool(target_total_lines > 0 and bottom_line >= target_total_lines),
                )
                if isinstance(cs_verify.get("codescan_index"), list) and cs_verify["codescan_index"]:
                    codescan_index = cs_verify["codescan_index"]
                    codescan_index_summary = dict(cs_verify.get("codescan_index_summary") or codescan_index_summary)
                    codescan_index_dirty = True
                    verified_file_just_now = True
            except Exception:
                pass

            # Trigger file-level background agent swarm for each completed file marker so
            # Sandbox file recreation + `_map.md` JSON attribute comparison update the left sidebar chip!
            if pid:
                try:
                    from services.file_verification_swarm import file_verification_swarm
                    from services.map_driven_workflow_service import ensure_project_map_files_seeded
                    _, _, seeded_mfs = ensure_project_map_files_seeded(pid)
                    closed_fnums = {
                        int(cm.get("file_number") or 0)
                        for cm in closed_markers_on_frame
                        if isinstance(cm, dict) and int(cm.get("file_number") or 0) > 0
                    }
                    closed_paths = {
                        normalize_vfs_path(str(cm.get("path") or "")).lower()
                        for cm in closed_markers_on_frame
                        if isinstance(cm, dict) and cm.get("path")
                    }
                    for mf in seeded_mfs:
                        mf_num = int(mf.get("file_number") or 0)
                        mf_path = normalize_vfs_path(str(mf.get("normalized_path") or mf.get("full_path") or "")).lower()
                        mf_end = int(mf.get("end_line") or 0)
                        is_closed = (
                            (mf_num > 0 and mf_num in closed_fnums)
                            or (mf_path and mf_path in closed_paths)
                            or (mf_end > 0 and bottom_line >= mf_end and str(mf.get("swarm_status") or "pending") == "pending")
                        )
                        if is_closed:
                            file_verification_swarm.enqueue_file(
                                pid,
                                mf,
                                run_rapidocr_on_missing=False,
                                broadcast=True,
                            )
                except Exception:
                    pass

        if codescan_index_dirty and pid and codescan_index:
            try:
                db.update_project_codescan_index(
                    pid,
                    codescan_index,
                    merge=(not verified_file_just_now),
                )
            except Exception:
                pass
            # Sync live codescan_index back onto multipart_bundle_state predetermined_parts for this part
            try:
                for pp in (state.multipart_bundle_state.get("predetermined_parts") or []):
                    if int(pp.get("part_number") or 0) == part_number:
                        pp["codescan_index"] = codescan_index
                        pp["codescan_index_summary"] = codescan_index_summary
                        if not pp.get("files_in_part") and len(codescan_index) > 0:
                            pp["files_in_part"] = len(codescan_index)
                        break
            except Exception:
                pass

        next_expected_file = next(
            (e for e in codescan_index if e.get("verification_status") == "pending"),
            None,
        )

        current_scan_page: Dict[str, Any] = {
            "bundle_name": bundle_name,
            "part_number": part_number,
            "total_parts": total_parts,
            "part_label": f"Part {part_number} of {total_parts}",
            "part_file_name": part_file_name,
            "files_in_part": files_in_part,
            "detected_files_count": len(catalog),
            "page_index": page_index,
            "frame_id": frame_id,
            "image_filename": image_filename,
            "image_url": f"/frames/{image_filename}" if image_filename else "",
            "top_line": top_line,
            "bottom_line": bottom_line,
            "target_total_lines": target_total_lines,
            "in_file_contents_section": in_file_contents,
            "file_contents_start_line": file_contents_start_line,
            "codescan_index_summary": codescan_index_summary,
            "updated_at": now_iso,
        }

        dur_ms = max(1, int((time.perf_counter() - t_start) * 1000))
        files_denom = f"/{files_in_part}" if files_in_part > 0 else ""
        idx_badge = (
            f" · ✓{codescan_index_summary['matched']}/✗{codescan_index_summary['mismatch']}/{codescan_index_summary['total']} idx"
            if codescan_index_summary.get("has_index")
            else ""
        )
        if active_marker:
            fnum_pfx = f"#{active_marker['file_number']} " if active_marker.get("file_number") else ""
            insight = (
                f"Part {part_number}/{total_parts} Pg {page_index} · "
                f"{fnum_pfx}{active_marker.get('short_name') or active_marker.get('path') or 'File'} "
                f"({active_marker.get('type') or '?'}, {active_marker.get('lines', 0)} ln, "
                f"{active_marker.get('size', 0)} B) · {len(catalog)}{files_denom} files{idx_badge}"
            )
        elif pending_heading:
            insight = (
                f"Part {part_number}/{total_parts} Pg {page_index} · "
                f"Heading #{pending_heading['file_number']} detected — awaiting CODESCAN_FILE_START on next lines{idx_badge}"
            )
        else:
            insight = (
                f"Part {part_number}/{total_parts} Pg {page_index} (Ln {top_line}–{bottom_line}) · "
                f"{'In File Contents' if in_file_contents else 'Scanning Part Content'} · "
                f"{len(catalog)}{files_denom} files cataloged{idx_badge}"
            )

        node_state.update({
            "status": "completed",
            "is_active": False,
            "project_id": pid,
            "part_number": part_number,
            "total_parts": total_parts,
            "part_file_name": part_file_name,
            "files_in_part": files_in_part,
            "detected_files_count": len(catalog),
            "in_file_contents_section": in_file_contents,
            "file_contents_start_line": file_contents_start_line,
            "current_scan_page": current_scan_page,
            "active_file_marker": active_marker,
            "pending_file_heading": pending_heading,
            "detected_file_markers": catalog,
            "codescan_index": codescan_index,
            "codescan_index_summary": codescan_index_summary,
            "expected_file_for_frame": expected_file_for_frame,
            "next_expected_file": next_expected_file,
            "new_headings_on_frame": new_headings_on_frame,
            "new_markers_on_frame": new_markers_on_frame,
            "closed_markers_on_frame": closed_markers_on_frame,
            "needs_ai_recheck_count": sum(1 for item in catalog if item.get("needs_ai_recheck")),
            "evaluator": "File Heading & CODESCAN Marker Evaluator",
            "telemetry_insight": insight,
            "error": None,
            "duration_ms": dur_ms,
            "finished_at": now_dt.strftime("%H:%M:%S"),
        })

        # Mirror live queryable state onto latest_telemetry so UI & APIs can read it at any time during DAG 2
        state.latest_telemetry["current_scan_page"] = current_scan_page
        state.latest_telemetry["active_file_marker"] = active_marker
        state.latest_telemetry["file_markers_detected_count"] = len(catalog)
        state.latest_telemetry["files_in_part"] = files_in_part
        state.latest_telemetry["codescan_index"] = codescan_index
        state.latest_telemetry["codescan_index_summary"] = codescan_index_summary
        state.latest_telemetry["expected_file_for_frame"] = expected_file_for_frame
        state.latest_telemetry["next_expected_file"] = next_expected_file
        if active_marker:
            state.latest_telemetry["active_codescan_file"] = {
                "file_number": active_marker.get("file_number"),
                "path": active_marker.get("path", ""),
                "patth": active_marker.get("patth", ""),
                "normalized_path": active_marker.get("normalized_path", ""),
                "short_name": active_marker.get("short_name", ""),
                "type": active_marker.get("type", ""),
                "size": int(active_marker.get("size") or 0),
                "lines": int(active_marker.get("lines") or 0),
                "chars": int(active_marker.get("chars") or 0),
                "start_line": int(active_marker.get("start_line") or 0),
                "end_line": int(active_marker.get("end_line") or 0),
                "md_line": int(active_marker.get("md_line") or 0),
                "frame_id": active_marker.get("frame_id", ""),
                "image_filename": active_marker.get("image_filename", ""),
                "page_index": int(active_marker.get("page_index") or page_index),
                "part_number": part_number,
                "total_parts": total_parts,
                "part_file_name": part_file_name,
                "status": active_marker.get("status", "scanning_active"),
            }

        # Attach newly detected markers onto captured_frames entry for frame-level cross-referencing
        if frame_id and frame_id in getattr(state, "captured_frames", {}):
            state.captured_frames[frame_id]["codescan_starts"] = new_markers_on_frame
            state.captured_frames[frame_id]["codescan_ends"] = closed_markers_on_frame
            state.captured_frames[frame_id]["active_file_marker"] = active_marker

        try:
            if codescan_index_dirty and pid:
                await state.ws_manager.broadcast({
                    "type": "codescan_index_updated",
                    "project_id": pid,
                    "part_number": part_number,
                    "codescan_index": codescan_index,
                    "codescan_index_summary": codescan_index_summary,
                    "multipart_state": state.multipart_bundle_state,
                })
            await state.ws_manager.broadcast({
                "type": "dag_updated",
                "dag": state.dag_state,
                "node_id": self.id,
                "telemetry": state.latest_telemetry,
            })
        except Exception:
            pass

        return NodeExecutionResult(
            node_id=self.id,
            status="success",
            message=insight,
            data={
                "current_scan_page": current_scan_page,
                "active_file_marker": active_marker,
                "pending_file_heading": pending_heading,
                "detected_files_count": len(catalog),
                "files_in_part": files_in_part,
                "codescan_index": codescan_index,
                "codescan_index_summary": codescan_index_summary,
                "expected_file_for_frame": expected_file_for_frame,
                "next_expected_file": next_expected_file,
                "new_headings_count": len(new_headings_on_frame),
                "new_markers_count": len(new_markers_on_frame),
                "new_markers": new_markers_on_frame,
                "in_file_contents_section": in_file_contents,
            },
        )
