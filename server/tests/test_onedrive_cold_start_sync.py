"""Unit tests for Cold-Start Teams -> OneDrive-Only Sync & `_map.md`-First Zero-Re-Scan Engine."""

import asyncio
import sys
from pathlib import Path
from typing import Any, Dict, List

import cv2
import numpy as np
import pytest

SERVER_DIR = Path(__file__).resolve().parent.parent
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

import db
from services import onedrive_sync_scanner as oss


def _make_row(text: str, cx: int, cy: int, score: float = 0.99) -> Dict[str, Any]:
    return {
        "text": text,
        "norm_text": text,
        "cx": cx,
        "cy": cy,
        "tap_coords": [cx, cy],
        "bbox": [cx - 40, cy - 12, 80, 24],
        "score": score,
    }


def _dummy_png_bytes(w: int = 1280, h: int = 1024) -> bytes:
    img = np.zeros((h, w, 3), dtype=np.uint8)
    ok, buf = cv2.imencode(".png", img)
    assert ok
    return buf.tobytes()


# =============================================================================
# 1. STRICT ONEDRIVE-ONLY ISOLATION & FORBIDDEN TEAMS COMM GUARDRAILS
# =============================================================================


def test_forbidden_teams_comm_labels_blocked_and_onedrive_allowed():
    forbidden_samples = [
        "Chat",
        "Chat (3)",
        "Activity",
        "Activity 12",
        "Teams",
        "Channels",
        "Calendar",
        "Calls",
        "Meet",
        "Communities",
        "People",
        "General",
        "Posts",
        "New chat",
        "Type a message",
        "Search",
        "Copilot",
    ]
    for lbl in forbidden_samples:
        assert oss.is_forbidden_teams_comm_label(lbl) is True, f"Expected forbidden: {lbl}"
        with pytest.raises(oss.OneDriveIsolationViolationError):
            oss.assert_tap_is_onedrive_safe(
                target_label=lbl,
                matched_text=lbl,
                tap_xy=[60, 220],
                img_shape=(1024, 1280),
                in_onedrive_context=True,
            )

    allowed_samples = [
        "OneDrive",
        "My files",
        "Markdowns",
        "ficus-platform",
        "FICUS_Platform",
        "Internal open source",
        "internal_Open_source",
        "AstroUI",
        "Matrix",
        "Enigma",
        "Analyzer",
        "AstroUI_map.md",
        "CommonUI_develop_part8.md",
    ]
    for lbl in allowed_samples:
        assert oss.is_forbidden_teams_comm_label(lbl) is False, f"Should be allowed: {lbl}"
        oss.assert_tap_is_onedrive_safe(
            target_label=lbl,
            matched_text=lbl,
            tap_xy=[320, 420],
            img_shape=(1024, 1280),
            in_onedrive_context=True,
        )


def test_nav_rail_only_selection_ignores_onedrive_mention_inside_chat_content():
    # Teams cold-started on Chat screen; someone mentioned "OneDrive" inside a Chat thread (x=540, y=420),
    # while the real Teams nav-rail "OneDrive" icon is on the left edge (x=56, y=680).
    rows = [
        _make_row("Activity", 56, 180),
        _make_row("Chat", 56, 260),
        _make_row("Teams", 56, 340),
        _make_row("Calendar", 56, 420),
        _make_row("Calls", 56, 500),
        _make_row("OneDrive", 56, 680),
        _make_row("Chat", 260, 120),
        _make_row("OneDrive", 540, 420),  # Mention inside Chat message body!
        _make_row("Type a message", 640, 940),
    ]
    ctx = oss.detect_teams_screen_context(rows, (1024, 1280))
    assert ctx["screen_context"] == "teams_comms_home"
    assert ctx["in_onedrive"] is False
    assert ctx["comm_surface_visible"] is True

    # Tapping the Chat-body "OneDrive" mention MUST raise OneDriveIsolationViolationError!
    with pytest.raises(oss.OneDriveIsolationViolationError):
        oss.assert_tap_is_onedrive_safe(
            target_label="OneDrive",
            matched_text="OneDrive",
            tap_xy=[540, 420],
            img_shape=(1024, 1280),
            in_onedrive_context=False,
            in_more_sheet=False,
        )

    # `_find_nav_rail_row` MUST select ONLY the left-rail OneDrive icon (56, 680)!
    chosen = oss._find_nav_rail_row(rows, "OneDrive", 1280, 1024, allow_more_sheet=False)
    assert chosen is not None
    assert chosen["tap_coords"] == [56, 680]
    oss.assert_tap_is_onedrive_safe(
        target_label="OneDrive",
        matched_text="OneDrive",
        tap_xy=chosen["tap_coords"],
        img_shape=(1024, 1280),
        in_onedrive_context=False,
        in_more_sheet=False,
    )

    # Inside the `More` overflow sheet, tapping `"OneDrive"` in the sheet body IS allowed!
    oss.assert_tap_is_onedrive_safe(
        target_label="OneDrive",
        matched_text="OneDrive",
        tap_xy=[540, 420],
        img_shape=(1024, 1280),
        in_onedrive_context=False,
        in_more_sheet=True,
    )


def test_find_and_tap_text_refuses_forbidden_comm_and_never_scrolls_chat(monkeypatch):
    from services import adb_service as adb
    from services import ui_automator_service as uia

    adb_cmds: List[str] = []

    async def fake_adb_shell(cmd: str, serial=None, timeout=2.5):
        adb_cmds.append(cmd)
        return ""

    async def fake_capture(*args, **kwargs):
        return _dummy_png_bytes()

    async def fake_auth(ser, disp_id, snap, actions):
        return snap

    chat_rows = [
        _make_row("Activity", 56, 180),
        _make_row("Chat", 56, 260),
        _make_row("Teams", 56, 340),
        _make_row("Type a message", 640, 940),
    ]

    monkeypatch.setattr(uia, "run_adb_shell", fake_adb_shell)
    monkeypatch.setattr(adb, "capture_display_screenshot", fake_capture)
    monkeypatch.setattr(uia, "_ensure_teams_authenticated_if_needed", fake_auth)
    monkeypatch.setattr(uia, "_ocr_desktop_rows", lambda img: chat_rows)

    actions: List[str] = []
    # 1. Directly requesting a forbidden Teams communication label MUST be blocked with 0 ADB calls!
    res_chat = asyncio.run(
        uia._find_and_tap_text_on_desktop("SER123", 2, "Chat", actions, max_scrolls=2, enforce_onedrive_only=True)
    )
    assert res_chat["found"] is False
    assert res_chat.get("blocked_forbidden_comm") is True
    assert adb_cmds == []

    # 2. Searching for "Markdowns" while Teams is on the Chat screen MUST NEVER swipe/scroll Chat!
    res_md = asyncio.run(
        uia._find_and_tap_text_on_desktop("SER123", 2, "Markdowns", actions, max_scrolls=3, enforce_onedrive_only=True)
    )
    assert res_md["found"] is False
    assert not any("swipe" in c for c in adb_cmds), f"Must never scroll Chat pane! cmds={adb_cmds}"
    assert not any("tap" in c for c in adb_cmds), f"Must never tap Chat pane! cmds={adb_cmds}"


# =============================================================================
# 2. DELICATE DUAL-PIN SEPARATION & SINGLE-TRY LOCKOUT PROTECTION
# =============================================================================


def test_cold_start_rejects_swapped_pins_and_obeys_lockout_guard(monkeypatch):
    from services import adb_service as adb

    # Swapped Phone PIN (2992) rejected immediately
    r1 = asyncio.run(oss.cold_start_teams_to_onedrive_markdowns(phone_pin="2992", teams_pin="2992"))
    assert r1["success"] is False
    assert r1["lockout_protected"] is True

    # Swapped Teams PIN (1213) rejected immediately
    r2 = asyncio.run(oss.cold_start_teams_to_onedrive_markdowns(phone_pin="1213", teams_pin="1213"))
    assert r2["success"] is False
    assert r2["lockout_protected"] is True

    # Active lockout guard halts immediately with zero ADB commands
    async def fake_serial(s=None):
        return "192.168.86.98:36991"

    async def fake_ext_id(s):
        return 2

    monkeypatch.setattr(adb, "get_active_adb_serial", fake_serial)
    monkeypatch.setattr(adb, "detect_external_display_id", fake_ext_id)
    monkeypatch.setattr(
        adb,
        "get_teams_pin_lockout_guard",
        lambda: {"locked": True, "failure_reason": "Single-try lockout active"},
    )
    r3 = asyncio.run(oss.cold_start_teams_to_onedrive_markdowns(phone_pin="1213", teams_pin="2992"))
    assert r3["success"] is False
    assert r3["status"] == "blocked_lockout_guard"
    assert r3["lockout_protected"] is True


def test_delicate_auth_enforces_max_single_pin_attempt(monkeypatch):
    from services import adb_service as adb

    pin_calls = 0

    monkeypatch.setattr(adb, "get_teams_pin_lockout_guard", lambda: {"locked": False})

    async def fake_detect(*args, **kwargs):
        return {"auth_type": "pin", "details": "Teams PIN prompt"}

    async def fake_auto_pin(*args, **kwargs):
        nonlocal pin_calls
        pin_calls += 1
        return {"status": "ok", "verified_cleared": True, "actions": ["Entered Teams PIN"]}

    async def fake_cap(*args, **kwargs):
        return _dummy_png_bytes()

    monkeypatch.setattr(adb, "detect_auth_screen_type", fake_detect)
    monkeypatch.setattr(adb, "auto_handle_pin_authentication", fake_auto_pin)
    monkeypatch.setattr(adb, "capture_display_screenshot", fake_cap)

    budget = {"attempts": 0}
    actions: List[str] = []
    # First prompt -> 1 delicate attempt allowed
    first = asyncio.run(
        oss._delicate_check_teams_auth("SER", 2, _dummy_png_bytes(), actions, teams_pin="2992", auth_budget=budget)
    )
    assert first["ok"] is True
    assert pin_calls == 1

    # Second prompt in same cold-start session -> MUST halt delicately with ZERO second retry!
    second = asyncio.run(
        oss._delicate_check_teams_auth("SER", 2, _dummy_png_bytes(), actions, teams_pin="2992", auth_budget=budget)
    )
    assert second["ok"] is False
    assert second["lockout_protected"] is True
    assert second["auth_type"] == "pin_budget_exhausted"
    assert pin_calls == 1


# =============================================================================
# 3. END-TO-END MOCKED COLD-START FROM CLOSED TEAMS -> ONEDRIVE -> MARKDOWNS
# =============================================================================


def test_cold_start_from_closed_teams_via_more_to_onedrive_markdowns(monkeypatch):
    from services import adb_service as adb
    from services import ui_automator_service as uia

    # Stage progression:
    # 0: Closed desktop (before launch)
    # 1: Teams cold-started on Chat screen (with 'More' in left nav rail)
    # 2: Teams 'More' sheet open (showing 'OneDrive' tile)
    # 3: Inside OneDrive Home ('My files' tab visible)
    # 4: Inside OneDrive -> My files ('Markdowns' folder visible)
    # 5: Inside OneDrive -> My files -> Markdowns ('ficus-platform' & 'Internal open source' visible!)
    stage = {"idx": 0}
    tapped_log: List[str] = []

    stage_rows = {
        0: [_make_row("Chrome", 400, 960)],
        1: [
            _make_row("Activity", 56, 180),
            _make_row("Chat", 56, 260),
            _make_row("Teams", 56, 340),
            _make_row("More", 56, 720),
            _make_row("Chat", 260, 120),
            _make_row("Type a message", 640, 940),
        ],
        2: [
            _make_row("Activity", 56, 180),
            _make_row("Chat", 56, 260),
            _make_row("Apps", 300, 220),
            _make_row("OneDrive", 320, 420),
            _make_row("Planner", 520, 420),
        ],
        3: [
            _make_row("OneDrive", 240, 120),
            _make_row("Recent", 220, 220),
            _make_row("My files", 380, 220),
        ],
        4: [
            _make_row("My files", 240, 120),
            _make_row("Markdowns", 260, 320),
            _make_row("Modified by User on 01/02/27", 260, 355),
        ],
        5: [
            _make_row("Markdowns", 240, 120),
            _make_row("ficus-platform", 260, 310),
            _make_row("Internal open source", 260, 410),
            _make_row("Modified by User on 01/02/27", 260, 445),
        ],
    }

    async def fake_serial(s=None):
        return "192.168.86.98:36991"

    async def fake_ext_id(s):
        return 2

    async def fake_lock_state(s):
        return {"locked": False, "showing": False, "input_restricted": False}

    async def fake_direct_hid(*args, **kwargs):
        return True

    async def fake_max_win(*args, **kwargs):
        return {"maximized": True}

    async def fake_adb_shell(cmd: str, serial=None, timeout=2.5):
        if "pidof com.microsoft.teams" in cmd:
            return ""  # Teams is completely closed!
        if "am start -n com.microsoft.teams" in cmd:
            stage["idx"] = 1  # Teams cold-starts onto Chat screen!
            tapped_log.append("LAUNCH_TEAMS")
        elif "tap 56 720" in cmd:
            stage["idx"] = 2  # Tapped left-rail 'More'
            tapped_log.append("TAP_NAV_MORE")
        elif "tap 320 420" in cmd:
            stage["idx"] = 3  # Tapped 'OneDrive' in More sheet
            tapped_log.append("TAP_SHEET_ONEDRIVE")
        elif "tap 380 220" in cmd:
            stage["idx"] = 4  # Tapped 'My files'
            tapped_log.append("TAP_MY_FILES")
        elif "tap 260 320" in cmd:
            stage["idx"] = 5  # Tapped 'Markdowns'
            tapped_log.append("TAP_MARKDOWNS")
        return ""

    async def fake_cap(*args, **kwargs):
        return _dummy_png_bytes()

    async def fake_detect_auth(*args, **kwargs):
        return {"auth_type": "none"}

    async def fake_sleep(_sec):
        return None

    def fake_fscan(img):
        idx = stage["idx"]
        if idx == 5:
            return {
                "is_folder_view": True,
                "folder_name": "Markdowns",
                "files": [],
                "map_files": [],
                "subfolders": [
                    {"name": "ficus-platform", "tap_coords": [260, 310]},
                    {"name": "Internal open source", "tap_coords": [260, 410]},
                ],
            }
        if idx == 4:
            return {
                "is_folder_view": True,
                "folder_name": "My files",
                "files": [],
                "map_files": [],
                "subfolders": [{"name": "Markdowns", "tap_coords": [260, 320]}],
            }
        return {"is_folder_view": False, "folder_name": "", "files": [], "map_files": [], "subfolders": []}

    monkeypatch.setattr(adb, "get_active_adb_serial", fake_serial)
    monkeypatch.setattr(adb, "detect_external_display_id", fake_ext_id)
    monkeypatch.setattr(adb, "get_teams_pin_lockout_guard", lambda: {"locked": False})
    monkeypatch.setattr(adb, "detect_phone_lockscreen_state", fake_lock_state)
    monkeypatch.setattr(adb, "direct_hid_to_display", fake_direct_hid)
    monkeypatch.setattr(adb, "maximize_floating_markdown_window", fake_max_win)
    monkeypatch.setattr(adb, "run_adb_shell", fake_adb_shell)
    monkeypatch.setattr(uia, "run_adb_shell", fake_adb_shell)
    monkeypatch.setattr(adb, "capture_display_screenshot", fake_cap)
    monkeypatch.setattr(adb, "detect_auth_screen_type", fake_detect_auth)
    async def fake_auth_pass(s, d, snap, a):
        return snap

    monkeypatch.setattr(uia, "_ensure_teams_authenticated_if_needed", fake_auth_pass)
    monkeypatch.setattr(uia, "_ocr_desktop_rows", lambda img: stage_rows[stage["idx"]])
    monkeypatch.setattr(uia, "scan_folder_markdown_files_cv", fake_fscan)
    monkeypatch.setattr(oss.asyncio, "sleep", fake_sleep)
    monkeypatch.setattr(uia.asyncio, "sleep", fake_sleep)

    res = asyncio.run(oss.cold_start_teams_to_onedrive_markdowns(phone_pin="1213", teams_pin="2992"))
    assert res["success"] is True
    assert res["cold_started"] is True
    assert res["in_onedrive"] is True
    assert res["current_folder"] == "Markdowns"
    assert tapped_log == [
        "LAUNCH_TEAMS",
        "TAP_NAV_MORE",
        "TAP_SHEET_ONEDRIVE",
        "TAP_MY_FILES",
        "TAP_MARKDOWNS",
    ]


# =============================================================================
# 4. SQLITE SNAPSHOTS + `_map.md`-FIRST CHANGE DETECTION + ZERO-RE-SCAN DIFF
# =============================================================================


def test_onedrive_sync_snapshots_and_map_first_sync_plan(tmp_path, monkeypatch):
    test_db = tmp_path / "test_onedrive_sync.db"
    monkeypatch.setattr(db, "DB_PATH", test_db)
    db.close_thread_connection()
    db.init_db()

    # Seed previous snapshots for already-known bundles
    db.upsert_onedrive_sync_snapshot(
        category_folder="ficus-platform",
        bundle_folder="MockInsuranceProviderAdapter_develop",
        map_file_name="MockInsuranceProviderAdapter_develop_map.md",
        map_size_kb=22.4,
        map_modified_label="Modified by User on 12/30/26",
        part_count=1,
        sync_status="UP_TO_DATE_SKIP",
        mark_synced=True,
    )
    db.upsert_onedrive_sync_snapshot(
        category_folder="ficus-platform",
        bundle_folder="CommonUI_develop",
        map_file_name="CommonUI_develop_map.md",
        map_size_kb=675.6,
        map_modified_label="Modified by User on 12/30/26",
        part_count=9,
        sync_status="RESUME_INCOMPLETE",
    )
    db.upsert_onedrive_sync_snapshot(
        category_folder="Internal open source",
        bundle_folder="Analyzer",
        subfolder="analyzer-port-changes_26-12-30-10-13am",
        map_file_name="analyzer-port-changes_26-12-30-10-13am_map.md",
        map_size_kb=18.2,
        map_modified_label="Modified by User on 12/30/26",
        part_count=3,
        sync_status="UP_TO_DATE_SKIP",
        mark_synced=True,
    )

    # Mock verification matrix matching current DB state
    fake_matrix = {
        "bundles": [
            {
                "bundle_id": "bundle_mockinsurance",
                "bundle_name": "MockInsuranceProviderAdapter_develop",
                "total_parts": 1,
                "captured_parts": 1,
                "verified_100pct_parts": 1,
                "total_files": 69,
                "matched_files": 69,
                "parts": [
                    {"part_number": 1, "part_file_name": "MockInsuranceProviderAdapter_develop_part1.md", "project_id": "p_mock", "capture_complete": True, "ocr_verified_100pct": True, "next_action": "complete"}
                ],
            },
            {
                "bundle_id": "bundle_commonui",
                "bundle_name": "CommonUI_develop",
                "total_parts": 9,
                "captured_parts": 7,
                "verified_100pct_parts": 0,
                "total_files": 1816,
                "matched_files": 1163,
                "parts": [
                    {"part_number": 1, "part_file_name": "CommonUI_develop_part1.md", "project_id": "p_c1", "capture_complete": True, "ocr_verified_100pct": False, "next_action": "verify_and_heal"},
                    {"part_number": 8, "part_file_name": "CommonUI_develop_part8.md", "project_id": "p_c8", "capture_complete": False, "ocr_verified_100pct": False, "next_action": "capture"},
                ],
            },
            {
                "bundle_id": "bundle_analyzer",
                "bundle_name": "analyzer-port-changes_26-12-30-10-13am",
                "total_parts": 3,
                "captured_parts": 3,
                "verified_100pct_parts": 3,
                "total_files": 29,
                "matched_files": 29,
                "parts": [
                    {"part_number": 1, "part_file_name": "analyzer_part1.md", "project_id": "p_a1", "capture_complete": True, "ocr_verified_100pct": True, "next_action": "complete"},
                ],
            },
        ]
    }
    from services import autonomous_bundle_orchestrator as abo
    monkeypatch.setattr(abo, "compute_all_bundles_verification_matrix", lambda: fake_matrix)

    # Simulate live OneDrive discovery across BOTH roots (`ficus-platform` + `Internal open source`)
    discovered = [
        # 1. Unchanged + 100% done -> UP_TO_DATE_SKIP
        {
            "category_folder": "ficus-platform",
            "bundle_folder": "MockInsuranceProviderAdapter_develop",
            "subfolder": "",
            "map_file_name": "MockInsuranceProviderAdapter_develop_map.md",
            "map_size_kb": 22.4,
            "map_modified_label": "Modified by User on 12/30/26",
            "part_count": 1,
        },
        # 2. Unchanged _map.md + incomplete parts -> RESUME_INCOMPLETE (skip _map.md capture!)
        {
            "category_folder": "ficus-platform",
            "bundle_folder": "CommonUI_develop",
            "subfolder": "",
            "map_file_name": "CommonUI_develop_map.md",
            "map_size_kb": 675.6,
            "map_modified_label": "Modified by User on 12/30/26",
            "part_count": 9,
        },
        # 3. Brand-new AstroUI drop under ficus-platform -> NEW_BUNDLE!
        {
            "category_folder": "ficus-platform",
            "bundle_folder": "AstroUI",
            "subfolder": "",
            "map_file_name": "AstroUI_map.md",
            "map_size_kb": 145.0,
            "map_modified_label": "Modified by User on 01/02/27",
            "part_count": 4,
        },
        # 4. Existing Analyzer bundle whose _map.md size & date changed -> MAP_CHANGED_SYNC!
        {
            "category_folder": "Internal open source",
            "bundle_folder": "Analyzer",
            "subfolder": "analyzer-port-changes_26-12-30-10-13am",
            "map_file_name": "analyzer-port-changes_26-12-30-10-13am_map.md",
            "map_size_kb": 21.8,
            "map_modified_label": "Modified by User on 01/02/27",
            "part_count": 4,
        },
        # 5. Brand-new Matrix & Enigma drops under Internal open source -> NEW_BUNDLE!
        {
            "category_folder": "Internal open source",
            "bundle_folder": "Matrix",
            "subfolder": "",
            "map_file_name": "Matrix_map.md",
            "map_size_kb": 88.5,
            "map_modified_label": "Modified by User on 01/02/27",
            "part_count": 2,
        },
        {
            "category_folder": "Internal open source",
            "bundle_folder": "Enigma",
            "subfolder": "",
            "map_file_name": "",
            "map_size_kb": 0.0,
            "map_modified_label": "",
            "part_count": 0,
        },
    ]

    plan = oss.compute_onedrive_sync_plan(discovered_bundles=discovered)
    by_name = {b["effective_bundle_name"]: b for b in plan["bundles"]}

    assert by_name["MockInsuranceProviderAdapter_develop"]["sync_status"] == "UP_TO_DATE_SKIP"
    assert by_name["MockInsuranceProviderAdapter_develop"]["skip_map_capture"] is True
    assert by_name["MockInsuranceProviderAdapter_develop"]["skip_all_parts"] is True

    assert by_name["CommonUI_develop"]["sync_status"] == "RESUME_INCOMPLETE"
    assert by_name["CommonUI_develop"]["skip_map_capture"] is True
    assert len(by_name["CommonUI_develop"]["incomplete_parts"]) == 2

    assert by_name["AstroUI"]["sync_status"] == "NEW_BUNDLE"
    assert by_name["AstroUI"]["needs_map_capture"] is True
    assert by_name["AstroUI"]["category_folder"] == "ficus-platform"

    assert by_name["analyzer-port-changes_26-12-30-10-13am"]["sync_status"] == "MAP_CHANGED_SYNC"
    assert by_name["analyzer-port-changes_26-12-30-10-13am"]["needs_map_capture"] is True
    assert by_name["analyzer-port-changes_26-12-30-10-13am"]["diff_against_reproduced_files"] is True

    assert by_name["Matrix"]["sync_status"] == "NEW_BUNDLE"
    assert by_name["Matrix"]["category_folder"] == "Internal open source"

    assert by_name["Enigma"]["sync_status"] == "EMPTY_OR_NO_MAP"

    assert plan["counts"] == {
        "UP_TO_DATE_SKIP": 1,
        "NEW_BUNDLE": 2,
        "MAP_CHANGED_SYNC": 1,
        "RESUME_INCOMPLETE": 1,
        "EMPTY_OR_NO_MAP": 1,
    }
    assert plan["has_changes_to_sync"] is True
    db.close_thread_connection()


def test_diff_map_json_never_rescans_100pct_reproduced_files():
    existing_reproduced = [
        {
            "path": "AstroUI/src/App.tsx",
            "verification_status": "matched",
            "lines": 120,
            "bytes": 4200,
            "chars": 4190,
            "project_id": "proj_astro_p1",
        },
        {
            "path": "AstroUI/src/index.ts",
            "verification_status": "matched",
            "lines": 15,
            "bytes": 410,
            "chars": 410,
            "project_id": "proj_astro_p1",
        },
        {
            "path": "AstroUI/src/Header.tsx",
            "verification_status": "matched",
            "lines": 80,
            "bytes": 2600,
            "chars": 2595,
            "project_id": "proj_astro_p2",
        },
        {
            "path": "AstroUI/src/Footer.tsx",
            "verification_status": "matched",
            "lines": 50,
            "bytes": 1500,
            "chars": 1500,
            "project_id": "proj_astro_p2",
        },
        {
            "path": "AstroUI/src/PendingWidget.tsx",
            "verification_status": "mismatch",
            "lines": 40,
            "bytes": 1200,
            "chars": 1200,
            "project_id": "proj_astro_p2",
        },
    ]

    new_map_files = [
        # Part 1: ALL unchanged -> Part 1 MUST be completely skipped!
        {"path": "AstroUI/src/App.tsx", "part_number": 1, "lines": 120, "bytes": 4200, "chars": 4190},
        {"path": "AstroUI/src/index.ts", "part_number": 1, "lines": 15, "bytes": 410, "chars": 410},
        # Part 2: 1 unchanged (skipped), 1 modified (bytes changed), 1 incomplete, 1 brand-new -> ONLY Part 2 captured!
        {"path": "AstroUI/src/Header.tsx", "part_number": 2, "lines": 80, "bytes": 2600, "chars": 2595},
        {"path": "AstroUI/src/Footer.tsx", "part_number": 2, "lines": 52, "bytes": 1612, "chars": 1612},
        {"path": "AstroUI/src/PendingWidget.tsx", "part_number": 2, "lines": 40, "bytes": 1200, "chars": 1200},
        {"path": "AstroUI/src/NewDashboard.tsx", "part_number": 2, "lines": 200, "bytes": 7400, "chars": 7390},
    ]

    diff = oss.diff_map_json_against_reproduced_files(new_map_files, existing_reproduced)
    assert diff["parts_to_skip"] == [1]
    assert diff["parts_to_capture"] == [2]
    assert diff["unchanged_100pct_skip_count"] == 3
    assert diff["modified_rescan_count"] == 1
    assert diff["incomplete_rescan_count"] == 1
    assert diff["new_file_scan_count"] == 1
    assert diff["lines_saved"] == 120 + 15 + 80
    assert diff["bytes_saved"] == 4200 + 410 + 2600

    by_path = {f["normalized_path"]: f for f in diff["files"]}
    assert by_path["AstroUI/src/App.tsx"]["auto_skip"] is True
    assert by_path["AstroUI/src/App.tsx"]["carry_forward_project_id"] == "proj_astro_p1"
    assert by_path["AstroUI/src/Footer.tsx"]["status"] == "modified_rescan"
    assert by_path["AstroUI/src/Footer.tsx"]["changed_attributes"] == ["lines", "bytes", "chars"]
    assert by_path["AstroUI/src/PendingWidget.tsx"]["status"] == "incomplete_rescan"
    assert by_path["AstroUI/src/NewDashboard.tsx"]["status"] == "new_file_scan"
