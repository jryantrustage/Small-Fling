"""
Dual-Driver Control DB + Dynamic Per-Session Database Manager
(`server/services/session_db_manager.py`).

Architecture:
  1. **Backend Session State Control Database** (`small_fling_control` in PostgreSQL, or
     `<data_dir>/small_fling_control.db` in automatic SQLite fallback):
       - Persists `session_registry` with every session's runtime state, active project,
         device assignment, DAG/telemetry/multipart JSON checkpoints, and dynamic DB handle.
  2. **Dynamic Per-Session Database** (generated automatically on session creation):
       - PostgreSQL mode (`DATABASE_BACKEND` in `auto`/`postgres` when reachable):
         Executes `CREATE DATABASE small_fling_sess_<safe_id>` (via `psycopg.sql.Identifier`),
         opens a per-session `psycopg_pool.ConnectionPool`, and runs normalized DDL.
       - Automatic SQLite fallback (when Docker Postgres is offline or `SMALL_FLING_DB_BACKEND=sqlite`):
         Creates `<data_dir>/sessions/small_fling_sess_<safe_id>.db` with WAL mode and the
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
import hashlib
import json
import os
import re
import sqlite3
import threading
import time
from contextlib import contextmanager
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
    prefix = re.sub(r"[^a-z0-9_]+", "_", (config.POSTGRES_SESSION_DB_PREFIX or "small_fling_sess_").lower())
    if not prefix or not prefix[0].isalpha():
        prefix = f"sf_{prefix}"
    # PostgreSQL max identifier length is 63 chars
    max_slug_len = max(8, 63 - len(prefix))
    if len(slug) > max_slug_len:
        h = hashlib.sha1(slug.encode("utf-8")).hexdigest()[:8]
        slug = f"{slug[: max_slug_len - 9]}_{h}"
    return f"{prefix}{slug}"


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
        row = cur.fetchone()
        if row is None:
            return None
        return dict(row)

    def fetchall(self, query: str, params: Sequence[Any] = ()) -> List[Dict[str, Any]]:
        cur = self.execute(query, params)
        rows = cur.fetchall()
        return [dict(r) for r in rows]

    def commit(self) -> None:
        self.conn.commit()


class SessionDBManager:
    """
    Manages:
      - Control DB (`small_fling_control` in Postgres or `<data_dir>/small_fling_control.db` in SQLite)
      - Dynamic per-session databases (`CREATE DATABASE small_fling_sess_<id>` in Postgres or
        `<data_dir>/sessions/small_fling_sess_<id>.db` in SQLite).
    """

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._resolved_backend: Optional[str] = None
        self._last_pg_probe_mono: float = 0.0
        self._pg_available: Optional[bool] = None
        self._pg_control_pool: Any = None
        self._pg_session_pools: Dict[str, Any] = {}
        self._initialized_dbs: set[str] = set()
        self._sqlite_local = threading.local()
        self._sqlite_all_conns: List[sqlite3.Connection] = []
        self._known_sessions: Dict[str, Dict[str, Any]] = {}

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
        """Detect when pytest monkeypatched `db.DB_PATH` to a temp directory."""
        try:
            import db as _db
            cur_p = Path(_db.DB_PATH).resolve()
            default_p = (config.DATA_DIR / "matrix_capture.db").resolve()
            return cur_p != default_p
        except Exception:
            return False

    def resolve_backend(self, force_probe: bool = False) -> str:
        """Returns `'postgres'` or `'sqlite'` based on config and live Postgres reachability."""
        pref = (os.environ.get("SMALL_FLING_DB_BACKEND") or config.DATABASE_BACKEND or "auto").strip().lower()
        if pref == "sqlite":
            return "sqlite"
        # In isolated pytest runs that override db.DB_PATH unless explicitly forced to postgres,
        # keep tests 100% isolated inside tmp_path without touching a live Postgres instance.
        if pref == "auto" and self._is_test_db_override():
            return "sqlite"
        if not HAS_PSYCOPG:
            if pref == "postgres":
                raise RuntimeError("SMALL_FLING_DB_BACKEND=postgres requested but psycopg is not installed")
            return "sqlite"

        now = time.monotonic()
        if not force_probe and self._pg_available is not None and (now - self._last_pg_probe_mono) < 30.0:
            if self._pg_available:
                return "postgres"
            if pref == "postgres":
                raise RuntimeError(f"PostgreSQL unreachable at {config.POSTGRES_ADMIN_URL}")
            return "sqlite"

        self._last_pg_probe_mono = now
        try:
            with psycopg.connect(config.POSTGRES_ADMIN_URL, connect_timeout=2) as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT 1;")
            self._pg_available = True
            return "postgres"
        except Exception:
            # Try connecting to default `postgres` maintenance database in case control DB isn't created yet
            try:
                maint_dsn = _replace_dsn_database(config.POSTGRES_ADMIN_URL, "postgres")
                with psycopg.connect(maint_dsn, connect_timeout=2, autocommit=True) as conn:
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
                return "postgres"
            except Exception as exc:
                self._pg_available = False
                if pref == "postgres":
                    raise RuntimeError(f"PostgreSQL unreachable at {config.POSTGRES_ADMIN_URL}: {exc}") from exc
                return "sqlite"

    def _sqlite_connect(self, db_path: Path) -> sqlite3.Connection:
        db_path.parent.mkdir(parents=True, exist_ok=True)
        key = str(db_path.resolve())
        conns_map: Dict[str, sqlite3.Connection] = getattr(self._sqlite_local, "conns", None)
        if conns_map is None:
            conns_map = {}
            self._sqlite_local.conns = conns_map
        existing = conns_map.get(key)
        if existing is not None:
            try:
                existing.execute("SELECT 1;")
                return existing
            except sqlite3.Error:
                conns_map.pop(key, None)

        conn = sqlite3.connect(str(db_path), timeout=15.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA busy_timeout=15000;")
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        conns_map[key] = conn
        with self._lock:
            self._sqlite_all_conns.append(conn)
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
        return self._get_base_data_dir() / "small_fling_control.db"

    def _session_sqlite_path(self, session_id: str) -> Path:
        db_name = make_session_db_name(session_id)
        sess_dir = self._get_base_data_dir() / "sessions"
        sess_dir.mkdir(parents=True, exist_ok=True)
        return sess_dir / f"{db_name}.db"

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
            init_key = f"sqlite:control:{path.resolve()}"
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
        (PostgreSQL `CREATE DATABASE small_fling_sess_<id>` or isolated SQLite `.db` file)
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
            init_key = f"sqlite:sess:{path.resolve()}"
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
            "created_at": now,
        }
        with self._lock:
            self._known_sessions[sid] = dict(info)

        # Register in Control DB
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
        except Exception as exc:
            print(f"[SessionDBManager] control registry upsert note: {exc}")

        return info

    @contextmanager
    def session_connection(self, session_id: Optional[str] = None) -> Iterator[_DBSessionHandle]:
        sid = sanitize_session_id(session_id or get_current_session_id())
        info = self.ensure_session_database(sid)
        if info["db_backend"] == "postgres":
            db_name = info["db_name"]
            dsn = _replace_dsn_database(config.POSTGRES_ADMIN_URL, db_name)
            pool = self._get_pg_session_pool(db_name, dsn)
            with pool.connection() as conn:
                yield _DBSessionHandle(conn, is_pg=True)
        else:
            path = self._session_sqlite_path(sid)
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

    def drop_session_database(self, session_id: str) -> bool:
        """Drops the dynamic database for a terminated non-default session and removes its control row."""
        sid = sanitize_session_id(session_id)
        if sid == DEFAULT_SESSION_ID:
            return False
        db_name = make_session_db_name(sid)
        backend = self.resolve_backend()

        with self._lock:
            self._known_sessions.pop(sid, None)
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
                key = str(path.resolve())
                conns_map: Dict[str, sqlite3.Connection] = getattr(self._sqlite_local, "conns", None) or {}
                c = conns_map.pop(key, None)
                if c is not None:
                    try:
                        c.close()
                    except Exception:
                        pass
                self._initialized_dbs.discard(f"sqlite:sess:{key}")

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
            for ext in ("", "-wal", "-shm"):
                p_del = Path(f"{path}{ext}")
                try:
                    p_del.unlink(missing_ok=True)
                except Exception:
                    pass

        try:
            with self.control_connection() as ctrl:
                ctrl.execute("DELETE FROM session_registry WHERE session_id = ?;", (sid,))
                ctrl.commit()
        except Exception:
            pass
        return True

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
                    h.execute("DELETE FROM session_projects WHERE project_id = ?;", (existing["project_id"],))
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
            h.commit()

    def list_session_projects(self, session_id: Optional[str] = None) -> List[Dict[str, Any]]:
        sid = sanitize_session_id(session_id or get_current_session_id())
        with self.session_connection(sid) as h:
            return h.fetchall(
                "SELECT * FROM session_projects WHERE session_id = ? ORDER BY updated_at DESC;",
                (sid,),
            )

    def delete_session_project(self, project_id: str, *, session_id: Optional[str] = None) -> None:
        if not project_id:
            return
        sid = sanitize_session_id(session_id or get_current_session_id())
        with self.session_connection(sid) as h:
            h.execute("DELETE FROM session_projects WHERE project_id = ?;", (project_id,))
            h.execute("DELETE FROM frame_images WHERE project_id = ?;", (project_id,))
            h.execute("DELETE FROM file_verification_runs WHERE project_id = ?;", (project_id,))
            h.execute("DELETE FROM session_reproduced_markdown WHERE project_id = ?;", (project_id,))
            h.commit()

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
                                int(f_item.get("startLine") or f_item.get("start_line") or 0),
                                int(f_item.get("endLine") or f_item.get("end_line") or 0),
                                int(csi.get("lines") or f_item.get("lines") or 0),
                                int(csi.get("bytes") or f_item.get("size") or f_item.get("bytes") or 0),
                                int(csi.get("chars") or f_item.get("chars") or 0),
                                str(csi.get("type") or f_item.get("type") or f_ext),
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
        # Try requested session DB first, then default session DB fallback for cross-window review
        candidate_sids = [sid] + ([DEFAULT_SESSION_ID] if sid != DEFAULT_SESSION_ID else [])
        for csid in candidate_sids:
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
        return {
            "session_id": sid,
            "db_backend": info["db_backend"],
            "db_name": info["db_name"],
            "db_dsn": info["db_dsn"],
            "projects_count": len(proj_rows),
            "projects": proj_rows,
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
            self._initialized_dbs.clear()
            self._known_sessions.clear()
            if hasattr(self._sqlite_local, "conns"):
                self._sqlite_local.conns = {}


session_db_manager = SessionDBManager()
atexit.register(session_db_manager.close_all)
