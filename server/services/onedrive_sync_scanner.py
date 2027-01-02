"""
Cold-Start Teams -> OneDrive-Only Multi-Root Sync & `_map.md`-First Change Detection Engine.

Guarantees three strict operational invariants:
  1. STRICT ONEDRIVE-ONLY ISOLATION:
     - Maintains an explicit `FORBIDDEN_TEAMS_COMM_LABELS` blocklist (Chat, Activity, Teams,
       Channels, Calendar, Calls, Meet, Communities, People, Search, message compose/list, etc.).
     - When Microsoft Teams cold-starts onto Chat/Activity/Teams, taps are strictly restricted
       to `"OneDrive"` or `"More"` inside the Teams navigation rail / bottom bar (or `"OneDrive"`
       inside the `"More"` overflow sheet) — NEVER tapping or scrolling the Teams communication
       content pane!
     - Refuses to perform any folder tap or content scroll until OCR visually confirms we are
       inside the OneDrive workspace (`OneDrive`, `My files`, `Markdowns`, `Modified by`, etc.).

  2. DELICATE DUAL-PIN AUTHENTICATION (ZERO LOCKOUT RISK):
     - Phone Unlock PIN (`1213`) is strictly restricted to Phone Display #0 ONLY when the Android
       lockscreen is active (`showing=true` / `inputRestricted=true`).
     - Teams Passcode (`2992`) is strictly restricted to the External Desktop Display ONLY on a
       verified Teams biometric/PIN prompt, obeying the single-try `get_teams_pin_lockout_guard()`
       breaker (never retries after a failed or unconfirmed attempt!).

  3. `_map.md`-FIRST ZERO-RE-SCAN SYNC POLICY:
     - Scans BOTH `OneDrive -> Markdowns -> ficus-platform` (e.g. `AstroUI`, `CommonUI_develop`,
       `DIXUI_impact`, `InsuranceApp`, `MockInsuranceProviderAdapter_develop`) AND
       `OneDrive -> Markdowns -> Internal open source` (e.g. `Analyzer`, `Matrix`, `Enigma`).
     - Classifies every bundle from `_map.md` metadata & SQLite verification state into:
         * `UP_TO_DATE_SKIP`    — `_map.md` unchanged + 100% captured + 100% OCR-verified (skip!)
         * `NEW_BUNDLE`         — newly dropped bundle -> capture `_map.md` first, then parts
         * `MAP_CHANGED_SYNC`   — `_map.md` changed -> re-capture ONLY `_map.md`, diff `_map.json`
                                  against already-100%-reproduced files, skip unchanged files,
                                  and scan ONLY changed/new parts!
         * `RESUME_INCOMPLETE`  — `_map.md` unchanged & parsed -> skip `_map.md`, resume incomplete parts
         * `EMPTY_OR_NO_MAP`    — no `_map.md` or `.md` parts present yet
"""

from __future__ import annotations

import asyncio
import re
import time
from datetime import datetime
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple

import cv2
import numpy as np

import db

# =============================================================================
# 1. STRICT ONEDRIVE-ONLY ISOLATION & FORBIDDEN TEAMS COMMUNICATION BLOCKLIST
# =============================================================================

DEFAULT_ONEDRIVE_SYNC_CATEGORIES: List[str] = [
    "ficus-platform",
    "Internal open source",
]

PHONE_UNLOCK_PIN_DEFAULT = "1213"
TEAMS_PASSCODE_PIN_DEFAULT = "2992"

# Explicit blocklist of Microsoft Teams communication & non-OneDrive surfaces that
# automated navigation MUST NEVER tap, open, or scroll into.
FORBIDDEN_TEAMS_COMM_LABELS: frozenset[str] = frozenset({
    "chat",
    "chats",
    "new chat",
    "recent chats",
    "activity",
    "activity feed",
    "feed",
    "teams",
    "team",
    "channel",
    "channels",
    "calendar",
    "calls",
    "call",
    "meet",
    "meeting",
    "meetings",
    "communities",
    "community",
    "people",
    "contacts",
    "general",
    "posts",
    "post",
    "reply",
    "start a post",
    "start a conversation",
    "type a message",
    "type a new message",
    "voicemail",
    "notifications",
    "search",
    "copilot",
    "approvals",
    "shifts",
    "walkie talkie",
    "planner",
    "tasks",
    "viva",
    "updates",
    "assignments",
    "mentions",
    "unread",
    "pinned chats",
    "all chats",
    "discover",
    "join a meeting",
    "meet now",
})

# Only these labels may be tapped BEFORE OCR confirms we are inside OneDrive.
ALLOWED_PRE_ONEDRIVE_NAV_TARGETS: frozenset[str] = frozenset({
    "onedrive",
    "more",
    "my files",
    "files",
})

# Explicit OneDrive confirmation signals (headers, tabs, folder metadata)
ONEDRIVE_CONTEXT_MARKERS: frozenset[str] = frozenset({
    "onedrive",
    "my files",
    "markdowns",
    "ficus-platform",
    "ficus_platform",
    "internal open source",
    "internal_open_source",
    "shared libraries",
    "quick access",
})

# Signals that Teams is currently displaying a communication surface (Chat/Activity/Teams/Calendar/Calls)
TEAMS_COMM_CONTENT_SIGNALS: frozenset[str] = frozenset({
    "type a message",
    "type a new message",
    "new chat",
    "start a post",
    "start a conversation",
    "recent chats",
    "pinned chats",
    "activity feed",
    "join a meeting",
    "meet now",
    "voicemail",
    "all chats",
})


class OneDriveIsolationViolationError(RuntimeError):
    """Raised whenever an automated tap/scroll would enter Microsoft Teams communications."""


def _normalize_ui_label(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "").strip().lower())


def _compact_key(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(text or "").strip().lower())


def is_forbidden_teams_comm_label(text: str) -> bool:
    """
    Returns True if `text` corresponds to a Microsoft Teams communication surface
    (Chat, Activity, Teams/Channels, Calendar, Calls, Meet, People, Search, Compose, etc.)
    that automation MUST strictly avoid.
    """
    norm = _normalize_ui_label(text)
    if not norm:
        return False
    # Explicitly allow OneDrive, Markdowns, categories, and `.md` files regardless of words
    if norm in ALLOWED_PRE_ONEDRIVE_NAV_TARGETS or norm in ONEDRIVE_CONTEXT_MARKERS:
        return False
    if norm.endswith((".md", ".markdown")):
        return False
    if norm in FORBIDDEN_TEAMS_COMM_LABELS:
        return True
    # Catch leading/embedded communication UI phrases (e.g., "Chat (3)", "Activity 2", "Type a message...")
    stripped_badges = re.sub(r"\s*\(?\d+\+?\)?\s*$", "", norm).strip()
    if stripped_badges in FORBIDDEN_TEAMS_COMM_LABELS:
        return True
    for phrase in (
        "type a message",
        "type a new message",
        "new chat",
        "start a post",
        "start a conversation",
        "join a meeting",
        "activity feed",
        "recent chats",
        "pinned chats",
        "all chats",
        "search messages",
        "search people",
    ):
        if phrase in norm:
            return True
    return False


def is_point_in_teams_nav_rail_or_bar(
    x: int,
    y: int,
    img_w: int,
    img_h: int,
) -> bool:
    """
    Returns True ONLY when `(x, y)` sits inside the Teams navigation rail (left edge,
    `x <= 18%` of width) OR bottom navigation bar (`y >= 80%` of height).
    Prevents clicking inside the central Chat/Activity/Teams content pane during cold start!
    """
    if img_w <= 0 or img_h <= 0:
        return False
    in_left_rail = int(x) <= int(round(img_w * 0.18))
    in_bottom_bar = int(y) >= int(round(img_h * 0.80))
    return bool(in_left_rail or in_bottom_bar)


def assert_tap_is_onedrive_safe(
    *,
    target_label: str,
    matched_text: str,
    tap_xy: Sequence[int],
    img_shape: Tuple[int, int],
    in_onedrive_context: bool,
    in_more_sheet: bool = False,
) -> None:
    """
    Hard runtime safety gate invoked BEFORE every desktop tap during Teams/OneDrive navigation.
    Raises `OneDriveIsolationViolationError` if a tap would ever enter Teams communications
    or touch the Chat/Activity content pane before OneDrive is confirmed open.
    """
    img_h, img_w = int(img_shape[0]), int(img_shape[1])
    tx, ty = int(tap_xy[0]), int(tap_xy[1])
    tgt_norm = _normalize_ui_label(target_label)
    match_norm = _normalize_ui_label(matched_text)

    if is_forbidden_teams_comm_label(tgt_norm):
        raise OneDriveIsolationViolationError(
            f"BLOCKED forbidden Teams communication target '{target_label}' — automation must stay strictly inside OneDrive."
        )
    if match_norm and is_forbidden_teams_comm_label(match_norm):
        raise OneDriveIsolationViolationError(
            f"BLOCKED tap on forbidden Teams communication label '{matched_text}' at ({tx}, {ty})."
        )

    if not in_onedrive_context:
        if tgt_norm not in ALLOWED_PRE_ONEDRIVE_NAV_TARGETS:
            raise OneDriveIsolationViolationError(
                f"BLOCKED tap on '{target_label}' at ({tx}, {ty}) while NOT yet inside OneDrive "
                f"(only OneDrive / More navigation targets allowed before OneDrive confirmation)."
            )
        if tgt_norm == "more":
            if not is_point_in_teams_nav_rail_or_bar(tx, ty, img_w, img_h):
                raise OneDriveIsolationViolationError(
                    f"BLOCKED tap on 'More' at ({tx}, {ty}) outside Teams nav rail/bar ({img_w}x{img_h})."
                )
        elif tgt_norm in ("onedrive", "files"):
            if not in_more_sheet and not is_point_in_teams_nav_rail_or_bar(tx, ty, img_w, img_h):
                raise OneDriveIsolationViolationError(
                    f"BLOCKED tap on '{target_label}' at ({tx}, {ty}) inside Teams main content pane "
                    f"({img_w}x{img_h}) — must select OneDrive strictly from the Teams nav rail/bar or More sheet."
                )


def detect_teams_screen_context(
    rows: List[Dict[str, Any]],
    img_shape: Tuple[int, int],
    folder_scan: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Classifies the current Desktop Teams screenshot strictly from OCR rows and optional
    `scan_folder_markdown_files_cv` output so we know with certainty whether we are:
      - `onedrive_folder`: confirmed inside OneDrive file/folder browser
      - `markdown_editor`: inside a Teams Markdown editor window
      - `teams_more_sheet`: Teams `More` overflow drawer showing `OneDrive`
      - `teams_comms_home`: Teams Chat / Activity / Teams / Calendar / Calls view (DO NOT touch content!)
      - `desktop_home_or_closed`: Teams not visible / Android desktop home screen
      - `unknown`: transitional loading / splash screen
    """
    img_h, img_w = int(img_shape[0] or 1024), int(img_shape[1] or 1280)
    fscan = folder_scan or {}

    all_texts: List[str] = []
    nav_comm_tabs: Set[str] = set()
    content_comm_hits: Set[str] = set()
    header_texts: List[str] = []
    has_onedrive_in_nav = False
    has_onedrive_in_body = False
    has_my_files_or_markdowns = False
    has_modified_or_items = False
    has_editor_toolbar = False
    has_md_header = False

    for r in rows or []:
        raw_t = str(r.get("text") or r.get("norm_text") or "").strip()
        if not raw_t:
            continue
        low = _normalize_ui_label(raw_t)
        all_texts.append(low)
        cx = int(r.get("cx", (r.get("tap_coords") or [0, 0])[0]))
        cy = int(r.get("cy", (r.get("tap_coords") or [0, 0])[1]))

        in_nav = is_point_in_teams_nav_rail_or_bar(cx, cy, img_w, img_h)
        in_header = cy <= int(img_h * 0.24) and cx > int(img_w * 0.10)

        if in_header:
            header_texts.append(low)
            if low.endswith((".md", ".markdown")):
                has_md_header = True
        if cy <= int(img_h * 0.30) and any(k in low for k in ("h1", "</>", "b i s")):
            has_editor_toolbar = True

        if low in ("chat", "activity", "teams", "calendar", "calls", "meet", "communities") and in_nav:
            nav_comm_tabs.add(low)

        if any(sig in low for sig in TEAMS_COMM_CONTENT_SIGNALS):
            content_comm_hits.add(low)

        if low == "onedrive":
            if in_nav:
                has_onedrive_in_nav = True
            else:
                has_onedrive_in_body = True
        if low in ("my files", "markdowns", "ficus-platform", "ficus_platform", "internal open source", "internal_open_source"):
            has_my_files_or_markdowns = True
        if (
            "modified by" in low
            or re.search(r"\b\d+(?:\.\d+)?\s*(?:kb|mb)\s*,", low)
            or re.search(r"\b\d+\s+items?\b", low)
        ):
            has_modified_or_items = True

    header_has_onedrive_marker = any(
        any(m in ht for m in ONEDRIVE_CONTEXT_MARKERS) for ht in header_texts
    )
    header_is_comm = any(
        ht in ("chat", "activity", "teams", "calendar", "calls", "meet", "communities")
        for ht in header_texts
    )

    # 1. Markdown editor open
    if has_editor_toolbar or (has_md_header and not has_modified_or_items):
        return {
            "screen_context": "markdown_editor",
            "in_onedrive": True,
            "in_more_sheet": False,
            "comm_surface_visible": False,
            "header_texts": header_texts,
            "nav_comm_tabs": sorted(nav_comm_tabs),
        }

    # 2. Confirmed OneDrive folder/file workspace
    fscan_confirmed = bool(
        fscan.get("is_folder_view")
        and (fscan.get("files") or fscan.get("map_files") or fscan.get("subfolders"))
        and not header_is_comm
        and not content_comm_hits
    )
    if (
        fscan_confirmed
        or (
            not header_is_comm
            and not content_comm_hits
            and (header_has_onedrive_marker or has_my_files_or_markdowns or has_modified_or_items)
        )
    ):
        return {
            "screen_context": "onedrive_folder",
            "in_onedrive": True,
            "in_more_sheet": False,
            "comm_surface_visible": bool(nav_comm_tabs),
            "header_texts": header_texts,
            "nav_comm_tabs": sorted(nav_comm_tabs),
        }

    # 3. Teams 'More' overflow drawer showing 'OneDrive' tile (NEVER match a Chat message mentioning 'OneDrive'!)
    if (
        has_onedrive_in_body
        and not header_has_onedrive_marker
        and not content_comm_hits
        and not header_is_comm
        and (
            bool(nav_comm_tabs)
            or any(k in all_texts for k in ("apps", "more", "reorder", "approvals", "shifts", "planner", "files"))
        )
    ):
        return {
            "screen_context": "teams_more_sheet",
            "in_onedrive": False,
            "in_more_sheet": True,
            "comm_surface_visible": True,
            "header_texts": header_texts,
            "nav_comm_tabs": sorted(nav_comm_tabs),
        }

    # 4. Teams communications home (Chat / Activity / Teams / Calendar / Calls)
    if nav_comm_tabs or header_is_comm or content_comm_hits or has_onedrive_in_nav:
        return {
            "screen_context": "teams_comms_home",
            "in_onedrive": False,
            "in_more_sheet": False,
            "comm_surface_visible": True,
            "header_texts": header_texts,
            "nav_comm_tabs": sorted(nav_comm_tabs),
        }

    # 5. Closed / Android Desktop home
    if not all_texts or (
        not any("teams" in t for t in all_texts) and not has_onedrive_in_nav and not has_onedrive_in_body
    ):
        return {
            "screen_context": "desktop_home_or_closed",
            "in_onedrive": False,
            "in_more_sheet": False,
            "comm_surface_visible": False,
            "header_texts": header_texts,
            "nav_comm_tabs": [],
        }

    return {
        "screen_context": "unknown",
        "in_onedrive": False,
        "in_more_sheet": False,
        "comm_surface_visible": False,
        "header_texts": header_texts,
        "nav_comm_tabs": sorted(nav_comm_tabs),
    }


def _find_nav_rail_row(
    rows: List[Dict[str, Any]],
    target_label: str,
    img_w: int,
    img_h: int,
    *,
    allow_more_sheet: bool = False,
) -> Optional[Dict[str, Any]]:
    """
    Finds `target_label` ('OneDrive' or 'More') STRICTLY inside the Teams navigation rail
    or bottom bar (or inside the 'More' sheet when `allow_more_sheet=True`), refusing any
    match inside the Teams communication content pane!
    """
    tgt_key = _compact_key(target_label)
    if not tgt_key:
        return None
    matches: List[Dict[str, Any]] = []
    for r in rows or []:
        txt = str(r.get("norm_text") or r.get("text") or "").strip()
        if not txt or is_forbidden_teams_comm_label(txt):
            continue
        r_key = _compact_key(txt)
        if r_key != tgt_key:
            continue
        cx, cy = int(r["tap_coords"][0]), int(r["tap_coords"][1])
        if is_point_in_teams_nav_rail_or_bar(cx, cy, img_w, img_h):
            matches.append((0, r))
        elif allow_more_sheet and tgt_key == "onedrive":
            matches.append((1, r))
    if not matches:
        return None
    matches.sort(key=lambda item: (item[0], -float(item[1].get("score") or 0.0)))
    return matches[0][1]


# =============================================================================
# 2. DELICATE COLD-START AUTH & TEAMS -> ONEDRIVE -> MARKDOWNS NAVIGATION
# =============================================================================

async def _delicate_check_teams_auth(
    serial: str,
    disp_id: int,
    snap_bytes: Optional[bytes],
    actions: List[str],
    *,
    teams_pin: str = TEAMS_PASSCODE_PIN_DEFAULT,
    auth_budget: Dict[str, int],
) -> Dict[str, Any]:
    """
    Delicate single-try Teams authentication check:
      - Immediately halts if `get_teams_pin_lockout_guard()` is locked.
      - Never allows `1213` (Phone PIN) to be passed as Teams Passcode.
      - Never retries past 1 PIN submission in a cold-start session!
      - Immediately halts on any `pin_error` or `username_password` screen.
    """
    from services import adb_service as adb

    if str(teams_pin or "").strip() == PHONE_UNLOCK_PIN_DEFAULT:
        return {
            "ok": False,
            "lockout_protected": True,
            "reason": "Refused: Phone Unlock PIN (1213) must NEVER be used for Microsoft Teams Passcode.",
            "snap_bytes": snap_bytes,
        }

    guard = adb.get_teams_pin_lockout_guard()
    if guard.get("locked"):
        msg = str(guard.get("failure_reason") or "Teams PIN lockout protection is active (1 attempt exhausted)")
        actions.append(f"[AUTH GUARD] Halted immediately: {msg}")
        return {
            "ok": False,
            "lockout_protected": True,
            "reason": msg,
            "guard_state": guard,
            "snap_bytes": snap_bytes,
        }

    img = cv2.imdecode(np.frombuffer(snap_bytes, np.uint8), cv2.IMREAD_COLOR) if snap_bytes else None
    auth_eval = await adb.detect_auth_screen_type(
        serial=serial,
        ext_display_id=disp_id,
        screen_img=img,
        check_window_and_phone=True,
        allow_dark_desktop_ocr=True,
    )
    atype = str(auth_eval.get("auth_type") or "none").lower()

    if atype in ("pin_error", "username_password"):
        msg = str(auth_eval.get("details") or f"Teams auth screen '{atype}' requires manual resolution")
        actions.append(f"[AUTH GUARD] Halted on '{atype}': {msg}")
        if atype == "pin_error":
            await adb.auto_handle_pin_authentication(
                serial=serial,
                ext_display_id=disp_id,
                pin=teams_pin,
                screen_img=img,
            )
        return {
            "ok": False,
            "lockout_protected": True,
            "auth_type": atype,
            "reason": msg,
            "snap_bytes": snap_bytes,
        }

    if atype != "pin":
        return {"ok": True, "auth_detected": False, "lockout_protected": False, "snap_bytes": snap_bytes}

    # Strictly enforce MAX 1 PIN attempt per cold-start session!
    if int(auth_budget.get("attempts", 0)) >= 1:
        msg = "Teams prompted for PIN again after 1 attempt — halting delicately to prevent Intune lockout."
        actions.append(f"[AUTH GUARD] {msg}")
        return {
            "ok": False,
            "lockout_protected": True,
            "auth_type": "pin_budget_exhausted",
            "reason": msg,
            "snap_bytes": snap_bytes,
        }

    auth_budget["attempts"] = int(auth_budget.get("attempts", 0)) + 1
    actions.append("[AUTH] Detected Teams biometric/PIN prompt — executing single delicate PIN verification")
    pin_res = await adb.auto_handle_pin_authentication(
        serial=serial,
        ext_display_id=disp_id,
        pin=teams_pin,
        screen_img=img,
    )
    if pin_res.get("actions"):
        actions.extend(pin_res["actions"])

    guard_after = adb.get_teams_pin_lockout_guard()
    failed = bool(
        pin_res.get("lockout_protected")
        or pin_res.get("incorrect_pin_detected")
        or pin_res.get("status") in (
            "blocked_lockout_guard",
            "blocked_username_password",
            "pin_attempt_failed_lockout_protected",
            "prompt_unconfirmed_manual_check",
            "error",
        )
        or guard_after.get("locked")
    )
    if failed:
        msg = str(pin_res.get("message") or guard_after.get("failure_reason") or "Teams PIN attempt did not clear — halted")
        return {
            "ok": False,
            "lockout_protected": True,
            "reason": msg,
            "pin_result": pin_res,
            "snap_bytes": snap_bytes,
        }

    await asyncio.sleep(1.2)
    fresh = await adb.capture_display_screenshot(
        "desktop", serial=serial, display_id=disp_id, max_cache_age_s=0.0, bypass_lock=True
    )
    return {
        "ok": True,
        "auth_detected": True,
        "lockout_protected": False,
        "pin_result": pin_res,
        "snap_bytes": fresh or snap_bytes,
    }


async def cold_start_teams_to_onedrive_markdowns(
    *,
    serial: Optional[str] = None,
    display_id: Optional[int] = None,
    phone_pin: str = PHONE_UNLOCK_PIN_DEFAULT,
    teams_pin: str = TEAMS_PASSCODE_PIN_DEFAULT,
    force_cold_start: bool = False,
    cold_start_timeout_s: float = 18.0,
) -> Dict[str, Any]:
    """
    Starts cleanly from a completely closed (or already open) Microsoft Teams app on the
    external Desktop Display, handles Phone (`1213` Display #0) and Teams (`2992` Desktop)
    authentication delicately with single-try lockout protection, enters OneDrive strictly
    via the Teams navigation rail/bar or `More -> OneDrive` (NEVER clicking into Teams Chat,
    Activity, Channels, Calendar, or Calls), and lands inside `OneDrive -> Markdowns`.
    """
    from services import adb_service as adb
    from services import ui_automator_service as uia

    actions: List[str] = []
    auth_budget = {"attempts": 0}

    # Strict dual-PIN validation upfront
    if str(phone_pin or "").strip() == TEAMS_PASSCODE_PIN_DEFAULT:
        return {
            "status": "error",
            "success": False,
            "lockout_protected": True,
            "message": "Refused: Teams Passcode (2992) must NEVER be used as Phone Unlock PIN (1213).",
            "actions": actions,
        }
    if str(teams_pin or "").strip() == PHONE_UNLOCK_PIN_DEFAULT:
        return {
            "status": "error",
            "success": False,
            "lockout_protected": True,
            "message": "Refused: Phone Unlock PIN (1213) must NEVER be used as Teams Passcode (2992).",
            "actions": actions,
        }

    ser = await adb.get_active_adb_serial(serial)
    if not ser or "mock" in str(ser).lower():
        return {
            "status": "error",
            "success": False,
            "message": "No active physical ADB device connected.",
            "actions": actions,
        }

    disp_id = display_id or await adb.detect_external_display_id(ser)
    if not isinstance(disp_id, int) or disp_id <= 0 or disp_id > 255:
        return {
            "status": "error",
            "success": False,
            "serial": ser,
            "message": f"Invalid or missing external Desktop display id ({disp_id}); refusing to act on Display #0.",
            "actions": actions,
        }
    disp_pfx = f"-d {disp_id} "

    # 1. Pre-flight single-try lockout guard check
    guard0 = adb.get_teams_pin_lockout_guard()
    if guard0.get("locked"):
        return {
            "status": "blocked_lockout_guard",
            "success": False,
            "lockout_protected": True,
            "serial": ser,
            "display_id": disp_id,
            "message": str(guard0.get("failure_reason") or "Teams PIN lockout guard is active — resolve manually first."),
            "actions": actions,
        }

    # 2. Delicate Phone Display #0 check (unlock ONLY if Android lockscreen is active)
    lock_state = await adb.detect_phone_lockscreen_state(ser)
    if lock_state.get("locked") or lock_state.get("showing") or lock_state.get("input_restricted"):
        actions.append("[COLD-START] Phone Display #0 is locked — unlocking strictly with Phone PIN 1213")
        u_res = await adb.unlock_phone_screen_1213(
            serial=ser,
            phone_pin=phone_pin,
            handle_teams_auth_after=False,
        )
        if u_res.get("status") == "error":
            return {
                "status": "error",
                "success": False,
                "serial": ser,
                "display_id": disp_id,
                "message": f"Phone Display #0 unlock failed: {u_res.get('message')}",
                "phone_unlock": u_res,
                "actions": actions,
            }

    # 3. Inspect current desktop screen & Teams running state
    await adb.direct_hid_to_display(ser, target_mode="desktop", ext_display_id=disp_id)
    pid_raw = await adb.run_adb_shell("pidof com.microsoft.teams 2>/dev/null || true", ser, timeout=2.5)
    teams_running = bool(str(pid_raw or "").strip())

    snap = await adb.capture_display_screenshot(
        "desktop", serial=ser, display_id=disp_id, max_cache_age_s=0.0, bypass_lock=True
    )
    auth_r = await _delicate_check_teams_auth(
        ser, disp_id, snap, actions, teams_pin=teams_pin, auth_budget=auth_budget
    )
    if not auth_r.get("ok"):
        return {
            "status": "blocked_lockout_guard",
            "success": False,
            "lockout_protected": True,
            "serial": ser,
            "display_id": disp_id,
            "message": auth_r.get("reason") or "Teams auth halted",
            "actions": actions,
        }
    snap = auth_r.get("snap_bytes")
    img = cv2.imdecode(np.frombuffer(snap, np.uint8), cv2.IMREAD_COLOR) if snap else None
    rows = await asyncio.to_thread(uia._ocr_desktop_rows, img) if img is not None else []
    fscan = await asyncio.to_thread(uia.scan_folder_markdown_files_cv, img) if img is not None else {}
    ctx = detect_teams_screen_context(rows, img.shape[:2] if img is not None else (1024, 1280), fscan)

    # 4. Launch Teams from completely closed state (or when Teams isn't visible on Desktop)
    need_launch = bool(
        force_cold_start
        or not teams_running
        or ctx["screen_context"] == "desktop_home_or_closed"
    )
    if need_launch:
        if force_cold_start and teams_running:
            await adb.run_adb_shell("am force-stop com.microsoft.teams", ser, timeout=3.0)
            actions.append("[COLD-START] Force-stopped Microsoft Teams for verified cold start")
            await asyncio.sleep(1.2)

        launch_cmd = (
            f"am start -n com.microsoft.teams/com.microsoft.skype.teams.Launcher "
            f"--display {disp_id} >/dev/null 2>&1 || "
            f"monkey -p com.microsoft.teams -c android.intent.category.LAUNCHER 1 "
            f"--display {disp_id} >/dev/null 2>&1"
        )
        await adb.run_adb_shell(launch_cmd, ser, timeout=4.0)
        actions.append(f"[COLD-START] Launched Microsoft Teams on external Desktop Display #{disp_id}")

        # Poll gently until Teams renders (handling cold-start splash + single-try auth delicately!)
        t_start = time.monotonic()
        while (time.monotonic() - t_start) < max(6.0, float(cold_start_timeout_s)):
            await asyncio.sleep(1.5)
            snap = await adb.capture_display_screenshot(
                "desktop", serial=ser, display_id=disp_id, max_cache_age_s=0.0, bypass_lock=True
            )
            auth_r = await _delicate_check_teams_auth(
                ser, disp_id, snap, actions, teams_pin=teams_pin, auth_budget=auth_budget
            )
            if not auth_r.get("ok"):
                return {
                    "status": "blocked_lockout_guard",
                    "success": False,
                    "lockout_protected": True,
                    "serial": ser,
                    "display_id": disp_id,
                    "message": auth_r.get("reason") or "Teams cold-start auth halted",
                    "actions": actions,
                }
            snap = auth_r.get("snap_bytes")
            img = cv2.imdecode(np.frombuffer(snap, np.uint8), cv2.IMREAD_COLOR) if snap else None
            if img is None:
                continue
            rows = await asyncio.to_thread(uia._ocr_desktop_rows, img)
            fscan = await asyncio.to_thread(uia.scan_folder_markdown_files_cv, img)
            ctx = detect_teams_screen_context(rows, img.shape[:2], fscan)
            if ctx["screen_context"] in ("onedrive_folder", "markdown_editor", "teams_comms_home", "teams_more_sheet"):
                break

        await adb.maximize_floating_markdown_window(serial=ser, display_id=disp_id)
        snap = await adb.capture_display_screenshot(
            "desktop", serial=ser, display_id=disp_id, max_cache_age_s=0.0, bypass_lock=True
        )
        if snap:
            img = cv2.imdecode(np.frombuffer(snap, np.uint8), cv2.IMREAD_COLOR)
            if img is not None:
                rows = await asyncio.to_thread(uia._ocr_desktop_rows, img)
                fscan = await asyncio.to_thread(uia.scan_folder_markdown_files_cv, img)
                ctx = detect_teams_screen_context(rows, img.shape[:2], fscan)

    if img is None:
        return {
            "status": "error",
            "success": False,
            "serial": ser,
            "display_id": disp_id,
            "message": "Unable to capture desktop display screenshot after launching Teams.",
            "actions": actions,
        }

    # 5. If inside an open Markdown editor, exit cleanly back to OneDrive folder list
    if ctx["screen_context"] == "markdown_editor":
        ex_r = await uia.exit_markdown_to_folder_list(serial=ser, display_id=disp_id)
        actions.extend(ex_r.get("actions", []))
        snap = await adb.capture_display_screenshot(
            "desktop", serial=ser, display_id=disp_id, max_cache_age_s=0.0, bypass_lock=True
        )
        if snap:
            img = cv2.imdecode(np.frombuffer(snap, np.uint8), cv2.IMREAD_COLOR)
            if img is not None:
                rows = await asyncio.to_thread(uia._ocr_desktop_rows, img)
                fscan = await asyncio.to_thread(uia.scan_folder_markdown_files_cv, img)
                ctx = detect_teams_screen_context(rows, img.shape[:2], fscan)

    # 6. STRICT NAV-RAIL-ONLY ENTRY INTO ONEDRIVE (NEVER touch Chat/Activity/Teams content!)
    if not ctx.get("in_onedrive"):
        hi, wi = img.shape[:2]
        in_more = bool(ctx.get("in_more_sheet"))

        od_row = _find_nav_rail_row(rows, "OneDrive", wi, hi, allow_more_sheet=in_more)
        if od_row is None and not in_more:
            more_row = _find_nav_rail_row(rows, "More", wi, hi, allow_more_sheet=False)
            if more_row is not None:
                mx, my = int(more_row["tap_coords"][0]), int(more_row["tap_coords"][1])
                assert_tap_is_onedrive_safe(
                    target_label="More",
                    matched_text=str(more_row.get("norm_text") or "More"),
                    tap_xy=[mx, my],
                    img_shape=(hi, wi),
                    in_onedrive_context=False,
                    in_more_sheet=False,
                )
                await adb.direct_hid_to_display(ser, target_mode="desktop", ext_display_id=disp_id, focus_coords=[mx, my])
                await adb.run_adb_shell(f"input {disp_pfx}tap {mx} {my}", ser, timeout=2.5)
                actions.append(f"[ONEDRIVE-ONLY] Tapped Teams nav-rail 'More' at ({mx}, {my}) to reveal OneDrive")
                await asyncio.sleep(1.3)
                snap = await adb.capture_display_screenshot(
                    "desktop", serial=ser, display_id=disp_id, max_cache_age_s=0.0, bypass_lock=True
                )
                auth_r = await _delicate_check_teams_auth(
                    ser, disp_id, snap, actions, teams_pin=teams_pin, auth_budget=auth_budget
                )
                if not auth_r.get("ok"):
                    return {
                        "status": "blocked_lockout_guard",
                        "success": False,
                        "lockout_protected": True,
                        "message": auth_r.get("reason"),
                        "actions": actions,
                    }
                snap = auth_r.get("snap_bytes")
                img = cv2.imdecode(np.frombuffer(snap, np.uint8), cv2.IMREAD_COLOR) if snap else img
                hi, wi = img.shape[:2]
                rows = await asyncio.to_thread(uia._ocr_desktop_rows, img)
                fscan = await asyncio.to_thread(uia.scan_folder_markdown_files_cv, img)
                ctx = detect_teams_screen_context(rows, (hi, wi), fscan)
                in_more = True
                od_row = _find_nav_rail_row(rows, "OneDrive", wi, hi, allow_more_sheet=True)

        if od_row is None:
            return {
                "status": "onedrive_nav_not_found",
                "success": False,
                "serial": ser,
                "display_id": disp_id,
                "screen_context": ctx["screen_context"],
                "message": (
                    "Stopped safely: could not locate 'OneDrive' in Teams navigation rail/bar or 'More' sheet. "
                    "Refused to tap or scroll Teams communication content area."
                ),
                "actions": actions,
            }

        ox, oy = int(od_row["tap_coords"][0]), int(od_row["tap_coords"][1])
        assert_tap_is_onedrive_safe(
            target_label="OneDrive",
            matched_text=str(od_row.get("norm_text") or "OneDrive"),
            tap_xy=[ox, oy],
            img_shape=(hi, wi),
            in_onedrive_context=False,
            in_more_sheet=in_more,
        )
        await adb.direct_hid_to_display(ser, target_mode="desktop", ext_display_id=disp_id, focus_coords=[ox, oy])
        await adb.run_adb_shell(f"input {disp_pfx}tap {ox} {oy}", ser, timeout=2.5)
        actions.append(f"[ONEDRIVE-ONLY] Selected 'OneDrive' at ({ox}, {oy}) on desktop display #{disp_id}")
        await asyncio.sleep(1.8)

        snap = await adb.capture_display_screenshot(
            "desktop", serial=ser, display_id=disp_id, max_cache_age_s=0.0, bypass_lock=True
        )
        auth_r = await _delicate_check_teams_auth(
            ser, disp_id, snap, actions, teams_pin=teams_pin, auth_budget=auth_budget
        )
        if not auth_r.get("ok"):
            return {
                "status": "blocked_lockout_guard",
                "success": False,
                "lockout_protected": True,
                "message": auth_r.get("reason"),
                "actions": actions,
            }
        snap = auth_r.get("snap_bytes")
        img = cv2.imdecode(np.frombuffer(snap, np.uint8), cv2.IMREAD_COLOR) if snap else img
        rows = await asyncio.to_thread(uia._ocr_desktop_rows, img)
        fscan = await asyncio.to_thread(uia.scan_folder_markdown_files_cv, img)
        ctx = detect_teams_screen_context(rows, img.shape[:2], fscan)
        if not ctx.get("in_onedrive"):
            return {
                "status": "onedrive_entry_unconfirmed",
                "success": False,
                "serial": ser,
                "display_id": disp_id,
                "screen_context": ctx["screen_context"],
                "message": "Stopped safely: tapped OneDrive, but screen did not confirm OneDrive workspace.",
                "actions": actions,
            }

    # 7. Confirmed strictly inside OneDrive! Navigate to `Markdowns` root folder.
    async def _refresh_state() -> Tuple[Optional[np.ndarray], List[Dict[str, Any]], Dict[str, Any]]:
        sn = await adb.capture_display_screenshot(
            "desktop", serial=ser, display_id=disp_id, max_cache_age_s=0.0, bypass_lock=True
        )
        ar = await _delicate_check_teams_auth(
            ser, disp_id, sn, actions, teams_pin=teams_pin, auth_budget=auth_budget
        )
        if not ar.get("ok"):
            raise RuntimeError(ar.get("reason") or "Teams auth halted")
        sn2 = ar.get("snap_bytes")
        im = cv2.imdecode(np.frombuffer(sn2, np.uint8), cv2.IMREAD_COLOR) if sn2 else None
        if im is None:
            return None, [], {}
        r_ocr = await asyncio.to_thread(uia._ocr_desktop_rows, im)
        fs = await asyncio.to_thread(uia.scan_folder_markdown_files_cv, im)
        return im, r_ocr, fs

    in_markdowns = False
    for _step in range(6):
        hdr_key = _compact_key(fscan.get("folder_name") or "")
        # Already inside `Markdowns`?
        if hdr_key == "markdowns":
            in_markdowns = True
            break
        # Check if sibling categories (`ficus-platform` or `Internal open source`) are already listed here
        sub_keys = {_compact_key(sf.get("name") or "") for sf in (fscan.get("subfolders") or [])}
        if "ficusplatform" in sub_keys or "internalopensource" in sub_keys:
            in_markdowns = True
            break

        # Is `Markdowns` directly visible to tap?
        md_tap = await uia._find_and_tap_text_on_desktop(
            serial=ser,
            disp_id=disp_id,
            target_label="Markdowns",
            actions=actions,
            exclude_header_band=True,
            max_scrolls=2,
            enforce_onedrive_only=True,
        )
        if md_tap.get("found"):
            try:
                img, rows, fscan = await _refresh_state()
            except RuntimeError as auth_e:
                return {"status": "blocked_lockout_guard", "success": False, "lockout_protected": True, "message": str(auth_e), "actions": actions}
            in_markdowns = True
            break

        # On OneDrive home ('Recent' / 'My files'), switch to 'My files' tab first!
        if hdr_key in ("", "onedrive", "recent", "home", "shared"):
            mf_tap = await uia._find_and_tap_text_on_desktop(
                serial=ser,
                disp_id=disp_id,
                target_label="My files",
                actions=actions,
                exclude_header_band=False,
                max_scrolls=0,
                enforce_onedrive_only=True,
            )
            if mf_tap.get("found"):
                try:
                    img, rows, fscan = await _refresh_state()
                except RuntimeError as auth_e:
                    return {"status": "blocked_lockout_guard", "success": False, "lockout_protected": True, "message": str(auth_e), "actions": actions}
                continue

        # Otherwise we are inside a deeper OneDrive folder (e.g., CommonUI_develop or ficus-platform) -> step UP!
        up_r = await uia.navigate_up_one_teams_folder(serial=ser, display_id=disp_id, actions=actions)
        if not up_r.get("moved_up"):
            break
        try:
            img, rows, fscan = await _refresh_state()
        except RuntimeError as auth_e:
            return {"status": "blocked_lockout_guard", "success": False, "lockout_protected": True, "message": str(auth_e), "actions": actions}

    return {
        "status": "success" if in_markdowns else "markdowns_not_reached",
        "success": in_markdowns,
        "lockout_protected": False,
        "serial": ser,
        "display_id": disp_id,
        "cold_started": need_launch,
        "in_onedrive": True,
        "current_folder": fscan.get("folder_name") or ("Markdowns" if in_markdowns else ""),
        "folder_scan": fscan,
        "actions": actions,
    }


# =============================================================================
# 3. FULL MULTI-ROOT SCANNER (`ficus-platform` + `Internal open source`)
# =============================================================================

async def _collect_all_subfolders_in_current_onedrive_folder(
    serial: str,
    disp_id: int,
    actions: List[str],
    *,
    max_scrolls: int = 6,
) -> List[Dict[str, Any]]:
    """
    Scrolls an open OneDrive directory completely top -> bottom -> top to collect EVERY
    child folder without missing off-screen entries (e.g. `AstroUI`, `CommonUI_develop`,
    `DIXUI_impact`, `InsuranceApp`, `MockInsuranceProviderAdapter_develop`, `Analyzer`,
    `Matrix`, `Enigma`). Filters out any forbidden Teams comm labels defensively.
    """
    from services import adb_service as adb
    from services import ui_automator_service as uia

    disp_pfx = f"-d {disp_id} " if (disp_id and disp_id > 0) else ""
    discovered: Dict[str, Dict[str, Any]] = {}

    def _absorb(sc: Dict[str, Any]) -> Tuple[str, ...]:
        cur_keys: List[str] = []
        for sf in sc.get("subfolders") or []:
            nm = str(sf.get("name") or "").strip()
            if not nm or is_forbidden_teams_comm_label(nm):
                continue
            mk = _compact_key(nm)
            if not mk:
                continue
            cur_keys.append(mk)
            if mk not in discovered or int(sf.get("items_count") or 0) > int(discovered[mk].get("items_count") or 0):
                discovered[mk] = {
                    "name": nm,
                    "match_key": mk,
                    "items_count": int(sf.get("items_count") or 0),
                    "modified_label": str(sf.get("modified_label") or ""),
                    "tap_coords": sf.get("tap_coords"),
                }
        return tuple(sorted(cur_keys))

    _, img0 = await uia._capture_decoded_frame(serial, disp_id, actions, ensure_auth=True)
    if img0 is None:
        return []
    sc0 = await asyncio.to_thread(uia.scan_folder_markdown_files_cv, img0)
    prev_sig = _absorb(sc0)

    # Scroll DOWN until list stabilizes
    stalls = 0
    scrolled_down = 0
    for _ in range(max_scrolls):
        await adb.run_adb_shell(f"input {disp_pfx}swipe 600 780 600 300 280 >/dev/null 2>&1", serial, timeout=2.5)
        scrolled_down += 1
        await asyncio.sleep(0.75)
        _, im = await uia._capture_decoded_frame(serial, disp_id, actions, ensure_auth=True)
        if im is None:
            break
        sc = await asyncio.to_thread(uia.scan_folder_markdown_files_cv, im)
        sig = _absorb(sc)
        if sig == prev_sig:
            stalls += 1
            if stalls >= 2:
                break
        else:
            stalls = 0
            prev_sig = sig

    # Scroll back UP to top so subsequent taps start from the top of the directory
    for i in range(scrolled_down + 2):
        await adb.run_adb_shell(f"input {disp_pfx}swipe 600 300 600 820 260 >/dev/null 2>&1", serial, timeout=2.5)
        await asyncio.sleep(0.65)
        _, im = await uia._capture_decoded_frame(serial, disp_id, actions, ensure_auth=False)
        if im is None:
            break
        sc = await asyncio.to_thread(uia.scan_folder_markdown_files_cv, im)
        before_cnt = len(discovered)
        _absorb(sc)
        if len(discovered) == before_cnt and i >= scrolled_down:
            break

    return list(discovered.values())


async def _inspect_bundle_folder_recursive(
    *,
    serial: str,
    disp_id: int,
    category_folder: str,
    bundle_folder: str,
    subfolder: str,
    depth: int,
    max_depth: int,
    actions: List[str],
    results: List[Dict[str, Any]],
) -> None:
    """
    Assumes Teams OneDrive is currently inside `bundle_folder` (or nested `subfolder`).
    Scans all `*_map.md` and `*_part*.md` files here, persists snapshot in SQLite, and
    descends into nested bundle/tech-stack subfolders up to `max_depth`, climbing back UP cleanly.
    """
    from services import ui_automator_service as uia

    _, img = await uia._capture_decoded_frame(serial, disp_id, actions, ensure_auth=True)
    if img is None:
        return
    sc0 = await asyncio.to_thread(uia.scan_folder_markdown_files_cv, img)
    sc_full = await uia._scan_all_markdown_files_in_current_folder(serial, disp_id, sc0, actions=actions)

    map_files = list(sc_full.get("map_files") or ([sc_full["map_file"]] if sc_full.get("map_file") else []))
    part_files = list(sc_full.get("predetermined_parts") or sc_full.get("part_files") or [])
    child_subfolders = [
        sf for sf in (sc_full.get("subfolders") or [])
        if sf.get("name") and not is_forbidden_teams_comm_label(str(sf.get("name")))
    ]

    if map_files or part_files or not child_subfolders:
        primary_map = map_files[0] if map_files else {}
        map_fn = str(primary_map.get("file_name") or "").strip()
        map_kb = float(primary_map.get("part_size_kb") or 0.0)
        map_bytes = int(primary_map.get("part_size_bytes") or (round(map_kb * 1024.0) if map_kb > 0 else 0))
        map_mod = str(primary_map.get("modified_label") or "").strip()
        map_fp = db.compute_onedrive_map_fingerprint(map_fn, map_kb, map_mod) if map_fn else ""

        compact_files = [
            {
                "file_name": str(f.get("file_name") or ""),
                "is_map_file": bool(f.get("is_map_file")),
                "part_number": f.get("part_number"),
                "part_size_kb": float(f.get("part_size_kb") or 0.0),
                "part_size_bytes": int(f.get("part_size_bytes") or 0),
                "modified_label": str(f.get("modified_label") or ""),
            }
            for f in (map_files + part_files)
            if f.get("file_name")
        ]

        entry = {
            "snapshot_key": db.make_onedrive_sync_snapshot_key(category_folder, bundle_folder, subfolder),
            "category_folder": category_folder,
            "bundle_folder": bundle_folder,
            "subfolder": subfolder,
            "effective_bundle_name": subfolder or bundle_folder,
            "map_file_name": map_fn,
            "map_size_kb": map_kb,
            "map_size_bytes": map_bytes,
            "map_modified_label": map_mod,
            "map_fingerprint": map_fp,
            "part_count": len(part_files),
            "files": compact_files,
            "subfolders": [str(sf.get("name")) for sf in child_subfolders],
        }
        results.append(entry)

    # Descend into nested container / tech-stack subfolders (e.g. `Analyzer -> analyzer-port-changes_*`)
    if depth < max_depth and child_subfolders:
        for sf in child_subfolders:
            sf_name = str(sf.get("name") or "").strip()
            if not sf_name:
                continue
            tap_r = await uia._find_and_tap_text_on_desktop(
                serial=serial,
                disp_id=disp_id,
                target_label=sf_name,
                actions=actions,
                exclude_header_band=True,
                max_scrolls=2,
                enforce_onedrive_only=True,
            )
            if not tap_r.get("found"):
                continue
            actions.append(f"[SCAN] Descended into '{category_folder}/{bundle_folder}/{sf_name}'")
            await _inspect_bundle_folder_recursive(
                serial=serial,
                disp_id=disp_id,
                category_folder=category_folder,
                bundle_folder=bundle_folder,
                subfolder=sf_name if not subfolder else f"{subfolder}/{sf_name}",
                depth=depth + 1,
                max_depth=max_depth,
                actions=actions,
                results=results,
            )
            await uia.navigate_up_one_teams_folder(serial=serial, display_id=disp_id, actions=actions)


async def scan_onedrive_markdowns_roots(
    *,
    serial: Optional[str] = None,
    display_id: Optional[int] = None,
    categories: Optional[List[str]] = None,
    target_bundles: Optional[List[str]] = None,
    phone_pin: str = PHONE_UNLOCK_PIN_DEFAULT,
    teams_pin: str = TEAMS_PASSCODE_PIN_DEFAULT,
    force_cold_start: bool = False,
    persist_snapshots: bool = True,
) -> Dict[str, Any]:
    """
    Full end-to-end Cold-Start -> OneDrive -> Markdowns -> {ficus-platform, Internal open source}
    discovery scanner, followed immediately by `_map.md`-first change detection against SQLite!
    """
    from services import adb_service as adb
    from services import ui_automator_service as uia

    eff_categories = list(categories or DEFAULT_ONEDRIVE_SYNC_CATEGORIES)
    target_keys = {_compact_key(b) for b in (target_bundles or []) if str(b or "").strip()}

    entry_res = await cold_start_teams_to_onedrive_markdowns(
        serial=serial,
        display_id=display_id,
        phone_pin=phone_pin,
        teams_pin=teams_pin,
        force_cold_start=force_cold_start,
    )
    actions = list(entry_res.get("actions") or [])
    if not entry_res.get("success"):
        return {
            "status": entry_res.get("status") or "error",
            "success": False,
            "lockout_protected": bool(entry_res.get("lockout_protected")),
            "message": entry_res.get("message") or "Could not reach OneDrive -> Markdowns",
            "cold_start": entry_res,
            "discovered_bundles": [],
            "sync_plan": None,
            "actions": actions,
        }

    ser = entry_res["serial"]
    disp_id = entry_res["display_id"]
    discovered_bundles: List[Dict[str, Any]] = []
    scanned_categories: List[Dict[str, Any]] = []

    # Load previous snapshots BEFORE overwriting so `_map.md` change detection compares old vs new!
    previous_snapshots = {
        str(s.get("snapshot_key") or ""): s
        for s in db.get_onedrive_sync_snapshots()
    }

    for cat_name in eff_categories:
        if adb.get_teams_pin_lockout_guard().get("locked"):
            actions.append("[AUTH GUARD] Lockout guard active — stopping multi-root scan immediately.")
            break

        tap_cat = await uia._find_and_tap_text_on_desktop(
            serial=ser,
            disp_id=disp_id,
            target_label=cat_name,
            actions=actions,
            exclude_header_band=True,
            max_scrolls=2,
            enforce_onedrive_only=True,
        )
        if not tap_cat.get("found"):
            scanned_categories.append({
                "category_folder": cat_name,
                "found": False,
                "folders_discovered": 0,
            })
            actions.append(f"[SCAN] Category '{cat_name}' not visible under Markdowns — skipping")
            continue

        cat_subfolders = await _collect_all_subfolders_in_current_onedrive_folder(
            ser, disp_id, actions
        )
        cat_count = 0
        for sf in cat_subfolders:
            b_name = str(sf.get("name") or "").strip()
            b_key = _compact_key(b_name)
            if target_keys and b_key not in target_keys and not any(tk in b_key or b_key in tk for tk in target_keys):
                continue
            if adb.get_teams_pin_lockout_guard().get("locked"):
                break

            tap_b = await uia._find_and_tap_text_on_desktop(
                serial=ser,
                disp_id=disp_id,
                target_label=b_name,
                actions=actions,
                exclude_header_band=True,
                max_scrolls=4,
                enforce_onedrive_only=True,
            )
            if not tap_b.get("found"):
                continue

            before_len = len(discovered_bundles)
            await _inspect_bundle_folder_recursive(
                serial=ser,
                disp_id=disp_id,
                category_folder=cat_name,
                bundle_folder=b_name,
                subfolder="",
                depth=0,
                max_depth=2,
                actions=actions,
                results=discovered_bundles,
            )
            cat_count += max(1, len(discovered_bundles) - before_len)
            await uia.navigate_up_one_teams_folder(serial=ser, display_id=disp_id, actions=actions)

        scanned_categories.append({
            "category_folder": cat_name,
            "found": True,
            "folders_discovered": len(cat_subfolders),
            "bundles_inspected": cat_count,
            "folder_names": [sf["name"] for sf in cat_subfolders],
        })
        # Step back UP to `Markdowns` for the next category
        await uia.navigate_up_one_teams_folder(serial=ser, display_id=disp_id, actions=actions)

    # Compute `_map.md`-first sync plan comparing against previous snapshots + DB verification matrix!
    sync_plan = compute_onedrive_sync_plan(
        discovered_bundles=discovered_bundles,
        previous_snapshots=previous_snapshots,
    )

    if persist_snapshots:
        status_by_key = {
            str(it.get("snapshot_key") or ""): str(it.get("sync_status") or "discovered")
            for it in (sync_plan.get("bundles") or [])
        }
        for entry in discovered_bundles:
            skey = str(entry.get("snapshot_key") or "")
            db.upsert_onedrive_sync_snapshot(
                category_folder=entry["category_folder"],
                bundle_folder=entry["bundle_folder"],
                subfolder=entry.get("subfolder") or "",
                map_file_name=entry.get("map_file_name") or "",
                map_size_kb=float(entry.get("map_size_kb") or 0.0),
                map_size_bytes=int(entry.get("map_size_bytes") or 0),
                map_modified_label=entry.get("map_modified_label") or "",
                map_fingerprint=entry.get("map_fingerprint") or "",
                part_count=int(entry.get("part_count") or 0),
                files=entry.get("files") or [],
                sync_status=status_by_key.get(skey, "discovered"),
                mark_synced=(status_by_key.get(skey) == "UP_TO_DATE_SKIP"),
            )

    return {
        "status": "success",
        "success": True,
        "lockout_protected": bool(adb.get_teams_pin_lockout_guard().get("locked")),
        "serial": ser,
        "display_id": disp_id,
        "scanned_at": datetime.now().isoformat(),
        "scanned_categories": scanned_categories,
        "discovered_bundles": discovered_bundles,
        "sync_plan": sync_plan,
        "actions": actions,
    }


# =============================================================================
# 4. `_map.md`-FIRST CHANGE DETECTION & ZERO-RE-SCAN FILE RECONCILIATION
# =============================================================================

def _normalize_rel_path(path_str: str) -> str:
    p = str(path_str or "").strip().replace("\\", "/")
    p = re.sub(r"^\./+", "", p)
    p = re.sub(r"/+", "/", p)
    return p.strip("/")


def _bundle_names_match(a: str, b: str) -> bool:
    ka = _compact_key(a)
    kb = _compact_key(b)
    if not ka or not kb:
        return False
    if ka == kb:
        return True
    # Match core prefix stripping timestamp / branch suffixes (e.g., `DIXUI_Impact` <-> `DIXUI_impact`)
    suf_re = re.compile(
        r"(?:[_\-\s]+(?:\d{2}[-_]\d{2}[-_]\d{2}(?:[-_]\d{1,2}[-_]\d{2}(?:am|pm)?)?|develop|impact|main|master))+$",
        re.IGNORECASE,
    )
    ca = _compact_key(suf_re.sub("", str(a or "")))
    cb = _compact_key(suf_re.sub("", str(b or "")))
    if ca and cb and len(ca) >= 4 and len(cb) >= 4:
        return ca == cb or ca in kb or cb in ka
    return False


def evaluate_bundle_sync_status(
    *,
    discovered_entry: Dict[str, Any],
    previous_snapshot: Optional[Dict[str, Any]],
    db_bundle_summary: Optional[Dict[str, Any]],
    has_hydrated_map: bool = False,
) -> Dict[str, Any]:
    """
    Determines the exact sync action for a single OneDrive bundle strictly from `_map.md`
    metadata + SQLite verification state so already-100%-reproduced bundles/files are NEVER
    re-scanned unnecessarily.
    """
    cat = str(discovered_entry.get("category_folder") or "")
    bnd = str(discovered_entry.get("bundle_folder") or "")
    sub = str(discovered_entry.get("subfolder") or "")
    eff_name = str(discovered_entry.get("effective_bundle_name") or sub or bnd)
    skey = str(discovered_entry.get("snapshot_key") or db.make_onedrive_sync_snapshot_key(cat, bnd, sub))

    map_fn = str(discovered_entry.get("map_file_name") or "").strip()
    map_kb = round(float(discovered_entry.get("map_size_kb") or 0.0), 2)
    map_mod = str(discovered_entry.get("map_modified_label") or "").strip()
    part_count = int(discovered_entry.get("part_count") or 0)
    cur_fp = str(discovered_entry.get("map_fingerprint") or "").strip() or (
        db.compute_onedrive_map_fingerprint(map_fn, map_kb, map_mod) if map_fn else ""
    )

    if not map_fn and part_count <= 0:
        return {
            "snapshot_key": skey,
            "category_folder": cat,
            "bundle_folder": bnd,
            "subfolder": sub,
            "effective_bundle_name": eff_name,
            "sync_status": "EMPTY_OR_NO_MAP",
            "needs_map_capture": False,
            "needs_part_capture": False,
            "skip_map_capture": True,
            "skip_all_parts": True,
            "reason": "Folder currently has no `_map.md` or `.md` part files on OneDrive.",
            "map_file_name": map_fn,
            "map_size_kb": map_kb,
            "map_modified_label": map_mod,
            "map_fingerprint": cur_fp,
            "onedrive_part_count": part_count,
        }

    # Check whether `_map.md` changed relative to previous snapshot
    prev_fp = str((previous_snapshot or {}).get("map_fingerprint") or "").strip()
    prev_kb = round(float((previous_snapshot or {}).get("map_size_kb") or 0.0), 2)
    prev_mod = str((previous_snapshot or {}).get("map_modified_label") or "").strip()
    prev_fn = str((previous_snapshot or {}).get("map_file_name") or "").strip()
    prev_parts = int((previous_snapshot or {}).get("part_count") or 0)

    map_changed_reasons: List[str] = []
    if previous_snapshot and prev_fp and cur_fp and cur_fp != prev_fp:
        if prev_fn and map_fn and prev_fn.lower() != map_fn.lower():
            map_changed_reasons.append(f"map filename changed ({prev_fn} -> {map_fn})")
        if prev_kb > 0 and map_kb > 0 and abs(map_kb - prev_kb) >= 0.05:
            map_changed_reasons.append(f"map size changed ({prev_kb} KB -> {map_kb} KB)")
        if prev_mod and map_mod and prev_mod.lower() != map_mod.lower():
            map_changed_reasons.append(f"map modified timestamp changed ('{prev_mod}' -> '{map_mod}')")
        if not map_changed_reasons:
            map_changed_reasons.append("map fingerprint changed")

    # No existing DB project for this bundle -> NEW_BUNDLE!
    if not db_bundle_summary:
        return {
            "snapshot_key": skey,
            "category_folder": cat,
            "bundle_folder": bnd,
            "subfolder": sub,
            "effective_bundle_name": eff_name,
            "sync_status": "NEW_BUNDLE",
            "needs_map_capture": bool(map_fn),
            "needs_part_capture": True,
            "skip_map_capture": not bool(map_fn),
            "skip_all_parts": False,
            "reason": (
                f"New bundle '{eff_name}' discovered under '{cat}' "
                f"(map='{map_fn or 'none'}', {part_count} part(s)) — capture `_map.md` first then parts."
            ),
            "map_file_name": map_fn,
            "map_size_kb": map_kb,
            "map_modified_label": map_mod,
            "map_fingerprint": cur_fp,
            "onedrive_part_count": part_count,
            "db_captured_parts": 0,
            "db_verified_100pct_parts": 0,
            "db_total_parts": 0,
            "db_matched_files": 0,
            "db_total_files": 0,
        }

    db_total_parts = int(db_bundle_summary.get("total_parts") or len(db_bundle_summary.get("parts") or []) or 0)
    db_cap_parts = int(db_bundle_summary.get("captured_parts") or 0)
    db_ver_parts = int(db_bundle_summary.get("verified_100pct_parts") or 0)
    db_total_files = int(db_bundle_summary.get("total_files") or 0)
    db_matched_files = int(db_bundle_summary.get("matched_files") or 0)

    if part_count > 0 and db_total_parts > 0 and part_count > db_total_parts:
        map_changed_reasons.append(f"OneDrive part count increased ({db_total_parts} -> {part_count})")
    elif previous_snapshot and prev_parts > 0 and part_count > prev_parts:
        map_changed_reasons.append(f"OneDrive part count increased since last scan ({prev_parts} -> {part_count})")

    # Case A: `_map.md` changed -> re-capture ONLY `_map.md`, diff `_map.json`, skip 100% reproduced files!
    if map_changed_reasons:
        return {
            "snapshot_key": skey,
            "category_folder": cat,
            "bundle_folder": bnd,
            "subfolder": sub,
            "effective_bundle_name": eff_name,
            "sync_status": "MAP_CHANGED_SYNC",
            "needs_map_capture": True,
            "needs_part_capture": True,
            "skip_map_capture": False,
            "skip_all_parts": False,
            "diff_against_reproduced_files": True,
            "change_reasons": map_changed_reasons,
            "reason": (
                f"`_map.md` changed for '{eff_name}' ({'; '.join(map_changed_reasons)}) — "
                f"re-capture ONLY `_map.md`, diff `_map.json`, carry forward {db_matched_files} already-100%-reproduced file(s), "
                f"and scan ONLY modified/new parts."
            ),
            "map_file_name": map_fn,
            "map_size_kb": map_kb,
            "map_modified_label": map_mod,
            "map_fingerprint": cur_fp,
            "onedrive_part_count": part_count,
            "db_bundle_id": db_bundle_summary.get("bundle_id"),
            "db_captured_parts": db_cap_parts,
            "db_verified_100pct_parts": db_ver_parts,
            "db_total_parts": db_total_parts,
            "db_matched_files": db_matched_files,
            "db_total_files": db_total_files,
        }

    # Case B: `_map.md` unchanged AND 100% captured + 100% OCR-verified -> UP_TO_DATE_SKIP!
    all_parts_done = bool(
        db_total_parts > 0
        and db_cap_parts >= db_total_parts
        and db_ver_parts >= db_total_parts
        and (db_total_files <= 0 or db_matched_files >= db_total_files)
    )
    if all_parts_done:
        return {
            "snapshot_key": skey,
            "category_folder": cat,
            "bundle_folder": bnd,
            "subfolder": sub,
            "effective_bundle_name": eff_name,
            "sync_status": "UP_TO_DATE_SKIP",
            "needs_map_capture": False,
            "needs_part_capture": False,
            "skip_map_capture": True,
            "skip_all_parts": True,
            "reason": (
                f"'{eff_name}' is 100% captured ({db_cap_parts}/{db_total_parts} parts) and 100% OCR-verified "
                f"({db_matched_files}/{db_total_files} files) with unchanged `_map.md` — SKIP completely."
            ),
            "map_file_name": map_fn,
            "map_size_kb": map_kb,
            "map_modified_label": map_mod,
            "map_fingerprint": cur_fp,
            "onedrive_part_count": part_count,
            "db_bundle_id": db_bundle_summary.get("bundle_id"),
            "db_captured_parts": db_cap_parts,
            "db_verified_100pct_parts": db_ver_parts,
            "db_total_parts": db_total_parts,
            "db_matched_files": db_matched_files,
            "db_total_files": db_total_files,
        }

    # Case C: `_map.md` unchanged, bundle exists in DB, some parts/files still incomplete -> RESUME_INCOMPLETE!
    incomplete_parts = [
        {
            "part_number": int(pt.get("part_number") or 0),
            "part_file_name": str(pt.get("part_file_name") or ""),
            "project_id": str(pt.get("project_id") or ""),
            "capture_complete": bool(pt.get("capture_complete")),
            "ocr_verified_100pct": bool(pt.get("ocr_verified_100pct")),
            "next_action": str(pt.get("next_action") or ""),
        }
        for pt in (db_bundle_summary.get("parts") or [])
        if not pt.get("ocr_verified_100pct")
    ]
    needs_map = bool(map_fn and not has_hydrated_map and db_total_files <= 0)
    return {
        "snapshot_key": skey,
        "category_folder": cat,
        "bundle_folder": bnd,
        "subfolder": sub,
        "effective_bundle_name": eff_name,
        "sync_status": "RESUME_INCOMPLETE",
        "needs_map_capture": needs_map,
        "needs_part_capture": any(not p["capture_complete"] for p in incomplete_parts),
        "skip_map_capture": not needs_map,
        "skip_all_parts": False,
        "incomplete_parts": incomplete_parts,
        "reason": (
            f"`_map.md` unchanged & parsed for '{eff_name}' — skipping `_map.md` capture and resuming "
            f"{len(incomplete_parts)} incomplete part(s) ({db_matched_files}/{db_total_files} files already 100% matched)."
        ),
        "map_file_name": map_fn,
        "map_size_kb": map_kb,
        "map_modified_label": map_mod,
        "map_fingerprint": cur_fp,
        "onedrive_part_count": part_count,
        "db_bundle_id": db_bundle_summary.get("bundle_id"),
        "db_captured_parts": db_cap_parts,
        "db_verified_100pct_parts": db_ver_parts,
        "db_total_parts": db_total_parts,
        "db_matched_files": db_matched_files,
        "db_total_files": db_total_files,
    }


def compute_onedrive_sync_plan(
    *,
    discovered_bundles: Optional[List[Dict[str, Any]]] = None,
    previous_snapshots: Optional[Dict[str, Dict[str, Any]]] = None,
    category_filter: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Produces a complete `_map.md`-first sync plan across all discovered (or previously
    persisted) OneDrive folders in `ficus-platform` and `Internal open source`.
    """
    from services.autonomous_bundle_orchestrator import compute_all_bundles_verification_matrix

    matrix = compute_all_bundles_verification_matrix()
    db_bundles = list(matrix.get("bundles") or [])

    if discovered_bundles is None:
        snaps = db.get_onedrive_sync_snapshots(category_folder=category_filter)
        entries = [
            {
                "snapshot_key": s["snapshot_key"],
                "category_folder": s["category_folder"],
                "bundle_folder": s["bundle_folder"],
                "subfolder": s.get("subfolder") or "",
                "effective_bundle_name": s.get("subfolder") or s["bundle_folder"],
                "map_file_name": s.get("map_file_name") or "",
                "map_size_kb": float(s.get("map_size_kb") or 0.0),
                "map_size_bytes": int(s.get("map_size_bytes") or 0),
                "map_modified_label": s.get("map_modified_label") or "",
                "map_fingerprint": s.get("map_fingerprint") or "",
                "part_count": int(s.get("part_count") or 0),
                "files": s.get("files") or [],
            }
            for s in snaps
        ]
        prev_map = {s["snapshot_key"]: s for s in snaps}
    else:
        entries = list(discovered_bundles)
        prev_map = (
            dict(previous_snapshots)
            if previous_snapshots is not None
            else {s["snapshot_key"]: s for s in db.get_onedrive_sync_snapshots()}
        )

    plan_items: List[Dict[str, Any]] = []
    counts = {
        "UP_TO_DATE_SKIP": 0,
        "NEW_BUNDLE": 0,
        "MAP_CHANGED_SYNC": 0,
        "RESUME_INCOMPLETE": 0,
        "EMPTY_OR_NO_MAP": 0,
    }

    for entry in entries:
        eff_name = str(entry.get("effective_bundle_name") or entry.get("subfolder") or entry.get("bundle_folder") or "")
        map_stem = re.sub(r"_map\.(?:markdown|md)$", "", str(entry.get("map_file_name") or ""), flags=re.IGNORECASE)
        matched_db = None
        for b in db_bundles:
            b_nm = str(b.get("bundle_name") or "")
            b_id = str(b.get("bundle_id") or "")
            if (
                _bundle_names_match(eff_name, b_nm)
                or _bundle_names_match(eff_name, b_id)
                or (map_stem and (_bundle_names_match(map_stem, b_nm) or _bundle_names_match(map_stem, b_id)))
            ):
                matched_db = b
                break

        has_hydrated_map = bool(matched_db and int(matched_db.get("total_files") or 0) > 0)
        skey = str(
            entry.get("snapshot_key")
            or db.make_onedrive_sync_snapshot_key(
                entry.get("category_folder") or "",
                entry.get("bundle_folder") or "",
                entry.get("subfolder") or "",
            )
        )
        ev = evaluate_bundle_sync_status(
            discovered_entry=entry,
            previous_snapshot=prev_map.get(skey),
            db_bundle_summary=matched_db,
            has_hydrated_map=has_hydrated_map,
        )
        st = str(ev.get("sync_status") or "EMPTY_OR_NO_MAP")
        counts[st] = counts.get(st, 0) + 1
        plan_items.append(ev)

    return {
        "computed_at": datetime.now().isoformat(),
        "categories": sorted({str(i.get("category_folder") or "") for i in plan_items if i.get("category_folder")}),
        "total_discovered": len(plan_items),
        "counts": counts,
        "has_changes_to_sync": bool(
            counts["NEW_BUNDLE"] > 0 or counts["MAP_CHANGED_SYNC"] > 0 or counts["RESUME_INCOMPLETE"] > 0
        ),
        "bundles": plan_items,
    }


def diff_map_json_against_reproduced_files(
    new_map_files: List[Dict[str, Any]],
    existing_reproduced_files: Iterable[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Zero-Re-Scan Core: Compares a newly parsed `_map.json` file list against all files
    already 100% reproduced (from SQLite `codescan_index` with `verification_status == 'matched'`
    and/or `platform_master_files` with `is_100pct_confirmed == 1`).

    Any file whose normalized path AND `(lines, bytes/size, chars)` attributes match an
    already-100%-reproduced file is classified as `unchanged_100pct_skip` and NEVER re-scanned!
    Parts whose files are 100% `unchanged_100pct_skip` are placed in `parts_to_skip`.
    """
    existing_by_path: Dict[str, Dict[str, Any]] = {}
    existing_by_suffix: Dict[str, Dict[str, Any]] = {}

    for ex in existing_reproduced_files or []:
        if not isinstance(ex, dict):
            continue
        raw_p = str(ex.get("normalized_path") or ex.get("path") or "").strip()
        norm_p = _normalize_rel_path(raw_p)
        if not norm_p:
            continue
        is_100pct = bool(
            str(ex.get("verification_status") or ex.get("status") or "").lower() in ("matched", "verified", "ok")
            or bool(ex.get("is_100pct_confirmed"))
            or bool(ex.get("verified_100pct"))
        )
        rec = {
            "normalized_path": norm_p,
            "is_100pct_confirmed": is_100pct,
            "lines": int(ex.get("verified_lines") or ex.get("lines") or ex.get("actual_lines") or 0),
            "bytes": int(ex.get("verified_bytes") or ex.get("bytes") or ex.get("size") or ex.get("actual_bytes") or 0),
            "chars": int(ex.get("verified_chars") or ex.get("chars") or ex.get("actual_chars") or 0),
            "source_project_id": str(ex.get("project_id") or ex.get("source_project_id") or ""),
            "master_file_id": str(ex.get("master_file_id") or ""),
        }
        prev = existing_by_path.get(norm_p)
        if prev is None or (rec["is_100pct_confirmed"] and not prev["is_100pct_confirmed"]):
            existing_by_path[norm_p] = rec
        # Also index without leading top-level repo folder (e.g. `CommonUI/src/x.ts` -> `src/x.ts`)
        if "/" in norm_p:
            sub_p = norm_p.split("/", 1)[1]
            prev_s = existing_by_suffix.get(sub_p)
            if prev_s is None or (rec["is_100pct_confirmed"] and not prev_s["is_100pct_confirmed"]):
                existing_by_suffix[sub_p] = rec

    file_decisions: List[Dict[str, Any]] = []
    part_buckets: Dict[int, List[str]] = {}
    unchanged_count = 0
    modified_count = 0
    new_count = 0
    incomplete_count = 0
    lines_saved = 0
    bytes_saved = 0

    for nf in new_map_files or []:
        if not isinstance(nf, dict):
            continue
        raw_p = str(nf.get("normalized_path") or nf.get("path") or "").strip()
        norm_p = _normalize_rel_path(raw_p)
        if not norm_p:
            continue
        pno = int(nf.get("part_number") or nf.get("part") or 1)
        n_lines = int(nf.get("lines") or 0)
        n_bytes = int(nf.get("bytes") if nf.get("bytes") is not None else (nf.get("size") or 0))
        n_chars = int(nf.get("chars") or 0)

        ex = existing_by_path.get(norm_p)
        if ex is None and "/" in norm_p:
            ex = existing_by_suffix.get(norm_p.split("/", 1)[1])
        if ex is None:
            ex = existing_by_suffix.get(norm_p)

        changed_attrs: List[str] = []
        if ex is None:
            status = "new_file_scan"
            auto_skip = False
            new_count += 1
        elif not ex["is_100pct_confirmed"]:
            status = "incomplete_rescan"
            auto_skip = False
            incomplete_count += 1
        else:
            if n_lines > 0 and ex["lines"] > 0 and n_lines != ex["lines"]:
                changed_attrs.append("lines")
            if n_bytes > 0 and ex["bytes"] > 0 and n_bytes != ex["bytes"]:
                changed_attrs.append("bytes")
            if n_chars > 0 and ex["chars"] > 0 and n_chars != ex["chars"]:
                changed_attrs.append("chars")

            if changed_attrs:
                status = "modified_rescan"
                auto_skip = False
                modified_count += 1
            else:
                status = "unchanged_100pct_skip"
                auto_skip = True
                unchanged_count += 1
                lines_saved += max(0, n_lines)
                bytes_saved += max(0, n_bytes)

        part_buckets.setdefault(pno, []).append(status)
        file_decisions.append({
            "path": raw_p or norm_p,
            "normalized_path": norm_p,
            "part_number": pno,
            "start_line": int(nf.get("startLine") or nf.get("start_line") or 0),
            "end_line": int(nf.get("endLine") or nf.get("end_line") or 0),
            "status": status,
            "auto_skip": auto_skip,
            "changed_attributes": changed_attrs,
            "new_lines": n_lines,
            "new_bytes": n_bytes,
            "new_chars": n_chars,
            "existing_lines": ex["lines"] if ex else None,
            "existing_bytes": ex["bytes"] if ex else None,
            "existing_chars": ex["chars"] if ex else None,
            "carry_forward_project_id": ex["source_project_id"] if (ex and auto_skip) else "",
            "carry_forward_master_file_id": ex["master_file_id"] if (ex and auto_skip) else "",
        })

    parts_to_skip = sorted(
        pno for pno, statuses in part_buckets.items()
        if statuses and all(st == "unchanged_100pct_skip" for st in statuses)
    )
    parts_to_capture = sorted(
        pno for pno, statuses in part_buckets.items()
        if any(st != "unchanged_100pct_skip" for st in statuses)
    )

    return {
        "total_files": len(file_decisions),
        "unchanged_100pct_skip_count": unchanged_count,
        "modified_rescan_count": modified_count,
        "new_file_scan_count": new_count,
        "incomplete_rescan_count": incomplete_count,
        "lines_saved": lines_saved,
        "bytes_saved": bytes_saved,
        "parts_to_skip": parts_to_skip,
        "parts_to_capture": parts_to_capture,
        "all_files_unchanged": bool(len(file_decisions) > 0 and unchanged_count == len(file_decisions)),
        "files": file_decisions,
    }


def collect_existing_reproduced_files_for_bundle(bundle_name: str) -> List[Dict[str, Any]]:
    """
    Collects all existing 100%-reproduced file records for `bundle_name` from both
    `projects.codescan_index` (`verification_status == 'matched'`) and `platform_master_files`.
    """
    out: List[Dict[str, Any]] = []
    for p in db.get_projects() or []:
        if not (
            _bundle_names_match(bundle_name, str(p.get("bundle_name") or ""))
            or _bundle_names_match(bundle_name, str(p.get("bundle_id") or ""))
            or _bundle_names_match(bundle_name, str(p.get("name") or ""))
        ):
            continue
        pid = str(p.get("id") or "")
        for entry in (p.get("codescan_index") or []):
            if not isinstance(entry, dict):
                continue
            item = dict(entry)
            item["project_id"] = pid
            out.append(item)

    # Also include confirmed Platform Master files if present
    try:
        with db.get_connection() as conn:
            rows = conn.execute(
                """
                SELECT master_file_id, platform_project_id, normalized_path,
                       verified_lines, verified_bytes, verified_chars,
                       is_100pct_confirmed, verified_100pct, source_project_id
                FROM platform_master_files
                WHERE is_100pct_confirmed = 1 OR verified_100pct = 1;
                """
            ).fetchall()
            for r in rows:
                d = dict(r)
                if _bundle_names_match(bundle_name, str(d.get("platform_project_id") or "")):
                    out.append(d)
    except Exception:
        pass
    return out
