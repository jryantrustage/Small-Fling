"""
Node 0b: Bundle Map Capture & Hydration (`[project name]_map.md`).

Single-pass Phase 0 ("Bundle & Map Detect") metadata extractor for the consolidated
Analyzer `_map.md` architecture:
  1. Opens ONLY the consolidated `[project name]_map.md` file (or one `<base>_<stack>_map.md`
     per multi-part tech-stack subfolder) — NEVER opening individual `_part#.md` files during
     initialization!
  2. Scrolls and OCRs `_map.md` from Line 1 to `<!-- CODESCAN_MAP_END -->` (Hard Stop Gate),
     parsing the structured JSON schema with OCR-resilient repair (`parse_bundle_map_markdown`).
  3. Persists a consolidated JSON snapshot to `storage/bundle_maps/<bundle_id>_map.json` while
     strictly isolating `_map.md` screenshots/lines from every split part's SQLite `frames`
     and `document_lines`.
  4. Hydrates ALL part SQLite projects (`Part 1 .. Part N`) with their part headers and exact
     headerless `expected_markdown_lines`, then chains ONCE into:
       - Node 0c (`part_directory_structure`) -> hydrates every part's nested `directoryStructure`
       - Node 0d (`part_codescan_index`) -> hydrates & validates every part's nested `code_scan_index`
  5. Opens the target uncompleted split part (e.g. `_part1.md`) in Teams editor ready for Phase I.
"""

import asyncio
import json
import re
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from dag_nodes.base import BaseDagNode, DagBlackboard, NodeExecutionResult


class PartMetadataScanNode(BaseDagNode):
    id = "part_metadata_scan"
    step = "0b"
    group = "markdown_file_change"
    category = "markdown_file_change"
    short_name = "Map Capture"
    accent_color = "#c084fc"
    title = "0b. Bundle Map Capture & Hydration (_map.md)"
    description = (
        "Opens and captures ONLY the consolidated `[project name]_map.md` file up to "
        "`<!-- CODESCAN_MAP_END -->`, parses all part headers, nested `directoryStructure`, "
        "and nested `code_scan_index` in a single pass, hydrates every part SQLite project, "
        "and chains once into Node 0c (Map Dir Tree) and Node 0d (Map Index)."
    )
    default_position = {"x": 240.0, "y": 140.0}
    default_config = {
        "only_when_multipart": True,
        "max_retries_per_map": 2,
        "base_wait_s": 1.5,
        "max_map_pages": 2000,
        "reopen_target_part": False,
        "force_rescan_verified": False,
        "reuse_parsed_map_json": True,
    }

    def get_default_config(self) -> Dict[str, Any]:
        return dict(self.default_config)

    async def execute_core(self, blackboard: DagBlackboard) -> NodeExecutionResult:
        import db
        from alignment_engine import derive_bundle_map_filename, normalize_folder_match_key
        from services import state
        from services.bundle_map_parser import (
            build_recreated_map_json,
            get_bundle_maps_dir,
            is_bundle_map_snapshot_successfully_parsed,
            load_parsed_bundle_map_snapshot,
            merge_parsed_bundle_maps,
            normalize_map_part_entry,
            parse_bundle_map_markdown,
            render_stitched_map_markdown,
        )
        from services.ui_automator_service import (
            inspect_bundle_map_with_retry,
            open_bundle_map_file_in_teams,
            open_specific_bundle_part_in_teams,
            scan_existing_map_frames_from_disk,
        )

        t_start = time.perf_counter()
        run_started_at_mono = time.monotonic()
        payload = dict(blackboard.payload or {})
        cfg = {**self.get_default_config(), **(blackboard.config or {})}

        from services.session_manager import session_manager as _sess_mgr
        _sess_ctx = _sess_mgr.get_current_session()
        _run_cancel_gen = _sess_ctx.get_cancel_generation("bundle_map_acquisition")

        def _derive_bundle_from_map_fn(mfn: str) -> str:
            cleaned = re.sub(r"\.(?:md|markdown|txt)$", "", str(mfn or "").strip(), flags=re.IGNORECASE)
            cleaned = re.sub(r"[_\-\s]+map$", "", cleaned, flags=re.IGNORECASE).strip(" _-.")
            return cleaned

        def _map_matches_bundle_identity(mfn: str, b_id: str, b_name: str) -> bool:
            """Prevents a map file from bundle A (e.g. CommonUi_develop_map.md) from overwriting bundle B (e.g. DIXUI_impact)."""
            if not mfn:
                return True
            m_stem = _derive_bundle_from_map_fn(mfn)
            if not m_stem:
                return True
            for ref in (b_name, b_id):
                r_str = str(ref or "").strip()
                if not r_str or r_str.lower() in ("bundle", "bundle_bundle"):
                    continue
                if state._identifiers_match_same_bundle(m_stem, r_str):
                    return True
            return False

        def _check_not_cancelled_or_deleted(extra_ref: str = "") -> None:
            if _sess_ctx.was_cancelled_since(_run_cancel_gen, "bundle_map_acquisition"):
                raise asyncio.CancelledError("G1 Bundle & Map Acquisition cancelled by user")
            for ref in (bundle_id, bundle_name, extra_ref):
                if ref and state.was_bundle_deleted_since(ref, run_started_at_mono):
                    raise asyncio.CancelledError(f"Bundle '{ref}' was deleted while G1 Map Scan was running")

        only_when_multipart = bool(payload.get("only_when_multipart", cfg.get("only_when_multipart", False)))
        force_run = bool(payload.get("force_run", False))
        max_retries = max(
            1,
            min(3, int(payload.get("max_retries_per_map", payload.get("max_retries_per_part", cfg.get("max_retries_per_map", 2))) or 2)),
        )
        base_wait_s = float(payload.get("base_wait_s", cfg.get("base_wait_s", 1.5)) or 1.5)
        max_map_pages = max(1, int(payload.get("max_map_pages", cfg.get("max_map_pages", 2000)) or 2000))
        force_rescan_map = bool(
            payload.get(
                "force_rescan_verified",
                payload.get("force_recapture_map", cfg.get("force_rescan_verified", False)),
            )
        )
        reuse_parsed_map = bool(payload.get("reuse_parsed_map_json", cfg.get("reuse_parsed_map_json", True)))
        reuse_disk_map = bool(payload.get("reuse_captured_map_frames", cfg.get("reuse_captured_map_frames", True)))
        # P0 opens ONLY `_map.md` (never opens split `_part#.md` files unless explicitly requested via payload)
        reopen_target = bool(payload.get("reopen_target_part", cfg.get("reopen_target_part", False)))

        mp_state = dict(getattr(state, "multipart_bundle_state", {}) or {})
        existing_pred: List[Dict[str, Any]] = [
            dict(p)
            for p in (payload.get("predetermined_parts") or mp_state.get("predetermined_parts") or [])
            if isinstance(p, dict) and int(p.get("part_number") or 0) > 0 and not p.get("is_map_file")
        ]
        existing_pred.sort(key=lambda p: int(p.get("part_number") or 0))

        first_explicit_map_fn = str(
            payload.get("map_file_name")
            or ((payload.get("map_file") or {}).get("file_name") if isinstance(payload.get("map_file"), dict) else "")
            or (
                (payload.get("map_files")[0].get("file_name") if isinstance(payload.get("map_files")[0], dict) else str(payload.get("map_files")[0]))
                if isinstance(payload.get("map_files"), list) and payload.get("map_files")
                else ""
            )
            or mp_state.get("map_file_name")
            or ((mp_state.get("map_file") or {}).get("file_name") if isinstance(mp_state.get("map_file"), dict) else "")
            or (
                (mp_state.get("map_files")[0].get("file_name") if isinstance(mp_state.get("map_files")[0], dict) else str(mp_state.get("map_files")[0]))
                if isinstance(mp_state.get("map_files"), list) and mp_state.get("map_files")
                else ""
            )
            or ""
        )
        strict_new_project = bool(payload.get("strict_new_project", False))
        protected_pids = {str(pid) for pid in (payload.get("protected_project_ids") or []) if pid}
        bundle_name = str(
            payload.get("bundle_name")
            or mp_state.get("base_prefix")
            or mp_state.get("folder_name")
            or _derive_bundle_from_map_fn(first_explicit_map_fn)
            or ("" if strict_new_project else (db.get_active_project() or {}).get("bundle_name") or "")
            or "Bundle"
        )
        bundle_slug = re.sub(r"[^a-z0-9]+", "_", bundle_name.lower()).strip("_") or "bundle"
        bundle_id = str(payload.get("bundle_id") or mp_state.get("bundle_id") or f"bundle_{bundle_slug}")
        # If payload/mp_state map file belongs to a DIFFERENT bundle than a stale fallback bundle_id, pin bundle_id to the map file's own bundle!
        if first_explicit_map_fn and not _map_matches_bundle_identity(first_explicit_map_fn, bundle_id, bundle_name):
            derived_bn = _derive_bundle_from_map_fn(first_explicit_map_fn)
            if derived_bn:
                bundle_name = derived_bn
                bundle_slug = re.sub(r"[^a-z0-9]+", "_", bundle_name.lower()).strip("_") or "bundle"
                bundle_id = f"bundle_{bundle_slug}"
        current_part = int(payload.get("current_part") or mp_state.get("current_part") or 1)

        pms_node = state.dag_state.get("nodes", {}).setdefault(self.id, {})
        pos_node_state = state.dag_state.get("nodes", {}).setdefault("map_position_verify", {})
        ds_node_state = state.dag_state.get("nodes", {}).setdefault("part_directory_structure", {})
        idx_node_state = state.dag_state.get("nodes", {}).setdefault("part_codescan_index", {})
        mfc_grp = state.dag_state.get("groups", {}).get("markdown_file_change")

        has_direct_map_input = any(
            payload.get(k) is not None
            for k in ("map_schema", "map_markdown", "map_markdowns", "map_file_path", "map_file_paths")
        )
        discovered_maps: List[Dict[str, Any]] = []
        raw_map_list = payload.get("map_files") or mp_state.get("map_files") or []
        if isinstance(raw_map_list, list):
            for mf in raw_map_list:
                if isinstance(mf, dict) and mf.get("file_name"):
                    discovered_maps.append(dict(mf))
                elif isinstance(mf, str) and mf.strip():
                    discovered_maps.append({"file_name": mf.strip(), "tech_stack_folder": ""})
        if not discovered_maps:
            single_mf = payload.get("map_file") or mp_state.get("map_file")
            if isinstance(single_mf, dict) and single_mf.get("file_name"):
                discovered_maps.append(dict(single_mf))
            elif isinstance(payload.get("map_file_name") or mp_state.get("map_file_name"), str):
                mfn_s = str(payload.get("map_file_name") or mp_state.get("map_file_name") or "").strip()
                if mfn_s:
                    discovered_maps.append({"file_name": mfn_s, "tech_stack_folder": ""})

        if payload.get("total_parts") is not None:
            initial_total_parts = max(int(payload.get("total_parts") or 1), len(existing_pred), 1)
        else:
            initial_total_parts = max(
                int(mp_state.get("total_parts") or 0),
                len(existing_pred),
                1,
            )

        # Optional skip guard only when explicitly configured as multi-part-only with no map file
        if (
            initial_total_parts <= 1
            and only_when_multipart
            and not force_run
            and not has_direct_map_input
            and not discovered_maps
        ):
            dur_ms = max(1, int((time.perf_counter() - t_start) * 1000))
            msg = "Single-part markdown (1/1) with no _map.md — map capture skipped."
            pms_node.update({
                "status": "completed",
                "is_active": False,
                "triggered": False,
                "skipped": True,
                "source": "bundle_map",
                "total_parts": initial_total_parts,
                "verified_parts_count": 1 if (existing_pred and existing_pred[0].get("header_verified")) else 0,
                "failed_parts_count": 0,
                "total_retries": 0,
                "parts_metadata": existing_pred,
                "telemetry_insight": msg,
                "error": None,
                "duration_ms": dur_ms,
                "finished_at": datetime.now().strftime("%H:%M:%S"),
            })
            return NodeExecutionResult(
                node_id=self.id,
                status="success",
                message=msg,
                data={
                    "triggered": False,
                    "skipped": True,
                    "total_parts": initial_total_parts,
                    "parts_metadata": existing_pred,
                },
            )

        serial = blackboard.active_serial or str(payload.get("serial") or "")
        disp_id = blackboard.display_id if blackboard.display_id is not None else payload.get("display_id")
        is_mock = bool(not serial or "mock" in str(serial).lower())

        prev_bd_running = getattr(state, "bundle_detect_running", False)
        state.bundle_detect_running = True

        actions_log: List[str] = []
        total_retries = 0
        total_map_frames_captured = 0
        map_start_line = 0
        map_end_line = 0
        map_eof_total_lines = 0
        offline_overlay_detected = False
        eof_probe_method = ""
        duplicates_skipped = 0
        capture_gap_count = 0
        capture_missing_lines = 0
        capture_gap_ranges: List[List[int]] = []
        reposition_count = 0
        surgical_fills_count = 0
        pre_ocr_gate_passed = True
        ocr_blocked_by_gaps = False
        stop_gate_triggered = False
        stop_gate_reason = ""
        parsed_maps: List[Dict[str, Any]] = []
        all_map_frames: List[Dict[str, Any]] = []
        live_captured_frames_ref: List[Dict[str, Any]] = []
        live_captured_map_fn: str = ""
        live_captured_eof_lines: int = 0
        snapshot_persisted_this_run: bool = False
        all_ocr_map_lines: List[Dict[str, Any]] = []
        stitched_markdown_chunks: List[str] = []
        ocr_lines_source = "none"
        resolved_parse_mode = ""
        last_open_failure_msg = ""
        reused_parsed_map_json = False
        reused_captured_at = ""
        reused_audit_report: Optional[Dict[str, Any]] = None

        # Reset 0c/0d visual states before single-pass hydration
        ds_node_state.update({
            "status": "idle",
            "is_active": False,
            "source": "bundle_map",
            "current_part": 0,
            "total_parts": initial_total_parts,
            "parts_processed_count": 0,
            "matched_parts_count": 0,
            "total_directory_files": 0,
            "latest_file_ranges": [],
            "parts_directory_structure": [],
            "error": None,
        })
        idx_node_state.update({
            "status": "idle",
            "is_active": False,
            "source": "bundle_map",
            "current_part": 0,
            "total_parts": initial_total_parts,
            "indexed_parts_count": 0,
            "map_frames_captured": 0,
            "total_indexed_files": 0,
            "stop_gate_active": False,
            "last_stop_gate_reason": "",
            "last_index_end_line": 0,
            "has_next_part": False,
            "next_part_number": None,
            "parts_index_summary": [],
            "error": None,
        })
        pms_node.update({
            "status": "active",
            "is_active": True,
            "triggered": True,
            "skipped": False,
            "source": "bundle_map",
            "total_parts": initial_total_parts,
            "current_scanning_part": 0,
            "verified_parts_count": 0,
            "failed_parts_count": 0,
            "total_retries": 0,
            "map_frames_captured": 0,
            "error": None,
        })
        state.dag_state["current_active_node"] = self.id

        try:
            # ── SOURCE 1: Pre-parsed map_schema dict ─────────────────────────
            if isinstance(payload.get("map_schema"), dict):
                from services.bundle_map_parser import _coerce_single_file_map_schema
                raw_schema_in = dict(payload["map_schema"])
                coerced_direct = _coerce_single_file_map_schema(
                    raw_schema_in,
                    map_file_name=str(payload.get("map_file_name") or first_explicit_map_fn or ""),
                )
                raw_schema = coerced_direct if coerced_direct is not None else raw_schema_in
                if isinstance(raw_schema.get("parts"), list) and raw_schema["parts"]:
                    # Check whether parts are already normalized or raw Analyzer schema objects
                    first_pt = raw_schema["parts"][0]
                    if isinstance(first_pt, dict) and ("directoryStructure" in first_pt or "fileName" in first_pt):
                        m_fn = str(
                            payload.get("map_file_name")
                            or raw_schema.get("map_file_name")
                            or first_explicit_map_fn
                            or derive_bundle_map_filename(str(raw_schema.get("projectName") or bundle_name))
                        )
                        norm_parts = [
                            normalize_map_part_entry(
                                p,
                                raw_schema,
                                map_file_name=m_fn,
                                fallback_tech_stack=str(raw_schema.get("folderSlug") or ""),
                            )
                            for p in raw_schema["parts"]
                            if isinstance(p, dict)
                        ]
                        parsed_maps.append({
                            "success": True,
                            "source": "bundle_map",
                            "parse_mode": "schema_direct",
                            "map_file_name": m_fn,
                            "project_name": str(raw_schema.get("projectName") or bundle_name),
                            "generated_by": str(raw_schema.get("generatedBy") or "Analyzer"),
                            "generated_at": str(raw_schema.get("generatedAt") or ""),
                            "total_parts": int(raw_schema.get("totalParts") or len(norm_parts)),
                            "total_project_files": int(raw_schema.get("totalProjectFiles") or 0),
                            "total_size_kb": round(float(raw_schema.get("totalSizeBytes") or 0) / 1024.0, 2),
                            "total_size_bytes": int(raw_schema.get("totalSizeBytes") or 0),
                            "total_lines": int(raw_schema.get("totalLines") or 0),
                            "total_chars": int(raw_schema.get("totalChars") or 0),
                            "tech_stack_folder": str(raw_schema.get("folderSlug") or ""),
                            "has_map_start": True,
                            "has_map_end": True,
                            "map_start_line": 1,
                            "map_end_line": 0,
                            "parts": norm_parts,
                            "raw_schema": raw_schema,
                        })
                    else:
                        parsed_maps.append(raw_schema)
                    stop_gate_triggered = True
                    stop_gate_reason = "direct_map_schema"
                    actions_log.append(f"[Bundle Map] Loaded direct map_schema ({len(parsed_maps[-1].get('parts') or [])} part(s))")

            # ── SOURCE 2: Direct map_markdowns / map_markdown ────────────────
            if not parsed_maps and isinstance(payload.get("map_markdowns"), list) and payload["map_markdowns"]:
                for entry in payload["map_markdowns"]:
                    if isinstance(entry, dict):
                        md_src = entry.get("markdown") or entry.get("content") or entry.get("lines") or ""
                        m_fn = str(entry.get("file_name") or entry.get("map_file_name") or "")
                        m_st = str(entry.get("tech_stack_folder") or "")
                    else:
                        md_src = str(entry or "")
                        m_fn = ""
                        m_st = ""
                    if md_src:
                        pm = parse_bundle_map_markdown(md_src, map_file_name=m_fn, tech_stack_folder=m_st)
                        parsed_maps.append(pm)
                        if not resolved_parse_mode and pm.get("parse_mode"):
                            resolved_parse_mode = str(pm["parse_mode"])
                        md_text_str = md_src if isinstance(md_src, str) else "\n".join(str(x or "") for x in md_src)
                        if md_text_str:
                            stitched_markdown_chunks.append(md_text_str)
                            for ln_i, ln_t in enumerate(md_text_str.splitlines(), start=1):
                                all_ocr_map_lines.append({"line_number": ln_i, "text": ln_t, "confidence": 1.0, "frame_id": "", "page_index": 0})
                            ocr_lines_source = "source_markdown"
                        if pm.get("has_map_end"):
                            stop_gate_triggered = True
                            map_end_line = max(map_end_line, int(pm.get("map_end_line") or 0))
                        if pm.get("map_start_line") and map_start_line == 0:
                            map_start_line = int(pm["map_start_line"])
                if parsed_maps:
                    stop_gate_reason = "codescan_map_end_reached" if stop_gate_triggered else "direct_map_markdowns"
                    actions_log.append(f"[Bundle Map] Parsed {len(parsed_maps)} provided map_markdown document(s)")

            if not parsed_maps and payload.get("map_markdown"):
                m_fn = str(payload.get("map_file_name") or (discovered_maps[0]["file_name"] if discovered_maps else "") or derive_bundle_map_filename(bundle_name))
                pm = parse_bundle_map_markdown(
                    payload["map_markdown"],
                    map_file_name=m_fn,
                    tech_stack_folder=str(payload.get("tech_stack_folder") or ""),
                )
                parsed_maps.append(pm)
                resolved_parse_mode = str(pm.get("parse_mode") or resolved_parse_mode)
                md_raw_src = payload["map_markdown"]
                md_text_str = md_raw_src if isinstance(md_raw_src, str) else "\n".join(str(x or "") for x in md_raw_src)
                if md_text_str:
                    stitched_markdown_chunks.append(md_text_str)
                    if isinstance(payload.get("ocr_map_lines"), list) and payload["ocr_map_lines"]:
                        all_ocr_map_lines.extend(
                            dict(item) for item in payload["ocr_map_lines"] if isinstance(item, dict)
                        )
                        ocr_lines_source = "captured_ocr"
                    else:
                        for ln_i, ln_t in enumerate(md_text_str.splitlines(), start=1):
                            all_ocr_map_lines.append({"line_number": ln_i, "text": ln_t, "confidence": 1.0, "frame_id": "", "page_index": 0})
                        ocr_lines_source = "source_markdown"
                if isinstance(payload.get("map_frames"), list) and payload["map_frames"]:
                    for mf in payload["map_frames"]:
                        if isinstance(mf, dict):
                            all_map_frames.append(dict(mf))
                    total_map_frames_captured = max(total_map_frames_captured, len(all_map_frames))
                stop_gate_triggered = bool(pm.get("has_map_end"))
                map_start_line = int(pm.get("map_start_line") or 0)
                map_end_line = int(pm.get("map_end_line") or 0)
                stop_gate_reason = "codescan_map_end_reached" if stop_gate_triggered else "direct_map_markdown"
                actions_log.append(f"[Bundle Map] Parsed provided map_markdown '{m_fn}' ({len(pm.get('parts') or [])} part(s))")

            # ── SOURCE 3: Local disk map_file_path(s) ────────────────────────
            if not parsed_maps and (payload.get("map_file_paths") or payload.get("map_file_path")):
                raw_paths = payload.get("map_file_paths") or [payload.get("map_file_path")]
                if isinstance(raw_paths, (str, Path)):
                    raw_paths = [raw_paths]
                for rp in raw_paths:
                    if not rp:
                        continue
                    mp_path = Path(str(rp))
                    if mp_path.exists() and mp_path.is_file():
                        md_txt = mp_path.read_text(encoding="utf-8-sig", errors="replace")
                        pm = parse_bundle_map_markdown(md_txt, map_file_name=mp_path.name)
                        parsed_maps.append(pm)
                        if not resolved_parse_mode and pm.get("parse_mode"):
                            resolved_parse_mode = str(pm["parse_mode"])
                        if md_txt:
                            stitched_markdown_chunks.append(md_txt)
                            for ln_i, ln_t in enumerate(md_txt.splitlines(), start=1):
                                all_ocr_map_lines.append({"line_number": ln_i, "text": ln_t, "confidence": 1.0, "frame_id": "", "page_index": 0})
                            ocr_lines_source = "disk_map_file"
                        if pm.get("has_map_end"):
                            stop_gate_triggered = True
                            map_end_line = max(map_end_line, int(pm.get("map_end_line") or 0))
                        if pm.get("map_start_line") and map_start_line == 0:
                            map_start_line = int(pm["map_start_line"])
                        actions_log.append(f"[Bundle Map] Parsed disk map '{mp_path.name}' ({len(pm.get('parts') or [])} part(s))")
                if parsed_maps:
                    stop_gate_reason = "codescan_map_end_reached" if stop_gate_triggered else "disk_map_file"

            # Helper to build target map file list (1 flat map OR 1 map per tech-stack subfolder),
            # validating discovered_maps against current bundle_name & declared tech stacks.
            def _build_target_maps_list() -> List[Dict[str, str]]:
                t_maps: List[Dict[str, str]] = []
                stacks_seen: List[str] = []
                for ep in existing_pred:
                    st_ep = str(ep.get("tech_stack_folder") or "").strip()
                    if st_ep and st_ep not in stacks_seen:
                        stacks_seen.append(st_ep)
                for st_mp in (payload.get("tech_stack_folders") or mp_state.get("tech_stack_folders") or []):
                    st_s = str(st_mp or "").strip()
                    if st_s and st_s not in stacks_seen:
                        stacks_seen.append(st_s)

                bundle_norm_key = normalize_folder_match_key(bundle_name)
                pred_file_keys = [
                    normalize_folder_match_key(re.sub(r"\.(?:md|markdown)$", "", str(ep.get("file_name") or ""), flags=re.IGNORECASE))
                    for ep in existing_pred
                    if ep.get("file_name")
                ]
                explicit_payload_maps = bool(
                    payload.get("map_files") or payload.get("map_file") or payload.get("map_file_name")
                )
                valid_discovered_maps: List[Dict[str, str]] = []
                for dm in discovered_maps:
                    fn_dm = str(dm.get("file_name") or "").strip()
                    st_dm = str(dm.get("tech_stack_folder") or "").strip()
                    if not fn_dm:
                        continue
                    if not explicit_payload_maps and bundle_norm_key and bundle_norm_key != "bundle":
                        fn_norm_key = normalize_folder_match_key(fn_dm)
                        matches_pred = any(pk and pk in fn_norm_key for pk in pred_file_keys)
                        if bundle_norm_key not in fn_norm_key and not matches_pred and (not st_dm or st_dm not in stacks_seen):
                            continue
                    valid_discovered_maps.append({
                        "file_name": fn_dm,
                        "tech_stack_folder": st_dm,
                    })

                if stacks_seen:
                    disc_by_stack = {
                        str(d.get("tech_stack_folder") or "").strip().lower(): d
                        for d in valid_discovered_maps
                        if d.get("tech_stack_folder")
                    }
                    for st_nm in stacks_seen:
                        matched_dm = disc_by_stack.get(st_nm.lower())
                        if matched_dm:
                            t_maps.append(matched_dm)
                        else:
                            st_sample = next(
                                (
                                    str(p.get("file_name") or "")
                                    for p in existing_pred
                                    if str(p.get("tech_stack_folder") or "").strip() == st_nm
                                ),
                                f"{bundle_name}_{st_nm}",
                            )
                            t_maps.append({
                                "file_name": derive_bundle_map_filename(st_sample),
                                "tech_stack_folder": st_nm,
                            })
                elif valid_discovered_maps:
                    t_maps.extend(valid_discovered_maps)
                else:
                    sample_fn = next((str(p.get("file_name") or "") for p in existing_pred if p.get("file_name")), bundle_name)
                    t_maps.append({
                        "file_name": derive_bundle_map_filename(sample_fn),
                        "tech_stack_folder": "",
                    })
                return t_maps

            def _ingest_map_scan_result(m_res: Dict[str, Any]) -> None:
                nonlocal total_retries, total_map_frames_captured, ocr_lines_source
                nonlocal resolved_parse_mode, stop_gate_triggered, stop_gate_reason
                nonlocal last_open_failure_msg, map_start_line, map_end_line, map_eof_total_lines
                nonlocal offline_overlay_detected, eof_probe_method, duplicates_skipped
                nonlocal capture_gap_count, capture_missing_lines, reposition_count
                nonlocal surgical_fills_count, ocr_blocked_by_gaps, pre_ocr_gate_passed
                nonlocal reused_parsed_map_json, reused_captured_at, reused_audit_report

                if m_res.get("reused_parsed_map_json"):
                    reused_parsed_map_json = True
                    if not reused_captured_at and m_res.get("captured_at"):
                        reused_captured_at = str(m_res["captured_at"])
                    if reused_audit_report is None and isinstance(m_res.get("audit"), dict):
                        reused_audit_report = dict(m_res["audit"])
                total_retries += max(0, int(m_res.get("attempts") or 1) - 1)
                total_map_frames_captured += int(m_res.get("map_frames_captured") or 0)
                if isinstance(m_res.get("map_frames"), list):
                    all_map_frames.extend([dict(mf) for mf in m_res["map_frames"] if isinstance(mf, dict)])
                if isinstance(m_res.get("ocr_map_lines"), list) and m_res["ocr_map_lines"]:
                    all_ocr_map_lines.extend([dict(ol) for ol in m_res["ocr_map_lines"] if isinstance(ol, dict)])
                    ocr_lines_source = str(m_res.get("ocr_lines_source") or "captured_ocr")
                elif isinstance(m_res.get("map_lines_by_num"), dict) and m_res["map_lines_by_num"]:
                    for ln_k in sorted(m_res["map_lines_by_num"].keys(), key=lambda x: int(x)):
                        all_ocr_map_lines.append({
                            "line_number": int(ln_k),
                            "text": str(m_res["map_lines_by_num"][ln_k] or ""),
                            "confidence": 0.95,
                            "frame_id": "",
                            "page_index": 0,
                        })
                    ocr_lines_source = str(m_res.get("ocr_lines_source") or "captured_ocr")
                elif m_res.get("reused_parsed_map_json") and m_res.get("ocr_lines_source") and ocr_lines_source == "none":
                    ocr_lines_source = str(m_res["ocr_lines_source"])
                if m_res.get("stitched_markdown"):
                    stitched_markdown_chunks.append(str(m_res["stitched_markdown"]))
                if not resolved_parse_mode and m_res.get("parse_mode"):
                    resolved_parse_mode = str(m_res["parse_mode"])
                if m_res.get("stop_gate_triggered"):
                    stop_gate_triggered = True
                if m_res.get("stop_gate_reason"):
                    stop_gate_reason = str(m_res["stop_gate_reason"])
                if m_res.get("error") and not m_res.get("parts"):
                    last_open_failure_msg = str(m_res["error"])
                if int(m_res.get("map_start_line") or 0) > 0 and map_start_line == 0:
                    map_start_line = int(m_res["map_start_line"])
                map_end_line = max(map_end_line, int(m_res.get("map_end_line") or 0))
                map_eof_total_lines = max(map_eof_total_lines, int(m_res.get("map_eof_total_lines") or 0))
                if m_res.get("offline_overlay_detected"):
                    offline_overlay_detected = True
                if m_res.get("eof_probe_method"):
                    eof_probe_method = str(m_res["eof_probe_method"])
                duplicates_skipped += int(m_res.get("duplicates_skipped") or 0)
                capture_gap_count += int(m_res.get("capture_gap_count", m_res.get("gap_count", 0)) or 0)
                capture_missing_lines += int(m_res.get("missing_lines_count") or 0)
                if isinstance(m_res.get("gap_ranges"), list):
                    capture_gap_ranges.extend(m_res["gap_ranges"])
                reposition_count += int(m_res.get("reposition_count") or 0)
                surgical_fills_count += int(m_res.get("surgical_fills_count") or 0)
                if m_res.get("ocr_blocked_by_gaps"):
                    ocr_blocked_by_gaps = True
                    pre_ocr_gate_passed = False
                elif "pre_ocr_gate_passed" in m_res and not bool(m_res.get("pre_ocr_gate_passed")):
                    pre_ocr_gate_passed = False
                if m_res.get("parts"):
                    parsed_maps.append(m_res)

            # ── SOURCE 3.5: Already-Parsed `_map.json` Snapshot Short-Circuit ──
            # Once `_map.json` has been successfully parsed (0 gaps, all declared parts present),
            # reuse it directly to hydrate parts & run 0c/0d WITHOUT opening `_map.md` in Teams,
            # WITHOUT re-capturing screenshots, and WITHOUT re-running OCR!
            target_maps: List[Dict[str, str]] = []
            if not parsed_maps:
                target_maps = _build_target_maps_list()
                if reuse_parsed_map and not force_rescan_map and target_maps:
                    try:
                        single_mfn_hint = target_maps[0]["file_name"] if len(target_maps) == 1 else ""
                        single_stack_hint = target_maps[0]["tech_stack_folder"] if len(target_maps) == 1 else ""
                        parsed_snap = load_parsed_bundle_map_snapshot(
                            bundle_id=bundle_id,
                            bundle_name=bundle_name,
                            map_file_name=single_mfn_hint,
                            tech_stack_folder=single_stack_hint,
                        )
                        if isinstance(parsed_snap, dict) and parsed_snap.get("parts"):
                            snap_mfn_chk = str(parsed_snap.get("map_file_name") or single_mfn_hint or "")
                            covers_all_targets = True
                            if len(target_maps) > 1:
                                snap_files_low = {str(m).strip().lower() for m in (parsed_snap.get("map_files") or []) if m}
                                if snap_mfn_chk:
                                    snap_files_low.add(snap_mfn_chk.strip().lower())
                                snap_stacks_norm = {
                                    re.sub(r"[^a-z0-9]+", "", str(pt.get("tech_stack_folder") or "").lower())
                                    for pt in (parsed_snap.get("parts") or [])
                                    if isinstance(pt, dict) and pt.get("tech_stack_folder")
                                }
                                for tm_chk in target_maps:
                                    tm_fn_low = str(tm_chk.get("file_name") or "").strip().lower()
                                    tm_st_norm = re.sub(r"[^a-z0-9]+", "", str(tm_chk.get("tech_stack_folder") or "").lower())
                                    if tm_st_norm and tm_st_norm not in snap_stacks_norm and tm_fn_low not in snap_files_low:
                                        covers_all_targets = False
                                        break
                            if covers_all_targets and _map_matches_bundle_identity(snap_mfn_chk, bundle_id, bundle_name):
                                snap_label = Path(str(parsed_snap.get("snapshot_path") or f"{bundle_id}_map.json")).name
                                reuse_msg = (
                                    f"Reusing already-parsed '{snap_label}' "
                                    f"({len(parsed_snap.get('parts') or [])} part(s), {int(parsed_snap.get('total_project_files') or 0)} file(s)) "
                                    f"— skipped redundant _map.md image capture & OCR ✔"
                                )
                                actions_log.append(f"[Bundle Map] {reuse_msg}")
                                pms_node.update({
                                    "status": "active",
                                    "is_active": True,
                                    "map_file_name": snap_mfn_chk or (target_maps[0]["file_name"] if target_maps else ""),
                                    "reused_parsed_map_json": True,
                                    "image_capture_skipped": True,
                                    "telemetry_insight": reuse_msg,
                                })
                                if isinstance(mfc_grp, dict):
                                    mfc_grp["progress"] = {
                                        "percent": 75,
                                        "stage": f"[0b Map Reuse] {reuse_msg}",
                                        "current": len(target_maps),
                                        "total": len(target_maps),
                                        "status": "running",
                                    }
                                try:
                                    await state.ws_manager.broadcast({
                                        "type": "dag_updated",
                                        "dag": state.dag_state,
                                        "node_id": self.id,
                                    })
                                except Exception:
                                    pass
                                _ingest_map_scan_result(parsed_snap)
                    except Exception as reuse_err:
                        actions_log.append(f"[Bundle Map] Parsed _map.json reuse check note: {reuse_err}")

            # ── SOURCE 4: Live Teams `_map.md` capture ───────────────────────
            if not parsed_maps and not is_mock:
                # Ensure the bundle project is already created and active in SQLite BEFORE live `_map.md`
                # capture begins so the Web UI Projects sidebar, Capture Workspace, and Mobile Monitor
                # immediately display the project and stream captured map images during the scan.
                if bundle_name and bundle_name.strip().lower() != "bundle":
                    try:
                        cur_act_pre = db.get_active_project()
                        act_pre_matches = bool(
                            cur_act_pre
                            and (not strict_new_project or str(cur_act_pre.get("id") or "") not in protected_pids)
                            and (
                                str(cur_act_pre.get("bundle_id") or "").strip().lower() == bundle_id.strip().lower()
                                or state._identifiers_match_same_bundle(
                                    bundle_name,
                                    cur_act_pre.get("bundle_name") or cur_act_pre.get("bundle_id") or cur_act_pre.get("name") or "",
                                )
                            )
                        )
                        if not act_pre_matches:
                            first_ep = existing_pred[0] if existing_pred else {}
                            init_pno = int(first_ep.get("part_number") or current_part or 1)
                            init_fn = str(
                                first_ep.get("file_name")
                                or (f"{bundle_name}.md" if initial_total_parts <= 1 else f"{bundle_name}_part{init_pno}.md")
                            )
                            act_pre_res = await state.activate_or_create_bundle_part_project(
                                part_number=init_pno,
                                file_name=init_fn,
                                bundle_id=bundle_id,
                                bundle_name=bundle_name,
                                total_parts=initial_total_parts,
                                broadcast=True,
                                tech_stack_folder=str(first_ep.get("tech_stack_folder") or "") or None,
                                stack_part_number=int(first_ep.get("stack_part_number") or 0) or None,
                                stack_total_parts=int(first_ep.get("stack_total_parts") or 0) or None,
                                protected_project_ids=list(protected_pids),
                            )
                            pre_pid = str(
                                (act_pre_res or {}).get("project_id")
                                or ((act_pre_res or {}).get("project") or {}).get("id")
                                or ""
                            )
                            if pre_pid:
                                state.multipart_bundle_state["provisional_project_id"] = pre_pid
                    except Exception as pre_proj_err:
                        actions_log.append(f"[Bundle Map] Pre-scan project init note: {pre_proj_err}")

                if not target_maps:
                    target_maps = _build_target_maps_list()

                for m_idx, tm in enumerate(target_maps, start=1):
                    t_map_fn = tm["file_name"]
                    t_map_stack = tm["tech_stack_folder"]

                    # Per-target parsed `_map.json` check (handles partial multi-stack bundles where one stack is already parsed)
                    map_scan_res: Optional[Dict[str, Any]] = None
                    if reuse_parsed_map and not force_rescan_map:
                        try:
                            per_tm_snap = load_parsed_bundle_map_snapshot(
                                bundle_id=bundle_id,
                                bundle_name=bundle_name,
                                map_file_name=t_map_fn,
                                tech_stack_folder=t_map_stack,
                                filter_tech_stack=bool(t_map_stack),
                            )
                            if isinstance(per_tm_snap, dict) and per_tm_snap.get("parts") and _map_matches_bundle_identity(
                                str(per_tm_snap.get("map_file_name") or t_map_fn), bundle_id, bundle_name
                            ):
                                map_scan_res = per_tm_snap
                                actions_log.append(
                                    f"[Bundle Map] Reusing already-parsed _map.json for '{t_map_fn}' "
                                    f"({len(per_tm_snap.get('parts') or [])} part(s)) — skipped image capture"
                                )
                        except Exception as per_tm_err:
                            actions_log.append(f"[Bundle Map] Per-map parsed JSON check note: {per_tm_err}")

                    if map_scan_res is None:
                        pms_node.update({
                            "status": "active",
                            "is_active": True,
                            "map_file_name": t_map_fn,
                            "telemetry_insight": f"Opening consolidated bundle map '{t_map_fn}' ({m_idx}/{len(target_maps)})...",
                        })
                        if isinstance(mfc_grp, dict):
                            mfc_grp["progress"] = {
                                "percent": min(60, int(15 + (m_idx - 1) * (45 / max(1, len(target_maps))))),
                                "stage": f"[0b Map Capture] Opening '{t_map_fn}' ({m_idx}/{len(target_maps)})...",
                                "current": m_idx,
                                "total": len(target_maps),
                                "status": "running",
                            }
                        try:
                            await state.ws_manager.broadcast({
                                "type": "dag_updated",
                                "dag": state.dag_state,
                                "node_id": self.id,
                            })
                        except Exception:
                            pass

                    async def _on_map_ocr_progress(done_pgs: int, total_pgs: int, lines_cnt: int, saw_end: bool, _mfn: str = t_map_fn) -> None:
                        pct_ocr = round((done_pgs / max(1, total_pgs)) * 100.0, 1)
                        pms_node.update({
                            "map_file_name": _mfn,
                            "map_frames_captured": max(total_map_frames_captured, total_pgs),
                            "ocr_frames_processed": done_pgs,
                            "ocr_frames_total": total_pgs,
                            "ocr_progress_pct": pct_ocr,
                            "telemetry_insight": (
                                f"Parallel OCR '{_mfn}': {done_pgs}/{total_pgs} frames ({pct_ocr:.0f}%) • {lines_cnt:,} lines"
                                f"{' · CODESCAN_MAP_END ✔' if saw_end else ''}"
                            ),
                        })
                        if isinstance(mfc_grp, dict):
                            mfc_grp["progress"] = {
                                "percent": min(95, int(70 + (done_pgs / max(1, total_pgs)) * 25)),
                                "stage": f"[0b Map OCR] Scanning '{_mfn}' {done_pgs}/{total_pgs} ({pct_ocr:.0f}%) • {lines_cnt:,} lines...",
                                "current": done_pgs,
                                "total": max(1, total_pgs),
                                "status": "running",
                            }
                        try:
                            await state.ws_manager.broadcast({
                                "type": "dag_updated",
                                "dag": state.dag_state,
                                "node_id": self.id,
                            })
                        except Exception:
                            pass

                    async def _on_map_capture_complete(cp_frames: List[Dict[str, Any]], cp_eof: int, cp_gate_ok: bool, _mfn: str = t_map_fn) -> None:
                        """Persist pre-OCR checkpoint immediately after Phase 1 capture so frames are never lost."""
                        _check_not_cancelled_or_deleted(_mfn)
                        if not _map_matches_bundle_identity(_mfn, bundle_id, bundle_name):
                            print(f"[PartMetadataScanNode] Refusing cross-bundle pre-OCR map write: map='{_mfn}' != bundle='{bundle_id}'")
                            return
                        try:
                            cp_dir = get_bundle_maps_dir()
                            cp_dir.mkdir(parents=True, exist_ok=True)
                            cp_file = cp_dir / f"{re.sub(r'[^a-zA-Z0-9_.-]+', '_', bundle_id)}_map.json"
                            cp_payload = {
                                "bundle_id": bundle_id,
                                "bundle_name": bundle_name,
                                "map_file_name": _mfn,
                                "map_files": [_mfn],
                                "captured_at": datetime.now().isoformat(),
                                "parse_mode": "captured_pending_ocr",
                                "ocr_lines_source": "pending_ocr",
                                "map_frames_captured": len(cp_frames),
                                "pre_ocr_gate_passed": bool(cp_gate_ok),
                                "map_eof_total_lines": int(cp_eof or 0),
                                "total_parts": initial_total_parts,
                                "map_frames": cp_frames,
                                "parts": [],
                            }
                            cp_file.write_text(json.dumps(cp_payload, indent=2), encoding="utf-8")
                            nonlocal snapshot_persisted_this_run
                            snapshot_persisted_this_run = True
                            from services.bundle_map_parser import invalidate_bundle_map_summaries_cache
                            invalidate_bundle_map_summaries_cache()
                        except Exception:
                            pass

                    # Fast Recovery Path: if a complete 0-gap set of `p0_map_<slug>_pg*.png` frames
                    # (or a pre-OCR checkpoint) already exists on disk from a prior interrupted OCR pass,
                    # run parallel Phase 2 OCR directly without re-scrolling hundreds of pages on the phone!
                    if map_scan_res is None and reuse_disk_map and not force_rescan_map:
                        cp_frames_hint: Optional[List[Dict[str, Any]]] = None
                        try:
                            cp_f_chk = get_bundle_maps_dir() / f"{re.sub(r'[^a-zA-Z0-9_.-]+', '_', bundle_id)}_map.json"
                            if cp_f_chk.exists():
                                cp_obj = json.loads(cp_f_chk.read_text(encoding="utf-8"))
                                if (
                                    isinstance(cp_obj, dict)
                                    and str(cp_obj.get("map_file_name") or "").strip().lower() == t_map_fn.strip().lower()
                                    and isinstance(cp_obj.get("map_frames"), list)
                                    and cp_obj["map_frames"]
                                ):
                                    cp_frames_hint = cp_obj["map_frames"]
                        except Exception:
                            cp_frames_hint = None

                        try:
                            disk_res = await scan_existing_map_frames_from_disk(
                                map_file_name=t_map_fn,
                                tech_stack_folder=t_map_stack,
                                checkpoint_frames=cp_frames_hint,
                                actions=actions_log,
                                on_ocr_progress_cb=_on_map_ocr_progress,
                            )
                            if isinstance(disk_res, dict):
                                disk_has_gaps = bool(
                                    int(disk_res.get("gap_count") or 0) > 0
                                    or int(disk_res.get("missing_lines_count") or 0) > 0
                                    or bool(disk_res.get("ocr_blocked_by_gaps"))
                                    or str(disk_res.get("parse_mode") or "").strip().lower()
                                    in ("partial_parts_recovery", "blocked_by_gaps", "none")
                                )
                                disk_decl_parts = int(disk_res.get("total_parts") or 0)
                                disk_parts_ok = bool(disk_res.get("parts")) and (
                                    disk_decl_parts <= 0 or len(disk_res.get("parts") or []) >= disk_decl_parts
                                )
                                if disk_parts_ok and not disk_has_gaps:
                                    map_scan_res = disk_res
                                elif disk_has_gaps:
                                    actions_log.append(
                                        f"[Bundle Map] On-disk OCR for '{t_map_fn}' has "
                                        f"{int(disk_res.get('gap_count') or 0)} gap(s) "
                                        f"({int(disk_res.get('missing_lines_count') or 0)} missing line(s), "
                                        f"parse_mode={disk_res.get('parse_mode')}) — opening file to close remaining gap(s) via arrowing UP/DOWN."
                                    )
                        except Exception as disk_err:
                            actions_log.append(f"[Bundle Map] On-disk map frame reuse check note: {disk_err}")

                    if map_scan_res is None:
                        open_map_res = await open_bundle_map_file_in_teams(
                            serial=serial,
                            display_id=disp_id,
                            target_map_file_name=t_map_fn,
                            base_prefix=bundle_name,
                            tech_stack_folder=t_map_stack or None,
                            ensure_editor_ready=True,
                            actions=actions_log,
                        )
                        if not open_map_res.get("success"):
                            fail_detail = str(open_map_res.get("message") or open_map_res.get("status") or "Failed to open _map.md")
                            last_open_failure_msg = fail_detail
                            actions_log.append(
                                f"[Bundle Map] Could not open '{t_map_fn}': {fail_detail}"
                            )
                            if (
                                open_map_res.get("lockout_protected")
                                or open_map_res.get("status") in ("teams_pin_lockout_halted", "teams_pin_required_safe_mode")
                            ):
                                # Single-try Teams PIN rejection / lockout guard tripped: stop G1.2 immediately!
                                state.capture_loop_running = False
                                state.orchestration_state["pipeline_halted_unexpectedly"] = True
                                state.orchestration_state["manual_attention_required"] = True
                                state.orchestration_state["status"] = "HALTED"
                                state.orchestration_state["halt_reason"] = fail_detail
                                break
                            continue

                        opened_map_fn = str(open_map_res.get("opened_file_name") or t_map_fn)
                        live_captured_map_fn = opened_map_fn

                        # Check for resumable partial on-disk map frames (e.g. after a prior gap block
                        # such as CommonUI_develop_map.md's 503 verified frames covering L1..L10,466)
                        # BEFORE clearing stale snapshots, so G1.2 preserves verified progress and closes
                        # only the remaining missing range(s) via arrowing UP/DOWN!
                        resume_partial_frames_run: List[Dict[str, Any]] = []
                        resume_eof_line_run: int = 0
                        if _map_matches_bundle_identity(opened_map_fn, bundle_id, bundle_name):
                            try:
                                stale_snap = get_bundle_maps_dir() / f"{re.sub(r'[^a-zA-Z0-9_.-]+', '_', bundle_id)}_map.json"
                                if stale_snap.exists():
                                    should_unlink_stale = True
                                    try:
                                        prev_snap_chk = json.loads(stale_snap.read_text(encoding="utf-8"))
                                        if is_bundle_map_snapshot_successfully_parsed(prev_snap_chk):
                                            should_unlink_stale = False
                                        elif (
                                            reuse_disk_map
                                            and not force_rescan_map
                                            and isinstance(prev_snap_chk, dict)
                                            and str(prev_snap_chk.get("map_file_name") or "").strip().lower() == opened_map_fn.strip().lower()
                                            and isinstance(prev_snap_chk.get("map_frames"), list)
                                            and prev_snap_chk["map_frames"]
                                        ):
                                            valid_prev_frames = [
                                                dict(pf)
                                                for pf in prev_snap_chk["map_frames"]
                                                if isinstance(pf, dict)
                                                and int(pf.get("top_line") or 0) > 0
                                                and int(pf.get("bottom_line") or pf.get("safe_bottom_line") or 0) >= int(pf.get("top_line") or 0)
                                                and (not pf.get("file_path") or Path(str(pf["file_path"])).exists())
                                            ]
                                            if valid_prev_frames:
                                                resume_partial_frames_run = valid_prev_frames
                                                resume_eof_line_run = max(
                                                    int(prev_snap_chk.get("map_eof_total_lines") or 0),
                                                    int(prev_snap_chk.get("map_end_line") or 0),
                                                )
                                                should_unlink_stale = False
                                                actions_log.append(
                                                    f"[Bundle Map] Preserving {len(valid_prev_frames)} verified partial map frame(s) "
                                                    f"for '{opened_map_fn}' (EOF=L{resume_eof_line_run:,}) to close remaining gaps via arrowing UP/DOWN"
                                                )
                                    except Exception:
                                        should_unlink_stale = True
                                    if should_unlink_stale:
                                        stale_snap.unlink(missing_ok=True)
                                if not resume_partial_frames_run:
                                    thumbs_dir = Path(__file__).resolve().parents[1] / "data" / "thumbnails"
                                    if thumbs_dir.exists():
                                        m_slug_clr = re.sub(r"[^a-z0-9]+", "_", opened_map_fn.lower()).strip("_")
                                        if m_slug_clr:
                                            for st_th in thumbs_dir.glob(f"p0_map_{m_slug_clr}_pg*.*"):
                                                try:
                                                    st_th.unlink(missing_ok=True)
                                                except Exception:
                                                    pass
                                from services.bundle_map_parser import invalidate_bundle_map_summaries_cache
                                invalidate_bundle_map_summaries_cache()
                            except Exception:
                                pass

                        live_map_frames_run: List[Dict[str, Any]] = list(resume_partial_frames_run)
                        live_bms_run: Dict[str, Any] = {
                            "bundle_id": bundle_id,
                            "bundle_name": bundle_name,
                            "map_file_name": opened_map_fn,
                            "map_frames_captured": len(live_map_frames_run),
                            "map_eof_total_lines": resume_eof_line_run,
                            "live_capturing": True,
                            "parse_mode": "capturing_live",
                            "total_parts": initial_total_parts,
                            "map_frames": live_map_frames_run,
                            "captured_at": datetime.now().isoformat(),
                        }
                        state.multipart_bundle_state.update({
                            "bundle_id": bundle_id,
                            "bundle_name": bundle_name,
                            "base_prefix": bundle_name,
                            "map_file_name": opened_map_fn,
                            "bundle_map_summary": live_bms_run,
                        })
                        try:
                            await state.ws_manager.broadcast({
                                "type": "multipart_transition_status",
                                "multipart_state": {
                                    **state.multipart_bundle_state,
                                    "bundle_map_summary": {k: v for k, v in live_bms_run.items() if k != "map_frames"},
                                },
                            })
                        except Exception:
                            pass

                        async def _on_map_attempt(att: int, max_att: int, _mfn: str = opened_map_fn) -> None:
                            if att > 1 and not resume_partial_frames_run:
                                live_map_frames_run.clear()
                                live_bms_run["map_frames_captured"] = 0
                            pms_node.update({
                                "current_attempt": att,
                                "max_retries_per_part": max_att,
                                "map_file_name": _mfn,
                                "telemetry_insight": f"Capturing '{_mfn}' (attempt {att}/{max_att})...",
                            })
                            try:
                                await state.ws_manager.broadcast({
                                    "type": "dag_updated",
                                    "dag": state.dag_state,
                                    "node_id": self.id,
                                })
                            except Exception:
                                pass

                        async def _on_map_page(frame_meta: Dict[str, Any], line_cnt: int, saw_end: bool, _mfn: str = opened_map_fn) -> None:
                            nonlocal live_captured_eof_lines
                            pg_i = int(frame_meta.get("page_index") or 1)
                            top_m = int(frame_meta.get("top_line") or 0)
                            bot_m = int(frame_meta.get("bottom_line") or line_cnt or 0)
                            pos_n = (state.dag_state.get("nodes") or {}).get("map_position_verify") or {}
                            eof_m = max(
                                int(pos_n.get("eof_line") or 0),
                                int(pms_node.get("map_eof_total_lines") or 0),
                                bot_m if saw_end else 0,
                            )
                            live_captured_eof_lines = max(live_captured_eof_lines, eof_m)
                            pct_m = (
                                min(70, max(15, int(15 + (bot_m / max(1, eof_m)) * 55)))
                                if eof_m > 0
                                else min(70, 20 + int(pg_i * 0.25))
                            )
                            line_str = f"Ln {bot_m:,}/{eof_m:,}" if eof_m > 0 else f"{line_cnt:,} lines"

                            fid_m = str(frame_meta.get("frame_id") or "").strip()
                            fp_m = str(frame_meta.get("file_path") or "").strip()
                            fn_m = str(frame_meta.get("filename") or (f"{fid_m}.png" if fid_m else "")).strip()
                            fsz_m = int(frame_meta.get("file_size") or 0)
                            v_tok_m = ""
                            if fp_m:
                                try:
                                    p_fp_m = Path(fp_m)
                                    if p_fp_m.exists():
                                        st_m = p_fp_m.stat()
                                        fsz_m = fsz_m or int(st_m.st_size)
                                        v_tok_m = f"{int(st_m.st_mtime * 1000)}_{int(st_m.st_size)}"
                                except Exception:
                                    v_tok_m = ""
                            v_amp_m = f"&v={v_tok_m}" if v_tok_m else ""
                            cap_iso_m = str(frame_meta.get("captured_at") or datetime.now().isoformat())
                            l_cnt_m = int(frame_meta.get("lines_count") or (max(0, bot_m - top_m + 1) if (top_m > 0 and bot_m >= top_m) else 0))

                            live_frame_entry: Optional[Dict[str, Any]] = None
                            if fid_m:
                                live_frame_entry = {
                                    "frame_id": fid_m,
                                    "page_index": pg_i,
                                    "filename": fn_m,
                                    "file_path": fp_m,
                                    "file_size": fsz_m,
                                    "top_line": top_m,
                                    "safe_bottom_line": int(frame_meta.get("safe_bottom_line") or bot_m),
                                    "bottom_line": bot_m,
                                    "lines_count": l_cnt_m,
                                    "extracted_line_count": l_cnt_m,
                                    "status": "captured",
                                    "model_used": "map_capture",
                                    "is_map_frame": True,
                                    "image_available": True,
                                    "exists": True,
                                    "captured_at": cap_iso_m,
                                    "created_at": cap_iso_m,
                                    "has_codescan_map_start": bool(frame_meta.get("has_codescan_map_start", pg_i == 1)),
                                    "has_codescan_map_end": bool(frame_meta.get("has_codescan_map_end", saw_end)),
                                    "image_url": f"/api/frames/{fid_m}/image",
                                    "thumbnail_url": f"/api/frames/{fid_m}/thumbnail?w=384&h=216&q=80&fmt=webp{v_amp_m}",
                                }
                                replaced_idx = next((i for i, x in enumerate(live_map_frames_run) if x.get("frame_id") == fid_m), -1)
                                if replaced_idx >= 0:
                                    live_map_frames_run[replaced_idx] = live_frame_entry
                                else:
                                    live_map_frames_run.append(live_frame_entry)
                                live_map_frames_run.sort(key=lambda x: (int(x.get("page_index") or 0), str(x.get("frame_id") or "")))
                                live_captured_frames_ref[:] = list(live_map_frames_run)
                                # Persist BOTH WebP thumbnail and full-res PNG into the session's dynamic DB (`frame_images`)
                                if fp_m:
                                    try:
                                        from services.frame_image_store import persist_captured_frame_from_path
                                        from services.session_manager import run_in_session_thread
                                        await run_in_session_thread(
                                            persist_captured_frame_from_path,
                                            fid_m,
                                            Path(fp_m),
                                            project_id=str(state.get_current_project_id() or ""),
                                            bundle_id=bundle_id,
                                            is_map_frame=True,
                                            page_index=pg_i,
                                            top_line=top_m,
                                            bottom_line=bot_m,
                                            created_at=cap_iso_m,
                                        )
                                    except Exception:
                                        pass

                            eff_live_count = max(len(live_map_frames_run), total_map_frames_captured + pg_i)
                            live_bms_run["map_frames_captured"] = eff_live_count
                            live_bms_run["map_eof_total_lines"] = eof_m
                            live_bms_run["current_top_line"] = top_m
                            live_bms_run["current_bottom_line"] = bot_m
                            try:
                                from services.bundle_map_parser import invalidate_bundle_map_summaries_cache
                                invalidate_bundle_map_summaries_cache()
                            except Exception:
                                pass

                            state.latest_alignment_status.update({
                                "file_name": _mfn,
                                "is_map_file": True,
                                "first_line_number": top_m if top_m > 0 else state.latest_alignment_status.get("first_line_number", 0),
                                "last_line_number": bot_m if bot_m > 0 else state.latest_alignment_status.get("last_line_number", 0),
                            })
                            state.latest_telemetry.update({
                                "current_top_line": top_m if top_m > 0 else state.latest_telemetry.get("current_top_line", 0),
                                "current_bottom_line": bot_m if bot_m > 0 else state.latest_telemetry.get("current_bottom_line", 0),
                                "current_page": pg_i,
                            })

                            pms_node.update({
                                "map_file_name": _mfn,
                                "map_frames_captured": eff_live_count,
                                "map_current_page": pg_i,
                                "map_current_top_line": top_m,
                                "map_current_bottom_line": bot_m,
                                "map_eof_total_lines": eof_m,
                                "bundle_map_summary": {k: v for k, v in live_bms_run.items() if k != "map_frames"},
                                "telemetry_insight": (
                                    f"Capturing '{_mfn}': Page {pg_i} ({line_str}"
                                    f"{' · CODESCAN_MAP_END ✔' if saw_end else ''})"
                                ),
                            })
                            if isinstance(mfc_grp, dict):
                                mfc_grp["progress"] = {
                                    "percent": pct_m,
                                    "stage": f"[0b Map Capture] Capturing '{_mfn}' Pg {pg_i} ({line_str})...",
                                    "current": bot_m if eof_m > 0 else pg_i,
                                    "total": eof_m if eof_m > 0 else max(pg_i, 1),
                                    "status": "running",
                                }
                            try:
                                if live_frame_entry is not None:
                                    await state.ws_manager.broadcast({
                                        "type": "map_frame_captured",
                                        "bundle_id": bundle_id,
                                        "bundle_name": bundle_name,
                                        "map_file_name": _mfn,
                                        "frame": live_frame_entry,
                                        "map_frames_captured": eff_live_count,
                                        "map_eof_total_lines": eof_m,
                                        "current_top_line": top_m,
                                        "current_bottom_line": bot_m,
                                    })
                                await state.ws_manager.broadcast({
                                    "type": "dag_updated",
                                    "dag": state.dag_state,
                                    "node_id": self.id,
                                })
                            except Exception:
                                pass

                        map_scan_res = await inspect_bundle_map_with_retry(
                            serial=serial,
                            display_id=disp_id,
                            map_file_name=opened_map_fn,
                            tech_stack_folder=t_map_stack,
                            ensure_editor_ready=True,
                            max_retries=max_retries,
                            base_wait_s=base_wait_s,
                            max_pages=max_map_pages,
                            actions=actions_log,
                            on_attempt_cb=_on_map_attempt,
                            on_page_captured_cb=_on_map_page,
                            on_capture_complete_cb=_on_map_capture_complete,
                            on_ocr_progress_cb=_on_map_ocr_progress,
                            resume_partial_frames=resume_partial_frames_run or None,
                            resume_eof_line=resume_eof_line_run,
                        )
                    _ingest_map_scan_result(map_scan_res)

            # Merge all parsed `_map.md` documents into ONE unified bundle manifest
            merged_map = merge_parsed_bundle_maps(parsed_maps)
            parsed_parts: List[Dict[str, Any]] = list(merged_map.get("parts") or [])
            primary_map_file_name = str(
                merged_map.get("map_file_name")
                or (discovered_maps[0]["file_name"] if discovered_maps else "")
                or payload.get("map_file_name")
                or derive_bundle_map_filename(bundle_name)
            )
            if merged_map.get("project_name") and (not bundle_name or bundle_name == "Bundle"):
                bundle_name = str(merged_map["project_name"])
                bundle_slug = re.sub(r"[^a-z0-9]+", "_", bundle_name.lower()).strip("_") or "bundle"
                if not payload.get("bundle_id") and not mp_state.get("bundle_id"):
                    bundle_id = f"bundle_{bundle_slug}"

            # If no map parts were parsed, still persist real partial capture evidence ONLY when
            # (a) it is NOT a rejected folder-view / Teams-PIN error, and
            # (b) we do NOT overwrite an already-valid parsed map snapshot on disk!
            if not parsed_parts:
                partial_audit: Optional[Dict[str, Any]] = None
                is_non_editor_abort = stop_gate_reason in ("folder_view_not_editor", "teams_pin_required")
                if (all_map_frames or all_ocr_map_lines) and not is_non_editor_abort:
                    try:
                        from services.map_ocr_engine import validate_bundle_map_integrity
                        from services.bundle_map_parser import invalidate_bundle_map_summaries_cache
                        partial_stitched = "\n\n".join(stitched_markdown_chunks).strip() if stitched_markdown_chunks else "\n".join(
                            str(r.get("text") or "") for r in all_ocr_map_lines
                        )
                        partial_parsed = parse_bundle_map_markdown(partial_stitched, map_file_name=primary_map_file_name) if partial_stitched else {}
                        partial_hdr = partial_parsed.get("partial_header") if isinstance(partial_parsed.get("partial_header"), dict) else {}
                        partial_schema = {
                            "schemaVersion": str(partial_hdr.get("schemaVersion") or "1.0"),
                            "projectName": str(partial_hdr.get("projectName") or bundle_name or "Bundle"),
                            "generatedBy": str(partial_hdr.get("generatedBy") or "Analyzer"),
                            "generatedAt": str(partial_hdr.get("generatedAt") or ""),
                            "totalParts": int(partial_hdr.get("totalParts") or initial_total_parts or 0),
                            "totalProjectFiles": int(partial_hdr.get("totalProjectFiles") or 0),
                            "totalSize": str(partial_hdr.get("totalSize") or ""),
                            "totalSizeBytes": int(partial_hdr.get("totalSizeBytes") or 0),
                            "totalPartFileBytes": int(partial_hdr.get("totalPartFileBytes") or 0),
                            "totalLines": int(partial_hdr.get("totalLines") or 0),
                            "totalChars": int(partial_hdr.get("totalChars") or 0),
                            "parts": [],
                        }
                        partial_audit = validate_bundle_map_integrity(
                            partial_schema,
                            ocr_map_lines=all_ocr_map_lines,
                            map_frames=all_map_frames,
                            map_start_line=map_start_line,
                            map_end_line=map_end_line or map_eof_total_lines,
                            stop_gate_triggered=stop_gate_triggered,
                        )
                        # Preserve authoritative capture-phase gap metrics when OCR was blocked before running
                        # (do NOT overwrite a real 2-line capture gap with 4,602 "missing" lines from empty OCR!).
                        if ocr_blocked_by_gaps and not all_ocr_map_lines and capture_gap_ranges:
                            eff_gap_cnt_snap = capture_gap_count or len(capture_gap_ranges)
                            eff_miss_cnt_snap = capture_missing_lines or sum((hi - lo + 1) for lo, hi in capture_gap_ranges)
                            eff_eof_snap = max(map_eof_total_lines, map_end_line, 1)
                            eff_cov_snap = round(100.0 * max(0, eff_eof_snap - eff_miss_cnt_snap) / eff_eof_snap, 2)
                            partial_audit["gap_count"] = eff_gap_cnt_snap
                            partial_audit["missing_lines_count"] = eff_miss_cnt_snap
                            partial_audit["missing_line_ranges"] = list(capture_gap_ranges[:40])
                            partial_audit["coverage_pct"] = eff_cov_snap
                            for chk in partial_audit.get("checks") or []:
                                if isinstance(chk, dict) and chk.get("id") == "line_continuity":
                                    chk["passed"] = False
                                    chk["detail"] = (
                                        f"{eff_miss_cnt_snap:,} missing line(s) across {eff_gap_cnt_snap} capture gap(s) "
                                        f"({eff_cov_snap:.1f}% frame coverage; OCR blocked)"
                                    )
                        else:
                            eff_gap_cnt_snap = max(capture_gap_count, int((partial_audit or {}).get("gap_count") or 0))
                            eff_miss_cnt_snap = max(capture_missing_lines, int((partial_audit or {}).get("missing_lines_count") or 0))
                        maps_dir = get_bundle_maps_dir()
                        maps_dir.mkdir(parents=True, exist_ok=True)
                        snap_file = maps_dir / f"{re.sub(r'[^a-zA-Z0-9_.-]+', '_', bundle_id)}_map.json"
                        existing_valid_parts = False
                        if snap_file.exists():
                            try:
                                prev_snap = json.loads(snap_file.read_text(encoding="utf-8"))
                                if isinstance(prev_snap, dict) and isinstance(prev_snap.get("parts"), list) and len(prev_snap["parts"]) > 0:
                                    existing_valid_parts = True
                            except Exception:
                                pass
                        if not existing_valid_parts:
                            snap_file.write_text(
                                json.dumps(
                                    {
                                        "bundle_id": bundle_id,
                                        "bundle_name": str(partial_hdr.get("projectName") or bundle_name),
                                        "map_file_name": primary_map_file_name,
                                        "map_files": [primary_map_file_name],
                                        "captured_at": datetime.now().isoformat(),
                                        "parse_mode": resolved_parse_mode or ("blocked_by_gaps" if ocr_blocked_by_gaps else "partial_capture_error"),
                                        "ocr_lines_source": (
                                            "blocked_by_gaps"
                                            if (ocr_blocked_by_gaps and not all_ocr_map_lines)
                                            else (ocr_lines_source if ocr_lines_source != "none" else "captured_ocr")
                                        ),
                                        "map_frames_captured": max(total_map_frames_captured, len(all_map_frames)),
                                        "gap_count": eff_gap_cnt_snap,
                                        "capture_gap_count": eff_gap_cnt_snap,
                                        "missing_lines_count": eff_miss_cnt_snap,
                                        "gap_ranges": capture_gap_ranges[:40] or list((partial_audit or {}).get("missing_line_ranges") or []),
                                        "reposition_count": reposition_count,
                                        "surgical_fills_count": surgical_fills_count,
                                        "pre_ocr_gate_passed": bool(pre_ocr_gate_passed and not ocr_blocked_by_gaps),
                                        "ocr_blocked_by_gaps": bool(ocr_blocked_by_gaps),
                                        "map_size_bytes": len(partial_stitched.encode("utf-8")) if partial_stitched else 0,
                                        "map_start_line": map_start_line,
                                        "map_end_line": map_end_line,
                                        "map_eof_total_lines": map_eof_total_lines or map_end_line,
                                        "stop_gate_triggered": stop_gate_triggered,
                                        "stop_gate_reason": stop_gate_reason or "parse_failed",
                                        "total_parts": int(partial_schema["totalParts"]),
                                        "total_project_files": int(partial_schema["totalProjectFiles"]),
                                        "total_size_bytes": int(partial_schema["totalSizeBytes"]),
                                        "total_lines": int(partial_schema["totalLines"]),
                                        "total_chars": int(partial_schema["totalChars"]),
                                        "map_frames": all_map_frames,
                                        "ocr_map_lines": all_ocr_map_lines,
                                        "stitched_markdown": partial_stitched,
                                        "raw_schema": partial_schema,
                                        "parts": [],
                                        "audit": partial_audit,
                                    },
                                    indent=2,
                                ),
                                encoding="utf-8",
                            )
                            invalidate_bundle_map_summaries_cache()
                    except Exception:
                        pass

                dur_ms = max(1, int((time.perf_counter() - t_start) * 1000))
                eff_gap_cnt = max(capture_gap_count, int((partial_audit or {}).get("gap_count") or 0))
                eff_miss_cnt = max(capture_missing_lines, int((partial_audit or {}).get("missing_lines_count") or 0))
                err_msg = (
                    f"Pre-OCR 0-Gap Gate BLOCKED OCR for '{primary_map_file_name}': "
                    f"{eff_gap_cnt} gap(s) ({eff_miss_cnt:,} missing line(s)) detected — gap count must be 0 before OCR parsing."
                    if ocr_blocked_by_gaps
                    else (
                        last_open_failure_msg
                        if last_open_failure_msg
                        else (
                            f"Could not parse consolidated bundle map '{primary_map_file_name}' "
                            f"(0 parts extracted; verify [project name]_map.md exists and contains <!-- CODESCAN_MAP_START/END -->)"
                        )
                    )
                )
                pms_node.update({
                    "status": "error",
                    "is_active": False,
                    "triggered": True,
                    "skipped": False,
                    "source": "bundle_map",
                    "map_file_name": primary_map_file_name,
                    "map_frames_captured": total_map_frames_captured,
                    "total_parts": initial_total_parts,
                    "verified_parts_count": 0,
                    "failed_parts_count": initial_total_parts,
                    "total_retries": total_retries,
                    "telemetry_insight": err_msg,
                    "error": err_msg,
                    "duration_ms": dur_ms,
                    "finished_at": datetime.now().strftime("%H:%M:%S"),
                    "audit": partial_audit,
                    "evaluator": {
                        "type": "part_metadata_scan",
                        "passed": False,
                        "expected": f"Capture & parse consolidated _map.md for bundle '{bundle_name}'",
                        "actual": err_msg,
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
                    status="error",
                    message=err_msg,
                    error=err_msg,
                    data={
                        "triggered": True,
                        "skipped": False,
                        "source": "bundle_map",
                        "map_file_name": primary_map_file_name,
                        "map_frames_captured": total_map_frames_captured,
                        "total_parts": initial_total_parts,
                        "verified_parts_count": 0,
                        "failed_parts_count": initial_total_parts,
                        "parts_metadata": [],
                        "actions": actions_log,
                    },
                )

            # Save consolidated parsed map snapshot alongside the active DB (`<db_dir>/bundle_maps/<bundle_id>_map.json`),
            # preserving captured `_map.md` frames, stitched OCR lines, and recreated `map.json` schema!
            raw_schema_single = (
                parsed_maps[0].get("schema") or parsed_maps[0].get("raw_schema")
                if len(parsed_maps) == 1 and isinstance(parsed_maps[0], dict)
                else None
            )
            recreated_map_json = build_recreated_map_json(
                project_name=bundle_name,
                parts=parsed_parts,
                generated_at=str(parsed_maps[0].get("generated_at") or datetime.now().isoformat()) if parsed_maps else datetime.now().isoformat(),
                raw_schema=raw_schema_single if isinstance(raw_schema_single, dict) else None,
            )
            stitched_markdown = (
                "\n\n".join(stitched_markdown_chunks).strip()
                if stitched_markdown_chunks
                else render_stitched_map_markdown(recreated_map_json, project_name=bundle_name)
            )
            if not all_ocr_map_lines and stitched_markdown:
                all_ocr_map_lines = [
                    {"line_number": i, "text": ln, "confidence": 1.0, "frame_id": "", "page_index": 0}
                    for i, ln in enumerate(stitched_markdown.splitlines(), start=1)
                ]
                if ocr_lines_source == "none":
                    ocr_lines_source = "schema_rendered"
            map_size_bytes = len(stitched_markdown.encode("utf-8")) if stitched_markdown else 0
            eff_parse_mode = resolved_parse_mode or str((parsed_maps[0].get("parse_mode") if parsed_maps else "") or "strict_json")

            # Compute mathematical integrity audit report on recreated map.json & stitched lines
            audit_report: Optional[Dict[str, Any]] = None
            try:
                from services.map_ocr_engine import validate_bundle_map_integrity, evaluate_map_integrity_gate
                audit_report = validate_bundle_map_integrity(
                    recreated_map_json,
                    ocr_map_lines=all_ocr_map_lines,
                    map_frames=all_map_frames,
                    map_start_line=map_start_line,
                    map_end_line=map_end_line,
                    stop_gate_triggered=stop_gate_triggered,
                )
            except Exception:
                audit_report = None
                evaluate_map_integrity_gate = None
            if (
                reused_parsed_map_json
                and isinstance(reused_audit_report, dict)
                and (
                    audit_report is None
                    or (bool(reused_audit_report.get("passed")) and not bool(audit_report.get("passed")))
                )
            ):
                audit_report = dict(reused_audit_report)

            # Derive canonical bundle identity from parsed `_map.md` JSON contents when present (e.g. prompts_map.md -> projectName)
            json_proj_name = str(merged_map.get("project_name") or "").strip()
            if json_proj_name and (bundle_name.lower() in ("", "bundle") or strict_new_project):
                if not primary_map_file_name or _map_matches_bundle_identity(primary_map_file_name, f"bundle_{re.sub(r'[^a-z0-9]+', '_', json_proj_name.lower()).strip('_')}", json_proj_name):
                    bundle_name = json_proj_name
                    bundle_slug = re.sub(r"[^a-z0-9]+", "_", bundle_name.lower()).strip("_") or "bundle"
                    bundle_id = f"bundle_{bundle_slug}"

            _check_not_cancelled_or_deleted(primary_map_file_name)
            if primary_map_file_name and not _map_matches_bundle_identity(primary_map_file_name, bundle_id, bundle_name):
                raise asyncio.CancelledError(
                    f"Blocked cross-bundle map overwrite: '{primary_map_file_name}' does not match target bundle '{bundle_id}'"
                )

            map_snapshot_path = ""
            snap_decl_total_parts = max(
                int(merged_map.get("total_parts") or 0),
                int((recreated_map_json or {}).get("totalParts") or 0),
                len(parsed_parts),
            )
            snap_decl_total_files = max(
                int(merged_map.get("total_project_files") or 0),
                int((recreated_map_json or {}).get("totalProjectFiles") or 0),
            )
            snap_decl_total_bytes = max(
                int(merged_map.get("total_size_bytes") or 0),
                int((recreated_map_json or {}).get("totalSizeBytes") or 0),
            )
            snap_decl_total_lines = max(
                int(merged_map.get("total_lines") or 0),
                int((recreated_map_json or {}).get("totalLines") or 0),
            )
            snap_decl_total_chars = max(
                int(merged_map.get("total_chars") or 0),
                int((recreated_map_json or {}).get("totalChars") or 0),
            )
            try:
                maps_dir = get_bundle_maps_dir()
                maps_dir.mkdir(parents=True, exist_ok=True)
                snap_file = maps_dir / f"{re.sub(r'[^a-zA-Z0-9_.-]+', '_', bundle_id)}_map.json"
                snap_payload = {
                    "bundle_id": bundle_id,
                    "bundle_name": bundle_name,
                    "map_file_name": primary_map_file_name,
                    "map_files": list(merged_map.get("map_files") or [primary_map_file_name]),
                    "captured_at": (reused_captured_at if (reused_parsed_map_json and reused_captured_at) else datetime.now().isoformat()),
                    "parse_mode": eff_parse_mode,
                    "ocr_lines_source": ocr_lines_source,
                    "map_frames_captured": max(total_map_frames_captured, len(all_map_frames)),
                    "frames_deduplicated": True,
                    "duplicates_skipped": duplicates_skipped,
                    "gap_count": int((audit_report or {}).get("gap_count") or capture_gap_count),
                    "capture_gap_count": capture_gap_count,
                    "missing_lines_count": int((audit_report or {}).get("missing_lines_count") or capture_missing_lines),
                    "gap_ranges": list((audit_report or {}).get("missing_line_ranges") or capture_gap_ranges)[:40],
                    "reposition_count": reposition_count,
                    "surgical_fills_count": surgical_fills_count,
                    "pre_ocr_gate_passed": bool(pre_ocr_gate_passed and int((audit_report or {}).get("gap_count") or capture_gap_count) == 0),
                    "ocr_blocked_by_gaps": False,
                    "map_eof_total_lines": map_eof_total_lines or map_end_line,
                    "offline_overlay_detected": offline_overlay_detected,
                    "eof_probe_method": eof_probe_method,
                    "map_size_bytes": map_size_bytes,
                    "map_start_line": map_start_line,
                    "map_end_line": map_end_line,
                    "stop_gate_triggered": stop_gate_triggered,
                    "stop_gate_reason": stop_gate_reason,
                    "total_parts": snap_decl_total_parts,
                    "total_project_files": snap_decl_total_files,
                    "total_size_kb": round(snap_decl_total_bytes / 1024.0, 2) if snap_decl_total_bytes > 0 else float(merged_map.get("total_size_kb") or 0.0),
                    "total_size_bytes": snap_decl_total_bytes,
                    "total_lines": snap_decl_total_lines,
                    "total_chars": snap_decl_total_chars,
                    "map_frames": all_map_frames,
                    "ocr_map_lines": all_ocr_map_lines,
                    "stitched_markdown": stitched_markdown,
                    "raw_schema": recreated_map_json,
                    "parts": parsed_parts,
                    "audit": audit_report,
                }
                snap_file.write_text(json.dumps(snap_payload, indent=2), encoding="utf-8")
                snapshot_persisted_this_run = True
                # Immediately clear `live_capturing` right after persisting the parsed `<bundle_id>_map.json`
                # snapshot so UI map artifact polls never get `recreated_map_json = {}` during post-OCR DB hydration!
                cur_bms_post_snap = state.multipart_bundle_state.get("bundle_map_summary")
                if isinstance(cur_bms_post_snap, dict):
                    cur_bms_post_snap["live_capturing"] = False
                    cur_bms_post_snap["parse_mode"] = eff_parse_mode
                    cur_bms_post_snap["stitched_lines_count"] = len(all_ocr_map_lines)
                    cur_bms_post_snap["total_parts"] = snap_decl_total_parts
                    cur_bms_post_snap["total_project_files"] = snap_decl_total_files
                    cur_bms_post_snap["total_lines"] = snap_decl_total_lines
                    cur_bms_post_snap["total_bundle_lines"] = snap_decl_total_lines
                try:
                    from services.bundle_map_parser import invalidate_bundle_map_summaries_cache
                    invalidate_bundle_map_summaries_cache()
                except Exception:
                    pass
                map_snapshot_path = str(snap_file)
                if map_size_bytes <= 0:
                    map_size_bytes = snap_file.stat().st_size
            except Exception as snap_err:
                actions_log.append(f"[Bundle Map] Snapshot save note: {snap_err}")
                cur_bms_post_err = state.multipart_bundle_state.get("bundle_map_summary")
                if isinstance(cur_bms_post_err, dict) and cur_bms_post_err.get("live_capturing"):
                    cur_bms_post_err["live_capturing"] = False

            # Merge parsed map parts with folder-discovered predetermined_parts (preserving tap_coords / status)
            total_parts = max(snap_decl_total_parts, len(parsed_parts), 1)
            folder_by_fn = {
                str(p.get("file_name") or "").strip().lower(): p
                for p in existing_pred
                if p.get("file_name")
            }
            folder_by_pno = {int(p.get("part_number") or 0): p for p in existing_pred if int(p.get("part_number") or 0) > 0}

            hydrated_parts: List[Dict[str, Any]] = []
            for mp_pt in parsed_parts:
                pno = int(mp_pt.get("part_number") or (len(hydrated_parts) + 1))
                folder_fallback_fn = str((folder_by_pno.get(pno) or {}).get("file_name") or "").strip()
                p_fn = str(
                    mp_pt.get("file_name")
                    or folder_fallback_fn
                    or (f"{bundle_name}.md" if total_parts <= 1 else f"{bundle_name}_part{pno}.md")
                )
                base_folder_pt = dict(folder_by_fn.get(p_fn.lower()) or folder_by_pno.get(pno) or {})
                merged_pt = {
                    **base_folder_pt,
                    **mp_pt,
                    "part_number": pno,
                    "total_parts": total_parts,
                    "part_label": f"{pno} of {total_parts}",
                    "scope_label": f"MD {pno} / {total_parts}",
                    "file_name": p_fn,
                    "base_prefix": bundle_name,
                    "source": "bundle_map",
                    "map_file_name": str(mp_pt.get("map_file_name") or primary_map_file_name),
                    "map_frames_captured": total_map_frames_captured,
                    "stop_gate_triggered": stop_gate_triggered,
                    "stop_gate_reason": stop_gate_reason,
                    "header_verified": True,
                    "metadata_complete": bool(mp_pt.get("metadata_complete", True)),
                    "metadata_status": "verified",
                    "attempts": 1,
                }
                hydrated_parts.append(merged_pt)
            hydrated_parts.sort(key=lambda r: int(r.get("part_number") or 0))

            # Create / update ALL part SQLite projects in ONE single pass (no per-part file opening!)
            category_folder = str(mp_state.get("category_folder") or payload.get("category_folder") or "")
            provisional_pid = str(state.multipart_bundle_state.pop("provisional_project_id", "") or "").strip()
            hydrated_part_pids: set[str] = set()
            for pt_item in hydrated_parts:
                pno = int(pt_item["part_number"])
                p_fn = str(pt_item["file_name"])
                pt_stack = str(pt_item.get("tech_stack_folder") or "").strip()
                pt_stack_pno = int(pt_item.get("stack_part_number") or pno)
                pt_stack_tot = int(pt_item.get("stack_total_parts") or total_parts)
                try:
                    part_proj_res = await state.activate_or_create_bundle_part_project(
                        part_number=pno,
                        file_name=p_fn,
                        bundle_id=bundle_id,
                        bundle_name=bundle_name,
                        total_parts=total_parts,
                        broadcast=False,
                        tech_stack_folder=pt_stack or None,
                        stack_part_number=pt_stack_pno if pt_stack else None,
                        stack_total_parts=pt_stack_tot if pt_stack else None,
                        category_folder=category_folder or None,
                        protected_project_ids=list(protected_pids),
                    )
                    part_pid = str(
                        (part_proj_res or {}).get("project_id")
                        or ((part_proj_res or {}).get("project") or {}).get("id")
                        or ""
                    )
                    if strict_new_project and part_pid and part_pid in protected_pids:
                        # Extra safety: if protected project belongs to a different bundle, refuse to overwrite it!
                        prot_proj = db.get_project(part_pid) or {}
                        prot_ref = prot_proj.get("bundle_id") or prot_proj.get("bundle_name") or prot_proj.get("name") or ""
                        if prot_ref and not state._identifiers_match_same_bundle(prot_ref, bundle_name or bundle_id):
                            actions_log.append(f"[Bundle Map] Blocked write to protected unrelated project '{part_pid}'")
                            continue
                    pt_item["project_id"] = part_pid
                    if part_pid:
                        hydrated_part_pids.add(part_pid)
                        db.update_project_part_header_details(part_pid, pt_item, update_target_lines=True)
                except Exception as db_err:
                    actions_log.append(f"[Bundle Map] Part {pno} DB persist note: {db_err}")

            # Persist normalized `_map.md` JSON schema into the active session's dynamic database
            # (`bundle_maps`, `map_parts`, `map_files`) so capture, swarm verification, and
            # markdown reproduction are driven directly from the dynamic DB!
            try:
                from services.map_driven_workflow_service import persist_bundle_map_to_session_db
                part_pid_map = {
                    int(pt.get("part_number") or 0): str(pt.get("project_id") or "")
                    for pt in hydrated_parts
                    if int(pt.get("part_number") or 0) > 0 and pt.get("project_id")
                }
                persist_bundle_map_to_session_db(
                    bundle_id=bundle_id,
                    raw_schema=recreated_map_json,
                    map_file_name=primary_map_file_name,
                    part_project_ids=part_pid_map,
                )
            except Exception as map_db_err:
                actions_log.append(f"[Bundle Map] Dynamic session DB ingest note: {map_db_err}")

            # Clean up an orphaned empty provisional project ONLY if JSON refined bundle_id/parts away from it
            if (
                provisional_pid
                and provisional_pid not in hydrated_part_pids
                and provisional_pid not in protected_pids
            ):
                try:
                    prov_row = db.get_project(provisional_pid)
                    if (
                        prov_row
                        and int(prov_row.get("frame_count") or 0) == 0
                        and int(prov_row.get("line_count") or 0) == 0
                    ):
                        db.delete_project(provisional_pid)
                except Exception:
                    pass

            # Compute authoritative bundle totals & evaluate the HARD 100% `_map.md` INTEGRITY GATE
            # BEFORE chaining 0c -> 0d so that passing maps immediately run `master_registry_service`
            # diffing and auto-skip unchanged 100%-confirmed master files before `codescan_index_updated`!
            sum_files = sum(int(p.get("files_in_part") or 0) for p in hydrated_parts)
            resolved_proj_files = max(snap_decl_total_files, sum_files)
            sum_size_bytes_parts = sum(int(p.get("part_size_bytes") or 0) for p in hydrated_parts)
            sum_size_bytes = max(snap_decl_total_bytes, sum_size_bytes_parts)
            sum_size_kb = (
                round(sum_size_bytes / 1024.0, 2)
                if sum_size_bytes > 0
                else round(sum(float(p.get("part_size_kb") or 0.0) for p in hydrated_parts), 2)
            )
            sum_lines_parts = sum(int(p.get("declared_lines") or 0) for p in hydrated_parts)
            sum_lines = max(snap_decl_total_lines, sum_lines_parts)
            sum_chars_parts = sum(int(p.get("declared_chars") or 0) for p in hydrated_parts)
            sum_chars = max(snap_decl_total_chars, sum_chars_parts)
            verified_cnt = sum(1 for p in hydrated_parts if p.get("header_verified"))
            failed_cnt = max(0, total_parts - verified_cnt)

            final_gap_cnt = int((audit_report or {}).get("gap_count") or capture_gap_count)
            final_miss_cnt = int((audit_report or {}).get("missing_lines_count") or capture_missing_lines)
            final_gap_ranges = list((audit_report or {}).get("missing_line_ranges") or capture_gap_ranges)[:40]
            final_gate_passed = bool(pre_ocr_gate_passed and final_gap_cnt == 0)

            if eff_parse_mode == "schema_direct":
                map_integrity_gate = {
                    "passed": bool(verified_cnt > 0 and failed_cnt == 0),
                    "reason": "",
                    "reasons": [],
                }
            elif evaluate_map_integrity_gate is not None:
                map_integrity_gate = evaluate_map_integrity_gate(
                    audit_report,
                    gap_count=final_gap_cnt,
                    missing_lines_count=final_miss_cnt,
                    pre_ocr_gate_passed=final_gate_passed,
                    ocr_blocked_by_gaps=bool(ocr_blocked_by_gaps),
                    stop_gate_triggered=bool(stop_gate_triggered),
                    parse_mode=eff_parse_mode,
                    verified_parts_count=verified_cnt,
                    total_parts=total_parts,
                    map_file_name=primary_map_file_name,
                )
            else:
                map_integrity_gate = {
                    "passed": bool(verified_cnt > 0 and failed_cnt == 0 and final_gate_passed and stop_gate_triggered),
                    "reason": "",
                    "reasons": [],
                }
            map_integrity_passed = bool(map_integrity_gate.get("passed"))

            # Immediately diff parsed `_map.md` (`map.json`) against the persistent master file registry
            # whenever G1 passes the 100% map integrity gate!
            master_diff_summary: Dict[str, Any] = {
                "unchanged_skipped": 0,
                "modified": 0,
                "new": resolved_proj_files,
                "unconfirmed_master": 0,
                "total_files": resolved_proj_files,
                "estimated_lines_saved": 0,
                "estimated_bytes_saved": 0,
                "platform_project_ids": [],
                "per_part": {},
            }
            if map_integrity_passed:
                try:
                    from services import master_registry_service
                    diff_res = master_registry_service.ingest_map_scan_and_classify(
                        bundle_id=bundle_id,
                        bundle_name=bundle_name,
                        map_file_name=primary_map_file_name,
                        hydrated_parts=hydrated_parts,
                        raw_schema=recreated_map_json,
                        map_end_line=map_end_line,
                        map_frames_captured=max(total_map_frames_captured, len(all_map_frames)),
                        persist_to_sqlite=True,
                        sync_state=True,
                    )
                    if isinstance(diff_res, dict) and isinstance(diff_res.get("master_diff_summary"), dict):
                        master_diff_summary = diff_res["master_diff_summary"]
                    actions_log.append(
                        f"[Master Registry] Diffed {master_diff_summary.get('total_files', 0)} file(s): "
                        f"{master_diff_summary.get('unchanged_skipped', 0)} unchanged auto-skipped "
                        f"(~{master_diff_summary.get('estimated_lines_saved', 0):,} lines saved), "
                        f"{master_diff_summary.get('modified', 0)} modified, "
                        f"{master_diff_summary.get('new', 0)} new"
                    )
                    # Refresh on-disk snapshot with classified parts & master_diff_summary
                    if map_snapshot_path and Path(map_snapshot_path).exists():
                        try:
                            snap_cur = json.loads(Path(map_snapshot_path).read_text(encoding="utf-8"))
                            if isinstance(snap_cur, dict):
                                snap_cur["parts"] = hydrated_parts
                                snap_cur["master_diff_summary"] = master_diff_summary
                                Path(map_snapshot_path).write_text(json.dumps(snap_cur, indent=2), encoding="utf-8")
                                from services.bundle_map_parser import invalidate_bundle_map_summaries_cache
                                invalidate_bundle_map_summaries_cache()
                        except Exception:
                            pass
                except Exception as mr_err:
                    actions_log.append(f"[Master Registry] Map diff note: {mr_err}")

            # Sync multipart_bundle_state BEFORE chaining 0c -> 0d so live WS events have full context
            available_parts = [int(p["part_number"]) for p in hydrated_parts]
            target_part = current_part if current_part in available_parts else available_parts[0]
            target_entry = next((p for p in hydrated_parts if int(p["part_number"]) == target_part), hydrated_parts[0])
            target_fn = str(target_entry.get("file_name") or (f"{bundle_name}.md" if total_parts <= 1 else f"{bundle_name}_part{target_part}.md"))
            tech_stack_folders = list(merged_map.get("tech_stack_folders") or [])
            if not tech_stack_folders:
                for p in hydrated_parts:
                    st = str(p.get("tech_stack_folder") or "").strip()
                    if st and st not in tech_stack_folders:
                        tech_stack_folders.append(st)

            state.multipart_bundle_state.update({
                "is_multipart": bool(total_parts > 1 or len(hydrated_parts) > 1),
                "bundle_id": bundle_id,
                "base_prefix": bundle_name,
                "folder_name": mp_state.get("folder_name") or bundle_name,
                "map_file_name": primary_map_file_name,
                "map_file": discovered_maps[0] if discovered_maps else {"file_name": primary_map_file_name, "is_map_file": True},
                "map_files": discovered_maps or [{"file_name": mfn, "is_map_file": True} for mfn in (merged_map.get("map_files") or [primary_map_file_name])],
                "bundle_map_schema": merged_map,
                "master_diff_summary": master_diff_summary,
                "tech_stack_folders": tech_stack_folders,
                "active_tech_stack_folder": str(target_entry.get("tech_stack_folder") or ""),
                "current_part": target_part,
                "total_parts": total_parts,
                "available_parts": available_parts,
                "predetermined_parts": hydrated_parts,
                "active_file_name": target_fn,
                "next_part_number": (target_part + 1) if (target_part + 1) in available_parts else None,
                "next_file_name": next(
                    (p["file_name"] for p in hydrated_parts if int(p["part_number"]) == target_part + 1),
                    None,
                ),
            })

            # ── SINGLE-PASS CHAIN INTO NODE 0c (Map Directory Structure) ─────
            from dag_nodes.part_directory_structure_node import PartDirectoryStructureNode
            from dag_nodes.part_codescan_index_node import PartCodescanIndexNode
            dir_struct_node_runner = PartDirectoryStructureNode()
            codescan_idx_node_runner = PartCodescanIndexNode()

            if state.is_edge_connected("part_metadata_scan", "part_directory_structure"):
                pms_node["is_active"] = False
                ds_node_state.update({
                    "status": "active",
                    "is_active": True,
                    "source": "bundle_map",
                    "map_file_name": primary_map_file_name,
                    "telemetry_insight": f"Hydrating nested directoryStructure for all {len(hydrated_parts)} part(s) from '{primary_map_file_name}'...",
                })
                state.dag_state["current_active_node"] = "part_directory_structure"
                if isinstance(mfc_grp, dict):
                    mfc_grp["progress"] = {
                        "percent": 82,
                        "stage": f"[0c Map Dir Tree] Hydrating {len(hydrated_parts)} part(s) from '{primary_map_file_name}'...",
                        "current": len(hydrated_parts),
                        "total": len(hydrated_parts),
                        "status": "running",
                    }
                try:
                    await state.ws_manager.broadcast({
                        "type": "dag_updated",
                        "dag": state.dag_state,
                        "node_id": "part_directory_structure",
                    })
                except Exception:
                    pass

                bb_0c = DagBlackboard(
                    active_serial=serial,
                    display_id=disp_id,
                    project_id=str(target_entry.get("project_id") or ""),
                    payload={
                        "bundle_id": bundle_id,
                        "total_parts": total_parts,
                        "map_file_name": primary_map_file_name,
                        "reset_parts_list": True,
                        "parts_directory_structures": [
                            {
                                "part_number": int(pt["part_number"]),
                                "total_parts": total_parts,
                                "file_name": pt["file_name"],
                                "bundle_id": bundle_id,
                                "project_id": str(pt.get("project_id") or ""),
                                "part_header": pt,
                                "files_in_part": int(pt.get("files_in_part") or 0),
                                "directory_structure": dict(pt.get("directory_structure") or {}),
                                "map_file_name": str(pt.get("map_file_name") or primary_map_file_name),
                            }
                            for pt in hydrated_parts
                        ],
                    },
                )
                res_0c = await dir_struct_node_runner.run(bb_0c)
                if res_0c and isinstance(res_0c.data, dict):
                    rows_0c_by_pno = {
                        int(r.get("part_number") or 0): r
                        for r in (res_0c.data.get("parts_directory_structure") or [])
                        if isinstance(r, dict)
                    }
                    for pt in hydrated_parts:
                        r0c = rows_0c_by_pno.get(int(pt["part_number"]))
                        if r0c:
                            pt["directory_structure_file_count"] = int(r0c.get("dir_file_count") or 0)
                            pt["directory_structure_file_ranges"] = list(r0c.get("file_ranges") or [])

            # ── SINGLE-PASS CHAIN INTO NODE 0d (Map CODESCAN_INDEX & Validation) ──
            if state.is_edge_connected("part_directory_structure", "part_codescan_index"):
                idx_node_state.update({
                    "status": "active",
                    "is_active": True,
                    "source": "bundle_map",
                    "map_file_name": primary_map_file_name,
                    "telemetry_insight": f"Hydrating & validating nested code_scan_index for all {len(hydrated_parts)} part(s)...",
                })
                state.dag_state["current_active_node"] = "part_codescan_index"
                if isinstance(mfc_grp, dict):
                    mfc_grp["progress"] = {
                        "percent": 92,
                        "stage": f"[0d Map Index] Correlating {len(hydrated_parts)} part(s) from '{primary_map_file_name}'...",
                        "current": len(hydrated_parts),
                        "total": len(hydrated_parts),
                        "status": "running",
                    }
                try:
                    await state.ws_manager.broadcast({
                        "type": "dag_updated",
                        "dag": state.dag_state,
                        "node_id": "part_codescan_index",
                    })
                except Exception:
                    pass

                bb_0d = DagBlackboard(
                    active_serial=serial,
                    display_id=disp_id,
                    project_id=str(target_entry.get("project_id") or ""),
                    payload={
                        "bundle_id": bundle_id,
                        "bundle_name": bundle_name,
                        "total_parts": total_parts,
                        "map_file_name": primary_map_file_name,
                        "map_frames_captured": total_map_frames_captured,
                        "map_start_line": map_start_line,
                        "map_end_line": map_end_line,
                        "stop_gate_triggered": stop_gate_triggered,
                        "stop_gate_reason": stop_gate_reason,
                        "master_diff_summary": master_diff_summary,
                        "reset_parts_list": True,
                        "parts_codescan_indexes": [
                            {
                                "part_number": int(pt["part_number"]),
                                "total_parts": total_parts,
                                "file_name": pt["file_name"],
                                "bundle_id": bundle_id,
                                "project_id": str(pt.get("project_id") or ""),
                                "part_header": pt,
                                "directory_structure": dict(pt.get("directory_structure") or {}),
                                "codescan_index": list(pt.get("codescan_index") or []),
                                "master_diff_summary": pt.get("master_diff_summary") or master_diff_summary,
                                "map_file_name": str(pt.get("map_file_name") or primary_map_file_name),
                                "map_frames_captured": total_map_frames_captured,
                                "map_start_line": map_start_line,
                                "map_end_line": map_end_line,
                                "stop_gate_triggered": stop_gate_triggered,
                                "stop_gate_reason": stop_gate_reason,
                            }
                            for pt in hydrated_parts
                        ],
                    },
                )
                res_0d = await codescan_idx_node_runner.run(bb_0d)
                if res_0d and isinstance(res_0d.data, dict):
                    rows_0d_by_pno = {
                        int(r.get("part_number") or 0): r
                        for r in (res_0d.data.get("parts_index_summary") or [])
                        if isinstance(r, dict)
                    }
                    for pt in hydrated_parts:
                        r0d = rows_0d_by_pno.get(int(pt["part_number"]))
                        if r0d:
                            pt["codescan_index"] = list(r0d.get("entries") or pt.get("codescan_index") or [])
                            pt["codescan_index_complete"] = bool(r0d.get("codescan_index_complete"))
                            pt["codescan_index_checked"] = True
                            pt["p0_verification"] = dict(r0d.get("p0_verification") or {})
                            pt["correlation_status"] = str(r0d.get("correlation_status") or "")
                            pt["correlation_summary"] = str(r0d.get("correlation_summary") or "")

            pos_node_state.update({
                "status": "completed" if final_gate_passed else "warning",
                "is_active": False,
                "map_file_name": primary_map_file_name,
                "pages_verified": max(total_map_frames_captured, len(all_map_frames)),
                "eof_line": map_eof_total_lines or map_end_line,
                "gap_count": final_gap_cnt,
                "missing_lines_count": final_miss_cnt,
                "gap_ranges": final_gap_ranges,
                "reposition_count": reposition_count,
                "surgical_fills_count": surgical_fills_count,
                "coverage_pct": float((audit_report or {}).get("coverage_pct") or (100.0 if final_gate_passed else 0.0)),
                "pre_ocr_gate_passed": final_gate_passed,
                "error": None if final_gate_passed else f"{final_gap_cnt} gap(s) ({final_miss_cnt} missing lines)",
                "telemetry_insight": (
                    f"0-Gap Gate PASSED ✔ ({max(total_map_frames_captured, len(all_map_frames))} frames, 0 gaps"
                    f"{f', {reposition_count} repositions' if reposition_count else ''})"
                    if final_gate_passed
                    else f"{final_gap_cnt} gap(s) ({final_miss_cnt} missing lines)"
                ),
                "finished_at": datetime.now().strftime("%H:%M:%S"),
            })

            bundle_map_summary = {
                "bundle_id": bundle_id,
                "bundle_name": bundle_name,
                "map_file_name": primary_map_file_name,
                "map_files": list(merged_map.get("map_files") or [primary_map_file_name]),
                "map_snapshot_file": Path(map_snapshot_path).name if map_snapshot_path else "",
                "map_size_bytes": map_size_bytes,
                "map_size_kb": round(map_size_bytes / 1024.0, 1) if map_size_bytes > 0 else 0.0,
                "map_frames_captured": max(total_map_frames_captured, len(all_map_frames)),
                "stitched_lines_count": len(all_ocr_map_lines),
                "map_start_line": map_start_line,
                "map_end_line": map_end_line,
                "map_eof_total_lines": map_eof_total_lines or map_end_line,
                "offline_overlay_detected": offline_overlay_detected,
                "eof_probe_method": eof_probe_method,
                "duplicates_skipped": duplicates_skipped,
                "gap_count": final_gap_cnt,
                "capture_gap_count": capture_gap_count,
                "missing_lines_count": final_miss_cnt,
                "gap_ranges": final_gap_ranges,
                "reposition_count": reposition_count,
                "surgical_fills_count": surgical_fills_count,
                "pre_ocr_gate_passed": final_gate_passed,
                "ocr_blocked_by_gaps": False,
                "stop_gate_triggered": stop_gate_triggered,
                "stop_gate_reason": stop_gate_reason,
                "parse_mode": eff_parse_mode,
                "ocr_lines_source": ocr_lines_source,
                "live_capturing": False,
                "total_parts": total_parts,
                "verified_parts_count": verified_cnt,
                "failed_parts_count": failed_cnt,
                "total_project_files": resolved_proj_files,
                "total_bundle_size_kb": sum_size_kb,
                "total_bundle_size_bytes": sum_size_bytes,
                "total_size_bytes": sum_size_bytes,
                "total_lines": sum_lines,
                "total_bundle_lines": sum_lines,
                "total_chars": sum_chars,
                "total_bundle_chars": sum_chars,
                "total_retries": total_retries,
                "audit": audit_report,
                "map_integrity_passed": map_integrity_passed,
                "map_integrity_gate": map_integrity_gate,
                "master_diff_summary": master_diff_summary,
                "reused_parsed_map_json": reused_parsed_map_json,
                "image_capture_skipped": reused_parsed_map_json,
                "captured_at": (reused_captured_at if (reused_parsed_map_json and reused_captured_at) else datetime.now().isoformat()),
            }

            bundle_totals = {
                "is_multipart": bool(total_parts > 1 or len(hydrated_parts) > 1),
                "source": "bundle_map",
                "map_file_name": primary_map_file_name,
                "map_files": list(merged_map.get("map_files") or [primary_map_file_name]),
                "map_snapshot_file": Path(map_snapshot_path).name if map_snapshot_path else "",
                "map_size_bytes": map_size_bytes,
                "map_size_kb": round(map_size_bytes / 1024.0, 1) if map_size_bytes > 0 else 0.0,
                "map_frames_captured": max(total_map_frames_captured, len(all_map_frames)),
                "stitched_lines_count": len(all_ocr_map_lines),
                "parse_mode": eff_parse_mode,
                "stop_gate_triggered": stop_gate_triggered,
                "map_start_line": map_start_line,
                "map_end_line": map_end_line,
                "bundle_id": bundle_id,
                "bundle_name": bundle_name,
                "total_parts": total_parts,
                "total_project_files": resolved_proj_files,
                "sum_files_across_parts": sum_files,
                "total_bundle_size_kb": sum_size_kb,
                "total_bundle_size_bytes": sum_size_bytes,
                "total_lines": sum_lines,
                "total_bundle_lines": sum_lines,
                "total_chars": sum_chars,
                "total_bundle_chars": sum_chars,
                "verified_headers_count": verified_cnt,
                "all_parts_headers_read": bool(verified_cnt >= total_parts and total_parts > 0),
                "master_diff_summary": master_diff_summary,
                "parts": hydrated_parts,
            }

            state.multipart_bundle_state.update({
                "bundle_totals": bundle_totals,
                "bundle_map_summary": bundle_map_summary,
                "master_diff_summary": master_diff_summary,
                "predetermined_parts": hydrated_parts,
            })
            state.latest_telemetry["master_diff_summary"] = master_diff_summary

            # Re-activate target_part (e.g. Part 1) as the active SQLite project & sync live telemetry/trace drivers
            try:
                tgt_stack = str(target_entry.get("tech_stack_folder") or "").strip() or None
                tgt_stack_pno = int(target_entry.get("stack_part_number") or 0) or None
                tgt_stack_tot = int(target_entry.get("stack_total_parts") or 0) or None
                act_res = await state.activate_or_create_bundle_part_project(
                    part_number=target_part,
                    file_name=target_fn,
                    bundle_id=bundle_id,
                    bundle_name=bundle_name,
                    total_parts=total_parts,
                    broadcast=True,
                    tech_stack_folder=tgt_stack,
                    stack_part_number=tgt_stack_pno if tgt_stack else None,
                    stack_total_parts=tgt_stack_tot if tgt_stack else None,
                    category_folder=category_folder or None,
                )
                act_pid = str(
                    (act_res or {}).get("project_id")
                    or ((act_res or {}).get("project") or {}).get("id")
                    or target_entry.get("project_id")
                    or state.get_current_project_id()
                    or ""
                )
                exp_target_lines = int(target_entry.get("expected_markdown_lines") or target_entry.get("declared_lines") or 0)
                if exp_target_lines > 0:
                    state.latest_telemetry["target_total_lines"] = exp_target_lines
                state.update_bundle_metadata_driver_in_trace(bundle_totals, persist=False)
                state.update_part_metadata_driver_in_trace(target_entry, persist=True)
                state.refresh_codescan_hierarchy_telemetry(project_id=act_pid)
            except Exception as sync_err:
                actions_log.append(f"[Bundle Map] Target part re-activation note: {sync_err}")

            # Open the target split part (e.g. Part 1 `_part1.md`) in Teams editor ONLY when _map.md passed 100% gate!
            if reopen_target and not is_mock and map_integrity_passed:
                try:
                    tgt_stack = str(target_entry.get("tech_stack_folder") or "") or None
                    tgt_stack_pno = int(target_entry.get("stack_part_number") or 0) or None
                    reopen_res = await open_specific_bundle_part_in_teams(
                        serial=serial,
                        display_id=disp_id,
                        target_part_number=target_part,
                        target_file_name=target_fn,
                        base_prefix=bundle_name,
                        ensure_editor_ready=True,
                        tech_stack_folder=tgt_stack,
                        stack_part_number=tgt_stack_pno if tgt_stack else None,
                    )
                    actions_log.extend(reopen_res.get("actions", []))
                except Exception as open_err:
                    actions_log.append(f"[Bundle Map] Reopen target part note: {open_err}")

            sorted_report = [self._build_part_report_row(pt, total_parts) for pt in hydrated_parts]
            dur_ms = max(1, int((time.perf_counter() - t_start) * 1000))
            all_ok = bool(verified_cnt > 0 and failed_cnt == 0 and map_integrity_passed)
            mode_prefix = (
                f"Bundle Map Reused ({primary_map_file_name}, skipped image capture)"
                if reused_parsed_map_json
                else f"Bundle Map Capture ({primary_map_file_name})"
            )
            summary_msg = (
                f"{mode_prefix}: hydrated {verified_cnt}/{total_parts} part(s) "
                f"({resolved_proj_files:,} proj files, {sum_size_kb:,.1f} KB, "
                f"{sum_lines:,} lines, {sum_chars:,} chars"
                f"{f', {total_map_frames_captured} map frame(s)' if total_map_frames_captured else ''}"
                f"{f', {total_retries} retries' if total_retries else ''})"
                if all_ok
                else str(map_integrity_gate.get("reason") or "G1 _map.md failed 100% integrity gate")
            )
            gate_err = None if all_ok else summary_msg

            pms_node.update({
                "status": "completed" if all_ok else "error",
                "is_active": False,
                "triggered": True,
                "skipped": False,
                "reused_parsed_map_json": reused_parsed_map_json,
                "image_capture_skipped": reused_parsed_map_json,
                "source": "bundle_map",
                "map_file_name": primary_map_file_name,
                "map_snapshot_path": map_snapshot_path,
                "map_size_bytes": map_size_bytes,
                "map_size_kb": round(map_size_bytes / 1024.0, 1) if map_size_bytes > 0 else 0.0,
                "map_frames_captured": max(total_map_frames_captured, len(all_map_frames)),
                "stitched_lines_count": len(all_ocr_map_lines),
                "map_start_line": map_start_line,
                "map_end_line": map_end_line,
                "map_eof_total_lines": map_eof_total_lines or map_end_line,
                "offline_overlay_detected": offline_overlay_detected,
                "eof_probe_method": eof_probe_method,
                "duplicates_skipped": duplicates_skipped,
                "stop_gate_triggered": stop_gate_triggered,
                "stop_gate_reason": stop_gate_reason,
                "parse_mode": eff_parse_mode,
                "audit": audit_report,
                "map_integrity_passed": map_integrity_passed,
                "map_integrity_gate": map_integrity_gate,
                "master_diff_summary": master_diff_summary,
                "bundle_map_summary": bundle_map_summary,
                "current_scanning_part": target_part,
                "total_parts": total_parts,
                "verified_parts_count": verified_cnt,
                "failed_parts_count": failed_cnt,
                "total_retries": total_retries,
                "parts_metadata": sorted_report,
                "p0_parts_summary": sorted_report,
                "bundle_totals": bundle_totals,
                "telemetry_insight": summary_msg,
                "error": gate_err,
                "duration_ms": dur_ms,
                "finished_at": datetime.now().strftime("%H:%M:%S"),
                "evaluator": {
                    "type": "part_metadata_scan",
                    "passed": all_ok,
                    "expected": f"Capture & hydrate all {total_parts} part(s) with 100% coverage & 8/8 audit accuracy from _map.md",
                    "actual": summary_msg,
                },
            })

            mfc_node = state.dag_state.get("nodes", {}).get("markdown_file_change")
            if isinstance(mfc_node, dict):
                mfc_node.update({
                    "map_file_name": primary_map_file_name,
                    "bundle_map_summary": bundle_map_summary,
                    "predetermined_parts": hydrated_parts,
                    "bundle_totals": bundle_totals,
                    "p0_parts_summary": sorted_report,
                    "total_project_files": resolved_proj_files,
                    "total_bundle_size_kb": sum_size_kb,
                    "total_bundle_lines": sum_lines,
                    "total_bundle_chars": sum_chars,
                })
            if isinstance(mfc_grp, dict):
                mfc_grp["p0_parts_summary"] = sorted_report
                mfc_grp["bundle_map_summary"] = bundle_map_summary

            try:
                await state.ws_manager.broadcast({
                    "type": "multipart_transition_status",
                    "multipart_state": state.multipart_bundle_state,
                    "projects": db.get_projects(),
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
                status="success" if all_ok else "error",
                message=summary_msg,
                error=gate_err,
                data={
                    "triggered": True,
                    "skipped": False,
                    "reused_parsed_map_json": reused_parsed_map_json,
                    "image_capture_skipped": reused_parsed_map_json,
                    "source": "bundle_map",
                    "map_file_name": primary_map_file_name,
                    "map_snapshot_path": map_snapshot_path,
                    "map_size_bytes": map_size_bytes,
                    "map_frames_captured": max(total_map_frames_captured, len(all_map_frames)),
                    "stitched_lines_count": len(all_ocr_map_lines),
                    "parse_mode": eff_parse_mode,
                    "audit": audit_report,
                    "map_integrity_passed": map_integrity_passed,
                    "map_integrity_gate": map_integrity_gate,
                    "master_diff_summary": master_diff_summary,
                    "bundle_map_summary": bundle_map_summary,
                    "total_parts": total_parts,
                    "verified_parts_count": verified_cnt,
                    "failed_parts_count": failed_cnt,
                    "total_retries": total_retries,
                    "parts_metadata": sorted_report,
                    "p0_parts_summary": sorted_report,
                    "bundle_totals": bundle_totals,
                    "actions": actions_log,
                },
            )
        finally:
            state.bundle_detect_running = prev_bd_running
            cur_bms = state.multipart_bundle_state.get("bundle_map_summary")
            if isinstance(cur_bms, dict) and cur_bms.get("live_capturing"):
                cur_bms["live_capturing"] = False
            # If interrupted/cancelled mid-capture before checkpoint flush (and bundle was NOT deleted),
            # persist live captured frames + line bounds so they remain inspectable cleanly.
            if (
                not snapshot_persisted_this_run
                and live_captured_frames_ref
                and live_captured_map_fn
                and _map_matches_bundle_identity(live_captured_map_fn, bundle_id, bundle_name)
                and not state.was_bundle_deleted_since(bundle_id, run_started_at_mono)
                and not state.was_bundle_deleted_since(bundle_name, run_started_at_mono)
            ):
                try:
                    fin_dir = get_bundle_maps_dir()
                    fin_dir.mkdir(parents=True, exist_ok=True)
                    fin_file = fin_dir / f"{re.sub(r'[^a-zA-Z0-9_.-]+', '_', bundle_id)}_map.json"
                    if not fin_file.exists():
                        fin_file.write_text(
                            json.dumps(
                                {
                                    "bundle_id": bundle_id,
                                    "bundle_name": bundle_name,
                                    "map_file_name": live_captured_map_fn,
                                    "map_files": [live_captured_map_fn],
                                    "captured_at": datetime.now().isoformat(),
                                    "parse_mode": "partial_live_capture",
                                    "ocr_lines_source": "unscanned_captures",
                                    "map_frames_captured": len(live_captured_frames_ref),
                                    "map_eof_total_lines": int(live_captured_eof_lines or 0),
                                    "total_parts": initial_total_parts,
                                    "map_frames": live_captured_frames_ref,
                                    "parts": [],
                                },
                                indent=2,
                            ),
                            encoding="utf-8",
                        )
                        from services.bundle_map_parser import invalidate_bundle_map_summaries_cache
                        invalidate_bundle_map_summaries_cache()
                except Exception:
                    pass

    @staticmethod
    def _build_part_report_row(pt: Dict[str, Any], total_parts: int) -> Dict[str, Any]:
        pno = int(pt.get("part_number") or 1)
        size_kb = round(float(pt.get("part_size_kb") or 0.0), 2)
        p0_ver = dict(pt.get("p0_verification") or {})
        ds_obj = dict(pt.get("directory_structure") or {})
        ds_ranges = list(pt.get("directory_structure_file_ranges") or ds_obj.get("file_ranges") or [])
        default_hdr_st = (
            "error"
            if str(pt.get("metadata_status") or "") in ("failed", "wrong_part_mismatch")
            else ("matched" if pt.get("metadata_complete") else ("partial" if pt.get("header_verified") else "undetermined"))
        )
        return {
            "part_number": pno,
            "total_parts": total_parts,
            "part_label": f"{pno} of {total_parts}",
            "project_id": str(pt.get("project_id") or ""),
            "file_name": str(pt.get("file_name") or ""),
            "source": str(pt.get("source") or "bundle_map"),
            "map_file_name": str(pt.get("map_file_name") or ""),
            "map_frames_captured": int(pt.get("map_frames_captured") or 0),
            "tech_stack_folder": str(pt.get("tech_stack_folder") or ""),
            "stack_part_number": int(pt.get("stack_part_number") or pno),
            "stack_total_parts": int(pt.get("stack_total_parts") or total_parts),
            "files_in_part": int(pt.get("files_in_part") or 0),
            "total_project_files": int(pt.get("total_project_files") or 0),
            "part_size_kb": size_kb,
            "part_size_label": str(pt.get("part_size_label") or (f"{size_kb:.1f} KB" if size_kb > 0 else "")),
            "declared_lines": int(pt.get("declared_lines") or 0),
            "expected_markdown_lines": int(pt.get("expected_markdown_lines") or 0),
            "declared_chars": int(pt.get("declared_chars") or 0),
            "generated_by_label": str(pt.get("generated_by_label") or ""),
            "generated_at": str(pt.get("generated_at") or ""),
            "pipe_attributes": dict(pt.get("pipe_attributes") or {}),
            "directory_structure": ds_obj,
            "directory_structure_file_count": int(pt.get("directory_structure_file_count") or len(ds_ranges) or 0),
            "directory_structure_file_ranges": ds_ranges,
            "codescan_index": list(pt.get("codescan_index") or []),
            "codescan_index_count": len(pt.get("codescan_index") or []),
            "codescan_index_complete": bool(pt.get("codescan_index_complete")),
            "codescan_index_start_line": int(pt.get("codescan_index_start_line") or 0),
            "codescan_index_end_line": int(pt.get("codescan_index_end_line") or 0),
            "map_frames_captured": int(pt.get("map_frames_captured") or 0),
            "stop_gate_triggered": bool(pt.get("stop_gate_triggered")),
            "stop_gate_reason": str(pt.get("stop_gate_reason") or ""),
            "correlation_status": str(pt.get("correlation_status") or ""),
            "correlation_summary": str(pt.get("correlation_summary") or ""),
            "p0_verification": p0_ver,
            "overall_p0_status": str(p0_ver.get("overall_status") or default_hdr_st),
            "header_status": str(p0_ver.get("header_status") or default_hdr_st),
            "header_match_pct": float(p0_ver.get("header_match_pct") or (100.0 if default_hdr_st == "matched" else 0.0)),
            "dir_tree_status": str(p0_ver.get("dir_tree_status") or ds_obj.get("verification_status") or "undetermined"),
            "dir_tree_match_pct": float(p0_ver.get("dir_tree_match_pct") or ds_obj.get("match_pct") or 0.0),
            "codescan_index_status": str(p0_ver.get("codescan_index_status") or "undetermined"),
            "codescan_index_match_pct": float(p0_ver.get("codescan_index_match_pct") or 0.0),
            "attempts": int(pt.get("attempts") or 1),
            "header_verified": bool(pt.get("header_verified")),
            "metadata_complete": bool(pt.get("metadata_complete")),
            "status": str(pt.get("metadata_status") or ("verified" if pt.get("header_verified") else "pending")),
        }
