#!/usr/bin/env python3
"""
CLI Helper Script for `teams-onedrive-markdown-navigator` Skill.
Performs:
  0. Safe Phone Screen Wake & Unlock on Display #0 ONLY using Phone Unlock PIN 1213:
     - NEVER enters Teams Passcode 2992 on the Android Phone Lockscreen (Display #0).
  1. Safe Teams Passcode 2992 authentication on the Desktop Display ONLY:
     - Handles the Blank White Teams Fingerprint screen -> Escape -> Desktop PIN 2992.
     - Handles the Teams "Enter your PIN" / "Managed by your organization" screen -> PIN 2992.
     - NEVER types 2992 on the phone display (Display #0) or inside the Markdown editor.
     - NEVER types Phone Unlock PIN 1213 into the Teams Passcode prompt.
  2. Navigating Microsoft Teams on the external Desktop Display through:
     Teams App -> "OneDrive" -> "Markdowns" -> "ficus-platform" -> "<bundle_folder>" -> "<target_file>.md"
  3. Assuring the opened Teams Markdown editor is in Fullscreen, Dark Mode, and Single-Pane Edit Mode
     while preserving native 131 DPI (1280x1024) desktop density.

All five subcommands (`unlock-phone`, `auth-teams-pin`, `navigate`, `prepare-editor`, `full-run`)
write structured JSON results to `--output`.
"""

import argparse
import asyncio
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO_ROOT = Path(__file__).resolve().parents[4]
SERVER_DIR = REPO_ROOT / "server"
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

PHONE_UNLOCK_PIN = "1213"
TEAMS_PASSCODE_PIN = "2992"


def _is_valid_ext_display(disp_id: Any) -> bool:
    return isinstance(disp_id, int) and 0 < disp_id <= 255


def _json_safe(obj: Any) -> Any:
    """Convert NumPy scalars, Paths, tuples, and sets into clean JSON-serializable values."""
    if isinstance(obj, dict):
        return {str(k): _json_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple, set)):
        return [_json_safe(v) for v in obj]
    if isinstance(obj, Path):
        return str(obj)
    if hasattr(obj, "item") and callable(getattr(obj, "item")):
        try:
            return obj.item()
        except Exception:
            return str(obj)
    return obj


async def run_unlock_phone(phone_pin: str = PHONE_UNLOCK_PIN, serial: Optional[str] = None) -> Dict[str, Any]:
    """
    Wakes Display #0 and unlocks the Android OS Phone Lockscreen using strictly
    the Phone Unlock PIN (1213). Never enters 2992 on the Phone Lockscreen.
    """
    pin_str = str(phone_pin or "").strip()
    if pin_str == TEAMS_PASSCODE_PIN:
        return {
            "status": "error",
            "message": "Refused: Teams Passcode (2992) must NEVER be used on the Phone Lockscreen (Display #0). Use Phone Unlock PIN 1213.",
        }

    from services import adb_service

    ser = await adb_service.get_active_adb_serial(serial)
    if not ser:
        return {"status": "error", "message": "No active ADB device connected"}

    unlock_res = await adb_service.unlock_phone_screen_1213(
        serial=ser,
        phone_pin=pin_str or PHONE_UNLOCK_PIN,
        handle_teams_auth_after=False,
    )
    return {
        "status": "ok" if unlock_res.get("status", "ok") != "error" else "error",
        "serial": ser,
        "phone_unlock": unlock_res,
    }


async def run_auth_teams_pin(pin: str = TEAMS_PASSCODE_PIN, serial: Optional[str] = None) -> Dict[str, Any]:
    """
    Authenticates Microsoft Teams on the Desktop Display (`Display #<ext_id>`) using PIN 2992
    ONLY when Teams displays the Blank White Fingerprint screen or the "Enter your PIN" screen.
    Never sends PIN digits to the phone display (`Display #0`) or into the Markdown editor.
    """
    pin_str = str(pin or "").strip()
    if pin_str == PHONE_UNLOCK_PIN:
        return {
            "status": "error",
            "message": "Refused: Phone Unlock PIN (1213) must NEVER be entered into the Teams Passcode prompt. Use Teams Passcode 2992.",
        }

    from services import adb_service

    ser = await adb_service.get_active_adb_serial(serial)
    if not ser:
        return {"status": "error", "message": "No active ADB device connected"}
    ext_id = await adb_service.detect_external_display_id(ser)
    if not _is_valid_ext_display(ext_id):
        return {
            "status": "error",
            "serial": ser,
            "desktop_display_id": ext_id,
            "message": "No external Desktop display detected; refusing to send Teams Passcode to Display #0.",
        }

    await adb_service.direct_hid_to_display(serial=ser, target_mode="desktop", ext_display_id=ext_id)
    teams_auth_res = await adb_service.auto_handle_pin_authentication(
        serial=ser,
        ext_display_id=ext_id,
        pin=pin_str or TEAMS_PASSCODE_PIN,
        force=True,
    )
    return {
        "status": "ok" if teams_auth_res.get("status") not in ("error", "blocked_username_password") else teams_auth_res.get("status", "error"),
        "serial": ser,
        "desktop_display_id": ext_id,
        "teams_pin_auth": teams_auth_res,
    }


async def run_navigate(
    bundle_folder: str,
    target_file: str,
    part_number: int,
    folder_path: Optional[List[str]] = None,
    open_editor: bool = True,
    pin: str = TEAMS_PASSCODE_PIN,
    serial: Optional[str] = None,
    category_folder: Optional[str] = None,
    tech_stack_folder: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Opens Microsoft Teams on the Desktop Display, handles Teams PIN 2992 if prompted,
    navigates OneDrive -> Markdowns -> {FICUS_Platform | internal_Open_source}
    -> <bundle_folder> [-> <tech_stack_folder>] -> <target_file>.md,
    and prepares the Markdown editor in Fullscreen + Dark Mode + Edit Mode.
    """
    pin_str = str(pin or "").strip()
    if pin_str == PHONE_UNLOCK_PIN:
        return {
            "status": "error",
            "success": False,
            "message": "Refused: Phone Unlock PIN (1213) must NEVER be passed as Teams Passcode. Use Teams Passcode 2992.",
        }

    from services import adb_service, ui_automator_service as uia

    ser = await adb_service.get_active_adb_serial(serial)
    if not ser:
        return {"status": "error", "success": False, "message": "No active ADB device connected"}
    ext_id = await adb_service.detect_external_display_id(ser)
    if not _is_valid_ext_display(ext_id):
        return {
            "status": "error",
            "success": False,
            "serial": ser,
            "message": "No external Desktop display detected; cannot navigate Teams on Desktop Display.",
        }

    await adb_service.direct_hid_to_display(serial=ser, target_mode="desktop", ext_display_id=ext_id)
    if pin_str:
        await adb_service.auto_handle_pin_authentication(
            serial=ser,
            ext_display_id=ext_id,
            pin=pin_str,
            force=False,
        )
    nav_res = await uia.navigate_teams_onedrive_path_to_markdown(
        serial=ser,
        display_id=ext_id,
        bundle_folder_name=bundle_folder,
        target_file_name=target_file,
        target_part_number=part_number,
        folder_path=folder_path,
        open_editor=open_editor,
        tech_stack_folder=tech_stack_folder,
        category_folder=category_folder,
    )
    return nav_res


async def run_prepare_editor(serial: Optional[str] = None) -> Dict[str, Any]:
    """
    Assures the currently open Teams Markdown editor window on the Desktop Display
    is maximized (Fullscreen), in Dark Mode, and in Single-Pane Edit Mode while
    preserving native 131 DPI (1280x1024).
    Also checks for the Undo (`↶`) button if accidental edits occurred.
    """
    import cv2
    import numpy as np
    from alignment_engine import detect_teams_markdown_alignment
    from services import adb_service, ui_automator_service as uia

    ser = await adb_service.get_active_adb_serial(serial)
    if not ser:
        return {"status": "error", "message": "No active ADB device connected"}
    ext_id = await adb_service.detect_external_display_id(ser)
    if not _is_valid_ext_display(ext_id):
        return {
            "status": "error",
            "serial": ser,
            "desktop_display_id": ext_id,
            "message": "No external Desktop display detected; cannot prepare Markdown editor window.",
        }

    await adb_service.direct_hid_to_display(serial=ser, target_mode="desktop", ext_display_id=ext_id)
    prep_res = await uia.prepare_markdown_editor_window(serial=ser, display_id=ext_id)
    snap = await adb_service.capture_display_screenshot("desktop", serial=ser, display_id=ext_id, max_cache_age_s=0.0)
    align_info: Dict[str, Any] = {}
    undo_info: Dict[str, Any] = {}
    if snap:
        img = cv2.imdecode(np.frombuffer(snap, np.uint8), cv2.IMREAD_COLOR)
        if img is not None:
            align_info = detect_teams_markdown_alignment(img)
            undo_info = uia.detect_undo_button_cv(img)

    return {
        "status": "ok" if prep_res.get("success") else "warning",
        "serial": ser,
        "desktop_display_id": ext_id,
        "prepare_result": prep_res,
        "alignment": {
            "is_aligned": align_info.get("is_aligned"),
            "file_name": align_info.get("file_name"),
            "edit_mode_active": align_info.get("edit_mode_active"),
            "dark_mode_active": align_info.get("dark_mode_active"),
            "first_line_number": align_info.get("first_line_number"),
            "last_line_number": align_info.get("last_line_number"),
        },
        "undo_button": undo_info,
    }


async def run_cold_start_sync(
    *,
    categories: Optional[List[str]] = None,
    target_bundles: Optional[List[str]] = None,
    phone_pin: str = PHONE_UNLOCK_PIN,
    teams_pin: str = TEAMS_PASSCODE_PIN,
    force_cold_start: bool = False,
    serial: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Starts from a completely closed (or active) Microsoft Teams app with strict
    OneDrive-only isolation (NEVER clicking into Teams Chat/Activity/Channels/Calendar/Calls)
    and delicate single-try dual-PIN authentication (1213 Display #0 vs 2992 Desktop),
    scans BOTH `OneDrive -> Markdowns -> ficus-platform` and
    `OneDrive -> Markdowns -> Internal open source`, and computes the `_map.md`-first
    zero-re-scan change-detection plan.
    """
    from services import onedrive_sync_scanner as oss

    return await oss.scan_onedrive_markdowns_roots(
        serial=serial,
        categories=categories or list(oss.DEFAULT_ONEDRIVE_SYNC_CATEGORIES),
        target_bundles=target_bundles,
        phone_pin=phone_pin,
        teams_pin=teams_pin,
        force_cold_start=force_cold_start,
        persist_snapshots=True,
    )


def write_output(payload: Dict[str, Any], output_path: str) -> None:
    out_file = Path(output_path)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(json.dumps(_json_safe(payload), indent=2), encoding="utf-8")
    print(f"Success! Data written to: {out_file}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Navigate Teams OneDrive folder path, handle Teams PIN 2992 on Desktop Display, and prepare Fullscreen Dark Mode Edit Mode."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    # 0. unlock-phone
    p_unlock = subparsers.add_parser(
        "unlock-phone",
        help="Wake Display #0 and unlock Android OS Phone Lockscreen with PIN 1213 (never 2992)",
    )
    p_unlock.add_argument("--phone-pin", default="1213", help="Phone OS unlock PIN (default: 1213)")
    p_unlock.add_argument("--serial", default=None, help="Optional ADB serial")
    p_unlock.add_argument("--output", required=True, help="Output JSON file path")

    # 1. auth-teams-pin
    p_auth = subparsers.add_parser(
        "auth-teams-pin",
        help="Authenticate Teams on the Desktop Display with PIN 2992 (handles Blank White Fingerprint -> Escape -> PIN 2992)",
    )
    p_auth.add_argument("--pin", default="2992", help="Teams PIN code (default: 2992)")
    p_auth.add_argument("--serial", default=None, help="Optional ADB serial")
    p_auth.add_argument("--output", required=True, help="Output JSON file path")

    # 2. navigate
    p_nav = subparsers.add_parser(
        "navigate",
        help="Navigate Teams -> OneDrive -> Markdowns -> {FICUS_Platform|internal_Open_source} -> bundle [-> tech-stack] -> file",
    )
    p_nav.add_argument("--category", default=None, help="Category root under Markdowns (FICUS_Platform or internal_Open_source)")
    p_nav.add_argument("--bundle", required=True, help="Bundle folder name (e.g. DIXUI_Impact)")
    p_nav.add_argument("--tech-stack", default=None, help="Optional tech-stack subfolder (e.g. typescript-frontend, shared-config)")
    p_nav.add_argument("--file", required=True, help="Target markdown file name (e.g. DIXUI_impact_typescript-frontend_part1.md)")
    p_nav.add_argument("--part", type=int, default=1, help="Target part number (default: 1)")
    p_nav.add_argument("--pin", default="2992", help="Teams PIN code (default: 2992)")
    p_nav.add_argument("--serial", default=None, help="Optional ADB serial")
    p_nav.add_argument("--output", required=True, help="Output JSON file path")

    # 3. prepare-editor
    p_prep = subparsers.add_parser(
        "prepare-editor",
        help="Assure Markdown editor is Fullscreen + Dark Mode + Edit Mode",
    )
    p_prep.add_argument("--serial", default=None, help="Optional ADB serial")
    p_prep.add_argument("--output", required=True, help="Output JSON file path")

    # 4. full-run
    p_full = subparsers.add_parser(
        "full-run",
        help="Run Phone Unlock (1213) + Teams PIN (2992) auth + OneDrive navigation + Fullscreen Dark Edit Mode",
    )
    p_full.add_argument("--category", default=None, help="Category root under Markdowns (FICUS_Platform or internal_Open_source)")
    p_full.add_argument("--bundle", default="DIXUI_Impact", help="Bundle folder name")
    p_full.add_argument("--tech-stack", default=None, help="Optional tech-stack subfolder (e.g. typescript-frontend, shared-config)")
    p_full.add_argument("--file", default="DIXUI_impact_typescript-frontend_part1.md", help="Target markdown file name")
    p_full.add_argument("--part", type=int, default=1, help="Target part number")
    p_full.add_argument("--phone-pin", default="1213", help="Phone OS unlock PIN (default: 1213)")
    p_full.add_argument("--pin", default="2992", help="Teams PIN code (default: 2992)")
    p_full.add_argument("--serial", default=None, help="Optional ADB serial")
    p_full.add_argument("--output", required=True, help="Output JSON file path")

    # 5. cold-start-sync
    p_sync = subparsers.add_parser(
        "cold-start-sync",
        help="Cold-start from closed Teams -> OneDrive ONLY -> Markdowns -> {ficus-platform, Internal open source} and compute _map.md-first sync plan",
    )
    p_sync.add_argument(
        "--categories",
        default="ficus-platform,Internal open source",
        help="Comma-separated OneDrive Markdowns category roots to scan (default: 'ficus-platform,Internal open source')",
    )
    p_sync.add_argument(
        "--bundles",
        default="",
        help="Optional comma-separated bundle folder names to filter (default: scan ALL folders)",
    )
    p_sync.add_argument("--force-cold-start", action="store_true", help="Force-stop Teams first to exercise full cold start")
    p_sync.add_argument("--phone-pin", default="1213", help="Phone OS unlock PIN for Display #0 ONLY (default: 1213)")
    p_sync.add_argument("--pin", default="2992", help="Teams Passcode for Desktop Display ONLY (default: 2992)")
    p_sync.add_argument("--serial", default=None, help="Optional ADB serial")
    p_sync.add_argument("--output", required=True, help="Output JSON file path")

    args = parser.parse_args()

    if args.command == "unlock-phone":
        res = asyncio.run(run_unlock_phone(phone_pin=args.phone_pin, serial=args.serial))
        write_output(res, args.output)
    elif args.command in ("auth-teams-pin", "unlock-and-auth"):
        res = asyncio.run(run_auth_teams_pin(pin=args.pin, serial=args.serial))
        write_output(res, args.output)
    elif args.command == "navigate":
        res = asyncio.run(
            run_navigate(
                bundle_folder=args.bundle,
                target_file=args.file,
                part_number=args.part,
                pin=args.pin,
                serial=args.serial,
                category_folder=args.category,
                tech_stack_folder=args.tech_stack,
            )
        )
        write_output(res, args.output)
    elif args.command == "prepare-editor":
        res = asyncio.run(run_prepare_editor(serial=args.serial))
        write_output(res, args.output)
    elif args.command == "full-run":
        async def _full():
            unlock_r = await run_unlock_phone(phone_pin=args.phone_pin, serial=args.serial)
            if unlock_r.get("status") == "error":
                return {
                    "status": "error",
                    "bundle": args.bundle,
                    "file": args.file,
                    "part": args.part,
                    "phone_unlock": unlock_r,
                    "auth": {"status": "skipped", "message": unlock_r.get("message", "Phone unlock halted")},
                    "navigation": {"status": "skipped", "success": False},
                    "editor": {"status": "skipped"},
                }
            auth_r = await run_auth_teams_pin(pin=args.pin, serial=args.serial)
            if auth_r.get("status") == "error":
                return {
                    "status": "error",
                    "bundle": args.bundle,
                    "file": args.file,
                    "part": args.part,
                    "phone_unlock": unlock_r,
                    "auth": auth_r,
                    "navigation": {"status": "skipped", "success": False},
                    "editor": {"status": "skipped"},
                }
            nav_r = await run_navigate(
                bundle_folder=args.bundle,
                target_file=args.file,
                part_number=args.part,
                pin=args.pin,
                serial=args.serial,
                category_folder=args.category,
                tech_stack_folder=args.tech_stack,
            )
            prep_r = await run_prepare_editor(serial=args.serial)
            nav_ok = bool(nav_r.get("success")) or nav_r.get("status") in ("ok", "success")
            overall_status = nav_r.get("status") or ("ok" if nav_ok else "error")
            if not nav_ok and overall_status == "ok":
                overall_status = "error"
            return {
                "status": overall_status,
                "bundle": args.bundle,
                "file": args.file,
                "part": args.part,
                "phone_unlock": unlock_r,
                "auth": auth_r,
                "navigation": nav_r,
                "editor": prep_r,
            }
        res = asyncio.run(_full())
        write_output(res, args.output)
    elif args.command == "cold-start-sync":
        cats = [c.strip() for c in str(args.categories or "").split(",") if c.strip()]
        bnds = [b.strip() for b in str(args.bundles or "").split(",") if b.strip()] or None
        res = asyncio.run(
            run_cold_start_sync(
                categories=cats,
                target_bundles=bnds,
                phone_pin=args.phone_pin,
                teams_pin=args.pin,
                force_cold_start=bool(args.force_cold_start),
                serial=args.serial,
            )
        )
        write_output(res, args.output)


if __name__ == "__main__":
    main()
