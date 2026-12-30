"""
Standalone DAG Node 11: AST & TypeScript Compiler Check (ast_compiler_validator)
Invokes the persistent Node.js worker (server/services/ts_analyzer_worker.mjs) using the
TypeScript Compiler API (typescript) and in-memory VFS (memfs) to parse and validate all
.ts, .tsx, .js, .jsx, .json, and .css files extracted by Node 10.
Maps compiler diagnostics back to global_md_line = file_entry.start_md_line + file_line,
re-crops the source PNG frame & runs OCR/symbol repair, and re-verifies compilation in memfs.
"""

import asyncio
import re
import subprocess
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple

from dag_nodes.base import BaseDagNode, DagBlackboard, NodeExecutionResult
from services import state
from services.accuracy_verifier import (
    find_frame_for_line,
    _re_ocr_strip_with_upscale,
    resolve_project_id,
)

WORKER_SCRIPT_PATH = Path(__file__).resolve().parent.parent / "services" / "ts_analyzer_worker.mjs"


class TsAnalyzerWorkerClient:
    """
    Manages a persistent Node.js subprocess running ts_analyzer_worker.mjs
    for fast in-memory VFS TypeScript/JSON/CSS AST validation.
    """

    def __init__(self, worker_path: Path = WORKER_SCRIPT_PATH):
        self.worker_path = worker_path
        self._proc: Optional[subprocess.Popen] = None
        self._lock = threading.Lock()

    def _ensure_started(self) -> subprocess.Popen:
        if self._proc is not None and self._proc.poll() is None:
            return self._proc

        self._proc = subprocess.Popen(
            ["node", str(self.worker_path)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            encoding="utf-8",
            bufsize=1,
            cwd=str(self.worker_path.parent.parent),
        )
        return self._proc

    def close(self) -> None:
        with self._lock:
            if self._proc is not None and self._proc.poll() is None:
                try:
                    self._proc.terminate()
                except Exception:
                    pass
            self._proc = None

    def validate_files_sync(
        self,
        vfs_files: List[Dict[str, Any]],
        tsconfig: Optional[Dict[str, Any]] = None,
        syntactic_only: bool = True,
        hierarchical_line_map: Optional[Dict[str, Any]] = None,
        project_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        from services.analyzer_bridge import analyzer_bridge
        return analyzer_bridge.validate_files_sync(
            vfs_files,
            tsconfig=tsconfig,
            include_semantic_in_diagnostics=(not syntactic_only),
            syntactic_only=syntactic_only,
            hierarchical_line_map=hierarchical_line_map,
            project_id=project_id,
        )


_ts_worker_client = TsAnalyzerWorkerClient()


def _classify_root_cause(line_txt: str, diag_code: str, diag_msg: str, attr_deltas: Dict[str, int]) -> Tuple[str, str, str]:
    """
    Classifies a TypeScript/JSON/CSS compile diagnostic into a human-readable OCR root cause
    and concrete proposed remediation.
    """
    s = (line_txt or "").strip()
    m = (diag_msg or "").lower()
    if s.startswith("[["):
        return (
            "OCR_COMMENT_DELIMITER",
            "OCR misread '//' line comment prefix as '[['",
            "Replace leading '[[' with '//'",
        )
    if "import" in s and "{" in s and "}" not in s and "from" in s:
        return (
            "OCR_IMPORT_BRACE",
            "OCR dropped closing '}' before 'from' in ES import statement",
            "Insert missing '}' before 'from' and verify against source frame crop",
        )
    if re.match(r"^(?:[oO]\d*|[iIl]\d*)\s+(?:import|export|const|let|type|interface)", s):
        return (
            "OCR_GUTTER_PREFIX_BLEED",
            "Gutter line-number digits bled into start of code line",
            "Strip stray leading gutter characters before top-level declaration",
        )
    if "unterminated" in m or s.count("`") % 2 == 1 or ("${" in s and "'" in s):
        return (
            "OCR_TEMPLATE_QUOTE",
            "OCR corrupted template literal backtick (`) into single quote (') or dropped closing quote",
            "Restore matching backtick/quote delimiters via source image crop inspection",
        )
    if "[l" in s or "[J" in s or ("expected" in m and any(ch in m for ch in ("'}'", "')'", "']'", "';'", "','"))):
        lines_delta = int(attr_deltas.get("lines_delta") or 0)
        if abs(lines_delta) >= 3:
            return (
                "OCR_ATTRIBUTE_LINE_DRIFT",
                f"Bracket/syntax mismatch compounded by line-count drift (Δ{lines_delta:+d} lines vs CODESCAN_FILE_START)",
                "Re-verify boundary/missing lines from original captured frame crop and restore closing delimiters",
            )
        return (
            "OCR_BRACKET_OR_PUNCT",
            f"OCR delimiter/punctuation corruption ({diag_code}: {diag_msg})",
            "Re-OCR source PNG line crop and test delimiter/closer candidates in TS AST",
        )
    if re.search(r"\s(?:ll|Il|II|\|l|I\s+Il)\s", s):
        return (
            "OCR_OPERATOR_PIPE",
            "OCR rendered vertical bar '|' / '||' as 'l' or 'I'",
            "Restore logical OR '||' or TypeScript union '|' operator",
        )
    return (
        "OCR_SYNTAX_CORRUPTION",
        f"Compile failure {diag_code}: {diag_msg}",
        "Inspect correlated source PNG crop in OCR Line Inspector and apply AST-verified fix",
    )


def _locate_frame_png_fast(frame_id: str) -> Optional[Path]:
    """Fast O(1) disk lookup for a captured frame PNG by frame_id."""
    if not frame_id:
        return None
    server_root = Path(__file__).resolve().parent.parent
    fname = frame_id if frame_id.endswith(".png") else f"{frame_id}.png"
    for cand_dir in (
        server_root / "storage" / "frames",
        server_root.parent / "storage" / "frames",
    ):
        cand = cand_dir / fname
        if cand.exists() and cand.is_file():
            return cand
    return None


def generate_ocr_symbol_repair_candidates(
    line_text: str,
    diag_message: str = "",
    ext: str = ".ts",
    declared_symbols: Optional[Dict[str, str]] = None,
) -> List[str]:
    """
    Delegates to the empirical OCR post-processor (`ocr_post_processor.generate_enhanced_repair_candidates`)
    covering non-ASCII leaks, template literals, closing brackets/parens, logical/union pipes,
    JSX/JSDoc delimiters, digit/letter swaps, symmetric-letter casing, and merged tokens.
    """
    from services.ocr_post_processor import generate_enhanced_repair_candidates
    return generate_enhanced_repair_candidates(
        line_text=line_text,
        diag_message=diag_message,
        ext=ext,
        declared_symbols=declared_symbols,
    )


def _resolve_frame_and_bbox_for_md_line(
    global_md_line: int,
    file_entry: Dict[str, Any],
    project_id: Optional[str] = None
) -> Tuple[str, Optional[Path], Optional[Dict[str, Any]]]:
    """
    Looks up the originating frame_id, PNG disk path, and line bounding box for global_md_line.
    """
    doc_entry = state.document_lines.get(global_md_line)
    fid = ""
    if isinstance(doc_entry, dict):
        fid = str(doc_entry.get("frame_id") or "")
    elif hasattr(doc_entry, "meta"):
        fid = str(doc_entry.meta.get("frame_id") or "")

    if not fid:
        for cand_fid in file_entry.get("source_frame_ids", []):
            finfo = state.captured_frames.get(cand_fid)
            if finfo and (finfo.get("top_line", 0) <= global_md_line <= finfo.get("bottom_line", 0)):
                fid = cand_fid
                break
        if not fid and file_entry.get("source_frame_ids"):
            fid = file_entry["source_frame_ids"][0]

    img_path = find_frame_for_line(global_md_line, frame_id=fid)
    if not fid and img_path:
        fid = img_path.stem

    bbox = None
    finfo = state.captured_frames.get(fid) or {}
    line_boxes = (finfo.get("bounding_boxes") or {}).get("line_boxes") or {}
    bbox = line_boxes.get(global_md_line) or line_boxes.get(str(global_md_line))

    return fid, img_path, bbox


class AstCompilerValidatorNode(BaseDagNode):
    step = "11"
    id = "ast_compiler_validator"
    node_id = "ast_compiler_validator"
    title = "11. AST & TypeScript Compiler Check"
    short_name = "AST & TS Check"
    category = "post_capture_analyzer"
    accent_color = "#a78bfa"
    default_position = {"x": 2260.0, "y": 140.0}
    default_config = {
        "auto_heal_syntax_errors": True,
        "max_heal_attempts_per_file": 8,
        "max_image_reocr_lines_total": 40,
        "max_heal_wall_seconds": 12.0,
        "validate_css_and_json": True,
        "check_cross_file_imports": True,
    }
    config = default_config.copy()

    def __init__(self):
        super().__init__()
        self.attached_actions = []

    async def execute_core(self, blackboard: DagBlackboard) -> NodeExecutionResult:
        project_id = resolve_project_id(blackboard.project_id)
        blackboard.project_id = project_id
        cfg = blackboard.config or self.get_config()

        vfs_files: List[Dict[str, Any]] = blackboard.metadata.get("vfs_files") or []
        existing_ws = (getattr(state, "analyzer_workspaces", {}) or {}).get(project_id) or {}
        if not vfs_files:
            vfs_files = existing_ws.get("vfs_files") or []

        if not vfs_files:
            # Run Node 10 automatically if vfs_files haven't been populated yet
            from dag_nodes.markdown_tag_parser_node import MarkdownTagParserNode
            parser_node = MarkdownTagParserNode()
            await parser_node.execute_core(blackboard)
            vfs_files = blackboard.metadata.get("vfs_files") or []
            existing_ws = (getattr(state, "analyzer_workspaces", {}) or {}).get(project_id) or {}

        hier_map = blackboard.metadata.get("hierarchical_line_map") or existing_ws.get("hierarchical_line_map") or {}
        by_file_hmap = hier_map.get("by_file") or {}
        part_project_ids: List[str] = list(
            blackboard.metadata.get("part_project_ids")
            or existing_ws.get("_part_project_ids")
            or []
        )

        # Two-way master sync (idempotent G5 safety net): ensure any auto-skipped master files
        # are hydrated into the combined VFS before compiling cross-file TypeScript imports.
        master_hydration_summary: Dict[str, Any] = (
            blackboard.metadata.get("master_hydration_summary")
            or existing_ws.get("master_hydration_summary")
            or {"hydrated_count": 0, "total_master_hydrated_in_vfs": 0, "hydrated_files": []}
        )
        try:
            from services.master_registry_service import hydrate_master_files_into_vfs
            vfs_files, newly_hydrated = await asyncio.to_thread(
                hydrate_master_files_into_vfs,
                vfs_files,
                project_id=project_id,
                part_project_ids=part_project_ids,
            )
            if newly_hydrated.get("hydrated_count", 0) > 0:
                master_hydration_summary = newly_hydrated
                blackboard.metadata["vfs_files"] = vfs_files
                blackboard.metadata["master_hydration_summary"] = master_hydration_summary
        except Exception as mh_err:
            print(f"[AstCompilerValidatorNode] master hydration note: {mh_err}")

        # 1. Run fast syntactic-only compilation pass across ALL VFS files (< 0.3s for 100+ files!)
        initial_res = await asyncio.to_thread(
            _ts_worker_client.validate_files_sync,
            vfs_files,
            None,
            True,
            hier_map,
            project_id,
        )
        initial_diagnostics: List[Dict[str, Any]] = initial_res.get("diagnostics", [])

        files_by_norm: Dict[str, Dict[str, Any]] = {
            f["normalized_path"]: f for f in vfs_files if f.get("normalized_path")
        }

        auto_healed_lines_count = 0
        image_reocr_attempts = 0
        image_reocr_heals = 0
        healed_lines_details: List[Dict[str, Any]] = []
        root_cause_analyses: List[Dict[str, Any]] = []
        max_img_reocr_budget = int(cfg.get("max_image_reocr_lines_total", 40))

        # 2. Root-Cause Diagnosis & 4-Hop Image-Backed Auto-Heal Loop (VFS -> MD -> OCR Inspector -> Source PNG Crop)
        if initial_diagnostics and cfg.get("auto_heal_syntax_errors", True):
            diags_by_file: Dict[str, List[Dict[str, Any]]] = {}
            for d in initial_diagnostics:
                np_key = d.get("normalized_path") or d.get("file") or ""
                if np_key in files_by_norm:
                    diags_by_file.setdefault(np_key, []).append(d)

            from services.ocr_post_processor import auto_resolve_ocr_line, collect_declared_symbols
            declared_symbols = collect_declared_symbols(vfs_files)
            max_per_file = int(cfg.get("max_heal_attempts_per_file", 8))
            max_heal_wall_s = float(cfg.get("max_heal_wall_seconds", 12.0))
            t_heal_start = time.perf_counter()

            # Process files with fewest errors first (maximizes full-file compilation wins cleanly!)
            sorted_failing_files = sorted(diags_by_file.items(), key=lambda kv: len(kv[1]))

            for norm_path, file_diags in sorted_failing_files:
                if (time.perf_counter() - t_heal_start) >= max_heal_wall_s:
                    break
                file_entry = files_by_norm[norm_path]
                if file_entry.get("hydrated_from_master") or str(file_entry.get("tag_status") or "").lower() == "master_reused":
                    continue
                file_ext = str(file_entry.get("ext") or Path(norm_path).suffix or ".ts")
                file_raw_content = file_entry.get("content") or ""
                is_oversized_file = len(file_raw_content) > 120_000
                code_lines = file_raw_content.split("\n")
                start_md_line = int(file_entry.get("start_md_line", 0))
                file_hmap = by_file_hmap.get(norm_path) or {}
                attr_deltas = {
                    "size_delta": int(file_entry.get("size_delta") or 0),
                    "lines_delta": int(file_entry.get("line_count_delta") or 0),
                    "chars_delta": int(file_entry.get("chars_delta") or 0),
                }

                # Baseline syntax error count for this single file (fast syntactic_only)
                cur_err_count = len(file_diags)
                attempted_file_lines = set()
                target_line_tasks: List[Tuple[int, Dict[str, Any]]] = []
                seen_lns = set()
                for d in file_diags:
                    fl = int(d.get("file_line") or d.get("line") or 1)
                    if 1 <= fl <= len(code_lines) and fl not in seen_lns:
                        seen_lns.add(fl)
                        target_line_tasks.append((fl, d))
                        # Also check the line immediately preceding a syntax error (common for missing `;` / `}` / quote)
                        if fl > 1 and (fl - 1) not in seen_lns:
                            seen_lns.add(fl - 1)
                            target_line_tasks.append((fl - 1, d))
                    if len(target_line_tasks) >= max_per_file:
                        break

                for file_line, d in target_line_tasks[:max_per_file]:
                    if cur_err_count == 0 or (time.perf_counter() - t_heal_start) >= max_heal_wall_s:
                        break
                    if file_line in attempted_file_lines or not (1 <= file_line <= len(code_lines)):
                        continue
                    attempted_file_lines.add(file_line)

                    h_rec = file_hmap.get(file_line) or file_hmap.get(str(file_line)) or {}
                    global_md_line = int(h_rec.get("bundle_line") or (start_md_line + file_line))
                    part_num = int(h_rec.get("part_number") or file_entry.get("part_number") or 1)
                    part_ln = int(h_rec.get("part_line") or (global_md_line if part_num <= 1 else 0))
                    part_pid = str(h_rec.get("part_project_id") or project_id or "")
                    gutter_ln = int(h_rec.get("image_gutter_line") or part_ln)
                    fid = str(h_rec.get("frame_id") or d.get("frame_id") or "")
                    page_idx = int(h_rec.get("page_index") or 0)
                    bbox = h_rec.get("line_bbox") or d.get("bbox")
                    gbox = h_rec.get("gutter_bbox")

                    orig_line_txt = code_lines[file_line - 1]
                    is_giant_line = len(orig_line_txt) > 2500
                    img_path = None if is_giant_line else _locate_frame_png_fast(fid)
                    if not is_giant_line and not img_path and not fid:
                        fid, img_path, bbox = _resolve_frame_and_bbox_for_md_line(
                            global_md_line, file_entry, project_id=part_pid or project_id
                        )

                    rc_cat, rc_summary, rc_proposed = _classify_root_cause(
                        orig_line_txt[:500], str(d.get("code") or ""), str(d.get("message") or ""), attr_deltas
                    )

                    candidate_entries: List[Tuple[str, str]] = []  # (candidate_text, source_tag)

                    # 2a. Symbol & pattern repair candidates first (skip for giant minified lines or >120KB files)
                    if not is_giant_line and not is_oversized_file:
                        for sym_c in generate_ocr_symbol_repair_candidates(
                            orig_line_txt, str(d.get("message") or ""), ext=file_ext, declared_symbols=declared_symbols
                        ):
                            if sym_c != orig_line_txt and not any(x[0] == sym_c for x in candidate_entries):
                                candidate_entries.append((sym_c, "pattern_ast_heal"))

                    # 2b. Source PNG Frame Crop Re-OCR when disk image exists (within fast run budget)
                    if not is_giant_line and not is_oversized_file and img_path and img_path.exists() and image_reocr_attempts < max_img_reocr_budget:
                        image_reocr_attempts += 1
                        line_item = {
                            "line_number": gutter_ln,
                            "gutter_number": gutter_ln,
                            "text": orig_line_txt,
                            "bbox": bbox,
                            "gutter_bbox": gbox,
                        }
                        try:
                            re_ocr_txt, blank_locked, _ = await asyncio.to_thread(
                                _re_ocr_strip_with_upscale,
                                img_path,
                                line_item,
                                gutter_ln,
                                "",
                            )
                            if not blank_locked and re_ocr_txt and re_ocr_txt != orig_line_txt:
                                # Prioritize source-image re-OCR + its post-processed clean variant!
                                cleaned_reocr, _ = auto_resolve_ocr_line(
                                    re_ocr_txt, ext=file_ext, col0_risk=True, declared_symbols=declared_symbols
                                )
                                orig_lead_sp = orig_line_txt[: len(orig_line_txt) - len(orig_line_txt.lstrip(" "))]
                                for img_cand in (cleaned_reocr, re_ocr_txt):
                                    if not img_cand:
                                        continue
                                    cand_norm = img_cand
                                    if len(orig_lead_sp) >= 2 and not cand_norm.startswith(" ") and cand_norm.strip():
                                        cand_norm = orig_lead_sp + cand_norm.lstrip(" ")
                                    if cand_norm != orig_line_txt and not any(x[0] == cand_norm for x in candidate_entries):
                                        candidate_entries.insert(0, (cand_norm, "source_image_reocr"))
                        except Exception:
                            pass

                    # 2c. Test each candidate in memfs via fast syntactic_only AST check
                    healed_this_line = False
                    applied_cand = ""
                    applied_via = ""
                    for cand_txt, via_tag in candidate_entries[:6]:
                        # Guard: NEVER accept destructive heals that comment out live code or truncate >35% of a line!
                        if (
                            cand_txt.lstrip().startswith("//")
                            and not orig_line_txt.lstrip().startswith("//")
                        ):
                            continue
                        if len(orig_line_txt.strip()) >= 12 and len(cand_txt.strip()) < int(len(orig_line_txt.strip()) * 0.65):
                            continue
                        trial_lines = list(code_lines)
                        trial_lines[file_line - 1] = cand_txt
                        trial_entry = dict(file_entry)
                        trial_entry["content"] = "\n".join(trial_lines)

                        trial_res = await asyncio.to_thread(
                            _ts_worker_client.validate_files_sync,
                            [trial_entry],
                            None,
                            True,
                            None,
                            project_id,
                        )
                        trial_errs = int(trial_res.get("syntax_errors_count", cur_err_count))

                        if trial_errs < cur_err_count:
                            code_lines[file_line - 1] = cand_txt
                            file_entry["content"] = "\n".join(code_lines)
                            cur_err_count = trial_errs
                            auto_healed_lines_count += 1
                            if via_tag == "source_image_reocr":
                                image_reocr_heals += 1
                            healed_this_line = True
                            applied_cand = cand_txt
                            applied_via = via_tag

                            healed_lines_details.append({
                                "file_path": file_entry.get("path"),
                                "normalized_path": norm_path,
                                "file_line": file_line,
                                "part_number": part_num,
                                "part_line": part_ln,
                                "part_project_id": part_pid,
                                "global_md_line": global_md_line,
                                "image_gutter_line": gutter_ln,
                                "frame_id": fid,
                                "page_index": page_idx,
                                "bbox": bbox,
                                "original_text": orig_line_txt,
                                "healed_text": cand_txt,
                                "healed_via": via_tag,
                                "diagnostic_code": d.get("code"),
                                "diagnostic_message": d.get("message"),
                            })
                            break

                    # Record structured root-cause analysis (capped at top 250 entries for responsive UI)
                    if len(root_cause_analyses) < 250:
                        root_cause_analyses.append({
                            "file_path": norm_path,
                            "file_line": file_line,
                            "column": int(d.get("column") or d.get("file_col") or 1),
                            "code": str(d.get("code") or ""),
                            "message": str(d.get("message") or ""),
                            "part_number": part_num,
                            "part_project_id": part_pid,
                            "part_line": part_ln,
                            "bundle_line": global_md_line,
                            "image_gutter_line": gutter_ln,
                            "frame_id": fid,
                            "page_index": page_idx,
                            "image_exists_on_disk": bool(img_path and img_path.exists()),
                            "root_cause_category": rc_cat,
                            "root_cause_summary": rc_summary,
                            "solution_proposed": rc_proposed,
                            "solution_applied": (
                                f"Auto-healed via {applied_via}: replaced line with verified AST candidate"
                                if healed_this_line
                                else None
                            ),
                            "healed_via": applied_via if healed_this_line else "pending_crop_verify",
                            "resolved": healed_this_line,
                            "before": orig_line_txt if len(orig_line_txt) <= 320 else (orig_line_txt[:320] + "…"),
                            "after": (applied_cand if healed_this_line else orig_line_txt)[:320] + ("…" if len(applied_cand if healed_this_line else orig_line_txt) > 320 else ""),
                            "attribute_deltas": attr_deltas,
                        })

        if auto_healed_lines_count > 0:
            # Refresh attribute parity metrics for healed VFS entries so post-heal content is audited accurately
            healed_norm_paths = {str(h.get("normalized_path") or "") for h in healed_lines_details if h.get("normalized_path")}
            for h_np in healed_norm_paths:
                f_ent = files_by_norm.get(h_np)
                if not isinstance(f_ent, dict):
                    continue
                h_content = str(f_ent.get("content") or "")
                h_lines_list = h_content.split("\n") if h_content else []
                h_content_crlf = "\r\n".join(h_lines_list)
                exp_l = int(f_ent.get("expected_lines") or 0)
                exp_s = int(f_ent.get("expected_size") or 0)
                exp_c = int(f_ent.get("expected_chars") or 0)
                act_l = len(h_lines_list)
                act_s_lf = len(h_content.encode("utf-8"))
                act_s_crlf = len(h_content_crlf.encode("utf-8"))
                act_s = act_s_crlf if (exp_s > 0 and act_s_crlf == exp_s and act_s_lf != exp_s) else act_s_lf
                act_c_lf = len(h_content)
                act_c_crlf = len(h_content_crlf)
                act_c = act_c_crlf if (exp_c > 0 and act_c_crlf == exp_c and act_c_lf != exp_c) else act_c_lf
                f_ent["actual_lines"] = act_l
                f_ent["line_count_delta"] = (act_l - exp_l) if exp_l > 0 else 0
                f_ent["lines_matches"] = (act_l == exp_l) if exp_l > 0 else (act_l > 0)
                f_ent["actual_size"] = act_s
                f_ent["size_delta"] = (act_s - exp_s) if exp_s > 0 else 0
                f_ent["size_matches"] = (act_s == exp_s) if exp_s > 0 else True
                f_ent["actual_chars"] = act_c
                f_ent["chars_delta"] = (act_c - exp_c) if exp_c > 0 else 0
                f_ent["chars_matches"] = (act_c == exp_c) if exp_c > 0 else True
                f_ent["all_metrics_match"] = bool(
                    f_ent.get("markers_paired", False)
                    and f_ent["lines_matches"]
                    and f_ent["size_matches"]
                    and f_ent["chars_matches"]
                )

            # Propagate AST-healed lines back to `state.document_lines`, SQLite `document_lines`,
            # and SQLite `vfs_files` so OCR Line Inspector, Reproduced Markdown, and Sandbox IDE stay 100% synced!
            # CRITICAL: Always persist using the single-part `part_line` (NEVER the multi-part stitched
            # `global_md_line`) and clamp strictly within the target part project's valid line bounds so
            # G5 can NEVER inject phantom out-of-bounds line numbers into a single-part SQLite table!
            import db as _db_ast
            active_pid = str(state.get_current_project_id() or project_id or "")
            _part_max_line_cache: Dict[str, int] = {}

            def _max_valid_line_for_part(target_pid: str) -> int:
                if not target_pid:
                    return 0
                if target_pid in _part_max_line_cache:
                    return _part_max_line_cache[target_pid]
                max_bound = 0
                try:
                    p_rec = _db_ast.get_project(target_pid) or {}
                    idx_l = p_rec.get("codescan_index") if isinstance(p_rec.get("codescan_index"), list) else []
                    idx_end = max(
                        (int(e.get("end_line") or e.get("endLine") or 0) for e in idx_l if isinstance(e, dict)),
                        default=0,
                    )
                    ph = p_rec.get("part_header") if isinstance(p_rec.get("part_header"), dict) else {}
                    exp_md = int(ph.get("expected_markdown_lines") or 0)
                    if idx_end > 0:
                        max_bound = max(idx_end + 15, exp_md + 5 if (idx_end <= exp_md <= idx_end + 15) else 0)
                    else:
                        f_rows = _db_ast.get_frames(target_pid) or []
                        f_max = max((int(fr.get("bottom_line") or 0) for fr in f_rows if isinstance(fr, dict)), default=0)
                        if f_max > 0:
                            max_bound = f_max + 15
                        else:
                            decl_l = int(p_rec.get("declared_part_lines") or p_rec.get("target_total_lines") or 0)
                            if decl_l > 0:
                                max_bound = decl_l + 15
                except Exception:
                    max_bound = 0
                _part_max_line_cache[target_pid] = max_bound
                return max_bound

            for h_det in healed_lines_details:
                h_part_num = int(h_det.get("part_number") or 1)
                part_ln = int(h_det.get("part_line") or 0)
                if part_ln <= 0 and h_part_num <= 1:
                    part_ln = int(h_det.get("global_md_line") or 0)
                h_txt = str(h_det.get("healed_text") or "")
                h_pid = str(h_det.get("part_project_id") or project_id or "")
                h_fid = str(h_det.get("frame_id") or "")
                if part_ln <= 0:
                    continue
                max_allowed = await asyncio.to_thread(_max_valid_line_for_part, h_pid)
                if max_allowed > 0 and part_ln > max_allowed:
                    print(
                        f"[ASTCompilerValidatorNode] Skipping out-of-bounds AST heal write "
                        f"part_line={part_ln} > max_allowed={max_allowed} for project {h_pid}"
                    )
                    continue
                if h_pid == active_pid or (not h_pid and not active_pid):
                    existing_dl = state.document_lines.get(part_ln)
                    if existing_dl is not None and hasattr(existing_dl, "meta"):
                        m_copy = dict(existing_dl.meta)
                        m_copy["ast_healed"] = True
                        m_copy["status"] = "verified"
                        state.document_lines[part_ln] = state.MasterLine(h_txt, **m_copy)
                    elif part_ln in state.document_lines or (max_allowed <= 0 or part_ln <= max_allowed):
                        state.document_lines[part_ln] = state.MasterLine(
                            h_txt, line_number=part_ln, gutter_number=part_ln, frame_id=h_fid, status="verified", ast_healed=True
                        )
                if h_pid:
                    try:
                        await asyncio.to_thread(_db_ast.save_document_line, h_pid, part_ln, h_txt, confidence=1.0, frame_id=h_fid, verified=True)
                    except Exception:
                        pass
            if project_id:
                try:
                    await asyncio.to_thread(_db_ast.save_vfs_files, project_id, vfs_files)
                except Exception:
                    pass
                try:
                    await asyncio.to_thread(state.save_persisted_state)
                except Exception:
                    pass

        # Run full combined-VFS TypeScript Program check (newly captured + master-hydrated files)
        # so cross-file TypeScript imports resolve cleanly in memfs with zero missing-module errors.
        has_ts_or_js_files = any(
            str(f.get("ext") or Path(str(f.get("normalized_path") or f.get("path") or "")).suffix).lower()
            in (".ts", ".tsx", ".js", ".jsx", ".mts", ".cts", ".mjs", ".cjs")
            for f in vfs_files
            if isinstance(f, dict)
        )
        run_cross_file_program = bool(cfg.get("check_cross_file_imports", True)) and has_ts_or_js_files
        if run_cross_file_program:
            final_res = await asyncio.to_thread(
                _ts_worker_client.validate_files_sync,
                vfs_files,
                None,
                False,
                hier_map,
                project_id,
            )
        elif auto_healed_lines_count > 0:
            final_res = await asyncio.to_thread(
                _ts_worker_client.validate_files_sync,
                vfs_files,
                None,
                True,
                hier_map,
                project_id,
            )
        else:
            final_res = initial_res

        final_syntactic_diags: List[Dict[str, Any]] = list(
            final_res.get("syntactic_diagnostics")
            if final_res.get("syntactic_diagnostics") is not None
            else (final_res.get("diagnostics") or [])
        )
        final_semantic_diags: List[Dict[str, Any]] = list(final_res.get("semantic_diagnostics") or [])
        missing_local_module_diags: List[Dict[str, Any]] = [
            d for d in final_semantic_diags
            if isinstance(d, dict)
            and str(d.get("code") or "") == "TS2307"
            and any(tok in str(d.get("message") or "") for tok in ("'./", "'../", '"./', '"../'))
        ]
        final_diagnostics: List[Dict[str, Any]] = final_syntactic_diags

        raw_file_statuses = final_res.get("file_statuses") or {}

        # Two-way master sync (G5 write-back promotion): promote every non-skipped file that
        # passed paired markers + lines/size/chars match + zero AST errors into `platform_master_files`
        # and materialize it to `server/storage/master_repo/<platform_id>/<normalized_path>`.
        master_promotion_summary: Dict[str, Any] = {
            "promoted_count": 0,
            "promoted_files": [],
        }
        try:
            from services.master_registry_service import promote_verified_files_to_master
            master_promotion_summary = await asyncio.to_thread(
                promote_verified_files_to_master,
                vfs_files,
                project_id=project_id,
                diagnostics=final_syntactic_diags,
                file_statuses=raw_file_statuses,
                require_ast_checked=True,
                part_project_ids=part_project_ids,
            )
        except Exception as mp_err:
            print(f"[AstCompilerValidatorNode] master promotion note: {mp_err}")

        if project_id and (
            master_promotion_summary.get("promoted_count", 0) > 0
            or master_hydration_summary.get("hydrated_count", 0) > 0
        ):
            try:
                import db as _db_ast_save
                await asyncio.to_thread(_db_ast_save.save_vfs_files, project_id, vfs_files)
            except Exception:
                pass

        slim_file_statuses = {}
        for fp_k, st_v in raw_file_statuses.items():
            if isinstance(st_v, dict):
                slim_file_statuses[fp_k] = {
                    k: v for k, v in st_v.items()
                    if k not in ("diagnostics", "syntactic_diagnostics", "semantic_diagnostics")
                }
            else:
                slim_file_statuses[fp_k] = st_v

        slim_final_diags = [
            {k: v for k, v in d.items() if k != "frame_ids"} if isinstance(d, dict) else d
            for d in final_diagnostics[:1500]
        ]
        slim_semantic_diags = [
            {k: v for k, v in d.items() if k != "frame_ids"} if isinstance(d, dict) else d
            for d in final_semantic_diags[:1500]
        ]
        master_hydrated_count = sum(
            1 for f in vfs_files if isinstance(f, dict) and f.get("hydrated_from_master")
        )

        compilation_summary = {
            "total_files": int(final_res.get("total_files", len(vfs_files))),
            "compilable_files": int(final_res.get("compilable_files", 0)),
            "syntax_errors_count": len(final_diagnostics),
            "semantic_errors_count": len(final_semantic_diags),
            "missing_local_module_errors_count": len(missing_local_module_diags),
            "master_hydrated_files_count": master_hydrated_count,
            "master_promoted_files_count": int(master_promotion_summary.get("promoted_count", 0)),
            "initial_syntax_errors_count": len(initial_diagnostics),
            "auto_healed_lines_count": auto_healed_lines_count,
            "image_reocr_attempts": image_reocr_attempts,
            "image_reocr_heals": image_reocr_heals,
            "healed_lines": healed_lines_details,
            "root_cause_analyses_count": len(root_cause_analyses),
            "root_cause_resolved_count": sum(1 for r in root_cause_analyses if r.get("resolved")),
            "typescript_version": final_res.get("typescript_version", ""),
            "diagnostics_truncated": len(final_diagnostics) > 1500,
            "diagnostics": slim_final_diags,
            "syntactic_diagnostics": slim_final_diags,
            "semantic_diagnostics": slim_semantic_diags,
            "missing_local_module_diagnostics": missing_local_module_diags[:200],
            "file_statuses": slim_file_statuses,
        }

        blackboard.metadata["compilation_summary"] = compilation_summary
        blackboard.metadata["root_cause_analyses"] = root_cause_analyses
        blackboard.metadata["master_promotion"] = master_promotion_summary
        blackboard.metadata["master_hydration_summary"] = master_hydration_summary

        if not hasattr(state, "analyzer_workspaces"):
            state.analyzer_workspaces = {}
        ws_entry = state.analyzer_workspaces.setdefault(project_id, {})
        ws_entry["compilation_summary"] = compilation_summary
        ws_entry["root_cause_analyses"] = root_cause_analyses
        ws_entry["vfs_files"] = vfs_files
        ws_entry["master_promotion"] = master_promotion_summary
        ws_entry["master_hydration_summary"] = master_hydration_summary
        ws_entry["validated_at"] = datetime.now().isoformat()

        # Merge AST compiler auto-heals into unified diff view, refresh attribute audit, and recompute Dual Scores
        from services.ocr_post_processor import (
            build_bundle_attribute_audit,
            merge_ast_heals_into_diff_and_scores,
        )
        pre_report = blackboard.metadata.get("pre_compile_report") or ws_entry.get("pre_compile_report") or {}
        merged_diffs, dual_scores = await asyncio.to_thread(
            merge_ast_heals_into_diff_and_scores,
            vfs_files,
            pre_report,
            hier_map,
            compilation_summary,
            blackboard.metadata.get("markers_summary") or ws_entry.get("markers_summary"),
            blackboard.metadata.get("distinct_metrics_summary") or ws_entry.get("distinct_metrics_summary"),
        )
        bundle_attr_audit = await asyncio.to_thread(
            build_bundle_attribute_audit,
            vfs_files,
            blackboard.metadata.get("markers_summary") or ws_entry.get("markers_summary"),
            blackboard.metadata.get("part_header_metadata") or ws_entry.get("part_header_metadata"),
            compilation_summary,
        )
        blackboard.metadata["diff_files"] = merged_diffs
        blackboard.metadata["ocr_and_correction_scores"] = dual_scores
        blackboard.metadata["bundle_attribute_audit"] = bundle_attr_audit
        ws_entry["diff_files"] = merged_diffs
        ws_entry["ocr_and_correction_scores"] = dual_scores
        ws_entry["bundle_attribute_audit"] = bundle_attr_audit
        ws_entry["pre_compile_report"] = pre_report
        slim_scores = {k: v for k, v in dual_scores.items() if k != "per_file_scores"} if isinstance(dual_scores, dict) else {}
        compact_comp_summary = {
            "total_files": compilation_summary["total_files"],
            "compilable_files": compilation_summary["compilable_files"],
            "syntax_errors_count": compilation_summary["syntax_errors_count"],
            "semantic_errors_count": compilation_summary["semantic_errors_count"],
            "missing_local_module_errors_count": compilation_summary["missing_local_module_errors_count"],
            "master_hydrated_files_count": compilation_summary["master_hydrated_files_count"],
            "master_promoted_files_count": compilation_summary["master_promoted_files_count"],
            "initial_syntax_errors_count": compilation_summary["initial_syntax_errors_count"],
            "auto_healed_lines_count": auto_healed_lines_count,
            "image_reocr_attempts": image_reocr_attempts,
            "image_reocr_heals": image_reocr_heals,
            "root_cause_analyses_count": compilation_summary["root_cause_analyses_count"],
            "root_cause_resolved_count": compilation_summary["root_cause_resolved_count"],
            "typescript_version": compilation_summary["typescript_version"],
        }
        raw_ocr_pct = float(dual_scores.get("raw_ocr_score_pct", 100.0) or 0.0)
        fix_score_pct = float(dual_scores.get("correction_score_pct", 100.0) or 0.0)
        if hasattr(state, "latest_telemetry"):
            state.latest_telemetry["ocr_and_correction_scores"] = slim_scores
            state.latest_telemetry["master_promotion"] = master_promotion_summary

        if self.id in state.dag_state.get("nodes", {}):
            state.dag_state["nodes"][self.id].update({
                "status": "completed",
                "total_files": compilation_summary["total_files"],
                "compilable_files": compilation_summary["compilable_files"],
                "syntax_errors_count": compilation_summary["syntax_errors_count"],
                "auto_healed_lines_count": auto_healed_lines_count,
                "compilation_summary": compact_comp_summary,
                "ocr_and_correction_scores": slim_scores,
                "master_promotion": master_promotion_summary,
                "master_hydration_summary": master_hydration_summary,
                "evaluator": "TypeScript AST & VFS Compiler Validator",
                "healing_step": f"Auto-healed {auto_healed_lines_count} syntax error line(s)" if auto_healed_lines_count else None,
                "telemetry_insight": (
                    f"{compilation_summary['compilable_files']}/{compilation_summary['total_files']} compilable · "
                    f"{compilation_summary['syntax_errors_count']} err ({auto_healed_lines_count} healed)"
                    + (f" · {master_promotion_summary['promoted_count']} promoted" if master_promotion_summary.get("promoted_count", 0) > 0 else "")
                    + (f" · {master_hydrated_count} master" if master_hydrated_count > 0 else "")
                    + f" · OCR {raw_ocr_pct:.1f}% / Fix {fix_score_pct:.1f}%"
                ),
                "error": None,
            })

        return NodeExecutionResult(
            status="success",
            node_id=self.id,
            message=(
                f"{compilation_summary['compilable_files']}/{compilation_summary['total_files']} compilable · "
                f"{auto_healed_lines_count} AST-healed · {compilation_summary['syntax_errors_count']} remaining · "
                f"{master_promotion_summary['promoted_count']} master-promoted · "
                f"OCR {raw_ocr_pct:.1f}% / Correction {fix_score_pct:.1f}%"
            ),
            data={
                "project_id": project_id,
                "compilation_summary": compact_comp_summary,
                "ocr_and_correction_scores": slim_scores,
                "master_promotion": master_promotion_summary,
                "master_hydration_summary": master_hydration_summary,
                **compact_comp_summary,
            },
        )
