"""
Node 0c: Map Directory Structure Hydration (All Parts & File Line Ranges).

Runs inside Phase 0 ("Bundle & Map Detect") immediately after Node 0b (`part_metadata_scan`)
captures and parses the consolidated `[project name]_map.md` schema.
Hydrates EVERY part's nested `directoryStructure` (folders, file paths, and exact `[Lstart-Lend]`
line ranges inside each headerless `_part#.md` file) into SQLite in a single pass, seeds
per-file sidebar entries, and broadcasts `part_directory_structure_updated` so part chevrons
expand immediately without opening individual split part files.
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
    short_name = "Map Dir Tree"
    accent_color = "#a855f7"
    title = "0c. Map Directory Structure (All Parts & Ranges)"
    description = (
        "Hydrates every part's nested `directoryStructure` (folder paths and `[Lstart-Lend]` "
        "file line ranges) from the consolidated `_map.md` schema into SQLite and correlates "
        "file counts against each part's `filesInPart` metadata."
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
        from services.bundle_map_parser import parse_bundle_map_markdown
        from dag_nodes.markdown_tag_parser_node import (
            parse_directory_structure_tree,
            seed_codescan_entries_from_dir_structure,
        )

        t_start = time.perf_counter()
        payload = dict(blackboard.payload or {})
        ds_node = state.dag_state.get("nodes", {}).setdefault(self.id, {})

        bundle_id = str(payload.get("bundle_id") or state.multipart_bundle_state.get("bundle_id") or "")
        map_file_name = str(payload.get("map_file_name") or state.multipart_bundle_state.get("map_file_name") or "")
        reset_parts = bool(payload.get("reset_parts_list", True if payload.get("parts_directory_structures") else False))

        # Build batch of part items to hydrate (supports batch `_map.md` payload, standalone `map_markdown`, or single-part payload)
        batch_items: List[Dict[str, Any]] = []
        if isinstance(payload.get("parts_directory_structures"), list) and payload["parts_directory_structures"]:
            batch_items = [dict(it) for it in payload["parts_directory_structures"] if isinstance(it, dict)]
        elif payload.get("map_markdown"):
            parsed_map = parse_bundle_map_markdown(payload["map_markdown"], map_file_name=map_file_name)
            map_file_name = map_file_name or str(parsed_map.get("map_file_name") or "")
            tot_p = max(1, int(parsed_map.get("total_parts") or len(parsed_map.get("parts") or []) or 1))
            for mp_pt in (parsed_map.get("parts") or []):
                batch_items.append({
                    "part_number": int(mp_pt.get("part_number") or 1),
                    "total_parts": tot_p,
                    "file_name": str(mp_pt.get("file_name") or ""),
                    "bundle_id": bundle_id,
                    "project_id": str(mp_pt.get("project_id") or ""),
                    "part_header": mp_pt,
                    "files_in_part": int(mp_pt.get("files_in_part") or 0),
                    "directory_structure": dict(mp_pt.get("directory_structure") or {}),
                    "map_file_name": map_file_name,
                })
            reset_parts = True
        else:
            batch_items = [payload]

        total_parts = max(
            1,
            int(payload.get("total_parts") or 0),
            max((int(it.get("total_parts") or it.get("part_number") or 0) for it in batch_items), default=1),
            len(batch_items),
        )

        existing_parts: List[Dict[str, Any]] = [] if reset_parts else [
            dict(p) for p in (ds_node.get("parts_directory_structure") or []) if isinstance(p, dict)
        ]
        by_part_row: Dict[int, Dict[str, Any]] = {
            int(p.get("part_number") or 0): p for p in existing_parts if int(p.get("part_number") or 0) > 0
        }

        processed_rows: List[Dict[str, Any]] = []
        last_dir_struct_persisted: Dict[str, Any] = {}
        last_file_ranges: List[Dict[str, Any]] = []
        last_seeded_entries: List[Dict[str, Any]] = []
        any_error: Any = None

        all_db_projects = db.get_projects()

        for item in batch_items:
            part_number = int(item.get("part_number") or 1)
            item_total_parts = max(total_parts, int(item.get("total_parts") or 1))
            file_name = str(item.get("file_name") or "")
            item_bundle_id = str(item.get("bundle_id") or bundle_id or "")
            project_id = str(item.get("project_id") or (state.get_current_project_id() if len(batch_items) == 1 else "") or "")
            part_header = dict(item.get("part_header") or {})
            header_files = int(item.get("files_in_part") or part_header.get("files_in_part") or 0)
            verification_error = item.get("verification_error")
            item_map_name = str(item.get("map_file_name") or map_file_name or "")

            dir_struct = dict(item.get("directory_structure") or {})
            if not dir_struct.get("file_ranges") and isinstance(item.get("md_lines"), list) and item["md_lines"]:
                dir_struct = parse_directory_structure_tree([str(x or "") for x in item["md_lines"]], start_line_offset=1)
            elif not dir_struct:
                dir_struct = {
                    "has_directory_structure": False,
                    "directory_structure_complete": False,
                    "directories": [],
                    "files": [],
                    "file_ranges": [],
                    "raw_tree": "",
                    "source": "bundle_map",
                }

            file_ranges: List[Dict[str, Any]] = list(dir_struct.get("file_ranges") or [])
            dir_file_count = len(file_ranges)
            ranged_count = sum(1 for f in file_ranges if f.get("has_line_range") or (int(f.get("start_line") or 0) > 0 and int(f.get("end_line") or 0) > 0))
            count_matched = bool(
                (header_files > 0 and dir_file_count == header_files)
                or (header_files <= 0 and dir_file_count > 0)
            )
            has_section = bool(dir_struct.get("has_directory_structure") or dir_file_count > 0)

            if verification_error:
                dir_ver_status = "error"
                dir_match_pct = 0.0
                any_error = any_error or verification_error
            elif not has_section and dir_file_count == 0:
                dir_ver_status = "error" if header_files > 0 else "undetermined"
                dir_match_pct = 0.0
            elif count_matched and ranged_count == dir_file_count and dir_struct.get("directory_structure_complete", True):
                dir_ver_status = "undetermined"  # promoted to 'matched' (green) upon 100% correlation in Node 0d
                dir_match_pct = 100.0
            else:
                denom = max(header_files, dir_file_count, 1)
                dir_ver_status = "partial"
                dir_match_pct = round((min(dir_file_count, header_files or dir_file_count) / denom) * 100.0, 1)

            dir_struct_persisted = {
                **dir_struct,
                "source": str(dir_struct.get("source") or "bundle_map"),
                "map_file_name": item_map_name,
                "file_ranges": file_ranges,
                "file_count": dir_file_count,
                "ranged_file_count": ranged_count,
                "header_files_in_part": header_files,
                "count_matched": count_matched,
                "verification_status": dir_ver_status,
                "match_pct": dir_match_pct,
            }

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
                            "source": "bundle_map",
                            "map_file_name": item_map_name,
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
                "total_parts": item_total_parts,
                "part_label": f"{part_number} of {item_total_parts}",
                "file_name": file_name,
                "project_id": project_id,
                "bundle_id": item_bundle_id,
                "source": "bundle_map",
                "map_file_name": item_map_name,
                "header_files_in_part": header_files,
                "dir_file_count": dir_file_count,
                "ranged_file_count": ranged_count,
                "count_matched": count_matched,
                "has_directory_structure": has_section,
                "directory_structure_complete": bool(dir_struct.get("directory_structure_complete", True)),
                "start_md_line": int(dir_struct.get("start_md_line") or 0),
                "end_md_line": int(dir_struct.get("end_md_line") or 0),
                "raw_tree": str(dir_struct.get("raw_tree") or ""),
                "file_ranges": file_ranges,
                "verification_status": dir_ver_status,
                "match_pct": dir_match_pct,
                "status": "error" if verification_error else ("matched" if count_matched else ("partial" if dir_file_count > 0 else "not_found")),
            }

            by_part_row[part_number] = part_row
            processed_rows.append(part_row)
            last_dir_struct_persisted = dir_struct_persisted
            last_file_ranges = file_ranges
            last_seeded_entries = seeded_entries

            # Sync multipart_bundle_state for this part
            try:
                for pp in (state.multipart_bundle_state.get("predetermined_parts") or []):
                    if int(pp.get("part_number") or 0) == part_number:
                        pp["directory_structure"] = dir_struct_persisted
                        pp["directory_structure_file_count"] = dir_file_count
                        pp["directory_structure_file_ranges"] = file_ranges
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
                all_db_projects = db.get_projects()
                await state.ws_manager.broadcast({
                    "type": "part_directory_structure_updated",
                    "project_id": project_id,
                    "bundle_id": item_bundle_id,
                    "part_number": part_number,
                    "total_parts": item_total_parts,
                    "file_name": file_name,
                    "source": "bundle_map",
                    "map_file_name": item_map_name,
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
                    "projects": all_db_projects,
                })
            except Exception:
                pass

        sorted_parts = [by_part_row[k] for k in sorted(by_part_row.keys())]
        total_dir_files = sum(int(p.get("dir_file_count") or 0) for p in sorted_parts)
        matched_parts_cnt = sum(1 for p in sorted_parts if p.get("count_matched"))
        dur_ms = max(1, int((time.perf_counter() - t_start) * 1000))

        map_tag = f" from {map_file_name}" if map_file_name else " from _map.md"
        if len(processed_rows) > 1:
            insight = (
                f"Map Dir Tree{map_tag}: hydrated {len(processed_rows)}/{total_parts} part(s) "
                f"({total_dir_files:,} file ranges, {matched_parts_cnt}/{len(sorted_parts)} count-matched)"
            )
        elif processed_rows:
            pr0 = processed_rows[0]
            insight = (
                f"Part {pr0['part_number']}/{pr0['total_parts']}: Directory Structure{map_tag} hydrated "
                f"{pr0['dir_file_count']} file(s) ({pr0['ranged_file_count']} with [Lstart-Lend])"
                + (f" vs Header {pr0['header_files_in_part']}f ({'MATCH' if pr0['count_matched'] else 'CHECK'})" if pr0['header_files_in_part'] > 0 else "")
            )
        else:
            insight = f"Map Dir Tree{map_tag}: no parts provided"

        all_passed = bool(processed_rows and not any_error and (matched_parts_cnt > 0 or total_dir_files > 0))
        ds_node.update({
            "status": "error" if any_error else "completed",
            "is_active": False,
            "source": "bundle_map",
            "map_file_name": map_file_name,
            "current_part": processed_rows[-1]["part_number"] if processed_rows else 0,
            "total_parts": total_parts,
            "parts_processed_count": len(sorted_parts),
            "matched_parts_count": matched_parts_cnt,
            "total_directory_files": total_dir_files,
            "latest_file_ranges": last_file_ranges,
            "parts_directory_structure": sorted_parts,
            "telemetry_insight": insight,
            "error": str(any_error) if any_error else None,
            "duration_ms": dur_ms,
            "finished_at": datetime.now().strftime("%H:%M:%S"),
            "evaluator": {
                "type": "part_directory_structure",
                "passed": all_passed,
                "expected": f"Hydrate nested directoryStructure & [Lstart-Lend] ranges for all {total_parts} part(s) from _map.md",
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

        last_row = processed_rows[-1] if processed_rows else {}
        return NodeExecutionResult(
            node_id=self.id,
            status="error" if any_error else "success",
            message=insight,
            error=str(any_error) if any_error else None,
            data={
                "source": "bundle_map",
                "map_file_name": map_file_name,
                "part_number": last_row.get("part_number", 1),
                "total_parts": total_parts,
                "parts_processed_count": len(sorted_parts),
                "matched_parts_count": matched_parts_cnt,
                "total_directory_files": total_dir_files,
                "parts_directory_structure": sorted_parts,
                "directory_structure": last_dir_struct_persisted,
                "file_ranges": last_file_ranges,
                "seeded_entries": last_seeded_entries,
                "dir_file_count": int(last_row.get("dir_file_count") or 0),
                "ranged_file_count": int(last_row.get("ranged_file_count") or 0),
                "header_files_in_part": int(last_row.get("header_files_in_part") or 0),
                "count_matched": bool(last_row.get("count_matched")),
                "verification_status": str(last_row.get("verification_status") or "undetermined"),
                "match_pct": float(last_row.get("match_pct") or 0.0),
                "part_summary": last_row,
            },
        )
