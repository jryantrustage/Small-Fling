"""
Tests for Hierarchical Platform Master Registry (`DIXUI` root + API calls & `package.json` child branches):
  1. `dixui` is seeded as the root frontend application with canonical children wired underneath.
  2. Legacy `DIXUI/...` master files stored under `insurance-app` migrate cleanly to `dixui`.
  3. Automatic `package.json` discovery extracts only internal microservices/packages (ignoring public npm deps)
     and handles OCR typos (`cmfg-d1x-common` -> `cmfg-dlx-common`).
  4. Automatic API service/env discovery extracts microservices from `appConfig.ts` & `*ApiClient.ts`
     and creates cross-branch links when both `dixui` and `insurance-app` call the same backend service.
  5. REST API supports tree fetch, creating child branches, reparenting with cycle rejection,
     custom node deletion, and on-demand discovery from pasted `package.json`.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

SERVER_DIR = Path(__file__).resolve().parent.parent
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

import db  # noqa: E402
from routers import platform_registry  # noqa: E402
from services import platform_hierarchy_service as phs  # noqa: E402


@pytest.fixture
def hierarchy_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    test_db = tmp_path / "platform_hierarchy_test.db"
    monkeypatch.setattr(db, "DB_PATH", test_db)
    db.close_thread_connection()
    db.init_db()

    app = FastAPI()
    app.include_router(platform_registry.router)
    with TestClient(app) as client:
        yield client
    db.close_thread_connection()


def test_dixui_is_seeded_as_hierarchy_root(hierarchy_client: TestClient):
    resp = hierarchy_client.get("/api/platform/hierarchy")
    assert resp.status_code == 200
    data = resp.json()
    assert data["root_project_id"] == "dixui"
    assert len(data["roots"]) == 1

    root = data["roots"][0]
    assert root["platform_project_id"] == "dixui"
    assert root["display_name"] == "DIXUI"
    assert root["repo_kind"] == "frontend_root"
    assert root["relation_type"] == "root"
    assert root["parent_project_id"] is None

    child_ids = {c["platform_project_id"] for c in root["children"]}
    assert "common-ui" in child_ids
    assert "insurance-app" in child_ids

    ins_app = next(c for c in root["children"] if c["platform_project_id"] == "insurance-app")
    ins_child_ids = {c["platform_project_id"] for c in ins_app["children"]}
    assert "insurance-provider-adapter" in ins_child_ids
    assert "life-product-config" in ins_child_ids
    assert "entity-upgrader" in ins_child_ids

    ipa = next(c for c in ins_app["children"] if c["platform_project_id"] == "insurance-provider-adapter")
    assert [c["platform_project_id"] for c in ipa["children"]] == ["mock-ipa"]


def test_legacy_dixui_master_files_migrate_from_insurance_app(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    test_db = tmp_path / "legacy_migration.db"
    monkeypatch.setattr(db, "DB_PATH", test_db)
    db.close_thread_connection()
    db.init_db()

    # Simulate a pre-migration DIXUI file stored under `insurance-app`
    content = "export const dixuiApp = true;\n"
    sha = hashlib.sha256(content.encode("utf-8")).hexdigest()
    with db.get_connection() as conn:
        conn.execute(
            """
            INSERT INTO platform_master_files (
                master_file_id, platform_project_id, normalized_path, full_path,
                file_name, dir_path, file_type, declared_lines, declared_bytes, declared_chars,
                verified_lines, verified_bytes, verified_chars, content, content_sha256,
                master_disk_path, verified_100pct, is_100pct_confirmed, source_bundle_id,
                confirmed_at, updated_at
            ) VALUES (?, 'insurance-app', 'src/index.tsx', 'DIXUI/src/index.tsx',
                'index.tsx', 'src', '.tsx', 1, ?, ?, 1, ?, ?, ?, ?, '', 1, 1, 'bundle_dixui_impact',
                '2026-12-30T10:00:00Z', '2026-12-30T10:00:00Z');
            """,
            ("mf_legacy_dixui_1", len(content), len(content), len(content), len(content), content, sha),
        )
        conn.commit()
        migrated = db._migrate_dixui_rows_from_insurance_app(conn)
        assert migrated == 1

    dix_files = db.get_platform_project_files("dixui")
    ins_files = db.get_platform_project_files("insurance-app")
    assert [f["normalized_path"] for f in dix_files] == ["src/index.tsx"]
    assert ins_files == []
    db.close_thread_connection()


def test_discover_internal_package_json_and_api_microservices(hierarchy_client: TestClient):
    # 1. Seed DIXUI appConfig.ts + package.json AND InsuranceApp package.json + ApiClients into master/VFS
    dixui_pkg = json.dumps({
        "name": "dix-ui",
        "dependencies": {
            "commonui": "3.9.8",
            "commonui-shared": "^1.0.0",
            "react": "^19.2.8",
            "lodash": "4.18.1",
        },
        "devDependencies": {
            "vite": "^8.3.0",
            "@types/react": "^19.2.18",
        },
    })
    dixui_app_cfg = """
    interface IEnvironmentConfigAPI {
      REACT_APP_INSURANCE_APP_API_BASE_URL: string;
      REACT_APP_LOAN_MGMT_API_BASE_URL: string;
      REACT_APP_PRODUCT_MANAGEMENT_API_BASE_URL: string;
      REACT_APP_TENANT_API_BASE_URL: string;
      REACT_APP_TOKEN_API_BASE_URL: string;
      REACT_APP_GOOGLE_TAG_MANAGER_ID: string;
      REACT_APP_RECAPTCHA_SITE_KEY: string;
    }
    """
    insapp_pkg = json.dumps({
        "name": "cmfg.dlx.insurance-app-service",
        "dependencies": {
            "cmfg-d1x-common": "^8.1.16",
            "cmfg-dlx-workflow": "^0.0.18",
            "ficus-integration-sdk": "^1.7.6",
            "sharedloanappslib": "^3.0.0",
            "express": "^4.22.2",
        },
    })
    insapp_tenant_client = "export class DlxTenantApiClient { /* calls tenant service */ }"
    insapp_form_client = "export class DlxAppFormMgmtApiClient { /* calls app form mgmt */ }"
    insapp_payments_client = (
        "const url = `${process.env.FICUS_PAYMENTS_API_HOST}`;\n"
        "const t = `${process.env.DLX_TENANT_API_HOST}`;\n"
        "const p = `${process.env.DLX_PRODUCT_MGMT_API_HOST}`;\n"
        "const l = `${process.env.DLX_LOAN_MGMT_API_HOST}`;\n"
        "const e = `${process.env.DLX_ENCRYPTION_API_HOST}`;\n"
        "const u = `${process.env.DLX_USPS_API_HOST}`;\n"
    )

    db.upsert_confirmed_master_file("dixui", "Root/package.json", dixui_pkg, full_path="DIXUI/Root/package.json", file_type=".json", verified_100pct=True, is_100pct_confirmed=1, materialize_to_disk=False)
    db.upsert_confirmed_master_file("dixui", "src/api/appConfig.ts", dixui_app_cfg, full_path="DIXUI/src/api/appConfig.ts", file_type=".ts", verified_100pct=True, is_100pct_confirmed=1, materialize_to_disk=False)
    db.upsert_confirmed_master_file("insurance-app", "Root/package.json", insapp_pkg, full_path="InsuranceApp/Root/package.json", file_type=".json", verified_100pct=True, is_100pct_confirmed=1, materialize_to_disk=False)
    db.upsert_confirmed_master_file("insurance-app", "src/utils/DlxTenantApiClient.ts", insapp_tenant_client, full_path="InsuranceApp/src/utils/DlxTenantApiClient.ts", file_type=".ts", verified_100pct=True, is_100pct_confirmed=1, materialize_to_disk=False)
    db.upsert_confirmed_master_file("insurance-app", "src/utils/DlxAppFormMgmtApiClient.ts", insapp_form_client, full_path="InsuranceApp/src/utils/DlxAppFormMgmtApiClient.ts", file_type=".ts", verified_100pct=True, is_100pct_confirmed=1, materialize_to_disk=False)
    db.upsert_confirmed_master_file("insurance-app", "src/utils/PaymentsApiClient.ts", insapp_payments_client, full_path="InsuranceApp/src/utils/PaymentsApiClient.ts", file_type=".ts", verified_100pct=True, is_100pct_confirmed=1, materialize_to_disk=False)

    resp = hierarchy_client.post("/api/platform/hierarchy/discover", json={})
    assert resp.status_code == 200
    body = resp.json()
    hier = body["hierarchy"]
    by_id = {p["platform_project_id"]: p for p in hier["projects"]}

    # Verify DIXUI internal package & API children created under `dixui`
    assert "commonui-shared" in by_id
    assert by_id["commonui-shared"]["parent_project_id"] == "dixui"
    assert by_id["commonui-shared"]["relation_type"] == "package_dep"
    assert by_id["commonui-shared"]["source_status"] == "awaiting_source"

    for api_child in ("loan-management", "product-management", "tenant-service", "token-management"):
        assert api_child in by_id
        assert by_id[api_child]["parent_project_id"] == "dixui"
        assert by_id[api_child]["relation_type"] == "api_call"
        assert by_id[api_child]["source_status"] == "awaiting_source"

    # Verify InsuranceApp internal packages (including OCR-repaired `cmfg-dlx-common`) & downstream APIs created under `insurance-app`
    for ins_pkg in ("cmfg-dlx-common", "cmfg-dlx-workflow", "ficus-integration-sdk", "sharedloanappslib"):
        assert ins_pkg in by_id
        assert by_id[ins_pkg]["parent_project_id"] == "insurance-app"
        assert by_id[ins_pkg]["relation_type"] == "package_dep"

    assert "dlx-app-form-mgmt" in by_id
    assert by_id["dlx-app-form-mgmt"]["parent_project_id"] == "insurance-app"
    assert "ficus-payments" in by_id
    assert by_id["ficus-payments"]["parent_project_id"] == "insurance-app"
    assert "dlx-encryption" in by_id
    assert by_id["dlx-encryption"]["parent_project_id"] == "insurance-app"
    assert "dlx-usps" in by_id
    assert by_id["dlx-usps"]["parent_project_id"] == "insurance-app"

    # Verify DLX_*_API_HOST env vars deduplicated cleanly onto canonical IDs (zero duplicate children)
    for dup_id in ("encryption", "loan-mgmt", "product-mgmt", "tenant", "usps"):
        assert dup_id not in by_id

    # Verify public npm packages & third-party scripts were strictly ignored!
    for ext_pkg in ("react", "lodash", "vite", "express", "google-tag-manager", "recaptcha"):
        assert ext_pkg not in by_id

    # Verify cross-branch links: BOTH `dixui` AND `insurance-app` link to shared backend services!
    for shared_svc in ("tenant-service", "product-management", "loan-management"):
        callers = {l["source_project_id"] for l in hier["links"] if l["target_project_id"] == shared_svc}
        assert {"dixui", "insurance-app"}.issubset(callers)


def test_crud_reparent_cycle_guard_and_pasted_package_json_discovery(hierarchy_client: TestClient):
    # Create a custom microservice under `dixui`
    r_add = hierarchy_client.post(
        "/api/platform/projects",
        json={
            "display_name": "Claims Intake Service",
            "parent_project_id": "dixui",
            "relation_type": "api_call",
            "repo_kind": "microservice",
            "api_env_var": "REACT_APP_CLAIMS_API_BASE_URL",
        },
    )
    assert r_add.status_code == 200
    cid = r_add.json()["project"]["platform_project_id"]
    assert cid == "claims-intake-service"

    # Reparent under `insurance-app`
    r_move = hierarchy_client.patch(
        f"/api/platform/projects/{cid}/hierarchy",
        json={"update_parent": True, "parent_project_id": "insurance-app", "relation_type": "api_call"},
    )
    assert r_move.status_code == 200
    assert r_move.json()["project"]["parent_project_id"] == "insurance-app"

    # Cycle detection: moving `dixui` under its descendant `mock-ipa` MUST fail with 400!
    r_cycle = hierarchy_client.patch(
        "/api/platform/projects/dixui/hierarchy",
        json={"update_parent": True, "parent_project_id": "mock-ipa"},
    )
    assert r_cycle.status_code == 400
    assert "cycle" in r_cycle.json()["detail"].lower()

    # Paste a child package.json under `claims-intake-service`
    r_paste = hierarchy_client.post(
        "/api/platform/hierarchy/discover",
        json={
            "source_project_id": cid,
            "package_json_text": json.dumps({
                "name": "cmfg.dlx.claims-intake-service",
                "dependencies": {
                    "@trustage/claims-schema": "^2.1.0",
                    "zod": "^4.0.0",
                },
            }),
        },
    )
    assert r_paste.status_code == 200
    assert r_paste.json()["created_count"] == 1
    assert r_paste.json()["created_projects"][0]["platform_project_id"] == "trustage-claims-schema"
    assert r_paste.json()["created_projects"][0]["parent_project_id"] == cid

    # Canonical nodes cannot be deleted without force=true
    r_del_canon = hierarchy_client.delete("/api/platform/projects/dixui")
    assert r_del_canon.status_code == 400

    # Custom awaiting-source node deletes cleanly and reparents its child up to `insurance-app`
    r_del = hierarchy_client.delete(f"/api/platform/projects/{cid}")
    assert r_del.status_code == 200
    assert r_del.json()["reparented_children_to"] == "insurance-app"
    schema_proj = db.get_platform_project("trustage-claims-schema")
    assert schema_proj is not None
    assert schema_proj["parent_project_id"] == "insurance-app"
