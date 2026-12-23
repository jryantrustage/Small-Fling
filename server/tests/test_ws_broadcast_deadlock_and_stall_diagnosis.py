"""
Regression tests for:
1. WebSocketManager.broadcast() per-client timeout, concurrent fanout, and transport abort
   on wedged/stalled sockets (Windows ProactorEventLoop / Uvicorn WebSocketsSansIOProtocol).
2. Slimming oversized `dag_updated` WebSocket payloads without mutating `state.dag_state`.
3. `run_single_dag_node()` cleaning up `status`, `is_active`, `current_active_node`, and
   `last_cancelled_node` if cancelled during its startup `dag_updated` broadcast.
4. `stop_dag_loop()` clearing orphaned active node state.
5. `state.get_loop_diagnosis()` detecting a stalled running loop (`status == "STALLED"`)
   without false-triggering right after a fresh resume.
"""

import asyncio
import json
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

SERVER_DIR = Path(__file__).resolve().parent.parent
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

from services import state  # noqa: E402
from routers import orchestration as orch  # noqa: E402


def test_ws_manager_broadcast_evicts_and_aborts_hung_client_without_blocking_others():
    async def _run():
        mgr = state.WebSocketManager(send_timeout_s=0.12)

        abort_mock = MagicMock()
        fake_proto = SimpleNamespace(transport=SimpleNamespace(abort=abort_mock))

        class _HungWebSocket:
            def __init__(self):
                self._send = self._asgi_send

            def _asgi_send(self):
                pass

            async def send_text(self, payload: str):
                await asyncio.Event().wait()

        # Bind _send.__self__ to fake_proto so _abort_ws_transport locates fake_proto.transport.abort
        hung_ws = _HungWebSocket()
        hung_ws._send = MagicMock()
        hung_ws._send.__self__ = fake_proto

        healthy_received = []
        healthy_ws = MagicMock()
        healthy_ws.send_text = AsyncMock(side_effect=lambda txt: healthy_received.append(txt))

        mgr.active.extend([hung_ws, healthy_ws])

        t0 = time.perf_counter()
        await mgr.broadcast({"type": "dag_updated", "ok": True})
        elapsed = time.perf_counter() - t0

        assert elapsed < 1.0, f"broadcast hung for {elapsed:.2f}s instead of timing out promptly"
        assert len(healthy_received) == 1
        assert json.loads(healthy_received[0]) == {"type": "dag_updated", "ok": True}
        assert hung_ws not in mgr.active
        assert healthy_ws in mgr.active
        assert mgr.evicted_stalled_count == 1
        abort_mock.assert_called_once()

        # Subsequent broadcasts must return immediately without touching the evicted socket
        t1 = time.perf_counter()
        await mgr.broadcast({"type": "dag_telemetry_event", "seq": 2})
        assert (time.perf_counter() - t1) < 0.25
        assert len(healthy_received) == 2

    asyncio.run(_run())


def test_ws_manager_broadcast_slims_bloated_dag_payload_without_mutating_state():
    async def _run():
        mgr = state.WebSocketManager(send_timeout_s=1.0)
        sent = []
        ws = MagicMock()
        ws.send_text = AsyncMock(side_effect=lambda txt: sent.append(txt))
        mgr.active.append(ws)

        huge_blob = [{"path": f"src/file_{i}.ts", "size": 1000 + i, "padding": "x" * 200} for i in range(400)]
        dag_orig = {
            "current_active_node": "frame_ocr",
            "current_active_group": "position_navigation",
            "headless_mode": False,
            "catalog_meta": {"groups_order": ["a", "b"], "blob": "y" * 5000},
            "groups": {
                "markdown_file_change": {
                    "status": "completed",
                    "p0_parts_summary": [{"part_number": 5, "total_parts": 8}],
                    "bundle_map_summary": {"bundle_id": "bundle_test"},
                    "config_descriptors": [{"key": f"k{i}", "desc": "d" * 200} for i in range(40)],
                }
            },
            "nodes": {
                "markdown_file_change": {
                    "status": "completed",
                    "predetermined_parts": huge_blob,
                    "config_descriptors": [{"key": "a"}],
                },
                "document_assemble": {
                    "status": "completed",
                    "codescan_verification": huge_blob,
                    "hierarchical_progress": {"items": huge_blob},
                    "codescan_index": huge_blob,
                    "ocr_steering_guide": {"hint": "z" * 4000},
                },
                "part_codescan_index": {
                    "status": "completed",
                    "parts_index_summary": [{"part_number": 5, "codescan_index_count": 85}],
                },
                "frame_ocr": {
                    "status": "active",
                    "is_active": True,
                    "top_line": 8225,
                    "bottom_line": 8246,
                    "lines": huge_blob[:50],
                    "bounding_boxes": {"1": [0, 0, 100, 20]},
                    "line_position_verification": {"details": huge_blob[:50]},
                    "extracted_text": "line\n" * 500,
                    "dag_context": {"node_id": "frame_ocr"},
                    "trace_insights": ["trace-1"],
                },
            },
        }

        full_len = len(state.fast_json_dumps_safe({"type": "dag_updated", "dag": dag_orig}))
        await mgr.broadcast({"type": "dag_updated", "dag": dag_orig, "node_id": "frame_ocr"})

        assert len(sent) == 1
        slim_len = len(sent[0])
        assert slim_len < full_len * 0.1, f"Expected >90% reduction, got {slim_len} vs {full_len}"

        parsed = json.loads(sent[0])
        dag_sent = parsed["dag"]
        assert "catalog_meta" not in dag_sent
        assert dag_sent["current_active_node"] == "frame_ocr"
        assert dag_sent["headless_mode"] is False
        assert dag_sent["groups"]["markdown_file_change"]["p0_parts_summary"] == [{"part_number": 5, "total_parts": 8}]
        assert dag_sent["groups"]["markdown_file_change"]["bundle_map_summary"] == {"bundle_id": "bundle_test"}
        assert "config_descriptors" not in dag_sent["groups"]["markdown_file_change"]
        assert "predetermined_parts" not in dag_sent["nodes"]["markdown_file_change"]
        assert "codescan_verification" not in dag_sent["nodes"]["document_assemble"]
        assert "hierarchical_progress" not in dag_sent["nodes"]["document_assemble"]
        assert "codescan_index" not in dag_sent["nodes"]["document_assemble"]
        assert dag_sent["nodes"]["part_codescan_index"]["parts_index_summary"] == [{"part_number": 5, "codescan_index_count": 85}]
        assert dag_sent["nodes"]["frame_ocr"]["status"] == "active"
        assert dag_sent["nodes"]["frame_ocr"]["is_active"] is True
        assert dag_sent["nodes"]["frame_ocr"]["dag_context"] == {"node_id": "frame_ocr"}
        assert dag_sent["nodes"]["frame_ocr"]["trace_insights"] == ["trace-1"]
        assert "lines" not in dag_sent["nodes"]["frame_ocr"]
        assert "extracted_text" not in dag_sent["nodes"]["frame_ocr"]

        # Original state.dag_state structure must NOT be mutated
        assert len(dag_orig["nodes"]["markdown_file_change"]["predetermined_parts"]) == 400
        assert "codescan_verification" in dag_orig["nodes"]["document_assemble"]
        assert "catalog_meta" in dag_orig

    asyncio.run(_run())


def test_run_single_dag_node_cleans_up_active_state_when_cancelled_during_startup_broadcast():
    async def _run():
        entered_broadcast = asyncio.Event()
        orig_node = dict(state.dag_state["nodes"].get("frame_ocr", {}))
        orig_active = state.dag_state.get("current_active_node")
        orig_last_cancelled = state.dag_state.get("last_cancelled_node")
        orig_task = orch._current_running_node_task
        orig_id = orch._current_running_node_id

        async def _blocking_broadcast(msg):
            if msg.get("running_node") == "frame_ocr":
                entered_broadcast.set()
                await asyncio.Event().wait()

        try:
            state.dag_state["current_active_node"] = None
            state.dag_state["last_cancelled_node"] = None
            orch._current_running_node_task = None
            orch._current_running_node_id = None

            with patch.object(state.ws_manager, "broadcast", side_effect=_blocking_broadcast), \
                 patch.object(orch, "resolve_and_enforce_dag_device_environment", new=AsyncMock(return_value={"status": "ok"})):
                task = asyncio.create_task(
                    orch.run_single_dag_node("frame_ocr", {"serial": "mock:9999", "fast_loop": True})
                )
                await asyncio.wait_for(entered_broadcast.wait(), timeout=2.0)
                assert state.dag_state["current_active_node"] == "frame_ocr"
                assert state.dag_state["nodes"]["frame_ocr"]["is_active"] is True

                task.cancel()
                with pytest.raises(asyncio.CancelledError):
                    await task

                node_after = state.dag_state["nodes"]["frame_ocr"]
                assert node_after["status"] == "aborted"
                assert node_after["is_active"] is False
                assert state.dag_state["current_active_node"] is None
                assert state.dag_state["last_cancelled_node"] == "frame_ocr"
                assert orch._current_running_node_task is None
                assert orch._current_running_node_id is None
        finally:
            state.dag_state["nodes"]["frame_ocr"] = orig_node
            state.dag_state["current_active_node"] = orig_active
            state.dag_state["last_cancelled_node"] = orig_last_cancelled
            orch._current_running_node_task = orig_task
            orch._current_running_node_id = orig_id

    asyncio.run(_run())


def test_stop_dag_loop_clears_orphaned_active_node():
    async def _run():
        orig_running = state.capture_loop_running
        orig_active = state.dag_state.get("current_active_node")
        orig_node = dict(state.dag_state["nodes"].get("frame_ocr", {}))
        orig_task = orch._current_running_node_task
        orig_id = orch._current_running_node_id
        try:
            state.capture_loop_running = True
            state.dag_state["current_active_node"] = "frame_ocr"
            state.dag_state["nodes"]["frame_ocr"]["status"] = "active"
            state.dag_state["nodes"]["frame_ocr"]["is_active"] = True
            state.dag_state["nodes"]["frame_ocr"]["error"] = None

            with patch.object(state.ws_manager, "broadcast", new=AsyncMock()), \
                 patch.object(state, "record_diagnostics_trace_event", MagicMock()):
                res = await orch.stop_dag_loop()

            assert res["status"] == "stopped"
            assert state.capture_loop_running is False
            assert state.dag_state["current_active_node"] is None
            assert state.dag_state["nodes"]["frame_ocr"]["is_active"] is False
            assert state.dag_state["nodes"]["frame_ocr"]["status"] == "aborted"
        finally:
            state.capture_loop_running = orig_running
            state.dag_state["current_active_node"] = orig_active
            state.dag_state["nodes"]["frame_ocr"] = orig_node
            orch._current_running_node_task = orig_task
            orch._current_running_node_id = orig_id

    asyncio.run(_run())


def test_loop_diagnosis_detects_running_stall_without_false_positive_on_fresh_resume():
    orig_running = state.capture_loop_running
    orig_frames = dict(state.captured_frames)
    orig_doc = dict(state.document_lines)
    orig_trace = dict(state.project_diagnostics_trace)
    orig_orch = dict(state.orchestration_state)
    orig_active = state.dag_state.get("current_active_node")
    orig_headless = dict(state.headless_telemetry_session)

    try:
        stale_ts = (datetime.now() - timedelta(seconds=600)).isoformat()
        fresh_ts = (datetime.now() - timedelta(seconds=15)).isoformat()
        old_start_ms = int((time.time() - 900) * 1000)
        recent_start_ms = int((time.time() - 5) * 1000)

        fake_proj = {
            "id": "proj_stall_test",
            "name": "StallTest",
            "status": "active",
            "target_total_lines": 20000,
        }

        state.capture_loop_running = True
        state.dag_state["current_active_node"] = "frame_ocr"
        state.document_lines.clear()
        state.document_lines[8268] = state.MasterLine("line", line_number=8268)
        state.captured_frames.clear()
        state.captured_frames["f_433"] = {
            "frame_id": "f_433",
            "page_index": 433,
            "top_line": 8247,
            "bottom_line": 8268,
            "created_at": stale_ts,
        }
        state.headless_telemetry_session["is_active"] = False
        state.orchestration_state["active_cycle_progress"] = {
            "current_node": "frame_ocr",
            "completed_nodes": ["frame_acquire", "local_ai_ocr"],
            "last_progress_mono": max(0.0, time.monotonic() - 500.0),
            "cycle_started_mono": max(0.0, time.monotonic() - 510.0),
        }
        state.project_diagnostics_trace.clear()
        state.project_diagnostics_trace.update({
            "project_id": "proj_stall_test",
            "stop_and_restart_log": [
                {"event_type": "LOOP_STARTED", "timestamp_ms": old_start_ms},
            ],
        })

        with patch("db.get_active_project", return_value=fake_proj), \
             patch.object(state, "ensure_diagnostics_trace_backfilled", MagicMock()):
            # Case A: Truly stalled running loop -> STALLED + attention banner enabled
            diag_stalled = state.get_loop_diagnosis()
            assert diag_stalled["loop_running"] is True
            assert diag_stalled["status"] == "STALLED"
            assert diag_stalled["is_stalled"] is True
            assert diag_stalled["stall_seconds"] >= 450.0
            assert diag_stalled["stalled_node"] == "frame_ocr"
            assert diag_stalled["manual_attention_required"] is True
            assert diag_stalled["can_resume"] is True
            assert diag_stalled["root_cause_category"] == "running_loop_stalled"
            assert "frame_ocr" in str(diag_stalled["halt_reason"])

            # Case B: Freshly resumed 5s ago on same old project -> RUNNING (no false positive)
            state.project_diagnostics_trace["stop_and_restart_log"].append(
                {"event_type": "LOOP_STARTED", "timestamp_ms": recent_start_ms}
            )
            diag_resumed = state.get_loop_diagnosis()
            assert diag_resumed["status"] == "RUNNING"
            assert diag_resumed["is_stalled"] is False
            assert diag_resumed["manual_attention_required"] is False

            # Case C: Healthy active capture (frame 15s ago) -> RUNNING
            state.project_diagnostics_trace["stop_and_restart_log"] = [
                {"event_type": "LOOP_STARTED", "timestamp_ms": old_start_ms}
            ]
            state.captured_frames["f_433"]["created_at"] = fresh_ts
            diag_healthy = state.get_loop_diagnosis()
            assert diag_healthy["status"] == "RUNNING"
            assert diag_healthy["is_stalled"] is False
    finally:
        state.capture_loop_running = orig_running
        state.captured_frames.clear()
        state.captured_frames.update(orig_frames)
        state.document_lines.clear()
        state.document_lines.update(orig_doc)
        state.project_diagnostics_trace.clear()
        state.project_diagnostics_trace.update(orig_trace)
        state.orchestration_state.clear()
        state.orchestration_state.update(orig_orch)
        state.dag_state["current_active_node"] = orig_active
        state.headless_telemetry_session.clear()
        state.headless_telemetry_session.update(orig_headless)
