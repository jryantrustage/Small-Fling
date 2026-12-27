"""
End-to-end tests for:
  1. SQL-backed self-describing DAG schema & seed scripts (`sql-scripts/`)
  2. Clean sequential DAG group naming (G1..G5 + R) & standardized per-group node names
  3. Dynamic configuration validation, persistence, API round-trip, and reset
  4. Split G3 (Decoupled Fast Image Capture, Gutter Alignment, Word-Wrap Alignment,
     Flip Page, Pre-OCR 0-Gap Gate & Surgical Gap-Fill)
  5. Feature parity preservation of all P2 unique guards (mini-modals, unmaximized
     window maximize, word-wrap character tracking, bright 0-gutter rejection,
     Offline-overlay EOF, mid-part auto-resume, Teams PIN 2992 lockout breaker)
  6. Full G3 -> G4 (Parallel Batch OCR Scan -> Verify Position -> Verify File Type ->
     Stitch / Reproduce Markdown) end-to-end pipeline
"""

from __future__ import annotations

import asyncio
import copy
import io
import sqlite3
import sys
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import AsyncMock, patch

import cv2
import numpy as np
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

SERVER_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = SERVER_DIR.parent
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

import db
from dag_nodes.base import DagBlackboard
from dag_nodes.part_gutter_align_node import PartGutterAlignNode, audit_part_frames_zero_gap
from dag_nodes.part_wrap_align_node import PartWrapAlignNode, analyze_word_wrap_frame
from dag_nodes.registry import dag_node_registry
from routers import orchestration as orch_router
from services import dag_catalog_service as dcs
from services import part_decoupled_capture_service as pdcs
from services import state


def _make_png_bytes(seed_val: int = 10, brightness: int = 24, width: int = 960, height: int = 540) -> bytes:
    """Generates a deterministic lossless PNG with unique visual texture per page."""
    img = np.full((height, width, 3), brightness, dtype=np.uint8)
    # Draw distinct synthetic code rows so viewport_hash & MAD differ cleanly per page
    rng = np.random.default_rng(seed_val)
    for row_idx in range(20):
        y = 95 + row_idx * 18
        line_w = int(rng.integers(140, 620))
        color = (210, 220, 230) if brightness < 100 else (40, 40, 40)
        cv2.rectangle(img, (110, y), (110 + line_w, y + 6), color, -1)
    ok, buf = cv2.imencode(".png", img)
    assert ok
    return bytes(buf.tobytes())


@pytest.fixture
def isolated_env(tmp_path):
    """Provides an isolated SQLite DB (bootstrapped from sql-scripts/) and isolated in-memory DAG state."""
    orig_db_path = db.DB_PATH
    orig_frames_dir = state.FRAMES_DIR
    orig_diag_file = state.DIAGNOSTICS_TRACE_FILE
    orig_captured = copy.deepcopy(state.captured_frames)
    orig_doc = copy.deepcopy(state.document_lines)
    orig_dag = copy.deepcopy(state.dag_state)
    orig_orch = copy.deepcopy(state.orchestration_state)
    orig_tel = copy.deepcopy(state.latest_telemetry)
    orig_mp = copy.deepcopy(state.multipart_bundle_state)
    orig_headless = copy.deepcopy(state.headless_telemetry_session)
    orig_diag = copy.deepcopy(state.project_diagnostics_trace)
    orig_align = copy.deepcopy(state.latest_alignment_status)
    orig_loop = state.capture_loop_running

    db.close_all_connections()
    db.DB_PATH = tmp_path / "test_split_dag.db"
    frames_dir = tmp_path / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    state.FRAMES_DIR = frames_dir
    state.DIAGNOSTICS_TRACE_FILE = tmp_path / "project_diagnostics_trace.json"

    db.init_db()
    state.captured_frames.clear()
    state.document_lines.clear()
    state.multipart_bundle_state.clear()
    state.headless_telemetry_session.clear()
    state.project_diagnostics_trace["project_id"] = None
    state.project_diagnostics_trace["part_metadata_driver"] = {}
    state.project_diagnostics_trace["bundle_metadata_driver"] = {}
    state.orchestration_state["character_tracking_mode"] = False
    state.orchestration_state["character_tracking_line"] = 0
    state.orchestration_state["offline_overlay_detected"] = False
    state.latest_telemetry["current_bottom_line"] = 0
    state.latest_telemetry["current_top_line"] = 0
    state.latest_telemetry["target_total_lines"] = 0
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
        state.headless_telemetry_session.clear()
        state.headless_telemetry_session.update(orig_headless)
        state.project_diagnostics_trace.clear()
        state.project_diagnostics_trace.update(orig_diag)
        state.latest_alignment_status.clear()
        state.latest_alignment_status.update(orig_align)
        state.capture_loop_running = orig_loop


def _make_test_client() -> TestClient:
    app = FastAPI()
    app.include_router(orch_router.router)
    return TestClient(app)


# ── 1. SQL CREATE & SEED SCRIPTS + NAMING AUDIT ──────────────────────────────

def test_sql_scripts_create_seed_idempotency_and_standardized_naming(isolated_env):
    scripts_dir = REPO_ROOT / "sql-scripts"
    assert (scripts_dir / "001_create_dag_schema.sql").exists()
    assert (scripts_dir / "002_seed_dag_definitions.sql").exists()

    # Re-applying scripts must be 100% idempotent (checksum tracked)
    res_again = dcs.apply_sql_scripts()
    assert res_again["applied"] == []
    assert "001_create_dag_schema.sql" in res_again["skipped"]
    assert "002_seed_dag_definitions.sql" in res_again["skipped"]

    cat = dcs.get_dag_catalog()
    groups = cat["groups_ordered"]
    phase_codes = [g["phase_code"] for g in groups]
    assert phase_codes == ["G1", "G2", "G3", "G4", "G5", "R"]
    assert "P0" not in phase_codes

    # Every group restarts its own per-group node numbering at 1 (never spanning globally across groups)
    for grp in groups:
        grp_nodes = [cat["nodes"][nid] for nid in grp["nodes"]]
        assert len(grp_nodes) >= 1
        assert [n["step_order"] for n in grp_nodes] == list(range(1, len(grp_nodes) + 1))
        assert len(grp["config_descriptors"]) >= 2

    # Verify standardized action names inside split G3 and G4
    g3_names = [cat["nodes"][nid]["standard_name"] for nid in cat["groups"]["part_capture_alignment"]["nodes"]]
    assert g3_names == [
        "Image Capture",
        "Gutter Alignment",
        "Word-Wrap Alignment",
        "Gap Backtrack",
        "Flip Page",
        "Verify Gate",
    ]
    g4_names = [cat["nodes"][nid]["standard_name"] for nid in cat["groups"]["part_ocr_reproduction"]["nodes"]]
    assert g4_names == [
        "OCR Scan",
        "AI OCR",
        "Verify Position",
        "Verify File Type",
        "Stitch / Reproduce",
    ]

    # Verify SQL convenience views return live self-describing data
    with db.get_connection() as conn:
        node_cfg_rows = conn.execute("SELECT COUNT(*) AS cnt FROM v_dag_node_effective_config;").fetchone()["cnt"]
        grp_cfg_rows = conn.execute("SELECT COUNT(*) AS cnt FROM v_dag_group_effective_config;").fetchone()["cnt"]
        assert node_cfg_rows >= 40
        assert grp_cfg_rows >= 14

    # Verify standalone node registry auto-discovered new split alignment & backtrack nodes
    assert dag_node_registry.get_node("part_gutter_align") is not None
    assert dag_node_registry.get_node("gutter_align") is not None
    assert dag_node_registry.get_node("part_wrap_align") is not None
    assert dag_node_registry.get_node("wrap_align") is not None
    assert dag_node_registry.get_node("part_gap_backtrack") is not None
    assert dag_node_registry.get_node("gap_backtrack") is not None


# ── 2. DYNAMIC SELF-DESCRIBING CONFIG API ROUND-TRIP & VALIDATION ────────────

def test_dynamic_sql_config_validation_persistence_and_reset_api(isolated_env):
    client = _make_test_client()

    # Catalog endpoint returns full self-describing metadata
    r_cat = client.get("/api/dag/catalog")
    assert r_cat.status_code == 200
    body = r_cat.json()
    assert [g["group_id"] for g in body["groups_ordered"]] == [
        "bundle_map_acquisition",
        "part_initialization",
        "part_capture_alignment",
        "part_ocr_reproduction",
        "post_capture_analyzer",
        "troubleshooting",
    ]

    # Update group-level dynamic config (G3 execution_mode + max_auto_heal_resume_cycles)
    r_grp_upd = client.post(
        "/api/dag/groups/part_capture_alignment/config",
        json={"config": {"execution_mode": "coupled_per_page", "max_auto_heal_resume_cycles": 4}},
    )
    assert r_grp_upd.status_code == 200
    assert r_grp_upd.json()["config"]["execution_mode"] == "coupled_per_page"
    assert r_grp_upd.json()["config"]["max_auto_heal_resume_cycles"] == 4

    # Invalid select enum value is rejected with HTTP 422
    r_bad = client.post(
        "/api/dag/groups/part_capture_alignment/config",
        json={"config": {"execution_mode": "invalid_strategy_xyz"}},
    )
    assert r_bad.status_code == 422

    # Update node-level dynamic config & verify SQL persistence + bounds clamping
    r_nd_upd = client.post(
        "/api/dag/nodes/part_wrap_align/config",
        json={"config": {"wrap_visual_row_stride": 18, "max_dark_mode_luminance": 999.0}},
    )
    assert r_nd_upd.status_code == 200
    nd_data = r_nd_upd.json()
    assert nd_data["config"]["wrap_visual_row_stride"] == 18
    # Clamped cleanly to SQL descriptor max_value (220.0)
    assert nd_data["config"]["max_dark_mode_luminance"] == 220.0
    assert len(nd_data["logic_steps"]) == 3

    # Reading via GET confirms SQLite persistence & is_overridden marker
    r_nd_get = client.get("/api/dag/nodes/part_wrap_align/config")
    assert r_nd_get.status_code == 200
    stride_desc = next(d for d in r_nd_get.json()["config_descriptors"] if d["field_key"] == "wrap_visual_row_stride")
    assert stride_desc["value"] == 18
    assert stride_desc["is_overridden"] is True

    # Resetting restores SQL seed defaults
    r_reset = client.post("/api/dag/catalog/reset", json={"scope_type": "group", "scope_id": "part_capture_alignment"})
    assert r_reset.status_code == 200
    r_grp_after = client.get("/api/dag/groups/part_capture_alignment/config")
    assert r_grp_after.json()["config"]["execution_mode"] == "decoupled_burst"


# ── 3. BACKWARD-COMPATIBLE ALIAS RESOLUTION ──────────────────────────────────

def test_backward_compatible_group_and_node_aliases(isolated_env):
    assert dcs.resolve_canonical_group_id("markdown_file_change") == "bundle_map_acquisition"
    assert dcs.resolve_canonical_group_id("p0") == "bundle_map_acquisition"
    assert dcs.resolve_canonical_group_id("initialize") == "part_initialization"
    assert dcs.resolve_canonical_group_id("capture_entire_markdown") == "part_capture_alignment"
    assert dcs.resolve_canonical_group_id("p2") == "part_capture_alignment"
    assert dcs.resolve_canonical_group_id("verify_assemble") == "part_ocr_reproduction"
    assert dcs.resolve_canonical_group_id("p3") == "post_capture_analyzer"
    assert dcs.resolve_canonical_group_id("dag_t") == "troubleshooting"

    client = _make_test_client()
    # Legacy alias `node_3` resolves cleanly to `frame_acquire`
    r_legacy = client.get("/api/dag/nodes/node_3/config")
    assert r_legacy.status_code == 200
    assert r_legacy.json()["node_id"] == "frame_acquire"
    assert r_legacy.json()["standard_name"] == "Image Capture"


# ── 4. G3 DECOUPLED CAPTURE: OVERSHOOT ROLLBACK + 0-GAP + SURGICAL FILL ─────

def test_g3_decoupled_capture_overshoot_rollback_and_zero_gap_gate(isolated_env):
    proj = db.create_project("TestSplitPart1", description="Part 1 of 1", target_total_lines=70)
    pid = proj["id"]
    db.activate_project(pid)
    state.latest_telemetry["target_total_lines"] = 70

    # Simulate 4 live frames:
    #   Frame 1: L1..L25
    #   Frame 2 (overshoot!): L30..L54 -> gap L26..L29 triggers immediate Up-Arrow rollback!
    #   Frame 3 (after rollback): L25..L49 -> 0-gap continuity restored!
    #   Frame 4 (EOF): L49..L70 -> EOF reached!
    png_seq = [_make_png_bytes(101), _make_png_bytes(102), _make_png_bytes(103), _make_png_bytes(104)]
    probe_seq = [
        {"top_line": 1, "safe_bottom_line": 25, "bottom_line": 25, "visible_visual_rows": 25, "caret_zone": "top", "gutter_map": [(100, 1), (420, 25)], "pitch_y": 20.0},
        {"top_line": 30, "safe_bottom_line": 54, "bottom_line": 54, "visible_visual_rows": 25, "caret_zone": "bottom", "gutter_map": [(100, 30), (420, 54)], "pitch_y": 20.0},
        {"top_line": 25, "safe_bottom_line": 49, "bottom_line": 49, "visible_visual_rows": 25, "caret_zone": "top", "gutter_map": [(100, 25), (420, 49)], "pitch_y": 20.0},
        {"top_line": 49, "safe_bottom_line": 70, "bottom_line": 70, "visible_visual_rows": 22, "caret_zone": "bottom", "gutter_map": [(100, 49), (380, 70)], "pitch_y": 20.0},
    ]
    cap_idx = {"i": 0}
    probe_idx = {"i": 0}
    arrows_dispatched = []

    async def fake_capture(*args, **kwargs):
        idx = min(cap_idx["i"], len(png_seq) - 1)
        cap_idx["i"] += 1
        return png_seq[idx]

    def fake_probe(*args, **kwargs):
        idx = min(probe_idx["i"], len(probe_seq) - 1)
        probe_idx["i"] += 1
        return dict(probe_seq[idx])

    async def fake_dispatch(delta_lines, **kwargs):
        arrows_dispatched.append(int(delta_lines))
        return {"ok": True}

    with ExitStack() as stack:
        stack.enter_context(patch("services.adb_service.get_active_adb_serial", new=AsyncMock(return_value="pixel8_live_serial")))
        stack.enter_context(patch("services.adb_service.detect_external_display_id", new=AsyncMock(return_value=2)))
        stack.enter_context(patch("services.adb_service.fetch_current_display_dpi_factor", new=AsyncMock(return_value=(1.0, 220))))
        stack.enter_context(patch("services.adb_service.run_adb_shell", new=AsyncMock(return_value="")))
        stack.enter_context(patch("services.adb_service.capture_external_screenshot", new=fake_capture))
        stack.enter_context(patch("services.adb_service.resolve_and_dismiss_mini_modals", new=AsyncMock(return_value={"detected": False})))
        stack.enter_context(patch("services.adb_service._detect_floating_teams_window_cv", return_value=None))
        stack.enter_context(patch("services.adb_service.detect_teams_auth_or_fingerprint_screen_cv", return_value={"detected": False}))
        stack.enter_context(patch("services.adb_service.dispatch_accelerated_viewport_step", new=fake_dispatch))
        stack.enter_context(patch("services.map_ocr_engine.probe_map_gutter_bounds_fast", side_effect=fake_probe))
        stack.enter_context(patch("asyncio.sleep", new=AsyncMock()))

        res = asyncio.run(
            pdcs.run_decoupled_part_capture_group(
                serial="pixel8_live_serial",
                project_id=pid,
                display_id=2,
            )
        )

    assert res["status"] == "success"
    assert res["pre_ocr_gate_passed"] is True
    assert res["eof_reached"] is True
    assert res["reposition_count"] == 1
    assert any(d < 0 for d in arrows_dispatched), "Expected negative Up-Arrow rollback dispatch on overshoot!"
    assert res["gap_audit"]["gap_count"] == 0
    assert res["gap_audit"]["coverage_pct"] == 100.0

    # Verify frames saved to SQLite have status='captured' (decoupled from OCR!) and NO gapped L30..L54 frame was stored
    saved = db.get_frames(pid)
    assert len(saved) == 3
    assert all(f["status"] == "captured" for f in saved)
    assert [(f["top_line"], f["bottom_line"]) for f in saved] == [(1, 25), (25, 49), (49, 70)]


# ── 5. G3 WORD-WRAP ALIGNMENT & BRIGHT-FRAME SANITY GUARD ───────────────────

def test_word_wrap_alignment_continuation_and_bright_frame_rejection(isolated_env):
    dark_png = _make_png_bytes(201, brightness=22)
    dark_im = cv2.imdecode(np.frombuffer(dark_png, np.uint8), cv2.IMREAD_COLOR)
    dark_png_next = _make_png_bytes(202, brightness=22)
    dark_im_next = cv2.imdecode(np.frombuffer(dark_png_next, np.uint8), cv2.IMREAD_COLOR)
    bright_png = _make_png_bytes(203, brightness=235)
    bright_im = cv2.imdecode(np.frombuffer(bright_png, np.uint8), cv2.IMREAD_COLOR)

    # Case A: Dark 0-gutter continuation page -> character_tracking_mode preserved with visual stride=20
    with patch(
        "ocr_engine.detect_line_wrap_state",
        return_value={
            "gutter_count": 0,
            "content_row_count": 18,
            "is_bottom_wrapped": True,
            "bottom_text_anchor": "const payload = { token: 'abc' };",
            "target_top_text_anchor": "return payload;",
            "bottom_anchor_window": ["const payload", "return payload;"],
        },
    ):
        w_res = analyze_word_wrap_frame(
            dark_im_next,
            gutter_top=0,
            gutter_bottom=0,
            prev_char_track_mode=True,
            prev_tracked_line=609,
            frontier_line=609,
            prev_img_bgr=dark_im,
            wrap_visual_row_stride=20,
        )
    assert w_res["status"] == "ok"
    assert w_res["is_wrapped_continuation"] is True
    assert w_res["character_tracking_mode"] is True
    assert w_res["character_tracking_line"] == 609
    assert w_res["recommended_visual_stride"] == 20
    assert w_res["visual_forward_progress"] is True
    assert "payload" in w_res["bottom_text_anchor"]

    # Case B: Identical dark frame -> visual forward progress fails (stalled viewport caught!)
    with patch(
        "ocr_engine.detect_line_wrap_state",
        return_value={"gutter_count": 0, "content_row_count": 18, "is_bottom_wrapped": True},
    ):
        w_stall = analyze_word_wrap_frame(
            dark_im,
            gutter_top=0,
            gutter_bottom=0,
            prev_char_track_mode=True,
            prev_tracked_line=609,
            prev_img_bgr=dark_im,
            require_visual_forward_progress=True,
        )
    assert w_stall["status"] == "stalled_wrapped_viewport"
    assert w_stall["visual_forward_progress"] is False

    # Case C: Bright Light-Mode / Blank-White 0-gutter screen -> REJECTED (never mislabeled as wrapped Ln 609!)
    w_bright = analyze_word_wrap_frame(
        bright_im,
        gutter_top=0,
        gutter_bottom=0,
        prev_char_track_mode=True,
        prev_tracked_line=609,
        max_dark_mode_luminance=110.0,
    )
    assert w_bright["bright_non_editor_rejected"] is True
    assert w_bright["character_tracking_mode"] is False


# ── 6. P2 UNIQUE SAFETY GUARDS IN SPLIT G3 (MINIMODAL, MAXIMIZE, LOCKOUT, OFFLINE EOF) ──

def test_g3_preserves_p2_guards_minimodal_maximize_offline_eof_and_pin_lockout(isolated_env):
    proj = db.create_project("TestGuardsPart", description="Part 1 of 1", target_total_lines=28)
    pid = proj["id"]
    db.activate_project(pid)
    state.current_project_id = pid
    state.latest_telemetry["target_total_lines"] = 28

    clean_png = _make_png_bytes(301)
    modal_called = {"n": 0}
    max_called = {"n": 0}

    async def fake_modal(**kwargs):
        modal_called["n"] += 1
        return {"detected": True, "snapshot_bytes": clean_png, "actions_taken": ["Dismissed floating toast"]}

    async def fake_maximize(**kwargs):
        max_called["n"] += 1
        return {"maximized": True, "snapshot_bytes": clean_png}

    # Test 6a: Mini-modal dismissed + floating window maximized + Offline-overlay EOF at L26 of 28!
    with ExitStack() as stack:
        stack.enter_context(patch("services.adb_service.get_active_adb_serial", new=AsyncMock(return_value="pixel8_live_serial")))
        stack.enter_context(patch("services.adb_service.detect_external_display_id", new=AsyncMock(return_value=2)))
        stack.enter_context(patch("services.adb_service.fetch_current_display_dpi_factor", new=AsyncMock(return_value=(1.0, 220))))
        stack.enter_context(patch("services.adb_service.run_adb_shell", new=AsyncMock(return_value="")))
        stack.enter_context(patch("services.adb_service.capture_external_screenshot", new=AsyncMock(return_value=clean_png)))
        stack.enter_context(patch("services.adb_service.resolve_and_dismiss_mini_modals", new=fake_modal))
        stack.enter_context(patch("services.adb_service._detect_floating_teams_window_cv", return_value={"bounds": [100, 100, 900, 600]}))
        stack.enter_context(patch("services.adb_service.maximize_floating_markdown_window", new=fake_maximize))
        stack.enter_context(patch("services.adb_service.detect_teams_auth_or_fingerprint_screen_cv", return_value={"detected": False}))
        stack.enter_context(patch("ocr_engine.detect_offline_editor_overlay", return_value={"detected": True}))
        stack.enter_context(
            patch(
                "services.map_ocr_engine.probe_map_gutter_bounds_fast",
                return_value={"top_line": 1, "safe_bottom_line": 26, "bottom_line": 26, "visible_visual_rows": 26, "gutter_map": [(100, 1), (420, 26)], "pitch_y": 20.0},
            )
        )
        stack.enter_context(patch("asyncio.sleep", new=AsyncMock()))

        res = asyncio.run(
            pdcs.run_decoupled_part_capture_group(
                serial="pixel8_live_serial",
                project_id=pid,
                display_id=2,
                config_overrides={"require_zero_gaps_before_ocr": False},
            )
        )

    assert modal_called["n"] >= 1
    assert max_called["n"] >= 1
    assert res["offline_overlay_detected"] is True
    assert res["eof_reached"] is True

    # Test 6b: Teams PIN 2992 Lockout Guard immediately halts G3 capture
    proj_lock = db.create_project("TestGuardsLockoutPart", description="Part 1 of 1", target_total_lines=28)
    pid_lock = proj_lock["id"]
    db.activate_project(pid_lock)
    state.current_project_id = pid_lock
    with ExitStack() as stack:
        stack.enter_context(patch("services.adb_service.get_active_adb_serial", new=AsyncMock(return_value="pixel8_live_serial")))
        stack.enter_context(patch("services.adb_service.detect_external_display_id", new=AsyncMock(return_value=2)))
        stack.enter_context(patch("services.adb_service.fetch_current_display_dpi_factor", new=AsyncMock(return_value=(1.0, 220))))
        stack.enter_context(patch("services.adb_service.run_adb_shell", new=AsyncMock(return_value="")))
        stack.enter_context(patch("services.adb_service.capture_external_screenshot", new=AsyncMock(return_value=clean_png)))
        stack.enter_context(patch("services.adb_service.resolve_and_dismiss_mini_modals", new=AsyncMock(return_value={"detected": False})))
        stack.enter_context(patch("services.adb_service._detect_floating_teams_window_cv", return_value=None))
        stack.enter_context(patch("services.adb_service.detect_teams_auth_or_fingerprint_screen_cv", return_value={"detected": True, "reason": "Corporate Portal PIN prompt"}))
        stack.enter_context(
            patch(
                "routers.dag_helpers.execute_dag_group_troubleshooting",
                new=AsyncMock(return_value={"status": "error", "lockout_protected": True}),
            )
        )
        stack.enter_context(patch("asyncio.sleep", new=AsyncMock()))

        res_lock = asyncio.run(pdcs.run_decoupled_part_capture_group(serial="pixel8_live_serial", project_id=pid_lock, display_id=2))

    assert res_lock["lockout_protected"] is True
    assert res_lock["status"] == "error"
    assert res_lock["pre_ocr_gate_passed"] is False


# ── 7. FULL END-TO-END G3 -> G4 DECOUPLED REPRODUCTION PIPELINE ──────────────

def test_g3_to_g4_full_decoupled_reproduction_pipeline_e2e(isolated_env):
    code_body = "export const sum = (a: number, b: number) => a + b;\nexport default sum;"
    expected_bytes = len(code_body.encode("utf-8"))
    expected_chars = len(code_body)
    synthetic_lines = [
        (1, "### 1. `src/math.ts`"),
        (2, f'<!-- CODESCAN_FILE_START path="src/math.ts" type=".ts" size="{expected_bytes}" lines="2" chars="{expected_chars}" startLine="2" endLine="7" -->'),
        (3, "```ts"),
        (4, "export const sum = (a: number, b: number) => a + b;"),
        (5, "export default sum;"),
        (6, "```"),
        (7, "<!-- CODESCAN_FILE_END -->"),
    ]

    proj = db.create_project("TestE2eReproPart", description="Part 1 of 1", target_total_lines=7)
    pid = proj["id"]
    db.update_project_codescan_index(
        pid,
        [
            {
                "file_number": 1,
                "path": "src/math.ts",
                "normalized_path": "src/math.ts",
                "short_name": "math.ts",
                "type": ".ts",
                "size": expected_bytes,
                "lines": 2,
                "chars": expected_chars,
                "start_line": 2,
                "end_line": 7,
                "verification_status": "pending",
            }
        ],
        merge=False,
    )
    db.activate_project(pid)
    state.latest_telemetry["target_total_lines"] = 7

    # Seed captured G3 frame (simulating G3 fast burst output)
    png_bytes = _make_png_bytes(401)
    fid = "frame_00001_00007_20261218_120000"
    fn = f"{fid}.png"
    (state.FRAMES_DIR / fn).write_bytes(png_bytes)
    db.save_frame(
        project_id=pid,
        frame_id=fid,
        filename=fn,
        top_line=1,
        bottom_line=7,
        page_index=1,
        file_size=len(png_bytes),
        status="captured",
        extracted_line_count=0,
        model_used="G3 Decoupled Fast Capture",
    )
    state.captured_frames[fid] = {
        "frame_id": fid,
        "project_id": pid,
        "filename": fn,
        "top_line": 1,
        "bottom_line": 7,
        "page_index": 1,
        "status": "captured",
    }

    # Verify standalone PartGutterAlignNode 0-gap audit passes on the captured G3 frame
    g_node = PartGutterAlignNode()
    g_audit_res = asyncio.run(
        g_node.execute_core(DagBlackboard(project_id=pid, total_lines=7, payload={"audit_only": True}))
    )
    assert g_audit_res.status == "success"
    assert g_audit_res.data["pre_ocr_gate_passed"] is True
    assert g_audit_res.data["gap_count"] == 0

    # Run full G4 Decoupled OCR Scan -> Verify Position -> Verify File Type -> Stitch/Reproduce!
    async def fake_batch_ocr(project_id=None, frame_ids=None, clear_existing=False):
        for ln, txt in synthetic_lines:
            state.document_lines[ln] = state.MasterLine(
                txt, line_number=ln, gutter_number=ln, frame_id=fid, status="verified", confidence=0.99, position_verified=True
            )
        state.captured_frames[fid]["status"] = "processed"
        state.captured_frames[fid]["line_position_verification"] = {"verified_lines_count": 7, "repaired_lines_count": 0}
        return {
            "status": "success",
            "frames_processed": 1,
            "total_document_lines": len(synthetic_lines),
            "message": "Batch OCR scanned 1 frame · 7 lines",
        }

    with ExitStack() as stack:
        stack.enter_context(patch("services.ocr_service.sequential_rescan_all_frames_task", new=fake_batch_ocr))
        stack.enter_context(patch.object(state, "export_project_markdown_to_disk", return_value={"file_name": "TestE2eReproPart.md", "export_path": str(isolated_env / "TestE2eReproPart.md")}))
        g4_res = asyncio.run(pdcs.run_decoupled_part_ocr_reproduction_group(project_id=pid))

    assert g4_res["status"] == "success"
    assert g4_res["frames_processed"] == 1
    assert g4_res["total_document_lines"] == 7
    assert g4_res["is_complete"] is True
    assert g4_res["file_marker_result"]["data"]["detected_files_count"] == 1

    # Verify SQLite codescan_index was verified to `matched` by G4 Verify File Type + Stitch/Reproduce!
    refreshed_proj = db.get_project(pid)
    idx_entries = refreshed_proj.get("codescan_index") or []
    assert len(idx_entries) == 1
    assert idx_entries[0]["path"] == "src/math.ts"
    assert idx_entries[0]["verification_status"] == "matched", f"Got entry: {idx_entries[0]}"
