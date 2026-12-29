import json
import sys
from pathlib import Path
from unittest.mock import patch

SERVER_DIR = Path(__file__).resolve().parent
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

from services import bundle_map_parser as bmp  # noqa: E402
from services import map_ocr_engine as moe  # noqa: E402
from services import state  # noqa: E402


def test_resolve_bundle_map_artifact_never_fabricates_zeroed_snapshot_while_pending_ocr(tmp_path: Path):
    """
    Regression for InsuranceApp_impact_map.md showing a fake 136-line [SNAPSHOT] with
    generatedAt="", totalLines=0, totalChars=0, directoryStructure=[] while Phase 2 OCR
    was pending or blocked by gaps.
    """
    maps_dir = tmp_path / "bundle_maps"
    maps_dir.mkdir(parents=True, exist_ok=True)
    snap_path = maps_dir / "bundle_insuranceapp_impact_map.json"
    snap_path.write_text(
        json.dumps(
            {
                "bundle_id": "bundle_insuranceapp_impact",
                "bundle_name": "InsuranceApp_impact",
                "map_file_name": "InsuranceApp_impact_map.md",
                "parse_mode": "captured_pending_ocr",
                "ocr_lines_source": "pending_ocr",
                "map_frames_captured": 218,
                "pre_ocr_gate_passed": True,
                "map_eof_total_lines": 4602,
                "total_parts": 8,
                "map_frames": [
                    {"page_index": 1, "frame_id": "p0_map_ins_pg1", "top_line": 1, "bottom_line": 22},
                    {"page_index": 2, "frame_id": "p0_map_ins_pg2", "top_line": 22, "bottom_line": 43},
                ],
                "parts": [],
            }
        ),
        encoding="utf-8",
    )

    prev_mp = dict(getattr(state, "multipart_bundle_state", {}) or {})
    try:
        # Simulate G1.1 OneDrive folder-listing empty stubs in multipart_bundle_state
        state.multipart_bundle_state = {
            "bundle_id": "bundle_insuranceapp_impact",
            "base_prefix": "InsuranceApp_impact",
            "map_file_name": "InsuranceApp_impact_map.md",
            "predetermined_parts": [
                {
                    "part_number": i,
                    "total_parts": 8,
                    "file_name": f"InsuranceApp_impact_part{i}.md",
                    "files_in_part": 0,
                    "declared_lines": 0,
                    "declared_chars": 0,
                    "part_size_bytes": 416614,
                    "directory_structure": {},
                    "codescan_index": [],
                }
                for i in range(1, 9)
            ],
        }

        with (
            patch.object(bmp, "get_bundle_maps_dir", return_value=maps_dir),
            patch("db.get_bundle_projects", return_value=[]),
            patch("db.get_project", return_value=None),
        ):
            art = bmp.resolve_bundle_map_artifact(
                "bundle_insuranceapp_impact",
                "InsuranceApp_impact",
                "InsuranceApp_impact_map.md",
            )

        assert art["ocr_lines_source"] == "pending_ocr"
        assert art["ocr_map_lines"] == []
        assert art["stitched_markdown"] == ""
        assert art["recreated_map_json"] == {}
        assert art["map_end_line"] != 136
        assert art["map_eof_total_lines"] == 4602
    finally:
        state.multipart_bundle_state = prev_mp


def test_validate_bundle_map_integrity_uses_frame_spans_when_ocr_blocked_instead_of_claiming_zero_coverage():
    """
    Regression for blocked_by_gaps reporting 4,602 missing lines (L1-L4602, 0.0% coverage)
    when 152+ captured frames already covered nearly all lines before OCR was blocked by a small gap.
    """
    frames = [
        {"page_index": 1, "frame_id": "pg1", "top_line": 1, "bottom_line": 50},
        {"page_index": 2, "frame_id": "pg2", "top_line": 51, "bottom_line": 100},
        # 2-line gap at 101..102
        {"page_index": 3, "frame_id": "pg3", "top_line": 103, "bottom_line": 150},
    ]
    audit = moe.validate_bundle_map_integrity(
        {},
        ocr_map_lines=[],
        map_frames=frames,
        map_start_line=0,
        map_end_line=150,
        stop_gate_triggered=False,
    )
    assert audit["gap_count"] == 1
    assert audit["missing_lines_count"] == 2
    assert audit["missing_line_ranges"] == [[101, 102]]
    assert audit["coverage_pct"] > 98.0
    lc_chk = next(c for c in audit["checks"] if c["id"] == "line_continuity")
    assert lc_chk["passed"] is False
    assert "awaiting OCR" in lc_chk["detail"]


def test_mouse_cursor_halo_erasure_and_canonicalize_trailing_cursor_debris():
    """
    Regression for parked Android Desktop mouse pointer leaving 12px anti-aliased monochrome
    gray halo pixels (lum 53..69) after erasure, turning `"name": "kube-configmap.yml",`
    into `"name": "kube-configmap.yml",c-",` and blanking single-brace lines `}` / `]`.
    """
    import numpy as np

    # Build a synthetic dark-mode canvas (bg=[31,31,31]) containing:
    # 1) an orange syntax-text block (`BGR=[55,120,190]`, sat=135) right beside the cursor
    # 2) a monochrome mouse cursor (black core [0,0,0] + white rim [228,228,228] + gray halo [64,64,64])
    bg = np.array([31, 31, 31], dtype=np.uint8)
    canvas = np.tile(bg.reshape(1, 1, 3), (80, 120, 1))
    canvas[25:45, 20:55] = np.array([55, 120, 190], dtype=np.uint8)  # orange syntax text
    canvas[26:44, 62:74] = np.array([64, 64, 64], dtype=np.uint8)    # anti-aliased gray halo (lum=64 < 70!)
    canvas[28:42, 64:72] = np.array([228, 228, 228], dtype=np.uint8) # white outline
    canvas[30:40, 66:70] = np.array([0, 0, 0], dtype=np.uint8)       # solid black core

    erased = moe._erase_android_mouse_pointer_inplace(canvas, bg.astype(np.float64), scale_x=1.0, scale_y=1.0)
    assert erased == 1

    # Zero residual cursor halo pixels above diff > 22
    cursor_roi = canvas[24:46, 60:76]
    cursor_diff = np.max(np.abs(cursor_roi.astype(np.int16) - bg.reshape(1, 1, 3).astype(np.int16)), axis=2)
    assert int(np.count_nonzero(cursor_diff > 22)) == 0

    # Adjacent orange syntax text is 100% preserved
    text_roi = canvas[25:45, 20:55]
    assert np.all(text_roi == np.array([55, 120, 190], dtype=np.uint8))

    # Canonicalizer strips trailing cursor debris cleanly instead of injecting a second quote
    assert (
        moe.canonicalize_map_line('"name": "kube-configmap.yml",c-', indent_prefix="              ")
        == '              "name": "kube-configmap.yml",'
    )
    assert (
        moe.canonicalize_map_line('"name": "3506870_TAWL2_CA_AA_Rx.sql","-"', indent_prefix="              ")
        == '              "name": "3506870_TAWL2_CA_AA_Rx.sql",'
    )
    assert (
        moe.canonicalize_map_line('"path": "src/services",?', indent_prefix="          ")
        == '          "path": "src/services",'
    )


def test_cross_validate_never_leaks_previous_filename_into_next_file_path_and_recovers_blank_closers():
    """
    Regression for `cross_validate_map_lines_before_parse` leaking the previous file's
    `cur_file_name` into the next file's `code_scan_index.path` when the next file's
    `"name"` line failed regex matching, AND recovering 2-line blank `}` + `]` closures.
    """
    lines = {
        1: "{",
        2: '  "projectName": "InsuranceApp",',
        3: '  "parts": [',
        4: "    {",
        5: '      "directoryStructure": [',
        6: "        {",
        7: '          "path": "database/adhoc",',
        8: '          "files": [',
        9: "            {",
        10: '              "name": "3376257_UpdateRX.sql",',
        11: '              "startLine": 4914,',
        12: '              "endLine": 5025,',
        13: '              "code_scan_index": {',
        14: '                "#": 5,',
        15: '                "path": "InsuranceApp/database/adhoc/3376257_UpdateRX.sql",',
        16: '                "lines": 108,',
        17: '                "bytes": 16939',
        18: "              }",
        19: "            },",
        20: "            {",
        21: '              "name": "unparseable_corrupt_line',
        22: '              "startLine": 5031,',
        23: '              "endLine": 5075,',
        24: '              "code_scan_index": {',
        25: '                "#": 6,',
        26: '                "path": "InsuranceApp/database/adhoc/3506870_TAWL2_CA_AA_Rx.sql",',
        27: '                "lines": 41,',
        28: '                "bytes": 3655',
        29: "              }",
        30: "",
        31: "",
        32: "        }",
        33: "      ]",
        34: "    }",
        35: "  ]",
        36: "}",
    }
    fixed = moe.cross_validate_map_lines_before_parse(lines)
    # Must NEVER overwrite file #6's path with file #5's name (`3376257_UpdateRX.sql`)!
    assert fixed[26].strip() == '"path": "InsuranceApp/database/adhoc/3506870_TAWL2_CA_AA_Rx.sql",'
    # Must structurally recover the 2-line blank `}` + `]` closure between `bytes`->`}` and `}`!
    assert fixed[30].strip() == "}"
    assert fixed[31].strip() == "]"

