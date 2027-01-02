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
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np

from dag_nodes.base import BaseDagNode, DagBlackboard, NodeExecutionResult
from services import state


def clamp_tracked_wrap_line(
    candidate_line: int,
    *,
    target_total_lines: int = 0,
    fallback_line: int = 0,
) -> int:
    """
    Prevents cross-part frontier leaks (such as Part 8's Ln 1078 leaking onto Part 7's 909-line file)
    by strictly clamping any zero-gutter tracked line to `[1, target_total_lines]` when known.
    """
    cand = int(candidate_line or 0)
    fb = int(fallback_line or 0)
    tgt = int(target_total_lines or 0)
    if tgt > 0:
        if 1 <= cand <= tgt:
            return cand
        if 1 <= fb <= tgt:
            return fb
        return tgt
    return max(1, cand or fb or 1)


def enrich_frames_with_wrap_telemetry(
    frames: List[Dict[str, Any]],
    *,
    target_total_lines: int = 0,
    declared_part_chars: int = 0,
    avg_chars_per_wrap_page: int = 1750,
    default_overlap_up_arrows: int = 2,
    default_visual_rows_per_pd: int = 20,
) -> List[Dict[str, Any]]:
    """
    Enriches an ordered sequence of captured frames with deterministic zero-gutter wrap telemetry
    (`parent_line`, `wrap_subpage`, `pd_from_parent`, `pd_from_top`, `gutter_badge`, `top_pd_badge`,
    estimated character offset, and text anchors) ONLY for frames that have NO visible gutter line
    numbers (`is_zero_gutter == True`). Normal guttered frames keep `wrap_telemetry = None`.

    Works seamlessly for BOTH newly captured frames (preserving persisted anchors/counts) AND
    historical wrap frames already stored in SQLite (e.g. Part 7's 579 wrapped Line 631 frames).
    """
    if not frames:
        return frames

    tgt = max(0, int(target_total_lines or 0))
    decl_chars = max(0, int(declared_part_chars or 0))

    last_gutter_line = 0
    cumulative_pd = 0
    per_parent_wrap_count: Dict[int, int] = {}
    per_parent_vrows: Dict[int, int] = {}
    prev_top_bot: Optional[Tuple[int, int]] = None

    for idx, f in enumerate(frames):
        if not isinstance(f, dict):
            continue
        if idx > 0:
            cumulative_pd += 1

        fid = str(f.get("frame_id") or "")
        top_ln = int(f.get("top_line") or 0)
        bot_ln = int(f.get("bottom_line") or 0)
        existing_wt = f.get("wrap_telemetry") if isinstance(f.get("wrap_telemetry"), dict) else None

        is_zero_gutter = bool(
            (existing_wt and existing_wt.get("is_zero_gutter"))
            or f.get("is_wrapped_continuation")
            or ("_wrap" in fid.lower())
            or (
                top_ln > 0
                and top_ln == bot_ln
                and (
                    (prev_top_bot is not None and prev_top_bot[1] >= top_ln)
                    or (tgt > 0 and top_ln > tgt)
                )
            )
        )

        if not is_zero_gutter:
            if bot_ln > 0 and (tgt <= 0 or bot_ln <= tgt):
                last_gutter_line = bot_ln
            elif top_ln > 0 and (tgt <= 0 or top_ln <= tgt):
                last_gutter_line = top_ln
            f["wrap_telemetry"] = None
            prev_top_bot = (top_ln, bot_ln)
            continue

        # Zero-gutter wrapped continuation frame
        raw_parent = int((existing_wt or {}).get("parent_line") or top_ln or last_gutter_line or 1)
        clamped_parent = clamp_tracked_wrap_line(
            raw_parent,
            target_total_lines=tgt,
            fallback_line=last_gutter_line,
        )
        line_was_clamped = bool(tgt > 0 and raw_parent > tgt)

        # Track per-parent continuation count monotonically so a 1-frame transient gutter blip
        # inside a 500+ page wrapped line (like Part 7 Line 631) never resets PD back to 1!
        next_subpage = per_parent_wrap_count.get(clamped_parent, 0) + 1
        next_vrows = per_parent_vrows.get(clamped_parent, 0) + default_visual_rows_per_pd
        eff_subpage = int((existing_wt or {}).get("wrap_subpage") or next_subpage)
        eff_pd_parent = int((existing_wt or {}).get("pd_from_parent") or eff_subpage)
        eff_pd_top = int((existing_wt or {}).get("pd_from_top") or cumulative_pd or eff_pd_parent)
        eff_vrows = int((existing_wt or {}).get("visual_rows_from_parent") or next_vrows)
        per_parent_wrap_count[clamped_parent] = max(next_subpage, eff_subpage)
        per_parent_vrows[clamped_parent] = max(next_vrows, eff_vrows)
        eff_step_unit = str((existing_wt or {}).get("step_unit") or "PD")
        eff_overlap_up = int((existing_wt or {}).get("overlap_up_arrows") if (existing_wt and existing_wt.get("overlap_up_arrows") is not None) else default_overlap_up_arrows)
        est_chars = int((existing_wt or {}).get("est_chars_offset") or (existing_wt or {}).get("est_char_end") or (eff_subpage * avg_chars_per_wrap_page))
        est_char_start = int((existing_wt or {}).get("est_char_start") or max(0, est_chars - avg_chars_per_wrap_page))
        est_char_end = int((existing_wt or {}).get("est_char_end") or est_chars)

        f["is_wrapped_continuation"] = True
        f["wrap_telemetry"] = {
            "is_zero_gutter": True,
            "parent_line": clamped_parent,
            "raw_top_line": top_ln,
            "line_clamped_from_leak": line_was_clamped,
            "wrap_subpage": eff_subpage,
            "pd_from_parent": eff_pd_parent,
            "pd_from_top": eff_pd_top,
            "visual_rows_from_parent": eff_vrows,
            "step_unit": eff_step_unit,
            "overlap_up_arrows": eff_overlap_up,
            "top_text_anchor": str((existing_wt or {}).get("top_text_anchor") or ""),
            "bottom_text_anchor": str((existing_wt or {}).get("bottom_text_anchor") or ""),
            "target_top_text_anchor": str((existing_wt or {}).get("target_top_text_anchor") or ""),
            "est_chars_offset": est_chars,
            "est_char_start": est_char_start,
            "est_char_end": est_char_end,
            "line_expected_chars": int((existing_wt or {}).get("line_expected_chars") or 0),
            "declared_part_chars": int((existing_wt or {}).get("declared_part_chars") or decl_chars),
            "file_name": str((existing_wt or {}).get("file_name") or ""),
            "stitch_overlap_rows": (existing_wt or {}).get("stitch_overlap_rows"),
            "baked_in_image": bool((existing_wt or {}).get("baked_in_image", False)),
            "gutter_badge": f"L{clamped_parent}+PD{eff_pd_parent}",
            "top_pd_badge": f"PD{eff_pd_top}",
        }
        prev_top_bot = (top_ln, bot_ln)

    return frames


def analyze_word_wrap_frame(
    img_bgr: np.ndarray,
    *,
    gutter_top: int = 0,
    gutter_bottom: int = 0,
    prev_char_track_mode: bool = False,
    prev_tracked_line: int = 0,
    frontier_line: int = 0,
    target_total_lines: int = 0,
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
    # Only enter character-tracking PageDown mode from a guttered page when the bottom line genuinely
    # wraps across multiple continuation rows (`>= 3` extra rows, or `detect_line_wrap_state` confirms
    # multi-row bottom wrap). A single wrapped row on a normal guttered page is handled accurately by
    # calibrated gutter scrolling (`next_top_visual_row_idx`) without risking PageDown overshoots!
    is_bottom_wrapped = bool(
        (bottom_wrapped_extra_rows >= 3)
        or (wrap_info.get("is_bottom_wrapped", False) and (w_gutter_cnt < 2 or bottom_wrapped_extra_rows >= 2))
    )
    # If `probe_map_gutter_bounds_fast` ALREADY detected trusted non-regressed gutter bounds
    # (e.g. Page 1 L1..L7 where Line 7 is a huge base64 wrap), NEVER misclassify this guttered
    # frame as a 0-gutter `is_wrapped_continuation` (which would stamp over Lines 1..7 and lose L1..L6)!
    has_trusted_gutter = bool(not frontier_regressed and gutter_top > 0 and gutter_bottom >= gutter_top)
    is_wrapped_cont = bool(
        not has_trusted_gutter
        and w_gutter_cnt == 0
        and w_content_rows >= int(min_wrapped_content_rows)
        and body_lum < float(max_dark_mode_luminance)
    )

    # Transition back out of character tracking if real gutter numbers reappeared near frontier
    if has_trusted_gutter and w_gutter_cnt >= 2:
        is_wrapped_cont = False

    raw_tracked_ln = int(
        prev_tracked_line
        or (gutter_bottom if gutter_bottom > 0 else 0)
        or frontier_line
        or 1
    )
    tracked_ln = clamp_tracked_wrap_line(
        raw_tracked_ln,
        target_total_lines=target_total_lines,
        fallback_line=(gutter_bottom if gutter_bottom > 0 else frontier_line),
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
        "visual_row_texts": [
            str(r.get("text") or "").strip()
            for r in (wrap_info.get("content_rows") or [])
            if str(r.get("text") or "").strip()
        ],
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
        "wrap_step_mode": "pagedown_safe",
        "wrap_pagedown_overlap_up_arrows": 5,
        "wrap_visual_row_stride": 18,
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

        active_proj = state.latest_telemetry or {}
        tgt_lines = int(
            payload.get("target_total_lines")
            or active_proj.get("target_total_lines")
            or 0
        )

        res = await asyncio.to_thread(
            analyze_word_wrap_frame,
            img_bgr,
            gutter_top=gutter_top,
            gutter_bottom=gutter_bot,
            prev_char_track_mode=prev_ct,
            prev_tracked_line=prev_ln,
            frontier_line=frontier,
            target_total_lines=tgt_lines,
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
