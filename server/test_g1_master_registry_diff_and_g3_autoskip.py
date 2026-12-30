import copy
import json
import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

SERVER_DIR = Path(__file__).resolve().parent
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

import db  # noqa: E402
from dag_nodes.base import DagBlackboard  # noqa: E402
from dag_nodes.part_metadata_scan_node import PartMetadataScanNode  # noqa: E402
from services import master_registry_service as mrs  # noqa: E402
from services import part_decoupled_capture_service as g3_svc  # noqa: E402
from services import part_skip_service as skip_svc  # noqa: E402
from services import state  # noqa: E402


@pytest.fixture
def isolated_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    test_db_path = tmp_path / "rehydrate_g1_master_test.db"
    monkeypatch.setattr(db, "DB_PATH", test_db_path)
    db.close_thread_connection()
    db.init_db()

    orig_mp = copy.deepcopy(state.multipart_bundle_state)
    orig_tel = copy.deepcopy(state.latest_telemetry)
    orig_dag = copy.deepcopy(state.dag_state)
    orig_cur = state.get_current_project_id()

    yield tmp_path

    state.multipart_bundle_state.clear()
    state.multipart_bundle_state.update(orig_mp)
    state.latest_telemetry.clear()
    state.latest_telemetry.update(orig_tel)
    state.dag_state.clear()
    state.dag_state.update(orig_dag)
    if orig_cur:
        state.CURRENT_PROJECT_ID = orig_cur
    db.close_thread_connection()


@pytest.mark.asyncio
async def test_g1_map_hydration_diffs_against_master_registry_and_g3_honors_auto_skip(isolated_env: Path):
    # 1. Seed persistent 100%-confirmed master files on disk for `insurance-app`
    m_p1_f1 = db.upsert_confirmed_master_file(
        "insurance-app",
        "src/unchanged_part1.ts",
        "export const p1 = 1;\n" * 20,
        full_path="InsuranceApp/src/unchanged_part1.ts",
        declared_lines=20,
        declared_bytes=600,
        declared_chars=600,
        verified_100pct=True,
        source_bundle_id="bundle_prev",
        source_project_id="proj_prev_1",
    )
    assert m_p1_f1["is_100pct_confirmed"] == 1
    assert Path(m_p1_f1["master_disk_path"]).is_file()

    m_p2_f1 = db.upsert_confirmed_master_file(
        "insurance-app",
        "src/unchanged_head.ts",
        "export const head = 1;\n" * 18,
        full_path="InsuranceApp/src/unchanged_head.ts",
        declared_lines=18,
        declared_bytes=540,
        declared_chars=540,
        verified_100pct=True,
        source_bundle_id="bundle_prev",
        source_project_id="proj_prev_2",
    )

    m_p2_f2 = db.upsert_confirmed_master_file(
        "insurance-app",
        "src/modified.ts",
        "export const oldVal = 1;\n" * 10,
        full_path="InsuranceApp/src/modified.ts",
        declared_lines=10,
        declared_bytes=300,
        declared_chars=300,
        verified_100pct=True,
        source_bundle_id="bundle_prev",
        source_project_id="proj_prev_2",
    )

    # Seed a row whose `master_disk_path` does NOT exist on disk -> must NOT auto-skip!
    m_p2_missing_disk = db.upsert_confirmed_master_file(
        "insurance-app",
        "src/missing_disk.ts",
        "export const gone = true;\n" * 8,
        full_path="InsuranceApp/src/missing_disk.ts",
        declared_lines=8,
        declared_bytes=208,
        declared_chars=208,
        verified_100pct=True,
        master_disk_path=str(isolated_env / "does_not_exist.ts"),
        materialize_to_disk=False,
        source_bundle_id="bundle_prev",
        source_project_id="proj_prev_2",
    )
    assert not Path(m_p2_missing_disk["master_disk_path"]).exists()

    m_p2_tail = db.upsert_confirmed_master_file(
        "insurance-app",
        "src/unchanged_tail.ts",
        "export const tail = 1;\n" * 25,
        full_path="InsuranceApp/src/unchanged_tail.ts",
        declared_lines=25,
        declared_bytes=750,
        declared_chars=750,
        verified_100pct=True,
        source_bundle_id="bundle_prev",
        source_project_id="proj_prev_2",
    )

    # 2. Build a 2-part `_map.md` schema for `InsuranceApp_impact` where:
    #    - Part 1 has ONLY 1 file (`src/unchanged_part1.ts`) -> ENTIRE PART auto-skipped!
    #    - Part 2 has 5 files:
    #        #1 unchanged_head.ts (L3..L24, 18L, 540B)  -> unchanged_master_match (auto_skipped=1)
    #        #2 modified.ts       (L30..L55, 22L, 710B) -> modified (auto_skipped=0, skipped=False)
    #        #3 missing_disk.ts   (L60..L71, 8L, 208B)  -> unconfirmed_master (auto_skipped=0, skipped=False)
    #        #4 brand_new.ts      (L76..L90, 11L, 330B) -> new (auto_skipped=0, skipped=False)
    #        #5 unchanged_tail.ts (L95..L123, 25L, 750B)-> unchanged_master_match (auto_skipped=1)
    map_schema = {
        "schemaVersion": "1.0",
        "projectName": "InsuranceApp",
        "generatedBy": "Analyzer (Platform Scan)",
        "generatedAt": "2026-12-29T12:00:00.000Z",
        "totalParts": 2,
        "totalProjectFiles": 6,
        "totalSize": "3.1 KB",
        "totalSizeBytes": 3138,
        "totalPartFileBytes": 3138,
        "totalLines": 104,
        "totalChars": 3138,
        "parts": [
            {
                "fileName": "InsuranceApp_impact_part1.md",
                "part": "1 of 2",
                "partIndex": 1,
                "totalParts": 2,
                "filesInPart": 1,
                "totalProjectFiles": 6,
                "partSize": "0.6 KB",
                "partSizeBytes": 600,
                "partFileBytes": 600,
                "partTotalLines": 20,
                "partTotalChars": 600,
                "directoryStructure": [
                    {
                        "path": "src",
                        "files": [
                            {
                                "name": "unchanged_part1.ts",
                                "startLine": 3,
                                "endLine": 26,
                                "code_scan_index": {
                                    "#": 1,
                                    "path": "InsuranceApp/src/unchanged_part1.ts",
                                    "lines": 20,
                                    "bytes": 600,
                                },
                            }
                        ],
                    }
                ],
            },
            {
                "fileName": "InsuranceApp_impact_part2.md",
                "part": "2 of 2",
                "partIndex": 2,
                "totalParts": 2,
                "filesInPart": 5,
                "totalProjectFiles": 6,
                "partSize": "2.5 KB",
                "partSizeBytes": 2538,
                "partFileBytes": 2538,
                "partTotalLines": 84,
                "partTotalChars": 2538,
                "directoryStructure": [
                    {
                        "path": "src",
                        "files": [
                            {
                                "name": "unchanged_head.ts",
                                "startLine": 3,
                                "endLine": 24,
                                "code_scan_index": {
                                    "#": 1,
                                    "path": "InsuranceApp/src/unchanged_head.ts",
                                    "lines": 18,
                                    "bytes": 540,
                                },
                            },
                            {
                                "name": "modified.ts",
                                "startLine": 30,
                                "endLine": 55,
                                "code_scan_index": {
                                    "#": 2,
                                    "path": "InsuranceApp/src/modified.ts",
                                    "lines": 22,
                                    "bytes": 710,
                                },
                            },
                            {
                                "name": "missing_disk.ts",
                                "startLine": 60,
                                "endLine": 71,
                                "code_scan_index": {
                                    "#": 3,
                                    "path": "InsuranceApp/src/missing_disk.ts",
                                    "lines": 8,
                                    "bytes": 208,
                                },
                            },
                            {
                                "name": "brand_new.ts",
                                "startLine": 76,
                                "endLine": 90,
                                "code_scan_index": {
                                    "#": 4,
                                    "path": "InsuranceApp/src/brand_new.ts",
                                    "lines": 11,
                                    "bytes": 330,
                                },
                            },
                            {
                                "name": "unchanged_tail.ts",
                                "startLine": 95,
                                "endLine": 123,
                                "code_scan_index": {
                                    "#": 5,
                                    "path": "InsuranceApp/src/unchanged_tail.ts",
                                    "lines": 25,
                                    "bytes": 750,
                                },
                            },
                        ],
                    }
                ],
            },
        ],
    }

    broadcast_events = []

    async def _capture_broadcast(msg):
        broadcast_events.append(copy.deepcopy(msg))

    # 3. Execute G1 `PartMetadataScanNode` (chains into 0c -> 0d)
    node = PartMetadataScanNode()
    bb = DagBlackboard(
        active_serial="mock_device",
        display_id=0,
        payload={
            "bundle_id": "bundle_insuranceapp_impact",
            "bundle_name": "InsuranceApp_impact",
            "map_file_name": "InsuranceApp_impact_map.md",
            "map_schema": map_schema,
            "reopen_target_part": False,
        },
    )
    with patch.object(state.ws_manager, "broadcast", side_effect=_capture_broadcast):
        res = await node.run(bb)

    assert res.status == "success", f"Expected G1 success, got: {res}"
    bms = res.data["bundle_map_summary"]
    mds = bms["master_diff_summary"]
    assert mds["unchanged_skipped"] == 3
    assert mds["modified"] == 1
    assert mds["new"] == 1
    assert mds["unconfirmed_master"] == 1
    # Estimated lines saved: P1#1 (26-3+1=24) + P2#1 (24-3+1=22) + P2#5 (123-95+1=29) = 75
    assert mds["estimated_lines_saved"] == 75

    # Verify `master_diff_summary` present in `state.latest_telemetry` AND `codescan_index_updated` WS broadcasts
    assert state.latest_telemetry["master_diff_summary"]["unchanged_skipped"] == 3
    idx_ws_events = [e for e in broadcast_events if e.get("type") == "codescan_index_updated"]
    assert len(idx_ws_events) == 2
    for ev in idx_ws_events:
        assert isinstance(ev.get("master_diff_summary"), dict)
        assert ev["master_diff_summary"]["unchanged_skipped"] == 3
        assert ev["master_diff_summary"]["estimated_lines_saved"] == 75

    # Verify SQLite `projects.codescan_index_json` AND `state.multipart_bundle_state` flags
    part_projects = sorted(db.get_projects(), key=lambda p: int(p.get("part_number") or 0))
    assert len(part_projects) == 2
    p1_proj, p2_proj = part_projects[0], part_projects[1]

    p1_idx = p1_proj["codescan_index"]
    assert len(p1_idx) == 1
    assert p1_idx[0]["skipped"] is True
    assert p1_idx[0]["auto_skipped_master"] is True
    assert p1_idx[0]["master_file_id"] == m_p1_f1["master_file_id"]
    assert p1_idx[0]["skip_reason"] == mrs.MASTER_SKIP_REASON
    assert p1_idx[0]["change_status"] == "unchanged_master_match"

    p2_idx = {e["short_name"]: e for e in p2_proj["codescan_index"]}
    assert p2_idx["unchanged_head.ts"]["skipped"] is True
    assert p2_idx["unchanged_head.ts"]["auto_skipped_master"] is True
    assert p2_idx["unchanged_head.ts"]["master_file_id"] == m_p2_f1["master_file_id"]
    assert p2_idx["unchanged_head.ts"]["skip_reason"] == mrs.MASTER_SKIP_REASON

    assert p2_idx["modified.ts"]["skipped"] is False
    assert p2_idx["modified.ts"]["auto_skipped_master"] is False
    assert p2_idx["modified.ts"]["change_status"] == "modified"

    assert p2_idx["missing_disk.ts"]["skipped"] is False
    assert p2_idx["missing_disk.ts"]["change_status"] == "unconfirmed_master"

    assert p2_idx["brand_new.ts"]["skipped"] is False
    assert p2_idx["brand_new.ts"]["change_status"] == "new"

    assert p2_idx["unchanged_tail.ts"]["skipped"] is True
    assert p2_idx["unchanged_tail.ts"]["auto_skipped_master"] is True
    assert p2_idx["unchanged_tail.ts"]["master_file_id"] == m_p2_tail["master_file_id"]

    # Verify persistent scan, part, and audit tables in SQLite
    with db.get_connection() as conn:
        scans = conn.execute("SELECT * FROM platform_map_scans;").fetchall()
        scan_parts = conn.execute("SELECT * FROM platform_map_scan_parts ORDER BY part_number;").fetchall()
        audits = conn.execute("SELECT * FROM platform_scan_file_audits;").fetchall()
    assert len(scans) == 1
    assert scans[0]["unchanged_skipped"] == 3
    assert scans[0]["estimated_lines_saved"] == 75
    assert len(scan_parts) == 2
    assert len(audits) == 6
    by_norm = {a["normalized_path"]: dict(a) for a in audits}
    assert by_norm["src/unchanged_part1.ts"]["change_status"] == "unchanged_master_match"
    assert by_norm["src/unchanged_part1.ts"]["auto_skipped"] == 1
    assert by_norm["src/modified.ts"]["change_status"] == "modified"
    assert by_norm["src/modified.ts"]["auto_skipped"] == 0
    assert by_norm["src/brand_new.ts"]["change_status"] == "new"
    assert by_norm["src/brand_new.ts"]["auto_skipped"] == 0

    # Verify state.multipart_bundle_state synced identically
    pred_p1 = next(p for p in state.multipart_bundle_state["predetermined_parts"] if p["part_number"] == 1)
    assert pred_p1["codescan_index"][0]["auto_skipped_master"] is True
    assert pred_p1["codescan_index"][0]["skipped"] is True

    # 4. Verify G3 (`part_capture_alignment`) honors auto_skipped flags identically to manual skips!
    # 4a. Part 1 (ALL files unchanged master matches): G3 skips entire part in 0 frames & advances!
    assert skip_svc.is_entire_part_skipped(p1_proj) is True
    with patch.object(state.ws_manager, "broadcast", side_effect=_capture_broadcast):
        g3_p1_res = await g3_svc.run_decoupled_part_capture_group(
            project_id=p1_proj["id"],
            serial="mock_device",
            display_id=0,
        )
    assert g3_p1_res["status"] == "success"
    assert g3_p1_res["all_files_skipped"] is True
    assert g3_p1_res["frames_captured_this_run"] == 0
    assert g3_p1_res["eof_reached"] is True
    assert g3_p1_res["stop_reason"] == "all_files_skipped"

    # 4b. Part 2: G3 jumps over leading unchanged_head.ts (L1..L24) directly to modified.ts (L28..L30),
    #     and when reaching trailing unchanged_tail.ts (L95..L123) finishes part EOF to advance!
    assert skip_svc.is_entire_part_skipped(p2_proj) is False
    plan_head = skip_svc.plan_skip_jump_from_line(1, project=p2_proj, target_total_lines=125)
    assert plan_head is not None
    assert plan_head["should_skip"] is True
    assert plan_head["action"] == "jump_to_next_file"
    assert plan_head["next_file_name"] == "modified.ts"
    assert 25 <= plan_head["next_start_line"] <= 30

    plan_mid = skip_svc.plan_skip_jump_from_line(35, project=p2_proj, target_total_lines=125)
    assert plan_mid is None  # modified.ts MUST be captured!

    plan_tail = skip_svc.plan_skip_jump_from_line(95, project=p2_proj, target_total_lines=125)
    assert plan_tail is not None
    assert plan_tail["should_skip"] is True
    assert plan_tail["action"] == "finish_part_eof"
    assert plan_tail["all_remaining_skipped"] is True
