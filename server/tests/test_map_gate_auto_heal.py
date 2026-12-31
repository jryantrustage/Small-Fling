"""
Regression tests for automatic G1 `_map.md` self-healing before G2/G3 and scaled
coarse-seek hops when resuming large partial `_map.md` gaps (CommonUI_develop_map.md
11,315-line / 48.0% integrity gate halt fix).
"""

from __future__ import annotations

import asyncio
import json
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
from routers import dag_helpers as dh
from services import state
import services.ui_automator_service as uas


def _write_incomplete_commonui_snapshot(snap_path: Path) -> None:
    snap_path.parent.mkdir(parents=True, exist_ok=True)
    snap_path.write_text(
        json.dumps({
            "bundle_id": "bundle_commonui_develop",
            "bundle_name": "CommonUI_develop",
            "map_file_name": "CommonUI_develop_map.md",
            "parse_mode": "blocked_by_gaps",
            "gap_count": 1,
            "capture_gap_count": 1,
            "missing_lines_count": 11315,
            "gap_ranges": [[10467, 21781]],
            "pre_ocr_gate_passed": False,
            "ocr_blocked_by_gaps": True,
            "stop_gate_triggered": False,
            "stop_gate_reason": "ocr_blocked_by_capture_gaps",
            "total_parts": 9,
            "parts": [],
            "audit": {
                "passed": False,
                "integrity_pct": 0.0,
                "checks_passed": 0,
                "checks_total": 8,
                "coverage_pct": 48.05,
                "gap_count": 1,
                "missing_lines_count": 11315,
                "discrepancies": ["Line Continuity (Zero Gaps): Capture covers 10,466/21,781 lines (48.0%, 1 gap(s))"],
                "checks": [{"id": "line_continuity", "passed": False}],
            },
        }),
        encoding="utf-8",
    )


def _write_passing_commonui_snapshot(snap_path: Path) -> None:
    snap_path.parent.mkdir(parents=True, exist_ok=True)
    snap_path.write_text(
        json.dumps({
            "bundle_id": "bundle_commonui_develop",
            "bundle_name": "CommonUI_develop",
            "map_file_name": "CommonUI_develop_map.md",
            "parse_mode": "strict_json",
            "gap_count": 0,
            "capture_gap_count": 0,
            "missing_lines_count": 0,
            "pre_ocr_gate_passed": True,
            "ocr_blocked_by_gaps": False,
            "stop_gate_triggered": True,
            "total_parts": 9,
            "parts": [{"part_number": i, "file_name": f"CommonUI_develop_part{i}.md"} for i in range(1, 10)],
            "audit": {
                "passed": True,
                "integrity_pct": 100.0,
                "checks_passed": 8,
                "checks_total": 8,
                "coverage_pct": 100.0,
                "gap_count": 0,
                "missing_lines_count": 0,
                "discrepancies": [],
                "checks": [{"id": "line_continuity", "passed": True}],
            },
        }),
        encoding="utf-8",
    )


@pytest.fixture
def isolated_env(tmp_path, monkeypatch):
    test_db_path = tmp_path / "rehydrate.db"
    snap_dir = tmp_path / "bundle_maps"
    snap_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(db, "DB_PATH", test_db_path)
    db.init_db()
    proj = db.create_project(
        name="CommonUI_develop_part2",
        bundle_id="bundle_commonui_develop",
        bundle_name="CommonUI_develop",
        part_number=2,
        total_parts=9,
        part_file_name="CommonUI_develop_part2.md",
    )
    db.activate_project(proj["id"])
    orig_nodes = dict(state.dag_state.get("nodes") or {})
    state.dag_state.setdefault("nodes", {})["part_metadata_scan"] = {"status": "idle"}
    snap_path = snap_dir / "bundle_commonui_develop_map.json"
    yield proj, snap_path
    state.dag_state["nodes"] = orig_nodes


def test_g3_auto_heals_incomplete_map_preserving_partial_frames_and_continues(isolated_env):
    proj, snap_path = isolated_env
    pid = proj["id"]
    _write_incomplete_commonui_snapshot(snap_path)
    captured_g1_call = {}

    async def _fake_g1(**kwargs):
        captured_g1_call.update(kwargs)
        _write_passing_commonui_snapshot(snap_path)
        return {"status": "success", "map_integrity_passed": True}

    reopen_mock = AsyncMock(return_value={"success": True, "opened_file_name": "CommonUI_develop_part2.md"})
    with (
        patch.object(dh, "get_active_adb_serial", new=AsyncMock(return_value="real_device_123")),
        patch.object(dh, "emit_dag_telemetry_event", new=AsyncMock()),
        patch.object(state.ws_manager, "broadcast", new=AsyncMock()),
        patch.object(dh, "execute_dag_group_markdown_file_change", new=AsyncMock(side_effect=_fake_g1)),
        patch.object(uas, "open_specific_bundle_part_in_teams", new=reopen_mock),
    ):
        res = asyncio.run(
            dh._ensure_g1_map_integrity_or_auto_heal(
                project_id=pid,
                target_group="part_capture_alignment",
                serial="real_device_123",
                payload={},
            )
        )

    assert res is None
    g1_payload = captured_g1_call["payload"]
    assert g1_payload["force_rescan_verified"] is False
    assert g1_payload["reuse_captured_map_frames"] is True
    assert g1_payload["reuse_parsed_map_json"] is True
    assert g1_payload["map_file_name"] == "CommonUI_develop_map.md"
    assert g1_payload["_inside_g1_map_auto_heal"] is True
    assert reopen_mock.await_count == 1
    assert reopen_mock.await_args.kwargs["target_file_name"] == "CommonUI_develop_part2.md"
    assert db.get_active_project()["id"] == pid


def test_g3_auto_heal_fails_closed_if_g1_still_incomplete(isolated_env):
    proj, snap_path = isolated_env
    pid = proj["id"]
    _write_incomplete_commonui_snapshot(snap_path)

    async def _fake_g1_incomplete(**kwargs):
        # Leave snapshot incomplete (1 gap, 11,315 missing lines)
        return {"status": "error", "map_integrity_passed": False, "error": "still incomplete"}

    with (
        patch.object(dh, "get_active_adb_serial", new=AsyncMock(return_value="real_device_123")),
        patch.object(dh, "emit_dag_telemetry_event", new=AsyncMock()),
        patch.object(state.ws_manager, "broadcast", new=AsyncMock()),
        patch.object(dh, "execute_dag_group_markdown_file_change", new=AsyncMock(side_effect=_fake_g1_incomplete)),
        patch.object(uas, "open_specific_bundle_part_in_teams", new=AsyncMock()),
    ):
        res = asyncio.run(
            dh._ensure_g1_map_integrity_or_auto_heal(
                project_id=pid,
                target_group="part_capture_alignment",
                serial="real_device_123",
                payload={},
            )
        )

    assert isinstance(res, dict)
    assert res["status"] == "error"
    assert res["blocked_by_map_gate"] is True
    assert res["map_integrity_passed"] is False
    assert res["auto_heal_attempted"] is True


def test_mock_serial_skips_auto_heal_by_default_and_blocks_immediately(isolated_env):
    proj, snap_path = isolated_env
    pid = proj["id"]
    _write_incomplete_commonui_snapshot(snap_path)
    g1_mock = AsyncMock()

    with (
        patch.object(dh, "get_active_adb_serial", new=AsyncMock(return_value="mock:1234")),
        patch.object(dh, "emit_dag_telemetry_event", new=AsyncMock()),
        patch.object(state.ws_manager, "broadcast", new=AsyncMock()),
        patch.object(dh, "execute_dag_group_markdown_file_change", new=g1_mock),
    ):
        res = asyncio.run(
            dh.execute_dag_group_capture_alignment(
                serial="mock:1234",
                project_id=pid,
            )
        )

    assert g1_mock.await_count == 0
    assert res["status"] == "error"
    assert res["blocked_by_map_gate"] is True
    assert res["map_integrity_passed"] is False


def _make_png(seed: int) -> bytes:
    img = np.zeros((100, 180, 3), dtype=np.uint8)
    img[:, :, 0] = (seed * 29) % 255
    img[:, :, 1] = (seed * 53) % 255
    img[:, :, 2] = (seed * 97 + 15) % 255
    cv2.putText(img, f"L{seed}", (8, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2)
    ok, buf = cv2.imencode(".png", img)
    assert ok
    return buf.tobytes()


def test_arrow_align_for_gap_scales_coarse_hops_for_large_resume_distance(tmp_path):
    """
    When resuming a large partial map (e.g. L1..L10,466 preserved, EOF=10,566) from L1,
    coarse seeking must allow MORE than 1 hop with dynamically scaled max_attempts before
    finishing the tail gap cleanly via arrowing DOWN.
    """
    frames_dir = tmp_path / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    slug = "commonui_develop_map_md"

    # Seed one verified range representing L1..L10,466 (minimal PNG on disk for the last frame)
    fp = frames_dir / f"p0_map_{slug}_pg1.png"
    fp.write_bytes(_make_png(1))
    preserved = [{
        "page_index": 1,
        "frame_id": f"p0_map_{slug}_pg1",
        "filename": fp.name,
        "file_path": str(fp),
        "file_size": fp.stat().st_size,
        "top_line": 1,
        "safe_bottom_line": 10466,
        "bottom_line": 10466,
        "lines_count": 10466,
        "has_codescan_map_start": True,
        "has_codescan_map_end": False,
    }]

    eof_line = 10546
    page_lines = 20
    sim_state = {"cur_top": 1, "nav_calls": [], "arrow_deltas": []}

    def _probe_now():
        t = sim_state["cur_top"]
        b = min(eof_line, t + page_lines - 1)
        return {
            "ok": True,
            "top_line": t,
            "safe_bottom_line": b,
            "bottom_line": b,
            "gutter_map": [(304.0 + i * 27.0, ln) for i, ln in enumerate(range(t, b + 1))],
            "pitch_y": 27.0,
            "top_row_y": 304.0,
            "visible_visual_rows": page_lines,
            "caret_zone": "bottom",
            "caret_row_idx": page_lines - 1,
            "has_codescan_map_start": t == 1,
            "has_codescan_map_end": b >= eof_line,
            "codescan_map_end_line": eof_line if b >= eof_line else 0,
        }

    async def _fake_capture(ser, disp_id, act_log, ensure_auth=True):
        raw = _make_png(sim_state["cur_top"])
        return raw, cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)

    async def _fake_nav(target_top: int, **kwargs):
        sim_state["nav_calls"].append({"target_top": target_top, **kwargs})
        # First coarse hop only advances 6,000 lines (simulating focus tap / shorter page stride),
        # forcing a SECOND coarse hop to reach within 240 lines of L10,466!
        if len(sim_state["nav_calls"]) == 1:
            sim_state["cur_top"] = 6001
        else:
            sim_state["cur_top"] = max(1, min(eof_line - page_lines + 1, int(target_top)))
        return {
            "status": "ok",
            "reached": sim_state["cur_top"] == target_top,
            "actual_top": sim_state["cur_top"],
            "actual_bottom": min(eof_line, sim_state["cur_top"] + page_lines - 1),
            "snapshot_bytes": _make_png(sim_state["cur_top"]),
        }

    async def _fake_step(delta_lines: int, **kwargs):
        d = int(delta_lines)
        sim_state["arrow_deltas"].append(d)
        if d > 0:
            step = max(1, d - (page_lines - 2) if d > page_lines else d)
            sim_state["cur_top"] = min(eof_line - page_lines + 1, sim_state["cur_top"] + step)
        elif d < 0:
            mag = abs(d)
            step = max(1, mag - (page_lines - 1) if mag >= page_lines else mag)
            sim_state["cur_top"] = max(1, sim_state["cur_top"] - step)
        return {"status": "ok"}

    def _fake_ocr(captured_pages, **kwargs):
        return {
            "success": True,
            "status": "ok",
            "parse_mode": "strict_json",
            "gap_count": 0,
            "capture_gap_count": 0,
            "missing_lines_count": 0,
            "pre_ocr_gate_passed": True,
            "ocr_blocked_by_gaps": False,
            "map_file_name": "CommonUI_develop_map.md",
            "map_frames": [{k: v for k, v in p.items() if not k.startswith("_")} for p in captured_pages],
            "map_frames_captured": len(captured_pages),
            "map_eof_total_lines": eof_line,
            "total_parts": 9,
            "parts": [{"part_number": i, "file_name": f"CommonUI_develop_part{i}.md"} for i in range(1, 10)],
        }

    with (
        patch.object(state, "FRAMES_DIR", frames_dir),
        patch.object(uas, "get_active_adb_serial", new=AsyncMock(return_value="192.168.86.98:33037")),
        patch.object(uas, "detect_external_display_id", new=AsyncMock(return_value=2)),
        patch.object(uas, "_capture_decoded_frame", new=AsyncMock(side_effect=_fake_capture)),
        patch.object(uas, "scan_folder_markdown_files_cv", return_value={"is_folder_view": False}),
        patch("services.adb_service.detect_teams_auth_or_fingerprint_screen_cv", return_value={"detected": False}),
        patch("alignment_engine.detect_teams_markdown_alignment", return_value={"file_name": "CommonUI_develop_map.md"}),
        patch.object(uas, "dismiss_keyboard", new=AsyncMock()),
        patch.object(uas, "get_display_dimensions", new=AsyncMock(return_value=(1920, 1080))),
        patch.object(uas, "direct_hid_to_display", new=AsyncMock()),
        patch.object(uas, "run_adb_shell", new=AsyncMock(return_value="")),
        patch.object(uas, "dispatch_accelerated_viewport_step", new=AsyncMock(side_effect=_fake_step)),
        patch("services.adb_service.navigate_to_target_top_line", new=AsyncMock(side_effect=_fake_nav)),
        patch("services.map_ocr_engine.probe_map_gutter_bounds_fast", side_effect=lambda *a, **kw: _probe_now()),
        patch.object(uas, "ocr_and_parse_captured_map_frames", new=AsyncMock(side_effect=_fake_ocr)),
        patch("asyncio.sleep", new=AsyncMock()),
    ):
        res = asyncio.run(
            uas.scan_bundle_map_pages(
                serial="192.168.86.98:33037",
                display_id=2,
                map_file_name="CommonUI_develop_map.md",
                max_pages=2000,
                probe_eof_via_ctrl_end=True,
                resume_partial_frames=preserved,
                resume_eof_line=eof_line,
            )
        )

    assert res["success"] is True
    assert res["gap_count"] == 0
    assert res["missing_lines_count"] == 0
    assert len(sim_state["nav_calls"]) >= 2, f"Expected >=2 coarse hops, got {sim_state['nav_calls']}"
    assert sim_state["nav_calls"][0]["max_attempts"] >= 15
    assert any(d > 0 for d in sim_state["arrow_deltas"])
