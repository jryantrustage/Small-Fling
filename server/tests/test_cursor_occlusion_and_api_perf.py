"""
Regression tests for:
  1. Parked Android Desktop mouse-pointer erasure (`_erase_android_mouse_pointer_inplace`)
     preserving syntax-colored text while removing monochrome pointer fill/outline.
  2. Gutter-anchored oversized row-band splitting (`_split_oversized_row_bands`) and
     tight-band gutter ink guard preventing wrapped-row bleed (`pg212.png`).
  3. Closed-schema cursor-occlusion structural delimiter recovery, key residue repair
     (rvtes, rath, files-[, quote-only hash key, partIndex without colon, leading bullet),
     dotfile `,env` -> `.env`, `Ur1` -> `Url`, bidirectional `1`-vs-`l` repair, and
     spurious extra-digit `endLine` (`10481` -> `1048`) / `lines` (`1543` -> `43`) repair.
  4. Non-blocking API endpoint slimming, caching, stale-while-revalidate `get_device_info`,
     and asynchronous `QueueHandler` logging in `dag_trace_logger`.
"""

from __future__ import annotations

import asyncio
import json
import logging
import logging.handlers
import sys
import time
from pathlib import Path
from unittest.mock import AsyncMock, patch

import cv2
import numpy as np
import pytest

SERVER_DIR = Path(__file__).resolve().parent.parent
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

import db
from services import state
from services.bundle_map_parser import parse_bundle_map_markdown
from services.map_ocr_engine import (
    _erase_android_mouse_pointer_inplace,
    _split_oversized_row_bands,
    canonicalize_map_line,
    cross_validate_map_lines_before_parse,
    scan_map_frame_fast,
    validate_bundle_map_integrity,
)


def test_erase_android_mouse_pointer_preserves_colored_syntax_text():
    # Dark Teams canvas (#1F1F1F = BGR 31,31,31)
    bg = np.array([31, 31, 31], dtype=np.uint8)
    canvas = np.full((140, 260, 3), bg, dtype=np.uint8)

    # Colored orange JSON string pixels right next to / intersecting pointer outline (BGR 120, 145, 206 -> sat > 80)
    orange = (120, 145, 206)
    canvas[48:62, 60:140] = orange

    # Draw a synthetic Android desktop pointer arrow (white outline + solid black interior)
    pts_outer = np.array([[100, 42], [100, 74], [108, 67], [116, 74], [119, 71], [111, 64], [122, 63]], dtype=np.int32)
    pts_inner = np.array([[102, 47], [102, 69], [108, 64], [115, 70], [116, 69], [109, 62], [117, 61]], dtype=np.int32)
    cv2.fillPoly(canvas, [pts_outer], (235, 235, 235))
    cv2.fillPoly(canvas, [pts_inner], (4, 4, 4))
    # Re-paint colored syntax pixels outside the pure black tip to verify zero collateral damage
    canvas[48:62, 60:99] = orange
    canvas[48:62, 123:140] = orange

    erased = _erase_android_mouse_pointer_inplace(canvas, bg.astype(np.float32), scale_x=1.0, scale_y=1.0)
    assert erased >= 1

    # Pointer core and outline pixels must be restored to background
    assert int(canvas[58, 105].max()) < 45
    assert int(canvas[58, 105].min()) > 20
    # Adjacent colored syntax pixels must remain untouched
    assert tuple(int(c) for c in canvas[54, 80]) == orange
    assert tuple(int(c) for c in canvas[54, 132]) == orange


def test_split_oversized_row_bands_splits_bridged_rows_along_gutter_anchors():
    diff_gut = np.zeros((100, 60), dtype=np.int16)
    diff_body = np.zeros((100, 200), dtype=np.int16)

    # Two distinct gutter digit rows at y=10..26 and y=37..53
    diff_gut[10:26, 20:50] = 120
    diff_gut[37:53, 20:50] = 120
    # Body ink bridged continuously across both rows y=10..53 (43px tall >= 34px)
    diff_body[10:53, 10:150] = 110

    split = _split_oversized_row_bands([(10, 53)], diff_gut, diff_body, scale_y=1.0)
    assert len(split) == 2
    assert split[0][0] == 10 and split[0][1] <= 32
    assert split[1][0] >= 30 and split[1][1] == 53


def test_real_insuranceapp_pg2_and_pg212_pointer_and_wrap_bleed_fixes():
    frames_dir = SERVER_DIR / "storage" / "frames"
    pg2 = frames_dir / "p0_map_insuranceapp_impact_map_md_pg2.png"
    pg212 = frames_dir / "p0_map_insuranceapp_impact_map_md_pg212.png"
    if not (pg2.exists() and pg212.exists()):
        pytest.skip("Real InsuranceApp_impact_map PNG frames not present in workspace")

    # pg2 had a parked Android mouse pointer bridging L27 and L28
    res2 = scan_map_frame_fast(str(pg2), fallback_file_name="InsuranceApp_impact_map.md", frame_id=pg2.stem, page_index=2)
    by_ln2 = {int(r["line_number"]): r["text"].strip() for r in res2["logical_rows"]}
    assert by_ln2.get(27) == '"filesInPart": 38,'
    assert by_ln2.get(28) == '"totalProjectFiles": 377,'

    # pg212 had a 5px gutter bleed on wrapped L4541 (`Service.postman_collection.json",`)
    # plus a left-side bullet speck before L4542 (`"lines": 43,`)
    res212 = scan_map_frame_fast(str(pg212), fallback_file_name="InsuranceApp_impact_map.md", frame_id=pg212.stem, page_index=212)
    assert res212["top_line"] == 4533
    assert res212["bottom_line"] == 4554
    by_ln212 = {int(r["line_number"]): r["text"].strip() for r in res212["logical_rows"]}
    assert by_ln212.get(4536) == '"name": "Tenant Service.postman_collection.json",'
    assert "Tenant" in by_ln212.get(4541, "") and "Service.postman_collection.json" in by_ln212.get(4541, "")
    assert by_ln212.get(4542) == '"lines": 43,'


def test_canonicalize_and_cross_validate_closed_schema_cursor_occlusion_recovery():
    # Direct canonicalizer fixes for pointer-clipped KV keys/separators & dotfile/Url typos
    assert canonicalize_map_line('                "rvtes": 1563').strip() == '"bytes": 1563'
    assert canonicalize_map_line('          "files"-[').strip() == '"files": ['
    assert canonicalize_map_line('                "rath""InsuranceApp/src/a.ts",').strip() == '"path": "InsuranceApp/src/a.ts",'
    assert canonicalize_map_line('                """:30,').strip() == '"#": 30,'
    assert canonicalize_map_line('  "partIndex"5,').strip() == '"partIndex": 5,'
    assert canonicalize_map_line('        ·"lines": 43,').strip() == '"lines": 43,'
    assert canonicalize_map_line('              "name": ",env",').strip() == '"name": ".env",'
    assert (
        canonicalize_map_line('              "name": "PaymentCollectionUr1Request.ts",').strip()
        == '"name": "PaymentCollectionUrlRequest.ts",'
    )

    # Full closed-schema JSON snippet with:
    # - 2-line occluded brace pairs after `"bytes": N` (`→` / `。"`)
    # - 1-line occluded `{` (`""` and `一`)
    # - 2-line occluded `]` / `},` (`一` / `,"`)
    # - `"rvtes": N` + `}"`
    # - `D1xUSPSApiClient.ts` in `"name"` vs clean `DlxUSPSApiClient.ts` in `code_scan_index.path`
    # - `,env` in `"name"` vs `.env` in `code_scan_index.path`
    # - extra-digit `endLine: 10481` (should become `1048` = `1035 + 10 + 3`)
    # - extra-digit `lines: 1543` with valid bounds `104..150` (should become `43`)
    raw_lines_list = [
        "# DemoApp (Bundle Map)",
        "",
        "> **Generated by Analyzer** | 2026-12-20T06:40:09.351Z",
        "> Total Parts: **1** | Total Project Files: **4**",
        "> Total Size: **1.00 KB** | Total Lines: **109** | Total Characters: **1,000**",
        "",
        "<!-- CODESCAN_MAP_START -->",
        "```json",
        "{",
        '  "schemaVersion": "1.0",',
        '  "projectName": "DemoApp",',
        '  "generatedBy": "Analyzer",',
        '  "generatedAt": "2026-12-20T06:40:09.351Z",',
        '  "totalParts": 1,',
        '  "totalProjectFiles": 4,',
        '  "totalSize": "1.00 KB",',
        '  "totalSizeBytes": 1000,',
        '  "totalPartFileBytes": 1000,',
        '  "totalLines": 109,',
        '  "totalChars": 1000,',
        '  "parts": [',
        "    {",
        '      "fileName": "DemoApp_part1.md",',
        '      "part": "1 of 1",',
        '      "partIndex"1,',
        '      "totalParts": 1,',
        '      "filesInPart": 4,',
        '      "totalProjectFiles": 4,',
        '      "partSize": "1.00 KB",',
        '      "partSizeBytes": 1000,',
        '      "partFileBytes": 1000,',
        '      "partTotalLines": 109,',
        '      "partTotalChars": 1000,',
        '      "directoryStructure": [',
        "        ",  # 1-line blank `{`
        '          "path": "src/utils",',
        '          "files"-[',
        "            {",
        '              "name": "D1xUSPSApiClient.ts",',
        '              "startLine": 3,',
        '              "endLine": 56,',
        '              "code_scan_index": {',
        '                """:1,',
        '                "rath""DemoApp/src/utils/DlxUSPSApiClient.ts",',
        '                "lines": 50,',
        '                "bytes": 400',
        "              →",   # 2-line occluded `}` + `},`
        '            。"',
        "            {",
        '              "name": "Tenant.json",',
        '              "startLine": 104,',
        '              "endLine": 150,',
        '              "code_scan_index": {',
        '                "#": 2,',
        '                "path": "DemoApp/src/utils/Tenant.json",',
        '        ·"lines": 1543,',  # spurious prefix digits on lines; valid bounds 104..150 -> 43
        '                "rvtes": 300',
        '              }"',  # 1-line occluded `}`
        "            }",
        "          一",      # 2-line occluded `]` + `},`
        '        ,"',
        "        {",
        '          "path": ".",',
        '          "files": [',
        "            一",    # 1-line occluded `{`
        '              "name": ",env",',
        '              "startLine": 200,',
        '              "endLine": 209,',
        '              "code_scan_index": {',
        '                "#": 3,',
        '                "path": "DemoApp/.env",',
        '                "lines": 6,',
        '                "bytes": 100',
        "              }",
        "            },",
        "            {",
        '              "name": "tsconfig.jest.json",',
        '              "startLine": 1035,',
        '              "endLine": 10481,',  # spurious trailing digit `1` -> 1048
        '              "code_scan_index": {',
        '                "#": 4,',
        '                "path": "DemoApp/tsconfig.jest.json",',
        '                "lines": 10,',
        '                "bytes": 200',
        "              →",   # 2-line occluded `}` + `}` before `]`
        '            "',
        "          ]",
        "        }",
        "      ]",
        "    }",
        "  ]",
        "}",
        "```",
        "<!-- CODESCAN_MAP_END -->",
    ]
    raw_map = {i + 1: txt for i, txt in enumerate(raw_lines_list)}
    repaired = cross_validate_map_lines_before_parse(raw_map)
    parsed = parse_bundle_map_markdown(repaired, map_file_name="DemoApp_map.md")
    assert parsed["parse_mode"] == "strict_json", f"Got {parsed['parse_mode']} err={parsed.get('parse_error')}"
    schema = parsed["schema"]
    ocr_lines = [{"line_number": ln, "text": repaired[ln]} for ln in sorted(repaired)]
    audit = validate_bundle_map_integrity(
        schema,
        ocr_map_lines=ocr_lines,
        map_start_line=7,
        map_end_line=len(raw_lines_list),
        stop_gate_triggered=True,
    )
    assert audit["passed"] is True, f"Discrepancies: {audit['discrepancies']}"
    assert audit["checks_passed"] == 8 and audit["checks_total"] == 8

    files_flat = [f for dg in schema["parts"][0]["directoryStructure"] for f in dg["files"]]
    assert [f["name"] for f in files_flat] == ["DlxUSPSApiClient.ts", "Tenant.json", ".env", "tsconfig.jest.json"]
    assert files_flat[1]["code_scan_index"]["lines"] == 43
    assert files_flat[1]["endLine"] == 150
    assert files_flat[3]["endLine"] == 1048


def test_projects_api_strips_duplicate_raw_json_and_serves_cached_response(tmp_path, monkeypatch):
    from routers import projects as proj_router

    monkeypatch.setattr(db, "DB_PATH", tmp_path / "slim_api.db")
    db.init_db()
    proj = db.create_project(name="SlimTest_part1", bundle_id="bundle_slim", bundle_name="SlimTest", part_number=1, total_parts=1)
    pid = proj["id"]
    sample_csi = [{"file_number": 1, "path": "SlimTest/a.ts", "normalized_path": "SlimTest/a.ts", "short_name": "a.ts", "start_line": 3, "end_line": 10}]
    db.update_project_codescan_index(pid, sample_csi, merge=False)
    db.update_project_part_header_details(
        pid,
        {
            "files_in_part": 1,
            "correlation": {"giant_duplicate": "x" * 10000},
            "codescan_index": sample_csi,
            "directory_structure": {"giant_duplicate": True},
        },
    )

    # Reset cache and call endpoint
    proj_router._PROJECTS_LIST_JSON_CACHE.update({"key": None, "ts": 0.0, "raw": None})
    resp = asyncio.run(proj_router.list_projects())
    assert resp.media_type == "application/json"
    payload = json.loads(resp.body.decode("utf-8"))
    assert len(payload) == 1
    row = payload[0]
    # Duplicate raw *_json columns and redundant nested part_header blobs must be stripped
    for dropped in ("part_header_json", "codescan_index_json", "directory_structure_json", "p0_verification_json"):
        assert dropped not in row
    assert "correlation" not in (row.get("part_header") or {})
    assert "codescan_index" not in (row.get("part_header") or {})
    # Parsed codescan_index for left sidebar part subtrees must stay intact
    assert len(row.get("codescan_index") or []) == 1
    assert row["codescan_index"][0]["short_name"] == "a.ts"


def test_device_info_stale_while_revalidate_is_nonblocking(monkeypatch):
    from services import adb_service

    stale_sample = {"connected": True, "active_serial": "192.168.86.98:38333", "active_model": "Pixel 8"}
    monkeypatch.setattr(adb_service, "_device_info_cache", dict(stale_sample))
    # Age between TTL (6s) and STALE_MAX (30s) -> must return stale immediately without awaiting slow ADB!
    monkeypatch.setattr(adb_service, "_device_info_cache_ts", time.monotonic() - 10.0)
    monkeypatch.setattr(adb_service, "_device_info_bg_task", None)

    async def _slow_compute():
        await asyncio.sleep(5.0)
        return {**stale_sample, "refreshed": True}

    monkeypatch.setattr(adb_service, "_compute_device_info_uncached", _slow_compute)

    async def _run():
        t0 = time.perf_counter()
        res = await adb_service.get_device_info()
        dt_ms = (time.perf_counter() - t0) * 1000.0
        if adb_service._device_info_bg_task is not None:
            adb_service._device_info_bg_task.cancel()
        return res, dt_ms

    res, dt_ms = asyncio.run(_run())
    assert res["active_serial"] == "192.168.86.98:38333"
    assert dt_ms < 100.0, f"Stale-while-revalidate blocked for {dt_ms:.1f}ms"


def test_dag_trace_logger_uses_nonblocking_queue_handler():
    from services.dag_trace_logger import _ensure_logger

    trace_logger = _ensure_logger()
    assert any(isinstance(h, logging.handlers.QueueHandler) for h in trace_logger.handlers), (
        f"Expected QueueHandler to prevent event-loop stalls, got handlers={trace_logger.handlers}"
    )
