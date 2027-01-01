"""
Standalone DAG Node T: Advanced Troubleshooting & Auth Recovery (troubleshoot_recovery)

Triggered automatically whenever line-number gutter tracking or dark-mode wrapped content tracking
is lost (e.g., blank white desktop screen while Phone Display #0 requests Teams Corporate Portal
PIN 2992, unexpected navigation away from the Markdown editor, or repeated OCR rejection).

Executes a structured 5-step diagnostic & remediation pipeline with strict PIN lockout protection:
  1. check_tracking_signal           — Verify line-number gutter & wrapped content tracking health
  2. inspect_phone_and_desktop_auth  — Wake/inspect Phone Display #0 (Corporate Portal/Biometric) & Desktop
  3. teams_pin_single_attempt_guarded — Guarded single-attempt PIN 2992 + post-submit verification & lockout breaker
  4. restore_editor_surface          — Dismiss modals/ANR/IME, focus Markdown editor, enforce Fullscreen/Edit/Dark
  5. reacquire_line_or_content_tracking — Confirm tracking restored & realign viewport to frontier line
"""

import asyncio
import time
from datetime import datetime
from typing import Any, Dict, List, Optional

import cv2
import numpy as np

from dag_nodes.base import BaseDagNode, DagBlackboard, NodeExecutionResult
from services import state
from services.adb_service import (
    _detect_floating_teams_window_cv,
    auto_handle_pin_authentication,
    capture_display_screenshot,
    capture_external_screenshot,
    detect_auth_screen_type,
    detect_external_display_id,
    detect_phone_lockscreen_state,
    detect_teams_auth_or_fingerprint_screen_cv,
    dismiss_anr_dialogs,
    dismiss_keyboard,
    enforce_markdown_only_on_desktop,
    fetch_current_display_dpi_factor,
    get_active_adb_serial,
    get_teams_pin_lockout_guard,
    is_editor_full_screen,
    is_ime_visible,
    maximize_floating_markdown_window,
    navigate_to_target_top_line,
    reset_teams_pin_lockout_guard,
    resolve_and_dismiss_mini_modals,
    run_adb_shell,
    unlock_phone_screen_1213,
)
from services.dag_event_queue import queue_dag_event
from services.ui_automator_service import enable_edit_mode, select_dark_mode
from services.visual_state_service import assert_markdown_open, run_editor_recovery_node


def evaluate_tracking_health_sync(image_bytes: Optional[bytes], dpi_factor: float = 1.0) -> Dict[str, Any]:
    """
    Deterministically determines whether line-number tracking (visible gutter numbers) or
    wrapped content tracking (dark-mode continuation rows) is currently in effect on the desktop frame,
    and explicitly detects unmaximized / off-screen-shifted Markdown windows whose line gutter is clipped.
    """
    if not image_bytes or len(image_bytes) < 1500:
        return {
            "tracking_in_effect": False,
            "line_tracking_active": False,
            "content_tracking_active": False,
            "gutter_count": 0,
            "top_line": 0,
            "bottom_line": 0,
            "content_row_count": 0,
            "mean_luminance": 0.0,
            "body_std": 0.0,
            "blank_white_desktop": False,
            "auth_suspected": False,
            "window_unmaximized": False,
            "gutter_clipped": False,
            "maximize_button": None,
            "floating_window_info": None,
            "auth_eval": {"detected": False, "auth_type": "none"},
            "reason": "No valid desktop screenshot available",
        }

    img = cv2.imdecode(np.frombuffer(image_bytes, np.uint8), cv2.IMREAD_COLOR)
    if img is None or img.size == 0:
        return {
            "tracking_in_effect": False,
            "line_tracking_active": False,
            "content_tracking_active": False,
            "gutter_count": 0,
            "top_line": 0,
            "bottom_line": 0,
            "content_row_count": 0,
            "mean_luminance": 0.0,
            "body_std": 0.0,
            "blank_white_desktop": False,
            "auth_suspected": False,
            "window_unmaximized": False,
            "gutter_clipped": False,
            "maximize_button": None,
            "floating_window_info": None,
            "auth_eval": {"detected": False, "auth_type": "none"},
            "reason": "Failed to decode desktop PNG image",
        }

    h, w = img.shape[:2]
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    body = gray[int(h * 0.14):int(h * 0.84), int(w * 0.06):int(w * 0.94)]
    mean_lum = float(np.mean(body)) if body.size > 0 else float(np.mean(gray))
    body_std = float(np.std(body)) if body.size > 0 else float(np.std(gray))

    from ocr_engine import (
        find_gutter_numbers_cluster,
        detect_line_wrap_state,
        detect_editor_outer_focus_ring_cv,
    )

    focus_ring = detect_editor_outer_focus_ring_cv(img)
    has_outer_focus_ring = bool(focus_ring.get("detected", False))
    gutter = find_gutter_numbers_cluster(img, dpi_factor=dpi_factor)
    gutter_count = len(gutter)
    top_line = int(gutter[0][1]) if gutter else 0
    bottom_line = int(gutter[-1][1]) if gutter else 0
    line_tracking_active = gutter_count >= 1 and top_line > 0

    content_row_count = 0
    content_tracking_active = False
    auth_eval: Dict[str, Any] = {"detected": False, "auth_type": "none"}
    blank_white_desktop = False
    floating_info: Optional[Dict[str, Any]] = None
    window_unmaximized = False
    gutter_clipped = False
    maximize_button = None

    if not line_tracking_active:
        floating_info = _detect_floating_teams_window_cv(img, disp_w=w, disp_h=h, fast_cv_only=True)
        if floating_info:
            window_unmaximized = True
            gutter_clipped = bool(floating_info.get("gutter_clipped", False))
            maximize_button = floating_info.get("maximize_button")

        if mean_lum < 170.0 and not window_unmaximized:
            wrap_info = detect_line_wrap_state(img, dpi_factor=dpi_factor, gutter=[])
            content_row_count = int(wrap_info.get("content_row_count", 0) or 0)
            content_tracking_active = content_row_count >= 3
        else:
            auth_eval = detect_teams_auth_or_fingerprint_screen_cv(img)
            # Never misclassify an unmaximized/shifted Markdown editor containing text as a blank-white auth screen
            if window_unmaximized and body_std > 16.0 and not auth_eval.get("detected"):
                blank_white_desktop = False
            else:
                blank_white_desktop = bool(
                    auth_eval.get("auth_subtype") == "fingerprint_blank_teams"
                    or (mean_lum >= 200.0 and body_std <= 20.0)
                )

    tracking_in_effect = bool(line_tracking_active or content_tracking_active)
    auth_suspected = bool(auth_eval.get("detected") or blank_white_desktop)

    if line_tracking_active:
        reason = f"Line number tracking active (Ln {top_line}–{bottom_line}, {gutter_count} gutter lines)"
    elif content_tracking_active:
        reason = f"Wrapped content tracking active ({content_row_count} dark-mode code rows, 0 gutter lines)"
    elif window_unmaximized:
        reason = (
            f"Line gutter not showing — Markdown window is unmaximized/shifted "
            f"({floating_info.get('reason') if floating_info else 'freeform mode'})"
        )
    elif auth_eval.get("detected"):
        reason = str(auth_eval.get("details") or f"Auth screen detected on desktop ({auth_eval.get('auth_subtype')})")
    elif blank_white_desktop:
        reason = f"Blank white desktop screen detected (0 gutter numbers, luminance={mean_lum:.1f}) — checking Phone Display #0 for Teams Corporate Portal PIN"
    else:
        reason = f"Tracking not in effect (0 gutter numbers, {content_row_count} content rows, luminance={mean_lum:.1f})"

    return {
        "tracking_in_effect": tracking_in_effect,
        "line_tracking_active": line_tracking_active,
        "content_tracking_active": content_tracking_active,
        "has_outer_focus_ring": has_outer_focus_ring,
        "gutter_count": gutter_count,
        "top_line": top_line,
        "bottom_line": bottom_line,
        "content_row_count": content_row_count,
        "mean_luminance": round(mean_lum, 1),
        "body_std": round(body_std, 1),
        "blank_white_desktop": blank_white_desktop,
        "auth_suspected": auth_suspected,
        "window_unmaximized": window_unmaximized,
        "gutter_clipped": gutter_clipped,
        "maximize_button": maximize_button,
        "floating_window_info": floating_info,
        "auth_eval": auth_eval,
        "reason": reason,
    }


async def evaluate_tracking_health(image_bytes: Optional[bytes], dpi_factor: float = 1.0) -> Dict[str, Any]:
    return await asyncio.to_thread(evaluate_tracking_health_sync, image_bytes, dpi_factor)


DEFAULT_TROUBLESHOOT_STEPS_TEMPLATE: List[Dict[str, Any]] = [
    {
        "id": "check_tracking_signal",
        "step": 1,
        "label": "Line & Content Tracking Check",
        "description": "Checks desktop display for gutter line numbers, dark-mode wrapped content rows, or blank-white auth screens.",
        "status": "pending",
        "detail": "",
        "duration_ms": 0,
    },
    {
        "id": "inspect_phone_and_desktop_auth",
        "step": 2,
        "label": "Phone & Desktop Corporate Portal Audit",
        "description": "Verifies Phone Display #0 OS Lockscreen (1213 only), wakes Display #0, and inspects both displays for Corporate Portal / Teams PIN or Biometric prompts.",
        "status": "pending",
        "detail": "",
        "duration_ms": 0,
    },
    {
        "id": "teams_pin_single_attempt_guarded",
        "step": 3,
        "label": "Guarded Teams PIN (2992) & Lockout Breaker",
        "description": "Submits Teams PIN 2992 at most ONCE per incident, verifies clearance on both displays, and halts immediately on failure or secondary MFA to avoid lockout.",
        "status": "pending",
        "detail": "",
        "duration_ms": 0,
    },
    {
        "id": "restore_editor_surface",
        "step": 4,
        "label": "Restore Editor Window, Maximize (□) & Visual Modes",
        "description": "Dismisses ANR/mini-modals/IME, maximizes/repositions unmaximized or left-clipped Markdown windows via □ control to restore line gutter, and enforces Single-Pane Edit Mode & Dark Mode.",
        "status": "pending",
        "detail": "",
        "duration_ms": 0,
    },
    {
        "id": "reacquire_line_or_content_tracking",
        "step": 5,
        "label": "Re-Verify Tracking & Align Frontier",
        "description": "Confirms line-number or wrapped content tracking is back in effect and realigns the viewport to the next expected frontier line.",
        "status": "pending",
        "detail": "",
        "duration_ms": 0,
    },
]


class TroubleshootingRecoveryNode(BaseDagNode):
    step = "T"
    id = "troubleshoot_recovery"
    node_id = "troubleshoot_recovery"
    title = "T. Advanced Troubleshooting & Auth Recovery"
    short_name = "Troubleshoot"
    category = "troubleshooting"
    accent_color = "#f59e0b"
    default_position = {"x": 1080.0, "y": 280.0}
    default_config = {
        "auto_trigger_on_tracking_loss": True,
        "check_phone_corporate_portal": True,
        "auto_submit_teams_pin": True,
        "max_pin_attempts_per_incident": 1,
        "halt_on_pin_failure_lockout_guard": True,
        "maximize_and_reposition_window": True,
        "restore_editor_surface": True,
        "align_to_frontier_line": True,
        "auto_reopen_target_part_file": True,
        "auto_reconnect_adb_display": True,
    }
    config = default_config.copy()

    async def execute_core(self, blackboard: DagBlackboard) -> NodeExecutionResult:
        t0_all = time.perf_counter()
        serial = blackboard.active_serial or await get_active_adb_serial()
        disp_id = blackboard.display_id or await detect_external_display_id(serial)
        cfg = {**self.default_config, **(self.get_config() or {}), **(blackboard.config or {})}
        payload = blackboard.payload or {}
        trigger_source = str(payload.get("trigger_source") or payload.get("failed_node") or "manual")
        trigger_reason = str(payload.get("trigger_reason") or payload.get("error_reason") or "Manual troubleshooting check")
        remediation_playbook = str(payload.get("remediation_playbook") or "").strip().lower()
        target_pid_r2 = str(payload.get("project_id") or state.get_current_project_id() or "").strip()

        steps: List[Dict[str, Any]] = [dict(s) for s in DEFAULT_TROUBLESHOOT_STEPS_TEMPLATE]

        async def _publish_progress(
            active_step_id: Optional[str] = None,
            insight: str = "",
            status_val: str = "active",
            extra: Optional[Dict[str, Any]] = None,
        ) -> None:
            node_dict = state.dag_state.setdefault("nodes", {}).setdefault("troubleshoot_recovery", {})
            node_dict.update({
                "status": status_val,
                "is_active": status_val == "active",
                "trigger_source": trigger_source,
                "trigger_reason": trigger_reason,
                "active_step_id": active_step_id,
                "steps": [dict(s) for s in steps],
                "teams_pin_guard": get_teams_pin_lockout_guard(),
                "evaluator": "Advanced Troubleshooting & Auth Recovery Evaluator",
                "telemetry_insight": insight or node_dict.get("telemetry_insight"),
            })
            if extra:
                node_dict.update(extra)
            state.dag_state.setdefault("groups", {}).setdefault("troubleshooting", {
                "id": "troubleshooting",
                "title": "Troubleshooting & Auth Recovery",
                "description": "Triggered when line-number or content tracking is lost; inspects Phone & Desktop auth with strict PIN lockout protection.",
                "nodes": ["troubleshoot_recovery"],
                "status": status_val,
            })["status"] = status_val
            try:
                await state.ws_manager.broadcast({
                    "type": "dag_updated",
                    "dag": state.dag_state,
                    "node_id": self.node_id,
                })
            except Exception:
                pass

        def _set_step(step_id: str, status_str: str, detail: str, duration_ms: int = 0) -> None:
            for s in steps:
                if s["id"] == step_id:
                    s["status"] = status_str
                    s["detail"] = detail
                    s["duration_ms"] = duration_ms
                    break

        is_mock = not serial or "mock" in str(serial).lower()
        if is_mock:
            for s in steps:
                s["status"] = "passed"
                s["detail"] = f"Mock verified ({trigger_source})"
                s["duration_ms"] = 5
            msg = "Troubleshooting verified (mock device — line tracking & PIN guard healthy)"
            await _publish_progress(
                active_step_id=None,
                insight=msg,
                status_val="completed",
                extra={"recovered": True, "lockout_protected": False, "pin_sufficient": True, "error": None},
            )
            return NodeExecutionResult(
                status="success",
                node_id=self.node_id,
                message=msg,
                data={
                    "recovered": True,
                    "tracking_in_effect": True,
                    "lockout_protected": False,
                    "pin_sufficient": True,
                    "requires_manual_intervention": False,
                    "steps": steps,
                    "teams_pin_guard": get_teams_pin_lockout_guard(),
                },
            )

        if payload.get("reset_lockout_guard"):
            reset_teams_pin_lockout_guard("Reset requested via Troubleshooting node")

        # Playbook pre-check: if ADB/external display dropped, attempt bounded reconnect & display re-probe first
        if remediation_playbook == "adb_display_lost" and cfg.get("auto_reconnect_adb_display", True):
            try:
                import config as _cfg_r2
                from services.adb_service import run_adb_command
                env_devs_r2 = _cfg_r2.get_device_env_config()
                pri_addr = str(((env_devs_r2.get("primary") or {}).get("address")) or "").strip()
                if pri_addr and ":" in pri_addr:
                    await run_adb_command(["connect", pri_addr], timeout=5.0)
                serial = await get_active_adb_serial(serial)
                if serial and "mock" not in str(serial).lower():
                    disp_id = await detect_external_display_id(serial)
            except Exception:
                pass

        dpi_factor, _ = await fetch_current_display_dpi_factor(serial, disp_id)
        expected_top = int(payload.get("expected_top") or state.get_next_expected_top_line() or 1)
        actions_taken: List[str] = []

        # ------------------------------------------------------------------
        # STEP 1: Line & Content Tracking Signal Check
        # ------------------------------------------------------------------
        t1 = time.perf_counter()
        _set_step("check_tracking_signal", "running", "Capturing desktop frame to inspect line/content tracking...")
        await _publish_progress("check_tracking_signal", "Step 1/5: Inspecting desktop line & content tracking...")

        desk_snap = blackboard.current_image_bytes
        if not desk_snap or len(desk_snap) < 2000:
            desk_snap = await capture_external_screenshot(serial, max_cache_age_s=0.0, bypass_lock=True)
        tracking_before = await evaluate_tracking_health(desk_snap, dpi_factor=dpi_factor)
        dur1 = int((time.perf_counter() - t1) * 1000)

        if tracking_before["tracking_in_effect"]:
            _set_step("check_tracking_signal", "passed", tracking_before["reason"], dur1)
        else:
            _set_step("check_tracking_signal", "healed" if tracking_before["auth_suspected"] else "failed", tracking_before["reason"], dur1)
        actions_taken.append(f"[Step 1] {tracking_before['reason']}")

        # ------------------------------------------------------------------
        # STEP 2: Phone Display #0 & Desktop Corporate Portal Auth Audit
        # ------------------------------------------------------------------
        t2 = time.perf_counter()
        _set_step("inspect_phone_and_desktop_auth", "running", "Inspecting Phone Display #0 & Desktop for Corporate Portal / Teams auth...")
        await _publish_progress("inspect_phone_and_desktop_auth", "Step 2/5: Checking Phone Display #0 & Desktop auth...")

        phone_keyguard_unlocked = False
        auth_eval: Dict[str, Any] = {"auth_type": "none", "details": "No auth prompt detected"}

        if cfg.get("check_phone_corporate_portal", True):
            lock_state = await detect_phone_lockscreen_state(serial)
            if lock_state.get("keyguard_showing") or lock_state.get("input_restricted"):
                import config as app_cfg
                phone_pin_val = getattr(app_cfg, "PHONE_UNLOCK_PIN", "1213") or "1213"
                u_res = await unlock_phone_screen_1213(
                    serial=serial,
                    phone_pin=phone_pin_val,
                    handle_teams_auth_after=False,
                )
                phone_keyguard_unlocked = bool(u_res.get("keyguard_unlocked", False))
                actions_taken.extend(u_res.get("actions", []))
                if not phone_keyguard_unlocked:
                    dur2 = int((time.perf_counter() - t2) * 1000)
                    err_kg = "Phone Display #0 Android OS Lockscreen could not be unlocked with Phone PIN (1213); refused to proceed to Teams PIN."
                    _set_step("inspect_phone_and_desktop_auth", "blocked", err_kg, dur2)
                    _set_step("teams_pin_single_attempt_guarded", "skipped", "Skipped while Phone OS Keyguard is locked")
                    _set_step("restore_editor_surface", "skipped", "Skipped pending Phone OS unlock")
                    _set_step("reacquire_line_or_content_tracking", "skipped", "Skipped pending Phone OS unlock")
                    await _publish_progress(
                        None, err_kg, "error",
                        extra={"recovered": False, "lockout_protected": True, "requires_manual_intervention": True, "error": err_kg},
                    )
                    return NodeExecutionResult(
                        status="prevented",
                        node_id=self.node_id,
                        message=err_kg,
                        error=err_kg,
                        data={
                            "recovered": False,
                            "lockout_protected": True,
                            "pin_sufficient": False,
                            "requires_manual_intervention": True,
                            "steps": steps,
                            "tracking_before": tracking_before,
                            "teams_pin_guard": get_teams_pin_lockout_guard(),
                        },
                    )
                await asyncio.sleep(0.4)

            # Wake Phone Display #0 when desktop is blank white so Corporate Portal PIN prompt is visible for inspection
            if tracking_before.get("blank_white_desktop") or tracking_before.get("auth_suspected"):
                try:
                    await run_adb_shell("input -d 0 keyevent 224", serial, timeout=1.5)
                    await asyncio.sleep(0.3)
                except Exception:
                    pass

            auth_eval = await detect_auth_screen_type(serial=serial, ext_display_id=disp_id)
            if auth_eval.get("auth_type") == "none" and tracking_before.get("auth_eval", {}).get("detected"):
                auth_eval = dict(tracking_before["auth_eval"])

        dur2 = int((time.perf_counter() - t2) * 1000)
        auth_type = str(auth_eval.get("auth_type") or "none")
        auth_disp = str(auth_eval.get("display_target") or "desktop")
        if auth_type == "none":
            _set_step("inspect_phone_and_desktop_auth", "passed", "Phone & Desktop clear — no Corporate Portal / Teams auth prompt detected", dur2)
        elif auth_type in ("pin_error", "username_password"):
            _set_step("inspect_phone_and_desktop_auth", "blocked", str(auth_eval.get("details") or f"{auth_type} on {auth_disp}"), dur2)
        else:
            _set_step(
                "inspect_phone_and_desktop_auth",
                "healed",
                f"Detected {auth_eval.get('auth_subtype') or auth_type} on {auth_disp}: {auth_eval.get('details', '')}",
                dur2,
            )
        actions_taken.append(f"[Step 2] auth_type={auth_type} ({auth_disp}): {auth_eval.get('details', '')}")

        # ------------------------------------------------------------------
        # STEP 3: Guarded Single-Attempt Teams PIN (2992) & Lockout Circuit Breaker
        # ------------------------------------------------------------------
        t3 = time.perf_counter()
        pin_res: Dict[str, Any] = {
            "status": "clean",
            "pin_submitted": False,
            "verified_cleared": True,
            "pin_sufficient": True,
            "lockout_protected": False,
            "guard_state": get_teams_pin_lockout_guard(),
        }

        if auth_type != "none":
            _set_step("teams_pin_single_attempt_guarded", "running", "Evaluating lockout guard & handling verified Teams PIN prompt...")
            await _publish_progress("teams_pin_single_attempt_guarded", "Step 3/5: Guarded Teams PIN (2992) verification...")

            if not cfg.get("auto_submit_teams_pin", True) and auth_type == "pin":
                dur3 = int((time.perf_counter() - t3) * 1000)
                msg_manual = "Teams PIN prompt detected, but automatic PIN submission is disabled in Troubleshooting config."
                _set_step("teams_pin_single_attempt_guarded", "blocked", msg_manual, dur3)
                _set_step("restore_editor_surface", "skipped", "Awaiting manual Teams PIN entry")
                _set_step("reacquire_line_or_content_tracking", "skipped", "Awaiting manual Teams PIN entry")
                await _publish_progress(
                    None, msg_manual, "error",
                    extra={"recovered": False, "lockout_protected": True, "pin_sufficient": False, "requires_manual_intervention": True, "error": msg_manual},
                )
                return NodeExecutionResult(
                    status="prevented",
                    node_id=self.node_id,
                    message=msg_manual,
                    error=msg_manual,
                    data={
                        "recovered": False,
                        "lockout_protected": True,
                        "pin_sufficient": False,
                        "requires_manual_intervention": True,
                        "steps": steps,
                        "auth_eval": auth_eval,
                        "teams_pin_guard": get_teams_pin_lockout_guard(),
                    },
                )

            pin_res = await auto_handle_pin_authentication(
                serial=serial,
                ext_display_id=disp_id,
                verify_after_submit=True,
                reset_lockout_guard=bool(payload.get("reset_lockout_guard", False)),
            )
            actions_taken.extend(pin_res.get("actions", []))
            dur3 = int((time.perf_counter() - t3) * 1000)

            if pin_res.get("lockout_protected") or pin_res.get("status") in (
                "blocked_lockout_guard",
                "pin_attempt_failed_lockout_protected",
                "pin_insufficient_additional_auth_required",
                "blocked_username_password",
                "prompt_unconfirmed_manual_check",
            ):
                halt_msg = str(
                    pin_res.get("message")
                    or "Teams PIN 2992 did not clear auth prompt — lockout protection engaged to prevent corporate account lockout."
                )
                _set_step("teams_pin_single_attempt_guarded", "blocked", halt_msg, dur3)
                _set_step("restore_editor_surface", "skipped", "Halted by Teams PIN lockout protection")
                _set_step("reacquire_line_or_content_tracking", "skipped", "Halted by Teams PIN lockout protection")

                state.orchestration_state["manual_attention_required"] = True
                state.orchestration_state["halt_reason"] = halt_msg
                state.latest_telemetry["status_message"] = halt_msg
                await _publish_progress(
                    None,
                    halt_msg,
                    "error",
                    extra={
                        "recovered": False,
                        "lockout_protected": True,
                        "pin_sufficient": False,
                        "requires_manual_intervention": True,
                        "last_pin_result": pin_res,
                        "error": halt_msg,
                    },
                )
                return NodeExecutionResult(
                    status="prevented",
                    node_id=self.node_id,
                    message=halt_msg,
                    error=halt_msg,
                    data={
                        "recovered": False,
                        "tracking_in_effect": False,
                        "lockout_protected": True,
                        "pin_sufficient": False,
                        "requires_manual_intervention": True,
                        "auth_eval": auth_eval,
                        "pin_result": pin_res,
                        "steps": steps,
                        "teams_pin_guard": get_teams_pin_lockout_guard(),
                        "actions_taken": actions_taken,
                    },
                )
            else:
                _set_step(
                    "teams_pin_single_attempt_guarded",
                    "healed" if pin_res.get("pin_submitted") else "passed",
                    str(pin_res.get("message") or "Teams PIN 2992 verified sufficient — auth prompt cleared"),
                    dur3,
                )
        else:
            dur3 = int((time.perf_counter() - t3) * 1000)
            _set_step("teams_pin_single_attempt_guarded", "passed", "No Teams PIN entry required", dur3)

        # ------------------------------------------------------------------
        # STEP 4: Restore Editor Window, Fullscreen, Edit Mode & Dark Mode
        # ------------------------------------------------------------------
        t4 = time.perf_counter()
        _set_step("restore_editor_surface", "running", "Restoring Teams Markdown editor window, Edit Mode & Dark Mode...")
        await _publish_progress("restore_editor_surface", "Step 4/5: Restoring editor window & visual modes...")
        step4_notes: List[str] = []

        if cfg.get("restore_editor_surface", True):
            try:
                anr_res = await dismiss_anr_dialogs(serial, disp_id)
                if anr_res.get("anr_detected"):
                    step4_notes.append("Dismissed ANR dialog")
            except Exception:
                pass

            try:
                if await is_ime_visible(serial):
                    await dismiss_keyboard(serial, disp_id)
                    step4_notes.append("Dismissed soft keyboard")
            except Exception:
                pass

            try:
                enf_res = await enforce_markdown_only_on_desktop(serial, disp_id)
                if enf_res.get("actions"):
                    step4_notes.extend(enf_res["actions"][:2])
            except Exception:
                pass

            md_open, md_reason, _ = await assert_markdown_open(serial)
            if not md_open:
                rec_ed = await run_editor_recovery_node(serial=serial, display_id=disp_id)
                if rec_ed.get("actions_taken"):
                    step4_notes.extend(rec_ed["actions_taken"][:2])

            # Target-Part File Guard: if Teams is on a folder list, `_map.md`, or wrong part file,
            # automatically switch/re-open the exact target part `.md` file in Fullscreen + Edit + Dark Mode!
            if cfg.get("auto_reopen_target_part_file", True) and target_pid_r2:
                try:
                    import db as _db_r2
                    from services.ui_automator_service import ensure_target_part_file_open_for_capture
                    proj_r2 = _db_r2.get_project(target_pid_r2) or _db_r2.get_active_project()
                    if isinstance(proj_r2, dict) and (proj_r2.get("part_file_name") or proj_r2.get("name")):
                        if remediation_playbook == "wrong_file_or_folder_view" or not md_open:
                            part_open_r2 = await ensure_target_part_file_open_for_capture(
                                serial=serial,
                                display_id=disp_id,
                                project=proj_r2,
                                project_id=target_pid_r2,
                                ensure_editor_ready=True,
                            )
                            if part_open_r2.get("switched"):
                                step4_notes.append(
                                    f"Re-opened target part '{part_open_r2.get('opened_file_name')}' (left '{part_open_r2.get('previous_file_name') or 'folder/map view'}')"
                                )
                            elif not part_open_r2.get("ok") and part_open_r2.get("error"):
                                step4_notes.append(f"Target file guard note: {str(part_open_r2['error'])[:120]}")
                except Exception as tf_e:
                    step4_notes.append(f"Target file check note: {str(tf_e)[:100]}")

            # Clear any stale preempted/active flags on G3 capture nodes before handoff
            for _g3n_r2 in ("frame_acquire", "part_gutter_align", "part_wrap_align", "part_gap_backtrack", "arrow_down", "verification_trigger"):
                _nd_r2 = state.dag_state.get("nodes", {}).get(_g3n_r2)
                if isinstance(_nd_r2, dict) and (
                    _nd_r2.get("status") in ("active", "aborted")
                    or "preempted" in str(_nd_r2.get("error") or "").lower()
                ):
                    _nd_r2.update({"status": "idle", "is_active": False, "error": None})

            # Refresh screenshot and verify it's NOT a blank-white auth screen before attempting Dark/Edit mode UI clicks!
            fresh_desk = await capture_display_screenshot(
                target_display="desktop",
                serial=serial,
                display_id=disp_id,
                max_cache_age_s=0.0,
                bypass_lock=True,
            )
            if fresh_desk and len(fresh_desk) > 2000:
                modal_res = await resolve_and_dismiss_mini_modals(
                    serial=serial, display_id=disp_id, image_bytes=fresh_desk, caller_node=self.node_id
                )
                if modal_res.get("detected"):
                    step4_notes.append(f"Dismissed {modal_res.get('popups_dismissed', 1)} mini-modal(s)")
                    if modal_res.get("snapshot_bytes"):
                        fresh_desk = modal_res["snapshot_bytes"]

                mid_health = await evaluate_tracking_health(fresh_desk, dpi_factor=dpi_factor)
                if not mid_health.get("blank_white_desktop") and not mid_health.get("auth_suspected"):
                    if cfg.get("maximize_and_reposition_window", True):
                        try:
                            fs_res = await is_editor_full_screen(serial, disp_id, image_bytes=fresh_desk)
                            if not fs_res.get("is_fullscreen", True):
                                max_ev_msg = (
                                    f"Troubleshooting maximizing/repositioning editor window "
                                    f"({fs_res.get('reason', 'freeform')}) via □ at {fs_res.get('maximize_button')}"
                                )
                                ev_out = await queue_dag_event(
                                    event_type="WINDOW_GUTTER_CLIPPED_MAXIMIZE",
                                    category="VIEWPORT",
                                    message=max_ev_msg,
                                    node_id=self.node_id,
                                    serial=serial,
                                    display_id=disp_id,
                                    automated_steps=[
                                        {"step": 1, "action": f"Detected unmaximized/shifted window ({fs_res.get('bounds')})"},
                                        {"step": 2, "action": f"Clicking verified Maximize (□) control at {fs_res.get('maximize_button')}"},
                                        {"step": 3, "action": "Re-capturing desktop frame to verify restored line gutter"},
                                    ],
                                    handler=lambda: maximize_floating_markdown_window(serial, disp_id, image_bytes=fresh_desk),
                                    blackboard=blackboard,
                                    timeout_s=25.0,
                                )
                                max_res = ev_out.get("result") if isinstance(ev_out.get("result"), dict) else {}
                                clicked = max_res.get("clicked_coords") or fs_res.get("maximize_button")
                                step4_notes.append(
                                    f"Maximized/repositioned editor window via □ at {clicked}"
                                    + (" (caption-drag repositioned)" if max_res.get("was_repositioned") else "")
                                )
                                # Re-capture desktop and re-evaluate tracking health on the newly maximized frame
                                post_max_snap = max_res.get("snapshot_bytes") or await capture_display_screenshot(
                                    target_display="desktop",
                                    serial=serial,
                                    display_id=disp_id,
                                    max_cache_age_s=0.0,
                                    bypass_lock=True,
                                )
                                if post_max_snap and len(post_max_snap) > 2000:
                                    fresh_desk = post_max_snap
                                    mid_health = await evaluate_tracking_health(fresh_desk, dpi_factor=dpi_factor)
                                try:
                                    from services.dag_trace_logger import trace_dag_event
                                    trace_dag_event(
                                        "NODE_T_STEP4_MAXIMIZE",
                                        node_id=self.node_id,
                                        level="INFO" if max_res.get("maximized") else "ERROR",
                                        message=f"Node T Step 4 maximize -> maximized={max_res.get('maximized')}, post_lum={mid_health.get('mean_luminance')}, post_gutter={mid_health.get('gutter_count')}",
                                        maximized=bool(max_res.get("maximized")),
                                        clicked_coords=clicked,
                                        was_repositioned=bool(max_res.get("was_repositioned")),
                                        post_top=mid_health.get("top_line"),
                                        post_bottom=mid_health.get("bottom_line"),
                                        post_lum=mid_health.get("mean_luminance"),
                                    )
                                except Exception:
                                    pass
                        except Exception:
                            pass
                    if not mid_health.get("line_tracking_active") and not mid_health.get("content_tracking_active"):
                        try:
                            await enable_edit_mode(serial=serial, display_id=disp_id)
                            step4_notes.append("Enforced single-pane Edit Mode")
                        except Exception:
                            pass
                    # Switch Light Mode editor to Dark Mode (supports full Light Mode luminance >= 55 up to ~250
                    # whenever blank_white_desktop and auth_suspected are both False!)
                    if (
                        mid_health.get("mean_luminance", 0.0) >= 55.0
                        and not mid_health.get("blank_white_desktop")
                        and not mid_health.get("auth_suspected")
                    ):
                        try:
                            await select_dark_mode(serial=serial, display_id=disp_id)
                            step4_notes.append("Switched editor to Dark Mode")
                        except Exception:
                            pass

        dur4 = int((time.perf_counter() - t4) * 1000)
        _set_step(
            "restore_editor_surface",
            "healed" if step4_notes else "passed",
            "; ".join(step4_notes) if step4_notes else "Editor surface healthy (Fullscreen, Edit & Dark Mode active)",
            dur4,
        )
        actions_taken.extend(step4_notes)

        # ------------------------------------------------------------------
        # STEP 5: Re-Verify Line / Content Tracking & Realign to Frontier Line
        # ------------------------------------------------------------------
        t5 = time.perf_counter()
        _set_step("reacquire_line_or_content_tracking", "running", f"Re-verifying tracking & aligning to Ln {expected_top}...")
        await _publish_progress("reacquire_line_or_content_tracking", f"Step 5/5: Re-verifying tracking & aligning to Ln {expected_top}...")

        trig_low = str(trigger_reason or "").lower()
        is_dup_or_stall = any(
            kw in trig_low
            for kw in ("duplicate", "unchanged capture", "stalled", "did not scroll", "redundant frame")
        )
        final_snap = await capture_external_screenshot(serial, max_cache_age_s=0.0, bypass_lock=True)
        ref_before_snap = desk_snap if (desk_snap and len(desk_snap) >= 1500) else final_snap
        tracking_after = await evaluate_tracking_health(final_snap, dpi_factor=dpi_factor)
        aligned_top = int(tracking_after.get("top_line", 0) or 0)
        aligned_bot = int(tracking_after.get("bottom_line", 0) or 0)
        align_note = ""
        nav_reached = False
        nav_eof_reached = False

        already_aligned_to_frontier = bool(
            aligned_top > 0
            and max(1, expected_top - 6) <= aligned_top <= expected_top + 2
            and (aligned_bot == 0 or aligned_bot >= expected_top)
        )
        needs_frontier_nav = bool(
            tracking_after["tracking_in_effect"]
            and cfg.get("align_to_frontier_line", True)
            and expected_top > 1
            and (
                is_dup_or_stall
                or (aligned_top > 0 and not already_aligned_to_frontier)
                or (aligned_top == 0 and tracking_after.get("content_tracking_active"))
            )
        )

        if needs_frontier_nav:
            # Clear Teams' outer container focus ring (or stale scroll focus) by tapping safely
            # inside the center code body before dispatching navigation keys.
            if is_dup_or_stall or tracking_after.get("has_outer_focus_ring"):
                try:
                    from services.adb_service import sanitize_input_display_id
                    vd_t5 = sanitize_input_display_id(disp_id)
                    dpfx_t5 = f"-d {vd_t5} " if vd_t5 else ""
                    tap_w, tap_h = 1280, 1024
                    if final_snap and len(final_snap) >= 1500:
                        _im_t5 = cv2.imdecode(np.frombuffer(final_snap, np.uint8), cv2.IMREAD_COLOR)
                        if _im_t5 is not None:
                            tap_h, tap_w = _im_t5.shape[:2]
                    await run_adb_shell(
                        f"input {dpfx_t5}tap {int(tap_w * 0.45)} {int(tap_h * 0.50)} >/dev/null 2>&1",
                        serial,
                    )
                    await asyncio.sleep(0.08)
                    await dismiss_keyboard(serial, vd_t5)
                    actions_taken.append(
                        f"Tapped inner editor code body ({int(tap_w * 0.45)}, {int(tap_h * 0.50)}) to clear focus ring before frontier scroll"
                    )
                except Exception:
                    pass

            use_char_nav = bool(aligned_top == 0 and tracking_after.get("content_tracking_active"))
            nav_res = await navigate_to_target_top_line(
                target_top=expected_top,
                serial=serial,
                display_id=disp_id,
                current_top=aligned_top if aligned_top > 0 else None,
                current_bottom=aligned_bot if (aligned_top > 0 and aligned_bot >= aligned_top) else None,
                use_page_keys=not use_char_nav,
                max_attempts=12,
                caller_node=self.node_id,
                character_tracking_mode=True if use_char_nav else None,
                pre_scroll_image_bytes=ref_before_snap if is_dup_or_stall else None,
                require_forward_progress=is_dup_or_stall,
            )
            nav_reached = bool(nav_res.get("reached", False))
            nav_eof_reached = bool(nav_res.get("eof_reached", False))
            if nav_res.get("snapshot_bytes"):
                final_snap = nav_res["snapshot_bytes"]
                tracking_after = await evaluate_tracking_health(final_snap, dpi_factor=dpi_factor)
            aligned_top = int(nav_res.get("actual_top") or tracking_after.get("top_line") or 0)
            aligned_bot = int(nav_res.get("actual_bottom") or tracking_after.get("bottom_line") or 0)
            align_note = f" · Realigned viewport to Ln {aligned_top}..{aligned_bot} (target Ln {expected_top})"

        dur5 = int((time.perf_counter() - t5) * 1000)
        recovered = bool(tracking_after["tracking_in_effect"])
        stall_fail_detail = ""

        # HARD FORWARD-PROGRESS GUARD FOR DUPLICATE/STALL TRIGGERS:
        # Never claim recovered=True after a duplicate/stalled capture trigger if the viewport did not
        # actually advance from the pre-recovery frame (prevents infinite 400+ retry loops!).
        if recovered and is_dup_or_stall and expected_top > 1 and not nav_eof_reached:
            viewport_advanced = False
            try:
                if ref_before_snap and final_snap and len(ref_before_snap) >= 1500 and len(final_snap) >= 1500:
                    from ocr_engine import editor_viewport_changed
                    im_before = cv2.imdecode(np.frombuffer(ref_before_snap, np.uint8), cv2.IMREAD_COLOR)
                    im_after = cv2.imdecode(np.frombuffer(final_snap, np.uint8), cv2.IMREAD_COLOR)
                    if im_before is not None and im_after is not None:
                        viewport_advanced, _ = editor_viewport_changed(im_before, im_after)
            except Exception:
                viewport_advanced = False
            now_aligned = bool(
                nav_reached
                and aligned_top > 0
                and max(1, expected_top - 6) <= aligned_top <= expected_top + 2
                and (aligned_bot == 0 or aligned_bot >= expected_top)
            )
            if not viewport_advanced and not now_aligned:
                recovered = False
                stall_fail_detail = (
                    f"Duplicate/stalled viewport did not advance toward Ln {expected_top} "
                    f"(still stuck at Ln {aligned_top}..{aligned_bot}; {tracking_after['reason']})"
                )

        if recovered:
            if final_snap:
                blackboard.current_image_bytes = final_snap
                blackboard.latest_frame_bytes = final_snap
            step5_detail = f"{tracking_after['reason']}{align_note}"
            _set_step("reacquire_line_or_content_tracking", "passed", step5_detail, dur5)
            state.orchestration_state["manual_attention_required"] = False
            state.orchestration_state["halt_reason"] = ""
            total_ms = round((time.perf_counter() - t0_all) * 1000, 1)
            ok_msg = f"Troubleshooting recovered tracking ({step5_detail}) in {total_ms}ms"
            await _publish_progress(
                None,
                ok_msg,
                "completed",
                extra={
                    "recovered": True,
                    "lockout_protected": False,
                    "pin_sufficient": bool(pin_res.get("pin_sufficient", True)),
                    "requires_manual_intervention": False,
                    "tracking_before": tracking_before,
                    "tracking_after": tracking_after,
                    "last_pin_result": pin_res,
                    "last_recovered_at": datetime.now().isoformat(),
                    "error": None,
                },
            )
            return NodeExecutionResult(
                status="success",
                node_id=self.node_id,
                message=ok_msg,
                top_line=aligned_top or None,
                bottom_line=aligned_bot or None,
                data={
                    "recovered": True,
                    "tracking_in_effect": True,
                    "lockout_protected": False,
                    "pin_sufficient": bool(pin_res.get("pin_sufficient", True)),
                    "requires_manual_intervention": False,
                    "tracking_before": tracking_before,
                    "tracking_after": tracking_after,
                    "auth_eval": auth_eval,
                    "pin_result": pin_res,
                    "steps": steps,
                    "teams_pin_guard": get_teams_pin_lockout_guard(),
                    "actions_taken": actions_taken,
                },
            )

        fail_msg = stall_fail_detail or f"Tracking still not in effect after troubleshooting: {tracking_after['reason']}"
        _set_step("reacquire_line_or_content_tracking", "failed", fail_msg, dur5)
        await _publish_progress(
            None,
            fail_msg,
            "error",
            extra={
                "recovered": False,
                "lockout_protected": bool(pin_res.get("lockout_protected", False)),
                "pin_sufficient": bool(pin_res.get("pin_sufficient", False)),
                "requires_manual_intervention": True,
                "tracking_before": tracking_before,
                "tracking_after": tracking_after,
                "last_pin_result": pin_res,
                "error": fail_msg,
            },
        )
        return NodeExecutionResult(
            status="error",
            node_id=self.node_id,
            message=fail_msg,
            error=fail_msg,
            data={
                "recovered": False,
                "tracking_in_effect": False,
                "lockout_protected": bool(pin_res.get("lockout_protected", False)),
                "pin_sufficient": bool(pin_res.get("pin_sufficient", False)),
                "requires_manual_intervention": True,
                "tracking_before": tracking_before,
                "tracking_after": tracking_after,
                "auth_eval": auth_eval,
                "pin_result": pin_res,
                "steps": steps,
                "teams_pin_guard": get_teams_pin_lockout_guard(),
                "actions_taken": actions_taken,
            },
        )
