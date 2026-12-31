import asyncio
import base64
import inspect
import io
import json
import re
import time
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Tuple, Optional, Dict, Any, List
from fastapi import APIRouter, Body, HTTPException, Request, Response, UploadFile, File
from fastapi.responses import PlainTextResponse

import config
import db
from models import ProjectCreateRequest, ProjectDeviceSettingsRequest
from services import state
from services.adb_service import (
    get_active_adb_serial,
    send_hid_keycombination,
    capture_external_screenshot,
    auto_fix_viewport,
    get_device_info,
    DEVICE_PROFILES,
    extract_device_hardware_specs,
    run_adb_shell,
    dismiss_keyboard,
    get_display_dimensions,
    detect_external_display_id,
)

try:
    from server.routers.orchestration import execute_dag_group_initialize
except ImportError:
    from routers.orchestration import execute_dag_group_initialize

router = APIRouter(tags=["Projects"])

_PROJECTS_LIST_JSON_CACHE: Dict[str, Any] = {"key": None, "ts": 0.0, "raw": None}
_PROJECTS_HTTP_DROP_RAW_JSON_KEYS = (
    "part_header_json",
    "codescan_index_json",
    "directory_structure_json",
    "p0_verification_json",
)
_PART_HEADER_HTTP_DROP_REDUNDANT_KEYS = (
    "correlation",
    "codescan_index",
    "directory_structure",
    "directory_structure_file_ranges",
)


def _slim_project_for_list_api(proj: Dict[str, Any]) -> Dict[str, Any]:
    """Drops redundant raw *_json duplicate strings and nested duplicate trees from GET /api/projects."""
    out = {k: v for k, v in proj.items() if k not in _PROJECTS_HTTP_DROP_RAW_JSON_KEYS}
    ph = out.get("part_header")
    if isinstance(ph, dict) and any(k in ph for k in _PART_HEADER_HTTP_DROP_REDUNDANT_KEYS):
        out["part_header"] = {k: v for k, v in ph.items() if k not in _PART_HEADER_HTTP_DROP_REDUNDANT_KEYS}
    return out


def _build_projects_json_cached_sync() -> str:
    from services.session_manager import get_current_session_id, session_manager
    sid = get_current_session_id()
    sess = session_manager.get_session(sid)
    sess_pid = sess.active_project_id if sess is not None else None
    try:
        db_p = Path(db.DB_PATH)
        st = db_p.stat() if db_p.exists() else None
        wal_p = Path(str(db_p) + "-wal")
        wst = wal_p.stat() if wal_p.exists() else None
        key = (
            sid,
            sess_pid,
            str(db_p),
            int(st.st_mtime_ns) if st else 0,
            int(st.st_size) if st else 0,
            int(wst.st_mtime_ns) if wst else 0,
            int(wst.st_size) if wst else 0,
        )
    except Exception:
        key = None
    now_m = time.monotonic()
    if (
        key is not None
        and _PROJECTS_LIST_JSON_CACHE["key"] == key
        and _PROJECTS_LIST_JSON_CACHE["raw"] is not None
        and (now_m - float(_PROJECTS_LIST_JSON_CACHE["ts"])) < 1.5
    ):
        return _PROJECTS_LIST_JSON_CACHE["raw"]
    raw = state.fast_json_dumps_safe([_slim_project_for_list_api(p) for p in db.get_projects()])
    _PROJECTS_LIST_JSON_CACHE["key"] = key
    _PROJECTS_LIST_JSON_CACHE["ts"] = now_m
    _PROJECTS_LIST_JSON_CACHE["raw"] = raw
    return raw


@router.get("/api/projects")
async def list_projects():
    from services.session_manager import run_in_session_thread
    raw_json = await run_in_session_thread(_build_projects_json_cached_sync)
    return Response(content=raw_json, media_type="application/json")

@router.get("/api/projects/bundle-maps")
async def list_bundle_maps_endpoint():
    """Returns lightweight `_map.md` metadata summaries keyed by `bundle_id` for the left sidebar."""
    from services.bundle_map_parser import list_bundle_map_summaries
    def _build_bm_json_sync() -> str:
        return state.fast_json_dumps_safe({"status": "ok", "bundle_maps": list_bundle_map_summaries()})
    raw_json = await asyncio.to_thread(_build_bm_json_sync)
    return Response(content=raw_json, media_type="application/json")

@router.get("/api/projects/bundle/{bundle_id}/map")
async def get_bundle_map_details_endpoint(
    bundle_id: str,
    bundle_name: Optional[str] = None,
    map_file_name: Optional[str] = None,
):
    """
    Returns the complete `_map.md` inspection artifact for a project/bundle:
      - Captured `_map.md` PNG frames (`map_frames` with image & thumbnail URLs)
      - Stitched OCR lines (`ocr_map_lines` & `stitched_markdown`)
      - Recreated canonical `map.json` object (`recreated_map_json`)
      - Hydrated parts (`parts`) & authoritative bundle totals (`totals`)
    """
    from services.bundle_map_parser import resolve_bundle_map_artifact
    def _build_map_detail_sync() -> str:
        art = resolve_bundle_map_artifact(bundle_id, bundle_name or "", map_file_name or "")
        return state.fast_json_dumps_safe(art)
    raw_json = await asyncio.to_thread(_build_map_detail_sync)
    return Response(content=raw_json, media_type="application/json")


@router.post("/api/projects/bundle/{bundle_id}/map/reocr")
async def reocr_bundle_map_endpoint(
    bundle_id: str,
    payload: Optional[Dict[str, Any]] = Body(default=None),
    bundle_name: Optional[str] = None,
    map_file_name: Optional[str] = None,
):
    """
    Re-runs the tuned precision `_map.md` OCR engine over captured `p0_map_*.png`
    screenshots on disk for `bundle_id`, rebuilds `map.json`, executes the 8-check
    mathematical integrity audit, persists `<bundle_id>_map.json`, and hydrates SQLite parts.
    """
    from services.map_ocr_engine import reocr_bundle_map_from_captured_frames
    from services.bundle_map_parser import resolve_bundle_map_artifact

    body_dict = payload if isinstance(payload, dict) else {}
    eff_bname = str(bundle_name or body_dict.get("bundle_name") or "").strip()
    eff_mfn = str(map_file_name or body_dict.get("map_file_name") or "").strip()
    eff_hydrate = bool(body_dict.get("hydrate_sqlite", True))
    eff_targeted_only = bool(body_dict.get("targeted_only", False))

    reocr_kwargs: Dict[str, Any] = {"hydrate_sqlite": eff_hydrate}
    try:
        sig = inspect.signature(reocr_bundle_map_from_captured_frames)
        if "targeted_only" in sig.parameters or any(
            p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values()
        ):
            reocr_kwargs["targeted_only"] = eff_targeted_only
    except Exception:
        pass

    try:
        reocr_res = await asyncio.to_thread(
            reocr_bundle_map_from_captured_frames,
            bundle_id,
            eff_bname,
            eff_mfn,
            **reocr_kwargs,
        )
    except TypeError as te:
        if "targeted_only" in reocr_kwargs and "targeted_only" in str(te):
            reocr_kwargs.pop("targeted_only", None)
            reocr_res = await asyncio.to_thread(
                reocr_bundle_map_from_captured_frames,
                bundle_id,
                eff_bname,
                eff_mfn,
                **reocr_kwargs,
            )
        else:
            raise
    artifact = await asyncio.to_thread(
        resolve_bundle_map_artifact,
        bundle_id,
        eff_bname,
        eff_mfn,
    )
    try:
        if hasattr(state, "ws_manager") and state.ws_manager:
            await state.ws_manager.broadcast({
                "type": "projects_updated",
                "projects": db.get_projects(),
            })
    except Exception:
        pass
    resp_payload = {
        "status": reocr_res.get("status", "ok"),
        "reocr": reocr_res,
        "artifact": artifact,
    }
    raw_json = await asyncio.to_thread(state.fast_json_dumps_safe, resp_payload)
    return Response(content=raw_json, media_type="application/json")

@router.get("/api/projects/active")
async def get_active_project():
    from services.session_manager import run_in_session_thread
    raw_json = await run_in_session_thread(lambda: state.fast_json_dumps_safe(db.get_active_project()))
    return Response(content=raw_json, media_type="application/json")

@router.post("/api/projects/active/reconcile-eof")
async def reconcile_active_project_eof_endpoint(req: Request):
    data = {}
    try:
        data = await req.json()
    except Exception:
        pass
    actual_eof_line = int(data.get("actual_eof_line") or 0)
    project_id = data.get("project_id") or state.get_current_project_id()
    reason = data.get("reason") or "Physical EOF verified"
    res = state.reconcile_eof_total_lines_and_complete_project(
        actual_eof_line=actual_eof_line,
        project_id=project_id,
        eof_reason=reason,
    )
    export_rec = state.export_project_markdown_to_disk(project_id=project_id)
    if res.get("project") and hasattr(state, "ws_manager") and state.ws_manager:
        await state.ws_manager.broadcast({"type": "project_updated", "project": res["project"]})
        await state.ws_manager.broadcast({
            "type": "dag_updated",
            "dag": state.dag_state,
            "telemetry": state.latest_telemetry,
            "diagnosis": state.get_loop_diagnosis(),
        })
    return {"status": "ok", **res, "export": export_rec, "diagnosis": state.get_loop_diagnosis()}

async def perform_full_project_calibration(project_id: str, requested_target: int = 0) -> Tuple[int, bool, int]:
    """
    Executes automated HID Ctrl+End -> External Screencap -> Gutter OCR ->
    HID Ctrl+Home -> External Screencap -> Line 1 Verification.
    Returns (total_lines, is_home_verified, detected_first_line).
    """
    with state.track_project_task("project_calibration", project_id=project_id):
        return await _perform_full_project_calibration_impl(project_id, requested_target)


async def _perform_full_project_calibration_impl(project_id: str, requested_target: int = 0) -> Tuple[int, bool, int]:
    serial = await get_active_adb_serial()
    total_lines = 0
    is_verified = False
    detected_first = 1
    if not serial:
        return (requested_target, False, 1)

    try:
        # 0. Ensure editor content focus & title bar assistant overlay
        try:
            from services.adb_service import ensure_editor_content_focused
            await ensure_editor_content_focused(serial)
        except Exception:
            pass

        # 1. Dispatch Ctrl+End: keycode 113 + 123 and verify physical EOF stability
        disp_id = await detect_external_display_id(serial) or 3
        d_arg = f"-d {disp_id} " if (disp_id and disp_id > 0) else ""
        await send_hid_keycombination(113, 123, serial)
        await asyncio.sleep(0.6)
        calib_path = state.FRAMES_DIR / f"calib_end_{project_id}.png"
        prev_bot = -1
        for _ in range(4):
            end_bytes = await capture_external_screenshot(serial, max_cache_age_s=0.0, bypass_lock=True)
            if end_bytes:
                with open(calib_path, "wb") as f:
                    f.write(end_bytes)
                t_cur, b_cur = await state.detect_gutter_bounds_in_process(calib_path)
                last_cur = await state.detect_last_line_in_process(calib_path)
                if last_cur > b_cur and (t_cur <= 0 or (last_cur - t_cur) <= 75):
                    b_cur = last_cur
                if b_cur <= 0 or t_cur <= 0:
                    res_scan = await state.scan_image_in_process(calib_path)
                    if b_cur <= 0: b_cur = res_scan.get("bottom_line", 0)
                    if t_cur <= 0: t_cur = res_scan.get("top_line", 0)
                if b_cur > 0 and (t_cur <= 0 or (0 <= (b_cur - t_cur) <= 75)):
                    total_lines = b_cur
                    if t_cur > 0:
                        top_line = t_cur
                    if b_cur == prev_bot:
                        break
                    prev_bot = b_cur
            try:
                await run_adb_shell(f"input {d_arg}keyevent 93 93 20 20 20 20 20 20 20 20 >/dev/null 2>&1", serial, timeout=2.5)
            except Exception:
                pass
            await send_hid_keycombination(113, 123, serial)
            await asyncio.sleep(0.45)

        # Auto-fix viewport immediately: close soft keyboard and reflow 1080p desktop layout
        await auto_fix_viewport(serial)

        is_stuck_on_line_1 = (0 < top_line <= 2 or total_lines <= 0)
        if is_stuck_on_line_1:
            # Queue automated recovery event to regain editor focus and re-dispatch Ctrl+End
            from services.dag_event_queue import queue_dag_event
            from services.adb_service import ensure_editor_content_focused

            async def _recover_calibration_focus():
                await ensure_editor_content_focused(serial)
                await asyncio.sleep(0.15)
                await send_hid_keycombination(113, 123, serial)
                await asyncio.sleep(0.8)
                await auto_fix_viewport(serial)
                r_bytes = await capture_external_screenshot(serial)
                if r_bytes:
                    calib_p = state.FRAMES_DIR / f"calib_end_{project_id}.png"
                    with open(calib_p, "wb") as f: f.write(r_bytes)
                    r_tot = await state.detect_last_line_in_process(calib_p)
                    r_top = await state.detect_top_line_in_process(calib_p)
                    if r_tot <= 0 or r_top <= 0:
                        s_r = await state.scan_image_in_process(calib_p)
                        if r_tot <= 0: r_tot = s_r.get("bottom_line", 0)
                        if r_top <= 0: r_top = s_r.get("top_line", 0)
                    return {"total_lines": r_tot, "top_line": r_top}
                return {"total_lines": 0, "top_line": 0}

            evt_res = await queue_dag_event(
                event_type="editor_focus_lost",
                category="FOCUS",
                message=f"Editor focus lost during calibration (Ln {top_line or 1}): Queued automated focus recovery event.",
                node_id="init_end",
                serial=serial,
                automated_steps=[
                    {"step": 1, "action": "cmd activity task to-front", "target": "com.microsoft.teams"},
                    {"step": 2, "action": "reposition_keyboard_assistant_overlay", "target": "yellow bounding box in title bar"},
                    {"step": 3, "action": "input tap editor text canvas", "target": "editor body at (x=450, y=360)"},
                    {"step": 4, "action": "dismiss soft keyboard", "target": "enforce physical keyboard layout"},
                    {"step": 5, "action": "re-dispatch Ctrl+End", "target": "EOF calibration"}
                ],
                handler=_recover_calibration_focus
            )

            if evt_res.get("status") == "resolved" and isinstance(evt_res.get("result"), dict):
                r_data = evt_res["result"]
                if r_data.get("total_lines", 0) > 0:
                    total_lines = r_data["total_lines"]
                    top_line = r_data.get("top_line", 0)
                    if total_lines >= 500 or top_line > 30:
                        is_stuck_on_line_1 = False

        if is_stuck_on_line_1:
            err_msg = f"EOF Navigation Failed: Editor remained on Line {top_line or 1} at top (bottom: {total_lines})."
            state.dag_state["nodes"]["init_end"].update({
                "status": "error",
                "total_lines": 0,
                "evaluator": "Line 1 Stuck Evaluator",
                "healing_step": "Refreshing page capture",
                "telemetry_insight": f"Gutter evaluated at Ln {top_line or 1} • Refreshing page capture & cursor focus",
                "error": err_msg
            })
            state.latest_telemetry["status_message"] = f"DAG Node 1: Page on Line {top_line or 1} • Refreshing page capture"
            await state.ws_manager.broadcast({
                "type": "dag_updated",
                "dag": state.dag_state,
                "calibration_event": "end_failed",
                "total_lines": 0,
                "error": err_msg
            })
            return (requested_target, False, 1)

        if total_lines > 0:
            db.update_project_target_lines(project_id, total_lines)
            state.latest_telemetry["target_total_lines"] = total_lines
            state.latest_telemetry["status_message"] = f"Total lines calibrated: {total_lines} via Ctrl+End"
            state.dag_state["nodes"]["init_end"].update({
                "status": "completed",
                "total_lines": total_lines,
                "evaluator": "EOF Gutter Evaluator",
                "healing_step": None,
                "telemetry_insight": f"Calibrated {total_lines:,} total lines at EOF ✔",
                "error": None
            })
            state.dag_state["nodes"]["reset_home"].update({
                "status": "active",
                "evaluator": "Line 1 Gutter Evaluator",
                "healing_step": "Refreshing page capture",
                "telemetry_insight": "Dispatching Ctrl+Home to return to Line 1..."
            })
            state.dag_state["current_active_node"] = "reset_home"
        else:
            state.dag_state["nodes"]["init_end"].update({
                "status": "error",
                "total_lines": 0,
                "evaluator": "EOF Gutter Evaluator",
                "healing_step": "Refreshing page capture",
                "telemetry_insight": "No lines detected at EOF • Refreshing page capture",
                "error": "No lines detected at EOF"
            })
            state.latest_telemetry["status_message"] = "Calibration failed: No lines detected at EOF."


        await state.ws_manager.broadcast({
            "type": "dag_updated",
            "dag": state.dag_state,
            "calibration_event": "end_detected",
            "total_lines": total_lines
        })

        # 2. Fast home: Focus editor canvas, dismiss keyboard, and dispatch Ctrl+Home: keycode 113 + 122
        disp_id = await detect_external_display_id(serial) or 3
        try:
            disp_w, disp_h = await get_display_dimensions(serial, disp_id)
            focus_x = min(disp_w // 3, 500) if disp_w > 0 else 500
            focus_y = min(disp_h // 2, 500) if disp_h > 0 else 500
            await run_adb_shell(f"input -d {disp_id} tap {focus_x} {focus_y} >/dev/null 2>&1", serial)
            await asyncio.sleep(0.08)
            await dismiss_keyboard(serial, disp_id)
            await asyncio.sleep(0.08)
        except Exception:
            pass

        await auto_fix_viewport(serial)
        await send_hid_keycombination(113, 122, serial)
        await asyncio.sleep(0.2)
        try:
            await dismiss_keyboard(serial, disp_id)
        except Exception:
            pass
        
        home_path = state.FRAMES_DIR / f"calib_home_{project_id}.png"
        is_verified = False
        detected_first = 0
        for _ in range(6):
            await asyncio.sleep(0.35)
            home_bytes = await capture_external_screenshot(serial, max_cache_age_s=0.0, bypass_lock=True)
            if home_bytes:
                with open(home_path, "wb") as f:
                    f.write(home_bytes)
                is_verified, detected_first = await state.verify_first_line_in_process(home_path)
                if not is_verified:
                    res_scan = await state.scan_image_in_process(home_path)
                    detected_first = res_scan.get("top_line", 1)
                    is_verified = (detected_first == 1 or (0 < detected_first <= 2))
                if is_verified:
                    detected_first = 1
                    break

        if is_verified:
            await auto_fix_viewport(serial)

        state.dag_state["nodes"]["reset_home"].update({
            "status": "completed" if is_verified else "error",
            "verified": is_verified,
            "first_line": detected_first,
            "evaluator": "Line 1 Gutter Evaluator",
            "healing_step": None if is_verified else "Refreshing page capture",
            "telemetry_insight": f"Line 1 verified at top gutter ✔" if is_verified else f"Evaluated top gutter at Ln {detected_first} (refreshing page capture)"
        })
        if is_verified:
            state.dag_state["nodes"]["frame_acquire"].update({
                "status": "idle",
                "page": 1,
                "is_active": False,
                "evaluator": "Display Frame Evaluator",
                "healing_step": None,
                "telemetry_insight": "Frame acquisition ready for page 1"
            })
            state.dag_state["current_active_node"] = None
            state.latest_telemetry["current_top_line"] = 1
            state.latest_telemetry["current_page"] = 1
            state.latest_telemetry["status_message"] = f"Calibrated: {total_lines} total lines verified via Ctrl+End / Ctrl+Home ✔"
        else:
            state.dag_state["nodes"]["reset_home"]["error"] = f"Failed to verify return to Line 1 (detected Ln {detected_first})"
            state.latest_telemetry["status_message"] = f"Calibration warning: Ctrl+Home did not verify Line 1 (detected Ln {detected_first})"

        await state.ws_manager.broadcast({
            "type": "dag_updated",
            "dag": state.dag_state,
            "calibration_event": "home_verified" if is_verified else "home_failed",
            "verified": is_verified,
            "first_line": detected_first,
            "telemetry": state.latest_telemetry
        })
    except Exception as e:
        print(f"[perform_full_project_calibration] Error: {e}")

    return (total_lines, is_verified, detected_first)

@router.post("/api/projects")
async def create_project(req: ProjectCreateRequest):
    # Auto-resolve device settings if not explicitly provided
    dev_info = await get_device_info()
    model = (req.device_model or dev_info.get("device_model") or "pixel_8").lower()
    available_profs = dev_info.get("available_profiles", [])
    prof = next((p for p in available_profs if p.get("model_name") == model or p.get("id") == model or model in (p.get("id", "") + " " + p.get("model_name", ""))), None)
    if not prof:
        prof = DEVICE_PROFILES.get("pixel_10" if "10" in model else "pixel_8", DEVICE_PROFILES["pixel_8"])

    dev_name = req.device_name or prof.get("friendly_name") or prof.get("name") or dev_info.get("active_model", model)
    dev_serial = req.device_serial or dev_info.get("active_serial") or ""
    target_dpi = req.target_dpi if (req.target_dpi and req.target_dpi > 0) else prof.get("target_dpi", prof.get("default_dpi", 220))
    disp_width = req.display_width if (req.display_width and req.display_width > 0) else prof.get("display_width", 1920)
    disp_height = req.display_height if (req.display_height and req.display_height > 0) else prof.get("display_height", 1080)
    disp_id = req.display_id if (req.display_id is not None and req.display_id > 0) else prof.get("display_id", prof.get("default_display_id", 0))
    lpp = req.lines_per_page if (req.lines_per_page and req.lines_per_page > 0) else prof.get("lines_per_page", 24)
    scroll_pad = req.scroll_padding_lines if (req.scroll_padding_lines is not None and req.scroll_padding_lines >= 0) else prof.get("scroll_padding_lines", 4)
    default_step = lpp + scroll_pad
    step_sz = req.step_size if (req.step_size and req.step_size > 0) else (default_step if (req.lines_per_page or req.scroll_padding_lines is not None) else prof.get("step_size", default_step))
    arr_step = req.arrow_count_step if (req.arrow_count_step and req.arrow_count_step > 0) else (step_sz if (req.lines_per_page or req.scroll_padding_lines is not None) else prof.get("arrow_count_step", step_sz))
    arr_init = req.arrow_count_init if (req.arrow_count_init and req.arrow_count_init > 0) else ((arr_step * 2) if (req.lines_per_page or req.scroll_padding_lines is not None) else prof.get("arrow_count_init", (arr_step * 2)))
    settle_ms = req.settle_delay_ms if (req.settle_delay_ms and req.settle_delay_ms > 0) else prof.get("settle_delay_ms", 50)
    hid_raw = req.hid_config if req.hid_config else (prof.get("hid_config") if isinstance(prof.get("hid_config"), dict) else {})
    if isinstance(hid_raw, dict):
        hid_raw.setdefault("scroll_padding_lines", scroll_pad)
        hid_raw.setdefault("arrow_count_init", arr_init)
        hid_raw.setdefault("arrow_count_step", arr_step)
    hid_cfg = json.dumps(hid_raw)
    lock_dev = bool(req.lock_device)

    new_proj = db.create_project(
        name=req.name,
        description=req.description or "",
        target_total_lines=req.target_total_lines or 0,
        device_model=model,
        device_name=dev_name,
        device_serial=dev_serial,
        target_dpi=target_dpi,
        display_width=disp_width,
        display_height=disp_height,
        display_id=disp_id,
        lines_per_page=lpp,
        step_size=step_sz,
        scroll_padding_lines=scroll_pad,
        arrow_count_init=arr_init,
        arrow_count_step=arr_step,
        settle_delay_ms=settle_ms,
        lock_device=lock_dev,
        hid_config_json=hid_cfg,
        bundle_id=req.bundle_id or "",
        bundle_name=req.bundle_name or "",
        part_number=req.part_number or 0,
        total_parts=req.total_parts or 0,
        part_file_name=req.part_file_name or "",
        tech_stack_folder=req.tech_stack_folder or "",
        stack_part_number=req.stack_part_number or 0,
        stack_total_parts=req.stack_total_parts or 0,
        category_folder=req.category_folder or "",
    )
    new_proj_ref = req.bundle_name or req.bundle_id or req.part_file_name or req.name or ""
    state.clear_deleted_project_id(new_proj["id"])
    if new_proj_ref:
        state.clear_deleted_bundle_suppression(new_proj_ref, part_number=req.part_number or None)
    existing_mp_ref = (
        state.multipart_bundle_state.get("base_prefix")
        or state.multipart_bundle_state.get("folder_name")
        or state.multipart_bundle_state.get("bundle_id")
        or ""
    )
    if not existing_mp_ref or not state._identifiers_match_same_bundle(new_proj_ref, existing_mp_ref):
        state.reset_multipart_and_codescan_state(
            preserve_auto_chain=True,
            clear_alignment_filename=False,
            remove_manifest_png=False,
            persist_trace=False,
        )
    state.captured_frames.clear()
    state.document_lines.clear()
    state.recapture_queue.clear()
    from routers.frames_document import clear_ocr_inspect_cache
    clear_ocr_inspect_cache()
    temp_c = state.FRAMES_DIR / "dag_node3_capture_temp.png"
    if temp_c.exists():
        try:
            temp_c.unlink()
        except Exception:
            pass
    state.reset_project_diagnostics_trace(
        project_id=new_proj["id"],
        project_name=new_proj["name"],
        target_total_lines=req.target_total_lines or 0,
    )
    state.save_persisted_state()
    state.load_persisted_state()

    # Initialize DAG state for new project with initialize group idle (ready to run in loop)
    target_lines = req.target_total_lines or 0
    state.dag_state.setdefault("groups", {})
    state.dag_state["groups"]["initialize"] = {
        "id": "initialize", "title": "Initialize", "description": "Auto-calibrates total lines via EOF Ctrl+End and verifies return to Line 1",
        "nodes": ["init_end", "reset_home"], "status": "idle",
        "progress": {"percent": 0, "stage": "Ready to run loop", "status": "idle"}
    }
    state.dag_state["groups"]["capture_entire_markdown"] = {
        "id": "capture_entire_markdown", "title": "Screen Capture & AI OCR",
        "description": "Acquires screen frames and extracts verbatim markdown with local vision model",
        "nodes": ["frame_acquire", "local_ai_ocr"], "status": "idle"
    }
    state.dag_state["groups"]["position_navigation"] = {
        "id": "position_navigation", "title": "Line Positioning & Navigation",
        "description": "Gutter OCR boundary detection and down-arrow viewport alignment",
        "nodes": ["frame_ocr", "arrow_down"], "status": "idle"
    }
    state.dag_state["groups"]["verify_assemble"] = {
        "id": "verify_assemble", "title": "Verify & Assemble",
        "description": "Recaptures frame to verify top line position, evaluates qualifiers, and reconstructs master document",
        "nodes": ["verification_trigger", "document_assemble"], "status": "idle"
    }
    state.dag_state["nodes"]["verification_trigger"]["group"] = "verify_assemble"
    state.dag_state["nodes"]["document_assemble"]["group"] = "verify_assemble"
    state.dag_state["semaphore_group2_to_3"] = True
    state.dag_state["semaphore_group3_to_4"] = True
    state.dag_state["semaphore_group2_to_3_status"] = "open"
    state.dag_state["semaphore_group3_to_4_status"] = "open"
    state.dag_state["semaphore_status"] = "open"
    state.dag_semaphore_group2_to_3 = True
    state.dag_semaphore_group3_to_4 = True
    state.dag_state["nodes"]["init_end"].update({"status": "idle", "total_lines": target_lines, "error": None})
    state.dag_state["nodes"]["reset_home"].update({"status": "idle", "verified": False})
    state.dag_state["nodes"]["frame_acquire"].update({"status": "idle", "page": 1})
    state.dag_state["nodes"]["frame_ocr"].update({"status": "idle", "top_line": 0, "bottom_line": 0, "target_top_line": 1, "extracted_line_count": 0})
    state.dag_state["nodes"]["arrow_down"].update({"status": "idle", "target_top_line": 1, "target_top": 1, "prev_bottom": 0, "arrow_count": 0})
    state.dag_state["nodes"]["verification_trigger"].update({"status": "idle", "loop_count": 0, "is_complete": False, "target_top_line": 1, "target_top": 1, "expected_top": 1})
    state.dag_state["nodes"]["document_assemble"].update({"status": "idle", "total_captured_lines": 0, "completion_percent": 0.0, "is_complete": False})
    state.orchestration_state["next_target_top"] = 1
    state.orchestration_state["cursor_line"] = 1
    state.dag_state["current_active_group"] = None
    state.dag_state["current_active_node"] = None
    state.latest_telemetry["target_total_lines"] = target_lines
    state.latest_telemetry["current_top_line"] = 1
    state.latest_telemetry["current_bottom_line"] = 0
    state.latest_telemetry["phase"] = "READY"
    state.latest_telemetry["status_message"] = f"Project created ({model.upper()}{' LOCKED' if lock_dev else ''} @ {target_dpi} DPI). Ready to run loop."

    await state.ws_manager.broadcast({
        "type": "project_switched",
        "project": new_proj,
        "dag": state.dag_state,
        "telemetry": state.latest_telemetry,
        "multipart_state": state.multipart_bundle_state,
    })

    # Immediately ensure any pending ANR dialogs (e.g. Pixel Launcher isn't responding) are cleared
    try:
        from services.adb_service import dismiss_anr_dialogs
        await dismiss_anr_dialogs(serial=dev_serial, display_id=disp_id)
    except Exception:
        pass

    # Project created without auto-running initialization or filename OCR.
    # Initialization and description detection will run on first 'Run Loop'.
    return new_proj


@router.post("/api/projects/auto-create-and-run")
async def auto_create_project_and_run_full_dag(payload: Optional[Dict[str, Any]] = None):
    """
    Zero-prompt New Project workflow:
    Auto-detects the active bundle name on the connected Android/Teams display, creates/activates
    the bundle project without prompting, and automatically runs the full DAG pipeline from start
    to finish (DAG 0 _map.md capture & hydration -> open Part 1 -> DAG 1 Initialize -> DAG 2
    Continuous Capture & OCR across Parts 1..N -> DAG 3 Post-Capture Analyzer & Sandbox).
    """
    from routers.dag_helpers import (
        abort_active_scan,
        execute_auto_new_project_full_pipeline,
        is_auto_new_project_pipeline_running,
        is_full_pipeline_running,
        launch_auto_new_project_full_pipeline_background,
    )

    body = dict(payload or {})
    abort_first = bool(body.get("abort_active_scan", True))
    strict_new = bool(body.get("strict_new_project", True))

    if (
        (is_auto_new_project_pipeline_running() and not bool(body.get("force_restart_pipeline", False)))
        or (is_full_pipeline_running() and not abort_first)
    ):
        return {
            "status": "already_running",
            "pipeline": "auto_new_project_full_dag",
            "running": True,
            "message": "A DAG pipeline or capture loop is already running — follow live progress in the DAG ribbon.",
        }

    # Snapshot all existing projects BEFORE starting the new scan so NONE can be corrupted or overwritten!
    existing_projects = db.get_projects()
    existing_pids = [str(p["id"]) for p in existing_projects if p.get("id")]
    existing_bids = list({str(p["bundle_id"]) for p in existing_projects if p.get("bundle_id")})

    if abort_first or strict_new:
        await abort_active_scan(
            detach_project=True,
            reason="Detached active project & aborted previous scan before starting New Project from _map.md",
        )
    # Explicit user "+ New" action clears prior delete suppression tombstones so a freshly deleted
    # project (e.g. `prompts` in `Analyzer_12-23-05`) can immediately be scanned cleanly from scratch.
    state.clear_deleted_bundle_suppression(None)

    body["strict_new_project"] = strict_new
    body["protected_project_ids"] = existing_pids
    body["protected_bundle_ids"] = existing_bids

    run_kwargs = dict(
        serial=body.get("serial"),
        display_id=body.get("display_id"),
        headless_mode=body.get("headless_mode") if "headless_mode" in body else None,
        payload=body,
    )
    if bool(body.get("async_run", True)):
        return launch_auto_new_project_full_pipeline_background(**run_kwargs)
    return await execute_auto_new_project_full_pipeline(**run_kwargs)

@router.get("/api/projects/{project_id}/device-settings")
async def get_project_device_settings(project_id: str):
    proj = db.get_project(project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found")
    dev_info = await get_device_info()
    hid_cfg = {}
    try:
        hid_cfg = json.loads(proj.get("hid_config_json") or "{}")
    except Exception:
        pass

    settings_dict = {
        "device_model": proj.get("device_model", "pixel_8"),
        "device_name": proj.get("device_name", ""),
        "device_serial": proj.get("device_serial", ""),
        "target_dpi": proj.get("target_dpi", 220),
        "display_width": proj.get("display_width", 1920),
        "display_height": proj.get("display_height", 1080),
        "display_id": proj.get("display_id", 0),
        "lines_per_page": proj.get("lines_per_page", 24),
        "step_size": proj.get("step_size", 28),
        "scroll_padding_lines": proj.get("scroll_padding_lines", 4),
        "arrow_count_init": proj.get("arrow_count_init", 56),
        "arrow_count_step": proj.get("arrow_count_step", 28),
        "settle_delay_ms": proj.get("settle_delay_ms", 50),
        "lock_device": bool(proj.get("lock_device", 0)),
        "hid_config": hid_cfg,
    }
    return {
        "status": "success",
        "project_id": project_id,
        "settings": settings_dict,
        **settings_dict,
        "active_device": dev_info
    }

@router.post("/api/projects/{project_id}/device-settings")
async def update_project_device_settings_api(project_id: str, req: ProjectDeviceSettingsRequest):
    proj = db.get_project(project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found")
    hid_json = json.dumps(req.hid_config) if req.hid_config is not None else None
    ok = db.update_project_device_settings(
        project_id=project_id,
        device_model=req.device_model,
        device_name=req.device_name,
        device_serial=req.device_serial,
        target_dpi=req.target_dpi,
        display_width=req.display_width,
        display_height=req.display_height,
        display_id=req.display_id,
        lines_per_page=req.lines_per_page,
        step_size=req.step_size,
        scroll_padding_lines=req.scroll_padding_lines,
        arrow_count_init=req.arrow_count_init,
        arrow_count_step=req.arrow_count_step,
        settle_delay_ms=req.settle_delay_ms,
        lock_device=req.lock_device,
        hid_config_json=hid_json
    )
    updated = db.get_project(project_id)
    await state.ws_manager.broadcast({"type": "project_updated", "project": updated})
    return {"status": "success", "project": updated}

@router.post("/api/projects/{project_id}/lock-device")
async def toggle_project_lock_api(project_id: str, payload: Optional[Dict[str, Any]] = None):
    proj = db.get_project(project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found")
    lock_val = payload.get("lock_device") if payload else None
    db.toggle_project_device_lock(project_id, lock_val)
    updated = db.get_project(project_id)
    await state.ws_manager.broadcast({"type": "project_updated", "project": updated})
    return {"status": "success", "locked": bool(updated.get("lock_device", 0)), "project": updated}

@router.post("/api/projects/{project_id}/sync-device")
async def sync_project_device_hardware(project_id: str):
    """
    Synchronizes the project's locked device specifications (serial, display ID, resolution, DPI, LPP)
    with the currently attached hardware. Prevents needing to delete the project when ADB reconnects
    or when switching between display modes.
    """
    proj = db.get_project(project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found")

    serial = await get_active_adb_serial()
    specs = await extract_device_hardware_specs(serial)

    db.update_project_device_settings(
        project_id,
        device_model=specs.get("model", proj.get("device_model", "pixel_8")),
        device_name=specs.get("model", proj.get("device_name", "Android Device")),
        device_serial=specs.get("serial") or serial or proj.get("device_serial", ""),
        target_dpi=specs.get("active_dpi", proj.get("target_dpi", 220)),
        display_width=specs.get("display_width", proj.get("display_width", 1920)),
        display_height=specs.get("display_height", proj.get("display_height", 1080)),
        display_id=specs.get("display_id", proj.get("display_id", 0)),
        lines_per_page=specs.get("lines_per_page", proj.get("lines_per_page", 24)),
        step_size=specs.get("step_size", proj.get("step_size", 28)),
        scroll_padding_lines=specs.get("scroll_padding_lines", proj.get("scroll_padding_lines", 4)),
        arrow_count_init=specs.get("arrow_count_init", proj.get("arrow_count_init", 28)),
        arrow_count_step=specs.get("arrow_count_step", proj.get("arrow_count_step", 28)),
        settle_delay_ms=specs.get("settle_delay_ms", proj.get("settle_delay_ms", 50)),
        hid_config_json=json.dumps(specs.get("hid_config", {}))
    )
    updated = db.get_project(project_id)
    await state.ws_manager.broadcast({"type": "project_updated", "project": updated})
    return {
        "status": "success",
        "message": f"Project '{proj.get('name')}' successfully synchronized to current hardware {specs.get('model')}.",
        "project": updated
    }

async def extract_request_image(request: Request) -> Optional[bytes]:
    ct = request.headers.get("content-type", "")
    if "application/json" in ct:
        body = await request.json()
        if b64_str := body.get("image_base64") or body.get("image"):
            clean_b64 = re.sub(r"^data:image/[^;]+;base64,", "", b64_str.strip())
            try:
                return base64.b64decode(clean_b64)
            except Exception:
                pass
    elif "multipart/form-data" in ct:
        form = await request.form()
        f_obj = form.get("file")
        if f_obj and hasattr(f_obj, "read"):
            return await f_obj.read()
        if b64_form := form.get("image_base64") or form.get("image"):
            clean_b64 = re.sub(r"^data:image/[^;]+;base64,", "", str(b64_form).strip())
            try:
                return base64.b64decode(clean_b64)
            except Exception:
                pass
    return None

@router.post("/api/projects/{project_id}/calibrate-end")
async def calibrate_project_end(project_id: str, request: Request):
    """
    When a new project is created, the combination of Ctrl+End key and a screen capture
    is sent to the API, and then OCR in a separate worker process determines the last
    line number to display the total lines of markdown.
    """
    proj = db.get_project(project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found")

    with state.track_project_task("project_calibration", project_id=project_id):
        contents = await extract_request_image(request)
        if not contents:
            serial = await get_active_adb_serial()
            await send_hid_keycombination(113, 123, serial)
            await asyncio.sleep(0.5)
            contents = await capture_external_screenshot(serial)

        if state.is_project_id_deleted(project_id) or not db.get_project(project_id):
            return {"status": "cancelled", "project_id": project_id, "total_lines": 0, "target_total_lines": 0}

        if not contents:
            raise HTTPException(status_code=400, detail="Could not capture or receive screenshot for Ctrl+End calibration.")

        calib_path = state.FRAMES_DIR / f"calib_end_{project_id}.png"
        with open(calib_path, "wb") as f:
            f.write(contents)

        total_lines = await state.detect_last_line_in_process(calib_path)
        if total_lines <= 0:
            res_scan = await state.scan_image_in_process(calib_path)
            total_lines = res_scan.get("bottom_line", 0)

        if state.is_project_id_deleted(project_id) or not db.get_project(project_id):
            calib_path.unlink(missing_ok=True)
            return {"status": "cancelled", "project_id": project_id, "total_lines": 0, "target_total_lines": 0}

        if total_lines > 0:
            db.update_project_target_lines(project_id, total_lines)
            state.latest_telemetry["target_total_lines"] = total_lines
            state.latest_telemetry["status_message"] = f"Total lines calibrated: {total_lines} via Ctrl+End"
            state.dag_state["nodes"]["init_end"].update({"status": "completed", "total_lines": total_lines})
            state.dag_state["nodes"]["reset_home"].update({"status": "active"})
            state.dag_state["current_active_node"] = "reset_home"
        else:
            state.dag_state["nodes"]["init_end"].update({"status": "error", "total_lines": 0})
            state.latest_telemetry["status_message"] = "Calibration failed: 0 lines detected at EOF via Ctrl+End"

        await state.ws_manager.broadcast({
            "type": "dag_updated",
            "dag": state.dag_state,
            "calibration_event": "end_detected",
            "total_lines": total_lines
        })
        return {"status": "success" if total_lines > 0 else "warning", "project_id": project_id, "total_lines": total_lines, "target_total_lines": total_lines}

@router.post("/api/projects/{project_id}/verify-home")
async def verify_project_home(project_id: str, request: Request):
    """
    Before key down is used during the acquisition phase, the page is returned to line 1
    by using a combination of Ctrl+Home key, a screen capture is taken, and OCR is used
    to assure the first line is line number 1.
    """
    proj = db.get_project(project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found")

    with state.track_project_task("project_calibration", project_id=project_id):
        contents = await extract_request_image(request)
        if not contents:
            serial = await get_active_adb_serial()
            disp_id = await detect_external_display_id(serial) or 3
            try:
                disp_w, disp_h = await get_display_dimensions(serial, disp_id)
                focus_x = min(disp_w // 3, 500) if disp_w > 0 else 500
                focus_y = min(disp_h // 2, 500) if disp_h > 0 else 500
                await run_adb_shell(f"input -d {disp_id} tap {focus_x} {focus_y} >/dev/null 2>&1", serial)
                await asyncio.sleep(0.08)
                await dismiss_keyboard(serial, disp_id)
                await asyncio.sleep(0.08)
            except Exception:
                pass

            await auto_fix_viewport(serial)
            await send_hid_keycombination(113, 122, serial)
            await asyncio.sleep(0.2)
            try:
                await dismiss_keyboard(serial, disp_id)
            except Exception:
                pass
            
            home_path = state.FRAMES_DIR / f"calib_home_{project_id}.png"
            is_verified = False
            detected_first = 0
            for _ in range(6):
                if state.is_project_id_deleted(project_id) or not db.get_project(project_id):
                    home_path.unlink(missing_ok=True)
                    return {"status": "cancelled", "verified": False, "first_line": 0}
                await asyncio.sleep(0.35)
                contents = await capture_external_screenshot(serial, max_cache_age_s=0.0, bypass_lock=True)
                if contents:
                    with open(home_path, "wb") as f:
                        f.write(contents)
                    is_verified, detected_first = await state.verify_first_line_in_process(home_path)
                    if not is_verified:
                        res_scan = await state.scan_image_in_process(home_path)
                        detected_first = res_scan.get("top_line", 1)
                        is_verified = (detected_first == 1 or (0 < detected_first <= 2))
                    if is_verified:
                        detected_first = 1
                        break
            if is_verified:
                await auto_fix_viewport(serial)
        else:
            home_path = state.FRAMES_DIR / f"calib_home_{project_id}.png"
            with open(home_path, "wb") as f:
                f.write(contents)
            is_verified, detected_first = await state.verify_first_line_in_process(home_path)
            if not is_verified:
                res_scan = await state.scan_image_in_process(home_path)
                detected_first = res_scan.get("top_line", 1)
                is_verified = (detected_first == 1 or (0 < detected_first <= 2))
            if is_verified:
                detected_first = 1

        if state.is_project_id_deleted(project_id) or not db.get_project(project_id):
            return {"status": "cancelled", "verified": False, "first_line": 0}

        node_status = "completed" if is_verified else "error"
        state.dag_state["nodes"]["reset_home"].update({
            "status": node_status,
            "verified": is_verified,
            "first_line": detected_first
        })
        if is_verified:
            state.dag_state["nodes"]["frame_acquire"].update({"status": "idle", "page": 1, "is_active": False})
            state.dag_state["current_active_node"] = None
            state.latest_telemetry["current_top_line"] = 1
            state.latest_telemetry["current_page"] = 1
            state.latest_telemetry["status_message"] = "Line 1 Verified at Top via Ctrl+Home ✔"
        else:
            state.latest_telemetry["status_message"] = f"Line 1 Verification Failed (Detected Ln {detected_first}) via Ctrl+Home"

        await state.ws_manager.broadcast({
            "type": "dag_updated",
            "dag": state.dag_state,
            "calibration_event": "home_verified",
            "verified": is_verified,
            "first_line": detected_first
        })
        return {"status": "success", "verified": is_verified, "first_line": detected_first}

def _get_active_capture_lock_info() -> Dict[str, Any]:
    """Returns live capture ownership metadata for the current stage so project/part navigation
    never accidentally aborts, overwrites, or redirects an in-progress capture."""
    from services.session_manager import session_manager
    sess = session_manager.get_current_session()
    is_loop = bool(getattr(state, "capture_loop_running", False))
    running_groups: List[str] = []
    is_full = False
    if sess is not None:
        try:
            running_groups = list(sess.get_running_groups() or [])
            is_full = bool(sess.is_full_pipeline_active())
        except Exception:
            pass
    is_capturing = bool(is_loop or is_full or len(running_groups) > 0)
    cap_pid = (sess.active_project_id if sess is not None else None) or state.get_current_project_id()
    cap_proj = db.get_project(cap_pid) if cap_pid else None
    mp = state.multipart_bundle_state if isinstance(state.multipart_bundle_state, dict) else {}
    cap_bundle_id = str((cap_proj or {}).get("bundle_id") or mp.get("bundle_id") or "").strip() or None
    cap_bundle_name = str((cap_proj or {}).get("bundle_name") or mp.get("base_prefix") or (cap_proj or {}).get("name") or "").strip() or None
    cap_proj_name = str((cap_proj or {}).get("name") or cap_bundle_name or "").strip() or None
    frames_count = len(state.captured_frames) if state.captured_frames else int((cap_proj or {}).get("frame_count") or 0)
    lines_count = len(state.document_lines) if state.document_lines else int((cap_proj or {}).get("line_count") or 0)
    return {
        "is_capturing": is_capturing,
        "project_id": cap_pid,
        "bundle_id": cap_bundle_id,
        "bundle_name": cap_bundle_name,
        "project_name": cap_proj_name,
        "frames_count": frames_count,
        "lines_count": lines_count,
        "running_groups": running_groups,
    }


def _build_readonly_inspect_payload(project_id: str, cap_info: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Builds a complete read-only analysis payload for `project_id` strictly from SQLite
    without touching `db.activate_project`, `state.active_project_id`, `state.captured_frames`,
    `state.document_lines`, `state.multipart_bundle_state`, or any running DAG task."""
    from routers.frames_document import _build_project_readonly_doc_payload, _annotate_frame_image_availability
    from dag_nodes.part_wrap_align_node import enrich_frames_with_wrap_telemetry

    proj = db.get_project(project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found")
    frames_list = db.get_frames(project_id, include_boxes=False)
    enrich_frames_with_wrap_telemetry(
        frames_list,
        target_total_lines=int(proj.get("target_total_lines") or 0),
        declared_part_chars=int(proj.get("declared_part_chars") or 0),
    )
    _annotate_frame_image_availability(frames_list)
    doc_payload = _build_project_readonly_doc_payload(project_id, summary_only=False, limit=120)
    all_projs = db.get_projects()
    return {
        "status": "analyzing_readonly",
        "read_only": True,
        "capture_protected": bool(cap_info and cap_info.get("is_capturing")),
        "capturing": cap_info or _get_active_capture_lock_info(),
        "project": proj,
        "projects": all_projs,
        "frames": frames_list,
        "document": doc_payload,
    }


@router.get("/api/projects/{project_id}/inspect-view")
async def inspect_project_readonly(project_id: str):
    """Non-disruptive read-only analysis view of any project/part while another project captures."""
    from services.session_manager import run_in_session_thread
    cap_info = _get_active_capture_lock_info()
    return await run_in_session_thread(_build_readonly_inspect_payload, project_id, cap_info)


@router.post("/api/projects/{project_id}/activate")
async def activate_project(project_id: str, payload: Optional[Dict[str, Any]] = Body(default=None)):
    payload = payload or {}
    read_only_analyze = bool(payload.get("read_only_analyze", False))
    abort_active_capture = bool(payload.get("abort_active_capture", False))

    cap_info = _get_active_capture_lock_info()
    is_different_from_capturing = bool(
        cap_info["is_capturing"]
        and cap_info["project_id"]
        and str(cap_info["project_id"]) != str(project_id)
    )

    # Data-Safety Guard: NEVER clobber an active capture unless the user explicitly confirmed abort!
    if read_only_analyze or (is_different_from_capturing and not abort_active_capture):
        from services.session_manager import run_in_session_thread
        return await run_in_session_thread(_build_readonly_inspect_payload, project_id, cap_info)

    if is_different_from_capturing and abort_active_capture:
        try:
            from routers.dag_helpers import stop_all_dag_groups
            await stop_all_dag_groups(
                reason=f"User confirmed aborting capture of {cap_info.get('project_name') or cap_info.get('project_id')} to switch to {project_id}"
            )
        except Exception:
            pass

    if not db.activate_project(project_id):
        raise HTTPException(status_code=404, detail="Project not found")
    try:
        from routers.frames_document import clear_ocr_inspect_cache
        clear_ocr_inspect_cache()
    except Exception:
        pass
    proj = db.get_project(project_id)
    # Prevent stale multipart/map summary from a DIFFERENT bundle bleeding into the newly activated project
    try:
        mp_cur = state.multipart_bundle_state or {}
        mp_refs = [
            mp_cur.get("bundle_id"),
            mp_cur.get("base_prefix"),
            mp_cur.get("map_file_name"),
            (mp_cur.get("bundle_map_summary") or {}).get("bundle_id") if isinstance(mp_cur.get("bundle_map_summary"), dict) else None,
            (mp_cur.get("bundle_map_summary") or {}).get("map_file_name") if isinstance(mp_cur.get("bundle_map_summary"), dict) else None,
        ]
        proj_ref = (proj or {}).get("bundle_id") or (proj or {}).get("bundle_name") or (proj or {}).get("name") or ""
        non_empty_mp = [str(r) for r in mp_refs if r and str(r).strip()]
        if non_empty_mp and proj_ref:
            if not any(state._identifiers_match_same_bundle(r, proj_ref) for r in non_empty_mp):
                state.reset_multipart_and_codescan_state(
                    preserve_auto_chain=True,
                    clear_alignment_filename=False,
                    remove_manifest_png=False,
                    persist_trace=False,
                )
    except Exception:
        pass
    state.load_persisted_state()
    frames_list = db.get_frames(project_id)
    from routers.frames_document import _doc_payload, _get_available_ocr_images
    doc_payload = _doc_payload()
    ocr_imgs = _get_available_ocr_images(project_id=project_id)
    all_projs = db.get_projects()

    diag = state.get_loop_diagnosis()
    await state.ws_manager.broadcast({
        "type": "project_switched",
        "project": proj,
        "projects": all_projs,
        "dag": state.dag_state,
        "telemetry": state.latest_telemetry,
        "diagnosis": diag,
        "multipart_state": state.multipart_bundle_state,
    })
    await state.ws_manager.broadcast({
        "type": "frame_deleted" if frames_list else "frames_purged",
        "frames": frames_list
    })
    await state.ws_manager.broadcast({
        "type": "document_updated",
        "data": doc_payload
    })
    try:
        from services.session_manager import session_manager
        await state.ws_manager.broadcast_all({
            "type": "sessions_updated",
            "sessions": session_manager.list_sessions(),
        })
    except Exception:
        pass

    return {
        "status": "success",
        "read_only": False,
        "project": proj,
        "projects": all_projs,
        "frames": frames_list,
        "document": doc_payload,
        "telemetry": state.latest_telemetry,
        "token_stats": state.token_stats,
        "dag": state.dag_state,
        "loop_diagnosis": diag,
        "multipart_state": state.multipart_bundle_state,
        "ocr_images": ocr_imgs
    }


def _collect_deleted_project_refs(
    proj_rows: List[Dict[str, Any]],
    bundle_id: str = "",
) -> Tuple[set, set]:
    """Collects `(bundle_refs, specific_folder_names)` from deleted project rows AND matching
    live `multipart_bundle_state` so `_map.md` captures, thumbnails, exports, timelines,
    diagnostics trace, and any stray folder-linked SQLite rows (e.g. `Analyzer_12-23-05`) are
    all purged cleanly without ever touching unrelated projects."""
    refs: set = set()
    specific_folders: set = set()

    def _add_ref(val: Any) -> None:
        s = str(val or "").strip()
        if s:
            refs.add(s)

    def _add_folder(val: Any) -> None:
        s = str(val or "").strip()
        if s and db.is_specific_project_folder(s):
            specific_folders.add(s)
            refs.add(s)

    _add_ref(bundle_id)
    for p in (proj_rows or []):
        if not isinstance(p, dict):
            continue
        for k in ("name", "bundle_id", "bundle_name", "part_file_name"):
            _add_ref(p.get(k))
        _add_folder(p.get("category_folder"))
        for jkey in ("part_header", "p0_verification"):
            jobj = p.get(jkey)
            if isinstance(jobj, dict):
                _add_ref(jobj.get("map_file_name"))
                _add_ref(jobj.get("file_name"))
                _add_folder(jobj.get("folder_name"))
                _add_folder(jobj.get("base_folder_name"))

    # If live multipart_bundle_state refers to the same bundle/project, pull its folder_name / base_folder_name too!
    mp = state.multipart_bundle_state if isinstance(state.multipart_bundle_state, dict) else {}
    mp_cands = [
        mp.get("bundle_id"),
        mp.get("base_prefix"),
        mp.get("map_file_name"),
        mp.get("active_file_name"),
        mp.get("folder_name"),
        mp.get("base_folder_name"),
    ]
    if any(
        mc and r and (str(mc).strip().lower() == r.lower() or state._identifiers_match_same_bundle(mc, r))
        for mc in mp_cands
        for r in list(refs)
    ):
        _add_ref(mp.get("bundle_id"))
        _add_ref(mp.get("base_prefix"))
        _add_ref(mp.get("map_file_name"))
        _add_folder(mp.get("folder_name"))
        _add_folder(mp.get("base_folder_name"))

    return refs, specific_folders


def _cleanup_deleted_bundle_artifacts(
    *,
    project_ids: set,
    bundle_id: str = "",
    bundle_refs: Optional[set] = None,
    specific_folders: Optional[set] = None,
    clean_bundle_level_files: bool = True,
    clean_temp_dag_pngs: bool = False,
) -> Dict[str, int]:
    """
    Removes ALL disk artifacts and in-memory caches associated with deleted project(s) / bundle(s):
      - `calib_end_<pid>.png`, `calib_home_<pid>.png`, and `storage/sandbox/<pid>/`
      - Prunes `recapture_queue.json` and resets `project_diagnostics_trace.json` (both server & mirror)
        whenever they reference any deleted project, bundle, or specific folder name (e.g. `Analyzer_12-23-05`)
      - When `clean_bundle_level_files` is True (whole bundle deleted or last part deleted):
        - Matching `p0_map_<slug>_pg*.png` screenshots AND cached `p0_map_<slug>_pg*.*` thumbnails
        - Matching `bundle_maps/<bundle_id>_map.json` snapshot files + in-memory OCR/summary caches
        - Matching `storage/bundle_scan_timelines/<bundle_id>.json` timeline files
        - Matching `storage/bundles/<bundle_id>/` and `storage/exports/*` artifacts
        - `bundle_folder_manifest.png`
    """
    import shutil

    removed = {
        "map_pngs": 0,
        "map_thumbs": 0,
        "map_snapshots": 0,
        "sandboxes": 0,
        "timelines": 0,
        "bundles": 0,
        "exports": 0,
        "temp_pngs": 0,
        "trace_reset": 0,
    }
    raw_refs = set(str(r).strip() for r in (bundle_refs or set()) if r and str(r).strip())
    if bundle_id and str(bundle_id).strip():
        raw_refs.add(str(bundle_id).strip())
    for sf in (specific_folders or set()):
        if sf and db.is_specific_project_folder(sf):
            raw_refs.add(str(sf).strip())
    pid_strs = {str(p).strip() for p in (project_ids or set()) if str(p or "").strip()}

    # 1. Per-project calibration images & sandbox directories
    for d_pid in pid_strs:
        for calib_name in (f"calib_end_{d_pid}.png", f"calib_home_{d_pid}.png"):
            calib_p = state.FRAMES_DIR / calib_name
            if calib_p.exists():
                try:
                    calib_p.unlink()
                    removed["temp_pngs"] += 1
                except OSError:
                    pass
        for sbox_root in (
            config.STORAGE_DIR / "sandbox",
            Path(db.DB_PATH).parent.parent / "storage" / "sandbox",
            Path(db.DB_PATH).parent / "sandbox",
            Path(__file__).resolve().parents[2] / "storage" / "sandbox",
        ):
            if not sbox_root.exists() or not sbox_root.is_dir():
                continue
            cand_sb_dirs = [sbox_root / d_pid]
            try:
                for sub in sbox_root.iterdir():
                    if sub.is_dir():
                        cand_sb_dirs.append(sub / d_pid)
            except OSError:
                pass
            for sb_dir in cand_sb_dirs:
                if sb_dir.exists() and sb_dir.is_dir():
                    try:
                        shutil.rmtree(sb_dir, ignore_errors=True)
                        removed["sandboxes"] += 1
                    except Exception:
                        pass

    if clean_temp_dag_pngs or clean_bundle_level_files:
        tmp_names = ["bundle_folder_manifest.png"]
        if clean_temp_dag_pngs:
            tmp_names.extend(["dag_node3_capture_temp.png", "dag_node1_end.png", "dag_node2_home.png"])
        for tmp_file in tmp_names:
            tmp_p = state.FRAMES_DIR / tmp_file
            if tmp_p.exists():
                try:
                    tmp_p.unlink()
                    removed["temp_pngs"] += 1
                except OSError:
                    pass

    # 1b. Prune deleted project/frame entries from `recapture_queue.json`
    try:
        rq_file = getattr(state, "RECAPTURE_QUEUE_FILE", None)
        if rq_file and Path(rq_file).exists():
            rq_data = json.loads(Path(rq_file).read_text(encoding="utf-8"))
            if isinstance(rq_data, list):
                kept = [
                    it for it in rq_data
                    if not (isinstance(it, dict) and str(it.get("project_id") or "") in pid_strs)
                ]
                if len(kept) != len(rq_data):
                    Path(rq_file).write_text(json.dumps(kept, indent=2), encoding="utf-8")
    except Exception:
        pass

    def _matches_deleted_bundle_stem(cand: str) -> bool:
        c = str(cand or "").strip()
        if not c:
            return False
        c_norm = db._norm_folder_key(c)
        for r in raw_refs:
            if c.lower() == r.lower() or state._identifiers_match_same_bundle(c, r):
                return True
            r_norm = db._norm_folder_key(r)
            if len(r_norm) >= 5 and len(c_norm) >= 5 and (c_norm == r_norm):
                return True
        return False

    # 1c. Reset `project_diagnostics_trace.json` (both server storage & workspace mirror) if it references the deleted project/bundle/folder
    try:
        trace_paths = [
            getattr(state, "DIAGNOSTICS_TRACE_FILE", None),
            getattr(state, "_WORKSPACE_MIRROR_TRACE_FILE", None),
        ]
        for tp in trace_paths:
            if not tp or not Path(tp).exists():
                continue
            try:
                tdata = json.loads(Path(tp).read_text(encoding="utf-8"))
            except Exception:
                continue
            if not isinstance(tdata, dict):
                continue
            t_pid = str(tdata.get("project_id") or "").strip()
            t_name = str(tdata.get("project_name") or "").strip()
            bmd = tdata.get("bundle_metadata_driver") if isinstance(tdata.get("bundle_metadata_driver"), dict) else {}
            t_refs = [t_name, bmd.get("bundle_id"), bmd.get("name"), bmd.get("bundle_name"), bmd.get("folder_name")]
            if (t_pid and t_pid in pid_strs) or any(_matches_deleted_bundle_stem(tr) for tr in t_refs if tr):
                clean_trace = {
                    "project_id": None,
                    "project_name": "",
                    "target_total_lines": 0,
                    "highest_line_acquired": 0,
                    "is_completed": False,
                    "current_status": "IDLE",
                    "metadata_driver_active": False,
                    "bundle_metadata_driver": {},
                    "part_metadata_driver": {},
                    "codescan_start_traces": [],
                    "active_codescan_file": None,
                    "process_accuracy": {},
                    "stop_and_restart_log": [],
                    "loop_runs": [],
                    "lifecycle_events": [],
                }
                Path(tp).write_text(json.dumps(clean_trace, indent=2), encoding="utf-8")
                removed["trace_reset"] += 1
    except Exception:
        pass

    if not clean_bundle_level_files or not raw_refs:
        return removed

    # 2. Bundle `_map.json` snapshot(s) in bundle_maps/
    try:
        from services.bundle_map_parser import get_bundle_maps_dir, invalidate_bundle_map_summaries_cache
        bmaps_dir = get_bundle_maps_dir()
        if bmaps_dir.exists():
            if bundle_id:
                exact_snap = bmaps_dir / f"{bundle_id}_map.json"
                if exact_snap.exists():
                    try:
                        exact_snap.unlink()
                        removed["map_snapshots"] += 1
                    except OSError:
                        pass
            for snap_f in list(bmaps_dir.glob("*_map.json")):
                stem_no_map = re.sub(r"_map$", "", snap_f.stem, flags=re.IGNORECASE)
                if _matches_deleted_bundle_stem(stem_no_map):
                    try:
                        snap_f.unlink()
                        removed["map_snapshots"] += 1
                    except OSError:
                        pass
        invalidate_bundle_map_summaries_cache()
    except Exception:
        pass

    # 3. Bundle `p0_map_<slug>_pg<N>.png` captures across frame directories (strictly matched to deleted bundle!)
    pg_re = re.compile(r"^p0_map_(.+)_pg\d+\.png$", re.IGNORECASE)
    cand_dirs = []
    seen_dirs = set()
    for d in (state.FRAMES_DIR, *getattr(db, "ALL_FRAMES_DIRS", [])):
        if d and Path(d).exists():
            key = str(Path(d).resolve()).lower()
            if key not in seen_dirs:
                seen_dirs.add(key)
                cand_dirs.append(Path(d))
    for fdir in cand_dirs:
        try:
            for p_f in list(fdir.glob("p0_map_*_pg*.png")):
                m = pg_re.match(p_f.name)
                if not m:
                    continue
                slug_clean = re.sub(r"_(?:map_)?md$", "", m.group(1), flags=re.IGNORECASE)
                slug_clean = re.sub(r"_map$", "", slug_clean, flags=re.IGNORECASE)
                if _matches_deleted_bundle_stem(slug_clean):
                    try:
                        p_f.unlink()
                        removed["map_pngs"] += 1
                    except OSError:
                        pass
        except OSError:
            pass

    # 3b. Matching cached `p0_map_<slug>_pg<N>_*.webp|jpg|png` thumbnails + in-memory OCR & thumbnail caches
    try:
        from routers.frames_document import THUMBNAILS_DIR as _THUMBS_DIR, _get_cached_thumbnail_bytes
        if _THUMBS_DIR.exists():
            thumb_re = re.compile(r"^p0_map_(.+)_pg\d+(?:_\d+x\d+)?\.[a-z0-9]+$", re.IGNORECASE)
            removed_thumb = False
            for t_f in list(_THUMBS_DIR.glob("p0_map_*_pg*")):
                mt = thumb_re.match(t_f.name)
                if not mt:
                    continue
                t_slug = re.sub(r"_(?:map_)?md$", "", mt.group(1), flags=re.IGNORECASE)
                t_slug = re.sub(r"_map$", "", t_slug, flags=re.IGNORECASE)
                if _matches_deleted_bundle_stem(t_slug):
                    try:
                        t_f.unlink()
                        removed["map_thumbs"] += 1
                        removed_thumb = True
                    except OSError:
                        pass
            if removed_thumb:
                _get_cached_thumbnail_bytes.cache_clear()
    except Exception:
        pass
    try:
        from services import map_ocr_engine as _moe
        with _moe._MAP_FRAME_CACHE_LOCK:
            _moe._MAP_FRAME_CACHE.clear()
    except Exception:
        pass

    # 4. Bundle scan timeline JSON file(s)
    safe_bid = re.sub(r"[^a-zA-Z0-9_.-]+", "_", bundle_id) if bundle_id else ""
    for tl_root in (config.STORAGE_DIR / "bundle_scan_timelines", Path(db.DB_PATH).parent.parent / "storage" / "bundle_scan_timelines"):
        if tl_root.exists():
            for tl_f in list(tl_root.glob("*.json")):
                if (safe_bid and tl_f.stem.lower() == safe_bid.lower()) or _matches_deleted_bundle_stem(tl_f.stem):
                    try:
                        tl_f.unlink()
                        removed["timelines"] += 1
                    except OSError:
                        pass

    # 5. Exported bundles & markdown files in server/storage and workspace storage
    ws_storage = Path(__file__).resolve().parents[2] / "storage"
    for b_root in (config.STORAGE_DIR / "bundles", getattr(db, "BUNDLES_DIR", None), ws_storage / "bundles"):
        if not b_root or not Path(b_root).exists():
            continue
        for ent in list(Path(b_root).iterdir()):
            if (safe_bid and ent.name.lower() == safe_bid.lower()) or _matches_deleted_bundle_stem(ent.stem):
                try:
                    if ent.is_dir():
                        shutil.rmtree(ent, ignore_errors=True)
                    else:
                        ent.unlink(missing_ok=True)
                    removed["bundles"] += 1
                except OSError:
                    pass
    for e_root in (config.STORAGE_DIR / "exports", getattr(db, "EXPORTS_DIR", None), ws_storage / "exports"):
        if not e_root or not Path(e_root).exists():
            continue
        for ent in list(Path(e_root).iterdir()):
            if _matches_deleted_bundle_stem(ent.stem):
                try:
                    if ent.is_dir():
                        shutil.rmtree(ent, ignore_errors=True)
                    else:
                        ent.unlink(missing_ok=True)
                    removed["exports"] += 1
                except OSError:
                    pass

    return removed

def _reset_dag_and_runtime_after_project_delete(has_active_project: bool, stopped_processes: Dict[str, Any]) -> None:
    """Resets DAG, telemetry, and orchestration states cleanly after deleting project(s) and stopping background tasks."""
    stopped_global = bool(stopped_processes.get("stopped_global"))
    if not has_active_project:
        for node_data in state.dag_state.get("nodes", {}).values():
            node_data.update({
                "status": "idle",
                "is_active": False,
                "error": None,
                "telemetry_insight": None,
                "total_lines": 0,
            })
        for grp_data in state.dag_state.get("groups", {}).values():
            grp_data.update({
                "status": "idle",
                "progress": None,
            })
        state.dag_state["current_active_node"] = None
        state.dag_state["current_active_group"] = None
        state.latest_telemetry["target_total_lines"] = 0
        state.latest_telemetry["current_top_line"] = 0
        state.latest_telemetry["current_bottom_line"] = 0
        state.latest_telemetry["current_page"] = 0
        state.latest_telemetry["is_pacing"] = False
        state.latest_telemetry["phase"] = "IDLE"
        state.latest_telemetry["status_message"] = "Rehydrate Studio ready"
        state.orchestration_state["eof_reached"] = False
        state.orchestration_state["manual_attention_required"] = False
        state.orchestration_state["halt_reason"] = None
        state.orchestration_state["status"] = "IDLE"
        state.orchestration_state["active_step"] = "START_READY"
        state.headless_telemetry_session["is_active"] = False
        state.headless_telemetry_session["status"] = "IDLE"
        state.capture_loop_running = False
        state.bundle_detect_running = False
    elif stopped_global:
        for node_data in state.dag_state.get("nodes", {}).values():
            if node_data.get("is_active") or node_data.get("status") in ("active", "running", "aborted"):
                node_data.update({
                    "status": "idle",
                    "is_active": False,
                    "error": None,
                })
        for grp_data in state.dag_state.get("groups", {}).values():
            if grp_data.get("status") in ("active", "running") or grp_data.get("progress"):
                grp_data.update({
                    "status": "idle",
                    "progress": None,
                })
        state.dag_state["current_active_node"] = None
        state.dag_state["current_active_group"] = None
        state.latest_telemetry["is_pacing"] = False
        if str(state.latest_telemetry.get("phase") or "").startswith("DAG_"):
            state.latest_telemetry["phase"] = "IDLE"
        state.orchestration_state["status"] = "IDLE"
        state.orchestration_state["active_step"] = "START_READY"
        state.headless_telemetry_session["is_active"] = False
        state.capture_loop_running = False
        state.bundle_detect_running = False


async def _broadcast_stopped_processes_after_delete(
    stop_res: Dict[str, Any],
    has_active_project: bool,
    reason: str,
) -> None:
    if not (stop_res.get("stopped_global") or not has_active_project):
        return
    try:
        await state.ws_manager.broadcast({
            "type": "auto_new_project_pipeline_status",
            "pipeline": "auto_new_project_full_dag",
            "stage": "cancelled",
            "status": "cancelled",
            "percent": 0,
            "message": reason,
            "dag": state.dag_state,
            "telemetry": state.latest_telemetry,
        })
        await state.ws_manager.broadcast({
            "type": "capture_loop_status",
            "running": False,
            "dag": state.dag_state,
            "telemetry": state.latest_telemetry,
        })
        await state.ws_manager.broadcast({
            "type": "project_init_progress",
            "stage": reason,
            "percent": 0,
            "status": "cancelled",
            "dag": state.dag_state,
            "telemetry": state.latest_telemetry,
        })
        await state.ws_manager.broadcast({
            "type": "dag_updated",
            "dag": state.dag_state,
            "telemetry": state.latest_telemetry,
        })
    except Exception as be:
        print(f"[project_delete] Stop-broadcast warning: {be}")


@router.delete("/api/projects/bundle/{bundle_id}")
async def delete_project_bundle(bundle_id: str):
    from routers.dag_helpers import (
        is_full_pipeline_running,
        is_p0_group_running,
        stop_background_processes_for_project_deletion,
    )

    parts = db.get_bundle_projects(bundle_id)
    part_ids = {p.get("id") for p in parts if p.get("id")}
    was_current = bool(state.get_current_project_id() in part_ids)
    bundle_names_deleted, specific_folders_deleted = _collect_deleted_project_refs(parts, bundle_id=bundle_id)
    state.mark_bundle_deleted(bundle_names_deleted)
    for pid_m in part_ids:
        state.mark_project_id_deleted(pid_m)

    # Stop & await all background tasks (auto-create pipeline, P0, G2 init, G3/G4 capture/OCR,
    # device switches, sequential rescan, analyzer) BEFORE deleting DB rows and resetting state.
    stop_res = await stop_background_processes_for_project_deletion(
        project_ids=list(part_ids),
        bundle_id=bundle_id,
        bundle_refs=list(bundle_names_deleted),
        was_current=was_current,
        reason=f"Project bundle '{bundle_id}' deleted by user",
    )

    # Re-check bundle parts AND any stray SQLite rows matching the specific folder name (e.g. `Analyzer_12-23-05`)
    for extra_p in db.get_bundle_projects(bundle_id):
        if extra_p.get("id"):
            part_ids.add(extra_p["id"])
            state.mark_project_id_deleted(extra_p["id"])
    related_folder_pids = db.find_project_ids_matching_folder_or_bundle(
        folder_names=specific_folders_deleted,
        bundle_ids={bundle_id},
        exclude_ids=part_ids,
    )
    for rf_pid in related_folder_pids:
        part_ids.add(rf_pid)
        state.mark_project_id_deleted(rf_pid)

    pre_bundle_dyn_tables: List[str] = []
    try:
        from services.session_db_manager import session_db_manager
        for _csid in session_db_manager._discover_existing_session_ids():
            for _pid_pre in part_ids:
                pre_bundle_dyn_tables.extend(
                    session_db_manager.list_project_dynamic_tables(_pid_pre, session_id=_csid)
                )
    except Exception:
        pass

    deleted_ids = db.delete_bundle_projects(bundle_id)
    for extra_pid in list(part_ids):
        if extra_pid not in deleted_ids and db.delete_project(extra_pid):
            deleted_ids.append(extra_pid)
    session_db_cleanup: Dict[str, Any] = {"dropped_tables": [], "cleaned_sessions": [], "sandbox_dirs_removed": []}
    try:
        from services.session_db_manager import session_db_manager
        session_db_cleanup = session_db_manager.delete_bundle_from_session_db(
            bundle_id,
            project_ids=list(part_ids | set(deleted_ids)),
            all_sessions=True,
        )
    except Exception:
        pass
    all_dropped_bundle_tables = sorted(
        set(pre_bundle_dyn_tables) | set(session_db_cleanup.get("dropped_tables") or [])
    )
    session_db_cleanup["dropped_tables"] = all_dropped_bundle_tables
    orphans_purged = db.purge_orphaned_sqlite_records()
    try:
        from services.session_manager import session_manager as _sm_del
        for d_pid_s in (part_ids | set(deleted_ids)):
            _sm_del.clear_deleted_project_from_sessions(d_pid_s, deleted_bundle_refs=bundle_names_deleted)
    except Exception:
        pass
    from routers.frames_document import clear_ocr_inspect_cache, _doc_payload
    clear_ocr_inspect_cache()

    artifacts_cleaned = _cleanup_deleted_bundle_artifacts(
        project_ids=part_ids | set(deleted_ids),
        bundle_id=bundle_id,
        bundle_refs=bundle_names_deleted,
        specific_folders=specific_folders_deleted,
        clean_bundle_level_files=True,
        clean_temp_dag_pngs=bool(was_current or stop_res.get("stopped_global")),
    )
    artifacts_cleaned["sqlite_orphans"] = sum(int(v or 0) for v in orphans_purged.values())

    mp_ref_now = (
        state.multipart_bundle_state.get("bundle_id")
        or state.multipart_bundle_state.get("base_prefix")
        or state.multipart_bundle_state.get("folder_name")
        or state.multipart_bundle_state.get("map_file_name")
        or ((state.multipart_bundle_state.get("bundle_map_summary") or {}).get("bundle_id") if isinstance(state.multipart_bundle_state.get("bundle_map_summary"), dict) else "")
        or ""
    )
    if (
        was_current
        or stop_res.get("stopped_any")
        or not db.get_active_project()
        or any(state._identifiers_match_same_bundle(dn, mp_ref_now) for dn in bundle_names_deleted if dn)
    ):
        state.reset_multipart_and_codescan_state(
            preserve_auto_chain=True,
            clear_alignment_filename=True,
            remove_manifest_png=True,
            persist_trace=True,
        )

    state.captured_frames.clear()
    state.document_lines.clear()
    state.recapture_queue.clear()
    state.load_persisted_state()
    active_proj = db.get_active_project()
    active_pid = active_proj["id"] if active_proj else None
    all_projects = db.get_projects()

    _reset_dag_and_runtime_after_project_delete(bool(active_proj), stop_res)
    if not active_proj:
        state.save_persisted_state()

    await _broadcast_stopped_processes_after_delete(
        stop_res,
        bool(active_proj),
        f"Background processes stopped: bundle '{bundle_id}' deleted.",
    )

    try:
        for d_pid in deleted_ids:
            await state.ws_manager.broadcast({
                "type": "project_deleted",
                "project_id": d_pid,
                "active_project": active_proj,
                "projects": all_projects,
                "multipart_state": state.multipart_bundle_state,
                "telemetry": state.latest_telemetry,
                "dag": state.dag_state,
                "stopped_processes": stop_res,
                "auto_pipeline_running": is_full_pipeline_running(),
                "p0_running": is_p0_group_running(),
                "capture_loop_running": bool(getattr(state, "capture_loop_running", False)),
            })
        await state.ws_manager.broadcast({
            "type": "project_switched",
            "project": active_proj,
            "projects": all_projects,
            "multipart_state": state.multipart_bundle_state,
            "telemetry": state.latest_telemetry,
            "dag": state.dag_state,
        })
        await state.ws_manager.broadcast({
            "type": "multipart_transition_status",
            "multipart_state": state.multipart_bundle_state,
        })
        await state.ws_manager.broadcast({
            "type": "frames_purged" if not active_proj else "frame_deleted",
            "frames": db.get_frames(active_pid)
        })
        await state.ws_manager.broadcast({
            "type": "document_updated",
            "data": _doc_payload()
        })
    except Exception as be:
        print(f"[delete_project_bundle] Broadcast warning: {be}")

    return {
        "status": "success",
        "deleted_bundle_id": bundle_id,
        "deleted_project_ids": deleted_ids,
        "dropped_tables": session_db_cleanup.get("dropped_tables", []),
        "session_db_cleanup": session_db_cleanup,
        "artifacts_cleaned": artifacts_cleaned,
        "active_project": active_proj,
        "projects": all_projects,
        "multipart_state": state.multipart_bundle_state,
        "telemetry": state.latest_telemetry,
        "dag": state.dag_state,
        "stopped_processes": stop_res,
        "auto_pipeline_running": is_full_pipeline_running(),
        "p0_running": is_p0_group_running(),
        "capture_loop_running": bool(getattr(state, "capture_loop_running", False)),
    }

@router.delete("/api/projects/{project_id}")
async def delete_project(project_id: str):
    from routers.dag_helpers import (
        is_full_pipeline_running,
        is_p0_group_running,
        stop_background_processes_for_project_deletion,
    )

    was_current = (state.get_current_project_id() == project_id)
    deleted_proj_info = db.get_project(project_id) or {}
    deleted_bundle_id = str(deleted_proj_info.get("bundle_id") or "")
    deleted_bundle_ref = (
        deleted_proj_info.get("bundle_name")
        or deleted_bundle_id
        or deleted_proj_info.get("part_file_name")
        or deleted_proj_info.get("name")
        or ""
    )
    deleted_refs_all, specific_folders_deleted = _collect_deleted_project_refs(
        [deleted_proj_info] if deleted_proj_info else [],
        bundle_id=deleted_bundle_id,
    )
    deleted_part_num = int(deleted_proj_info.get("part_number") or 0)
    state.mark_project_id_deleted(project_id)
    if deleted_bundle_ref and deleted_part_num > 0:
        state.mark_bundle_part_deleted(deleted_bundle_ref, deleted_part_num)

    # Check proactively if this is the last part in its bundle so P0/pipeline cannot resurrect sibling parts
    pre_remaining_in_bundle = [
        p for p in (db.get_bundle_projects(deleted_bundle_id) if deleted_bundle_id else [])
        if p.get("id") != project_id
    ]
    if not pre_remaining_in_bundle and deleted_refs_all:
        state.mark_bundle_deleted(deleted_refs_all)

    # Stop & await all background tasks BEFORE deleting DB records and resetting runtime state.
    stop_res = await stop_background_processes_for_project_deletion(
        project_ids=[project_id],
        bundle_id=deleted_bundle_id or None,
        bundle_refs=list(deleted_refs_all),
        was_current=was_current,
        reason=f"Project '{deleted_proj_info.get('name') or project_id}' deleted by user",
    )

    deleted_pid_set = {project_id}
    # Capture dynamic table names right before deletion so the API response reports every table dropped
    pre_dyn_tables: List[str] = []
    try:
        from services.session_db_manager import session_db_manager
        for _csid in session_db_manager._discover_existing_session_ids():
            pre_dyn_tables.extend(session_db_manager.list_project_dynamic_tables(project_id, session_id=_csid))
    except Exception:
        pass
    db.delete_project(project_id)
    remaining_in_bundle = db.get_bundle_projects(deleted_bundle_id) if deleted_bundle_id else []
    if not remaining_in_bundle:
        # Also remove any stray SQLite project rows associated with the exact same specific folder name (e.g. `Analyzer_12-23-05`)
        extra_folder_pids = db.find_project_ids_matching_folder_or_bundle(
            folder_names=specific_folders_deleted,
            bundle_ids={deleted_bundle_id} if deleted_bundle_id else set(),
            exclude_ids=deleted_pid_set,
        )
        for ef_pid in extra_folder_pids:
            state.mark_project_id_deleted(ef_pid)
            try:
                from services.session_db_manager import session_db_manager
                for _csid in session_db_manager._discover_existing_session_ids():
                    pre_dyn_tables.extend(session_db_manager.list_project_dynamic_tables(ef_pid, session_id=_csid))
            except Exception:
                pass
            if db.delete_project(ef_pid):
                deleted_pid_set.add(ef_pid)
        if deleted_refs_all:
            state.mark_bundle_deleted(deleted_refs_all)
        if deleted_bundle_id:
            try:
                from services.session_db_manager import session_db_manager
                session_db_manager.delete_bundle_from_session_db(
                    deleted_bundle_id,
                    project_ids=list(deleted_pid_set),
                    all_sessions=True,
                )
            except Exception:
                pass
    dropped_tables_report = sorted(set(pre_dyn_tables))

    orphans_purged = db.purge_orphaned_sqlite_records()
    try:
        from services.session_manager import session_manager as _sm_del_p
        for d_pid_s in deleted_pid_set:
            _sm_del_p.clear_deleted_project_from_sessions(
                d_pid_s,
                deleted_bundle_refs=deleted_refs_all if not remaining_in_bundle else None,
            )
    except Exception:
        pass
    from routers.frames_document import clear_ocr_inspect_cache
    clear_ocr_inspect_cache()

    artifacts_cleaned = _cleanup_deleted_bundle_artifacts(
        project_ids=deleted_pid_set,
        bundle_id=deleted_bundle_id,
        bundle_refs=deleted_refs_all,
        specific_folders=specific_folders_deleted,
        clean_bundle_level_files=bool(not remaining_in_bundle),
        clean_temp_dag_pngs=bool(was_current or stop_res.get("stopped_global")),
    )
    artifacts_cleaned["sqlite_orphans"] = sum(int(v or 0) for v in orphans_purged.values())

    mp_ref_now = (
        state.multipart_bundle_state.get("bundle_id")
        or state.multipart_bundle_state.get("base_prefix")
        or state.multipart_bundle_state.get("folder_name")
        or state.multipart_bundle_state.get("map_file_name")
        or ((state.multipart_bundle_state.get("bundle_map_summary") or {}).get("bundle_id") if isinstance(state.multipart_bundle_state.get("bundle_map_summary"), dict) else "")
        or ""
    )
    if (
        was_current
        or stop_res.get("stopped_any")
        or not db.get_active_project()
        or (
            not remaining_in_bundle
            and deleted_bundle_ref
            and mp_ref_now
            and state._identifiers_match_same_bundle(deleted_bundle_ref, mp_ref_now)
        )
    ):
        state.reset_multipart_and_codescan_state(
            preserve_auto_chain=True,
            clear_alignment_filename=True,
            remove_manifest_png=True,
            persist_trace=True,
        )

    state.captured_frames.clear()
    state.document_lines.clear()
    state.recapture_queue.clear()
    state.load_persisted_state()
    active_proj = db.get_active_project()
    active_pid = active_proj["id"] if active_proj else None
    _reset_dag_and_runtime_after_project_delete(bool(active_proj), stop_res)
    if not active_proj:
        state.reset_multipart_and_codescan_state(
            preserve_auto_chain=True,
            clear_alignment_filename=True,
            remove_manifest_png=True,
            persist_trace=True,
        )
        state.save_persisted_state()

    await _broadcast_stopped_processes_after_delete(
        stop_res,
        bool(active_proj),
        f"Background processes stopped: project '{deleted_proj_info.get('name') or project_id}' deleted.",
    )

    all_projects = db.get_projects()
    # Broadcast project deletion and state synchronization to all connected clients
    try:
        await state.ws_manager.broadcast({
            "type": "project_deleted",
            "project_id": project_id,
            "active_project": active_proj,
            "projects": all_projects,
            "multipart_state": state.multipart_bundle_state,
            "telemetry": state.latest_telemetry,
            "dag": state.dag_state,
            "stopped_processes": stop_res,
            "auto_pipeline_running": is_full_pipeline_running(),
            "p0_running": is_p0_group_running(),
            "capture_loop_running": bool(getattr(state, "capture_loop_running", False)),
        })
        await state.ws_manager.broadcast({
            "type": "project_switched",
            "project": active_proj,
            "projects": all_projects,
            "multipart_state": state.multipart_bundle_state,
            "telemetry": state.latest_telemetry,
            "dag": state.dag_state,
        })
        await state.ws_manager.broadcast({
            "type": "multipart_transition_status",
            "multipart_state": state.multipart_bundle_state,
        })
        await state.ws_manager.broadcast({
            "type": "frames_purged" if not active_proj else "frame_deleted",
            "frames": db.get_frames(active_pid)
        })
        from routers.frames_document import _doc_payload
        await state.ws_manager.broadcast({
            "type": "document_updated",
            "data": _doc_payload()
        })
    except Exception as be:
        print(f"[delete_project] Broadcast warning: {be}")

    return {
        "status": "success",
        "deleted_project_id": project_id,
        "dropped_tables": dropped_tables_report,
        "artifacts_cleaned": artifacts_cleaned,
        "active_project": active_proj,
        "projects": all_projects,
        "multipart_state": state.multipart_bundle_state,
        "telemetry": state.latest_telemetry,
        "dag": state.dag_state,
        "stopped_processes": stop_res,
        "auto_pipeline_running": is_full_pipeline_running(),
        "p0_running": is_p0_group_running(),
        "capture_loop_running": bool(getattr(state, "capture_loop_running", False)),
    }

@router.post("/api/projects/{project_id}/abort")
async def abort_project(project_id: str):
    from routers.dag_helpers import stop_background_processes_for_project_deletion

    p_pre = db.get_project(project_id)
    if not p_pre:
        raise HTTPException(status_code=404, detail="Project not found")
    stop_res = await stop_background_processes_for_project_deletion(
        project_ids=[project_id],
        bundle_id=str(p_pre.get("bundle_id") or "") or None,
        bundle_refs=[r for r in (p_pre.get("bundle_name"), p_pre.get("bundle_id"), p_pre.get("name")) if r],
        was_current=(state.get_current_project_id() == project_id),
        reason=f"Project '{p_pre.get('name') or project_id}' aborted by user",
    )
    if not db.abort_project(project_id):
        raise HTTPException(status_code=404, detail="Project not found")
    p_info = db.get_project(project_id) or {}
    state.reset_project_diagnostics_trace(project_id=project_id, project_name=p_info.get("name"), target_total_lines=int(p_info.get("target_total_lines") or 0))
    state.load_persisted_state()
    active_proj = db.get_active_project()
    _reset_dag_and_runtime_after_project_delete(bool(active_proj), stop_res)
    await _broadcast_stopped_processes_after_delete(
        stop_res,
        bool(active_proj),
        f"Background processes stopped: project '{p_info.get('name') or project_id}' aborted.",
    )
    await state.ws_manager.broadcast({
        "type": "project_aborted",
        "project_id": project_id,
        "active_project": active_proj,
        "multipart_state": state.multipart_bundle_state,
        "telemetry": state.latest_telemetry,
        "dag": state.dag_state,
        "stopped_processes": stop_res,
    })
    return {
        "status": "success",
        "message": f"Project '{project_id}' aborted and data cleared.",
        "multipart_state": state.multipart_bundle_state,
        "stopped_processes": stop_res,
    }

@router.post("/api/projects/{project_id}/clear")
async def clear_project_data(project_id: str):
    if not db.clear_project_data(project_id):
        raise HTTPException(status_code=404, detail="Project not found")
    p_info = db.get_project(project_id) or {}
    state.reset_project_diagnostics_trace(project_id=project_id, project_name=p_info.get("name"), target_total_lines=int(p_info.get("target_total_lines") or 0))
    state.load_persisted_state()
    active_proj = db.get_active_project()
    await state.ws_manager.broadcast({
        "type": "project_cleared",
        "project_id": project_id,
        "active_project": active_proj,
        "multipart_state": state.multipart_bundle_state,
        "telemetry": state.latest_telemetry,
    })
    return {"status": "success", "message": f"Project '{project_id}' data cleared.", "multipart_state": state.multipart_bundle_state}

def _find_frame_file(frame_id: str, filename: Optional[str] = None) -> Optional[Path]:
    raw_dirs = [state.FRAMES_DIR, db.FRAMES_DIR, config.FRAMES_DIR, getattr(db, "STORAGE_FRAMES_DIR", None)]
    unique_dirs = []
    seen = set()
    for d in raw_dirs:
        if not d:
            continue
        try:
            rk = str(Path(d).resolve()).lower()
            if rk not in seen and Path(d).exists():
                seen.add(rk)
                unique_dirs.append(Path(d))
        except Exception:
            pass

    clean_id = frame_id[:-4] if frame_id.endswith(".png") else frame_id
    candidates = []
    if filename:
        candidates.append(filename)
    for c in (f"{frame_id}.png", frame_id, f"{clean_id}.png"):
        if c not in candidates:
            candidates.append(c)

    for fdir in unique_dirs:
        for cand in candidates:
            try:
                p = fdir / cand
                if p.exists() and p.stat().st_size > 0:
                    return p
            except OSError:
                pass
    return None

def _reconstruct_project_markdown(project_id: str) -> str:
    lines_dict = db.get_document_lines(project_id)
    if not lines_dict:
        if state.get_current_project_id() == project_id:
            serialized = state.get_serialized_lines()
            return "\n".join(l.get("text", "") for l in serialized)
        return ""
    sorted_keys = sorted(lines_dict.keys())
    min_k = sorted_keys[0] if sorted_keys else 1
    max_k = sorted_keys[-1] if sorted_keys else 0
    return "\n".join(
        lines_dict[k].get("text", "") if k in lines_dict else ""
        for k in range(min_k, max_k + 1)
    )

@router.get("/api/projects/{project_id}/export-markdown")
async def export_project_markdown(project_id: str):
    proj = db.get_project(project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found")

    content = _reconstruct_project_markdown(project_id)
    updated_proj = db.increment_project_download_count(project_id, "markdown") or proj
    md_count = int(updated_proj.get("markdown_download_count") or 1)
    try:
        await state.ws_manager.broadcast({
            "type": "project_updated",
            "project": updated_proj,
            "projects": db.get_projects()
        })
    except Exception:
        pass

    safe_name = re.sub(r'[^a-zA-Z0-9_\-\.]', '_', proj.get("name") or "document").strip('_')
    if safe_name.lower().endswith(".md"):
        safe_name = safe_name[:-3]
    return PlainTextResponse(
        content,
        media_type="text/markdown; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{safe_name}.md"',
            "X-Markdown-Download-Count": str(md_count),
            "Access-Control-Expose-Headers": "Content-Disposition, X-Markdown-Download-Count, X-Project-Download-Count"
        }
    )

@router.get("/api/projects/bundle/{bundle_id}/export-markdown")
async def export_bundle_markdown(bundle_id: str):
    bundle_parts = db.get_bundle_projects(bundle_id)
    if not bundle_parts:
        raise HTTPException(status_code=404, detail="Project bundle not found")

    sections = []
    total_md_count = 0
    for p in bundle_parts:
        pid = p["id"]
        part_md = await asyncio.to_thread(_reconstruct_project_markdown, pid)
        sections.append(part_md)
        upd = db.increment_project_download_count(pid, "markdown") or p
        total_md_count = max(total_md_count, int(upd.get("markdown_download_count") or 1))

    try:
        await state.ws_manager.broadcast({
            "type": "projects_updated",
            "projects": db.get_projects()
        })
    except Exception:
        pass

    b_name = bundle_parts[0].get("bundle_name") or bundle_parts[0].get("name") or bundle_id
    safe_name = re.sub(r'[^a-zA-Z0-9_\-\.]', '_', b_name).strip('_')
    return PlainTextResponse(
        "\n\n".join(sections),
        media_type="text/markdown; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{safe_name}_bundle.md"',
            "X-Markdown-Download-Count": str(total_md_count),
            "Access-Control-Expose-Headers": "Content-Disposition, X-Markdown-Download-Count, X-Project-Download-Count"
        }
    )

@router.get("/api/document/export-markdown")
async def export_active_document_markdown():
    pid = state.get_current_project_id()
    if not pid:
        active = db.get_active_project()
        pid = active["id"] if active else None
    if not pid:
        serialized = state.get_serialized_lines()
        content = "\n".join(l.get("text", "") for l in serialized)
        return PlainTextResponse(
            content,
            media_type="text/markdown; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="document.md"'}
        )
    return await export_project_markdown(pid)

def _build_project_or_bundle_zip(primary_proj: Dict[str, Any], bundle_parts: List[Dict[str, Any]]) -> Tuple[bytes, str, int]:
    primary_id = primary_proj["id"]
    is_bundle = len(bundle_parts) > 1 or bool(primary_proj.get("bundle_id"))
    parts_to_package = bundle_parts if bundle_parts else [primary_proj]

    parts_manifest: List[Dict[str, Any]] = []
    added_files = set()
    zip_buffer = io.BytesIO()

    primary_frames = db.get_frames(primary_id, include_boxes=True)
    primary_lines_dict = db.get_document_lines(primary_id)
    primary_telemetry = db.get_project_telemetry(primary_id)
    primary_md = _reconstruct_project_markdown(primary_id)

    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        for idx, p_proj in enumerate(parts_to_package, start=1):
            p_id = p_proj["id"]
            p_frames = db.get_frames(p_id, include_boxes=True)
            p_lines_dict = db.get_document_lines(p_id)
            p_tel = db.get_project_telemetry(p_id)
            p_md = _reconstruct_project_markdown(p_id)
            p_num = int(p_proj.get("part_number") or idx)
            raw_p_fn = p_proj.get("part_file_name") or p_proj.get("name") or f"part{p_num}.md"
            safe_p_fn = re.sub(r'[^a-zA-Z0-9_\-\.]', '_', raw_p_fn).strip('_')
            if not safe_p_fn.lower().endswith(".md"):
                safe_p_fn = f"{safe_p_fn}.md"

            part_arc_path = f"parts/{safe_p_fn}"
            zf.writestr(part_arc_path, p_md)
            if is_bundle and safe_p_fn not in added_files:
                added_files.add(safe_p_fn)
                zf.writestr(safe_p_fn, p_md)

            parts_manifest.append({
                "part_number": p_num,
                "part_file_name": safe_p_fn,
                "markdown_path": part_arc_path,
                "markdown_content": p_md,
                "project": p_proj,
                "frames": p_frames,
                "document_lines": list(p_lines_dict.values()),
                "telemetry": p_tel
            })

            for f in p_frames:
                fid = f.get("frame_id")
                fn = f.get("filename") or f"{fid}.png"
                fpath = _find_frame_file(fid, fn)
                if fpath and fpath.exists() and fpath.name not in added_files:
                    added_files.add(fpath.name)
                    zf.write(fpath, arcname=f"frames/{fpath.name}")

            for calib_name in [f"calib_end_{p_id}.png", f"calib_home_{p_id}.png"]:
                calib_path = _find_frame_file(calib_name, calib_name)
                if calib_path and calib_path.exists() and calib_path.name not in added_files:
                    added_files.add(calib_path.name)
                    zf.write(calib_path, arcname=f"frames/{calib_path.name}")

        bundle_name = primary_proj.get("bundle_name") or primary_proj.get("name") or "project"
        manifest = {
            "version": 2,
            "is_bundle": is_bundle,
            "bundle_id": primary_proj.get("bundle_id") or "",
            "bundle_name": bundle_name,
            "total_parts": max(len(parts_manifest), int(primary_proj.get("total_parts") or 0)),
            "total_parts_count": len(parts_manifest),
            "exported_at": datetime.now().isoformat(),
            "project": primary_proj,
            "frames": primary_frames,
            "document_lines": list(primary_lines_dict.values()),
            "telemetry": primary_telemetry,
            "parts": parts_manifest
        }

        safe_name = re.sub(r'[^a-zA-Z0-9_\-\.]', '_', (bundle_name if len(parts_manifest) > 1 else (primary_proj.get("name") or "project"))).strip('_')
        if safe_name.lower().endswith(".md"):
            safe_name = safe_name[:-3]

        zf.writestr("project_data.json", json.dumps(manifest, indent=2))
        root_md_name = f"{safe_name}.md"
        if root_md_name not in added_files:
            zf.writestr(root_md_name, primary_md)

    zip_filename = f"{safe_name}_{primary_id}.zip"
    dl_count = int(primary_proj.get("project_download_count") or 1)
    return zip_buffer.getvalue(), zip_filename, dl_count

@router.get("/api/projects/bundle/{bundle_id}/export")
async def export_bundle_zip(bundle_id: str):
    bundle_parts = db.get_bundle_projects(bundle_id)
    if not bundle_parts:
        raise HTTPException(status_code=404, detail="Project bundle not found")

    updated_parts = []
    max_dl_count = 1
    for p in bundle_parts:
        upd = db.increment_project_download_count(p["id"], "project") or p
        updated_parts.append(upd)
        max_dl_count = max(max_dl_count, int(upd.get("project_download_count") or 1))

    try:
        await state.ws_manager.broadcast({
            "type": "projects_updated",
            "projects": db.get_projects()
        })
    except Exception:
        pass

    primary_proj = next((p for p in updated_parts if p.get("is_active")), updated_parts[0])
    zip_bytes, zip_filename, _ = await asyncio.to_thread(_build_project_or_bundle_zip, primary_proj, updated_parts)
    return Response(
        content=zip_bytes,
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="{zip_filename}"',
            "X-Project-Download-Count": str(max_dl_count),
            "Access-Control-Expose-Headers": "Content-Disposition, X-Markdown-Download-Count, X-Project-Download-Count"
        }
    )

@router.get("/api/projects/{project_id}/export")
async def export_project_zip(project_id: str, include_bundle: bool = True):
    proj = db.get_project(project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found")

    b_id = proj.get("bundle_id")
    bundle_parts = db.get_bundle_projects(b_id) if (include_bundle and b_id) else []

    if bundle_parts and len(bundle_parts) > 1:
        updated_parts = []
        updated_proj = proj
        for p in bundle_parts:
            upd = db.increment_project_download_count(p["id"], "project") or p
            updated_parts.append(upd)
            if p["id"] == project_id:
                updated_proj = upd
        proj_dl_count = int(updated_proj.get("project_download_count") or 1)
    else:
        updated_proj = db.increment_project_download_count(project_id, "project") or proj
        updated_parts = [updated_proj]
        proj_dl_count = int(updated_proj.get("project_download_count") or 1)

    try:
        await state.ws_manager.broadcast({
            "type": "project_updated",
            "project": updated_proj,
            "projects": db.get_projects()
        })
    except Exception:
        pass

    zip_bytes, zip_filename, _ = await asyncio.to_thread(_build_project_or_bundle_zip, updated_proj, updated_parts)
    return Response(
        content=zip_bytes,
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="{zip_filename}"',
            "X-Project-Download-Count": str(proj_dl_count),
            "Access-Control-Expose-Headers": "Content-Disposition, X-Markdown-Download-Count, X-Project-Download-Count"
        }
    )

def _markdown_text_to_document_lines(md_text: str) -> List[Dict[str, Any]]:
    if not md_text:
        return []
    now = datetime.now().isoformat()
    return [
        {
            "line_number": idx,
            "text": line_str,
            "confidence": 1.0,
            "frame_id": "",
            "verified": True,
            "is_verified": 1,
            "updated_at": now
        }
        for idx, line_str in enumerate(md_text.splitlines(), start=1)
    ]

@router.post("/api/projects/import")
async def import_project_zip(file: UploadFile = File(...)):
    if not (file.filename or "").lower().endswith(".zip"):
        raise HTTPException(status_code=400, detail="Uploaded file must be a .zip project archive")

    imported_projects: List[Dict[str, Any]] = []
    total_frames_imported = 0
    total_lines_imported = 0

    try:
        contents = await file.read()
        zip_buf = io.BytesIO(contents)
        with zipfile.ZipFile(zip_buf, "r") as zf:
            namelist = zf.namelist()
            config.FRAMES_DIR.mkdir(parents=True, exist_ok=True)
            for name in namelist:
                if name.startswith("frames/") and not name.endswith("/"):
                    fname = Path(name).name
                    if fname.lower().endswith((".png", ".jpg", ".jpeg")):
                        img_bytes = zf.read(name)
                        dest_path = config.FRAMES_DIR / fname
                        dest_path.write_bytes(img_bytes)
                        if getattr(db, "STORAGE_FRAMES_DIR", None) and db.STORAGE_FRAMES_DIR.exists():
                            (db.STORAGE_FRAMES_DIR / fname).write_bytes(img_bytes)

            if "project_data.json" in namelist:
                raw_data = zf.read("project_data.json").decode("utf-8")
                data = json.loads(raw_data)
                parts_list = data.get("parts") if isinstance(data.get("parts"), list) else []

                if len(parts_list) > 0:
                    orig_bundle_id = data.get("bundle_id") or ""
                    orig_bundle_name = data.get("bundle_name") or ""
                    existing_projs_by_id = {p["id"] for p in db.get_projects()}
                    any_id_collides = any(
                        (pt.get("project") or {}).get("id") in existing_projs_by_id
                        for pt in parts_list
                    )
                    override_b_id = None
                    if orig_bundle_id and any_id_collides:
                        override_b_id = f"{orig_bundle_id}_imp_{int(datetime.now().timestamp())}"
                    elif orig_bundle_id:
                        override_b_id = orig_bundle_id

                    sorted_parts = sorted(
                        parts_list,
                        key=lambda pt: int(pt.get("part_number") or (pt.get("project") or {}).get("part_number") or 999)
                    )
                    tot_parts_count = max(len(sorted_parts), int(data.get("total_parts") or 0))

                    for idx, pt in enumerate(sorted_parts, start=1):
                        p_meta = dict(pt.get("project") or {})
                        p_num = int(pt.get("part_number") or p_meta.get("part_number") or idx)
                        p_fn = pt.get("part_file_name") or p_meta.get("part_file_name") or p_meta.get("name") or f"part{p_num}.md"
                        p_meta["part_number"] = p_num
                        p_meta["total_parts"] = tot_parts_count
                        p_meta["part_file_name"] = p_fn
                        if orig_bundle_name and not p_meta.get("bundle_name"):
                            p_meta["bundle_name"] = orig_bundle_name

                        p_frames = pt.get("frames") or []
                        p_lines = pt.get("document_lines") or []
                        if not p_lines:
                            md_txt = pt.get("markdown_content") or ""
                            if not md_txt and pt.get("markdown_path") and pt["markdown_path"] in namelist:
                                md_txt = zf.read(pt["markdown_path"]).decode("utf-8", errors="replace")
                            if md_txt:
                                p_lines = _markdown_text_to_document_lines(md_txt)

                        p_tel = pt.get("telemetry") or {}
                        imp_p = db.import_project_data(
                            p_meta,
                            p_frames,
                            p_lines,
                            p_tel,
                            activate=(idx == 1),
                            override_bundle_id=override_b_id,
                            override_bundle_name=orig_bundle_name or None
                        )
                        imported_projects.append(imp_p)
                        total_frames_imported += len(p_frames)
                        total_lines_imported += len(p_lines)
                else:
                    proj_meta = data.get("project", {})
                    frames_meta = data.get("frames", [])
                    lines_meta = data.get("document_lines", [])
                    if not lines_meta:
                        md_files = [n for n in namelist if n.lower().endswith(".md") and not n.endswith("/")]
                        if md_files:
                            md_txt = zf.read(md_files[0]).decode("utf-8", errors="replace")
                            lines_meta = _markdown_text_to_document_lines(md_txt)
                    tel_meta = data.get("telemetry", {})
                    imp_p = db.import_project_data(proj_meta, frames_meta, lines_meta, tel_meta, activate=True)
                    imported_projects.append(imp_p)
                    total_frames_imported += len(frames_meta)
                    total_lines_imported += len(lines_meta)
            else:
                # Fallback: ZIP archive containing one or more .md part files directly
                md_entries = [n for n in namelist if n.lower().endswith((".md", ".markdown")) and not n.endswith("/") and not Path(n).name.startswith(".")]
                if not md_entries:
                    raise HTTPException(status_code=400, detail="Archive missing project_data.json metadata and contains no .md files")

                parsed_entries = []
                for entry_name in md_entries:
                    fname = Path(entry_name).name
                    b_meta = db._infer_bundle_metadata(name=fname, part_file_name=fname)
                    parsed_entries.append((int(b_meta.get("part_number") or 999), fname, entry_name, b_meta))
                parsed_entries.sort(key=lambda x: (x[0], x[1]))

                shared_b_id = parsed_entries[0][3].get("bundle_id") or f"bundle_{re.sub(r'[^a-z0-9]+', '_', Path(file.filename or 'bundle').stem.lower()).strip('_')}"
                shared_b_name = parsed_entries[0][3].get("bundle_name") or Path(file.filename or "Bundle").stem
                tot_parts = len(parsed_entries)

                for idx, (p_num, fname, entry_name, b_meta) in enumerate(parsed_entries, start=1):
                    md_txt = zf.read(entry_name).decode("utf-8", errors="replace")
                    lines_meta = _markdown_text_to_document_lines(md_txt)
                    eff_part = p_num if p_num < 999 else idx
                    proj_meta = {
                        "name": fname,
                        "description": f"File: {fname} (Multi-Part Bundle Part {eff_part} of {tot_parts})",
                        "target_total_lines": len(lines_meta),
                        "bundle_id": shared_b_id,
                        "bundle_name": shared_b_name,
                        "part_number": eff_part,
                        "total_parts": tot_parts,
                        "part_file_name": fname,
                    }
                    imp_p = db.import_project_data(
                        proj_meta,
                        [],
                        lines_meta,
                        {},
                        activate=(idx == 1),
                        override_bundle_id=shared_b_id,
                        override_bundle_name=shared_b_name
                    )
                    imported_projects.append(imp_p)
                    total_lines_imported += len(lines_meta)

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to unpack project archive: {str(e)}")

    if not imported_projects:
        raise HTTPException(status_code=400, detail="No valid projects found in archive")

    active_imported = imported_projects[0]
    for imp_p in imported_projects:
        if imp_p.get("id"):
            state.clear_deleted_project_id(imp_p["id"])
        imp_ref = imp_p.get("bundle_name") or imp_p.get("bundle_id") or imp_p.get("part_file_name") or imp_p.get("name") or ""
        if imp_ref:
            state.clear_deleted_bundle_suppression(imp_ref, part_number=int(imp_p.get("part_number") or 0) or None)
    new_pid = active_imported["id"]
    db.activate_project(new_pid)
    state.load_persisted_state()

    try:
        from routers.frames_document import clear_ocr_inspect_cache
        clear_ocr_inspect_cache()
    except Exception:
        pass

    all_projs = db.get_projects()
    try:
        await state.ws_manager.broadcast({"type": "project_switched", "project": active_imported, "projects": all_projs})
        await state.ws_manager.broadcast({"type": "projects_updated", "projects": all_projs})
        await state.ws_manager.broadcast({"type": "frames_purged", "frames": db.get_frames(new_pid)})
        from routers.frames_document import _doc_payload
        await state.ws_manager.broadcast({"type": "document_updated", "data": _doc_payload()})
    except Exception as be:
        print(f"[import_project_zip] Broadcast warning: {be}")

    return {
        "status": "success",
        "is_bundle": len(imported_projects) > 1 or bool(active_imported.get("bundle_id")),
        "bundle_id": active_imported.get("bundle_id") or "",
        "bundle_name": active_imported.get("bundle_name") or active_imported.get("name") or "",
        "parts_imported": len(imported_projects),
        "parts_count": len(imported_projects),
        "message": (
            f"Successfully imported bundle '{active_imported.get('bundle_name') or active_imported.get('name')}' ({len(imported_projects)} parts)"
            if len(imported_projects) > 1
            else f"Successfully imported project '{active_imported.get('name')}'"
        ),
        "project": active_imported,
        "projects": imported_projects,
        "all_projects": all_projs,
        "frames_imported": total_frames_imported,
        "lines_imported": total_lines_imported
    }


@router.get("/api/projects/{project_id}/codescan-index")
async def get_project_codescan_index(project_id: str):
    proj = db.get_project(project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found")
    return {
        "status": "ok",
        "project_id": project_id,
        "part_number": int(proj.get("part_number") or 0),
        "codescan_index": proj.get("codescan_index") or [],
        "codescan_index_summary": proj.get("codescan_index_summary") or {
            "total": 0,
            "matched": 0,
            "mismatch": 0,
            "pending": 0,
            "has_index": False,
        },
    }


@router.post("/api/projects/{project_id}/codescan-index/verify")
async def verify_project_codescan_index(project_id: str):
    """
    Runs VFS/Monaco attribute verification against the project's stored document lines
    and CODESCAN_INDEX / CODESCAN_FILE_START markers, persists updated verification
    statuses ('pending' | 'matched' | 'mismatch'), and broadcasts to the UI.
    """
    proj = db.get_project(project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found")

    from dag_nodes.markdown_tag_parser_node import verify_codescan_file_markers_and_metrics

    lines_map = db.get_document_lines(project_id)
    max_ln = max(lines_map.keys()) if lines_map else 0
    md_lines = [str((lines_map.get(i) or {}).get("text") or "") for i in range(1, max_ln + 1)]
    is_done = str(proj.get("status") or "").lower() == "completed"

    cs_res = verify_codescan_file_markers_and_metrics(
        md_lines,
        project_id=project_id,
        self_heal=False,
        recover_wrapped_from_png=False,
        preemptive_codescan_index=proj.get("codescan_index") or [],
        is_part_complete=is_done,
    )
    reconciled = list(cs_res.get("codescan_index") or [])
    summary = dict(cs_res.get("codescan_index_summary") or {})
    if reconciled:
        db.update_project_codescan_index(project_id, reconciled, merge=False)
        part_no = int(proj.get("part_number") or 0)
        for pp in (state.multipart_bundle_state.get("predetermined_parts") or []):
            if part_no > 0 and int(pp.get("part_number") or 0) == part_no:
                pp["codescan_index"] = reconciled
                pp["codescan_index_summary"] = summary
                break
        if project_id == state.get_current_project_id():
            state.latest_telemetry["codescan_index"] = reconciled
            state.latest_telemetry["codescan_index_summary"] = summary
        try:
            await state.ws_manager.broadcast({
                "type": "codescan_index_updated",
                "project_id": project_id,
                "part_number": part_no,
                "codescan_index": reconciled,
                "codescan_index_summary": summary,
                "multipart_state": state.multipart_bundle_state,
            })
        except Exception:
            pass

    return {
        "status": "ok",
        "project_id": project_id,
        "codescan_index": reconciled,
        "codescan_index_summary": summary,
    }


@router.post("/api/projects/{project_id}/files/skip")
async def toggle_project_file_skip_endpoint(project_id: str, request: Request):
    """
    Flags or unflags a specific file in a part project's `_map.md` `codescan_index` to be skipped
    during capture & reproduction. Persists to SQLite, multipart state, live telemetry, and
    `bundle_maps/*_map.json`, then broadcasts an immediate update so a running G3 loop reacts live.
    """
    payload = await request.json()
    file_path = str(payload.get("normalized_path") or payload.get("file_path") or payload.get("path") or "").strip()
    file_number = int(payload.get("file_number") or 0)
    skipped = bool(payload.get("skipped", True))
    reason = str(payload.get("reason") or "").strip()
    bundle_id = str(payload.get("bundle_id") or "").strip() or None
    part_number = int(payload.get("part_number") or 0)

    if not file_path and file_number <= 0:
        raise HTTPException(status_code=400, detail="file_path or file_number is required")

    from services.part_skip_service import set_file_skip_flag
    res = set_file_skip_flag(
        file_path=file_path,
        file_number=file_number,
        skipped=skipped,
        reason=reason,
        project_id=project_id,
        bundle_id=bundle_id,
        part_number=part_number,
    )
    if not res.get("updated"):
        raise HTTPException(status_code=404, detail=f"File '{file_path or file_number}' not found in project codescan index")

    try:
        await state.ws_manager.broadcast({
            "type": "codescan_index_updated",
            "source": "web_ui",
            "project_id": res.get("project_id") or project_id,
            "bundle_id": res.get("bundle_id"),
            "part_number": res.get("part_number") or 0,
            "skipped": bool(skipped),
            "file": res.get("file"),
            "skip_plan": res.get("skip_plan"),
            "codescan_index": res.get("codescan_index") or [],
            "codescan_index_summary": res.get("codescan_index_summary") or {},
            "skipped_files": res.get("skipped_files") or [],
            "multipart_state": state.multipart_bundle_state,
        }, all_sessions=True)
    except Exception:
        pass

    return {"status": "ok", **res}


@router.post("/api/bundles/{bundle_id}/parts/{part_number}/files/skip")
async def toggle_bundle_part_file_skip_endpoint(bundle_id: str, part_number: int, request: Request):
    """
    Flags or unflags a file to be skipped on a queued (or active) bundle part even before
    that part's SQLite project row has been activated.
    """
    payload = await request.json()
    file_path = str(payload.get("normalized_path") or payload.get("file_path") or payload.get("path") or "").strip()
    file_number = int(payload.get("file_number") or 0)
    skipped = bool(payload.get("skipped", True))
    reason = str(payload.get("reason") or "").strip()

    if not file_path and file_number <= 0:
        raise HTTPException(status_code=400, detail="file_path or file_number is required")

    from services.part_skip_service import set_file_skip_flag
    res = set_file_skip_flag(
        file_path=file_path,
        file_number=file_number,
        skipped=skipped,
        reason=reason,
        project_id=payload.get("project_id"),
        bundle_id=bundle_id,
        part_number=part_number,
    )
    if not res.get("updated"):
        raise HTTPException(status_code=404, detail=f"File '{file_path or file_number}' not found in Part {part_number}")

    try:
        await state.ws_manager.broadcast({
            "type": "codescan_index_updated",
            "source": "web_ui",
            "project_id": res.get("project_id"),
            "bundle_id": bundle_id,
            "part_number": part_number,
            "skipped": bool(skipped),
            "file": res.get("file"),
            "skip_plan": res.get("skip_plan"),
            "codescan_index": res.get("codescan_index") or [],
            "codescan_index_summary": res.get("codescan_index_summary") or {},
            "skipped_files": res.get("skipped_files") or [],
            "multipart_state": state.multipart_bundle_state,
        }, all_sessions=True)
    except Exception:
        pass

    return {"status": "ok", **res}


@router.get("/api/projects/{project_id}/map-accuracy")
async def get_project_map_accuracy(project_id: str):
    """Returns dynamic session DB comparison of `_map.md` JSON attributes vs OCR & Sandbox reproduction."""
    proj = db.get_project(project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found")
    from services.map_driven_workflow_service import evaluate_map_json_accuracy_vs_ocr
    from services.session_manager import run_in_session_thread
    report = await run_in_session_thread(evaluate_map_json_accuracy_vs_ocr, project_id, project=proj)
    return report


@router.get("/api/projects/{project_id}/file-swarm/status")
async def get_project_file_swarm_status(project_id: str):
    """Returns live file-level background verification swarm status & per-file comparison stats."""
    proj = db.get_project(project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found")
    from services.file_verification_swarm import file_verification_swarm
    from services.session_manager import run_in_session_thread
    st = await run_in_session_thread(file_verification_swarm.get_project_swarm_status, project_id)
    return {"status": "success", **st}


@router.post("/api/projects/{project_id}/file-swarm/run")
async def run_project_file_swarm(project_id: str, request: Request):
    """Runs the file-level background verification swarm (OCR -> Sandbox -> `_map.md` compare) for a project."""
    proj = db.get_project(project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found")
    body: Dict[str, Any] = {}
    try:
        body = await request.json()
    except Exception:
        body = {}
    file_numbers = body.get("file_numbers")
    run_rapidocr = bool(body.get("run_rapidocr_on_missing", True))
    from services.file_verification_swarm import file_verification_swarm
    res = await file_verification_swarm.verify_project_files(
        project_id,
        file_numbers=file_numbers if isinstance(file_numbers, list) else None,
        run_rapidocr_on_missing=run_rapidocr,
        broadcast=True,
    )
    return res


@router.get("/api/projects/{project_id}/value-triage")
async def get_project_value_triage(project_id: str):
    """Returns `_map.md` file-type swarm profile assignments & low-value / non-reproducible file alerts."""
    proj = db.get_project(project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found")
    from services.file_value_triage_service import evaluate_files_value_triage
    from services.map_driven_workflow_service import ensure_project_map_files_seeded
    from services.session_manager import run_in_session_thread

    def _compute() -> Dict[str, Any]:
        bid, pno, mfs = ensure_project_map_files_seeded(project_id, project=proj)
        # Merge skipped flags from SQLite codescan_index so `already_skipped` is always exact
        skipped_by_num = {
            int(e.get("file_number") or 0)
            for e in (proj.get("codescan_index") or [])
            if isinstance(e, dict) and (e.get("skipped") or str(e.get("verification_status") or "").lower() == "skipped")
        }
        enriched = []
        for mf in mfs:
            item = dict(mf)
            if int(item.get("file_number") or 0) in skipped_by_num:
                item["skipped"] = True
            enriched.append(item)
        return evaluate_files_value_triage(enriched, bundle_id=bid, project_id=project_id, part_index=pno)

    report = await run_in_session_thread(_compute)
    return {"status": "success", **report}


@router.get("/api/bundles/{bundle_id}/value-triage")
async def get_bundle_value_triage(bundle_id: str):
    """Returns bundle-wide `_map.md` file-value triage alerts across all parts of a bundle."""
    from services.file_value_triage_service import evaluate_files_value_triage
    from services.session_db_manager import session_db_manager
    from services.session_manager import get_current_session_id, run_in_session_thread

    sid = get_current_session_id()
    def _compute() -> Dict[str, Any]:
        mfs = session_db_manager.get_map_files_for_part(bundle_id=bundle_id, session_id=sid)
        return evaluate_files_value_triage(mfs, bundle_id=bundle_id)

    report = await run_in_session_thread(_compute)
    return {"status": "success", **report}


@router.post("/api/projects/{project_id}/value-triage/apply-skips")
async def apply_project_value_triage_skips(project_id: str, request: Request):
    """Applies user-approved skip flags for flagged low-value / non-reproducible files."""
    proj = db.get_project(project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found")
    body: Dict[str, Any] = {}
    try:
        body = await request.json()
    except Exception:
        body = {}
    from services.file_value_triage_service import apply_recommended_value_triage_skips
    from services.session_manager import run_in_session_thread

    res = await run_in_session_thread(
        apply_recommended_value_triage_skips,
        project_id=project_id,
        bundle_id=proj.get("bundle_id"),
        part_number=int(proj.get("part_number") or 1),
        file_numbers=body.get("file_numbers") if isinstance(body.get("file_numbers"), list) else None,
        include_review=bool(body.get("include_review", False)),
    )
    fresh_proj = db.get_project(project_id) or proj
    try:
        await state.ws_manager.broadcast({
            "type": "codescan_index_updated",
            "source": "value_triage",
            "project_id": project_id,
            "bundle_id": fresh_proj.get("bundle_id"),
            "part_number": int(fresh_proj.get("part_number") or 1),
            "codescan_index": fresh_proj.get("codescan_index") or [],
            "multipart_state": state.multipart_bundle_state,
        }, all_sessions=True)
    except Exception:
        pass
    return res


@router.delete("/api/projects")
async def delete_all_projects_for_current_session():
    """Convenience alias: deletes all projects & backend DB data belonging to the current session."""
    from services.session_manager import get_current_session_id
    from routers.sessions import delete_all_session_projects_endpoint
    return await delete_all_session_projects_endpoint(get_current_session_id())


@router.get("/api/projects/progress-hierarchy")
async def get_projects_progress_hierarchy(
    scope: str = "all",
    bundle_id: Optional[str] = None,
    project_id: Optional[str] = None,
):
    """
    Returns the 3-level reproduction progress hierarchy across phases
    (`image_capture`, `ocr_inspect`, `sandbox_ide`):
      Overall Project Reproduction -> Project Parts Reproduction -> Files of Part Reproduction.
    """
    from services.progress_hierarchy_service import compute_project_hierarchy_progress
    from services.session_manager import run_in_session_thread
    data = await run_in_session_thread(
        compute_project_hierarchy_progress,
        project_id=project_id,
        bundle_id=bundle_id,
        scope=scope,
    )
    return {"status": "success", **data}


@router.get("/api/projects/{project_id}/progress-hierarchy")
async def get_single_project_progress_hierarchy(project_id: str):
    """Returns the 3-level phase progress hierarchy scoped to a single project / its bundle."""
    if not db.get_project(project_id):
        raise HTTPException(status_code=404, detail="Project not found")
    from services.progress_hierarchy_service import compute_project_hierarchy_progress
    from services.session_manager import run_in_session_thread
    data = await run_in_session_thread(
        compute_project_hierarchy_progress,
        project_id=project_id,
    )
    return {"status": "success", **data}


@router.get("/api/projects/{project_id}/map-hierarchy-audit")
async def get_project_map_hierarchy_audit(project_id: str, strict: bool = False):
    """
    Runs the full 4-level `_map.md` nested hierarchy sanity check
    (`Project -> Part -> Directory -> File` + per-file-type OCR tuning diagnostics).
    When `strict=true` and ANY `_map.md` attribute mismatches OCR/Sandbox/VFS results,
    raises `MapAttributeMismatchError` and returns HTTP 422 with the full structured diff!
    """
    proj = db.get_project(project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found")
    from services.file_type_ocr_tuner import MapAttributeMismatchError
    from services.map_driven_workflow_service import evaluate_map_json_accuracy_vs_ocr
    from services.session_manager import run_in_session_thread

    try:
        res = await run_in_session_thread(
            evaluate_map_json_accuracy_vs_ocr,
            project_id,
            project=proj,
            raise_on_mismatch=bool(strict),
        )
        return {"status": "success", **res}
    except MapAttributeMismatchError as exc:
        raise HTTPException(status_code=422, detail=exc.to_dict())



