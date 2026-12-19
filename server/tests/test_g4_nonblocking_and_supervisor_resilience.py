"""
Regression tests for preventing FastAPI 503 event-loop freezes, 2.8 GB RAM spikes,
Vision-AI deadlocks, duplicate G4 reconciliation passes, and stale supervisor status:

  1. `DocumentAssembleNode.execute_core` runs CODESCAN verification & source-image
     reconciliation off the FastAPI asyncio event loop (`asyncio.to_thread`) so `/api/health`
     and concurrent async tasks stay responsive at all times.
  2. `_load_or_scan_frame_geometry` enforces an LRU cap (`MAX_CACHED_FRAME_IMAGES = 16`)
     on live decoded BGR numpy arrays while retaining lightweight row geometry metadata.
  3. `reconcile_part_attributes_from_source_images` honors `max_wall_seconds` and
     `_vision_retranscribe_suspect_line_from_crop` caches Ollama reachability (single probe)
     and enforces `max_vision_calls` so network stalls never hang bundle reproduction.
  4. `run_decoupled_part_ocr_reproduction_group` reuses already-persisted 0-gap SQLite OCR
     lines on resume, runs reconciliation ONCE (never twice back-to-back), and always
     exports the reproduced part `.md` file to disk.
  5. `scripts/run_fastapi_server.py` continuous health monitor marks hung children
     `unresponsive` and recycles them instead of leaving stale `status="healthy"` on disk.
"""

from __future__ import annotations

import asyncio
import copy
import importlib.util
import sys
import threading
import time
import urllib.error
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import cv2
import numpy as np
import pytest

SERVER_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = SERVER_DIR.parent
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

import db
from dag_nodes.base import DagBlackboard
from dag_nodes.document_assemble_node import DocumentAssembleNode
from services import attribute_reconciliation_service as ars
from services import part_decoupled_capture_service as pdcs
from services import state


@pytest.fixture
def isolated_env(tmp_path):
    orig_db_path = db.DB_PATH
    orig_frames_dir = state.FRAMES_DIR
    orig_diag_file = state.DIAGNOSTICS_TRACE_FILE
    orig_captured = copy.deepcopy(state.captured_frames)
    orig_doc = copy.deepcopy(state.document_lines)
    orig_dag = copy.deepcopy(state.dag_state)
    orig_orch = copy.deepcopy(state.orchestration_state)
    orig_tel = copy.deepcopy(state.latest_telemetry)
    orig_mp = copy.deepcopy(state.multipart_bundle_state)
    orig_diag = copy.deepcopy(state.project_diagnostics_trace)
    orig_loop = state.capture_loop_running

    db.close_all_connections()
    db.DB_PATH = tmp_path / "test_g4_resilience.db"
    frames_dir = tmp_path / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    state.FRAMES_DIR = frames_dir
    state.DIAGNOSTICS_TRACE_FILE = tmp_path / "project_diagnostics_trace.json"

    db.init_db()
    state.captured_frames.clear()
    state.document_lines.clear()
    state.multipart_bundle_state.clear()
    state.project_diagnostics_trace["project_id"] = None
    state.project_diagnostics_trace["part_metadata_driver"] = {}
    state.project_diagnostics_trace["bundle_metadata_driver"] = {}
    state.capture_loop_running = True
    state.refresh_dag_state_from_catalog()

    try:
        yield tmp_path
    finally:
        db.close_all_connections()
        db.DB_PATH = orig_db_path
        state.FRAMES_DIR = orig_frames_dir
        state.DIAGNOSTICS_TRACE_FILE = orig_diag_file
        state.captured_frames.clear()
        state.captured_frames.update(orig_captured)
        state.document_lines.clear()
        state.document_lines.update(orig_doc)
        state.dag_state.clear()
        state.dag_state.update(orig_dag)
        state.orchestration_state.clear()
        state.orchestration_state.update(orig_orch)
        state.latest_telemetry.clear()
        state.latest_telemetry.update(orig_tel)
        state.multipart_bundle_state.clear()
        state.multipart_bundle_state.update(orig_mp)
        state.project_diagnostics_trace.clear()
        state.project_diagnostics_trace.update(orig_diag)
        state.capture_loop_running = orig_loop


def _write_tiny_png(path: Path, seed: int = 1) -> None:
    img = np.full((120, 200, 3), 31, dtype=np.uint8)
    cv2.putText(img, f"line_{seed}", (20, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)
    ok, buf = cv2.imencode(".png", img)
    assert ok
    path.write_bytes(buf.tobytes())


def test_document_assemble_runs_off_event_loop_keeping_health_responsive(isolated_env):
    """
    Running `DocumentAssembleNode.execute_core` while heavy synchronous reconciliation
    executes must NEVER block the asyncio event loop (concurrent heartbeat ticks freely!).
    """
    proj = db.create_project("NonBlockingPart", target_total_lines=7)
    pid = proj["id"]
    db.activate_project(pid)
    code_body = "export const x = 1;"
    lines = [
        (1, "### 1. `src/a.ts`"),
        (2, f'<!-- CODESCAN_FILE_START path="src/a.ts" type=".ts" size="{len(code_body)}" lines="1" chars="{len(code_body)}" startLine="2" endLine="6" -->'),
        (3, "```ts"),
        (4, code_body),
        (5, "```"),
        (6, "<!-- CODESCAN_FILE_END -->"),
        (7, ""),
    ]
    for ln, txt in lines:
        state.document_lines[ln] = state.MasterLine(txt, line_number=ln, gutter_number=ln, status="verified")

    def slow_reconcile(*args, **kwargs):
        time.sleep(0.35)
        return {"rescanned_lines": 0, "repairs": []}

    async def _run():
        ticks = 0
        stop_ticks = False

        async def _health_ticker():
            nonlocal ticks
            while not stop_ticks:
                ticks += 1
                await asyncio.sleep(0.025)

        da = DocumentAssembleNode()
        bb = DagBlackboard(project_id=pid, top_line=1, bottom_line=7, total_lines=7, config={"auto_save_markdown": False})
        ticker_task = asyncio.create_task(_health_ticker())
        try:
            with patch(
                "dag_nodes.markdown_tag_parser_node.auto_rescan_mismatched_files_with_steering_guide",
                side_effect=slow_reconcile,
            ):
                res = await da.execute_core(bb)
        finally:
            stop_ticks = True
            await ticker_task
        return res, ticks

    res, ticks = asyncio.run(_run())
    assert res.status == "success"
    # If execute_core blocked the event loop for 0.35s, ticks would be <= 2; offloaded in to_thread yields >= 6 ticks!
    assert ticks >= 6, f"Expected responsive event loop (>= 6 ticks during 0.35s work), got {ticks}"


def test_reconciliation_lru_cache_caps_decoded_images_and_releases_memory(isolated_env):
    """
    `_load_or_scan_frame_geometry` must bound live decoded BGR numpy arrays to
    `MAX_CACHED_FRAME_IMAGES` (16) while preserving scanned row metadata across reloads.
    """
    cache = {}
    scan_calls = {"n": 0}

    def fake_scan(img_p):
        scan_calls["n"] += 1
        return {
            "lines": [{"line_number": scan_calls["n"], "text": "const a = 1;", "y_top": 20, "y_bottom": 45, "confidence": 0.99}],
            "bounding_boxes": {},
        }

    paths = []
    for i in range(24):
        p = isolated_env / "frames" / f"frame_{i:03d}.png"
        _write_tiny_png(p, seed=i)
        paths.append(p)

    with patch("ocr_engine.worker_scan_image", side_effect=fake_scan):
        for p in paths:
            rec = ars._load_or_scan_frame_geometry(p, {}, cache)
            assert rec["img"] is not None
            live_imgs = sum(1 for v in cache.values() if v.get("img") is not None)
            assert live_imgs <= ars.MAX_CACHED_FRAME_IMAGES

        assert scan_calls["n"] == 24
        # Re-accessing the first (evicted) frame reloads `img` via cv2.imread WITHOUT re-running worker_scan_image!
        first_rec = ars._load_or_scan_frame_geometry(paths[0], {}, cache)
        assert first_rec["img"] is not None
        assert scan_calls["n"] == 24
        assert 1 in first_rec["lines_by_ln"]


def test_reconciliation_wall_clock_budget_and_vision_circuit_breaker(isolated_env):
    """
    Verifies both:
      - `max_wall_seconds` halts reconciliation cleanly and returns `budget_exhausted=True`
      - `_vision_retranscribe_suspect_line_from_crop` probes Ollama at most ONCE and respects `remaining_calls`.
    """
    code_ok = "export const v = 42;"
    code_bad = "export const v = 4;"
    proj = db.create_project("BudgetPart", target_total_lines=7)
    pid = proj["id"]
    db.update_project_codescan_index(
        pid,
        [{
            "file_number": 1, "path": "src/v.ts", "normalized_path": "src/v.ts", "short_name": "v.ts",
            "type": ".ts", "size": len(code_ok), "lines": 1, "chars": len(code_ok),
            "start_line": 2, "end_line": 6, "verification_status": "pending",
        }],
        merge=False,
    )
    db.activate_project(pid)
    for ln, txt in [
        (1, "### 1. `src/v.ts`"),
        (2, f'<!-- CODESCAN_FILE_START path="src/v.ts" type=".ts" size="{len(code_ok)}" lines="1" chars="{len(code_ok)}" startLine="2" endLine="6" -->'),
        (3, "```ts"),
        (4, code_bad),
        (5, "```"),
        (6, "<!-- CODESCAN_FILE_END -->"),
        (7, ""),
    ]:
        state.document_lines[ln] = state.MasterLine(txt, line_number=ln, gutter_number=ln, status="verified")

    def slow_reader(ln, cur_txt, fa, it):
        time.sleep(0.12)
        return [{"text": cur_txt, "method": "tight_rapidocr", "frame_id": "f1", "visual_error": 1, "consensus_votes": 1}]

    t0 = time.perf_counter()
    rep = ars.reconcile_part_attributes_from_source_images(
        project_id=pid,
        max_iterations=5,
        use_vision_ai=False,
        max_wall_seconds=0.15,
        custom_line_reocr_fn=slow_reader,
    )
    elapsed = time.perf_counter() - t0
    assert rep["budget_exhausted"] is True
    assert rep["status"] == "partial"
    assert elapsed < 2.5

    # Vision AI single-probe cache + remaining_calls circuit breaker check
    crop = np.full((32, 200, 3), 31, dtype=np.uint8)
    vision_budget = {
        "remaining_calls": 2,
        "calls_made": 0,
        "ollama_checked": False,
        "ollama_ok": False,
        "ollama_failures": 0,
        "gemini_failures": 0,
    }
    probe_count = {"n": 0}

    def fail_urlopen(*args, **kwargs):
        probe_count["n"] += 1
        raise urllib.error.URLError("Connection refused")

    with (
        patch("urllib.request.urlopen", side_effect=fail_urlopen),
        patch.object(ars.config, "GEMINI_API_KEY", ""),
    ):
        ars._vision_retranscribe_suspect_line_from_crop(crop, 4, current_text=code_bad, vision_budget=vision_budget)
        ars._vision_retranscribe_suspect_line_from_crop(crop, 4, current_text=code_bad, vision_budget=vision_budget)
        ars._vision_retranscribe_suspect_line_from_crop(crop, 4, current_text=code_bad, vision_budget=vision_budget)

    # Ollama `/api/tags` must have been probed AT MOST ONCE across all 3 calls!
    assert probe_count["n"] == 1
    assert vision_budget["ollama_checked"] is True
    assert vision_budget["ollama_ok"] is False


def test_g4_reuses_persisted_zero_gap_ocr_and_runs_reconciliation_only_once(isolated_env):
    """
    When SQLite `document_lines` already covers `1..target_total_lines` (e.g. resuming
    `DIXUI_impact_part1` after restart), G4 must:
      - Reuse persisted OCR lines without re-running `sequential_rescan_all_frames_task`
      - Run `reconcile_part_attributes_from_source_images` ONCE (not twice back-to-back!)
      - Export the reproduced `.md` file to disk even when a file still has residual deltas.
    """
    code_ok = "export const answer = 42;"
    code_bad = "export const answer = 4;"
    proj = db.create_project("ResumePart1", target_total_lines=7)
    pid = proj["id"]
    db.update_project_codescan_index(
        pid,
        [{
            "file_number": 1, "path": "src/ans.ts", "normalized_path": "src/ans.ts", "short_name": "ans.ts",
            "type": ".ts", "size": len(code_ok), "lines": 1, "chars": len(code_ok),
            "start_line": 2, "end_line": 6, "verification_status": "pending",
        }],
        merge=False,
    )
    db.activate_project(pid)
    fid = "frame_00001_00007_resume"
    _write_tiny_png(state.FRAMES_DIR / f"{fid}.png", seed=9)
    db.save_frame(
        project_id=pid, frame_id=fid, filename=f"{fid}.png",
        top_line=1, bottom_line=7, page_index=1, file_size=2048, status="captured",
    )
    state.captured_frames[fid] = {"frame_id": fid, "project_id": pid, "filename": f"{fid}.png", "top_line": 1, "bottom_line": 7}
    for ln, txt in [
        (1, "### 1. `src/ans.ts`"),
        (2, f'<!-- CODESCAN_FILE_START path="src/ans.ts" type=".ts" size="{len(code_ok)}" lines="1" chars="{len(code_ok)}" startLine="2" endLine="6" -->'),
        (3, "```ts"),
        (4, code_bad),
        (5, "```"),
        (6, "<!-- CODESCAN_FILE_END -->"),
        (7, ""),
    ]:
        state.document_lines[ln] = state.MasterLine(txt, line_number=ln, gutter_number=ln, frame_id=fid, status="verified")

    seq_ocr_mock = AsyncMock(side_effect=AssertionError("Should NOT re-run full sequential OCR when 0-gap lines exist!"))
    reconcile_calls = {"n": 0}

    def fake_reconcile(*args, **kwargs):
        reconcile_calls["n"] += 1
        return {"status": "partial", "total_lines_updated": 0, "exact_100pct_match": False}

    export_mock = MagicMock(return_value={"file_name": "ResumePart1.md", "export_path": str(isolated_env / "ResumePart1.md")})

    with (
        patch("services.ocr_service.sequential_rescan_all_frames_task", new=seq_ocr_mock),
        patch("services.attribute_reconciliation_service.reconcile_part_attributes_from_source_images", side_effect=fake_reconcile),
        patch.object(state, "export_project_markdown_to_disk", new=export_mock),
    ):
        g4_res = asyncio.run(pdcs.run_decoupled_part_ocr_reproduction_group(project_id=pid))

    assert g4_res["status"] == "success"
    assert seq_ocr_mock.await_count == 0
    assert g4_res["ocr_result"].get("reused_persisted_ocr") is True
    assert reconcile_calls["n"] == 1
    assert export_mock.call_count >= 1


def test_fastapi_supervisor_detects_and_recycles_hung_child(tmp_path, monkeypatch):
    """
    Verifies `scripts/run_fastapi_server.py`'s continuous health watchdog detects when a
    previously healthy FastAPI child freezes (consecutive `/api/health` failures), updates
    state to `unresponsive`, and invokes `force_kill_child_tree` to trigger clean restart.
    """
    spec = importlib.util.spec_from_file_location("run_fastapi_server_mod", REPO_ROOT / "scripts" / "run_fastapi_server.py")
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)

    monkeypatch.setenv("SMALL_FLING_SUPERVISOR_HEALTH_INTERVAL_S", "1.0")
    monkeypatch.setenv("SMALL_FLING_SUPERVISOR_HEALTH_TIMEOUT_S", "1.0")
    monkeypatch.setenv("SMALL_FLING_SUPERVISOR_HANG_THRESHOLD_PROBES", "2")

    states_written = []
    killed_pids = []
    probe_calls = {"n": 0}

    class _OkResp:
        status = 200
        def __enter__(self): return self
        def __exit__(self, *a): return False

    class _FakeOpener:
        def open(self, url, timeout=1.5):
            probe_calls["n"] += 1
            if probe_calls["n"] == 1:
                return _OkResp()
            raise urllib.error.URLError("timed out")

    stop_ev = threading.Event()
    with (
        patch.object(mod.urllib.request, "build_opener", return_value=_FakeOpener()),
        patch.object(mod, "write_state", side_effect=lambda payload, port=8000: states_written.append(dict(payload))),
        patch.object(mod, "append_log", return_value=None),
        patch.object(mod, "force_kill_child_tree", side_effect=lambda pid: killed_pids.append(pid)),
    ):
        mod._probe_health_async(8000, 99999, stop_ev, 1, enable_hang_watchdog=True)

    statuses = [s["status"] for s in states_written]
    assert "healthy" in statuses
    assert statuses[-1] == "unresponsive"
    assert killed_pids == [99999]
