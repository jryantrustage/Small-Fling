"""
Dual-Driver Control DB + Dynamic Per-Session Database Manager
(`server/services/session_db_manager.py`).

Architecture:
  1. **Backend Session State Control Database** (`rehydrate_control` in PostgreSQL, or
     `<data_dir>/rehydrate_control.db` in automatic SQLite fallback):
       - Persists `session_registry` with every session's runtime state, active project,
         device assignment, DAG/telemetry/multipart JSON checkpoints, and dynamic DB handle.
  2. **Dynamic Per-Session Database** (generated automatically on session creation):
       - PostgreSQL mode (`DATABASE_BACKEND` in `auto`/`postgres` when reachable):
         Executes `CREATE DATABASE rehydrate_sess_<safe_id>` (via `psycopg.sql.Identifier`),
         opens a per-session `psycopg_pool.ConnectionPool`, and runs normalized DDL.
       - Automatic SQLite fallback (when Docker Postgres is offline or `REHYDRATE_DB_BACKEND=sqlite`):
         Creates `<data_dir>/sessions/rehydrate_sess_<safe_id>.db` with WAL mode and the
         exact same normalized schema so offline dev & pytest run identically.
       - Inside EVERY session database:
           * `session_projects` — unique projects in this session
           * `bundle_maps` — normalized `_map.md` JSON root attributes (`schemaVersion`, `projectName`,
             `totalParts`, `totalProjectFiles`, `totalSize`, `totalSizeBytes`, `totalPartFileBytes`,
             `totalLines`, `totalChars`, `raw_json`, `map_accuracy_status`, `ocr_comparison_json`)
           * `map_parts` — normalized `parts[]` (`partIndex`, `fileName`, `filesInPart`, `partSize`,
             `partSizeBytes`, `partFileBytes`, `partTotalLines`, `partTotalChars`, OCR actuals, accuracy)
           * `map_files` — normalized `directoryStructure[].files[]` + `code_scan_index` (`#`, `dir_path`,
             `name`, `path`, `startLine`, `endLine`, `lines`, `bytes`, OCR actuals, Sandbox file stats,
             per-attribute comparison JSON, swarm status)
           * `frame_images` — dual capture storage of BOTH WebP thumbnails (`thumbnail_bytes`) AND
             full-resolution PNGs (`highres_bytes`) as `BYTEA`/`BLOB` for immediate review & OCR
           * `file_verification_runs` — audit trail of background per-file agent swarm runs
           * `session_reproduced_markdown` — reproduced part markdown + `_map.md` vs OCR accuracy verdict
"""

from __future__ import annotations

import atexit
import gc
import hashlib
import json
import os
import re
import shutil
import socket
import sqlite3
import threading
import time
import weakref
from contextlib import contextmanager
from urllib.parse import urlparse
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Sequence, Tuple
from urllib.parse import urlparse, urlunparse

import config
from services.session_manager import DEFAULT_SESSION_ID, get_current_session_id, sanitize_session_id

try:
    import psycopg
    from psycopg import sql as pg_sql
    from psycopg.rows import dict_row as pg_dict_row
    from psycopg_pool import ConnectionPool as PgConnectionPool
    HAS_PSYCOPG = True
except Exception:
    psycopg = None  # type: ignore
    pg_sql = None  # type: ignore
    pg_dict_row = None  # type: ignore
    PgConnectionPool = None  # type: ignore
    HAS_PSYCOPG = False


def make_session_db_name(session_id: str) -> str:
    """Deterministic, PostgreSQL-safe identifier for a session's dynamic database."""
    sid = sanitize_session_id(session_id).lower()
    slug = re.sub(r"[^a-z0-9_]+", "_", sid).strip("_") or "default"
    prefix = re.sub(r"[^a-z0-9_]+", "_", (config.POSTGRES_SESSION_DB_PREFIX or "rehydrate_sess_").lower())
    if not prefix or not prefix[0].isalpha():
        prefix = f"rh_{prefix}"
    # PostgreSQL max identifier length is 63 chars
    max_slug_len = max(8, 63 - len(prefix))
    if len(slug) > max_slug_len:
        h = hashlib.sha1(slug.encode("utf-8")).hexdigest()[:8]
        slug = f"{slug[: max_slug_len - 9]}_{h}"
    return f"{prefix}{slug}"


PROJECT_DYNAMIC_TABLE_ROLES: Tuple[str, ...] = (
    "map_files",
    "frame_images",
    "verification_runs",
    "reproduced_md",
)
_SAFE_DYNAMIC_TABLE_RE = re.compile(r"^prj_[a-z0-9_]{1,59}$")


def make_project_table_prefix(project_id: str) -> str:
    """Deterministic, PostgreSQL-safe (`<= 39 chars`, `[a-z0-9_]`) table prefix for a project."""
    raw = str(project_id or "").strip()
    clean = re.sub(r"[^a-z0-9_]+", "_", raw.lower()).strip("_")
    if clean.startswith("proj_"):
        clean = clean[5:]
    h = hashlib.sha1(raw.encode("utf-8")).hexdigest()[:6]
    if not clean:
        return f"prj_{h}"
    if len(clean) > 28:
        clean = clean[:28].rstrip("_")
    return f"prj_{clean}_{h}"


def get_project_dynamic_table_names(project_id: str) -> Dict[str, str]:
    """Returns `{role: table_name}` for all dynamically generated per-project backend tables."""
    prefix = make_project_table_prefix(project_id)
    return {role: f"{prefix}_{role}" for role in PROJECT_DYNAMIC_TABLE_ROLES}


def _project_dynamic_ddl(project_id: str, is_pg: bool) -> List[Tuple[str, str, str]]:
    """DDL statements for a project's dynamically generated PostgreSQL / SQLite tables."""
    blob_t = "BYTEA" if is_pg else "BLOB"
    real_t = "DOUBLE PRECISION" if is_pg else "REAL"
    bigint_t = "BIGINT" if is_pg else "INTEGER"
    names = get_project_dynamic_table_names(project_id)
    for tbl in names.values():
        if not _SAFE_DYNAMIC_TABLE_RE.match(tbl):
            raise ValueError(f"Unsafe dynamic project table identifier: {tbl}")

    t_mf = names["map_files"]
    t_fi = names["frame_images"]
    t_vr = names["verification_runs"]
    t_rm = names["reproduced_md"]
    return [
        (
            "map_files",
            t_mf,
            f"""
            CREATE TABLE IF NOT EXISTS {t_mf} (
                file_number INTEGER PRIMARY KEY,
                bundle_id TEXT DEFAULT '',
                part_index INTEGER DEFAULT 0,
                dir_path TEXT DEFAULT '',
                name TEXT NOT NULL,
                full_path TEXT NOT NULL,
                normalized_path TEXT NOT NULL,
                start_line INTEGER DEFAULT 0,
                end_line INTEGER DEFAULT 0,
                expected_lines INTEGER DEFAULT 0,
                expected_bytes {bigint_t} DEFAULT 0,
                expected_chars {bigint_t} DEFAULT 0,
                file_type TEXT DEFAULT '',
                swarm_status TEXT DEFAULT 'pending',
                ocr_start_line INTEGER DEFAULT 0,
                ocr_end_line INTEGER DEFAULT 0,
                ocr_lines INTEGER DEFAULT 0,
                ocr_bytes {bigint_t} DEFAULT 0,
                ocr_chars {bigint_t} DEFAULT 0,
                ocr_path TEXT DEFAULT '',
                markers_paired INTEGER DEFAULT 0,
                sandbox_path TEXT DEFAULT '',
                sandbox_exists INTEGER DEFAULT 0,
                sandbox_lines INTEGER DEFAULT 0,
                sandbox_bytes {bigint_t} DEFAULT 0,
                sandbox_chars {bigint_t} DEFAULT 0,
                sandbox_sha256 TEXT DEFAULT '',
                map_accurate INTEGER DEFAULT 0,
                attributes_compared INTEGER DEFAULT 0,
                attributes_matched INTEGER DEFAULT 0,
                attributes_mismatched INTEGER DEFAULT 0,
                accuracy_pct {real_t} DEFAULT 0.0,
                attribute_comparison_json TEXT DEFAULT '{{}}',
                source_frame_ids_json TEXT DEFAULT '[]',
                mismatch_reasons_json TEXT DEFAULT '[]',
                updated_at TEXT NOT NULL
            );
            """,
        ),
        (
            "frame_images",
            t_fi,
            f"""
            CREATE TABLE IF NOT EXISTS {t_fi} (
                frame_id TEXT PRIMARY KEY,
                bundle_id TEXT DEFAULT '',
                is_map_frame INTEGER DEFAULT 0,
                page_index INTEGER DEFAULT 0,
                top_line INTEGER DEFAULT 0,
                bottom_line INTEGER DEFAULT 0,
                filename TEXT DEFAULT '',
                highres_mime TEXT DEFAULT 'image/png',
                highres_bytes {blob_t},
                highres_size {bigint_t} DEFAULT 0,
                highres_width INTEGER DEFAULT 0,
                highres_height INTEGER DEFAULT 0,
                thumbnail_mime TEXT DEFAULT 'image/webp',
                thumbnail_bytes {blob_t},
                thumbnail_size {bigint_t} DEFAULT 0,
                thumb_width INTEGER DEFAULT 0,
                thumb_height INTEGER DEFAULT 0,
                content_sha256 TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            """,
        ),
        (
            "verification_runs",
            t_vr,
            f"""
            CREATE TABLE IF NOT EXISTS {t_vr} (
                run_id TEXT PRIMARY KEY,
                bundle_id TEXT DEFAULT '',
                part_index INTEGER DEFAULT 0,
                file_number INTEGER DEFAULT 0,
                file_path TEXT NOT NULL,
                status TEXT NOT NULL,
                ocr_agent_json TEXT DEFAULT '{{}}',
                sandbox_agent_json TEXT DEFAULT '{{}}',
                attribute_compare_json TEXT DEFAULT '{{}}',
                map_accuracy_json TEXT DEFAULT '{{}}',
                duration_ms INTEGER DEFAULT 0,
                created_at TEXT NOT NULL
            );
            """,
        ),
        (
            "reproduced_md",
            t_rm,
            f"""
            CREATE TABLE IF NOT EXISTS {t_rm} (
                part_index INTEGER PRIMARY KEY,
                bundle_id TEXT DEFAULT '',
                file_name TEXT DEFAULT '',
                markdown_text TEXT DEFAULT '',
                line_count INTEGER DEFAULT 0,
                byte_count {bigint_t} DEFAULT 0,
                char_count {bigint_t} DEFAULT 0,
                map_accurate INTEGER DEFAULT 0,
                accuracy_pct {real_t} DEFAULT 0.0,
                comparison_json TEXT DEFAULT '{{}}',
                updated_at TEXT NOT NULL
            );
            """,
        ),
    ]


def _replace_dsn_database(dsn: str, new_dbname: str) -> str:
    parsed = urlparse(dsn)
    return urlunparse(parsed._replace(path=f"/{new_dbname}"))


def _safe_json_loads(raw: Any, default: Any) -> Any:
    if raw is None or raw == "":
        return default.copy() if isinstance(default, (dict, list)) else default
    if isinstance(raw, (dict, list)):
        return raw
    try:
        val = json.loads(raw)
        if isinstance(default, dict) and not isinstance(val, dict):
            return default.copy()
        if isinstance(default, list) and not isinstance(val, list):
            return default.copy()
        return val
    except Exception:
        return default.copy() if isinstance(default, (dict, list)) else default


def _control_ddl(is_pg: bool) -> List[str]:
    return [
        """
        CREATE TABLE IF NOT EXISTS session_registry (
            session_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            db_backend TEXT NOT NULL,
            db_name TEXT NOT NULL,
            db_dsn TEXT DEFAULT '',
            status TEXT DEFAULT 'active',
            active_project_id TEXT DEFAULT '',
            device_model TEXT DEFAULT 'pixel_8',
            device_serial TEXT DEFAULT '',
            dag_state_json TEXT DEFAULT '{}',
            telemetry_json TEXT DEFAULT '{}',
            multipart_state_json TEXT DEFAULT '{}',
            created_at TEXT NOT NULL,
            last_active_at TEXT NOT NULL
        );
        """,
        "CREATE INDEX IF NOT EXISTS idx_session_registry_active ON session_registry(status, last_active_at);",
    ]


def _session_ddl(is_pg: bool) -> List[str]:
    blob_t = "BYTEA" if is_pg else "BLOB"
    real_t = "DOUBLE PRECISION" if is_pg else "REAL"
    bigint_t = "BIGINT" if is_pg else "INTEGER"
    return [
        f"""
        CREATE TABLE IF NOT EXISTS session_projects (
            project_id TEXT PRIMARY KEY,
            session_id TEXT NOT NULL,
            bundle_id TEXT DEFAULT '',
            bundle_name TEXT DEFAULT '',
            part_number INTEGER DEFAULT 0,
            total_parts INTEGER DEFAULT 1,
            name TEXT NOT NULL,
            part_file_name TEXT DEFAULT '',
            target_total_lines INTEGER DEFAULT 0,
            status TEXT DEFAULT 'active',
            is_active INTEGER DEFAULT 0,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        """,
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_session_projects_unique_bundle_part ON session_projects(session_id, bundle_id, part_number) WHERE bundle_id <> '' AND part_number > 0;",
        """
        CREATE TABLE IF NOT EXISTS session_project_tables (
            project_id TEXT NOT NULL,
            table_name TEXT NOT NULL,
            table_role TEXT NOT NULL,
            created_at TEXT NOT NULL,
            PRIMARY KEY (project_id, table_name)
        );
        """,
        "CREATE INDEX IF NOT EXISTS idx_session_project_tables_proj ON session_project_tables(project_id);",
        f"""
        CREATE TABLE IF NOT EXISTS bundle_maps (
            bundle_id TEXT PRIMARY KEY,
            session_id TEXT NOT NULL,
            project_name TEXT NOT NULL,
            schema_version TEXT DEFAULT '1.0',
            generated_by TEXT DEFAULT '',
            generated_at TEXT DEFAULT '',
            map_file_name TEXT DEFAULT '',
            total_parts INTEGER DEFAULT 0,
            total_project_files INTEGER DEFAULT 0,
            total_size TEXT DEFAULT '',
            total_size_bytes {bigint_t} DEFAULT 0,
            total_part_file_bytes {bigint_t} DEFAULT 0,
            total_lines INTEGER DEFAULT 0,
            total_chars {bigint_t} DEFAULT 0,
            raw_json TEXT DEFAULT '{{}}',
            map_accuracy_status TEXT DEFAULT 'pending',
            map_accuracy_pct {real_t} DEFAULT 0.0,
            ocr_comparison_json TEXT DEFAULT '{{}}',
            updated_at TEXT NOT NULL
        );
        """,
        f"""
        CREATE TABLE IF NOT EXISTS map_parts (
            bundle_id TEXT NOT NULL,
            part_index INTEGER NOT NULL,
            project_id TEXT DEFAULT '',
            file_name TEXT NOT NULL,
            part_label TEXT DEFAULT '',
            total_parts INTEGER DEFAULT 1,
            files_in_part INTEGER DEFAULT 0,
            total_project_files INTEGER DEFAULT 0,
            part_size TEXT DEFAULT '',
            part_size_bytes {bigint_t} DEFAULT 0,
            part_file_bytes {bigint_t} DEFAULT 0,
            part_total_lines INTEGER DEFAULT 0,
            part_total_chars {bigint_t} DEFAULT 0,
            ocr_lines_actual INTEGER DEFAULT 0,
            ocr_bytes_actual {bigint_t} DEFAULT 0,
            ocr_chars_actual {bigint_t} DEFAULT 0,
            ocr_files_actual INTEGER DEFAULT 0,
            sandbox_files_recreated INTEGER DEFAULT 0,
            sandbox_files_matched INTEGER DEFAULT 0,
            map_accuracy_status TEXT DEFAULT 'pending',
            accuracy_pct {real_t} DEFAULT 0.0,
            discrepancies_json TEXT DEFAULT '[]',
            attribute_comparison_json TEXT DEFAULT '{{}}',
            updated_at TEXT NOT NULL,
            PRIMARY KEY (bundle_id, part_index)
        );
        """,
        "CREATE INDEX IF NOT EXISTS idx_map_parts_project_id ON map_parts(project_id);",
        f"""
        CREATE TABLE IF NOT EXISTS map_files (
            bundle_id TEXT NOT NULL,
            part_index INTEGER NOT NULL,
            file_number INTEGER NOT NULL,
            project_id TEXT DEFAULT '',
            dir_path TEXT DEFAULT '',
            name TEXT NOT NULL,
            full_path TEXT NOT NULL,
            normalized_path TEXT NOT NULL,
            start_line INTEGER DEFAULT 0,
            end_line INTEGER DEFAULT 0,
            expected_lines INTEGER DEFAULT 0,
            expected_bytes {bigint_t} DEFAULT 0,
            expected_chars {bigint_t} DEFAULT 0,
            file_type TEXT DEFAULT '',
            swarm_status TEXT DEFAULT 'pending',
            ocr_start_line INTEGER DEFAULT 0,
            ocr_end_line INTEGER DEFAULT 0,
            ocr_lines INTEGER DEFAULT 0,
            ocr_bytes {bigint_t} DEFAULT 0,
            ocr_chars {bigint_t} DEFAULT 0,
            ocr_path TEXT DEFAULT '',
            markers_paired INTEGER DEFAULT 0,
            sandbox_path TEXT DEFAULT '',
            sandbox_exists INTEGER DEFAULT 0,
            sandbox_lines INTEGER DEFAULT 0,
            sandbox_bytes {bigint_t} DEFAULT 0,
            sandbox_chars {bigint_t} DEFAULT 0,
            sandbox_sha256 TEXT DEFAULT '',
            map_accurate INTEGER DEFAULT 0,
            attributes_compared INTEGER DEFAULT 0,
            attributes_matched INTEGER DEFAULT 0,
            attributes_mismatched INTEGER DEFAULT 0,
            accuracy_pct {real_t} DEFAULT 0.0,
            attribute_comparison_json TEXT DEFAULT '{{}}',
            source_frame_ids_json TEXT DEFAULT '[]',
            mismatch_reasons_json TEXT DEFAULT '[]',
            updated_at TEXT NOT NULL,
            PRIMARY KEY (bundle_id, part_index, file_number)
        );
        """,
        "CREATE INDEX IF NOT EXISTS idx_map_files_project ON map_files(project_id, file_number);",
        "CREATE INDEX IF NOT EXISTS idx_map_files_norm_path ON map_files(project_id, normalized_path);",
        f"""
        CREATE TABLE IF NOT EXISTS frame_images (
            frame_id TEXT PRIMARY KEY,
            session_id TEXT NOT NULL,
            project_id TEXT DEFAULT '',
            bundle_id TEXT DEFAULT '',
            is_map_frame INTEGER DEFAULT 0,
            page_index INTEGER DEFAULT 0,
            top_line INTEGER DEFAULT 0,
            bottom_line INTEGER DEFAULT 0,
            filename TEXT DEFAULT '',
            highres_mime TEXT DEFAULT 'image/png',
            highres_bytes {blob_t},
            highres_size {bigint_t} DEFAULT 0,
            highres_width INTEGER DEFAULT 0,
            highres_height INTEGER DEFAULT 0,
            thumbnail_mime TEXT DEFAULT 'image/webp',
            thumbnail_bytes {blob_t},
            thumbnail_size {bigint_t} DEFAULT 0,
            thumb_width INTEGER DEFAULT 0,
            thumb_height INTEGER DEFAULT 0,
            content_sha256 TEXT DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        """,
        "CREATE INDEX IF NOT EXISTS idx_frame_images_project ON frame_images(project_id, page_index);",
        "CREATE INDEX IF NOT EXISTS idx_frame_images_bundle_map ON frame_images(bundle_id, is_map_frame, page_index);",
        f"""
        CREATE TABLE IF NOT EXISTS file_verification_runs (
            run_id TEXT PRIMARY KEY,
            session_id TEXT NOT NULL,
            project_id TEXT DEFAULT '',
            bundle_id TEXT DEFAULT '',
            part_index INTEGER DEFAULT 0,
            file_number INTEGER DEFAULT 0,
            file_path TEXT NOT NULL,
            status TEXT NOT NULL,
            ocr_agent_json TEXT DEFAULT '{{}}',
            sandbox_agent_json TEXT DEFAULT '{{}}',
            attribute_compare_json TEXT DEFAULT '{{}}',
            map_accuracy_json TEXT DEFAULT '{{}}',
            duration_ms INTEGER DEFAULT 0,
            created_at TEXT NOT NULL
        );
        """,
        "CREATE INDEX IF NOT EXISTS idx_file_ver_runs_proj ON file_verification_runs(project_id, file_number, created_at);",
        f"""
        CREATE TABLE IF NOT EXISTS session_reproduced_markdown (
            project_id TEXT PRIMARY KEY,
            session_id TEXT NOT NULL,
            bundle_id TEXT DEFAULT '',
            part_index INTEGER DEFAULT 0,
            file_name TEXT DEFAULT '',
            markdown_text TEXT DEFAULT '',
            line_count INTEGER DEFAULT 0,
            byte_count {bigint_t} DEFAULT 0,
            char_count {bigint_t} DEFAULT 0,
            map_accurate INTEGER DEFAULT 0,
            accuracy_pct {real_t} DEFAULT 0.0,
            comparison_json TEXT DEFAULT '{{}}',
            updated_at TEXT NOT NULL
        );
        """,
    ]


class _SessionSQLiteConnection(sqlite3.Connection):
    """Weak-referenceable SQLite connection subclass so dead threads' connections are automatically reclaimed."""


class _DBSessionHandle:
    """Thin dialect-agnostic execution handle over either a PostgreSQL connection or SQLite connection."""

    def __init__(self, conn: Any, *, is_pg: bool):
        self.conn = conn
        self.is_pg = is_pg

    def _adapt_sql(self, query: str) -> str:
        if not self.is_pg:
            return query
        return query.replace("?", "%s")

    def execute(self, query: str, params: Sequence[Any] = ()) -> Any:
        sql_q = self._adapt_sql(query)
        cur = self.conn.cursor()
        cur.execute(sql_q, tuple(params))
        return cur

    def fetchone(self, query: str, params: Sequence[Any] = ()) -> Optional[Dict[str, Any]]:
        cur = self.execute(query, params)
        try:
            row = cur.fetchone()
            if row is None:
                return None
            return dict(row)
        finally:
            try:
                cur.close()
            except Exception:
                pass

    def fetchall(self, query: str, params: Sequence[Any] = ()) -> List[Dict[str, Any]]:
        cur = self.execute(query, params)
        try:
            rows = cur.fetchall()
            return [dict(r) for r in rows]
        finally:
            try:
                cur.close()
            except Exception:
                pass

    def commit(self) -> None:
        self.conn.commit()


class SessionDBManager:
    """
    Manages:
      - Control DB (`rehydrate_control` in Postgres or `<data_dir>/rehydrate_control.db` in SQLite)
      - Dynamic per-session databases (`CREATE DATABASE rehydrate_sess_<id>` in Postgres or
        `<data_dir>/sessions/rehydrate_sess_<id>.db` in SQLite).
    """

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._resolved_backend: Optional[str] = None
        self._last_pg_probe_mono: float = 0.0
        self._pg_probe_backoff_s: float = 60.0
        self._pg_probe_in_flight: bool = False
        self._pg_available: Optional[bool] = None
        self._pg_control_pool: Any = None
        self._pg_session_pools: Dict[str, Any] = {}
        self._initialized_dbs: set[str] = set()
        self._initialized_project_tables: set[Tuple[str, str]] = set()
        self._wal_initialized_paths: set[str] = set()
        self._sqlite_local = threading.local()
        self._sqlite_all_conns: "weakref.WeakSet[sqlite3.Connection]" = weakref.WeakSet()
        self._sqlite_conns_by_path: Dict[str, "weakref.WeakSet[sqlite3.Connection]"] = {}
        self._known_sessions: Dict[str, Dict[str, Any]] = {}
        self._control_upsert_cache: Dict[str, Tuple[Tuple[Any, ...], float]] = {}
        self._test_override_cache: Tuple[str, str, bool] = ("", "", False)
        self._resolved_path_cache: Dict[str, str] = {}

    def _get_base_data_dir(self) -> Path:
        """
        Resolves the active storage data directory dynamically from `db.DB_PATH` so
        isolated pytest fixtures monkeypatching `db.DB_PATH` automatically isolate both
        control and per-session SQLite databases with zero leakage!
        """
        try:
            import db as _db
            if getattr(_db, "DB_PATH", None):
                p = Path(_db.DB_PATH).parent
                p.mkdir(parents=True, exist_ok=True)
                return p
        except Exception:
            pass
        config.DATA_DIR.mkdir(parents=True, exist_ok=True)
        return config.DATA_DIR

    def _is_test_db_override(self) -> bool:
        """Detect when pytest monkeypatched `db.DB_PATH` to a temp directory (cached to avoid Win32 realpath stalls)."""
        try:
            import db as _db
            raw_cur = str(getattr(_db, "DB_PATH", "") or "")
            raw_def = str(config.DATA_DIR / "rehydrate.db")
            c_cur, c_def, c_val = self._test_override_cache
            if raw_cur == c_cur and raw_def == c_def:
                return c_val
            cur_p = Path(raw_cur).resolve()
            default_p = Path(raw_def).resolve()
            legacy_p = (config.DATA_DIR / "matrix_capture.db").resolve()
            val = (cur_p != default_p) and (cur_p != legacy_p)
            self._test_override_cache = (raw_cur, raw_def, val)
            return val
        except Exception:
            return False

    def _tcp_fast_check_pg(self, timeout_s: float = 0.20) -> bool:
        """Sub-200ms TCP socket reachability check so offline Postgres never stalls callers for 4s."""
        try:
            parsed = urlparse(config.POSTGRES_ADMIN_URL)
            host = parsed.hostname or config.POSTGRES_HOST or "127.0.0.1"
            port = int(parsed.port or config.POSTGRES_PORT or 5432)
            with socket.create_connection((host, port), timeout=timeout_s):
                return True
        except OSError:
            return False

    def _probe_postgres_sync(self, *, strict: bool = False) -> bool:
        now = time.monotonic()
        self._last_pg_probe_mono = now
        if not strict and not self._tcp_fast_check_pg(timeout_s=0.20):
            self._pg_available = False
            self._pg_probe_backoff_s = min(300.0, max(60.0, self._pg_probe_backoff_s * 2.0))
            return False
        try:
            with psycopg.connect(config.POSTGRES_ADMIN_URL, connect_timeout=1) as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT 1;")
            self._pg_available = True
            self._pg_probe_backoff_s = 60.0
            return True
        except Exception:
            try:
                maint_dsn = _replace_dsn_database(config.POSTGRES_ADMIN_URL, "postgres")
                with psycopg.connect(maint_dsn, connect_timeout=1, autocommit=True) as conn:
                    with conn.cursor() as cur:
                        cur.execute(
                            "SELECT 1 FROM pg_database WHERE datname = %s;",
                            (config.POSTGRES_CONTROL_DB,),
                        )
                        if cur.fetchone() is None:
                            cur.execute(
                                pg_sql.SQL("CREATE DATABASE {}").format(
                                    pg_sql.Identifier(config.POSTGRES_CONTROL_DB)
                                )
                            )
                self._pg_available = True
                self._pg_probe_backoff_s = 60.0
                return True
            except Exception as exc:
                self._pg_available = False
                self._pg_probe_backoff_s = min(300.0, max(60.0, self._pg_probe_backoff_s * 2.0))
                if strict:
                    raise RuntimeError(f"PostgreSQL unreachable at {config.POSTGRES_ADMIN_URL}: {exc}") from exc
                return False

    def _schedule_bg_pg_probe(self) -> None:
        with self._lock:
            if self._pg_probe_in_flight:
                return
            self._pg_probe_in_flight = True

        def _bg() -> None:
            try:
                self._probe_postgres_sync(strict=False)
            except Exception:
                pass
            finally:
                with self._lock:
                    self._pg_probe_in_flight = False

        threading.Thread(target=_bg, name="pg-reachability-probe", daemon=True).start()

    def resolve_backend(self, force_probe: bool = False) -> str:
        """Returns `'postgres'` or `'sqlite'` without blocking the asyncio event loop."""
        pref = (
            os.environ.get("REHYDRATE_DB_BACKEND")
            or os.environ.get("SMALL_FLING_DB_BACKEND")
            or config.DATABASE_BACKEND
            or "auto"
        ).strip().lower()
        if pref == "sqlite":
            return "sqlite"
        if pref == "auto" and self._is_test_db_override():
            return "sqlite"
        if not HAS_PSYCOPG:
            if pref == "postgres":
                raise RuntimeError("REHYDRATE_DB_BACKEND=postgres requested but psycopg is not installed")
            return "sqlite"

        now = time.monotonic()
        ttl = 30.0 if self._pg_available else self._pg_probe_backoff_s
        if not force_probe and self._pg_available is not None:
            if (now - self._last_pg_probe_mono) >= ttl:
                # Refresh reachability asynchronously in a background daemon thread (0ms stall!)
                self._schedule_bg_pg_probe()
            if self._pg_available:
                return "postgres"
            if pref == "postgres":
                raise RuntimeError(f"PostgreSQL unreachable at {config.POSTGRES_ADMIN_URL}")
            return "sqlite"

        # Initial probe (or explicit force_probe): fast sub-200ms TCP pre-check in auto mode
        ok = self._probe_postgres_sync(strict=(pref == "postgres"))
        return "postgres" if ok else "sqlite"

    def _fast_path_key(self, db_path: Path) -> str:
        raw = str(db_path)
        cached = self._resolved_path_cache.get(raw)
        if cached is not None:
            return cached
        resolved = str(db_path.resolve())
        if len(self._resolved_path_cache) > 256:
            self._resolved_path_cache.clear()
        self._resolved_path_cache[raw] = resolved
        return resolved

    def _sqlite_connect(self, db_path: Path) -> sqlite3.Connection:
        key = self._fast_path_key(db_path)
        conns_map: Dict[str, sqlite3.Connection] = getattr(self._sqlite_local, "conns", None)
        if conns_map is None:
            conns_map = {}
            self._sqlite_local.conns = conns_map
        existing = conns_map.get(key)
        if existing is not None:
            try:
                cur = existing.execute("SELECT 1;")
                cur.close()
                return existing
            except sqlite3.Error:
                conns_map.pop(key, None)

        db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(
            str(db_path),
            timeout=15.0,
            check_same_thread=False,
            factory=_SessionSQLiteConnection,
        )
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA busy_timeout=15000;")
        if key not in self._wal_initialized_paths:
            conn.execute("PRAGMA journal_mode=WAL;")
            self._wal_initialized_paths.add(key)
        conn.execute("PRAGMA synchronous=NORMAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        conn.execute("PRAGMA cache_size=-2000;")
        conn.execute("PRAGMA temp_store=MEMORY;")
        conns_map[key] = conn
        with self._lock:
            self._sqlite_all_conns.add(conn)
            by_path = self._sqlite_conns_by_path.get(key)
            if by_path is None:
                by_path = weakref.WeakSet()
                self._sqlite_conns_by_path[key] = by_path
            by_path.add(conn)
        return conn

    def _get_pg_control_pool(self) -> Any:
        with self._lock:
            if self._pg_control_pool is None:
                dsn = _replace_dsn_database(config.POSTGRES_ADMIN_URL, config.POSTGRES_CONTROL_DB)
                self._pg_control_pool = PgConnectionPool(
                    conninfo=dsn,
                    min_size=1,
                    max_size=8,
                    kwargs={"row_factory": pg_dict_row},
                    open=True,
                )
            return self._pg_control_pool

    def _ensure_pg_database_exists(self, db_name: str) -> str:
        """Executes `CREATE DATABASE <db_name>` dynamically in PostgreSQL if absent."""
        maint_dsn = _replace_dsn_database(config.POSTGRES_ADMIN_URL, "postgres")
        with psycopg.connect(maint_dsn, connect_timeout=4, autocommit=True) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1 FROM pg_database WHERE datname = %s;", (db_name,))
                if cur.fetchone() is None:
                    cur.execute(
                        pg_sql.SQL("CREATE DATABASE {}").format(pg_sql.Identifier(db_name))
                    )
        return _replace_dsn_database(config.POSTGRES_ADMIN_URL, db_name)

    def _get_pg_session_pool(self, db_name: str, dsn: str) -> Any:
        with self._lock:
            pool = self._pg_session_pools.get(db_name)
            if pool is None:
                pool = PgConnectionPool(
                    conninfo=dsn,
                    min_size=1,
                    max_size=8,
                    kwargs={"row_factory": pg_dict_row},
                    open=True,
                )
                self._pg_session_pools[db_name] = pool
            return pool

    def _control_sqlite_path(self) -> Path:
        base = self._get_base_data_dir()
        target = base / "rehydrate_control.db"
        legacy = base / "small_fling_control.db"
        if not target.exists() and legacy.exists() and legacy.stat().st_size > 0:
            try:
                src = sqlite3.connect(str(legacy), timeout=10.0)
                dst = sqlite3.connect(str(target), timeout=10.0)
                with dst:
                    src.backup(dst)
                dst.close()
                src.close()
            except Exception:
                try:
                    shutil.copy2(str(legacy), str(target))
                except Exception:
                    return legacy
        return target

    def _session_sqlite_path(self, session_id: str) -> Path:
        db_name = make_session_db_name(session_id)
        sess_dir = self._get_base_data_dir() / "sessions"
        sess_dir.mkdir(parents=True, exist_ok=True)
        target = sess_dir / f"{db_name}.db"
        if not target.exists():
            # Seamless zero-copy migration for pre-rename `small_fling_sess_<slug>.db` files
            sid = sanitize_session_id(session_id).lower()
            slug = re.sub(r"[^a-z0-9_]+", "_", sid).strip("_") or "default"
            legacy = sess_dir / f"small_fling_sess_{slug}.db"
            if legacy.exists():
                try:
                    legacy.rename(target)
                    for suffix in ("-wal", "-shm"):
                        leg_s = Path(f"{legacy}{suffix}")
                        if leg_s.exists():
                            try:
                                leg_s.rename(Path(f"{target}{suffix}"))
                            except OSError:
                                pass
                except OSError:
                    return legacy
        return target

    @contextmanager
    def control_connection(self) -> Iterator[_DBSessionHandle]:
        backend = self.resolve_backend()
        if backend == "postgres":
            pool = self._get_pg_control_pool()
            with pool.connection() as conn:
                handle = _DBSessionHandle(conn, is_pg=True)
                init_key = f"pg:control:{config.POSTGRES_CONTROL_DB}"
                if init_key not in self._initialized_dbs:
                    with self._lock:
                        if init_key not in self._initialized_dbs:
                            for stmt in _control_ddl(True):
                                handle.execute(stmt)
                            handle.commit()
                            self._initialized_dbs.add(init_key)
                yield handle
        else:
            path = self._control_sqlite_path()
            conn = self._sqlite_connect(path)
            handle = _DBSessionHandle(conn, is_pg=False)
            init_key = f"sqlite:control:{self._fast_path_key(path)}"
            if init_key not in self._initialized_dbs:
                with self._lock:
                    if init_key not in self._initialized_dbs:
                        for stmt in _control_ddl(False):
                            handle.execute(stmt)
                        handle.commit()
                        self._initialized_dbs.add(init_key)
            yield handle

    def ensure_session_database(
        self,
        session_id: Optional[str] = None,
        *,
        name: Optional[str] = None,
        active_project_id: str = "",
        device_model: str = "pixel_8",
        device_serial: str = "",
    ) -> Dict[str, Any]:
        """
        Dynamically generates & initializes a dedicated database for `session_id`
        (PostgreSQL `CREATE DATABASE rehydrate_sess_<id>` or isolated SQLite `.db` file)
        and registers the session in the Control Database.
        """
        sid = sanitize_session_id(session_id or get_current_session_id())
        backend = self.resolve_backend()
        db_name = make_session_db_name(sid)
        now = datetime.now().isoformat()

        if backend == "postgres":
            dsn = self._ensure_pg_database_exists(db_name)
            pool = self._get_pg_session_pool(db_name, dsn)
            init_key = f"pg:sess:{db_name}"
            if init_key not in self._initialized_dbs:
                with self._lock:
                    if init_key not in self._initialized_dbs:
                        with pool.connection() as conn:
                            h = _DBSessionHandle(conn, is_pg=True)
                            for stmt in _session_ddl(True):
                                h.execute(stmt)
                            h.commit()
                        self._initialized_dbs.add(init_key)
            display_dsn = re.sub(r"://([^:@]+):([^@]+)@", r"://\1:***@", dsn)
        else:
            path = self._session_sqlite_path(sid)
            dsn = str(path)
            display_dsn = str(path)
            init_key = f"sqlite:sess:{self._fast_path_key(path)}"
            if init_key not in self._initialized_dbs:
                with self._lock:
                    if init_key not in self._initialized_dbs:
                        conn = self._sqlite_connect(path)
                        h = _DBSessionHandle(conn, is_pg=False)
                        for stmt in _session_ddl(False):
                            h.execute(stmt)
                        h.commit()
                        self._initialized_dbs.add(init_key)

        info = {
            "session_id": sid,
            "db_backend": backend,
            "db_name": db_name,
            "db_dsn": display_dsn,
            "init_key": init_key,
            "created_at": now,
        }
        with self._lock:
            self._known_sessions[sid] = dict(info)

        # Register in Control DB (debounced when identical metadata was already persisted within 30s)
        upsert_sig = (
            sid,
            name or "",
            backend,
            db_name,
            display_dsn,
            active_project_id or "",
            device_model or "pixel_8",
            device_serial or "",
        )
        now_m = time.monotonic()
        prev_up = self._control_upsert_cache.get(sid)
        if prev_up is not None and prev_up[0] == upsert_sig and (now_m - prev_up[1]) < 30.0:
            return info

        try:
            with self.control_connection() as ctrl:
                ctrl.execute(
                    """
                    INSERT INTO session_registry (
                        session_id, name, db_backend, db_name, db_dsn, status,
                        active_project_id, device_model, device_serial, created_at, last_active_at
                    )
                    VALUES (?, ?, ?, ?, ?, 'active', ?, ?, ?, ?, ?)
                    ON CONFLICT(session_id) DO UPDATE SET
                        name = COALESCE(NULLIF(excluded.name, ''), session_registry.name),
                        db_backend = excluded.db_backend,
                        db_name = excluded.db_name,
                        db_dsn = excluded.db_dsn,
                        status = 'active',
                        active_project_id = CASE WHEN excluded.active_project_id <> '' THEN excluded.active_project_id ELSE session_registry.active_project_id END,
                        device_model = excluded.device_model,
                        device_serial = excluded.device_serial,
                        last_active_at = excluded.last_active_at;
                    """,
                    (
                        sid,
                        (name or sid),
                        backend,
                        db_name,
                        display_dsn,
                        active_project_id or "",
                        device_model or "pixel_8",
                        device_serial or "",
                        now,
                        now,
                    ),
                )
                ctrl.commit()
            self._control_upsert_cache[sid] = (upsert_sig, now_m)
        except Exception as exc:
            print(f"[SessionDBManager] control registry upsert note: {exc}")

        return info

    @contextmanager
    def session_connection(self, session_id: Optional[str] = None) -> Iterator[_DBSessionHandle]:
        sid = sanitize_session_id(session_id or get_current_session_id())
        backend = self.resolve_backend()
        if backend == "postgres":
            db_name = make_session_db_name(sid)
            init_key = f"pg:sess:{db_name}"
            if init_key not in self._initialized_dbs:
                self.ensure_session_database(sid)
            dsn = _replace_dsn_database(config.POSTGRES_ADMIN_URL, db_name)
            pool = self._get_pg_session_pool(db_name, dsn)
            with pool.connection() as conn:
                yield _DBSessionHandle(conn, is_pg=True)
        else:
            path = self._session_sqlite_path(sid)
            init_key = f"sqlite:sess:{self._fast_path_key(path)}"
            if init_key not in self._initialized_dbs or sid not in self._known_sessions:
                self.ensure_session_database(sid)
            conn = self._sqlite_connect(path)
            yield _DBSessionHandle(conn, is_pg=False)

    def persist_session_state(
        self,
        session_id: str,
        *,
        name: Optional[str] = None,
        active_project_id: Optional[str] = None,
        device_model: Optional[str] = None,
        device_serial: Optional[str] = None,
        dag_state: Optional[Dict[str, Any]] = None,
        telemetry: Optional[Dict[str, Any]] = None,
        multipart_state: Optional[Dict[str, Any]] = None,
    ) -> None:
        sid = sanitize_session_id(session_id)
        self.ensure_session_database(
            sid,
            name=name,
            active_project_id=active_project_id or "",
            device_model=device_model or "pixel_8",
            device_serial=device_serial or "",
        )
        now = datetime.now().isoformat()
        with self.control_connection() as ctrl:
            row = ctrl.fetchone("SELECT * FROM session_registry WHERE session_id = ?;", (sid,))
            if not row:
                return
            ctrl.execute(
                """
                UPDATE session_registry
                SET name = ?,
                    active_project_id = ?,
                    device_model = ?,
                    device_serial = ?,
                    dag_state_json = ?,
                    telemetry_json = ?,
                    multipart_state_json = ?,
                    last_active_at = ?
                WHERE session_id = ?;
                """,
                (
                    name if name is not None else row["name"],
                    active_project_id if active_project_id is not None else row["active_project_id"],
                    device_model if device_model is not None else row["device_model"],
                    device_serial if device_serial is not None else row["device_serial"],
                    json.dumps(dag_state, default=str) if dag_state is not None else row["dag_state_json"],
                    json.dumps(telemetry, default=str) if telemetry is not None else row["telemetry_json"],
                    json.dumps(multipart_state, default=str) if multipart_state is not None else row["multipart_state_json"],
                    now,
                    sid,
                ),
            )
            ctrl.commit()

    def list_registered_sessions(self) -> List[Dict[str, Any]]:
        try:
            with self.control_connection() as ctrl:
                rows = ctrl.fetchall("SELECT * FROM session_registry ORDER BY created_at ASC;")
            out: List[Dict[str, Any]] = []
            for r in rows:
                d = dict(r)
                d["dag_state"] = _safe_json_loads(d.pop("dag_state_json", "{}"), {})
                d["telemetry"] = _safe_json_loads(d.pop("telemetry_json", "{}"), {})
                d["multipart_state"] = _safe_json_loads(d.pop("multipart_state_json", "{}"), {})
                out.append(d)
            return out
        except Exception:
            return []

    # ── Dynamic Per-Project Tables & Cleanup Helpers ──────────────────────────

    def _list_live_dynamic_tables_on_handle(
        self,
        h: _DBSessionHandle,
        prefix: Optional[str] = None,
    ) -> List[str]:
        like_pat = f"{prefix}_%" if prefix else "prj_%"
        try:
            if h.is_pg:
                rows = h.fetchall(
                    "SELECT table_name FROM information_schema.tables "
                    "WHERE table_schema = 'public' AND table_type = 'BASE TABLE' "
                    "AND table_name LIKE ? ORDER BY table_name ASC;",
                    (like_pat,),
                )
            else:
                rows = h.fetchall(
                    "SELECT name AS table_name FROM sqlite_master "
                    "WHERE type = 'table' AND name LIKE ? ORDER BY name ASC;",
                    (like_pat,),
                )
            return [
                str(r["table_name"])
                for r in rows
                if r.get("table_name") and _SAFE_DYNAMIC_TABLE_RE.match(str(r["table_name"]))
            ]
        except Exception:
            return []

    def _drop_table_on_handle(self, h: _DBSessionHandle, table_name: str) -> bool:
        t = str(table_name or "").strip().lower()
        if not _SAFE_DYNAMIC_TABLE_RE.match(t):
            return False
        try:
            if h.is_pg and pg_sql is not None:
                cur = h.conn.cursor()
                cur.execute(
                    pg_sql.SQL("DROP TABLE IF EXISTS {} CASCADE").format(pg_sql.Identifier(t))
                )
            else:
                h.execute(f'DROP TABLE IF EXISTS "{t}";')
            return True
        except Exception as exc:
            print(f"[SessionDBManager] DROP TABLE warning ({t}): {exc}")
            return False

    def ensure_project_tables(
        self,
        project_id: str,
        *,
        session_id: Optional[str] = None,
        handle: Optional[_DBSessionHandle] = None,
    ) -> Dict[str, str]:
        """
        Dynamically creates per-project backend tables (`prj_<slug>_map_files`,
        `prj_<slug>_frame_images`, `prj_<slug>_verification_runs`, `prj_<slug>_reproduced_md`)
        inside the session's PostgreSQL (or SQLite fallback) database and registers them.
        """
        if not project_id:
            return {}
        sid = sanitize_session_id(session_id or get_current_session_id())
        names = get_project_dynamic_table_names(project_id)
        cache_key = (sid, project_id)
        if cache_key in self._initialized_project_tables:
            return names

        now = datetime.now().isoformat()

        def _apply(h: _DBSessionHandle) -> None:
            for role, tbl, ddl in _project_dynamic_ddl(project_id, h.is_pg):
                h.execute(ddl)
                h.execute(
                    """
                    INSERT INTO session_project_tables (project_id, table_name, table_role, created_at)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT(project_id, table_name) DO NOTHING;
                    """,
                    (project_id, tbl, role, now),
                )

        if handle is not None:
            _apply(handle)
        else:
            with self.session_connection(sid) as h:
                _apply(h)
                h.commit()
        with self._lock:
            self._initialized_project_tables.add(cache_key)
        return names

    def list_project_dynamic_tables(
        self,
        project_id: str,
        *,
        session_id: Optional[str] = None,
    ) -> List[str]:
        if not project_id:
            return []
        sid = sanitize_session_id(session_id or get_current_session_id())
        if not self._session_db_exists(sid):
            return []
        prefix = make_project_table_prefix(project_id)
        with self.session_connection(sid) as h:
            live_by_prefix = set(self._list_live_dynamic_tables_on_handle(h, prefix=prefix))
            live_all = set(self._list_live_dynamic_tables_on_handle(h, prefix=None))
            try:
                reg_rows = h.fetchall(
                    "SELECT table_name FROM session_project_tables WHERE project_id = ?;",
                    (project_id,),
                )
                for r in reg_rows:
                    tn = str(r.get("table_name") or "")
                    if tn in live_all:
                        live_by_prefix.add(tn)
            except Exception:
                pass
            return sorted(live_by_prefix)

    def drop_project_dynamic_tables(
        self,
        project_id: str,
        *,
        session_id: Optional[str] = None,
        handle: Optional[_DBSessionHandle] = None,
    ) -> List[str]:
        """
        Drops all dynamically generated PostgreSQL / SQLite tables associated with `project_id`
        (`DROP TABLE IF EXISTS <prj_...> CASCADE`) and removes their registry entries.
        """
        if not project_id:
            return []
        sid = sanitize_session_id(session_id or get_current_session_id())
        prefix = make_project_table_prefix(project_id)
        dropped: List[str] = []

        def _drop(h: _DBSessionHandle) -> None:
            targets = set(self._list_live_dynamic_tables_on_handle(h, prefix=prefix))
            try:
                reg_rows = h.fetchall(
                    "SELECT table_name FROM session_project_tables WHERE project_id = ?;",
                    (project_id,),
                )
                for r in reg_rows:
                    tn = str(r.get("table_name") or "")
                    if _SAFE_DYNAMIC_TABLE_RE.match(tn):
                        targets.add(tn)
            except Exception:
                pass
            for tn in sorted(targets):
                if self._drop_table_on_handle(h, tn):
                    dropped.append(tn)
            try:
                h.execute("DELETE FROM session_project_tables WHERE project_id = ?;", (project_id,))
            except Exception:
                pass

        if handle is not None:
            _drop(handle)
        else:
            if not self._session_db_exists(sid):
                return []
            with self.session_connection(sid) as h:
                _drop(h)
                h.commit()

        with self._lock:
            self._initialized_project_tables.discard((sid, project_id))
        return dropped

    def _session_db_exists(self, session_id: str) -> bool:
        sid = sanitize_session_id(session_id)
        backend = self.resolve_backend()
        if backend == "postgres":
            db_name = make_session_db_name(sid)
            if db_name in self._pg_session_pools:
                return True
            try:
                maint_dsn = _replace_dsn_database(config.POSTGRES_ADMIN_URL, "postgres")
                with psycopg.connect(maint_dsn, connect_timeout=3) as conn:
                    with conn.cursor() as cur:
                        cur.execute("SELECT 1 FROM pg_database WHERE datname = %s;", (db_name,))
                        return cur.fetchone() is not None
            except Exception:
                return False
        else:
            db_name = make_session_db_name(sid)
            p = self._get_base_data_dir() / "sessions" / f"{db_name}.db"
            return p.exists()

    def _discover_existing_session_ids(self) -> List[str]:
        sids: List[str] = []
        seen: set[str] = set()

        def _add(s: Optional[str]) -> None:
            if not s:
                return
            cs = sanitize_session_id(s)
            if cs not in seen and self._session_db_exists(cs):
                seen.add(cs)
                sids.append(cs)

        _add(get_current_session_id())
        _add(DEFAULT_SESSION_ID)
        with self._lock:
            for ks in list(self._known_sessions.keys()):
                _add(ks)
        try:
            for row in self.list_registered_sessions():
                _add(row.get("session_id"))
        except Exception:
            pass
        return sids

    def _remove_project_sandbox_dirs(
        self,
        project_id: str,
        *,
        session_id: Optional[str] = None,
    ) -> List[str]:
        if not project_id:
            return []
        safe_pid = re.sub(r"[^a-zA-Z0-9_.\-]+", "_", project_id)
        removed: List[str] = []
        roots = [config.STORAGE_DIR / "sandbox"]
        if not self._is_test_db_override():
            server_sbx = Path(__file__).resolve().parents[1] / "storage" / "sandbox"
            if server_sbx not in roots:
                roots.append(server_sbx)
        for root in roots:
            if not root.exists():
                continue
            if session_id:
                cand_dirs = [root / sanitize_session_id(session_id) / safe_pid]
            else:
                cand_dirs = [d / safe_pid for d in root.iterdir() if d.is_dir()]
            for p_dir in cand_dirs:
                if p_dir.exists():
                    try:
                        shutil.rmtree(p_dir, ignore_errors=True)
                        removed.append(str(p_dir))
                    except Exception:
                        pass
        return removed

    def _remove_session_sandbox_dirs(self, session_id: str) -> List[str]:
        safe_sid = sanitize_session_id(session_id)
        removed: List[str] = []
        roots = [config.STORAGE_DIR / "sandbox"]
        if not self._is_test_db_override():
            server_sbx = Path(__file__).resolve().parents[1] / "storage" / "sandbox"
            if server_sbx not in roots:
                roots.append(server_sbx)
        for root in roots:
            s_dir = root / safe_sid
            if s_dir.exists():
                try:
                    shutil.rmtree(s_dir, ignore_errors=True)
                    removed.append(str(s_dir))
                except Exception:
                    pass
        return removed

    def collect_session_descendants(self, session_id: str) -> Dict[str, Any]:
        """
        Inspects a session's dynamic database BEFORE deletion and returns every descendant
        project, bundle/map, frame, and dynamically generated per-project table owned by it.
        """
        sid = sanitize_session_id(session_id)
        out: Dict[str, Any] = {
            "session_id": sid,
            "project_ids": [],
            "projects": [],
            "bundle_ids": [],
            "bundle_maps": [],
            "dynamic_tables": [],
            "frame_filenames": [],
        }
        if not self._session_db_exists(sid):
            return out

        pid_set: set[str] = set()
        bid_set: set[str] = set()
        fn_set: set[str] = set()
        try:
            with self.session_connection(sid) as h:
                proj_rows = h.fetchall("SELECT * FROM session_projects;")
                out["projects"] = proj_rows
                for p in proj_rows:
                    if p.get("project_id"):
                        pid_set.add(str(p["project_id"]))
                    if p.get("bundle_id"):
                        bid_set.add(str(p["bundle_id"]))
                for tbl in ("session_project_tables", "map_parts", "map_files", "frame_images", "session_reproduced_markdown"):
                    try:
                        for r in h.fetchall(f"SELECT DISTINCT project_id FROM {tbl} WHERE project_id <> '';"):
                            if r.get("project_id"):
                                pid_set.add(str(r["project_id"]))
                    except Exception:
                        pass
                bmap_rows = h.fetchall(
                    "SELECT bundle_id, project_name, map_file_name FROM bundle_maps;"
                )
                out["bundle_maps"] = bmap_rows
                for bm in bmap_rows:
                    if bm.get("bundle_id"):
                        bid_set.add(str(bm["bundle_id"]))
                for tbl in ("map_parts", "map_files", "frame_images"):
                    try:
                        for r in h.fetchall(f"SELECT DISTINCT bundle_id FROM {tbl} WHERE bundle_id <> '';"):
                            if r.get("bundle_id"):
                                bid_set.add(str(r["bundle_id"]))
                    except Exception:
                        pass
                try:
                    for r in h.fetchall("SELECT frame_id, filename FROM frame_images;"):
                        if r.get("filename"):
                            fn_set.add(str(r["filename"]))
                        if r.get("frame_id"):
                            fn_set.add(f"{r['frame_id']}.png")
                except Exception:
                    pass
                out["dynamic_tables"] = self._list_live_dynamic_tables_on_handle(h, prefix=None)
        except Exception as exc:
            print(f"[SessionDBManager] collect_session_descendants note ({sid}): {exc}")

        out["project_ids"] = sorted(pid_set)
        out["bundle_ids"] = sorted(bid_set)
        out["frame_filenames"] = sorted(fn_set)
        return out

    def clear_all_projects_in_session_database(self, session_id: str) -> Dict[str, Any]:
        """
        Drops ALL dynamically generated per-project backend tables (`prj_*`), removes all
        project/map/file/frame/verification/markdown rows inside `session_id`'s dynamic database,
        deletes its sandbox directory, and clears persisted workflow/telemetry JSON in the Control DB
        while keeping the session database alive and ready.
        """
        sid = sanitize_session_id(session_id)
        dropped_tables: List[str] = []
        if self._session_db_exists(sid):
            with self.session_connection(sid) as h:
                for tn in self._list_live_dynamic_tables_on_handle(h, prefix=None):
                    if self._drop_table_on_handle(h, tn):
                        dropped_tables.append(tn)
                for tbl in (
                    "session_project_tables",
                    "session_projects",
                    "bundle_maps",
                    "map_parts",
                    "map_files",
                    "frame_images",
                    "file_verification_runs",
                    "session_reproduced_markdown",
                ):
                    try:
                        h.execute(f"DELETE FROM {tbl};")
                    except Exception:
                        pass
                h.commit()
        with self._lock:
            self._initialized_project_tables = {
                k for k in self._initialized_project_tables if k[0] != sid
            }
        sbx_removed = self._remove_session_sandbox_dirs(sid)
        try:
            with self.control_connection() as ctrl:
                ctrl.execute(
                    """
                    UPDATE session_registry
                    SET active_project_id = '',
                        dag_state_json = '{}',
                        telemetry_json = '{}',
                        multipart_state_json = '{}',
                        last_active_at = ?
                    WHERE session_id = ?;
                    """,
                    (datetime.now().isoformat(), sid),
                )
                ctrl.commit()
        except Exception:
            pass
        return {
            "session_id": sid,
            "dropped_tables": dropped_tables,
            "sandbox_dirs_removed": sbx_removed,
            "cleared": True,
        }

    def reset_default_session_database(self) -> Dict[str, Any]:
        """Drops all dynamic project tables and clears all session objects + workflow telemetry inside the default session DB."""
        res = self.clear_all_projects_in_session_database(DEFAULT_SESSION_ID)
        res["reset"] = True
        return res

    def drop_session_database(self, session_id: str) -> Dict[str, Any]:
        """
        Drops all dynamically generated per-project tables, removes session sandbox directories,
        drops the dynamic database for a terminated non-default session, and removes its control row.
        """
        sid = sanitize_session_id(session_id)
        if sid == DEFAULT_SESSION_ID:
            return self.reset_default_session_database()
        db_name = make_session_db_name(sid)
        backend = self.resolve_backend()
        dropped_tables: List[str] = []

        # Explicitly drop all dynamically generated per-project tables before dropping the DB
        if self._session_db_exists(sid):
            try:
                with self.session_connection(sid) as h:
                    for tn in self._list_live_dynamic_tables_on_handle(h, prefix=None):
                        if self._drop_table_on_handle(h, tn):
                            dropped_tables.append(tn)
                    h.commit()
            except Exception as exc:
                print(f"[SessionDBManager] Pre-drop dynamic tables note ({sid}): {exc}")

        with self._lock:
            self._known_sessions.pop(sid, None)
            self._control_upsert_cache.pop(sid, None)
            self._initialized_project_tables = {
                k for k in self._initialized_project_tables if k[0] != sid
            }
            if backend == "postgres":
                pool = self._pg_session_pools.pop(db_name, None)
                if pool is not None:
                    try:
                        pool.close()
                    except Exception:
                        pass
                self._initialized_dbs.discard(f"pg:sess:{db_name}")
            else:
                path = self._session_sqlite_path(sid)
                key = self._fast_path_key(path)
                conns_map: Dict[str, sqlite3.Connection] = getattr(self._sqlite_local, "conns", None) or {}
                c_local = conns_map.pop(key, None)
                by_path = self._sqlite_conns_by_path.pop(key, None)
                to_close = list(by_path) if by_path is not None else []
                if c_local is not None and c_local not in to_close:
                    to_close.append(c_local)
                for c in to_close:
                    self._sqlite_all_conns.discard(c)
                    try:
                        c.close()
                    except Exception:
                        pass
                self._initialized_dbs.discard(f"sqlite:sess:{key}")
                self._wal_initialized_paths.discard(key)

        if backend == "postgres":
            try:
                maint_dsn = _replace_dsn_database(config.POSTGRES_ADMIN_URL, "postgres")
                with psycopg.connect(maint_dsn, connect_timeout=4, autocommit=True) as conn:
                    with conn.cursor() as cur:
                        cur.execute(
                            pg_sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(
                                pg_sql.Identifier(db_name)
                            )
                        )
            except Exception as exc:
                print(f"[SessionDBManager] PG drop database note ({db_name}): {exc}")
        else:
            path = self._session_sqlite_path(sid)
            for attempt in range(2):
                failed = False
                for ext in ("", "-wal", "-shm"):
                    p_del = Path(f"{path}{ext}")
                    try:
                        p_del.unlink(missing_ok=True)
                    except PermissionError:
                        failed = True
                    except Exception:
                        pass
                if not failed:
                    break
                gc.collect()
                time.sleep(0.05)

        sbx_removed = self._remove_session_sandbox_dirs(sid)

        try:
            with self.control_connection() as ctrl:
                ctrl.execute("DELETE FROM session_registry WHERE session_id = ?;", (sid,))
                ctrl.commit()
        except Exception:
            pass
        return {
            "session_id": sid,
            "dropped": True,
            "dropped_database": db_name,
            "db_backend": backend,
            "dropped_tables": dropped_tables,
            "sandbox_dirs_removed": sbx_removed,
        }

    # ── Unique Session Projects ───────────────────────────────────────────────

    def upsert_session_project(
        self,
        project: Dict[str, Any],
        *,
        session_id: Optional[str] = None,
    ) -> None:
        if not isinstance(project, dict) or not project.get("id"):
            return
        sid = sanitize_session_id(session_id or get_current_session_id())
        now = datetime.now().isoformat()
        pid = str(project["id"])
        bid = str(project.get("bundle_id") or "")
        pno = int(project.get("part_number") or 0)
        with self.session_connection(sid) as h:
            # Maintain uniqueness on (session_id, bundle_id, part_number) when bundle/part present
            if bid and pno > 0:
                existing = h.fetchone(
                    "SELECT project_id FROM session_projects WHERE session_id = ? AND bundle_id = ? AND part_number = ?;",
                    (sid, bid, pno),
                )
                if existing and existing["project_id"] != pid:
                    old_pid = str(existing["project_id"])
                    self.drop_project_dynamic_tables(old_pid, session_id=sid, handle=h)
                    h.execute("DELETE FROM session_projects WHERE project_id = ?;", (old_pid,))
            h.execute(
                """
                INSERT INTO session_projects (
                    project_id, session_id, bundle_id, bundle_name, part_number, total_parts,
                    name, part_file_name, target_total_lines, status, is_active, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(project_id) DO UPDATE SET
                    bundle_id = excluded.bundle_id,
                    bundle_name = excluded.bundle_name,
                    part_number = excluded.part_number,
                    total_parts = excluded.total_parts,
                    name = excluded.name,
                    part_file_name = excluded.part_file_name,
                    target_total_lines = excluded.target_total_lines,
                    status = excluded.status,
                    is_active = excluded.is_active,
                    updated_at = excluded.updated_at;
                """,
                (
                    pid,
                    sid,
                    bid,
                    str(project.get("bundle_name") or ""),
                    pno,
                    int(project.get("total_parts") or 1),
                    str(project.get("name") or pid),
                    str(project.get("part_file_name") or ""),
                    int(project.get("target_total_lines") or 0),
                    str(project.get("status") or "active"),
                    int(project.get("is_active") or 0),
                    str(project.get("created_at") or now),
                    now,
                ),
            )
            # Provision dynamically generated per-project backend tables immediately
            self.ensure_project_tables(pid, session_id=sid, handle=h)
            h.commit()

    def list_session_projects(self, session_id: Optional[str] = None) -> List[Dict[str, Any]]:
        sid = sanitize_session_id(session_id or get_current_session_id())
        with self.session_connection(sid) as h:
            return h.fetchall(
                "SELECT * FROM session_projects WHERE session_id = ? ORDER BY updated_at DESC;",
                (sid,),
            )

    def delete_session_project(
        self,
        project_id: str,
        *,
        session_id: Optional[str] = None,
        all_sessions: bool = True,
        bundle_id: str = "",
    ) -> Dict[str, Any]:
        """
        Drops ALL dynamically generated backend PostgreSQL / SQLite tables for `project_id`,
        cleans all project-scoped rows (`session_projects`, `map_files`, `map_parts`,
        `frame_images`, `file_verification_runs`, `session_reproduced_markdown`), removes
        orphan bundle maps/map frames when the last part of a bundle is deleted, and removes
        recreated sandbox directories for the project.
        """
        summary: Dict[str, Any] = {
            "project_id": project_id,
            "dropped_tables": [],
            "cleaned_sessions": [],
            "deleted_bundles": [],
            "sandbox_dirs_removed": [],
        }
        if not project_id:
            return summary

        if all_sessions:
            target_sids = self._discover_existing_session_ids()
            if session_id:
                req_sid = sanitize_session_id(session_id)
                if req_sid not in target_sids and self._session_db_exists(req_sid):
                    target_sids.insert(0, req_sid)
        else:
            req_sid = sanitize_session_id(session_id or get_current_session_id())
            target_sids = [req_sid] if self._session_db_exists(req_sid) else []

        prefix = make_project_table_prefix(project_id)

        for csid in target_sids:
            try:
                with self.session_connection(csid) as h:
                    proj_row = h.fetchone(
                        "SELECT bundle_id, part_number FROM session_projects WHERE project_id = ?;",
                        (project_id,),
                    )
                    part_row = h.fetchone(
                        "SELECT bundle_id, part_index FROM map_parts WHERE project_id = ?;",
                        (project_id,),
                    )
                    live_dyn = self._list_live_dynamic_tables_on_handle(h, prefix=prefix)
                    has_any = bool(proj_row or part_row or live_dyn)
                    if not has_any:
                        # Check if any project-scoped rows exist in rollup tables
                        for chk_tbl in ("frame_images", "map_files", "file_verification_runs", "session_reproduced_markdown"):
                            if h.fetchone(f"SELECT 1 FROM {chk_tbl} WHERE project_id = ? LIMIT 1;", (project_id,)):
                                has_any = True
                                break
                    if not has_any:
                        continue

                    eff_bid = str(
                        bundle_id
                        or (proj_row or {}).get("bundle_id")
                        or (part_row or {}).get("bundle_id")
                        or ""
                    ).strip()

                    # 1. DROP dynamically generated per-project backend tables
                    dropped = self.drop_project_dynamic_tables(project_id, session_id=csid, handle=h)
                    summary["dropped_tables"].extend(dropped)

                    # 2. Delete all project-scoped rows across session tables
                    for tbl in (
                        "session_projects",
                        "map_files",
                        "map_parts",
                        "frame_images",
                        "file_verification_runs",
                        "session_reproduced_markdown",
                    ):
                        try:
                            h.execute(f"DELETE FROM {tbl} WHERE project_id = ?;", (project_id,))
                        except Exception:
                            pass

                    # 3. If this was the last project/part for its bundle in this session, purge bundle map & map frames too
                    if eff_bid:
                        rem_proj = h.fetchone(
                            "SELECT 1 FROM session_projects WHERE bundle_id = ? LIMIT 1;",
                            (eff_bid,),
                        )
                        rem_part = h.fetchone(
                            "SELECT 1 FROM map_parts WHERE bundle_id = ? AND project_id <> '' LIMIT 1;",
                            (eff_bid,),
                        )
                        if not rem_proj and not rem_part:
                            for b_tbl in ("bundle_maps", "map_parts", "map_files", "frame_images", "file_verification_runs", "session_reproduced_markdown"):
                                try:
                                    h.execute(f"DELETE FROM {b_tbl} WHERE bundle_id = ?;", (eff_bid,))
                                except Exception:
                                    pass
                            if eff_bid not in summary["deleted_bundles"]:
                                summary["deleted_bundles"].append(eff_bid)

                    h.commit()
                    summary["cleaned_sessions"].append(csid)
            except Exception as exc:
                print(f"[SessionDBManager] delete_session_project note ({csid}/{project_id}): {exc}")

        summary["sandbox_dirs_removed"] = self._remove_project_sandbox_dirs(
            project_id,
            session_id=None if all_sessions else sanitize_session_id(session_id or get_current_session_id()),
        )
        return summary

    def delete_bundle_from_session_db(
        self,
        bundle_id: str,
        *,
        project_ids: Optional[Sequence[str]] = None,
        session_id: Optional[str] = None,
        all_sessions: bool = True,
    ) -> Dict[str, Any]:
        """Drops all dynamic per-project tables and all bundle/map/file/frame objects for `bundle_id`."""
        summary: Dict[str, Any] = {
            "bundle_id": bundle_id,
            "dropped_tables": [],
            "cleaned_sessions": [],
            "sandbox_dirs_removed": [],
        }
        if not bundle_id and not project_ids:
            return summary

        if all_sessions:
            target_sids = self._discover_existing_session_ids()
        else:
            req_sid = sanitize_session_id(session_id or get_current_session_id())
            target_sids = [req_sid] if self._session_db_exists(req_sid) else []

        all_pids: set[str] = {str(p) for p in (project_ids or []) if p}

        for csid in target_sids:
            try:
                with self.session_connection(csid) as h:
                    session_pids = set(all_pids)
                    if bundle_id:
                        for tbl in ("session_projects", "map_parts", "map_files"):
                            for r in h.fetchall(
                                f"SELECT DISTINCT project_id FROM {tbl} WHERE bundle_id = ? AND project_id <> '';",
                                (bundle_id,),
                            ):
                                if r.get("project_id"):
                                    session_pids.add(str(r["project_id"]))

                    for pid in sorted(session_pids):
                        dropped = self.drop_project_dynamic_tables(pid, session_id=csid, handle=h)
                        summary["dropped_tables"].extend(dropped)
                        for tbl in (
                            "session_projects",
                            "map_files",
                            "map_parts",
                            "frame_images",
                            "file_verification_runs",
                            "session_reproduced_markdown",
                        ):
                            try:
                                h.execute(f"DELETE FROM {tbl} WHERE project_id = ?;", (pid,))
                            except Exception:
                                pass
                        all_pids.add(pid)

                    if bundle_id:
                        for tbl in (
                            "bundle_maps",
                            "map_parts",
                            "map_files",
                            "frame_images",
                            "file_verification_runs",
                            "session_reproduced_markdown",
                            "session_projects",
                        ):
                            try:
                                h.execute(f"DELETE FROM {tbl} WHERE bundle_id = ?;", (bundle_id,))
                            except Exception:
                                pass
                    h.commit()
                    summary["cleaned_sessions"].append(csid)
            except Exception as exc:
                print(f"[SessionDBManager] delete_bundle_from_session_db note ({csid}/{bundle_id}): {exc}")

        for pid in sorted(all_pids):
            summary["sandbox_dirs_removed"].extend(self._remove_project_sandbox_dirs(pid))
        return summary

    # ── Normalized `_map.md` JSON Ingestion & Querying ────────────────────────

    def upsert_bundle_map_schema(
        self,
        bundle_id: str,
        raw_schema: Dict[str, Any],
        *,
        map_file_name: str = "",
        part_project_ids: Optional[Dict[int, str]] = None,
        session_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Normalizes the full `_map.md` JSON schema into `bundle_maps`, `map_parts`, and `map_files`
        inside the active session's dynamic database.

        Supports all exact fields from the canonical Analyzer Platform Scan schema:
          - Root: `schemaVersion`, `projectName`, `generatedBy`, `generatedAt`, `totalParts`,
            `totalProjectFiles`, `totalSize`, `totalSizeBytes`, `totalPartFileBytes`,
            `totalLines`, `totalChars`
          - Parts: `fileName`, `part`, `partIndex`, `totalParts`, `filesInPart`,
            `totalProjectFiles`, `partSize`, `partSizeBytes`, `partFileBytes`,
            `partTotalLines`, `partTotalChars`
          - Files (`directoryStructure[].files[]`): `dir_path`, `name`, `startLine`, `endLine`,
            `code_scan_index.{#, path, lines, bytes}`
        """
        sid = sanitize_session_id(session_id or get_current_session_id())
        schema = raw_schema if isinstance(raw_schema, dict) else {}
        project_name = str(schema.get("projectName") or schema.get("project_name") or bundle_id).strip()
        if not bundle_id:
            slug = re.sub(r"[^a-z0-9]+", "_", project_name.lower()).strip("_") or "bundle"
            bundle_id = f"bundle_{slug}"
        now = datetime.now().isoformat()
        parts_list = [p for p in (schema.get("parts") or []) if isinstance(p, dict)]
        pid_map = part_project_ids or {}

        parts_upserted = 0
        files_upserted = 0

        with self.session_connection(sid) as h:
            h.execute(
                """
                INSERT INTO bundle_maps (
                    bundle_id, session_id, project_name, schema_version, generated_by, generated_at,
                    map_file_name, total_parts, total_project_files, total_size, total_size_bytes,
                    total_part_file_bytes, total_lines, total_chars, raw_json, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(bundle_id) DO UPDATE SET
                    project_name = excluded.project_name,
                    schema_version = excluded.schema_version,
                    generated_by = excluded.generated_by,
                    generated_at = excluded.generated_at,
                    map_file_name = COALESCE(NULLIF(excluded.map_file_name, ''), bundle_maps.map_file_name),
                    total_parts = excluded.total_parts,
                    total_project_files = excluded.total_project_files,
                    total_size = excluded.total_size,
                    total_size_bytes = excluded.total_size_bytes,
                    total_part_file_bytes = excluded.total_part_file_bytes,
                    total_lines = excluded.total_lines,
                    total_chars = excluded.total_chars,
                    raw_json = excluded.raw_json,
                    updated_at = excluded.updated_at;
                """,
                (
                    bundle_id,
                    sid,
                    project_name,
                    str(schema.get("schemaVersion") or "1.0"),
                    str(schema.get("generatedBy") or ""),
                    str(schema.get("generatedAt") or ""),
                    map_file_name or f"{project_name}_map.md",
                    int(schema.get("totalParts") or len(parts_list) or 1),
                    int(schema.get("totalProjectFiles") or 0),
                    str(schema.get("totalSize") or ""),
                    int(schema.get("totalSizeBytes") or 0),
                    int(schema.get("totalPartFileBytes") or 0),
                    int(schema.get("totalLines") or 0),
                    int(schema.get("totalChars") or 0),
                    json.dumps(schema),
                    now,
                ),
            )

            for idx_p, pt in enumerate(parts_list, start=1):
                pno = int(pt.get("partIndex") or pt.get("part_number") or idx_p)
                p_pid = str(pid_map.get(pno) or pt.get("project_id") or "")
                p_fn = str(pt.get("fileName") or pt.get("file_name") or f"{project_name}_part{pno}.md")
                p_lbl = str(pt.get("part") or f"{pno} of {int(pt.get('totalParts') or len(parts_list) or 1)}")

                h.execute(
                    """
                    INSERT INTO map_parts (
                        bundle_id, part_index, project_id, file_name, part_label, total_parts,
                        files_in_part, total_project_files, part_size, part_size_bytes,
                        part_file_bytes, part_total_lines, part_total_chars, updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(bundle_id, part_index) DO UPDATE SET
                        project_id = COALESCE(NULLIF(excluded.project_id, ''), map_parts.project_id),
                        file_name = excluded.file_name,
                        part_label = excluded.part_label,
                        total_parts = excluded.total_parts,
                        files_in_part = excluded.files_in_part,
                        total_project_files = excluded.total_project_files,
                        part_size = excluded.part_size,
                        part_size_bytes = excluded.part_size_bytes,
                        part_file_bytes = excluded.part_file_bytes,
                        part_total_lines = excluded.part_total_lines,
                        part_total_chars = excluded.part_total_chars,
                        updated_at = excluded.updated_at;
                    """,
                    (
                        bundle_id,
                        pno,
                        p_pid,
                        p_fn,
                        p_lbl,
                        int(pt.get("totalParts") or schema.get("totalParts") or len(parts_list) or 1),
                        int(pt.get("filesInPart") or pt.get("files_in_part") or 0),
                        int(pt.get("totalProjectFiles") or schema.get("totalProjectFiles") or 0),
                        str(pt.get("partSize") or ""),
                        int(pt.get("partSizeBytes") or pt.get("part_size_bytes") or 0),
                        int(pt.get("partFileBytes") or pt.get("part_file_bytes") or 0),
                        int(pt.get("partTotalLines") or pt.get("declared_lines") or 0),
                        int(pt.get("partTotalChars") or pt.get("declared_chars") or 0),
                        now,
                    ),
                )
                parts_upserted += 1

                p_dyn_tables = self.ensure_project_tables(p_pid, session_id=sid, handle=h) if p_pid else {}
                p_mf_tbl = p_dyn_tables.get("map_files", "")

                # Flatten directoryStructure[].files[]
                seq_num = 0
                for dgrp in (pt.get("directoryStructure") or []):
                    if not isinstance(dgrp, dict):
                        continue
                    dir_path = str(dgrp.get("path") or "").strip().replace("\\", "/")
                    for f_item in (dgrp.get("files") or []):
                        if not isinstance(f_item, dict):
                            continue
                        seq_num += 1
                        csi = f_item.get("code_scan_index") if isinstance(f_item.get("code_scan_index"), dict) else {}
                        fnum = int(csi.get("#") or f_item.get("file_number") or seq_num)
                        fname = str(f_item.get("name") or f_item.get("short_name") or "").strip()
                        full_path = str(csi.get("path") or f_item.get("path") or (f"{dir_path}/{fname}" if dir_path else fname)).strip()
                        norm_path = full_path.replace("\\", "/").lstrip("/")
                        if not fname and norm_path:
                            fname = norm_path.split("/")[-1]
                        f_ext = Path(fname).suffix.lower() if fname else ""
                        f_start = int(f_item.get("startLine") or f_item.get("start_line") or 0)
                        f_end = int(f_item.get("endLine") or f_item.get("end_line") or 0)
                        f_lines = int(csi.get("lines") or f_item.get("lines") or 0)
                        f_bytes = int(csi.get("bytes") or f_item.get("size") or f_item.get("bytes") or 0)
                        f_chars = int(csi.get("chars") or f_item.get("chars") or 0)
                        f_type = str(csi.get("type") or f_item.get("type") or f_ext)
                        h.execute(
                            """
                            INSERT INTO map_files (
                                bundle_id, part_index, file_number, project_id, dir_path, name,
                                full_path, normalized_path, start_line, end_line, expected_lines,
                                expected_bytes, expected_chars, file_type, updated_at
                            )
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                            ON CONFLICT(bundle_id, part_index, file_number) DO UPDATE SET
                                project_id = COALESCE(NULLIF(excluded.project_id, ''), map_files.project_id),
                                dir_path = excluded.dir_path,
                                name = excluded.name,
                                full_path = excluded.full_path,
                                normalized_path = excluded.normalized_path,
                                start_line = excluded.start_line,
                                end_line = excluded.end_line,
                                expected_lines = excluded.expected_lines,
                                expected_bytes = excluded.expected_bytes,
                                expected_chars = excluded.expected_chars,
                                file_type = excluded.file_type,
                                updated_at = excluded.updated_at;
                            """,
                            (
                                bundle_id,
                                pno,
                                fnum,
                                p_pid,
                                dir_path,
                                fname,
                                full_path,
                                norm_path,
                                f_start,
                                f_end,
                                f_lines,
                                f_bytes,
                                f_chars,
                                f_type,
                                now,
                            ),
                        )
                        if p_mf_tbl:
                            h.execute(
                                f"""
                                INSERT INTO {p_mf_tbl} (
                                    file_number, bundle_id, part_index, dir_path, name,
                                    full_path, normalized_path, start_line, end_line, expected_lines,
                                    expected_bytes, expected_chars, file_type, updated_at
                                )
                                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                                ON CONFLICT(file_number) DO UPDATE SET
                                    bundle_id = excluded.bundle_id,
                                    part_index = excluded.part_index,
                                    dir_path = excluded.dir_path,
                                    name = excluded.name,
                                    full_path = excluded.full_path,
                                    normalized_path = excluded.normalized_path,
                                    start_line = excluded.start_line,
                                    end_line = excluded.end_line,
                                    expected_lines = excluded.expected_lines,
                                    expected_bytes = excluded.expected_bytes,
                                    expected_chars = excluded.expected_chars,
                                    file_type = excluded.file_type,
                                    updated_at = excluded.updated_at;
                                """,
                                (
                                    fnum,
                                    bundle_id,
                                    pno,
                                    dir_path,
                                    fname,
                                    full_path,
                                    norm_path,
                                    f_start,
                                    f_end,
                                    f_lines,
                                    f_bytes,
                                    f_chars,
                                    f_type,
                                    now,
                                ),
                            )
                        files_upserted += 1

            h.commit()

        return {
            "session_id": sid,
            "bundle_id": bundle_id,
            "project_name": project_name,
            "parts_upserted": parts_upserted,
            "files_upserted": files_upserted,
        }

    def bind_project_to_map_part(
        self,
        bundle_id: str,
        part_index: int,
        project_id: str,
        *,
        session_id: Optional[str] = None,
    ) -> None:
        if not bundle_id or part_index <= 0 or not project_id:
            return
        sid = sanitize_session_id(session_id or get_current_session_id())
        now = datetime.now().isoformat()
        with self.session_connection(sid) as h:
            h.execute(
                "UPDATE map_parts SET project_id = ?, updated_at = ? WHERE bundle_id = ? AND part_index = ?;",
                (project_id, now, bundle_id, int(part_index)),
            )
            h.execute(
                "UPDATE map_files SET project_id = ?, updated_at = ? WHERE bundle_id = ? AND part_index = ?;",
                (project_id, now, bundle_id, int(part_index)),
            )
            dyn = self.ensure_project_tables(project_id, session_id=sid, handle=h)
            p_mf_tbl = dyn.get("map_files", "")
            if p_mf_tbl:
                part_files = h.fetchall(
                    "SELECT * FROM map_files WHERE bundle_id = ? AND part_index = ? ORDER BY file_number ASC;",
                    (bundle_id, int(part_index)),
                )
                for mf in part_files:
                    h.execute(
                        f"""
                        INSERT INTO {p_mf_tbl} (
                            file_number, bundle_id, part_index, dir_path, name,
                            full_path, normalized_path, start_line, end_line, expected_lines,
                            expected_bytes, expected_chars, file_type, swarm_status,
                            ocr_start_line, ocr_end_line, ocr_lines, ocr_bytes, ocr_chars, ocr_path,
                            markers_paired, sandbox_path, sandbox_exists, sandbox_lines, sandbox_bytes,
                            sandbox_chars, sandbox_sha256, map_accurate, attributes_compared,
                            attributes_matched, attributes_mismatched, accuracy_pct,
                            attribute_comparison_json, source_frame_ids_json, mismatch_reasons_json, updated_at
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        ON CONFLICT(file_number) DO UPDATE SET
                            bundle_id = excluded.bundle_id,
                            part_index = excluded.part_index,
                            dir_path = excluded.dir_path,
                            name = excluded.name,
                            full_path = excluded.full_path,
                            normalized_path = excluded.normalized_path,
                            start_line = excluded.start_line,
                            end_line = excluded.end_line,
                            expected_lines = excluded.expected_lines,
                            expected_bytes = excluded.expected_bytes,
                            expected_chars = excluded.expected_chars,
                            file_type = excluded.file_type,
                            updated_at = excluded.updated_at;
                        """,
                        (
                            int(mf["file_number"]),
                            bundle_id,
                            int(part_index),
                            mf.get("dir_path") or "",
                            mf.get("name") or "",
                            mf.get("full_path") or "",
                            mf.get("normalized_path") or "",
                            int(mf.get("start_line") or 0),
                            int(mf.get("end_line") or 0),
                            int(mf.get("expected_lines") or 0),
                            int(mf.get("expected_bytes") or 0),
                            int(mf.get("expected_chars") or 0),
                            mf.get("file_type") or "",
                            mf.get("swarm_status") or "pending",
                            int(mf.get("ocr_start_line") or 0),
                            int(mf.get("ocr_end_line") or 0),
                            int(mf.get("ocr_lines") or 0),
                            int(mf.get("ocr_bytes") or 0),
                            int(mf.get("ocr_chars") or 0),
                            mf.get("ocr_path") or "",
                            int(mf.get("markers_paired") or 0),
                            mf.get("sandbox_path") or "",
                            int(mf.get("sandbox_exists") or 0),
                            int(mf.get("sandbox_lines") or 0),
                            int(mf.get("sandbox_bytes") or 0),
                            int(mf.get("sandbox_chars") or 0),
                            mf.get("sandbox_sha256") or "",
                            int(mf.get("map_accurate") or 0),
                            int(mf.get("attributes_compared") or 0),
                            int(mf.get("attributes_matched") or 0),
                            int(mf.get("attributes_mismatched") or 0),
                            float(mf.get("accuracy_pct") or 0.0),
                            mf.get("attribute_comparison_json") or "{}",
                            mf.get("source_frame_ids_json") or "[]",
                            mf.get("mismatch_reasons_json") or "[]",
                            now,
                        ),
                    )
            h.commit()

    def get_bundle_map_record(
        self,
        bundle_id: str,
        *,
        session_id: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        sid = sanitize_session_id(session_id or get_current_session_id())
        with self.session_connection(sid) as h:
            row = h.fetchone("SELECT * FROM bundle_maps WHERE bundle_id = ?;", (bundle_id,))
            if not row:
                return None
            row["raw_schema"] = _safe_json_loads(row.pop("raw_json", "{}"), {})
            row["ocr_comparison"] = _safe_json_loads(row.pop("ocr_comparison_json", "{}"), {})
            parts = h.fetchall(
                "SELECT * FROM map_parts WHERE bundle_id = ? ORDER BY part_index ASC;",
                (bundle_id,),
            )
            for p in parts:
                p["discrepancies"] = _safe_json_loads(p.pop("discrepancies_json", "[]"), [])
                p["attribute_comparison"] = _safe_json_loads(p.pop("attribute_comparison_json", "{}"), {})
            row["parts"] = parts
            return row

    def get_map_part_by_project(
        self,
        project_id: str,
        *,
        bundle_id: str = "",
        part_index: int = 0,
        session_id: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        sid = sanitize_session_id(session_id or get_current_session_id())
        with self.session_connection(sid) as h:
            row = None
            if project_id:
                row = h.fetchone("SELECT * FROM map_parts WHERE project_id = ?;", (project_id,))
            if row is None and bundle_id and part_index > 0:
                row = h.fetchone(
                    "SELECT * FROM map_parts WHERE bundle_id = ? AND part_index = ?;",
                    (bundle_id, int(part_index)),
                )
            if not row:
                return None
            row["discrepancies"] = _safe_json_loads(row.pop("discrepancies_json", "[]"), [])
            row["attribute_comparison"] = _safe_json_loads(row.pop("attribute_comparison_json", "{}"), {})
            return row

    def get_map_files_for_part(
        self,
        *,
        project_id: str = "",
        bundle_id: str = "",
        part_index: int = 0,
        session_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        sid = sanitize_session_id(session_id or get_current_session_id())
        with self.session_connection(sid) as h:
            rows: List[Dict[str, Any]] = []
            if project_id:
                rows = h.fetchall(
                    "SELECT * FROM map_files WHERE project_id = ? ORDER BY file_number ASC;",
                    (project_id,),
                )
            if not rows and bundle_id and part_index > 0:
                rows = h.fetchall(
                    "SELECT * FROM map_files WHERE bundle_id = ? AND part_index = ? ORDER BY file_number ASC;",
                    (bundle_id, int(part_index)),
                )
            for r in rows:
                r["attribute_comparison"] = _safe_json_loads(r.pop("attribute_comparison_json", "{}"), {})
                r["source_frame_ids"] = _safe_json_loads(r.pop("source_frame_ids_json", "[]"), [])
                r["mismatch_reasons"] = _safe_json_loads(r.pop("mismatch_reasons_json", "[]"), [])
            return rows

    def update_map_file_verification(
        self,
        bundle_id: str,
        part_index: int,
        file_number: int,
        update: Dict[str, Any],
        *,
        session_id: Optional[str] = None,
    ) -> None:
        sid = sanitize_session_id(session_id or get_current_session_id())
        now = datetime.now().isoformat()
        with self.session_connection(sid) as h:
            h.execute(
                """
                UPDATE map_files
                SET project_id = COALESCE(NULLIF(?, ''), project_id),
                    swarm_status = ?,
                    ocr_start_line = ?,
                    ocr_end_line = ?,
                    ocr_lines = ?,
                    ocr_bytes = ?,
                    ocr_chars = ?,
                    ocr_path = ?,
                    markers_paired = ?,
                    sandbox_path = ?,
                    sandbox_exists = ?,
                    sandbox_lines = ?,
                    sandbox_bytes = ?,
                    sandbox_chars = ?,
                    sandbox_sha256 = ?,
                    map_accurate = ?,
                    attributes_compared = ?,
                    attributes_matched = ?,
                    attributes_mismatched = ?,
                    accuracy_pct = ?,
                    attribute_comparison_json = ?,
                    source_frame_ids_json = ?,
                    mismatch_reasons_json = ?,
                    updated_at = ?
                WHERE bundle_id = ? AND part_index = ? AND file_number = ?;
                """,
                (
                    str(update.get("project_id") or ""),
                    str(update.get("swarm_status") or "verified"),
                    int(update.get("ocr_start_line") or 0),
                    int(update.get("ocr_end_line") or 0),
                    int(update.get("ocr_lines") or 0),
                    int(update.get("ocr_bytes") or 0),
                    int(update.get("ocr_chars") or 0),
                    str(update.get("ocr_path") or ""),
                    1 if update.get("markers_paired") else 0,
                    str(update.get("sandbox_path") or ""),
                    1 if update.get("sandbox_exists") else 0,
                    int(update.get("sandbox_lines") or 0),
                    int(update.get("sandbox_bytes") or 0),
                    int(update.get("sandbox_chars") or 0),
                    str(update.get("sandbox_sha256") or ""),
                    1 if update.get("map_accurate") else 0,
                    int(update.get("attributes_compared") or 0),
                    int(update.get("attributes_matched") or 0),
                    int(update.get("attributes_mismatched") or 0),
                    float(update.get("accuracy_pct") or 0.0),
                    json.dumps(update.get("attribute_comparison") or {}),
                    json.dumps(update.get("source_frame_ids") or []),
                    json.dumps(update.get("mismatch_reasons") or []),
                    now,
                    bundle_id,
                    int(part_index),
                    int(file_number),
                ),
            )
            target_pid = str(update.get("project_id") or "").strip()
            if not target_pid:
                row_pid = h.fetchone(
                    "SELECT project_id FROM map_files WHERE bundle_id = ? AND part_index = ? AND file_number = ?;",
                    (bundle_id, int(part_index), int(file_number)),
                )
                target_pid = str((row_pid or {}).get("project_id") or "").strip()
            if target_pid:
                dyn = self.ensure_project_tables(target_pid, session_id=sid, handle=h)
                p_mf_tbl = dyn.get("map_files", "")
                if p_mf_tbl:
                    h.execute(
                        f"""
                        UPDATE {p_mf_tbl}
                        SET swarm_status = ?,
                            ocr_start_line = ?,
                            ocr_end_line = ?,
                            ocr_lines = ?,
                            ocr_bytes = ?,
                            ocr_chars = ?,
                            ocr_path = ?,
                            markers_paired = ?,
                            sandbox_path = ?,
                            sandbox_exists = ?,
                            sandbox_lines = ?,
                            sandbox_bytes = ?,
                            sandbox_chars = ?,
                            sandbox_sha256 = ?,
                            map_accurate = ?,
                            attributes_compared = ?,
                            attributes_matched = ?,
                            attributes_mismatched = ?,
                            accuracy_pct = ?,
                            attribute_comparison_json = ?,
                            source_frame_ids_json = ?,
                            mismatch_reasons_json = ?,
                            updated_at = ?
                        WHERE file_number = ?;
                        """,
                        (
                            str(update.get("swarm_status") or "verified"),
                            int(update.get("ocr_start_line") or 0),
                            int(update.get("ocr_end_line") or 0),
                            int(update.get("ocr_lines") or 0),
                            int(update.get("ocr_bytes") or 0),
                            int(update.get("ocr_chars") or 0),
                            str(update.get("ocr_path") or ""),
                            1 if update.get("markers_paired") else 0,
                            str(update.get("sandbox_path") or ""),
                            1 if update.get("sandbox_exists") else 0,
                            int(update.get("sandbox_lines") or 0),
                            int(update.get("sandbox_bytes") or 0),
                            int(update.get("sandbox_chars") or 0),
                            str(update.get("sandbox_sha256") or ""),
                            1 if update.get("map_accurate") else 0,
                            int(update.get("attributes_compared") or 0),
                            int(update.get("attributes_matched") or 0),
                            int(update.get("attributes_mismatched") or 0),
                            float(update.get("accuracy_pct") or 0.0),
                            json.dumps(update.get("attribute_comparison") or {}),
                            json.dumps(update.get("source_frame_ids") or []),
                            json.dumps(update.get("mismatch_reasons") or []),
                            now,
                            int(file_number),
                        ),
                    )
            h.commit()

    def update_map_part_and_bundle_accuracy(
        self,
        bundle_id: str,
        part_index: int,
        part_accuracy: Dict[str, Any],
        bundle_accuracy: Optional[Dict[str, Any]] = None,
        *,
        session_id: Optional[str] = None,
    ) -> None:
        sid = sanitize_session_id(session_id or get_current_session_id())
        now = datetime.now().isoformat()
        with self.session_connection(sid) as h:
            h.execute(
                """
                UPDATE map_parts
                SET ocr_lines_actual = ?,
                    ocr_bytes_actual = ?,
                    ocr_chars_actual = ?,
                    ocr_files_actual = ?,
                    sandbox_files_recreated = ?,
                    sandbox_files_matched = ?,
                    map_accuracy_status = ?,
                    accuracy_pct = ?,
                    discrepancies_json = ?,
                    attribute_comparison_json = ?,
                    updated_at = ?
                WHERE bundle_id = ? AND part_index = ?;
                """,
                (
                    int(part_accuracy.get("ocr_lines_actual") or 0),
                    int(part_accuracy.get("ocr_bytes_actual") or 0),
                    int(part_accuracy.get("ocr_chars_actual") or 0),
                    int(part_accuracy.get("ocr_files_actual") or 0),
                    int(part_accuracy.get("sandbox_files_recreated") or 0),
                    int(part_accuracy.get("sandbox_files_matched") or 0),
                    str(part_accuracy.get("map_accuracy_status") or "pending"),
                    float(part_accuracy.get("accuracy_pct") or 0.0),
                    json.dumps(part_accuracy.get("discrepancies") or []),
                    json.dumps(part_accuracy.get("attribute_comparison") or {}),
                    now,
                    bundle_id,
                    int(part_index),
                ),
            )
            if isinstance(bundle_accuracy, dict):
                h.execute(
                    """
                    UPDATE bundle_maps
                    SET map_accuracy_status = ?,
                        map_accuracy_pct = ?,
                        ocr_comparison_json = ?,
                        updated_at = ?
                    WHERE bundle_id = ?;
                    """,
                    (
                        str(bundle_accuracy.get("map_accuracy_status") or "pending"),
                        float(bundle_accuracy.get("accuracy_pct") or 0.0),
                        json.dumps(bundle_accuracy),
                        now,
                        bundle_id,
                    ),
                )
            h.commit()

    def record_file_verification_run(
        self,
        run_payload: Dict[str, Any],
        *,
        session_id: Optional[str] = None,
    ) -> None:
        sid = sanitize_session_id(session_id or get_current_session_id())
        now = datetime.now().isoformat()
        with self.session_connection(sid) as h:
            h.execute(
                """
                INSERT INTO file_verification_runs (
                    run_id, session_id, project_id, bundle_id, part_index, file_number, file_path,
                    status, ocr_agent_json, sandbox_agent_json, attribute_compare_json,
                    map_accuracy_json, duration_ms, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(run_id) DO UPDATE SET
                    status = excluded.status,
                    ocr_agent_json = excluded.ocr_agent_json,
                    sandbox_agent_json = excluded.sandbox_agent_json,
                    attribute_compare_json = excluded.attribute_compare_json,
                    map_accuracy_json = excluded.map_accuracy_json,
                    duration_ms = excluded.duration_ms;
                """,
                (
                    str(run_payload.get("run_id") or f"run_{int(time.time()*1000)}"),
                    sid,
                    str(run_payload.get("project_id") or ""),
                    str(run_payload.get("bundle_id") or ""),
                    int(run_payload.get("part_index") or 0),
                    int(run_payload.get("file_number") or 0),
                    str(run_payload.get("file_path") or ""),
                    str(run_payload.get("status") or "completed"),
                    json.dumps(run_payload.get("ocr_agent") or {}),
                    json.dumps(run_payload.get("sandbox_agent") or {}),
                    json.dumps(run_payload.get("attribute_compare") or {}),
                    json.dumps(run_payload.get("map_accuracy") or {}),
                    int(run_payload.get("duration_ms") or 0),
                    str(run_payload.get("created_at") or now),
                ),
            )
            run_pid = str(run_payload.get("project_id") or "").strip()
            if run_pid:
                dyn = self.ensure_project_tables(run_pid, session_id=sid, handle=h)
                p_vr_tbl = dyn.get("verification_runs", "")
                if p_vr_tbl:
                    h.execute(
                        f"""
                        INSERT INTO {p_vr_tbl} (
                            run_id, bundle_id, part_index, file_number, file_path,
                            status, ocr_agent_json, sandbox_agent_json, attribute_compare_json,
                            map_accuracy_json, duration_ms, created_at
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        ON CONFLICT(run_id) DO UPDATE SET
                            status = excluded.status,
                            ocr_agent_json = excluded.ocr_agent_json,
                            sandbox_agent_json = excluded.sandbox_agent_json,
                            attribute_compare_json = excluded.attribute_compare_json,
                            map_accuracy_json = excluded.map_accuracy_json,
                            duration_ms = excluded.duration_ms;
                        """,
                        (
                            str(run_payload.get("run_id") or f"run_{int(time.time()*1000)}"),
                            str(run_payload.get("bundle_id") or ""),
                            int(run_payload.get("part_index") or 0),
                            int(run_payload.get("file_number") or 0),
                            str(run_payload.get("file_path") or ""),
                            str(run_payload.get("status") or "completed"),
                            json.dumps(run_payload.get("ocr_agent") or {}),
                            json.dumps(run_payload.get("sandbox_agent") or {}),
                            json.dumps(run_payload.get("attribute_compare") or {}),
                            json.dumps(run_payload.get("map_accuracy") or {}),
                            int(run_payload.get("duration_ms") or 0),
                            str(run_payload.get("created_at") or now),
                        ),
                    )
            h.commit()

    def save_reproduced_markdown(
        self,
        project_id: str,
        *,
        bundle_id: str = "",
        part_index: int = 0,
        file_name: str = "",
        markdown_text: str = "",
        map_accurate: bool = False,
        accuracy_pct: float = 0.0,
        comparison: Optional[Dict[str, Any]] = None,
        session_id: Optional[str] = None,
    ) -> None:
        if not project_id:
            return
        sid = sanitize_session_id(session_id or get_current_session_id())
        now = datetime.now().isoformat()
        md_lines = markdown_text.splitlines() if markdown_text else []
        md_bytes = len(markdown_text.encode("utf-8")) if markdown_text else 0
        with self.session_connection(sid) as h:
            h.execute(
                """
                INSERT INTO session_reproduced_markdown (
                    project_id, session_id, bundle_id, part_index, file_name, markdown_text,
                    line_count, byte_count, char_count, map_accurate, accuracy_pct, comparison_json, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(project_id) DO UPDATE SET
                    bundle_id = excluded.bundle_id,
                    part_index = excluded.part_index,
                    file_name = excluded.file_name,
                    markdown_text = excluded.markdown_text,
                    line_count = excluded.line_count,
                    byte_count = excluded.byte_count,
                    char_count = excluded.char_count,
                    map_accurate = excluded.map_accurate,
                    accuracy_pct = excluded.accuracy_pct,
                    comparison_json = excluded.comparison_json,
                    updated_at = excluded.updated_at;
                """,
                (
                    project_id,
                    sid,
                    bundle_id,
                    int(part_index),
                    file_name,
                    markdown_text,
                    len(md_lines),
                    md_bytes,
                    len(markdown_text),
                    1 if map_accurate else 0,
                    float(accuracy_pct),
                    json.dumps(comparison or {}),
                    now,
                ),
            )
            dyn = self.ensure_project_tables(project_id, session_id=sid, handle=h)
            p_rm_tbl = dyn.get("reproduced_md", "")
            if p_rm_tbl:
                h.execute(
                    f"""
                    INSERT INTO {p_rm_tbl} (
                        part_index, bundle_id, file_name, markdown_text,
                        line_count, byte_count, char_count, map_accurate, accuracy_pct, comparison_json, updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(part_index) DO UPDATE SET
                        bundle_id = excluded.bundle_id,
                        file_name = excluded.file_name,
                        markdown_text = excluded.markdown_text,
                        line_count = excluded.line_count,
                        byte_count = excluded.byte_count,
                        char_count = excluded.char_count,
                        map_accurate = excluded.map_accurate,
                        accuracy_pct = excluded.accuracy_pct,
                        comparison_json = excluded.comparison_json,
                        updated_at = excluded.updated_at;
                    """,
                    (
                        int(part_index),
                        bundle_id,
                        file_name,
                        markdown_text,
                        len(md_lines),
                        md_bytes,
                        len(markdown_text),
                        1 if map_accurate else 0,
                        float(accuracy_pct),
                        json.dumps(comparison or {}),
                        now,
                    ),
                )
            h.commit()

    # ── Dual Image Storage: Thumbnails + High-Resolution PNGs (`frame_images`) ──

    def upsert_frame_image_blobs(
        self,
        frame_id: str,
        *,
        highres_bytes: bytes,
        thumbnail_bytes: bytes,
        project_id: str = "",
        bundle_id: str = "",
        is_map_frame: bool = False,
        page_index: int = 0,
        top_line: int = 0,
        bottom_line: int = 0,
        filename: str = "",
        highres_mime: str = "image/png",
        highres_width: int = 0,
        highres_height: int = 0,
        thumbnail_mime: str = "image/webp",
        thumb_width: int = 0,
        thumb_height: int = 0,
        content_sha256: str = "",
        created_at: Optional[str] = None,
        session_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        sid = sanitize_session_id(session_id or get_current_session_id())
        now = datetime.now().isoformat()
        sha = content_sha256 or (hashlib.sha256(highres_bytes).hexdigest() if highres_bytes else "")
        with self.session_connection(sid) as h:
            h.execute(
                """
                INSERT INTO frame_images (
                    frame_id, session_id, project_id, bundle_id, is_map_frame, page_index,
                    top_line, bottom_line, filename, highres_mime, highres_bytes, highres_size,
                    highres_width, highres_height, thumbnail_mime, thumbnail_bytes, thumbnail_size,
                    thumb_width, thumb_height, content_sha256, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(frame_id) DO UPDATE SET
                    project_id = COALESCE(NULLIF(excluded.project_id, ''), frame_images.project_id),
                    bundle_id = COALESCE(NULLIF(excluded.bundle_id, ''), frame_images.bundle_id),
                    is_map_frame = excluded.is_map_frame,
                    page_index = excluded.page_index,
                    top_line = excluded.top_line,
                    bottom_line = excluded.bottom_line,
                    filename = excluded.filename,
                    highres_mime = excluded.highres_mime,
                    highres_bytes = excluded.highres_bytes,
                    highres_size = excluded.highres_size,
                    highres_width = excluded.highres_width,
                    highres_height = excluded.highres_height,
                    thumbnail_mime = excluded.thumbnail_mime,
                    thumbnail_bytes = excluded.thumbnail_bytes,
                    thumbnail_size = excluded.thumbnail_size,
                    thumb_width = excluded.thumb_width,
                    thumb_height = excluded.thumb_height,
                    content_sha256 = excluded.content_sha256,
                    updated_at = excluded.updated_at;
                """,
                (
                    frame_id,
                    sid,
                    project_id or "",
                    bundle_id or "",
                    1 if is_map_frame else 0,
                    int(page_index or 0),
                    int(top_line or 0),
                    int(bottom_line or 0),
                    filename or f"{frame_id}.png",
                    highres_mime,
                    bytes(highres_bytes),
                    len(highres_bytes),
                    int(highres_width or 0),
                    int(highres_height or 0),
                    thumbnail_mime,
                    bytes(thumbnail_bytes),
                    len(thumbnail_bytes),
                    int(thumb_width or 0),
                    int(thumb_height or 0),
                    sha,
                    created_at or now,
                    now,
                ),
            )
            if project_id:
                dyn = self.ensure_project_tables(project_id, session_id=sid, handle=h)
                p_fi_tbl = dyn.get("frame_images", "")
                if p_fi_tbl:
                    # Avoid double-storing full-res PNG blobs inside SQLite (which bloated session DBs >1.5GB):
                    # `frame_images` holds the authoritative `highres_bytes`; per-project dynamic index table
                    # keeps the lightweight WebP thumbnail + full highres metadata (`highres_size`, dimensions, sha256).
                    h.execute(
                        f"""
                        INSERT INTO {p_fi_tbl} (
                            frame_id, bundle_id, is_map_frame, page_index,
                            top_line, bottom_line, filename, highres_mime, highres_bytes, highres_size,
                            highres_width, highres_height, thumbnail_mime, thumbnail_bytes, thumbnail_size,
                            thumb_width, thumb_height, content_sha256, created_at, updated_at
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        ON CONFLICT(frame_id) DO UPDATE SET
                            bundle_id = COALESCE(NULLIF(excluded.bundle_id, ''), {p_fi_tbl}.bundle_id),
                            is_map_frame = excluded.is_map_frame,
                            page_index = excluded.page_index,
                            top_line = excluded.top_line,
                            bottom_line = excluded.bottom_line,
                            filename = excluded.filename,
                            highres_mime = excluded.highres_mime,
                            highres_bytes = excluded.highres_bytes,
                            highres_size = excluded.highres_size,
                            highres_width = excluded.highres_width,
                            highres_height = excluded.highres_height,
                            thumbnail_mime = excluded.thumbnail_mime,
                            thumbnail_bytes = excluded.thumbnail_bytes,
                            thumbnail_size = excluded.thumbnail_size,
                            thumb_width = excluded.thumb_width,
                            thumb_height = excluded.thumb_height,
                            content_sha256 = excluded.content_sha256,
                            updated_at = excluded.updated_at;
                        """,
                        (
                            frame_id,
                            bundle_id or "",
                            1 if is_map_frame else 0,
                            int(page_index or 0),
                            int(top_line or 0),
                            int(bottom_line or 0),
                            filename or f"{frame_id}.png",
                            highres_mime,
                            b"",
                            len(highres_bytes),
                            int(highres_width or 0),
                            int(highres_height or 0),
                            thumbnail_mime,
                            bytes(thumbnail_bytes),
                            len(thumbnail_bytes),
                            int(thumb_width or 0),
                            int(thumb_height or 0),
                            sha,
                            created_at or now,
                            now,
                        ),
                    )
            h.commit()
        return {
            "frame_id": frame_id,
            "session_id": sid,
            "highres_size": len(highres_bytes),
            "thumbnail_size": len(thumbnail_bytes),
            "content_sha256": sha,
        }

    def get_frame_image_blob(
        self,
        frame_id: str,
        *,
        variant: str = "highres",
        session_id: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """
        Fetches either `'highres'` (PNG) or `'thumbnail'` (WebP) bytes from the session's
        dynamic database (`frame_images` table).
        """
        clean_id = frame_id[:-4] if frame_id.lower().endswith(".png") else frame_id
        sid = sanitize_session_id(session_id or get_current_session_id())
        cols = (
            "frame_id, highres_mime AS mime, highres_bytes AS data, highres_size AS size, "
            "highres_width AS width, highres_height AS height, content_sha256, updated_at"
            if variant == "highres"
            else "frame_id, thumbnail_mime AS mime, thumbnail_bytes AS data, thumbnail_size AS size, "
            "thumb_width AS width, thumb_height AS height, content_sha256, updated_at"
        )
        # Try requested session DB first, then default session DB, then any other existing session DB
        # so map/part captures remain viewable across Stage/session switches.
        candidate_sids: List[str] = []
        seen_sids: set[str] = set()
        for csid in [sid, DEFAULT_SESSION_ID] + list(self._discover_existing_session_ids()):
            norm_s = sanitize_session_id(csid)
            if norm_s and norm_s not in seen_sids:
                seen_sids.add(norm_s)
                candidate_sids.append(norm_s)
        for csid in candidate_sids:
            if not self._session_db_exists(csid):
                continue
            try:
                with self.session_connection(csid) as h:
                    row = h.fetchone(
                        f"SELECT {cols} FROM frame_images WHERE frame_id = ? OR frame_id = ?;",
                        (frame_id, clean_id),
                    )
                    if row and row.get("data"):
                        row["data"] = bytes(row["data"])
                        row["session_id"] = csid
                        return row
            except Exception:
                continue
        return None

    def list_map_frames_for_bundle(
        self,
        bundle_id: str,
        bundle_name: str = "",
        map_file_name: str = "",
        *,
        session_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Lists lightweight metadata for captured `_map.md` frames stored in session DB
        `frame_images` (`is_map_frame = 1`). Never loads BLOB bytes (`highres_bytes` /
        `thumbnail_bytes`), keeping reads fast across all session DBs.
        """
        import urllib.parse

        def _slug(val: str) -> str:
            s = re.sub(r"\.(?:md|markdown|txt)$", "", str(val or "").strip(), flags=re.IGNORECASE)
            s = re.sub(r"^bundle[_\-\s]+", "", s, flags=re.IGNORECASE)
            s = re.sub(r"[_\-\s]+map$", "", s, flags=re.IGNORECASE)
            return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")

        bid_low = str(bundle_id or "").strip().lower()
        cand_bids = {bid_low} if bid_low else set()
        cand_prefixes: List[str] = []
        seen_pfx: set[str] = set()
        for raw in (bundle_id, bundle_name, map_file_name):
            sl = _slug(raw)
            if sl:
                cand_bids.add(f"bundle_{sl}")
                for pfx in (f"p0_map_{sl}_map_md_pg%", f"p0_map_{sl}_pg%"):
                    if pfx not in seen_pfx:
                        seen_pfx.add(pfx)
                        cand_prefixes.append(pfx)
        if not cand_bids and not cand_prefixes:
            return []

        sid = sanitize_session_id(session_id or get_current_session_id())
        candidate_sids: List[str] = []
        seen_sids: set[str] = set()
        for csid in [sid, DEFAULT_SESSION_ID] + list(self._discover_existing_session_ids()):
            norm_s = sanitize_session_id(csid)
            if norm_s and norm_s not in seen_sids:
                seen_sids.add(norm_s)
                candidate_sids.append(norm_s)

        clauses: List[str] = []
        params: List[Any] = []
        for cb in sorted(cand_bids):
            clauses.append("LOWER(bundle_id) = ?")
            params.append(cb)
        for pfx in cand_prefixes:
            clauses.append("LOWER(frame_id) LIKE ?")
            params.append(pfx)
        where_expr = " OR ".join(clauses)
        sql = (
            "SELECT frame_id, bundle_id, page_index, top_line, bottom_line, filename, "
            "highres_size, thumbnail_size, created_at, updated_at "
            f"FROM frame_images WHERE is_map_frame = 1 AND ({where_expr}) "
            "ORDER BY page_index ASC, frame_id ASC;"
        )

        merged_by_fid: Dict[str, Dict[str, Any]] = {}
        for csid in candidate_sids:
            if not self._session_db_exists(csid):
                continue
            try:
                with self.session_connection(csid) as h:
                    rows = h.fetchall(sql, tuple(params)) or []
            except Exception:
                continue
            for r in rows:
                fid = str(r.get("frame_id") or "").strip()
                if not fid:
                    continue
                upd = str(r.get("updated_at") or r.get("created_at") or "")
                prev = merged_by_fid.get(fid)
                if prev is not None and str(prev.get("_updated_at") or "") >= upd:
                    continue
                top_l = int(r.get("top_line") or 0)
                bot_l = int(r.get("bottom_line") or 0)
                pg_idx = int(r.get("page_index") or 0)
                fsize = int(r.get("highres_size") or r.get("thumbnail_size") or 0)
                v_tok = f"{upd}_{fsize}" if (upd or fsize) else ""
                v_amp = f"&v={urllib.parse.quote(v_tok, safe='')}" if v_tok else ""
                merged_by_fid[fid] = {
                    "page_index": pg_idx,
                    "frame_id": fid,
                    "filename": str(r.get("filename") or f"{fid}.png"),
                    "file_path": "",
                    "file_size": fsize,
                    "image_url": f"/api/frames/{fid}/image",
                    "thumbnail_url": f"/api/frames/{fid}/thumbnail?w=320&h=256&q=80&fmt=webp{v_amp}",
                    "top_line": top_l,
                    "bottom_line": bot_l,
                    "lines_count": (bot_l - top_l + 1) if (top_l > 0 and bot_l >= top_l) else 0,
                    "has_codescan_map_start": pg_idx == 1,
                    "has_codescan_map_end": False,
                    "captured_at": str(r.get("created_at") or upd),
                    "exists": True,
                    "source": "session_db",
                    "_updated_at": upd,
                }
            if merged_by_fid:
                break

        out = list(merged_by_fid.values())
        for item in out:
            item.pop("_updated_at", None)
        out.sort(key=lambda x: (int(x.get("page_index") or 0), str(x.get("frame_id") or "")))
        return out

    def count_map_frames_by_bundle(
        self,
        *,
        session_id: Optional[str] = None,
    ) -> Dict[str, Tuple[int, str]]:
        """
        Lightweight aggregate query returning `{bundle_id: (count, first_created_at)}` for all
        `is_map_frame = 1` captures across session DBs (cached 5s to keep `/api/projects/bundle-maps` fast).
        """
        now_m = time.monotonic()
        cached = getattr(self, "_db_map_counts_cache", None)
        if cached and (now_m - cached[0]) < 5.0:
            return dict(cached[1])

        sid = sanitize_session_id(session_id or get_current_session_id())
        candidate_sids: List[str] = []
        seen_sids: set[str] = set()
        for csid in [sid, DEFAULT_SESSION_ID] + list(self._discover_existing_session_ids()):
            norm_s = sanitize_session_id(csid)
            if norm_s and norm_s not in seen_sids:
                seen_sids.add(norm_s)
                candidate_sids.append(norm_s)

        counts: Dict[str, Tuple[int, str]] = {}
        for csid in candidate_sids:
            if not self._session_db_exists(csid):
                continue
            try:
                with self.session_connection(csid) as h:
                    rows = h.fetchall(
                        "SELECT bundle_id, COUNT(*) AS cnt, MIN(created_at) AS first_ts "
                        "FROM frame_images WHERE is_map_frame = 1 AND bundle_id != '' GROUP BY bundle_id;"
                    ) or []
            except Exception:
                continue
            for r in rows:
                bid_k = str(r.get("bundle_id") or "").strip()
                if not bid_k:
                    continue
                cnt = int(r.get("cnt") or 0)
                fts = str(r.get("first_ts") or "")
                prev = counts.get(bid_k)
                if prev is None or cnt > prev[0]:
                    counts[bid_k] = (cnt, fts or (prev[1] if prev else ""))

        self._db_map_counts_cache = (now_m, dict(counts))
        return counts

    def get_session_database_overview(self, session_id: Optional[str] = None) -> Dict[str, Any]:
        """Rich inspection snapshot of a session's dynamic database for UI & API review."""
        sid = sanitize_session_id(session_id or get_current_session_id())
        info = self.ensure_session_database(sid)
        with self.session_connection(sid) as h:
            proj_rows = h.fetchall("SELECT * FROM session_projects ORDER BY updated_at DESC;")
            bmap_rows = h.fetchall(
                "SELECT bundle_id, project_name, schema_version, map_file_name, total_parts, "
                "total_project_files, total_size, total_size_bytes, total_part_file_bytes, "
                "total_lines, total_chars, map_accuracy_status, map_accuracy_pct, updated_at "
                "FROM bundle_maps ORDER BY updated_at DESC;"
            )
            img_stats = h.fetchone(
                "SELECT COUNT(*) AS total_images, "
                "SUM(CASE WHEN is_map_frame = 1 THEN 1 ELSE 0 END) AS map_images, "
                "SUM(CASE WHEN is_map_frame = 0 THEN 1 ELSE 0 END) AS part_images, "
                "COALESCE(SUM(highres_size), 0) AS total_highres_bytes, "
                "COALESCE(SUM(thumbnail_size), 0) AS total_thumbnail_bytes "
                "FROM frame_images;"
            ) or {}
            file_stats = h.fetchone(
                "SELECT COUNT(*) AS total_map_files, "
                "SUM(CASE WHEN swarm_status = 'verified' THEN 1 ELSE 0 END) AS verified_files, "
                "SUM(CASE WHEN map_accurate = 1 THEN 1 ELSE 0 END) AS map_accurate_files, "
                "SUM(CASE WHEN sandbox_exists = 1 THEN 1 ELSE 0 END) AS sandbox_recreated_files "
                "FROM map_files;"
            ) or {}
            runs_cnt = (h.fetchone("SELECT COUNT(*) AS cnt FROM file_verification_runs;") or {}).get("cnt", 0)
            live_dyn_tables = self._list_live_dynamic_tables_on_handle(h, prefix=None)
            reg_tbl_rows = h.fetchall(
                "SELECT project_id, table_name, table_role FROM session_project_tables ORDER BY project_id, table_name;"
            )
            project_tables_map: Dict[str, List[str]] = {}
            live_set = set(live_dyn_tables)
            for rt in reg_tbl_rows:
                tname = str(rt.get("table_name") or "")
                if tname in live_set:
                    project_tables_map.setdefault(str(rt["project_id"]), []).append(tname)
        return {
            "session_id": sid,
            "db_backend": info["db_backend"],
            "db_name": info["db_name"],
            "db_dsn": info["db_dsn"],
            "projects_count": len(proj_rows),
            "projects": proj_rows,
            "dynamic_tables": live_dyn_tables,
            "project_tables": project_tables_map,
            "bundle_maps": bmap_rows,
            "images": {
                "total_images": int(img_stats.get("total_images") or 0),
                "map_images": int(img_stats.get("map_images") or 0),
                "part_images": int(img_stats.get("part_images") or 0),
                "total_highres_bytes": int(img_stats.get("total_highres_bytes") or 0),
                "total_thumbnail_bytes": int(img_stats.get("total_thumbnail_bytes") or 0),
            },
            "map_files_summary": {
                "total_map_files": int(file_stats.get("total_map_files") or 0),
                "verified_files": int(file_stats.get("verified_files") or 0),
                "map_accurate_files": int(file_stats.get("map_accurate_files") or 0),
                "sandbox_recreated_files": int(file_stats.get("sandbox_recreated_files") or 0),
                "verification_runs_count": int(runs_cnt or 0),
            },
        }

    def close_all(self) -> None:
        with self._lock:
            if self._pg_control_pool is not None:
                try:
                    self._pg_control_pool.close()
                except Exception:
                    pass
                self._pg_control_pool = None
            for pool in list(self._pg_session_pools.values()):
                try:
                    pool.close()
                except Exception:
                    pass
            self._pg_session_pools.clear()
            for conn in list(self._sqlite_all_conns):
                try:
                    conn.close()
                except Exception:
                    pass
            self._sqlite_all_conns.clear()
            self._sqlite_conns_by_path.clear()
            self._initialized_dbs.clear()
            self._initialized_project_tables.clear()
            self._wal_initialized_paths.clear()
            self._known_sessions.clear()
            self._control_upsert_cache.clear()
            self._resolved_path_cache.clear()
            if hasattr(self._sqlite_local, "conns"):
                self._sqlite_local.conns = {}


session_db_manager = SessionDBManager()
atexit.register(session_db_manager.close_all)
