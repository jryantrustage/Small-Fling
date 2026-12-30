"""
Platform Master Registry `_sandbox` Workspace & Safe Read-Only Ad-Hoc Query Service
(`server/services/platform_sandbox_service.py`)

Provides:
  1. `_sandbox/<platform_id>/` materialization from `platform_master_files` (+ draft `vfs_files`
     fallback for unconfirmed files so every captured file can be inspected/edited in Monaco).
  2. Path-traversal-safe read & save of individual `_sandbox` files with master-diff metadata.
  3. Defense-in-depth read-only ad-hoc SQL (`SELECT` / `WITH ... SELECT`) & structured query
     execution over the Platform Master Registry SQLite tables (`platform_projects`,
     `platform_master_files`, `platform_scan_file_audits`, `platform_map_scans`,
     `platform_map_scan_parts`, `platform_project_links`).
"""

from __future__ import annotations

import hashlib
import re
import sqlite3
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import db


_DISALLOWED_SQL_KEYWORDS_RE = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|REPLACE|ATTACH|DETACH|PRAGMA|VACUUM|REINDEX|TRIGGER|EXEC|EXECUTE|BEGIN|COMMIT|ROLLBACK|SAVEPOINT|RELEASE|ANALYZE)\b",
    re.IGNORECASE,
)

_MAX_QUERY_ROWS = 2000


def _safe_slug(platform_project_id: str) -> str:
    return re.sub(r"[^a-zA-Z0-9._-]+", "_", str(platform_project_id or "").strip()) or "unknown"


def get_platform_sandbox_root() -> Path:
    """Returns `<DB_PATH.parent>/_sandbox` (e.g., `server/storage/data/_sandbox`)."""
    return (db.DB_PATH.parent / "_sandbox").resolve()


def get_platform_sandbox_dir(platform_project_id: str) -> Path:
    """Returns `<DB_PATH.parent>/_sandbox/<platform_id>`."""
    return (get_platform_sandbox_root() / _safe_slug(platform_project_id)).resolve()


def _resolve_sandbox_file_path(platform_project_id: str, normalized_path: str) -> Tuple[Path, Path, str]:
    """
    Safely resolves `normalized_path` inside `_sandbox/<platform_id>/`.
    Raises `ValueError` on empty or path-traversal inputs.
    """
    rel = db._normalize_platform_rel_path(str(normalized_path or ""))
    if not rel:
        raise ValueError("normalized_path is required.")
    parts = [seg for seg in rel.split("/") if seg and seg != "."]
    if not parts or any(seg == ".." for seg in parts):
        raise ValueError(f"Invalid normalized_path '{normalized_path}'.")
    clean_rel = "/".join(parts)

    sandbox_dir = get_platform_sandbox_dir(platform_project_id)
    target = (sandbox_dir / clean_rel).resolve()
    try:
        target.relative_to(sandbox_dir)
    except ValueError as exc:
        raise ValueError(f"Path '{normalized_path}' escapes sandbox directory.") from exc
    return sandbox_dir, target, clean_rel


def _load_master_content_text(master_row: Optional[Dict[str, Any]]) -> Optional[str]:
    if not isinstance(master_row, dict):
        return None
    disk_p = str(master_row.get("master_disk_path") or "").strip()
    if disk_p:
        p = Path(disk_p)
        if p.is_file():
            try:
                return p.read_text(encoding="utf-8", errors="replace")
            except OSError:
                pass
    if master_row.get("content") is not None:
        return str(master_row["content"])
    return None


def _find_vfs_draft_content(platform_project_id: str, normalized_path: str) -> Optional[Tuple[str, Dict[str, Any]]]:
    """
    Fallback lookup in `vfs_files` for a mapped-but-unconfirmed file belonging to `platform_project_id`
    so the user can still inspect captured draft content in Monaco inside `_sandbox`.
    """
    target_low = normalized_path.lower()
    proj_meta = db.get_platform_project(platform_project_id) or {}
    aliases = [
        str(a).strip().lower()
        for a in [
            platform_project_id,
            proj_meta.get("slug"),
            proj_meta.get("display_name"),
            *(proj_meta.get("path_aliases") or []),
        ]
        if str(a or "").strip()
    ]
    with db.get_connection() as conn:
        rows = conn.execute(
            """
            SELECT v.project_id, v.path, v.normalized_path, v.ext, v.content, v.tag_status,
                   v.expected_lines, v.actual_lines, v.metadata_json,
                   p.bundle_id, p.bundle_name, p.name AS project_name
            FROM vfs_files v
            LEFT JOIN projects p ON p.id = v.project_id
            WHERE lower(v.normalized_path) = ?
               OR lower(v.normalized_path) LIKE ?
               OR lower(v.path) LIKE ?
            ORDER BY v.updated_at DESC
            LIMIT 25;
            """,
            (target_low, f"%/{target_low}", f"%/{target_low}"),
        ).fetchall()

    for r in rows:
        rd = dict(r)
        raw_p = str(rd.get("path") or rd.get("normalized_path") or "")
        b_name = str(rd.get("bundle_name") or rd.get("project_name") or "")
        resolved = db.resolve_platform_project_for_path(raw_p, bundle_name=b_name)
        if resolved and str(resolved.get("platform_project_id") or "") == platform_project_id:
            if str(resolved.get("normalized_path") or "").lower() == target_low:
                return str(rd.get("content") or ""), rd
        # Fallback prefix match against known aliases
        norm_raw = db._normalize_platform_rel_path(raw_p).lower()
        for al in aliases:
            if norm_raw == f"{al}/{target_low}":
                return str(rd.get("content") or ""), rd
    return None


def materialize_platform_sandbox(
    platform_project_id: str,
    *,
    force_overwrite: bool = False,
    include_vfs_drafts: bool = True,
) -> Dict[str, Any]:
    """
    Materializes the selected platform project into `<DB_PATH.parent>/_sandbox/<platform_id>/`
    and returns the complete VFS file index (both confirmed master files and mapped/draft files).
    """
    proj = db.get_platform_project(platform_project_id)
    if proj is None:
        raise ValueError(f"Platform project '{platform_project_id}' not found.")

    ppid = str(proj["platform_project_id"])
    sandbox_dir = get_platform_sandbox_dir(ppid)
    sandbox_dir.mkdir(parents=True, exist_ok=True)
    sandbox_rel = f"_sandbox/{_safe_slug(ppid)}"

    # Merge master rows with latest scan audit rows
    cumulative_files = db.get_platform_project_files(ppid, status="all")
    master_rows_by_path: Dict[str, Dict[str, Any]] = {}
    with db.get_connection() as conn:
        for mr in conn.execute(
            "SELECT * FROM platform_master_files WHERE platform_project_id = ?;",
            (ppid,),
        ).fetchall():
            md = dict(mr)
            np = db._normalize_platform_rel_path(str(md.get("normalized_path") or ""))
            if np:
                master_rows_by_path[np.lower()] = md

    materialized_count = 0
    draft_materialized_count = 0
    vfs_index: List[Dict[str, Any]] = []

    for fitem in cumulative_files:
        norm = db._normalize_platform_rel_path(str(fitem.get("normalized_path") or ""))
        if not norm:
            continue
        try:
            _, target_path, clean_rel = _resolve_sandbox_file_path(ppid, norm)
        except ValueError:
            continue

        mr = master_rows_by_path.get(clean_rel.lower())
        master_text = _load_master_content_text(mr)
        is_confirmed = bool(fitem.get("is_100pct_confirmed"))
        has_content = False
        source_kind = "awaiting"
        sandbox_dirty = False

        if master_text is not None:
            source_kind = "master" if is_confirmed else "unconfirmed_master"
            if force_overwrite or not target_path.is_file():
                try:
                    target_path.parent.mkdir(parents=True, exist_ok=True)
                    with open(target_path, "w", encoding="utf-8", newline="\n") as fh:
                        fh.write(master_text)
                except OSError:
                    pass
            if target_path.is_file():
                has_content = True
                materialized_count += 1
                try:
                    cur_disk = target_path.read_text(encoding="utf-8", errors="replace")
                    if cur_disk != master_text:
                        sandbox_dirty = True
                except OSError:
                    pass
        elif target_path.is_file():
            has_content = True
            source_kind = "sandbox"
            materialized_count += 1
        elif include_vfs_drafts:
            # Lazily report availability without writing hundreds of unconfirmed drafts unless already materialized
            pass

        lines_val = int(fitem.get("verified_lines") or fitem.get("scan_lines") or 0)
        bytes_val = int(fitem.get("verified_bytes") or fitem.get("scan_bytes") or 0)
        chars_val = int(fitem.get("verified_chars") or fitem.get("scan_chars") or 0)

        vfs_index.append({
            "platform_project_id": ppid,
            "normalized_path": clean_rel,
            "dir_path": str(fitem.get("dir_path") or (clean_rel.rsplit("/", 1)[0] if "/" in clean_rel else ".")),
            "file_name": str(fitem.get("file_name") or clean_rel.rsplit("/", 1)[-1]),
            "ext": str(fitem.get("ext") or Path(clean_rel).suffix.lower()),
            "lines": lines_val,
            "bytes": bytes_val,
            "chars": chars_val,
            "is_100pct_confirmed": is_confirmed,
            "last_change_status": str(fitem.get("last_change_status") or ("confirmed" if is_confirmed else "new")),
            "auto_skipped": bool(fitem.get("auto_skipped")),
            "confirmed_at": fitem.get("confirmed_at"),
            "content_sha256": str(fitem.get("content_sha256") or ""),
            "part_number": fitem.get("part_number"),
            "start_line": fitem.get("start_line"),
            "end_line": fitem.get("end_line"),
            "has_content": has_content,
            "source_kind": source_kind,
            "sandbox_dirty": sandbox_dirty,
            "sandbox_path": str(target_path),
            "sandbox_rel_path": f"{sandbox_rel}/{clean_rel}",
        })

    vfs_index.sort(key=lambda x: x["normalized_path"].lower())

    return {
        "platform_project_id": ppid,
        "display_name": str(proj.get("display_name") or ppid),
        "sandbox_dir": str(sandbox_dir),
        "sandbox_rel": sandbox_rel,
        "materialized_count": materialized_count,
        "draft_materialized_count": draft_materialized_count,
        "total_files": len(vfs_index),
        "confirmed_count": sum(1 for x in vfs_index if x["is_100pct_confirmed"]),
        "files": vfs_index,
    }


def read_platform_sandbox_file(
    platform_project_id: str,
    normalized_path: str,
    *,
    reset_from_master: bool = False,
) -> Dict[str, Any]:
    """
    Reads a file for Monaco inside `_sandbox/<platform_id>/<normalized_path>`.
    Resolution order:
      1. Existing `_sandbox` file (unless `reset_from_master=True`).
      2. `platform_master_files` / `master_repo/` (materialized automatically into `_sandbox`).
      3. Captured draft copy in `vfs_files` (materialized into `_sandbox` with `source="vfs_draft"`).
      4. Missing (`has_content=False`) if the file is mapped in `_map.md` but never captured yet.
    """
    proj = db.get_platform_project(platform_project_id)
    if proj is None:
        raise ValueError(f"Platform project '{platform_project_id}' not found.")
    ppid = str(proj["platform_project_id"])
    _, target_path, clean_rel = _resolve_sandbox_file_path(ppid, normalized_path)
    sandbox_rel = f"_sandbox/{_safe_slug(ppid)}"

    master_row = db.get_master_file(ppid, clean_rel)
    master_text = _load_master_content_text(master_row)
    is_confirmed = bool(
        master_row
        and (int(master_row.get("is_100pct_confirmed") or 0) == 1 or int(master_row.get("verified_100pct") or 0) == 1)
    )

    if reset_from_master and master_text is not None:
        target_path.parent.mkdir(parents=True, exist_ok=True)
        with open(target_path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(master_text)

    content: Optional[str] = None
    source = "missing"
    draft_meta: Optional[Dict[str, Any]] = None

    if target_path.is_file():
        content = target_path.read_text(encoding="utf-8", errors="replace")
        if master_text is not None:
            source = "sandbox_edited" if content != master_text else ("master" if is_confirmed else "unconfirmed_master")
        else:
            source = "sandbox"
    elif master_text is not None:
        content = master_text
        source = "master" if is_confirmed else "unconfirmed_master"
        try:
            target_path.parent.mkdir(parents=True, exist_ok=True)
            with open(target_path, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(master_text)
        except OSError:
            pass
    else:
        draft_res = _find_vfs_draft_content(ppid, clean_rel)
        if draft_res is not None:
            content, draft_meta = draft_res
            source = "vfs_draft"
            try:
                target_path.parent.mkdir(parents=True, exist_ok=True)
                with open(target_path, "w", encoding="utf-8", newline="\n") as fh:
                    fh.write(content)
            except OSError:
                pass

    has_content = content is not None
    eff_content = content or ""
    eff_master = master_text if master_text is not None else eff_content
    sha = hashlib.sha256(eff_content.encode("utf-8")).hexdigest() if has_content else ""

    return {
        "platform_project_id": ppid,
        "display_name": str(proj.get("display_name") or ppid),
        "normalized_path": clean_rel,
        "file_name": clean_rel.rsplit("/", 1)[-1],
        "dir_path": clean_rel.rsplit("/", 1)[0] if "/" in clean_rel else ".",
        "ext": Path(clean_rel).suffix.lower(),
        "sandbox_path": str(target_path),
        "sandbox_rel_path": f"{sandbox_rel}/{clean_rel}",
        "has_content": has_content,
        "source": source,
        "is_100pct_confirmed": is_confirmed,
        "has_diff": bool(master_text is not None and has_content and eff_content != master_text),
        "content": eff_content,
        "master_content": eff_master,
        "lines": len(eff_content.splitlines()) if has_content else int((master_row or {}).get("declared_lines") or 0),
        "bytes": len(eff_content.encode("utf-8")) if has_content else int((master_row or {}).get("declared_bytes") or 0),
        "chars": len(eff_content) if has_content else int((master_row or {}).get("declared_chars") or 0),
        "content_sha256": sha,
        "confirmed_at": (master_row or {}).get("confirmed_at"),
        "source_project_id": (master_row or {}).get("source_project_id") or (draft_meta or {}).get("project_id"),
    }


def save_platform_sandbox_file(
    platform_project_id: str,
    normalized_path: str,
    content: str,
    *,
    promote_to_master: bool = False,
) -> Dict[str, Any]:
    """
    Saves Monaco edits directly to `_sandbox/<platform_id>/<normalized_path>`, and optionally
    promotes the updated copy into `platform_master_files` & `master_repo/`.
    """
    proj = db.get_platform_project(platform_project_id)
    if proj is None:
        raise ValueError(f"Platform project '{platform_project_id}' not found.")
    ppid = str(proj["platform_project_id"])
    _, target_path, clean_rel = _resolve_sandbox_file_path(ppid, normalized_path)
    sandbox_rel = f"_sandbox/{_safe_slug(ppid)}"

    text = "" if content is None else str(content).replace("\r\n", "\n")
    target_path.parent.mkdir(parents=True, exist_ok=True)
    with open(target_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)

    lines_cnt = len(text.splitlines())
    bytes_cnt = len(text.encode("utf-8"))
    chars_cnt = len(text)
    sha = hashlib.sha256(text.encode("utf-8")).hexdigest()
    ext = Path(clean_rel).suffix.lower()

    promoted_record: Optional[Dict[str, Any]] = None
    if promote_to_master:
        promoted_record = db.upsert_confirmed_master_file(
            ppid,
            clean_rel,
            text,
            full_path=f"{proj.get('display_name') or ppid}/{clean_rel}",
            file_type=ext,
            declared_lines=lines_cnt,
            declared_bytes=bytes_cnt,
            declared_chars=chars_cnt,
            verified_lines=lines_cnt,
            verified_bytes=bytes_cnt,
            verified_chars=chars_cnt,
            content_sha256=sha,
            verified_100pct=True,
            is_100pct_confirmed=1,
            materialize_to_disk=True,
            confirmed_at=datetime.now().isoformat(),
        )

    master_row = db.get_master_file(ppid, clean_rel)
    master_text = _load_master_content_text(master_row)

    return {
        "saved": True,
        "promoted_to_master": bool(promoted_record is not None),
        "platform_project_id": ppid,
        "normalized_path": clean_rel,
        "sandbox_path": str(target_path),
        "sandbox_rel_path": f"{sandbox_rel}/{clean_rel}",
        "lines": lines_cnt,
        "bytes": bytes_cnt,
        "chars": chars_cnt,
        "content_sha256": sha,
        "has_diff": bool(master_text is not None and text != master_text),
        "is_100pct_confirmed": bool(
            master_row
            and (int(master_row.get("is_100pct_confirmed") or 0) == 1 or int(master_row.get("verified_100pct") or 0) == 1)
        ),
    }


def _strip_sql_comments(sql: str) -> str:
    # Remove -- line comments and /* ... */ block comments for safety inspection
    no_block = re.sub(r"/\*.*?\*/", " ", sql, flags=re.DOTALL)
    no_line = re.sub(r"--[^\r\n]*", " ", no_block)
    return no_line.strip()


def _validate_readonly_sql(raw_sql: str) -> str:
    """
    Validates that `raw_sql` is a single read-only `SELECT` (or `WITH ... SELECT`) statement.
    Raises `ValueError` on any mutation, DDL, PRAGMA, or multi-statement SQL.
    """
    s = str(raw_sql or "").strip()
    if not s:
        raise ValueError("SQL query cannot be empty.")
    # Strip single trailing semicolon
    if s.endswith(";"):
        s = s[:-1].strip()
    cleaned = _strip_sql_comments(s)
    if not cleaned:
        raise ValueError("SQL query cannot be empty.")
    # Disallow multiple statements (any remaining semicolon outside single-quoted string literals)
    without_strings = re.sub(r"'(?:''|[^'])*'", "''", cleaned)
    if ";" in without_strings:
        raise ValueError("Only a single read-only SELECT statement is permitted.")
    first_tok = without_strings.split(None, 1)[0].upper() if without_strings.split() else ""
    if first_tok not in ("SELECT", "WITH"):
        raise ValueError("Only read-only SELECT / WITH queries are permitted.")
    bad_match = _DISALLOWED_SQL_KEYWORDS_RE.search(without_strings)
    if bad_match:
        raise ValueError(f"Disallowed SQL keyword '{bad_match.group(1)}' in read-only query.")
    return s


def execute_platform_adhoc_query(
    *,
    sql: Optional[str] = None,
    platform_id: Optional[str] = None,
    status: str = "all",
    search: str = "",
    ext: Optional[str] = None,
    dir_prefix: Optional[str] = None,
    min_lines: Optional[int] = None,
    max_lines: Optional[int] = None,
    min_bytes: Optional[int] = None,
    max_bytes: Optional[int] = None,
    sort_by: str = "normalized_path",
    sort_dir: str = "asc",
    limit: int = 500,
) -> Dict[str, Any]:
    """
    Executes either:
      - A safe read-only SQL `SELECT` query (`sql` provided) against the SQLite DB opened in
        read-only URI mode (`?mode=ro` + `PRAGMA query_only = ON`), OR
      - A structured ad-hoc filter/sort query over the cumulative Platform Master Registry files.
    """
    t0 = time.perf_counter()
    eff_limit = max(1, min(_MAX_QUERY_ROWS, int(limit or 500)))

    # Ensure tables exist before opening read-only handle
    with db.get_connection() as _c:
        db._ensure_platform_master_store_tables(_c)

    if sql and str(sql).strip():
        clean_sql = _validate_readonly_sql(sql)
        db_uri = f"file:{db.DB_PATH.resolve().as_posix()}?mode=ro"
        ro_conn = sqlite3.connect(db_uri, uri=True, timeout=5.0)
        ro_conn.row_factory = sqlite3.Row
        try:
            ro_conn.execute("PRAGMA query_only = ON;")
            cur = ro_conn.execute(clean_sql)
            cols = [desc[0] for desc in (cur.description or [])]
            fetched = cur.fetchmany(eff_limit + 1)
            truncated = len(fetched) > eff_limit
            rows = [dict(r) for r in fetched[:eff_limit]]
        except sqlite3.Error as exc:
            raise ValueError(f"SQL error: {exc}") from exc
        finally:
            ro_conn.close()

        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return {
            "mode": "sql",
            "sql_executed": clean_sql,
            "columns": cols,
            "rows": rows,
            "row_count": len(rows),
            "truncated": truncated,
            "elapsed_ms": elapsed_ms,
        }

    # Structured ad-hoc query across one or all platform projects
    target_pids: List[str] = []
    if platform_id and str(platform_id).strip() and str(platform_id).strip().lower() != "all":
        p_row = db.get_platform_project(platform_id)
        if p_row is None:
            raise ValueError(f"Platform project '{platform_id}' not found.")
        target_pids = [str(p_row["platform_project_id"])]
    else:
        target_pids = [str(p["platform_project_id"]) for p in db.get_platform_projects_dashboard()]

    ext_norm = str(ext or "").strip().lower()
    if ext_norm and not ext_norm.startswith("."):
        ext_norm = "." + ext_norm
    dir_norm = db._normalize_platform_rel_path(str(dir_prefix or "")).lower()

    collected: List[Dict[str, Any]] = []
    for ppid in target_pids:
        for fitem in db.get_platform_project_files(ppid, status=status, search=search):
            f_ext = str(fitem.get("ext") or "").lower()
            if ext_norm and f_ext != ext_norm:
                continue
            f_dir = str(fitem.get("dir_path") or "").lower()
            if dir_norm and not (f_dir == dir_norm or f_dir.startswith(f"{dir_norm}/")):
                continue
            lines_v = int(fitem.get("verified_lines") or fitem.get("scan_lines") or 0)
            bytes_v = int(fitem.get("verified_bytes") or fitem.get("scan_bytes") or 0)
            chars_v = int(fitem.get("verified_chars") or fitem.get("scan_chars") or 0)
            if min_lines is not None and lines_v < int(min_lines):
                continue
            if max_lines is not None and lines_v > int(max_lines):
                continue
            if min_bytes is not None and bytes_v < int(min_bytes):
                continue
            if max_bytes is not None and bytes_v > int(max_bytes):
                continue
            collected.append({
                "platform_project_id": ppid,
                "normalized_path": fitem.get("normalized_path") or "",
                "dir_path": fitem.get("dir_path") or ".",
                "file_name": fitem.get("file_name") or "",
                "ext": f_ext,
                "lines": lines_v,
                "bytes": bytes_v,
                "chars": chars_v,
                "is_100pct_confirmed": 1 if fitem.get("is_100pct_confirmed") else 0,
                "last_change_status": fitem.get("last_change_status") or "",
                "auto_skipped": 1 if fitem.get("auto_skipped") else 0,
                "part_number": fitem.get("part_number"),
                "confirmed_at": fitem.get("confirmed_at") or "",
            })

    sort_key_norm = str(sort_by or "normalized_path").strip().lower()
    reverse = str(sort_dir or "asc").strip().lower() == "desc"
    numeric_cols = {"lines", "bytes", "chars", "is_100pct_confirmed", "auto_skipped", "part_number"}
    if sort_key_norm in numeric_cols:
        collected.sort(key=lambda r: int(r.get(sort_key_norm) or 0), reverse=reverse)
    else:
        collected.sort(key=lambda r: str(r.get(sort_key_norm) or "").lower(), reverse=reverse)

    truncated = len(collected) > eff_limit
    rows = collected[:eff_limit]
    columns = [
        "platform_project_id",
        "normalized_path",
        "dir_path",
        "ext",
        "lines",
        "bytes",
        "chars",
        "is_100pct_confirmed",
        "last_change_status",
        "part_number",
        "confirmed_at",
    ]
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    return {
        "mode": "structured",
        "sql_executed": None,
        "columns": columns,
        "rows": rows,
        "row_count": len(rows),
        "total_matched": len(collected),
        "truncated": truncated,
        "elapsed_ms": elapsed_ms,
    }
