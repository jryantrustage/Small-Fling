"""
Node 0d: CODESCAN_INDEX Extraction, Preamble Correlation & Stop Gate.

Runs inside Phase 0 ("Bundle Detect") after Node 0c (`part_directory_structure`).
Responsible for:
  1. Extracting the `<!-- CODESCAN_INDEX_START -->` ... `<!-- CODESCAN_INDEX_END -->` table
     (`# | Path | Start Line | End Line | Lines | Bytes`) for the current markdown part.
  2. Correlating all three P0 stages:
     - Node 0b Header (`files_in_part`, `part_size_kb`, `declared_lines`, `declared_chars`)
     - Node 0c `## Directory Structure` (`file_ranges` `[Lstart-Lend]`)
     - Node 0d `CODESCAN_INDEX` table entries
  3. Enforcing the strict P0 Stop Gate: persisting the part's real preamble screen captures
     into SQLite (`frames` + `document_lines` + PNGs) ONLY through `<!-- CODESCAN_INDEX_END -->`
     (zero frames captured or saved past `CODESCAN_INDEX_END` during Phase 0).
  4. Persisting the part's verified `codescan_index` to SQLite and broadcasting live UI updates
     so each part expands in the left sidebar to display its pages & attributes, then signaling
     loop-advance (`0d -> 0b`) to the next part or handoff (`0d -> 1`) once all parts finish.
"""

import time
from datetime import datetime
from typing import Any, Dict, List

from dag_nodes.base import BaseDagNode, DagBlackboard, NodeExecutionResult


class PartCodescanIndexNode(BaseDagNode):
    id = "part_codescan_index"
    step = "0d"
    group = "markdown_file_change"
    category = "markdown_file_change"
    short_name = "Index & Stop"
    accent_color = "#22d3ee"
    title = "0d. CODESCAN_INDEX & Stop Gate (Next Part)"
    description = (
        "Extracts `<!-- CODESCAN_INDEX_START -->` ... `<!-- CODESCAN_INDEX_END -->` file attributes "
        "(`#`, `Path`, `Start Line`, `End Line`, `Lines`, `Bytes`), correlates against Node 0b Header "
        "& Node 0c Directory Structure, saves the part's preamble frames strictly up to `CODESCAN_INDEX_END` "
        "(hard Stop Gate), populates the left sidebar, and advances to the next bundle part."
    )
    default_position = {"x": 600.0, "y": 140.0}
    default_config = {
        "stop_at_codescan_index_end": True,
        "persist_preamble_frames": True,
        "replace_existing_p0_frames": True,
        "correlate_directory_structure": True,
    }

    def get_default_config(self) -> Dict[str, Any]:
        return dict(self.default_config)

    async def execute_core(self, blackboard: DagBlackboard) -> NodeExecutionResult:
        import db
        from services import state
        from services.ui_automator_service import persist_p0_preamble_frames_for_project
        from dag_nodes.markdown_tag_parser_node import (
            correlate_part_preamble_metadata,
            estimate_max_markdown_lines_for_part,
            parse_codescan_index_entries,
            parse_directory_structure_tree,
        )

        t_start = time.perf_counter()
        payload = dict(blackboard.payload or {})
        cfg = {**self.get_default_config(), **(blackboard.config or {})}
        idx_node = state.dag_state.get("nodes", {}).setdefault(self.id, {})

        part_number = int(payload.get("part_number") or 1)
        total_parts = max(1, int(payload.get("total_parts") or 1))
        file_name = str(payload.get("file_name") or "")
        bundle_id = str(payload.get("bundle_id") or state.multipart_bundle_state.get("bundle_id") or "")
        project_id = str(payload.get("project_id") or state.get_current_project_id() or "")
        part_header = dict(payload.get("part_header") or {})
        dir_struct = dict(payload.get("directory_structure") or {})
        preamble_frames: List[Dict[str, Any]] = list(payload.get("preamble_frames") or [])
        raw_index: List[Dict[str, Any]] = list(payload.get("codescan_index") or [])
        index_start_line = int(payload.get("codescan_index_start_line") or 0)
        index_end_line = int(payload.get("codescan_index_end_line") or 0)
        codescan_index_complete = bool(payload.get("codescan_index_complete"))
        stop_gate_triggered = bool(payload.get("stop_gate_triggered") or codescan_index_complete or index_end_line > 0)
        stop_gate_reason = str(payload.get("stop_gate_reason") or "")
        has_next_part = bool(payload.get("has_next_part", False))
        next_part_number = payload.get("next_part_number")
        reset_parts = bool(payload.get("reset_parts_list", False))
        persist_frames_enabled = bool(payload.get("persist_preamble_frames", cfg.get("persist_preamble_frames", True)))
        replace_existing_p0 = bool(payload.get("replace_existing_p0_frames", cfg.get("replace_existing_p0_frames", True)))
        verification_error = payload.get("verification_error")

        # Support running Node 0d directly in isolation against an active project's saved document_lines
        if not raw_index and project_id:
            doc_lines = db.get_document_lines(project_id)
            if doc_lines:
                sorted_lns = sorted(doc_lines.keys())
                start_off = sorted_lns[0]
                max_ln = min(sorted_lns[-1], start_off + 1500)
                md_lines = [str((doc_lines.get(ln) or {}).get("text") or "") for ln in range(start_off, max_ln + 1)]
                parsed_idx = parse_codescan_index_entries(
                    md_lines,
                    start_line_offset=start_off,
                    allow_unbracketed_rows=False,
                    max_part_lines=estimate_max_markdown_lines_for_part(
                        int(part_header.get("declared_lines") or 0),
                        int(part_header.get("files_in_part") or 0),
                    ),
                )
                raw_index = list(parsed_idx.get("entries") or [])
                if index_start_line <= 0:
                    index_start_line = int(parsed_idx.get("index_start_line") or 0)
                if index_end_line <= 0:
                    index_end_line = int(parsed_idx.get("index_end_line") or 0)
                codescan_index_complete = bool(codescan_index_complete or parsed_idx.get("index_complete"))
                stop_gate_triggered = bool(stop_gate_triggered or parsed_idx.get("has_codescan_index_end"))
                if not dir_struct.get("file_ranges"):
                    dir_struct = parse_directory_structure_tree(md_lines, start_line_offset=start_off)

        # Filter out any out-of-part rows using the markdown line-count ceiling
        decl_lines_val = int(part_header.get("declared_lines") or payload.get("declared_lines") or 0)
        files_in_part_val = int(part_header.get("files_in_part") or payload.get("files_in_part") or 0)
        if decl_lines_val > 0 and raw_index:
            max_md_lines = estimate_max_markdown_lines_for_part(decl_lines_val, files_in_part_val)
            raw_index = [
                e for e in raw_index
                if int(e.get("start_line") or 0) <= max_md_lines + 15
                and int(e.get("end_line") or 0) <= max_md_lines + 25
            ]

        # Correlate Node 0b (Header) <-> Node 0c (Directory Structure) <-> Node 0d (CODESCAN_INDEX)
        correlation = correlate_part_preamble_metadata(
            part_header,
            dir_struct,
            raw_index,
            verification_error=str(verification_error) if verification_error else None,
        )
        correlated_entries = list(correlation.get("correlated_entries") or raw_index)

        # Persist real P0 preamble screen captures (showing Header, Directory Tree, and Index sections)
        # strictly up to CODESCAN_INDEX_END AFTER header, dirtree, and index have completed!
        persist_res = {
            "saved_frames": [],
            "saved_frame_count": 0,
            "saved_line_count": 0,
            "max_preamble_line": 0,
            "stopped_at_index_end_line": index_end_line,
            "preamble_sections_captured": [],
        }
        if persist_frames_enabled and project_id and preamble_frames:
            persist_res = persist_p0_preamble_frames_for_project(
                project_id=project_id,
                part_number=part_number,
                preamble_frames=preamble_frames,
                index_end_line=index_end_line if bool(cfg.get("stop_at_codescan_index_end", True)) else 0,
                replace_existing_p0=replace_existing_p0,
            )

        saved_frame_cnt = int(persist_res.get("saved_frame_count") or 0)
        saved_line_cnt = int(persist_res.get("saved_line_count") or 0)
        sections_captured: List[str] = list(persist_res.get("preamble_sections_captured") or [])

        p0_verification_obj = {
            "overall_status": str(correlation.get("overall_p0_status") or "undetermined"),
            "header_status": str(correlation.get("header_status") or "undetermined"),
            "header_match_pct": float(correlation.get("header_match_pct") or 0.0),
            "dir_tree_status": str(correlation.get("dir_tree_status") or "undetermined"),
            "dir_tree_match_pct": float(correlation.get("dir_tree_match_pct") or 0.0),
            "codescan_index_status": str(correlation.get("codescan_index_status") or "undetermined"),
            "codescan_index_match_pct": float(correlation.get("codescan_index_match_pct") or 0.0),
            "p0_file_counts": dict(correlation.get("p0_file_counts") or {}),
            "preamble_frames_saved": saved_frame_cnt,
            "preamble_lines_saved": saved_line_cnt,
            "preamble_sections_captured": sections_captured,
            "stop_gate_triggered": stop_gate_triggered,
            "codescan_index_end_line": index_end_line,
            "discrepancies": list(correlation.get("discrepancies") or []),
            "error": str(verification_error) if verification_error else None,
        }

        # Persist correlated CODESCAN_INDEX, updated Directory Tree status, & 4-tier P0 verification into SQLite
        if project_id:
            try:
                if correlated_entries:
                    db.update_project_codescan_index(project_id, correlated_entries, merge=False)
                if dir_struct:
                    ds_final = {
                        **dir_struct,
                        "verification_status": p0_verification_obj["dir_tree_status"],
                        "match_pct": p0_verification_obj["dir_tree_match_pct"],
                    }
                    db.update_project_directory_structure(project_id, ds_final, p0_verification=p0_verification_obj)
                else:
                    db.update_project_p0_verification(project_id, p0_verification_obj)
            except Exception:
                pass

        # Update Node 0c's stored verification_status for this part so 0c reflects post-correlation green/orange/red too!
        try:
            ds_node_state = state.dag_state.get("nodes", {}).get("part_directory_structure")
            if isinstance(ds_node_state, dict):
                for ds_pt in (ds_node_state.get("parts_directory_structure") or []):
                    if isinstance(ds_pt, dict) and int(ds_pt.get("part_number") or 0) == part_number:
                        ds_pt["verification_status"] = p0_verification_obj["dir_tree_status"]
                        ds_pt["match_pct"] = p0_verification_obj["dir_tree_match_pct"]
                        break
        except Exception:
            pass

        # Broadcast live frame captures & sidebar index/chip updates for this part
        if project_id and persist_res.get("saved_frames"):
            cur_active_pid = state.get_current_project_id()
            if cur_active_pid == project_id:
                for sf in persist_res["saved_frames"]:
                    try:
                        await state.ws_manager.broadcast({
                            "type": "new_frame",
                            "data": sf,
                            "frame": sf,
                        })
                    except Exception:
                        pass

        if project_id and (correlated_entries or saved_frame_cnt > 0 or verification_error):
            try:
                idx_summary = {
                    "total": len(correlated_entries),
                    "matched": sum(1 for e in correlated_entries if e.get("verification_status") == "matched"),
                    "mismatch": sum(1 for e in correlated_entries if e.get("verification_status") == "mismatch"),
                    "pending": sum(1 for e in correlated_entries if e.get("verification_status", "pending") == "pending"),
                    "has_index": len(correlated_entries) > 0,
                }
                updated_proj_row = db.get_project(project_id)
                await state.ws_manager.broadcast({
                    "type": "codescan_index_updated",
                    "project_id": project_id,
                    "bundle_id": bundle_id,
                    "part_number": part_number,
                    "codescan_index": correlated_entries,
                    "codescan_index_summary": idx_summary,
                    "p0_verification": p0_verification_obj,
                    "directory_structure": (updated_proj_row or {}).get("directory_structure") or dir_struct,
                    "frame_count": int((updated_proj_row or {}).get("frame_count") or saved_frame_cnt),
                    "saved_frames": persist_res.get("saved_frames") or [],
                })
                if updated_proj_row:
                    await state.ws_manager.broadcast({
                        "type": "project_updated",
                        "project": updated_proj_row,
                        "projects": db.get_projects(),
                    })
            except Exception:
                pass

        if not stop_gate_reason:
            if stop_gate_triggered and index_end_line > 0:
                stop_gate_reason = f"Stopped at <!-- CODESCAN_INDEX_END --> (Line {index_end_line}) — {saved_frame_cnt} preamble frame(s) captured"
            elif stop_gate_triggered:
                stop_gate_reason = f"Stopped at <!-- CODESCAN_INDEX_END --> — {saved_frame_cnt} preamble frame(s) captured"
            else:
                stop_gate_reason = f"Captured {saved_frame_cnt} preamble frame(s)"

        part_row = {
            "part_number": part_number,
            "total_parts": total_parts,
            "part_label": f"{part_number} of {total_parts}",
            "file_name": file_name,
            "project_id": project_id,
            "bundle_id": bundle_id,
            "preamble_frames_saved": saved_frame_cnt,
            "preamble_lines_saved": saved_line_cnt,
            "preamble_sections_captured": sections_captured,
            "max_preamble_line": int(persist_res.get("max_preamble_line") or 0),
            "codescan_index_start_line": index_start_line,
            "codescan_index_end_line": index_end_line,
            "stop_gate_triggered": stop_gate_triggered,
            "stop_gate_reason": stop_gate_reason,
            "header_files_in_part": int(correlation.get("header_files_in_part") or files_in_part_val),
            "dir_structure_files_count": int(correlation.get("dir_structure_files_count") or 0),
            "codescan_index_count": len(correlated_entries),
            "codescan_index_complete": codescan_index_complete,
            "correlation_status": str(correlation.get("status") or "pending"),
            "overall_p0_status": p0_verification_obj["overall_status"],
            "header_status": p0_verification_obj["header_status"],
            "header_match_pct": p0_verification_obj["header_match_pct"],
            "dir_tree_status": p0_verification_obj["dir_tree_status"],
            "dir_tree_match_pct": p0_verification_obj["dir_tree_match_pct"],
            "codescan_index_status": p0_verification_obj["codescan_index_status"],
            "codescan_index_match_pct": p0_verification_obj["codescan_index_match_pct"],
            "p0_file_counts": p0_verification_obj["p0_file_counts"],
            "p0_verification": p0_verification_obj,
            "correlation_summary": str(correlation.get("summary") or ""),
            "discrepancies": list(correlation.get("discrepancies") or []),
            "entries": correlated_entries,
        }

        existing_parts: List[Dict[str, Any]] = [] if reset_parts else [
            dict(p) for p in (idx_node.get("parts_index_summary") or [])
            if isinstance(p, dict) and int(p.get("part_number") or 0) != part_number
        ]
        existing_parts.append(part_row)
        existing_parts.sort(key=lambda r: int(r.get("part_number") or 0))

        total_frames_saved = sum(int(p.get("preamble_frames_saved") or 0) for p in existing_parts)
        total_indexed_files = sum(int(p.get("codescan_index_count") or 0) for p in existing_parts)
        indexed_parts_cnt = sum(1 for p in existing_parts if int(p.get("codescan_index_count") or 0) > 0)
        dur_ms = max(1, int((time.perf_counter() - t_start) * 1000))

        next_note = (
            f" -> advancing to Part {next_part_number}/{total_parts}"
            if (has_next_part and next_part_number)
            else " -> all bundle parts indexed"
        )
        insight = (
            f"Part {part_number}/{total_parts}: {len(correlated_entries)} indexed file(s), "
            f"{saved_frame_cnt} preamble frame(s) saved, stop gate={'ON' if stop_gate_triggered else 'OFF'} "
            f"[{correlation.get('summary') or 'correlated'}]{next_note}"
        )

        idx_node.update({
            "status": "completed",
            "is_active": False,
            "current_part": part_number,
            "total_parts": total_parts,
            "indexed_parts_count": indexed_parts_cnt,
            "total_preamble_frames_saved": total_frames_saved,
            "total_indexed_files": total_indexed_files,
            "stop_gate_active": stop_gate_triggered,
            "last_stop_gate_reason": stop_gate_reason,
            "last_index_end_line": index_end_line,
            "has_next_part": has_next_part,
            "next_part_number": next_part_number,
            "parts_index_summary": existing_parts,
            "telemetry_insight": insight,
            "error": None,
            "duration_ms": dur_ms,
            "finished_at": datetime.now().strftime("%H:%M:%S"),
            "evaluator": {
                "type": "part_codescan_index",
                "passed": bool(len(correlated_entries) > 0 or saved_frame_cnt > 0),
                "expected": "Parse CODESCAN_INDEX, correlate Header & DirTree, save preamble frames & stop at CODESCAN_INDEX_END",
                "actual": insight,
            },
        })

        try:
            await state.ws_manager.broadcast({
                "type": "dag_updated",
                "dag": state.dag_state,
                "node_id": self.id,
            })
        except Exception:
            pass

        return NodeExecutionResult(
            node_id=self.id,
            status="success",
            message=insight,
            data={
                "part_number": part_number,
                "total_parts": total_parts,
                "project_id": project_id,
                "codescan_index": correlated_entries,
                "codescan_index_count": len(correlated_entries),
                "codescan_index_complete": codescan_index_complete,
                "codescan_index_start_line": index_start_line,
                "codescan_index_end_line": index_end_line,
                "correlation": correlation,
                "p0_verification": p0_verification_obj,
                "saved_frames": persist_res.get("saved_frames", []),
                "saved_frame_count": saved_frame_cnt,
                "saved_line_count": saved_line_cnt,
                "preamble_sections_captured": sections_captured,
                "stop_gate_triggered": stop_gate_triggered,
                "stop_gate_reason": stop_gate_reason,
                "has_next_part": has_next_part,
                "next_part_number": next_part_number,
                "part_summary": part_row,
            },
        )
