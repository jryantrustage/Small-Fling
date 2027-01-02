"""
Standalone DAG Node (G3 · Step 4): Gap Backtrack / Zero-Skip Guard (`part_gap_backtrack`)

Mandatory zero-skip navigation guard placed between Gutter/Word-Wrap Alignment and
Flip Page (`arrow_down`). Whenever ANY gutter line number (`cur_top > frontier_line + 1`,
including when transitioning out of `character_tracking_mode`) OR ANY word-wrap text
reference point (`bottom_text_anchor + 1`) is skipped:
  1. Immediately HALTS forward progress (never saves a gapped frame, never advances).
  2. Executes closed-loop Up-Arrow / PageUp / anchor-lock backtracking until the skipped
     line number or word-wrap reference point is accurately restored at the top of the
     viewport (`cur_top <= frontier_line + 1` or `target_top_row_idx >= 0`).
  3. Refuses to proceed (fails closed with `blocked=True`) if the skip cannot be closed.
"""

from __future__ import annotations

import asyncio
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Awaitable, Callable, Dict, List, Optional, Tuple

import cv2
import numpy as np

from dag_nodes.base import BaseDagNode, DagBlackboard, NodeExecutionResult
from dag_nodes.part_gutter_align_node import compute_visual_rows_to_target
from services import state


async def execute_gutter_gap_backtrack(
    *,
    frontier_line: int,
    cur_top: int,
    cur_safe_bot: int,
    cur_bot: int,
    cur_snap: bytes,
    cur_img: np.ndarray,
    cur_probe: Dict[str, Any],
    target_overlap: int,
    visible_visual_rows: int,
    caret_pos: str,
    target_total_lines: int,
    max_up_arrow_attempts: int,
    use_page_up_for_large_gaps: bool,
    dispatch_arrows_fn: Callable[[int], Awaitable[None]],
    wait_settle_fn: Callable[[Optional[np.ndarray]], Awaitable[Tuple[Optional[bytes], Optional[np.ndarray], bool]]],
    probe_frame_fn: Callable[[bytes, str], Awaitable[Dict[str, Any]]],
    navigate_to_target_fn: Callable[..., Awaitable[Dict[str, Any]]],
    dispatch_page_up_fn: Optional[Callable[[int], Awaitable[None]]] = None,
    actions_log: Optional[List[str]] = None,
    was_in_wrap: bool = False,
) -> Dict[str, Any]:
    """
    Closed-loop zero-skip backtrack for skipped gutter lines (`cur_top > frontier_line + 1`).

    Uses caret-aware Up-Arrow bursts (and PageUp for large multi-screen skips), gentle
    Down-Arrow trim if it overshoots upward (or backs into a 0-gutter wrapped tail when
    `was_in_wrap=True`), and escalates to `navigate_to_target_top_line` if needed (never
    rewinding above `frontier_line` via Ctrl+Home when exiting a wrapped line).
    Strictly verifies `_is_zero_gap_valid` (`0 < rep_top <= frontier_line + 1` AND
    `rep_bot > frontier_line`) before succeeding.
    """
    t0 = time.perf_counter()
    gap_lo = frontier_line + 1
    gap_hi = max(gap_lo, cur_top - 1)
    # When exiting a multi-page wrapped line (`was_in_wrap=True`), aim strictly for `frontier_line + 1`
    # (never `frontier_line - target_overlap`, which lies 40+ wrapped pages above!).
    rep_target = (frontier_line + 1) if was_in_wrap else max(1, frontier_line + 1 - max(0, int(target_overlap)))
    rep_top, rep_sbot, rep_bot = int(cur_top), int(cur_safe_bot), int(cur_bot)
    last_seen_gutter_top = int(cur_top) if int(cur_top) > 0 else 0
    rep_snap, rep_img, rep_probe = cur_snap, cur_img, cur_probe
    rep_caret = str((rep_probe or {}).get("caret_zone") or caret_pos or "bottom")
    rep_caret_idx = (rep_probe or {}).get("caret_row_idx")
    repositioned_ok = False
    attempts_used = 0
    up_arrows_total = 0
    page_ups_used = 0
    escalated_target_nav = False
    eff_vr = max(12, int(visible_visual_rows or 22))
    max_att = max(1, int(max_up_arrow_attempts or 8))

    def _is_zero_gap_valid(t_ln: int, sb_ln: int, b_ln: int) -> bool:
        return bool(
            t_ln > 0
            and t_ln <= frontier_line + 1
            and (
                sb_ln > frontier_line
                or b_ln > frontier_line
                or (target_total_lines > 0 and b_ln >= target_total_lines)
            )
        )

    def _is_aligned(t_ln: int, sb_ln: int, b_ln: int, *, strict_top: bool = False) -> bool:
        if not _is_zero_gap_valid(t_ln, sb_ln, b_ln):
            return False
        if not strict_top:
            return True
        if target_total_lines > 0 and b_ln >= max(1, target_total_lines - 2):
            return True
        # Precision placement: place `prev_safe_bottom + 1` (`rep_target`) cleanly on the very top line (0..1 line cushion)
        return bool(t_ln >= max(1, rep_target - 1))

    last_valid_snapshot: Optional[Tuple[bytes, np.ndarray, Dict[str, Any], int, int, int, str]] = None

    for att in range(1, max_att + 1):
        if _is_zero_gap_valid(rep_top, rep_sbot, rep_bot):
            last_valid_snapshot = (rep_snap, rep_img, rep_probe, rep_top, rep_sbot, rep_bot, rep_caret)
        if _is_aligned(rep_top, rep_sbot, rep_bot, strict_top=(att < max_att)):
            repositioned_ok = True
            break
        attempts_used = att

        if rep_top > 0:
            last_seen_gutter_top = rep_top

        # Fix #93: ONLY reverse gently downward on a 0-gutter screen (`rep_top <= 0 and was_in_wrap`)
        # when we were ACTUALLY right next to `frontier_line` (`last_seen_gutter_top <= frontier_line + 3`)!
        # If `last_seen_gutter_top > frontier_line + 3` (e.g. EOF `L13523` vs frontier `L13470` separated
        # by intervening 70KB wrapped Base64 lines `L13483..L13522`), hitting a 0-gutter screen means we
        # entered an INTERVENING wrapped line — keep climbing UPWARD (with PageUp!) instead of ping-ponging!
        _in_own_frontier_wrap = bool(
            rep_top <= 0
            and was_in_wrap
            and (last_seen_gutter_top <= 0 or last_seen_gutter_top <= frontier_line + 3)
        )
        if _in_own_frontier_wrap:
            # Backed upward into the 0-gutter tail of the long wrapped line (`frontier_line`)!
            # Reverse GENTLY DOWNWARD so we step right back out onto `frontier_line + 1` instead of
            # climbing 40+ pages further up into the wrapped blob!
            step_dn_wrap = 8 if rep_caret == "top" else 5
            if rep_caret == "top":
                step_dn_wrap = max(8, min(eff_vr + 4, 24))
            await dispatch_arrows_fn(step_dn_wrap)
            rep_caret = "bottom"
            rep_caret_idx = None
        elif rep_top > frontier_line + 1 or rep_top <= 0:
            _eff_above = rep_top if rep_top > 0 else max(last_seen_gutter_top, frontier_line + 2)
            lines_up = max(1, (_eff_above - rep_target) if _eff_above > rep_target else max(4, gap_hi - gap_lo + 2))
            gmap_r = (rep_probe or {}).get("gutter_map") or []
            avg_rpl = 1.05
            if len(gmap_r) >= 2 and int(gmap_r[-1][1]) > int(gmap_r[0][1]):
                p_y = max(8.0, float((rep_probe or {}).get("pitch_y") or 27.0))
                avg_rpl = max(
                    1.0,
                    min(
                        2.2,
                        ((float(gmap_r[-1][0]) - float(gmap_r[0][0])) / p_y)
                        / float(int(gmap_r[-1][1]) - int(gmap_r[0][1])),
                    ),
                )
            vis_up = max(1, int(round(lines_up * avg_rpl)))
            _far_intervening_wrap = bool(
                was_in_wrap
                and (last_seen_gutter_top > frontier_line + 5)
                and (rep_top <= 0 or lines_up > eff_vr)
            )
            if use_page_up_for_large_gaps and dispatch_page_up_fn is not None and (
                (lines_up > eff_vr * 2 and not was_in_wrap) or _far_intervening_wrap
            ):
                pg_ups = max(2 if _far_intervening_wrap else 1, min(8, max(2, lines_up // max(12, eff_vr))))
                await dispatch_page_up_fn(pg_ups)
                page_ups_used += pg_ups
                rep_caret = "top"
                rep_caret_idx = None
            else:
                if rep_caret_idx is not None:
                    up_trav = int(rep_caret_idx)
                elif rep_caret == "bottom":
                    up_trav = max(0, eff_vr - 1)
                elif rep_caret == "middle":
                    up_trav = max(0, eff_vr // 2)
                else:
                    up_trav = 0
                step_cap = 26 if was_in_wrap else 70
                step_up = max(1, min(step_cap, vis_up + up_trav))
                await dispatch_arrows_fn(-step_up)
                up_arrows_total += step_up
                rep_caret = "top"
                rep_caret_idx = None
        else:
            # Backed up above `rep_target` (`rep_top < rep_target - 1`) — trim gently downward to place
            # `prev_safe_bottom + 1` cleanly at visual row 0 without re-skipping!
            lines_dn = max(1, rep_target - max(1, rep_top))
            vis_dn = compute_visual_rows_to_target(rep_probe or {}, rep_target, fallback_rows=lines_dn)
            if rep_caret_idx is not None:
                dn_trav = max(0, (eff_vr - 1) - int(rep_caret_idx))
            elif rep_caret == "top":
                dn_trav = max(0, eff_vr - 1)
            elif rep_caret == "middle":
                dn_trav = max(0, eff_vr // 2)
            else:
                dn_trav = 0
            # Keep 1-row conservative cushion on downward trim so we don't oscillate back into a gap
            step_dn = max(1, min(60, vis_dn + dn_trav - (1 if vis_dn >= 3 else 0)))
            await dispatch_arrows_fn(step_dn)
            rep_caret = "bottom"
            rep_caret_idx = None

        ns, ni, _ = await wait_settle_fn(rep_img)
        if not ns or ni is None:
            break
        rep_snap, rep_img = ns, ni
        rep_probe = await probe_frame_fn(rep_snap, f"g3_bt_{att}")
        rep_top = int(rep_probe.get("top_line") or 0)
        rep_sbot = int(rep_probe.get("safe_bottom_line") or rep_probe.get("bottom_line") or 0)
        rep_bot = int(rep_probe.get("bottom_line") or rep_sbot)
        if rep_probe.get("caret_zone"):
            rep_caret = str(rep_probe["caret_zone"])
        rep_caret_idx = rep_probe.get("caret_row_idx")

    if not repositioned_ok and _is_zero_gap_valid(rep_top, rep_sbot, rep_bot):
        repositioned_ok = True
    elif not repositioned_ok and last_valid_snapshot is not None:
        # Never discard a verified zero-gap frame if the final precision down-trim slightly overshot!
        rep_snap, rep_img, rep_probe, rep_top, rep_sbot, rep_bot, rep_caret = last_valid_snapshot
        repositioned_ok = True

    # NEVER escalate to Ctrl+Home / `navigate_to_target_fn` when exiting a wrapped line
    # with a small local skip (`last_seen_gutter_top <= frontier_line + 5`), because jumping
    # back to Line 1 discards 40+ pages of wrapped progress! However, if we overshot far past
    # `frontier_line` across intervening wrapped lines (`last_seen_gutter_top > frontier_line + 5`,
    # e.g. EOF `L13523` vs `L13470`), escalate to `navigate_to_target_fn` so we never deadlock!
    if not repositioned_ok and (not was_in_wrap or last_seen_gutter_top > frontier_line + 5):
        escalated_target_nav = True
        nav_r = await navigate_to_target_fn(
            target_top=rep_target,
            current_top=rep_top or None,
            current_bottom=rep_bot or None,
            lines_per_page=eff_vr,
            use_page_keys=True,
            max_attempts=8,
            caller_node="part_gap_backtrack",
        )
        nav_snap = (nav_r or {}).get("snapshot_bytes")
        if nav_snap:
            nav_img = cv2.imdecode(np.frombuffer(nav_snap, np.uint8), cv2.IMREAD_COLOR)
            if nav_img is not None:
                rep_snap, rep_img = nav_snap, nav_img
                rep_probe = await probe_frame_fn(rep_snap, "g3_bt_nav")
                rep_top = int(rep_probe.get("top_line") or nav_r.get("actual_top") or 0)
                rep_sbot = int(
                    rep_probe.get("safe_bottom_line")
                    or rep_probe.get("bottom_line")
                    or nav_r.get("actual_bottom")
                    or 0
                )
                rep_bot = int(rep_probe.get("bottom_line") or rep_sbot)
                if rep_probe.get("caret_zone"):
                    rep_caret = str(rep_probe["caret_zone"])
                repositioned_ok = _is_zero_gap_valid(rep_top, rep_sbot, rep_bot)

    recovered = bool(repositioned_ok and _is_zero_gap_valid(rep_top, rep_sbot, rep_bot))
    dur_ms = max(1, int((time.perf_counter() - t0) * 1000))
    if recovered:
        msg = (
            f"[G3 Gap Backtrack] Recovered skipped L{gap_lo}..L{gap_hi} -> L{rep_top}..L{rep_sbot} "
            f"(target L{rep_target}, attempts={attempts_used}, up_arrows={up_arrows_total}"
            f"{f', page_ups={page_ups_used}' if page_ups_used else ''}"
            f"{', target_nav=yes' if escalated_target_nav else ''} · {dur_ms}ms)"
        )
    else:
        unclosed_hi = max(gap_lo, (rep_top - 1) if rep_top > gap_lo else gap_hi)
        msg = (
            f"[G3 Gap Backtrack] BLOCKED ⛔ Refusing to advance or save frame: skipped lines "
            f"L{gap_lo}..L{unclosed_hi} could not be recovered after {attempts_used} Up-Arrow attempts"
            f"{' + target nav' if escalated_target_nav else ''} (frontier=Ln {frontier_line}, landed=Ln {rep_top or '?'})"
        )
    if actions_log is not None:
        actions_log.append(msg)

    return {
        "recovered": recovered,
        "blocked": not recovered,
        "mode": "gutter_skip",
        "gap_range": [gap_lo, max(gap_lo, (rep_top - 1) if (not recovered and rep_top > gap_lo) else gap_hi)],
        "target_top": rep_target,
        "snap": rep_snap,
        "img": rep_img,
        "probe": rep_probe,
        "top_line": rep_top,
        "safe_bottom_line": rep_sbot,
        "bottom_line": rep_bot,
        "caret_pos": rep_caret,
        "attempts": attempts_used,
        "up_arrows_total": up_arrows_total,
        "page_ups_used": page_ups_used,
        "escalated_target_nav": escalated_target_nav,
        "duration_ms": dur_ms,
        "stop_reason": "" if recovered else f"unclosed_capture_gap_L{gap_lo}_to_L{max(gap_lo, (rep_top - 1) if rep_top > gap_lo else gap_hi)}",
        "message": msg,
    }


async def execute_wrap_anchor_backtrack(
    *,
    parent_line: int,
    pd_from_parent: int,
    cur_snap: bytes,
    cur_img: np.ndarray,
    prev_bottom_anchor: str,
    prev_target_top_anchor: str,
    prev_anchor_window: List[str],
    initial_loc: Dict[str, Any],
    visible_visual_rows: int,
    caret_pos: str,
    wrap_pd_overlap_up: int,
    dpi_factor: float,
    max_wrap_attempts: int,
    dispatch_arrows_fn: Callable[[int], Awaitable[None]],
    wait_settle_fn: Callable[[Optional[np.ndarray]], Awaitable[Tuple[Optional[bytes], Optional[np.ndarray], bool]]],
    locate_anchor_fn: Callable[..., Dict[str, Any]],
    replay_wrap_fn: Optional[Callable[[], Awaitable[Dict[str, Any]]]] = None,
    actions_log: Optional[List[str]] = None,
    prev_top_anchor: str = "",
) -> Dict[str, Any]:
    """
    Closed-loop bidirectional zero-skip backtrack for skipped 0-gutter word-wrap reference points
    (`bottom_text_anchor + 1` shifted above row 0 or missing after a wrapped page flip).

    Rolls back via bounded Up-Arrows (reversing Down if an upward leap overshoots past
    `prev_top_anchor` or puts `target_top_row_idx >= 18`, plus `navigate_to_wrap_position` replay)
    until `locate_character_anchor_row` verifies `found=True` and `0 <= target_top_row_idx <= 16`.
    """
    t0 = time.perf_counter()
    eff_vr = max(12, int(visible_visual_rows or 22))
    max_att = max(8, int(max_wrap_attempts or 8))
    w_snap, w_img = cur_snap, cur_img
    w_caret = caret_pos or "bottom"
    loc_w = dict(initial_loc or {})
    w_found = bool(loc_w.get("found"))
    w_k = int(loc_w.get("target_top_row_idx") or 0) if loc_w.get("target_top_row_idx") is not None else -1
    w_aligned = False
    attempts_used = 0
    up_arrows_total = 0
    replayed_wrap = False
    overshot_upward = False
    # CRITICAL DIRECTION CHECK BEFORE ATTEMPT 1:
    # When `not w_found` on the initial frame, NEVER blindly assume downward overshoot!
    # If `prev_top_anchor` is STILL visible on `w_img` (e.g. row 0..18), then `prev_bottom_anchor`
    # is BELOW the bottom of the screen (row >= 24) — we UNDERSHOT and must step DOWN, not UP!
    if (not w_found) and prev_top_anchor and len(prev_top_anchor.strip()) >= 8:
        loc_top0 = await asyncio.to_thread(
            locate_anchor_fn,
            w_img,
            "",
            prev_top_anchor,
            [],
            dpi_factor=dpi_factor,
        )
        if loc_top0 and loc_top0.get("found"):
            overshot_upward = True
            if actions_log is not None:
                actions_log.append(
                    f"[G3 Gap Backtrack] Initial frame still shows prev_top_anchor at row {loc_top0.get('target_top_row_idx')} — stepping DOWN toward bottom_text+1"
                )

    for att in range(1, max_att + 1):
        attempts_used = att
        if overshot_upward or (w_found and w_k >= 18):
            # Previous frame is ABOVE `prev_bottom_anchor` (undershot or climbed too high) -> step DOWN!
            down_rows = max(6, min(14, (w_k - 2) if (w_found and w_k >= 18) else 12))
            down_trav = (eff_vr - 2) if w_caret != "bottom" else 0
            step_dn = max(4, min(36, down_rows + down_trav))
            await dispatch_arrows_fn(step_dn)
            w_caret = "bottom"
            overshot_upward = False
        else:
            up_rows = (
                max(3, min(10, abs(w_k) + 2))
                if (w_found and w_k < 0)
                else max(4, min(10, int(wrap_pd_overlap_up) + 3))
            )
            # Keep initial caret traversal bounded so one leap never jumps clean over the 24-row viewport!
            up_trav = min(14, max(6, eff_vr - 8)) if (att == 1 and w_caret == "bottom") else 0
            step_up = max(1, min(24, up_rows + up_trav))
            await dispatch_arrows_fn(-step_up)
            up_arrows_total += step_up
            w_caret = "top"

        ws_n, wi_n, _ = await wait_settle_fn(w_img)
        if not ws_n or wi_n is None:
            break
        w_snap, w_img = ws_n, wi_n
        loc_w = await asyncio.to_thread(
            locate_anchor_fn,
            w_img,
            prev_bottom_anchor,
            prev_target_top_anchor,
            prev_anchor_window,
            dpi_factor=dpi_factor,
        )
        w_found = bool(loc_w.get("found"))
        w_k = int(loc_w.get("target_top_row_idx") or 0) if loc_w.get("target_top_row_idx") is not None else -1
        if w_found and 0 <= w_k <= 17:
            w_aligned = True
            break
        if not w_found and prev_top_anchor and len(prev_top_anchor.strip()) >= 8:
            # Check if we climbed up into the previous frame's top anchor -> need to step DOWN!
            loc_top = await asyncio.to_thread(
                locate_anchor_fn,
                w_img,
                "",
                prev_top_anchor,
                [],
                dpi_factor=dpi_factor,
            )
            if loc_top and loc_top.get("found"):
                overshot_upward = True

    # Optional escalation: replay `L<parent_line>+PD<pd_from_parent>` with full anchor-window lock
    if not w_aligned and replay_wrap_fn is not None and parent_line > 0 and pd_from_parent > 0:
        replayed_wrap = True
        try:
            rep_w = await replay_wrap_fn()
            rep_bytes = (rep_w or {}).get("snapshot_bytes")
            if rep_w and rep_w.get("status") == "ok" and rep_bytes:
                rep_im = cv2.imdecode(np.frombuffer(rep_bytes, np.uint8), cv2.IMREAD_COLOR)
                if rep_im is not None:
                    w_snap, w_img = rep_bytes, rep_im
                    w_caret = "bottom"
                    for _post_try in range(5):
                        loc_r = await asyncio.to_thread(
                            locate_anchor_fn,
                            w_img,
                            prev_bottom_anchor,
                            prev_target_top_anchor,
                            prev_anchor_window,
                            dpi_factor=dpi_factor,
                        )
                        r_found = bool(loc_r.get("found"))
                        r_k = int(loc_r.get("target_top_row_idx") or 0) if loc_r.get("target_top_row_idx") is not None else -1
                        if r_found and 0 <= r_k <= 17:
                            loc_w = loc_r
                            w_found = True
                            w_k = r_k
                            w_aligned = True
                            break
                        # Gently nudge Up if overshot, or Down if undershot past row 17
                        nudge = min(12, r_k - 2) if (r_found and r_k >= 18) else -max(6, min(14, abs(r_k) + 4 if r_found else 12))
                        await dispatch_arrows_fn(nudge)
                        if nudge < 0:
                            up_arrows_total += abs(nudge)
                            w_caret = "top"
                        else:
                            w_caret = "bottom"
                        rs_n, ri_n, _ = await wait_settle_fn(w_img)
                        if not rs_n or ri_n is None:
                            break
                        w_snap, w_img = rs_n, ri_n
        except Exception:
            pass

    dur_ms = max(1, int((time.perf_counter() - t0) * 1000))
    if w_aligned:
        msg = (
            f"[G3 Gap Backtrack] Rolled back text overshoot -> bottom_text+1 aligned at row {w_k} "
            f"(L{parent_line}+PD{pd_from_parent + 1}, attempts={attempts_used}, up_arrows={up_arrows_total}"
            f"{', wrap_replay=yes' if replayed_wrap else ''} · {dur_ms}ms)"
        )
    else:
        msg = (
            f"[G3 Gap Backtrack] BLOCKED ⛔ Refusing to advance or save wrapped frame: "
            f"previous bottom_text+1 reference point could not be recovered after {attempts_used} Up-Arrow attempts "
            f"(L{parent_line}+PD{pd_from_parent + 1})"
        )
    if actions_log is not None:
        actions_log.append(msg)

    return {
        "recovered": w_aligned,
        "blocked": not w_aligned,
        "mode": "wrap_anchor_skip",
        "snap": w_snap,
        "img": w_img,
        "caret_pos": w_caret,
        "target_top_row_idx": w_k,
        "anchor_found": w_found,
        "attempts": attempts_used,
        "up_arrows_total": up_arrows_total,
        "replayed_wrap": replayed_wrap,
        "duration_ms": dur_ms,
        "stop_reason": "" if w_aligned else f"unclosed_wrap_text_gap_L{parent_line}_PD{pd_from_parent + 1}",
        "message": msg,
    }


class PartGapBacktrackNode(BaseDagNode):
    id = "part_gap_backtrack"
    node_id = "part_gap_backtrack"
    step = "4"
    group = "part_capture_alignment"
    category = "part_capture_alignment"
    short_name = "Gap Backtrack"
    title = "4. Gap Backtrack (Zero-Skip Guard)"
    accent_color = "#f59e0b"
    description = (
        "Mandatory zero-skip backtrack node: whenever ANY gutter line number "
        "(cur_top > frontier + 1, including when exiting word-wrap mode) OR word-wrap "
        "reference point (bottom_text_anchor + 1) is skipped, halts forward capture "
        "and navigates back via Up-Arrows / PageUp / anchor-lock until 0-skip alignment "
        "is verified — refusing to save or proceed if unrecovered."
    )
    default_position = {"x": 1880.0, "y": 140.0}
    default_config = {
        "max_up_arrow_attempts": 10,
        "use_page_up_for_large_gaps": True,
        "max_wrap_backtrack_attempts": 5,
        "escalate_wrap_replay": True,
        "halt_on_unclosed_skip": True,
    }
    config = default_config.copy()

    async def execute_core(self, blackboard: DagBlackboard) -> NodeExecutionResult:
        """
        Standalone execution for `part_gap_backtrack` (diagnostics / single-node invoke):
        checks whether the active blackboard or live editor has an open gutter skip relative
        to the current frontier and navigates back via Up-Arrow / target-line backtrack.
        """
        from services.adb_service import (
            capture_external_screenshot,
            detect_external_display_id,
            dispatch_accelerated_viewport_step,
            get_active_adb_serial,
            navigate_to_target_top_line,
            sanitize_input_display_id,
        )
        from services.map_ocr_engine import probe_map_gutter_bounds_fast
        from ocr_engine import editor_viewport_changed

        t0 = time.perf_counter()
        payload = dict(blackboard.payload or {})
        cfg = {**self.default_config, **(blackboard.config or self.get_config())}
        node_state = state.dag_state.setdefault("nodes", {}).setdefault(self.id, {})

        frontier = int(
            payload.get("frontier_line")
            or max(0, (state.get_next_expected_top_line(exclude_frame_id=blackboard.frame_id) or 1) - 1)
        )
        cur_top = int(payload.get("top_line") or blackboard.top_line or 0)
        cur_bot = int(payload.get("bottom_line") or blackboard.bottom_line or 0)
        if cur_top > 0 and (frontier <= 0 or cur_top <= frontier + 1):
            dur_ms = max(1, int((time.perf_counter() - t0) * 1000))
            msg = f"Zero-skip verified: Ln {cur_top}..{cur_bot} aligns cleanly with frontier Ln {frontier}"
            node_state.update({
                "status": "completed",
                "is_active": False,
                "skip_detected": False,
                "recovered": True,
                "frontier_line": frontier,
                "top_line": cur_top,
                "telemetry_insight": msg,
                "error": None,
                "duration_ms": dur_ms,
                "finished_at": datetime.now().strftime("%H:%M:%S"),
            })
            return NodeExecutionResult(
                status="success",
                node_id=self.id,
                message=msg,
                top_line=cur_top,
                bottom_line=cur_bot or cur_top,
                data={"skip_detected": False, "recovered": True, "frontier_line": frontier, "top_line": cur_top},
                duration_ms=dur_ms,
            )

        ser = await get_active_adb_serial(payload.get("serial"))
        disp_id = payload.get("display_id")
        if disp_id is None:
            disp_id = await detect_external_display_id(ser)
        valid_disp = sanitize_input_display_id(disp_id)
        snap = await capture_external_screenshot(ser, max_cache_age_s=0.0, bypass_lock=True)
        if not snap or len(snap) < 1500:
            dur_ms = max(1, int((time.perf_counter() - t0) * 1000))
            msg = "Unable to capture screen for Gap Backtrack verification"
            node_state.update({"status": "error", "is_active": False, "error": msg, "telemetry_insight": msg, "duration_ms": dur_ms})
            return NodeExecutionResult(status="error", node_id=self.id, message=msg, error=msg, duration_ms=dur_ms)

        img = cv2.imdecode(np.frombuffer(snap, np.uint8), cv2.IMREAD_COLOR)
        tmp_p = state.FRAMES_DIR / "dag_node3_capture_temp.png"
        state.FRAMES_DIR.mkdir(parents=True, exist_ok=True)

        async def _probe(raw_b: bytes, tag: str) -> Dict[str, Any]:
            tmp_p.write_bytes(raw_b)
            return await asyncio.to_thread(probe_map_gutter_bounds_fast, str(tmp_p), 0, "", tag, 0)

        probe = await _probe(snap, "bt_standalone_init")
        cur_top = int(probe.get("top_line") or cur_top or 0)
        cur_sbot = int(probe.get("safe_bottom_line") or probe.get("bottom_line") or cur_bot or 0)
        cur_bot = int(probe.get("bottom_line") or cur_sbot)

        if cur_top > 0 and (frontier <= 0 or cur_top <= frontier + 1):
            dur_ms = max(1, int((time.perf_counter() - t0) * 1000))
            msg = f"Zero-skip verified live: Ln {cur_top}..{cur_sbot} aligns with frontier Ln {frontier}"
            node_state.update({
                "status": "completed",
                "is_active": False,
                "skip_detected": False,
                "recovered": True,
                "frontier_line": frontier,
                "top_line": cur_top,
                "telemetry_insight": msg,
                "error": None,
                "duration_ms": dur_ms,
                "finished_at": datetime.now().strftime("%H:%M:%S"),
            })
            return NodeExecutionResult(
                status="success",
                node_id=self.id,
                message=msg,
                top_line=cur_top,
                bottom_line=cur_sbot,
                data={"skip_detected": False, "recovered": True, "top_line": cur_top, "safe_bottom_line": cur_sbot},
                duration_ms=dur_ms,
            )

        async def _disp(delta: int) -> None:
            await dispatch_accelerated_viewport_step(
                delta_lines=int(delta),
                serial=ser,
                display_id=valid_disp,
                method="arrow_down",
                skip_ime_setting=True,
            )

        async def _page_up(pg_cnt: int) -> None:
            await dispatch_accelerated_viewport_step(
                delta_lines=-max(1, int(pg_cnt) * 20),
                serial=ser,
                display_id=valid_disp,
                method="pagedown",
                skip_ime_setting=True,
            )

        async def _settle(prev_im: Optional[np.ndarray]) -> Tuple[Optional[bytes], Optional[np.ndarray], bool]:
            last_s, last_i = None, None
            for d_s in (0.28, 0.30):
                await asyncio.sleep(d_s)
                s = await capture_external_screenshot(ser, max_cache_age_s=0.0, bypass_lock=True)
                if s and len(s) >= 1500:
                    im = cv2.imdecode(np.frombuffer(s, np.uint8), cv2.IMREAD_COLOR)
                    if im is not None:
                        last_s, last_i = s, im
                        if prev_im is None or editor_viewport_changed(prev_im, im)[0]:
                            return s, im, True
            return last_s, last_i, False

        bt_res = await execute_gutter_gap_backtrack(
            frontier_line=frontier,
            cur_top=cur_top,
            cur_safe_bot=cur_sbot,
            cur_bot=cur_bot,
            cur_snap=snap,
            cur_img=img,
            cur_probe=probe,
            target_overlap=int(payload.get("target_overlap_lines", 0)),
            visible_visual_rows=int(probe.get("visible_visual_rows") or 22),
            caret_pos=str(probe.get("caret_zone") or "bottom"),
            target_total_lines=int(blackboard.total_lines or state.latest_telemetry.get("target_total_lines") or 0),
            max_up_arrow_attempts=int(cfg.get("max_up_arrow_attempts", 10)),
            use_page_up_for_large_gaps=bool(cfg.get("use_page_up_for_large_gaps", True)),
            dispatch_arrows_fn=_disp,
            wait_settle_fn=_settle,
            probe_frame_fn=_probe,
            navigate_to_target_fn=lambda **kw: navigate_to_target_top_line(serial=ser, display_id=valid_disp, **kw),
            dispatch_page_up_fn=_page_up,
        )
        ok = bool(bt_res.get("recovered"))
        dur_ms = max(1, int((time.perf_counter() - t0) * 1000))
        node_state.update({
            "status": "completed" if ok else "error",
            "is_active": False,
            "skip_detected": True,
            "recovered": ok,
            "frontier_line": frontier,
            "top_line": bt_res.get("top_line"),
            "safe_bottom_line": bt_res.get("safe_bottom_line"),
            "gap_range": bt_res.get("gap_range"),
            "attempts": bt_res.get("attempts"),
            "up_arrows_total": bt_res.get("up_arrows_total"),
            "telemetry_insight": bt_res.get("message"),
            "error": None if ok else bt_res.get("message"),
            "duration_ms": dur_ms,
            "finished_at": datetime.now().strftime("%H:%M:%S"),
        })
        return NodeExecutionResult(
            status="success" if ok else "error",
            node_id=self.id,
            message=bt_res.get("message", ""),
            error=None if ok else bt_res.get("message"),
            top_line=bt_res.get("top_line") or None,
            bottom_line=bt_res.get("safe_bottom_line") or None,
            data={k: v for k, v in bt_res.items() if k not in ("snap", "img", "probe")},
            duration_ms=dur_ms,
        )


GapBacktrackNode = PartGapBacktrackNode
