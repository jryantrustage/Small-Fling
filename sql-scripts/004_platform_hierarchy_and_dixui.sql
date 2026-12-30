-- =============================================================================
-- 004_platform_hierarchy_and_dixui.sql
-- Hierarchical Platform Master Registry (DIXUI Root + API/Package Child Branches)
--
-- 1. Seeds `dixui` as the canonical root frontend application in `platform_projects`
--    and removes `dix-ui` / `dixui` from `insurance-app` aliases so DIXUI and
--    InsuranceApp resolve cleanly as distinct repositories.
-- 2. Establishes default parent-child hierarchy rooted at `dixui` for canonical
--    platform repositories.
-- 3. Creates `platform_project_links` to persist directed API-call and internal
--    `package.json` dependency edges (including cross-branch links where multiple
--    repos call the same backend microservice or share an internal npm package).
-- =============================================================================

PRAGMA foreign_keys = ON;

-- 1. Directed API & internal package.json dependency edges between platform projects
CREATE TABLE IF NOT EXISTS platform_project_links (
    link_id TEXT PRIMARY KEY,
    source_project_id TEXT NOT NULL REFERENCES platform_projects(platform_project_id) ON DELETE CASCADE,
    target_project_id TEXT NOT NULL REFERENCES platform_projects(platform_project_id) ON DELETE CASCADE,
    link_type TEXT NOT NULL CHECK (
        link_type IN ('api_call', 'package_dep', 'mock_adapter', 'shared_lib', 'manual')
    ),
    reference_name TEXT NOT NULL DEFAULT '',
    source_file_path TEXT NOT NULL DEFAULT '',
    auto_discovered INTEGER NOT NULL DEFAULT 0,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT DEFAULT (datetime('now')),
    updated_at TEXT DEFAULT (datetime('now')),
    UNIQUE (source_project_id, target_project_id, link_type, reference_name)
);

CREATE INDEX IF NOT EXISTS idx_platform_project_links_source
    ON platform_project_links(source_project_id, link_type);

CREATE INDEX IF NOT EXISTS idx_platform_project_links_target
    ON platform_project_links(target_project_id, link_type);

CREATE INDEX IF NOT EXISTS idx_platform_projects_parent
    ON platform_projects(parent_project_id, sort_order);

-- 2. Ensure `dixui` root exists and canonical projects have clean aliases & default parents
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
) VALUES (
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
)
ON CONFLICT(platform_project_id) DO UPDATE SET
    display_name = excluded.display_name,
    path_aliases_json = excluded.path_aliases_json,
    parent_project_id = NULL,
    repo_kind = 'frontend_root',
    relation_type = 'root',
    package_name = CASE WHEN platform_projects.package_name = '' THEN 'dix-ui' ELSE platform_projects.package_name END,
    sort_order = 0,
    updated_at = datetime('now');

-- Remove `dix-ui` / `dixui` from `insurance-app` aliases so DIXUI files never collide with InsuranceApp
UPDATE platform_projects
SET path_aliases_json = '["InsuranceApp", "insurance-app", "cmfg.dlx.insurance-app-service"]',
    parent_project_id = COALESCE(parent_project_id, 'dixui'),
    repo_kind = CASE WHEN repo_kind = '' OR repo_kind = 'microservice' THEN 'microservice' ELSE repo_kind END,
    relation_type = CASE WHEN relation_type IN ('', 'manual') THEN 'api_call' ELSE relation_type END,
    package_name = CASE WHEN package_name = '' THEN 'cmfg.dlx.insurance-app-service' ELSE package_name END,
    api_env_var = CASE WHEN api_env_var = '' THEN 'REACT_APP_INSURANCE_APP_API_BASE_URL' ELSE api_env_var END,
    sort_order = CASE WHEN sort_order = 100 THEN 20 ELSE sort_order END,
    updated_at = datetime('now')
WHERE platform_project_id = 'insurance-app';

UPDATE platform_projects
SET path_aliases_json = '["CommonUI", "common-ui", "common_ui", "commonui"]',
    parent_project_id = COALESCE(parent_project_id, 'dixui'),
    repo_kind = 'ui_library',
    relation_type = CASE WHEN relation_type IN ('', 'manual') THEN 'package_dep' ELSE relation_type END,
    package_name = CASE WHEN package_name = '' THEN 'commonui' ELSE package_name END,
    sort_order = CASE WHEN sort_order = 100 THEN 10 ELSE sort_order END,
    updated_at = datetime('now')
WHERE platform_project_id = 'common-ui';

UPDATE platform_projects
SET path_aliases_json = '["AstroUI", "astro-ui", "astro_ui", "astroui"]',
    parent_project_id = COALESCE(parent_project_id, 'common-ui'),
    repo_kind = 'ui_library',
    relation_type = CASE WHEN relation_type IN ('', 'manual') THEN 'package_dep' ELSE relation_type END,
    package_name = CASE WHEN package_name = '' THEN 'astro-ui' ELSE package_name END,
    sort_order = CASE WHEN sort_order = 100 THEN 15 ELSE sort_order END,
    updated_at = datetime('now')
WHERE platform_project_id = 'astro-ui';

UPDATE platform_projects
SET parent_project_id = COALESCE(parent_project_id, 'insurance-app'),
    repo_kind = 'microservice',
    relation_type = CASE WHEN relation_type IN ('', 'manual') THEN 'api_call' ELSE relation_type END,
    package_name = CASE WHEN package_name = '' THEN 'insurance-provider-adapter' ELSE package_name END,
    api_env_var = CASE WHEN api_env_var = '' THEN 'INSURANCE_PROVIDER_ADAPTER_API_BASE_URL' ELSE api_env_var END,
    sort_order = CASE WHEN sort_order = 100 THEN 30 ELSE sort_order END,
    updated_at = datetime('now')
WHERE platform_project_id = 'insurance-provider-adapter';

UPDATE platform_projects
SET parent_project_id = COALESCE(parent_project_id, 'insurance-provider-adapter'),
    repo_kind = 'mock_adapter',
    relation_type = CASE WHEN relation_type IN ('', 'manual') THEN 'mock_adapter' ELSE relation_type END,
    package_name = CASE WHEN package_name = '' THEN 'MockInsuranceProviderAdapter' ELSE package_name END,
    sort_order = CASE WHEN sort_order = 100 THEN 35 ELSE sort_order END,
    updated_at = datetime('now')
WHERE platform_project_id = 'mock-ipa';

UPDATE platform_projects
SET parent_project_id = COALESCE(parent_project_id, 'insurance-app'),
    repo_kind = 'generator',
    relation_type = CASE WHEN relation_type IN ('', 'manual') THEN 'shared_lib' ELSE relation_type END,
    package_name = CASE WHEN package_name = '' THEN 'life-product-config' ELSE package_name END,
    sort_order = CASE WHEN sort_order = 100 THEN 40 ELSE sort_order END,
    updated_at = datetime('now')
WHERE platform_project_id = 'life-product-config';

UPDATE platform_projects
SET parent_project_id = COALESCE(parent_project_id, 'insurance-app'),
    repo_kind = 'tool',
    relation_type = CASE WHEN relation_type IN ('', 'manual') THEN 'shared_lib' ELSE relation_type END,
    package_name = CASE WHEN package_name = '' THEN 'entity-upgrader' ELSE package_name END,
    sort_order = CASE WHEN sort_order = 100 THEN 45 ELSE sort_order END,
    updated_at = datetime('now')
WHERE platform_project_id = 'entity-upgrader';

-- 3. Seed default canonical hierarchy links (idempotent)
INSERT INTO platform_project_links (
    link_id, source_project_id, target_project_id, link_type, reference_name, source_file_path, auto_discovered
) VALUES
    ('lnk_dixui_common_ui', 'dixui', 'common-ui', 'package_dep', 'commonui', 'Root/package.json', 0),
    ('lnk_common_ui_astro_ui', 'common-ui', 'astro-ui', 'package_dep', 'astro-ui', 'package.json', 0),
    ('lnk_dixui_insurance_app', 'dixui', 'insurance-app', 'api_call', 'REACT_APP_INSURANCE_APP_API_BASE_URL', 'src/api/InsuranceAppService.ts', 0),
    ('lnk_insapp_ipa', 'insurance-app', 'insurance-provider-adapter', 'api_call', 'InsuranceProviderAdapterApiClient', 'src/utils/InsuranceProviderAdapterApiClient.ts', 0),
    ('lnk_ipa_mock_ipa', 'insurance-provider-adapter', 'mock-ipa', 'mock_adapter', 'MockInsuranceProviderAdapter', '', 0),
    ('lnk_insapp_lpc', 'insurance-app', 'life-product-config', 'shared_lib', 'LifeProductConfig', '', 0),
    ('lnk_insapp_entity_upgrader', 'insurance-app', 'entity-upgrader', 'shared_lib', 'EntityUpgrader', '', 0)
ON CONFLICT(source_project_id, target_project_id, link_type, reference_name) DO UPDATE SET
    updated_at = datetime('now');
