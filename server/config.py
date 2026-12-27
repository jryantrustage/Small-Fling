"""Rehydrate Server Configuration Module."""
import os, json
from pathlib import Path
from typing import List, Optional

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
