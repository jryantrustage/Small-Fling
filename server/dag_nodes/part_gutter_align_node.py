"""
Standalone DAG Node (G3 · Step 2): Gutter Alignment (part_gutter_align)
Fast sub-150ms gutter-strip bounds probe, live blinking-caret row detection,
monotonic frontier guard, immediate Up-Arrow overshoot rollback, and Pre-OCR
0-gap continuity verification for split part markdown captures.
"""

from __future__ import annotations

import asyncio
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from dag_nodes.base import BaseDagNode, DagBlackboard, NodeExecutionResult
from services import state


def compute_visual_rows_to_target(
    probe: Dict[str, Any],
    target_ln: int,
    fallback_rows: int = 20,
) -> int:
    """
    Computes pixel-exact visual rows between the top of the viewport and `target_ln`
    using the `gutter_map` produced by `probe_map_gutter_bounds_fast`, accurately
    accounting for soft-wrapped lines inside the viewport.
    """
    gmap = probe.get("gutter_map") or []
    pitch_y = float(probe.get("pitch_y") or 27.0)
    top_y = float(probe.get("top_row_y") or (gmap[0][0] if gmap else 304.0))
    if gmap and pitch_y > 8.0:
        for cy_v, ln_v in gmap:
            if int(ln_v) == int(target_ln):
                return max(1, int(round((float(cy_v) - top_y) / pitch_y)))
        first_y, first_ln = float(gmap[0][0]), int(gmap[0][1])
        last_y, last_ln = float(gmap[-1][0]), int(gmap[-1][1])
        if last_ln > first_ln:
            rows_per_ln = max(
                1.0,
                min(2.5, ((last_y - first_y) / pitch_y) / float(last_ln - first_ln)),
            )
            return max(1, int(round(abs(target_ln - first_ln) * rows_per_ln)))
    return max(1, int(fallback_rows))


def audit_part_frames_zero_gap(
    frames: List[Dict[str, Any]],
    eof_line: int = 0,
) -> Dict[str, Any]:
    """
    Audits captured part frames for 1..EOF gutter continuity without running full OCR.
    Wrapped continuation frames (`is_wrapped_continuation` / `top_line == bottom_line`)
    are preserved cleanly alongside guttered frames.
    """
    from services.map_ocr_engine import compute_missing_line_ranges

    covered: set[int] = set()
    max_seen = 0
    gutter_frames = 0
    wrapped_frames = 0

    for f in frames or []:
        tl = int(f.get("top_line") or 0)
        bl = int(f.get("bottom_line") or f.get("safe_bottom_line") or tl or 0)
        if f.get("is_wrapped_continuation") or (tl > 0 and bl == tl):
            wrapped_frames += 1
            if tl > 0:
                covered.add(tl)
                max_seen = max(max_seen, tl)
            continue
        if tl > 0 and bl >= tl:
            covered.update(range(tl, bl + 1))
            max_seen = max(max_seen, bl)
            gutter_frames += 1

    eff_eof = max(int(eof_line or 0), max_seen)
    gap_ranges = (
        compute_missing_line_ranges(list(covered), start_line=1, end_line=eff_eof)
        if eff_eof > 0
        else []
    )
    gap_count = len(gap_ranges)
    missing_lines = sum((hi - lo + 1) for lo, hi in gap_ranges)
    coverage_pct = (
        round(100.0 * max(0, eff_eof - missing_lines) / max(1, eff_eof), 2)
        if eff_eof > 0
        else 0.0
    )
    gate_passed = bool(eff_eof > 0 and gap_count == 0 and missing_lines == 0)

    return {
        "eof_line": eff_eof,
        "frames_total": len(frames or []),
        "gutter_frames": gutter_frames,
        "wrapped_frames": wrapped_frames,
        "covered_lines_count": len(covered),
        "gap_count": gap_count,
        "missing_lines_count": missing_lines,
        "gap_ranges": gap_ranges[:40],
        "coverage_pct": coverage_pct,
        "pre_ocr_gate_passed": gate_passed,
    }


def evaluate_gutter_continuity(
    cur_top: int,
    cur_safe_bot: int,
    cur_bot: int,
    frontier_line: int,
    *,
    enforce_monotonic_frontier: bool = True,
    target_overlap_lines: int = 1,
    has_existing_frames: bool = False,
) -> Dict[str, Any]:
    """
    Pure deterministic evaluator for gutter-line continuity between the previous page's
    `frontier_line` and the newly captured page `[cur_top .. cur_safe_bot .. cur_bot]`.
    """
    eff_safe_bot = int(cur_safe_bot or cur_bot or 0)
    eff_bot = max(eff_safe_bot, int(cur_bot or 0))
    gap_detected = False
    gap_range: Optional[Tuple[int, int]] = None
    frontier_regressed = False
    needs_wrap_check = False

    if cur_top <= 0 or eff_bot < cur_top:
        needs_wrap_check = True
    elif (
        enforce_monotonic_frontier
        and has_existing_frames
        and frontier_line >= 25
        and (cur_top <= 15 or cur_top < frontier_line - 50)
    ):
        frontier_regressed = True
        needs_wrap_check = True
    elif frontier_line > 0 and cur_top > frontier_line + 1:
        gap_detected = True
        gap_range = (frontier_line + 1, cur_top - 1)

    next_target_top = (
        max(1, eff_safe_bot - max(0, int(target_overlap_lines) - 1))
        if (eff_safe_bot > 0 and int(target_overlap_lines) > 0)
        else (eff_bot + 1 if eff_bot > 0 else max(1, frontier_line + 1))
    )

    return {
        "top_line": cur_top,
        "safe_bottom_line": eff_safe_bot,
        "bottom_line": eff_bot,
        "frontier_line": frontier_line,
        "gap_detected": gap_detected,
        "gap_range": list(gap_range) if gap_range else None,
        "frontier_regressed": frontier_regressed,
        "needs_wrap_check": needs_wrap_check,
        "next_target_top": next_target_top,
        "aligned": bool(cur_top > 0 and not gap_detected and not frontier_regressed),
    }


class PartGutterAlignNode(BaseDagNode):
    id = "part_gutter_align"
    node_id = "part_gutter_align"
    step = "2"
    group = "part_capture_alignment"
    category = "part_capture_alignment"
    short_name = "Gutter Alignment"
    title = "2. Gutter Alignment"
    accent_color = "#10b981"
    description = (
        "Sub-150ms gutter-strip bounds probe, live blinking-caret row detector, "
        "monotonic frontier guard, immediate Up-Arrow overshoot rollback, and "
        "Pre-OCR 0-gap continuity verification for split part captures."
    )
    default_position = {"x": 1520.0, "y": 140.0}
    default_config = {
        "use_fast_gutter_probe": True,
        "use_caret_row_detector": True,
        "immediate_overshoot_rollback": True,
        "max_reposition_attempts": 8,
        "target_overlap_lines": 1,
        "enforce_monotonic_frontier": True,
    }
    config = default_config.copy()

    async def execute_core(self, blackboard: DagBlackboard) -> NodeExecutionResult:
        import db
        from services.map_ocr_engine import probe_map_gutter_bounds_fast

        t0 = time.perf_counter()
        payload = dict(blackboard.payload or {})
        cfg = {**self.default_config, **(blackboard.config or self.get_config())}
        node_state = state.dag_state.setdefault("nodes", {}).setdefault(self.id, {})

        pid = blackboard.project_id or payload.get("project_id") or state.get_current_project_id() or ""
        img_path = blackboard.current_image_path
        if not img_path and payload.get("image_path"):
            img_path = Path(str(payload["image_path"]))
        if (not img_path or not img_path.exists()) and (state.FRAMES_DIR / "dag_node3_capture_temp.png").exists():
            img_path = state.FRAMES_DIR / "dag_node3_capture_temp.png"

        # Standalone audit mode when explicitly requested or no live image is supplied
        if payload.get("audit_only") or (not img_path or not img_path.exists()):
            frames_src = list(payload.get("frames") or [])
            if not frames_src and pid:
                try:
                    frames_src = db.get_frames(pid)
                except Exception:
                    frames_src = list(state.captured_frames.values())
            elif not frames_src:
                frames_src = list(state.captured_frames.values())
            eof_ln = int(
                payload.get("eof_line")
                or blackboard.total_lines
                or state.latest_telemetry.get("target_total_lines")
                or 0
            )
            audit = audit_part_frames_zero_gap(frames_src, eof_line=eof_ln)
            dur_ms = max(1, int((time.perf_counter() - t0) * 1000))
            passed = bool(audit["pre_ocr_gate_passed"]) if audit["eof_line"] > 0 else True
            msg = (
                f"Gutter 0-Gap Audit: {audit['frames_total']} frames cover 1..{audit['eof_line']:,} "
                f"({audit['gap_count']} gaps, {audit['coverage_pct']:.1f}%)"
                if audit["eof_line"] > 0
                else "No part frames captured yet — ready for G3 fast gutter alignment"
            )
            node_state.update({
                "status": "completed" if passed else "error",
                "is_active": False,
                **audit,
                "evaluator": "Fast Gutter Alignment & 0-Gap Evaluator",
                "telemetry_insight": msg,
                "error": None if passed else msg,
                "duration_ms": dur_ms,
                "finished_at": datetime.now().strftime("%H:%M:%S"),
            })
            return NodeExecutionResult(
                status="success" if passed else "error",
                node_id=self.id,
                message=msg,
                error=None if passed else msg,
                data=audit,
                duration_ms=dur_ms,
            )

        # Fast gutter-strip probe (~80-150ms vs ~1,200ms full OCR)
        fallback_top = int(payload.get("fallback_top") or blackboard.top_line or 0)
        probe = await asyncio.to_thread(
            probe_map_gutter_bounds_fast,
            str(img_path),
            fallback_top,
            "",
            str(blackboard.frame_id or img_path.stem),
            int(blackboard.page_index or 1),
        )
        cur_top = int(probe.get("top_line") or 0)
        cur_safe_bot = int(probe.get("safe_bottom_line") or probe.get("bottom_line") or 0)
        cur_bot = int(probe.get("bottom_line") or cur_safe_bot)

        frontier = int(
            payload.get("frontier_line")
            or max(0, (state.get_next_expected_top_line(exclude_frame_id=blackboard.frame_id) or 1) - 1)
        )
        eval_res = evaluate_gutter_continuity(
            cur_top=cur_top,
            cur_safe_bot=cur_safe_bot,
            cur_bot=cur_bot,
            frontier_line=frontier,
            enforce_monotonic_frontier=bool(cfg.get("enforce_monotonic_frontier", True)),
            target_overlap_lines=int(cfg.get("target_overlap_lines", 1)),
            has_existing_frames=len(state.captured_frames) > 1,
        )

        # Detect whether bottom line wraps below the last visible gutter number
        vis_rows = int(probe.get("visible_visual_rows") or 23)
        gmap = probe.get("gutter_map") or []
        bottom_wrapped_extra = int(probe.get("bottom_wrapped_extra_rows") or 0)
        if gmap and bottom_wrapped_extra == 0:
            pitch_y = float(probe.get("pitch_y") or 27.0)
            last_gy = float(gmap[-1][0])
            bot_edge_y = float(probe.get("bottom_row_y") or last_gy)
            if pitch_y > 8.0 and (bot_edge_y - last_gy) >= pitch_y * 1.35:
                bottom_wrapped_extra = int(round((bot_edge_y - last_gy) / pitch_y))

        needs_wrap = bool(eval_res["needs_wrap_check"] or bottom_wrapped_extra > 0)
        next_target = int(eval_res["next_target_top"])
        vis_scroll_delta = compute_visual_rows_to_target(
            probe,
            next_target,
            fallback_rows=max(10, vis_rows - 2),
        )

        if cur_top > 0 and cur_bot >= cur_top:
            blackboard.top_line = cur_top
            blackboard.bottom_line = cur_bot
            blackboard.target_next_top = next_target
            state.sync_alignment_gutter_lines(cur_top, cur_bot, character_tracking_mode=False)

        blackboard.metadata["gutter_probe"] = probe
        blackboard.metadata["gutter_eval"] = eval_res
        blackboard.metadata["needs_wrap_check"] = needs_wrap
        blackboard.metadata["bottom_wrapped_extra_rows"] = bottom_wrapped_extra
        blackboard.metadata["visual_scroll_delta"] = vis_scroll_delta
        blackboard.metadata["caret_row_idx"] = probe.get("caret_row_idx")
        blackboard.metadata["caret_zone"] = probe.get("caret_zone")

        dur_ms = max(1, int((time.perf_counter() - t0) * 1000))
        if eval_res["gap_detected"]:
            msg = (
                f"Overshoot gap detected L{eval_res['gap_range'][0]}..L{eval_res['gap_range'][1]} "
                f"(landed Ln {cur_top}, frontier Ln {frontier}) — rollback required"
            )
        elif needs_wrap:
            msg = (
                f"Gutter probe L{cur_top}–L{cur_bot} (wrap/0-gutter handoff -> Word-Wrap Alignment · {dur_ms}ms)"
            )
        else:
            msg = (
                f"Aligned L{cur_top}–L{cur_safe_bot} (bot {cur_bot}) · "
                f"next top L{next_target} ({vis_scroll_delta} vis rows · {dur_ms}ms)"
            )

        node_state.update({
            "status": "completed",
            "is_active": False,
            "top_line": cur_top,
            "safe_bottom_line": cur_safe_bot,
            "bottom_line": cur_bot,
            "frontier_line": frontier,
            "target_next_top": next_target,
            "visual_scroll_delta": vis_scroll_delta,
            "caret_row_idx": probe.get("caret_row_idx"),
            "caret_zone": probe.get("caret_zone"),
            "gap_detected": eval_res["gap_detected"],
            "gap_range": eval_res["gap_range"],
            "needs_wrap_check": needs_wrap,
            "bottom_wrapped_extra_rows": bottom_wrapped_extra,
            "evaluator": "Fast Gutter Alignment & 0-Gap Evaluator",
            "telemetry_insight": msg,
            "error": None,
            "duration_ms": dur_ms,
            "finished_at": datetime.now().strftime("%H:%M:%S"),
        })

        return NodeExecutionResult(
            status="success",
            node_id=self.id,
            message=msg,
            top_line=cur_top if cur_top > 0 else None,
            bottom_line=cur_bot if cur_bot > 0 else None,
            data={
                **eval_res,
                "visual_scroll_delta": vis_scroll_delta,
                "visible_visual_rows": vis_rows,
                "caret_row_idx": probe.get("caret_row_idx"),
                "caret_zone": probe.get("caret_zone"),
                "bottom_wrapped_extra_rows": bottom_wrapped_extra,
                "needs_wrap_check": needs_wrap,
                "probe_ms": dur_ms,
            },
            duration_ms=dur_ms,
        )


GutterAlignNode = PartGutterAlignNode
