"""
REST API for managing concurrent Rehydrate browser sessions.

Supports listing all active sessions, starting new isolated sessions, renaming /
switching a session's active project or device, stopping all pipelines in a
specific session, and terminating sessions cleanly.
"""

from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

import config
import db
from services import state
from services.session_manager import (
    DEFAULT_SESSION_ID,
    get_current_session_id,
    reset_current_session_id,
    run_in_session_thread,
    sanitize_session_id,
    session_manager,
    set_current_session_id,
)

router = APIRouter(tags=["Sessions"])


class SessionCreateRequest(BaseModel):
    name: Optional[str] = None
    active_project_id: Optional[str] = None
    device_model: Optional[str] = None
    device_serial: Optional[str] = None


class SessionUpdateRequest(BaseModel):
    name: Optional[str] = None
    active_project_id: Optional[str] = None
    device_model: Optional[str] = None
    device_serial: Optional[str] = None


async def _broadcast_sessions_updated() -> None:
    try:
        sessions = await run_in_session_thread(session_manager.list_sessions)
        await state.ws_manager.broadcast_all({
            "type": "sessions_updated",
            "sessions": sessions,
        })
    except Exception:
        pass


@router.get("/api/sessions")
async def list_sessions_endpoint():
    cur_sid = get_current_session_id()
    def _load() -> Any:
        session_manager.get_or_create_session(cur_sid, touch=True)
        return session_manager.list_sessions(current_session_id=cur_sid)
    sessions = await run_in_session_thread(_load)
    cap_stage = next((s for s in sessions if s.get("stage_role") == "capturing"), None)
    return {
        "status": "success",
        "current_session_id": cur_sid,
        "capturing_session_id": cap_stage.get("session_id") if cap_stage else None,
        "capturing_project_id": cap_stage.get("capturing_project_id") if cap_stage else None,
        "capturing_project_name": cap_stage.get("active_project_name") if cap_stage else None,
        "is_capture_active": bool(cap_stage and cap_stage.get("is_any_dag_running")),
        "sessions": sessions,
    }


@router.get("/api/sessions/database/status")
async def get_sessions_database_status():
    from services.session_db_manager import session_db_manager
    def _load() -> Dict[str, Any]:
        backend = session_db_manager.resolve_backend()
        return {
            "status": "success",
            "db_backend": backend,
            "control_db": config.POSTGRES_CONTROL_DB if backend == "postgres" else str(session_db_manager._control_sqlite_path()),
            "registered_sessions": session_db_manager.list_registered_sessions(),
        }
    return await run_in_session_thread(_load)


@router.get("/api/sessions/{session_id}/database")
async def get_session_database_overview_endpoint(session_id: str):
    from services.session_db_manager import session_db_manager
    sid = sanitize_session_id(session_id)
    ctx = session_manager.get_session(sid)
    if ctx is None or ctx.terminated:
        raise HTTPException(status_code=404, detail=f"Session '{session_id}' not found")
    overview = await run_in_session_thread(session_db_manager.get_session_database_overview, sid)
    return {
        "status": "success",
        "database": overview,
    }


@router.post("/api/sessions")
async def create_session_endpoint(req: Optional[SessionCreateRequest] = None):
    req = req or SessionCreateRequest()
    if req.active_project_id and not (await run_in_session_thread(db.get_project, req.active_project_id)):
        raise HTTPException(status_code=404, detail="Target active_project_id not found")
    def _create():
        ctx = session_manager.create_new_session(
            name=req.name,
            active_project_id=req.active_project_id,
            device_model=req.device_model,
            device_serial=req.device_serial,
        )
        return (
            ctx.to_summary_dict(current_session_id=ctx.session_id),
            session_manager.list_sessions(current_session_id=get_current_session_id()),
        )
    summary, all_sessions = await run_in_session_thread(_create)
    await _broadcast_sessions_updated()
    return {
        "status": "success",
        "session": summary,
        "sessions": all_sessions,
    }


@router.get("/api/sessions/{session_id}")
async def get_session_endpoint(session_id: str):
    sid = sanitize_session_id(session_id)
    ctx = session_manager.get_session(sid)
    if ctx is None or ctx.terminated:
        raise HTTPException(status_code=404, detail=f"Session '{session_id}' not found")
    summary = await run_in_session_thread(ctx.to_summary_dict, current_session_id=get_current_session_id())
    return {
        "status": "success",
        "session": summary,
    }


@router.patch("/api/sessions/{session_id}")
async def update_session_endpoint(session_id: str, req: SessionUpdateRequest):
    sid = sanitize_session_id(session_id)
    if req.active_project_id and not db.get_project(req.active_project_id):
        raise HTTPException(status_code=404, detail="Target active_project_id not found")
    ctx = session_manager.update_session(
        sid,
        name=req.name,
        active_project_id=req.active_project_id,
        device_model=req.device_model,
        device_serial=req.device_serial,
    )
    if ctx is None:
        raise HTTPException(status_code=404, detail=f"Session '{session_id}' not found")
    await _broadcast_sessions_updated()
    return {
        "status": "success",
        "session": ctx.to_summary_dict(current_session_id=get_current_session_id()),
        "sessions": session_manager.list_sessions(current_session_id=get_current_session_id()),
    }


@router.post("/api/sessions/{session_id}/stop")
async def stop_session_pipelines_endpoint(session_id: str):
    sid = sanitize_session_id(session_id)
    ctx = session_manager.get_session(sid)
    if ctx is None or ctx.terminated:
        raise HTTPException(status_code=404, detail=f"Session '{session_id}' not found")
    from routers.dag_helpers import stop_all_dag_groups

    tok = set_current_session_id(sid)
    try:
        stop_res = await stop_all_dag_groups(reason=f"Stopped via Session Manager ({ctx.name})")
    finally:
        reset_current_session_id(tok)
    await _broadcast_sessions_updated()
    return {
        "status": "success",
        "session_id": sid,
        "stop_result": stop_res,
        "sessions": session_manager.list_sessions(current_session_id=get_current_session_id()),
    }


@router.delete("/api/sessions/{session_id}")
async def terminate_session_endpoint(session_id: str):
    sid = sanitize_session_id(session_id)
    ctx = session_manager.get_session(sid)
    if ctx is None:
        raise HTTPException(status_code=404, detail=f"Session '{session_id}' not found")

    from routers.dag_helpers import stop_all_dag_groups

    tok = set_current_session_id(sid)
    try:
        stop_res = await stop_all_dag_groups(reason=f"Session '{ctx.name}' terminated by user")
    finally:
        reset_current_session_id(tok)

    if sid != DEFAULT_SESSION_ID:
        await state.ws_manager.close_session(sid, reason=f"Session '{ctx.name}' terminated")
    cleanup_res = session_manager.remove_session_with_cleanup(sid)
    await _broadcast_sessions_updated()
    if cleanup_res.get("deleted_project_ids") or cleanup_res.get("deleted_bundle_ids"):
        try:
            await state.ws_manager.broadcast_all({
                "type": "projects_updated",
                "projects": db.get_projects(),
                "deleted_project_ids": cleanup_res.get("deleted_project_ids", []),
                "deleted_bundle_ids": cleanup_res.get("deleted_bundle_ids", []),
                "terminated_session_id": sid,
            })
        except Exception:
            pass
    return {
        "status": "success",
        "terminated_session_id": sid,
        "was_default_reset": sid == DEFAULT_SESSION_ID,
        "deleted_descendants": cleanup_res,
        "stop_result": stop_res,
        "sessions": session_manager.list_sessions(current_session_id=get_current_session_id()),
    }


@router.delete("/api/sessions/{session_id}/projects")
async def delete_all_session_projects_endpoint(session_id: str):
    """Deletes all projects and project-related backend database content belonging to `session_id`."""
    sid = sanitize_session_id(session_id)
    ctx = session_manager.get_session(sid)
    if ctx is None or ctx.terminated:
        raise HTTPException(status_code=404, detail=f"Session '{session_id}' not found")

    from routers.dag_helpers import stop_all_dag_groups

    tok = set_current_session_id(sid)
    try:
        stop_res = await stop_all_dag_groups(reason=f"All projects cleared for session '{ctx.name}'")
    finally:
        reset_current_session_id(tok)

    cleanup_res = session_manager.delete_all_projects_for_session(sid)
    await _broadcast_sessions_updated()
    remaining_projects = db.get_projects()
    try:
        await state.ws_manager.broadcast_all({
            "type": "session_projects_cleared",
            "session_id": sid,
            "deleted_project_ids": cleanup_res.get("deleted_project_ids", []),
            "deleted_bundle_ids": cleanup_res.get("deleted_bundle_ids", []),
            "projects": remaining_projects,
        })
        await state.ws_manager.broadcast_all({
            "type": "projects_updated",
            "projects": remaining_projects,
            "deleted_project_ids": cleanup_res.get("deleted_project_ids", []),
            "deleted_bundle_ids": cleanup_res.get("deleted_bundle_ids", []),
            "session_id": sid,
        })
        await state.ws_manager.broadcast({
            "type": "frames_purged",
            "frames": [],
        }, session_id=sid)
    except Exception:
        pass

    return {
        "status": "success",
        "session_id": sid,
        "deleted_projects": cleanup_res,
        "projects": remaining_projects,
        "stop_result": stop_res,
        "sessions": session_manager.list_sessions(current_session_id=get_current_session_id()),
    }


@router.delete("/api/sessions")
async def delete_all_sessions_endpoint():
    """
    Deletes ALL sessions and clears all related backend database content:
    projects, maps, files, frames, dynamic per-project tables, dynamic session databases,
    and persisted workflow/telemetry data. Leaves a fresh, clean Primary Session (`default`).
    """
    from routers.dag_helpers import stop_all_dag_groups

    all_cur = session_manager.list_sessions()
    stop_results: Dict[str, Any] = {}
    for s in all_cur:
        sid = s["session_id"]
        tok = set_current_session_id(sid)
        try:
            stop_results[sid] = await stop_all_dag_groups(reason="All sessions deleted by user")
        except Exception:
            pass
        finally:
            reset_current_session_id(tok)
        if sid != DEFAULT_SESSION_ID:
            try:
                await state.ws_manager.close_session(sid, reason="All sessions deleted by user")
            except Exception:
                pass

    cleanup_res = session_manager.delete_all_sessions()
    await _broadcast_sessions_updated()
    try:
        await state.ws_manager.broadcast_all({
            "type": "all_sessions_deleted",
            "deleted_session_ids": cleanup_res.get("deleted_session_ids", []),
            "deleted_project_ids": cleanup_res.get("deleted_project_ids", []),
            "projects": [],
            "sessions": session_manager.list_sessions(current_session_id=DEFAULT_SESSION_ID),
        })
        await state.ws_manager.broadcast_all({
            "type": "projects_updated",
            "projects": [],
            "deleted_project_ids": cleanup_res.get("deleted_project_ids", []),
            "deleted_bundle_ids": cleanup_res.get("deleted_bundle_ids", []),
        })
        await state.ws_manager.broadcast_all({
            "type": "frames_purged",
            "frames": [],
        })
    except Exception:
        pass

    return {
        "status": "success",
        "cleanup": cleanup_res,
        "stop_results": stop_results,
        "projects": [],
        "sessions": session_manager.list_sessions(current_session_id=DEFAULT_SESSION_ID),
    }
