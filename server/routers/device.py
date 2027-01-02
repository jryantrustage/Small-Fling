from fastapi import APIRouter, HTTPException, Query, Response, Request
from fastapi.responses import StreamingResponse
from typing import Optional, Dict, Any
from pathlib import Path
import json
import time

import config
import db
from models import (
    DeviceSelectRequest, DeviceFallbackPolicyRequest, AdbCommandRequest,
    DeviceProfileRequest, ApplyCharacteristicsRequest
)
from services import adb_service as adb
from services import state as state_mod
from services.state import ws_manager

router = APIRouter(tags=["device"])

@router.get("/api/device")
@router.get("/api/device/info")
async def get_device_info():
    return await adb.get_device_info()

@router.get("/api/device/profiles")
async def get_device_profiles_endpoint():
    profs = db.get_device_profiles()
    if not profs:
        profs = list(adb.DEVICE_PROFILES.values())
    return {"status": "success", "profiles": profs}

@router.post("/api/device/profiles")
async def upsert_device_profile_endpoint(req: DeviceProfileRequest):
    data = req.dict()
    saved = db.upsert_device_profile(data)
    await ws_manager.broadcast({"type": "device_profile_updated", "profile": saved})
    return {"status": "success", "profile": saved}

@router.delete("/api/device/profiles/{profile_id}")
async def delete_device_profile_endpoint(profile_id: str):
    ok = db.delete_device_profile(profile_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Profile not found")
    await ws_manager.broadcast({"type": "device_profile_deleted", "profile_id": profile_id})
    return {"status": "success", "deleted": True}

@router.get("/api/device/extract-specs")
async def extract_device_specs_endpoint(serial: Optional[str] = None):
    specs = await adb.extract_device_hardware_specs(serial)
    return {"status": "ok", "specs": specs}

@router.post("/api/device/apply-characteristics")
async def apply_device_characteristics_endpoint(req: ApplyCharacteristicsRequest):
    res = await adb.enforce_device_characteristics(
        serial=req.serial,
        target_dpi=req.target_dpi,
        display_id=req.display_id,
        width=req.display_width,
        height=req.display_height,
        device_model=req.device_model,
        lines_per_page=req.lines_per_page,
        step_size=req.step_size,
        scroll_padding_lines=req.scroll_padding_lines,
        arrow_count_init=req.arrow_count_init,
        arrow_count_step=req.arrow_count_step,
        hid_config=req.hid_config
    )
    info = await adb.get_device_info()
    await ws_manager.broadcast({"type": "device_selected", "data": info, "device_info": info, "orchestration": state_mod.orchestration_state, "telemetry": state_mod.latest_telemetry})
    return res

@router.post("/api/device/select")
async def select_device_api(req: DeviceSelectRequest):
    if req.disable_device_fallback is not None:
        adb.disable_device_fallback = bool(req.disable_device_fallback)
    if req.disabled_devices is not None:
        adb.disabled_devices = [str(x).lower() for x in req.disabled_devices if str(x).lower() in ("pixel_8", "pixel_10")]

    if req.device_model:
        dev = req.device_model.lower().strip()
        if "8" in dev:
            adb.current_device_model = "pixel_8"
            if "pixel_8" in adb.disabled_devices:
                adb.disabled_devices.remove("pixel_8")
        elif "10" in dev:
            adb.current_device_model = "pixel_10"
            if "pixel_10" in adb.disabled_devices:
                adb.disabled_devices.remove("pixel_10")

    # Reset active serial cache so new selection immediately activates
    adb._active_serial_cache = None
    adb._active_serial_cache_ts = 0.0
    adb.invalidate_device_info_cache()
    adb.save_device_dedication_settings()

    devs_res = await adb.list_adb_devices()
    connected_devs = devs_res.get("devices", [])

    keys = ["pixel_10", "mustang", "frankel", "63100", "192.168.86.81"] if adb.current_device_model == "pixel_10" else ["pixel_8", "husky", "shiba", "39101", "192.168.86.85"]
    other_keys = ["pixel_8", "husky", "shiba", "39101", "192.168.86.85"] if adb.current_device_model == "pixel_10" else ["pixel_10", "mustang", "frankel", "63100", "192.168.86.81"]

    matched = None
    # 1. If explicit serial provided and matches an active device (excluding opposite model when fallback disabled)
    if req.serial and req.serial.strip():
        ser_in = req.serial.strip()
        for d in connected_devs:
            m_str = (d["serial"] + " " + d.get("model", "") + " " + d.get("raw", "")).lower()
            if adb.disable_device_fallback and any(ok in m_str for ok in other_keys):
                continue
            if d["serial"] == ser_in or ser_in in d["serial"]:
                matched = d
                break
        if not matched and ":" in ser_in:
            ip_pref = ser_in.split(":")[0]
            for d in connected_devs:
                m_str = (d["serial"] + " " + d.get("model", "") + " " + d.get("raw", "")).lower()
                if adb.disable_device_fallback and any(ok in m_str for ok in other_keys):
                    continue
                if d["serial"].startswith(ip_pref):
                    matched = d
                    break

    # 2. If no match yet, find connected device matching selected model
    if not matched:
        matched = next((d for d in connected_devs if any(k in (d.get("serial", "") + " " + d.get("model", "") + " " + d.get("displayName", "") + " " + d.get("raw", "")).lower() for k in keys)), None)

    # 3. If still not matched, attempt wireless auto-connect for this model
    if not matched:
        adb.target_adb_serial = req.serial.strip() if (req.serial and req.serial.strip()) else None
        ser_for_model = await adb.connect_device_for_model(adb.current_device_model)
        if ser_for_model:
            adb.target_adb_serial = ser_for_model

    if matched:
        adb.target_adb_serial = matched["serial"]
        if not adb.disable_device_fallback:
            m = (matched.get("model", "") + " " + matched.get("raw", "")).lower()
            if any(k in m for k in ["pixel_8", "husky", "shiba"]):
                adb.current_device_model = "pixel_8"
            elif any(k in m for k in ["pixel_10", "mustang", "frankel"]):
                adb.current_device_model = "pixel_10"

    active_ser = await adb.get_active_adb_serial(adb.target_adb_serial if matched else None, force_refresh=True)
    if active_ser:
        adb.target_adb_serial = active_ser
        adb._active_serial_cache = active_ser
        adb._active_serial_cache_ts = time.time()
        try:
            from services import state
            state.active_device_serial = active_ser
        except Exception:
            pass
        try:
            cache_file = Path(__file__).resolve().parent.parent.parent / "scripts" / ".devices_cache.json"
            cdata = {}
            if cache_file.exists():
                try: cdata = json.loads(cache_file.read_text())
                except Exception: pass
            cdata["last_address"] = active_ser
            cdata["selected_device_model"] = adb.current_device_model
            cdata["disable_device_fallback"] = bool(adb.disable_device_fallback)
            cdata["disabled_devices"] = list(adb.disabled_devices)
            if adb.current_device_model == "pixel_10": cdata["pixel_10_address"] = active_ser
            elif adb.current_device_model == "pixel_8": cdata["pixel_8_address"] = active_ser
            cache_file.write_text(json.dumps(cdata, indent=2))
        except Exception: pass
    else:
        adb.save_device_dedication_settings()

    profile = adb.DEVICE_PROFILES[adb.current_device_model]
    lpp = profile["lines_per_page"]
    state_mod.orchestration_state["device_model"] = adb.current_device_model
    state_mod.orchestration_state["lines_per_page"] = lpp
    if state_mod.orchestration_state.get("page", 1) <= 1 and (state_mod.orchestration_state.get("active_step") == "START_READY" or state_mod.orchestration_state.get("status") == "IDLE"):
        state_mod.orchestration_state["bottom_line"] = lpp
        state_mod.orchestration_state["next_target_top"] = lpp + 1
    try:
        from services.session_manager import get_current_session_id, session_manager
        session_manager.update_session(
            get_current_session_id(),
            device_model=adb.current_device_model,
            device_serial=active_ser or "",
        )
    except Exception:
        pass
        
    info = await get_device_info()
    if active_ser:
        await adb.ensure_adb_keyboard_closed(adb.target_adb_serial)
        await adb.calibrate_display_dpi(adb.target_adb_serial)
        asyncio.create_task(adb.check_and_update_alignment(adb.target_adb_serial))

    state_mod.latest_telemetry["status_message"] = f"Dedicated to {info.get('active_model')} ({'ONLINE ✔' if active_ser else 'Awaiting Connection'})"
    await ws_manager.broadcast({"type": "device_selected", "data": info, "device_info": info, "orchestration": state_mod.orchestration_state, "telemetry": state_mod.latest_telemetry})
    res_dict = dict(info)
    res_dict["device_info"] = info
    return res_dict


@router.post("/api/device/fallback-policy")
async def update_device_fallback_policy_api(req: DeviceFallbackPolicyRequest):
    if req.disable_device_fallback is not None:
        adb.disable_device_fallback = bool(req.disable_device_fallback)
    if req.disabled_devices is not None:
        adb.disabled_devices = [str(x).lower() for x in req.disabled_devices if str(x).lower() in ("pixel_8", "pixel_10")]
    if req.toggle_device_disabled:
        dev_key = req.toggle_device_disabled.lower().strip()
        if "8" in dev_key:
            dev_key = "pixel_8"
        elif "10" in dev_key:
            dev_key = "pixel_10"
        if dev_key in ("pixel_8", "pixel_10"):
            should_disable = req.disabled if req.disabled is not None else (dev_key not in adb.disabled_devices)
            if should_disable:
                if dev_key not in adb.disabled_devices:
                    adb.disabled_devices.append(dev_key)
                # If the user disabled the currently selected device, switch selection to the other device
                if adb.current_device_model == dev_key:
                    other_dev = "pixel_8" if dev_key == "pixel_10" else "pixel_10"
                    if other_dev not in adb.disabled_devices:
                        adb.current_device_model = other_dev
            else:
                if dev_key in adb.disabled_devices:
                    adb.disabled_devices.remove(dev_key)

    adb._active_serial_cache = None
    adb._active_serial_cache_ts = 0.0
    adb.invalidate_device_info_cache()
    adb.save_device_dedication_settings()

    info = await get_device_info()
    await ws_manager.broadcast({"type": "device_selected", "data": info, "device_info": info, "orchestration": state_mod.orchestration_state, "telemetry": state_mod.latest_telemetry})
    return {"status": "success", "device_info": info, **info}

@router.get("/api/adb/devices")
async def get_adb_devices():
    return await adb.list_adb_devices()

import asyncio

@router.get("/api/device/screen")
async def device_screen_endpoint(
    mode: str = "desktop",
    serial: Optional[str] = None,
    format: str = Query("jpeg"),
    quality: int = Query(80, ge=30, le=100),
    max_dim: int = Query(1280, ge=480, le=3840)
):
    ser = await adb.get_active_adb_serial(serial)
    if format.lower() == "png":
        png_bytes = await adb.capture_display_screenshot(target_display=mode, serial=ser, bypass_lock=True)
        if not png_bytes:
            raise HTTPException(status_code=503, detail="Failed to capture screen PNG")
        return Response(content=png_bytes, media_type="image/png", headers={"Cache-Control": "no-store, must-revalidate"})

    jpg = await adb.capture_screen(mode=mode, serial=serial, quality=quality, max_dim=max_dim)
    if not jpg:
        raise HTTPException(status_code=503, detail="Failed to capture screen")
    return Response(content=jpg, media_type="image/jpeg", headers={"Cache-Control": "no-store, must-revalidate"})

@router.get("/api/device/stream")
async def device_stream_endpoint(mode: str = "desktop", serial: Optional[str] = None, fps: float = Query(2.0, ge=0.5, le=5.0), quality: int = Query(75, ge=30, le=95), max_dim: int = Query(960, ge=480, le=1920)):
    return StreamingResponse(
        adb.mjpeg_stream_generator(mode=mode, serial=serial, fps=fps, quality=quality, max_dim=max_dim),
        media_type="multipart/x-mixed-replace; boundary=frame",
        headers={
            "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
            "Pragma": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )

@router.get("/api/device/live-meta")
async def get_device_live_meta_endpoint(mode: str = "desktop", serial: Optional[str] = None):
    return await adb.get_live_view_metadata(serial=serial, mode=mode)

@router.get("/api/device/capture-source")
async def get_device_capture_source_endpoint(serial: Optional[str] = None):
    ser = await adb.get_active_adb_serial(serial)
    disp_map = await adb.detect_surfaceflinger_displays(ser) if ser else {}
    has_ext = bool(disp_map.get("desktop"))
    return {
        "status": "ok",
        "has_external_display": has_ext,
        "adb_connected": bool(ser),
        "adb_serial": ser,
        "displays": disp_map,
        "preferred_source": "adb",
        "display_awake_policies": {
            "active": True,
            "stay_on_while_plugged_in": 7,
            "screen_off_timeout_ms": 2147483647
        }
    }

@router.post("/api/device/prevent-sleep")
async def prevent_sleep_endpoint(serial: Optional[str] = None):
    ser = await adb.get_active_adb_serial(serial)
    if not ser:
        return {"status": "error", "message": "No ADB device connected"}
    await adb.configure_display_awake_policies(ser)
    await adb.pulse_display_awake_heartbeat(ser)
    return {"status": "ok", "message": "Display awake policies enforced and pulse sent"}



@router.post("/api/device/close-keyboard")
async def close_keyboard_endpoint(serial: Optional[str] = None):
    closed = await adb.ensure_adb_keyboard_closed(serial)
    return {"status": "ok", "keyboard_closed": closed}

@router.get("/api/device/desktop-mode")
async def get_device_desktop_mode_endpoint(serial: Optional[str] = None):
    from services import state
    return {
        "status": "ok",
        "desktop_mode_enabled": getattr(state, "desktop_mode_enabled", True),
        "desktop_keyboard_prohibited": getattr(state, "desktop_keyboard_prohibited", True)
    }

@router.post("/api/device/desktop-mode")
@router.post("/api/device/desktop-mode/toggle")
async def toggle_device_desktop_mode_endpoint(req: Optional[Dict[str, Any]] = None):
    req = req or {}
    from services import kiosk_service
    enable = req.get("enabled", True)
    ser = req.get("serial")
    return await kiosk_service.toggle_desktop_mode(enable=enable, serial=ser)

@router.get("/api/device/keyboard/prohibit")
@router.get("/api/device/keyboard-prohibit")
async def get_device_keyboard_prohibit_endpoint(serial: Optional[str] = None):
    from services import state
    return {
        "status": "ok",
        "prohibited": getattr(state, "desktop_keyboard_prohibited", True)
    }

@router.post("/api/device/keyboard/prohibit")
@router.post("/api/device/keyboard-prohibit")
async def set_device_keyboard_prohibit_endpoint(req: Optional[Dict[str, Any]] = None):
    req = req or {}
    from services import kiosk_service
    prohibit = req.get("prohibit", True)
    ser = req.get("serial")
    return await kiosk_service.set_desktop_keyboard_prohibition(prohibit=prohibit, serial=ser)

@router.post("/api/device/autofix-viewport")
@router.post("/api/device/alignment/fix-viewport")
async def autofix_viewport_endpoint(req: Optional[Dict[str, Any]] = None):
    req = req or {}
    ser = await adb.get_active_adb_serial(req.get("serial"))
    disp_id = req.get("display_id")
    res = await adb.auto_fix_viewport(ser, disp_id)
    return res

@router.post("/api/device/key/{key_name}")
async def send_device_key_endpoint(key_name: str, req: Optional[Dict[str, Any]] = None):
    req = req or {}
    ser = await adb.get_active_adb_serial(req.get("serial"))
    disp_id = await adb.detect_external_display_id(ser)
    kn = key_name.lower().replace("-", "_").replace(" ", "_")
    target_d = disp_id or 3
    disp_w, disp_h = await adb.get_display_dimensions(ser, target_d)
    focus_x = min(disp_w // 3, 500) if disp_w > 0 else 500
    focus_y = min(disp_h // 2, 500) if disp_h > 0 else 500
    if "end" in kn:
        await adb.run_adb_shell(f"input -d {target_d} tap {focus_x} {focus_y} >/dev/null 2>&1", ser)
        await asyncio.sleep(0.08)
        await adb.dismiss_keyboard(ser, target_d)
        await asyncio.sleep(0.08)
        await adb.send_hid_keycombination(113, 123, ser)
    elif "home" in kn:
        await adb.run_adb_shell(f"input -d {target_d} tap {focus_x} {focus_y} >/dev/null 2>&1", ser)
        await asyncio.sleep(0.08)
        await adb.dismiss_keyboard(ser, target_d)
        await asyncio.sleep(0.08)
        await adb.send_hid_keycombination(113, 122, ser)
        await asyncio.sleep(0.2)
        await adb.dismiss_keyboard(ser, target_d)
    await adb.auto_fix_viewport(ser, disp_id)
    return {"status": "ok", "key": key_name}

@router.get("/api/device/keyboard-status")
async def get_keyboard_status(serial: Optional[str] = None):
    ser = await adb.get_active_adb_serial(serial)
    if not ser:
        return {"connected": False, "visible": False, "hard_keyboard_suppression": False}
    vis = await adb.is_ime_visible(ser)
    setting_chk = await adb.run_adb_shell("settings get secure show_ime_with_hard_keyboard", ser)
    suppressed = (setting_chk.get("stdout", "").strip() == "0")
    return {
        "connected": True,
        "serial": ser,
        "visible": vis,
        "hard_keyboard_suppression": suppressed
    }

@router.get("/api/device/fullscreen-status")
async def get_fullscreen_status(serial: Optional[str] = None, display_id: Optional[int] = None):
    ser = await adb.get_active_adb_serial(serial)
    if not ser:
        return {"connected": False, "is_fullscreen": False, "mode": "unknown", "reason": "No active device connected via ADB"}
    status = await adb.is_editor_full_screen(ser, display_id)
    return {
        "connected": True,
        "serial": ser,
        **status
    }

@router.get("/api/device/mdns-discovery")
async def get_mdns_discovery_endpoint():
    """Returns live mDNS Wireless Debugging Connect (_adb-tls-connect._tcp) and Pairing (_adb-tls-pairing._tcp) addresses."""
    info = await adb.discover_mdns_wireless_adb(force_refresh=True)
    return {"status": "ok", **info}


@router.post("/api/adb/connect")
@router.post("/api/device/connect-ip")
async def adb_connect(req: Request):
    from fastapi.responses import JSONResponse
    data = await req.json()
    addr = (data.get("address") or data.get("ip") or "").strip()
    dev_model = (data.get("device_model") or data.get("model") or adb.current_device_model or "pixel_8").lower()
    target_model = "pixel_10" if "10" in dev_model else "pixel_8"
    dev_label = "Pixel 10" if target_model == "pixel_10" else "Pixel 8"

    mdns_info = await adb.discover_mdns_wireless_adb(force_refresh=True)
    live_connect_addr = (
        mdns_info.get("pixel_10_connect_address")
        if target_model == "pixel_10"
        else mdns_info.get("pixel_8_connect_address")
    )
    live_pair_addr = (
        mdns_info.get("pixel_10_pairing_address")
        if target_model == "pixel_10"
        else mdns_info.get("pixel_8_pairing_address")
    )

    if not addr and live_connect_addr:
        addr = live_connect_addr
    if not addr:
        raise HTTPException(status_code=400, detail="Missing IP address/port")

    # Build candidate connect addresses: if user passed a stale port or :5555, also try live mDNS _adb-tls-connect._tcp port
    candidates = []
    if addr.endswith(":5555") and live_connect_addr:
        candidates.append(live_connect_addr)
        candidates.append(addr)
    else:
        candidates.append(addr)
        if live_connect_addr and live_connect_addr not in candidates:
            candidates.append(live_connect_addr)

    used_addr = candidates[0]
    out = ""
    is_success = False

    for cand in candidates:
        used_addr = cand
        p = await asyncio.to_thread(adb._exec_adb_sync, ["connect", cand], 6.0)
        out = ((p.stdout or "") + ("\n" + p.stderr if p.stderr else "")).strip()
        out_low = out.lower()
        cmd_ok = (
            ("connected to" in out_low or "already connected" in out_low)
            and "failed" not in out_low
            and "cannot" not in out_low
            and "refused" not in out_low
            and "unable" not in out_low
        )
        if cmd_ok:
            # Verify the device is genuinely online in `adb devices -l`
            devs_res = await adb.list_adb_devices()
            online_devs = [d for d in devs_res.get("devices", []) if d.get("status") == "device"]
            keys = ["pixel_10", "mustang", "frankel", "63100", "192.168.86.81"] if target_model == "pixel_10" else ["pixel_8", "husky", "shiba", "39101", "192.168.86.85"]
            matched_online = next(
                (d for d in online_devs if d.get("serial") == cand or any(k in (d.get("serial", "") + " " + d.get("model", "") + " " + d.get("raw", "")).lower() for k in keys)),
                None,
            )
            if matched_online:
                is_success = True
                used_addr = matched_online.get("serial") or cand
                break

    if is_success:
        try:
            cache_file = Path(__file__).resolve().parent.parent.parent / "scripts" / ".devices_cache.json"
            cdata = {}
            if cache_file.exists():
                try:
                    cdata = json.loads(cache_file.read_text())
                except Exception:
                    pass
            cdata["last_address"] = used_addr
            if target_model == "pixel_8":
                cdata["pixel_8_address"] = used_addr
                adb.current_device_model = "pixel_8"
            else:
                cdata["pixel_10_address"] = used_addr
                adb.current_device_model = "pixel_10"
            cache_file.write_text(json.dumps(cdata, indent=2))
        except Exception:
            pass

        adb.target_adb_serial = used_addr
        adb._active_serial_cache = used_addr
        adb._active_serial_cache_ts = time.time()
        info = await adb.get_device_info()
        return {
            "status": "ok",
            "connected": True,
            "address": used_addr,
            "output": out,
            "device_info": info,
        }

    needs_pairing = bool(live_connect_addr and ("failed to connect" in out.lower() or "certificate" in out.lower()))
    if needs_pairing:
        detail_msg = (
            f"{dev_label} Wireless Debugging is online at {live_connect_addr}, "
            f"but rejected the connection (requires Wireless Pairing). Switch to 'Pair New' to pair."
        )
    elif live_connect_addr and live_connect_addr != addr:
        detail_msg = f"Could not connect to {addr}. Live {dev_label} port detected at {live_connect_addr} ({out or 'connection failed'})."
    else:
        detail_msg = f"Failed to connect to {used_addr}: {out or 'Device unreachable or Wireless Debugging is off.'}"

    return JSONResponse(
        status_code=400,
        content={
            "status": "error",
            "connected": False,
            "needs_pairing": needs_pairing,
            "address": used_addr,
            "detected_connect_address": live_connect_addr,
            "detected_pairing_address": live_pair_addr,
            "detail": detail_msg,
            "output": out,
        },
    )


@router.post("/api/adb/pair")
@router.post("/api/device/pair-ip")
async def adb_pair(req: Request):
    from fastapi.responses import JSONResponse
    data = await req.json()
    addr = (data.get("address") or data.get("ip") or "").strip()
    code = (data.get("code") or "").strip()
    dev_model = (data.get("device_model") or data.get("model") or adb.current_device_model or "pixel_8").lower()
    target_model = "pixel_10" if "10" in dev_model else "pixel_8"
    dev_label = "Pixel 10" if target_model == "pixel_10" else "Pixel 8"

    if not code:
        raise HTTPException(status_code=400, detail="Missing 6-digit pairing code")

    mdns_info = await adb.discover_mdns_wireless_adb(force_refresh=True)
    live_pair_addr = (
        mdns_info.get("pixel_10_pairing_address")
        if target_model == "pixel_10"
        else mdns_info.get("pixel_8_pairing_address")
    )
    live_connect_addr = (
        mdns_info.get("pixel_10_connect_address")
        if target_model == "pixel_10"
        else mdns_info.get("pixel_8_connect_address")
    )

    # Build candidate pairing addresses:
    # If the user entered the Connect port by mistake or an older pairing port, also try the live mDNS _adb-tls-pairing._tcp port!
    pair_candidates = []
    if addr and addr != live_connect_addr:
        pair_candidates.append(addr)
    if live_pair_addr and live_pair_addr not in pair_candidates:
        pair_candidates.append(live_pair_addr)
    if addr and addr not in pair_candidates:
        pair_candidates.append(addr)

    if not pair_candidates:
        return JSONResponse(
            status_code=400,
            content={
                "status": "error",
                "paired": False,
                "connected": False,
                "detected_pairing_address": None,
                "detected_connect_address": live_connect_addr,
                "detail": f"No pairing address provided and no active pairing dialog detected on {dev_label}. Open 'Pair device with pairing code' on the phone first.",
                "output": "No pairing address available",
            },
        )

    used_pair_addr = pair_candidates[0]
    out = ""
    is_paired = False

    for cand in pair_candidates:
        used_pair_addr = cand
        p = await asyncio.to_thread(adb._exec_adb_sync, ["pair", cand, code], 10.0)
        out = ((p.stdout or "") + ("\n" + p.stderr if p.stderr else "")).strip()
        out_low = out.lower()
        if (
            p.returncode == 0
            and "successfully paired" in out_low
            and "failed" not in out_low
            and "error" not in out_low
            and "wrong password" not in out_low
            and "unable" not in out_low
        ):
            is_paired = True
            break

    if is_paired:
        # Refresh mDNS to get the live _adb-tls-connect._tcp port (NEVER use :5555 or the temporary pairing port!)
        await asyncio.sleep(0.35)
        mdns_after = await adb.discover_mdns_wireless_adb(force_refresh=True)
        connect_addr = (
            (mdns_after.get("pixel_10_connect_address") if target_model == "pixel_10" else mdns_after.get("pixel_8_connect_address"))
            or live_connect_addr
        )
        is_connected = False
        conn_out = ""

        if connect_addr:
            cp = await asyncio.to_thread(adb._exec_adb_sync, ["connect", connect_addr], 6.0)
            conn_out = ((cp.stdout or "") + ("\n" + cp.stderr if cp.stderr else "")).strip()
            conn_low = conn_out.lower()
            if ("connected to" in conn_low or "already connected" in conn_low) and "failed" not in conn_low:
                devs_res = await adb.list_adb_devices()
                online_devs = [d for d in devs_res.get("devices", []) if d.get("status") == "device"]
                keys = ["pixel_10", "mustang", "frankel", "63100", "192.168.86.81"] if target_model == "pixel_10" else ["pixel_8", "husky", "shiba", "39101", "192.168.86.85"]
                matched_online = next(
                    (d for d in online_devs if d.get("serial") == connect_addr or any(k in (d.get("serial", "") + " " + d.get("model", "") + " " + d.get("raw", "")).lower() for k in keys)),
                    None,
                )
                if matched_online:
                    is_connected = True
                    connect_addr = matched_online.get("serial") or connect_addr

        # Save the real connect_addr (never the temporary pairing port!) to .devices_cache.json
        if connect_addr:
            try:
                cache_file = Path(__file__).resolve().parent.parent.parent / "scripts" / ".devices_cache.json"
                cdata = {}
                if cache_file.exists():
                    try:
                        cdata = json.loads(cache_file.read_text())
                    except Exception:
                        pass
                cdata["last_address"] = connect_addr
                if target_model == "pixel_8":
                    cdata["pixel_8_address"] = connect_addr
                    adb.current_device_model = "pixel_8"
                else:
                    cdata["pixel_10_address"] = connect_addr
                    adb.current_device_model = "pixel_10"
                cache_file.write_text(json.dumps(cdata, indent=2))
            except Exception:
                pass

        if is_connected and connect_addr:
            adb.target_adb_serial = connect_addr
            adb._active_serial_cache = connect_addr
            adb._active_serial_cache_ts = time.time()

        info = await adb.get_device_info()
        return {
            "status": "ok",
            "paired": True,
            "connected": is_connected,
            "pair_address": used_pair_addr,
            "connect_address": connect_addr,
            "output": out,
            "connect_output": conn_out,
            "device_info": info,
        }

    # Pairing FAILED: build a crystal-clear diagnostic message
    out_low = out.lower()
    if "wrong password" in out_low or "connection was dropped" in out_low:
        if live_pair_addr and addr and live_pair_addr != addr and used_pair_addr != live_pair_addr:
            detail_msg = (
                f"Pairing failed on {addr}: {dev_label}'s active pairing popup is on {live_pair_addr}. "
                f"Use {live_pair_addr} and enter the current 6-digit code shown on the phone."
            )
        else:
            detail_msg = (
                f"Pairing rejected by {dev_label} ({used_pair_addr}): wrong 6-digit pairing code, "
                f"or the pairing popup on the phone closed/regenerated."
            )
    elif addr == live_connect_addr and live_connect_addr:
        detail_msg = (
            f"{addr} is the main Wireless Debugging port, not the Pairing port. "
            + (
                f"Detected active Pairing port at {live_pair_addr} — please verify the 6-digit code on the phone."
                if live_pair_addr
                else f"On {dev_label}, tap 'Pair device with pairing code' to open the pairing port."
            )
        )
    elif not live_pair_addr and ("cannot connect" in out_low or "refused" in out_low or "unable" in out_low or "protocol fault" in out_low):
        detail_msg = (
            f"Could not reach pairing service at {used_pair_addr}. No active pairing popup detected on {dev_label} — "
            f"tap 'Pair device with pairing code' on the phone and keep the popup open."
        )
    elif live_pair_addr and live_pair_addr != addr:
        detail_msg = (
            f"Port {addr} is no longer active. {dev_label} pairing dialog is currently open at {live_pair_addr} — "
            f"updated to {live_pair_addr}; confirm the 6-digit code on the phone and click Pair Device."
        )
    else:
        detail_msg = f"Pairing failed on {used_pair_addr}: {out or 'No response from device pairing service.'}"

    return JSONResponse(
        status_code=400,
        content={
            "status": "error",
            "paired": False,
            "connected": False,
            "pair_address": used_pair_addr,
            "detected_pairing_address": live_pair_addr,
            "detected_connect_address": live_connect_addr,
            "detail": detail_msg,
            "output": out,
        },
    )

@router.post("/api/device/save-address")
async def save_device_address(req: Request):
    data = await req.json()
    model = (data.get("model") or data.get("device_model") or "").lower()
    addr = (data.get("address") or data.get("ip") or "").strip()
    cache_file = Path(__file__).resolve().parent.parent.parent / "scripts" / ".devices_cache.json"
    cdata = {}
    if cache_file.exists():
        try: cdata = json.loads(cache_file.read_text())
        except Exception: pass
    if "8" in model:
        cdata["pixel_8_address"] = addr
    elif "10" in model:
        cdata["pixel_10_address"] = addr
    if addr:
        cdata["last_address"] = addr
    cache_file.write_text(json.dumps(cdata, indent=2))
    info = await adb.get_device_info()
    return {"status": "ok", "cached_addresses": cdata, "device_info": info}

@router.post("/api/adb/command")
async def adb_command(req: AdbCommandRequest):
    res = await adb.run_adb_shell(req.command, req.serial)
    return res

@router.post("/api/device/stay-awake")
@router.post("/api/device/unlock")
async def device_unlock_and_awake_endpoint(req: Request):
    data = {}
    try: data = await req.json()
    except Exception: pass
    phone_pin = data.get("phone_pin") or getattr(config, "PHONE_UNLOCK_PIN", "1213") or "1213"
    serial = data.get("serial")
    unlock_phone = bool(data.get("unlock_phone", True))
    handle_teams_pin = bool(data.get("handle_teams_pin", True))
    res = await adb.configure_display_awake_policies(
        serial,
        pin=phone_pin,
        unlock_phone=unlock_phone,
        handle_teams_pin=handle_teams_pin,
    )
    return {"status": "ok", "details": res}

@router.post("/api/device/unlock-phone")
async def unlock_phone_screen_endpoint(req: Request):
    """
    Explicitly wakes Display #0 and unlocks the Android OS Phone Lockscreen using strictly
    the Phone Unlock PIN (1213), never mixing it up with the Microsoft Teams passcode (2992).
    """
    data = {}
    try: data = await req.json()
    except Exception: pass
    serial = data.get("serial")
    phone_pin = data.get("phone_pin") or getattr(config, "PHONE_UNLOCK_PIN", "1213") or "1213"
    handle_teams_after = bool(data.get("handle_teams_auth_after", False))
    res = await adb.unlock_phone_screen_1213(
        serial=serial,
        phone_pin=phone_pin,
        handle_teams_auth_after=handle_teams_after,
    )
    return {"status": "ok", "details": res}

@router.get("/api/device/teams-pin-guard")
async def get_teams_pin_guard_endpoint():
    """Returns the current Teams PIN (2992) lockout circuit-breaker state."""
    return {"status": "ok", "guard": adb.get_teams_pin_lockout_guard()}


@router.post("/api/device/teams-pin-guard/reset")
async def reset_teams_pin_guard_endpoint(req: Request):
    """Explicitly resets the Teams PIN (2992) lockout guard after manual verification."""
    data = {}
    try:
        data = await req.json()
    except Exception:
        pass
    reason = str(data.get("reason") or "Manual reset from Troubleshooting UI")
    guard = adb.reset_teams_pin_lockout_guard(reason=reason)
    await ws_manager.broadcast({"type": "teams_pin_lockout_guard_reset", "guard_state": guard})
    return {"status": "ok", "guard": guard}


@router.get("/api/system/hardware-profile")
async def get_hardware_profile_endpoint():
    """Returns local inference runtime hardware capabilities and Intel Lunar Lake Series 2 tuning profile."""
    from ocr_engine import get_hardware_acceleration_profile
    return {
        "status": "ok",
        "profile": get_hardware_acceleration_profile()
    }

@router.post("/api/device/dismiss-anr")
async def dismiss_anr_endpoint(req: Request):
    """Proactively dismisses any ANR or frozen app/launcher dialog and restores editor focus."""
    data = {}
    try: data = await req.json()
    except Exception: pass
    serial = data.get("serial")
    disp_id = data.get("display_id")
    res = await adb.dismiss_anr_dialogs(serial=serial, display_id=disp_id)
    return {"status": "ok", "details": res}

@router.post("/api/device/enforce-desktop-markdown")
async def enforce_desktop_markdown_endpoint(req: Request):
    """
    Assures that the Markdown editor only opens and runs on the desktop mode screen,
    clearing any instance from the phone screen to avoid paused/white screen conflicts.
    """
    data = {}
    try: data = await req.json()
    except Exception: pass
    serial = data.get("serial")
    disp_id = data.get("display_id")
    res = await adb.enforce_markdown_only_on_desktop(serial=serial, ext_display_id=disp_id)
    return {"status": "ok", "details": res}

@router.post("/api/device/auto-pin")
async def auto_pin_endpoint(req: Request):
    """
    Automatically enters the Teams/Intune PIN (2992) when a Teams PIN prompt is displayed on either
    the Phone Screen (Display #0) or the Desktop Display (#ext_id), while strictly separating Phone Unlock PIN (1213).
    """
    data = {}
    try: data = await req.json()
    except Exception: pass
    serial = data.get("serial")
    disp_id = data.get("display_id")
    pin = data.get("pin") or getattr(config, "TEAMS_PIN", None) or getattr(config, "DEVICE_PIN", "1213")
    force = bool(data.get("force", True))
    reset_lockout_guard = bool(data.get("reset_lockout_guard", False))
    target_display = data.get("target_display") or data.get("mode")
    res = await adb.auto_handle_pin_authentication(
        serial=serial,
        ext_display_id=disp_id,
        pin=pin,
        force=force,
        reset_lockout_guard=reset_lockout_guard,
        target_display=target_display,
    )
    return {"status": "ok", "details": res}

@router.get("/api/device/hid-target")
async def get_hid_target_endpoint():
    """Returns the current Mouse & Keyboard HID target display ('desktop' vs 'phone') and active capture display."""
    from services import kiosk_service, state as app_state
    return {
        "status": "ok",
        "hid_target_display": app_state.latest_telemetry.get("hid_target_display") or {
            "mode": "desktop" if kiosk_service.kiosk_state.get("mouse_display_id", 0) > 0 else "phone",
            "display_id": kiosk_service.kiosk_state.get("mouse_display_id", 0),
        },
        "active_capture_display": app_state.latest_telemetry.get("active_capture_display") or {
            "target": "desktop",
            "display_id": app_state.latest_telemetry.get("capture_telemetry", {}).get("display_id"),
        },
    }

@router.post("/api/device/hid-target")
async def set_hid_target_endpoint(req: Request):
    """Explicitly directs Mouse & Keyboard HID focus between 'phone' (Display #0) and 'desktop' (External Display)."""
    data = {}
    try: data = await req.json()
    except Exception: pass
    serial = data.get("serial")
    target_mode = data.get("target_mode") or data.get("mode") or "desktop"
    disp_id = data.get("display_id")
    focus_coords = data.get("focus_coords")
    res = await adb.direct_hid_to_display(
        serial=serial,
        target_mode=target_mode,
        ext_display_id=disp_id,
        focus_coords=focus_coords,
    )
    return {"status": "ok", "details": res}


@router.post("/api/device/phone-tap")
@router.post("/api/device/display-tap")
async def display_tap_endpoint(req: Request):
    """
    Sends a touch/click tap to either the Phone Screen (Display #0, mode='phone')
    or the External Desktop Mode Display (Display #ext_id, mode='desktop') at normalized
    (norm_x, norm_y) or pixel (x, y) coordinates, and immediately invalidates the frame cache.
    """
    data = {}
    try: data = await req.json()
    except Exception: pass
    ser = await adb.get_active_adb_serial(data.get("serial"))
    if not ser:
        return {"status": "error", "message": "No active ADB device"}

    mode = str(data.get("mode") or "phone").strip().lower()
    if mode not in ("phone", "desktop"):
        mode = "phone"

    if mode == "desktop":
        ext_id = data.get("display_id") or await adb.detect_external_display_id(ser) or 3
        w, h = 1920, 1080
        cached = adb._frame_cache.get((ser, "desktop"))
        if cached and cached.get("raw_png"):
            try:
                import cv2, numpy as np
                img = cv2.imdecode(np.frombuffer(cached["raw_png"], np.uint8), cv2.IMREAD_COLOR)
                if img is not None and img.size > 0:
                    h, w = img.shape[:2]
            except Exception:
                pass
        else:
            try:
                dw, dh = await adb.get_display_dimensions(ser, ext_id)
                if dw > 0 and dh > 0:
                    w, h = dw, dh
            except Exception:
                pass

        if "norm_x" in data and "norm_y" in data:
            tx = max(0, min(w - 1, int(round(float(data["norm_x"]) * w))))
            ty = max(0, min(h - 1, int(round(float(data["norm_y"]) * h))))
        else:
            tx = int(data.get("x", w // 2))
            ty = int(data.get("y", h // 2))

        await adb.run_adb_shell(
            f"settings put secure show_ime_with_hard_keyboard 0; "
            f"input -d {ext_id} tap {tx} {ty} >/dev/null 2>&1",
            ser,
            timeout=3.0,
        )
        if (ser, "desktop") in adb._frame_cache:
            adb._frame_cache[(ser, "desktop")]["ts"] = 0.0
        return {"status": "ok", "serial": ser, "mode": "desktop", "display_id": ext_id, "x": tx, "y": ty, "resolution": f"{w}x{h}"}

    # Default: Phone Screen (Display #0)
    w, h = 1080, 2404
    cached = adb._frame_cache.get((ser, "phone"))
    if cached and cached.get("raw_png"):
        try:
            import cv2, numpy as np
            img = cv2.imdecode(np.frombuffer(cached["raw_png"], np.uint8), cv2.IMREAD_COLOR)
            if img is not None and img.size > 0:
                h, w = img.shape[:2]
        except Exception:
            pass

    if "norm_x" in data and "norm_y" in data:
        tx = max(0, min(w - 1, int(round(float(data["norm_x"]) * w))))
        ty = max(0, min(h - 1, int(round(float(data["norm_y"]) * h))))
    else:
        tx = int(data.get("x", w // 2))
        ty = int(data.get("y", h // 2))

    await adb.run_adb_shell(f"input -d 0 keyevent 224 && input touchscreen -d 0 tap {tx} {ty}", ser, timeout=3.0)
    if (ser, "phone") in adb._frame_cache:
        adb._frame_cache[(ser, "phone")]["ts"] = 0.0
    return {"status": "ok", "serial": ser, "mode": "phone", "display_id": 0, "x": tx, "y": ty, "resolution": f"{w}x{h}"}


@router.post("/api/device/phone-keypad")
async def phone_keypad_endpoint(req: Request):
    """
    Dedicated Phone Screen (Display #0) HID Numeric Keypad endpoint.
    Strictly routes digits (0-9), Enter (66), Backspace (67), Escape (111), or full PIN actions
    ONLY to the Phone Display #0 (-d 0), NEVER to Desktop Mode, and immediately refreshes the
    phone live stream frame cache so the user sees the input in real time.
    """
    data = {}
    try: data = await req.json()
    except Exception: pass
    ser = await adb.get_active_adb_serial(data.get("serial"))
    if not ser:
        return {"status": "error", "message": "No active ADB device"}

    action = str(data.get("action") or "key").strip().lower()
    key = str(data.get("key") or "").strip().upper()
    text_val = str(data.get("text") or "").strip()
    submit_enter = bool(data.get("submit_enter", False))
    focus_pin_box = bool(data.get("focus_pin_box", False))

    DIGIT_KEYCODES = {
        "0": 7, "1": 8, "2": 9, "3": 10, "4": 11,
        "5": 12, "6": 13, "7": 14, "8": 15, "9": 16,
    }

    if action == "phone_unlock_1213":
        res = await adb.unlock_phone_screen_1213(serial=ser, phone_pin="1213", handle_teams_auth_after=False)
        if (ser, "phone") in adb._frame_cache:
            adb._frame_cache[(ser, "phone")]["ts"] = 0.0
        return {"status": "ok", "target": "phone", "display_id": 0, "action": action, "details": res}

    if action in ("teams_pin_2992", "teams_pin"):
        eff_teams_pin = str(data.get("pin") or getattr(config, "TEAMS_PIN", None) or getattr(config, "DEVICE_PIN", "1213") or "1213").strip()
        res = await adb.auto_handle_pin_authentication(
            serial=ser,
            pin=eff_teams_pin,
            force=True,
            reset_lockout_guard=bool(data.get("reset_lockout_guard", True)),
            target_display="phone",
        )
        if (ser, "phone") in adb._frame_cache:
            adb._frame_cache[(ser, "phone")]["ts"] = 0.0
        if (ser, "desktop") in adb._frame_cache:
            adb._frame_cache[(ser, "desktop")]["ts"] = 0.0
        return {"status": "ok", "target": "phone", "display_id": 0, "action": action, "details": res}

    cmds = ["input -d 0 keyevent 224"]
    if focus_pin_box:
        # Tap the Teams PIN input box on Display #0 (portrait 1080x2404 -> 540, 1035)
        cmds.append("input touchscreen -d 0 tap 540 1035")
        cmds.append("sleep 0.12")

    if action == "text" and text_val:
        safe_txt = "".join(ch for ch in text_val if ch.isalnum())
        if safe_txt:
            cmds.append(f"input -d 0 text {safe_txt}")
        if submit_enter:
            cmds.append("sleep 0.15")
            cmds.append("input -d 0 keyevent 66")
            cmds.append("input touchscreen -d 0 tap 540 1145")
    elif key in DIGIT_KEYCODES:
        kc = DIGIT_KEYCODES[key]
        cmds.append(f"input -d 0 keyevent {kc}")
    elif key in ("ENTER", "OK", "SUBMIT", "RETURN"):
        cmds.append("input -d 0 keyevent 66")
        if bool(data.get("tap_ok", False)):
            cmds.append("input touchscreen -d 0 tap 540 1145")
    elif key in ("BACKSPACE", "DEL", "DELETE"):
        cmds.append("input -d 0 keyevent 67")
    elif key in ("ESC", "ESCAPE"):
        cmds.append("input -d 0 keyevent 111")

    await adb.run_adb_shell("; ".join(cmds), ser, timeout=3.5)
    if (ser, "phone") in adb._frame_cache:
        adb._frame_cache[(ser, "phone")]["ts"] = 0.0
    if (ser, "desktop") in adb._frame_cache:
        adb._frame_cache[(ser, "desktop")]["ts"] = 0.0

    return {
        "status": "ok",
        "target": "phone",
        "display_id": 0,
        "action": action,
        "key": key,
        "text": text_val,
    }

@router.post("/api/device/undo-edits")
async def undo_markdown_edits_endpoint(req: Request):
    """Clicks the Undo ('↶') button in the Teams Markdown editor toolbar until all edits are undone."""
    from services import ui_automator_service as uia
    data = {}
    try: data = await req.json()
    except Exception: pass
    serial = data.get("serial")
    disp_id = data.get("display_id")
    max_clicks = int(data.get("max_clicks", 15))
    res = await uia.undo_markdown_edits(serial=serial, display_id=disp_id, max_clicks=max_clicks)
    return res

@router.post("/api/device/navigate-onedrive-markdown")
async def navigate_onedrive_markdown_endpoint(req: Request):
    """
    Navigates Teams on the desktop display through:
      Teams -> OneDrive -> Markdowns -> <category_folder (FICUS_Platform | internal_Open_source)>
        -> <bundle_folder_name> [-> <tech_stack_folder (e.g. typescript-frontend | shared-config)>]
        -> <target_file_name>
    and prepares the opened Markdown editor in Fullscreen + Dark Mode + Edit Mode.
    """
    from services import ui_automator_service as uia
    data = {}
    try: data = await req.json()
    except Exception: pass
    res = await uia.navigate_teams_onedrive_path_to_markdown(
        serial=data.get("serial"),
        display_id=data.get("display_id"),
        bundle_folder_name=data.get("bundle_folder_name") or data.get("bundle_name"),
        target_file_name=data.get("target_file_name") or data.get("file_name"),
        target_part_number=data.get("target_part_number") or data.get("part_number"),
        folder_path=data.get("folder_path"),
        open_editor=bool(data.get("open_editor", True)),
        tech_stack_folder=data.get("tech_stack_folder"),
        category_folder=data.get("category_folder"),
    )
    return res


@router.post("/api/device/onedrive/cold-start-sync")
async def onedrive_cold_start_sync_endpoint(req: Request):
    """
    Starts from a completely closed (or active) Microsoft Teams app on the external Desktop
    Display with strict OneDrive-only isolation (NEVER clicking into Teams Chat/Activity/
    Channels/Calendar/Calls) and delicate single-try dual-PIN authentication (1213 Display #0
    vs 2992 Desktop), scans BOTH `OneDrive -> Markdowns -> ficus-platform` and
    `OneDrive -> Markdowns -> Internal open source`, persists snapshots in SQLite, and
    returns a `_map.md`-first change-detection sync plan that NEVER re-scans files already
    100% reproduced.
    """
    from services import onedrive_sync_scanner as oss

    data: Dict[str, Any] = {}
    try:
        data = await req.json()
    except Exception:
        pass

    categories = data.get("categories")
    if isinstance(categories, str):
        categories = [c.strip() for c in categories.split(",") if c.strip()]
    target_bundles = data.get("target_bundles")
    if isinstance(target_bundles, str):
        target_bundles = [b.strip() for b in target_bundles.split(",") if b.strip()]

    scan_res = await oss.scan_onedrive_markdowns_roots(
        serial=data.get("serial"),
        display_id=data.get("display_id"),
        categories=categories,
        target_bundles=target_bundles,
        phone_pin=str(data.get("phone_pin") or oss.PHONE_UNLOCK_PIN_DEFAULT),
        teams_pin=str(data.get("teams_pin") or oss.TEAMS_PASSCODE_PIN_DEFAULT),
        force_cold_start=bool(data.get("force_cold_start", False)),
        persist_snapshots=bool(data.get("persist_snapshots", True)),
    )
    await ws_manager.broadcast({
        "type": "onedrive_sync_scan_complete",
        "success": bool(scan_res.get("success")),
        "sync_plan": scan_res.get("sync_plan"),
        "scanned_categories": scan_res.get("scanned_categories"),
    })
    return scan_res


@router.get("/api/device/onedrive/sync-status")
async def onedrive_sync_status_endpoint(
    category: Optional[str] = Query(None, description="Optional category filter (e.g. 'ficus-platform' or 'Internal open source')"),
):
    """
    Read-only `_map.md`-first sync status across all persisted OneDrive snapshots in
    `ficus-platform` and `Internal open source` — never touches ADB!
    """
    from services import onedrive_sync_scanner as oss

    def _compute():
        snaps = db.get_onedrive_sync_snapshots(category_folder=category)
        plan = oss.compute_onedrive_sync_plan(category_filter=category)
        return {
            "status": "ok",
            "default_categories": list(oss.DEFAULT_ONEDRIVE_SYNC_CATEGORIES),
            "snapshots_count": len(snaps),
            "snapshots": snaps,
            "sync_plan": plan,
        }

    return await asyncio.to_thread(_compute)


@router.post("/api/device/jump-to-wrap")
async def jump_editor_to_wrap_position(req: Request):
    """
    Returns the Teams Markdown editor to a specific zero-gutter wrapped frame coordinate
    (`L<parent_line> +PD<pd_from_parent>` + optional text-anchor lock), using the exact same
    anchor-relative PageDown navigation routine used by G3 automated recovery.
    """
    from dag_nodes.part_wrap_align_node import enrich_frames_with_wrap_telemetry

    data = {}
    try:
        data = await req.json()
    except Exception:
        pass

    frame_id = str(data.get("frame_id") or "").strip()
    parent_line = int(data.get("parent_line") or 0)
    pd_from_parent = int(data.get("pd_from_parent") or 0)
    top_anchor = str(data.get("top_text_anchor") or "")
    bottom_anchor = str(data.get("bottom_text_anchor") or "")
    overlap_up = int(data.get("overlap_up_arrows") if data.get("overlap_up_arrows") is not None else 2)

    pid = state.get_current_project_id()
    proj = (db.get_project(pid) if pid else None) or db.get_active_project() or {}
    tgt_lines = int(proj.get("target_total_lines") or 0)
    decl_chars = int(proj.get("declared_part_chars") or 0)

    if frame_id:
        f_list = db.get_frames(pid) if pid else list(state.captured_frames.values())
        enrich_frames_with_wrap_telemetry(
            f_list,
            target_total_lines=tgt_lines,
            declared_part_chars=decl_chars,
        )
        f_match = next((f for f in f_list if f.get("frame_id") == frame_id), None)
        if f_match:
            wt = f_match.get("wrap_telemetry") if isinstance(f_match.get("wrap_telemetry"), dict) else {}
            if parent_line <= 0:
                parent_line = int(wt.get("parent_line") or f_match.get("top_line") or 1)
            if pd_from_parent <= 0:
                pd_from_parent = int(wt.get("pd_from_parent") or 0)
            if not top_anchor:
                top_anchor = str(wt.get("top_text_anchor") or "")
            if not bottom_anchor:
                bottom_anchor = str(wt.get("bottom_text_anchor") or "")
            if data.get("overlap_up_arrows") is None and wt.get("overlap_up_arrows") is not None:
                overlap_up = int(wt["overlap_up_arrows"])

    if parent_line <= 0:
        return {"status": "error", "message": "Specify a valid frame_id or parent_line >= 1"}

    res = await adb.navigate_to_wrap_position(
        parent_line=parent_line,
        pd_from_parent=pd_from_parent,
        serial=data.get("serial") or None,
        display_id=data.get("display_id"),
        top_text_anchor=top_anchor,
        bottom_text_anchor=bottom_anchor,
        overlap_up_arrows=overlap_up,
        target_total_lines=tgt_lines,
        caller_node="manual_wrap_jump",
    )
    res.pop("snapshot_bytes", None)
    return res


@router.get("/api/monitor/status")
async def get_pipeline_monitor_status(refresh_devices: bool = Query(False)):
    from services import device_monitor_service as dms
    from services.session_manager import run_in_session_thread
    if refresh_devices or not dms.monitor_runtime.get("primary_serial"):
        await dms.resolve_primary_and_secondary_devices()
    return await run_in_session_thread(dms.get_monitor_status_snapshot)


@router.get("/api/monitor/mobile-dashboard")
async def get_mobile_monitor_dashboard(
    target_session_id: Optional[str] = Query(None),
    refresh_devices: bool = Query(False),
):
    from services import device_monitor_service as dms
    from services.session_manager import run_in_session_thread
    if refresh_devices or not dms.monitor_runtime.get("primary_serial"):
        await dms.resolve_primary_and_secondary_devices()
    return await run_in_session_thread(
        dms.get_mobile_dashboard_snapshot,
        selected_session_id=target_session_id,
    )


@router.get("/api/monitor/projects-tree")
async def get_mobile_monitor_projects_tree(
    target_session_id: Optional[str] = Query(None),
):
    """Strictly read-only nested Projects -> (`_map.md` + Parts) -> Files tree for Rehydrate."""
    from services import device_monitor_service as dms
    return await asyncio.to_thread(
        dms.get_monitor_projects_tree,
        selected_session_id=target_session_id,
    )


@router.get("/api/monitor/recent-captures")
async def get_mobile_monitor_recent_captures(
    target_session_id: Optional[str] = Query(None),
    limit: int = Query(36, ge=1, le=80),
    offset: int = Query(0, ge=0),
    source: str = Query("auto"),
    project_id: Optional[str] = Query(None),
    bundle_id: Optional[str] = Query(None),
    map_file_name: Optional[str] = Query(None),
    anchor_line: Optional[int] = Query(None, ge=1),
    anchor_page: Optional[int] = Query(None, ge=1),
):
    """On-demand strictly read-only CoverFlow captures & Mini-Map endpoint for Rehydrate."""
    from services import device_monitor_service as dms
    return await asyncio.to_thread(
        dms.get_recent_captures_snapshot,
        selected_session_id=target_session_id,
        limit=limit,
        offset=offset,
        source=source,
        project_id=project_id,
        bundle_id=bundle_id,
        map_file_name=map_file_name,
        anchor_line=anchor_line,
        anchor_page=anchor_page,
    )


@router.get("/api/monitor/frame-ocr")
async def get_mobile_monitor_frame_ocr(
    frame_id: str = Query(..., min_length=1),
    is_map_frame: bool = Query(False),
    bundle_id: Optional[str] = Query(None),
    bundle_name: Optional[str] = Query(None),
    map_file_name: Optional[str] = Query(None),
    project_id: Optional[str] = Query(None),
    top_line: int = Query(0, ge=0),
    bottom_line: int = Query(0, ge=0),
    page_index: int = Query(0, ge=0),
    target_session_id: Optional[str] = Query(None),
):
    """On-demand strictly read-only OCR text lines endpoint for a single map or part capture frame."""
    from services import device_monitor_service as dms
    return await asyncio.to_thread(
        dms.get_monitor_frame_ocr_lines,
        frame_id=frame_id,
        is_map_frame=is_map_frame,
        bundle_id=bundle_id or "",
        bundle_name=bundle_name or "",
        map_file_name=map_file_name or "",
        project_id=project_id or "",
        top_line=top_line,
        bottom_line=bottom_line,
        page_index=page_index,
        selected_session_id=target_session_id,
    )


@router.post("/api/monitor/files/skip")
async def toggle_mobile_monitor_file_skip(req: Request):
    """
    Session-aware endpoint triggered from the Pixel 10 Rehydrate mobile app to
    flag or unflag a specific `_map.md` file to skip during capture & reproduction.

    Persists the skip flag to SQLite, `bundle_maps/*_map.json`, and all active sessions'
    in-memory state, then broadcasts `codescan_index_updated` across Web UI tabs so the
    file is immediately highlighted as SKIPPED in the left sidebar and the live G3 loop
    jumps directly to the next non-skipped file's `_map.md` start line (or advances to
    the next part if all remaining files in the part are skipped).
    """
    from services.part_skip_service import set_file_skip_flag
    from services.session_manager import (
        DEFAULT_SESSION_ID,
        reset_current_session_id,
        sanitize_session_id,
        set_current_session_id,
    )

    payload: Dict[str, Any] = {}
    try:
        payload = await req.json()
    except Exception:
        payload = {}

    raw_sid = str(payload.get("session_id") or payload.get("target_session_id") or DEFAULT_SESSION_ID).strip()
    target_sid = sanitize_session_id(raw_sid) if raw_sid else DEFAULT_SESSION_ID
    file_path = str(
        payload.get("normalized_path")
        or payload.get("file_path")
        or payload.get("path")
        or ""
    ).strip()
    file_number = int(payload.get("file_number") or 0)
    skipped = bool(payload.get("skipped", True))
    reason = str(payload.get("reason") or ("Skipped from Rehydrate (mobile)" if skipped else "")).strip()
    req_pid = str(payload.get("project_id") or "").strip() or None
    req_bid = str(payload.get("bundle_id") or "").strip() or None
    req_part_no = int(payload.get("part_number") or 0)

    tok = set_current_session_id(target_sid)
    try:
        # Resolve active project / bundle / active capturing file from the selected session when omitted
        if not req_pid and (not req_bid or req_part_no <= 0):
            act_proj = db.get_active_project() or {}
            if act_proj:
                req_pid = req_pid or (str(act_proj.get("id") or "").strip() or None)
                req_bid = req_bid or (str(act_proj.get("bundle_id") or "").strip() or None)
                if req_part_no <= 0:
                    req_part_no = int(act_proj.get("part_number") or 0)

        if not file_path and file_number <= 0:
            # Allow 1-tap "Skip Current File" without passing a path explicitly
            act_file = (state_mod.latest_telemetry or {}).get("active_codescan_file")
            if isinstance(act_file, dict):
                file_path = str(act_file.get("normalized_path") or act_file.get("path") or act_file.get("short_name") or "").strip()
                file_number = int(act_file.get("file_number") or 0)

        if not file_path and file_number <= 0:
            raise HTTPException(status_code=400, detail="file_path or file_number is required")

        res = set_file_skip_flag(
            file_path=file_path,
            file_number=file_number,
            skipped=skipped,
            reason=reason,
            project_id=req_pid,
            bundle_id=req_bid,
            part_number=req_part_no,
        )
        if not res.get("updated"):
            raise HTTPException(
                status_code=404,
                detail=f"File '{file_path or file_number}' not found in part codescan index",
            )

        matched_file = res.get("file") or {}
        short_name = str(
            matched_file.get("short_name")
            or matched_file.get("path")
            or file_path
            or f"File #{file_number}"
        ).split("/")[-1]
        skip_plan = res.get("skip_plan") or {}
        if skipped:
            if skip_plan.get("action") == "finish_part_eof":
                summary_msg = f"📱 Mobile Monitor flagged {short_name} to SKIP → no remaining files in Part {res.get('part_number') or ''}; completing part & advancing"
            elif skip_plan.get("next_start_line"):
                next_nm = str(skip_plan.get("next_file_name") or f"L{skip_plan.get('next_start_line')}")
                summary_msg = f"📱 Mobile Monitor flagged {short_name} to SKIP → jumping to {next_nm} (L{int(skip_plan.get('next_start_line')):,})"
            else:
                summary_msg = f"📱 Mobile Monitor flagged {short_name} to SKIP"
        else:
            summary_msg = f"📱 Mobile Monitor restored {short_name} (unskipped)"

        try:
            state_mod.latest_telemetry["status_message"] = summary_msg
        except Exception:
            pass

        try:
            await ws_manager.broadcast(
                {
                    "type": "codescan_index_updated",
                    "source": "mobile_monitor",
                    "session_id": target_sid,
                    "project_id": res.get("project_id") or req_pid,
                    "bundle_id": res.get("bundle_id") or req_bid,
                    "part_number": res.get("part_number") or req_part_no,
                    "skipped": skipped,
                    "file": matched_file,
                    "skip_plan": skip_plan or None,
                    "message": summary_msg,
                    "codescan_index": res.get("codescan_index") or [],
                    "codescan_index_summary": res.get("codescan_index_summary") or {},
                    "skipped_files": res.get("skipped_files") or [],
                    "multipart_state": state_mod.multipart_bundle_state,
                },
                all_sessions=True,
            )
        except Exception:
            pass

        return {
            "status": "ok",
            "session_id": target_sid,
            "message": summary_msg,
            "file_name": short_name,
            "next_file_name": str(skip_plan.get("next_file_name") or ""),
            "next_start_line": int(skip_plan.get("next_start_line") or 0),
            "all_remaining_skipped": bool(skip_plan.get("all_remaining_skipped", False)),
            **res,
        }
    finally:
        reset_current_session_id(tok)


@router.post("/api/monitor/config")
async def update_pipeline_monitor_config(req: Request):
    from services import device_monitor_service as dms
    data = {}
    try:
        data = await req.json()
    except Exception:
        pass
    cfg = dms.update_monitor_config(data)
    await dms.resolve_primary_and_secondary_devices()
    snap = dms.get_monitor_status_snapshot()
    await ws_manager.broadcast({"type": "monitor_config_updated", "config": cfg, "monitor": snap})
    return snap


@router.post("/api/monitor/device/connect")
async def connect_pipeline_monitor_device(req: Request):
    """
    Designate primary or secondary device details (name, model, host, port, serial),
    optionally persist them to root `.env`, pair if pairing_port/code supplied, and
    execute `adb connect <host>:<port>`.
    """
    from services import device_monitor_service as dms
    data: Dict[str, Any] = {}
    try:
        data = await req.json()
    except Exception:
        pass
    res = await dms.connect_monitor_device(
        role=str(data.get("role") or "secondary"),
        name=data.get("name"),
        model=data.get("model"),
        host=data.get("host") if data.get("host") is not None else data.get("address"),
        port=data.get("port"),
        serial=data.get("serial"),
        pairing_port=data.get("pairing_port"),
        pairing_code=data.get("pairing_code"),
        save_to_env=bool(data.get("save_to_env", True)),
        connect_now=bool(data.get("connect_now", True)),
    )
    snap = res.get("monitor") or dms.get_monitor_status_snapshot()
    await ws_manager.broadcast(
        {
            "type": "monitor_config_updated",
            "config": snap.get("config"),
            "monitor": snap,
            "device_connect": {
                "role": res.get("role"),
                "connected": res.get("connected"),
                "address": res.get("address"),
                "saved_to_env": res.get("saved_to_env"),
            },
        }
    )
    return res


@router.post("/api/monitor/device/config")
async def save_pipeline_monitor_device_config(req: Request):
    """Saves designated device details (name, model, host, port, serial) to root `.env` without forcing reconnect."""
    from services import device_monitor_service as dms
    data: Dict[str, Any] = {}
    try:
        data = await req.json()
    except Exception:
        pass
    res = await dms.connect_monitor_device(
        role=str(data.get("role") or "secondary"),
        name=data.get("name"),
        model=data.get("model"),
        host=data.get("host") if data.get("host") is not None else data.get("address"),
        port=data.get("port"),
        serial=data.get("serial"),
        save_to_env=bool(data.get("save_to_env", True)),
        connect_now=False,
    )
    snap = res.get("monitor") or dms.get_monitor_status_snapshot()
    await ws_manager.broadcast({"type": "monitor_config_updated", "config": snap.get("config"), "monitor": snap})
    return res


@router.post("/api/monitor/test-alert")
async def trigger_secondary_test_alert(req: Request):
    from services import device_monitor_service as dms
    data = {}
    try:
        data = await req.json()
    except Exception:
        pass
    await dms.resolve_primary_and_secondary_devices()
    ev = dms.evaluate_data_driven_progress()
    custom_msg = data.get("message")
    res = await dms.send_stall_alert_to_secondary(
        ev,
        secondary_serial=data.get("serial") or None,
        force=True,
        custom_message=str(custom_msg) if custom_msg else None,
    )
    return {**res, "monitor": dms.get_monitor_status_snapshot()}


@router.post("/api/monitor/send-status")
async def push_secondary_status_update(req: Request):
    from services import device_monitor_service as dms
    data = {}
    try:
        data = await req.json()
    except Exception:
        pass
    await dms.resolve_primary_and_secondary_devices()
    ev = dms.evaluate_data_driven_progress()
    kind = str(data.get("event_kind") or "status_test")
    if kind == "recovered":
        res = await dms.send_recovery_clear_to_secondary(
            ev,
            secondary_serial=data.get("serial") or None,
            resolution_summary=str(data.get("resolution_summary") or "") or None,
            original_root_cause=str(data.get("original_root_cause") or "") or None,
        )
    else:
        res = await dms.send_status_update_to_secondary(
            ev,
            secondary_serial=data.get("serial") or None,
            event_kind=kind,
            title=str(data.get("title") or ""),
            message=str(data.get("message") or ""),
            issue_detail=str(data.get("issue_detail") or ""),
            resolution_detail=str(data.get("resolution_detail") or ""),
            alert_user=bool(data.get("alert_user", True)),
            force=True,
        )
    return {**res, "monitor": dms.get_monitor_status_snapshot()}


@router.post("/api/monitor/push-overlay")
async def push_primary_overlay_now(req: Request):
    from services import device_monitor_service as dms
    data = {}
    try:
        data = await req.json()
    except Exception:
        pass
    primary_ser, _ = await dms.resolve_primary_and_secondary_devices()
    ev = dms.evaluate_data_driven_progress()
    if data.get("flash_red") is not None:
        ev = {
            **ev,
            "stall_detected": bool(data.get("flash_red")),
            "stall_source": str(data.get("stall_source") or ("image_capture" if data.get("flash_red") else "none")),
            "stall_reason": str(data.get("stall_reason") or ("Test red stall error on Pixel 8 HUD" if data.get("flash_red") else "")),
        }
    res = await dms.push_overlay_status_to_primary(ev, primary_serial=data.get("serial") or primary_ser, force=True)
    return {**res, "evaluation": ev}


@router.post("/api/monitor/retry-continue-dag")
async def retry_continue_dag_after_halt_endpoint(req: Request):
    """
    One-tap Retry & Continue DAG after a Teams Incorrect PIN lockout or pipeline halt/stall.
    Verifies the desktop screen read-only when `verify_screen_first=True` (never auto-types PIN!),
    clears the lockout/halt guard once resolved, clears Pixel 10 stall notices, and hands off
    to R.3 (`auto_resume_handoff`) to resume the DAG flow from the frontier line.
    """
    from services import device_monitor_service as dms
    data = {}
    try:
        data = await req.json()
    except Exception:
        pass
    header_sid = (req.headers.get("X-Rehydrate-Session") or "").strip() or None
    return await dms.retry_and_continue_dag_after_halt(
        session_id=(str(data.get("session_id") or "").strip() or header_sid),
        project_id=(str(data.get("project_id") or "").strip() or None),
        reset_pin_lockout=bool(data.get("reset_pin_lockout", True)),
        verify_screen_first=bool(data.get("verify_screen_first", True)),
        resume_mode=str(data.get("resume_mode") or "continue_dag"),
        serial=(str(data.get("serial") or "").strip() or None),
        trigger_source=str(data.get("trigger_source") or "manual_retry_continue_dag"),
    )


@router.get("/api/architecture/dashboard")
async def get_architecture_dashboard_endpoint(
    refresh: bool = Query(False, description="Bypass 12s cache and re-probe PostgreSQL, SQLite, and Pixel 8 / Pixel 10 ADB state"),
):
    from services.architecture_dashboard_service import get_architecture_dashboard_snapshot
    return await asyncio.to_thread(get_architecture_dashboard_snapshot, bool(refresh))






