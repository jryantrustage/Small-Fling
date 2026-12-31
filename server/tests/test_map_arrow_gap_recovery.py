"""
Regression tests for closed-loop Arrow-Up / Arrow-Down corrective gap-filling and
partial `_map.md` capture resume (CommonUI_develop Part 1/9 11,315-line gap halt fix).
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import cv2
import numpy as np
import pytest

SERVER_DIR = Path(__file__).resolve().parents[1]
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

from services import state
import services.ui_automator_service as uas


def _make_distinct_png_bytes(seed: int) -> bytes:
    """Create a tiny valid PNG with unique pixel content per line window."""
    img = np.zeros((120, 200, 3), dtype=np.uint8)
    img[:, :, 0] = (seed * 37) % 255
    img[:, :, 1] = (seed * 73) % 255
    img[:, :, 2] = (seed * 19 + 40) % 255
    cv2.putText(img, f"L{seed}", (10, 70), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (255, 255, 255), 2)
    ok, buf = cv2.imencode(".png", img)
    assert ok
    return buf.tobytes()


class _FakeEditorSimulator:
    """
    Deterministic headless editor viewport simulator for testing arrow-up / arrow-down
    gap correction without hardware ADB.
    """

    def __init__(self, *, eof_line: int, start_top: int = 1, page_lines: int = 20, overshoot_on_top: int = -1):
        self.eof_line = eof_line
        self.cur_top = start_top
        self.page_lines = page_lines
        self.overshoot_on_top = overshoot_on_top
        self.overshoot_fired = False
        self.arrow_deltas: list[int] = []
        self.nav_calls: list[dict] = []

    @property
    def cur_bot(self) -> int:
        return min(self.eof_line, self.cur_top + self.page_lines - 1)

    def current_png(self) -> bytes:
        return _make_distinct_png_bytes(self.cur_top)

    def current_probe(self) -> dict:
        t = self.cur_top
        b = self.cur_bot
        gmap = [(304.0 + i * 27.0, ln) for i, ln in enumerate(range(t, b + 1))]
        return {
            "ok": True,
            "top_line": t,
            "safe_bottom_line": b,
            "bottom_line": b,
            "gutter_map": gmap,
            "pitch_y": 27.0,
            "top_row_y": 304.0,
            "visible_visual_rows": self.page_lines,
            "caret_zone": "bottom",
            "caret_row_idx": self.page_lines - 1,
            "has_codescan_map_start": t == 1,
            "has_codescan_map_end": b >= self.eof_line,
            "codescan_map_end_line": self.eof_line if b >= self.eof_line else 0,
        }

    async def dispatch_step(self, delta_lines: int, **kwargs):
        d = int(delta_lines)
        self.arrow_deltas.append(d)
        # Simulate Teams caret traversal (~page_lines-1 when reversing, or direct scroll)
        if d > 0:
            step = max(1, d - (self.page_lines - 2) if d > self.page_lines else d)
            if self.overshoot_on_top > 0 and not self.overshoot_fired and self.cur_top >= self.overshoot_on_top:
                self.overshoot_fired = True
                # Intentionally overshoot downward by +15 lines to verify immediate ARROW UP correction!
                self.cur_top = min(self.eof_line - self.page_lines + 1, self.cur_top + self.page_lines + 15)
            else:
                self.cur_top = min(max(1, self.eof_line - self.page_lines + 1), self.cur_top + step)
        elif d < 0:
            up_mag = abs(d)
            step = max(1, up_mag - (self.page_lines - 1) if up_mag >= self.page_lines else up_mag)
            self.cur_top = max(1, self.cur_top - step)
        return {"status": "ok"}

    async def navigate_to_target(self, target_top: int, **kwargs):
        self.nav_calls.append({"target_top": target_top, **kwargs})
        self.cur_top = max(1, min(self.eof_line - self.page_lines + 1, int(target_top)))
        return {
            "status": "ok",
            "reached": True,
            "actual_top": self.cur_top,
            "actual_bottom": self.cur_bot,
            "snapshot_bytes": self.current_png(),
        }


def _build_minimal_ocr_parse_result(captured_pages, **kwargs):
    return {
        "success": True,
        "status": "ok",
        "parse_mode": "strict_json",
        "ocr_lines_source": "captured_ocr",
        "gap_count": 0,
        "capture_gap_count": 0,
        "missing_lines_count": 0,
        "pre_ocr_gate_passed": True,
        "ocr_blocked_by_gaps": False,
        "map_file_name": kwargs.get("map_file_name") or "CommonUI_develop_map.md",
        "map_frames": [{k: v for k, v in p.items() if not k.startswith("_")} for p in captured_pages],
        "map_frames_captured": len(captured_pages),
        "map_eof_total_lines": kwargs.get("target_map_eof_line") or 0,
        "total_parts": 9,
        "parts": [{"part_number": i, "file_name": f"CommonUI_develop_part{i}.md"} for i in range(1, 10)],
        "surgical_fills_count": kwargs.get("surgical_fills_count", 0),
        "reposition_count": kwargs.get("reposition_count", 0),
    }


def test_arrow_down_and_up_closes_multipage_trailing_gap_beyond_three_pages(tmp_path):
    """
    Reproduces the CommonUI_develop_map.md failure mode:
    Partial frames cover L1..L100 out of EOF=260 (160 missing lines = 8+ pages, previously
    stopped after 3 surgical fills!). Verifies:
      - All 5 preserved on-disk PNGs (L1..L100) remain intact on disk.
      - Closed-loop arrowing DOWN advances through all 8+ remaining pages to EOF=260.
      - When a page intentionally overshoots downward, arrowing UP (`delta < 0`) immediately
        rolls back so ZERO gaps exist and the Pre-OCR 0-Gap Gate passes.
    """
    frames_dir = tmp_path / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    slug = "commonui_develop_map_md"

    preserved = []
    for idx in range(5):
        pg = idx + 1
        top_l = idx * 20 + 1
        bot_l = top_l + 19
        fp = frames_dir / f"p0_map_{slug}_pg{pg}.png"
        fp.write_bytes(_make_distinct_png_bytes(top_l))
        preserved.append({
            "page_index": pg,
            "frame_id": f"p0_map_{slug}_pg{pg}",
            "filename": fp.name,
            "file_path": str(fp),
            "file_size": fp.stat().st_size,
            "top_line": top_l,
            "safe_bottom_line": bot_l,
            "bottom_line": bot_l,
            "lines_count": 20,
            "has_codescan_map_start": pg == 1,
            "has_codescan_map_end": False,
        })

    # Editor is currently sitting at L81..L100; force an overshoot at L140 to verify ARROW UP recovery!
    sim = _FakeEditorSimulator(eof_line=260, start_top=81, page_lines=20, overshoot_on_top=135)

    async def _fake_capture(ser, disp_id, act_log, ensure_auth=True):
        raw = sim.current_png()
        im = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
        return raw, im

    def _fake_probe(src, fallback_top=0, title="", fid="", pg=1):
        return sim.current_probe()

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
        patch.object(uas, "dispatch_accelerated_viewport_step", new=AsyncMock(side_effect=sim.dispatch_step)),
        patch("services.adb_service.navigate_to_target_top_line", new=AsyncMock(side_effect=sim.navigate_to_target)),
        patch("services.map_ocr_engine.probe_map_gutter_bounds_fast", side_effect=_fake_probe),
        patch.object(uas, "ocr_and_parse_captured_map_frames", new=AsyncMock(side_effect=_build_minimal_ocr_parse_result)),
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
                resume_eof_line=260,
            )
        )

    assert res["success"] is True
    assert res["pre_ocr_gate_passed"] is True
    assert res["gap_count"] == 0
    assert res["missing_lines_count"] == 0
    # Must have filled MORE than the old hardcoded 3-page limit!
    assert res["surgical_fills_count"] >= 8
    # Must have used BOTH arrow-down (>0) and arrow-up (<0) corrective actions!
    assert any(d > 0 for d in sim.arrow_deltas), f"Expected arrow-down steps, got {sim.arrow_deltas}"
    assert any(d < 0 for d in sim.arrow_deltas), f"Expected arrow-up correction after overshoot, got {sim.arrow_deltas}"
    # Every original preserved PNG file must still exist on disk untouched
    for idx in range(1, 6):
        assert (frames_dir / f"p0_map_{slug}_pg{idx}.png").exists()


def test_arrow_up_closes_internal_gap_when_viewport_starts_below_gap(tmp_path):
    """
    When partial frames cover L1..L40 and L81..L120 (internal gap L41..L80) while the editor
    currently sits below the gap at L101..L120, verifies that corrective action ARROWS UP
    to reach L40 and then ARROWS DOWN through L41..L80 until gap_count == 0.
    """
    frames_dir = tmp_path / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    slug = "commonui_develop_map_md"

    preserved = []
    for idx, (tl, bl) in enumerate([(1, 20), (21, 40), (81, 100), (101, 120)], start=1):
        fp = frames_dir / f"p0_map_{slug}_pg{idx}.png"
        fp.write_bytes(_make_distinct_png_bytes(tl))
        preserved.append({
            "page_index": idx,
            "frame_id": f"p0_map_{slug}_pg{idx}",
            "filename": fp.name,
            "file_path": str(fp),
            "file_size": fp.stat().st_size,
            "top_line": tl,
            "safe_bottom_line": bl,
            "bottom_line": bl,
            "lines_count": 20,
            "has_codescan_map_start": tl == 1,
            "has_codescan_map_end": bl == 120,
        })

    # Start viewport BELOW the missing gap L41..L80!
    sim = _FakeEditorSimulator(eof_line=120, start_top=101, page_lines=20)

    async def _fake_capture(ser, disp_id, act_log, ensure_auth=True):
        raw = sim.current_png()
        im = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
        return raw, im

    def _fake_probe(src, fallback_top=0, title="", fid="", pg=1):
        return sim.current_probe()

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
        patch.object(uas, "dispatch_accelerated_viewport_step", new=AsyncMock(side_effect=sim.dispatch_step)),
        patch("services.adb_service.navigate_to_target_top_line", new=AsyncMock(side_effect=sim.navigate_to_target)),
        patch("services.map_ocr_engine.probe_map_gutter_bounds_fast", side_effect=_fake_probe),
        patch.object(uas, "ocr_and_parse_captured_map_frames", new=AsyncMock(side_effect=_build_minimal_ocr_parse_result)),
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
                resume_eof_line=120,
            )
        )

    assert res["success"] is True
    assert res["pre_ocr_gate_passed"] is True
    assert res["gap_count"] == 0
    # First corrective move from L101 toward L41 MUST be arrowing UP (delta < 0), with zero coarse PageUp needed!
    assert len(sim.arrow_deltas) >= 1
    assert sim.arrow_deltas[0] < 0, f"Expected initial corrective arrow UP (<0), got {sim.arrow_deltas}"
    assert len(sim.nav_calls) == 0, f"Expected pure arrowing UP/DOWN for nearby gap, got nav_calls={sim.nav_calls}"


def test_part_metadata_scan_preserves_partial_blocked_map_frames_for_resume(tmp_path):
    """
    Verifies PartMetadataScanNode preserves an existing `blocked_by_gaps` map snapshot's
    verified on-disk PNGs (like CommonUI_develop_map.md's 503 frames) and passes them via
    `resume_partial_frames` + `resume_eof_line` into `inspect_bundle_map_with_retry`.
    """
    import db
    from dag_nodes.base import DagBlackboard
    from dag_nodes.part_metadata_scan_node import PartMetadataScanNode

    fake_db = tmp_path / "rehydrate.db"
    fake_db.write_bytes(b"")
    maps_dir = tmp_path / "bundle_maps"
    maps_dir.mkdir(parents=True, exist_ok=True)
    frames_dir = tmp_path / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)

    f1 = frames_dir / "p0_map_commonui_develop_map_md_pg1.png"
    f1.write_bytes(_make_distinct_png_bytes(1))
    f2 = frames_dir / "p0_map_commonui_develop_map_md_pg2.png"
    f2.write_bytes(_make_distinct_png_bytes(21))

    snap_file = maps_dir / "bundle_commonui_develop_map.json"
    snap_file.write_text(
        json.dumps({
            "bundle_id": "bundle_commonui_develop",
            "bundle_name": "CommonUI_develop",
            "map_file_name": "CommonUI_develop_map.md",
            "parse_mode": "blocked_by_gaps",
            "ocr_blocked_by_gaps": True,
            "pre_ocr_gate_passed": False,
            "gap_count": 1,
            "missing_lines_count": 11315,
            "map_eof_total_lines": 21781,
            "map_frames": [
                {"page_index": 1, "frame_id": "p0_map_commonui_develop_map_md_pg1", "file_path": str(f1), "top_line": 1, "bottom_line": 20},
                {"page_index": 2, "frame_id": "p0_map_commonui_develop_map_md_pg2", "file_path": str(f2), "top_line": 21, "bottom_line": 40},
            ],
            "parts": [],
        }),
        encoding="utf-8",
    )

    captured_kwargs = {}

    async def _fake_inspect_retry(**kwargs):
        captured_kwargs.update(kwargs)
        # Verify the partial snapshot was NOT unlinked before resume!
        assert snap_file.exists()
        return _build_minimal_ocr_parse_result(
            kwargs.get("resume_partial_frames") or [],
            map_file_name="CommonUI_develop_map.md",
            target_map_eof_line=21781,
        )

    bb = DagBlackboard(
        active_serial="192.168.86.98:33037",
        display_id=2,
        payload={
            "bundle_id": "bundle_commonui_develop",
            "bundle_name": "CommonUI_develop",
            "map_file_name": "CommonUI_develop_map.md",
            "total_parts": 9,
            "reuse_disk_map": True,
            "reuse_parsed_map_json": True,
            "force_rescan": False,
            "reopen_target_part": False,
        },
    )

    node = PartMetadataScanNode()
    with (
        patch.object(db, "DB_PATH", fake_db),
        patch.object(state, "FRAMES_DIR", frames_dir),
        patch.object(state, "activate_or_create_bundle_part_project", new=AsyncMock(return_value={"project_id": "p1"})),
        patch.object(state.ws_manager, "broadcast", new=AsyncMock()),
        patch("services.ui_automator_service.scan_existing_map_frames_from_disk", new=AsyncMock(return_value={"parts": []})),
        patch(
            "services.ui_automator_service.open_bundle_map_file_in_teams",
            new=AsyncMock(return_value={"success": True, "opened_file_name": "CommonUI_develop_map.md"}),
        ),
        patch("services.ui_automator_service.inspect_bundle_map_with_retry", new=AsyncMock(side_effect=_fake_inspect_retry)),
    ):
        db.init_db()
        asyncio.run(node.execute_core(bb))

    assert captured_kwargs.get("resume_eof_line") == 21781
    assert isinstance(captured_kwargs.get("resume_partial_frames"), list)
    assert len(captured_kwargs["resume_partial_frames"]) == 2
