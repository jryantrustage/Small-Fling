"""
Regression tests for overnight crash, OOM, event-loop stall, and DB bloat prevention
(`server/tests/test_overnight_crash_prevention.py`).
"""

from __future__ import annotations

import asyncio
import importlib.util
import sys
import threading
import time
from pathlib import Path

import pytest

SERVER_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = SERVER_DIR.parent
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

import db
from services import state
from services.session_db_manager import session_db_manager
from services.session_manager import reset_current_session_id, session_manager, set_current_session_id


@pytest.fixture()
def isolated_env(tmp_path, monkeypatch):
    monkeypatch.setenv("REHYDRATE_DB_BACKEND", "sqlite")
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "rehydrate.db")
    monkeypatch.setattr(db, "DATA_DIR", tmp_path)
    monkeypatch.setattr(db, "FRAMES_DIR", tmp_path / "frames")
    db.close_all_connections()
    db.init_db()
    yield tmp_path
    db.close_all_connections()


def test_frame_image_blobs_not_double_stored_in_project_table(isolated_env):
    """Full-res PNG bytes must be stored once in `frame_images`, never duplicated in `prj_*_frame_images`."""
    sid = "sess_dedup_test"
    tok = set_current_session_id(sid)
    try:
        proj = db.create_project("DedupTest_part1.md")
        pid = proj["id"]
        fake_png = b"\x89PNG\r\n\x1a\n" + (b"A" * 64_000)
        fake_thumb = b"RIFF" + (b"B" * 2_048)

        session_db_manager.upsert_frame_image_blobs(
            "frame_dedup_1",
            highres_bytes=fake_png,
            thumbnail_bytes=fake_thumb,
            project_id=pid,
            bundle_id="bundle_dedup",
            page_index=1,
            top_line=1,
            bottom_line=20,
            session_id=sid,
        )

        # Authoritative lookup still returns full highres bytes & thumbnail
        got_hi = session_db_manager.get_frame_image_blob("frame_dedup_1", variant="highres", session_id=sid)
        assert got_hi is not None
        assert got_hi["data"] == fake_png
        assert got_hi["size"] == len(fake_png)

        got_th = session_db_manager.get_frame_image_blob("frame_dedup_1", variant="thumbnail", session_id=sid)
        assert got_th is not None
        assert got_th["data"] == fake_thumb

        # Per-project dynamic table keeps metadata + thumbnail, NOT a duplicate 64KB PNG copy
        dyn = session_db_manager.ensure_project_tables(pid, session_id=sid)
        p_tbl = dyn["frame_images"]
        with session_db_manager.session_connection(sid) as h:
            row = h.fetchone(
                f"SELECT LENGTH(highres_bytes) AS blob_len, highres_size, LENGTH(thumbnail_bytes) AS thumb_len "
                f"FROM {p_tbl} WHERE frame_id = ?;",
                ("frame_dedup_1",),
            )
            assert row is not None
            assert int(row["blob_len"] or 0) == 0
            assert int(row["highres_size"] or 0) == len(fake_png)
            assert int(row["thumb_len"] or 0) == len(fake_thumb)
    finally:
        reset_current_session_id(tok)


def test_session_connection_fast_path_skips_control_writes(isolated_env, monkeypatch):
    """Repeated read-only `session_connection` calls must NOT invoke `ensure_session_database` or control DB writes."""
    sid = "sess_fastpath_test"
    session_db_manager.ensure_session_database(sid)

    ensure_calls = {"n": 0}
    orig_ensure = session_db_manager.ensure_session_database

    def _spy_ensure(*args, **kwargs):
        ensure_calls["n"] += 1
        return orig_ensure(*args, **kwargs)

    monkeypatch.setattr(session_db_manager, "ensure_session_database", _spy_ensure)

    for _ in range(25):
        with session_db_manager.session_connection(sid) as h:
            row = h.fetchone("SELECT 1 AS ok;")
            assert row is not None and row["ok"] == 1

    assert ensure_calls["n"] == 0, f"Expected 0 ensure_session_database calls on warm session_connection, got {ensure_calls['n']}"


def test_pick_monitored_session_id_is_purely_in_memory(monkeypatch):
    """`_pick_monitored_session_id` must never call `session_manager.list_sessions` (no SQLite on event loop)."""
    from services import device_monitor_service as dms

    def _forbid_list_sessions(*args, **kwargs):
        raise AssertionError("list_sessions() must NOT be called by _pick_monitored_session_id()")

    monkeypatch.setattr(session_manager, "list_sessions", _forbid_list_sessions)
    picked = dms._pick_monitored_session_id()
    assert isinstance(picked, str) and len(picked) > 0


def test_sanitize_for_json_survives_concurrent_dict_mutation():
    """`fast_json_dumps_safe` and `sanitize_for_json` must not crash with `dictionary changed size during iteration`."""
    shared = {f"k{i}": {"v": i} for i in range(200)}
    stop = threading.Event()
    errors = []

    def _mutator():
        idx = 200
        while not stop.is_set():
            shared[f"k{idx}"] = {"v": idx}
            shared.pop(f"k{idx - 150}", None)
            idx += 1

    t = threading.Thread(target=_mutator, daemon=True)
    t.start()
    try:
        for _ in range(60):
            try:
                raw = state.fast_json_dumps_safe({"data": shared})
                assert raw.startswith("{")
            except Exception as exc:
                errors.append(exc)
    finally:
        stop.set()
        t.join(timeout=2.0)

    assert not errors, f"Concurrent JSON serialization raised errors: {errors[:3]}"


def test_rapidocr_ort_session_options_bounded():
    """ONNX Runtime sessions inside RapidOCR must pin intra=4, inter=1, cpu_mem_arena=False, mem_pattern=False."""
    import ocr_engine

    ocr = ocr_engine.get_rapid_ocr()
    if ocr is None:
        pytest.skip("RapidOCR not installed")
    for attr_parent, attr_sess in (("text_detector", "infer"), ("text_recognizer", "session")):
        sub = getattr(ocr, attr_parent, None)
        wrapper = getattr(sub, attr_sess, None)
        sess = getattr(wrapper, "session", None)
        if sess is None:
            continue
        opts = sess.get_session_options()
        assert opts.enable_cpu_mem_arena is False
        assert opts.enable_mem_pattern is False
        assert opts.intra_op_num_threads == 4
        assert opts.inter_op_num_threads == 1


def test_workspace_ide_watcher_and_gitignore_exclude_runtime_storage():
    """Runtime storage directories must be ignored by git and excluded from VS Code/Antigravity file watchers."""
    gi = (PROJECT_ROOT / ".gitignore").read_text(encoding="utf-8")
    for pattern in (
        "server/storage/sandbox/",
        "server/storage/bundle_scan_timelines/",
        "storage/bundles/",
        "storage/exports/",
        "*.db-wal",
        "*.db-shm",
    ):
        assert pattern in gi, f"Missing {pattern!r} in .gitignore"

    settings_txt = (PROJECT_ROOT / ".vscode" / "settings.json").read_text(encoding="utf-8")
    assert '"**/server/storage/**": true' in settings_txt
    assert '"**/storage/**": true' in settings_txt


def test_fastapi_supervisor_force_kill_terminates_child():
    """`force_kill_child_tree` in `scripts/run_fastapi_server.py` must reliably terminate a running subprocess."""
    import subprocess

    spec = importlib.util.spec_from_file_location(
        "run_fastapi_server_mod",
        str(PROJECT_ROOT / "scripts" / "run_fastapi_server.py"),
    )
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    proc = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(60)"],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        assert mod._is_pid_alive(proc.pid) is True
        mod.force_kill_child_tree(proc.pid, proc=proc)
        proc.wait(timeout=5.0)
        assert proc.poll() is not None
        assert mod._is_pid_alive(proc.pid) is False
    finally:
        if proc.poll() is None:
            proc.kill()
