"""
Tests for Platform Master Registry `_sandbox` VFS/Monaco workspace and Read-Only Ad-Hoc Query API
(`server/tests/test_platform_sandbox_and_query.py`):
  1. Materializing a selected platform project into `_sandbox/<platform_id>/` writes all
     confirmed master files, respects local sandbox edits unless `force_overwrite=True`, and
     tracks `sandbox_dirty`.
  2. Reading, editing, resetting, and promoting a selected file in `_sandbox` via
     `GET/PUT /api/platform/projects/{platform_id}/files/content` (plus draft VFS fallback
     and path-traversal rejection).
  3. Read-only ad-hoc SQL `SELECT` / `WITH` queries and structured filter/sort queries via
     `POST /api/platform/query`, strictly blocking mutations, DDL, PRAGMA, and multi-statements.
"""

from __future__ import annotations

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


@pytest.fixture
def sandbox_query_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    test_db_path = tmp_path / "platform_sandbox_query_test.db"
    monkeypatch.setattr(db, "DB_PATH", test_db_path)
    db.close_thread_connection()
    db.init_db()

    db.upsert_confirmed_master_file(
        "dixui",
        "src/api/appConfig.ts",
        "export const API_URL = 'https://api.example.com';\nexport const TIMEOUT_MS = 5000;\n",
        full_path="DIXUI/src/api/appConfig.ts",
        file_type=".ts",
        verified_100pct=True,
        is_100pct_confirmed=1,
        materialize_to_disk=True,
    )
    db.upsert_confirmed_master_file(
        "dixui",
        "Root/package.json",
        '{\n  "name": "dix-ui",\n  "version": "1.0.0"\n}\n',
        full_path="DIXUI/Root/package.json",
        file_type=".json",
        verified_100pct=True,
        is_100pct_confirmed=1,
        materialize_to_disk=True,
    )
    db.upsert_confirmed_master_file(
        "mock-ipa",
        "src/server.ts",
        "import http from 'node:http';\nexport const port = 3001;\n",
        full_path="MockInsuranceProviderAdapter/src/server.ts",
        file_type=".ts",
        verified_100pct=True,
        is_100pct_confirmed=1,
        materialize_to_disk=True,
    )

    # Also seed an unconfirmed VFS draft file for `dixui` to verify fallback reading in Monaco
    with db.get_connection() as conn:
        conn.execute(
            """
            INSERT INTO projects (
                id, name, bundle_id, bundle_name, part_number, total_parts,
                part_file_name, status, created_at, updated_at
            ) VALUES ('proj_dix_draft', 'DIXUI_impact_part1', 'bundle_dixui_impact', 'DIXUI_impact',
                1, 1, 'DIXUI_impact_part1.md', 'active', '2026-12-30T12:00:00Z', '2026-12-30T12:00:00Z');
            """
        )
        conn.execute(
            """
            INSERT INTO vfs_files (
                project_id, path, normalized_path, ext, content,
                start_md_line, end_md_line, expected_lines, actual_lines,
                expected_chars, actual_chars, tag_status, updated_at
            ) VALUES (
                'proj_dix_draft', 'DIXUI/src/draftFile.ts', 'DIXUI/src/draftFile.ts', '.ts',
                'export const draftOnly = 42;\n', 1, 5, 1, 1, 29, 29,
                'metric_mismatch', '2026-12-30T12:00:00Z'
            );
            """
        )
        conn.commit()

    app = FastAPI()
    app.include_router(platform_registry.router)
    with TestClient(app) as client:
        yield client, tmp_path
    db.close_thread_connection()


def test_sandbox_materialize_read_edit_reset_promote_and_traversal_guard(sandbox_query_client):
    client, tmp_path = sandbox_query_client

    # 1. Materialize `dixui` into `_sandbox/dixui`
    r_mat = client.post("/api/platform/projects/dixui/sandbox/materialize", json={})
    assert r_mat.status_code == 200
    mat = r_mat.json()
    assert mat["sandbox_rel"] == "_sandbox/dixui"
    assert mat["materialized_count"] == 2
    assert mat["confirmed_count"] == 2
    sandbox_file = tmp_path / "_sandbox" / "dixui" / "src" / "api" / "appConfig.ts"
    assert sandbox_file.is_file()
    assert "API_URL" in sandbox_file.read_text(encoding="utf-8")

    # 2. Read file content for Monaco
    r_get = client.get("/api/platform/projects/dixui/files/content?normalized_path=src/api/appConfig.ts")
    assert r_get.status_code == 200
    gdata = r_get.json()
    assert gdata["has_content"] is True
    assert gdata["source"] == "master"
    assert gdata["is_100pct_confirmed"] is True
    assert gdata["has_diff"] is False
    assert gdata["sandbox_rel_path"] == "_sandbox/dixui/src/api/appConfig.ts"

    # 3. Edit & save inside `_sandbox/dixui` without overwriting Master yet
    edited_src = "export const API_URL = 'https://staging.example.com';\nexport const TIMEOUT_MS = 9000;\n"
    r_save = client.put(
        "/api/platform/projects/dixui/files/content",
        json={"normalized_path": "src/api/appConfig.ts", "content": edited_src, "promote_to_master": False},
    )
    assert r_save.status_code == 200
    sdata = r_save.json()
    assert sdata["saved"] is True
    assert sdata["has_diff"] is True
    assert sdata["promoted_to_master"] is False
    assert sandbox_file.read_text(encoding="utf-8") == edited_src

    # Re-materializing without `force_overwrite` preserves the local `_sandbox` edit and marks `sandbox_dirty`
    r_mat2 = client.post("/api/platform/projects/dixui/sandbox/materialize", json={"force_overwrite": False})
    app_cfg_item = next(x for x in r_mat2.json()["files"] if x["normalized_path"] == "src/api/appConfig.ts")
    assert app_cfg_item["sandbox_dirty"] is True

    # 4. Reset `_sandbox` copy back from Master
    r_reset = client.get(
        "/api/platform/projects/dixui/files/content?normalized_path=src/api/appConfig.ts&reset_from_master=true"
    )
    assert r_reset.status_code == 200
    assert r_reset.json()["has_diff"] is False
    assert "api.example.com" in r_reset.json()["content"]

    # 5. Promote edited `_sandbox` copy to Master
    r_prom = client.put(
        "/api/platform/projects/dixui/files/content",
        json={"normalized_path": "src/api/appConfig.ts", "content": edited_src, "promote_to_master": True},
    )
    assert r_prom.status_code == 200
    assert r_prom.json()["promoted_to_master"] is True
    assert r_prom.json()["has_diff"] is False
    assert db.get_master_file("dixui", "src/api/appConfig.ts")["content"] == edited_src

    # 6. Draft VFS fallback works for unconfirmed files
    r_draft = client.get("/api/platform/projects/dixui/files/content?normalized_path=src/draftFile.ts")
    assert r_draft.status_code == 200
    assert r_draft.json()["has_content"] is True
    assert r_draft.json()["source"] == "vfs_draft"
    assert "draftOnly = 42" in r_draft.json()["content"]

    # 7. Path traversal is strictly blocked
    r_bad = client.get("/api/platform/projects/dixui/files/content?normalized_path=../../etc/passwd")
    assert r_bad.status_code == 400


def test_adhoc_sql_and_structured_queries_enforce_readonly(sandbox_query_client):
    client, _ = sandbox_query_client

    # 1. Read-only SELECT across all platforms
    r_sql = client.post(
        "/api/platform/query",
        json={
            "sql": (
                "SELECT platform_project_id, normalized_path, file_type, verified_lines "
                "FROM platform_master_files WHERE is_100pct_confirmed = 1 ORDER BY platform_project_id, normalized_path"
            )
        },
    )
    assert r_sql.status_code == 200
    qdata = r_sql.json()
    assert qdata["mode"] == "sql"
    assert qdata["columns"] == ["platform_project_id", "normalized_path", "file_type", "verified_lines"]
    assert qdata["row_count"] == 3
    assert [r["normalized_path"] for r in qdata["rows"]] == [
        "Root/package.json",
        "src/api/appConfig.ts",
        "src/server.ts",
    ]

    # 2. CTE (`WITH ... SELECT`) query works
    r_cte = client.post(
        "/api/platform/query",
        json={
            "sql": (
                "WITH counts AS (SELECT platform_project_id, COUNT(*) AS cnt FROM platform_master_files GROUP BY platform_project_id) "
                "SELECT * FROM counts ORDER BY cnt DESC;"
            )
        },
    )
    assert r_cte.status_code == 200
    assert r_cte.json()["rows"][0]["platform_project_id"] == "dixui"
    assert r_cte.json()["rows"][0]["cnt"] == 2

    # 3. Structured multi-attribute filter & sort query
    r_struct = client.post(
        "/api/platform/query",
        json={"platform_id": "dixui", "ext": ".ts", "sort_by": "bytes", "sort_dir": "desc"},
    )
    assert r_struct.status_code == 200
    sdata = r_struct.json()
    assert sdata["mode"] == "structured"
    assert sdata["row_count"] == 1
    assert sdata["rows"][0]["normalized_path"] == "src/api/appConfig.ts"

    # 4. Mutations, DDL, PRAGMA, and multi-statements are strictly rejected (HTTP 400)
    for forbidden in [
        "DELETE FROM platform_master_files",
        "UPDATE platform_projects SET display_name = 'hacked'",
        "DROP TABLE platform_projects",
        "PRAGMA table_info(platform_projects)",
        "SELECT 1; DELETE FROM platform_projects",
    ]:
        r_forb = client.post("/api/platform/query", json={"sql": forbidden})
        assert r_forb.status_code == 400, f"Expected 400 for: {forbidden}"
