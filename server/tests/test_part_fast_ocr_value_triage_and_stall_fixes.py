"""
End-to-end verification tests for:
  1. Fast dark-mode batched monospace OCR (`part_fast_ocr_engine.py`) & `_map.md` boundary locking.
  2. File-Type Swarm Profile routing & Low-Value / Non-Reproducible File Triage Alerts
     (`file_value_triage_service.py` + REST endpoints).
  3. Upgraded `file_verification_swarm.py` (no broken `scan_frame_with_rapidocr` import,
     no off-by-2 `startLine` false mismatch, no 0-byte empty sandbox overwrite on unscanned
     files, and specialized per-file-type post-processing & syntax validation across
     `.json`, `.ts`, `.yml`, `.ps1`).
  4. Bundle map snapshot quality ranking & alias deduplication (`bundle_map_parser.py`).
  5. Non-blocking fast Postgres reachability check (`session_db_manager.resolve_backend`).
"""

from __future__ import annotations

import copy
import json
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

import pytest
from fastapi.testclient import TestClient

SERVER_DIR = Path(__file__).resolve().parents[1]
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

import config
import db
import main as server_main
from services import state
from services.bundle_map_parser import list_bundle_map_summaries
from services.file_value_triage_service import (
    assess_file_reproduction_value,
    evaluate_files_value_triage,
    resolve_file_type_swarm_profile,
)
from services.file_verification_swarm import (
    _extract_file_code_body,
    _run_filetype_specialist_agent_sync,
    file_verification_swarm,
)
from services.map_driven_workflow_service import persist_bundle_map_to_session_db
from services.part_fast_ocr_engine import build_map_boundary_lookup, _normalize_codescan_wrapper_with_map
from services.session_db_manager import SessionDBManager, session_db_manager
from services.session_manager import (
    DEFAULT_SESSION_ID,
    reset_current_session_id,
    session_manager,
    set_current_session_id,
)


@pytest.fixture
def isolated_env(tmp_path):
    orig_db_path = db.DB_PATH
    orig_frames_dir = state.FRAMES_DIR
    orig_storage_dir = config.STORAGE_DIR
    orig_data_dir = config.DATA_DIR
    orig_all_dirs = list(db.ALL_FRAMES_DIRS)
    orig_dag = copy.deepcopy(state.dag_state)
    orig_tel = copy.deepcopy(state.latest_telemetry)
    orig_mp = copy.deepcopy(state.multipart_bundle_state)
    orig_captured = copy.deepcopy(state.captured_frames)
    orig_doc = copy.deepcopy(state.document_lines)

    db.close_all_connections()
    session_db_manager.close_all()

    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    frames_dir = tmp_path / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    storage_dir = tmp_path / "storage"
    storage_dir.mkdir(parents=True, exist_ok=True)

    db.DB_PATH = data_dir / "test_fixes.db"
    config.DATA_DIR = data_dir
    state.FRAMES_DIR = frames_dir
    config.STORAGE_DIR = storage_dir
    db.ALL_FRAMES_DIRS[:] = [frames_dir]
    db.init_db()

    tok = set_current_session_id(DEFAULT_SESSION_ID)
    try:
        state.captured_frames.clear()
        state.document_lines.clear()
        state.reset_multipart_and_codescan_state(persist_trace=False)
    finally:
        reset_current_session_id(tok)

    try:
        yield {"tmp_path": tmp_path, "data_dir": data_dir, "frames_dir": frames_dir, "storage_dir": storage_dir}
    finally:
        tok2 = set_current_session_id(DEFAULT_SESSION_ID)
        try:
            state.captured_frames.clear()
            state.captured_frames.update(orig_captured)
            state.document_lines.clear()
            state.document_lines.update(orig_doc)
            state.dag_state.clear()
            state.dag_state.update(orig_dag)
            state.latest_telemetry.clear()
            state.latest_telemetry.update(orig_tel)
            state.multipart_bundle_state.clear()
            state.multipart_bundle_state.update(orig_mp)
        finally:
            reset_current_session_id(tok2)

        db.close_all_connections()
        session_db_manager.close_all()
        db.DB_PATH = orig_db_path
        config.DATA_DIR = orig_data_dir
        state.FRAMES_DIR = orig_frames_dir
        config.STORAGE_DIR = orig_storage_dir
        db.ALL_FRAMES_DIRS[:] = orig_all_dirs


def test_file_type_swarm_profiles_and_value_triage_alerts():
    """Verifies specialized profile routing and alerts across CommonUI, Mock, Matrix & InsuranceApp patterns."""
    assert resolve_file_type_swarm_profile("Repo/.vscode/launch.json")["profile_id"] == "structured_json"
    assert resolve_file_type_swarm_profile("Repo/src/utils/validators.ts")["profile_id"] == "typescript_js"
    assert resolve_file_type_swarm_profile("Repo/pipelines/buildOnPR.yml")["profile_id"] == "indent_sensitive_config"
    assert resolve_file_type_swarm_profile("Repo/pipelines/scripts/npmrcCopy.ps1")["profile_id"] == "shell_devops"
    assert resolve_file_type_swarm_profile("Repo/src/styles.scss")["profile_id"] == "stylesheet"
    assert resolve_file_type_swarm_profile("Repo/src/icons/logo.svg")["profile_id"] == "markup_vector"
    assert resolve_file_type_swarm_profile("Repo/sql/schema.sql")["profile_id"] == "sql_schema"
    assert resolve_file_type_swarm_profile("Repo/README.md")["profile_id"] == "markdown_docs"
    assert resolve_file_type_swarm_profile("Repo/.prettierignore")["profile_id"] == "dotfile_env_plain"
    assert resolve_file_type_swarm_profile("Repo/assets/banner.png")["profile_id"] == "binary_or_non_text"

    sample_map_files = [
        {"file_number": 1, "full_path": "App/src/server.ts", "expected_lines": 90, "expected_bytes": 3000},
        {"file_number": 2, "full_path": "App/package-lock.json", "expected_lines": 7500, "expected_bytes": 245322},
        {"file_number": 3, "full_path": "App/dist/public/assets/index-Cu6Gfhzl.js", "expected_lines": 5, "expected_bytes": 685727},
        {"file_number": 4, "full_path": "App/dist/app.js.map", "expected_lines": 1, "expected_bytes": 120000},
        {"file_number": 5, "full_path": "App/test/Postman/collections/App.postman_collection.json", "expected_lines": 32000, "expected_bytes": 1263727},
        {"file_number": 6, "full_path": "App/src/icons/hugeIcon.svg", "expected_lines": 12, "expected_bytes": 5400},
        {"file_number": 7, "full_path": "App/src/responses/life/lifeHealthQuestionsRaw.json", "expected_lines": 415, "expected_bytes": 15527},
        {"file_number": 8, "full_path": "App/assets/logo.png", "expected_lines": 1, "expected_bytes": 18500},
        {"file_number": 9, "full_path": "App/src/__snapshots__/App.test.tsx.snap", "expected_lines": 180, "expected_bytes": 6400},
        {"file_number": 10, "full_path": "App/src/features/generated/tourManifest.ts", "expected_lines": 4200, "expected_bytes": 287256},
    ]
    report = evaluate_files_value_triage(sample_map_files, bundle_id="bundle_mixed")
    assert report["has_alerts"] is True
    assert report["summary"]["high_value_files"] == 1
    assert report["summary"]["flagged_count"] == 9
    assert report["summary"]["skip_recommended_count"] >= 7
    cats = report["summary"]["category_counts"]
    assert cats["lockfile"] == 1
    assert cats["build_artifact"] == 1  # dist/...js
    assert cats["source_map"] == 1      # dist/...map
    assert cats["postman_or_api_dump"] == 1
    assert cats["svg_icon_asset"] == 1
    assert cats["large_mock_fixture"] == 1
    assert cats["binary_asset"] == 1
    assert cats["test_snapshot"] == 1
    assert cats["generated_code"] == 1

    # Also test content-driven detection (@generated header + embedded base64)
    gen_res = assess_file_reproduction_value(
        {"file_number": 11, "full_path": "App/src/schemaTypes.ts", "expected_lines": 40, "expected_bytes": 1800},
        content_sample="// AUTO-GENERATED FILE — DO NOT EDIT\nexport type Foo = string;\n",
    )
    assert gen_res["should_alert"] is True
    assert gen_res["alert_category"] == "generated_code"

    b64_res = assess_file_reproduction_value(
        {"file_number": 12, "full_path": "App/src/inlineAsset.ts", "expected_lines": 3, "expected_bytes": 1500},
        content_sample='export const img = "data:image/png;base64,' + ("A" * 200) + '";',
    )
    assert b64_res["should_alert"] is True
    assert b64_res["value_tier"] == "non_reproducible"
    assert b64_res["alert_category"] == "embedded_base64_blob"


def test_map_boundary_lock_and_start_line_alignment():
    """Verifies `_map.md` wrapper locking and that `_extract_file_code_body` aligns `startLine` with 0 delta."""
    mf = {
        "file_number": 1,
        "full_path": "MockInsuranceProviderAdapter/.vscode/launch.json",
        "normalized_path": "MockInsuranceProviderAdapter/.vscode/launch.json",
        "file_type": ".json",
        "start_line": 3,
        "end_line": 21,
        "expected_lines": 15,
        "expected_bytes": 340,
        "expected_chars": 340,
    }
    by_line, _ = build_map_boundary_lookup([mf])
    h_txt, h_ok = _normalize_codescan_wrapper_with_map(1, "# 1. 'MockInsuranceProviderAdapter/.vscode/launch.json'", by_line)
    assert h_ok and h_txt == "### 1. `MockInsuranceProviderAdapter/.vscode/launch.json`"

    s_txt, s_ok = _normalize_codescan_wrapper_with_map(3, '<1-- CODESCAN_FILE_START path="Mock..."', by_line)
    assert s_ok and 'startLine="3" endLine="21"' in s_txt

    f_txt, f_ok = _normalize_codescan_wrapper_with_map(4, "```)>", by_line)
    assert f_ok and f_txt == "```json"

    # Verify `_extract_file_code_body` prefers `CODESCAN_FILE_START` line (L3) instead of heading line (L1, off by 2!)
    ordered = [
        (1, "### 1. `MockInsuranceProviderAdapter/.vscode/launch.json`"),
        (2, ""),
        (3, s_txt),
        (4, "```json"),
        (5, "{"),
        (6, '  "version": "0.2.0"'),
        (7, "}"),
        (20, "```"),
        (21, "<!-- CODESCAN_FILE_END -->"),
    ]
    eff_start, eff_end, _attrs, body, has_s, has_e, pairs = _extract_file_code_body(ordered, map_file=mf)
    assert has_s and has_e
    assert eff_start == 3  # Exact match with `_map.md` startLine=3 (not heading line 1!)
    assert eff_end == 21
    assert len(pairs) == 3
    assert '"version": "0.2.0"' in body


def test_filetype_specialist_agents_json_ts_yaml_ps1():
    """Verifies specialized file-type post-processing & syntax validation across JSON, TS, YAML, and PS1."""
    # 1. JSON specialist: fixes `$ (workspaceFolder"` -> `${workspaceFolder}`, colon spacing & validates JSON!
    json_mf = {"full_path": "Repo/.vscode/launch.json", "file_type": ".json", "expected_lines": 5, "expected_bytes": 100}
    json_ocr = {
        "code_body": '{\n  "version": "0.2.0",\n  "cwd": "$ (workspaceFolder",\n  "name":"Debug"\n}',
        "body_pairs": [
            (5, "{"),
            (6, '  "version": "0.2.0",'),
            (7, '  "cwd": "$ (workspaceFolder",'),
            (8, '  "name":"Debug"'),
            (9, "}"),
        ],
    }
    res_j = _run_filetype_specialist_agent_sync("", json_mf, json_ocr)
    assert res_j["swarm_profile"] == "structured_json"
    assert res_j["syntax_valid"] is True
    assert '"cwd": "${workspaceFolder}",' in json_ocr["code_body"]
    assert '"name": "Debug"' in json_ocr["code_body"]

    # 2. TypeScript specialist: fixes template literal backticks, JSDoc backticks/braces, `return (`, union `I`
    ts_mf = {"full_path": "Repo/src/helpers.ts", "file_type": ".ts", "expected_lines": 10, "expected_bytes": 200}
    ts_ocr = {
        "code_body": "",
        "body_pairs": [
            (10, "/**"),
            (11, " * @param ↑string} x"),
            (12, " * 'ep` stands for endpoint"),
            (13, " */"),
            (14, "export function ep(x: string I number) ("),
            (15, "  const t = '${x}/api';"),
            (16, "  return ("),
            (17, "    URL: t,"),
            (18, "  };"),
            (19, "}"),
        ],
    }
    res_ts = _run_filetype_specialist_agent_sync("", ts_mf, ts_ocr)
    assert res_ts["swarm_profile"] == "typescript_js"
    assert "@param {string}" in ts_ocr["code_body"]
    assert "`ep`" in ts_ocr["code_body"]
    assert "string | number" in ts_ocr["code_body"]
    assert "`${x}/api`" in ts_ocr["code_body"]
    assert "return {" in ts_ocr["code_body"]
    assert res_ts["syntax_valid"] is True

    # 3. PowerShell specialist: fixes `param( ... ]` -> `)` AND restores `ssourceDir` -> `$sourceDir`
    ps_mf = {"full_path": "Repo/pipelines/copy.ps1", "file_type": ".ps1", "expected_lines": 4, "expected_bytes": 60}
    ps_ocr = {
        "code_body": "",
        "body_pairs": [(29, "param("), (30, "  [string]$sourceDir"), (31, "]"), (32, 'Copy-Item -Path "ssourceDir/.npmrc"')],
    }
    res_ps = _run_filetype_specialist_agent_sync("", ps_mf, ps_ocr)
    assert res_ps["swarm_profile"] == "shell_devops"
    assert "\n)\n" in ps_ocr["code_body"]
    assert '"$sourceDir/.npmrc"' in ps_ocr["code_body"]

    # 4. YAML specialist: snaps stray 3-space list item indent, fixes `. name:` / `@O` / `${{ expr }}`
    yml_mf = {"full_path": "Repo/pipelines/build.yml", "file_type": ".yml", "expected_lines": 7, "expected_bytes": 120}
    yml_ocr = {
        "code_body": "",
        "body_pairs": [
            (150, "trigger:"),
            (151, "  branches:"),
            (152, "    include:"),
            (153, "   - develop"),
            (154, ". name: nodeVersion"),
            (155, "  - stage: ${t parameters.stageName J)"),
            (156, "        - task: npmAuthenticate@O"),
        ],
    }
    res_yml = _run_filetype_specialist_agent_sync("", yml_mf, yml_ocr)
    assert res_yml["swarm_profile"] == "indent_sensitive_config"
    assert "  - develop" in yml_ocr["code_body"]
    assert "- name: nodeVersion" in yml_ocr["code_body"]
    assert "${{ parameters.stageName }}" in yml_ocr["code_body"]
    assert "npmAuthenticate@0" in yml_ocr["code_body"]

    # 5. Ignore-dotfile specialist: restores `!src/` from OCR-corrupted `Isrc/`
    ign_mf = {"full_path": "Repo/.prettierignore", "file_type": ".prettierignore", "expected_lines": 2, "expected_bytes": 20}
    ign_ocr = {"code_body": "", "body_pairs": [(3823, "Isrc/"), (3824, "Itests/**")]}
    res_ign = _run_filetype_specialist_agent_sync("", ign_mf, ign_ocr)
    assert res_ign["swarm_profile"] == "dotfile_env_plain"
    assert "!src/" in ign_ocr["code_body"]
    assert "!tests/**" in ign_ocr["code_body"]


@pytest.mark.asyncio
async def test_swarm_guards_against_empty_ocr_zero_byte_sandbox_overwrite(isolated_env):
    """When frames have not yet been OCR'd, the swarm MUST NOT write 0-byte empty sandbox stubs."""
    sess = session_manager.create_new_session(name="EmptyGuardLab")
    sid = sess.session_id
    tok = set_current_session_id(sid)
    try:
        proj = db.create_project(
            "Mock_develop.md",
            target_total_lines=25,
            bundle_id="bundle_mock",
            bundle_name="Mock",
            part_number=1,
            total_parts=1,
            part_file_name="Mock_develop.md",
        )
        pid = proj["id"]
        schema = {
            "schemaVersion": "1.0",
            "projectName": "Mock",
            "totalParts": 1,
            "totalProjectFiles": 1,
            "totalSizeBytes": 340,
            "totalLines": 15,
            "totalChars": 340,
            "parts": [
                {
                    "fileName": "Mock_develop.md",
                    "part": "1 of 1",
                    "partIndex": 1,
                    "totalParts": 1,
                    "filesInPart": 1,
                    "partSizeBytes": 340,
                    "partTotalLines": 15,
                    "partTotalChars": 340,
                    "directoryStructure": [
                        {
                            "path": ".vscode",
                            "files": [
                                {
                                    "name": "launch.json",
                                    "startLine": 3,
                                    "endLine": 21,
                                    "code_scan_index": {
                                        "#": 1,
                                        "path": "Mock/.vscode/launch.json",
                                        "lines": 15,
                                        "bytes": 340,
                                    },
                                }
                            ],
                        }
                    ],
                }
            ],
        }
        persist_bundle_map_to_session_db("bundle_mock", schema, part_project_ids={1: pid}, session_id=sid)

        # Verify with NO OCR lines yet (`run_rapidocr_on_missing=False`)
        res = await file_verification_swarm.verify_project_files(
            pid,
            session_id=sid,
            run_rapidocr_on_missing=False,
            broadcast=False,
        )
        assert res["files_processed"] == 1
        r0 = res["results"][0]
        assert r0["swarm_status"] == "awaiting_ocr"
        assert r0["verification_status"] == "pending"
        sbx_p = config.STORAGE_DIR / "sandbox" / sid / pid / "Mock" / ".vscode" / "launch.json"
        assert not sbx_p.exists(), "Must NOT create a 0-byte empty file in sandbox before OCR!"
    finally:
        reset_current_session_id(tok)
        session_manager.remove_session(sid)


def test_bundle_map_snapshot_ranking_prefers_audited_strict_json_over_pending_alias(isolated_env):
    """
    Replicates the exact MockInsuranceProviderAdapter collision:
      - `bundle_mockinsuranceprovideradapter_develop_map.json` (`captured_pending_ocr`, sorts first!)
      - `bundle_mockinsuranceprovideradapter_map.json` (`strict_json`, 100% audit passed!)
    `list_bundle_map_summaries()` MUST select the audited strict_json snapshot and NOT emit duplicates.
    """
    bmaps_dir = isolated_env["data_dir"] / "bundle_maps"
    bmaps_dir.mkdir(parents=True, exist_ok=True)

    # Alphabetically earlier empty pre-OCR alias snapshot
    (bmaps_dir / "bundle_mockinsuranceprovideradapter_develop_map.json").write_text(
        json.dumps({
            "bundle_id": "bundle_mockinsuranceprovideradapter_develop",
            "bundle_name": "MockInsuranceProviderAdapter_develop",
            "map_file_name": "MockInsuranceProviderAdapter_develop_map.md",
            "parse_mode": "captured_pending_ocr",
            "map_frames_captured": 45,
            "stitched_lines_count": 0,
            "total_parts": 1,
            "total_project_files": 0,
            "audit": None,
            "captured_at": "2026-12-26T12:13:37",
        }),
        encoding="utf-8",
    )
    # Canonical 100%-audited strict_json snapshot
    (bmaps_dir / "bundle_mockinsuranceprovideradapter_map.json").write_text(
        json.dumps({
            "bundle_id": "bundle_mockinsuranceprovideradapter",
            "bundle_name": "MockInsuranceProviderAdapter",
            "map_file_name": "MockInsuranceProviderAdapter_develop_map.md",
            "parse_mode": "strict_json",
            "map_frames_captured": 45,
            "stitched_lines_count": 939,
            "total_parts": 1,
            "total_project_files": 69,
            "total_lines": 3430,
            "total_size_bytes": 113947,
            "audit": {"passed": True, "integrity_pct": 100.0},
            "captured_at": "2026-12-26T12:17:12",
        }),
        encoding="utf-8",
    )

    db.create_project(
        "MockInsuranceProviderAdapter_develop",
        bundle_id="bundle_mockinsuranceprovideradapter",
        bundle_name="MockInsuranceProviderAdapter",
        part_number=1,
        total_parts=1,
        part_file_name="MockInsuranceProviderAdapter_develop.md",
    )

    summaries = list_bundle_map_summaries()
    assert "bundle_mockinsuranceprovideradapter" in summaries
    # Must NOT emit the stale alias duplicate!
    assert "bundle_mockinsuranceprovideradapter_develop" not in summaries
    bm = summaries["bundle_mockinsuranceprovideradapter"]
    assert bm["parse_mode"] == "strict_json"
    assert bm["audit"] and bm["audit"]["passed"] is True
    assert bm["total_project_files"] == 69


def test_resolve_backend_nonblocking_when_postgres_offline(monkeypatch):
    """Verifies `resolve_backend()` never stalls for 4s when Postgres is offline."""
    mgr = SessionDBManager()
    # Point to an unreachable loopback port (ephemeral closed port) and force auto mode
    monkeypatch.setenv("SMALL_FLING_DB_BACKEND", "auto")
    monkeypatch.setattr(config, "POSTGRES_ADMIN_URL", "postgresql://smallfling:smallfling@127.0.0.1:59999/small_fling_control")
    monkeypatch.setattr(mgr, "_is_test_db_override", lambda: False)

    t0 = time.perf_counter()
    b1 = mgr.resolve_backend()
    dt1 = time.perf_counter() - t0
    assert b1 == "sqlite"
    assert dt1 < 1.5, f"Initial unreachable PG probe took {dt1:.2f}s (expected fast <1.5s TCP timeout)"

    # Subsequent calls (even when TTL expires) return immediately via cached value + background refresh
    mgr._last_pg_probe_mono = 0.0
    t1 = time.perf_counter()
    b2 = mgr.resolve_backend()
    dt2 = time.perf_counter() - t1
    assert b2 == "sqlite"
    assert dt2 < 0.30, f"Cached/bg-refresh resolve_backend stalled for {dt2*1000:.1f}ms!"

    # Pure cached call while bg probe is in flight or recently finished must be sub-20ms
    t2 = time.perf_counter()
    b3 = mgr.resolve_backend()
    dt3 = time.perf_counter() - t2
    assert b3 == "sqlite"
    assert dt3 < 0.02, f"Pure cached resolve_backend took {dt3*1000:.1f}ms!"


def test_value_triage_rest_endpoints_and_apply_skips(isolated_env):
    """Verifies GET /api/projects/{id}/value-triage and POST /api/projects/{id}/value-triage/apply-skips."""
    client = TestClient(server_main.app)
    r_s = client.post("/api/sessions", json={"name": "TriageApiLab"})
    assert r_s.status_code == 200
    sid = r_s.json()["session"]["session_id"]

    tok = set_current_session_id(sid)
    try:
        proj = db.create_project(
            "SampleRepo_part1.md",
            target_total_lines=500,
            bundle_id="bundle_samplerepo",
            bundle_name="SampleRepo",
            part_number=1,
            total_parts=1,
            part_file_name="SampleRepo_part1.md",
        )
        pid = proj["id"]
        schema = {
            "schemaVersion": "1.0",
            "projectName": "SampleRepo",
            "totalParts": 1,
            "totalProjectFiles": 3,
            "totalSizeBytes": 265000,
            "totalLines": 7600,
            "totalChars": 265000,
            "parts": [
                {
                    "fileName": "SampleRepo_part1.md",
                    "part": "1 of 1",
                    "partIndex": 1,
                    "totalParts": 1,
                    "filesInPart": 3,
                    "partSizeBytes": 265000,
                    "partTotalLines": 7600,
                    "partTotalChars": 265000,
                    "directoryStructure": [
                        {
                            "path": "src",
                            "files": [
                                {"name": "index.ts", "startLine": 3, "endLine": 56, "code_scan_index": {"#": 1, "path": "SampleRepo/src/index.ts", "lines": 50, "bytes": 1500}},
                                {"name": "package-lock.json", "startLine": 60, "endLine": 7563, "code_scan_index": {"#": 2, "path": "SampleRepo/package-lock.json", "lines": 7500, "bytes": 245000}},
                                {"name": "app.js.map", "startLine": 7566, "endLine": 7619, "code_scan_index": {"#": 3, "path": "SampleRepo/dist/app.js.map", "lines": 50, "bytes": 18500}},
                            ],
                        }
                    ],
                }
            ],
        }
        persist_bundle_map_to_session_db("bundle_samplerepo", schema, part_project_ids={1: pid}, session_id=sid)
        db.update_project_codescan_index(
            pid,
            [
                {"file_number": 1, "path": "SampleRepo/src/index.ts", "normalized_path": "SampleRepo/src/index.ts", "short_name": "index.ts", "start_line": 3, "end_line": 56, "lines": 50, "size": 1500, "type": ".ts", "verification_status": "pending"},
                {"file_number": 2, "path": "SampleRepo/package-lock.json", "normalized_path": "SampleRepo/package-lock.json", "short_name": "package-lock.json", "start_line": 60, "end_line": 7563, "lines": 7500, "size": 245000, "type": ".json", "verification_status": "pending"},
                {"file_number": 3, "path": "SampleRepo/dist/app.js.map", "normalized_path": "SampleRepo/dist/app.js.map", "short_name": "app.js.map", "start_line": 7566, "end_line": 7619, "lines": 50, "size": 18500, "type": ".map", "verification_status": "pending"},
            ],
            merge=False,
        )
    finally:
        reset_current_session_id(tok)

    hdrs = {"X-Small-Fling-Session": sid}
    tr = client.get(f"/api/projects/{pid}/value-triage", headers=hdrs)
    assert tr.status_code == 200
    body = tr.json()
    assert body["has_alerts"] is True
    assert body["summary"]["skip_recommended_count"] == 2
    assert len(body["alerts"]) == 2

    ap = client.post(f"/api/projects/{pid}/value-triage/apply-skips", json={}, headers=hdrs)
    assert ap.status_code == 200
    assert ap.json()["skipped_count"] == 2

    # Confirm index.ts stays unskipped while package-lock.json and app.js.map are skipped!
    fresh_p = db.get_project(pid)
    by_num = {int(e["file_number"]): e for e in fresh_p["codescan_index"]}
    assert not by_num[1].get("skipped")
    assert by_num[2].get("skipped") is True
    assert by_num[3].get("skipped") is True

    client.delete(f"/api/sessions/{sid}")


def test_nested_map_hierarchy_strict_mismatch_error_and_tuner_diagnostics():
    """
    Verifies:
      1. `validate_nested_map_hierarchy(..., raise_on_mismatch=True)` throws `MapAttributeMismatchError`
         with full Project -> Part -> Directory -> File -> FileType diff & tuning recommendations
         whenever `_map.md` attributes do not match OCR/Sandbox results.
      2. When all attributes match, `validate_nested_map_hierarchy(..., raise_on_mismatch=True)` passes
         with 100.0% accuracy across all 4 nested levels.
      3. Data-driven `file_type_ocr_tuner` fixes JSON `"code": "0,"` quote preservation, leading `-`,
         TS `<f ... }>`, `[l;`, `[YYYY-MM-DD]`, outer `"..."` template backticks with inner `join(';')`,
         tab-stop reconciliation, and UTF-8 em-dash `—` restoration.
    """
    from services.file_type_ocr_tuner import (
        MapAttributeMismatchError,
        apply_filetype_tuning_rules,
        diagnose_file_mismatch_from_sandbox,
        get_ocr_tuning_for_file,
        reconcile_whitespace_encoding_with_map,
        validate_file_syntax_for_tuning,
        validate_nested_map_hierarchy,
    )

    # 1. Verify strict `MapAttributeMismatchError` fires on mismatch
    bundle_rec = {"bundle_id": "bundle_strict", "total_parts": 1, "total_project_files": 2, "total_lines": 20, "total_size_bytes": 400, "total_chars": 400}
    part_rec = {"bundle_id": "bundle_strict", "part_index": 1, "files_in_part": 2, "part_total_lines": 20, "part_size_bytes": 400, "part_total_chars": 400}
    bad_files = [
        {"file_number": 1, "dir_path": "src", "full_path": "Repo/src/a.ts", "file_type": ".ts", "start_line": 3, "end_line": 16, "expected_lines": 10, "expected_bytes": 200, "expected_chars": 200, "swarm_status": "verified", "ocr_start_line": 3, "ocr_end_line": 16, "ocr_lines": 10, "ocr_bytes": 200, "ocr_chars": 200, "sandbox_exists": True, "sandbox_lines": 10, "sandbox_bytes": 200, "map_accurate": 1},
        {"file_number": 2, "dir_path": "cfg", "full_path": "Repo/cfg/b.json", "file_type": ".json", "start_line": 20, "end_line": 33, "expected_lines": 10, "expected_bytes": 200, "expected_chars": 200, "swarm_status": "mismatch", "ocr_start_line": 20, "ocr_end_line": 33, "ocr_lines": 9, "ocr_bytes": 185, "ocr_chars": 185, "sandbox_exists": True, "sandbox_lines": 9, "sandbox_bytes": 185, "map_accurate": 0, "mismatch_reasons": ["bytes mismatch"]},
    ]
    with pytest.raises(MapAttributeMismatchError) as exc_info:
        validate_nested_map_hierarchy(bundle_record=bundle_rec, part_record=part_rec, map_files=bad_files, project_id="p_bad", raise_on_mismatch=True)
    err_dict = exc_info.value.to_dict()
    assert err_dict["error_type"] == "MapAttributeMismatchError"
    assert err_dict["mismatch_count"] >= 3  # file + directory + part/project rollups
    assert err_dict["by_file_type"][".ts"]["accuracy_pct"] == 100.0
    assert err_dict["by_file_type"][".json"]["accuracy_pct"] == 0.0
    assert any(r["file_type"] == ".json" for r in err_dict["tuning_recommendations"])

    # 2. Verify passing hierarchy succeeds without throwing
    good_files = [bad_files[0], {**bad_files[1], "swarm_status": "verified", "ocr_lines": 10, "ocr_bytes": 200, "ocr_chars": 200, "sandbox_lines": 10, "sandbox_bytes": 200, "map_accurate": 1, "mismatch_reasons": []}]
    ok_rep = validate_nested_map_hierarchy(bundle_record=bundle_rec, part_record=part_rec, map_files=good_files, project_id="p_ok", raise_on_mismatch=True)
    assert ok_rep["passed"] is True
    assert ok_rep["accuracy_pct"] == 100.0
    assert len(ok_rep["tuning_recommendations"]) == 0

    # 3. Verify Pass 4-8 data-driven per-file-type OCR tuning rules
    json_cfg = get_ocr_tuning_for_file("Repo/getLicenseStates.json", ".json")
    j_lines, _ = apply_filetype_tuning_rules(
        ["{", '  "code": "o,",', '-   "errors": []', "}"],
        [1, 2, 3, 4],
        json_cfg,
        full_path="Repo/getLicenseStates.json",
        ext=".json",
    )
    assert j_lines[1] == '  "code": "0,",'
    assert j_lines[2] == '    "errors": []'
    assert validate_file_syntax_for_tuning("\n".join(j_lines), json_cfg, ext=".json")[0] is True

    ts_cfg = get_ocr_tuning_for_file("Repo/src/formatter.js", ".js")
    t_lines, _ = apply_filetype_tuning_rules(
        [
            "router.get<f appId: string }>(P.Get, async (req, res) => {",
            '  const m = "#vso[task.logissue $(props.join(\';\')};${escapeData(msg)}";',
            "  type Arr = Foo[l; // [YY-MM-DD]",
            "});",
        ],
        [10, 11, 12, 13],
        ts_cfg,
        full_path="Repo/src/formatter.js",
        ext=".js",
    )
    assert "router.get<{ appId: string }>" in t_lines[0]
    assert "const m = `" in t_lines[1] and "join(';')" in t_lines[1]
    assert "Foo[];" in t_lines[2] and "[YYYY-MM-DD]" in t_lines[2]

    # 4. Verify UTF-8 em-dash restoration & tab-stop reconciliation
    es_cfg = get_ocr_tuning_for_file("Repo/eslint.config.ts", ".ts")
    es_lines = ["export default [];", "// MUST be last - disables ALL formatting rules"]
    # `—` adds +2 UTF-8 bytes (`len("\n".join(es_lines)) + 2`)
    exp_b_em = len("\n".join(es_lines).encode("utf-8")) + 2
    es_rec, es_fx = reconcile_whitespace_encoding_with_map(
        es_lines, [1, 2], {"expected_lines": 2, "expected_bytes": exp_b_em}, es_cfg, ext=".ts"
    )
    assert "\u2014" in es_rec[1]
    assert len("\n".join(es_rec).encode("utf-8")) == exp_b_em
    assert any(fx["rule_id"] == "UTF8_COMMENT_EMDASH_RESTORE" for fx in es_fx)

    # 5. Verify Sandbox/VFS diagnostic pinpoints suspect lines cleanly
    diag = diagnose_file_mismatch_from_sandbox(
        {"file_number": 1, "full_path": "Repo/src/a.ts", "file_type": ".ts", "expected_lines": 2, "expected_bytes": 50},
        "const a = 1;\nconst b = (",
        [(10, "const a = 1;"), (11, "const b = (")],
        line_diagnostics={11: {"confidence": 0.72, "est_monospace_chars": 15.0}},
        syntax_valid=False,
        syntax_error="unbalanced delimiters",
        syntax_error_line=2,
    )
    assert not diag["bytes_matched"]
    assert diag["suspect_lines"][0]["line_number"] == 11


def test_map_hierarchy_audit_rest_endpoint_strict_422_and_200(isolated_env):
    """Verifies GET /api/projects/{id}/map-hierarchy-audit?strict=true throws HTTP 422 on mismatch."""
    client = TestClient(server_main.app)
    r_s = client.post("/api/sessions", json={"name": "StrictAuditLab"})
    assert r_s.status_code == 200
    sid = r_s.json()["session"]["session_id"]

    tok = set_current_session_id(sid)
    try:
        proj = db.create_project(
            "StrictRepo_part1.md",
            target_total_lines=20,
            bundle_id="bundle_strictrepo",
            bundle_name="StrictRepo",
            part_number=1,
            total_parts=1,
            part_file_name="StrictRepo_part1.md",
        )
        pid = proj["id"]
        schema = {
            "schemaVersion": "1.0",
            "projectName": "StrictRepo",
            "totalParts": 1,
            "totalProjectFiles": 1,
            "totalSizeBytes": 200,
            "totalLines": 10,
            "totalChars": 200,
            "parts": [
                {
                    "fileName": "StrictRepo_part1.md",
                    "part": "1 of 1",
                    "partIndex": 1,
                    "totalParts": 1,
                    "filesInPart": 1,
                    "partSizeBytes": 200,
                    "partTotalLines": 10,
                    "partTotalChars": 200,
                    "directoryStructure": [
                        {
                            "path": "src",
                            "files": [
                                {"name": "app.ts", "startLine": 3, "endLine": 16, "code_scan_index": {"#": 1, "path": "StrictRepo/src/app.ts", "lines": 10, "bytes": 200}}
                            ],
                        }
                    ],
                }
            ],
        }
        persist_bundle_map_to_session_db("bundle_strictrepo", schema, part_project_ids={1: pid}, session_id=sid)
    finally:
        reset_current_session_id(tok)

    hdrs = {"X-Small-Fling-Session": sid}
    # Non-strict returns 200 with passed=False
    r_soft = client.get(f"/api/projects/{pid}/map-hierarchy-audit?strict=false", headers=hdrs)
    assert r_soft.status_code == 200
    assert r_soft.json()["hierarchy_validation"]["passed"] is False

    # Strict throws MapAttributeMismatchError -> HTTP 422 with structured diff!
    r_strict = client.get(f"/api/projects/{pid}/map-hierarchy-audit?strict=true", headers=hdrs)
    assert r_strict.status_code == 422
    det = r_strict.json()["detail"]
    assert det["error_type"] == "MapAttributeMismatchError"
    assert det["mismatch_count"] >= 1
    assert ".ts" in det["by_file_type"]

    client.delete(f"/api/sessions/{sid}")

