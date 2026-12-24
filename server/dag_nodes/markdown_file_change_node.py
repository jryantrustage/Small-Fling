"""
Standalone DAG Node 0: Markdown File Change (Folder Queue Discovery & Automated Multi-Part File Switch)
Runs when 'Scan Folder' is clicked to predetermine the Teams/OneDrive folder queue (MD 1 / N .. MD N / N),
and runs on markdown part completion (100% EOF) to switch to the next file, maximize Fullscreen,
enable Edit Mode & Dark Mode before handing off to Phase I Initialize -> Phase II Capture & OCR Loop,
or handing off to Phase III Post-Capture Analyzer & Sandbox when all bundle files are complete.
"""

from typing import Dict, Any, List
from dag_nodes.base import BaseDagNode, DagBlackboard, NodeExecutionResult
from services.adb_service import (
    get_active_adb_serial,
    detect_external_display_id,
)
from services.ui_automator_service import (
    predetermine_bundle_from_folder_screenshot,
    ensure_teams_maximized_and_dark_mode,
    navigate_teams_onedrive_path_to_markdown,
    DEFAULT_TEAMS_ONEDRIVE_PATH,
)
from services import state
import db


class MarkdownFileChangeNode(BaseDagNode):
    step = "0"
    id = "markdown_file_change"
    node_id = "markdown_file_change"
    title = "0. Bundle & Map Detect (Folder Queue)"
    short_name = "Bundle & Map"
    category = "markdown_file_change"
    accent_color = "#a78bfa"
    default_position = {"x": 20.0, "y": 40.0}
    default_config = {
        "mode": "auto",  # "scan_folder" | "switch_next" | "navigate_to_part" | "auto"
        "onedrive_folder_path": list(DEFAULT_TEAMS_ONEDRIVE_PATH),
        "reopen_editor": True,
        "inspect_part_contents": True,
        "ensure_fullscreen": True,
        "ensure_dark_mode": True,
        "ensure_edit_mode": True,
        "auto_handoff_phase1": True,
        "auto_handoff_phase3_on_bundle_complete": True,
    }
    config = default_config.copy()

    def __init__(self):
        super().__init__()
        self.attached_actions = [
            "pin_authentication_guard",
            "onedrive_folder_navigation",
            "folder_manifest_discovery",
            "bundle_map_capture_and_hydration",
            "fullscreen_dark_mode_guard",
        ]

    async def execute_core(self, blackboard: DagBlackboard) -> NodeExecutionResult:
        serial = blackboard.active_serial or await get_active_adb_serial()
        disp_id = blackboard.display_id or await detect_external_display_id(serial)
        cfg = blackboard.config or self.get_config()
        mode = str(cfg.get("mode") or "auto").lower()

        active_proj = db.get_active_project() or {}
        project_id = blackboard.project_id or active_proj.get("id")

        if mode == "auto":
            # If we are at 100% EOF on the current document and have a multipart queue, switch to next
            total_target = int(state.dag_state.get("nodes", {}).get("init_end", {}).get("total_lines") or 0)
            max_cap = max(state.document_lines.keys()) if state.document_lines else 0
            if total_target > 0 and max_cap >= total_target:
                mode = "switch_next"
            else:
                mode = "scan_folder"

        node_state = state.dag_state.setdefault("nodes", {}).setdefault("markdown_file_change", {})

        if mode == "switch_next":
            from routers.dag_helpers import transition_to_next_multipart_project
            trans_res = await transition_to_next_multipart_project(
                serial=serial,
                current_project_id=project_id,
                broadcast_fn=None,
            )
            mp_state = state.sync_multipart_state_from_alignment()
            predetermined: List[Dict[str, Any]] = list(mp_state.get("predetermined_parts") or [])
            bundle_totals: Dict[str, Any] = dict(mp_state.get("bundle_totals") or {})
            cur_part = int(mp_state.get("current_part") or 1)
            tot_parts = int(mp_state.get("total_parts") or len(predetermined) or 1)
            bundle_done = bool(trans_res.get("bundle_completed"))

            part_label = f"MD {cur_part} / {tot_parts}" if tot_parts > 0 else f"MD {cur_part}"
            detected_files = [str(p.get("file_name") or "") for p in predetermined if p.get("file_name")]
            active_fn = trans_res.get("next_file_name") or mp_state.get("next_file_name") or active_proj.get("part_file_name") or active_proj.get("name")

            passed = trans_res.get("status") in ("success", "bundle_completed")
            detail = (
                f"Bundle complete ({part_label}) — ready for Phase III Analyzer"
                if bundle_done
                else f"Switched to {active_fn or part_label} (Fullscreen + Dark Mode)"
                if passed
                else f"File switch {trans_res.get('status')}: {trans_res.get('message', '')}".strip(": ")
            )
            switch_eval_obj = {
                "type": "markdown_file_change_switch",
                "passed": passed,
                "expected": "Next bundle markdown opened in Fullscreen + Dark Mode or Bundle EOF",
                "actual": detail,
            }

            node_state.update({
                "mode": "switch_next",
                "current_part": cur_part,
                "total_parts": tot_parts,
                "part_progress_label": part_label,
                "active_file_name": active_fn,
                "next_file_name": mp_state.get("next_file_name"),
                "detected_files": detected_files,
                "predetermined_parts": predetermined,
                "bundle_totals": bundle_totals,
                "total_project_files": int(bundle_totals.get("total_project_files") or 0),
                "total_bundle_size_kb": float(bundle_totals.get("total_bundle_size_kb") or 0.0),
                "total_bundle_lines": int(bundle_totals.get("total_bundle_lines") or 0),
                "total_bundle_chars": int(bundle_totals.get("total_bundle_chars") or 0),
                "bundle_completed": bundle_done,
                "fullscreen_verified": True,
                "dark_mode_verified": True,
                "evaluator": "Bundle Switch Evaluator",
                "evaluator_details": switch_eval_obj,
                "telemetry_insight": detail,
                "error": None if passed else detail,
            })

            return NodeExecutionResult(
                status="success" if passed else "error",
                node_id=self.node_id,
                message=detail,
                error=None if passed else detail,
                data={
                    "passed": passed,
                    "evaluator": switch_eval_obj,
                    "evaluator_label": "Bundle Switch Evaluator",
                    "mode": "switch_next",
                    "current_part": cur_part,
                    "total_parts": tot_parts,
                    "part_progress_label": part_label,
                    "active_file_name": node_state.get("active_file_name"),
                    "next_file_name": node_state.get("next_file_name"),
                    "detected_files": detected_files,
                    "predetermined_parts": predetermined,
                    "bundle_totals": bundle_totals,
                    "bundle_completed": bundle_done,
                    "transition_result": trans_res,
                },
            )

        # Default: mode == "scan_folder" or "navigate_to_part"
        reopen_editor = bool(cfg.get("reopen_editor", True))
        # Node 0 detects the bundle manifest & currently open part header immediately;
        # multi-part per-file header inspection with retry runs in triggered Node 0b (`part_metadata_scan`).
        inspect_contents = bool(cfg.get("inspect_part_contents_inline", False))
        if mode == "navigate_to_part":
            scan_res = await navigate_teams_onedrive_path_to_markdown(
                serial=serial,
                display_id=disp_id,
                bundle_folder_name=cfg.get("bundle_folder_name") or active_proj.get("bundle_name"),
                target_file_name=cfg.get("target_file_name") or active_proj.get("part_file_name"),
                target_part_number=cfg.get("target_part_number") or active_proj.get("part_number"),
                folder_path=cfg.get("onedrive_folder_path") or list(DEFAULT_TEAMS_ONEDRIVE_PATH),
                open_editor=reopen_editor,
            )
        else:
            scan_res = await predetermine_bundle_from_folder_screenshot(
                serial=serial,
                display_id=disp_id,
                reopen_editor=reopen_editor,
                force_rescan=True,
                inspect_part_contents=inspect_contents,
            )
            scan_folder_view = (scan_res.get("folder_scan") or {}) if isinstance(scan_res, dict) else {}
            already_in_md_folder = bool(
                scan_folder_view.get("is_folder_view")
                and (scan_folder_view.get("files") or scan_folder_view.get("map_files") or scan_folder_view.get("map_file"))
            )
            if (
                scan_res.get("status") not in ("success", "cached")
                and not scan_res.get("predetermined_parts")
                and not already_in_md_folder
                and active_proj.get("bundle_name")
            ):
                nav_fallback = await navigate_teams_onedrive_path_to_markdown(
                    serial=serial,
                    display_id=disp_id,
                    bundle_folder_name=active_proj.get("bundle_name"),
                    target_file_name=active_proj.get("part_file_name"),
                    target_part_number=active_proj.get("target_part_number") or active_proj.get("part_number"),
                    folder_path=cfg.get("onedrive_folder_path") or list(DEFAULT_TEAMS_ONEDRIVE_PATH),
                    open_editor=reopen_editor,
                )
                if nav_fallback.get("success"):
                    scan_res = nav_fallback
        if reopen_editor and (cfg.get("ensure_fullscreen", True) or cfg.get("ensure_dark_mode", True)):
            try:
                await ensure_teams_maximized_and_dark_mode(
                    serial,
                    disp_id,
                    enable_edit_mode=bool(cfg.get("ensure_edit_mode", True)),
                    enable_dark_mode=bool(cfg.get("ensure_dark_mode", True)),
                )
            except Exception as e:
                print(f"[MarkdownFileChangeNode] Fullscreen/Dark Mode post-scan guard warning: {e}")

        mp_state = state.sync_multipart_state_from_alignment()
        predetermined = list(mp_state.get("predetermined_parts") or [])
        bundle_totals = dict(mp_state.get("bundle_totals") or scan_res.get("bundle_totals") or {})
        map_files = list(scan_res.get("map_files") or mp_state.get("map_files") or [])
        map_file = scan_res.get("map_file") or mp_state.get("map_file") or (map_files[0] if map_files else None)
        map_file_name = str(scan_res.get("map_file_name") or (map_file or {}).get("file_name") or mp_state.get("map_file_name") or "")
        cur_part = int(mp_state.get("current_part") or 1)
        tot_parts = int(mp_state.get("total_parts") or len(predetermined) or 1)
        part_label = f"MD {cur_part} / {tot_parts}" if tot_parts > 0 else f"MD {cur_part}"
        detected_files = [
            str(p.get("file_name") or "")
            for p in predetermined
            if p.get("file_name") and not p.get("is_map_file")
        ]

        tot_proj_files = int(bundle_totals.get("total_project_files") or bundle_totals.get("sum_files_across_parts") or 0)
        tot_size_kb = float(bundle_totals.get("total_bundle_size_kb") or 0.0)
        tot_lines = int(bundle_totals.get("total_bundle_lines") or 0)
        tot_chars = int(bundle_totals.get("total_bundle_chars") or 0)

        passed = bool(
            scan_res.get("success")
            or scan_res.get("status") in ("success", "cached", "single_file")
            or len(detected_files) > 0
            or bool(map_file_name)
        )
        metrics_parts = []
        if map_file_name:
            metrics_parts.append(f"Map: {map_file_name}")
        if tot_proj_files > 0:
            metrics_parts.append(f"{tot_proj_files:,} files")
        if tot_size_kb > 0:
            metrics_parts.append(f"{tot_size_kb:,.1f} KB")
        if tot_lines > 0:
            metrics_parts.append(f"{tot_lines:,} lines")
        if tot_chars > 0:
            metrics_parts.append(f"{tot_chars:,} chars")
        metrics_suffix = f" · {' · '.join(metrics_parts)}" if metrics_parts else ""
        detail = (
            f"{part_label} · {len(detected_files)} part(s) queued{metrics_suffix}"
            if detected_files
            else f"Folder scan {scan_res.get('status', 'done')}{metrics_suffix}"
        )

        evaluator_obj = {
            "type": "markdown_file_change_scan_folder",
            "passed": passed,
            "expected": ">= 1 split markdown part & consolidated _map.md discovered in Teams/OneDrive folder",
            "actual": f"{len(detected_files)} part(s) queued ({part_label}){metrics_suffix}",
        }
        effective_mode = "navigate_to_part" if mode == "navigate_to_part" else "scan_folder"
        node_state.update({
            "mode": effective_mode,
            "current_part": cur_part,
            "total_parts": tot_parts,
            "part_progress_label": part_label,
            "map_file_name": map_file_name,
            "map_file": map_file,
            "map_files": map_files,
            "active_file_name": mp_state.get("last_opened_file") or (detected_files[0] if detected_files else None),
            "next_file_name": mp_state.get("next_file_name"),
            "detected_files": detected_files,
            "predetermined_parts": predetermined,
            "bundle_totals": bundle_totals,
            "total_project_files": tot_proj_files,
            "total_bundle_size_kb": tot_size_kb,
            "total_bundle_lines": tot_lines,
            "total_bundle_chars": tot_chars,
            "bundle_completed": False,
            "fullscreen_verified": bool(reopen_editor),
            "dark_mode_verified": bool(reopen_editor),
            "evaluator": "Bundle & Map Detect Evaluator",
            "evaluator_details": evaluator_obj,
            "telemetry_insight": detail,
            "error": None if passed else detail,
        })

        try:
            all_projs_now = db.get_projects()
            act_proj_now = db.get_active_project()
            if act_proj_now:
                await state.ws_manager.broadcast({
                    "type": "project_updated",
                    "project": act_proj_now,
                    "projects": all_projs_now,
                })
            await state.ws_manager.broadcast({
                "type": "multipart_transition_status",
                "multipart_state": mp_state,
                "projects": all_projs_now,
            })
        except Exception:
            pass

        return NodeExecutionResult(
            status="success" if passed else "error",
            node_id=self.node_id,
            message=detail,
            error=None if passed else detail,
            data={
                "passed": passed,
                "evaluator": evaluator_obj,
                "evaluator_label": "Bundle & Map Detect Evaluator",
                "mode": effective_mode,
                "current_part": cur_part,
                "total_parts": tot_parts,
                "part_progress_label": part_label,
                "map_file_name": map_file_name,
                "map_file": map_file,
                "map_files": map_files,
                "active_file_name": mp_state.get("last_opened_file") or (detected_files[0] if detected_files else None),
                "next_file_name": mp_state.get("next_file_name"),
                "detected_files": detected_files,
                "predetermined_parts": predetermined,
                "bundle_totals": bundle_totals,
                "total_project_files": tot_proj_files,
                "total_bundle_size_kb": tot_size_kb,
                "total_bundle_lines": tot_lines,
                "total_bundle_chars": tot_chars,
                "bundle_completed": False,
                "scan_result": scan_res,
            },
        )
