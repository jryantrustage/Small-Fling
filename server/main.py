import asyncio
import json
import os
import sys
from datetime import datetime
from typing import Optional, Dict, Any
# Trigger hot reload: neutralized tactile background fixes, eliminated task resize & keyevent 111 on display 3
# Ensure standard output can handle UTF-8 / emojis on Windows without cp1252 encoding crashes
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

from fastapi import FastAPI, WebSocket, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.encoders import jsonable_encoder
from fastapi.middleware.cors import CORSMiddleware

import config
import db
from models import ConfigRequest, ResetStateRequest
from services import state
from services.runtime_diagnostics import (
    event_loop_watchdog_loop,
    finish_inflight,
    get_process_memory_mb,
    get_runtime_diagnostics_snapshot,
    install_asyncio_exception_handler,
    offload_uvicorn_loggers_to_queue,
    record_error,
    register_inflight,
    setup_backend_logging,
)
from services.windows_proactor_resilience import install_windows_proactor_accept_guard
from services.adb_service import (
    ensure_adb_keyboard_closed,
    calibrate_display_dpi,
    alignment_monitor_loop,
    awake_keepalive_loop,
    get_device_info,
)
from services import ocr_service as ocr_svc
from services.ocr_service import (
    check_ollama_status,
    active_pipeline_mode,
    active_model_target,
    active_ocr_engine,
    connection_stats,
)
from routers import (
    device,
    navigation,
    projects,
    frames_document,
    orchestration,
    classifiers,
    kiosk,
    analyzer_sandbox,
    sessions,
    platform_registry,
)
from services.session_manager import (
    reset_current_session_id,
    sanitize_session_id,
    session_manager,
    set_current_session_id,
)

from contextlib import asynccontextmanager
import numpy as np
from fastapi.encoders import ENCODERS_BY_TYPE

def _register_numpy_encoders():
    def _subclasses(cls):
        for s in cls.__subclasses__():
            yield s
            yield from _subclasses(s)
    try:
        for t in _subclasses(np.generic):
            if issubclass(t, np.bool_):
                ENCODERS_BY_TYPE[t] = bool
            elif issubclass(t, np.integer):
                ENCODERS_BY_TYPE[t] = int
            elif issubclass(t, np.floating):
                ENCODERS_BY_TYPE[t] = float
        ENCODERS_BY_TYPE[np.ndarray] = lambda x: x.tolist()
    except Exception as e:
        print(f"Note: error registering numpy encoders: {e}")

_register_numpy_encoders()

db.init_db()
logger = setup_backend_logging()
install_windows_proactor_accept_guard()

@asynccontextmanager
async def lifespan(app: FastAPI):
    tasks = []
    install_windows_proactor_accept_guard()
    offload_uvicorn_loggers_to_queue()
    install_asyncio_exception_handler()
    try:
        tasks.append(asyncio.create_task(event_loop_watchdog_loop()))
        tasks.append(asyncio.create_task(state.warmup_startup_ocr_and_wrap_state()))
        tasks.append(asyncio.create_task(get_device_info()))
        tasks.append(asyncio.create_task(ensure_adb_keyboard_closed()))
        tasks.append(asyncio.create_task(calibrate_display_dpi()))
        tasks.append(asyncio.create_task(alignment_monitor_loop()))
        tasks.append(asyncio.create_task(awake_keepalive_loop()))
        from services.device_monitor_service import pipeline_monitor_loop
        tasks.append(asyncio.create_task(pipeline_monitor_loop()))
    except Exception as e:
        logger.error("Lifespan startup task error: %s", e)
    yield
    # Clean shutdown: log shutdown, cancel background loops, and close all WebSockets
    logger.info("FastAPI lifespan shutdown initiated (pid=%s)", os.getpid() if "os" in globals() else "?")
    for t in tasks:
        t.cancel()
    try:
        await state.ws_manager.close_all()
    except Exception:
        pass

app = FastAPI(title="Rehydrate Frame & Verification Server", version="2.5.0", lifespan=lifespan)
# Reload trigger: 2026-11-04-v4

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def session_context_middleware(request: Request, call_next):
    raw_sid = (
        request.headers.get("X-Rehydrate-Session")
        or request.headers.get("x-rehydrate-session")
        or request.headers.get("X-Small-Fling-Session")
        or request.headers.get("x-small-fling-session")
        or request.query_params.get("session_id")
        or "default"
    )
    sid = sanitize_session_id(raw_sid)
    tok = set_current_session_id(sid)
    try:
        # Fast O(1) in-memory lookup on event loop for existing sessions; offload new-session
        # creation & SQLite hydration to a worker thread so middleware never stalls the loop.
        ctx = session_manager.get_session(sid)
        if ctx is not None and not ctx.terminated:
            ctx.touch()
        else:
            from services.session_manager import run_in_session_thread
            await run_in_session_thread(session_manager.get_or_create_session, sid, touch=True)
        response = await call_next(request)
        response.headers["X-Rehydrate-Session"] = sid
        return response
    finally:
        reset_current_session_id(tok)


@app.middleware("http")
async def runtime_diagnostics_middleware(request: Request, call_next):
    import time as _t
    req_id = register_inflight(request.method, request.url.path, request.url.query)
    t0 = _t.perf_counter()
    try:
        response = await call_next(request)
        finish_inflight(req_id, response.status_code, (_t.perf_counter() - t0) * 1000.0)
        return response
    except Exception as exc:
        finish_inflight(req_id, 500, (_t.perf_counter() - t0) * 1000.0, error_msg=repr(exc))
        raise

def _sanitize_for_json(obj):
    try:
        return jsonable_encoder(obj)
    except Exception:
        if isinstance(obj, dict):
            return {str(k): _sanitize_for_json(v) for k, v in obj.items()}
        elif isinstance(obj, (list, tuple, set)):
            return [_sanitize_for_json(v) for v in obj]
        elif hasattr(obj, "item"):
            try:
                return obj.item()
            except Exception:
                return str(obj)
        return str(obj)

@app.exception_handler(HTTPException)
async def custom_http_exception_handler(request: Request, exc: HTTPException):
    headers = getattr(exc, "headers", None)
    sanitized = _sanitize_for_json(exc.detail)
    msg = sanitized.get("message") if isinstance(sanitized, dict) else str(sanitized)
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "status": "error",
            "detail": sanitized,
            "message": msg
        },
        headers=headers,
    )

@app.exception_handler(Exception)
async def custom_generic_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled server exception on %s %s: %s", request.method, request.url.path, exc)
    record_error("unhandled_http_exception", f"{request.method} {request.url.path}: {exc}")
    err_str = str(exc) or "Internal Server Error"
    return JSONResponse(
        status_code=500,
        content={
            "status": "error",
            "detail": err_str,
            "message": f"Server error: {err_str}"
        }
    )

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    raw_sid = (
        websocket.query_params.get("session_id")
        or websocket.headers.get("x-rehydrate-session")
        or websocket.headers.get("x-small-fling-session")
        or "default"
    )
    sid = sanitize_session_id(raw_sid)
    lite_mode = str(websocket.query_params.get("lite") or "").strip().lower() in ("1", "true", "yes")
    tok = set_current_session_id(sid)
    await state.ws_manager.connect(websocket, session_id=sid, lite=lite_mode)
    try:
        await state.ws_manager.broadcast_all({
            "type": "sessions_updated",
            "sessions": session_manager.list_sessions(),
        })
    except Exception:
        pass
    try:
        while True:
            data = await websocket.receive_text()
            try:
                if json.loads(data).get("type") == "ping":
                    await asyncio.wait_for(
                        websocket.send_text(json.dumps({"type": "pong", "session_id": sid, "timestamp": datetime.now().isoformat()})),
                        timeout=state.ws_manager.send_timeout_s,
                    )
            except asyncio.TimeoutError:
                state.ws_manager._evict_and_abort(websocket, reason="pong send timeout")
                break
            except Exception:
                pass
    except Exception:
        pass
    finally:
        state.ws_manager.disconnect(websocket)
        reset_current_session_id(tok)
        try:
            await state.ws_manager.broadcast_all({
                "type": "sessions_updated",
                "sessions": session_manager.list_sessions(),
            })
        except Exception:
            pass

# ─── CORE SYSTEM ENDPOINTS ──────────────────────────────────────────────────

@app.get("/api/health")
async def health():
    mem = get_process_memory_mb()
    return {
        "status": "healthy",
        "has_api_key": bool(config.GEMINI_API_KEY),
        "total_lines": len(state.document_lines),
        "total_frames": len(state.captured_frames),
        "pending_recaptures": len(state.recapture_queue),
        "token_stats": state.get_clean_token_stats() if hasattr(state, "get_clean_token_stats") else state.token_stats,
        "is_pacing": state.latest_telemetry.get("is_pacing", False),
        "memory_mb": mem["rss_mb"],
        "private_memory_mb": mem["private_mb"],
        "active_threads": mem["active_threads"],
    }


@app.get("/api/diagnostics/runtime")
async def get_runtime_diagnostics():
    """Returns live process memory, event-loop lag stalls, in-flight requests, slow requests & recent error logs."""
    return get_runtime_diagnostics_snapshot()

@app.get("/api/status")
async def get_system_status():
    ollama_status = await asyncio.to_thread(check_ollama_status)
    p = db.get_active_project()
    return {
        "status": "online",
        "timestamp": datetime.now().isoformat(),
        "active_project": p,
        "pipeline_mode": active_pipeline_mode,
        "model_target": active_model_target,
        "ocr_engine": active_ocr_engine,
        "models": {
            "ollama_vision_model": config.OLLAMA_VISION_MODEL,
            "ollama_coder_model": config.OLLAMA_CODER_MODEL,
            "gemini_primary_model": config.GEMINI_PRIMARY_MODEL
        },
        "ollama": {
            "available": ollama_status["available"],
            "url": config.OLLAMA_URL,
            "vision_model": config.OLLAMA_VISION_MODEL,
            "coder_model": config.OLLAMA_CODER_MODEL,
            "latency_ms": ollama_status["latency_ms"],
            "models": ollama_status["models"],
            "error": ollama_status["error"]
        },
        "gemini": {
            "configured": bool(config.GEMINI_API_KEY),
            "api_key_preview": config.get_api_key_preview()
        },
        "metrics": state.get_document_metrics(),
        "telemetry": state.get_fresh_telemetry(),
        "token_stats": state.token_stats,
        "connection_stats": connection_stats,
        "stitching_stats": state.ocr_engine.stitcher.stitch_stats if hasattr(state.ocr_engine, "stitcher") else {}
    }

@app.get("/api/config")
async def get_config():
    ocr_svc.sync_pipeline_mode_with_keys()
    guard_snap = {}
    try:
        from services.adb_service import get_teams_pin_lockout_guard
        guard_snap = get_teams_pin_lockout_guard()
    except Exception:
        pass
    return {
        "api_key_configured": bool(config.GEMINI_API_KEY),
        "api_key_preview": config.get_api_key_preview(),
        "auto_enter_pin": config.AUTO_ENTER_PIN,
        "device_pin_configured": bool(config.DEVICE_PIN),
        "device_pin": config.DEVICE_PIN,
        "teams_pin": config.TEAMS_PIN,
        "phone_unlock_pin": config.PHONE_UNLOCK_PIN,
        "teams_pin_guard": guard_snap,
    }

@app.post("/api/config")
async def set_config(req: ConfigRequest):
    key = req.api_key if req.api_key is not None else req.gemini_api_key
    new_teams_pin = req.teams_pin if req.teams_pin is not None else req.device_pin
    config.update_config(
        api_key=key,
        auto_enter_pin=req.auto_enter_pin,
        device_pin=new_teams_pin,
        teams_pin=new_teams_pin,
        phone_unlock_pin=req.phone_unlock_pin,
    )
    if new_teams_pin is not None and new_teams_pin.strip():
        try:
            from services.adb_service import reset_teams_pin_lockout_guard
            reset_teams_pin_lockout_guard("Teams PIN updated in Settings")
        except Exception:
            pass
    if key is not None:
        ocr_svc.sync_pipeline_mode_with_keys()
    await state.ws_manager.broadcast({
        "type": "config_updated",
        "auto_enter_pin": config.AUTO_ENTER_PIN,
        "device_pin": config.DEVICE_PIN,
        "teams_pin": config.TEAMS_PIN,
        "phone_unlock_pin": config.PHONE_UNLOCK_PIN,
        "pipeline_mode": ocr_svc.active_pipeline_mode,
        "mode": ocr_svc.active_pipeline_mode,
        "model_target": ocr_svc.active_model_target,
        "ocr_engine": ocr_svc.active_ocr_engine,
        "engine": ocr_svc.active_ocr_engine,
        "gemini_available": bool(config.GEMINI_API_KEY)
    })
    return {
        "status": "success",
        "message": "Configuration updated.",
        "auto_enter_pin": config.AUTO_ENTER_PIN,
        "device_pin": config.DEVICE_PIN,
        "teams_pin": config.TEAMS_PIN,
        "phone_unlock_pin": config.PHONE_UNLOCK_PIN,
    }

@app.post("/api/security/enter-pin")
async def manual_enter_pin(payload: Optional[Dict[str, Any]] = None):
    """
    Explicitly dispatches one-shot PIN entry on the device under manual user control.
    Prevents account lockouts by ensuring user observes and confirms the action.
    """
    body = payload or {}
    serial = body.get("serial")
    explicit_pin = str(body.get("pin") or "").strip()
    if explicit_pin:
        config.update_config(device_pin=explicit_pin, teams_pin=explicit_pin)
    from classifiers.base import ClassifierContext
    from classifiers.editor_classifiers import PinCodeRequestedClassifier
    classifier = PinCodeRequestedClassifier()
    ctx = ClassifierContext(
        serial=serial,
        metadata={
            "force_enter_pin": True,
            "reset_lockout_guard": bool(body.get("reset_lockout_guard", True)),
            "pin": explicit_pin or config.TEAMS_PIN or config.DEVICE_PIN,
        },
    )
    fix_res = await classifier.fix(ctx)
    await state.ws_manager.broadcast({
        "type": "pin_entry_executed",
        "success": fix_res.success,
        "message": fix_res.message,
        "actions": fix_res.actions_taken
    })
    return fix_res.to_dict()

@app.get("/api/security/pin-status")
async def get_pin_status(serial: Optional[str] = None):
    """Checks all 4 dual-display Teams biometric/PIN screen states & lockout guard status."""
    from classifiers.base import ClassifierContext
    from classifiers.editor_classifiers import PinCodeRequestedClassifier
    from services.adb_service import get_teams_pin_lockout_guard
    classifier = PinCodeRequestedClassifier()
    ctx = ClassifierContext(serial=serial)
    detect_res = await classifier.detect(ctx)
    meta = detect_res.metadata or {}
    return {
        "status": "success",
        "pin_prompt_active": detect_res.issue_detected,
        "auto_enter_pin": config.AUTO_ENTER_PIN,
        "device_pin": config.DEVICE_PIN,
        "teams_pin": config.TEAMS_PIN,
        "phone_unlock_pin": config.PHONE_UNLOCK_PIN,
        "screen_state": meta.get("screen_state", "clear"),
        "screen_state_label": meta.get("screen_state_label", "No Auth Prompt (Ready)"),
        "desktop_teams_pin_needed_white": bool(meta.get("desktop_teams_pin_needed_white", False)),
        "phone_fingerprint_prompt_detected": bool(meta.get("phone_fingerprint_prompt_detected", False)),
        "desktop_all_white_pin_prompt_detected": bool(meta.get("desktop_all_white_pin_prompt_detected", False)),
        "desktop_incorrect_pin_detected": bool(meta.get("desktop_incorrect_pin_detected", False)),
        "pin_error_detected": bool(meta.get("pin_error_detected", False)),
        "error_text": meta.get("error_text"),
        "teams_pin_guard": meta.get("teams_pin_guard") or get_teams_pin_lockout_guard(),
        "details": detect_res.details,
    }

@app.get("/api/token-stats")
async def get_token_stats():
    return {
        "server_tokens": {
            "prompt_tokens": state.token_stats.get("total_prompt_tokens", 0),
            "candidates_tokens": state.token_stats.get("total_candidates_tokens", 0),
            "total_tokens": state.token_stats.get("total_tokens", 0),
            "api_calls": state.token_stats.get("total_api_calls", 0),
            "estimated_cost_usd": state.token_stats.get("estimated_cost_usd", 0.0)
        },
        "mobile_tokens": state.token_stats.get("mobile_tokens", {}),
        "total_tokens": state.token_stats.get("total_tokens", 0) + state.token_stats.get("mobile_tokens", {}).get("total_tokens", 0)
    }

@app.post("/api/reset-state")
async def reset_state(payload: Optional[ResetStateRequest] = None):
    from routers.dag_helpers import stop_background_processes_for_project_deletion
    await stop_background_processes_for_project_deletion(
        stop_all_global=True,
        reason="Application state reset",
    )
    tlines = payload.target_total_lines if payload and payload.target_total_lines is not None else config.TARGET_TOTAL_LINES
    state.document_lines.clear()
    state.captured_frames.clear()
    state.recapture_queue.clear()
    state.reset_multipart_and_codescan_state(
        preserve_auto_chain=True,
        clear_alignment_filename=True,
        remove_manifest_png=True,
        persist_trace=True,
    )
    state.token_stats.update({
        "total_prompt_tokens": 0, "total_candidates_tokens": 0, "total_tokens": 0,
        "total_api_calls": 0, "estimated_cost_usd": 0.0,
        "mobile_tokens": {"prompt_tokens": 0, "candidates_tokens": 0, "total_tokens": 0}
    })
    state.latest_telemetry.update({
        "device_id": "idle", "is_pacing": False, "current_page": 0,
        "current_top_line": 0, "current_bottom_line": 0, "target_total_lines": tlines,
        "dwell_countdown_ms": 0, "phase": "IDLE", "status_message": "Rehydrate Studio ready",
        "last_heartbeat": None, "keyboard_visible": False
    })
    # Reset DAG nodes to clean idle state
    if "nodes" in state.dag_state:
        state.dag_state["nodes"]["init_end"].update({"status": "idle", "total_lines": tlines})
        state.dag_state["nodes"]["reset_home"].update({"status": "idle", "verified": False})
        state.dag_state["nodes"]["frame_acquire"].update({"status": "idle", "page": 1})
        state.dag_state["nodes"]["frame_ocr"].update({"status": "idle", "top_line": 0, "bottom_line": 0, "extracted_line_count": 0})
        state.dag_state["nodes"]["arrow_down"].update({"status": "idle"})
        state.dag_state["nodes"]["verification_trigger"].update({"status": "idle", "loop_count": 0, "is_complete": False})
    state.dag_state["current_active_node"] = None
    await state.ws_manager.broadcast({"type": "multipart_transition_status", "multipart_state": state.multipart_bundle_state})
    await state.ws_manager.broadcast({"type": "dag_updated", "dag": state.dag_state, "telemetry": state.latest_telemetry})

    state.save_persisted_state()
    return {
        "status": "success",
        "message": f"Reset to clean state (target {tlines} lines).",
        "multipart_state": state.multipart_bundle_state,
    }

# ─── ROUTER MOUNTING ────────────────────────────────────────────────────────

app.include_router(device.router)
app.include_router(navigation.router)
app.include_router(projects.router)
app.include_router(frames_document.router)
app.include_router(orchestration.router)
app.include_router(classifiers.router)
app.include_router(kiosk.router)
app.include_router(analyzer_sandbox.router)
app.include_router(sessions.router)
app.include_router(platform_registry.router)

if __name__ == "__main__":
    import os
    import uvicorn
    import time
    import subprocess

    os.chdir(str(config.SERVER_DIR))
    is_debug = sys.gettrace() is not None or "debugpy" in sys.modules
    reload_enabled = os.environ.get("UVICORN_RELOAD", "0") == "1"

    uvicorn_kwargs = {
        "host": config.SERVER_HOST,
        "port": config.SERVER_PORT,
        "timeout_graceful_shutdown": 1,
        # Keep server-side HTTP/1.1 keep-alive strictly above Vite's client idle-socket
        # eviction window (3.5s) to prevent stale-socket "Error: socket hang up" races.
        "timeout_keep_alive": 65,
        "backlog": 2048,
    }
    if reload_enabled:
        uvicorn_kwargs["reload"] = True
        uvicorn_kwargs["reload_dirs"] = [str(config.SERVER_DIR)]
        uvicorn_kwargs["reload_includes"] = ["*.py"]
        uvicorn_kwargs["reload_excludes"] = ["*/storage/*", "storage/*", "storage/**", "*/data/*", "data/*", "*.db*", "*.json", "*.log", "__pycache__"]

    max_retries = 4
    uvicorn_target = "main:app" if reload_enabled else app
    for attempt in range(max_retries):
        try:
            uvicorn.run(uvicorn_target, **uvicorn_kwargs)
            break
        except OSError as e:
            is_port_in_use = getattr(e, "winerror", None) in (10048, 10013) or getattr(e, "errno", None) in (10048, 10013)
            if is_port_in_use and attempt < max_retries - 1:
                print(f"[RETRY] Port {config.SERVER_PORT} busy or releasing during restart. Retrying in 1s (attempt {attempt + 1}/{max_retries})...")
                try:
                    exclude_pids = [str(os.getpid())]
                    if os.environ.get("REHYDRATE_FASTAPI_SUPERVISED") == "1" or os.environ.get("SMALL_FLING_FASTAPI_SUPERVISED") == "1":
                        ppid = os.getppid()
                        if ppid and ppid > 0:
                            exclude_pids.append(str(ppid))
                    subprocess.run(
                        [
                            "powershell",
                            "-NoProfile",
                            "-ExecutionPolicy",
                            "Bypass",
                            "-File",
                            str(config.PROJECT_ROOT / "scripts" / "free_ports.ps1"),
                            "-Ports",
                            str(config.SERVER_PORT),
                            "-ExcludePids",
                            ",".join(exclude_pids),
                        ],
                        timeout=6,
                        capture_output=True
                    )
                except Exception:
                    pass
                time.sleep(1)
            else:
                if is_port_in_use:
                    print(f"[ERROR] Port {config.SERVER_PORT} is in use or blocked by access permissions.")
                    sys.exit(1)
                else:
                    raise
