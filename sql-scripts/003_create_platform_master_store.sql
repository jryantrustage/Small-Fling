-- =============================================================================
-- 003_create_platform_master_store.sql
-- Permanent Cumulative Platform Master File Store & Scan Audit Schema (SQLite)
--
-- Persists the 7 canonical platform projects, the latest 100%-confirmed master
-- copy of every file across sessions/bundles (including verified disk path and
-- attributes), map scan/part history, and per-scan attribute audit records
-- comparing `_map.md` / `map.json` entries against the master store.
-- =============================================================================

PRAGMA foreign_keys = ON;

-- 1. Seeded canonical platform projects with flexible path/folder aliases and hierarchy columns
CREATE TABLE IF NOT EXISTS platform_projects (
    platform_project_id TEXT PRIMARY KEY,
    slug TEXT UNIQUE NOT NULL,
    display_name TEXT NOT NULL,
    path_aliases_json TEXT NOT NULL DEFAULT '[]',
    parent_project_id TEXT REFERENCES platform_projects(platform_project_id) ON DELETE SET NULL,
    repo_kind TEXT NOT NULL DEFAULT 'microservice',
    relation_type TEXT NOT NULL DEFAULT 'manual',
    package_name TEXT NOT NULL DEFAULT '',
    api_env_var TEXT NOT NULL DEFAULT '',
    source_status TEXT NOT NULL DEFAULT 'awaiting_source',
    sort_order INTEGER NOT NULL DEFAULT 100,
    discovered_from_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT DEFAULT (datetime('now')),
    updated_at TEXT DEFAULT (datetime('now'))
);

INSERT INTO platform_projects (
    platform_project_id,
    slug,
    display_name,
    path_aliases_json,
    parent_project_id,
    repo_kind,
    relation_type,
    package_name,
    api_env_var,
    source_status,
    sort_order,
    created_at,
    updated_at
) VALUES
    (
        'dixui',
        'dixui',
        'DIXUI',
        '["DIXUI", "dixui", "dix-ui"]',
        NULL,
        'frontend_root',
        'root',
        'dix-ui',
        '',
        'awaiting_source',
        0,
        datetime('now'),
        datetime('now')
    ),
    (
        'common-ui',
        'common-ui',
        'Common UI',
        '["CommonUI", "common-ui", "common_ui", "commonui"]',
        'dixui',
        'ui_library',
        'package_dep',
        'commonui',
        '',
        'awaiting_source',
        10,
        datetime('now'),
        datetime('now')
    ),
    (
        'astro-ui',
        'astro-ui',
        'Astro UI',
        '["AstroUI", "astro-ui", "astro_ui", "astroui"]',
        'common-ui',
        'ui_library',
        'package_dep',
        'astro-ui',
        '',
        'awaiting_source',
        15,
        datetime('now'),
        datetime('now')
    ),
    (
        'insurance-app',
        'insurance-app',
        'Insurance App',
        '["InsuranceApp", "insurance-app", "cmfg.dlx.insurance-app-service"]',
        'dixui',
        'microservice',
        'api_call',
        'cmfg.dlx.insurance-app-service',
        'REACT_APP_INSURANCE_APP_API_BASE_URL',
        'awaiting_source',
        20,
        datetime('now'),
        datetime('now')
    ),
    (
        'insurance-provider-adapter',
        'insurance-provider-adapter',
        'Insurance Provider Adapter',
        '["InsuranceProviderAdapter", "insurance-provider-adapter", "ipa"]',
        'insurance-app',
        'microservice',
        'api_call',
        'insurance-provider-adapter',
        'INSURANCE_PROVIDER_ADAPTER_API_BASE_URL',
        'awaiting_source',
        30,
        datetime('now'),
        datetime('now')
    ),
    (
        'mock-ipa',
        'mock-ipa',
        'Mock IPA (Mock Insurance Provider Adapter)',
        '["MockIPA", "mock-ipa", "MockInsuranceProviderAdapter"]',
        'insurance-provider-adapter',
        'mock_adapter',
        'mock_adapter',
        'MockInsuranceProviderAdapter',
        '',
        'awaiting_source',
        35,
        datetime('now'),
        datetime('now')
    ),
    (
        'life-product-config',
        'life-product-config',
        'Life Product Config (Generator)',
        '["LifeProductConfig", "life-product-config", "lpc", "generator"]',
        'insurance-app',
        'generator',
        'shared_lib',
        'life-product-config',
        '',
        'awaiting_source',
        40,
        datetime('now'),
        datetime('now')
    ),
    (
        'entity-upgrader',
        'entity-upgrader',
        'Entity Upgrader',
        '["EntityUpgrader", "entity-upgrader", "entity_upgrader"]',
        'insurance-app',
        'tool',
        'shared_lib',
        'entity-upgrader',
        '',
        'awaiting_source',
        45,
        datetime('now'),
        datetime('now')
    )
ON CONFLICT(platform_project_id) DO UPDATE SET
    slug = excluded.slug,
    display_name = excluded.display_name,
    path_aliases_json = excluded.path_aliases_json,
    parent_project_id = COALESCE(platform_projects.parent_project_id, excluded.parent_project_id),
    repo_kind = CASE WHEN platform_projects.repo_kind = '' THEN excluded.repo_kind ELSE platform_projects.repo_kind END,
    relation_type = CASE WHEN platform_projects.relation_type IN ('', 'manual') THEN excluded.relation_type ELSE platform_projects.relation_type END,
    package_name = CASE WHEN platform_projects.package_name = '' THEN excluded.package_name ELSE platform_projects.package_name END,
    api_env_var = CASE WHEN platform_projects.api_env_var = '' THEN excluded.api_env_var ELSE platform_projects.api_env_var END,
    sort_order = CASE WHEN platform_projects.sort_order = 100 THEN excluded.sort_order ELSE platform_projects.sort_order END,
    updated_at = datetime('now');

-- 2. Permanent cumulative master file store (latest 100%-confirmed copy per file)
CREATE TABLE IF NOT EXISTS platform_master_files (
    master_file_id TEXT PRIMARY KEY,
    platform_project_id TEXT NOT NULL REFERENCES platform_projects(platform_project_id),
    normalized_path TEXT NOT NULL,
    full_path TEXT NOT NULL,
    file_name TEXT NOT NULL,
    dir_path TEXT NOT NULL,
    file_type TEXT NOT NULL,
    declared_lines INTEGER NOT NULL DEFAULT 0,
    declared_bytes INTEGER NOT NULL DEFAULT 0,
    declared_chars INTEGER NOT NULL DEFAULT 0,
    verified_lines INTEGER NOT NULL DEFAULT 0,
    verified_bytes INTEGER NOT NULL DEFAULT 0,
    verified_chars INTEGER NOT NULL DEFAULT 0,
    content TEXT NOT NULL,
    content_sha256 TEXT NOT NULL,
    master_disk_path TEXT NOT NULL DEFAULT '',
    verified_100pct INTEGER NOT NULL DEFAULT 0,
    is_100pct_confirmed INTEGER NOT NULL DEFAULT 0,
    source_bundle_id TEXT,
    source_project_id TEXT,
    last_verified_scan_id TEXT,
    confirmed_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE (platform_project_id, normalized_path)
);

CREATE INDEX IF NOT EXISTS idx_platform_master_files_attr_lookup
    ON platform_master_files(
        platform_project_id,
        normalized_path,
        declared_lines,
        declared_bytes,
        declared_chars
    );

CREATE INDEX IF NOT EXISTS idx_platform_master_files_project_verified
    ON platform_master_files(platform_project_id, verified_100pct, is_100pct_confirmed);

-- 3. Persistent scan & part ingestion log for `_map.md` / `map.json` runs
CREATE TABLE IF NOT EXISTS platform_map_scans (
    scan_id TEXT PRIMARY KEY,
    bundle_id TEXT NOT NULL,
    bundle_name TEXT NOT NULL DEFAULT '',
    map_file_name TEXT NOT NULL DEFAULT '',
    total_parts INTEGER NOT NULL DEFAULT 0,
    total_files INTEGER NOT NULL DEFAULT 0,
    unchanged_skipped INTEGER NOT NULL DEFAULT 0,
    modified_count INTEGER NOT NULL DEFAULT 0,
    new_count INTEGER NOT NULL DEFAULT 0,
    unconfirmed_master_count INTEGER NOT NULL DEFAULT 0,
    estimated_lines_saved INTEGER NOT NULL DEFAULT 0,
    map_end_line INTEGER NOT NULL DEFAULT 0,
    map_frames_captured INTEGER NOT NULL DEFAULT 0,
    summary_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS platform_map_scan_parts (
    scan_part_id TEXT PRIMARY KEY,
    scan_id TEXT NOT NULL REFERENCES platform_map_scans(scan_id) ON DELETE CASCADE,
    bundle_id TEXT NOT NULL,
    project_id TEXT NOT NULL DEFAULT '',
    part_number INTEGER NOT NULL,
    file_name TEXT NOT NULL DEFAULT '',
    files_in_part INTEGER NOT NULL DEFAULT 0,
    declared_lines INTEGER NOT NULL DEFAULT 0,
    declared_bytes INTEGER NOT NULL DEFAULT 0,
    declared_chars INTEGER NOT NULL DEFAULT 0,
    unchanged_skipped INTEGER NOT NULL DEFAULT 0,
    modified_count INTEGER NOT NULL DEFAULT 0,
    new_count INTEGER NOT NULL DEFAULT 0,
    estimated_lines_saved INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_platform_map_scans_bundle
    ON platform_map_scans(bundle_id, created_at);

CREATE INDEX IF NOT EXISTS idx_platform_map_scan_parts_scan
    ON platform_map_scan_parts(scan_id, part_number);

-- 4. Persistent scan attribute audit log for every file encountered in `_map.md` / `map.json`
CREATE TABLE IF NOT EXISTS platform_scan_file_audits (
    audit_id TEXT PRIMARY KEY,
    scan_id TEXT,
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

CREATE INDEX IF NOT EXISTS idx_platform_scan_audits_scan_id
    ON platform_scan_file_audits(scan_id);

CREATE INDEX IF NOT EXISTS idx_platform_scan_audits_bundle_proj
    ON platform_scan_file_audits(bundle_id, project_id);

CREATE INDEX IF NOT EXISTS idx_platform_scan_audits_platform_path
    ON platform_scan_file_audits(platform_project_id, normalized_path);

CREATE INDEX IF NOT EXISTS idx_platform_scan_audits_status
    ON platform_scan_file_audits(platform_project_id, change_status);
