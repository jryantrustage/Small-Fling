"""
Node 0d: Map CODESCAN_INDEX Hydration, Cross-Validation & Stop Gate (All Parts).

Runs inside Phase 0 ("Bundle & Map Detect") after Node 0c (`part_directory_structure`).
Responsible for:
  1. Hydrating EVERY part's nested `code_scan_index` (`#`, `path`, `lines`, `bytes`) +
     `startLine` / `endLine` bounds extracted from `[project name]_map.md` in a single pass.
  2. Cross-validating all three consolidated `_map.md` structures per part via
     `correlate_bundle_map_part_metadata`:
       - Part header attributes (`filesInPart`, `partSize`, `partTotalLines`, `partTotalChars`)
       - Nested `directoryStructure` file paths and `[Lstart-Lend]` ranges
       - Nested `code_scan_index` entries (per-part numbering `1..N`, `path`, `lines`, `bytes`)
  3. Preserving strict data isolation: `_map.md` screenshots and lines are NEVER written into
     any split `_part#.md` project's SQLite `frames` or `document_lines` (split parts are
     headerless and start directly at `### 1.` on Line 1 for Phase II capture).
  4. Persisting verified `codescan_index`, `directory_structure`, and 4-tier `p0_verification`
     for EVERY part to SQLite and broadcasting live UI updates so the sidebar populates all
     parts before handing off to Phase I (`0d -> 1`).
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
    short_name = "Map Index"
    accent_color = "#22d3ee"
    title = "0d. Map CODESCAN_INDEX & Hydration (All Parts)"
    description = (
        "Hydrates and cross-validates every part's nested `code_scan_index` (`#`, `path`, "
        "`lines`, `bytes`, `startLine`, `endLine`) from `_map.md`, records 4-tier verification "
        "chips in SQLite without polluting split-part frames/lines, and hands off to Phase I."
    )
    default_position = {"x": 600.0, "y": 140.0}
    default_config = {
        "stop_at_codescan_map_end": True,
        "correlate_directory_structure": True,
    }

    def get_default_config(self) -> Dict[str, Any]:
        return dict(self.default_config)

    async def execute_core(self, blackboard: DagBlackboard) -> NodeExecutionResult:
        import db
        from services import state
        from services.bundle_map_parser import (
            correlate_bundle_map_part_metadata,
            parse_bundle_map_markdown,
        )

        t_start = time.perf_counter()
        payload = dict(blackboard.payload or {})
        idx_node = state.dag_state.get("nodes", {}).setdefault(self.id, {})

        bundle_id = str(payload.get("bundle_id") or state.multipart_bundle_state.get("bundle_id") or "")
        bundle_name = str(payload.get("bundle_name") or state.multipart_bundle_state.get("base_prefix") or "")
        map_file_name = str(payload.get("map_file_name") or state.multipart_bundle_state.get("map_file_name") or "")
        map_frames_captured = int(payload.get("map_frames_captured") or 0)
        map_start_line = int(payload.get("map_start_line") or payload.get("codescan_index_start_line") or 0)
        map_end_line = int(payload.get("map_end_line") or payload.get("codescan_index_end_line") or 0)
        stop_gate_triggered = bool(payload.get("stop_gate_triggered") or map_end_line > 0)
        stop_gate_reason = str(payload.get("stop_gate_reason") or "")
        reset_parts = bool(payload.get("reset_parts_list", True if payload.get("parts_codescan_indexes") else False))
        bundle_master_diff_summary: Optional[Dict[str, Any]] = (
            dict(payload["master_diff_summary"])
            if isinstance(payload.get("master_diff_summary"), dict)
            else (
                dict(state.multipart_bundle_state["master_diff_summary"])
                if isinstance(state.multipart_bundle_state.get("master_diff_summary"), dict)
                else None
            )
        )

        # Build batch of part items (supports batch `_map.md` payload, standalone `map_markdown`, or single-part payload)
        batch_items: List[Dict[str, Any]] = []
        if isinstance(payload.get("parts_codescan_indexes"), list) and payload["parts_codescan_indexes"]:
            batch_items = [dict(it) for it in payload["parts_codescan_indexes"] if isinstance(it, dict)]
        elif payload.get("map_markdown"):
            parsed_map = parse_bundle_map_markdown(payload["map_markdown"], map_file_name=map_file_name)
            map_file_name = map_file_name or str(parsed_map.get("map_file_name") or "")
            bundle_name = bundle_name or str(parsed_map.get("project_name") or "")
            map_start_line = map_start_line or int(parsed_map.get("map_start_line") or 0)
            map_end_line = map_end_line or int(parsed_map.get("map_end_line") or 0)
            stop_gate_triggered = bool(stop_gate_triggered or parsed_map.get("has_map_end"))
            parsed_parts_list = [dict(mp_pt) for mp_pt in (parsed_map.get("parts") or []) if isinstance(mp_pt, dict)]
            if parsed_parts_list and bundle_master_diff_summary is None:
                try:
                    from services import master_registry_service
                    mr_res = master_registry_service.ingest_map_scan_and_classify(
                        bundle_id=bundle_id or f"bundle_{(bundle_name or 'map').lower()}",
                        bundle_name=bundle_name,
                        map_file_name=map_file_name,
                        hydrated_parts=parsed_parts_list,
                        raw_schema=parsed_map.get("schema"),
                        map_end_line=map_end_line,
                        map_frames_captured=map_frames_captured,
                        persist_to_sqlite=True,
                        sync_state=True,
                    )
                    if isinstance(mr_res, dict) and isinstance(mr_res.get("master_diff_summary"), dict):
                        bundle_master_diff_summary = mr_res["master_diff_summary"]
                except Exception:
                    pass
            tot_p = max(1, int(parsed_map.get("total_parts") or len(parsed_parts_list) or 1))
            for mp_pt in parsed_parts_list:
                batch_items.append({
                    "part_number": int(mp_pt.get("part_number") or 1),
                    "total_parts": tot_p,
                    "file_name": str(mp_pt.get("file_name") or ""),
                    "bundle_id": bundle_id,
                    "project_id": str(mp_pt.get("project_id") or ""),
                    "part_header": mp_pt,
                    "directory_structure": dict(mp_pt.get("directory_structure") or {}),
                    "codescan_index": list(mp_pt.get("codescan_index") or []),
                    "master_diff_summary": mp_pt.get("master_diff_summary") or bundle_master_diff_summary,
                    "map_file_name": map_file_name,
                    "map_frames_captured": map_frames_captured,
                    "map_end_line": map_end_line,
                    "stop_gate_triggered": stop_gate_triggered,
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
            dict(p) for p in (idx_node.get("parts_index_summary") or []) if isinstance(p, dict)
        ]
        by_part_row: Dict[int, Dict[str, Any]] = {
            int(p.get("part_number") or 0): p for p in existing_parts if int(p.get("part_number") or 0) > 0
        }

        processed_rows: List[Dict[str, Any]] = []
        last_correlated_entries: List[Dict[str, Any]] = []
        last_correlation: Dict[str, Any] = {}
        last_p0_verification: Dict[str, Any] = {}

        ds_node_state = state.dag_state.get("nodes", {}).get("part_directory_structure")

        for item in batch_items:
            part_number = int(item.get("part_number") or 1)
            item_total_parts = max(total_parts, int(item.get("total_parts") or 1))
            file_name = str(item.get("file_name") or "")
            item_bundle_id = str(item.get("bundle_id") or bundle_id or "")
            project_id = str(item.get("project_id") or (state.get_current_project_id() if len(batch_items) == 1 else "") or "")
            part_header = dict(item.get("part_header") or {})
            dir_struct = dict(item.get("directory_structure") or {})
            raw_index: List[Dict[str, Any]] = list(item.get("codescan_index") or [])
            item_map_name = str(item.get("map_file_name") or map_file_name or "")
            item_map_frames = int(item.get("map_frames_captured") or map_frames_captured or 0)
            item_map_start = int(item.get("map_start_line") or item.get("codescan_index_start_line") or map_start_line or 0)
            item_map_end = int(item.get("map_end_line") or item.get("codescan_index_end_line") or map_end_line or 0)
            item_stop_trig = bool(item.get("stop_gate_triggered", stop_gate_triggered) or item_map_end > 0)
            item_stop_reason = str(item.get("stop_gate_reason") or stop_gate_reason or "")
            verification_error = item.get("verification_error")

            correlation = correlate_bundle_map_part_metadata(
                part_header,
                dir_struct,
                raw_index,
                map_file_name=item_map_name,
                map_frames_captured=item_map_frames,
                map_end_line=item_map_end,
                stop_gate_triggered=item_stop_trig,
                verification_error=str(verification_error) if verification_error else None,
            )
            correlated_entries = list(correlation.get("correlated_entries") or raw_index)
            p0_verification_obj = dict(correlation.get("p0_verification") or {})
            p0_verification_obj.setdefault("source", "bundle_map")
            p0_verification_obj.setdefault("map_file_name", item_map_name)
            p0_verification_obj["map_frames_captured"] = item_map_frames
            p0_verification_obj["stop_gate_triggered"] = item_stop_trig
            p0_verification_obj["map_end_line"] = item_map_end
            p0_verification_obj["codescan_index_end_line"] = item_map_end

            # Persist correlated CODESCAN_INDEX, DirTree status, and 4-tier P0 verification to SQLite
            # WITHOUT writing any `_map.md` frames or lines into the part's `frames` / `document_lines` tables!
            if project_id:
                try:
                    if correlated_entries:
                        db.update_project_codescan_index(project_id, correlated_entries, merge=False)
                    if dir_struct:
                        ds_final = {
                            **dir_struct,
                            "source": "bundle_map",
                            "map_file_name": item_map_name,
                            "verification_status": p0_verification_obj.get("dir_tree_status", "undetermined"),
                            "match_pct": float(p0_verification_obj.get("dir_tree_match_pct") or 0.0),
                        }
                        db.update_project_directory_structure(project_id, ds_final, p0_verification=p0_verification_obj)
                    else:
                        db.update_project_p0_verification(project_id, p0_verification_obj)
                except Exception:
                    pass

            # Update Node 0c's stored verification_status for this part so 0c reflects post-correlation green/orange/red
            if isinstance(ds_node_state, dict):
                try:
                    for ds_pt in (ds_node_state.get("parts_directory_structure") or []):
                        if isinstance(ds_pt, dict) and int(ds_pt.get("part_number") or 0) == part_number:
                            ds_pt["verification_status"] = p0_verification_obj.get("dir_tree_status", "undetermined")
                            ds_pt["match_pct"] = float(p0_verification_obj.get("dir_tree_match_pct") or 0.0)
                            break
                except Exception:
                    pass

            # Keep multipart_bundle_state synced for this part
            from services.part_skip_service import is_file_entry_skipped
            skipped_cnt = sum(1 for e in correlated_entries if is_file_entry_skipped(e))
            auto_skip_master_cnt = sum(1 for e in correlated_entries if bool(e.get("auto_skipped_master")))
            idx_summary = {
                "total": len(correlated_entries),
                "matched": sum(1 for e in correlated_entries if not is_file_entry_skipped(e) and e.get("verification_status") == "matched"),
                "mismatch": sum(1 for e in correlated_entries if not is_file_entry_skipped(e) and e.get("verification_status") == "mismatch"),
                "skipped": skipped_cnt,
                "auto_skipped_master": auto_skip_master_cnt,
                "pending": sum(1 for e in correlated_entries if not is_file_entry_skipped(e) and e.get("verification_status", "pending") == "pending"),
                "has_index": len(correlated_entries) > 0,
            }
            eff_master_diff = bundle_master_diff_summary or (
                dict(item["master_diff_summary"]) if isinstance(item.get("master_diff_summary"), dict) else None
            )
            try:
                for pp in (state.multipart_bundle_state.get("predetermined_parts") or []):
                    if int(pp.get("part_number") or 0) == part_number:
                        pp["codescan_index"] = correlated_entries
                        pp["codescan_index_summary"] = idx_summary
                        pp["codescan_index_complete"] = bool(len(correlated_entries) > 0)
                        pp["codescan_index_checked"] = True
                        pp["p0_verification"] = p0_verification_obj
                        pp["correlation_status"] = str(correlation.get("status") or "pending")
                        pp["correlation_summary"] = str(correlation.get("summary") or "")
                        pp["map_file_name"] = item_map_name
                        pp["map_frames_captured"] = item_map_frames
                        pp["source"] = "bundle_map"
                        if eff_master_diff is not None:
                            pp["master_diff_summary"] = item.get("master_diff_summary") or eff_master_diff
                        break
            except Exception:
                pass

            if project_id and (correlated_entries or verification_error):
                try:
                    updated_proj_row = db.get_project(project_id)
                    await state.ws_manager.broadcast({
                        "type": "codescan_index_updated",
                        "project_id": project_id,
                        "bundle_id": item_bundle_id,
                        "part_number": part_number,
                        "source": "bundle_map",
                        "map_file_name": item_map_name,
                        "codescan_index": correlated_entries,
                        "codescan_index_summary": idx_summary,
                        "master_diff_summary": eff_master_diff,
                        "p0_verification": p0_verification_obj,
                        "directory_structure": (updated_proj_row or {}).get("directory_structure") or dir_struct,
                        "frame_count": int((updated_proj_row or {}).get("frame_count") or 0),
                        "map_frames_captured": item_map_frames,
                        "saved_frames": [],
                    })
                except Exception:
                    pass

            if not item_stop_reason:
                if item_stop_trig and item_map_end > 0:
                    item_stop_reason = f"Stopped at <!-- CODESCAN_MAP_END --> (Line {item_map_end}) in {item_map_name or '_map.md'}"
                elif item_stop_trig:
                    item_stop_reason = f"Stopped at <!-- CODESCAN_MAP_END --> in {item_map_name or '_map.md'}"
                else:
                    item_stop_reason = f"Hydrated from {item_map_name or '_map.md'}"

            files_in_part_val = int(part_header.get("files_in_part") or item.get("files_in_part") or 0)
            part_row = {
                "part_number": part_number,
                "total_parts": item_total_parts,
                "part_label": f"{part_number} of {item_total_parts}",
                "file_name": file_name,
                "project_id": project_id,
                "bundle_id": item_bundle_id,
                "source": "bundle_map",
                "map_file_name": item_map_name,
                "map_frames_captured": item_map_frames,
                "codescan_index_start_line": item_map_start,
                "codescan_index_end_line": item_map_end,
                "map_end_line": item_map_end,
                "stop_gate_triggered": item_stop_trig,
                "stop_gate_reason": item_stop_reason,
                "header_files_in_part": int(correlation.get("header_files_in_part") or files_in_part_val),
                "dir_structure_files_count": int(correlation.get("dir_structure_files_count") or 0),
                "codescan_index_count": len(correlated_entries),
                "codescan_index_complete": bool(len(correlated_entries) > 0 and (files_in_part_val <= 0 or len(correlated_entries) >= files_in_part_val)),
                "correlation_status": str(correlation.get("status") or "pending"),
                "overall_p0_status": str(p0_verification_obj.get("overall_status") or "undetermined"),
                "header_status": str(p0_verification_obj.get("header_status") or "undetermined"),
                "header_match_pct": float(p0_verification_obj.get("header_match_pct") or 0.0),
                "dir_tree_status": str(p0_verification_obj.get("dir_tree_status") or "undetermined"),
                "dir_tree_match_pct": float(p0_verification_obj.get("dir_tree_match_pct") or 0.0),
                "codescan_index_status": str(p0_verification_obj.get("codescan_index_status") or "undetermined"),
                "codescan_index_match_pct": float(p0_verification_obj.get("codescan_index_match_pct") or 0.0),
                "p0_file_counts": dict(p0_verification_obj.get("p0_file_counts") or {}),
                "p0_verification": p0_verification_obj,
                "correlation_summary": str(correlation.get("summary") or ""),
                "discrepancies": list(correlation.get("discrepancies") or []),
                "entries": correlated_entries,
            }
            by_part_row[part_number] = part_row
            processed_rows.append(part_row)
            last_correlated_entries = correlated_entries
            last_correlation = correlation
            last_p0_verification = p0_verification_obj

        sorted_parts = [by_part_row[k] for k in sorted(by_part_row.keys())]
        total_indexed_files = sum(int(p.get("codescan_index_count") or 0) for p in sorted_parts)
        indexed_parts_cnt = sum(1 for p in sorted_parts if int(p.get("codescan_index_count") or 0) > 0)
        matched_parts_cnt = sum(1 for p in sorted_parts if p.get("overall_p0_status") == "matched")
        dur_ms = max(1, int((time.perf_counter() - t_start) * 1000))

        eff_stop_reason = stop_gate_reason or (
            f"Stopped at <!-- CODESCAN_MAP_END --> (Line {map_end_line}) in {map_file_name or '_map.md'}"
            if (stop_gate_triggered and map_end_line > 0)
            else f"Hydrated all {len(sorted_parts)} part(s) from {map_file_name or '_map.md'}"
        )
        map_tag = f" ({map_file_name})" if map_file_name else " (_map.md)"
        insight = (
            f"Map Index{map_tag}: hydrated {indexed_parts_cnt}/{total_parts} part(s), "
            f"{total_indexed_files:,} indexed file(s), {matched_parts_cnt}/{len(sorted_parts)} 100% matched"
            f"{f', {map_frames_captured} map frame(s)' if map_frames_captured else ''}"
            f", stop gate={'ON' if stop_gate_triggered else 'OFF'} -> ready for Phase I"
        )

        idx_node.update({
            "status": "completed",
            "is_active": False,
            "source": "bundle_map",
            "map_file_name": map_file_name,
            "map_frames_captured": map_frames_captured,
            "current_part": sorted_parts[-1]["part_number"] if sorted_parts else 0,
            "total_parts": total_parts,
            "indexed_parts_count": indexed_parts_cnt,
            "total_indexed_files": total_indexed_files,
            "stop_gate_active": stop_gate_triggered,
            "last_stop_gate_reason": eff_stop_reason,
            "last_index_end_line": map_end_line,
            "has_next_part": False,
            "next_part_number": None,
            "parts_index_summary": sorted_parts,
            "master_diff_summary": bundle_master_diff_summary,
            "telemetry_insight": insight,
            "error": None,
            "duration_ms": dur_ms,
            "finished_at": datetime.now().strftime("%H:%M:%S"),
            "evaluator": {
                "type": "part_codescan_index",
                "passed": bool(total_indexed_files > 0),
                "expected": f"Hydrate & correlate nested code_scan_index for all {total_parts} part(s) from _map.md",
                "actual": insight,
            },
        })

        try:
            active_proj = db.get_active_project()
            if active_proj:
                await state.ws_manager.broadcast({
                    "type": "project_updated",
                    "project": active_proj,
                    "projects": db.get_projects(),
                })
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
            status="success",
            message=insight,
            data={
                "source": "bundle_map",
                "map_file_name": map_file_name,
                "map_frames_captured": map_frames_captured,
                "part_number": last_row.get("part_number", 1),
                "total_parts": total_parts,
                "indexed_parts_count": indexed_parts_cnt,
                "total_indexed_files": total_indexed_files,
                "parts_index_summary": sorted_parts,
                "master_diff_summary": bundle_master_diff_summary,
                "project_id": last_row.get("project_id", ""),
                "codescan_index": last_correlated_entries,
                "codescan_index_count": len(last_correlated_entries),
                "codescan_index_complete": bool(last_row.get("codescan_index_complete")),
                "codescan_index_start_line": map_start_line,
                "codescan_index_end_line": map_end_line,
                "map_end_line": map_end_line,
                "correlation": last_correlation,
                "p0_verification": last_p0_verification,
                "saved_frames": [],
                "saved_frame_count": 0,
                "saved_line_count": 0,
                "preamble_sections_captured": ["bundle_map"],
                "stop_gate_triggered": stop_gate_triggered,
                "stop_gate_reason": eff_stop_reason,
                "has_next_part": False,
                "next_part_number": None,
                "part_summary": last_row,
            },
        )
