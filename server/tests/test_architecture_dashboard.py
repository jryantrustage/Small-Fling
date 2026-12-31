import sys
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

SERVER_DIR = Path(__file__).resolve().parent.parent
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

from services import architecture_dashboard_service as ads


def test_parse_android_shared_prefs_xml_extracts_types():
    sample_xml = """<?xml version='1.0' encoding='utf-8' standalone='yes' ?>
    <map>
        <string name="backend_url">http://192.168.86.97:8000</string>
        <boolean name="hide_arch_dashboard_on_launch" value="true" />
        <int name="sample_count" value="42" />
    </map>
    """
    parsed = ads._parse_android_shared_prefs_xml(sample_xml)
    assert parsed["backend_url"] == "http://192.168.86.97:8000"
    assert parsed["hide_arch_dashboard_on_launch"] is True
    assert parsed["sample_count"] == 42


def test_architecture_dashboard_snapshot_structure_and_caching():
    fake_p8 = {
        "device_key": "pixel_8",
        "display_name": "Pixel 8 Pro",
        "codename": "husky",
        "role": "Primary Capture Target & Display 0 HUD",
        "role_badge": "PRIMARY SOURCE + HUD",
        "connected": True,
        "serial": "192.168.86.98:36991",
        "model": "Pixel 8 Pro",
        "android_version": "17",
        "active_displays": [{"name": "Built-in Screen", "width": 1080, "height": 2404, "dpi": 440, "is_external": False, "label": "Built-in (1080x2404)"}],
        "running_services": ["FloatingOverlayService"],
        "overlay_hud_running": True,
        "persisted_ui_data": {
            "store_engine": "Android SharedPreferences (com.rehydrate.app)",
            "monitor_prefs_bytes": 1920,
            "legacy_prefs_bytes": 128,
            "total_prefs_bytes": 2048,
            "discovered_backend_url": "http://192.168.86.97:8000",
            "custom_server_host": "",
            "legacy_server_host": "192.168.86.97:8000",
            "pipeline_mode": "LOCAL_PIPELINE",
            "engine_mode": "LOCAL_OLLAMA",
            "cached_notifications_count": 1,
            "dismissed_alerts_count": 0,
            "escalated_alerts_count": 0,
            "has_cached_broadcast_snapshot": True,
            "cached_snapshot_summary": "CommonUI_develop · Part 2/7",
            "hide_arch_dashboard_on_launch": False,
            "keys_present": ["backend_url", "last_broadcast_snapshot_json"],
        },
        "capabilities": ["Primary Markdown Source Host"],
    }
    fake_p10 = {**fake_p8, "device_key": "pixel_10", "display_name": "Pixel 10 Pro XL", "codename": "mustang", "serial": "192.168.86.99:39039"}

    with patch.object(ads, "_discover_pixel_serials", return_value=("192.168.86.98:36991", "192.168.86.99:39039")), \
         patch.object(ads, "_probe_single_android_device", side_effect=[fake_p8, fake_p10]):
        snap = ads.get_architecture_dashboard_snapshot(force_refresh=True)

    assert snap["status"] == "success"
    assert "elephant_summary" in snap and snap["elephant_summary"]["title"]
    assert "persistence" in snap
    assert "postgres" in snap["persistence"]
    assert "sqlite" in snap["persistence"]
    assert "disk" in snap["persistence"]
    assert set(snap["devices"].keys()) == {"pixel_8", "pixel_10"}
    assert len(snap["interfaces"]) == 4
    ids = [i["id"] for i in snap["interfaces"]]
    assert ids == ["web_ui", "backend_persistence", "pixel_8", "pixel_10"]

    # Second call without force_refresh hits TTL cache without re-running ADB probes
    with patch.object(ads, "_discover_pixel_serials", side_effect=AssertionError("should use cache")):
        cached = ads.get_architecture_dashboard_snapshot(force_refresh=False)
    assert cached["generated_at_iso"] == snap["generated_at_iso"]


def test_architecture_dashboard_http_route():
    from main import app

    client = TestClient(app)
    with patch("services.architecture_dashboard_service.get_architecture_dashboard_snapshot") as mock_fn:
        mock_fn.return_value = {
            "status": "success",
            "generated_at_iso": "2026-12-31T09:30:00",
            "elephant_summary": {"severity": "warning", "title": "PostgreSQL OFFLINE", "detail": "Fallback SQLite"},
            "backend": {"status": "online"},
            "persistence": {"active_driver": "sqlite", "postgres": {"reachable": False}, "sqlite": {}, "disk": {}},
            "devices": {"pixel_8": {"connected": True}, "pixel_10": {"connected": True}},
            "interfaces": [],
        }
        res = client.get("/api/architecture/dashboard?refresh=true")
        assert res.status_code == 200
        body = res.json()
        assert body["status"] == "success"
        mock_fn.assert_called_once_with(True)
