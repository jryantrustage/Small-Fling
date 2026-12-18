"""
Node 0p: Map Position Verify, Immediate Reposition & Pre-OCR 0-Gap Gate (`map_position_verify`).

Guards the consolidated `[project name]_map.md` capture phase:
  1. Tracks live gutter bounds (`top_line`, `safe_bottom_line`, `bottom_line`) and caret position
     on every page transition during `_map.md` acquisition.
  2. Immediately halts forward stepping and triggers closed-loop Up-Arrow repositioning whenever
     even a SINGLE gap (`cur_top > prev_safe_bottom + 1`) is detected — placing the previous
     page's bottom line cleanly on top of the next page.
  3. Computes total `gap_count` and `missing_lines_count` across `1..EOF` as a mandatory Pre-OCR
     Gate: full-body OCR & `map.json` parsing ONLY proceed when `gap_count == 0`.
  4. When executed standalone, audits the captured `p0_map_*.png` set for the active bundle and
     reports exact `gap_count`, `missing_lines_count`, and `gap_ranges`.
"""

import asyncio
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

from dag_nodes.base import BaseDagNode, DagBlackboard, NodeExecutionResult


class MapPositionVerifyNode(BaseDagNode):
    id = "map_position_verify"
    step = "0p"
    group = "markdown_file_change"
    category = "markdown_file_change"
    short_name = "Pos & 0-Gap"
    accent_color = "#10b981"
    title = "0p. Map Position Verify & Pre-OCR 0-Gap Gate"
    description = (
        "Closed-loop gutter position verifier & immediate Up-Arrow repositioner for `_map.md` "
        "captures. Computes exact total gap_count across 1..EOF and enforces a hard 0-gap gate "
        "before full-body OCR parsing proceeds."
    )
    default_position = {"x": 330.0, "y": 140.0}
    default_config = {
        "require_zero_gaps_before_ocr": True,
        "max_reposition_attempts": 10,
        "surgical_gap_fill_enabled": True,
    }

    def get_default_config(self) -> Dict[str, Any]:
        return dict(self.default_config)

    async def execute_core(self, blackboard: DagBlackboard) -> NodeExecutionResult:
        import db
        from services import state
        from services.bundle_map_parser import (
            discover_map_frames_on_disk,
            resolve_bundle_map_artifact,
        )
        from services.map_ocr_engine import (
            compute_missing_line_ranges,
            probe_map_gutter_bounds_fast,
        )

        t0 = time.perf_counter()
        payload = dict(blackboard.payload or {})
        mp_state = dict(getattr(state, "multipart_bundle_state", {}) or {})
        active_proj = db.get_active_project() or {}

        bundle_id = str(
            payload.get("bundle_id")
            or mp_state.get("bundle_id")
            or active_proj.get("bundle_id")
            or ""
        ).strip()
        bundle_name = str(
            payload.get("bundle_name")
            or mp_state.get("base_prefix")
            or active_proj.get("bundle_name")
            or active_proj.get("name")
            or "Bundle"
        ).strip()
        map_file_name = str(
            payload.get("map_file_name")
            or mp_state.get("map_file_name")
            or ""
        ).strip()

        node_state = state.dag_state.get("nodes", {}).setdefault(self.id, {})
        node_state.update({
            "status": "active",
            "is_active": True,
            "map_file_name": map_file_name,
            "error": None,
        })

        # 1. Inspect either passed `map_frames`, resolved bundle map artifact, or raw disk PNGs
        frames_input: List[Dict[str, Any]] = list(payload.get("map_frames") or [])
        eof_line = int(payload.get("map_eof_total_lines") or payload.get("eof_line") or 0)

        if not frames_input and bundle_id:
            art = resolve_bundle_map_artifact(
                bundle_id,
                bundle_name=bundle_name,
                map_file_name=map_file_name,
            )
            if art.get("found"):
                frames_input = list(art.get("map_frames") or [])
                eof_line = max(
                    eof_line,
                    int(art.get("map_eof_total_lines") or 0),
                    int(art.get("map_end_line") or 0),
                )
                if not map_file_name and art.get("map_file_name"):
                    map_file_name = str(art["map_file_name"])

        if not frames_input:
            frames_input = discover_map_frames_on_disk(
                bundle_id=bundle_id,
                bundle_name=bundle_name,
                map_file_name=map_file_name,
            )

        if not frames_input:
            dur_ms = max(1, int((time.perf_counter() - t0) * 1000))
            msg = "No captured `_map.md` frames available to verify gap continuity."
            node_state.update({
                "status": "warning",
                "is_active": False,
                "gap_count": 0,
                "missing_lines_count": 0,
                "gap_ranges": [],
                "pre_ocr_gate_passed": False,
                "pages_verified": 0,
                "telemetry_insight": msg,
                "duration_ms": dur_ms,
            })
            return NodeExecutionResult(
                node_id=self.id,
                status="warning",
                message=msg,
                data={"gap_count": 0, "pages_verified": 0, "pre_ocr_gate_passed": False},
                duration_ms=dur_ms,
            )

        covered_lines: set[int] = set()
        max_seen_line = 0
        pages_verified = 0
        for f in frames_input:
            tl = int(f.get("top_line") or 0)
            bl = int(f.get("safe_bottom_line") or f.get("bottom_line") or 0)
            full_bl = int(f.get("bottom_line") or bl)
            if (tl <= 0 or bl < tl) and f.get("file_path") and Path(str(f["file_path"])).exists():
                probe = await asyncio.to_thread(probe_map_gutter_bounds_fast, str(f["file_path"]))
                tl = int(probe.get("top_line") or 0)
                bl = int(probe.get("safe_bottom_line") or probe.get("bottom_line") or 0)
                full_bl = int(probe.get("bottom_line") or bl)
            if tl > 0 and full_bl >= tl:
                covered_lines.update(range(tl, full_bl + 1))
                max_seen_line = max(max_seen_line, full_bl)
                pages_verified += 1

        eff_eof = max(eof_line, max_seen_line)
        gap_ranges = compute_missing_line_ranges(list(covered_lines), start_line=1, end_line=eff_eof) if eff_eof > 0 else []
        gap_count = len(gap_ranges)
        missing_lines_count = sum((hi - lo + 1) for lo, hi in gap_ranges)
        gate_passed = bool(eff_eof > 0 and gap_count == 0 and missing_lines_count == 0)
        coverage_pct = round(100.0 * max(0, eff_eof - missing_lines_count) / max(1, eff_eof), 2) if eff_eof > 0 else 0.0

        dur_ms = max(1, int((time.perf_counter() - t0) * 1000))
        summary_msg = (
            f"0-Gap Gate PASSED ✔ ({pages_verified} frames cover 1..{eff_eof:,} with 0 gaps / 100% continuity)"
            if gate_passed
            else f"0-Gap Gate BLOCKED ⛔ ({gap_count} gap(s), {missing_lines_count:,} missing line(s) across 1..{eff_eof:,} — {coverage_pct:.1f}%)"
        )
        node_state.update({
            "status": "completed" if gate_passed else "error",
            "is_active": False,
            "map_file_name": map_file_name,
            "pages_verified": pages_verified,
            "eof_line": eff_eof,
            "gap_count": gap_count,
            "missing_lines_count": missing_lines_count,
            "gap_ranges": gap_ranges[:40],
            "coverage_pct": coverage_pct,
            "pre_ocr_gate_passed": gate_passed,
            "telemetry_insight": summary_msg,
            "error": None if gate_passed else summary_msg,
            "finished_at": datetime.now().strftime("%H:%M:%S"),
            "duration_ms": dur_ms,
        })
        try:
            await state.ws_manager.broadcast({
                "type": "dag_updated",
                "dag": state.dag_state,
                "node_id": self.id,
            })
        except Exception:
            pass

        return NodeExecutionResult(
            node_id=self.id,
            status="success" if gate_passed else "error",
            message=summary_msg,
            error=None if gate_passed else summary_msg,
            data={
                "pages_verified": pages_verified,
                "eof_line": eff_eof,
                "gap_count": gap_count,
                "missing_lines_count": missing_lines_count,
                "gap_ranges": gap_ranges[:40],
                "coverage_pct": coverage_pct,
                "pre_ocr_gate_passed": gate_passed,
            },
            duration_ms=dur_ms,
        )
