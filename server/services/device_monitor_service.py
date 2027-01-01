"""
Data-Driven Pipeline Advancement Monitor, Secondary Device (Pixel 10) Stall Alerting,
and Primary Device (Pixel 8) Phone Overlay Status Synchronization.

Evaluates live capture and DAG progression strictly against `_map.md` expectations:
1. Image capture advancement rate (frames & frontier line progression vs `_map.md` part lines).
2. Expected DAG node step advancement (G1..G5 node/stage transitions, batch OCR index,
   and stitching/reconciliation budgets scaled to `_map.md` data).

Dispatches Rehydrate Android alerts to the secondary connected device (Pixel 10)
ONLY when an actual data-driven advancement delay/stall is detected while running,
and pushes live project/part/file/line/stall telemetry to the Rehydrate overlay
on the primary capture phone (Pixel 8 Display #0).
"""

import asyncio
import json
import math
import os
import re
import shlex
import socket
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import config
import db
from services import adb_service as adb
from services import state
from services.session_manager import (
    DEFAULT_SESSION_ID,
    GROUP_ID_TO_CODE,
    get_current_session_id,
    reset_current_session_id,
    sanitize_session_id,
    session_manager,
    set_current_session_id,
)

REHYDRATE_RECEIVER = "com.rehydrate.app/.kiosk.KioskCommandReceiver"
MATRIX_CAPTURE_RECEIVER = REHYDRATE_RECEIVER
ACTION_UPDATE_OVERLAY_STATUS = "com.rehydrate.app.action.UPDATE_OVERLAY_STATUS"
ACTION_PIPELINE_STALL_ALERT = "com.rehydrate.app.action.PIPELINE_STALL_ALERT"
ACTION_PIPELINE_RECOVERED = "com.rehydrate.app.action.PIPELINE_RECOVERED"
ACTION_PIPELINE_STATUS_UPDATE = "com.rehydrate.app.action.PIPELINE_STATUS_UPDATE"

# FLAG_RECEIVER_INCLUDE_BACKGROUND (0x01000000) | FLAG_INCLUDE_STOPPED_PACKAGES (0x00000020)
BROADCAST_WAKE_FLAGS = "0x01000020"

PIXEL_10_KEYS = ("pixel_10", "mustang", "frankel", "63100", "192.168.86.81", "192.168.86.99")
PIXEL_8_KEYS = ("pixel_8", "husky", "shiba", "39101", "192.168.86.85", "192.168.86.98")

CAPTURE_PHASE_NODES = frozenset({
    "frame_acquire",
    "part_gutter_align",
    "part_wrap_align",
    "part_gap_backtrack",
    "arrow_down",
    "verification_trigger",
    "local_ai_ocr",
    "frame_ocr",
})

POST_CAPTURE_NODES = frozenset({
    "batch_frames_ocr",
    "file_marker_detect",
    "document_assemble",
    "markdown_tag_parser",
    "ast_compiler_validator",
    "sandbox_ide",
})

NODE_FRIENDLY_LABELS: Dict[str, str] = {
    "markdown_file_change": "G1.1 Open File",
    "part_metadata_scan": "G1.2 Map Scan",
    "map_position_verify": "G1.3 Map Pos",
    "part_directory_structure": "G1.4 Dir Tree",
    "part_codescan_index": "G1.5 File Index",
    "init_end": "G2.1 Calibrate EOF",
    "reset_home": "G2.2 Flip Home",
    "frame_acquire": "G3.1 Image Capture",
    "part_gutter_align": "G3.2 Gutter Align",
    "part_wrap_align": "G3.3 Wrap Align",
    "part_gap_backtrack": "G3.4 Gap Backtrack",
    "arrow_down": "G3.5 Flip Page",
    "verification_trigger": "G3.6 0-Gap Gate",
    "batch_frames_ocr": "G4.1 OCR Scan",
    "local_ai_ocr": "G4.2 AI OCR",
    "frame_ocr": "G4.3 Verify Pos",
    "file_marker_detect": "G4.4 Verify File",
    "document_assemble": "G4.5 Stitch / Repro",
    "markdown_tag_parser": "G5.1 Parse VFS",
    "ast_compiler_validator": "G5.2 Verify AST",
    "sandbox_ide": "G5.3 Sandbox IDE",
    "halt_diagnostics": "R.1 Halt Classifier",
    "troubleshoot_recovery": "R.2 Auth & Surface Heal",
    "auto_resume_handoff": "R.3 Realign & Resume",
}


_init_env_devices = config.get_device_env_config()

monitor_config: Dict[str, Any] = {
    "enabled": True,
    "secondary_alerts_enabled": True,
    "secondary_status_updates_enabled": True,
    "secondary_device_name": _init_env_devices["secondary"]["name"] or "Pixel 10 Pro XL",
    "secondary_device_model": _init_env_devices["secondary"]["model"] or "pixel_10",
    "secondary_device_host": _init_env_devices["secondary"]["host"],
    "secondary_device_port": _init_env_devices["secondary"]["port"],
    "secondary_device_serial": _init_env_devices["secondary"]["serial"],
    "primary_device_name": _init_env_devices["primary"]["name"] or "Pixel 8 Pro",
    "primary_device_model": _init_env_devices["primary"]["model"] or "pixel_8",
    "primary_device_host": _init_env_devices["primary"]["host"],
    "primary_device_port": _init_env_devices["primary"]["port"],
    "primary_device_serial": _init_env_devices["primary"]["serial"],
    "primary_overlay_enabled": True,
    "auto_start_primary_overlay": True,
    "capture_delay_threshold_burst_s": 60.0,
    "capture_delay_threshold_coupled_s": 120.0,
    "dag_step_delay_threshold_s": 120.0,
    "alert_cooldown_s": 180.0,
    "live_status_min_interval_s": 12.0,
    "poll_interval_s": 3.0,
}

monitor_runtime: Dict[str, Any] = {
    "was_running": False,
    "run_started_mono": 0.0,
    "last_project_part_key": None,
    "last_capture_sig": None,
    "last_capture_advance_mono": 0.0,
    "last_process_sig": None,
    "last_process_advance_mono": 0.0,
    "last_alert_sent_mono": 0.0,
    "last_alert_sig": None,
    "alert_active": False,
    "active_stall_context": None,
    "last_stall_recovered_mono": 0.0,
    "last_resolution_summary": "",
    "last_resolution_at_iso": "",
    "last_resolution_until_mono": 0.0,
    "seen_trace_event_ids": set(),
    "trace_baseline_initialized": False,
    "last_status_push_sig": None,
    "last_status_push_mono": 0.0,
    "last_notified_part_key": None,
    "last_notified_bundle_complete": False,
    "last_overlay_payload_sig": None,
    "last_overlay_push_mono": 0.0,
    "primary_serial": None,
    "primary_model": None,
    "primary_connected": False,
    "secondary_serial": None,
    "secondary_model": None,
    "secondary_connected": False,
    "available_devices": [],
    "last_evaluation": {},
    "alert_history": [],
}


def reset_monitor_runtime() -> None:
    """Resets in-memory monitor watermarks (used in tests or fresh restarts)."""
    monitor_runtime.update({
        "was_running": False,
        "run_started_mono": 0.0,
        "last_project_part_key": None,
        "last_capture_sig": None,
        "last_capture_advance_mono": 0.0,
        "last_process_sig": None,
        "last_process_advance_mono": 0.0,
        "last_alert_sent_mono": 0.0,
        "last_alert_sig": None,
        "alert_active": False,
        "active_stall_context": None,
        "last_stall_recovered_mono": 0.0,
        "last_resolution_summary": "",
        "last_resolution_at_iso": "",
        "last_resolution_until_mono": 0.0,
        "seen_trace_event_ids": set(),
        "trace_baseline_initialized": False,
        "last_status_push_sig": None,
        "last_status_push_mono": 0.0,
        "last_notified_part_key": None,
        "last_notified_bundle_complete": False,
        "last_overlay_payload_sig": None,
        "last_overlay_push_mono": 0.0,
        "last_evaluation": {},
        "alert_history": [],
    })


def _format_duration_short(seconds: float) -> str:
    sec = max(0, int(round(seconds)))
    if sec < 60:
        return f"{sec}s"
    mins, rem = divmod(sec, 60)
    if mins < 60:
        return f"{mins}m {rem}s" if rem else f"{mins}m"
    hrs, rem_m = divmod(mins, 60)
    return f"{hrs}h {rem_m}m" if rem_m else f"{hrs}h"


def _shorten_file_name(path_str: str) -> str:
    raw = str(path_str or "").strip()
    if not raw:
        return ""
    parts = raw.replace("\\", "/").split("/")
    return parts[-1] or raw


_FILE_TYPE_BY_EXT: Dict[str, Tuple[str, str]] = {
    ".tsx": ("TypeScript React", "code"),
    ".ts": ("TypeScript", "code"),
    ".jsx": ("JavaScript React", "code"),
    ".js": ("JavaScript", "code"),
    ".mjs": ("ES Module JS", "code"),
    ".cjs": ("CommonJS", "code"),
    ".py": ("Python", "code"),
    ".cs": ("C#", "code"),
    ".csproj": ("C# Project", "config"),
    ".sln": ("Visual Studio Solution", "config"),
    ".java": ("Java", "code"),
    ".kt": ("Kotlin", "code"),
    ".kts": ("Kotlin Script", "config"),
    ".go": ("Go", "code"),
    ".rs": ("Rust", "code"),
    ".cpp": ("C++", "code"),
    ".cc": ("C++", "code"),
    ".c": ("C", "code"),
    ".h": ("C/C++ Header", "code"),
    ".hpp": ("C++ Header", "code"),
    ".swift": ("Swift", "code"),
    ".rb": ("Ruby", "code"),
    ".php": ("PHP", "code"),
    ".dart": ("Dart", "code"),
    ".vue": ("Vue SFC", "code"),
    ".svelte": ("Svelte", "code"),
    ".md": ("Markdown", "docs"),
    ".mdx": ("MDX Document", "docs"),
    ".txt": ("Plain Text", "docs"),
    ".rst": ("reStructuredText", "docs"),
    ".json": ("JSON", "data"),
    ".jsonc": ("JSON with Comments", "config"),
    ".yaml": ("YAML", "config"),
    ".yml": ("YAML", "config"),
    ".toml": ("TOML", "config"),
    ".ini": ("INI Config", "config"),
    ".env": ("Environment Config", "config"),
    ".xml": ("XML", "markup"),
    ".html": ("HTML", "markup"),
    ".htm": ("HTML", "markup"),
    ".svg": ("SVG Vector", "markup"),
    ".css": ("CSS", "style"),
    ".scss": ("SCSS", "style"),
    ".sass": ("Sass", "style"),
    ".less": ("Less", "style"),
    ".sql": ("SQL", "data"),
    ".graphql": ("GraphQL", "data"),
    ".gql": ("GraphQL", "data"),
    ".proto": ("Protocol Buffers", "data"),
    ".csv": ("CSV Data", "data"),
    ".ps1": ("PowerShell", "script"),
    ".psm1": ("PowerShell Module", "script"),
    ".sh": ("Shell Script", "script"),
    ".bash": ("Bash Script", "script"),
    ".bat": ("Batch Script", "script"),
    ".cmd": ("Windows Script", "script"),
    ".gradle": ("Gradle Script", "config"),
    ".dockerfile": ("Dockerfile", "config"),
    ".lock": ("Lockfile", "config"),
    ".gitignore": ("Git Ignore", "config"),
    ".editorconfig": ("EditorConfig", "config"),
}

_SPECIAL_FILENAMES: Dict[str, Tuple[str, str, str]] = {
    "dockerfile": ("Dockerfile", "Dockerfile", "config"),
    "makefile": ("Makefile", "Makefile", "script"),
    "jenkinsfile": ("Jenkinsfile", "Jenkins Pipeline", "script"),
    "procfile": ("Procfile", "Procfile", "config"),
    ".gitignore": (".gitignore", "Git Ignore", "config"),
    ".env": (".env", "Environment Config", "config"),
    "package.json": (".json", "Node Package Manifest", "config"),
    "tsconfig.json": (".json", "TypeScript Config", "config"),
    "pyproject.toml": (".toml", "Python Project Config", "config"),
    "requirements.txt": (".txt", "Python Dependencies", "config"),
    "build.gradle": (".gradle", "Gradle Build", "config"),
    "build.gradle.kts": (".kts", "Gradle Kotlin Build", "config"),
    "settings.gradle.kts": (".kts", "Gradle Settings", "config"),
}

_BACKEND_URL_CACHE: Dict[str, Any] = {"url": "", "ts": 0.0}
_ADB_REVERSE_CACHE: Dict[str, float] = {}


def detect_local_backend_url(force_refresh: bool = False) -> str:
    """Auto-detects this host PC's LAN URL (e.g. http://192.168.86.97:8000) for mobile clients."""
    explicit = str(os.environ.get("REHYDRATE_PUBLIC_URL") or os.environ.get("SMALL_FLING_PUBLIC_URL") or "").strip().rstrip("/")
    if explicit:
        return explicit
    now_t = time.monotonic()
    if not force_refresh and _BACKEND_URL_CACHE["url"] and (now_t - float(_BACKEND_URL_CACHE["ts"])) < 60.0:
        return str(_BACKEND_URL_CACHE["url"])
    port = str(os.environ.get("REHYDRATE_PORT") or os.environ.get("SMALL_FLING_PORT") or os.environ.get("PORT") or "8000").strip()
    lan_ip = "127.0.0.1"
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            sock.connect(("8.8.8.8", 80))
            cand = sock.getsockname()[0]
            if cand and not cand.startswith("127."):
                lan_ip = cand
        finally:
            sock.close()
    except Exception:
        try:
            cand = socket.gethostbyname(socket.gethostname())
            if cand and not cand.startswith("127."):
                lan_ip = cand
        except Exception:
            pass
    url = f"http://{lan_ip}:{port}"
    _BACKEND_URL_CACHE["url"] = url
    _BACKEND_URL_CACHE["ts"] = now_t
    return url


async def ensure_secondary_adb_reverse(secondary_serial: Optional[str], port: int = 8000) -> bool:
    """Ensures `adb -s <serial> reverse tcp:8000 tcp:8000` so Pixel 10 can reach backend via 127.0.0.1:8000."""
    ser = str(secondary_serial or "").strip()
    if not ser or "mock" in ser.lower():
        return False
    now_m = time.monotonic()
    last_ok = _ADB_REVERSE_CACHE.get(ser, 0.0)
    if last_ok > 0.0 and (now_m - last_ok) < 120.0:
        return True
    try:
        adb_bin = getattr(adb, "ADB_BIN", None) or "adb"
        proc = await asyncio.create_subprocess_exec(
            str(adb_bin),
            "-s",
            ser,
            "reverse",
            f"tcp:{int(port)}",
            f"tcp:{int(port)}",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        await asyncio.wait_for(proc.communicate(), timeout=2.5)
        if proc.returncode == 0:
            _ADB_REVERSE_CACHE[ser] = now_m
            return True
    except Exception:
        pass
    return False


def infer_file_type_info(path_str: str) -> Dict[str, str]:
    """Infers structured extension, human-readable file type, category, and display badge."""
    short = _shorten_file_name(path_str)
    low = short.lower()
    if not low:
        return {
            "extension": "",
            "file_type": "Unknown",
            "category": "other",
            "type_label": "Unknown",
        }
    if low in _SPECIAL_FILENAMES:
        ext, ftype, cat = _SPECIAL_FILENAMES[low]
        lbl = f"{ext} · {ftype}" if ext.startswith(".") else ftype
        return {"extension": ext, "file_type": ftype, "category": cat, "type_label": lbl}
    if low.endswith("_map.md") or low == "map.md":
        return {
            "extension": ".md",
            "file_type": "Bundle Map Markdown",
            "category": "docs",
            "type_label": ".md · Bundle Map",
        }
    if ".d.ts" in low and low.endswith(".d.ts"):
        return {
            "extension": ".d.ts",
            "file_type": "TypeScript Declaration",
            "category": "code",
            "type_label": ".d.ts · TypeScript Declaration",
        }
    dot_idx = low.rfind(".")
    ext = low[dot_idx:] if dot_idx > 0 else ""
    if ext in _FILE_TYPE_BY_EXT:
        ftype, cat = _FILE_TYPE_BY_EXT[ext]
        return {
            "extension": ext,
            "file_type": ftype,
            "category": cat,
            "type_label": f"{ext} · {ftype}",
        }
    if ext:
        clean_ext = ext.lstrip(".").upper()
        return {
            "extension": ext,
            "file_type": f"{clean_ext} File",
            "category": "other",
            "type_label": f"{ext} · {clean_ext} File",
        }
    return {
        "extension": "",
        "file_type": "File",
        "category": "other",
        "type_label": "File",
    }


def _collect_part_codescan_index(
    proj: Dict[str, Any],
    tel: Dict[str, Any],
    mp: Dict[str, Any],
) -> List[Dict[str, Any]]:
    """Returns the authoritative `_map.md` codescan_index list for the active part."""
    # Prioritize the active project's persisted codescan_index so stale telemetry from another
    # or deleted project never overrides the active project's `_map.md` file list.
    if isinstance(proj.get("codescan_index"), list) and proj["codescan_index"]:
        return proj["codescan_index"]
    proj_id = str(proj.get("id") or "").strip()
    tel_pid = str(tel.get("codescan_index_project_id") or "").strip()
    orch_pid = str(state.orchestration_state.get("codescan_index_project_id") or "").strip()
    # Only trust telemetry/orchestration fallback when a matching active project exists
    # (never leak a deleted/unrelated project's codescan_index into a fresh G1 scan!).
    if proj_id:
        if (not tel_pid or tel_pid == proj_id) and isinstance(tel.get("codescan_index"), list) and tel["codescan_index"]:
            return tel["codescan_index"]
        if (not orch_pid or orch_pid == proj_id) and isinstance(state.orchestration_state.get("codescan_index"), list) and state.orchestration_state["codescan_index"]:
            return state.orchestration_state["codescan_index"]
    # Fallback to bundle_map_schema / bundle_map_summary matching this part number or filename
    part_num = int(proj.get("part_number") or mp.get("current_part") or 1)
    part_fn = str(proj.get("part_file_name") or proj.get("name") or "").strip().lower()
    for src in (mp.get("bundle_map_schema"), mp.get("bundle_map_summary")):
        if not isinstance(src, dict):
            continue
        parts_list = src.get("parts") or []
        if not isinstance(parts_list, list):
            continue
        for pt in parts_list:
            if not isinstance(pt, dict):
                continue
            pt_n = int(pt.get("part_number") or 0)
            pt_fn = str(pt.get("file_name") or "").strip().lower()
            if (part_fn and pt_fn and (pt_fn == part_fn or pt_fn.replace(".md", "") == part_fn.replace(".md", ""))) or (
                pt_n > 0 and pt_n == part_num
            ):
                idx = pt.get("codescan_index") or pt.get("files") or []
                if isinstance(idx, list) and idx:
                    return idx
    return []


def resolve_mapped_file_details(
    proj: Dict[str, Any],
    active_line: int,
    tel: Dict[str, Any],
    dag_nodes: Dict[str, Any],
    mp: Optional[Dict[str, Any]] = None,
) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """
    Resolves BOTH:
      1. `file_at_line`: exact file name, path, file type/extension, line span, relative
         in-file line offset, `skipped` status, and `_map.md` skip-jump preview (`next_file_name`,
         `next_start_line`, `all_remaining_skipped`) for `active_line` according to `_map.md`
         (with live `active_codescan_file` and marker fallback).
      2. `mapped_files`: normalized ordered list of all files in the active part from `_map.md`,
         carrying `file_number`, `skipped`, `skip_reason`, `verification_status`, and `declared_chars`.
    """
    from services.part_skip_service import is_file_entry_skipped, normalize_skip_file_path

    mp_eff = mp if isinstance(mp, dict) else (state.multipart_bundle_state or {})
    cs_index = _collect_part_codescan_index(proj, tel, mp_eff)
    mapped_files: List[Dict[str, Any]] = []
    matched_idx = -1
    nearest_idx = -1
    prev_end_line = 0

    for pos_i, entry in enumerate(cs_index):
        if not isinstance(entry, dict):
            continue
        full_p = str(
            entry.get("path")
            or entry.get("file_path")
            or entry.get("normalized_path")
            or entry.get("name")
            or ""
        ).strip()
        short_p = str(entry.get("short_name") or entry.get("name") or "").strip()
        if not short_p or "/" in short_p or "\\" in short_p:
            short_p = _shorten_file_name(full_p or short_p)
        if not short_p:
            continue
        s_ln = int(entry.get("start_line") or entry.get("expected_start_line") or entry.get("startLine") or 0)
        e_ln = int(entry.get("end_line") or entry.get("expected_end_line") or entry.get("endLine") or 0)
        dec_lines = int(entry.get("lines") or entry.get("declared_lines") or entry.get("line_count") or 0)
        if dec_lines <= 0 and s_ln > 0 and e_ln >= s_ln:
            dec_lines = e_ln - s_ln + 1
        dec_bytes = int(entry.get("bytes") or entry.get("declared_bytes") or entry.get("size_bytes") or entry.get("size") or 0)
        dec_chars = int(entry.get("chars") or entry.get("declared_chars") or 0)
        f_num = int(entry.get("file_number") or entry.get("index") or entry.get("#") or (len(mapped_files) + 1))
        f_skipped = is_file_entry_skipped(entry)
        f_skip_reason = str(entry.get("skip_reason") or "").strip()
        f_ver_status = "skipped" if f_skipped else str(entry.get("verification_status") or "pending").strip().lower()
        tinfo = infer_file_type_info(full_p or short_p)
        item_idx = len(mapped_files)
        mapped_files.append({
            "index": item_idx + 1,
            "file_number": f_num,
            "file_name": short_p,
            "file_path": full_p or short_p,
            "extension": tinfo["extension"],
            "file_type": tinfo["file_type"],
            "type_label": tinfo["type_label"],
            "category": tinfo["category"],
            "start_line": s_ln,
            "end_line": e_ln,
            "declared_lines": dec_lines,
            "declared_bytes": dec_bytes,
            "declared_chars": dec_chars,
            "skipped": f_skipped,
            "auto_skipped_master": bool(
                entry.get("auto_skipped_master")
                or str(entry.get("change_status") or "").lower() in ("unchanged_master_match", "unchanged_skip")
            ),
            "skip_reason": f_skip_reason,
            "verification_status": f_ver_status,
            "is_active": False,
        })
        if active_line > 0 and s_ln > 0:
            # 2-line pre-header tolerance for `### N. \`path\`` lines immediately preceding CODESCAN_FILE_START
            eff_lo = (prev_end_line + 1) if (prev_end_line > 0 and s_ln - prev_end_line <= 4) else max(1, s_ln - 2)
            eff_hi = e_ln if e_ln >= s_ln else s_ln + max(dec_lines, 100000)
            if eff_lo <= active_line <= eff_hi:
                matched_idx = item_idx
            elif s_ln <= active_line:
                nearest_idx = item_idx
        if e_ln > 0:
            prev_end_line = max(prev_end_line, e_ln)

    total_files = len(mapped_files)
    pick_idx = matched_idx if matched_idx >= 0 else nearest_idx
    match_src = "map_index" if matched_idx >= 0 else ("map_nearest" if nearest_idx >= 0 else "none")

    # If line-based lookup did not match (e.g., capture just began at Line 0/1 or live G3 published
    # `active_codescan_file`), match live `active_codescan_file` directly into `mapped_files`!
    if pick_idx < 0 and total_files > 0:
        live_acf = tel.get("active_codescan_file") or (tel.get("capture_telemetry") or {}).get("active_codescan_file")
        if isinstance(live_acf, dict):
            acf_norm = normalize_skip_file_path(
                live_acf.get("normalized_path") or live_acf.get("path") or live_acf.get("short_name")
            )
            acf_fnum = int(live_acf.get("file_number") or 0)
            for idx_m, mf in enumerate(mapped_files):
                mf_norm = normalize_skip_file_path(mf.get("file_path") or mf.get("file_name"))
                if (acf_norm and mf_norm and (mf_norm == acf_norm or mf_norm.endswith(f"/{acf_norm}"))) or (
                    acf_fnum > 0 and int(mf.get("file_number") or 0) == acf_fnum
                ):
                    pick_idx = idx_m
                    match_src = "map_live_capture"
                    break

    # If part has `_map.md` files indexed (e.g. Part 7 ready to capture at Line 0), surface the first
    # non-skipped file (or first file if all skipped) so mobile can see & skip it immediately!
    if pick_idx < 0 and total_files > 0:
        first_non_skip = next((i for i, mf in enumerate(mapped_files) if not mf.get("skipped")), 0)
        pick_idx = first_non_skip
        match_src = "map_first_file"

    # If exact line-span / live / map match in `_map.md`, prioritize it (strictly data-driven from `_map.md`)
    if 0 <= pick_idx < total_files:
        chosen = mapped_files[pick_idx]
        chosen["is_active"] = True
        s_ln = int(chosen["start_line"] or 0)
        e_ln = int(chosen["end_line"] or 0)
        dec_lines = int(chosen["declared_lines"] or 0)
        file_line_off = max(1, active_line - s_ln + 1) if (active_line > 0 and s_ln > 0) else 0
        if dec_lines > 0 and file_line_off > dec_lines:
            file_line_off = dec_lines

        # Preview the next non-skipped file according to `_map.md` if the user taps Skip on this file
        next_non_skip = next(
            (mapped_files[j] for j in range(pick_idx + 1, total_files) if not mapped_files[j].get("skipped")),
            None,
        )
        next_fname = str(next_non_skip["file_name"]) if next_non_skip else ""
        next_sline = int(next_non_skip["start_line"] or 0) if next_non_skip else 0

        return {
            "file_number": int(chosen["file_number"] or chosen["index"]),
            "file_name": chosen["file_name"],
            "file_path": chosen["file_path"],
            "extension": chosen["extension"],
            "file_type": chosen["file_type"],
            "type_label": chosen["type_label"],
            "category": chosen["category"],
            "start_line": s_ln,
            "end_line": e_ln,
            "file_line_offset": file_line_off,
            "declared_lines": dec_lines,
            "declared_bytes": int(chosen["declared_bytes"] or 0),
            "declared_chars": int(chosen["declared_chars"] or 0),
            "file_index": chosen["index"],
            "total_files_in_part": total_files,
            "skipped": bool(chosen["skipped"]),
            "skip_reason": str(chosen["skip_reason"] or ""),
            "verification_status": str(chosen["verification_status"] or "pending"),
            "can_skip": True,
            "next_file_name": next_fname,
            "next_start_line": next_sline,
            "all_remaining_skipped": next_non_skip is None,
            "match_source": match_src,
        }, mapped_files

    # Fallback to live detected file marker
    fmd = dag_nodes.get("file_marker_detect") or {}
    for candidate in (
        fmd.get("active_file_marker"),
        tel.get("active_file_marker"),
        tel.get("active_codescan_file"),
        (tel.get("capture_telemetry") or {}).get("active_codescan_file"),
    ):
        if isinstance(candidate, dict):
            full_p = str(candidate.get("path") or candidate.get("normalized_path") or "").strip()
            short_p = str(candidate.get("short_name") or "").strip() or _shorten_file_name(full_p)
            if short_p:
                tinfo = infer_file_type_info(full_p or short_p)
                s_ln = int(candidate.get("start_line") or 0)
                e_ln = int(candidate.get("end_line") or 0)
                dec_lines = int(candidate.get("lines") or (e_ln - s_ln + 1 if s_ln > 0 and e_ln >= s_ln else 0))
                file_line_off = max(1, active_line - s_ln + 1) if (active_line > 0 and s_ln > 0) else 0
                c_skipped = is_file_entry_skipped(candidate)
                return {
                    "file_number": int(candidate.get("file_number") or 0),
                    "file_name": short_p,
                    "file_path": full_p or short_p,
                    "extension": tinfo["extension"],
                    "file_type": tinfo["file_type"],
                    "type_label": tinfo["type_label"],
                    "category": tinfo["category"],
                    "start_line": s_ln,
                    "end_line": e_ln,
                    "file_line_offset": file_line_off,
                    "declared_lines": dec_lines,
                    "declared_bytes": int(candidate.get("bytes") or candidate.get("size") or 0),
                    "declared_chars": int(candidate.get("chars") or 0),
                    "file_index": 0,
                    "total_files_in_part": total_files,
                    "skipped": c_skipped,
                    "skip_reason": str(candidate.get("skip_reason") or ""),
                    "verification_status": "skipped" if c_skipped else str(candidate.get("verification_status") or "pending"),
                    "can_skip": total_files > 0 or bool(candidate.get("file_number")),
                    "next_file_name": "",
                    "next_start_line": 0,
                    "all_remaining_skipped": False,
                    "match_source": "live_marker",
                }, mapped_files

    # Final fallback: part markdown filename itself
    part_fn = str(proj.get("part_file_name") or proj.get("name") or "").strip()
    short_part = _shorten_file_name(part_fn)
    tinfo = infer_file_type_info(part_fn or "part.md")
    return {
        "file_number": 0,
        "file_name": short_part,
        "file_path": part_fn,
        "extension": tinfo["extension"],
        "file_type": tinfo["file_type"],
        "type_label": tinfo["type_label"],
        "category": tinfo["category"],
        "start_line": 1 if short_part else 0,
        "end_line": int(proj.get("target_total_lines") or 0),
        "file_line_offset": active_line if active_line > 0 else 0,
        "declared_lines": int(proj.get("target_total_lines") or 0),
        "declared_bytes": 0,
        "declared_chars": 0,
        "file_index": 0,
        "total_files_in_part": total_files,
        "skipped": False,
        "skip_reason": "",
        "verification_status": "pending",
        "can_skip": False,
        "next_file_name": "",
        "next_start_line": 0,
        "all_remaining_skipped": False,
        "match_source": "part_markdown" if short_part else "none",
    }, mapped_files


def _resolve_active_file_from_map(
    proj: Dict[str, Any],
    frontier_line: int,
    tel: Dict[str, Any],
    dag_nodes: Dict[str, Any],
) -> Tuple[str, str]:
    """Resolves (short_file_name, full_path) using live markers and `_map.md` codescan_index."""
    fmd = dag_nodes.get("file_marker_detect") or {}
    for candidate in (
        fmd.get("active_file_marker"),
        tel.get("active_file_marker"),
        tel.get("active_codescan_file"),
        (tel.get("capture_telemetry") or {}).get("active_codescan_file"),
    ):
        if isinstance(candidate, dict):
            full_p = str(candidate.get("path") or candidate.get("normalized_path") or "").strip()
            short_p = str(candidate.get("short_name") or "").strip() or _shorten_file_name(full_p)
            if short_p:
                return short_p, full_p or short_p

    # Fall back to `_map.md` codescan_index line span lookup
    cs_index = (
        tel.get("codescan_index")
        or state.orchestration_state.get("codescan_index")
        or proj.get("codescan_index")
        or []
    )
    if isinstance(cs_index, list) and cs_index and frontier_line > 0:
        for entry in cs_index:
            if not isinstance(entry, dict):
                continue
            s_ln = int(entry.get("start_line") or entry.get("expected_start_line") or 0)
            e_ln = int(entry.get("end_line") or entry.get("expected_end_line") or 0)
            if s_ln > 0 and (e_ln <= 0 or e_ln >= s_ln) and s_ln <= frontier_line <= (e_ln or s_ln + 100000):
                full_p = str(entry.get("path") or entry.get("file_path") or "").strip()
                short_p = str(entry.get("short_name") or "").strip() or _shorten_file_name(full_p)
                if short_p:
                    return short_p, full_p or short_p
        # If past last declared file start, pick the nearest preceding file
        nearest_entry = None
        for entry in cs_index:
            if not isinstance(entry, dict):
                continue
            s_ln = int(entry.get("start_line") or entry.get("expected_start_line") or 0)
            if 0 < s_ln <= frontier_line:
                nearest_entry = entry
        if nearest_entry:
            full_p = str(nearest_entry.get("path") or nearest_entry.get("file_path") or "").strip()
            short_p = str(nearest_entry.get("short_name") or "").strip() or _shorten_file_name(full_p)
            if short_p:
                return short_p, full_p or short_p

    part_fn = str(proj.get("part_file_name") or proj.get("name") or "").strip()
    return _shorten_file_name(part_fn), part_fn


def _extract_root_cause_details(
    diag: Dict[str, Any],
    dag_nodes: Dict[str, Any],
    active_group_stage: str,
) -> str:
    """Extracts the most informative live root-cause description shown in the Rehydrate Web UI."""
    # 1. Active troubleshoot_recovery node reason
    tr_node = dag_nodes.get("troubleshoot_recovery") or {}
    if tr_node.get("is_active") or tr_node.get("status") == "active":
        tr_reason = str(tr_node.get("last_error") or tr_node.get("reason") or tr_node.get("action") or "").strip()
        if tr_reason:
            return tr_reason[:160]

    # 2. Loop diagnosis halt_reason or root_cause_category
    halt_reason = str(diag.get("halt_reason") or "").strip()
    root_cat = str(diag.get("root_cause_category") or "").strip()
    if halt_reason and root_cat not in ("", "none"):
        return halt_reason[:160]

    # 3. Recent diagnostic trace issue event
    trace = state.project_diagnostics_trace or {}
    logs = trace.get("stop_and_restart_log") or []
    if logs:
        for ev in reversed(logs[-6:]):
            etype = str(ev.get("event_type") or "")
            if etype in ("LOOP_AUTO_RECOVERY_STARTED", "MINI_MODAL_DETECTED", "MINI_MODAL_WARNING", "NODE_ERROR", "LOOP_STOPPED"):
                rsn = str(ev.get("reason") or "").strip()
                if rsn:
                    return rsn[:160]
            if etype in ("LOOP_AUTO_RECOVERED", "MINI_MODAL_RESOLVED", "LOOP_RESTARTED"):
                break

    # 4. Active group stage (e.g., G4.5b reconciling or G1.1 switching markdown file)
    if active_group_stage:
        return active_group_stage[:140]

    return halt_reason[:160] if halt_reason else ""


def _latest_trace_resolution_after(since_iso: str = "") -> Optional[Dict[str, Any]]:
    """Finds the most recent resolution/recovery trace event for enriching stall-cleared notifications."""
    trace = state.project_diagnostics_trace or {}
    logs = trace.get("stop_and_restart_log") or []
    for ev in reversed(logs[-12:]):
        etype = str(ev.get("event_type") or "")
        if etype in ("LOOP_AUTO_RECOVERED", "MINI_MODAL_RESOLVED", "LOOP_RESTARTED"):
            ev_iso = str(ev.get("timestamp_iso") or "")
            if not since_iso or not ev_iso or ev_iso >= since_iso:
                return ev
    return None


def _get_rescan_progress_dict() -> Dict[str, Any]:
    prog = getattr(state, "sequential_rescan_progress", None)
    if isinstance(prog, dict) and prog:
        return prog
    legacy = getattr(state, "sequential_rescan_status", None)
    return legacy if isinstance(legacy, dict) else {}


def _is_pipeline_running_flags() -> Tuple[bool, bool, bool, bool]:
    cap_running = bool(getattr(state, "capture_loop_running", False))
    rescan_running = bool(
        getattr(state, "is_sequential_rescan_running", False)
        or _get_rescan_progress_dict().get("is_running", False)
    )
    p0_running = False
    auto_running = False
    try:
        from routers import dag_helpers as dh
        p0_running = bool(dh.is_p0_group_running())
        auto_running = bool(dh.is_full_pipeline_running())
    except Exception:
        pass
    return cap_running, auto_running, p0_running, rescan_running


def _build_dag_groups_summary(dag_groups: Dict[str, Any]) -> List[Dict[str, Any]]:
    specs = (
        ("bundle_map_acquisition", "G1", "Map"),
        ("part_initialization", "G2", "Init"),
        ("part_capture_alignment", "G3", "Capture"),
        ("part_ocr_reproduction", "G4", "OCR & Stitch"),
        ("post_capture_analyzer", "G5", "Analyzer"),
        ("troubleshooting", "R", "Recovery"),
    )
    out: List[Dict[str, Any]] = []
    for gid, code, label in specs:
        g_obj = dag_groups.get(gid) if isinstance(dag_groups, dict) else None
        g_dict = g_obj if isinstance(g_obj, dict) else {}
        st = str(g_dict.get("status") or "idle").lower()
        prog = g_dict.get("progress") if isinstance(g_dict.get("progress"), dict) else {}
        pct = int(prog.get("percent") or (100 if st in ("completed", "done") else 0))
        stage = str(prog.get("stage") or "")
        if gid == "troubleshooting" and st not in ("active", "running", "error"):
            continue
        out.append({
            "id": gid,
            "code": code,
            "label": label,
            "status": st,
            "percent": max(0, min(100, pct)),
            "stage": stage[:140],
        })
    return out


def _build_activity_snapshot(
    *,
    is_running: bool,
    status_str: str,
    active_group_id: str,
    active_node_id: Optional[str],
    active_node_label: str,
    active_group_stage: str,
    active_group_percent: int,
    project_name: str,
    part_label: str,
    part_file_name: str,
    current_page: int,
    current_top_line: int,
    current_bottom_line: int,
    frontier_line: int,
    map_expected_lines: int,
    map_expected_frames: int,
    captured_frames_count: int,
    verified_lines_count: int,
    completion_pct: float,
    rescan_running: bool,
    rescan_prog: Dict[str, Any],
    dag_nodes: Dict[str, Any],
    mp: Dict[str, Any],
) -> Tuple[Dict[str, Any], int, bool]:
    """
    Computes:
      - structured `activity` dict explaining *exactly* what is happening right now
        (e.g. 'Map Image Capture · prompts_map.md · Line 232 of 3,434' or
        'Batch OCR · prompts.md · Frame 25/72 · Line 387 of 1,016'),
      - `effective_processing_line` to look up the active mapped file in `_map.md`,
      - `is_map_activity` flag (True during G1 map capture / map OCR).
    """
    pms_node = dag_nodes.get("part_metadata_scan") or {}
    pos_node = dag_nodes.get("map_position_verify") or {}
    mfc_node = dag_nodes.get("markdown_file_change") or {}
    bms = mp.get("bundle_map_summary") if isinstance(mp.get("bundle_map_summary"), dict) else {}

    map_fn = str(
        pms_node.get("map_file_name")
        or mp.get("map_file_name")
        or bms.get("map_file_name")
        or (f"{project_name}_map.md" if project_name and project_name not in ("Rehydrate", "Small-Fling") else "_map.md")
    ).strip()
    map_top = int(pms_node.get("map_current_top_line") or pos_node.get("current_top_line") or 0)
    map_bot = int(pms_node.get("map_current_bottom_line") or pos_node.get("current_bottom_line") or 0)
    map_eof = int(
        pms_node.get("map_eof_total_lines")
        or pos_node.get("eof_line")
        or bms.get("map_eof_total_lines")
        or bms.get("map_end_line")
        or 0
    )
    map_pg = int(pms_node.get("map_current_page") or pms_node.get("map_frames_captured") or 0)
    map_ocr_done = int(pms_node.get("ocr_frames_processed") or 0)
    map_ocr_total = int(pms_node.get("ocr_frames_total") or pms_node.get("map_frames_captured") or 0)

    is_g1 = bool(
        active_group_id == "bundle_map_acquisition"
        or active_node_id in (
            "markdown_file_change",
            "part_metadata_scan",
            "map_position_verify",
            "part_directory_structure",
            "part_codescan_index",
        )
    )
    is_g2 = bool(
        active_group_id == "part_initialization"
        or active_node_id in ("init_end", "reset_home")
    )
    is_g4 = bool(
        rescan_running
        or active_group_id == "part_ocr_reproduction"
        or active_node_id in ("batch_frames_ocr", "local_ai_ocr", "frame_ocr", "file_marker_detect", "document_assemble")
    )
    is_g5 = bool(
        active_group_id == "post_capture_analyzer"
        or active_node_id in ("markdown_tag_parser", "ast_compiler_validator", "sandbox_ide")
    )
    is_recovery = bool(
        active_node_id in ("halt_diagnostics", "troubleshoot_recovery", "auto_resume_handoff")
        or active_group_id == "troubleshooting"
    )

    if is_recovery:
        r_active_nd = dag_nodes.get(active_node_id or "troubleshoot_recovery") or {}
        stage_d = (
            active_group_stage
            or str(r_active_nd.get("telemetry_insight") or r_active_nd.get("reason") or "Running R.1->R.3 autonomous halt recovery")
        )
        proc_line = current_bottom_line or frontier_line
        return ({
            "kind": "RECOVERY",
            "label": "Auto-Recovery",
            "headline": f"Recovery Detour · {part_file_name or project_name} · Ln {proc_line:,}" if proc_line > 0 else f"Recovery Detour · {project_name}",
            "subject_file": part_file_name or map_fn,
            "top_line": current_top_line,
            "bottom_line": current_bottom_line,
            "current_line": proc_line,
            "total_lines": map_expected_lines,
            "percent": int(round(completion_pct)),
            "current_page": current_page,
            "total_pages": map_expected_frames,
            "stage_detail": stage_d[:160],
            "dag_group_code": "R",
            "dag_node_label": active_node_label,
        }, proc_line, False)

    if is_running and is_g1:
        if map_ocr_done > 0 and map_ocr_total > 0 and (
            "ocr" in active_group_stage.lower() or "ocr" in str(pms_node.get("telemetry_insight") or "").lower()
        ):
            pct_v = int(round((map_ocr_done / max(1, map_ocr_total)) * 100.0))
            return ({
                "kind": "MAP_OCR",
                "label": "Map OCR & Parse",
                "headline": f"Map OCR · {map_fn} · Frame {map_ocr_done}/{map_ocr_total} ({pct_v}%)",
                "subject_file": map_fn,
                "top_line": map_top,
                "bottom_line": map_bot,
                "current_line": map_bot or map_eof,
                "total_lines": map_eof,
                "percent": pct_v,
                "current_page": map_ocr_done,
                "total_pages": map_ocr_total,
                "stage_detail": (str(pms_node.get("telemetry_insight") or "") or active_group_stage)[:160],
                "dag_group_code": "G1",
                "dag_node_label": active_node_label,
            }, map_bot, True)
        pct_m = (
            int(round(min(100.0, (map_bot / max(1, map_eof)) * 100.0)))
            if (map_bot > 0 and map_eof > 0)
            else max(0, min(100, active_group_percent))
        )
        if map_bot > 0 and map_eof > 0:
            hl = f"Map Image Capture · {map_fn} · Line {map_bot:,} of {map_eof:,}"
        elif map_bot > 0:
            hl = f"Map Image Capture · {map_fn} · Line {map_bot:,}"
        elif map_pg > 0:
            hl = f"Map Image Capture · {map_fn} · Page {map_pg}"
        else:
            hl = f"Detecting Bundle & Map · {map_fn}"
        stage_d = (
            str(pms_node.get("telemetry_insight") or "")
            or str(pos_node.get("telemetry_insight") or "")
            or str(mfc_node.get("telemetry_insight") or "")
            or active_group_stage
        )
        return ({
            "kind": "MAP_CAPTURE",
            "label": "Map Image Capture",
            "headline": hl,
            "subject_file": map_fn,
            "top_line": map_top,
            "bottom_line": map_bot,
            "current_line": map_bot,
            "total_lines": map_eof,
            "percent": pct_m,
            "current_page": map_pg,
            "total_pages": 0,
            "stage_detail": stage_d[:160],
            "dag_group_code": "G1",
            "dag_node_label": active_node_label,
        }, map_bot, True)

    if is_running and is_g2:
        stage_d = active_group_stage or f"Calibrating EOF & returning to Line 1 ({part_file_name or project_name})"
        return ({
            "kind": "PART_INIT",
            "label": "Part Calibration",
            "headline": f"Calibrating EOF · {part_file_name or project_name}" + (f" ({map_expected_lines:,} lines)" if map_expected_lines > 0 else ""),
            "subject_file": part_file_name or project_name,
            "top_line": current_top_line,
            "bottom_line": current_bottom_line,
            "current_line": frontier_line or current_bottom_line,
            "total_lines": map_expected_lines,
            "percent": max(0, min(100, active_group_percent)),
            "current_page": current_page,
            "total_pages": map_expected_frames,
            "stage_detail": stage_d[:160],
            "dag_group_code": "G2",
            "dag_node_label": active_node_label,
        }, frontier_line or current_bottom_line, False)

    if is_running and is_g4:
        bfo = dag_nodes.get("batch_frames_ocr") or {}
        if rescan_running or active_node_id == "batch_frames_ocr":
            r_idx = int(rescan_prog.get("current_index") or bfo.get("frames_processed") or 0)
            r_tot = int(rescan_prog.get("total_frames") or bfo.get("total_frames") or captured_frames_count or 0)
            r_top = int(rescan_prog.get("current_top_line") or 0)
            r_bot = int(rescan_prog.get("current_bottom_line") or 0)
            proc_ln = r_bot or r_top or verified_lines_count or frontier_line
            pct_r = int(round((r_idx / max(1, r_tot)) * 100.0)) if r_tot > 0 else max(0, min(100, active_group_percent))
            ln_suffix = (
                f" · Line {proc_ln:,} of {map_expected_lines:,}"
                if (proc_ln > 0 and map_expected_lines > 0)
                else (f" · Line {proc_ln:,}" if proc_ln > 0 else "")
            )
            hl = f"Batch OCR · {part_file_name or project_name} · Frame {r_idx}/{r_tot}{ln_suffix}" if r_tot > 0 else f"Batch OCR · {part_file_name or project_name}{ln_suffix}"
            stage_d = (
                str(rescan_prog.get("status_message") or "")
                or str(bfo.get("telemetry_insight") or "")
                or active_group_stage
            )
            return ({
                "kind": "PART_OCR",
                "label": "Batch OCR Scan",
                "headline": hl,
                "subject_file": part_file_name or project_name,
                "top_line": r_top or current_top_line,
                "bottom_line": r_bot or current_bottom_line,
                "current_line": proc_ln,
                "total_lines": map_expected_lines,
                "percent": pct_r,
                "current_page": r_idx,
                "total_pages": r_tot,
                "stage_detail": stage_d[:160],
                "dag_group_code": "G4",
                "dag_node_label": active_node_label,
            }, proc_ln, False)

        proc_ln = verified_lines_count or frontier_line
        hl = f"Stitch & Verify · {part_file_name or project_name} · {verified_lines_count:,}/{map_expected_lines:,} lines" if map_expected_lines > 0 else f"Stitch & Verify · {part_file_name or project_name}"
        return ({
            "kind": "PART_STITCH",
            "label": "Verify & Stitch",
            "headline": hl,
            "subject_file": part_file_name or project_name,
            "top_line": current_top_line,
            "bottom_line": current_bottom_line,
            "current_line": proc_ln,
            "total_lines": map_expected_lines,
            "percent": max(0, min(100, active_group_percent or int(round(completion_pct)))),
            "current_page": captured_frames_count,
            "total_pages": map_expected_frames or captured_frames_count,
            "stage_detail": (active_group_stage or f"{active_node_label} · {verified_lines_count:,} verified lines")[:160],
            "dag_group_code": "G4",
            "dag_node_label": active_node_label,
        }, proc_ln, False)

    if is_running and is_g5:
        proc_ln = verified_lines_count or frontier_line
        return ({
            "kind": "ANALYZER",
            "label": "Analyzer & AST",
            "headline": f"Analyzer & AST · {project_name} · {active_node_label}",
            "subject_file": part_file_name or project_name,
            "top_line": current_top_line,
            "bottom_line": current_bottom_line,
            "current_line": proc_ln,
            "total_lines": map_expected_lines,
            "percent": max(0, min(100, active_group_percent)),
            "current_page": captured_frames_count,
            "total_pages": map_expected_frames or captured_frames_count,
            "stage_detail": (active_group_stage or active_node_label)[:160],
            "dag_group_code": "G5",
            "dag_node_label": active_node_label,
        }, proc_ln, False)

    if is_running:
        proc_ln = current_bottom_line or frontier_line
        if proc_ln > 0 and map_expected_lines > 0:
            hl = f"Part Image Capture · {part_file_name or project_name} ({part_label}) · Line {proc_ln:,} of {map_expected_lines:,}"
        elif proc_ln > 0:
            hl = f"Part Image Capture · {part_file_name or project_name} · Line {proc_ln:,}"
        else:
            hl = f"Part Image Capture · {part_file_name or project_name}"
        return ({
            "kind": "PART_CAPTURE",
            "label": "Part Image Capture",
            "headline": hl,
            "subject_file": part_file_name or project_name,
            "top_line": current_top_line,
            "bottom_line": current_bottom_line,
            "current_line": proc_ln,
            "total_lines": map_expected_lines,
            "percent": int(round(completion_pct)),
            "current_page": current_page or captured_frames_count,
            "total_pages": map_expected_frames,
            "stage_detail": (active_group_stage or f"{active_node_label} · Pg {current_page or captured_frames_count}")[:160],
            "dag_group_code": "G3",
            "dag_node_label": active_node_label,
        }, proc_ln, False)

    # Idle, Halted, or Completed
    proc_ln = frontier_line or current_bottom_line
    if status_str == "HALTED":
        hl_halt = (
            f"PIPELINE HALTED · {part_file_name or project_name} ({part_label}) · Line {proc_ln:,} of {map_expected_lines:,}"
            if map_expected_lines > 0
            else f"PIPELINE HALTED · {part_file_name or project_name} ({part_label})"
        )
        return ({
            "kind": "HALTED",
            "label": "PIPELINE HALTED",
            "headline": hl_halt,
            "subject_file": part_file_name or map_fn,
            "top_line": current_top_line,
            "bottom_line": current_bottom_line,
            "current_line": proc_ln,
            "total_lines": map_expected_lines,
            "percent": int(round(completion_pct)),
            "current_page": current_page or captured_frames_count,
            "total_pages": map_expected_frames,
            "stage_detail": str(active_group_stage or (state.latest_telemetry or {}).get("status_message") or "Pipeline halted — repair & resume required")[:160],
            "dag_group_code": GROUP_ID_TO_CODE.get(active_group_id, "G3"),
            "dag_node_label": active_node_label,
        }, proc_ln, False)

    kind_idle = "COMPLETED" if status_str == "COMPLETED" else "IDLE"
    lbl_idle = "Completed" if kind_idle == "COMPLETED" else "Standby"
    if kind_idle == "COMPLETED":
        hl_idle = f"Completed · {part_file_name or project_name} · {proc_ln:,}/{map_expected_lines or proc_ln:,} lines"
    elif part_file_name:
        hl_idle = f"Standby · {part_file_name}" + (f" · Line {proc_ln:,} of {map_expected_lines:,}" if (proc_ln > 0 and map_expected_lines > 0) else "")
    else:
        hl_idle = "Standby · No active scan running"
    return ({
        "kind": kind_idle,
        "label": lbl_idle,
        "headline": hl_idle,
        "subject_file": part_file_name or map_fn,
        "top_line": current_top_line,
        "bottom_line": current_bottom_line,
        "current_line": proc_ln,
        "total_lines": map_expected_lines,
        "percent": int(round(completion_pct)),
        "current_page": current_page or captured_frames_count,
        "total_pages": map_expected_frames,
        "stage_detail": str(active_group_stage or (state.latest_telemetry or {}).get("status_message") or "Ready")[:160],
        "dag_group_code": GROUP_ID_TO_CODE.get(active_group_id, ""),
        "dag_node_label": active_node_label,
    }, proc_ln, False)


def _normalize_anchor_text(raw: Any) -> str:
    txt = str(raw or "").strip().lower()
    if not txt:
        return ""
    return " ".join(txt.split())


def _parse_iso_epoch_s(iso_str: Any) -> Optional[float]:
    raw = str(iso_str or "").strip()
    if not raw:
        return None
    try:
        return datetime.fromisoformat(raw.replace("Z", "+00:00")).timestamp()
    except Exception:
        return None


def _is_wrap_frame(frame: Dict[str, Any]) -> bool:
    wt = frame.get("wrap_telemetry")
    if isinstance(wt, dict) and wt.get("is_zero_gutter"):
        return True
    if frame.get("is_wrapped_continuation"):
        return True
    fid = str(frame.get("frame_id") or "").lower()
    if "_wrap" in fid:
        return True
    top_l = int(frame.get("top_line") or 0)
    bot_l = int(frame.get("bottom_line") or 0)
    return bool(top_l > 0 and top_l == bot_l and isinstance(wt, dict) and (wt.get("pd_from_parent") or wt.get("wrap_subpage")))


def _sort_frames_chronological(frames: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    def _key(f: Dict[str, Any]) -> Tuple[int, str, int, str]:
        pg = int(f.get("page_index") or 0)
        ts = str(f.get("created_at") or "")
        top = int(f.get("top_line") or 0)
        fid = str(f.get("frame_id") or "")
        return (pg if pg > 0 else 10**9, ts, top, fid)
    return sorted(frames, key=_key)


def assess_text_capture_health(
    ordered_frames: List[Dict[str, Any]],
    *,
    is_running: bool = False,
    capture_expected_now: bool = False,
    orch_state: Optional[Dict[str, Any]] = None,
    sec_since_last_frame: Optional[float] = None,
    capture_threshold_s: float = 60.0,
) -> Tuple[Dict[str, Any], Dict[str, Dict[str, Any]]]:
    """
    Precisely verifies whether real text is being captured across BOTH:
      1. Line-number tracking (gutter continuity, leading/skipped line gaps, frozen duplicate
         line ranges, missing/unreadable gutter, zero-line OCR output).
      2. Word-wrap text tracking (zero-gutter `wrap_telemetry`: frozen viewport/text anchors,
         empty/missing wrapped text, and zero-overlap continuity breaks).

    Returns `(aggregate_health_dict, per_frame_diag_by_frame_id)`.
    """
    orch = orch_state if isinstance(orch_state, dict) else {}
    live_char_mode = bool(orch.get("character_tracking_mode"))
    live_wrap_parent = int(orch.get("live_wrap_parent_line") or 0)
    live_wrap_pd = int(orch.get("live_wrap_pd_from_parent") or 0)
    live_wrap_top = str(orch.get("live_wrap_top_anchor") or "").strip()
    live_wrap_bot = str(orch.get("live_wrap_bottom_anchor") or "").strip()

    per_frame: Dict[str, Dict[str, Any]] = {}
    tail = ordered_frames[-40:] if len(ordered_frames) > 40 else list(ordered_frames)

    gap_count = 0
    frozen_count = 0
    empty_text_count = 0
    wrap_overlap_loss_count = 0
    line_frames_seen = 0
    wrap_frames_seen = 0
    line_issues_recent = 0
    wrap_issues_recent = 0
    affected_ids: List[str] = []

    prev_f: Optional[Dict[str, Any]] = None
    prev_ts_s: Optional[float] = None

    for idx, f in enumerate(tail):
        fid = str(f.get("frame_id") or f"idx_{idx}")
        pg = int(f.get("page_index") or 0)
        top_l = int(f.get("top_line") or 0)
        bot_l = int(f.get("bottom_line") or 0)
        ext_cnt = int(f.get("extracted_line_count") or 0)
        f_status = str(f.get("status") or "").lower()
        model_used = str(f.get("model_used") or "").lower()
        wt = f.get("wrap_telemetry") if isinstance(f.get("wrap_telemetry"), dict) else {}
        is_wrap = _is_wrap_frame(f)
        vhash = str(f.get("viewport_hash") or wt.get("viewport_hash") or "").strip()
        chash = str(f.get("content_hash") or wt.get("content_hash") or "").strip()

        cur_ts_s = _parse_iso_epoch_s(f.get("created_at"))
        delta_s: Optional[float] = None
        if cur_ts_s is not None and prev_ts_s is not None:
            diff = cur_ts_s - prev_ts_s
            if 0.0 <= diff < 86400.0:
                delta_s = round(diff, 1)

        frame_state = "ok"
        issue_code = "none"
        issue_msg = ""
        gap_before = 0
        gap_from = 0
        gap_to = 0

        if is_wrap:
            wrap_frames_seen += 1
            parent_ln = int(wt.get("parent_line") or top_l or live_wrap_parent or 0)
            pd_val = int(wt.get("pd_from_parent") or 0)
            stamp = str(wt.get("place_stamp") or (f"L{parent_ln}+PD{pd_val}" if parent_ln > 0 else "WRAP"))
            top_anc = str(wt.get("top_text_anchor") or "").strip()
            bot_anc = str(wt.get("bottom_text_anchor") or "").strip()
            norm_top = _normalize_anchor_text(top_anc)
            norm_bot = _normalize_anchor_text(bot_anc)
            vis_rows = wt.get("visual_text_lines_count")
            overlap_rows = wt.get("stitch_overlap_rows")
            cont_verified = wt.get("continuity_verified")
            anc_matched = wt.get("anchor_matched")

            # 1) Empty / missing wrapped text detection
            explicit_zero_rows = (vis_rows is not None and int(vis_rows) == 0)
            missing_all_wrap_text = bool(
                wt.get("is_zero_gutter")
                and not norm_top
                and not norm_bot
                and ext_cnt == 0
                and not chash
                and (vis_rows is None or int(vis_rows) == 0)
            )
            if explicit_zero_rows or missing_all_wrap_text:
                frame_state = "not_capturing"
                issue_code = "wrap_text_empty"
                issue_msg = f"No word-wrap text captured on {stamp} (empty/unreadable viewport)"
                empty_text_count += 1
                wrap_issues_recent += 1

            # 2) Frozen / duplicate word-wrap viewport detection
            if prev_f is not None and _is_wrap_frame(prev_f):
                p_wt = prev_f.get("wrap_telemetry") if isinstance(prev_f.get("wrap_telemetry"), dict) else {}
                p_parent = int(p_wt.get("parent_line") or prev_f.get("top_line") or 0)
                if p_parent == parent_ln:
                    p_vhash = str(prev_f.get("viewport_hash") or p_wt.get("viewport_hash") or "").strip()
                    p_chash = str(prev_f.get("content_hash") or p_wt.get("content_hash") or "").strip()
                    p_top = _normalize_anchor_text(p_wt.get("top_text_anchor"))
                    p_bot = _normalize_anchor_text(p_wt.get("bottom_text_anchor"))
                    same_hash = bool((vhash and p_vhash and vhash == p_vhash) or (chash and p_chash and chash == p_chash))
                    same_anchors = bool(norm_top and p_top and norm_top == p_top and norm_bot and p_bot and norm_bot == p_bot)
                    if same_hash or same_anchors:
                        frame_state = "not_capturing"
                        issue_code = "wrap_text_frozen"
                        issue_msg = f"Word-wrap text frozen on {stamp} (identical text/viewport — not advancing)"
                        frozen_count += 1
                        wrap_issues_recent += 1
                    elif frame_state == "ok" and (
                        cont_verified is False
                        or (overlap_rows is not None and int(overlap_rows) == 0 and anc_matched is False)
                    ):
                        frame_state = "warning"
                        issue_code = "wrap_overlap_lost"
                        issue_msg = f"Word-wrap overlap lost on {stamp} (0 matching text rows with previous page)"
                        wrap_overlap_loss_count += 1
                        wrap_issues_recent += 1
        else:
            line_frames_seen += 1
            # 1) Missing / unreadable gutter lines on a non-wrap frame
            # Note: raw disk-only map stubs (`disk_stub_no_meta=True`) don't have parsed gutter
            # metadata in their filename; don't falsely treat them as blank/obstructed screens!
            if top_l <= 0 and bot_l <= 0:
                if bool(f.get("is_map_frame") and f.get("disk_stub_no_meta")):
                    frame_state = "ok"
                    issue_code = "none"
                    issue_msg = ""
                else:
                    frame_state = "not_capturing"
                    issue_code = "missing_gutter_line"
                    issue_msg = f"No gutter line numbers detected on Pg {pg or idx + 1} (blank/obstructed screen)"
                    empty_text_count += 1
                    line_issues_recent += 1
            else:
                # 2) Post-OCR frame with 0 extracted lines
                ocr_already_ran = (
                    f_status in ("processed", "verified")
                    and model_used not in ("", "deferred_fast_capture", "fast_burst", "fast_capture", "capture_only")
                    and "deferred" not in model_used
                )
                if ocr_already_ran and ext_cnt <= 0:
                    frame_state = "not_capturing"
                    issue_code = "empty_ocr_text"
                    issue_msg = f"OCR captured 0 text lines on Pg {pg or idx + 1} (Ln {top_l}–{bot_l})"
                    empty_text_count += 1
                    line_issues_recent += 1

                # 3) Line continuity & frozen-range checks against previous frame
                if prev_f is not None:
                    p_is_wrap = _is_wrap_frame(prev_f)
                    p_wt = prev_f.get("wrap_telemetry") if isinstance(prev_f.get("wrap_telemetry"), dict) else {}
                    p_top = int(prev_f.get("top_line") or 0)
                    p_bot = int(p_wt.get("parent_line") or prev_f.get("bottom_line") or p_top) if p_is_wrap else int(prev_f.get("bottom_line") or 0)

                    if p_bot > 0 and top_l > p_bot + 1:
                        gap_before = top_l - p_bot - 1
                        gap_from = p_bot + 1
                        gap_to = top_l - 1
                        gap_count += 1
                        line_issues_recent += 1
                        if frame_state == "ok":
                            frame_state = "warning"
                            issue_code = "line_gap"
                            issue_msg = f"Skipped {gap_before} line{'s' if gap_before != 1 else ''}: Ln {gap_from}→{gap_to} missing"
                    elif not p_is_wrap and p_top > 0 and p_bot > 0 and top_l == p_top and bot_l == p_bot:
                        p_vhash = str(prev_f.get("viewport_hash") or "").strip()
                        p_chash = str(prev_f.get("content_hash") or "").strip()
                        hash_mismatch = bool((vhash and p_vhash and vhash != p_vhash) or (chash and p_chash and chash != p_chash))
                        if not hash_mismatch:
                            frame_state = "not_capturing"
                            issue_code = "frozen_line_range"
                            issue_msg = f"Line range frozen at Ln {top_l}–{bot_l} across consecutive frames"
                            frozen_count += 1
                            line_issues_recent += 1
                elif pg == 1 and top_l > 1:
                    gap_before = top_l - 1
                    gap_from = 1
                    gap_to = top_l - 1
                    gap_count += 1
                    line_issues_recent += 1
                    if frame_state == "ok":
                        frame_state = "warning"
                        issue_code = "line_gap"
                        issue_msg = f"Missing leading lines Ln 1→{top_l - 1}"

        if frame_state != "ok":
            affected_ids.append(fid)

        per_frame[fid] = {
            "text_capture_status": frame_state,
            "text_capture_issue_code": issue_code,
            "text_capture_issue": issue_msg,
            "gap_before_lines": gap_before,
            "gap_from_line": gap_from,
            "gap_to_line": gap_to,
            "delta_seconds": delta_s,
            "is_wrap_frame": is_wrap,
        }
        prev_f = f
        if cur_ts_s is not None:
            prev_ts_s = cur_ts_s

    # Determine tracking mode
    latest_f = tail[-1] if tail else None
    latest_diag = per_frame.get(str(latest_f.get("frame_id") or f"idx_{len(tail) - 1}")) if latest_f else None
    latest_is_wrap = bool(latest_f and _is_wrap_frame(latest_f))
    latest_wt = (latest_f.get("wrap_telemetry") if isinstance(latest_f, dict) and isinstance(latest_f.get("wrap_telemetry"), dict) else {})

    if live_char_mode or latest_is_wrap:
        tracking_mode = "hybrid" if line_frames_seen > 0 else "word_wrap"
    elif wrap_frames_seen > 0 and line_frames_seen > 0:
        tracking_mode = "hybrid"
    elif line_frames_seen > 0:
        tracking_mode = "line_number"
    else:
        tracking_mode = "idle"

    latest_line_range = ""
    wrap_place_stamp = ""
    wrap_top_anchor = live_wrap_top
    wrap_bottom_anchor = live_wrap_bot
    wrap_overlap_rows: Optional[int] = None

    if latest_f:
        l_top = int(latest_f.get("top_line") or 0)
        l_bot = int(latest_f.get("bottom_line") or 0)
        if latest_is_wrap:
            p_ln = int(latest_wt.get("parent_line") or l_top or live_wrap_parent or 0)
            pd_n = int(latest_wt.get("pd_from_parent") or live_wrap_pd or 0)
            wrap_place_stamp = str(latest_wt.get("place_stamp") or (f"L{p_ln}+PD{pd_n}" if p_ln > 0 else "WRAP"))
            latest_line_range = f"Wrap {wrap_place_stamp}"
            wrap_top_anchor = str(latest_wt.get("top_text_anchor") or wrap_top_anchor or "").strip()[:120]
            wrap_bottom_anchor = str(latest_wt.get("bottom_text_anchor") or wrap_bottom_anchor or "").strip()[:120]
            if latest_wt.get("stitch_overlap_rows") is not None:
                wrap_overlap_rows = int(latest_wt["stitch_overlap_rows"])
        elif l_top > 0:
            latest_line_range = f"Ln {l_top:,}–{l_bot:,}" if l_bot >= l_top else f"Ln {l_top:,}"
    elif live_char_mode and live_wrap_parent > 0:
        wrap_place_stamp = f"L{live_wrap_parent}+PD{live_wrap_pd}"
        latest_line_range = f"Wrap {wrap_place_stamp}"

    # Overall status & persistent active-capture alarm flag
    latest_not_capturing = bool(latest_diag and latest_diag.get("text_capture_status") == "not_capturing")
    latest_warning = bool(latest_diag and latest_diag.get("text_capture_status") == "warning")
    capture_timed_out = bool(
        is_running
        and capture_expected_now
        and sec_since_last_frame is not None
        and float(sec_since_last_frame) >= float(capture_threshold_s)
    )

    if not tail and not is_running:
        overall_status = "idle"
        overall_code = "none"
        summary = "Standby · No frames captured yet"
    elif latest_not_capturing:
        overall_status = "not_capturing"
        overall_code = str(latest_diag.get("text_capture_issue_code") or "not_capturing")
        summary = str(latest_diag.get("text_capture_issue") or "Text is not being captured")
    elif capture_timed_out:
        overall_status = "not_capturing"
        overall_code = "capture_stalled"
        summary = f"No new text captured for {_format_duration_short(float(sec_since_last_frame or 0))} ({latest_line_range or 'active scan'})"
    elif latest_warning:
        overall_status = "warning"
        overall_code = str(latest_diag.get("text_capture_issue_code") or "warning")
        summary = str(latest_diag.get("text_capture_issue") or "Text continuity warning on latest capture")
    elif gap_count > 0 or frozen_count > 0 or empty_text_count > 0 or wrap_overlap_loss_count > 0:
        overall_status = "warning"
        if gap_count > 0:
            overall_code = "line_gap"
            summary = f"Latest advancing ({latest_line_range}), but {gap_count} line gap{'s' if gap_count != 1 else ''} detected in recent captures"
        elif frozen_count > 0:
            overall_code = "wrap_text_frozen" if wrap_issues_recent > 0 else "frozen_line_range"
            summary = f"Latest advancing ({latest_line_range}), with {frozen_count} duplicate/frozen frame{'s' if frozen_count != 1 else ''} earlier"
        else:
            overall_code = "wrap_overlap_lost" if wrap_overlap_loss_count > 0 else "empty_ocr_text"
            summary = f"Latest advancing ({latest_line_range}), with {empty_text_count + wrap_overlap_loss_count} recent capture alert(s)"
    else:
        overall_status = "ok"
        overall_code = "none"
        mode_tag = f"Word-wrap {wrap_place_stamp}" if (tracking_mode == "word_wrap" and wrap_place_stamp) else (latest_line_range or "Ready")
        summary = f"Capturing text cleanly · {mode_tag} · 0 gaps"

    line_tracking_ok = bool(line_issues_recent == 0 and overall_code not in ("missing_gutter_line", "empty_ocr_text", "frozen_line_range", "line_gap"))
    wrap_tracking_ok = bool(wrap_issues_recent == 0 and overall_code not in ("wrap_text_frozen", "wrap_text_empty", "wrap_overlap_lost"))

    aggregate = {
        "status": overall_status,
        "is_capturing_text": overall_status in ("ok", "warning"),
        "tracking_mode": tracking_mode,
        "line_tracking_ok": line_tracking_ok,
        "wrap_tracking_ok": wrap_tracking_ok,
        "issue_code": overall_code,
        "summary": summary[:200],
        "gap_count": gap_count,
        "frozen_count": frozen_count,
        "empty_text_count": empty_text_count,
        "wrap_overlap_loss_count": wrap_overlap_loss_count,
        "frames_checked": len(tail),
        "latest_line_range": latest_line_range,
        "wrap_place_stamp": wrap_place_stamp,
        "wrap_top_anchor": wrap_top_anchor,
        "wrap_bottom_anchor": wrap_bottom_anchor,
        "wrap_overlap_rows": wrap_overlap_rows,
        "affected_frame_ids": affected_ids[-15:],
        "latest_frame_not_capturing": latest_not_capturing,
    }
    return aggregate, per_frame


def _detect_unexpected_pipeline_halt(
    *,
    is_running: bool,
    is_complete: bool,
    bundle_completed: bool,
    was_running_prev: bool,
    same_monitored_part: bool,
    orch: Dict[str, Any],
    diag: Dict[str, Any],
    dag_nodes: Dict[str, Any],
    dag_groups: Dict[str, Any],
    proj: Dict[str, Any],
    frontier_line: int,
    map_expected_lines: int,
    part_label: str,
    part_file_name: str,
) -> Tuple[bool, str, str, str, str]:
    """
    Detects when the DAG pipeline has unexpectedly HALTED / FAILED (not intentionally stopped by the
    user and not completed), returning `(is_halted, halted_node_id, halted_node_label, halt_error, halt_context)`.
    """
    if bool(orch.get("user_stopped_pipeline")) or bool(orch.get("scan_aborted")):
        return False, "", "", "", ""

    # 0. Explicit Teams PIN Incorrect / Lockout Guard halt (ALWAYS severe halt — stops automated input,
    # even if a previous project/part in the DB was already marked complete!)
    pin_guard = orch.get("teams_pin_lockout_guard") if isinstance(orch.get("teams_pin_lockout_guard"), dict) else {}
    pin_lockout_halted = bool(pin_guard.get("locked") or orch.get("teams_pin_incorrect_halted"))
    if pin_lockout_halted:
        pin_err = str(
            pin_guard.get("failure_reason")
            or orch.get("halt_reason")
            or "Teams rejected PIN ('Incorrect PIN') — automated input stopped after 1 try"
        ).strip()[:200]
        ctx_pin = (
            f"{part_label} ({part_file_name or 'active part'}) · Recovery / Teams PIN: {pin_err}"
            if part_file_name
            else f"Recovery / Teams PIN: {pin_err}"
        )
        return True, "troubleshoot_recovery", "Recovery / Teams PIN", pin_err, ctx_pin[:220]

    if is_running or is_complete or bundle_completed:
        return False, "", "", "", ""

    pid = str(proj.get("id") or "")
    has_active_project = bool(pid)

    # 1. Explicit unexpected halt state recorded by worker / orchestration
    explicit_halted = bool(
        orch.get("pipeline_halted_unexpectedly")
        or str(orch.get("status") or "").upper() in ("HALTED", "ERROR")
        or (orch.get("manual_attention_required") and str(orch.get("halt_reason") or "").strip())
    )
    # 2. Failed/aborted/errored DAG node on an active incomplete project (e.g. `frame_acquire`: "Preempted by Node init_end")
    failed_nid = ""
    failed_nerr = ""
    if has_active_project:
        for nid in (
            "frame_acquire",
            "init_end",
            "reset_home",
            "part_gutter_align",
            "part_wrap_align",
            "part_gap_backtrack",
            "arrow_down",
            "verification_trigger",
            "batch_frames_ocr",
            "document_assemble",
            "markdown_file_change",
            "part_metadata_scan",
        ):
            nd = dag_nodes.get(nid)
            if not isinstance(nd, dict):
                continue
            nst = str(nd.get("status") or "").lower()
            nerr = str(nd.get("error") or "").strip()
            if nst in ("error", "failed", "aborted") or nerr:
                failed_nid = nid
                failed_nerr = nerr or f"Node '{NODE_FRIENDLY_LABELS.get(nid, nid)}' entered {nst.upper()} state"
                break

    # 3. Failed DAG group on an active incomplete project
    failed_gid = ""
    failed_gerr = ""
    if has_active_project and not failed_nid:
        for gid in ("part_capture_alignment", "part_initialization", "part_ocr_reproduction", "bundle_map_acquisition", "post_capture_analyzer"):
            gobj = dag_groups.get(gid)
            if not isinstance(gobj, dict):
                continue
            gst = str(gobj.get("status") or "").lower()
            gprog = gobj.get("progress") if isinstance(gobj.get("progress"), dict) else {}
            gerr = str(gobj.get("error") or gprog.get("error") or "").strip()
            if gst in ("error", "failed") or gerr:
                failed_gid = gid
                failed_gerr = gerr or str(gprog.get("stage") or f"DAG group '{gid}' failed")
                break

    # 4. Sudden unexpected RUNNING -> IDLE drop mid-part before reaching `_map.md` EOF
    sudden_drop = bool(
        was_running_prev
        and same_monitored_part
        and has_active_project
        and map_expected_lines > 0
        and frontier_line < max(1, map_expected_lines - 4)
    )

    if not (explicit_halted or failed_nid or failed_gid or sudden_drop):
        return False, "", "", "", ""

    halted_nid = str(orch.get("halted_node_id") or failed_nid or failed_gid or "frame_acquire")
    halted_label = NODE_FRIENDLY_LABELS.get(halted_nid, halted_nid)
    halt_err = str(
        orch.get("halt_reason")
        or failed_nerr
        or failed_gerr
        or diag.get("halt_reason")
        or (f"Pipeline exited unexpectedly at Ln {frontier_line:,}/{map_expected_lines:,}" if sudden_drop else "Pipeline halted unexpectedly")
    ).strip()[:200]
    ctx = (
        f"{part_label} ({part_file_name or 'active part'}) · Ln {frontier_line:,}/{map_expected_lines:,} · {halted_label}: {halt_err}"
        if map_expected_lines > 0
        else f"{part_label} ({part_file_name or 'active part'}) · {halted_label}: {halt_err}"
    )
    return True, halted_nid, halted_label, halt_err, ctx[:220]


def evaluate_data_driven_progress(
    now_mono: Optional[float] = None,
    *,
    readonly: bool = False,
) -> Dict[str, Any]:
    """
    Evaluates live capture and DAG advancement against `_map.md` expectations.
    Tracks BOTH:
      1. Image capture advancement (`image_capture_stalled`)
      2. Overall data-driven DAG process advancement (`process_stalled`)
    """
    t_mono = time.monotonic() if now_mono is None else float(now_mono)
    cur_sid = get_current_session_id()
    cur_sess = session_manager.get_session(cur_sid)
    cur_sess_name = cur_sess.name if cur_sess else ("Capture" if cur_sid == DEFAULT_SESSION_ID else cur_sid)

    diag = state.get_loop_diagnosis()
    proj = db.get_active_project() or {}
    tel = state.latest_telemetry or {}
    dag = state.dag_state or {}
    dag_nodes = dag.get("nodes") or {}
    dag_groups = dag.get("groups") or {}

    cap_running, auto_running, p0_running, rescan_running = _is_pipeline_running_flags()

    active_node_id = dag.get("current_active_node")
    if not active_node_id:
        for nid, n_obj in dag_nodes.items():
            if isinstance(n_obj, dict) and (n_obj.get("is_active") or n_obj.get("status") == "active"):
                active_node_id = nid
                break

    active_group_id = ""
    active_group_stage = ""
    active_group_percent = 0
    for gid in ("part_ocr_reproduction", "part_capture_alignment", "bundle_map_acquisition", "part_initialization", "post_capture_analyzer", "troubleshooting"):
        g_obj = dag_groups.get(gid) or {}
        if g_obj.get("status") in ("active", "running"):
            active_group_id = gid
            prog = g_obj.get("progress") or {}
            active_group_stage = str(prog.get("stage") or "")
            active_group_percent = int(prog.get("percent") or 0)
            break

    is_running = bool(cap_running or auto_running or p0_running or rescan_running or active_node_id)

    pid = str(proj.get("id") or state.get_current_project_id() or "")
    mp = state.multipart_bundle_state or {}
    part_hdr = tel.get("part_header_metadata") or state.orchestration_state.get("part_header_metadata") or {}
    bms_early = mp.get("bundle_map_summary") if isinstance(mp.get("bundle_map_summary"), dict) else {}
    pms_early = dag_nodes.get("part_metadata_scan") or {}
    raw_map_stem = re.sub(
        r"(?:[_\-\s]+map)?\.(?:md|markdown|txt)$",
        "",
        str(pms_early.get("map_file_name") or mp.get("map_file_name") or bms_early.get("map_file_name") or "").strip(),
        flags=re.IGNORECASE,
    ).strip(" _-.")
    project_name = str(
        proj.get("bundle_name")
        or part_hdr.get("bundle_name")
        or mp.get("bundle_name")
        or mp.get("base_prefix")
        or bms_early.get("bundle_name")
        or mp.get("folder_name")
        or proj.get("name")
        or raw_map_stem
        or "Rehydrate"
    ).strip()
    part_number = int(proj.get("part_number") or part_hdr.get("part_number") or mp.get("current_part") or 1)
    total_parts = int(proj.get("total_parts") or part_hdr.get("total_parts") or mp.get("total_parts") or 1)
    part_file_name = str(
        proj.get("part_file_name")
        or part_hdr.get("file_name")
        or mp.get("active_file_name")
        or proj.get("name")
        or ""
    ).strip()
    part_label = f"Part {part_number}/{total_parts}" if total_parts > 1 else f"Part {part_number}"

    frontier_line = int(diag.get("frontier_line") or 0)
    current_top_line = int(tel.get("current_top_line") or 0)
    current_bottom_line = int(tel.get("current_bottom_line") or frontier_line or 0)
    current_page = int(tel.get("current_page") or diag.get("captured_frames_count") or 0)
    captured_frames_count = int(diag.get("captured_frames_count") or len(state.captured_frames))
    verified_lines_count = int(diag.get("verified_lines_count") or len(state.document_lines))
    last_frame_id = str(diag.get("last_frame_id") or "")
    sec_since_last_frame = diag.get("seconds_since_last_frame")

    # `_map.md` data-driven expectations (guard `part_hdr` against stale metadata from a prior project)
    part_hdr_matches = bool(
        isinstance(part_hdr, dict)
        and part_hdr
        and (
            not part_file_name
            or not part_hdr.get("file_name")
            or str(part_hdr.get("file_name")).strip().lower() == part_file_name.lower()
        )
    )
    map_expected_lines = int(
        (part_hdr.get("expected_markdown_lines") if part_hdr_matches else 0)
        or proj.get("declared_part_lines")
        or proj.get("target_total_lines")
        or diag.get("target_total_lines")
        or 0
    )
    cs_index = _collect_part_codescan_index(proj, tel, mp)
    map_expected_files = int(
        (dag_nodes.get("file_marker_detect") or {}).get("files_in_part")
        or (tel.get("current_scan_page") or {}).get("files_in_part")
        or (len(cs_index) if isinstance(cs_index, list) else 0)
        or 0
    )
    viewport_lines = max(18, int(state.orchestration_state.get("viewport_lines") or 22))
    map_expected_frames = int(math.ceil(map_expected_lines / float(viewport_lines))) if map_expected_lines > 0 else 0
    completion_pct = float(diag.get("completion_percent") or 0.0)

    active_node_label = NODE_FRIENDLY_LABELS.get(str(active_node_id or ""), str(active_node_id or "Standby"))
    rescan_prog = _get_rescan_progress_dict()

    g3_cfg = (dag_groups.get("part_capture_alignment") or {}).get("config") or {}
    exec_mode = str(g3_cfg.get("execution_mode") or "decoupled_burst")
    capture_threshold_s = float(
        monitor_config["capture_delay_threshold_burst_s"]
        if exec_mode == "decoupled_burst"
        else monitor_config["capture_delay_threshold_coupled_s"]
    )
    dag_step_threshold_s = float(monitor_config.get("dag_step_delay_threshold_s", 120.0) or 120.0)

    rescan_idx = int(rescan_prog.get("current_index") or 0)
    rescan_ocr_done = int(rescan_prog.get("ocr_scanned_count") or 0)
    bfo_frames_done = int((dag_nodes.get("batch_frames_ocr") or {}).get("frames_processed") or 0)
    vt_fills_done = int((dag_nodes.get("verification_trigger") or {}).get("surgical_fills_count") or 0)
    live_wrap_pd = int(state.orchestration_state.get("live_wrap_pd_from_parent") or 0)
    rescan_last_pm = rescan_prog.get("last_progress_mono")
    capture_sig = (pid, captured_frames_count, last_frame_id, frontier_line)
    process_sig = (
        pid,
        part_number,
        str(active_node_id or ""),
        active_group_id,
        active_group_stage,
        active_group_percent,
        captured_frames_count,
        verified_lines_count,
        rescan_idx,
        rescan_ocr_done,
        bfo_frames_done,
        vt_fills_done,
        live_wrap_pd,
        frontier_line,
    )

    project_part_key = (pid, part_number)
    was_running_prev = bool(monitor_runtime.get("was_running"))
    same_monitored_part_pre = (monitor_runtime.get("last_project_part_key") == project_part_key)
    part_switched = bool(
        is_running
        and was_running_prev
        and monitor_runtime.get("last_project_part_key") is not None
        and monitor_runtime.get("last_project_part_key") != project_part_key
    )

    if not readonly:
        if is_running and (not monitor_runtime["was_running"] or part_switched):
            # Fresh run/resume OR transition to a new part in the bundle: reset watermarks cleanly
            # so prior idle/overnight timestamps from another part never trigger false stalls.
            monitor_runtime["was_running"] = True
            monitor_runtime["run_started_mono"] = t_mono
            monitor_runtime["last_project_part_key"] = project_part_key
            monitor_runtime["last_capture_sig"] = capture_sig
            monitor_runtime["last_capture_advance_mono"] = t_mono
            monitor_runtime["last_process_sig"] = process_sig
            monitor_runtime["last_process_advance_mono"] = t_mono
        elif not is_running:
            monitor_runtime["was_running"] = False
            monitor_runtime["last_project_part_key"] = project_part_key
            monitor_runtime["last_capture_sig"] = capture_sig
            monitor_runtime["last_process_sig"] = process_sig
        else:
            monitor_runtime["last_project_part_key"] = project_part_key
            if capture_sig != monitor_runtime["last_capture_sig"]:
                monitor_runtime["last_capture_sig"] = capture_sig
                monitor_runtime["last_capture_advance_mono"] = t_mono
            if process_sig != monitor_runtime["last_process_sig"]:
                monitor_runtime["last_process_sig"] = process_sig
                monitor_runtime["last_process_advance_mono"] = t_mono
            elif (
                rescan_running
                and isinstance(rescan_last_pm, (int, float))
                and float(rescan_last_pm) > float(monitor_runtime["last_process_advance_mono"] or 0.0)
                and float(rescan_last_pm) <= t_mono
            ):
                monitor_runtime["last_process_advance_mono"] = float(rescan_last_pm)

    same_monitored_part = (monitor_runtime.get("last_project_part_key") == project_part_key)
    if readonly and not same_monitored_part:
        capture_idle_s = 0.0
        process_idle_s = 0.0
        run_elapsed_s = float(diag.get("stall_seconds") or 0.0) if diag.get("is_stalled") else 0.0
    else:
        capture_idle_s = max(0.0, t_mono - float(monitor_runtime["last_capture_advance_mono"] or t_mono)) if is_running else 0.0
        process_idle_s = max(0.0, t_mono - float(monitor_runtime["last_process_advance_mono"] or t_mono)) if is_running else 0.0
        run_elapsed_s = max(0.0, t_mono - float(monitor_runtime["run_started_mono"] or t_mono)) if is_running else 0.0

    # Also incorporate persisted diagnosis stall age when backend was already mid-stall,
    # bounded by run_elapsed_s during the initial part-switch/resume grace window so stale
    # historical timestamps from a prior session never fire spurious multi-hour alerts.
    diag_stalled = bool(diag.get("is_stalled"))
    raw_diag_stall_s = float(diag.get("stall_seconds") or 0.0)
    diag_stall_s = (
        raw_diag_stall_s
        if (diag_stalled and run_elapsed_s >= dag_step_threshold_s)
        else (min(raw_diag_stall_s, run_elapsed_s) if diag_stalled else 0.0)
    )

    # Determine whether image capture is currently expected to be advancing toward `_map.md` line count
    in_post_capture_phase = bool(
        rescan_running
        or active_group_id in ("part_ocr_reproduction", "post_capture_analyzer", "bundle_map_acquisition")
        or (active_node_id in POST_CAPTURE_NODES)
    )
    capture_expected_now = bool(
        is_running
        and cap_running
        and not in_post_capture_phase
        and (map_expected_lines <= 0 or frontier_line < max(1, map_expected_lines - 3))
    )

    # Effective capture stall check (respects `_map.md` target lines + execution mode cadence;
    # suppressed cleanly in post-capture phases like G4 OCR where no new screenshots are expected!)
    eff_capture_delay_s = capture_idle_s if capture_expected_now else 0.0
    if capture_expected_now and sec_since_last_frame is not None and run_elapsed_s >= capture_threshold_s:
        eff_capture_delay_s = max(capture_idle_s, min(float(sec_since_last_frame), run_elapsed_s))
    image_capture_stalled = bool(capture_expected_now and eff_capture_delay_s >= capture_threshold_s)

    # Precise text-capture verification across BOTH line-number continuity and word-wrap text tracking
    mem_frames_for_pid = [
        f for f in state.captured_frames.values()
        if isinstance(f, dict) and (not pid or not f.get("project_id") or f.get("project_id") == pid)
    ]
    ordered_mem_frames = _sort_frames_chronological(mem_frames_for_pid)
    text_capture_health, _ = assess_text_capture_health(
        ordered_mem_frames,
        is_running=is_running,
        capture_expected_now=capture_expected_now,
        orch_state=state.orchestration_state,
        sec_since_last_frame=eff_capture_delay_s if capture_expected_now else None,
        capture_threshold_s=capture_threshold_s,
    )
    text_not_capturing_active = bool(
        capture_expected_now
        and text_capture_health.get("latest_frame_not_capturing")
        and text_capture_health.get("issue_code") in (
            "wrap_text_frozen",
            "wrap_text_empty",
            "frozen_line_range",
            "missing_gutter_line",
            "empty_ocr_text",
        )
    )

    # Effective data-driven DAG process stall check (tracks G1..G5 node/stage advancement vs `_map.md`)
    eff_process_delay_s = max(process_idle_s, diag_stall_s)
    process_stalled = bool(
        is_running
        and (
            process_idle_s >= dag_step_threshold_s
            or (diag_stalled and diag_stall_s >= dag_step_threshold_s)
        )
    )

    stall_detected = bool(is_running and (image_capture_stalled or process_stalled or text_not_capturing_active))
    if text_not_capturing_active and not image_capture_stalled and not process_stalled:
        stall_source = "text_not_capturing"
    elif image_capture_stalled and process_stalled:
        stall_source = "both"
    elif image_capture_stalled:
        stall_source = "image_capture"
    elif process_stalled:
        stall_source = "data_driven_process"
    else:
        stall_source = "none"

    delay_seconds = round(
        max(
            eff_capture_delay_s if image_capture_stalled else 0.0,
            eff_process_delay_s if process_stalled else 0.0,
        ),
        1,
    )

    map_summary = (
        f"_map.md: {part_label} · {map_expected_lines:,}L"
        + (f" · {map_expected_files} file{'s' if map_expected_files != 1 else ''}" if map_expected_files > 0 else "")
    )

    root_cause = _extract_root_cause_details(diag, dag_nodes, active_group_stage) if stall_detected else ""
    if text_not_capturing_active and text_capture_health.get("summary"):
        root_cause = str(text_capture_health["summary"])[:160]
    stall_reason = ""
    if stall_detected:
        dur_str = _format_duration_short(delay_seconds)
        if stall_source == "text_not_capturing":
            stall_reason = (
                f"Text not being captured — {text_capture_health.get('summary')} "
                f"({project_name} {part_label})"
            )
        elif stall_source == "both":
            stall_reason = (
                f"Capture & DAG process stalled ({dur_str}) on {active_node_label} — "
                f"{project_name} {part_label} Ln {frontier_line:,}/{map_expected_lines:,}"
            )
        elif stall_source == "image_capture":
            stall_reason = (
                f"Image capture stalled ({dur_str} since Pg {current_page}) — "
                f"{project_name} {part_label} at Ln {frontier_line:,}/{map_expected_lines:,}"
            )
        else:
            stage_note = f" ({active_group_stage[:60]})" if active_group_stage else ""
            stall_reason = (
                f"Data-driven step stalled ({dur_str}) on {active_node_label}{stage_note} — "
                f"{project_name} {part_label} Ln {frontier_line:,}/{map_expected_lines:,}"
            )
        if root_cause and root_cause.lower() not in stall_reason.lower():
            stall_reason = f"{stall_reason} · Cause: {root_cause[:90]}"

    bundle_completed = bool(
        mp.get("bundle_completed")
        or (dag_groups.get("part_ocr_reproduction") or {}).get("bundle_completed")
    )
    pipeline_halted, halted_node_id, halted_node_label, halt_error, halt_context = _detect_unexpected_pipeline_halt(
        is_running=is_running,
        is_complete=bool(diag.get("is_complete")),
        bundle_completed=bundle_completed,
        was_running_prev=was_running_prev and not readonly,
        same_monitored_part=same_monitored_part_pre,
        orch=state.orchestration_state or {},
        diag=diag,
        dag_nodes=dag_nodes,
        dag_groups=dag_groups,
        proj=proj,
        frontier_line=frontier_line,
        map_expected_lines=map_expected_lines,
        part_label=part_label,
        part_file_name=part_file_name,
    )

    orch_now = state.orchestration_state or {}
    pin_guard_now = orch_now.get("teams_pin_lockout_guard") if isinstance(orch_now.get("teams_pin_lockout_guard"), dict) else {}
    pin_lockout_active = bool(pin_guard_now.get("locked") or orch_now.get("teams_pin_incorrect_halted"))

    if pipeline_halted:
        stall_detected = True
        if pin_lockout_active:
            pin_scr = str(pin_guard_now.get("last_screen_state") or "").lower()
            is_incorrect_pin = (
                "incorrect" in pin_scr
                or "incorrect pin" in str(halt_error or "").lower()
                or str(pin_guard_now.get("last_outcome") or "") == "failed_pin_rejected"
            )
            stall_source = "teams_incorrect_pin" if is_incorrect_pin else "teams_pin_lockout"
        else:
            stall_source = "pipeline_halted"
        root_cause = halt_error
        stall_reason = f"SEVERE: Pipeline halted on {halted_node_label} — {halt_error} ({project_name} {part_label} · {part_file_name or 'active part'} · Ln {frontier_line:,}/{map_expected_lines:,})"
        if not active_node_id:
            active_node_id = halted_node_id
            active_node_label = halted_node_label

    severity = "critical" if pipeline_halted else ("error" if stall_detected else "normal")
    halt_action_required = (
        (
            "Unlock Teams manually on Pixel 8 — pipeline auto-continues once editor is visible, or tap 'PIN Resolved · Continue DAG'"
            if pin_lockout_active
            else "Pipeline stopped unexpectedly — inspect failed node & tap Repair & Resume in Rehydrate"
        )
        if pipeline_halted
        else ""
    )

    active_res_banner = (
        str(monitor_runtime.get("last_resolution_summary") or "")
        if (not stall_detected and not pipeline_halted and t_mono < float(monitor_runtime.get("last_resolution_until_mono") or 0.0))
        else ""
    )

    status_str = (
        "HALTED"
        if pipeline_halted
        else (
            "STALLED"
            if stall_detected
            else ("RUNNING" if is_running else ("COMPLETED" if (diag.get("is_complete") or bundle_completed) else str(diag.get("status") or "IDLE")))
        )
    )

    activity, eff_proc_line, is_map_activity = _build_activity_snapshot(
        is_running=is_running,
        status_str=status_str,
        active_group_id=active_group_id,
        active_node_id=active_node_id,
        active_node_label=active_node_label,
        active_group_stage=active_group_stage,
        active_group_percent=active_group_percent,
        project_name=project_name,
        part_label=part_label,
        part_file_name=part_file_name,
        current_page=current_page,
        current_top_line=current_top_line,
        current_bottom_line=current_bottom_line,
        frontier_line=frontier_line,
        map_expected_lines=map_expected_lines,
        map_expected_frames=map_expected_frames,
        captured_frames_count=captured_frames_count,
        verified_lines_count=verified_lines_count,
        completion_pct=completion_pct,
        rescan_running=rescan_running,
        rescan_prog=rescan_prog,
        dag_nodes=dag_nodes,
        mp=mp,
    )

    if is_map_activity:
        map_subj = str(activity.get("subject_file") or "_map.md")
        file_at_line = {
            "file_number": 0,
            "file_name": _shorten_file_name(map_subj),
            "file_path": map_subj,
            "extension": ".md",
            "file_type": "Bundle Map Markdown",
            "type_label": ".md · Bundle Map",
            "category": "docs",
            "start_line": 1,
            "end_line": int(activity.get("total_lines") or 0),
            "file_line_offset": int(activity.get("current_line") or 0),
            "declared_lines": int(activity.get("total_lines") or 0),
            "declared_bytes": 0,
            "declared_chars": 0,
            "file_index": 0,
            "total_files_in_part": map_expected_files,
            "skipped": False,
            "skip_reason": "",
            "verification_status": "pending",
            "can_skip": False,
            "next_file_name": "",
            "next_start_line": 0,
            "all_remaining_skipped": False,
            "match_source": "map_markdown",
        }
        _, mapped_files = resolve_mapped_file_details(proj, 0, tel, dag_nodes, mp)
    else:
        file_at_line, mapped_files = resolve_mapped_file_details(
            proj,
            eff_proc_line or frontier_line or current_bottom_line,
            tel,
            dag_nodes,
            mp,
        )

    skipped_files_count = sum(1 for mf in mapped_files if isinstance(mf, dict) and mf.get("skipped"))

    active_file_short = str(file_at_line.get("file_name") or part_file_name or "")
    active_file_path = str(file_at_line.get("file_path") or part_file_name or "")

    act_top = int(activity.get("top_line") or 0)
    act_bot = int(activity.get("bottom_line") or 0)
    act_cur = int(activity.get("current_line") or 0)
    act_tot = int(activity.get("total_lines") or 0)
    if is_map_activity:
        line_label = (
            f"Map Ln {act_cur:,} / {act_tot:,}"
            if (act_cur > 0 and act_tot > 0)
            else (f"Map Ln {act_cur:,}" if act_cur > 0 else f"Map Pg {int(activity.get('current_page') or 0)}")
        )
    else:
        line_label = (
            f"Ln {act_top:,}–{act_bot:,} / {act_tot:,}"
            if (act_top > 0 and act_bot >= act_top and act_tot > 0)
            else (
                f"Ln {act_cur:,} / {act_tot:,}"
                if act_tot > 0
                else f"Ln {act_cur:,}"
            )
        )

    pms_node_info = dag_nodes.get("part_metadata_scan") or {}
    bms_info = mp.get("bundle_map_summary") if isinstance(mp.get("bundle_map_summary"), dict) else {}
    audit_info = bms_info.get("audit") if isinstance(bms_info.get("audit"), dict) else {}
    eff_bundle_id = str(proj.get("bundle_id") or mp.get("bundle_id") or bms_info.get("bundle_id") or "").strip()
    raw_map_fn = str(
        pms_node_info.get("map_file_name")
        or mp.get("map_file_name")
        or bms_info.get("map_file_name")
        or ""
    ).strip()
    cached_bm_sum = _lookup_cached_bundle_map_summary(eff_bundle_id, project_name, raw_map_fn)
    cached_bm_audit = cached_bm_sum.get("audit") if isinstance(cached_bm_sum.get("audit"), dict) else {}
    eff_audit = audit_info or cached_bm_audit
    is_live_map_cap = bool(bms_info.get("live_capturing"))
    eff_map_frames_captured = (
        max(
            int(pms_node_info.get("map_frames_captured") or 0),
            int(bms_info.get("map_frames_captured") or 0),
            len(bms_info.get("map_frames") or []) if isinstance(bms_info.get("map_frames"), list) else 0,
        )
        if is_live_map_cap
        else max(
            int(pms_node_info.get("map_frames_captured") or 0),
            int(bms_info.get("map_frames_captured") or 0),
            int(cached_bm_sum.get("map_frames_captured") or 0),
        )
    )
    eff_map_eof_lines = max(
        int(pms_node_info.get("map_eof_total_lines") or 0),
        int((dag_nodes.get("map_position_verify") or {}).get("eof_line") or 0),
        int(bms_info.get("map_eof_total_lines") or 0),
        int(cached_bm_sum.get("stitched_lines_count") or 0),
    )
    eff_audit_pct = int(
        round(
            float(
                eff_audit.get("integrity_pct")
                or eff_audit.get("score_pct")
                or eff_audit.get("pass_pct")
                or 0
            )
        )
    ) if eff_audit else 0
    map_info = {
        "bundle_id": eff_bundle_id or str(cached_bm_sum.get("bundle_id") or ""),
        "map_file_name": raw_map_fn or str(cached_bm_sum.get("map_file_name") or ""),
        "map_eof_total_lines": eff_map_eof_lines,
        "map_frames_captured": eff_map_frames_captured,
        "live_capturing": bool(is_live_map_cap or (is_running and is_map_activity)),
        "audit_passed": bool(eff_audit.get("passed")) if eff_audit else None,
        "audit_pct": eff_audit_pct,
        "total_parts": max(total_parts, int(cached_bm_sum.get("total_parts") or 0)),
        "total_files_in_part": len(mapped_files) or map_expected_files,
        "skipped_files_count": skipped_files_count,
        "expected_part_lines": map_expected_lines,
    }
    if is_map_activity and eff_map_frames_captured > captured_frames_count:
        captured_frames_count = eff_map_frames_captured

    # Resolve live latest captured frame preview (prefers live `_map.md` captures during G1 or when part has 0 frames)
    latest_capture: Optional[Dict[str, Any]] = None
    live_map_frames_raw = [
        f for f in (bms_info.get("map_frames") or [])
        if isinstance(f, dict) and str(f.get("frame_id") or "").strip()
    ]
    if is_map_activity or is_live_map_cap or (not ordered_mem_frames and (live_map_frames_raw or eff_map_frames_captured > 0)):
        map_preview_frames = live_map_frames_raw
        map_preview_meta: Dict[str, Any] = {
            "map_file_name": map_info["map_file_name"],
            "bundle_id": map_info["bundle_id"],
        }
        if not map_preview_frames and (map_info["bundle_id"] or project_name or map_info["map_file_name"]):
            try:
                map_preview_frames, map_preview_meta = _resolve_map_frames_for_monitor(
                    map_info["bundle_id"],
                    project_name,
                    map_info["map_file_name"],
                    mp_state=mp,
                )
            except Exception:
                map_preview_frames = []
        if map_preview_frames:
            ordered_map_preview = _sort_frames_chronological(map_preview_frames)
            if is_map_activity or is_live_map_cap:
                text_capture_health, _ = assess_text_capture_health(
                    ordered_map_preview[-24:],
                    is_running=is_running,
                    capture_expected_now=bool(is_running and is_map_activity),
                    orch_state={},
                    sec_since_last_frame=None,
                    capture_threshold_s=capture_threshold_s,
                )
            newest_mf = ordered_map_preview[-1]
            nf_id = str(newest_mf.get("frame_id") or "").strip()
            nf_pg = int(newest_mf.get("page_index") or len(ordered_map_preview))
            nf_top = int(newest_mf.get("top_line") or 0)
            nf_bot = int(newest_mf.get("bottom_line") or 0)
            nf_created = str(newest_mf.get("captured_at") or newest_mf.get("created_at") or "")
            ver_tok = re.sub(r"[^a-zA-Z0-9]+", "", nf_created)[-12:] or f"{nf_pg}_{nf_top}_{nf_bot}"
            latest_capture = {
                "frame_id": nf_id,
                "page_index": nf_pg,
                "top_line": nf_top,
                "bottom_line": nf_bot,
                "created_at": nf_created,
                "is_map_frame": True,
                "live_capturing": bool(is_live_map_cap or (is_running and is_map_activity)),
                "map_file_name": str(map_preview_meta.get("map_file_name") or map_info["map_file_name"] or ""),
                "total_frames_count": max(eff_map_frames_captured, len(ordered_map_preview)),
                "thumbnail_url": f"/api/frames/{nf_id}/thumbnail?w=480&h=270&q=78&fmt=webp&v={ver_tok}",
                "image_url": f"/api/frames/{nf_id}/image?v={ver_tok}",
            }
    elif ordered_mem_frames:
        newest_pf = ordered_mem_frames[-1]
        nf_id = str(newest_pf.get("frame_id") or "").strip()
        if nf_id:
            nf_pg = int(newest_pf.get("page_index") or len(ordered_mem_frames))
            nf_top = int(newest_pf.get("top_line") or 0)
            nf_bot = int(newest_pf.get("bottom_line") or 0)
            nf_created = str(newest_pf.get("created_at") or "")
            ver_tok = re.sub(r"[^a-zA-Z0-9]+", "", nf_created)[-12:] or f"{nf_pg}_{nf_top}_{nf_bot}"
            latest_capture = {
                "frame_id": nf_id,
                "page_index": nf_pg,
                "top_line": nf_top,
                "bottom_line": nf_bot,
                "created_at": nf_created,
                "is_map_frame": False,
                "live_capturing": bool(capture_expected_now),
                "map_file_name": part_file_name,
                "total_frames_count": max(captured_frames_count, len(ordered_mem_frames)),
                "thumbnail_url": f"/api/frames/{nf_id}/thumbnail?w=480&h=270&q=78&fmt=webp&v={ver_tok}",
                "image_url": f"/api/frames/{nf_id}/image?v={ver_tok}",
            }

    dag_groups_summary = _build_dag_groups_summary(dag_groups)

    evaluation = {
        "evaluated_at_iso": datetime.now().isoformat(),
        "session_id": cur_sid,
        "session_name": cur_sess_name,
        "is_running": is_running,
        "status": status_str,
        "project_id": pid,
        "bundle_id": map_info["bundle_id"],
        "project_name": project_name,
        "part_number": part_number,
        "total_parts": total_parts,
        "part_label": part_label,
        "part_file_name": part_file_name,
        "active_file_name": active_file_short or part_file_name,
        "active_file_path": active_file_path or part_file_name,
        "active_file_extension": str(file_at_line.get("extension") or ""),
        "active_file_type": str(file_at_line.get("file_type") or ""),
        "active_file_type_label": str(file_at_line.get("type_label") or ""),
        "active_file_skipped": bool(file_at_line.get("skipped", False)),
        "skipped_files_count": skipped_files_count,
        "file_at_line": file_at_line,
        "activity": activity,
        "map_info": map_info,
        "dag_groups": dag_groups_summary,
        "current_page": int(activity.get("current_page") or current_page),
        "current_top_line": act_top or current_top_line,
        "current_bottom_line": act_bot or current_bottom_line,
        "frontier_line": frontier_line,
        "processing_line": act_cur,
        "target_total_lines": act_tot or map_expected_lines,
        "line_label": line_label,
        "completion_percent": float(activity.get("percent") if is_map_activity else completion_pct),
        "captured_frames_count": captured_frames_count,
        "verified_lines_count": verified_lines_count,
        "active_node_id": active_node_id,
        "active_node_label": active_node_label,
        "active_group_id": active_group_id,
        "active_group_stage": active_group_stage,
        "active_group_percent": active_group_percent,
        "execution_mode": exec_mode,
        "map_expected_lines": map_expected_lines,
        "map_expected_files": len(mapped_files) or map_expected_files,
        "map_expected_frames": map_expected_frames,
        "map_summary": map_summary,
        "capture_expected_now": capture_expected_now,
        "capture_idle_seconds": round(eff_capture_delay_s, 1),
        "process_idle_seconds": round(eff_process_delay_s, 1),
        "capture_threshold_seconds": capture_threshold_s,
        "dag_step_threshold_seconds": dag_step_threshold_s,
        "image_capture_stalled": image_capture_stalled,
        "process_stalled": process_stalled,
        "stall_detected": stall_detected,
        "pipeline_halted": pipeline_halted,
        "is_halted": pipeline_halted,
        "severity": severity,
        "halted_node_id": halted_node_id,
        "halted_node_label": halted_node_label,
        "halt_error": halt_error,
        "halt_context": halt_context,
        "halt_action_required": halt_action_required,
        "pin_lockout_active": pin_lockout_active,
        "waiting_for_manual_pin_resolution": bool(pin_lockout_active and not is_running),
        "can_retry_continue_dag": bool(pipeline_halted or stall_detected or pin_lockout_active),
        "stall_source": stall_source,
        "delay_seconds": delay_seconds,
        "root_cause": root_cause,
        "stall_reason": stall_reason,
        "bundle_completed": bundle_completed,
        "resolution_banner": active_res_banner,
        "last_resolution_summary": str(monitor_runtime.get("last_resolution_summary") or ""),
        "last_resolution_at_iso": str(monitor_runtime.get("last_resolution_at_iso") or ""),
        "text_capture_health": text_capture_health,
        "latest_capture": latest_capture,
        "should_alert_secondary": bool(stall_detected or pipeline_halted),
        "_mapped_files": mapped_files,
    }
    def _extract_alert_nav_fields(ev_obj: Dict[str, Any]) -> Dict[str, Any]:
        mi = ev_obj.get("map_info") if isinstance(ev_obj.get("map_info"), dict) else {}
        act = ev_obj.get("activity") if isinstance(ev_obj.get("activity"), dict) else {}
        m_file = str(mi.get("map_file_name") or ev_obj.get("map_file_name") or "").strip()
        p_file = str(ev_obj.get("part_file_name") or "").strip()
        b_id = str(ev_obj.get("bundle_id") or mi.get("bundle_id") or "").strip()
        p_id = str(ev_obj.get("project_id") or "").strip()
        p_no = int(ev_obj.get("part_number") or 0)
        act_kind = str(act.get("kind") or "")
        is_map_act = act_kind in ("MAP_CAPTURE", "MAP_OCR")
        m_page = int(ev_obj.get("map_page") or 0)
        m_line = int(ev_obj.get("map_line") or 0)
        p_line = int(ev_obj.get("part_line") or 0)
        if m_page <= 0 and is_map_act:
            m_page = int(act.get("current_page") or ev_obj.get("current_page") or 0)
        if m_line <= 0 and is_map_act:
            m_line = int(act.get("current_line") or ev_obj.get("processing_line") or 0)
        if p_line <= 0:
            p_line = int(ev_obj.get("frontier_line") or ev_obj.get("processing_line") or 0)
        # Regex fallback from headline/reason strings (e.g. "Scanning 'CommonUI_develop_map.md' 1344/1570")
        blob = " ".join(str(x or "") for x in (act.get("headline"), ev_obj.get("stall_reason"), ev_obj.get("root_cause"), ev_obj.get("halt_error")))
        if not m_file:
            mm = re.search(r"([A-Za-z0-9_.\-]+_map\.md)", blob, re.IGNORECASE)
            if mm:
                m_file = mm.group(1)
        if m_page <= 0:
            mp_m = re.search(r"Scanning\s+'[^']*_map\.md'\s*(\d+)/\d+", blob, re.IGNORECASE) or re.search(r"\bMap\s+Pg\s*(\d+)\b", blob, re.IGNORECASE)
            if mp_m:
                try:
                    m_page = int(mp_m.group(1))
                except Exception:
                    pass
        if m_line <= 0 and m_page > 0 and is_map_act:
            m_line = m_page
        return {
            "bundle_id": b_id,
            "project_id": p_id,
            "map_file_name": m_file,
            "map_page": m_page,
            "map_line": m_line,
            "part_number": p_no,
            "part_file_name": p_file,
            "part_line": p_line,
        }

    nav_fields = _extract_alert_nav_fields(evaluation)
    evaluation.update(nav_fields)

    if not readonly:
        monitor_runtime["last_evaluation"] = evaluation
    return evaluation


def _device_matches_model(dev: Dict[str, Any], model_pref: str) -> bool:
    blob = " ".join(
        str(dev.get(k) or "") for k in ("serial", "model", "displayName", "raw", "product", "device")
    ).lower()
    env_devs = config.get_device_env_config()
    if "10" in str(model_pref).lower():
        keys = list(PIXEL_10_KEYS)
        if env_devs["secondary"]["host"]:
            keys.append(env_devs["secondary"]["host"].lower())
        if env_devs["secondary"]["serial"]:
            keys.append(env_devs["secondary"]["serial"].lower())
    else:
        keys = list(PIXEL_8_KEYS)
        if env_devs["primary"]["host"]:
            keys.append(env_devs["primary"]["host"].lower())
        if env_devs["primary"]["serial"]:
            keys.append(env_devs["primary"]["serial"].lower())
    return any(k and k in blob for k in keys)


def _match_device_by_target(devices: List[Dict[str, Any]], target_serial: str, target_host: str = "") -> Optional[Dict[str, Any]]:
    t_ser = str(target_serial or "").strip()
    t_host = str(target_host or "").strip()
    if not t_host and t_ser and ":" in t_ser and not t_ser.startswith("adb-"):
        t_host = t_ser.split(":", 1)[0].strip()

    if t_ser:
        exact = next((d for d in devices if str(d.get("serial") or "").strip() == t_ser and d.get("status", "device") == "device"), None)
        if exact:
            return exact
    if t_host:
        by_host = next(
            (d for d in devices if str(d.get("serial") or "").startswith(f"{t_host}:") and d.get("status", "device") == "device"),
            None,
        )
        if by_host:
            return by_host
    return None


async def resolve_primary_and_secondary_devices() -> Tuple[Optional[str], Optional[Dict[str, Any]]]:
    """
    Resolves:
      - primary_serial: active capture phone (typically Pixel 8), honoring `.env` PRIMARY_DEVICE_*
      - secondary_device: connected secondary alert device (typically Pixel 10), honoring `.env` SECONDARY_DEVICE_*,
        discovered independently of `adb.disabled_devices` (read-only alert broadcasts only).
    """
    env_devs = config.get_device_env_config()
    devs_res = await adb.list_adb_devices()
    devices = list((devs_res or {}).get("devices") or [])
    online_devices = [d for d in devices if str(d.get("status") or "device").lower() == "device"]

    explicit_pri_ser = str(monitor_config.get("primary_device_serial") or env_devs["primary"]["serial"] or "").strip()
    explicit_pri_host = str(monitor_config.get("primary_device_host") or env_devs["primary"]["host"] or "").strip()
    primary_dev = _match_device_by_target(online_devices, explicit_pri_ser, explicit_pri_host)
    primary_serial = primary_dev.get("serial") if primary_dev else await adb.get_active_adb_serial()
    if not primary_dev and primary_serial:
        primary_dev = next((d for d in online_devices if d.get("serial") == primary_serial), None)

    primary_is_p8 = bool(
        primary_serial
        and (
            any(k in primary_serial.lower() for k in PIXEL_8_KEYS)
            or (explicit_pri_host and explicit_pri_host in primary_serial)
            or "8" in str(getattr(adb, "current_device_model", "")).lower()
        )
    )
    pref_model = str(monitor_config.get("secondary_device_model") or env_devs["secondary"]["model"] or "pixel_10").strip().lower()
    explicit_sec_ser = str(monitor_config.get("secondary_device_serial") or env_devs["secondary"]["serial"] or "").strip()
    explicit_sec_host = str(monitor_config.get("secondary_device_host") or env_devs["secondary"]["host"] or "").strip()

    secondary_dev: Optional[Dict[str, Any]] = _match_device_by_target(online_devices, explicit_sec_ser, explicit_sec_host)

    if not secondary_dev:
        for d in online_devices:
            ser = str(d.get("serial") or "")
            if not ser or ser == primary_serial:
                continue
            # Never pick an alternate transport (IP vs mDNS) of the primary Pixel 8
            if primary_is_p8 and _device_matches_model(d, "pixel_8") and not _device_matches_model(d, "pixel_10"):
                continue
            if _device_matches_model(d, pref_model):
                secondary_dev = d
                break

    monitor_runtime["primary_serial"] = primary_serial
    monitor_runtime["primary_model"] = (
        (primary_dev.get("displayName") or primary_dev.get("model") or monitor_config.get("primary_device_name"))
        if primary_dev
        else None
    )
    monitor_runtime["primary_connected"] = bool(primary_serial)
    monitor_runtime["secondary_serial"] = secondary_dev.get("serial") if secondary_dev else None
    monitor_runtime["secondary_model"] = (
        (secondary_dev.get("displayName") or secondary_dev.get("model") or monitor_config.get("secondary_device_name") or pref_model)
        if secondary_dev
        else None
    )
    monitor_runtime["secondary_connected"] = bool(secondary_dev)
    monitor_runtime["available_devices"] = [
        {
            "serial": str(d.get("serial") or ""),
            "model": str(d.get("model") or ""),
            "displayName": str(d.get("displayName") or d.get("model") or d.get("serial") or ""),
            "status": str(d.get("status") or "device"),
        }
        for d in devices
        if d.get("serial")
    ]
    return primary_serial, secondary_dev


async def connect_monitor_device(
    role: str = "secondary",
    *,
    name: Optional[str] = None,
    model: Optional[str] = None,
    host: Optional[str] = None,
    port: Optional[str] = None,
    serial: Optional[str] = None,
    pairing_port: Optional[str] = None,
    pairing_code: Optional[str] = None,
    save_to_env: bool = True,
    connect_now: bool = True,
) -> Dict[str, Any]:
    """
    Designates primary or secondary device details, persists them to root `.env`,
    optionally pairs via wireless ADB, runs `adb connect <host>:<port>`, refreshes
    connected device state, and configures `adb reverse` when secondary connects.
    """
    norm_role = "secondary" if str(role or "").strip().lower() in ("secondary", "pixel_10", "p10", "monitor") else "primary"
    env_before = config.get_device_env_config()[norm_role]

    raw_host = str(host).strip() if host is not None else env_before["host"]
    raw_port = str(port).strip() if port is not None else env_before["port"]
    clean_host, clean_port = config.split_host_port(raw_host, raw_port)

    raw_serial = str(serial).strip() if serial is not None else ""
    if raw_serial and ":" in raw_serial and not raw_serial.startswith("adb-") and not clean_host:
        clean_host, clean_port = config.split_host_port(raw_serial, clean_port)

    target_addr = f"{clean_host}:{clean_port}" if (clean_host and clean_port) else (raw_serial or clean_host)
    clean_name = str(name).strip() if (name is not None and str(name).strip()) else env_before["name"]
    clean_model = str(model).strip() if (model is not None and str(model).strip()) else env_before["model"]

    adb_bin = getattr(adb, "ADB_BIN", None) or getattr(config, "ADB_PATH", "adb") or "adb"
    pair_output = ""
    connect_output = ""
    detected_model = ""
    connected = False

    async def _run_adb_cmd(args: List[str], timeout_s: float = 6.0) -> Tuple[int, str]:
        try:
            proc = await asyncio.create_subprocess_exec(
                str(adb_bin),
                *args,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            out_b, err_b = await asyncio.wait_for(proc.communicate(), timeout=timeout_s)
            txt = ((out_b or b"") + b"\n" + (err_b or b"")).decode("utf-8", errors="ignore").strip()
            return int(proc.returncode or 0), txt
        except Exception as exc:
            return 1, str(exc)

    if connect_now and clean_host and pairing_port and pairing_code:
        p_port = "".join(ch for ch in str(pairing_port) if ch.isdigit())
        p_code = str(pairing_code).strip()
        if p_port and p_code:
            _, pair_output = await _run_adb_cmd(["pair", f"{clean_host}:{p_port}", p_code], timeout_s=10.0)

    if connect_now and target_addr:
        if ":" in target_addr and not target_addr.startswith("adb-"):
            rc, connect_output = await _run_adb_cmd(["connect", target_addr], timeout_s=8.0)
            low_out = connect_output.lower()
            connected = rc == 0 and ("connected" in low_out or "already" in low_out) and "cannot connect" not in low_out and "failed" not in low_out
        else:
            # Explicit USB/mDNS serial — check if it is currently online
            devs_check = await adb.list_adb_devices()
            online_match = next(
                (d for d in (devs_check.get("devices") or []) if d.get("serial") == target_addr and d.get("status", "device") == "device"),
                None,
            )
            connected = bool(online_match)
            connect_output = f"Device {target_addr} is online" if connected else f"Device {target_addr} not found in adb devices"

        if connected:
            m_rc, m_out = await _run_adb_cmd(["-s", target_addr, "shell", "getprop", "ro.product.model"], timeout_s=3.5)
            if m_rc == 0 and m_out:
                detected_model = m_out.splitlines()[0].strip()
                if not name or not str(name).strip():
                    clean_name = detected_model
                low_det = detected_model.lower()
                if not model or not str(model).strip():
                    if "10" in low_det or "mustang" in low_det:
                        clean_model = "pixel_10"
                    elif "8" in low_det or "husky" in low_det:
                        clean_model = "pixel_8"

    effective_serial = target_addr or raw_serial

    env_res = config.update_device_env_config(
        norm_role,
        name=clean_name,
        model=clean_model,
        host=clean_host,
        port=clean_port,
        serial=effective_serial,
        persist_env=bool(save_to_env),
    )

    if norm_role == "secondary":
        monitor_config["secondary_device_name"] = env_res["device"]["name"]
        monitor_config["secondary_device_model"] = env_res["device"]["model"]
        monitor_config["secondary_device_host"] = env_res["device"]["host"]
        monitor_config["secondary_device_port"] = env_res["device"]["port"]
        monitor_config["secondary_device_serial"] = env_res["device"]["serial"]
        if connected and effective_serial:
            await ensure_secondary_adb_reverse(effective_serial, port=int(getattr(config, "SERVER_PORT", 8000) or 8000))
    else:
        monitor_config["primary_device_name"] = env_res["device"]["name"]
        monitor_config["primary_device_model"] = env_res["device"]["model"]
        monitor_config["primary_device_host"] = env_res["device"]["host"]
        monitor_config["primary_device_port"] = env_res["device"]["port"]
        monitor_config["primary_device_serial"] = env_res["device"]["serial"]
        if effective_serial:
            adb.target_adb_serial = effective_serial
            adb._active_serial_cache = effective_serial if connected else None
            adb._active_serial_cache_ts = time.time() if connected else 0.0
            adb.invalidate_device_info_cache()

    # Keep scripts/.devices_cache.json in sync as well
    try:
        cache_file = config.PROJECT_ROOT / "scripts" / ".devices_cache.json"
        cdata: Dict[str, Any] = {}
        if cache_file.exists():
            try:
                cdata = json.loads(cache_file.read_text(encoding="utf-8"))
            except Exception:
                cdata = {}
        if norm_role == "secondary" and effective_serial:
            cdata["pixel_10_address"] = effective_serial
        elif norm_role == "primary" and effective_serial:
            cdata["pixel_8_address"] = effective_serial
            cdata["last_address"] = effective_serial
        cache_file.parent.mkdir(parents=True, exist_ok=True)
        cache_file.write_text(json.dumps(cdata, indent=2), encoding="utf-8")
    except Exception:
        pass

    await resolve_primary_and_secondary_devices()
    if norm_role == "secondary":
        connected = connected or bool(monitor_runtime.get("secondary_connected"))
    else:
        connected = connected or bool(monitor_runtime.get("primary_connected"))

    snap = get_monitor_status_snapshot()
    return {
        "status": "ok" if (not connect_now or connected) else "error",
        "connected": bool(connected),
        "role": norm_role,
        "address": target_addr,
        "serial": effective_serial,
        "detected_model": detected_model,
        "pair_output": pair_output,
        "adb_output": connect_output,
        "saved_to_env": bool(save_to_env),
        "env_keys": env_res.get("env_keys") or [],
        "device": env_res.get("device") or {},
        "monitor": snap,
    }


def build_broadcast_command(action: str, extras: Dict[str, Any]) -> str:
    parts = [
        "am",
        "broadcast",
        "-n",
        REHYDRATE_RECEIVER,
        "-a",
        action,
        "-f",
        BROADCAST_WAKE_FLAGS,
    ]
    for key, val in extras.items():
        if val is None:
            continue
        if isinstance(val, bool):
            parts.extend(["--ez", str(key), "true" if val else "false"])
        elif isinstance(val, int):
            parts.extend(["--ei", str(key), str(val)])
        else:
            parts.extend(["--es", str(key), shlex.quote(str(val))])
    return " ".join(parts)


async def push_overlay_status_to_primary(
    evaluation: Dict[str, Any],
    primary_serial: Optional[str] = None,
    *,
    force: bool = False,
) -> Dict[str, Any]:
    """
    Pushes current project, part, file, scanning line, active DAG node, and stall/flash-red state
    to the Rehydrate overlay on the primary phone (Pixel 8 Display #0).
    """
    if not monitor_config.get("primary_overlay_enabled", True):
        return {"status": "skipped", "reason": "primary_overlay_disabled"}

    ser = primary_serial or monitor_runtime.get("primary_serial") or await adb.get_active_adb_serial()
    if not ser or "mock" in str(ser).lower():
        return {"status": "skipped", "reason": "no_primary_device"}

    is_running = bool(evaluation.get("is_running"))
    is_stalled = bool(evaluation.get("stall_detected"))
    res_banner = str(evaluation.get("resolution_banner") or "")
    payload_sig = (
        ser,
        evaluation.get("project_name"),
        evaluation.get("part_label"),
        evaluation.get("active_file_name"),
        evaluation.get("line_label"),
        evaluation.get("current_page"),
        evaluation.get("active_node_label"),
        evaluation.get("status"),
        is_stalled,
        evaluation.get("stall_source"),
        res_banner,
        int(evaluation.get("delay_seconds") or 0) // 5,  # Refresh delay counter every 5s when stalled
    )

    now_m = time.monotonic()
    last_push = float(monitor_runtime.get("last_overlay_push_mono") or 0.0)
    if not force:
        if not is_running and not is_stalled and not res_banner and monitor_runtime.get("last_overlay_payload_sig") is None:
            return {"status": "skipped", "reason": "idle_no_initial_push"}
        if payload_sig == monitor_runtime.get("last_overlay_payload_sig") and (now_m - last_push) < 12.0:
            return {"status": "skipped", "reason": "unchanged"}
        if (now_m - last_push) < 1.5 and not is_stalled and not res_banner:
            return {"status": "skipped", "reason": "throttled"}

    extras = {
        "backend_url": detect_local_backend_url(),
        "session_id": str(evaluation.get("session_id") or DEFAULT_SESSION_ID)[:64],
        "session_name": str(evaluation.get("session_name") or "Capture")[:64],
        "project_name": str(evaluation.get("project_name") or "Rehydrate")[:80],
        "part_label": str(evaluation.get("part_label") or "Part 1")[:32],
        "part_file_name": str(evaluation.get("part_file_name") or "")[:96],
        "file_name": str(evaluation.get("active_file_name") or "")[:96],
        "file_path": str(evaluation.get("active_file_path") or "")[:160],
        "file_type": str(evaluation.get("active_file_type_label") or "")[:64],
        "activity_headline": str((evaluation.get("activity") or {}).get("headline") or "")[:160],
        "line_label": str(evaluation.get("line_label") or "Ready")[:48],
        "current_page": int(evaluation.get("current_page") or 0),
        "current_top_line": int(evaluation.get("current_top_line") or 0),
        "current_bottom_line": int(evaluation.get("current_bottom_line") or 0),
        "frontier_line": int(evaluation.get("frontier_line") or 0),
        "target_total_lines": int(evaluation.get("target_total_lines") or 0),
        "completion_pct": int(round(float(evaluation.get("completion_percent") or 0.0))),
        "dag_node": str(evaluation.get("active_node_label") or "Standby")[:48],
        "status": str(evaluation.get("status") or "IDLE")[:24],
        "is_running": is_running,
        "is_stalled": is_stalled,
        "is_halted": bool(evaluation.get("pipeline_halted")),
        "severity": str(evaluation.get("severity") or "normal")[:16],
        "halted_node": str(evaluation.get("halted_node_label") or "")[:48],
        "halt_error": str(evaluation.get("halt_error") or "")[:180],
        "flash_red": bool(is_stalled or evaluation.get("pipeline_halted")),
        "stall_source": str(evaluation.get("stall_source") or "none")[:32],
        "stall_reason": str(evaluation.get("stall_reason") or "")[:180],
        "root_cause": str(evaluation.get("root_cause") or "")[:160],
        "resolution_banner": res_banner[:140],
        "delay_seconds": int(round(float(evaluation.get("delay_seconds") or 0.0))),
        "map_summary": str(evaluation.get("map_summary") or "")[:96],
        "text_capture_status": str((evaluation.get("text_capture_health") or {}).get("status") or "idle")[:24],
        "text_capture_summary": str((evaluation.get("text_capture_health") or {}).get("summary") or "")[:140],
        "auto_start": bool(monitor_config.get("auto_start_primary_overlay", True) and (is_running or is_stalled)),
    }
    cmd = build_broadcast_command(ACTION_UPDATE_OVERLAY_STATUS, extras)
    res = await adb.run_adb_shell(cmd, ser, timeout=4.0)
    ok = res.get("status") == "ok"
    if ok:
        monitor_runtime["last_overlay_payload_sig"] = payload_sig
        monitor_runtime["last_overlay_push_mono"] = now_m
    return {"status": "ok" if ok else "error", "serial": ser, "adb_result": res}


async def send_stall_alert_to_secondary(
    evaluation: Dict[str, Any],
    secondary_serial: Optional[str] = None,
    *,
    force: bool = False,
    custom_message: Optional[str] = None,
    bypass_cooldown: bool = False,
    title_override: Optional[str] = None,
    urgent: bool = False,
) -> Dict[str, Any]:
    """
    Sends a high-priority Rehydrate stall alert broadcast to the secondary Android device
    (Pixel 10). Strictly gated on data-driven stall detection unless `force=True` (manual test)
    or `urgent=True` (e.g., Teams PIN rejected / Incorrect PIN lockout guard halt).
    """
    stall_src_pre = str(evaluation.get("stall_source") or ("manual_test" if force else "data_driven_process"))
    is_urgent = bool(urgent or stall_src_pre in ("teams_incorrect_pin", "teams_pin_lockout"))
    if not force and not is_urgent:
        if not monitor_config.get("secondary_alerts_enabled", True):
            return {"status": "skipped", "reason": "secondary_alerts_disabled"}
        if not evaluation.get("should_alert_secondary"):
            return {"status": "skipped", "reason": "no_data_driven_stall_detected"}

    ser = secondary_serial or monitor_runtime.get("secondary_serial")
    if not ser:
        _, sec_dev = await resolve_primary_and_secondary_devices()
        ser = sec_dev.get("serial") if sec_dev else None
    if not ser and is_urgent:
        # Auto-attempt wireless ADB reconnect to the stored Pixel 10 address once for urgent PIN lockout alerts!
        cfg_sec = str(monitor_config.get("secondary_device_serial") or "").strip()
        if not cfg_sec:
            h_sec = str(monitor_config.get("secondary_device_host") or "").strip()
            p_sec = str(monitor_config.get("secondary_device_port") or "").strip()
            if h_sec and p_sec:
                cfg_sec = f"{h_sec}:{p_sec}"
        if cfg_sec and ":" in cfg_sec:
            try:
                await adb.run_adb_host_command(["connect", cfg_sec], timeout=4.0)
                _, sec_dev2 = await resolve_primary_and_secondary_devices()
                ser = (sec_dev2.get("serial") if sec_dev2 else None) or cfg_sec
            except Exception:
                ser = cfg_sec
    if not ser:
        return {"status": "error", "reason": "secondary_device_not_connected"}

    now_m = time.monotonic()
    cooldown_s = float(monitor_config.get("alert_cooldown_s", 180.0) or 180.0)
    alert_sig = (
        evaluation.get("project_id"),
        evaluation.get("part_number"),
        evaluation.get("active_node_id"),
        evaluation.get("stall_source"),
        evaluation.get("frontier_line"),
    )
    if not force and not bypass_cooldown and not is_urgent:
        if (
            monitor_runtime.get("last_alert_sig") == alert_sig
            and (now_m - float(monitor_runtime.get("last_alert_sent_mono") or 0.0)) < cooldown_s
        ):
            return {"status": "skipped", "reason": "cooldown_active"}

    stall_src = str(evaluation.get("stall_source") or ("manual_test" if force else "data_driven_process"))
    is_halted_alert = bool(
        evaluation.get("pipeline_halted")
        or stall_src in ("pipeline_halted", "teams_incorrect_pin", "teams_pin_lockout")
    )
    delay_s = int(round(float(evaluation.get("delay_seconds") or 0.0)))
    title = (
        str(title_override).strip()
        if title_override and str(title_override).strip()
        else (
            f"⛔ SEVERE: Pipeline Halted ({evaluation.get('part_label') or 'Active'})"
            if (is_halted_alert and not force)
            else (
                f"Rehydrate Stall Alert ({evaluation.get('part_label') or 'Active'})"
                if not force
                else "Rehydrate Test Alert"
            )
        )
    )
    body = custom_message or evaluation.get("stall_reason") or (
        f"Data-driven capture check on {evaluation.get('project_name')} {evaluation.get('part_label')} "
        f"({evaluation.get('active_file_name')} · {evaluation.get('line_label')})"
    )
    ev_kind_out = "pipeline_halted" if (is_halted_alert and not force) else "stall"
    sev_out = "critical" if is_halted_alert else "error"

    nav_meta = _alert_navigation_metadata_from_record(evaluation)
    extras = {
        "backend_url": detect_local_backend_url(),
        "session_id": str(evaluation.get("session_id") or DEFAULT_SESSION_ID)[:64],
        "session_name": str(evaluation.get("session_name") or "Capture")[:64],
        "event_kind": ev_kind_out,
        "title": title[:96],
        "message": body[:220],
        "root_cause": str(evaluation.get("halt_error") or evaluation.get("root_cause") or "")[:180],
        "action_required": str(evaluation.get("halt_action_required") or "")[:160],
        "stage": str(evaluation.get("active_group_stage") or "")[:120],
        "project_name": str(evaluation.get("project_name") or "Rehydrate")[:80],
        "part_label": str(evaluation.get("part_label") or "Part 1")[:32],
        "file_name": str(evaluation.get("active_file_name") or "")[:96],
        "file_path": str(evaluation.get("active_file_path") or "")[:160],
        "file_type": str(evaluation.get("active_file_type_label") or "")[:64],
        "activity_headline": str((evaluation.get("activity") or {}).get("headline") or "")[:160],
        "line_label": str(evaluation.get("line_label") or "")[:48],
        "dag_node": str(evaluation.get("halted_node_label") or evaluation.get("active_node_label") or "")[:48],
        "stall_source": stall_src[:32],
        "delay_seconds": delay_s,
        "completion_pct": int(round(float(evaluation.get("completion_percent") or 0.0))),
        "map_summary": str(evaluation.get("map_summary") or "")[:96],
        "bundle_id": str(nav_meta["bundle_id"])[:80],
        "project_id": str(nav_meta["project_id"])[:80],
        "map_file_name": str(nav_meta["map_file_name"])[:96],
        "map_page": int(nav_meta["map_page"] or 0),
        "map_line": int(nav_meta["map_line"] or 0),
        "part_number": int(nav_meta["part_number"] or 0),
        "part_file_name": str(nav_meta["part_file_name"])[:96],
        "part_line": int(nav_meta["part_line"] or 0),
        "severity": "critical" if is_urgent else sev_out,
        "is_halted": bool(is_halted_alert or is_urgent),
        "is_urgent": is_urgent,
        "is_test": bool(force),
    }
    cmd = build_broadcast_command(ACTION_PIPELINE_STALL_ALERT, extras)
    res = await adb.run_adb_shell(cmd, ser, timeout=5.0)
    ok = res.get("status") == "ok"

    record = {
        "timestamp_iso": datetime.now().isoformat(),
        "event_kind": ev_kind_out,
        "severity": sev_out,
        "session_id": str(evaluation.get("session_id") or DEFAULT_SESSION_ID),
        "session_name": str(evaluation.get("session_name") or "Capture"),
        "project_name": str(evaluation.get("project_name") or "Rehydrate"),
        "part_label": str(evaluation.get("part_label") or "Part 1"),
        "file_name": str(evaluation.get("active_file_name") or ""),
        "file_type": str(evaluation.get("active_file_type_label") or ""),
        "line_label": str(evaluation.get("line_label") or ""),
        "dag_node": str(evaluation.get("halted_node_label") or evaluation.get("active_node_label") or ""),
        "activity_headline": str((evaluation.get("activity") or {}).get("headline") or ""),
        "secondary_serial": ser,
        "secondary_model": monitor_runtime.get("secondary_model") or monitor_config.get("secondary_device_model"),
        "title": title,
        "message": body,
        "root_cause": str(evaluation.get("halt_error") or evaluation.get("root_cause") or ""),
        "action_required": str(evaluation.get("halt_action_required") or ""),
        "stall_source": stall_src,
        "delay_seconds": delay_s,
        "is_test": bool(force),
        "delivered": ok,
        **nav_meta,
    }
    hist = monitor_runtime.setdefault("alert_history", [])
    hist.append(record)
    if len(hist) > 40:
        del hist[:-40]

    if ok and not force:
        monitor_runtime["last_alert_sent_mono"] = now_m
        monitor_runtime["last_alert_sig"] = alert_sig
        monitor_runtime["alert_active"] = True
        if not monitor_runtime.get("active_stall_context"):
            monitor_runtime["active_stall_context"] = {
                "started_mono": now_m - float(delay_s),
                "alerted_mono": now_m,
                "started_iso": datetime.now().isoformat(),
                "stall_source": stall_src,
                "stall_reason": body,
                "root_cause": str(evaluation.get("root_cause") or body),
                "stalled_node": str(evaluation.get("active_node_label") or ""),
                "stalled_part_label": str(evaluation.get("part_label") or ""),
                "stalled_line": int(evaluation.get("frontier_line") or 0),
                "stalled_file": str(evaluation.get("active_file_name") or ""),
            }
        try:
            await state.ws_manager.broadcast({
                "type": "pipeline_stall_alert",
                "alert": record,
                "evaluation": evaluation,
            })
        except Exception:
            pass

    return {"status": "ok" if ok else "error", "alert": record, "adb_result": res}


async def send_recovery_clear_to_secondary(
    evaluation: Dict[str, Any],
    secondary_serial: Optional[str] = None,
    *,
    resolution_summary: Optional[str] = None,
    original_root_cause: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Clears the red stall alarm on Pixel 10 AND posts an emerald-green 'Stall Resolved'
    notification detailing what root cause cleared, how it recovered, downtime duration,
    and current live pipeline status (plus updates the live progress card).
    """
    ser = secondary_serial or monitor_runtime.get("secondary_serial")
    stall_ctx = dict(monitor_runtime.get("active_stall_context") or {})
    now_m = time.monotonic()

    monitor_runtime["alert_active"] = False
    monitor_runtime["last_alert_sig"] = None
    monitor_runtime["active_stall_context"] = None
    monitor_runtime["last_stall_recovered_mono"] = now_m

    downtime_s = int(
        round(max(0.0, now_m - float(stall_ctx.get("started_mono") or now_m)))
    ) if stall_ctx.get("started_mono") else 0
    dur_str = _format_duration_short(downtime_s) if downtime_s > 0 else ""

    trace_res = _latest_trace_resolution_after(str(stall_ctx.get("started_iso") or ""))
    resolved_cause = str(
        original_root_cause
        or stall_ctx.get("root_cause")
        or stall_ctx.get("stall_reason")
        or (trace_res.get("reason") if isinstance(trace_res, dict) else "")
        or "Previous advancement stall"
    ).strip()

    if resolution_summary:
        res_summary = str(resolution_summary).strip()
    elif isinstance(trace_res, dict) and (trace_res.get("recovery_action") or trace_res.get("reason")):
        act = str(trace_res.get("recovery_action") or "").strip()
        rsn = str(trace_res.get("reason") or "").strip()
        res_summary = f"{act} ({rsn})" if (act and rsn and act.lower() not in rsn.lower()) else (act or rsn)
    elif evaluation.get("status") == "COMPLETED":
        res_summary = f"Completed {evaluation.get('part_label') or 'part'} ({evaluation.get('line_label') or '100%'})"
    else:
        res_summary = (
            f"Process advancing on {evaluation.get('active_node_label') or 'pipeline'} · "
            f"{evaluation.get('line_label') or ''}".strip(" ·")
        )

    part_lbl = str(evaluation.get("part_label") or stall_ctx.get("stalled_part_label") or "Active")
    title = (
        f"Stall Resolved — Completed ({part_lbl})"
        if evaluation.get("status") == "COMPLETED"
        else f"Stall Resolved — Resuming ({part_lbl})"
    )
    msg = f"{res_summary}" + (f" (stalled {dur_str})" if dur_str else "")

    monitor_runtime["last_resolution_summary"] = res_summary[:140]
    monitor_runtime["last_resolution_at_iso"] = datetime.now().isoformat()
    monitor_runtime["last_resolution_until_mono"] = now_m + 20.0

    notify_user = bool(monitor_config.get("secondary_status_updates_enabled", True))
    if not ser:
        return {"status": "skipped", "reason": "no_secondary_device", "resolution_summary": res_summary}

    extras = {
        "backend_url": detect_local_backend_url(),
        "session_id": str(evaluation.get("session_id") or DEFAULT_SESSION_ID)[:64],
        "session_name": str(evaluation.get("session_name") or "Capture")[:64],
        "title": title[:96],
        "message": msg[:220],
        "original_root_cause": resolved_cause[:180],
        "resolution_summary": res_summary[:180],
        "downtime_seconds": downtime_s,
        "project_name": str(evaluation.get("project_name") or "Rehydrate")[:80],
        "part_label": part_lbl[:32],
        "file_name": str(evaluation.get("active_file_name") or "")[:96],
        "file_path": str(evaluation.get("active_file_path") or "")[:160],
        "file_type": str(evaluation.get("active_file_type_label") or "")[:64],
        "activity_headline": str((evaluation.get("activity") or {}).get("headline") or "")[:160],
        "line_label": str(evaluation.get("line_label") or "")[:48],
        "dag_node": str(evaluation.get("active_node_label") or "Running")[:48],
        "stage": str(evaluation.get("active_group_stage") or "")[:120],
        "status": str(evaluation.get("status") or "RUNNING")[:24],
        "completion_pct": int(round(float(evaluation.get("completion_percent") or 0.0))),
        "is_running": bool(evaluation.get("is_running")),
        "map_summary": str(evaluation.get("map_summary") or "")[:96],
        "notify_user": notify_user,
    }
    cmd = build_broadcast_command(ACTION_PIPELINE_RECOVERED, extras)
    res = await adb.run_adb_shell(cmd, ser, timeout=4.0)
    ok = res.get("status") == "ok"

    nav_meta = _alert_navigation_metadata_from_record(evaluation)
    record = {
        "timestamp_iso": datetime.now().isoformat(),
        "event_kind": "recovered",
        "session_id": str(evaluation.get("session_id") or DEFAULT_SESSION_ID),
        "session_name": str(evaluation.get("session_name") or "Capture"),
        "project_name": str(evaluation.get("project_name") or "Rehydrate"),
        "part_label": part_lbl,
        "file_name": str(evaluation.get("active_file_name") or ""),
        "file_type": str(evaluation.get("active_file_type_label") or ""),
        "line_label": str(evaluation.get("line_label") or ""),
        "dag_node": str(evaluation.get("active_node_label") or ""),
        "activity_headline": str((evaluation.get("activity") or {}).get("headline") or ""),
        "secondary_serial": ser,
        "secondary_model": monitor_runtime.get("secondary_model") or monitor_config.get("secondary_device_model"),
        "title": title,
        "message": msg,
        "root_cause": resolved_cause,
        "resolution_summary": res_summary,
        "downtime_seconds": downtime_s,
        "is_test": False,
        "delivered": ok,
        **nav_meta,
    }
    hist = monitor_runtime.setdefault("alert_history", [])
    hist.append(record)
    if len(hist) > 40:
        del hist[:-40]

    try:
        await state.ws_manager.broadcast({
            "type": "pipeline_stall_recovered",
            "event": record,
            "evaluation": evaluation,
        })
    except Exception:
        pass

    return {"status": "ok" if ok else "error", "serial": ser, "event": record, "adb_result": res}


async def send_status_update_to_secondary(
    evaluation: Dict[str, Any],
    secondary_serial: Optional[str] = None,
    *,
    event_kind: str = "progress",
    title: str = "",
    message: str = "",
    issue_detail: str = "",
    resolution_detail: str = "",
    alert_user: bool = False,
    force: bool = False,
) -> Dict[str, Any]:
    """
    Sends an issue-resolution, milestone, or live process status update broadcast to Pixel 10.
    - When `alert_user=True`, Pixel 10 posts a resolution/milestone notification on CHANNEL_ID_STATUS
      AND refreshes the ongoing progress card.
    - When `alert_user=False`, Pixel 10 quietly updates only the live progress card (no sound/buzz).
    """
    if not force and not monitor_config.get("secondary_status_updates_enabled", True):
        return {"status": "skipped", "reason": "secondary_status_updates_disabled"}

    ser = secondary_serial or monitor_runtime.get("secondary_serial")
    if not ser:
        _, sec_dev = await resolve_primary_and_secondary_devices()
        ser = sec_dev.get("serial") if sec_dev else None
    if not ser:
        return {"status": "skipped", "reason": "secondary_device_not_connected"}

    part_lbl = str(evaluation.get("part_label") or "Part 1")
    proj_name = str(evaluation.get("project_name") or "Rehydrate")
    pct = int(round(float(evaluation.get("completion_percent") or 0.0)))
    dag_node = str(evaluation.get("active_node_label") or "Standby")
    active_file = str(evaluation.get("active_file_name") or "")
    line_lbl = str(evaluation.get("line_label") or "")

    eff_title = title or f"{proj_name} · {part_lbl} ({pct}%)"
    eff_msg = message or f"{dag_node} · {active_file} · {line_lbl}".strip(" ·")

    extras = {
        "backend_url": detect_local_backend_url(),
        "session_id": str(evaluation.get("session_id") or DEFAULT_SESSION_ID)[:64],
        "session_name": str(evaluation.get("session_name") or "Capture")[:64],
        "event_kind": str(event_kind or "progress")[:32],
        "alert_user": bool(alert_user),
        "title": eff_title[:96],
        "message": eff_msg[:220],
        "issue_detail": str(issue_detail or "")[:180],
        "resolution_detail": str(resolution_detail or "")[:180],
        "project_name": proj_name[:80],
        "part_label": part_lbl[:32],
        "file_name": active_file[:96],
        "file_path": str(evaluation.get("active_file_path") or "")[:160],
        "file_type": str(evaluation.get("active_file_type_label") or "")[:64],
        "activity_headline": str((evaluation.get("activity") or {}).get("headline") or "")[:160],
        "line_label": line_lbl[:48],
        "dag_node": dag_node[:48],
        "stage": str(evaluation.get("active_group_stage") or "")[:120],
        "status": str(evaluation.get("status") or "RUNNING")[:24],
        "completion_pct": pct,
        "is_running": bool(evaluation.get("is_running")),
        "map_summary": str(evaluation.get("map_summary") or "")[:96],
        "last_resolution": str(evaluation.get("last_resolution_summary") or "")[:140],
    }
    cmd = build_broadcast_command(ACTION_PIPELINE_STATUS_UPDATE, extras)
    res = await adb.run_adb_shell(cmd, ser, timeout=4.0)
    ok = res.get("status") == "ok"

    record = None
    if alert_user or force:
        nav_meta = _alert_navigation_metadata_from_record(evaluation)
        record = {
            "timestamp_iso": datetime.now().isoformat(),
            "event_kind": event_kind,
            "session_id": str(evaluation.get("session_id") or DEFAULT_SESSION_ID),
            "session_name": str(evaluation.get("session_name") or "Capture"),
            "project_name": proj_name,
            "part_label": part_lbl,
            "file_name": active_file,
            "file_type": str(evaluation.get("active_file_type_label") or ""),
            "line_label": line_lbl,
            "dag_node": dag_node,
            "activity_headline": str((evaluation.get("activity") or {}).get("headline") or ""),
            "secondary_serial": ser,
            "secondary_model": monitor_runtime.get("secondary_model") or monitor_config.get("secondary_device_model"),
            "title": eff_title,
            "message": eff_msg,
            "root_cause": issue_detail,
            "resolution_summary": resolution_detail,
            "is_test": bool(force and event_kind == "status_test"),
            "delivered": ok,
            **nav_meta,
        }
        hist = monitor_runtime.setdefault("alert_history", [])
        hist.append(record)
        if len(hist) > 40:
            del hist[:-40]
        try:
            await state.ws_manager.broadcast({
                "type": "pipeline_status_notification",
                "event": record,
                "evaluation": evaluation,
            })
        except Exception:
            pass

    return {"status": "ok" if ok else "error", "serial": ser, "event": record, "adb_result": res}


async def detect_and_dispatch_status_updates(
    evaluation: Dict[str, Any],
    secondary_serial: Optional[str] = None,
    *,
    now_mono: Optional[float] = None,
) -> List[Dict[str, Any]]:
    """
    Detects specific issue resolutions (auto-recovery, modal dismissal, restart),
    part/bundle completion milestones, and live process status updates, dispatching
    appropriately tiered notifications to Pixel 10 without buzzing on routine ticks.
    """
    dispatched: List[Dict[str, Any]] = []
    t_mono = time.monotonic() if now_mono is None else float(now_mono)
    seen_ids: set = monitor_runtime.setdefault("seen_trace_event_ids", set())
    trace = state.project_diagnostics_trace or {}
    logs = list(trace.get("stop_and_restart_log") or [])

    # Seed existing historical event IDs on first evaluation so overnight events never fire spuriously
    if not monitor_runtime.get("trace_baseline_initialized"):
        for ev in logs:
            eid = str(ev.get("id") or "")
            if eid:
                seen_ids.add(eid)
        monitor_runtime["trace_baseline_initialized"] = True
        if evaluation.get("project_id"):
            monitor_runtime["last_notified_part_key"] = (evaluation.get("project_id"), evaluation.get("part_number"))
        monitor_runtime["last_notified_bundle_complete"] = bool(evaluation.get("bundle_completed"))
        return dispatched

    if not monitor_config.get("secondary_status_updates_enabled", True) or not secondary_serial:
        # Still track IDs so re-enabling doesn't burst old events
        for ev in logs:
            eid = str(ev.get("id") or "")
            if eid:
                seen_ids.add(eid)
        return dispatched

    part_lbl = str(evaluation.get("part_label") or "Part 1")
    proj_name = str(evaluation.get("project_name") or "Rehydrate")
    just_recovered = (t_mono - float(monitor_runtime.get("last_stall_recovered_mono") or 0.0)) < 6.0
    sent_any_alerting_update = False

    # 1. Inspect NEW diagnostic trace events (specific issue resolutions & auto-recoveries)
    for ev in logs[-12:]:
        eid = str(ev.get("id") or "")
        if not eid or eid in seen_ids:
            continue
        seen_ids.add(eid)
        if len(seen_ids) > 2000:
            monitor_runtime["seen_trace_event_ids"] = set(list(seen_ids)[-1000:])
            seen_ids = monitor_runtime["seen_trace_event_ids"]

        etype = str(ev.get("event_type") or "")
        reason = str(ev.get("reason") or "").strip()
        rec_act = str(ev.get("recovery_action") or "").strip()
        ev_node = NODE_FRIENDLY_LABELS.get(str(ev.get("node_id") or ""), str(ev.get("node_id") or ""))

        if etype == "LOOP_AUTO_RECOVERED":
            summary = rec_act or reason or "Pipeline auto-recovered and continued"
            monitor_runtime["last_resolution_summary"] = summary[:140]
            monitor_runtime["last_resolution_at_iso"] = datetime.now().isoformat()
            monitor_runtime["last_resolution_until_mono"] = t_mono + 20.0
            if not just_recovered:
                r = await send_status_update_to_secondary(
                    evaluation,
                    secondary_serial=secondary_serial,
                    event_kind="issue_resolved",
                    title=f"Issue Auto-Resolved ({part_lbl})",
                    message=summary,
                    issue_detail=f"{ev_node}: {reason}".strip(": "),
                    resolution_detail=rec_act or "Capture resumed automatically",
                    alert_user=True,
                )
                dispatched.append(r)
                sent_any_alerting_update = True
        elif etype == "MINI_MODAL_RESOLVED":
            summary = rec_act or reason or "Blocking modal/overlay dismissed"
            monitor_runtime["last_resolution_summary"] = summary[:140]
            monitor_runtime["last_resolution_at_iso"] = datetime.now().isoformat()
            monitor_runtime["last_resolution_until_mono"] = t_mono + 20.0
            r = await send_status_update_to_secondary(
                evaluation,
                secondary_serial=secondary_serial,
                event_kind="issue_resolved",
                title=f"Overlay Issue Resolved ({part_lbl})",
                message=summary,
                issue_detail=reason or "Blocking dialog/modal detected",
                resolution_detail=rec_act or "Modal dismissed & capture continuing",
                alert_user=True,
            )
            dispatched.append(r)
            sent_any_alerting_update = True
        elif etype == "LOOP_AUTO_RECOVERY_STARTED":
            r = await send_status_update_to_secondary(
                evaluation,
                secondary_serial=secondary_serial,
                event_kind="auto_recovering",
                title=f"Auto-Recovery Running ({part_lbl})",
                message=reason or f"Recovering issue on {ev_node or evaluation.get('active_node_label')}",
                issue_detail=reason,
                resolution_detail=rec_act or "Running automated recovery detour (R)",
                alert_user=True,
            )
            dispatched.append(r)
            sent_any_alerting_update = True
        elif etype == "LOOP_RESTARTED" and not just_recovered:
            down_fmt = str(ev.get("downtime_formatted") or "").strip()
            msg = (rec_act or reason or "Pipeline resumed") + (f" (after {down_fmt})" if down_fmt and down_fmt not in (rec_act or reason) else "")
            r = await send_status_update_to_secondary(
                evaluation,
                secondary_serial=secondary_serial,
                event_kind="resumed",
                title=f"Process Resumed ({part_lbl})",
                message=msg,
                issue_detail=reason,
                resolution_detail=rec_act or f"Active on {evaluation.get('active_node_label')}",
                alert_user=True,
            )
            dispatched.append(r)
            sent_any_alerting_update = True
        elif etype == "LAST_LINE_OCR_COMPLETED":
            r = await send_status_update_to_secondary(
                evaluation,
                secondary_serial=secondary_serial,
                event_kind="milestone",
                title=f"{part_lbl} Capture Complete ({proj_name})",
                message=reason or f"Reached {evaluation.get('line_label')} · proceeding to verification & stitching",
                resolution_detail=f"{evaluation.get('map_summary')}",
                alert_user=True,
            )
            dispatched.append(r)
            sent_any_alerting_update = True

    # 2. Part transition & Bundle completion milestones
    cur_part_key = (evaluation.get("project_id"), evaluation.get("part_number"))
    prev_part_key = monitor_runtime.get("last_notified_part_key")
    if evaluation.get("is_running") and cur_part_key[0]:
        if prev_part_key and prev_part_key[0] and cur_part_key != prev_part_key:
            r = await send_status_update_to_secondary(
                evaluation,
                secondary_serial=secondary_serial,
                event_kind="milestone",
                title=f"Advanced to {part_lbl} ({proj_name})",
                message=f"Now scanning {evaluation.get('active_file_name')} · {evaluation.get('active_node_label')}",
                resolution_detail=f"{evaluation.get('map_summary')}",
                alert_user=True,
            )
            dispatched.append(r)
            sent_any_alerting_update = True
        monitor_runtime["last_notified_part_key"] = cur_part_key

    bundle_done = bool(evaluation.get("bundle_completed"))
    if bundle_done and not monitor_runtime.get("last_notified_bundle_complete"):
        monitor_runtime["last_notified_bundle_complete"] = True
        r = await send_status_update_to_secondary(
            evaluation,
            secondary_serial=secondary_serial,
            event_kind="bundle_complete",
            title=f"Bundle Complete: {proj_name}",
            message=f"All parts finished ({part_lbl}) · {evaluation.get('map_summary')}",
            resolution_detail="Ready for Sandbox IDE & export",
            alert_user=True,
        )
        dispatched.append(r)
        sent_any_alerting_update = True
    elif not bundle_done:
        monitor_runtime["last_notified_bundle_complete"] = False

    # 3. Quiet live process status card refresh (silent, no buzz — updates progress bar & active stage)
    if not sent_any_alerting_update and not evaluation.get("stall_detected"):
        pct_bucket = int(round(float(evaluation.get("completion_percent") or 0.0))) // 5
        status_sig = (
            evaluation.get("project_id"),
            evaluation.get("part_number"),
            evaluation.get("status"),
            evaluation.get("active_group_id"),
            evaluation.get("active_node_label"),
            evaluation.get("active_file_name"),
            pct_bucket,
        )
        min_int = float(monitor_config.get("live_status_min_interval_s", 12.0) or 12.0)
        last_sig = monitor_runtime.get("last_status_push_sig")
        last_push = float(monitor_runtime.get("last_status_push_mono") or 0.0)
        should_refresh_card = (
            (evaluation.get("is_running") and status_sig != last_sig and (t_mono - last_push) >= min_int)
            or (
                last_sig is not None
                and status_sig[2] != last_sig[2]  # RUNNING -> COMPLETED / STOPPED transition
                and (t_mono - last_push) >= 2.0
            )
        )
        if should_refresh_card:
            r = await send_status_update_to_secondary(
                evaluation,
                secondary_serial=secondary_serial,
                event_kind="progress",
                alert_user=False,
            )
            if r.get("status") == "ok":
                monitor_runtime["last_status_push_sig"] = status_sig
                monitor_runtime["last_status_push_mono"] = t_mono
            dispatched.append(r)

    return dispatched


async def notify_pipeline_halted_immediately(
    *,
    halt_reason: str,
    halted_node_id: str = "",
    halted_group_id: str = "",
    stall_source: str = "pipeline_halted",
    title_override: Optional[str] = None,
    action_required_override: Optional[str] = None,
    bypass_cooldown: bool = True,
    urgent: bool = False,
) -> Dict[str, Any]:
    """
    Immediately pushes a SEVERE / CRITICAL Pipeline Halted alert to Pixel 10 and flashes
    Pixel 8 HUD red the moment a DAG pipeline halts unexpectedly (or Teams reports 'Incorrect PIN'),
    without waiting for poll delay.
    """
    eff_stall_source = str(stall_source or "pipeline_halted").strip() or "pipeline_halted"
    is_urgent = bool(urgent or eff_stall_source in ("teams_incorrect_pin", "teams_pin_lockout"))
    if not monitor_config.get("enabled", True) and not is_urgent:
        return {"status": "disabled"}
    ev = evaluate_data_driven_progress()
    node_lbl = NODE_FRIENDLY_LABELS.get(halted_node_id, halted_node_id or ev.get("active_node_label") or "Pipeline")
    action_req = (
        str(action_required_override).strip()
        if action_required_override and str(action_required_override).strip()
        else "Pipeline stopped unexpectedly — inspect failed node & tap Repair & Resume in Rehydrate"
    )
    ev = {
        **ev,
        "status": "HALTED",
        "pipeline_halted": True,
        "is_halted": True,
        "severity": "critical",
        "halted_node_id": halted_node_id or ev.get("halted_node_id") or "troubleshoot_recovery",
        "halted_node_label": node_lbl,
        "halt_error": halt_reason,
        "halt_action_required": action_req,
        "pin_lockout_active": bool(eff_stall_source in ("teams_incorrect_pin", "teams_pin_lockout")),
        "waiting_for_manual_pin_resolution": bool(eff_stall_source in ("teams_incorrect_pin", "teams_pin_lockout")),
        "can_retry_continue_dag": True,
        "stall_detected": True,
        "stall_source": eff_stall_source,
        "root_cause": halt_reason,
        "stall_reason": f"URGENT: {halt_reason} ({ev.get('project_name')} {ev.get('part_label')})" if is_urgent else f"SEVERE: {halt_reason} ({ev.get('project_name')} {ev.get('part_label')})",
        "should_alert_secondary": True,
    }
    monitor_runtime["last_evaluation"] = ev
    primary_serial, secondary_dev = await resolve_primary_and_secondary_devices()
    sec_serial = secondary_dev.get("serial") if secondary_dev else None
    alert_res = await send_stall_alert_to_secondary(
        ev,
        secondary_serial=sec_serial,
        bypass_cooldown=bypass_cooldown,
        title_override=title_override,
        urgent=is_urgent,
    )
    overlay_res = await push_overlay_status_to_primary(ev, primary_serial=primary_serial, force=True)
    return {"status": "ok", "alert": alert_res, "overlay": overlay_res}


def _pick_monitored_session_id() -> str:
    """
    Prefers any running or unexpectedly halted session over an idle default session for background monitoring.
    Purely in-memory O(N) inspection — NEVER invokes `list_sessions()` or SQLite queries on the asyncio event loop.
    """
    try:
        with session_manager._lock:
            live_sessions = [
                ctx for ctx in session_manager._sessions.values()
                if not getattr(ctx, "terminated", False)
            ]
        for ctx in live_sessions:
            if (
                ctx.is_any_dag_running()
                or bool(getattr(ctx, "capture_loop_running", False))
            ):
                return str(ctx.session_id or DEFAULT_SESSION_ID)
        for ctx in live_sessions:
            orch = getattr(ctx, "orchestration_state", None) or {}
            dag_nodes = ((getattr(ctx, "dag_state", None) or {}).get("nodes") or {})
            if (
                orch.get("pipeline_halted_unexpectedly")
                or orch.get("teams_pin_incorrect_halted")
                or bool((orch.get("teams_pin_lockout_guard") or {}).get("locked"))
                or str(orch.get("status") or "").upper() in ("HALTED", "ERROR")
                or any(
                    isinstance(nd, dict) and (nd.get("status") in ("error", "failed", "aborted") or nd.get("error"))
                    for nd in list(dag_nodes.values())
                )
            ):
                return str(ctx.session_id or DEFAULT_SESSION_ID)
    except Exception:
        pass
    return DEFAULT_SESSION_ID


_watchdog_remediating_sessions: set[str] = set()
_pin_resolution_watching_sessions: set[str] = set()
_pin_resolution_probe_last_mono: Dict[str, float] = {}


async def retry_and_continue_dag_after_halt(
    *,
    session_id: Optional[str] = None,
    project_id: Optional[str] = None,
    reset_pin_lockout: bool = True,
    verify_screen_first: bool = True,
    resume_mode: str = "continue_dag",
    serial: Optional[str] = None,
    secondary_serial: Optional[str] = None,
    trigger_source: str = "manual_retry_continue_dag",
) -> Dict[str, Any]:
    """
    Clears an active Teams Incorrect PIN / lockout halt (or general pipeline stall/halt)
    after the operator has resolved the issue on Pixel 8, resets the recovery circuit breaker,
    and seamlessly hands off to R.3 (`auto_resume_handoff`) to continue the DAG flow from the
    current frontier line without losing progress.

    STRICT SAFETY INVARIANT:
    - Never submits automated Teams PIN keystrokes.
    - When `verify_screen_first=True` on a live non-mock device and PIN lockout is active,
      performs a strictly read-only screenshot check first and returns `status='still_locked'`
      if Teams is STILL showing an auth / 'Incorrect PIN' screen.
    """
    eff_sid = sanitize_session_id(session_id) if session_id else _pick_monitored_session_id()
    tok = set_current_session_id(eff_sid)
    try:
        primary_ser = serial
        sec_ser = secondary_serial
        if not primary_ser or not sec_ser:
            res_pri, res_sec_dev = await resolve_primary_and_secondary_devices()
            primary_ser = primary_ser or res_pri
            if not sec_ser and isinstance(res_sec_dev, dict):
                sec_ser = res_sec_dev.get("serial")

        orch = state.orchestration_state or {}
        pin_guard = orch.get("teams_pin_lockout_guard") if isinstance(orch.get("teams_pin_lockout_guard"), dict) else {}
        pin_lockout_was_active = bool(
            pin_guard.get("locked")
            or orch.get("teams_pin_incorrect_halted")
            or adb.get_teams_pin_lockout_guard().get("locked")
        )
        orig_cause = str(
            orch.get("halt_reason")
            or pin_guard.get("failure_reason")
            or "Pipeline halted / stalled"
        ).strip()[:220]

        is_mock_dev = bool(not primary_ser or "mock" in str(primary_ser).lower())
        probe_res: Optional[Dict[str, Any]] = None
        if verify_screen_first and pin_lockout_was_active and not is_mock_dev:
            probe_res = await adb.probe_desktop_pin_resolved_readonly(serial=primary_ser)
            if probe_res.get("checked") and probe_res.get("auth_still_active"):
                msg = (
                    "Teams PIN / 'Incorrect PIN' screen is still visible on Pixel 8 Desktop. "
                    "Finish entering the PIN manually on Pixel 8, then tap Continue DAG again "
                    "(or use Force Continue)."
                )
                return {
                    "status": "still_locked",
                    "recovered": False,
                    "pin_still_required": True,
                    "pin_lockout_cleared": False,
                    "screen_state": str(probe_res.get("screen_state") or ""),
                    "probe": probe_res,
                    "session_id": eff_sid,
                    "message": msg,
                    "monitor": get_monitor_status_snapshot(),
                }

        eff_pid = str(project_id or state.get_current_project_id() or "").strip()

        # 1. Clear PIN lockout guard & halt flags (ZERO automated PIN keystrokes!)
        if reset_pin_lockout or pin_lockout_was_active:
            adb._mark_teams_pin_verified_unlocked("desktop")
            adb.reset_teams_pin_lockout_guard(
                f"Resolved via {trigger_source} ({resume_mode})"
            )

        try:
            from dag_nodes.halt_diagnostics_node import reset_recovery_circuit_breaker
            reset_recovery_circuit_breaker(project_id=eff_pid or None)
        except Exception:
            pass

        state.orchestration_state.update({
            "user_stopped_pipeline": False,
            "scan_aborted": False,
            "teams_pin_incorrect_halted": False,
            "pipeline_halted_unexpectedly": False,
            "manual_attention_required": False,
            "halt_reason": None,
            "halted_node_id": None,
            "halted_group_id": None,
            "halted_at_iso": None,
        })

        tr_node = state.dag_state.get("nodes", {}).get("troubleshoot_recovery")
        if isinstance(tr_node, dict):
            tr_node.update({
                "status": "completed" if pin_lockout_was_active else "idle",
                "is_active": False,
                "error": None,
                "telemetry_insight": (
                    "Teams PIN resolved — continuing DAG flow"
                    if pin_lockout_was_active
                    else "Halt cleared — resuming DAG flow"
                ),
            })
        tr_grp = state.dag_state.get("groups", {}).get("troubleshooting")
        if isinstance(tr_grp, dict) and tr_grp.get("status") in ("error", "failed", "active"):
            tr_grp["status"] = "completed" if pin_lockout_was_active else "idle"
            if isinstance(tr_grp.get("progress"), dict):
                tr_grp["progress"]["error"] = None

        # Clear stale error on part_metadata_scan if halted during map scan
        pms_node = state.dag_state.get("nodes", {}).get("part_metadata_scan")
        if isinstance(pms_node, dict) and (pms_node.get("status") in ("error", "failed", "aborted") or pms_node.get("error")):
            pms_node.update({"status": "idle", "is_active": False, "error": None})

        # 2. Hand off to R.3 (`auto_resume_handoff`) to realign frontier & relaunch G3 worker
        worker_spawned = False
        resume_target_line = 0
        r3_data: Dict[str, Any] = {}
        has_live_project = bool(
            eff_pid and not state.is_project_id_deleted(eff_pid) and db.get_project(eff_pid) is not None
        )
        classification = "teams_pin_manually_resolved" if pin_lockout_was_active else "manual_retry_continue"
        playbook = "pin_resolved_auto_continue" if pin_lockout_was_active else "manual_retry_continue"

        if has_live_project:
            from dag_nodes.auto_resume_handoff_node import AutoResumeHandoffNode
            from dag_nodes.base import DagBlackboard

            bb = DagBlackboard(
                project_id=eff_pid,
                active_serial=primary_ser,
                payload={
                    "project_id": eff_pid,
                    "serial": primary_ser,
                    "classification": classification,
                    "remediation_playbook": playbook,
                    "exact_root_cause": orig_cause,
                    "halt_reason": orig_cause,
                    "spawn_worker_if_idle": True,
                    "skip_viewport_align": bool(is_mock_dev or (probe_res and probe_res.get("editor_visible"))),
                },
            )
            r3_res = await AutoResumeHandoffNode().execute_core(bb)
            r3_data = dict(r3_res.data or {}) if hasattr(r3_res, "data") else {}
            worker_spawned = bool(r3_data.get("worker_spawned", False))
            resume_target_line = int(r3_data.get("resume_target_line") or 0)
            if r3_res.status != "success":
                return {
                    "status": "error",
                    "recovered": False,
                    "pin_lockout_cleared": pin_lockout_was_active,
                    "session_id": eff_sid,
                    "project_id": eff_pid,
                    "message": str(r3_res.error or r3_res.message or "Failed to resume DAG flow"),
                    "r3": r3_data,
                    "monitor": get_monitor_status_snapshot(),
                }
        else:
            state.orchestration_state["status"] = "IDLE"

        res_summary = (
            (
                f"Teams PIN resolved — DAG flow automatically continued at Ln {resume_target_line:,}"
                if resume_target_line > 0
                else "Teams PIN resolved — DAG flow ready & continuing"
            )
            if pin_lockout_was_active
            else (
                f"DAG flow resumed from Ln {resume_target_line:,}"
                if resume_target_line > 0
                else "Halt cleared — DAG flow resumed"
            )
        )
        if trigger_source == "passive_pin_resolution_watcher":
            res_summary = f"Auto-Detected Manual PIN Unlock — {res_summary}"

        # 3. Record green resolution banner, clear Pixel 10 stall notice & sync Pixel 8 HUD
        fresh_ev = evaluate_data_driven_progress()
        try:
            await send_recovery_clear_to_secondary(
                fresh_ev,
                secondary_serial=sec_ser,
                resolution_summary=res_summary,
                original_root_cause=orig_cause,
            )
        except Exception:
            pass
        try:
            await push_overlay_status_to_primary(fresh_ev, primary_serial=primary_ser, force=True)
        except Exception:
            pass
        try:
            await state.ws_manager.broadcast({
                "type": "pipeline_stall_recovered",
                "session_id": eff_sid,
                "project_id": eff_pid,
                "pin_resolved": pin_lockout_was_active,
                "trigger_source": trigger_source,
                "worker_spawned": worker_spawned,
                "resume_target_line": resume_target_line,
                "message": res_summary,
                "dag": state.dag_state,
                "telemetry": state.latest_telemetry,
            })
        except Exception:
            pass

        return {
            "status": "resumed",
            "recovered": True,
            "pin_still_required": False,
            "pin_lockout_cleared": pin_lockout_was_active,
            "worker_spawned": worker_spawned,
            "resume_target_line": resume_target_line,
            "session_id": eff_sid,
            "project_id": eff_pid,
            "trigger_source": trigger_source,
            "probe": probe_res,
            "r3": r3_data,
            "message": res_summary,
            "monitor": get_monitor_status_snapshot(),
        }
    finally:
        reset_current_session_id(tok)


async def _try_auto_continue_after_manual_pin_resolution(
    evaluation: Dict[str, Any],
    *,
    session_id: str,
    primary_serial: Optional[str],
    secondary_serial: Optional[str],
    force_probe: bool = False,
    min_probe_interval_s: float = 4.0,
) -> Optional[Dict[str, Any]]:
    """
    Passive, strictly READ-ONLY resolution watcher for Teams PIN / 'Incorrect PIN' halts.
    While automated PIN entry remains safely locked (ZERO HID keystrokes/taps/PIN input!),
    periodically inspects Pixel 8 Desktop screenshots. The moment the operator finishes entering
    the PIN manually and the live Markdown editor is cleanly visible again, automatically unlocks
    the guard, clears the halt alert, and resumes the DAG flow from the frontier line.
    """
    if not evaluation.get("pin_lockout_active") or evaluation.get("is_running"):
        return None
    if session_id in _pin_resolution_watching_sessions:
        return None

    orch = state.orchestration_state or {}
    if orch.get("user_stopped_pipeline") or orch.get("scan_aborted"):
        return None

    if not primary_serial or "mock" in str(primary_serial).lower():
        return None

    now_m = time.monotonic()
    last_m = float(_pin_resolution_probe_last_mono.get(session_id, 0.0))
    if not force_probe and (now_m - last_m) < max(1.0, float(min_probe_interval_s)):
        return None
    _pin_resolution_probe_last_mono[session_id] = now_m

    _pin_resolution_watching_sessions.add(session_id)
    try:
        probe = await adb.probe_desktop_pin_resolved_readonly(serial=primary_serial)
        if not probe.get("resolved"):
            return {
                "status": "waiting_manual_pin",
                "recovered": False,
                "probe": probe,
            }

        # Operator manually unlocked Teams and the Markdown editor is cleanly visible!
        return await retry_and_continue_dag_after_halt(
            session_id=session_id,
            project_id=str(evaluation.get("project_id") or "") or None,
            reset_pin_lockout=True,
            verify_screen_first=False,
            resume_mode="auto_continue_pin_resolved",
            serial=primary_serial,
            secondary_serial=secondary_serial,
            trigger_source="passive_pin_resolution_watcher",
        )
    except Exception as pr_e:
        print(f"[DeviceMonitor] Passive PIN resolution check note: {pr_e}")
        return {"status": "probe_error", "recovered": False, "error": str(pr_e)}
    finally:
        _pin_resolution_watching_sessions.discard(session_id)


async def _try_watchdog_auto_remediate_halted_session(
    evaluation: Dict[str, Any],
    *,
    session_id: str,
    primary_serial: Optional[str],
    secondary_serial: Optional[str],
) -> Optional[Dict[str, Any]]:
    """
    Autonomous Watchdog -> Group R (`R.1 -> R.2 -> R.3 -> G3.1`) self-healing bridge.
    Whenever a monitored session sits in a recoverable HALTED state (e.g. unexpected G3.1 exit,
    folder view drift, transient ADB blip), automatically triggers bounded R.1->R.2->R.3
    remediation instead of repeating identical SEVERE alerts forever.
    Never overrides operator stop, deleted projects, or the Teams PIN 2992 lockout breaker.
    """
    if not evaluation.get("pipeline_halted") or evaluation.get("is_running"):
        return None
    if session_id in _watchdog_remediating_sessions:
        return None

    orch = state.orchestration_state or {}
    if orch.get("user_stopped_pipeline") or orch.get("scan_aborted"):
        return None
    pin_g = orch.get("teams_pin_lockout_guard") if isinstance(orch.get("teams_pin_lockout_guard"), dict) else {}
    if pin_g.get("locked") or orch.get("teams_pin_incorrect_halted"):
        return None

    try:
        from services.dag_catalog_service import get_scope_config
        r_cfg = get_scope_config("group", "troubleshooting")
    except Exception:
        r_cfg = {}

    if not bool(r_cfg.get("auto_remediate_unexpected_halts", True)):
        return None
    if not bool(r_cfg.get("watchdog_auto_remediate_halted_sessions", True)):
        return None

    # Only auto-remediate when the active project is genuinely incomplete
    pid = str(evaluation.get("project_id") or state.get_current_project_id() or "").strip()
    if not pid:
        return None
    if state.is_project_id_deleted(pid) or db.get_project(pid) is None:
        return None

    _watchdog_remediating_sessions.add(session_id)
    try:
        from routers.dag_helpers import execute_dag_group_halt_remediation
        rem = await execute_dag_group_halt_remediation(
            serial=primary_serial,
            payload={
                "project_id": pid,
                "halt_reason": str(evaluation.get("halt_error") or orch.get("halt_reason") or ""),
                "halted_node_id": str(evaluation.get("halted_node_id") or orch.get("halted_node_id") or "frame_acquire"),
                "halted_group_id": str(orch.get("halted_group_id") or "part_capture_alignment"),
                "frontier_line": int(evaluation.get("frontier_line") or 0),
                "target_total_lines": int(evaluation.get("target_total_lines") or 0),
                "capture_loop_dropped": bool(
                    "halted unexpectedly before completing" in str(evaluation.get("halt_error") or "").lower()
                ),
                "trigger_source": "watchdog_auto_remediate",
                "trigger_reason": str(evaluation.get("halt_error") or "Watchdog detected halted session"),
                "enforce_cooldown": True,
                "spawn_worker_if_idle": True,
                "max_auto_remediations_per_frontier": int(r_cfg.get("max_auto_remediations_per_frontier", 3) or 3),
            },
        )
        if rem.get("recovered") and secondary_serial:
            await send_status_update_to_secondary(
                evaluation,
                secondary_serial=secondary_serial,
                event_kind="auto_recovering",
                title=f"Auto-Remediation Resumed ({evaluation.get('part_label') or 'Part'})",
                message=str(rem.get("message") or f"R.1->R.3 recovered '{rem.get('classification')}' & resumed G3"),
                issue_detail=str(rem.get("exact_root_cause") or evaluation.get("halt_error") or ""),
                resolution_detail=f"Playbook: {rem.get('remediation_playbook')} -> Ln {int(rem.get('resume_target_line') or 0):,}",
                alert_user=True,
            )
        return rem
    except Exception as wd_e:
        print(f"[DeviceMonitor] Watchdog R.1->R.3 auto-remediation note: {wd_e}")
        return {"status": "error", "recovered": False, "error": str(wd_e)}
    finally:
        _watchdog_remediating_sessions.discard(session_id)


async def run_monitor_tick() -> Dict[str, Any]:
    """Executes one evaluation + Pixel 8 overlay push + gated Pixel 10 stall/resolution/status cycle."""
    if not monitor_config.get("enabled", True):
        return {"status": "disabled"}

    from services.session_manager import run_in_session_thread

    target_sid = _pick_monitored_session_id()
    tok = set_current_session_id(target_sid)
    try:
        # Offload SQLite/filesystem progress evaluation off the asyncio event loop
        evaluation = await run_in_session_thread(evaluate_data_driven_progress)
        primary_serial, secondary_dev = await resolve_primary_and_secondary_devices()
        sec_serial = secondary_dev.get("serial") if secondary_dev else None
        if sec_serial:
            await ensure_secondary_adb_reverse(sec_serial)

        auto_remediation_res: Optional[Dict[str, Any]] = None
        if evaluation.get("pin_lockout_active") and not evaluation.get("is_running"):
            auto_remediation_res = await _try_auto_continue_after_manual_pin_resolution(
                evaluation,
                session_id=target_sid,
                primary_serial=primary_serial,
                secondary_serial=sec_serial,
            )
            if isinstance(auto_remediation_res, dict) and auto_remediation_res.get("recovered"):
                evaluation = await run_in_session_thread(evaluate_data_driven_progress)
        elif evaluation.get("pipeline_halted") and not evaluation.get("is_running"):
            auto_remediation_res = await _try_watchdog_auto_remediate_halted_session(
                evaluation,
                session_id=target_sid,
                primary_serial=primary_serial,
                secondary_serial=sec_serial,
            )
            if isinstance(auto_remediation_res, dict) and auto_remediation_res.get("recovered"):
                evaluation = await run_in_session_thread(evaluate_data_driven_progress)

        alert_res: Dict[str, Any] = {"status": "skipped", "reason": "healthy"}
        status_updates: List[Dict[str, Any]] = []
        if evaluation.get("should_alert_secondary"):
            alert_res = await send_stall_alert_to_secondary(evaluation, secondary_serial=sec_serial)
        else:
            if monitor_runtime.get("alert_active"):
                alert_res = await send_recovery_clear_to_secondary(evaluation, secondary_serial=sec_serial)
                # Refresh evaluation so Pixel 8 overlay picks up the new resolution_banner right away
                evaluation = await run_in_session_thread(evaluate_data_driven_progress)
            status_updates = await detect_and_dispatch_status_updates(evaluation, secondary_serial=sec_serial)

        overlay_res = await push_overlay_status_to_primary(evaluation, primary_serial=primary_serial)
    finally:
        reset_current_session_id(tok)

    ev_public = {k: v for k, v in evaluation.items() if k != "_mapped_files"}
    return {
        "status": "ok",
        "evaluation": ev_public,
        "primary_serial": primary_serial,
        "secondary_serial": sec_serial,
        "overlay": overlay_res,
        "alert": alert_res,
        "auto_remediation": auto_remediation_res,
        "status_updates": status_updates,
    }


def _alert_navigation_metadata_from_record(src: Dict[str, Any]) -> Dict[str, Any]:
    """Extracts & normalizes structured map/part navigation metadata for stall alerts & notifications."""
    mi = src.get("map_info") if isinstance(src.get("map_info"), dict) else {}
    act = src.get("activity") if isinstance(src.get("activity"), dict) else {}
    bundle_id = str(src.get("bundle_id") or mi.get("bundle_id") or "").strip()
    project_id = str(src.get("project_id") or "").strip()
    map_file_name = str(src.get("map_file_name") or mi.get("map_file_name") or "").strip()
    part_file_name = str(src.get("part_file_name") or "").strip()
    part_number = int(src.get("part_number") or 0)
    map_page = int(src.get("map_page") or 0)
    map_line = int(src.get("map_line") or 0)
    part_line = int(src.get("part_line") or 0)

    text_blob = " ".join(
        str(x or "")
        for x in (
            src.get("title"),
            src.get("message"),
            src.get("stall_reason"),
            src.get("root_cause"),
            src.get("halt_error"),
            src.get("activity_headline"),
            act.get("headline"),
            src.get("file_name"),
            src.get("line_label"),
        )
    )

    if not map_file_name:
        mm = re.search(r"([A-Za-z0-9_.\-]+_map\.md)", text_blob, re.IGNORECASE)
        if mm:
            map_file_name = mm.group(1)
    if not part_file_name:
        pm = re.search(r"([A-Za-z0-9_.\-]+_part\d+\.md)", text_blob, re.IGNORECASE)
        if pm:
            part_file_name = pm.group(1)
    if part_number <= 0:
        pn_m = re.search(r"\bPart\s*(\d+)(?:/\d+)?\b", f"{src.get('part_label') or ''} {text_blob}", re.IGNORECASE)
        if pn_m:
            try:
                part_number = int(pn_m.group(1))
            except Exception:
                pass
    if map_page <= 0:
        mp_m = (
            re.search(r"Scanning\s+'[^']*_map\.md'\s*(\d+)/\d+", text_blob, re.IGNORECASE)
            or re.search(r"\bMap\s+Pg\s*(\d+)\b", text_blob, re.IGNORECASE)
        )
        if mp_m:
            try:
                map_page = int(mp_m.group(1))
            except Exception:
                pass
        elif str(act.get("kind") or "") in ("MAP_CAPTURE", "MAP_OCR"):
            map_page = int(act.get("current_page") or src.get("current_page") or 0)
    if map_line <= 0:
        ml_m = re.search(r"\bMap\s+Ln\s*([\d,]+)", text_blob, re.IGNORECASE)
        if ml_m:
            try:
                map_line = int(ml_m.group(1).replace(",", ""))
            except Exception:
                pass
        elif str(act.get("kind") or "") in ("MAP_CAPTURE", "MAP_OCR"):
            map_line = int(act.get("current_line") or src.get("processing_line") or 0)
    if part_line <= 0:
        pl_m = (
            re.search(r"\bfrontier\s+Ln\s*([\d,]+)", text_blob, re.IGNORECASE)
            or re.search(r"\bLn\s*([\d,]+)(?:/[\d,]+)?", text_blob, re.IGNORECASE)
        )
        if pl_m:
            try:
                part_line = int(pl_m.group(1).replace(",", ""))
            except Exception:
                pass
        if part_line <= 0:
            part_line = int(src.get("frontier_line") or src.get("processing_line") or 0)
    if map_line <= 0 and map_page > 0 and map_file_name:
        map_line = map_page

    return {
        "bundle_id": bundle_id,
        "project_id": project_id,
        "map_file_name": map_file_name,
        "map_page": map_page,
        "map_line": map_line,
        "part_number": part_number,
        "part_file_name": part_file_name,
        "part_line": part_line,
    }


def _enrich_alert_record_copy(rec: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(rec)
    nav = _alert_navigation_metadata_from_record(out)
    for k, v in nav.items():
        if not out.get(k) and v:
            out[k] = v
        elif k not in out:
            out[k] = v
    return out


def get_monitor_status_snapshot() -> Dict[str, Any]:
    ev = evaluate_data_driven_progress()
    ev_public = {k: v for k, v in ev.items() if k != "_mapped_files"}
    env_devs = config.get_device_env_config()
    return {
        "status": "success",
        "config": dict(monitor_config),
        "backend_url": detect_local_backend_url(),
        "env_devices": env_devs,
        "available_devices": list(monitor_runtime.get("available_devices") or []),
        "primary_device": {
            "connected": bool(monitor_runtime.get("primary_serial")),
            "serial": monitor_runtime.get("primary_serial"),
            "name": monitor_config.get("primary_device_name") or env_devs["primary"]["name"],
            "model": monitor_runtime.get("primary_model") or monitor_config.get("primary_device_model") or env_devs["primary"]["model"],
            "host": monitor_config.get("primary_device_host") or env_devs["primary"]["host"],
            "port": monitor_config.get("primary_device_port") or env_devs["primary"]["port"],
            "configured_address": env_devs["primary"]["address"],
            "overlay_enabled": bool(monitor_config.get("primary_overlay_enabled", True)),
            "auto_start": bool(monitor_config.get("auto_start_primary_overlay", True)),
        },
        "secondary_device": {
            "connected": bool(monitor_runtime.get("secondary_connected")),
            "serial": monitor_runtime.get("secondary_serial"),
            "name": monitor_config.get("secondary_device_name") or env_devs["secondary"]["name"],
            "model": monitor_runtime.get("secondary_model") or monitor_config.get("secondary_device_model") or env_devs["secondary"]["model"],
            "host": monitor_config.get("secondary_device_host") or env_devs["secondary"]["host"],
            "port": monitor_config.get("secondary_device_port") or env_devs["secondary"]["port"],
            "configured_address": env_devs["secondary"]["address"],
            "alerts_enabled": bool(monitor_config.get("secondary_alerts_enabled", True)),
            "status_updates_enabled": bool(monitor_config.get("secondary_status_updates_enabled", True)),
        },
        "alert_active": bool(monitor_runtime.get("alert_active")),
        "last_resolution": {
            "summary": str(monitor_runtime.get("last_resolution_summary") or ""),
            "timestamp_iso": str(monitor_runtime.get("last_resolution_at_iso") or ""),
        },
        "evaluation": ev_public,
        "recent_alerts": [_enrich_alert_record_copy(r) for r in list(reversed(monitor_runtime.get("alert_history") or []))[:15]],
    }


_mobile_dashboard_cache_lock = threading.Lock()
_mobile_dashboard_compute_lock = threading.Lock()
_mobile_dashboard_cache: Dict[str, Tuple[float, Any, Dict[str, Any]]] = {}

_monitor_tree_cache_lock = threading.Lock()
_monitor_tree_compute_lock = threading.Lock()
_monitor_tree_cache: Dict[str, Tuple[float, Any, Dict[str, Any]]] = {}


def _monitor_snapshot_fingerprint(req_sid: str) -> Any:
    db_sig: Tuple[str, int, int] = ("", 0, 0)
    try:
        db_p = Path(db.DB_PATH)
        st = db_p.stat() if db_p.exists() else None
        wal_p = Path(str(db_p) + "-wal")
        wst = wal_p.stat() if wal_p.exists() else None
        db_sig = (
            str(db_p),
            int(st.st_mtime_ns) if st else 0,
            int(wst.st_mtime_ns) if wst else 0,
        )
    except Exception:
        pass
    ctx = session_manager.get_session(req_sid)
    ctx_sig = (
        ctx.active_project_id if ctx else None,
        bool(ctx.capture_loop_running) if ctx else False,
        len(ctx.captured_frames) if (ctx and ctx.captured_frames is not None) else 0,
        len(ctx.document_lines) if (ctx and ctx.document_lines is not None) else 0,
        (ctx.dag_state or {}).get("current_active_node") if (ctx and isinstance(ctx.dag_state, dict)) else None,
        (ctx.latest_telemetry or {}).get("current_bottom_line") if (ctx and isinstance(ctx.latest_telemetry, dict)) else 0,
    )
    return (
        req_sid,
        db_sig,
        ctx_sig,
        monitor_runtime.get("primary_serial"),
        monitor_runtime.get("secondary_serial"),
        len(monitor_runtime.get("alert_history") or ()),
    )


def get_mobile_dashboard_snapshot(selected_session_id: Optional[str] = None) -> Dict[str, Any]:
    """
    Returns a complete real-time multi-session dashboard payload for the Pixel 10
    Rehydrate Companion Monitor app (with single-flight coalescing + 1.5s fingerprint cache
    so concurrent Android/web monitor polls never storm SQLite or the event loop).
    """
    req_sid = sanitize_session_id(selected_session_id) if selected_session_id else DEFAULT_SESSION_ID
    cache_key = req_sid
    fp = _monitor_snapshot_fingerprint(req_sid)
    now_m = time.monotonic()

    with _mobile_dashboard_cache_lock:
        entry = _mobile_dashboard_cache.get(cache_key)
        if entry is not None and entry[1] == fp and (now_m - entry[0]) < 1.5:
            return entry[2]

    with _mobile_dashboard_compute_lock:
        now_m2 = time.monotonic()
        with _mobile_dashboard_cache_lock:
            entry2 = _mobile_dashboard_cache.get(cache_key)
            if entry2 is not None and entry2[1] == fp and (now_m2 - entry2[0]) < 1.5:
                return entry2[2]

        result = _compute_mobile_dashboard_snapshot_uncached(selected_session_id=selected_session_id)
        with _mobile_dashboard_cache_lock:
            if len(_mobile_dashboard_cache) > 24:
                _mobile_dashboard_cache.clear()
            _mobile_dashboard_cache[cache_key] = (time.monotonic(), fp, result)
        return result


def _compute_mobile_dashboard_snapshot_uncached(selected_session_id: Optional[str] = None) -> Dict[str, Any]:
    req_sid = sanitize_session_id(selected_session_id) if selected_session_id else None
    raw_sessions = session_manager.list_sessions(current_session_id=req_sid or DEFAULT_SESSION_ID)

    session_cards: List[Dict[str, Any]] = []
    full_eval_by_sid: Dict[str, Dict[str, Any]] = {}
    running_count = 0
    stalled_count = 0
    halted_count = 0

    for s_meta in raw_sessions:
        sid = str(s_meta.get("session_id") or DEFAULT_SESSION_ID)
        tok = set_current_session_id(sid)
        try:
            ev = evaluate_data_driven_progress(readonly=True)
        finally:
            reset_current_session_id(tok)

        is_run = bool(ev.get("is_running") or s_meta.get("is_any_dag_running"))
        is_hlt = bool(ev.get("pipeline_halted") or ev.get("status") == "HALTED")
        is_stl = bool(ev.get("stall_detected") or is_hlt)
        if is_run:
            running_count += 1
        if is_stl:
            stalled_count += 1
        if is_hlt:
            halted_count += 1

        act = ev.get("activity") or {}
        fal = ev.get("file_at_line") or {}
        full_eval_by_sid[sid] = ev

        # Build live dynamic session description reflecting halted/stalled/running state + unique projects & progress
        s_desc = str(s_meta.get("description") or "")
        s_short_desc = str(s_meta.get("short_description") or "")
        try:
            from services.progress_hierarchy_service import build_dynamic_session_description
            desc_pair = build_dynamic_session_description(
                unique_bundles=list(s_meta.get("unique_bundles") or []),
                overall_pct=float(s_meta.get("overall_completion_pct") or 0.0),
                capture_pct=float(s_meta.get("capture_pct") or 0.0),
                ocr_pct=float(s_meta.get("ocr_pct") or 0.0),
                sandbox_pct=float(s_meta.get("sandbox_pct") or 0.0),
                total_parts=int(s_meta.get("total_parts") or s_meta.get("projects_count") or 0),
                total_files=int(s_meta.get("total_files") or 0),
                running_group_codes=list(s_meta.get("running_group_codes") or []),
                is_running=is_run,
                is_halted=is_hlt,
                is_stalled=is_stl and not is_hlt,
                halted_node_label=str(ev.get("halted_node_label") or ""),
                active_project_name=str(ev.get("project_name") or s_meta.get("active_project_name") or ""),
            )
            s_desc = desc_pair["description"]
            s_short_desc = desc_pair["short_description"]
        except Exception:
            pass

        session_cards.append({
            "session_id": sid,
            "name": str(s_meta.get("name") or sid),
            "description": s_desc,
            "short_description": s_short_desc,
            "is_default": bool(s_meta.get("is_default")),
            "db_backend": str(s_meta.get("db_backend") or "sqlite"),
            "db_name": str(s_meta.get("db_name") or ""),
            "device_model": str(s_meta.get("device_model") or "pixel_8"),
            "projects_count": int(s_meta.get("projects_count") or 0),
            "bundles_count": int(s_meta.get("bundles_count") or 0),
            "total_parts": int(s_meta.get("total_parts") or 0),
            "total_files": int(s_meta.get("total_files") or 0),
            "overall_completion_pct": float(s_meta.get("overall_completion_pct") or 0.0),
            "capture_pct": float(s_meta.get("capture_pct") or 0.0),
            "ocr_pct": float(s_meta.get("ocr_pct") or 0.0),
            "sandbox_pct": float(s_meta.get("sandbox_pct") or 0.0),
            "status": str(ev.get("status") or "IDLE"),
            "is_running": is_run,
            "is_stalled": is_stl,
            "is_halted": is_hlt,
            "severity": str(ev.get("severity") or ("critical" if is_hlt else "normal")),
            "halted_node_label": str(ev.get("halted_node_label") or ""),
            "halt_error": str(ev.get("halt_error") or ""),
            "project_id": str(ev.get("project_id") or ""),
            "project_name": str(ev.get("project_name") or s_meta.get("active_project_name") or "No Project"),
            "part_label": str(ev.get("part_label") or ""),
            "part_file_name": str(ev.get("part_file_name") or ""),
            "running_group_codes": list(s_meta.get("running_group_codes") or []),
            "ws_connections": int(s_meta.get("ws_connections") or 0),
            "activity_kind": str(act.get("kind") or "IDLE"),
            "activity_label": str(act.get("label") or "Standby"),
            "activity_headline": str(act.get("headline") or ""),
            "current_line": int(act.get("current_line") or 0),
            "total_lines": int(act.get("total_lines") or 0),
            "percent": int(act.get("percent") or 0),
            "active_file_name": str(fal.get("file_name") or ev.get("active_file_name") or ""),
            "active_file_type": str(fal.get("type_label") or ev.get("active_file_type_label") or ""),
            "active_file_skipped": bool(fal.get("skipped", False)),
            "dag_node_label": str(ev.get("halted_node_label") or ev.get("active_node_label") or "Standby"),
            "stall_reason": str(ev.get("stall_reason") or ""),
            "delay_seconds": float(ev.get("delay_seconds") or 0.0),
            "last_active_at": str(s_meta.get("last_active_at") or ""),
        })

    # Choose selected session: explicit valid request -> first halted -> first stalled -> first running -> default -> first
    chosen_sid = req_sid if (req_sid and req_sid in full_eval_by_sid) else None
    if not chosen_sid:
        chosen_sid = next((c["session_id"] for c in session_cards if c["is_halted"]), None)
    if not chosen_sid:
        chosen_sid = next((c["session_id"] for c in session_cards if c["is_stalled"]), None)
    if not chosen_sid:
        chosen_sid = next((c["session_id"] for c in session_cards if c["is_running"]), None)
    if not chosen_sid:
        chosen_sid = DEFAULT_SESSION_ID if DEFAULT_SESSION_ID in full_eval_by_sid else (
            session_cards[0]["session_id"] if session_cards else DEFAULT_SESSION_ID
        )

    sel_ev = full_eval_by_sid.get(chosen_sid) or {}
    sel_card = next((c for c in session_cards if c["session_id"] == chosen_sid), {})
    mapped_files_raw = list(sel_ev.get("_mapped_files") or [])
    # Cap huge parts gracefully to 120 items centered around the active file while reporting full count
    total_mapped_files = len(mapped_files_raw)
    if total_mapped_files > 120:
        act_pos = next((i for i, f in enumerate(mapped_files_raw) if f.get("is_active")), 0)
        lo = max(0, act_pos - 40)
        hi = min(total_mapped_files, lo + 120)
        mapped_files_out = mapped_files_raw[lo:hi]
    else:
        mapped_files_out = mapped_files_raw

    ev_clean = {k: v for k, v in sel_ev.items() if k != "_mapped_files"}
    selected_detail = {
        "session_id": chosen_sid,
        "session_name": str(sel_card.get("name") or sel_ev.get("session_name") or chosen_sid),
        "description": str(sel_card.get("description") or ""),
        "short_description": str(sel_card.get("short_description") or ""),
        "db_backend": str(sel_card.get("db_backend") or "sqlite"),
        "db_name": str(sel_card.get("db_name") or ""),
        "device_model": str(sel_card.get("device_model") or "pixel_8"),
        "projects_count": int(sel_card.get("projects_count") or 0),
        "bundles_count": int(sel_card.get("bundles_count") or 0),
        "total_parts": int(sel_card.get("total_parts") or 0),
        "total_files": int(sel_card.get("total_files") or 0),
        "overall_completion_pct": float(sel_card.get("overall_completion_pct") or 0.0),
        "capture_pct": float(sel_card.get("capture_pct") or 0.0),
        "ocr_pct": float(sel_card.get("ocr_pct") or 0.0),
        "sandbox_pct": float(sel_card.get("sandbox_pct") or 0.0),
        "is_default": bool(sel_card.get("is_default")),
        "ws_connections": int(sel_card.get("ws_connections") or 0),
        "running_group_codes": list(sel_card.get("running_group_codes") or []),
        "status": str(ev_clean.get("status") or "IDLE"),
        "is_running": bool(ev_clean.get("is_running")),
        "is_stalled": bool(ev_clean.get("stall_detected")),
        "is_halted": bool(ev_clean.get("pipeline_halted")),
        "severity": str(ev_clean.get("severity") or "normal"),
        "halted_node_id": str(ev_clean.get("halted_node_id") or ""),
        "halted_node_label": str(ev_clean.get("halted_node_label") or ""),
        "halt_error": str(ev_clean.get("halt_error") or ""),
        "halt_action_required": str(ev_clean.get("halt_action_required") or ""),
        "pin_lockout_active": bool(ev_clean.get("pin_lockout_active")),
        "waiting_for_manual_pin_resolution": bool(ev_clean.get("waiting_for_manual_pin_resolution")),
        "can_retry_continue_dag": bool(ev_clean.get("can_retry_continue_dag")),
        "project_id": str(ev_clean.get("project_id") or ""),
        "bundle_id": str(ev_clean.get("bundle_id") or ""),
        "project_name": str(ev_clean.get("project_name") or ""),
        "part_number": int(ev_clean.get("part_number") or 1),
        "total_parts": int(ev_clean.get("total_parts") or 1),
        "part_label": str(ev_clean.get("part_label") or ""),
        "part_file_name": str(ev_clean.get("part_file_name") or ""),
        "line_label": str(ev_clean.get("line_label") or ""),
        "captured_frames_count": int(ev_clean.get("captured_frames_count") or 0),
        "verified_lines_count": int(ev_clean.get("verified_lines_count") or 0),
        "execution_mode": str(ev_clean.get("execution_mode") or ""),
        "stall_source": str(ev_clean.get("stall_source") or "none"),
        "stall_reason": str(ev_clean.get("stall_reason") or ""),
        "root_cause": str(ev_clean.get("root_cause") or ""),
        "delay_seconds": float(ev_clean.get("delay_seconds") or 0.0),
        "capture_idle_seconds": float(ev_clean.get("capture_idle_seconds") or 0.0),
        "process_idle_seconds": float(ev_clean.get("process_idle_seconds") or 0.0),
        "resolution_banner": str(ev_clean.get("resolution_banner") or ""),
        "last_resolution_summary": str(ev_clean.get("last_resolution_summary") or ""),
        "last_resolution_at_iso": str(ev_clean.get("last_resolution_at_iso") or ""),
        "map_summary": str(ev_clean.get("map_summary") or ""),
        "activity": ev_clean.get("activity") or {},
        "file_at_line": ev_clean.get("file_at_line") or {},
        "map_info": ev_clean.get("map_info") or {},
        "dag_groups": ev_clean.get("dag_groups") or [],
        "text_capture_health": ev_clean.get("text_capture_health") or {},
        "latest_capture": ev_clean.get("latest_capture"),
        "mapped_files_total": total_mapped_files,
        "skipped_files_count": int(ev_clean.get("skipped_files_count") or 0),
        "mapped_files": mapped_files_out,
    }

    return {
        "status": "success",
        "server_time_iso": datetime.now().isoformat(),
        "backend_url": detect_local_backend_url(),
        "ws_lite_supported": True,
        "active_session_count": len(session_cards),
        "running_session_count": running_count,
        "stalled_session_count": stalled_count,
        "halted_session_count": halted_count,
        "selected_session_id": chosen_sid,
        "sessions": session_cards,
        "selected_session": selected_detail,
        "notifications": [_enrich_alert_record_copy(r) for r in list(reversed(monitor_runtime.get("alert_history") or []))[:40]],
        "primary_device": {
            "serial": monitor_runtime.get("primary_serial"),
        },
        "secondary_device": {
            "connected": bool(monitor_runtime.get("secondary_connected")),
            "serial": monitor_runtime.get("secondary_serial"),
            "model": monitor_runtime.get("secondary_model") or monitor_config.get("secondary_device_model"),
        },
    }


def _lookup_cached_bundle_map_summary(
    bundle_id: str = "",
    bundle_name: str = "",
    map_file_name: str = "",
) -> Dict[str, Any]:
    """Fast (< 5ms cached) lookup of `_map.md` summary metadata (frames count, audit, lines)."""
    try:
        from services.bundle_map_parser import list_bundle_map_summaries
        summaries = list_bundle_map_summaries() or {}
    except Exception:
        return {}
    if not isinstance(summaries, dict) or not summaries:
        return {}

    bid = str(bundle_id or "").strip()
    if bid and bid in summaries and isinstance(summaries[bid], dict):
        return dict(summaries[bid])

    def _norm(s: str) -> str:
        return re.sub(r"[^a-z0-9]+", "", str(s or "").lower())

    cand_norms = {
        _norm(x)
        for x in (
            bid,
            re.sub(r"^bundle_", "", bid, flags=re.I),
            bundle_name,
            map_file_name,
            re.sub(r"_?map\.md$", "", map_file_name, flags=re.I),
        )
        if _norm(x)
    }
    if not cand_norms:
        return {}

    for sk, sv in summaries.items():
        if not isinstance(sv, dict):
            continue
        sv_norms = {
            _norm(x)
            for x in (
                sk,
                sv.get("bundle_id"),
                sv.get("bundle_name"),
                sv.get("map_file_name"),
                re.sub(r"_?map\.md$", "", str(sv.get("map_file_name") or ""), flags=re.I),
            )
            if _norm(x)
        }
        if cand_norms & sv_norms:
            return dict(sv)
    return {}


def _resolve_map_frames_for_monitor(
    bundle_id: str = "",
    bundle_name: str = "",
    map_file_name: str = "",
    mp_state: Optional[Dict[str, Any]] = None,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """
    Resolves ALL captured `_map.md` frames (from `resolve_bundle_map_artifact`, live disk
    `p0_map_*.png` captures during G1, and in-memory `bundle_map_summary`) in a strictly
    read-only, zero-mutation manner.
    Returns `(normalized_frames, resolved_map_meta)`.
    """
    meta: Dict[str, Any] = {
        "bundle_id": str(bundle_id or "").strip(),
        "bundle_name": str(bundle_name or "").strip(),
        "map_file_name": str(map_file_name or "").strip(),
        "map_eof_total_lines": 0,
    }
    frames_by_id: Dict[str, Dict[str, Any]] = {}

    def _ingest_map_frame(mf: Dict[str, Any], fallback_idx: int, *, disk_stub: bool = False) -> None:
        if not isinstance(mf, dict):
            return
        fid = str(mf.get("frame_id") or mf.get("filename") or "").strip().replace(".png", "")
        if not fid:
            return
        pg = int(mf.get("page_index") or fallback_idx)
        top_l = int(mf.get("top_line") or 0)
        bot_l = int(mf.get("bottom_line") or 0)
        l_cnt = int(mf.get("lines_count") or mf.get("extracted_line_count") or (bot_l - top_l + 1 if (top_l > 0 and bot_l >= top_l) else 0))
        created = str(mf.get("captured_at") or mf.get("created_at") or "")
        existing = frames_by_id.get(fid)
        if existing:
            # Prefer richer metadata when merging live/snapshot + raw disk entries
            if top_l > 0 and existing["top_line"] <= 0:
                existing["top_line"] = top_l
                existing["disk_stub_no_meta"] = False
            if bot_l > 0 and existing["bottom_line"] <= 0:
                existing["bottom_line"] = bot_l
                existing["disk_stub_no_meta"] = False
            if l_cnt > 0 and existing["extracted_line_count"] <= 0:
                existing["extracted_line_count"] = l_cnt
            if created and not existing["created_at"]:
                existing["created_at"] = created
            return
        frames_by_id[fid] = {
            "frame_id": fid,
            "page_index": pg,
            "top_line": top_l,
            "bottom_line": bot_l,
            "created_at": created,
            "status": "captured",
            "model_used": "map_capture",
            "extracted_line_count": l_cnt,
            "is_map_frame": True,
            "disk_stub_no_meta": bool(disk_stub and top_l <= 0 and bot_l <= 0),
        }

    # 1. Check live in-memory G1 capture frames FIRST so an active scan reports exact live
    #    pages & line bounds instead of mixing in a stale snapshot from an earlier run!
    mp_d = mp_state if isinstance(mp_state, dict) else (state.multipart_bundle_state or {})
    bms = mp_d.get("bundle_map_summary") if isinstance(mp_d.get("bundle_map_summary"), dict) else {}
    def _norm_tok(s: Any) -> str:
        return re.sub(r"[^a-z0-9]+", "", str(s or "").lower())
    target_toks = {
        _norm_tok(x)
        for x in (meta["bundle_id"], re.sub(r"^bundle_", "", meta["bundle_id"], flags=re.I), meta["bundle_name"], meta["map_file_name"], re.sub(r"_?map\.md$", "", meta["map_file_name"], flags=re.I))
        if _norm_tok(x)
    }
    bms_toks = {
        _norm_tok(x)
        for x in (bms.get("bundle_id"), re.sub(r"^bundle_", "", str(bms.get("bundle_id") or ""), flags=re.I), bms.get("bundle_name"), bms.get("map_file_name"), re.sub(r"_?map\.md$", "", str(bms.get("map_file_name") or ""), flags=re.I))
        if _norm_tok(x)
    }
    bms_matches_target = bool(bms and (not target_toks or not bms_toks or (target_toks & bms_toks)))
    is_live_capturing_target = bool(bms_matches_target and bms.get("live_capturing"))

    if bms_matches_target:
        if bms.get("map_file_name") and not meta["map_file_name"]:
            meta["map_file_name"] = str(bms["map_file_name"])
        if bms.get("bundle_id") and not meta["bundle_id"]:
            meta["bundle_id"] = str(bms["bundle_id"])
        if bms.get("bundle_name") and not meta["bundle_name"]:
            meta["bundle_name"] = str(bms["bundle_name"])
        if int(bms.get("map_eof_total_lines") or 0) > meta["map_eof_total_lines"]:
            meta["map_eof_total_lines"] = int(bms["map_eof_total_lines"])
        for idx, mf in enumerate(bms.get("map_frames") or [], start=1):
            _ingest_map_frame(mf, idx, disk_stub=False)

    # 2. Fast mtime-cached snapshot + fallback disk/DB loader via bundle_map_parser
    if not is_live_capturing_target and (meta["bundle_id"] or meta["bundle_name"] or meta["map_file_name"]):
        try:
            from services.bundle_map_parser import load_map_frames_lightweight
            lw = load_map_frames_lightweight(
                meta["bundle_id"],
                meta["bundle_name"],
                meta["map_file_name"],
            )
            if isinstance(lw, dict):
                if lw.get("map_file_name"):
                    meta["map_file_name"] = str(lw["map_file_name"])
                if lw.get("bundle_id") and not meta["bundle_id"]:
                    meta["bundle_id"] = str(lw["bundle_id"])
                if lw.get("bundle_name") and not meta["bundle_name"]:
                    meta["bundle_name"] = str(lw["bundle_name"])
                meta["map_eof_total_lines"] = max(
                    meta["map_eof_total_lines"],
                    int(lw.get("map_eof_total_lines") or 0),
                    int(lw.get("map_end_line") or 0),
                )
                if isinstance(lw.get("ocr_lines_by_num"), dict):
                    meta["_ocr_lines_by_num"] = lw["ocr_lines_by_num"]
                for idx, mf in enumerate(lw.get("map_frames") or [], start=1):
                    _ingest_map_frame(mf, idx, disk_stub=False)
        except Exception:
            pass

    out = list(frames_by_id.values())
    out.sort(key=lambda f: (int(f.get("page_index") or 0), str(f.get("frame_id") or "")))
    return out, meta


def get_monitor_projects_tree(selected_session_id: Optional[str] = None) -> Dict[str, Any]:
    """
    Strictly READ-ONLY, session-scoped cascading hierarchy with single-flight coalescing
    and 1.5s fingerprint cache so concurrent monitor tree requests never storm SQLite.
    """
    req_sid = sanitize_session_id(selected_session_id) if selected_session_id else DEFAULT_SESSION_ID
    fp = _monitor_snapshot_fingerprint(req_sid)
    now_m = time.monotonic()

    with _monitor_tree_cache_lock:
        entry = _monitor_tree_cache.get(req_sid)
        if entry is not None and entry[1] == fp and (now_m - entry[0]) < 1.5:
            return entry[2]

    with _monitor_tree_compute_lock:
        now_m2 = time.monotonic()
        with _monitor_tree_cache_lock:
            entry2 = _monitor_tree_cache.get(req_sid)
            if entry2 is not None and entry2[1] == fp and (now_m2 - entry2[0]) < 1.5:
                return entry2[2]

        result = _compute_monitor_projects_tree_uncached(selected_session_id=selected_session_id)
        with _monitor_tree_cache_lock:
            if len(_monitor_tree_cache) > 24:
                _monitor_tree_cache.clear()
            _monitor_tree_cache[req_sid] = (time.monotonic(), fp, result)
        return result


def _compute_monitor_projects_tree_uncached(selected_session_id: Optional[str] = None) -> Dict[str, Any]:
    """
    Strictly READ-ONLY, session-scoped cascading hierarchy:
      Selected Session -> Unique Projects (Bundles) -> Unique Parts -> Unique Files
    with fine-grained attributes and 3-phase progress (`image_capture`, `ocr_inspect`,
    `sandbox_ide` + `overall_pct`) at EVERY level, plus dynamic session description.
    NEVER calls `db.activate_project()` or modifies any session or capture/OCR state.
    """
    from services.progress_hierarchy_service import (
        _clamp_pct,
        _collect_sqlite_metrics_for_projects,
        _compute_part_progress,
        _phase_status,
        build_dynamic_session_description,
    )
    from services.session_db_manager import make_session_db_name, session_db_manager

    req_sid = sanitize_session_id(selected_session_id) if selected_session_id else DEFAULT_SESSION_ID
    sess_ctx = session_manager.get_session(req_sid)
    tok = set_current_session_id(req_sid)
    try:
        ev = evaluate_data_driven_progress(readonly=True)
        active_pid = str(ev.get("project_id") or "")
        active_bid = str(ev.get("bundle_id") or "")
        active_line = int((ev.get("activity") or {}).get("current_line") or ev.get("frontier_line") or 0)
        session_mp = dict(state.multipart_bundle_state or {})
    finally:
        reset_current_session_id(tok)

    # 1. Collect strictly the unique projects belonging to `req_sid`
    #    Uses `db.get_projects()` filtered by `session_id == req_sid` so both live SQLite
    #    session isolation AND mocked unit tests stay 100% consistent, plus any extra projects
    #    recorded inside this session's dynamic DB or explicitly active in this session.
    owned_by_id: Dict[str, Dict[str, Any]] = {}
    other_session_bids: set[str] = set()
    try:
        all_projs_raw = db.get_projects() or []
    except Exception:
        all_projs_raw = []

    for p_row in all_projs_raw:
        if not isinstance(p_row, dict):
            continue
        pid = str(p_row.get("id") or "").strip()
        if not pid:
            continue
        psid = str(p_row.get("session_id") or "").strip() or DEFAULT_SESSION_ID
        if psid == req_sid:
            owned_by_id[pid] = p_row
        elif p_row.get("bundle_id"):
            other_session_bids.add(str(p_row["bundle_id"]).strip().lower())

    if session_db_manager._session_db_exists(req_sid):
        try:
            for sp in session_db_manager.list_session_projects(req_sid) or []:
                spid = str(sp.get("project_id") or "").strip()
                if spid and spid not in owned_by_id:
                    full_p = db.get_project(spid)
                    if full_p:
                        owned_by_id[spid] = full_p
        except Exception:
            pass

    if active_pid and active_pid not in owned_by_id and not (sess_ctx and sess_ctx.detached):
        try:
            act_p = db.get_project(active_pid)
            if act_p:
                owned_by_id[active_pid] = act_p
        except Exception:
            pass

    # Hydrate full project dicts (including codescan_index & counts) cleanly
    session_projects: List[Dict[str, Any]] = []
    for pid, raw_p in owned_by_id.items():
        try:
            full_p = db.get_project(pid) or raw_p
        except Exception:
            full_p = raw_p
        if isinstance(full_p, dict) and str(full_p.get("id") or "").strip():
            session_projects.append(full_p)

    try:
        from services.bundle_map_parser import list_bundle_map_summaries
        bm_summaries = list_bundle_map_summaries() or {}
    except Exception:
        bm_summaries = {}

    pids_all = [str(p["id"]) for p in session_projects]
    sql_map = _collect_sqlite_metrics_for_projects(pids_all)

    grouped: Dict[str, List[Dict[str, Any]]] = {}
    for p in session_projects:
        pid = str(p.get("id") or "").strip()
        bid = str(p.get("bundle_id") or "").strip() or f"standalone_{pid}"
        grouped.setdefault(bid, []).append(p)

    bundles_out: List[Dict[str, Any]] = []
    for bid, parts_raw in grouped.items():
        # Deduplicate parts strictly by project_id, sorted by part_number
        uniq_parts_map: Dict[str, Dict[str, Any]] = {}
        for p in parts_raw:
            uniq_parts_map[str(p["id"])] = p
        parts_dedup = list(uniq_parts_map.values())
        parts_dedup.sort(key=lambda r: (int(r.get("part_number") or 1), str(r.get("part_file_name") or r.get("name") or "")))

        rep = parts_dedup[0]
        bname = str(rep.get("bundle_name") or rep.get("name") or bid).strip()
        bm_sum = _lookup_cached_bundle_map_summary(
            "" if bid.startswith("standalone_") else bid,
            bname,
            "",
        )
        bm_audit = bm_sum.get("audit") if isinstance(bm_sum.get("audit"), dict) else {}
        eff_bid = str(bm_sum.get("bundle_id") or ("" if bid.startswith("standalone_") else bid) or bid)
        map_fn = str(bm_sum.get("map_file_name") or (f"{bname}_map.md" if bname else ""))
        map_frames_cnt = int(bm_sum.get("map_frames_captured") or 0)
        map_eof_lines = int(bm_sum.get("stitched_lines_count") or 0)
        audit_passed = bool(bm_audit.get("passed")) if bm_audit else None
        audit_pct = int(
            round(float(bm_audit.get("integrity_pct") or bm_audit.get("score_pct") or bm_audit.get("pass_pct") or 0))
        ) if bm_audit else 0

        is_bundle_active = bool(
            (active_bid and eff_bid == active_bid)
            or any(str(p.get("id") or "") == active_pid for p in parts_dedup)
        )

        parts_out: List[Dict[str, Any]] = []
        total_part_frames = 0
        total_files = 0
        total_lines = 0
        total_verified_lines = 0
        total_bytes = 0
        total_chars = 0
        total_matched_files = 0
        total_mismatch_files = 0
        total_skipped_files = 0
        file_types_counter: Dict[str, int] = {}
        latest_updated = ""

        for p in parts_dedup:
            p_id = str(p.get("id") or "")
            p_no = int(p.get("part_number") or 1)
            p_tot = max(int(p.get("total_parts") or 1), len(parts_dedup))
            p_fn = str(p.get("part_file_name") or p.get("name") or f"Part {p_no}").strip()
            p_is_active = bool(active_pid and p_id == active_pid)
            upd = str(p.get("updated_at") or p.get("created_at") or "")
            if upd > latest_updated:
                latest_updated = upd

            part_prog = _compute_part_progress(
                p,
                sql_metrics=sql_map.get(p_id, {}),
                session_id=req_sid,
                include_files=True,
            )
            prog_files_by_num: Dict[int, Dict[str, Any]] = {}
            prog_files_by_path: Dict[str, Dict[str, Any]] = {}
            for pf in part_prog.get("files") or []:
                fnum_k = int(pf.get("file_number") or 0)
                if fnum_k > 0:
                    prog_files_by_num[fnum_k] = pf
                np_k = str(pf.get("normalized_path") or pf.get("path") or "").strip().lower()
                if np_k:
                    prog_files_by_path[np_k] = pf

            raw_cs = p.get("codescan_index") if isinstance(p.get("codescan_index"), list) else []
            # If codescan_index is empty, synthesize from part_prog["files"] (loaded from session DB `map_files`)
            source_entries = raw_cs if raw_cs else list(part_prog.get("files") or [])

            files_out: List[Dict[str, Any]] = []
            seen_file_keys: set[str] = set()
            p_skipped_count = 0
            p_matched_count = 0
            p_mismatch_count = 0
            p_dirs: set[str] = set()

            for f_idx, entry in enumerate(source_entries[:250], start=1):
                if not isinstance(entry, dict):
                    continue
                fp = str(entry.get("path") or entry.get("file_path") or entry.get("normalized_path") or entry.get("name") or "").strip()
                fn = str(entry.get("short_name") or entry.get("name") or "").strip() or _shorten_file_name(fp)
                if not fn:
                    continue
                f_num = int(entry.get("file_number") or entry.get("index") or entry.get("#") or f_idx)
                dedup_k = f"{f_num}|{(fp or fn).lower()}"
                if dedup_k in seen_file_keys:
                    continue
                seen_file_keys.add(dedup_k)

                tinfo = infer_file_type_info(fp or fn)
                ext_k = tinfo["extension"] or tinfo["file_type"] or "other"
                file_types_counter[ext_k] = file_types_counter.get(ext_k, 0) + 1

                pf_match = prog_files_by_num.get(f_num) or prog_files_by_path.get(fp.lstrip("/").lower()) or {}
                pf_phases = pf_match.get("phases") if isinstance(pf_match.get("phases"), dict) else {}

                s_ln = int(entry.get("start_line") or entry.get("expected_start_line") or entry.get("startLine") or pf_match.get("start_line") or 0)
                e_ln = int(entry.get("end_line") or entry.get("expected_end_line") or entry.get("endLine") or pf_match.get("end_line") or 0)
                dec_l = int(entry.get("lines") or entry.get("expected_lines") or pf_match.get("expected_lines") or (e_ln - s_ln + 1 if (s_ln > 0 and e_ln >= s_ln) else 0))
                dec_b = int(entry.get("bytes") or entry.get("size_bytes") or entry.get("size") or entry.get("expected_bytes") or pf_match.get("expected_bytes") or 0)
                dec_c = int(entry.get("chars") or entry.get("expected_chars") or pf_match.get("expected_chars") or dec_b)
                dir_p = str(entry.get("dir_path") or pf_match.get("dir_path") or ("/".join(fp.split("/")[:-1]) if "/" in fp else "")).strip()
                p_dirs.add(dir_p)

                f_skipped = bool(entry.get("skipped") or pf_match.get("skipped")) or str(entry.get("verification_status") or pf_match.get("swarm_status") or "").lower() == "skipped"
                f_skip_reason = str(entry.get("skip_reason") or pf_match.get("skip_reason") or "").strip()
                f_ver_status = "skipped" if f_skipped else str(
                    pf_match.get("swarm_status") or entry.get("verification_status") or "pending"
                ).strip().lower()
                if f_skipped:
                    p_skipped_count += 1
                elif f_ver_status in ("matched", "verified") or bool((pf_phases.get("sandbox_ide") or {}).get("matched")):
                    p_matched_count += 1
                    f_ver_status = "matched"
                elif f_ver_status == "mismatch" or bool(pf_match.get("mismatch_reasons")):
                    p_mismatch_count += 1
                    f_ver_status = "mismatch"

                eff_lo = max(1, s_ln - 2) if s_ln > 0 else 0
                is_f_act = bool(
                    p_is_active
                    and active_line > 0
                    and s_ln > 0
                    and (e_ln <= 0 or e_ln >= s_ln)
                    and eff_lo <= active_line <= (e_ln or s_ln + 100000)
                )

                files_out.append({
                    "index": int(entry.get("index") or entry.get("#") or f_idx),
                    "file_number": f_num,
                    "file_name": fn,
                    "file_path": fp or fn,
                    "dir_path": dir_p,
                    "extension": tinfo["extension"],
                    "file_type": tinfo["file_type"],
                    "type_label": tinfo["type_label"],
                    "category": tinfo["category"],
                    "tuning_profile": str(pf_match.get("tuning_profile") or ""),
                    "start_line": s_ln,
                    "end_line": e_ln,
                    "declared_lines": dec_l,
                    "declared_bytes": dec_b,
                    "declared_chars": dec_c,
                    "ocr_lines": int(pf_match.get("ocr_lines") or 0),
                    "ocr_bytes": int(pf_match.get("ocr_bytes") or 0),
                    "ocr_chars": int(pf_match.get("ocr_chars") or 0),
                    "sandbox_lines": int(pf_match.get("sandbox_lines") or 0),
                    "sandbox_bytes": int(pf_match.get("sandbox_bytes") or 0),
                    "markers_paired": bool(pf_match.get("markers_paired", False)),
                    "syntax_valid": pf_match.get("syntax_valid"),
                    "accuracy_pct": float(pf_match.get("accuracy_pct") or (100.0 if f_ver_status == "matched" else 0.0)),
                    "skipped": f_skipped,
                    "auto_skipped_master": bool(
                        entry.get("auto_skipped_master")
                        or str(entry.get("change_status") or "").lower() in ("unchanged_master_match", "unchanged_skip")
                    ),
                    "skip_reason": f_skip_reason,
                    "verification_status": f_ver_status,
                    "swarm_status": f_ver_status,
                    "mismatch_reasons": list(pf_match.get("mismatch_reasons") or []),
                    "is_active": is_f_act,
                    "overall_pct": float(pf_match.get("overall_pct") or 0.0),
                    "phases": pf_phases or {
                        "image_capture": {"pct": 0.0, "completed": 0, "total": max(1, dec_l), "status": "pending"},
                        "ocr_inspect": {"pct": 0.0, "completed": 0, "total": max(1, dec_l), "status": "pending"},
                        "sandbox_ide": {"pct": 0.0, "completed": 0, "total": 1, "status": "pending"},
                    },
                })

            p_frames = int(part_prog.get("frame_count") or p.get("frame_count") or 0)
            p_lines = int(part_prog.get("target_total_lines") or p.get("target_total_lines") or p.get("declared_part_lines") or 0)
            p_verified = int(part_prog.get("verified_lines_count") or p.get("verified_line_count") or p.get("line_count") or 0)
            p_bytes = int(part_prog.get("declared_bytes") or sum(f["declared_bytes"] for f in files_out))
            p_chars = int(part_prog.get("declared_chars") or sum(f["declared_chars"] for f in files_out))
            p_files_cnt = max(len(files_out), int(p.get("declared_file_count") or 0))

            total_part_frames += p_frames
            total_files += p_files_cnt
            total_lines += p_lines
            total_verified_lines += p_verified
            total_bytes += p_bytes
            total_chars += p_chars
            total_matched_files += p_matched_count
            total_mismatch_files += p_mismatch_count
            total_skipped_files += p_skipped_count

            parts_out.append({
                "project_id": p_id,
                "bundle_id": eff_bid,
                "part_number": p_no,
                "total_parts": p_tot,
                "part_file_name": p_fn,
                "status": str(p.get("status") or "idle"),
                "is_active_in_session": p_is_active,
                "frame_count": p_frames,
                "target_total_lines": p_lines,
                "verified_lines_count": p_verified,
                "declared_bytes": p_bytes,
                "declared_chars": p_chars,
                "files_count": p_files_cnt,
                "matched_files_count": p_matched_count,
                "mismatch_files_count": p_mismatch_count,
                "skipped_files_count": p_skipped_count,
                "directories_count": len(p_dirs),
                "overall_pct": float(part_prog.get("overall_pct") or 0.0),
                "phases": part_prog.get("phases") or {},
                "files": files_out,
            })

        # Merge any queued `_map.md` predetermined parts (deduplicated by part_number)
        known_part_nums = {int(pt["part_number"]) for pt in parts_out}
        queued_sources: List[Dict[str, Any]] = []
        if str(session_mp.get("bundle_id") or "").strip().lower() == eff_bid.lower():
            queued_sources = list(session_mp.get("predetermined_parts") or [])
        if not queued_sources and isinstance(bm_sum.get("parts"), list):
            queued_sources = list(bm_sum.get("parts") or [])
        for qp in queued_sources:
            if not isinstance(qp, dict):
                continue
            q_no = int(qp.get("part_number") or 0)
            if q_no <= 0 or q_no in known_part_nums:
                continue
            q_cs = qp.get("codescan_index") if isinstance(qp.get("codescan_index"), list) else []
            q_files_out: List[Dict[str, Any]] = []
            q_skipped_cnt = 0
            q_dirs: set[str] = set()
            for f_idx, entry in enumerate(q_cs[:250], start=1):
                if not isinstance(entry, dict):
                    continue
                fp = str(entry.get("path") or entry.get("file_path") or entry.get("normalized_path") or entry.get("name") or "").strip()
                fn = str(entry.get("short_name") or entry.get("name") or "").strip() or _shorten_file_name(fp)
                if not fn:
                    continue
                tinfo = infer_file_type_info(fp or fn)
                ext_k = tinfo["extension"] or tinfo["file_type"] or "other"
                file_types_counter[ext_k] = file_types_counter.get(ext_k, 0) + 1
                s_ln = int(entry.get("start_line") or entry.get("expected_start_line") or entry.get("startLine") or 0)
                e_ln = int(entry.get("end_line") or entry.get("expected_end_line") or entry.get("endLine") or 0)
                dec_l = int(entry.get("lines") or (e_ln - s_ln + 1 if (s_ln > 0 and e_ln >= s_ln) else 0))
                dec_b = int(entry.get("bytes") or entry.get("size_bytes") or entry.get("size") or 0)
                dec_c = int(entry.get("chars") or dec_b)
                dir_p = "/".join(fp.split("/")[:-1]) if "/" in fp else ""
                q_dirs.add(dir_p)
                f_num = int(entry.get("file_number") or entry.get("index") or entry.get("#") or f_idx)
                f_skipped = bool(entry.get("skipped")) or str(entry.get("verification_status") or "").lower() == "skipped"
                if f_skipped:
                    q_skipped_cnt += 1
                q_files_out.append({
                    "index": int(entry.get("index") or entry.get("#") or f_idx),
                    "file_number": f_num,
                    "file_name": fn,
                    "file_path": fp or fn,
                    "dir_path": dir_p,
                    "extension": tinfo["extension"],
                    "file_type": tinfo["file_type"],
                    "type_label": tinfo["type_label"],
                    "category": tinfo["category"],
                    "tuning_profile": "",
                    "start_line": s_ln,
                    "end_line": e_ln,
                    "declared_lines": dec_l,
                    "declared_bytes": dec_b,
                    "declared_chars": dec_c,
                    "ocr_lines": 0,
                    "ocr_bytes": 0,
                    "ocr_chars": 0,
                    "sandbox_lines": 0,
                    "sandbox_bytes": 0,
                    "markers_paired": False,
                    "syntax_valid": None,
                    "accuracy_pct": 0.0,
                    "skipped": f_skipped,
                    "auto_skipped_master": bool(
                        entry.get("auto_skipped_master")
                        or str(entry.get("change_status") or "").lower() in ("unchanged_master_match", "unchanged_skip")
                    ),
                    "skip_reason": str(entry.get("skip_reason") or "").strip(),
                    "verification_status": "skipped" if f_skipped else "pending",
                    "swarm_status": "skipped" if f_skipped else "pending",
                    "mismatch_reasons": [],
                    "is_active": False,
                    "overall_pct": 0.0,
                    "phases": {
                        "image_capture": {"pct": 0.0, "completed": 0, "total": max(1, dec_l), "status": "pending"},
                        "ocr_inspect": {"pct": 0.0, "completed": 0, "total": max(1, dec_l), "status": "pending"},
                        "sandbox_ide": {"pct": 0.0, "completed": 0, "total": 1, "status": "pending"},
                    },
                })
            q_lines = int(qp.get("declared_part_lines") or qp.get("target_total_lines") or 0)
            q_bytes = sum(f["declared_bytes"] for f in q_files_out)
            q_chars = sum(f["declared_chars"] for f in q_files_out)
            q_fn = str(qp.get("file_name") or qp.get("part_file_name") or f"Part {q_no}").strip()
            total_files += max(len(q_cs), int(qp.get("declared_file_count") or 0))
            total_lines += q_lines
            total_bytes += q_bytes
            total_chars += q_chars
            total_skipped_files += q_skipped_cnt
            parts_out.append({
                "project_id": "",
                "bundle_id": eff_bid,
                "part_number": q_no,
                "total_parts": max(len(parts_out) + 1, int(bm_sum.get("total_parts") or len(queued_sources) or 1)),
                "part_file_name": q_fn,
                "status": "queued",
                "is_active_in_session": False,
                "frame_count": 0,
                "target_total_lines": q_lines,
                "verified_lines_count": 0,
                "declared_bytes": q_bytes,
                "declared_chars": q_chars,
                "files_count": max(len(q_cs), int(qp.get("declared_file_count") or 0)),
                "matched_files_count": 0,
                "mismatch_files_count": 0,
                "skipped_files_count": q_skipped_cnt,
                "directories_count": len(q_dirs),
                "overall_pct": 0.0,
                "phases": {
                    "image_capture": {"pct": 0.0, "completed": 0, "total": q_lines, "frames_count": 0, "status": "pending"},
                    "ocr_inspect": {"pct": 0.0, "completed": 0, "total": q_lines, "status": "pending"},
                    "sandbox_ide": {"pct": 0.0, "completed": 0, "recreated": 0, "total": len(q_files_out), "status": "pending"},
                },
                "files": q_files_out,
            })
            known_part_nums.add(q_no)

        parts_out.sort(key=lambda r: int(r.get("part_number") or 0))
        expected_parts_cnt = max(len(parts_out), int(bm_sum.get("total_parts") or 0), 1)
        b_cap_pct = _clamp_pct(sum(float((pt.get("phases") or {}).get("image_capture", {}).get("pct") or 0.0) for pt in parts_out) / expected_parts_cnt)
        b_ocr_pct = _clamp_pct(sum(float((pt.get("phases") or {}).get("ocr_inspect", {}).get("pct") or 0.0) for pt in parts_out) / expected_parts_cnt)
        b_sbx_pct = _clamp_pct(sum(float((pt.get("phases") or {}).get("sandbox_ide", {}).get("pct") or 0.0) for pt in parts_out) / expected_parts_cnt)
        b_overall_pct = _clamp_pct((b_cap_pct + b_ocr_pct + b_sbx_pct) / 3.0)
        b_completed_parts = sum(1 for pt in parts_out if float(pt.get("overall_pct") or 0.0) >= 99.5)
        b_created_parts = sum(1 for pt in parts_out if str(pt.get("project_id") or "").strip())

        bundles_out.append({
            "bundle_id": eff_bid,
            "bundle_name": bname,
            "is_active_in_session": is_bundle_active,
            "overall_pct": b_overall_pct,
            "phases": {
                "image_capture": {
                    "pct": b_cap_pct,
                    "completed": sum(int((pt.get("phases") or {}).get("image_capture", {}).get("completed") or 0) for pt in parts_out),
                    "total": sum(int((pt.get("phases") or {}).get("image_capture", {}).get("total") or 0) for pt in parts_out),
                    "frames_count": total_part_frames,
                    "status": _phase_status(b_cap_pct, expected_parts_cnt),
                },
                "ocr_inspect": {
                    "pct": b_ocr_pct,
                    "completed": sum(int((pt.get("phases") or {}).get("ocr_inspect", {}).get("completed") or 0) for pt in parts_out),
                    "total": sum(int((pt.get("phases") or {}).get("ocr_inspect", {}).get("total") or 0) for pt in parts_out),
                    "status": _phase_status(b_ocr_pct, expected_parts_cnt),
                },
                "sandbox_ide": {
                    "pct": b_sbx_pct,
                    "completed": sum(int((pt.get("phases") or {}).get("sandbox_ide", {}).get("completed") or 0) for pt in parts_out),
                    "recreated": sum(int((pt.get("phases") or {}).get("sandbox_ide", {}).get("recreated") or 0) for pt in parts_out),
                    "total": max(total_files, int(bm_sum.get("total_project_files") or 0)),
                    "status": _phase_status(b_sbx_pct, expected_parts_cnt),
                },
            },
            "total_parts": expected_parts_cnt,
            "created_parts": b_created_parts,
            "completed_parts": b_completed_parts,
            "total_files": max(total_files, int(bm_sum.get("total_project_files") or 0)),
            "matched_files_count": total_matched_files,
            "mismatch_files_count": total_mismatch_files,
            "skipped_files_count": total_skipped_files,
            "total_lines": max(total_lines, int(bm_sum.get("total_lines") or 0)),
            "verified_lines_count": total_verified_lines,
            "total_bytes": max(total_bytes, int(bm_sum.get("total_size_bytes") or 0)),
            "total_chars": max(total_chars, int(bm_sum.get("total_chars") or 0)),
            "total_part_frames": total_part_frames,
            "map_frames_count": map_frames_cnt,
            "total_captures": total_part_frames + map_frames_cnt,
            "file_types_summary": dict(sorted(file_types_counter.items(), key=lambda kv: (-kv[1], kv[0]))[:10]),
            "updated_at": latest_updated,
            "map_file": {
                "bundle_id": eff_bid,
                "bundle_name": bname,
                "map_file_name": map_fn,
                "map_frames_count": map_frames_cnt,
                "map_eof_total_lines": map_eof_lines,
                "audit_passed": audit_passed,
                "audit_pct": audit_pct,
            },
            "parts": parts_out,
        })

    # Include standalone `_map.md` snapshot ONLY if it actively belongs to THIS session
    # (never leak unowned maps from other sessions when switching sessions!)
    known_bids_low = {b["bundle_id"].lower() for b in bundles_out}
    sess_mp_bid = str(session_mp.get("bundle_id") or "").strip().lower()
    for sbid, sv in bm_summaries.items():
        if not isinstance(sv, dict) or sbid.lower() in known_bids_low:
            continue
        if sbid.lower() in other_session_bids:
            continue
        is_this_sess_map = bool(
            (active_bid and sbid.lower() == active_bid.lower())
            or (sess_mp_bid and sbid.lower() == sess_mp_bid)
        )
        if not is_this_sess_map:
            continue
        mf_cnt = int(sv.get("map_frames_captured") or 0)
        if mf_cnt <= 0:
            continue
        sb_aud = sv.get("audit") if isinstance(sv.get("audit"), dict) else {}
        bundles_out.append({
            "bundle_id": sbid,
            "bundle_name": str(sv.get("bundle_name") or sbid),
            "is_active_in_session": True,
            "overall_pct": 0.0,
            "phases": {
                "image_capture": {"pct": 0.0, "completed": 0, "total": int(sv.get("total_lines") or 0), "frames_count": 0, "status": "pending"},
                "ocr_inspect": {"pct": 0.0, "completed": 0, "total": int(sv.get("total_lines") or 0), "status": "pending"},
                "sandbox_ide": {"pct": 0.0, "completed": 0, "recreated": 0, "total": int(sv.get("total_project_files") or 0), "status": "pending"},
            },
            "total_parts": int(sv.get("total_parts") or 0),
            "created_parts": 0,
            "completed_parts": 0,
            "total_files": int(sv.get("total_project_files") or 0),
            "matched_files_count": 0,
            "mismatch_files_count": 0,
            "skipped_files_count": 0,
            "total_lines": int(sv.get("total_lines") or 0),
            "verified_lines_count": 0,
            "total_bytes": int(sv.get("total_size_bytes") or 0),
            "total_chars": int(sv.get("total_chars") or 0),
            "total_part_frames": 0,
            "map_frames_count": mf_cnt,
            "total_captures": mf_cnt,
            "file_types_summary": {},
            "updated_at": str(sv.get("captured_at") or ""),
            "map_file": {
                "bundle_id": sbid,
                "bundle_name": str(sv.get("bundle_name") or sbid),
                "map_file_name": str(sv.get("map_file_name") or f"{sbid}_map.md"),
                "map_frames_count": mf_cnt,
                "map_eof_total_lines": int(sv.get("stitched_lines_count") or 0),
                "audit_passed": bool(sb_aud.get("passed")) if sb_aud else None,
                "audit_pct": int(round(float(sb_aud.get("integrity_pct") or 0))) if sb_aud else 0,
            },
            "parts": [],
        })

    bundles_out.sort(key=lambda b: (0 if b["is_active_in_session"] else 1, -(b["total_captures"]), b["bundle_name"].lower()))

    # Session-level fine-grained summary & dynamic description
    n_b = len(bundles_out)
    s_cap_pct = _clamp_pct(sum(float(b["phases"]["image_capture"]["pct"]) for b in bundles_out) / n_b) if n_b else 0.0
    s_ocr_pct = _clamp_pct(sum(float(b["phases"]["ocr_inspect"]["pct"]) for b in bundles_out) / n_b) if n_b else 0.0
    s_sbx_pct = _clamp_pct(sum(float(b["phases"]["sandbox_ide"]["pct"]) for b in bundles_out) / n_b) if n_b else 0.0
    s_overall_pct = _clamp_pct((s_cap_pct + s_ocr_pct + s_sbx_pct) / 3.0) if n_b else 0.0

    s_total_parts = sum(int(b.get("total_parts") or 0) for b in bundles_out)
    s_completed_parts = sum(int(b.get("completed_parts") or 0) for b in bundles_out)
    s_total_files = sum(int(b.get("total_files") or 0) for b in bundles_out)
    s_matched_files = sum(int(b.get("matched_files_count") or 0) for b in bundles_out)
    s_mismatch_files = sum(int(b.get("mismatch_files_count") or 0) for b in bundles_out)
    s_skipped_files = sum(int(b.get("skipped_files_count") or 0) for b in bundles_out)
    s_total_lines = sum(int(b.get("total_lines") or 0) for b in bundles_out)
    s_verified_lines = sum(int(b.get("verified_lines_count") or 0) for b in bundles_out)
    s_total_bytes = sum(int(b.get("total_bytes") or 0) for b in bundles_out)
    s_total_frames = sum(int(b.get("total_captures") or 0) for b in bundles_out)

    running_codes = []
    if sess_ctx is not None:
        from services.session_manager import GROUP_ID_TO_CODE
        running_codes = [GROUP_ID_TO_CODE[g] for g in sess_ctx.get_running_groups() if g in GROUP_ID_TO_CODE]
    is_run = bool(ev.get("is_running") or running_codes)
    is_hlt = bool(ev.get("pipeline_halted") or ev.get("status") == "HALTED")
    is_stl = bool(ev.get("stall_detected") and not is_hlt)
    desc_pair = build_dynamic_session_description(
        unique_bundles=[
            {
                "bundle_id": b["bundle_id"],
                "name": b["bundle_name"],
                "parts_count": b["created_parts"],
                "total_parts": b["total_parts"],
                "completed_parts": b["completed_parts"],
                "files_count": b["total_files"],
                "overall_pct": b["overall_pct"],
            }
            for b in bundles_out
        ],
        overall_pct=s_overall_pct,
        capture_pct=s_cap_pct,
        ocr_pct=s_ocr_pct,
        sandbox_pct=s_sbx_pct,
        total_parts=s_total_parts,
        total_files=s_total_files,
        running_group_codes=running_codes,
        is_running=is_run,
        is_halted=is_hlt,
        is_stalled=is_stl,
        halted_node_label=str(ev.get("halted_node_label") or ""),
        active_project_name=str(ev.get("project_name") or ""),
    )

    try:
        db_backend = session_db_manager.resolve_backend()
        db_name = make_session_db_name(req_sid)
    except Exception:
        db_backend = "sqlite"
        db_name = ""

    session_summary = {
        "session_id": req_sid,
        "session_name": str(sess_ctx.name if sess_ctx else ("Capture" if req_sid == DEFAULT_SESSION_ID else req_sid)),
        "description": desc_pair["description"],
        "short_description": desc_pair["short_description"],
        "status": str(ev.get("status") or "IDLE"),
        "is_running": is_run,
        "is_halted": is_hlt,
        "is_stalled": is_stl,
        "running_group_codes": running_codes,
        "db_backend": db_backend,
        "db_name": db_name,
        "device_model": str(sess_ctx.device_model if sess_ctx else "pixel_8"),
        "overall_pct": s_overall_pct,
        "unique_projects_count": n_b,
        "total_parts": s_total_parts,
        "completed_parts": s_completed_parts,
        "total_files": s_total_files,
        "matched_files_count": s_matched_files,
        "mismatch_files_count": s_mismatch_files,
        "skipped_files_count": s_skipped_files,
        "total_lines": s_total_lines,
        "verified_lines_count": s_verified_lines,
        "total_bytes": s_total_bytes,
        "total_frames": s_total_frames,
        "phases": {
            "image_capture": {
                "pct": s_cap_pct,
                "completed": sum(int(b["phases"]["image_capture"]["completed"]) for b in bundles_out),
                "total": sum(int(b["phases"]["image_capture"]["total"]) for b in bundles_out),
                "frames_count": s_total_frames,
                "status": _phase_status(s_cap_pct, n_b),
            },
            "ocr_inspect": {
                "pct": s_ocr_pct,
                "completed": sum(int(b["phases"]["ocr_inspect"]["completed"]) for b in bundles_out),
                "total": sum(int(b["phases"]["ocr_inspect"]["total"]) for b in bundles_out),
                "status": _phase_status(s_ocr_pct, n_b),
            },
            "sandbox_ide": {
                "pct": s_sbx_pct,
                "completed": sum(int(b["phases"]["sandbox_ide"]["completed"]) for b in bundles_out),
                "recreated": sum(int(b["phases"]["sandbox_ide"]["recreated"]) for b in bundles_out),
                "total": s_total_files,
                "status": _phase_status(s_sbx_pct, n_b),
            },
        },
    }

    return {
        "status": "success",
        "session_id": req_sid,
        "active_project_id": active_pid,
        "active_bundle_id": active_bid,
        "bundle_count": n_b,
        "session_summary": session_summary,
        "bundles": bundles_out,
    }


def _build_captures_minimap(ordered_chronological: List[Dict[str, Any]], is_map: bool) -> List[Dict[str, Any]]:
    """
    Produces a compact, high-performance Mini-Map array ordered **newest-first**
    (`i = 0` is the most recent capture, `i = N-1` is the oldest capture) covering ALL frames
    so the Pixel 10 app can render an instant interactive capture selector strip without
    fetching full metadata or bitmaps for hundreds of frames.
    """
    n = len(ordered_chronological)
    if n == 0:
        return []

    statuses: List[str] = ["ok"] * n
    is_wraps: List[bool] = [False] * n
    for idx, f in enumerate(ordered_chronological):
        is_w = (not is_map) and _is_wrap_frame(f)
        is_wraps[idx] = is_w
        top_l = int(f.get("top_line") or 0)
        bot_l = int(f.get("bottom_line") or 0)
        if not is_w and top_l <= 0 and bot_l <= 0 and not is_map:
            statuses[idx] = "err"
        elif idx > 0:
            prev = ordered_chronological[idx - 1]
            p_bot = int(prev.get("bottom_line") or 0)
            p_top = int(prev.get("top_line") or 0)
            if not is_w and top_l > 0 and p_bot > 0 and top_l > p_bot + 1:
                statuses[idx] = "warn"
            elif not is_w and top_l > 0 and p_top == top_l and p_bot == bot_l and str(f.get("viewport_hash") or "") and f.get("viewport_hash") == prev.get("viewport_hash"):
                statuses[idx] = "err"

    # Reverse into newest-first index order (i=0 -> newest)
    out: List[Dict[str, Any]] = []
    for rev_i in range(n):
        orig_idx = n - 1 - rev_i
        f = ordered_chronological[orig_idx]
        out.append({
            "i": rev_i,
            "pg": int(f.get("page_index") or (orig_idx + 1)),
            "top": int(f.get("top_line") or 0),
            "bot": int(f.get("bottom_line") or 0),
            "st": statuses[orig_idx],
            "w": is_wraps[orig_idx],
        })
    return out


def get_recent_captures_snapshot(
    selected_session_id: Optional[str] = None,
    limit: int = 36,
    offset: int = 0,
    source: str = "auto",
    project_id: Optional[str] = None,
    bundle_id: Optional[str] = None,
    map_file_name: Optional[str] = None,
    anchor_line: Optional[int] = None,
    anchor_page: Optional[int] = None,
) -> Dict[str, Any]:
    """
    On-demand, strictly READ-ONLY endpoint payload for the Pixel 10 Rehydrate
    CoverFlow viewer & Mini-Map selector.

    Supports:
      - Live session auto-tracking (`source="auto"`): automatically displays `_map.md`
        captures during G1 OR when the active part has no frames yet, and displays markdown
        part captures during G3/G4.
      - Explicit read-only browsing (`source="map"` or `source="part"` with `project_id`,
        `bundle_id`, `map_file_name`, `anchor_line`, `offset`) across ANY project, `_map.md`,
        part, or file without EVER mutating the Web UI session's active project or capture/OCR loop.
      - Frames are ordered **newest-first** (`index 0 = most recent capture`), paired with
        a lightweight full-range `minimap` for instant CoverFlow jumping.
    """
    from dag_nodes.part_wrap_align_node import enrich_frames_with_wrap_telemetry

    eff_limit = max(1, min(80, int(limit or 36)))
    eff_source = str(source or "auto").strip().lower()
    if eff_source not in ("auto", "map", "part"):
        eff_source = "auto"
    req_sid = sanitize_session_id(selected_session_id) if selected_session_id else DEFAULT_SESSION_ID

    tok = set_current_session_id(req_sid)
    try:
        ev = evaluate_data_driven_progress(readonly=True)
        sess_pid = str(ev.get("project_id") or state.get_current_project_id() or "")
        sess_proj = (db.get_project(sess_pid) if sess_pid else None) or db.get_active_project() or {}
        sess_activity_kind = str((ev.get("activity") or {}).get("kind") or "IDLE")
        sess_map_info = ev.get("map_info") if isinstance(ev.get("map_info"), dict) else {}

        explicit_pid = str(project_id or "").strip()
        explicit_bid = str(bundle_id or "").strip()
        explicit_mfn = str(map_file_name or "").strip()
        read_only_browse = bool(
            explicit_pid
            or explicit_bid
            or explicit_mfn
            or eff_source in ("map", "part")
            or anchor_line is not None
            or anchor_page is not None
            or int(offset or 0) > 0
        )

        target_proj = (db.get_project(explicit_pid) if explicit_pid else None) or sess_proj
        eff_pid = str(target_proj.get("id") or explicit_pid or sess_pid)
        eff_bid = str(
            explicit_bid
            or target_proj.get("bundle_id")
            or sess_map_info.get("bundle_id")
            or ev.get("bundle_id")
            or ""
        ).strip()
        eff_bname = str(
            target_proj.get("bundle_name")
            or target_proj.get("name")
            or ev.get("project_name")
            or ""
        ).strip()
        eff_mfn = str(
            explicit_mfn
            or sess_map_info.get("map_file_name")
            or ""
        ).strip()
        tgt_lines = int(target_proj.get("target_total_lines") or ev.get("target_total_lines") or 0)
        decl_chars = int(target_proj.get("declared_part_chars") or 0)

        def _load_part_frames(pid_val: str) -> List[Dict[str, Any]]:
            p_frames: List[Dict[str, Any]] = []
            if pid_val:
                try:
                    p_frames = db.get_frames(pid_val, include_boxes=False) or []
                except Exception:
                    p_frames = []
            # Only merge session in-memory frames when inspecting that session's active project
            if pid_val and pid_val == sess_pid:
                known_ids = {str(f.get("frame_id") or "") for f in p_frames}
                for fid, f_obj in list(state.captured_frames.items()):
                    if not isinstance(f_obj, dict):
                        continue
                    f_pid = str(f_obj.get("project_id") or "")
                    if f_pid and f_pid != pid_val:
                        continue
                    if fid not in known_ids:
                        p_frames.append({
                            k: v for k, v in f_obj.items()
                            if k not in ("bounding_boxes", "bounding_boxes_json", "token_usage_json")
                        })
            return p_frames

        sess_mp = state.multipart_bundle_state or {}
        sess_bms = sess_mp.get("bundle_map_summary") if isinstance(sess_mp.get("bundle_map_summary"), dict) else {}
        bms_live_capturing = bool(sess_bms.get("live_capturing"))
        is_g1_live = bool(sess_activity_kind in ("MAP_CAPTURE", "MAP_OCR") or bms_live_capturing)
        live_bms_bid = str(sess_bms.get("bundle_id") or sess_mp.get("bundle_id") or "").strip()
        live_bms_mfn = str(sess_bms.get("map_file_name") or sess_mp.get("map_file_name") or "").strip()

        def _same_map_tok(a: str, b: str) -> bool:
            na = re.sub(r"[^a-z0-9]+", "", str(a or "").lower().replace("bundle_", "").replace("_map.md", ""))
            nb = re.sub(r"[^a-z0-9]+", "", str(b or "").lower().replace("bundle_", "").replace("_map.md", ""))
            return bool(na and nb and na == nb)

        viewing_active_live_map = bool(
            is_g1_live
            and eff_source in ("auto", "map")
            and int(offset or 0) == 0
            and anchor_line is None
            and anchor_page is None
            and (
                not explicit_bid
                or not live_bms_bid
                or _same_map_tok(explicit_bid, live_bms_bid)
                or (explicit_mfn and live_bms_mfn and _same_map_tok(explicit_mfn, live_bms_mfn))
            )
        )
        if viewing_active_live_map:
            read_only_browse = False
            if not eff_bid and live_bms_bid:
                eff_bid = live_bms_bid
            if not eff_mfn and live_bms_mfn:
                eff_mfn = live_bms_mfn

        map_frames_list: List[Dict[str, Any]] = []
        map_meta: Dict[str, Any] = {
            "bundle_id": eff_bid,
            "bundle_name": eff_bname,
            "map_file_name": eff_mfn,
            "map_eof_total_lines": int(sess_map_info.get("map_eof_total_lines") or sess_bms.get("map_eof_total_lines") or 0),
        }
        part_frames_list: List[Dict[str, Any]] = []
        is_map_view = False

        if eff_source == "map":
            map_frames_list, map_meta = _resolve_map_frames_for_monitor(eff_bid, eff_bname, eff_mfn)
            raw_frames = map_frames_list
            is_map_view = True
            part_frames_count = int(target_proj.get("frame_count") or 0)
            map_frames_count = len(map_frames_list)
        elif eff_source == "part" or (explicit_pid and eff_source == "auto"):
            part_frames_list = _load_part_frames(eff_pid)
            raw_frames = part_frames_list
            is_map_view = False
            part_frames_count = len(part_frames_list)
            cached_bm = _lookup_cached_bundle_map_summary(eff_bid, eff_bname, eff_mfn)
            map_frames_count = int(cached_bm.get("map_frames_captured") or sess_map_info.get("map_frames_captured") or 0)
            if not map_meta["map_file_name"] and cached_bm.get("map_file_name"):
                map_meta["map_file_name"] = str(cached_bm["map_file_name"])
        else:
            # Auto mode: follow live G1 map capture, else active part (falling back to `_map.md` captures if active part has 0 frames yet!)
            part_frames_list = _load_part_frames(eff_pid)
            part_frames_count = len(part_frames_list)
            cached_bm = _lookup_cached_bundle_map_summary(eff_bid, eff_bname, eff_mfn)
            map_frames_count = max(
                int(cached_bm.get("map_frames_captured") or 0),
                int(sess_map_info.get("map_frames_captured") or 0),
            )
            if not map_meta["map_file_name"] and cached_bm.get("map_file_name"):
                map_meta["map_file_name"] = str(cached_bm["map_file_name"])

            if is_g1_live or (part_frames_count == 0 and (map_frames_count > 0 or eff_bid or eff_bname)):
                map_frames_list, map_meta = _resolve_map_frames_for_monitor(eff_bid, eff_bname, eff_mfn, mp_state=sess_mp)
                map_frames_count = len(map_frames_list) if bms_live_capturing else max(map_frames_count, len(map_frames_list))
                if is_g1_live or map_frames_list:
                    raw_frames = map_frames_list
                    is_map_view = True
                else:
                    raw_frames = part_frames_list
                    is_map_view = False
            else:
                raw_frames = part_frames_list
                is_map_view = False

        if is_map_view and map_meta.get("map_eof_total_lines", 0) > 0:
            tgt_lines = int(map_meta["map_eof_total_lines"])

        ordered = _sort_frames_chronological(raw_frames)
        total_count = len(ordered)
        minimap = _build_captures_minimap(ordered, is_map=is_map_view)

        # Compute newest-first window slice (index 0 = MOST RECENT capture)
        newest_all = list(reversed(ordered))
        win_offset = 0
        focus_idx_in_window = 0

        if total_count > 0:
            has_line_bounds = any(int(f_item.get("top_line") or 0) > 0 for f_item in newest_all)
            if anchor_line is not None and int(anchor_line) > 0 and has_line_bounds:
                target_ln = int(anchor_line)
                best_rev_idx = -1
                best_dist = 10**9
                for r_i, f_item in enumerate(newest_all):
                    tl = int(f_item.get("top_line") or 0)
                    bl = int(f_item.get("bottom_line") or 0)
                    if tl > 0 and bl >= tl and tl <= target_ln <= bl:
                        best_rev_idx = r_i
                        break
                    anchor_ref = tl if tl > 0 else bl
                    if anchor_ref > 0:
                        d = abs(anchor_ref - target_ln)
                        if d < best_dist:
                            best_dist = d
                            best_rev_idx = r_i
                if best_rev_idx < 0:
                    best_rev_idx = 0
                win_offset = max(0, min(max(0, total_count - eff_limit), best_rev_idx - (eff_limit // 2)))
                focus_idx_in_window = max(0, min(eff_limit - 1, best_rev_idx - win_offset))
            elif anchor_page is not None and int(anchor_page) > 0:
                target_pg = int(anchor_page)
                best_rev_idx = -1
                best_dist = 10**9
                for r_i, f_item in enumerate(newest_all):
                    pg_v = int(f_item.get("page_index") or 0)
                    if pg_v == target_pg:
                        best_rev_idx = r_i
                        break
                    if pg_v > 0:
                        d = abs(pg_v - target_pg)
                        if d < best_dist:
                            best_dist = d
                            best_rev_idx = r_i
                if best_rev_idx < 0:
                    best_rev_idx = 0
                win_offset = max(0, min(max(0, total_count - eff_limit), best_rev_idx - (eff_limit // 2)))
                focus_idx_in_window = max(0, min(eff_limit - 1, best_rev_idx - win_offset))
            else:
                req_off = max(0, min(total_count - 1, int(offset or 0)))
                win_offset = max(0, min(max(0, total_count - eff_limit), req_off))
                focus_idx_in_window = max(0, min(eff_limit - 1, req_off - win_offset))

        selected_newest_slice = newest_all[win_offset : win_offset + eff_limit] if total_count > 0 else []
        # Include 1 chronological predecessor so gap/frozen-frame detection stays exact on the oldest card of the window
        orig_end_excl = total_count - win_offset
        orig_start_incl = max(0, orig_end_excl - len(selected_newest_slice))
        pred_start = max(0, orig_start_incl - 1)
        eval_chrono_window = [dict(f) for f in ordered[pred_start:orig_end_excl]] if selected_newest_slice else []

        if eval_chrono_window and not is_map_view:
            try:
                enrich_frames_with_wrap_telemetry(
                    eval_chrono_window,
                    target_total_lines=tgt_lines,
                    declared_part_chars=decl_chars,
                )
            except Exception:
                pass

        is_viewing_live_target = (not read_only_browse) and (eff_pid == sess_pid or is_g1_live)
        health, per_frame_diag = assess_text_capture_health(
            eval_chrono_window,
            is_running=bool(ev.get("is_running")) if is_viewing_live_target else False,
            capture_expected_now=bool(ev.get("capture_expected_now")) if is_viewing_live_target else False,
            orch_state=state.orchestration_state if is_viewing_live_target else {},
            sec_since_last_frame=(ev.get("capture_idle_seconds") if (is_viewing_live_target and ev.get("capture_expected_now")) else None),
            capture_threshold_s=float(ev.get("capture_threshold_seconds") or 60.0),
        )

        # Pre-load a single SQLite line window for non-active part previews when viewing part captures
        part_preview_lines_by_num: Dict[int, str] = {}
        if not is_map_view and eff_pid and eff_pid != sess_pid and selected_newest_slice:
            min_ln_win = min((int(rf.get("top_line") or 0) for rf in selected_newest_slice if int(rf.get("top_line") or 0) > 0), default=0)
            max_ln_win = max((int(rf.get("bottom_line") or 0) for rf in selected_newest_slice if int(rf.get("bottom_line") or 0) > 0), default=0)
            if min_ln_win > 0 and max_ln_win >= min_ln_win:
                try:
                    wres = db.get_document_lines_window(eff_pid, from_line=min_ln_win, to_line=max_ln_win, limit=min(1500, max_ln_win - min_ln_win + 10))
                    for lrow in wres.get("lines") or []:
                        ln_i = int(lrow.get("line_number") or 0)
                        if ln_i > 0:
                            part_preview_lines_by_num[ln_i] = str(lrow.get("text") or "").strip()[:120]
                except Exception:
                    pass
        map_ocr_lines_by_num: Dict[int, str] = map_meta.get("_ocr_lines_by_num") if isinstance(map_meta.get("_ocr_lines_by_num"), dict) else {}

        # Map enriched frames by frame_id and emit the requested newest-first slice
        enriched_by_id = {str(f.get("frame_id") or ""): f for f in eval_chrono_window}
        frames_out: List[Dict[str, Any]] = []
        for slice_i, raw_f in enumerate(selected_newest_slice):
            fid = str(raw_f.get("frame_id") or "")
            if not fid:
                continue
            f = enriched_by_id.get(fid, raw_f)
            fdiag = per_frame_diag.get(fid) or {}
            wt = f.get("wrap_telemetry") if isinstance(f.get("wrap_telemetry"), dict) else {}
            is_wrap = (not is_map_view) and bool(fdiag.get("is_wrap_frame") or _is_wrap_frame(f))
            top_l = int(f.get("top_line") or 0)
            bot_l = int(f.get("bottom_line") or 0)
            parent_ln = int(wt.get("parent_line") or top_l or 0)
            pd_val = int(wt.get("pd_from_parent") or 0)
            place_stamp = str(wt.get("place_stamp") or (f"L{parent_ln}+PD{pd_val}" if (is_wrap and parent_ln > 0) else ""))

            preview_top = str(wt.get("top_text_anchor") or "").strip()[:120]
            preview_bot = str(wt.get("bottom_text_anchor") or "").strip()[:120]
            if is_map_view and map_ocr_lines_by_num:
                if not preview_top and top_l > 0:
                    preview_top = str(map_ocr_lines_by_num.get(top_l) or "").strip()[:120]
                if not preview_bot and bot_l > 0:
                    preview_bot = str(map_ocr_lines_by_num.get(bot_l) or "").strip()[:120]
            elif not is_map_view and eff_pid == sess_pid:
                if not preview_top and top_l > 0:
                    dl_top = state.document_lines.get(top_l)
                    if dl_top is not None:
                        preview_top = str(getattr(dl_top, "text", "") or "").strip()[:120]
                if not preview_bot and bot_l > 0:
                    dl_bot = state.document_lines.get(bot_l)
                    if dl_bot is not None:
                        preview_bot = str(getattr(dl_bot, "text", "") or "").strip()[:120]
            elif not is_map_view and part_preview_lines_by_num:
                if not preview_top and top_l > 0:
                    preview_top = part_preview_lines_by_num.get(top_l, "")
                if not preview_bot and bot_l > 0:
                    preview_bot = part_preview_lines_by_num.get(bot_l, "")

            f_created_str = str(f.get("created_at") or "")
            f_pg_val = int(f.get("page_index") or 0)
            f_ver_tok = re.sub(r"[^a-zA-Z0-9]+", "", f_created_str)[-12:] or f"{f_pg_val}_{top_l}_{bot_l}"
            frames_out.append({
                "frame_id": fid,
                "newest_index": win_offset + slice_i,
                "page_index": f_pg_val,
                "top_line": top_l,
                "bottom_line": bot_l,
                "extracted_line_count": int(f.get("extracted_line_count") or 0),
                "created_at": f_created_str,
                "delta_seconds": fdiag.get("delta_seconds"),
                "status": str(f.get("status") or "captured"),
                "model_used": str(f.get("model_used") or ""),
                "is_map_frame": is_map_view,
                "is_wrap_frame": is_wrap,
                "wrap_place_stamp": place_stamp,
                "wrap_parent_line": parent_ln if is_wrap else 0,
                "wrap_pd_from_parent": pd_val if is_wrap else 0,
                "wrap_subpage": int(wt.get("wrap_subpage") or 0) if is_wrap else 0,
                "wrap_est_char_start": int(wt.get("est_char_start") or 0) if is_wrap else 0,
                "wrap_est_char_end": int(wt.get("est_char_end") or 0) if is_wrap else 0,
                "wrap_est_total_chars": int(wt.get("est_total_chars") or 0) if is_wrap else 0,
                "wrap_overlap_rows": wt.get("stitch_overlap_rows") if is_wrap else None,
                "text_preview_top": preview_top,
                "text_preview_bottom": preview_bot,
                "gap_before_lines": int(fdiag.get("gap_before_lines") or 0),
                "gap_from_line": int(fdiag.get("gap_from_line") or 0),
                "gap_to_line": int(fdiag.get("gap_to_line") or 0),
                "text_capture_status": str(fdiag.get("text_capture_status") or "ok"),
                "text_capture_issue_code": str(fdiag.get("text_capture_issue_code") or "none"),
                "text_capture_issue": str(fdiag.get("text_capture_issue") or ""),
                "thumbnail_url": f"/api/frames/{fid}/thumbnail?w=480&h=360&q=76&fmt=webp&v={f_ver_tok}",
                "image_url": f"/api/frames/{fid}/image?v={f_ver_tok}",
            })

        part_no_val = int(target_proj.get("part_number") or ev.get("part_number") or 1)
        tot_parts_val = int(target_proj.get("total_parts") or ev.get("total_parts") or 1)
        disp_part_label = "Bundle Map (_map.md)" if is_map_view else (
            f"Part {part_no_val}/{tot_parts_val}" if tot_parts_val > 1 else f"Part {part_no_val}"
        )
        disp_file_name = (
            str(map_meta.get("map_file_name") or eff_mfn or f"{eff_bname}_map.md")
            if is_map_view
            else str(target_proj.get("part_file_name") or target_proj.get("name") or ev.get("part_file_name") or "")
        )
        # Resolve exact active/capturing `_map.md` file for this captures view so CoverFlow can display
        # the file name being image-captured and allow one-tap Skip right from Captures!
        captures_active_file: Dict[str, Any] = {}
        if eff_pid and eff_pid == sess_pid and isinstance(ev.get("file_at_line"), dict) and ev["file_at_line"].get("file_name"):
            captures_active_file = dict(ev["file_at_line"])
        elif not is_map_view:
            focus_f = frames_out[focus_idx_in_window] if (frames_out and 0 <= focus_idx_in_window < len(frames_out)) else (frames_out[0] if frames_out else None)
            focus_ln = int((focus_f or {}).get("bottom_line") or (focus_f or {}).get("top_line") or anchor_line or 0)
            cap_fal, _ = resolve_mapped_file_details(target_proj, focus_ln, {}, {}, None)
            captures_active_file = cap_fal

        return {
            "status": "success",
            "fetched_at_iso": datetime.now().isoformat(),
            "session_id": req_sid,
            "session_name": str(ev.get("session_name") or req_sid),
            "project_id": eff_pid,
            "bundle_id": str(map_meta.get("bundle_id") or eff_bid),
            "project_name": str(map_meta.get("bundle_name") or eff_bname or ev.get("project_name") or ""),
            "part_number": part_no_val,
            "part_label": disp_part_label,
            "part_file_name": disp_file_name,
            "map_file_name": str(map_meta.get("map_file_name") or eff_mfn),
            "source": "map" if is_map_view else "part",
            "read_only_browse": read_only_browse,
            "target_total_lines": tgt_lines,
            "is_running": bool(ev.get("is_running") or viewing_active_live_map),
            "is_map_captures": is_map_view,
            "live_capturing": bool(is_map_view and viewing_active_live_map),
            "active_file": captures_active_file,
            "map_frames_count": map_frames_count,
            "part_frames_count": part_frames_count,
            "total_frames_count": total_count,
            "window_offset": win_offset,
            "focus_index_in_window": focus_idx_in_window if frames_out else 0,
            "returned_count": len(frames_out),
            "newest_frame_id": newest_all[0]["frame_id"] if newest_all else "",
            "text_capture_health": health,
            "minimap": minimap,
            "frames": frames_out,
        }
    finally:
        reset_current_session_id(tok)


def get_monitor_frame_ocr_lines(
    frame_id: str,
    *,
    is_map_frame: bool = False,
    bundle_id: str = "",
    bundle_name: str = "",
    map_file_name: str = "",
    project_id: str = "",
    top_line: int = 0,
    bottom_line: int = 0,
    page_index: int = 0,
    selected_session_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Strictly read-only OCR text loader for a single `_map.md` or part capture frame."""
    fid = str(frame_id or "").strip().replace(".png", "")
    req_sid = sanitize_session_id(selected_session_id) if selected_session_id else DEFAULT_SESSION_ID
    tok = set_current_session_id(req_sid)
    try:
        eff_is_map = bool(is_map_frame or fid.lower().startswith("p0_map_"))
        lines_out: List[Dict[str, Any]] = []
        tl = int(top_line or 0)
        bl = int(bottom_line or 0)
        pg = int(page_index or 0)
        eff_bid = str(bundle_id or "").strip()
        eff_mfn = str(map_file_name or "").strip()
        eff_pid = str(project_id or "").strip()

        if eff_is_map:
            from services.bundle_map_parser import get_map_frame_ocr_lines, load_map_frames_lightweight
            lw = load_map_frames_lightweight(eff_bid, bundle_name, eff_mfn)
            if not eff_bid and lw.get("bundle_id"):
                eff_bid = str(lw["bundle_id"])
            if not eff_mfn and lw.get("map_file_name"):
                eff_mfn = str(lw["map_file_name"])
            if (tl <= 0 or bl < tl or pg <= 0) and fid:
                for mf in lw.get("map_frames") or []:
                    if str(mf.get("frame_id") or "") == fid:
                        tl = tl or int(mf.get("top_line") or 0)
                        bl = bl or int(mf.get("bottom_line") or 0)
                        pg = pg or int(mf.get("page_index") or 0)
                        break
            lines_out = get_map_frame_ocr_lines(
                eff_bid,
                bundle_name,
                eff_mfn,
                frame_id=fid,
                top_line=tl,
                bottom_line=bl,
                page_index=pg,
            )
        else:
            if not eff_pid:
                eff_pid = str(state.get_current_project_id() or "")
            if (tl <= 0 or bl < tl or pg <= 0) and eff_pid and fid:
                try:
                    for fr in db.get_frames(eff_pid, include_boxes=False) or []:
                        if str(fr.get("frame_id") or "") == fid:
                            tl = tl or int(fr.get("top_line") or 0)
                            bl = bl or int(fr.get("bottom_line") or 0)
                            pg = pg or int(fr.get("page_index") or 0)
                            break
                except Exception:
                    pass
            if tl > 0 and bl >= tl:
                # Prefer live in-memory lines when querying active project
                if eff_pid and eff_pid == str(state.get_current_project_id() or "") and state.document_lines:
                    for ln in range(tl, bl + 1):
                        dl = state.document_lines.get(ln)
                        if dl is not None:
                            lines_out.append({
                                "line_number": ln,
                                "text": str(getattr(dl, "text", "") or ""),
                                "confidence": float(getattr(dl, "confidence", 0.0) or 0.0),
                                "frame_id": str(getattr(dl, "frame_id", "") or fid),
                                "page_index": pg,
                            })
                if not lines_out and eff_pid:
                    wres = db.get_document_lines_window(eff_pid, from_line=tl, to_line=bl, limit=max(50, bl - tl + 5))
                    for lrow in wres.get("lines") or []:
                        lines_out.append({
                            "line_number": int(lrow.get("line_number") or 0),
                            "text": str(lrow.get("text") or ""),
                            "confidence": float(lrow.get("confidence") or 0.0),
                            "frame_id": str(lrow.get("frame_id") or fid),
                            "page_index": pg,
                        })
            if not lines_out and fid and eff_pid:
                try:
                    fr_rows = db._execute(
                        "SELECT line_number, line_text, confidence, frame_id FROM document_lines WHERE project_id = ? AND frame_id = ? ORDER BY line_number ASC;",
                        (eff_pid, fid),
                        fetchall=True,
                    )
                    for r in fr_rows or []:
                        lines_out.append({
                            "line_number": int(r["line_number"] or 0),
                            "text": str(r["line_text"] or ""),
                            "confidence": float(r["confidence"] or 0.0),
                            "frame_id": str(r["frame_id"] or fid),
                            "page_index": pg,
                        })
                except Exception:
                    pass

        return {
            "status": "success",
            "frame_id": fid,
            "is_map_frame": eff_is_map,
            "bundle_id": eff_bid,
            "map_file_name": eff_mfn,
            "project_id": eff_pid,
            "page_index": pg,
            "top_line": tl,
            "bottom_line": bl,
            "line_count": len(lines_out),
            "lines": lines_out,
        }
    finally:
        reset_current_session_id(tok)


def update_monitor_config(patch: Dict[str, Any]) -> Dict[str, Any]:
    if not isinstance(patch, dict):
        return dict(monitor_config)
    for bool_key in (
        "enabled",
        "secondary_alerts_enabled",
        "secondary_status_updates_enabled",
        "primary_overlay_enabled",
        "auto_start_primary_overlay",
    ):
        if bool_key in patch and patch[bool_key] is not None:
            monitor_config[bool_key] = bool(patch[bool_key])
    for str_key in (
        "secondary_device_name",
        "secondary_device_model",
        "secondary_device_host",
        "secondary_device_port",
        "secondary_device_serial",
        "primary_device_name",
        "primary_device_model",
        "primary_device_host",
        "primary_device_port",
        "primary_device_serial",
    ):
        if str_key in patch and patch[str_key] is not None:
            monitor_config[str_key] = str(patch[str_key]).strip()

    persist_env = bool(patch.get("save_to_env", True))
    if any(k.startswith("secondary_device_") for k in patch):
        sec_res = config.update_device_env_config(
            "secondary",
            name=patch.get("secondary_device_name"),
            model=patch.get("secondary_device_model"),
            host=patch.get("secondary_device_host"),
            port=patch.get("secondary_device_port"),
            serial=patch.get("secondary_device_serial"),
            persist_env=persist_env,
        )
        monitor_config["secondary_device_name"] = sec_res["device"]["name"]
        monitor_config["secondary_device_model"] = sec_res["device"]["model"]
        monitor_config["secondary_device_host"] = sec_res["device"]["host"]
        monitor_config["secondary_device_port"] = sec_res["device"]["port"]
        monitor_config["secondary_device_serial"] = sec_res["device"]["serial"]

    if any(k.startswith("primary_device_") for k in patch):
        pri_res = config.update_device_env_config(
            "primary",
            name=patch.get("primary_device_name"),
            model=patch.get("primary_device_model"),
            host=patch.get("primary_device_host"),
            port=patch.get("primary_device_port"),
            serial=patch.get("primary_device_serial"),
            persist_env=persist_env,
        )
        monitor_config["primary_device_name"] = pri_res["device"]["name"]
        monitor_config["primary_device_model"] = pri_res["device"]["model"]
        monitor_config["primary_device_host"] = pri_res["device"]["host"]
        monitor_config["primary_device_port"] = pri_res["device"]["port"]
        monitor_config["primary_device_serial"] = pri_res["device"]["serial"]
    for float_key, lo, hi in (
        ("capture_delay_threshold_burst_s", 15.0, 900.0),
        ("capture_delay_threshold_coupled_s", 30.0, 1200.0),
        ("dag_step_delay_threshold_s", 30.0, 1800.0),
        ("alert_cooldown_s", 30.0, 3600.0),
        ("live_status_min_interval_s", 5.0, 300.0),
        ("poll_interval_s", 1.5, 30.0),
    ):
        if float_key in patch and patch[float_key] is not None:
            try:
                monitor_config[float_key] = max(lo, min(hi, float(patch[float_key])))
            except Exception:
                pass
    return dict(monitor_config)


async def pipeline_monitor_loop() -> None:
    """Background FastAPI lifespan task monitoring data-driven advancement & driving Pixel 8/10."""
    await asyncio.sleep(3.0)
    while True:
        is_active = False
        try:
            res = await run_monitor_tick()
            ev = (res or {}).get("evaluation") or {}
            is_active = bool(ev.get("is_running") or ev.get("pipeline_halted") or ev.get("stall_detected") or monitor_runtime.get("alert_active"))
        except asyncio.CancelledError:
            break
        except Exception as exc:
            print(f"[DeviceMonitor] tick note: {exc}")
        base_interval_s = float(monitor_config.get("poll_interval_s", 3.0) or 3.0)
        # Calm idle cadence (10s) when no pipeline/alert is active to prevent overnight DB/ADB churn
        eff_interval_s = max(1.5, base_interval_s) if is_active else max(10.0, base_interval_s)
        await asyncio.sleep(eff_interval_s)
