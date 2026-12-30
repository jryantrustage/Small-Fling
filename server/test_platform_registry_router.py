import copy
import hashlib
import sys
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

SERVER_DIR = Path(__file__).resolve().parent
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

import db  # noqa: E402
import main as server_main  # noqa: E402
from routers import platform_registry  # noqa: E402
from services import master_registry_service as mrs  # noqa: E402
from services import part_skip_service as skip_svc  # noqa: E402
from services import state  # noqa: E402


@pytest.fixture
def api_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    test_db_path = tmp_path / "rehydrate_platform_api_test.db"
    monkeypatch.setattr(db, "DB_PATH", test_db_path)
    db.close_thread_connection()
    db.init_db()

    orig_mp = copy.deepcopy(state.multipart_bundle_state)
    orig_tel = copy.deepcopy(state.latest_telemetry)
    orig_ws = dict(getattr(state, "analyzer_workspaces", {}) or {})
    orig_cur = state.get_current_project_id()

    state.multipart_bundle_state.clear()
    state.analyzer_workspaces = {}

    # Mount the real router on a lightweight TestClient app (without spawning device background loops)
    test_app = FastAPI()
    test_app.include_router(platform_registry.router)

    yield TestClient(test_app), tmp_path

    state.multipart_bundle_state.clear()
    state.multipart_bundle_state.update(orig_mp)
    state.latest_telemetry.clear()
    state.latest_telemetry.update(orig_tel)
    state.analyzer_workspaces = orig_ws
    if orig_cur:
        state.CURRENT_PROJECT_ID = orig_cur
    db.close_thread_connection()


def test_platform_registry_router_registered_in_main_app():
    openapi_paths = set((server_main.app.openapi().get("paths") or {}).keys())
    assert "/api/platform/projects" in openapi_paths
    assert "/api/platform/projects/{platform_id}/files" in openapi_paths
    assert "/api/platform/scans/{scan_id}/diff" in openapi_paths
    assert "/api/platform/projects/{platform_id}/files/override-skip" in openapi_paths
    assert "/api/platform/export-manifest" in openapi_paths


def test_platform_registry_all_four_endpoints_e2e(api_client):
    client, tmp_path = api_client

    # 1. Seed 3 master files in `insurance-app`: 2 confirmed, 1 unconfirmed draft
    unchanged_src = "export interface Quote {\n  id: string;\n  total: number;\n}"
    modified_v1_src = "export const taxRate = 0.05;\nexport const fee = 10;"
    draft_src = "export const draft = true;"

    m_unchanged = db.upsert_confirmed_master_file(
        "insurance-app",
        "src/types/Quote.ts",
        unchanged_src,
        full_path="InsuranceApp/src/types/Quote.ts",
        declared_lines=4,
        declared_bytes=len(unchanged_src.encode("utf-8")),
        declared_chars=len(unchanged_src),
        verified_100pct=True,
        source_bundle_id="bundle_seed",
        source_project_id="proj_seed",
    )
    m_modified = db.upsert_confirmed_master_file(
        "insurance-app",
        "src/utils/rates.ts",
        modified_v1_src,
        full_path="InsuranceApp/src/utils/rates.ts",
        declared_lines=2,
        declared_bytes=len(modified_v1_src.encode("utf-8")),
        declared_chars=len(modified_v1_src),
        verified_100pct=True,
        source_bundle_id="bundle_seed",
        source_project_id="proj_seed",
    )
    db.upsert_confirmed_master_file(
        "insurance-app",
        "src/draft.ts",
        draft_src,
        full_path="InsuranceApp/src/draft.ts",
        declared_lines=1,
        declared_bytes=len(draft_src.encode("utf-8")),
        declared_chars=len(draft_src),
        verified_100pct=False,
        source_bundle_id="bundle_seed",
        source_project_id="proj_seed",
    )

    # 2. Create a scan part project and ingest Scan #1 with 1 unchanged, 1 modified, 1 new file
    proj = db.create_project(
        "InsuranceApp_impact_part1.md",
        description="Part 1",
        target_total_lines=120,
        bundle_id="bundle_ia_api_test",
        bundle_name="InsuranceApp_impact",
        part_number=1,
        total_parts=1,
        part_file_name="InsuranceApp_impact_part1.md",
    )
    pid = proj["id"]
    state.CURRENT_PROJECT_ID = pid

    scan1_res = mrs.ingest_map_scan_and_classify(
        bundle_id="bundle_ia_api_test",
        bundle_name="InsuranceApp_impact",
        map_file_name="InsuranceApp_impact_map.md",
        hydrated_parts=[
            {
                "part_number": 1,
                "project_id": pid,
                "file_name": "InsuranceApp_impact_part1.md",
                "files_in_part": 3,
                "declared_lines": 100,
                "part_size_bytes": 900,
                "declared_chars": 900,
                "directory_structure": {
                    "file_ranges": [
                        {"file_number": 1, "path": "InsuranceApp/src/types/Quote.ts", "start_line": 3, "end_line": 12},
                        {"file_number": 2, "path": "InsuranceApp/src/utils/rates.ts", "start_line": 16, "end_line": 32},
                        {"file_number": 3, "path": "InsuranceApp/src/services/policy.ts", "start_line": 36, "end_line": 60},
                    ]
                },
                "codescan_index": [
                    {
                        "file_number": 1,
                        "path": "InsuranceApp/src/types/Quote.ts",
                        "normalized_path": "InsuranceApp/src/types/Quote.ts",
                        "short_name": "Quote.ts",
                        "type": ".ts",
                        "start_line": 3,
                        "end_line": 12,
                        "lines": 4,
                        "size": len(unchanged_src.encode("utf-8")),
                        "bytes": len(unchanged_src.encode("utf-8")),
                        "chars": len(unchanged_src),
                    },
                    {
                        "file_number": 2,
                        "path": "InsuranceApp/src/utils/rates.ts",
                        "normalized_path": "InsuranceApp/src/utils/rates.ts",
                        "short_name": "rates.ts",
                        "type": ".ts",
                        "start_line": 16,
                        "end_line": 32,
                        "lines": 7,  # +5 lines delta
                        "size": len(modified_v1_src.encode("utf-8")) + 120,  # +120 bytes delta
                        "bytes": len(modified_v1_src.encode("utf-8")) + 120,
                        "chars": len(modified_v1_src) + 120,  # +120 chars delta
                    },
                    {
                        "file_number": 3,
                        "path": "InsuranceApp/src/services/policy.ts",
                        "normalized_path": "InsuranceApp/src/services/policy.ts",
                        "short_name": "policy.ts",
                        "type": ".ts",
                        "start_line": 36,
                        "end_line": 60,
                        "lines": 20,
                        "size": 520,
                        "bytes": 520,
                        "chars": 520,
                    },
                ],
            }
        ],
    )
    scan1_id = scan1_res["scan_id"]
    assert scan1_id

    # --- ENDPOINT 1: GET /api/platform/projects ---
    r_projs = client.get("/api/platform/projects")
    assert r_projs.status_code == 200
    body_projs = r_projs.json()
    assert body_projs["status"] == "ok"
    assert body_projs["count"] == 7
    by_id = {p["platform_project_id"]: p for p in body_projs["projects"]}
    assert set(by_id.keys()) == {
        "insurance-provider-adapter",
        "common-ui",
        "astro-ui",
        "insurance-app",
        "life-product-config",
        "mock-ipa",
        "entity-upgrader",
    }
    ia = by_id["insurance-app"]
    assert ia["total_master_files"] == 3
    assert ia["confirmed_100pct_count"] == 2
    assert ia["total_lines"] == 4 + 2 + 1
    assert ia["total_bytes"] == len(unchanged_src.encode("utf-8")) + len(modified_v1_src.encode("utf-8")) + len(draft_src.encode("utf-8"))
    assert ia["last_scan_at"] is not None
    assert ia["latest_scan_summary"]["scan_id"] == scan1_id
    assert ia["latest_scan_summary"]["unchanged_skipped"] == 1
    assert ia["latest_scan_summary"]["modified"] == 1
    assert ia["latest_scan_summary"]["new"] == 1

    # Unscanned project still has zeroed latest_scan_summary
    assert by_id["astro-ui"]["total_master_files"] == 0
    assert by_id["astro-ui"]["last_scan_at"] is None
    assert by_id["astro-ui"]["latest_scan_summary"]["unchanged_skipped"] == 0

    # --- ENDPOINT 2: GET /api/platform/projects/{platform_id}/files ---
    # 2a. status=all -> 4 cumulative files (3 master + 1 new from scan1)
    r_all = client.get("/api/platform/projects/insurance-app/files")
    assert r_all.status_code == 200
    files_all = r_all.json()["files"]
    assert len(files_all) == 4
    f_by_path = {f["normalized_path"]: f for f in files_all}
    quote_f = f_by_path["src/types/Quote.ts"]
    assert quote_f["dir_path"] == "src/types"
    assert quote_f["ext"] == ".ts"
    assert quote_f["verified_lines"] == 4
    assert quote_f["verified_bytes"] == len(unchanged_src.encode("utf-8"))
    assert quote_f["verified_chars"] == len(unchanged_src)
    assert quote_f["is_100pct_confirmed"] is True
    assert quote_f["last_change_status"] == "unchanged_master_match"
    assert quote_f["auto_skipped"] is True
    assert quote_f["confirmed_at"] is not None

    # 2b. Filter by status
    assert [f["normalized_path"] for f in client.get("/api/platform/projects/insurance-app/files?status=confirmed").json()["files"]] == [
        "src/types/Quote.ts",
        "src/utils/rates.ts",
    ]
    assert [f["normalized_path"] for f in client.get("/api/platform/projects/insurance-app/files?status=modified").json()["files"]] == [
        "src/utils/rates.ts",
    ]
    assert [f["normalized_path"] for f in client.get("/api/platform/projects/insurance-app/files?status=new").json()["files"]] == [
        "src/services/policy.ts",
    ]
    assert [f["normalized_path"] for f in client.get("/api/platform/projects/insurance-app/files?status=auto_skipped").json()["files"]] == [
        "src/types/Quote.ts",
    ]

    # 2c. Filter by search + scan_id
    r_search = client.get(f"/api/platform/projects/insurance-app/files?search=rates&scan_id={scan1_id}")
    assert r_search.status_code == 200
    assert [f["normalized_path"] for f in r_search.json()["files"]] == ["src/utils/rates.ts"]

    # 2d. Validation errors
    assert client.get("/api/platform/projects/insurance-app/files?status=bogus").status_code == 400
    assert client.get("/api/platform/projects/does-not-exist/files").status_code == 404

    # --- ENDPOINT 3: GET /api/platform/scans/{scan_id}/diff ---
    r_diff = client.get(f"/api/platform/scans/{scan1_id}/diff")
    assert r_diff.status_code == 200
    diff_body = r_diff.json()
    assert diff_body["scan_id"] == scan1_id
    assert diff_body["summary"]["unchanged_skipped"] == 1
    assert diff_body["summary"]["modified"] == 1
    assert diff_body["summary"]["new"] == 1
    assert len(diff_body["files"]) == 3
    assert len(diff_body["modified_files"]) == 1

    mod_entry = diff_body["modified_files"][0]
    assert mod_entry["normalized_path"] == "src/utils/rates.ts"
    assert mod_entry["master_lines"] == 2
    assert mod_entry["scan_lines"] == 7
    assert mod_entry["lines_delta"] == 5
    assert mod_entry["bytes_delta"] == 120
    assert mod_entry["chars_delta"] == 120
    assert set(mod_entry["changed_attributes"]) == {"lines", "bytes", "chars"}

    unch_entry = next(f for f in diff_body["files"] if f["normalized_path"] == "src/types/Quote.ts")
    assert unch_entry["lines_delta"] == 0
    assert unch_entry["bytes_delta"] == 0
    assert unch_entry["chars_delta"] == 0
    assert unch_entry["auto_skipped"] is True

    assert client.get("/api/platform/scans/scan_unknown_999/diff").status_code == 404

    # --- ENDPOINT 4A: POST override-skip (force_recapture=True) ---
    # Before override, G3 plans a skip jump over Quote.ts (L3..L12)
    proj_before = db.get_project(pid)
    plan_before = skip_svc.plan_skip_jump_from_line(1, project=proj_before, target_total_lines=100)
    assert plan_before is not None and plan_before["should_skip"] is True

    r_unskip = client.post(
        "/api/platform/projects/insurance-app/files/override-skip",
        json={
            "normalized_path": "src/types/Quote.ts",
            "project_id": pid,
            "force_recapture": True,
        },
    )
    assert r_unskip.status_code == 200
    unskip_body = r_unskip.json()
    assert unskip_body["action"] == "force_recapture_unskipped"
    assert unskip_body["updated_entry"]["skipped"] is False
    assert unskip_body["updated_entry"]["auto_skipped_master"] is False
    assert unskip_body["updated_entry"]["force_recapture"] is True
    assert unskip_body["audits_updated"] >= 1

    # Verify SQLite codescan_index & directory_structure updated AND G3 will now capture Quote.ts!
    proj_after = db.get_project(pid)
    quote_idx = next(e for e in proj_after["codescan_index"] if e["short_name"] == "Quote.ts")
    assert quote_idx["skipped"] is False
    assert quote_idx["auto_skipped_master"] is False
    assert proj_after["directory_structure"]["file_ranges"][0]["skipped"] is False
    assert skip_svc.plan_skip_jump_from_line(1, project=proj_after, target_total_lines=100) is None

    # Audit row now reflects auto_skipped=False in GET /files
    r_after_unskip = client.get(f"/api/platform/projects/insurance-app/files?search=Quote&scan_id={scan1_id}")
    assert r_after_unskip.json()["files"][0]["auto_skipped"] is False

    # --- ENDPOINT 4B: POST override-skip (force_recapture=False -> manual promote verified VFS file) ---
    policy_content = "export function loadPolicy(id: string): string {\n  return `POL-${id}`;\n}"
    unverified_content = "export const bad = 1;"
    db.save_vfs_files(
        pid,
        [
            {
                "index": 3,
                "path": "InsuranceApp/src/services/policy.ts",
                "normalized_path": "InsuranceApp/src/services/policy.ts",
                "ext": ".ts",
                "content": policy_content,
                "expected_lines": 3,
                "actual_lines": 3,
                "expected_size": len(policy_content.encode("utf-8")),
                "actual_size": len(policy_content.encode("utf-8")),
                "expected_chars": len(policy_content),
                "actual_chars": len(policy_content),
                "markers_paired": True,
                "lines_matches": True,
                "size_matches": True,
                "chars_matches": True,
                "all_metrics_match": True,
                "tag_status": "verified",
            },
            {
                "index": 4,
                "path": "InsuranceApp/src/services/unverified.ts",
                "normalized_path": "InsuranceApp/src/services/unverified.ts",
                "ext": ".ts",
                "content": unverified_content,
                "expected_lines": 1,
                "actual_lines": 1,
                "expected_size": 999,
                "actual_size": len(unverified_content.encode("utf-8")),
                "markers_paired": True,
                "lines_matches": True,
                "size_matches": False,
                "chars_matches": True,
                "all_metrics_match": False,
                "tag_status": "mismatch",
            },
        ],
    )

    # Unverified VFS file rejected with 400 unless force_confirm=True
    r_bad_promo = client.post(
        "/api/platform/projects/insurance-app/files/override-skip",
        json={
            "normalized_path": "src/services/unverified.ts",
            "project_id": pid,
            "force_recapture": False,
        },
    )
    assert r_bad_promo.status_code == 400

    # Verified VFS file promotes cleanly into platform_master_files & master_repo on disk!
    r_promo = client.post(
        "/api/platform/projects/insurance-app/files/override-skip",
        json={
            "normalized_path": "src/services/policy.ts",
            "project_id": pid,
            "force_recapture": False,
        },
    )
    assert r_promo.status_code == 200
    promo_body = r_promo.json()
    assert promo_body["action"] == "manually_promoted_to_master"
    mf = promo_body["master_file"]
    assert mf["platform_project_id"] == "insurance-app"
    assert mf["normalized_path"] == "src/services/policy.ts"
    assert mf["is_100pct_confirmed"] is True
    assert mf["content_sha256"] == hashlib.sha256(policy_content.encode("utf-8")).hexdigest()
    assert mf["verified_lines"] == 3
    assert mf["verified_bytes"] == len(policy_content.encode("utf-8"))
    assert mf["verified_chars"] == len(policy_content)
    assert mf["last_verified_scan_id"] == scan1_id
    disk_p = Path(mf["master_disk_path"])
    assert disk_p.is_file()
    assert disk_p == (tmp_path / "master_repo" / "insurance-app" / "src" / "services" / "policy.ts").resolve()
    assert disk_p.read_text(encoding="utf-8") == policy_content

    # GET /api/platform/projects now reflects 4 master files and 3 confirmed!
    ia_after = next(p for p in client.get("/api/platform/projects").json()["projects"] if p["platform_project_id"] == "insurance-app")
    assert ia_after["total_master_files"] == 4
    assert ia_after["confirmed_100pct_count"] == 3


def test_export_acquired_manifest_service_and_rest_endpoint(api_client):
    import json
    import re
    from datetime import datetime, timezone

    client, _ = api_client

    # Seed confirmed + unconfirmed files across multiple platforms, including paths with
    # drive letters, Projects/<repo>/, DevCode/<repo>/, and <repo>/ prefixes to test normalization.
    clean_src = "export const clean = 1;\n"
    win_proj_src = "export const zLast = 2;\nexport const extra = 3;\n"
    repo_prefixed_src = "export const mid = true;\n"
    draft_src = "export const draftUnconfirmed = 0;\n"
    devcode_src = "export function mockHandler() { return 200; }\n"

    db.upsert_confirmed_master_file(
        "insurance-app",
        "src/clean.ts",
        clean_src,
        verified_lines=1,
        verified_bytes=len(clean_src.encode("utf-8")),
        verified_chars=len(clean_src),
        verified_100pct=True,
        confirmed_at="2026-12-29T10:00:00Z",
    )
    db.upsert_confirmed_master_file(
        "insurance-app",
        "src/draft_only.ts",
        draft_src,
        declared_lines=1,
        declared_bytes=len(draft_src.encode("utf-8")),
        declared_chars=len(draft_src),
        verified_100pct=False,
    )

    # Insert rows directly to simulate legacy stored paths with Windows drive / Projects / DevCode / <repo> prefixes
    with db.get_connection() as conn:
        conn.execute(
            """
            INSERT INTO platform_master_files (
                master_file_id, platform_project_id, normalized_path, full_path, file_name, dir_path,
                file_type, declared_lines, declared_bytes, declared_chars,
                verified_lines, verified_bytes, verified_chars,
                content, content_sha256, master_disk_path,
                verified_100pct, is_100pct_confirmed, confirmed_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                "mf_win_proj",
                "insurance-app",
                r"C:\Projects\InsuranceApp\src\z_last.ts",
                r"C:\Projects\InsuranceApp\src\z_last.ts",
                "z_last.ts",
                "src",
                ".ts",
                2,
                len(win_proj_src.encode("utf-8")),
                len(win_proj_src),
                2,
                len(win_proj_src.encode("utf-8")),
                len(win_proj_src),
                win_proj_src,
                hashlib.sha256(win_proj_src.encode("utf-8")).hexdigest(),
                "",
                1,
                1,
                "2026-12-29T11:00:00Z",
                "2026-12-29T11:00:00Z",
            ),
        )
        conn.execute(
            """
            INSERT INTO platform_master_files (
                master_file_id, platform_project_id, normalized_path, full_path, file_name, dir_path,
                file_type, declared_lines, declared_bytes, declared_chars,
                verified_lines, verified_bytes, verified_chars,
                content, content_sha256, master_disk_path,
                verified_100pct, is_100pct_confirmed, confirmed_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                "mf_repo_pfx",
                "insurance-app",
                "InsuranceApp/src/m_mid.ts",
                "InsuranceApp/src/m_mid.ts",
                "m_mid.ts",
                "src",
                ".ts",
                1,
                len(repo_prefixed_src.encode("utf-8")),
                len(repo_prefixed_src),
                1,
                len(repo_prefixed_src.encode("utf-8")),
                len(repo_prefixed_src),
                repo_prefixed_src,
                hashlib.sha256(repo_prefixed_src.encode("utf-8")).hexdigest(),
                "",
                1,
                1,
                "2026-12-29T10:30:00Z",
                "2026-12-29T10:30:00Z",
            ),
        )
        conn.execute(
            """
            INSERT INTO platform_master_files (
                master_file_id, platform_project_id, normalized_path, full_path, file_name, dir_path,
                file_type, declared_lines, declared_bytes, declared_chars,
                verified_lines, verified_bytes, verified_chars,
                content, content_sha256, master_disk_path,
                verified_100pct, is_100pct_confirmed, confirmed_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                "mf_devcode",
                "mock-ipa",
                "DevCode/MockInsuranceProviderAdapter/src/a_handler.ts",
                "DevCode/MockInsuranceProviderAdapter/src/a_handler.ts",
                "a_handler.ts",
                "src",
                ".ts",
                1,
                len(devcode_src.encode("utf-8")),
                len(devcode_src),
                1,
                len(devcode_src.encode("utf-8")),
                len(devcode_src),
                devcode_src,
                hashlib.sha256(devcode_src.encode("utf-8")).hexdigest(),
                "",
                1,
                1,
                "2026-12-29T12:00:00Z",
                "2026-12-29T12:00:00Z",
            ),
        )
        conn.commit()

    # 1. Default JSON preview across all 7 platforms (`confirmed_only=true`, `include_sha256=true`, `download=false`)
    r_all = client.get("/api/platform/export-manifest")
    assert r_all.status_code == 200
    assert "content-disposition" not in {k.lower() for k in r_all.headers.keys()}
    m = r_all.json()

    assert m["schemaVersion"] == "1.0"
    assert m["generatedBy"] == "Small-Fling (Rehydrate)"
    assert m["exportedAt"].endswith("Z")
    assert m["confirmedOnly"] is True
    assert m["totalProjects"] == 7
    assert m["totalFiles"] == 4  # excludes draft_only.ts!
    assert m["totalLines"] == 1 + 2 + 1 + 1
    assert m["totalBytes"] == (
        len(clean_src.encode("utf-8"))
        + len(win_proj_src.encode("utf-8"))
        + len(repo_prefixed_src.encode("utf-8"))
        + len(devcode_src.encode("utf-8"))
    )

    # Project keys sorted strictly alphabetically
    proj_keys = list(m["projects"].keys())
    assert proj_keys == sorted(proj_keys)
    assert proj_keys == [
        "astro-ui",
        "common-ui",
        "entity-upgrader",
        "insurance-app",
        "insurance-provider-adapter",
        "life-product-config",
        "mock-ipa",
    ]

    ia_proj = m["projects"]["insurance-app"]
    assert ia_proj["platformId"] == "insurance-app"
    assert ia_proj["displayName"] == "Insurance App"
    assert "InsuranceApp" in ia_proj["aliases"]
    assert ia_proj["fileCount"] == 3

    # File keys sorted strictly alphabetically & normalized to POSIX project-relative paths
    ia_file_keys = list(ia_proj["files"].keys())
    assert ia_file_keys == ["src/clean.ts", "src/m_mid.ts", "src/z_last.ts"]
    assert "normalized_path" not in ia_proj["files"]["src/clean.ts"]
    assert ia_proj["files"]["src/clean.ts"]["sha256"] == hashlib.sha256(clean_src.encode("utf-8")).hexdigest()
    assert ia_proj["files"]["src/clean.ts"]["confirmedAt"] == "2026-12-29T10:00:00Z"

    # Retained `normalized_path` whenever it differed from `relative_path`
    assert ia_proj["files"]["src/z_last.ts"]["normalized_path"] == r"C:\Projects\InsuranceApp\src\z_last.ts"
    assert ia_proj["files"]["src/z_last.ts"]["lines"] == 2
    assert ia_proj["files"]["src/m_mid.ts"]["normalized_path"] == "InsuranceApp/src/m_mid.ts"

    mock_proj = m["projects"]["mock-ipa"]
    assert list(mock_proj["files"].keys()) == ["src/a_handler.ts"]
    assert mock_proj["files"]["src/a_handler.ts"]["normalized_path"] == "DevCode/MockInsuranceProviderAdapter/src/a_handler.ts"

    # 2. `confirmed_only=false` + `include_sha256=false` + comma-separated `platform_id`
    r_unconf = client.get(
        "/api/platform/export-manifest?platform_id=mock-ipa,insurance-app&confirmed_only=false&include_sha256=false"
    )
    assert r_unconf.status_code == 200
    m2 = r_unconf.json()
    assert m2["confirmedOnly"] is False
    assert list(m2["projects"].keys()) == ["insurance-app", "mock-ipa"]
    assert m2["projects"]["insurance-app"]["fileCount"] == 4
    assert "src/draft_only.ts" in m2["projects"]["insurance-app"]["files"]
    assert "sha256" not in m2["projects"]["insurance-app"]["files"]["src/clean.ts"]

    # 3. Repeatable `platform_id` query param
    r_rep = client.get("/api/platform/export-manifest?platform_id=common-ui&platform_id=mock-ipa")
    assert r_rep.status_code == 200
    assert list(r_rep.json()["projects"].keys()) == ["common-ui", "mock-ipa"]

    # 4. Unknown `platform_id` returns 404
    assert client.get("/api/platform/export-manifest?platform_id=no-such-repo").status_code == 404

    # 5. `download=true` returns attachment Content-Disposition header & valid JSON body
    today_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    r_dl_all = client.get("/api/platform/export-manifest?download=true")
    assert r_dl_all.status_code == 200
    assert r_dl_all.headers["content-type"].startswith("application/json")
    assert (
        r_dl_all.headers["content-disposition"]
        == f'attachment; filename="rehydrate_acquired_manifest_all_{today_utc}.json"'
    )
    assert json.loads(r_dl_all.text)["totalFiles"] == 4

    r_dl_one = client.get("/api/platform/export-manifest?platform_id=insurance-app&download=true")
    assert r_dl_one.status_code == 200
    assert (
        r_dl_one.headers["content-disposition"]
        == f'attachment; filename="rehydrate_acquired_manifest_insurance-app_{today_utc}.json"'
    )
    assert re.match(r'^attachment; filename="rehydrate_acquired_manifest_insurance-app_\d{4}-\d{2}-\d{2}\.json"$', r_dl_one.headers["content-disposition"])

