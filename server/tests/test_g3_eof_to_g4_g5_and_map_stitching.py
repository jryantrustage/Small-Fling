import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import cv2
import numpy as np
import pytest

import db
import ocr_engine
from dag_nodes.markdown_tag_parser_node import (
    paths_match_with_ocr_tolerance,
    reconcile_codescan_index_with_vfs,
    verify_codescan_file_markers_and_metrics,
)
from dag_nodes.part_gutter_align_node import audit_part_frames_zero_gap
from routers import dag_helpers as dh
from services import adb_service, part_decoupled_capture_service as pdcs, state
from services.attribute_reconciliation_service import evaluate_part_and_files_attributes


def _make_dummy_png_bytes(w: int = 960, h: int = 768) -> bytes:
    img = np.full((h, w, 3), 24, dtype=np.uint8)
    ok, buf = cv2.imencode(".png", img)
    assert ok
    return bytes(buf.tobytes())


def test_is_eof_reached_with_cloud_sync_badge_and_map_index_end():
    """
    When the round Teams Cloud-Sync icon covers the final blank line (Line 1016)
    after `<!-- CODESCAN_FILE_END -->` on Line 1014 (visible bottom Line 1015),
    EOF MUST be detected even when the full `'Offline'` text pill is not shown.
    """
    ocr_engine._last_gutter_offline_info = {}
    is_eof_badge, reason_badge = ocr_engine.is_eof_reached_with_offline_awareness(
        bottom_line=1015,
        total_lines=1016,
        offline_detected=False,
        tail_text="",
        occluded_allowance=1,
        max_index_end_line=1014,
    )
    assert is_eof_badge is True
    assert "1,015" in reason_badge

    is_eof_map_end, reason_map = ocr_engine.is_eof_reached_with_offline_awareness(
        bottom_line=1015,
        total_lines=1016,
        offline_detected=False,
        tail_text="",
        occluded_allowance=0,
        max_index_end_line=1014,
    )
    assert is_eof_map_end is True
    assert "1,014" in reason_map

    # Far from EOF must still return False
    is_eof_mid, _ = ocr_engine.is_eof_reached_with_offline_awareness(
        bottom_line=500,
        total_lines=1016,
        offline_detected=True,
        occluded_allowance=3,
        max_index_end_line=1014,
    )
    assert is_eof_mid is False


def test_prune_regressed_frames_preserves_surgical_gap_fill_after_eof(monkeypatch):
    """
    Regression test for the bug where `state.prune_regressed_frames()` deleted
    `G3 Surgical Gap-Fill` frames (e.g. L124..135) appended after an EOF frame
    (L1008..1016), re-opening gap [126, 127] infinitely.
    """
    deleted_in_db = []
    monkeypatch.setattr(db, "delete_frame", lambda fid: deleted_in_db.append(fid))

    frames = {
        "frame_00001_00125": {
            "frame_id": "frame_00001_00125",
            "page_index": 1,
            "top_line": 1,
            "bottom_line": 125,
            "model_used": "G3 Decoupled Fast Capture",
            "content_hash": "h1",
        },
        "frame_00128_01007": {
            "frame_id": "frame_00128_01007",
            "page_index": 2,
            "top_line": 128,
            "bottom_line": 1007,
            "model_used": "G3 Decoupled Fast Capture",
            "content_hash": "h2",
        },
        "frame_01008_01016_eof1": {
            "frame_id": "frame_01008_01016_eof1",
            "page_index": 3,
            "top_line": 1008,
            "bottom_line": 1016,
            "model_used": "G3 Decoupled Fast Capture",
            "content_hash": "heof",
        },
        "frame_00124_00135_fill": {
            "frame_id": "frame_00124_00135_fill",
            "page_index": 4,
            "top_line": 124,
            "bottom_line": 135,
            "model_used": "G3 Surgical Gap-Fill",
            "content_hash": "hfill",
        },
        "frame_01008_01016_eof_dup": {
            "frame_id": "frame_01008_01016_eof_dup",
            "page_index": 5,
            "top_line": 1008,
            "bottom_line": 1016,
            "model_used": "G3 Decoupled Fast Capture",
            "content_hash": "heof",
        },
    }
    monkeypatch.setattr(state, "captured_frames", dict(frames))

    res = state.prune_regressed_frames()
    assert "frame_00124_00135_fill" in state.captured_frames
    assert "frame_00124_00135_fill" not in deleted_in_db
    assert "frame_01008_01016_eof_dup" not in state.captured_frames
    assert "frame_01008_01016_eof_dup" in res["pruned_frame_ids"]

    audit = audit_part_frames_zero_gap(list(state.captured_frames.values()), eof_line=1016)
    assert audit["gap_count"] == 0
    assert audit["pre_ocr_gate_passed"] is True


def test_navigate_to_target_top_line_upward_from_eof_does_not_short_circuit(monkeypatch):
    """
    Regression test for `adb_service.navigate_to_target_top_line` short-circuiting as EOF
    on Attempt 1 (and prematurely marking DB status='completed'!) when scrolling UPWARD
    from EOF (L1008..1016) to fill an internal gap (target_top=125).
    """
    dummy_png = _make_dummy_png_bytes()
    reconcile_called = []
    monkeypatch.setattr(
        state,
        "reconcile_eof_total_lines_and_complete_project",
        lambda **kw: reconcile_called.append(kw) or {"target_total_lines": 1016},
    )
    monkeypatch.setattr(db, "get_active_project", lambda: {"id": "p_up", "target_total_lines": 1016})
    monkeypatch.setattr(state, "document_lines", {})
    monkeypatch.setattr(state, "latest_telemetry", {"target_total_lines": 1016})

    call_idx = {"n": 0}
    dispatched_cmds = []

    async def fake_capture_ext(serial, **kwargs):
        return dummy_png

    async def fake_adb_shell(cmd, serial=None, timeout=10.0):
        dispatched_cmds.append(cmd)
        return ""

    def fake_detect_top(img, target_top=1, dpi_factor=1.0):
        call_idx["n"] += 1
        if call_idx["n"] == 1:
            # Initially parked at EOF L1008..1016
            return 1008, {
                "gutter": [(304, 1008), (331, 1009), (920, 1016)],
                "bottom_gutter_line": 1016,
                "avg_pitch": 27.0,
                "effective_top_row_y": 304.0,
            }
        # After PageUp / Up keystroke, viewport arrives at L125..138
        return 125, {
            "gutter": [(304, 125), (331, 126), (920, 138)],
            "bottom_gutter_line": 138,
            "avg_pitch": 27.0,
            "effective_top_row_y": 304.0,
        }

    with (
        patch.object(adb_service, "get_active_adb_serial", AsyncMock(return_value="192.168.86.98:38333")),
        patch.object(adb_service, "detect_external_display_id", AsyncMock(return_value=2)),
        patch.object(adb_service, "fetch_current_display_dpi_factor", AsyncMock(return_value=(1.0, 240))),
        patch.object(adb_service, "dismiss_keyboard", AsyncMock(return_value=True)),
        patch.object(adb_service, "capture_external_screenshot", AsyncMock(side_effect=fake_capture_ext)),
        patch.object(adb_service, "run_adb_shell", AsyncMock(side_effect=fake_adb_shell)),
        patch.object(adb_service, "send_hid_keycombination", AsyncMock(return_value=True)),
        patch.object(
            adb_service,
            "resolve_and_dismiss_mini_modals",
            AsyncMock(return_value={"detected": False, "snapshot_bytes": dummy_png}),
        ),
        patch.object(ocr_engine, "detect_top_line_from_image", side_effect=fake_detect_top),
        patch.object(
            ocr_engine,
            "detect_line_wrap_state",
            return_value={"is_bottom_wrapped": False, "content_row_count": 14},
        ),
        patch.object(ocr_engine, "editor_viewport_changed", return_value=(True, {"changed": True})),
        patch.object(ocr_engine, "detect_editor_outer_focus_ring_cv", return_value={"detected": False}),
    ):
        res = asyncio.run(
            adb_service.navigate_to_target_top_line(
                target_top=125,
                serial="192.168.86.98:38333",
                display_id=2,
                lines_per_page=24,
                use_page_keys=True,
                max_attempts=5,
                caller_node="verification_trigger",
            )
        )

    assert res["reached"] is True
    assert res["actual_top"] == 125
    assert not res.get("eof_reached")
    assert len(reconcile_called) == 0
    assert len(dispatched_cmds) >= 1


def test_g3_eof_fills_gap_and_automatically_advances_to_g4_and_g5(tmp_path, monkeypatch):
    """
    End-to-end orchestration test for a single-part `prompts.md` project:
      - Existing frames cover 1..125 and 128..1015 (gap [126, 127] + Line 1016 occluded after
        last file's `_map.md` endLine 1014).
      - G3 skips redundant EOF re-capture, runs multi-attempt surgical gap-fill (rejecting an
        off-target 1008..1015 frame on attempt 1, accepting 124..136 on attempt 2!),
      - Recognizes EOF occlusion past max_idx_end=1014 -> passes 0-Gap Gate,
      - Automatically invokes G4 (`run_decoupled_part_ocr_reproduction_group`),
      - Automatically invokes G5 (`execute_dag_group_post_capture_analyzer`) even when G4 has a
        minor attribute delta (`is_complete=False, target_lines_assured=True`).
    """
    dummy_png = _make_dummy_png_bytes()
    proj_id = "proj_prompts_e2e_test"
    frames_store = [
        {
            "frame_id": "f_00001_00125",
            "project_id": proj_id,
            "filename": "f_00001_00125.png",
            "top_line": 1,
            "bottom_line": 125,
            "page_index": 1,
            "status": "captured",
            "model_used": "G3 Decoupled Fast Capture",
        },
        {
            "frame_id": "f_00128_01015",
            "project_id": proj_id,
            "filename": "f_00128_01015.png",
            "top_line": 128,
            "bottom_line": 1015,
            "page_index": 2,
            "status": "captured",
            "model_used": "G3 Decoupled Fast Capture",
        },
    ]
    proj_rec = {
        "id": proj_id,
        "name": "prompts",
        "part_file_name": "prompts.md",
        "part_number": 1,
        "total_parts": 1,
        "target_total_lines": 1016,
        "declared_part_lines": 981,
        "declared_files_in_part": 4,
        "codescan_index": [
            {"file_number": 1, "path": "prompts/a.md", "start_line": 3, "end_line": 136, "lines": 130, "size": 15616},
            {"file_number": 4, "path": "prompts/d.md", "start_line": 862, "end_line": 1014, "lines": 149, "size": 20804},
        ],
    }

    monkeypatch.setattr(state, "FRAMES_DIR", tmp_path)
    monkeypatch.setattr(state, "captured_frames", {f["frame_id"]: dict(f) for f in frames_store})
    monkeypatch.setattr(state, "document_lines", {})
    monkeypatch.setattr(state, "is_project_id_deleted", lambda pid: False)
    monkeypatch.setattr(state, "is_edge_connected", lambda a, b: True)
    monkeypatch.setattr(db, "get_project", lambda pid: dict(proj_rec) if pid == proj_id else None)
    monkeypatch.setattr(db, "get_active_project", lambda: dict(proj_rec))
    monkeypatch.setattr(db, "get_frames", lambda pid: [dict(f) for f in frames_store])
    monkeypatch.setattr(db, "get_document_lines", lambda pid: {})
    monkeypatch.setattr(
        db,
        "save_frame",
        lambda **kw: frames_store.append({
            "frame_id": kw["frame_id"],
            "project_id": kw["project_id"],
            "filename": kw["filename"],
            "top_line": kw["top_line"],
            "bottom_line": kw["bottom_line"],
            "page_index": kw["page_index"],
            "status": kw.get("status", "captured"),
            "model_used": kw.get("model_used", ""),
        }),
    )

    nav_attempt = {"n": 0}

    async def fake_nav_top(**kwargs):
        nav_attempt["n"] += 1
        if nav_attempt["n"] == 1:
            # First attempt lands off-target (must NOT be saved as a surgical fill!)
            return {"status": "ok", "reached": False, "actual_top": 1008, "actual_bottom": 1015, "snapshot_bytes": dummy_png}
        # Second attempt lands squarely on L124..136 closing [126, 127]!
        return {"status": "ok", "reached": True, "actual_top": 124, "actual_bottom": 136, "snapshot_bytes": dummy_png}

    probe_attempt = {"n": 0}

    def fake_probe_gutter(*args, **kwargs):
        probe_attempt["n"] += 1
        if probe_attempt["n"] == 1:
            return {"ok": True, "top_line": 1008, "bottom_line": 1015, "safe_bottom_line": 1015}
        return {"ok": True, "top_line": 124, "bottom_line": 136, "safe_bottom_line": 136}

    g4_calls = []
    g5_calls = []

    async def fake_g4(**kwargs):
        g4_calls.append(kwargs)
        return {
            "status": "success",
            "group": "part_ocr_reproduction",
            "project_id": proj_id,
            "is_complete": False,  # Minor char delta after reconciliation
            "target_assured": False,
            "target_assurance": {"target_lines_assured": True, "max_doc_line": 1015, "effective_target_lines": 1016},
            "total_document_lines": 1015,
            "frames_processed": len(frames_store),
        }

    async def fake_g5(**kwargs):
        g5_calls.append(kwargs)
        return {
            "status": "success",
            "group": "post_capture_analyzer",
            "project_id": proj_id,
            "vfs_files_count": 4,
        }

    with (
        patch.object(adb_service, "get_active_adb_serial", AsyncMock(return_value="192.168.86.98:38333")),
        patch.object(adb_service, "detect_external_display_id", AsyncMock(return_value=2)),
        patch.object(adb_service, "fetch_current_display_dpi_factor", AsyncMock(return_value=(1.0, 240))),
        patch.object(adb_service, "run_adb_shell", AsyncMock(return_value="")),
        patch.object(adb_service, "navigate_to_target_top_line", AsyncMock(side_effect=fake_nav_top)),
        patch("services.ui_automator_service.ensure_target_part_file_open_for_capture", AsyncMock(return_value={"ok": True, "switched": False})),
        patch("services.map_ocr_engine.probe_map_gutter_bounds_fast", side_effect=fake_probe_gutter),
        patch.object(pdcs, "run_decoupled_part_ocr_reproduction_group", AsyncMock(side_effect=fake_g4)),
        patch.object(dh, "execute_dag_group_post_capture_analyzer", AsyncMock(side_effect=fake_g5)),
        patch.object(dh, "emit_dag_telemetry_event", AsyncMock(return_value=None)),
        patch.object(state.ws_manager, "broadcast", AsyncMock(return_value=None)),
    ):
        res = asyncio.run(
            dh.execute_dag_group_capture_alignment(
                serial="192.168.86.98:38333",
                project_id=proj_id,
                display_id=2,
            )
        )

    assert res["status"] == "success"
    assert res["pre_ocr_gate_passed"] is True
    assert res["surgical_fills_count"] == 1
    # Off-target L1008..1015 attempt was rejected; only L124..136 fill was saved!
    assert any(f["top_line"] == 124 and f["bottom_line"] == 136 for f in frames_store)
    assert not any(f["top_line"] == 1008 and f["bottom_line"] == 1015 for f in frames_store)
    assert len(g4_calls) == 1
    assert g4_calls[0]["project_id"] == proj_id
    assert len(g5_calls) == 1
    assert g5_calls[0]["project_id"] == proj_id
    assert res["g4_status"] == "success"
    assert res["g5_status"] == "success"
    assert res["analyzer_result"]["vfs_files_count"] == 4


def test_direct_g4_run_automatically_advances_to_g5(monkeypatch):
    """
    Calling `execute_dag_group_ocr_reproduction` directly (Play G4 button or API)
    MUST automatically proceed to G5 (`execute_dag_group_post_capture_analyzer`)
    upon completion (both single-part and all-bundle-parts), unless `skip_analyzer=True`.
    """
    pid = "proj_direct_g4"
    monkeypatch.setattr(state, "is_edge_connected", lambda a, b: True)
    monkeypatch.setattr(state, "is_project_id_deleted", lambda p: False)
    monkeypatch.setattr(db, "get_project", lambda p: {"id": pid, "name": "prompts"} if p == pid else None)

    g5_calls = []

    async def fake_g5(**kwargs):
        g5_calls.append(kwargs)
        return {"status": "success", "group": "post_capture_analyzer", "project_id": kwargs.get("project_id"), "vfs_files_count": 4}

    fake_single_g4 = AsyncMock(side_effect=lambda **kw: {
        "status": "success",
        "group": "part_ocr_reproduction",
        "project_id": pid,
        "is_complete": True,
        "target_assured": True,
        "total_document_lines": 1016,
    })
    fake_bundle_g4 = AsyncMock(side_effect=lambda **kw: {
        "status": "success",
        "group": "part_ocr_reproduction",
        "bundle_id": "bundle_p",
        "parts_failed": 0,
        "all_targets_assured": False,
        "per_part_results": [{"part_number": 1, "project_id": pid, "total_document_lines": 1016, "is_complete": True}],
    })

    with (
        patch.object(pdcs, "run_decoupled_part_ocr_reproduction_group", fake_single_g4),
        patch.object(pdcs, "run_bundle_all_parts_ocr_and_stitch", fake_bundle_g4),
        patch.object(dh, "execute_dag_group_post_capture_analyzer", AsyncMock(side_effect=fake_g5)),
        patch.object(dh, "emit_dag_telemetry_event", AsyncMock(return_value=None)),
    ):
        res1 = asyncio.run(dh.execute_dag_group_ocr_reproduction(project_id=pid))
        assert res1["status"] == "success"
        assert res1["g5_status"] == "success"
        assert len(g5_calls) == 1

        # Explicit skip_analyzer=True must suppress G5
        res_skip = asyncio.run(dh.execute_dag_group_ocr_reproduction(project_id=pid, payload={"skip_analyzer": True}))
        assert "analyzer_result" not in res_skip
        assert len(g5_calls) == 1

        # Multi-part all_bundle_parts=True must also advance to G5
        res_bundle = asyncio.run(
            dh.execute_dag_group_ocr_reproduction(project_id=pid, payload={"all_bundle_parts": True, "bundle_id": "bundle_p"})
        )
        assert res_bundle["status"] == "success"
        assert res_bundle["g5_status"] == "success"
        assert len(g5_calls) == 2


def test_map_json_attribute_guided_file_stitching_with_corrupted_markers_and_ocr_path_drift():
    """
    Verifies `_map.md` JSON attribute-driven stitching across 4 embedded `.md` files (matching
    the exact `prompts_map.md` + `prompts.md` structure):
      - File 1: clean markers with nested ```ts code fence inside embedded `.md` and `chars=0` in `_map.md`
      - File 2: OCR-garbled `CODESCAN_FILE_END` marker -> `_map.md` `end_line` prevents swallowing File 3!
      - File 3: OCR-garbled/missing `CODESCAN_FILE_START` marker -> `_map.md` JSON `[start_line..end_line]`
        recovers & stitches File 3 with exact `lines`, `size`, `chars`, `start_line`, `end_line`, `path`!
      - File 4: `_map.md` OCR path drift (`exclusiOns.md` / `exclusi0ns.md`) vs clean `exclusions.md` ->
        matches 1:1 with zero false mismatches or duplicate missing-file entries!
    """
    assert paths_match_with_ocr_tolerance(
        "prompts/folder/trace-build-failure-original-root-cause-exclusiOns.md",
        "prompts/folder/trace-build-failure-original-root-cause-exclusions.md",
    )
    assert paths_match_with_ocr_tolerance(
        "prompts/folder/trace-build-failure-original-root-cause-exclusi0ns.md",
        "prompts/folder/trace-build-failure-original-root-cause-exclusions.md",
    )

    f1_body = ["# Token Slicer", "```ts", "export const x = 1;", "```", "Done."]
    f2_body = ["# API Contracts", "Line two of contracts", "Line three of contracts"]
    f3_body = ["# Exception Prompts", "Root cause prompt"]
    f4_body = ["# Root Cause Exclusions", "Verify tsconfig and vite-env.d.ts"]

    def _stats(lines):
        s = "\n".join(lines)
        return len(lines), len(s), len(s.encode("utf-8"))

    l1, c1, sz1 = _stats(f1_body)
    l2, c2, sz2 = _stats(f2_body)
    l3, c3, sz3 = _stats(f3_body)
    l4, c4, sz4 = _stats(f4_body)

    p1 = "prompts/docs/compilability-token-slicer.md"
    p2 = "prompts/docs/copilot sandbox api contracts.md"
    p3 = "prompts/docs/prompts for exceptions.md"
    p4_clean = "prompts/docs/trace-build-failure-original-root-cause-exclusions.md"
    p4_map_ocr = "prompts/docs/trace-build-failure-original-root-cause-exclusi0ns.md"

    md_lines = []
    # File 1 (startLine=3, endLine=3+1+5+1+1=11)
    md_lines.append("")  # L1
    md_lines.append(f"### 1. `{p1}`")  # L2
    f1_start = len(md_lines) + 1  # L3
    f1_end = f1_start + 1 + l1 + 2
    md_lines.append(f'<!-- CODESCAN_FILE_START path="{p1}" type=".md" size="{sz1}" lines="{l1}" chars="{c1}" startLine="{f1_start}" endLine="{f1_end}" -->')
    md_lines.append("````markdown")
    md_lines.extend(f1_body)
    md_lines.append("````")
    md_lines.append("<!-- CODESCAN_FILE_END -->")
    assert len(md_lines) == f1_end

    # File 2 (with OCR-corrupted CODESCAN_FILE_END!)
    md_lines.append("")
    md_lines.append(f"### 2. `{p2}`")
    f2_start = len(md_lines) + 1
    f2_end = f2_start + 1 + l2 + 2
    md_lines.append(f'<!-- CODESCAN_FILE_START path="{p2}" type=".md" size="{sz2}" lines="{l2}" chars="{c2}" startLine="{f2_start}" endLine="{f2_end}" -->')
    md_lines.append("````markdown")
    md_lines.extend(f2_body)
    md_lines.append("````")
    md_lines.append("<!-- CORRUPTED_GARBAGE_END_TAG -->")  # Deliberately unreadable end tag!
    assert len(md_lines) == f2_end

    # File 3 (with completely garbled/missing CODESCAN_FILE_START -> recovered via _map.md JSON bounds!)
    md_lines.append("")
    md_lines.append(f"### 3. `{p3}`")
    f3_start = len(md_lines) + 1
    f3_end = f3_start + 1 + l3 + 2
    md_lines.append("<< GARBLED_START_LINE >>")  # Deliberately unparseable start tag!
    md_lines.append("````markdown")
    md_lines.extend(f3_body)
    md_lines.append("````")
    md_lines.append("<!-- CODESCAN_FILE_END -->")
    assert len(md_lines) == f3_end

    # File 4 (clean path in file vs `exclusi0ns.md` OCR drift in _map.md JSON!)
    md_lines.append("")
    md_lines.append(f"### 4. `{p4_clean}`")
    f4_start = len(md_lines) + 1
    f4_end = f4_start + 1 + l4 + 2
    md_lines.append(f'<!-- CODESCAN_FILE_START path="{p4_clean}" type=".md" size="{sz4}" lines="{l4}" chars="{c4}" startLine="{f4_start}" endLine="{f4_end}" -->')
    md_lines.append("````markdown")
    md_lines.extend(f4_body)
    md_lines.append("````")
    md_lines.append("<!-- CODESCAN_FILE_END -->")
    assert len(md_lines) == f4_end

    map_codescan_index = [
        {"file_number": 1, "path": p1, "normalized_path": p1, "start_line": f1_start, "end_line": f1_end, "lines": l1, "size": sz1, "chars": 0, "type": ".md"},
        {"file_number": 2, "path": p2, "normalized_path": p2, "start_line": f2_start, "end_line": f2_end, "lines": l2, "size": sz2, "chars": c2, "type": ".md"},
        {"file_number": 3, "path": p3, "normalized_path": p3, "start_line": f3_start, "end_line": f3_end, "lines": l3, "size": sz3, "chars": c3, "type": ".md"},
        {"file_number": 4, "path": p4_map_ocr, "normalized_path": p4_map_ocr, "start_line": f4_start, "end_line": f4_end, "lines": l4, "size": sz4, "chars": c4, "type": ".md"},
    ]

    # Strict G4.5b pass (default fallback_stitch_from_map_bounds=False) still detects File 3's
    # corrupted START marker for source-image repair while stitching Files 1, 2 (map-bounded), and 4 cleanly.
    ver_strict = verify_codescan_file_markers_and_metrics(
        list(md_lines),
        project_id=None,
        self_heal=False,
        recover_wrapped_from_png=False,
        preemptive_codescan_index=map_codescan_index,
        is_part_complete=True,
    )
    assert len(ver_strict["vfs_files"]) == 3

    # G5 VFS materialization pass (`fallback_stitch_from_map_bounds=True`) deterministically stitches
    # ALL 4 files using `_map.md` JSON attributes (path, startLine, endLine, lines, chars, size)!
    ver = verify_codescan_file_markers_and_metrics(
        list(md_lines),
        project_id=None,
        self_heal=False,
        recover_wrapped_from_png=False,
        preemptive_codescan_index=map_codescan_index,
        is_part_complete=True,
        fallback_stitch_from_map_bounds=True,
    )
    vfs_files = ver["vfs_files"]
    assert len(vfs_files) == 4
    assert [f["actual_lines"] for f in vfs_files] == [l1, l2, l3, l4]
    assert [f["actual_size"] for f in vfs_files] == [sz1, sz2, sz3, sz4]
    assert [f["actual_chars"] for f in vfs_files] == [c1, c2, c3, c4]
    assert vfs_files[0]["content"] == "\n".join(f1_body)
    assert vfs_files[1]["content"] == "\n".join(f2_body)
    assert vfs_files[1]["bounded_by_map_end"] is True
    assert vfs_files[2]["content"] == "\n".join(f3_body)
    assert vfs_files[2]["stitched_from_map_bounds"] is True
    assert vfs_files[3]["content"] == "\n".join(f4_body)
    assert all(f["all_metrics_match"] for f in vfs_files)

    # Sidebar reconciliation & full part attribute audit must ALSO agree 100% across all 4 files!
    reconciled_entries, rec_summary = reconcile_codescan_index_with_vfs(
        map_codescan_index,
        vfs_files,
        start_markers=ver["markers_summary"]["start_markers"],
        current_bottom_line=len(md_lines),
        is_part_complete=True,
    )
    assert len(reconciled_entries) == 4
    assert all(e["verification_status"] == "matched" for e in reconciled_entries)

    proj_stub = {
        "name": "prompts",
        "part_file_name": "prompts.md",
        "target_total_lines": len(md_lines),
        "declared_files_in_part": 4,
        "declared_part_lines": l1 + l2 + l3 + l4,
        "declared_part_chars": c1 + c2 + c3 + c4,
        "declared_part_size_bytes": sz1 + sz2 + sz3 + sz4,
        "codescan_index": map_codescan_index,
    }
    attr_eval = evaluate_part_and_files_attributes(
        list(md_lines),
        project=proj_stub,
        codescan_verification=ver,
    )
    assert attr_eval["exact_100pct_match"] is True
    assert attr_eval["matched_files_count"] == 4
    assert attr_eval["mismatched_files_count"] == 0
    assert attr_eval["missing_indexed_files_count"] == 0
