import asyncio
import sys
import threading
import time
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

SERVER_DIR = Path(__file__).resolve().parent
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))


def test_windows_proactor_accept_guard_absorbs_winerror_64_without_closing_socket():
    """
    Regression test for Python 3.14 Windows ProactorEventLoop socket-accept death:
    When IOCP AcceptEx completes with WinError 64 (ERROR_NETNAME_DELETED) after a client
    disconnects in the accept backlog, BaseProactorEventLoop._start_serving MUST NOT call
    sock.close() — it must absorb the transient error and immediately re-arm accept(sock).
    """
    from services.windows_proactor_resilience import (
        get_proactor_guard_stats,
        install_windows_proactor_accept_guard,
        is_transient_accept_oserror,
    )

    err64 = OSError("The specified network name is no longer available")
    err64.winerror = 64  # type: ignore[attr-defined]
    assert is_transient_accept_oserror(err64) is True

    fatal_ebadf = OSError(9, "Bad file descriptor")
    assert is_transient_accept_oserror(fatal_ebadf) is False

    if sys.platform != "win32":
        return

    assert install_windows_proactor_accept_guard() is True

    loop = asyncio.ProactorEventLoop()
    try:
        fake_sock = MagicMock()
        fake_sock.fileno.return_value = 999
        fake_sock.close = MagicMock()

        accept_calls = []

        def fake_accept(sock):
            fut = loop.create_future()
            accept_calls.append(fut)
            return fut

        loop._proactor = MagicMock()
        loop._proactor.accept.side_effect = fake_accept
        loop._accept_futures = {}

        before_cnt = get_proactor_guard_stats()["transient_accept_errors_absorbed"]

        # Start serving with our patched _start_serving
        loop._start_serving(lambda: MagicMock(), fake_sock)
        loop.run_until_complete(asyncio.sleep(0))
        assert len(accept_calls) == 1

        # Simulate Windows IOCP WinError 64 on the first AcceptEx future
        accept_calls[0].set_exception(err64)
        loop.run_until_complete(asyncio.sleep(0))

        # Listening socket MUST remain open and AcceptEx MUST be re-armed!
        fake_sock.close.assert_not_called()
        assert len(accept_calls) == 2
        assert get_proactor_guard_stats()["transient_accept_errors_absorbed"] >= before_cnt + 1
    finally:
        loop.close()


def test_session_manager_list_sessions_does_not_block_get_session(monkeypatch):
    """
    Regression test for 5.2s event-loop stall:
    `session_manager.list_sessions()` MUST NOT hold `session_manager._lock` while calling
    `ctx.to_summary_dict()`, so `get_session()` and `get_current_session()` on the FastAPI
    event loop complete in < 20ms even while a worker thread is summarizing sessions.
    """
    from services.session_manager import DEFAULT_SESSION_ID, SessionManager

    mgr = SessionManager()
    ctx = mgr.get_or_create_session(DEFAULT_SESSION_ID, touch=False)

    entered_summary = threading.Event()
    release_summary = threading.Event()
    orig_to_summary = ctx.to_summary_dict

    def slow_summary(current_session_id=None):
        entered_summary.set()
        release_summary.wait(timeout=2.0)
        return {
            "session_id": ctx.session_id,
            "name": ctx.name,
            "is_default": True,
            "is_current": True,
            "created_at": ctx.created_at,
            "capture_loop_running": bool(ctx.capture_loop_running),
            "p0_running": False,
            "auto_pipeline_running": False,
            "is_any_dag_running": False,
            "active_project_id": ctx.active_project_id,
            "projects_summary": [],
        }

    monkeypatch.setattr(ctx, "to_summary_dict", slow_summary)

    list_result = []

    def worker():
        list_result.append(mgr.list_sessions(bypass_cache=True))

    t = threading.Thread(target=worker)
    t.start()
    assert entered_summary.wait(timeout=2.0), "list_sessions never entered to_summary_dict"

    # While worker is stuck inside slow to_summary_dict(), event-loop calls MUST be instant (< 50ms)!
    t0 = time.perf_counter()
    got = mgr.get_session(DEFAULT_SESSION_ID)
    got_cur = mgr.get_current_session()
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    release_summary.set()
    t.join(timeout=2.0)

    assert got is ctx
    assert got_cur is ctx
    assert elapsed_ms < 50.0, f"get_session() blocked for {elapsed_ms:.1f}ms while list_sessions() ran!"
    assert len(list_result) == 1 and len(list_result[0]) == 1

    # Verify cache invalidates immediately when live state changes
    monkeypatch.setattr(ctx, "to_summary_dict", orig_to_summary)
    ctx.capture_loop_running = True
    refreshed = mgr.list_sessions()
    assert refreshed[0]["capture_loop_running"] is True


def test_ocr_inspect_does_not_run_blocking_minicpm_for_pending_g4_capture_frame(tmp_path, monkeypatch):
    """
    Regression test for 97-second GET /api/ocr/inspect stall:
    A freshly captured frame waiting for G4 OCR (`status='captured'`, `lines=[]`) requested via
    passive GET `/api/ocr/inspect` (`rescan=false`) must return instantly with `pending_ocr=True`
    without calling `scan_image_with_minicpm`.
    """
    from PIL import Image
    import db
    from routers import frames_document
    from services import ocr_service, state

    test_db = tmp_path / "test_inspect.db"
    monkeypatch.setattr(db, "DB_PATH", test_db)
    db.init_db()

    img_path = tmp_path / "frame_pending_001.png"
    Image.new("RGB", (640, 360), color=(20, 20, 20)).save(img_path)

    monkeypatch.setattr(frames_document, "_get_frame_path", lambda tid, fn=None: img_path)
    frames_document.clear_ocr_inspect_cache()

    frame_id = "frame_pending_001"
    orig_frames = dict(state.captured_frames)
    state.captured_frames[frame_id] = {
        "frame_id": frame_id,
        "filename": img_path.name,
        "project_id": "proj_test_pending",
        "page_index": 1,
        "top_line": 1,
        "bottom_line": 24,
        "status": "captured",
        "lines": [],
    }

    mock_scan = AsyncMock(side_effect=AssertionError("scan_image_with_minicpm MUST NOT be called for pending G4 frame!"))
    monkeypatch.setattr(ocr_service, "scan_image_with_minicpm", mock_scan)

    try:
        res = asyncio.run(
            frames_document.inspect_ocr_image(
                image_id=frame_id,
                rescan=False,
                include_available=False,
                req=None,
            )
        )
        assert res["status"] == "success"
        assert res.get("pending_ocr") is True
        assert res["lines"] == []
        mock_scan.assert_not_awaited()
    finally:
        state.captured_frames.clear()
        state.captured_frames.update(orig_frames)
