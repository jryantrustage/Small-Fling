"""Rehydrate Server Configuration Module."""
import os, json, re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:
    from dotenv import load_dotenv
except ImportError:
    load_dotenv = None

SERVER_DIR = Path(__file__).resolve().parent
PROJECT_ROOT, STORAGE_DIR = SERVER_DIR.parent, SERVER_DIR / "storage"
FRAMES_DIR, DATA_DIR = STORAGE_DIR / "frames", STORAGE_DIR / "data"
SESSIONS_DATA_DIR = DATA_DIR / "sessions"
for d in [STORAGE_DIR, FRAMES_DIR, DATA_DIR, SESSIONS_DATA_DIR]: d.mkdir(parents=True, exist_ok=True)


def _env_first(*names: str, default: str = "") -> str:
    for n in names:
        val = os.environ.get(n)
        if val is not None and val.strip():
            return val.strip()
    return default


# Database Backend Configuration:
#   - "auto" (default): connects to PostgreSQL when reachable (`POSTGRES_ADMIN_URL` / `DATABASE_URL`)
#     and dynamically runs `CREATE DATABASE rehydrate_sess_<id>` per session, with seamless
#     automatic fallback to isolated per-session SQLite databases (`storage/data/sessions/<id>.db`)
#     when Postgres is offline (e.g. Docker not running or unit tests).
#   - "postgres": strictly require PostgreSQL.
#   - "sqlite": force per-session SQLite databases.
DATABASE_BACKEND: str = _env_first("REHYDRATE_DB_BACKEND", "SMALL_FLING_DB_BACKEND", default="auto").lower() or "auto"
POSTGRES_HOST: str = os.environ.get("POSTGRES_HOST", "127.0.0.1").strip()
POSTGRES_PORT: int = int(os.environ.get("POSTGRES_PORT", "5432"))
POSTGRES_USER: str = os.environ.get("POSTGRES_USER", "rehydrate").strip()
POSTGRES_PASSWORD: str = os.environ.get("POSTGRES_PASSWORD", "rehydrate").strip()
POSTGRES_CONTROL_DB: str = os.environ.get("POSTGRES_CONTROL_DB", "rehydrate_control").strip()
POSTGRES_SESSION_DB_PREFIX: str = os.environ.get("POSTGRES_SESSION_DB_PREFIX", "rehydrate_sess_").strip()
POSTGRES_ADMIN_URL: str = (
    os.environ.get("POSTGRES_ADMIN_URL", "").strip()
    or os.environ.get("DATABASE_URL", "").strip()
    or f"postgresql://{POSTGRES_USER}:{POSTGRES_PASSWORD}@{POSTGRES_HOST}:{POSTGRES_PORT}/{POSTGRES_CONTROL_DB}"
)

CONFIG_FILE = DATA_DIR / "config.json"
DOCUMENT_FILE = DATA_DIR / "document_state.json"
RECAPTURE_QUEUE_FILE = DATA_DIR / "recapture_queue.json"

if load_dotenv:
    for env_path in [PROJECT_ROOT / ".env", SERVER_DIR / ".env"]:
        if env_path.exists(): load_dotenv(dotenv_path=env_path, override=False)

_persisted_cfg = {}
if CONFIG_FILE.exists():
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            _persisted_cfg = json.load(f)
    except Exception: pass

_persisted_key = _persisted_cfg.get("api_key", "").strip()
_persisted_auto_pin = _persisted_cfg.get("auto_enter_pin", False)
_persisted_teams_pin = (_persisted_cfg.get("teams_pin") or _persisted_cfg.get("device_pin") or "").strip()
_persisted_phone_pin = (_persisted_cfg.get("phone_unlock_pin") or "").strip()

GEMINI_API_KEY: str = os.environ.get("GEMINI_API_KEY", "").strip() or _persisted_key
GEMINI_PRIMARY_MODEL: str = os.environ.get("GEMINI_PRIMARY_MODEL", "gemini-3.6-flash").strip()
GEMINI_FALLBACK_MODELS: List[str] = [m.strip() for m in os.environ.get("GEMINI_FALLBACK_MODELS", "gemini-3.7-flash,gemini-3.8-flash,gemini-flash-latest,gemini-pro-latest").split(",") if m.strip()]
GEMINI_RETRY_ATTEMPTS: int = int(os.environ.get("GEMINI_RETRY_ATTEMPTS", "3"))
GEMINI_RETRY_BACKOFF_BASE: float = float(os.environ.get("GEMINI_RETRY_BACKOFF_BASE", "2.0"))
GEMINI_PRICE_PER_MILLION_PROMPT_TOKENS: float = float(os.environ.get("GEMINI_PRICE_PER_MILLION_PROMPT_TOKENS", "0.075"))
GEMINI_PRICE_PER_MILLION_CANDIDATE_TOKENS: float = float(os.environ.get("GEMINI_PRICE_PER_MILLION_CANDIDATE_TOKENS", "0.30"))

SERVER_HOST: str = os.environ.get("SERVER_HOST", "0.0.0.0").strip()
SERVER_PORT: int = int(os.environ.get("SERVER_PORT", "8000"))
_cors = os.environ.get("CORS_ALLOWED_ORIGINS", "*").strip()
CORS_ALLOWED_ORIGINS: List[str] = ["*"] if _cors == "*" else [o.strip() for o in _cors.split(",") if o.strip()]

TARGET_TOTAL_LINES: int = int(os.environ.get("TARGET_TOTAL_LINES", "9951"))
ADB_PATH: str = os.environ.get("ADB_PATH", "adb").strip()
# Automated PIN Entry:
#   - PHONE_UNLOCK_PIN: Android Phone OS Lockscreen (Display #0 Bouncer)
#   - TEAMS_PIN / DEVICE_PIN: Microsoft Teams / Intune MAM PIN prompt (Desktop Mode / Phone)
AUTO_ENTER_PIN: bool = bool(_persisted_auto_pin if "auto_enter_pin" in _persisted_cfg else os.environ.get("AUTO_ENTER_PIN", "true").lower() in ("true", "1", "yes"))
PHONE_UNLOCK_PIN: str = _persisted_phone_pin or os.environ.get("PHONE_UNLOCK_PIN", "").strip() or "1213"
TEAMS_PIN: str = _persisted_teams_pin or os.environ.get("TEAMS_PIN", "").strip() or os.environ.get("DEVICE_PIN", "").strip() or "2992"
DEVICE_PIN: str = TEAMS_PIN
PACER_LINE_PITCH_PX: float = float(os.environ.get("PACER_LINE_PITCH_PX", "32.0"))
PACER_AUTO_TUNE_FACTOR: float = float(os.environ.get("PACER_AUTO_TUNE_FACTOR", "1.0"))
OLLAMA_URL: str = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434").strip()
OLLAMA_VISION_MODEL: str = os.environ.get("OLLAMA_VISION_MODEL", "minicpm-v:latest").strip()
OLLAMA_CODER_MODEL: str = os.environ.get("OLLAMA_CODER_MODEL", "qwen2.5-coder").strip()
OLLAMA_MODEL: str = os.environ.get("OLLAMA_MODEL", OLLAMA_VISION_MODEL).strip()
OLLAMA_TIMEOUT: int = int(os.environ.get("OLLAMA_TIMEOUT", "180"))

# Designated ADB Device Details (persisted in root .env)
PRIMARY_DEVICE_NAME: str = os.environ.get("PRIMARY_DEVICE_NAME", "Pixel 8 Pro").strip()
PRIMARY_DEVICE_MODEL: str = os.environ.get("PRIMARY_DEVICE_MODEL", "pixel_8").strip()
PRIMARY_DEVICE_HOST: str = os.environ.get("PRIMARY_DEVICE_HOST", "").strip()
PRIMARY_DEVICE_PORT: str = os.environ.get("PRIMARY_DEVICE_PORT", "").strip()
PRIMARY_DEVICE_SERIAL: str = os.environ.get("PRIMARY_DEVICE_SERIAL", "").strip()

SECONDARY_DEVICE_NAME: str = os.environ.get("SECONDARY_DEVICE_NAME", "Pixel 10 Pro XL").strip()
SECONDARY_DEVICE_MODEL: str = os.environ.get("SECONDARY_DEVICE_MODEL", "pixel_10").strip()
SECONDARY_DEVICE_HOST: str = os.environ.get("SECONDARY_DEVICE_HOST", "").strip()
SECONDARY_DEVICE_PORT: str = os.environ.get("SECONDARY_DEVICE_PORT", "").strip()
SECONDARY_DEVICE_SERIAL: str = os.environ.get("SECONDARY_DEVICE_SERIAL", "").strip()


def split_host_port(raw_host: str, raw_port: str = "") -> Tuple[str, str]:
    """Normalizes host & port, cleanly splitting combined 'ip:port' strings like '192.168.86.99:41863'."""
    h = str(raw_host or "").strip()
    p = str(raw_port or "").strip()
    if h and ":" in h and not h.startswith("["):
        parts = h.rsplit(":", 1)
        if len(parts) == 2 and parts[1].isdigit():
            h = parts[0].strip()
            if not p:
                p = parts[1].strip()
    if p and not p.isdigit():
        digits = "".join(ch for ch in p if ch.isdigit())
        p = digits
    return h, p


def upsert_env_vars(updates: Dict[str, str], env_path: Optional[Path] = None) -> Dict[str, str]:
    """
    Atomically updates or appends KEY=VALUE pairs in root `.env` while preserving all
    existing comments, formatting, and secrets, and applies them immediately to `os.environ`.
    """
    target_path = env_path or (PROJECT_ROOT / ".env")
    clean_updates: Dict[str, str] = {}
    for k, v in (updates or {}).items():
        key = str(k or "").strip()
        if not key or not re.match(r"^[A-Z0-9_]+$", key):
            continue
        val = str(v if v is not None else "").replace("\r", "").replace("\n", "").strip()
        clean_updates[key] = val
        os.environ[key] = val

    if not clean_updates:
        return {}

    try:
        existing_txt = target_path.read_text(encoding="utf-8") if target_path.exists() else ""
    except Exception:
        existing_txt = ""

    lines = existing_txt.splitlines()
    handled: set[str] = set()
    new_lines: List[str] = []

    for line in lines:
        matched_key = None
        for k in clean_updates:
            if re.match(rf"^\s*{re.escape(k)}\s*=", line):
                matched_key = k
                break
        if matched_key is not None:
            if matched_key not in handled:
                new_lines.append(f"{matched_key}={clean_updates[matched_key]}")
                handled.add(matched_key)
        else:
            new_lines.append(line)

    missing = [k for k in clean_updates if k not in handled]
    if missing:
        if new_lines and new_lines[-1].strip() != "":
            new_lines.append("")
        if not any("Device Connection Profiles" in ln for ln in new_lines):
            new_lines.append("# Device Connection Profiles (Primary Capture & Secondary Monitor)")
        for k in missing:
            new_lines.append(f"{k}={clean_updates[k]}")

    final_txt = "\n".join(new_lines).rstrip("\n") + "\n"
    target_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = target_path.with_suffix(".env.tmp")
    tmp_path.write_text(final_txt, encoding="utf-8")
    tmp_path.replace(target_path)
    return clean_updates


def get_device_env_config() -> Dict[str, Dict[str, str]]:
    """Returns normalized primary and secondary device connection details from .env / os.environ."""
    def _build(prefix: str, default_name: str, default_model: str) -> Dict[str, str]:
        raw_name = os.environ.get(f"{prefix}_DEVICE_NAME", "").strip() or default_name
        raw_model = os.environ.get(f"{prefix}_DEVICE_MODEL", "").strip() or default_model
        raw_host = os.environ.get(f"{prefix}_DEVICE_HOST", "").strip()
        raw_port = os.environ.get(f"{prefix}_DEVICE_PORT", "").strip()
        raw_serial = os.environ.get(f"{prefix}_DEVICE_SERIAL", "").strip()

        host, port = split_host_port(raw_host, raw_port)
        if not host and raw_serial and ":" in raw_serial and not raw_serial.startswith("adb-"):
            host, port = split_host_port(raw_serial, port)
        address = f"{host}:{port}" if (host and port) else (raw_serial or host)
        serial = raw_serial or address
        return {
            "name": raw_name,
            "model": raw_model,
            "host": host,
            "port": port,
            "serial": serial,
            "address": address,
        }

    return {
        "primary": _build("PRIMARY", "Pixel 8 Pro", "pixel_8"),
        "secondary": _build("SECONDARY", "Pixel 10 Pro XL", "pixel_10"),
    }


def update_device_env_config(
    role: str,
    *,
    name: Optional[str] = None,
    model: Optional[str] = None,
    host: Optional[str] = None,
    port: Optional[str] = None,
    serial: Optional[str] = None,
    persist_env: bool = True,
    env_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Updates primary or secondary device connection details in memory and optionally persists to root `.env`."""
    global PRIMARY_DEVICE_NAME, PRIMARY_DEVICE_MODEL, PRIMARY_DEVICE_HOST, PRIMARY_DEVICE_PORT, PRIMARY_DEVICE_SERIAL
    global SECONDARY_DEVICE_NAME, SECONDARY_DEVICE_MODEL, SECONDARY_DEVICE_HOST, SECONDARY_DEVICE_PORT, SECONDARY_DEVICE_SERIAL

    norm_role = "secondary" if str(role or "").strip().lower() in ("secondary", "pixel_10", "p10", "monitor") else "primary"
    prefix = "SECONDARY" if norm_role == "secondary" else "PRIMARY"
    current = get_device_env_config()[norm_role]

    next_name = str(name).strip() if name is not None else current["name"]
    next_model = str(model).strip() if model is not None else current["model"]

    raw_host = str(host).strip() if host is not None else current["host"]
    raw_port = str(port).strip() if port is not None else current["port"]
    next_host, next_port = split_host_port(raw_host, raw_port)

    if serial is not None:
        next_serial = str(serial).strip()
        if next_serial and ":" in next_serial and not next_serial.startswith("adb-") and not next_host:
            next_host, next_port = split_host_port(next_serial, next_port)
        elif next_host and next_port and (not next_serial or (":" in next_serial and not next_serial.startswith("adb-"))):
            next_serial = f"{next_host}:{next_port}"
    else:
        if next_host and next_port:
            next_serial = f"{next_host}:{next_port}"
        elif host is not None and not next_host:
            next_serial = ""
        else:
            next_serial = current["serial"]

    updates = {
        f"{prefix}_DEVICE_NAME": next_name,
        f"{prefix}_DEVICE_MODEL": next_model,
        f"{prefix}_DEVICE_HOST": next_host,
        f"{prefix}_DEVICE_PORT": next_port,
        f"{prefix}_DEVICE_SERIAL": next_serial,
    }

    if persist_env:
        upsert_env_vars(updates, env_path=env_path)
    else:
        for k, v in updates.items():
            os.environ[k] = v

    if norm_role == "primary":
        PRIMARY_DEVICE_NAME = next_name
        PRIMARY_DEVICE_MODEL = next_model
        PRIMARY_DEVICE_HOST = next_host
        PRIMARY_DEVICE_PORT = next_port
        PRIMARY_DEVICE_SERIAL = next_serial
    else:
        SECONDARY_DEVICE_NAME = next_name
        SECONDARY_DEVICE_MODEL = next_model
        SECONDARY_DEVICE_HOST = next_host
        SECONDARY_DEVICE_PORT = next_port
        SECONDARY_DEVICE_SERIAL = next_serial

    return {
        "role": norm_role,
        "saved_to_env": bool(persist_env),
        "env_keys": list(updates.keys()),
        "device": get_device_env_config()[norm_role],
        "all_devices": get_device_env_config(),
    }

def update_config(
    api_key: Optional[str] = None,
    auto_enter_pin: Optional[bool] = None,
    device_pin: Optional[str] = None,
    teams_pin: Optional[str] = None,
    phone_unlock_pin: Optional[str] = None,
) -> None:
    global GEMINI_API_KEY, AUTO_ENTER_PIN, DEVICE_PIN, TEAMS_PIN, PHONE_UNLOCK_PIN
    if api_key is not None:
        GEMINI_API_KEY = api_key.strip()
    if auto_enter_pin is not None:
        AUTO_ENTER_PIN = bool(auto_enter_pin)
    effective_teams_pin = teams_pin if teams_pin is not None else device_pin
    if effective_teams_pin is not None:
        clean_pin = effective_teams_pin.strip()
        DEVICE_PIN = clean_pin
        TEAMS_PIN = clean_pin
        os.environ["DEVICE_PIN"] = clean_pin
        os.environ["TEAMS_PIN"] = clean_pin
        try:
            env_path = PROJECT_ROOT / ".env"
            if env_path.exists():
                env_txt = env_path.read_text(encoding="utf-8")
                import re
                if re.search(r"^DEVICE_PIN=", env_txt, flags=re.MULTILINE):
                    env_txt = re.sub(r"^DEVICE_PIN=.*$", f"DEVICE_PIN={clean_pin}", env_txt, flags=re.MULTILINE)
                else:
                    env_txt = env_txt.rstrip() + f"\nDEVICE_PIN={clean_pin}\n"
                if re.search(r"^TEAMS_PIN=", env_txt, flags=re.MULTILINE):
                    env_txt = re.sub(r"^TEAMS_PIN=.*$", f"TEAMS_PIN={clean_pin}", env_txt, flags=re.MULTILINE)
                else:
                    env_txt = env_txt.rstrip() + f"\nTEAMS_PIN={clean_pin}\n"
                env_path.write_text(env_txt, encoding="utf-8")
        except Exception:
            pass
    if phone_unlock_pin is not None and phone_unlock_pin.strip():
        PHONE_UNLOCK_PIN = phone_unlock_pin.strip()
        os.environ["PHONE_UNLOCK_PIN"] = PHONE_UNLOCK_PIN
        try:
            env_path = PROJECT_ROOT / ".env"
            if env_path.exists():
                env_txt = env_path.read_text(encoding="utf-8")
                import re
                if re.search(r"^PHONE_UNLOCK_PIN=", env_txt, flags=re.MULTILINE):
                    env_txt = re.sub(r"^PHONE_UNLOCK_PIN=.*$", f"PHONE_UNLOCK_PIN={PHONE_UNLOCK_PIN}", env_txt, flags=re.MULTILINE)
                else:
                    env_txt = env_txt.rstrip() + f"\nPHONE_UNLOCK_PIN={PHONE_UNLOCK_PIN}\n"
                env_path.write_text(env_txt, encoding="utf-8")
        except Exception:
            pass
    try:
        data = {
            "api_key": GEMINI_API_KEY,
            "auto_enter_pin": AUTO_ENTER_PIN,
            "device_pin": DEVICE_PIN,
            "teams_pin": TEAMS_PIN,
            "phone_unlock_pin": PHONE_UNLOCK_PIN,
        }
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
    except Exception as e:
        print(f"Error persisting config: {e}")

def get_candidate_models() -> List[str]:
    return [GEMINI_PRIMARY_MODEL] + [fb for fb in GEMINI_FALLBACK_MODELS if fb != GEMINI_PRIMARY_MODEL]

def get_api_key_preview(key: str = None) -> str:
    k = GEMINI_API_KEY if key is None else key
    return f"{k[:6]}...{k[-4:]}" if len(k) > 10 else ("Set" if k else "Missing")
