"""
Data-Driven Pipeline Advancement Monitor, Secondary Device (Pixel 10) Stall Alerting,
and Primary Device (Pixel 8) Phone Overlay Status Synchronization.

Evaluates live capture and DAG progression strictly against `_map.md` expectations:
1. Image capture advancement rate (frames & frontier line progression vs `_map.md` part lines).
2. Expected DAG node step advancement (G1..G5 node/stage transitions, batch OCR index,
   and stitching/reconciliation budgets scaled to `_map.md` data).

Dispatches Matrix Capture Android alerts to the secondary connected device (Pixel 10)
ONLY when an actual data-driven advancement delay/stall is detected while running,
and pushes live project/part/file/line/stall telemetry to the Matrix Capture overlay
on the primary capture phone (Pixel 8 Display #0).
"""

import asyncio
import math
import os
import shlex
import socket
import time
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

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

MATRIX_CAPTURE_RECEIVER = "com.matrixcapture.app/.kiosk.KioskCommandReceiver"
ACTION_UPDATE_OVERLAY_STATUS = "com.matrixcapture.app.action.UPDATE_OVERLAY_STATUS"
ACTION_PIPELINE_STALL_ALERT = "com.matrixcapture.app.action.PIPELINE_STALL_ALERT"
ACTION_PIPELINE_RECOVERED = "com.matrixcapture.app.action.PIPELINE_RECOVERED"
ACTION_PIPELINE_STATUS_UPDATE = "com.matrixcapture.app.action.PIPELINE_STATUS_UPDATE"

# FLAG_RECEIVER_INCLUDE_BACKGROUND (0x01000000) | FLAG_INCLUDE_STOPPED_PACKAGES (0x00000020)
BROADCAST_WAKE_FLAGS = "0x01000020"

PIXEL_10_KEYS = ("pixel_10", "mustang", "frankel", "63100", "192.168.86.81")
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
    "troubleshoot_recovery": "R Recovery Detour",
}


monitor_config: Dict[str, Any] = {
    "enabled": True,
    "secondary_alerts_enabled": True,
    "secondary_status_updates_enabled": True,
    "secondary_device_model": "pixel_10",
    "secondary_device_serial": "",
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
    "secondary_serial": None,
    "secondary_model": None,
    "secondary_connected": False,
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
    explicit = str(os.environ.get("SMALL_FLING_PUBLIC_URL") or "").strip().rstrip("/")
    if explicit:
        return explicit
    now_t = time.monotonic()
    if not force_refresh and _BACKEND_URL_CACHE["url"] and (now_t - float(_BACKEND_URL_CACHE["ts"])) < 60.0:
        return str(_BACKEND_URL_CACHE["url"])
    port = str(os.environ.get("SMALL_FLING_PORT") or os.environ.get("PORT") or "8000").strip()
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
    # project never overrides the active project's `_map.md` file list.
    for candidate in (
        proj.get("codescan_index"),
        tel.get("codescan_index"),
        state.orchestration_state.get("codescan_index"),
    ):
        if isinstance(candidate, list) and candidate:
            return candidate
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
      1. `file_at_line`: exact file name, path, file type/extension, line span, and relative
         in-file line offset for `active_line` according to `_map.md` (with live marker fallback).
      2. `mapped_files`: normalized ordered list of all files in the active part from `_map.md`.
    """
    mp_eff = mp if isinstance(mp, dict) else (state.multipart_bundle_state or {})
    cs_index = _collect_part_codescan_index(proj, tel, mp_eff)
    mapped_files: List[Dict[str, Any]] = []
    matched_idx = -1
    nearest_idx = -1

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
        dec_bytes = int(entry.get("bytes") or entry.get("declared_bytes") or entry.get("size_bytes") or 0)
        tinfo = infer_file_type_info(full_p or short_p)
        item_idx = len(mapped_files)
        mapped_files.append({
            "index": item_idx + 1,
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
            "is_active": False,
        })
        if active_line > 0 and s_ln > 0:
            if s_ln <= active_line <= (e_ln if e_ln >= s_ln else s_ln + max(dec_lines, 100000)):
                matched_idx = item_idx
            elif s_ln <= active_line:
                nearest_idx = item_idx

    total_files = len(mapped_files)
    pick_idx = matched_idx if matched_idx >= 0 else nearest_idx

    # If exact line-span match in `_map.md`, prioritize it (strictly data-driven from `_map.md`)
    if pick_idx >= 0 and pick_idx < total_files:
        chosen = mapped_files[pick_idx]
        chosen["is_active"] = True
        s_ln = int(chosen["start_line"] or 0)
        e_ln = int(chosen["end_line"] or 0)
        dec_lines = int(chosen["declared_lines"] or 0)
        file_line_off = max(1, active_line - s_ln + 1) if (active_line > 0 and s_ln > 0) else 0
        if dec_lines > 0 and file_line_off > dec_lines:
            file_line_off = dec_lines
        return {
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
            "file_index": chosen["index"],
            "total_files_in_part": total_files,
            "match_source": "map_index" if matched_idx >= 0 else "map_nearest",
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
                return {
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
                    "declared_bytes": int(candidate.get("bytes") or 0),
                    "file_index": 0,
                    "total_files_in_part": total_files,
                    "match_source": "live_marker",
                }, mapped_files

    # Final fallback: part markdown filename itself
    part_fn = str(proj.get("part_file_name") or proj.get("name") or "").strip()
    short_part = _shorten_file_name(part_fn)
    tinfo = infer_file_type_info(part_fn or "part.md")
    return {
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
        "file_index": 0,
        "total_files_in_part": total_files,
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
    """Extracts the most informative live root-cause description shown in the Small-Fling Web UI."""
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
        or (f"{project_name}_map.md" if project_name and project_name != "Small-Fling" else "_map.md")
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
    is_recovery = bool(active_node_id == "troubleshoot_recovery" or active_group_id == "troubleshooting")

    if is_recovery:
        stage_d = active_group_stage or str((dag_nodes.get("troubleshoot_recovery") or {}).get("reason") or "Running automated recovery")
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

    # Idle or Completed
    proc_ln = frontier_line or current_bottom_line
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
            if top_l <= 0 and bot_l <= 0:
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
    cur_sess_name = cur_sess.name if cur_sess else ("Primary Session" if cur_sid == DEFAULT_SESSION_ID else cur_sid)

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
    project_name = str(
        proj.get("bundle_name")
        or part_hdr.get("bundle_name")
        or mp.get("bundle_name")
        or proj.get("name")
        or "Small-Fling"
    ).strip()
    part_number = int(proj.get("part_number") or part_hdr.get("part_number") or mp.get("current_part") or 1)
    total_parts = int(proj.get("total_parts") or part_hdr.get("total_parts") or mp.get("total_parts") or 1)
    part_file_name = str(proj.get("part_file_name") or part_hdr.get("file_name") or proj.get("name") or "").strip()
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
    part_switched = bool(
        is_running
        and monitor_runtime["was_running"]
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
    active_res_banner = (
        str(monitor_runtime.get("last_resolution_summary") or "")
        if (not stall_detected and t_mono < float(monitor_runtime.get("last_resolution_until_mono") or 0.0))
        else ""
    )

    status_str = (
        "STALLED"
        if stall_detected
        else ("RUNNING" if is_running else ("COMPLETED" if (diag.get("is_complete") or bundle_completed) else str(diag.get("status") or "IDLE")))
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
            "file_index": 0,
            "total_files_in_part": map_expected_files,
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
    map_info = {
        "map_file_name": str(
            pms_node_info.get("map_file_name")
            or mp.get("map_file_name")
            or bms_info.get("map_file_name")
            or ""
        ),
        "map_eof_total_lines": int(
            pms_node_info.get("map_eof_total_lines")
            or (dag_nodes.get("map_position_verify") or {}).get("eof_line")
            or bms_info.get("map_eof_total_lines")
            or 0
        ),
        "map_frames_captured": int(
            pms_node_info.get("map_frames_captured")
            or bms_info.get("map_frames_captured")
            or 0
        ),
        "audit_passed": bool(audit_info.get("passed")) if audit_info else None,
        "audit_pct": int(round(float(audit_info.get("score_pct") or audit_info.get("pass_pct") or 0))) if audit_info else 0,
        "total_parts": total_parts,
        "total_files_in_part": len(mapped_files) or map_expected_files,
        "expected_part_lines": map_expected_lines,
    }

    dag_groups_summary = _build_dag_groups_summary(dag_groups)

    evaluation = {
        "evaluated_at_iso": datetime.now().isoformat(),
        "session_id": cur_sid,
        "session_name": cur_sess_name,
        "is_running": is_running,
        "status": status_str,
        "project_id": pid,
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
        "stall_source": stall_source,
        "delay_seconds": delay_seconds,
        "root_cause": root_cause,
        "stall_reason": stall_reason,
        "bundle_completed": bundle_completed,
        "resolution_banner": active_res_banner,
        "last_resolution_summary": str(monitor_runtime.get("last_resolution_summary") or ""),
        "last_resolution_at_iso": str(monitor_runtime.get("last_resolution_at_iso") or ""),
        "text_capture_health": text_capture_health,
        "should_alert_secondary": stall_detected,
        "_mapped_files": mapped_files,
    }
    if not readonly:
        monitor_runtime["last_evaluation"] = evaluation
    return evaluation


def _device_matches_model(dev: Dict[str, Any], model_pref: str) -> bool:
    blob = " ".join(
        str(dev.get(k) or "") for k in ("serial", "model", "displayName", "raw", "product", "device")
    ).lower()
    keys = PIXEL_10_KEYS if "10" in str(model_pref).lower() else PIXEL_8_KEYS
    return any(k in blob for k in keys)


async def resolve_primary_and_secondary_devices() -> Tuple[Optional[str], Optional[Dict[str, Any]]]:
    """
    Resolves:
      - primary_serial: active capture phone (typically Pixel 8)
      - secondary_device: connected secondary alert device (typically Pixel 10),
        discovered independently of `adb.disabled_devices` (read-only alert broadcasts only).
    """
    primary_serial = await adb.get_active_adb_serial()
    devs_res = await adb.list_adb_devices()
    devices = list((devs_res or {}).get("devices") or [])

    primary_is_p8 = bool(
        primary_serial
        and (
            any(k in primary_serial.lower() for k in PIXEL_8_KEYS)
            or "8" in str(getattr(adb, "current_device_model", "")).lower()
        )
    )
    pref_model = str(monitor_config.get("secondary_device_model") or "pixel_10").strip().lower()
    explicit_sec = str(monitor_config.get("secondary_device_serial") or "").strip()

    secondary_dev: Optional[Dict[str, Any]] = None
    if explicit_sec:
        secondary_dev = next((d for d in devices if d.get("serial") == explicit_sec), None)

    if not secondary_dev:
        for d in devices:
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
    monitor_runtime["secondary_serial"] = secondary_dev.get("serial") if secondary_dev else None
    monitor_runtime["secondary_model"] = (
        (secondary_dev.get("displayName") or secondary_dev.get("model") or pref_model)
        if secondary_dev
        else None
    )
    monitor_runtime["secondary_connected"] = bool(secondary_dev)
    return primary_serial, secondary_dev


def build_broadcast_command(action: str, extras: Dict[str, Any]) -> str:
    parts = [
        "am",
        "broadcast",
        "-n",
        MATRIX_CAPTURE_RECEIVER,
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
    to the Matrix Capture overlay on the primary phone (Pixel 8 Display #0).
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
        "session_name": str(evaluation.get("session_name") or "Primary Session")[:64],
        "project_name": str(evaluation.get("project_name") or "Small-Fling")[:80],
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
        "flash_red": is_stalled,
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
) -> Dict[str, Any]:
    """
    Sends a high-priority Matrix Capture stall alert broadcast to the secondary Android device
    (Pixel 10). Strictly gated on data-driven stall detection unless `force=True` (manual test).
    """
    if not force:
        if not monitor_config.get("secondary_alerts_enabled", True):
            return {"status": "skipped", "reason": "secondary_alerts_disabled"}
        if not evaluation.get("should_alert_secondary"):
            return {"status": "skipped", "reason": "no_data_driven_stall_detected"}

    ser = secondary_serial or monitor_runtime.get("secondary_serial")
    if not ser:
        _, sec_dev = await resolve_primary_and_secondary_devices()
        ser = sec_dev.get("serial") if sec_dev else None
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
    if not force:
        if (
            monitor_runtime.get("last_alert_sig") == alert_sig
            and (now_m - float(monitor_runtime.get("last_alert_sent_mono") or 0.0)) < cooldown_s
        ):
            return {"status": "skipped", "reason": "cooldown_active"}

    stall_src = str(evaluation.get("stall_source") or ("manual_test" if force else "data_driven_process"))
    delay_s = int(round(float(evaluation.get("delay_seconds") or 0.0)))
    title = (
        f"Small-Fling Stall Alert ({evaluation.get('part_label') or 'Active'})"
        if not force
        else "Small-Fling Test Alert (Matrix Capture)"
    )
    body = custom_message or evaluation.get("stall_reason") or (
        f"Data-driven capture check on {evaluation.get('project_name')} {evaluation.get('part_label')} "
        f"({evaluation.get('active_file_name')} · {evaluation.get('line_label')})"
    )

    extras = {
        "backend_url": detect_local_backend_url(),
        "session_id": str(evaluation.get("session_id") or DEFAULT_SESSION_ID)[:64],
        "session_name": str(evaluation.get("session_name") or "Primary Session")[:64],
        "title": title[:96],
        "message": body[:220],
        "root_cause": str(evaluation.get("root_cause") or "")[:180],
        "stage": str(evaluation.get("active_group_stage") or "")[:120],
        "project_name": str(evaluation.get("project_name") or "Small-Fling")[:80],
        "part_label": str(evaluation.get("part_label") or "Part 1")[:32],
        "file_name": str(evaluation.get("active_file_name") or "")[:96],
        "file_path": str(evaluation.get("active_file_path") or "")[:160],
        "file_type": str(evaluation.get("active_file_type_label") or "")[:64],
        "activity_headline": str((evaluation.get("activity") or {}).get("headline") or "")[:160],
        "line_label": str(evaluation.get("line_label") or "")[:48],
        "dag_node": str(evaluation.get("active_node_label") or "")[:48],
        "stall_source": stall_src[:32],
        "delay_seconds": delay_s,
        "completion_pct": int(round(float(evaluation.get("completion_percent") or 0.0))),
        "map_summary": str(evaluation.get("map_summary") or "")[:96],
        "severity": "error",
        "is_test": bool(force),
    }
    cmd = build_broadcast_command(ACTION_PIPELINE_STALL_ALERT, extras)
    res = await adb.run_adb_shell(cmd, ser, timeout=5.0)
    ok = res.get("status") == "ok"

    record = {
        "timestamp_iso": datetime.now().isoformat(),
        "event_kind": "stall",
        "session_id": str(evaluation.get("session_id") or DEFAULT_SESSION_ID),
        "session_name": str(evaluation.get("session_name") or "Primary Session"),
        "project_name": str(evaluation.get("project_name") or "Small-Fling"),
        "part_label": str(evaluation.get("part_label") or "Part 1"),
        "file_name": str(evaluation.get("active_file_name") or ""),
        "file_type": str(evaluation.get("active_file_type_label") or ""),
        "line_label": str(evaluation.get("line_label") or ""),
        "dag_node": str(evaluation.get("active_node_label") or ""),
        "activity_headline": str((evaluation.get("activity") or {}).get("headline") or ""),
        "secondary_serial": ser,
        "secondary_model": monitor_runtime.get("secondary_model") or monitor_config.get("secondary_device_model"),
        "title": title,
        "message": body,
        "root_cause": str(evaluation.get("root_cause") or ""),
        "stall_source": stall_src,
        "delay_seconds": delay_s,
        "is_test": bool(force),
        "delivered": ok,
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
        "session_name": str(evaluation.get("session_name") or "Primary Session")[:64],
        "title": title[:96],
        "message": msg[:220],
        "original_root_cause": resolved_cause[:180],
        "resolution_summary": res_summary[:180],
        "downtime_seconds": downtime_s,
        "project_name": str(evaluation.get("project_name") or "Small-Fling")[:80],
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

    record = {
        "timestamp_iso": datetime.now().isoformat(),
        "event_kind": "recovered",
        "session_id": str(evaluation.get("session_id") or DEFAULT_SESSION_ID),
        "session_name": str(evaluation.get("session_name") or "Primary Session"),
        "project_name": str(evaluation.get("project_name") or "Small-Fling"),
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
    proj_name = str(evaluation.get("project_name") or "Small-Fling")
    pct = int(round(float(evaluation.get("completion_percent") or 0.0)))
    dag_node = str(evaluation.get("active_node_label") or "Standby")
    active_file = str(evaluation.get("active_file_name") or "")
    line_lbl = str(evaluation.get("line_label") or "")

    eff_title = title or f"{proj_name} · {part_lbl} ({pct}%)"
    eff_msg = message or f"{dag_node} · {active_file} · {line_lbl}".strip(" ·")

    extras = {
        "backend_url": detect_local_backend_url(),
        "session_id": str(evaluation.get("session_id") or DEFAULT_SESSION_ID)[:64],
        "session_name": str(evaluation.get("session_name") or "Primary Session")[:64],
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
        record = {
            "timestamp_iso": datetime.now().isoformat(),
            "event_kind": event_kind,
            "session_id": str(evaluation.get("session_id") or DEFAULT_SESSION_ID),
            "session_name": str(evaluation.get("session_name") or "Primary Session"),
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
    proj_name = str(evaluation.get("project_name") or "Small-Fling")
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


def _pick_monitored_session_id() -> str:
    """Prefers any actively running session over an idle default session for background monitoring."""
    try:
        sess_list = session_manager.list_sessions(current_session_id=DEFAULT_SESSION_ID)
        for s in sess_list:
            if s.get("is_any_dag_running") or s.get("capture_loop_running") or s.get("p0_running"):
                return str(s.get("session_id") or DEFAULT_SESSION_ID)
    except Exception:
        pass
    return DEFAULT_SESSION_ID


async def run_monitor_tick() -> Dict[str, Any]:
    """Executes one evaluation + Pixel 8 overlay push + gated Pixel 10 stall/resolution/status cycle."""
    if not monitor_config.get("enabled", True):
        return {"status": "disabled"}

    target_sid = _pick_monitored_session_id()
    tok = set_current_session_id(target_sid)
    try:
        evaluation = evaluate_data_driven_progress()
        primary_serial, secondary_dev = await resolve_primary_and_secondary_devices()
        sec_serial = secondary_dev.get("serial") if secondary_dev else None
        if sec_serial:
            await ensure_secondary_adb_reverse(sec_serial)

        alert_res: Dict[str, Any] = {"status": "skipped", "reason": "healthy"}
        status_updates: List[Dict[str, Any]] = []
        if evaluation.get("should_alert_secondary"):
            alert_res = await send_stall_alert_to_secondary(evaluation, secondary_serial=sec_serial)
        else:
            if monitor_runtime.get("alert_active"):
                alert_res = await send_recovery_clear_to_secondary(evaluation, secondary_serial=sec_serial)
                # Refresh evaluation so Pixel 8 overlay picks up the new resolution_banner right away
                evaluation = evaluate_data_driven_progress()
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
        "status_updates": status_updates,
    }


def get_monitor_status_snapshot() -> Dict[str, Any]:
    ev = evaluate_data_driven_progress()
    ev_public = {k: v for k, v in ev.items() if k != "_mapped_files"}
    return {
        "status": "success",
        "config": dict(monitor_config),
        "backend_url": detect_local_backend_url(),
        "primary_device": {
            "serial": monitor_runtime.get("primary_serial"),
            "overlay_enabled": bool(monitor_config.get("primary_overlay_enabled", True)),
            "auto_start": bool(monitor_config.get("auto_start_primary_overlay", True)),
        },
        "secondary_device": {
            "connected": bool(monitor_runtime.get("secondary_connected")),
            "serial": monitor_runtime.get("secondary_serial"),
            "model": monitor_runtime.get("secondary_model") or monitor_config.get("secondary_device_model"),
            "alerts_enabled": bool(monitor_config.get("secondary_alerts_enabled", True)),
            "status_updates_enabled": bool(monitor_config.get("secondary_status_updates_enabled", True)),
        },
        "alert_active": bool(monitor_runtime.get("alert_active")),
        "last_resolution": {
            "summary": str(monitor_runtime.get("last_resolution_summary") or ""),
            "timestamp_iso": str(monitor_runtime.get("last_resolution_at_iso") or ""),
        },
        "evaluation": ev_public,
        "recent_alerts": list(reversed(monitor_runtime.get("alert_history") or []))[:15],
    }


def get_mobile_dashboard_snapshot(selected_session_id: Optional[str] = None) -> Dict[str, Any]:
    """
    Returns a complete real-time multi-session dashboard payload for the Pixel 10
    Small-Fling Companion Monitor app:
      - Active session count, running count, stalled count
      - Compact live summary cards for every active session (enabling instant switching)
      - Full live telemetry for the selected session:
          * Exact project activity (e.g., Map Image Capture Line 232 of 3,434, Part Capture, Batch OCR)
          * Part/Markdown line currently being processed
          * Exact file name, path, file type/extension, line span, and in-file line offset from `_map.md`
          * Ordered `_map.md` files list for the active part (highlighting the active file)
          * G1..G5 DAG group progress strip
      - Recent notifications feed (stalls, resolutions, auto-heals, milestones)
    """
    req_sid = sanitize_session_id(selected_session_id) if selected_session_id else None
    raw_sessions = session_manager.list_sessions(current_session_id=req_sid or DEFAULT_SESSION_ID)

    session_cards: List[Dict[str, Any]] = []
    full_eval_by_sid: Dict[str, Dict[str, Any]] = {}
    running_count = 0
    stalled_count = 0

    for s_meta in raw_sessions:
        sid = str(s_meta.get("session_id") or DEFAULT_SESSION_ID)
        tok = set_current_session_id(sid)
        try:
            ev = evaluate_data_driven_progress(readonly=True)
        finally:
            reset_current_session_id(tok)

        is_run = bool(ev.get("is_running") or s_meta.get("is_any_dag_running"))
        is_stl = bool(ev.get("stall_detected"))
        if is_run:
            running_count += 1
        if is_stl:
            stalled_count += 1

        act = ev.get("activity") or {}
        fal = ev.get("file_at_line") or {}
        full_eval_by_sid[sid] = ev

        session_cards.append({
            "session_id": sid,
            "name": str(s_meta.get("name") or sid),
            "is_default": bool(s_meta.get("is_default")),
            "status": str(ev.get("status") or "IDLE"),
            "is_running": is_run,
            "is_stalled": is_stl,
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
            "dag_node_label": str(ev.get("active_node_label") or "Standby"),
            "stall_reason": str(ev.get("stall_reason") or ""),
            "delay_seconds": float(ev.get("delay_seconds") or 0.0),
            "last_active_at": str(s_meta.get("last_active_at") or ""),
        })

    # Choose selected session: explicit valid request -> first stalled -> first running -> default -> first
    chosen_sid = req_sid if (req_sid and req_sid in full_eval_by_sid) else None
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
        "is_default": bool(sel_card.get("is_default")),
        "ws_connections": int(sel_card.get("ws_connections") or 0),
        "running_group_codes": list(sel_card.get("running_group_codes") or []),
        "status": str(ev_clean.get("status") or "IDLE"),
        "is_running": bool(ev_clean.get("is_running")),
        "is_stalled": bool(ev_clean.get("stall_detected")),
        "project_id": str(ev_clean.get("project_id") or ""),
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
        "mapped_files_total": total_mapped_files,
        "mapped_files": mapped_files_out,
    }

    return {
        "status": "success",
        "server_time_iso": datetime.now().isoformat(),
        "backend_url": detect_local_backend_url(),
        "active_session_count": len(session_cards),
        "running_session_count": running_count,
        "stalled_session_count": stalled_count,
        "selected_session_id": chosen_sid,
        "sessions": session_cards,
        "selected_session": selected_detail,
        "notifications": list(reversed(monitor_runtime.get("alert_history") or []))[:40],
        "primary_device": {
            "serial": monitor_runtime.get("primary_serial"),
        },
        "secondary_device": {
            "connected": bool(monitor_runtime.get("secondary_connected")),
            "serial": monitor_runtime.get("secondary_serial"),
            "model": monitor_runtime.get("secondary_model") or monitor_config.get("secondary_device_model"),
        },
    }


def get_recent_captures_snapshot(
    selected_session_id: Optional[str] = None,
    limit: int = 30,
) -> Dict[str, Any]:
    """
    On-demand, lightweight endpoint payload for the Pixel 10 Small Fling Monitor PageFlow viewer.
    Called ONLY when the user explicitly opens the Image Captures section in the app or HUD.

    Returns the most recent `limit` captured frames ordered **newest-first** (index 0 = latest),
    enriched with:
      - zero-gutter `wrap_telemetry` place-stamp & anchor text,
      - exact per-frame line-number + word-wrap text capture integrity diagnostics,
      - aggregate `text_capture_health`,
      - lightweight WebP thumbnail URLs and full-res PNG URLs.
    """
    from dag_nodes.part_wrap_align_node import enrich_frames_with_wrap_telemetry

    eff_limit = max(1, min(80, int(limit or 30)))
    req_sid = sanitize_session_id(selected_session_id) if selected_session_id else DEFAULT_SESSION_ID

    tok = set_current_session_id(req_sid)
    try:
        ev = evaluate_data_driven_progress(readonly=True)
        pid = str(ev.get("project_id") or state.get_current_project_id() or "")
        proj = (db.get_project(pid) if pid else None) or db.get_active_project() or {}
        tgt_lines = int(proj.get("target_total_lines") or ev.get("target_total_lines") or 0)
        decl_chars = int(proj.get("declared_part_chars") or 0)

        raw_frames: List[Dict[str, Any]] = []
        if pid:
            try:
                raw_frames = db.get_frames(pid, include_boxes=False) or []
            except Exception:
                raw_frames = []
        # Merge any very recent in-memory frames not yet flushed or when DB is mocked
        known_ids = {str(f.get("frame_id") or "") for f in raw_frames}
        for fid, f_obj in list(state.captured_frames.items()):
            if not isinstance(f_obj, dict):
                continue
            f_pid = str(f_obj.get("project_id") or "")
            if pid and f_pid and f_pid != pid:
                continue
            if fid not in known_ids:
                raw_frames.append({
                    k: v for k, v in f_obj.items()
                    if k not in ("bounding_boxes", "bounding_boxes_json", "token_usage_json")
                })

        is_map_fallback = False
        if not raw_frames:
            # Fallback to G1 `_map.md` frames when scanning map before part frames exist
            mp = state.multipart_bundle_state or {}
            bms = mp.get("bundle_map_summary") if isinstance(mp.get("bundle_map_summary"), dict) else {}
            map_frames = bms.get("map_frames") if isinstance(bms.get("map_frames"), list) else []
            for idx, mf in enumerate(map_frames):
                if not isinstance(mf, dict):
                    continue
                mfid = str(mf.get("frame_id") or mf.get("filename") or "").replace(".png", "")
                if not mfid:
                    continue
                raw_frames.append({
                    "frame_id": mfid,
                    "page_index": int(mf.get("page_index") or (idx + 1)),
                    "top_line": int(mf.get("top_line") or 0),
                    "bottom_line": int(mf.get("bottom_line") or 0),
                    "created_at": str(mf.get("created_at") or ""),
                    "status": "captured",
                    "model_used": "map_capture",
                    "extracted_line_count": int(mf.get("extracted_line_count") or 0),
                })
            is_map_fallback = bool(raw_frames)

        ordered = _sort_frames_chronological(raw_frames)
        total_count = len(ordered)

        # Only enrich the trailing window (+ 1 predecessor for continuity) to keep latency < 5ms
        win_size = min(total_count, max(eff_limit + 5, 40))
        window = [dict(f) for f in ordered[-win_size:]] if win_size > 0 else []
        if window and not is_map_fallback:
            try:
                enrich_frames_with_wrap_telemetry(
                    window,
                    target_total_lines=tgt_lines,
                    declared_part_chars=decl_chars,
                )
            except Exception:
                pass

        health, per_frame_diag = assess_text_capture_health(
            window,
            is_running=bool(ev.get("is_running")),
            capture_expected_now=bool(ev.get("capture_expected_now")),
            orch_state=state.orchestration_state,
            sec_since_last_frame=ev.get("capture_idle_seconds") if ev.get("capture_expected_now") else None,
            capture_threshold_s=float(ev.get("capture_threshold_seconds") or 60.0),
        )

        # Return newest-first slice (index 0 = most recent image capture!)
        newest_first = list(reversed(window[-eff_limit:]))
        frames_out: List[Dict[str, Any]] = []
        for f in newest_first:
            fid = str(f.get("frame_id") or "")
            if not fid:
                continue
            fdiag = per_frame_diag.get(fid) or {}
            wt = f.get("wrap_telemetry") if isinstance(f.get("wrap_telemetry"), dict) else {}
            is_wrap = bool(fdiag.get("is_wrap_frame") or _is_wrap_frame(f))
            top_l = int(f.get("top_line") or 0)
            bot_l = int(f.get("bottom_line") or 0)
            parent_ln = int(wt.get("parent_line") or top_l or 0)
            pd_val = int(wt.get("pd_from_parent") or 0)
            place_stamp = str(wt.get("place_stamp") or (f"L{parent_ln}+PD{pd_val}" if (is_wrap and parent_ln > 0) else ""))

            # Lightweight text preview: wrap anchors if wrapped, otherwise first/last verified document lines if present
            preview_top = str(wt.get("top_text_anchor") or "").strip()[:120]
            preview_bot = str(wt.get("bottom_text_anchor") or "").strip()[:120]
            if not preview_top and top_l > 0:
                dl_top = state.document_lines.get(top_l)
                if dl_top is not None:
                    preview_top = str(getattr(dl_top, "text", "") or "").strip()[:120]
            if not preview_bot and bot_l > 0:
                dl_bot = state.document_lines.get(bot_l)
                if dl_bot is not None:
                    preview_bot = str(getattr(dl_bot, "text", "") or "").strip()[:120]

            frames_out.append({
                "frame_id": fid,
                "page_index": int(f.get("page_index") or 0),
                "top_line": top_l,
                "bottom_line": bot_l,
                "extracted_line_count": int(f.get("extracted_line_count") or 0),
                "created_at": str(f.get("created_at") or ""),
                "delta_seconds": fdiag.get("delta_seconds"),
                "status": str(f.get("status") or "captured"),
                "model_used": str(f.get("model_used") or ""),
                "is_map_frame": is_map_fallback,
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
                "thumbnail_url": f"/api/frames/{fid}/thumbnail?w=640&h=480&q=78&fmt=webp",
                "image_url": f"/api/frames/{fid}/image",
            })

        return {
            "status": "success",
            "fetched_at_iso": datetime.now().isoformat(),
            "session_id": req_sid,
            "session_name": str(ev.get("session_name") or req_sid),
            "project_id": pid,
            "project_name": str(ev.get("project_name") or ""),
            "part_label": str(ev.get("part_label") or ""),
            "part_file_name": str(ev.get("part_file_name") or ""),
            "target_total_lines": tgt_lines,
            "is_running": bool(ev.get("is_running")),
            "is_map_captures": is_map_fallback,
            "total_frames_count": total_count,
            "returned_count": len(frames_out),
            "newest_frame_id": frames_out[0]["frame_id"] if frames_out else "",
            "text_capture_health": health,
            "frames": frames_out,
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
    for str_key in ("secondary_device_model", "secondary_device_serial"):
        if str_key in patch and patch[str_key] is not None:
            monitor_config[str_key] = str(patch[str_key]).strip()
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
        try:
            await run_monitor_tick()
        except asyncio.CancelledError:
            break
        except Exception as exc:
            print(f"[DeviceMonitor] tick note: {exc}")
        interval_s = float(monitor_config.get("poll_interval_s", 3.0) or 3.0)
        await asyncio.sleep(max(1.5, interval_s))
