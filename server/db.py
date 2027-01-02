import atexit, hashlib, sqlite3, json, re, threading, time, uuid, weakref
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List, Optional, Tuple

import config

_LEGACY_DB_PATH = Path(__file__).parent / "data" / "matrix_capture.db"
DATA_DIR, FRAMES_DIR = config.DATA_DIR, config.FRAMES_DIR
_LEGACY_STORAGE_DB_PATH = DATA_DIR / "matrix_capture.db"
DB_PATH = DATA_DIR / "rehydrate.db"

def _ensure_storage_db_migrated():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if DB_PATH.exists() and DB_PATH.stat().st_size >= 4096:
        return
    for legacy_src in (_LEGACY_STORAGE_DB_PATH, _LEGACY_DB_PATH):
        if legacy_src.exists() and legacy_src.stat().st_size > 4096:
            try:
                src = sqlite3.connect(str(legacy_src), timeout=10.0)
                dst = sqlite3.connect(str(DB_PATH), timeout=10.0)
                with dst:
                    src.backup(dst)
                dst.close()
                src.close()
                return
            except Exception:
                import shutil
                shutil.copy2(str(legacy_src), str(DB_PATH))
                return

_ensure_storage_db_migrated()

_ENSURED_DIRS: set[str] = set()
_WAL_INITIALIZED_PATHS: set[str] = set()
_thread_local = threading.local()
_pool_lock = threading.Lock()
_live_pooled_conns: "weakref.WeakSet[_PooledSQLiteConnection]" = weakref.WeakSet()


class _PooledSQLiteConnection(sqlite3.Connection):
    """
    Thread-local reusable SQLite connection with re-entrant transaction context management.
    Eliminates per-query unclosed sqlite3.Connection leaks (~0.5MB/call native WAL/cache growth)
    and ~40ms Windows connection-open + PRAGMA event-loop stalls.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._tx_depth = 0
        self._is_closed = False

    def __enter__(self):
        self._tx_depth += 1
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self._tx_depth = max(0, self._tx_depth - 1)
        if self._is_closed:
            return False
        try:
            if exc_type is not None:
                self.rollback()
            elif self._tx_depth == 0:
                for _c_att in range(6):
                    try:
                        self.commit()
                        break
                    except sqlite3.OperationalError as _c_err:
                        _em = str(_c_err).lower()
                        if ("locked" in _em or "busy" in _em) and _c_att < 5:
                            time.sleep(0.1 * (2 ** _c_att))
                            continue
                        raise
        except sqlite3.Error:
            pass
        return False

    def close(self):
        if not self._is_closed:
            self._is_closed = True
            self._tx_depth = 0
            try:
                super().close()
            except sqlite3.Error:
                pass


def close_thread_connection() -> None:
    """Close and clear the current thread's cached SQLite connection (if any)."""
    conn = getattr(_thread_local, "conn", None)
    _thread_local.conn = None
    _thread_local.db_key = None
    try:
        from services.session_db_manager import session_db_manager
        session_db_manager.close_all()
    except Exception:
        pass
    if conn is not None:
        conn.close()


def close_all_connections() -> None:
    """Close all live pooled SQLite connections across threads (called on shutdown / tests)."""
    with _pool_lock:
        conns = list(_live_pooled_conns)
        _live_pooled_conns.clear()
    for conn in conns:
        try:
            conn.close()
        except Exception:
            pass
    _thread_local.conn = None
    _thread_local.db_key = None
    try:
        from services.session_db_manager import session_db_manager
        session_db_manager.close_all()
    except Exception:
        pass


atexit.register(close_all_connections)


def _ensure_dir_once(d: Path) -> None:
    key = str(d)
    if key in _ENSURED_DIRS:
        return
    d.mkdir(parents=True, exist_ok=True)
    _ENSURED_DIRS.add(key)


def get_connection() -> sqlite3.Connection:
    _ensure_dir_once(DATA_DIR)
    _ensure_dir_once(FRAMES_DIR)
    db_parent = DB_PATH.parent
    if db_parent != DATA_DIR:
        _ensure_dir_once(db_parent)
    db_key = str(DB_PATH)

    existing = getattr(_thread_local, "conn", None)
    existing_key = getattr(_thread_local, "db_key", None)
    if existing is not None and not getattr(existing, "_is_closed", False):
        if existing_key == db_key:
            return existing
        # DB_PATH changed (e.g. isolated test fixture) — close stale handle cleanly
        existing.close()
        _thread_local.conn = None
        _thread_local.db_key = None

    conn = sqlite3.connect(db_key, timeout=30.0, factory=_PooledSQLiteConnection)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout=30000;")
    if db_key not in _WAL_INITIALIZED_PATHS:
        conn.execute("PRAGMA journal_mode=WAL;")
        _WAL_INITIALIZED_PATHS.add(db_key)
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA cache_size=-4000;")
    _thread_local.conn = conn
    _thread_local.db_key = db_key
    with _pool_lock:
        _live_pooled_conns.add(conn)
    return conn

def _execute(sql: str, params: tuple = (), commit: bool = True, fetchone: bool = False, fetchall: bool = False):
    with get_connection() as conn:
        c = conn.cursor(); c.execute(sql, params)
        res = c.fetchone() if fetchone else (c.fetchall() if fetchall else c.rowcount)
        if commit: conn.commit()
        return res


_PROJECT_WITH_COUNTS_SELECT = """
    SELECT p.*,
        (SELECT COUNT(*) FROM frames f WHERE f.project_id = p.id) as frame_count,
        (SELECT COUNT(*) FROM frames f WHERE f.project_id = p.id AND f.status = 'processed') as processed_frame_count,
        (SELECT MAX(f.bottom_line) FROM frames f WHERE f.project_id = p.id) as captured_frame_max_line,
        (SELECT COUNT(*) FROM document_lines l WHERE l.project_id = p.id) as line_count,
        (SELECT COUNT(*) FROM document_lines l WHERE l.project_id = p.id AND l.is_verified = 1) as verified_line_count,
        (SELECT MIN(l.line_number) FROM document_lines l WHERE l.project_id = p.id) as min_line,
        (SELECT MAX(l.line_number) FROM document_lines l WHERE l.project_id = p.id) as max_line
    FROM projects p
"""

_FRAME_COLS_NO_BOXES = (
    "frame_id, project_id, filename, top_line, bottom_line, page_index, "
    "file_size, status, extracted_line_count, custom_offset_y, "
    "token_usage_json, model_used, created_at, arrow_count, "
    "viewport_hash, content_hash, wrap_telemetry_json"
)


def _safe_json_loads(raw: Any, default: Any):
    if not raw:
        return default.copy() if isinstance(default, (dict, list)) else default
    try:
        parsed = json.loads(raw)
    except Exception:
        return default.copy() if isinstance(default, (dict, list)) else default
    if isinstance(default, dict) and not isinstance(parsed, dict):
        return {}
    if isinstance(default, list) and not isinstance(parsed, list):
        return []
    return parsed


def _execute_with_schema_retry(conn: sqlite3.Connection, sql: str, params: tuple = ()) -> sqlite3.Cursor:
    c = conn.cursor()
    try:
        c.execute(sql, params)
    except sqlite3.OperationalError:
        init_db()
        c = conn.cursor()
        c.execute(sql, params)
    return c


def _hydrate_frame_row(row: Any, include_boxes: bool = False) -> Dict[str, Any]:
    d = dict(row)
    d["token_usage"] = _safe_json_loads(d.pop("token_usage_json", None), {})
    wt_obj = _safe_json_loads(d.pop("wrap_telemetry_json", None), {})
    d["wrap_telemetry"] = wt_obj if wt_obj else None
    if include_boxes:
        d["bounding_boxes"] = _safe_json_loads(d.pop("bounding_boxes_json", None), {})
    return d


def _delete_by_line_numbers(
    cursor: sqlite3.Cursor,
    project_id: str,
    line_numbers: List[int],
    chunk_size: int = 500,
) -> None:
    if not project_id or not line_numbers:
        return
    nums = [int(ln) for ln in line_numbers]
    for i in range(0, len(nums), chunk_size):
        chunk = nums[i:i + chunk_size]
        placeholders = ",".join("?" * len(chunk))
        cursor.execute(
            f"DELETE FROM document_lines WHERE project_id = ? AND line_number IN ({placeholders});",
            [project_id] + chunk,
        )

def init_db():
    with get_connection() as conn:
        c = conn.cursor()
        c.executescript("""
        CREATE TABLE IF NOT EXISTS projects (id TEXT PRIMARY KEY, name TEXT NOT NULL, description TEXT DEFAULT '', target_total_lines INTEGER DEFAULT 0, status TEXT DEFAULT 'active', is_active INTEGER DEFAULT 0, created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS frames (frame_id TEXT PRIMARY KEY, project_id TEXT NOT NULL, filename TEXT NOT NULL, top_line INTEGER NOT NULL, bottom_line INTEGER NOT NULL, page_index INTEGER NOT NULL, file_size INTEGER DEFAULT 0, status TEXT DEFAULT 'processed', extracted_line_count INTEGER DEFAULT 0, custom_offset_y REAL DEFAULT 0.0, token_usage_json TEXT DEFAULT '{}', bounding_boxes_json TEXT DEFAULT '{}', model_used TEXT DEFAULT '', created_at TEXT NOT NULL, FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE);
        CREATE TABLE IF NOT EXISTS document_lines (project_id TEXT NOT NULL, line_number INTEGER NOT NULL, line_text TEXT NOT NULL, confidence REAL DEFAULT 1.0, frame_id TEXT DEFAULT '', is_verified INTEGER DEFAULT 0, updated_at TEXT NOT NULL, PRIMARY KEY (project_id, line_number), FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE);
        CREATE TABLE IF NOT EXISTS project_reference_lines (project_id TEXT NOT NULL, line_number INTEGER NOT NULL, text_content TEXT NOT NULL, PRIMARY KEY (project_id, line_number));
        CREATE TABLE IF NOT EXISTS vfs_files (
            project_id TEXT NOT NULL,
            path TEXT NOT NULL,
            normalized_path TEXT DEFAULT '',
            ext TEXT DEFAULT '',
            content TEXT DEFAULT '',
            start_md_line INTEGER DEFAULT 0,
            end_md_line INTEGER DEFAULT 0,
            expected_lines INTEGER DEFAULT 0,
            actual_lines INTEGER DEFAULT 0,
            expected_chars INTEGER DEFAULT 0,
            actual_chars INTEGER DEFAULT 0,
            tag_status TEXT DEFAULT 'verified',
            source_frame_ids_json TEXT DEFAULT '[]',
            metadata_json TEXT DEFAULT '{}',
            updated_at TEXT NOT NULL,
            PRIMARY KEY (project_id, path),
            FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS project_telemetry (project_id TEXT PRIMARY KEY, telemetry_json TEXT DEFAULT '{}', token_stats_json TEXT DEFAULT '{}', updated_at TEXT NOT NULL, FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE);
        CREATE TABLE IF NOT EXISTS device_profiles (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            display_name TEXT DEFAULT '',
            model_name TEXT DEFAULT '',
            manufacturer TEXT DEFAULT '',
            serial TEXT DEFAULT '',
            target_dpi INTEGER DEFAULT 220,
            display_width INTEGER DEFAULT 1920,
            display_height INTEGER DEFAULT 1080,
            display_id INTEGER DEFAULT 0,
            lines_per_page INTEGER DEFAULT 49,
            step_size INTEGER DEFAULT 48,
            scroll_padding_lines INTEGER DEFAULT 4,
            arrow_count_init INTEGER DEFAULT 56,
            arrow_count_step INTEGER DEFAULT 28,
            settle_delay_ms INTEGER DEFAULT 50,
            hid_config_json TEXT DEFAULT '{}',
            is_active INTEGER DEFAULT 0,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        """)
        # Ensure device-specific enforcement columns exist
        existing_cols = {row["name"] for row in c.execute("PRAGMA table_info(projects);").fetchall()}
        columns_to_add = [
            ("device_model", "TEXT DEFAULT 'pixel_8'"),
            ("device_name", "TEXT DEFAULT ''"),
            ("device_serial", "TEXT DEFAULT ''"),
            ("target_dpi", "INTEGER DEFAULT 220"),
            ("display_width", "INTEGER DEFAULT 1920"),
            ("display_height", "INTEGER DEFAULT 1080"),
            ("display_id", "INTEGER DEFAULT 0"),
            ("lines_per_page", "INTEGER DEFAULT 49"),
            ("step_size", "INTEGER DEFAULT 48"),
            ("scroll_padding_lines", "INTEGER DEFAULT 4"),
            ("arrow_count_init", "INTEGER DEFAULT 56"),
            ("arrow_count_step", "INTEGER DEFAULT 28"),
            ("settle_delay_ms", "INTEGER DEFAULT 50"),
            ("lock_device", "INTEGER DEFAULT 0"),
            ("hid_config_json", "TEXT DEFAULT '{}'"),
            ("project_download_count", "INTEGER DEFAULT 0"),
            ("markdown_download_count", "INTEGER DEFAULT 0"),
            ("bundle_id", "TEXT DEFAULT ''"),
            ("bundle_name", "TEXT DEFAULT ''"),
            ("part_number", "INTEGER DEFAULT 0"),
            ("total_parts", "INTEGER DEFAULT 0"),
            ("part_file_name", "TEXT DEFAULT ''"),
            ("declared_files_in_part", "INTEGER DEFAULT 0"),
            ("total_project_files", "INTEGER DEFAULT 0"),
            ("declared_part_size_kb", "REAL DEFAULT 0.0"),
            ("declared_part_size_bytes", "INTEGER DEFAULT 0"),
            ("declared_part_lines", "INTEGER DEFAULT 0"),
            ("declared_part_chars", "INTEGER DEFAULT 0"),
            ("part_header_json", "TEXT DEFAULT '{}'"),
            ("codescan_index_json", "TEXT DEFAULT '[]'"),
            ("directory_structure_json", "TEXT DEFAULT '{}'"),
            ("p0_verification_json", "TEXT DEFAULT '{}'"),
            ("tech_stack_folder", "TEXT DEFAULT ''"),
            ("stack_part_number", "INTEGER DEFAULT 0"),
            ("stack_total_parts", "INTEGER DEFAULT 0"),
            ("category_folder", "TEXT DEFAULT ''"),
            ("session_id", "TEXT DEFAULT 'default'"),
        ]
        for col_name, col_def in columns_to_add:
            if col_name not in existing_cols:
                c.execute(f"ALTER TABLE projects ADD COLUMN {col_name} {col_def};")

        # Also ensure scroll_padding_lines column exists on device_profiles if table was created earlier
        prof_cols = {row["name"] for row in c.execute("PRAGMA table_info(device_profiles);").fetchall()}
        if "scroll_padding_lines" not in prof_cols:
            c.execute("ALTER TABLE device_profiles ADD COLUMN scroll_padding_lines INTEGER DEFAULT 4;")

        # Ensure arrow_count, viewport_hash, and content_hash columns exist on frames table
        frame_cols = {row["name"] for row in c.execute("PRAGMA table_info(frames);").fetchall()}
        if "arrow_count" not in frame_cols:
            c.execute("ALTER TABLE frames ADD COLUMN arrow_count INTEGER DEFAULT 0;")
        if "viewport_hash" not in frame_cols:
            c.execute("ALTER TABLE frames ADD COLUMN viewport_hash TEXT DEFAULT '';")
        if "content_hash" not in frame_cols:
            c.execute("ALTER TABLE frames ADD COLUMN content_hash TEXT DEFAULT '';")
        if "wrap_telemetry_json" not in frame_cols:
            c.execute("ALTER TABLE frames ADD COLUMN wrap_telemetry_json TEXT DEFAULT '';")

        # Seed default editable templates in device_profiles if none exist
        if c.execute("SELECT COUNT(*) FROM device_profiles;").fetchone()[0] == 0:
            now = datetime.now().isoformat()
            default_hid_json = json.dumps({
                "ctrl_keycode": 113,
                "home_keycode": 122,
                "end_keycode": 123,
                "down_keycode": 20,
                "settle_delay_ms": 50,
                "key_repeat_delay_ms": 15,
                "dispatch_method": "accelerated_batch",
                "scroll_padding_lines": 4,
                "arrow_count_init": 56,
                "arrow_count_step": 28
            })
            c.execute("""
            INSERT INTO device_profiles VALUES
            ('prof_pixel_8', 'Pixel 8 Pro', 'Pixel 8 Pro (1080p @ 220 DPI)', 'pixel_8', 'Google', '', 220, 1920, 1080, 0, 24, 28, 4, 56, 28, 50, ?, 1, ?, ?),
            ('prof_pixel_10', 'Pixel 10 Pro XL', 'Pixel 10 Pro XL (1080p @ 220 DPI)', 'pixel_10', 'Google', '', 220, 1920, 1080, 0, 24, 28, 4, 56, 28, 50, ?, 0, ?, ?);
            """, (default_hid_json, now, now, default_hid_json, now, now))

        # Multi-session concurrency table
        c.execute("""
        CREATE TABLE IF NOT EXISTS sessions (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            active_project_id TEXT DEFAULT '',
            device_model TEXT DEFAULT 'pixel_8',
            device_serial TEXT DEFAULT '',
            created_at TEXT NOT NULL,
            last_active_at TEXT NOT NULL
        );
        """)

        # Performance indexes for frequent /api/projects, /api/telemetry, and /api/dag/status counts
        c.execute("CREATE INDEX IF NOT EXISTS idx_frames_project_id ON frames(project_id);")
        c.execute("CREATE INDEX IF NOT EXISTS idx_document_lines_project_verified ON document_lines(project_id, is_verified);")

        # Persistent OneDrive Markdowns multi-root sync snapshot cache (`ficus-platform`, `Internal open source`, etc.)
        _ensure_onedrive_sync_snapshots_table(conn)

        # Clean up any legacy default project and orphaned frames
        c.execute("DELETE FROM projects WHERE id = 'proj_default';")
        conn.commit()
        # Ensure additive upgrades on platform master store tables (e.g., last_verified_scan_id, scan_id)
        # BEFORE re-applying changed SQL scripts so CREATE INDEX statements on upgraded columns succeed cleanly.
        try:
            _ensure_platform_master_store_tables(conn)
        except Exception as _pm_err:
            print(f"[db.init_db] Platform master store bootstrap note: {_pm_err}")
        # Apply idempotent SQL-backed DAG schema & seed scripts from sql-scripts/
        try:
            from services.dag_catalog_service import ensure_dag_catalog_initialized
            ensure_dag_catalog_initialized(conn=conn)
        except Exception as _dag_sql_err:
            print(f"[db.init_db] DAG sql-scripts bootstrap note: {_dag_sql_err}")


def upsert_session_row(
    session_id: str,
    name: str,
    active_project_id: str = "",
    device_model: str = "pixel_8",
    device_serial: str = "",
    created_at: Optional[str] = None,
    last_active_at: Optional[str] = None,
) -> None:
    if not session_id:
        return
    now = datetime.now().isoformat()
    with get_connection() as conn:
        _execute_with_schema_retry(
            conn,
            """
            INSERT INTO sessions (id, name, active_project_id, device_model, device_serial, created_at, last_active_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                name = excluded.name,
                active_project_id = excluded.active_project_id,
                device_model = excluded.device_model,
                device_serial = excluded.device_serial,
                last_active_at = excluded.last_active_at;
            """,
            (
                session_id,
                name or session_id,
                active_project_id or "",
                device_model or "pixel_8",
                device_serial or "",
                created_at or now,
                last_active_at or now,
            ),
        )
        conn.commit()


def list_session_rows() -> List[Dict[str, Any]]:
    try:
        rows = _execute("SELECT * FROM sessions ORDER BY created_at ASC;", fetchall=True)
        return [dict(r) for r in rows]
    except sqlite3.OperationalError:
        return []


def delete_session_row(session_id: str) -> bool:
    if not session_id:
        return False
    try:
        with get_connection() as conn:
            c = conn.cursor()
            c.execute("DELETE FROM sessions WHERE id = ?;", (session_id,))
            conn.commit()
            return c.rowcount > 0
    except sqlite3.OperationalError:
        return False

def get_device_profiles() -> List[Dict[str, Any]]:
    rows = _execute("SELECT * FROM device_profiles ORDER BY is_active DESC, updated_at DESC;", fetchall=True)
    result = []
    for r in rows:
        d = dict(r)
        d["hid_config"] = _safe_json_loads(d.get("hid_config_json"), {})
        result.append(d)
    return result

def get_device_profile(profile_id: str) -> Optional[Dict[str, Any]]:
    row = _execute("SELECT * FROM device_profiles WHERE id = ?;", (profile_id,), fetchone=True)
    if not row:
        return None
    d = dict(row)
    d["hid_config"] = _safe_json_loads(d.get("hid_config_json"), {})
    return d

def upsert_device_profile(data: Dict[str, Any]) -> Dict[str, Any]:
    prof_id = data.get("id") or f"prof_{int(datetime.now().timestamp())}_{abs(hash(data.get('name', 'dev'))) % 1000}"
    name = data.get("name") or data.get("display_name") or "Custom Device Profile"
    disp_name = data.get("display_name") or name
    model = (data.get("model_name") or data.get("device_model") or "").strip().lower()
    mfg = data.get("manufacturer") or "Android"
    serial = data.get("serial") or ""
    dpi = int(data.get("target_dpi") or 220)
    width = int(data.get("display_width") or 1920)
    height = int(data.get("display_height") or 1080)
    disp_id = int(data.get("display_id") or 0)
    lpp = int(data.get("lines_per_page") or 49)
    scroll_pad = int(data.get("scroll_padding_lines") if data.get("scroll_padding_lines") is not None else 4)
    step = int(data.get("step_size") or (lpp + scroll_pad))
    arr_step = int(data.get("arrow_count_step") or step)
    arr_init = int(data.get("arrow_count_init") or (arr_step * 2))
    settle = int(data.get("settle_delay_ms") or 50)
    hid_raw = data.get("hid_config") or data.get("hid_config_json") or {}
    if isinstance(hid_raw, dict):
        hid_raw.setdefault("scroll_padding_lines", scroll_pad)
        hid_raw.setdefault("arrow_count_init", arr_init)
        hid_raw.setdefault("arrow_count_step", arr_step)
    hid_json = json.dumps(hid_raw) if isinstance(hid_raw, dict) else str(hid_raw)
    is_active = 1 if data.get("is_active") else 0
    now = datetime.now().isoformat()

    with get_connection() as conn:
        c = conn.cursor()
        if is_active:
            c.execute("UPDATE device_profiles SET is_active = 0;")
        c.execute("""
        INSERT INTO device_profiles (
            id, name, display_name, model_name, manufacturer, serial, target_dpi,
            display_width, display_height, display_id, lines_per_page, step_size,
            scroll_padding_lines, arrow_count_init, arrow_count_step, settle_delay_ms, hid_config_json,
            is_active, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(id) DO UPDATE SET
            name=excluded.name, display_name=excluded.display_name, model_name=excluded.model_name,
            manufacturer=excluded.manufacturer, serial=excluded.serial, target_dpi=excluded.target_dpi,
            display_width=excluded.display_width, display_height=excluded.display_height, display_id=excluded.display_id,
            lines_per_page=excluded.lines_per_page, step_size=excluded.step_size,
            scroll_padding_lines=excluded.scroll_padding_lines,
            arrow_count_init=excluded.arrow_count_init, arrow_count_step=excluded.arrow_count_step,
            settle_delay_ms=excluded.settle_delay_ms, hid_config_json=excluded.hid_config_json,
            is_active=excluded.is_active, updated_at=excluded.updated_at;
        """, (
            prof_id, name, disp_name, model, mfg, serial, dpi, width, height, disp_id,
            lpp, step, scroll_pad, arr_init, arr_step, settle, hid_json, is_active, now, now
        ))
        conn.commit()
    return get_device_profile(prof_id) or {}

def delete_device_profile(profile_id: str) -> bool:
    with get_connection() as conn:
        c = conn.cursor()
        c.execute("DELETE FROM device_profiles WHERE id = ?;", (profile_id,))
        conn.commit()
        return c.rowcount > 0

BUNDLES_DIR = DATA_DIR.parent / "storage" / "bundles"
EXPORTS_DIR = DATA_DIR.parent / "storage" / "exports"

def _bundle_stems_match(a: Any, b: Any) -> bool:
    """Returns True only when two non-empty bundle/project/file identifiers refer to the same bundle."""
    import re
    from alignment_engine import split_bundle_and_tech_stack

    def _stem(raw: Any) -> str:
        s = str(raw or "").strip()
        if not s:
            return ""
        s = re.sub(r"\.(?:md|markdown|txt)$", "", s, flags=re.IGNORECASE)
        s = re.sub(r"^bundle[_\-\s]+", "", s, flags=re.IGNORECASE)
        s = re.sub(r"[_\-\s]*(?:\(\s*)?(?:part|pt)[_\-\s#]*\d+(?:\s*(?:of|\.\.|/)\s*\d+)?(?:\s*\))?$", "", s, flags=re.IGNORECASE)
        s = s.strip(" _-.")
        if not s:
            return ""
        sp = split_bundle_and_tech_stack(s)
        s = sp.get("parent_bundle_name") or s
        s = re.sub(r"([a-zA-Z])\1{2,}", r"\1\1", s.lower())
        return re.sub(r"[^a-z0-9]+", "_", s).strip("_")

    sa = _stem(a)
    sb = _stem(b)
    if not sa or not sb:
        return False
    if sa == sb:
        return True
    ts_re = re.compile(r"(\d{2}_\d{2}_\d{2}(?:_\d{1,2}_\d{2}(?:am|pm)?)?)", re.IGNORECASE)
    m_a = ts_re.search(sa)
    m_b = ts_re.search(sb)
    if m_a and m_b and m_a.group(1).lower() != m_b.group(1).lower():
        return False
    min_len = min(len(sa), len(sb))
    if min_len >= 8 and (sa.startswith(sb) or sb.startswith(sa)):
        return True
    return sa.startswith(sb + "_") or sb.startswith(sa + "_")


def _infer_bundle_metadata(
    name: str,
    description: str = "",
    bundle_id: str = "",
    bundle_name: str = "",
    part_number: int = 0,
    total_parts: int = 0,
    part_file_name: str = "",
    tech_stack_folder: str = "",
    stack_part_number: int = 0,
    stack_total_parts: int = 0,
    category_folder: str = "",
) -> Dict[str, Any]:
    import re
    from alignment_engine import split_bundle_and_tech_stack
    raw_name = (name or "").strip()
    raw_desc = (description or "").strip()
    b_id = (bundle_id or "").strip()
    b_name = (bundle_name or "").strip()
    p_num = int(part_number or 0)
    t_parts = int(total_parts or 0)
    p_fn = (part_file_name or "").strip()
    ts_folder = (tech_stack_folder or "").strip()
    sp_num = int(stack_part_number or 0)
    st_parts = int(stack_total_parts or 0)
    cat_folder = (category_folder or "").strip()

    # Check description for "Part X of Y" or "Part X/Y"
    if t_parts <= 0 and raw_desc:
        m_tot = re.search(r"Part\s*(\d+)\s*(?:of|/)\s*(\d+)", raw_desc, re.IGNORECASE)
        if m_tot:
            if p_num <= 0:
                p_num = int(m_tot.group(1))
            t_parts = int(m_tot.group(2))

    # Extract explicit file from description if present
    desc_file = ""
    if raw_desc:
        m_df = re.search(r"([A-Za-z0-9_\-.]+_part\d+\.(?:md|markdown|txt))", raw_desc, re.IGNORECASE)
        if m_df:
            desc_file = m_df.group(1)
        else:
            m_f = re.search(r"File:\s*([^\s(|]+)", raw_desc, re.IGNORECASE)
            if m_f:
                desc_file = m_f.group(1).strip()

    candidates = [c for c in (p_fn, desc_file, raw_name) if c]
    part_pattern = re.compile(
        r"^(?P<prefix>.+?)(?:[_\-\s]+|\b)part[_\-\s]*(?P<part>\d+)(?:\s*(?:of|/)\s*(?P<total>\d+))?(?:\s*\(Imported\))?(?P<ext>\.md|\.markdown|\.txt)?$",
        re.IGNORECASE
    )

    matched_prefix = ""
    file_part_num = 0
    for cand in candidates:
        clean_cand = re.sub(r"\s*\(Imported\)\s*$", "", cand.strip(), flags=re.IGNORECASE)
        m = part_pattern.match(clean_cand)
        if m:
            matched_prefix = (m.group("prefix") or "").strip(" _-.")
            file_part_num = int(m.group("part"))
            if p_num <= 0:
                p_num = file_part_num
            if t_parts <= 0 and m.group("total"):
                t_parts = int(m.group("total"))
            if not p_fn:
                ext = m.group("ext") or ".md"
                safe_pfx = re.sub(r"\s+", "_", matched_prefix)
                p_fn = f"{safe_pfx}_part{file_part_num}{ext}"
            break

    # Detect tech-stack subfolder suffix (e.g. DIXUI_impact_typescript-frontend_part1.md -> parent='DIXUI_impact', stack='typescript-frontend')
    # so ALL tech-stack folders inside a project bundle unify under ONE parent bundle_id & bundle_name!
    split_src = p_fn or matched_prefix or raw_name or b_name
    split_info = split_bundle_and_tech_stack(split_src, known_tech_stack=ts_folder or None)
    detected_stack = split_info.get("tech_stack_folder") or ts_folder
    parent_from_split = split_info.get("parent_bundle_name") or ""
    if detected_stack:
        ts_folder = detected_stack
        if sp_num <= 0:
            sp_num = file_part_num or p_num or 1
        if p_num <= 0:
            p_num = sp_num
        if st_parts <= 0 and t_parts > 0:
            st_parts = t_parts
        if parent_from_split:
            # Strip tech-stack suffix from bundle_name / bundle_id so sibling stacks share the same project bundle
            if not b_name or split_bundle_and_tech_stack(b_name, known_tech_stack=ts_folder).get("tech_stack_folder"):
                b_name = parent_from_split
            if b_id:
                bid_clean = re.sub(r"^bundle_", "", b_id, flags=re.IGNORECASE)
                if split_bundle_and_tech_stack(bid_clean, known_tech_stack=ts_folder).get("tech_stack_folder"):
                    b_id = ""

    # Cross-bundle integrity guard: if `part_file_name` / `name` parses to a concrete `_partN`
    # bundle stem (e.g. `CommonUI_develop` from `CommonUI_develop_part2.md`), NEVER let a mismatched
    # caller-supplied `bundle_name` or `bundle_id` (e.g. `DIXUI_impact` / `bundle_dixui_impact`)
    # file the part inside an unrelated bundle.
    if matched_prefix:
        file_bundle_base = parent_from_split or matched_prefix
        if b_name and not _bundle_stems_match(file_bundle_base, b_name):
            print(
                f"[db._infer_bundle_metadata] Cross-bundle mismatch prevented: "
                f"file stem '{file_bundle_base}' conflicts with bundle_name '{b_name}' — using '{file_bundle_base}'"
            )
            b_name = re.sub(r"([a-zA-Z])\1{2,}", r"\1\1", file_bundle_base)
        if b_id and not _bundle_stems_match(file_bundle_base, b_id):
            print(
                f"[db._infer_bundle_metadata] Cross-bundle mismatch prevented: "
                f"file stem '{file_bundle_base}' conflicts with bundle_id '{b_id}' — regenerating from '{file_bundle_base}'"
            )
            b_id = ""

    if matched_prefix and not b_name:
        # Normalize triple-repeated typo characters in display name if any (e.g. "commmon" -> "common")
        b_name = re.sub(r"([a-zA-Z])\1{2,}", r"\1\1", parent_from_split or matched_prefix)

    if (matched_prefix or b_name or parent_from_split) and not b_id:
        base_for_slug = b_name or parent_from_split or matched_prefix
        norm_slug = re.sub(r"([a-zA-Z])\1{2,}", r"\1\1", base_for_slug.lower())
        norm_slug = re.sub(r"[^a-z0-9]+", "_", norm_slug).strip("_")
        if norm_slug:
            b_id = f"bundle_{norm_slug}"

    if b_id and not p_fn and raw_name:
        safe_n = re.sub(r'[<>:"/\\|?*]+', "_", raw_name)
        if not safe_n.lower().endswith(".md"):
            safe_n = f"{safe_n}.md"
        p_fn = safe_n

    return {
        "bundle_id": b_id,
        "bundle_name": b_name,
        "part_number": p_num,
        "total_parts": t_parts,
        "part_file_name": p_fn,
        "tech_stack_folder": ts_folder,
        "stack_part_number": sp_num if ts_folder else (p_num if p_num > 0 else 0),
        "stack_total_parts": st_parts if ts_folder else (t_parts if t_parts > 0 else 0),
        "category_folder": cat_folder,
        "is_bundle_part": bool(b_id and p_num > 0)
    }

def _normalize_project_row(row: Any) -> Dict[str, Any]:
    d = dict(row)
    d["project_download_count"] = int(d.get("project_download_count") or 0)
    d["markdown_download_count"] = int(d.get("markdown_download_count") or 0)
    frame_cnt = int(d.get("frame_count") or 0)
    line_cnt = int(d.get("line_count") or 0)
    raw_verified = int(d.get("verified_line_count") or 0)
    verified_cnt = raw_verified if raw_verified > 0 else line_cnt
    max_ln = int(d.get("max_line") or 0)
    decl_lines = int(d.get("declared_part_lines") or 0)
    target_ln = int(d.get("target_total_lines") or 0) or decl_lines
    if target_ln > 0 and int(d.get("target_total_lines") or 0) <= 0:
        d["target_total_lines"] = target_ln
    d["frame_count"] = frame_cnt
    d["line_count"] = line_cnt
    d["verified_lines"] = verified_cnt
    d["total_lines"] = max(max_ln, line_cnt) if (max_ln > 0 or line_cnt > 0) else target_ln

    decl_files = int(d.get("declared_files_in_part") or 0)
    tot_proj_files = int(d.get("total_project_files") or 0)
    decl_size_kb = round(float(d.get("declared_part_size_kb") or 0.0), 2)
    decl_size_bytes = int(d.get("declared_part_size_bytes") or 0)
    decl_chars = int(d.get("declared_part_chars") or 0)
    part_hdr_obj = _safe_json_loads(d.get("part_header_json"), {})
    codescan_idx_list = _safe_json_loads(d.get("codescan_index_json"), [])
    dir_struct_obj = _safe_json_loads(d.get("directory_structure_json"), {})
    p0_ver_obj = _safe_json_loads(d.get("p0_verification_json"), {})

    idx_skipped = sum(1 for item in codescan_idx_list if isinstance(item, dict) and (bool(item.get("skipped")) or item.get("verification_status") == "skipped"))
    idx_matched = sum(1 for item in codescan_idx_list if isinstance(item, dict) and not item.get("skipped") and item.get("verification_status") == "matched")
    idx_mismatch = sum(1 for item in codescan_idx_list if isinstance(item, dict) and not item.get("skipped") and item.get("verification_status") == "mismatch")
    idx_pending = max(0, len(codescan_idx_list) - idx_matched - idx_mismatch - idx_skipped)

    d["declared_files_in_part"] = decl_files
    d["files_in_part"] = decl_files
    d["total_project_files"] = tot_proj_files
    d["declared_part_size_kb"] = decl_size_kb
    d["part_size_kb"] = decl_size_kb
    d["declared_part_size_bytes"] = decl_size_bytes
    d["part_size_bytes"] = decl_size_bytes
    d["declared_part_lines"] = decl_lines
    d["declared_lines"] = decl_lines
    d["declared_part_chars"] = decl_chars
    d["declared_chars"] = decl_chars
    d["part_header"] = part_hdr_obj
    d["directory_structure"] = dir_struct_obj
    d["p0_verification"] = p0_ver_obj
    d["codescan_index"] = codescan_idx_list
    d["skipped_files"] = [
        str(item.get("normalized_path") or item.get("path") or item.get("short_name") or "").strip()
        for item in codescan_idx_list
        if isinstance(item, dict) and (bool(item.get("skipped")) or item.get("verification_status") == "skipped")
    ]
    d["codescan_index_summary"] = {
        "total": len(codescan_idx_list),
        "matched": idx_matched,
        "mismatch": idx_mismatch,
        "skipped": idx_skipped,
        "pending": idx_pending,
        "has_index": len(codescan_idx_list) > 0,
    }

    b_meta = _infer_bundle_metadata(
        name=d.get("name") or "",
        description=d.get("description") or "",
        bundle_id=d.get("bundle_id") or "",
        bundle_name=d.get("bundle_name") or "",
        part_number=int(d.get("part_number") or 0),
        total_parts=int(d.get("total_parts") or 0),
        part_file_name=d.get("part_file_name") or "",
        tech_stack_folder=d.get("tech_stack_folder") or str(part_hdr_obj.get("tech_stack_folder") or ""),
        stack_part_number=int(d.get("stack_part_number") or part_hdr_obj.get("stack_part_number") or 0),
        stack_total_parts=int(d.get("stack_total_parts") or part_hdr_obj.get("stack_total_parts") or 0),
        category_folder=d.get("category_folder") or str(part_hdr_obj.get("category_folder") or ""),
    )
    d.update(b_meta)
    return d

def get_active_project_raw_sqlite() -> Optional[Dict[str, Any]]:
    """Returns the globally active project from SQLite regardless of session override."""
    with get_connection() as conn:
        c = conn.cursor()
        for clause in ("WHERE p.is_active = 1 LIMIT 1;", "ORDER BY p.created_at DESC LIMIT 1;"):
            c.execute(f"{_PROJECT_WITH_COUNTS_SELECT} {clause}")
            row = c.fetchone()
            if row:
                if not row["is_active"]:
                    c.execute("UPDATE projects SET is_active = 1 WHERE id = ?;", (row["id"],))
                    conn.commit()
                return _normalize_project_row(row)
        return None


def _get_current_session_override() -> Tuple[str, Optional[str], bool]:
    try:
        from services.session_manager import get_current_session_id, session_manager
        sid = get_current_session_id()
        sess = session_manager.get_session(sid)
        return sid, (sess.active_project_id if sess is not None else None), bool(sess.detached if sess is not None else False)
    except Exception:
        return "default", None, False


def get_active_project() -> Optional[Dict[str, Any]]:
    sid, sess_pid, is_detached = _get_current_session_override()
    if is_detached:
        return None
    if sid != "default" and sess_pid:
        proj = get_project(sess_pid)
        if proj is not None:
            proj["is_active"] = 1
            return proj
        try:
            from services.session_manager import session_manager
            s = session_manager.get_session(sid)
            if s is not None:
                s.active_project_id = None
        except Exception:
            pass
    proj = get_active_project_raw_sqlite()
    if proj and sid != "default":
        try:
            from services.session_manager import session_manager
            s = session_manager.get_session(sid)
            if s is not None and s.active_project_id is None and not s.detached:
                s.active_project_id = proj["id"]
        except Exception:
            pass
    return proj


def get_projects() -> List[Dict[str, Any]]:
    sql = f"{_PROJECT_WITH_COUNTS_SELECT} ORDER BY p.created_at DESC;"
    items = [_normalize_project_row(r) for r in _execute(sql, fetchall=True)]
    sid, sess_pid, is_detached = _get_current_session_override()
    if is_detached:
        for p in items:
            p["is_active"] = 0
        return items
    if sid != "default" and sess_pid:
        if any(p.get("id") == sess_pid for p in items):
            for p in items:
                p["is_active"] = 1 if p.get("id") == sess_pid else 0
    return items

def get_project(project_id: str) -> Optional[Dict[str, Any]]:
    sql = f"{_PROJECT_WITH_COUNTS_SELECT} WHERE p.id = ?;"
    r = _execute(sql, (project_id,), fetchone=True)
    return _normalize_project_row(r) if r else None

def get_bundle_projects(bundle_id: str) -> List[Dict[str, Any]]:
    if not bundle_id:
        return []
    import re
    all_projs = get_projects()
    target_skel = re.sub(r"[li1]", "i", str(bundle_id).strip().lower())
    matched = [
        p for p in all_projs
        if p.get("bundle_id") == bundle_id
        or (
            p.get("bundle_id")
            and re.sub(r"[li1]", "i", str(p.get("bundle_id")).strip().lower()) == target_skel
        )
    ]
    matched.sort(key=lambda p: (int(p.get("part_number") or 999), p.get("created_at") or ""))
    return matched

def sync_project_part_markdown_file(project_id: str) -> Optional[Path]:
    import re
    proj = get_project(project_id)
    if not proj:
        return None
    lines_dict = get_document_lines(project_id)
    if not lines_dict:
        content = ""
    else:
        sorted_keys = sorted(lines_dict.keys())
        min_k = sorted_keys[0] if sorted_keys else 1
        max_k = sorted_keys[-1] if sorted_keys else 0
        content = "\n".join(
            lines_dict[k].get("text", "") if k in lines_dict else ""
            for k in range(min_k, max_k + 1)
        )
    raw_fn = proj.get("part_file_name") or proj.get("name") or f"{project_id}.md"
    safe_fn = re.sub(r'[<>:"/\\|?*]+', "_", raw_fn.strip())
    if not safe_fn.lower().endswith(".md"):
        safe_fn = f"{safe_fn}.md"

    written_path: Optional[Path] = None
    b_id = proj.get("bundle_id")
    if b_id:
        try:
            b_dir = BUNDLES_DIR / re.sub(r'[<>:"/\\|?*]+', "_", b_id)
            b_dir.mkdir(parents=True, exist_ok=True)
            b_path = b_dir / safe_fn
            b_path.write_text(content, encoding="utf-8")
            written_path = b_path
        except Exception:
            pass
    try:
        EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
        e_path = EXPORTS_DIR / safe_fn
        e_path.write_text(content, encoding="utf-8")
        if written_path is None:
            written_path = e_path
    except Exception:
        pass
    return written_path

_GENERIC_CATEGORY_FOLDERS = frozenset({
    "",
    "ficus-platform",
    "ficus_platform",
    "ficusplatform",
    "internal-open-source",
    "internal_open_source",
    "internalopensource",
    "markdowns",
    "onedrive",
    "documents",
    "files",
    "root",
    "default",
    "shared",
})


def _norm_folder_key(raw: Any) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(raw or "").strip().lower())


def is_specific_project_folder(folder_name: Any) -> bool:
    """Returns True when `folder_name` identifies a specific project/export folder (e.g. `Analyzer_12-23-05`),
    and False for generic shared root categories (e.g. `ficus-platform`, `internal-open-source`)."""
    raw = str(folder_name or "").strip().lower()
    norm = _norm_folder_key(raw)
    if len(norm) < 3:
        return False
    if raw in _GENERIC_CATEGORY_FOLDERS or norm in _GENERIC_CATEGORY_FOLDERS:
        return False
    return True


def find_project_ids_matching_folder_or_bundle(
    folder_names: Optional[set] = None,
    bundle_ids: Optional[set] = None,
    exclude_ids: Optional[set] = None,
) -> List[str]:
    """Finds any SQLite `projects` rows tied to the exact deleted `bundle_id`(s) or specific
    project folder name(s) (e.g. `Analyzer_12-23-05`), never touching unrelated bundles that only
    share a generic category folder like `ficus-platform`."""
    spec_folders = {_norm_folder_key(f) for f in (folder_names or set()) if is_specific_project_folder(f)}
    target_bids = {str(b).strip().lower() for b in (bundle_ids or set()) if str(b or "").strip()}
    excl = {str(e).strip() for e in (exclude_ids or set()) if str(e or "").strip()}
    if not spec_folders and not target_bids:
        return []

    matched: List[str] = []
    try:
        rows = _execute(
            "SELECT id, name, description, bundle_id, bundle_name, part_file_name, "
            "category_folder, part_header_json, p0_verification_json FROM projects;",
            fetchall=True,
        ) or []
    except sqlite3.OperationalError:
        return []

    for r in rows:
        pid = str(r["id"] or "").strip()
        if not pid or pid in excl:
            continue
        bid = str(r["bundle_id"] or "").strip().lower()
        if bid and bid in target_bids:
            matched.append(pid)
            continue
        if not spec_folders:
            continue
        # Check exact normalized match on project-specific folder/name columns or JSON blobs
        cand_fields = (
            r["category_folder"],
            r["bundle_name"],
            r["name"],
            r["part_file_name"],
        )
        if any(_norm_folder_key(v) in spec_folders for v in cand_fields if v):
            matched.append(pid)
            continue
        blob = " ".join(
            str(r[col] or "")
            for col in ("description", "part_header_json", "p0_verification_json")
        )
        blob_norm = _norm_folder_key(blob)
        if blob_norm and any(len(sf) >= 6 and sf in blob_norm for sf in spec_folders):
            matched.append(pid)
    return matched


def purge_orphaned_sqlite_records() -> Dict[str, int]:
    """Removes any orphaned rows across all project-scoped SQLite tables (`frames`, `document_lines`,
    `vfs_files`, `project_telemetry`, `project_reference_lines`), clears stale `sessions.active_project_id`
    pointers to deleted projects, and removes any orphaned frame PNGs + thumbnails on disk."""
    removed_counts: Dict[str, int] = {
        "frames": 0,
        "document_lines": 0,
        "vfs_files": 0,
        "project_telemetry": 0,
        "project_reference_lines": 0,
        "sessions_cleared": 0,
    }
    orphan_fns: List[str] = []
    with get_connection() as conn:
        c = conn.cursor()
        try:
            for r in c.execute(
                "SELECT frame_id, filename FROM frames WHERE project_id NOT IN (SELECT id FROM projects);"
            ).fetchall():
                if r["filename"]:
                    orphan_fns.append(str(r["filename"]))
                if r["frame_id"]:
                    orphan_fns.append(f"{r['frame_id']}.png")
        except sqlite3.OperationalError:
            pass
        for tbl in ("frames", "document_lines", "vfs_files", "project_telemetry", "project_reference_lines"):
            try:
                cur = c.execute(f"DELETE FROM {tbl} WHERE project_id NOT IN (SELECT id FROM projects);")
                removed_counts[tbl] = max(0, int(cur.rowcount or 0))
            except sqlite3.OperationalError:
                pass
        try:
            cur_s = c.execute(
                "UPDATE sessions SET active_project_id = '' "
                "WHERE active_project_id IS NOT NULL AND active_project_id != '' "
                "AND active_project_id NOT IN (SELECT id FROM projects);"
            )
            removed_counts["sessions_cleared"] = max(0, int(cur_s.rowcount or 0))
        except sqlite3.OperationalError:
            pass
        conn.commit()
    if orphan_fns:
        _remove_frame_files(orphan_fns, None)
    return removed_counts


def delete_bundle_projects(bundle_id: str) -> List[str]:
    import shutil, re
    parts = get_bundle_projects(bundle_id)
    deleted_ids = []
    for p in parts:
        pid = p.get("id")
        if pid and delete_project(pid):
            deleted_ids.append(pid)
    if bundle_id:
        safe_bid = re.sub(r'[<>:"/\\|?*]+', "_", bundle_id)
        for b_root in (BUNDLES_DIR, Path(__file__).resolve().parent.parent / "storage" / "bundles"):
            try:
                b_dir = b_root / safe_bid
                if b_dir.exists():
                    shutil.rmtree(b_dir, ignore_errors=True)
            except Exception:
                pass
        try:
            from services.session_db_manager import session_db_manager
            session_db_manager.delete_bundle_from_session_db(
                bundle_id,
                project_ids=deleted_ids,
                all_sessions=True,
            )
        except Exception:
            pass
    purge_orphaned_sqlite_records()
    return deleted_ids


def get_projects_by_session(session_id: str) -> List[Dict[str, Any]]:
    """Returns all SQLite projects owned by `session_id`."""
    if not session_id:
        return []
    try:
        rows = _execute(
            "SELECT * FROM projects WHERE COALESCE(NULLIF(session_id, ''), 'default') = ? ORDER BY created_at DESC;",
            (session_id,),
            fetchall=True,
        )
        return [dict(r) for r in rows]
    except Exception:
        return []

def increment_project_download_count(project_id: str, download_type: str = "project") -> Optional[Dict[str, Any]]:
    if not project_id:
        return None
    col = "markdown_download_count" if download_type == "markdown" else "project_download_count"
    now = datetime.now().isoformat()
    with get_connection() as conn:
        _execute_with_schema_retry(
            conn,
            f"UPDATE projects SET {col} = COALESCE({col}, 0) + 1, updated_at = ? WHERE id = ?;",
            (now, project_id),
        )
        conn.commit()
    return get_project(project_id)

def create_project(
    name: str,
    description: str = "",
    target_total_lines: int = 0,
    device_model: str = "pixel_8",
    device_name: str = "",
    device_serial: str = "",
    target_dpi: int = 220,
    display_width: int = 1920,
    display_height: int = 1080,
    display_id: int = 0,
    lines_per_page: int = 49,
    step_size: int = 48,
    scroll_padding_lines: int = 4,
    arrow_count_init: int = 56,
    arrow_count_step: int = 28,
    settle_delay_ms: int = 50,
    lock_device: bool = False,
    hid_config_json: str = "{}",
    bundle_id: str = "",
    bundle_name: str = "",
    part_number: int = 0,
    total_parts: int = 0,
    part_file_name: str = "",
    tech_stack_folder: str = "",
    stack_part_number: int = 0,
    stack_total_parts: int = 0,
    category_folder: str = "",
) -> Dict[str, Any]:
    now, pid = datetime.now().isoformat(), f"proj_{int(datetime.now().timestamp() * 1000)}_{abs(hash(name)) % 10000}"
    b_meta = _infer_bundle_metadata(
        name=name,
        description=description,
        bundle_id=bundle_id,
        bundle_name=bundle_name,
        part_number=part_number,
        total_parts=total_parts,
        part_file_name=part_file_name,
        tech_stack_folder=tech_stack_folder,
        stack_part_number=stack_part_number,
        stack_total_parts=stack_total_parts,
        category_folder=category_folder,
    )
    sid, _, _ = _get_current_session_override()
    with get_connection() as conn:
        c = conn.cursor()
        has_any_active = bool(c.execute("SELECT 1 FROM projects WHERE is_active = 1 LIMIT 1;").fetchone())
        should_set_global_active = (sid == "default") or (not has_any_active)
        if should_set_global_active:
            c.execute("UPDATE projects SET is_active = 0;")
        c.execute(
            """INSERT INTO projects (
                id, name, description, target_total_lines, status, is_active, created_at, updated_at,
                device_model, device_name, device_serial, target_dpi, display_width, display_height, display_id,
                lines_per_page, step_size, scroll_padding_lines, arrow_count_init, arrow_count_step, settle_delay_ms, lock_device, hid_config_json,
                bundle_id, bundle_name, part_number, total_parts, part_file_name,
                tech_stack_folder, stack_part_number, stack_total_parts, category_folder, session_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);""",
            (
                pid, name.strip(), description.strip(), target_total_lines, "active", 1 if should_set_global_active else 0, now, now,
                (device_model or "pixel_8").strip().lower(),
                (device_name or "").strip(),
                (device_serial or "").strip(),
                int(target_dpi or 220),
                int(display_width or 1920),
                int(display_height or 1080),
                int(display_id or 0),
                int(lines_per_page or 49),
                int(step_size or 48),
                int(scroll_padding_lines if scroll_padding_lines is not None else 4),
                int(arrow_count_init or 56),
                int(arrow_count_step or 28),
                int(settle_delay_ms or 50),
                1 if lock_device else 0,
                hid_config_json or "{}",
                b_meta["bundle_id"],
                b_meta["bundle_name"],
                b_meta["part_number"],
                b_meta["total_parts"],
                b_meta["part_file_name"],
                b_meta["tech_stack_folder"],
                b_meta["stack_part_number"],
                b_meta["stack_total_parts"],
                b_meta["category_folder"],
                sid,
            )
        )
        c.execute("INSERT INTO project_telemetry VALUES (?, ?, ?, ?);", (pid, "{}", "{}", now))
        conn.commit()
    try:
        from services.session_manager import session_manager
        sess = session_manager.get_session(sid)
        if sess is not None:
            sess.detached = False
            sess.active_project_id = pid
            session_manager._persist_session_metadata(sess)
    except Exception:
        pass
    proj_out = get_project(pid) or {}
    if proj_out:
        proj_out["is_active"] = 1
        try:
            from services.session_db_manager import session_db_manager
            session_db_manager.upsert_session_project(proj_out, session_id=sid)
        except Exception:
            pass
    return proj_out

def update_project_device_settings(
    project_id: str,
    device_model: Optional[str] = None,
    device_name: Optional[str] = None,
    device_serial: Optional[str] = None,
    target_dpi: Optional[int] = None,
    display_width: Optional[int] = None,
    display_height: Optional[int] = None,
    display_id: Optional[int] = None,
    lines_per_page: Optional[int] = None,
    step_size: Optional[int] = None,
    scroll_padding_lines: Optional[int] = None,
    arrow_count_init: Optional[int] = None,
    arrow_count_step: Optional[int] = None,
    settle_delay_ms: Optional[int] = None,
    lock_device: Optional[bool] = None,
    hid_config_json: Optional[str] = None
) -> bool:
    proj = get_project(project_id)
    if not proj:
        return False
    field_specs = (
        ("device_model", device_model, lambda v: v.strip().lower()),
        ("device_name", device_name, lambda v: v.strip()),
        ("device_serial", device_serial, lambda v: v.strip()),
        ("target_dpi", target_dpi, int),
        ("display_width", display_width, int),
        ("display_height", display_height, int),
        ("display_id", display_id, int),
        ("lines_per_page", lines_per_page, int),
        ("step_size", step_size, int),
        ("scroll_padding_lines", scroll_padding_lines, int),
        ("arrow_count_init", arrow_count_init, int),
        ("arrow_count_step", arrow_count_step, int),
        ("settle_delay_ms", settle_delay_ms, int),
        ("lock_device", lock_device, lambda v: 1 if v else 0),
        ("hid_config_json", hid_config_json, lambda v: v),
    )
    updates = [f"{col} = ?" for col, val, _ in field_specs if val is not None]
    params = [fn(val) for _, val, fn in field_specs if val is not None]

    if not updates:
        return True

    updates.append("updated_at = ?")
    params.append(datetime.now().isoformat())
    params.append(project_id)

    sql = f"UPDATE projects SET {', '.join(updates)} WHERE id = ?;"
    with get_connection() as conn:
        conn.cursor().execute(sql, tuple(params))
        conn.commit()
    return True

def toggle_project_device_lock(project_id: str, lock_device: Optional[bool] = None) -> bool:
    proj = get_project(project_id)
    if not proj:
        return False
    new_val = (not bool(proj.get("lock_device", 0))) if lock_device is None else bool(lock_device)
    return update_project_device_settings(project_id, lock_device=new_val)

def update_project_target_lines(project_id: str, target_total_lines: int) -> bool:
    with get_connection() as conn:
        conn.cursor().execute("UPDATE projects SET target_total_lines = ?, updated_at = ? WHERE id = ?;", (target_total_lines, datetime.now().isoformat(), project_id))
        conn.commit()
    return True

def update_project_status(project_id: str, status: str) -> bool:
    with get_connection() as conn:
        conn.cursor().execute("UPDATE projects SET status = ?, updated_at = ? WHERE id = ?;", ((status or "active").strip(), datetime.now().isoformat(), project_id))
        conn.commit()
    return True

def update_project_description(project_id: str, description: str) -> bool:
    with get_connection() as conn:
        conn.cursor().execute("UPDATE projects SET description = ?, updated_at = ? WHERE id = ?;", (description.strip(), datetime.now().isoformat(), project_id))
        conn.commit()
    return True

def update_project_name(project_id: str, name: str) -> bool:
    clean_name = (name or "").strip()
    if not project_id or not clean_name:
        return False
    with get_connection() as conn:
        conn.cursor().execute("UPDATE projects SET name = ?, updated_at = ? WHERE id = ?;", (clean_name, datetime.now().isoformat(), project_id))
        conn.commit()
    return True

def update_project_bundle_metadata(
    project_id: str,
    bundle_id: Optional[str] = None,
    bundle_name: Optional[str] = None,
    part_number: Optional[int] = None,
    total_parts: Optional[int] = None,
    part_file_name: Optional[str] = None,
    tech_stack_folder: Optional[str] = None,
    stack_part_number: Optional[int] = None,
    stack_total_parts: Optional[int] = None,
    category_folder: Optional[str] = None,
) -> bool:
    import re
    proj = get_project(project_id)
    if not proj:
        return False
    cur_desc = str(proj.get("description") or "")
    eff_pnum = part_number if part_number is not None else int(proj.get("part_number") or 0)
    eff_tparts = total_parts if total_parts is not None else int(proj.get("total_parts") or 0)
    if eff_tparts and int(eff_tparts) > 0 and cur_desc:
        p_disp = max(1, int(eff_pnum or 1))
        cur_desc = re.sub(
            r"Part\s*\d+\s*(?:of|/)\s*\d+",
            f"Part {p_disp}/{int(eff_tparts)}",
            cur_desc,
            flags=re.IGNORECASE,
        )
    b_meta = _infer_bundle_metadata(
        name=proj.get("name") or "",
        description=cur_desc,
        bundle_id=bundle_id if bundle_id is not None else (proj.get("bundle_id") or ""),
        bundle_name=bundle_name if bundle_name is not None else (proj.get("bundle_name") or ""),
        part_number=eff_pnum,
        total_parts=eff_tparts,
        part_file_name=part_file_name if part_file_name is not None else (proj.get("part_file_name") or ""),
        tech_stack_folder=tech_stack_folder if tech_stack_folder is not None else (proj.get("tech_stack_folder") or ""),
        stack_part_number=stack_part_number if stack_part_number is not None else int(proj.get("stack_part_number") or 0),
        stack_total_parts=stack_total_parts if stack_total_parts is not None else int(proj.get("stack_total_parts") or 0),
        category_folder=category_folder if category_folder is not None else (proj.get("category_folder") or ""),
    )
    with get_connection() as conn:
        c = conn.cursor()
        c.execute(
            """
            UPDATE projects
            SET description = ?, bundle_id = ?, bundle_name = ?, part_number = ?, total_parts = ?, part_file_name = ?,
                tech_stack_folder = ?, stack_part_number = ?, stack_total_parts = ?, category_folder = ?, updated_at = ?
            WHERE id = ?;
            """,
            (
                cur_desc,
                b_meta["bundle_id"],
                b_meta["bundle_name"],
                b_meta["part_number"],
                b_meta["total_parts"],
                b_meta["part_file_name"],
                b_meta["tech_stack_folder"],
                b_meta["stack_part_number"],
                b_meta["stack_total_parts"],
                b_meta["category_folder"],
                datetime.now().isoformat(),
                project_id,
            ),
        )
        conn.commit()
    return True


def update_project_part_header_details(
    project_id: str,
    header_details: Dict[str, Any],
    update_target_lines: bool = True,
) -> Optional[Dict[str, Any]]:
    if not project_id or not isinstance(header_details, dict):
        return None
    proj = get_project(project_id)
    if not proj:
        return None

    files_in_part = int(header_details.get("files_in_part") or proj.get("declared_files_in_part") or 0)
    total_proj_files = int(header_details.get("total_project_files") or proj.get("total_project_files") or 0)
    part_size_kb = round(float(header_details.get("part_size_kb") or proj.get("declared_part_size_kb") or 0.0), 2)
    part_size_bytes = int(header_details.get("part_size_bytes") or proj.get("declared_part_size_bytes") or 0)
    declared_lines = int(header_details.get("declared_lines") or proj.get("declared_part_lines") or 0)
    declared_chars = int(header_details.get("declared_chars") or proj.get("declared_part_chars") or 0)
    expected_md_lines = int(
        header_details.get("expected_markdown_lines")
        or (proj.get("part_header") or {}).get("expected_markdown_lines")
        or 0
    )

    existing_hdr = dict(proj.get("part_header") or {})
    merged_hdr = {
        **existing_hdr,
        **{k: v for k, v in header_details.items() if v is not None},
        "files_in_part": files_in_part,
        "total_project_files": total_proj_files,
        "part_size_kb": part_size_kb,
        "part_size_bytes": part_size_bytes,
        "declared_lines": declared_lines,
        "declared_chars": declared_chars,
        "expected_markdown_lines": expected_md_lines,
        "updated_at": datetime.now().isoformat(),
    }

    cur_target = int(proj.get("target_total_lines") or 0)
    new_target = cur_target
    eff_target_candidate = expected_md_lines if expected_md_lines > 0 else declared_lines
    if update_target_lines and eff_target_candidate > 0:
        if cur_target <= 0 or abs(cur_target - eff_target_candidate) <= 15 or header_details.get("force_target_lines"):
            new_target = eff_target_candidate

    now = datetime.now().isoformat()
    with get_connection() as conn:
        _execute_with_schema_retry(
            conn,
            """
            UPDATE projects
            SET declared_files_in_part = ?,
                total_project_files = ?,
                declared_part_size_kb = ?,
                declared_part_size_bytes = ?,
                declared_part_lines = ?,
                declared_part_chars = ?,
                part_header_json = ?,
                target_total_lines = ?,
                updated_at = ?
            WHERE id = ?;
            """,
            (
                files_in_part,
                total_proj_files,
                part_size_kb,
                part_size_bytes,
                declared_lines,
                declared_chars,
                json.dumps(merged_hdr),
                new_target,
                now,
                project_id,
            ),
        )
        conn.commit()

    if isinstance(header_details.get("codescan_index"), list) and header_details["codescan_index"]:
        try:
            use_merge = not bool(header_details.get("replace_codescan_index", False))
            update_project_codescan_index(project_id, header_details["codescan_index"], merge=use_merge)
        except Exception:
            pass

    if any(header_details.get(k) for k in ("bundle_id", "bundle_name", "part_number", "total_parts", "file_name", "part_file_name")):
        try:
            update_project_bundle_metadata(
                project_id=project_id,
                bundle_id=header_details.get("bundle_id"),
                bundle_name=header_details.get("bundle_name"),
                part_number=int(header_details["part_number"]) if header_details.get("part_number") else None,
                total_parts=int(header_details["total_parts"]) if header_details.get("total_parts") else None,
                part_file_name=header_details.get("part_file_name") or header_details.get("file_name"),
            )
        except Exception:
            pass
    return get_project(project_id)


def update_project_codescan_index(
    project_id: str,
    entries: List[Dict[str, Any]],
    merge: bool = True,
) -> Optional[Dict[str, Any]]:
    """
    Persists per-file CODESCAN_INDEX entries (and their live VFS verification statuses:
    'pending' | 'matched' | 'mismatch') onto the SQLite `projects.codescan_index_json` column.
    """
    if not project_id or not isinstance(entries, list):
        return None
    proj = get_project(project_id)
    if not proj:
        return None

    if merge:
        existing_list = proj.get("codescan_index") or []
        by_num: Dict[int, Dict[str, Any]] = {}
        by_path: Dict[str, Dict[str, Any]] = {}
        merged_order: List[Dict[str, Any]] = []
        for ex in existing_list:
            if not isinstance(ex, dict):
                continue
            copy_ex = dict(ex)
            merged_order.append(copy_ex)
            fn = int(copy_ex.get("file_number") or 0)
            np = str(copy_ex.get("normalized_path") or copy_ex.get("path") or "").strip().lower()
            if fn > 0:
                by_num[fn] = copy_ex
            if np:
                by_path[np] = copy_ex

        for inc in entries:
            if not isinstance(inc, dict):
                continue
            fn = int(inc.get("file_number") or 0)
            np = str(inc.get("normalized_path") or inc.get("path") or "").strip().lower()
            target = (by_num.get(fn) if fn > 0 else None) or (by_path.get(np) if np else None)
            if target is not None:
                was_skipped = bool(target.get("skipped")) or str(target.get("verification_status") or "").lower() == "skipped"
                for k, v in inc.items():
                    if k in ("skipped", "skip_reason", "skipped_at"):
                        if k == "skipped" and was_skipped and not v:
                            # Never silently clear an explicit user skip flag during background merges;
                            # explicit unskip uses merge=False via set_file_skip_flag.
                            continue
                        target[k] = v
                    elif k in ("verification_status", "scanned", "markers_paired", "start_marker_detected", "mismatch_reasons", "attribute_checks"):
                        if k == "verification_status" and was_skipped and v != "skipped":
                            continue
                        # Only downgrade verified status back to pending if explicitly requested via merge=False
                        if k == "verification_status" and v == "pending" and target.get("verification_status") in ("matched", "mismatch", "skipped"):
                            continue
                        target[k] = v
                    elif v not in (None, "", 0, [], {}):
                        target[k] = v
                    elif k not in target:
                        target[k] = v
                if was_skipped:
                    target["skipped"] = True
                    target["verification_status"] = "skipped"
                if fn > 0:
                    by_num[fn] = target
                if np:
                    by_path[np] = target
            else:
                new_item = dict(inc)
                merged_order.append(new_item)
                if fn > 0:
                    by_num[fn] = new_item
                if np:
                    by_path[np] = new_item

        final_entries = sorted(
            merged_order,
            key=lambda x: (
                int(x.get("file_number") or 0) if int(x.get("file_number") or 0) > 0 else 999999,
                int(x.get("start_line") or 0),
                str(x.get("path") or ""),
            ),
        )
    else:
        final_entries = sorted(
            [dict(e) for e in entries if isinstance(e, dict)],
            key=lambda x: (
                int(x.get("file_number") or 0) if int(x.get("file_number") or 0) > 0 else 999999,
                int(x.get("start_line") or 0),
                str(x.get("path") or ""),
            ),
        )

    payload_json = json.dumps(final_entries)
    now = datetime.now().isoformat()
    with get_connection() as conn:
        _execute_with_schema_retry(
            conn,
            "UPDATE projects SET codescan_index_json = ?, updated_at = ? WHERE id = ?;",
            (payload_json, now, project_id),
        )
        conn.commit()
    return get_project(project_id)


def update_project_directory_structure(
    project_id: str,
    directory_structure: Dict[str, Any],
    p0_verification: Optional[Dict[str, Any]] = None,
) -> Optional[Dict[str, Any]]:
    """
    Persists the parsed `## Directory Structure` tree & `[Lstart-Lend]` file ranges
    for a markdown part project into SQLite (`projects.directory_structure_json`)
    and optionally merges P0 verification metadata (`projects.p0_verification_json`).
    """
    if not project_id or not isinstance(directory_structure, dict):
        return None
    proj = get_project(project_id)
    if not proj:
        return None

    now = datetime.now().isoformat()
    ds_payload = json.dumps(directory_structure)
    merged_p0 = dict(proj.get("p0_verification") or {})
    if isinstance(p0_verification, dict):
        merged_p0.update(p0_verification)
    merged_p0["updated_at"] = now
    p0_payload = json.dumps(merged_p0)

    with get_connection() as conn:
        _execute_with_schema_retry(
            conn,
            """
            UPDATE projects
            SET directory_structure_json = ?,
                p0_verification_json = ?,
                updated_at = ?
            WHERE id = ?;
            """,
            (ds_payload, p0_payload, now, project_id),
        )
        conn.commit()
    return get_project(project_id)


def update_project_p0_verification(
    project_id: str,
    p0_verification: Dict[str, Any],
) -> Optional[Dict[str, Any]]:
    """
    Persists 4-tier P0 verification chip states (grey/green/orange/red) and saved
    preamble frame section coverage onto `projects.p0_verification_json`.
    """
    if not project_id or not isinstance(p0_verification, dict):
        return None
    proj = get_project(project_id)
    if not proj:
        return None

    now = datetime.now().isoformat()
    merged = {**(proj.get("p0_verification") or {}), **p0_verification, "updated_at": now}
    with get_connection() as conn:
        _execute_with_schema_retry(
            conn,
            "UPDATE projects SET p0_verification_json = ?, updated_at = ? WHERE id = ?;",
            (json.dumps(merged), now, project_id),
        )
        conn.commit()
    return get_project(project_id)


def append_project_filename(project_id: str, filename: str) -> str:
    proj = get_project(project_id)
    if not proj:
        return ""
    cur_desc = (proj.get("description") or "").strip()
    clean_fn = filename.strip()
    if not clean_fn:
        return cur_desc
    new_desc = cur_desc if clean_fn in cur_desc else (f"{cur_desc} | {clean_fn}" if cur_desc else clean_fn)
    if new_desc != cur_desc:
        update_project_description(project_id, new_desc)
    try:
        update_project_bundle_metadata(project_id, part_file_name=clean_fn)
    except Exception:
        pass
    return new_desc

def activate_project(project_id: str) -> bool:
    sid, _, _ = _get_current_session_override()
    with get_connection() as conn:
        c = conn.cursor()
        if not c.execute("SELECT id FROM projects WHERE id = ?;", (project_id,)).fetchone():
            return False
        if sid == "default":
            c.execute("UPDATE projects SET is_active = 0;")
            c.execute("UPDATE projects SET is_active = 1 WHERE id = ?;", (project_id,))
            conn.commit()
    try:
        from services.session_manager import session_manager
        sess = session_manager.get_or_create_session(sid, touch=False)
        sess.detached = False
        sess.active_project_id = project_id
        session_manager._persist_session_metadata(sess)
    except Exception:
        pass
    return True

STORAGE_FRAMES_DIR = Path(__file__).parent / "storage" / "frames"
THUMBNAILS_DIR = Path(__file__).parent / "data" / "thumbnails"
ALL_FRAMES_DIRS = [FRAMES_DIR, STORAGE_FRAMES_DIR, THUMBNAILS_DIR]

def _remove_frame_files(filenames: List[str], project_id: Optional[str] = None):
    import os
    import re
    seen_dirs = set()
    unique_dirs = []
    for fdir in ALL_FRAMES_DIRS:
        if not fdir or not fdir.exists():
            continue
        try:
            resolved = str(fdir.resolve()).lower()
        except Exception:
            resolved = str(fdir).lower()
        if resolved not in seen_dirs:
            seen_dirs.add(resolved)
            unique_dirs.append(fdir)

    stems = {Path(fn).stem for fn in filenames if fn}
    small_stems = list(stems) if len(stems) <= 60 else []
    thumb_dim_re = re.compile(r"_\d+x\d+$")
    removed_any_thumb = False

    for fdir in unique_dirs:
        is_thumb_dir = False
        try:
            is_thumb_dir = str(fdir.resolve()).lower() == str(THUMBNAILS_DIR.resolve()).lower()
        except Exception:
            is_thumb_dir = False
        # 1. Fast O(1) direct unlinks for known filenames
        for fn in filenames:
            if not fn:
                continue
            try:
                (fdir / fn).unlink(missing_ok=True)
            except OSError:
                pass
        if project_id:
            for prefix in ("calib_end_", "calib_home_"):
                try:
                    (fdir / f"{prefix}{project_id}.png").unlink(missing_ok=True)
                except OSError:
                    pass

        # 2. Single O(M) directory scan instead of O(N * M) repeated globs
        if not stems and not project_id:
            continue
        try:
            with os.scandir(fdir) as it:
                for entry in it:
                    if not entry.is_file():
                        continue
                    ename = entry.name
                    estem = Path(ename).stem
                    base_stem = thumb_dim_re.sub("", estem)
                    matched = False
                    if project_id and project_id in ename:
                        matched = True
                    elif estem in stems or base_stem in stems:
                        matched = True
                    elif estem.startswith("raw_capture_"):
                        stripped = re.sub(r"^raw_capture_p\d+_", "", base_stem)
                        if stripped in stems:
                            matched = True
                    elif small_stems and any(s in ename for s in small_stems):
                        matched = True
                    if matched:
                        try:
                            Path(entry.path).unlink(missing_ok=True)
                            if is_thumb_dir:
                                removed_any_thumb = True
                        except OSError:
                            pass
        except OSError:
            pass

    if removed_any_thumb or stems:
        try:
            from routers.frames_document import _get_cached_thumbnail_bytes
            _get_cached_thumbnail_bytes.cache_clear()
        except Exception:
            pass

def delete_project(project_id: str) -> bool:
    fns: List[str] = []
    proj_bundle_id = ""
    with get_connection() as conn:
        c = conn.cursor()
        row = c.execute("SELECT is_active, bundle_id FROM projects WHERE id = ?;", (project_id,)).fetchone()
        if not row:
            # Even if already absent from SQLite, still drop any orphaned dynamic backend tables
            try:
                from services.session_db_manager import session_db_manager
                session_db_manager.delete_session_project(project_id, all_sessions=True)
            except Exception:
                pass
            return False
        was_active = bool(row["is_active"])
        proj_bundle_id = str(row["bundle_id"] or "")
        try:
            for r in c.execute("SELECT frame_id, filename FROM frames WHERE project_id = ?;", (project_id,)).fetchall():
                if r["filename"]:
                    fns.append(str(r["filename"]))
                if r["frame_id"]:
                    fns.append(f"{r['frame_id']}.png")
        except sqlite3.OperationalError:
            fns = []
        
        # Explicitly clean up ALL related SQLite tables to guarantee thorough deletion
        for tbl in ("frames", "document_lines", "vfs_files", "project_telemetry", "project_reference_lines"):
            try:
                c.execute(f"DELETE FROM {tbl} WHERE project_id = ?;", (project_id,))
            except sqlite3.OperationalError:
                pass
        try:
            c.execute("UPDATE sessions SET active_project_id = '' WHERE active_project_id = ?;", (project_id,))
        except sqlite3.OperationalError:
            pass
        c.execute("DELETE FROM projects WHERE id = ?;", (project_id,))

        if was_active:
            fb = c.execute("SELECT id FROM projects ORDER BY created_at DESC LIMIT 1;").fetchone()
            if fb:
                c.execute("UPDATE projects SET is_active = 1 WHERE id = ?;", (fb["id"],))
        conn.commit()

    _remove_frame_files(fns, project_id)
    try:
        from services.file_verification_swarm import file_verification_swarm
        file_verification_swarm.purge_project(project_id)
    except Exception:
        pass
    try:
        from services.session_db_manager import session_db_manager
        session_db_manager.delete_session_project(
            project_id,
            all_sessions=True,
            bundle_id=proj_bundle_id,
        )
    except Exception:
        pass
    try:
        from services.session_manager import session_manager
        session_manager.clear_deleted_project_from_sessions(project_id)
    except Exception:
        pass
    return True

def _purge_project_data(project_id: str, new_status: str) -> bool:
    with get_connection() as conn:
        c = conn.cursor()
        if not c.execute("SELECT id FROM projects WHERE id = ?;", (project_id,)).fetchone():
            return False
        fns = [r["filename"] for r in c.execute("SELECT filename FROM frames WHERE project_id = ?;", (project_id,)).fetchall()]
        c.execute("DELETE FROM frames WHERE project_id = ?;", (project_id,))
        c.execute("DELETE FROM document_lines WHERE project_id = ?;", (project_id,))
        c.execute("DELETE FROM vfs_files WHERE project_id = ?;", (project_id,))
        now = datetime.now().isoformat()
        c.execute("UPDATE projects SET status = ?, updated_at = ? WHERE id = ?;", (new_status, now, project_id))
        c.execute("UPDATE project_telemetry SET telemetry_json = '{}', updated_at = ? WHERE project_id = ?;", (now, project_id))
        conn.commit()
        _remove_frame_files(fns, project_id)
        return True

def abort_project(project_id: str) -> bool: return _purge_project_data(project_id, "aborted")
def clear_project_data(project_id: str) -> bool: return _purge_project_data(project_id, "active")

def get_frames(project_id: Optional[str], include_boxes: bool = False) -> List[Dict[str, Any]]:
    if not project_id:
        return []
    cols = "*" if include_boxes else _FRAME_COLS_NO_BOXES
    sql = f"SELECT {cols} FROM frames WHERE project_id = ? ORDER BY page_index ASC, created_at ASC, top_line ASC;"
    rows = _execute(sql, (project_id,), fetchall=True)
    return [_hydrate_frame_row(r, include_boxes=include_boxes) for r in rows]

def get_frame_by_id(frame_id: str, include_boxes: bool = True) -> Optional[Dict[str, Any]]:
    """Lookup a captured frame across ALL projects/bundle parts by its frame_id."""
    if not frame_id:
        return None
    cols = "*" if include_boxes else _FRAME_COLS_NO_BOXES
    sql = f"SELECT {cols} FROM frames WHERE frame_id = ? LIMIT 1;"
    row = _execute(sql, (frame_id,), fetchone=True)
    return _hydrate_frame_row(row, include_boxes=include_boxes) if row else None

def save_frame(project_id: str, frame_id: str, filename: str, top_line: int, bottom_line: int, page_index: int, file_size: int = 0, status: str = "processed", extracted_line_count: int = 0, custom_offset_y: float = 0.0, token_usage: Dict[str, Any] = None, bounding_boxes: Dict[str, Any] = None, model_used: str = "", created_at: str = None, arrow_count: int = 0, viewport_hash: str = "", content_hash: str = "", wrap_telemetry: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    now = created_at or datetime.now().isoformat()
    vhash = str(viewport_hash or "")
    chash = str(content_hash or "")
    wt_json = json.dumps(wrap_telemetry) if isinstance(wrap_telemetry, dict) and wrap_telemetry else ""
    for _sf_att in range(6):
        try:
            with get_connection() as conn:
                c = conn.cursor()
                c.execute("""
                    INSERT OR REPLACE INTO frames (
                        frame_id, project_id, filename, top_line, bottom_line, page_index,
                        file_size, status, extracted_line_count, custom_offset_y,
                        token_usage_json, bounding_boxes_json, model_used, created_at, arrow_count,
                        viewport_hash, content_hash, wrap_telemetry_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """, (frame_id, project_id, filename, top_line, bottom_line, page_index, file_size, status, extracted_line_count, custom_offset_y, json.dumps(token_usage or {}), json.dumps(bounding_boxes or {}), model_used, now, arrow_count or 0, vhash, chash, wt_json))
                c.execute("UPDATE projects SET updated_at = ? WHERE id = ?;", (now, project_id)); conn.commit()
            break
        except sqlite3.OperationalError as _sf_err:
            _em = str(_sf_err).lower()
            if ("locked" in _em or "busy" in _em) and _sf_att < 5:
                time.sleep(0.15 * (2 ** _sf_att))
                continue
            raise
    return {"frame_id": frame_id, "project_id": project_id, "filename": filename, "top_line": top_line, "bottom_line": bottom_line, "page_index": page_index, "file_size": file_size, "status": status, "extracted_line_count": extracted_line_count, "custom_offset_y": custom_offset_y, "token_usage": token_usage or {}, "bounding_boxes": bounding_boxes or {}, "model_used": model_used, "created_at": now, "arrow_count": arrow_count or 0, "viewport_hash": vhash, "content_hash": chash, "wrap_telemetry": wrap_telemetry if isinstance(wrap_telemetry, dict) and wrap_telemetry else None}

def update_frame_position(frame_id: str, custom_offset_y: float) -> bool:
    return _execute("UPDATE frames SET custom_offset_y = ? WHERE frame_id = ?;", (custom_offset_y, frame_id)) > 0

def delete_frame(frame_id: str) -> bool:
    with get_connection() as conn:
        c = conn.cursor()
        row = c.execute("SELECT filename FROM frames WHERE frame_id = ?;", (frame_id,)).fetchone()
        if not row:
            return False
        c.execute("DELETE FROM frames WHERE frame_id = ?;", (frame_id,))
        c.execute("DELETE FROM document_lines WHERE frame_id = ?;", (frame_id,))
        conn.commit()
        _remove_frame_files([row["filename"]])
        return True

def get_document_lines(project_id: Optional[str]) -> Dict[int, Dict[str, Any]]:
    if not project_id: return {}
    rows = _execute("SELECT * FROM document_lines WHERE project_id = ? ORDER BY line_number ASC;", (project_id,), fetchall=True)
    return {r["line_number"]: {"line_number": r["line_number"], "text": r["line_text"], "confidence": r["confidence"], "frame_id": r["frame_id"], "verified": bool(r["is_verified"]), "updated_at": r["updated_at"]} for r in rows}

def get_document_lines_window(
    project_id: Optional[str],
    from_line: Optional[int] = None,
    to_line: Optional[int] = None,
    limit: int = 100,
    offset: int = 0
) -> Dict[str, Any]:
    """
    Asynchronously queries a window/slice of document lines directly from SQLite DB
    between from_line and to_line, returning only the requested range and global line metrics.
    """
    if not project_id:
        return {"total_lines": 0, "lines": [], "min_line": 0, "max_line": 0, "from_line": 0, "to_line": 0, "count": 0}
    with get_connection() as conn:
        c = conn.cursor()
        stats = c.execute(
            "SELECT COUNT(*), MIN(line_number), MAX(line_number) FROM document_lines WHERE project_id = ?;",
            (project_id,)
        ).fetchone()
        total_count = stats[0] or 0
        min_line = stats[1] or 0
        max_line = stats[2] or 0

        params: List[Any] = [project_id]
        where_clauses = ["project_id = ?"]
        if from_line is not None and from_line > 0:
            where_clauses.append("line_number >= ?")
            params.append(from_line)
        if to_line is not None and to_line > 0:
            where_clauses.append("line_number <= ?")
            params.append(to_line)

        sql = f"SELECT * FROM document_lines WHERE {' AND '.join(where_clauses)} ORDER BY line_number ASC"
        if from_line is None and to_line is None:
            sql += " LIMIT ? OFFSET ?"
            params.extend([max(1, limit), max(0, offset)])
        elif limit and (to_line is None or (from_line and to_line - from_line > limit)):
            sql += " LIMIT ?"
            params.append(limit)

        rows = c.execute(sql, params).fetchall()
        lines = [
            {
                "line_number": r["line_number"],
                "gutter_number": r["line_number"],
                "text": r["line_text"],
                "confidence": r["confidence"],
                "frame_id": r["frame_id"],
                "verified": bool(r["is_verified"]),
                "status": "verified" if r["is_verified"] else "unverified",
                "updated_at": r["updated_at"]
            }
            for r in rows
        ]
        actual_from = lines[0]["line_number"] if lines else (from_line or 0)
        actual_to = lines[-1]["line_number"] if lines else (to_line or 0)
        return {
            "total_lines": total_count,
            "min_line": min_line,
            "max_line": max_line,
            "from_line": actual_from,
            "to_line": actual_to,
            "count": len(lines),
            "lines": lines
        }


def _extract_line_row(project_id: str, lnum: int, ld: Any, now: str) -> tuple:
    if isinstance(ld, dict) or hasattr(ld, "get"):
        txt = ld.get("text", str(ld))
        conf = float(ld.get("confidence", 1.0) or 1.0)
        fid = str(ld.get("frame_id", "") or "")
        ver = 1 if (ld.get("verified", False) or ld.get("is_verified", False) or ld.get("status") == "verified") else 0
        upd = str(ld.get("updated_at") or now)
    else:
        txt = str(ld) if ld is not None else ""
        conf = 1.0
        fid = ""
        ver = 0
        upd = now
    return (project_id, int(lnum), txt, conf, fid, ver, upd)


def save_document_lines(project_id: str, lines: Dict[int, Dict[str, Any]]):
    now = datetime.now().isoformat()
    with get_connection() as conn:
        c = conn.cursor()
        if not lines:
            c.execute("DELETE FROM document_lines WHERE project_id = ?;", (project_id,))
        else:
            rows = [_extract_line_row(project_id, lnum, ld, now) for lnum, ld in lines.items()]
            c.executemany(
                "INSERT OR REPLACE INTO document_lines (project_id, line_number, line_text, confidence, frame_id, is_verified, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?);",
                rows
            )
            existing = [r[0] for r in c.execute("SELECT line_number FROM document_lines WHERE project_id = ?;", (project_id,)).fetchall()]
            to_del = [ln for ln in existing if ln not in lines]
            if to_del:
                _delete_by_line_numbers(c, project_id, to_del)
        c.execute("UPDATE projects SET updated_at = ? WHERE id = ?;", (now, project_id))
        conn.commit()

def save_document_line(project_id: str, line_number: int, text: str, confidence: float = 1.0, frame_id: str = "", verified: bool = False):
    now = datetime.now().isoformat()
    _execute("INSERT OR REPLACE INTO document_lines VALUES (?, ?, ?, ?, ?, ?, ?);", (project_id, line_number, text, confidence, frame_id, 1 if verified else 0, now))

def delete_document_line(project_id: str, line_number: int):
    if not project_id:
        return
    with get_connection() as conn:
        c = conn.cursor()
        c.execute("DELETE FROM document_lines WHERE project_id = ? AND line_number = ?;", (project_id, line_number))
        now = datetime.now().isoformat()
        c.execute("UPDATE projects SET updated_at = ? WHERE id = ?;", (now, project_id))
        conn.commit()

def delete_document_lines(project_id: str, line_numbers: List[int]):
    if not project_id or not line_numbers:
        return
    with get_connection() as conn:
        c = conn.cursor()
        _delete_by_line_numbers(c, project_id, line_numbers)
        now = datetime.now().isoformat()
        c.execute("UPDATE projects SET updated_at = ? WHERE id = ?;", (now, project_id))
        conn.commit()

def clear_document_lines(project_id: str):
    if not project_id:
        return
    with get_connection() as conn:
        c = conn.cursor()
        c.execute("DELETE FROM document_lines WHERE project_id = ?;", (project_id,))
        now = datetime.now().isoformat()
        c.execute("UPDATE projects SET updated_at = ? WHERE id = ?;", (now, project_id))
        conn.commit()

def get_project_telemetry(project_id: Optional[str]) -> Dict[str, Any]:
    if not project_id: return {"telemetry": {}, "token_stats": {}}
    row = _execute("SELECT telemetry_json, token_stats_json FROM project_telemetry WHERE project_id = ?;", (project_id,), fetchone=True)
    if not row: return {"telemetry": {}, "token_stats": {}}
    return {
        "telemetry": _safe_json_loads(row["telemetry_json"], {}),
        "token_stats": _safe_json_loads(row["token_stats_json"], {}),
    }

def save_project_telemetry(project_id: str, telemetry: Dict[str, Any], token_stats: Dict[str, Any]):
    _execute("INSERT OR REPLACE INTO project_telemetry VALUES (?, ?, ?, ?);", (project_id, json.dumps(telemetry or {}), json.dumps(token_stats or {}), datetime.now().isoformat()))

def import_project_data(
    project_row: Dict[str, Any],
    frames: List[Dict[str, Any]],
    document_lines: List[Dict[str, Any]],
    telemetry: Dict[str, Any],
    activate: bool = True,
    override_bundle_id: Optional[str] = None,
    override_bundle_name: Optional[str] = None
) -> Dict[str, Any]:
    """
    Inserts a complete imported project with its frames, document lines,
    and telemetry into the database and optionally marks it active.
    """
    now = datetime.now().isoformat()
    with get_connection() as conn:
        c = conn.cursor()
        existing = c.execute("SELECT id FROM projects WHERE id = ?;", (project_row.get("id"),)).fetchone()
        was_remapped = False
        if existing:
            was_remapped = True
            orig_id = project_row.get("id", "proj")
            new_id = f"{orig_id}_imp_{int(datetime.now().timestamp() * 1000)}"
            new_name = project_row.get("name", "Imported Project")
            if "(Imported)" not in new_name and not override_bundle_id:
                new_name = f"{new_name} (Imported)"
        else:
            new_id = project_row.get("id") or f"proj_{int(datetime.now().timestamp() * 1000)}_{abs(hash(project_row.get('name', 'imp'))) % 10000}"
            new_name = project_row.get("name", "Imported Project")

        b_meta = _infer_bundle_metadata(
            name=new_name,
            description=project_row.get("description", ""),
            bundle_id=override_bundle_id or project_row.get("bundle_id") or "",
            bundle_name=override_bundle_name or project_row.get("bundle_name") or "",
            part_number=int(project_row.get("part_number") or 0),
            total_parts=int(project_row.get("total_parts") or 0),
            part_file_name=project_row.get("part_file_name") or ""
        )

        if activate:
            c.execute("UPDATE projects SET is_active = 0;")

        target_lines_val = int(project_row.get("target_total_lines", 0) or 0)
        if target_lines_val <= 0 and document_lines:
            max_dl_ln = max((int(dl.get("line_number") or 0) for dl in document_lines if dl.get("line_number") is not None), default=0)
            target_lines_val = max(max_dl_ln, len(document_lines))

        c.execute("""
            INSERT INTO projects (
                id, name, description, target_total_lines, status, is_active, created_at, updated_at,
                device_model, device_name, device_serial, target_dpi, display_width, display_height, display_id,
                lines_per_page, step_size, scroll_padding_lines, arrow_count_init, arrow_count_step, settle_delay_ms, lock_device, hid_config_json,
                bundle_id, bundle_name, part_number, total_parts, part_file_name
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """, (
            new_id,
            new_name,
            project_row.get("description", ""),
            target_lines_val,
            project_row.get("status", "active"),
            1 if activate else 0,
            project_row.get("created_at", now),
            now,
            project_row.get("device_model", "pixel_8"),
            project_row.get("device_name", ""),
            project_row.get("device_serial", ""),
            int(project_row.get("target_dpi", 220)),
            int(project_row.get("display_width", 1920)),
            int(project_row.get("display_height", 1080)),
            int(project_row.get("display_id", 0)),
            int(project_row.get("lines_per_page", 49)),
            int(project_row.get("step_size", 48)),
            int(project_row.get("scroll_padding_lines", 4)),
            int(project_row.get("arrow_count_init", 56)),
            int(project_row.get("arrow_count_step", 28)),
            int(project_row.get("settle_delay_ms", 50)),
            1 if project_row.get("lock_device") else 0,
            project_row.get("hid_config_json", "{}"),
            b_meta["bundle_id"],
            b_meta["bundle_name"],
            b_meta["part_number"],
            b_meta["total_parts"],
            b_meta["part_file_name"]
        ))

        frame_id_map: Dict[str, str] = {}
        suffix = new_id[-8:]
        # Insert frames
        for f in frames:
            orig_fid = f.get("frame_id")
            if not orig_fid:
                continue
            existing_frame = c.execute("SELECT project_id FROM frames WHERE frame_id = ?;", (orig_fid,)).fetchone()
            if was_remapped or (existing_frame and existing_frame["project_id"] != new_id):
                fid = f"{orig_fid}_{suffix}"
            else:
                fid = orig_fid
            frame_id_map[orig_fid] = fid

            tok_json = json.dumps(f.get("token_usage", {})) if isinstance(f.get("token_usage"), dict) else (f.get("token_usage_json") or "{}")
            bbox_json = json.dumps(f.get("bounding_boxes", {})) if isinstance(f.get("bounding_boxes"), dict) else (f.get("bounding_boxes_json") or "{}")
            c.execute("""
                INSERT OR REPLACE INTO frames (
                    frame_id, project_id, filename, top_line, bottom_line, page_index,
                    file_size, status, extracted_line_count, custom_offset_y,
                    token_usage_json, bounding_boxes_json, model_used, created_at, arrow_count
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """, (
                fid,
                new_id,
                f.get("filename", f"{orig_fid}.png"),
                int(f.get("top_line", 0)),
                int(f.get("bottom_line", 0)),
                int(f.get("page_index", 0)),
                int(f.get("file_size", 0)),
                f.get("status", "processed"),
                int(f.get("extracted_line_count", 0)),
                float(f.get("custom_offset_y", 0.0)),
                tok_json,
                bbox_json,
                f.get("model_used", ""),
                f.get("created_at", now),
                int(f.get("arrow_count", 0))
            ))

        # Insert document_lines
        for dl in document_lines:
            lnum = dl.get("line_number")
            if lnum is None:
                continue
            raw_fid = dl.get("frame_id", "")
            mapped_fid = frame_id_map.get(raw_fid, raw_fid)
            c.execute("""
                INSERT OR REPLACE INTO document_lines (
                    project_id, line_number, line_text, confidence, frame_id, is_verified, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?);
            """, (
                new_id,
                int(lnum),
                dl.get("text", dl.get("line_text", "")),
                float(dl.get("confidence", 1.0)),
                mapped_fid,
                1 if (dl.get("verified") or dl.get("is_verified") or dl.get("status") == "verified" or dl.get("verified") is None) else 0,
                dl.get("updated_at", now)
            ))

        # Insert telemetry
        tel_data = telemetry.get("telemetry", {}) if isinstance(telemetry, dict) else {}
        tok_data = telemetry.get("token_stats", {}) if isinstance(telemetry, dict) else {}
        c.execute("""
            INSERT OR REPLACE INTO project_telemetry (
                project_id, telemetry_json, token_stats_json, updated_at
            ) VALUES (?, ?, ?, ?);
        """, (
            new_id,
            json.dumps(tel_data),
            json.dumps(tok_data),
            now
        ))
        conn.commit()

    try:
        sync_project_part_markdown_file(new_id)
    except Exception:
        pass

    return get_project(new_id) or {}


def ensure_reference_lines_table(conn: Optional[sqlite3.Connection] = None):
    sql = """
    CREATE TABLE IF NOT EXISTS project_reference_lines (
        project_id TEXT NOT NULL,
        line_number INTEGER NOT NULL,
        text_content TEXT NOT NULL,
        PRIMARY KEY (project_id, line_number)
    );
    """
    if conn is not None:
        conn.execute(sql)
    else:
        with get_connection() as c_conn:
            c_conn.execute(sql)
            c_conn.commit()


def save_project_reference_lines(project_id: str, lines: Any) -> int:
    """
    Stores reference markdown lines indexed 1..N in SQLite table
    project_reference_lines (project_id, line_number, text_content).
    """
    if not project_id:
        return 0
    rows: List[tuple] = []
    if isinstance(lines, dict):
        for ln, txt in sorted(lines.items(), key=lambda x: int(x[0])):
            rows.append((project_id, int(ln), str(txt if txt is not None else "")))
    elif isinstance(lines, str):
        for idx, txt in enumerate(lines.splitlines(), start=1):
            rows.append((project_id, idx, str(txt)))
    else:
        for idx, txt in enumerate(lines or [], start=1):
            rows.append((project_id, idx, str(txt if txt is not None else "")))

    with get_connection() as conn:
        ensure_reference_lines_table(conn)
        c = conn.cursor()
        c.execute("DELETE FROM project_reference_lines WHERE project_id = ?;", (project_id,))
        if rows:
            c.executemany(
                "INSERT OR REPLACE INTO project_reference_lines (project_id, line_number, text_content) VALUES (?, ?, ?);",
                rows
            )
        conn.commit()
    return len(rows)


def get_project_reference_lines(
    project_id: Optional[str],
    from_line: Optional[int] = None,
    to_line: Optional[int] = None
) -> Dict[int, str]:
    """
    Retrieves reference markdown lines indexed by line_number (1..N) from project_reference_lines.
    """
    if not project_id:
        return {}
    with get_connection() as conn:
        ensure_reference_lines_table(conn)
        c = conn.cursor()
        clauses = ["project_id = ?"]
        params: List[Any] = [project_id]
        if from_line is not None and from_line > 0:
            clauses.append("line_number >= ?")
            params.append(int(from_line))
        if to_line is not None and to_line > 0:
            clauses.append("line_number <= ?")
            params.append(int(to_line))
        sql = f"SELECT line_number, text_content FROM project_reference_lines WHERE {' AND '.join(clauses)} ORDER BY line_number ASC;"
        rows = c.execute(sql, tuple(params)).fetchall()
        return {int(r["line_number"]): r["text_content"] for r in rows}


def get_project_reference_count(project_id: Optional[str]) -> int:
    if not project_id:
        return 0
    with get_connection() as conn:
        ensure_reference_lines_table(conn)
        row = conn.execute(
            "SELECT COUNT(*) FROM project_reference_lines WHERE project_id = ?;",
            (project_id,)
        ).fetchone()
        return int(row[0] or 0) if row else 0


def ensure_vfs_files_table(conn: Optional[sqlite3.Connection] = None):
    sql = """
    CREATE TABLE IF NOT EXISTS vfs_files (
        project_id TEXT NOT NULL,
        path TEXT NOT NULL,
        normalized_path TEXT DEFAULT '',
        ext TEXT DEFAULT '',
        content TEXT DEFAULT '',
        start_md_line INTEGER DEFAULT 0,
        end_md_line INTEGER DEFAULT 0,
        expected_lines INTEGER DEFAULT 0,
        actual_lines INTEGER DEFAULT 0,
        expected_chars INTEGER DEFAULT 0,
        actual_chars INTEGER DEFAULT 0,
        tag_status TEXT DEFAULT 'verified',
        source_frame_ids_json TEXT DEFAULT '[]',
        metadata_json TEXT DEFAULT '{}',
        updated_at TEXT NOT NULL,
        PRIMARY KEY (project_id, path),
        FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
    );
    """
    if conn is not None:
        conn.execute(sql)
    else:
        with get_connection() as c_conn:
            c_conn.execute(sql)
            c_conn.commit()


def _upsert_vfs_files_cursor(c: sqlite3.Cursor, project_id: str, vfs_files: List[Dict[str, Any]], now: str):
    c.execute("DELETE FROM vfs_files WHERE project_id = ?;", (project_id,))
    if not vfs_files:
        return
    rows = []
    for vf in vfs_files:
        if not isinstance(vf, dict):
            continue
        path = str(vf.get("path") or vf.get("normalized_path") or "")
        if not path:
            continue
        norm_path = str(vf.get("normalized_path") or path)
        ext = str(vf.get("ext") or "")
        content = str(vf.get("content") or "")
        start_ln = int(vf.get("start_md_line") or 0)
        end_ln = int(vf.get("end_md_line") or 0)
        exp_lines = int(vf.get("expected_lines") or 0)
        act_lines = int(vf.get("actual_lines") or 0)
        exp_chars = int(vf.get("expected_chars") or 0)
        act_chars = int(vf.get("actual_chars") or len(content))
        tag_status = str(vf.get("tag_status") or "verified")
        fids_json = json.dumps(vf.get("source_frame_ids") or [])
        meta_copy = {k: v for k, v in vf.items() if k != "content"}
        meta_json = json.dumps(meta_copy)
        rows.append((
            project_id, path, norm_path, ext, content,
            start_ln, end_ln, exp_lines, act_lines, exp_chars, act_chars,
            tag_status, fids_json, meta_json, now
        ))
    if rows:
        c.executemany(
            """INSERT OR REPLACE INTO vfs_files (
                project_id, path, normalized_path, ext, content,
                start_md_line, end_md_line, expected_lines, actual_lines,
                expected_chars, actual_chars, tag_status,
                source_frame_ids_json, metadata_json, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);""",
            rows
        )


def save_vfs_files(project_id: str, vfs_files: List[Dict[str, Any]]) -> int:
    if not project_id:
        return 0
    now = datetime.now().isoformat()
    with get_connection() as conn:
        ensure_vfs_files_table(conn)
        c = conn.cursor()
        _upsert_vfs_files_cursor(c, project_id, vfs_files, now)
        conn.commit()
    return len(vfs_files or [])


def get_vfs_files(project_id: Optional[str]) -> List[Dict[str, Any]]:
    if not project_id:
        return []
    with get_connection() as conn:
        ensure_vfs_files_table(conn)
        rows = conn.execute(
            "SELECT * FROM vfs_files WHERE project_id = ? ORDER BY start_md_line ASC, path ASC;",
            (project_id,)
        ).fetchall()
        result: List[Dict[str, Any]] = []
        for idx, r in enumerate(rows, start=1):
            meta = _safe_json_loads(r["metadata_json"], {})
            fids = _safe_json_loads(r["source_frame_ids_json"], [])
            entry = dict(meta)
            entry.update({
                "index": entry.get("index", idx),
                "path": r["path"],
                "normalized_path": r["normalized_path"] or r["path"],
                "ext": r["ext"],
                "content": r["content"],
                "start_md_line": r["start_md_line"],
                "end_md_line": r["end_md_line"],
                "expected_lines": r["expected_lines"],
                "actual_lines": r["actual_lines"],
                "expected_chars": r["expected_chars"],
                "actual_chars": r["actual_chars"],
                "tag_status": r["tag_status"],
                "source_frame_ids": fids,
                "updated_at": r["updated_at"],
            })
            result.append(entry)
        return result


def save_dirty_state_transaction(
    project_id: str,
    dirty_frames: Optional[List[Dict[str, Any]]] = None,
    dirty_lines: Optional[Dict[int, Any]] = None,
    deleted_lines: Optional[List[int]] = None,
    clear_all_lines: bool = False,
    telemetry: Optional[Dict[str, Any]] = None,
    token_stats: Optional[Dict[str, Any]] = None,
    vfs_files: Optional[List[Dict[str, Any]]] = None,
) -> None:
    """
    Commits dirty frames, dirty document_lines, deleted lines, vfs_files, and telemetry
    for project_id in a single atomic SQLite WAL transaction.
    """
    if not project_id:
        return
    now = datetime.now().isoformat()
    with get_connection() as conn:
        c = conn.cursor()

        if dirty_frames:
            frame_rows = []
            for f in dirty_frames:
                fid = f.get("frame_id")
                if not fid:
                    continue
                frame_rows.append((
                    fid,
                    project_id,
                    f.get("filename", f"{fid}.png"),
                    int(f.get("top_line", 0) or 0),
                    int(f.get("bottom_line", 0) or 0),
                    int(f.get("page_index", 1) or 1),
                    int(f.get("file_size", 0) or 0),
                    str(f.get("status", "processed") or "processed"),
                    int(f.get("extracted_line_count", 0) or 0),
                    float(f.get("custom_offset_y", 0.0) or 0.0),
                    json.dumps(f.get("token_usage") or {}),
                    json.dumps(f.get("bounding_boxes") or {}),
                    str(f.get("model_used", "") or ""),
                    str(f.get("created_at") or now),
                    int(f.get("arrow_count", 0) or 0),
                ))
            if frame_rows:
                c.executemany(
                    """INSERT OR REPLACE INTO frames (
                        frame_id, project_id, filename, top_line, bottom_line, page_index,
                        file_size, status, extracted_line_count, custom_offset_y,
                        token_usage_json, bounding_boxes_json, model_used, created_at, arrow_count
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);""",
                    frame_rows
                )

        if clear_all_lines:
            c.execute("DELETE FROM document_lines WHERE project_id = ?;", (project_id,))
        elif deleted_lines:
            _delete_by_line_numbers(c, project_id, deleted_lines)

        if dirty_lines:
            line_rows = [
                _extract_line_row(project_id, lnum, ld, now)
                for lnum, ld in dirty_lines.items()
            ]
            if line_rows:
                c.executemany(
                    """INSERT OR REPLACE INTO document_lines (
                        project_id, line_number, line_text, confidence, frame_id, is_verified, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?);""",
                    line_rows
                )

        if vfs_files is not None:
            ensure_vfs_files_table(conn)
            _upsert_vfs_files_cursor(c, project_id, vfs_files, now)

        if telemetry is not None or token_stats is not None:
            c.execute(
                "INSERT OR REPLACE INTO project_telemetry (project_id, telemetry_json, token_stats_json, updated_at) VALUES (?, ?, ?, ?);",
                (
                    project_id,
                    json.dumps(telemetry or {}),
                    json.dumps(token_stats or {}),
                    now,
                )
            )

        c.execute("UPDATE projects SET updated_at = ? WHERE id = ?;", (now, project_id))
        conn.commit()


# =============================================================================
# PERMANENT PLATFORM MASTER FILE STORE & SCAN AUDIT REPOSITORY HELPERS
# (Backed by sql-scripts/003_create_platform_master_store.sql in central DB)
# =============================================================================

_PLATFORM_MASTER_SQL_PATH = Path(__file__).resolve().parents[1] / "sql-scripts" / "003_create_platform_master_store.sql"
_PLATFORM_HIERARCHY_SQL_PATH = Path(__file__).resolve().parents[1] / "sql-scripts" / "004_platform_hierarchy_and_dixui.sql"
_VALID_SCAN_AUDIT_CHANGE_STATUSES = frozenset({
    "unchanged_master_match",
    "unchanged_skip",
    "modified",
    "new",
    "unconfirmed_master",
})
_VALID_PLATFORM_REPO_KINDS = frozenset({
    "frontend_root",
    "ui_library",
    "microservice",
    "internal_package",
    "generator",
    "mock_adapter",
    "tool",
})
_VALID_PLATFORM_RELATION_TYPES = frozenset({
    "root",
    "api_call",
    "package_dep",
    "mock_adapter",
    "shared_lib",
    "manual",
})
_VALID_PLATFORM_LINK_TYPES = frozenset({
    "api_call",
    "package_dep",
    "mock_adapter",
    "shared_lib",
    "manual",
})
_CANONICAL_PLATFORM_PROJECT_IDS = frozenset({
    "dixui",
    "common-ui",
    "astro-ui",
    "insurance-app",
    "insurance-provider-adapter",
    "mock-ipa",
    "life-product-config",
    "entity-upgrader",
})


def _ensure_platform_project_hierarchy_columns(conn: sqlite3.Connection) -> bool:
    """
    Idempotently adds hierarchy columns to an existing `platform_projects` table before
    running `003`/`004` seed scripts so upgrading pre-hierarchy SQLite databases never fails.
    """
    try:
        tbl_exists = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='platform_projects';"
        ).fetchone()
        if not tbl_exists:
            return False
        pp_cols = {
            r["name"]
            for r in conn.execute("PRAGMA table_info(platform_projects);").fetchall()
        }
        altered = False
        for col_name, col_ddl in (
            ("parent_project_id", "TEXT"),
            ("repo_kind", "TEXT NOT NULL DEFAULT 'microservice'"),
            ("relation_type", "TEXT NOT NULL DEFAULT 'manual'"),
            ("package_name", "TEXT NOT NULL DEFAULT ''"),
            ("api_env_var", "TEXT NOT NULL DEFAULT ''"),
            ("source_status", "TEXT NOT NULL DEFAULT 'awaiting_source'"),
            ("sort_order", "INTEGER NOT NULL DEFAULT 100"),
            ("discovered_from_json", "TEXT NOT NULL DEFAULT '{}'"),
        ):
            if col_name not in pp_cols:
                conn.execute(f"ALTER TABLE platform_projects ADD COLUMN {col_name} {col_ddl};")
                altered = True
        if altered:
            conn.commit()
        return altered
    except sqlite3.Error:
        return False


def _migrate_dixui_rows_from_insurance_app(conn: sqlite3.Connection) -> int:
    """
    Migrates any legacy `DIXUI/...` rows that were previously classified under `insurance-app`
    (when `dixui` was an alias of `insurance-app`) cleanly over to the canonical `dixui` root project.
    """
    migrated = 0
    try:
        has_dixui = conn.execute(
            "SELECT 1 FROM platform_projects WHERE platform_project_id = 'dixui';"
        ).fetchone()
        if not has_dixui:
            return 0

        # 1. Migrate `platform_master_files` whose `full_path` starts with `DIXUI/`
        legacy_rows = conn.execute(
            """
            SELECT master_file_id, normalized_path, full_path, master_disk_path
            FROM platform_master_files
            WHERE platform_project_id = 'insurance-app'
              AND (
                  lower(full_path) LIKE 'dixui/%'
                  OR lower(full_path) LIKE '%/dixui/%'
                  OR lower(full_path) LIKE 'dixui\\%'
                  OR lower(source_bundle_id) LIKE '%dixui%'
              );
            """
        ).fetchall()
        for lr in legacy_rows:
            mf_id = str(lr["master_file_id"])
            np_val = str(lr["normalized_path"] or "")
            old_disk = str(lr["master_disk_path"] or "")
            new_disk = old_disk
            if old_disk:
                p_old = Path(old_disk)
                norm_old = old_disk.replace("\\", "/")
                if "/master_repo/insurance-app/" in norm_old:
                    tail = norm_old.split("/master_repo/insurance-app/", 1)[1]
                    p_new = Path(norm_old.split("/master_repo/insurance-app/", 1)[0]) / "master_repo" / "dixui" / tail
                    if p_old.exists() and not p_new.exists():
                        try:
                            p_new.parent.mkdir(parents=True, exist_ok=True)
                            import shutil as _shutil
                            _shutil.copy2(p_old, p_new)
                        except OSError:
                            pass
                    if p_new.exists():
                        new_disk = str(p_new)
            new_mf_id = f"mf_{hashlib.sha256(f'dixui:{np_val}'.encode('utf-8')).hexdigest()[:16]}"
            conflict = conn.execute(
                """
                SELECT 1 FROM platform_master_files
                WHERE platform_project_id = 'dixui' AND normalized_path = ?;
                """,
                (np_val,),
            ).fetchone()
            if conflict:
                conn.execute("DELETE FROM platform_master_files WHERE master_file_id = ?;", (mf_id,))
            else:
                id_taken = conn.execute(
                    "SELECT 1 FROM platform_master_files WHERE master_file_id = ? AND master_file_id != ?;",
                    (new_mf_id, mf_id),
                ).fetchone()
                target_id = mf_id if id_taken else new_mf_id
                conn.execute(
                    """
                    UPDATE platform_master_files
                    SET master_file_id = ?,
                        platform_project_id = 'dixui',
                        master_disk_path = ?,
                        updated_at = ?
                    WHERE master_file_id = ?;
                    """,
                    (target_id, new_disk, datetime.now().isoformat(), mf_id),
                )
                if target_id != mf_id:
                    conn.execute(
                        "UPDATE platform_scan_file_audits SET master_file_id = ? WHERE master_file_id = ?;",
                        (target_id, mf_id),
                    )
            migrated += 1

        # 1b. Re-key any previously migrated `dixui` rows that still hold legacy `insurance-app:<path>` PKs
        #     so `insurance-app` can insert matching relative paths (e.g. `Root/package.json`) without PK collision.
        rekeyed = 0
        for dr in conn.execute(
            "SELECT master_file_id, normalized_path FROM platform_master_files WHERE platform_project_id = 'dixui';"
        ).fetchall():
            cur_id = str(dr["master_file_id"])
            np_val = str(dr["normalized_path"] or "")
            legacy_ins_id = f"mf_{hashlib.sha256(f'insurance-app:{np_val}'.encode('utf-8')).hexdigest()[:16]}"
            canon_dix_id = f"mf_{hashlib.sha256(f'dixui:{np_val}'.encode('utf-8')).hexdigest()[:16]}"
            if cur_id == legacy_ins_id and cur_id != canon_dix_id:
                taken = conn.execute(
                    "SELECT 1 FROM platform_master_files WHERE master_file_id = ?;",
                    (canon_dix_id,),
                ).fetchone()
                if not taken:
                    conn.execute(
                        "UPDATE platform_master_files SET master_file_id = ? WHERE master_file_id = ?;",
                        (canon_dix_id, cur_id),
                    )
                    conn.execute(
                        "UPDATE platform_scan_file_audits SET master_file_id = ? WHERE master_file_id = ?;",
                        (canon_dix_id, cur_id),
                    )
                    rekeyed += 1

        # 2. Migrate `platform_scan_file_audits` belonging to DIXUI bundles
        conn.execute(
            """
            UPDATE platform_scan_file_audits
            SET platform_project_id = 'dixui'
            WHERE platform_project_id = 'insurance-app'
              AND (lower(bundle_id) LIKE '%dixui%' OR lower(normalized_path) LIKE 'dixui/%');
            """
        )
        if migrated > 0 or rekeyed > 0:
            conn.commit()
    except sqlite3.Error:
        pass
    return migrated


def _ensure_platform_master_store_tables(conn: sqlite3.Connection) -> None:
    """
    Ensures `platform_projects`, `platform_project_links`, `platform_master_files`,
    `platform_map_scans`, `platform_map_scan_parts`, and `platform_scan_file_audits` exist
    with all current hierarchy columns/constraints and canonical seed data (idempotent).
    """
    _ensure_platform_project_hierarchy_columns(conn)

    needs_bootstrap = False
    needs_hierarchy = False
    try:
        row = conn.execute("SELECT COUNT(*) AS cnt FROM platform_projects;").fetchone()
        has_dixui = conn.execute(
            "SELECT 1 FROM platform_projects WHERE platform_project_id = 'dixui';"
        ).fetchone()
        tbls = {
            r["name"]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' "
                "AND name IN ('platform_projects', 'platform_project_links', 'platform_master_files', "
                "'platform_scan_file_audits', 'platform_map_scans', 'platform_map_scan_parts');"
            ).fetchall()
        }
        if row is None or int(row["cnt"]) < 7 or len(tbls - {"platform_project_links"}) < 5:
            needs_bootstrap = True
        if has_dixui is None or "platform_project_links" not in tbls:
            needs_hierarchy = True
    except sqlite3.OperationalError:
        needs_bootstrap = True
        needs_hierarchy = True

    def _apply_sql_file(sql_path: Path) -> None:
        if not sql_path.exists():
            return
        sql_text = sql_path.read_text(encoding="utf-8")
        conn.executescript(sql_text)
        checksum = hashlib.sha256(sql_text.encode("utf-8")).hexdigest()
        try:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS dag_schema_migrations (
                    script_name TEXT PRIMARY KEY,
                    checksum TEXT NOT NULL,
                    applied_at TEXT NOT NULL
                );
                """
            )
            conn.execute(
                """
                INSERT INTO dag_schema_migrations (script_name, checksum, applied_at)
                VALUES (?, ?, ?)
                ON CONFLICT(script_name) DO UPDATE SET
                    checksum = excluded.checksum,
                    applied_at = excluded.applied_at;
                """,
                (sql_path.name, checksum, datetime.now().isoformat()),
            )
        except sqlite3.Error:
            pass
        conn.commit()

    if needs_bootstrap:
        if _PLATFORM_MASTER_SQL_PATH.exists():
            _apply_sql_file(_PLATFORM_MASTER_SQL_PATH)
        else:
            from services.dag_catalog_service import ensure_dag_catalog_initialized
            ensure_dag_catalog_initialized(conn=conn)

    if needs_hierarchy or needs_bootstrap:
        _ensure_platform_project_hierarchy_columns(conn)
        _apply_sql_file(_PLATFORM_HIERARCHY_SQL_PATH)
        _migrate_dixui_rows_from_insurance_app(conn)

    # Additive schema upgrade for pre-existing `platform_master_files` / `platform_scan_file_audits` tables
    try:
        mf_cols = {
            r["name"]
            for r in conn.execute("PRAGMA table_info(platform_master_files);").fetchall()
        }
        altered = False
        for col_name, col_ddl in (
            ("verified_lines", "INTEGER NOT NULL DEFAULT 0"),
            ("verified_bytes", "INTEGER NOT NULL DEFAULT 0"),
            ("verified_chars", "INTEGER NOT NULL DEFAULT 0"),
            ("master_disk_path", "TEXT NOT NULL DEFAULT ''"),
            ("is_100pct_confirmed", "INTEGER NOT NULL DEFAULT 0"),
            ("last_verified_scan_id", "TEXT"),
        ):
            if col_name not in mf_cols:
                conn.execute(f"ALTER TABLE platform_master_files ADD COLUMN {col_name} {col_ddl};")
                altered = True
        if altered:
            conn.execute(
                """
                UPDATE platform_master_files
                SET is_100pct_confirmed = CASE WHEN verified_100pct = 1 THEN 1 ELSE is_100pct_confirmed END,
                    verified_lines = CASE WHEN verified_lines = 0 THEN declared_lines ELSE verified_lines END,
                    verified_bytes = CASE WHEN verified_bytes = 0 THEN declared_bytes ELSE verified_bytes END,
                    verified_chars = CASE WHEN verified_chars = 0 THEN declared_chars ELSE verified_chars END;
                """
            )
            conn.commit()

        # Upgrade `platform_scan_file_audits` CHECK constraint if created before `unchanged_master_match`
        aud_ddl_row = conn.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name='platform_scan_file_audits';"
        ).fetchone()
        aud_ddl = str((aud_ddl_row["sql"] if aud_ddl_row else "") or "")
        if aud_ddl and "unchanged_master_match" not in aud_ddl:
            conn.executescript(
                """
                ALTER TABLE platform_scan_file_audits RENAME TO _platform_scan_file_audits_old;
                CREATE TABLE platform_scan_file_audits (
                    audit_id TEXT PRIMARY KEY,
                    bundle_id TEXT NOT NULL,
                    project_id TEXT NOT NULL,
                    platform_project_id TEXT NOT NULL,
                    normalized_path TEXT NOT NULL,
                    part_number INTEGER,
                    start_line INTEGER,
                    end_line INTEGER,
                    scan_lines INTEGER,
                    scan_bytes INTEGER,
                    scan_chars INTEGER,
                    scan_type TEXT,
                    master_file_id TEXT,
                    change_status TEXT CHECK (
                        change_status IN (
                            'unchanged_master_match',
                            'unchanged_skip',
                            'modified',
                            'new',
                            'unconfirmed_master'
                        )
                    ),
                    auto_skipped INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                );
                INSERT INTO platform_scan_file_audits
                SELECT * FROM _platform_scan_file_audits_old;
                DROP TABLE _platform_scan_file_audits_old;
                CREATE INDEX IF NOT EXISTS idx_platform_scan_audits_bundle_proj
                    ON platform_scan_file_audits(bundle_id, project_id);
                CREATE INDEX IF NOT EXISTS idx_platform_scan_audits_platform_path
                    ON platform_scan_file_audits(platform_project_id, normalized_path);
                CREATE INDEX IF NOT EXISTS idx_platform_scan_audits_status
                    ON platform_scan_file_audits(platform_project_id, change_status);
                """
            )
            conn.commit()

        # Ensure `scan_id` column and index exist on `platform_scan_file_audits`
        aud_cols = {
            r["name"]
            for r in conn.execute("PRAGMA table_info(platform_scan_file_audits);").fetchall()
        }
        if "scan_id" not in aud_cols:
            conn.execute("ALTER TABLE platform_scan_file_audits ADD COLUMN scan_id TEXT;")
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_platform_scan_audits_scan_id "
                "ON platform_scan_file_audits(scan_id);"
            )
            conn.commit()
    except sqlite3.Error:
        pass


def _normalize_platform_rel_path(raw_path: str) -> str:
    """Normalizes a file path to forward-slash relative form without leading `./` or `/`."""
    s = str(raw_path or "").strip().replace("\\", "/")
    s = re.sub(r"/{2,}", "/", s)
    while s.startswith("./"):
        s = s[2:]
    s = s.lstrip("/")
    return s


def _compact_alias_key(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(text or "").lower())


def _tokenize_identifier_segments(text: str) -> List[str]:
    """Splits CamelCase, kebab-case, snake_case, and slash-delimited text into lowercase tokens."""
    s = str(text or "").strip()
    if not s:
        return []
    spaced = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", s)
    spaced = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1 \2", spaced)
    return [tok.lower() for tok in re.split(r"[^A-Za-z0-9]+", spaced) if tok]


def _hydrate_platform_project_row(row: Any) -> Dict[str, Any]:
    d = dict(row)
    aliases = _safe_json_loads(d.get("path_aliases_json"), [])
    d["path_aliases"] = [str(a).strip() for a in aliases if str(a or "").strip()]
    d["parent_project_id"] = str(d.get("parent_project_id") or "").strip() or None
    d["repo_kind"] = str(d.get("repo_kind") or "microservice").strip() or "microservice"
    d["relation_type"] = str(d.get("relation_type") or ("root" if d["parent_project_id"] is None and d.get("platform_project_id") == "dixui" else "manual")).strip() or "manual"
    d["package_name"] = str(d.get("package_name") or "").strip()
    d["api_env_var"] = str(d.get("api_env_var") or "").strip()
    d["source_status"] = str(d.get("source_status") or "awaiting_source").strip() or "awaiting_source"
    d["sort_order"] = int(d.get("sort_order") if d.get("sort_order") is not None else 100)
    disc = _safe_json_loads(d.get("discovered_from_json"), {})
    d["discovered_from"] = disc if isinstance(disc, dict) else {}
    return d


def _strip_bundle_suffixes(name: str) -> str:
    """
    Removes common Analyzer bundle / branch suffixes from a bundle name or folder name
    (e.g., `InsuranceApp_impact`, `MockInsuranceProviderAdapter_develop`, `DIXUI_impact_part1.md`,
    `commonui_main`, `AstroUI_map.md`) to recover the canonical project prefix.
    """
    s = str(name or "").strip()
    if not s:
        return ""
    s = re.sub(r"\.(?:md|markdown|json)$", "", s, flags=re.IGNORECASE)
    s = re.sub(r"(?:^|[_-])(?:part\d+|map)$", "", s, flags=re.IGNORECASE)
    s = re.sub(
        r"[_-](?:impact|develop|dev|main|master|prod|production|staging|stage|release|feature|hotfix|snapshot|bundle|scan|v\d+(?:\.\d+)*|\d{2,4}[-_]\d{2}[-_]\d{2}.*)$",
        "",
        s,
        flags=re.IGNORECASE,
    )
    return s.strip(" _-/")


def resolve_platform_project_for_path(
    raw_path: str,
    bundle_name: str = "",
) -> Optional[Dict[str, Any]]:
    """
    Resolves a `_map.md` / `map.json` file path (and optional bundle name) to one of the
    7 canonical seeded `platform_projects` rows using alias-aware longest/exact-prefix scoring.

    Ensures longer, more specific aliases (e.g. `MockInsuranceProviderAdapter`, `mock-ipa`)
    always outrank shorter subsets (`InsuranceProviderAdapter`, `ipa`).
    Returns the hydrated project dict enriched with `matched_alias` and `normalized_path`
    (relative to the resolved platform project root), or `None` if no project matches.
    """
    clean_path = _normalize_platform_rel_path(raw_path)
    clean_bundle = str(bundle_name or "").strip()
    if not clean_path and not clean_bundle:
        return None

    with get_connection() as conn:
        _ensure_platform_master_store_tables(conn)
        rows = conn.execute(
            "SELECT * FROM platform_projects ORDER BY rowid ASC;"
        ).fetchall()

    if not rows:
        return None

    path_segments = [seg for seg in clean_path.split("/") if seg]
    first_seg = path_segments[0] if path_segments else ""
    first_seg_low = first_seg.lower()
    first_seg_compact = _compact_alias_key(first_seg)
    first_seg_stripped = _strip_bundle_suffixes(first_seg)
    first_seg_stripped_compact = _compact_alias_key(first_seg_stripped)

    bundle_low = clean_bundle.lower()
    bundle_compact = _compact_alias_key(clean_bundle)
    bundle_stripped = _strip_bundle_suffixes(clean_bundle)
    bundle_stripped_low = bundle_stripped.lower()
    bundle_stripped_compact = _compact_alias_key(bundle_stripped)

    later_segments = path_segments[1:] if len(path_segments) > 1 else []
    later_seg_lows = [seg.lower() for seg in later_segments]
    later_seg_compacts = [_compact_alias_key(seg) for seg in later_segments]
    later_seg_stripped_compacts = [_compact_alias_key(_strip_bundle_suffixes(seg)) for seg in later_segments]

    all_tokens_path = set(_tokenize_identifier_segments(clean_path))
    all_tokens_bundle = set(_tokenize_identifier_segments(clean_bundle))

    best_score = -1
    best_match: Optional[Dict[str, Any]] = None
    best_alias = ""
    best_strip_first_seg = False
    best_strip_seg_idx: Optional[int] = None

    for r in rows:
        proj = _hydrate_platform_project_row(r)
        candidate_aliases: List[str] = []
        seen_a: set[str] = set()
        for raw_a in [proj["platform_project_id"], proj["slug"], *proj["path_aliases"]]:
            a_str = str(raw_a or "").strip()
            if a_str and a_str.lower() not in seen_a:
                seen_a.add(a_str.lower())
                candidate_aliases.append(a_str)

        for alias in candidate_aliases:
            a_low = alias.lower()
            a_compact = _compact_alias_key(alias)
            if not a_compact:
                continue
            a_len = len(a_compact)
            a_tokens = _tokenize_identifier_segments(alias)

            score = -1
            strip_first = False
            strip_idx: Optional[int] = None

            # Tier 1: Exact match against first path segment (e.g. `InsuranceApp/src/a.ts`, `MockInsuranceProviderAdapter/a.ts`)
            if first_seg and (first_seg_low == a_low or first_seg_compact == a_compact):
                score = 1200 + a_len
                strip_first = True
            # Tier 2: Stripped first path segment matches exactly (e.g. `InsuranceApp_impact/src/a.ts`)
            elif first_seg and first_seg_stripped_compact and first_seg_stripped_compact == a_compact:
                score = 1050 + a_len
                strip_first = True
            # Tier 3: First path segment starts with alias + delimiter (e.g. `mock-ipa-dev/...`, `commonui_branch/...`)
            elif first_seg and (
                re.match(rf"^{re.escape(a_low)}(?:[_.\-\s]|$)", first_seg_low)
                or (a_len >= 4 and first_seg_compact.startswith(a_compact))
            ):
                score = 920 + a_len
                strip_first = True
            # Tier 4: Exact match against bundle_name or stripped bundle_name (e.g. `DIXUI_impact`, `commonui_develop`)
            elif clean_bundle and (
                bundle_low == a_low
                or bundle_compact == a_compact
                or bundle_stripped_low == a_low
                or (bundle_stripped_compact and bundle_stripped_compact == a_compact)
            ):
                score = 820 + a_len
            # Tier 5: bundle_name starts with alias + delimiter (e.g. `MockInsuranceProviderAdapter_develop`)
            elif clean_bundle and (
                re.match(rf"^{re.escape(a_low)}(?:[_.\-\s]|$)", bundle_low)
                or (a_len >= 4 and bundle_compact.startswith(a_compact))
            ):
                score = 700 + a_len
            # Tier 6: Exact match on any inner folder segment (e.g. `repos/CommonUI/src/Button.tsx`)
            else:
                for idx_l, (sl, sc, ssc) in enumerate(zip(later_seg_lows, later_seg_compacts, later_seg_stripped_compacts)):
                    if sl == a_low or sc == a_compact or (ssc and ssc == a_compact):
                        score = 600 + a_len
                        strip_idx = idx_l + 1
                        break
                # Tier 7: Token-boundary match in bundle_name or path (prevents false substring hits like `ipa` in `ziparchive`)
                if score < 0 and a_tokens:
                    a_tok_set = set(a_tokens)
                    if clean_bundle and a_tok_set.issubset(all_tokens_bundle):
                        score = 480 + a_len
                    elif clean_path and len(a_tokens) >= 2 and a_tok_set.issubset(all_tokens_path):
                        score = 420 + a_len

            if score > best_score:
                best_score = score
                best_match = proj
                best_alias = alias
                best_strip_first_seg = strip_first
                best_strip_seg_idx = strip_idx

    if best_match is None:
        return None

    rel_norm = clean_path
    if best_strip_first_seg and len(path_segments) > 1:
        rel_norm = "/".join(path_segments[1:])
    elif best_strip_seg_idx is not None and len(path_segments) > best_strip_seg_idx + 1:
        rel_norm = "/".join(path_segments[best_strip_seg_idx + 1:])

    result = dict(best_match)
    result["matched_alias"] = best_alias
    result["normalized_path"] = rel_norm
    return result


def get_platform_projects_with_stats() -> List[Dict[str, Any]]:
    """
    Returns all seeded `platform_projects` in canonical order along with aggregated
    master file counts, 100%-verified counts, line/byte/char totals, last confirmation
    timestamp, and scan audit status counts.
    """
    with get_connection() as conn:
        _ensure_platform_master_store_tables(conn)
        rows = conn.execute(
            """
            SELECT
                p.platform_project_id,
                p.slug,
                p.display_name,
                p.path_aliases_json,
                p.created_at,
                p.updated_at,
                COALESCE(mf.total_master_files, 0) AS total_master_files,
                COALESCE(mf.verified_100pct_files, 0) AS verified_100pct_files,
                COALESCE(mf.unconfirmed_files, 0) AS unconfirmed_files,
                COALESCE(mf.total_declared_lines, 0) AS total_declared_lines,
                COALESCE(mf.total_declared_bytes, 0) AS total_declared_bytes,
                COALESCE(mf.total_declared_chars, 0) AS total_declared_chars,
                mf.last_confirmed_at,
                COALESCE(au.total_audits, 0) AS total_audits,
                COALESCE(au.unchanged_skip_count, 0) AS unchanged_skip_count,
                COALESCE(au.modified_count, 0) AS modified_count,
                COALESCE(au.new_count, 0) AS new_count,
                COALESCE(au.unconfirmed_master_count, 0) AS unconfirmed_master_count,
                COALESCE(au.auto_skipped_count, 0) AS auto_skipped_count
            FROM platform_projects p
            LEFT JOIN (
                SELECT
                    platform_project_id,
                    COUNT(*) AS total_master_files,
                    SUM(CASE WHEN verified_100pct = 1 THEN 1 ELSE 0 END) AS verified_100pct_files,
                    SUM(CASE WHEN verified_100pct = 0 THEN 1 ELSE 0 END) AS unconfirmed_files,
                    SUM(COALESCE(declared_lines, 0)) AS total_declared_lines,
                    SUM(COALESCE(declared_bytes, 0)) AS total_declared_bytes,
                    SUM(COALESCE(declared_chars, 0)) AS total_declared_chars,
                    MAX(CASE WHEN verified_100pct = 1 THEN confirmed_at ELSE NULL END) AS last_confirmed_at
                FROM platform_master_files
                GROUP BY platform_project_id
            ) mf ON mf.platform_project_id = p.platform_project_id
            LEFT JOIN (
                SELECT
                    platform_project_id,
                    COUNT(*) AS total_audits,
                    SUM(CASE WHEN change_status IN ('unchanged_skip', 'unchanged_master_match') THEN 1 ELSE 0 END) AS unchanged_skip_count,
                    SUM(CASE WHEN change_status = 'modified' THEN 1 ELSE 0 END) AS modified_count,
                    SUM(CASE WHEN change_status = 'new' THEN 1 ELSE 0 END) AS new_count,
                    SUM(CASE WHEN change_status = 'unconfirmed_master' THEN 1 ELSE 0 END) AS unconfirmed_master_count,
                    SUM(CASE WHEN auto_skipped = 1 THEN 1 ELSE 0 END) AS auto_skipped_count
                FROM platform_scan_file_audits
                GROUP BY platform_project_id
            ) au ON au.platform_project_id = p.platform_project_id
            ORDER BY p.rowid ASC;
            """
        ).fetchall()

    out: List[Dict[str, Any]] = []
    for r in rows:
        item = _hydrate_platform_project_row(r)
        item["audit_counts"] = {
            "total": int(item.get("total_audits") or 0),
            "unchanged_skip": int(item.get("unchanged_skip_count") or 0),
            "modified": int(item.get("modified_count") or 0),
            "new": int(item.get("new_count") or 0),
            "unconfirmed_master": int(item.get("unconfirmed_master_count") or 0),
            "auto_skipped": int(item.get("auto_skipped_count") or 0),
        }
        out.append(item)
    return out


def get_master_file(
    platform_project_id: str,
    normalized_path: str,
) -> Optional[Dict[str, Any]]:
    """Retrieves the stored master copy for `(platform_project_id, normalized_path)` if present."""
    pid = str(platform_project_id or "").strip()
    norm = _normalize_platform_rel_path(normalized_path)
    if not pid or not norm:
        return None
    with get_connection() as conn:
        _ensure_platform_master_store_tables(conn)
        row = conn.execute(
            """
            SELECT *
            FROM platform_master_files
            WHERE platform_project_id = ? AND normalized_path = ?
            LIMIT 1;
            """,
            (pid, norm),
        ).fetchone()
        return dict(row) if row is not None else None


def get_master_file_by_id(master_file_id: str) -> Optional[Dict[str, Any]]:
    """Retrieves a stored master file row by its `master_file_id` primary key."""
    mfid = str(master_file_id or "").strip()
    if not mfid:
        return None
    with get_connection() as conn:
        _ensure_platform_master_store_tables(conn)
        row = conn.execute(
            """
            SELECT *
            FROM platform_master_files
            WHERE master_file_id = ?
            LIMIT 1;
            """,
            (mfid,),
        ).fetchone()
        return dict(row) if row is not None else None


def get_latest_map_scan_id(bundle_id: str = "") -> Optional[str]:
    """Returns the most recent `scan_id` recorded in `platform_map_scans` (optionally filtered by `bundle_id`)."""
    b_id = str(bundle_id or "").strip()
    with get_connection() as conn:
        _ensure_platform_master_store_tables(conn)
        if b_id:
            row = conn.execute(
                """
                SELECT scan_id
                FROM platform_map_scans
                WHERE bundle_id = ?
                ORDER BY created_at DESC
                LIMIT 1;
                """,
                (b_id,),
            ).fetchone()
            if row is not None and row["scan_id"]:
                return str(row["scan_id"])
        row = conn.execute(
            """
            SELECT scan_id
            FROM platform_map_scans
            ORDER BY created_at DESC
            LIMIT 1;
            """
        ).fetchone()
        return str(row["scan_id"]) if (row is not None and row["scan_id"]) else None


def _materialize_master_file_to_disk(
    platform_project_id: str,
    normalized_path: str,
    content: str,
    explicit_disk_path: Optional[str] = None,
) -> str:
    """
    Writes a 100%-confirmed master file safely under
    `<DB_PATH.parent>/master_repo/<platform_id>/<normalized_path>`
    (which resolves to `server/storage/master_repo/<platform_id>/<normalized_path>` in production).
    """
    if explicit_disk_path:
        target = Path(explicit_disk_path)
    else:
        base_dir = (DB_PATH.parent / "master_repo" / re.sub(r"[^a-zA-Z0-9._-]+", "_", platform_project_id)).resolve()
        safe_parts = [p for p in _normalize_platform_rel_path(normalized_path).split("/") if p and p not in (".", "..")]
        target = (base_dir / Path(*safe_parts)).resolve() if safe_parts else (base_dir / "file.txt").resolve()
        # Containment guard against path traversal
        try:
            target.relative_to(base_dir)
        except ValueError:
            target = (base_dir / hashlib.sha256(normalized_path.encode("utf-8")).hexdigest()[:16]).resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8", newline="")
    return str(target)


def upsert_confirmed_master_file(
    platform_project_id: str,
    normalized_path: str,
    content: str,
    *,
    full_path: Optional[str] = None,
    file_name: Optional[str] = None,
    dir_path: Optional[str] = None,
    file_type: Optional[str] = None,
    declared_lines: Optional[int] = None,
    declared_bytes: Optional[int] = None,
    declared_chars: Optional[int] = None,
    verified_lines: Optional[int] = None,
    verified_bytes: Optional[int] = None,
    verified_chars: Optional[int] = None,
    content_sha256: Optional[str] = None,
    master_disk_path: Optional[str] = None,
    verified_100pct: Any = True,
    is_100pct_confirmed: Optional[Any] = None,
    materialize_to_disk: bool = True,
    source_bundle_id: Optional[str] = None,
    source_project_id: Optional[str] = None,
    last_verified_scan_id: Optional[str] = None,
    master_file_id: Optional[str] = None,
    confirmed_at: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Upserts a file into `platform_master_files`.

    Strict confirmation preservation rule:
      - If an existing row for `(platform_project_id, normalized_path)` already has
        `verified_100pct = 1` / `is_100pct_confirmed = 1`, it is ONLY overwritten when
        the incoming file is also 100% confirmed. An unconfirmed (`0`) incoming file
        will NEVER downgrade or overwrite a 100%-confirmed master copy.
    """
    pid = str(platform_project_id or "").strip()
    norm = _normalize_platform_rel_path(normalized_path)
    if not pid:
        raise ValueError("platform_project_id is required")
    if not norm:
        raise ValueError("normalized_path is required")

    text_content = "" if content is None else str(content)
    raw_conf = is_100pct_confirmed if is_100pct_confirmed is not None else verified_100pct
    incoming_verified = 1 if bool(int(raw_conf) if isinstance(raw_conf, (int, bool)) else raw_conf) else 0
    now = datetime.now().isoformat()
    eff_confirmed_at = str(confirmed_at or now)
    eff_scan_id = str(last_verified_scan_id).strip() if last_verified_scan_id else None

    eff_full_path = _normalize_platform_rel_path(full_path) if full_path else norm
    if "/" in norm:
        derived_dir, derived_name = norm.rsplit("/", 1)
    else:
        derived_dir, derived_name = ".", norm
    eff_file_name = str(file_name or derived_name).strip() or derived_name
    eff_dir_path = str(dir_path if dir_path is not None else derived_dir).strip().replace("\\", "/") or "."
    if file_type is not None:
        eff_file_type = str(file_type).strip().lower()
    else:
        ext_val = Path(eff_file_name).suffix.lower()
        eff_file_type = ext_val if ext_val else ""

    eff_lines = int(declared_lines) if declared_lines is not None else len(text_content.splitlines())
    eff_bytes = int(declared_bytes) if declared_bytes is not None else len(text_content.encode("utf-8"))
    eff_chars = int(declared_chars) if declared_chars is not None else len(text_content)
    eff_v_lines = int(verified_lines) if verified_lines is not None else (eff_lines if incoming_verified == 1 else 0)
    eff_v_bytes = int(verified_bytes) if verified_bytes is not None else (eff_bytes if incoming_verified == 1 else 0)
    eff_v_chars = int(verified_chars) if verified_chars is not None else (eff_chars if incoming_verified == 1 else 0)
    eff_sha256 = str(content_sha256 or hashlib.sha256(text_content.encode("utf-8")).hexdigest())

    eff_disk_path = str(master_disk_path or "").strip()
    if incoming_verified == 1 and materialize_to_disk:
        try:
            eff_disk_path = _materialize_master_file_to_disk(pid, norm, text_content, eff_disk_path or None)
        except Exception:
            pass

    with get_connection() as conn:
        _ensure_platform_master_store_tables(conn)
        existing_row = conn.execute(
            """
            SELECT *
            FROM platform_master_files
            WHERE platform_project_id = ? AND normalized_path = ?
            LIMIT 1;
            """,
            (pid, norm),
        ).fetchone()

        if existing_row is not None:
            existing = dict(existing_row)
            existing_confirmed = 1 if (int(existing.get("verified_100pct") or 0) == 1 or int(existing.get("is_100pct_confirmed") or 0) == 1) else 0
            if existing_confirmed == 1 and incoming_verified == 0:
                existing["overwritten"] = False
                existing["preserved_confirmed_master"] = True
                existing["action"] = "preserved_confirmed_master"
                return existing

            next_confirmed_at = eff_confirmed_at if incoming_verified == 1 else str(existing.get("confirmed_at") or eff_confirmed_at)
            next_disk_path = eff_disk_path or str(existing.get("master_disk_path") or "")
            next_scan_id = eff_scan_id or existing.get("last_verified_scan_id")
            conn.execute(
                """
                UPDATE platform_master_files
                SET full_path = ?,
                    file_name = ?,
                    dir_path = ?,
                    file_type = ?,
                    declared_lines = ?,
                    declared_bytes = ?,
                    declared_chars = ?,
                    verified_lines = ?,
                    verified_bytes = ?,
                    verified_chars = ?,
                    content = ?,
                    content_sha256 = ?,
                    master_disk_path = ?,
                    verified_100pct = ?,
                    is_100pct_confirmed = ?,
                    source_bundle_id = ?,
                    source_project_id = ?,
                    last_verified_scan_id = ?,
                    confirmed_at = ?,
                    updated_at = ?
                WHERE master_file_id = ?;
                """,
                (
                    eff_full_path,
                    eff_file_name,
                    eff_dir_path,
                    eff_file_type,
                    eff_lines,
                    eff_bytes,
                    eff_chars,
                    eff_v_lines,
                    eff_v_bytes,
                    eff_v_chars,
                    text_content,
                    eff_sha256,
                    next_disk_path,
                    incoming_verified,
                    incoming_verified,
                    source_bundle_id,
                    source_project_id,
                    next_scan_id,
                    next_confirmed_at,
                    now,
                    existing["master_file_id"],
                ),
            )
            conn.commit()
            updated = dict(
                conn.execute(
                    "SELECT * FROM platform_master_files WHERE master_file_id = ?;",
                    (existing["master_file_id"],),
                ).fetchone()
            )
            updated["overwritten"] = True
            updated["preserved_confirmed_master"] = False
            updated["action"] = "updated"
            return updated

        eff_master_id = str(
            master_file_id
            or f"mf_{hashlib.sha256(f'{pid}:{norm}'.encode('utf-8')).hexdigest()[:16]}"
        )
        if conn.execute(
            "SELECT 1 FROM platform_master_files WHERE master_file_id = ?;",
            (eff_master_id,),
        ).fetchone() is not None:
            eff_master_id = f"mf_{hashlib.sha256(f'{pid}:{norm}:{uuid.uuid4().hex}'.encode('utf-8')).hexdigest()[:16]}"
        conn.execute(
            """
            INSERT INTO platform_master_files (
                master_file_id,
                platform_project_id,
                normalized_path,
                full_path,
                file_name,
                dir_path,
                file_type,
                declared_lines,
                declared_bytes,
                declared_chars,
                verified_lines,
                verified_bytes,
                verified_chars,
                content,
                content_sha256,
                master_disk_path,
                verified_100pct,
                is_100pct_confirmed,
                source_bundle_id,
                source_project_id,
                last_verified_scan_id,
                confirmed_at,
                updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                eff_master_id,
                pid,
                norm,
                eff_full_path,
                eff_file_name,
                eff_dir_path,
                eff_file_type,
                eff_lines,
                eff_bytes,
                eff_chars,
                eff_v_lines,
                eff_v_bytes,
                eff_v_chars,
                text_content,
                eff_sha256,
                eff_disk_path,
                incoming_verified,
                incoming_verified,
                source_bundle_id,
                source_project_id,
                eff_scan_id,
                eff_confirmed_at,
                now,
            ),
        )
        conn.commit()
        inserted = dict(
            conn.execute(
                "SELECT * FROM platform_master_files WHERE master_file_id = ?;",
                (eff_master_id,),
            ).fetchone()
        )
        inserted["overwritten"] = True
        inserted["preserved_confirmed_master"] = False
        inserted["action"] = "inserted"
        return inserted


def list_platform_master_files(
    platform_project_id: Optional[str] = None,
    *,
    include_content: bool = True,
    verified_only: bool = False,
) -> List[Dict[str, Any]]:
    """
    Lists persistent master files across all platform projects or filtered to a single
    `platform_project_id`.
    """
    cols = (
        "*"
        if include_content
        else (
            "master_file_id, platform_project_id, normalized_path, full_path, file_name, "
            "dir_path, file_type, declared_lines, declared_bytes, declared_chars, "
            "verified_lines, verified_bytes, verified_chars, content_sha256, "
            "master_disk_path, verified_100pct, is_100pct_confirmed, "
            "source_bundle_id, source_project_id, last_verified_scan_id, "
            "confirmed_at, updated_at"
        )
    )
    where_clauses: List[str] = []
    params: List[Any] = []
    if platform_project_id is not None and str(platform_project_id).strip():
        where_clauses.append("platform_project_id = ?")
        params.append(str(platform_project_id).strip())
    if verified_only:
        where_clauses.append("verified_100pct = 1")
    where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""

    with get_connection() as conn:
        _ensure_platform_master_store_tables(conn)
        rows = conn.execute(
            f"""
            SELECT {cols}
            FROM platform_master_files
            {where_sql}
            ORDER BY platform_project_id ASC, normalized_path ASC;
            """,
            tuple(params),
        ).fetchall()
        return [dict(r) for r in rows]


def record_scan_file_audits(
    bundle_id: str,
    project_id: str,
    records: List[Dict[str, Any]],
    *,
    scan_id: Optional[str] = None,
) -> int:
    """
    Persists per-file `_map.md` / `map.json` attribute comparison audit rows into
    `platform_scan_file_audits` in a single atomic transaction. Returns the number
    of audit rows written.
    """
    if not records:
        return 0
    b_id = str(bundle_id or "").strip()
    p_id = str(project_id or "").strip()
    if not b_id:
        raise ValueError("bundle_id is required")
    if not p_id:
        raise ValueError("project_id is required")

    now = datetime.now().isoformat()
    default_scan_id = str(scan_id).strip() if scan_id else None
    rows_to_insert: List[tuple] = []
    for rec in records:
        if not isinstance(rec, dict):
            continue
        change_status = str(rec.get("change_status") or "").strip()
        if change_status not in _VALID_SCAN_AUDIT_CHANGE_STATUSES:
            raise ValueError(
                f"Invalid change_status '{change_status}'; must be one of {sorted(_VALID_SCAN_AUDIT_CHANGE_STATUSES)}"
            )
        platform_pid = str(rec.get("platform_project_id") or "").strip()
        if not platform_pid:
            raise ValueError("Each audit record requires platform_project_id")
        norm_path = _normalize_platform_rel_path(str(rec.get("normalized_path") or ""))
        if not norm_path:
            raise ValueError("Each audit record requires normalized_path")

        audit_id = str(rec.get("audit_id") or f"aud_{uuid.uuid4().hex[:16]}")
        rec_scan_id = str(rec.get("scan_id") or "").strip() or default_scan_id
        auto_skipped_raw = rec.get("auto_skipped")
        if auto_skipped_raw is None:
            auto_skipped = 1 if change_status in ("unchanged_skip", "unchanged_master_match") else 0
        else:
            auto_skipped = 1 if bool(auto_skipped_raw) else 0

        rows_to_insert.append((
            audit_id,
            rec_scan_id,
            b_id,
            p_id,
            platform_pid,
            norm_path,
            int(rec["part_number"]) if rec.get("part_number") is not None else None,
            int(rec["start_line"]) if rec.get("start_line") is not None else None,
            int(rec["end_line"]) if rec.get("end_line") is not None else None,
            int(rec["scan_lines"]) if rec.get("scan_lines") is not None else None,
            int(rec["scan_bytes"]) if rec.get("scan_bytes") is not None else None,
            int(rec["scan_chars"]) if rec.get("scan_chars") is not None else None,
            str(rec.get("scan_type") or "") if rec.get("scan_type") is not None else None,
            str(rec["master_file_id"]) if rec.get("master_file_id") else None,
            change_status,
            auto_skipped,
            str(rec.get("created_at") or now),
        ))

    if not rows_to_insert:
        return 0

    with get_connection() as conn:
        _ensure_platform_master_store_tables(conn)
        conn.executemany(
            """
            INSERT OR REPLACE INTO platform_scan_file_audits (
                audit_id,
                scan_id,
                bundle_id,
                project_id,
                platform_project_id,
                normalized_path,
                part_number,
                start_line,
                end_line,
                scan_lines,
                scan_bytes,
                scan_chars,
                scan_type,
                master_file_id,
                change_status,
                auto_skipped,
                created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            rows_to_insert,
        )
        conn.commit()
    return len(rows_to_insert)


def record_platform_map_scan(
    *,
    bundle_id: str,
    bundle_name: str,
    map_file_name: str,
    parts: List[Dict[str, Any]],
    master_diff_summary: Dict[str, Any],
    map_end_line: int = 0,
    map_frames_captured: int = 0,
    scan_id: Optional[str] = None,
) -> str:
    """
    Records a G1 `_map.md` scan and its per-part summary rows into
    `platform_map_scans` and `platform_map_scan_parts`. Returns `scan_id`.
    """
    now = datetime.now().isoformat()
    eff_scan_id = str(scan_id or f"scan_{uuid.uuid4().hex[:16]}")
    per_part = (master_diff_summary or {}).get("per_part") or {}

    with get_connection() as conn:
        _ensure_platform_master_store_tables(conn)
        conn.execute(
            """
            INSERT OR REPLACE INTO platform_map_scans (
                scan_id, bundle_id, bundle_name, map_file_name,
                total_parts, total_files,
                unchanged_skipped, modified_count, new_count, unconfirmed_master_count,
                estimated_lines_saved, map_end_line, map_frames_captured,
                summary_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                eff_scan_id,
                str(bundle_id or ""),
                str(bundle_name or ""),
                str(map_file_name or ""),
                len(parts or []),
                int((master_diff_summary or {}).get("total_files") or 0),
                int((master_diff_summary or {}).get("unchanged_skipped") or 0),
                int((master_diff_summary or {}).get("modified") or 0),
                int((master_diff_summary or {}).get("new") or 0),
                int((master_diff_summary or {}).get("unconfirmed_master") or 0),
                int((master_diff_summary or {}).get("estimated_lines_saved") or 0),
                int(map_end_line or 0),
                int(map_frames_captured or 0),
                json.dumps(master_diff_summary or {}),
                now,
            ),
        )
        part_rows = []
        for pt in (parts or []):
            if not isinstance(pt, dict):
                continue
            pno = int(pt.get("part_number") or 0)
            p_diff = per_part.get(pno) or per_part.get(str(pno)) or {}
            part_rows.append((
                f"{eff_scan_id}_p{pno}",
                eff_scan_id,
                str(bundle_id or ""),
                str(pt.get("project_id") or ""),
                pno,
                str(pt.get("file_name") or ""),
                int(pt.get("files_in_part") or len(pt.get("codescan_index") or [])),
                int(pt.get("declared_lines") or 0),
                int(pt.get("part_size_bytes") or 0),
                int(pt.get("declared_chars") or 0),
                int(p_diff.get("unchanged_skipped") or 0),
                int(p_diff.get("modified") or 0),
                int(p_diff.get("new") or 0),
                int(p_diff.get("estimated_lines_saved") or 0),
                now,
            ))
        if part_rows:
            conn.executemany(
                """
                INSERT OR REPLACE INTO platform_map_scan_parts (
                    scan_part_id, scan_id, bundle_id, project_id, part_number,
                    file_name, files_in_part, declared_lines, declared_bytes, declared_chars,
                    unchanged_skipped, modified_count, new_count, estimated_lines_saved, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                part_rows,
            )
        conn.commit()
    return eff_scan_id


def get_platform_project(platform_id_or_slug: str) -> Optional[Dict[str, Any]]:
    """Fetches a seeded `platform_projects` row by `platform_project_id` or `slug`."""
    key = str(platform_id_or_slug or "").strip()
    if not key:
        return None
    with get_connection() as conn:
        _ensure_platform_master_store_tables(conn)
        row = conn.execute(
            """
            SELECT *
            FROM platform_projects
            WHERE lower(platform_project_id) = lower(?) OR lower(slug) = lower(?)
            LIMIT 1;
            """,
            (key, key),
        ).fetchone()
        return _hydrate_platform_project_row(row) if row is not None else None


def get_platform_projects_dashboard() -> List[Dict[str, Any]]:
    """
    Returns all seeded & discovered `platform_projects` with hierarchy metadata,
    directed links, and rolled-up cumulative stats:
      - `parent_project_id`, `repo_kind`, `relation_type`, `package_name`, `api_env_var`,
        `source_status`, `sort_order`, `discovered_from`, `outgoing_links`, `incoming_links`
      - `total_master_files`, `confirmed_100pct_count`, `total_lines`, `total_bytes`, `total_chars`
      - `last_confirmed_at`, `last_scan_at`, `latest_scan_summary`
    """
    with get_connection() as conn:
        _ensure_platform_master_store_tables(conn)
        proj_rows = conn.execute(
            """
            SELECT
                p.platform_project_id,
                p.slug,
                p.display_name,
                p.path_aliases_json,
                p.parent_project_id,
                p.repo_kind,
                p.relation_type,
                p.package_name,
                p.api_env_var,
                p.source_status,
                p.sort_order,
                p.discovered_from_json,
                p.created_at,
                p.updated_at,
                COALESCE(mf.total_master_files, 0) AS total_master_files,
                COALESCE(mf.confirmed_100pct_count, 0) AS confirmed_100pct_count,
                COALESCE(mf.total_lines, 0) AS total_lines,
                COALESCE(mf.total_bytes, 0) AS total_bytes,
                COALESCE(mf.total_chars, 0) AS total_chars,
                mf.last_confirmed_at
            FROM platform_projects p
            LEFT JOIN (
                SELECT
                    platform_project_id,
                    COUNT(*) AS total_master_files,
                    SUM(CASE WHEN is_100pct_confirmed = 1 OR verified_100pct = 1 THEN 1 ELSE 0 END) AS confirmed_100pct_count,
                    SUM(CASE WHEN verified_lines > 0 THEN verified_lines ELSE COALESCE(declared_lines, 0) END) AS total_lines,
                    SUM(CASE WHEN verified_bytes > 0 THEN verified_bytes ELSE COALESCE(declared_bytes, 0) END) AS total_bytes,
                    SUM(CASE WHEN verified_chars > 0 THEN verified_chars ELSE COALESCE(declared_chars, 0) END) AS total_chars,
                    MAX(CASE WHEN is_100pct_confirmed = 1 OR verified_100pct = 1 THEN confirmed_at ELSE NULL END) AS last_confirmed_at
                FROM platform_master_files
                GROUP BY platform_project_id
            ) mf ON mf.platform_project_id = p.platform_project_id
            ORDER BY p.sort_order ASC, p.rowid ASC;
            """
        ).fetchall()

        link_rows = [
            dict(lr)
            for lr in conn.execute(
                """
                SELECT * FROM platform_project_links
                ORDER BY link_type ASC, reference_name ASC, rowid ASC;
                """
            ).fetchall()
        ]

        scans_by_id: Dict[str, Dict[str, Any]] = {}
        scans_by_bundle_latest: Dict[str, Dict[str, Any]] = {}
        for sr in conn.execute(
            "SELECT * FROM platform_map_scans ORDER BY created_at DESC, rowid DESC;"
        ).fetchall():
            sd = dict(sr)
            scans_by_id[str(sd["scan_id"])] = sd
            b_k = str(sd.get("bundle_id") or "")
            if b_k and b_k not in scans_by_bundle_latest:
                scans_by_bundle_latest[b_k] = sd

        audit_rows = [
            dict(r)
            for r in conn.execute(
                """
                SELECT scan_id, bundle_id, platform_project_id, normalized_path,
                       start_line, end_line, scan_lines, change_status, auto_skipped, created_at, rowid
                FROM platform_scan_file_audits
                ORDER BY created_at DESC, rowid DESC;
                """
            ).fetchall()
        ]

    # Determine the latest scan/batch per platform_project_id
    latest_key_per_platform: Dict[str, Tuple[str, str, str]] = {}  # ppid -> (kind, key_val, created_at)
    for ar in audit_rows:
        ppid = str(ar.get("platform_project_id") or "")
        if not ppid or ppid in latest_key_per_platform:
            continue
        s_id = str(ar.get("scan_id") or "").strip()
        b_id = str(ar.get("bundle_id") or "").strip()
        if s_id:
            latest_key_per_platform[ppid] = ("scan_id", s_id, str(ar.get("created_at") or ""))
        elif b_id:
            latest_key_per_platform[ppid] = ("bundle_id", b_id, str(ar.get("created_at") or ""))

    # Index outgoing & incoming directed links per platform_project_id
    outgoing_by_pid: Dict[str, List[Dict[str, Any]]] = {}
    incoming_by_pid: Dict[str, List[Dict[str, Any]]] = {}
    for lr in link_rows:
        lr["auto_discovered"] = bool(int(lr.get("auto_discovered") or 0))
        lr["metadata"] = _safe_json_loads(lr.get("metadata_json"), {})
        src_p = str(lr.get("source_project_id") or "")
        tgt_p = str(lr.get("target_project_id") or "")
        if src_p:
            outgoing_by_pid.setdefault(src_p, []).append(lr)
        if tgt_p:
            incoming_by_pid.setdefault(tgt_p, []).append(lr)

    out: List[Dict[str, Any]] = []
    for pr in proj_rows:
        item = _hydrate_platform_project_row(pr)
        ppid = str(item["platform_project_id"])
        item["total_master_files"] = int(item.get("total_master_files") or 0)
        item["confirmed_100pct_count"] = int(item.get("confirmed_100pct_count") or 0)
        item["total_lines"] = int(item.get("total_lines") or 0)
        item["total_bytes"] = int(item.get("total_bytes") or 0)
        item["total_chars"] = int(item.get("total_chars") or 0)
        # Dynamically reflect real capture state while keeping awaiting_source visible for uncaptured children
        if item["confirmed_100pct_count"] > 0:
            item["source_status"] = "captured"
        elif item["total_master_files"] > 0:
            item["source_status"] = "partial"
        else:
            item["source_status"] = "awaiting_source"
        item["outgoing_links"] = outgoing_by_pid.get(ppid, [])
        item["incoming_links"] = incoming_by_pid.get(ppid, [])
        item["is_canonical"] = ppid in _CANONICAL_PLATFORM_PROJECT_IDS

        latest_info = latest_key_per_platform.get(ppid)
        if latest_info is None:
            item["last_scan_at"] = None
            item["latest_scan_summary"] = {
                "scan_id": None,
                "bundle_id": None,
                "bundle_name": None,
                "unchanged_skipped": 0,
                "modified": 0,
                "new": 0,
                "unconfirmed_master": 0,
                "total_files": 0,
                "estimated_lines_saved": 0,
            }
        else:
            kind, key_val, latest_audit_ts = latest_info
            matched_scan = (
                scans_by_id.get(key_val)
                if kind == "scan_id"
                else scans_by_bundle_latest.get(key_val)
            )
            seen_paths: set[str] = set()
            unch_cnt = 0
            mod_cnt = 0
            new_cnt = 0
            unconf_cnt = 0
            est_saved = 0
            for ar in audit_rows:
                if str(ar.get("platform_project_id") or "") != ppid:
                    continue
                if kind == "scan_id" and str(ar.get("scan_id") or "").strip() != key_val:
                    continue
                if kind == "bundle_id" and str(ar.get("bundle_id") or "").strip() != key_val:
                    continue
                np_key = str(ar.get("normalized_path") or "").lower()
                if np_key in seen_paths:
                    continue
                seen_paths.add(np_key)
                st = str(ar.get("change_status") or "")
                if st in ("unchanged_master_match", "unchanged_skip"):
                    unch_cnt += 1
                    sl = int(ar.get("start_line") or 0)
                    el = int(ar.get("end_line") or 0)
                    sc_l = int(ar.get("scan_lines") or 0)
                    est_saved += max((el - sl + 1) if (sl > 0 and el >= sl) else 0, sc_l)
                elif st == "modified":
                    mod_cnt += 1
                elif st == "unconfirmed_master":
                    unconf_cnt += 1
                else:
                    new_cnt += 1

            scan_ts = str((matched_scan or {}).get("created_at") or latest_audit_ts or "") or None
            item["last_scan_at"] = scan_ts
            item["latest_scan_summary"] = {
                "scan_id": (matched_scan or {}).get("scan_id") or (key_val if kind == "scan_id" else None),
                "bundle_id": (matched_scan or {}).get("bundle_id") or (key_val if kind == "bundle_id" else None),
                "bundle_name": (matched_scan or {}).get("bundle_name") or None,
                "map_file_name": (matched_scan or {}).get("map_file_name") or None,
                "unchanged_skipped": unch_cnt,
                "modified": mod_cnt,
                "new": new_cnt,
                "unconfirmed_master": unconf_cnt,
                "total_files": len(seen_paths),
                "estimated_lines_saved": est_saved,
                "created_at": scan_ts,
            }
        out.append(item)
    return out


def _sanitize_platform_slug(raw: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", str(raw or "").strip().lower()).strip("-")
    return s[:64]


def list_platform_project_links(project_id: Optional[str] = None) -> List[Dict[str, Any]]:
    """Lists directed API-call / package.json links across `platform_projects`."""
    with get_connection() as conn:
        _ensure_platform_master_store_tables(conn)
        if project_id and str(project_id).strip():
            pid = str(project_id).strip()
            rows = conn.execute(
                """
                SELECT * FROM platform_project_links
                WHERE source_project_id = ? OR target_project_id = ?
                ORDER BY link_type ASC, reference_name ASC, rowid ASC;
                """,
                (pid, pid),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT * FROM platform_project_links
                ORDER BY source_project_id ASC, link_type ASC, reference_name ASC, rowid ASC;
                """
            ).fetchall()
    out: List[Dict[str, Any]] = []
    for r in rows:
        d = dict(r)
        d["auto_discovered"] = bool(int(d.get("auto_discovered") or 0))
        d["metadata"] = _safe_json_loads(d.get("metadata_json"), {})
        out.append(d)
    return out


def upsert_platform_project_link(
    source_project_id: str,
    target_project_id: str,
    *,
    link_type: str = "api_call",
    reference_name: str = "",
    source_file_path: str = "",
    auto_discovered: bool = False,
    metadata: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Idempotently creates or updates a directed dependency link between two platform projects."""
    src = str(source_project_id or "").strip()
    tgt = str(target_project_id or "").strip()
    if not src or not tgt or src == tgt:
        raise ValueError("source_project_id and target_project_id must be distinct non-empty project IDs.")
    lt = str(link_type or "manual").strip().lower()
    if lt not in _VALID_PLATFORM_LINK_TYPES:
        lt = "manual"
    ref = str(reference_name or "").strip()
    sfp = str(source_file_path or "").strip()
    meta_json = json.dumps(metadata or {}, ensure_ascii=False)
    now_iso = datetime.now().isoformat()
    digest = hashlib.sha1(f"{src}|{tgt}|{lt}|{ref}".encode("utf-8")).hexdigest()[:16]
    link_id = f"lnk_{digest}"

    with get_connection() as conn:
        _ensure_platform_master_store_tables(conn)
        conn.execute(
            """
            INSERT INTO platform_project_links (
                link_id, source_project_id, target_project_id, link_type,
                reference_name, source_file_path, auto_discovered, metadata_json,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(source_project_id, target_project_id, link_type, reference_name) DO UPDATE SET
                source_file_path = CASE WHEN excluded.source_file_path != '' THEN excluded.source_file_path ELSE platform_project_links.source_file_path END,
                auto_discovered = CASE WHEN excluded.auto_discovered = 1 THEN 1 ELSE platform_project_links.auto_discovered END,
                metadata_json = CASE WHEN excluded.metadata_json != '{}' THEN excluded.metadata_json ELSE platform_project_links.metadata_json END,
                updated_at = excluded.updated_at;
            """,
            (link_id, src, tgt, lt, ref, sfp, 1 if auto_discovered else 0, meta_json, now_iso, now_iso),
        )
        conn.commit()
        row = conn.execute(
            """
            SELECT * FROM platform_project_links
            WHERE source_project_id = ? AND target_project_id = ? AND link_type = ? AND reference_name = ?
            LIMIT 1;
            """,
            (src, tgt, lt, ref),
        ).fetchone()
    d = dict(row) if row is not None else {
        "link_id": link_id,
        "source_project_id": src,
        "target_project_id": tgt,
        "link_type": lt,
        "reference_name": ref,
        "source_file_path": sfp,
        "auto_discovered": auto_discovered,
        "metadata": metadata or {},
    }
    d["auto_discovered"] = bool(int(d.get("auto_discovered") or 0))
    d["metadata"] = _safe_json_loads(d.get("metadata_json"), metadata or {})
    return d


def delete_platform_project_link(link_id: str) -> bool:
    lid = str(link_id or "").strip()
    if not lid:
        return False
    with get_connection() as conn:
        _ensure_platform_master_store_tables(conn)
        cur = conn.execute("DELETE FROM platform_project_links WHERE link_id = ?;", (lid,))
        conn.commit()
        return cur.rowcount > 0


def _would_create_hierarchy_cycle(
    conn: sqlite3.Connection,
    project_id: str,
    new_parent_id: Optional[str],
) -> bool:
    if not new_parent_id:
        return False
    if new_parent_id == project_id:
        return True
    rows = conn.execute("SELECT platform_project_id, parent_project_id FROM platform_projects;").fetchall()
    parent_map = {str(r["platform_project_id"]): (str(r["parent_project_id"]) if r["parent_project_id"] else None) for r in rows}
    cur_p: Optional[str] = new_parent_id
    visited: set[str] = {project_id}
    while cur_p:
        if cur_p in visited:
            return True
        visited.add(cur_p)
        cur_p = parent_map.get(cur_p)
    return False


def create_platform_project(
    *,
    display_name: str,
    platform_project_id: Optional[str] = None,
    slug: Optional[str] = None,
    parent_project_id: Optional[str] = "dixui",
    repo_kind: str = "microservice",
    relation_type: str = "api_call",
    package_name: str = "",
    api_env_var: str = "",
    path_aliases: Optional[List[str]] = None,
    sort_order: int = 100,
    discovered_from: Optional[Dict[str, Any]] = None,
    source_file_path: str = "",
    auto_discovered: bool = False,
) -> Dict[str, Any]:
    """
    Creates (or idempotently updates if already present) a platform project node in the
    hierarchical Platform Master Registry and wires its parent link in `platform_project_links`.
    """
    disp = str(display_name or "").strip()
    if not disp:
        raise ValueError("display_name is required.")
    eff_slug = _sanitize_platform_slug(slug or platform_project_id or package_name or disp)
    if not eff_slug:
        raise ValueError("Could not derive a valid slug/platform_project_id.")
    eff_pid = _sanitize_platform_slug(platform_project_id or eff_slug)

    rk = str(repo_kind or "microservice").strip().lower()
    if rk not in _VALID_PLATFORM_REPO_KINDS:
        rk = "microservice"
    rt = str(relation_type or ("root" if not parent_project_id else "manual")).strip().lower()
    if rt not in _VALID_PLATFORM_RELATION_TYPES:
        rt = "manual"
    parent_clean = str(parent_project_id or "").strip() or None
    if parent_clean == eff_pid:
        parent_clean = None

    pkg_clean = str(package_name or "").strip()
    env_clean = str(api_env_var or "").strip()

    aliases_clean: List[str] = []
    seen_a: set[str] = set()
    for raw_a in [*(path_aliases or []), eff_pid, disp, pkg_clean]:
        a_s = str(raw_a or "").strip()
        if a_s and a_s.lower() not in seen_a:
            seen_a.add(a_s.lower())
            aliases_clean.append(a_s)

    now_iso = datetime.now().isoformat()
    disc_json = json.dumps(discovered_from or {}, ensure_ascii=False)

    with get_connection() as conn:
        _ensure_platform_master_store_tables(conn)
        if parent_clean:
            p_exists = conn.execute(
                "SELECT 1 FROM platform_projects WHERE platform_project_id = ?;",
                (parent_clean,),
            ).fetchone()
            if not p_exists:
                raise ValueError(f"Parent platform project '{parent_clean}' does not exist.")
            if _would_create_hierarchy_cycle(conn, eff_pid, parent_clean):
                raise ValueError(f"Cannot set parent '{parent_clean}' for '{eff_pid}' (would create a cycle).")

        existing = conn.execute(
            "SELECT * FROM platform_projects WHERE platform_project_id = ?;",
            (eff_pid,),
        ).fetchone()
        if existing is not None:
            ex_d = _hydrate_platform_project_row(existing)
            merged_aliases = list(ex_d["path_aliases"])
            ex_low = {a.lower() for a in merged_aliases}
            for a_s in aliases_clean:
                if a_s.lower() not in ex_low:
                    merged_aliases.append(a_s)
                    ex_low.add(a_s.lower())
            conn.execute(
                """
                UPDATE platform_projects
                SET display_name = COALESCE(NULLIF(?, ''), display_name),
                    path_aliases_json = ?,
                    parent_project_id = COALESCE(parent_project_id, ?),
                    package_name = CASE WHEN package_name = '' THEN ? ELSE package_name END,
                    api_env_var = CASE WHEN api_env_var = '' THEN ? ELSE api_env_var END,
                    discovered_from_json = CASE WHEN ? != '{}' THEN ? ELSE discovered_from_json END,
                    updated_at = ?
                WHERE platform_project_id = ?;
                """,
                (
                    disp,
                    json.dumps(merged_aliases, ensure_ascii=False),
                    parent_clean,
                    pkg_clean,
                    env_clean,
                    disc_json,
                    disc_json,
                    now_iso,
                    eff_pid,
                ),
            )
        else:
            conn.execute(
                """
                INSERT INTO platform_projects (
                    platform_project_id, slug, display_name, path_aliases_json,
                    parent_project_id, repo_kind, relation_type, package_name,
                    api_env_var, source_status, sort_order, discovered_from_json,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'awaiting_source', ?, ?, ?, ?);
                """,
                (
                    eff_pid,
                    eff_slug,
                    disp,
                    json.dumps(aliases_clean, ensure_ascii=False),
                    parent_clean,
                    rk,
                    rt,
                    pkg_clean,
                    env_clean,
                    int(sort_order),
                    disc_json,
                    now_iso,
                    now_iso,
                ),
            )
        conn.commit()
        row = conn.execute(
            "SELECT * FROM platform_projects WHERE platform_project_id = ?;",
            (eff_pid,),
        ).fetchone()

    if parent_clean and rt in _VALID_PLATFORM_LINK_TYPES:
        try:
            upsert_platform_project_link(
                parent_clean,
                eff_pid,
                link_type=rt,
                reference_name=pkg_clean or env_clean or disp,
                source_file_path=source_file_path,
                auto_discovered=auto_discovered,
                metadata=discovered_from or {},
            )
        except Exception:
            pass

    return _hydrate_platform_project_row(row)


def update_platform_project_hierarchy(
    platform_project_id: str,
    *,
    parent_project_id: Any = ...,
    display_name: Optional[str] = None,
    repo_kind: Optional[str] = None,
    relation_type: Optional[str] = None,
    package_name: Optional[str] = None,
    api_env_var: Optional[str] = None,
    path_aliases: Optional[List[str]] = None,
    sort_order: Optional[int] = None,
) -> Optional[Dict[str, Any]]:
    """
    Updates a platform project's position and metadata in the hierarchy (reparenting with
    strict cycle detection, updating relation type, package name, API env var, aliases, etc.).
    """
    pid = str(platform_project_id or "").strip()
    if not pid:
        return None
    with get_connection() as conn:
        _ensure_platform_master_store_tables(conn)
        existing = conn.execute(
            "SELECT * FROM platform_projects WHERE lower(platform_project_id) = lower(?) OR lower(slug) = lower(?) LIMIT 1;",
            (pid, pid),
        ).fetchone()
        if existing is None:
            return None
        canon_pid = str(existing["platform_project_id"])
        updates: List[str] = []
        params: List[Any] = []

        new_parent_val: Optional[str] = None
        parent_changed = False
        if parent_project_id is not ...:
            new_parent_val = str(parent_project_id or "").strip() or None
            if new_parent_val is not None:
                p_row = conn.execute(
                    "SELECT platform_project_id FROM platform_projects WHERE lower(platform_project_id) = lower(?) OR lower(slug) = lower(?) LIMIT 1;",
                    (new_parent_val, new_parent_val),
                ).fetchone()
                if p_row is None:
                    raise ValueError(f"Parent platform project '{new_parent_val}' does not exist.")
                new_parent_val = str(p_row["platform_project_id"])
                if _would_create_hierarchy_cycle(conn, canon_pid, new_parent_val):
                    raise ValueError(
                        f"Cannot move '{canon_pid}' under '{new_parent_val}': hierarchy cycle detected."
                    )
            updates.append("parent_project_id = ?")
            params.append(new_parent_val)
            parent_changed = True

        if display_name is not None and str(display_name).strip():
            updates.append("display_name = ?")
            params.append(str(display_name).strip())
        if repo_kind is not None:
            rk = str(repo_kind).strip().lower()
            if rk not in _VALID_PLATFORM_REPO_KINDS:
                raise ValueError(f"Invalid repo_kind '{repo_kind}'.")
            updates.append("repo_kind = ?")
            params.append(rk)
        eff_rel = str(existing["relation_type"] or "manual")
        if relation_type is not None:
            rt = str(relation_type).strip().lower()
            if rt not in _VALID_PLATFORM_RELATION_TYPES:
                raise ValueError(f"Invalid relation_type '{relation_type}'.")
            updates.append("relation_type = ?")
            params.append(rt)
            eff_rel = rt
        if package_name is not None:
            updates.append("package_name = ?")
            params.append(str(package_name).strip())
        if api_env_var is not None:
            updates.append("api_env_var = ?")
            params.append(str(api_env_var).strip())
        if path_aliases is not None:
            cleaned_a = [str(a).strip() for a in path_aliases if str(a or "").strip()]
            updates.append("path_aliases_json = ?")
            params.append(json.dumps(cleaned_a, ensure_ascii=False))
        if sort_order is not None:
            updates.append("sort_order = ?")
            params.append(int(sort_order))

        if updates:
            updates.append("updated_at = ?")
            params.append(datetime.now().isoformat())
            params.append(canon_pid)
            conn.execute(
                f"UPDATE platform_projects SET {', '.join(updates)} WHERE platform_project_id = ?;",
                params,
            )
            conn.commit()
        updated_row = conn.execute(
            "SELECT * FROM platform_projects WHERE platform_project_id = ?;",
            (canon_pid,),
        ).fetchone()

    hydrated = _hydrate_platform_project_row(updated_row)
    if parent_changed and new_parent_val and eff_rel in _VALID_PLATFORM_LINK_TYPES:
        try:
            upsert_platform_project_link(
                new_parent_val,
                canon_pid,
                link_type=eff_rel,
                reference_name=hydrated.get("package_name") or hydrated.get("api_env_var") or hydrated.get("display_name") or canon_pid,
                auto_discovered=False,
            )
        except Exception:
            pass
    return hydrated


def delete_platform_project(platform_project_id: str, *, force: bool = False) -> Dict[str, Any]:
    """
    Deletes a custom (non-canonical) platform project node when it has no confirmed master files
    (unless `force=True`), reparenting any children up to its parent cleanly.
    """
    pid = str(platform_project_id or "").strip()
    with get_connection() as conn:
        _ensure_platform_master_store_tables(conn)
        row = conn.execute(
            "SELECT * FROM platform_projects WHERE lower(platform_project_id) = lower(?) OR lower(slug) = lower(?) LIMIT 1;",
            (pid, pid),
        ).fetchone()
        if row is None:
            raise ValueError(f"Platform project '{pid}' not found.")
        canon_pid = str(row["platform_project_id"])
        if canon_pid in _CANONICAL_PLATFORM_PROJECT_IDS and not force:
            raise ValueError(f"Canonical platform project '{canon_pid}' cannot be deleted.")
        mf_cnt = int(
            conn.execute(
                "SELECT COUNT(*) AS cnt FROM platform_master_files WHERE platform_project_id = ?;",
                (canon_pid,),
            ).fetchone()["cnt"]
        )
        if mf_cnt > 0 and not force:
            raise ValueError(
                f"Platform project '{canon_pid}' has {mf_cnt} master file(s); pass force=true to delete."
            )
        parent_id = row["parent_project_id"]
        conn.execute(
            "UPDATE platform_projects SET parent_project_id = ? WHERE parent_project_id = ?;",
            (parent_id, canon_pid),
        )
        conn.execute(
            "DELETE FROM platform_project_links WHERE source_project_id = ? OR target_project_id = ?;",
            (canon_pid, canon_pid),
        )
        if force and mf_cnt > 0:
            conn.execute("DELETE FROM platform_master_files WHERE platform_project_id = ?;", (canon_pid,))
        conn.execute("DELETE FROM platform_projects WHERE platform_project_id = ?;", (canon_pid,))
        conn.commit()
    return {"deleted": True, "platform_project_id": canon_pid, "reparented_children_to": parent_id}


def get_platform_hierarchy_tree() -> Dict[str, Any]:
    """
    Builds the complete hierarchical Platform Master Registry tree rooted at `dixui`
    (plus any additional top-level root nodes) with rolled-up subtree metrics and all
    directed API-call / `package.json` dependency links.
    """
    flat = get_platform_projects_dashboard()
    links = list_platform_project_links()

    by_id: Dict[str, Dict[str, Any]] = {}
    children_map: Dict[Optional[str], List[Dict[str, Any]]] = {}
    for proj in flat:
        node = dict(proj)
        node["children"] = []
        by_id[str(node["platform_project_id"])] = node

    for proj in flat:
        pid = str(proj["platform_project_id"])
        parent_id = proj.get("parent_project_id")
        if parent_id and parent_id not in by_id:
            parent_id = None
        if parent_id == pid:
            parent_id = None
        children_map.setdefault(parent_id, []).append(by_id[pid])

    # Order children deterministically: sort_order ASC, relation_type (api_call -> package_dep -> mock -> shared), display_name
    rel_rank = {"root": 0, "api_call": 1, "package_dep": 2, "mock_adapter": 3, "shared_lib": 4, "manual": 5}

    def _sort_nodes(nodes: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        return sorted(
            nodes,
            key=lambda n: (
                0 if n.get("platform_project_id") == "dixui" else 1,
                int(n.get("sort_order") if n.get("sort_order") is not None else 100),
                rel_rank.get(str(n.get("relation_type") or "manual"), 9),
                str(n.get("display_name") or "").lower(),
            ),
        )

    visited: set[str] = set()

    def _attach_and_rollup(node: Dict[str, Any], depth: int, path_ids: List[str]) -> Dict[str, Any]:
        pid = str(node["platform_project_id"])
        visited.add(pid)
        node["depth"] = depth
        node["ancestor_ids"] = list(path_ids)
        raw_kids = [c for c in _sort_nodes(children_map.get(pid, [])) if str(c["platform_project_id"]) not in visited]
        node["children"] = [_attach_and_rollup(c, depth + 1, [*path_ids, pid]) for c in raw_kids]

        sub_files = int(node.get("total_master_files") or 0)
        sub_conf = int(node.get("confirmed_100pct_count") or 0)
        sub_lines = int(node.get("total_lines") or 0)
        sub_bytes = int(node.get("total_bytes") or 0)
        desc_cnt = 0
        awaiting_desc = 0
        for ch in node["children"]:
            sub_files += int(ch.get("subtree_master_files") or 0)
            sub_conf += int(ch.get("subtree_confirmed_count") or 0)
            sub_lines += int(ch.get("subtree_total_lines") or 0)
            sub_bytes += int(ch.get("subtree_total_bytes") or 0)
            desc_cnt += 1 + int(ch.get("descendant_count") or 0)
            awaiting_desc += (1 if ch.get("source_status") == "awaiting_source" else 0) + int(
                ch.get("awaiting_source_descendants") or 0
            )
        node["child_count"] = len(node["children"])
        node["descendant_count"] = desc_cnt
        node["subtree_master_files"] = sub_files
        node["subtree_confirmed_count"] = sub_conf
        node["subtree_total_lines"] = sub_lines
        node["subtree_total_bytes"] = sub_bytes
        node["awaiting_source_descendants"] = awaiting_desc
        return node

    roots = [_attach_and_rollup(r, 0, []) for r in _sort_nodes(children_map.get(None, []))]
    # Safety net: if any cycle existed in legacy DB rows, surface unvisited nodes as top-level roots
    for pid, node in by_id.items():
        if pid not in visited:
            roots.append(_attach_and_rollup(node, 0, []))

    totals = {
        "total_projects": len(flat),
        "captured_projects": sum(1 for p in flat if p.get("source_status") == "captured"),
        "awaiting_source_projects": sum(1 for p in flat if p.get("source_status") == "awaiting_source"),
        "total_master_files": sum(int(p.get("total_master_files") or 0) for p in flat),
        "confirmed_100pct_count": sum(int(p.get("confirmed_100pct_count") or 0) for p in flat),
        "total_lines": sum(int(p.get("total_lines") or 0) for p in flat),
        "total_bytes": sum(int(p.get("total_bytes") or 0) for p in flat),
        "total_links": len(links),
    }

    return {
        "root_project_id": "dixui" if "dixui" in by_id else (roots[0]["platform_project_id"] if roots else None),
        "roots": roots,
        "projects": flat,
        "links": links,
        "totals": totals,
    }


def get_platform_project_files(
    platform_project_id: str,
    *,
    status: str = "all",
    search: str = "",
    scan_id: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """
    Returns the cumulative file list for a platform project by merging `platform_master_files`
    with latest (or `scan_id`-scoped) `platform_scan_file_audits` entries.
    Supports filtering by `status` (`all` | `confirmed` | `modified` | `new` | `auto_skipped`),
    `search` substring, and `scan_id`.
    """
    pid = str(platform_project_id or "").strip()
    if not pid:
        return []
    status_norm = str(status or "all").strip().lower()
    search_norm = str(search or "").strip().lower()
    scan_id_clean = str(scan_id or "").strip() or None

    with get_connection() as conn:
        _ensure_platform_master_store_tables(conn)
        master_rows = [
            dict(r)
            for r in conn.execute(
                """
                SELECT *
                FROM platform_master_files
                WHERE platform_project_id = ?
                ORDER BY normalized_path ASC;
                """,
                (pid,),
            ).fetchall()
        ]

        if scan_id_clean:
            audit_rows = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT *
                    FROM platform_scan_file_audits
                    WHERE platform_project_id = ? AND scan_id = ?
                    ORDER BY created_at DESC, rowid DESC;
                    """,
                    (pid, scan_id_clean),
                ).fetchall()
            ]
            if not audit_rows:
                # Backward-compatible fallback for pre-`scan_id` audit rows via `platform_map_scans.bundle_id`
                s_row = conn.execute(
                    "SELECT bundle_id FROM platform_map_scans WHERE scan_id = ? LIMIT 1;",
                    (scan_id_clean,),
                ).fetchone()
                if s_row and s_row["bundle_id"]:
                    audit_rows = [
                        dict(r)
                        for r in conn.execute(
                            """
                            SELECT *
                            FROM platform_scan_file_audits
                            WHERE platform_project_id = ? AND bundle_id = ?
                            ORDER BY created_at DESC, rowid DESC;
                            """,
                            (pid, str(s_row["bundle_id"])),
                        ).fetchall()
                    ]
        else:
            audit_rows = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT *
                    FROM platform_scan_file_audits
                    WHERE platform_project_id = ?
                    ORDER BY created_at DESC, rowid DESC;
                    """,
                    (pid,),
                ).fetchall()
            ]

    master_by_norm: Dict[str, Dict[str, Any]] = {}
    for mr in master_rows:
        norm = _normalize_platform_rel_path(str(mr.get("normalized_path") or ""))
        if norm:
            master_by_norm[norm] = mr

    latest_audit_by_norm: Dict[str, Dict[str, Any]] = {}
    for ar in audit_rows:
        norm = _normalize_platform_rel_path(str(ar.get("normalized_path") or ""))
        if norm and norm not in latest_audit_by_norm:
            latest_audit_by_norm[norm] = ar

    if scan_id_clean:
        all_paths = sorted(
            set(latest_audit_by_norm.keys())
            | {
                norm
                for norm, mr in master_by_norm.items()
                if str(mr.get("last_verified_scan_id") or "").strip() == scan_id_clean
            }
        )
    else:
        all_paths = sorted(set(master_by_norm.keys()) | set(latest_audit_by_norm.keys()))

    results: List[Dict[str, Any]] = []
    for norm in all_paths:
        mr = master_by_norm.get(norm)
        ar = latest_audit_by_norm.get(norm)

        if "/" in norm:
            derived_dir, derived_name = norm.rsplit("/", 1)
        else:
            derived_dir, derived_name = ".", norm

        dir_path = str((mr or {}).get("dir_path") or derived_dir or ".")
        file_name = str((mr or {}).get("file_name") or derived_name)
        ext = str(
            (mr or {}).get("file_type")
            or (ar or {}).get("scan_type")
            or Path(file_name).suffix
            or ""
        ).strip().lower()
        if ext and not ext.startswith("."):
            ext = "." + ext

        is_confirmed = bool(
            mr is not None
            and (
                int(mr.get("is_100pct_confirmed") or 0) == 1
                or int(mr.get("verified_100pct") or 0) == 1
            )
        )
        verified_lines = (
            int(mr.get("verified_lines") or mr.get("declared_lines") or 0)
            if (mr is not None and is_confirmed)
            else int((mr or {}).get("verified_lines") or 0)
        )
        verified_bytes = (
            int(mr.get("verified_bytes") or mr.get("declared_bytes") or 0)
            if (mr is not None and is_confirmed)
            else int((mr or {}).get("verified_bytes") or 0)
        )
        verified_chars = (
            int(mr.get("verified_chars") or mr.get("declared_chars") or 0)
            if (mr is not None and is_confirmed)
            else int((mr or {}).get("verified_chars") or 0)
        )

        last_change_status = str(
            (ar or {}).get("change_status")
            or ("confirmed" if is_confirmed else "unconfirmed_master")
        )
        auto_skipped = bool(int((ar or {}).get("auto_skipped") or 0) == 1)
        confirmed_at = (mr or {}).get("confirmed_at") if is_confirmed else None

        # Status filter
        if status_norm == "confirmed" and not is_confirmed:
            continue
        elif status_norm == "modified" and last_change_status != "modified":
            continue
        elif status_norm == "new" and last_change_status != "new":
            continue
        elif status_norm == "auto_skipped" and not (
            auto_skipped or last_change_status in ("unchanged_master_match", "unchanged_skip")
        ):
            continue

        # Search filter
        if search_norm:
            haystack = f"{norm} {dir_path} {file_name} {ext}".lower()
            if search_norm not in haystack:
                continue

        results.append({
            "master_file_id": (mr or {}).get("master_file_id") or (ar or {}).get("master_file_id"),
            "platform_project_id": pid,
            "normalized_path": norm,
            "full_path": str((mr or {}).get("full_path") or norm),
            "dir_path": dir_path,
            "file_name": file_name,
            "ext": ext,
            "verified_lines": verified_lines,
            "verified_bytes": verified_bytes,
            "verified_chars": verified_chars,
            "scan_lines": int((ar or {}).get("scan_lines") if (ar and ar.get("scan_lines") is not None) else verified_lines),
            "scan_bytes": int((ar or {}).get("scan_bytes") if (ar and ar.get("scan_bytes") is not None) else verified_bytes),
            "scan_chars": int((ar or {}).get("scan_chars") if (ar and ar.get("scan_chars") is not None) else verified_chars),
            "is_100pct_confirmed": is_confirmed,
            "last_change_status": last_change_status,
            "auto_skipped": auto_skipped,
            "confirmed_at": confirmed_at,
            "master_disk_path": str((mr or {}).get("master_disk_path") or ""),
            "content_sha256": str((mr or {}).get("content_sha256") or ""),
            "source_bundle_id": (mr or {}).get("source_bundle_id") or (ar or {}).get("bundle_id"),
            "source_project_id": (mr or {}).get("source_project_id") or (ar or {}).get("project_id"),
            "last_verified_scan_id": (mr or {}).get("last_verified_scan_id"),
            "scan_id": (ar or {}).get("scan_id"),
            "part_number": (ar or {}).get("part_number"),
            "start_line": (ar or {}).get("start_line"),
            "end_line": (ar or {}).get("end_line"),
        })

    return results


def get_platform_scan_diff(scan_id: str) -> Optional[Dict[str, Any]]:
    """
    Returns full attribute-level comparison between an ingested `_map.md` scan (`scan_id`)
    and `platform_master_files`, including exact `lines_delta`, `bytes_delta`, and
    `chars_delta` for modified files. Returns `None` if `scan_id` does not exist.
    """
    sid = str(scan_id or "").strip()
    if not sid:
        return None

    with get_connection() as conn:
        _ensure_platform_master_store_tables(conn)
        scan_row = conn.execute(
            "SELECT * FROM platform_map_scans WHERE scan_id = ? LIMIT 1;",
            (sid,),
        ).fetchone()
        if scan_row is None:
            return None
        scan = dict(scan_row)

        part_rows = [
            dict(r)
            for r in conn.execute(
                """
                SELECT *
                FROM platform_map_scan_parts
                WHERE scan_id = ?
                ORDER BY part_number ASC;
                """,
                (sid,),
            ).fetchall()
        ]

        audit_rows = [
            dict(r)
            for r in conn.execute(
                """
                SELECT *
                FROM platform_scan_file_audits
                WHERE scan_id = ?
                ORDER BY part_number ASC, start_line ASC, normalized_path ASC;
                """,
                (sid,),
            ).fetchall()
        ]
        if not audit_rows and scan.get("bundle_id"):
            # Fallback for legacy rows recorded prior to `scan_id` column
            raw_bundle_audits = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT *
                    FROM platform_scan_file_audits
                    WHERE bundle_id = ?
                    ORDER BY created_at DESC, rowid DESC;
                    """,
                    (str(scan["bundle_id"]),),
                ).fetchall()
            ]
            deduped: Dict[Tuple[str, str], Dict[str, Any]] = {}
            for r in raw_bundle_audits:
                k = (str(r.get("platform_project_id") or ""), str(r.get("normalized_path") or ""))
                if k not in deduped:
                    deduped[k] = r
            audit_rows = sorted(
                deduped.values(),
                key=lambda x: (int(x.get("part_number") or 0), int(x.get("start_line") or 0), str(x.get("normalized_path") or "")),
            )

        platform_ids = sorted({str(a.get("platform_project_id") or "") for a in audit_rows if a.get("platform_project_id")})
        master_by_key: Dict[Tuple[str, str], Dict[str, Any]] = {}
        master_by_id: Dict[str, Dict[str, Any]] = {}
        if platform_ids:
            placeholders = ",".join("?" for _ in platform_ids)
            for mr in conn.execute(
                f"SELECT * FROM platform_master_files WHERE platform_project_id IN ({placeholders});",
                tuple(platform_ids),
            ).fetchall():
                md = dict(mr)
                norm = _normalize_platform_rel_path(str(md.get("normalized_path") or ""))
                master_by_key[(str(md.get("platform_project_id") or ""), norm)] = md
                master_by_id[str(md.get("master_file_id") or "")] = md

    diff_files: List[Dict[str, Any]] = []
    modified_files: List[Dict[str, Any]] = []
    unch_cnt = 0
    mod_cnt = 0
    new_cnt = 0
    unconf_cnt = 0
    est_lines_saved = 0

    for ar in audit_rows:
        ppid = str(ar.get("platform_project_id") or "")
        norm = _normalize_platform_rel_path(str(ar.get("normalized_path") or ""))
        mfid = str(ar.get("master_file_id") or "").strip()
        mr = master_by_key.get((ppid, norm)) or (master_by_id.get(mfid) if mfid else None)

        scan_lines = int(ar.get("scan_lines") or 0)
        scan_bytes = int(ar.get("scan_bytes") or 0)
        scan_chars = int(ar.get("scan_chars") or 0)
        start_line = int(ar.get("start_line") or 0)
        end_line = int(ar.get("end_line") or 0)
        change_status = str(ar.get("change_status") or "new")
        auto_skipped = bool(int(ar.get("auto_skipped") or 0) == 1)

        if "/" in norm:
            derived_dir, derived_name = norm.rsplit("/", 1)
        else:
            derived_dir, derived_name = ".", norm
        ext = str(ar.get("scan_type") or (mr or {}).get("file_type") or Path(derived_name).suffix or "").strip().lower()
        if ext and not ext.startswith("."):
            ext = "." + ext

        changed_attributes: List[str] = []
        if mr is not None:
            master_lines = int(mr.get("verified_lines") or mr.get("declared_lines") or 0)
            master_bytes = int(mr.get("verified_bytes") or mr.get("declared_bytes") or 0)
            master_chars = int(mr.get("verified_chars") or mr.get("declared_chars") or 0)
            lines_delta = scan_lines - master_lines
            bytes_delta = scan_bytes - master_bytes
            chars_delta = (scan_chars - master_chars) if (scan_chars > 0 or master_chars > 0) else 0
            if lines_delta != 0:
                changed_attributes.append("lines")
            if bytes_delta != 0:
                changed_attributes.append("bytes")
            if scan_chars > 0 and master_chars > 0 and chars_delta != 0:
                changed_attributes.append("chars")
            is_confirmed = bool(
                int(mr.get("is_100pct_confirmed") or 0) == 1
                or int(mr.get("verified_100pct") or 0) == 1
            )
            confirmed_at = mr.get("confirmed_at") if is_confirmed else None
            resolved_mfid = mr.get("master_file_id")
        else:
            master_lines = None
            master_bytes = None
            master_chars = None
            lines_delta = scan_lines
            bytes_delta = scan_bytes
            chars_delta = scan_chars
            is_confirmed = False
            confirmed_at = None
            resolved_mfid = mfid or None

        if change_status in ("unchanged_master_match", "unchanged_skip"):
            unch_cnt += 1
            est_lines_saved += max((end_line - start_line + 1) if (start_line > 0 and end_line >= start_line) else 0, scan_lines)
        elif change_status == "modified":
            mod_cnt += 1
        elif change_status == "unconfirmed_master":
            unconf_cnt += 1
        else:
            new_cnt += 1

        entry = {
            "audit_id": ar.get("audit_id"),
            "platform_project_id": ppid,
            "normalized_path": norm,
            "dir_path": derived_dir,
            "file_name": derived_name,
            "ext": ext,
            "project_id": ar.get("project_id"),
            "part_number": ar.get("part_number"),
            "start_line": start_line,
            "end_line": end_line,
            "change_status": change_status,
            "auto_skipped": auto_skipped,
            "master_file_id": resolved_mfid,
            "is_100pct_confirmed": is_confirmed,
            "confirmed_at": confirmed_at,
            "scan_lines": scan_lines,
            "scan_bytes": scan_bytes,
            "scan_chars": scan_chars,
            "master_lines": master_lines,
            "master_bytes": master_bytes,
            "master_chars": master_chars,
            "lines_delta": lines_delta,
            "bytes_delta": bytes_delta,
            "chars_delta": chars_delta,
            "changed_attributes": changed_attributes,
        }
        diff_files.append(entry)
        if change_status == "modified":
            modified_files.append(entry)

    return {
        "scan_id": scan["scan_id"],
        "bundle_id": scan["bundle_id"],
        "bundle_name": scan["bundle_name"],
        "map_file_name": scan["map_file_name"],
        "created_at": scan["created_at"],
        "total_parts": int(scan.get("total_parts") or len(part_rows)),
        "total_files": len(diff_files) or int(scan.get("total_files") or 0),
        "summary": {
            "total_files": len(diff_files) or int(scan.get("total_files") or 0),
            "unchanged_skipped": unch_cnt if diff_files else int(scan.get("unchanged_skipped") or 0),
            "modified": mod_cnt if diff_files else int(scan.get("modified_count") or 0),
            "new": new_cnt if diff_files else int(scan.get("new_count") or 0),
            "unconfirmed_master": unconf_cnt if diff_files else int(scan.get("unconfirmed_master_count") or 0),
            "estimated_lines_saved": est_lines_saved if diff_files else int(scan.get("estimated_lines_saved") or 0),
        },
        "parts": part_rows,
        "files": diff_files,
        "modified_files": modified_files,
    }


def update_scan_audit_auto_skip(
    platform_project_id: str,
    normalized_path: str,
    auto_skipped: bool,
    *,
    project_id: str = "",
) -> int:
    """
    Updates `auto_skipped` on matching `platform_scan_file_audits` rows (scoped to
    `project_id` when supplied, otherwise the latest row for `(platform_project_id, normalized_path)`).
    """
    ppid = str(platform_project_id or "").strip()
    norm = _normalize_platform_rel_path(normalized_path)
    if not ppid or not norm:
        return 0
    val = 1 if auto_skipped else 0
    with get_connection() as conn:
        _ensure_platform_master_store_tables(conn)
        if project_id:
            cur = conn.execute(
                """
                UPDATE platform_scan_file_audits
                SET auto_skipped = ?
                WHERE platform_project_id = ? AND normalized_path = ? AND project_id = ?;
                """,
                (val, ppid, norm, str(project_id).strip()),
            )
        else:
            row = conn.execute(
                """
                SELECT audit_id
                FROM platform_scan_file_audits
                WHERE platform_project_id = ? AND normalized_path = ?
                ORDER BY created_at DESC, rowid DESC
                LIMIT 1;
                """,
                (ppid, norm),
            ).fetchone()
            if row is None:
                return 0
            cur = conn.execute(
                "UPDATE platform_scan_file_audits SET auto_skipped = ? WHERE audit_id = ?;",
                (val, row["audit_id"]),
            )
        conn.commit()
        return int(cur.rowcount or 0)


# =============================================================================
# OneDrive Markdowns Multi-Root Sync Snapshot Store (`_map.md`-First Change Detection)
# =============================================================================

def _ensure_onedrive_sync_snapshots_table(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS onedrive_sync_snapshots (
            snapshot_key TEXT PRIMARY KEY,
            category_folder TEXT NOT NULL,
            bundle_folder TEXT NOT NULL,
            subfolder TEXT DEFAULT '',
            map_file_name TEXT DEFAULT '',
            map_size_kb REAL DEFAULT 0.0,
            map_size_bytes INTEGER DEFAULT 0,
            map_modified_label TEXT DEFAULT '',
            map_fingerprint TEXT DEFAULT '',
            part_count INTEGER DEFAULT 0,
            files_json TEXT DEFAULT '[]',
            sync_status TEXT DEFAULT 'discovered',
            last_scanned_at TEXT NOT NULL,
            last_synced_at TEXT DEFAULT ''
        );
        """
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_onedrive_sync_category ON onedrive_sync_snapshots(category_folder, bundle_folder);"
    )


def make_onedrive_sync_snapshot_key(
    category_folder: str,
    bundle_folder: str,
    subfolder: str = "",
) -> str:
    def _norm(val: str) -> str:
        return re.sub(r"[^a-z0-9]+", "", str(val or "").strip().lower())

    return f"{_norm(category_folder)}::{_norm(bundle_folder)}::{_norm(subfolder)}"


def compute_onedrive_map_fingerprint(
    map_file_name: str = "",
    map_size_kb: float = 0.0,
    map_modified_label: str = "",
) -> str:
    norm_fn = str(map_file_name or "").strip().lower()
    norm_sz = f"{round(float(map_size_kb or 0.0), 2):.2f}"
    norm_mod = re.sub(r"\s+", " ", str(map_modified_label or "").strip().lower())
    raw = f"{norm_fn}|{norm_sz}|{norm_mod}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]


def upsert_onedrive_sync_snapshot(
    *,
    category_folder: str,
    bundle_folder: str,
    subfolder: str = "",
    map_file_name: str = "",
    map_size_kb: float = 0.0,
    map_size_bytes: int = 0,
    map_modified_label: str = "",
    map_fingerprint: Optional[str] = None,
    part_count: int = 0,
    files: Optional[List[Dict[str, Any]]] = None,
    sync_status: str = "discovered",
    mark_synced: bool = False,
) -> Dict[str, Any]:
    """Persists a discovered OneDrive folder + `_map.md` metadata snapshot for change detection."""
    cat = str(category_folder or "").strip()
    bnd = str(bundle_folder or "").strip()
    sub = str(subfolder or "").strip()
    skey = make_onedrive_sync_snapshot_key(cat, bnd, sub)
    mfn = str(map_file_name or "").strip()
    msz_kb = round(float(map_size_kb or 0.0), 2)
    msz_b = int(map_size_bytes or (round(msz_kb * 1024.0) if msz_kb > 0 else 0))
    mmod = re.sub(r"\s+", " ", str(map_modified_label or "").strip())
    fp = str(map_fingerprint or "").strip() or compute_onedrive_map_fingerprint(mfn, msz_kb, mmod)
    files_list = list(files or [])
    files_json = json.dumps(files_list, ensure_ascii=False)
    now_iso = datetime.now().isoformat()
    synced_iso = now_iso if mark_synced else ""

    with get_connection() as conn:
        _ensure_onedrive_sync_snapshots_table(conn)
        conn.execute(
            """
            INSERT INTO onedrive_sync_snapshots (
                snapshot_key, category_folder, bundle_folder, subfolder,
                map_file_name, map_size_kb, map_size_bytes, map_modified_label,
                map_fingerprint, part_count, files_json, sync_status,
                last_scanned_at, last_synced_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(snapshot_key) DO UPDATE SET
                category_folder = excluded.category_folder,
                bundle_folder = excluded.bundle_folder,
                subfolder = excluded.subfolder,
                map_file_name = CASE WHEN excluded.map_file_name != '' THEN excluded.map_file_name ELSE onedrive_sync_snapshots.map_file_name END,
                map_size_kb = CASE WHEN excluded.map_size_kb > 0 THEN excluded.map_size_kb ELSE onedrive_sync_snapshots.map_size_kb END,
                map_size_bytes = CASE WHEN excluded.map_size_bytes > 0 THEN excluded.map_size_bytes ELSE onedrive_sync_snapshots.map_size_bytes END,
                map_modified_label = CASE WHEN excluded.map_modified_label != '' THEN excluded.map_modified_label ELSE onedrive_sync_snapshots.map_modified_label END,
                map_fingerprint = excluded.map_fingerprint,
                part_count = excluded.part_count,
                files_json = excluded.files_json,
                sync_status = excluded.sync_status,
                last_scanned_at = excluded.last_scanned_at,
                last_synced_at = CASE WHEN excluded.last_synced_at != '' THEN excluded.last_synced_at ELSE onedrive_sync_snapshots.last_synced_at END;
            """,
            (
                skey,
                cat,
                bnd,
                sub,
                mfn,
                msz_kb,
                msz_b,
                mmod,
                fp,
                int(part_count or 0),
                files_json,
                str(sync_status or "discovered"),
                now_iso,
                synced_iso,
            ),
        )
        conn.commit()
        row = conn.execute(
            "SELECT * FROM onedrive_sync_snapshots WHERE snapshot_key = ? LIMIT 1;",
            (skey,),
        ).fetchone()

    d = dict(row) if row is not None else {
        "snapshot_key": skey,
        "category_folder": cat,
        "bundle_folder": bnd,
        "subfolder": sub,
        "map_file_name": mfn,
        "map_size_kb": msz_kb,
        "map_size_bytes": msz_b,
        "map_modified_label": mmod,
        "map_fingerprint": fp,
        "part_count": int(part_count or 0),
        "files_json": files_json,
        "sync_status": str(sync_status or "discovered"),
        "last_scanned_at": now_iso,
        "last_synced_at": synced_iso,
    }
    d["files"] = _safe_json_loads(d.get("files_json"), files_list)
    return d


def get_onedrive_sync_snapshots(category_folder: Optional[str] = None) -> List[Dict[str, Any]]:
    with get_connection() as conn:
        _ensure_onedrive_sync_snapshots_table(conn)
        if category_folder:
            norm_cat = re.sub(r"[^a-z0-9]+", "", str(category_folder).strip().lower())
            rows = conn.execute(
                "SELECT * FROM onedrive_sync_snapshots ORDER BY category_folder ASC, bundle_folder ASC, subfolder ASC;"
            ).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                if re.sub(r"[^a-z0-9]+", "", str(d.get("category_folder") or "").lower()) == norm_cat:
                    d["files"] = _safe_json_loads(d.get("files_json"), [])
                    out.append(d)
            return out
        rows = conn.execute(
            "SELECT * FROM onedrive_sync_snapshots ORDER BY category_folder ASC, bundle_folder ASC, subfolder ASC;"
        ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["files"] = _safe_json_loads(d.get("files_json"), [])
            out.append(d)
        return out


def get_onedrive_sync_snapshot(snapshot_key: str) -> Optional[Dict[str, Any]]:
    skey = str(snapshot_key or "").strip()
    if not skey:
        return None
    with get_connection() as conn:
        _ensure_onedrive_sync_snapshots_table(conn)
        row = conn.execute(
            "SELECT * FROM onedrive_sync_snapshots WHERE snapshot_key = ? LIMIT 1;",
            (skey,),
        ).fetchone()
    if row is None:
        return None
    d = dict(row)
    d["files"] = _safe_json_loads(d.get("files_json"), [])
    return d


def mark_onedrive_sync_snapshot_synced(
    snapshot_key: str,
    *,
    map_fingerprint: Optional[str] = None,
    sync_status: str = "UP_TO_DATE_SKIP",
) -> bool:
    skey = str(snapshot_key or "").strip()
    if not skey:
        return False
    now_iso = datetime.now().isoformat()
    with get_connection() as conn:
        _ensure_onedrive_sync_snapshots_table(conn)
        if map_fingerprint:
            cur = conn.execute(
                """
                UPDATE onedrive_sync_snapshots
                SET sync_status = ?, map_fingerprint = ?, last_synced_at = ?
                WHERE snapshot_key = ?;
                """,
                (sync_status, str(map_fingerprint), now_iso, skey),
            )
        else:
            cur = conn.execute(
                """
                UPDATE onedrive_sync_snapshots
                SET sync_status = ?, last_synced_at = ?
                WHERE snapshot_key = ?;
                """,
                (sync_status, now_iso, skey),
            )
        conn.commit()
        return int(cur.rowcount or 0) > 0




