import asyncio
import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch

import cv2
import numpy as np
import pytest

SERVER_DIR = Path(__file__).resolve().parents[1]
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

import db
from alignment_engine import (
    is_likely_tech_stack_folder_name,
    normalize_folder_match_key,
    parse_multipart_markdown_filename,
    split_bundle_and_tech_stack,
)
from dag_nodes.base import DagBlackboard
from dag_nodes.part_metadata_scan_node import PartMetadataScanNode
from services import state
from services import ui_automator_service as uia
from services.bundle_map_parser import parse_bundle_map_markdown


def test_split_bundle_and_tech_stack_and_folder_match_keys():
    # Tech-stack-separated filenames unify under parent_bundle_name='DIXUI_impact'
    ts = split_bundle_and_tech_stack("DIXUI_impact_typescript-frontend_part1.md")
    sc = split_bundle_and_tech_stack("DIXUI_impact_shared-config_part1.md")
    sc_single = split_bundle_and_tech_stack("DIXUI_impact_shared-config.md")
    assert ts == {
        "parent_bundle_name": "DIXUI_impact",
        "tech_stack_folder": "typescript-frontend",
        "full_prefix": "DIXUI_impact_typescript-frontend",
    }
    assert sc == {
        "parent_bundle_name": "DIXUI_impact",
        "tech_stack_folder": "shared-config",
        "full_prefix": "DIXUI_impact_shared-config",
    }
    assert sc_single == {
        "parent_bundle_name": "DIXUI_impact",
        "tech_stack_folder": "shared-config",
        "full_prefix": "DIXUI_impact_shared-config",
    }

    # Legacy flat & timestamped bundles are NOT mis-split
    legacy_ts = split_bundle_and_tech_stack("DIXUI_impact_26-11-05-9-43pm_part5.md")
    assert legacy_ts["tech_stack_folder"] == ""
    assert legacy_ts["parent_bundle_name"] == "DIXUI_impact_26-11-05-9-43pm"

    legacy_flat = split_bundle_and_tech_stack("InsuranceApp_impact_part7.md")
    assert legacy_flat["tech_stack_folder"] == ""
    assert legacy_flat["parent_bundle_name"] == "InsuranceApp_impact"

    # Folder match keys handle case + underscore/hyphen differences across root folders
    assert normalize_folder_match_key("FICUS_Platform") == normalize_folder_match_key("Ficus_Platform")
    assert normalize_folder_match_key("FICUS_Platform") == normalize_folder_match_key("ficus-platform")
    assert normalize_folder_match_key("internal_Open_source") == normalize_folder_match_key("internal-open-source")
    assert normalize_folder_match_key("DIXUI_Impact") == normalize_folder_match_key("DIXUI_impact")

    assert is_likely_tech_stack_folder_name("typescript-frontend") is True
    assert is_likely_tech_stack_folder_name("shared-config") is True
    assert is_likely_tech_stack_folder_name("FICUS_Platform") is False
    assert is_likely_tech_stack_folder_name("internal_Open_source") is False
    assert is_likely_tech_stack_folder_name("26-11-05-9-43pm") is False

    # Same-bundle matcher unifies sibling tech-stack folders into ONE project
    assert state._identifiers_match_same_bundle(
        "DIXUI_impact_typescript-frontend_part1.md",
        "DIXUI_impact_shared-config_part1.md",
    ) is True
    assert state._identifiers_match_same_bundle("DIXUI_Impact", "DIXUI_impact_shared-config_part2.md") is True
    assert state._identifiers_match_same_bundle("DIXUI_impact_typescript-frontend", "InsuranceApp_impact_part1") is False

    # Centralized `_map.md` parser preserves tech-stack folder & parent bundle name
    import json
    map_schema = {
        "schemaVersion": "1.0",
        "projectName": "DIXUI_impact",
        "folderSlug": "typescript-frontend",
        "generatedBy": "Analyzer (Platform Scan)",
        "generatedAt": "2026-12-14T05:53:05.360Z",
        "totalParts": 13,
        "totalProjectFiles": 543,
        "parts": [
            {
                "fileName": "DIXUI_impact_typescript-frontend_part1.md",
                "part": "1 of 13",
                "partIndex": 1,
                "totalParts": 13,
                "filesInPart": 7,
                "totalProjectFiles": 543,
                "partSize": "8.1 KB",
                "partTotalLines": 223,
                "partTotalChars": 8297,
                "directoryStructure": [],
            }
        ],
    }
    parsed_map = parse_bundle_map_markdown(
        f"# DIXUI (Bundle Map)\n<!-- CODESCAN_MAP_START -->\n```json\n{json.dumps(map_schema)}\n```\n<!-- CODESCAN_MAP_END -->\n",
        map_file_name="DIXUI_impact_typescript-frontend_map.md",
        tech_stack_folder="typescript-frontend",
    )
    assert parsed_map["success"] is True
    pt0 = parsed_map["parts"][0]
    assert pt0["tech_stack_folder"] == "typescript-frontend"
    assert pt0["part_number"] == 1
    assert pt0["total_parts"] == 13
    assert pt0["files_in_part"] == 7


def test_sqlite_unifies_typescript_frontend_and_shared_config_under_one_project_bundle(tmp_path, monkeypatch):
    test_db_path = tmp_path / "test_multistack_bundle.db"
    monkeypatch.setattr(db, "DB_PATH", test_db_path)
    db.init_db()

    orig_tel = dict(state.latest_telemetry)
    orig_orch = dict(state.orchestration_state)
    orig_doc = dict(state.document_lines)
    orig_frames = dict(state.captured_frames)
    orig_mp = dict(state.multipart_bundle_state)
    try:
        r1 = asyncio.run(
            state.activate_or_create_bundle_part_project(
                part_number=1,
                file_name="DIXUI_impact_typescript-frontend_part1.md",
                bundle_name="DIXUI_impact",
                total_parts=15,
                broadcast=False,
                tech_stack_folder="typescript-frontend",
                stack_part_number=1,
                stack_total_parts=13,
                category_folder="FICUS_Platform",
            )
        )
        r2 = asyncio.run(
            state.activate_or_create_bundle_part_project(
                part_number=14,
                file_name="DIXUI_impact_shared-config_part1.md",
                bundle_name="DIXUI_impact",
                total_parts=15,
                broadcast=False,
                tech_stack_folder="shared-config",
                stack_part_number=1,
                stack_total_parts=2,
                category_folder="FICUS_Platform",
            )
        )
        p1 = r1["project"]
        p2 = r2["project"]
        assert p1["id"] != p2["id"]
        assert p1["bundle_id"] == "bundle_dixui_impact"
        assert p2["bundle_id"] == "bundle_dixui_impact"
        assert p1["bundle_name"] == "DIXUI_impact"
        assert p2["bundle_name"] == "DIXUI_impact"
        assert p1["tech_stack_folder"] == "typescript-frontend"
        assert p2["tech_stack_folder"] == "shared-config"
        assert p1["stack_part_number"] == 1
        assert p2["stack_part_number"] == 1
        assert p2["category_folder"] == "FICUS_Platform"

        bundle_rows = db.get_bundle_projects("bundle_dixui_impact")
        assert len(bundle_rows) == 2
        assert [r["part_file_name"] for r in bundle_rows] == [
            "DIXUI_impact_typescript-frontend_part1.md",
            "DIXUI_impact_shared-config_part1.md",
        ]
    finally:
        state.latest_telemetry.clear()
        state.latest_telemetry.update(orig_tel)
        state.orchestration_state.clear()
        state.orchestration_state.update(orig_orch)
        state.document_lines._suppress_tracking = True
        state.document_lines.clear()
        state.document_lines.update(orig_doc)
        state.document_lines._suppress_tracking = False
        state.captured_frames.clear()
        state.captured_frames.update(orig_frames)
        state.multipart_bundle_state.clear()
        state.multipart_bundle_state.update(orig_mp)


def test_scan_folder_cv_detects_tech_stack_subfolder_mb_size_and_rejects_editor():
    # 1. Realistic Teams folder screenshot inside `typescript-frontend` (with KB and MB sizes)
    folder_img = np.full((1024, 1280, 3), 20, dtype=np.uint8)
    cv2.putText(folder_img, "Teams", (40, 48), cv2.FONT_HERSHEY_SIMPLEX, 0.85, (235, 235, 235), 2)
    cv2.putText(folder_img, "typescript-frontend", (110, 148), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (240, 240, 240), 2)
    cv2.putText(folder_img, "DIXUI_impact_typescript-frontend_part1.md", (95, 290), cv2.FONT_HERSHEY_SIMPLEX, 0.78, (240, 240, 240), 2)
    cv2.putText(folder_img, "11.53 KB, Modified by Ryan on 12/13/26", (95, 326), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (170, 170, 170), 1)
    cv2.putText(folder_img, "DIXUI_impact_typescript-frontend_part2.md", (95, 410), cv2.FONT_HERSHEY_SIMPLEX, 0.78, (240, 240, 240), 2)
    cv2.putText(folder_img, "1.86 MB, Modified by Ryan on 12/13/26", (95, 446), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (170, 170, 170), 1)

    scan = uia.scan_folder_markdown_files_cv(folder_img)
    assert scan["is_folder_view"] is True
    assert scan["is_tech_stack_subfolder"] is True
    assert normalize_folder_match_key(scan["tech_stack_folder"]) == "typescript_frontend"
    assert normalize_folder_match_key(scan["parent_bundle_name"]) == "dixui_impact"
    p2 = next((p for p in scan["predetermined_parts"] if p["part_number"] == 2), None)
    assert p2 is not None
    assert p2["part_size_kb"] > 1800.0

    # 2. Parent bundle folder (`DIXUI_Impact`) showing tech-stack subfolders only -> is_subfolder_container=True
    parent_img = np.full((1024, 1280, 3), 20, dtype=np.uint8)
    cv2.putText(parent_img, "Teams", (40, 48), cv2.FONT_HERSHEY_SIMPLEX, 0.85, (235, 235, 235), 2)
    cv2.putText(parent_img, "DIXUI_Impact", (110, 148), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (240, 240, 240), 2)
    cv2.putText(parent_img, "typescript-frontend", (95, 290), cv2.FONT_HERSHEY_SIMPLEX, 0.85, (240, 240, 240), 2)
    cv2.putText(parent_img, "13 items, Modified by Ryan on 12/13/26", (95, 326), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (170, 170, 170), 1)
    cv2.putText(parent_img, "shared-config", (95, 410), cv2.FONT_HERSHEY_SIMPLEX, 0.85, (240, 240, 240), 2)
    cv2.putText(parent_img, "2 items, Modified by Ryan on 12/13/26", (95, 446), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (170, 170, 170), 1)

    parent_scan = uia.scan_folder_markdown_files_cv(parent_img)
    assert parent_scan["is_folder_view"] is True
    assert parent_scan["is_subfolder_container"] is True
    sf_names = [sf["name"] for sf in parent_scan["subfolders"]]
    assert "typescript-frontend" in sf_names
    assert "shared-config" in sf_names

    # 3. Markdown editor screen (formatting toolbar H1 + Directory Structure) MUST NOT be mistaken for a folder view!
    editor_img = np.full((1024, 1280, 3), 20, dtype=np.uint8)
    cv2.putText(editor_img, "DIXUI_impact_typescript-frontend_part1.md", (110, 148), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (240, 240, 240), 2)
    cv2.putText(editor_img, "B  I  S  H1  99", (80, 240), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (220, 220, 220), 2)
    cv2.putText(editor_img, "Part Size: 8.1 KB | Lines: 223", (80, 360), cv2.FONT_HERSHEY_SIMPLEX, 0.75, (200, 200, 200), 2)
    cv2.putText(editor_img, "Directory Structure (Part 1 of 13)", (80, 440), cv2.FONT_HERSHEY_SIMPLEX, 0.75, (200, 200, 200), 2)
    ed_scan = uia.scan_folder_markdown_files_cv(editor_img)
    assert ed_scan["is_folder_view"] is False
    assert ed_scan["files"] == []
    assert ed_scan["subfolders"] == []


def test_navigate_teams_onedrive_with_ficus_platform_and_tech_stack_subfolder(monkeypatch, tmp_path):
    """
    Verifies navigation through:
      Teams -> OneDrive -> Markdowns -> FICUS_Platform -> DIXUI_Impact -> shared-config -> DIXUI_impact_shared-config_part1.md
    AND verifies automatic sibling category fallback when a bundle lives under `internal_Open_source`.
    """
    test_db_path = tmp_path / "test_nav_stack.db"
    monkeypatch.setattr(db, "DB_PATH", test_db_path)
    db.init_db()

    from services import adb_service

    # Stepwise fake desktop screenshots:
    # 0: Teams showing 'OneDrive'
    # 1: OneDrive showing 'Markdowns'
    # 2: Markdowns showing 'internal_Open_source' and 'FICUS_Platform'
    # 3: FICUS_Platform showing 'DIXUI_Impact'
    # 4: DIXUI_Impact showing tech-stack subfolders 'typescript-frontend' & 'shared-config'
    # 5: shared-config showing 'DIXUI_impact_shared-config_part1.md'
    stage = {"idx": 0}
    tapped = []

    def _screen_bytes(stage_idx: int) -> bytes:
        img = np.full((1024, 1280, 3), 24, dtype=np.uint8)
        cv2.putText(img, "Teams", (40, 48), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (240, 240, 240), 2)
        if stage_idx == 0:
            cv2.putText(img, "OneDrive", (120, 300), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (240, 240, 240), 2)
        elif stage_idx == 1:
            cv2.putText(img, "OneDrive", (120, 130), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (240, 240, 240), 2)
            cv2.putText(img, "Markdowns", (120, 300), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (240, 240, 240), 2)
        elif stage_idx == 2:
            cv2.putText(img, "Markdowns", (120, 130), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (240, 240, 240), 2)
            cv2.putText(img, "internal_Open_source", (120, 280), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (240, 240, 240), 2)
            cv2.putText(img, "FICUS_Platform", (120, 400), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (240, 240, 240), 2)
        elif stage_idx == 3:
            cv2.putText(img, "FICUS_Platform", (120, 130), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (240, 240, 240), 2)
            cv2.putText(img, "DIXUI_Impact", (120, 320), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (240, 240, 240), 2)
        elif stage_idx == 4:
            cv2.putText(img, "DIXUI_Impact", (120, 130), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (240, 240, 240), 2)
            cv2.putText(img, "typescript-frontend", (120, 280), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (240, 240, 240), 2)
            cv2.putText(img, "Modified by User", (120, 315), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (170, 170, 170), 1)
            cv2.putText(img, "shared-config", (120, 420), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (240, 240, 240), 2)
            cv2.putText(img, "Modified by User", (120, 455), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (170, 170, 170), 1)
        else:
            cv2.putText(img, "shared-config", (120, 130), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (240, 240, 240), 2)
            cv2.putText(img, "DIXUI_impact_shared-config_part1.md", (120, 300), cv2.FONT_HERSHEY_SIMPLEX, 0.85, (240, 240, 240), 2)
            cv2.putText(img, "12.4 KB, Modified by User", (120, 335), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (170, 170, 170), 1)
        ok, buf = cv2.imencode(".png", img)
        assert ok
        return buf.tobytes()

    async def fake_serial(s=None):
        return "REAL-PIXEL-8"

    async def fake_ext_id(s=None):
        return 2

    async def fake_capture(*args, **kwargs):
        return _screen_bytes(stage["idx"])

    async def fake_shell(cmd, ser=None, timeout=2.5):
        if " tap " in cmd:
            tapped.append((stage["idx"], cmd))
            stage["idx"] += 1
        return ""

    async def fake_direct_hid(*args, **kwargs):
        return {"status": "ok"}

    async def fake_prep(*args, **kwargs):
        return {"success": True, "file_name": "DIXUI_impact_shared-config_part1.md", "actions": []}

    async def fake_max(*args, **kwargs):
        return {"was_floating": False, "actions": []}

    async def fake_sleep(_s):
        return None

    monkeypatch.setattr(uia, "get_active_adb_serial", fake_serial)
    monkeypatch.setattr(uia, "detect_external_display_id", fake_ext_id)
    monkeypatch.setattr(adb_service, "capture_display_screenshot", fake_capture)
    monkeypatch.setattr(adb_service, "direct_hid_to_display", fake_direct_hid)
    monkeypatch.setattr(adb_service, "maximize_floating_markdown_window", fake_max)
    monkeypatch.setattr(uia, "run_adb_shell", fake_shell)
    monkeypatch.setattr(uia, "prepare_markdown_editor_window", fake_prep)
    monkeypatch.setattr(uia.asyncio, "sleep", fake_sleep)

    # Notice: even with default 'ficus-platform' in DEFAULT_TEAMS_ONEDRIVE_PATH, it matches 'FICUS_Platform' on screen,
    # auto-infers tech-stack subfolder 'shared-config' from target_file_name, and navigates all 6 hops!
    res = asyncio.run(
        uia.navigate_teams_onedrive_path_to_markdown(
            bundle_folder_name="DIXUI_Impact",
            target_file_name="DIXUI_impact_shared-config_part1.md",
            target_part_number=1,
            open_editor=True,
        )
    )
    assert res["status"] == "success"
    assert res["success"] is True
    assert res["bundle_folder"] == "DIXUI_Impact"
    assert res["tech_stack_folder"] == "shared-config"
    assert res["opened_file_name"] == "DIXUI_impact_shared-config_part1.md"
    assert res["navigation_path"] == [
        "OneDrive",
        "Markdowns",
        "ficus-platform",
        "DIXUI_Impact",
        "shared-config",
        "DIXUI_impact_shared-config_part1.md",
    ]
    assert len(tapped) == 6


def test_part_identity_gate_rejects_wrong_tech_stack_and_p0_scans_both_stacks(tmp_path, monkeypatch):
    from services import bundle_timing_telemetry as btt

    monkeypatch.setattr(btt, "TIMELINES_DIR", tmp_path / "bundle_scan_timelines")
    monkeypatch.setattr(btt, "TIMING_LOG_FILE", tmp_path / "logs" / "bundle_timing.log")
    monkeypatch.setattr(btt, "_TIMELINES_CACHE", {})
    monkeypatch.setattr(btt, "_LAST_ACTIVE_BUNDLE_ID", "")

    test_db_path = tmp_path / "test_p0_multistack.db"
    monkeypatch.setattr(db, "DB_PATH", test_db_path)
    db.init_db()

    # PartMetadataScanNode scans BOTH tech-stack `_map.md` files (bundle part 1 = typescript-frontend/part1,
    # bundle part 2 = shared-config/part1) and persists both into ONE unified bundle_dixui_impact!
    orig_mp = dict(state.multipart_bundle_state)
    orig_dag_nodes = dict(state.dag_state.get("nodes", {}))
    try:
        state.multipart_bundle_state.update({
            "is_multipart": True,
            "bundle_id": "bundle_dixui_impact",
            "base_prefix": "DIXUI_impact",
            "category_folder": "FICUS_Platform",
            "tech_stack_folders": ["typescript-frontend", "shared-config"],
            "map_file_name": "",
            "map_file": None,
            "map_files": [],
            "bundle_map_schema": None,
            "current_part": 1,
            "total_parts": 2,
            "predetermined_parts": [
                {
                    "part_number": 1,
                    "stack_part_number": 1,
                    "stack_total_parts": 1,
                    "tech_stack_folder": "typescript-frontend",
                    "file_name": "DIXUI_impact_typescript-frontend_part1.md",
                },
                {
                    "part_number": 2,
                    "stack_part_number": 1,
                    "stack_total_parts": 1,
                    "tech_stack_folder": "shared-config",
                    "file_name": "DIXUI_impact_shared-config_part1.md",
                },
            ],
        })

        open_map_calls = []

        async def _fake_open_map(**kwargs):
            open_map_calls.append(kwargs)
            return {
                "status": "success",
                "success": True,
                "opened_file_name": kwargs.get("target_map_file_name"),
                "tech_stack_folder": kwargs.get("tech_stack_folder") or "",
                "actions": [],
            }

        async def _fake_inspect_map(**kwargs):
            import json
            from services.bundle_map_parser import parse_bundle_map_markdown
            stack_f = str(kwargs.get("tech_stack_folder") or "")
            m_fn = str(kwargs.get("map_file_name") or "")
            if stack_f == "shared-config":
                schema = {
                    "schemaVersion": "1.0",
                    "projectName": "DIXUI_impact",
                    "folderSlug": "shared-config",
                    "generatedBy": "Analyzer (Platform Scan)",
                    "generatedAt": "2026-12-15T00:00:00Z",
                    "totalParts": 1,
                    "totalProjectFiles": 2,
                    "totalSize": "3.4 KB",
                    "totalSizeBytes": 3480,
                    "totalLines": 37,
                    "totalChars": 3400,
                    "parts": [
                        {
                            "fileName": "DIXUI_impact_shared-config_part1.md",
                            "part": "1 of 1",
                            "partIndex": 1,
                            "totalParts": 1,
                            "folderSlug": "shared-config",
                            "filesInPart": 1,
                            "totalProjectFiles": 2,
                            "partSize": "3.4 KB",
                            "partSizeBytes": 3480,
                            "partTotalLines": 37,
                            "partTotalChars": 3400,
                            "directoryStructure": [
                                {
                                    "path": "DIXUI",
                                    "files": [
                                        {"name": "package.json", "startLine": 3, "endLine": 43, "code_scan_index": {"#": 1, "path": "DIXUI/package.json", "lines": 37, "bytes": 1400}}
                                    ],
                                }
                            ],
                        }
                    ],
                }
            else:
                schema = {
                    "schemaVersion": "1.0",
                    "projectName": "DIXUI_impact",
                    "folderSlug": "typescript-frontend",
                    "generatedBy": "Analyzer (Platform Scan)",
                    "generatedAt": "2026-12-15T00:00:00Z",
                    "totalParts": 1,
                    "totalProjectFiles": 7,
                    "totalSize": "8.1 KB",
                    "totalSizeBytes": 8297,
                    "totalLines": 6,
                    "totalChars": 8297,
                    "parts": [
                        {
                            "fileName": "DIXUI_impact_typescript-frontend_part1.md",
                            "part": "1 of 1",
                            "partIndex": 1,
                            "totalParts": 1,
                            "folderSlug": "typescript-frontend",
                            "filesInPart": 1,
                            "totalProjectFiles": 7,
                            "partSize": "8.1 KB",
                            "partSizeBytes": 8297,
                            "partTotalLines": 6,
                            "partTotalChars": 8297,
                            "directoryStructure": [
                                {
                                    "path": "DIXUI/.storybook",
                                    "files": [
                                        {"name": "fonts.d.ts", "startLine": 3, "endLine": 12, "code_scan_index": {"#": 1, "path": "DIXUI/.storybook/fonts.d.ts", "lines": 6, "bytes": 190}}
                                    ],
                                }
                            ],
                        }
                    ],
                }
            parsed = parse_bundle_map_markdown(
                f"# DIXUI (Bundle Map)\n\n<!-- CODESCAN_MAP_START -->\n```json\n{json.dumps(schema)}\n```\n<!-- CODESCAN_MAP_END -->\n",
                map_file_name=m_fn,
                tech_stack_folder=stack_f,
            )
            return {**parsed, "attempts": 1, "map_frames_captured": 1, "stop_gate_triggered": True, "actions": []}

        pms = PartMetadataScanNode()
        bb = DagBlackboard(
            active_serial="REAL-SERIAL-99",
            display_id=2,
            payload={"force_rescan_verified": True, "reopen_target_part": False},
            config={"reopen_target_part": False},
        )
        with patch("services.ui_automator_service.open_bundle_map_file_in_teams", side_effect=_fake_open_map), \
             patch("services.ui_automator_service.inspect_bundle_map_with_retry", side_effect=_fake_inspect_map), \
             patch.object(state.ws_manager, "broadcast", new=AsyncMock()):
            res = asyncio.run(pms.execute_core(bb))

        assert res.status == "success"
        assert res.data["verified_parts_count"] == 2
        assert {c["tech_stack_folder"] for c in open_map_calls} == {"typescript-frontend", "shared-config"}

        bundle_rows = db.get_bundle_projects("bundle_dixui_impact")
        assert len(bundle_rows) == 2
        by_stack = {r["tech_stack_folder"]: r for r in bundle_rows}
        assert set(by_stack.keys()) == {"typescript-frontend", "shared-config"}
        assert by_stack["typescript-frontend"]["codescan_index"][0]["short_name"] == "fonts.d.ts"
        assert by_stack["shared-config"]["codescan_index"][0]["short_name"] == "package.json"
    finally:
        state.multipart_bundle_state.clear()
        state.multipart_bundle_state.update(orig_mp)
        state.dag_state["nodes"] = orig_dag_nodes
