"""
Standalone DAG Node (G3 · Step 3): Word-Wrap Alignment (part_wrap_align)
Dedicated non-gutter word-wrapped content & character-tracking alignment node.
Preserves 100% of legacy P2's wrapped-line continuation handling:
  - Bright-frame sanity guard (never misclassifies Light Mode / blank white auth
    0-gutter screens as wrapped code continuations)
  - `detect_line_wrap_state` for 0-gutter continuation pages and bottom-wrapped rows
  - `bottom_text_anchor`, `target_top_text_anchor`, `bottom_anchor_window` tracking
  - Visual-row stride calculation (default 20 rows keeping anchor overlap)
  - Pixel-diff forward-progress verification (`editor_viewport_changed`)
"""

from __future__ import annotations

import asyncio
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import cv2
import numpy as np

from dag_nodes.base import BaseDagNode, DagBlackboard, NodeExecutionResult
from services import state


def analyze_word_wrap_frame(
    img_bgr: np.ndarray,
    *,
    gutter_top: int = 0,
    gutter_bottom: int = 0,
    prev_char_track_mode: bool = False,
    prev_tracked_line: int = 0,
    frontier_line: int = 0,
    dpi_factor: float = 1.0,
    max_dark_mode_luminance: float = 110.0,
    min_wrapped_content_rows: int = 3,
    wrap_visual_row_stride: int = 20,
    bottom_wrapped_extra_rows: int = 0,
    prev_img_bgr: Optional[np.ndarray] = None,
    require_visual_forward_progress: bool = True,
    frontier_regressed: bool = False,
) -> Dict[str, Any]:
    """
    Pure analysis helper classifying whether a frame is:
      - Normal guttered frame (no character tracking needed)
      - Guttered frame whose bottom line wraps past the bottom edge (enter character_tracking_mode)
      - Full 0-gutter wrapped continuation frame (remain in character_tracking_mode)
      - Invalid bright/Light-Mode/blank-white 0-gutter non-editor screen (reject -> route to Recovery R)
    """
    from ocr_engine import detect_line_wrap_state, editor_viewport_changed

    h, w = img_bgr.shape[:2]
    body_crop = cv2.cvtColor(
        img_bgr[int(h * 0.16):int(h * 0.84), int(w * 0.08):int(w * 0.92)],
        cv2.COLOR_BGR2GRAY,
    )
    body_lum = float(np.mean(body_crop)) if body_crop.size > 0 else 0.0
    body_std = float(np.std(body_crop)) if body_crop.size > 0 else 0.0

    # If gutter_eval flagged a monotonic frontier regression (e.g. a 0-gutter dark wrapped page
    # whose fallback probe hallucinated Ln 1..25 while frontier is at Ln 16,734), discard those
    # untrusted gutter numbers so we NEVER short-circuit the fast path or mislabel the frame!
    if frontier_regressed:
        gutter_top = 0
        gutter_bottom = 0

    # Fast path: healthy guttered page with no bottom wrap -> 0ms overhead!
    if (
        not frontier_regressed
        and gutter_top > 0
        and gutter_bottom >= gutter_top
        and bottom_wrapped_extra_rows <= 0
        and not prev_char_track_mode
    ):
        return {
            "status": "ok",
            "is_wrapped_continuation": False,
            "is_bottom_wrapped": False,
            "character_tracking_mode": False,
            "character_tracking_line": 0,
            "effective_top_line": gutter_top,
            "effective_bottom_line": gutter_bottom,
            "bottom_text_anchor": "",
            "target_top_text_anchor": "",
            "bottom_anchor_window": [],
            "recommended_visual_stride": 0,
            "visual_forward_progress": True,
            "bright_non_editor_rejected": False,
            "body_luminance": round(body_lum, 1),
            "body_std": round(body_std, 1),
        }

    # Bright / washed-out / blank-white 0-gutter guard: NEVER stamp as wrapped continuation!
    if gutter_top <= 0 and body_lum >= float(max_dark_mode_luminance):
        return {
            "status": "invalid_bright_non_editor",
            "is_wrapped_continuation": False,
            "is_bottom_wrapped": False,
            "character_tracking_mode": False,
            "character_tracking_line": 0,
            "effective_top_line": 0,
            "effective_bottom_line": 0,
            "bottom_text_anchor": "",
            "target_top_text_anchor": "",
            "bottom_anchor_window": [],
            "recommended_visual_stride": 0,
            "visual_forward_progress": False,
            "bright_non_editor_rejected": True,
            "body_luminance": round(body_lum, 1),
            "body_std": round(body_std, 1),
            "reason": (
                f"0 gutter numbers on bright/non-editor screen (lum={body_lum:.1f} >= {max_dark_mode_luminance}) — "
                f"cleared character_tracking_mode to prevent false wrapped capture"
            ),
        }

    wrap_info = detect_line_wrap_state(img_bgr, dpi_factor=dpi_factor)
    w_gutter_cnt = int(wrap_info.get("gutter_count", 0) or 0)
    w_content_rows = int(wrap_info.get("content_row_count", 0) or 0)
    is_bottom_wrapped = bool(wrap_info.get("is_bottom_wrapped", False) or bottom_wrapped_extra_rows > 0)
    is_wrapped_cont = bool(
        w_gutter_cnt == 0
        and w_content_rows >= int(min_wrapped_content_rows)
        and body_lum < float(max_dark_mode_luminance)
    )

    # Transition back out of character tracking if real gutter numbers reappeared near frontier
    if gutter_top > 0 and gutter_bottom >= gutter_top and w_gutter_cnt >= 2:
        is_wrapped_cont = False

    tracked_ln = int(
        prev_tracked_line
        or (gutter_bottom if gutter_bottom > 0 else 0)
        or frontier_line
        or 1
    )

    if is_wrapped_cont:
        next_ct_mode = True
        next_ct_line = tracked_ln
        eff_top = tracked_ln
        eff_bot = tracked_ln
    elif is_bottom_wrapped:
        next_ct_mode = True
        next_ct_line = int(gutter_bottom or tracked_ln)
        eff_top = int(gutter_top or tracked_ln)
        eff_bot = int(gutter_bottom or tracked_ln)
    else:
        next_ct_mode = False
        next_ct_line = 0
        eff_top = int(gutter_top)
        eff_bot = int(gutter_bottom)

    # Pixel-diff forward-progress verification between consecutive wrapped frames
    vp_changed = True
    vp_meta: Dict[str, Any] = {}
    if require_visual_forward_progress and is_wrapped_cont and prev_img_bgr is not None:
        vp_changed, vp_meta = editor_viewport_changed(prev_img_bgr, img_bgr)

    return {
        "status": "stalled_wrapped_viewport" if not vp_changed else "ok",
        "is_wrapped_continuation": is_wrapped_cont,
        "is_bottom_wrapped": is_bottom_wrapped,
        "character_tracking_mode": next_ct_mode,
        "character_tracking_line": next_ct_line,
        "effective_top_line": eff_top,
        "effective_bottom_line": eff_bot,
        "gutter_count": w_gutter_cnt,
        "content_row_count": w_content_rows,
        "bottom_text_anchor": str(wrap_info.get("bottom_text_anchor") or ""),
        "top_text_anchor": str(wrap_info.get("top_text_anchor") or ""),
        "target_top_text_anchor": str(wrap_info.get("target_top_text_anchor") or ""),
        "bottom_anchor_window": list(wrap_info.get("bottom_anchor_window") or []),
        "recommended_visual_stride": int(wrap_visual_row_stride) if next_ct_mode else 0,
        "visual_forward_progress": vp_changed,
        "viewport_diff_meta": vp_meta,
        "bright_non_editor_rejected": False,
        "body_luminance": round(body_lum, 1),
        "body_std": round(body_std, 1),
    }


class PartWrapAlignNode(BaseDagNode):
    id = "part_wrap_align"
    node_id = "part_wrap_align"
    step = "3"
    group = "part_capture_alignment"
    category = "part_capture_alignment"
    short_name = "Word-Wrap Alignment"
    title = "3. Word-Wrap Alignment"
    accent_color = "#f472b6"
    description = (
        "Dedicated non-gutter word-wrap & character-tracking alignment node. "
        "Tracks bottom/target text anchors on long wrapped lines, rejects bright "
        "non-editor 0-gutter screens, and verifies pixel-level forward progress."
    )
    default_position = {"x": 1700.0, "y": 140.0}
    default_config = {
        "enable_word_wrap_tracking": True,
        "wrap_visual_row_stride": 20,
        "max_dark_mode_luminance": 110.0,
        "min_wrapped_content_rows": 3,
        "require_visual_forward_progress": True,
    }
    config = default_config.copy()

    async def execute_core(self, blackboard: DagBlackboard) -> NodeExecutionResult:
        t0 = time.perf_counter()
        payload = dict(blackboard.payload or {})
        cfg = {**self.default_config, **(blackboard.config or self.get_config())}
        node_state = state.dag_state.setdefault("nodes", {}).setdefault(self.id, {})

        if not bool(cfg.get("enable_word_wrap_tracking", True)):
            dur_ms = max(1, int((time.perf_counter() - t0) * 1000))
            msg = "Word-Wrap Alignment disabled by config — passing through"
            node_state.update({
                "status": "completed",
                "is_active": False,
                "character_tracking_mode": False,
                "telemetry_insight": msg,
                "duration_ms": dur_ms,
                "finished_at": datetime.now().strftime("%H:%M:%S"),
            })
            return NodeExecutionResult(
                status="success",
                node_id=self.id,
                message=msg,
                data={"skipped": True, "character_tracking_mode": False},
                duration_ms=dur_ms,
            )

        img_bgr = blackboard.latest_frame_bgr
        if img_bgr is None and blackboard.current_image_bytes:
            img_bgr = cv2.imdecode(np.frombuffer(blackboard.current_image_bytes, np.uint8), cv2.IMREAD_COLOR)
        if img_bgr is None:
            img_path = blackboard.current_image_path or (state.FRAMES_DIR / "dag_node3_capture_temp.png")
            if img_path and Path(img_path).exists():
                img_bgr = cv2.imread(str(img_path), cv2.IMREAD_COLOR)

        if img_bgr is None:
            dur_ms = max(1, int((time.perf_counter() - t0) * 1000))
            msg = "No captured frame available for Word-Wrap Alignment"
            node_state.update({
                "status": "completed",
                "is_active": False,
                "character_tracking_mode": False,
                "telemetry_insight": msg,
                "duration_ms": dur_ms,
                "finished_at": datetime.now().strftime("%H:%M:%S"),
            })
            return NodeExecutionResult(
                status="success",
                node_id=self.id,
                message=msg,
                data={"character_tracking_mode": False},
                duration_ms=dur_ms,
            )

        gutter_top = int(payload.get("top_line") or blackboard.top_line or 0)
        gutter_bot = int(payload.get("bottom_line") or blackboard.bottom_line or 0)
        prev_ct = bool(
            blackboard.character_tracking_mode
            or state.orchestration_state.get("character_tracking_mode", False)
        )
        prev_ln = int(
            blackboard.character_tracking_line
            or state.orchestration_state.get("character_tracking_line")
            or 0
        )
        frontier = int(
            payload.get("frontier_line")
            or max(0, (state.get_next_expected_top_line(exclude_frame_id=blackboard.frame_id) or 1) - 1)
        )
        extra_rows = int(blackboard.metadata.get("bottom_wrapped_extra_rows") or payload.get("bottom_wrapped_extra_rows") or 0)
        gutter_eval_meta = blackboard.metadata.get("gutter_eval") if isinstance(blackboard.metadata.get("gutter_eval"), dict) else {}
        frontier_reg = bool(gutter_eval_meta.get("frontier_regressed") or payload.get("frontier_regressed"))

        res = await asyncio.to_thread(
            analyze_word_wrap_frame,
            img_bgr,
            gutter_top=gutter_top,
            gutter_bottom=gutter_bot,
            prev_char_track_mode=prev_ct,
            prev_tracked_line=prev_ln,
            frontier_line=frontier,
            dpi_factor=float(blackboard.dpi_factor or 1.0),
            max_dark_mode_luminance=float(cfg.get("max_dark_mode_luminance", 110.0)),
            min_wrapped_content_rows=int(cfg.get("min_wrapped_content_rows", 3)),
            wrap_visual_row_stride=int(cfg.get("wrap_visual_row_stride", 20)),
            bottom_wrapped_extra_rows=extra_rows,
            prev_img_bgr=blackboard.metadata.get("prev_frame_bgr"),
            require_visual_forward_progress=bool(cfg.get("require_visual_forward_progress", True)),
            frontier_regressed=frontier_reg,
        )

        dur_ms = max(1, int((time.perf_counter() - t0) * 1000))

        if res.get("bright_non_editor_rejected"):
            err_msg = str(res.get("reason") or "Bright non-editor 0-gutter screen rejected")
            state.orchestration_state["character_tracking_mode"] = False
            state.orchestration_state["character_tracking_line"] = 0
            node_state.update({
                "status": "error",
                "is_active": False,
                "character_tracking_mode": False,
                "bright_non_editor_rejected": True,
                "evaluator": "Word-Wrap & Character Tracking Evaluator",
                "telemetry_insight": err_msg,
                "error": err_msg,
                "duration_ms": dur_ms,
                "finished_at": datetime.now().strftime("%H:%M:%S"),
            })
            return NodeExecutionResult(
                status="error",
                node_id=self.id,
                message=err_msg,
                error=err_msg,
                data=res,
                duration_ms=dur_ms,
            )

        ct_mode = bool(res["character_tracking_mode"])
        ct_line = int(res["character_tracking_line"] or 0)
        is_wrap_cont = bool(res["is_wrapped_continuation"])

        blackboard.character_tracking_mode = ct_mode
        blackboard.character_tracking_line = ct_line
        blackboard.is_wrapped_continuation = is_wrap_cont
        if is_wrap_cont and ct_line > 0:
            blackboard.top_line = ct_line
            blackboard.bottom_line = ct_line

        state.orchestration_state["character_tracking_mode"] = ct_mode
        state.orchestration_state["character_tracking_line"] = ct_line
        state.orchestration_state["bottom_text_anchor"] = res.get("bottom_text_anchor", "")
        state.orchestration_state["top_text_anchor"] = res.get("top_text_anchor", "")
        state.orchestration_state["target_top_text_anchor"] = res.get("target_top_text_anchor", "")
        state.orchestration_state["bottom_anchor_window"] = res.get("bottom_anchor_window", [])
        state.orchestration_state["is_wrapped_page"] = bool(is_wrap_cont or res.get("is_bottom_wrapped"))

        if ct_mode:
            state.sync_alignment_gutter_lines(
                int(res["effective_top_line"] or ct_line or 1),
                int(res["effective_bottom_line"] or ct_line or 1),
                character_tracking_mode=True,
                anchor_preview=res.get("bottom_text_anchor", ""),
            )
            msg = (
                f"CharTrack active on wrapped Ln {ct_line} "
                f"({'0-gutter continuation' if is_wrap_cont else 'bottom-wrapped'}, "
                f"stride={res['recommended_visual_stride']} rows · {dur_ms}ms)"
            )
        else:
            msg = f"No word-wrap spillover · gutter L{gutter_top}–L{gutter_bot} clean ({dur_ms}ms)"

        node_state.update({
            "status": "completed",
            "is_active": False,
            "character_tracking_mode": ct_mode,
            "character_tracking_line": ct_line,
            "is_wrapped_continuation": is_wrap_cont,
            "is_bottom_wrapped": bool(res.get("is_bottom_wrapped")),
            "bottom_text_anchor": res.get("bottom_text_anchor", ""),
            "target_top_text_anchor": res.get("target_top_text_anchor", ""),
            "recommended_visual_stride": res.get("recommended_visual_stride", 0),
            "visual_forward_progress": res.get("visual_forward_progress", True),
            "evaluator": "Word-Wrap & Character Tracking Evaluator",
            "telemetry_insight": msg,
            "error": None,
            "duration_ms": dur_ms,
            "finished_at": datetime.now().strftime("%H:%M:%S"),
        })

        return NodeExecutionResult(
            status="success",
            node_id=self.id,
            message=msg,
            top_line=int(res["effective_top_line"]) if res["effective_top_line"] > 0 else None,
            bottom_line=int(res["effective_bottom_line"]) if res["effective_bottom_line"] > 0 else None,
            data=res,
            duration_ms=dur_ms,
        )


WrapAlignNode = PartWrapAlignNode
