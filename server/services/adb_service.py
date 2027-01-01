import asyncio, json, re, subprocess, time, logging
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any, List, Tuple
logger = logging.getLogger("adb_service")
import cv2
import numpy as np

from alignment_engine import detect_teams_markdown_alignment
import config

DEVICE_PROFILES = {
    "pixel_10": {
        "id": "pixel_10",
        "displayName": "Pixel 10",
        "friendly_name": "Pixel 10 Pro XL",
        "lines_per_page": 24,
        "scroll_padding_lines": 4,
        "arrow_count_init": 28,
        "arrow_count_step": 28,
        "step_size": 28,
        "default_dpi": 220,
        "display_width": 1920,
        "display_height": 1080,
        "default_display_id": 8,
        "model_keys": ["pixel_10", "mustang", "frankel", "63100"]
    },
    "pixel_8": {
        "id": "pixel_8",
        "displayName": "Pixel 8",
        "friendly_name": "Pixel 8 Pro",
        "lines_per_page": 24,
        "scroll_padding_lines": 4,
        "arrow_count_init": 28,
        "arrow_count_step": 28,
        "step_size": 28,
        "default_dpi": 220,
        "display_width": 1920,
        "display_height": 1080,
        "default_display_id": 11,
        "model_keys": ["pixel_8", "husky", "shiba", "39101"]
    }
}

def _load_device_dedication_from_cache() -> Tuple[str, bool, List[str]]:
    model = "pixel_8"
    disable_fallback = True
    disabled_list: List[str] = ["pixel_10"]
    try:
        cf = Path(__file__).resolve().parent.parent.parent / "scripts" / ".devices_cache.json"
        if cf.exists():
            c = json.loads(cf.read_text())
            if c.get("selected_device_model") in ("pixel_8", "pixel_10"):
                model = c["selected_device_model"]
            else:
                last, p10, p8 = c.get("last_address", ""), c.get("pixel_10_address", ""), c.get("pixel_8_address", "")
                if last and last == p8:
                    model = "pixel_8"
                elif last and last == p10 and not c.get("disable_device_fallback", True):
                    model = "pixel_10"
            if isinstance(c.get("disable_device_fallback"), bool):
                disable_fallback = c["disable_device_fallback"]
            if isinstance(c.get("disabled_devices"), list):
                disabled_list = [str(x).lower() for x in c["disabled_devices"] if str(x).lower() in ("pixel_8", "pixel_10")]
    except Exception:
        pass
    return model, disable_fallback, disabled_list


def save_device_dedication_settings() -> None:
    try:
        cf = Path(__file__).resolve().parent.parent.parent / "scripts" / ".devices_cache.json"
        cdata: Dict[str, Any] = {}
        if cf.exists():
            try:
                cdata = json.loads(cf.read_text())
            except Exception:
                cdata = {}
        cdata["selected_device_model"] = current_device_model
        cdata["disable_device_fallback"] = bool(disable_device_fallback)
        cdata["disabled_devices"] = list(disabled_devices)
        cf.parent.mkdir(parents=True, exist_ok=True)
        cf.write_text(json.dumps(cdata, indent=2))
    except Exception as e:
        logger.warning(f"Failed to persist device dedication settings: {e}")


current_device_model, disable_device_fallback, disabled_devices = _load_device_dedication_from_cache()
target_adb_serial: Optional[str] = None

def _exec_adb_sync(args: List[str], timeout: float = 4.0, text: bool = True) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(
            [(getattr(config, "ADB_PATH", None) or "adb")] + args,
            capture_output=True,
            text=text,
            encoding="utf-8" if text else None,
            errors="replace" if text else None,
            timeout=timeout,
            stdin=subprocess.DEVNULL
        )
    except Exception as e:
        return subprocess.CompletedProcess(
            args=args,
            returncode=-1,
            stdout="" if text else b"",
            stderr=str(e).encode() if not text else str(e)
        )

def _exec_adb_sync_bin(args: List[str], timeout: float = 6.0) -> subprocess.CompletedProcess:
    return _exec_adb_sync(args, timeout=timeout, text=False)

def _extract_png_bytes(data: Optional[bytes]) -> Optional[bytes]:
    if not data: return None
    idx = data.find(b"\x89PNG\r\n\x1a\n")
    return data[idx:] if idx >= 0 else None

def _build_live_zero_gutter_wrap_telemetry() -> Optional[Dict[str, Any]]:
    """Builds live zero-gutter place-stamp telemetry when the desktop viewport is inside a wrapped line."""
    try:
        from services import state
        active_wt = state.orchestration_state.get("active_wrap_telemetry")
        if isinstance(active_wt, dict) and active_wt.get("is_zero_gutter"):
            return active_wt
        al_wt = state.latest_alignment_status.get("wrap_telemetry")
        if isinstance(al_wt, dict) and al_wt.get("is_zero_gutter"):
            return al_wt

        char_mode = bool(
            state.orchestration_state.get("character_tracking_mode")
            or state.latest_alignment_status.get("character_tracking_mode")
        )
        al_first = int(state.latest_alignment_status.get("first_line_number") or 0)
        al_last = int(state.latest_alignment_status.get("last_line_number") or 0)
        if not char_mode and not (al_first > 0 and al_first == al_last):
            return None

        parent_ln = int(
            state.orchestration_state.get("character_tracking_line")
            or al_first
            or state.latest_telemetry.get("current_top_line")
            or 1
        )
        cur_pg = max(1, int(state.latest_telemetry.get("current_page") or len(state.captured_frames) or 1))
        pd_parent = max(1, int(state.orchestration_state.get("live_wrap_pd_from_parent") or 1))
        af_obj = state.latest_telemetry.get("active_codescan_file") or {}
        af_path = str(af_obj.get("path") or af_obj.get("short_name") or "")
        af_name = af_path.replace("\\", "/").split("/")[-1] if af_path else ""
        line_exp_chars = int(af_obj.get("chars") or af_obj.get("size") or 0)
        est_end = pd_parent * 1750
        return {
            "is_zero_gutter": True,
            "parent_line": parent_ln,
            "wrap_subpage": pd_parent,
            "pd_from_parent": pd_parent,
            "pd_from_top": cur_pg,
            "visual_rows_from_parent": pd_parent * 20,
            "step_unit": "PD",
            "overlap_up_arrows": 2,
            "top_text_anchor": str(state.orchestration_state.get("top_text_anchor") or "")[:120],
            "bottom_text_anchor": str(state.orchestration_state.get("bottom_text_anchor") or "")[:120],
            "target_top_text_anchor": str(state.orchestration_state.get("target_top_text_anchor") or "")[:120],
            "est_chars_offset": est_end,
            "est_char_start": max(0, est_end - 1750),
            "est_char_end": est_end,
            "line_expected_chars": line_exp_chars,
            "file_name": af_name,
            "gutter_badge": f"L{parent_ln}+PD{pd_parent}",
            "top_pd_badge": f"PD{cur_pg}",
        }
    except Exception:
        return None


def _png_to_jpeg(
    png_bytes: Optional[bytes],
    quality: int = 80,
    max_dim: int = 1280,
    apply_zero_gutter_stamp: bool = False,
) -> Optional[bytes]:
    if not png_bytes: return None
    img = cv2.imdecode(np.frombuffer(png_bytes, np.uint8), cv2.IMREAD_COLOR)
    if img is None or img.size == 0: return None
    h, w = img.shape[:2]
    if apply_zero_gutter_stamp and h >= 500 and w >= 600:
        try:
            live_wt = _build_live_zero_gutter_wrap_telemetry()
            if live_wt and live_wt.get("is_zero_gutter"):
                from ocr_engine import detect_editor_gutter_geometry
                from services.wrap_gutter_stamp_service import render_zero_gutter_place_stamp
                sc_y = (h / 1080.0) if h < 720 else 1.0
                sc_x = (w / 1920.0) if h < 720 else 1.0
                geom = detect_editor_gutter_geometry(img, scale_x=sc_x, scale_y=sc_y)
                if not geom.get("has_gutter_column") and int(geom.get("bg_gray", 255)) < 68:
                    img, _ = render_zero_gutter_place_stamp(img, live_wt, code_left_x=int(geom.get("code_left_x") or 0))
        except Exception:
            pass
    if max(h, w) > max_dim:
        scale = max_dim / float(max(h, w))
        img = cv2.resize(img, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)
    _, jpg = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, quality])
    return jpg.tobytes()

async def run_adb_shell(cmd_str: str, serial: Optional[str] = None, timeout: float = 5.0) -> Dict[str, Any]:
    ser = await get_active_adb_serial(serial)
    if ser and "mock" in str(ser).lower():
        return {"status": "ok", "stdout": "", "stderr": "", "code": 0}
    cmd = (["-s", ser] if ser else []) + ["shell", cmd_str]
    try:
        res = await asyncio.to_thread(_exec_adb_sync, cmd, timeout)
        return {"status": "ok" if res.returncode == 0 else "error", "stdout": res.stdout, "stderr": res.stderr, "code": res.returncode}
    except Exception as e:
        return {"status": "exception", "error": str(e), "code": -1}

async def list_adb_devices() -> Dict[str, Any]:
    try:
        res = await asyncio.to_thread(_exec_adb_sync, ["devices", "-l"], 3.0)
        devs = []
        cf = Path(__file__).resolve().parent.parent.parent / "scripts" / ".devices_cache.json"
        cdata = {}
        if cf.exists():
            try: cdata = json.loads(cf.read_text())
            except Exception: pass
        env_devs = config.get_device_env_config()
        p8_addr = env_devs["primary"]["address"] or cdata.get("pixel_8_address", "")
        p10_addr = env_devs["secondary"]["address"] or cdata.get("pixel_10_address", "")
        p8_ip = p8_addr.split(":")[0] if ":" in p8_addr else p8_addr
        p10_ip = p10_addr.split(":")[0] if ":" in p10_addr else p10_addr

        for line in res.stdout.splitlines()[1:]:
            line = line.strip()
            if not line or line.startswith("*"): continue
            parts = line.split()
            if len(parts) >= 2:
                model = "unknown"
                for p in parts[2:]:
                    if p.startswith("model:"): model = p.split(":", 1)[1]
                ser = parts[0]
                lower_line = line.lower()
                # Prioritize hardware product/model signatures over stale cache entries
                if any(k in lower_line for k in ["pixel_8", "husky", "shiba"]):
                    model = "Pixel_8"
                    display_name = "Pixel 8"
                elif any(k in lower_line for k in ["pixel_10", "mustang", "frankel"]):
                    model = "Pixel_10"
                    display_name = "Pixel 10"
                elif (p8_addr and ser == p8_addr) or (p8_ip and ser.startswith(p8_ip)):
                    model = "Pixel_8"
                    display_name = "Pixel 8"
                elif (p10_addr and ser == p10_addr) or (p10_ip and ser.startswith(p10_ip)):
                    model = "Pixel_10"
                    display_name = "Pixel 10"
                else:
                    display_name = model.replace("_", " ") if model != "unknown" else ser

                devs.append({"serial": ser, "status": parts[1], "model": model, "displayName": display_name, "raw": line})
        return {"status": "ok", "devices": devs}
    except Exception as e:
        return {"status": "error", "error": str(e), "devices": []}

# Concurrency lock to serialize screencap execution over ADB
_screencap_lock = asyncio.Lock()

# Per-(serial, mode) short-TTL in-memory frame cache to prevent cross-device contamination
_frame_cache: Dict[Tuple[str, str], Dict[str, Any]] = {}

# Per-serial display mapping cache
_display_map_cache: Dict[str, Dict[str, str]] = {}
_display_map_cache_ts: Dict[str, float] = {}
_cached_external_display_id: Dict[str, Tuple[int, float]] = {}

# Active serial cache & reconnect debounce
_active_serial_cache: Optional[str] = None
_active_serial_cache_ts: float = 0.0
_last_reconnect_ts: float = 0.0

# Cached standby frame
_standby_frame_cache: Dict[str, bytes] = {}

def _get_or_create_standby_frame(mode: str = "desktop") -> bytes:
    if mode in _standby_frame_cache:
        return _standby_frame_cache[mode]
    if str(mode).lower() == "phone":
        img = np.zeros((1202, 540, 3), dtype=np.uint8)
        img[:] = (23, 17, 13)  # #0d1117 in BGR
        cv2.putText(img, "PHONE DISPLAY #0", (40, 560), cv2.FONT_HERSHEY_SIMPLEX, 0.75, (157, 255, 0), 2, cv2.LINE_AA)
        cv2.putText(img, "Connecting to Phone View...", (40, 610), cv2.FONT_HERSHEY_SIMPLEX, 0.52, (158, 148, 139), 1, cv2.LINE_AA)
    else:
        img = np.zeros((540, 960, 3), dtype=np.uint8)
        img[:] = (23, 17, 13)  # #0d1117 in BGR
        title = f"REHYDRATE STUDIO  |  {mode.upper()} VIEW"
        sub = "Awaiting live display stream from Android device..."
        cv2.putText(img, title, (60, 250), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (157, 255, 0), 2, cv2.LINE_AA)
        cv2.putText(img, sub, (60, 290), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (158, 148, 139), 1, cv2.LINE_AA)
    _, jpg = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 70])
    frame_bytes = jpg.tobytes()
    _standby_frame_cache[mode] = frame_bytes
    return frame_bytes

async def get_active_adb_serial(requested_serial: Optional[str] = None, force_refresh: bool = False) -> Optional[str]:
    if requested_serial and "mock" in str(requested_serial).lower():
        return requested_serial
    global current_device_model, target_adb_serial, _active_serial_cache, _active_serial_cache_ts, _last_reconnect_ts
    now = time.time()
    if not force_refresh and not requested_serial and _active_serial_cache and (now - _active_serial_cache_ts < 3.5):
        return _active_serial_cache

    try:
        res = await asyncio.to_thread(_exec_adb_sync, ["devices", "-l"], 2.0)
        active = []
        for line in res.stdout.splitlines()[1:]:
            parts = line.strip().split()
            if len(parts) >= 2 and parts[1] == "device":
                model = next((p.split(":", 1)[1] for p in parts[2:] if p.startswith("model:")), "unknown")
                active.append({"serial": parts[0], "model": model, "raw": line.strip()})
        if not active:
            _active_serial_cache = None
            _active_serial_cache_ts = now
            # Debounced auto-reconnect to cached wireless address (at most once every 12s)
            if now - _last_reconnect_ts > 12.0:
                _last_reconnect_ts = now
                cf = Path(__file__).resolve().parent.parent.parent / "scripts" / ".devices_cache.json"
                if cf.exists():
                    try:
                        cdata = json.loads(cf.read_text())
                        pref = cdata.get("last_address") or (cdata.get("pixel_10_address") if "10" in current_device_model.lower() else cdata.get("pixel_8_address"))
                        if pref:
                            cres = await asyncio.to_thread(_exec_adb_sync, ["connect", pref], 2.0)
                            if "connected" in cres.stdout.lower() or "already" in cres.stdout.lower():
                                _active_serial_cache = pref
                                _active_serial_cache_ts = time.time()
                                return pref
                    except Exception:
                        pass
            return None

        found_serial = None
        if requested_serial:
            for dev in active:
                if dev["serial"] == requested_serial or requested_serial in dev["serial"]:
                    return dev["serial"]
            if ":" in requested_serial:
                ip_pfx = requested_serial.split(":")[0]
                for dev in active:
                    if dev["serial"].startswith(ip_pfx):
                        return dev["serial"]
            return None

        pref = "pixel_8" if "8" in current_device_model.lower() else "pixel_10"
        env_devs = config.get_device_env_config()
        p8_keys = ["pixel_8", "husky", "shiba", "39101", "192.168.86.85", "192.168.86.98"]
        p10_keys = ["pixel_10", "mustang", "frankel", "63100", "192.168.86.81", "192.168.86.99"]
        if env_devs["primary"]["host"] and env_devs["primary"]["host"].lower() not in p8_keys:
            p8_keys.append(env_devs["primary"]["host"].lower())
        if env_devs["secondary"]["host"] and env_devs["secondary"]["host"].lower() not in p10_keys:
            p10_keys.append(env_devs["secondary"]["host"].lower())
        keys = p8_keys if pref == "pixel_8" else p10_keys
        other_keys = p10_keys if pref == "pixel_8" else p8_keys

        # Filter out any device models explicitly disabled in Rehydrate (e.g. Pixel 10 reserved for another app)
        filtered_active = []
        for dev in active:
            m_str = (dev["serial"] + " " + dev.get("model", "") + " " + dev.get("raw", "")).lower()
            if "pixel_10" in disabled_devices and any(k in m_str for k in p10_keys):
                continue
            if "pixel_8" in disabled_devices and any(k in m_str for k in p8_keys):
                continue
            filtered_active.append(dev)
        active = filtered_active

        # Prioritize explicit target serial set by user in UI (only if not belonging to the opposite model when fallback disabled)
        if target_adb_serial:
            for dev in active:
                m_str = (dev["serial"] + " " + dev.get("model", "") + " " + dev.get("raw", "")).lower()
                if disable_device_fallback and any(ok in m_str for ok in other_keys):
                    continue
                if dev["serial"] == target_adb_serial or target_adb_serial in dev["serial"]:
                    found_serial = dev["serial"]
                    break
            if not found_serial and ":" in target_adb_serial:
                ip_pfx = target_adb_serial.split(":")[0]
                for dev in active:
                    m_str = (dev["serial"] + " " + dev.get("model", "") + " " + dev.get("raw", "")).lower()
                    if disable_device_fallback and any(ok in m_str for ok in other_keys):
                        continue
                    if dev["serial"].startswith(ip_pfx):
                        found_serial = dev["serial"]
                        break

        # Match preferred device model
        if not found_serial:
            for dev in active:
                m = (dev["serial"] + " " + dev["model"] + " " + dev["raw"]).lower()
                if any(k in m for k in keys):
                    found_serial = dev["serial"]
                    break

        # Only consider fallback to other active devices if disable_device_fallback is False
        if not found_serial and not disable_device_fallback and active:
            found_serial = active[0]["serial"]

        # If preferred model (e.g. Pixel 8) is not yet in active list, try background auto-connect instead of hijacking Pixel 10
        if not found_serial:
            if pref not in disabled_devices and (now - _last_reconnect_ts > 20.0):
                _last_reconnect_ts = now
                reconn = await connect_device_for_model(pref)
                if reconn:
                    _active_serial_cache = reconn
                    _active_serial_cache_ts = time.time()
                    return reconn
            return None

        _active_serial_cache = found_serial
        _active_serial_cache_ts = now
        return found_serial
    except Exception:
        return None

_mdns_cache: Dict[str, Any] = {}
_mdns_cache_ts: float = 0.0

async def discover_mdns_wireless_adb(force_refresh: bool = False) -> Dict[str, Any]:
    """
    Discovers live Wireless Debugging Connect (_adb-tls-connect._tcp) and Pairing (_adb-tls-pairing._tcp)
    endpoints via `adb mdns services` without opening raw TCP port scans that exhaust Windows select() FDs.
    """
    global _mdns_cache, _mdns_cache_ts
    now = time.time()
    if not force_refresh and _mdns_cache and (now - _mdns_cache_ts < 20.0):
        return _mdns_cache

    result: Dict[str, Any] = {
        "pixel_8_connect_address": None,
        "pixel_8_pairing_address": None,
        "pixel_8_service_name": None,
        "pixel_10_connect_address": None,
        "pixel_10_pairing_address": None,
        "pixel_10_service_name": None,
        "services": [],
    }
    try:
        p8_keys = ["pixel_8", "husky", "shiba", "39101", "192.168.86.85"]
        p10_keys = ["pixel_10", "mustang", "frankel", "63100", "192.168.86.81"]

        mdns_res = await asyncio.to_thread(_exec_adb_sync, ["mdns", "services"], 2.5)
        for line in (mdns_res.stdout or "").splitlines():
            ls = line.strip()
            if not ls or ls.lower().startswith("list of"):
                continue
            parts = ls.split()
            if len(parts) < 3:
                continue
            svc_name, svc_type, addr = parts[0], parts[1], parts[-1]
            if ":" not in addr:
                continue
            low = ls.lower()
            dev_model = None
            if any(k in low for k in p8_keys):
                dev_model = "pixel_8"
            elif any(k in low for k in p10_keys):
                dev_model = "pixel_10"

            entry = {
                "service_name": svc_name,
                "service_type": svc_type,
                "address": addr,
                "device_model": dev_model,
            }
            result["services"].append(entry)

            if dev_model == "pixel_8":
                result["pixel_8_service_name"] = svc_name
                if "_adb-tls-pairing._tcp" in svc_type:
                    result["pixel_8_pairing_address"] = addr
                elif "_adb-tls-connect._tcp" in svc_type or "_adb._tcp" in svc_type:
                    result["pixel_8_connect_address"] = addr
            elif dev_model == "pixel_10":
                result["pixel_10_service_name"] = svc_name
                if "_adb-tls-pairing._tcp" in svc_type:
                    result["pixel_10_pairing_address"] = addr
                elif "_adb-tls-connect._tcp" in svc_type or "_adb._tcp" in svc_type:
                    result["pixel_10_connect_address"] = addr

        # Keep .devices_cache.json synchronized with the real _adb-tls-connect._tcp address
        cf = Path(__file__).resolve().parent.parent.parent / "scripts" / ".devices_cache.json"
        if cf.exists() and (result["pixel_8_connect_address"] or result["pixel_10_connect_address"]):
            try:
                cdata = json.loads(cf.read_text())
                changed = False
                if result["pixel_8_connect_address"] and cdata.get("pixel_8_address") != result["pixel_8_connect_address"]:
                    cdata["pixel_8_address"] = result["pixel_8_connect_address"]
                    if current_device_model == "pixel_8":
                        cdata["last_address"] = result["pixel_8_connect_address"]
                    changed = True
                if result["pixel_10_connect_address"] and cdata.get("pixel_10_address") != result["pixel_10_connect_address"]:
                    cdata["pixel_10_address"] = result["pixel_10_connect_address"]
                    changed = True
                if changed:
                    cf.write_text(json.dumps(cdata, indent=2))
            except Exception:
                pass
    except Exception:
        pass

    _mdns_cache = result
    _mdns_cache_ts = now
    return result

async def connect_device_for_model(model_pref: str) -> Optional[str]:
    try:
        keys = ["pixel_10", "mustang", "frankel", "pixel 10", "63100", "192.168.86.81"] if model_pref == "pixel_10" else ["pixel_8", "husky", "shiba", "pixel 8", "39101", "192.168.86.85"]
        res = await asyncio.to_thread(_exec_adb_sync, ["devices", "-l"], 3.0)
        for line in res.stdout.splitlines()[1:]:
            parts = line.strip().split()
            if len(parts) >= 2 and parts[1] == "device" and any(k in line.lower() for k in keys):
                return parts[0]

        mdns_info = await discover_mdns_wireless_adb(force_refresh=True)
        live_connect_addr = mdns_info.get("pixel_10_connect_address") if model_pref == "pixel_10" else mdns_info.get("pixel_8_connect_address")

        cf = Path(__file__).resolve().parent.parent.parent / "scripts" / ".devices_cache.json"
        cached_addr = None
        if cf.exists():
            try:
                cdata = json.loads(cf.read_text())
                cached_addr = cdata.get("pixel_10_address") if model_pref == "pixel_10" else cdata.get("pixel_8_address")
            except Exception:
                pass

        candidates = []
        if live_connect_addr:
            candidates.append(live_connect_addr)
        if cached_addr and cached_addr not in candidates and not cached_addr.endswith(":5555"):
            candidates.append(cached_addr)

        for addr in candidates:
            cres = await asyncio.to_thread(_exec_adb_sync, ["connect", addr], 3.5)
            out_low = (cres.stdout or "").lower()
            if ("connected to" in out_low or "already connected" in out_low) and "failed" not in out_low and "cannot" not in out_low:
                # Verify device is actually online in `adb devices`
                chk = await asyncio.to_thread(_exec_adb_sync, ["devices", "-l"], 2.5)
                for line in (chk.stdout or "").splitlines()[1:]:
                    parts = line.strip().split()
                    if len(parts) >= 2 and parts[1] == "device" and (parts[0] == addr or any(k in line.lower() for k in keys)):
                        return parts[0]
    except Exception as e:
        print(f"Error in connect_device_for_model({model_pref}): {e}")
    return None

def sanitize_input_display_id(display_id: Any) -> Optional[int]:
    """
    Validates and sanitizes display ID for Android /system/bin/input command.
    Android input command only supports 32-bit signed integers and specifically
    logical display IDs (typically 0-255). 64-bit SurfaceFlinger physical IDs
    (e.g., 4613572713243172731) cause NumberFormatException or IllegalArgumentException.
    Returns:
        int if 0 < display_id <= 255, else None
    """
    try:
        if display_id is None:
            return None
        did = int(display_id)
        if 0 < did <= 255:
            return did
        return None
    except (ValueError, TypeError):
        return None

async def detect_external_display_id(serial: Optional[str] = None, force_refresh: bool = False) -> int:
    global current_device_model, _cached_external_display_id
    if serial and "mock" in str(serial).lower():
        return 14
    ser = await get_active_adb_serial(serial)
    if not ser:
        return 8 if ("10" in current_device_model.lower() or "mustang" in current_device_model.lower()) else 4

    now = time.time()
    if not force_refresh and ser in _cached_external_display_id:
        cached_id, ts = _cached_external_display_id[ser]
        if (now - ts) < 30.0:
            return cached_id

    detected_id = None
    res = await run_adb_shell("dumpsys display", ser, timeout=2.5)
    if res.get("status") == "ok" and res.get("stdout"):
        out = res["stdout"]
        # 1. First priority: look for DisplayViewport with type=EXTERNAL
        m = re.search(r'DisplayViewport\{type=EXTERNAL.*?displayId=(\d+)', out)
        if m and 0 < int(m.group(1)) <= 255:
            detected_id = int(m.group(1))
        # 2. Look for DisplayInfo with displayId X ... type EXTERNAL
        if not detected_id:
            m = re.search(r'displayId\s+(\d+).*?type\s+EXTERNAL', out, re.DOTALL)
            if m and 0 < int(m.group(1)) <= 255:
                detected_id = int(m.group(1))
        # 3. Check for any non-zero displayId associated with EXTERNAL
        if not detected_id:
            for line in out.splitlines():
                if "EXTERNAL" in line:
                    m = re.search(r'(?:mDisplayId|displayId)[= ]+(\d+)', line)
                    if m and 0 < int(m.group(1)) <= 255:
                        detected_id = int(m.group(1))
                        break
        # 4. Check which display is actively hosting Teams
        if not detected_id:
            try:
                res_win = await run_adb_shell("dumpsys window windows | grep -E 'Display #[0-9]+|com.microsoft.teams'", ser, timeout=2.0)
                if res_win.get("status") == "ok" and res_win.get("stdout"):
                    cur_disp = None
                    for line in res_win["stdout"].splitlines():
                        m_d = re.search(r'Display #(\d+)', line)
                        if m_d:
                            cur_disp = int(m_d.group(1))
                        if cur_disp and 0 < cur_disp <= 255 and "com.microsoft.teams" in line:
                            detected_id = cur_disp
                            break
            except Exception:
                pass
        # 5. Fallback search for any non-zero display id in dumpsys
        if not detected_id:
            for line in out.splitlines():
                m = re.search(r'(?:mDisplayId|displayId)=(\d+)', line)
                if m and 0 < int(m.group(1)) <= 255:
                    detected_id = int(m.group(1))
                    break

    if detected_id is None:
        detected_id = 8 if ("10" in current_device_model.lower() or "mustang" in current_device_model.lower()) else 4

    _cached_external_display_id[ser] = (detected_id, now)
    return detected_id

async def fetch_current_display_dpi_factor(serial: Optional[str] = None, display_id: Optional[int] = None) -> Tuple[float, int]:
    """
    Fetches the active density/DPI of the external display directly from the phone via ADB right before OCR.
    Parses 'wm density -d <displayId>' output:
      Physical density: 193
      Override density: 120
    Returns:
        (dpi_factor, active_dpi)
    Where:
        dpi_factor = active_dpi / 160.0 (normalized against baseline Android MDPI 160 DPI)
    Example:
        At 120 DPI -> dpi_factor is 0.75
        At 160 DPI -> dpi_factor is 1.0
        At 240 DPI -> dpi_factor is 1.5
    """
    ser = await get_active_adb_serial(serial)
    if not ser:
        return 1.0, 160

    did = display_id if (display_id is not None and display_id > 0) else await detect_external_display_id(ser)
    res = await run_adb_shell(f"wm density -d {did}", ser, timeout=1.8)
    out = res.get("stdout", "") if res.get("status") == "ok" else ""

    active_dpi = 160
    if out:
        if m_ovr := re.search(r'Override density:\s*(\d+)', out):
            active_dpi = int(m_ovr.group(1))
        elif m_phys := re.search(r'Physical density:\s*(\d+)', out):
            val = int(m_phys.group(1))
            if val > 0:
                active_dpi = val

    factor = max(0.4, min(3.0, round(active_dpi / 160.0, 3)))
    return factor, active_dpi


async def detect_surfaceflinger_displays(serial: Optional[str] = None, force_refresh: bool = False) -> Dict[str, str]:
    global _display_map_cache, _display_map_cache_ts
    ser = await get_active_adb_serial(serial)
    if not ser:
        return {}

    now = time.time()
    cached = _display_map_cache.get(ser)
    cached_ts = _display_map_cache_ts.get(ser, 0.0)
    if not force_refresh and cached and (now - cached_ts < (300.0 if "desktop" in cached else 3.0)):
        return cached

    displays = {}
    # 1. SurfaceFlinger display id enumeration
    res = await asyncio.to_thread(_exec_adb_sync, ["-s", ser, "shell", "dumpsys SurfaceFlinger --display-id"], 3.0)
    if res.returncode == 0 and res.stdout:
        for line in res.stdout.splitlines():
            m = re.search(r'Display\s+(\d+)', line)
            if m:
                did = m.group(1)
                if "port=0" in line:
                    displays["phone"] = did
                elif ("port=" in line and "port=0" not in line) or any(k in line.lower() for k in ["hdmi", "usb", "mb16amtr", "external", "display 256"]):
                    displays["desktop"] = did
        all_ids = re.findall(r'Display\s+(\d+)', res.stdout)
        if "phone" not in displays and len(all_ids) > 0:
            displays["phone"] = all_ids[0]
        if "desktop" not in displays and len(all_ids) > 1:
            for d in all_ids:
                if d != displays.get("phone"):
                    displays["desktop"] = d
                    break

    # 2. Check dumpsys display for external DisplayViewport uniqueId (64-bit SurfaceFlinger id)
    if "desktop" not in displays:
        res_disp = await run_adb_shell("dumpsys display", ser, timeout=2.5)
        if res_disp.get("status") == "ok" and res_disp.get("stdout"):
            out = res_disp["stdout"]
            m_vp = re.search(r'DisplayViewport\{type=EXTERNAL.*?uniqueId=\'local:(\d+)\'', out)
            if m_vp:
                displays["desktop"] = m_vp.group(1)
            else:
                m_sp = re.search(r'StablePhysical\{id=(\d+),\s*port=([1-9]\d*)\}', out)
                if m_sp:
                    displays["desktop"] = m_sp.group(1)

    if "phone" not in displays:
        displays["phone"] = "0"

    _display_map_cache[ser] = displays
    _display_map_cache_ts[ser] = now
    return displays

def _update_frame_cache(serial: str, mode: str, png_bytes: bytes):
    _frame_cache[(serial, mode)] = {"bytes": None, "raw_png": png_bytes, "ts": time.time()}

def _get_cached_jpeg(cached: Optional[Dict[str, Any]], quality: int = 75, max_dim: int = 1280, apply_zero_gutter_stamp: bool = False) -> Optional[bytes]:
    if not cached:
        return None
    if cached.get("bytes") and not apply_zero_gutter_stamp:
        return cached["bytes"]
    raw = cached.get("raw_png")
    if raw:
        jpg = _png_to_jpeg(raw, quality=quality, max_dim=max_dim, apply_zero_gutter_stamp=apply_zero_gutter_stamp)
        if jpg:
            if not apply_zero_gutter_stamp:
                cached["bytes"] = jpg
            return jpg
    return cached.get("bytes")

async def _get_cached_jpeg_async(cached: Optional[Dict[str, Any]], quality: int = 75, max_dim: int = 1280, apply_zero_gutter_stamp: bool = False) -> Optional[bytes]:
    if not cached:
        return None
    if cached.get("bytes") and not apply_zero_gutter_stamp:
        return cached["bytes"]
    raw = cached.get("raw_png")
    if raw:
        jpg = await asyncio.to_thread(_png_to_jpeg, raw, quality, max_dim, apply_zero_gutter_stamp)
        if jpg:
            if not apply_zero_gutter_stamp:
                cached["bytes"] = jpg
            return jpg
    return cached.get("bytes")


async def capture_external_screenshot(serial: Optional[str] = None, max_cache_age_s: float = 0.35, bypass_lock: bool = True) -> Optional[bytes]:
    ser = await get_active_adb_serial(serial)
    if not ser:
        return None
    if ser and "mock" in str(ser).lower():
        return _get_or_create_standby_frame("desktop")

    cache_key = (ser, "desktop")
    now = time.time()
    cached = _frame_cache.get(cache_key)
    if cached and cached.get("raw_png") and (now - cached.get("ts", 0.0) < max_cache_age_s):
        return cached["raw_png"]

    acquired_lock = False
    if not bypass_lock:
        try:
            await asyncio.wait_for(_screencap_lock.acquire(), timeout=0.08)
            acquired_lock = True
            cached = _frame_cache.get(cache_key)
            if cached and cached.get("raw_png") and (time.time() - cached.get("ts", 0.0) < max_cache_age_s):
                return cached["raw_png"]
        except asyncio.TimeoutError:
            if cached and cached.get("raw_png"):
                return cached["raw_png"]

    try:
        # Fast-path: use in-memory known desktop display ID without calling dumpsys
        known_id = _display_map_cache.get(ser, {}).get("desktop")
        if not known_id:
            from services import state as app_state
            known_id = app_state.latest_telemetry.get("capture_telemetry", {}).get("display_id")

        if not known_id or str(known_id) in ("0", "phone"):
            disp_map = await detect_surfaceflinger_displays(ser)
            known_id = disp_map.get("desktop")

        # 1. Try detected external display via known SurfaceFlinger or display ID
        if known_id and str(known_id) not in ("0", "phone"):
            cmd = ["-s", ser, "exec-out", "screencap", "-d", str(known_id), "-p"]
            cap = await asyncio.to_thread(_exec_adb_sync_bin, cmd, 3.0)
            if cap.returncode == 0 and (png_bytes := _extract_png_bytes(cap.stdout)):
                from services import state as app_state
                app_state.latest_telemetry.setdefault("capture_telemetry", {})["display_id"] = str(known_id)
                _update_frame_cache(ser, "desktop", png_bytes)
                return png_bytes
            else:
                # If cached ID failed, refresh display mapping once
                disp_map = await detect_surfaceflinger_displays(ser, force_refresh=True)
                known_id = disp_map.get("desktop")
                if known_id and str(known_id) not in ("0", "phone"):
                    cmd = ["-s", ser, "exec-out", "screencap", "-d", str(known_id), "-p"]
                    cap = await asyncio.to_thread(_exec_adb_sync_bin, cmd, 3.0)
                    if cap.returncode == 0 and (png_bytes := _extract_png_bytes(cap.stdout)):
                        from services import state as app_state
                        app_state.latest_telemetry.setdefault("capture_telemetry", {})["display_id"] = str(known_id)
                        _update_frame_cache(ser, "desktop", png_bytes)
                        return png_bytes

        # 2. Check other active SurfaceFlinger displays if any (excluding phone display)
        res = await asyncio.to_thread(_exec_adb_sync, ["-s", ser, "shell", "dumpsys SurfaceFlinger --display-id"], 2.0)
        if res.returncode == 0 and res.stdout:
            all_ids = re.findall(r'Display\s+(\d+)', res.stdout)
            phone_id = _display_map_cache.get(ser, {}).get("phone", "0")
            for did in all_ids:
                if did != phone_id and did != known_id:
                    cmd = ["-s", ser, "exec-out", "screencap", "-d", str(did), "-p"]
                    cap = await asyncio.to_thread(_exec_adb_sync_bin, cmd, 2.0)
                    if cap.returncode == 0 and (png_bytes := _extract_png_bytes(cap.stdout)):
                        if ser not in _display_map_cache:
                            _display_map_cache[ser] = {}
                        _display_map_cache[ser]["desktop"] = str(did)
                        _update_frame_cache(ser, "desktop", png_bytes)
                        return png_bytes

        # Never fall back to internal phone screen (display 0) for desktop mode!
        if cached and cached.get("raw_png") and (time.time() - cached.get("ts", 0.0) < 5.0):
            return cached["raw_png"]
        return None
    finally:
        if acquired_lock:
            _screencap_lock.release()


_phone_ui_xml_cache: Dict[str, Dict[str, Any]] = {}
_phone_ui_refresh_lock: Dict[str, bool] = {}
_phone_last_wake_ts: Dict[str, float] = {}


async def _refresh_phone_ui_xml_async(serial: str) -> Optional[str]:
    """
    Asynchronously refreshes the Display #0 UIAutomator XML hierarchy in `/sdcard/uidump.xml`
    without blocking the MJPEG stream loop.
    """
    if _phone_ui_refresh_lock.get(serial):
        return _phone_ui_xml_cache.get(serial, {}).get("xml")
    _phone_ui_refresh_lock[serial] = True
    try:
        now = time.time()
        if now - _phone_last_wake_ts.get(serial, 0.0) > 3.5:
            _phone_last_wake_ts[serial] = now
            await run_adb_shell("input -d 0 keyevent 224", serial, timeout=1.5)
        res = await run_adb_shell(
            "uiautomator dump /sdcard/uidump.xml >/dev/null 2>&1 && cat /sdcard/uidump.xml",
            serial,
            timeout=6.0,
        )
        out = res.get("stdout", "") or ""
        idx = out.find("<?xml")
        if idx >= 0:
            xml_str = out[idx:]
            _phone_ui_xml_cache[serial] = {"xml": xml_str, "ts": time.time()}
            return xml_str
    except Exception:
        pass
    finally:
        _phone_ui_refresh_lock[serial] = False
    return _phone_ui_xml_cache.get(serial, {}).get("xml")


def _render_phone_ui_hierarchy_canvas(xml_str: str, width: int = 1080, height: int = 2404) -> np.ndarray:
    """
    Renders a crisp, pixel-accurate 1080x2404 visual representation of Display #0 from its
    live UIAutomator XML hierarchy when Android SurfaceFlinger redacts a FLAG_SECURE window
    (such as SystemUI NotificationShade / Keyguard Bouncer) to black in `screencap`.
    """
    import xml.etree.ElementTree as ET

    canvas = np.zeros((height, width, 3), dtype=np.uint8)
    canvas[:] = (28, 20, 14)  # Deep Material Dark background (#0e141c in BGR)

    # Top status banner
    cv2.rectangle(canvas, (0, 0), (width, 145), (38, 28, 18), -1)
    cv2.putText(
        canvas,
        "PHONE DISPLAY #0  |  LIVE UI MIRROR",
        (48, 56),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.92,
        (157, 255, 0),
        2,
        cv2.LINE_AA,
    )
    xml_low = (xml_str or "").lower()
    if "pin_pad_grid" in xml_low or "pinentry" in xml_low or "keyguard_bouncer" in xml_low:
        sub_banner = "ANDROID OS LOCKSCREEN  |  PHONE UNLOCK PIN = 1213 (NEVER 2992)"
        sub_color = (80, 210, 255)
    elif "access teams" in xml_low or "biometric" in xml_low or "fingerprint sensor" in xml_low:
        sub_banner = "TEAMS BIOMETRIC PROMPT  |  DISMISS -> TEAMS PASSCODE = 2992"
        sub_color = (255, 195, 80)
    else:
        sub_banner = "SECURE SURFACE MIRROR  |  PHONE PIN: 1213  |  TEAMS PIN: 2992"
        sub_color = (200, 210, 220)
    cv2.putText(
        canvas,
        sub_banner,
        (48, 112),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.72,
        sub_color,
        2,
        cv2.LINE_AA,
    )

    if not xml_str or "<?xml" not in xml_str:
        cv2.putText(
            canvas,
            "Waking Phone Screen (Display #0)...",
            (180, height // 2),
            cv2.FONT_HERSHEY_SIMPLEX,
            1.1,
            (220, 210, 200),
            2,
            cv2.LINE_AA,
        )
        cv2.rectangle(canvas, (390, height - 56), (690, height - 42), (235, 235, 235), -1)
        return canvas

    try:
        idx = xml_str.find("<?xml")
        root = ET.fromstring(xml_str[idx:])
        b_re = re.compile(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]")

        for el in root.iter("node"):
            b_str = el.attrib.get("bounds", "")
            m = b_re.search(b_str)
            if not m:
                continue
            x1, y1, x2, y2 = int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4))
            bw, bh = x2 - x1, y2 - y1
            if bw <= 4 or bh <= 4:
                continue

            rid = el.attrib.get("resource-id", "") or ""
            txt = (el.attrib.get("text", "") or "").strip()
            desc = (el.attrib.get("content-desc", "") or "").strip()
            cls = el.attrib.get("class", "") or ""
            clickable = el.attrib.get("clickable", "false") == "true"

            # 1. PIN Entry Field
            if "pinEntry" in rid:
                cv2.rectangle(canvas, (x1, y1), (x2, y2), (48, 36, 24), -1)
                cv2.rectangle(canvas, (x1, y1), (x2, y2), (248, 189, 56), 3)
                display_pin = "* " * len(txt) if txt else "PIN Entry Area"
                font_scale = 1.6 if txt else 1.05
                color = (255, 255, 255) if txt else (170, 160, 150)
                (tw, th), _ = cv2.getTextSize(display_pin.strip(), cv2.FONT_HERSHEY_SIMPLEX, font_scale, 2)
                tx = x1 + max(16, (bw - tw) // 2)
                ty = y1 + (bh + th) // 2
                cv2.putText(canvas, display_pin.strip(), (tx, ty), cv2.FONT_HERSHEY_SIMPLEX, font_scale, color, 2, cv2.LINE_AA)
                continue

            # 2. Clickable Keypad / Action Buttons
            if clickable and bw < int(width * 0.85) and bh < 360:
                is_enter = "key_enter" in rid or desc.lower() == "enter"
                is_del = "delete_button" in rid or desc.lower() == "delete"
                fill_bgr = (180, 105, 35) if is_enter else ((52, 42, 34) if not is_del else (48, 38, 48))
                border_bgr = (255, 190, 90) if is_enter else (95, 80, 68)
                pad = 8
                cv2.rectangle(canvas, (x1 + pad, y1 + pad), (x2 - pad, y2 - pad), fill_bgr, -1)
                cv2.rectangle(canvas, (x1 + pad, y1 + pad), (x2 - pad, y2 - pad), border_bgr, 2)

                label = txt or desc
                if is_enter and not txt:
                    label = "ENTER"
                elif is_del and not txt:
                    label = "DEL"
                if label:
                    f_scale = 1.9 if len(label) == 1 else (1.05 if len(label) <= 9 else 0.85)
                    thick = 3 if len(label) == 1 else 2
                    (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, f_scale, thick)
                    tx = x1 + max(10, (bw - tw) // 2)
                    ty = y1 + (bh + th) // 2
                    cv2.putText(canvas, label, (tx, ty), cv2.FONT_HERSHEY_SIMPLEX, f_scale, (250, 250, 250), thick, cv2.LINE_AA)
                continue

            # 3. Non-button Text Labels (e.g. "Enter PIN", "Added security required...", Clock, etc.)
            if txt and "Button" not in cls:
                f_scale = 1.45 if bh > 75 and len(txt) <= 16 else 0.92
                thick = 2
                words = txt.split()
                lines: List[str] = []
                cur = ""
                max_w = max(240, bw - 80)
                for w_tok in words:
                    cand = f"{cur} {w_tok}".strip()
                    (tw, _), _ = cv2.getTextSize(cand, cv2.FONT_HERSHEY_SIMPLEX, f_scale, thick)
                    if tw <= max_w or not cur:
                        cur = cand
                    else:
                        lines.append(cur)
                        cur = w_tok
                if cur:
                    lines.append(cur)

                line_h = int(42 * f_scale)
                total_h = len(lines) * line_h
                start_y = y1 + max(32, (bh - total_h) // 2 + int(28 * f_scale))
                for i, ln_str in enumerate(lines[:3]):
                    (tw, _), _ = cv2.getTextSize(ln_str, cv2.FONT_HERSHEY_SIMPLEX, f_scale, thick)
                    tx = x1 + max(24, (bw - tw) // 2)
                    ty = min(height - 20, start_y + i * line_h)
                    cv2.putText(canvas, ln_str, (tx, ty), cv2.FONT_HERSHEY_SIMPLEX, f_scale, (240, 244, 248), thick, cv2.LINE_AA)
    except Exception:
        pass

    # Bottom navigation gesture pill
    cv2.rectangle(canvas, (390, height - 56), (690, height - 42), (235, 235, 235), -1)
    return canvas


async def capture_phone_screenshot(serial: Optional[str] = None, max_cache_age_s: float = 0.35, bypass_lock: bool = True) -> Optional[bytes]:
    """
    Explicitly captures a screenshot from the internal phone display (Display #0),
    keeping it strictly isolated from the external desktop display frame cache.
    If Display #0 is dimmed or showing a FLAG_SECURE surface (such as the SystemUI
    NotificationShade / Keyguard Bouncer which SurfaceFlinger redacts to black),
    wakes Display #0 and renders the live Display #0 UI hierarchy so the phone screen
    is always visible when selected.
    """
    ser = await get_active_adb_serial(serial)
    if not ser:
        return None
    if ser and "mock" in str(ser).lower():
        return _get_or_create_standby_frame("phone")

    cache_key = (ser, "phone")
    now = time.time()
    cached = _frame_cache.get(cache_key)
    if cached and cached.get("raw_png") and (now - cached.get("ts", 0.0) < max_cache_age_s):
        return cached["raw_png"]

    acquired_lock = False
    if not bypass_lock:
        try:
            await asyncio.wait_for(_screencap_lock.acquire(), timeout=0.08)
            acquired_lock = True
        except asyncio.TimeoutError:
            if cached and cached.get("raw_png"):
                return cached["raw_png"]

    try:
        # Keep phone screen awake while Phone Mirror View is actively polled
        if now - _phone_last_wake_ts.get(ser, 0.0) > 4.0:
            _phone_last_wake_ts[ser] = now
            asyncio.create_task(run_adb_shell("input -d 0 keyevent 224", ser, timeout=1.5))

        # Fast-path: use cached SurfaceFlinger physical display ID for Display #0 (phone)
        phone_id = _display_map_cache.get(ser, {}).get("phone")
        if not phone_id or len(str(phone_id)) <= 4:
            disp_map = await detect_surfaceflinger_displays(ser)
            phone_id = disp_map.get("phone", "0")

        cmd = (
            ["-s", ser, "exec-out", "screencap", "-d", str(phone_id), "-p"]
            if (phone_id and len(str(phone_id)) > 4)
            else ["-s", ser, "exec-out", "screencap", "-d", "0", "-p"]
        )
        res = await asyncio.to_thread(_exec_adb_sync_bin, cmd, 4.5)
        if res.returncode != 0 or not res.stdout:
            res = await asyncio.to_thread(_exec_adb_sync_bin, ["-s", ser, "exec-out", "screencap", "-p"], 4.0)
        if res.returncode == 0 and (png_bytes := _extract_png_bytes(res.stdout)):
            # Check if SurfaceFlinger redacted Display #0 due to FLAG_SECURE (mean < 2.2 above navbar)
            try:
                img = cv2.imdecode(np.frombuffer(png_bytes, np.uint8), cv2.IMREAD_COLOR)
                if img is not None and img.size > 0:
                    h, w = img.shape[:2]
                    upper_mean = float(np.mean(img[: int(h * 0.90), :]))
                    if upper_mean < 2.2:
                        cached_xml_entry = _phone_ui_xml_cache.get(ser)
                        xml_str = cached_xml_entry.get("xml", "") if cached_xml_entry else ""
                        xml_age = (now - cached_xml_entry.get("ts", 0.0)) if cached_xml_entry else 999.0
                        if not xml_str:
                            cat_res = await run_adb_shell("cat /sdcard/uidump.xml", ser, timeout=1.2)
                            cat_out = cat_res.get("stdout", "") or ""
                            if "<?xml" in cat_out:
                                xml_str = cat_out[cat_out.find("<?xml") :]
                                _phone_ui_xml_cache[ser] = {"xml": xml_str, "ts": now - 1.5}
                        if xml_age > 12.0 and not _phone_ui_refresh_lock.get(ser):
                            asyncio.create_task(_refresh_phone_ui_xml_async(ser))
                        synth_img = _render_phone_ui_hierarchy_canvas(xml_str, width=w or 1080, height=h or 2404)
                        ok_enc, enc_buf = cv2.imencode(".png", synth_img)
                        if ok_enc:
                            png_bytes = enc_buf.tobytes()
            except Exception:
                pass

            _update_frame_cache(ser, "phone", png_bytes)
            return png_bytes
        if cached and cached.get("raw_png"):
            return cached["raw_png"]
        return None
    finally:
        if acquired_lock:
            _screencap_lock.release()


async def capture_display_screenshot(
    target_display: str = "desktop",
    serial: Optional[str] = None,
    display_id: Optional[int] = None,
    max_cache_age_s: float = 0.35,
    bypass_lock: bool = True,
) -> Optional[bytes]:
    """
    Explicitly controls which display ('desktop' vs 'phone' or numeric display_id) screenshots
    are obtained from, preventing cross-display capture ambiguity when controlling dual screens.
    """
    mode = str(target_display or "desktop").strip().lower()
    if display_id is not None and int(display_id) == 0:
        mode = "phone"
    elif display_id is not None and int(display_id) > 0:
        mode = "desktop"

    try:
        from services import state as app_state
        app_state.latest_telemetry["active_capture_display"] = {
            "target": mode,
            "display_id": int(display_id) if display_id is not None else (0 if mode == "phone" else app_state.latest_telemetry.get("capture_telemetry", {}).get("display_id")),
            "ts": time.time(),
        }
    except Exception:
        pass

    if mode == "phone":
        return await capture_phone_screenshot(serial=serial, max_cache_age_s=max_cache_age_s, bypass_lock=bypass_lock)
    return await capture_external_screenshot(serial=serial, max_cache_age_s=max_cache_age_s, bypass_lock=bypass_lock)


async def direct_hid_to_display(
    serial: Optional[str] = None,
    target_mode: str = "desktop",
    ext_display_id: Optional[int] = None,
    focus_coords: Optional[List[int]] = None,
) -> Dict[str, Any]:
    """
    Explicitly directs Mouse and Keyboard HID routing between the Phone screen (Display #0)
    and Desktop Mode screen (External Display #ext_id).
      - When target_mode == 'desktop':
          * Routes mouse pointer & hardware keyboard focus to ext_id
          * Suppresses on-screen soft keyboard (show_ime_with_hard_keyboard=0)
          * Updates kiosk_state['mouse_display_id'] = ext_id
      - When target_mode == 'phone':
          * Routes focus to Display #0 without tapping arbitrary phone app search bars
          * Restores phone on-screen keyboard (show_ime_with_hard_keyboard=1)
          * Updates kiosk_state['mouse_display_id'] = 0
    """
    ser = await get_active_adb_serial(serial)
    mode = "phone" if str(target_mode or "").strip().lower() in ("phone", "0", "mobile") else "desktop"
    actions: List[str] = []

    if not ser or "mock" in str(ser).lower():
        return {"status": "mock", "mode": mode, "display_id": 0 if mode == "phone" else (ext_display_id or 2), "actions": actions}

    ext_id = ext_display_id if (ext_display_id and ext_display_id > 0) else await detect_external_display_id(ser)
    target_disp_id = 0 if mode == "phone" else (ext_id or 0)

    if mode == "desktop" and target_disp_id > 0:
        # Avoid y=40 (Android Desktop top DragResizeInputListener border [28..42]); use safe interior header area
        fx, fy = (int(focus_coords[0]), int(focus_coords[1])) if (focus_coords and len(focus_coords) >= 2) else (360, 140)
        await run_adb_shell(
            f"settings put secure show_ime_with_hard_keyboard 0; "
            f"input -d {target_disp_id} mouse tap {fx} {fy} >/dev/null 2>&1",
            ser,
            timeout=2.0,
        )
        actions.append(f"Directed mouse & keyboard HID to desktop display #{target_disp_id} at ({fx}, {fy})")
    else:
        target_disp_id = 0
        if focus_coords and len(focus_coords) >= 2:
            fx, fy = int(focus_coords[0]), int(focus_coords[1])
            await run_adb_shell(
                f"input -d 0 keyevent 224; settings put secure show_ime_with_hard_keyboard 1; "
                f"input touchscreen -d 0 tap {fx} {fy} >/dev/null 2>&1",
                ser,
                timeout=2.5,
            )
            actions.append(f"Directed HID to phone display #0 at ({fx}, {fy})")
        else:
            await run_adb_shell("input -d 0 keyevent 224; settings put secure show_ime_with_hard_keyboard 1", ser, timeout=2.0)
            actions.append("Directed HID to phone display #0 (woke Display #0 and restored phone soft IME)")
        if (ser, "phone") in _frame_cache:
            _frame_cache[(ser, "phone")]["ts"] = 0.0
        asyncio.create_task(_refresh_phone_ui_xml_async(ser))

    try:
        from services import kiosk_service, state as app_state
        kiosk_service.kiosk_state["mouse_display_id"] = target_disp_id
        app_state.latest_telemetry["hid_target_display"] = {
            "mode": mode,
            "display_id": target_disp_id,
            "ts": time.time(),
        }
    except Exception:
        pass

    return {
        "status": "ok",
        "mode": mode,
        "display_id": target_disp_id,
        "actions": actions,
    }

_phone_screencap_lock = asyncio.Lock()


async def capture_screen(mode: str = "desktop", serial: Optional[str] = None, quality: int = 80, max_dim: int = 1280) -> Optional[bytes]:
    ser = await get_active_adb_serial(serial)
    if not ser:
        return _get_or_create_standby_frame(mode)

    cache_key = (ser, mode)
    now = time.time()
    cache_ttl = 0.15 if mode == "phone" else 0.5
    stamp_desktop = (mode == "desktop")
    # Fast-path cache check: return fresh frame if captured within cache_ttl
    cached = _frame_cache.get(cache_key)
    if cached and (now - cached.get("ts", 0.0) < cache_ttl):
        jpg = _get_cached_jpeg(cached, quality=quality, max_dim=max_dim, apply_zero_gutter_stamp=stamp_desktop)
        if jpg:
            return jpg

    active_lock = _phone_screencap_lock if mode == "phone" else _screencap_lock
    lock_timeout = 1.5 if mode == "phone" else 0.08
    acquired = False
    try:
        await asyncio.wait_for(active_lock.acquire(), timeout=lock_timeout)
        acquired = True
    except asyncio.TimeoutError:
        # If lock is held, return cached frame immediately
        if cached:
            jpg = await _get_cached_jpeg_async(cached, quality=quality, max_dim=max_dim, apply_zero_gutter_stamp=stamp_desktop)
            if jpg:
                return jpg
        return _get_or_create_standby_frame(mode)

    try:
        # Re-check cache inside lock
        cached = _frame_cache.get(cache_key)
        if cached and (time.time() - cached.get("ts", 0.0) < cache_ttl):
            jpg = await _get_cached_jpeg_async(cached, quality=quality, max_dim=max_dim, apply_zero_gutter_stamp=stamp_desktop)
            if jpg:
                return jpg

        if mode == "desktop":
            raw_bytes = await capture_external_screenshot(ser, bypass_lock=True)
            if raw_bytes:
                cached = _frame_cache.get(cache_key)
                if cached:
                    jpg = await _get_cached_jpeg_async(cached, quality=quality, max_dim=max_dim, apply_zero_gutter_stamp=True)
                    if jpg:
                        return jpg
                jpg = await asyncio.to_thread(_png_to_jpeg, raw_bytes, quality, max_dim, True)
                if jpg:
                    _frame_cache[cache_key] = {"bytes": jpg, "raw_png": raw_bytes, "ts": time.time()}
                    return jpg
        else:  # mode == "phone"
            raw_bytes = await capture_phone_screenshot(ser, max_cache_age_s=0.0, bypass_lock=True)
            if raw_bytes:
                cached = _frame_cache.get(cache_key)
                if cached:
                    jpg = await _get_cached_jpeg_async(cached, quality=quality, max_dim=max_dim)
                    if jpg:
                        return jpg
                jpg = await asyncio.to_thread(_png_to_jpeg, raw_bytes, quality, max_dim)
                if jpg:
                    _frame_cache[cache_key] = {"bytes": jpg, "raw_png": raw_bytes, "ts": time.time()}
                    return jpg
    finally:
        if acquired:
            active_lock.release()

    # If capture failed on this frame, return previous cached frame or standby frame
    if cached:
        jpg = await _get_cached_jpeg_async(cached, quality=quality, max_dim=max_dim)
        if jpg:
            return jpg
    return _get_or_create_standby_frame(mode)

PIN_FAILURE_OR_LOCKOUT_PHRASES = (
    "incorrectpin",
    "pinisincorrect",
    "pinwasincorrect",
    "pinincorrect",
    "wrongpin",
    "invalidpin",
    "invalidworkpin",
    "pleaseenteravalidpin",
    "reenteryourpin",
    "pindoesnotmatch",
    "pindoesn'tmatch",
    "tryagain",
    "attemptsremaining",
    "attemptsleft",
    "attemptremaining",
    "attemptleft",
    "toomanyattempts",
    "toomanyincorrect",
    "lockedout",
    "accountlocked",
    "pinlocked",
    "wiped",
    "resetpin",
    "resetyourpin",
    "contactyourit",
    "contactyouradmin",
    "maximumnumberof",
    "invalidpasscode",
    "incorrectpasscode",
    "wrongpasscode",
    "unabletoverifypin",
)

CORPORATE_PORTAL_OR_INTUNE_PHRASES = (
    "managedbyyourorganization",
    "companyportal",
    "corporateportal",
    "intune",
    "forgotyourpin",
    "forgotpin",
    "needtochangeit",
    "trustage",
    "workprofile",
    "accessteams",
    "verifyyouridentity",
    "enterworkpin",
    "organization",
)

BIOMETRIC_PROMPT_PHRASES = (
    "touchthefingerprintsensor",
    "touchfingerprintsensor",
    "usefingerprint",
    "verifyit'syou",
    "verifyitsyou",
    "verifyyouridentity",
    "confirmyouridentity",
    "fingerprint",
    "biometric",
    "unlockwithfingerprint",
    "useyourfingerprint",
    "scanyourfingerprint",
    "placeyourfinger",
    "confirmwithfingerprint",
    "accessteams",
)

# Canonical dual-display Teams authentication screen states
TEAMS_SCREEN_STATE_CLEAR = "clear"
TEAMS_SCREEN_STATE_DESKTOP_PIN_NEEDED_WHITE = "desktop_teams_pin_needed_white"
TEAMS_SCREEN_STATE_PHONE_FINGERPRINT_PROMPT = "phone_fingerprint_biometric_prompt"
TEAMS_SCREEN_STATE_DESKTOP_ALL_WHITE_PIN_PROMPT = "desktop_teams_all_white_pin_prompt"
TEAMS_SCREEN_STATE_DESKTOP_INCORRECT_PIN = "desktop_teams_incorrect_pin"
TEAMS_SCREEN_STATE_USERNAME_PASSWORD = "username_password"

TEAMS_SCREEN_STATE_LABELS: Dict[str, str] = {
    TEAMS_SCREEN_STATE_CLEAR: "No Auth Prompt (Ready)",
    TEAMS_SCREEN_STATE_DESKTOP_PIN_NEEDED_WHITE: "Desktop Mode Teams PIN Needed (All Whited Out)",
    TEAMS_SCREEN_STATE_PHONE_FINGERPRINT_PROMPT: "Phone Fingerprint Prompt (Biometric)",
    TEAMS_SCREEN_STATE_DESKTOP_ALL_WHITE_PIN_PROMPT: "All-White Teams PIN Prompt",
    TEAMS_SCREEN_STATE_DESKTOP_INCORRECT_PIN: "All-White Teams Response: Incorrect PIN",
    TEAMS_SCREEN_STATE_USERNAME_PASSWORD: "Microsoft Sign-In / Password / MFA",
}

_HID_DIGIT_KEYCODES: Dict[str, int] = {
    "0": 7, "1": 8, "2": 9, "3": 10, "4": 11,
    "5": 12, "6": 13, "7": 14, "8": 15, "9": 16,
}


def _normalize_auth_ocr_nospace(raw: str) -> str:
    """Normalizes OCR text (no whitespace) while repairing common digit/letter confusables for PIN/biometric phrases."""
    s = re.sub(r"[^a-z0-9']", "", str(raw or "").lower())
    s = s.replace("inc0rrect", "incorrect").replace("lncorrect", "incorrect").replace("1ncorrect", "incorrect")
    s = s.replace("wr0ng", "wrong")
    s = s.replace("f1ngerpr1nt", "fingerprint").replace("flngerprint", "fingerprint").replace("fingerpr1nt", "fingerprint")
    s = s.replace("p1n", "pin").replace("pln", "pin")
    return s


def _build_hid_pin_entry_shell_cmd(display_arg: str, pin_str: str, focus_xy: Tuple[int, int]) -> str:
    """
    Builds a deterministic single-submission HID keyboard command for entering the Teams PIN
    and pressing HID Enter (KEYCODE_ENTER=66) ONCE — never sending a redundant OK tap that could
    trigger a second attempt.
    """
    px, py = int(focus_xy[0]), int(focus_xy[1])
    clean_pin = str(pin_str or "").strip()
    cmds = [f"input {display_arg} tap {px} {py}", "sleep 0.18"]
    if clean_pin and all(ch in _HID_DIGIT_KEYCODES for ch in clean_pin):
        for ch in clean_pin:
            cmds.append(f"input {display_arg} keyevent {_HID_DIGIT_KEYCODES[ch]}")
            cmds.append("sleep 0.07")
    elif clean_pin:
        cmds.append(f"input {display_arg} text {clean_pin}")
    cmds.append("sleep 0.20")
    cmds.append(f"input {display_arg} keyevent 66")
    return "; ".join(cmds)


_teams_pin_lockout_guard: Dict[str, Any] = {
    "locked": False,
    "attempts_this_incident": 0,
    "max_auto_attempts": 1,
    "last_attempt_ts": None,
    "last_outcome": "idle",
    "last_display_target": None,
    "last_screen_state": TEAMS_SCREEN_STATE_CLEAR,
    "failure_reason": None,
    "error_text_detected": None,
    "can_auto_retry": True,
}


def _sync_teams_pin_guard_to_state() -> Dict[str, Any]:
    snap = dict(_teams_pin_lockout_guard)
    snap["can_auto_retry"] = (
        not bool(snap.get("locked", False))
        and int(snap.get("attempts_this_incident", 0)) < max(1, int(snap.get("max_auto_attempts", 1)))
    )
    try:
        from services import state
        state.orchestration_state["teams_pin_lockout_guard"] = dict(snap)
        if "troubleshoot_recovery" in state.dag_state.get("nodes", {}):
            state.dag_state["nodes"]["troubleshoot_recovery"]["teams_pin_guard"] = dict(snap)
    except Exception:
        pass
    return snap


def get_teams_pin_lockout_guard() -> Dict[str, Any]:
    return _sync_teams_pin_guard_to_state()


def reset_teams_pin_lockout_guard(reason: str = "Manual reset") -> Dict[str, Any]:
    _teams_pin_lockout_guard.update({
        "locked": False,
        "attempts_this_incident": 0,
        "last_outcome": "reset",
        "last_screen_state": TEAMS_SCREEN_STATE_CLEAR,
        "failure_reason": None,
        "error_text_detected": None,
        "can_auto_retry": True,
        "last_reset_reason": reason,
        "last_reset_ts": datetime.now().isoformat(),
    })
    try:
        from services import state
        state.orchestration_state["teams_pin_incorrect_halted"] = False
        if state.orchestration_state.get("halted_node_id") == "troubleshoot_recovery":
            state.orchestration_state["pipeline_halted_unexpectedly"] = False
            state.orchestration_state["manual_attention_required"] = False
            state.orchestration_state["halted_node_id"] = None
            state.orchestration_state["halt_reason"] = None
            if str(state.orchestration_state.get("status") or "").upper() == "HALTED":
                state.orchestration_state["status"] = "IDLE"
    except Exception:
        pass
    return _sync_teams_pin_guard_to_state()


def _trip_teams_pin_lockout_guard(
    reason: str,
    outcome: str = "failed_pin_rejected",
    display_target: Optional[str] = None,
    error_text: Optional[str] = None,
    screen_state: str = TEAMS_SCREEN_STATE_DESKTOP_INCORRECT_PIN,
) -> Dict[str, Any]:
    _teams_pin_lockout_guard.update({
        "locked": True,
        "last_outcome": outcome,
        "last_display_target": display_target or _teams_pin_lockout_guard.get("last_display_target"),
        "last_screen_state": screen_state,
        "failure_reason": reason,
        "error_text_detected": error_text,
        "can_auto_retry": False,
        "last_attempt_ts": datetime.now().isoformat(),
    })
    return _sync_teams_pin_guard_to_state()


def _mark_teams_pin_verified_unlocked(display_target: Optional[str] = None) -> Dict[str, Any]:
    _teams_pin_lockout_guard.update({
        "locked": False,
        "attempts_this_incident": 0,
        "last_outcome": "verified_unlocked",
        "last_display_target": display_target or _teams_pin_lockout_guard.get("last_display_target"),
        "last_screen_state": TEAMS_SCREEN_STATE_CLEAR,
        "failure_reason": None,
        "error_text_detected": None,
        "can_auto_retry": True,
        "last_verified_ts": datetime.now().isoformat(),
    })
    try:
        from services import state
        state.orchestration_state["teams_pin_incorrect_halted"] = False
    except Exception:
        pass
    return _sync_teams_pin_guard_to_state()


async def _halt_and_alert_teams_pin_failure(
    *,
    reason: str,
    error_text: Optional[str] = None,
    display_target: str = "desktop",
    screen_state: str = TEAMS_SCREEN_STATE_DESKTOP_INCORRECT_PIN,
    outcome: str = "failed_pin_rejected",
    details: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Immediately trips the lockout guard, stops all automated input & active capture loops,
    broadcasts the failure over WebSocket, and dispatches a HIGH/CRITICAL priority stall alert
    to the Rehydrate app on Pixel 10.
    """
    tripped = _trip_teams_pin_lockout_guard(
        reason=reason,
        outcome=outcome,
        display_target=display_target,
        error_text=error_text,
        screen_state=screen_state,
    )
    try:
        from services import state
        state.capture_loop_running = False
        state.orchestration_state["manual_attention_required"] = True
        state.orchestration_state["pipeline_halted_unexpectedly"] = True
        state.orchestration_state["status"] = "HALTED"
        state.orchestration_state["halted_node_id"] = "troubleshoot_recovery"
        state.orchestration_state["halt_reason"] = reason
        state.orchestration_state["teams_pin_incorrect_halted"] = True
        state.latest_telemetry["status_message"] = reason
        try:
            await state.ws_manager.broadcast({
                "type": "teams_pin_lockout_guard_triggered",
                "screen_state": screen_state,
                "error_text": error_text,
                "message": reason,
                "guard_state": tripped,
                "details": details or {},
            })
        except Exception:
            pass
    except Exception:
        pass

    alert_res: Dict[str, Any] = {"status": "not_sent"}
    try:
        from services import device_monitor_service
        is_incorrect = (
            screen_state == TEAMS_SCREEN_STATE_DESKTOP_INCORRECT_PIN
            or outcome == "failed_pin_rejected"
        )
        title_str = (
            "🚨 URGENT / HIGH PRIORITY: Teams Incorrect PIN — Process Stopped"
            if is_incorrect
            else "🚨 URGENT / HIGH PRIORITY: Teams PIN Rejected — Process Stopped"
        )
        action_str = (
            "URGENT: Automated PIN entry stopped after 1 attempt to prevent lockout. "
            "Unlock Teams manually on Pixel 8 — pipeline will auto-continue once the editor is visible, "
            "or tap 'PIN Resolved · Continue DAG' in Rehydrate."
        )
        alert_res = await device_monitor_service.notify_pipeline_halted_immediately(
            halt_reason=reason,
            halted_node_id="troubleshoot_recovery",
            halted_group_id="troubleshooting",
            stall_source="teams_incorrect_pin" if is_incorrect else "teams_pin_lockout",
            title_override=title_str,
            action_required_override=action_str,
            bypass_cooldown=True,
            urgent=True,
        )
    except Exception as mon_e:
        alert_res = {"status": "error", "error": str(mon_e)}

    return {"guard_state": tripped, "alert_result": alert_res}


async def probe_desktop_pin_resolved_readonly(
    serial: Optional[str] = None,
    ext_display_id: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Strictly READ-ONLY verification of whether the operator has manually resolved a
    Microsoft Teams PIN / 'Incorrect PIN' lockout on Pixel 8 Desktop Display.
    NEVER sends any ADB keyevents, taps, ESC, or PIN digits.
    """
    ser = await get_active_adb_serial(serial)
    if not ser or "mock" in str(ser).lower():
        return {
            "checked": False,
            "is_mock": True,
            "resolved": False,
            "unlocked": True,
            "auth_still_active": False,
            "incorrect_pin_visible": False,
            "editor_visible": False,
            "screen_state": TEAMS_SCREEN_STATE_CLEAR,
            "gutter_bounds": [0, 0],
            "reason": "Mock or unavailable ADB device",
        }

    ext_id = ext_display_id if (ext_display_id and ext_display_id > 0) else await detect_external_display_id(ser)
    if not ext_id or ext_id <= 0:
        return {
            "checked": False,
            "is_mock": False,
            "resolved": False,
            "unlocked": False,
            "auth_still_active": True,
            "incorrect_pin_visible": False,
            "editor_visible": False,
            "screen_state": TEAMS_SCREEN_STATE_DESKTOP_PIN_NEEDED_WHITE,
            "gutter_bounds": [0, 0],
            "reason": "External desktop display unavailable",
        }

    desk_bytes = await capture_display_screenshot(
        target_display="desktop",
        serial=ser,
        display_id=ext_id,
        max_cache_age_s=0.35,
        bypass_lock=True,
    )
    if not desk_bytes or len(desk_bytes) < 1500:
        return {
            "checked": False,
            "is_mock": False,
            "resolved": False,
            "unlocked": False,
            "auth_still_active": True,
            "incorrect_pin_visible": False,
            "editor_visible": False,
            "screen_state": TEAMS_SCREEN_STATE_DESKTOP_PIN_NEEDED_WHITE,
            "gutter_bounds": [0, 0],
            "reason": "Failed to capture desktop display frame",
        }

    def _analyze(raw_b: bytes) -> Dict[str, Any]:
        img = cv2.imdecode(np.frombuffer(raw_b, np.uint8), cv2.IMREAD_COLOR)
        if img is None or img.size == 0:
            return {
                "checked": False,
                "resolved": False,
                "unlocked": False,
                "auth_still_active": True,
                "incorrect_pin_visible": False,
                "editor_visible": False,
                "screen_state": TEAMS_SCREEN_STATE_DESKTOP_PIN_NEEDED_WHITE,
                "gutter_bounds": [0, 0],
                "reason": "Failed to decode desktop PNG",
            }
        auth_cv = detect_teams_auth_or_fingerprint_screen_cv(img, allow_dark_desktop_ocr=True)
        from dag_nodes.troubleshooting_recovery_node import evaluate_tracking_health_sync
        tracking = evaluate_tracking_health_sync(raw_b, dpi_factor=1.0)
        incorrect_pin = bool(
            auth_cv.get("desktop_incorrect_pin_detected")
            or auth_cv.get("pin_error_detected")
            or auth_cv.get("auth_type") == "pin_error"
        )
        auth_active = bool(
            auth_cv.get("detected")
            or incorrect_pin
            or auth_cv.get("desktop_teams_pin_needed_white")
            or auth_cv.get("desktop_all_white_pin_prompt_detected")
            or tracking.get("auth_suspected")
            or tracking.get("blank_white_desktop")
        )
        editor_visible = bool(tracking.get("tracking_in_effect")) and not auth_active
        top_l = int(tracking.get("top_line") or 0)
        bot_l = int(tracking.get("bottom_line") or 0)
        scr_state = str(auth_cv.get("screen_state") or TEAMS_SCREEN_STATE_CLEAR)
        if auth_active:
            rsn = str(auth_cv.get("details") or tracking.get("reason") or "Teams authentication prompt still visible on desktop")
        elif editor_visible:
            rsn = f"Teams PIN resolved — live Markdown editor visible ({tracking.get('reason') or f'Ln {top_l}-{bot_l}'})"
        else:
            rsn = f"Teams auth screen cleared (no PIN prompt visible), editor not yet in focus ({tracking.get('reason') or ''})"
        return {
            "checked": True,
            "is_mock": False,
            "resolved": bool(not auth_active and editor_visible),
            "unlocked": bool(not auth_active),
            "auth_still_active": auth_active,
            "incorrect_pin_visible": incorrect_pin,
            "editor_visible": editor_visible,
            "screen_state": scr_state,
            "gutter_bounds": [top_l, bot_l],
            "tracking_reason": str(tracking.get("reason") or ""),
            "reason": rsn,
        }

    return await asyncio.to_thread(_analyze, desk_bytes)


def detect_teams_auth_or_fingerprint_screen_cv(
    screen_img: Optional[np.ndarray],
    allow_dark_desktop_ocr: bool = False,
) -> Dict[str, Any]:
    """
    Analyzes an external desktop display OR phone display screenshot to detect all 4 canonical
    Microsoft Teams / Intune authentication screens:
      1. `phone_fingerprint_biometric_prompt` (Portrait Display #0): Biometric / fingerprint identity
         prompt ('Touch the fingerprint sensor', 'Access Teams', 'Verify it's you', 'Use PIN').
      2. `desktop_teams_pin_needed_white` (Landscape Desktop Display): Teams Markdown screen is large
         and all whited out (high luminance, low variance, 0 gutter lines) indicating Teams requires PIN/biometric auth.
      3. `desktop_teams_all_white_pin_prompt` (Landscape Desktop Display): Large all-white Teams screen
         actively prompting for PIN ('Enter your PIN', 'PIN', 'OK', 'Managed by your organization', etc.)
         — plus Dark Mode Desktop PIN prompts when `allow_dark_desktop_ocr=True`.
      4. `desktop_teams_incorrect_pin` (Landscape Desktop or Portrait Phone): All-white Teams screen
         displaying 'Incorrect PIN' (or wrong PIN / retry / lockout warning) — halts all automated input immediately.
    """
    if isinstance(screen_img, (bytes, bytearray)):
        screen_img = cv2.imdecode(np.frombuffer(screen_img, np.uint8), cv2.IMREAD_COLOR)
    if screen_img is None or getattr(screen_img, "size", 0) == 0:
        return {
            "detected": False,
            "auth_type": "none",
            "screen_state": TEAMS_SCREEN_STATE_CLEAR,
            "screen_state_label": TEAMS_SCREEN_STATE_LABELS[TEAMS_SCREEN_STATE_CLEAR],
            "desktop_is_large_all_white": False,
            "desktop_teams_pin_needed_white": False,
            "phone_fingerprint_prompt_detected": False,
            "desktop_all_white_pin_prompt_detected": False,
            "desktop_incorrect_pin_detected": False,
        }

    try:
        h, w = screen_img.shape[:2]
        is_portrait_phone = h > w

        if is_portrait_phone:
            # Portrait Phone Display #0 check (supports both Light and Dark themes)
            full_mean = float(np.mean(screen_img))
            full_std = float(np.std(screen_img))
            if full_mean < 8.0 and full_std < 4.0:
                return {
                    "detected": False,
                    "auth_type": "none",
                    "screen_state": TEAMS_SCREEN_STATE_CLEAR,
                    "screen_state_label": TEAMS_SCREEN_STATE_LABELS[TEAMS_SCREEN_STATE_CLEAR],
                    "screen_asleep": True,
                    "phone_fingerprint_prompt_detected": False,
                }

            from ocr_engine import get_rapid_ocr
            r = get_rapid_ocr()
            res, _ = r(screen_img) if r is not None else ([], None)

            tokens = []
            phys_w, phys_h = 1080.0, 2404.0
            sx_phys = phys_w / float(max(1, w))
            sy_phys = phys_h / float(max(1, h))
            pin_field_coords = [int(phys_w * 0.50), int(phys_h * 0.396)]
            ok_btn_coords = [int(phys_w * 0.50), int(phys_h * 0.458)]
            keypad_enter_coords = [int(phys_w * 0.735), int(phys_h * 0.885)]
            use_pin_btn_coords: Optional[List[int]] = None

            for box, txt, score in (res or []):
                pts = np.array(box)
                tx1, ty1 = int(pts[:, 0].min()), int(pts[:, 1].min())
                tx2, ty2 = int(pts[:, 0].max()), int(pts[:, 1].max())
                tcx, tcy = (tx1 + tx2) // 2, (ty1 + ty2) // 2
                clean = str(txt).strip()
                clean_low = clean.lower()
                clean_nospace = _normalize_auth_ocr_nospace(clean_low)
                tokens.append((tx1, ty1, tx2, ty2, clean, clean_low, clean_nospace))

                if clean_nospace in ("usepin", "enterpin", "usepasscode"):
                    use_pin_btn_coords = [int(tcx * sx_phys), int(tcy * sy_phys)]

                if tcy <= int(h * 0.65):
                    if clean_nospace == "pin":
                        pin_field_coords = [int(phys_w * 0.50), int(tcy * sy_phys)]
                    elif "enteryourpin" in clean_nospace or "enterpin" in clean_nospace:
                        pin_field_coords = [int(phys_w * 0.50), int(min(h * 0.54, ty2 + h * 0.042) * sy_phys)]
                    elif clean_nospace == "ok" and tcy >= int(h * 0.32):
                        ok_btn_coords = [int(tcx * sx_phys), int(tcy * sy_phys)]

            full_text = " ".join(t[5] for t in tokens)
            full_nospace = "".join(t[6] for t in tokens)
            non_auth_keywords = (
                ".md", "audiobook", "podcast", "library", "featured", "directorystructure", "filesinthispart"
            )
            if any(kw in full_nospace for kw in non_auth_keywords):
                return {
                    "detected": False,
                    "auth_type": "none",
                    "screen_state": TEAMS_SCREEN_STATE_CLEAR,
                    "screen_state_label": TEAMS_SCREEN_STATE_LABELS[TEAMS_SCREEN_STATE_CLEAR],
                    "phone_fingerprint_prompt_detected": False,
                }

            matched_err_phrases = [p for p in PIN_FAILURE_OR_LOCKOUT_PHRASES if p in full_nospace]
            has_pin_error = bool(matched_err_phrases)
            has_enter_your_pin = any(
                k in full_nospace
                for k in ("enteryourpin", "enterpin", "confirmyourpin", "enterpasscode", "enterworkpin")
            )
            has_org_or_portal = any(k in full_nospace for k in CORPORATE_PORTAL_OR_INTUNE_PHRASES)
            has_biometric = any(k in full_nospace for k in BIOMETRIC_PROMPT_PHRASES)

            # Check for Username / Password / MFA prompt on Phone Display #0
            phone_user_pw_phrases = (
                "sign in", "sign-in", "email, phone, or skype", "enter password",
                "enter your password", "pick an account", "approve sign in",
                "verification code", "authenticator", "work or school account",
            )
            if any(p in full_text for p in phone_user_pw_phrases) and not has_enter_your_pin and not has_biometric:
                return {
                    "detected": True,
                    "auth_type": "username_password",
                    "auth_subtype": "oauth_or_mfa_phone",
                    "screen_state": TEAMS_SCREEN_STATE_USERNAME_PASSWORD,
                    "screen_state_label": TEAMS_SCREEN_STATE_LABELS[TEAMS_SCREEN_STATE_USERNAME_PASSWORD],
                    "display_target": "phone",
                    "requires_escape_for_pin": False,
                    "requires_mam_pin": False,
                    "is_pin_safe": False,
                    "phone_fingerprint_prompt_detected": False,
                    "details": "Phone screen (Display #0) shows Microsoft Sign-In / Password / MFA prompt (PIN entry prohibited)",
                }

            # CRITICAL LOCKOUT GUARD: If an incorrect-PIN / retry-warning / lockout banner is visible, NEVER auto-retry!
            if has_pin_error and (has_enter_your_pin or has_org_or_portal or "pin" in full_nospace or "passcode" in full_nospace):
                return {
                    "detected": True,
                    "auth_type": "pin_error",
                    "auth_subtype": "mam_pin_error_phone",
                    "screen_state": TEAMS_SCREEN_STATE_DESKTOP_INCORRECT_PIN,
                    "screen_state_label": TEAMS_SCREEN_STATE_LABELS[TEAMS_SCREEN_STATE_DESKTOP_INCORRECT_PIN],
                    "display_target": "phone",
                    "requires_escape_for_pin": False,
                    "requires_mam_pin": False,
                    "is_pin_safe": False,
                    "pin_error_detected": True,
                    "desktop_incorrect_pin_detected": True,
                    "phone_fingerprint_prompt_detected": False,
                    "error_text": ", ".join(matched_err_phrases[:3]),
                    "details": f"Phone screen (Display #0) shows Teams/Corporate Portal PIN error or lockout warning ({', '.join(matched_err_phrases[:3])}) — halting auto-retry to avoid lockout",
                }

            # State B: Phone Fingerprint Prompt (Biometric) ('Access Teams' / 'Touch the fingerprint sensor' / 'Use PIN')
            if (has_biometric or (use_pin_btn_coords is not None and ("teams" in full_nospace or "cancel" in full_nospace))) and not has_enter_your_pin:
                return {
                    "detected": True,
                    "auth_type": "pin",
                    "auth_subtype": "biometric_prompt_phone",
                    "screen_state": TEAMS_SCREEN_STATE_PHONE_FINGERPRINT_PROMPT,
                    "screen_state_label": TEAMS_SCREEN_STATE_LABELS[TEAMS_SCREEN_STATE_PHONE_FINGERPRINT_PROMPT],
                    "display_target": "phone",
                    "requires_escape_for_pin": True,
                    "requires_mam_pin": True,
                    "is_pin_safe": True,
                    "phone_fingerprint_prompt_detected": True,
                    "use_pin_btn_coords": use_pin_btn_coords,
                    "pin_field_coords": pin_field_coords,
                    "ok_btn_coords": ok_btn_coords,
                    "keypad_enter_coords": keypad_enter_coords,
                    "details": "Phone screen (Display #0) shows fingerprint biometric prompt — first response: send HID ESC key",
                }

            if (
                (has_enter_your_pin and (has_org_or_portal or "ok" in full_nospace or "teams" in full_nospace))
                or (has_org_or_portal and "pin" in full_nospace)
            ):
                return {
                    "detected": True,
                    "auth_type": "pin",
                    "auth_subtype": "mam_pin_prompt_phone",
                    "screen_state": TEAMS_SCREEN_STATE_DESKTOP_ALL_WHITE_PIN_PROMPT,
                    "screen_state_label": TEAMS_SCREEN_STATE_LABELS[TEAMS_SCREEN_STATE_DESKTOP_ALL_WHITE_PIN_PROMPT],
                    "display_target": "phone",
                    "requires_escape_for_pin": False,
                    "requires_mam_pin": True,
                    "is_pin_safe": True,
                    "phone_fingerprint_prompt_detected": False,
                    "pin_field_coords": pin_field_coords,
                    "ok_btn_coords": ok_btn_coords,
                    "keypad_enter_coords": keypad_enter_coords,
                    "details": "Phone screen (Display #0) Teams/Corporate Portal PIN prompt detected ('Managed by your organization' / 'Company Portal' + 'Enter your PIN')",
                }
            return {
                "detected": False,
                "auth_type": "none",
                "screen_state": TEAMS_SCREEN_STATE_CLEAR,
                "screen_state_label": TEAMS_SCREEN_STATE_LABELS[TEAMS_SCREEN_STATE_CLEAR],
                "phone_fingerprint_prompt_detected": False,
            }

        scale_x = w / 1920.0
        scale_y = h / 1080.0

        by1, by2 = max(0, int(120 * scale_y)), min(h, int(930 * scale_y))
        bx1, bx2 = max(0, int(40 * scale_x)), min(w, int(1880 * scale_x))
        body = screen_img[by1:by2, bx1:bx2]
        body_mean = float(np.mean(body)) if body.size > 0 else 0.0
        body_std = float(np.std(body)) if body.size > 0 else 255.0
        white_pct = float(np.mean(body > 220) * 100.0) if body.size > 0 else 0.0

        left_margin = screen_img[by1:by2, max(0, int(40 * scale_x)):min(w, int(350 * scale_x))]
        right_margin = screen_img[by1:by2, max(0, int(1570 * scale_x)):min(w, int(1880 * scale_x))]
        left_mean = float(np.mean(left_margin)) if left_margin.size > 0 else 0.0
        right_mean = float(np.mean(right_margin)) if right_margin.size > 0 else 0.0

        # FAST GUARD 1: Light/white Desktop Teams screens (all whited out, all-white PIN prompt,
        # and all-white 'Incorrect PIN' response) have high luminance across body and margins,
        # while dark-mode Markdown Editor (~38) or Folder View (~18) skip OCR immediately.
        is_light_desktop = body_mean >= 200.0 and left_mean >= 195.0 and right_mean >= 195.0
        is_large_all_white = is_light_desktop and (white_pct >= 75.0 or body_mean >= 215.0)
        if not is_light_desktop and not allow_dark_desktop_ocr:
            return {
                "detected": False,
                "auth_type": "none",
                "screen_state": TEAMS_SCREEN_STATE_CLEAR,
                "screen_state_label": TEAMS_SCREEN_STATE_LABELS[TEAMS_SCREEN_STATE_CLEAR],
                "desktop_is_large_all_white": False,
                "desktop_teams_pin_needed_white": False,
                "desktop_all_white_pin_prompt_detected": False,
                "desktop_incorrect_pin_detected": False,
            }

        from ocr_engine import get_rapid_ocr, find_gutter_numbers_cluster
        # FAST GUARD 2: If the Markdown editor line-number gutter is present (even in Light Mode),
        # this is a Markdown editor — NEVER an authentication or PIN screen!
        try:
            gutter_cluster = find_gutter_numbers_cluster(screen_img)
            if gutter_cluster and len(gutter_cluster) >= 2:
                return {
                    "detected": False,
                    "auth_type": "none",
                    "screen_state": TEAMS_SCREEN_STATE_CLEAR,
                    "screen_state_label": TEAMS_SCREEN_STATE_LABELS[TEAMS_SCREEN_STATE_CLEAR],
                    "desktop_is_large_all_white": False,
                    "desktop_teams_pin_needed_white": False,
                    "desktop_all_white_pin_prompt_detected": False,
                    "desktop_incorrect_pin_detected": False,
                }
        except Exception:
            pass

        r = get_rapid_ocr()
        res, _ = r(screen_img) if r is not None else ([], None)

        tokens = []
        has_teams_top_left = False
        body_tokens = []
        pin_field_coords = [int(960 * scale_x), int(635 * scale_y)]
        ok_btn_coords = [int(935 * scale_x), int(725 * scale_y)]

        for box, txt, score in (res or []):
            pts = np.array(box)
            tx1, ty1 = int(pts[:, 0].min()), int(pts[:, 1].min())
            tx2, ty2 = int(pts[:, 0].max()), int(pts[:, 1].max())
            tcx, tcy = (tx1 + tx2) // 2, (ty1 + ty2) // 2
            clean = str(txt).strip()
            clean_low = clean.lower()
            clean_nospace = _normalize_auth_ocr_nospace(clean_low)
            tokens.append((tx1, ty1, tx2, ty2, clean, clean_low, clean_nospace))

            if ty1 < int(145 * scale_y) and tx1 < int(480 * scale_x) and "team" in clean_low:
                has_teams_top_left = True
            elif by1 <= tcy <= by2:
                body_tokens.append(clean_low)

            if clean_nospace == "pin" or "enteryourpin" in clean_nospace or "enterpin" in clean_nospace:
                if clean_nospace == "pin":
                    pin_field_coords = [int(960 * scale_x), tcy]
                else:
                    pin_field_coords = [int(960 * scale_x), min(int(920 * scale_y), ty2 + int(42 * scale_y))]
            elif clean_nospace == "ok" and tcy > int(550 * scale_y):
                ok_btn_coords = [tcx, tcy]

        full_text = " ".join(t[5] for t in tokens)
        full_nospace = "".join(t[6] for t in tokens)
        token_set_nospace = {t[6] for t in tokens}

        non_auth_editor_keywords = (
            "directorystructure", "filesinthispart", "codescan_", "generatedby", "devcode"
        )
        non_auth_folder_keywords = (
            ".md", "part", "saving", "almosthere", "changesarebeing", "modifiedby", "characters"
        )
        has_markdown_editor_tokens = any(kw in full_nospace for kw in non_auth_editor_keywords)
        has_markdown_or_folder_tokens = has_markdown_editor_tokens or any(kw in full_nospace for kw in non_auth_folder_keywords)

        matched_err_desktop = [p for p in PIN_FAILURE_OR_LOCKOUT_PHRASES if p in full_nospace]
        has_enter_your_pin = any(
            k in full_nospace
            for k in (
                "enteryourpin", "confirmyourpin", "enterpin", "enterpasscode",
                "enterworkpin", "typeyourpin", "enterapppin", "enterteams",
            )
        )
        has_org_or_forgot_pin = any(k in full_nospace for k in CORPORATE_PORTAL_OR_INTUNE_PHRASES)

        # STATE D (HIGHEST PRIORITY): Teams Response "Incorrect PIN" (Light, Dark, OR modal dialog over folder list!) — STOP IMMEDIATELY!
        # Checked BEFORE Guard 3's folder-list token check so a centered modal PIN error over `.md` folder rows is NEVER missed!
        if (
            matched_err_desktop
            and not has_markdown_editor_tokens
            and (
                is_large_all_white
                or has_enter_your_pin
                or has_org_or_forgot_pin
                or "pin" in full_nospace
                or "passcode" in full_nospace
            )
        ):
            err_joined = ", ".join(matched_err_desktop[:3])
            return {
                "detected": True,
                "auth_type": "pin_error",
                "auth_subtype": "mam_pin_error_desktop",
                "screen_state": TEAMS_SCREEN_STATE_DESKTOP_INCORRECT_PIN,
                "screen_state_label": TEAMS_SCREEN_STATE_LABELS[TEAMS_SCREEN_STATE_DESKTOP_INCORRECT_PIN],
                "display_target": "desktop",
                "requires_escape_for_pin": False,
                "requires_mam_pin": False,
                "is_pin_safe": False,
                "pin_error_detected": True,
                "desktop_is_large_all_white": is_large_all_white,
                "desktop_teams_pin_needed_white": False,
                "desktop_all_white_pin_prompt_detected": False,
                "desktop_incorrect_pin_detected": True,
                "error_text": err_joined,
                "body_mean": round(body_mean, 1),
                "details": f"Teams Desktop screen displays 'Incorrect PIN' / error ({err_joined}) — stopping automated input immediately",
            }

        # STATE C (DIRECT PIN PROMPT WITHOUT FINGERPRINT — Light, Dark, OR centered modal overlay over folder list!):
        # Checked BEFORE Guard 3's folder-list check ONLY when explicit Intune/Teams PIN dialog chrome
        # appears alongside `"Enter your PIN"` (e.g. `Managed by your organization` / `Forgot your PIN` /
        # standalone `OK` / `Cancel` button) so source code containing `"Enter your PIN"` NEVER false-triggers!
        has_dialog_action_chrome = bool(
            has_org_or_forgot_pin
            or "ok" in token_set_nospace
            or "cancel" in token_set_nospace
            or "forgotpin" in full_nospace
            or "forgotyourpin" in full_nospace
            or "usefingerprint" in full_nospace
        )
        has_explicit_direct_pin_dialog = (
            not has_markdown_editor_tokens
            and has_dialog_action_chrome
            and (
                has_enter_your_pin
                or ("pin" in token_set_nospace or "enterpin" in full_nospace or "passcode" in full_nospace)
            )
        )
        if has_explicit_direct_pin_dialog and (is_large_all_white or allow_dark_desktop_ocr):
            return {
                "detected": True,
                "auth_type": "pin",
                "auth_subtype": "mam_pin_prompt",
                "screen_state": TEAMS_SCREEN_STATE_DESKTOP_ALL_WHITE_PIN_PROMPT,
                "screen_state_label": TEAMS_SCREEN_STATE_LABELS[TEAMS_SCREEN_STATE_DESKTOP_ALL_WHITE_PIN_PROMPT],
                "display_target": "desktop",
                "requires_escape_for_pin": False,
                "requires_mam_pin": True,
                "is_pin_safe": True,
                "desktop_is_large_all_white": is_large_all_white,
                "desktop_teams_pin_needed_white": False,
                "desktop_all_white_pin_prompt_detected": True,
                "desktop_incorrect_pin_detected": False,
                "pin_field_coords": pin_field_coords,
                "ok_btn_coords": ok_btn_coords,
                "body_mean": round(body_mean, 1),
                "details": (
                    "All-white Teams Desktop PIN prompt detected — ready for single-try PIN + HID Enter"
                    if is_large_all_white
                    else "Desktop Teams PIN prompt (direct, no fingerprint) detected — ready for single-try PIN + HID Enter"
                ),
            }

        # GUARD 3: Never match generic blank/weak cues on a screen that has Markdown/folder tokens or dense document text (> 22 OCR lines)
        if has_markdown_or_folder_tokens or len(tokens) > 22:
            return {
                "detected": False,
                "auth_type": "none",
                "screen_state": TEAMS_SCREEN_STATE_CLEAR,
                "screen_state_label": TEAMS_SCREEN_STATE_LABELS[TEAMS_SCREEN_STATE_CLEAR],
                "desktop_is_large_all_white": False,
                "desktop_teams_pin_needed_white": False,
                "desktop_all_white_pin_prompt_detected": False,
                "desktop_incorrect_pin_detected": False,
            }

        # STATE C fallback: All-White Teams PIN Prompt with looser cues (non-folder screen)
        has_all_white_pin_cues = is_large_all_white and (
            has_enter_your_pin
            or (has_org_or_forgot_pin and ("pin" in full_nospace or "passcode" in full_nospace or "ok" in token_set_nospace))
            or ("pin" in token_set_nospace and ("ok" in token_set_nospace or "cancel" in token_set_nospace or "forgotpin" in full_nospace or "forgotyourpin" in full_nospace or has_teams_top_left))
        )
        has_dark_desktop_pin_cues = (
            allow_dark_desktop_ocr
            and has_enter_your_pin
            and (has_org_or_forgot_pin or "ok" in token_set_nospace or "teams" in full_nospace or "pin" in full_nospace)
        )
        if has_all_white_pin_cues or has_dark_desktop_pin_cues:
            return {
                "detected": True,
                "auth_type": "pin",
                "auth_subtype": "mam_pin_prompt",
                "screen_state": TEAMS_SCREEN_STATE_DESKTOP_ALL_WHITE_PIN_PROMPT,
                "screen_state_label": TEAMS_SCREEN_STATE_LABELS[TEAMS_SCREEN_STATE_DESKTOP_ALL_WHITE_PIN_PROMPT],
                "display_target": "desktop",
                "requires_escape_for_pin": False,
                "requires_mam_pin": True,
                "is_pin_safe": True,
                "desktop_is_large_all_white": is_large_all_white,
                "desktop_teams_pin_needed_white": False,
                "desktop_all_white_pin_prompt_detected": True,
                "desktop_incorrect_pin_detected": False,
                "pin_field_coords": pin_field_coords,
                "ok_btn_coords": ok_btn_coords,
                "body_mean": round(body_mean, 1),
                "details": (
                    "All-white Teams Desktop PIN prompt detected — ready for single-try PIN + HID Enter"
                    if is_large_all_white
                    else "Desktop mode Teams/Intune PIN prompt detected ('Enter your PIN')"
                ),
            }

        # Check for Desktop Biometric / Fingerprint overlay text
        has_biometric_desktop = any(k in full_nospace for k in BIOMETRIC_PROMPT_PHRASES)
        if has_biometric_desktop and not has_enter_your_pin:
            return {
                "detected": True,
                "auth_type": "pin",
                "auth_subtype": "fingerprint_blank_teams",
                "screen_state": TEAMS_SCREEN_STATE_DESKTOP_PIN_NEEDED_WHITE,
                "screen_state_label": TEAMS_SCREEN_STATE_LABELS[TEAMS_SCREEN_STATE_DESKTOP_PIN_NEEDED_WHITE],
                "display_target": "desktop",
                "requires_escape_for_pin": True,
                "requires_mam_pin": True,
                "is_pin_safe": True,
                "desktop_is_large_all_white": is_large_all_white,
                "desktop_teams_pin_needed_white": True,
                "desktop_all_white_pin_prompt_detected": False,
                "desktop_incorrect_pin_detected": False,
                "pin_field_coords": pin_field_coords,
                "ok_btn_coords": ok_btn_coords,
                "body_mean": round(body_mean, 1),
                "details": "Desktop Teams biometric/fingerprint screen detected — send HID ESC (111) to reveal PIN prompt",
            }

        # STATE A: Desktop Mode Teams PIN Needed (All Whited Out) — triggers simultaneous Phone observation + HID ESC!
        header_strip = screen_img[max(0, int(32 * scale_y)):min(h, int(108 * scale_y)), max(0, int(20 * scale_x)):min(w, int(1900 * scale_x))]
        header_mean = float(np.mean(header_strip)) if header_strip.size > 0 else 0.0
        subheader_strip = screen_img[max(0, int(112 * scale_y)):min(h, int(205 * scale_y)), max(0, int(80 * scale_x)):min(w, int(1840 * scale_x))]
        subheader_mean = float(np.mean(subheader_strip)) if subheader_strip.size > 0 else 0.0
        is_blank_white_body = (
            body_mean >= 205.0
            and body_std <= 20.0
            and (white_pct >= 80.0 or body_mean >= 220.0)
            and left_mean >= 195.0
            and right_mean >= 195.0
            and subheader_mean >= 195.0
            and len(body_tokens) <= 4
            and not has_markdown_or_folder_tokens
        )
        is_blank_dark_teams_body = (
            allow_dark_desktop_ocr
            and body_mean <= 70.0
            and body_std <= 14.0
            and len(body_tokens) <= 2
            and not has_markdown_or_folder_tokens
            and has_teams_top_left
        )
        if (is_blank_white_body and (has_teams_top_left or header_mean >= 140.0 or body_mean >= 220.0)) or is_blank_dark_teams_body:
            return {
                "detected": True,
                "auth_type": "pin",
                "auth_subtype": "fingerprint_blank_teams",
                "screen_state": TEAMS_SCREEN_STATE_DESKTOP_PIN_NEEDED_WHITE,
                "screen_state_label": TEAMS_SCREEN_STATE_LABELS[TEAMS_SCREEN_STATE_DESKTOP_PIN_NEEDED_WHITE],
                "display_target": "desktop",
                "requires_escape_for_pin": True,
                "requires_mam_pin": True,
                "is_pin_safe": True,
                "desktop_is_large_all_white": bool(is_blank_white_body),
                "desktop_teams_pin_needed_white": bool(is_blank_white_body),
                "desktop_all_white_pin_prompt_detected": False,
                "desktop_incorrect_pin_detected": False,
                "pin_field_coords": pin_field_coords,
                "ok_btn_coords": ok_btn_coords,
                "body_mean": round(body_mean, 1),
                "white_pct": round(white_pct, 1),
                "details": f"Desktop Mode Teams Markdown screen is all whited out (luminance={body_mean:.1f}, white={white_pct:.0f}%) — observing Phone screen simultaneously & preparing HID ESC",
            }

        # Check for Username / Password / OAuth prompt (only when not a PIN prompt)
        user_pw_phrases = [
            "sign in", "sign-in", "email, phone, or skype", "email or phone",
            "pick an account", "use another account", "enter password",
            "enter your password", "keep me signed in", "work or school account"
        ]
        if any(p in full_text for p in user_pw_phrases):
            return {
                "detected": True,
                "auth_type": "username_password",
                "auth_subtype": "oauth_or_password",
                "screen_state": TEAMS_SCREEN_STATE_USERNAME_PASSWORD,
                "screen_state_label": TEAMS_SCREEN_STATE_LABELS[TEAMS_SCREEN_STATE_USERNAME_PASSWORD],
                "requires_escape_for_pin": False,
                "requires_mam_pin": False,
                "is_pin_safe": False,
                "desktop_is_large_all_white": is_large_all_white,
                "desktop_teams_pin_needed_white": False,
                "desktop_all_white_pin_prompt_detected": False,
                "desktop_incorrect_pin_detected": False,
                "details": "Username/Password or Microsoft Sign-In text detected via OCR",
            }
    except Exception:
        pass

    return {
        "detected": False,
        "auth_type": "none",
        "screen_state": TEAMS_SCREEN_STATE_CLEAR,
        "screen_state_label": TEAMS_SCREEN_STATE_LABELS[TEAMS_SCREEN_STATE_CLEAR],
        "desktop_is_large_all_white": False,
        "desktop_teams_pin_needed_white": False,
        "phone_fingerprint_prompt_detected": False,
        "desktop_all_white_pin_prompt_detected": False,
        "desktop_incorrect_pin_detected": False,
    }


async def observe_teams_pin_dual_display_state(
    serial: Optional[str] = None,
    ext_display_id: Optional[int] = None,
    desktop_img: Optional[Any] = None,
    phone_img: Optional[Any] = None,
    wake_phone_if_white: bool = True,
    allow_dark_desktop_ocr: bool = False,
) -> Dict[str, Any]:
    """
    Simultaneously captures and evaluates BOTH:
      - Desktop Mode Display (`#ext_id`)
      - Phone Screen (`Display #0`) + Android WindowManager biometric/Intune focus
    and classifies the pair into one of the 4 explicit Teams authentication states:
      1. `desktop_teams_incorrect_pin`         — All-white Teams response showing 'Incorrect PIN' (STOP!)
      2. `phone_fingerprint_biometric_prompt`  — Phone biometric fingerprint prompt active (send HID ESC!)
      3. `desktop_teams_all_white_pin_prompt`  — Phone fingerprint prompt GONE & Desktop large all-white PIN prompt (single-try PIN + Enter!)
      4. `desktop_teams_pin_needed_white`      — Desktop Mode Teams screen is all whited out needing auth
      (+ `username_password` or `clear`)
    """
    ser = await get_active_adb_serial(serial)
    is_live = bool(ser and "mock" not in str(ser).lower())

    async def _get_window_focus() -> str:
        if not is_live:
            return ""
        out = ""
        try:
            win_chk = await run_adb_shell("dumpsys window | grep -E 'mCurrentFocus|mFocusedApp'", ser, timeout=1.2)
            out += (win_chk.get("stdout", "") or "") + "\n"
            act_chk = await run_adb_shell("dumpsys activity activities | grep -E 'topResumedActivity|mResumedActivity'", ser, timeout=1.2)
            out += (act_chk.get("stdout", "") or "")
        except Exception:
            pass
        return out

    async def _get_phone_bytes() -> Optional[Any]:
        if phone_img is not None:
            return phone_img
        if not is_live:
            return None
        try:
            return await capture_phone_screenshot(serial=ser, max_cache_age_s=0.0, bypass_lock=True)
        except Exception:
            return None

    async def _get_desktop_bytes() -> Optional[Any]:
        if desktop_img is not None:
            return desktop_img
        if not is_live:
            return None
        try:
            return await capture_display_screenshot(
                target_display="desktop",
                serial=ser,
                display_id=ext_display_id,
                max_cache_age_s=0.0,
                bypass_lock=True,
            )
        except Exception:
            return None

    # Simultaneously capture Desktop Display, Phone Display #0, and WindowManager focus!
    combined_acts, phone_raw, desktop_raw = await asyncio.gather(
        _get_window_focus(),
        _get_phone_bytes(),
        _get_desktop_bytes(),
    )
    combined_acts_lower = combined_acts.lower()

    username_pw_indicators = (
        "brokerauthorizationactivity", "accountchooseractivity", "signinactivity",
        "oauthactivity", "webauthactivity", "authorizeactivity", "browsersigninactivity",
        "identityactivity", "com.microsoft.identity.client", "com.azure.authenticator",
    )
    detected_user_pw = [ind for ind in username_pw_indicators if ind in combined_acts_lower]
    has_biometric_window = any(ind in combined_acts_lower for ind in ("biometric", "authcontroller", "fingerprint"))
    has_intune_pin_window = any(
        ind in combined_acts_lower for ind in ("companyportal", "intune", "mampin", "pinactivity", "mamauthentication")
    )

    eff_allow_dark = bool(allow_dark_desktop_ocr or has_intune_pin_window)

    async def _empty_screen_eval() -> Dict[str, Any]:
        return {
            "detected": False,
            "auth_type": "none",
            "screen_state": TEAMS_SCREEN_STATE_CLEAR,
            "screen_state_label": TEAMS_SCREEN_STATE_LABELS[TEAMS_SCREEN_STATE_CLEAR],
        }

    desktop_eval, phone_eval = await asyncio.gather(
        asyncio.to_thread(detect_teams_auth_or_fingerprint_screen_cv, desktop_raw, eff_allow_dark)
        if desktop_raw is not None
        else _empty_screen_eval(),
        asyncio.to_thread(detect_teams_auth_or_fingerprint_screen_cv, phone_raw, False)
        if phone_raw is not None
        else _empty_screen_eval(),
    )

    # If Desktop is all whited out and Phone Display #0 was asleep, wake Display #0 once to observe fingerprint reader!
    if (
        wake_phone_if_white
        and is_live
        and phone_img is None
        and bool(phone_eval.get("screen_asleep"))
        and (
            desktop_eval.get("desktop_is_large_all_white")
            or desktop_eval.get("screen_state") in (
                TEAMS_SCREEN_STATE_DESKTOP_PIN_NEEDED_WHITE,
                TEAMS_SCREEN_STATE_DESKTOP_ALL_WHITE_PIN_PROMPT,
            )
        )
    ):
        try:
            await run_adb_shell("input -d 0 keyevent 224", ser, timeout=1.5)
            await asyncio.sleep(0.35)
            woke_phone = await capture_phone_screenshot(serial=ser, max_cache_age_s=0.0, bypass_lock=True)
            if woke_phone is not None:
                phone_eval = await asyncio.to_thread(detect_teams_auth_or_fingerprint_screen_cv, woke_phone, False)
        except Exception:
            pass

    desktop_is_large_all_white = bool(desktop_eval.get("desktop_is_large_all_white", False))
    desktop_pin_needed_white = bool(
        desktop_eval.get("desktop_teams_pin_needed_white", False)
        or desktop_eval.get("screen_state") == TEAMS_SCREEN_STATE_DESKTOP_PIN_NEEDED_WHITE
    )
    desktop_all_white_pin_prompt = bool(
        desktop_eval.get("desktop_all_white_pin_prompt_detected", False)
        or desktop_eval.get("auth_subtype") == "mam_pin_prompt"
    )
    desktop_incorrect_pin = bool(
        desktop_eval.get("pin_error_detected")
        or desktop_eval.get("auth_type") == "pin_error"
        or phone_eval.get("pin_error_detected")
        or phone_eval.get("auth_type") == "pin_error"
    )
    phone_fp_visual = bool(
        phone_eval.get("phone_fingerprint_prompt_detected")
        or phone_eval.get("auth_subtype") == "biometric_prompt_phone"
    )
    # Biometric window counts as phone fingerprint prompt UNLESS desktop has already transitioned to explicit PIN prompt
    phone_fp_detected = bool(phone_fp_visual or (has_biometric_window and not desktop_all_white_pin_prompt))

    base_flags: Dict[str, Any] = {
        "desktop_is_large_all_white": desktop_is_large_all_white,
        "desktop_teams_pin_needed_white": desktop_pin_needed_white or (desktop_is_large_all_white and phone_fp_detected),
        "phone_fingerprint_prompt_detected": phone_fp_detected,
        "desktop_all_white_pin_prompt_detected": desktop_all_white_pin_prompt,
        "desktop_incorrect_pin_detected": desktop_incorrect_pin,
        "biometric_window_active": has_biometric_window,
        "phone_asleep": bool(phone_eval.get("screen_asleep", False)),
        "desktop_eval": desktop_eval,
        "phone_eval": phone_eval,
    }

    # Priority 1: All-White Teams Response "Incorrect PIN" (or Phone PIN Error) — STOP IMMEDIATELY!
    if desktop_incorrect_pin:
        err_src = desktop_eval if (desktop_eval.get("pin_error_detected") or desktop_eval.get("auth_type") == "pin_error") else phone_eval
        err_txt = str(err_src.get("error_text") or "incorrectpin")
        return {
            **base_flags,
            "screen_state": TEAMS_SCREEN_STATE_DESKTOP_INCORRECT_PIN,
            "screen_state_label": TEAMS_SCREEN_STATE_LABELS[TEAMS_SCREEN_STATE_DESKTOP_INCORRECT_PIN],
            "auth_type": "pin_error",
            "auth_subtype": str(err_src.get("auth_subtype") or "mam_pin_error_desktop"),
            "display_target": str(err_src.get("display_target") or "desktop"),
            "is_pin_safe": False,
            "pin_error_detected": True,
            "error_text": err_txt,
            "requires_keyguard_unlock": False,
            "requires_mam_pin": False,
            "requires_escape_for_pin": False,
            "details": str(err_src.get("details") or f"Teams screen displays 'Incorrect PIN' ({err_txt}) — automated input stopped"),
        }

    # Priority 2: Username / Password / OAuth / MFA prompt — PIN strictly prohibited
    if detected_user_pw or desktop_eval.get("auth_type") == "username_password" or phone_eval.get("auth_type") == "username_password":
        src_u = desktop_eval if desktop_eval.get("auth_type") == "username_password" else phone_eval
        det_msg = (
            f"Username / Account Chooser / OAuth activity active ({', '.join(detected_user_pw)})"
            if detected_user_pw
            else str(src_u.get("details") or "Microsoft Sign-In / Password prompt detected")
        )
        return {
            **base_flags,
            "screen_state": TEAMS_SCREEN_STATE_USERNAME_PASSWORD,
            "screen_state_label": TEAMS_SCREEN_STATE_LABELS[TEAMS_SCREEN_STATE_USERNAME_PASSWORD],
            "auth_type": "username_password",
            "auth_subtype": str(src_u.get("auth_subtype") or "oauth_or_password"),
            "display_target": str(src_u.get("display_target") or "desktop"),
            "is_pin_safe": False,
            "pin_error_detected": False,
            "error_text": None,
            "requires_keyguard_unlock": False,
            "requires_mam_pin": False,
            "requires_escape_for_pin": False,
            "details": det_msg,
        }

    # Priority 3: Phone Fingerprint Biometric Prompt active (simultaneously with all-white Desktop Teams screen!)
    if phone_fp_detected:
        both_desc = (
            "Simultaneous Desktop all-white Teams screen + Phone Display #0 fingerprint biometric prompt detected — sending HID ESC first"
            if (desktop_is_large_all_white or desktop_pin_needed_white)
            else "Phone Display #0 biometric fingerprint prompt detected — sending HID ESC first"
        )
        return {
            **base_flags,
            "screen_state": TEAMS_SCREEN_STATE_PHONE_FINGERPRINT_PROMPT,
            "screen_state_label": TEAMS_SCREEN_STATE_LABELS[TEAMS_SCREEN_STATE_PHONE_FINGERPRINT_PROMPT],
            "auth_type": "pin",
            "auth_subtype": "biometric_prompt_phone",
            "display_target": "desktop" if desktop_is_large_all_white else "phone",
            "is_pin_safe": True,
            "pin_error_detected": False,
            "error_text": None,
            "requires_keyguard_unlock": False,
            "requires_mam_pin": True,
            "requires_escape_for_pin": True,
            "use_pin_btn_coords": phone_eval.get("use_pin_btn_coords"),
            "pin_field_coords": desktop_eval.get("pin_field_coords") or phone_eval.get("pin_field_coords"),
            "ok_btn_coords": desktop_eval.get("ok_btn_coords") or phone_eval.get("ok_btn_coords"),
            "keypad_enter_coords": phone_eval.get("keypad_enter_coords"),
            "details": both_desc,
        }

    # Priority 4: Phone fingerprint prompt is GONE & Desktop shows All-White Teams PIN Prompt
    if desktop_all_white_pin_prompt:
        return {
            **base_flags,
            "screen_state": TEAMS_SCREEN_STATE_DESKTOP_ALL_WHITE_PIN_PROMPT,
            "screen_state_label": TEAMS_SCREEN_STATE_LABELS[TEAMS_SCREEN_STATE_DESKTOP_ALL_WHITE_PIN_PROMPT],
            "auth_type": "pin",
            "auth_subtype": "mam_pin_prompt",
            "display_target": "desktop",
            "is_pin_safe": True,
            "pin_error_detected": False,
            "error_text": None,
            "requires_keyguard_unlock": False,
            "requires_mam_pin": True,
            "requires_escape_for_pin": False,
            "pin_field_coords": desktop_eval.get("pin_field_coords"),
            "ok_btn_coords": desktop_eval.get("ok_btn_coords"),
            "details": str(desktop_eval.get("details") or "Phone fingerprint cleared & all-white Desktop Teams PIN prompt active"),
        }

    # Priority 4b: Phone Display #0 Corporate Portal PIN Prompt (when PIN UI renders on phone instead of desktop)
    if phone_eval.get("detected") and phone_eval.get("auth_subtype") == "mam_pin_prompt_phone":
        return {
            **base_flags,
            "screen_state": TEAMS_SCREEN_STATE_DESKTOP_ALL_WHITE_PIN_PROMPT,
            "screen_state_label": TEAMS_SCREEN_STATE_LABELS[TEAMS_SCREEN_STATE_DESKTOP_ALL_WHITE_PIN_PROMPT],
            "auth_type": "pin",
            "auth_subtype": "mam_pin_prompt_phone",
            "display_target": "phone",
            "is_pin_safe": True,
            "pin_error_detected": False,
            "error_text": None,
            "requires_keyguard_unlock": False,
            "requires_mam_pin": True,
            "requires_escape_for_pin": False,
            "pin_field_coords": phone_eval.get("pin_field_coords"),
            "ok_btn_coords": phone_eval.get("ok_btn_coords"),
            "keypad_enter_coords": phone_eval.get("keypad_enter_coords"),
            "details": str(phone_eval.get("details") or "Phone Corporate Portal PIN prompt active"),
        }

    # Priority 5: Desktop Mode Teams PIN Needed (All Whited Out — phone fingerprint prompt may be FLAG_SECURE or waking)
    if desktop_pin_needed_white:
        return {
            **base_flags,
            "screen_state": TEAMS_SCREEN_STATE_DESKTOP_PIN_NEEDED_WHITE,
            "screen_state_label": TEAMS_SCREEN_STATE_LABELS[TEAMS_SCREEN_STATE_DESKTOP_PIN_NEEDED_WHITE],
            "auth_type": "pin",
            "auth_subtype": "fingerprint_blank_teams",
            "display_target": "desktop",
            "is_pin_safe": True,
            "pin_error_detected": False,
            "error_text": None,
            "requires_keyguard_unlock": False,
            "requires_mam_pin": True,
            "requires_escape_for_pin": True,
            "pin_field_coords": desktop_eval.get("pin_field_coords"),
            "ok_btn_coords": desktop_eval.get("ok_btn_coords"),
            "details": str(desktop_eval.get("details") or "Desktop Mode Teams Markdown screen is all whited out — PIN authentication needed"),
        }

    return {
        **base_flags,
        "screen_state": TEAMS_SCREEN_STATE_CLEAR,
        "screen_state_label": TEAMS_SCREEN_STATE_LABELS[TEAMS_SCREEN_STATE_CLEAR],
        "auth_type": "none",
        "auth_subtype": "",
        "display_target": "desktop",
        "is_pin_safe": False,
        "pin_error_detected": False,
        "error_text": None,
        "requires_keyguard_unlock": False,
        "requires_mam_pin": False,
        "requires_escape_for_pin": False,
        "details": "No Teams authentication prompt active on phone or desktop display",
    }


async def detect_auth_screen_type(
    serial: Optional[str] = None,
    ext_display_id: Optional[int] = None,
    screen_img: Optional[np.ndarray] = None,
    check_window_and_phone: bool = True,
    allow_dark_desktop_ocr: bool = True,
) -> Dict[str, Any]:
    """
    Differentiates across all 4 Teams authentication screen states by simultaneously observing
    Desktop Mode Display and Phone Screen (Display #0) whenever a live device is available.
    """
    # Fast single-image offline evaluation when no live dual-display check is requested
    if screen_img is not None and (not check_window_and_phone or not serial or "mock" in str(serial).lower()):
        cv_eval = await asyncio.to_thread(detect_teams_auth_or_fingerprint_screen_cv, screen_img, allow_dark_desktop_ocr)
        if cv_eval.get("detected"):
            return {
                "screen_state": cv_eval.get("screen_state", TEAMS_SCREEN_STATE_CLEAR),
                "screen_state_label": cv_eval.get("screen_state_label", ""),
                "auth_type": cv_eval["auth_type"],
                "auth_subtype": cv_eval.get("auth_subtype", ""),
                "display_target": cv_eval.get("display_target", "desktop"),
                "details": cv_eval.get("details", ""),
                "is_pin_safe": bool(cv_eval.get("is_pin_safe", False)),
                "pin_error_detected": bool(cv_eval.get("pin_error_detected", False)),
                "error_text": cv_eval.get("error_text"),
                "desktop_is_large_all_white": bool(cv_eval.get("desktop_is_large_all_white", False)),
                "desktop_teams_pin_needed_white": bool(cv_eval.get("desktop_teams_pin_needed_white", False)),
                "phone_fingerprint_prompt_detected": bool(cv_eval.get("phone_fingerprint_prompt_detected", False)),
                "desktop_all_white_pin_prompt_detected": bool(cv_eval.get("desktop_all_white_pin_prompt_detected", False)),
                "desktop_incorrect_pin_detected": bool(cv_eval.get("desktop_incorrect_pin_detected", False)),
                "requires_keyguard_unlock": False,
                "requires_mam_pin": bool(cv_eval.get("requires_mam_pin", False)),
                "requires_escape_for_pin": bool(cv_eval.get("requires_escape_for_pin", False)),
                "use_pin_btn_coords": cv_eval.get("use_pin_btn_coords"),
                "pin_field_coords": cv_eval.get("pin_field_coords"),
                "ok_btn_coords": cv_eval.get("ok_btn_coords"),
                "keypad_enter_coords": cv_eval.get("keypad_enter_coords"),
            }
        return {
            "screen_state": TEAMS_SCREEN_STATE_CLEAR,
            "screen_state_label": TEAMS_SCREEN_STATE_LABELS[TEAMS_SCREEN_STATE_CLEAR],
            "auth_type": "none",
            "details": "Provided screenshot shows no authentication prompt",
            "is_pin_safe": False,
            "pin_error_detected": False,
            "desktop_is_large_all_white": False,
            "desktop_teams_pin_needed_white": False,
            "phone_fingerprint_prompt_detected": False,
            "desktop_all_white_pin_prompt_detected": False,
            "desktop_incorrect_pin_detected": False,
            "requires_keyguard_unlock": False,
            "requires_mam_pin": False,
            "requires_escape_for_pin": False,
        }

    ser = await get_active_adb_serial(serial)
    if not ser or "mock" in str(ser).lower():
        return {
            "screen_state": TEAMS_SCREEN_STATE_CLEAR,
            "screen_state_label": TEAMS_SCREEN_STATE_LABELS[TEAMS_SCREEN_STATE_CLEAR],
            "auth_type": "none",
            "details": "Mock or disconnected device",
            "is_pin_safe": False,
            "pin_error_detected": False,
            "desktop_is_large_all_white": False,
            "desktop_teams_pin_needed_white": False,
            "phone_fingerprint_prompt_detected": False,
            "desktop_all_white_pin_prompt_detected": False,
            "desktop_incorrect_pin_detected": False,
            "requires_keyguard_unlock": False,
            "requires_mam_pin": False,
            "requires_escape_for_pin": False,
        }

    # Simultaneously observe BOTH Desktop Mode Display and Phone Display #0!
    return await observe_teams_pin_dual_display_state(
        serial=ser,
        ext_display_id=ext_display_id,
        desktop_img=screen_img,
        phone_img=None,
        wake_phone_if_white=True,
        allow_dark_desktop_ocr=allow_dark_desktop_ocr,
    )


async def dismiss_teams_biometric_with_escape(
    serial: str,
    ext_display_id: Optional[int] = None,
    subtype: str = "fingerprint_blank_teams",
    use_pin_coords: Optional[List[int]] = None,
    actions: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    First response to the simultaneous Desktop all-white Teams screen + Phone fingerprint prompt:
      1. Sends HID ESC (`KEYCODE_ESCAPE` = 111) to dismiss the Phone biometric fingerprint dialog.
      2. Simultaneously re-observes BOTH Phone Display #0 and Desktop Mode Display (`#ext_id`) to verify:
           - Phone fingerprint reader is NO LONGER displayed on Display #0, AND
           - Desktop Mode Markdown editor screen remains large and all-white prompting for the PIN
             (`desktop_teams_all_white_pin_prompt` / `mam_pin_prompt`).
      3. NEVER enters any PIN digits.
    """
    act_log = actions if actions is not None else []
    ext_id = ext_display_id if (ext_display_id and ext_display_id > 0) else await detect_external_display_id(serial)

    resolved_subtype = subtype
    disp_target = "desktop"
    pin_coords: Optional[List[int]] = None
    ok_coords: Optional[List[int]] = None
    pin_error_eval: Optional[Dict[str, Any]] = None
    username_pw_eval: Optional[Dict[str, Any]] = None
    phone_fingerprint_dismissed = False
    desktop_white_pin_screen_verified = False
    post_escape_state = TEAMS_SCREEN_STATE_DESKTOP_PIN_NEEDED_WHITE
    last_dual_obs: Dict[str, Any] = {}

    await run_adb_shell("input -d 0 keyevent 224", serial, timeout=1.5)
    await asyncio.sleep(0.20)

    def _absorb_dual_obs(obs: Dict[str, Any]) -> bool:
        nonlocal resolved_subtype, disp_target, pin_coords, ok_coords
        nonlocal pin_error_eval, username_pw_eval, phone_fingerprint_dismissed
        nonlocal desktop_white_pin_screen_verified, post_escape_state, last_dual_obs
        last_dual_obs = obs
        post_escape_state = str(obs.get("screen_state") or TEAMS_SCREEN_STATE_CLEAR)

        if obs.get("desktop_incorrect_pin_detected") or obs.get("auth_type") == "pin_error":
            pin_error_eval = {
                "auth_type": "pin_error",
                "pin_error_detected": True,
                "error_text": obs.get("error_text"),
                "details": obs.get("details"),
                "display_target": obs.get("display_target") or "desktop",
                "screen_state": TEAMS_SCREEN_STATE_DESKTOP_INCORRECT_PIN,
            }
            return True

        if obs.get("auth_type") == "username_password":
            username_pw_eval = {
                "auth_type": "username_password",
                "details": obs.get("details"),
                "display_target": obs.get("display_target") or "desktop",
            }
            return True

        phone_eval = obs.get("phone_eval") or {}
        desktop_eval = obs.get("desktop_eval") or {}
        phone_fp_still_visible = bool(phone_eval.get("phone_fingerprint_prompt_detected"))
        desktop_explicit_pin = bool(obs.get("desktop_all_white_pin_prompt_detected"))
        desktop_large_white = bool(obs.get("desktop_is_large_all_white"))
        phone_pin_visible = bool(phone_eval.get("detected") and phone_eval.get("auth_subtype") == "mam_pin_prompt_phone")

        # Phone fingerprint prompt is confirmed gone when neither visual phone biometric nor an un-transitioned biometric window remains
        phone_fingerprint_dismissed = (
            not phone_fp_still_visible
            and (not bool(obs.get("biometric_window_active")) or desktop_explicit_pin or phone_pin_visible)
        )

        if desktop_explicit_pin and phone_fingerprint_dismissed:
            resolved_subtype = "mam_pin_prompt"
            disp_target = "desktop"
            pin_coords = desktop_eval.get("pin_field_coords") or obs.get("pin_field_coords")
            ok_coords = desktop_eval.get("ok_btn_coords") or obs.get("ok_btn_coords")
            desktop_white_pin_screen_verified = True
            post_escape_state = TEAMS_SCREEN_STATE_DESKTOP_ALL_WHITE_PIN_PROMPT
            return True

        if phone_pin_visible and phone_fingerprint_dismissed:
            resolved_subtype = "mam_pin_prompt_phone"
            disp_target = "phone"
            pin_coords = phone_eval.get("pin_field_coords") or obs.get("pin_field_coords")
            ok_coords = phone_eval.get("ok_btn_coords") or obs.get("ok_btn_coords")
            desktop_white_pin_screen_verified = bool(desktop_large_white)
            post_escape_state = TEAMS_SCREEN_STATE_DESKTOP_ALL_WHITE_PIN_PROMPT
            return True

        # Phone fingerprint reader is confirmed gone AND Desktop screen remains large & all-white prompting for PIN!
        if phone_fingerprint_dismissed and desktop_large_white:
            resolved_subtype = "mam_pin_prompt"
            disp_target = "desktop"
            pin_coords = desktop_eval.get("pin_field_coords") or obs.get("pin_field_coords")
            ok_coords = desktop_eval.get("ok_btn_coords") or obs.get("ok_btn_coords")
            desktop_white_pin_screen_verified = True
            post_escape_state = TEAMS_SCREEN_STATE_DESKTOP_ALL_WHITE_PIN_PROMPT
            return True

        # If both displays are completely clear (Teams already unlocked into dark Markdown editor), stop ESC retries!
        if post_escape_state == TEAMS_SCREEN_STATE_CLEAR and phone_fingerprint_dismissed and not desktop_large_white:
            resolved_subtype = "clear"
            desktop_white_pin_screen_verified = False
            return True

        return False

    # STEP 1 (FIRST RESPONSE): Send HID ESC (keyevent 111) to dismiss Phone biometric fingerprint prompt
    await direct_hid_to_display(serial, target_mode="phone", ext_display_id=ext_id)
    if ext_id and ext_id > 0:
        await run_adb_shell(
            f"input -d 0 keyevent 111; sleep 0.12; input keyevent 111; sleep 0.12; input -d {ext_id} keyevent 111",
            serial,
            timeout=2.5,
        )
    else:
        await run_adb_shell("input -d 0 keyevent 111; sleep 0.15; input keyevent 111", serial, timeout=2.0)
    act_log.append("Sent HID ESC (keyevent 111) as first response to dismiss Phone fingerprint prompt")
    await asyncio.sleep(0.75)

    obs_1 = await observe_teams_pin_dual_display_state(
        serial=serial,
        ext_display_id=ext_id,
        wake_phone_if_white=False,
        allow_dark_desktop_ocr=True,
    )
    resolved_after_first = _absorb_dual_obs(obs_1)

    # STEP 2 (FOLLOW-UP ONLY IF FINGERPRINT STILL DISPLAYED OR WHITE PIN PROMPT NOT YET READY):
    if not resolved_after_first:
        if ext_id and ext_id > 0:
            await direct_hid_to_display(serial, target_mode="desktop", ext_display_id=ext_id, focus_coords=[360, 180])
            await run_adb_shell(
                f"input -d {ext_id} keyevent 111; sleep 0.12; input -d 0 keyevent 111; sleep 0.12; input keyevent 111",
                serial,
                timeout=2.5,
            )
            act_log.append(
                f"Sent follow-up HID ESC (keyevent 111) across Desktop #{ext_id} & Phone #0 and re-observed both displays"
            )
        else:
            await run_adb_shell("input -d 0 keyevent 111; sleep 0.15; input keyevent 111", serial, timeout=2.0)
            act_log.append("Sent follow-up HID ESC (keyevent 111) on Phone #0 and re-observed both displays")
        await asyncio.sleep(0.80)
        obs_2 = await observe_teams_pin_dual_display_state(
            serial=serial,
            ext_display_id=ext_id,
            wake_phone_if_white=False,
            allow_dark_desktop_ocr=True,
        )
        _absorb_dual_obs(obs_2)

    if phone_fingerprint_dismissed and desktop_white_pin_screen_verified:
        act_log.append(
            "Verified after HID ESC: Phone fingerprint reader is gone from Display #0 and Desktop screen remains large & all-white prompting for PIN"
        )
    elif not phone_fingerprint_dismissed:
        act_log.append(
            "Warning after HID ESC: Phone fingerprint biometric prompt is still active on Display #0"
        )

    return {
        "escaped": True,
        "subtype": resolved_subtype,
        "display_target": disp_target,
        "pin_field_coords": pin_coords,
        "ok_btn_coords": ok_coords,
        "pin_prompt_visible": resolved_subtype in ("mam_pin_prompt", "mam_pin_prompt_phone"),
        "phone_fingerprint_dismissed": phone_fingerprint_dismissed,
        "desktop_white_pin_screen_verified": desktop_white_pin_screen_verified,
        "post_escape_state": post_escape_state,
        "dual_obs": last_dual_obs,
        "pin_error_eval": pin_error_eval,
        "username_pw_eval": username_pw_eval,
        "actions": act_log,
    }


async def auto_handle_pin_authentication(
    serial: Optional[str] = None,
    ext_display_id: Optional[int] = None,
    pin: Optional[str] = None,
    force: bool = False,
    screen_img: Optional[np.ndarray] = None,
    target_display: Optional[str] = None,
    reset_lockout_guard: bool = False,
    verify_after_submit: bool = True,
) -> Dict[str, Any]:
    """
    Executes the strict dual-display Microsoft Teams biometric + single-try PIN flow:
      1. Simultaneously observes BOTH Desktop Mode Display (`#ext_id`) and Phone Screen (`Display #0`)
         to classify all 4 canonical screen states:
           - `desktop_teams_pin_needed_white`       (Desktop Teams Markdown window all whited out)
           - `phone_fingerprint_biometric_prompt`   (Phone Display #0 biometric fingerprint prompt)
           - `desktop_teams_all_white_pin_prompt`   (Phone fingerprint dismissed & Desktop large all-white PIN prompt)
           - `desktop_teams_incorrect_pin`          (All-white Teams response showing 'Incorrect PIN')
      2. First response when fingerprint prompt / all-white Desktop Teams screen is detected:
         send HID `ESC` (`keyevent 111`), then re-observe BOTH displays to verify the Phone fingerprint
         reader is no longer displayed while Desktop remains large & all-white prompting for PIN.
      3. Strictly ONE single try: enters the configured Teams PIN accurately via HID numeric keyevents
         + HID `Enter` (`keyevent 66`) once.
      4. Immediately checks BOTH displays after Enter: if 'Incorrect PIN' (or persistent PIN prompt)
         appears, STOPS all automated input/capture immediately, trips the lockout guard, and sends
         a HIGH/CRITICAL priority stall alert to the Pixel 10 Rehydrate app.
    """
    import config
    teams_pin_default = str(getattr(config, "TEAMS_PIN", None) or getattr(config, "DEVICE_PIN", "2992") or "2992").strip()
    phone_unlock_pin_val = str(getattr(config, "PHONE_UNLOCK_PIN", "1213") or "1213").strip()
    if not pin:
        active_pin = teams_pin_default
    elif str(pin).strip() == phone_unlock_pin_val and teams_pin_default != phone_unlock_pin_val:
        active_pin = teams_pin_default
    else:
        active_pin = str(pin).strip()
    auto_pin_enabled = getattr(config, "AUTO_ENTER_PIN", True)

    if reset_lockout_guard:
        reset_teams_pin_lockout_guard("Explicit user reset before PIN attempt")

    if not auto_pin_enabled and not force:
        return {
            "status": "blocked_by_safety",
            "auth_detected": False,
            "auth_type": "none",
            "screen_state": TEAMS_SCREEN_STATE_CLEAR,
            "pin_submitted": False,
            "verified_cleared": False,
            "pin_sufficient": False,
            "lockout_protected": False,
            "high_priority_alert_sent": False,
            "keyguard_unlocked": False,
            "guard_state": get_teams_pin_lockout_guard(),
            "actions": ["Automated PIN entry is disabled in Settings (Safe Lock)"]
        }

    ser = await get_active_adb_serial(serial)
    if not ser or "mock" in str(ser).lower():
        return {
            "status": "mock",
            "auth_detected": False,
            "auth_type": "none",
            "screen_state": TEAMS_SCREEN_STATE_CLEAR,
            "pin_submitted": False,
            "verified_cleared": False,
            "pin_sufficient": True,
            "lockout_protected": False,
            "high_priority_alert_sent": False,
            "keyguard_unlocked": False,
            "guard_state": get_teams_pin_lockout_guard(),
            "actions": []
        }

    ext_id = ext_display_id if (ext_display_id and ext_display_id > 0) else await detect_external_display_id(ser)
    actions: List[str] = []
    keyguard_unlocked = False

    # 0. STRICT SINGLE-TRY LOCKOUT CIRCUIT BREAKER CHECK BEFORE TOUCHING ANY AUTH PROMPT
    guard = get_teams_pin_lockout_guard()
    if (guard.get("locked") or int(guard.get("attempts_this_incident", 0)) >= max(1, int(guard.get("max_auto_attempts", 1)))) and not reset_lockout_guard:
        msg = (
            f"Teams PIN auto-entry STOPPED by single-try lockout protection: "
            f"{guard.get('failure_reason') or 'previous attempt did not clear prompt'}. "
            "Refusing additional attempts to prevent Teams / Intune lockout."
        )
        actions.append(msg)
        return {
            "status": "blocked_lockout_guard",
            "auth_detected": True,
            "auth_type": "pin_lockout_guard",
            "screen_state": guard.get("last_screen_state") or TEAMS_SCREEN_STATE_DESKTOP_INCORRECT_PIN,
            "pin_submitted": False,
            "verified_cleared": False,
            "pin_sufficient": False,
            "lockout_protected": True,
            "high_priority_alert_sent": False,
            "keyguard_unlocked": False,
            "guard_state": guard,
            "message": msg,
            "actions": actions,
        }

    # 1. CRITICAL OS LOCKSCREEN GUARD: Ensure Phone Display #0 Android OS Lockscreen is unlocked (with PHONE_UNLOCK_PIN only)
    try:
        lock_state = await detect_phone_lockscreen_state(ser)
        if lock_state.get("keyguard_showing") or lock_state.get("input_restricted"):
            unlock_res = await unlock_phone_screen_1213(
                serial=ser,
                phone_pin=phone_unlock_pin_val,
                handle_teams_auth_after=False,
            )
            keyguard_unlocked = bool(unlock_res.get("keyguard_unlocked", False))
            actions.extend(unlock_res.get("actions", []))
            if not keyguard_unlocked:
                return {
                    "status": "keyguard_still_locked",
                    "auth_detected": True,
                    "auth_type": "phone_keyguard",
                    "screen_state": TEAMS_SCREEN_STATE_CLEAR,
                    "pin_submitted": False,
                    "verified_cleared": False,
                    "pin_sufficient": False,
                    "lockout_protected": False,
                    "high_priority_alert_sent": False,
                    "keyguard_unlocked": False,
                    "guard_state": get_teams_pin_lockout_guard(),
                    "actions": actions + ["Phone OS Lockscreen is still locked; refused to submit Teams PIN to OS Lockscreen"],
                }
            await asyncio.sleep(0.45)
    except Exception:
        pass

    # 2. SIMULTANEOUSLY OBSERVE BOTH DESKTOP MODE DISPLAY AND PHONE SCREEN (DISPLAY #0)
    #    Always pass `allow_dark_desktop_ocr=True` so direct Desktop PIN prompts (without fingerprint)
    #    in Dark Mode or modal overlay are detected immediately without sending ESC!
    auth_eval = await detect_auth_screen_type(
        ser,
        ext_id,
        screen_img=screen_img,
        check_window_and_phone=True,
        allow_dark_desktop_ocr=True,
    )
    auth_type = auth_eval.get("auth_type", "none")
    detected_screen_state = str(auth_eval.get("screen_state") or TEAMS_SCREEN_STATE_CLEAR)

    # 2b. STATE D ALREADY VISIBLE ("Incorrect PIN"): Stop automated input immediately & send HIGH-PRIORITY stall alert!
    if auth_type == "pin_error" or auth_eval.get("pin_error_detected") or auth_eval.get("desktop_incorrect_pin_detected"):
        if force and reset_lockout_guard:
            auth_type = "pin"
            auth_eval["auth_type"] = "pin"
            auth_eval["pin_error_detected"] = False
            auth_eval["desktop_incorrect_pin_detected"] = False
            if auth_eval.get("display_target") == "phone":
                auth_eval["auth_subtype"] = "mam_pin_prompt_phone"
            else:
                auth_eval["auth_subtype"] = "mam_pin_prompt"
            detected_screen_state = TEAMS_SCREEN_STATE_DESKTOP_ALL_WHITE_PIN_PROMPT
            actions.append("Proceeding with explicit user-triggered Teams PIN retry after lockout guard reset")
        else:
            err_txt = str(auth_eval.get("error_text") or auth_eval.get("details") or "Incorrect PIN")
            msg = f"All-white Teams screen displays 'Incorrect PIN' ({err_txt}) — automated input STOPPED to prevent lockout."
            actions.append(msg)
            halt_out = await _halt_and_alert_teams_pin_failure(
                reason=msg,
                error_text=err_txt,
                display_target=str(auth_eval.get("display_target") or "desktop"),
                screen_state=TEAMS_SCREEN_STATE_DESKTOP_INCORRECT_PIN,
                outcome="failed_pin_rejected",
                details=auth_eval,
            )
            return {
                "status": "blocked_lockout_guard",
                "auth_detected": True,
                "auth_type": "pin_error",
                "screen_state": TEAMS_SCREEN_STATE_DESKTOP_INCORRECT_PIN,
                "incorrect_pin_detected": True,
                "pin_submitted": False,
                "verified_cleared": False,
                "pin_sufficient": False,
                "lockout_protected": True,
                "high_priority_alert_sent": True,
                "alert_result": halt_out.get("alert_result"),
                "keyguard_unlocked": keyguard_unlocked,
                "guard_state": halt_out.get("guard_state") or get_teams_pin_lockout_guard(),
                "message": msg,
                "actions": actions,
            }

    # 3. If Username / Password / Account Chooser / MFA is detected: STRICTLY PROHIBIT PIN ENTRY!
    if auth_type == "username_password":
        msg = f"Username / Password / MFA prompt detected ({auth_eval.get('details')}). Suppressed automated PIN entry to prevent entering PIN into username field."
        actions.append(msg)
        try:
            from services.state import ws_manager
            await ws_manager.broadcast({
                "type": "auth_credential_required",
                "auth_type": "username_password",
                "message": msg,
                "details": auth_eval
            })
        except Exception:
            pass
        return {
            "status": "blocked_username_password",
            "auth_detected": True,
            "auth_type": "username_password",
            "screen_state": TEAMS_SCREEN_STATE_USERNAME_PASSWORD,
            "pin_submitted": False,
            "verified_cleared": False,
            "pin_sufficient": False,
            "lockout_protected": True,
            "high_priority_alert_sent": False,
            "keyguard_unlocked": keyguard_unlocked,
            "guard_state": get_teams_pin_lockout_guard(),
            "message": msg,
            "actions": actions
        }

    # 4. If no Teams auth prompt was auto-detected, check if user explicitly forced manual entry
    if auth_type != "pin":
        if force:
            fresh_obs = await observe_teams_pin_dual_display_state(
                serial=ser,
                ext_display_id=ext_id,
                wake_phone_if_white=True,
                allow_dark_desktop_ocr=True,
            )
            if fresh_obs.get("auth_type") == "pin":
                auth_eval = fresh_obs
                auth_type = "pin"
                detected_screen_state = str(fresh_obs.get("screen_state") or TEAMS_SCREEN_STATE_DESKTOP_ALL_WHITE_PIN_PROMPT)
            elif str(target_display or "").lower() == "phone":
                auth_eval = {
                    "auth_type": "pin",
                    "auth_subtype": "mam_pin_prompt_phone",
                    "screen_state": TEAMS_SCREEN_STATE_DESKTOP_ALL_WHITE_PIN_PROMPT,
                    "display_target": "phone",
                    "pin_field_coords": [540, 1035],
                    "ok_btn_coords": [540, 1145],
                    "keypad_enter_coords": [795, 2125],
                    "requires_escape_for_pin": False,
                }
                auth_type = "pin"
                detected_screen_state = TEAMS_SCREEN_STATE_DESKTOP_ALL_WHITE_PIN_PROMPT

        if auth_type != "pin":
            return {
                "status": "clean",
                "auth_detected": False,
                "auth_type": "none",
                "screen_state": TEAMS_SCREEN_STATE_CLEAR,
                "pin_submitted": False,
                "verified_cleared": True,
                "pin_sufficient": True,
                "lockout_protected": False,
                "high_priority_alert_sent": False,
                "keyguard_unlocked": keyguard_unlocked,
                "guard_state": get_teams_pin_lockout_guard(),
                "actions": actions
            }

    # 5. EXECUTE DUAL-DISPLAY ESC -> VERIFY -> SINGLE-TRY PIN + HID ENTER -> VERIFY FLOW
    pin_submitted = False
    escape_sent = False
    phone_fingerprint_dismissed = not bool(auth_eval.get("phone_fingerprint_prompt_detected"))
    desktop_white_pin_screen_verified = bool(auth_eval.get("desktop_all_white_pin_prompt_detected"))
    try:
        subtype = str(auth_eval.get("auth_subtype") or "")
        disp_target = str(auth_eval.get("display_target") or "desktop")
        pin_coords = auth_eval.get("pin_field_coords")
        ok_coords = auth_eval.get("ok_btn_coords")
        use_pin_coords = auth_eval.get("use_pin_btn_coords")

        # A. STATE A / STATE B (All-White Desktop Teams + Phone Fingerprint Prompt):
        #    FIRST RESPONSE = HID ESC key, then verify BOTH displays:
        #      - Phone fingerprint reader is NO LONGER displayed on Display #0, AND
        #      - Desktop Markdown editor white screen remains large & all-white prompting for PIN!
        if (
            auth_eval.get("requires_escape_for_pin")
            or auth_eval.get("phone_fingerprint_prompt_detected")
            or detected_screen_state in (
                TEAMS_SCREEN_STATE_PHONE_FINGERPRINT_PROMPT,
                TEAMS_SCREEN_STATE_DESKTOP_PIN_NEEDED_WHITE,
            )
            or subtype in ("fingerprint_blank_teams", "biometric_prompt_phone")
        ):
            escape_sent = True
            esc_res = await dismiss_teams_biometric_with_escape(
                serial=ser,
                ext_display_id=ext_id,
                subtype=subtype or "biometric_prompt_phone",
                use_pin_coords=use_pin_coords,
                actions=actions,
            )
            phone_fingerprint_dismissed = bool(esc_res.get("phone_fingerprint_dismissed", False))
            desktop_white_pin_screen_verified = bool(esc_res.get("desktop_white_pin_screen_verified", False))
            detected_screen_state = str(esc_res.get("post_escape_state") or detected_screen_state)

            if esc_res.get("pin_error_eval"):
                pe = esc_res["pin_error_eval"]
                err_txt = str(pe.get("error_text") or pe.get("details") or "Incorrect PIN")
                pe_disp = str(pe.get("display_target") or "desktop")
                msg = f"All-white Teams screen displays 'Incorrect PIN' ({err_txt}) after HID ESC — automated input STOPPED."
                actions.append(msg)
                halt_out = await _halt_and_alert_teams_pin_failure(
                    reason=msg,
                    error_text=err_txt,
                    display_target=pe_disp,
                    screen_state=TEAMS_SCREEN_STATE_DESKTOP_INCORRECT_PIN,
                    outcome="failed_pin_rejected",
                    details=pe,
                )
                return {
                    "status": "blocked_lockout_guard",
                    "auth_detected": True,
                    "auth_type": "pin_error",
                    "screen_state": TEAMS_SCREEN_STATE_DESKTOP_INCORRECT_PIN,
                    "incorrect_pin_detected": True,
                    "escape_sent": True,
                    "phone_fingerprint_dismissed": phone_fingerprint_dismissed,
                    "desktop_white_pin_screen_verified": False,
                    "pin_submitted": False,
                    "verified_cleared": False,
                    "pin_sufficient": False,
                    "lockout_protected": True,
                    "high_priority_alert_sent": True,
                    "alert_result": halt_out.get("alert_result"),
                    "keyguard_unlocked": keyguard_unlocked,
                    "guard_state": halt_out.get("guard_state") or get_teams_pin_lockout_guard(),
                    "message": msg,
                    "actions": actions,
                }

            if esc_res.get("username_pw_eval"):
                ue = esc_res["username_pw_eval"]
                return {
                    "status": "blocked_username_password",
                    "auth_detected": True,
                    "auth_type": "username_password",
                    "screen_state": TEAMS_SCREEN_STATE_USERNAME_PASSWORD,
                    "escape_sent": True,
                    "pin_submitted": False,
                    "verified_cleared": False,
                    "pin_sufficient": False,
                    "lockout_protected": True,
                    "high_priority_alert_sent": False,
                    "keyguard_unlocked": keyguard_unlocked,
                    "guard_state": get_teams_pin_lockout_guard(),
                    "message": ue.get("details") or "Username/password/MFA detected after Escape",
                    "actions": actions,
                }

            # If HID ESC already cleared Teams back to the normal dark editor, DO NOT type PIN!
            if detected_screen_state == TEAMS_SCREEN_STATE_CLEAR and phone_fingerprint_dismissed and not desktop_white_pin_screen_verified:
                _mark_teams_pin_verified_unlocked(disp_target)
                return {
                    "status": "ok",
                    "auth_detected": True,
                    "auth_type": "pin",
                    "screen_state": TEAMS_SCREEN_STATE_CLEAR,
                    "escape_sent": True,
                    "phone_fingerprint_dismissed": True,
                    "desktop_white_pin_screen_verified": False,
                    "pin_submitted": False,
                    "verified_cleared": True,
                    "pin_sufficient": True,
                    "lockout_protected": False,
                    "high_priority_alert_sent": False,
                    "keyguard_unlocked": keyguard_unlocked,
                    "guard_state": get_teams_pin_lockout_guard(),
                    "message": "Teams auth cleared after HID ESC without needing PIN entry",
                    "actions": actions,
                }

            # STRICT PRE-PIN GATE: Never submit PIN while the Phone fingerprint prompt is STILL visible!
            if not phone_fingerprint_dismissed and not force:
                msg = (
                    "Phone fingerprint biometric prompt remained visible on Display #0 after HID ESC — "
                    "stopped automated PIN entry to prevent misdirected input or lockout."
                )
                actions.append(msg)
                halt_out = await _halt_and_alert_teams_pin_failure(
                    reason=msg,
                    error_text="phone_fingerprint_prompt_persisted",
                    display_target="phone",
                    screen_state=TEAMS_SCREEN_STATE_PHONE_FINGERPRINT_PROMPT,
                    outcome="fingerprint_not_dismissed",
                    details=esc_res.get("dual_obs"),
                )
                return {
                    "status": "prompt_unconfirmed_manual_check",
                    "auth_detected": True,
                    "auth_type": "pin",
                    "auth_subtype": "biometric_prompt_phone",
                    "screen_state": TEAMS_SCREEN_STATE_PHONE_FINGERPRINT_PROMPT,
                    "display_target": "phone",
                    "escape_sent": True,
                    "phone_fingerprint_dismissed": False,
                    "desktop_white_pin_screen_verified": desktop_white_pin_screen_verified,
                    "pin_submitted": False,
                    "verified_cleared": False,
                    "pin_sufficient": False,
                    "lockout_protected": True,
                    "high_priority_alert_sent": True,
                    "alert_result": halt_out.get("alert_result"),
                    "keyguard_unlocked": keyguard_unlocked,
                    "guard_state": halt_out.get("guard_state") or get_teams_pin_lockout_guard(),
                    "message": msg,
                    "actions": actions,
                }

            if esc_res.get("pin_prompt_visible"):
                subtype = str(esc_res["subtype"])
                disp_target = str(esc_res["display_target"])
                pin_coords = esc_res.get("pin_field_coords") or pin_coords
                ok_coords = esc_res.get("ok_btn_coords") or ok_coords

        # Never blindly type PIN if neither Desktop all-white PIN prompt nor Phone Corporate Portal PIN prompt is confirmed!
        if subtype == "fingerprint_blank_teams" and not desktop_white_pin_screen_verified and not force:
            msg = (
                "Desktop screen is blank white, but neither an all-white Desktop Teams PIN prompt nor a Phone "
                "Corporate Portal PIN prompt could be verified after HID ESC. Stopped automated input."
            )
            actions.append(msg)
            halt_out = await _halt_and_alert_teams_pin_failure(
                reason=msg,
                error_text="prompt_unconfirmed",
                display_target="desktop",
                screen_state=TEAMS_SCREEN_STATE_DESKTOP_PIN_NEEDED_WHITE,
                outcome="prompt_unconfirmed",
            )
            return {
                "status": "prompt_unconfirmed_manual_check",
                "auth_detected": True,
                "auth_type": "pin",
                "auth_subtype": subtype,
                "screen_state": TEAMS_SCREEN_STATE_DESKTOP_PIN_NEEDED_WHITE,
                "display_target": "desktop",
                "escape_sent": escape_sent,
                "phone_fingerprint_dismissed": phone_fingerprint_dismissed,
                "desktop_white_pin_screen_verified": False,
                "pin_submitted": False,
                "verified_cleared": False,
                "pin_sufficient": False,
                "lockout_protected": True,
                "high_priority_alert_sent": True,
                "alert_result": halt_out.get("alert_result"),
                "keyguard_unlocked": keyguard_unlocked,
                "guard_state": halt_out.get("guard_state") or get_teams_pin_lockout_guard(),
                "message": msg,
                "actions": actions,
            }

        # B1. Teams / Corporate Portal PIN Prompt on Phone Screen (Display #0) — STRICTLY 1 TRY + HID ENTER
        if subtype == "mam_pin_prompt_phone" or (disp_target == "phone" and force):
            recheck_lock = await detect_phone_lockscreen_state(ser)
            if recheck_lock.get("keyguard_showing") or recheck_lock.get("input_restricted"):
                actions.append("Aborted sending Teams PIN to Display #0 because Android OS Keyguard is showing")
            else:
                px, py = (int(pin_coords[0]), int(pin_coords[1])) if (pin_coords and len(pin_coords) >= 2) else (540, 952)
                _teams_pin_lockout_guard["attempts_this_incident"] = int(_teams_pin_lockout_guard.get("attempts_this_incident", 0)) + 1
                _teams_pin_lockout_guard["last_attempt_ts"] = datetime.now().isoformat()
                _teams_pin_lockout_guard["last_display_target"] = "phone"
                _sync_teams_pin_guard_to_state()
                await direct_hid_to_display(ser, target_mode="phone", ext_display_id=ext_id, focus_coords=[px, py])
                hid_cmd = "input -d 0 keyevent 224; " + _build_hid_pin_entry_shell_cmd("-d 0", active_pin, (px, py))
                await run_adb_shell(hid_cmd, ser, timeout=4.5)
                pin_submitted = True
                actions.append(
                    f"Directed HID to Phone Display #0, focused PIN box ({px}, {py}), entered Teams PIN ({len(active_pin)} digits) [single try 1/1] via HID keyevents, and pressed HID ENTER (66)"
                )
                if (ser, "phone") in _frame_cache:
                    _frame_cache[(ser, "phone")]["ts"] = 0.0
                if (ser, "desktop") in _frame_cache:
                    _frame_cache[(ser, "desktop")]["ts"] = 0.0

        # B2. STATE C — All-White Teams PIN Prompt on Desktop Display (#ext_id) — STRICTLY 1 TRY + HID ENTER
        elif (
            subtype in ("mam_pin_prompt", "mam_pin_error_desktop")
            or desktop_white_pin_screen_verified
            or (disp_target == "desktop" and force)
        ) and ext_id and ext_id > 0:
            dw, dh = await get_display_dimensions(ser, ext_id)
            dw = dw if dw and dw > 0 else 1280
            dh = dh if dh and dh > 0 else 1024
            px, py = (int(pin_coords[0]), int(pin_coords[1])) if (pin_coords and len(pin_coords) >= 2) else (int(dw * 0.5), int(dh * 0.61))
            _teams_pin_lockout_guard["attempts_this_incident"] = int(_teams_pin_lockout_guard.get("attempts_this_incident", 0)) + 1
            _teams_pin_lockout_guard["last_attempt_ts"] = datetime.now().isoformat()
            _teams_pin_lockout_guard["last_display_target"] = "desktop"
            _sync_teams_pin_guard_to_state()
            await direct_hid_to_display(ser, target_mode="desktop", ext_display_id=ext_id, focus_coords=[px, py])
            hid_cmd = _build_hid_pin_entry_shell_cmd(f"-d {ext_id}", active_pin, (px, py))
            await run_adb_shell(hid_cmd, ser, timeout=4.5)
            pin_submitted = True
            actions.append(
                f"Directed HID to Desktop Display #{ext_id}, focused all-white Teams PIN box ({px}, {py}), entered Teams PIN ({len(active_pin)} digits) [single try 1/1] via HID keyevents, and pressed HID ENTER (66)"
            )
            if (ser, "desktop") in _frame_cache:
                _frame_cache[(ser, "desktop")]["ts"] = 0.0

        # C. MANDATORY POST-SUBMISSION DUAL-DISPLAY VERIFICATION:
        #    Detect State D ("Incorrect PIN"), persisted prompt, or secondary MFA — STOP INPUT + HIGH-PRIORITY ALERT!
        verified_cleared = False
        pin_sufficient = False
        lockout_protected = False
        incorrect_pin_detected = False
        high_priority_alert_sent = False
        alert_result: Optional[Dict[str, Any]] = None
        post_status = "ok"
        post_message = ""
        post_screen_state = TEAMS_SCREEN_STATE_CLEAR
        desktop_gutter_bounds = (0, 0)

        if pin_submitted and verify_after_submit:
            for check_idx, wait_s in enumerate((1.4, 1.3)):
                await asyncio.sleep(wait_s)
                post_obs = await observe_teams_pin_dual_display_state(
                    serial=ser,
                    ext_display_id=ext_id,
                    wake_phone_if_white=False,
                    allow_dark_desktop_ocr=True,
                )
                post_screen_state = str(post_obs.get("screen_state") or TEAMS_SCREEN_STATE_CLEAR)

                # 1. STATE D: Explicit "Incorrect PIN" / lockout warning -> STOP ALL INPUT + HIGH PRIORITY MONITOR ALERT!
                if post_obs.get("desktop_incorrect_pin_detected") or post_obs.get("auth_type") == "pin_error":
                    err_txt = str(post_obs.get("error_text") or "Incorrect PIN")
                    post_message = (
                        f"Teams rejected PIN with 'Incorrect PIN' ({err_txt}) on single attempt — "
                        "automated input STOPPED immediately and high-priority alert sent to Rehydrate."
                    )
                    actions.append(post_message)
                    halt_out = await _halt_and_alert_teams_pin_failure(
                        reason=post_message,
                        error_text=err_txt,
                        display_target=str(post_obs.get("display_target") or disp_target),
                        screen_state=TEAMS_SCREEN_STATE_DESKTOP_INCORRECT_PIN,
                        outcome="failed_pin_rejected",
                        details=post_obs,
                    )
                    post_status = "pin_attempt_failed_lockout_protected"
                    post_screen_state = TEAMS_SCREEN_STATE_DESKTOP_INCORRECT_PIN
                    incorrect_pin_detected = True
                    lockout_protected = True
                    high_priority_alert_sent = True
                    alert_result = halt_out.get("alert_result")
                    verified_cleared = False
                    pin_sufficient = False
                    break

                # 2. Secondary Username / Password / MFA prompt -> PIN alone NOT sufficient!
                if post_obs.get("auth_type") == "username_password":
                    post_message = (
                        f"Teams PIN was not sufficient — additional corporate sign-in / MFA required "
                        f"({post_obs.get('details')}). Automated input STOPPED."
                    )
                    actions.append(post_message)
                    halt_out = await _halt_and_alert_teams_pin_failure(
                        reason=post_message,
                        error_text="additional_mfa_required",
                        display_target=str(post_obs.get("display_target") or disp_target),
                        screen_state=TEAMS_SCREEN_STATE_USERNAME_PASSWORD,
                        outcome="pin_insufficient_additional_auth",
                        details=post_obs,
                    )
                    post_status = "pin_insufficient_additional_auth_required"
                    lockout_protected = True
                    high_priority_alert_sent = True
                    alert_result = halt_out.get("alert_result")
                    verified_cleared = False
                    pin_sufficient = False
                    break

                # 3. Cleanly cleared on BOTH displays -> verify desktop restored & mark unlocked!
                still_auth = bool(post_obs.get("auth_type") != "none" or post_obs.get("desktop_is_large_all_white"))
                if not still_auth:
                    try:
                        desk_after = await capture_display_screenshot(
                            target_display="desktop",
                            serial=ser,
                            display_id=ext_id,
                            max_cache_age_s=0.3,
                            bypass_lock=True,
                        )
                        if desk_after:
                            from ocr_engine import fast_detect_gutter_bounds
                            def _chk_desk_gutter(raw_b: bytes):
                                im = cv2.imdecode(np.frombuffer(raw_b, np.uint8), cv2.IMREAD_COLOR)
                                if im is None:
                                    return (0, 0)
                                return fast_detect_gutter_bounds(im, dpi_factor=1.0)
                            desktop_gutter_bounds = await asyncio.to_thread(_chk_desk_gutter, desk_after)
                    except Exception:
                        desktop_gutter_bounds = (0, 0)
                    _mark_teams_pin_verified_unlocked(disp_target)
                    verified_cleared = True
                    pin_sufficient = True
                    post_status = "ok"
                    post_screen_state = TEAMS_SCREEN_STATE_CLEAR
                    post_message = (
                        "Verified single-try Teams PIN cleared auth prompt and restored Desktop Mode editor"
                        + (f" (gutter Ln {desktop_gutter_bounds[0]}..{desktop_gutter_bounds[1]})" if desktop_gutter_bounds[0] > 0 else "")
                    )
                    actions.append(post_message)
                    break

                if check_idx == 1:
                    # Prompt persisted after 2.7s -> DO NOT RETRY! Stop input + send HIGH PRIORITY alert!
                    post_message = (
                        f"Teams PIN did NOT clear the all-white authentication prompt after single try "
                        f"({post_obs.get('details') or post_screen_state}). "
                        "Automated input STOPPED and high-priority alert sent to Rehydrate."
                    )
                    actions.append(post_message)
                    halt_out = await _halt_and_alert_teams_pin_failure(
                        reason=post_message,
                        error_text="prompt_persisted_after_single_try",
                        display_target=disp_target,
                        screen_state=post_screen_state,
                        outcome="failed_prompt_persisted",
                        details=post_obs,
                    )
                    post_status = "pin_attempt_failed_lockout_protected"
                    lockout_protected = True
                    high_priority_alert_sent = True
                    alert_result = halt_out.get("alert_result")
                    verified_cleared = False
                    pin_sufficient = False
        elif pin_submitted:
            verified_cleared = True
            pin_sufficient = True

        # Return HID back to desktop display once phone PIN entry is finished
        if disp_target == "phone" and ext_id and ext_id > 0:
            try:
                await direct_hid_to_display(ser, target_mode="desktop", ext_display_id=ext_id)
            except Exception:
                pass

        guard_after = get_teams_pin_lockout_guard()
        if actions and not lockout_protected:
            try:
                from services.state import ws_manager
                await ws_manager.broadcast({
                    "type": "pin_authentication_handled",
                    "pin_length": len(active_pin),
                    "auth_subtype": subtype or auth_eval.get("auth_subtype", "pin"),
                    "screen_state": post_screen_state,
                    "display_target": disp_target,
                    "pin_submitted": pin_submitted,
                    "verified_cleared": verified_cleared,
                    "pin_sufficient": pin_sufficient,
                    "lockout_protected": lockout_protected,
                    "guard_state": guard_after,
                    "message": post_message,
                    "actions": actions
                })
            except Exception:
                pass

        return {
            "status": post_status,
            "auth_detected": True,
            "auth_type": "pin_lockout_guard" if lockout_protected else "pin",
            "auth_subtype": subtype or auth_eval.get("auth_subtype", "pin"),
            "screen_state": post_screen_state,
            "screen_state_label": TEAMS_SCREEN_STATE_LABELS.get(post_screen_state, post_screen_state),
            "incorrect_pin_detected": incorrect_pin_detected,
            "display_target": disp_target,
            "escape_sent": escape_sent,
            "phone_fingerprint_dismissed": phone_fingerprint_dismissed,
            "desktop_white_pin_screen_verified": desktop_white_pin_screen_verified,
            "pin_submitted": pin_submitted,
            "verified_cleared": verified_cleared,
            "pin_sufficient": pin_sufficient,
            "lockout_protected": lockout_protected,
            "high_priority_alert_sent": high_priority_alert_sent,
            "alert_result": alert_result,
            "desktop_gutter_bounds": list(desktop_gutter_bounds),
            "keyguard_unlocked": keyguard_unlocked,
            "guard_state": guard_after,
            "message": post_message,
            "actions": actions
        }
    except Exception as e:
        return {
            "status": "error",
            "auth_detected": True,
            "auth_type": "pin",
            "screen_state": detected_screen_state,
            "pin_submitted": False,
            "verified_cleared": False,
            "pin_sufficient": False,
            "lockout_protected": False,
            "high_priority_alert_sent": False,
            "keyguard_unlocked": False,
            "guard_state": get_teams_pin_lockout_guard(),
            "error": str(e),
            "actions": actions
        }

# Exact verified Pixel 8 (1080x2404) Android SystemUI Keyguard Bouncer keypad coordinates on Display #0
PHONE_KEYPAD_COORDS_1080X2404: Dict[str, Tuple[int, int]] = {
    "1": (235, 1016),
    "2": (541, 1016),
    "3": (847, 1016),
    "4": (235, 1285),
    "5": (541, 1285),
    "6": (847, 1285),
    "7": (235, 1554),
    "8": (541, 1554),
    "9": (847, 1554),
    "DEL": (235, 1823),
    "0": (541, 1823),
    "ENTER": (847, 1823),
}


async def detect_phone_lockscreen_state(serial: Optional[str] = None) -> Dict[str, Any]:
    """
    Inspects Display #0 window policy and active window focus to distinguish:
      1. Android OS Phone Lockscreen (`keyguard_showing=True` or `input_restricted=True`):
         -> Requires Phone Unlock PIN `1213` (NEVER `2992`).
      2. Teams Biometric Prompt on Display #0 (`has_teams_biometric=True`, `keyguard_showing=False`):
         -> Dismiss with Escape (keyevent 111), then enter Teams Passcode `2992` on Teams PIN prompt.
      3. Unlocked Phone Screen (`keyguard_showing=False`, `input_restricted=False`):
         -> Phone is already unlocked; no Phone PIN (`1213`) entry needed.
    """
    ser = await get_active_adb_serial(serial)
    if not ser or "mock" in str(ser).lower():
        return {
            "status": "mock",
            "keyguard_showing": False,
            "input_restricted": False,
            "has_teams_biometric": False,
            "focused_window": "",
            "required_pin_type": "none",
        }

    res = await run_adb_shell(
        "dumpsys window policy | grep -E 'showing=|inputRestricted=|bouncerShowing='; "
        "dumpsys window | grep -E 'mCurrentFocus|mFocusedApp'",
        ser,
        timeout=2.5,
    )
    out = res.get("stdout", "") or ""
    out_low = out.lower()

    keyguard_showing = bool(re.search(r"\bshowing=true\b", out_low))
    input_restricted = bool(re.search(r"\binputrestricted=true\b", out_low))
    has_teams_biometric = any(k in out_low for k in ("biometricprompt", "authcontroller")) and not keyguard_showing

    if keyguard_showing or input_restricted:
        req_pin = "phone_unlock_1213"
    elif has_teams_biometric:
        req_pin = "teams_biometric_escape_then_2992"
    else:
        req_pin = "none"

    return {
        "status": "ok",
        "keyguard_showing": keyguard_showing,
        "input_restricted": input_restricted,
        "has_teams_biometric": has_teams_biometric,
        "focused_window": out.strip(),
        "required_pin_type": req_pin,
    }


async def unlock_phone_screen_1213(
    serial: Optional[str] = None,
    phone_pin: Optional[str] = None,
    handle_teams_auth_after: bool = False,
) -> Dict[str, Any]:
    """
    Wakes Display #0 and unlocks the Android OS Phone Lockscreen using strictly the
    Phone Unlock PIN (`1213`).

    CRITICAL SAFETY INVARIANTS (NEVER MIX UP THE TWO PINS):
      1. Phone OS Lockscreen (`Display #0`, `KeyguardServiceDelegate showing=true` / `com.android.systemui:id/pin_pad_grid`):
         -> Uses ONLY `1213` (`config.PHONE_UNLOCK_PIN`), tapped via `input touchscreen -d 0 tap <x> <y>`.
         -> NEVER enters `2992` on the Phone OS Lockscreen!
      2. Microsoft Teams Passcode (`2992`, `config.TEAMS_PIN`):
         -> Used ONLY when Microsoft Teams prompts for `"Enter your PIN"` (`mam_pin_prompt`).
         -> NEVER enters `1213` into Microsoft Teams!
    """
    import config

    ser = await get_active_adb_serial(serial)
    if not ser or "mock" in str(ser).lower():
        return {"status": "mock", "keyguard_unlocked": True, "pin_used": "1213", "actions": []}

    default_phone_pin = getattr(config, "PHONE_UNLOCK_PIN", "1213") or "1213"
    teams_pin_val = getattr(config, "TEAMS_PIN", "2992") or "2992"

    # Guard against accidentally passing Teams PIN (2992) into Phone Unlock function
    if not phone_pin or str(phone_pin).strip() == str(teams_pin_val).strip():
        active_phone_pin = str(default_phone_pin).strip()
    else:
        active_phone_pin = str(phone_pin).strip()

    actions: List[str] = []

    # 1. Wake Display #0 and check lockscreen state
    await run_adb_shell("input -d 0 keyevent 224", ser, timeout=1.5)
    lock_state = await detect_phone_lockscreen_state(ser)
    actions.append(
        f"Checked Display #0 state: keyguard_showing={lock_state.get('keyguard_showing')}, "
        f"input_restricted={lock_state.get('input_restricted')}, "
        f"required_pin_type={lock_state.get('required_pin_type')}"
    )

    keyguard_unlocked = False
    if lock_state.get("keyguard_showing") or lock_state.get("input_restricted"):
        # Kill any in-flight uiautomator dump so touchscreen tap commands on Display #0 never block
        await run_adb_shell("pkill -f uiautomator || true", ser, timeout=1.5)

        # Reveal Keyguard Bouncer keypad on Display #0
        await run_adb_shell(
            "input -d 0 keyevent 224; "
            "input -d 0 keyevent 82; "
            "input touchscreen -d 0 swipe 540 1900 540 600 250",
            ser,
            timeout=3.0,
        )
        await asyncio.sleep(0.35)

        # Build single shell command to clear any partial digits (DEL x6) and tap 1-2-1-3 + ENTER on Display #0
        del_x, del_y = PHONE_KEYPAD_COORDS_1080X2404["DEL"]
        ent_x, ent_y = PHONE_KEYPAD_COORDS_1080X2404["ENTER"]
        cmd_parts = [f"input touchscreen -d 0 tap {del_x} {del_y}" for _ in range(6)]
        cmd_parts.append("sleep 0.15")
        for ch in active_phone_pin:
            if ch in PHONE_KEYPAD_COORDS_1080X2404:
                kx, ky = PHONE_KEYPAD_COORDS_1080X2404[ch]
                cmd_parts.append(f"input touchscreen -d 0 tap {kx} {ky}")
                cmd_parts.append("sleep 0.12")
        cmd_parts.append(f"input touchscreen -d 0 tap {ent_x} {ent_y}")

        await run_adb_shell("; ".join(cmd_parts), ser, timeout=8.0)
        actions.append(
            f"Entered Phone Unlock PIN ({active_phone_pin}) + ENTER on Display #0 Android Keyguard keypad via touchscreen -d 0"
        )
        await asyncio.sleep(0.55)

        post_state = await detect_phone_lockscreen_state(ser)
        keyguard_unlocked = not (post_state.get("keyguard_showing") or post_state.get("input_restricted"))
        actions.append(
            f"Post-unlock Display #0 verification: keyguard_showing={post_state.get('keyguard_showing')}, "
            f"unlocked={keyguard_unlocked}"
        )
        lock_state = post_state
    else:
        keyguard_unlocked = True
        actions.append("Phone Display #0 is already unlocked (showing=false); skipped entering 1213")

    # 2. If Teams BiometricPrompt ('Access Teams' / 'Touch the fingerprint sensor') is active on Display #0,
    #    dismiss it with ESCAPE so Teams can prompt for Teams PIN 2992 on desktop mode.
    if lock_state.get("has_teams_biometric"):
        await run_adb_shell("input -d 0 keyevent 111", ser, timeout=1.5)
        actions.append("Dismissed Teams BiometricPrompt on Display #0 via ESCAPE (keyevent 111)")
        await asyncio.sleep(0.3)

    # Mark cached phone frame stale so UI immediately refreshes live unlocked phone screen while preserving fallback
    if (ser, "phone") in _frame_cache:
        _frame_cache[(ser, "phone")]["ts"] = 0.0

    teams_auth_result = None
    if handle_teams_auth_after:
        teams_auth_result = await auto_handle_pin_authentication(
            serial=ser,
            pin=teams_pin_val,
            force=True,
        )
        if teams_auth_result.get("actions"):
            actions.extend(teams_auth_result["actions"])

    return {
        "status": "ok",
        "keyguard_unlocked": keyguard_unlocked,
        "phone_pin_used": active_phone_pin if (not lock_state.get("keyguard_showing")) else None,
        "teams_pin_configured": teams_pin_val,
        "lock_state": lock_state,
        "teams_auth": teams_auth_result,
        "actions": actions,
    }


async def configure_display_awake_policies(
    serial: Optional[str] = None,
    pin: Optional[str] = None,
    unlock_phone: bool = True,
    handle_teams_pin: bool = False,
) -> Dict[str, Any]:
    ser = await get_active_adb_serial(serial)
    if not ser or "mock" in str(ser).lower():
        return {"status": "mock", "stay_on": True}

    import config
    phone_pin_val = getattr(config, "PHONE_UNLOCK_PIN", "1213") or "1213"

    result: Dict[str, Any] = {
        "status": "ok",
        "stay_on": True,
        "keyguard_unlocked": False,
        "auth_handled": False,
        "phone_unlock_pin": phone_pin_val,
        "teams_pin": getattr(config, "TEAMS_PIN", "2992") or "2992",
    }
    try:
        # 1. Enforce permanent stay-awake policy across all power connections & wake Display #0
        await run_adb_shell(
            "input -d 0 keyevent 224; "
            "svc power stayon true; "
            "settings put global stay_on_while_plugged_in 7; "
            "settings put system screen_off_timeout 2147483647; "
            "settings put global sleep_timeout -1; "
            "settings put secure lock_screen_lock_after_timeout 2147483647; "
            "settings put secure doze_enabled 0",
            ser,
            timeout=2.5
        )
        # 2. If unlock_phone is enabled, check & unlock Display #0 OS Lockscreen strictly with 1213 (never 2992)
        if unlock_phone:
            unlock_res = await unlock_phone_screen_1213(
                serial=ser,
                phone_pin=phone_pin_val,
                handle_teams_auth_after=handle_teams_pin,
            )
            result["keyguard_unlocked"] = bool(unlock_res.get("keyguard_unlocked", False))
            result["unlock_details"] = unlock_res
            if unlock_res.get("teams_auth") and unlock_res["teams_auth"].get("pin_submitted"):
                result["auth_handled"] = True
    except Exception as e:
        print(f"[configure_display_awake_policies] Note: {e}")
        result["error"] = str(e)
    return result

def parse_activities_by_display(dumpsys_output: str) -> Dict[int, Dict[str, Any]]:
    """
    Parses 'dumpsys activity activities' and organizes tasks, resumed activities,
    and package presence by display ID.
    """
    displays: Dict[int, Dict[str, Any]] = {}
    lines = dumpsys_output.splitlines()
    curr_disp = None
    curr_task_id = None

    for line in lines:
        sline = line.strip()
        disp_m = re.match(r'^(?:\s*)Display #(\d+)', sline)
        if disp_m:
            curr_disp = int(disp_m.group(1))
            if curr_disp not in displays:
                displays[curr_disp] = {
                    "file_preview_tasks": [],
                    "teams_tasks": [],
                    "resumed_activities": [],
                    "tasks": set()
                }
            curr_task_id = None
            continue

        if curr_disp is not None:
            # Terminate display scope when leaving the per-display tree
            if (
                sline.startswith("ActivityTaskSupervisor")
                or sline.startswith("Resumed activities in task")
                or sline.startswith("ResumedActivity:")
                or sline.startswith("Recent tasks:")
                or (not line.startswith(" ") and not line.startswith("\t") and not sline.startswith("Display #"))
            ):
                curr_disp = None
                continue

        if curr_disp is None:
            continue

        task_m = re.search(r'\bTask\{[0-9a-fA-F]+\s+#(\d+)', line)
        if task_m:
            curr_task_id = int(task_m.group(1))
            displays[curr_disp]["tasks"].add(curr_task_id)
            if "com.microsoft.teams" in line:
                if curr_task_id not in displays[curr_disp]["teams_tasks"]:
                    displays[curr_disp]["teams_tasks"].append(curr_task_id)

        act_m = re.search(r'ActivityRecord\{[0-9a-fA-F]+\s+u\d+\s+([^\s\}]+)(?:\s+t(\d+))?', line)
        if act_m:
            comp = act_m.group(1)
            tid = int(act_m.group(2)) if act_m.group(2) else curr_task_id
            if "FilePreviewActivity" in comp:
                if tid and tid not in displays[curr_disp]["file_preview_tasks"]:
                    displays[curr_disp]["file_preview_tasks"].append(tid)
            if "com.microsoft.teams" in comp:
                if tid and tid not in displays[curr_disp]["teams_tasks"]:
                    displays[curr_disp]["teams_tasks"].append(tid)

        top_m = re.search(r'topResumedActivity=ActivityRecord\{[0-9a-fA-F]+\s+u\d+\s+([^\s\}]+)', line)
        if top_m:
            displays[curr_disp]["resumed_activities"].append(top_m.group(1))

    return displays

async def enforce_markdown_only_on_desktop(
    serial: Optional[str] = None,
    ext_display_id: Optional[int] = None
) -> Dict[str, Any]:
    """
    Assures that the Markdown editor (FilePreviewActivity) ONLY opens and runs on the desktop mode screen
    (external display e.g. Display 11 / Display 8), without interfering with other apps on the phone screen
    (Display 0). Also handles Teams PIN prompts when visually confirmed on the desktop display.
    """
    ser = await get_active_adb_serial(serial)
    if not ser or "mock" in str(ser).lower():
        return {
            "status": "mock",
            "phone_cleared": False,
            "desktop_markdown_active": True,
            "actions": []
        }

    ext_id = ext_display_id if (ext_display_id and ext_display_id > 0) else await detect_external_display_id(ser)
    if not ext_id or ext_id <= 0:
        return {
            "status": "no_external_display",
            "phone_cleared": False,
            "desktop_markdown_active": False,
            "actions": ["No external desktop display detected"]
        }

    actions = []
    phone_cleared = False
    from services import state
    # GUARD 1: If Desktop Mode is disabled by user, strictly do NOT interfere with phone screen!
    if not getattr(state, "desktop_mode_enabled", True):
        return {
            "status": "desktop_mode_disabled",
            "phone_cleared": False,
            "desktop_markdown_active": False,
            "actions": ["Desktop mode disabled; phone screen is untouched for user interaction"]
        }

    # GUARD 2: Query activity stack across all displays first
    act_res = await run_adb_shell("dumpsys activity activities", ser, timeout=3.5)
    out = act_res.get("stdout", "") if act_res.get("status") == "ok" else ""
    parsed = parse_activities_by_display(out)

    disp0_info = parsed.get(0, {"file_preview_tasks": [], "teams_tasks": [], "resumed_activities": []})
    ext_info = parsed.get(ext_id, {"file_preview_tasks": [], "teams_tasks": [], "resumed_activities": []})

    # Check if FilePreviewActivity is the topResumedActivity on Phone Display (Display 0)
    # Never send HOME to Display 0 if the user is using another app (e.g., Audible) on Display 0!
    ext_md_tasks_list = list(ext_info.get("file_preview_tasks", []))
    is_disp0_top_md = any("FilePreviewActivity" in r for r in disp0_info.get("resumed_activities", []))

    if is_disp0_top_md and not ext_md_tasks_list:
        await run_adb_shell("input -d 0 keyevent 3", ser, timeout=1.5)
        actions.append("Dispatched HOME keyevent to phone display #0 to background FilePreviewActivity")
        phone_cleared = True
        await asyncio.sleep(0.1)

    # Check status on External Desktop Display
    is_top_resumed_md = any("FilePreviewActivity" in r for r in ext_info.get("resumed_activities", []))
    is_ext_md_resumed = is_top_resumed_md or len(ext_md_tasks_list) > 0
    is_any_md_open = "FilePreviewActivity" in out

    if not is_ext_md_resumed and not is_any_md_open:
        await run_adb_shell(
            f"monkey -p com.microsoft.teams -c android.intent.category.LAUNCHER 1 --display {ext_id} >/dev/null 2>&1",
            ser,
            timeout=3.0
        )
        actions.append(f"Launched / focused Teams on desktop display #{ext_id}")
        await asyncio.sleep(0.3)
    elif ext_md_tasks_list and not is_top_resumed_md:
        top_tid = ext_md_tasks_list[0]
        await run_adb_shell(f"cmd activity task to-front {top_tid} >/dev/null 2>&1", ser, timeout=1.5)
        actions.append(f"Focused topmost FilePreviewActivity task #{top_tid} on display #{ext_id}")

    # Direct HID to desktop display and silently assure virtual keyboard is closed on desktop display
    await direct_hid_to_display(ser, target_mode="desktop", ext_display_id=ext_id)
    await dismiss_keyboard(ser, ext_id)

    return {
        "status": "ok",
        "display_id": ext_id,
        "phone_cleared": phone_cleared,
        "desktop_markdown_active": is_ext_md_resumed or is_any_md_open,
        "actions": actions,
    }

async def reposition_keyboard_assistant_overlay(
    serial: Optional[str] = None,
    ext_display_id: Optional[int] = None,
    target_x: int = 600,
    target_y: int = 140
) -> bool:
    """
    Checks if Gboard's floating assistant / suggestion bar (InputMethod window) is showing
    over the editor content on the external desktop display.
    If showing, drags the handle from default center (1050, 310) to the user's chosen title bar
    location (target_x=600, target_y=140, outlined in yellow) so it does not block editor text or line numbers.
    """
    ser = await get_active_adb_serial(serial)
    if not ser:
        return False
    ext_id = ext_display_id if (ext_display_id and ext_display_id > 0) else await detect_external_display_id(ser)
    try:
        win_chk = await run_adb_shell("dumpsys window | grep -E 'InputMethod.*shown=true|mIsFloatingLayer=true'", ser, timeout=1.2)
        out = win_chk.get("stdout", "")
        if "InputMethod" in out or "mIsFloatingLayer=true" in out:
            await run_adb_shell(f"input -d {ext_id} draganddrop 1050 310 {target_x} {target_y} 300 >/dev/null 2>&1", ser, timeout=1.5)
            await asyncio.sleep(0.15)
            return True
    except Exception as ex:
        logger.warning(f"Error repositioning keyboard assistant overlay: {ex}")
    return False


async def ensure_editor_content_focused(
    serial: Optional[str] = None,
    ext_display_id: Optional[int] = None
) -> Dict[str, Any]:
    """
    Guarantees active input focus and blinking cursor on the Teams editor content:
      1. Brings topmost Teams FilePreviewActivity task to the foreground ONLY if not already topResumedActivity
      2. Directs Mouse & Keyboard HID to the external desktop display
      3. Suppresses soft IMEs before tapping so touch input never pops up handwriting/soft keyboard
      4. Taps safe editor content coordinates on external display
      5. Settle delay to let focus register
    """
    ser = await get_active_adb_serial(serial)
    if not ser:
        return {"status": "error", "message": "No active ADB serial"}

    ext_id = ext_display_id if (ext_display_id and ext_display_id > 0) else await detect_external_display_id(ser)
    actions = []

    # 1. Check if FilePreviewActivity is already the topResumedActivity on ext_id;
    #    ONLY call task focus / to-front if it is NOT already the focused top activity!
    try:
        task_res = await run_adb_shell("dumpsys activity activities", ser, timeout=2.5)
        stdout = task_res.get("stdout", "")
        parsed = parse_activities_by_display(stdout)
        ext_info = parsed.get(ext_id, {"file_preview_tasks": [], "teams_tasks": [], "resumed_activities": []})
        is_top_resumed_md = any("FilePreviewActivity" in r for r in ext_info.get("resumed_activities", []))
        ext_md_tasks_list = list(ext_info.get("file_preview_tasks", []))
        if not is_top_resumed_md:
            if ext_md_tasks_list:
                tid = ext_md_tasks_list[0]
                await run_adb_shell(f"cmd activity task to-front {tid} >/dev/null 2>&1", ser, timeout=1.0)
                actions.append(f"Brought topmost FilePreviewActivity task #{tid} to front on display {ext_id}")
            else:
                m_t = re.search(r'ActivityRecord\{[0-9a-fA-F]+\s+u\d+\s+com\.microsoft\.teams/[^\s]*FilePreviewActivity\s+t(\d+)\}', stdout)
                if m_t:
                    tid = m_t.group(1)
                    await run_adb_shell(f"cmd activity task to-front {tid} >/dev/null 2>&1", ser, timeout=1.0)
                    actions.append(f"Focused Teams FilePreviewActivity task #{tid} on display {ext_id}")
    except Exception as te:
        actions.append(f"Task focus note: {te}")

    # 2. Suppress soft keyboard policy BEFORE tapping canvas so touch tap never opens Gboard/handwriting pad
    await dismiss_keyboard(ser, ext_id)

    # 3. Direct HID and tap safe editor content coordinates on external desktop display
    disp_w, disp_h = await get_display_dimensions(ser, ext_id)
    focus_x = int(disp_w * 0.25) if disp_w > 0 else 320
    focus_y = int(disp_h * 0.38) if disp_h > 0 else 380
    await direct_hid_to_display(ser, target_mode="desktop", ext_display_id=ext_id, focus_coords=[focus_x, focus_y])
    await run_adb_shell(f"input -d {ext_id} tap {focus_x} {focus_y} >/dev/null 2>&1", ser, timeout=1.0)
    actions.append(f"Directed HID and tapped editor content canvas at ({focus_x}, {focus_y}) on display {ext_id}")

    # 4. Suppress soft keyboard policy after tap
    await dismiss_keyboard(ser, ext_id)
    actions.append("Dismissed soft keyboard")

    await asyncio.sleep(0.18)
    return {
        "status": "ok",
        "display_id": ext_id,
        "actions": actions
    }


async def pulse_display_awake_heartbeat(serial: Optional[str] = None):
    ser = await get_active_adb_serial(serial)
    if not ser:
        return
    try:
        ext_id = await detect_external_display_id(ser)
        if ext_id and ext_id > 0:
            await run_adb_shell(f"input -d {ext_id} keyevent 224", ser)
    except Exception:
        pass

async def awake_keepalive_loop():
    while True:
        try:
            await asyncio.sleep(15.0)
            ser = await get_active_adb_serial()
            if ser:
                from services import state
                # If desktop mode is disabled, user is working on the phone screen: DO NOT INTERFERE!
                if not getattr(state, "desktop_mode_enabled", True):
                    await run_adb_shell(
                        "ime enable com.google.android.inputmethod.latin/com.android.inputmethod.latin.LatinIME; "
                        "ime set com.google.android.inputmethod.latin/com.android.inputmethod.latin.LatinIME; "
                        "settings put secure show_ime_with_hard_keyboard 1",
                        ser,
                        timeout=1.5
                    )
                    continue

                # Only maintain power stay-awake policy and external display heartbeat in background;
                # NEVER auto-enter PINs or steal phone focus in the background keepalive loop!
                await configure_display_awake_policies(ser)
                await pulse_display_awake_heartbeat(ser)
                await dismiss_anr_dialogs(ser)
        except Exception:
            await asyncio.sleep(10.0)

async def mjpeg_stream_generator(mode: str = "desktop", serial: Optional[str] = None, fps: float = 2.0, quality: int = 75, max_dim: int = 960):
    eff_fps = max(fps, 4.0) if mode == "phone" else fps
    interval = 1.0 / max(0.5, min(eff_fps, 5.0))
    consecutive_errors = 0
    try:
        while True:
            jpg: Optional[bytes] = None
            try:
                jpg = await asyncio.wait_for(
                    capture_screen(mode=mode, serial=serial, quality=quality, max_dim=max_dim),
                    timeout=6.0,
                )
                consecutive_errors = 0
            except (asyncio.CancelledError, GeneratorExit):
                raise
            except Exception:
                consecutive_errors += 1
                # Fallback to cached frame or standby frame instead of silently terminating the MJPEG stream
                try:
                    ser_fb = _active_serial_cache or serial
                    cached_fb = _frame_cache.get((ser_fb, mode)) if ser_fb else None
                    if cached_fb:
                        jpg = await _get_cached_jpeg_async(cached_fb, quality=quality, max_dim=max_dim)
                except Exception:
                    jpg = None
                if not jpg and consecutive_errors >= 3:
                    try:
                        jpg = _get_or_create_standby_frame(mode)
                    except Exception:
                        jpg = None
            if jpg:
                yield b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: " + str(len(jpg)).encode() + b"\r\n\r\n" + jpg + b"\r\n"
            await asyncio.sleep(interval if consecutive_errors == 0 else min(2.0, interval + 0.4 * consecutive_errors))
    except (asyncio.CancelledError, GeneratorExit):
        pass

_ime_visible_cache: Dict[str, Any] = {"val": False, "ts": 0.0}

async def is_ime_visible(serial: Optional[str] = None, force_check: bool = False) -> bool:
    global _ime_visible_cache
    now = time.time()
    if not force_check and (now - _ime_visible_cache["ts"] < 2.0):
        return _ime_visible_cache["val"]
    try:
        ser = await get_active_adb_serial(serial)
        if not ser: return False
        chk = await run_adb_shell("dumpsys input_method", ser, timeout=2.0)
        out = chk.get("stdout", "")
        has_visible_window = False

        # Inspect all InputMethod windows in WindowManager (Android 14/15/16 uses 'touchable region=' or 'touchableRegion=')
        win_chk = await run_adb_shell("dumpsys window windows", ser, timeout=2.0)
        win_out = win_chk.get("stdout", "")
        found_ime_blk = False
        for m_blk in re.finditer(r'Window\{[^\}]*InputMethod[^\}]*\}:.*?(?=Window\{|\Z)', win_out, re.DOTALL):
            blk = m_blk.group(0)
            if "mViewVisibility=0x0" not in blk:
                continue
            m_tr = re.search(r'touchable\s*region=SkRegion\(\((\d+),(\d+),(\d+),(\d+)\)\)', blk, re.IGNORECASE)
            if m_tr:
                found_ime_blk = True
                l, t, r, b = map(int, m_tr.groups())
                height = b - t
                if height > 200 and b > 600:
                    has_visible_window = True
                    break
        if not found_ime_blk:
            if "mInputShown=true" in out and "mViewVisibility=0x0" in win_out:
                has_visible_window = not ("Display #2" in win_out)

        _ime_visible_cache = {"val": has_visible_window, "ts": now}
        return has_visible_window
    except Exception:
        return False

async def dismiss_keyboard(serial: Optional[str] = None, display_id: Optional[int] = None) -> bool:
    """Closes soft keyboard on Android desktop display without disturbing phone display or editor content."""
    ser = await get_active_adb_serial(serial)
    if not ser: return True
    try:
        from services import state
        # If desktop mode is disabled, user is working on the phone screen: NEVER DISMISS OR INTERFERE WITH KEYBOARD!
        if not getattr(state, "desktop_mode_enabled", True):
            await run_adb_shell(
                "ime enable com.google.android.inputmethod.latin/com.android.inputmethod.latin.LatinIME; "
                "ime set com.google.android.inputmethod.latin/com.android.inputmethod.latin.LatinIME; "
                "settings put secure show_ime_with_hard_keyboard 1",
                ser,
                timeout=1.5
            )
            return True

        # Enforce hardware keyboard IME suppression and disable soft IME popups on external desktop displays
        # so touch taps in the markdown editor never trigger Gboard handwriting pad or voice IME bar.
        await run_adb_shell(
            "settings put secure show_ime_with_hard_keyboard 0; "
            "settings put secure accessibility_soft_keyboard_mode 1; "
            "ime disable com.google.android.inputmethod.latin/com.android.inputmethod.latin.LatinIME >/dev/null 2>&1; "
            "ime disable com.google.android.tts/com.google.android.apps.speech.tts.googletts.settings.asr.voiceime.VoiceInputMethodService >/dev/null 2>&1",
            ser,
            timeout=1.8
        )

        # Check if IME is still visible on screen!
        if not await is_ime_visible(ser, force_check=True):
            _ime_visible_cache["val"] = False
            _ime_visible_cache["ts"] = time.time()
            return True

        # IME is confirmed visible: dismiss cleanly via keyevent 111 (KEYCODE_ESCAPE)
        did = display_id if (display_id is not None and display_id > 0) else await detect_external_display_id(ser)
        valid_d = sanitize_input_display_id(did)
        d_arg = f"-d {valid_d} " if (valid_d and valid_d > 0) else ""

        await run_adb_shell(f"input {d_arg}keyevent 111 >/dev/null 2>&1", ser, timeout=1.0)
        still_visible = await is_ime_visible(ser, force_check=True)
        _ime_visible_cache["val"] = still_visible
        _ime_visible_cache["ts"] = time.time()
        return not still_visible
    except Exception:
        return True

async def get_display_dimensions(serial: Optional[str] = None, display_id: Optional[int] = None) -> Tuple[int, int]:
    """Retrieves physical or override width and height for the given display ID."""
    ser = await get_active_adb_serial(serial)
    if not ser:
        return 1920, 1080
    did = display_id if (display_id is not None and display_id > 0) else await detect_external_display_id(ser)
    try:
        out = await run_adb_shell("dumpsys display", ser, timeout=3.0)
        stdout = out.get("stdout", "")
        pattern = rf'displayId\s+{did}.*?real\s+(\d+)\s+x\s+(\d+)'
        m = re.search(pattern, stdout, re.DOTALL)
        if m:
            return int(m.group(1)), int(m.group(2))
    except Exception:
        pass
    return 1920, 1080

async def dismiss_anr_dialogs(serial: Optional[str] = None, display_id: Optional[int] = None) -> Dict[str, Any]:
    """
    Detects and dismisses Application Not Responding (ANR) or frozen app dialogs (e.g. 'Pixel Launcher isn't responding').
    If Pixel Launcher is unresponsive on the desktop display, force-stops and restarts it cleanly to immediately
    unfreeze input dispatch and return responsiveness to the Markdown editor.
    """
    ser = await get_active_adb_serial(serial)
    if not ser or "mock" in str(ser).lower():
        return {"anr_detected": False, "actions": []}

    actions: List[str] = []
    try:
        # Check window manager for ANR dialogs across all displays
        chk = await run_adb_shell("dumpsys window windows | grep -iE 'Application Not Responding|isn\'t responding|Application Error|aerr'", ser, timeout=2.0)
        out = chk.get("stdout", "")

        proc_chk = await run_adb_shell("dumpsys activity processes | grep -iE 'not responding|anr'", ser, timeout=2.0)
        proc_out = proc_chk.get("stdout", "")

        has_anr = any(k in out for k in ["Application Not Responding", "isn't responding", "Application Error", "aerr"]) or ("not responding" in proc_out.lower())

        if not has_anr:
            return {"anr_detected": False, "actions": []}

        # 1. Check if Pixel Launcher is the unresponsive component
        is_launcher_anr = ("nexuslauncher" in out.lower()) or ("pixel launcher" in out.lower()) or ("nexuslauncher" in proc_out.lower())

        if is_launcher_anr:
            # Force stop Pixel Launcher. Android immediately restarts it cleanly in ~100ms.
            # This instantly dismisses the modal ANR dialog and unblocks touch/keyboard input dispatch!
            await run_adb_shell("am force-stop com.google.android.apps.nexuslauncher", ser, timeout=2.0)
            actions.append("Force-stopped unresponsive Pixel Launcher (auto-restarted cleanly by OS)")
            await asyncio.sleep(0.3)

        # 2. Broadcast system dialog dismissal
        await run_adb_shell("am broadcast -a android.intent.action.CLOSE_SYSTEM_DIALOGS", ser, timeout=1.5)
        actions.append("Broadcasted CLOSE_SYSTEM_DIALOGS")

        # 3. Dismiss on target display via coordinate taps and keyevents if dialog window persists
        did = display_id if (display_id is not None and display_id > 0) else await detect_external_display_id(ser)
        disp_w, disp_h = await get_display_dimensions(ser, did)
        valid_d = sanitize_input_display_id(did)
        d_pfx = f"-d {valid_d} " if valid_d else ""

        # Android 14/15 landscape ANR dialog button coordinates:
        # Center X = disp_w // 2 (960 on 1080p)
        # "Close app" button is at ~41.5% height (448 on 1080p)
        # "Wait" button is at ~50.5% height (545 on 1080p)
        cx = disp_w // 2
        cy_close = int(disp_h * 0.415)
        cy_wait = int(disp_h * 0.505)

        # Tap 'Wait' / 'Close app'
        if is_launcher_anr:
            await run_adb_shell(f"input {d_pfx}tap {cx} {cy_close} >/dev/null 2>&1", ser, timeout=1.5)
            actions.append(f"Tapped 'Close app' button at ({cx}, {cy_close}) on display #{did}")
        else:
            await run_adb_shell(f"input {d_pfx}tap {cx} {cy_wait} >/dev/null 2>&1", ser, timeout=1.5)
            actions.append(f"Tapped 'Wait' button at ({cx}, {cy_wait}) on display #{did}")

        # Send Escape / Back keyevent to dismiss any lingering dialog overlay
        await run_adb_shell(f"input {d_pfx}keyevent 111 >/dev/null 2>&1", ser, timeout=1.0)
        await asyncio.sleep(0.15)

        # 4. Bring Markdown Viewer window back to front
        try:
            from services import kiosk_service
            tasks = await kiosk_service.find_teams_task_targets(ser)
            md_task = tasks.get("markdown_viewer_task_id")
            if md_task:
                await run_adb_shell(f"cmd activity task to-front {md_task}", ser, timeout=2.0)
                actions.append(f"Restored Markdown editor window (Task #{md_task}) to front")
        except Exception:
            pass

        return {
            "anr_detected": True,
            "launcher_anr": is_launcher_anr,
            "actions": actions
        }
    except Exception as e:
        return {"anr_detected": False, "error": str(e), "actions": actions}

def _detect_window_caption_controls_cv(
    cv_img: Optional[np.ndarray],
    disp_w: Optional[int] = None,
    disp_h: Optional[int] = None,
    y_band: Optional[Tuple[int, int]] = None,
) -> Dict[str, Any]:
    """
    Inspects an Android Desktop Mode window caption bar for the 3 standard freeform controls:
      [Minimize '—']   [Maximize '□' OR Restore '❐']   [Close '×']
    Crucially distinguishes a single hollow square Maximize ('□') control (window NOT maximized)
    from a two-piece overlapping double-square Restore ('❐') control (window ALREADY maximized),
    preventing accidental un-maximization clicks while locking with sub-pixel accuracy onto '□'
    in both Light Mode and Dark Mode across shifted, left-clipped, or centered floating windows.
    """
    if cv_img is None or getattr(cv_img, "size", 0) == 0 or cv_img.shape[1] < 400:
        return {"detected": False, "has_maximize_icon": False, "has_restore_icon": False}

    try:
        h_img, w_img = cv_img.shape[:2]
        dw = int(disp_w or w_img)
        dh = int(disp_h or h_img)
        sx_disp = dw / float(max(1, w_img))
        sy_disp = dh / float(max(1, h_img))

        gray = cv2.cvtColor(cv_img, cv2.COLOR_BGR2GRAY) if cv_img.ndim == 3 else cv_img

        bands: List[Tuple[int, int]] = []
        if y_band is not None:
            yb1 = max(0, min(h_img - 10, int(y_band[0])))
            yb2 = max(yb1 + 10, min(h_img, int(y_band[1])))
            bands.append((yb1, yb2))
        else:
            # Primary Android Desktop caption bar band right below the top status bar
            bands.append((max(0, int(h_img * 0.032)), min(h_img, int(h_img * 0.125))))

        best_max_match: Optional[Dict[str, Any]] = None
        has_restore = False
        restore_coords: Optional[List[int]] = None

        for y1, y2 in bands:
            roi = gray[y1:y2, :]
            if roi.size == 0 or roi.shape[0] < 12:
                continue

            # Measure dark caption bar baseline luminance from the upper-right band
            bg_val = float(np.median(roi))
            if bg_val > 115.0:
                # Light/white region, not an Android dark desktop caption bar
                continue

            thr = max(115.0, min(185.0, bg_val + 65.0))
            mask = (roi > thr).astype(np.uint8) * 255
            num_labels, _, stats, centroids = cv2.connectedComponentsWithStats(mask)

            comps: List[Dict[str, Any]] = []
            for idx in range(1, num_labels):
                cx_box, cy_box, bw, bh, area = stats[idx]
                if area < 6 or bw > 48 or bh > 48:
                    continue
                cx_abs = float(centroids[idx][0])
                cy_abs = float(y1 + centroids[idx][1])
                if cx_abs < w_img * 0.22:
                    continue

                sub = roi[cy_box : cy_box + bh, cx_box : cx_box + bw]
                aspect = bw / float(max(1, bh))
                is_min_bar = bool(bw >= 11 and bh <= 6 and aspect >= 2.6)
                is_square_box = bool(11 <= bw <= 34 and 11 <= bh <= 34 and 0.68 <= aspect <= 1.45)

                is_hollow = False
                center_mean = 255.0
                if is_square_box and sub.size > 0:
                    iy1, iy2 = max(1, bh // 4), max(2, bh - bh // 4)
                    ix1, ix2 = max(1, bw // 4), max(2, bw - bw // 4)
                    center_patch = sub[iy1:iy2, ix1:ix2]
                    center_mean = float(np.mean(center_patch)) if center_patch.size > 0 else 255.0
                    top_e = float(np.max(sub[0:2, :]))
                    bot_e = float(np.max(sub[-2:, :]))
                    left_e = float(np.max(sub[:, 0:2]))
                    right_e = float(np.max(sub[:, -2:]))
                    edge_min = min(top_e, bot_e, left_e, right_e)
                    is_hollow = bool(edge_min > bg_val + 50.0 and center_mean < bg_val + 35.0)

                is_close_x = bool(
                    10 <= bw <= 26
                    and 10 <= bh <= 26
                    and 0.72 <= aspect <= 1.38
                    and not is_hollow
                    and center_mean > bg_val + 30.0
                )

                comps.append({
                    "x": int(cx_box),
                    "y": int(y1 + cy_box),
                    "w": int(bw),
                    "h": int(bh),
                    "cx": cx_abs,
                    "cy": cy_abs,
                    "area": int(area),
                    "is_min": is_min_bar,
                    "is_hollow": is_hollow,
                    "is_close": is_close_x,
                })

            for m_comp in comps:
                if not m_comp["is_hollow"]:
                    continue

                # Check if this hollow square has a Restore ('❐') bottom-left companion component nearby
                has_restore_companion = any(
                    (c is not m_comp)
                    and (-20.0 <= (c["cx"] - m_comp["cx"]) <= -2.0)
                    and (2.0 <= (c["cy"] - m_comp["cy"]) <= 20.0)
                    and (8 <= c["w"] <= 24 and 8 <= c["h"] <= 24)
                    for c in comps
                )

                # Look for a Close ('×') icon to the right at the same caption row
                close_cands = [
                    c for c in comps
                    if c is not m_comp
                    and c["is_close"]
                    and abs(c["cy"] - m_comp["cy"]) <= 10.0
                    and 34.0 <= (c["cx"] - m_comp["cx"]) <= 135.0
                ]
                if not close_cands:
                    continue
                close_c = min(close_cands, key=lambda c: c["cx"] - m_comp["cx"])
                dx_right = close_c["cx"] - m_comp["cx"]

                if has_restore_companion:
                    has_restore = True
                    restore_coords = [
                        int(round(m_comp["cx"] * sx_disp)),
                        int(round(m_comp["cy"] * sy_disp)),
                    ]
                    continue

                # Verify single-square Maximize ('□') geometry and look for Minimize ('—') on the left
                min_cands = [
                    c for c in comps
                    if c is not m_comp
                    and c["is_min"]
                    and (-6.0 <= (c["cy"] - m_comp["cy"]) <= 16.0)
                    and 34.0 <= (m_comp["cx"] - c["cx"]) <= 135.0
                    and abs((m_comp["cx"] - c["cx"]) - dx_right) <= 22.0
                ]
                has_min = len(min_cands) > 0
                min_c = min(min_cands, key=lambda c: abs((m_comp["cx"] - c["cx"]) - dx_right)) if has_min else None

                # A single Maximize '□' is larger (~18-22px) than the small inner square (~13px) of '❐'
                if not has_min and (m_comp["w"] < 15 or m_comp["h"] < 15):
                    continue

                est_br_img = min(w_img, int(round(close_c["cx"] + max(28.0, 0.57 * dx_right))))
                est_bt_img = max(0, int(round(m_comp["cy"] - 34.0)))
                cand = {
                    "detected": True,
                    "has_maximize_icon": True,
                    "has_restore_icon": has_restore,
                    "maximize_button": [
                        int(round(m_comp["cx"] * sx_disp)),
                        int(round(m_comp["cy"] * sy_disp)),
                    ],
                    "maximize_button_img": [int(round(m_comp["cx"])), int(round(m_comp["cy"]))],
                    "close_button_img": [int(round(close_c["cx"])), int(round(close_c["cy"]))],
                    "minimize_button_img": [int(round(min_c["cx"])), int(round(min_c["cy"]))] if min_c else None,
                    "has_minimize_companion": has_min,
                    "spacing_px": round(dx_right, 1),
                    "estimated_window_right_img": est_br_img,
                    "estimated_window_top_img": est_bt_img,
                    "estimated_window_right_disp": int(round(est_br_img * sx_disp)),
                    "estimated_window_top_disp": int(round(est_bt_img * sy_disp)),
                    "score": (2 if has_min else 1) * 100 + m_comp["area"],
                }
                if best_max_match is None or cand["score"] > best_max_match["score"]:
                    best_max_match = cand

        if best_max_match is not None:
            best_max_match["has_restore_icon"] = has_restore
            if restore_coords:
                best_max_match["restore_button"] = restore_coords
            return best_max_match

        return {
            "detected": bool(has_restore),
            "has_maximize_icon": False,
            "has_restore_icon": bool(has_restore),
            "restore_button": restore_coords,
        }
    except Exception:
        return {"detected": False, "has_maximize_icon": False, "has_restore_icon": False}


def _detect_floating_teams_window_cv(
    cv_img: Optional[np.ndarray],
    disp_w: int = 1920,
    disp_h: int = 1080,
    fast_cv_only: bool = False,
) -> Optional[Dict[str, Any]]:
    """
    Computer-vision detector for a floating, unmaximized, or off-screen-shifted freeform Teams
    window on the external desktop display (handles centered floating windows, left-shifted windows
    whose line-number gutter is clipped off-screen, right-shifted windows, white skeleton loaders,
    dark 'Your file is almost here' loading states, and both Light and Dark Mode editors).
    Returns dict with {'bounds': [bl, bt, br, bb], 'maximize_button': [mx, my], 'gutter_clipped': bool, 'reason': str}.
    """
    if cv_img is None or getattr(cv_img, "size", 0) == 0 or cv_img.shape[1] < 600:
        return None
    try:
        h_img, w_img = cv_img.shape[:2]
        scale_x = w_img / 1920.0
        scale_y = h_img / 1080.0
        sx_disp = disp_w / float(w_img)
        sy_disp = disp_h / float(h_img)
        gray_full = cv2.cvtColor(cv_img, cv2.COLOR_BGR2GRAY)

        def _refine_max_btn(bl: int, bt: int, br: int, bb: int) -> list:
            # First try exact caption-bar hollow-square '□' detection in this window's titlebar band
            cap_det = _detect_window_caption_controls_cv(
                cv_img,
                disp_w=disp_w,
                disp_h=disp_h,
                y_band=(max(0, bt + 4), min(h_img, bt + max(64, int(76 * scale_y)))),
            )
            if cap_det.get("has_maximize_icon") and cap_det.get("maximize_button"):
                return list(cap_det["maximize_button"])

            # Calibrated native-pixel offset fallback (Android Desktop caption '□' sits ~120px left of br, ~34px below bt)
            off_x = 120 if w_img >= 1100 else max(52, int(round(120 * (w_img / 1280.0))))
            off_y = 34 if h_img >= 800 else max(18, int(round(34 * (h_img / 1024.0))))
            mx = max(40, int(br - off_x))
            my = max(15, int(bt + off_y))
            x1 = max(0, min(w_img - 10, int(mx - 32)))
            x2 = max(x1 + 10, min(w_img, int(mx + 32)))
            y1 = max(0, min(h_img - 10, int(bt + 10)))
            y2 = max(y1 + 10, min(h_img, int(bt + max(56, off_y + 26))))
            roi = gray_full[y1:y2, x1:x2]
            if roi.size > 0:
                ys, xs = np.where(roi > 130)
                if len(xs) >= 6:
                    mx = int(np.mean(xs) + x1)
                    my = int(np.mean(ys) + y1)
            if w_img != disp_w or h_img != disp_h:
                mx = int(round(mx * sx_disp))
                my = int(round(my * sy_disp))
            return [mx, my]

        # 0. Primary Caption-Bar '□' Maximize Control Check (works in BOTH Light & Dark Mode,
        #    and catches left-shifted / gutter-clipped / right-shifted / unmaximized windows immediately!)
        top_cap = _detect_window_caption_controls_cv(cv_img, disp_w=disp_w, disp_h=disp_h)
        if top_cap.get("has_maximize_icon") and top_cap.get("maximize_button"):
            br_img = int(top_cap.get("estimated_window_right_img") or w_img)
            bt_img = int(top_cap.get("estimated_window_top_img") or int(38 * (h_img / 1024.0)))
            y_mid1, y_mid2 = int(h_img * 0.26), int(h_img * 0.78)
            left_edge_col = gray_full[y_mid1:y_mid2, :max(8, int(w_img * 0.04))]
            right_margin = gray_full[y_mid1:y_mid2, min(w_img - 8, br_img + 8):] if br_img < w_img - 20 else np.array([])
            left_mean_edge = float(np.mean(left_edge_col)) if left_edge_col.size > 0 else 0.0
            right_is_exposed = bool(br_img < w_img - 35)
            gutter_clipped_left = bool(right_is_exposed and (left_mean_edge > 120.0 or (right_margin.size > 0 and float(np.mean(right_margin)) < 65.0)))

            # Estimate visible bottom edge bb_img (e.g., if wallpaper shows below the floating window)
            bb_img = h_img
            if left_mean_edge > 120.0 and br_img > 100:
                row_m = np.mean(gray_full[int(h_img * 0.25):, :br_img], axis=1)
                bright_rs = np.where(row_m > 135.0)[0]
                if len(bright_rs) >= 20:
                    bb_img = int(h_img * 0.25) + int(bright_rs[-1])
            bl_img = 0
            if not gutter_clipped_left and left_mean_edge < 55.0:
                col_m = np.mean(gray_full[y_mid1:y_mid2, :br_img], axis=0)
                bright_cs = np.where(col_m > 135.0)[0]
                if len(bright_cs) >= 200:
                    bl_img = int(bright_cs[0])

            bounds_disp = [
                int(round(bl_img * sx_disp)),
                int(round(bt_img * sy_disp)),
                int(round(br_img * sx_disp)),
                int(round(bb_img * sy_disp)),
            ]
            reason_tag = (
                f"Left-shifted/unmaximized Teams window clipping line gutter (right edge x={bounds_disp[2]}/{disp_w}, □ Maximize at {top_cap['maximize_button']})"
                if gutter_clipped_left
                else f"Unmaximized Teams window detected via caption □ Maximize control at {top_cap['maximize_button']} (bounds {bounds_disp})"
            )
            return {
                "bounds": bounds_disp,
                "maximize_button": list(top_cap["maximize_button"]),
                "gutter_clipped": gutter_clipped_left,
                "window_reposition_required": True,
                "caption_controls": top_cap,
                "reason": reason_tag,
            }

        # 1. Check for bright white floating/shifted canvas with exposed dark desktop/Teams margin(s)
        y_mid1, y_mid2 = int(h_img * 0.28), int(h_img * 0.76)
        margin_w = max(12, int(w_img * 0.10))
        left_strip = gray_full[y_mid1:y_mid2, :margin_w]
        right_strip = gray_full[y_mid1:y_mid2, max(0, w_img - margin_w):]
        center_strip = gray_full[y_mid1:y_mid2, int(w_img * 0.28):int(w_img * 0.72)]

        lum_left = float(np.mean(left_strip)) if left_strip.size > 0 else 0.0
        lum_right = float(np.mean(right_strip)) if right_strip.size > 0 else 0.0
        lum_center = float(np.mean(center_strip)) if center_strip.size > 0 else 0.0

        is_centered_floating = (lum_center > 140.0 and lum_left < 55.0 and lum_right < 55.0)
        is_left_shifted_floating = (lum_center > 140.0 and lum_left > 140.0 and lum_right < 65.0)
        is_right_shifted_floating = (lum_center > 140.0 and lum_right > 140.0 and lum_left < 65.0)

        if is_centered_floating or is_left_shifted_floating or is_right_shifted_floating:
            col_means = np.mean(gray_full[y_mid1:y_mid2, :], axis=0)
            bright_cols = np.where(col_means > 135.0)[0]
            if len(bright_cols) >= int(300 * scale_x):
                bl = int(bright_cols[0])
                br = int(bright_cols[-1])
                if bl >= 35 or br <= w_img - 35:
                    row_means = np.mean(gray_full[:int(h_img * 0.96), bl:br], axis=1)
                    bright_rows = np.where(row_means > 135.0)[0]
                    canvas_top = int(bright_rows[0]) if len(bright_rows) > 0 else int(220 * scale_y)
                    bb = int(bright_rows[-1]) if len(bright_rows) > 0 else int(920 * scale_y)
                    # Floating window caption bar (+ optional file header bar) sits above the white canvas top.
                    # Compare row luminance inside [bl:br] against the exposed margin outside the window so we
                    # lock cleanly onto the window's actual caption top (bt) without matching dark desktop wallpaper.
                    bt = max(int(36 * (h_img / 1024.0)), canvas_top - int(96 * scale_y))
                    if canvas_top > int(60 * scale_y):
                        search_top = max(int(34 * (h_img / 1024.0)), canvas_top - int(185 * (h_img / 1024.0)))
                        cap_profile = np.mean(gray_full[search_top:canvas_top, bl:br], axis=1)
                        if bl >= 35:
                            bg_strip = gray_full[search_top:canvas_top, :max(12, bl - 10)]
                        else:
                            bg_strip = gray_full[search_top:canvas_top, min(w_img - 12, br + 10):]
                        bg_ref = float(np.median(bg_strip)) if bg_strip.size > 0 else 18.0
                        min_cap_lum = max(24.0, bg_ref + 8.0)
                        cap_rows = np.where((cap_profile >= min_cap_lum) & (cap_profile <= 85.0))[0]
                        if len(cap_rows) >= int(16 * scale_y):
                            bt = max(int(34 * (h_img / 1024.0)), search_top + int(cap_rows[0]))
                    bounds_disp = [
                        int(round(bl * sx_disp)),
                        int(round(bt * sy_disp)),
                        int(round(br * sx_disp)),
                        int(round(bb * sy_disp)),
                    ]
                    gutter_clipped = bool(is_left_shifted_floating and bl <= 4 and br <= w_img - 35)
                    return {
                        "bounds": bounds_disp,
                        "maximize_button": _refine_max_btn(bl, bt, br, bb),
                        "gutter_clipped": gutter_clipped,
                        "window_reposition_required": True,
                        "reason": (
                            f"Left-shifted floating window canvas detected via CV ({bounds_disp[2] - bounds_disp[0]}x{bounds_disp[3] - bounds_disp[1]}, right={bounds_disp[2]}/{disp_w}, gutter clipped)"
                            if gutter_clipped
                            else f"Floating white window canvas detected via CV ({bounds_disp[2] - bounds_disp[0]}x{bounds_disp[3] - bounds_disp[1]})"
                        ),
                    }

        # 2. Check for floating window inner 'Teams' titlebar or 'Your file is almost here' (Screenshot 3) via RapidOCR
        if fast_cv_only:
            return None
        from ocr_engine import get_rapid_ocr
        ocr = get_rapid_ocr()
        if ocr is not None:
            res, _ = ocr(cv_img)
            inner_teams_box = None
            has_almost_here = False
            for box, txt, _score in (res or []):
                pts = np.array(box)
                tx1, ty1 = int(pts[:, 0].min()), int(pts[:, 1].min())
                tx2, ty2 = int(pts[:, 0].max()), int(pts[:, 1].max())
                clean_low = str(txt).strip().lower()
                if "almost here" in clean_low or "almosthere" in clean_low.replace(" ", ""):
                    has_almost_here = True
                # A fullscreen Teams window has 'Teams' at (x ~ 85, y ~ 50); a floating window has 'Teams' at x > 220, y > 105
                if "team" in clean_low and tx1 >= int(220 * scale_x) and int(105 * scale_y) <= ty1 <= int(360 * scale_y):
                    inner_teams_box = (tx1, ty1, tx2, ty2)
                    break

            if inner_teams_box is not None or has_almost_here:
                if inner_teams_box is not None:
                    tx1, ty1, tx2, ty2 = inner_teams_box
                    bl = max(int(200 * scale_x), tx1 - int(68 * scale_x))
                    bt = max(int(80 * scale_y), ty1 - int(22 * scale_y))
                else:
                    bl = int(536 * scale_x)
                    bt = int(172 * scale_y)
                # Find right edge br of the floating window caption bar via the 3 bright window controls ('_', '[]', 'X')
                cap_y1 = max(0, bt + int(8 * scale_y))
                cap_y2 = min(h_img, bt + int(54 * scale_y))
                cap_x1 = max(bl + int(300 * scale_x), int(1050 * scale_x))
                cap_x2 = min(w_img - int(180 * scale_x), int(1620 * scale_x))
                cap_roi = gray_full[cap_y1:cap_y2, cap_x1:cap_x2]
                br = int(1384 * scale_x)
                if cap_roi.size > 0:
                    _, xs_cap = np.where(cap_roi > 135)
                    if len(xs_cap) >= 8:
                        rightmost_icon_x = int(np.max(xs_cap)) + cap_x1
                        br = min(w_img - int(100 * scale_x), rightmost_icon_x + int(36 * scale_x))
                bb = int(888 * scale_y)
                bounds_disp = [
                    int(round(bl * sx_disp)),
                    int(round(bt * sy_disp)),
                    int(round(br * sx_disp)),
                    int(round(bb * sy_disp)),
                ]
                return {
                    "bounds": bounds_disp,
                    "maximize_button": _refine_max_btn(bl, bt, br, bb),
                    "gutter_clipped": False,
                    "window_reposition_required": True,
                    "reason": f"Floating Teams window caption bar detected via CV at bounds {bounds_disp}",
                }
    except Exception:
        pass
    return None


async def is_editor_full_screen(
    serial: Optional[str] = None,
    display_id: Optional[int] = None,
    image_bytes: Optional[bytes] = None
) -> Dict[str, Any]:
    """
    Detects whether the Teams Markdown editor window (FilePreviewActivity) on the target
    desktop display is properly maximized & positioned on-screen vs freeform, floating,
    or shifted off-screen (e.g. left < 0 clipping the line number gutter).
    """
    ser = await get_active_adb_serial(serial)
    if not ser:
        return {
            "is_fullscreen": False,
            "mode": "unknown",
            "bounds": [0, 0, 0, 0],
            "task_id": None,
            "display_id": 0,
            "display_dimensions": [1920, 1080],
            "gutter_clipped": False,
            "window_reposition_required": False,
            "reason": "No active device connected via ADB"
        }

    did = display_id if (display_id is not None and display_id > 0) else await detect_external_display_id(ser)
    disp_w, disp_h = await get_display_dimensions(ser, did)

    out = await run_adb_shell("dumpsys activity activities", ser, timeout=4.0)
    stdout = out.get("stdout", "")

    # Restrict search to target display if present
    d_match = re.search(rf'Display #{did}\b.*?(?=Display #|\Z)', stdout, re.DOTALL)
    search_block = d_match.group(0) if d_match else stdout

    # Match active topResumedActivity or visible Task hosting FilePreviewActivity (or any floating Teams task on Display #did):
    m_top = re.search(r'(?:topResumedActivity|resumedActivity|mResumedActivity)[:=]\s*ActivityRecord\{[0-9a-fA-F]+\s+u0\s+com\.microsoft\.teams/[^\s]*FilePreviewActivity\s+t(\d+)\}', search_block)
    tid: Optional[int] = None
    if m_top:
        tid = int(m_top.group(1))
    else:
        m_top_any_teams = re.search(r'(?:topResumedActivity|resumedActivity|mResumedActivity)[:=]\s*ActivityRecord\{[0-9a-fA-F]+\s+u0\s+com\.microsoft\.teams/[^\s]+\s+t(\d+)\}', search_block)
        if m_top_any_teams:
            tid = int(m_top_any_teams.group(1))
        else:
            m_vis = re.search(r'Task\{[0-9a-fA-F]+\s+#(\d+)\b[^\}]*visible=true[^\}]*\}.*?ActivityRecord\{[0-9a-fA-F]+\s+u0\s+com\.microsoft\.teams/[^\s]*FilePreviewActivity', search_block, re.DOTALL)
            if m_vis:
                tid = int(m_vis.group(1))
            else:
                m_act = re.search(r'ActivityRecord\{[0-9a-fA-F]+\s+u0\s+com\.microsoft\.teams/[^\s]*FilePreviewActivity\s+t(\d+)\}', search_block)
                if not m_act:
                    m_act = re.search(r'ActivityRecord\{[0-9a-fA-F]+\s+u0\s+com\.microsoft\.teams/[^\s]*FilePreviewActivity\s+t(\d+)\}', stdout)
                if m_act:
                    tid = int(m_act.group(1))

    mode = "unknown"
    bounds = [0, 0, disp_w, disp_h]

    def _resolve_maximize_btn(bnds: list, img_b: Optional[bytes]) -> list:
        bl, bt, br, bb = bnds
        vis_br = max(120, min(disp_w, int(br)))
        vis_bt = max(0, min(disp_h - 60, int(bt)))
        off_x = 120 if disp_w >= 1100 else max(52, int(round(120 * (disp_w / 1280.0))))
        off_y = 34 if disp_h >= 800 else max(18, int(round(34 * (disp_h / 1024.0))))
        mx = max(40, min(disp_w - 40, int(vis_br - off_x)))
        my = max(15, min(disp_h - 20, int(vis_bt + off_y)))
        if img_b and len(img_b) > 2000:
            try:
                cv_im = cv2.imdecode(np.frombuffer(img_b, np.uint8), cv2.IMREAD_COLOR)
                if cv_im is not None:
                    hi, wi = cv_im.shape[:2]
                    # 1. Prefer exact CV single-hollow-square '□' Maximize control locator
                    cap_hit = _detect_window_caption_controls_cv(cv_im, disp_w=disp_w, disp_h=disp_h)
                    if cap_hit.get("has_maximize_icon") and cap_hit.get("maximize_button"):
                        return list(cap_hit["maximize_button"])
                    if vis_bt > int(disp_h * 0.08):
                        bt_img = int(round(vis_bt * (hi / float(max(1, disp_h)))))
                        cap_band = _detect_window_caption_controls_cv(
                            cv_im,
                            disp_w=disp_w,
                            disp_h=disp_h,
                            y_band=(max(0, bt_img + 4), min(hi, bt_img + max(64, int(76 * (hi / 1080.0))))),
                        )
                        if cap_band.get("has_maximize_icon") and cap_band.get("maximize_button"):
                            return list(cap_band["maximize_button"])

                    # 2. Bright-pixel centroid refinement inside the scaled expected Maximize button ROI
                    mx_i = int(round(mx * (wi / float(max(1, disp_w)))))
                    bt_i = int(round(vis_bt * (hi / float(max(1, disp_h)))))
                    x1 = max(0, min(wi - 10, mx_i - 30))
                    x2 = max(x1 + 10, min(wi, mx_i + 30))
                    y1 = max(0, min(hi - 10, bt_i + 8))
                    y2 = max(y1 + 10, min(hi, bt_i + max(56, int(off_y + 24))))
                    roi = cv_im[y1:y2, x1:x2]
                    if roi.size > 0:
                        gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
                        ys, xs = np.where(gray > 130)
                        if len(xs) >= 8:
                            mx = int(round((np.mean(xs) + x1) * (disp_w / float(wi))))
                            my = int(round((np.mean(ys) + y1) * (disp_h / float(hi))))
            except Exception:
                pass
        return [mx, my]

    if tid is not None:
        # Match task header line for FilePreviewActivity (with or without leading '*')
        m_head = re.search(rf'(?:\*\s+)?Task\{{[0-9a-fA-F]+\s+#{tid}\b[^}}]*?mode=(?P<mode>\w+)[^}}]*?\}}', search_block if search_block else stdout)
        if m_head:
            mode = m_head.group("mode").lower()

            # Isolate the task block to avoid picking up stale mGlobalConfig from other tasks
            task_pos = m_head.start()
            target_str = search_block if search_block else stdout
            next_task = re.search(r'\n\s*(?:\*\s+)?Task\{', target_str[task_pos + 1:])
            task_block = target_str[task_pos : task_pos + 1 + next_task.start()] if next_task else target_str[task_pos:]

            # Check direct bounds in task block (supporting NEGATIVE coordinates for off-screen shifted windows!)
            m_b = re.search(r'bounds=\[(?P<bl>-?\d+),(?P<bt>-?\d+)\]\[(?P<br>-?\d+),(?P<bb>-?\d+)\]', task_block[:600])
            if m_b:
                bounds = [int(m_b.group("bl")), int(m_b.group("bt")), int(m_b.group("br")), int(m_b.group("bb"))]
            else:
                m_mb = re.search(r'mBounds=Rect\((?P<rl>-?\d+),\s*(?P<rt>-?\d+)\s*-\s*(?P<rr>-?\d+),\s*(?P<rb>-?\d+)\)', task_block[:600])
                if m_mb:
                    bounds = [int(m_mb.group("rl")), int(m_mb.group("rt")), int(m_mb.group("rr")), int(m_mb.group("rb"))]
                else:
                    m_cfg = re.search(r'(?:CurrentConfiguration|mOverrideConfig)=.*?winConfig=\{[^\}]*?mBounds=Rect\((?P<rl>-?\d+),\s*(?P<rt>-?\d+)\s*-\s*(?P<rr>-?\d+),\s*(?P<rb>-?\d+)\)', task_block)
                    if m_cfg:
                        bounds = [int(m_cfg.group("rl")), int(m_cfg.group("rt")), int(m_cfg.group("rr")), int(m_cfg.group("rb"))]
                    elif mode == "fullscreen":
                        bounds = [0, 0, disp_w, disp_h]

            w_span = bounds[2] - bounds[0]
            h_span = bounds[3] - bounds[1]

            # Check BOTH total dimensions AND on-screen origin/clipping!
            # A freeform window shifted off-screen left (e.g. [-185, 38, 1095, 950] on 1280x1024)
            # has w_span == 1280 yet clips the ENTIRE line number gutter off the left edge!
            is_left_clipped = bounds[0] < -6
            is_left_inset = bounds[0] > 28
            is_right_inset = bounds[2] < disp_w - 40
            is_right_clipped = bounds[2] > disp_w + 28
            is_top_shifted = bounds[1] < -12 or bounds[1] > int(disp_h * 0.14)
            is_repositioned_or_clipped = bool(
                is_left_clipped or is_left_inset or is_right_inset or is_right_clipped or is_top_shifted
            )

            # In Android Desktop Mode, windows are mode='freeform' even when maximized.
            is_horiz_max = (w_span >= disp_w - 60) and not is_repositioned_or_clipped
            is_vert_max = (h_span >= disp_h - 200) and not is_top_shifted

            # If soft keyboard (IME) is visible, window height may temporarily be compressed;
            # do not treat an open keyboard on an otherwise horizontally-aligned maximized window as unmaximized.
            if not is_vert_max and is_horiz_max and not is_top_shifted:
                ime_up = await is_ime_visible(ser)
                if ime_up:
                    is_vert_max = True

            is_size_smaller = (w_span < disp_w - 60) or (h_span < disp_h - 200)
            if is_left_clipped:
                max_btn_resolved = await asyncio.to_thread(_resolve_maximize_btn, bounds, image_bytes)
                return {
                    "is_fullscreen": False,
                    "mode": mode,
                    "bounds": bounds,
                    "maximize_button": max_btn_resolved,
                    "gutter_clipped": True,
                    "window_reposition_required": True,
                    "task_id": tid,
                    "display_id": did,
                    "display_dimensions": [disp_w, disp_h],
                    "reason": (
                        f"Activity task #{tid} is shifted off-screen left "
                        f"(left={bounds[0]}px, right={bounds[2]}/{disp_w}px) clipping line gutter "
                        f"(freeform window mode {w_span}x{h_span})"
                    ),
                }

            if mode == "freeform" and (not is_horiz_max or not is_vert_max):
                max_btn_resolved = await asyncio.to_thread(_resolve_maximize_btn, bounds, image_bytes)
                return {
                    "is_fullscreen": False,
                    "mode": mode,
                    "bounds": bounds,
                    "maximize_button": max_btn_resolved,
                    "gutter_clipped": False,
                    "window_reposition_required": True,
                    "task_id": tid,
                    "display_id": did,
                    "display_dimensions": [disp_w, disp_h],
                    "reason": f"Activity task #{tid} is running in freeform window mode ({w_span}x{h_span})"
                }

            if not is_horiz_max or not is_vert_max:
                max_btn_resolved = await asyncio.to_thread(_resolve_maximize_btn, bounds, image_bytes)
                reason_str = (
                    f"Activity task #{tid} bounds ({w_span}x{h_span}) are smaller than display viewport ({disp_w}x{disp_h})"
                    if is_size_smaller
                    else f"Activity task #{tid} is offset/floating at bounds {bounds} on {disp_w}x{disp_h} viewport ({w_span}x{h_span})"
                )
                return {
                    "is_fullscreen": False,
                    "mode": mode,
                    "bounds": bounds,
                    "maximize_button": max_btn_resolved,
                    "gutter_clipped": False,
                    "window_reposition_required": True,
                    "task_id": tid,
                    "display_id": did,
                    "display_dimensions": [disp_w, disp_h],
                    "reason": reason_str,
                }

            # Even if dumpsys task #tid appears maximized, run ultra-fast (~2ms) CV caption-bar ('□') & floating
            # margin check off-loop (NEVER full-frame RapidOCR, which stalls 15-60s and times out event handlers!).
            if image_bytes and len(image_bytes) > 2000:
                try:
                    def _chk_floating_sync(raw_b, dw, dh):
                        im = cv2.imdecode(np.frombuffer(raw_b, np.uint8), cv2.IMREAD_COLOR)
                        return _detect_floating_teams_window_cv(im, dw, dh, fast_cv_only=True) if im is not None else None

                    cv_floating = await asyncio.to_thread(_chk_floating_sync, image_bytes, disp_w, disp_h)
                    if cv_floating:
                        return {
                            "is_fullscreen": False,
                            "mode": "freeform_cv",
                            "bounds": cv_floating["bounds"],
                            "maximize_button": cv_floating["maximize_button"],
                            "gutter_clipped": bool(cv_floating.get("gutter_clipped", False)),
                            "window_reposition_required": True,
                            "task_id": tid,
                            "display_id": did,
                            "display_dimensions": [disp_w, disp_h],
                            "reason": cv_floating["reason"],
                        }
                except Exception:
                    pass

            return {
                "is_fullscreen": True,
                "mode": mode,
                "bounds": bounds,
                "gutter_clipped": False,
                "window_reposition_required": False,
                "task_id": tid,
                "display_id": did,
                "display_dimensions": [disp_w, disp_h],
                "reason": f"Activity task #{tid} occupies full display bounds"
            }

    # Computer Vision fallback / sanity check if image_bytes provided (off-loop, fast CV only)
    if image_bytes and len(image_bytes) > 2000:
        try:
            def _chk_floating_fb_sync(raw_b, dw, dh):
                im = cv2.imdecode(np.frombuffer(raw_b, np.uint8), cv2.IMREAD_COLOR)
                if im is not None and im.shape[1] >= 600:
                    return _detect_floating_teams_window_cv(im, dw, dh, fast_cv_only=True)
                return None

            cv_floating = await asyncio.to_thread(_chk_floating_fb_sync, image_bytes, disp_w, disp_h)
            if cv_floating:
                return {
                    "is_fullscreen": False,
                    "mode": mode if mode != "unknown" else "windowed_margins",
                    "bounds": cv_floating["bounds"],
                    "maximize_button": cv_floating["maximize_button"],
                    "gutter_clipped": bool(cv_floating.get("gutter_clipped", False)),
                    "window_reposition_required": True,
                    "task_id": tid,
                    "display_id": did,
                    "display_dimensions": [disp_w, disp_h],
                    "reason": cv_floating["reason"],
                }
        except Exception:
            pass

    return {
        "is_fullscreen": True,
        "mode": mode if mode != "unknown" else "fullscreen",
        "bounds": bounds,
        "gutter_clipped": False,
        "window_reposition_required": False,
        "task_id": tid,
        "display_id": did,
        "display_dimensions": [disp_w, disp_h],
        "reason": "Markdown editor occupies full screen display bounds"
    }

async def maximize_floating_markdown_window(
    serial: Optional[str] = None,
    display_id: Optional[int] = None,
    image_bytes: Optional[bytes] = None
) -> Dict[str, Any]:
    """
    Detects if the Teams Markdown Editor (FilePreviewActivity) is running in a floating,
    unmaximized, or off-screen-shifted freeform window (which clips the line number gutter)
    and clicks the verified Maximize ('□') control in the foreground window's caption bar
    (with mouse-tap and caption-drag reposition fallbacks) to expand it cleanly to full screen.
    """
    ser = await get_active_adb_serial(serial)
    if not ser:
        return {"maximized": False, "was_floating": False, "was_repositioned": False, "reason": "No active device connected"}
    if "mock" in str(ser).lower() or "test" in str(ser).lower():
        return {"maximized": True, "was_floating": False, "was_repositioned": False, "actions": ["Verified full-screen window (mock)"]}

    from services.dag_trace_logger import trace_dag_event
    t_max_start = time.perf_counter()
    did = display_id if (display_id is not None and display_id > 0) else await detect_external_display_id(ser)
    snap = image_bytes or await capture_external_screenshot(ser, max_cache_age_s=0.0, bypass_lock=True)
    fs_status = await is_editor_full_screen(ser, did, image_bytes=snap)
    actions: List[str] = []
    gutter_clipped_before = bool(fs_status.get("gutter_clipped", False))

    if fs_status.get("is_fullscreen", True):
        return {
            "maximized": True,
            "was_floating": False,
            "was_repositioned": False,
            "gutter_clipped_before": False,
            "fullscreen_status": fs_status,
            "actions": ["Markdown editor is already maximized to full screen"]
        }

    disp_dims = fs_status.get("display_dimensions") or [1280, 1024]
    disp_w, disp_h = int(disp_dims[0] or 1280), int(disp_dims[1] or 1024)

    tid = fs_status.get("task_id")
    if tid:
        await run_adb_shell(f"cmd activity task to-front {tid} >/dev/null 2>&1", ser, timeout=2.0)
        await asyncio.sleep(0.15)

    bnds = fs_status.get("bounds") or [0, 38, int(disp_w * 0.85), int(disp_h * 0.92)]
    vis_br = max(160, min(disp_w, int(bnds[2])))
    vis_bt = max(0, min(disp_h - 60, int(bnds[1])))
    off_x = 120 if disp_w >= 1100 else max(52, int(round(120 * (disp_w / 1280.0))))
    off_y = 34 if disp_h >= 800 else max(18, int(round(34 * (disp_h / 1024.0))))
    default_max_btn = [max(40, min(disp_w - 40, vis_br - off_x)), max(15, min(disp_h - 20, vis_bt + off_y))]
    max_btn = fs_status.get("maximize_button") or default_max_btn
    mx, my = max(24, min(disp_w - 24, int(max_btn[0]))), max(14, min(disp_h - 20, int(max_btn[1])))
    valid_did = sanitize_input_display_id(did)
    disp_pfx = f"-d {valid_did} " if (valid_did and valid_did > 0) else ""

    trace_dag_event(
        "WINDOW_MAXIMIZE_START",
        node_id="window_maximize",
        level="INFO",
        message=f"Maximizing unmaximized/shifted Markdown window (task={tid}, display={did}, □=({mx},{my}))",
        serial=ser,
        display_id=did,
        task_id=tid,
        before_bounds=bnds,
        maximize_button=[mx, my],
        gutter_clipped_before=gutter_clipped_before,
        reason=fs_status.get("reason", ""),
    )

    # Attempt 1: Touch tap the verified Maximize ('□') control on the foreground window caption bar
    cmd1 = f"input {disp_pfx}tap {mx} {my}"
    r1 = await run_adb_shell(cmd1, ser, timeout=2.5)
    actions.append(f"Tapped foreground window Maximize (□) control at ({mx}, {my}) on display #{did}")
    await asyncio.sleep(0.85)

    snap_after = await capture_external_screenshot(ser, max_cache_age_s=0.0, bypass_lock=True)
    fs_after = await is_editor_full_screen(ser, did, image_bytes=snap_after)
    was_repositioned = False
    trace_dag_event(
        "WINDOW_MAXIMIZE_ATTEMPT",
        node_id="window_maximize",
        level="INFO" if fs_after.get("is_fullscreen") else "WARN",
        message=f"Attempt 1 (touch_tap) -> is_fullscreen={fs_after.get('is_fullscreen')}",
        attempt=1,
        method="touch_tap",
        cmd=cmd1,
        adb_status=r1.get("status"),
        adb_stderr=(r1.get("stderr") or "")[:160],
        after_bounds=fs_after.get("bounds"),
        is_fullscreen=fs_after.get("is_fullscreen"),
        gutter_clipped=fs_after.get("gutter_clipped"),
    )

    # Attempt 2: Fallback mouse tap on re-verified Maximize ('□') control if still unmaximized
    if not fs_after.get("is_fullscreen", True):
        if fs_after.get("maximize_button"):
            mx = max(24, min(disp_w - 24, int(fs_after["maximize_button"][0])))
            my = max(14, min(disp_h - 20, int(fs_after["maximize_button"][1])))
        cmd2 = f"input {disp_pfx}mouse tap {mx} {my}"
        r2 = await run_adb_shell(cmd2, ser, timeout=2.5)
        actions.append(f"Dispatched fallback mouse tap on Maximize (□) control at ({mx}, {my})")
        await asyncio.sleep(0.85)
        snap_after = await capture_external_screenshot(ser, max_cache_age_s=0.0, bypass_lock=True)
        fs_after = await is_editor_full_screen(ser, did, image_bytes=snap_after)
        trace_dag_event(
            "WINDOW_MAXIMIZE_ATTEMPT",
            node_id="window_maximize",
            level="INFO" if fs_after.get("is_fullscreen") else "WARN",
            message=f"Attempt 2 (mouse_tap) -> is_fullscreen={fs_after.get('is_fullscreen')}",
            attempt=2,
            method="mouse_tap",
            cmd=cmd2,
            adb_status=r2.get("status"),
            adb_stderr=(r2.get("stderr") or "")[:160],
            after_bounds=fs_after.get("bounds"),
            is_fullscreen=fs_after.get("is_fullscreen"),
            gutter_clipped=fs_after.get("gutter_clipped"),
        )

    # Attempt 3: Double-tap caption bar interior (standard Android Desktop maximize toggle)
    if not fs_after.get("is_fullscreen", True):
        cur_b_dt = fs_after.get("bounds") or bnds
        vis_bl_dt = max(0, int(cur_b_dt[0]))
        cur_br_dt = max(vis_bl_dt + 220, min(disp_w, int(cur_b_dt[2])))
        cur_bt_dt = max(0, min(disp_h - 80, int(cur_b_dt[1])))
        cap_cx = max(120, min(cur_br_dt - 260, (vis_bl_dt + cur_br_dt) // 2))
        cap_cy = max(24, min(disp_h - 40, cur_bt_dt + off_y))
        cmd_dt = f"input {disp_pfx}tap {cap_cx} {cap_cy}; sleep 0.08; input {disp_pfx}tap {cap_cx} {cap_cy}"
        r_dt = await run_adb_shell(cmd_dt, ser, timeout=3.0)
        actions.append(f"Double-tapped window caption bar interior at ({cap_cx}, {cap_cy})")
        await asyncio.sleep(0.85)
        snap_after = await capture_external_screenshot(ser, max_cache_age_s=0.0, bypass_lock=True)
        fs_after = await is_editor_full_screen(ser, did, image_bytes=snap_after)
        trace_dag_event(
            "WINDOW_MAXIMIZE_ATTEMPT",
            node_id="window_maximize",
            level="INFO" if fs_after.get("is_fullscreen") else "WARN",
            message=f"Attempt 3 (caption_double_tap) -> is_fullscreen={fs_after.get('is_fullscreen')}",
            attempt=3,
            method="caption_double_tap",
            cmd=cmd_dt,
            adb_status=r_dt.get("status"),
            after_bounds=fs_after.get("bounds"),
            is_fullscreen=fs_after.get("is_fullscreen"),
            gutter_clipped=fs_after.get("gutter_clipped"),
        )

    # Attempt 4: Reposition fallback — drag the window caption bar toward top-center to snap/recenter,
    # then click Maximize ('□') again if still not maximized (handles off-screen shifted freeform windows).
    if not fs_after.get("is_fullscreen", True):
        cur_b = fs_after.get("bounds") or bnds
        vis_bl = max(0, int(cur_b[0]))
        cur_br = max(vis_bl + 220, min(disp_w, int(cur_b[2])))
        cur_bt = max(0, min(disp_h - 80, int(cur_b[1])))
        drag_from_x = max(80, min(cur_br - 220, (vis_bl + cur_br) // 2))
        drag_from_y = max(20, min(disp_h - 40, cur_bt + off_y))
        drag_to_x = disp_w // 2
        drag_to_y = max(24, int(disp_h * 0.04))
        cmd3 = f"input {disp_pfx}swipe {drag_from_x} {drag_from_y} {drag_to_x} {drag_to_y} 350"
        await run_adb_shell(cmd3, ser, timeout=3.0)
        was_repositioned = True
        actions.append(
            f"Dragged window caption bar from ({drag_from_x}, {drag_from_y}) to ({drag_to_x}, {drag_to_y}) to reposition/snap"
        )
        await asyncio.sleep(0.75)
        snap_after = await capture_external_screenshot(ser, max_cache_age_s=0.0, bypass_lock=True)
        fs_after = await is_editor_full_screen(ser, did, image_bytes=snap_after)
        if not fs_after.get("is_fullscreen", True) and fs_after.get("maximize_button"):
            mx2 = max(24, min(disp_w - 24, int(fs_after["maximize_button"][0])))
            my2 = max(14, min(disp_h - 20, int(fs_after["maximize_button"][1])))
            await run_adb_shell(f"input {disp_pfx}tap {mx2} {my2}", ser, timeout=2.5)
            actions.append(f"Tapped repositioned window Maximize (□) control at ({mx2}, {my2})")
            await asyncio.sleep(0.85)
            snap_after = await capture_external_screenshot(ser, max_cache_age_s=0.0, bypass_lock=True)
            fs_after = await is_editor_full_screen(ser, did, image_bytes=snap_after)
            mx, my = mx2, my2
        trace_dag_event(
            "WINDOW_MAXIMIZE_ATTEMPT",
            node_id="window_maximize",
            level="INFO" if fs_after.get("is_fullscreen") else "ERROR",
            message=f"Attempt 4 (caption_drag_reposition) -> is_fullscreen={fs_after.get('is_fullscreen')}",
            attempt=4,
            method="caption_drag_reposition",
            cmd=cmd3,
            after_bounds=fs_after.get("bounds"),
            is_fullscreen=fs_after.get("is_fullscreen"),
            gutter_clipped=fs_after.get("gutter_clipped"),
        )

    await dismiss_keyboard(ser, did)
    maximized_ok = bool(fs_after.get("is_fullscreen", False))
    dur_max_ms = round((time.perf_counter() - t_max_start) * 1000, 1)
    trace_dag_event(
        "WINDOW_MAXIMIZE_RESULT",
        node_id="window_maximize",
        level="INFO" if maximized_ok else "ERROR",
        message=f"Window maximize {'SUCCEEDED' if maximized_ok else 'FAILED'} in {dur_max_ms}ms",
        maximized=maximized_ok,
        was_floating=True,
        was_repositioned=was_repositioned,
        gutter_clipped_before=gutter_clipped_before,
        gutter_clipped_after=bool(fs_after.get("gutter_clipped", False)),
        before_bounds=bnds,
        after_bounds=fs_after.get("bounds"),
        clicked_coords=[mx, my],
        duration_ms=dur_max_ms,
        actions=actions,
    )
    try:
        from services import state
        state.latest_telemetry["editor_fullscreen"] = maximized_ok
    except Exception:
        pass
    return {
        "maximized": maximized_ok,
        "was_floating": True,
        "was_repositioned": was_repositioned,
        "gutter_clipped_before": gutter_clipped_before,
        "clicked_coords": [mx, my],
        "snapshot_bytes": snap_after,
        "fullscreen_status": fs_after,
        "actions": actions
    }

async def auto_fix_viewport(serial: Optional[str] = None, display_id: Optional[int] = None) -> Dict[str, Any]:
    """
    High-speed viewport auto-fix & keyboard dismiss for external desktop displays:
    1. Sends AUTO_REFRESH_DISPLAY broadcast to Rehydrate Kiosk app.
    2. Brings the editor task to front, and maximizes/repositions if floating or gutter-clipped
       (never resizes via `cmd activity task resize` which reloads Teams Chromium WebView).
    3. Dismisses any visible IME / soft keyboard cleanly on primary display (disp 0) without sending Escape to editor.
    4. Enforces hardware keyboard IME suppression.
    """
    ser = await get_active_adb_serial(serial)
    if not ser:
        return {"status": "error", "message": "No active device connected"}

    if display_id is None or display_id <= 0:
        disp_id = await detect_external_display_id(ser)
        display_id = disp_id if disp_id > 0 else (12 if ("10" in current_device_model.lower() or "mustang" in current_device_model.lower()) else 4)

    disp_w, disp_h = await get_display_dimensions(ser, display_id)

    # Dynamically calibrate DPI to optimal 24-35 lines viewport height (only modifies density if changed)
    calib = await calibrate_display_dpi(ser, display_id)
    act_dpi = calib.get("active_dpi", 220)

    # Do NOT execute cmd activity task resize on FilePreviewActivity; doing so corrupts the Chromium WebView
    # and forces Teams to reload, blanking out the editor and turning the canvas white.
    # Assure Markdown only opens and runs on desktop display and clear any phone screen conflicts
    await enforce_markdown_only_on_desktop(ser, display_id)

    cmd = (
        f"am broadcast -a com.rehydrate.app.action.AUTO_REFRESH_DISPLAY --ei display_id {display_id} >/dev/null 2>&1; "
        f"settings put secure show_ime_with_hard_keyboard 0"
    )
    res = await run_adb_shell(cmd, ser, timeout=4.0)

    is_open = await is_ime_visible(ser, force_check=True)
    if is_open:
        await dismiss_keyboard(ser, display_id)
        is_open = await is_ime_visible(ser, force_check=True)

    # Capture fresh desktop frame so CV caption-bar ('□') & left-shifted gutter-clip detection runs alongside dumpsys
    snap_fs = None
    if "mock" not in str(ser).lower():
        try:
            snap_fs = await capture_external_screenshot(ser, max_cache_age_s=0.0, bypass_lock=True)
        except Exception:
            snap_fs = None

    # Check fullscreen status post-fix and maximize/reposition freeform floating window if needed
    fs_status = await is_editor_full_screen(ser, display_id, image_bytes=snap_fs)
    was_maximized_now = False
    if not fs_status.get("is_fullscreen", True):
        max_res = await maximize_floating_markdown_window(ser, display_id, image_bytes=snap_fs)
        was_maximized_now = bool(max_res.get("maximized", False))
        post_snap = max_res.get("snapshot_bytes")
        fs_status = max_res.get("fullscreen_status") or await is_editor_full_screen(
            ser, display_id, image_bytes=post_snap
        )
        # If maximizing revealed a Light Mode editor (with real text, not blank-white auth), switch to Dark Mode
        if post_snap and len(post_snap) > 2000 and "mock" not in str(ser).lower():
            try:
                im_af = cv2.imdecode(np.frombuffer(post_snap, np.uint8), cv2.IMREAD_COLOR)
                if im_af is not None:
                    h_af, w_af = im_af.shape[:2]
                    g_af = cv2.cvtColor(
                        im_af[int(h_af * 0.16):int(h_af * 0.84), int(w_af * 0.08):int(w_af * 0.92)],
                        cv2.COLOR_BGR2GRAY,
                    )
                    lum_af = float(np.mean(g_af)) if g_af.size > 0 else 0.0
                    std_af = float(np.std(g_af)) if g_af.size > 0 else 0.0
                    auth_af = await asyncio.to_thread(detect_teams_auth_or_fingerprint_screen_cv, im_af)
                    if not auth_af.get("detected") and lum_af >= 55.0 and std_af > 16.0:
                        from services.ui_automator_service import select_dark_mode
                        await select_dark_mode(serial=ser, display_id=display_id)
            except Exception:
                pass
        # Schedule immediate live alignment refresh so UI clears the red 'FAIL: Maximize Window (□)' overlay
        if was_maximized_now and "mock" not in str(ser).lower():
            try:
                asyncio.create_task(check_and_update_alignment(ser))
            except Exception:
                pass

    try:
        from services import state
        state.latest_telemetry["keyboard_visible"] = is_open
        state.latest_telemetry["editor_fullscreen"] = fs_status.get("is_fullscreen", True)
        await state.ws_manager.broadcast({
            "type": "viewport_refreshed",
            "display_id": display_id,
            "keyboard_closed": not is_open,
            "keyboard_visible": is_open,
            "is_fullscreen": fs_status.get("is_fullscreen", True),
            "fullscreen_status": fs_status
        })
    except Exception:
        pass

    return {
        "status": "ok",
        "display_id": display_id,
        "keyboard_closed": not is_open,
        "keyboard_visible": is_open,
        "is_fullscreen": fs_status.get("is_fullscreen", True),
        "fullscreen_status": fs_status,
        "output": res.get("stdout", "")
    }

async def ensure_adb_keyboard_closed(serial: Optional[str] = None) -> bool:
    """
    Suppresses the on-screen soft keyboard without resizing tasks or reflowing documents.
    """
    return await dismiss_keyboard(serial)

def get_available_device_profiles() -> List[Dict[str, Any]]:
    try:
        import db
        db_profs = db.get_device_profiles()
        if db_profs:
            return db_profs
    except Exception:
        pass
    return list(DEVICE_PROFILES.values())

async def extract_device_hardware_specs(serial: Optional[str] = None) -> Dict[str, Any]:
    """
    Dynamically extracts physical hardware parameters (DPI, resolution, display IDs, HID characteristics)
    directly from the active Android device over ADB with zero hardcoding.
    """
    ser = await get_active_adb_serial(serial)
    if not ser or "mock" in str(ser).lower():
        return {
            "status": "mock",
            "serial": ser or "mock:5555",
            "model": "Simulated Device",
            "manufacturer": "Android",
            "product_name": "generic",
            "display_name": "Simulated Android Display (1920x1080 @ 220 DPI)",
            "display_id": 8,
            "display_width": 1920,
            "display_height": 1080,
            "physical_width": 1920,
            "physical_height": 1080,
            "physical_dpi": 220,
            "override_dpi": 220,
            "active_dpi": 220,
            "dpi_factor": 1.375,
            "lines_per_page": 24,
            "scroll_padding_lines": 4,
            "step_size": 28,
            "arrow_count_init": 28,
            "arrow_count_step": 28,
            "settle_delay_ms": 50,
            "hid_config": {
                "ctrl_keycode": 113,
                "home_keycode": 122,
                "end_keycode": 123,
                "down_keycode": 20,
                "settle_delay_ms": 50,
                "key_repeat_delay_ms": 15,
                "dispatch_method": "accelerated_batch",
                "scroll_padding_lines": 4,
                "arrow_count_init": 28,
                "arrow_count_step": 28
            }
        }

    m_res = await run_adb_shell("getprop ro.product.model", ser, timeout=2.0)
    model = (m_res.get("stdout") or "Android Device").strip()

    mfg_res = await run_adb_shell("getprop ro.product.manufacturer", ser, timeout=2.0)
    manufacturer = (mfg_res.get("stdout") or "").strip()

    dev_res = await run_adb_shell("getprop ro.product.device", ser, timeout=2.0)
    product_name = (dev_res.get("stdout") or "").strip()

    did = await detect_external_display_id(ser, force_refresh=True)

    phys_w, phys_h = 1920, 1080
    sz_res = await run_adb_shell(f"wm size -d {did}", ser, timeout=2.0)
    out_sz = sz_res.get("stdout", "") if sz_res.get("status") == "ok" else ""
    if m_phys := re.search(r'Physical size:\s*(\d+)x(\d+)', out_sz):
        d1, d2 = int(m_phys.group(1)), int(m_phys.group(2))
        phys_w, phys_h = max(d1, d2), min(d1, d2)
    width, height = phys_w, phys_h
    if m_ovr := re.search(r'Override size:\s*(\d+)x(\d+)', out_sz):
        d1, d2 = int(m_ovr.group(1)), int(m_ovr.group(2))
        width, height = max(d1, d2), min(d1, d2)

    phys_dpi, ovr_dpi = 160, 0
    den_res = await run_adb_shell(f"wm density -d {did}", ser, timeout=2.0)
    out_den = den_res.get("stdout", "") if den_res.get("status") == "ok" else ""
    if m_pd := re.search(r'Physical density:\s*(\d+)', out_den):
        phys_dpi = int(m_pd.group(1))
    if m_od := re.search(r'Override density:\s*(\d+)', out_den):
        ovr_dpi = int(m_od.group(1))
    active_dpi = ovr_dpi if ovr_dpi > 0 else (phys_dpi if phys_dpi > 0 else 220)
    dpi_factor = max(0.4, min(3.5, round(active_dpi / 160.0, 3)))

    virtual_h_dp = height / dpi_factor
    lpp = max(20, min(80, int(round(virtual_h_dp / 16.0))))
    scroll_padding = 4
    step_size = lpp + scroll_padding
    arrow_step = step_size
    arrow_init = arrow_step

    specs = {
        "status": "success",
        "serial": ser,
        "model": model,
        "manufacturer": manufacturer,
        "product_name": product_name,
        "display_name": f"{model} ({width}x{height} @ {active_dpi} DPI)",
        "display_id": did,
        "display_width": width,
        "display_height": height,
        "physical_width": phys_w,
        "physical_height": phys_h,
        "physical_dpi": phys_dpi,
        "override_dpi": ovr_dpi,
        "active_dpi": active_dpi,
        "dpi_factor": dpi_factor,
        "lines_per_page": lpp,
        "scroll_padding_lines": scroll_padding,
        "step_size": step_size,
        "arrow_count_init": arrow_init,
        "arrow_count_step": arrow_step,
        "settle_delay_ms": 50,
        "hid_config": {
            "ctrl_keycode": 113,
            "home_keycode": 122,
            "end_keycode": 123,
            "down_keycode": 20,
            "settle_delay_ms": 50,
            "key_repeat_delay_ms": 15,
            "dispatch_method": "accelerated_batch",
            "scroll_padding_lines": scroll_padding,
            "arrow_count_init": arrow_init,
            "arrow_count_step": arrow_step
        }
    }
    return specs

_device_info_cache: Optional[Dict[str, Any]] = None
_device_info_cache_ts: float = 0.0
_device_info_lock: Optional[asyncio.Lock] = None
_DEVICE_INFO_CACHE_TTL_S = 6.0
_DEVICE_INFO_STALE_MAX_S = 30.0
_device_info_bg_task: Optional[asyncio.Task] = None


def invalidate_device_info_cache() -> None:
    global _device_info_cache, _device_info_cache_ts
    _device_info_cache = None
    _device_info_cache_ts = 0.0


async def _refresh_device_info_bg() -> None:
    global _device_info_cache, _device_info_cache_ts, _device_info_lock
    try:
        if _device_info_lock is None:
            _device_info_lock = asyncio.Lock()
        async with _device_info_lock:
            now_m = time.monotonic()
            if _device_info_cache is not None and (now_m - _device_info_cache_ts) < _DEVICE_INFO_CACHE_TTL_S:
                return
            info = await _compute_device_info_uncached()
            _device_info_cache = info
            _device_info_cache_ts = time.monotonic()
    except Exception:
        pass


async def get_device_info(force_refresh: bool = False) -> Dict[str, Any]:
    global current_device_model, _device_info_cache, _device_info_cache_ts, _device_info_lock, _device_info_bg_task
    now_m = time.monotonic()
    if not force_refresh and _device_info_cache is not None:
        age = now_m - _device_info_cache_ts
        if age < _DEVICE_INFO_CACHE_TTL_S:
            return dict(_device_info_cache)
        # Stale-while-revalidate: serve immediately (<1ms) while refreshing in background!
        if age < _DEVICE_INFO_STALE_MAX_S:
            if _device_info_bg_task is None or _device_info_bg_task.done():
                try:
                    _device_info_bg_task = asyncio.create_task(_refresh_device_info_bg())
                except Exception:
                    pass
            return dict(_device_info_cache)
    if _device_info_lock is None:
        _device_info_lock = asyncio.Lock()
    async with _device_info_lock:
        now_m = time.monotonic()
        if not force_refresh and _device_info_cache is not None and (now_m - _device_info_cache_ts) < _DEVICE_INFO_CACHE_TTL_S:
            return dict(_device_info_cache)
        info = await _compute_device_info_uncached()
        _device_info_cache = info
        _device_info_cache_ts = time.monotonic()
        return dict(info)


async def _compute_device_info_uncached() -> Dict[str, Any]:
    global current_device_model
    ser = await get_active_adb_serial()
    devs = (await list_adb_devices()).get("devices", [])
    matched = next((d for d in devs if d["serial"] == ser), None)
    if matched and not disable_device_fallback:
        m = (matched.get("model", "") + " " + matched.get("raw", "")).lower()
        if any(k in m for k in ["pixel_10", "mustang", "frankel"]) and "pixel_10" not in disabled_devices:
            current_device_model = "pixel_10"
        elif any(k in m for k in ["pixel_8", "husky", "shiba"]) and "pixel_8" not in disabled_devices:
            current_device_model = "pixel_8"
    active_model = ("Pixel 8" if current_device_model == "pixel_8" else "Pixel 10") if disable_device_fallback else (matched.get("model", current_device_model) if matched else current_device_model)

    available_profs = get_available_device_profiles()
    active_prof = next((p for p in available_profs if p.get("model_name") == current_device_model or p.get("id") == current_device_model or current_device_model in (p.get("id", "") + " " + p.get("model_name", ""))), None)
    if not active_prof and available_profs:
        active_prof = available_profs[0]

    try:
        from services import state
        state.active_device_serial = ser
        if ser:
            friendly_name = active_prof.get("name") if active_prof else ("Pixel 10 Pro XL" if current_device_model == "pixel_10" else "Pixel 8 Pro")
            state.latest_telemetry["active_serial"] = ser
            state.latest_telemetry["device_id"] = friendly_name
            state.latest_telemetry["device_model"] = current_device_model
    except Exception:
        pass
    disp_map = await detect_surfaceflinger_displays(ser) if ser else {}

    cf = Path(__file__).resolve().parent.parent.parent / "scripts" / ".devices_cache.json"
    cdata = {}
    if cf.exists():
        try: cdata = json.loads(cf.read_text())
        except Exception: pass
    mdns_info = await discover_mdns_wireless_adb()
    p8_addr = mdns_info.get("pixel_8_connect_address") or cdata.get("pixel_8_address", "")
    p10_addr = mdns_info.get("pixel_10_connect_address") or cdata.get("pixel_10_address", "")
    p8_available = any(d.get("status") == "device" and (d.get("displayName") == "Pixel 8" or "8" in d.get("model", "").lower() or (p8_addr and p8_addr in d.get("serial", ""))) for d in devs)
    p10_available = any(d.get("status") == "device" and (d.get("displayName") == "Pixel 10" or "10" in d.get("model", "").lower() or (p10_addr and p10_addr in d.get("serial", ""))) for d in devs)

    return {
        "status": "success", "connected": bool(ser), "active_serial": ser,
        "active_model": active_model.replace("_", " "), "device_model": current_device_model,
        "disable_device_fallback": bool(disable_device_fallback),
        "disabled_devices": list(disabled_devices),
        "profile": active_prof or DEVICE_PROFILES.get(current_device_model, DEVICE_PROFILES["pixel_8"]),
        "available_profiles": available_profs, "target_serial": target_adb_serial,
        "devices": devs, "displays": {"desktop": bool(disp_map.get("desktop")), "phone": bool(disp_map.get("phone"))},
        "pixel_8_address": p8_addr,
        "pixel_10_address": p10_addr,
        "pixel_8_pairing_address": mdns_info.get("pixel_8_pairing_address"),
        "pixel_10_pairing_address": mdns_info.get("pixel_10_pairing_address"),
        "mdns_discovery": mdns_info,
        "pixel_8_available": p8_available,
        "pixel_10_available": p10_available,
        "cached_addresses": cdata
    }

async def record_dispatched_key_event(
    key_name: str,
    keycodes: List[int],
    shell_command: str,
    display_id: Optional[int],
    duration_ms: float,
    serial: Optional[str] = None,
    caller_node: Optional[str] = None,
    details: Optional[Dict[str, Any]] = None,
    check_window_state: bool = True
) -> Dict[str, Any]:
    """
    Captures high-precision telemetry for key event dispatches, checking window states
    to diagnose whether any key event causes the Markdown Viewer (FilePreviewActivity) to navigate away.
    """
    from services import state
    pre_window = (details or {}).get("pre_activity") or ""
    post_window = (details or {}).get("post_activity") or ""
    navigated_away = (details or {}).get("navigated_away", False)

    if check_window_state and serial and "mock" not in str(serial).lower():
        try:
            res_win = await run_adb_shell("dumpsys activity activities | grep -E topResumedActivity", serial, timeout=1.8)
            post_window = res_win.get("stdout", "").strip() if res_win.get("status") == "ok" else ""
            if pre_window and "FilePreviewActivity" in pre_window and ("FilePreviewActivity" not in post_window):
                navigated_away = True
                print(f"[DIAGNOSTIC ALERT ⚠️] Key event '{key_name}' on display #{display_id} caused window switch away from FilePreviewActivity! Pre: {pre_window} -> Post: {post_window}")
        except Exception:
            pass
    elif pre_window and post_window:
        if "FilePreviewActivity" in pre_window and ("FilePreviewActivity" not in post_window):
            navigated_away = True

    event = {
        "key_name": key_name,
        "keycodes": keycodes,
        "shell_command": shell_command,
        "display_id": display_id,
        "duration_ms": duration_ms,
        "caller_node": caller_node or "system",
        "pre_activity": pre_window,
        "post_activity": post_window,
        "navigated_away": navigated_away,
        "details": details or {}
    }

    state.record_key_event_telemetry(event)
    try:
        await state.ws_manager.broadcast({
            "type": "key_event_telemetry",
            "event": event
        })
    except Exception:
        pass

    return event

async def send_hid_keycombination(key1: int, key2: int, serial: Optional[str] = None, caller_node: Optional[str] = None):
    from services import state
    t0 = time.perf_counter()
    # 1. Update orchestration state so connected Android app immediately executes it via HTTP
    cmd_name = "CTRL_END" if key2 == 123 else ("CTRL_HOME" if key2 == 122 else f"KEY_{key1}_{key2}")
    state.orchestration_state.update({
        "last_command": cmd_name,
        "updated_at": datetime.now().isoformat(),
        "source": "studio"
    })

    # 2. Silently ensure soft keyboard is suppressed, focus editor, and dispatch hardware keycombination (O(1) instant jump)
    ser = await get_active_adb_serial(serial)
    if ser:
        pre_act = ""
        if "mock" not in str(ser).lower():
            try:
                res_w = await run_adb_shell("dumpsys activity activities | grep -E topResumedActivity", ser, timeout=1.5)
                pre_act = res_w.get("stdout", "").strip() if res_w.get("status") == "ok" else ""
            except Exception:
                pass

        disp_id = await detect_external_display_id(ser)
        valid_d = sanitize_input_display_id(disp_id)
        target_d = valid_d if valid_d is not None else (8 if ("10" in current_device_model.lower() or "mustang" in current_device_model.lower()) else 4)

        base_cmds = [
            "settings put secure show_ime_with_hard_keyboard 0",
        ]
        if target_d and target_d > 0:
            base_cmds.append(f"input -d {target_d} keycombination -t 150 {key1} {key2}")
        else:
            base_cmds.append(f"input keycombination -t 150 {key1} {key2}")

        full_cmd = "; ".join(base_cmds)
        await run_adb_shell(full_cmd, ser, timeout=5.0)
        # Cleanly dismiss any IME popup triggered by caret repositioning
        await asyncio.sleep(0.08)
        if await is_ime_visible(ser):
            await dismiss_keyboard(ser, target_d)
        dur_ms = round((time.perf_counter() - t0) * 1000, 2)

        await record_dispatched_key_event(
            key_name=cmd_name,
            keycodes=[key1, key2],
            shell_command=full_cmd,
            display_id=target_d,
            duration_ms=dur_ms,
            serial=ser,
            caller_node=caller_node or "send_hid_keycombination",
            details={"pre_activity": pre_act, "key1": key1, "key2": key2},
            check_window_state=True
        )


async def calibrate_display_dpi(serial: Optional[str] = None, display_id: Optional[int] = None, target_dpi: Optional[int] = None) -> Dict[str, Any]:
    """
    Automated dynamic DPI calibration check for external desktop display.
    Dynamically derives target DPI based on display physical resolution (or height)
    to target 24 to 35 visible lines (~780dp virtual height):
      - 1080p (h=1080) -> 220 DPI (yields ~28-32 lines)
      - 1440p (h=1440) -> 290 DPI (yields ~28-32 lines)
      - 720p  (h=720)  -> 150 DPI (yields ~28-32 lines)
    If a specific target_dpi is passed, uses that explicitly.
    """
    ser = await get_active_adb_serial(serial)
    if not ser or "mock" in str(ser).lower():
        chosen_dpi = target_dpi or 220
        return {"status": "ok", "active_dpi": chosen_dpi, "dpi_factor": round(chosen_dpi / 160.0, 3)}

    did = display_id if (display_id is not None and display_id > 0) else await detect_external_display_id(ser)
    
    # Check display resolution
    h_px = 1080
    size_res = await run_adb_shell(f"wm size -d {did}", ser, timeout=1.8)
    if size_res.get("status") == "ok":
        out_sz = size_res.get("stdout", "")
        if m_sz := re.search(r'(?:Physical|Override)\s*size:\s*(\d+)x(\d+)', out_sz):
            dim1, dim2 = int(m_sz.group(1)), int(m_sz.group(2))
            h_px = min(dim1, dim2)

    check_res = await run_adb_shell(f"wm density -d {did}", ser, timeout=1.8)
    out = check_res.get("stdout", "")
    current_dpi = 160
    if m_ovr := re.search(r'Override density:\s*(\d+)', out):
        current_dpi = int(m_ovr.group(1))
    elif m_phys := re.search(r'Physical density:\s*(\d+)', out):
        current_dpi = int(m_phys.group(1))

    # Preserve the display's existing density unless an explicit target_dpi was requested;
    # changing wm density while Teams is open recreates the activity surface and hides the Undo button!
    if target_dpi is None or target_dpi <= 0:
        target_dpi = current_dpi

    if current_dpi != target_dpi:
        await run_adb_shell(f"wm density {target_dpi} -d {did}", ser, timeout=2.0)
        current_dpi = target_dpi
        # Allow WindowManager and Pixel Launcher time to recreate display surfaces cleanly
        await asyncio.sleep(0.6)
        await dismiss_anr_dialogs(ser, did)

    factor = max(0.4, min(3.5, round(current_dpi / 160.0, 3)))
    try:
        from services import state
        if "capture_telemetry" in state.latest_telemetry:
            state.latest_telemetry["capture_telemetry"]["active_dpi"] = current_dpi
            state.latest_telemetry["capture_telemetry"]["dpi_factor"] = factor
    except Exception:
        pass

    return {
        "status": "ok",
        "display_id": did,
        "active_dpi": current_dpi,
        "dpi_factor": factor,
        "calibrated": True
    }


async def enforce_device_characteristics(
    serial: Optional[str] = None,
    target_dpi: Optional[int] = None,
    display_id: Optional[int] = None,
    width: Optional[int] = None,
    height: Optional[int] = None,
    device_model: Optional[str] = None,
    lines_per_page: Optional[int] = None,
    step_size: Optional[int] = None,
    scroll_padding_lines: Optional[int] = None,
    arrow_count_init: Optional[int] = None,
    arrow_count_step: Optional[int] = None,
    hid_config: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    Strictly verifies and enforces hardware characteristics (DPI scaling, display resolution, display ID, HID parameters)
    for the target device (Pixel 8 vs Pixel 10).
    Enforces wm density <target_dpi> -d <display_id> and inspects/verifies wm size.
    """
    ser = await get_active_adb_serial(serial)
    if not ser or "mock" in str(ser).lower():
        dpi = target_dpi or 220
        w = width or 1920
        h = height or 1080
        did = display_id or 8
        factor = max(0.4, min(3.5, round(dpi / 160.0, 3)))
        lpp = lines_per_page or 24
        pad = scroll_padding_lines if scroll_padding_lines is not None else 4
        step = step_size or (lpp + pad)
        a_step = arrow_count_step or step
        a_init = arrow_count_init or a_step
        h_cfg = hid_config or {}
        if isinstance(h_cfg, dict):
            h_cfg.setdefault("scroll_padding_lines", pad)
            h_cfg.setdefault("arrow_count_init", a_init)
            h_cfg.setdefault("arrow_count_step", a_step)
        try:
            from services import state
            state.orchestration_state["lines_per_page"] = lpp
            state.orchestration_state["step_size"] = step
            state.orchestration_state["scroll_padding_lines"] = pad
            state.orchestration_state["arrow_count_init"] = a_init
            state.orchestration_state["arrow_count_step"] = a_step
            state.orchestration_state["hid_config"] = h_cfg
        except Exception:
            pass
        return {
            "status": "ok",
            "mock": True,
            "display_id": did,
            "active_dpi": dpi,
            "dpi_factor": factor,
            "resolution": f"{w}x{h}",
            "width": w,
            "height": h,
            "lines_per_page": lpp,
            "step_size": step,
            "scroll_padding_lines": pad,
            "arrow_count_init": a_init,
            "arrow_count_step": a_step,
            "hid_config": h_cfg,
            "enforced": True
        }

    did = display_id if (display_id is not None and display_id > 0) else await detect_external_display_id(ser, force_refresh=True)

    # 1. Resolve resolution from wm size -d <did>
    w_px, h_px = width or 1920, height or 1080
    size_res = await run_adb_shell(f"wm size -d {did}", ser, timeout=2.0)
    if size_res.get("status") == "ok":
        out_sz = size_res.get("stdout", "")
        if m_sz := re.search(r'(?:Physical|Override)\s*size:\s*(\d+)x(\d+)', out_sz):
            dim1, dim2 = int(m_sz.group(1)), int(m_sz.group(2))
            w_px, h_px = max(dim1, dim2), min(dim1, dim2)

    # 2. Resolve target DPI
    if not target_dpi or target_dpi <= 0:
        model_key = (device_model or current_device_model).lower()
        prof = DEVICE_PROFILES.get("pixel_10" if "10" in model_key else "pixel_8", DEVICE_PROFILES["pixel_8"])
        target_dpi = prof.get("default_dpi", 220)

    # 3. Enforce wm density <target_dpi> -d <did> only when outside calibrated tolerance
    check_res = await run_adb_shell(f"wm density -d {did}", ser, timeout=1.8)
    out_dpi = check_res.get("stdout", "")
    current_dpi = 160
    if m_ovr := re.search(r'Override density:\s*(\d+)', out_dpi):
        current_dpi = int(m_ovr.group(1))
    elif m_phys := re.search(r'Physical density:\s*(\d+)', out_dpi):
        val = int(m_phys.group(1))
        if val > 0: current_dpi = val

    if 190 <= current_dpi <= 240 and abs(current_dpi - target_dpi) <= 20:
        target_dpi = current_dpi

    if current_dpi != target_dpi:
        await run_adb_shell(f"wm density {target_dpi} -d {did}", ser, timeout=2.5)
        current_dpi = target_dpi
        # Allow WindowManager and Pixel Launcher time to recreate display surfaces cleanly
        await asyncio.sleep(0.6)
        await dismiss_anr_dialogs(ser, did)

    factor = max(0.4, min(3.5, round(current_dpi / 160.0, 3)))

    pad = scroll_padding_lines if scroll_padding_lines is not None else 4
    resolved_lpp = int(lines_per_page) if (lines_per_page and lines_per_page > 0) else 24
    resolved_step = int(step_size) if (step_size and step_size > 0) else (resolved_lpp + pad)
    resolved_arr_step = int(arrow_count_step) if (arrow_count_step and arrow_count_step > 0) else resolved_step
    resolved_arr_init = int(arrow_count_init) if (arrow_count_init and arrow_count_init > 0) else resolved_arr_step

    try:
        from services import state
        state.orchestration_state["lines_per_page"] = resolved_lpp
        state.orchestration_state["step_size"] = resolved_step
        state.orchestration_state["scroll_padding_lines"] = pad
        state.orchestration_state["arrow_count_init"] = resolved_arr_init
        state.orchestration_state["arrow_count_step"] = resolved_arr_step
        if hid_config:
            if isinstance(hid_config, dict):
                hid_config.setdefault("scroll_padding_lines", pad)
                hid_config.setdefault("arrow_count_init", resolved_arr_init)
                hid_config.setdefault("arrow_count_step", resolved_arr_step)
            state.orchestration_state["hid_config"] = hid_config
        state.orchestration_state["active_dpi"] = current_dpi
        state.orchestration_state["dpi_factor"] = factor
        state.orchestration_state["display_id"] = did

        state.latest_telemetry.setdefault("capture_telemetry", {})
        state.latest_telemetry["capture_telemetry"].update({
            "active_dpi": current_dpi,
            "dpi_factor": factor,
            "display_id": did,
            "resolution": f"{w_px}x{h_px}",
            "enforced_device": device_model or current_device_model,
            "lines_per_page": resolved_lpp,
            "scroll_padding_lines": pad,
            "arrow_count_init": resolved_arr_init,
            "arrow_count_step": resolved_arr_step
        })
    except Exception:
        pass

    return {
        "status": "ok",
        "display_id": did,
        "active_dpi": current_dpi,
        "dpi_factor": factor,
        "resolution": f"{w_px}x{h_px}",
        "width": w_px,
        "height": h_px,
        "lines_per_page": resolved_lpp,
        "step_size": resolved_step,
        "scroll_padding_lines": pad,
        "arrow_count_init": resolved_arr_init,
        "arrow_count_step": resolved_arr_step,
        "hid_config": hid_config or state.orchestration_state.get("hid_config", {}),
        "enforced": True
    }


async def dispatch_accelerated_viewport_step(
    delta_lines: int,
    serial: Optional[str] = None,
    display_id: Optional[int] = None,
    method: str = "auto",
    details: Optional[Dict[str, Any]] = None,
    skip_ime_setting: bool = False,
) -> Dict[str, Any]:
    """
    Accelerated Viewport Stepping Engine:
    Replaces slow sequential multi-second loops of discrete keystrokes with high-speed,
    single-shell-process dispatch:
      - Option A (PageDown): Dispatches keycode 93 with micro-trimming (e.g. keycode 93 + delta remainder).
      - Option B (Batched Keyevents): Dispatches 'input keyevent 20 20 20 ...' in a single command.
      - Option C (Calibrated Gesture): Direct calibrated swipe fling with line pitch px calculation.
    Reduces positioning latency from > 5,000ms down to < 250ms!
    """
    t0 = time.perf_counter()
    ser = await get_active_adb_serial(serial)
    if not ser or "mock" in str(ser).lower():
        dur_ms = 1.0
        from services import state
        state.record_key_event_telemetry({
            "key_name": f"{method.upper()}: {delta_lines}L (mock)",
            "keycodes": [93] if method == "pagedown" else [20],
            "shell_command": "mock",
            "display_id": display_id,
            "duration_ms": dur_ms,
            "caller_node": "arrow_down",
            "navigated_away": False,
            "details": {"delta_lines": delta_lines, "method": method}
        })
        return {
            "status": "ok",
            "method": method,
            "delta_lines": delta_lines,
            "duration_ms": 1,
            "command": "mock"
        }

    pre_act = (details or {}).get("pre_activity", "") if details else ""

    did = display_id if (display_id is not None and display_id > 0) else await detect_external_display_id(ser)
    valid_d = sanitize_input_display_id(did)
    disp_cmd = f"-d {valid_d} " if valid_d else ""

    # Choose method
    from services import state
    chosen_method = method.lower()
    if chosen_method in ("auto", "arrow_down", "batched"):
        chosen_method = "arrow_down"

    shell_cmds = [] if skip_ime_setting else [
        "settings put secure show_ime_with_hard_keyboard 0"
    ]

    key_sequence = []
    prof_lpp = DEVICE_PROFILES.get(current_device_model, DEVICE_PROFILES.get("pixel_8", {"lines_per_page": 24})).get("lines_per_page", 24)
    page_stride = int(state.orchestration_state.get("viewport_lines") or prof_lpp or 24)

    if chosen_method in ("pagedown", "pageup", "page_up_down"):
        # Deterministic PageUp (92) / PageDown (93) + arrow micro-trimming (19/20)
        is_up = (delta_lines < 0) or (chosen_method == "pageup" and delta_lines >= 0)
        abs_delta = abs(delta_lines) if delta_lines != 0 else page_stride
        num_pages = max(1, min(15, abs_delta // max(1, page_stride)))
        rem = abs_delta - (num_pages * page_stride)
        page_key = "92" if is_up else "93"
        key_sequence = [page_key] * num_pages
        if rem > 0:
            trim_key = "19" if is_up else "20"
            key_sequence.extend([trim_key] * min(rem, 24))
        elif rem < 0:
            trim_key = "20" if is_up else "19"
            key_sequence.extend([trim_key] * min(abs(rem), 24))
        keys_str = " ".join(key_sequence)
        shell_cmds.append(f"input {disp_cmd}keyevent {keys_str} >/dev/null 2>&1")
    elif chosen_method in ("swipe", "drag"):
        # Controlled non-inertial touch drag (slow >= 520ms duration avoids Android OverScroller kinetic fling!)
        pitch = 26.5 if chosen_method == "drag" else 22.0
        dy = int(round(delta_lines * pitch))
        dy_clamped = max(-520, min(520, dy))
        y_center = 600
        y_from = y_center + int(dy_clamped / 2)
        y_to = y_center - int(dy_clamped / 2)
        drag_ms = 620 if chosen_method == "drag" else 520
        shell_cmds.append(f"input {disp_cmd}swipe 960 {y_from} 960 {y_to} {drag_ms} >/dev/null 2>&1")
    else:
        # Option B: Batched ADB DownArrow (20) or UpArrow (19) keyevents
        # Passing keyevents in a single shell command runs in < 1s without process-spawning overhead
        arrow_key = "19" if delta_lines < 0 else "20"
        count = max(1, min(abs(delta_lines), 200))
        key_sequence = [arrow_key] * count
        chunk_size = 70
        if count <= chunk_size:
            keys_str = " ".join(key_sequence)
            shell_cmds.append(f"input {disp_cmd}keyevent {keys_str} >/dev/null 2>&1")
        else:
            sub_cmds = []
            for i in range(0, count, chunk_size):
                chunk = key_sequence[i:i + chunk_size]
                sub_cmds.append(f"input {disp_cmd}keyevent {' '.join(chunk)} >/dev/null 2>&1")
            shell_cmds.append("; sleep 0.05; ".join(sub_cmds))

    full_cmd = "; ".join(shell_cmds)
    res = await run_adb_shell(full_cmd, ser, timeout=10.0)
    dur_ms = round((time.perf_counter() - t0) * 1000, 2)

    if chosen_method in ("pagedown", "pageup", "page_up_down"):
        ev_name = f"PageUp/Down({key_sequence[0]}) x{len(key_sequence)}"
    elif chosen_method == "swipe":
        ev_name = "TouchSwipe"
    else:
        ev_name = f"{'UpArrow(19)' if delta_lines < 0 else 'DownArrow(20)'} x{abs(delta_lines)}"
    keycodes_list = [int(k) for k in key_sequence] if key_sequence else []

    # Record telemetry asynchronously without stalling the main pipeline thread
    asyncio.create_task(record_dispatched_key_event(
        key_name=ev_name,
        keycodes=keycodes_list,
        shell_command=full_cmd,
        display_id=valid_d,
        duration_ms=dur_ms,
        serial=ser,
        caller_node="arrow_down",
        details={
            "delta_lines": delta_lines,
            "method": chosen_method,
            "pre_activity": pre_act
        },
        check_window_state=False
    ))

    return {
        "status": "ok" if res.get("status") == "ok" else "error",
        "method": chosen_method,
        "delta_lines": delta_lines,
        "duration_ms": int(dur_ms),
        "output": res.get("stdout", ""),
        "command": full_cmd
    }


async def dispatch_pagedown_wrap_step(
    overlap_up_arrows: int = 2,
    *,
    repeat_pages: int = 1,
    serial: Optional[str] = None,
    display_id: Optional[int] = None,
    skip_ime_setting: bool = True,
) -> Dict[str, Any]:
    """
    Unified PageDown-aligned wrap step (`1x KEYCODE_PAGE_DOWN (93)` + `overlap_up_arrows x KEYCODE_DPAD_UP (19)`).
    Ensures both automated G3 wrap capture and manual human assistance share the exact same `PD`
    navigation coordinate while preserving >= `overlap_up_arrows` visual rows of overlap for 0-gap OCR.
    """
    t0 = time.perf_counter()
    ov_up = max(0, min(6, int(overlap_up_arrows or 0)))
    reps = max(1, min(20, int(repeat_pages or 1)))
    ser = await get_active_adb_serial(serial)
    if not ser or "mock" in str(ser).lower():
        return {
            "status": "ok",
            "method": "pagedown_safe",
            "pd_steps": reps,
            "overlap_up_arrows": ov_up,
            "duration_ms": 1,
            "command": "mock",
        }

    did = display_id if (display_id is not None and display_id > 0) else await detect_external_display_id(ser)
    valid_d = sanitize_input_display_id(did)
    disp_cmd = f"-d {valid_d} " if valid_d else ""

    one_step_keys = ["93"] + (["19"] * ov_up)
    key_sequence = one_step_keys * reps
    shell_cmds = [] if skip_ime_setting else ["settings put secure show_ime_with_hard_keyboard 0"]
    shell_cmds.append(f"input {disp_cmd}keyevent {' '.join(key_sequence)} >/dev/null 2>&1")
    full_cmd = "; ".join(shell_cmds)
    res = await run_adb_shell(full_cmd, ser, timeout=10.0)
    dur_ms = round((time.perf_counter() - t0) * 1000, 2)

    ev_name = f"WrapPD(93{f'+Up19x{ov_up}' if ov_up else ''}) x{reps}"
    asyncio.create_task(record_dispatched_key_event(
        key_name=ev_name,
        keycodes=[int(k) for k in key_sequence],
        shell_command=full_cmd,
        display_id=valid_d,
        duration_ms=dur_ms,
        serial=ser,
        caller_node="arrow_down",
        details={
            "method": "pagedown_safe",
            "pd_steps": reps,
            "overlap_up_arrows": ov_up,
        },
        check_window_state=False,
    ))

    return {
        "status": "ok" if res.get("status") == "ok" else "error",
        "method": "pagedown_safe",
        "pd_steps": reps,
        "overlap_up_arrows": ov_up,
        "duration_ms": int(dur_ms),
        "output": res.get("stdout", ""),
        "command": full_cmd,
    }


async def navigate_to_wrap_position(
    parent_line: int,
    pd_from_parent: int,
    *,
    serial: Optional[str] = None,
    display_id: Optional[int] = None,
    top_text_anchor: str = "",
    bottom_text_anchor: str = "",
    target_top_text_anchor: str = "",
    bottom_anchor_window: Optional[List[str]] = None,
    overlap_up_arrows: int = 3,
    target_total_lines: int = 0,
    max_batch_pd: int = 6,
    advance_steps_after_lock: int = 0,
    caller_node: str = "part_wrap_align",
) -> Dict[str, Any]:
    """
    Deterministically returns the Teams Markdown editor to a specific zero-gutter wrapped frame
    coordinate `L<parent_line> +PD<pd_from_parent>` using a 3-stage anchor-relative strategy:
      1. Jump to verified gutter `parent_line` via `navigate_to_target_top_line` (eliminates all drift
         from earlier lines `1..parent_line-1`).
      2. Replay `pd_from_parent` unified `PageDown (93) + Up (19) x overlap_up_arrows` steps in
         WebView-safe batches (`<= max_batch_pd` per burst with brief settle so keystrokes aren't dropped).
      3. If `top_text_anchor` or `bottom_text_anchor` is supplied, locate the exact visual text row
         via `locate_character_anchor_row` and micro-trim with Up/Down arrows for 0-row drift!
    """
    from services import state
    from ocr_engine import locate_character_anchor_row

    eff_parent = max(1, int(parent_line or 1))
    if target_total_lines > 0 and eff_parent > target_total_lines:
        eff_parent = int(target_total_lines)
    eff_pd = max(0, int(pd_from_parent or 0))
    ov_up = max(0, min(6, int(overlap_up_arrows or 0)))

    ser = await get_active_adb_serial(serial)
    did = display_id if (display_id is not None and display_id > 0) else await detect_external_display_id(ser)
    valid_d = sanitize_input_display_id(did)
    actions: List[str] = []

    adv_steps = max(0, min(5, int(advance_steps_after_lock or 0)))
    if not ser or "mock" in str(ser).lower():
        return {
            "status": "ok",
            "reached": True,
            "parent_line": eff_parent,
            "pd_from_parent": eff_pd,
            "pd_dispatched": eff_pd,
            "advanced_steps": adv_steps,
            "anchor_matched": bool(top_text_anchor or bottom_text_anchor),
            "anchor_row_idx": 0,
            "snapshot_bytes": None,
            "actions_taken": [f"[mock] Jumped to L{eff_parent}+PD{eff_pd}" + (f" (+{adv_steps} next step)" if adv_steps else "")],
            "message": f"Mock navigated to L{eff_parent}+PD{eff_pd + adv_steps}",
        }

    # Stage 1: Anchor deterministically on verified gutter parent_line
    nav_parent = await navigate_to_target_top_line(
        target_top=eff_parent,
        serial=ser,
        display_id=valid_d,
        use_page_keys=True,
        max_attempts=10,
        caller_node=caller_node,
    )
    actions.append(
        f"Stage 1 (Anchor L{eff_parent}): reached={bool(nav_parent.get('reached'))}, "
        f"actual_top={nav_parent.get('actual_top')}"
    )
    if not nav_parent.get("reached"):
        return {
            "status": "error",
            "reached": False,
            "parent_line": eff_parent,
            "pd_from_parent": eff_pd,
            "pd_dispatched": 0,
            "anchor_matched": False,
            "snapshot_bytes": nav_parent.get("snapshot_bytes"),
            "actions_taken": actions,
            "message": f"Could not verify parent gutter Line {eff_parent} before wrap replay",
        }

    # Stage 2: Replay exact unified PageDown(+Up pullback) steps in WebView-safe batches
    # Supports 400,000+ character wrapped lines (200-350+ PageDowns) while continuously
    # refreshing `active_cycle_progress` and live `active_wrap_telemetry` so the Live Desktop
    # place-stamp updates in real time and stall monitors track active progress.
    pd_dispatched = 0
    batch_sz = max(1, min(10, int(max_batch_pd or 6)))
    remaining = eff_pd
    while remaining > 0:
        chunk = min(batch_sz, remaining)
        step_res = await dispatch_pagedown_wrap_step(
            overlap_up_arrows=ov_up,
            repeat_pages=chunk,
            serial=ser,
            display_id=valid_d,
            skip_ime_setting=True,
        )
        if step_res.get("status") != "ok":
            actions.append(f"Stage 2 warning at PD {pd_dispatched}: {step_res.get('output')}")
            break
        pd_dispatched += chunk
        remaining -= chunk
        state.orchestration_state["character_tracking_mode"] = True
        state.orchestration_state["character_tracking_line"] = eff_parent
        state.orchestration_state["live_wrap_pd_from_parent"] = pd_dispatched
        est_c_now = pd_dispatched * 1750
        state.orchestration_state["active_wrap_telemetry"] = {
            "is_zero_gutter": True,
            "parent_line": eff_parent,
            "wrap_subpage": pd_dispatched,
            "pd_from_parent": pd_dispatched,
            "pd_from_top": pd_dispatched,
            "visual_rows_from_parent": pd_dispatched * 20,
            "step_unit": "PD",
            "overlap_up_arrows": ov_up,
            "top_text_anchor": str(top_text_anchor or "")[:120],
            "bottom_text_anchor": str(bottom_text_anchor or "")[:120],
            "est_chars_offset": est_c_now,
            "est_char_start": max(0, est_c_now - 1750),
            "est_char_end": est_c_now,
            "gutter_badge": f"L{eff_parent}+PD{pd_dispatched}",
            "top_pd_badge": f"PD{pd_dispatched}",
        }
        state.latest_alignment_status["wrap_telemetry"] = state.orchestration_state["active_wrap_telemetry"]
        acp_cur = state.orchestration_state.get("active_cycle_progress")
        if isinstance(acp_cur, dict):
            acp_cur["last_progress_mono"] = time.monotonic()
        # Brief pause between bursts so Android WebView finishes laying out mega-wrapped text
        await asyncio.sleep(0.22 if remaining > 0 else 0.35)
        # Early-exit guard: if PageDown burst already exited `eff_parent` into later gutter lines
        # (e.g. `L10748+`), stop blasting remaining PDs immediately so Stage 3 can step UP cleanly!
        if remaining > 0 and pd_dispatched >= 4:
            try:
                mid_snap = await capture_external_screenshot(ser, max_cache_age_s=0.0, bypass_lock=True)
                if mid_snap and len(mid_snap) >= 1500:
                    from services.map_ocr_engine import probe_map_gutter_bounds_fast
                    _tmp_mid = state.FRAMES_DIR / "wrap_replay_mid_probe.png"
                    _tmp_mid.write_bytes(mid_snap)
                    _mid_p = await asyncio.to_thread(probe_map_gutter_bounds_fast, str(_tmp_mid), 0, "", "wrap_mid", 0)
                    _mid_top = int(_mid_p.get("top_line") or 0)
                    if _mid_top > eff_parent:
                        actions.append(f"Stage 2 early-stop at PD {pd_dispatched}/{eff_pd}: already exited L{eff_parent} onto Ln {_mid_top}")
                        break
            except Exception:
                pass

    actions.append(f"Stage 2 (Wrap Replay): dispatched {pd_dispatched}/{eff_pd} PD steps (ov_up={ov_up})")

    # Stage 3: Capture settle frame & lock onto `bottom_anchor_window`/`target_top_text_anchor` OR `top_text_anchor`
    # Uses `target_top_row_idx` (both positive Down-Arrow trim AND negative Up-Arrow rollback),
    # plus gutter-aware upward walkback if Stage 2 overshot past `eff_parent` into guttered lines!
    latest_snap = await capture_external_screenshot(ser, max_cache_age_s=0.0, bypass_lock=True)
    anchor_matched = False
    matched_next_page = False
    anchor_row_idx: Optional[int] = None
    top_anc_clean = str(top_text_anchor or "").strip()
    bot_anc_clean = str(bottom_text_anchor or "").strip()
    tgt_top_clean = str(target_top_text_anchor or "").strip()
    bot_win_clean = [str(x or "").strip() for x in (bottom_anchor_window or [])]
    has_next_anchor = bool(tgt_top_clean or any(bot_win_clean) or bot_anc_clean)
    has_anchor = bool(top_anc_clean or has_next_anchor)

    if latest_snap and len(latest_snap) >= 1500 and has_anchor:
        try:
            dpi_factor, _ = await fetch_current_display_dpi_factor(ser, valid_d)

            async def _probe_anchor_on_snap(raw_snap: bytes) -> Tuple[Optional[Dict[str, Any]], bool]:
                im = cv2.imdecode(np.frombuffer(raw_snap, np.uint8), cv2.IMREAD_COLOR)
                if im is None:
                    return None, False
                # Priority 1: Check full 6-row bottom_anchor_window / target_top_text_anchor (directly locates NEXT page!)
                if has_next_anchor:
                    loc_n = await asyncio.to_thread(
                        locate_character_anchor_row,
                        im,
                        bottom_anchor=bot_anc_clean,
                        target_top_anchor=tgt_top_clean,
                        bottom_anchor_window=bot_win_clean if bot_win_clean else None,
                        dpi_factor=dpi_factor,
                    )
                    if loc_n and loc_n.get("found") and loc_n.get("target_top_row_idx") is not None:
                        return loc_n, True
                # Priority 2: Fallback to previous page's `top_text_anchor`
                if top_anc_clean:
                    loc_t = await asyncio.to_thread(
                        locate_character_anchor_row,
                        im,
                        bottom_anchor="",
                        target_top_anchor=top_anc_clean,
                        dpi_factor=dpi_factor,
                    )
                    if loc_t and loc_t.get("found") and loc_t.get("target_top_row_idx") is not None:
                        return loc_t, False
                return None, False

            async def _probe_gutter_top(raw_snap: bytes) -> int:
                try:
                    from services.map_ocr_engine import probe_map_gutter_bounds_fast
                    _tp = state.FRAMES_DIR / "wrap_replay_gut_probe.png"
                    _tp.write_bytes(raw_snap)
                    _gp = await asyncio.to_thread(probe_map_gutter_bounds_fast, str(_tp), 0, "", "wrap_s3", 0)
                    return int(_gp.get("top_line") or 0)
                except Exception:
                    return 0

            loc, matched_next_page = await _probe_anchor_on_snap(latest_snap)
            # If Stage 2 overshot past `eff_parent` into gutter lines (e.g. L10773), walk UP cleanly back into `eff_parent`!
            if not (loc and loc.get("found")):
                g_top_now = await _probe_gutter_top(latest_snap)
                if g_top_now > eff_parent:
                    actions.append(f"Stage 3 (Overshoot Guard): landed past L{eff_parent} at Ln {g_top_now} — stepping UP into tail of L{eff_parent}")
                    for _up_k in range(10):
                        await run_adb_shell(f"input -d {valid_d} keyevent 92 >/dev/null 2>&1" if valid_d else "input keyevent 92 >/dev/null 2>&1", ser)
                        await asyncio.sleep(0.32)
                        up_snap = await capture_external_screenshot(ser, max_cache_age_s=0.0, bypass_lock=True)
                        if not up_snap or len(up_snap) < 1500:
                            continue
                        latest_snap = up_snap
                        loc, matched_next_page = await _probe_anchor_on_snap(latest_snap)
                        if loc and loc.get("found") and loc.get("target_top_row_idx") is not None:
                            actions.append(f"Stage 3 (Overshoot Recovery): locked anchor after {_up_k + 1} PageUp(s)")
                            break
                        gt_chk = await _probe_gutter_top(latest_snap)
                        if 0 < gt_chk < eff_parent:
                            break

            # Bounded symmetric drift search (step UP first up to -4 PD, then check +1..+2 PD, never stranding past EOF)
            if not (loc and loc.get("found") and loc.get("target_top_row_idx") is not None):
                drift_probes = [(-1, "up"), (-1, "up"), (-1, "up"), (4, "down"), (1, "down")]
                for step_delta, dir_lbl in drift_probes:
                    if dir_lbl == "up":
                        keys_u = " ".join(["92"] * abs(step_delta))
                        await run_adb_shell(f"input -d {valid_d} keyevent {keys_u} >/dev/null 2>&1" if valid_d else f"input keyevent {keys_u} >/dev/null 2>&1", ser)
                    else:
                        await dispatch_pagedown_wrap_step(
                            overlap_up_arrows=ov_up,
                            repeat_pages=abs(step_delta),
                            serial=ser,
                            display_id=valid_d,
                            skip_ime_setting=True,
                        )
                    await asyncio.sleep(0.32)
                    probe_snap = await capture_external_screenshot(ser, max_cache_age_s=0.0, bypass_lock=True)
                    if not probe_snap or len(probe_snap) < 1500:
                        continue
                    latest_snap = probe_snap
                    loc, matched_next_page = await _probe_anchor_on_snap(latest_snap)
                    if loc and loc.get("found") and loc.get("target_top_row_idx") is not None:
                        actions.append(f"Stage 3 (Drift Recovery): locked anchor after {dir_lbl} {abs(step_delta)} PD probe (next_page={matched_next_page})")
                        break
                    if dir_lbl == "down":
                        gt_d = await _probe_gutter_top(latest_snap)
                        if gt_d > eff_parent:
                            break

            prev_trim_row: Optional[int] = None
            for trim_try in range(5):
                if not (loc and loc.get("found") and loc.get("target_top_row_idx") is not None):
                    break
                anchor_matched = True
                anchor_row_idx = int(loc["target_top_row_idx"])
                if 0 <= anchor_row_idx <= 4:
                    actions.append(
                        f"Stage 3 (Anchor Lock): locked '{(tgt_top_clean or top_anc_clean or bot_anc_clean)[:28]}' at row {anchor_row_idx} (next_page={matched_next_page})"
                    )
                    break
                # If the previous trim didn't move the anchor row at all, the caret was traversing
                # inside the viewport without scrolling -> add viewport height (`+20`) traversal!
                stalled_caret_boost = 18 if (prev_trim_row is not None and abs(anchor_row_idx - prev_trim_row) <= 1) else 0
                prev_trim_row = anchor_row_idx
                if anchor_row_idx > 4:
                    dn_steps = min(34, max(2, anchor_row_idx - 1) + stalled_caret_boost)
                    await dispatch_accelerated_viewport_step(
                        delta_lines=dn_steps,
                        serial=ser,
                        display_id=valid_d,
                        method="arrow_down",
                        skip_ime_setting=True,
                    )
                    actions.append(f"Stage 3 (Trim {trim_try + 1}): shifted +{dn_steps} Down rows toward anchor (row {anchor_row_idx})")
                else:
                    up_steps = min(34, abs(anchor_row_idx) + 2 + stalled_caret_boost)
                    await dispatch_accelerated_viewport_step(
                        delta_lines=-up_steps,
                        serial=ser,
                        display_id=valid_d,
                        method="arrow_up",
                        skip_ime_setting=True,
                    )
                    actions.append(f"Stage 3 (Rollback {trim_try + 1}): shifted -{up_steps} Up rows back to anchor (row {anchor_row_idx})")
                await asyncio.sleep(0.28)
                fresh = await capture_external_screenshot(ser, max_cache_age_s=0.0, bypass_lock=True)
                if not fresh or len(fresh) < 1500:
                    break
                latest_snap = fresh
                new_loc, new_is_next = await _probe_anchor_on_snap(latest_snap)
                if new_loc and new_loc.get("found") and new_loc.get("target_top_row_idx") is not None:
                    loc = new_loc
                    matched_next_page = new_is_next
                else:
                    break
        except Exception as anc_e:
            actions.append(f"Stage 3 anchor trim note: {anc_e}")

    # Stage 4 (optional resume advance): ONLY step forward when we locked `top_text_anchor` (same page)
    # and NOT when `bottom_anchor_window` already aligned us onto the NEXT page (`matched_next_page=True`)
    # or when anchor matching failed (never overshoot blindly into later lines!).
    advanced_done = 0
    if adv_steps > 0 and not matched_next_page and (anchor_matched or not has_anchor):
        adv_res = await dispatch_pagedown_wrap_step(
            overlap_up_arrows=min(4, ov_up),
            repeat_pages=adv_steps,
            serial=ser,
            display_id=valid_d,
            skip_ime_setting=True,
        )
        if adv_res.get("status") == "ok":
            advanced_done = adv_steps
            await asyncio.sleep(0.32)
            fresh_adv = await capture_external_screenshot(ser, max_cache_age_s=0.0, bypass_lock=True)
            if fresh_adv and len(fresh_adv) >= 1500:
                latest_snap = fresh_adv
            actions.append(f"Stage 4 (Resume Next Page): advanced +{advanced_done} PD step -> ready for L{eff_parent}+PD{eff_pd + advanced_done}")

    state.orchestration_state["character_tracking_mode"] = (eff_pd + advanced_done) > 0
    state.orchestration_state["character_tracking_line"] = eff_parent

    return {
        "status": "ok",
        "reached": pd_dispatched == eff_pd,
        "parent_line": eff_parent,
        "pd_from_parent": eff_pd,
        "pd_dispatched": pd_dispatched,
        "advanced_steps": advanced_done,
        "overlap_up_arrows": ov_up,
        "anchor_matched": anchor_matched,
        "anchor_row_idx": anchor_row_idx,
        "snapshot_bytes": latest_snap,
        "actions_taken": actions,
        "message": (
            f"Positioned at L{eff_parent}+PD{pd_dispatched}"
            + (" (anchor locked)" if anchor_matched else "")
            + (f" → advanced to +PD{pd_dispatched + advanced_done}" if advanced_done else "")
        ),
    }


async def navigate_to_target_top_line(
    target_top: int,
    serial: Optional[str] = None,
    display_id: Optional[int] = None,
    current_top: Optional[int] = None,
    current_bottom: Optional[int] = None,
    lines_per_page: Optional[int] = None,
    use_page_keys: bool = True,
    max_attempts: int = 12,
    caller_node: str = "arrow_down",
    character_tracking_mode: Optional[bool] = None,
    character_tracking_line: Optional[int] = None,
    bottom_text_anchor: str = "",
    target_top_text_anchor: str = "",
    bottom_anchor_window: Optional[List[str]] = None,
    pre_scroll_image_bytes: Optional[bytes] = None,
    require_forward_progress: bool = False,
) -> Dict[str, Any]:
    """
    Deterministically navigates the markdown editor viewport from ANY current gutter top/bottom range
    to place `target_top` on the very first line of the page (`actual_top == target_top`):
      1. If `target_top <= 1`: dispatches Ctrl+Home (113 + 122) or PageUp (92) to snap to Line 1.
      2. When far from `target_top` (`abs(diff) >= page_span` and `use_page_keys=True`):
         dispatches coarse PageDown (keycode 93) or PageUp (keycode 92) strides + arrow remainder.
      3. When within a page (`abs(diff) < page_span`) or refining after a coarse jump:
         dispatches batched DPAD_DOWN (keycode 20) or DPAD_UP (keycode 19) micro-trimming,
         automatically compensating for caret viewport traversal (`page_span - 1 + padding`) if a direction
         change or top/bottom caret unpinning occurs.
      4. When `character_tracking_mode` is active (a long wrapped line has no gutter numbers at the
         bottom of the page or across entire screens), locates `bottom_text_anchor + 1` (`target_top_text_anchor`)
         via row-slice OCR (`locate_character_anchor_row`) and uses Up/Down arrows to position `anchor + 1`
         at visual row 0 (`y ~ 309px`), transitioning back to Gutter Mode as soon as gutter numbers reappear.
    """
    from services import state
    import db
    from ocr_engine import (
        detect_top_line_from_image,
        find_gutter_numbers_cluster,
        detect_offline_editor_overlay,
        is_eof_reached_with_offline_awareness,
        locate_character_anchor_row,
        detect_line_wrap_state,
        editor_viewport_changed,
        detect_editor_outer_focus_ring_cv,
    )

    target_top = max(1, int(target_top))
    f_ocr_state = state.dag_state.get("nodes", {}).get("frame_ocr", {})
    char_mode = bool(
        character_tracking_mode
        if character_tracking_mode is not None
        else (
            f_ocr_state.get("character_tracking_mode")
            or state.orchestration_state.get("character_tracking_mode", False)
        )
    )
    tracked_ln = int(
        character_tracking_line
        or f_ocr_state.get("character_tracking_line")
        or state.orchestration_state.get("character_tracking_line")
        or max(1, target_top - 1)
    )
    bot_anchor = str(
        bottom_text_anchor
        or f_ocr_state.get("bottom_text_anchor")
        or state.orchestration_state.get("bottom_text_anchor")
        or ""
    )
    tgt_top_anchor = str(
        target_top_text_anchor
        or f_ocr_state.get("target_top_text_anchor")
        or state.orchestration_state.get("target_top_text_anchor")
        or ""
    )
    active_anchor_win = list(
        bottom_anchor_window
        or f_ocr_state.get("bottom_anchor_window")
        or state.orchestration_state.get("bottom_anchor_window")
        or []
    )
    ser = await get_active_adb_serial(serial)
    did = display_id if (display_id is not None and display_id > 0) else await detect_external_display_id(ser)
    valid_d = sanitize_input_display_id(did)
    disp_pfx = f"-d {valid_d} " if valid_d else ""

    active_proj = db.get_active_project() or {}
    _proj_idx_end = 0
    try:
        _pidx = active_proj.get("codescan_index") or []
        if isinstance(_pidx, list):
            for _it in _pidx:
                if isinstance(_it, dict):
                    _el = int(_it.get("end_line") or _it.get("endLine") or 0)
                    if _el > _proj_idx_end:
                        _proj_idx_end = _el
    except Exception:
        _proj_idx_end = 0
    target_total_lines = max(
        int(
            state.latest_telemetry.get("target_total_lines")
            or state.headless_telemetry_session.get("target_total_lines")
            or state.dag_state.get("nodes", {}).get("init_end", {}).get("total_lines")
            or active_proj.get("target_total_lines")
            or 0
        ),
        (_proj_idx_end + 1) if _proj_idx_end > 0 else 0,
    )

    prof = DEVICE_PROFILES.get(current_device_model, DEVICE_PROFILES.get("pixel_8", {"lines_per_page": 24}))
    page_span = int(
        lines_per_page
        or state.orchestration_state.get("viewport_lines")
        or prof.get("lines_per_page", 24)
        or 24
    )
    if current_top and current_bottom and current_bottom > current_top and 10 <= (current_bottom - current_top + 1) <= 75:
        page_span = current_bottom - current_top + 1

    padding = int(state.orchestration_state.get("scroll_padding_lines", 4) or 4)

    if not ser or "mock" in str(ser).lower():
        est_arrows = abs(target_top - (current_top or 1))
        actual_bot = target_top + page_span - 1
        state.orchestration_state["cursor_line"] = actual_bot
        state.orchestration_state["last_arrow_count"] = est_arrows
        state.latest_telemetry["current_top_line"] = target_top
        state.latest_telemetry["current_bottom_line"] = actual_bot
        return {
            "status": "ok",
            "reached": True,
            "target_top": target_top,
            "actual_top": target_top,
            "actual_bottom": actual_bot,
            "arrows_pressed": est_arrows,
            "page_keys_pressed": 0,
            "attempts": 1,
            "actions_taken": [f"Mock aligned viewport to top Ln {target_top} (Ln {target_top}..{actual_bot})"]
        }

    dpi_factor, _ = await fetch_current_display_dpi_factor(ser, did)
    await dismiss_keyboard(ser, valid_d)

    total_arrows = 0
    total_page_keys = 0
    actions_taken: List[str] = []
    actual_top: Optional[int] = current_top if (current_top and current_top > 0) else None
    actual_bot: Optional[int] = current_bottom if (current_bottom and current_bottom > 0) else None
    latest_snap: Optional[bytes] = None
    prev_top: Optional[int] = None
    prev_first_y: Optional[int] = None
    last_dir: Optional[str] = "down" if (actual_top is None or target_top >= actual_top) else "up"
    caret_pos: str = "top" if (target_top == 1 or actual_top == 1) else "bottom"
    stall_count = 0
    char_stall_count = 0
    zero_gutter_ctrl_end_tried = False
    zero_gutter_ctrl_home_tried = False
    caret_span = 23  # The 1080p editor viewport always contains 24 visual rows (0..23 -> 23 row traversal)
    pre_scroll_img: Optional[np.ndarray] = None
    if pre_scroll_image_bytes and len(pre_scroll_image_bytes) >= 1500:
        try:
            pre_scroll_img = await asyncio.to_thread(
                lambda raw_b: cv2.imdecode(np.frombuffer(raw_b, np.uint8), cv2.IMREAD_COLOR),
                pre_scroll_image_bytes,
            )
        except Exception:
            pre_scroll_img = None
    prev_attempt_img: Optional[np.ndarray] = None

    # Fast-path for target_top == 1 if currently far down the document
    if target_top == 1 and (actual_top is None or actual_top > page_span):
        await send_hid_keycombination(113, 122, serial=ser, caller_node=caller_node)
        await asyncio.sleep(0.35)
        await dismiss_keyboard(ser, valid_d)
        caret_pos = "top"
        actions_taken.append("Dispatched Ctrl+Home (113+122) to jump to Line 1")

    # Run up to max_attempts + 1 so that after attempt max_attempts dispatches keys,
    # one final post-keystroke verification screenshot is ALWAYS evaluated.
    for attempt in range(1, max_attempts + 2):
        snap = await capture_external_screenshot(ser, max_cache_age_s=0.0, bypass_lock=True)
        if not snap:
            await asyncio.sleep(0.12)
            continue
        latest_snap = snap

        def _decode_and_detect_top_sync(raw_b: bytes):
            im = cv2.imdecode(np.frombuffer(raw_b, np.uint8), cv2.IMREAD_COLOR)
            if im is None:
                return None, 0, {}, []
            # Fast ~90ms dark-editor gutter probe (15x faster than full-page detect_top_line_from_image)
            # whenever `detect_top_line_from_image` is not mocked by a test and image is a real desktop capture.
            if (
                not char_mode
                and im.shape[0] >= 500
                and getattr(detect_top_line_from_image, "__module__", "").endswith("ocr_engine")
            ):
                try:
                    from services.map_ocr_engine import probe_map_gutter_bounds_fast
                    pr = probe_map_gutter_bounds_fast(im, 0, "", f"nav_{caller_node}_{attempt}", attempt)
                    gmap = pr.get("gutter_map") or []
                    if pr.get("ok") and len(gmap) >= 2 and int(pr.get("top_line") or 0) > 0:
                        gt_fast = [(int(round(cy)), int(ln)) for cy, ln in gmap]
                        sc_y = im.shape[0] / 1080.0
                        p_y = float(pr.get("pitch_y") or (27.0 * sc_y))
                        ty_v = float(pr.get("top_row_y") or gt_fast[0][0])
                        meta_fast = {
                            "gutter": gt_fast,
                            "avg_pitch": p_y,
                            "effective_top_row_y": ty_v,
                            "max_top_row_y": int(round(ty_v + max(20.0 * sc_y, 0.75 * p_y))),
                            "bottom_gutter_line": int(pr.get("bottom_line") or gt_fast[-1][1]),
                            "fast_probe_used": True,
                        }
                        return im, int(pr["top_line"]), meta_fast, gt_fast
                except Exception:
                    pass
            dt, m_d = detect_top_line_from_image(im, target_top=target_top, dpi_factor=dpi_factor)
            gt = m_d.get("gutter") if "gutter" in m_d else find_gutter_numbers_cluster(im, dpi_factor=dpi_factor)
            return im, dt, m_d, gt

        img, det_top, meta, gutter = await asyncio.to_thread(_decode_and_detect_top_sync, snap)
        if img is None:
            await asyncio.sleep(0.12)
            continue
        h_img, w_img = img.shape[:2]
        scale_y = h_img / 1080.0
        row_pitch = float(meta.get("avg_pitch") or (27.0 * scale_y))
        top_row_y = float(meta.get("effective_top_row_y") or (304.0 * scale_y))
        max_top_row_y = int(meta.get("max_top_row_y") or (top_row_y + max(20.0 * scale_y, 0.75 * row_pitch)))
        wrapped_top_tolerance_y = int(round(top_row_y + 2.25 * row_pitch))

        first_g = gutter[0][1] if gutter else det_top
        first_y = gutter[0][0] if gutter else int(top_row_y)
        last_g = gutter[-1][1] if gutter else meta.get("bottom_gutter_line", 0)
        last_y = gutter[-1][0] if gutter else int(923 * scale_y)

        cur_t = first_g if (first_g and first_g > 0) else det_top
        if last_g and cur_t and last_g >= cur_t and 4 <= (last_g - cur_t + 1) <= 75:
            cur_bot = last_g
        else:
            cur_bot = (cur_t or target_top) + page_span - 1

        scrolled_from_start = True
        if pre_scroll_img is not None:
            scrolled_from_start, _ = editor_viewport_changed(pre_scroll_img, img)
        attempt_visual_moved = True
        if prev_attempt_img is not None:
            attempt_visual_moved, _ = editor_viewport_changed(prev_attempt_img, img)

        if pre_scroll_img is not None and not scrolled_from_start:
            char_stall_count += 1
        elif prev_attempt_img is not None and not attempt_visual_moved:
            char_stall_count += 1
        else:
            char_stall_count = 0

        focus_ring_info = detect_editor_outer_focus_ring_cv(img)
        has_outer_focus_ring = bool(focus_ring_info.get("detected", False))
        focus_refocused_this_attempt = False

        async def _refocus_inner_editor(reason_msg: str, dir_hint: str = "down") -> None:
            nonlocal focus_refocused_this_attempt, caret_pos
            tap_x = max(int(w_img * 0.35), min(int(w_img * 0.55), int(w_img * 0.45)))
            tap_y = int(top_row_y + max(18, int(row_pitch))) if dir_hint == "up" else int(h_img * 0.50)
            tap_y = max(int(h_img * 0.34), min(int(h_img * 0.72), tap_y))
            await run_adb_shell(f"input {disp_pfx}tap {tap_x} {tap_y} >/dev/null 2>&1", ser)
            await asyncio.sleep(0.08)
            await dismiss_keyboard(ser, valid_d)
            caret_pos = "top" if dir_hint == "down" else "bottom"
            focus_refocused_this_attempt = True
            actions_taken.append(f"Refocused inner editor code body at ({tap_x}, {tap_y}) [{reason_msg}]")

        is_exact_or_wrapped_top = (
            (bool(gutter) and first_g == target_top and first_y <= max_top_row_y)
            or (not gutter and det_top == target_top and not char_mode)
        )
        if require_forward_progress and not scrolled_from_start and target_top > 1:
            is_exact_or_wrapped_top = False
        # Safe contiguous overlap: after >=2 adjustment attempts, if cur_t is 1..5 lines above target_top
        # and the viewport includes target_top..cur_bot with forward progress, ZERO lines are skipped!
        is_contiguous_overlap = (
            not char_mode
            and attempt >= 3
            and bool(cur_t and cur_t > 0)
            and max(1, target_top - 5) <= cur_t <= target_top
            and cur_bot >= target_top + 2
            and (current_top is None or cur_t > current_top or target_top <= 2)
            and (not require_forward_progress or scrolled_from_start)
        )

        # Proactively clear Teams' outer container focus ring (orange border around editor wrapper)
        # BEFORE dispatching any navigation keys — otherwise DPAD_DOWN / PageDown do not scroll CodeMirror!
        if (
            has_outer_focus_ring
            and attempt <= max_attempts
            and not (is_exact_or_wrapped_top or is_contiguous_overlap)
        ):
            await _refocus_inner_editor(
                f"Attempt {attempt}: cleared Teams outer focus ring",
                dir_hint="down" if (not cur_t or target_top >= cur_t) else "up",
            )

        # Auto-activate Character Tracking Mode if called in Gutter Mode while the current viewport's bottom line
        # wraps off the bottom of the screen (trailing blank gutter rows below last_g) and target_top > last_g.
        if (
            not char_mode
            and character_tracking_mode is not False
            and attempt == 1
            and gutter
            and last_g
            and target_top > last_g
            and (target_top - last_g) <= 2
            and last_y < int(850 * scale_y)
        ):
            wrap_auto = await asyncio.to_thread(detect_line_wrap_state, img, dpi_factor=dpi_factor, gutter=gutter)
            if wrap_auto.get("is_bottom_wrapped") and (
                wrap_auto.get("bottom_text_anchor") or wrap_auto.get("target_top_text_anchor")
            ):
                char_mode = True
                tracked_ln = int(last_g)
                bot_anchor = str(wrap_auto.get("bottom_text_anchor") or bot_anchor)
                tgt_top_anchor = str(wrap_auto.get("target_top_text_anchor") or tgt_top_anchor)
                active_anchor_win = list(wrap_auto.get("bottom_anchor_window") or active_anchor_win)
                state.orchestration_state.update({
                    "character_tracking_mode": True,
                    "character_tracking_line": tracked_ln,
                    "bottom_text_anchor": bot_anchor,
                    "target_top_text_anchor": tgt_top_anchor,
                    "bottom_anchor_window": active_anchor_win,
                })
                wrapped_cnt = wrap_auto.get("wrapped_rows_below_last_gutter", wrap_auto.get("trailing_blank_gutter_rows", 0))
                actions_taken.append(
                    f"Auto-activated Character Tracking Mode on wrapped Line {tracked_ln} (last gutter y={last_y}px, {wrapped_cnt} wrapped rows)"
                )

        # Character Tracking Mode: when previous page ended inside a wrapped line (or current page has no gutter),
        # locate target_top_text_anchor (bottom_text_anchor + 1) and position it at visual row 0 (y ~ 309px).
        should_use_char_track = bool(
            char_mode
            or (character_tracking_mode is not False and not gutter and abs(target_top - tracked_ln) <= 2)
        )
        if should_use_char_track and (bot_anchor or tgt_top_anchor or any(active_anchor_win)) and not is_exact_or_wrapped_top:
            loc = await asyncio.to_thread(
                locate_character_anchor_row,
                img,
                bottom_anchor=bot_anchor,
                target_top_anchor=tgt_top_anchor,
                bottom_anchor_window=active_anchor_win,
                dpi_factor=dpi_factor,
            )
            if loc.get("enriched_anchor_window"):
                active_anchor_win = loc["enriched_anchor_window"]
                if len(active_anchor_win) > 4 and active_anchor_win[4]:
                    tgt_top_anchor = active_anchor_win[4]

            if loc.get("found") and loc.get("target_top_row_idx") is not None:
                k_row = int(loc["target_top_row_idx"])
                # HARD FORWARD-PROGRESS INVARIANT: never declare aligned on an unchanged viewport
                # (prevents repetitive JSON rows from false-matching k_row == 0 with 0 arrows pressed).
                is_char_aligned = bool(
                    (not require_forward_progress or scrolled_from_start)
                    and (
                        k_row == 0
                        or (attempt >= 2 and -1 <= k_row <= 1)
                        or (attempt >= 3 and -2 <= k_row <= 2)
                    )
                )
                if is_char_aligned:
                    if latest_snap:
                        modal_res = await resolve_and_dismiss_mini_modals(
                            serial=ser,
                            display_id=valid_d,
                            image_bytes=latest_snap,
                            caller_node=caller_node,
                        )
                        if modal_res.get("detected") and modal_res.get("snapshot_bytes"):
                            latest_snap = modal_res["snapshot_bytes"]
                            actions_taken.extend(modal_res.get("actions_taken", []))
                            dec_clean = await asyncio.to_thread(
                                lambda raw_b: cv2.imdecode(np.frombuffer(raw_b, np.uint8), cv2.IMREAD_COLOR),
                                latest_snap,
                            )
                            if dec_clean is not None:
                                img = dec_clean

                    row0_txt = str(loc.get("current_row0_text") or "")
                    if gutter and first_g and first_g > 0:
                        # Gutter numbers reappeared! Keep character_tracking_mode=True if first_g is below row 0
                        # (so Node 3 & Node 5 capture the leading wrapped rows above first_g without scrolling first_g to row 0)
                        # or if the bottom of this page is also wrapped.
                        wrap_now = await asyncio.to_thread(detect_line_wrap_state, img, dpi_factor=dpi_factor, gutter=gutter)
                        still_wrapped_bot = bool(wrap_now.get("is_bottom_wrapped", False))
                        has_leading_wrapped_rows = bool(first_y > max_top_row_y)
                        keep_char_mode_for_capture = bool(still_wrapped_bot or has_leading_wrapped_rows)
                        actual_top = int(first_g)
                        actual_bot = int(last_g or actual_top)
                        state.orchestration_state["cursor_line"] = actual_bot if caret_pos == "bottom" else actual_top
                        state.sync_alignment_gutter_lines(
                            actual_top,
                            actual_bot,
                            character_tracking_mode=keep_char_mode_for_capture,
                            anchor_preview=row0_txt,
                        )
                        actions_taken.append(
                            f"Character Tracking aligned anchor+1 at row {k_row} (conf={loc.get('confidence')}) and detected Gutter Line {actual_top}..{actual_bot} on check {attempt}"
                        )
                        return {
                            "status": "ok",
                            "reached": True,
                            "character_tracking_mode": keep_char_mode_for_capture,
                            "transitioned_to_gutter": True,
                            "matched_anchor_text": row0_txt,
                            "target_top": actual_top,
                            "actual_top": actual_top,
                            "actual_bottom": actual_bot,
                            "arrows_pressed": total_arrows,
                            "page_keys_pressed": total_page_keys,
                            "attempts": min(attempt, max_attempts),
                            "snapshot_bytes": latest_snap,
                            "actions_taken": actions_taken,
                        }
                    else:
                        # Entire page is a wrapped continuation of tracked_ln
                        actual_top = tracked_ln
                        actual_bot = tracked_ln
                        state.orchestration_state["cursor_line"] = tracked_ln
                        state.sync_alignment_gutter_lines(
                            tracked_ln,
                            tracked_ln,
                            character_tracking_mode=True,
                            anchor_preview=row0_txt,
                        )
                        actions_taken.append(
                            f"Character Tracking verified anchor+1 at row {k_row} for wrapped Line {tracked_ln} (conf={loc.get('confidence')}) on check {attempt}"
                        )
                        return {
                            "status": "ok",
                            "reached": True,
                            "character_tracking_mode": True,
                            "is_wrapped_continuation": True,
                            "matched_anchor_text": row0_txt,
                            "target_top": tracked_ln,
                            "actual_top": tracked_ln,
                            "actual_bottom": tracked_ln,
                            "arrows_pressed": total_arrows,
                            "page_keys_pressed": total_page_keys,
                            "attempts": min(attempt, max_attempts),
                            "snapshot_bytes": latest_snap,
                            "actions_taken": actions_taken,
                        }

                if attempt > max_attempts:
                    break

                # If viewport has not scrolled at all yet and repetitive text falsely matched k_row <= 0,
                # force downward progression instead of oscillating Up or returning early.
                if require_forward_progress and not scrolled_from_start and k_row <= 0:
                    if char_stall_count >= 1 and not focus_refocused_this_attempt:
                        await _refocus_inner_editor(f"wrapped CharTrack stall #{char_stall_count}", dir_hint="down")
                    if char_stall_count == 4:
                        total_page_keys += 1
                        await run_adb_shell(f"input {disp_pfx}keyevent 93 >/dev/null 2>&1", ser)
                        caret_pos = "bottom"
                        last_dir = "down"
                        actions_taken.append(f"Attempt {attempt} [CharTrack Ln {tracked_ln}]: Unstall PageDown(93) after unchanged viewport")
                        prev_attempt_img = img
                        await asyncio.sleep(0.20)
                        await dismiss_keyboard(ser, valid_d)
                        continue
                    elif char_stall_count >= 5:
                        break
                    step_cnt = (caret_span + 18) if (total_arrows > 0 and not attempt_visual_moved) else 20
                    keys = " ".join(["20"] * step_cnt)
                    total_arrows += step_cnt
                    await run_adb_shell(f"input {disp_pfx}keyevent {keys} >/dev/null 2>&1", ser)
                    caret_pos = "bottom"
                    last_dir = "down"
                    actions_taken.append(
                        f"Attempt {attempt} [CharTrack Ln {tracked_ln}]: viewport unchanged despite k_row={k_row} -> forced {step_cnt} Down(20) arrows"
                    )
                    prev_attempt_img = img
                    await asyncio.sleep(0.18)
                    await dismiss_keyboard(ser, valid_d)
                    continue

                cur_dir = "down" if k_row > 0 else "up"
                arrow_key = "20" if k_row > 0 else "19"
                needs_traverse = (
                    (cur_dir == "up" and caret_pos == "bottom")
                    or (cur_dir == "down" and caret_pos == "top")
                    or (prev_attempt_img is not None and not attempt_visual_moved)
                )
                if char_stall_count >= 1 and not focus_refocused_this_attempt:
                    await _refocus_inner_editor(f"CharTrack trim stall #{char_stall_count}", dir_hint=cur_dir)
                if k_row >= 21 and not needs_traverse:
                    step_cnt = 20
                else:
                    step_cnt = abs(k_row) + (caret_span if needs_traverse else 0)
                step_cnt = max(1, min(60, step_cnt))
                keys = " ".join([arrow_key] * step_cnt)
                total_arrows += step_cnt
                await run_adb_shell(f"input {disp_pfx}keyevent {keys} >/dev/null 2>&1", ser)
                caret_pos = "bottom" if cur_dir == "down" else "top"
                last_dir = cur_dir
                actions_taken.append(
                    f"Attempt {attempt} [CharTrack Ln {tracked_ln}]: anchor+1 at row {k_row} (conf={loc.get('confidence')}) -> dispatched {step_cnt} {'Down(20)' if cur_dir == 'down' else 'Up(19)'} arrows (traverse={needs_traverse})"
                )
                prev_attempt_img = img
                await asyncio.sleep(0.18)
                await dismiss_keyboard(ser, valid_d)
                continue

            # Fallback inside Character Tracking Mode when loc["found"] is False:
            # 1) If gutter numbers have reappeared near tracked_ln / target_top AND viewport genuinely advanced,
            #    accept the transition frame immediately so we NEVER press UpArrows back into the 0-gutter wrapped block!
            if (
                gutter
                and first_g
                and tracked_ln <= first_g <= max(target_top, tracked_ln) + 6
                and (not require_forward_progress or scrolled_from_start)
            ):
                wrap_now = await asyncio.to_thread(detect_line_wrap_state, img, dpi_factor=dpi_factor, gutter=gutter)
                still_wrapped_bot = bool(wrap_now.get("is_bottom_wrapped", False))
                has_leading_wrapped_rows = bool(first_y > max_top_row_y)
                keep_char_mode_for_capture = bool(still_wrapped_bot or has_leading_wrapped_rows)
                actual_top = int(first_g)
                actual_bot = int(last_g or actual_top)
                row0_txt = str(loc.get("current_row0_text") or "")
                state.orchestration_state["cursor_line"] = actual_bot if caret_pos == "bottom" else actual_top
                state.sync_alignment_gutter_lines(
                    actual_top,
                    actual_bot,
                    character_tracking_mode=keep_char_mode_for_capture,
                    anchor_preview=row0_txt,
                )
                actions_taken.append(
                    f"Character Tracking transitioned to Gutter Line {actual_top}..{actual_bot} (first_y={first_y}px) on check {attempt}"
                )
                return {
                    "status": "ok",
                    "reached": True,
                    "character_tracking_mode": keep_char_mode_for_capture,
                    "transitioned_to_gutter": True,
                    "matched_anchor_text": row0_txt,
                    "target_top": actual_top,
                    "actual_top": actual_top,
                    "actual_bottom": actual_bot,
                    "arrows_pressed": total_arrows,
                    "page_keys_pressed": total_page_keys,
                    "attempts": min(attempt, max_attempts),
                    "snapshot_bytes": latest_snap,
                    "actions_taken": actions_taken,
                }

            # 2) If 0 gutter numbers are visible (still inside the multi-page wrapped line) and anchor match
            #    had low confidence: NEVER accept an unchanged viewport when require_forward_progress=True!
            if not gutter:
                v_rows = loc.get("visual_rows") or []
                non_empty_v = [r for r in v_rows if len((r.get("text") or "").strip()) >= 3]
                if len(non_empty_v) >= 3:
                    if require_forward_progress and not scrolled_from_start:
                        if attempt > max_attempts:
                            break
                        if char_stall_count >= 1 and not focus_refocused_this_attempt:
                            await _refocus_inner_editor(f"0-gutter CharTrack stall #{char_stall_count}", dir_hint="down")
                        if char_stall_count == 4:
                            total_page_keys += 1
                            await run_adb_shell(f"input {disp_pfx}keyevent 93 >/dev/null 2>&1", ser)
                            caret_pos = "bottom"
                            last_dir = "down"
                            actions_taken.append(f"Attempt {attempt} [CharTrack Ln {tracked_ln}]: Unstall PageDown(93) on 0-gutter wrapped screen")
                            prev_attempt_img = img
                            await asyncio.sleep(0.20)
                            await dismiss_keyboard(ser, valid_d)
                            continue
                        elif char_stall_count >= 5:
                            if target_total_lines > 0 and tracked_ln >= target_total_lines - 4:
                                reconciled = state.reconcile_eof_total_lines_and_complete_project(
                                    actual_eof_line=tracked_ln,
                                    eof_reason=f"Physical EOF verified inside wrapped Line {tracked_ln:,}",
                                )
                                corr_tot = int(reconciled.get("target_total_lines") or tracked_ln)
                                return {
                                    "status": "ok",
                                    "reached": True,
                                    "eof_reached": True,
                                    "character_tracking_mode": True,
                                    "target_top": tracked_ln,
                                    "actual_top": tracked_ln,
                                    "actual_bottom": corr_tot,
                                    "arrows_pressed": total_arrows,
                                    "page_keys_pressed": total_page_keys,
                                    "attempts": min(attempt, max_attempts),
                                    "snapshot_bytes": latest_snap,
                                    "actions_taken": actions_taken,
                                }
                            break
                        step_cnt = (caret_span + 18) if (total_arrows > 0 and not attempt_visual_moved) else 20
                        keys = " ".join(["20"] * step_cnt)
                        total_arrows += step_cnt
                        await run_adb_shell(f"input {disp_pfx}keyevent {keys} >/dev/null 2>&1", ser)
                        caret_pos = "bottom"
                        last_dir = "down"
                        actions_taken.append(
                            f"Attempt {attempt} [CharTrack Ln {tracked_ln}]: 0-gutter viewport unchanged -> stepped {step_cnt} Down(20) arrows"
                        )
                        prev_attempt_img = img
                        await asyncio.sleep(0.18)
                        await dismiss_keyboard(ser, valid_d)
                        continue
                    if attempt == 1 and total_arrows == 0 and not scrolled_from_start:
                        trim_step = 20
                        keys = " ".join(["20"] * trim_step)
                        total_arrows += trim_step
                        await run_adb_shell(f"input {disp_pfx}keyevent {keys} >/dev/null 2>&1", ser)
                        caret_pos = "bottom"
                        last_dir = "down"
                        actions_taken.append(
                            f"Attempt 1 [CharTrack Ln {tracked_ln}]: 0 gutter numbers, stepped {trim_step} Down(20) arrows for wrapped continuation"
                        )
                        prev_attempt_img = img
                        await asyncio.sleep(0.18)
                        await dismiss_keyboard(ser, valid_d)
                        continue
                    row0_txt = str(loc.get("current_row0_text") or (non_empty_v[0].get("text") if non_empty_v else ""))
                    state.orchestration_state["cursor_line"] = tracked_ln
                    state.sync_alignment_gutter_lines(
                        tracked_ln,
                        tracked_ln,
                        character_tracking_mode=True,
                        anchor_preview=row0_txt,
                    )
                    actions_taken.append(
                        f"Character Tracking accepted wrapped continuation for Line {tracked_ln} ({len(non_empty_v)} visual rows) on check {attempt}"
                    )
                    return {
                        "status": "ok",
                        "reached": True,
                        "character_tracking_mode": True,
                        "is_wrapped_continuation": True,
                        "matched_anchor_text": row0_txt,
                        "target_top": tracked_ln,
                        "actual_top": tracked_ln,
                        "actual_bottom": tracked_ln,
                        "arrows_pressed": total_arrows,
                        "page_keys_pressed": total_page_keys,
                        "attempts": min(attempt, max_attempts),
                        "snapshot_bytes": latest_snap,
                        "actions_taken": actions_taken,
                    }

        if is_exact_or_wrapped_top or is_contiguous_overlap:
            # Ensure no mini-modal / toast popup contaminates the aligned viewport frame
            if latest_snap:
                modal_res = await resolve_and_dismiss_mini_modals(
                    serial=ser,
                    display_id=valid_d,
                    image_bytes=latest_snap,
                    caller_node=caller_node
                )
                if modal_res.get("detected") and modal_res.get("snapshot_bytes"):
                    latest_snap = modal_res["snapshot_bytes"]
                    actions_taken.extend(modal_res.get("actions_taken", []))
                    dec_clean = await asyncio.to_thread(
                        lambda raw_b: cv2.imdecode(np.frombuffer(raw_b, np.uint8), cv2.IMREAD_COLOR),
                        latest_snap,
                    )
                    if dec_clean is not None:
                        img = dec_clean
            actual_top = target_top if is_exact_or_wrapped_top else int(cur_t)
            if last_g and last_g >= actual_top and (last_g - actual_top) <= 75:
                actual_bot = last_g
                page_span = actual_bot - actual_top + 1
            else:
                actual_bot = actual_top + page_span - 1

            wrap_check = await asyncio.to_thread(detect_line_wrap_state, img, dpi_factor=dpi_factor, gutter=gutter)
            still_char_mode = bool(wrap_check.get("is_bottom_wrapped", False))
            state.orchestration_state["cursor_line"] = actual_bot if caret_pos == "bottom" else actual_top
            if total_arrows > 0 or total_page_keys > 0:
                state.orchestration_state["last_arrow_count"] = total_arrows + (total_page_keys * caret_span)
            state.sync_alignment_gutter_lines(actual_top, actual_bot, character_tracking_mode=still_char_mode)
            actions_taken.append(
                f"Verified top Line {actual_top} at y={first_y}px (range {actual_top}..{actual_bot}"
                + (", contiguous overlap" if is_contiguous_overlap and not is_exact_or_wrapped_top else "")
                + f") on check {attempt}"
            )
            return {
                "status": "ok",
                "reached": True,
                "character_tracking_mode": still_char_mode,
                "transitioned_to_gutter": bool(char_mode and not still_char_mode),
                "contiguous_overlap": bool(is_contiguous_overlap and not is_exact_or_wrapped_top),
                "target_top": target_top,
                "actual_top": actual_top,
                "actual_bottom": actual_bot,
                "arrows_pressed": total_arrows,
                "page_keys_pressed": total_page_keys,
                "attempts": min(attempt, max_attempts),
                "snapshot_bytes": latest_snap,
                "actions_taken": actions_taken
            }

        if not cur_t or cur_t <= 0:
            # Viewport has 0 gutter numbers: check if this is a full-screen wrapped continuation of tracked_ln!
            wrap_zero = await asyncio.to_thread(detect_line_wrap_state, img, dpi_factor=dpi_factor, gutter=[])
            if wrap_zero.get("content_row_count", 0) >= 3:
                eff_tracked = int(tracked_ln or max(1, target_top - 1))
                row0_txt = str(wrap_zero.get("top_text_anchor") or "")
                bot_txt_z = str(wrap_zero.get("bottom_text_anchor") or "")
                tgt_top_z = str(wrap_zero.get("target_top_text_anchor") or "")

                # Keep live wrap telemetry populated so Live Desktop ALWAYS displays the visual gutter place-stamp
                live_pd_cnt = max(1, int(state.orchestration_state.get("live_wrap_pd_from_parent") or 1))
                live_pg_num = max(1, int(state.latest_telemetry.get("current_page") or len(state.captured_frames) or 1))
                state.orchestration_state["top_text_anchor"] = row0_txt[:120]
                state.orchestration_state["bottom_text_anchor"] = bot_txt_z[:120]
                state.orchestration_state["target_top_text_anchor"] = tgt_top_z[:120]
                state.orchestration_state["active_wrap_telemetry"] = {
                    "is_zero_gutter": True,
                    "parent_line": eff_tracked,
                    "wrap_subpage": live_pd_cnt,
                    "pd_from_parent": live_pd_cnt,
                    "pd_from_top": live_pg_num,
                    "visual_rows_from_parent": live_pd_cnt * 20,
                    "step_unit": "PD",
                    "overlap_up_arrows": 2,
                    "top_text_anchor": row0_txt[:120],
                    "bottom_text_anchor": bot_txt_z[:120],
                    "target_top_text_anchor": tgt_top_z[:120],
                    "est_chars_offset": live_pd_cnt * 1750,
                    "est_char_start": max(0, (live_pd_cnt - 1) * 1750),
                    "est_char_end": live_pd_cnt * 1750,
                    "gutter_badge": f"L{eff_tracked}+PD{live_pd_cnt}",
                    "top_pd_badge": f"PD{live_pg_num}",
                }
                state.latest_alignment_status["wrap_telemetry"] = state.orchestration_state["active_wrap_telemetry"]

                # When caller explicitly disabled character tracking (`character_tracking_mode is False`,
                # e.g., G3 auto-resume or surgical gap-fill seeking a guttered target line past a mega-wrapped
                # line like L631 / L8087), DO NOT falsely return reached=True inside the wrapped line!
                # First: if `target_top` is near EOF or near Line 1, leap straight out of the mega-wrap
                # via Ctrl+End (113+123) or Ctrl+Home (113+122) instead of stepping 1 PageDown at a time!
                if character_tracking_mode is False:
                    if attempt > max_attempts:
                        actions_taken.append(
                            f"Attempt {attempt}: Exhausted retries still inside 0-gutter wrap while seeking gutter Ln {target_top} (refusing to mislabel wrap as Ln {eff_tracked})"
                        )
                        break
                    if (
                        not zero_gutter_ctrl_end_tried
                        and target_total_lines > 0
                        and 0 <= (target_total_lines - target_top) <= 250
                    ):
                        zero_gutter_ctrl_end_tried = True
                        if not focus_refocused_this_attempt:
                            await _refocus_inner_editor(
                                f"Attempt {attempt}: refocusing inner editor before Ctrl+End escape from 0-gutter wrap",
                                dir_hint="down",
                            )
                        await send_hid_keycombination(113, 123, serial=ser, caller_node=caller_node)
                        await asyncio.sleep(0.45)
                        await dismiss_keyboard(ser, valid_d)
                        caret_pos = "bottom"
                        last_dir = "up"
                        prev_attempt_img = img
                        actions_taken.append(
                            f"Attempt {attempt}: Landed inside 0-gutter mega-wrap while seeking near-EOF Ln {target_top}/{target_total_lines} -> leaped via Ctrl+End (113+123)"
                        )
                        continue
                    if (
                        not zero_gutter_ctrl_home_tried
                        and target_top <= 250
                    ):
                        zero_gutter_ctrl_home_tried = True
                        if not focus_refocused_this_attempt:
                            await _refocus_inner_editor(
                                f"Attempt {attempt}: refocusing inner editor before Ctrl+Home escape from 0-gutter wrap",
                                dir_hint="up",
                            )
                        await send_hid_keycombination(113, 122, serial=ser, caller_node=caller_node)
                        await asyncio.sleep(0.45)
                        await dismiss_keyboard(ser, valid_d)
                        caret_pos = "top"
                        last_dir = "down"
                        prev_attempt_img = img
                        actions_taken.append(
                            f"Attempt {attempt}: Landed inside 0-gutter mega-wrap while seeking near-start Ln {target_top} -> leaped via Ctrl+Home (113+122)"
                        )
                        continue
                    if (not attempt_visual_moved or char_stall_count >= 1) and not focus_refocused_this_attempt:
                        await _refocus_inner_editor(
                            f"Attempt {attempt}: refocusing inner editor inside 0-gutter wrapped Ln {eff_tracked} before PageDown escape",
                            dir_hint="down",
                        )
                    escape_dir = "up" if (last_dir == "up" and (actual_top is None or target_top < actual_top)) else "down"
                    escape_kc = "92" if escape_dir == "up" else "93"
                    total_page_keys += 1
                    await run_adb_shell(f"input {disp_pfx}keyevent {escape_kc} >/dev/null 2>&1", ser)
                    caret_pos = "top" if escape_dir == "up" else "bottom"
                    last_dir = escape_dir
                    state.orchestration_state["live_wrap_pd_from_parent"] = live_pd_cnt + (1 if escape_dir == "down" else -1 if live_pd_cnt > 1 else 0)
                    actions_taken.append(
                        f"Attempt {attempt}: landed inside 0-gutter wrapped Ln {eff_tracked} while seeking gutter Ln {target_top} -> stepped Page{'Up' if escape_dir == 'up' else 'Down'}({escape_kc}) to exit wrap"
                    )
                    prev_attempt_img = img
                    await asyncio.sleep(0.22)
                    await dismiss_keyboard(ser, valid_d)
                    continue
                # HARD FORWARD-PROGRESS INVARIANT: when require_forward_progress=True (e.g. Node 6 arrow_down),
                # NEVER return reached=True with 0 movement on an identical viewport! Auto-enter Character
                # Tracking Mode, snapshot the bottom anchor window, and dispatch downward arrows!
                if require_forward_progress and not scrolled_from_start:
                    char_mode = True
                    tracked_ln = eff_tracked
                    if not bot_anchor:
                        bot_anchor = str(wrap_zero.get("bottom_text_anchor") or "")
                    if not tgt_top_anchor:
                        tgt_top_anchor = str(wrap_zero.get("target_top_text_anchor") or "")
                    if not active_anchor_win:
                        active_anchor_win = list(wrap_zero.get("bottom_anchor_window") or [])
                    state.orchestration_state.update({
                        "character_tracking_mode": True,
                        "character_tracking_line": eff_tracked,
                        "bottom_text_anchor": bot_anchor,
                        "target_top_text_anchor": tgt_top_anchor,
                        "bottom_anchor_window": active_anchor_win,
                    })
                    if attempt > max_attempts or char_stall_count >= 5:
                        break
                    if char_stall_count >= 1 and not focus_refocused_this_attempt:
                        await _refocus_inner_editor(f"0-gutter auto-enter stall #{char_stall_count}", dir_hint="down")
                    if char_stall_count == 4:
                        total_page_keys += 1
                        await run_adb_shell(f"input {disp_pfx}keyevent 93 >/dev/null 2>&1", ser)
                        caret_pos = "bottom"
                        last_dir = "down"
                        actions_taken.append(f"Attempt {attempt}: 0-gutter wrapped screen unchanged -> unstall PageDown(93) on Ln {eff_tracked}")
                    else:
                        step_cnt = (caret_span + 18) if (total_arrows > 0 and not attempt_visual_moved) else 20
                        keys = " ".join(["20"] * step_cnt)
                        total_arrows += step_cnt
                        await run_adb_shell(f"input {disp_pfx}keyevent {keys} >/dev/null 2>&1", ser)
                        caret_pos = "bottom"
                        last_dir = "down"
                        actions_taken.append(
                            f"Attempt {attempt}: 0-gutter wrapped Ln {eff_tracked} unchanged -> auto-entered CharTrack & stepped {step_cnt} Down(20) arrows"
                        )
                    prev_attempt_img = img
                    await asyncio.sleep(0.18)
                    await dismiss_keyboard(ser, valid_d)
                    continue

                # If a random-access seek (`not require_forward_progress` and not in active `char_mode`)
                # lands inside an intermediate 0-gutter mega-wrap line (e.g. L631) while seeking a target
                # near EOF (e.g. L904/909), NEVER mislabel the intermediate wrap as `eff_tracked` —
                # leap straight to EOF via Ctrl+End!
                if (
                    not require_forward_progress
                    and not char_mode
                    and not zero_gutter_ctrl_end_tried
                    and target_total_lines > 0
                    and 0 <= (target_total_lines - target_top) <= 250
                    and attempt <= max_attempts
                ):
                    zero_gutter_ctrl_end_tried = True
                    if not focus_refocused_this_attempt:
                        await _refocus_inner_editor(
                            f"Attempt {attempt}: refocusing inner editor before Ctrl+End leap from 0-gutter wrap",
                            dir_hint="down",
                        )
                    await send_hid_keycombination(113, 123, serial=ser, caller_node=caller_node)
                    await asyncio.sleep(0.45)
                    await dismiss_keyboard(ser, valid_d)
                    caret_pos = "bottom"
                    last_dir = "up"
                    prev_attempt_img = img
                    actions_taken.append(
                        f"Attempt {attempt}: Hit intermediate 0-gutter mega-wrap while seeking near-EOF Ln {target_top}/{target_total_lines} -> leaped via Ctrl+End (113+123)"
                    )
                    continue

                state.orchestration_state.update({
                    "character_tracking_mode": True,
                    "character_tracking_line": eff_tracked,
                    "cursor_line": eff_tracked,
                })
                state.sync_alignment_gutter_lines(
                    eff_tracked,
                    eff_tracked,
                    character_tracking_mode=True,
                    anchor_preview=row0_txt,
                )
                actions_taken.append(
                    f"Attempt {attempt}: 0 gutter numbers with {wrap_zero.get('content_row_count')} wrapped content rows -> auto-entered Character Tracking for Line {eff_tracked}"
                )
                return {
                    "status": "ok",
                    "reached": True,
                    "character_tracking_mode": True,
                    "is_wrapped_continuation": True,
                    "matched_anchor_text": row0_txt,
                    "target_top": eff_tracked,
                    "actual_top": eff_tracked,
                    "actual_bottom": eff_tracked,
                    "arrows_pressed": total_arrows,
                    "page_keys_pressed": total_page_keys,
                    "attempts": min(attempt, max_attempts),
                    "snapshot_bytes": latest_snap,
                    "actions_taken": actions_taken,
                }
            if attempt <= max_attempts:
                backup_cnt = (caret_span + 18) if caret_pos == "bottom" else 18
                keys = " ".join(["19"] * backup_cnt)
                total_arrows += backup_cnt
                await run_adb_shell(f"input {disp_pfx}keyevent {keys} >/dev/null 2>&1", ser)
                caret_pos = "top"
                last_dir = "up"
                actions_taken.append(
                    f"Attempt {attempt}: No gutter numbers visible -> backed up {backup_cnt} Up(19) arrows toward Ln {target_top}"
                )
            prev_attempt_img = img
            await dismiss_keyboard(ser, valid_d)
            await asyncio.sleep(0.18)
            continue

        actual_top = cur_t
        actual_bot = cur_bot
        if last_g and last_g >= cur_t and 4 <= (last_g - cur_t + 1) <= 75:
            page_span = last_g - cur_t + 1

        # Check whether the viewport actually moved on the previous attempt
        viewport_moved = (
            (prev_top is not None and (cur_t != prev_top or (prev_first_y is not None and abs(first_y - prev_first_y) >= 14)))
            or (prev_attempt_img is not None and attempt_visual_moved)
        )
        if prev_top is not None:
            if viewport_moved:
                stall_count = 0
                caret_pos = "bottom" if last_dir == "down" else "top"
            else:
                stall_count += 1

        tail_lines_txt = ""
        if state.document_lines:
            tail_keys = sorted(state.document_lines.keys())[-8:]
            tail_lines_txt = "\n".join(str(state.document_lines.get(k, "")) for k in tail_keys)

        # Physical scroll-stall at EOF when DAG 1 total_lines overestimated the true document length:
        # Must only trigger after editor refocus (stall_count >= 2) has already been attempted and
        # subsequent downward scrolls still cannot advance (stall_count >= 5), AND actual_bot is near
        # target_total_lines (within 15% or <= 4000 lines when CODESCAN_FILE_END is at the very last line).
        near_expected_eof = (
            target_total_lines <= 0
            or actual_bot >= target_total_lines - 4
            or (
                actual_bot >= int(target_total_lines * 0.85)
                and (target_total_lines - actual_bot) <= 4500
                and "CODESCAN_FILE_END" in tail_lines_txt
            )
        )
        scroll_stalled_at_bottom = bool(
            target_top > cur_t
            and (total_arrows > 0 or total_page_keys > 0)
            and stall_count >= 5
            and near_expected_eof
        )

        # Multi-Situation EOF Detection (ONLY when navigating DOWNWARD toward/past EOF — NEVER when
        # scrolling UPWARD from EOF to an earlier line such as surgical gap-fill for L125!):
        # 1. Standard EOF: actual_bot >= target_total_lines (e.g. 32,881 / 32,881)
        # 2. 'Offline' / Cloud-Sync Editor Overlay EOF: actual_bot is 1..4 lines short of target_total_lines
        #    while the bottom-left '[icon] Offline' pill or round Cloud-Sync icon covers the last lines.
        # 3. Physical Scroll-Stall EOF: downward scrolling stalls at actual_bot when DAG 1 total_lines
        #    was inaccurate.
        navigating_toward_eof = bool(
            target_top > 1
            and cur_t > 0
            and target_top >= cur_t
            and (caller_node != "verification_trigger" or target_top >= max(1, actual_bot - 4))
        )
        if (
            navigating_toward_eof
            and (
                (target_total_lines > 0 and actual_bot >= target_total_lines - 4 and (total_arrows > 0 or total_page_keys > 0 or actual_bot >= target_total_lines))
                or scroll_stalled_at_bottom
            )
        ):
            offline_det = bool(meta.get("offline_overlay_detected"))
            offline_info = meta.get("offline_info") or {}
            if not offline_det and (actual_bot < target_total_lines or scroll_stalled_at_bottom):
                offline_info = await asyncio.to_thread(detect_offline_editor_overlay, img, use_ocr=True)
                offline_det = bool(
                    offline_info.get("detected")
                    or offline_info.get("badge_detected")
                    or offline_info.get("cv_icon_detected")
                )

            is_eof, eof_reason = is_eof_reached_with_offline_awareness(
                bottom_line=actual_bot,
                total_lines=target_total_lines,
                offline_detected=offline_det,
                tail_text=tail_lines_txt,
                scroll_stalled_at_bottom=scroll_stalled_at_bottom,
                occluded_allowance=int(offline_info.get("occluded_lines_allowance") or 0),
            )
            if is_eof:
                is_decoupled_g3_caller = caller_node in (
                    "verification_trigger",
                    "part_gutter_align",
                    "part_wrap_align",
                    "g3_part_home",
                ) or not bool(state.document_lines)
                if is_decoupled_g3_caller:
                    # In decoupled G3 image capture (before G4 OCR has transcribed lines),
                    # DO NOT prematurely mark the DB project `status='completed'`!
                    corrected_total = max(int(actual_bot or 0), int(target_total_lines or 0))
                else:
                    reconciled = state.reconcile_eof_total_lines_and_complete_project(
                        actual_eof_line=actual_bot,
                        eof_reason=eof_reason,
                    )
                    corrected_total = int(reconciled.get("target_total_lines") or actual_bot)
                occluded_cnt = max(0, corrected_total - actual_bot)
                state.orchestration_state["cursor_line"] = corrected_total
                if total_arrows > 0 or total_page_keys > 0:
                    state.orchestration_state["last_arrow_count"] = total_arrows + (total_page_keys * caret_span)
                state.latest_telemetry["current_top_line"] = actual_top
                state.latest_telemetry["current_bottom_line"] = corrected_total
                actions_taken.append(f"EOF verified after DownArrow check: {eof_reason} ✔")
                return {
                    "status": "ok",
                    "reached": True,
                    "eof_reached": True,
                    "offline_overlay_detected": offline_det,
                    "offline_info": offline_info,
                    "occluded_tail_lines": occluded_cnt,
                    "eof_reason": eof_reason,
                    "corrected_total_lines": corrected_total,
                    "target_top": target_top,
                    "actual_top": actual_top,
                    "actual_bottom": corrected_total,
                    "arrows_pressed": total_arrows,
                    "page_keys_pressed": total_page_keys,
                    "attempts": min(attempt, max_attempts),
                    "snapshot_bytes": latest_snap,
                    "actions_taken": actions_taken,
                }

        # If this was the final post-keystroke verification check, break out
        if attempt > max_attempts:
            break

        # Fast-path on attempt 1 when target_top is much closer to EOF (Ctrl+End) or Line 1 (Ctrl+Home) than to cur_t
        if attempt == 1 and use_page_keys:
            if (
                target_total_lines > 100
                and target_top > cur_t + 120
                and 0 <= (target_total_lines - target_top) < int((target_top - cur_t) * 0.45)
            ):
                await send_hid_keycombination(113, 123, serial=ser, caller_node=caller_node)
                await asyncio.sleep(0.35)
                await dismiss_keyboard(ser, valid_d)
                caret_pos = "bottom"
                last_dir = "up"
                prev_top = cur_t
                prev_first_y = first_y
                actions_taken.append(
                    f"Attempt 1: Dispatched Ctrl+End (113+123) shortcut from Ln {cur_t} to EOF (~Ln {target_total_lines}) before PageUp to Ln {target_top}"
                )
                continue
            elif cur_t - target_top > 1500 and (target_top + 500) < (cur_t - target_top):
                await send_hid_keycombination(113, 122, serial=ser, caller_node=caller_node)
                await asyncio.sleep(0.35)
                await dismiss_keyboard(ser, valid_d)
                caret_pos = "top"
                last_dir = "down"
                prev_top = cur_t
                prev_first_y = first_y
                actions_taken.append(
                    f"Attempt 1: Dispatched Ctrl+Home (113+122) shortcut from Ln {cur_t} to Line 1 before PageDown to Ln {target_top}"
                )
                continue

        # Determine exact visual row delta and scroll direction using visible gutter Y-coordinates
        target_in_gutter = [y for (y, n) in gutter if n == target_top] if gutter else []
        rows_span_visible = max(1, int(round((last_y - first_y) / row_pitch))) if (gutter and len(gutter) >= 2) else caret_span
        avg_rows_per_line = (
            max(1.0, min(4.0, float(rows_span_visible) / float(max(1, last_g - first_g))))
            if (gutter and last_g > first_g)
            else 1.0
        )

        if target_in_gutter:
            y_t = target_in_gutter[0]
            cur_dir = "down"
            visual_rows_diff = max(1, int(round((y_t - top_row_y) / row_pitch)))
            diff = max(1, target_top - cur_t)
        elif gutter and last_g and target_top > last_g:
            cur_dir = "down"
            diff = target_top - cur_t
            rows_to_last = max(1, int(round((last_y - top_row_y) / row_pitch)))
            rem_lines = target_top - last_g
            if rem_lines == 1:
                visual_rows_diff = rows_to_last + 1
            else:
                visual_rows_diff = rows_to_last + max(rem_lines, int(round(rem_lines * avg_rows_per_line)))
        elif target_top > cur_t:
            cur_dir = "down"
            diff = target_top - cur_t
            visual_rows_diff = max(diff, int(round(diff * avg_rows_per_line)))
        else:
            # target_top < first_g (overshot downward; need to scroll UP)
            cur_dir = "up"
            lines_above = max(1, cur_t - target_top)
            diff = -lines_above
            if lines_above == 1 and first_y > max_top_row_y:
                # Only the top visual row(s) of target_top scrolled above top_row_y while its wrapped tail is still visible
                visual_rows_diff = 1
            else:
                visual_rows_diff = max(lines_above, int(round(lines_above * avg_rows_per_line)))

        # If stalled even once (or outer focus ring wasn't cleared yet), tap cleanly inside the center
        # code body (never toolbar, never bottom dock/Offline badge) to restore inner CodeMirror caret focus.
        if stall_count >= 1 and not focus_refocused_this_attempt:
            await _refocus_inner_editor(f"stall #{stall_count} on Ln {cur_t}", dir_hint=cur_dir)

        # Decide between coarse PageUp/PageDown (92/93) and fine Arrow Up/Down (19/20)
        if use_page_keys and visual_rows_diff >= 36 and abs(diff) >= page_span and stall_count == 0 and not target_in_gutter:
            num_pages = max(1, min(60, visual_rows_diff // 24))
            rem_rows = visual_rows_diff - (num_pages * 24)
            page_key = "93" if cur_dir == "down" else "92"
            trim_key = "20" if cur_dir == "down" else "19"
            keys = [page_key] * num_pages
            total_page_keys += num_pages
            if 0 < rem_rows <= 12:
                keys.extend([trim_key] * rem_rows)
                total_arrows += rem_rows
            if len(keys) <= 30:
                cmd_str = f"input {disp_pfx}keyevent {' '.join(keys)} >/dev/null 2>&1"
            else:
                chunks = [keys[i:i + 30] for i in range(0, len(keys), 30)]
                cmd_str = "; sleep 0.04; ".join(
                    f"input {disp_pfx}keyevent {' '.join(ch)} >/dev/null 2>&1" for ch in chunks
                )
            await run_adb_shell(cmd_str, ser, timeout=8.0)
            caret_pos = "bottom" if cur_dir == "down" else "top"
            actions_taken.append(
                f"Attempt {attempt}: Coarse {'PageDown(93)' if cur_dir == 'down' else 'PageUp(92)'} x{num_pages}"
                + (f" + {rem_rows} arrows" if 0 < rem_rows <= 12 else "")
                + f" from Ln {cur_t} toward Ln {target_top} (rows={visual_rows_diff})"
            )
        else:
            arrow_key = "20" if cur_dir == "down" else "19"
            needs_caret_traverse = (
                (cur_dir == "up" and caret_pos == "bottom")
                or (cur_dir == "down" and caret_pos == "top")
                or stall_count == 1
                or focus_refocused_this_attempt
            )
            if stall_count >= 2 and use_page_keys and visual_rows_diff >= 12:
                pkey = "93" if cur_dir == "down" else "92"
                total_page_keys += 1
                await run_adb_shell(f"input {disp_pfx}keyevent {pkey} >/dev/null 2>&1", ser)
                actions_taken.append(f"Attempt {attempt}: Unstall {'PageDown(93)' if cur_dir == 'down' else 'PageUp(92)'} from Ln {cur_t}")
                prev_top = cur_t
                prev_first_y = first_y
                last_dir = cur_dir
                caret_pos = "bottom" if cur_dir == "down" else "top"
                await asyncio.sleep(0.20)
                await dismiss_keyboard(ser, valid_d)
                continue
            elif cur_t == 1 and cur_dir == "down" and attempt == 1:
                adjust_step = min(70, caret_span + visual_rows_diff + padding)
            elif needs_caret_traverse:
                adjust_step = min(70, caret_span + visual_rows_diff)
            else:
                adjust_step = min(55, visual_rows_diff)

            adjust_step = max(1, adjust_step)
            keys = " ".join([arrow_key] * adjust_step)
            total_arrows += adjust_step
            await run_adb_shell(cmd_str := f"input {disp_pfx}keyevent {keys} >/dev/null 2>&1", ser)
            caret_pos = "bottom" if cur_dir == "down" else "top"
            actions_taken.append(
                f"Attempt {attempt}: Dispatched {adjust_step} {'Down(20)' if cur_dir == 'down' else 'Up(19)'} arrows from Ln {cur_t} (y={first_y}) toward Ln {target_top} (visual_rows={visual_rows_diff}, traverse={needs_caret_traverse})"
            )

        prev_top = cur_t
        prev_first_y = first_y
        prev_attempt_img = img
        last_dir = cur_dir
        await asyncio.sleep(0.18)
        await dismiss_keyboard(ser, valid_d)

    return {
        "status": "error",
        "reached": False,
        "target_top": target_top,
        "actual_top": actual_top,
        "actual_bottom": actual_bot,
        "arrows_pressed": total_arrows,
        "page_keys_pressed": total_page_keys,
        "attempts": max_attempts,
        "snapshot_bytes": latest_snap,
        "actions_taken": actions_taken
    }


def detect_mini_modal_popups(image_or_bytes: Any) -> Dict[str, Any]:
    """
    High-speed visual detector (<4ms) for Teams floating mini-modals / toast pop-ups
    (e.g. 'Something went wrong so we couldn\'t upload...', 'Unable to auto-save. Please save manually...').
    Identifies each floating modal bounding box (yellow box in reference) and computes the exact
    pixel center (close_x, close_y) of its right-side 'X' close control (red circle in reference).
    """
    try:
        if image_or_bytes is None:
            return {"detected": False, "count": 0, "popups": [], "close_targets": []}
        if isinstance(image_or_bytes, (bytes, bytearray)):
            if len(image_or_bytes) < 1000:
                return {"detected": False, "count": 0, "popups": [], "close_targets": []}
            arr = np.frombuffer(image_or_bytes, dtype=np.uint8)
            img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        elif isinstance(image_or_bytes, np.ndarray):
            img = image_or_bytes
        else:
            return {"detected": False, "count": 0, "popups": [], "close_targets": []}

        if img is None or img.size == 0:
            return {"detected": False, "count": 0, "popups": [], "close_targets": []}

        h, w = img.shape[:2]
        sx = w / 1920.0
        sy = h / 1080.0

        # Search within editor document body (excluding top toolbar y<260 and bottom system bar y>972)
        y1, y2 = int(round(260 * sy)), int(round(972 * sy))
        x1, x2 = int(round(380 * sx)), int(round(1540 * sx))
        roi = img[y1:y2, x1:x2]
        if roi.size == 0:
            return {"detected": False, "count": 0, "popups": [], "close_targets": []}

        b = roi[:, :, 0].astype(np.int16)
        g = roi[:, :, 1].astype(np.int16)
        r = roi[:, :, 2].astype(np.int16)

        # Teams mini-modal / toast card surface is neutral dark gray BGR ~(48, 49, 50)
        # contrasting against the dark editor canvas BGR ~(31, 31, 31) and orange/amber syntax text.
        card_mask = (
            (np.abs(r - b) <= 8)
            & (np.abs(r - g) <= 8)
            & (g >= 42)
            & (g <= 58)
        ).astype(np.uint8) * 255

        kw = max(15, int(round(45 * sx)))
        kh = max(5, int(round(12 * sy)))
        closed = cv2.morphologyEx(card_mask, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (kw, kh)))

        ow = max(40, int(round(180 * sx)))
        oh = max(12, int(round(32 * sy)))
        opened = cv2.morphologyEx(closed, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (ow, oh)))

        num_labels, _, stats, _ = cv2.connectedComponentsWithStats(opened)
        popups: List[Dict[str, Any]] = []

        for i in range(1, num_labels):
            rx, ry, rw, rh, area = stats[i]
            if rw < int(260 * sx) or rw > int(960 * sx):
                continue
            if rh < int(36 * sy) or rh > int(230 * sy):
                continue

            abs_x = x1 + int(rx)
            abs_y = y1 + int(ry)
            abs_w = int(rw)
            abs_h = int(rh)

            card_crop = img[abs_y:abs_y + abs_h, abs_x:abs_x + abs_w]
            cb = card_crop[:, :, 0].astype(np.int16)
            cg = card_crop[:, :, 1].astype(np.int16)
            cr = card_crop[:, :, 2].astype(np.int16)

            # Check for left red circular error/status icon
            red_mask = ((cr - cg > 60) & (cr > 165) & (cb < 155)).astype(np.uint8)
            red_pixels = int(np.sum(red_mask))
            red_center = None
            if red_pixels >= max(20, int(80 * sx * sy)):
                rys, rxs = np.where(red_mask > 0)
                red_center = [
                    int(round(abs_x + float(np.mean(rxs)))),
                    int(round(abs_y + float(np.mean(rys))))
                ]

            # Locate the 'X' close control in the right-side region of the mini-modal
            x_search_l = max(0, abs_w - int(round(65 * sx)))
            x_search_r = max(x_search_l + 1, abs_w - int(round(12 * sx)))
            y_search_t = max(0, int(round(10 * sy)))
            y_search_b = min(abs_h, int(round(60 * sy)))

            x_patch = card_crop[y_search_t:y_search_b, x_search_l:x_search_r]
            # Geometric fallback center for the 'X' button (35px from right edge, 31px from top edge at 1080p)
            close_x = abs_x + abs_w - int(round(35 * sx))
            close_y = abs_y + int(round(31 * sy))
            x_glyph_pixels = 0

            if x_patch.size > 0:
                gray_patch = cv2.cvtColor(x_patch, cv2.COLOR_BGR2GRAY)
                ys, xs = np.where(gray_patch > 110)
                x_glyph_pixels = int(len(xs))
                if x_glyph_pixels >= max(8, int(15 * sx * sy)):
                    close_x = int(round(abs_x + x_search_l + float(np.mean(xs))))
                    close_y = int(round(abs_y + y_search_t + float(np.mean(ys))))

            min_red = max(35, int(110 * sx * sy))
            min_x_glyph = max(8, int(18 * sx * sy))
            if red_pixels >= min_red or x_glyph_pixels >= min_x_glyph:
                conf = min(0.99, round(0.65 + (0.20 if red_pixels >= min_red else 0.0) + (0.14 if x_glyph_pixels >= min_x_glyph else 0.0), 2))
                popups.append({
                    "bbox": [abs_x, abs_y, abs_w, abs_h],
                    "close_button": [close_x, close_y],
                    "red_icon_center": red_center,
                    "red_icon_pixels": red_pixels,
                    "x_glyph_pixels": x_glyph_pixels,
                    "confidence": conf
                })

        # Also detect top notification / call banner (e.g. Microsoft Teams meeting banner at y=95..180)
        # which pushes the editor toolbar down by ~90px and has a right-side 'X' close button around (1892, 149).
        try:
            tb_y1, tb_y2 = int(round(98 * sy)), int(round(178 * sy))
            tb_x1, tb_x2 = int(round(200 * sx)), int(round(1500 * sx))
            tb_strip = img[tb_y1:tb_y2, tb_x1:tb_x2]
            if tb_strip.size > 0:
                tb_b = tb_strip[:, :, 0].astype(np.int16)
                tb_g = tb_strip[:, :, 1].astype(np.int16)
                indigo_ratio = float(np.mean((tb_b >= 55) & ((tb_b - tb_g) >= 15)))
                if indigo_ratio >= 0.45:
                    xb_x1, xb_x2 = int(round(1862 * sx)), min(w, int(round(1914 * sx)))
                    xb_y1, xb_y2 = int(round(105 * sy)), int(round(175 * sy))
                    xb_patch = img[xb_y1:xb_y2, xb_x1:xb_x2]
                    cx_top = int(round(1892 * sx))
                    cy_top = int(round(145 * sy))
                    x_cnt = 0
                    if xb_patch.size > 0:
                        xb_gray = cv2.cvtColor(xb_patch, cv2.COLOR_BGR2GRAY)
                        xys, xxs = np.where(xb_gray > 150)
                        x_cnt = int(len(xxs))
                        if x_cnt >= max(15, int(30 * sx * sy)):
                            cx_top = int(round(xb_x1 + float(np.mean(xxs))))
                            cy_top = int(round(xb_y1 + float(np.mean(xys))))
                    if x_cnt >= max(15, int(30 * sx * sy)):
                        popups.append({
                            "bbox": [0, tb_y1, w, tb_y2 - tb_y1],
                            "close_button": [cx_top, cy_top],
                            "red_icon_center": None,
                            "red_icon_pixels": 0,
                            "x_glyph_pixels": x_cnt,
                            "confidence": 0.96,
                            "banner_type": "teams_top_call_banner"
                        })
        except Exception:
            pass

        # Sort top-to-bottom by Y coordinate so closing upper toast first never shifts lower toast coordinates
        popups.sort(key=lambda p: p["bbox"][1])
        for idx, p_item in enumerate(popups, start=1):
            p_item["index"] = idx

        return {
            "detected": len(popups) > 0,
            "count": len(popups),
            "popups": popups,
            "close_targets": [p["close_button"] for p in popups]
        }
    except Exception as e:
        print(f"[detect_mini_modal_popups] Error: {e}")
        return {"detected": False, "count": 0, "popups": [], "close_targets": [], "error": str(e)}


async def resolve_and_dismiss_mini_modals(
    serial: Optional[str] = None,
    display_id: Optional[int] = None,
    image_bytes: Optional[bytes] = None,
    caller_node: str = "frame_acquire",
    max_passes: int = 4
) -> Dict[str, Any]:
    """
    Detects any floating mini-modal / pop-up dialogs over the Teams Markdown editor before screen capture,
    fires a real-time detection & diagnostic trace event, invokes a touch/mouse click resolver over each
    mini-modal's 'X' close control, and re-acquires a clean uncontaminated screenshot.
    """
    from services import state
    t0 = time.perf_counter()
    ser = await get_active_adb_serial(serial)
    is_mock = bool(ser and "mock" in str(ser).lower())

    current_snap = image_bytes
    if not current_snap and ser and not is_mock:
        current_snap = await capture_external_screenshot(ser, max_cache_age_s=0.0, bypass_lock=True)

    det = await asyncio.to_thread(detect_mini_modal_popups, current_snap)
    if not det.get("detected"):
        return {
            "detected": False,
            "resolved": True,
            "popups_detected": 0,
            "popups_dismissed": 0,
            "clicks_dispatched": [],
            "actions_taken": [],
            "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
            "snapshot_bytes": current_snap
        }

    initial_popups = det.get("popups", [])
    initial_count = len(initial_popups)
    disp_id = display_id if (display_id and display_id > 0) else (await detect_external_display_id(ser) if ser else 3)
    valid_d = sanitize_input_display_id(disp_id) or (disp_id if (disp_id and disp_id > 0) else 3)
    disp_pfx = f"-d {valid_d} " if (valid_d and valid_d > 0) else ""

    coords_summary = ", ".join([f"X@({p['close_button'][0]},{p['close_button'][1]}) [box={p['bbox']}]" for p in initial_popups])
    det_msg = f"Detected {initial_count} mini-modal pop-up(s) obscuring editor in '{caller_node}': {coords_summary}"
    print(f"[MiniModalResolver] {det_msg}")

    # 1. Fire real-time detection event over WebSocket & record in Diagnostics Trace
    try:
        state.record_diagnostics_trace_event(
            event_type="MINI_MODAL_DETECTED",
            reason=det_msg,
            node_id=caller_node,
            recovery_action=f"Invoking touch/click resolver on X control(s): {[p['close_button'] for p in initial_popups]}"
        )
        await state.ws_manager.broadcast({
            "type": "mini_modal_detected",
            "caller_node": caller_node,
            "display_id": valid_d,
            "count": initial_count,
            "popups": initial_popups,
            "message": det_msg,
            "timestamp": datetime.now().isoformat()
        })
    except Exception:
        pass

    clicks_dispatched: List[Dict[str, Any]] = []
    actions_taken: List[str] = []

    if is_mock or not ser:
        return {
            "detected": True,
            "resolved": False,
            "popups_detected": initial_count,
            "popups_dismissed": 0,
            "clicks_dispatched": [],
            "actions_taken": [det_msg],
            "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
            "snapshot_bytes": current_snap
        }

    # 2. Iteratively click the 'X' close button on each detected mini-modal (top-to-bottom) and re-verify
    remaining_popups = initial_popups
    for pass_idx in range(1, max_passes + 1):
        if not remaining_popups:
            break

        # Click each detected popup's 'X' button from top to bottom so lower popups don't shift before being clicked
        cmd_parts = []
        for p_item in remaining_popups:
            cx, cy = p_item["close_button"]
            if pass_idx == 1:
                cmd_parts.append(f"input {disp_pfx}tap {cx} {cy} >/dev/null 2>&1")
                method_used = "touch_tap"
            else:
                # Fallback: dispatch both mouse click and touch tap on subsequent passes
                cmd_parts.append(f"input mouse {disp_pfx}tap {cx} {cy} >/dev/null 2>&1; input {disp_pfx}tap {cx} {cy} >/dev/null 2>&1")
                method_used = "mouse_and_touch_tap"

            clicks_dispatched.append({
                "pass": pass_idx,
                "popup_index": p_item.get("index", 1),
                "bbox": p_item["bbox"],
                "x": cx,
                "y": cy,
                "method": method_used
            })
            actions_taken.append(
                f"Pass {pass_idx}: Clicked mini-modal #{p_item.get('index', 1)} close 'X' at ({cx}, {cy}) [bbox={p_item['bbox']}]"
            )

        full_cmd = "; sleep 0.10; ".join(cmd_parts)
        await run_adb_shell(full_cmd, ser, timeout=4.0)
        await asyncio.sleep(0.22)

        # Ensure clicking inside the WebView did not pop up the soft keyboard
        await dismiss_keyboard(ser, valid_d)

        # Capture a fresh uncached screenshot to verify all mini-modals are gone
        fresh_snap = await capture_external_screenshot(ser, max_cache_age_s=0.0, bypass_lock=True)
        if fresh_snap and len(fresh_snap) > 2000:
            current_snap = fresh_snap
            _update_frame_cache(ser, "desktop", current_snap)

        re_det = await asyncio.to_thread(detect_mini_modal_popups, current_snap)
        remaining_popups = re_det.get("popups", [])
        if not re_det.get("detected"):
            break

    resolved = len(remaining_popups) == 0
    dismissed_count = max(0, initial_count - len(remaining_popups))
    dur_ms = round((time.perf_counter() - t0) * 1000, 2)

    res_msg = (
        f"Dismissed {dismissed_count}/{initial_count} mini-modal pop-up(s) via 'X' close control in {dur_ms}ms ✔"
        if resolved else
        f"Partially dismissed mini-modals ({len(remaining_popups)} remaining after {max_passes} passes)"
    )
    print(f"[MiniModalResolver] {res_msg}")

    # 3. Broadcast resolution event & record in Diagnostics Trace
    try:
        state.record_diagnostics_trace_event(
            event_type="MINI_MODAL_RESOLVED" if resolved else "MINI_MODAL_WARNING",
            reason=det_msg,
            node_id=caller_node,
            recovery_action=f"{res_msg} • Clicks: {[(c['x'], c['y']) for c in clicks_dispatched]}"
        )
        await state.ws_manager.broadcast({
            "type": "mini_modal_resolved",
            "caller_node": caller_node,
            "display_id": valid_d,
            "resolved": resolved,
            "popups_detected": initial_count,
            "popups_dismissed": dismissed_count,
            "clicks_dispatched": clicks_dispatched,
            "duration_ms": dur_ms,
            "message": res_msg,
            "timestamp": datetime.now().isoformat()
        })
    except Exception:
        pass

    return {
        "detected": True,
        "resolved": resolved,
        "popups_detected": initial_count,
        "popups_dismissed": dismissed_count,
        "remaining_popups": remaining_popups,
        "clicks_dispatched": clicks_dispatched,
        "actions_taken": actions_taken,
        "duration_ms": dur_ms,
        "snapshot_bytes": current_snap
    }



_last_idle_alignment_fp: Dict[str, Tuple[str, float]] = {}


def _fast_alignment_frame_fingerprint(snap_bytes: bytes) -> str:
    """Sub-millisecond 32x18 quantized grayscale fingerprint so unchanged idle screens skip 4-7s RapidOCR scans."""
    try:
        import hashlib as _hl
        arr = np.frombuffer(snap_bytes, dtype=np.uint8)
        im = cv2.imdecode(arr, cv2.IMREAD_GRAYSCALE)
        if im is not None and im.size > 0:
            small = cv2.resize(im, (32, 18), interpolation=cv2.INTER_AREA)
            quant = (small // 16).astype(np.uint8)
            return _hl.blake2b(quant.tobytes(), digest_size=12).hexdigest()
    except Exception:
        pass
    import hashlib as _hl
    return _hl.blake2b(snap_bytes[:16384], digest_size=12).hexdigest()


async def check_and_update_alignment(
    serial: Optional[str] = None,
    use_cached_only: bool = False,
    skip_classifiers: bool = False,
    skip_if_unchanged: bool = False,
) -> Dict[str, Any]:
    from services import state
    active_serial = await get_active_adb_serial(serial)
    if not active_serial:
        state.latest_alignment_status.update({
            "status": "device disconnected",
            "device_connected": False,
            "is_aligned": False,
            "reason": "No active Android device connected via ADB",
            "timestamp": datetime.now().isoformat()
        })
        await state.ws_manager.broadcast({
            "type": "alignment_status", "alignment": state.latest_alignment_status,
            "data": state.latest_alignment_status
        })
        return state.latest_alignment_status
    try:
        cache_key = (active_serial, "desktop")
        cached_d = _frame_cache.get(cache_key, {})
        snap_bytes = None
        max_age = 15.0 if use_cached_only else 1.5
        if cached_d.get("raw_png") and (time.time() - cached_d.get("ts", 0.0) < max_age):
            snap_bytes = cached_d["raw_png"]
        elif not use_cached_only:
            snap_bytes = await capture_external_screenshot(active_serial, bypass_lock=True)

        if snap_bytes:
            # Sync to frame cache so stream generator shares this fresh frame
            if not use_cached_only:
                _update_frame_cache(active_serial, "desktop", snap_bytes)

            # In background idle polling, skip redundant 4-7s RapidOCR + classifier scans when the
            # screen image is perceptually identical (re-verify at most once every 60s).
            if skip_if_unchanged and state.latest_alignment_status.get("timestamp"):
                fp = await asyncio.to_thread(_fast_alignment_frame_fingerprint, snap_bytes)
                now_m = time.monotonic()
                prev_fp, prev_ts = _last_idle_alignment_fp.get(active_serial, ("", 0.0))
                if fp and fp == prev_fp and (now_m - prev_ts) < 60.0:
                    return state.latest_alignment_status
                _last_idle_alignment_fp[active_serial] = (fp, now_m)

            dpi_factor, _ = await fetch_current_display_dpi_factor(active_serial)
            res = await asyncio.to_thread(detect_teams_markdown_alignment, snap_bytes, None, dpi_factor)
            res["device_connected"] = True
            res["timestamp"] = datetime.now().isoformat()
            if not skip_classifiers:
                try:
                    from classifiers.registry import classifier_registry
                    from classifiers.base import ClassifierContext
                    disp_id = await detect_external_display_id(active_serial)
                    classifier_ctx = ClassifierContext(serial=active_serial, display_id=disp_id, image_bytes=snap_bytes, alignment_data=res)
                    await classifier_registry.evaluate_all(classifier_ctx)
                    c_report = classifier_registry.get_status_report()
                    # Telemetry monitor loop is strictly passive/read-only: record classifier report without tactile interference
                    res["classifiers"], res["classifier_issues"] = c_report, c_report.get("issues", [])
                    if c_report.get("has_issues"): state.latest_telemetry["classifier_issues"] = c_report.get("issues", [])
                except Exception as ce: print(f"[check_and_update_alignment] Classifier error: {ce}")

            res = state.sanitize_for_json(res)
            state.latest_alignment_status.clear()
            state.latest_alignment_status.update(res)
            if getattr(state, "capture_loop_running", False):
                if (res.get("first_line_number") or 0) > 0:
                    try: state.latest_telemetry["current_top_line"] = int(res["first_line_number"])
                    except Exception: pass
                if (res.get("last_line_number") or 0) > 0:
                    try: state.latest_telemetry["current_bottom_line"] = int(res["last_line_number"])
                    except Exception: pass
            if not res.get("is_aligned", False) and state.orchestration_state.get("status") == "RUNNING":
                state.orchestration_state.update({"status": "PAUSED", "step_label": "PAUSED: teams markdown not aligned"})
                state.latest_telemetry["status_message"] = f"⚠️ teams markdown not aligned ({res.get('reason')})"

            # Automatically sync multi-part folder view manifest OR switch open bundle part when inside editor
            try:
                if getattr(state, "bundle_detect_running", False):
                    # Bundle Detect owns multipart_bundle_state and SQLite metadata while opening/closing parts;
                    # do not let transient floating-window frames corrupt the bundle manifest mid-scan.
                    mp_sync = state.multipart_bundle_state
                else:
                    import db as _db_mod
                    active_proj_now = await asyncio.to_thread(_db_mod.get_active_project)
                    detected_ref_now = str(
                        res.get("base_prefix")
                        or res.get("folder_name")
                        or res.get("file_name")
                        or ""
                    ).strip()
                    is_suppressed_bundle = bool(
                        detected_ref_now and state.is_bundle_deleted_suppressed(detected_ref_now)
                    )
                    if res.get("is_folder_view") and res.get("predetermined_parts"):
                        if active_proj_now and not is_suppressed_bundle:
                            folder_sync = await asyncio.to_thread(state.sync_folder_view_bundle_manifest, res)
                            mp_sync = folder_sync.get("multipart_state") or state.multipart_bundle_state
                            if folder_sync.get("upgraded_projects"):
                                act_p = await asyncio.to_thread(_db_mod.get_active_project)
                                if act_p:
                                    all_projs = await asyncio.to_thread(_db_mod.get_projects)
                                    await state.ws_manager.broadcast({
                                        "type": "project_updated",
                                        "project": act_p,
                                        "projects": all_projs,
                                    })
                        else:
                            mp_sync = state.multipart_bundle_state
                    else:
                        if res.get("is_multipart") and res.get("part_number") and active_proj_now and not is_suppressed_bundle:
                            await state.auto_switch_project_if_open_part_changed(res)
                        if active_proj_now and not is_suppressed_bundle:
                            mp_sync = await asyncio.to_thread(state.sync_multipart_state_from_alignment)
                        elif active_proj_now:
                            mp_sync = await asyncio.to_thread(state.sync_multipart_state_from_alignment, prefer_active_project=True)
                        else:
                            mp_sync = state.multipart_bundle_state
            except Exception as mp_err:
                print(f"[check_and_update_alignment] Multipart sync note: {mp_err}")
                mp_sync = state.multipart_bundle_state

            await state.ws_manager.broadcast({
                "type": "alignment_status", "alignment": state.latest_alignment_status,
                "data": state.latest_alignment_status, "classifiers": res.get("classifiers", {}),
                "orchestration": state.orchestration_state, "telemetry": state.latest_telemetry,
                "multipart_state": mp_sync,
            })
        elif not use_cached_only:
            # Screenshot failed or stream unavailable: update alignment status to avoid false positive aligned state
            if state.latest_alignment_status.get("is_aligned"):
                state.latest_alignment_status.update({
                    "status": "teams markdown not aligned",
                    "is_aligned": False,
                    "reason": "External display capture failed / stream unavailable",
                    "timestamp": datetime.now().isoformat()
                })
                await state.ws_manager.broadcast({
                    "type": "alignment_status", "alignment": state.latest_alignment_status,
                    "data": state.latest_alignment_status
                })
    except Exception as e: print(f"[check_and_update_alignment] Error: {e}")
    return state.latest_alignment_status

async def alignment_monitor_loop():
    from services import state
    from services.session_manager import session_manager
    loop_tick = 0
    while True:
        try:
            is_capturing = bool(getattr(state, "capture_loop_running", False))
            is_bundle_det = bool(getattr(state, "bundle_detect_running", False))
            any_dag_active = False
            try:
                with session_manager._lock:
                    any_dag_active = any(
                        (not getattr(c, "terminated", False))
                        and (c.is_any_dag_running() or bool(getattr(c, "capture_loop_running", False)))
                        for c in session_manager._sessions.values()
                    )
            except Exception:
                any_dag_active = False
            has_ui_clients = bool(getattr(state.ws_manager, "active", None))

            # Active capture: 2.5s cached check; Idle with UI viewer: 15s (fingerprinted);
            # Unattended idle with 0 WebSocket clients: 25s sleep & skip heavy OCR/classifiers!
            if is_capturing:
                sleep_s = 2.5
            elif any_dag_active or is_bundle_det:
                sleep_s = 6.0
            elif has_ui_clients:
                sleep_s = 15.0
            else:
                sleep_s = 25.0

            await asyncio.sleep(sleep_s)
            loop_tick += 1
            if getattr(state, "headless_mode", False):
                continue
            if not is_capturing and not is_bundle_det and not any_dag_active and not has_ui_clients:
                # Zero connected UI clients and no active pipeline: avoid burning CPU/RAM on overnight RapidOCR
                continue
            serial = await get_active_adb_serial()
            if not serial:
                continue
            if is_capturing:
                # While capture loop is running in visual mode, refresh alignment from cached frame
                # (zero ADB capture contention) immediately if currently unaligned or every 2nd tick (~5s).
                if not state.latest_alignment_status.get("is_aligned") or (loop_tick % 2 == 0):
                    await check_and_update_alignment(serial, use_cached_only=True, skip_classifiers=True)
                continue
            await check_and_update_alignment(
                serial,
                skip_if_unchanged=(not any_dag_active and not is_bundle_det),
            )
        except asyncio.CancelledError:
            break
        except Exception:
            await asyncio.sleep(4.0)

async def get_live_view_metadata(serial: Optional[str] = None, mode: str = "desktop") -> Dict[str, Any]:
    from services import state
    active_ser = await get_active_adb_serial(serial)
    devs = (await list_adb_devices()).get("devices", [])
    matched = next((d for d in devs if d["serial"] == active_ser), None) if active_ser else None
    model_name = matched.get("model", current_device_model) if matched else current_device_model

    disp_id, disp_name, resolution, fps, state_str = None, "External Display (HDMI)" if mode == "desktop" else "Built-in Screen", "1920x1080" if mode == "desktop" else "1080x2400", 60.0, "ON"
    if active_ser:
        try:
            disp_map = await detect_surfaceflinger_displays(active_ser)
            disp_id = disp_map.get(mode) or disp_map.get("desktop")
            res_d = await run_adb_shell("dumpsys display | grep -E 'DisplayDeviceInfo.*HDMI|DisplayDeviceInfo.*Display 4|DisplayDeviceInfo.*MB16'", active_ser)
            if res_d.get("status") == "ok" and res_d.get("stdout"):
                out = res_d["stdout"]
                if m_res := re.search(r'(\d+)\s*x\s*(\d+)', out): resolution = f"{m_res.group(1)}x{m_res.group(2)}"
                if m_fps := re.search(r'renderFrameRate\s+([\d\.]+)|fps=([\d\.]+)', out): fps = float(m_fps.group(1) or m_fps.group(2))
                if m_name := re.search(r'name=([^,]+)|displayName="([^"]+)"', out): disp_name = m_name.group(1) or m_name.group(2)
        except Exception: pass

    running_processes, focused_app, focused_window, ime_vis, hard_suppressed = [], "", "", False, True
    if active_ser:
        try:
            res_w = await run_adb_shell("dumpsys window | grep -E 'mCurrentFocus|mFocusedApp'", active_ser)
            if res_w.get("status") == "ok" and res_w.get("stdout"):
                for line in res_w["stdout"].splitlines():
                    if "mFocusedApp" in line and not focused_app: focused_app = line.strip()
                    elif "mCurrentFocus" in line and not focused_window: focused_window = line.strip()

            res_p = await run_adb_shell("ps -A -o USER,PID,PPID,VSZ,RSS,NAME", active_ser)
            if res_p.get("status") == "ok" and res_p.get("stdout"):
                for line in res_p["stdout"].splitlines():
                    if any(k in line for k in ["com.microsoft.teams", "com.rehydrate.app"]):
                        parts = line.split()
                        if len(parts) >= 6:
                            p_name = parts[5]
                            p_rss = int(parts[4]) if parts[4].isdigit() else 0
                            act = ""
                            if "teams" in p_name and "com.microsoft.teams/" in focused_app:
                                if m_act := re.search(r'com\.microsoft\.teams/([^\s}]+)', focused_app): act = m_act.group(1).split(".")[-1]
                            running_processes.append({
                                "name": p_name, "label": "Microsoft Teams (Markdown Viewer)" if "teams" in p_name else "Rehydrate Engine",
                                "pid": parts[1], "ppid": parts[2], "user": parts[0], "rss_kb": p_rss, "rss_mb": round(p_rss / 1024.0, 1),
                                "activity": act or ("FilePreviewActivity" if "teams" in p_name else "DesktopPaginationService"),
                                "is_focused": p_name in focused_app or p_name in focused_window
                            })
            ime_vis = await is_ime_visible(active_ser)
            chk_supp = await run_adb_shell("settings get secure show_ime_with_hard_keyboard", active_ser)
            hard_suppressed = (chk_supp.get("stdout", "").strip() == "0")
        except Exception as pe: print(f"Error fetching process attributes: {pe}")

    align = state.latest_alignment_status or {}
    first_ln = align.get("first_line_number", 0) or state.latest_telemetry.get("current_top_line", 0)
    last_ln = align.get("last_line_number", 0) or state.latest_telemetry.get("current_bottom_line", 0)
    vis_count = (last_ln - first_ln + 1) if (last_ln > 0 and first_ln > 0 and last_ln >= first_ln) else 0

    return {
        "timestamp": datetime.now().isoformat(), "live_mode": mode,
        "device": {"serial": active_ser, "model": model_name.replace("_", " "), "target_serial": target_adb_serial, "connected": bool(active_ser)},
        "display": {"name": disp_name, "display_id": str(disp_id) if disp_id else "4", "mode": mode, "resolution": resolution, "fps": fps, "state": state_str},
        "processes": {"focused_app": focused_app, "focused_window": focused_window, "running_processes": running_processes,
                      "keyboard_status": {"ime_visible": ime_vis, "hard_keyboard_suppressed": hard_suppressed}},
        "gutter_stats": {
            "first_line_number": first_ln, "last_line_number": last_ln, "visible_lines": vis_count,
            "alignment_status": align.get("status", "teams markdown aligned" if align.get("is_aligned") else "pending"),
            "is_aligned": align.get("is_aligned", False), "file_name": align.get("file_name", "Matrix_main_26-09-17-8-19am.md"),
            "dark_mode": align.get("boxes", {}).get("dark_mode", {}).get("passed", True),
            "edit_mode": align.get("boxes", {}).get("edit_mode", {}).get("passed", True),
            "line_range": f"{first_ln} - {last_ln}" if (first_ln > 0 and last_ln > 0) else "Gutter detecting...",
            "boxes": {"first_line": align.get("boxes", {}).get("first_line"), "last_line": align.get("boxes", {}).get("last_line")}
        }
    }
