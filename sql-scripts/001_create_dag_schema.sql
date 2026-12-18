-- =============================================================================
-- 001_create_dag_schema.sql
-- Self-Describing Dynamic DAG Architecture Schema (SQLite)
--
-- Stores pipeline DAG groups, standardized per-group nodes, directed edges,
-- per-node logic steps, self-describing dynamic configuration descriptors,
-- and persisted runtime configuration values.
-- =============================================================================

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS dag_schema_migrations (
    script_name TEXT PRIMARY KEY,
    checksum TEXT NOT NULL,
    applied_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS dag_groups (
    group_id TEXT PRIMARY KEY,
    phase_code TEXT NOT NULL,
    display_order INTEGER NOT NULL,
    name TEXT NOT NULL,
    short_label TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    accent_color TEXT NOT NULL DEFAULT '#60a5fa',
    execution_strategy TEXT NOT NULL DEFAULT 'sequential',
    legacy_aliases_json TEXT NOT NULL DEFAULT '[]',
    is_conditional INTEGER NOT NULL DEFAULT 0,
    is_enabled INTEGER NOT NULL DEFAULT 1,
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS dag_nodes (
    node_id TEXT PRIMARY KEY,
    group_id TEXT NOT NULL,
    step_order INTEGER NOT NULL,
    step_badge TEXT NOT NULL,
    standard_name TEXT NOT NULL,
    compact_label TEXT NOT NULL,
    title TEXT NOT NULL,
    subhead TEXT NOT NULL DEFAULT '',
    description TEXT NOT NULL DEFAULT '',
    logic_role TEXT NOT NULL DEFAULT 'action',
    accent_color TEXT NOT NULL DEFAULT '#34d399',
    pos_x REAL NOT NULL DEFAULT 0.0,
    pos_y REAL NOT NULL DEFAULT 140.0,
    legacy_aliases_json TEXT NOT NULL DEFAULT '[]',
    is_enabled INTEGER NOT NULL DEFAULT 1,
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (group_id) REFERENCES dag_groups(group_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS dag_edges (
    edge_id TEXT PRIMARY KEY,
    from_node_id TEXT NOT NULL,
    to_node_id TEXT NOT NULL,
    condition TEXT NOT NULL DEFAULT 'ON_SUCCESS',
    label TEXT NOT NULL DEFAULT '',
    enabled INTEGER NOT NULL DEFAULT 1,
    is_loopback INTEGER NOT NULL DEFAULT 0,
    has_semaphore INTEGER NOT NULL DEFAULT 0,
    display_order INTEGER NOT NULL DEFAULT 0,
    FOREIGN KEY (from_node_id) REFERENCES dag_nodes(node_id) ON DELETE CASCADE,
    FOREIGN KEY (to_node_id) REFERENCES dag_nodes(node_id) ON DELETE CASCADE
);

-- Self-describing ordered internal logic steps executed by each DAG node
CREATE TABLE IF NOT EXISTS dag_logic_steps (
    step_id TEXT PRIMARY KEY,
    node_id TEXT NOT NULL,
    step_order INTEGER NOT NULL,
    step_key TEXT NOT NULL,
    title TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    handler_hint TEXT NOT NULL DEFAULT '',
    is_optional INTEGER NOT NULL DEFAULT 0,
    UNIQUE (node_id, step_key),
    FOREIGN KEY (node_id) REFERENCES dag_nodes(node_id) ON DELETE CASCADE
);

-- Self-describing dynamic data descriptions for every group & node config field
CREATE TABLE IF NOT EXISTS dag_config_descriptors (
    descriptor_id TEXT PRIMARY KEY,
    scope_type TEXT NOT NULL CHECK (scope_type IN ('group', 'node')),
    scope_id TEXT NOT NULL,
    logic_step_key TEXT NOT NULL DEFAULT 'general',
    field_key TEXT NOT NULL,
    label TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    data_type TEXT NOT NULL CHECK (data_type IN ('boolean', 'integer', 'number', 'string', 'select', 'json')),
    ui_widget TEXT NOT NULL DEFAULT 'text_input',
    default_value_json TEXT NOT NULL,
    min_value REAL,
    max_value REAL,
    step_value REAL,
    unit TEXT NOT NULL DEFAULT '',
    options_json TEXT NOT NULL DEFAULT '[]',
    is_required INTEGER NOT NULL DEFAULT 0,
    is_advanced INTEGER NOT NULL DEFAULT 0,
    display_order INTEGER NOT NULL DEFAULT 0,
    UNIQUE (scope_type, scope_id, field_key)
);

-- Persisted user/runtime overrides for dynamic group & node parameters
CREATE TABLE IF NOT EXISTS dag_config_values (
    scope_type TEXT NOT NULL CHECK (scope_type IN ('group', 'node')),
    scope_id TEXT NOT NULL,
    field_key TEXT NOT NULL,
    value_json TEXT NOT NULL,
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_by TEXT NOT NULL DEFAULT 'system',
    PRIMARY KEY (scope_type, scope_id, field_key)
);

CREATE INDEX IF NOT EXISTS idx_dag_nodes_group_order ON dag_nodes(group_id, step_order);
CREATE INDEX IF NOT EXISTS idx_dag_edges_from_to ON dag_edges(from_node_id, to_node_id);
CREATE INDEX IF NOT EXISTS idx_dag_logic_steps_node ON dag_logic_steps(node_id, step_order);
CREATE INDEX IF NOT EXISTS idx_dag_config_desc_scope ON dag_config_descriptors(scope_type, scope_id, display_order);

-- Self-describing convenience views joining descriptor metadata with persisted values
CREATE VIEW IF NOT EXISTS v_dag_node_effective_config AS
SELECT
    d.scope_id AS node_id,
    n.group_id,
    n.standard_name,
    d.logic_step_key,
    d.field_key,
    d.label,
    d.description,
    d.data_type,
    d.ui_widget,
    d.default_value_json,
    COALESCE(v.value_json, d.default_value_json) AS effective_value_json,
    d.min_value,
    d.max_value,
    d.step_value,
    d.unit,
    d.options_json,
    d.is_required,
    d.is_advanced,
    d.display_order,
    v.updated_at
FROM dag_config_descriptors d
JOIN dag_nodes n ON n.node_id = d.scope_id
LEFT JOIN dag_config_values v
    ON v.scope_type = 'node'
   AND v.scope_id = d.scope_id
   AND v.field_key = d.field_key
WHERE d.scope_type = 'node';

CREATE VIEW IF NOT EXISTS v_dag_group_effective_config AS
SELECT
    d.scope_id AS group_id,
    g.phase_code,
    g.name AS group_name,
    d.logic_step_key,
    d.field_key,
    d.label,
    d.description,
    d.data_type,
    d.ui_widget,
    d.default_value_json,
    COALESCE(v.value_json, d.default_value_json) AS effective_value_json,
    d.min_value,
    d.max_value,
    d.step_value,
    d.unit,
    d.options_json,
    d.is_required,
    d.is_advanced,
    d.display_order,
    v.updated_at
FROM dag_config_descriptors d
JOIN dag_groups g ON g.group_id = d.scope_id
LEFT JOIN dag_config_values v
    ON v.scope_type = 'group'
   AND v.scope_id = d.scope_id
   AND v.field_key = d.field_key
WHERE d.scope_type = 'group';
