"""
Dynamic SQL-Backed Self-Describing DAG Catalog & Configuration Service.

Loads and idempotently applies DDL & seed scripts from `<repo_root>/sql-scripts/`,
reads self-describing DAG groups, standardized per-group nodes, directed edges,
node logic steps, and dynamic configuration descriptors, validates/coerces runtime
config updates against SQL metadata, persists overrides in `dag_config_values`,
and hydrates `state.dag_state` while preserving full backward-compatible aliases.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import db

REPO_ROOT = Path(__file__).resolve().parents[2]
SQL_SCRIPTS_DIR = REPO_ROOT / "sql-scripts"

# Canonical group ID -> legacy group IDs kept synced in state.dag_state["groups"]
LEGACY_GROUP_TO_CANONICAL: Dict[str, str] = {
    "bundle_map_acquisition": "bundle_map_acquisition",
    "markdown_file_change": "bundle_map_acquisition",
    "bundle_detect": "bundle_map_acquisition",
    "file_change": "bundle_map_acquisition",
    "scan_folder": "bundle_map_acquisition",
    "dag_0": "bundle_map_acquisition",
    "group_0": "bundle_map_acquisition",
    "p0": "bundle_map_acquisition",
    "g1": "bundle_map_acquisition",
    "phase0_file_change": "bundle_map_acquisition",

    "part_initialization": "part_initialization",
    "initialize": "part_initialization",
    "init": "part_initialization",
    "dag_1": "part_initialization",
    "group_1": "part_initialization",
    "p1": "part_initialization",
    "g2": "part_initialization",
    "phase1_init": "part_initialization",

    "part_capture_alignment": "part_capture_alignment",
    "capture_entire_markdown": "part_capture_alignment",
    "position_navigation": "part_capture_alignment",
    "capture": "part_capture_alignment",
    "positioning": "part_capture_alignment",
    "dag_2": "part_capture_alignment",
    "group_2": "part_capture_alignment",
    "dag_3": "part_capture_alignment",
    "group_3": "part_capture_alignment",
    "p2": "part_capture_alignment",
    "g3": "part_capture_alignment",
    "phase2_capture": "part_capture_alignment",

    "part_ocr_reproduction": "part_ocr_reproduction",
    "verify_assemble": "part_ocr_reproduction",
    "verify": "part_ocr_reproduction",
    "assemble": "part_ocr_reproduction",
    "ocr_reproduce": "part_ocr_reproduction",
    "batch_ocr": "part_ocr_reproduction",
    "dag_4": "part_ocr_reproduction",
    "group_4": "part_ocr_reproduction",
    "g4": "part_ocr_reproduction",

    "post_capture_analyzer": "post_capture_analyzer",
    "analyzer": "post_capture_analyzer",
    "post_capture": "post_capture_analyzer",
    "dag_5": "post_capture_analyzer",
    "group_5": "post_capture_analyzer",
    "p3": "post_capture_analyzer",
    "g5": "post_capture_analyzer",
    "phase3_analyzer": "post_capture_analyzer",

    "troubleshooting": "troubleshooting",
    "troubleshoot": "troubleshooting",
    "troubleshoot_recovery": "troubleshooting",
    "recovery": "troubleshooting",
    "dag_t": "troubleshooting",
    "group_t": "troubleshooting",
    "r": "troubleshooting",
    "phase_t_troubleshoot": "troubleshooting",
}

CANONICAL_TO_LEGACY_GROUP_KEYS: Dict[str, List[str]] = {
    "bundle_map_acquisition": ["markdown_file_change"],
    "part_initialization": ["initialize"],
    "part_capture_alignment": ["capture_entire_markdown", "position_navigation"],
    "part_ocr_reproduction": ["verify_assemble"],
    "post_capture_analyzer": [],
    "troubleshooting": [],
}


def resolve_canonical_group_id(group_id: str) -> str:
    raw = str(group_id or "").strip()
    if not raw:
        return ""
    return LEGACY_GROUP_TO_CANONICAL.get(raw.lower(), raw)


def _json_loads_safe(raw: Any, default: Any) -> Any:
    if raw is None:
        return default
    if not isinstance(raw, str):
        return raw
    try:
        return json.loads(raw)
    except Exception:
        return default


def get_sql_script_paths(scripts_dir: Optional[Path] = None) -> List[Path]:
    target = scripts_dir or SQL_SCRIPTS_DIR
    if not target.exists():
        return []
    return sorted(p for p in target.glob("*.sql") if p.is_file())


def apply_sql_scripts(
    conn: Optional[sqlite3.Connection] = None,
    scripts_dir: Optional[Path] = None,
    force: bool = False,
) -> Dict[str, Any]:
    """
    Idempotently executes all SQL CREATE and SEED scripts from `sql-scripts/`.
    Tracks per-script SHA-256 checksums in `dag_schema_migrations` so re-running
    is safe and updated seed scripts automatically refresh metadata without wiping
    persisted overrides in `dag_config_values`.
    """
    script_paths = get_sql_script_paths(scripts_dir)
    applied: List[str] = []
    skipped: List[str] = []

    def _run_on(c_conn: sqlite3.Connection) -> None:
        c_conn.execute("PRAGMA foreign_keys = ON;")
        c_conn.execute(
            """
            CREATE TABLE IF NOT EXISTS dag_schema_migrations (
                script_name TEXT PRIMARY KEY,
                checksum TEXT NOT NULL,
                applied_at TEXT NOT NULL
            );
            """
        )
        existing = {
            row["script_name"]: row["checksum"]
            for row in c_conn.execute("SELECT script_name, checksum FROM dag_schema_migrations;").fetchall()
        }
        for sp in script_paths:
            sql_text = sp.read_text(encoding="utf-8")
            checksum = hashlib.sha256(sql_text.encode("utf-8")).hexdigest()
            if not force and existing.get(sp.name) == checksum:
                skipped.append(sp.name)
                continue
            c_conn.executescript(sql_text)
            c_conn.execute(
                """
                INSERT INTO dag_schema_migrations (script_name, checksum, applied_at)
                VALUES (?, ?, ?)
                ON CONFLICT(script_name) DO UPDATE SET
                    checksum = excluded.checksum,
                    applied_at = excluded.applied_at;
                """,
                (sp.name, checksum, datetime.now().isoformat()),
            )
            applied.append(sp.name)
        c_conn.commit()

    if conn is not None:
        _run_on(conn)
    else:
        with db.get_connection() as managed_conn:
            _run_on(managed_conn)

    return {
        "scripts_dir": str(scripts_dir or SQL_SCRIPTS_DIR),
        "discovered": [p.name for p in script_paths],
        "applied": applied,
        "skipped": skipped,
    }


def ensure_dag_catalog_initialized(conn: Optional[sqlite3.Connection] = None) -> Dict[str, Any]:
    return apply_sql_scripts(conn=conn, force=False)


def _coerce_value_with_descriptor(raw_value: Any, desc: Dict[str, Any]) -> Tuple[Any, Optional[str]]:
    dtype = str(desc.get("data_type") or "string").lower()
    field_key = str(desc.get("field_key") or "")
    min_v = desc.get("min_value")
    max_v = desc.get("max_value")
    options = desc.get("options") or []

    if dtype == "boolean":
        if isinstance(raw_value, bool):
            val = raw_value
        elif isinstance(raw_value, (int, float)):
            val = bool(raw_value)
        elif isinstance(raw_value, str):
            low = raw_value.strip().lower()
            if low in ("true", "1", "yes", "on"):
                val = True
            elif low in ("false", "0", "no", "off"):
                val = False
            else:
                return raw_value, f"Field '{field_key}' must be a boolean"
        else:
            val = bool(raw_value)
        return val, None

    if dtype == "integer":
        try:
            num = int(round(float(raw_value)))
        except Exception:
            return raw_value, f"Field '{field_key}' must be an integer"
        if min_v is not None and num < int(min_v):
            num = int(min_v)
        if max_v is not None and num > int(max_v):
            num = int(max_v)
        return num, None

    if dtype == "number":
        try:
            num_f = float(raw_value)
        except Exception:
            return raw_value, f"Field '{field_key}' must be a number"
        if min_v is not None and num_f < float(min_v):
            num_f = float(min_v)
        if max_v is not None and num_f > float(max_v):
            num_f = float(max_v)
        return round(num_f, 4), None

    if dtype == "select":
        val_s = str(raw_value)
        allowed_vals = [
            str(opt["value"]) if isinstance(opt, dict) else str(opt)
            for opt in options
        ]
        if allowed_vals and val_s not in allowed_vals:
            return raw_value, f"Field '{field_key}' value '{val_s}' not in allowed options {allowed_vals}"
        return val_s, None

    if dtype == "json":
        if isinstance(raw_value, str):
            try:
                return json.loads(raw_value), None
            except Exception:
                return raw_value, f"Field '{field_key}' must be valid JSON"
        return raw_value, None

    # Default string
    return str(raw_value if raw_value is not None else ""), None


def _row_to_descriptor(row: sqlite3.Row, override_map: Dict[Tuple[str, str, str], Tuple[Any, Optional[str]]]) -> Dict[str, Any]:
    scope_type = str(row["scope_type"])
    scope_id = str(row["scope_id"])
    field_key = str(row["field_key"])
    default_val = _json_loads_safe(row["default_value_json"], None)
    ov_entry = override_map.get((scope_type, scope_id, field_key))
    effective_val = ov_entry[0] if ov_entry is not None else default_val
    return {
        "descriptor_id": row["descriptor_id"],
        "scope_type": scope_type,
        "scope_id": scope_id,
        "logic_step_key": row["logic_step_key"],
        "field_key": field_key,
        "label": row["label"],
        "description": row["description"],
        "data_type": row["data_type"],
        "ui_widget": row["ui_widget"],
        "default_value": default_val,
        "value": effective_val,
        "is_overridden": ov_entry is not None,
        "min_value": row["min_value"],
        "max_value": row["max_value"],
        "step_value": row["step_value"],
        "unit": row["unit"],
        "options": _json_loads_safe(row["options_json"], []),
        "is_required": bool(row["is_required"]),
        "is_advanced": bool(row["is_advanced"]),
        "display_order": int(row["display_order"]),
        "updated_at": ov_entry[1] if ov_entry is not None else None,
    }


def get_dag_catalog(conn: Optional[sqlite3.Connection] = None) -> Dict[str, Any]:
    """
    Returns the complete self-describing DAG catalog from SQLite:
      - groups (ordered by display_order, with embedded nodes, config_descriptors, effective config)
      - nodes (dict & ordered list with logic_steps, config_descriptors, effective config)
      - edges (ordered)
      - group_aliases & node_aliases
    """
    def _read_from(c_conn: sqlite3.Connection) -> Dict[str, Any]:
        # Auto-bootstrap if tables do not exist yet
        tbl_chk = c_conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='dag_groups';"
        ).fetchone()
        if not tbl_chk:
            apply_sql_scripts(conn=c_conn)

        override_map: Dict[Tuple[str, str, str], Tuple[Any, Optional[str]]] = {}
        for rv in c_conn.execute(
            "SELECT scope_type, scope_id, field_key, value_json, updated_at FROM dag_config_values;"
        ).fetchall():
            override_map[(str(rv["scope_type"]), str(rv["scope_id"]), str(rv["field_key"]))] = (
                _json_loads_safe(rv["value_json"], None),
                rv["updated_at"],
            )

        # Descriptors grouped by (scope_type, scope_id)
        desc_by_scope: Dict[Tuple[str, str], List[Dict[str, Any]]] = {}
        for rd in c_conn.execute(
            "SELECT * FROM dag_config_descriptors ORDER BY scope_type, scope_id, display_order, field_key;"
        ).fetchall():
            item = _row_to_descriptor(rd, override_map)
            desc_by_scope.setdefault((item["scope_type"], item["scope_id"]), []).append(item)

        # Logic steps grouped by node_id
        steps_by_node: Dict[str, List[Dict[str, Any]]] = {}
        for rs in c_conn.execute(
            "SELECT * FROM dag_logic_steps ORDER BY node_id, step_order;"
        ).fetchall():
            steps_by_node.setdefault(str(rs["node_id"]), []).append({
                "step_id": rs["step_id"],
                "node_id": rs["node_id"],
                "step_order": int(rs["step_order"]),
                "step_key": rs["step_key"],
                "title": rs["title"],
                "description": rs["description"],
                "handler_hint": rs["handler_hint"],
                "is_optional": bool(rs["is_optional"]),
            })

        # Nodes
        nodes_ordered: List[Dict[str, Any]] = []
        nodes_by_id: Dict[str, Dict[str, Any]] = {}
        nodes_by_group: Dict[str, List[str]] = {}
        node_aliases: Dict[str, str] = {}

        for rn in c_conn.execute(
            "SELECT * FROM dag_nodes ORDER BY group_id, step_order;"
        ).fetchall():
            nid = str(rn["node_id"])
            gid = str(rn["group_id"])
            aliases = _json_loads_safe(rn["legacy_aliases_json"], [])
            descs = desc_by_scope.get(("node", nid), [])
            eff_cfg: Dict[str, Any] = {d["field_key"]: d["value"] for d in descs}
            # Include any custom/unlisted overrides saved for this node
            for (st, sid, fk), (val, _) in override_map.items():
                if st == "node" and sid == nid and fk not in eff_cfg:
                    eff_cfg[fk] = val

            node_obj = {
                "node_id": nid,
                "id": nid,
                "group_id": gid,
                "group": gid,
                "step_order": int(rn["step_order"]),
                "step": str(rn["step_badge"]),
                "step_badge": str(rn["step_badge"]),
                "standard_name": rn["standard_name"],
                "short_name": rn["standard_name"],
                "shortName": rn["standard_name"],
                "compact_label": rn["compact_label"],
                "title": rn["title"],
                "fullName": rn["title"],
                "subhead": rn["subhead"],
                "description": rn["description"],
                "desc": rn["description"],
                "logic_role": rn["logic_role"],
                "accent_color": rn["accent_color"],
                "accentColor": rn["accent_color"],
                "position": {"x": float(rn["pos_x"]), "y": float(rn["pos_y"])},
                "legacy_aliases": aliases,
                "is_enabled": bool(rn["is_enabled"]),
                "logic_steps": steps_by_node.get(nid, []),
                "config_descriptors": descs,
                "config": eff_cfg,
                "hasConfig": True,
            }
            nodes_ordered.append(node_obj)
            nodes_by_id[nid] = node_obj
            nodes_by_group.setdefault(gid, []).append(nid)
            node_aliases[nid] = nid
            for al in aliases:
                node_aliases[str(al)] = nid

        # Groups
        groups_ordered: List[Dict[str, Any]] = []
        groups_by_id: Dict[str, Dict[str, Any]] = {}
        group_aliases: Dict[str, str] = dict(LEGACY_GROUP_TO_CANONICAL)

        for rg in c_conn.execute(
            "SELECT * FROM dag_groups ORDER BY display_order;"
        ).fetchall():
            gid = str(rg["group_id"])
            aliases = _json_loads_safe(rg["legacy_aliases_json"], [])
            descs = desc_by_scope.get(("group", gid), [])
            eff_cfg = {d["field_key"]: d["value"] for d in descs}
            for (st, sid, fk), (val, _) in override_map.items():
                if st == "group" and sid == gid and fk not in eff_cfg:
                    eff_cfg[fk] = val

            grp_obj = {
                "group_id": gid,
                "id": gid,
                "phase_code": rg["phase_code"],
                "display_order": int(rg["display_order"]),
                "name": rg["name"],
                "title": rg["short_label"],
                "short_label": rg["short_label"],
                "description": rg["description"],
                "accent_color": rg["accent_color"],
                "execution_strategy": rg["execution_strategy"],
                "legacy_aliases": aliases,
                "is_conditional": bool(rg["is_conditional"]),
                "is_enabled": bool(rg["is_enabled"]),
                "nodes": nodes_by_group.get(gid, []),
                "config_descriptors": descs,
                "config": eff_cfg,
            }
            groups_ordered.append(grp_obj)
            groups_by_id[gid] = grp_obj
            group_aliases[gid] = gid
            group_aliases[str(rg["phase_code"]).lower()] = gid
            for al in aliases:
                group_aliases[str(al).lower()] = gid

        # Re-sort nodes_ordered in group display_order -> step_order
        grp_order_map = {g["group_id"]: g["display_order"] for g in groups_ordered}
        nodes_ordered.sort(key=lambda n: (grp_order_map.get(n["group_id"], 999), n["step_order"]))

        # Edges
        edges: List[Dict[str, Any]] = []
        for re_row in c_conn.execute(
            "SELECT * FROM dag_edges ORDER BY display_order, edge_id;"
        ).fetchall():
            edges.append({
                "id": re_row["edge_id"],
                "from": re_row["from_node_id"],
                "to": re_row["to_node_id"],
                "condition": re_row["condition"],
                "label": re_row["label"],
                "enabled": bool(re_row["enabled"]),
                "is_loopback": bool(re_row["is_loopback"]),
                "has_semaphore": bool(re_row["has_semaphore"]),
            })

        return {
            "groups_ordered": groups_ordered,
            "groups": groups_by_id,
            "nodes_ordered": nodes_ordered,
            "nodes": nodes_by_id,
            "edges": edges,
            "group_aliases": group_aliases,
            "node_aliases": node_aliases,
            "scripts_dir": str(SQL_SCRIPTS_DIR),
        }

    if conn is not None:
        return _read_from(conn)
    with db.get_connection() as managed_conn:
        return _read_from(managed_conn)


def get_scope_config(scope_type: str, scope_id: str, conn: Optional[sqlite3.Connection] = None) -> Dict[str, Any]:
    cat = get_dag_catalog(conn=conn)
    if scope_type == "group":
        cid = resolve_canonical_group_id(scope_id)
        return dict((cat["groups"].get(cid) or {}).get("config") or {})
    cid = cat["node_aliases"].get(scope_id, scope_id)
    return dict((cat["nodes"].get(cid) or {}).get("config") or {})


def get_scope_descriptors(scope_type: str, scope_id: str, conn: Optional[sqlite3.Connection] = None) -> List[Dict[str, Any]]:
    cat = get_dag_catalog(conn=conn)
    if scope_type == "group":
        cid = resolve_canonical_group_id(scope_id)
        return list((cat["groups"].get(cid) or {}).get("config_descriptors") or [])
    cid = cat["node_aliases"].get(scope_id, scope_id)
    return list((cat["nodes"].get(cid) or {}).get("config_descriptors") or [])


def validate_and_persist_config(
    scope_type: str,
    scope_id: str,
    updates: Dict[str, Any],
    *,
    updated_by: str = "user",
    conn: Optional[sqlite3.Connection] = None,
) -> Dict[str, Any]:
    """
    Validates & coerces `updates` against `dag_config_descriptors` for the target
    group or node, persists valid fields into `dag_config_values`, and returns
    the updated effective config + validation warnings (if any).
    """
    if scope_type not in ("group", "node"):
        raise ValueError(f"Unsupported scope_type '{scope_type}'")

    cat = get_dag_catalog(conn=conn)
    if scope_type == "group":
        canonical_id = resolve_canonical_group_id(scope_id)
        scope_obj = cat["groups"].get(canonical_id)
    else:
        canonical_id = cat["node_aliases"].get(scope_id, scope_id)
        scope_obj = cat["nodes"].get(canonical_id)

    if not scope_obj:
        raise KeyError(f"{scope_type} '{scope_id}' not found in DAG catalog")

    desc_by_key = {d["field_key"]: d for d in scope_obj.get("config_descriptors", [])}
    coerced: Dict[str, Any] = {}
    errors: List[str] = []

    for fk, raw_v in (updates or {}).items():
        if fk in desc_by_key:
            c_val, err = _coerce_value_with_descriptor(raw_v, desc_by_key[fk])
            if err:
                errors.append(err)
            else:
                coerced[fk] = c_val
        else:
            # Allow preserving custom/legacy extra keys (e.g. qualifiers dict on verification_trigger)
            coerced[fk] = raw_v

    if errors:
        raise ValueError("; ".join(errors))

    now_iso = datetime.now().isoformat()

    def _write_on(c_conn: sqlite3.Connection) -> None:
        for fk, val in coerced.items():
            c_conn.execute(
                """
                INSERT INTO dag_config_values (scope_type, scope_id, field_key, value_json, updated_at, updated_by)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(scope_type, scope_id, field_key) DO UPDATE SET
                    value_json = excluded.value_json,
                    updated_at = excluded.updated_at,
                    updated_by = excluded.updated_by;
                """,
                (scope_type, canonical_id, fk, json.dumps(val), now_iso, updated_by),
            )
        c_conn.commit()

    if conn is not None:
        _write_on(conn)
    else:
        with db.get_connection() as managed_conn:
            _write_on(managed_conn)

    refreshed = get_dag_catalog(conn=conn)
    ref_obj = refreshed["groups"][canonical_id] if scope_type == "group" else refreshed["nodes"][canonical_id]
    return {
        "scope_type": scope_type,
        "scope_id": canonical_id,
        "updated_fields": coerced,
        "config": ref_obj["config"],
        "config_descriptors": ref_obj["config_descriptors"],
    }


def reset_scope_config(
    scope_type: Optional[str] = None,
    scope_id: Optional[str] = None,
    conn: Optional[sqlite3.Connection] = None,
) -> Dict[str, Any]:
    def _delete_on(c_conn: sqlite3.Connection) -> int:
        if scope_type and scope_id:
            cid = resolve_canonical_group_id(scope_id) if scope_type == "group" else scope_id
            cur = c_conn.execute(
                "DELETE FROM dag_config_values WHERE scope_type = ? AND scope_id = ?;",
                (scope_type, cid),
            )
        elif scope_type:
            cur = c_conn.execute("DELETE FROM dag_config_values WHERE scope_type = ?;", (scope_type,))
        else:
            cur = c_conn.execute("DELETE FROM dag_config_values;")
        c_conn.commit()
        return cur.rowcount

    if conn is not None:
        removed = _delete_on(conn)
    else:
        with db.get_connection() as managed_conn:
            removed = _delete_on(managed_conn)
    return {"removed_overrides": removed}


def sync_catalog_into_dag_state(dag_state: Dict[str, Any], conn: Optional[sqlite3.Connection] = None) -> Dict[str, Any]:
    """
    Hydrates `state.dag_state` in-place with SQL-backed groups, standardized per-group
    node metadata, logic_steps, config_descriptors, effective configs, and edges,
    while keeping legacy group keys synced so all existing callers continue working.
    """
    cat = get_dag_catalog(conn=conn)

    groups_map = dag_state.setdefault("groups", {})
    for grp in cat["groups_ordered"]:
        gid = grp["group_id"]
        existing = groups_map.get(gid) or {}
        # Inherit live runtime status from legacy alias if present
        if not existing:
            for leg_key in CANONICAL_TO_LEGACY_GROUP_KEYS.get(gid, []):
                if leg_key in groups_map:
                    existing = dict(groups_map[leg_key])
                    break
        merged_grp = {
            **existing,
            "id": gid,
            "group_id": gid,
            "phase_code": grp["phase_code"],
            "display_order": grp["display_order"],
            "name": grp["name"],
            "title": grp["short_label"],
            "short_label": grp["short_label"],
            "description": grp["description"],
            "accent_color": grp["accent_color"],
            "execution_strategy": grp["execution_strategy"],
            "legacy_aliases": grp["legacy_aliases"],
            "is_conditional": grp["is_conditional"],
            "nodes": list(grp["nodes"]),
            "config_descriptors": grp["config_descriptors"],
            "config": dict(grp["config"]),
            "status": existing.get("status", "idle"),
            "progress": dict(existing["progress"]) if isinstance(existing.get("progress"), dict) else {},
        }
        groups_map[gid] = merged_grp
        # Keep backward-compatible legacy group keys pointing to the SAME live dict
        for leg_key in CANONICAL_TO_LEGACY_GROUP_KEYS.get(gid, []):
            groups_map[leg_key] = merged_grp

    nodes_map = dag_state.setdefault("nodes", {})
    for nd in cat["nodes_ordered"]:
        nid = nd["node_id"]
        existing_n = nodes_map.setdefault(nid, {
            "id": nid,
            "status": "idle",
            "evaluator": None,
            "healing_step": None,
            "telemetry_insight": None,
            "timings": None,
            "dag_context": None,
            "trace_insights": None,
            "started_at": None,
            "finished_at": None,
            "duration_ms": None,
            "is_active": False,
            "config": {},
        })
        existing_cfg = dict(existing_n.get("config") or {})
        merged_cfg = {**existing_cfg, **nd["config"]}
        existing_n.update({
            "id": nid,
            "group": nd["group_id"],
            "group_id": nd["group_id"],
            "step": nd["step_badge"],
            "step_order": nd["step_order"],
            "standard_name": nd["standard_name"],
            "compact_label": nd["compact_label"],
            "title": nd["title"],
            "subhead": nd["subhead"],
            "description": nd["description"],
            "logic_role": nd["logic_role"],
            "accent_color": nd["accent_color"],
            "position": dict(existing_n.get("position") or nd["position"]),
            "logic_steps": nd["logic_steps"],
            "config_descriptors": nd["config_descriptors"],
            "config": merged_cfg,
        })

    # Merge edges preserving any runtime toggled enabled state
    existing_edges_by_id = {
        str(e.get("id") or f"{e.get('from')}->{e.get('to')}"): e
        for e in (dag_state.get("edges") or [])
    }
    merged_edges: List[Dict[str, Any]] = []
    for edge in cat["edges"]:
        eid = edge["id"]
        prev = existing_edges_by_id.get(eid)
        if prev is not None and "enabled" in prev:
            merged_edges.append({**edge, "enabled": bool(prev["enabled"])})
        else:
            merged_edges.append(dict(edge))
    dag_state["edges"] = merged_edges
    dag_state["catalog_meta"] = {
        "groups_order": [g["group_id"] for g in cat["groups_ordered"]],
        "group_aliases": cat["group_aliases"],
        "node_aliases": cat["node_aliases"],
    }
    return cat
