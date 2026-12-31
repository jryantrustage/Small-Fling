"""
Live Architecture, Persistence & Device Capabilities Dashboard Service
(`server/services/architecture_dashboard_service.py`).

Dynamically introspects the ACTUAL current state of the entire Rehydrate system:
  1. Persistence Layer:
       - Live PostgreSQL status (host, port, control DB + dynamic `rehydrate_sess_*` DBs,
         sizes, table counts, row counts — or truthful offline/auto-fallback status).
       - Live SQLite persistence (`rehydrate.db`, `rehydrate_control.db`, and dynamic
         `sessions/rehydrate_sess_*.db` including per-project `prj_*` tables & frame BLOBs).
       - Disk artifact footprint (`frames/`, `thumbnails/`, `sandbox/`).
  2. Backend Orchestrator & WebSocket Hub:
       - Active sessions, running/stalled/halted pipelines, WebSocket full vs `?lite=1` clients.
  3. Connected Android Interfaces (Pixel 8 Pro + Pixel 10 Pro XL):
       - Live ADB serials, OS versions, displays (Phone Display 0 + External Desktop),
         running services (`FloatingOverlayService`, etc.), and LIVE on-device persisted
         `SharedPreferences` (`rehydrate_monitor_prefs.xml`, `rehydrate_prefs.xml`) parsed
         safely via read-only `run-as com.rehydrate.app`.
  4. Interface Capability Summary Matrix across Web UI, Backend/DB, Pixel 8 Pro, and Pixel 10 Pro XL.
"""

from __future__ import annotations

import json
import os
import re
import sqlite3
import subprocess
import threading
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import config

_CACHE_LOCK = threading.Lock()
_CACHED_SNAPSHOT: Optional[Dict[str, Any]] = None
_CACHED_AT_MONOTONIC: float = 0.0
_CACHE_TTL_SECONDS: float = 12.0

_ADB_PROBE_POOL = ThreadPoolExecutor(max_workers=4, thread_name_prefix="arch_adb")


def _round_mb(num_bytes: int) -> float:
    return round(float(max(0, num_bytes)) / (1024.0 * 1024.0), 2)


def _run_adb_cmd(args: List[str], timeout_s: float = 3.5) -> Tuple[int, str]:
    try:
        proc = subprocess.run(
            ["adb", *args],
            capture_output=True,
            text=True,
            timeout=timeout_s,
            encoding="utf-8",
            errors="replace",
        )
        return proc.returncode, (proc.stdout or "").strip()
    except Exception as exc:
        return -1, str(exc)


def _probe_postgres_live() -> Dict[str, Any]:
    """Live non-destructive probe of PostgreSQL (`rehydrate_control` + `rehydrate_sess_*`)."""
    configured_backend = str(getattr(config, "DATABASE_BACKEND", "auto") or "auto").lower()
    pg_host = str(getattr(config, "POSTGRES_HOST", "127.0.0.1") or "127.0.0.1")
    pg_port = int(getattr(config, "POSTGRES_PORT", 5432) or 5432)
    ctrl_db = str(getattr(config, "POSTGRES_CONTROL_DB", "rehydrate_control") or "rehydrate_control")
    sess_prefix = str(getattr(config, "POSTGRES_SESSION_DB_PREFIX", "rehydrate_sess_") or "rehydrate_sess_")
    admin_url = str(getattr(config, "POSTGRES_ADMIN_URL", "") or "")

    active_driver = "sqlite"
    try:
        from services.session_db_manager import session_db_manager
        active_driver = str(session_db_manager.resolve_backend() or "sqlite").lower()
    except Exception:
        active_driver = "sqlite"

    result: Dict[str, Any] = {
        "configured_backend": configured_backend,
        "active_driver": active_driver,
        "reachable": False,
        "fallback_active": active_driver != "postgres",
        "host": pg_host,
        "port": pg_port,
        "control_db": ctrl_db,
        "session_db_prefix": sess_prefix,
        "databases": [],
        "database_count": 0,
        "total_size_mb": 0.0,
        "total_tables": 0,
        "total_rows": 0,
        "error": "",
    }

    try:
        import psycopg
    except Exception as exc:
        result["error"] = f"psycopg driver unavailable: {exc}"
        return result

    if not admin_url:
        result["error"] = "POSTGRES_ADMIN_URL not configured"
        return result

    try:
        with psycopg.connect(admin_url, connect_timeout=1) as conn:
            result["reachable"] = True
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT datname, pg_database_size(datname) "
                    "FROM pg_database WHERE datistemplate = false ORDER BY datname"
                )
                all_dbs = cur.fetchall() or []

        base_dsn = admin_url.rsplit("/", 1)[0]
        target_dbs = [
            (str(name), int(sz or 0))
            for name, sz in all_dbs
            if str(name) == ctrl_db or str(name).startswith(sess_prefix) or "rehydrate" in str(name).lower()
        ]
        if not target_dbs:
            target_dbs = [(str(name), int(sz or 0)) for name, sz in all_dbs[:8]]

        db_entries: List[Dict[str, Any]] = []
        total_bytes = 0
        total_tables = 0
        total_rows = 0

        for dbname, sz_bytes in target_dbs[:24]:
            total_bytes += sz_bytes
            tables_info: List[Dict[str, Any]] = []
            db_rows = 0
            try:
                with psycopg.connect(f"{base_dsn}/{dbname}", connect_timeout=1) as dconn:
                    with dconn.cursor() as dcur:
                        dcur.execute(
                            "SELECT relname, COALESCE(n_live_tup, 0) "
                            "FROM pg_stat_user_tables ORDER BY n_live_tup DESC, relname ASC"
                        )
                        for relname, live_tup in (dcur.fetchall() or []):
                            rc = int(live_tup or 0)
                            db_rows += rc
                            tables_info.append({"name": str(relname), "rows": rc})
            except Exception:
                pass

            total_tables += len(tables_info)
            total_rows += db_rows
            db_entries.append(
                {
                    "name": dbname,
                    "role": "control" if dbname == ctrl_db else "session",
                    "size_bytes": sz_bytes,
                    "size_mb": _round_mb(sz_bytes),
                    "table_count": len(tables_info),
                    "total_rows": db_rows,
                    "tables": tables_info[:16],
                }
            )

        result["databases"] = db_entries
        result["database_count"] = len(db_entries)
        result["total_size_mb"] = _round_mb(total_bytes)
        result["total_tables"] = total_tables
        result["total_rows"] = total_rows
    except Exception as exc:
        err_msg = str(exc).strip().splitlines()[0] if str(exc).strip() else type(exc).__name__
        result["error"] = err_msg[:220]
        result["reachable"] = False

    return result


def _inspect_sqlite_file(db_path: Path, max_tables: int = 24) -> Dict[str, Any]:
    """Read-only SQLite inspection (never acquires write locks or blocks live capture)."""
    if not db_path.exists() or not db_path.is_file():
        return {
            "exists": False,
            "name": db_path.name,
            "path": str(db_path),
            "size_bytes": 0,
            "size_mb": 0.0,
            "table_count": 0,
            "total_rows": 0,
            "tables": [],
            "table_map": {},
        }

    size_bytes = int(db_path.stat().st_size)
    tables: List[Dict[str, Any]] = []
    table_map: Dict[str, int] = {}
    total_rows = 0
    total_table_count = 0

    if size_bytes > 0:
        conn = None
        try:
            conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, timeout=1.5)
            cur = conn.cursor()
            cur.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
            )
            all_names = [str(r[0]) for r in (cur.fetchall() or [])]
            total_table_count = len(all_names)
            # Prioritize core canonical tables first, then dynamic per-project tables
            canonical = [n for n in all_names if not n.startswith("prj_")]
            dynamic = [n for n in all_names if n.startswith("prj_")]
            ordered = canonical + dynamic[: max(0, max_tables - len(canonical))]
            for tbl in ordered:
                try:
                    rc = int(cur.execute(f'SELECT COUNT(*) FROM "{tbl}"').fetchone()[0] or 0)
                except Exception:
                    rc = 0
                table_map[tbl] = rc
                total_rows += rc
                tables.append({"name": tbl, "rows": rc, "dynamic": tbl.startswith("prj_")})
        except Exception:
            pass
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass

    return {
        "exists": True,
        "name": db_path.name,
        "path": str(db_path),
        "size_bytes": size_bytes,
        "size_mb": _round_mb(size_bytes),
        "table_count": total_table_count,
        "dynamic_project_tables": sum(1 for t in tables if t.get("dynamic"))
        if total_table_count <= max_tables
        else max(0, total_table_count - sum(1 for t in tables if not t.get("dynamic"))),
        "total_rows": total_rows,
        "tables": sorted(tables, key=lambda item: (-int(item["rows"]), str(item["name"])))[:max_tables],
        "table_map": table_map,
    }


def _probe_sqlite_and_disk() -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Inspects live SQLite core/control/session databases and disk storage directories."""
    data_dir = Path(getattr(config, "DATA_DIR", Path(__file__).resolve().parent.parent / "storage" / "data"))
    core_db_path = Path(getattr(config, "DB_PATH", data_dir / "rehydrate.db"))
    control_db_path = data_dir / "rehydrate_control.db"
    sessions_dir = data_dir / "sessions"

    core_info = _inspect_sqlite_file(core_db_path, max_tables=30)
    control_info = _inspect_sqlite_file(control_db_path, max_tables=10)

    # Read session registry entries from control DB (best-effort)
    registry_rows: List[Dict[str, Any]] = []
    if control_db_path.exists() and control_db_path.stat().st_size > 0:
        conn = None
        try:
            conn = sqlite3.connect(f"file:{control_db_path}?mode=ro", uri=True, timeout=1.5)
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT session_id, name, db_name, db_backend, device_model, active_project_name, "
                "updated_at FROM session_registry ORDER BY updated_at DESC LIMIT 12"
            ).fetchall()
            for r in rows:
                registry_rows.append(
                    {
                        "session_id": str(r["session_id"] or ""),
                        "name": str(r["name"] or ""),
                        "db_name": str(r["db_name"] or ""),
                        "db_backend": str(r["db_backend"] or "sqlite"),
                        "device_model": str(r["device_model"] or ""),
                        "active_project_name": str(r["active_project_name"] or ""),
                        "updated_at": str(r["updated_at"] or ""),
                    }
                )
        except Exception:
            pass
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass

    # Inspect dynamic per-session DBs (sum all sizes fast, inspect top 6 populated DBs for row breakdowns)
    sess_files = sorted(sessions_dir.glob("*.db"), key=lambda p: p.stat().st_size, reverse=True) if sessions_dir.exists() else []
    sess_total_bytes = sum(int(p.stat().st_size) for p in sess_files)
    populated_count = sum(1 for p in sess_files if p.stat().st_size > 0)
    top_session_dbs: List[Dict[str, Any]] = []
    total_session_frame_blobs = 0
    total_session_map_files = 0
    total_session_verifications = 0

    for sf in sess_files[:6]:
        if sf.stat().st_size <= 0:
            continue
        info = _inspect_sqlite_file(sf, max_tables=12)
        tmap = info.get("table_map") or {}
        fi_cnt = int(tmap.get("frame_images", 0))
        mf_cnt = int(tmap.get("map_files", 0))
        vr_cnt = int(tmap.get("file_verification_runs", 0))
        bm_cnt = int(tmap.get("bundle_maps", 0))
        mp_cnt = int(tmap.get("map_parts", 0))
        total_session_frame_blobs += fi_cnt
        total_session_map_files += mf_cnt
        total_session_verifications += vr_cnt
        top_session_dbs.append(
            {
                "name": sf.name,
                "size_mb": info["size_mb"],
                "table_count": info["table_count"],
                "dynamic_project_tables": info["dynamic_project_tables"],
                "bundle_maps": bm_cnt,
                "map_parts": mp_cnt,
                "map_files": mf_cnt,
                "frame_images": fi_cnt,
                "file_verification_runs": vr_cnt,
            }
        )

    sqlite_summary = {
        "core_db": {k: v for k, v in core_info.items() if k != "table_map"},
        "core_metrics": {
            "projects": int((core_info.get("table_map") or {}).get("projects", 0)),
            "frames": int((core_info.get("table_map") or {}).get("frames", 0)),
            "document_lines": int((core_info.get("table_map") or {}).get("document_lines", 0)),
            "vfs_files": int((core_info.get("table_map") or {}).get("vfs_files", 0)),
            "platform_master_files": int((core_info.get("table_map") or {}).get("platform_master_files", 0)),
            "platform_projects": int((core_info.get("table_map") or {}).get("platform_projects", 0)),
            "platform_scan_file_audits": int((core_info.get("table_map") or {}).get("platform_scan_file_audits", 0)),
            "sessions": int((core_info.get("table_map") or {}).get("sessions", 0)),
            "dag_nodes": int((core_info.get("table_map") or {}).get("dag_nodes", 0)),
            "dag_edges": int((core_info.get("table_map") or {}).get("dag_edges", 0)),
            "device_profiles": int((core_info.get("table_map") or {}).get("device_profiles", 0)),
        },
        "control_db": {
            "name": control_info["name"],
            "path": control_info["path"],
            "size_mb": control_info["size_mb"],
            "session_registry_count": int((control_info.get("table_map") or {}).get("session_registry", 0)),
            "recent_sessions": registry_rows,
        },
        "session_dbs": {
            "directory": str(sessions_dir),
            "total_db_files": len(sess_files),
            "populated_db_files": populated_count,
            "total_size_mb": _round_mb(sess_total_bytes),
            "total_size_gb": round(sess_total_bytes / (1024.0 ** 3), 2),
            "sampled_frame_blobs": total_session_frame_blobs,
            "sampled_map_files": total_session_map_files,
            "sampled_verifications": total_session_verifications,
            "top_dbs": top_session_dbs,
        },
        "total_sqlite_size_mb": _round_mb(
            int(core_info.get("size_bytes", 0))
            + int(control_info.get("size_bytes", 0))
            + sess_total_bytes
        ),
    }

    # Fast disk artifact scan (non-recursive counts on key asset folders)
    frames_dir = Path(getattr(config, "FRAMES_DIR", Path(__file__).resolve().parent.parent / "storage" / "frames"))
    thumbs_dir = Path(__file__).resolve().parent.parent / "data" / "thumbnails"
    sandbox_dir = Path(getattr(config, "SANDBOX_DIR", Path(__file__).resolve().parent.parent / "storage" / "sandbox"))

    def _fast_dir_stats(folder: Path, ext_filter: Optional[str] = None) -> Dict[str, Any]:
        if not folder.exists() or not folder.is_dir():
            return {"path": str(folder), "file_count": 0, "size_mb": 0.0}
        count = 0
        total_b = 0
        try:
            with os.scandir(folder) as it:
                for entry in it:
                    if entry.is_file():
                        if ext_filter and not entry.name.lower().endswith(ext_filter):
                            continue
                        count += 1
                        try:
                            total_b += int(entry.stat().st_size)
                        except Exception:
                            pass
                    elif entry.is_dir() and ext_filter is None:
                        count += 1
        except Exception:
            pass
        return {"path": str(folder), "file_count": count, "size_mb": _round_mb(total_b)}

    frames_stats = _fast_dir_stats(frames_dir, ".png")
    thumbs_stats = _fast_dir_stats(thumbs_dir, ".webp")
    sandbox_stats = _fast_dir_stats(sandbox_dir, None)

    disk_summary = {
        "frames_png": frames_stats,
        "thumbnails_webp": thumbs_stats,
        "sandbox_workspaces": sandbox_stats,
        "total_artifact_mb": round(frames_stats["size_mb"] + thumbs_stats["size_mb"], 2),
    }
    return sqlite_summary, disk_summary


def _parse_android_shared_prefs_xml(xml_text: str) -> Dict[str, Any]:
    """Parses Android SharedPreferences XML into a safe key->value dictionary."""
    out: Dict[str, Any] = {}
    if not xml_text or "<map" not in xml_text:
        return out
    try:
        root = ET.fromstring(xml_text)
        for elem in root:
            name = str(elem.attrib.get("name") or "").strip()
            if not name:
                continue
            tag = elem.tag.lower()
            if tag == "string":
                out[name] = elem.text or ""
            elif tag == "boolean":
                out[name] = str(elem.attrib.get("value") or "").lower() == "true"
            elif tag in ("int", "long"):
                try:
                    out[name] = int(elem.attrib.get("value") or 0)
                except Exception:
                    out[name] = 0
            elif tag == "float":
                try:
                    out[name] = float(elem.attrib.get("value") or 0.0)
                except Exception:
                    out[name] = 0.0
    except Exception:
        pass
    return out


def _probe_single_android_device(
    device_key: str,
    serial: Optional[str],
    display_name: str,
    codename: str,
    role: str,
    role_badge: str,
    capabilities: List[str],
) -> Dict[str, Any]:
    """Inspects live ADB status, displays, services, and on-device SharedPreferences persistence."""
    base: Dict[str, Any] = {
        "device_key": device_key,
        "display_name": display_name,
        "codename": codename,
        "role": role,
        "role_badge": role_badge,
        "connected": False,
        "serial": serial or "",
        "model": display_name,
        "android_version": "",
        "active_displays": [],
        "running_services": [],
        "overlay_hud_running": False,
        "persisted_ui_data": {
            "store_engine": "Android SharedPreferences (com.rehydrate.app)",
            "monitor_prefs_bytes": 0,
            "legacy_prefs_bytes": 0,
            "total_prefs_bytes": 0,
            "discovered_backend_url": "",
            "custom_server_host": "",
            "legacy_server_host": "",
            "pipeline_mode": "",
            "engine_mode": "",
            "cached_notifications_count": 0,
            "dismissed_alerts_count": 0,
            "escalated_alerts_count": 0,
            "has_cached_broadcast_snapshot": False,
            "cached_snapshot_summary": "",
            "hide_arch_dashboard_on_launch": False,
            "keys_present": [],
        },
        "capabilities": capabilities,
    }
    if not serial:
        return base

    rc_m, model_out = _run_adb_cmd(["-s", serial, "shell", "getprop", "ro.product.model"], timeout_s=2.5)
    if rc_m != 0 or not model_out:
        return base

    base["connected"] = True
    base["model"] = model_out.strip()
    _, ver_out = _run_adb_cmd(["-s", serial, "shell", "getprop", "ro.build.version.release"], timeout_s=2.0)
    base["android_version"] = ver_out.strip()

    # Probe active displays (Phone Display 0 + External 1080p Desktop Displays)
    _, disp_out = _run_adb_cmd(["-s", serial, "shell", "dumpsys", "display"], timeout_s=3.0)
    displays: List[Dict[str, Any]] = []
    if disp_out:
        for m in re.finditer(
            r"DisplayDeviceInfo\{\"([^\"]+)\":\s*uniqueId=\"([^\"]+)\",\s*(\d+)\s*x\s*(\d+).*?density\s+(\d+)",
            disp_out,
        ):
            name, uid, w, h, dpi = m.group(1), m.group(2), int(m.group(3)), int(m.group(4)), int(m.group(5))
            is_ext = "builtin" not in name.lower() and not uid.endswith("272") and w >= 1280 and w > h
            displays.append(
                {
                    "name": name,
                    "width": w,
                    "height": h,
                    "dpi": dpi,
                    "is_external": is_ext,
                    "label": f"{name} ({w}x{h} @ {dpi}dpi)",
                }
            )
    base["active_displays"] = displays[:4]

    # Probe running Rehydrate services on device (e.g. FloatingOverlayService, DesktopPaginationService)
    _, svc_out = _run_adb_cmd(["-s", serial, "shell", "dumpsys", "activity", "services", "com.rehydrate.app"], timeout_s=2.5)
    running_svcs: List[str] = []
    for m in re.finditer(r"com\.rehydrate\.app/\.([A-Za-z0-9_.]+)", svc_out or ""):
        sname = m.group(1).split(".")[-1]
        if sname not in running_svcs:
            running_svcs.append(sname)
    base["running_services"] = running_svcs
    base["overlay_hud_running"] = any("FloatingOverlayService" in s for s in running_svcs)

    # Read actual persisted SharedPreferences XML via run-as com.rehydrate.app (strictly read-only)
    _, mon_xml = _run_adb_cmd(
        ["-s", serial, "shell", "run-as com.rehydrate.app cat shared_prefs/rehydrate_monitor_prefs.xml 2>/dev/null"],
        timeout_s=3.0,
    )
    _, leg_xml = _run_adb_cmd(
        ["-s", serial, "shell", "run-as com.rehydrate.app cat shared_prefs/rehydrate_prefs.xml 2>/dev/null"],
        timeout_s=2.5,
    )
    mon_bytes = len(mon_xml.encode("utf-8")) if mon_xml and "<map" in mon_xml else 0
    leg_bytes = len(leg_xml.encode("utf-8")) if leg_xml and "<map" in leg_xml else 0
    mon_map = _parse_android_shared_prefs_xml(mon_xml)
    leg_map = _parse_android_shared_prefs_xml(leg_xml)

    notif_count = 0
    if isinstance(mon_map.get("notifications_json"), str) and mon_map["notifications_json"].strip():
        try:
            parsed_n = json.loads(mon_map["notifications_json"])
            if isinstance(parsed_n, list):
                notif_count = len(parsed_n)
        except Exception:
            pass

    dismissed_count = 0
    if isinstance(mon_map.get("dismissed_alert_keys_json"), str) and mon_map["dismissed_alert_keys_json"].strip():
        try:
            parsed_d = json.loads(mon_map["dismissed_alert_keys_json"])
            if isinstance(parsed_d, list):
                dismissed_count = len(parsed_d)
        except Exception:
            pass

    escalated_count = 0
    if isinstance(mon_map.get("escalated_alert_priorities_json"), str) and mon_map["escalated_alert_priorities_json"].strip():
        try:
            parsed_e = json.loads(mon_map["escalated_alert_priorities_json"])
            if isinstance(parsed_e, dict):
                escalated_count = len(parsed_e)
        except Exception:
            pass

    snap_summary = ""
    has_snap = False
    if isinstance(mon_map.get("last_broadcast_snapshot_json"), str) and mon_map["last_broadcast_snapshot_json"].strip():
        try:
            s_obj = json.loads(mon_map["last_broadcast_snapshot_json"])
            if isinstance(s_obj, dict):
                has_snap = True
                p_name = str(s_obj.get("project_name") or s_obj.get("projectName") or "").strip()
                pt_lbl = str(s_obj.get("part_label") or s_obj.get("partLabel") or "").strip()
                ln_lbl = str(s_obj.get("line_label") or s_obj.get("lineLabel") or "").strip()
                st_lbl = str(s_obj.get("status") or "").strip()
                snap_summary = " · ".join(x for x in (p_name, pt_lbl, ln_lbl, st_lbl) if x)
        except Exception:
            pass

    keys_present = sorted(set(list(mon_map.keys()) + list(leg_map.keys())))
    base["persisted_ui_data"] = {
        "store_engine": "Android SharedPreferences (com.rehydrate.app)",
        "monitor_prefs_bytes": mon_bytes,
        "legacy_prefs_bytes": leg_bytes,
        "total_prefs_bytes": mon_bytes + leg_bytes,
        "discovered_backend_url": str(mon_map.get("backend_url") or ""),
        "custom_server_host": str(mon_map.get("custom_server_host") or ""),
        "legacy_server_host": str(leg_map.get("server_host") or ""),
        "pipeline_mode": str(leg_map.get("pipeline_mode") or "LOCAL_PIPELINE"),
        "engine_mode": str(leg_map.get("engine_mode") or "LOCAL_OLLAMA"),
        "cached_notifications_count": notif_count,
        "dismissed_alerts_count": dismissed_count,
        "escalated_alerts_count": escalated_count,
        "has_cached_broadcast_snapshot": has_snap,
        "cached_snapshot_summary": snap_summary,
        "hide_arch_dashboard_on_launch": bool(mon_map.get("hide_arch_dashboard_on_launch", False)),
        "keys_present": keys_present,
    }
    return base


def _discover_pixel_serials() -> Tuple[Optional[str], Optional[str]]:
    """Finds connected Pixel 8 Pro (husky) and Pixel 10 Pro XL (mustang) ADB serials."""
    rc, out = _run_adb_cmd(["devices", "-l"], timeout_s=3.0)
    p8_serial: Optional[str] = None
    p10_serial: Optional[str] = None
    if rc == 0 and out:
        p8_candidates: List[str] = []
        p10_candidates: List[str] = []
        for line in out.splitlines()[1:]:
            line = line.strip()
            if not line or " device " not in line:
                continue
            parts = line.split()
            ser = parts[0]
            low = line.lower()
            if any(k in low for k in ("pixel_8", "husky", "shiba", "39101")):
                p8_candidates.append(ser)
            elif any(k in low for k in ("pixel_10", "mustang", "frankel", "63100")):
                p10_candidates.append(ser)
        # Prefer direct TCP/IP serial (ip:port) over mDNS alias when both are attached
        p8_serial = next((s for s in p8_candidates if ":" in s and not s.startswith("adb-")), p8_candidates[0] if p8_candidates else None)
        p10_serial = next((s for s in p10_candidates if ":" in s and not s.startswith("adb-")), p10_candidates[0] if p10_candidates else None)
    return p8_serial, p10_serial


def _build_backend_runtime_summary() -> Dict[str, Any]:
    """Captures live FastAPI, Session Manager, and WebSocket Hub runtime stats."""
    ws_total = 0
    ws_lite = 0
    ws_full = 0
    try:
        from services.state import ws_manager
        ws_total = len(getattr(ws_manager, "active", []) or [])
        ws_lite = len(getattr(ws_manager, "_ws_lite", set()) or set())
        ws_full = max(0, ws_total - ws_lite)
    except Exception:
        pass

    backend_url = f"http://127.0.0.1:{os.environ.get('PORT', '8000')}"
    sessions_summary: Dict[str, Any] = {
        "total": 0,
        "running": 0,
        "stalled": 0,
        "halted": 0,
        "active_session_name": "",
        "active_project_name": "",
        "active_stage": "",
    }
    try:
        from services import device_monitor_service as dms
        backend_url = dms.detect_local_backend_url() or backend_url
        mob = dms.get_mobile_dashboard_snapshot()
        sel = mob.get("selected_session") or {}
        sessions_summary = {
            "total": int(mob.get("active_session_count") or len(mob.get("sessions") or [])),
            "running": int(mob.get("running_session_count") or 0),
            "stalled": int(mob.get("stalled_session_count") or 0),
            "halted": int(mob.get("halted_session_count") or 0),
            "active_session_name": str(sel.get("session_name") or ""),
            "active_project_name": str(sel.get("project_name") or ""),
            "active_stage": str((sel.get("activity") or {}).get("headline") or sel.get("status") or ""),
            "line_label": str(sel.get("line_label") or ""),
        }
    except Exception:
        pass

    return {
        "status": "online",
        "backend_url": backend_url,
        "ws_clients_total": ws_total,
        "ws_clients_web_full": ws_full,
        "ws_clients_mobile_lite": ws_lite,
        "ws_lite_supported": True,
        "sessions": sessions_summary,
    }


def get_architecture_dashboard_snapshot(force_refresh: bool = False) -> Dict[str, Any]:
    """
    Returns the complete, dynamic, data-driven Architecture & Persistence Dashboard payload.
    Cached for 12s to keep startup loads instant on both Web UI and Pixel 10.
    """
    global _CACHED_SNAPSHOT, _CACHED_AT_MONOTONIC
    now_mono = time.monotonic()
    with _CACHE_LOCK:
        if not force_refresh and _CACHED_SNAPSHOT is not None and (now_mono - _CACHED_AT_MONOTONIC) < _CACHE_TTL_SECONDS:
            return _CACHED_SNAPSHOT

    p8_serial, p10_serial = _discover_pixel_serials()

    p8_caps = [
        "Primary Markdown Source Host: Runs Microsoft Teams / OneDrive on External Desktop Display as live capture source",
        "ADB / HID Pagination & Screencap Target: Driven by G1 Map Scan & G3 Capture orchestrator (strict PIN 1213 vs Teams 2992 separation)",
        "Display #0 Floating HUD Overlay (FloatingOverlayService): Always-on-top live Part/File/Line telemetry pill & flashing red stall alarm",
        "Kiosk & Accessibility Automation: KioskPresentationActivity, DesktopPaginationService & KioskCommandReceiver broadcast RPC",
    ]
    p10_caps = [
        "Adaptive Phone View + 1080p Desktop Mode 3-Pane Studio: Auto-switches between Phone tabs and full 1920x1080 Web-UI-style workbench",
        "Strictly Read-Only Live CoverFlow & Interactive Mini-Map: Inspect _map.md & Part captures + Go L# jump + HD pinch zoom without disrupting scans",
        "Side-by-Side OCR Line Inspector & Stall Alert Jump Links: 1-tap jump from Stall/Halt alerts directly to the failing Map or Part capture line & OCR",
        "Remote Pipeline Controls & Companion HUD: Priority swipe-to-dismiss/escalate alerts, remote 1-tap File Skip/Unskip, Floating HUD & dedicated phone/deploy10.ps1",
    ]

    fut_pg = _ADB_PROBE_POOL.submit(_probe_postgres_live)
    fut_sq = _ADB_PROBE_POOL.submit(_probe_sqlite_and_disk)
    fut_p8 = _ADB_PROBE_POOL.submit(
        _probe_single_android_device,
        "pixel_8",
        p8_serial,
        "Pixel 8 Pro",
        "husky",
        "Primary Capture Target & Display 0 HUD",
        "PRIMARY SOURCE + HUD",
        p8_caps,
    )
    fut_p10 = _ADB_PROBE_POOL.submit(
        _probe_single_android_device,
        "pixel_10",
        p10_serial,
        "Pixel 10 Pro XL",
        "mustang",
        "Secondary Companion Monitor & 1080p Studio",
        "MONITOR + 1080p STUDIO",
        p10_caps,
    )
    fut_be = _ADB_PROBE_POOL.submit(_build_backend_runtime_summary)

    pg_info = fut_pg.result()
    sqlite_info, disk_info = fut_sq.result()
    p8_info = fut_p8.result()
    p10_info = fut_p10.result()
    backend_info = fut_be.result()

    # Honest, crystal-clear "Elephant in the Room" persistence diagnosis
    core_m = sqlite_info["core_metrics"]
    sess_dbs = sqlite_info["session_dbs"]
    if pg_info["reachable"]:
        elephant_title = f"PostgreSQL ONLINE ({pg_info['database_count']} DBs · {pg_info['total_size_mb']} MB)"
        elephant_detail = (
            f"Active driver is PostgreSQL on {pg_info['host']}:{pg_info['port']} "
            f"({pg_info['total_tables']} tables, {pg_info['total_rows']:,} rows). "
            f"Legacy/local SQLite core DB holds {sqlite_info['core_db']['size_mb']} MB "
            f"({core_m['document_lines']:,} OCR lines, {core_m['frames']:,} frames)."
        )
        elephant_severity = "ok"
    else:
        elephant_title = (
            f"PostgreSQL OFFLINE → Auto-Fallback Active on SQLite "
            f"({sqlite_info['total_sqlite_size_mb']:,.1f} MB across Core + {sess_dbs['populated_db_files']} Session DBs)"
        )
        elephant_detail = (
            f"PostgreSQL ({pg_info['host']}:{pg_info['port']}/{pg_info['control_db']}) is currently unreachable "
            f"({pg_info['error'] or 'Docker daemon stopped'}). "
            f"With DATABASE_BACKEND='{pg_info['configured_backend']}', all live state is currently persisted in SQLite WAL: "
            f"rehydrate.db ({sqlite_info['core_db']['size_mb']} MB: {core_m['projects']} projects, {core_m['frames']:,} frames, "
            f"{core_m['document_lines']:,} OCR lines, {core_m['vfs_files']:,} VFS files, {core_m['platform_master_files']:,} Platform Master files) "
            f"+ {sess_dbs['total_db_files']} dynamic per-session DBs ({sess_dbs['total_size_gb']} GB total with frame BLOBs & per-project tables)."
        )
        elephant_severity = "warning"

    interfaces = [
        {
            "id": "web_ui",
            "name": "Web UI Studio",
            "platform": "React 19 + Vite (Desktop Browser)",
            "role": "Primary Control Plane & Simultaneous IDE",
            "authority": "Full Read / Write Control",
            "transport": "HTTP REST + Full WebSocket (/ws)",
            "persisted_data": (
                "Browser localStorage: active session ID, 5-pane layout state, OCR inspector filters, "
                "chained project/part/file selection, Touch Control opt-in toggle (default OFF), "
                "and Architecture Dashboard startup preference"
            ),
            "capabilities": [
                "Simultaneous 5-Pane Workbench (Explorer, G1–G5 DAG, Live Capture, OCR Inspector, Sandbox IDE) + Verified Lines, Audit & Platform Master",
                "Full Pipeline Orchestration: start/pause/resume/abort G1 Map Scan -> G2 Pre-Capture -> G3 Capture -> G4 Batch OCR -> G5 Sandbox AST build",
                "Live Device Screen Viewport with opt-in Touch Control lock, ADB unlock/framing, and Stall Alert jump links to Map/Part OCR drawers",
                "Context-Aware Unload/Reload Protection Modal & live PostgreSQL/SQLite architecture telemetry",
            ],
        },
        {
            "id": "backend_persistence",
            "name": "FastAPI Backend & Dual-Driver DB",
            "platform": f"Python FastAPI :8000 · Driver: {pg_info['active_driver'].upper()}",
            "role": "Orchestration Engine & Source of Truth",
            "authority": "Authoritative Persistence & ADB Controller",
            "transport": "REST /api/* · Full /ws (Web) · ?lite=1 /ws (Mobile) · ADB/HID",
            "persisted_data": (
                f"PostgreSQL (configured: {pg_info['control_db']} + {pg_info['session_db_prefix']}*, "
                f"status: {'ONLINE' if pg_info['reachable'] else 'OFFLINE -> SQLite WAL fallback'}) · "
                f"Core DB: {core_m['projects']} projects, {core_m['frames']:,} frames, {core_m['document_lines']:,} OCR lines, "
                f"{core_m['vfs_files']:,} VFS files, {core_m['platform_master_files']:,} master files · "
                f"Session DBs: {sess_dbs['total_db_files']} DBs ({sess_dbs['total_size_gb']} GB) + Disk PNG/WebP ({disk_info['total_artifact_mb']} MB)"
            ),
            "capabilities": [
                "Multi-Session Isolation: Control DB (session_registry) + dynamic per-session DBs & per-project prj_* tables with PNG/WebP BLOBs",
                "Dual-Driver Auto-Failover: Seamless PostgreSQL (psycopg pool) with automatic SQLite WAL fallback when Docker Postgres is offline",
                "Data-Driven Stall Monitor: Detects frozen line ranges, gaps & step stalls, dispatches ADB broadcasts to Pixel 8 HUD & Pixel 10 alerts",
                "Lightweight Mobile APIs: Fast <60ms /api/monitor/recent-captures, /api/monitor/frame-ocr, and 60-byte /ws?lite=1 event push",
            ],
        },
        {
            "id": "pixel_8",
            "name": f"Pixel 8 Pro ({'ONLINE' if p8_info['connected'] else 'OFFLINE'})",
            "platform": f"Android {p8_info['android_version'] or '17'} · husky · {p8_info['serial'] or 'Disconnected'}",
            "role": p8_info["role"],
            "authority": "Capture Source Host + Passive Display 0 HUD",
            "transport": "ADB Wireless/USB + Broadcast RPC + HTTP Telemetry",
            "persisted_data": (
                f"On-Device SharedPreferences ({p8_info['persisted_ui_data']['total_prefs_bytes']:,} B): "
                f"rehydrate_monitor_prefs.xml ({p8_info['persisted_ui_data']['monitor_prefs_bytes']:,} B: "
                f"{p8_info['persisted_ui_data']['cached_notifications_count']} cached alerts, "
                f"backend URL, last HUD snapshot) + rehydrate_prefs.xml ({p8_info['persisted_ui_data']['legacy_prefs_bytes']:,} B: "
                f"host, pipeline/engine mode) · Teams/OneDrive markdown source on external display"
            ),
            "capabilities": p8_caps,
        },
        {
            "id": "pixel_10",
            "name": f"Pixel 10 Pro XL ({'ONLINE' if p10_info['connected'] else 'OFFLINE'})",
            "platform": f"Android {p10_info['android_version'] or '17'} · mustang · {p10_info['serial'] or 'Disconnected'}",
            "role": p10_info["role"],
            "authority": "Read-Only Inspector + Alert Triage & Remote File Skip",
            "transport": "ADB Reverse (:8000) / LAN HTTP + /ws?lite=1 + Broadcast RPC",
            "persisted_data": (
                f"On-Device SharedPreferences ({p10_info['persisted_ui_data']['total_prefs_bytes']:,} B): "
                f"rehydrate_monitor_prefs.xml ({p10_info['persisted_ui_data']['monitor_prefs_bytes']:,} B: "
                f"{p10_info['persisted_ui_data']['cached_notifications_count']} local alerts, "
                f"{p10_info['persisted_ui_data']['dismissed_alerts_count']} dismissed, "
                f"{p10_info['persisted_ui_data']['escalated_alerts_count']} escalated, "
                f"last snapshot, backend URL, startup preference) + In-Memory Byte-Budgeted Bitmap LRU (16 MB thumbs / 12 MB HD)"
            ),
            "capabilities": p10_caps,
        },
    ]

    snapshot: Dict[str, Any] = {
        "status": "success",
        "generated_at_iso": datetime.now().isoformat(),
        "elephant_summary": {
            "severity": elephant_severity,
            "title": elephant_title,
            "detail": elephant_detail,
        },
        "backend": backend_info,
        "persistence": {
            "active_driver": pg_info["active_driver"],
            "configured_backend": pg_info["configured_backend"],
            "postgres": pg_info,
            "sqlite": sqlite_info,
            "disk": disk_info,
        },
        "devices": {
            "pixel_8": p8_info,
            "pixel_10": p10_info,
        },
        "interfaces": interfaces,
    }

    with _CACHE_LOCK:
        _CACHED_SNAPSHOT = snapshot
        _CACHED_AT_MONOTONIC = time.monotonic()

    return snapshot
