"""
Automated Pytest Suite for the Acquired Files Attribute Manifest Export Pipeline
(`server/tests/test_manifest_export.py`)

Verifies `export_acquired_manifest(...)` and `GET /api/platform/export-manifest`
across multiple platform repositories (`Common UI`, `Insurance App`, `Mock IPA`)
with realistic Windows/prefixed paths, confirmed vs. unconfirmed filtering,
deterministic alphabetical sorting, and all query parameter variants.
"""

import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

SERVER_DIR = Path(__file__).resolve().parent.parent
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

import db  # noqa: E402
from routers import platform_registry  # noqa: E402


def _insert_master_row(
    *,
    master_file_id: str,
    platform_project_id: str,
    normalized_path: str,
    content: str,
    is_confirmed: bool,
    confirmed_at: str = "2026-12-29T18:00:00Z",
    verified_lines: int | None = None,
    verified_bytes: int | None = None,
    verified_chars: int | None = None,
) -> dict:
    """Inserts a raw `platform_master_files` row preserving exact Windows/prefixed paths."""
    norm_slash = normalized_path.replace("\\", "/")
    file_name = norm_slash.rsplit("/", 1)[-1]
    dir_path = norm_slash.rsplit("/", 1)[0] if "/" in norm_slash else "."
    ext = Path(file_name).suffix.lower()

    calc_lines = len(content.splitlines())
    calc_bytes = len(content.encode("utf-8"))
    calc_chars = len(content)
    v_lines = calc_lines if verified_lines is None else verified_lines
    v_bytes = calc_bytes if verified_bytes is None else verified_bytes
    v_chars = calc_chars if verified_chars is None else verified_chars
    sha = hashlib.sha256(content.encode("utf-8")).hexdigest()
    conf_int = 1 if is_confirmed else 0

    with db.get_connection() as conn:
        db._ensure_platform_master_store_tables(conn)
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
                confirmed_at,
                updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                master_file_id,
                platform_project_id,
                normalized_path,
                normalized_path,
                file_name,
                dir_path,
                ext,
                calc_lines,
                calc_bytes,
                calc_chars,
                v_lines if is_confirmed else 0,
                v_bytes if is_confirmed else 0,
                v_chars if is_confirmed else 0,
                content,
                sha,
                "",
                conf_int,
                conf_int,
                confirmed_at,
                confirmed_at,
            ),
        )
        conn.commit()

    return {
        "master_file_id": master_file_id,
        "platform_project_id": platform_project_id,
        "normalized_path": normalized_path,
        "lines": v_lines if is_confirmed else calc_lines,
        "bytes": v_bytes if is_confirmed else calc_bytes,
        "chars": v_chars if is_confirmed else calc_chars,
        "sha256": sha,
        "confirmed_at": confirmed_at,
        "is_confirmed": is_confirmed,
    }


@pytest.fixture
def seeded_manifest_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    test_db_path = tmp_path / "rehydrate_manifest_export_test.db"
    monkeypatch.setattr(db, "DB_PATH", test_db_path)
    db.close_thread_connection()
    db.init_db()

    # Seed realistic mix of confirmed (is_100pct_confirmed=1) and unconfirmed (is_100pct_confirmed=0)
    # files across Common UI, Insurance App, and Mock IPA.
    seeded: dict[str, dict] = {}

    # Common UI: 2 confirmed (out-of-order insertion to verify alphabetical sort) + 1 unconfirmed
    seeded["cui_button"] = _insert_master_row(
        master_file_id="mf_cui_button",
        platform_project_id="common-ui",
        normalized_path=r"C:\DevCode\CommonUI\src\components\Button.tsx",
        content=(
            "import React from 'react';\n"
            "export const Button: React.FC<{ label: string }> = ({ label }) => (\n"
            "  <button type=\"button\">{label}</button>\n"
            ");\n"
        ),
        is_confirmed=True,
        confirmed_at="2026-12-29T18:10:00Z",
    )
    seeded["cui_alert"] = _insert_master_row(
        master_file_id="mf_cui_alert",
        platform_project_id="common-ui",
        normalized_path="CommonUI/src/components/Alert.tsx",
        content="export const Alert = ({ msg }: { msg: string }) => <div>{msg}</div>;\n",
        is_confirmed=True,
        confirmed_at="2026-12-29T18:05:00Z",
    )
    seeded["cui_wip"] = _insert_master_row(
        master_file_id="mf_cui_wip",
        platform_project_id="common-ui",
        normalized_path=r"C:\DevCode\CommonUI\src\components\DraftModal.tsx",
        content="export const DraftModal = () => null;\n",
        is_confirmed=False,
        confirmed_at="2026-12-29T18:12:00Z",
    )

    # Insurance App: 2 confirmed (Windows Projects prefix + clean relative path) + 1 unconfirmed
    seeded["ia_quote"] = _insert_master_row(
        master_file_id="mf_ia_quote",
        platform_project_id="insurance-app",
        normalized_path=r"C:\Projects\InsuranceApp\src\hooks\useQuote.ts",
        content="export function useQuote(id: string) {\n  return { id, status: 'ready' };\n}\n",
        is_confirmed=True,
        confirmed_at="2026-12-29T18:20:00Z",
    )
    seeded["ia_api"] = _insert_master_row(
        master_file_id="mf_ia_api",
        platform_project_id="insurance-app",
        normalized_path="src/api/client.ts",
        content="export const API_BASE = '/api';\n",
        is_confirmed=True,
        confirmed_at="2026-12-29T18:15:00Z",
    )
    seeded["ia_unconfirmed"] = _insert_master_row(
        master_file_id="mf_ia_unconfirmed",
        platform_project_id="insurance-app",
        normalized_path="InsuranceApp/src/pages/InProgress.tsx",
        content="export const InProgress = () => <main />;\n",
        is_confirmed=False,
        confirmed_at="2026-12-29T18:22:00Z",
    )

    # Mock IPA: 1 confirmed (D:\DevCode\MockInsuranceProviderAdapter\...) + 1 unconfirmed
    seeded["mipa_route"] = _insert_master_row(
        master_file_id="mf_mipa_route",
        platform_project_id="mock-ipa",
        normalized_path=r"D:\DevCode\MockInsuranceProviderAdapter\src\routes\quote.ts",
        content=(
            "export function handleQuote() {\n"
            "  return { ok: true, premium: 4200 };\n"
            "}\n"
        ),
        is_confirmed=True,
        confirmed_at="2026-12-29T18:30:00Z",
    )
    seeded["mipa_wip"] = _insert_master_row(
        master_file_id="mf_mipa_wip",
        platform_project_id="mock-ipa",
        normalized_path="mock-ipa/src/routes/pending.ts",
        content="export const pending = true;\n",
        is_confirmed=False,
        confirmed_at="2026-12-29T18:31:00Z",
    )

    app = FastAPI()
    app.include_router(platform_registry.router)

    yield TestClient(app), seeded

    db.close_thread_connection()


def test_export_manifest_confirmed_only_schema_normalization_and_sorting(seeded_manifest_client):
    client, seeded = seeded_manifest_client

    resp = client.get("/api/platform/export-manifest?confirmed_only=true")
    assert resp.status_code == 200
    assert "content-disposition" not in {k.lower() for k in resp.headers.keys()}

    manifest = resp.json()
    assert manifest["schemaVersion"] == "1.0"
    assert manifest["generatedBy"] == "Small-Fling (Rehydrate)"
    assert manifest["confirmedOnly"] is True
    assert manifest["exportedAt"].endswith("Z")
    # Validate ISO-8601 UTC timestamp parses cleanly
    datetime.fromisoformat(manifest["exportedAt"].replace("Z", "+00:00"))

    # All 8 canonical platform projects (including DIXUI root) are included and sorted alphabetically
    project_keys = list(manifest["projects"].keys())
    assert project_keys == sorted(project_keys)
    assert manifest["totalProjects"] == 8
    assert project_keys == [
        "astro-ui",
        "common-ui",
        "dixui",
        "entity-upgrader",
        "insurance-app",
        "insurance-provider-adapter",
        "life-product-config",
        "mock-ipa",
    ]

    # Confirmed-only totals strictly exclude all 3 unconfirmed rows
    confirmed_items = [
        seeded["cui_alert"],
        seeded["cui_button"],
        seeded["ia_api"],
        seeded["ia_quote"],
        seeded["mipa_route"],
    ]
    assert manifest["totalFiles"] == len(confirmed_items)
    assert manifest["totalLines"] == sum(x["lines"] for x in confirmed_items)
    assert manifest["totalBytes"] == sum(x["bytes"] for x in confirmed_items)

    # Verify Common UI normalization, sorting, exact attributes, and exclusion of DraftModal.tsx
    cui = manifest["projects"]["common-ui"]
    assert cui["platformId"] == "common-ui"
    assert cui["displayName"] == "Common UI"
    assert "CommonUI" in cui["aliases"]
    assert cui["fileCount"] == 2
    assert list(cui["files"].keys()) == [
        "src/components/Alert.tsx",
        "src/components/Button.tsx",
    ]
    assert "src/components/DraftModal.tsx" not in cui["files"]

    btn = cui["files"]["src/components/Button.tsx"]
    assert btn["lines"] == seeded["cui_button"]["lines"]
    assert btn["bytes"] == seeded["cui_button"]["bytes"]
    assert btn["chars"] == seeded["cui_button"]["chars"]
    assert btn["sha256"] == seeded["cui_button"]["sha256"]
    assert btn["confirmedAt"] == "2026-12-29T18:10:00Z"
    assert btn["normalized_path"] == r"C:\DevCode\CommonUI\src\components\Button.tsx"

    # Verify Insurance App normalization, sorting, and exclusion of InProgress.tsx
    ia = manifest["projects"]["insurance-app"]
    assert ia["fileCount"] == 2
    assert list(ia["files"].keys()) == [
        "src/api/client.ts",
        "src/hooks/useQuote.ts",
    ]
    assert "src/pages/InProgress.tsx" not in ia["files"]
    # Already-clean relative path does not duplicate `normalized_path`; prefixed path retains it
    assert "normalized_path" not in ia["files"]["src/api/client.ts"]
    assert ia["files"]["src/hooks/useQuote.ts"]["normalized_path"] == r"C:\Projects\InsuranceApp\src\hooks\useQuote.ts"

    # Verify Mock IPA normalization & exclusion of pending.ts
    mipa = manifest["projects"]["mock-ipa"]
    assert mipa["fileCount"] == 1
    assert list(mipa["files"].keys()) == ["src/routes/quote.ts"]
    assert mipa["files"]["src/routes/quote.ts"]["sha256"] == seeded["mipa_route"]["sha256"]
    assert mipa["files"]["src/routes/quote.ts"]["confirmedAt"] == "2026-12-29T18:30:00Z"

    # Global POSIX invariant across EVERY exported file key
    for proj_obj in manifest["projects"].values():
        keys = list(proj_obj["files"].keys())
        assert keys == sorted(keys)
        for rel_key in keys:
            assert "\\" not in rel_key
            assert not re.match(r"^[A-Za-z]:", rel_key)
            assert not rel_key.startswith("/")
            assert not rel_key.lower().startswith(("devcode/", "projects/", "commonui/", "insuranceapp/", "mockinsuranceprovideradapter/"))


def test_export_manifest_query_variants_platform_filter_sha256_and_download(seeded_manifest_client):
    client, seeded = seeded_manifest_client

    # 1. Single platform filter: `platform_id=common-ui`
    r_cui = client.get("/api/platform/export-manifest?platform_id=common-ui&confirmed_only=true")
    assert r_cui.status_code == 200
    m_cui = r_cui.json()
    assert m_cui["totalProjects"] == 1
    assert list(m_cui["projects"].keys()) == ["common-ui"]
    assert m_cui["totalFiles"] == 2
    assert m_cui["totalLines"] == seeded["cui_alert"]["lines"] + seeded["cui_button"]["lines"]
    assert m_cui["totalBytes"] == seeded["cui_alert"]["bytes"] + seeded["cui_button"]["bytes"]
    assert m_cui["projects"]["common-ui"]["displayName"] == "Common UI"

    # 2. `include_sha256=false` omits `sha256` while preserving `lines`, `bytes`, `chars`, `confirmedAt`
    r_no_sha = client.get("/api/platform/export-manifest?platform_id=common-ui&include_sha256=false")
    assert r_no_sha.status_code == 200
    btn_no_sha = r_no_sha.json()["projects"]["common-ui"]["files"]["src/components/Button.tsx"]
    assert "sha256" not in btn_no_sha
    assert btn_no_sha["lines"] == seeded["cui_button"]["lines"]
    assert btn_no_sha["bytes"] == seeded["cui_button"]["bytes"]
    assert btn_no_sha["chars"] == seeded["cui_button"]["chars"]
    assert btn_no_sha["confirmedAt"] == "2026-12-29T18:10:00Z"

    # 3. `confirmed_only=false` includes unconfirmed rows as well
    r_inc_unconf = client.get("/api/platform/export-manifest?platform_id=common-ui&confirmed_only=false")
    assert r_inc_unconf.status_code == 200
    m_unconf = r_inc_unconf.json()
    assert m_unconf["confirmedOnly"] is False
    assert m_unconf["totalFiles"] == 3
    assert list(m_unconf["projects"]["common-ui"]["files"].keys()) == [
        "src/components/Alert.tsx",
        "src/components/Button.tsx",
        "src/components/DraftModal.tsx",
    ]

    # 4. `download=true` returns `application/json` + attachment Content-Disposition header
    today_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    r_dl_all = client.get("/api/platform/export-manifest?confirmed_only=true&download=true")
    assert r_dl_all.status_code == 200
    assert r_dl_all.headers["content-type"].startswith("application/json")
    cd_all = r_dl_all.headers.get("content-disposition", "")
    assert cd_all == f'attachment; filename="rehydrate_acquired_manifest_all_{today_utc}.json"'
    dl_payload = json.loads(r_dl_all.text)
    assert dl_payload["schemaVersion"] == "1.0"
    assert dl_payload["totalFiles"] == 5

    r_dl_cui = client.get("/api/platform/export-manifest?platform_id=common-ui&confirmed_only=true&download=true")
    assert r_dl_cui.status_code == 200
    assert r_dl_cui.headers["content-type"].startswith("application/json")
    cd_cui = r_dl_cui.headers.get("content-disposition", "")
    assert re.match(
        r'^attachment; filename="rehydrate_acquired_manifest_common-ui_\d{4}-\d{2}-\d{2}\.json"$',
        cd_cui,
    )
    assert json.loads(r_dl_cui.text)["totalFiles"] == 2

    # 5. Unknown platform_id returns 404
    assert client.get("/api/platform/export-manifest?platform_id=unknown-platform").status_code == 404


def test_registry_sync_updates_maps_promotes_verified_files_and_manifest_map_summary(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    """
    Verifies `POST /api/platform/registry/sync`:
      - Re-keys legacy migrated `dixui` master PKs cleanly so `insurance-app` can
        promote the same relative path (`Root/package.json`) without PK collision.
      - Promotes 100%-attribute-verified + AST-clean files from captured bundles into
        `platform_master_files` and `master_repo/`.
      - Ingests full `_map.md` entries into `platform_map_scans` & `platform_scan_file_audits`
        without clobbering `verification_status="matched"` on already-captured projects.
      - Reflects accurate `mapSummary` and `files` in downloadable `/api/platform/export-manifest`.
    """
    test_db_path = tmp_path / "sync_manifest_test.db"
    monkeypatch.setattr(db, "DB_PATH", test_db_path)
    db.close_thread_connection()
    db.init_db()

    # 1. Simulate a migrated `dixui` row holding legacy `insurance-app:Root/package.json` PK
    dix_pkg_txt = '{\n  "name": "dix-ui"\n}'
    legacy_pk = f"mf_{hashlib.sha256(b'insurance-app:Root/package.json').hexdigest()[:16]}"
    _insert_master_row(
        master_file_id=legacy_pk,
        platform_project_id="dixui",
        normalized_path="Root/package.json",
        content=dix_pkg_txt,
        is_confirmed=True,
    )

    # 2. Seed an already-captured `InsuranceApp` bundle with 2 mapped files:
    #    - `Root/package.json` (100% verified, AST-clean in document_lines)
    #    - `src/pending.ts` (mapped but not yet captured -> remains `new`)
    ins_pkg_txt = '{\n  "name": "cmfg.dlx.insurance-app-service"\n}'
    ins_pkg_lines = len(ins_pkg_txt.splitlines())
    ins_pkg_bytes = len(ins_pkg_txt.encode("utf-8"))
    ins_pkg_chars = len(ins_pkg_txt)

    pid = "proj_ins_sync_p1"
    codescan_index = [
        {
            "file_number": 1,
            "path": "InsuranceApp/Root/package.json",
            "normalized_path": "InsuranceApp/Root/package.json",
            "short_name": "package.json",
            "start_line": 1,
            "end_line": 7,
            "lines": ins_pkg_lines,
            "size": ins_pkg_bytes,
            "bytes": ins_pkg_bytes,
            "chars": ins_pkg_chars,
            "type": ".json",
            "verification_status": "matched",
        },
        {
            "file_number": 2,
            "path": "InsuranceApp/src/pending.ts",
            "normalized_path": "InsuranceApp/src/pending.ts",
            "short_name": "pending.ts",
            "start_line": 10,
            "end_line": 20,
            "lines": 5,
            "size": 120,
            "bytes": 120,
            "chars": 120,
            "type": ".ts",
            "verification_status": "pending",
        },
    ]

    with db.get_connection() as conn:
        conn.execute(
            """
            INSERT INTO projects (
                id, name, bundle_id, bundle_name, part_number, total_parts,
                part_file_name, declared_files_in_part, total_project_files,
                codescan_index_json, status, created_at, updated_at
            ) VALUES (?, ?, ?, ?, 1, 1, ?, 0, 0, ?, 'active', '2026-12-30T12:00:00Z', '2026-12-30T12:00:00Z');
            """,
            (
                pid,
                "InsuranceApp_impact_part1",
                "bundle_insuranceapp_sync_test",
                "InsuranceApp",
                "InsuranceApp_impact_part1.md",
                json.dumps(codescan_index),
            ),
        )
        doc_lines = [
            (1, f'<!-- CODESCAN_FILE_START path="InsuranceApp/Root/package.json" type=".json" size="{ins_pkg_bytes}" lines="{ins_pkg_lines}" chars="{ins_pkg_chars}" startLine="1" endLine="7" -->'),
            (2, "```json"),
            (3, "{"),
            (4, '  "name": "cmfg.dlx.insurance-app-service"'),
            (5, "}"),
            (6, "```"),
            (7, "<!-- CODESCAN_FILE_END -->"),
        ]
        for ln_no, ln_txt in doc_lines:
            conn.execute(
                "INSERT INTO document_lines (project_id, line_number, line_text, updated_at) VALUES (?, ?, ?, '2026-12-30T12:00:00Z');",
                (pid, ln_no, ln_txt),
            )
        conn.commit()
        # Re-run migration re-key pass (also happens automatically inside init_db / _ensure_platform_master_store_tables)
        db._migrate_dixui_rows_from_insurance_app(conn)

    app = FastAPI()
    app.include_router(platform_registry.router)
    with TestClient(app) as client:
        r_sync = client.post(
            "/api/platform/registry/sync",
            json={
                "bundle_ids": ["bundle_insuranceapp_sync_test"],
                "run_ast_validation": True,
                "run_hierarchy_discovery": False,
            },
        )
        assert r_sync.status_code == 200
        sync_body = r_sync.json()
        assert sync_body["bundles_synced"] == 1
        assert sync_body["total_promoted"] == 1
        assert sync_body["total_map_files_ingested"] == 2

        b_rep = sync_body["bundles"][0]
        assert b_rep["map_total_files"] == 2
        assert b_rep["unchanged_master_matched"] == 1
        assert b_rep["remaining_new_count"] == 1

        # Existing project's `verification_status="matched"` must NOT be clobbered to "skipped"
        proj_after = db.get_project(pid)
        assert proj_after is not None
        assert proj_after["declared_files_in_part"] == 2
        assert proj_after["total_project_files"] == 2
        assert proj_after["codescan_index"][0]["verification_status"] == "matched"

        # Downloadable manifest for `insurance-app` now has the newly promoted file + accurate `mapSummary`
        r_mf = client.get("/api/platform/export-manifest?platform_id=insurance-app&confirmed_only=true&download=true")
        assert r_mf.status_code == 200
        mf = r_mf.json()
        assert mf["totalFiles"] == 1
        ia_proj = mf["projects"]["insurance-app"]
        assert list(ia_proj["files"].keys()) == ["Root/package.json"]
        assert ia_proj["files"]["Root/package.json"]["bytes"] == ins_pkg_bytes
        assert ia_proj["files"]["Root/package.json"]["lines"] == ins_pkg_lines
        assert len(ia_proj["files"]["Root/package.json"]["sha256"]) == 64
        ms = ia_proj["mapSummary"]
        assert ms["mapTotalFiles"] == 2
        assert ms["confirmedFiles"] == 1
        assert ms["remainingFiles"] == 1
        assert ms["unchangedSkipped"] == 1

    db.close_thread_connection()
