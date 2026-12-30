import hashlib
import sqlite3
import sys
from pathlib import Path

import pytest

SERVER_DIR = Path(__file__).resolve().parent
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

import db  # noqa: E402
from services import dag_catalog_service as dcs  # noqa: E402


@pytest.fixture
def isolated_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    test_db_path = tmp_path / "rehydrate_master_test.db"
    monkeypatch.setattr(db, "DB_PATH", test_db_path)
    db.close_thread_connection()
    db.init_db()
    yield test_db_path
    db.close_thread_connection()


def test_migration_003_creates_tables_indexes_and_seeds_exact_7_platform_projects(isolated_db: Path):
    with db.get_connection() as conn:
        # Migration recorded cleanly in dag_schema_migrations
        mig = conn.execute(
            "SELECT script_name, checksum FROM dag_schema_migrations WHERE script_name = '003_create_platform_master_store.sql';"
        ).fetchone()
        assert mig is not None
        assert len(mig["checksum"]) == 64

        # Verify all 3 tables exist
        tables = {
            r["name"]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' "
                "AND name IN ('platform_projects', 'platform_master_files', 'platform_scan_file_audits');"
            ).fetchall()
        }
        assert tables == {"platform_projects", "platform_master_files", "platform_scan_file_audits"}

        # Verify required composite attribute lookup index exists on platform_master_files
        idx_info = conn.execute("PRAGMA index_info('idx_platform_master_files_attr_lookup');").fetchall()
        idx_cols = [r["name"] for r in idx_info]
        assert idx_cols == [
            "platform_project_id",
            "normalized_path",
            "declared_lines",
            "declared_bytes",
            "declared_chars",
        ]

        # Verify CHECK constraint on platform_scan_file_audits.change_status rejects invalid values
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                """
                INSERT INTO platform_scan_file_audits (
                    audit_id, bundle_id, project_id, platform_project_id, normalized_path,
                    change_status, auto_skipped, created_at
                ) VALUES ('aud_bad', 'b1', 'p1', 'insurance-app', 'src/App.tsx', 'invalid_state', 0, '2026-12-29T00:00:00');
                """
            )

        # Verify FK constraint on platform_master_files.platform_project_id
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                """
                INSERT INTO platform_master_files (
                    master_file_id, platform_project_id, normalized_path, full_path, file_name, dir_path,
                    file_type, declared_lines, declared_bytes, declared_chars, content, content_sha256,
                    verified_100pct, confirmed_at, updated_at
                ) VALUES ('mf_bad', 'nonexistent-proj', 'a.ts', 'a.ts', 'a.ts', '.', '.ts', 1, 1, 1, 'x', 'abc', 1, '2026-12-29', '2026-12-29');
                """
            )

    # Verify exact 7 seeded projects and aliases
    projects = db.get_platform_projects_with_stats()
    assert len(projects) == 7
    by_id = {p["platform_project_id"]: p for p in projects}
    assert list(by_id.keys()) == [
        "insurance-provider-adapter",
        "common-ui",
        "astro-ui",
        "insurance-app",
        "life-product-config",
        "mock-ipa",
        "entity-upgrader",
    ]
    assert by_id["insurance-provider-adapter"]["display_name"] == "Insurance Provider Adapter"
    assert set(by_id["insurance-provider-adapter"]["path_aliases"]) == {"InsuranceProviderAdapter", "insurance-provider-adapter", "ipa"}
    assert by_id["common-ui"]["display_name"] == "Common UI"
    assert set(by_id["common-ui"]["path_aliases"]) == {"CommonUI", "common-ui", "common_ui"}
    assert by_id["astro-ui"]["display_name"] == "Astro UI"
    assert set(by_id["astro-ui"]["path_aliases"]) == {"AstroUI", "astro-ui", "astro_ui"}
    assert by_id["insurance-app"]["display_name"] == "Insurance App"
    assert set(by_id["insurance-app"]["path_aliases"]) == {"InsuranceApp", "insurance-app", "dix-ui", "dixui"}
    assert by_id["life-product-config"]["display_name"] == "Life Product Config (Generator)"
    assert set(by_id["life-product-config"]["path_aliases"]) == {"LifeProductConfig", "life-product-config", "lpc", "generator"}
    assert by_id["mock-ipa"]["display_name"] == "Mock IPA (Mock Insurance Provider Adapter)"
    assert set(by_id["mock-ipa"]["path_aliases"]) == {"MockIPA", "mock-ipa", "MockInsuranceProviderAdapter"}
    assert by_id["entity-upgrader"]["display_name"] == "Entity Upgrader"
    assert set(by_id["entity-upgrader"]["path_aliases"]) == {"EntityUpgrader", "entity-upgrader", "entity_upgrader"}

    # Re-applying SQL scripts is 100% idempotent
    res_reapply = dcs.apply_sql_scripts(force=True)
    assert "003_create_platform_master_store.sql" in res_reapply["applied"]
    assert len(db.get_platform_projects_with_stats()) == 7


def test_resolve_platform_project_for_path_aliases_and_mock_ipa_precedence(isolated_db: Path):
    # Critical precedence: MockInsuranceProviderAdapter & mock-ipa MUST match `mock-ipa`, NOT `insurance-provider-adapter`!
    m1 = db.resolve_platform_project_for_path("MockInsuranceProviderAdapter/pipelines/scripts/npmrcCopy.ps1")
    assert m1 is not None
    assert m1["platform_project_id"] == "mock-ipa"
    assert m1["normalized_path"] == "pipelines/scripts/npmrcCopy.ps1"

    m2 = db.resolve_platform_project_for_path("src/server.ts", bundle_name="MockInsuranceProviderAdapter_develop")
    assert m2 is not None
    assert m2["platform_project_id"] == "mock-ipa"
    assert m2["normalized_path"] == "src/server.ts"

    m3 = db.resolve_platform_project_for_path("mock-ipa/src/routes/quote.ts")
    assert m3 is not None
    assert m3["platform_project_id"] == "mock-ipa"
    assert m3["normalized_path"] == "src/routes/quote.ts"

    # Real IPA still matches `insurance-provider-adapter`
    m4 = db.resolve_platform_project_for_path("InsuranceProviderAdapter/src/adapter.ts")
    assert m4 is not None
    assert m4["platform_project_id"] == "insurance-provider-adapter"
    assert m4["normalized_path"] == "src/adapter.ts"

    m5 = db.resolve_platform_project_for_path("ipa/src/index.ts")
    assert m5 is not None
    assert m5["platform_project_id"] == "insurance-provider-adapter"

    # DIXUI & InsuranceApp both map to `insurance-app`
    m6 = db.resolve_platform_project_for_path("DIXUI/src/components/atoms/ChasePaymentModal/types.ts", bundle_name="DIXUI_impact")
    assert m6 is not None
    assert m6["platform_project_id"] == "insurance-app"
    assert m6["normalized_path"] == "src/components/atoms/ChasePaymentModal/types.ts"

    m7 = db.resolve_platform_project_for_path("InsuranceApp\\api\\dlx-insurance-app-service-api.yaml")
    assert m7 is not None
    assert m7["platform_project_id"] == "insurance-app"
    assert m7["normalized_path"] == "api/dlx-insurance-app-service-api.yaml"

    # Remaining 4 projects
    assert db.resolve_platform_project_for_path("common_ui/src/Button.tsx")["platform_project_id"] == "common-ui"
    assert db.resolve_platform_project_for_path("src/Button.tsx", bundle_name="commonui_develop")["platform_project_id"] == "common-ui"
    assert db.resolve_platform_project_for_path("AstroUI/src/pages/index.astro")["platform_project_id"] == "astro-ui"
    assert db.resolve_platform_project_for_path("lpc/configs/term80.json")["platform_project_id"] == "life-product-config"
    assert db.resolve_platform_project_for_path("generator/rules/rate.ts")["platform_project_id"] == "life-product-config"
    assert db.resolve_platform_project_for_path("EntityUpgrader/src/migrate.ts")["platform_project_id"] == "entity-upgrader"

    # Non-matching unrelated path does NOT false-match `ipa` inside `ziparchive`
    assert db.resolve_platform_project_for_path("ziparchive/src/helper.ts") is None


def test_upsert_confirmed_master_file_protection_and_stats_and_audits(isolated_db: Path):
    v1_content = "export interface Quote {\n  id: string;\n}\n"
    v1_sha = hashlib.sha256(v1_content.encode("utf-8")).hexdigest()

    # 1. Insert unconfirmed draft first -> allowed
    r0 = db.upsert_confirmed_master_file(
        "insurance-app",
        "src/types/Quote.ts",
        "export interface Quote { /* ocr draft */ }",
        full_path="InsuranceApp/src/types/Quote.ts",
        declared_lines=1,
        declared_bytes=42,
        declared_chars=42,
        verified_100pct=False,
        source_bundle_id="bundle_insuranceapp_impact",
        source_project_id="proj_part1",
    )
    assert r0["action"] == "inserted"
    assert r0["verified_100pct"] == 0

    # 2. Promote to 100%-confirmed -> overwrites unconfirmed draft!
    r1 = db.upsert_confirmed_master_file(
        "insurance-app",
        "src/types/Quote.ts",
        v1_content,
        full_path="InsuranceApp/src/types/Quote.ts",
        declared_lines=3,
        declared_bytes=len(v1_content.encode("utf-8")),
        declared_chars=len(v1_content),
        verified_100pct=True,
        source_bundle_id="bundle_insuranceapp_impact",
        source_project_id="proj_part1",
    )
    assert r1["action"] == "updated"
    assert r1["overwritten"] is True
    assert r1["verified_100pct"] == 1
    assert r1["content_sha256"] == v1_sha
    assert r1["file_name"] == "Quote.ts"
    assert r1["dir_path"] == "src/types"
    assert r1["file_type"] == ".ts"

    # 3. Attempt to overwrite 100%-confirmed master with an unconfirmed file -> STRICTLY PRESERVED!
    r2 = db.upsert_confirmed_master_file(
        "insurance-app",
        "src/types/Quote.ts",
        "corrupted ocr output",
        full_path="InsuranceApp/src/types/Quote.ts",
        declared_lines=1,
        declared_bytes=20,
        declared_chars=20,
        verified_100pct=False,
        source_bundle_id="bundle_insuranceapp_impact_v2",
        source_project_id="proj_part1_v2",
    )
    assert r2["action"] == "preserved_confirmed_master"
    assert r2["overwritten"] is False
    assert r2["preserved_confirmed_master"] is True
    assert r2["content"] == v1_content
    assert r2["content_sha256"] == v1_sha
    assert r2["verified_100pct"] == 1

    # Verify DB still has v1_content intact
    fetched = db.get_master_file("insurance-app", "./src/types/Quote.ts")
    assert fetched is not None
    assert fetched["content"] == v1_content
    assert fetched["verified_100pct"] == 1

    # 4. Incoming 100%-confirmed v2 -> ALLOWED to overwrite v1!
    v2_content = "export interface Quote {\n  id: string;\n  premium: number;\n}\n"
    r3 = db.upsert_confirmed_master_file(
        "insurance-app",
        "src/types/Quote.ts",
        v2_content,
        full_path="InsuranceApp/src/types/Quote.ts",
        verified_100pct=True,
        source_bundle_id="bundle_insuranceapp_impact_v2",
        source_project_id="proj_part1_v2",
    )
    assert r3["action"] == "updated"
    assert r3["overwritten"] is True
    assert r3["content"] == v2_content
    assert r3["declared_lines"] == 4
    assert r3["verified_100pct"] == 1

    # 5. Insert a file in a second project (`common-ui`) and test listing filters
    db.upsert_confirmed_master_file(
        "common-ui",
        "src/Button.tsx",
        "export const Button = () => null;\n",
        full_path="CommonUI/src/Button.tsx",
        verified_100pct=True,
        source_bundle_id="bundle_commonui",
        source_project_id="proj_commonui_p1",
    )
    all_files = db.list_platform_master_files()
    assert len(all_files) == 2
    ia_files = db.list_platform_master_files("insurance-app")
    assert len(ia_files) == 1
    assert ia_files[0]["normalized_path"] == "src/types/Quote.ts"

    # 6. Record scan file audits across all 4 valid statuses
    written = db.record_scan_file_audits(
        "bundle_insuranceapp_impact_v3",
        "proj_ia_p1",
        [
            {
                "platform_project_id": "insurance-app",
                "normalized_path": "src/types/Quote.ts",
                "part_number": 1,
                "start_line": 10,
                "end_line": 18,
                "scan_lines": 4,
                "scan_bytes": len(v2_content.encode("utf-8")),
                "scan_chars": len(v2_content),
                "scan_type": ".ts",
                "master_file_id": r3["master_file_id"],
                "change_status": "unchanged_skip",
                "auto_skipped": 1,
            },
            {
                "platform_project_id": "insurance-app",
                "normalized_path": "src/types/Policy.ts",
                "part_number": 1,
                "start_line": 22,
                "end_line": 60,
                "scan_lines": 35,
                "scan_bytes": 1120,
                "scan_chars": 1120,
                "scan_type": ".ts",
                "change_status": "new",
                "auto_skipped": 0,
            },
            {
                "platform_project_id": "insurance-app",
                "normalized_path": "src/utils/calc.ts",
                "part_number": 2,
                "start_line": 100,
                "end_line": 150,
                "scan_lines": 47,
                "scan_bytes": 1890,
                "scan_chars": 1890,
                "scan_type": ".ts",
                "change_status": "modified",
                "auto_skipped": 0,
            },
            {
                "platform_project_id": "insurance-app",
                "normalized_path": "src/utils/draft.ts",
                "part_number": 2,
                "start_line": 160,
                "end_line": 175,
                "scan_lines": 12,
                "scan_bytes": 410,
                "scan_chars": 410,
                "scan_type": ".ts",
                "change_status": "unconfirmed_master",
                "auto_skipped": 0,
            },
        ],
    )
    assert written == 4

    # Invalid change_status raises ValueError
    with pytest.raises(ValueError):
        db.record_scan_file_audits(
            "bundle_x",
            "proj_x",
            [{"platform_project_id": "insurance-app", "normalized_path": "a.ts", "change_status": "bogus"}],
        )

    # 7. Verify get_platform_projects_with_stats aggregates both master files and audits accurately
    stats_by_id = {p["platform_project_id"]: p for p in db.get_platform_projects_with_stats()}
    ia = stats_by_id["insurance-app"]
    assert ia["total_master_files"] == 1
    assert ia["verified_100pct_files"] == 1
    assert ia["unconfirmed_files"] == 0
    assert ia["total_declared_lines"] == 4
    assert ia["last_confirmed_at"] is not None
    assert ia["audit_counts"] == {
        "total": 4,
        "unchanged_skip": 1,
        "modified": 1,
        "new": 1,
        "unconfirmed_master": 1,
        "auto_skipped": 1,
    }
    assert stats_by_id["common-ui"]["total_master_files"] == 1
    assert stats_by_id["astro-ui"]["total_master_files"] == 0

    # 8. Verify deleting a scan project NEVER deletes platform_master_files or platform_scan_file_audits!
    created_p = db.create_project("InsuranceApp_impact_part1.md", description="scan part 1", target_total_lines=100)
    assert db.delete_project(created_p["id"]) is True
    assert db.get_master_file("insurance-app", "src/types/Quote.ts") is not None
    assert db.get_platform_projects_with_stats()[3]["audit_counts"]["total"] == 4
