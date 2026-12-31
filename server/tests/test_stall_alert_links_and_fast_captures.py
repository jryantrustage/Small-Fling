import json
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

SERVER_DIR = Path(__file__).resolve().parent.parent
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

from services import bundle_map_parser as bmp  # noqa: E402
from services import device_monitor_service as dms  # noqa: E402


def _write_fake_map_snapshot(maps_dir: Path, bundle_id: str = "bundle_demo_app") -> Path:
    maps_dir.mkdir(parents=True, exist_ok=True)
    snap_path = maps_dir / f"{bundle_id}_map.json"
    map_frames = []
    ocr_lines = []
    ln = 1
    for pg in range(1, 70):
        top_l = ln
        bot_l = ln + 20
        fid = f"p0_map_demo_app_map_md_pg{pg}"
        map_frames.append({
            "page_index": pg,
            "frame_id": fid,
            "filename": f"{fid}.png",
            "file_path": str(maps_dir / f"{fid}.png"),
            "file_size": 120000,
            "top_line": top_l,
            "bottom_line": bot_l,
            "lines_count": 21,
            "captured_at": f"2026-12-31T00:00:{pg % 60:02d}",
        })
        for cur_ln in range(top_l, bot_l + 1):
            ocr_lines.append({
                "line_number": cur_ln,
                "text": f'  "line_{cur_ln}": "value_{cur_ln}"' if cur_ln != 1344 else '                "bytes": 3382',
                "confidence": 0.96,
                "frame_id": fid,
                "page_index": pg,
            })
        ln = bot_l + 1

    payload = {
        "bundle_id": bundle_id,
        "bundle_name": "DemoApp",
        "map_file_name": "DemoApp_map.md",
        "map_eof_total_lines": ln - 1,
        "map_end_line": ln - 1,
        "parse_mode": "strict_json",
        "total_parts": 2,
        "total_project_files": 40,
        "map_frames": map_frames,
        "ocr_map_lines": ocr_lines,
        "parts": [{"part_number": 1, "files_in_part": 20}],
        "audit": {"passed": True, "integrity_pct": 100.0},
    }
    snap_path.write_text(json.dumps(payload), encoding="utf-8")
    return snap_path


def test_load_map_frames_lightweight_caches_and_invalidates(tmp_path):
    bmp.invalidate_bundle_map_summaries_cache()
    maps_dir = tmp_path / "bundle_maps"
    snap_path = _write_fake_map_snapshot(maps_dir)

    with patch.object(bmp, "get_bundle_maps_dir", return_value=maps_dir):
        first = bmp.load_map_frames_lightweight("bundle_demo_app", "DemoApp", "DemoApp_map.md")
        assert len(first["map_frames"]) == 69
        assert first["ocr_lines_by_num"][1344] == '                "bytes": 3382'

        # Second call MUST reuse cache without calling Path.read_text again
        with patch.object(Path, "read_text", side_effect=AssertionError("should hit cache")):
            second = bmp.load_map_frames_lightweight("bundle_demo_app", "DemoApp", "DemoApp_map.md")
            assert len(second["map_frames"]) == 69

        # Invalidate cache clears lightweight cache cleanly
        bmp.invalidate_bundle_map_summaries_cache()
        assert len(bmp._LIGHTWEIGHT_MAP_FRAMES_CACHE) == 0

        # Helper returns OCR lines for frame covering line 1344 (page 64 or 65 depending on span)
        target_frame = next(
            mf for mf in first["map_frames"] if mf["top_line"] <= 1344 <= mf["bottom_line"]
        )
        lines = bmp.get_map_frame_ocr_lines(
            "bundle_demo_app",
            "DemoApp",
            "DemoApp_map.md",
            frame_id=target_frame["frame_id"],
        )
        assert any(ln["line_number"] == 1344 and "3382" in ln["text"] for ln in lines)


def test_recent_captures_anchor_line_and_anchor_page_with_previews(tmp_path):
    bmp.invalidate_bundle_map_summaries_cache()
    maps_dir = tmp_path / "bundle_maps"
    _write_fake_map_snapshot(maps_dir)

    fake_eval = {
        "session_id": "default",
        "session_name": "Capture",
        "is_running": False,
        "project_id": "proj_demo_pt2",
        "bundle_id": "bundle_demo_app",
        "project_name": "DemoApp",
        "part_number": 2,
        "total_parts": 2,
        "part_label": "Part 2/2",
        "part_file_name": "DemoApp_part2.md",
        "activity": {"kind": "IDLE"},
        "map_info": {"bundle_id": "bundle_demo_app", "map_file_name": "DemoApp_map.md"},
    }

    with patch.object(bmp, "get_bundle_maps_dir", return_value=maps_dir), \
         patch.object(dms, "evaluate_data_driven_progress", return_value=fake_eval), \
         patch.object(dms.db, "get_project", return_value={"id": "proj_demo_pt2", "bundle_id": "bundle_demo_app", "bundle_name": "DemoApp", "part_number": 2, "total_parts": 2}), \
         patch.object(dms.db, "get_active_project", return_value={"id": "proj_demo_pt2", "bundle_id": "bundle_demo_app", "bundle_name": "DemoApp"}):
        # Test anchor_line=1344 wins even when anchor_page=1344 is also passed
        by_line = dms.get_recent_captures_snapshot(
            source="map",
            bundle_id="bundle_demo_app",
            map_file_name="DemoApp_map.md",
            anchor_line=1344,
            anchor_page=1344,
            limit=20,
        )
        assert by_line["is_map_captures"] is True
        focused = by_line["frames"][by_line["focus_index_in_window"]]
        assert focused["top_line"] <= 1344 <= focused["bottom_line"]
        assert focused["text_preview_top"] != ""
        assert focused["text_preview_bottom"] != ""

        # Test anchor_page=65 alone focuses page 65
        by_page = dms.get_recent_captures_snapshot(
            source="map",
            bundle_id="bundle_demo_app",
            map_file_name="DemoApp_map.md",
            anchor_page=65,
            limit=20,
        )
        focused_pg = by_page["frames"][by_page["focus_index_in_window"]]
        assert focused_pg["page_index"] == 65


def test_get_monitor_frame_ocr_lines_map_and_part(tmp_path):
    bmp.invalidate_bundle_map_summaries_cache()
    maps_dir = tmp_path / "bundle_maps"
    _write_fake_map_snapshot(maps_dir)

    with patch.object(bmp, "get_bundle_maps_dir", return_value=maps_dir):
        res_map = dms.get_monitor_frame_ocr_lines(
            frame_id="p0_map_demo_app_map_md_pg65",
            is_map_frame=True,
            bundle_id="bundle_demo_app",
            bundle_name="DemoApp",
            map_file_name="DemoApp_map.md",
        )
        assert res_map["status"] == "success"
        assert res_map["is_map_frame"] is True
        assert res_map["line_count"] == 21
        assert res_map["lines"][0]["line_number"] == res_map["top_line"]

    fake_frames = [{"frame_id": "part_f_10", "page_index": 10, "top_line": 500, "bottom_line": 502}]
    fake_window = {
        "lines": [
            {"line_number": 500, "text": "const a = 1;", "confidence": 0.99, "frame_id": "part_f_10"},
            {"line_number": 501, "text": "const b = 2;", "confidence": 0.99, "frame_id": "part_f_10"},
            {"line_number": 502, "text": "export { a, b };", "confidence": 0.99, "frame_id": "part_f_10"},
        ]
    }
    with patch.object(dms.db, "get_frames", return_value=fake_frames), \
         patch.object(dms.db, "get_document_lines_window", return_value=fake_window), \
         patch.object(dms.state, "get_current_project_id", return_value="other_active_proj"):
        res_part = dms.get_monitor_frame_ocr_lines(
            frame_id="part_f_10",
            is_map_frame=False,
            project_id="proj_demo_pt2",
        )
        assert res_part["status"] == "success"
        assert res_part["is_map_frame"] is False
        assert res_part["line_count"] == 3
        assert res_part["lines"][1]["text"] == "const b = 2;"


def test_alert_enrichment_populates_structured_nav_metadata():
    raw_alert = {
        "timestamp_iso": "2026-12-31T07:38:33",
        "event_kind": "stall",
        "title": "Rehydrate Stall Alert (Part 2/9)",
        "message": "Scanning 'CommonUI_develop_map.md' 1344/1570 — CommonUI_develop Part 2/9 Ln 11,844/29,052",
        "project_name": "CommonUI_develop",
        "part_label": "Part 2/9",
    }
    enriched = dms._enrich_alert_record_copy(raw_alert)
    assert enriched["map_file_name"] == "CommonUI_develop_map.md"
    assert enriched["map_page"] == 1344
    assert enriched["map_line"] == 1344
    assert enriched["part_number"] == 2
    assert enriched["part_line"] == 11844
