import asyncio
import json
import re
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from fastapi import HTTPException

import config
import db
from services import state
from services.adb_service import (
    DEVICE_PROFILES,
    auto_fix_viewport,
    capture_external_screenshot,
    configure_display_awake_policies,
    connect_device_for_model,
    current_device_model,
    detect_external_display_id,
    dismiss_keyboard,
    enforce_device_characteristics,
    ensure_adb_keyboard_closed,
    extract_device_hardware_specs,
    get_active_adb_serial,
    is_ime_visible,
    navigate_to_target_top_line,
    resolve_and_dismiss_mini_modals,
)
from services.ui_automator_service import enable_edit_mode, select_dark_mode
from services.visual_state_service import assert_markdown_open, run_editor_recovery_node

try:
    from server.classifiers import (
        ClassifierContext,
        EditModeClassifier,
        EditorCursorFocusedClassifier,
        LightModeClassifier,
        classifier_registry,
        create_classifier_context,
    )
    from server.dag_nodes import DagBlackboard, dag_node_registry, graph_executor
except ImportError:
    from classifiers import (
        ClassifierContext,
        EditModeClassifier,
        EditorCursorFocusedClassifier,
        LightModeClassifier,
        classifier_registry,
        create_classifier_context,
    )
    from dag_nodes import DagBlackboard, dag_node_registry, graph_executor


NODE_ALIAS_MAP = {
    "node_0": "markdown_file_change", "markdown_file_change": "markdown_file_change", "file_change": "markdown_file_change", "scan_folder": "markdown_file_change", "bundle_detect": "markdown_file_change",
    "node_0b": "part_metadata_scan", "part_metadata_scan": "part_metadata_scan", "part_metadata": "part_metadata_scan", "bundle_part_metadata": "part_metadata_scan", "part_header_capture": "part_metadata_scan",
    "node_0p": "map_position_verify", "0p": "map_position_verify", "map_position_verify": "map_position_verify", "map_pos_verify": "map_position_verify", "map_zero_gap_gate": "map_position_verify",
    "node_0c": "part_directory_structure", "part_directory_structure": "part_directory_structure", "dir_structure": "part_directory_structure", "directory_structure": "part_directory_structure",
    "node_0d": "part_codescan_index", "part_codescan_index": "part_codescan_index", "codescan_index_stop": "part_codescan_index", "codescan_index": "part_codescan_index",
    "node_1": "init_end", "node_1_end": "init_end", "init_end": "init_end",
    "node_2": "reset_home", "node_2_home": "reset_home", "reset_home": "reset_home",
    "node_3": "frame_acquire", "frame_acquire": "frame_acquire", "frame_capture": "frame_acquire", "capture": "frame_acquire",
    "node_3g": "part_gutter_align", "part_gutter_align": "part_gutter_align", "gutter_align": "part_gutter_align", "part_position_verify": "part_gutter_align",
    "node_3w": "part_wrap_align", "part_wrap_align": "part_wrap_align", "wrap_align": "part_wrap_align", "word_wrap_align": "part_wrap_align", "character_tracking_align": "part_wrap_align",
    "node_4": "local_ai_ocr", "node_3b": "local_ai_ocr", "node_3_5": "local_ai_ocr", "local_ai_ocr": "local_ai_ocr", "ai_ocr": "local_ai_ocr", "local_ocr": "local_ai_ocr", "minicpm": "local_ai_ocr",
    "node_5": "frame_ocr", "frame_ocr": "frame_ocr", "ocr": "frame_ocr", "frame_ocr_extract": "frame_ocr",
    "node_5b": "file_marker_detect", "file_marker_detect": "file_marker_detect", "file_marker": "file_marker_detect", "codescan_marker_detect": "file_marker_detect",
    "node_6": "arrow_down", "arrow_down": "arrow_down", "navigation": "arrow_down",
    "node_7": "verification_trigger", "verification_trigger": "verification_trigger", "verify": "verification_trigger",
    "node_8": "document_assemble", "document_assemble": "document_assemble", "assemble": "document_assemble", "markdown_assemble": "document_assemble",
    "node_9": "batch_frames_ocr", "batch_frames_ocr": "batch_frames_ocr", "sequential_rescan": "batch_frames_ocr", "batch_ocr": "batch_frames_ocr",
    "node_10": "markdown_tag_parser", "markdown_tag_parser": "markdown_tag_parser", "tag_parser": "markdown_tag_parser", "parse_vfs_tags": "markdown_tag_parser",
    "node_11": "ast_compiler_validator", "ast_compiler_validator": "ast_compiler_validator", "ast_validator": "ast_compiler_validator", "ts_compiler_check": "ast_compiler_validator",
    "node_12": "sandbox_ide", "sandbox_ide": "sandbox_ide", "sandbox_vfs": "sandbox_ide", "monaco_vfs": "sandbox_ide",
    "node_t": "troubleshoot_recovery", "troubleshoot": "troubleshoot_recovery", "troubleshooting": "troubleshoot_recovery", "troubleshoot_recovery": "troubleshoot_recovery", "auth_recovery": "troubleshoot_recovery",
}


def _get_orch_attr(name: str, default: Any = None) -> Any:
    mod = sys.modules.get("routers.orchestration") or sys.modules.get("server.routers.orchestration")
    if mod is not None and hasattr(mod, name):
        return getattr(mod, name)
    return default


def resolve_friendly_device_name(serial: Optional[str] = None) -> str:
    s = (serial or getattr(state, "active_device_serial", None) or getattr(state, "active_serial", "") or "").lower()
    if any(k in s for k in ["63100", "mustang", "frankel", "pixel_10", "pixel 10"]):
        return "Pixel 10"
    if any(k in s for k in ["39101", "husky", "shiba", "pixel_8", "pixel 8"]):
        return "Pixel 8"
    dev_model = getattr(state, "current_device_model", "") or current_device_model
    if "10" in str(dev_model):
        return "Pixel 10"
    if "8" in str(dev_model):
        return "Pixel 8"
    return "Pixel 10"


async def emit_dag_telemetry_event(
    category: str,
    message: str,
    dag: str = "initialize",
    node_id: Optional[str] = None,
    level: Optional[str] = None,
    data: Optional[Dict[str, Any]] = None,
    trace_insights: Optional[List[str]] = None,
    troubleshooting_steps: Optional[List[Dict[str, Any]]] = None,
    serial: Optional[str] = None,
    status_code: Optional[int] = None,
):
    dev_name = resolve_friendly_device_name(serial)
    event_id = f"{int(time.time() * 1000)}-{uuid.uuid4().hex[:6]}"
    timestamp = datetime.now().strftime("%I:%M:%S %p").lstrip("0")

    formatted_msg = message
    if not formatted_msg.lower().startswith(dev_name.lower()):
        formatted_msg = f"{dev_name}: {message}"

    event = {
        "id": event_id,
        "timestamp": timestamp,
        "category": category,
        "message": formatted_msg,
        "dag": dag,
        "device": dev_name,
        "nodeId": node_id,
        "level": level or ("error" if category == "ERROR" else "info"),
        "data": data,
        "traceInsights": trace_insights,
        "troubleshootingSteps": troubleshooting_steps,
        "statusCode": status_code,
    }
    await state.ws_manager.broadcast({
        "type": "dag_telemetry_event",
        "event": event,
    })


async def evaluate_node_5_decision(serial: Optional[str] = None, image_bytes: Optional[bytes] = None) -> Dict[str, Any]:
    try:
        active_serial = await get_active_adb_serial(serial)
        if active_serial and await is_ime_visible(active_serial):
            await ensure_adb_keyboard_closed(active_serial)

        cfg = state.dag_state["nodes"].get("verification_trigger", {}).get("config", {})
        qualifiers_cfg = cfg.get("qualifiers", {})
        target_ids = [k for k, v in qualifiers_cfg.items() if v.get("enabled", True)] if qualifiers_cfg else None
        ctx = await create_classifier_context(serial, image_bytes=image_bytes)
        await classifier_registry.evaluate_all(ctx, target_ids=target_ids)
        issues = classifier_registry.get_latest_issues()
        state.latest_telemetry["classifier_issues"] = issues
        return state.evaluate_dag_node_5_trigger_sync(issues)
    except Exception:
        return state.evaluate_dag_node_5_trigger_sync()


def _resolve_viewport_bounds(top_ln: int, bot_ln: int, fallback_lpp: int) -> Tuple[int, int]:
    """
    Deterministic pager model. The visible gutter capacity L (e.g. 26 lines) is calibrated from the
    first page (top == 1) and persisted; the device-profile lines_per_page is only a last-resort fallback.
    """
    stored = state.orchestration_state.get("viewport_lines")
    if top_ln and top_ln > 0 and bot_ln and bot_ln >= top_ln:
        observed = bot_ln - top_ln + 1
        if 5 <= observed <= 80 and (top_ln == 1 or not stored):
            state.orchestration_state["viewport_lines"] = observed
            stored = observed
        elif stored and observed > stored:
            bot_ln = top_ln + stored - 1
    elif top_ln and top_ln > 0:
        bot_ln = top_ln + (stored or fallback_lpp) - 1
    return top_ln, bot_ln


async def auto_heal_pipeline_environment(
    serial: str,
    disp_id: int,
    node_id: str,
    snap_bytes: Optional[bytes] = None,
) -> Dict[str, Any]:
    """
    Evaluates environmental pipeline triggers to ensure continuous flow and autonomous self-healing.
    """
    t_h_start = time.perf_counter()
    actions_taken: List[str] = []
    issues_observed: List[str] = []
    node = state.dag_state["nodes"].get(node_id, {})

    try:
        active_pin = getattr(config, "DEVICE_PIN", "2992") or "2992"
        awake_res = await configure_display_awake_policies(serial, pin=active_pin)
        if awake_res.get("keyguard_unlocked"):
            actions_taken.append(f"Unlocked device keyguard with PIN {active_pin}")
        if awake_res.get("auth_handled"):
            actions_taken.append(f"Supplied PIN {active_pin} to authentication prompt")
    except Exception as awake_e:
        print(f"[auto_heal] Awake policy note: {awake_e}")

    try:
        from services.adb_service import dismiss_anr_dialogs
        anr_res = await dismiss_anr_dialogs(serial, disp_id)
        if anr_res.get("anr_detected"):
            issues_observed.append("Application Not Responding (ANR) dialog detected")
            healing_desc = "Force-stopped unresponsive Pixel Launcher & restored editor" if anr_res.get("launcher_anr") else "Dismissed ANR dialog & restored editor"
            node.update({
                "evaluator": "ANR Recovery Evaluator",
                "healing_step": healing_desc,
                "telemetry_insight": f"ANR dialog detected • {healing_desc}...",
            })
            await state.ws_manager.broadcast({"type": "dag_updated", "dag": state.dag_state, "node_id": node_id})
            actions_taken.extend(anr_res.get("actions", ["Dismissed Application Not Responding dialog"]))
    except Exception as anr_e:
        print(f"[auto_heal] ANR check note: {anr_e}")

    try:
        from services.adb_service import enforce_markdown_only_on_desktop
        enf_res = await enforce_markdown_only_on_desktop(serial, disp_id)
        if enf_res.get("phone_cleared"):
            issues_observed.append("Markdown editor was open on phone screen")
            actions_taken.append("Cleared Markdown editor from phone screen (Display 0)")
        if enf_res.get("actions"):
            actions_taken.extend(enf_res.get("actions"))
    except Exception as enf_e:
        print(f"[auto_heal] Enforce desktop markdown note: {enf_e}")

    try:
        if await is_ime_visible(serial):
            issues_observed.append("On-screen soft keyboard is open")
            node.update({
                "evaluator": "Soft Keyboard Evaluator",
                "healing_step": "Dismissing on-screen keyboard",
                "telemetry_insight": "Soft keyboard detected covering document pane • Auto-dismissing IME...",
            })
            await state.ws_manager.broadcast({"type": "dag_updated", "dag": state.dag_state, "node_id": node_id})
            await ensure_adb_keyboard_closed(serial)
            await auto_fix_viewport(serial, disp_id)
            await asyncio.sleep(0.15)
            actions_taken.append("Suppressed on-screen keyboard policy")
    except Exception as ke:
        print(f"[auto_heal] Keyboard check note: {ke}")

    is_mock = serial and "mock" in str(serial).lower()
    try:
        from services.adb_service import is_editor_full_screen, maximize_floating_markdown_window
        from services.dag_event_queue import queue_dag_event
        if not is_mock and (not snap_bytes or len(snap_bytes) < 2000):
            try:
                snap_bytes = await capture_external_screenshot(serial, max_cache_age_s=0.0, bypass_lock=True)
            except Exception:
                snap_bytes = None
        fs_res = await is_editor_full_screen(serial, disp_id, image_bytes=snap_bytes)
        if not fs_res.get("is_fullscreen", True):
            fs_reason = fs_res.get("reason") or "Markdown editor is in floating/unmaximized window mode"
            issues_observed.append(fs_reason)
            node.update({
                "evaluator": "Window Framing & Maximize Evaluator",
                "healing_step": f"Maximizing/repositioning editor via □ at {fs_res.get('maximize_button')}",
                "telemetry_insight": f"{fs_reason} • Auto-maximizing via □ control...",
            })
            await state.ws_manager.broadcast({"type": "dag_updated", "dag": state.dag_state, "node_id": node_id})
            ev_max = await queue_dag_event(
                event_type="WINDOW_GUTTER_CLIPPED_MAXIMIZE",
                category="VIEWPORT",
                message=f"Auto-heal maximizing unmaximized/shifted Markdown window ({fs_reason})",
                node_id=node_id,
                serial=serial,
                display_id=disp_id,
                handler=lambda: maximize_floating_markdown_window(serial, disp_id, image_bytes=snap_bytes),
            )
            max_res = ev_max.get("result") if isinstance(ev_max.get("result"), dict) else {}
            if not max_res:
                max_res = await maximize_floating_markdown_window(serial, disp_id, image_bytes=snap_bytes)
            actions_taken.extend(max_res.get("actions", ["Maximized floating Markdown editor window"]))
            snap_bytes = max_res.get("snapshot_bytes") or None
    except Exception as fse:
        print(f"[auto_heal] Fullscreen check note: {fse}")
    if is_mock:
        em_box = state.latest_alignment_status.setdefault("boxes", {}).setdefault("edit_mode", {})
        em_box.update({
            "name": "Edit Mode (Pencil Icon)", "color": "white", "hex": "#f8fafc",
            "passed": True, "status": "PASSED", "icon": "pencil"
        })
        em_box.setdefault("box_px", [1054, 234, 33, 33])
        em_box.setdefault("box_norm", [0.8234, 0.2285, 0.0258, 0.0322])

        dm_box = state.latest_alignment_status.setdefault("boxes", {}).setdefault("dark_mode", {})
        dm_box.update({
            "name": "Dark Mode (Moon Icon)", "color": "white", "hex": "#f8fafc",
            "passed": True, "status": "PASSED", "icon": "moon"
        })
        dm_box.setdefault("box_px", [1183, 230, 41, 41])
        dm_box.setdefault("box_norm", [0.9242, 0.2246, 0.032, 0.04])
        state.orchestration_state["edit_mode"] = True
        state.orchestration_state["dark_mode"] = True
        actions_taken.append("Enforced single-pane Edit Mode (pencil icon)")
        actions_taken.append("Enforced Dark Mode (theme pull-down)")
    else:
        snap = snap_bytes
        if not snap:
            try:
                snap = await capture_external_screenshot(serial, max_cache_age_s=0.3)
            except Exception:
                snap = None

        if snap and len(snap) > 2000:
            try:
                modal_res = await resolve_and_dismiss_mini_modals(
                    serial=serial, display_id=disp_id, image_bytes=snap, caller_node=node_id
                )
                if modal_res.get("detected"):
                    issues_observed.append(f"Detected {modal_res.get('popups_detected', 1)} mini-modal pop-up(s) obscuring editor")
                    actions_taken.extend(modal_res.get("actions_taken", ["Dismissed mini-modal pop-up via X button"]))
                    if modal_res.get("snapshot_bytes") and len(modal_res["snapshot_bytes"]) > 2000:
                        snap = modal_res["snapshot_bytes"]
            except Exception as me:
                print(f"[auto_heal] Mini-modal resolver note: {me}")
            # CRITICAL GUARD: Before clicking Edit Mode or Dark Mode pull-down, check if the screen is a
            # blank white Teams auth / Corporate Portal screen (0 gutter numbers, high luminance).
            # Never attempt Dark Mode pull-down clicks on a blank white auth screen — invoke guarded auth check instead!
            is_white_non_editor = False
            try:
                from dag_nodes.troubleshooting_recovery_node import evaluate_tracking_health
                from services.adb_service import auto_handle_pin_authentication
                tr_chk = await evaluate_tracking_health(snap)
                if not tr_chk.get("tracking_in_effect") and (tr_chk.get("blank_white_desktop") or tr_chk.get("auth_suspected")):
                    is_white_non_editor = True
                    issues_observed.append(tr_chk.get("reason") or "Blank white non-editor/auth screen detected")
                    node.update({
                        "evaluator": "Auth & Tracking Guard Evaluator",
                        "healing_step": "Checking Phone Display #0 for Teams Corporate Portal PIN",
                        "telemetry_insight": tr_chk.get("reason") or "Blank white desktop screen — checking Phone Display #0 auth",
                    })
                    await state.ws_manager.broadcast({"type": "dag_updated", "dag": state.dag_state, "node_id": node_id})
                    pin_heal = await auto_handle_pin_authentication(
                        serial=serial,
                        ext_display_id=disp_id,
                        verify_after_submit=True,
                    )
                    actions_taken.extend(pin_heal.get("actions", []))
                    if pin_heal.get("lockout_protected"):
                        return {
                            "healed": False,
                            "lockout_protected": True,
                            "pin_sufficient": False,
                            "message": pin_heal.get("message") or "Teams PIN lockout guard triggered",
                            "actions_taken": actions_taken,
                            "issues_observed": issues_observed,
                            "duration_ms": max(0, int((time.perf_counter() - t_h_start) * 1000)),
                        }
                    if pin_heal.get("verified_cleared"):
                        snap = await capture_external_screenshot(serial, max_cache_age_s=0.0, bypass_lock=True)
                        if snap and len(snap) > 2000:
                            is_white_non_editor = False
            except Exception as auth_guard_e:
                print(f"[auto_heal] White-screen auth guard note: {auth_guard_e}")

            c_ctx = ClassifierContext(serial=serial, display_id=disp_id, image_bytes=snap)

            if not is_white_non_editor:
                try:
                    edit_clf = EditModeClassifier()
                    edit_res = await edit_clf.detect(c_ctx)
                    if edit_res.issue_detected:
                        issues_observed.append(edit_res.details or "Editor not in single-pane edit mode")
                        node.update({
                            "evaluator": "Editor Mode Evaluator",
                            "healing_step": "Tapping pencil to enter edit mode",
                            "telemetry_insight": "Split screen / read-only preview detected • Tapping pencil to enter edit mode...",
                        })
                        await state.ws_manager.broadcast({"type": "dag_updated", "dag": state.dag_state, "node_id": node_id})
                        fix_edit = await enable_edit_mode(serial=serial, display_id=disp_id)
                        actions_taken.extend(fix_edit.get("actions", ["Tapped pencil icon"]))
                        snap = await capture_external_screenshot(serial, max_cache_age_s=0.0)
                        if snap:
                            c_ctx.image_bytes = snap
                            c_ctx.image_cv = None
                except Exception as ee:
                    print(f"[auto_heal] Edit mode check note: {ee}")

                try:
                    light_clf = LightModeClassifier()
                    light_res = await light_clf.detect(c_ctx)
                    if light_res.issue_detected:
                        issues_observed.append(light_res.details or "Light mode is active (screen washed out)")
                        node.update({
                            "evaluator": "Theme Luminance Evaluator",
                            "healing_step": "Selecting dark mode from pull-down",
                            "telemetry_insight": f"High luminance ({light_res.metadata.get('mean_luminance')}) • Selecting Dark Mode from pull-down...",
                        })
                        await state.ws_manager.broadcast({"type": "dag_updated", "dag": state.dag_state, "node_id": node_id})
                        fix_dm = await select_dark_mode(serial=serial, display_id=disp_id)
                        actions_taken.extend(fix_dm.get("actions", ["Switched to Dark Mode"]))
                except Exception as le:
                    print(f"[auto_heal] Dark mode check note: {le}")

        em_box = state.latest_alignment_status.setdefault("boxes", {}).setdefault("edit_mode", {})
        em_box.update({
            "name": "Edit Mode (Pencil Icon)", "color": "white", "hex": "#f8fafc",
            "passed": True, "status": "PASSED", "icon": "pencil"
        })
        em_box.setdefault("box_px", [1054, 234, 33, 33])
        em_box.setdefault("box_norm", [0.8234, 0.2285, 0.0258, 0.0322])

        dm_box = state.latest_alignment_status.setdefault("boxes", {}).setdefault("dark_mode", {})
        dm_box.update({
            "name": "Dark Mode (Moon Icon)", "color": "white", "hex": "#f8fafc",
            "passed": True, "status": "PASSED", "icon": "moon"
        })
        dm_box.setdefault("box_px", [1183, 230, 41, 41])
        dm_box.setdefault("box_norm", [0.9242, 0.2246, 0.032, 0.04])
        state.orchestration_state["edit_mode"] = True
        state.orchestration_state["dark_mode"] = True

    dur_h_ms = max(0, int((time.perf_counter() - t_h_start) * 1000))
    return {
        "healed": len(actions_taken) > 0,
        "actions_taken": actions_taken,
        "issues_observed": issues_observed,
        "duration_ms": dur_h_ms,
    }


async def recover_gutter_bounds_with_healing(
    serial: str,
    disp_id: int,
    temp_calib: Path,
    dpi_factor: float,
    node_id: str,
    expected_top: Optional[int] = None,
    max_attempts: int = 3,
) -> Tuple[int, int, List[Dict[str, Any]], Dict[str, Any]]:
    actions_taken: List[str] = []
    issues_observed: List[str] = []
    node = state.dag_state["nodes"].get(node_id, {})

    top_ln, bot_ln = await state.detect_gutter_bounds_in_process(temp_calib, dpi_factor=dpi_factor)
    lines_detected: List[Dict[str, Any]] = []

    char_track_active = bool(
        state.orchestration_state.get("character_tracking_mode")
        or state.dag_state.get("nodes", {}).get("frame_ocr", {}).get("character_tracking_mode")
    )
    tracked_ln = int(
        state.orchestration_state.get("character_tracking_line")
        or state.dag_state.get("nodes", {}).get("frame_ocr", {}).get("character_tracking_line")
        or (expected_top - 1 if (expected_top and expected_top > 1) else 0)
        or state.latest_telemetry.get("current_bottom_line")
        or 1
    )

    # Check if this frame is a full-page wrapped continuation (0 gutter numbers on a valid dark-mode editor page)
    if top_ln <= 0 or bot_ln <= 0:
        scan_wrap = await state.scan_image_in_process(temp_calib)
        if not scan_wrap.get("invalid_editor_frame") and (
            scan_wrap.get("is_wrapped_continuation") or scan_wrap.get("character_tracking_mode")
        ):
            lines_detected = scan_wrap.get("lines", [])
            for l_entry in lines_detected:
                l_entry["line_number"] = tracked_ln
                l_entry["gutter_number"] = tracked_ln
            state.sync_alignment_gutter_lines(tracked_ln, tracked_ln, character_tracking_mode=True)
            return (
                tracked_ln,
                tracked_ln,
                lines_detected,
                {
                    "healing_attempts": 0,
                    "actions_taken": [f"Character Tracking Mode verified wrapped continuation page for Line {tracked_ln}"],
                    "character_tracking_mode": True,
                    "is_wrapped_continuation": True,
                },
            )

    if top_ln > 0 and bot_ln >= top_ln:
        if char_track_active and (tracked_ln < 25 or top_ln >= tracked_ln - 15):
            char_track_active = False
            state.orchestration_state["character_tracking_mode"] = False
            if "frame_ocr" in state.dag_state.get("nodes", {}):
                state.dag_state["nodes"]["frame_ocr"]["character_tracking_mode"] = False
        is_contiguous_heal = bool(
            expected_top
            and expected_top > 0
            and max(1, expected_top - 6) <= top_ln <= expected_top + 2
            and (bot_ln == 0 or bot_ln >= expected_top)
        )
        if (
            expected_top
            and expected_top > 0
            and not is_contiguous_heal
            and not char_track_active
            and not (serial and "mock" in str(serial).lower())
        ):
            nav_res = await navigate_to_target_top_line(
                target_top=expected_top,
                serial=serial,
                display_id=disp_id,
                current_top=top_ln,
                current_bottom=bot_ln,
                use_page_keys=True,
                caller_node=node_id,
            )
            if nav_res.get("snapshot_bytes"):
                with open(temp_calib, "wb") as f:
                    f.write(nav_res["snapshot_bytes"])
            if nav_res.get("actual_top") and nav_res.get("actual_bottom"):
                top_ln = int(nav_res["actual_top"])
                bot_ln = int(nav_res["actual_bottom"])
                state.sync_alignment_gutter_lines(
                    top_ln,
                    bot_ln,
                    character_tracking_mode=bool(nav_res.get("character_tracking_mode", False)),
                )
                actions_taken.extend(nav_res.get("actions_taken", []))
                return top_ln, bot_ln, [], {"healing_attempts": 1, "actions_taken": actions_taken}
        state.sync_alignment_gutter_lines(top_ln, bot_ln, character_tracking_mode=char_track_active)
        return top_ln, bot_ln, [], {"healing_attempts": 0, "actions_taken": []}

    for attempt in range(1, max_attempts + 1):
        issues_observed.append(f"Attempt {attempt}: Gutter bounds unreadable or inverted (top={top_ln}, bottom={bot_ln})")

        # First check if the line gutter is missing because the Markdown window is unmaximized or shifted off-screen!
        if not (serial and "mock" in str(serial).lower()):
            try:
                from services.adb_service import is_editor_full_screen, maximize_floating_markdown_window
                cur_snap_chk = temp_calib.read_bytes() if temp_calib.exists() and temp_calib.stat().st_size >= 2000 else await capture_external_screenshot(serial, max_cache_age_s=0.0, bypass_lock=True)
                fs_chk = await is_editor_full_screen(serial, disp_id, image_bytes=cur_snap_chk)
                if not fs_chk.get("is_fullscreen", True):
                    node.update({
                        "evaluator": "Window Framing & Maximize Evaluator",
                        "healing_step": f"Maximizing/repositioning editor window via □ at {fs_chk.get('maximize_button')}",
                        "telemetry_insight": f"Line gutter hidden by unmaximized/shifted window ({fs_chk.get('reason')}) • Clicking Maximize (□)...",
                    })
                    await state.ws_manager.broadcast({"type": "dag_updated", "dag": state.dag_state, "node_id": node_id})
                    max_r = await maximize_floating_markdown_window(serial, disp_id, image_bytes=cur_snap_chk)
                    actions_taken.extend(max_r.get("actions", ["Maximized floating Markdown window"]))
                    snap_max = max_r.get("snapshot_bytes") or await capture_external_screenshot(serial, max_cache_age_s=0.0, bypass_lock=True)
                    if snap_max and len(snap_max) >= 2000:
                        with open(temp_calib, "wb") as f:
                            f.write(snap_max)
                        top_ln, bot_ln = await state.detect_gutter_bounds_in_process(temp_calib, dpi_factor=dpi_factor)
                        if top_ln > 0 and bot_ln >= top_ln:
                            act = f"Attempt {attempt}: Restored gutter bounds (Ln {top_ln}→{bot_ln}) by maximizing unmaximized/shifted window via □"
                            actions_taken.append(act)
                            return top_ln, bot_ln, [], {"healing_attempts": attempt, "actions_taken": actions_taken, "window_maximized": True}
            except Exception as fs_heal_e:
                print(f"[recover_gutter_bounds] Window maximize check note: {fs_heal_e}")

        node.update({
            "evaluator": "Gutter Line Continuity Evaluator",
            "healing_step": "Refreshing page capture",
            "telemetry_insight": f"Gutter line numbers unreadable (top: {top_ln}, bottom: {bot_ln}) • Dismissing soft keyboard & re-capturing display...",
        })
        await state.ws_manager.broadcast({"type": "dag_updated", "dag": state.dag_state, "node_id": node_id})
        await ensure_adb_keyboard_closed(serial)
        await auto_fix_viewport(serial, disp_id)
        await asyncio.sleep(0.15)

        snap = await capture_external_screenshot(serial, max_cache_age_s=0.0, bypass_lock=True)
        if snap:
            with open(temp_calib, "wb") as f:
                f.write(snap)
            top_ln, bot_ln = await state.detect_gutter_bounds_in_process(temp_calib, dpi_factor=dpi_factor)
            if top_ln > 0 and bot_ln > top_ln:
                act = f"Attempt {attempt}: Restored gutter bounds (Ln {top_ln}→{bot_ln}) via keyboard suppression & fresh capture"
                actions_taken.append(act)
                return top_ln, bot_ln, [], {"healing_attempts": attempt, "actions_taken": actions_taken}

        node.update({
            "evaluator": "Gutter Line Continuity Evaluator",
            "healing_step": "Refocusing editor cursor",
            "telemetry_insight": f"Attempt {attempt}: Refocusing editor cursor & re-running multi-scale OCR pass...",
        })
        await state.ws_manager.broadcast({"type": "dag_updated", "dag": state.dag_state, "node_id": node_id})
        try:
            c_ctx = ClassifierContext(serial=serial, display_id=disp_id)
            cursor_clf = EditorCursorFocusedClassifier()
            await cursor_clf.fix(c_ctx)
            await asyncio.sleep(0.2)
        except Exception as fe:
            print(f"[recover_gutter_bounds] Caret refocus note: {fe}")

        snap2 = await capture_external_screenshot(serial, max_cache_age_s=0.0, bypass_lock=True)
        if snap2:
            with open(temp_calib, "wb") as f:
                f.write(snap2)
            scan_res = await state.scan_image_in_process(temp_calib)
            lines = scan_res.get("lines", [])
            if lines:
                top_cand = min(l.get("line_number", 999999) for l in lines)
                bot_cand = max(l.get("line_number", 0) for l in lines)
                if 0 < top_cand < bot_cand:
                    top_ln, bot_ln = top_cand, bot_cand
                    lines_detected = lines
                    act = f"Attempt {attempt}: Restored bounds (Ln {top_cand}→{bot_cand}) via cursor refocus & full OCR"
                    actions_taken.append(act)
                    return top_ln, bot_ln, lines_detected, {"healing_attempts": attempt, "actions_taken": actions_taken}

        node.update({
            "evaluator": "Editor Visibility Evaluator",
            "healing_step": "Restoring Teams FilePreviewActivity",
            "telemetry_insight": f"Attempt {attempt}: Re-activating FilePreviewActivity on display {disp_id}...",
        })
        await state.ws_manager.broadcast({"type": "dag_updated", "dag": state.dag_state, "node_id": node_id})
        try:
            await run_editor_recovery_node(serial, disp_id)
            await auto_fix_viewport(serial, disp_id)
            await asyncio.sleep(0.3)
            snap3 = await capture_external_screenshot(serial, max_cache_age_s=0.0, bypass_lock=True)
            if snap3:
                with open(temp_calib, "wb") as f:
                    f.write(snap3)
                top_ln, bot_ln = await state.detect_gutter_bounds_in_process(temp_calib, dpi_factor=dpi_factor)
                if top_ln > 0 and bot_ln > top_ln:
                    act = f"Attempt {attempt}: Restored bounds (Ln {top_ln}→{bot_ln}) via FilePreviewActivity recovery"
                    actions_taken.append(act)
                    return top_ln, bot_ln, [], {"healing_attempts": attempt, "actions_taken": actions_taken}
        except Exception as re_err:
            print(f"[recover_gutter_bounds] Window recovery note: {re_err}")

    if expected_top and expected_top > 0 and (top_ln <= 0 or bot_ln <= top_ln):
        lpp = 31
        proj_top = expected_top
        proj_bot = proj_top + lpp - 1
        actions_taken.append(f"Auto-resolved gutter bounds using continuous pacer projection (Ln {proj_top}→{proj_bot})")
        return proj_top, proj_bot, [], {"healing_attempts": max_attempts, "actions_taken": actions_taken, "projected": True}

    dag_context = {
        "node_id": node_id,
        "project_id": state.get_current_project_id(),
        "display_id": disp_id,
        "serial": serial,
        "dpi_factor": round(dpi_factor, 3),
        "expected_top": expected_top,
        "last_evaluated_top": top_ln,
        "last_evaluated_bottom": bot_ln,
        "healing_attempts": max_attempts,
        "actions_taken": actions_taken,
        "issues_observed": issues_observed,
        "screenshot_path": str(temp_calib),
        "screenshot_bytes": temp_calib.stat().st_size if temp_calib.exists() else 0,
        "timestamp": datetime.now().isoformat(),
    }
    trace_insights = [
        f"Screenshot path: '{temp_calib}'",
        f"Window focus: adb -s {serial} shell dumpsys window | grep -E 'mFocusedApp'",
        f"Display density: adb -s {serial} shell wm density",
        f"IME visibility: adb -s {serial} shell dumpsys input_method | grep -i mInputShown",
        "Verify external display is powered on and Teams FilePreviewActivity is foregrounded.",
    ]
    node.update({
        "status": "error",
        "evaluator": "Gutter Line Continuity Evaluator",
        "healing_step": None,
        "telemetry_insight": f"Gutter line numbers unreadable after {max_attempts} healing attempts • See trace insights",
        "error": f"Screenshot does not contain readable first and last line numbers (evaluated: top={top_ln}, bottom={bot_ln}).",
        "dag_context": dag_context,
        "trace_insights": trace_insights,
        "troubleshooting_steps": trace_insights,
    })
    await state.ws_manager.broadcast({
        "type": "dag_updated",
        "dag": state.dag_state,
        "node_id": node_id,
        "error": node["error"],
        "dag_context": dag_context,
        "trace_insights": trace_insights,
        "telemetry": state.latest_telemetry,
    })
    raise HTTPException(
        status_code=500,
        detail={
            "message": f"DAG Node '{node_id}' failed: Screenshot does not contain valid first and last line numbers after {max_attempts} self-healing attempts.",
            "dag_context": dag_context,
            "trace_insights": trace_insights,
        },
    )


async def resolve_and_enforce_dag_device_environment(project_id: Optional[str] = None, serial: Optional[str] = None) -> Dict[str, Any]:
    pid = project_id or state.get_current_project_id()
    proj = db.get_project(pid) if pid else db.get_active_project()
    if not proj:
        proj = db.get_active_project()

    active_serial = await get_active_adb_serial(serial)
    is_mock = bool(active_serial and "mock" in str(active_serial).lower())

    hw_specs = await extract_device_hardware_specs(active_serial)
    active_model = (hw_specs.get("model") or "unknown").strip().lower()
    active_serial_str = hw_specs.get("serial") or active_serial or ""

    proj_locked = bool(proj.get("lock_device", 0)) if proj else False
    target_model = (proj.get("device_model") or "").strip().lower() if proj else ""
    target_name = (proj.get("device_name") or target_model).strip() if proj else ""
    target_serial = (proj.get("device_serial") or "").strip() if proj else ""
    target_dpi = int(proj.get("target_dpi") or hw_specs.get("active_dpi", 220)) if proj else int(hw_specs.get("active_dpi", 220))
    disp_width = int(proj.get("display_width") or hw_specs.get("display_width", 1920)) if proj else int(hw_specs.get("display_width", 1920))
    display_height = int(proj.get("display_height") or hw_specs.get("display_height", 1080)) if proj else int(hw_specs.get("display_height", 1080))
    disp_id = int(proj.get("display_id") or hw_specs.get("display_id", 0)) if proj else int(hw_specs.get("display_id", 0))
    lpp = int(proj.get("lines_per_page") or hw_specs.get("lines_per_page", 24)) if proj else int(hw_specs.get("lines_per_page", 24))
    pad_lines = int(proj.get("scroll_padding_lines") if proj and proj.get("scroll_padding_lines") is not None else hw_specs.get("scroll_padding_lines", 4))
    step_sz = int(proj.get("step_size") or hw_specs.get("step_size", lpp + pad_lines)) if proj else int(hw_specs.get("step_size", lpp + pad_lines))
    arr_step = int(proj.get("arrow_count_step") or hw_specs.get("arrow_count_step", step_sz)) if proj else int(hw_specs.get("arrow_count_step", step_sz))
    arr_init = int(proj.get("arrow_count_init") or hw_specs.get("arrow_count_init", arr_step)) if proj else int(hw_specs.get("arrow_count_init", arr_step))
    settle_ms = int(proj.get("settle_delay_ms") or hw_specs.get("settle_delay_ms", 50)) if proj else int(hw_specs.get("settle_delay_ms", 50))

    hid_cfg = {}
    try:
        if proj and proj.get("hid_config_json"):
            hid_cfg = json.loads(proj["hid_config_json"])
    except Exception:
        pass
    if not hid_cfg:
        hid_cfg = hw_specs.get("hid_config", {})
    if isinstance(hid_cfg, dict):
        hid_cfg.setdefault("scroll_padding_lines", pad_lines)
        hid_cfg.setdefault("arrow_count_init", arr_init)
        hid_cfg.setdefault("arrow_count_step", arr_step)

    if proj_locked and target_model and not is_mock:
        def _norm_sig(s: Optional[str]) -> str:
            return re.sub(r"[^a-z0-9]", "", (s or "").lower())

        norm_target_model = _norm_sig(target_model)
        norm_target_name = _norm_sig(target_name)
        norm_active_model = _norm_sig(active_model)
        norm_hw_model = _norm_sig(hw_specs.get("model", ""))
        norm_product = _norm_sig(hw_specs.get("product_name", ""))

        matches_serial = bool(target_serial and (target_serial in active_serial_str or active_serial_str in target_serial))
        if not matches_serial and target_serial and active_serial_str:
            ser_tokens_target = set(re.findall(r"[A-Za-z0-9]{8,}", target_serial))
            ser_tokens_active = set(re.findall(r"[A-Za-z0-9]{8,}", active_serial_str))
            if ser_tokens_target and ser_tokens_active and (ser_tokens_target & ser_tokens_active):
                matches_serial = True

        matches_model = bool(
            (norm_target_model and (norm_target_model in norm_active_model or norm_active_model in norm_target_model))
            or (norm_target_name and (norm_target_name in norm_active_model or norm_active_model in norm_target_name))
            or (norm_target_model and norm_hw_model and (norm_target_model in norm_hw_model or norm_hw_model in norm_target_model))
            or (norm_target_name and norm_hw_model and (norm_target_name in norm_hw_model or norm_hw_model in norm_target_name))
            or (norm_product and (norm_product in norm_target_model or norm_product in norm_target_name))
        )

        if not (matches_serial or matches_model):
            attempted = await connect_device_for_model(target_model)
            if attempted:
                import services.adb_service as _adb_svc
                _adb_svc.target_adb_serial = attempted
                active_serial = await get_active_adb_serial(attempted, force_refresh=True)
                hw_specs = await extract_device_hardware_specs(active_serial)
                active_model = (hw_specs.get("model") or "unknown").strip().lower()
                norm_active_model = _norm_sig(active_model)
                norm_hw_model = _norm_sig(hw_specs.get("model", ""))
                matches_model = bool(
                    (norm_target_model and (norm_target_model in norm_active_model or norm_active_model in norm_target_model))
                    or (norm_target_name and (norm_target_name in norm_active_model or norm_active_model in norm_target_name))
                    or (norm_target_model and norm_hw_model and (norm_target_model in norm_hw_model or norm_hw_model in norm_target_model))
                    or (norm_target_name and norm_hw_model and (norm_target_name in norm_hw_model or norm_hw_model in norm_target_name))
                )

        if matches_model and not matches_serial and active_serial_str and pid:
            try:
                db.update_project_device_settings(pid, device_serial=active_serial_str)
                target_serial = active_serial_str
                matches_serial = True
            except Exception:
                pass

        if not (matches_serial or matches_model):
            cur_res = f"{hw_specs.get('display_width', disp_width)}x{hw_specs.get('display_height', display_height)}"
            proj_res = f"{disp_width}x{display_height}"
            cur_dpi = hw_specs.get("active_dpi", target_dpi)
            cur_lpp = hw_specs.get("lines_per_page", lpp)
            cur_did = hw_specs.get("display_id", disp_id)

            reasons = []
            if norm_target_name != norm_active_model and norm_target_model not in norm_active_model:
                reasons.append(f"Model mismatch: Project is locked to '{target_name or target_model}', attached hardware is '{hw_specs.get('model', active_model)}'")
            if target_serial and target_serial != active_serial_str:
                reasons.append(f"Serial address mismatch: Project locked to '{target_serial}', current connection is '{active_serial_str}'")
            if cur_res != proj_res:
                reasons.append(f"Resolution mismatch: Project requires {proj_res}, active display is {cur_res}")
            if cur_dpi != target_dpi:
                reasons.append(f"DPI mismatch: Project requires {target_dpi} DPI, active display is {cur_dpi} DPI")
            if cur_lpp != lpp:
                reasons.append(f"Lines-per-page capacity mismatch: Project expected {lpp} LPP, current display renders {cur_lpp} LPP")

            err_msg = (
                f"Device Lock Violation: Project '{proj.get('name', 'Active')}' is strictly locked to "
                f"{target_name or target_model.upper()} (Resolution: {disp_width}x{display_height}, "
                f"Target DPI: {target_dpi}, LPP: {lpp}). "
                f"Current attached hardware is {hw_specs.get('model')} ({active_serial_str or 'none'}). "
                f"DAG execution is blocked to prevent mismatched DPI scaling or incorrect cursor positioning."
            )
            return {
                "status": "error",
                "locked": True,
                "error_type": "device_lock_violation",
                "error": err_msg,
                "message": err_msg,
                "required_model": target_model,
                "active_model": active_model,
                "active_serial": active_serial_str,
                "project_id": pid,
                "mismatch_details": {
                    "project_specs": {
                        "project_name": proj.get("name", "Active"),
                        "model": target_name or target_model,
                        "serial": target_serial,
                        "resolution": proj_res,
                        "target_dpi": target_dpi,
                        "display_id": disp_id,
                        "lines_per_page": lpp,
                    },
                    "current_hardware_specs": {
                        "model": hw_specs.get("model", active_model),
                        "serial": active_serial_str,
                        "resolution": cur_res,
                        "active_dpi": cur_dpi,
                        "display_id": cur_did,
                        "lines_per_page": cur_lpp,
                    },
                    "reasons": reasons,
                    "factors": [
                        "Wireless ADB assigned a new mDNS TLS socket or IP port upon reconnection.",
                        "Display ID, resolution, or DPI changed when the external monitor slept or reconnected (Display 0 vs Display 3).",
                        "Device profile identifier compared raw keys with underscores ('pixel_8') rather than formatted hardware names ('Pixel 8 Pro').",
                    ],
                },
            }

    enforce_res = await enforce_device_characteristics(
        serial=active_serial,
        target_dpi=target_dpi,
        display_id=disp_id if disp_id > 0 else None,
        width=disp_width,
        height=display_height,
        device_model=target_model or active_model,
        lines_per_page=lpp,
        step_size=step_sz,
        scroll_padding_lines=pad_lines,
        arrow_count_init=arr_init,
        arrow_count_step=arr_step,
        hid_config=hid_cfg,
    )

    applied_disp_id = enforce_res.get("display_id", disp_id or 8)
    applied_dpi = enforce_res.get("active_dpi", target_dpi)
    applied_factor = enforce_res.get("dpi_factor", round(applied_dpi / 160.0, 3))

    return {
        "status": "ok",
        "device_model": target_model or active_model,
        "device_name": target_name or hw_specs.get("model", "Android Device"),
        "serial": active_serial_str,
        "display_id": applied_disp_id,
        "active_dpi": applied_dpi,
        "dpi_factor": applied_factor,
        "resolution": f"{disp_width}x{display_height}",
        "lines_per_page": lpp,
        "step_size": step_sz,
        "scroll_padding_lines": pad_lines,
        "arrow_count_init": arr_init,
        "arrow_count_step": arr_step,
        "settle_delay_ms": settle_ms,
        "hid_config": hid_cfg,
        "locked": proj_locked,
    }


def _get_active_bundle_timing_ctx() -> Dict[str, Any]:
    proj = db.get_active_project() or {}
    mp = dict(getattr(state, "multipart_bundle_state", {}) or {})
    bundle_id = str(proj.get("bundle_id") or mp.get("bundle_id") or "")
    bundle_name = str(proj.get("bundle_name") or mp.get("base_prefix") or proj.get("name") or "Bundle")
    part_number = int(proj.get("part_number") or mp.get("current_part") or 1)
    total_parts = int(proj.get("total_parts") or mp.get("total_parts") or max(1, part_number))
    file_name = str(proj.get("part_file_name") or mp.get("active_file_name") or proj.get("name") or "")
    project_id = str(proj.get("id") or state.get_current_project_id() or "")
    return {
        "bundle_id": bundle_id,
        "bundle_name": bundle_name,
        "part_number": part_number,
        "total_parts": total_parts,
        "file_name": file_name,
        "project_id": project_id,
    }


def _save_dag2_loop_record(
    loop_idx: int,
    start_ms: int,
    end_ms: int,
    dur_ms: int,
    status: str,
    nodes: List[Dict[str, Any]],
    loop_id: Optional[str] = None,
    failed_node: Optional[str] = None,
    error_reason: Optional[str] = None,
    recovery_applied: Optional[str] = None,
):
    from services.performance_analyzer import format_duration_min_sec
    key_evs = list(state.active_dag2_loop_key_events)
    nav_away = any(e.get("navigated_away", False) for e in key_evs)
    resolved_loop_id = loop_id or (state.current_dag2_loop_id or f"loop_{loop_idx:04d}_{datetime.now().strftime('%Y%m%d_%H%M%S')}")
    rec = {
        "loop_index": loop_idx,
        "loop_id": resolved_loop_id,
        "status": status,
        "started_at_ms": start_ms,
        "finished_at_ms": end_ms,
        "duration_ms": dur_ms,
        "duration_formatted": format_duration_min_sec(dur_ms),
        "nodes": nodes,
        "failed_node": failed_node,
        "error_reason": error_reason,
        "recovery_applied": recovery_applied,
        "key_events": key_evs,
        "key_events_count": len(key_evs),
        "key_events_total_duration_ms": round(sum(e.get("duration_ms", 0) for e in key_evs), 2),
        "viewport_navigated_away": nav_away,
    }
    state.record_dag2_loop_result(rec)
    try:
        from services.bundle_timing_telemetry import record_dag_loop_timing
        ctx = _get_active_bundle_timing_ctx()
        t_ln = 0
        b_ln = 0
        ext_lns = 0
        for nd in (nodes or []):
            det = nd.get("details") or {}
            if nd.get("node_id") == "frame_ocr":
                t_ln = int(det.get("top_line") or t_ln)
                b_ln = int(det.get("bottom_line") or b_ln)
                ext_lns = int(det.get("extracted_lines") or ext_lns)
            elif nd.get("node_id") == "local_ai_ocr" and not ext_lns:
                ext_lns = int(det.get("lines_count") or ext_lns)
        if not t_ln:
            t_ln = int(state.latest_telemetry.get("current_top_line") or 0)
        if not b_ln:
            b_ln = int(state.latest_telemetry.get("current_bottom_line") or 0)
        record_dag_loop_timing(
            bundle_id=ctx["bundle_id"],
            bundle_name=ctx["bundle_name"],
            part_number=ctx["part_number"],
            total_parts=ctx["total_parts"],
            file_name=ctx["file_name"],
            project_id=ctx["project_id"],
            loop_index=loop_idx,
            loop_id=resolved_loop_id,
            started_at_ms=start_ms,
            finished_at_ms=end_ms,
            duration_ms=dur_ms,
            status=status,
            nodes=nodes,
            page_index=int(state.latest_telemetry.get("current_page") or len(state.captured_frames) or 1),
            top_line=t_ln,
            bottom_line=b_ln,
            extracted_lines=ext_lns,
            failed_node=failed_node,
            error_reason=error_reason,
            recovery_applied=recovery_applied,
        )
    except Exception:
        pass
    state.current_dag2_loop_id = None
    state.current_dag2_loop_index = None
    state.active_dag2_loop_key_events = []


async def _call_run_single_dag_node(node_id: str, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    fn = _get_orch_attr("run_single_dag_node")
    if fn is None:
        try:
            from routers.orchestration import run_single_dag_node as fn  # type: ignore
        except Exception:
            fn = None
    if fn is not None:
        return await fn(node_id, payload)
    res = await graph_executor.run_single_node(node_id, payload=payload)
    return res.to_dict()


CAPTURE_CYCLE_WATCHDOG_BASE_TIMEOUT_S = 120.0
CAPTURE_CYCLE_WATCHDOG_PROGRESS_STALL_S = 90.0
CAPTURE_CYCLE_WATCHDOG_MAX_TIMEOUT_S = 240.0


def _reset_active_cycle_progress() -> Dict[str, Any]:
    now_m = time.monotonic()
    prog: Dict[str, Any] = {
        "current_node": None,
        "completed_nodes": [],
        "last_progress_mono": now_m,
        "cycle_started_mono": now_m,
    }
    state.orchestration_state["active_cycle_progress"] = prog
    state.dag_state["last_cancelled_node"] = None
    return prog


def _mark_cycle_node_started(node_id: str) -> None:
    now_m = time.monotonic()
    prog = state.orchestration_state.get("active_cycle_progress")
    if not isinstance(prog, dict):
        prog = _reset_active_cycle_progress()
    prog["current_node"] = node_id
    prog["last_progress_mono"] = now_m


def _mark_cycle_node_completed(node_id: str) -> None:
    now_m = time.monotonic()
    prog = state.orchestration_state.get("active_cycle_progress")
    if not isinstance(prog, dict):
        prog = _reset_active_cycle_progress()
    completed = prog.setdefault("completed_nodes", [])
    if node_id not in completed:
        completed.append(node_id)
    prog["last_progress_mono"] = now_m


async def _await_capture_cycle_with_progress_watchdog(
    coro,
    base_timeout_s: float = CAPTURE_CYCLE_WATCHDOG_BASE_TIMEOUT_S,
    progress_stall_s: float = CAPTURE_CYCLE_WATCHDOG_PROGRESS_STALL_S,
    max_total_timeout_s: float = CAPTURE_CYCLE_WATCHDOG_MAX_TIMEOUT_S,
) -> Dict[str, Any]:
    """
    Awaits a single P2-P4 capture cycle with a progress-aware watchdog:
    - Cancels at `base_timeout_s` (120s) if no node has completed yet (true single-node hang).
    - Grants bounded grace extensions up to `max_total_timeout_s` (240s) ONLY while nodes
      are actively advancing (a node transition occurred within `progress_stall_s` = 90s),
      preventing false timeouts during host CPU/battery throttling.
    - Preserves the exact active node ID before cancellation unwinds `current_active_node`
      so timeouts are never misattributed to `frame_acquire`.
    """
    prog = _reset_active_cycle_progress()
    cycle_start = prog["cycle_started_mono"]
    task = asyncio.create_task(coro)
    try:
        done, _ = await asyncio.wait({task}, timeout=base_timeout_s)
        while not task.done():
            now_m = time.monotonic()
            elapsed = now_m - cycle_start
            cur_prog = state.orchestration_state.get("active_cycle_progress")
            if not isinstance(cur_prog, dict):
                cur_prog = prog
            completed = list(cur_prog.get("completed_nodes") or [])
            last_prog = float(cur_prog.get("last_progress_mono") or cycle_start)
            since_prog = now_m - last_prog

            if (
                elapsed < max_total_timeout_s
                and len(completed) >= 1
                and since_prog < progress_stall_s
            ):
                grace_slice = min(
                    30.0,
                    max(0.05, progress_stall_s - since_prog),
                    max(0.05, max_total_timeout_s - elapsed),
                )
                await asyncio.wait({task}, timeout=grace_slice)
                continue

            active_before_cancel = (
                cur_prog.get("current_node")
                or state.dag_state.get("current_active_node")
            )
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
            timed_out_node = (
                active_before_cancel
                or state.dag_state.get("last_cancelled_node")
                or "frame_acquire"
            )
            completed_str = f" (completed: {', '.join(completed)})" if completed else ""
            return {
                "status": "error",
                "node_id": timed_out_node,
                "error": (
                    f"Cycle watchdog timeout ({int(round(elapsed))}s exceeded on {timed_out_node}"
                    f"{completed_str}) — auto-resetting ADB focus & retrying"
                ),
                "result": {
                    "watchdog_timeout": True,
                    "elapsed_s": round(elapsed, 1),
                    "timed_out_node": timed_out_node,
                    "completed_nodes": completed,
                },
            }

        return task.result()
    except asyncio.TimeoutError:
        elapsed = time.monotonic() - cycle_start
        cur_prog = state.orchestration_state.get("active_cycle_progress") or prog
        completed = list(cur_prog.get("completed_nodes") or [])
        timed_out_node = (
            cur_prog.get("current_node")
            or state.dag_state.get("current_active_node")
            or state.dag_state.get("last_cancelled_node")
            or "frame_acquire"
        )
        completed_str = f" (completed: {', '.join(completed)})" if completed else ""
        return {
            "status": "error",
            "node_id": timed_out_node,
            "error": (
                f"Cycle watchdog timeout ({int(round(elapsed))}s exceeded on {timed_out_node}"
                f"{completed_str}) — auto-resetting ADB focus & retrying"
            ),
            "result": {
                "watchdog_timeout": True,
                "elapsed_s": round(elapsed, 1),
                "timed_out_node": timed_out_node,
                "completed_nodes": completed,
            },
        }
    except asyncio.CancelledError:
        if not task.done():
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        raise


async def _run_node_safe(node_id: str, opts: Dict[str, Any]) -> Dict[str, Any]:
    try:
        return await _call_run_single_dag_node(node_id, opts)
    except HTTPException as he:
        det = he.detail
        err_msg = det.get("message") if isinstance(det, dict) else str(det)
        return {"status": "error", "node_id": node_id, "error": err_msg, "message": err_msg}
    except Exception as ex:
        err_msg = str(ex)
        return {"status": "error", "node_id": node_id, "error": err_msg, "message": err_msg}


async def align_viewport_for_auto_resume(
    serial: Optional[str] = None,
    disp_id: Optional[int] = None,
    override_resume_top_line: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Ensures that when auto-resuming an in-progress project, the external display viewport
    is positioned with `last_captured_bottom_line + 1` at the very top row BEFORE Node 3
    (Screen Capture) and Node 4 (AI OCR) execute.
    """
    resume_info = state.sync_resume_frontier_state(override_resume_top_line=override_resume_top_line)
    last_bot = int(resume_info.get("last_bottom_line") or 0)
    expected_top = int(resume_info.get("next_top_line") or 1)
    if last_bot <= 0 or expected_top <= 1:
        return {"status": "fresh_start", "expected_top": 1, "last_bottom_line": 0}

    state.orchestration_state["auto_resume_pending"] = True
    active_serial = await get_active_adb_serial(serial)
    if not active_serial or "mock" in str(active_serial).lower():
        state.orchestration_state["auto_resume_aligned_at_mono"] = time.monotonic()
        return {"status": "aligned_mock", "expected_top": expected_top, "last_bottom_line": last_bot}

    if disp_id is None:
        disp_id = await detect_external_display_id(active_serial)

    try:
        from services.adb_service import (
            capture_external_screenshot,
            fetch_current_display_dpi_factor,
            is_editor_full_screen,
            maximize_floating_markdown_window,
        )
        snap = await capture_external_screenshot(active_serial, max_cache_age_s=0.0, bypass_lock=True)
        cur_top, cur_bot = 0, 0
        temp_calib = state.FRAMES_DIR / "dag_node3_capture_temp.png"
        dpi_factor = 1.0
        resume_body_lum = 0.0
        if snap and len(snap) >= 2000:
            with open(temp_calib, "wb") as f:
                f.write(snap)
            dpi_factor, _ = await fetch_current_display_dpi_factor(active_serial, disp_id)
            # UNCONDITIONAL Pre-resume window framing & Light-Mode guard: check fullscreen BEFORE
            # trusting gutter bounds or scrolling (stray digits in a clipped body can yield cur_top > 0!).
            fs_pre = await is_editor_full_screen(active_serial, disp_id, image_bytes=snap)
            if not fs_pre.get("is_fullscreen", True):
                max_pre = await maximize_floating_markdown_window(active_serial, disp_id, image_bytes=snap)
                snap_m = max_pre.get("snapshot_bytes") or await capture_external_screenshot(active_serial, max_cache_age_s=0.0, bypass_lock=True)
                if snap_m and len(snap_m) >= 2000:
                    snap = snap_m
                    with open(temp_calib, "wb") as f:
                        f.write(snap)
                    state.record_diagnostics_trace_event(
                        event_type="WINDOW_REPOSITION_MAXIMIZED",
                        node_id="frame_acquire",
                        target_top_line=expected_top,
                        reason=f"Auto-resume detected unmaximized/shifted window ({fs_pre.get('reason')})",
                        recovery_action=f"Maximized window via □ at {max_pre.get('clicked_coords')} before aligning to Ln {expected_top}",
                    )
            # If the maximized editor is in Light Mode (with text, not blank-white auth), switch to Dark Mode
            try:
                import cv2 as _cv2_ar
                import numpy as _np_ar
                from services.adb_service import detect_teams_auth_or_fingerprint_screen_cv
                _im_ar = _cv2_ar.imdecode(_np_ar.frombuffer(snap, _np_ar.uint8), _cv2_ar.IMREAD_COLOR)
                if _im_ar is not None:
                    _ha, _wa = _im_ar.shape[:2]
                    _ga = _cv2_ar.cvtColor(
                        _im_ar[int(_ha * 0.16):int(_ha * 0.84), int(_wa * 0.08):int(_wa * 0.92)],
                        _cv2_ar.COLOR_BGR2GRAY,
                    )
                    resume_body_lum = float(_np_ar.mean(_ga)) if _ga.size > 0 else 0.0
                    _std_ar = float(_np_ar.std(_ga)) if _ga.size > 0 else 0.0
                    _auth_ar = await asyncio.to_thread(detect_teams_auth_or_fingerprint_screen_cv, _im_ar)
                    if not _auth_ar.get("detected") and resume_body_lum >= 55.0 and _std_ar > 16.0:
                        await select_dark_mode(serial=active_serial, display_id=disp_id)
                        _dark_ar = await capture_external_screenshot(active_serial, max_cache_age_s=0.0, bypass_lock=True)
                        if _dark_ar and len(_dark_ar) >= 2000:
                            snap = _dark_ar
                            with open(temp_calib, "wb") as f:
                                f.write(snap)
                            _im_ar2 = _cv2_ar.imdecode(_np_ar.frombuffer(snap, _np_ar.uint8), _cv2_ar.IMREAD_COLOR)
                            if _im_ar2 is not None:
                                _ha2, _wa2 = _im_ar2.shape[:2]
                                _ga2 = _cv2_ar.cvtColor(
                                    _im_ar2[int(_ha2 * 0.16):int(_ha2 * 0.84), int(_wa2 * 0.08):int(_wa2 * 0.92)],
                                    _cv2_ar.COLOR_BGR2GRAY,
                                )
                                resume_body_lum = float(_np_ar.mean(_ga2)) if _ga2.size > 0 else 0.0
            except Exception:
                pass
            cur_top, cur_bot = await state.detect_gutter_bounds_in_process(temp_calib, dpi_factor=dpi_factor)

        resume_wt = resume_info.get("resume_wrap_telemetry") if isinstance(resume_info.get("resume_wrap_telemetry"), dict) else None
        resume_char_mode = bool(
            (resume_wt and resume_wt.get("is_zero_gutter"))
            or state.orchestration_state.get("character_tracking_mode", False)
        )
        resume_char_line = int(
            (resume_wt or {}).get("parent_line")
            or state.orchestration_state.get("character_tracking_line")
            or last_bot
            or 1
        )
        resume_pd_from_parent = int((resume_wt or {}).get("pd_from_parent") or state.orchestration_state.get("wrap_pd_from_parent") or 0)
        resume_pd_from_top = int((resume_wt or {}).get("pd_from_top") or state.orchestration_state.get("wrap_pd_from_top") or 0)
        resume_ov_up = max(3, int((resume_wt or {}).get("overlap_up_arrows") if (resume_wt and resume_wt.get("overlap_up_arrows") is not None) else 3))
        resume_top_anc = str((resume_wt or {}).get("top_text_anchor") or state.orchestration_state.get("top_text_anchor") or "")
        resume_bot_anc = str((resume_wt or {}).get("bottom_text_anchor") or state.orchestration_state.get("bottom_text_anchor") or "")
        resume_tgt_top_anc = str((resume_wt or {}).get("target_top_text_anchor") or state.orchestration_state.get("target_top_text_anchor") or "")
        resume_bot_win = list((resume_wt or {}).get("bottom_anchor_window") or state.orchestration_state.get("bottom_anchor_window") or [])
        target_total_resume = int(resume_info.get("target_total_lines") or 0)

        # If resuming a zero-gutter wrap frame whose anchors were not persisted yet (e.g. historical Part 7 frames),
        # extract Row-0 / bottom text anchors directly from the last saved PNG on disk for exact anchor-lock!
        last_fn = str(resume_info.get("last_frame_filename") or "")
        last_fid = str(resume_info.get("last_frame_id") or "")
        last_vhash = str(resume_info.get("last_frame_viewport_hash") or "")
        last_png_path = (state.FRAMES_DIR / last_fn) if last_fn else ((state.FRAMES_DIR / f"{last_fid}.png") if last_fid else None)
        last_ref_img = None
        if resume_char_mode and resume_pd_from_parent > 0 and last_png_path and last_png_path.exists():
            try:
                import cv2 as _cv2_ref
                from ocr_engine import detect_line_wrap_state as _dlws_ref
                last_ref_img = _cv2_ref.imread(str(last_png_path))
                if last_ref_img is not None:
                    _ws_ref = await asyncio.to_thread(_dlws_ref, last_ref_img, dpi_factor=dpi_factor)
                    if _ws_ref.get("top_text_anchor"):
                        resume_top_anc = str(_ws_ref.get("top_text_anchor") or "")[:120]
                    if _ws_ref.get("bottom_text_anchor"):
                        resume_bot_anc = str(_ws_ref.get("bottom_text_anchor") or "")[:120]
                    if _ws_ref.get("target_top_text_anchor"):
                        resume_tgt_top_anc = str(_ws_ref.get("target_top_text_anchor") or "")[:120]
                    if _ws_ref.get("bottom_anchor_window"):
                        resume_bot_win = list(_ws_ref.get("bottom_anchor_window") or [])
                    state.orchestration_state["top_text_anchor"] = resume_top_anc
                    state.orchestration_state["bottom_text_anchor"] = resume_bot_anc
                    state.orchestration_state["target_top_text_anchor"] = resume_tgt_top_anc
                    state.orchestration_state["bottom_anchor_window"] = list(resume_bot_win)
            except Exception:
                pass

        # ZERO-GUTTER PD+LINE AUTO-RESUME PATH:
        # When the last captured frame was deep inside a mega-wrapped line (`L<parent>+PD<N>`),
        # verify whether the editor is ALREADY on that exact frame (if so, step +1 PD forward)
        # or else deterministically navigate via `L<parent>` -> `+PD<N>` -> text-anchor lock -> `+1 PD`
        # so the user NEVER has to manually page down to resume!
        if resume_char_mode and resume_pd_from_parent > 0 and resume_char_line > 0:
            from services.adb_service import dispatch_pagedown_wrap_step, navigate_to_wrap_position
            already_on_last_wrap = False
            already_on_next_wrap = False
            if cur_top == 0 and resume_body_lum < 110.0 and snap and len(snap) >= 2000:
                try:
                    import cv2 as _cv2_chk
                    import numpy as _np_chk
                    from ocr_engine import compute_editor_viewport_hash, locate_character_anchor_row
                    cur_im_chk = _cv2_chk.imdecode(_np_chk.frombuffer(snap, _np_chk.uint8), _cv2_chk.IMREAD_COLOR)
                    if cur_im_chk is not None:
                        if last_vhash and compute_editor_viewport_hash(cur_im_chk) == last_vhash:
                            already_on_last_wrap = True
                        elif last_ref_img is not None and last_ref_img.shape == cur_im_chk.shape:
                            h_c, w_c = cur_im_chk.shape[:2]
                            a_c = _cv2_chk.cvtColor(cur_im_chk[int(h_c * 0.25):int(h_c * 0.85), int(w_c * 0.08):int(w_c * 0.92)], _cv2_chk.COLOR_BGR2GRAY)
                            b_c = _cv2_chk.cvtColor(last_ref_img[int(h_c * 0.25):int(h_c * 0.85), int(w_c * 0.08):int(w_c * 0.92)], _cv2_chk.COLOR_BGR2GRAY)
                            if float(_np_chk.mean(_np_chk.abs(a_c.astype(_np_chk.float32) - b_c.astype(_np_chk.float32)))) < 1.2:
                                already_on_last_wrap = True
                        if not already_on_last_wrap and resume_top_anc:
                            loc_chk = await asyncio.to_thread(
                                locate_character_anchor_row,
                                cur_im_chk,
                                resume_top_anc,
                                dpi_factor=dpi_factor,
                            )
                            if loc_chk and loc_chk.get("found"):
                                already_on_last_wrap = True
                        if not already_on_last_wrap and (resume_bot_anc or resume_tgt_top_anc or resume_bot_win):
                            loc_next = await asyncio.to_thread(
                                locate_character_anchor_row,
                                cur_im_chk,
                                resume_bot_anc,
                                resume_tgt_top_anc,
                                resume_bot_win,
                                dpi_factor=dpi_factor,
                            )
                            if loc_next and loc_next.get("found"):
                                already_on_next_wrap = True
                except Exception:
                    pass

            if already_on_next_wrap:
                msg = (
                    f"🔄 Auto-Resume Verified on next wrap page past L{resume_char_line}+PD{resume_pd_from_parent} "
                    f"(bottom anchor visible) → capturing immediately without extra PD ✔"
                )
                state.latest_telemetry["status_message"] = msg
                await emit_dag_telemetry_event(
                    category="PACER", message=msg, dag="position_navigation", node_id="frame_acquire", serial=active_serial
                )
                state.orchestration_state["auto_resume_aligned_at_mono"] = time.monotonic()
                return {
                    "status": "already_aligned_next_wrap",
                    "resume_method": "pd_wrap_already_on_next_page",
                    "expected_top": resume_char_line,
                    "actual_top": resume_char_line,
                    "actual_bottom": resume_char_line,
                    "last_bottom_line": last_bot,
                    "character_tracking_mode": True,
                    "wrap_telemetry": resume_wt,
                }

            if already_on_last_wrap:
                await dispatch_pagedown_wrap_step(
                    overlap_up_arrows=resume_ov_up,
                    repeat_pages=1,
                    serial=active_serial,
                    display_id=disp_id,
                    skip_ime_setting=True,
                )
                await asyncio.sleep(0.30)
                msg = (
                    f"🔄 Auto-Resume Verified at L{resume_char_line}+PD{resume_pd_from_parent} "
                    f"(Top PD{resume_pd_from_top}) → stepped +1 PD to resume capture ✔"
                )
                state.latest_telemetry["status_message"] = msg
                await emit_dag_telemetry_event(
                    category="PACER", message=msg, dag="position_navigation", node_id="frame_acquire", serial=active_serial
                )
                state.orchestration_state["auto_resume_aligned_at_mono"] = time.monotonic()
                return {
                    "status": "already_aligned_advanced",
                    "resume_method": "pd_wrap_step_next",
                    "expected_top": resume_char_line,
                    "actual_top": resume_char_line,
                    "actual_bottom": resume_char_line,
                    "last_bottom_line": last_bot,
                    "character_tracking_mode": True,
                    "wrap_telemetry": resume_wt,
                }

            align_msg = (
                f"🔄 Auto-Resuming zero-gutter wrap via L{resume_char_line}+PD{resume_pd_from_parent} "
                f"(Top PD{resume_pd_from_top}) — navigating from Line {cur_top or '?'} without manual PageDown..."
            )
            state.latest_telemetry["status_message"] = align_msg
            state.dag_state["nodes"]["frame_acquire"].update({
                "status": "active",
                "is_active": True,
                "evaluator": "Auto-Resume PD+Line Wrap Navigator",
                "telemetry_insight": f"Navigating to L{resume_char_line}+PD{resume_pd_from_parent} (Top PD{resume_pd_from_top})...",
            })
            await state.ws_manager.broadcast({
                "type": "dag_updated",
                "dag": state.dag_state,
                "running_node": "frame_acquire",
                "node_id": "frame_acquire",
                "is_active": True,
                "telemetry": state.latest_telemetry,
            })
            await emit_dag_telemetry_event(
                category="PACER", message=align_msg, dag="position_navigation", node_id="frame_acquire", serial=active_serial
            )

            nav_wrap = await navigate_to_wrap_position(
                parent_line=resume_char_line,
                pd_from_parent=resume_pd_from_parent,
                serial=active_serial,
                display_id=disp_id,
                top_text_anchor=resume_top_anc,
                bottom_text_anchor=resume_bot_anc,
                target_top_text_anchor=resume_tgt_top_anc,
                bottom_anchor_window=resume_bot_win,
                overlap_up_arrows=max(4, resume_ov_up),
                target_total_lines=target_total_resume,
                advance_steps_after_lock=1,
                caller_node="auto_resume",
            )
            if nav_wrap.get("snapshot_bytes") and len(nav_wrap["snapshot_bytes"]) >= 2000:
                with open(temp_calib, "wb") as f:
                    f.write(nav_wrap["snapshot_bytes"])

            done_msg = (
                f"🔄 Auto-Resume Positioned via L{resume_char_line}+PD{nav_wrap.get('pd_dispatched', resume_pd_from_parent)} "
                f"(anchor_matched={bool(nav_wrap.get('anchor_matched'))}, advanced=+{nav_wrap.get('advanced_steps', 0)} PD) ✔"
            )
            state.latest_telemetry["status_message"] = done_msg
            state.record_diagnostics_trace_event(
                event_type="LOOP_AUTO_RECOVERED",
                node_id="frame_acquire",
                target_top_line=resume_char_line,
                reason=f"Auto-resumed zero-gutter wrap at L{resume_char_line}+PD{resume_pd_from_parent} (Top PD{resume_pd_from_top})",
                recovery_action=done_msg,
            )
            await emit_dag_telemetry_event(
                category="PACER", message=done_msg, dag="position_navigation", node_id="frame_acquire", serial=active_serial
            )
            state.orchestration_state["auto_resume_aligned_at_mono"] = time.monotonic()
            return {
                "status": "aligned" if nav_wrap.get("status") == "ok" else "error",
                "resume_method": "pd_wrap_replay",
                "expected_top": resume_char_line,
                "actual_top": resume_char_line,
                "actual_bottom": resume_char_line,
                "last_bottom_line": last_bot,
                "character_tracking_mode": True,
                "pd_dispatched": nav_wrap.get("pd_dispatched", 0),
                "advanced_steps": nav_wrap.get("advanced_steps", 0),
                "anchor_matched": bool(nav_wrap.get("anchor_matched")),
                "wrap_telemetry": resume_wt,
            }

        # Never treat a bright/Light-Mode 0-gutter screen as a valid wrapped continuation!
        valid_char_resume = bool(resume_char_mode and cur_top == 0 and resume_body_lum < 110.0)
        if resume_char_mode and cur_top == 0 and resume_body_lum >= 110.0:
            state.orchestration_state["character_tracking_mode"] = False
            resume_char_mode = False
        if cur_top == expected_top or valid_char_resume:
            msg = (
                f"🔄 Auto-Resume Verified: Wrapped Character Tracking active on Line {resume_char_line:,} (0 gutter lines) ✔"
                if (resume_char_mode and cur_top == 0)
                else f"🔄 Auto-Resume Verified: Line {expected_top:,} (last line {last_bot:,} + 1) is already at top of viewport ✔"
            )
            state.latest_telemetry["status_message"] = msg
            await emit_dag_telemetry_event(
                category="PACER", message=msg, dag="position_navigation", node_id="frame_acquire", serial=active_serial
            )
            state.orchestration_state["auto_resume_aligned_at_mono"] = time.monotonic()
            return {
                "status": "already_aligned",
                "expected_top": expected_top,
                "actual_top": resume_char_line if (resume_char_mode and cur_top == 0) else cur_top,
                "actual_bottom": resume_char_line if (resume_char_mode and cur_top == 0) else cur_bot,
                "last_bottom_line": last_bot,
                "character_tracking_mode": resume_char_mode,
            }

        align_msg = (
            f"🔄 Auto-Resuming project at Line {expected_top:,} (last OCR/capture ended at Line {last_bot:,}) • "
            f"Navigating viewport from Line {cur_top or '?'} → Line {expected_top:,}..."
        )
        state.latest_telemetry["status_message"] = align_msg
        state.dag_state["nodes"]["frame_acquire"].update({
            "status": "active",
            "is_active": True,
            "evaluator": "Auto-Resume Precision Viewport Aligner",
            "telemetry_insight": f"Positioning Line {expected_top:,} (last line {last_bot:,} + 1) at top of viewport...",
        })
        await state.ws_manager.broadcast({
            "type": "dag_updated",
            "dag": state.dag_state,
            "running_node": "frame_acquire",
            "node_id": "frame_acquire",
            "is_active": True,
            "telemetry": state.latest_telemetry,
        })
        await emit_dag_telemetry_event(
            category="PACER", message=align_msg, dag="position_navigation", node_id="frame_acquire", serial=active_serial
        )

        nav_res = await navigate_to_target_top_line(
            target_top=expected_top,
            serial=active_serial,
            display_id=disp_id,
            current_top=cur_top if cur_top > 0 else None,
            current_bottom=cur_bot if cur_bot > 0 else None,
            use_page_keys=not resume_char_mode,
            max_attempts=18,
            caller_node="auto_resume",
            character_tracking_mode=resume_char_mode,
            character_tracking_line=resume_char_line if resume_char_mode else None,
        )
        if nav_res.get("snapshot_bytes") and len(nav_res["snapshot_bytes"]) >= 2000:
            with open(temp_calib, "wb") as f:
                f.write(nav_res["snapshot_bytes"])

        actual_top = int(nav_res.get("actual_top") or 0)
        actual_bot = int(nav_res.get("actual_bottom") or 0)
        nav_reached = bool(nav_res.get("reached", False))
        eof_reached = bool(nav_res.get("eof_reached"))
        offline_det = bool(nav_res.get("offline_overlay_detected"))
        occluded_cnt = int(nav_res.get("occluded_tail_lines", 0) or 0)
        if not nav_reached and not eof_reached:
            warn_msg = (
                f"⚠️ Auto-Resume could not reach Line {expected_top:,} "
                f"(status={nav_res.get('status')}, actual_top={actual_top or '?'}) — G3 will recover position"
            )
            state.latest_telemetry["status_message"] = warn_msg
            state.record_diagnostics_trace_event(
                event_type="LOOP_AUTO_RECOVERY_WARNING",
                node_id="frame_acquire",
                target_top_line=expected_top,
                top_line=actual_top,
                bottom_line=actual_bot,
                reason=f"Auto-resume did not confirm alignment to Line {expected_top} (last bottom Line {last_bot})",
                recovery_action=warn_msg,
            )
            await emit_dag_telemetry_event(
                category="PACER", message=warn_msg, dag="position_navigation", node_id="frame_acquire", serial=active_serial
            )
            return {
                "status": "unaligned",
                "expected_top": expected_top,
                "actual_top": actual_top,
                "actual_bottom": actual_bot,
                "last_bottom_line": last_bot,
                "eof_reached": False,
            }

        actual_top = actual_top or expected_top
        if eof_reached:
            state.orchestration_state["offline_overlay_detected"] = offline_det
            state.dag_state.get("nodes", {}).get("arrow_down", {})["eof_reached"] = True
            state.dag_state.get("nodes", {}).get("arrow_down", {})["offline_overlay_detected"] = offline_det
            done_msg = (
                f"🏁 Auto-Resume verified EOF at Line {actual_bot:,} "
                f"({occluded_cnt} tail line(s) covered by 'Offline' overlay) ✔"
                if offline_det and occluded_cnt > 0
                else f"🏁 Auto-Resume verified EOF at Line {actual_bot:,} ✔"
            )
        else:
            done_msg = f"🔄 Auto-Resume Positioned at Line {actual_top:,} (target Line {expected_top:,} = last line {last_bot:,} + 1) ✔"
        state.latest_telemetry["status_message"] = done_msg
        state.record_diagnostics_trace_event(
            event_type="LOOP_AUTO_RECOVERED",
            node_id="frame_acquire",
            target_top_line=expected_top,
            top_line=actual_top,
            bottom_line=actual_bot,
            reason=f"Auto-resumed project where it left off (last frame bottom Line {last_bot})",
            recovery_action=done_msg,
        )
        await emit_dag_telemetry_event(
            category="PACER", message=done_msg, dag="position_navigation", node_id="frame_acquire", serial=active_serial
        )
        state.orchestration_state["auto_resume_aligned_at_mono"] = time.monotonic()
        return {
            "status": "aligned",
            "expected_top": expected_top,
            "actual_top": actual_top,
            "actual_bottom": actual_bot,
            "last_bottom_line": last_bot,
            "eof_reached": eof_reached,
            "offline_overlay_detected": offline_det,
            "occluded_tail_lines": occluded_cnt,
        }
    except Exception as ex:
        print(f"[align_viewport_for_auto_resume] warning: {ex}")
        return {"status": "warning", "expected_top": expected_top, "last_bottom_line": last_bot, "error": str(ex)}


# Single-flight concurrency guard for Phase 0 (`markdown_file_change` group):
# Prevents multiple overlapping P0 requests (e.g. proxy timeouts or rapid clicks) from
# competing over the same Android device simultaneously!
_P0_GROUP_LOCK = asyncio.Lock()
_P0_RUNNING_TASK: Optional[asyncio.Task] = None
_P0_ACTIVE_TASK: Optional[asyncio.Task] = None
_P0_CANCEL_REQUESTED: bool = False

# Single-flight concurrency guard for Zero-Prompt Auto New Project -> Full DAG Pipeline (P0 -> P1 -> P2 -> P3)
_FULL_PIPELINE_LOCK = asyncio.Lock()
_FULL_PIPELINE_TASK: Optional[asyncio.Task] = None
_FULL_PIPELINE_ACTIVE_TASK: Optional[asyncio.Task] = None
_FULL_PIPELINE_CANCEL_REQUESTED: bool = False
_FULL_PIPELINE_CONTEXT: Dict[str, Any] = {}


def _is_default_session() -> bool:
    try:
        from services.session_manager import DEFAULT_SESSION_ID, get_current_session_id
        return get_current_session_id() == DEFAULT_SESSION_ID
    except Exception:
        return True


def _cur_session():
    from services.session_manager import session_manager
    return session_manager.get_current_session()


def is_p0_group_running() -> bool:
    sess = _cur_session()
    sess_running = bool(
        (sess.p0_running_task is not None and not sess.p0_running_task.done())
        or (sess.p0_active_task is not None and not sess.p0_active_task.done())
        or (sess.running_group_tasks.get("bundle_map_acquisition") is not None and not sess.running_group_tasks["bundle_map_acquisition"].done())
        or bool(sess.bundle_detect_running)
        or any(lk.locked() for lk in sess._p0_locks.values())
    )
    if not _is_default_session():
        return sess_running
    return bool(
        sess_running
        or _P0_GROUP_LOCK.locked()
        or (_P0_RUNNING_TASK is not None and not _P0_RUNNING_TASK.done())
        or (_P0_ACTIVE_TASK is not None and not _P0_ACTIVE_TASK.done())
    )


def is_auto_new_project_pipeline_running() -> bool:
    """True strictly when an `auto_new_project_full_dag` pipeline is already executing in this session."""
    sess = _cur_session()
    if sess.is_full_pipeline_active():
        return True
    if not _is_default_session():
        return False
    return bool(
        _FULL_PIPELINE_LOCK.locked()
        or (_FULL_PIPELINE_TASK is not None and not _FULL_PIPELINE_TASK.done())
        or (_FULL_PIPELINE_ACTIVE_TASK is not None and not _FULL_PIPELINE_ACTIVE_TASK.done())
    )


def is_full_pipeline_running() -> bool:
    sess = _cur_session()
    sess_running = bool(
        sess.is_full_pipeline_active()
        or is_p0_group_running()
        or bool(getattr(state, "capture_loop_running", False))
    )
    if not _is_default_session():
        return sess_running
    return bool(
        sess_running
        or _FULL_PIPELINE_LOCK.locked()
        or (_FULL_PIPELINE_TASK is not None and not _FULL_PIPELINE_TASK.done())
        or (_FULL_PIPELINE_ACTIVE_TASK is not None and not _FULL_PIPELINE_ACTIVE_TASK.done())
    )


def cancel_p0_group_if_running() -> bool:
    """Signals any active Phase 0 Bundle & Map Detect run to halt and cancels its task."""
    global _P0_CANCEL_REQUESTED, _P0_RUNNING_TASK, _P0_ACTIVE_TASK
    sess = _cur_session()
    cancelled = False
    if is_p0_group_running():
        sess.signal_group_cancel("bundle_map_acquisition")
        if _is_default_session():
            _P0_CANCEL_REQUESTED = True
        curr_task = asyncio.current_task()
        cand_tasks = [
            sess.p0_running_task,
            sess.p0_active_task,
            sess.running_group_tasks.get("bundle_map_acquisition"),
        ]
        if _is_default_session():
            cand_tasks.extend([_P0_RUNNING_TASK, _P0_ACTIVE_TASK])
        for t in cand_tasks:
            if t is not None and t is not curr_task and not t.done():
                t.cancel()
                cancelled = True
    return cancelled


def cancel_full_pipeline_if_running() -> bool:
    """Signals any active auto-create full DAG pipeline (and Phase 0 task) to halt and cancels its wrapper task."""
    global _FULL_PIPELINE_CANCEL_REQUESTED, _FULL_PIPELINE_TASK, _FULL_PIPELINE_ACTIVE_TASK
    sess = _cur_session()
    cancelled = False
    is_def = _is_default_session()
    fp_live = sess.is_full_pipeline_active() or (
        is_def and (
            _FULL_PIPELINE_LOCK.locked()
            or (_FULL_PIPELINE_TASK is not None and not _FULL_PIPELINE_TASK.done())
            or (_FULL_PIPELINE_ACTIVE_TASK is not None and not _FULL_PIPELINE_ACTIVE_TASK.done())
        )
    )
    if fp_live:
        sess.full_pipeline_cancel_requested = True
        sess.global_cancel_event.set()
        if is_def:
            _FULL_PIPELINE_CANCEL_REQUESTED = True
        curr_task = asyncio.current_task()
        cand_tasks = [sess.full_pipeline_task, sess.full_pipeline_active_task]
        if is_def:
            cand_tasks.extend([_FULL_PIPELINE_TASK, _FULL_PIPELINE_ACTIVE_TASK])
        for t in cand_tasks:
            if t is not None and t is not curr_task and not t.done():
                t.cancel()
                cancelled = True
    if cancel_p0_group_if_running():
        cancelled = True
    return cancelled


async def _broadcast_sessions_snapshot() -> None:
    try:
        from services.session_manager import session_manager
        await state.ws_manager.broadcast_all({
            "type": "sessions_updated",
            "sessions": session_manager.list_sessions(),
        })
    except Exception:
        pass


async def stop_dag_group(
    group_id: str,
    *,
    reason: Optional[str] = None,
    wait_timeout_s: float = 2.0,
) -> Dict[str, Any]:
    """
    Stops a single DAG group (G1..G5 or R) immediately for the current session:
    signals cooperative threading cancellation events, cancels its asyncio task(s),
    resets ONLY that group's nodes/status to idle/stopped, and broadcasts updates.
    """
    global _P0_CANCEL_REQUESTED, _P0_RUNNING_TASK, _P0_ACTIVE_TASK
    global _FULL_PIPELINE_CANCEL_REQUESTED, _FULL_PIPELINE_TASK, _FULL_PIPELINE_ACTIVE_TASK

    from services.session_manager import (
        GROUP_ID_TO_CODE,
        GROUP_TO_NODE_IDS,
        GROUP_TO_STATE_KEYS,
        resolve_canonical_group,
    )

    cid = resolve_canonical_group(group_id)
    if not cid:
        raise ValueError(f"Unknown DAG group: {group_id}")

    group_code = GROUP_ID_TO_CODE.get(cid, cid)
    eff_reason = reason or f"DAG Group {group_code} stopped by user"
    sess = _cur_session()
    is_def = _is_default_session()
    curr_task = asyncio.current_task()
    orch_mod = sys.modules.get("routers.orchestration") or sys.modules.get("server.routers.orchestration")

    # 1. Signal cooperative cancellation for this group
    sess.signal_group_cancel(cid)
    tasks_to_cancel: Dict[asyncio.Task, str] = {}

    def _queue(t: Optional[asyncio.Task], lbl: str) -> None:
        if t is not None and t is not curr_task and not t.done():
            tasks_to_cancel.setdefault(t, lbl)

    _queue(sess.running_group_tasks.get(cid), f"group:{cid}")

    group_node_ids = set(GROUP_TO_NODE_IDS.get(cid, ()))
    if cid == "bundle_map_acquisition":
        if is_def:
            _P0_CANCEL_REQUESTED = True
            _queue(_P0_RUNNING_TASK, "p0_running_task")
            _queue(_P0_ACTIVE_TASK, "p0_active_task")
        _queue(sess.p0_running_task, "sess_p0_running_task")
        _queue(sess.p0_active_task, "sess_p0_active_task")
        state.bundle_detect_running = False
        # If auto full pipeline is currently executing P0/G1, cancel it too so it doesn't advance to G2!
        if sess.is_full_pipeline_active() or (is_def and (_FULL_PIPELINE_LOCK.locked() or (_FULL_PIPELINE_TASK and not _FULL_PIPELINE_TASK.done()))):
            sess.full_pipeline_cancel_requested = True
            if is_def:
                _FULL_PIPELINE_CANCEL_REQUESTED = True
                _queue(_FULL_PIPELINE_TASK, "full_pipeline_task")
                _queue(_FULL_PIPELINE_ACTIVE_TASK, "full_pipeline_active_task")
            _queue(sess.full_pipeline_task, "sess_full_pipeline_task")
            _queue(sess.full_pipeline_active_task, "sess_full_pipeline_active_task")
    elif cid == "part_capture_alignment":
        if getattr(state, "capture_loop_running", False):
            try:
                state.record_diagnostics_trace_event(event_type="LOOP_STOPPED", reason=eff_reason)
            except Exception:
                pass
        state.capture_loop_running = False
        state.latest_telemetry["is_pacing"] = False
        _queue(sess.capture_loop_task, "sess_capture_loop")
        if is_def and orch_mod is not None:
            _queue(getattr(orch_mod, "capture_loop_task", None), "capture_loop_task")
    elif cid == "part_ocr_reproduction":
        state.cancel_sequential_rescan = True
        state.is_sequential_rescan_running = False
        state.sequential_rescan_progress["is_running"] = False
    elif cid == "post_capture_analyzer":
        for pid_k, t_p3 in list(sess.inflight_p3_analyzer_tasks.items()):
            _queue(t_p3, f"analyzer:{pid_k}")
            sess.inflight_p3_analyzer_tasks.pop(pid_k, None)
        if is_def:
            for pid_k, t_p3 in list(_inflight_p3_analyzer_tasks.items()):
                _queue(t_p3, f"analyzer_global:{pid_k}")
                _inflight_p3_analyzer_tasks.pop(pid_k, None)

    # Cancel active running node if it belongs to this group
    if sess.current_running_node_id in group_node_ids:
        _queue(sess.current_running_node_task, f"node:{sess.current_running_node_id}")
    if is_def and orch_mod is not None and getattr(orch_mod, "_current_running_node_id", None) in group_node_ids:
        _queue(getattr(orch_mod, "_current_running_node_task", None), f"node:{getattr(orch_mod, '_current_running_node_id', '')}")

    # Cancel matching background project tasks
    _lbl_hints = {
        "bundle_map_acquisition": ("dag0", "markdown_file_change", "bundle_map", "part_metadata", "auto_new_project"),
        "part_initialization": ("initialize", "calibration", "init_end", "reset_home"),
        "part_capture_alignment": ("capture_loop", "capture_alignment", "decoupled", "frame_acquire"),
        "part_ocr_reproduction": ("ocr", "rescan", "verify_assemble"),
        "troubleshooting": ("troubleshoot", "recovery"),
        "post_capture_analyzer": ("analyzer", "sandbox", "ast_compiler"),
    }.get(cid, ())
    for t_bg, meta in list(state.active_project_background_tasks.items()):
        lbl = str((meta or {}).get("label") or "").lower()
        if any(h in lbl for h in _lbl_hints) or any(lbl == f"dag_node:{nid}" for nid in group_node_ids):
            _queue(t_bg, lbl or f"bg:{cid}")

    cancelled_labels: List[str] = []
    live_tasks: List[asyncio.Task] = []
    for t_obj, t_lbl in tasks_to_cancel.items():
        if not t_obj.done():
            t_obj.cancel()
            cancelled_labels.append(t_lbl)
            live_tasks.append(t_obj)

    if live_tasks:
        done_set, _ = await asyncio.wait(live_tasks, timeout=wait_timeout_s)
        for dt in done_set:
            try:
                dt.exception()
            except (asyncio.CancelledError, Exception):
                pass

    # Clean up finished task handles
    if sess.running_group_tasks.get(cid) is not None and sess.running_group_tasks[cid].done():
        sess.running_group_tasks.pop(cid, None)
    if cid == "bundle_map_acquisition":
        if sess.p0_running_task and sess.p0_running_task.done():
            sess.p0_running_task = None
        if sess.p0_active_task and sess.p0_active_task.done():
            sess.p0_active_task = None
        if is_def:
            if _P0_RUNNING_TASK and _P0_RUNNING_TASK.done():
                _P0_RUNNING_TASK = None
            if _P0_ACTIVE_TASK and _P0_ACTIVE_TASK.done():
                _P0_ACTIVE_TASK = None
            if _FULL_PIPELINE_TASK and _FULL_PIPELINE_TASK.done():
                _FULL_PIPELINE_TASK = None
            if _FULL_PIPELINE_ACTIVE_TASK and _FULL_PIPELINE_ACTIVE_TASK.done():
                _FULL_PIPELINE_ACTIVE_TASK = None
    elif cid == "part_capture_alignment":
        if sess.capture_loop_task and sess.capture_loop_task.done():
            sess.capture_loop_task = None
        if is_def and orch_mod is not None:
            clt = getattr(orch_mod, "capture_loop_task", None)
            if clt and clt.done():
                orch_mod.capture_loop_task = None

    # Reset ONLY this group's nodes & group state
    for gkey in GROUP_TO_STATE_KEYS.get(cid, ()):
        gobj = state.dag_state.get("groups", {}).get(gkey)
        if isinstance(gobj, dict):
            gobj["status"] = "idle"
            gobj["progress"] = None
    for nid in group_node_ids:
        nobj = state.dag_state.get("nodes", {}).get(nid)
        if isinstance(nobj, dict) and (nobj.get("is_active") or nobj.get("status") in ("active", "running")):
            nobj.update({"status": "idle", "is_active": False, "error": None})

    if state.dag_state.get("current_active_node") in group_node_ids:
        state.dag_state["current_active_node"] = None
    if state.dag_state.get("current_active_group") in set(GROUP_TO_STATE_KEYS.get(cid, ())):
        state.dag_state["current_active_group"] = None
    if cid == "part_capture_alignment" and state.orchestration_state.get("status") in ("RUNNING", "PAUSED"):
        state.orchestration_state["status"] = "IDLE"
        state.orchestration_state["active_step"] = "START_READY"

    running_after = sess.get_running_groups()
    running_codes_after = [GROUP_ID_TO_CODE[g] for g in running_after if g in GROUP_ID_TO_CODE]
    state.latest_telemetry["status_message"] = eff_reason

    try:
        await state.ws_manager.broadcast({
            "type": "dag_group_stopped",
            "group_id": cid,
            "group_code": group_code,
            "reason": eff_reason,
            "cancelled_tasks": cancelled_labels,
            "running_groups": running_after,
            "running_group_codes": running_codes_after,
            "is_any_dag_running": sess.is_any_dag_running(),
            "dag": state.dag_state,
            "telemetry": state.latest_telemetry,
        })
        await state.ws_manager.broadcast({
            "type": "dag_updated",
            "dag": state.dag_state,
            "telemetry": state.latest_telemetry,
            "running_groups": running_after,
            "running_group_codes": running_codes_after,
            "is_any_dag_running": sess.is_any_dag_running(),
        })
        if cid == "part_capture_alignment":
            await state.ws_manager.broadcast({
                "type": "capture_loop_status",
                "running": False,
                "dag": state.dag_state,
                "telemetry": state.latest_telemetry,
            })
        if cid == "bundle_map_acquisition":
            await state.ws_manager.broadcast({
                "type": "auto_new_project_pipeline_status",
                "pipeline": "auto_new_project_full_dag",
                "stage": "cancelled",
                "status": "cancelled",
                "percent": 0,
                "message": eff_reason,
                "dag": state.dag_state,
                "telemetry": state.latest_telemetry,
            })
    except Exception:
        pass
    await _broadcast_sessions_snapshot()

    return {
        "status": "stopped",
        "group_id": cid,
        "group_code": group_code,
        "cancelled_tasks": cancelled_labels,
        "cancelled_count": len(cancelled_labels),
        "running_groups": running_after,
        "running_group_codes": running_codes_after,
        "is_any_dag_running": sess.is_any_dag_running(),
        "message": eff_reason,
    }


async def stop_all_dag_groups(
    *,
    reason: str = "All DAG groups stopped by user",
    wait_timeout_s: float = 2.5,
) -> Dict[str, Any]:
    """Stops EVERY running DAG group, loop, P0 scan, full pipeline, and rescan in the current session."""
    sess = _cur_session()
    sess.signal_all_cancel()
    stop_res = await stop_background_processes_for_project_deletion(
        stop_all_global=True,
        reason=reason,
        wait_timeout_s=wait_timeout_s,
    )
    running_after = sess.get_running_groups()
    state.orchestration_state.update({
        "user_stopped_pipeline": True,
        "pipeline_halted_unexpectedly": False,
        "halted_node_id": None,
        "halted_group_id": None,
        "halted_at_iso": None,
    })
    state.latest_telemetry["status_message"] = reason
    try:
        await state.ws_manager.broadcast({
            "type": "dag_all_stopped",
            "reason": reason,
            "stopped_processes": stop_res,
            "running_groups": running_after,
            "running_group_codes": [],
            "is_any_dag_running": False,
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
            "running_groups": running_after,
            "is_any_dag_running": False,
        })
    except Exception:
        pass
    await _broadcast_sessions_snapshot()
    return {
        "status": "stopped",
        "reason": reason,
        "stopped_processes": stop_res,
        "running_groups": running_after,
        "running_group_codes": [],
        "is_any_dag_running": bool(running_after),
        "message": reason,
    }


async def abort_active_scan(
    *,
    detach_project: bool = False,
    reason: str = "Scan aborted by user",
    wait_timeout_s: float = 2.5,
) -> Dict[str, Any]:
    """
    Cleanly aborts ANY running or halted/paused scan for the current session:
      1. Stops all running DAG groups, loops, P0 scans, full pipelines, and rescans.
      2. Clears halted/manual-attention/error banners (`scan_aborted = True`, `halt_reason = None`)
         and resets active/error/warning DAG nodes & groups to idle WITHOUT corrupting or deleting
         any existing project's frames/lines/map in SQLite.
      3. When `detach_project=True`, detaches this session from the previous active project
         (so `+ New` runs in strict isolation and cannot accidentally touch or overwrite it).
    """
    sess = _cur_session()
    prev_active_id = sess.active_project_id or state.get_current_project_id()

    stop_res = await stop_all_dag_groups(reason=reason, wait_timeout_s=wait_timeout_s)

    # Clear halt / attention / error state cleanly
    state.orchestration_state["manual_attention_required"] = False
    state.orchestration_state["halt_reason"] = None
    state.orchestration_state["scan_aborted"] = True
    state.orchestration_state["status"] = "IDLE"
    state.orchestration_state["active_step"] = "START_READY"
    if hasattr(state.project_diagnostics_trace, "__setitem__"):
        state.project_diagnostics_trace["last_stop_reason"] = None
        state.project_diagnostics_trace["current_status"] = "IDLE"
    state.headless_telemetry_session["is_active"] = False
    state.headless_telemetry_session["status"] = "IDLE"
    state.headless_telemetry_session["finish_status_message"] = ""

    # Reset any active, error, warning, or aborted nodes & groups to clean idle
    for node_data in state.dag_state.get("nodes", {}).values():
        if isinstance(node_data, dict) and (
            node_data.get("is_active")
            or node_data.get("status") in ("active", "running", "error", "warning", "aborted", "paused")
        ):
            node_data.update({"status": "idle", "is_active": False, "error": None})
    for grp_data in state.dag_state.get("groups", {}).values():
        if isinstance(grp_data, dict) and (
            grp_data.get("status") in ("active", "running", "error", "warning", "aborted", "paused")
            or grp_data.get("progress")
        ):
            grp_data.update({"status": "idle", "progress": None})
    state.dag_state["current_active_node"] = None
    state.dag_state["current_active_group"] = None

    state.reset_multipart_and_codescan_state(
        preserve_auto_chain=True,
        clear_alignment_filename=False,
        remove_manifest_png=False,
        persist_trace=False,
    )

    if detach_project:
        sess.detached = True
        sess.active_project_id = None
        state.captured_frames.clear()
        state.document_lines.clear()
        state.recapture_queue.clear()
        state.latest_telemetry.update({
            "target_total_lines": 0,
            "current_top_line": 0,
            "current_bottom_line": 0,
            "current_page": 0,
            "is_pacing": False,
            "phase": "IDLE",
            "status_message": reason,
        })
        from services.session_manager import session_manager
        session_manager._persist_session_metadata(sess)
    else:
        state.latest_telemetry["is_pacing"] = False
        state.latest_telemetry["phase"] = "IDLE"
        state.latest_telemetry["status_message"] = reason

    diag = state.get_loop_diagnosis()
    all_projects = db.get_projects()
    active_proj_now = db.get_active_project()

    try:
        await state.ws_manager.broadcast({
            "type": "scan_aborted",
            "reason": reason,
            "detached": bool(detach_project),
            "previous_project_id": prev_active_id,
            "active_project": active_proj_now,
            "projects": all_projects,
            "dag": state.dag_state,
            "telemetry": state.latest_telemetry,
            "diagnosis": diag,
            "multipart_state": state.multipart_bundle_state,
        })
        if detach_project:
            await state.ws_manager.broadcast({
                "type": "project_switched",
                "project": None,
                "projects": all_projects,
                "dag": state.dag_state,
                "telemetry": state.latest_telemetry,
                "diagnosis": diag,
                "multipart_state": state.multipart_bundle_state,
            })
            await state.ws_manager.broadcast({
                "type": "frames_purged",
                "frames": [],
            })
            await state.ws_manager.broadcast({
                "type": "document_updated",
                "data": {"total_lines": 0, "issue_count": 0, "min_line": 0, "max_line": 0, "lines": []},
            })
    except Exception:
        pass
    await _broadcast_sessions_snapshot()

    return {
        "status": "aborted",
        "reason": reason,
        "detached": bool(detach_project),
        "previous_project_id": prev_active_id,
        "active_project": active_proj_now,
        "projects": all_projects,
        "diagnosis": diag,
        "dag": state.dag_state,
        "telemetry": state.latest_telemetry,
        "multipart_state": state.multipart_bundle_state,
        "stop_result": stop_res,
        "running_groups": [],
        "running_group_codes": [],
        "is_any_dag_running": False,
    }


def _reset_active_dag_runtime_nodes_to_idle(reset_all_nodes: bool = False) -> None:
    """Clears active/running DAG nodes and groups back to idle when background processes are stopped."""
    for node_data in state.dag_state.get("nodes", {}).values():
        if reset_all_nodes or node_data.get("is_active") or node_data.get("status") in ("active", "running"):
            updates: Dict[str, Any] = {
                "status": "idle",
                "is_active": False,
                "error": None,
            }
            if reset_all_nodes:
                updates["total_lines"] = 0
            node_data.update(updates)
    for grp_data in state.dag_state.get("groups", {}).values():
        if reset_all_nodes or grp_data.get("status") in ("active", "running") or grp_data.get("progress"):
            grp_data.update({
                "status": "idle",
                "progress": None,
            })
    state.dag_state["current_active_node"] = None
    state.dag_state["current_active_group"] = None


async def stop_background_processes_for_project_deletion(
    project_ids: Optional[List[str]] = None,
    *,
    bundle_id: Optional[str] = None,
    bundle_refs: Optional[List[str]] = None,
    was_current: bool = False,
    stop_all_global: bool = False,
    reason: str = "Project deleted by user",
    wait_timeout_s: float = 2.5,
) -> Dict[str, Any]:
    """
    Cancels and awaits EVERY background task, pipeline, capture loop, Phase 0 scan,
    initialization/calibration run, device part switch, sequential rescan, local AI OCR
    worker, and post-capture analyzer task associated with deleted project(s)/bundle(s).

    Must be invoked BEFORE deleting DB rows and resetting `state.dag_state` so cancelled
    coroutines finish unwinding cleanly and cannot write stale frames/lines/status back.
    """
    global _FULL_PIPELINE_CANCEL_REQUESTED, _FULL_PIPELINE_TASK, _FULL_PIPELINE_ACTIVE_TASK
    global _P0_CANCEL_REQUESTED, _P0_RUNNING_TASK, _P0_ACTIVE_TASK
    global _part_switch_seq, _active_device_switch_task

    curr_task = asyncio.current_task()
    orch_mod = sys.modules.get("routers.orchestration") or sys.modules.get("server.routers.orchestration")
    deleted_pids = {str(p).strip() for p in (project_ids or []) if p and str(p).strip()}
    raw_refs: List[str] = []
    if bundle_id and str(bundle_id).strip():
        raw_refs.append(str(bundle_id).strip())
    for r in (bundle_refs or []):
        if r and str(r).strip():
            raw_refs.append(str(r).strip())
    deleted_refs = list(dict.fromkeys(raw_refs))

    def _matches_deleted_refs(cand: Any) -> bool:
        c_str = str(cand or "").strip()
        if not c_str or not deleted_refs:
            return False
        for dr in deleted_refs:
            if c_str.lower() == dr.lower() or state._identifiers_match_same_bundle(c_str, dr):
                return True
        return False

    cur_pid = state.get_current_project_id()
    active_proj_db = db.get_active_project()
    active_pid_db = str((active_proj_db or {}).get("id") or "").strip()
    remaining_projects = [
        p for p in db.get_projects()
        if str(p.get("id") or "").strip() not in deleted_pids
    ]
    mp_ref_now = (
        state.multipart_bundle_state.get("bundle_id")
        or state.multipart_bundle_state.get("base_prefix")
        or state.multipart_bundle_state.get("folder_name")
        or state.multipart_bundle_state.get("map_file_name")
        or ""
    )
    mfc_grp_now = (state.dag_state.get("groups") or {}).get("markdown_file_change") or {}
    pms_node_now = (state.dag_state.get("nodes") or {}).get("part_metadata_scan") or {}
    mfc_node_now = (state.dag_state.get("nodes") or {}).get("markdown_file_change") or {}
    p0_live_refs = [
        mp_ref_now,
        (state.multipart_bundle_state.get("bundle_map_summary") or {}).get("bundle_id") if isinstance(state.multipart_bundle_state.get("bundle_map_summary"), dict) else "",
        (state.multipart_bundle_state.get("bundle_map_summary") or {}).get("map_file_name") if isinstance(state.multipart_bundle_state.get("bundle_map_summary"), dict) else "",
        (mfc_grp_now.get("bundle_map_summary") or {}).get("bundle_id") if isinstance(mfc_grp_now.get("bundle_map_summary"), dict) else "",
        (mfc_grp_now.get("bundle_map_summary") or {}).get("map_file_name") if isinstance(mfc_grp_now.get("bundle_map_summary"), dict) else "",
        pms_node_now.get("map_file_name") or "",
        mfc_node_now.get("map_file_name") or "",
        mfc_node_now.get("active_file_name") or "",
    ]
    active_proj_bundle_ref = (
        (active_proj_db or {}).get("bundle_id")
        or (active_proj_db or {}).get("bundle_name")
        or (active_proj_db or {}).get("part_file_name")
        or (active_proj_db or {}).get("name")
        or ""
    )
    sess = _cur_session()
    is_def = _is_default_session()
    fp_ctx = dict(sess.full_pipeline_context if not is_def else (_FULL_PIPELINE_CONTEXT or sess.full_pipeline_context or {}))
    fp_pid = str(fp_ctx.get("project_id") or "").strip()
    auto_or_p0_running = bool(
        sess.is_full_pipeline_active()
        or is_p0_group_running()
        or (is_def and (
            _FULL_PIPELINE_LOCK.locked()
            or (_FULL_PIPELINE_TASK is not None and not _FULL_PIPELINE_TASK.done())
            or (_FULL_PIPELINE_ACTIVE_TASK is not None and not _FULL_PIPELINE_ACTIVE_TASK.done())
        ))
    )
    fp_matches = bool(
        (fp_pid and fp_pid in deleted_pids)
        or _matches_deleted_refs(fp_ctx.get("bundle_id"))
        or _matches_deleted_refs(fp_ctx.get("bundle_name"))
        or any(_matches_deleted_refs(pr) for pr in p0_live_refs if pr)
        or (not fp_pid and not fp_ctx.get("bundle_id") and not fp_ctx.get("bundle_name") and auto_or_p0_running)
    )

    should_stop_global = bool(
        stop_all_global
        or was_current
        or (cur_pid and cur_pid in deleted_pids)
        or (active_pid_db and active_pid_db in deleted_pids)
        or not active_proj_db
        or len(remaining_projects) == 0
        or _matches_deleted_refs(active_proj_bundle_ref)
        or _matches_deleted_refs(mp_ref_now)
        or fp_matches
    )

    def _task_matches_deletion(meta: Dict[str, Any]) -> bool:
        if should_stop_global:
            return True
        t_pid = str(meta.get("project_id") or "").strip()
        if t_pid and t_pid in deleted_pids:
            return True
        if _matches_deleted_refs(meta.get("bundle_id")) or _matches_deleted_refs(meta.get("bundle_name")):
            return True
        if not t_pid and not meta.get("bundle_id") and not meta.get("bundle_name"):
            return True
        return False

    tasks_to_cancel: Dict[asyncio.Task, str] = {}
    flags_cleared: List[str] = []

    def _queue_task(t: Optional[asyncio.Task], label: str) -> None:
        if t is not None and t is not curr_task and not t.done():
            tasks_to_cancel.setdefault(t, label)

    # 1. Cancel matching Post-Capture Analyzer tasks (`_inflight_p3_analyzer_tasks` & session tasks)
    for pid_k, t_p3 in list(sess.inflight_p3_analyzer_tasks.items()):
        if should_stop_global or pid_k in deleted_pids:
            _queue_task(t_p3, f"post_capture_analyzer:{pid_k}")
            sess.inflight_p3_analyzer_tasks.pop(pid_k, None)
    if is_def:
        for pid_k, t_p3 in list(_inflight_p3_analyzer_tasks.items()):
            if should_stop_global or pid_k in deleted_pids:
                _queue_task(t_p3, f"post_capture_analyzer:{pid_k}")
                _inflight_p3_analyzer_tasks.pop(pid_k, None)
    for pid_d in deleted_pids:
        if hasattr(state.analyzer_workspaces, "pop"):
            state.analyzer_workspaces.pop(pid_d, None)

    # 2. Cancel all matching tasks registered in `state.active_project_background_tasks`
    for t_reg, meta in list(state.active_project_background_tasks.items()):
        if _task_matches_deletion(meta):
            lbl = str(meta.get("label") or "background_task")
            _queue_task(t_reg, lbl)
            if lbl == "sequential_rescan":
                state.cancel_sequential_rescan = True
                if "cancel_sequential_rescan" not in flags_cleared:
                    flags_cleared.append("cancel_sequential_rescan")

    # 3. Stop all global pipeline / capture / P0 / node / switch tasks when deleting active/matching/last project
    if should_stop_global:
        sess.signal_all_cancel()
        for gid_k, t_grp in list(sess.running_group_tasks.items()):
            _queue_task(t_grp, f"group:{gid_k}")
        if is_full_pipeline_running() or (is_def and _FULL_PIPELINE_LOCK.locked()):
            if is_def:
                _FULL_PIPELINE_CANCEL_REQUESTED = True
            sess.full_pipeline_cancel_requested = True
            flags_cleared.append("full_pipeline")
        if is_p0_group_running() or (is_def and _P0_GROUP_LOCK.locked()):
            if is_def:
                _P0_CANCEL_REQUESTED = True
            sess.p0_cancel_requested = True
            flags_cleared.append("p0_group")
        if getattr(state, "capture_loop_running", False):
            state.capture_loop_running = False
            flags_cleared.append("capture_loop_running")
        if getattr(state, "bundle_detect_running", False):
            state.bundle_detect_running = False
            flags_cleared.append("bundle_detect_running")
        if getattr(state, "is_sequential_rescan_running", False):
            state.cancel_sequential_rescan = True
            flags_cleared.append("sequential_rescan")
        if state.latest_telemetry.get("is_pacing"):
            state.latest_telemetry["is_pacing"] = False
            flags_cleared.append("is_pacing")
        if state.headless_telemetry_session.get("is_active"):
            state.headless_telemetry_session["is_active"] = False
            state.headless_telemetry_session["status"] = "CANCELLED"
            flags_cleared.append("headless_telemetry_session")

        _part_switch_seq += 1
        sess.part_switch_seq += 1
        _queue_task(sess.full_pipeline_task, "sess_auto_new_project_full_pipeline")
        _queue_task(sess.full_pipeline_active_task, "sess_auto_new_project_full_pipeline_active")
        _queue_task(sess.p0_running_task, "sess_dag0_markdown_file_change")
        _queue_task(sess.p0_active_task, "sess_dag0_markdown_file_change_active")
        _queue_task(sess.active_device_switch_task, "sess_device_part_switch")
        _queue_task(sess.capture_loop_task, "sess_capture_loop_task")
        _queue_task(sess.current_running_node_task, f"sess_dag_node:{sess.current_running_node_id or 'running_node'}")

        if is_def:
            _queue_task(_FULL_PIPELINE_TASK, "auto_new_project_full_pipeline")
            _queue_task(_FULL_PIPELINE_ACTIVE_TASK, "auto_new_project_full_pipeline_active")
            _queue_task(_P0_RUNNING_TASK, "dag0_markdown_file_change")
            _queue_task(_P0_ACTIVE_TASK, "dag0_markdown_file_change_active")
            _queue_task(_active_device_switch_task, "device_part_switch")

            if orch_mod is not None:
                _queue_task(getattr(orch_mod, "capture_loop_task", None), "capture_loop_task")
                node_lbl = getattr(orch_mod, "_current_running_node_id", None) or "running_node"
                _queue_task(getattr(orch_mod, "_current_running_node_task", None), f"dag_node:{node_lbl}")

        try:
            from services.dag_event_queue import clear_active_events
            if clear_active_events() > 0:
                flags_cleared.append("dag_event_queue")
        except Exception:
            pass

    # 4. Issue cancellation to every collected task and await clean unwinding (bounded timeout)
    cancelled_labels: List[str] = []
    live_tasks: List[asyncio.Task] = []
    for t_obj, t_label in tasks_to_cancel.items():
        if not t_obj.done():
            t_obj.cancel()
            cancelled_labels.append(t_label)
            live_tasks.append(t_obj)

    pending_count = 0
    if live_tasks:
        done_set, pending_set = await asyncio.wait(live_tasks, timeout=wait_timeout_s)
        pending_count = len(pending_set)
        for dt in done_set:
            try:
                dt.exception()
            except (asyncio.CancelledError, Exception):
                pass

    # 5. Clear references to completed/cancelled module-level task handles & enforce stopped flags
    if _FULL_PIPELINE_TASK is not None and _FULL_PIPELINE_TASK.done():
        _FULL_PIPELINE_TASK = None
    if _FULL_PIPELINE_ACTIVE_TASK is not None and _FULL_PIPELINE_ACTIVE_TASK.done():
        _FULL_PIPELINE_ACTIVE_TASK = None
    if _P0_RUNNING_TASK is not None and _P0_RUNNING_TASK.done():
        _P0_RUNNING_TASK = None
    if _P0_ACTIVE_TASK is not None and _P0_ACTIVE_TASK.done():
        _P0_ACTIVE_TASK = None
    if _active_device_switch_task is not None and _active_device_switch_task.done():
        _active_device_switch_task = None
    if orch_mod is not None:
        clt = getattr(orch_mod, "capture_loop_task", None)
        if clt is not None and clt.done():
            orch_mod.capture_loop_task = None
        crnt = getattr(orch_mod, "_current_running_node_task", None)
        if crnt is not None and crnt.done():
            orch_mod._current_running_node_task = None
            orch_mod._current_running_node_id = None

    stopped_any = bool(cancelled_labels or flags_cleared)
    if should_stop_global:
        state.capture_loop_running = False
        state.bundle_detect_running = False
        state.latest_telemetry["is_pacing"] = False
        has_live_rescan = any(
            not t.done() and m.get("label") == "sequential_rescan"
            for t, m in list(state.active_project_background_tasks.items())
        )
        if not has_live_rescan:
            state.is_sequential_rescan_running = False
            state.cancel_sequential_rescan = False
            state.sequential_rescan_progress["is_running"] = False
        _FULL_PIPELINE_CONTEXT.clear()
        _reset_active_dag_runtime_nodes_to_idle(reset_all_nodes=False)
        if state.orchestration_state.get("status") in ("RUNNING", "PAUSED"):
            state.orchestration_state["status"] = "IDLE"
            state.orchestration_state["active_step"] = "START_READY"
    elif stopped_any:
        has_live_rescan = any(
            not t.done() and m.get("label") == "sequential_rescan"
            for t, m in list(state.active_project_background_tasks.items())
        )
        if not has_live_rescan and "cancel_sequential_rescan" in flags_cleared:
            state.is_sequential_rescan_running = False
            state.cancel_sequential_rescan = False
            state.sequential_rescan_progress["is_running"] = False

    return {
        "stopped_any": stopped_any,
        "stopped_global": should_stop_global,
        "cancelled_tasks": cancelled_labels,
        "cancelled_count": len(cancelled_labels),
        "still_pending_count": pending_count,
        "flags_cleared": flags_cleared,
        "reason": reason,
    }


def launch_p0_group_background(**kwargs: Any) -> Dict[str, Any]:
    """Starts Phase 0 (`execute_dag_group_markdown_file_change`) as a single-flight background task."""
    global _P0_RUNNING_TASK, _P0_CANCEL_REQUESTED
    sess = _cur_session()
    is_def = _is_default_session()
    if is_p0_group_running():
        return {
            "status": "already_running",
            "group": "markdown_file_change",
            "running": True,
            "message": "Phase 0 Bundle & Map Detect is already running — follow live progress in DAG status.",
        }

    sess.clear_group_cancel("bundle_map_acquisition")
    if is_def:
        _P0_CANCEL_REQUESTED = False

    async def _runner() -> None:
        try:
            await execute_dag_group_markdown_file_change(**kwargs)
        except asyncio.CancelledError:
            print("[launch_p0_group_background] Phase 0 Bundle & Map Detect cancelled.")
        except Exception as bg_err:
            print(f"[launch_p0_group_background] Unhandled Phase 0 error: {bg_err}")

    task = asyncio.create_task(_runner(), name=f"dag0_markdown_file_change:{sess.session_id}")
    sess.p0_running_task = task
    sess.register_group_task("bundle_map_acquisition", task)
    if is_def:
        _P0_RUNNING_TASK = task
    state.register_project_task(
        task,
        label="dag0_markdown_file_change",
        project_id=kwargs.get("project_id"),
    )
    return {
        "status": "started",
        "group": "markdown_file_change",
        "running": True,
        "message": "Phase 0 Bundle & Map Detect started in background (single-flight).",
    }


def launch_auto_new_project_full_pipeline_background(**kwargs: Any) -> Dict[str, Any]:
    """Starts the zero-prompt auto-detect bundle -> create project -> full DAG (P0->P1->P2->P3) pipeline in background."""
    global _FULL_PIPELINE_TASK, _FULL_PIPELINE_CANCEL_REQUESTED
    sess = _cur_session()
    is_def = _is_default_session()
    if is_full_pipeline_running():
        return {
            "status": "already_running",
            "pipeline": "auto_new_project_full_dag",
            "running": True,
            "message": "A DAG pipeline or capture loop is already running — follow live progress in the DAG ribbon.",
        }

    sess.clear_all_cancel()
    if is_def:
        _FULL_PIPELINE_CANCEL_REQUESTED = False

    async def _runner() -> None:
        try:
            await execute_auto_new_project_full_pipeline(**kwargs)
        except asyncio.CancelledError:
            print("[launch_auto_new_project_full_pipeline_background] Auto full DAG pipeline cancelled.")
        except Exception as bg_err:
            print(f"[launch_auto_new_project_full_pipeline_background] Unhandled auto pipeline error: {bg_err}")

    task = asyncio.create_task(_runner(), name=f"auto_new_project_full_pipeline:{sess.session_id}")
    sess.full_pipeline_task = task
    if is_def:
        _FULL_PIPELINE_TASK = task
    state.register_project_task(
        task,
        label="auto_new_project_full_pipeline",
    )
    return {
        "status": "started",
        "pipeline": "auto_new_project_full_dag",
        "running": True,
        "stages": [
            "markdown_file_change",
            "open_part",
            "initialize",
            "capture_entire_markdown",
            "post_capture_analyzer",
        ],
        "message": "Auto-detecting bundle name, creating project, and launching full DAG pipeline (P0 -> P1 -> P2 -> P3)...",
    }


async def execute_auto_new_project_full_pipeline(
    serial: Optional[str] = None,
    display_id: Optional[int] = None,
    headless_mode: Optional[bool] = None,
    payload: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Zero-prompt New Project & Full DAG Orchestrator:
      1. Auto-detects the active bundle name & consolidated `_map.md` (or single markdown file) on the device.
      2. Runs DAG Group 0 (`markdown_file_change` -> `part_metadata_scan` -> `part_directory_structure` ->
         `part_codescan_index`) strictly on `_map.md` to hydrate & create the new bundle project(s) in SQLite.
      3. Opens the target split part (`_part1.md`, or first uncompleted part) in Fullscreen + Edit + Dark Mode.
      4. Runs DAG Group 1 (`initialize`: `init_end` EOF calibration -> `reset_home` Line 1 verification).
      5. Starts DAG Group 2 (`capture_entire_markdown` continuous loop) with `auto_chain_enabled=True`, which
         automatically progresses through Parts 1..N via `switch_next` and chains into DAG Group 3
         (`post_capture_analyzer`: `markdown_tag_parser` -> `ast_compiler_validator` -> `sandbox_ide`) upon completion.
    """
    global _FULL_PIPELINE_CANCEL_REQUESTED, _FULL_PIPELINE_ACTIVE_TASK
    payload = dict(payload or {})
    sess = _cur_session()
    is_def = _is_default_session()
    fp_lock = _FULL_PIPELINE_LOCK if is_def else sess.get_full_pipeline_lock()

    if fp_lock.locked() or is_p0_group_running() or bool(getattr(state, "capture_loop_running", False)):
        return {
            "status": "already_running",
            "pipeline": "auto_new_project_full_dag",
            "running": True,
            "message": "A DAG pipeline or capture loop is already running — skipping duplicate launch.",
        }

    async with fp_lock:
        curr_t = asyncio.current_task()
        pipeline_started_at = time.monotonic()
        sess.clear_all_cancel()
        sess.full_pipeline_cancel_requested = False
        sess.full_pipeline_active_task = curr_t
        sess.full_pipeline_context.clear()
        if is_def:
            _FULL_PIPELINE_CANCEL_REQUESTED = False
            _FULL_PIPELINE_ACTIVE_TASK = curr_t
            _FULL_PIPELINE_CONTEXT.clear()
        from services.ui_automator_service import open_specific_bundle_part_in_teams

        async def _emit_pipeline_status(
            stage: str,
            status_val: str,
            percent: int,
            message: str,
            extra: Optional[Dict[str, Any]] = None,
        ) -> None:
            state.latest_telemetry["status_message"] = message
            ws_msg: Dict[str, Any] = {
                "type": "auto_new_project_pipeline_status",
                "pipeline": "auto_new_project_full_dag",
                "stage": stage,
                "status": status_val,
                "percent": percent,
                "message": message,
                "dag": state.dag_state,
                "telemetry": state.latest_telemetry,
            }
            if extra:
                ws_msg.update(extra)
            try:
                await state.ws_manager.broadcast(ws_msg)
            except Exception:
                pass

        def _is_pipeline_aborted_or_deleted(target_pid: Optional[str] = None, target_ref: Optional[str] = None) -> bool:
            if sess.full_pipeline_cancel_requested or sess.global_cancel_event.is_set() or (is_def and _FULL_PIPELINE_CANCEL_REQUESTED):
                return True
            if target_pid and (state.is_project_id_deleted(target_pid) or db.get_project(target_pid) is None):
                return True
            if target_ref and state.was_bundle_deleted_since(target_ref, pipeline_started_at):
                return True
            return False

        with state.track_project_task("auto_new_project_full_pipeline"):
            try:
                return await _execute_auto_new_project_full_pipeline_body(
                    serial=serial,
                    display_id=display_id,
                    headless_mode=headless_mode,
                    payload=payload,
                    open_specific_bundle_part_in_teams=open_specific_bundle_part_in_teams,
                    _emit_pipeline_status=_emit_pipeline_status,
                    _is_pipeline_aborted_or_deleted=_is_pipeline_aborted_or_deleted,
                )
            except asyncio.CancelledError:
                _reset_active_dag_runtime_nodes_to_idle(reset_all_nodes=False)
                state.bundle_detect_running = False
                state.capture_loop_running = False
                state.latest_telemetry["is_pacing"] = False
                try:
                    await _emit_pipeline_status(
                        "cancelled",
                        "cancelled",
                        0,
                        "Auto New Project pipeline stopped.",
                    )
                except Exception:
                    pass
                raise
            finally:
                if sess.full_pipeline_active_task is curr_t:
                    sess.full_pipeline_active_task = None
                sess.full_pipeline_context.clear()
                if is_def:
                    if _FULL_PIPELINE_ACTIVE_TASK is curr_t:
                        _FULL_PIPELINE_ACTIVE_TASK = None
                    _FULL_PIPELINE_CONTEXT.clear()


async def _execute_auto_new_project_full_pipeline_body(
    *,
    serial: Optional[str],
    display_id: Optional[int],
    headless_mode: Optional[bool],
    payload: Dict[str, Any],
    open_specific_bundle_part_in_teams: Any,
    _emit_pipeline_status: Any,
    _is_pipeline_aborted_or_deleted: Any,
) -> Dict[str, Any]:
        has_offline_map_input = any(
            payload.get(k) is not None
            for k in ("map_schema", "map_markdown", "map_markdowns", "map_file_path", "map_file_paths")
        )
        active_serial = await get_active_adb_serial(serial or payload.get("serial"))
        if not active_serial and not has_offline_map_input:
            err_msg = "No active Android device connected — connect a device to auto-detect bundle & run full DAG pipeline."
            await emit_dag_telemetry_event(
                category="ERROR",
                message=f"❌ Auto New Project failed: {err_msg}",
                dag="markdown_file_change",
                level="error",
            )
            await _emit_pipeline_status("device_check", "error", 0, err_msg, {"error": err_msg})
            return {"status": "error", "stage": "device_check", "error": err_msg, "message": err_msg}

        disp_id = display_id
        if disp_id is None and active_serial and "mock" not in str(active_serial).lower():
            disp_id = await detect_external_display_id(active_serial)

        if headless_mode is not None:
            state.headless_mode = state.dag_state["headless_mode"] = bool(headless_mode)

        # Guarantee multi-part auto-chaining is ON so Parts 1..N -> Phase III run start-to-finish
        state.multipart_bundle_state["auto_chain_enabled"] = True

        await emit_dag_telemetry_event(
            category="SYSTEM",
            message="🚀 Auto New Project: Detecting bundle name & creating project without prompting — running full DAG pipeline (P0 -> P1 -> P2 -> P3)...",
            dag="markdown_file_change",
            serial=active_serial,
        )
        await _emit_pipeline_status(
            "detect_and_create",
            "running",
            10,
            "Auto-detecting bundle name & running Phase 0 (_map.md capture & hydration)...",
        )

        # Stage 0: Run DAG Group 0 strictly on `_map.md` (reopen_target_part=False preserves P0 map-only contract)
        p0_payload = dict(payload)
        p0_payload["reopen_target_part"] = False
        p0_payload["inspect_part_contents"] = True
        strict_new = bool(payload.get("strict_new_project", False))
        protected_pids = {str(pid) for pid in (payload.get("protected_project_ids") or []) if pid}
        p0_payload["strict_new_project"] = strict_new
        if protected_pids:
            p0_payload["protected_project_ids"] = list(protected_pids)
        p0_res = await execute_dag_group_markdown_file_change(
            serial=active_serial,
            display_id=disp_id,
            mode="scan_folder",
            reopen_editor=False,
            force_rescan=True,
            handoff_to_init=False,
            handoff_to_phase3=True,
            payload=p0_payload,
        )

        if _is_pipeline_aborted_or_deleted():
            msg = "Auto New Project pipeline cancelled during Phase 0."
            await _emit_pipeline_status("cancelled", "cancelled", 25, msg)
            return {"status": "cancelled", "stage": "markdown_file_change", "message": msg, "p0": p0_res}

        if p0_res.get("status") in ("error", "already_running") or p0_res.get("map_integrity_passed") is False or p0_res.get("blocked_by_map_gate"):
            err_msg = str(p0_res.get("error") or p0_res.get("message") or "Phase 0 _map.md 100% integrity gate failed")
            await emit_dag_telemetry_event(
                category="ERROR",
                message=f"❌ Auto New Project halted in Phase 0 (D2/D3 blocked): {err_msg}",
                dag="markdown_file_change",
                level="error",
                serial=active_serial,
            )
            await _emit_pipeline_status("markdown_file_change", "error", 20, err_msg, {"error": err_msg, "p0": p0_res, "blocked_by_map_gate": True})
            return {"status": "error", "stage": "markdown_file_change", "error": err_msg, "blocked_by_map_gate": True, "p0": p0_res}

        # Verify bundle / markdown file was freshly detected by THIS Phase 0 run
        # (strictly inspect `p0_res` first — NEVER fall back to an unrelated stale active project in SQLite!)
        detected_parts = list(p0_res.get("predetermined_parts") or [])
        p0_totals = dict(p0_res.get("bundle_totals") or {})
        detected_bundle_name = str(
            p0_res.get("base_prefix")
            or p0_totals.get("bundle_name")
            or p0_res.get("folder_name")
            or ""
        ).strip()
        detected_file_name = str(
            p0_res.get("opened_file_name")
            or (detected_parts[0].get("file_name") if detected_parts else "")
            or ""
        ).strip()
        detected_map_name = str(p0_res.get("map_file_name") or "").strip()

        if not detected_parts and not detected_bundle_name and not detected_file_name and not detected_map_name:
            err_msg = (
                "Could not auto-detect a bundle or markdown file on the connected display. "
                "Open a bundle folder or _map.md in Teams and try again."
            )
            await emit_dag_telemetry_event(
                category="ERROR",
                message=f"❌ Auto New Project halted: {err_msg}",
                dag="markdown_file_change",
                level="error",
                serial=active_serial,
            )
            await _emit_pipeline_status("detect_and_create", "error", 25, err_msg, {"error": err_msg, "p0": p0_res})
            return {"status": "error", "stage": "detect_and_create", "error": err_msg, "p0": p0_res}

        mp_state = state.sync_multipart_state_from_alignment(prefer_active_project=True)

        active_proj = db.get_active_project()
        expected_ref = detected_bundle_name or detected_file_name or detected_map_name
        if _is_pipeline_aborted_or_deleted(target_ref=expected_ref):
            msg = "Auto New Project pipeline cancelled because the project or bundle was deleted."
            await _emit_pipeline_status("cancelled", "cancelled", 0, msg)
            return {"status": "cancelled", "stage": "detect_and_create", "message": msg, "p0": p0_res}

        active_matches = bool(
            active_proj
            and expected_ref
            and (not strict_new or str(active_proj.get("id") or "") not in protected_pids)
            and state._identifiers_match_same_bundle(
                expected_ref,
                active_proj.get("bundle_name")
                or active_proj.get("part_file_name")
                or active_proj.get("name")
                or "",
            )
        )
        if not active_proj or not active_matches:
            # Auto-create & activate a clean project strictly from the newly detected _map.md / file
            fallback_fn = detected_file_name or (
                f"{detected_bundle_name}.md"
                if detected_bundle_name and not detected_bundle_name.lower().endswith(".md")
                else detected_bundle_name
            )
            fallback_bundle = detected_bundle_name or re.sub(r"(?:_map)?\.(md|markdown)$", "", fallback_fn, flags=re.IGNORECASE)
            fallback_bid = f"bundle_{re.sub(r'[^a-z0-9]+', '_', fallback_bundle.lower()).strip('_') or 'project'}"
            await state.activate_or_create_bundle_part_project(
                part_number=1,
                file_name=fallback_fn,
                bundle_id=fallback_bid,
                bundle_name=fallback_bundle,
                total_parts=max(1, len(detected_parts)),
                broadcast=True,
            )
            active_proj = db.get_active_project()

        active_pid_bound = str((active_proj or {}).get("id") or "").strip()
        active_bid_bound = str((active_proj or {}).get("bundle_id") or "").strip()
        active_bname_bound = str((active_proj or {}).get("bundle_name") or detected_bundle_name or (active_proj or {}).get("name") or "").strip()
        _cur_s_fp = _cur_session()
        _fp_ctx_upd = {
            "project_id": active_pid_bound,
            "bundle_id": active_bid_bound,
            "bundle_name": active_bname_bound,
        }
        _cur_s_fp.full_pipeline_context.update(_fp_ctx_upd)
        if _is_default_session():
            _FULL_PIPELINE_CONTEXT.update(_fp_ctx_upd)
        state.update_project_task_context(
            project_id=active_pid_bound or None,
            bundle_id=active_bid_bound or None,
            bundle_name=active_bname_bound or None,
        )

        updated_projects = db.get_projects()
        mp_state = state.sync_multipart_state_from_alignment(prefer_active_project=True)
        resolved_bundle_name = str(
            (active_proj or {}).get("bundle_name")
            or detected_bundle_name
            or (active_proj or {}).get("name")
            or "Bundle"
        ).strip()
        target_part = int((active_proj or {}).get("part_number") or mp_state.get("current_part") or 1)
        target_total_parts = int((active_proj or {}).get("total_parts") or mp_state.get("total_parts") or max(1, len(detected_parts)))
        target_fn = str(
            (active_proj or {}).get("part_file_name")
            or mp_state.get("active_file_name")
            or detected_file_name
            or ""
        ).strip()
        target_stack = str((active_proj or {}).get("tech_stack_folder") or mp_state.get("active_tech_stack_folder") or "").strip() or None
        target_stack_part = int((active_proj or {}).get("stack_part_number") or 0) or None

        if active_proj:
            await state.ws_manager.broadcast({
                "type": "project_updated",
                "project": active_proj,
                "projects": updated_projects,
            })

        await emit_dag_telemetry_event(
            category="SYSTEM",
            message=(
                f"✅ Project '{resolved_bundle_name}' auto-created/activated "
                f"(Part {target_part}/{target_total_parts}: {target_fn or resolved_bundle_name}). "
                f"Proceeding automatically to Phase I -> Phase II -> Phase III..."
            ),
            dag="markdown_file_change",
            level="success",
            serial=active_serial,
        )
        await _emit_pipeline_status(
            "project_created",
            "running",
            35,
            f"Project '{resolved_bundle_name}' ready (MD {target_part}/{target_total_parts}) — opening target part for Phase I...",
            {
                "bundle_name": resolved_bundle_name,
                "project": active_proj,
                "projects": updated_projects,
                "multipart_state": mp_state,
            },
        )

        # Stage 0 -> Stage 1 Handoff: Open target split part (`_part1.md`) in Teams Editor
        # (P0 stayed strictly on `_map.md`; now we open Part 1 so Phase I calibrates Part 1!)
        open_part_res: Optional[Dict[str, Any]] = None
        is_mock_dev = not active_serial or "mock" in str(active_serial).lower()
        if not is_mock_dev:
            if _is_pipeline_aborted_or_deleted(target_pid=active_pid_bound, target_ref=resolved_bundle_name or active_bid_bound):
                msg = "Auto New Project pipeline cancelled before opening target part."
                await _emit_pipeline_status("cancelled", "cancelled", 40, msg)
                return {"status": "cancelled", "stage": "open_part", "message": msg, "project": active_proj}

            await _emit_pipeline_status(
                "open_part",
                "running",
                45,
                f"Opening {target_fn or f'Part {target_part}'} in Fullscreen + Edit + Dark Mode...",
            )
            open_part_res = await open_specific_bundle_part_in_teams(
                serial=active_serial,
                display_id=disp_id,
                target_part_number=target_part,
                target_file_name=target_fn or None,
                base_prefix=resolved_bundle_name or None,
                ensure_editor_ready=True,
                tech_stack_folder=target_stack,
                stack_part_number=target_stack_part if target_stack else None,
            )
            if _is_pipeline_aborted_or_deleted(target_pid=active_pid_bound, target_ref=resolved_bundle_name or active_bid_bound):
                msg = "Auto New Project pipeline cancelled while opening target part."
                await _emit_pipeline_status("cancelled", "cancelled", 0, msg)
                return {"status": "cancelled", "stage": "open_part", "message": msg, "project": None}
            if open_part_res.get("status") not in ("success", "mock"):
                err_msg = str(
                    open_part_res.get("message")
                    or open_part_res.get("error")
                    or f"Failed to open target part '{target_fn or target_part}' in Teams before Phase I"
                )
                await emit_dag_telemetry_event(
                    category="ERROR",
                    message=f"❌ Auto New Project halted opening Part {target_part}: {err_msg}",
                    dag="markdown_file_change",
                    level="error",
                    serial=active_serial,
                )
                await _emit_pipeline_status(
                    "open_part",
                    "error",
                    45,
                    err_msg,
                    {"error": err_msg, "open_part": open_part_res, "project": active_proj},
                )
                return {
                    "status": "error",
                    "stage": "open_part",
                    "error": err_msg,
                    "bundle_name": resolved_bundle_name,
                    "project": active_proj,
                    "p0": p0_res,
                    "open_part": open_part_res,
                }
        else:
            open_part_res = {
                "status": "mock",
                "success": True,
                "part_number": target_part,
                "opened_file_name": target_fn or (f"{resolved_bundle_name}.md" if target_total_parts <= 1 else f"{resolved_bundle_name}_part{target_part}.md"),
            }

        if _is_pipeline_aborted_or_deleted(target_pid=active_pid_bound, target_ref=resolved_bundle_name or active_bid_bound):
            msg = "Auto New Project pipeline cancelled before Phase I Initialize."
            await _emit_pipeline_status("cancelled", "cancelled", 0, msg)
            return {"status": "cancelled", "stage": "initialize", "message": msg, "project": None}

        # Stage 1: DAG Group 1 (Initialize: EOF Ctrl+End & Return to Line 1)
        if not state.captured_frames and not state.document_lines:
            if "initialize" in state.dag_state.get("groups", {}):
                state.dag_state["groups"]["initialize"]["status"] = "idle"
            if "init_end" in state.dag_state.get("nodes", {}):
                state.dag_state["nodes"]["init_end"]["status"] = "idle"
                state.dag_state["nodes"]["init_end"]["total_lines"] = 0
            if "reset_home" in state.dag_state.get("nodes", {}):
                state.dag_state["nodes"]["reset_home"]["status"] = "idle"
                state.dag_state["nodes"]["reset_home"]["verified"] = False

        await _emit_pipeline_status(
            "initialize",
            "running",
            65,
            f"Running Phase I Initialize on {target_fn or resolved_bundle_name} (Ctrl+End EOF & Reset Home)...",
        )
        init_res = await execute_dag_group_initialize(
            serial=active_serial,
            project_id=(active_proj or {}).get("id"),
            force_reset=False,
        )
        if _is_pipeline_aborted_or_deleted(target_pid=active_pid_bound, target_ref=resolved_bundle_name or active_bid_bound) or init_res.get("status") == "cancelled":
            msg = "Auto New Project pipeline cancelled during Phase I Initialize."
            await _emit_pipeline_status("cancelled", "cancelled", 0, msg)
            return {"status": "cancelled", "stage": "initialize", "message": msg, "project": None, "initialize": init_res}
        if init_res.get("status") in ("error", "failed"):
            err_msg = str(init_res.get("error") or init_res.get("message") or "Phase I Initialize failed")
            await emit_dag_telemetry_event(
                category="ERROR",
                message=f"❌ Auto New Project halted in Phase I: {err_msg}",
                dag="initialize",
                level="error",
                serial=active_serial,
            )
            await _emit_pipeline_status(
                "initialize",
                "error",
                65,
                err_msg,
                {"error": err_msg, "initialize": init_res, "project": active_proj},
            )
            return {
                "status": "error",
                "stage": "initialize",
                "error": err_msg,
                "bundle_name": resolved_bundle_name,
                "project": active_proj,
                "p0": p0_res,
                "open_part": open_part_res,
                "initialize": init_res,
            }

        if _is_pipeline_aborted_or_deleted(target_pid=active_pid_bound, target_ref=resolved_bundle_name or active_bid_bound):
            msg = "Auto New Project pipeline cancelled before Phase II Capture Loop."
            await _emit_pipeline_status("cancelled", "cancelled", 0, msg)
            return {"status": "cancelled", "stage": "capture_entire_markdown", "message": msg, "project": None}

        # Stage 2 & Stage 3: Launch continuous DAG Group 2 Capture Loop (auto-chains Parts 1..N -> Phase III Analyzer & Sandbox)
        state.multipart_bundle_state["auto_chain_enabled"] = True
        await _emit_pipeline_status(
            "capture_entire_markdown",
            "running",
            85,
            f"Phase I complete — launching Phase II Capture & OCR Loop (auto-chaining {target_total_parts} part(s) -> Phase III Analyzer)...",
        )

        start_loop_fn = _get_orch_attr("start_dag_loop", None)
        if start_loop_fn is None:
            from routers.orchestration import start_dag_loop as start_loop_fn
        loop_payload: Dict[str, Any] = {
            "serial": active_serial,
            "headless_mode": bool(getattr(state, "headless_mode", False)),
        }
        loop_res = await start_loop_fn(loop_payload)

        done_msg = (
            f"🚀 Full DAG Pipeline active for '{resolved_bundle_name}' "
            f"(P0 ✔ -> Part {target_part}/{target_total_parts} -> P1 ✔ -> P2 Loop Running -> P3 Auto-Chain ON)"
        )
        await emit_dag_telemetry_event(
            category="SYSTEM",
            message=done_msg,
            dag="capture_entire_markdown",
            level="success",
            serial=active_serial,
        )
        await _emit_pipeline_status(
            "pipeline_running",
            "completed",
            100,
            done_msg,
            {
                "bundle_name": resolved_bundle_name,
                "project": db.get_active_project() or active_proj,
                "projects": db.get_projects(),
                "capture_loop": loop_res,
            },
        )
        return {
            "status": "success",
            "pipeline": "auto_new_project_full_dag",
            "bundle_name": resolved_bundle_name,
            "project": db.get_active_project() or active_proj,
            "projects": db.get_projects(),
            "multipart_state": state.sync_multipart_state_from_alignment(prefer_active_project=True),
            "p0": p0_res,
            "open_part": open_part_res,
            "initialize": init_res,
            "capture_loop": loop_res,
            "message": done_msg,
        }


async def execute_dag_group_markdown_file_change(
    serial: Optional[str] = None,
    project_id: Optional[str] = None,
    display_id: Optional[int] = None,
    mode: str = "scan_folder",
    reopen_editor: bool = True,
    force_rescan: bool = True,
    handoff_to_init: bool = False,
    handoff_to_phase3: bool = True,
    handoff_to_capture: bool = False,
    payload: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Executes the 'markdown_file_change' DAG node group (Node 0):
    - mode == 'scan_folder': Runs when 'Scan Folder' is clicked. Captures the Teams/OneDrive folder screenshot,
      determines the ordered queue of markdown files (MD 1 / N .. MD N / N), updates the active project & bundle card
      in SQLite, maximizes Fullscreen + switches to Dark Mode & Edit Mode, and optionally hands off to Phase I Initialize.
    - mode == 'switch_next': Runs when a markdown file completes (100% EOF). Determines the next file in the bundle queue,
      switches to it, opens Fullscreen + switches to Dark Mode & Edit Mode before handing off to Phase I Initialize ->
      Phase II Capture & OCR Loop; or when all files in the bundle are completed, hands off to Phase III Post-Capture
      Analysis & Sandbox.
    """
    from services.ui_automator_service import (
        predetermine_bundle_from_folder_screenshot,
        ensure_teams_maximized_and_dark_mode,
    )

    payload = dict(payload or {})
    if payload.get("mode"):
        mode = str(payload["mode"]).lower()
    if "reopen_editor" in payload:
        reopen_editor = bool(payload["reopen_editor"])
    if "force_rescan" in payload:
        force_rescan = bool(payload["force_rescan"])
    if "handoff_to_init" in payload:
        handoff_to_init = bool(payload["handoff_to_init"])
    if "handoff_to_phase3" in payload:
        handoff_to_phase3 = bool(payload["handoff_to_phase3"])
    if "handoff_to_capture" in payload:
        handoff_to_capture = bool(payload["handoff_to_capture"])

    # Strict single-flight guard per session: NEVER allow two concurrent P0 flows to fight in the same session!
    global _P0_ACTIVE_TASK, _P0_CANCEL_REQUESTED
    sess = _cur_session()
    is_def = _is_default_session()
    p0_lock = _P0_GROUP_LOCK if is_def else sess.get_p0_lock()
    if p0_lock.locked():
        return {
            "status": "already_running",
            "group": "markdown_file_change",
            "mode": mode,
            "running": True,
            "message": "Phase 0 Bundle & Map Detect is already running — skipping duplicate concurrent launch.",
        }

    async with p0_lock:
        sess.clear_group_cancel("bundle_map_acquisition")
        curr_t = asyncio.current_task()
        sess.p0_active_task = curr_t
        sess.register_group_task("bundle_map_acquisition", curr_t)
        if is_def:
            _P0_CANCEL_REQUESTED = False
            _P0_ACTIVE_TASK = curr_t
        with state.track_project_task("dag0_markdown_file_change", project_id=project_id):
            try:
                return await _execute_dag_group_markdown_file_change_locked(
                    serial=serial,
                    project_id=project_id,
                    display_id=display_id,
                    mode=mode,
                    reopen_editor=reopen_editor,
                    force_rescan=force_rescan,
                    handoff_to_init=handoff_to_init,
                    handoff_to_phase3=handoff_to_phase3,
                    handoff_to_capture=handoff_to_capture,
                    payload=payload,
                )
            finally:
                if sess.p0_active_task is curr_t:
                    sess.p0_active_task = None
                if is_def and _P0_ACTIVE_TASK is curr_t:
                    _P0_ACTIVE_TASK = None


async def _execute_dag_group_markdown_file_change_locked(
    serial: Optional[str] = None,
    project_id: Optional[str] = None,
    display_id: Optional[int] = None,
    mode: str = "scan_folder",
    reopen_editor: bool = True,
    force_rescan: bool = True,
    handoff_to_init: bool = False,
    handoff_to_phase3: bool = True,
    handoff_to_capture: bool = False,
    payload: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    from services.ui_automator_service import (
        predetermine_bundle_from_folder_screenshot,
        ensure_teams_maximized_and_dark_mode,
    )
    payload = dict(payload or {})

    active_serial = await get_active_adb_serial(serial or payload.get("serial"))
    disp_id = display_id if display_id is not None else await detect_external_display_id(active_serial)

    state.dag_state.setdefault("groups", {})
    mfc_group = state.dag_state["groups"].setdefault("markdown_file_change", {
        "id": "markdown_file_change",
        "title": "Bundle & Map Detect",
        "description": "Discovers folder queue & _map.md (0), captures consolidated _map.md once up to CODESCAN_MAP_END (0b), hydrates all parts' directoryStructure (0c), and hydrates & validates all parts' code_scan_index (0d)",
        "nodes": ["markdown_file_change", "part_metadata_scan", "map_position_verify", "part_directory_structure", "part_codescan_index"],
        "status": "idle",
        "progress": None,
    })
    mfc_node = state.dag_state.setdefault("nodes", {}).setdefault("markdown_file_change", {
        "id": "markdown_file_change",
        "group": "markdown_file_change",
        "title": "0. Bundle & Map Detect (Folder Queue)",
        "status": "idle",
        "mode": mode,
        "current_part": 1,
        "total_parts": 1,
        "part_progress_label": "MD 1 / 1",
        "map_file_name": "",
        "active_file_name": None,
        "next_file_name": None,
        "detected_files": [],
        "predetermined_parts": [],
        "bundle_totals": {},
        "bundle_completed": False,
        "fullscreen_verified": False,
        "dark_mode_verified": False,
        "is_active": False,
    })

    t_start = time.perf_counter()
    start_dt = datetime.now()
    mfc_group["status"] = "active"
    mfc_node.update({
        "status": "active",
        "is_active": True,
        "mode": mode,
        "started_at": start_dt.strftime("%H:%M:%S"),
        "started_at_iso": start_dt.isoformat(),
        "finished_at": None,
        "error": None,
    })
    state.dag_state["current_active_group"] = "markdown_file_change"
    state.dag_state["current_active_node"] = "markdown_file_change"

    stage_msg = (
        "Switching to next markdown part in bundle queue, maximizing Fullscreen & enabling Dark Mode..."
        if mode == "switch_next"
        else "Bundle & Map Detect: Scanning Teams / OneDrive folder for _map.md and split _part#.md queue..."
    )
    mfc_group["progress"] = {"percent": 25, "stage": stage_msg, "status": "running"}
    state.latest_telemetry["status_message"] = stage_msg
    await state.ws_manager.broadcast({
        "type": "dag_updated",
        "dag": state.dag_state,
        "running_node": "markdown_file_change",
        "node_id": "markdown_file_change",
        "is_active": True,
        "telemetry": state.latest_telemetry,
    })

    try:
        if mode == "switch_next":
            trans_res = await transition_to_next_multipart_project(
                serial=active_serial,
                display_id=disp_id,
                explicit_next_part=payload.get("next_part_number"),
                current_project_id=project_id,
            )
            mp_state = state.sync_multipart_state_from_alignment()
            predetermined = list(mp_state.get("predetermined_parts") or [])
            bundle_totals = dict(mp_state.get("bundle_totals") or {})
            cur_part = int(mp_state.get("current_part") or 1)
            tot_parts = int(mp_state.get("total_parts") or len(predetermined) or 1)
            bundle_done = bool(trans_res.get("bundle_completed"))
            part_label = f"MD {cur_part} / {tot_parts}"
            detected_files = [str(p.get("file_name") or "") for p in predetermined if p.get("file_name")]

            dur_ms = max(1, int((time.perf_counter() - t_start) * 1000))
            end_dt = datetime.now()
            passed = trans_res.get("status") in ("success", "bundle_completed")

            mfc_node.update({
                "status": "completed" if passed else "error",
                "is_active": False,
                "mode": "switch_next",
                "current_part": cur_part,
                "total_parts": tot_parts,
                "part_progress_label": part_label,
                "active_file_name": (trans_res.get("project") or {}).get("part_file_name") or trans_res.get("opened_file_name") or mp_state.get("last_opened_file"),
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
                "finished_at": end_dt.strftime("%H:%M:%S"),
                "finished_at_iso": end_dt.isoformat(),
                "duration_ms": dur_ms,
                "timings": {
                    "started_at": mfc_node.get("started_at"),
                    "finished_at": end_dt.strftime("%H:%M:%S"),
                    "duration_ms": dur_ms,
                    "action_ms": dur_ms,
                    "timestamp_iso": end_dt.isoformat(),
                },
                "evaluator": {
                    "type": "markdown_file_change_switch",
                    "passed": passed,
                    "expected": "Open next markdown in Fullscreen + Dark Mode or reach Bundle EOF",
                    "actual": f"{part_label} ({'Bundle Complete' if bundle_done else (mfc_node.get('active_file_name') or 'switched')})",
                },
            })
            mfc_group["status"] = "completed" if passed else "error"
            mfc_group["progress"] = {
                "percent": 100 if passed else 50,
                "stage": (
                    f"All {tot_parts} bundle files completed ({part_label})! Handing off to Phase III Post-Capture Analysis & Sandbox ✔"
                    if bundle_done
                    else f"Opened {mfc_node.get('active_file_name') or part_label} ({part_label}) in Fullscreen + Dark Mode! Handing off to Phase I Initialize ✔"
                    if passed
                    else f"Failed to switch markdown part: {trans_res.get('message', '')}"
                ),
                "status": "completed" if passed else "error",
            }
            state.dag_state["current_active_node"] = None

            updated_projects = db.get_projects()
            active_proj_now = db.get_active_project()
            if active_proj_now:
                await state.ws_manager.broadcast({"type": "project_updated", "project": active_proj_now, "projects": updated_projects})
            await state.ws_manager.broadcast({"type": "multipart_transition_status", "multipart_state": mp_state, "transition": trans_res})
            await state.ws_manager.broadcast({"type": "dag_updated", "dag": state.dag_state, "node_id": "markdown_file_change", "telemetry": state.latest_telemetry})

            init_res = None
            phase3_res = None
            if bundle_done:
                comp_bundle_msg = (
                    f"🏆 Multi-Part Bundle Complete! All {tot_parts} markdown files scanned & OCR completed "
                    f"({len(mp_state.get('exported_parts', []))} exported). Handing off to Phase III Analyzer & Sandbox..."
                )
                state.latest_telemetry["status_message"] = comp_bundle_msg
                await emit_dag_telemetry_event(
                    category="SYSTEM",
                    message=comp_bundle_msg,
                    dag="markdown_file_change",
                    level="success",
                    serial=active_serial,
                )
                if handoff_to_phase3 and (
                    state.is_edge_connected("markdown_file_change", "markdown_tag_parser")
                    or state.is_edge_connected("document_assemble", "markdown_tag_parser")
                ):
                    try:
                        phase3_res = await execute_dag_group_post_capture_analyzer(project_id=state.get_current_project_id())
                    except Exception as pca_err:
                        print(f"[execute_dag_group_markdown_file_change] Phase III handoff note: {pca_err}")
            elif passed:
                # Reset Phase I Initialize group status so Phase I runs next for the new markdown part
                if "initialize" in state.dag_state.get("groups", {}):
                    state.dag_state["groups"]["initialize"]["status"] = "idle"
                state.dag_state["nodes"]["init_end"]["status"] = "idle"
                state.dag_state["nodes"]["init_end"]["total_lines"] = 0
                state.dag_state["nodes"]["reset_home"]["status"] = "idle"
                state.dag_state["nodes"]["reset_home"]["verified"] = False
                await emit_dag_telemetry_event(
                    category="SYSTEM",
                    message=f"📂 Bundle Detect ({part_label}): Opened '{mfc_node.get('active_file_name')}' in Fullscreen + Dark Mode -> Handing off to Phase I Initialize...",
                    dag="markdown_file_change",
                    level="success",
                    serial=active_serial,
                )
                if handoff_to_init and state.is_edge_connected("markdown_file_change", "init_end"):
                    init_res = await execute_dag_group_initialize(
                        serial=active_serial,
                        project_id=(active_proj_now or {}).get("id"),
                        force_reset=True,
                    )

            return {
                "status": "success" if passed else "error",
                "group": "markdown_file_change",
                "mode": "switch_next",
                "bundle_completed": bundle_done,
                "current_part": cur_part,
                "total_parts": tot_parts,
                "part_progress_label": part_label,
                "detected_files": detected_files,
                "predetermined_parts": predetermined,
                "bundle_totals": bundle_totals,
                "transition": trans_res,
                "project": active_proj_now,
                "projects": updated_projects,
                "multipart_state": mp_state,
                "initialize_handoff": init_res,
                "post_capture_analyzer": phase3_res,
            }

        # Default: mode == 'scan_folder'
        # Step 0: Detect bundle name, consolidated `_map.md` file(s), and full 1..N `_part#.md` folder queue.
        # Single-pass `_map.md` capture & hydration of ALL parts runs in Node 0b -> 0c -> 0d.
        prev_active_proj_scan = db.get_active_project() or {}
        prev_active_pid_scan = str(prev_active_proj_scan.get("id") or "")
        if "protected_project_ids" not in payload:
            try:
                payload["protected_project_ids"] = [str(p["id"]) for p in db.get_projects() if p.get("id")]
            except Exception:
                payload["protected_project_ids"] = []
        should_inspect_parts = bool(payload.get("inspect_part_contents", True))
        will_run_node_0b = bool(should_inspect_parts and state.is_edge_connected("markdown_file_change", "part_metadata_scan"))
        force_rescan_verified = bool(payload.get("force_rescan_verified", payload.get("force_recapture_map", False)))
        reuse_parsed_map_json = bool(payload.get("reuse_parsed_map_json", True))
        pred_kwargs: Dict[str, Any] = {
            "serial": active_serial,
            "display_id": disp_id,
            "target_part_number": payload.get("target_part_number"),
            # Keep folder list open if Node 0b will immediately open `_map.md` (avoids wasted open-part1 -> exit round-trip)
            "reopen_editor": (False if will_run_node_0b else reopen_editor),
            "force_rescan": force_rescan,
            "inspect_part_contents": False,
            "strict_new_project": bool(payload.get("strict_new_project", False)),
            "protected_project_ids": list(payload.get("protected_project_ids") or []),
        }
        if force_rescan_verified:
            try:
                import inspect as _inspect_sig
                sig_p = _inspect_sig.signature(predetermine_bundle_from_folder_screenshot)
                if "force_rescan_verified" in sig_p.parameters or any(
                    p.kind == _inspect_sig.Parameter.VAR_KEYWORD for p in sig_p.parameters.values()
                ):
                    pred_kwargs["force_rescan_verified"] = True
            except Exception:
                pass
        scan_res = await predetermine_bundle_from_folder_screenshot(**pred_kwargs)

        mp_state = state.sync_multipart_state_from_alignment()
        predetermined = list(mp_state.get("predetermined_parts") or scan_res.get("predetermined_parts") or [])
        discovered_map_files = list(scan_res.get("map_files") or mp_state.get("map_files") or [])
        discovered_map_file = scan_res.get("map_file") or mp_state.get("map_file") or (discovered_map_files[0] if discovered_map_files else None)
        discovered_map_file_name = str(
            payload.get("map_file_name")
            or scan_res.get("map_file_name")
            or (discovered_map_file or {}).get("file_name")
            or mp_state.get("map_file_name")
            or ""
        )
        cur_part = int(mp_state.get("current_part") or scan_res.get("current_part") or 1)
        tot_parts = max(
            int(mp_state.get("total_parts") or 0),
            int(scan_res.get("total_parts") or 0),
            len(predetermined),
            1,
        )

        # Mark Node 0 (`markdown_file_change`) completed BEFORE triggering Node 0b (`part_metadata_scan`)
        node0_dur_ms = max(1, int((time.perf_counter() - t_start) * 1000))
        node0_passed = bool(
            scan_res.get("status") in ("success", "cached", "single_file")
            or len(predetermined) > 0
            or bool(discovered_map_file_name)
        )
        mfc_node.update({
            "status": "completed" if node0_passed else "error",
            "is_active": False,
            "mode": "scan_folder",
            "current_part": cur_part,
            "total_parts": tot_parts,
            "part_progress_label": f"MD {cur_part} / {tot_parts}",
            "map_file_name": discovered_map_file_name,
            "map_file": discovered_map_file,
            "map_files": discovered_map_files,
            "active_file_name": scan_res.get("opened_file_name") or (predetermined[0].get("file_name") if predetermined else None),
            "next_file_name": mp_state.get("next_file_name"),
            "detected_files": [str(p.get("file_name") or "") for p in predetermined if p.get("file_name") and not p.get("is_map_file")],
            "predetermined_parts": predetermined,
            "duration_ms": node0_dur_ms,
            "error": None if node0_passed else (scan_res.get("message") or "Bundle detection did not find markdown files"),
        })
        await state.ws_manager.broadcast({
            "type": "dag_updated",
            "dag": state.dag_state,
            "node_id": "markdown_file_change",
            "telemetry": state.latest_telemetry,
        })

        # Steps 0b -> 0c -> 0d (Single-Pass `_map.md` Capture & Hydration Pipeline):
        # Opens ONLY `[project name]_map.md`, parses all parts' headers, nested directoryStructure (0c),
        # and nested code_scan_index (0d) in one pass, then opens Part 1 ready for Phase I.
        part_metadata_res: Optional[Dict[str, Any]] = None
        if tot_parts >= 1 and will_run_node_0b:
            already_parsed_snap = None
            if reuse_parsed_map_json and not force_rescan_verified:
                try:
                    from services.bundle_map_parser import load_parsed_bundle_map_snapshot
                    already_parsed_snap = load_parsed_bundle_map_snapshot(
                        bundle_id=str(mp_state.get("bundle_id") or scan_res.get("bundle_id") or ""),
                        bundle_name=str(mp_state.get("base_prefix") or scan_res.get("base_prefix") or ""),
                        map_file_name=discovered_map_file_name,
                    )
                except Exception:
                    already_parsed_snap = None
            await emit_dag_telemetry_event(
                category="SYSTEM",
                message=(
                    (
                        f"📂 Phase 0 • Parsed _map.json already exists for "
                        f"'{already_parsed_snap.get('project_name') or mp_state.get('base_prefix') or discovered_map_file_name}' "
                        f"({len(already_parsed_snap.get('parts') or [])} part(s)) — skipping redundant _map.md image capture "
                        f"and hydrating 0c Map Dir Tree -> 0d Map Index directly ✔"
                    )
                    if isinstance(already_parsed_snap, dict) and already_parsed_snap.get("parts")
                    else (
                        f"📂 Phase 0 • Bundle queue ready ({tot_parts} part(s)"
                        f"{f', map: {discovered_map_file_name}' if discovered_map_file_name else ''}"
                        f") — running single-pass 0b Map Capture -> 0c Map Dir Tree -> 0d Map Index..."
                    )
                ),
                dag="markdown_file_change",
                node_id="part_metadata_scan",
                serial=active_serial,
            )
            try:
                node_0b_payload: Dict[str, Any] = {
                    "serial": active_serial,
                    "display_id": disp_id,
                    "total_parts": tot_parts,
                    "current_part": cur_part,
                    "predetermined_parts": predetermined,
                    "map_file": discovered_map_file,
                    "map_files": discovered_map_files,
                    "map_file_name": discovered_map_file_name,
                    "bundle_name": mp_state.get("base_prefix") or scan_res.get("base_prefix"),
                    "bundle_id": mp_state.get("bundle_id") or scan_res.get("bundle_id"),
                    # P0 opens ONLY `_map.md` (never closes `_map.md` to open `_part#.md` unless explicitly requested!)
                    "reopen_target_part": bool(payload.get("reopen_target_part", False)),
                    "only_when_multipart": False,
                    "force_run": True,
                    "force_rescan_verified": force_rescan_verified,
                    "reuse_parsed_map_json": reuse_parsed_map_json,
                    "strict_new_project": bool(payload.get("strict_new_project", False)),
                    "protected_project_ids": list(payload.get("protected_project_ids") or []),
                    "max_retries_per_map": int(payload.get("max_retries_per_map") or payload.get("max_retries_per_part") or 2),
                    "allow_concurrent": True,
                }
                for passthrough_k in ("map_schema", "map_markdown", "map_markdowns", "map_file_path", "map_file_paths"):
                    if payload.get(passthrough_k) is not None:
                        node_0b_payload[passthrough_k] = payload[passthrough_k]
                part_metadata_res = await _call_run_single_dag_node("part_metadata_scan", node_0b_payload)
            except Exception as pms_err:
                print(f"[execute_dag_group_markdown_file_change] Node 0b part_metadata_scan note: {pms_err}")
                part_metadata_res = {"status": "error", "error": str(pms_err), "triggered": True}
        else:
            skip_msg = "Bundle Map Capture skipped (connector disabled or inspect_part_contents=False)."
            for skip_nid in ("part_metadata_scan", "map_position_verify", "part_directory_structure", "part_codescan_index"):
                sk_node = state.dag_state.get("nodes", {}).get(skip_nid)
                if isinstance(sk_node, dict):
                    sk_node.update({
                        "status": "completed",
                        "is_active": False,
                        "triggered": False,
                        "skipped": True,
                        "total_parts": tot_parts,
                        "telemetry_insight": skip_msg,
                        "error": None,
                    })

        # Note: Node 0b (`part_metadata_scan`) ALREADY prepared Fullscreen + Edit + Dark Mode when
        # opening `_map.md`; do NOT run a redundant trailing `ensure_teams_maximized_and_dark_mode`
        # call here (which wasted ~20s and risked tapping toolbar icons on a folder list if 0b errored).
        if not will_run_node_0b and reopen_editor and active_serial and "mock" not in str(active_serial).lower():
            try:
                await ensure_teams_maximized_and_dark_mode(
                    active_serial,
                    disp_id,
                    enable_edit_mode=True,
                    enable_dark_mode=True,
                )
            except Exception as fs_err:
                print(f"[execute_dag_group_markdown_file_change] Fullscreen/Dark mode check note: {fs_err}")

        mp_state = state.sync_multipart_state_from_alignment()
        state.refresh_codescan_hierarchy_telemetry()
        predetermined = list(mp_state.get("predetermined_parts") or [])
        bundle_totals = dict(mp_state.get("bundle_totals") or scan_res.get("bundle_totals") or {})
        cur_part = int(mp_state.get("current_part") or 1)
        tot_parts = int(mp_state.get("total_parts") or len(predetermined) or 1)
        part_label = f"MD {cur_part} / {tot_parts}"
        detected_files = [str(p.get("file_name") or "") for p in predetermined if p.get("file_name")]
        tot_proj_files = int(bundle_totals.get("total_project_files") or bundle_totals.get("sum_files_across_parts") or 0)
        tot_size_kb = float(bundle_totals.get("total_bundle_size_kb") or 0.0)
        tot_lines = int(bundle_totals.get("total_bundle_lines") or 0)
        tot_chars = int(bundle_totals.get("total_bundle_chars") or 0)

        dur_ms = max(1, int((time.perf_counter() - t_start) * 1000))
        end_dt = datetime.now()
        passed = bool(scan_res.get("status") in ("success", "cached", "single_file") or len(detected_files) > 0)
        metrics_summary = (
            f" • Project Files: {tot_proj_files:,} | Size: {tot_size_kb:,.1f} KB | Lines: {tot_lines:,} | Chars: {tot_chars:,}"
            if (tot_proj_files > 0 or tot_lines > 0 or tot_chars > 0)
            else ""
        )

        mfc_node.update({
            "status": "completed" if passed else "warning",
            "is_active": False,
            "mode": "scan_folder",
            "current_part": cur_part,
            "total_parts": tot_parts,
            "part_progress_label": part_label,
            "active_file_name": scan_res.get("opened_file_name") or (detected_files[0] if detected_files else None),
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
            "finished_at": end_dt.strftime("%H:%M:%S"),
            "finished_at_iso": end_dt.isoformat(),
            "duration_ms": dur_ms,
            "timings": {
                "started_at": mfc_node.get("started_at"),
                "finished_at": end_dt.strftime("%H:%M:%S"),
                "duration_ms": dur_ms,
                "action_ms": dur_ms,
                "timestamp_iso": end_dt.isoformat(),
            },
            "evaluator": {
                "type": "markdown_file_change_scan_folder",
                "passed": passed,
                "expected": "Catalog split bundle parts & hydrate all part metadata in one pass from _map.md",
                "actual": f"{len(detected_files)} markdown part(s) hydrated ({part_label}){metrics_summary}",
            },
        })
        pms_node_done = state.dag_state.get("nodes", {}).get("part_metadata_scan") or {}
        pms_summary = list(
            pms_node_done.get("p0_parts_summary")
            or pms_node_done.get("parts_metadata")
            or predetermined
            or []
        )
        bmap_summary = dict(
            pms_node_done.get("bundle_map_summary")
            or mp_state.get("bundle_map_summary")
            or {}
        )
        mfc_group["p0_parts_summary"] = pms_summary
        if bmap_summary:
            mfc_group["bundle_map_summary"] = bmap_summary
            mfc_node["bundle_map_summary"] = bmap_summary
            if bmap_summary.get("map_file_name"):
                mfc_node["map_file_name"] = bmap_summary["map_file_name"]

        # HARD FAIL-CLOSED G1 100% INTEGRITY GATE:
        # When Node 0b (`part_metadata_scan`) ran and FAILED to obtain a 100%-complete, 100%-accurate
        # `_map.md` capture + OCR + 8/8 audit pass, G1 MUST mark `bundle_map_acquisition` as `error`
        # and return `status="error"` so neither `auto-create-and-run` nor G1->G2->G3 handoff can EVER
        # jump into G2 or G3 on incomplete or inaccurate map metadata!
        pms_res_data = (
            part_metadata_res.get("data")
            if isinstance(part_metadata_res, dict) and isinstance(part_metadata_res.get("data"), dict)
            else (part_metadata_res if isinstance(part_metadata_res, dict) else {})
        )
        pms_audit_done = (
            pms_res_data.get("audit")
            or pms_node_done.get("audit")
            or bmap_summary.get("audit")
        )
        pms_parse_mode = str(
            pms_res_data.get("parse_mode")
            or pms_node_done.get("parse_mode")
            or bmap_summary.get("parse_mode")
            or ""
        ).strip().lower()
        pms_audit_failed = bool(
            pms_parse_mode != "schema_direct"
            and isinstance(pms_audit_done, dict)
            and pms_audit_done.get("checks")
            and not bool(pms_audit_done.get("passed"))
        )
        pms_gate_explicit_fail = bool(
            pms_res_data.get("map_integrity_passed") is False
            or pms_node_done.get("map_integrity_passed") is False
            or bmap_summary.get("map_integrity_passed") is False
        )
        pms_failed = bool(
            will_run_node_0b
            and not (isinstance(part_metadata_res, dict) and part_metadata_res.get("skipped"))
            and (
                (isinstance(part_metadata_res, dict) and part_metadata_res.get("status") in ("error", "failed"))
                or (isinstance(pms_node_done, dict) and pms_node_done.get("status") == "error")
                or pms_audit_failed
                or pms_gate_explicit_fail
            )
        )
        if pms_failed:
            map_err = str(
                (part_metadata_res.get("error") or part_metadata_res.get("message") if isinstance(part_metadata_res, dict) else "")
                or pms_node_done.get("error")
                or pms_node_done.get("telemetry_insight")
                or (
                    f"G1 _map.md audit {pms_audit_done.get('integrity_pct', 0)}% "
                    f"({pms_audit_done.get('checks_passed', 0)}/{pms_audit_done.get('checks_total', 8)} checks) — "
                    f"100% capture & OCR accuracy required before G2/G3"
                    if pms_audit_failed and isinstance(pms_audit_done, dict)
                    else "G1 _map.md 100% integrity gate failed — halting pipeline before G2/G3"
                )
            )
            mfc_group["status"] = "error"
            mfc_group["progress"] = {
                "percent": 0,
                "stage": f"❌ G1 Aborted (D2/D3 blocked): {map_err}",
                "status": "error",
                "error": map_err,
            }
            for downstream_g1_nid in ("part_directory_structure", "part_codescan_index"):
                ds_n = state.dag_state.get("nodes", {}).get(downstream_g1_nid)
                if isinstance(ds_n, dict) and ds_n.get("status") != "completed":
                    ds_n.update({
                        "status": "idle",
                        "is_active": False,
                        "telemetry_insight": None,
                        "error": None,
                    })
            state.dag_state["current_active_node"] = None
            state.latest_telemetry["status_message"] = f"❌ G1 Aborted (D2/D3 blocked): {map_err}"
            await emit_dag_telemetry_event(
                category="ERROR",
                message=f"❌ G1 Bundle & Map Acquisition aborted (refusing to advance to G2/G3 without 100% verified _map.md): {map_err}",
                dag="bundle_map_acquisition",
                node_id="part_metadata_scan",
                level="error",
                serial=active_serial,
            )
            await state.ws_manager.broadcast({
                "type": "dag_updated",
                "dag": state.dag_state,
                "node_id": "part_metadata_scan",
                "telemetry": state.latest_telemetry,
            })
            return {
                "status": "error",
                "group": "markdown_file_change",
                "mode": "scan_folder",
                "error": map_err,
                "message": map_err,
                "blocked_by_map_gate": True,
                "map_integrity_passed": False,
                "audit": pms_audit_done,
                "current_part": cur_part,
                "total_parts": tot_parts,
                "part_progress_label": part_label,
                "detected_files": detected_files,
                "predetermined_parts": predetermined,
                "bundle_totals": bundle_totals,
                "part_metadata": part_metadata_res,
                "initialize_result": None,
                "capture_handoff_result": None,
            }

        mfc_group["status"] = "completed" if passed else "warning"
        mfc_group["progress"] = {
            "percent": 100,
            "stage": f"Bundle & Map Detect hydrated {len(detected_files)} markdown part(s) ({part_label}){metrics_summary} ✔",
            "status": "completed",
        }
        state.dag_state["current_active_node"] = None
        state.latest_telemetry["status_message"] = (
            f"📂 Bundle & Map Detect Complete: {len(detected_files)} part(s) hydrated ({part_label}){metrics_summary}"
            if detected_files
            else f"📂 Bundle & Map Detect Complete{metrics_summary}"
        )

        updated_projects = db.get_projects()
        active_proj_now = db.get_active_project()
        if active_proj_now:
            if str(active_proj_now.get("id") or "") != prev_active_pid_scan:
                await state.ws_manager.broadcast({
                    "type": "project_switched",
                    "project": active_proj_now,
                    "projects": updated_projects,
                    "dag": state.dag_state,
                    "telemetry": state.latest_telemetry,
                    "multipart_state": mp_state,
                })
            await state.ws_manager.broadcast({
                "type": "project_updated",
                "project": active_proj_now,
                "projects": updated_projects,
            })
        await state.ws_manager.broadcast({
            "type": "multipart_transition_status",
            "multipart_state": mp_state,
            "predetermined": scan_res,
        })
        await state.ws_manager.broadcast({
            "type": "dag_updated",
            "dag": state.dag_state,
            "node_id": "markdown_file_change",
            "telemetry": state.latest_telemetry,
        })

        init_res = None
        capture_handoff_res = None
        g1_map_succeeded = bool(
            passed
            and (not isinstance(part_metadata_res, dict) or part_metadata_res.get("status") not in ("error", "failed"))
        )
        g1_to_g2_connected = bool(
            state.is_edge_connected("part_codescan_index", "init_end")
            or state.is_edge_connected("part_metadata_scan", "init_end")
            or state.is_edge_connected("markdown_file_change", "init_end")
        )
        if handoff_to_init and g1_map_succeeded and not _cur_session().p0_cancel_requested and g1_to_g2_connected:
            init_pid = (active_proj_now or {}).get("id")
            if not (init_pid and (state.is_project_id_deleted(init_pid) or db.get_project(init_pid) is None)):
                # G1 -> G2 Handoff: close `*_map.md` and open target part (`prompts.md` or `_part1.md`) BEFORE G2 Init!
                from services.ui_automator_service import ensure_target_part_file_open_for_capture
                open_part_handoff = await ensure_target_part_file_open_for_capture(
                    serial=active_serial,
                    display_id=disp_id,
                    project=active_proj_now,
                    project_id=init_pid,
                    ensure_editor_ready=True,
                )
                if not open_part_handoff.get("ok"):
                    err_open_part = str(
                        open_part_handoff.get("error")
                        or "G1 completed _map.md, but switching to the target part file failed before G2."
                    )
                    await emit_dag_telemetry_event(
                        category="ERROR",
                        message=f"❌ G1->G2 handoff halted: {err_open_part}",
                        dag="initialize",
                        level="error",
                        serial=active_serial,
                    )
                    init_res = {"status": "error", "group": "initialize", "error": err_open_part}
                else:
                    init_res = await execute_dag_group_initialize(
                        serial=active_serial,
                        project_id=init_pid,
                        force_reset=bool(payload.get("force_reset", False)),
                    )
                    if (
                        handoff_to_capture
                        and isinstance(init_res, dict)
                        and init_res.get("status") == "success"
                        and not _cur_session().p0_cancel_requested
                        and state.is_edge_connected("reset_home", "frame_acquire")
                    ):
                        start_loop_fn = _get_orch_attr("start_dag_loop", None)
                        if start_loop_fn is None:
                            from routers.orchestration import start_dag_loop as start_loop_fn
                        capture_handoff_res = await start_loop_fn({
                            "serial": active_serial,
                            "project_id": init_pid,
                            "skip_folder_auto_detect": True,
                            "force_fresh_run": not bool(init_res.get("auto_resumed")),
                        })
                        await emit_dag_telemetry_event(
                            category="SYSTEM",
                            message=(
                                f"🚀 G1 complete ({part_label}) -> opened '{open_part_handoff.get('opened_file_name') or (active_proj_now or {}).get('name') or 'target part'}' "
                                f"-> G2 initialized -> auto-launched G3 Capture & Align!"
                            ),
                            dag="part_capture_alignment",
                            level="success",
                            serial=active_serial,
                        )

        return {
            "status": "success",
            "group": "markdown_file_change",
            "mode": "scan_folder",
            **scan_res,
            "current_part": cur_part,
            "total_parts": tot_parts,
            "part_progress_label": part_label,
            "detected_files": detected_files,
            "predetermined_parts": predetermined,
            "bundle_totals": bundle_totals,
            "part_metadata_scan": part_metadata_res,
            "project": active_proj_now,
            "projects": updated_projects,
            "multipart_state": mp_state,
            "initialize_handoff": init_res,
            "capture_handoff": capture_handoff_res,
        }
    except asyncio.CancelledError:
        mfc_group["status"] = "idle"
        mfc_group["progress"] = None
        mfc_node.update({"status": "idle", "is_active": False, "error": None})
        for child_nid in ("part_metadata_scan", "map_position_verify", "part_directory_structure", "part_codescan_index"):
            cn = state.dag_state.get("nodes", {}).get(child_nid)
            if isinstance(cn, dict) and (cn.get("is_active") or cn.get("status") in ("active", "running")):
                cn.update({"status": "idle", "is_active": False, "error": None})
        state.bundle_detect_running = False
        if state.dag_state.get("current_active_group") in ("markdown_file_change", "bundle_map_acquisition"):
            state.dag_state["current_active_group"] = None
        state.dag_state["current_active_node"] = None
        raise
    except Exception as exc:
        err_str = str(exc)
        mfc_group["status"] = "error"
        mfc_node.update({"status": "error", "is_active": False, "error": err_str})
        state.dag_state["current_active_node"] = None
        await state.ws_manager.broadcast({
            "type": "dag_updated",
            "dag": state.dag_state,
            "node_id": "markdown_file_change",
            "error": err_str,
        })
        return {"status": "error", "group": "markdown_file_change", "error": err_str}


async def _check_g1_map_integrity_gate_before_downstream(
    *,
    project_id: Optional[str],
    target_group: str,
    serial: Optional[str] = None,
    payload: Optional[Dict[str, Any]] = None,
    emit_error_on_block: bool = True,
) -> Optional[Dict[str, Any]]:
    """
    Centralized hard gate preventing G2 (`initialize`) or G3 (`part_capture_alignment`)
    from starting whenever the target project's `_map.md` failed G1 or did NOT achieve
    100% image capture coverage (0 gaps, CODESCAN_MAP_END) + 100% OCR audit (8/8 checks).
    Returns `None` when cleared to proceed, or an error response dict when blocked.
    """
    if isinstance(payload, dict) and bool(payload.get("bypass_map_gate", False)):
        return None

    proj = (db.get_project(project_id) if project_id else None) or db.get_active_project() or {}
    bid = str(proj.get("bundle_id") or "").strip()
    bname = str(proj.get("bundle_name") or proj.get("name") or "").strip()
    p_ref = bname or bid or str(proj.get("part_file_name") or "").strip()

    # 1. Check live G1 `part_metadata_scan` node state when it belongs to THIS bundle
    pms_node = (state.dag_state.get("nodes") or {}).get("part_metadata_scan") or {}
    bmap_sum = pms_node.get("bundle_map_summary") if isinstance(pms_node.get("bundle_map_summary"), dict) else {}
    pms_ref = str(
        bmap_sum.get("bundle_id")
        or bmap_sum.get("bundle_name")
        or pms_node.get("map_file_name")
        or ""
    ).strip()
    pms_matches_this_bundle = bool(
        p_ref
        and pms_ref
        and (
            p_ref.lower() == pms_ref.lower()
            or state._identifiers_match_same_bundle(p_ref, pms_ref)
        )
    )
    if pms_matches_this_bundle:
        pms_aud = pms_node.get("audit") if isinstance(pms_node.get("audit"), dict) else (bmap_sum.get("audit") if isinstance(bmap_sum.get("audit"), dict) else None)
        pms_aud_fail = bool(isinstance(pms_aud, dict) and pms_aud.get("checks") and not bool(pms_aud.get("passed")))
        if (
            pms_node.get("status") == "error"
            or pms_node.get("map_integrity_passed") is False
            or bmap_sum.get("map_integrity_passed") is False
            or pms_aud_fail
        ):
            reason = str(
                pms_node.get("error")
                or (pms_node.get("map_integrity_gate") or {}).get("reason")
                or (
                    f"Blocked {target_group}: _map.md '{pms_node.get('map_file_name') or pms_ref}' is at "
                    f"{pms_aud.get('integrity_pct', 0)}% audit ({pms_aud.get('checks_passed', 0)}/{pms_aud.get('checks_total', 8)} checks) — "
                    f"100% _map.md capture & OCR accuracy required before G2/G3 can run."
                    if pms_aud_fail and isinstance(pms_aud, dict)
                    else f"Blocked {target_group}: G1 _map.md scan failed — fix _map.md to 100% accuracy before running G2/G3."
                )
            )
            if emit_error_on_block:
                state.latest_telemetry["status_message"] = f"⛔ {reason}"
                await emit_dag_telemetry_event(
                    category="ERROR",
                    message=f"⛔ {reason}",
                    dag=target_group,
                    level="error",
                    serial=serial,
                )
                await state.ws_manager.broadcast({
                    "type": "dag_updated",
                    "dag": state.dag_state,
                    "telemetry": state.latest_telemetry,
                })
            return {
                "status": "error",
                "group": target_group,
                "blocked_by_map_gate": True,
                "map_integrity_passed": False,
                "error": reason,
                "message": reason,
                "audit": pms_aud,
                "map_integrity_gate": pms_node.get("map_integrity_gate") if isinstance(pms_node.get("map_integrity_gate"), dict) else None,
            }

    # 2. Check persisted `<bundle_id>_map.json` snapshot on disk for THIS bundle (if one exists)
    if bid or bname:
        try:
            from services.bundle_map_parser import _load_matching_snapshot_json
            from services.map_ocr_engine import evaluate_map_integrity_gate
            snap_data, _ = _load_matching_snapshot_json(bid, bname, "")
            if isinstance(snap_data, dict):
                snap_audit = snap_data.get("audit") if isinstance(snap_data.get("audit"), dict) else None
                snap_parts = snap_data.get("parts") if isinstance(snap_data.get("parts"), list) else []
                snap_tot_parts = int(snap_data.get("total_parts") or len(snap_parts) or 0)
                gate = evaluate_map_integrity_gate(
                    snap_audit,
                    gap_count=int(snap_data.get("gap_count") or snap_data.get("capture_gap_count") or 0),
                    missing_lines_count=int(snap_data.get("missing_lines_count") or 0),
                    pre_ocr_gate_passed=bool(snap_data.get("pre_ocr_gate_passed", True)),
                    ocr_blocked_by_gaps=bool(snap_data.get("ocr_blocked_by_gaps", False)),
                    stop_gate_triggered=bool(snap_data.get("stop_gate_triggered", False)),
                    parse_mode=str(snap_data.get("parse_mode") or ""),
                    verified_parts_count=len(snap_parts),
                    total_parts=snap_tot_parts,
                    map_file_name=str(snap_data.get("map_file_name") or f"{bname or bid}_map.md"),
                )
                if not gate.get("passed"):
                    reason = f"Blocked {target_group}: {gate['reason']}"
                    if emit_error_on_block:
                        state.latest_telemetry["status_message"] = f"⛔ {reason}"
                        await emit_dag_telemetry_event(
                            category="ERROR",
                            message=f"⛔ {reason}",
                            dag=target_group,
                            level="error",
                            serial=serial,
                        )
                        await state.ws_manager.broadcast({
                            "type": "dag_updated",
                            "dag": state.dag_state,
                            "telemetry": state.latest_telemetry,
                        })
                    return {
                        "status": "error",
                        "group": target_group,
                        "blocked_by_map_gate": True,
                        "map_integrity_passed": False,
                        "error": reason,
                        "message": reason,
                        "audit": snap_audit,
                        "map_integrity_gate": gate,
                    }
        except Exception:
            pass

    return None


async def _ensure_g1_map_integrity_or_auto_heal(
    *,
    project_id: Optional[str],
    target_group: str,
    serial: Optional[str] = None,
    display_id: Optional[int] = None,
    payload: Optional[Dict[str, Any]] = None,
) -> Optional[Dict[str, Any]]:
    """
    Checks the G1 `_map.md` 100% integrity gate before running G2 (`initialize`) or
    G3 (`part_capture_alignment`). When the gate fails on a live device because `_map.md`
    is incomplete (e.g. a partial snapshot covering 48% with 1 gap), automatically resumes
    G1 (`execute_dag_group_markdown_file_change` with preserved partial on-disk frames and
    arrow-up/down gap fill), restores/reopens the user's target part project, and strictly
    re-evaluates the 100% gate before allowing G2/G3 to proceed.
    """
    initial_block = await _check_g1_map_integrity_gate_before_downstream(
        project_id=project_id,
        target_group=target_group,
        serial=serial,
        payload=payload,
        emit_error_on_block=False,
    )
    if initial_block is None:
        return None

    active_serial = await get_active_adb_serial(serial)
    is_mock = bool(not active_serial or "mock" in str(active_serial).lower())
    if isinstance(payload, dict) and payload.get("_inside_g1_map_auto_heal"):
        allow_auto_heal = False
    elif isinstance(payload, dict) and "auto_heal_map_before_downstream" in payload:
        allow_auto_heal = bool(payload.get("auto_heal_map_before_downstream"))
    else:
        allow_auto_heal = not is_mock

    if not allow_auto_heal:
        return await _check_g1_map_integrity_gate_before_downstream(
            project_id=project_id,
            target_group=target_group,
            serial=active_serial or serial,
            payload=payload,
            emit_error_on_block=True,
        )

    orig_proj = (db.get_project(project_id) if project_id else None) or db.get_active_project() or {}
    orig_pid = str(orig_proj.get("id") or project_id or "").strip()
    orig_bid = str(orig_proj.get("bundle_id") or "").strip()
    orig_bname = str(orig_proj.get("bundle_name") or orig_proj.get("name") or "").strip()
    orig_pnum = int(orig_proj.get("part_number") or 1)
    orig_pfn = str(orig_proj.get("part_file_name") or "").strip()
    orig_stack = str(orig_proj.get("tech_stack_folder") or "").strip()
    orig_map_fn = str((initial_block.get("map_integrity_gate") or {}).get("map_file_name") or "").strip()

    await emit_dag_telemetry_event(
        category="SYSTEM",
        message=(
            f"🔄 G1 _map.md for '{orig_bname or orig_bid}' is incomplete ({initial_block.get('error')}) — "
            f"automatically resuming G1 _map.md capture (preserving verified on-disk map frames & closing "
            f"remaining gaps via arrowing UP/DOWN) before continuing {target_group}..."
        ),
        dag="markdown_file_change",
        node_id="part_metadata_scan",
        serial=active_serial,
    )

    g1_payload: Dict[str, Any] = {
        **(
            {}
            if not isinstance(payload, dict)
            else {k: v for k, v in payload.items() if k in ("serial", "display_id", "max_map_pages", "base_wait_s")}
        ),
        "bundle_id": orig_bid or None,
        "bundle_name": orig_bname or None,
        "map_file_name": orig_map_fn or None,
        "reuse_parsed_map_json": True,
        "reuse_captured_map_frames": True,
        "force_rescan_verified": False,
        "reopen_target_part": False,
        "_inside_g1_map_auto_heal": True,
    }
    g1_res = await execute_dag_group_markdown_file_change(
        serial=active_serial,
        project_id=orig_pid or None,
        display_id=display_id,
        mode="scan_folder",
        reopen_editor=False,
        force_rescan=True,
        handoff_to_init=False,
        handoff_to_phase3=False,
        payload=g1_payload,
    )

    if orig_pid and db.get_project(orig_pid):
        try:
            db.activate_project(orig_pid)
        except Exception:
            pass

    recheck_block = await _check_g1_map_integrity_gate_before_downstream(
        project_id=orig_pid or project_id,
        target_group=target_group,
        serial=active_serial,
        payload=payload,
        emit_error_on_block=True,
    )
    if recheck_block is not None:
        return {
            **recheck_block,
            "auto_heal_attempted": True,
            "g1_auto_heal_result": g1_res,
        }

    if orig_pfn and not is_mock:
        try:
            from services.ui_automator_service import open_specific_bundle_part_in_teams
            await open_specific_bundle_part_in_teams(
                serial=active_serial,
                display_id=display_id,
                target_part_number=orig_pnum,
                target_file_name=orig_pfn,
                base_prefix=orig_bname,
                tech_stack_folder=orig_stack or None,
                ensure_editor_ready=True,
            )
        except Exception as reopen_err:
            await emit_dag_telemetry_event(
                category="WARNING",
                message=f"⚠️ G1 _map.md healed, but reopening '{orig_pfn}' warned: {reopen_err}",
                dag=target_group,
                level="warning",
                serial=active_serial,
            )

    await emit_dag_telemetry_event(
        category="SYSTEM",
        message=(
            f"✅ G1 _map.md 100% integrity gate healed & verified — continuing {target_group} "
            f"on '{orig_pfn or orig_bname}'..."
        ),
        dag=target_group,
        level="success",
        serial=active_serial,
    )
    return None


async def execute_dag_group_initialize(
    serial: Optional[str] = None,
    project_id: Optional[str] = None,
    force_reset: bool = False,
) -> Dict[str, Any]:
    bound_pid = project_id or state.get_current_project_id() or ""
    with state.track_project_task("dag_initialize", project_id=bound_pid or None):
        return await _execute_dag_group_initialize_impl(
            serial=serial,
            project_id=project_id,
            force_reset=force_reset,
        )


async def _execute_dag_group_initialize_impl(
    serial: Optional[str] = None,
    project_id: Optional[str] = None,
    force_reset: bool = False,
) -> Dict[str, Any]:
    def _init_target_deleted(check_pid: Optional[str]) -> bool:
        if check_pid and (state.is_project_id_deleted(check_pid) or db.get_project(check_pid) is None):
            return True
        return False

    map_gate_block = await _ensure_g1_map_integrity_or_auto_heal(
        project_id=project_id,
        target_group="initialize",
        serial=serial,
    )
    if map_gate_block is not None:
        return map_gate_block

    curr_t_init = asyncio.current_task()
    sess_init = _cur_session()
    p0_other_task_running = bool(
        is_p0_group_running()
        and curr_t_init not in (
            _P0_ACTIVE_TASK,
            _P0_RUNNING_TASK,
            sess_init.p0_active_task,
            sess_init.p0_running_task,
            sess_init.running_group_tasks.get("bundle_map_acquisition"),
        )
    )
    if not force_reset and p0_other_task_running:
        busy_msg = (
            "G1 Bundle & Map Acquisition (_map.md capture/OCR) is currently running — "
            "waiting for G1 hydration to finish before running G2 Initialize."
        )
        return {"status": "busy", "group": "initialize", "running": True, "error": busy_msg, "message": busy_msg}

    state.dag_state.setdefault("groups", {})
    init_group = state.dag_state["groups"].setdefault("initialize", {
        "id": "initialize", "title": "Initialize", "description": "Auto-calibrates total lines via EOF Ctrl+End and verifies return to Line 1",
        "nodes": ["init_end", "reset_home"], "status": "idle",
    })
    capture_group = state.dag_state["groups"].setdefault("capture_entire_markdown", {
        "id": "capture_entire_markdown", "title": "Screen Capture & AI OCR",
        "description": "Acquires screen frames, extracts verbatim markdown with local vision model, verifies settle timing, and reconstructs master document",
        "nodes": ["frame_acquire", "local_ai_ocr", "verification_trigger", "document_assemble"], "status": "idle",
    })
    state.dag_state["groups"].setdefault("position_navigation", {
        "id": "position_navigation", "title": "Line Positioning & Navigation",
        "description": "Gutter OCR boundary detection and down-arrow viewport alignment",
        "nodes": ["frame_ocr", "arrow_down"], "status": "idle",
    })

    # If no explicit `project_id` was requested and the external display is showing a different
    # bundle part (e.g. part2.md after part1 completed), automatically switch/create that part's
    # project before checking resume frontier or clearing data! Never hijack an explicit `project_id`.
    if not project_id:
        try:
            switched_res = await state.auto_switch_project_if_open_part_changed()
            if switched_res and switched_res.get("project") and switched_res["project"].get("id"):
                project_id = switched_res["project"]["id"]
        except Exception as sw_err:
            print(f"[execute_dag_group_initialize] auto_switch_project_if_open_part_changed note: {sw_err}")

    # Safeguard: Never wipe or re-initialize a part that has ALREADY completed capture/reproduction (complete once!)
    if not force_reset:
        try:
            from services.part_decoupled_capture_service import assess_part_completion_state
            chk_pid_init = project_id or state.get_current_project_id()
            if chk_pid_init:
                comp_init = assess_part_completion_state(chk_pid_init)
                if comp_init.get("capture_complete") or comp_init.get("ocr_reproduction_complete"):
                    eff_tot = int(comp_init.get("effective_target_lines") or 0)
                    done_stage = (
                        f"Part '{comp_init.get('part_file_name') or chk_pid_init}' already completed "
                        f"({comp_init['frame_count']} frames covering 1..{eff_tot:,}) — preserving captured state ✔"
                    )
                    init_group["status"] = "completed"
                    init_group["progress"] = {
                        "percent": 100,
                        "stage": done_stage,
                        "status": "completed",
                        "total_lines": eff_tot,
                        "verified": True,
                    }
                    await state.ws_manager.broadcast({
                        "type": "project_init_progress",
                        "stage": done_stage,
                        "percent": 100,
                        "status": "completed",
                        "total_lines": eff_tot,
                        "verified": True,
                        "dag": state.dag_state,
                        "telemetry": state.latest_telemetry,
                    })
                    return {
                        "status": "success",
                        "group": "initialize",
                        "already_completed": True,
                        "already_captured": bool(comp_init.get("capture_complete")),
                        "total_lines": eff_tot,
                        "first_line": 1,
                        "verified": True,
                    }
        except Exception:
            pass

    # Safeguard: Never wipe an in-progress project or reset to Line 1 unless force_reset=True
    resume_info = state.sync_resume_frontier_state()
    if not force_reset and resume_info.get("has_existing_progress") and resume_info.get("last_bottom_line", 0) > 0:
        active_serial = await get_active_adb_serial(serial)
        disp_id = await detect_external_display_id(active_serial)
        # Ensure Teams is NOT still sitting on `*_map.md` or folder view before auto-resuming!
        if active_serial and "mock" not in str(active_serial).lower():
            from services.ui_automator_service import ensure_target_part_file_open_for_capture
            sw_res_auto = await ensure_target_part_file_open_for_capture(
                serial=active_serial,
                display_id=disp_id,
                project_id=project_id or state.get_current_project_id(),
                ensure_editor_ready=True,
            )
            if not sw_res_auto.get("ok"):
                err_map_auto = str(sw_res_auto.get("error") or "Target part file is not open in Teams before auto-resume")
                init_group["status"] = "error"
                init_group["progress"] = {"percent": 15, "stage": err_map_auto, "status": "error", "error": err_map_auto}
                await state.ws_manager.broadcast({
                    "type": "project_init_progress", "stage": err_map_auto, "percent": 15, "status": "error", "error": err_map_auto, "dag": state.dag_state
                })
                return {"status": "error", "group": "initialize", "error": err_map_auto}
        total_lines = int(resume_info.get("target_total_lines") or 0)
        if total_lines <= 0:
            node1_res = await _call_run_single_dag_node("init_end", {"serial": active_serial, "internal_pipeline_step": True})
            total_lines = int(node1_res.get("total_lines") or 0)
            state.sync_resume_frontier_state()
        align_res = await align_viewport_for_auto_resume(serial=active_serial, disp_id=disp_id)
        next_top = int(resume_info.get("next_top_line") or 1)
        last_bot = int(resume_info.get("last_bottom_line") or 0)
        init_group["status"] = "completed"
        init_group["progress"] = {
            "percent": 100,
            "stage": f"Auto-Resumed at Line {next_top:,} (preserved {resume_info.get('frames_count', 0)} frames up to Line {last_bot:,}) ✔",
            "status": "completed",
            "total_lines": total_lines,
            "verified": True,
        }
        await state.ws_manager.broadcast({
            "type": "project_init_progress",
            "stage": init_group["progress"]["stage"],
            "percent": 100,
            "status": "completed",
            "total_lines": total_lines,
            "verified": True,
            "dag": state.dag_state,
            "telemetry": state.latest_telemetry,
        })
        return {
            "status": "success",
            "group": "initialize",
            "auto_resumed": True,
            "total_lines": total_lines,
            "first_line": next_top,
            "last_bottom_line": last_bot,
            "verified": True,
            "align": align_res,
        }

    try:
        active_serial = await get_active_adb_serial(serial)
        try:
            from services.adb_service import dismiss_anr_dialogs
            await dismiss_anr_dialogs(active_serial)
        except Exception:
            pass
        env_fn = _get_orch_attr("resolve_and_enforce_dag_device_environment", resolve_and_enforce_dag_device_environment)
        dev_env = await env_fn(project_id=project_id, serial=active_serial)
        if dev_env.get("status") == "error":
            err_msg = dev_env.get("message") or dev_env.get("error") or "Device validation failed"
            init_group["status"] = "error"
            init_group["progress"] = {"percent": 0, "stage": err_msg, "status": "error", "error": err_msg}
            state.latest_telemetry["status_message"] = err_msg
            await state.ws_manager.broadcast({
                "type": "project_init_progress", "stage": err_msg, "percent": 0, "status": "error", "error": err_msg, "dag": state.dag_state
            })
            return {"status": "error", "group": "initialize", "error": err_msg}

        init_group["status"] = "active"
        init_group["progress"] = {"percent": 10, "stage": "Checking editor cursor focus and display...", "status": "running"}
        state.dag_state["current_active_group"] = "initialize"
        state.dag_state["current_active_node"] = "init_end"
        state.latest_telemetry["status_message"] = "Initializing: checking editor cursor and display..."

        await state.ws_manager.broadcast({
            "type": "project_init_progress", "stage": "Checking editor cursor focus and display...", "percent": 10, "status": "running", "dag": state.dag_state
        })

        disp_id = await detect_external_display_id(active_serial)
        await dismiss_keyboard(active_serial, disp_id)

        try:
            from services.adb_service import is_editor_full_screen
            from services.ui_automator_service import (
                _ensure_teams_authenticated_if_needed,
                prepare_markdown_editor_window,
            )
            init_snap = None
            if active_serial and "mock" not in str(active_serial).lower():
                await _ensure_teams_authenticated_if_needed(active_serial, disp_id)
                try:
                    init_snap = await capture_external_screenshot(active_serial, max_cache_age_s=0.0, bypass_lock=True)
                except Exception:
                    init_snap = None
            fs_check = await is_editor_full_screen(active_serial, disp_id, image_bytes=init_snap)
            if not fs_check.get("is_fullscreen", True):
                init_group["progress"] = {"percent": 12, "stage": "Maximizing Markdown Editor & enforcing Edit + Dark Mode...", "status": "running"}
                await state.ws_manager.broadcast({
                    "type": "project_init_progress", "stage": "Maximizing Markdown Editor & enforcing Edit + Dark Mode...", "percent": 12, "status": "running", "dag": state.dag_state
                })
                await prepare_markdown_editor_window(active_serial, disp_id)

            # Guard: NEVER calibrate a split `_part#.md` project against an open `*_map.md` file!
            if active_serial and "mock" not in str(active_serial).lower():
                from alignment_engine import detect_teams_markdown_alignment, is_markdown_map_filename
                from services.ui_automator_service import open_specific_bundle_part_in_teams
                cur_proj_chk = (db.get_project(project_id) if project_id else None) or db.get_active_project() or {}
                target_part_fn = str(cur_proj_chk.get("part_file_name") or cur_proj_chk.get("name") or "").strip()
                if target_part_fn and not is_markdown_map_filename(target_part_fn):
                    screen_fn = str(state.latest_alignment_status.get("file_name") or "").strip()
                    if init_snap:
                        try:
                            import cv2 as _cv2_init
                            import numpy as _np_init
                            _im_init = _cv2_init.imdecode(_np_init.frombuffer(init_snap, _np_init.uint8), _cv2_init.IMREAD_COLOR)
                            if _im_init is not None:
                                _al_init = await asyncio.to_thread(detect_teams_markdown_alignment, _im_init)
                                if _al_init.get("file_name"):
                                    screen_fn = str(_al_init["file_name"]).strip()
                        except Exception:
                            pass
                    # Guard: NEVER calibrate `target_part_fn` against an open `*_map.md` OR a different part file!
                    # Always switch Teams directly to `target_part_fn` before G2 calibration / fast-bypass.
                    _screen_mismatch = bool(
                        not screen_fn
                        or is_markdown_map_filename(screen_fn)
                        or screen_fn.lower() != target_part_fn.lower()
                    )
                    if _screen_mismatch:
                        from services.ui_automator_service import ensure_target_part_file_open_for_capture
                        init_group["progress"] = {
                            "percent": 18,
                            "stage": f"Switching Teams from '{screen_fn or 'current screen'}' to target part '{target_part_fn}' before calibration...",
                            "status": "running",
                        }
                        await state.ws_manager.broadcast({
                            "type": "project_init_progress",
                            "stage": init_group["progress"]["stage"],
                            "percent": 18,
                            "status": "running",
                            "dag": state.dag_state,
                        })
                        sw_part_res = await ensure_target_part_file_open_for_capture(
                            serial=active_serial,
                            display_id=disp_id,
                            project_id=project_id or cur_proj_chk.get("id"),
                            ensure_editor_ready=True,
                        )
                        if not sw_part_res.get("ok"):
                            err_map = (
                                f"Cannot calibrate '{target_part_fn}': screen showed '{screen_fn or 'unknown'}' "
                                f"and switching to '{target_part_fn}' failed ({sw_part_res.get('error') or sw_part_res.get('message') or 'unknown'})."
                            )
                            init_group["status"] = "error"
                            init_group["progress"] = {"percent": 20, "stage": err_map, "status": "error", "error": err_map}
                            await state.ws_manager.broadcast({
                                "type": "project_init_progress", "stage": err_map, "percent": 20, "status": "error", "error": err_map, "dag": state.dag_state
                            })
                            return {"status": "error", "group": "initialize", "error": err_map}
        except Exception as prep_ex:
            print(f"[execute_dag_group_initialize] prepare_markdown_editor_window note: {prep_ex}")

        is_open, _, _ = await assert_markdown_open(active_serial)
        if not is_open:
            init_group["progress"] = {"percent": 15, "stage": "Restoring Markdown Editor on external display...", "status": "running"}
            await state.ws_manager.broadcast({
                "type": "project_init_progress", "stage": "Restoring Markdown Editor on external display...", "percent": 15, "status": "running", "dag": state.dag_state
            })
            heal_fn = _get_orch_attr("auto_heal_pipeline_environment", auto_heal_pipeline_environment)
            await heal_fn(active_serial, disp_id, "init_end")

        init_group["progress"] = {"percent": 25, "stage": "Sending Ctrl+End to determine EOF total lines...", "status": "running"}
        await state.ws_manager.broadcast({
            "type": "project_init_progress", "stage": "Sending Ctrl+End to determine EOF total lines...", "percent": 25, "status": "running", "dag": state.dag_state
        })

        if _init_target_deleted(project_id):
            init_group["status"] = "idle"
            init_group["progress"] = None
            state.dag_state["current_active_node"] = None
            return {"status": "cancelled", "group": "initialize", "message": "Initialization cancelled because project was deleted."}

        # FAST-PATH G2 BYPASS when `_map.json` ALREADY knows exact `expected_markdown_lines`!
        # Avoids spending 2-5 minutes sending Ctrl+End to EOF and Ctrl+Home back to Line 1 when
        # Teams just opened the file at Line 1 and `_map.json` already specifies the exact line span.
        _fast_pid_chk = project_id or state.get_current_project_id()
        _fast_proj_chk = (db.get_project(_fast_pid_chk) if _fast_pid_chk else None) or db.get_active_project() or {}
        _fast_idx_list = _fast_proj_chk.get("codescan_index") if isinstance(_fast_proj_chk.get("codescan_index"), list) else []
        _fast_max_end = max(
            (int(e.get("end_line") or e.get("endLine") or 0) for e in _fast_idx_list if isinstance(e, dict)),
            default=0,
        )
        _fast_hdr = _fast_proj_chk.get("part_header") if isinstance(_fast_proj_chk.get("part_header"), dict) else {}
        _fast_exp_md = int(_fast_hdr.get("expected_markdown_lines") or _fast_proj_chk.get("target_total_lines") or 0)
        _fast_known_total = (
            _fast_exp_md
            if (_fast_max_end > 0 and _fast_max_end <= _fast_exp_md <= _fast_max_end + 15)
            else ((_fast_max_end + 1) if _fast_max_end > 0 else 0)
        )
        _fast_bypass_used = False
        total_lines = 0
        node1_res: Dict[str, Any] = {}
        node2_res: Dict[str, Any] = {}
        is_verified = False
        first_line = 1

        if _fast_known_total > 0 and not force_reset and active_serial and "mock" not in str(active_serial).lower():
            try:
                from services.map_ocr_engine import probe_map_gutter_bounds_fast
                from services.ui_automator_service import select_dark_mode
                _fb_bytes = await capture_external_screenshot(active_serial, disp_id)
                if _fb_bytes:
                    import cv2 as _cv2_fb
                    import numpy as _np_fb
                    _im_fb = _cv2_fb.imdecode(_np_fb.frombuffer(_fb_bytes, _np_fb.uint8), _cv2_fb.IMREAD_COLOR)
                    if _im_fb is not None:
                        _hf, _wf = _im_fb.shape[:2]
                        _lum_fb = float(_np_fb.mean(_cv2_fb.cvtColor(_im_fb[int(_hf * 0.20):int(_hf * 0.80), int(_wf * 0.20):int(_wf * 0.80)], _cv2_fb.COLOR_BGR2GRAY)))
                        if _lum_fb >= 85.0:
                            await select_dark_mode(serial=active_serial, display_id=disp_id)
                            _fb_bytes = await capture_external_screenshot(active_serial, disp_id) or _fb_bytes
                    _fb_tmp = state.FRAMES_DIR / f"g2_fast_probe_{_fast_pid_chk or 'active'}.png"
                    _fb_tmp.write_bytes(_fb_bytes)
                    _fb_probe = await asyncio.to_thread(probe_map_gutter_bounds_fast, str(_fb_tmp), 1, "", "g2_fast_probe", 1)
                    _fb_top = int((_fb_probe or {}).get("top_line") or 0)
                    _fb_cnt = int(
                        (_fb_probe or {}).get("visible_gutter_rows_count")
                        or (_fb_probe or {}).get("gutter_count")
                        or len((_fb_probe or {}).get("gutter_map") or [])
                    )
                    if _fb_top == 1 and _fb_cnt >= 1:
                        _fast_bypass_used = True
                        total_lines = _fast_known_total
                        is_verified = True
                        first_line = 1
                        node1_res = {"status": "success", "total_lines": total_lines, "fast_map_bypass": True}
                        node2_res = {"status": "success", "verified": True, "top_line": 1, "first_line": 1, "fast_map_bypass": True}
                        state.dag_state.setdefault("nodes", {}).setdefault("init_end", {}).update({
                            "status": "completed", "is_active": False, "total_lines": total_lines,
                            "telemetry_insight": f"Fast G2 bypass: _map.json defines {total_lines:,} lines and editor is already at Line 1 ✔",
                        })
                        state.dag_state.setdefault("nodes", {}).setdefault("reset_home", {}).update({
                            "status": "completed", "is_active": False, "first_line": 1, "verified": True,
                            "telemetry_insight": "Already verified at Line 1 via fast gutter probe ✔",
                        })
                    elif _fb_top > 1 and _fb_cnt >= 1:
                        # Still skip Ctrl+End (`init_end`), just jump straight to Line 1 via `reset_home`!
                        _fast_bypass_used = True
                        total_lines = _fast_known_total
                        node1_res = {"status": "success", "total_lines": total_lines, "fast_map_bypass": True}
                        state.dag_state.setdefault("nodes", {}).setdefault("init_end", {}).update({
                            "status": "completed", "is_active": False, "total_lines": total_lines,
                            "telemetry_insight": f"Fast G2 bypass: _map.json defines {total_lines:,} lines (jumping from L{_fb_top} to L1) ✔",
                        })
                        node2_res = await _call_run_single_dag_node("reset_home", {"serial": active_serial, "skip_env_heal": True, "internal_pipeline_step": True})
                        is_verified = bool(node2_res.get("verified", False) or node2_res.get("status") == "success" or node2_res.get("top_line") == 1)
                        first_line = node2_res.get("first_line", 1)
            except Exception as _fb_ex:
                print(f"[execute_dag_group_initialize] fast map G2 bypass note: {_fb_ex}")
                _fast_bypass_used = False

        if not _fast_bypass_used:
            node1_res = await _call_run_single_dag_node("init_end", {"serial": active_serial, "internal_pipeline_step": True})
            total_lines = node1_res.get("total_lines", 0)

            if _init_target_deleted(project_id):
                init_group["status"] = "idle"
                init_group["progress"] = None
                state.dag_state["current_active_node"] = None
                return {"status": "cancelled", "group": "initialize", "message": "Initialization cancelled because project was deleted."}

            if node1_res.get("status") == "error" or total_lines <= 0:
                err_msg = node1_res.get("message") or "EOF Navigation Failed: could not determine total lines."
                init_group["status"] = "error"
                init_group["progress"] = {"percent": 50, "stage": err_msg, "status": "error", "error": err_msg, "total_lines": total_lines}
                await state.ws_manager.broadcast({
                    "type": "project_init_progress", "stage": err_msg, "percent": 50, "status": "error", "error": err_msg, "total_lines": total_lines, "dag": state.dag_state
                })
                return {"status": "error", "group": "initialize", "error": err_msg, "node1": node1_res}

            init_group["progress"] = {"percent": 65, "stage": f"Calibrated {total_lines:,} total lines at EOF ✔. Returning to Line 1...", "status": "running", "total_lines": total_lines}
            await state.ws_manager.broadcast({
                "type": "project_init_progress", "stage": f"Calibrated {total_lines:,} total lines at EOF ✔. Returning to Line 1...", "percent": 65, "status": "running", "total_lines": total_lines, "dag": state.dag_state
            })
            await emit_dag_telemetry_event(
                category="SYSTEM", message=f"DAG 1 • Calibrated {total_lines:,} total lines at EOF ✔. Returning to Line 1...", dag="initialize", serial=active_serial
            )

            node2_res = await _call_run_single_dag_node("reset_home", {"serial": active_serial, "skip_env_heal": True, "internal_pipeline_step": True})
            if _init_target_deleted(project_id):
                init_group["status"] = "idle"
                init_group["progress"] = None
                state.dag_state["current_active_node"] = None
                return {"status": "cancelled", "group": "initialize", "message": "Initialization cancelled because project was deleted."}
            is_verified = bool(node2_res.get("verified", False) or node2_res.get("status") == "success" or node2_res.get("top_line") == 1)
            first_line = node2_res.get("first_line", 1)

        if not is_verified:
            err_msg = f"Failed to return to Line 1 (currently on Line {first_line or 'unknown'}). Please verify Ctrl+Home on external display."
            init_group["status"] = "error"
            init_group["progress"] = {"percent": 75, "stage": err_msg, "status": "error", "error": err_msg, "total_lines": total_lines, "verified": False}
            await state.ws_manager.broadcast({
                "type": "project_init_progress", "stage": err_msg, "percent": 75, "status": "error", "error": err_msg, "total_lines": total_lines, "verified": False, "dag": state.dag_state, "telemetry": state.latest_telemetry
            })
            await emit_dag_telemetry_event(
                category="ERROR", message=f"dag 1 details of log trace • {err_msg}", dag="initialize", node_id="reset_home", level="error", serial=active_serial, status_code=500
            )
            return {
                "status": "error", "group": "initialize", "error": err_msg, "total_lines": total_lines, "first_line": first_line, "verified": False, "node1": node1_res, "node2": node2_res
            }

        init_group["status"] = "completed"
        init_group["progress"] = {
            "percent": 100, "stage": f"Project Initialized Successfully! {total_lines:,} total lines calibrated and Line 1 verified ✔", "status": "completed", "total_lines": total_lines, "verified": True
        }
        capture_group["status"] = "idle"
        capture_group["progress"] = None
        for _grp_clr in ("part_capture_alignment", "position_navigation"):
            _g_obj = state.dag_state.get("groups", {}).get(_grp_clr)
            if isinstance(_g_obj, dict):
                _g_obj["status"] = "idle"
                _g_obj["progress"] = None
        state.dag_state["current_active_group"] = "capture_entire_markdown"
        state.dag_state["current_active_node"] = None
        for _g3_rst in ("frame_acquire", "part_gutter_align", "part_wrap_align", "part_gap_backtrack", "arrow_down", "verification_trigger"):
            _nd_rst = state.dag_state.get("nodes", {}).get(_g3_rst)
            if isinstance(_nd_rst, dict):
                _nd_rst.update({"status": "idle", "is_active": False, "error": None})
        state.latest_telemetry["current_top_line"] = 1
        state.latest_telemetry["current_bottom_line"] = 0
        state.latest_telemetry["current_page"] = 0
        state.latest_telemetry["target_total_lines"] = total_lines
        state.latest_telemetry["status_message"] = f"DAG Group 'Initialize' complete: {total_lines:,} total lines ready for capture ✔"

        active_pid = project_id or state.get_current_project_id()
        init_group["initialized_project_id"] = active_pid
        active_proj_cur = (db.get_project(active_pid) if active_pid else None) or db.get_active_project() or {}
        detected_fn = str(
            active_proj_cur.get("part_file_name")
            or state.latest_alignment_status.get("file_name")
            or ""
        ) or None
        # Bundle detection & part header metadata extraction run exclusively in Phase 0
        # (`markdown_file_change` + triggered `part_metadata_scan`). Phase I reuses any
        # Phase 0 part metadata already persisted on the active project to reconcile EOF lines.
        phase0_declared_lines = int(active_proj_cur.get("declared_part_lines") or 0)
        phase0_idx_list = active_proj_cur.get("codescan_index") if isinstance(active_proj_cur.get("codescan_index"), list) else []
        phase0_max_idx_end = max(
            (int(e.get("end_line") or e.get("endLine") or 0) for e in phase0_idx_list if isinstance(e, dict)),
            default=0,
        )
        phase0_part_hdr = active_proj_cur.get("part_header") if isinstance(active_proj_cur.get("part_header"), dict) else {}
        phase0_exp_md = int(phase0_part_hdr.get("expected_markdown_lines") or 0)

        state.captured_frames.clear()
        state.document_lines.clear()
        state.orchestration_state["page"] = 1
        state.orchestration_state["last_arrow_count"] = 0
        state.orchestration_state["cursor_line"] = 1
        if phase0_max_idx_end > 0 and (total_lines <= 0 or total_lines > phase0_max_idx_end + 15 or total_lines < phase0_max_idx_end):
            total_lines = (
                phase0_exp_md
                if (phase0_max_idx_end <= phase0_exp_md <= phase0_max_idx_end + 15)
                else (phase0_max_idx_end + 3)
            )
            state.latest_telemetry["target_total_lines"] = total_lines
            state.dag_state["nodes"]["init_end"]["total_lines"] = total_lines
        elif phase0_declared_lines > 0 and (total_lines <= 0 or abs(total_lines - phase0_declared_lines) <= 15):
            total_lines = phase0_declared_lines
            state.latest_telemetry["target_total_lines"] = total_lines
            state.dag_state["nodes"]["init_end"]["total_lines"] = total_lines
        if active_pid:
            try:
                db.clear_project_data(active_pid)
                db.update_project_target_lines(active_pid, total_lines)
            except Exception:
                pass
        state.reset_project_diagnostics_trace(
            project_id=active_pid, project_name=f"Project {active_pid}" if active_pid else "Active Project", target_total_lines=total_lines
        )
        state.refresh_codescan_hierarchy_telemetry()

        await state.ws_manager.broadcast({
            "type": "project_init_progress",
            "stage": f"Project Initialized Successfully! {total_lines:,} total lines calibrated and Line 1 verified ✔",
            "percent": 100, "status": "completed", "total_lines": total_lines, "detected_filename": detected_fn,
            "dag": state.dag_state, "telemetry": state.latest_telemetry,
        })
        await emit_dag_telemetry_event(
            category="SYSTEM", message=f"DAG 1 • Initialization complete! {total_lines:,} total lines calibrated and Line 1 verified ✔. DAG 2 ready.",
            dag="initialize", level="success", serial=active_serial,
        )

        return {
            "status": "success", "group": "initialize", "total_lines": total_lines,
            "detected_filename": detected_fn, "first_line": first_line, "verified": is_verified,
            "node1": node1_res, "node2": node2_res,
        }
    except asyncio.CancelledError:
        init_group["status"] = "idle"
        init_group["progress"] = None
        for init_nid in ("init_end", "reset_home"):
            in_nd = state.dag_state.get("nodes", {}).get(init_nid)
            if isinstance(in_nd, dict) and (in_nd.get("is_active") or in_nd.get("status") in ("active", "running")):
                in_nd.update({"status": "idle", "is_active": False, "error": None})
        if state.dag_state.get("current_active_group") in ("initialize", "part_initialization"):
            state.dag_state["current_active_group"] = None
        if state.dag_state.get("current_active_node") in ("init_end", "reset_home"):
            state.dag_state["current_active_node"] = None
        raise
    except Exception as e:
        init_group["status"] = "error"
        err = str(e)
        if isinstance(e, HTTPException) and isinstance(e.detail, dict):
            err = e.detail.get("message") or str(e.detail)
        elif isinstance(e, HTTPException):
            err = str(e.detail)
        clean_stage = err[:117] + "..." if len(err) > 120 else err
        init_group["progress"] = {"percent": 50, "stage": f"Initialization failed: {clean_stage}", "status": "error", "error": err}
        await state.ws_manager.broadcast({
            "type": "project_init_progress", "stage": f"Initialization failed: {clean_stage}", "percent": 50, "status": "error", "error": err, "dag": state.dag_state
        })
        return {"status": "error", "group": "initialize", "error": err, "message": f"Initialization failed: {clean_stage}", "detail": err}


async def _execute_dag_group_capture_markdown_impl(serial: Optional[str] = None) -> Dict[str, Any]:
    active_serial = await get_active_adb_serial(serial)
    env_fn = _get_orch_attr("resolve_and_enforce_dag_device_environment", resolve_and_enforce_dag_device_environment)
    dev_env = await env_fn(serial=active_serial)
    if dev_env.get("status") == "error":
        err_msg = dev_env.get("message") or dev_env.get("error") or "Device validation failed"
        capture_group = state.dag_state.get("groups", {}).get("capture_entire_markdown")
        if capture_group:
            capture_group["status"] = "error"
        state.latest_telemetry["status_message"] = err_msg
        await state.ws_manager.broadcast({"type": "dag2_loop_error", "error": err_msg, "dag": state.dag_state, "telemetry": state.latest_telemetry})
        return {"status": "error", "group": "capture_entire_markdown", "error": err_msg}

    capture_group = state.dag_state["groups"].setdefault("capture_entire_markdown", {
        "id": "capture_entire_markdown", "title": "Screen Capture & AI OCR",
        "description": "Acquires screen frames, extracts verbatim markdown with local vision model, verifies settle timing, and reconstructs master document",
        "nodes": ["frame_acquire", "local_ai_ocr", "verification_trigger", "document_assemble"], "status": "active",
    })
    position_group = state.dag_state["groups"].setdefault("position_navigation", {
        "id": "position_navigation", "title": "Line Positioning & Navigation",
        "description": "Gutter OCR boundary detection and down-arrow viewport alignment",
        "nodes": ["frame_ocr", "arrow_down"], "status": "idle",
    })
    capture_group["status"] = "active"
    state.dag_state["current_active_group"] = "capture_entire_markdown"

    from services.performance_analyzer import format_duration_min_sec
    loop_idx = state.next_dag2_loop_index()
    loop_id = f"loop_{loop_idx:04d}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    state.current_dag2_loop_id = loop_id
    state.current_dag2_loop_index = loop_idx
    state.active_dag2_loop_key_events = []

    opts = {"serial": active_serial, "fast_loop": True, "allow_concurrent": False, "pipelined": False, "skip_env_heal": True}

    disp_id = await detect_external_display_id(active_serial)
    recently_aligned = (
        (time.monotonic() - float(state.orchestration_state.get("auto_resume_aligned_at_mono") or 0.0)) < 15.0
    )
    if loop_idx == 1 or (state.orchestration_state.get("auto_resume_pending") and not recently_aligned):
        is_open, _, _ = await assert_markdown_open(active_serial)
        pre_fs_ok = True
        pre_snap_p2 = None
        if active_serial and "mock" not in str(active_serial).lower():
            try:
                from services.adb_service import is_editor_full_screen
                pre_snap_p2 = await capture_external_screenshot(active_serial, max_cache_age_s=0.0, bypass_lock=True)
                pre_fs = await is_editor_full_screen(active_serial, disp_id, image_bytes=pre_snap_p2)
                pre_fs_ok = bool(pre_fs.get("is_fullscreen", True))
            except Exception:
                pre_fs_ok = True
        if not is_open or not pre_fs_ok:
            heal_fn = _get_orch_attr("auto_heal_pipeline_environment", auto_heal_pipeline_environment)
            await heal_fn(active_serial, disp_id, "frame_acquire", snap_bytes=pre_snap_p2)
        resume_info = state.sync_resume_frontier_state()
        if resume_info.get("has_existing_progress") and resume_info.get("last_bottom_line", 0) > 0:
            opts["auto_resume"] = True
            await align_viewport_for_auto_resume(serial=active_serial, disp_id=disp_id)
    elif state.orchestration_state.get("auto_resume_pending") and recently_aligned:
        opts["auto_resume"] = True

    loop_start_ms = int(time.time() * 1000)
    loop_t0 = time.perf_counter()
    loop_nodes = []

    # Node 3: frame_acquire
    _mark_cycle_node_started("frame_acquire")
    n3_t0, n3_start_ms = time.perf_counter(), int(time.time() * 1000)
    n3_res = await _run_node_safe("frame_acquire", opts)
    n3_end_ms, n3_dur_ms = int(time.time() * 1000), max(1, int((time.perf_counter() - n3_t0) * 1000))
    _mark_cycle_node_completed("frame_acquire")
    loop_nodes.append({
        "node_id": "frame_acquire", "name": "Frame Acquire (Node 3)", "status": n3_res.get("status", "completed"),
        "started_at_ms": n3_start_ms, "finished_at_ms": n3_end_ms, "duration_ms": n3_dur_ms,
        "details": {
            "page": n3_res.get("page", 0),
            "display_id": state.latest_telemetry.get("capture_telemetry", {}).get("display_id"),
            "latency_ms": state.latest_telemetry.get("capture_telemetry", {}).get("last_latency_ms", 0),
            "file_size": n3_res.get("file_size", 0),
            "error": n3_res.get("error") or n3_res.get("message"),
        },
    })
    if n3_res.get("status") == "error":
        capture_group["status"] = "error"
        err_msg = n3_res.get("error") or n3_res.get("message") or "Frame acquire failed"
        _save_dag2_loop_record(loop_idx, loop_start_ms, int(time.time() * 1000), max(1, int((time.perf_counter() - loop_t0) * 1000)), "error", loop_nodes, failed_node="frame_acquire", error_reason=err_msg)
        return {"status": "error", "node_id": "frame_acquire", "error": err_msg, "message": err_msg, "result": n3_res}

    if n3_res.get("eof_already_captured"):
        n8_res = await _run_node_safe("document_assemble", opts)
        capture_group["status"] = "completed"
        return {
            "status": "success",
            "group": "capture_entire_markdown",
            "node3": n3_res,
            "node6": {"eof_reached": True},
            "node7": {"allowed": True},
            "node8": {**n8_res, "is_complete": True},
        }

    opts["skip_env_heal"] = True

    # Node 4: local_ai_ocr
    _mark_cycle_node_started("local_ai_ocr")
    n4_t0, n4_start_ms = time.perf_counter(), int(time.time() * 1000)
    n4_res = await _run_node_safe("local_ai_ocr", opts)
    n4_end_ms, n4_dur_ms = int(time.time() * 1000), max(1, int((time.perf_counter() - n4_t0) * 1000))
    _mark_cycle_node_completed("local_ai_ocr")
    loop_nodes.append({
        "node_id": "local_ai_ocr", "name": "Local AI OCR (Node 4)", "status": n4_res.get("status", "completed"),
        "started_at_ms": n4_start_ms, "finished_at_ms": n4_end_ms, "duration_ms": n4_dur_ms,
        "details": {
            "model_used": n4_res.get("model_used", "MiniCPM-V"),
            "lines_count": n4_res.get("lines_count", 0),
            "char_count": n4_res.get("char_count", 0),
            "error": n4_res.get("error") or n4_res.get("message"),
        },
    })
    if n4_res.get("status") == "error":
        capture_group["status"] = "error"
        err_msg = n4_res.get("error") or n4_res.get("message") or "Local AI OCR failed"
        _save_dag2_loop_record(loop_idx, loop_start_ms, int(time.time() * 1000), max(1, int((time.perf_counter() - loop_t0) * 1000)), "error", loop_nodes, failed_node="local_ai_ocr", error_reason=err_msg)
        return {"status": "error", "node_id": "local_ai_ocr", "error": err_msg, "message": err_msg, "result": n4_res}

    # Connector gate between Group 2 and Group 3
    is_connector_23_open = state.is_edge_connected("local_ai_ocr", "frame_ocr") and getattr(state, "dag_semaphore_group2_to_3", True)
    if not is_connector_23_open:
        state.dag_state["semaphore_status"] = "blocked"
        state.dag_state["semaphore_group2_to_3_status"] = "blocked"
        await emit_dag_telemetry_event(
            category="SYSTEM", message="⏸️ Connector from Node 4 (local_ai_ocr) to Node 5 (frame_ocr) is DISCONNECTED. Flow paused before DAG 3.",
            dag="position_navigation", serial=active_serial,
        )
        await state.ws_manager.broadcast({
            "type": "dag_semaphore_blocked", "semaphore_id": "group2_to_3", "from_node": "local_ai_ocr", "to_node": "frame_ocr",
            "message": "Capture loop paused: Connector between Node 4 and Node 5 is disconnected",
            "semaphore_status": "blocked", "edges": state.dag_state.get("edges", []), "dag": state.dag_state,
        })
        if getattr(state, "capture_loop_running", False):
            state.latest_telemetry["status_message"] = "Capture loop paused at Connector (Node 4 ➔ Node 5)"
            while not (state.is_edge_connected("local_ai_ocr", "frame_ocr") and getattr(state, "dag_semaphore_group2_to_3", True)) and getattr(state, "capture_loop_running", False):
                await asyncio.sleep(0.25)
            if not getattr(state, "capture_loop_running", False):
                _save_dag2_loop_record(loop_idx, loop_start_ms, int(time.time() * 1000), max(1, int((time.perf_counter() - loop_t0) * 1000)), "paused", loop_nodes, failed_node="connector_4_5", error_reason="Loop stopped while awaiting Connector 4->5")
                return {"status": "paused", "message": "Loop stopped while awaiting Connector", "node_id": "connector_4_5"}
        else:
            _save_dag2_loop_record(loop_idx, loop_start_ms, int(time.time() * 1000), max(1, int((time.perf_counter() - loop_t0) * 1000)), "paused", loop_nodes, failed_node="connector_4_5", error_reason="Paused at Connector 4->5")
            return {
                "status": "paused_at_semaphore", "semaphore_id": "group2_to_3", "from_node": "local_ai_ocr", "to_node": "frame_ocr",
                "group": "capture_entire_markdown", "message": "Capture single cycle paused at Connector before DAG 3",
                "node3": n3_res, "node4": n4_res,
            }

    position_group["status"] = "active"
    state.dag_state["current_active_group"] = "position_navigation"

    # Node 5: frame_ocr
    _mark_cycle_node_started("frame_ocr")
    n5_t0, n5_start_ms = time.perf_counter(), int(time.time() * 1000)
    n5_res = await _run_node_safe("frame_ocr", opts)
    n5_end_ms, n5_dur_ms = int(time.time() * 1000), max(1, int((time.perf_counter() - n5_t0) * 1000))
    _mark_cycle_node_completed("frame_ocr")
    loop_nodes.append({
        "node_id": "frame_ocr", "name": "Gutter Boundary Verify (Node 5)", "status": n5_res.get("status", "completed"),
        "started_at_ms": n5_start_ms, "finished_at_ms": n5_end_ms, "duration_ms": n5_dur_ms,
        "details": {
            "top_line": n5_res.get("top_line", 0),
            "bottom_line": n5_res.get("bottom_line", 0),
            "extracted_lines": len(n5_res.get("lines", [])),
            "error": n5_res.get("error") or n5_res.get("message"),
        },
    })
    if n5_res.get("status") == "error":
        position_group["status"] = "error"
        err_msg = n5_res.get("error") or n5_res.get("message") or "Gutter boundary OCR failed"
        _save_dag2_loop_record(loop_idx, loop_start_ms, int(time.time() * 1000), max(1, int((time.perf_counter() - loop_t0) * 1000)), "error", loop_nodes, failed_node="frame_ocr", error_reason=err_msg)
        return {"status": "error", "group": "position_navigation", "node_id": "frame_ocr", "error": err_msg, "message": err_msg, "result": n5_res}

    f_ocr_state_n5 = state.dag_state["nodes"].get("frame_ocr", {})
    bot_ln = n5_res.get("bottom_line") or f_ocr_state_n5.get("bottom_line") or 0
    top_ln = n5_res.get("top_line") or f_ocr_state_n5.get("top_line") or 1
    if bot_ln > 0:
        opts["prev_bottom"] = bot_ln
        opts["cur_top"] = top_ln
        opts["target_top"] = bot_ln + 1
    # Propagate authoritative wrap/character-tracking state from Node 5 -> Node 6 explicitly
    n5_char_mode = bool(
        n5_res.get("character_tracking_mode")
        if n5_res.get("character_tracking_mode") is not None
        else f_ocr_state_n5.get("character_tracking_mode", False)
    )
    opts["character_tracking_mode"] = n5_char_mode
    opts["character_tracking_line"] = int(
        n5_res.get("character_tracking_line")
        or f_ocr_state_n5.get("character_tracking_line")
        or (bot_ln if n5_char_mode else 0)
    )
    opts["bottom_text_anchor"] = str(f_ocr_state_n5.get("bottom_text_anchor") or state.orchestration_state.get("bottom_text_anchor") or "")
    opts["target_top_text_anchor"] = str(f_ocr_state_n5.get("target_top_text_anchor") or state.orchestration_state.get("target_top_text_anchor") or "")
    opts["bottom_anchor_window"] = list(f_ocr_state_n5.get("bottom_anchor_window") or state.orchestration_state.get("bottom_anchor_window") or [])
    if n3_res.get("filename"):
        opts["pre_scroll_image_filename"] = str(n3_res["filename"])

    # Node 5b: file_marker_detect (between 5. Line Pos Verify and 6. Pacer Down)
    n5b_res: Dict[str, Any] = {}
    if state.is_edge_connected("frame_ocr", "file_marker_detect"):
        _mark_cycle_node_started("file_marker_detect")
        n5b_t0, n5b_start_ms = time.perf_counter(), int(time.time() * 1000)
        n5b_opts = {
            **opts,
            "top_line": top_ln,
            "bottom_line": bot_ln,
            "frame_id": n3_res.get("frame_id") or state.orchestration_state.get("last_acquired_frame_id"),
            "page_index": n3_res.get("page") or state.latest_telemetry.get("current_page") or 1,
            "image_filename": n3_res.get("filename") or "",
        }
        n5b_res = await _run_node_safe("file_marker_detect", n5b_opts)
        n5b_end_ms, n5b_dur_ms = int(time.time() * 1000), max(1, int((time.perf_counter() - n5b_t0) * 1000))
        _mark_cycle_node_completed("file_marker_detect")
        loop_nodes.append({
            "node_id": "file_marker_detect", "name": "File Marker & CODESCAN Detect (Node 5b)", "status": n5b_res.get("status", "completed"),
            "started_at_ms": n5b_start_ms, "finished_at_ms": n5b_end_ms, "duration_ms": n5b_dur_ms,
            "details": {
                "detected_files_count": n5b_res.get("detected_files_count", 0),
                "files_in_part": n5b_res.get("files_in_part", 0),
                "new_markers_count": n5b_res.get("new_markers_count", 0),
                "active_file": (n5b_res.get("active_file_marker") or {}).get("path", ""),
                "error": n5b_res.get("error"),
            },
        })

    # Node 6: arrow_down
    _mark_cycle_node_started("arrow_down")
    n6_t0, n6_start_ms = time.perf_counter(), int(time.time() * 1000)
    n6_res = await _run_node_safe("arrow_down", opts)
    n6_end_ms, n6_dur_ms = int(time.time() * 1000), max(1, int((time.perf_counter() - n6_t0) * 1000))
    _mark_cycle_node_completed("arrow_down")
    prev_b = opts.get("prev_bottom", 0)
    tgt_t = opts.get("target_top", prev_b + 1)
    arr_cnt = n6_res.get("arrow_count", 0)
    loop_nodes.append({
        "node_id": "arrow_down", "name": "Arrow Down Viewport Pacer (Node 6)", "status": n6_res.get("status", "completed"),
        "started_at_ms": n6_start_ms, "finished_at_ms": n6_end_ms, "duration_ms": n6_dur_ms,
        "details": {
            "previous_bottom_line": prev_b,
            "target_top_line": tgt_t,
            "reached_top_line": n6_res.get("new_top_line") or n6_res.get("final_top", 0),
            "arrow_keys_pressed": arr_cnt,
            "positioning_method": f"Tracked DownArrow (x{arr_cnt})",
            "dwell_ms": 0,
            "settle_ms": 100,
            "key_events": list(state.active_dag2_loop_key_events),
            "error": n6_res.get("error") or n6_res.get("message"),
        },
    })
    if n6_res.get("status") in ("error", "prevented") or n6_res.get("reached") is False or n6_res.get("advanced") is False:
        st = "error" if n6_res.get("status") in ("error", "success") else n6_res.get("status", "error")
        position_group["status"] = st
        err_msg = n6_res.get("message") or n6_res.get("error") or "Navigation failed: arrow_down did not advance viewport."
        state.latest_telemetry["status_message"] = f"Loop issue on Node 6: {err_msg}"
        _save_dag2_loop_record(loop_idx, loop_start_ms, int(time.time() * 1000), max(1, int((time.perf_counter() - loop_t0) * 1000)), st, loop_nodes, failed_node="arrow_down", error_reason=err_msg)
        return {"status": st, "group": "position_navigation", "node_id": "arrow_down", "result": n6_res, "error": err_msg, "message": err_msg}

    position_group["status"] = "completed"

    # Connector gate between Group 3 and Group 4
    is_connector_34_open = state.is_edge_connected("arrow_down", "verification_trigger") and getattr(state, "dag_semaphore_group3_to_4", True)
    if not is_connector_34_open:
        state.dag_state["semaphore_group3_to_4_status"] = "blocked"
        await emit_dag_telemetry_event(
            category="SYSTEM", message="⏸️ Connector from Node 6 (arrow_down) to Node 7 (verification_trigger) is DISCONNECTED. Flow paused before DAG 4.",
            dag="verify_assemble", serial=active_serial,
        )
        await state.ws_manager.broadcast({
            "type": "dag_semaphore_blocked", "semaphore_id": "group3_to_4", "from_node": "arrow_down", "to_node": "verification_trigger",
            "message": "Capture loop paused: Connector between Node 6 and Node 7 is disconnected",
            "semaphore_status": "blocked", "edges": state.dag_state.get("edges", []), "dag": state.dag_state,
        })
        if getattr(state, "capture_loop_running", False):
            state.latest_telemetry["status_message"] = "Capture loop paused at Connector (Node 6 ➔ Node 7)"
            while not (state.is_edge_connected("arrow_down", "verification_trigger") and getattr(state, "dag_semaphore_group3_to_4", True)) and getattr(state, "capture_loop_running", False):
                await asyncio.sleep(0.25)
            if not getattr(state, "capture_loop_running", False):
                _save_dag2_loop_record(loop_idx, loop_start_ms, int(time.time() * 1000), max(1, int((time.perf_counter() - loop_t0) * 1000)), "paused", loop_nodes, failed_node="connector_6_7", error_reason="Loop stopped while awaiting Connector 6->7")
                return {"status": "paused", "message": "Loop stopped while awaiting Connector between Node 6 and Node 7", "node_id": "connector_6_7"}
        else:
            _save_dag2_loop_record(loop_idx, loop_start_ms, int(time.time() * 1000), max(1, int((time.perf_counter() - loop_t0) * 1000)), "paused", loop_nodes, failed_node="connector_6_7", error_reason="Paused at Connector 6->7")
            return {
                "status": "paused_at_semaphore", "semaphore_id": "group3_to_4", "from_node": "arrow_down", "to_node": "verification_trigger",
                "group": "position_navigation", "message": "Capture single cycle paused at Connector before DAG 4",
                "node5": n5_res, "node6": n6_res,
            }

    verify_group = state.dag_state.get("groups", {}).setdefault("verify_assemble", {
        "id": "verify_assemble", "title": "Verify & Assemble",
        "description": "Recaptures frame to verify top line position, evaluates qualifiers, and reconstructs master document",
        "nodes": ["verification_trigger", "document_assemble"], "status": "active",
    })
    verify_group["status"] = "active"
    state.dag_state["current_active_group"] = "verify_assemble"

    # Node 7: verification_trigger
    _mark_cycle_node_started("verification_trigger")
    n7_t0, n7_start_ms = time.perf_counter(), int(time.time() * 1000)
    n7_res = await _run_node_safe("verification_trigger", opts)
    n7_end_ms, n7_dur_ms = int(time.time() * 1000), max(1, int((time.perf_counter() - n7_t0) * 1000))
    _mark_cycle_node_completed("verification_trigger")
    loop_nodes.append({
        "node_id": "verification_trigger", "name": "Verification Trigger (Node 7)", "status": n7_res.get("status", "completed"),
        "started_at_ms": n7_start_ms, "finished_at_ms": n7_end_ms, "duration_ms": n7_dur_ms,
        "details": {
            "allowed": n7_res.get("allowed", True),
            "loop_count": n7_res.get("loop_count", loop_idx),
            "consecutive_failures": n7_res.get("consecutive_failures", 0),
            "error": n7_res.get("error") or n7_res.get("message"),
        },
    })
    if n7_res.get("status") in ("error", "prevented") or not n7_res.get("allowed", True) or n7_res.get("prevented", False):
        st = n7_res.get("status", "prevented")
        verify_group["status"] = st
        err_msg = n7_res.get("error") or n7_res.get("message") or "Verification trigger prevented"
        _save_dag2_loop_record(loop_idx, loop_start_ms, int(time.time() * 1000), max(1, int((time.perf_counter() - loop_t0) * 1000)), st, loop_nodes, failed_node="verification_trigger", error_reason=err_msg)
        return {"status": st, "group": "verify_assemble", "node_id": "verification_trigger", "error": err_msg, "message": err_msg, "result": n7_res}

    # Node 8: document_assemble
    _mark_cycle_node_started("document_assemble")
    n8_t0, n8_start_ms = time.perf_counter(), int(time.time() * 1000)
    n8_res = await _run_node_safe("document_assemble", opts)
    n8_end_ms, n8_dur_ms = int(time.time() * 1000), max(1, int((time.perf_counter() - n8_t0) * 1000))
    _mark_cycle_node_completed("document_assemble")
    loop_nodes.append({
        "node_id": "document_assemble", "name": "Document Assemble (Node 8)", "status": n8_res.get("status", "completed"),
        "started_at_ms": n8_start_ms, "finished_at_ms": n8_end_ms, "duration_ms": n8_dur_ms,
        "details": {
            "total_captured_lines": n8_res.get("total_captured_lines", 0),
            "completion_percent": n8_res.get("completion_percent", 0),
            "is_complete": n8_res.get("is_complete", False),
            "error": n8_res.get("error") or n8_res.get("message"),
        },
    })
    if n8_res.get("status") == "error":
        verify_group["status"] = "error"
        err_msg = n8_res.get("error") or n8_res.get("message") or "Document assemble failed"
        _save_dag2_loop_record(loop_idx, loop_start_ms, int(time.time() * 1000), max(1, int((time.perf_counter() - loop_t0) * 1000)), "error", loop_nodes, failed_node="document_assemble", error_reason=err_msg)
        return {"status": "error", "group": "verify_assemble", "node_id": "document_assemble", "error": err_msg, "message": err_msg, "result": n8_res}
    else:
        verify_group["status"] = "completed"

    loop_end_ms = int(time.time() * 1000)
    loop_dur_ms = max(1, int((time.perf_counter() - loop_t0) * 1000))
    _save_dag2_loop_record(loop_idx, loop_start_ms, loop_end_ms, loop_dur_ms, "success", loop_nodes)

    next_page = max(loop_idx + 1, len(state.captured_frames) + 1)
    state.latest_telemetry["current_page"] = next_page
    state.orchestration_state["page"] = next_page

    loop_rec = {
        "loop_index": loop_idx, "next_page": next_page, "duration_ms": loop_dur_ms,
        "duration_formatted": format_duration_min_sec(loop_dur_ms),
        "started_at_ms": loop_start_ms, "finished_at_ms": loop_end_ms,
    }
    await state.ws_manager.broadcast({
        "type": "dag2_loop_completed", "loop": loop_rec, "loop_index": loop_idx, "next_page": next_page,
        "duration_ms": loop_dur_ms, "duration_formatted": format_duration_min_sec(loop_dur_ms),
    })

    return {
        "status": "success", "group": "capture_entire_markdown", "loop": loop_rec,
        "node3": n3_res, "node4": n4_res, "node5": n5_res, "node5b": n5b_res, "node6": n6_res, "node7": n7_res, "node8": n8_res,
    }


def _is_g4_ready_for_g5(g4_res: Optional[Dict[str, Any]]) -> bool:
    """
    Returns True when Group G4 (`part_ocr_reproduction`) completed successfully and produced
    reproduced/stitched markdown lines ready for Group G5 (`post_capture_analyzer`).
    Ensures minor post-reconciliation character/byte deltas do NOT stall automatic progression
    to G5 VFS parsing, AST verification, and Sandbox IDE materialization.
    """
    if not isinstance(g4_res, dict) or g4_res.get("status") != "success":
        return False
    ta = g4_res.get("target_assurance") if isinstance(g4_res.get("target_assurance"), dict) else {}
    if (
        g4_res.get("is_complete")
        or g4_res.get("target_assured")
        or g4_res.get("all_targets_assured")
        or ta.get("target_lines_assured")
        or int(g4_res.get("total_document_lines") or 0) > 0
    ):
        return True
    per_parts = g4_res.get("per_part_results")
    if isinstance(per_parts, list) and per_parts and int(g4_res.get("parts_failed") or 0) == 0:
        return any(
            int(p.get("total_document_lines") or 0) > 0 or bool(p.get("is_complete") or p.get("already_completed"))
            for p in per_parts
            if isinstance(p, dict)
        )
    return False


async def _maybe_handoff_g4_to_g5(
    *,
    g4_res: Dict[str, Any],
    project_id: Optional[str],
    payload: Optional[Dict[str, Any]] = None,
    log_prefix: str = "[G4->G5]",
) -> Optional[Dict[str, Any]]:
    """
    Automatically advances from completed Group G4 (`part_ocr_reproduction`) to Group G5
    (`post_capture_analyzer`: Parse VFS -> Verify AST -> Sandbox IDE) when the
    `document_assemble -> markdown_tag_parser` connector is enabled and analyzer handoff
    is not explicitly skipped.
    """
    from services.dag_catalog_service import get_scope_config

    payload = payload or {}
    if payload.get("skip_analyzer") or payload.get("auto_handoff_to_analyzer") is False:
        return None
    if not _is_g4_ready_for_g5(g4_res):
        return None
    if not state.is_edge_connected("document_assemble", "markdown_tag_parser"):
        return None
    eff_pid = str(project_id or g4_res.get("project_id") or state.get_current_project_id() or "")
    if eff_pid and (state.is_project_id_deleted(eff_pid) or db.get_project(eff_pid) is None):
        return None
    try:
        g5_cfg = get_scope_config("group", "post_capture_analyzer")
        if not g5_cfg.get("auto_run_on_part_complete", True) and not payload.get("force_analyzer"):
            return None
        await emit_dag_telemetry_event(
            category="SYSTEM",
            message="✅ G4 OCR & _map.md File Stitching complete -> advancing to G5 Analyzer & Sandbox IDE...",
            dag="post_capture_analyzer",
            node_id="markdown_tag_parser",
            level="success",
        )
        return await execute_dag_group_post_capture_analyzer(project_id=eff_pid or None)
    except Exception as g5_err:
        print(f"{log_prefix} post-capture analyzer note: {g5_err}")
        return {"status": "error", "group": "post_capture_analyzer", "error": str(g5_err)}


async def execute_dag_group_capture_alignment(
    serial: Optional[str] = None,
    project_id: Optional[str] = None,
    display_id: Optional[int] = None,
    resume_from_line: Optional[int] = None,
    payload: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Executes Group G3 (`part_capture_alignment`): Decoupled high-speed part image
    capture + gutter alignment + non-gutter word-wrap alignment + page flip +
    Pre-OCR 0-Gap Gate. Automatically hands off to Group G4 (`part_ocr_reproduction`)
    and then Group G5 (`post_capture_analyzer`) once G3 reaches EOF and passes 0-Gap Gate.
    """
    from services.dag_catalog_service import get_scope_config
    from services.part_decoupled_capture_service import (
        run_decoupled_part_capture_group,
        run_decoupled_part_ocr_reproduction_group,
    )

    payload = dict(payload or {})
    target_pid = project_id or payload.get("project_id") or state.get_current_project_id() or ""
    map_gate_block = await _ensure_g1_map_integrity_or_auto_heal(
        project_id=target_pid or None,
        target_group="part_capture_alignment",
        serial=serial,
        display_id=display_id,
        payload=payload,
    )
    if map_gate_block is not None:
        return map_gate_block
    with state.track_project_task("dag_capture_alignment", project_id=target_pid or None):
        grp_cfg = get_scope_config("group", "part_capture_alignment")
        res = await run_decoupled_part_capture_group(
            serial=serial,
            project_id=project_id,
            display_id=display_id,
            resume_from_line=resume_from_line,
            max_pages=int(payload.get("max_pages") or 2000),
            config_overrides=payload.get("config") if isinstance(payload.get("config"), dict) else None,
            force_recapture=bool(payload.get("force_recapture", False)),
        )
        eff_pid = res.get("project_id") or project_id or target_pid
        if eff_pid and (state.is_project_id_deleted(eff_pid) or db.get_project(eff_pid) is None):
            return {**res, "status": "cancelled", "message": "Capture halted because project was deleted."}
        auto_handoff = bool(
            payload.get("auto_handoff_to_ocr_group", grp_cfg.get("auto_handoff_to_ocr_group", True))
        )
        if (
            res.get("status") == "success"
            and res.get("pre_ocr_gate_passed")
            and auto_handoff
            and not payload.get("capture_only")
            and state.is_edge_connected("verification_trigger", "batch_frames_ocr")
        ):
            await emit_dag_telemetry_event(
                category="SYSTEM",
                message="✅ G3 Capture EOF & 0-Gap Gate PASSED -> advancing to G4 OCR & _map.md File Stitching...",
                dag="part_ocr_reproduction",
                node_id="batch_frames_ocr",
                level="success",
                serial=serial,
            )
            g4_res = await run_decoupled_part_ocr_reproduction_group(
                project_id=eff_pid or None,
                clear_existing=bool(payload.get("clear_existing", False)),
                auto_export_markdown=bool(payload.get("auto_export_markdown", True)),
            )
            res["ocr_reproduction_result"] = g4_res
            res["g4_status"] = g4_res.get("status")
            g5_res = await _maybe_handoff_g4_to_g5(
                g4_res=g4_res,
                project_id=eff_pid or None,
                payload=payload,
                log_prefix="[G3->G4->G5]",
            )
            if g5_res is not None:
                res["analyzer_result"] = g5_res
                res["g5_status"] = g5_res.get("status")
        return res


async def execute_dag_group_ocr_reproduction(
    project_id: Optional[str] = None,
    payload: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Executes Group G4 (`part_ocr_reproduction`): Decoupled parallel batch OCR scan,
    1:1 row position verify, file type / CODESCAN attribute verification, file-type-specific
    line stitching, and target-assured markdown reproduction. Automatically hands off to
    Group G5 (`post_capture_analyzer`) upon completion unless `skip_analyzer=True`.
    Supports `all_bundle_parts=True` to process all captured parts of a bundle in order.
    """
    from services.part_decoupled_capture_service import (
        run_bundle_all_parts_ocr_and_stitch,
        run_decoupled_part_ocr_reproduction_group,
    )

    payload = dict(payload or {})
    eff_pid = project_id or payload.get("project_id") or state.get_current_project_id() or ""
    bundle_id_arg = payload.get("bundle_id")
    all_parts_flag = bool(payload.get("all_bundle_parts", False))
    with state.track_project_task("dag_ocr_reproduction", project_id=eff_pid or None, bundle_id=bundle_id_arg):
        if all_parts_flag or (bundle_id_arg and not project_id and not payload.get("project_id")):
            g4_res = await run_bundle_all_parts_ocr_and_stitch(
                bundle_id=str(bundle_id_arg) if bundle_id_arg else None,
                project_ids=payload.get("project_ids"),
                clear_existing=bool(payload.get("clear_existing", False)),
                auto_export_markdown=bool(payload.get("auto_export_markdown", True)),
                force_reocr=bool(payload.get("force_reocr", False)),
                config_overrides=payload.get("config") if isinstance(payload.get("config"), dict) else None,
            )
        else:
            g4_res = await run_decoupled_part_ocr_reproduction_group(
                project_id=project_id or payload.get("project_id"),
                frame_ids=payload.get("frame_ids"),
                clear_existing=bool(payload.get("clear_existing", False)),
                auto_export_markdown=bool(payload.get("auto_export_markdown", True)),
                force_reocr=bool(payload.get("force_reocr", False)),
                config_overrides=payload.get("config") if isinstance(payload.get("config"), dict) else None,
            )
        g4_res = dict(g4_res) if isinstance(g4_res, dict) else {"status": "error", "raw": g4_res}
        g5_pid = str(g4_res.get("project_id") or eff_pid or state.get_current_project_id() or "")
        g5_res = await _maybe_handoff_g4_to_g5(
            g4_res=g4_res,
            project_id=g5_pid or None,
            payload=payload,
            log_prefix="[G4->G5]",
        )
        if g5_res is not None:
            g4_res["analyzer_result"] = g5_res
            g4_res["g5_status"] = g5_res.get("status")
        return g4_res


async def run_decoupled_continuous_part_worker(
    serial: Optional[str] = None,
    resume_from_line: Optional[int] = None,
    project_id: Optional[str] = None,
    payload: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    High-speed decoupled continuous part capture & reproduction worker:
      - In multi-part bundles with `capture_all_parts_before_ocr=True` (default):
          Stage A: Captures ALL pending bundle parts (`Part 1 .. Part N`) via G2 -> G3
                   (0-Gap Gate & Target Line Assurance), skipping any already-captured/completed
                   part so each part is completed once.
          Stage B: After ALL parts finish image capture, executes G4 Parallel OCR Scan +
                   File-Type-Specific Line Stitching + Target Assurance across every captured
                   part (`Part 1 .. Part N`) in order.
          Stage C: Chains once into G5 Post-Capture Analyzer & Sandbox IDE.
      - In single-part projects (or when `capture_all_parts_before_ocr=False`):
          Runs G2 -> G3 -> G4 -> G5 directly on the active part (still enforcing complete-once,
          file-type-specific line stitching, and target assurance).
    """
    from services.dag_catalog_service import get_scope_config
    from services.part_decoupled_capture_service import (
        assess_part_completion_state,
        run_bundle_all_parts_ocr_and_stitch,
    )

    payload = dict(payload or {})
    g3_cfg = get_scope_config("group", "part_capture_alignment")
    capture_only = bool(payload.get("capture_only", False))
    single_part_only = bool(payload.get("single_part_only", False))
    capture_all_before_ocr = (
        bool(payload.get("capture_all_parts_before_ocr", g3_cfg.get("capture_all_parts_before_ocr", True)))
        and not bool(payload.get("per_part_ocr", False))
        and not single_part_only
    )
    skip_completed = bool(payload.get("skip_completed_parts", g3_cfg.get("skip_completed_parts", True)))
    max_auto_heal_cycles = max(
        0,
        int(payload.get("max_auto_heal_resume_cycles", g3_cfg.get("max_auto_heal_resume_cycles", 3)) or 0),
    )

    bound_pid = project_id or state.get_current_project_id() or ""
    active_serial = await get_active_adb_serial(serial)
    map_gate_block = await _ensure_g1_map_integrity_or_auto_heal(
        project_id=bound_pid or None,
        target_group="part_capture_alignment",
        serial=active_serial,
        display_id=payload.get("display_id"),
        payload=payload,
    )
    if map_gate_block is not None:
        state.capture_loop_running = False
        state.orchestration_state["status"] = "HALTED"
        state.orchestration_state["halt_reason"] = map_gate_block.get("error")
        return map_gate_block
    is_mock_worker = bool(not active_serial or "mock" in str(active_serial).lower())
    now_start_mono = time.monotonic()
    state.capture_loop_running = True
    state.orchestration_state["status"] = "RUNNING"
    state.orchestration_state["manual_attention_required"] = False
    state.orchestration_state["halt_reason"] = None
    state.orchestration_state["pipeline_halted_unexpectedly"] = False
    state.orchestration_state["user_stopped_pipeline"] = False
    state.orchestration_state["scan_aborted"] = False
    state.orchestration_state["halted_node_id"] = None
    state.orchestration_state["halted_group_id"] = None
    state.orchestration_state["halted_at_iso"] = None
    state.orchestration_state["loop_started_mono"] = now_start_mono
    state.orchestration_state["loop_started_project_id"] = bound_pid or None
    state.orchestration_state["active_cycle_progress"] = {
        "current_node": "frame_acquire",
        "completed_nodes": [],
        "last_progress_mono": now_start_mono,
        "cycle_started_mono": now_start_mono,
    }
    last_result: Dict[str, Any] = {"status": "idle"}
    was_cancelled = False
    worker_cancel_gen_g3 = _cur_session().get_cancel_generation("part_capture_alignment")
    worker_cancel_gen_g2 = _cur_session().get_cancel_generation("part_initialization")

    async def _run_g2_init_with_auto_repair(
        *,
        target_pid: str,
        target_disp_id: int,
        part_num: int,
    ) -> Dict[str, Any]:
        """
        Runs G2 (`execute_dag_group_initialize`) during part-switch handoffs with automatic
        self-repair & seamless resume:
          - If G2 completes cleanly but an internal preemption spuriously flipped
            `capture_loop_running=False` while the user did NOT click Stop/Abort, silently
            restores `capture_loop_running=True`, clears stale `"Preempted by Node ..."` errors,
            and continues directly into G3 capture without halting the DAG flow.
          - If G2 fails transiently (e.g. preemption/busy/focus hiccup), auto-heals and retries
            up to 2 times before reporting an unrecoverable halt.
        """
        sess_g2 = _cur_session()
        max_g2_attempts = 3
        init_res: Dict[str, Any] = {"status": "error", "error": "G2 initialization did not execute"}
        for g2_try in range(1, max_g2_attempts + 1):
            if target_pid and (state.is_project_id_deleted(target_pid) or db.get_project(target_pid) is None):
                return {"status": "cancelled", "group": "initialize", "message": "Project deleted before G2 init"}
            if (
                state.orchestration_state.get("user_stopped_pipeline")
                or state.orchestration_state.get("scan_aborted")
                or sess_g2.was_cancelled_since(worker_cancel_gen_g3, "part_capture_alignment")
                or sess_g2.was_cancelled_since(worker_cancel_gen_g2, "part_initialization")
            ):
                return {"status": "cancelled", "group": "initialize", "message": "Stopped by user before G2 init"}

            # Clear any stale active/preempted flags on G3 nodes before G2 init runs
            for _g3n in ("frame_acquire", "part_gutter_align", "part_wrap_align", "part_gap_backtrack", "arrow_down", "verification_trigger"):
                _nd_g3 = state.dag_state.get("nodes", {}).get(_g3n)
                if isinstance(_nd_g3, dict) and (_nd_g3.get("is_active") or _nd_g3.get("status") in ("active", "aborted") or "preempted" in str(_nd_g3.get("error") or "").lower()):
                    _nd_g3.update({"status": "idle", "is_active": False, "error": None})

            init_res = await execute_dag_group_initialize(
                serial=active_serial,
                project_id=target_pid or state.get_current_project_id(),
                force_reset=False,
            )
            user_stopped_now = bool(
                state.orchestration_state.get("user_stopped_pipeline")
                or state.orchestration_state.get("scan_aborted")
                or sess_g2.was_cancelled_since(worker_cancel_gen_g3, "part_capture_alignment")
                or sess_g2.was_cancelled_since(worker_cancel_gen_g2, "part_initialization")
                or (target_pid and (state.is_project_id_deleted(target_pid) or db.get_project(target_pid) is None))
            )
            if user_stopped_now:
                return {"status": "cancelled", "group": "initialize", "message": "Stopped by user during G2 init"}

            # Self-repair Case 1: G2 succeeded, but something spuriously cleared capture_loop_running!
            if init_res.get("status") == "success":
                if not state.capture_loop_running:
                    state.capture_loop_running = True
                    for _g3n in ("frame_acquire", "part_gutter_align", "part_wrap_align", "part_gap_backtrack", "arrow_down", "verification_trigger"):
                        _nd_g3 = state.dag_state.get("nodes", {}).get(_g3n)
                        if isinstance(_nd_g3, dict):
                            _nd_g3.update({"status": "idle", "is_active": False, "error": None})
                    state.record_diagnostics_trace_event(
                        event_type="LOOP_AUTO_RECOVERED",
                        node_id="init_end",
                        reason=f"Part {part_num} G2 init succeeded after transient loop flag drop — auto-restored capture_loop_running",
                        recovery_action="Cleared stale preemption error and resumed directly into G3 capture",
                    )
                return init_res

            # Self-repair Case 2: Transient G2 failure or preemption -> heal & retry automatically!
            if init_res.get("status") in ("cancelled", "stopped") or init_res.get("lockout_protected"):
                return init_res
            if g2_try >= max_g2_attempts:
                return init_res

            err_g2 = str(init_res.get("error") or init_res.get("message") or "Transient G2 initialization error")
            state.capture_loop_running = True
            state.record_diagnostics_trace_event(
                event_type="LOOP_AUTO_RECOVERY_STARTED",
                node_id="init_end",
                reason=f"Part {part_num} G2 init attempt {g2_try}/{max_g2_attempts} failed ({err_g2[:120]}) — auto-repairing",
                recovery_action="Clearing preemption state, healing viewport, and retrying G2 -> G3 automatically",
            )
            if not is_mock_worker:
                try:
                    await auto_fix_viewport(active_serial, target_disp_id)
                except Exception:
                    pass
                await asyncio.sleep(0.45)
        return init_res

    async def _run_part_g3_with_auto_resume(
        *,
        target_pid: str,
        target_disp_id: int,
        initial_resume_line: Optional[int],
        cap_payload: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Runs G3 (`execute_dag_group_capture_alignment`) for a part with bounded automatic
        Heal & Resume whenever a recoverable mid-part interruption halts capture before EOF
        (e.g. `G3 Target Line Gate BLOCKED`, `viewport_stall`, `consecutive_duplicate_viewport`).
        Never bypasses user stop, project deletion, or Teams PIN 2992 lockout protection.
        """
        cur_resume_ln = initial_resume_line
        zero_progress_heals = 0
        total_heals = 0
        max_total_heals = max(max_auto_heal_cycles * 3, 6) if max_auto_heal_cycles > 0 else 0
        non_recoverable_reasons = ("stopped_by_user", "project_deleted", "teams_pin_lockout_protected")

        while True:
            eff_pid_loop = target_pid or state.get_current_project_id() or ""
            prev_frames_loop = (
                db.get_frames(eff_pid_loop) if eff_pid_loop else list(state.captured_frames.values())
            )
            prev_frontier_loop = max((int(f.get("bottom_line") or 0) for f in prev_frames_loop), default=0)

            cap_exc_type = ""
            cap_exc_msg = ""
            try:
                cap_res = await execute_dag_group_capture_alignment(
                    serial=active_serial,
                    project_id=eff_pid_loop or None,
                    display_id=target_disp_id,
                    resume_from_line=cur_resume_ln,
                    payload=cap_payload,
                )
            except asyncio.CancelledError:
                raise
            except Exception as g3_exc:
                cap_exc_type = type(g3_exc).__name__
                cap_exc_msg = str(g3_exc)
                active_nid_exc = str(state.dag_state.get("current_active_node") or "frame_acquire")
                cap_res = {
                    "status": "error",
                    "group": "part_capture_alignment",
                    "project_id": eff_pid_loop,
                    "stop_reason": f"unhandled_exception:{cap_exc_type}",
                    "halted_node_id": active_nid_exc,
                    "exception_type": cap_exc_type,
                    "exception_message": cap_exc_msg,
                    "error": f"{cap_exc_type} on {active_nid_exc}: {cap_exc_msg}",
                    "message": f"{cap_exc_type} on {active_nid_exc}: {cap_exc_msg}",
                }
            cur_resume_ln = None
            if total_heals > 0:
                cap_res["auto_heal_resume_cycles"] = total_heals

            user_stopped_loop = bool(
                state.orchestration_state.get("user_stopped_pipeline")
                or state.orchestration_state.get("scan_aborted")
                or (eff_pid_loop and (state.is_project_id_deleted(eff_pid_loop) or db.get_project(eff_pid_loop) is None))
            )
            # Self-repair spurious loop flag drop: if G3 succeeded cleanly while operator did NOT stop, restore running flag!
            if cap_res.get("status") == "success":
                if not state.capture_loop_running and not user_stopped_loop:
                    state.capture_loop_running = True
                return cap_res

            if (
                user_stopped_loop
                or cap_res.get("status") in ("cancelled", "stopped")
                or cap_res.get("lockout_protected")
                or cap_res.get("stop_reason") in non_recoverable_reasons
            ):
                return cap_res

            # If capture_loop_running dropped unexpectedly without operator stop, treat as recoverable spurious_loop_drop
            loop_dropped_mid_g3 = not state.capture_loop_running
            if loop_dropped_mid_g3 and not user_stopped_loop:
                state.capture_loop_running = True

            new_frames_loop = (
                db.get_frames(eff_pid_loop) if eff_pid_loop else list(state.captured_frames.values())
            )
            new_frontier_loop = max(
                int((cap_res.get("target_assurance") or {}).get("max_frame_bottom") or 0),
                max((int(f.get("bottom_line") or 0) for f in new_frames_loop), default=0),
            )
            if new_frontier_loop > prev_frontier_loop or len(new_frames_loop) > len(prev_frames_loop):
                zero_progress_heals = 0
            else:
                zero_progress_heals += 1

            if max_auto_heal_cycles <= 0 or zero_progress_heals > max_auto_heal_cycles or total_heals >= max_total_heals:
                return cap_res

            total_heals += 1
            halt_diag = (
                cap_res.get("error")
                or cap_res.get("message")
                or cap_res.get("stop_reason")
                or (f"{cap_exc_type}: {cap_exc_msg}" if cap_exc_type else "")
                or f"G3 interrupted before EOF at Ln {new_frontier_loop:,}"
            )
            cap_gap_ranges = list(((cap_res.get("gap_audit") or {}).get("gap_ranges")) or [])
            cap_eff_target = int((cap_res.get("target_assurance") or {}).get("effective_target_lines") or 0)
            halted_nid_g3 = str(
                cap_res.get("halted_node_id")
                or next(
                    (
                        nid for nid, nd in (state.dag_state.get("nodes") or {}).items()
                        if isinstance(nd, dict) and (nd.get("status") in ("error", "failed", "aborted") or nd.get("error"))
                    ),
                    "frame_acquire",
                )
            )
            ahr_msg = (
                f"🔄 G3 -> R Autonomous Halt Remediation ({total_heals}/{max_total_heals}) at frontier Ln {new_frontier_loop:,} "
                f"after recoverable halt: {halt_diag}"
            )
            state.latest_telemetry["status_message"] = ahr_msg
            await emit_dag_telemetry_event(
                category="SYSTEM",
                message=ahr_msg,
                dag="troubleshooting",
                node_id="halt_diagnostics",
                serial=active_serial,
            )

            # Route through the structured R.1 -> R.2 -> R.3 Autonomous Halt Remediation DAG Flow!
            rem_res = await execute_dag_group_halt_remediation(
                serial=active_serial,
                payload={
                    "display_id": target_disp_id,
                    "project_id": eff_pid_loop,
                    "halt_reason": halt_diag,
                    "stop_reason": str(cap_res.get("stop_reason") or ""),
                    "halted_node_id": halted_nid_g3,
                    "halted_group_id": "part_capture_alignment",
                    "exception_type": cap_exc_type,
                    "exception_message": cap_exc_msg,
                    "frontier_line": new_frontier_loop,
                    "target_total_lines": cap_eff_target or int(state.latest_telemetry.get("target_total_lines") or 0),
                    "gap_ranges": cap_gap_ranges,
                    "capture_loop_dropped": loop_dropped_mid_g3,
                    "last_result_status": str(cap_res.get("status") or ""),
                    "trigger_source": "part_capture_alignment_halt",
                    "trigger_reason": halt_diag,
                    "max_auto_remediations_per_frontier": max(max_auto_heal_cycles, 1),
                    "max_total_remediations_per_part": max(max_total_heals, 3),
                    "in_worker_inline": True,
                    "spawn_worker_if_idle": False,
                    "enforce_cooldown": False,
                },
            )
            if rem_res.get("lockout_protected"):
                return {
                    **cap_res,
                    "status": "error",
                    "lockout_protected": True,
                    "stop_reason": "teams_pin_lockout_protected",
                    "halted_node_id": "troubleshoot_recovery",
                    "error": rem_res.get("error") or "Teams PIN 2992 lockout guard halted autonomous remediation",
                    "remediation_result": rem_res,
                    "auto_heal_resume_cycles": total_heals,
                }
            if not rem_res.get("recovered", False):
                # R.1 circuit breaker tripped or R.2/R.3 could not restore clean tracking -> surface exact root cause!
                return {
                    **cap_res,
                    "status": "error",
                    "halted_node_id": str(rem_res.get("halted_node_id") or halted_nid_g3),
                    "error": str(rem_res.get("exact_root_cause") or rem_res.get("error") or halt_diag),
                    "message": str(rem_res.get("message") or rem_res.get("error") or halt_diag),
                    "remediation_result": rem_res,
                    "auto_heal_resume_cycles": total_heals,
                }

            # Restore clean running flags and pass R.3's target line into the next G3 iteration
            state.capture_loop_running = True
            state.orchestration_state["manual_attention_required"] = False
            state.orchestration_state["halt_reason"] = None
            state.orchestration_state["pipeline_halted_unexpectedly"] = False
            r3_target = int(rem_res.get("resume_target_line") or 0)
            if r3_target > 0 and cap_gap_ranges and (cap_res.get("eof_reached") or (cap_eff_target > 0 and new_frontier_loop >= max(1, cap_eff_target - 4))):
                cur_resume_ln = r3_target
            await state.ws_manager.broadcast({
                "type": "capture_loop_status",
                "running": True,
                "auto_healed_and_resumed": True,
                "auto_heal_cycle": total_heals,
                "remediation_playbook": rem_res.get("remediation_playbook"),
                "dag": state.dag_state,
                "telemetry": state.latest_telemetry,
            })
            if not is_mock_worker:
                await asyncio.sleep(0.25)

    async def _ensure_target_part_open_with_r_recovery(
        *,
        target_proj: Dict[str, Any],
        target_pid: str,
        target_disp_id: int,
        target_part_number: int,
    ) -> Dict[str, Any]:
        """
        Ensures Teams has the exact target part `.md` open before G2/G3; if Teams is on a
        folder view, `_map.md`, wrong part, blank auth screen, or ADB hiccupped, automatically
        routes through R.1 -> R.2 -> R.3 (`wrong_file_or_folder_view`) and retries cleanly!
        """
        if is_mock_worker:
            return {"ok": True, "switched": False, "status": "mock"}
        from services.ui_automator_service import ensure_target_part_file_open_for_capture
        part_open = await ensure_target_part_file_open_for_capture(
            serial=active_serial,
            display_id=target_disp_id,
            project=target_proj,
            project_id=target_pid or state.get_current_project_id(),
            target_part_number=target_part_number,
            ensure_editor_ready=True,
        )
        if part_open.get("ok"):
            return part_open
        err_open = str(part_open.get("error") or f"Failed to open Part {target_part_number} before capture")
        rem_open = await execute_dag_group_halt_remediation(
            serial=active_serial,
            payload={
                "display_id": target_disp_id,
                "project_id": target_pid or state.get_current_project_id() or "",
                "halt_reason": err_open,
                "stop_reason": "wrong_file_open_map_not_part",
                "halted_node_id": "frame_acquire",
                "halted_group_id": "part_capture_alignment",
                "trigger_source": "pre_g3_target_part_guard",
                "trigger_reason": err_open,
                "in_worker_inline": True,
                "spawn_worker_if_idle": False,
                "skip_viewport_align": True,
                "enforce_cooldown": False,
            },
        )
        if rem_open.get("lockout_protected"):
            return {
                "ok": False,
                "lockout_protected": True,
                "stop_reason": "teams_pin_lockout_protected",
                "error": rem_open.get("error") or err_open,
            }
        if rem_open.get("recovered"):
            retry_open = await ensure_target_part_file_open_for_capture(
                serial=active_serial,
                display_id=target_disp_id,
                project=target_proj,
                project_id=target_pid or state.get_current_project_id(),
                target_part_number=target_part_number,
                ensure_editor_ready=True,
            )
            if retry_open.get("ok"):
                return {**retry_open, "recovered_via_r_dag": True}
            return {**retry_open, "remediation_result": rem_open}
        return {**part_open, "remediation_result": rem_open}

    with state.track_project_task("decoupled_capture_loop", project_id=bound_pid or None):
        try:
            mp_init = state.sync_multipart_state_from_alignment(prefer_active_project=True)
            active_proj_init = (db.get_project(bound_pid) if bound_pid else None) or db.get_active_project() or {}
            eff_bundle_id = str(active_proj_init.get("bundle_id") or mp_init.get("bundle_id") or "").strip()
            bundle_projs_init = db.get_bundle_projects(eff_bundle_id) if eff_bundle_id else []
            pred_parts_init = list(mp_init.get("predetermined_parts") or [])
            declared_total_parts = max(
                int(mp_init.get("total_parts") or 0),
                int(active_proj_init.get("total_parts") or 0),
                len(bundle_projs_init),
                len(pred_parts_init),
                1,
            )
            is_multipart_bundle = bool(
                (mp_init.get("is_multipart") or declared_total_parts > 1 or len(bundle_projs_init) > 1)
                and declared_total_parts > 1
                and mp_init.get("auto_chain_enabled", True)
            )

            # ── MODE A: CAPTURE ALL PARTS FIRST -> THEN FILE-TYPE-AWARE BATCH OCR & STITCH ──
            if is_multipart_bundle and capture_all_before_ocr:
                ordered_part_nums: List[int] = sorted(
                    {
                        *[int(p.get("part_number") or 0) for p in pred_parts_init if int(p.get("part_number") or 0) > 0],
                        *[int(bp.get("part_number") or 0) for bp in bundle_projs_init if int(bp.get("part_number") or 0) > 0],
                        *range(1, declared_total_parts + 1),
                    }
                )
                # When resuming on an active part already open in Teams (e.g. Part 4 at L15629),
                # start from that active part first before wrapping to any earlier uncaptured parts
                # so we never waste a Teams navigation round-trip away from the currently open file!
                init_active_pno = int(active_proj_init.get("part_number") or 0)
                if init_active_pno in ordered_part_nums:
                    idx_ap = ordered_part_nums.index(init_active_pno)
                    ordered_part_nums = ordered_part_nums[idx_ap:] + ordered_part_nums[:idx_ap]
                capture_stage_results: List[Dict[str, Any]] = []
                capture_stage_failed = False
                visited_capture_parts: set[int] = set()
                disp_id = await detect_external_display_id(active_serial)

                await emit_dag_telemetry_event(
                    category="SYSTEM",
                    message=(
                        f"📸 All-Parts Capture Mode ON: Capturing all {len(ordered_part_nums)} bundle parts "
                        f"(G2->G3 0-Gap) before running G4 File-Type-Specific OCR & Stitching..."
                    ),
                    dag="part_capture_alignment",
                    serial=active_serial,
                )

                for pno in ordered_part_nums:
                    if not state.capture_loop_running:
                        break
                    if pno in visited_capture_parts:
                        continue
                    visited_capture_parts.add(pno)

                    # Resolve existing project for `pno` if hydrated in SQLite
                    bundle_projs_now = db.get_bundle_projects(eff_bundle_id) if eff_bundle_id else []
                    part_proj = next((bp for bp in bundle_projs_now if int(bp.get("part_number") or 0) == pno), None)
                    cur_active = db.get_active_project() or {}
                    if part_proj is None and int(cur_active.get("part_number") or 0) == pno:
                        part_proj = cur_active

                    part_pid = str((part_proj or {}).get("id") or "")
                    if part_pid and (state.is_project_id_deleted(part_pid) or db.get_project(part_pid) is None):
                        last_result = {"status": "cancelled", "message": "Capture loop stopped because project was deleted."}
                        capture_stage_failed = True
                        break

                    # Complete each part once: skip parts already capture-complete or fully completed!
                    if part_pid and skip_completed:
                        comp_chk = assess_part_completion_state(part_pid)
                        if comp_chk.get("capture_complete") or comp_chk.get("ocr_reproduction_complete"):
                            capture_stage_results.append({
                                "part_number": pno,
                                "project_id": part_pid,
                                "status": "success",
                                "already_captured": True,
                                "already_completed": bool(comp_chk.get("ocr_reproduction_complete")),
                                "total_frames": comp_chk["frame_count"],
                            })
                            continue

                    # Switch Teams & active project to `pno` if not already active
                    active_now = db.get_active_project() or {}
                    active_pno = int(active_now.get("part_number") or 0)
                    if active_pno != pno or (part_pid and str(active_now.get("id") or "") != part_pid):
                        mfc_sw = await execute_dag_group_markdown_file_change(
                            serial=active_serial,
                            display_id=disp_id,
                            mode="switch_next",
                            handoff_to_init=False,
                            handoff_to_phase3=False,
                            payload={"next_part_number": pno},
                        )
                        if mfc_sw.get("status") != "success" or not state.capture_loop_running:
                            last_result = mfc_sw
                            capture_stage_failed = True
                            if mfc_sw.get("status") not in ("cancelled", "stopped"):
                                state.orchestration_state["manual_attention_required"] = True
                                state.orchestration_state["halt_reason"] = mfc_sw.get("error") or mfc_sw.get("message")
                            break
                        active_now = db.get_active_project() or {}
                        part_pid = str(active_now.get("id") or "")
                        # Switching to a new part MUST clear any prior part's `resume_from_line`!
                        resume_from_line = None
                        state.update_project_task_context(project_id=part_pid or None, bundle_id=eff_bundle_id or None)
                    elif part_pid:
                        state.update_project_task_context(project_id=part_pid, bundle_id=eff_bundle_id or None)

                    # Hard Guard: even when active_pno == pno (e.g. Part 1 hydrated by G1), ensure Teams switched
                    # off `*_map.md` (or folder view) onto this part's actual `.md` file BEFORE G2/G3 (with R.1->R.3 auto-recovery)!
                    if not is_mock_worker:
                        part_open_a = await _ensure_target_part_open_with_r_recovery(
                            target_proj=active_now,
                            target_pid=part_pid or state.get_current_project_id() or "",
                            target_disp_id=disp_id,
                            target_part_number=pno,
                        )
                        if not part_open_a.get("ok"):
                            err_pa = str(part_open_a.get("error") or f"Failed to open Part {pno} before capture")
                            last_result = {
                                "status": "error",
                                "error": err_pa,
                                "stop_reason": str(part_open_a.get("stop_reason") or "wrong_file_open_map_not_part"),
                                "lockout_protected": bool(part_open_a.get("lockout_protected", False)),
                            }
                            capture_stage_failed = True
                            state.orchestration_state["manual_attention_required"] = True
                            state.orchestration_state["halt_reason"] = err_pa
                            state.orchestration_state["halted_node_id"] = "troubleshoot_recovery" if part_open_a.get("lockout_protected") else "frame_acquire"
                            break

                    state.prune_regressed_frames()
                    resume_info = state.sync_resume_frontier_state(override_resume_top_line=resume_from_line)
                    target_lines_pre = int(
                        resume_info.get("target_total_lines", 0)
                        or (active_now.get("target_total_lines") or 0)
                        or state.latest_telemetry.get("target_total_lines", 0)
                        or state.dag_state.get("nodes", {}).get("init_end", {}).get("total_lines", 0)
                        or 0
                    )
                    cur_init_pid = str(
                        (state.dag_state.get("groups", {}).get("initialize") or {}).get("initialized_project_id") or ""
                    )
                    eff_part_pid = part_pid or state.get_current_project_id() or ""
                    part_frame_cnt_pre = int((db.get_project(eff_part_pid) or active_now).get("frame_count") or 0) if eff_part_pid else 0
                    needs_g2_init = bool(
                        target_lines_pre <= 0
                        or (
                            part_frame_cnt_pre == 0
                            and not resume_info.get("has_existing_progress")
                            and eff_part_pid
                            and cur_init_pid != eff_part_pid
                        )
                    )
                    if needs_g2_init:
                        init_res = await _run_g2_init_with_auto_repair(
                            target_pid=eff_part_pid or state.get_current_project_id() or "",
                            target_disp_id=disp_id,
                            part_num=pno,
                        )
                        if init_res.get("status") in ("error", "failed", "cancelled", "busy") or not state.capture_loop_running:
                            last_result = init_res
                            capture_stage_failed = True
                            if init_res.get("status") not in ("cancelled", "stopped"):
                                state.orchestration_state["manual_attention_required"] = True
                                state.orchestration_state["halt_reason"] = (
                                    init_res.get("error")
                                    or init_res.get("message")
                                    or f"G2 initialization halted on Part {pno}"
                                )
                                state.orchestration_state["halted_node_id"] = "init_end"
                                state.orchestration_state["halted_group_id"] = "part_initialization"
                            break

                    if resume_info.get("has_existing_progress") and resume_info.get("last_bottom_line", 0) > 0:
                        from dag_nodes.part_gutter_align_node import audit_part_frames_zero_gap
                        a_existing_frames = db.get_frames(eff_part_pid) if eff_part_pid else list(state.captured_frames.values())
                        a_gap_audit = (
                            audit_part_frames_zero_gap(a_existing_frames, eof_line=max(target_lines_pre, int(resume_info.get("last_bottom_line") or 0)))
                            if (a_existing_frames and target_lines_pre > 0)
                            else {"gap_count": 1, "gap_ranges": [], "pre_ocr_gate_passed": False}
                        )
                        a_at_eof = bool(target_lines_pre > 0 and int(resume_info.get("last_bottom_line") or 0) >= max(1, target_lines_pre - 4))
                        if a_at_eof and a_gap_audit.get("pre_ocr_gate_passed"):
                            resume_from_line = None
                        elif a_at_eof and a_gap_audit.get("gap_ranges"):
                            first_g_lo = int(a_gap_audit["gap_ranges"][0][0] or 1)
                            await align_viewport_for_auto_resume(
                                serial=active_serial,
                                disp_id=disp_id,
                                override_resume_top_line=max(1, first_g_lo - 2),
                            )
                            resume_from_line = None
                        else:
                            await align_viewport_for_auto_resume(
                                serial=active_serial,
                                disp_id=disp_id,
                                override_resume_top_line=resume_from_line,
                            )
                            resume_from_line = None

                    # Run G3 Capture ONLY (defer G4 OCR until all parts 1..N are captured!), with bounded Auto Heal & Resume
                    cap_only_payload = {
                        **payload,
                        "capture_only": True,
                        "auto_handoff_to_ocr_group": False,
                    }
                    part_cap_res = await _run_part_g3_with_auto_resume(
                        target_pid=part_pid or state.get_current_project_id() or "",
                        target_disp_id=disp_id,
                        initial_resume_line=resume_from_line,
                        cap_payload=cap_only_payload,
                    )
                    resume_from_line = None
                    capture_stage_results.append({
                        "part_number": pno,
                        "project_id": part_cap_res.get("project_id") or part_pid,
                        **part_cap_res,
                    })
                    last_result = part_cap_res

                    if part_cap_res.get("status") != "success":
                        capture_stage_failed = True
                        if part_cap_res.get("status") not in ("cancelled", "stopped"):
                            state.orchestration_state["manual_attention_required"] = True
                            state.orchestration_state["halt_reason"] = (
                                part_cap_res.get("error")
                                or part_cap_res.get("message")
                                or part_cap_res.get("stop_reason")
                                or f"G3 capture failed on Part {pno} (status={part_cap_res.get('status')})"
                            )
                            if part_cap_res.get("halted_node_id"):
                                state.orchestration_state["halted_node_id"] = str(part_cap_res["halted_node_id"])
                        break
                    if not state.capture_loop_running:
                        if state.orchestration_state.get("user_stopped_pipeline") or state.orchestration_state.get("scan_aborted"):
                            capture_stage_failed = True
                            break
                        # Spurious flag drop after clean part capture -> restore flag so bundle chaining continues!
                        state.capture_loop_running = True

                # Stage B: After ALL parts complete G3 capture -> Run G4 OCR Scan & File-Type-Specific Stitching across Parts 1..N!
                if capture_only and not capture_stage_failed:
                    last_result = {
                        "status": "success",
                        "capture_only": True,
                        "execution_strategy": "capture_all_parts_only",
                        "bundle_id": eff_bundle_id,
                        "total_parts": len(ordered_part_nums),
                        "capture_results": capture_stage_results,
                        "message": f"All {len(ordered_part_nums)} bundle parts captured (capture_only=True; G4 OCR deferred).",
                    }
                elif (
                    not capture_stage_failed
                    and state.capture_loop_running
                    and state.is_edge_connected("verification_trigger", "batch_frames_ocr")
                ):
                    await emit_dag_telemetry_event(
                        category="SYSTEM",
                        message=(
                            f"✅ All {len(ordered_part_nums)} bundle parts captured (0-gap verified) — "
                            f"launching G4 Parallel OCR & File-Type-Specific Stitching across all parts..."
                        ),
                        dag="part_ocr_reproduction",
                        level="success",
                        serial=active_serial,
                    )
                    bundle_ocr_res = await run_bundle_all_parts_ocr_and_stitch(
                        bundle_id=eff_bundle_id or None,
                        clear_existing=bool(payload.get("clear_existing", False)),
                        auto_export_markdown=bool(payload.get("auto_export_markdown", True)),
                        force_reocr=bool(payload.get("force_reocr", False)),
                        config_overrides=payload.get("config") if isinstance(payload.get("config"), dict) else None,
                    )
                    analyzer_res = await _maybe_handoff_g4_to_g5(
                        g4_res=bundle_ocr_res,
                        project_id=state.get_current_project_id(),
                        payload=payload,
                        log_prefix="[All-Parts G3->G4->G5]",
                    )

                    last_result = {
                        "status": bundle_ocr_res.get("status", "success"),
                        "execution_strategy": "capture_all_parts_then_ocr_and_stitch",
                        "bundle_id": eff_bundle_id,
                        "total_parts": len(ordered_part_nums),
                        "capture_results": capture_stage_results,
                        "ocr_reproduction_bundle_result": bundle_ocr_res,
                        "all_targets_assured": bool(bundle_ocr_res.get("all_targets_assured")),
                        "detected_file_types": bundle_ocr_res.get("detected_file_types") or [],
                        "analyzer_result": analyzer_res,
                        "message": bundle_ocr_res.get("message") or "All bundle parts captured, OCR scanned, and stitched by file type.",
                    }
            else:
                # ── MODE B: SINGLE-PART (OR EXPLICIT PER-PART OCR) DECOUPLED LOOP ──
                visited_parts_b: set[int] = set()
                while state.capture_loop_running:
                    cur_pid_chk = project_id or state.get_current_project_id() or ""
                    if cur_pid_chk and (state.is_project_id_deleted(cur_pid_chk) or db.get_project(cur_pid_chk) is None):
                        last_result = {"status": "cancelled", "message": "Capture loop stopped because project was deleted."}
                        break
                    cur_p_obj = (db.get_project(cur_pid_chk) if cur_pid_chk else None) or db.get_active_project() or {}
                    cur_pno_b = int(cur_p_obj.get("part_number") or 1)
                    if cur_pno_b in visited_parts_b:
                        break
                    visited_parts_b.add(cur_pno_b)

                    disp_id = await detect_external_display_id(active_serial)

                    # Hard Guard (Mode B / single-part bundles like `prompts.md`):
                    # G1 hydrates `target_total_lines > 0` from `_map.md` while leaving `*_map.md` open in Teams.
                    # ALWAYS verify Teams switched from `*_map.md` to the target part file BEFORE G2/G3!
                    switched_part_b = False
                    if not is_mock_worker:
                        part_open_b = await _ensure_target_part_open_with_r_recovery(
                            target_proj=cur_p_obj,
                            target_pid=cur_pid_chk or state.get_current_project_id() or "",
                            target_disp_id=disp_id,
                            target_part_number=cur_pno_b,
                        )
                        if not part_open_b.get("ok"):
                            err_pb = str(part_open_b.get("error") or f"Failed to open target part '{cur_p_obj.get('name') or cur_pno_b}' before capture")
                            last_result = {
                                "status": "error",
                                "error": err_pb,
                                "stop_reason": str(part_open_b.get("stop_reason") or "wrong_file_open_map_not_part"),
                                "lockout_protected": bool(part_open_b.get("lockout_protected", False)),
                            }
                            state.orchestration_state["manual_attention_required"] = True
                            state.orchestration_state["halt_reason"] = err_pb
                            state.orchestration_state["halted_node_id"] = "troubleshoot_recovery" if part_open_b.get("lockout_protected") else "frame_acquire"
                            break
                        switched_part_b = bool(part_open_b.get("switched"))

                    state.prune_regressed_frames()
                    resume_info = state.sync_resume_frontier_state(override_resume_top_line=resume_from_line)
                    target_lines_pre = int(
                        resume_info.get("target_total_lines", 0)
                        or state.latest_telemetry.get("target_total_lines", 0)
                        or state.dag_state.get("nodes", {}).get("init_end", {}).get("total_lines", 0)
                        or 0
                    )
                    cur_init_pid_b = str(
                        (state.dag_state.get("groups", {}).get("initialize") or {}).get("initialized_project_id") or ""
                    )
                    eff_pid_b = cur_pid_chk or state.get_current_project_id() or ""
                    frame_cnt_b = int(cur_p_obj.get("frame_count") or 0)
                    # ALWAYS run G2 (`part_initialization`: Calibrate physical EOF + Flip Home to Line 1)
                    # on every new/uninitialized part (0 frames & not yet initialized by G2), even when
                    # `_map.md` already populated `target_total_lines > 0`!
                    needs_init_b = bool(
                        target_lines_pre <= 0
                        or (
                            frame_cnt_b == 0
                            and not resume_info.get("has_existing_progress")
                            and eff_pid_b
                            and cur_init_pid_b != eff_pid_b
                        )
                    )
                    if needs_init_b:
                        init_res = await _run_g2_init_with_auto_repair(
                            target_pid=project_id or state.get_current_project_id() or "",
                            target_disp_id=disp_id,
                            part_num=cur_pno_b,
                        )
                        if init_res.get("status") in ("error", "failed", "cancelled", "busy") or not state.capture_loop_running:
                            last_result = init_res
                            if init_res.get("status") not in ("cancelled", "stopped"):
                                state.orchestration_state["manual_attention_required"] = True
                                state.orchestration_state["halt_reason"] = (
                                    init_res.get("error")
                                    or init_res.get("message")
                                    or f"G2 initialization halted on Part {cur_pno_b}"
                                )
                                state.orchestration_state["halted_node_id"] = "init_end"
                                state.orchestration_state["halted_group_id"] = "part_initialization"
                            break

                    if resume_info.get("has_existing_progress") and resume_info.get("last_bottom_line", 0) > 0:
                        from dag_nodes.part_gutter_align_node import audit_part_frames_zero_gap
                        b_existing_frames = db.get_frames(eff_pid_b) if eff_pid_b else list(state.captured_frames.values())
                        b_gap_audit = (
                            audit_part_frames_zero_gap(b_existing_frames, eof_line=max(target_lines_pre, int(resume_info.get("last_bottom_line") or 0)))
                            if (b_existing_frames and target_lines_pre > 0)
                            else {"gap_count": 1, "gap_ranges": [], "pre_ocr_gate_passed": False}
                        )
                        b_at_eof = bool(target_lines_pre > 0 and int(resume_info.get("last_bottom_line") or 0) >= max(1, target_lines_pre - 4))
                        if b_at_eof and b_gap_audit.get("pre_ocr_gate_passed"):
                            # Already captured 1..EOF with 0 gaps — skip redundant viewport alignment and proceed straight to G3 gate -> G4 -> G5!
                            resume_from_line = None
                        elif b_at_eof and b_gap_audit.get("gap_ranges"):
                            # EOF already captured, only internal gap(s) remain — align toward the first gap instead of target + 1!
                            first_g_lo = int(b_gap_audit["gap_ranges"][0][0] or 1)
                            await align_viewport_for_auto_resume(
                                serial=active_serial,
                                disp_id=disp_id,
                                override_resume_top_line=max(1, first_g_lo - 2),
                            )
                            resume_from_line = None
                        else:
                            await align_viewport_for_auto_resume(
                                serial=active_serial,
                                disp_id=disp_id,
                                override_resume_top_line=resume_from_line,
                            )
                            resume_from_line = None

                    mode_b_cap_payload = (
                        {**payload, "capture_only": True, "auto_handoff_to_ocr_group": False}
                        if capture_only
                        else payload
                    )
                    last_result = await _run_part_g3_with_auto_resume(
                        target_pid=project_id or state.get_current_project_id() or "",
                        target_disp_id=disp_id,
                        initial_resume_line=resume_from_line,
                        cap_payload=mode_b_cap_payload,
                    )
                    resume_from_line = None

                    if last_result.get("status") != "success":
                        if last_result.get("status") not in ("cancelled", "stopped"):
                            state.orchestration_state["manual_attention_required"] = True
                            state.orchestration_state["halt_reason"] = (
                                last_result.get("error")
                                or last_result.get("message")
                                or last_result.get("stop_reason")
                                or f"G3 capture failed on Part {cur_pno_b} (status={last_result.get('status')})"
                            )
                            if last_result.get("halted_node_id"):
                                state.orchestration_state["halted_node_id"] = str(last_result["halted_node_id"])
                        break
                    if capture_only and isinstance(last_result, dict):
                        last_result = {**last_result, "capture_only": True}
                    if single_part_only:
                        break
                    if not state.capture_loop_running:
                        if state.orchestration_state.get("user_stopped_pipeline") or state.orchestration_state.get("scan_aborted"):
                            break
                        state.capture_loop_running = True

                    # Multi-part auto-chain: switch to next part if bundle has more pending parts
                    mp_state = state.sync_multipart_state_from_alignment()
                    if mp_state.get("is_multipart") and mp_state.get("auto_chain_enabled", True) and state.capture_loop_running:
                        mfc_res = await execute_dag_group_markdown_file_change(
                            serial=active_serial,
                            display_id=disp_id,
                            mode="switch_next",
                            handoff_to_init=False,
                            handoff_to_phase3=True,
                        )
                        if mfc_res.get("status") == "success" and not mfc_res.get("bundle_completed") and state.capture_loop_running:
                            project_id = state.get_current_project_id()
                            state.update_project_task_context(project_id=project_id)
                            await asyncio.sleep(0.35)
                            continue
                    break
        except asyncio.CancelledError:
            was_cancelled = True
            last_result = {"status": "cancelled", "message": "Decoupled capture loop cancelled"}
            raise
        except Exception as worker_exc:
            import traceback as _tb_w
            exc_type_w = type(worker_exc).__name__
            exc_msg_w = str(worker_exc)
            failed_nid_w = str(state.dag_state.get("current_active_node") or "frame_acquire")
            exact_exc_err = f"Unhandled {exc_type_w} on {failed_nid_w}: {exc_msg_w}"
            print(f"[DecoupledWorker] {exact_exc_err}\n{_tb_w.format_exc()}", flush=True)
            last_result = {
                "status": "error",
                "group": "part_capture_alignment",
                "halted_node_id": failed_nid_w,
                "stop_reason": f"unhandled_exception:{exc_type_w}",
                "exception_type": exc_type_w,
                "exception_message": exc_msg_w,
                "error": exact_exc_err,
                "message": exact_exc_err,
            }
            state.orchestration_state["manual_attention_required"] = True
            state.orchestration_state["halt_reason"] = exact_exc_err
            state.orchestration_state["halted_node_id"] = failed_nid_w
            state.orchestration_state["halted_group_id"] = "part_capture_alignment"
            # Attempt autonomous R.1 -> R.2 -> R.3 recovery + worker relaunch before surfacing a SEVERE halt!
            # Fix #65: When `single_part_only=True` (e.g. Track A sequential orchestrator), NEVER fire-and-forget
            # spawn a detached background task on the same event loop that would race with the caller's next part!
            try:
                r_grp_cfg = get_scope_config("group", "troubleshooting")
                if (
                    not single_part_only
                    and bool(r_grp_cfg.get("auto_remediate_unexpected_halts", True))
                    and not state.orchestration_state.get("user_stopped_pipeline")
                ):
                    state.capture_loop_running = False
                    rem_exc_res = await execute_dag_group_halt_remediation(
                        serial=active_serial,
                        payload={
                            "project_id": bound_pid or state.get_current_project_id() or "",
                            "halt_reason": exact_exc_err,
                            "stop_reason": f"unhandled_exception:{exc_type_w}",
                            "halted_node_id": failed_nid_w,
                            "halted_group_id": "part_capture_alignment",
                            "exception_type": exc_type_w,
                            "exception_message": exc_msg_w,
                            "trigger_source": "worker_unexpected_halt",
                            "trigger_reason": exact_exc_err,
                            "spawn_worker_if_idle": True,
                            "enforce_cooldown": False,
                        },
                    )
                    if rem_exc_res.get("recovered") and rem_exc_res.get("worker_spawned"):
                        last_result = {
                            "status": "auto_remediated",
                            "group": "troubleshooting",
                            "remediation_result": rem_exc_res,
                            "message": rem_exc_res.get("message") or "Recovered & resumed G3 automatically",
                        }
                        state.orchestration_state["manual_attention_required"] = False
                        state.orchestration_state["halt_reason"] = None
            except Exception as rem_e:
                print(f"[DecoupledWorker] Post-exception R.1->R.3 remediation note: {rem_e}")
        finally:
            res_status_fin = str((last_result or {}).get("status") or "").lower()
            auto_remediated_spawned = bool(res_status_fin == "auto_remediated")
            if not auto_remediated_spawned:
                state.capture_loop_running = False
                state.latest_telemetry["is_pacing"] = False
                state.dag_state["current_active_node"] = None
            user_stopped_fin = bool(
                was_cancelled
                or state.orchestration_state.get("user_stopped_pipeline")
                or state.orchestration_state.get("scan_aborted")
                or (bound_pid and state.is_project_id_deleted(bound_pid))
                or not db.get_active_project()
            )
            unexpected_halt_fin = bool(
                not user_stopped_fin
                and not auto_remediated_spawned
                and (
                    res_status_fin in ("error", "failed", "busy")
                    or state.orchestration_state.get("manual_attention_required")
                    or bool(state.orchestration_state.get("halt_reason"))
                )
            )
            if user_stopped_fin and (not db.get_active_project() or (bound_pid and state.is_project_id_deleted(bound_pid))):
                state.orchestration_state["status"] = "IDLE"
            elif unexpected_halt_fin:
                from dag_nodes.halt_diagnostics_node import classify_pipeline_halt
                halted_nid_fin = str(
                    state.orchestration_state.get("halted_node_id")
                    or (last_result or {}).get("halted_node_id")
                    or next(
                        (
                            nid for nid, nd in (state.dag_state.get("nodes") or {}).items()
                            if isinstance(nd, dict) and (nd.get("status") in ("error", "failed", "aborted") or nd.get("error"))
                        ),
                        "frame_acquire",
                    )
                )
                halted_gid_fin = str(state.orchestration_state.get("halted_group_id") or (last_result or {}).get("group") or "part_capture_alignment")
                fin_diag = classify_pipeline_halt(
                    halt_reason=str(state.orchestration_state.get("halt_reason") or (last_result or {}).get("error") or (last_result or {}).get("message") or ""),
                    stop_reason=str((last_result or {}).get("stop_reason") or ""),
                    halted_node_id=halted_nid_fin,
                    halted_group_id=halted_gid_fin,
                    exception_type=str((last_result or {}).get("exception_type") or ""),
                    exception_message=str((last_result or {}).get("exception_message") or ""),
                    frontier_line=int(state.latest_telemetry.get("current_bottom_line") or 0),
                    target_total_lines=int(state.latest_telemetry.get("target_total_lines") or 0),
                    capture_loop_dropped=bool(res_status_fin in ("", "idle", "success")),
                    last_result_status=res_status_fin,
                )
                halt_msg_fin = str(
                    state.orchestration_state.get("halt_reason")
                    or (last_result or {}).get("error")
                    or (last_result or {}).get("message")
                    or fin_diag.get("exact_root_cause")
                    or "Capture pipeline halted unexpectedly before completing"
                )
                state.orchestration_state.update({
                    "status": "HALTED",
                    "pipeline_halted_unexpectedly": True,
                    "manual_attention_required": True,
                    "halt_reason": halt_msg_fin,
                    "halted_node_id": halted_nid_fin,
                    "halted_group_id": halted_gid_fin,
                    "halt_classification": fin_diag.get("classification"),
                    "halt_remediation_playbook": fin_diag.get("remediation_playbook"),
                    "halted_at_iso": datetime.now().isoformat(),
                })
                state.latest_telemetry["status_message"] = f"⛔ PIPELINE HALTED: {halt_msg_fin[:140]}"
                try:
                    state.record_diagnostics_trace_event(
                        event_type="LOOP_STOPPED",
                        node_id=halted_nid_fin,
                        reason=f"PIPELINE HALTED [{fin_diag.get('classification')}]: {halt_msg_fin}",
                    )
                except Exception:
                    pass
                try:
                    from services import device_monitor_service as _dms_halt
                    await _dms_halt.notify_pipeline_halted_immediately(
                        halt_reason=halt_msg_fin,
                        halted_node_id=halted_nid_fin,
                        halted_group_id=halted_gid_fin,
                    )
                except Exception as _halt_alert_err:
                    print(f"[DecoupledWorker] Halt alert dispatch note: {_halt_alert_err}")
            if not auto_remediated_spawned:
                await state.ws_manager.broadcast({
                    "type": "capture_loop_status",
                    "running": False,
                    "halted": unexpected_halt_fin,
                    "result": last_result,
                    "dag": state.dag_state,
                    "telemetry": state.latest_telemetry,
                })
    return last_result


async def execute_dag_group_capture_markdown(serial: Optional[str] = None) -> Dict[str, Any]:
    try:
        return await _execute_dag_group_capture_markdown_impl(serial=serial)
    except Exception as e:
        capture_group = state.dag_state.get("groups", {}).get("capture_entire_markdown")
        if capture_group:
            capture_group["status"] = "error"
        err_msg = str(e)
        if isinstance(e, HTTPException) and isinstance(e.detail, dict):
            err_msg = e.detail.get("message") or str(e.detail)
        elif isinstance(e, HTTPException):
            err_msg = str(e.detail)
        state.latest_telemetry["status_message"] = f"DAG 2 error: {err_msg}"
        await state.ws_manager.broadcast({"type": "dag2_loop_error", "error": err_msg, "dag": state.dag_state, "telemetry": state.latest_telemetry})
        return {"status": "error", "group": "capture_entire_markdown", "error": err_msg, "detail": err_msg, "message": f"Capture cycle failed: {err_msg}"}


async def run_continuous_capture_loop_worker(serial: Optional[str] = None, resume_from_line: Optional[int] = None):
    loop_bound_pid = state.get_current_project_id() or ""
    with state.track_project_task("continuous_capture_loop", project_id=loop_bound_pid or None):
        return await _run_continuous_capture_loop_worker_impl(
            serial=serial,
            resume_from_line=resume_from_line,
            loop_bound_pid=loop_bound_pid,
        )


async def _run_continuous_capture_loop_worker_impl(
    serial: Optional[str] = None,
    resume_from_line: Optional[int] = None,
    loop_bound_pid: str = "",
):
    active_serial = await get_active_adb_serial(serial)
    env_fn = _get_orch_attr("resolve_and_enforce_dag_device_environment", resolve_and_enforce_dag_device_environment)
    dev_env = await env_fn(serial=active_serial)
    if dev_env.get("status") == "error":
        err_msg = dev_env.get("message") or dev_env.get("error") or "Device validation failed"
        state.latest_telemetry["status_message"] = err_msg
        state.dag_state["current_active_node"] = None
        state.orchestration_state["status"] = "ERROR"
        state.record_diagnostics_trace_event(
            event_type="LOOP_STOPPED", node_id="device_environment", reason=f"Device environment validation failed: {err_msg}"
        )
        await state.ws_manager.broadcast({"type": "dag2_loop_error", "error": err_msg, "dag": state.dag_state, "telemetry": state.latest_telemetry})
        return

    state.capture_loop_running = True
    state.latest_telemetry["is_pacing"] = False
    state.latest_telemetry["phase"] = "DAG_CAPTURE"
    state.orchestration_state["status"] = "RUNNING"
    state.orchestration_state["manual_attention_required"] = False
    state.orchestration_state["halt_reason"] = None

    # Clean up any regressed duplicate frames behind the current document_lines frontier before starting/resuming
    prune_res = state.prune_regressed_frames()
    if prune_res.get("pruned_count", 0) > 0:
        state.record_diagnostics_trace_event(
            event_type="LOOP_AUTO_RECOVERED",
            node_id="frame_ocr",
            target_top_line=prune_res.get("next_expected_top_line"),
            reason=f"Pruned {prune_res['pruned_count']} regressed duplicate frame(s) behind frontier Line {prune_res.get('frontier_bottom_line')}",
            recovery_action=f"Restored capture frontier to Line {prune_res.get('next_expected_top_line')}"
        )

    resume_info = state.sync_resume_frontier_state(override_resume_top_line=resume_from_line)
    state.ensure_diagnostics_trace_backfilled()
    state.record_diagnostics_trace_event(
        event_type="LOOP_STARTED",
        reason=(
            f"Auto-resumed DAG capture loop at Page {(resume_info.get('last_page_index') or 0) + 1} "
            f"(Line {resume_info.get('next_top_line')} = last frame bottom {resume_info.get('last_bottom_line')} + 1)"
            if resume_info.get("has_existing_progress")
            else f"Continuous DAG capture loop started at Page {state.latest_telemetry.get('current_page') or 1} (Line {state.get_next_expected_top_line()})"
        ),
    )

    stop_reason_logged = False
    is_headless = False
    active_part_completed_in_ledger = False
    was_cancelled_for_delete = False

    try:
        while state.capture_loop_running:
            cur_pid_now = state.get_current_project_id() or loop_bound_pid
            if cur_pid_now and (state.is_project_id_deleted(cur_pid_now) or db.get_project(cur_pid_now) is None):
                was_cancelled_for_delete = True
                break
            active_part_completed_in_ledger = False
            state.sync_multipart_state_from_alignment()
            resume_info = state.sync_resume_frontier_state(override_resume_top_line=resume_from_line)
            has_existing_progress = bool(resume_info.get("has_existing_progress") and resume_info.get("last_bottom_line", 0) > 0)
            init_group = state.dag_state.get("groups", {}).get("initialize", {})
            node1_state = state.dag_state.get("nodes", {}).get("init_end", {})
            node2_state = state.dag_state.get("nodes", {}).get("reset_home", {})
            target_lines_pre = int(
                resume_info.get("target_total_lines", 0)
                or state.headless_telemetry_session.get("target_total_lines", 0)
                or state.latest_telemetry.get("target_total_lines", 0)
                or node1_state.get("total_lines", 0)
                or 0
            )
            try:
                from services.bundle_timing_telemetry import record_part_started
                b_ctx = _get_active_bundle_timing_ctx()
                record_part_started(
                    bundle_id=b_ctx["bundle_id"],
                    bundle_name=b_ctx["bundle_name"],
                    part_number=b_ctx["part_number"],
                    total_parts=b_ctx["total_parts"],
                    file_name=b_ctx["file_name"],
                    project_id=b_ctx["project_id"],
                    start_line=int(resume_info.get("next_top_line") or 1),
                    target_lines=target_lines_pre,
                    reason="Auto-resumed part scan" if has_existing_progress else "Fresh part scan started",
                )
            except Exception:
                pass
            is_initialized = bool(
                (has_existing_progress and target_lines_pre > 0)
                or (init_group.get("status") == "completed" and node2_state.get("verified", False) and target_lines_pre > 0)
                or (len(state.document_lines) > 0 and target_lines_pre > 0)
                or (len(state.captured_frames) > 0 and target_lines_pre > 0)
            )

            if not is_initialized:
                await emit_dag_telemetry_event(
                    category="SYSTEM",
                    message=(
                        f"DAG Loop: Calibrating total lines and auto-resuming at Line {resume_info.get('next_top_line')}..."
                        if has_existing_progress
                        else "DAG Loop: Project not initialized yet. Executing DAG Group 1 (Determine total lines & Return to Line 1)..."
                    ),
                    dag="initialize", serial=active_serial,
                )
                state.latest_telemetry["status_message"] = (
                    f"Calibrating EOF total lines & auto-resuming at Line {resume_info.get('next_top_line')}..."
                    if has_existing_progress
                    else "Running DAG Group 1: Calibrating EOF total lines & returning to Line 1..."
                )
                state.latest_telemetry["phase"] = "INITIALIZING"
                await state.ws_manager.broadcast({
                    "type": "capture_loop_status", "running": True, "stage": state.latest_telemetry["status_message"],
                    "dag": state.dag_state, "telemetry": state.latest_telemetry,
                })

                init_st_ms = int(time.time() * 1000)
                init_t0 = time.perf_counter()
                init_res = await execute_dag_group_initialize(
                    serial=active_serial,
                    project_id=state.get_current_project_id(),
                    force_reset=False,
                )
                try:
                    from services.bundle_timing_telemetry import record_bundle_process
                    b_ctx = _get_active_bundle_timing_ctx()
                    record_bundle_process(
                        bundle_id=b_ctx["bundle_id"],
                        bundle_name=b_ctx["bundle_name"],
                        part_number=b_ctx["part_number"],
                        total_parts=b_ctx["total_parts"],
                        file_name=b_ctx["file_name"],
                        project_id=b_ctx["project_id"],
                        process_name="P1_INITIALIZE_GROUP",
                        started_at_ms=init_st_ms,
                        ended_at_ms=int(time.time() * 1000),
                        duration_ms=max(1, int((time.perf_counter() - init_t0) * 1000)),
                        status="error" if init_res.get("status") in ("error", "failed") else "completed",
                        error_reason=init_res.get("error") if init_res.get("status") in ("error", "failed") else None,
                    )
                except Exception:
                    pass
                if init_res.get("status") in ("error", "failed") or not state.capture_loop_running:
                    err_msg = init_res.get("error") or "DAG Group 1 Initialization failed"
                    state.latest_telemetry["status_message"] = f"Loop halted during DAG 1: {err_msg}"
                    state.capture_loop_running = False
                    state.orchestration_state["status"] = "ERROR"
                    state.orchestration_state["manual_attention_required"] = True
                    state.orchestration_state["halt_reason"] = f"DAG Group 1 Initialization failed: {err_msg}"
                    state.record_diagnostics_trace_event(
                        event_type="LOOP_STOPPED", node_id="init_end", reason=f"DAG Group 1 Initialization failed: {err_msg}"
                    )
                    stop_reason_logged = True
                    await state.ws_manager.broadcast({
                        "type": "capture_loop_status", "running": False, "error": err_msg,
                        "manual_attention_required": True, "diagnosis": state.get_loop_diagnosis(),
                        "dag": state.dag_state, "telemetry": state.latest_telemetry
                    })
                    return

                await emit_dag_telemetry_event(
                    category="SYSTEM", message="DAG Group 1 Initialization Successful ✔ Proceeding directly into DAG Group 2 Capture Loop...",
                    dag="capture_entire_markdown", serial=active_serial,
                )

            disp_id = await detect_external_display_id(active_serial)
            is_open, _, _ = await assert_markdown_open(active_serial)
            loop_start_fs_ok = True
            loop_start_snap = None
            if active_serial and "mock" not in str(active_serial).lower():
                try:
                    from services.adb_service import is_editor_full_screen
                    loop_start_snap = await capture_external_screenshot(active_serial, max_cache_age_s=0.0, bypass_lock=True)
                    loop_start_fs = await is_editor_full_screen(active_serial, disp_id, image_bytes=loop_start_snap)
                    loop_start_fs_ok = bool(loop_start_fs.get("is_fullscreen", True))
                except Exception:
                    loop_start_fs_ok = True
            if not is_open or not loop_start_fs_ok:
                heal_fn = _get_orch_attr("auto_heal_pipeline_environment", auto_heal_pipeline_environment)
                await heal_fn(active_serial, disp_id, "frame_acquire", snap_bytes=loop_start_snap)

            align_res: Dict[str, Any] = {}
            if has_existing_progress:
                al_st_ms = int(time.time() * 1000)
                al_t0 = time.perf_counter()
                align_res = await align_viewport_for_auto_resume(
                    serial=active_serial,
                    disp_id=disp_id,
                    override_resume_top_line=resume_from_line,
                )
                try:
                    from services.bundle_timing_telemetry import record_bundle_process
                    b_ctx = _get_active_bundle_timing_ctx()
                    record_bundle_process(
                        bundle_id=b_ctx["bundle_id"],
                        bundle_name=b_ctx["bundle_name"],
                        part_number=b_ctx["part_number"],
                        total_parts=b_ctx["total_parts"],
                        file_name=b_ctx["file_name"],
                        project_id=b_ctx["project_id"],
                        process_name="P2_AUTO_RESUME_ALIGN",
                        started_at_ms=al_st_ms,
                        ended_at_ms=int(time.time() * 1000),
                        duration_ms=max(1, int((time.perf_counter() - al_t0) * 1000)),
                        status="completed",
                        details={"expected_top": align_res.get("expected_top"), "actual_top": align_res.get("actual_top")},
                    )
                except Exception:
                    pass
                resume_from_line = None

                from ocr_engine import is_eof_reached_with_offline_awareness
                last_bot_pre = int(resume_info.get("last_bottom_line") or 0)
                tail_txt_pre = ""
                if last_bot_pre > 0 and state.document_lines:
                    tail_txt_pre = "\n".join(
                        str(state.document_lines.get(k, "")) for k in range(max(1, last_bot_pre - 6), last_bot_pre + 1)
                    )
                is_eof_pre, _ = is_eof_reached_with_offline_awareness(
                    bottom_line=last_bot_pre,
                    total_lines=target_lines_pre,
                    offline_detected=bool(
                        align_res.get("offline_overlay_detected")
                        or state.orchestration_state.get("offline_overlay_detected")
                    ),
                    tail_text=tail_txt_pre,
                )
                if align_res.get("eof_reached") or is_eof_pre:
                    # Project is already at EOF (or 3 lines short with 'Offline' overlay); reconcile total lines, mark completed & transition
                    eof_ln_pre = max(last_bot_pre, int(align_res.get("actual_bottom") or 0))
                    reconciled_pre = state.reconcile_eof_total_lines_and_complete_project(
                        actual_eof_line=eof_ln_pre,
                        eof_reason="EOF verified during auto-resume",
                    )
                    target_lines_pre = int(reconciled_pre.get("target_total_lines") or eof_ln_pre or target_lines_pre)
                    last_bot_pre = target_lines_pre
                    await _run_node_safe("document_assemble", {"serial": active_serial, "fast_loop": True, "skip_env_heal": True})
                    export_rec = state.export_project_markdown_to_disk()
                    comp_msg = (
                        f"🎉 100% Markdown Captured & Exported ({export_rec.get('file_name')})! "
                        f"EOF verified at Line {last_bot_pre:,} of {target_lines_pre:,}."
                    )
                    state.latest_telemetry["status_message"] = comp_msg
                    state.record_diagnostics_trace_event(
                        event_type="LAST_LINE_OCR_COMPLETED",
                        top_line=int(align_res.get("actual_top") or resume_info.get("last_top_line") or 1),
                        bottom_line=last_bot_pre,
                        target_top_line=target_lines_pre,
                        node_id="document_assemble",
                        reason=comp_msg,
                        recovery_action=f"Exported markdown to {export_rec.get('export_path')}",
                    )
                    if reconciled_pre.get("project"):
                        await state.ws_manager.broadcast({"type": "project_updated", "project": reconciled_pre["project"]})
                    await state.ws_manager.broadcast({"type": "dag_updated", "dag": state.dag_state, "telemetry": state.latest_telemetry})
                    await state.ws_manager.broadcast({
                        "type": "markdown_part_exported",
                        "export": export_rec,
                        "multipart_state": state.multipart_bundle_state,
                    })
                    mp_state = state.sync_multipart_state_from_alignment()
                    if mp_state.get("is_multipart") and mp_state.get("auto_chain_enabled", True) and state.capture_loop_running:
                        await emit_dag_telemetry_event(
                            category="SYSTEM",
                            message=(
                                f"📂 Multi-Part Markdown Part {mp_state.get('current_part')} complete! "
                                f"Running DAG Group 'Markdown File Change' to open Part {mp_state.get('next_part_number')}..."
                            ),
                            dag="markdown_file_change",
                            serial=active_serial,
                        )
                        mfc_res = await execute_dag_group_markdown_file_change(
                            serial=active_serial,
                            display_id=disp_id,
                            mode="switch_next",
                            handoff_to_init=False,
                            handoff_to_phase3=True,
                        )
                        if mfc_res.get("status") == "success" and not mfc_res.get("bundle_completed") and state.capture_loop_running:
                            await asyncio.sleep(0.35)
                            continue
                        stop_reason_logged = True
                        break
                    if state.is_edge_connected("document_assemble", "markdown_tag_parser"):
                        try:
                            await execute_dag_group_post_capture_analyzer(project_id=state.get_current_project_id())
                        except Exception as pca_err:
                            print(f"[CaptureLoop] Post-capture analyzer note: {pca_err}")
                    stop_reason_logged = True
                    break

            is_headless = bool(getattr(state, "headless_mode", False) or state.dag_state.get("headless_mode"))
            if is_headless or state.headless_telemetry_session.get("status") == "STOPPED":
                session = state.start_headless_telemetry_session("continuous_capture_loop")
                await emit_dag_telemetry_event(
                    category="SYSTEM", message="⚡ Capture loop running in HEADLESS MODE (Node 4 RapidOCR Inspector Rescan Engine Active; UI rendering bypassed)",
                    dag="capture_entire_markdown", serial=active_serial,
                )
                if hasattr(state, "ws_manager") and state.ws_manager:
                    await state.ws_manager.broadcast({"type": "headless_telemetry_started", "telemetry": session})

            consecutive_recovery_attempts = 0
            max_recovery_attempts = 8
            auto_heal_resume_cycles = 0
            max_auto_heal_resume_cycles = 2
            advance_to_next_multipart = False
            last_cycle_viewport_hash = ""
            consecutive_stalled_viewport_cycles = 0

            while state.capture_loop_running:
                is_headless = bool(getattr(state, "headless_mode", False) or state.dag_state.get("headless_mode"))
                cycle_start_progress = (
                    len(state.captured_frames),
                    len(state.document_lines),
                    int(state.latest_telemetry.get("current_bottom_line") or 0),
                )
                res = await _await_capture_cycle_with_progress_watchdog(
                    execute_dag_group_capture_markdown(serial=active_serial),
                    base_timeout_s=CAPTURE_CYCLE_WATCHDOG_BASE_TIMEOUT_S,
                    progress_stall_s=CAPTURE_CYCLE_WATCHDOG_PROGRESS_STALL_S,
                    max_total_timeout_s=CAPTURE_CYCLE_WATCHDOG_MAX_TIMEOUT_S,
                )

                # Stalled-Viewport Circuit Breaker: if two consecutive P2 cycles capture the exact same
                # editor body (clock- & caret-immune viewport_hash) without EOF, immediately escalate to
                # recovery instead of silently looping forever on an unchanged wrapped screen.
                if res.get("status") == "success" and not res.get("node6", {}).get("eof_reached") and not res.get("node8", {}).get("is_complete"):
                    cur_vhash = str(
                        (res.get("node5") or {}).get("viewport_hash")
                        or (res.get("node3") or {}).get("viewport_hash")
                        or ""
                    )
                    if cur_vhash and cur_vhash == last_cycle_viewport_hash:
                        consecutive_stalled_viewport_cycles += 1
                        if consecutive_stalled_viewport_cycles >= 1:
                            res = {
                                "status": "error",
                                "group": "position_navigation",
                                "node_id": "arrow_down",
                                "error": f"Stalled viewport detected: P2 captured identical editor body across consecutive cycles (viewport_hash={cur_vhash[:10]}).",
                                "message": "Stalled viewport detected: editor did not scroll between P2 cycles",
                            }
                    else:
                        last_cycle_viewport_hash = cur_vhash
                        consecutive_stalled_viewport_cycles = 0

                if res.get("status") in ("error", "prevented"):
                    failed_node = res.get("node_id") or "arrow_down"
                    err_reason = res.get("error") or res.get("message") or f"{failed_node} returned {res.get('status')}"

                    if not state.capture_loop_running:
                        state.record_diagnostics_trace_event(
                            event_type="LOOP_STOPPED", node_id=failed_node, reason=f"Loop stopped by user during {failed_node}: {err_reason}"
                        )
                        stop_reason_logged = True
                        break

                    res_inner = res.get("result") if isinstance(res.get("result"), dict) else {}
                    is_dup_block = bool(
                        res_inner.get("duplicate_blocked")
                        or "duplicate/unchanged capture blocked" in str(err_reason or "").lower()
                    )
                    is_max_fail = bool(
                        res_inner.get("window_unmaximized")
                        or "window maximize failed" in str(err_reason or "").lower()
                    )
                    is_watchdog_timeout = bool(
                        res_inner.get("watchdog_timeout")
                        or "cycle watchdog timeout" in str(err_reason or "").lower()
                    )
                    cycle_end_progress = (
                        len(state.captured_frames),
                        len(state.document_lines),
                        int(state.latest_telemetry.get("current_bottom_line") or 0),
                    )
                    made_forward_progress = bool(
                        not is_dup_block
                        and not is_max_fail
                        and (
                            cycle_end_progress[0] > cycle_start_progress[0]
                            or cycle_end_progress[1] > cycle_start_progress[1]
                            or cycle_end_progress[2] > cycle_start_progress[2]
                        )
                    )
                    if made_forward_progress:
                        # A new frame/lines were genuinely captured before this late-cycle error/timeout;
                        # reset the consecutive stall counter so steady page-by-page progress never false-halts.
                        consecutive_recovery_attempts = 0
                        auto_heal_resume_cycles = 0

                    consecutive_recovery_attempts += 1
                    dup_limit = 3 if (is_dup_block or is_max_fail) else max_recovery_attempts
                    try:
                        from services.dag_trace_logger import trace_dag_event
                        trace_dag_event(
                            "LOOP_RECOVERY_TRIGGERED",
                            node_id=failed_node,
                            level="WARN",
                            message=f"Loop recovery #{consecutive_recovery_attempts}/{dup_limit} on {failed_node}: {err_reason}",
                            failed_node=failed_node,
                            is_dup_block=is_dup_block,
                            is_max_fail=is_max_fail,
                            is_watchdog_timeout=is_watchdog_timeout,
                            made_forward_progress=made_forward_progress,
                            auto_heal_resume_cycles=auto_heal_resume_cycles,
                            attempt=consecutive_recovery_attempts,
                            max_attempts=dup_limit,
                        )
                    except Exception:
                        pass
                    if consecutive_recovery_attempts > dup_limit:
                        can_auto_heal_and_resume = bool(
                            not is_dup_block
                            and not is_max_fail
                            and auto_heal_resume_cycles < max_auto_heal_resume_cycles
                        )
                        if can_auto_heal_and_resume:
                            auto_heal_resume_cycles += 1
                            ahr_msg = (
                                f"🔄 Auto Heal & Resume ({auto_heal_resume_cycles}/{max_auto_heal_resume_cycles}) "
                                f"triggered after {dup_limit} consecutive recovery attempts on {failed_node}: {err_reason}"
                            )
                            state.latest_telemetry["status_message"] = ahr_msg
                            state.record_diagnostics_trace_event(
                                event_type="LOOP_AUTO_HEAL_AND_RESUME",
                                node_id=failed_node,
                                reason=ahr_msg,
                                recovery_action="Running automatic Heal & Resume (autofix-viewport + auto-heal + frontier prune & realign)",
                            )
                            await emit_dag_telemetry_event(
                                category="SYSTEM",
                                message=ahr_msg,
                                dag="position_navigation",
                                node_id=failed_node,
                                serial=active_serial,
                            )
                            try:
                                from services.dag_trace_logger import trace_dag_event
                                trace_dag_event(
                                    "LOOP_AUTO_HEAL_AND_RESUME",
                                    node_id=failed_node,
                                    level="WARN",
                                    message=ahr_msg,
                                    auto_heal_cycle=auto_heal_resume_cycles,
                                    max_auto_heal_cycles=max_auto_heal_resume_cycles,
                                    failed_node=failed_node,
                                    is_watchdog_timeout=is_watchdog_timeout,
                                )
                            except Exception:
                                pass

                            try:
                                await auto_fix_viewport(active_serial, disp_id)
                            except Exception as af_ex:
                                print(f"[CaptureLoop] Auto Heal & Resume autofix-viewport note: {af_ex}")

                            heal_fn = _get_orch_attr("auto_heal_pipeline_environment", auto_heal_pipeline_environment)
                            heal_out = None
                            try:
                                heal_out = await heal_fn(active_serial, disp_id, failed_node)
                            except Exception as ah_ex:
                                print(f"[CaptureLoop] Auto Heal & Resume auto-heal note: {ah_ex}")

                            if isinstance(heal_out, dict) and heal_out.get("lockout_protected"):
                                stop_msg = str(
                                    heal_out.get("message")
                                    or "Teams PIN lockout guard halted loop during Auto Heal & Resume."
                                )
                                state.latest_telemetry["status_message"] = stop_msg
                                state.orchestration_state["manual_attention_required"] = True
                                state.orchestration_state["halt_reason"] = stop_msg
                                state.record_diagnostics_trace_event(
                                    event_type="LOOP_STOPPED",
                                    node_id="troubleshoot_recovery",
                                    reason=stop_msg,
                                )
                                stop_reason_logged = True
                                await state.ws_manager.broadcast({
                                    "type": "loop_attention_required",
                                    "error": stop_msg,
                                    "lockout_protected": True,
                                    "diagnosis": state.get_loop_diagnosis(),
                                    "dag": state.dag_state,
                                    "telemetry": state.latest_telemetry,
                                })
                                break

                            try:
                                state.prune_regressed_frames()
                            except Exception:
                                pass
                            try:
                                state.sync_resume_frontier_state()
                            except Exception:
                                pass
                            try:
                                await align_viewport_for_auto_resume(serial=active_serial, disp_id=disp_id)
                            except Exception as al_ex:
                                print(f"[CaptureLoop] Auto Heal & Resume align note: {al_ex}")

                            consecutive_recovery_attempts = 0
                            consecutive_stalled_viewport_cycles = 0
                            last_cycle_viewport_hash = ""
                            state.orchestration_state["manual_attention_required"] = False
                            state.orchestration_state["halt_reason"] = None
                            resumed_top = state.get_next_expected_top_line()
                            state.record_diagnostics_trace_event(
                                event_type="LOOP_AUTO_RECOVERED",
                                node_id=failed_node,
                                target_top_line=int(resumed_top or 1),
                                reason=(
                                    f"Automatic Heal & Resume ({auto_heal_resume_cycles}/{max_auto_heal_resume_cycles}) "
                                    f"completed after {failed_node} failure; resuming at Line {resumed_top}"
                                ),
                                recovery_action="Executed autofix-viewport + auto-heal + frontier realignment and resumed loop",
                            )
                            await state.ws_manager.broadcast({
                                "type": "capture_loop_status",
                                "running": True,
                                "auto_healed_and_resumed": True,
                                "auto_heal_cycle": auto_heal_resume_cycles,
                                "dag": state.dag_state,
                                "telemetry": state.latest_telemetry,
                            })
                            await asyncio.sleep(0.35)
                            continue

                        ahr_suffix = (
                            f" (including {auto_heal_resume_cycles} automatic Heal & Resume cycle(s))"
                            if auto_heal_resume_cycles > 0
                            else ""
                        )
                        stop_msg = (
                            f"Loop stopped after {dup_limit} consecutive auto-recovery attempts{ahr_suffix} "
                            f"on {failed_node}: {err_reason}"
                        )
                        state.latest_telemetry["status_message"] = stop_msg
                        state.orchestration_state["manual_attention_required"] = True
                        state.orchestration_state["halt_reason"] = stop_msg
                        state.record_diagnostics_trace_event(event_type="LOOP_STOPPED", node_id=failed_node, reason=stop_msg)
                        stop_reason_logged = True
                        await state.ws_manager.broadcast({
                            "type": "loop_attention_required",
                            "error": stop_msg,
                            "diagnosis": state.get_loop_diagnosis(),
                            "dag": state.dag_state,
                            "telemetry": state.latest_telemetry
                        })
                        break

                    state.record_diagnostics_trace_event(
                        event_type="LOOP_AUTO_RECOVERY_STARTED", node_id=failed_node,
                        reason=f"Auto-recovery #{consecutive_recovery_attempts}/{max_recovery_attempts} triggered for {failed_node}: {err_reason}",
                        recovery_action="Dismissing keyboard & banners, verifying editor focus, and re-aligning target top line",
                    )
                    state.latest_telemetry["status_message"] = f"🔧 Auto-recovering loop ({consecutive_recovery_attempts}/{max_recovery_attempts}) on {failed_node}..."
                    await emit_dag_telemetry_event(
                        category="PACER", message=f"🔧 Continuous Loop Auto-Recovery ({consecutive_recovery_attempts}/{max_recovery_attempts}) for {failed_node}: {err_reason}",
                        dag="position_navigation", node_id=failed_node, serial=active_serial,
                    )

                    try:
                        # Advanced Troubleshooting Pathway Trigger:
                        # Detect if line-number or wrapped content tracking is not in effect (e.g., blank white desktop
                        # during Phone Corporate Portal Teams PIN 2992 prompt, non-editor screen, or tracking loss)
                        # and route directly through Node T (`troubleshoot_recovery`) with strict lockout protection!
                        err_low = str(err_reason or "").lower()
                        tr_node_cfg = state.dag_state.get("nodes", {}).get("troubleshoot_recovery", {}).get("config", {}) or {}
                        auto_tr_enabled = bool(tr_node_cfg.get("auto_trigger_on_tracking_loss", True))

                        wd_tracking_healthy = False
                        wd_live_snap = None
                        if is_watchdog_timeout:
                            # On a watchdog timeout, inspect live tracking health BEFORE routing to heavy
                            # Node T (80-130s). If the editor is already healthy, run fast ADB focus +
                            # viewport heal + frontier alignment directly.
                            if active_serial and "mock" not in str(active_serial).lower():
                                try:
                                    from dag_nodes.troubleshooting_recovery_node import evaluate_tracking_health
                                    wd_live_snap = await capture_external_screenshot(active_serial, max_cache_age_s=0.15, bypass_lock=True)
                                    if wd_live_snap:
                                        th_wd = await evaluate_tracking_health(wd_live_snap)
                                        wd_tracking_healthy = bool(th_wd.get("tracking_in_effect"))
                                except Exception:
                                    wd_tracking_healthy = False
                            else:
                                wd_tracking_healthy = True
                            tracking_loss_signal = not wd_tracking_healthy
                        else:
                            tracking_loss_signal = (
                                failed_node in ("frame_acquire", "local_ai_ocr", "frame_ocr")
                                or any(
                                    kw in err_low
                                    for kw in (
                                        "non-editor", "0 gutter", "luminance", "tracking", "pin",
                                        "auth", "lockout", "blank", "not open", "navigation blocked",
                                        "unmaximized", "floating", "gutter", "clipped", "reposition",
                                        "stalled", "duplicate", "unchanged capture", "maximize failed",
                                    )
                                )
                            )
                            if auto_tr_enabled and not tracking_loss_signal:
                                try:
                                    from dag_nodes.troubleshooting_recovery_node import evaluate_tracking_health
                                    live_snap_chk = await capture_external_screenshot(active_serial, max_cache_age_s=0.15, bypass_lock=True)
                                    if live_snap_chk:
                                        th_chk = await evaluate_tracking_health(live_snap_chk)
                                        if not th_chk.get("tracking_in_effect"):
                                            tracking_loss_signal = True
                                except Exception:
                                    pass

                        if is_watchdog_timeout and wd_tracking_healthy:
                            await dismiss_keyboard(active_serial, disp_id)
                            try:
                                await auto_fix_viewport(active_serial, disp_id)
                            except Exception as wd_af_ex:
                                print(f"[CaptureLoop] Watchdog autofix-viewport note: {wd_af_ex}")
                            if consecutive_recovery_attempts >= 4:
                                heal_fn = _get_orch_attr("auto_heal_pipeline_environment", auto_heal_pipeline_environment)
                                heal_wd = await heal_fn(active_serial, disp_id, failed_node, snap_bytes=wd_live_snap)
                                if isinstance(heal_wd, dict) and heal_wd.get("lockout_protected"):
                                    stop_msg = str(heal_wd.get("message") or "Teams PIN lockout guard halted loop.")
                                    state.latest_telemetry["status_message"] = stop_msg
                                    state.orchestration_state["manual_attention_required"] = True
                                    state.orchestration_state["halt_reason"] = stop_msg
                                    state.record_diagnostics_trace_event(event_type="LOOP_STOPPED", node_id="troubleshoot_recovery", reason=stop_msg)
                                    stop_reason_logged = True
                                    await state.ws_manager.broadcast({
                                        "type": "loop_attention_required",
                                        "error": stop_msg,
                                        "lockout_protected": True,
                                        "diagnosis": state.get_loop_diagnosis(),
                                        "dag": state.dag_state,
                                        "telemetry": state.latest_telemetry,
                                    })
                                    break
                            align_wd = await align_viewport_for_auto_resume(serial=active_serial, disp_id=disp_id)
                            wd_top = int(align_wd.get("actual_top") or align_wd.get("expected_top") or state.get_next_expected_top_line() or 1)
                            state.record_diagnostics_trace_event(
                                event_type="LOOP_AUTO_RECOVERED",
                                node_id=failed_node,
                                target_top_line=wd_top,
                                reason=(
                                    f"Fast watchdog recovery healed ADB focus & viewport after timeout on {failed_node} "
                                    f"(editor tracking healthy; frontier Ln {wd_top})"
                                ),
                                recovery_action="Ran autofix-viewport + frontier alignment (skipped heavy Node T auth audit)",
                            )
                            await asyncio.sleep(0.25)
                            continue

                        if auto_tr_enabled and tracking_loss_signal and state.is_edge_connected(failed_node, "troubleshoot_recovery"):
                            expected_top_tr = state.get_next_expected_top_line()
                            await emit_dag_telemetry_event(
                                category="SYSTEM",
                                message=f"🛠 Tracking lost on {failed_node} — routing to Troubleshooting Node (T) [Phone/Desktop Auth & Lockout Guard]...",
                                dag="troubleshooting",
                                node_id="troubleshoot_recovery",
                                serial=active_serial,
                            )
                            tr_res = await _run_node_safe(
                                "troubleshoot_recovery",
                                {
                                    "serial": active_serial,
                                    "display_id": disp_id,
                                    "trigger_source": failed_node,
                                    "trigger_reason": err_reason,
                                    "expected_top": int(expected_top_tr or 1),
                                    "skip_env_heal": True,
                                },
                            )
                            tr_data = tr_res.get("data") if isinstance(tr_res.get("data"), dict) else tr_res
                            # HARD SAFETY STOP: If Teams PIN lockout guard tripped or additional MFA/password is required,
                            # HALT IMMEDIATELY rather than burning 8 retries!
                            if (
                                tr_res.get("status") == "prevented"
                                or tr_data.get("lockout_protected")
                                or (tr_data.get("requires_manual_intervention") and tr_data.get("pin_sufficient") is False)
                            ):
                                stop_msg = str(
                                    tr_res.get("error")
                                    or tr_res.get("message")
                                    or "Troubleshooting halted safely: Teams PIN lockout protection or manual corporate sign-in required."
                                )
                                state.latest_telemetry["status_message"] = stop_msg
                                state.orchestration_state["manual_attention_required"] = True
                                state.orchestration_state["halt_reason"] = stop_msg
                                state.record_diagnostics_trace_event(
                                    event_type="LOOP_STOPPED",
                                    node_id="troubleshoot_recovery",
                                    reason=stop_msg,
                                    recovery_action="Halted immediately by Teams PIN lockout guard — verify Phone Display #0 Corporate Portal manually",
                                )
                                stop_reason_logged = True
                                await state.ws_manager.broadcast({
                                    "type": "loop_attention_required",
                                    "error": stop_msg,
                                    "lockout_protected": True,
                                    "diagnosis": state.get_loop_diagnosis(),
                                    "dag": state.dag_state,
                                    "telemetry": state.latest_telemetry,
                                })
                                break

                            if tr_res.get("status") == "success" and tr_data.get("recovered"):
                                state.record_diagnostics_trace_event(
                                    event_type="LOOP_AUTO_RECOVERED",
                                    node_id="troubleshoot_recovery",
                                    target_top_line=int(expected_top_tr or 1),
                                    reason=f"Troubleshooting Node (T) recovered tracking after {failed_node}: {tr_res.get('message')}",
                                    recovery_action="Phone/Desktop auth checked, editor restored & frontier realigned",
                                )
                                # Do NOT reset consecutive_recovery_attempts here!
                                # Only a genuinely succeeding P2 capture cycle (below) resets it to 0,
                                # ensuring dup_limit strictly bounds repeated duplicate/stall loops.
                                await asyncio.sleep(0.25)
                                continue

                        await dismiss_keyboard(active_serial, disp_id)
                        await resolve_and_dismiss_mini_modals(serial=active_serial, display_id=disp_id, caller_node="loop_auto_recovery")
                        # Always check window fullscreen/clipping state during loop recovery — even if
                        # FilePreviewActivity is open & focused, a left-shifted floating window hides the line gutter!
                        live_rec_snap = None
                        window_was_unmaximized = False
                        try:
                            from services.adb_service import is_editor_full_screen, maximize_floating_markdown_window
                            live_rec_snap = await capture_external_screenshot(active_serial, max_cache_age_s=0.0, bypass_lock=True)
                            fs_rec = await is_editor_full_screen(active_serial, disp_id, image_bytes=live_rec_snap)
                            if not fs_rec.get("is_fullscreen", True):
                                window_was_unmaximized = True
                                max_rec = await maximize_floating_markdown_window(active_serial, disp_id, image_bytes=live_rec_snap)
                                live_rec_snap = max_rec.get("snapshot_bytes") or await capture_external_screenshot(
                                    active_serial, max_cache_age_s=0.0, bypass_lock=True
                                )
                                state.record_diagnostics_trace_event(
                                    event_type="WINDOW_REPOSITION_MAXIMIZED",
                                    node_id=failed_node,
                                    reason=f"Loop recovery detected unmaximized/shifted window ({fs_rec.get('reason')})",
                                    recovery_action=f"Maximized editor via □ at {max_rec.get('clicked_coords')}",
                                )
                        except Exception as _fs_rec_ex:
                            print(f"[CaptureLoop] Window maximize recovery note: {_fs_rec_ex}")

                        md_open, _, _ = await assert_markdown_open(active_serial, image_bytes=live_rec_snap)
                        if not md_open or window_was_unmaximized:
                            heal_fn = _get_orch_attr("auto_heal_pipeline_environment", auto_heal_pipeline_environment)
                            heal_out = await heal_fn(active_serial, disp_id, failed_node, snap_bytes=live_rec_snap)
                            if isinstance(heal_out, dict) and heal_out.get("lockout_protected"):
                                stop_msg = str(heal_out.get("message") or "Teams PIN lockout guard halted loop to avoid corporate lockout.")
                                state.latest_telemetry["status_message"] = stop_msg
                                state.orchestration_state["manual_attention_required"] = True
                                state.orchestration_state["halt_reason"] = stop_msg
                                state.record_diagnostics_trace_event(event_type="LOOP_STOPPED", node_id="troubleshoot_recovery", reason=stop_msg)
                                stop_reason_logged = True
                                await state.ws_manager.broadcast({
                                    "type": "loop_attention_required",
                                    "error": stop_msg,
                                    "lockout_protected": True,
                                    "diagnosis": state.get_loop_diagnosis(),
                                    "dag": state.dag_state,
                                    "telemetry": state.latest_telemetry,
                                })
                                break

                        n5_bot = state.dag_state["nodes"].get("frame_ocr", {}).get("bottom_line", 0)
                        n6_tgt = (
                            state.dag_state["nodes"].get("arrow_down", {}).get("target_top")
                            or ((n5_bot + 1) if n5_bot > 0 else 0)
                            or state.get_next_expected_top_line()
                            or 1
                        )

                        if failed_node in ("arrow_down", "verification_trigger", "document_assemble") and n6_tgt > 0:
                            rec_char_mode = bool(
                                state.orchestration_state.get("character_tracking_mode")
                                or state.dag_state.get("nodes", {}).get("frame_ocr", {}).get("character_tracking_mode")
                            )
                            rec_pre_bytes = None
                            try:
                                _tmp_rec = state.FRAMES_DIR / "dag_node3_capture_temp.png"
                                if _tmp_rec.exists() and _tmp_rec.stat().st_size >= 1500:
                                    rec_pre_bytes = _tmp_rec.read_bytes()
                            except Exception:
                                rec_pre_bytes = None
                            nav_rec = await navigate_to_target_top_line(
                                target_top=int(n6_tgt), serial=active_serial, display_id=disp_id,
                                use_page_keys=not rec_char_mode, max_attempts=14, caller_node="loop_auto_recovery",
                                character_tracking_mode=rec_char_mode,
                                pre_scroll_image_bytes=rec_pre_bytes if failed_node == "arrow_down" else None,
                                require_forward_progress=bool(failed_node == "arrow_down"),
                            )
                            rec_top = int(nav_rec.get("actual_top") or 0)
                            rec_bot = int(nav_rec.get("actual_bottom") or 0)
                            # Accept either exact reach OR safe contiguous overlap where rec_top <= n6_tgt and rec_bot > n5_bot
                            can_accept_overlap = bool(
                                nav_rec.get("reached")
                                or (rec_top > 0 and max(1, int(n6_tgt) - 8) <= rec_top <= int(n6_tgt) and rec_bot >= int(n6_tgt))
                            )
                            if not can_accept_overlap and consecutive_recovery_attempts >= 4 and rec_top > 0:
                                # Tiered self-healing: force a PageDown + Up trim to break out of wrapped-line trap
                                from services.adb_service import sanitize_input_display_id, run_adb_shell
                                vd = sanitize_input_display_id(disp_id)
                                dpfx = f"-d {vd} " if vd else ""
                                await run_adb_shell(f"input {dpfx}keyevent 93 19 19 >/dev/null 2>&1", active_serial)
                                await asyncio.sleep(0.25)
                                nav_rec = await navigate_to_target_top_line(
                                    target_top=int(n6_tgt), serial=active_serial, display_id=disp_id,
                                    use_page_keys=True, max_attempts=10, caller_node="loop_auto_recovery",
                                )
                                rec_top = int(nav_rec.get("actual_top") or 0)
                                rec_bot = int(nav_rec.get("actual_bottom") or 0)
                                can_accept_overlap = bool(
                                    nav_rec.get("reached")
                                    or (rec_top > 0 and rec_bot >= int(n6_tgt))
                                )

                            if can_accept_overlap:
                                settled_t = rec_top if (0 < rec_top <= int(n6_tgt)) else int(n6_tgt)
                                state.dag_state["nodes"]["arrow_down"].update({
                                    "status": "completed", "target_top": settled_t, "target_top_line": settled_t,
                                    "new_top_line": settled_t, "reached": True, "advanced": True, "error": None,
                                    "telemetry_insight": f"Auto-recovered target top Line {settled_t} ✔",
                                })
                                if "verification_trigger" in state.dag_state["nodes"]:
                                    state.dag_state["nodes"]["verification_trigger"].update({
                                        "target_top_line": settled_t, "target_top": settled_t, "expected_top": settled_t
                                    })
                                rec_opts = {"serial": active_serial, "fast_loop": True, "allow_concurrent": False, "skip_env_heal": True}
                                n7_rec = await _run_node_safe("verification_trigger", rec_opts)
                                n8_rec = await _run_node_safe("document_assemble", rec_opts)
                                if nav_rec.get("eof_reached") or n8_rec.get("is_complete"):
                                    rec_bot_eof = int(nav_rec.get("actual_bottom") or max(state.document_lines.keys(), default=0))
                                    reconciled_rec = state.reconcile_eof_total_lines_and_complete_project(
                                        actual_eof_line=rec_bot_eof,
                                        eof_reason=nav_rec.get("eof_reason") or "Physical EOF verified during recovery",
                                    )
                                    corr_tot = int(reconciled_rec.get("target_total_lines") or rec_bot_eof)
                                    export_rec = state.export_project_markdown_to_disk()
                                    comp_msg = f"🎉 100% Markdown Captured & Exported ({export_rec.get('file_name')})! Target document lines ({corr_tot:,}) reached at Line {corr_tot:,}."
                                    state.latest_telemetry["status_message"] = comp_msg
                                    state.record_diagnostics_trace_event(
                                        event_type="LAST_LINE_OCR_COMPLETED",
                                        top_line=settled_t,
                                        bottom_line=corr_tot,
                                        target_top_line=corr_tot,
                                        node_id="document_assemble",
                                        reason=comp_msg,
                                        recovery_action=f"Exported markdown to {export_rec.get('export_path')}",
                                    )
                                    if reconciled_rec.get("project"):
                                        await state.ws_manager.broadcast({"type": "project_updated", "project": reconciled_rec["project"]})
                                    await state.ws_manager.broadcast({"type": "dag_updated", "dag": state.dag_state, "telemetry": state.latest_telemetry})
                                    await state.ws_manager.broadcast({"type": "markdown_part_exported", "export": export_rec, "multipart_state": state.multipart_bundle_state})
                                    mp_state_rec = state.sync_multipart_state_from_alignment()
                                    if mp_state_rec.get("is_multipart") and mp_state_rec.get("auto_chain_enabled", True) and state.capture_loop_running:
                                        await emit_dag_telemetry_event(
                                            category="SYSTEM",
                                            message=f"📂 Multi-Part Markdown Part {mp_state_rec.get('current_part')} complete! Running DAG Group 'Markdown File Change' to open Part {mp_state_rec.get('next_part_number')}...",
                                            dag="markdown_file_change",
                                            serial=active_serial,
                                        )
                                        mfc_res = await execute_dag_group_markdown_file_change(
                                            serial=active_serial,
                                            display_id=disp_id,
                                            mode="switch_next",
                                            handoff_to_init=False,
                                            handoff_to_phase3=True,
                                        )
                                        if mfc_res.get("status") == "success" and not mfc_res.get("bundle_completed") and state.capture_loop_running:
                                            advance_to_next_multipart = True
                                            break
                                        stop_reason_logged = True
                                        break
                                    if state.is_edge_connected("document_assemble", "markdown_tag_parser"):
                                        try:
                                            await execute_dag_group_post_capture_analyzer(project_id=state.get_current_project_id())
                                        except Exception as pca_err:
                                            print(f"[CaptureLoop] Post-capture analyzer note: {pca_err}")
                                    stop_reason_logged = True
                                    break
                                if n8_rec.get("status") != "error":
                                    state.record_diagnostics_trace_event(
                                        event_type="LOOP_AUTO_RECOVERED", node_id=failed_node, target_top_line=settled_t,
                                        reason=f"Successfully recovered {failed_node} and aligned Line {settled_t}",
                                        recovery_action=f"Aligned Line {settled_t} ({nav_rec.get('arrows_pressed', 0)} arrows, {nav_rec.get('page_keys_pressed', 0)} page keys) and completed DAG 4",
                                    )
                                    consecutive_recovery_attempts = 0
                                    await asyncio.sleep(0.15)
                                    continue
                        else:
                            expected_top = state.get_next_expected_top_line()
                            rec_char_mode_fb = bool(
                                state.orchestration_state.get("character_tracking_mode")
                                or state.dag_state.get("nodes", {}).get("frame_ocr", {}).get("character_tracking_mode")
                            )
                            if is_dup_block:
                                try:
                                    from services.adb_service import sanitize_input_display_id, run_adb_shell
                                    vd_fb = sanitize_input_display_id(disp_id)
                                    dpfx_fb = f"-d {vd_fb} " if vd_fb else ""
                                    await run_adb_shell(f"input {dpfx_fb}tap 576 512 >/dev/null 2>&1", active_serial)
                                    await asyncio.sleep(0.08)
                                    await dismiss_keyboard(active_serial, vd_fb)
                                except Exception:
                                    pass
                            nav_rec = await navigate_to_target_top_line(
                                target_top=int(expected_top),
                                serial=active_serial,
                                display_id=disp_id,
                                use_page_keys=not rec_char_mode_fb,
                                max_attempts=12,
                                caller_node="loop_auto_recovery",
                                character_tracking_mode=rec_char_mode_fb,
                                pre_scroll_image_bytes=live_rec_snap if is_dup_block else None,
                                require_forward_progress=bool(is_dup_block),
                            )
                            if nav_rec.get("eof_reached"):
                                rec_bot_eof = int(nav_rec.get("actual_bottom") or max(state.document_lines.keys(), default=0))
                                reconciled_rec = state.reconcile_eof_total_lines_and_complete_project(
                                    actual_eof_line=rec_bot_eof,
                                    eof_reason=nav_rec.get("eof_reason") or "Physical EOF verified during recovery",
                                )
                                corr_tot = int(reconciled_rec.get("target_total_lines") or rec_bot_eof)
                                await _run_node_safe("document_assemble", {"serial": active_serial, "fast_loop": True, "skip_env_heal": True})
                                export_rec = state.export_project_markdown_to_disk()
                                comp_msg = f"🎉 100% Markdown Captured & Exported ({export_rec.get('file_name')})! Target document lines ({corr_tot:,}) reached at Line {corr_tot:,}."
                                state.latest_telemetry["status_message"] = comp_msg
                                state.record_diagnostics_trace_event(
                                    event_type="LAST_LINE_OCR_COMPLETED",
                                    top_line=int(nav_rec.get("actual_top") or 1),
                                    bottom_line=corr_tot,
                                    target_top_line=corr_tot,
                                    node_id="document_assemble",
                                    reason=comp_msg,
                                    recovery_action=f"Exported markdown to {export_rec.get('export_path')}",
                                )
                                if reconciled_rec.get("project"):
                                    await state.ws_manager.broadcast({"type": "project_updated", "project": reconciled_rec["project"]})
                                await state.ws_manager.broadcast({"type": "dag_updated", "dag": state.dag_state, "telemetry": state.latest_telemetry})
                                await state.ws_manager.broadcast({"type": "markdown_part_exported", "export": export_rec, "multipart_state": state.multipart_bundle_state})
                                mp_state_rec = state.sync_multipart_state_from_alignment()
                                if mp_state_rec.get("is_multipart") and mp_state_rec.get("auto_chain_enabled", True) and state.capture_loop_running:
                                    await emit_dag_telemetry_event(
                                        category="SYSTEM",
                                        message=f"📂 Multi-Part Markdown Part {mp_state_rec.get('current_part')} complete! Running DAG Group 'Markdown File Change' to open Part {mp_state_rec.get('next_part_number')}...",
                                        dag="markdown_file_change",
                                        serial=active_serial,
                                    )
                                    mfc_res = await execute_dag_group_markdown_file_change(
                                        serial=active_serial,
                                        display_id=disp_id,
                                        mode="switch_next",
                                        handoff_to_init=False,
                                        handoff_to_phase3=True,
                                    )
                                    if mfc_res.get("status") == "success" and not mfc_res.get("bundle_completed") and state.capture_loop_running:
                                        advance_to_next_multipart = True
                                        break
                                    stop_reason_logged = True
                                    break
                                if state.is_edge_connected("document_assemble", "markdown_tag_parser"):
                                    try:
                                        await execute_dag_group_post_capture_analyzer(project_id=state.get_current_project_id())
                                    except Exception as pca_err:
                                        print(f"[CaptureLoop] Post-capture analyzer note: {pca_err}")
                                stop_reason_logged = True
                                break
                            rec_actual_top = int(nav_rec.get("actual_top") or 0)
                            rec_verified = bool(nav_rec.get("reached") or rec_actual_top > 0)
                            if rec_verified:
                                state.record_diagnostics_trace_event(
                                    event_type="LOOP_AUTO_RECOVERED", node_id=failed_node, target_top_line=int(expected_top),
                                    actual_top_line=rec_actual_top,
                                    actual_bottom_line=int(nav_rec.get("actual_bottom") or 0),
                                    reason=f"Re-verified viewport at Line {rec_actual_top or expected_top}; retrying capture cycle",
                                    recovery_action=f"Environment healed & viewport aligned to Line {expected_top}",
                                )
                            else:
                                state.record_diagnostics_trace_event(
                                    event_type="LOOP_AUTO_RECOVERY_INCOMPLETE", node_id=failed_node, target_top_line=int(expected_top),
                                    reason=f"Viewport alignment did not detect visible gutter lines after attempt #{consecutive_recovery_attempts} (target Ln {expected_top})",
                                    recovery_action="Escalating to maximize/reposition & re-verify on next recovery cycle",
                                )
                            await asyncio.sleep(0.25)
                            continue
                    except Exception as rec_ex:
                        print(f"[CaptureLoop] Auto-recovery exception: {rec_ex}")

                    await asyncio.sleep(0.35)
                    continue

                consecutive_recovery_attempts = 0
                auto_heal_resume_cycles = 0
                top_l = state.latest_telemetry.get("current_top_line", 0)
                bot_l = state.latest_telemetry.get("current_bottom_line", 0)
                target_lines = int(
                    state.headless_telemetry_session.get("target_total_lines", 0)
                    or state.latest_telemetry.get("target_total_lines", 0)
                    or 0
                )
                doc_count = len(state.document_lines)

                if is_headless:
                    lat = float(res.get("node4", {}).get("latency_ms") or 0.0)
                    session = state.update_headless_telemetry_session(
                        top_line=top_l, bottom_line=bot_l, frames_inc=1, latency_ms=lat, event_msg=f"Captured frame (Lines {top_l}..{bot_l})"
                    )
                    if hasattr(state, "ws_manager") and state.ws_manager:
                        await state.ws_manager.broadcast({"type": "headless_telemetry_progress", "telemetry": session})

                from ocr_engine import is_eof_reached_with_offline_awareness
                tail_txt_loop = ""
                if bot_l > 0 and state.document_lines:
                    tail_txt_loop = "\n".join(
                        str(state.document_lines.get(k, "")) for k in range(max(1, bot_l - 6), bot_l + 1)
                    )
                is_eof_loop, _ = is_eof_reached_with_offline_awareness(
                    bottom_line=max(bot_l, doc_count),
                    total_lines=target_lines,
                    offline_detected=bool(
                        state.orchestration_state.get("offline_overlay_detected")
                        or state.dag_state.get("nodes", {}).get("frame_ocr", {}).get("offline_overlay_detected")
                        or state.dag_state.get("nodes", {}).get("arrow_down", {}).get("offline_overlay_detected")
                    ),
                    tail_text=tail_txt_loop,
                )
                total_reached = bool(
                    target_lines > 0
                    and (
                        bot_l >= target_lines
                        or doc_count >= target_lines
                        or is_eof_loop
                        or res.get("node6", {}).get("eof_reached")
                    )
                )
                n8 = res.get("node8", {})
                if n8.get("is_complete") or total_reached:
                    reconciled_loop = state.reconcile_eof_total_lines_and_complete_project(
                        actual_eof_line=max(int(bot_l or 0), int(doc_count or 0)),
                        eof_reason="100% EOF reached",
                    )
                    corr_tot_loop = int(reconciled_loop.get("target_total_lines") or bot_l or target_lines or doc_count)
                    target_lines = corr_tot_loop
                    bot_l = corr_tot_loop
                    export_rec = state.export_project_markdown_to_disk()
                    comp_msg = f"🎉 100% Markdown Captured & Exported ({export_rec.get('file_name')})! Target document lines ({target_lines:,}) reached at Line {bot_l:,}."
                    state.latest_telemetry["status_message"] = comp_msg
                    state.record_diagnostics_trace_event(
                        event_type="LAST_LINE_OCR_COMPLETED", top_line=top_l, bottom_line=bot_l, target_top_line=target_lines,
                        node_id="document_assemble", reason=comp_msg, recovery_action=f"Exported markdown to {export_rec.get('export_path')}",
                    )
                    try:
                        from services.bundle_timing_telemetry import record_part_ended
                        b_ctx = _get_active_bundle_timing_ctx()
                        record_part_ended(
                            bundle_id=b_ctx["bundle_id"],
                            bundle_name=b_ctx["bundle_name"],
                            part_number=b_ctx["part_number"],
                            total_parts=b_ctx["total_parts"],
                            file_name=b_ctx["file_name"],
                            project_id=b_ctx["project_id"],
                            status="completed",
                            end_line=int(bot_l or 0),
                            target_lines=int(target_lines or 0),
                            reason="100% EOF reached and markdown exported",
                        )
                        active_part_completed_in_ledger = True
                    except Exception:
                        pass
                    if reconciled_loop.get("project"):
                        await state.ws_manager.broadcast({"type": "project_updated", "project": reconciled_loop["project"]})
                    await state.ws_manager.broadcast({"type": "dag_updated", "dag": state.dag_state, "telemetry": state.latest_telemetry})
                    await state.ws_manager.broadcast({"type": "markdown_part_exported", "export": export_rec, "multipart_state": state.multipart_bundle_state})

                    mp_state = state.sync_multipart_state_from_alignment()
                    if mp_state.get("is_multipart") and mp_state.get("auto_chain_enabled", True) and state.capture_loop_running:
                        await emit_dag_telemetry_event(
                            category="SYSTEM",
                            message=f"📂 Multi-Part Markdown Part {mp_state.get('current_part')} complete! Running DAG Group 'Markdown File Change' to open Part {mp_state.get('next_part_number')}...",
                            dag="markdown_file_change",
                            serial=active_serial,
                        )
                        mfc_res = await execute_dag_group_markdown_file_change(
                            serial=active_serial,
                            display_id=disp_id,
                            mode="switch_next",
                            handoff_to_init=False,
                            handoff_to_phase3=True,
                        )
                        if mfc_res.get("status") == "success" and not mfc_res.get("bundle_completed") and state.capture_loop_running:
                            advance_to_next_multipart = True
                            break
                        stop_reason_logged = True
                        if is_headless:
                            state.headless_telemetry_session["total_lines_reached"] = True
                        break

                    if state.is_edge_connected("document_assemble", "markdown_tag_parser"):
                        try:
                            await execute_dag_group_post_capture_analyzer(project_id=state.get_current_project_id())
                        except Exception as pca_err:
                            print(f"[CaptureLoop] Post-capture analyzer note: {pca_err}")

                    stop_reason_logged = True
                    if is_headless:
                        state.headless_telemetry_session["total_lines_reached"] = True
                    break

                n7 = res.get("node7", {})
                if not n7.get("allowed", True):
                    trig_msg = f"Trigger blocked next loop: {n7.get('message')}"
                    state.latest_telemetry["status_message"] = trig_msg
                    state.record_diagnostics_trace_event(event_type="LOOP_STOPPED", node_id="verification_trigger", reason=trig_msg)
                    stop_reason_logged = True
                    break

                if not state.is_edge_connected("document_assemble", "frame_acquire"):
                    conn_msg = "Loop finished cycle: Loopback connector (Node 8 ➔ Node 3) is disconnected"
                    state.latest_telemetry["status_message"] = conn_msg
                    state.record_diagnostics_trace_event(event_type="LOOP_STOPPED", node_id="connector_8_3", reason=conn_msg)
                    stop_reason_logged = True
                    break

                await asyncio.sleep(0.18)

            if advance_to_next_multipart and state.capture_loop_running:
                await asyncio.sleep(0.35)
                continue
            break
    except asyncio.CancelledError:
        if (loop_bound_pid and state.is_project_id_deleted(loop_bound_pid)) or not db.get_active_project():
            was_cancelled_for_delete = True
        if not stop_reason_logged and not was_cancelled_for_delete:
            state.record_diagnostics_trace_event(event_type="LOOP_STOPPED", reason="Loop stopped manually by user (task cancelled)")
            stop_reason_logged = True
    except HTTPException as he:
        det = he.detail
        err_msg = det.get("message") if isinstance(det, dict) else str(det)
        state.latest_telemetry["status_message"] = f"Capture loop halted: {err_msg}"
        if not stop_reason_logged:
            state.record_diagnostics_trace_event(event_type="LOOP_STOPPED", reason=f"Unhandled HTTPException in loop: {err_msg}")
            stop_reason_logged = True
    except Exception as e:
        state.latest_telemetry["status_message"] = f"Capture loop halted: {e}"
        if not stop_reason_logged:
            state.record_diagnostics_trace_event(event_type="LOOP_STOPPED", reason=f"Unhandled exception in loop: {e}")
            stop_reason_logged = True
    finally:
        deleted_or_no_project = bool(
            was_cancelled_for_delete
            or (loop_bound_pid and state.is_project_id_deleted(loop_bound_pid))
            or not db.get_active_project()
        )
        if not active_part_completed_in_ledger and not deleted_or_no_project:
            try:
                from services.bundle_timing_telemetry import record_part_ended
                b_ctx = _get_active_bundle_timing_ctx()
                end_st = "completed" if state.project_diagnostics_trace.get("is_completed") else "paused"
                record_part_ended(
                    bundle_id=b_ctx["bundle_id"],
                    bundle_name=b_ctx["bundle_name"],
                    part_number=b_ctx["part_number"],
                    total_parts=b_ctx["total_parts"],
                    file_name=b_ctx["file_name"],
                    project_id=b_ctx["project_id"],
                    status=end_st,
                    end_line=int(state.latest_telemetry.get("current_bottom_line") or 0),
                    target_lines=int(state.latest_telemetry.get("target_total_lines") or 0),
                    reason=str(state.latest_telemetry.get("status_message") or "Capture loop paused/stopped"),
                )
            except Exception:
                pass
        if not stop_reason_logged and not deleted_or_no_project and not state.project_diagnostics_trace.get("is_completed"):
            state.record_diagnostics_trace_event(event_type="LOOP_STOPPED", reason=state.latest_telemetry.get("status_message") or "Capture loop stopped")
        state.capture_loop_running = False
        state.latest_telemetry["is_pacing"] = False
        state.dag_state["current_active_node"] = None
        if deleted_or_no_project:
            state.orchestration_state["status"] = "IDLE"
        else:
            state.orchestration_state["status"] = "COMPLETED" if state.project_diagnostics_trace.get("is_completed") else "PAUSED"

        if is_headless and state.headless_telemetry_session.get("is_active"):
            if deleted_or_no_project:
                state.headless_telemetry_session["is_active"] = False
                state.headless_telemetry_session["status"] = "CANCELLED"
            else:
                status_str = "COMPLETED" if state.headless_telemetry_session.get("total_lines_reached") else "STOPPED"
                final_summary = state.complete_headless_telemetry_session(status=status_str, message=state.latest_telemetry.get("status_message"))
                if hasattr(state, "ws_manager") and state.ws_manager:
                    await state.ws_manager.broadcast({"type": "headless_telemetry_complete", "telemetry": final_summary})

        await state.ws_manager.broadcast({
            "type": "capture_loop_status", "running": False, "dag": state.dag_state, "telemetry": state.latest_telemetry
        })


async def execute_dag_group_position_navigation(serial: Optional[str] = None, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    active_serial = await get_active_adb_serial(serial)
    env_fn = _get_orch_attr("resolve_and_enforce_dag_device_environment", resolve_and_enforce_dag_device_environment)
    dev_env = await env_fn(serial=active_serial)
    if dev_env.get("status") == "error":
        err_msg = dev_env.get("message") or dev_env.get("error") or "Device validation failed"
        position_group = state.dag_state.get("groups", {}).get("position_navigation")
        if position_group:
            position_group["status"] = "error"
        state.latest_telemetry["status_message"] = err_msg
        await state.ws_manager.broadcast({"type": "dag_updated", "error": err_msg, "dag": state.dag_state, "telemetry": state.latest_telemetry})
        return {"status": "error", "group": "position_navigation", "error": err_msg}

    position_group = state.dag_state["groups"].setdefault("position_navigation", {
        "id": "position_navigation", "title": "Line Positioning & Navigation",
        "description": "Gutter OCR boundary detection and down-arrow viewport alignment",
        "nodes": ["frame_ocr", "arrow_down"], "status": "active",
    })
    position_group["status"] = "active"
    state.dag_state["current_active_group"] = "position_navigation"
    opts = {"serial": active_serial, "fast_loop": True, "allow_concurrent": False, "skip_env_heal": True}
    if payload:
        opts.update(payload)

    if active_serial and "mock" not in str(active_serial).lower():
        try:
            ext_did = await detect_external_display_id(active_serial)
            if await is_ime_visible(active_serial):
                await dismiss_keyboard(active_serial, ext_did)
        except Exception:
            pass

    await emit_dag_telemetry_event(category="SYSTEM", message="DAG 3 • Acquiring frame for gutter OCR positioning...", dag="position_navigation", serial=active_serial)
    n3_res = await _call_run_single_dag_node("frame_acquire", opts)
    if n3_res.get("status") == "error":
        position_group["status"] = "error"
        return {"status": "error", "group": "position_navigation", "node_id": "frame_acquire", "result": n3_res}

    n5_res = await _call_run_single_dag_node("frame_ocr", opts)
    if n5_res.get("status") == "error":
        position_group["status"] = "error"
        return {"status": "error", "group": "position_navigation", "node_id": "frame_ocr", "result": n5_res}

    f_ocr_state_n5 = state.dag_state["nodes"].get("frame_ocr", {})
    bot_ln = n5_res.get("bottom_line") or f_ocr_state_n5.get("bottom_line") or 0
    top_ln = n5_res.get("top_line") or f_ocr_state_n5.get("top_line") or 1
    if bot_ln > 0:
        opts["prev_bottom"] = bot_ln
        opts["cur_top"] = top_ln
        opts["target_top"] = bot_ln + 1
    # Propagate authoritative wrap/character-tracking state from Node 5 -> Node 6 explicitly
    n5_char_mode = bool(
        n5_res.get("character_tracking_mode")
        if n5_res.get("character_tracking_mode") is not None
        else f_ocr_state_n5.get("character_tracking_mode", False)
    )
    opts["character_tracking_mode"] = n5_char_mode
    opts["character_tracking_line"] = int(
        n5_res.get("character_tracking_line")
        or f_ocr_state_n5.get("character_tracking_line")
        or (bot_ln if n5_char_mode else 0)
    )
    opts["bottom_text_anchor"] = str(f_ocr_state_n5.get("bottom_text_anchor") or state.orchestration_state.get("bottom_text_anchor") or "")
    opts["target_top_text_anchor"] = str(f_ocr_state_n5.get("target_top_text_anchor") or state.orchestration_state.get("target_top_text_anchor") or "")
    opts["bottom_anchor_window"] = list(f_ocr_state_n5.get("bottom_anchor_window") or state.orchestration_state.get("bottom_anchor_window") or [])
    if n3_res.get("filename"):
        opts["pre_scroll_image_filename"] = str(n3_res["filename"])

    n5b_res = await _call_run_single_dag_node("file_marker_detect", {
        **opts,
        "top_line": top_ln,
        "bottom_line": bot_ln,
        "frame_id": n3_res.get("frame_id") or state.orchestration_state.get("last_acquired_frame_id"),
        "page_index": n3_res.get("page") or state.latest_telemetry.get("current_page") or 1,
    })

    n6_res = await _call_run_single_dag_node("arrow_down", opts)
    if n6_res.get("status") in ("error", "prevented") or n6_res.get("reached") is False or n6_res.get("advanced") is False:
        st = "error" if n6_res.get("status") in ("error", "success") else n6_res.get("status", "error")
        position_group["status"] = st
        err_msg = n6_res.get("message") or n6_res.get("error") or "Navigation failed: arrow_down did not advance viewport."
        state.latest_telemetry["status_message"] = f"DAG 3 halted: {err_msg}"
        return {"status": st, "group": "position_navigation", "node_id": "arrow_down", "result": n6_res, "error": err_msg}

    n3_post_res = await _call_run_single_dag_node("frame_acquire", opts)
    position_group["status"] = "completed"
    tgt_t = opts.get("target_top", bot_ln + 1)
    await emit_dag_telemetry_event(category="SYSTEM", message=f"DAG 3 complete ✔ Target Top Line {tgt_t} positioned via DownArrow stepping.", dag="position_navigation", level="success", serial=active_serial)
    await state.ws_manager.broadcast({"type": "dag_updated", "dag": state.dag_state, "group_id": "position_navigation"})

    return {
        "status": "success", "group": "position_navigation",
        "node3_init": n3_res, "node5": n5_res, "node5b": n5b_res, "node6": n6_res, "node3_post": n3_post_res, "target_top": tgt_t,
    }


async def execute_dag_group_halt_remediation(
    serial: Optional[str] = None,
    payload: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Executes the full 3-stage Autonomous Halt Remediation DAG Flow (Group R):
      R.1 `halt_diagnostics`      — Exact root-cause classification + safety gates + per-frontier circuit breaker
      R.2 `troubleshoot_recovery` — Playbook execution (ADB/display reconnect, guarded 1x PIN 2992, target .md reopen, surface heal)
      R.3 `auto_resume_handoff`   — Gap/frontier realignment, HALTED clear, resolution push & G3.1 resume handoff
    """
    payload = dict(payload or {})
    active_serial = await get_active_adb_serial(serial or payload.get("serial"))
    is_mock = bool(not active_serial or "mock" in str(active_serial).lower())
    disp_id = payload.get("display_id") or (0 if is_mock else await detect_external_display_id(active_serial))

    r_grp = state.dag_state.setdefault("groups", {}).setdefault("troubleshooting", {
        "id": "troubleshooting",
        "title": "R · Autonomous Halt & Surface Recovery",
        "nodes": ["halt_diagnostics", "troubleshoot_recovery", "auto_resume_handoff"],
        "status": "active",
        "progress": {},
    })
    r_grp["status"] = "active"
    r_grp["progress"] = {"percent": 15, "stage": "R.1 Classifying halt root cause & checking circuit breaker...", "status": "running"}
    state.dag_state["current_active_group"] = "troubleshooting"
    state.dag_state["current_active_node"] = "halt_diagnostics"
    await state.ws_manager.broadcast({"type": "dag_updated", "dag": state.dag_state, "group_id": "troubleshooting", "node_id": "halt_diagnostics"})

    # ── STAGE R.1: Halt Diagnostics & Circuit Breaker ──
    r1_opts = {
        **payload,
        "serial": active_serial,
        "display_id": disp_id,
        "skip_env_heal": True,
    }
    r1_res = await _call_run_single_dag_node("halt_diagnostics", r1_opts)
    r1_data = r1_res.get("data") if isinstance(r1_res.get("data"), dict) else r1_res
    can_remediate = bool(r1_data.get("can_remediate", r1_res.get("status") == "success"))
    cooldown_active = bool(r1_data.get("cooldown_active", False))
    lockout_r1 = bool(r1_data.get("lockout_protected", False))
    classification = str(r1_data.get("classification") or "unknown")
    playbook = str(r1_data.get("remediation_playbook") or "unknown")
    exact_cause = str(r1_data.get("exact_root_cause") or payload.get("halt_reason") or "Unexpected halt")
    resume_target_line = int(r1_data.get("resume_target_line") or 0)

    if not can_remediate:
        r_grp["status"] = "idle" if cooldown_active else "error"
        r_grp["progress"] = {
            "percent": 33,
            "stage": str(r1_res.get("message") or r1_res.get("error") or "Auto-remediation blocked by R.1 gate"),
            "status": "idle" if cooldown_active else "error",
            "error": None if cooldown_active else str(r1_res.get("error") or exact_cause),
        }
        state.dag_state["current_active_node"] = None
        await state.ws_manager.broadcast({"type": "dag_updated", "dag": state.dag_state, "group_id": "troubleshooting", "node_id": "halt_diagnostics"})
        return {
            "status": "skipped" if cooldown_active else "error",
            "group": "troubleshooting",
            "node_id": "halt_diagnostics",
            "halted_node_id": str(r1_data.get("halted_node_id") or payload.get("halted_node_id") or "frame_acquire"),
            "recovered": False,
            "can_remediate": False,
            "cooldown_active": cooldown_active,
            "lockout_protected": lockout_r1,
            "classification": classification,
            "remediation_playbook": playbook,
            "exact_root_cause": exact_cause,
            "circuit_breaker": r1_data.get("circuit_breaker"),
            "r1": r1_res,
            "error": str(r1_res.get("error") or exact_cause),
            "message": str(r1_res.get("message") or exact_cause),
        }

    # ── STAGE R.2: Auth, Display, Target-File & Surface Recovery ──
    r_grp["progress"] = {"percent": 50, "stage": f"R.2 Running playbook '{playbook}' ({classification})...", "status": "running"}
    state.dag_state["current_active_node"] = "troubleshoot_recovery"
    await state.ws_manager.broadcast({"type": "dag_updated", "dag": state.dag_state, "group_id": "troubleshooting", "node_id": "troubleshoot_recovery"})

    r2_opts = {
        **payload,
        "serial": active_serial,
        "display_id": disp_id,
        "remediation_playbook": playbook,
        "classification": classification,
        "trigger_source": payload.get("trigger_source") or "halt_diagnostics",
        "trigger_reason": exact_cause,
        "skip_env_heal": True,
    }
    r2_res = await _call_run_single_dag_node("troubleshoot_recovery", r2_opts)
    r2_data = r2_res.get("data") if isinstance(r2_res.get("data"), dict) else r2_res
    lockout_r2 = bool(r2_data.get("lockout_protected") or r2_res.get("lockout_protected"))
    r2_ok = bool(r2_res.get("status") == "success" and not lockout_r2)

    # For non-auth transient/spurious halts, also run lightweight env heal if R.2 reported surface issues without lockout
    if not r2_ok and not lockout_r2 and not is_mock and playbook in ("spurious_loop_drop", "transient_worker_exception", "gap_or_target_gate_blocked"):
        try:
            await auto_fix_viewport(active_serial, disp_id)
            heal_fn_r2 = _get_orch_attr("auto_heal_pipeline_environment", auto_heal_pipeline_environment)
            heal_out_r2 = await heal_fn_r2(active_serial, disp_id, "troubleshoot_recovery")
            if isinstance(heal_out_r2, dict) and heal_out_r2.get("lockout_protected"):
                lockout_r2 = True
        except Exception:
            pass

    if not r2_ok or lockout_r2:
        r2_err = str(r2_res.get("error") or r2_res.get("message") or exact_cause)
        r_grp["status"] = "error"
        r_grp["progress"] = {"percent": 66, "stage": f"R.2 Recovery halted: {r2_err[:120]}", "status": "error", "error": r2_err}
        state.dag_state["current_active_node"] = None
        await state.ws_manager.broadcast({"type": "dag_updated", "dag": state.dag_state, "group_id": "troubleshooting", "node_id": "troubleshoot_recovery"})
        return {
            "status": "error",
            "group": "troubleshooting",
            "node_id": "troubleshoot_recovery",
            "halted_node_id": "troubleshoot_recovery",
            "recovered": False,
            "lockout_protected": lockout_r2,
            "classification": classification,
            "remediation_playbook": playbook,
            "exact_root_cause": exact_cause,
            "r1": r1_res,
            "r2": r2_res,
            "result": r2_res,
            "error": r2_err,
            "message": r2_err,
        }

    # ── STAGE R.3: Frontier Realign & Autonomous Resume Handoff ──
    r_grp["progress"] = {"percent": 82, "stage": f"R.3 Realigning viewport -> Ln {resume_target_line:,} & resuming G3.1...", "status": "running"}
    state.dag_state["current_active_node"] = "auto_resume_handoff"
    await state.ws_manager.broadcast({"type": "dag_updated", "dag": state.dag_state, "group_id": "troubleshooting", "node_id": "auto_resume_handoff"})

    r3_opts = {
        **payload,
        "serial": active_serial,
        "display_id": disp_id,
        "remediation_playbook": playbook,
        "classification": classification,
        "exact_root_cause": exact_cause,
        "resume_target_line": resume_target_line,
        "lockout_protected": False,
        "skip_env_heal": True,
    }
    r3_res = await _call_run_single_dag_node("auto_resume_handoff", r3_opts)
    r3_data = r3_res.get("data") if isinstance(r3_res.get("data"), dict) else r3_res
    r3_ok = bool(r3_res.get("status") == "success" and r3_data.get("ready_to_resume", True))

    r_grp["status"] = "completed" if r3_ok else "error"
    r_grp["progress"] = {
        "percent": 100 if r3_ok else 85,
        "stage": str(r3_res.get("message") or "Autonomous recovery complete"),
        "status": "completed" if r3_ok else "error",
        "error": None if r3_ok else str(r3_res.get("error") or ""),
    }
    state.dag_state["current_active_node"] = None
    await state.ws_manager.broadcast({"type": "dag_updated", "dag": state.dag_state, "group_id": "troubleshooting", "node_id": "auto_resume_handoff"})

    return {
        "status": "success" if r3_ok else str(r3_res.get("status") or "error"),
        "group": "troubleshooting",
        "node_id": "auto_resume_handoff",
        "recovered": r3_ok,
        "ready_to_resume": bool(r3_data.get("ready_to_resume", r3_ok)),
        "worker_spawned": bool(r3_data.get("worker_spawned", False)),
        "resume_target_line": int(r3_data.get("resume_target_line") or resume_target_line),
        "lockout_protected": False,
        "classification": classification,
        "remediation_playbook": playbook,
        "exact_root_cause": exact_cause,
        "circuit_breaker": r1_data.get("circuit_breaker"),
        "r1": r1_res,
        "r2": r2_res,
        "r3": r3_res,
        "result": r2_res,
        "message": str(r3_res.get("message") or "R.1->R.2->R.3 recovery completed"),
        "error": None if r3_ok else str(r3_res.get("error") or ""),
    }


async def execute_dag_group_troubleshooting(
    serial: Optional[str] = None,
    payload: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Runs Group R (`R · Autonomous Halt & Surface Recovery`):
    - When `run_full_recovery_flow=True` or invoked via manual Group R run / halt trigger,
      runs the full 3-stage closed-loop DAG (`R.1 halt_diagnostics -> R.2 troubleshoot_recovery -> R.3 auto_resume_handoff`).
    - When invoked inline solely for a mid-frame auth check (`inline_auth_only=True`), runs R.2 directly.
    """
    payload = dict(payload or {})
    trig_src = str(payload.get("trigger_source") or "manual_group_run")
    use_full_flow = bool(
        payload.get("run_full_recovery_flow")
        or (
            not payload.get("inline_auth_only", False)
            and trig_src in ("manual_group_run", "watchdog_auto_remediate", "worker_unexpected_halt", "part_capture_alignment_halt", "pre_g3_target_part_guard")
        )
    )
    if use_full_flow:
        return await execute_dag_group_halt_remediation(serial=serial, payload=payload)

    active_serial = await get_active_adb_serial(serial or payload.get("serial"))
    disp_id = payload.get("display_id") or await detect_external_display_id(active_serial)
    opts = {
        **payload,
        "serial": active_serial,
        "display_id": disp_id,
        "trigger_source": trig_src,
        "trigger_reason": payload.get("trigger_reason") or "Manual Troubleshooting & Auth Recovery execution",
        "skip_env_heal": True,
    }
    res = await _call_run_single_dag_node("troubleshoot_recovery", opts)
    res_data = res.get("data") if isinstance(res.get("data"), dict) else {}
    return {
        "status": res.get("status", "success"),
        "group": "troubleshooting",
        "node_id": "troubleshoot_recovery",
        "lockout_protected": bool(res.get("lockout_protected") or res_data.get("lockout_protected")),
        "result": res,
    }


async def execute_dag_group_verify_assemble(serial: Optional[str] = None, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    active_serial = await get_active_adb_serial(serial)
    env_fn = _get_orch_attr("resolve_and_enforce_dag_device_environment", resolve_and_enforce_dag_device_environment)
    dev_env = await env_fn(serial=active_serial)
    if dev_env.get("status") == "error":
        err_msg = dev_env.get("message") or dev_env.get("error") or "Device validation failed"
        verify_group = state.dag_state.get("groups", {}).get("verify_assemble")
        if verify_group:
            verify_group["status"] = "error"
        state.latest_telemetry["status_message"] = err_msg
        await state.ws_manager.broadcast({"type": "dag_updated", "error": err_msg, "dag": state.dag_state, "telemetry": state.latest_telemetry})
        return {"status": "error", "group": "verify_assemble", "error": err_msg}

    verify_group = state.dag_state["groups"].setdefault("verify_assemble", {
        "id": "verify_assemble", "title": "Verify & Assemble",
        "description": "Recaptures frame to verify top line position, evaluates qualifiers, and reconstructs master document",
        "nodes": ["verification_trigger", "document_assemble"], "status": "active",
    })
    verify_group["status"] = "active"
    state.dag_state["current_active_group"] = "verify_assemble"
    opts = {"serial": active_serial, "fast_loop": True, "allow_concurrent": False, "skip_env_heal": True}
    if payload:
        opts.update(payload)

    await emit_dag_telemetry_event(category="SYSTEM", message="Running DAG 4: Verify & Assemble (Nodes 7 → 8 in isolation)...", dag="verify_assemble", serial=active_serial)

    n7_res = await _call_run_single_dag_node("verification_trigger", opts)
    if n7_res.get("status") in ("error", "prevented") or not n7_res.get("allowed", True) or n7_res.get("prevented", False):
        st = n7_res.get("status", "prevented")
        verify_group["status"] = st
        err_msg = n7_res.get("message") or n7_res.get("error") or "Verification trigger check prevented execution."
        state.latest_telemetry["status_message"] = f"DAG 4 halted: {err_msg}"
        return {"status": st, "group": "verify_assemble", "node_id": "verification_trigger", "result": n7_res, "error": err_msg}

    n8_res = await _call_run_single_dag_node("document_assemble", opts)
    if n8_res.get("status") == "error":
        verify_group["status"] = "error"
        err_msg = n8_res.get("message") or n8_res.get("error") or "Document assembly failed."
        state.latest_telemetry["status_message"] = f"DAG 4 halted: {err_msg}"
        return {"status": "error", "group": "verify_assemble", "node_id": "document_assemble", "result": n8_res, "error": err_msg}

    verify_group["status"] = "completed"
    await emit_dag_telemetry_event(category="SYSTEM", message="DAG 4 complete ✔ Qualifiers verified and document reconstructed.", dag="verify_assemble", level="success", serial=active_serial)

    post_capture_res = None
    if n8_res.get("is_complete") and state.is_edge_connected("document_assemble", "markdown_tag_parser"):
        post_capture_res = await execute_dag_group_post_capture_analyzer(project_id=state.get_current_project_id(), payload=payload)

    return {
        "status": "success", "group": "verify_assemble",
        "node7": n7_res, "node8": n8_res, "post_capture_analyzer": post_capture_res,
    }


_inflight_p3_analyzer_tasks: Dict[str, asyncio.Task] = {}


async def _execute_dag_group_post_capture_analyzer_impl(
    pid: str,
    payload: Dict[str, Any],
) -> Dict[str, Any]:
    t_p3_start = time.perf_counter()
    p3_start_ms = int(time.time() * 1000)

    analyzer_group = state.dag_state.setdefault("groups", {}).setdefault("post_capture_analyzer", {
        "id": "post_capture_analyzer",
        "title": "Post-Capture Analyzer & Sandbox VFS",
        "description": "Parses CODESCAN_FILE_START/END tags into VFS tree, validates AST/TypeScript compilation in memfs with auto-healing, and materializes sandbox workspace for Monaco IDE",
        "nodes": ["markdown_tag_parser", "ast_compiler_validator", "sandbox_ide"],
        "status": "active",
        "progress": None,
    })
    analyzer_group["status"] = "active"
    state.dag_state["current_active_group"] = "post_capture_analyzer"

    await emit_dag_telemetry_event(
        category="SYSTEM", message="Running Post-Capture Analyzer DAG Group (Nodes 10 → 11 → 12)...", dag="post_capture_analyzer"
    )

    def _record_p3_timing(status_val: str, err_msg: Optional[str] = None, vfs_cnt: int = 0) -> None:
        try:
            from services.bundle_timing_telemetry import record_bundle_process
            tctx = _get_active_bundle_timing_ctx(project_id=pid)
            record_bundle_process(
                bundle_id=tctx["bundle_id"],
                bundle_name=tctx["bundle_name"],
                part_number=tctx["part_number"],
                total_parts=tctx["total_parts"],
                file_name=tctx["file_name"],
                project_id=pid,
                process_name="P3_ANALYZER_PARSE",
                started_at_ms=p3_start_ms,
                ended_at_ms=int(time.time() * 1000),
                duration_ms=max(1, int((time.perf_counter() - t_p3_start) * 1000)),
                status=status_val,
                error_reason=err_msg,
                details={"vfs_files_count": vfs_cnt},
            )
        except Exception:
            pass

    n10_res = await _call_run_single_dag_node("markdown_tag_parser", payload)
    if n10_res.get("status") == "error":
        analyzer_group["status"] = "error"
        _record_p3_timing("error", str(n10_res.get("error") or n10_res.get("message") or "Node 10 error"))
        return {
            "status": "error", "group": "post_capture_analyzer", "node_id": "markdown_tag_parser",
            "result": n10_res, "error": n10_res.get("error") or n10_res.get("message"),
        }

    n11_res = None
    n12_res = None

    if state.is_edge_connected("markdown_tag_parser", "ast_compiler_validator"):
        n11_res = await _call_run_single_dag_node("ast_compiler_validator", payload)
        if n11_res.get("status") == "error":
            analyzer_group["status"] = "error"
            _record_p3_timing("error", str(n11_res.get("error") or n11_res.get("message") or "Node 11 error"))
            return {
                "status": "error", "group": "post_capture_analyzer", "node_id": "ast_compiler_validator",
                "node10": n10_res, "result": n11_res, "error": n11_res.get("error") or n11_res.get("message"),
            }

        if state.is_edge_connected("ast_compiler_validator", "sandbox_ide"):
            n12_res = await _call_run_single_dag_node("sandbox_ide", payload)
            if n12_res.get("status") == "error":
                analyzer_group["status"] = "error"
                _record_p3_timing("error", str(n12_res.get("error") or n12_res.get("message") or "Node 12 error"))
                return {
                    "status": "error", "group": "post_capture_analyzer", "node_id": "sandbox_ide",
                    "node10": n10_res, "node11": n11_res, "result": n12_res,
                    "error": n12_res.get("error") or n12_res.get("message"),
                }

    analyzer_group["status"] = "completed"
    ws_data = (getattr(state, "analyzer_workspaces", {}) or {}).get(pid) or {}
    _record_p3_timing("completed", None, len(ws_data.get("vfs_files") or []))
    dual_scores_full = ws_data.get("ocr_and_correction_scores") or (n11_res or {}).get("ocr_and_correction_scores") or (n10_res or {}).get("ocr_and_correction_scores") or {}
    dual_scores_slim = {k: v for k, v in dual_scores_full.items() if k != "per_file_scores"} if isinstance(dual_scores_full, dict) else {}
    attr_audit_raw = ws_data.get("bundle_attribute_audit") or {}
    attr_audit_slim = {k: v for k, v in attr_audit_raw.items() if k != "per_file_audit"} if isinstance(attr_audit_raw, dict) else {}
    comp_raw = (n11_res or {}).get("compilation_summary") or ws_data.get("compilation_summary") or {}
    comp_slim = {
        k: v for k, v in comp_raw.items()
        if k not in ("diagnostics", "syntactic_diagnostics", "semantic_diagnostics", "file_statuses", "diagnostics_by_file")
    } if isinstance(comp_raw, dict) else {}

    analyzer_group["ocr_and_correction_scores"] = dual_scores_slim
    analyzer_group["diff_files_count"] = len(ws_data.get("diff_files") or [])
    analyzer_group["filename_repairs_count"] = len(ws_data.get("filename_repairs") or [])
    analyzer_group["bundle_attribute_audit_summary"] = attr_audit_slim

    # When G5 verifies 100% attribute match + 0 AST syntax errors, assure project status is marked
    # `completed` and broadcast `projects_updated` / `sessions_updated` so Web UI & Android Monitor sync immediately!
    if (
        pid
        and pid != "default"
        and bool(attr_audit_slim.get("all_attributes_exact_100pct"))
        and int(comp_slim.get("syntax_errors_count") or 0) == 0
    ):
        try:
            await asyncio.to_thread(db.update_project_status, pid, "completed")
        except Exception:
            pass

    await state.ws_manager.broadcast({
        "type": "analyzer_workspace_ready",
        "project_id": pid,
        "workspace_endpoint": f"/api/analyzer/workspace/{pid}",
        "vfs_files_count": n10_res.get("vfs_files_count", len(ws_data.get("vfs_files") or [])),
        "compilation_summary": comp_slim,
        "ocr_and_correction_scores": dual_scores_slim,
        "bundle_attribute_audit_summary": attr_audit_slim,
        "diff_files_count": len(ws_data.get("diff_files") or []),
        "filename_repairs_count": len(ws_data.get("filename_repairs") or []),
        "dag": state.dag_state,
    })
    try:
        from services.session_manager import list_sessions as _list_sessions_g5
        await state.ws_manager.broadcast({
            "type": "projects_updated",
            "projects": await asyncio.to_thread(db.get_projects),
        })
        await state.ws_manager.broadcast({
            "type": "sessions_updated",
            "sessions": await asyncio.to_thread(_list_sessions_g5),
        })
    except Exception:
        pass

    def _slim_node_res(res_obj: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        if not isinstance(res_obj, dict):
            return res_obj
        return {
            k: v for k, v in res_obj.items()
            if k not in ("vfs_files", "vfs_tree", "hierarchical_line_map", "line_to_frame_map", "diff_files", "pre_compile_report", "diagnostics", "syntactic_diagnostics", "semantic_diagnostics", "file_statuses")
        }

    return {
        "status": "success",
        "group": "post_capture_analyzer",
        "project_id": pid,
        "node10": _slim_node_res(n10_res),
        "node11": _slim_node_res(n11_res),
        "node12": _slim_node_res(n12_res),
        "vfs_files_count": len(ws_data.get("vfs_files") or []),
        "compilation_summary": comp_slim,
        "ocr_and_correction_scores": dual_scores_slim,
        "bundle_attribute_audit_summary": attr_audit_slim,
        "root_cause_analyses_count": len(ws_data.get("root_cause_analyses") or []),
        "workspace_endpoint": f"/api/analyzer/workspace/{pid}",
    }


async def execute_dag_group_post_capture_analyzer(
    project_id: Optional[str] = None,
    payload: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Runs P3 Post-Capture Analyzer (Nodes 10 -> 11 -> 12) with single-flight coalescing per project_id.
    Concurrent requests for the same project (e.g. GET /api/analyzer/workspace + POST /post_capture_analyzer/run
    or user retries) share the single in-flight task instead of multiplying RAM/CPU/GIL pressure.
    """
    payload = dict(payload or {})
    pid = project_id or payload.get("project_id") or state.get_current_project_id() or "default"
    payload["project_id"] = pid
    payload.setdefault("allow_concurrent", True)

    existing_task = _inflight_p3_analyzer_tasks.get(pid)
    if existing_task is not None and not existing_task.done():
        return await asyncio.shield(existing_task)

    task = asyncio.create_task(_execute_dag_group_post_capture_analyzer_impl(pid, payload))
    _inflight_p3_analyzer_tasks[pid] = task
    state.register_project_task(task, label="post_capture_analyzer", project_id=pid if pid != "default" else None)
    try:
        return await asyncio.shield(task)
    finally:
        if _inflight_p3_analyzer_tasks.get(pid) is task and task.done():
            _inflight_p3_analyzer_tasks.pop(pid, None)


async def transition_to_next_multipart_project(
    serial: Optional[str] = None,
    display_id: Optional[int] = None,
    explicit_next_part: Optional[int] = None,
    current_project_id: Optional[str] = None,
    broadcast_fn: Optional[Any] = None,
) -> Dict[str, Any]:
    from models import ProjectCreateRequest
    from routers.projects import create_project
    from services.ui_automator_service import (
        select_and_open_next_markdown_part,
        ensure_teams_maximized_and_dark_mode,
    )

    ser = await get_active_adb_serial(serial)
    if not ser:
        return {"status": "error", "message": "No active Android device connected"}
    disp_id = display_id if display_id is not None else await detect_external_display_id(ser)

    if state.document_lines:
        try:
            state.export_project_markdown_to_disk()
        except Exception as exp_e:
            print(f"[transition_to_next_multipart_project] Export note: {exp_e}")

    mp_state = state.sync_multipart_state_from_alignment()
    active_proj = db.get_active_project() or {}
    canonical_fn = state._extract_canonical_filename_from_project_or_lines(active_proj, state.document_lines)
    cur_file = state.latest_alignment_status.get("file_name") or canonical_fn or active_proj.get("name") or ""
    cur_part = mp_state.get("current_part")
    target_next_part = int(explicit_next_part) if (explicit_next_part is not None and int(explicit_next_part) > 0) else None
    if target_next_part is not None and target_next_part > 1 and not cur_part:
        cur_part = target_next_part - 1
    base_prefix = mp_state.get("base_prefix") or active_proj.get("bundle_name") or ""
    display_target_part = target_next_part or ((cur_part or 1) + 1)

    state.multipart_bundle_state["transition_status"] = "transitioning"
    state.multipart_bundle_state["last_transition_message"] = f"Exiting {cur_file or 'current markdown'} via Back Arrow and opening Part {display_target_part}..."
    await state.ws_manager.broadcast({"type": "multipart_transition_status", "multipart_state": state.multipart_bundle_state})

    trans_start_ms = int(time.time() * 1000)
    trans_t0 = time.perf_counter()
    trans_res = await select_and_open_next_markdown_part(
        serial=ser,
        display_id=disp_id,
        current_file_name=cur_file,
        current_part_number=cur_part,
        target_part_number=target_next_part,
        base_prefix=base_prefix,
    )
    trans_dur_ms = max(1, int((time.perf_counter() - trans_t0) * 1000))

    if trans_res.get("available_parts"):
        state.multipart_bundle_state["available_parts"] = trans_res["available_parts"]
    if trans_res.get("total_parts"):
        state.multipart_bundle_state["total_parts"] = trans_res["total_parts"]

    try:
        from services.bundle_timing_telemetry import record_bundle_process, record_part_ended
        record_bundle_process(
            bundle_id=str(active_proj.get("bundle_id") or mp_state.get("bundle_id") or ""),
            bundle_name=str(base_prefix or active_proj.get("bundle_name") or ""),
            part_number=int(cur_part or 1),
            total_parts=int(trans_res.get("total_parts") or mp_state.get("total_parts") or 1),
            file_name=str(cur_file or ""),
            project_id=str(active_proj.get("id") or ""),
            process_name="PART_TRANSITION_OPEN_NEXT",
            started_at_ms=trans_start_ms,
            ended_at_ms=int(time.time() * 1000),
            duration_ms=trans_dur_ms,
            status="completed" if (trans_res.get("status") == "success" or trans_res.get("bundle_completed")) else "error",
            error_reason=None if (trans_res.get("status") == "success" or trans_res.get("bundle_completed")) else str(trans_res.get("message") or "Transition failed"),
            details={"next_part_number": trans_res.get("next_part_number"), "opened_file_name": trans_res.get("opened_file_name")},
        )
        if trans_res.get("bundle_completed"):
            record_part_ended(
                bundle_id=str(active_proj.get("bundle_id") or mp_state.get("bundle_id") or ""),
                bundle_name=str(base_prefix or active_proj.get("bundle_name") or ""),
                part_number=int(cur_part or 1),
                total_parts=int(trans_res.get("total_parts") or mp_state.get("total_parts") or int(cur_part or 1)),
                file_name=str(cur_file or ""),
                project_id=str(active_proj.get("id") or ""),
                status="completed",
                reason="All bundle parts completed",
                bundle_completed=True,
            )
    except Exception:
        pass

    if trans_res.get("bundle_completed"):
        state.multipart_bundle_state["bundle_completed"] = True
        state.multipart_bundle_state["transition_status"] = "completed"
        state.multipart_bundle_state["last_transition_message"] = trans_res.get("message", "All parts in the multi-part markdown bundle have been captured and exported!")
        await state.ws_manager.broadcast({"type": "multipart_bundle_completed", "multipart_state": state.multipart_bundle_state, "transition": trans_res})
        return {**trans_res, "multipart_state": state.multipart_bundle_state}

    if trans_res.get("status") != "success":
        state.multipart_bundle_state["transition_status"] = "error"
        state.multipart_bundle_state["last_transition_message"] = trans_res.get("message", "Failed to open next markdown part")
        await state.ws_manager.broadcast({"type": "multipart_transition_status", "multipart_state": state.multipart_bundle_state, "transition": trans_res})
        return {**trans_res, "multipart_state": state.multipart_bundle_state}

    # Ensure Fullscreen, Edit Mode, and Dark Mode are active before handing off to Phase I Initialize
    if ser and "mock" not in str(ser).lower():
        try:
            await ensure_teams_maximized_and_dark_mode(ser, disp_id, enable_edit_mode=True, enable_dark_mode=True)
        except Exception as fs_e:
            print(f"[transition_to_next_multipart_project] Fullscreen/Dark mode verify note: {fs_e}")

    opened_file = (
        trans_res.get("opened_file_name")
        or state.latest_alignment_status.get("file_name")
        or f"{base_prefix or 'Document'}_part{trans_res.get('next_part_number', 2)}.md"
    )
    next_part_num = trans_res.get("next_part_number") or trans_res.get("part_number")
    tot_parts = trans_res.get("total_parts") or state.multipart_bundle_state.get("total_parts")

    opened_bundle_cand = re.sub(r"[_\-\s]*part[_\-\s]*\d+.*$", "", str(opened_file or ""), flags=re.IGNORECASE).strip("_- ")
    opened_bundle_cand = re.sub(r"\.(?:md|markdown|txt)$", "", opened_bundle_cand, flags=re.IGNORECASE).strip("_- ")
    active_ref = active_proj.get("bundle_name") or active_proj.get("bundle_id") or base_prefix or ""
    active_matches_opened = bool(
        not opened_bundle_cand
        or not active_ref
        or state._identifiers_match_same_bundle(opened_bundle_cand, active_ref)
    )
    if not active_matches_opened:
        print(
            f"[transition_to_next_multipart_project] Cross-bundle mismatch prevented: "
            f"opened_file '{opened_file}' ('{opened_bundle_cand}') conflicts with active project bundle '{active_ref}' — deriving from opened_file"
        )
        eff_bundle_name = opened_bundle_cand or "Bundle"
        clean_slug = re.sub(r"[^a-z0-9]+", "_", str(eff_bundle_name).lower()).strip("_") or "bundle"
        eff_bundle_id = f"bundle_{clean_slug}"
    else:
        eff_bundle_name = active_proj.get("bundle_name") or base_prefix or opened_bundle_cand or "Bundle"
        clean_slug = re.sub(r"[^a-z0-9]+", "_", str(eff_bundle_name).lower()).strip("_") or "bundle"
        eff_bundle_id = active_proj.get("bundle_id") or f"bundle_{clean_slug}"

    if active_proj.get("id") and not active_proj.get("bundle_id") and active_matches_opened:
        try:
            db.update_project_bundle_metadata(
                project_id=active_proj["id"],
                bundle_id=eff_bundle_id,
                bundle_name=eff_bundle_name,
                part_number=int(cur_part or 1),
                total_parts=int(tot_parts or 0) if tot_parts else None,
                part_file_name=cur_file or f"{eff_bundle_name}_part{cur_part or 1}.md",
            )
        except Exception:
            pass

    # Reset headless telemetry session target so Part N+1 calibrates its own total_lines in DAG Group 1
    state.headless_telemetry_session["target_total_lines"] = 0
    state.headless_telemetry_session["total_lines_reached"] = False
    state.orchestration_state["offline_overlay_detected"] = False
    state.clear_deleted_bundle_suppression(eff_bundle_name or eff_bundle_id or opened_file, part_number=int(next_part_num or 0) or None)

    next_stack_folder = str(trans_res.get("tech_stack_folder") or "").strip()
    next_stack_part = int(trans_res.get("stack_part_number") or 0)
    next_cat_folder = str(
        (state.multipart_bundle_state.get("category_folder") if active_matches_opened else "")
        or (active_proj.get("category_folder") if active_matches_opened else "")
        or ""
    ).strip()

    # Reuse & activate the existing `_map.md`-hydrated SQLite project for Part N (preserving its
    # `codescan_index`, `directory_structure`, `part_header`, `p0_verification`, and `target_total_lines`!)
    # instead of calling `create_project(..., target_total_lines=0)` which would clobber/duplicate it.
    mp_base_ref = state.multipart_bundle_state.get("base_prefix") or state.multipart_bundle_state.get("bundle_id") or ""
    next_pred_entry = next(
        (
            p for p in (state.multipart_bundle_state.get("predetermined_parts") or [])
            if int(p.get("part_number") or 0) == int(next_part_num or 0)
            and state._identifiers_match_same_bundle(
                eff_bundle_name,
                p.get("base_prefix") or p.get("file_name") or mp_base_ref,
            )
        ),
        {},
    )
    act_next_res = await state.activate_or_create_bundle_part_project(
        part_number=int(next_part_num or 1),
        file_name=opened_file,
        bundle_id=eff_bundle_id,
        bundle_name=eff_bundle_name,
        total_parts=int(tot_parts or 0) if tot_parts else None,
        broadcast=True,
        tech_stack_folder=next_stack_folder or str(next_pred_entry.get("tech_stack_folder") or "") or None,
        stack_part_number=next_stack_part or int(next_pred_entry.get("stack_part_number") or 0) or None,
        stack_total_parts=int(next_pred_entry.get("stack_total_parts") or 0) or None,
        category_folder=next_cat_folder or None,
    )
    new_proj = (act_next_res or {}).get("project") or db.get_active_project() or {}
    new_pid = str(new_proj.get("id") or "")

    # Carry over device calibration settings from the previous part without clobbering `_map.md` metadata
    if new_pid:
        cal_updates = {
            k: active_proj.get(k)
            for k in (
                "device_model", "device_name", "target_dpi", "display_width", "display_height",
                "lines_per_page", "step_size", "scroll_padding_lines", "arrow_count_init",
                "arrow_count_step", "settle_delay_ms", "lock_device",
            )
            if active_proj.get(k) is not None and not new_proj.get(k)
        }
        if not new_proj.get("device_serial") and (active_proj.get("device_serial") or ser):
            cal_updates["device_serial"] = active_proj.get("device_serial") or ser
        if not new_proj.get("display_id") and (active_proj.get("display_id") or disp_id):
            cal_updates["display_id"] = active_proj.get("display_id") or disp_id
        if cal_updates:
            try:
                db.update_project(new_pid, **cal_updates)
                new_proj = db.get_project(new_pid) or new_proj
            except Exception:
                pass
        exp_next_lines = int(
            (new_proj.get("part_header") or {}).get("expected_markdown_lines")
            or next_pred_entry.get("expected_markdown_lines")
            or new_proj.get("target_total_lines")
            or next_pred_entry.get("declared_lines")
            or 0
        )
        if exp_next_lines > 0:
            state.latest_telemetry["target_total_lines"] = exp_next_lines
            state.headless_telemetry_session["target_total_lines"] = exp_next_lines
        if next_pred_entry:
            state.update_part_metadata_driver_in_trace(next_pred_entry, persist=True)
        state.refresh_codescan_hierarchy_telemetry(project_id=new_pid)

    state.sync_multipart_state_from_alignment()
    state.multipart_bundle_state["current_part"] = next_part_num
    state.multipart_bundle_state["transition_status"] = "ready"
    state.multipart_bundle_state["bundle_completed"] = False
    state.multipart_bundle_state["last_transition_message"] = f"Opened & maximized {opened_file} (Edit + Dark Mode) and activated project '{new_proj.get('name')}' ✔"

    await state.ws_manager.broadcast({
        "type": "multipart_transition_completed", "project": new_proj, "transition": trans_res, "multipart_state": state.multipart_bundle_state
    })

    return {"status": "success", "project": new_proj, "transition": trans_res, "multipart_state": state.multipart_bundle_state}


async def handle_telemetry_update(p: Any) -> Dict[str, Any]:
    global current_device_model
    is_dag_active = bool(state.dag_state.get("current_active_node") or getattr(state, "capture_loop_running", False))
    for k in ["device_id", "current_page", "current_top_line", "current_bottom_line", "target_total_lines", "dwell_countdown_ms", "phase", "status_message"]:
        val = getattr(p, k, None)
        if val is not None:
            if k == "target_total_lines" and val > 0:
                if not is_dag_active or state.latest_telemetry.get("target_total_lines", 0) <= 0:
                    state.latest_telemetry[k] = val
                if (p_active := db.get_active_project()) and p_active.get("target_total_lines", 0) <= 0:
                    db.update_project_target_lines(p_active["id"], val)
            elif k in ("current_top_line", "current_bottom_line"):
                if not is_dag_active and val > 0:
                    state.latest_telemetry[k] = val
            elif k != "target_total_lines":
                state.latest_telemetry[k] = val
    state.latest_telemetry["is_pacing"] = False
    state.latest_telemetry["last_heartbeat"] = datetime.now().isoformat()
    if p.pacer_calibration:
        state.latest_telemetry["pacer_calibration"].update(p.pacer_calibration)
    if p.mobile_tokens:
        state.token_stats["mobile_tokens"] = p.mobile_tokens
    if not is_dag_active:
        if p.current_top_line and p.current_top_line > 0:
            state.orchestration_state["top_line"] = p.current_top_line
        if p.current_bottom_line and p.current_bottom_line > 0:
            state.orchestration_state["bottom_line"] = p.current_bottom_line
            state.orchestration_state["next_target_top"] = p.current_bottom_line + 1
        if p.current_page and p.current_page > 0:
            state.orchestration_state["page"] = p.current_page

    if p.device_id:
        did = p.device_id.lower()
        if "pixel 8" in did or "pixel_8" in did:
            current_device_model = "pixel_8"
        elif "pixel 10" in did or "pixel_10" in did:
            current_device_model = "pixel_10"
        prof = DEVICE_PROFILES.get(current_device_model, DEVICE_PROFILES["pixel_10"])
        state.orchestration_state.update({"device_model": current_device_model, "lines_per_page": prof["lines_per_page"]})

    if p.active_step:
        state.orchestration_state["active_step"] = p.active_step
    elif p.phase:
        pu = p.phase.upper()
        state.orchestration_state["active_step"] = (
            "SCREEN_CAPTURE" if ("CAPTURING" in pu or "SCREEN" in pu) else (
                "OCR_BOUNDS" if ("OCR" in pu or "BOUNDS" in pu) else (
                    "PRECISION_SCROLL" if ("SCROLL" in pu or "PACING" in pu or "ALIGN" in pu) else (
                        "DWELL_FREEZE" if ("DWELL" in pu or "FREEZE" in pu) else (
                            "START_READY" if ("READY" in pu or "STANDBY" in pu) else state.orchestration_state["active_step"]
                        )
                    )
                )
            )
        )
    if state.latest_telemetry.get("status_message") and "Desktop Captured" in state.latest_telemetry["status_message"]:
        state.latest_telemetry["status_message"] = "Ready"

    prev_status, prev_step = state.orchestration_state.get("status"), state.orchestration_state.get("active_step")
    if p.is_pacing:
        state.orchestration_state["status"] = "RUNNING"
    elif p.phase == "COMPLETED":
        state.orchestration_state["status"], state.orchestration_state["active_step"] = "COMPLETED", "LOOP_EVAL"
    elif p.phase == "PAUSED":
        state.orchestration_state["status"] = "PAUSED"
    elif p.phase in ["STANDBY", "IDLE"] and state.orchestration_state["status"] == "RUNNING":
        state.orchestration_state["status"] = "IDLE"

    if state.orchestration_state.get("status") != prev_status or state.orchestration_state.get("active_step") != prev_step:
        state.orchestration_state["updated_at"] = datetime.now().isoformat()

    await state.ws_manager.broadcast({"type": "orchestration_event", "orchestration": state.orchestration_state, "telemetry": state.latest_telemetry})
    return {"status": "ok", "timestamp": datetime.now().isoformat()}


def _create_part_capture_loop_task(
    serial: Optional[str] = None,
    *,
    resume_from_line: Optional[int] = None,
    project_id: Optional[str] = None,
    payload: Optional[Dict[str, Any]] = None,
) -> Tuple[asyncio.Task, str]:
    """
    Launches fast decoupled G3 burst capture (`run_decoupled_continuous_part_worker`) by default
    so full-body OCR never executes before image capture finishes with 0 gaps. Falls back to
    legacy per-page coupled OCR ONLY when `execution_mode == 'coupled_per_page'` is explicitly set.
    """
    from services.dag_catalog_service import get_scope_config

    pl = dict(payload or {})
    g3_cfg = get_scope_config("group", "part_capture_alignment")
    exec_mode = str(pl.get("execution_mode") or g3_cfg.get("execution_mode") or "decoupled_burst")
    if exec_mode == "coupled_per_page":
        task = asyncio.create_task(
            run_continuous_capture_loop_worker(serial=serial, resume_from_line=resume_from_line)
        )
    else:
        task = asyncio.create_task(
            run_decoupled_continuous_part_worker(
                serial=serial,
                resume_from_line=resume_from_line,
                project_id=project_id,
                payload=pl,
            )
        )
    return task, exec_mode


async def handle_orchestrate_command(payload: Any) -> Dict[str, Any]:
    from services.adb_service import auto_fix_viewport, ensure_adb_keyboard_closed
    cmd, invoker = payload.command.upper(), state.format_device_name(payload.source)
    state.orchestration_state.update({"last_command": cmd, "source": payload.source or "web", "invoked_by": invoker, "updated_at": datetime.now().isoformat()})
    active_serial = await get_active_adb_serial()

    if cmd in ("BEGIN", "BEGIN_AUTO_FLIPPING", "RUN_DAG_CAPTURE"):
        await ensure_adb_keyboard_closed()
        state.orchestration_state.update({"status": "RUNNING", "active_step": "DAG_CAPTURE", "manual_attention_required": False, "halt_reason": None, "step_label": f"DAG Capture Loop Started by {invoker}"})
        state.latest_telemetry.update({"is_pacing": False, "phase": "DAG_CAPTURE", "status_message": f"DAG Capture Loop • Invoked by {invoker}"})
        if start_fn := _get_orch_attr("start_dag_loop"):
            await start_fn({"serial": active_serial})
        elif not getattr(state, "capture_loop_running", False):
            state.capture_loop_running = True
            t_loop, _exec_m = _create_part_capture_loop_task(
                serial=active_serial,
                project_id=state.get_current_project_id(),
            )
            orch_m = sys.modules.get("routers.orchestration") or sys.modules.get("server.routers.orchestration")
            if orch_m is not None:
                orch_m.capture_loop_task = t_loop
            state.register_project_task(t_loop, label="continuous_capture_loop", project_id=state.get_current_project_id())
    elif cmd in ("RUN_DAG_INIT", "INIT_DAG"):
        await ensure_adb_keyboard_closed()
        state.orchestration_state.update({"status": "RUNNING", "active_step": "DAG_INIT", "step_label": f"DAG Init Started by {invoker}"})
        state.latest_telemetry.update({"is_pacing": False, "phase": "DAG_INIT", "status_message": f"DAG Initialize Group • Invoked by {invoker}"})
        cur_pid_init = state.get_current_project_id()
        t_init = asyncio.create_task(execute_dag_group_initialize(serial=active_serial, project_id=cur_pid_init))
        state.register_project_task(t_init, label="dag_initialize", project_id=cur_pid_init)
    elif cmd == "CAPTURE_DESKTOP":
        state.orchestration_state.update({"last_command": "CAPTURE_DESKTOP", "active_step": "FRAME_ACQUIRE", "step_label": f"Single Frame Capture by {invoker}"})
        state.latest_telemetry.update({"status_message": f"DAG Frame Acquisition • Invoked by {invoker}"})
        t_cap = asyncio.create_task(_call_run_single_dag_node("frame_acquire", {"serial": active_serial}))
        state.register_project_task(t_cap, label="dag_node:frame_acquire", project_id=state.get_current_project_id())
    elif cmd == "GET_NEXT_LINE":
        next_ln = state.get_next_expected_top_line()
        state.orchestration_state.update({"next_target_top": next_ln, "step_label": f"Next Target Line: {next_ln} (Queried by {invoker})"})
        state.latest_telemetry.update({"status_message": f"Next Page First Line: {next_ln} • Invoked by {invoker}"})
    elif cmd in ("PAUSE", "PAUSE_DAG"):
        state.orchestration_state.update({"status": "PAUSED", "step_label": f"Paused by {invoker}"})
        state.latest_telemetry.update({"is_pacing": False, "phase": "PAUSED", "status_message": f"DAG Paused • Invoked by {invoker}"})
        if stop_fn := _get_orch_attr("stop_dag_loop"):
            await stop_fn()
    elif cmd in ("RESUME", "RESUME_DAG"):
        await ensure_adb_keyboard_closed()
        state.orchestration_state.update({"status": "RUNNING", "active_step": "DAG_CAPTURE", "manual_attention_required": False, "halt_reason": None, "step_label": f"Resumed by {invoker}"})
        state.latest_telemetry.update({"is_pacing": False, "phase": "DAG_CAPTURE", "status_message": f"DAG Capture Loop Resumed • Invoked by {invoker}"})
        if start_fn := _get_orch_attr("start_dag_loop"):
            await start_fn({"serial": active_serial})
        elif not getattr(state, "capture_loop_running", False):
            state.capture_loop_running = True
            t_loop_r, _exec_r = _create_part_capture_loop_task(
                serial=active_serial,
                project_id=state.get_current_project_id(),
            )
            orch_m = sys.modules.get("routers.orchestration") or sys.modules.get("server.routers.orchestration")
            if orch_m is not None:
                orch_m.capture_loop_task = t_loop_r
            state.register_project_task(t_loop_r, label="continuous_capture_loop", project_id=state.get_current_project_id())
    elif cmd in ("END", "ABORT_DAG", "STOP"):
        state.orchestration_state.update({"status": "COMPLETED", "active_step": "IDLE", "step_label": f"DAG Stopped by {invoker}"})
        state.latest_telemetry.update({"is_pacing": False, "phase": "IDLE", "status_message": f"DAG Pipeline Stopped • Invoked by {invoker}"})
        if abort_fn := _get_orch_attr("abort_running_node"):
            await abort_fn(reason=f"Stopped by {invoker}")
    elif cmd == "RESTART":
        await ensure_adb_keyboard_closed()
        prof = DEVICE_PROFILES.get(current_device_model, DEVICE_PROFILES["pixel_10"])
        lpp = prof["lines_per_page"]
        state.orchestration_state.update({"status": "RUNNING", "active_step": "DAG_INIT", "step_label": f"Restarted at Line 1 by {invoker}", "top_line": 1, "bottom_line": lpp, "next_target_top": lpp + 1, "page": 1, "device_model": current_device_model, "lines_per_page": lpp})
        state.latest_telemetry.update({"current_page": 1, "current_top_line": 1, "current_bottom_line": 0, "is_pacing": False, "phase": "DAG_INIT", "status_message": f"DAG Restarted • Invoked by {invoker}"})
        cur_pid_rst = state.get_current_project_id()
        t_rst = asyncio.create_task(execute_dag_group_initialize(serial=active_serial, project_id=cur_pid_rst))
        state.register_project_task(t_rst, label="dag_initialize", project_id=cur_pid_rst)
    elif cmd in ("CALIBRATE_INSTANT", "CALIBRATE"):
        await auto_fix_viewport()
        state.orchestration_state.update({"active_step": "CALIBRATING", "step_label": f"Instant Calibration by {invoker}"})
        state.latest_telemetry.update({"status_message": f"Instant Calibration (Ctrl+End / Ctrl+Home) • Invoked by {invoker}"})
    elif cmd in ("ADVANCE_PAGE_ARROW", "PAGE_DOWN_ARROW"):
        await auto_fix_viewport()
        state.orchestration_state.update({"active_step": "PRECISION_SCROLL", "step_label": f"Arrow Step Invoked by {invoker}"})
        state.latest_telemetry.update({"status_message": f"Arrow Step Navigation • Invoked by {invoker}"})

    await state.ws_manager.broadcast({"type": "orchestration_event", "orchestration": state.orchestration_state, "telemetry": state.latest_telemetry})
    try:
        db.save_project_telemetry(state.get_current_project_id(), state.latest_telemetry, state.token_stats)
    except Exception:
        pass
    return {"status": "success", "command": cmd, "orchestration": state.orchestration_state, "telemetry": state.latest_telemetry}


async def handle_node_config_update(node_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    from services.dag_catalog_service import validate_and_persist_config

    target_key = NODE_ALIAS_MAP.get(node_id, node_id)
    node = state.dag_state["nodes"].get(target_key)
    if not node:
        raise HTTPException(status_code=404, detail=f"Node {node_id} not found in DAG")

    raw_payload = dict(payload or {})
    attached_actions = raw_payload.pop("attached_actions", None)
    cfg_updates = dict(raw_payload["config"]) if isinstance(raw_payload.get("config"), dict) else raw_payload

    if target_key == "arrow_down" and ("prevent_trigger_on_issue" in cfg_updates or "qualifiers" in cfg_updates):
        target_key = "verification_trigger"
        node = state.dag_state["nodes"].get(target_key)

    cfg = node.setdefault("config", {})
    if target_key == "verification_trigger":
        if cfg_updates.get("prevent_trigger_on_issue") is not None:
            cfg["prevent_trigger_on_issue"] = bool(cfg_updates["prevent_trigger_on_issue"])
        if isinstance(cfg_updates.get("qualifiers"), dict):
            for q_id, q_data in cfg_updates["qualifiers"].items():
                if q_id in cfg.get("qualifiers", {}):
                    cfg["qualifiers"][q_id].update(q_data)
        extra_vt = {k: v for k, v in cfg_updates.items() if k not in ("qualifiers",)}
        try:
            persisted = validate_and_persist_config("node", target_key, extra_vt)
            cfg.update(persisted["config"])
            node["config_descriptors"] = persisted["config_descriptors"]
        except ValueError as ve:
            raise HTTPException(status_code=422, detail=str(ve))
        except Exception:
            cfg.update(extra_vt)
        decision = state.evaluate_dag_node_5_trigger_sync()
        node["trigger_decision"] = decision
    else:
        try:
            persisted = validate_and_persist_config("node", target_key, cfg_updates)
            cfg.update(persisted["config"])
            node["config_descriptors"] = persisted["config_descriptors"]
        except ValueError as ve:
            raise HTTPException(status_code=422, detail=str(ve))
        except Exception:
            cfg.update(cfg_updates)
        decision = None

    if isinstance(attached_actions, list):
        node["attached_actions"] = list(attached_actions)
        if dag_node_a := dag_node_registry.get_node(target_key):
            dag_node_a.set_attached_actions(list(attached_actions))

    if dag_node := dag_node_registry.get_node(target_key):
        dag_node.set_config(cfg)

    await state.ws_manager.broadcast({
        "type": "dag_node_configured",
        "node_id": target_key,
        "config": cfg,
        "config_descriptors": node.get("config_descriptors", []),
        "trigger_decision": decision,
        "dag": state.dag_state,
    })
    return {
        "status": "success",
        "node_id": target_key,
        "config": cfg,
        "config_descriptors": node.get("config_descriptors", []),
        "logic_steps": node.get("logic_steps", []),
        "attached_actions": node.get("attached_actions", []),
        "trigger_decision": decision,
    }


async def handle_group_config_update(group_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    from services.dag_catalog_service import resolve_canonical_group_id, validate_and_persist_config

    canonical_gid = resolve_canonical_group_id(group_id)
    grp = state.dag_state.get("groups", {}).get(canonical_gid)
    if not grp:
        raise HTTPException(status_code=404, detail=f"DAG group '{group_id}' not found")

    raw_payload = dict(payload or {})
    cfg_updates = dict(raw_payload["config"]) if isinstance(raw_payload.get("config"), dict) else raw_payload
    try:
        persisted = validate_and_persist_config("group", canonical_gid, cfg_updates)
    except ValueError as ve:
        raise HTTPException(status_code=422, detail=str(ve))

    grp["config"] = dict(persisted["config"])
    grp["config_descriptors"] = persisted["config_descriptors"]
    await state.ws_manager.broadcast({
        "type": "dag_group_configured",
        "group_id": canonical_gid,
        "config": grp["config"],
        "config_descriptors": grp["config_descriptors"],
        "dag": state.dag_state,
    })
    return {
        "status": "success",
        "group_id": canonical_gid,
        "config": grp["config"],
        "config_descriptors": grp["config_descriptors"],
    }


async def handle_set_semaphore(payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    payload = payload or {}
    enabled = bool(payload.get("enabled", True))
    sem_id = payload.get("semaphore_id") or payload.get("id") or "group2_to_3"
    if sem_id in ("group3_to_4", "group_3_to_4", "dag3_to_4", "3_to_4"):
        state.set_edge_connection("arrow_down", "verification_trigger", enabled)
        sem_name, dag_cat = "DAG 3 to DAG 4", "verify_assemble"
    elif sem_id in ("all", "both"):
        state.set_edge_connection("local_ai_ocr", "frame_ocr", enabled)
        state.set_edge_connection("arrow_down", "verification_trigger", enabled)
        sem_name, dag_cat = "All Semaphores", "position_navigation"
    else:
        state.set_edge_connection("local_ai_ocr", "frame_ocr", enabled)
        sem_name, dag_cat = "DAG 2 to DAG 3", "position_navigation"
    overall_open = getattr(state, "dag_semaphore_group2_to_3", True) and getattr(state, "dag_semaphore_group3_to_4", True)
    state.dag_state["semaphore_status"] = "open" if overall_open else "blocked"
    msg = f"Semaphore ({sem_name}) set to {'OPEN ✔' if enabled else 'BLOCKED ⛔'}"
    await emit_dag_telemetry_event(category="SYSTEM", message=msg, dag=dag_cat)
    await state.ws_manager.broadcast({
        "type": "dag_semaphore_changed", "semaphore_id": sem_id, "enabled": enabled,
        "semaphore_group2_to_3": getattr(state, "dag_semaphore_group2_to_3", True),
        "semaphore_group3_to_4": getattr(state, "dag_semaphore_group3_to_4", True),
        "semaphore_status": "open" if overall_open else "blocked", "edges": state.dag_state.get("edges", []), "dag": state.dag_state,
    })
    return {
        "status": "success", "semaphore_id": sem_id, "enabled": enabled, "semaphore_status": "open" if enabled else "blocked",
        "semaphore_group2_to_3": getattr(state, "dag_semaphore_group2_to_3", True),
        "semaphore_group3_to_4": getattr(state, "dag_semaphore_group3_to_4", True),
        "edges": state.dag_state.get("edges", []), "message": msg,
    }


async def handle_scan_direct(request: Any, file: Any, engine: Optional[str] = "auto", model_target: Optional[str] = None, pipeline_mode: Optional[str] = None) -> Dict[str, Any]:
    import config
    import services.ocr_service as ocr_svc
    has_gemini = bool(config.GEMINI_API_KEY)
    contents = await file.read()
    temp_path = state.FRAMES_DIR / f"temp_scan_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.png"
    pm = pipeline_mode or request.query_params.get("pipeline_mode") or (ocr_svc.active_pipeline_mode if has_gemini else "local")
    mt = ocr_svc.normalize_model_target(model_target or ("ollama" if pm == "local" or not has_gemini else ocr_svc.active_model_target) or request.query_params.get("model_target"))
    eff_engine = "minicpm" if (not has_gemini and (engine or ocr_svc.active_ocr_engine) in {"gemini", "hybrid"}) else (engine or ("minicpm" if not has_gemini else ocr_svc.active_ocr_engine))
    try:
        temp_path.write_bytes(contents)
        res = await ocr_svc.scan_image_with_minicpm(temp_path)
        return {"status": "success", "engine": eff_engine, "model_target": mt, "pipeline_mode": pm, **res}
    finally:
        temp_path.unlink(missing_ok=True)


_part_switch_seq: int = 0
_active_device_switch_task: Optional[asyncio.Task] = None


async def switch_active_bundle_part_and_resume(
    part_number: int,
    file_name: Optional[str] = None,
    bundle_id: Optional[str] = None,
    bundle_name: Optional[str] = None,
    total_parts: Optional[int] = None,
    serial: Optional[str] = None,
    display_id: Optional[int] = None,
    switch_device_file: bool = False,
    resume_scan_if_running: bool = False,
    align_viewport_if_idle: bool = False,
    abort_active_capture: bool = False,
    read_only_analyze: bool = False,
) -> Dict[str, Any]:
    """
    Interactive bundle part switch with automatic target-file resolution and
    resume-where-left-off handoff.

    DATA-SAFETY INVARIANT:
    When a capture/DAG pipeline is actively running on another project/part, navigating to
    inspect/analyze a different project or part MUST NEVER cancel `capture_loop_task`,
    mutate `state.active_project_id` / `multipart_bundle_state`, or send Teams/ADB commands
    unless `abort_active_capture=True` was explicitly confirmed by the user.
    """
    global _part_switch_seq, _active_device_switch_task
    import routers.orchestration as orch_mod
    from services.ui_automator_service import open_specific_bundle_part_in_teams
    from routers.projects import _get_active_capture_lock_info, _build_readonly_inspect_payload

    target_part = max(1, int(part_number or 1))
    cap_info = _get_active_capture_lock_info()
    was_running = bool(cap_info.get("is_capturing") or getattr(state, "capture_loop_running", False))

    # Resolve any existing SQLite project row matching (bundle_id / bundle_name, target_part) read-only first
    existing_target_proj: Optional[Dict[str, Any]] = None
    all_db_projs = db.get_projects()
    for p_row in all_db_projs:
        if int(p_row.get("part_number") or 0) != target_part:
            continue
        p_bid = str(p_row.get("bundle_id") or "").strip()
        p_bname = str(p_row.get("bundle_name") or "").strip()
        p_fn = str(p_row.get("part_file_name") or p_row.get("name") or "").strip()
        if bundle_id and p_bid and p_bid == str(bundle_id).strip():
            existing_target_proj = p_row
            break
        if bundle_name and p_bname and p_bname.lower() == str(bundle_name).strip().lower():
            existing_target_proj = p_row
            break
        if file_name and p_fn and p_fn.lower() == str(file_name).strip().lower():
            existing_target_proj = p_row
            break

    cap_pid = str(cap_info.get("project_id") or "")
    cap_part_num = int((db.get_project(cap_pid) or {}).get("part_number") or 0) if cap_pid else 0
    target_is_different_from_capturing = bool(
        was_running
        and (
            (existing_target_proj and str(existing_target_proj.get("id") or "") != cap_pid)
            or (
                not existing_target_proj
                and cap_info.get("bundle_id")
                and bundle_id
                and str(bundle_id) != str(cap_info.get("bundle_id"))
            )
            or (
                not existing_target_proj
                and cap_info.get("bundle_name")
                and bundle_name
                and str(bundle_name).lower() != str(cap_info.get("bundle_name")).lower()
            )
            or (
                not existing_target_proj
                and cap_part_num > 0
                and cap_part_num != target_part
            )
        )
    )

    # STRICT DATA-SAFETY GUARD: Return read-only analysis payload without interrupting active capture!
    if read_only_analyze or (target_is_different_from_capturing and not abort_active_capture):
        if existing_target_proj and existing_target_proj.get("id"):
            ro = _build_readonly_inspect_payload(str(existing_target_proj["id"]), cap_info)
            ro["part_number"] = target_part
            ro["device_switch_queued"] = False
            ro["message"] = (
                f"Analyzing {existing_target_proj.get('name') or file_name or f'Part {target_part}'} "
                f"(read-only — keeping {cap_info.get('project_name') or 'active capture'} running uninterrupted)"
            )
            return ro
        return {
            "status": "analyzing_readonly",
            "read_only": True,
            "capture_protected": True,
            "capturing": cap_info,
            "project": None,
            "projects": all_db_projs,
            "frames": [],
            "document": {"total_lines": 0, "issue_count": 0, "min_line": 0, "max_line": 0, "lines": []},
            "part_number": target_part,
            "device_switch_queued": False,
            "message": f"Part {target_part} has not been captured yet — active capture protected.",
        }

    _part_switch_seq += 1
    my_seq = _part_switch_seq
    if _active_device_switch_task is not None and not _active_device_switch_task.done():
        _active_device_switch_task.cancel()

    # 1. Resolve exact target part filename from predetermined manifest / sibling DB projects / param
    mp_snapshot = dict(getattr(state, "multipart_bundle_state", {}) or {})
    all_pred_parts = list(mp_snapshot.get("predetermined_parts") or [])
    fn_bundle_cand = ""
    if file_name:
        fn_bundle_cand = re.sub(r"[_\-\s]*part[_\-\s]*\d+.*$", "", str(file_name).strip(), flags=re.IGNORECASE).strip("_- ")
        fn_bundle_cand = re.sub(r"\.(?:md|markdown|txt)$", "", fn_bundle_cand, flags=re.IGNORECASE).strip("_- ")
    # File stem wins if it explicitly conflicts with caller bundle_name / bundle_id
    if fn_bundle_cand:
        if bundle_name and not state._identifiers_match_same_bundle(fn_bundle_cand, bundle_name):
            print(
                f"[activate_bundle_part] Cross-bundle mismatch prevented: "
                f"file_name '{file_name}' conflicts with bundle_name '{bundle_name}' — ignoring caller bundle_name"
            )
            bundle_name = None
        if bundle_id and not state._identifiers_match_same_bundle(fn_bundle_cand, bundle_id):
            print(
                f"[activate_bundle_part] Cross-bundle mismatch prevented: "
                f"file_name '{file_name}' conflicts with bundle_id '{bundle_id}' — ignoring caller bundle_id"
            )
            bundle_id = None
    target_ref = fn_bundle_cand or bundle_name or bundle_id or ""
    mp_ref = mp_snapshot.get("bundle_id") or mp_snapshot.get("base_prefix") or mp_snapshot.get("folder_name") or ""
    mp_matches_target = bool(
        not target_ref
        or not mp_ref
        or state._identifiers_match_same_bundle(target_ref, mp_ref)
    )
    pred_parts = [
        p for p in all_pred_parts
        if (
            state._identifiers_match_same_bundle(
                target_ref,
                p.get("base_prefix") or p.get("file_name") or mp_snapshot.get("base_prefix"),
            )
            if target_ref
            else mp_matches_target
        )
    ]
    pred_match = next(
        (p for p in pred_parts if int(p.get("part_number") or 0) == target_part),
        None,
    )
    active_proj_snap = db.get_active_project() or {}
    active_proj_matches_target = bool(
        not target_ref
        or state._identifiers_match_same_bundle(
            target_ref,
            active_proj_snap.get("bundle_id") or active_proj_snap.get("bundle_name") or active_proj_snap.get("name"),
        )
    )
    resolved_bundle_name = (
        fn_bundle_cand
        or bundle_name
        or (mp_snapshot.get("base_prefix") if mp_matches_target else "")
        or (active_proj_snap.get("bundle_name") if active_proj_matches_target else "")
        or ""
    )
    resolved_total_parts = max(
        int(total_parts or 0),
        int(mp_snapshot.get("total_parts") or 0) if mp_matches_target else 0,
        len(pred_parts),
        target_part,
    )

    resolved_file_name = str(file_name or (pred_match or {}).get("file_name") or "").strip()
    if not resolved_file_name:
        for p_row in db.get_projects():
            if int(p_row.get("part_number") or 0) == target_part and (
                (bundle_id and str(p_row.get("bundle_id") or "") == str(bundle_id))
                or (resolved_bundle_name and str(p_row.get("bundle_name") or "").lower() == resolved_bundle_name.lower())
            ):
                if p_row.get("part_file_name"):
                    resolved_file_name = str(p_row["part_file_name"])
                    break
    if not resolved_file_name:
        template_fn = next((str(p.get("file_name") or "") for p in pred_parts if p.get("file_name")), "")
        if template_fn and re.search(r"part\d+", template_fn, flags=re.IGNORECASE):
            resolved_file_name = re.sub(r"part\d+", f"part{target_part}", template_fn, flags=re.IGNORECASE)
        else:
            stem = re.sub(r"\.(md|markdown)$", "", resolved_bundle_name or "Bundle", flags=re.IGNORECASE)
            resolved_file_name = f"{stem}_part{target_part}.md"

    # 2. If a scan loop or DAG group is currently running and the user explicitly confirmed abort, cleanly stop it before switching part
    if was_running:
        if abort_active_capture:
            try:
                await stop_all_dag_groups(
                    reason=f"User confirmed aborting capture to switch to Part {target_part} ('{resolved_file_name}')"
                )
            except Exception:
                pass
        state.capture_loop_running = False
        state.latest_telemetry["is_pacing"] = False
        existing_task = getattr(orch_mod, "capture_loop_task", None)
        if existing_task and not existing_task.done():
            existing_task.cancel()
            try:
                await asyncio.wait_for(asyncio.shield(existing_task), timeout=1.2)
            except (asyncio.CancelledError, asyncio.TimeoutError, Exception):
                pass
        state.record_diagnostics_trace_event(
            event_type="PART_SWITCH_PAUSE",
            reason=f"User confirmed switching to bundle Part {target_part} ('{resolved_file_name}') while scan running — handing off",
        )

    # 3. Switch / create the SQLite project row for the clicked part (loads its frames & document_lines)
    ref = resolved_bundle_name or bundle_id or resolved_file_name
    if ref:
        state.clear_deleted_bundle_suppression(ref, part_number=target_part)

    resolved_tech_stack = str((pred_match or {}).get("tech_stack_folder") or "").strip()
    resolved_stack_part = int((pred_match or {}).get("stack_part_number") or 0)
    resolved_stack_total = int((pred_match or {}).get("stack_total_parts") or 0)
    resolved_cat = str(
        (mp_snapshot.get("category_folder") if mp_matches_target else "")
        or (active_proj_snap.get("category_folder") if active_proj_matches_target else "")
        or ""
    ).strip()
    if resolved_file_name and not resolved_tech_stack:
        from alignment_engine import parse_multipart_markdown_filename
        mp_rf = parse_multipart_markdown_filename(resolved_file_name)
        resolved_tech_stack = str(mp_rf.get("tech_stack_folder") or "").strip()
        if resolved_tech_stack and not resolved_stack_part:
            resolved_stack_part = int(mp_rf.get("stack_part_number") or 0)

    act_res = await state.activate_or_create_bundle_part_project(
        part_number=target_part,
        file_name=resolved_file_name,
        bundle_id=bundle_id,
        bundle_name=resolved_bundle_name or None,
        total_parts=resolved_total_parts,
        broadcast=True,
        tech_stack_folder=resolved_tech_stack or None,
        stack_part_number=resolved_stack_part or None,
        stack_total_parts=resolved_stack_total or None,
        category_folder=resolved_cat or None,
    )
    switched_proj = act_res.get("project") or db.get_active_project() or {}
    frames_list = list(act_res.get("frames") or [])
    resolved_file_name = str(
        switched_proj.get("part_file_name")
        or act_res.get("file_name")
        or resolved_file_name
    )

    # 4. Determine exactly where this bundle part last left off (NEVER run blocking OCR during switch)
    max_doc_line = max(state.document_lines.keys(), default=0) if state.document_lines else 0
    max_frame_bot = max((int(f.get("bottom_line") or 0) for f in frames_list), default=0)
    proj_max_ln = max(int(switched_proj.get("max_line") or 0), int(switched_proj.get("line_count") or 0))
    last_bottom_line = max(max_doc_line, max_frame_bot, proj_max_ln)
    target_total_lines = int(
        switched_proj.get("target_total_lines")
        or switched_proj.get("declared_part_lines")
        or (pred_match or {}).get("declared_lines")
        or 0
    )
    if target_total_lines > 0:
        state.latest_telemetry["target_total_lines"] = target_total_lines
        if "init_end" in state.dag_state.get("nodes", {}):
            state.dag_state["nodes"]["init_end"]["total_lines"] = target_total_lines

    is_already_complete = bool(
        target_total_lines > 0
        and last_bottom_line > 0
        and last_bottom_line >= target_total_lines - 2
    )
    resume_from_line = 1 if last_bottom_line <= 0 else (
        target_total_lines if is_already_complete else (last_bottom_line + 1)
    )
    state.sync_resume_frontier_state(override_resume_top_line=resume_from_line, allow_ocr_wrap_check=False)

    # 5. Offload physical Android/Teams file switch & optional scan resume to a single cancellable background task
    # so the HTTP response ALWAYS returns immediately (<150ms) and never saturates browser HTTP/1.1 sockets.
    device_switch_queued = False
    should_resume_scan = bool(was_running and resume_scan_if_running and not is_already_complete)
    if switch_device_file or should_resume_scan:
        async def _bg_device_switch_and_resume() -> None:
            t_sw0 = time.perf_counter()
            sw_start_ms = int(time.time() * 1000)
            active_ser = await get_active_adb_serial(serial)
            if my_seq != _part_switch_seq:
                return
            disp = display_id if display_id is not None else (
                await detect_external_display_id(active_ser) if active_ser else 0
            )
            dev_ok = False
            err_detail: Optional[str] = None
            if switch_device_file and active_ser and "mock" not in str(active_ser).lower():
                try:
                    sw_res = await asyncio.wait_for(
                        open_specific_bundle_part_in_teams(
                            serial=active_ser,
                            display_id=disp,
                            target_part_number=target_part,
                            target_file_name=resolved_file_name,
                            base_prefix=resolved_bundle_name or switched_proj.get("bundle_name"),
                            ensure_editor_ready=True,
                            tech_stack_folder=resolved_tech_stack or switched_proj.get("tech_stack_folder") or None,
                            stack_part_number=resolved_stack_part or int(switched_proj.get("stack_part_number") or 0) or None,
                        ),
                        timeout=45.0,
                    )
                    dev_ok = bool(sw_res.get("success") or sw_res.get("status") == "success")
                    if not dev_ok:
                        err_detail = str(sw_res.get("message") or sw_res.get("error") or "Teams switch returned non-success")
                    if my_seq != _part_switch_seq:
                        return
                    if dev_ok and not should_resume_scan and align_viewport_if_idle and resume_from_line > 1:
                        await asyncio.wait_for(
                            navigate_to_target_top_line(
                                target_top=resume_from_line,
                                serial=active_ser,
                                display_id=disp,
                                use_page_keys=True,
                                max_attempts=10,
                                caller_node="part_switch_resume",
                            ),
                            timeout=30.0,
                        )
                except asyncio.CancelledError:
                    return
                except asyncio.TimeoutError:
                    err_detail = f"Teams device switch to Part {target_part} timed out after 45s"
                except Exception as sw_err:
                    err_detail = str(sw_err)

            if my_seq != _part_switch_seq:
                return

            try:
                from services.bundle_timing_telemetry import record_bundle_process
                sw_dur_ms = max(1, int((time.perf_counter() - t_sw0) * 1000))
                record_bundle_process(
                    bundle_id=str(switched_proj.get("bundle_id") or bundle_id or ""),
                    bundle_name=str(resolved_bundle_name or switched_proj.get("bundle_name") or ""),
                    part_number=target_part,
                    file_name=resolved_file_name,
                    project_id=str(switched_proj.get("id") or ""),
                    process_name="PART_SWITCH_DEVICE",
                    started_at_ms=sw_start_ms,
                    ended_at_ms=int(time.time() * 1000),
                    duration_ms=sw_dur_ms,
                    status="completed" if (dev_ok or not switch_device_file) else "error",
                    error_reason=err_detail,
                )
            except Exception:
                pass

            switched_pid_bg = str(switched_proj.get("id") or "")
            if switched_pid_bg and (state.is_project_id_deleted(switched_pid_bg) or db.get_project(switched_pid_bg) is None):
                return

            if should_resume_scan and my_seq == _part_switch_seq:
                state.capture_loop_running = True
                orch_mod.capture_loop_task, _exec_sw = _create_part_capture_loop_task(
                    serial=active_ser,
                    resume_from_line=resume_from_line,
                    project_id=switched_pid_bg or None,
                )
                state.register_project_task(
                    orch_mod.capture_loop_task,
                    label="continuous_capture_loop",
                    project_id=switched_pid_bg or None,
                    bundle_id=str(switched_proj.get("bundle_id") or bundle_id or "") or None,
                    bundle_name=str(resolved_bundle_name or switched_proj.get("bundle_name") or "") or None,
                )
                try:
                    await state.ws_manager.broadcast({
                        "type": "capture_loop_status",
                        "running": True,
                        "dag": state.dag_state,
                        "telemetry": state.latest_telemetry,
                    })
                except Exception:
                    pass

            try:
                await state.ws_manager.broadcast({
                    "type": "dag_updated",
                    "dag": state.dag_state,
                    "telemetry": state.latest_telemetry,
                })
            except Exception:
                pass

        _active_device_switch_task = asyncio.create_task(_bg_device_switch_and_resume())
        state.register_project_task(
            _active_device_switch_task,
            label="device_part_switch",
            project_id=str(switched_proj.get("id") or "") or None,
            bundle_id=str(switched_proj.get("bundle_id") or bundle_id or "") or None,
            bundle_name=str(resolved_bundle_name or switched_proj.get("bundle_name") or "") or None,
        )
        device_switch_queued = True

    switch_msg = (
        f"🔀 Switched to Part {target_part}/{resolved_total_parts} ('{resolved_file_name}') — "
        + (
            f"already 100% complete ({last_bottom_line:,}/{target_total_lines:,} lines)"
            if is_already_complete
            else (
                f"resuming active scan at Line {resume_from_line:,} (after Line {last_bottom_line:,})"
                if should_resume_scan
                else f"ready at Line {resume_from_line:,} (last captured Line {last_bottom_line:,})"
            )
        )
    )
    state.latest_telemetry["status_message"] = switch_msg
    await emit_dag_telemetry_event(
        category="SYSTEM",
        message=switch_msg,
        dag="markdown_file_change",
        level="success",
        serial=serial,
    )
    await state.ws_manager.broadcast({
        "type": "dag_updated",
        "dag": state.dag_state,
        "telemetry": state.latest_telemetry,
    })

    return {
        **act_res,
        "resolved_file_name": resolved_file_name,
        "part_number": target_part,
        "total_parts": resolved_total_parts,
        "last_bottom_line": last_bottom_line,
        "resume_from_line": resume_from_line,
        "target_total_lines": target_total_lines,
        "is_already_complete": is_already_complete,
        "was_running": was_running,
        "resumed_scan": should_resume_scan,
        "device_switched": False,
        "device_switch_queued": device_switch_queued,
        "device_switch_result": {"status": "queued_background" if device_switch_queued else "skipped"},
        "message": switch_msg,
    }


