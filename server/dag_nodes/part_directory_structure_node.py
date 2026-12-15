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
        from dag_nodes.markdown_tag_parser_node import parse_directory_structure_tree

        t_start = time.perf_counter()
        payload = dict(blackboard.payload or {})
        ds_node = state.dag_state.get("nodes", {}).setdefault(self.id, {})

        part_number = int(payload.get("part_number") or 1)
        total_parts = max(1, int(payload.get("total_parts") or 1))
        file_name = str(payload.get("file_name") or "")
        project_id = str(payload.get("project_id") or state.get_current_project_id() or "")
        part_header = dict(payload.get("part_header") or {})
        header_files = int(payload.get("files_in_part") or part_header.get("files_in_part") or 0)
        reset_parts = bool(payload.get("reset_parts_list", False))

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
                    max_ln = min(sorted_lns[-1], start_offset + 250)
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

        part_row = {
            "part_number": part_number,
            "total_parts": total_parts,
            "part_label": f"{part_number} of {total_parts}",
            "file_name": file_name,
            "header_files_in_part": header_files,
            "dir_file_count": dir_file_count,
            "ranged_file_count": ranged_count,
            "count_matched": count_matched,
            "has_directory_structure": has_section,
            "directory_structure_complete": bool(dir_struct.get("directory_structure_complete")),
            "start_md_line": int(dir_struct.get("start_md_line") or 0),
            "end_md_line": int(dir_struct.get("end_md_line") or 0),
            "file_ranges": file_ranges,
            "status": "matched" if count_matched else ("partial" if dir_file_count > 0 else "not_found"),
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
            "status": "completed",
            "is_active": False,
            "current_part": part_number,
            "total_parts": total_parts,
            "parts_processed_count": len(existing_parts),
            "matched_parts_count": matched_parts_cnt,
            "total_directory_files": total_dir_files,
            "latest_file_ranges": file_ranges,
            "parts_directory_structure": existing_parts,
            "telemetry_insight": insight,
            "error": None,
            "duration_ms": dur_ms,
            "finished_at": datetime.now().strftime("%H:%M:%S"),
            "evaluator": {
                "type": "part_directory_structure",
                "passed": bool(count_matched or has_section),
                "expected": f"Extract {header_files or 'all'} file(s) & [Lstart-Lend] ranges from ## Directory Structure",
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
                "directory_structure": dir_struct,
                "file_ranges": file_ranges,
                "dir_file_count": dir_file_count,
                "ranged_file_count": ranged_count,
                "header_files_in_part": header_files,
                "count_matched": count_matched,
                "part_summary": part_row,
            },
        )
