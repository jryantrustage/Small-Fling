import asyncio, time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional
from fastapi import APIRouter, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel
import config, db
import services.ocr_service as ocr_svc
from models import OcrSelectionRequest, OrchestrationRequest, PipelineModeRequest, TelemetryUpdateRequest
from services import state
from services.adb_service import capture_external_screenshot, check_and_update_alignment, detect_external_display_id, detect_mini_modal_popups, get_active_adb_serial, navigate_to_target_top_line, resolve_and_dismiss_mini_modals
from routers.dag_helpers import *
try:
    from server.dag_nodes import DagBlackboard, dag_node_registry, graph_executor
    from server.observation_actions import observation_action_registry
    from server.observation_actions.base_action import ActionContext
    from server.observation_actions.discovery_observer import DynamicObservationDiscoveryEngine
except ImportError:
    from dag_nodes import DagBlackboard, dag_node_registry, graph_executor
    from observation_actions import observation_action_registry
    from observation_actions.base_action import ActionContext
    from observation_actions.discovery_observer import DynamicObservationDiscoveryEngine
from routers.dag_helpers import _resolve_viewport_bounds
router = APIRouter(tags=["Orchestration & Telemetry"])
_current_running_node_task: Optional[asyncio.Task] = None
_current_running_node_id: Optional[str] = None
capture_loop_task: Optional[asyncio.Task] = None
class DismissItemPayload(BaseModel):
    item_id: str
    dismissed: bool = True
@router.get("/api/alignment/status")
@router.get("/api/device/alignment")
async def get_alignment_status_api():
    return state.latest_alignment_status
@router.post("/api/alignment/check")
@router.post("/api/device/alignment/check")
async def trigger_alignment_check_api():
    return await check_and_update_alignment()
@router.post("/api/alignment/dismiss")
@router.post("/api/device/alignment/dismiss-item")
async def dismiss_alignment_item_api(payload: DismissItemPayload):
    if payload.dismissed:
        state.dismissed_alignment_items.add(payload.item_id)
    else:
        state.dismissed_alignment_items.discard(payload.item_id)
    return {"status": "success", "item_id": payload.item_id, "dismissed": payload.dismissed, "dismissed_items": list(state.dismissed_alignment_items), "alignment": await check_and_update_alignment()}
@router.get("/api/alignment/dismissed")
async def get_dismissed_alignment_items_api():
    return {"dismissed_items": list(state.dismissed_alignment_items)}
@router.get("/api/telemetry")
async def get_telemetry():
    from services.session_manager import GROUP_ID_TO_CODE, get_current_session_id, run_in_session_thread, session_manager
    def _build_telemetry_json_sync() -> str:
        sess = session_manager.get_current_session()
        running_groups = sess.get_running_groups()
        running_codes = [GROUP_ID_TO_CODE[g] for g in running_groups if g in GROUP_ID_TO_CODE]
        return state.fast_json_dumps_safe({
            "session_id": get_current_session_id(),
            "telemetry": state.get_fresh_telemetry(),
            "token_stats": state.token_stats,
            "alignment": state.latest_alignment_status,
            "document_summary": state.get_document_metrics(),
            "loop_diagnosis": state.get_loop_diagnosis(),
            "capture_loop_running": bool(getattr(state, "capture_loop_running", False)),
            "running_groups": running_groups,
            "running_group_codes": running_codes,
            "is_any_dag_running": sess.is_any_dag_running(),
        })
    raw_json = await run_in_session_thread(_build_telemetry_json_sync)
    return Response(content=raw_json, media_type="application/json")
@router.post("/api/telemetry")
async def update_telemetry(p: TelemetryUpdateRequest):
    return await handle_telemetry_update(p)
@router.get("/api/orchestrate")
async def get_orchestration_state():
    from services.session_manager import run_in_session_thread
    def _build_orch_json_sync() -> str:
        from services.device_monitor_service import evaluate_data_driven_progress
        return state.fast_json_dumps_safe({
            "orchestration": state.orchestration_state,
            "telemetry": state.get_fresh_telemetry(),
            "loop_diagnosis": state.get_loop_diagnosis(),
            "monitor": evaluate_data_driven_progress(),
            "capture_loop_running": bool(getattr(state, "capture_loop_running", False)),
        })
    raw_json = await run_in_session_thread(_build_orch_json_sync)
    return Response(content=raw_json, media_type="application/json")
@router.post("/api/orchestrate")
async def handle_orchestration_command(payload: OrchestrationRequest):
    return await handle_orchestrate_command(payload)
_DATASTORE_STATS_CACHE: Dict[str, Any] = {"key": None, "ts": 0.0, "data": None}


def _collect_live_datastore_stats(proj: Optional[Dict[str, Any]], session_id: str) -> Dict[str, Any]:
    """Fast indexed counts across workspace SQLite + per-session DB tables for the real-time Comprehensive DAG view (TTL-cached)."""
    pid = str((proj or {}).get("id") or "")
    try:
        db_p = Path(db.DB_PATH)
        st = db_p.stat() if db_p.exists() else None
        wal_p = Path(str(db_p) + "-wal")
        wst = wal_p.stat() if wal_p.exists() else None
        ast_node = state.dag_state.get("nodes", {}).get("ast_compiler_validator", {}) or {}
        cs_list = (proj or {}).get("codescan_index") or []
        cache_key = (
            session_id,
            pid,
            str(db_p),
            int(st.st_mtime_ns) if st else 0,
            int(st.st_size) if st else 0,
            int(wst.st_mtime_ns) if wst else 0,
            int(wst.st_size) if wst else 0,
            len(cs_list) if isinstance(cs_list, list) else 0,
            str(ast_node.get("status") or ""),
        )
    except Exception:
        cache_key = None
    now_m = time.monotonic()
    if (
        cache_key is not None
        and _DATASTORE_STATS_CACHE["key"] == cache_key
        and _DATASTORE_STATS_CACHE["data"] is not None
        and (now_m - float(_DATASTORE_STATS_CACHE["ts"])) < 2.0
    ):
        return dict(_DATASTORE_STATS_CACHE["data"])
    out: Dict[str, Any] = {
        "session_id": session_id,
        "active_project_id": pid,
        "projects_count": 0,
        "sessions_count": 0,
        "bundle_maps_count": 0,
        "map_parts_count": 0,
        "map_files_count": 0,
        "frames_count": 0,
        "frames_processed_count": 0,
        "frames_error_count": 0,
        "frames_bytes_total": 0,
        "document_lines_count": 0,
        "verified_lines_count": 0,
        "document_max_line": 0,
        "vfs_files_count": 0,
        "vfs_compilable_count": 0,
        "vfs_syntax_errors": 0,
        "verification_runs_count": 0,
        "files_matched_count": 0,
        "files_total_count": 0,
        "dag_config_overrides_count": 0,
        "dag_edges_enabled_count": 0,
        "dag_edges_total_count": 0,
        "device_profiles_count": 0,
        "reproduced_md_count": 0,
        "telemetry_records_count": 0,
    }
    try:
        with db.get_connection() as conn:
            def _q1(sql: str, params: tuple = ()) -> Any:
                try:
                    row = conn.execute(sql, params).fetchone()
                    return row[0] if row and row[0] is not None else 0
                except Exception:
                    return 0

            out["projects_count"] = int(_q1("SELECT COUNT(*) FROM projects"))
            out["sessions_count"] = int(_q1("SELECT COUNT(*) FROM sessions"))
            out["device_profiles_count"] = int(_q1("SELECT COUNT(*) FROM device_profiles"))
            out["telemetry_records_count"] = int(_q1("SELECT COUNT(*) FROM project_telemetry"))
            out["dag_config_overrides_count"] = int(_q1("SELECT COUNT(*) FROM dag_config_values"))
            out["dag_edges_total_count"] = int(_q1("SELECT COUNT(*) FROM dag_edges"))
            out["dag_edges_enabled_count"] = int(_q1("SELECT COUNT(*) FROM dag_edges WHERE enabled = 1"))

            if pid:
                try:
                    fr = conn.execute(
                        "SELECT COUNT(*), SUM(CASE WHEN status NOT LIKE 'error%' THEN 1 ELSE 0 END), "
                        "SUM(CASE WHEN status LIKE 'error%' THEN 1 ELSE 0 END), COALESCE(SUM(file_size), 0) "
                        "FROM frames WHERE project_id = ?",
                        (pid,),
                    ).fetchone()
                    if fr:
                        out["frames_count"] = int(fr[0] or 0)
                        out["frames_processed_count"] = int(fr[1] or 0)
                        out["frames_error_count"] = int(fr[2] or 0)
                        out["frames_bytes_total"] = int(fr[3] or 0)
                except Exception:
                    pass
                try:
                    dl = conn.execute(
                        "SELECT COUNT(*), SUM(CASE WHEN is_verified = 1 THEN 1 ELSE 0 END), COALESCE(MAX(line_number), 0) "
                        "FROM document_lines WHERE project_id = ?",
                        (pid,),
                    ).fetchone()
                    if dl:
                        out["document_lines_count"] = int(dl[0] or 0)
                        out["verified_lines_count"] = int(dl[1] or 0)
                        out["document_max_line"] = int(dl[2] or 0)
                except Exception:
                    pass
                try:
                    out["vfs_files_count"] = int(_q1("SELECT COUNT(*) FROM vfs_files WHERE project_id = ?", (pid,)))
                except Exception:
                    pass
            else:
                out["frames_count"] = int(_q1("SELECT COUNT(*) FROM frames"))
                out["document_lines_count"] = int(_q1("SELECT COUNT(*) FROM document_lines"))
                out["vfs_files_count"] = int(_q1("SELECT COUNT(*) FROM vfs_files"))
    except Exception:
        pass

    # Enrich from active project codescan_index & analyzer/bundle map telemetry (in-memory, O(1))
    try:
        cs_list = (proj or {}).get("codescan_index") or []
        if isinstance(cs_list, list) and cs_list:
            out["files_total_count"] = len(cs_list)
            out["files_matched_count"] = sum(
                1 for e in cs_list if isinstance(e, dict) and str(e.get("verification_status") or "").lower() == "matched"
            )
        elif proj:
            out["files_total_count"] = int(proj.get("files_in_part") or 0)
    except Exception:
        pass

    try:
        from services.session_db_manager import session_db_manager
        with session_db_manager.session_connection(session_id) as sconn:
            for key, tbl in (
                ("bundle_maps_count", "bundle_maps"),
                ("map_parts_count", "map_parts"),
                ("map_files_count", "map_files"),
                ("verification_runs_count", "file_verification_runs"),
                ("reproduced_md_count", "session_reproduced_markdown"),
            ):
                try:
                    row = sconn.execute(f"SELECT COUNT(*) AS c FROM {tbl}").fetchone()
                    if row is not None:
                        val = row["c"] if isinstance(row, dict) or hasattr(row, "keys") else row[0]
                        out[key] = int(val or 0)
                except Exception:
                    pass
    except Exception:
        pass

    try:
        ast_node = state.dag_state.get("nodes", {}).get("ast_compiler_validator", {}) or {}
        if ast_node:
            comp = ast_node.get("compilation_summary") or {}
            if comp:
                out["vfs_compilable_count"] = int(comp.get("compilable_files") or out["vfs_files_count"] or 0)
                out["vfs_syntax_errors"] = int(comp.get("syntax_errors_count") or 0)
            elif out["vfs_files_count"] > 0 and str(ast_node.get("status") or "").lower() == "done":
                out["vfs_compilable_count"] = out["vfs_files_count"]
    except Exception:
        pass

    if cache_key is not None:
        _DATASTORE_STATS_CACHE["key"] = cache_key
        _DATASTORE_STATS_CACHE["ts"] = now_m
        _DATASTORE_STATS_CACHE["data"] = dict(out)
    return out


@router.get("/api/dag/datastore-stats")
async def get_dag_datastore_stats():
    from services.session_manager import get_current_session_id, run_in_session_thread
    def _sync():
        proj = db.get_active_project()
        return {"status": "success", "datastore_stats": _collect_live_datastore_stats(proj, get_current_session_id())}
    return await run_in_session_thread(_sync)


@router.get("/api/dag/status")
async def get_dag_status():
    from services.session_manager import GROUP_ID_TO_CODE, get_current_session_id, run_in_session_thread, session_manager
    def _build_dag_status_json_sync() -> str:
        sess = session_manager.get_current_session()
        proj = db.get_active_project()
        diag = state.get_loop_diagnosis()
        if proj:
            target_tot = int(proj.get("target_total_lines") or diag.get("target_total_lines") or 0)
        else:
            target_tot = int(state.latest_telemetry.get("target_total_lines", 0) or state.dag_state["nodes"].get("init_end", {}).get("total_lines", 0) or 0)
        node_5 = state.dag_state["nodes"].get("verification_trigger", {})
        fm_node = state.dag_state["nodes"].get("file_marker_detect", {})
        tr_node = state.dag_state["nodes"].get("troubleshoot_recovery", {})
        from services.adb_service import get_teams_pin_lockout_guard
        pin_guard = get_teams_pin_lockout_guard()
        fresh_tel = state.get_fresh_telemetry()
        running_groups = sess.get_running_groups()
        running_codes = [GROUP_ID_TO_CODE[g] for g in running_groups if g in GROUP_ID_TO_CODE]
        sid = get_current_session_id()
        ds_stats = _collect_live_datastore_stats(proj, sid)
        return state.fast_json_dumps_safe({
            "status": "success",
            "session_id": sid,
            "dag": state.dag_state,
            "datastore_stats": ds_stats,
            "target_total_lines": target_tot,
            "current_top_line": state.latest_telemetry.get("current_top_line", 0),
            "current_bottom_line": diag.get("frontier_line", state.latest_telemetry.get("current_bottom_line", 0)),
            "current_page": state.latest_telemetry.get("current_page", 1),
            "active_node": state.dag_state.get("current_active_node"),
            "node_5_config": node_5.get("config", {}),
            "trigger_decision": node_5.get("trigger_decision", {}),
            "current_scan_page": fm_node.get("current_scan_page") or state.latest_telemetry.get("current_scan_page"),
            "active_file_marker": fm_node.get("active_file_marker") or state.latest_telemetry.get("active_file_marker"),
            "troubleshooting": tr_node,
            "teams_pin_guard": pin_guard,
            "telemetry": fresh_tel,
            "latest_telemetry": fresh_tel,
            "capture_telemetry": state.latest_telemetry.get("capture_telemetry", {}),
            "loop_diagnosis": diag,
            "capture_loop_running": bool(getattr(state, "capture_loop_running", False)),
            "p0_running": is_p0_group_running(),
            "auto_pipeline_running": is_full_pipeline_running(),
            "running_groups": running_groups,
            "running_group_codes": running_codes,
            "is_any_dag_running": sess.is_any_dag_running(),
        })
    raw_json = await run_in_session_thread(_build_dag_status_json_sync)
    return Response(content=raw_json, media_type="application/json")
@router.get("/api/dag/file-markers/current")
async def get_current_file_marker_status():
    """Returns live bundle page and active CODESCAN_FILE_START attributes (`path`/`patth`, `type`, `size`, `lines`, `chars`) at any time during DAG 2."""
    fm_node = state.dag_state.get("nodes", {}).get("file_marker_detect", {}) or {}
    return {
        "status": "success",
        "current_scan_page": fm_node.get("current_scan_page") or state.latest_telemetry.get("current_scan_page"),
        "active_file_marker": fm_node.get("active_file_marker") or state.latest_telemetry.get("active_file_marker"),
        "pending_file_heading": fm_node.get("pending_file_heading"),
        "in_file_contents_section": bool(fm_node.get("in_file_contents_section", False)),
        "files_in_part": int(fm_node.get("files_in_part") or state.latest_telemetry.get("files_in_part") or 0),
        "detected_files_count": int(fm_node.get("detected_files_count") or 0),
        "needs_ai_recheck_count": int(fm_node.get("needs_ai_recheck_count") or 0),
        "detected_file_markers": list(fm_node.get("detected_file_markers") or []),
    }
@router.get("/api/dag/catalog")
async def get_dag_catalog_api():
    """Returns the full SQL-backed self-describing DAG catalog (groups, standardized nodes, edges, logic steps, config descriptors & effective values)."""
    from services.dag_catalog_service import get_dag_catalog
    cat = await asyncio.to_thread(get_dag_catalog)
    return {"status": "success", **cat}
@router.post("/api/dag/catalog/reset")
async def reset_dag_catalog_config_api(payload: Optional[Dict[str, Any]] = None):
    """Resets persisted DAG config overrides back to SQL seed defaults (all or scoped to one group/node)."""
    from services.dag_catalog_service import reset_scope_config
    payload = payload or {}
    res = await asyncio.to_thread(
        reset_scope_config,
        payload.get("scope_type"),
        payload.get("scope_id"),
    )
    state.refresh_dag_state_from_catalog()
    await state.ws_manager.broadcast({"type": "dag_updated", "dag": state.dag_state})
    return {"status": "success", **res}
@router.get("/api/dag/groups/{group_id}/config")
async def get_dag_group_config_api(group_id: str):
    from services.dag_catalog_service import get_dag_catalog, resolve_canonical_group_id
    cid = resolve_canonical_group_id(group_id)
    cat = await asyncio.to_thread(get_dag_catalog)
    grp = cat["groups"].get(cid)
    if not grp:
        raise HTTPException(status_code=404, detail=f"DAG group '{group_id}' not found")
    return {
        "status": "success",
        "group_id": cid,
        "phase_code": grp["phase_code"],
        "name": grp["name"],
        "config": grp["config"],
        "config_descriptors": grp["config_descriptors"],
        "nodes": grp["nodes"],
    }
@router.post("/api/dag/groups/{group_id}/config")
async def update_dag_group_config_api(group_id: str, payload: Dict[str, Any]):
    return await handle_group_config_update(group_id, payload)
@router.get("/api/dag/nodes/metadata")
async def get_all_dag_nodes_metadata():
    return {"status": "success", "nodes": [n.get_metadata() for n in dag_node_registry.get_all_nodes()]}
@router.get("/api/dag/nodes/{node_id}/config")
async def get_dag_node_config(node_id: str):
    from services.dag_catalog_service import get_dag_catalog
    target_key = NODE_ALIAS_MAP.get(node_id, node_id)
    node = state.dag_state["nodes"].get(target_key)
    if not node:
        raise HTTPException(status_code=404, detail=f"Node {node_id} not found in DAG")
    dag_node = dag_node_registry.get_node(target_key)
    cat = await asyncio.to_thread(get_dag_catalog)
    cat_node = cat["nodes"].get(target_key) or {}
    merged_cfg = {**(dag_node.get_config() if dag_node else {}), **(node.get("config") or {}), **(cat_node.get("config") or {})}
    return {
        "status": "success",
        "node_id": target_key,
        "group_id": cat_node.get("group_id") or node.get("group", ""),
        "standard_name": cat_node.get("standard_name") or node.get("standard_name", ""),
        "title": cat_node.get("title") or (dag_node.title if dag_node else node.get("title", "")),
        "config": merged_cfg,
        "config_descriptors": cat_node.get("config_descriptors") or node.get("config_descriptors", []),
        "logic_steps": cat_node.get("logic_steps") or node.get("logic_steps", []),
        "attached_actions": node.get("attached_actions", []),
        "status_code": node.get("status", "idle"),
        "trigger_decision": node.get("trigger_decision", {}) if target_key == "verification_trigger" else None,
    }
@router.get("/api/dag/nodes/{node_id}/root-cause")
async def get_dag_node_root_cause(node_id: str):
    from services.performance_analyzer import analyze_node_performance, generate_ai_resolution_prompt
    target_key = NODE_ALIAS_MAP.get(node_id, node_id)
    if target_key not in state.dag_state["nodes"]:
        raise HTTPException(status_code=404, detail=f"Node {node_id} not found in DAG")
    analysis = analyze_node_performance(target_key, state.dag_state, state.latest_telemetry)
    analysis["markdown_prompt"] = generate_ai_resolution_prompt(analysis, state.dag_state, state.latest_telemetry)
    return {"status": "success", **analysis}
@router.get("/api/dag/performance/prompt")
async def get_dag_performance_prompt(node_id: Optional[str] = None):
    from services.performance_analyzer import analyze_node_performance, generate_ai_resolution_prompt
    target_key = NODE_ALIAS_MAP.get(node_id, node_id) if node_id else (state.dag_state.get("current_active_node") or "init_end")
    analysis = analyze_node_performance(target_key, state.dag_state, state.latest_telemetry)
    return {"status": "success", "node_id": target_key, "category": analysis.get("category"), "title": analysis.get("title"), "severity": analysis.get("severity"), "markdown_prompt": generate_ai_resolution_prompt(analysis, state.dag_state, state.latest_telemetry)}
@router.post("/api/dag/nodes/{node_id}/config")
async def update_dag_node_config(node_id: str, payload: Dict[str, Any]):
    return await handle_node_config_update(node_id, payload)
@router.get("/api/dag/observation-actions")
@router.get("/api/dag/observations/actions")
async def get_observation_actions():
    return {"status": "success", "actions": observation_action_registry.get_catalog()}
@router.post("/api/dag/observation-actions/scan")
@router.post("/api/dag/observations/discover")
@router.get("/api/dag/observations/discover")
async def scan_observation_actions(payload: Optional[Dict[str, Any]] = None):
    payload = payload or {}
    serial = payload.get("serial") or await get_active_adb_serial()
    disp_id = payload.get("display_id") or await detect_external_display_id(serial)
    active_node = payload.get("node_id") or state.dag_state.get("current_active_node") or "frame_acquire"
    snap = await capture_external_screenshot(serial, max_cache_age_s=0.2)
    diagnosis = await DynamicObservationDiscoveryEngine.diagnose_environment(serial=serial, display_id=disp_id, active_node_id=active_node, image_bytes=snap)
    return {"status": "success", "total_checked": len(observation_action_registry.list_all_actions()), **diagnosis}
@router.post("/api/dag/observation-actions/{action_id}/remediate")
async def remediate_observation_action(action_id: str, payload: Optional[Dict[str, Any]] = None):
    payload = payload or {}
    serial = payload.get("serial") or await get_active_adb_serial()
    disp_id = payload.get("display_id") or await detect_external_display_id(serial)
    act = observation_action_registry.get_action(action_id)
    if not act:
        raise HTTPException(status_code=404, detail=f"Observation action '{action_id}' not found")
    snap = await capture_external_screenshot(serial, max_cache_age_s=0.2)
    ctx = ActionContext(serial=serial, display_id=disp_id, image_bytes=snap, node_id=payload.get("node_id", "manual"), project_id=state.get_current_project_id())
    res = await act.remediate(ctx)
    return {"status": "success" if res.success else "error", "action_id": action_id, "label": act.label, "result": res.to_dict()}
@router.patch("/api/dag/nodes/{node_id}/actions")
@router.post("/api/dag/nodes/{node_id}/actions")
async def update_node_attached_actions(node_id: str, payload: Dict[str, Any]):
    target_key = NODE_ALIAS_MAP.get(node_id, node_id)
    node = state.dag_state["nodes"].get(target_key)
    if not node:
        raise HTTPException(status_code=404, detail=f"Node {node_id} not found in DAG")
    action_ids = list(payload.get("attached_actions", []))
    node["attached_actions"] = action_ids
    if backend_node := dag_node_registry.get_node(target_key):
        backend_node.set_attached_actions(action_ids)
    await state.ws_manager.broadcast({"type": "dag_updated", "dag": state.dag_state, "node_id": target_key})
    return {"status": "success", "node_id": target_key, "attached_actions": action_ids}
@router.patch("/api/dag/nodes/{node_id}/position")
@router.post("/api/dag/nodes/{node_id}/position")
async def update_node_canvas_position(node_id: str, payload: Dict[str, Any]):
    target_key = NODE_ALIAS_MAP.get(node_id, node_id)
    node = state.dag_state["nodes"].get(target_key)
    if not node:
        raise HTTPException(status_code=404, detail=f"Node {node_id} not found in DAG")
    x, y = float(payload.get("x", 0.0)), float(payload.get("y", 0.0))
    node["position"] = {"x": x, "y": y}
    if backend_node := dag_node_registry.get_node(target_key):
        backend_node.set_position(x, y)
    return {"status": "success", "node_id": target_key, "position": node["position"]}
@router.post("/api/dag/nodes/positions/batch")
async def update_batch_node_canvas_positions(payload: Dict[str, Any]):
    items = payload.get("positions", payload) if isinstance(payload.get("positions"), dict) else payload
    updated = {}
    for node_id, pos in items.items():
        if isinstance(pos, dict):
            target_key = NODE_ALIAS_MAP.get(node_id, node_id)
            if node := state.dag_state["nodes"].get(target_key):
                x, y = float(pos.get("x", 0.0)), float(pos.get("y", 0.0))
                node["position"] = {"x": x, "y": y}
                if backend_node := dag_node_registry.get_node(target_key):
                    backend_node.set_position(x, y)
                updated[target_key] = node["position"]
    return {"status": "success", "positions": updated}
@router.post("/api/dag/layout/clean")
async def snap_to_clean_layout():
    from services.dag_catalog_service import get_dag_catalog
    cat = await asyncio.to_thread(get_dag_catalog)
    clean_coords = {n["node_id"]: dict(n["position"]) for n in cat["nodes_ordered"]}
    for nid, pos in clean_coords.items():
        if nid in state.dag_state.get("nodes", {}):
            state.dag_state["nodes"][nid]["position"] = dict(pos)
            if backend_node := dag_node_registry.get_node(nid):
                backend_node.set_position(pos["x"], pos["y"])
    await state.ws_manager.broadcast({"type": "dag_updated", "dag": state.dag_state})
    return {"status": "success", "layout": clean_coords}
@router.get("/api/dag/config/bypass-live-ocr")
async def get_bypass_live_ocr():
    return {"status": "success", "bypass_live_ocr": bool(state.dag_state.get("bypass_live_ocr", False))}
@router.post("/api/dag/config/bypass-live-ocr")
async def toggle_bypass_live_ocr(req: Optional[Dict[str, Any]] = None):
    cur = bool(state.dag_state.get("bypass_live_ocr", False))
    state.dag_state["bypass_live_ocr"] = bool(req.get("bypass") if req and "bypass" in req else not cur)
    await state.ws_manager.broadcast({"type": "dag_updated", "dag": state.dag_state})
    return {"status": "success", "bypass_live_ocr": state.dag_state["bypass_live_ocr"]}
@router.get("/api/dag/config/headless-mode")
async def get_headless_mode():
    return {"status": "success", "headless_mode": bool(state.dag_state.get("headless_mode", False) or getattr(state, "headless_mode", False))}
@router.post("/api/dag/config/headless-mode")
async def toggle_headless_mode(req: Optional[Dict[str, Any]] = None):
    cur = bool(state.dag_state.get("headless_mode", False) or getattr(state, "headless_mode", False))
    new_val = bool(req.get("headless_mode") if "headless_mode" in req else req.get("enabled")) if (req and ("headless_mode" in req or "enabled" in req)) else not cur
    state.headless_mode = state.dag_state["headless_mode"] = bool(new_val)
    await state.ws_manager.broadcast({"type": "dag_updated", "dag": state.dag_state})
    await state.ws_manager.broadcast({"type": "headless_mode_updated", "headless_mode": state.headless_mode})
    return {"status": "success", "headless_mode": state.headless_mode}
@router.get("/api/dag/headless/telemetry")
async def get_headless_telemetry():
    return {"status": "success", "telemetry": state.headless_telemetry_session, "is_running": bool(state.headless_telemetry_session.get("is_active", False) or getattr(state, "capture_loop_running", False))}
@router.post("/api/dag/headless/target-lines")
async def set_headless_target_lines(req: Dict[str, Any]):
    target = int(req.get("target_total_lines", 0))
    if target > 0:
        state.latest_telemetry["target_total_lines"] = target
        state.dag_state["nodes"].setdefault("init_end", {})["total_lines"] = target
        state.headless_telemetry_session["target_total_lines"] = target
        if (proj := db.get_active_project()) and proj.get("id"):
            db.update_project_target_lines(proj["id"], target)
        await state.ws_manager.broadcast({"type": "telemetry_updated", "telemetry": state.latest_telemetry})
        await state.ws_manager.broadcast({"type": "headless_telemetry_progress", "telemetry": state.headless_telemetry_session})
    return {"status": "success", "target_total_lines": state.latest_telemetry.get("target_total_lines", 0), "telemetry": state.headless_telemetry_session}
@router.post("/api/dag/edges")
async def add_or_update_dag_edge(payload: Dict[str, Any]):
    from_node, to_node = payload.get("from"), payload.get("to")
    if not from_node or not to_node:
        raise HTTPException(status_code=400, detail="'from' and 'to' node IDs required")
    edge_id = payload.get("id") or f"{from_node}->{to_node}"
    edge_obj = {"id": edge_id, "from": from_node, "to": to_node, "condition": payload.get("condition", "ON_SUCCESS"), "enabled": payload.get("enabled", True)}
    edges = state.dag_state.setdefault("edges", [])
    existing = next((e for e in edges if e.get("id") == edge_id or (e.get("from") == from_node and e.get("to") == to_node)), None)
    if existing:
        existing.update(edge_obj)
    else:
        edges.append(edge_obj)
    await state.ws_manager.broadcast({"type": "dag_updated", "dag": state.dag_state})
    return {"status": "success", "edge": edge_obj}
@router.delete("/api/dag/edges/{edge_id}")
async def delete_dag_edge(edge_id: str):
    state.dag_state["edges"] = [e for e in state.dag_state.get("edges", []) if e.get("id") != edge_id]
    await state.ws_manager.broadcast({"type": "dag_updated", "dag": state.dag_state})
    return {"status": "success", "removed": edge_id}
async def abort_running_node(
    target_node_id: Optional[str] = None,
    reason: str = "Operation aborted",
    *,
    stop_pipeline: bool = True,
) -> Optional[str]:
    global _current_running_node_task, _current_running_node_id, capture_loop_task
    aborted_node, curr_task = None, asyncio.current_task()
    if stop_pipeline:
        cancel_full_pipeline_if_running()
        if getattr(state, "capture_loop_running", False):
            state.capture_loop_running = False
            state.latest_telemetry["is_pacing"] = False
            if capture_loop_task and capture_loop_task is not curr_task and not capture_loop_task.done():
                capture_loop_task.cancel()
    task_to_cancel = _current_running_node_task
    if task_to_cancel and task_to_cancel is not curr_task and not task_to_cancel.done():
        running_id = _current_running_node_id
        if target_node_id is None or target_node_id == running_id:
            aborted_node = running_id
            task_to_cancel.cancel()
            try:
                await asyncio.wait_for(asyncio.shield(task_to_cancel), timeout=0.15)
            except (asyncio.CancelledError, asyncio.TimeoutError, Exception):
                pass
            _current_running_node_task = _current_running_node_id = None
    now_str = datetime.now().strftime("%H:%M:%S")
    for nid, nval in state.dag_state.get("nodes", {}).items():
        if target_node_id is not None and nid != target_node_id:
            continue
        if nval.get("status") == "active" or nval.get("is_active"):
            if stop_pipeline:
                nval.update({"status": "aborted", "is_active": False, "error": reason, "finished_at": now_str})
            else:
                nval.update({"status": "completed", "is_active": False, "finished_at": now_str})
            aborted_node = aborted_node or nid
    if state.dag_state.get("current_active_node") == aborted_node:
        state.dag_state["current_active_node"] = None
    if aborted_node and stop_pipeline:
        await state.ws_manager.broadcast({"type": "dag_node_aborted", "node_id": aborted_node, "reason": reason, "dag": state.dag_state, "telemetry": state.latest_telemetry})
    return aborted_node
@router.post("/api/dag/auto-heal")
async def trigger_auto_heal(payload: Optional[Dict[str, Any]] = None):
    payload = payload or {}
    ser = await get_active_adb_serial(payload.get("serial"))
    return await auto_heal_pipeline_environment(ser, await detect_external_display_id(ser), payload.get("node_id", "init_end"))
@router.post("/api/dag/navigate-to-line")
@router.post("/api/device/navigate-to-line")
async def api_navigate_to_line(payload: Optional[Dict[str, Any]] = None):
    payload = payload or {}
    target_top = int(payload.get("target_top") or payload.get("target_top_line") or payload.get("line_number") or 1)
    ser = await get_active_adb_serial(payload.get("serial"))
    disp_id = payload.get("display_id") or await detect_external_display_id(ser)
    nav_res = await navigate_to_target_top_line(target_top=target_top, serial=ser, display_id=disp_id, current_top=payload.get("current_top"), current_bottom=payload.get("current_bottom"), lines_per_page=payload.get("lines_per_page"), use_page_keys=bool(payload.get("use_page_keys", True)), max_attempts=int(payload.get("max_attempts", 12)), caller_node=str(payload.get("caller_node", "navigate_to_line")))
    return {k: v for k, v in nav_res.items() if k != "snapshot_bytes"}
@router.post("/api/dag/nodes/{node_id}/run")
@router.post("/api/dag/run/{node_id}")
async def run_single_dag_node(node_id: str, payload: Optional[Dict[str, Any]] = None):
    """Executes a single DAG node strictly through dag_node_registry and DagGraphExecutor."""
    target_key = NODE_ALIAS_MAP.get(node_id, node_id)
    node = state.dag_state["nodes"].get(target_key)
    dag_node = dag_node_registry.get_node(target_key)
    if not node or not dag_node:
        raise HTTPException(status_code=404, detail=f"Node {node_id} not found in DAG")
    payload = payload or {}
    is_post_capture_node = target_key in ("markdown_tag_parser", "ast_compiler_validator", "sandbox_ide")
    active_serial = payload.get("serial") or ("" if is_post_capture_node else await get_active_adb_serial(payload.get("serial")))
    cfg = dict(node.get("config", {}))
    if isinstance(payload.get("config"), dict):
        cfg.update(payload["config"])
    if "headless_mode" in payload:
        cfg["headless_mode"] = payload["headless_mode"]
    if target_key in ("init_end", "reset_home", "frame_acquire", "frame_ocr", "arrow_down", "verification_trigger"):
        dev_env = await resolve_and_enforce_dag_device_environment(serial=active_serial)
        if dev_env.get("status") == "error":
            err_msg = dev_env.get("message")
            node.update({"status": "error", "error": err_msg, "is_active": False})
            state.dag_state["current_active_node"] = None
            await state.ws_manager.broadcast({"type": "dag_updated", "dag": state.dag_state, "node_id": target_key, "status": "error", "error": err_msg})
            raise HTTPException(status_code=400, detail=err_msg)
    global _current_running_node_task, _current_running_node_id
    curr_task = asyncio.current_task()
    allow_concurrent = bool(payload.get("allow_concurrent") or payload.get("pipelined") or payload.get("fast_loop"))
    # Detect when this node is invoked internally by an active pipeline/part-switch flow
    # (e.g. G2 `init_end` / `reset_home` called during Part 1 -> Part 2 inside `capture_loop_task`).
    # Internal pipeline handoffs MUST NEVER kill `capture_loop_running` or stamp stale upstream nodes
    # with `"Preempted by Node init_end"`.
    is_internal_step = bool(
        payload.get("internal_pipeline_step")
        or allow_concurrent
        or (capture_loop_task is not None and curr_task is capture_loop_task)
        or getattr(state, "capture_loop_running", False)
    )
    if (
        not allow_concurrent
        and not payload.get("force_preempt")
        and _current_running_node_task
        and _current_running_node_task is not curr_task
        and not _current_running_node_task.done()
        and _current_running_node_id == "part_metadata_scan"
        and target_key in ("init_end", "reset_home", "frame_acquire")
    ):
        raise HTTPException(
            status_code=409,
            detail={
                "message": (
                    f"Cannot run '{target_key}' while G1 'part_metadata_scan' (_map.md capture/OCR) is still active. "
                    "Wait for G1 hydration to finish or explicitly abort G1 first."
                )
            },
        )
    if not allow_concurrent and _current_running_node_task and _current_running_node_task is not curr_task and not _current_running_node_task.done():
        await abort_running_node(
            reason=f"Operation aborted: Preempted by Node {target_key}",
            stop_pipeline=not is_internal_step,
        )
    if not allow_concurrent:
        for k, v in state.dag_state.get("nodes", {}).items():
            if k != target_key:
                v["is_active"] = False
                if v.get("status") == "active":
                    if is_internal_step:
                        v["status"] = "completed"
                        v["error"] = None
                    else:
                        v["status"] = "aborted"
                        v["error"] = f"Preempted by Node {target_key}"
    start_time, t_start = datetime.now(), time.perf_counter()
    started_at_str = start_time.strftime("%H:%M:%S")
    node.update({"started_at": started_at_str, "started_at_iso": start_time.isoformat(), "finished_at": None, "duration_ms": None, "is_active": True, "status": "active", "error": None, "dag_context": None, "trace_insights": None})
    state.dag_state["current_active_node"] = target_key
    _current_running_node_task, _current_running_node_id = curr_task, target_key
    was_cancelled = False
    node_pid = payload.get("project_id") or state.get_current_project_id() or ""
    with state.track_project_task(f"dag_node:{target_key}", project_id=node_pid or None):
        try:
            await state.ws_manager.broadcast({"type": "dag_updated", "dag": state.dag_state, "running_node": target_key, "node_id": target_key, "is_active": True, "started_at": started_at_str})
            disp_id = 0 if is_post_capture_node else await detect_external_display_id(active_serial)
            init_top = (state.orchestration_state.get("next_target_top") or state.latest_telemetry.get("current_top_line") or state.dag_state["nodes"].get("frame_ocr", {}).get("top_line", 0)) if target_key == "frame_acquire" else (state.dag_state["nodes"].get("frame_ocr", {}).get("top_line", 0) or state.latest_telemetry.get("current_top_line", 0))
            cur_fid = state.orchestration_state.get("last_acquired_frame_id") or state.dag_state["nodes"].get("frame_acquire", {}).get("frame_id")
            bb = DagBlackboard(active_serial=active_serial or "", display_id=disp_id, project_id=node_pid, config=cfg, payload=payload, frame_id=cur_fid, top_line=init_top, bottom_line=state.dag_state["nodes"].get("frame_ocr", {}).get("bottom_line", 0), total_lines=state.dag_state["nodes"].get("init_end", {}).get("total_lines", 0), metadata=dict(payload.get("metadata") or {}))
            exec_res = await graph_executor.run_single_node(target_key, blackboard=bb)
            if exec_res.status == "error":
                raise HTTPException(status_code=500, detail={"message": f"DAG Node '{target_key}' failed: {exec_res.error or exec_res.message}"})
            return exec_res.to_dict()
        except asyncio.CancelledError:
            was_cancelled = True
            state.dag_state["last_cancelled_node"] = target_key
            existing_err = str(node.get("error") or "").strip()
            cancel_err = existing_err if existing_err else f"DAG Node '{target_key}' cancelled"
            node.update({"status": "aborted", "error": cancel_err, "is_active": False})
            raise
        except HTTPException:
            raise
        except Exception as e:
            node.update({"status": "error", "error": str(e), "is_active": False})
            raise HTTPException(status_code=500, detail={"message": f"DAG Node '{target_key}' failed: {e}"})
        finally:
            end_time = datetime.now()
            dur_ms = max(1, int((time.perf_counter() - t_start) * 1000))
            node["finished_at"] = node.get("finished_at") or end_time.strftime("%H:%M:%S")
            node["finished_at_iso"] = node.get("finished_at_iso") or end_time.isoformat()
            node["duration_ms"] = node.get("duration_ms") or dur_ms
            node["is_active"] = False
            if node.get("status") == "active":
                node["status"] = "aborted" if was_cancelled else "completed"
            timings = {"started_at": node.get("started_at"), "finished_at": node["finished_at"], "duration_ms": dur_ms, "action_ms": dur_ms, "timestamp_iso": end_time.isoformat()}
            node["timings"] = timings
            if state.dag_state.get("current_active_node") == target_key:
                state.dag_state["current_active_node"] = None
            if _current_running_node_task is curr_task:
                _current_running_node_task = _current_running_node_id = None
            if not was_cancelled:
                await state.ws_manager.broadcast({"type": "dag_updated", "dag": state.dag_state, "node_id": target_key, "timings": timings})
@router.post("/api/dag/nodes/abort")
@router.post("/api/dag/nodes/{node_id}/abort")
async def abort_dag_node_endpoint(node_id: Optional[str] = None):
    target_key = NODE_ALIAS_MAP.get(node_id, node_id) if node_id else None
    aborted_id = await abort_running_node(target_node_id=target_key, reason="Operation aborted by user request")
    return {"status": "success", "aborted_node": aborted_id, "message": f"Node '{aborted_id}' operation aborted successfully." if aborted_id else "No active node was running to abort."}
@router.post("/api/dag/nodes/node_5/evaluate")
@router.post("/api/dag/nodes/node_6/evaluate")
@router.post("/api/dag/nodes/verification_trigger/evaluate")
async def evaluate_dag_node_5_qualifiers(serial: Optional[str] = None):
    decision = await evaluate_node_5_decision(serial)
    await state.ws_manager.broadcast({"type": "dag_updated", "dag": state.dag_state, "node_id": "verification_trigger", "trigger_decision": decision})
    return {"status": "success", "node_id": "verification_trigger", "trigger_decision": decision, "allowed": decision.get("allowed", False), "prevented": decision.get("prevented", True), "message": "Trigger allowed ✔" if decision.get("allowed") else f"Trigger prevented: {', '.join(decision.get('reasons', []))} ⛔"}
@router.post("/api/dag/loop/start")
@router.post("/api/dag/loop/resume")
async def start_dag_loop(payload: Optional[Dict[str, Any]] = None):
    global capture_loop_task
    from services.dag_catalog_service import get_scope_config
    from services.session_manager import DEFAULT_SESSION_ID, get_current_session_id, session_manager
    payload = dict(payload or {})
    if "headless_mode" in payload:
        state.headless_mode = state.dag_state["headless_mode"] = bool(payload["headless_mode"])
    if getattr(state, "capture_loop_running", False):
        return {"status": "already_running", "message": "Capture loop is already running", "diagnosis": state.get_loop_diagnosis()}
    # Clear any prior halt / user-stop markers and stale preemption node errors before starting/resuming
    state.orchestration_state.update({
        "pipeline_halted_unexpectedly": False,
        "user_stopped_pipeline": False,
        "scan_aborted": False,
        "manual_attention_required": False,
        "halt_reason": None,
        "halted_node_id": None,
        "halted_group_id": None,
        "halted_at_iso": None,
    })
    for _nid_clr in ("init_end", "reset_home", "frame_acquire", "part_gutter_align", "part_wrap_align", "part_gap_backtrack", "arrow_down", "verification_trigger"):
        _nd_clr = state.dag_state.get("nodes", {}).get(_nid_clr)
        if isinstance(_nd_clr, dict) and (
            _nd_clr.get("status") in ("error", "aborted", "failed")
            or "preempted" in str(_nd_clr.get("error") or "").lower()
        ):
            _nd_clr.update({"status": "idle", "is_active": False, "error": None})
    sess = session_manager.get_current_session()

    # If the session has NO active project (e.g., new session or after Abort Scan), OR if the user
    # triggered a fresh Run Pipeline while an empty/0-frame project is selected and the live Teams
    # desktop display is currently showing a folder view with a DIFFERENT bundle / `_map.md` (e.g.
    # single-file `prompts.md` + `prompts_map.md`), automatically launch the full G1 -> G5 pipeline
    # so `_map.md` is read and the new project is created without corrupting existing projects!
    active_proj_now = db.get_active_project()
    should_route_to_new_project_pipeline = active_proj_now is None and not payload.get("project_id")
    if (
        not should_route_to_new_project_pipeline
        and active_proj_now is not None
        and not payload.get("skip_folder_auto_detect")
        and (
            bool(payload.get("force_fresh_run"))
            or (int(active_proj_now.get("frame_count") or 0) == 0 and int(active_proj_now.get("line_count") or 0) == 0)
        )
    ):
        try:
            active_ser_chk = await get_active_adb_serial(payload.get("serial"))
            if active_ser_chk and "mock" not in str(active_ser_chk).lower():
                import cv2, numpy as np
                from services.ui_automator_service import scan_folder_markdown_files_cv
                live_snap = await capture_external_screenshot(active_ser_chk, max_cache_age_s=1.0, bypass_lock=True)
                if live_snap and len(live_snap) > 2000:
                    live_img = cv2.imdecode(np.frombuffer(live_snap, np.uint8), cv2.IMREAD_COLOR)
                    if live_img is not None:
                        live_fscan = await asyncio.to_thread(scan_folder_markdown_files_cv, live_img)
                        if live_fscan.get("is_folder_view") and (live_fscan.get("map_file") or live_fscan.get("predetermined_parts")):
                            det_ref = (
                                live_fscan.get("parent_bundle_name")
                                or live_fscan.get("base_prefix")
                                or (live_fscan.get("map_file") or {}).get("base_prefix")
                                or ""
                            )
                            act_ref = (
                                active_proj_now.get("bundle_name")
                                or active_proj_now.get("bundle_id")
                                or active_proj_now.get("part_file_name")
                                or active_proj_now.get("name")
                                or ""
                            )
                            if det_ref and act_ref and not state._identifiers_match_same_bundle(det_ref, act_ref):
                                should_route_to_new_project_pipeline = True
        except Exception:
            pass

    if should_route_to_new_project_pipeline:
        from routers.dag_helpers import (
            abort_active_scan,
            is_full_pipeline_running,
            launch_auto_new_project_full_pipeline_background,
        )
        if is_full_pipeline_running():
            return {
                "status": "already_running",
                "pipeline": "auto_new_project_full_dag",
                "running": True,
                "message": "Full DAG pipeline is already running.",
            }
        existing_projs = db.get_projects()
        existing_pids = [str(p["id"]) for p in existing_projs if p.get("id")]
        existing_bids = list({str(p["bundle_id"]) for p in existing_projs if p.get("bundle_id")})
        if active_proj_now is not None:
            await abort_active_scan(
                detach_project=True,
                reason="Detected new bundle folder in Teams on Run Pipeline — detached previous project cleanly",
            )
        auto_body = {
            **payload,
            "strict_new_project": True,
            "protected_project_ids": existing_pids,
            "protected_bundle_ids": existing_bids,
        }
        return launch_auto_new_project_full_pipeline_background(
            serial=payload.get("serial"),
            display_id=payload.get("display_id"),
            headless_mode=payload.get("headless_mode") if "headless_mode" in payload else None,
            payload=auto_body,
        )

    sess.clear_group_cancel("part_capture_alignment")
    state.orchestration_state["scan_aborted"] = False
    state.orchestration_state["manual_attention_required"] = False
    state.orchestration_state["halt_reason"] = None
    eff_resume_line = 1 if payload.get("force_fresh_run") else payload.get("resume_from_line")
    resume_info = state.sync_resume_frontier_state(override_resume_top_line=eff_resume_line)
    g3_cfg = get_scope_config("group", "part_capture_alignment")
    exec_mode = str(payload.get("execution_mode") or g3_cfg.get("execution_mode") or "decoupled_burst")
    state.capture_loop_running = True
    loop_pid = payload.get("project_id") or state.get_current_project_id()
    if exec_mode == "coupled_per_page":
        task = asyncio.create_task(run_continuous_capture_loop_worker(payload.get("serial"), resume_from_line=eff_resume_line))
    else:
        task = asyncio.create_task(
            run_decoupled_continuous_part_worker(
                serial=payload.get("serial"),
                resume_from_line=eff_resume_line,
                project_id=payload.get("project_id"),
                payload=payload,
            )
        )
    sess.capture_loop_task = task
    sess.register_group_task("part_capture_alignment", task)
    if get_current_session_id() == DEFAULT_SESSION_ID:
        capture_loop_task = task
    state.register_project_task(task, label="capture_loop", project_id=loop_pid)
    await state.ws_manager.broadcast({"type": "capture_loop_status", "running": True, "execution_mode": exec_mode, "dag": state.dag_state, "telemetry": state.latest_telemetry})
    try:
        await state.ws_manager.broadcast_all({"type": "sessions_updated", "sessions": session_manager.list_sessions()})
    except Exception:
        pass
    return {"status": "started", "execution_mode": exec_mode, "resume_top_line": resume_info.get("next_top_line", 1), "last_bottom_line": resume_info.get("last_bottom_line", 0), "message": f"Capture loop started ({exec_mode}) at Line {resume_info.get('next_top_line', 1)}", "diagnosis": state.get_loop_diagnosis()}
@router.post("/api/dag/loop/stop")
async def stop_dag_loop():
    res = await stop_all_dag_groups(reason="Stopped manually by user via Stop button")
    return {"status": "stopped", "message": "All running DAG pipelines and capture loops stopped", **res}
@router.post("/api/dag/stop-all")
async def stop_all_dag_groups_endpoint(payload: Optional[Dict[str, Any]] = None):
    payload = payload or {}
    reason = str(payload.get("reason") or "All DAG groups stopped by user")
    return await stop_all_dag_groups(reason=reason)
@router.post("/api/dag/abort-scan")
async def abort_active_scan_endpoint(payload: Optional[Dict[str, Any]] = None):
    payload = payload or {}
    detach = bool(payload.get("detach_project", False))
    reason = str(payload.get("reason") or "Scan aborted by user")
    return await abort_active_scan(detach_project=detach, reason=reason)
@router.post("/api/dag/groups/{group_id}/stop")
async def stop_dag_group_endpoint(group_id: str, payload: Optional[Dict[str, Any]] = None):
    payload = payload or {}
    reason = payload.get("reason")
    try:
        return await stop_dag_group(group_id, reason=str(reason) if reason else None)
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
@router.get("/api/dag/loop/status")
@router.get("/api/dag/loop/diagnosis")
async def get_dag_loop_status():
    return {"status": "success", "running": getattr(state, "capture_loop_running", False), "current_active_node": state.dag_state.get("current_active_node"), "diagnosis": state.get_loop_diagnosis()}
@router.get("/api/dag/semaphore")
async def get_dag_semaphore():
    s23, s34 = getattr(state, "dag_semaphore_group2_to_3", True), getattr(state, "dag_semaphore_group3_to_4", True)
    return {"status": "success", "enabled": s23 and s34, "semaphore_status": "open" if (s23 and s34) else "blocked", "semaphore_group2_to_3": s23, "semaphore_group3_to_4": s34, "semaphore_group2_to_3_status": "open" if s23 else "blocked", "semaphore_group3_to_4_status": "open" if s34 else "blocked", "group2_to_3": {"enabled": s23, "status": "open" if s23 else "blocked"}, "group3_to_4": {"enabled": s34, "status": "open" if s34 else "blocked"}}
@router.post("/api/dag/semaphore")
async def set_dag_semaphore(payload: Optional[Dict[str, Any]] = None):
    return await handle_set_semaphore(payload)
@router.post("/api/dag/semaphore/toggle")
async def toggle_dag_semaphore(payload: Optional[Dict[str, Any]] = None):
    payload = payload or {}
    sem_id = payload.get("semaphore_id") or payload.get("id") or "group2_to_3"
    current = getattr(state, "dag_semaphore_group3_to_4", True) if sem_id in ("group3_to_4", "group_3_to_4", "dag3_to_4", "3_to_4") else getattr(state, "dag_semaphore_group2_to_3", True)
    return await handle_set_semaphore({"enabled": not current, "semaphore_id": sem_id})
@router.post("/api/dag/semaphore/{semaphore_id}/toggle")
async def toggle_dag_semaphore_by_id(semaphore_id: str):
    return await toggle_dag_semaphore({"semaphore_id": semaphore_id})
@router.get("/api/dag/connectors")
async def get_dag_connectors():
    edges = state.dag_state.get("edges", [])
    return {"status": "success", "edges": edges, "count": len(edges), "adjacency": {e["from"]: e["to"] for e in edges if e.get("enabled", True)}}
@router.post("/api/dag/connectors/toggle")
@router.post("/api/dag/edges/toggle")
async def toggle_dag_connector(payload: Optional[Dict[str, Any]] = None):
    payload = payload or {}
    edge = state.toggle_edge_connection(edge_id=payload.get("edge_id") or payload.get("id"), from_node=payload.get("from_node") or payload.get("from"), to_node=payload.get("to_node") or payload.get("to"))
    msg = f"Connector ({edge.get('from', 'node')} ➔ {edge.get('to', 'node')}) set to {'CONNECTED ⚡' if edge.get('enabled', True) else 'DISCONNECTED ✂️'}"
    await emit_dag_telemetry_event(category="SYSTEM", message=msg, dag="position_navigation")
    await state.ws_manager.broadcast({"type": "dag_connector_updated", "edge": edge, "edges": state.dag_state.get("edges", []), "message": msg, "dag": state.dag_state})
    return {"status": "success", "edge": edge, "edges": state.dag_state.get("edges", []), "message": msg}
@router.post("/api/dag/connectors/connect")
async def connect_dag_nodes(payload: Dict[str, Any]):
    from_node, to_node = payload.get("from_node") or payload.get("from"), payload.get("to_node") or payload.get("to")
    if not from_node or not to_node:
        raise HTTPException(status_code=400, detail="from_node and to_node are required")
    enabled = bool(payload.get("enabled", True))
    edge = state.set_edge_connection(from_node, to_node, enabled=enabled)
    msg = f"Flow directed: ({from_node} ➔ {to_node}) [{'CONNECTED ⚡' if enabled else 'DISCONNECTED ✂️'}]"
    await emit_dag_telemetry_event(category="SYSTEM", message=msg, dag="position_navigation")
    await state.ws_manager.broadcast({"type": "dag_connector_updated", "edge": edge, "edges": state.dag_state.get("edges", []), "message": msg, "dag": state.dag_state})
    return {"status": "success", "edge": edge, "edges": state.dag_state.get("edges", []), "message": msg}
@router.post("/api/dag/connectors/disconnect")
async def disconnect_dag_connector(payload: Dict[str, Any]):
    edge_id = payload.get("edge_id") or payload.get("id")
    from_node, to_node = payload.get("from_node") or payload.get("from"), payload.get("to_node") or payload.get("to")
    if edge_id:
        for e in state.dag_state.get("edges", []):
            if e.get("id") == edge_id:
                from_node, to_node = e.get("from"), e.get("to")
                break
    edge = state.set_edge_connection(from_node, to_node, enabled=False) if (from_node and to_node) else state.toggle_edge_connection(edge_id=edge_id, from_node=from_node, to_node=to_node)
    msg = f"Connector ({from_node} ➔ {to_node}) DISCONNECTED ✂️"
    await emit_dag_telemetry_event(category="SYSTEM", message=msg, dag="position_navigation")
    await state.ws_manager.broadcast({"type": "dag_connector_updated", "edge": edge, "edges": state.dag_state.get("edges", []), "message": msg, "dag": state.dag_state})
    return {"status": "success", "edge": edge, "edges": state.dag_state.get("edges", []), "message": msg}
@router.post("/api/dag/connectors/reset")
async def reset_dag_connectors():
    edges = state.reset_default_edges()
    msg = "All DAG connectors reset to standard sequential flow ✔"
    await emit_dag_telemetry_event(category="SYSTEM", message=msg, dag="position_navigation")
    await state.ws_manager.broadcast({"type": "dag_connector_updated", "edges": edges, "message": msg, "dag": state.dag_state})
    return {"status": "success", "edges": edges, "message": msg}
@router.post("/api/dag/groups/{group_id}/run")
async def run_dag_group_endpoint(group_id: str, payload: Optional[Dict[str, Any]] = None):
    from services.session_manager import resolve_canonical_group, session_manager
    payload = payload or {}
    serial = payload.get("serial")
    gid_low = str(group_id or "").strip().lower()
    sess = session_manager.get_current_session()
    canon_gid = resolve_canonical_group(gid_low)
    if canon_gid:
        sess.clear_group_cancel(canon_gid)
    if gid_low in {"bundle_map_acquisition", "g1", "markdown_file_change", "bundle_detect", "file_change", "scan_folder", "dag_0", "group_0", "p0"}:
        from routers.dag_helpers import is_p0_group_running, launch_p0_group_background
        if is_p0_group_running():
            return {
                "status": "already_running",
                "group": "bundle_map_acquisition",
                "running": True,
                "message": "G1 Bundle & Map Acquisition is already running — skipping duplicate request.",
            }
        p0_kwargs = dict(
            serial=serial,
            project_id=payload.get("project_id"),
            display_id=payload.get("display_id"),
            mode=str(payload.get("mode") or "scan_folder"),
            reopen_editor=bool(payload.get("reopen_editor", False)),
            force_rescan=bool(payload.get("force_rescan", True)),
            handoff_to_init=bool(payload.get("handoff_to_init", False)),
            handoff_to_phase3=bool(payload.get("handoff_to_phase3", True)),
            handoff_to_capture=bool(payload.get("handoff_to_capture", False)),
            payload=payload,
        )
        if bool(payload.get("async_run", False)):
            return launch_p0_group_background(**p0_kwargs)
        sess.register_group_task("bundle_map_acquisition")
        return await execute_dag_group_markdown_file_change(**p0_kwargs)
    elif gid_low in {"part_initialization", "g2", "initialize", "init", "dag_1", "group_1", "p1"}:
        sess.register_group_task("part_initialization")
        return await execute_dag_group_initialize(serial=serial, project_id=payload.get("project_id"), force_reset=bool(payload.get("force_reset", False)))
    elif gid_low in {"part_capture_alignment", "g3", "capture_entire_markdown", "capture", "dag_2", "group_2", "p2"}:
        if payload.get("single_cycle"):
            sess.register_group_task("part_capture_alignment")
            return await execute_dag_group_capture_markdown(serial=serial)
        if payload.get("sync_decoupled"):
            sess.register_group_task("part_capture_alignment")
            return await execute_dag_group_capture_alignment(
                serial=serial,
                project_id=payload.get("project_id"),
                display_id=payload.get("display_id"),
                resume_from_line=payload.get("resume_from_line"),
                payload=payload,
            )
        return await start_dag_loop(payload)
    elif gid_low in {"position_navigation", "positioning", "dag_3", "group_3"}:
        sess.register_group_task("part_capture_alignment")
        return await execute_dag_group_position_navigation(serial=serial, payload=payload)
    elif gid_low in {"part_ocr_reproduction", "g4", "ocr_reproduce", "batch_ocr"}:
        sess.register_group_task("part_ocr_reproduction")
        return await execute_dag_group_ocr_reproduction(project_id=payload.get("project_id"), payload=payload)
    elif gid_low in {"verify_assemble", "verify", "assemble", "dag_4", "group_4"}:
        sess.register_group_task("part_ocr_reproduction")
        if payload.get("decoupled_ocr"):
            return await execute_dag_group_ocr_reproduction(project_id=payload.get("project_id"), payload=payload)
        return await execute_dag_group_verify_assemble(serial=serial, payload=payload)
    elif gid_low in {"post_capture_analyzer", "g5", "analyzer", "post_capture", "dag_5", "group_5", "p3"}:
        sess.register_group_task("post_capture_analyzer")
        return await execute_dag_group_post_capture_analyzer(project_id=payload.get("project_id"), payload=payload)
    elif gid_low in {"troubleshooting", "r", "troubleshoot", "troubleshoot_recovery", "recovery", "dag_t", "group_t"}:
        sess.register_group_task("troubleshooting")
        return await execute_dag_group_troubleshooting(serial=serial, payload=payload)
    raise HTTPException(status_code=400, detail=f"Unknown DAG group: {group_id}")
@router.get("/api/pipeline/mode")
async def get_pipeline_mode():
    ocr_svc.sync_pipeline_mode_with_keys()
    return {"status": "success", "pipeline_mode": ocr_svc.active_pipeline_mode, "mode": ocr_svc.active_pipeline_mode, "model_target": ocr_svc.active_model_target, "ocr_engine": ocr_svc.active_ocr_engine, "engine": ocr_svc.active_ocr_engine, "gemini_available": bool(config.GEMINI_API_KEY), "ollama_url": config.OLLAMA_URL, "ollama_vision_model": config.OLLAMA_VISION_MODEL, "ollama_coder_model": config.OLLAMA_CODER_MODEL, "ollama_model": config.OLLAMA_MODEL}
@router.post("/api/pipeline/mode")
async def set_pipeline_mode(req: PipelineModeRequest):
    m = req.mode.strip().lower()
    if m not in {"cloud", "local"}:
        raise HTTPException(status_code=400, detail="Invalid pipeline mode. Must be 'cloud' or 'local'.")
    if m == "cloud" and not config.GEMINI_API_KEY:
        raise HTTPException(status_code=400, detail="Cloud Pipeline requires a Gemini API key.")
    ocr_svc.active_pipeline_mode = m
    ocr_svc.active_model_target, ocr_svc.active_ocr_engine = ("ollama", "minicpm") if m == "local" else ("gemini", "auto")
    payload = {"type": "pipeline_mode_changed", "pipeline_mode": m, "mode": m, "model_target": ocr_svc.active_model_target, "ocr_engine": ocr_svc.active_ocr_engine, "engine": ocr_svc.active_ocr_engine}
    await state.ws_manager.broadcast(payload)
    return {"status": "success", **payload}
@router.get("/api/ocr/engines")
async def get_ocr_engines():
    has_gemini = bool(config.GEMINI_API_KEY)
    ocr_svc.sync_pipeline_mode_with_keys()
    return {"engines": [{"id": "minicpm", "name": "Local MiniCPM-V (Ollama Vision)", "available": True, "type": "local"}, {"id": "auto", "name": "Auto (Gemini with MiniCPM-V Fallback)" if has_gemini else "Auto (Local MiniCPM-V)", "available": True, "type": "auto"}, {"id": "gemini", "name": "Gemini 2.5 Cloud Vision", "available": has_gemini, "type": "cloud"}, {"id": "hybrid", "name": "Hybrid (Gemini Text + Local MiniCPM-V)", "available": has_gemini, "type": "hybrid"}], "active_engine": ocr_svc.active_ocr_engine, "model_targets": ["ollama", "gemini"], "active_model_target": ocr_svc.active_model_target, "pipeline_mode": ocr_svc.active_pipeline_mode}
@router.post("/api/ocr/select-engine")
async def select_ocr_engine(req: OcrSelectionRequest):
    has_gemini = bool(config.GEMINI_API_KEY)
    if req.engine:
        eng = "minicpm" if req.engine.lower() in {"local", "minicpm", "ollama"} else req.engine.lower()
        if eng not in {"minicpm", "auto", "gemini", "hybrid"}:
            raise HTTPException(status_code=400, detail=f"Invalid engine '{req.engine}'.")
        if eng in {"gemini", "hybrid"} and not has_gemini:
            raise HTTPException(status_code=400, detail=f"Engine '{req.engine}' requires a configured Gemini API key.")
        ocr_svc.active_ocr_engine = eng
    if req.model_target:
        ocr_svc.active_model_target = ocr_svc.normalize_model_target(req.model_target)
    await state.ws_manager.broadcast({"type": "ocr_engine_changed", "active_engine": ocr_svc.active_ocr_engine, "active_model_target": ocr_svc.active_model_target})
    return {"status": "success", "active_engine": ocr_svc.active_ocr_engine, "active_model_target": ocr_svc.active_model_target}
@router.post("/api/ocr/scan-direct")
async def scan_direct(request: Request, file: UploadFile = File(...), engine: Optional[str] = Form("auto"), model_target: Optional[str] = Form(None), pipeline_mode: Optional[str] = Form(None)):
    return await handle_scan_direct(request, file, engine, model_target, pipeline_mode)
@router.get("/api/dag/report/dag2")
async def get_dag2_performance_report():
    from services.performance_analyzer import analyze_dag2_performance_report
    from services.bundle_timing_telemetry import get_bundle_timeline
    report = analyze_dag2_performance_report(state.get_dag2_loop_history(), state.latest_telemetry)
    report["diagnostics_trace"] = state.get_project_diagnostics_trace()
    active_p = db.get_active_project() or {}
    report["bundle_timeline"] = get_bundle_timeline(
        bundle_id=active_p.get("bundle_id") or state.multipart_bundle_state.get("bundle_id") or None,
        include_loops=True,
        max_loops=300,
    )
    return report
@router.get("/api/dag/diagnostics-trace")
async def get_dag_diagnostics_trace_endpoint():
    from services.bundle_timing_telemetry import get_bundle_timeline
    active_p = db.get_active_project() or {}
    return {
        "status": "success",
        "diagnostics_trace": state.get_project_diagnostics_trace(),
        "bundle_timeline": get_bundle_timeline(
            bundle_id=active_p.get("bundle_id") or state.multipart_bundle_state.get("bundle_id") or None,
            include_loops=True,
            max_loops=300,
        ),
    }
@router.get("/api/dag/bundle-timeline")
async def get_dag_bundle_timeline_endpoint(bundle_id: Optional[str] = None, include_loops: bool = True, max_loops: int = 500):
    from services.bundle_timing_telemetry import get_bundle_timeline
    active_p = db.get_active_project() or {}
    resolved_bid = bundle_id or active_p.get("bundle_id") or state.multipart_bundle_state.get("bundle_id") or None
    return get_bundle_timeline(bundle_id=resolved_bid, include_loops=include_loops, max_loops=max_loops)
@router.get("/api/dag/bundle-timelines")
async def list_dag_bundle_timelines_endpoint():
    from services.bundle_timing_telemetry import list_bundle_timelines
    return {"status": "ok", "bundles": list_bundle_timelines()}
@router.post("/api/dag/diagnostics-trace/rebuild")
async def rebuild_dag_diagnostics_trace_endpoint():
    state.project_diagnostics_trace["backfilled_up_to_frame_count"] = 0
    return {"status": "success", "diagnostics_trace": state.get_project_diagnostics_trace()}
@router.post("/api/dag/report/dag2/clear")
async def clear_dag2_performance_report():
    state.clear_dag2_loop_history()
    return {"status": "success", "message": "DAG 2 loop performance history cleared"}
@router.get("/api/dag/report/dag2/accuracy")
def get_dag2_accuracy_audit():
    from services.accuracy_verifier import run_gemini_38_accuracy_audit
    return run_gemini_38_accuracy_audit(force_refresh=False)
@router.post("/api/dag/report/dag2/audit-accuracy")
def trigger_dag2_accuracy_audit():
    from services.accuracy_verifier import run_gemini_38_accuracy_audit
    return run_gemini_38_accuracy_audit(force_refresh=True)
@router.post("/api/projects/{project_id}/reference-markdown")
async def orchestration_upload_reference_markdown(project_id: str, request: Request, file_path: Optional[str] = None, path: Optional[str] = None):
    from routers.frames_document import upload_project_reference_markdown
    return await upload_project_reference_markdown(project_id=project_id, request=request, file_path=file_path, path=path)
@router.get("/api/projects/{project_id}/ground-truth-score")
async def orchestration_get_ground_truth_score(project_id: str, max_line: Optional[int] = None):
    from services.accuracy_verifier import score_against_reference_markdown
    return await asyncio.to_thread(score_against_reference_markdown, project_id=project_id, max_line=max_line)
@router.post("/api/projects/{project_id}/auto-heal-mismatches")
async def orchestration_auto_heal_mismatches(project_id: str, lines: Optional[str] = None, req: Optional[Dict[str, Any]] = None):
    from routers.frames_document import auto_heal_project_mismatches
    return await auto_heal_project_mismatches(project_id=project_id, lines=lines, req=req)
@router.get("/api/telemetry/key-events")
async def get_key_events_telemetry_endpoint(limit: int = 50, loop_id: Optional[str] = None):
    events = state.get_key_events_telemetry(limit=limit, loop_id=loop_id)
    return {"status": "success", "count": len(events), "events": events, "stats": state.latest_telemetry.get("key_event_stats", {})}
@router.post("/api/telemetry/key-events/clear")
async def clear_key_events_telemetry_endpoint():
    state.clear_key_events_telemetry()
    return {"status": "success", "message": "Key events telemetry buffer cleared"}
@router.get("/api/dag/mini-modals/detect")
async def api_detect_mini_modals(serial: Optional[str] = None):
    ser = await get_active_adb_serial(serial)
    return {"status": "success", "serial": ser, **detect_mini_modal_popups(await capture_external_screenshot(ser, max_cache_age_s=0.0, bypass_lock=True) if ser else None)}
@router.post("/api/dag/mini-modals/resolve")
async def api_resolve_mini_modals(payload: Optional[Dict[str, Any]] = None):
    payload = payload or {}
    ser = await get_active_adb_serial(payload.get("serial"))
    disp_id = payload.get("display_id") or await detect_external_display_id(ser)
    res = await resolve_and_dismiss_mini_modals(serial=ser, display_id=disp_id, caller_node=str(payload.get("caller_node", "manual_api")))
    return {"status": "success", "serial": ser, "display_id": disp_id, **{k: v for k, v in res.items() if k != "snapshot_bytes"}}
@router.post("/api/device/prepare-markdown-editor")
async def api_prepare_markdown_editor(payload: Optional[Dict[str, Any]] = None):
    from services.ui_automator_service import prepare_markdown_editor_window
    payload, ser = payload or {}, await get_active_adb_serial((payload or {}).get("serial"))
    if not ser:
        raise HTTPException(status_code=400, detail="No active Android device connected")
    res = await prepare_markdown_editor_window(serial=ser, display_id=payload.get("display_id") or await detect_external_display_id(ser))
    mp_state = state.sync_multipart_state_from_alignment(state.latest_alignment_status)
    await state.ws_manager.broadcast({"type": "alignment_status", "alignment": state.latest_alignment_status, "multipart_state": mp_state})
    return {**res, "alignment": state.latest_alignment_status, "multipart_state": mp_state}
@router.get("/api/dag/multipart/status")
async def api_get_multipart_status():
    return {"status": "success", "multipart_state": state.sync_multipart_state_from_alignment(), "alignment_file_name": state.latest_alignment_status.get("file_name", ""), "back_button_coords": state.latest_alignment_status.get("back_button_coords")}
@router.post("/api/dag/multipart/config")
async def api_update_multipart_config(payload: Dict[str, Any]):
    if "auto_chain_enabled" in payload:
        state.multipart_bundle_state["auto_chain_enabled"] = bool(payload["auto_chain_enabled"])
    mp_state = state.sync_multipart_state_from_alignment()
    await state.ws_manager.broadcast({"type": "multipart_transition_status", "multipart_state": mp_state})
    return {"status": "success", "multipart_state": mp_state}
@router.post("/api/dag/multipart/export-current")
async def api_export_current_markdown(payload: Optional[Dict[str, Any]] = None):
    payload = payload or {}
    rec = state.export_project_markdown_to_disk(project_id=payload.get("project_id"), explicit_file_name=payload.get("file_name"))
    await state.ws_manager.broadcast({"type": "markdown_part_exported", "export": rec, "multipart_state": state.multipart_bundle_state})
    return {"status": "success", "export": rec, "multipart_state": state.multipart_bundle_state}
@router.get("/api/dag/multipart/exports/{file_name}")
async def api_download_exported_markdown(file_name: str):
    exp_path = Path("c:/Projects/Small-Fling/storage/exports") / Path(file_name).name
    if not exp_path.exists():
        raise HTTPException(status_code=404, detail=f"Exported file '{exp_path.name}' not found")
    target_pid = None
    for item in state.multipart_bundle_state.get("exported_parts", []):
        if item.get("file_name") == exp_path.name:
            item["download_count"] = int(item.get("download_count") or 0) + 1
            target_pid = item.get("project_id")
            break
    if not target_pid:
        target_pid = state.get_current_project_id()
    if target_pid:
        try:
            updated_proj = db.increment_project_download_count(target_pid, "markdown")
            if updated_proj:
                await state.ws_manager.broadcast({
                    "type": "project_updated",
                    "project": updated_proj,
                    "projects": db.get_projects()
                })
        except Exception:
            pass
    try:
        await state.ws_manager.broadcast({"type": "multipart_transition_status", "multipart_state": state.multipart_bundle_state})
    except Exception:
        pass
    return PlainTextResponse(content=exp_path.read_text(encoding="utf-8"), media_type="text/markdown; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="{exp_path.name}"'})
@router.post("/api/dag/multipart/transition-next")
async def api_transition_next_multipart(payload: Optional[Dict[str, Any]] = None):
    global capture_loop_task
    payload = payload or {}
    res = await execute_dag_group_markdown_file_change(
        serial=payload.get("serial"),
        project_id=payload.get("project_id"),
        display_id=payload.get("display_id"),
        mode="switch_next",
        handoff_to_init=bool(payload.get("handoff_to_init", False)),
        handoff_to_phase3=bool(payload.get("handoff_to_phase3", True)),
        payload=payload,
    )
    if res.get("status") == "success" and not res.get("bundle_completed") and payload.get("auto_start_loop") and not getattr(state, "capture_loop_running", False):
        from services.dag_catalog_service import get_scope_config
        g3_cfg_t = get_scope_config("group", "part_capture_alignment")
        exec_mode_t = str(payload.get("execution_mode") or g3_cfg_t.get("execution_mode") or "decoupled_burst")
        state.capture_loop_running = True
        if exec_mode_t == "coupled_per_page":
            capture_loop_task = asyncio.create_task(run_continuous_capture_loop_worker(payload.get("serial")))
        else:
            capture_loop_task = asyncio.create_task(
                run_decoupled_continuous_part_worker(
                    serial=payload.get("serial"),
                    project_id=state.get_current_project_id(),
                    payload=payload,
                )
            )
        state.register_project_task(capture_loop_task, label="capture_loop", project_id=state.get_current_project_id())
        res["loop_started"] = True
        res["execution_mode"] = exec_mode_t
    return res
@router.post("/api/dag/multipart/predetermine-folder")
@router.post("/api/dag/multipart/scan-folder")
@router.post("/api/dag/multipart/bundle-detect")
async def api_predetermine_multipart_folder(payload: Optional[Dict[str, Any]] = None):
    payload = payload or {}
    res = await execute_dag_group_markdown_file_change(
        serial=payload.get("serial"),
        project_id=payload.get("project_id"),
        display_id=payload.get("display_id"),
        mode=str(payload.get("mode") or "scan_folder"),
        reopen_editor=bool(payload.get("reopen_editor", True)),
        force_rescan=bool(payload.get("force_rescan", True)),
        handoff_to_init=bool(payload.get("handoff_to_init", False)),
        payload=payload,
    )
    return res
@router.post("/api/dag/multipart/activate-part")
async def api_activate_multipart_part(payload: Optional[Dict[str, Any]] = None):
    payload = payload or {}
    part_num = int(payload.get("part_number") or 1)
    return await switch_active_bundle_part_and_resume(
        part_number=part_num,
        file_name=payload.get("file_name"),
        bundle_id=payload.get("bundle_id"),
        bundle_name=payload.get("bundle_name"),
        total_parts=payload.get("total_parts"),
        serial=payload.get("serial"),
        display_id=payload.get("display_id"),
        switch_device_file=bool(payload.get("switch_device_file", False)),
        resume_scan_if_running=bool(payload.get("resume_scan_if_running", False)),
        align_viewport_if_idle=bool(payload.get("align_viewport_if_idle", False)),
        abort_active_capture=bool(payload.get("abort_active_capture", False)),
        read_only_analyze=bool(payload.get("read_only_analyze", False)),
    )


@router.get("/api/diagnostics/dag-trace")
async def api_get_dag_trace(limit: int = 120, event: Optional[str] = None, node_id: Optional[str] = None):
    from services.dag_trace_logger import read_recent_dag_trace, DAG_TRACE_LOG_PATH
    entries = read_recent_dag_trace(limit=limit, event_filter=event, node_filter=node_id)
    return {
        "status": "ok",
        "log_path": str(DAG_TRACE_LOG_PATH),
        "count": len(entries),
        "entries": entries,
    }


class WorkspaceResumeCheckPayload(BaseModel):
    project_id: Optional[str] = None
    bundle_id: Optional[str] = None
    part_number: Optional[int] = None
    line_number: Optional[int] = None
    file_name: Optional[str] = None
    serial: Optional[str] = None


class WorkspaceResumeContinuePayload(BaseModel):
    action: str = "keep_uri_view_only"
    project_id: Optional[str] = None
    bundle_id: Optional[str] = None
    bundle_name: Optional[str] = None
    part_number: Optional[int] = None
    total_parts: Optional[int] = None
    file_name: Optional[str] = None
    desktop_first_line: Optional[int] = None
    desktop_last_line: Optional[int] = None
    target_line: Optional[int] = None
    start_capture: bool = True
    serial: Optional[str] = None


@router.post("/api/workspace/resume-check")
async def api_workspace_resume_check(payload: Optional[WorkspaceResumeCheckPayload] = None):
    """
    Compares the Web Studio's URI target (`project_id`, `bundle_id`, `part_number`, `line_number`)
    against the live Android Desktop Mode Teams Markdown editor content and gutter position.
    Returns `exact_match_resume` when aligned where capture left off, or `prompt_switch_to_desktop`
    when Teams is open on a different project, part, or line.
    """
    from services.workspace_resume_service import evaluate_uri_resume_alignment
    req = payload or WorkspaceResumeCheckPayload()
    return await evaluate_uri_resume_alignment(
        project_id=req.project_id,
        bundle_id=req.bundle_id,
        part_number=req.part_number,
        line_number=req.line_number,
        file_name=req.file_name,
        serial=req.serial,
    )


@router.post("/api/workspace/resume-align-and-continue")
async def api_workspace_resume_align_and_continue(payload: WorkspaceResumeContinuePayload):
    """
    Executes the chosen workspace resume action:
      - `resume_uri`: restores and resumes the URI project/part at the left-off line.
      - `switch_to_desktop`: switches to (or activates) the project/part open in Teams and
        continues capture aligned with the currently displayed Teams markdown editor line.
      - `keep_uri_view_only`: keeps the URL project open in view-only mode without modifying Teams.
    """
    from services.workspace_resume_service import execute_resume_align_and_continue
    try:
        return await execute_resume_align_and_continue(
            action=payload.action,
            project_id=payload.project_id,
            bundle_id=payload.bundle_id,
            bundle_name=payload.bundle_name,
            part_number=payload.part_number,
            total_parts=payload.total_parts,
            file_name=payload.file_name,
            desktop_first_line=payload.desktop_first_line,
            desktop_last_line=payload.desktop_last_line,
            target_line=payload.target_line,
            start_capture=payload.start_capture,
            serial=payload.serial,
        )
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))


@router.get("/api/dag/autonomous/status")
async def api_get_autonomous_all_bundles_status(include_matrix: bool = True):
    """Returns live status and full per-bundle / per-part `_map.json` verification matrix."""
    from services.autonomous_bundle_orchestrator import get_autonomous_orchestrator_status
    return await asyncio.to_thread(get_autonomous_orchestrator_status, include_matrix=bool(include_matrix))


@router.post("/api/dag/autonomous/reconcile-manifests")
async def api_reconcile_all_bundle_manifests(payload: Optional[Dict[str, Any]] = None):
    """Reconciles `_map.json` manifests: purges stale cross-bundle disk exports, re-homes misfiled frames, and creates missing part rows."""
    from services.autonomous_bundle_orchestrator import reconcile_all_bundle_manifests
    p = payload or {}
    return await asyncio.to_thread(
        reconcile_all_bundle_manifests,
        auto_rehome_misfiled_frames=bool(p.get("auto_rehome_misfiled_frames", True)),
    )


@router.post("/api/dag/autonomous/run-all")
async def api_start_autonomous_all_bundles(payload: Optional[Dict[str, Any]] = None):
    """Starts the continuous autonomous all-bundles DAG runner (capture + isolated G4 OCR + file-swarm + G5 verification)."""
    from services.autonomous_bundle_orchestrator import start_autonomous_all_bundles_background
    p = payload or {}
    return start_autonomous_all_bundles_background(
        session_id=p.get("session_id"),
        bundle_ids=p.get("bundle_ids"),
        run_capture=bool(p.get("run_capture", True)),
        run_ocr_and_verify=bool(p.get("run_ocr_and_verify", True)),
        max_passes=int(p.get("max_passes", 3) or 3),
        serial=p.get("serial"),
    )


@router.post("/api/dag/autonomous/stop")
async def api_stop_autonomous_all_bundles():
    """Requests clean cancellation of the autonomous all-bundles DAG runner."""
    from services.autonomous_bundle_orchestrator import request_stop_autonomous_orchestrator
    return request_stop_autonomous_orchestrator()
