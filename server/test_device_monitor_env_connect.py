import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

SERVER_DIR = Path(__file__).resolve().parent
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

import config  # noqa: E402
from main import app  # noqa: E402
from services import device_monitor_service as dms  # noqa: E402


def test_upsert_env_vars_and_update_device_env_config_preserves_existing_file(tmp_path: Path):
    env_file = tmp_path / ".env"
    env_file.write_text(
        "# Existing header\nGEMINI_API_KEY=keep_me_secret\nSERVER_PORT=8000\n",
        encoding="utf-8",
    )

    prev_env = {
        k: config.os.environ.get(k)
        for k in (
            "SECONDARY_DEVICE_NAME",
            "SECONDARY_DEVICE_MODEL",
            "SECONDARY_DEVICE_HOST",
            "SECONDARY_DEVICE_PORT",
            "SECONDARY_DEVICE_SERIAL",
        )
    }
    try:
        res = config.update_device_env_config(
            "secondary",
            name="Pixel 10 Pro XL",
            model="pixel_10",
            host="192.168.86.99:41863",
            port="",
            persist_env=True,
            env_path=env_file,
        )
        assert res["saved_to_env"] is True
        assert res["device"]["host"] == "192.168.86.99"
        assert res["device"]["port"] == "41863"
        assert res["device"]["serial"] == "192.168.86.99:41863"
        assert res["device"]["address"] == "192.168.86.99:41863"

        written = env_file.read_text(encoding="utf-8")
        assert "GEMINI_API_KEY=keep_me_secret" in written
        assert "SECONDARY_DEVICE_NAME=Pixel 10 Pro XL" in written
        assert "SECONDARY_DEVICE_MODEL=pixel_10" in written
        assert "SECONDARY_DEVICE_HOST=192.168.86.99" in written
        assert "SECONDARY_DEVICE_PORT=41863" in written
        assert "SECONDARY_DEVICE_SERIAL=192.168.86.99:41863" in written

        # Re-updating port updates in place without duplicate keys
        config.update_device_env_config(
            "secondary",
            host="192.168.86.99",
            port="45555",
            persist_env=True,
            env_path=env_file,
        )
        written2 = env_file.read_text(encoding="utf-8")
        assert written2.count("SECONDARY_DEVICE_PORT=") == 1
        assert "SECONDARY_DEVICE_PORT=45555" in written2
        assert "SECONDARY_DEVICE_SERIAL=192.168.86.99:45555" in written2
    finally:
        for k, v in prev_env.items():
            if v is None:
                config.os.environ.pop(k, None)
            else:
                config.os.environ[k] = v


def test_monitor_device_connect_endpoint_connects_and_stores_env(tmp_path: Path):
    fake_env = tmp_path / ".env"
    fake_env.write_text("SERVER_PORT=8000\n", encoding="utf-8")

    class _FakeProc:
        def __init__(self, rc: int, out: bytes):
            self.returncode = rc
            self._out = out

        async def communicate(self):
            return self._out, b""

    async def _fake_exec(*args, **kwargs):
        cmd_str = " ".join(str(a) for a in args)
        if "connect 192.168.86.99:41863" in cmd_str:
            return _FakeProc(0, b"connected to 192.168.86.99:41863\n")
        if "ro.product.model" in cmd_str:
            return _FakeProc(0, b"Pixel 10 Pro XL\n")
        if "reverse" in cmd_str:
            return _FakeProc(0, b"")
        return _FakeProc(0, b"ok\n")

    fake_devices = {
        "status": "ok",
        "devices": [
            {
                "serial": "192.168.86.99:41863",
                "status": "device",
                "model": "Pixel_10",
                "displayName": "Pixel 10",
                "raw": "192.168.86.99:41863 device product:mustang model:Pixel_10_Pro_XL",
            }
        ],
    }

    orig_upsert = config.upsert_env_vars
    prev_cfg = dict(dms.monitor_config)
    prev_env = {
        k: config.os.environ.get(k)
        for k in (
            "SECONDARY_DEVICE_NAME",
            "SECONDARY_DEVICE_MODEL",
            "SECONDARY_DEVICE_HOST",
            "SECONDARY_DEVICE_PORT",
            "SECONDARY_DEVICE_SERIAL",
        )
    }

    try:
        with (
            patch.object(config, "upsert_env_vars", side_effect=lambda u, env_path=None: orig_upsert(u, env_path=fake_env)),
            patch("services.device_monitor_service.asyncio.create_subprocess_exec", side_effect=_fake_exec),
            patch("services.adb_service.list_adb_devices", new=AsyncMock(return_value=fake_devices)),
            patch("services.adb_service.get_active_adb_serial", new=AsyncMock(return_value=None)),
        ):
            client = TestClient(app)
            r = client.post(
                "/api/monitor/device/connect",
                json={
                    "role": "secondary",
                    "name": "Pixel 10 Pro XL",
                    "model": "pixel_10",
                    "host": "192.168.86.99",
                    "port": "41863",
                    "save_to_env": True,
                },
            )
            assert r.status_code == 200, r.text
            data = r.json()
            assert data["status"] == "ok"
            assert data["connected"] is True
            assert data["address"] == "192.168.86.99:41863"
            assert data["detected_model"] == "Pixel 10 Pro XL"
            assert data["saved_to_env"] is True
            assert data["monitor"]["secondary_device"]["connected"] is True
            assert data["monitor"]["secondary_device"]["serial"] == "192.168.86.99:41863"

            env_txt = fake_env.read_text(encoding="utf-8")
            assert "SECONDARY_DEVICE_HOST=192.168.86.99" in env_txt
            assert "SECONDARY_DEVICE_PORT=41863" in env_txt
            assert "SECONDARY_DEVICE_SERIAL=192.168.86.99:41863" in env_txt
    finally:
        dms.monitor_config.clear()
        dms.monitor_config.update(prev_cfg)
        for k, v in prev_env.items():
            if v is None:
                config.os.environ.pop(k, None)
            else:
                config.os.environ[k] = v
