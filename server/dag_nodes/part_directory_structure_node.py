"""
Node 0c: Directory Structure Extraction (`## Directory Structure` Files & Line Ranges).

Runs inside Phase 0 ("Bundle Detect") immediately after Node 0b (`part_metadata_scan`)
captures the part's top header frame(s). Parses the `## Directory Structure` tree from
the captured preamble frames/lines to determine:
  - Every file belonging to the current markdown part (reconstructing hierarchical paths)
  - Each file's declared `[Lstart-Lend]` markdown line bounds (e.g. `fonts.d.ts [L41-L50]`)
  - Correlation of discovered file count against `Files in this part` from Node 0b.
"""

import time
from datetime import datetime
from typing import Any, Dict, List

from dag_nodes.base import BaseDagNode, DagBlackboard, NodeExecutionResult


class PartDirectoryStructureNode(BaseDagNode):
    id = "part_directory_structure"
    step = "0c"
    group = "markdown_file_change"
    category = "markdown_file_change"
    short_name = "Dir Structure"
    accent_color = "#a855f7"
    title = "0c. Directory Structure (Files & Line Ranges)"
    description = (
        "Parses the `## Directory Structure` tree from the part's captured preamble frames "
        "to determine all files in this part and their `[Lstart-Lend]` start/end line ranges, "
        "correlating file counts against the Node 0b header attributes."
    )
    default_position = {"x": 420.0, "y": 140.0}
    default_config = {
        "correlate_with_header": True,
        "require_line_ranges": False,
    }

    def get_default_config(self) -> Dict[str, Any]:
        return dict(self.default_config)

    async def execute_core(self, blackboard: DagBlackboard) -> NodeExecutionResult:
        import db
        from services import state
        from dag_nodes.markdown_tag_parser_node import (
            parse_directory_structure_tree,
            seed_codescan_entries_from_dir_structure,
        )

        t_start = time.perf_counter()
        payload = dict(blackboard.payload or {})
        ds_node = state.dag_state.get("nodes", {}).setdefault(self.id, {})

        part_number = int(payload.get("part_number") or 1)
        total_parts = max(1, int(payload.get("total_parts") or 1))
        file_name = str(payload.get("file_name") or "")
        bundle_id = str(payload.get("bundle_id") or state.multipart_bundle_state.get("bundle_id") or "")
        project_id = str(payload.get("project_id") or state.get_current_project_id() or "")
        part_header = dict(payload.get("part_header") or {})
        header_files = int(payload.get("files_in_part") or part_header.get("files_in_part") or 0)
        reset_parts = bool(payload.get("reset_parts_list", False))
        verification_error = payload.get("verification_error")

        # Accept pre-parsed directory_structure from preamble capture OR parse from preamble_lines / DB document_lines
        dir_struct = dict(payload.get("directory_structure") or {})
        if not dir_struct.get("file_ranges"):
            preamble_lines = payload.get("preamble_lines")
            md_lines: List[str] = []
            start_offset = 1
            if isinstance(preamble_lines, dict) and preamble_lines:
                sorted_lns = sorted(int(k) for k in preamble_lines.keys() if int(k) > 0)
                if sorted_lns:
                    start_offset = sorted_lns[0]
                    max_ln = sorted_lns[-1]
                    md_lines = [
                        str((preamble_lines.get(ln) or preamble_lines.get(str(ln)) or {}).get("text") or "")
                        if isinstance(preamble_lines.get(ln) or preamble_lines.get(str(ln)), dict)
                        else str(preamble_lines.get(ln) or preamble_lines.get(str(ln)) or "")
                        for ln in range(start_offset, max_ln + 1)
                    ]
            elif isinstance(payload.get("md_lines"), list) and payload["md_lines"]:
                md_lines = [str(x or "") for x in payload["md_lines"]]
            elif project_id:
                doc_lines = db.get_document_lines(project_id)
                if doc_lines:
                    sorted_lns = sorted(doc_lines.keys())
                    start_offset = sorted_lns[0]
                    max_ln = min(sorted_lns[-1], start_offset + 1500)
                    md_lines = [str((doc_lines.get(ln) or {}).get("text") or "") for ln in range(start_offset, max_ln + 1)]

            if md_lines:
                dir_struct = parse_directory_structure_tree(md_lines, start_line_offset=start_offset)
            elif not dir_struct:
                dir_struct = parse_directory_structure_tree([])

        file_ranges: List[Dict[str, Any]] = list(dir_struct.get("file_ranges") or [])
        dir_file_count = len(file_ranges)
        ranged_count = sum(1 for f in file_ranges if f.get("has_line_range"))
        count_matched = bool(
            (header_files > 0 and dir_file_count == header_files)
            or (header_files <= 0 and dir_file_count > 0)
        )
        has_section = bool(dir_struct.get("has_directory_structure") or dir_file_count > 0)

        # Compute 4-tier verification status for the Directory Tree chip
        # (grey=undetermined, green=100% matched, orange=<100% match, red=error)
        if verification_error:
            dir_ver_status = "error"
            dir_match_pct = 0.0
        elif not has_section and dir_file_count == 0:
            dir_ver_status = "error" if header_files > 0 else "undetermined"
            dir_match_pct = 0.0
        elif count_matched and ranged_count == dir_file_count and dir_struct.get("directory_structure_complete", True):
            dir_ver_status = "undetermined"  # becomes 'matched' (green) once correlated 100% with CODESCAN_INDEX in Node 0d
            dir_match_pct = 100.0
        else:
            denom = max(header_files, dir_file_count, 1)
            dir_ver_status = "partial"
            dir_match_pct = round((min(dir_file_count, header_files or dir_file_count) / denom) * 100.0, 1)

        dir_struct_persisted = {
            **dir_struct,
            "file_ranges": file_ranges,
            "file_count": dir_file_count,
            "ranged_file_count": ranged_count,
            "header_files_in_part": header_files,
            "count_matched": count_matched,
            "verification_status": dir_ver_status,
            "match_pct": dir_match_pct,
        }

        # Seed per-file sidebar nodes immediately from Directory Structure `[Lstart-Lend]`
        # so the part chevron flips (`>` -> `v`) on DirTree OCR completion showing Start/End lines,
        # and Node 0d later populates `# | Path | Start Line | End Line | Lines | Bytes` in the SAME nodes!
        seeded_entries: List[Dict[str, Any]] = []
        if project_id:
            try:
                cur_proj = db.get_project(project_id) or {}
                existing_idx = list(cur_proj.get("codescan_index") or [])
                if file_ranges:
                    seeded_entries = seed_codescan_entries_from_dir_structure(
                        dir_struct_persisted,
                        existing_entries=existing_idx if any(e.get("index_populated") for e in existing_idx) else [],
                    )
                    if seeded_entries and not any(e.get("index_populated") for e in existing_idx):
                        db.update_project_codescan_index(project_id, seeded_entries, merge=False)
                db.update_project_directory_structure(
                    project_id,
                    dir_struct_persisted,
                    p0_verification={
                        "dir_tree_status": dir_ver_status,
                        "dir_tree_match_pct": dir_match_pct,
                        "dir_tree_completed": bool(has_section and dir_file_count > 0),
                    },
                )
            except Exception:
                pass
        elif file_ranges:
            seeded_entries = seed_codescan_entries_from_dir_structure(dir_struct_persisted)

        part_row = {
            "part_number": part_number,
            "total_parts": total_parts,
            "part_label": f"{part_number} of {total_parts}",
            "file_name": file_name,
            "project_id": project_id,
            "bundle_id": bundle_id,
            "header_files_in_part": header_files,
            "dir_file_count": dir_file_count,
            "ranged_file_count": ranged_count,
            "count_matched": count_matched,
            "has_directory_structure": has_section,
            "directory_structure_complete": bool(dir_struct.get("directory_structure_complete")),
            "start_md_line": int(dir_struct.get("start_md_line") or 0),
            "end_md_line": int(dir_struct.get("end_md_line") or 0),
            "raw_tree": str(dir_struct.get("raw_tree") or ""),
            "file_ranges": file_ranges,
            "verification_status": dir_ver_status,
            "match_pct": dir_match_pct,
            "status": "error" if verification_error else ("matched" if count_matched else ("partial" if dir_file_count > 0 else "not_found")),
        }

        existing_parts: List[Dict[str, Any]] = [] if reset_parts else [
            dict(p) for p in (ds_node.get("parts_directory_structure") or [])
            if isinstance(p, dict) and int(p.get("part_number") or 0) != part_number
        ]
        existing_parts.append(part_row)
        existing_parts.sort(key=lambda r: int(r.get("part_number") or 0))

        total_dir_files = sum(int(p.get("dir_file_count") or 0) for p in existing_parts)
        matched_parts_cnt = sum(1 for p in existing_parts if p.get("count_matched"))
        dur_ms = max(1, int((time.perf_counter() - t_start) * 1000))

        insight = (
            f"Part {part_number}/{total_parts}: ## Directory Structure parsed {dir_file_count} file(s) "
            f"({ranged_count} with [Lstart-Lend])"
            + (f" vs Header {header_files}f ({'MATCH' if count_matched else 'CHECK'})" if header_files > 0 else "")
        )

        ds_node.update({
            "status": "error" if verification_error else "completed",
            "is_active": False,
            "current_part": part_number,
            "total_parts": total_parts,
            "parts_processed_count": len(existing_parts),
            "matched_parts_count": matched_parts_cnt,
            "total_directory_files": total_dir_files,
            "latest_file_ranges": file_ranges,
            "parts_directory_structure": existing_parts,
            "telemetry_insight": insight,
            "error": str(verification_error) if verification_error else None,
            "duration_ms": dur_ms,
            "finished_at": datetime.now().strftime("%H:%M:%S"),
            "evaluator": {
                "type": "part_directory_structure",
                "passed": bool((count_matched or has_section) and not verification_error),
                "expected": f"Extract {header_files or 'all'} file(s) & [Lstart-Lend] ranges from ## Directory Structure",
                "actual": insight,
            },
        })

        # Keep multipart_bundle_state synced so live UI reflects DirTree immediately
        try:
            for pp in (state.multipart_bundle_state.get("predetermined_parts") or []):
                if int(pp.get("part_number") or 0) == part_number:
                    pp["directory_structure"] = dir_struct_persisted
                    pp["directory_structure_file_count"] = dir_file_count
                    if seeded_entries and not any(e.get("index_populated") for e in (pp.get("codescan_index") or [])):
                        pp["codescan_index"] = seeded_entries
                        pp["codescan_index_summary"] = {
                            "total": len(seeded_entries),
                            "matched": 0,
                            "mismatch": 0,
                            "pending": len(seeded_entries),
                            "has_index": True,
                        }
                    break
        except Exception:
            pass

        try:
            # Broadcast dedicated DirTree completion event so the sidebar chevron flips > -> v IMMEDIATELY!
            await state.ws_manager.broadcast({
                "type": "part_directory_structure_updated",
                "project_id": project_id,
                "bundle_id": bundle_id,
                "part_number": part_number,
                "total_parts": total_parts,
                "file_name": file_name,
                "directory_structure": dir_struct_persisted,
                "file_ranges": file_ranges,
                "codescan_index": seeded_entries,
                "codescan_index_summary": {
                    "total": len(seeded_entries),
                    "matched": 0,
                    "mismatch": 0,
                    "pending": len(seeded_entries),
                    "has_index": len(seeded_entries) > 0,
                },
                "auto_expand_chevron": bool(dir_file_count > 0),
                "projects": db.get_projects(),
            })
            await state.ws_manager.broadcast({
                "type": "dag_updated",
                "dag": state.dag_state,
                "node_id": self.id,
            })
        except Exception:
            pass

        return NodeExecutionResult(
            node_id=self.id,
            status="error" if verification_error else "success",
            message=insight,
            error=str(verification_error) if verification_error else None,
            data={
                "part_number": part_number,
                "total_parts": total_parts,
                "directory_structure": dir_struct_persisted,
                "file_ranges": file_ranges,
                "seeded_entries": seeded_entries,
                "dir_file_count": dir_file_count,
                "ranged_file_count": ranged_count,
                "header_files_in_part": header_files,
                "count_matched": count_matched,
                "verification_status": dir_ver_status,
                "match_pct": dir_match_pct,
                "part_summary": part_row,
            },
        )
