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


def test_g1_stays_inside_user_base_folder_and_never_navigates_away(monkeypatch):
    """
    Regression test for G1 switching out of the user's Teams/OneDrive base folder
    (e.g. `Analyzer_12-23-05` containing `prompts.md` and `prompts_map.md`):
      1. `exit_markdown_to_folder_list()` MUST NOT tap Back Arrow ('<-') when Teams
         is ALREADY on a folder view (even if OCR detects only 1 file row!).
      2. `navigate_teams_onedrive_path_to_markdown()` MUST NOT run `monkey` or navigate
         to hardcoded `OneDrive -> Markdowns -> ficus-platform` when the current folder
         ALREADY contains `prompts_map.md` and `prompts.md` (even though folder name
         `Analyzer_12-23-05` doesn't contain `'prompts'`).
    """
    from services import ui_automator_service as uas

    dummy_png = _make_dummy_png_bytes()
    dummy_img = cv2.imdecode(np.frombuffer(dummy_png, np.uint8), cv2.IMREAD_COLOR)
    adb_cmds = []

    async def fake_adb(cmd, serial=None, timeout=10.0):
        adb_cmds.append(cmd)
        return ""

    # 1. `exit_markdown_to_folder_list` with 1 file visible in `Analyzer_12-23-05`
    scan_1_file = {
        "is_folder_view": True,
        "folder_name": "Analyzer_12-23-05",
        "files": [{"file_name": "prompts_map.md", "is_map_file": True, "tap_coords": [200, 320]}],
        "map_files": [{"file_name": "prompts_map.md", "is_map_file": True, "tap_coords": [200, 320]}],
        "map_file": {"file_name": "prompts_map.md", "is_map_file": True, "tap_coords": [200, 320]},
    }
    with (
        patch.object(uas, "get_active_adb_serial", AsyncMock(return_value="192.168.86.98:38333")),
        patch.object(uas, "detect_external_display_id", AsyncMock(return_value=2)),
        patch.object(uas, "dismiss_keyboard", AsyncMock(return_value=True)),
        patch.object(adb_service, "resolve_and_dismiss_mini_modals", AsyncMock(return_value={"detected": False})),
        patch.object(uas, "_capture_decoded_frame", AsyncMock(return_value=(dummy_png, dummy_img))),
        patch.object(uas, "scan_folder_markdown_files_cv", return_value=scan_1_file),
        patch.object(uas, "run_adb_shell", AsyncMock(side_effect=fake_adb)),
    ):
        res_exit = asyncio.run(uas.exit_markdown_to_folder_list(serial="192.168.86.98:38333", display_id=2))

    assert res_exit["success"] is True
    assert res_exit["already_in_folder"] is True
    assert not any("tap" in c for c in adb_cmds)

    # 2. `navigate_teams_onedrive_path_to_markdown` while already inside `Analyzer_12-23-05`
    scan_base_folder = {
        "is_folder_view": True,
        "is_subfolder_container": False,
        "folder_name": "Analyzer_12-23-05",
        "base_prefix": "prompts",
        "parent_bundle_name": "prompts",
        "files": [
            {"file_name": "prompts.md", "is_map_file": False, "part_number": 1, "tap_coords": [200, 230]},
            {"file_name": "prompts_map.md", "is_map_file": True, "tap_coords": [200, 320]},
        ],
        "map_files": [{"file_name": "prompts_map.md", "is_map_file": True, "tap_coords": [200, 320]}],
        "map_file": {"file_name": "prompts_map.md", "is_map_file": True, "tap_coords": [200, 320]},
        "predetermined_parts": [{"file_name": "prompts.md", "part_number": 1, "tap_coords": [200, 230]}],
    }
    adb_cmds.clear()
    with (
        patch.object(uas, "get_active_adb_serial", AsyncMock(return_value="192.168.86.98:38333")),
        patch.object(uas, "detect_external_display_id", AsyncMock(return_value=2)),
        patch.object(adb_service, "capture_display_screenshot", AsyncMock(return_value=dummy_png)),
        patch.object(uas, "_ensure_teams_authenticated_if_needed", AsyncMock(return_value=dummy_png)),
        patch.object(uas, "scan_folder_markdown_files_cv", return_value=scan_base_folder),
        patch("alignment_engine.detect_teams_markdown_alignment", return_value={"file_name": ""}),
        patch.object(uas, "run_adb_shell", AsyncMock(side_effect=fake_adb)),
        patch.object(uas, "navigate_up_one_teams_folder", AsyncMock(side_effect=AssertionError("Must NOT navigate UP out of base folder!"))),
    ):
        res_nav = asyncio.run(
            uas.navigate_teams_onedrive_path_to_markdown(
                serial="192.168.86.98:38333",
                display_id=2,
                bundle_folder_name="prompts",
                target_file_name="prompts_map.md",
                open_editor=False,
            )
        )

    assert res_nav["success"] is True
    # Must NEVER run `monkey` (which relaunches/switches Teams) or leave `Analyzer_12-23-05`!
    assert not any("monkey" in c for c in adb_cmds)
    assert res_nav["folder_scan"]["folder_name"] == "Analyzer_12-23-05"


def test_prompts_map_ocr_trailing_junk_cloud_occluded_end_and_doubled_index():
    """
    Regression test using the exact OCR glitches captured live from `prompts_map.md`:
      - Line 24: `"part": " of 1",.",` (trailing OCR punctuation/quote garbage after comma)
      - Line 65: `"#": 33,` (OCR doubled digit `#3` -> `33` in a 4-file part)
      - Line 89: `      ODESCAN_MAP_END -->` (Cloud-Sync icon covered `<!-- C`)
    All 4 files MUST parse 100% cleanly in document order (`1, 2, 3, 4`) with `has_map_end=True`.
    """
    from services import bundle_map_parser as bmp, map_ocr_engine as moe

    assert moe.canonicalize_map_line("      ODESCAN_MAP_END -->") == "<!-- CODESCAN_MAP_END -->"

    live_ocr_map_lines = [
        "# prompts (Bundle Map)",
        "",
        "> **Generated by Analyzer (Platform Scan)** | 2026-12-23T23:27:13.624Z",
        "> Total Parts: **1** | Total Project Files: **4**",
        "> Total Size: **57.5 KB** | Total Lines: **981** | Total Characters: **58,789**",
        "",
        "<!-- CODESCAN_MAP_START -->",
        "```json",
        "{",
        '  "schemaVersion": "1.0",',
        '  "projectName": "prompts",',
        '  "generatedBy": "Analyzer (Platform Scan)",',
        '  "generatedAt": "2026-12-23T23:27:13.624Z",',
        '  "totalParts": 1,',
        '  "totalProjectFiles": 4,',
        '  "totalSize": "57.5 KB",',
        '  "totalSizeBytes": 58844,',
        '  "totalPartFileBytes": 60614,',
        '  "totalLines": 981,',
        '  "totalChars": 58789,',
        '  "parts": [',
        "    {",
        '      "fileName": "prompts.md",',
        '      "part": " of 1",.",',
        '      "partIndex": 1,',
        '      "totalParts": 1,',
        '      "filesInPart": 4,',
        '      "totalProjectFiles": 4,',
        '      "partSize": "57.5 KB",',
        '      "partSizeBytes": 58844,',
        '      "partFileBytes": 60614,',
        '      "partTotalLines": 981,',
        '      "partTotalChars": 58789,',
        '      "directoryStructure": [',
        "        {",
        '          "path": "copilot sandbox dixui insuranceapp trace and compilable api contracts",',
        '          "files": [',
        '            {"name": "compilability-token-slicer.md", "startLine": 3, "endLine": 136, "code_scan_index": {"#": 1, "path": "prompts/d/compilability-token-slicer.md", "lines": 130, "bytes": 15616}},',
        '            {"name": "copilot sandbox.md", "startLine": 142, "endLine": 841, "code_scan_index": {"#": 2, "path": "prompts/d/copilot sandbox.md", "lines": 696, "bytes": 21656}},',
        '            {"name": "prompts for exceptions.md", "startLine": 847, "endLine": 856, "code_scan_index": {"#": 33, "path": "prompts/d/prompts for exceptions.md", "lines": 6, "bytes": 768}},',
        '            {"name": "trace-build-failure-original-root-cause-exclusions.md", "startLine": 862, "endLine": 1014, "code_scan_index": {"#": 4, "path": "prompts/d/trace-build-failure-original-root-cause-exclusions.md", "lines": 149, "bytes": 20804}}',
        "          ]",
        "        }",
        "      ]",
        "    }",
        "  ]",
        "}",
        "```",
        "      ODESCAN_MAP_END -->",
    ]
    parsed = bmp.parse_bundle_map_markdown(live_ocr_map_lines, map_file_name="prompts_map.md")
    assert parsed["success"] is True
    assert parsed["has_map_end"] is True
    assert parsed["error"] is None
    assert len(parsed["parts"]) == 1
    pt = parsed["parts"][0]
    assert pt["file_name"] == "prompts.md"
    assert pt["part_label"] == "1 of 1"
    assert pt["expected_markdown_lines"] == 1016
    assert [e["file_number"] for e in pt["codescan_index"]] == [1, 2, 3, 4]
    assert [e["start_line"] for e in pt["codescan_index"]] == [3, 142, 847, 862]
    assert [e["end_line"] for e in pt["codescan_index"]] == [136, 841, 856, 1014]
    assert pt["p0_verification"]["overall_status"] == "matched"


def test_g1_aborts_fail_closed_on_map_parse_error_and_never_jumps_to_g2_or_g3(monkeypatch):
    """
    When `part_metadata_scan` fails (e.g. invalid `_map.md` JSON syntax error),
    `execute_dag_group_markdown_file_change` MUST mark G1 as `error`, return
    `status="error"`, and NEVER invoke G2 Initialize or G3 Capture!
    """
    init_calls = []
    loop_calls = []

    async def fake_predetermine(**kwargs):
        return {
            "status": "success",
            "base_prefix": "prompts",
            "folder_name": "Analyzer_12-23-05",
            "map_file_name": "prompts_map.md",
            "map_file": {"file_name": "prompts_map.md", "is_map_file": True},
            "map_files": [{"file_name": "prompts_map.md", "is_map_file": True}],
            "predetermined_parts": [{"part_number": 1, "file_name": "prompts.md"}],
            "total_parts": 1,
            "current_part": 1,
        }

    async def fake_node_0b(node_id, payload):
        assert node_id == "part_metadata_scan"
        state.dag_state["nodes"]["part_metadata_scan"]["status"] = "error"
        state.dag_state["nodes"]["part_metadata_scan"]["error"] = (
            "Expecting property name enclosed in double quotes: line 16 column 17 (char 380)"
        )
        return {
            "status": "error",
            "error": "Expecting property name enclosed in double quotes: line 16 column 17 (char 380)",
            "message": "Expecting property name enclosed in double quotes: line 16 column 17 (char 380)",
        }

    with (
        patch.object(dh, "get_active_adb_serial", AsyncMock(return_value="mock:1234")),
        patch.object(dh, "detect_external_display_id", AsyncMock(return_value=2)),
        patch("services.ui_automator_service.predetermine_bundle_from_folder_screenshot", AsyncMock(side_effect=fake_predetermine)),
        patch.object(dh, "_call_run_single_dag_node", AsyncMock(side_effect=fake_node_0b)),
        patch.object(dh, "execute_dag_group_initialize", AsyncMock(side_effect=lambda **kw: init_calls.append(kw))),
        patch.object(dh, "emit_dag_telemetry_event", AsyncMock(return_value=None)),
        patch.object(state.ws_manager, "broadcast", AsyncMock(return_value=None)),
        patch.object(state, "is_edge_connected", return_value=True),
    ):
        res = asyncio.run(
            dh.execute_dag_group_markdown_file_change(
                serial="mock:1234",
                mode="scan_folder",
                handoff_to_init=True,
                handoff_to_capture=True,
                payload={"inspect_part_contents": True},
            )
        )

    assert res["status"] == "error"
    assert "line 16 column 17" in res["error"]
    assert state.dag_state["groups"]["markdown_file_change"]["status"] == "error"
    assert len(init_calls) == 0
    assert len(loop_calls) == 0


def test_open_bundle_map_and_scan_reject_single_file_prompts_md(monkeypatch):
    """
    Ensures single-file `prompts.md` (`is_multipart=False`) is NEVER mistaken for `prompts_map.md`
    in either `open_bundle_map_file_in_teams` OR `scan_bundle_map_pages_decoupled`!
    """
    from services import ui_automator_service as uas

    dummy_png = _make_dummy_png_bytes()
    dummy_img = cv2.imdecode(np.frombuffer(dummy_png, np.uint8), cv2.IMREAD_COLOR)

    # 1. `open_bundle_map_file_in_teams`: after tapping, if Teams opened `prompts.md` (not `_map.md`), MUST reject!
    folder_scan = {
        "is_folder_view": True,
        "folder_name": "Analyzer_12-23-05",
        "files": [
            {"file_name": "prompts.md", "is_map_file": False, "tap_coords": [200, 230]},
            {"file_name": "prompts_map.md", "is_map_file": True, "tap_coords": [200, 320]},
        ],
        "map_files": [{"file_name": "prompts_map.md", "is_map_file": True, "tap_coords": [200, 320]}],
    }
    scan_calls = {"n": 0}

    def fake_fscan(_img):
        scan_calls["n"] += 1
        return folder_scan if scan_calls["n"] == 1 else {"is_folder_view": False, "files": []}

    with (
        patch.object(uas, "get_active_adb_serial", AsyncMock(return_value="192.168.86.98:38333")),
        patch.object(uas, "detect_external_display_id", AsyncMock(return_value=2)),
        patch.object(uas, "_capture_decoded_frame", AsyncMock(return_value=(dummy_png, dummy_img))),
        patch.object(uas, "scan_folder_markdown_files_cv", side_effect=fake_fscan),
        patch.object(uas, "run_adb_shell", AsyncMock(return_value="")),
        patch.object(adb_service, "detect_teams_auth_or_fingerprint_screen_cv", return_value={"detected": False}),
        patch.object(
            uas,
            "prepare_markdown_editor_window",
            AsyncMock(return_value={"file_name": "prompts.md", "actions": []}),
        ),
    ):
        res_open = asyncio.run(
            uas.open_bundle_map_file_in_teams(
                serial="192.168.86.98:38333",
                display_id=2,
                target_map_file_name="prompts_map.md",
                base_prefix="prompts",
                ensure_editor_ready=True,
            )
        )

    assert res_open["success"] is False
    assert res_open["status"] == "wrong_file_opened"
    assert res_open["opened_file_name"] == "prompts.md"

    # 2. `scan_bundle_map_pages`: if `prompts.md` is open in Teams, MUST refuse before Ctrl+End!
    with (
        patch.object(uas, "get_active_adb_serial", AsyncMock(return_value="192.168.86.98:38333")),
        patch.object(uas, "detect_external_display_id", AsyncMock(return_value=2)),
        patch.object(uas, "run_adb_shell", AsyncMock(return_value="")),
        patch.object(uas, "_capture_decoded_frame", AsyncMock(return_value=(dummy_png, dummy_img))),
        patch.object(uas, "scan_folder_markdown_files_cv", return_value={"is_folder_view": False, "files": []}),
        patch.object(adb_service, "detect_teams_auth_or_fingerprint_screen_cv", return_value={"detected": False}),
        patch("alignment_engine.detect_teams_markdown_alignment", return_value={"file_name": "prompts.md", "is_map_file": False}),
        patch.object(state.ws_manager, "broadcast", AsyncMock(return_value=None)),
    ):
        res_scan = asyncio.run(
            uas.scan_bundle_map_pages(
                serial="192.168.86.98:38333",
                display_id=2,
                map_file_name="prompts_map.md",
            )
        )

    assert res_scan["success"] is False
    assert res_scan["status"] == "error"
    assert "prompts.md" in res_scan["error"]


def test_mode_b_always_runs_g2_initialize_on_uninitialized_part_even_when_target_lines_hydrated(monkeypatch):
    """
    Ensures `run_decoupled_continuous_part_worker` (Mode B single-part, e.g. `prompts.md`)
    ALWAYS runs G2 (`execute_dag_group_initialize`: Calibrate EOF + Flip Home) when a part
    has 0 frames and has not yet been initialized by G2 — even when `_map.md` already hydrated
    `target_total_lines = 1016` and `prompts.md` was already open (`switched=False`)!
    """
    pid = "proj_prompts_need_g2"
    proj_rec = {
        "id": pid,
        "name": "prompts",
        "part_file_name": "prompts.md",
        "part_number": 1,
        "total_parts": 1,
        "frame_count": 0,
        "target_total_lines": 1016,
    }
    timeline = []

    monkeypatch.setattr(state, "is_project_id_deleted", lambda p: False)
    monkeypatch.setattr(state, "captured_frames", {})
    monkeypatch.setattr(state, "document_lines", {})
    monkeypatch.setattr(state, "get_current_project_id", lambda: pid)
    monkeypatch.setattr(db, "get_project", lambda p: dict(proj_rec) if p == pid else None)
    monkeypatch.setattr(db, "get_active_project", lambda: dict(proj_rec))
    monkeypatch.setattr(db, "get_bundle_projects", lambda b: [dict(proj_rec)])
    monkeypatch.setattr(db, "get_frames", lambda p: [])
    state.dag_state.setdefault("groups", {}).setdefault("initialize", {})["initialized_project_id"] = "old_other_proj"

    async def fake_g2(**kwargs):
        timeline.append(("g2_init", kwargs.get("project_id")))
        state.dag_state["groups"]["initialize"]["initialized_project_id"] = pid
        return {"status": "success", "total_lines": 1016, "verified": True}

    async def fake_g3(**kwargs):
        timeline.append(("g3_capture", kwargs.get("project_id")))
        return {"status": "success", "project_id": pid, "pre_ocr_gate_passed": True}

    with (
        patch.object(dh, "get_active_adb_serial", AsyncMock(return_value="mock:9999")),
        patch.object(dh, "detect_external_display_id", AsyncMock(return_value=2)),
        patch.object(state, "sync_multipart_state_from_alignment", return_value={"is_multipart": False, "total_parts": 1}),
        patch.object(state, "sync_resume_frontier_state", return_value={"target_total_lines": 1016, "has_existing_progress": False, "last_bottom_line": 0}),
        patch.object(dh, "execute_dag_group_initialize", AsyncMock(side_effect=fake_g2)),
        patch.object(dh, "execute_dag_group_capture_alignment", AsyncMock(side_effect=fake_g3)),
        patch.object(state.ws_manager, "broadcast", AsyncMock(return_value=None)),
    ):
        res = asyncio.run(dh.run_decoupled_continuous_part_worker(serial="mock:9999", project_id=pid))

    assert res["status"] == "success"
    assert timeline == [("g2_init", pid), ("g3_capture", pid)]


def test_thumbnail_cache_invalidates_when_p0_map_png_is_overwritten(tmp_path, monkeypatch):
    """
    Re-capturing a `_map.md` file reuses the same `p0_map_<slug>_pg<N>.png` filename.
    `_get_cached_thumbnail_bytes` & `/api/frames/{id}/thumbnail` MUST invalidate both disk
    and in-memory caches whenever the source PNG mtime changes, and send `no-cache` for
    unversioned `p0_map_*` URLs so the browser never displays stale captures from an older run.
    """
    import os
    from routers import frames_document as fd

    frames_dir = tmp_path / "frames"
    thumbs_dir = tmp_path / "thumbs"
    frames_dir.mkdir()
    thumbs_dir.mkdir()

    fid = "p0_map_prompts_map_md_pg5"
    src_png = frames_dir / f"{fid}.png"

    # Run 1: solid red PNG
    red = np.zeros((160, 200, 3), dtype=np.uint8)
    red[:, :] = (0, 0, 220)
    ok1, buf1 = cv2.imencode(".png", red)
    assert ok1
    src_png.write_bytes(buf1.tobytes())
    os.utime(src_png, (1700000000, 1700000000))

    monkeypatch.setattr(fd, "THUMBNAILS_DIR", thumbs_dir)
    monkeypatch.setattr(fd, "_get_frame_path", lambda frame_id, filename=None: src_png)
    fd._get_cached_thumbnail_bytes.cache_clear()

    resp1 = asyncio.run(fd.get_frame_thumbnail(fid, request=None, w=100, h=80, q=80, fmt="webp", v=None))
    assert resp1.status_code == 200
    assert "no-cache" in resp1.headers["Cache-Control"]
    etag1 = resp1.headers["ETag"]
    bytes1 = resp1.body

    # Run 2: overwrite same `p0_map_..._pg5.png` with solid green PNG and newer mtime
    green = np.zeros((160, 200, 3), dtype=np.uint8)
    green[:, :] = (0, 220, 0)
    ok2, buf2 = cv2.imencode(".png", green)
    assert ok2
    src_png.write_bytes(buf2.tobytes())
    os.utime(src_png, (1700000500, 1700000500))

    resp2 = asyncio.run(fd.get_frame_thumbnail(fid, request=None, w=100, h=80, q=80, fmt="webp", v=None))
    assert resp2.status_code == 200
    assert resp2.headers["ETag"] != etag1
    assert resp2.body != bytes1


def test_scan_bundle_map_pages_does_not_stop_early_at_provisional_ctrl_end_without_map_end(tmp_path, monkeypatch):
    """
    If upfront `Ctrl+End` calibration stops prematurely (e.g. Line 77 with `has_codescan_map_end=False`),
    `scan_bundle_map_pages` MUST verify the candidate bottom frame with `scan_map_frame_fast`,
    refuse to break early when `CODESCAN_MAP_END` is absent, and continue scrolling until Line 89
    where `ODESCAN_MAP_END -->` is captured — setting `has_codescan_map_end=True` on Pg 5!
    """
    from services import ui_automator_service as uas

    monkeypatch.setattr(state, "FRAMES_DIR", tmp_path)
    monkeypatch.setattr(state, "was_bundle_deleted_since", lambda *a, **kw: False)

    # Create 5 distinct synthetic PNG frames
    frames_bytes = []
    frames_imgs = []
    for i in range(5):
        img = np.zeros((120, 160, 3), dtype=np.uint8)
        img[:, :] = (20 + i * 35, 30, 40)
        ok, buf = cv2.imencode(".png", img)
        assert ok
        frames_bytes.append(buf.tobytes())
        frames_imgs.append(img)

    # Probe ranges: Pg1=1..23, Pg2=23..44, Pg3=44..64, Pg4=63..77 (provisional Ctrl+End!), Pg5=68..89 (true EOF!)
    page_ranges = [(1, 23), (23, 44), (44, 64), (63, 77), (68, 89)]
    cap_state = {"idx": 0}

    async def fake_cap_dec(ser, disp_id, actions=None, ensure_auth=True):
        # First 2 calls are pre-capture guards -> return Pg 1 image
        idx = min(cap_state["idx"], len(frames_bytes) - 1)
        return frames_bytes[idx], frames_imgs[idx]

    async def fake_dispatch_step(**kwargs):
        cap_state["idx"] = min(cap_state["idx"] + 1, len(frames_bytes) - 1)
        return {"ok": True}

    def fake_probe_bounds(img_or_path, fallback_top=0, title_name="", fid="", pg_idx=0):
        idx = min(max(0, pg_idx - 1), len(page_ranges) - 1)
        tl, bl = page_ranges[idx]
        return {
            "top_line": tl,
            "safe_bottom_line": bl,
            "bottom_line": bl,
            "visible_visual_rows": 22,
            "caret_zone": "bottom",
            "caret_row_idx": 21,
            "gutter_map": [(300.0, tl), (860.0, bl)],
            "pitch_y": 27.0,
            "top_row_y": 300.0,
        }

    def fake_scan_fast(img_or_path, fallback_top=0, title_name="", fid="", pg_idx=0):
        idx = min(max(0, pg_idx - 1), len(page_ranges) - 1)
        tl, bl = page_ranges[idx]
        rows = []
        for ln in range(tl, bl + 1):
            if ln == 7:
                txt = "<!-- CODESCAN_MAP_START -->"
            elif ln == 89:
                txt = "      ODESCAN_MAP_END -->"
            else:
                txt = f"line {ln}"
            rows.append({"line_number": ln, "text": txt, "confidence": 0.99, "is_bottom_clipped": False})
        return {
            "top_line": tl,
            "safe_bottom_line": bl,
            "bottom_line": bl,
            "logical_rows": rows,
            "has_codescan_map_start": tl <= 7 <= bl,
            "codescan_map_start_line": 7 if tl <= 7 <= bl else 0,
            "has_codescan_map_end": tl <= 89 <= bl,
            "codescan_map_end_line": 89 if tl <= 89 <= bl else 0,
            "detected_title_bar_file_name": "prompts_map.md",
        }

    with (
        patch.object(uas, "get_active_adb_serial", AsyncMock(return_value="192.168.86.98:38333")),
        patch.object(uas, "detect_external_display_id", AsyncMock(return_value=2)),
        patch.object(uas, "run_adb_shell", AsyncMock(return_value="")),
        patch.object(uas, "dismiss_keyboard", AsyncMock(return_value=None)),
        patch.object(uas, "get_display_dimensions", AsyncMock(return_value=(1280, 1024))),
        patch.object(uas, "direct_hid_to_display", AsyncMock(return_value=None)),
        patch.object(uas, "_capture_decoded_frame", AsyncMock(side_effect=fake_cap_dec)),
        patch.object(uas, "scan_folder_markdown_files_cv", return_value={"is_folder_view": False, "files": []}),
        patch.object(adb_service, "detect_teams_auth_or_fingerprint_screen_cv", return_value={"detected": False}),
        patch("alignment_engine.detect_teams_markdown_alignment", return_value={"file_name": "prompts_map.md", "is_map_file": True}),
        patch.object(
            uas,
            "calibrate_map_eof_via_ctrl_end",
            AsyncMock(return_value={
                "eof_line": 77,
                "top_line": 56,
                "bottom_line": 77,
                "has_codescan_map_end": False,
                "offline_overlay_detected": False,
                "eof_probe_method": "gutter_direct",
                "logical_rows": [],
            }),
        ),
        patch.object(uas, "dispatch_accelerated_viewport_step", AsyncMock(side_effect=fake_dispatch_step)),
        patch("ocr_engine.editor_viewport_changed", return_value=(True, 10.0)),
        patch("services.map_ocr_engine.probe_map_gutter_bounds_fast", side_effect=fake_probe_bounds),
        patch("services.map_ocr_engine.scan_map_frame_fast", side_effect=fake_scan_fast),
        patch("services.map_ocr_engine.compute_map_viewport_hash", side_effect=lambda im: f"hash_{int(im[0, 0, 0])}"),
        patch.object(state.ws_manager, "broadcast", AsyncMock(return_value=None)),
    ):
        res = asyncio.run(
            uas.scan_bundle_map_pages(
                serial="192.168.86.98:38333",
                display_id=2,
                map_file_name="prompts_map.md",
                max_pages=10,
            )
        )

    assert res["map_frames_captured"] == 5
    assert res["map_end_line"] == 89
    assert res["stop_gate_triggered"] is True
    assert res["stop_gate_reason"] == "codescan_map_end_reached"
    assert res["map_frames"][-1]["bottom_line"] == 89
    assert res["map_frames"][-1]["has_codescan_map_end"] is True


def test_delete_prompts_project_clears_all_captures_thumbnails_sqlite_tables_and_folder_artifacts(tmp_path, monkeypatch):
    """
    Deleting `prompts` (folder `Analyzer_12-23-05`) MUST purge:
      - ALL captured frame PNGs (>60 frames, verifying no 60-stem truncation bug!) AND ALL `_384x216.webp` thumbnails
      - ALL `p0_map_prompts_map_md_pg*.png` + `p0_map_analyzer_12_23_05_*` map captures & thumbnails
      - ALL `bundle_maps/*_map.json`, `bundle_scan_timelines/`, `bundles/`, `exports/`, `sandbox/<pid>/`, `bundle_folder_manifest.png`
      - ALL SQLite3 tables (`projects`, `frames`, `document_lines`, `vfs_files`, `project_telemetry`,
        `project_reference_lines`, `sessions.active_project_id`) for BOTH `prompts` AND any stray row
        tied to folder `Analyzer_12-23-05`
      - `project_diagnostics_trace.json` + in-memory `multipart_bundle_state` across sessions
    While keeping unrelated projects (e.g. `DIXUI_impact` in shared category `ficus-platform`) 100% untouched!
    """
    import json
    from routers import frames_document as fd, projects as proj_router
    from services.session_manager import session_manager as sm

    # Isolated SQLite DB + storage dirs in tmp_path
    storage_dir = tmp_path / "storage"
    data_dir = storage_dir / "data"
    frames_dir = storage_dir / "frames"
    thumbs_dir = tmp_path / "thumbnails"
    bmaps_dir = data_dir / "bundle_maps"
    timelines_dir = storage_dir / "bundle_scan_timelines"
    bundles_dir = storage_dir / "bundles"
    exports_dir = storage_dir / "exports"
    sandbox_dir = storage_dir / "sandbox"
    for d in (data_dir, frames_dir, thumbs_dir, bmaps_dir, timelines_dir, bundles_dir, exports_dir, sandbox_dir):
        d.mkdir(parents=True, exist_ok=True)

    test_db = data_dir / "test_delete_cleanup.db"
    monkeypatch.setattr(db, "DB_PATH", test_db)
    monkeypatch.setattr(db, "FRAMES_DIR", frames_dir)
    monkeypatch.setattr(db, "STORAGE_FRAMES_DIR", frames_dir)
    monkeypatch.setattr(db, "THUMBNAILS_DIR", thumbs_dir)
    monkeypatch.setattr(db, "ALL_FRAMES_DIRS", [frames_dir, thumbs_dir])
    monkeypatch.setattr(db, "BUNDLES_DIR", bundles_dir)
    monkeypatch.setattr(db, "EXPORTS_DIR", exports_dir)
    monkeypatch.setattr(state, "FRAMES_DIR", frames_dir)
    monkeypatch.setattr(state, "DIAGNOSTICS_TRACE_FILE", data_dir / "project_diagnostics_trace.json")
    monkeypatch.setattr(state, "_WORKSPACE_MIRROR_TRACE_FILE", tmp_path / "mirror_trace.json")
    monkeypatch.setattr(state, "RECAPTURE_QUEUE_FILE", data_dir / "recapture_queue.json")
    monkeypatch.setattr(fd, "THUMBNAILS_DIR", thumbs_dir)
    import config as _cfg
    monkeypatch.setattr(_cfg, "STORAGE_DIR", storage_dir)

    db.init_db()

    # 1. Create an unrelated project in generic category `ficus-platform` (MUST SURVIVE!)
    keep_proj = db.create_project(
        name="DIXUI_impact_part1",
        bundle_id="bundle_dixui_impact",
        bundle_name="DIXUI_impact",
        part_number=1,
        total_parts=8,
        part_file_name="DIXUI_impact_part1.md",
        category_folder="ficus-platform",
    )
    keep_pid = keep_proj["id"]
    keep_frame_png = frames_dir / "frame_keep_dixui.png"
    keep_frame_png.write_bytes(b"PNG_KEEP")
    keep_thumb = thumbs_dir / "frame_keep_dixui_384x216.webp"
    keep_thumb.write_bytes(b"WEBP_KEEP")
    db.save_frame(keep_pid, "frame_keep_dixui", "frame_keep_dixui.png", 1, 20, 1)

    # 2. Create `prompts` project in folder `Analyzer_12-23-05` + a stray row linked to `Analyzer_12-23-05`
    prompts_proj = db.create_project(
        name="prompts",
        bundle_id="bundle_prompts",
        bundle_name="prompts",
        part_number=1,
        total_parts=1,
        part_file_name="prompts.md",
        category_folder="Analyzer_12-23-05",
    )
    pid = prompts_proj["id"]
    stray_folder_proj = db.create_project(
        name="Analyzer_12-23-05",
        description="Stray folder row from Analyzer_12-23-05",
        bundle_id="bundle_analyzer_12_23_05",
        bundle_name="Analyzer_12-23-05",
        category_folder="Analyzer_12-23-05",
    )
    stray_pid = stray_folder_proj["id"]

    # Seed 72 frames (>60 to prove thumbnail cleanup has NO 60-frame cutoff!), document_lines, vfs_files, telemetry, reference_lines, sessions
    for i in range(1, 73):
        fid = f"frame_{i:05d}_{i+10:05d}_20261224_010500_{i:03d}"
        (frames_dir / f"{fid}.png").write_bytes(b"PNG_PROMPTS")
        (thumbs_dir / f"{fid}_384x216.webp").write_bytes(b"WEBP_PROMPTS")
        db.save_frame(pid, fid, f"{fid}.png", i, i + 10, i)
    db.save_document_lines(pid, {1: {"text": "# prompts", "confidence": 0.99, "frame_id": "frame_00001_00011_20261224_010500_001", "verified": True}})
    db.save_vfs_files(pid, [{"path": "prompts/a.md", "normalized_path": "prompts/a.md", "ext": ".md", "content": "hi"}])
    db.save_project_telemetry(pid, {"status_message": "scanning prompts"}, {"total_tokens": 10})
    db.save_project_reference_lines(pid, {1: "# prompts"})
    db.save_frame(stray_pid, "frame_stray_analyzer_1", "frame_stray_analyzer_1.png", 1, 5, 1)
    (frames_dir / "frame_stray_analyzer_1.png").write_bytes(b"PNG_STRAY")
    (thumbs_dir / "frame_stray_analyzer_1_384x216.webp").write_bytes(b"WEBP_STRAY")
    db.upsert_session_row("sess_test_prompts", "Session 2", pid, "pixel_8", "", "2026-12-24T01:00:00", "2026-12-24T01:10:00")

    # Seed map PNGs, map thumbnails, map snapshots, timelines, bundles, exports, sandbox, manifest, trace, recapture queue
    for pg in range(1, 6):
        (frames_dir / f"p0_map_prompts_map_md_pg{pg}.png").write_bytes(b"MAP_PNG")
        (thumbs_dir / f"p0_map_prompts_map_md_pg{pg}_320x256.webp").write_bytes(b"MAP_WEBP")
    (frames_dir / "p0_map_analyzer_12_23_05_map_md_pg1.png").write_bytes(b"MAP_FOLDER_PNG")
    (frames_dir / "bundle_folder_manifest.png").write_bytes(b"MANIFEST_PNG")
    (bmaps_dir / "bundle_prompts_map.json").write_text('{"bundle_id": "bundle_prompts"}', encoding="utf-8")
    (bmaps_dir / "bundle_analyzer_12_23_05_map.json").write_text('{"bundle_id": "bundle_analyzer_12_23_05"}', encoding="utf-8")
    (timelines_dir / "bundle_prompts.json").write_text("{}", encoding="utf-8")
    (bundles_dir / "bundle_prompts").mkdir(parents=True, exist_ok=True)
    (bundles_dir / "bundle_prompts" / "prompts.md").write_text("md", encoding="utf-8")
    (exports_dir / "prompts.md").write_text("exported", encoding="utf-8")
    (sandbox_dir / pid).mkdir(parents=True, exist_ok=True)
    (sandbox_dir / pid / "a.md").write_text("hi", encoding="utf-8")
    trace_payload = json.dumps({"project_id": pid, "project_name": "prompts", "bundle_metadata_driver": {"bundle_id": "bundle_prompts", "folder_name": "Analyzer_12-23-05"}})
    (data_dir / "project_diagnostics_trace.json").write_text(trace_payload, encoding="utf-8")
    (tmp_path / "mirror_trace.json").write_text(trace_payload, encoding="utf-8")
    (data_dir / "recapture_queue.json").write_text(json.dumps([{"project_id": pid, "line": 10}, {"project_id": keep_pid, "line": 5}]), encoding="utf-8")

    # Run DELETE /api/projects/{pid}
    with (
        patch.object(dh, "stop_background_processes_for_project_deletion", AsyncMock(return_value={"stopped_any": False, "stopped_global": False})),
        patch.object(state.ws_manager, "broadcast", AsyncMock(return_value=None)),
    ):
        del_res = asyncio.run(proj_router.delete_project(pid))

    assert del_res["status"] == "success"

    # Verify ALL SQLite tables are 100% cleared of both `prompts` AND `Analyzer_12-23-05`
    with db.get_connection() as conn:
        for tbl in ("frames", "document_lines", "vfs_files", "project_telemetry", "project_reference_lines"):
            assert conn.execute(f"SELECT COUNT(*) FROM {tbl} WHERE project_id IN (?, ?);", (pid, stray_pid)).fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM projects WHERE id IN (?, ?);", (pid, stray_pid)).fetchone()[0] == 0
        sess_row = conn.execute("SELECT active_project_id FROM sessions WHERE id = 'sess_test_prompts';").fetchone()
        assert sess_row["active_project_id"] == ""
        # Unrelated project MUST remain intact!
        assert conn.execute("SELECT COUNT(*) FROM projects WHERE id = ?;", (keep_pid,)).fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM frames WHERE project_id = ?;", (keep_pid,)).fetchone()[0] == 1

    # Verify ALL disk image captures, thumbnails (>60!), maps, exports, sandboxes, and trace files are cleared
    assert list(frames_dir.glob("frame_*_20261224_010500_*.png")) == []
    assert list(thumbs_dir.glob("frame_*_20261224_010500_*")) == []
    assert not (frames_dir / "frame_stray_analyzer_1.png").exists()
    assert not (thumbs_dir / "frame_stray_analyzer_1_384x216.webp").exists()
    assert list(frames_dir.glob("p0_map_prompts*")) == []
    assert list(thumbs_dir.glob("p0_map_prompts*")) == []
    assert not (frames_dir / "p0_map_analyzer_12_23_05_map_md_pg1.png").exists()
    assert not (frames_dir / "bundle_folder_manifest.png").exists()
    assert not (bmaps_dir / "bundle_prompts_map.json").exists()
    assert not (bmaps_dir / "bundle_analyzer_12_23_05_map.json").exists()
    assert not (timelines_dir / "bundle_prompts.json").exists()
    assert not (bundles_dir / "bundle_prompts").exists()
    assert not (exports_dir / "prompts.md").exists()
    assert not (sandbox_dir / pid).exists()
    assert "bundle_prompts" not in (data_dir / "project_diagnostics_trace.json").read_text(encoding="utf-8")
    assert "bundle_prompts" not in (tmp_path / "mirror_trace.json").read_text(encoding="utf-8")
    rq_after = json.loads((data_dir / "recapture_queue.json").read_text(encoding="utf-8"))
    assert [r["project_id"] for r in rq_after] == [keep_pid]
    # Unrelated project files MUST survive!
    assert keep_frame_png.exists()
    assert keep_thumb.exists()


def test_part_metadata_scan_fails_closed_when_map_audit_below_100_pct_or_has_gaps(tmp_path, monkeypatch):
    """
    `PartMetadataScanNode` MUST return `status="error"` and `map_integrity_passed=False`
    whenever `_map.md` has ANY audit discrepancy (<100% / <8/8 checks) OR any capture line gap,
    even if parts partially parsed — preventing G1 from ever signaling COMPLETE on a bad map!
    """
    import json
    from dag_nodes.base import DagBlackboard
    from dag_nodes.part_metadata_scan_node import PartMetadataScanNode

    test_db = tmp_path / "map_gate_audit.db"
    monkeypatch.setattr(db, "DB_PATH", test_db)
    db.init_db()

    # Valid JSON structure, EXCEPT totalChars (99999) != partTotalChars (58789) -> 7/8 = 87.5% audit!
    bad_checksum_schema = {
        "schemaVersion": "1.0",
        "projectName": "prompts",
        "generatedBy": "Analyzer (Platform Scan)",
        "generatedAt": "2026-12-23T23:27:13.624Z",
        "totalParts": 1,
        "totalProjectFiles": 1,
        "totalSize": "1.0 KB",
        "totalSizeBytes": 100,
        "totalPartFileBytes": 100,
        "totalLines": 10,
        "totalChars": 99999,
        "parts": [
            {
                "fileName": "prompts.md",
                "part": "1 of 1",
                "partIndex": 1,
                "totalParts": 1,
                "filesInPart": 1,
                "partSize": "1.0 KB",
                "partSizeBytes": 100,
                "partFileBytes": 100,
                "partTotalLines": 10,
                "partTotalChars": 50,
                "directoryStructure": [
                    {
                        "path": "prompts",
                        "files": [
                            {
                                "name": "a.md",
                                "startLine": 3,
                                "endLine": 16,
                                "code_scan_index": {"#": 1, "path": "prompts/a.md", "lines": 10, "bytes": 100},
                            }
                        ],
                    }
                ],
            }
        ],
    }
    bad_md = (
        "# prompts (Bundle Map)\n\n"
        "<!-- CODESCAN_MAP_START -->\n"
        "```json\n"
        + json.dumps(bad_checksum_schema, indent=2)
        + "\n```\n"
        "<!-- CODESCAN_MAP_END -->\n"
    )
    node = PartMetadataScanNode()
    with patch.object(state.ws_manager, "broadcast", AsyncMock(return_value=None)):
        res = asyncio.run(
            node.execute_core(
                DagBlackboard(
                    active_serial="mock:1234",
                    payload={
                        "bundle_name": "prompts",
                        "bundle_id": "bundle_prompts",
                        "map_file_name": "prompts_map.md",
                        "map_markdown": bad_md,
                        "force_run": True,
                    },
                )
            )
        )

    assert res.status == "error"
    assert res.data["map_integrity_passed"] is False
    assert res.data["audit"]["passed"] is False
    assert res.data["audit"]["checks_passed"] < res.data["audit"]["checks_total"]
    assert state.dag_state["nodes"]["part_metadata_scan"]["status"] == "error"
    assert "blocking G2/G3" in (res.error or "")


def test_g2_and_g3_hard_blocked_when_bundle_map_failed_or_audit_below_100_pct(tmp_path, monkeypatch):
    """
    When `bundle_prompts_map.json` has `AUDIT 25% (2/8)` (or `gap_count > 0` / failed G1),
    G2 (`execute_dag_group_initialize`), G3 (`execute_dag_group_capture_alignment`), AND
    `run_decoupled_continuous_part_worker` MUST ALL refuse to run with `blocked_by_map_gate=True`.
    Once the `_map.md` snapshot achieves 100% (8/8 checks, 0 gaps, CODESCAN_MAP_END),
    the gate clears cleanly!
    """
    import json

    data_dir = tmp_path / "data"
    bmaps_dir = data_dir / "bundle_maps"
    bmaps_dir.mkdir(parents=True, exist_ok=True)
    test_db = data_dir / "gate_block_test.db"
    monkeypatch.setattr(db, "DB_PATH", test_db)
    db.init_db()

    proj = db.create_project(
        name="prompts",
        bundle_id="bundle_prompts",
        bundle_name="prompts",
        part_number=1,
        total_parts=1,
        part_file_name="prompts.md",
    )
    pid = proj["id"]
    snap_path = bmaps_dir / "bundle_prompts_map.json"

    # 1. Bad 25% (2/8) audit snapshot (matching user screenshot!)
    snap_path.write_text(
        json.dumps({
            "bundle_id": "bundle_prompts",
            "bundle_name": "prompts",
            "map_file_name": "prompts_map.md",
            "parse_mode": "ocr_repaired_json",
            "gap_count": 0,
            "missing_lines_count": 0,
            "pre_ocr_gate_passed": True,
            "stop_gate_triggered": True,
            "total_parts": 1,
            "parts": [],
            "audit": {
                "passed": False,
                "integrity_pct": 25.0,
                "checks_passed": 2,
                "checks_total": 8,
                "coverage_pct": 100.0,
                "gap_count": 0,
                "missing_lines_count": 0,
                "discrepancies": ["Parts Completeness: Parsed 0 parts vs declared totalParts=1"],
                "checks": [{"id": "parts_completeness", "passed": False}],
            },
        }),
        encoding="utf-8",
    )
    # Reset live G1 node so disk snapshot gate itself is exercised cleanly
    state.dag_state.setdefault("nodes", {})["part_metadata_scan"] = {"status": "idle"}

    with (
        patch.object(dh, "get_active_adb_serial", AsyncMock(return_value="mock:1234")),
        patch.object(dh, "emit_dag_telemetry_event", AsyncMock(return_value=None)),
        patch.object(state.ws_manager, "broadcast", AsyncMock(return_value=None)),
    ):
        g2_res = asyncio.run(dh.execute_dag_group_initialize(serial="mock:1234", project_id=pid))
        g3_res = asyncio.run(dh.execute_dag_group_capture_alignment(serial="mock:1234", project_id=pid))
        worker_res = asyncio.run(dh.run_decoupled_continuous_part_worker(serial="mock:1234", project_id=pid))

    for r in (g2_res, g3_res, worker_res):
        assert r["status"] == "error"
        assert r["blocked_by_map_gate"] is True
        assert r["map_integrity_passed"] is False
        assert "25.0%" in r["error"] or "2/8" in r["error"]
    assert state.capture_loop_running is False

    # 2. Replace with 100% (8/8) passing map snapshot -> gate MUST clear!
    snap_path.write_text(
        json.dumps({
            "bundle_id": "bundle_prompts",
            "bundle_name": "prompts",
            "map_file_name": "prompts_map.md",
            "parse_mode": "ocr_repaired_json",
            "gap_count": 0,
            "missing_lines_count": 0,
            "pre_ocr_gate_passed": True,
            "stop_gate_triggered": True,
            "total_parts": 1,
            "parts": [{"part_number": 1, "file_name": "prompts.md"}],
            "audit": {
                "passed": True,
                "integrity_pct": 100.0,
                "checks_passed": 8,
                "checks_total": 8,
                "coverage_pct": 100.0,
                "gap_count": 0,
                "missing_lines_count": 0,
                "discrepancies": [],
                "checks": [{"id": "parts_completeness", "passed": True}],
            },
        }),
        encoding="utf-8",
    )
    cleared = asyncio.run(
        dh._check_g1_map_integrity_gate_before_downstream(
            project_id=pid,
            target_group="initialize",
            serial="mock:1234",
        )
    )
    assert cleared is None





