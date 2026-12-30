"""
OCR Pre-Compile Validation, Auto-Resolution, Hierarchical Lineage Map, Diff View & Dual Scoring Engine
(`server/services/ocr_post_processor.py`).

Bridges Phase 2 (Capture & OCR Loop / OCR Line Inspector) and Phase 3 (Post-Capture Analyzer,
VFS/memfs Extraction, AST TypeScript Compiler Check & Sandbox IDE):

  1. Builds a hierarchical bidirectional correlation map:
       Bundle -> Part (part_number / total_parts, bundle_start_line..bundle_end_line)
              -> File (raw_path, normalized_path, renamed_from, start/end md lines)
              -> File Line (1-based) <-> Bundle Part Line (1-based) <-> Bundle Global Line
              <-> Source Image Frame & Physical Line Gutter (frame_id, page_index, gutter_line, bboxes)
  2. Strips extraction boundary artifacts (leaked fences, metadata tags, appended multi-part headers)
     while adjusting line offsets so 1:1 file-line-to-source-gutter correlation stays exact.
  3. Cross-correlates VFS filenames against relative imports & directory structure trees to auto-repair
     OCR path-separator merges (`l`/`I` -> `/`), digit swaps (`0` <-> `O`), and casing degradation.
  4. Detects column-0 lost-indentation high-risk lines (>60% of OCR code corruptions) and runs
     context-aware character/multi-character auto-substitutions across TS/TSX/JS/CSS/JSON/.env.
  5. Produces structured per-file & project-wide diffs (with inline char highlights & gutter links)
     plus Dual Scores:
       - `raw_ocr_score_pct` (baseline OCR fidelity prior to post-processing)
       - `correction_score_pct` (effectiveness of pre-compile + AST compile-check remediation)
       - `combined_quality_score_pct` (overall post-processed project readiness score)
"""

from __future__ import annotations

import bisect
import difflib
import json
import posixpath
import re
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

# ---------------------------------------------------------------------------
# Regex patterns derived empirically from large-scale TypeScript/React/CSS OCR
# ---------------------------------------------------------------------------

PART_HEADER_RE = re.compile(
    r"^#\s+(?P<title>.+?)\s*\(Part\s+(?P<part>\d+)\s+of\s+(?P<total>\d+)\)\s*$",
    re.IGNORECASE,
)
GENERATED_BY_ANALYSER_RE = re.compile(
    r"^>\s*\*\*Generated\s+by\s+Analy[sz]er\*\*",
    re.IGNORECASE,
)
DIR_STRUCTURE_HEADER_RE = re.compile(
    r"^##\s+Directory\s+Structure\b",
    re.IGNORECASE,
)

# Leading dump artifacts that sometimes slip into the top of an extracted VFS file
LEAKED_META_TAIL_RE = re.compile(
    r"""^(?:(?:path|type|size|lines|chars|startLine|endLine)\s*=\s*"[^"]*"\s*)+-->\s*$""",
    re.IGNORECASE,
)
LEAKED_OPEN_FENCE_RE = re.compile(
    r"""^(?:`{2,6}|[.*'‘’\u2032"~\s]{0,6})(?:typescript|tsx|ts|mts|cts|javascript|jsx|js|mjs|cjs|css|scss|sass|less|jsonc|json|html|htm|xml|svg|env|dotenv|markdown|mdx|md|text|plaintext|txt|bash|sh|zsh|shell|powershell|pwsh|ps1|bat|cmd|yaml|yml|sql|python|py|ini|toml|ignore|gitignore|prettierignore|dockerignore|dockerfile|makefile|vue|svelte|graphql|gql|cs|csharp|java|go|rust|rs|rb|php|c|cpp|csv|tsv)\s*$""",
    re.IGNORECASE,
)
BARE_CLOSE_FENCE_RE = re.compile(r"^(?:`{2,6}|['‘’\u2032]{3,6}|~{3,6})\s*$")

# Relative import / re-export extraction for filename cross-correlation
RELATIVE_IMPORT_RE = re.compile(
    r"""(?:(?:from|import)\s+['"](\.\.?/[^'"]+)['"]|import\(\s*['"](\.\.?/[^'"]+)['"]\s*\))"""
)

# Declared identifier extraction for project-wide symmetric-letter casing alignment
DECLARED_SYMBOL_RE = re.compile(
    r"""\b(?:export\s+)?(?:default\s+)?(?:async\s+)?(?:function|const|let|var|class|interface|type|enum)\s+([A-Za-z_][A-Za-z0-9_]{3,})\b"""
)

CODE_EXTS = {".ts", ".tsx", ".mts", ".cts", ".js", ".jsx", ".mjs", ".cjs"}
TS_EXTS = {".ts", ".tsx", ".mts", ".cts"}
CSS_EXTS = {".css", ".scss", ".sass", ".less"}
JSON_EXTS = {".json", ".jsonc"}
YAML_EXTS = {".yml", ".yaml"}
SHELL_EXTS = {".ps1", ".pwsh", ".sh", ".bash", ".zsh", ".bat", ".cmd"}

# Canonical global / React / SQL / HTTP symmetric-letter case restorations
CANONICAL_CASE_MAP: Dict[str, str] = {
    "JsoN": "JSON",
    "JSoN": "JSON",
    "JsON": "JSON",
    "jsoN": "JSON",
    "XLsX": "XLSX",
    "XLsx": "XLSX",
    "XlsX": "XLSX",
    "usestate": "useState",
    "useeffect": "useEffect",
    "usememo": "useMemo",
    "usecallback": "useCallback",
    "useref": "useRef",
    "usereducer": "useReducer",
    "usecontext": "useContext",
    "onclick": "onClick",
    "onchange": "onChange",
    "onclose": "onClose",
    "onsubmit": "onSubmit",
    "onkeydown": "onKeyDown",
    "onmousedown": "onMouseDown",
    "onfocus": "onFocus",
    "onblur": "onBlur",
    "tostring": "toString",
    "toLocalestring": "toLocaleString",
    "tolocalestring": "toLocaleString",
    "toIsostring": "toISOString",
    "toisostring": "toISOString",
    "startswith": "startsWith",
    "endswith": "endsWith",
    "indexof": "indexOf",
    "lastindexof": "lastIndexOf",
    "process.enV": "process.env",
    "PosT": "POST",
    "SELEcT": "SELECT",
    "sELEcT": "SELECT",
    "FRoM": "FROM",
    "wHERE": "WHERE",
    "INTo": "INTO",
    "VALuEs": "VALUES",
    "sQLite": "SQLite",
    "sQL": "SQL",
    "svG": "SVG",
    "JsxAttribute": "JSXAttribute",
    "JsXAttribute": "JSXAttribute",
    "JsxSpreadAttribute": "JSXSpreadAttribute",
    "JsxExpressionContainer": "JSXExpressionContainer",
    "JSxIdentifier": "JSXIdentifier",
    "AsTPath": "ASTPath",
    "JsCodeshift": "JSCodeshift",
    "tabwidth": "tabWidth",
    "dependson": "dependsOn",
    "innerwidth": "innerWidth",
    "innerheight": "innerHeight",
    "fontsize": "fontSize",
    "savestate": "saveState",
    "savestage": "saveStage",
    "selectedsheet": "selectedSheet",
    "selectedsheets": "selectedSheets",
    "nodestatus": "nodeStatus",
    "Runsummary": "RunSummary",
    "LiveNodestate": "LiveNodeState",
    "liveNodestates": "liveNodeStates",
    "configurationopen": "configurationOpen",
    "Devops": "DevOps",
    "wIQL": "WIQL",
    "encodeuRIComponent": "encodeURIComponent",
    "decodeuRIComponent": "decodeURIComponent",
    "PuT": "PUT",
}

# Merged keywords / tokens (missing space restored safely)
MERGED_TOKEN_RULES: List[Tuple[str, re.Pattern, str, str]] = [
    ("MERGED_THROW_NEW", re.compile(r"\bthrownew\b"), "throw new", "Split merged 'thrownew' -> 'throw new'"),
    ("MERGED_NEW_ERROR", re.compile(r"\bnewError\("), "new Error(", "Split merged 'newError(' -> 'new Error('"),
    ("MERGED_TYPEOF_ID", re.compile(r"\btypeofid\b"), "typeof id", "Split merged 'typeofid' -> 'typeof id'"),
    ("MERGED_TYPEOF_VALUE", re.compile(r"\btypeofvalue\b"), "typeof value", "Split merged 'typeofvalue' -> 'typeof value'"),
    ("MERGED_AS_HTML", re.compile(r"\basHTMLElement\b"), "as HTMLElement", "Split merged 'asHTMLElement' -> 'as HTMLElement'"),
    ("MERGED_AS_STRING", re.compile(r"\basstring\b"), "as string", "Split merged 'asstring' -> 'as string'"),
    ("MERGED_NOT_NULL", re.compile(r"\bNOTNULL\b"), "NOT NULL", "Split merged SQL 'NOTNULL' -> 'NOT NULL'"),
    ("MERGED_ON_CONFLICT", re.compile(r"\bONCONFLICT\("), "ON CONFLICT(", "Split merged SQL 'ONCONFLICT(' -> 'ON CONFLICT('"),
    ("MERGED_CONTAINS_WORDS", re.compile(r"\bCONTAINSWORDS\b"), "CONTAINS WORDS", "Split merged WIQL 'CONTAINSWORDS' -> 'CONTAINS WORDS'"),
    ("MERGED_WHERE_NODE", re.compile(r"\b[wW]HEREnode_id\b"), "WHERE node_id", "Split merged SQL 'WHEREnode_id' -> 'WHERE node_id'"),
    ("MERGED_WHERE_TOKEN", re.compile(r"\b[wW]HERE@@"), "WHERE @@", "Split merged WIQL 'WHERE@@' -> 'WHERE @@'"),
    ("MERGED_WHERE_IS", re.compile(r"\b[wW]HEREis_deleted\b"), "WHERE is_deleted", "Split merged SQL 'WHEREis_deleted' -> 'WHERE is_deleted'"),
    ("MERGED_FROM_SQLITE", re.compile(r"\bFROMsqlite_schema\b"), "FROM sqlite_schema", "Split merged SQL 'FROMsqlite_schema' -> 'FROM sqlite_schema'"),
    ("MERGED_REFERENCES_WF", re.compile(r"\bREFERENCESworkflow_"), "REFERENCES workflow_", "Split merged SQL 'REFERENCESworkflow_' -> 'REFERENCES workflow_'"),
    ("MERGED_BASIC_INTERP", re.compile(r"\bBasic\$\{"), "Basic ${", "Split merged auth header 'Basic${' -> 'Basic ${'"),
    ("MERGED_OR_BRACKET", re.compile(r"\bOR\["), "OR [", "Split merged WIQL 'OR[' -> 'OR ['"),
    ("MERGED_ORDERBY_BRACKET", re.compile(r"\bORDER BY\["), "ORDER BY [", "Split merged WIQL 'ORDER BY[' -> 'ORDER BY ['"),
    ("MERGED_DISABLED_WHEN", re.compile(r"\bDisabledwhen:"), "Disabled when:", "Split merged 'Disabledwhen:' -> 'Disabled when:'"),
    ("MERGED_LOADING_NODES", re.compile(r"\bLoadingnodes\.\.\."), "Loading nodes...", "Split merged 'Loadingnodes...' -> 'Loading nodes...'"),
]

# Category display metadata (for UI scoring breakdown & diff filtering)
CATEGORY_META: Dict[str, Dict[str, str]] = {
    "boundary_cleanup": {"label": "Boundary & Fences", "color": "#f59e0b"},
    "filename_repair": {"label": "Filename & Paths", "color": "#38bdf8"},
    "non_ascii_leak": {"label": "Non-ASCII / CJK Leaks", "color": "#f85149"},
    "template_quotes": {"label": "Templates & Quotes", "color": "#a371f7"},
    "delimiters_brackets": {"label": "Brackets & Closers", "color": "#ff7b72"},
    "operators_pipes_escapes": {"label": "Operators & Escapes", "color": "#79c0ff"},
    "comments_jsx": {"label": "JSX & JSDoc Tags", "color": "#d2a8ff"},
    "digit_letter_swaps": {"label": "Digit ↔ Letter (0/O/o)", "color": "#ffa657"},
    "symmetric_case": {"label": "Symmetric Case (s/w/o/c)", "color": "#58a6ff"},
    "merged_tokens": {"label": "Merged Tokens", "color": "#3fb950"},
    "json_env_integrity": {"label": "JSON / .env Repair", "color": "#10b981"},
    "ast_compile_heal": {"label": "TS AST Compile Heal", "color": "#00ff9d"},
}


def _norm_ext(ext: Optional[str], path_str: str = "") -> str:
    raw = (ext or "").strip().lower()
    if not raw and path_str:
        raw = Path(path_str).suffix.lower()
    if raw and not raw.startswith("."):
        raw = "." + raw
    return raw


def _norm_rel(path_str: str) -> str:
    cleaned = (path_str or "").strip().replace("\\", "/").lstrip("/")
    parts = [p for p in cleaned.split("/") if p not in ("", ".", "..")]
    return "/".join(parts)


# ---------------------------------------------------------------------------
# 1. Part Segment & Hierarchical Lineage Map Builder
# ---------------------------------------------------------------------------

def extract_part_segments(
    md_lines: List[str],
    explicit_parts: Optional[List[Dict[str, Any]]] = None,
    fallback_part_header: Optional[Dict[str, Any]] = None,
    project_id: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """
    Produces an ordered list of bundle part segments covering `md_lines` (1-based inclusive):
      [{
        part_number, total_parts, part_name, project_id,
        bundle_start_line, bundle_end_line, line_count,
        header_md_line, detected_from
      }]
    """
    total_lines = len(md_lines)
    if total_lines == 0:
        return []

    # 1. Explicit stitched part boundaries (from multi-part exported bundles)
    if explicit_parts:
        segments: List[Dict[str, Any]] = []
        cursor = 1
        total_p = max(
            len(explicit_parts),
            max((int(p.get("total_parts") or 0) for p in explicit_parts), default=len(explicit_parts)),
        )
        for idx, p in enumerate(explicit_parts, start=1):
            lc = int(p.get("line_count") or 0)
            start_ln = int(p.get("bundle_start_line") or cursor)
            end_ln = int(p.get("bundle_end_line") or (start_ln + max(lc, 1) - 1))
            end_ln = min(end_ln, total_lines)
            segments.append({
                "part_number": int(p.get("part_number") or idx),
                "total_parts": total_p,
                "part_name": str(p.get("part_name") or p.get("file_name") or f"Part {idx}"),
                "project_id": str(p.get("project_id") or project_id or ""),
                "bundle_start_line": start_ln,
                "bundle_end_line": end_ln,
                "line_count": max(0, end_ln - start_ln + 1),
                "header_md_line": start_ln,
                "detected_from": "explicit_bundle_parts",
            })
            cursor = end_ln + 1
        if segments:
            segments[-1]["bundle_end_line"] = max(segments[-1]["bundle_end_line"], total_lines)
            segments[-1]["line_count"] = segments[-1]["bundle_end_line"] - segments[-1]["bundle_start_line"] + 1
            return segments

    # 2. Scan md_lines for `# ... (Part N of M)` headers
    found_headers: List[Tuple[int, int, int, str]] = []
    for i, raw in enumerate(md_lines, start=1):
        m = PART_HEADER_RE.match(raw.strip())
        if m:
            found_headers.append((i, int(m.group("part")), int(m.group("total")), m.group("title").strip()))

    if found_headers:
        segments = []
        max_total = max(h[2] for h in found_headers)
        for idx, (hdr_ln, p_num, p_tot, title) in enumerate(found_headers):
            start_ln = 1 if idx == 0 else hdr_ln
            end_ln = (found_headers[idx + 1][0] - 1) if (idx + 1) < len(found_headers) else total_lines
            segments.append({
                "part_number": p_num,
                "total_parts": max(max_total, p_tot),
                "part_name": f"{title} (Part {p_num} of {max(max_total, p_tot)})",
                "project_id": str(project_id or ""),
                "bundle_start_line": start_ln,
                "bundle_end_line": end_ln,
                "line_count": max(0, end_ln - start_ln + 1),
                "header_md_line": hdr_ln,
                "detected_from": "markdown_part_header",
            })
        return segments

    # 3. Single-part fallback from parsed part_header_metadata
    fh = fallback_part_header or {}
    p_num = int(fh.get("part_number") or 1)
    p_tot = int(fh.get("total_parts") or 1)
    p_name = str(fh.get("file_name") or fh.get("part_title_tag") or f"Part {p_num} of {p_tot}")
    return [{
        "part_number": p_num,
        "total_parts": p_tot,
        "part_name": p_name,
        "project_id": str(project_id or ""),
        "bundle_start_line": 1,
        "bundle_end_line": total_lines,
        "line_count": total_lines,
        "header_md_line": 1,
        "detected_from": "single_part_fallback",
    }]


def resolve_part_for_bundle_line(
    bundle_line: int,
    part_segments: List[Dict[str, Any]],
) -> Tuple[int, int, str, int]:
    """
    Maps a 1-based `bundle_line` -> `(part_number, total_parts, part_name, part_local_line)`.
    """
    if not part_segments:
        return (1, 1, "Part 1 of 1", max(1, bundle_line))
    for seg in part_segments:
        if seg["bundle_start_line"] <= bundle_line <= seg["bundle_end_line"]:
            part_local = bundle_line - seg["bundle_start_line"] + 1
            return (
                int(seg["part_number"]),
                int(seg["total_parts"]),
                str(seg["part_name"]),
                max(1, part_local),
            )
    last = part_segments[-1]
    return (
        int(last["part_number"]),
        int(last["total_parts"]),
        str(last["part_name"]),
        max(1, bundle_line - last["bundle_start_line"] + 1),
    )


def build_hierarchical_line_map(
    vfs_files: List[Dict[str, Any]],
    part_segments: List[Dict[str, Any]],
    document_lines: Optional[Dict[int, Any]] = None,
    captured_frames: Optional[Dict[str, Dict[str, Any]]] = None,
    line_fixes_by_file: Optional[Dict[str, Dict[int, List[Dict[str, Any]]]]] = None,
    col0_lines_by_file: Optional[Dict[str, Set[int]]] = None,
    frames_by_part: Optional[Dict[int, Dict[str, Dict[str, Any]]]] = None,
    part_project_ids: Optional[Dict[int, str]] = None,
) -> Dict[str, Any]:
    """
    Builds the full hierarchical correlation map:
      bundle -> parts[] -> files[] -> lines[]
    with bidirectional lookups:
      - `by_file[normalized_path][file_line]`
      - `by_bundle_line[bundle_line]`
      - `by_part_line["part{N}:{part_line}"]`
      - `by_frame[frame_id]`
    Uses per-part sorted interval binary search (`frames_by_part`) so multi-part bundles
    correlate each part's local gutter line (`part_line`) 1:1 to its exact source frame PNG in O(log F).
    """
    doc_lines = document_lines or {}
    frames = captured_frames or {}
    fixes_lookup = line_fixes_by_file or {}
    col0_lookup = col0_lines_by_file or {}
    part_frames_map = frames_by_part or {}
    part_pid_map: Dict[int, str] = dict(part_project_ids or {})
    for seg in part_segments:
        pn = int(seg.get("part_number") or 1)
        if seg.get("project_id") and pn not in part_pid_map:
            part_pid_map[pn] = str(seg["project_id"])

    def _build_sorted_intervals(frame_dict: Dict[str, Dict[str, Any]]) -> Tuple[List[int], List[Tuple[int, int, str, int]]]:
        ranges: List[Tuple[int, int, str, int]] = []
        for fid, fr in frame_dict.items():
            if not isinstance(fr, dict):
                continue
            tl = int(fr.get("top_line") or 0)
            bl = int(fr.get("bottom_line") or 0)
            pg = int(fr.get("page_index") or 0)
            if tl > 0 and bl >= tl:
                ranges.append((tl, bl, str(fid), pg))
        ranges.sort(key=lambda item: (item[0], item[1]))
        return [r[0] for r in ranges], ranges

    global_starts, global_ranges = _build_sorted_intervals(frames)
    per_part_intervals: Dict[int, Tuple[List[int], List[Tuple[int, int, str, int]]]] = {}
    for p_num_k, fdict in part_frames_map.items():
        per_part_intervals[int(p_num_k)] = _build_sorted_intervals(fdict)

    def _lookup_interval(target_ln: int, starts: List[int], ranges: List[Tuple[int, int, str, int]]) -> Optional[Tuple[str, int]]:
        if not starts:
            return None
        idx_r = bisect.bisect_right(starts, target_ln) - 1
        for cand_i in range(idx_r, max(-1, idx_r - 5), -1):
            if cand_i < 0:
                break
            tl, bl, fid_c, pg_c = ranges[cand_i]
            if tl <= target_ln <= bl:
                return fid_c, pg_c
        return None

    def _resolve_gutter_record(bundle_ln: int, part_num: int, part_ln: int, file_fids: List[str]) -> Dict[str, Any]:
        fid = ""
        page_idx = 0
        gutter_ln = part_ln if part_num in per_part_intervals else bundle_ln
        conf: Optional[float] = None
        part_pid = part_pid_map.get(part_num, "")
        fr: Optional[Dict[str, Any]] = None

        if part_num in per_part_intervals:
            p_starts, p_ranges = per_part_intervals[part_num]
            hit = _lookup_interval(part_ln, p_starts, p_ranges)
            if hit:
                fid, page_idx = hit
                gutter_ln = part_ln
                fr = (part_frames_map.get(part_num) or {}).get(fid)

        if not fid:
            entry = doc_lines.get(bundle_ln)
            if isinstance(entry, dict):
                fid = str(entry.get("frame_id") or "")
                if entry.get("gutter_number"):
                    gutter_ln = int(entry["gutter_number"])
                if entry.get("confidence") is not None:
                    conf = float(entry["confidence"])
            elif hasattr(entry, "meta"):
                meta = getattr(entry, "meta", {}) or {}
                fid = str(meta.get("frame_id") or "")
                if meta.get("gutter_number"):
                    gutter_ln = int(meta["gutter_number"])
                if meta.get("confidence") is not None:
                    conf = float(meta["confidence"])

            if not fid:
                hit_g = _lookup_interval(bundle_ln, global_starts, global_ranges)
                if hit_g:
                    fid, page_idx = hit_g
            if not fid and file_fids:
                fid = str(file_fids[0])
            fr = frames.get(fid) if fid else None
            if fr and not page_idx:
                page_idx = int(fr.get("page_index") or 0)

        bboxes = (fr or {}).get("bounding_boxes") or {}
        line_boxes = bboxes.get("line_boxes") or bboxes.get("code_boxes") or {}
        gutter_boxes = bboxes.get("gutter_boxes") or {}
        line_bbox = line_boxes.get(gutter_ln) or line_boxes.get(str(gutter_ln)) or line_boxes.get(bundle_ln) or line_boxes.get(str(bundle_ln))
        gutter_bbox = gutter_boxes.get(gutter_ln) or gutter_boxes.get(str(gutter_ln)) or gutter_boxes.get(bundle_ln) or gutter_boxes.get(str(bundle_ln))

        if line_bbox is None and fr:
            for gl in fr.get("ground_truth_lines") or []:
                if int(gl.get("line_number", -1)) in (gutter_ln, bundle_ln):
                    line_bbox = gl.get("bbox")
                    if gl.get("gutter_bbox"):
                        gutter_bbox = gl.get("gutter_bbox")
                    break

        return {
            "frame_id": fid,
            "page_index": page_idx,
            "part_project_id": part_pid,
            "image_gutter_line": gutter_ln,
            "gutter_bbox": gutter_bbox,
            "line_bbox": line_bbox,
            "ocr_confidence": conf,
        }

    by_file: Dict[str, Dict[int, Dict[str, Any]]] = {}
    by_bundle_line: Dict[int, Dict[str, Any]] = {}
    by_part_line: Dict[str, Dict[str, Any]] = {}
    frame_accumulator: Dict[str, Dict[str, Any]] = {}
    parts_files_map: Dict[int, List[Dict[str, Any]]] = defaultdict(list)

    for f in vfs_files:
        norm_path = _norm_rel(f.get("normalized_path") or f.get("path") or "")
        if not norm_path:
            continue
        start_md_line = int(f.get("start_md_line") or 0)
        if start_md_line <= 0:
            # Generated sandbox config files (package.json / tsconfig.json)
            continue

        tag_start_ln = int(f.get("tag_start_md_line") or start_md_line)
        end_md_ln = int(f.get("end_md_line") or start_md_line)
        content_lines = (f.get("content") or "").split("\n")
        file_fids = list(f.get("source_frame_ids") or [])
        file_fixes = fixes_lookup.get(norm_path, {})
        file_col0 = col0_lookup.get(norm_path, set())

        p_num, p_tot, p_name, part_tag_start = resolve_part_for_bundle_line(tag_start_ln, part_segments)
        _, _, _, part_content_start = resolve_part_for_bundle_line(start_md_line + 1, part_segments)
        _, _, _, part_end_line = resolve_part_for_bundle_line(max(end_md_ln, start_md_line + len(content_lines)), part_segments)

        file_line_entries: Dict[int, Dict[str, Any]] = {}
        correlated_frames_set: Set[str] = set()
        fix_lines_count = 0

        for idx in range(len(content_lines)):
            file_ln = idx + 1
            bundle_ln = start_md_line + file_ln
            ln_p_num, ln_p_tot, ln_p_name, part_ln = resolve_part_for_bundle_line(bundle_ln, part_segments)
            gutter_rec = _resolve_gutter_record(bundle_ln, ln_p_num, part_ln, file_fids)
            ln_fixes = file_fixes.get(file_ln, [])
            if ln_fixes:
                fix_lines_count += 1
            is_col0 = file_ln in file_col0

            rec = {
                "file_path": norm_path,
                "raw_path": f.get("path") or norm_path,
                "renamed_from": f.get("renamed_from"),
                "file_line": file_ln,
                "bundle_line": bundle_ln,
                "global_md_line": bundle_ln,
                "part_number": ln_p_num,
                "total_parts": ln_p_tot,
                "part_name": ln_p_name,
                "part_project_id": gutter_rec["part_project_id"],
                "part_line": part_ln,
                "frame_id": gutter_rec["frame_id"],
                "page_index": gutter_rec["page_index"],
                "image_gutter_line": gutter_rec["image_gutter_line"],
                "gutter_bbox": gutter_rec["gutter_bbox"],
                "line_bbox": gutter_rec["line_bbox"],
                "bbox": gutter_rec["line_bbox"],
                "ocr_confidence": gutter_rec["ocr_confidence"],
                "col0_risk": is_col0,
                "fixes_applied": [fx.get("rule_id") for fx in ln_fixes],
                "fix_rules": [fx.get("rule_id") for fx in ln_fixes],
                "fix_categories": list(dict.fromkeys(fx.get("category") for fx in ln_fixes if fx.get("category"))),
                "fix_count": len(ln_fixes),
            }
            file_line_entries[file_ln] = rec
            by_bundle_line[bundle_ln] = rec
            by_part_line[f"part{ln_p_num}:{part_ln}"] = rec

            if gutter_rec["frame_id"]:
                fid = gutter_rec["frame_id"]
                correlated_frames_set.add(fid)
                fa = frame_accumulator.setdefault(fid, {
                    "frame_id": fid,
                    "page_index": gutter_rec["page_index"],
                    "top_line": int((frames.get(fid) or {}).get("top_line") or bundle_ln),
                    "bottom_line": int((frames.get(fid) or {}).get("bottom_line") or bundle_ln),
                    "part_numbers": set(),
                    "file_paths": set(),
                    "mapped_lines_count": 0,
                    "fixed_lines_count": 0,
                })
                fa["part_numbers"].add(ln_p_num)
                fa["file_paths"].add(norm_path)
                fa["mapped_lines_count"] += 1
                if ln_fixes:
                    fa["fixed_lines_count"] += 1

        by_file[norm_path] = file_line_entries
        parts_files_map[p_num].append({
            "file_index": int(f.get("index") or 0),
            "raw_path": f.get("path") or norm_path,
            "normalized_path": norm_path,
            "renamed_from": f.get("renamed_from"),
            "ext": f.get("ext") or Path(norm_path).suffix.lower(),
            "part_number": p_num,
            "total_parts": p_tot,
            "tag_start_md_line": tag_start_ln,
            "content_start_md_line": start_md_line + 1,
            "end_md_line": end_md_ln,
            "part_tag_start_line": part_tag_start,
            "part_content_start_line": part_content_start,
            "part_end_line": part_end_line,
            "file_line_count": len(content_lines),
            "expected_lines": int(f.get("expected_lines") or 0),
            "actual_lines": len(content_lines),
            "markers_paired": bool(f.get("markers_paired", True)),
            "all_metrics_match": bool(f.get("all_metrics_match", False)),
            "source_frame_ids": sorted(correlated_frames_set) if correlated_frames_set else file_fids,
            "col0_risk_count": len(file_col0),
            "fixed_lines_count": fix_lines_count,
            "total_fixes_count": sum(len(v) for v in file_fixes.values()),
        })

    # Assemble parts hierarchy
    parts_hierarchy: List[Dict[str, Any]] = []
    seen_parts: Set[int] = set()
    for seg in part_segments:
        p_num = int(seg["part_number"])
        seen_parts.add(p_num)
        p_files = parts_files_map.get(p_num, [])
        parts_hierarchy.append({
            **seg,
            "files_count": len(p_files),
            "mapped_file_lines": sum(int(pf["file_line_count"]) for pf in p_files),
            "col0_risk_lines": sum(int(pf["col0_risk_count"]) for pf in p_files),
            "fixed_lines_count": sum(int(pf["fixed_lines_count"]) for pf in p_files),
            "files": p_files,
        })
    for p_num, p_files in sorted(parts_files_map.items()):
        if p_num not in seen_parts:
            parts_hierarchy.append({
                "part_number": p_num,
                "total_parts": max(len(part_segments), p_num),
                "part_name": f"Part {p_num}",
                "project_id": "",
                "bundle_start_line": min(pf["tag_start_md_line"] for pf in p_files),
                "bundle_end_line": max(pf["end_md_line"] for pf in p_files),
                "line_count": 0,
                "files_count": len(p_files),
                "mapped_file_lines": sum(int(pf["file_line_count"]) for pf in p_files),
                "col0_risk_lines": sum(int(pf["col0_risk_count"]) for pf in p_files),
                "fixed_lines_count": sum(int(pf["fixed_lines_count"]) for pf in p_files),
                "files": p_files,
            })

    by_frame_serialized: Dict[str, Dict[str, Any]] = {}
    for fid, fa in frame_accumulator.items():
        by_frame_serialized[fid] = {
            **fa,
            "part_numbers": sorted(fa["part_numbers"]),
            "file_paths": sorted(fa["file_paths"]),
        }

    return {
        "hierarchy_version": 2,
        "bundle": {
            "total_parts": len(parts_hierarchy),
            "total_bundle_lines": sum(int(p.get("line_count") or 0) for p in parts_hierarchy),
            "total_mapped_files": len(by_file),
            "total_mapped_lines": len(by_bundle_line),
            "total_correlated_frames": len(by_frame_serialized),
        },
        "parts": parts_hierarchy,
        "by_file": by_file,
        "by_bundle_line": by_bundle_line,
        "by_md_line": by_bundle_line,  # backward-compatible alias
        "by_part_line": by_part_line,
        "by_frame": by_frame_serialized,
    }


# ---------------------------------------------------------------------------
# 2. Boundary Artifact Stripping & Structural Anomaly Detection
# ---------------------------------------------------------------------------

def strip_file_extraction_artifacts(
    content: str,
    ext: str,
    file_path: str = "",
) -> Tuple[str, int, List[Dict[str, Any]], List[Dict[str, Any]]]:
    """
    Removes OCR markdown-dump boundary artifacts from an extracted VFS file:
      - Leading metadata remnants (`chars="28208" -->`) and leaked opening code fences (`'css`, `css`, `**'env`, ```ts)
      - Trailing closing fences (```)
      - Appended multi-part bundle headers (`# ... (Part 2 of 3)` / `> **Generated by Analyser**` / `## Directory Structure`)
    Also detects structural anomalies (≥ 10 consecutive blank lines, severe brace imbalance / EOF truncation).

    Returns:
      `(cleaned_content, leading_lines_stripped, boundary_fixes, structural_anomalies)`
    """
    lines = (content or "").split("\n")
    boundary_fixes: List[Dict[str, Any]] = []
    anomalies: List[Dict[str, Any]] = []
    leading_stripped = 0

    # 1. Strip leaked top metadata/fence lines (up to 3 leading lines)
    ext = _norm_ext(ext, file_path)
    for _ in range(3):
        if not lines:
            break
        first = lines[0].strip()
        if LEAKED_META_TAIL_RE.match(first):
            removed = lines.pop(0)
            leading_stripped += 1
            boundary_fixes.append({
                "rule_id": "BOUNDARY_LEAKED_META_HEADER",
                "category": "boundary_cleanup",
                "file_line": leading_stripped,
                "before": removed,
                "after": "",
                "description": "Stripped leaked CODESCAN metadata tail at start of file",
            })
        elif LEAKED_OPEN_FENCE_RE.match(first) and ext.lower() != ".md":
            removed = lines.pop(0)
            leading_stripped += 1
            boundary_fixes.append({
                "rule_id": "BOUNDARY_LEAKED_OPEN_FENCE",
                "category": "boundary_cleanup",
                "file_line": leading_stripped,
                "before": removed,
                "after": "",
                "description": f"Stripped leaked opening code fence ({first!r}) at start of file",
            })
        else:
            break

    # 2. Trim appended multi-part bundle headers (`# ... (Part N of M)` / `> **Generated by Analyser**`)
    if ext.lower() != ".md":
        cut_idx: Optional[int] = None
        for idx, raw_ln in enumerate(lines):
            st = raw_ln.strip()
            if PART_HEADER_RE.match(st) or GENERATED_BY_ANALYSER_RE.match(st):
                # Confirm it's genuinely a bundle boundary header (followed by Analyser / Directory Structure)
                lookahead = "\n".join(lines[idx : min(len(lines), idx + 8)])
                if (
                    "Generated by Analy" in lookahead
                    or "Directory Structure" in lookahead
                    or "Files in this part" in lookahead
                ):
                    cut_idx = idx
                    break
        if cut_idx is not None and cut_idx > 0:
            # Trim blank lines immediately preceding the appended part header
            trim_end = cut_idx
            while trim_end > 0 and not lines[trim_end - 1].strip():
                trim_end -= 1
            removed_count = len(lines) - trim_end
            header_preview = lines[cut_idx].strip()
            lines = lines[:trim_end]
            boundary_fixes.append({
                "rule_id": "BOUNDARY_TRIM_PART_HEADER_BLEED",
                "category": "boundary_cleanup",
                "file_line": trim_end + 1,
                "before": f"{header_preview} (+{removed_count - 1} lines)",
                "after": "",
                "description": f"Trimmed {removed_count} appended multi-part bundle header/tree lines at EOF",
            })
            anomalies.append({
                "type": "part_boundary_bleed_trimmed",
                "severity": "warning",
                "file_path": file_path,
                "trimmed_lines": removed_count,
                "detail": f"Appended bundle part header '{header_preview}' trimmed ({removed_count} lines).",
            })

    # 3. Strip trailing leaked closing code fence (```)
    while lines and not lines[-1].strip() and len(lines) > 1 and BARE_CLOSE_FENCE_RE.match(lines[-2].strip()):
        lines.pop()
    if lines and ext.lower() != ".md" and BARE_CLOSE_FENCE_RE.match(lines[-1].strip()):
        removed = lines.pop()
        boundary_fixes.append({
            "rule_id": "BOUNDARY_LEAKED_CLOSE_FENCE",
            "category": "boundary_cleanup",
            "file_line": len(lines) + 1,
            "before": removed,
            "after": "",
            "description": "Stripped leaked closing markdown fence (```) at EOF",
        })

    # 4. Detect structural anomalies (sparse blank-line corruption / brace imbalance)
    max_blank_run = 0
    cur_blank = 0
    non_empty_count = 0
    for ln in lines:
        if not ln.strip():
            cur_blank += 1
            if cur_blank > max_blank_run:
                max_blank_run = cur_blank
        else:
            cur_blank = 0
            non_empty_count += 1

    if max_blank_run >= 10:
        anomalies.append({
            "type": "sparse_blank_line_dump",
            "severity": "critical" if (len(lines) > 100 and non_empty_count < len(lines) * 0.4) else "warning",
            "file_path": file_path,
            "max_consecutive_blanks": max_blank_run,
            "total_lines": len(lines),
            "non_empty_lines": non_empty_count,
            "detail": f"Detected {max_blank_run} consecutive blank lines ({non_empty_count}/{len(lines)} non-empty); possible stray OCR fragment dump.",
        })

    if ext.lower() in CODE_EXTS or ext.lower() in CSS_EXTS:
        joined = "\n".join(lines)
        brace_delta = joined.count("{") - joined.count("}")
        if abs(brace_delta) >= 5:
            anomalies.append({
                "type": "severe_brace_imbalance",
                "severity": "warning",
                "file_path": file_path,
                "brace_delta": brace_delta,
                "detail": f"Brace balance delta {brace_delta:+d} suggests EOF truncation or mangled block delimiters.",
            })

    return "\n".join(lines), leading_stripped, boundary_fixes, anomalies


# ---------------------------------------------------------------------------
# 3. Cross-File VFS Filename & Import Path Auto-Normalization
# ---------------------------------------------------------------------------

def _ocr_path_skeleton(p: str) -> str:
    """Normalizes a path into an OCR-confusion-invariant skeleton for fuzzy matching."""
    s = p.lower().replace("\\", "/")
    s = re.sub(r"[0o]", "0", s)
    s = re.sub(r"[1li|/]", "", s)
    s = re.sub(r"[\s_\-]+", "", s)
    return s


def normalize_vfs_filenames_and_imports(
    vfs_files: List[Dict[str, Any]],
    directory_tree: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """
    Cross-references all relative import specifiers across VFS files AND `directory_tree` entries
    against VFS file paths to detect & repair OCR-corrupted filenames:
      - Casing mismatches (`ConvertworkbookPanel.tsx` -> `ConvertWorkbookPanel.tsx`)
      - Digit/letter swaps (`Copilot0verlay.tsx` -> `CopilotOverlay.tsx`, `Database0bjectPicker.tsx`)
      - Path-separator merges (`src/web/dagllayout.ts` -> `src/web/dag/layout.ts`)
      - Corrupted stems uniquely matching an unresolved import (`figma-line -kflow.ts` -> `figma-workflow.ts`)
    Mutates `vfs_files` entries in place (`normalized_path`, `renamed_from`) and returns `filename_repairs`.
    """
    filename_repairs: List[Dict[str, Any]] = []
    if not vfs_files:
        return filename_repairs

    # Build authoritative expected paths from: (a) relative imports across VFS, (b) directory_tree
    expected_from_imports: Set[str] = set()
    expected_from_tree: Set[str] = set()

    if isinstance(directory_tree, dict):
        for entry in directory_tree.get("entries") or []:
            ep = _norm_rel(str(entry.get("path") or entry.get("normalized_path") or entry if isinstance(entry, dict) else entry))
            if ep and "." in Path(ep).name:
                expected_from_tree.add(ep)

    # Scan relative imports in every code file
    for f in vfs_files:
        fp = _norm_rel(f.get("normalized_path") or f.get("path") or "")
        ext = (f.get("ext") or Path(fp).suffix).lower()
        if ext not in CODE_EXTS:
            continue
        base_dir = posixpath.dirname(fp)
        content = f.get("content") or ""
        for m in RELATIVE_IMPORT_RE.finditer(content):
            spec = m.group(1) or m.group(2)
            if not spec:
                continue
            target = _norm_rel(posixpath.normpath(posixpath.join(base_dir, spec)))
            if target.endswith(".js"):
                expected_from_imports.add(target[:-3] + ".ts")
                expected_from_imports.add(target[:-3] + ".tsx")
                expected_from_imports.add(target)
            elif target.endswith(".css"):
                expected_from_imports.add(target)
            elif not Path(target).suffix:
                expected_from_imports.add(target + ".ts")
                expected_from_imports.add(target + ".tsx")
                expected_from_imports.add(target + ".js")
            else:
                expected_from_imports.add(target)

    # Index current exact VFS paths
    current_exact: Set[str] = {
        _norm_rel(f.get("normalized_path") or f.get("path") or "")
        for f in vfs_files
        if f.get("normalized_path") or f.get("path")
    }

    # Combine authoritative candidates (imports first, then directory tree)
    authoritative_missing: List[Tuple[str, str]] = []
    for p in sorted(expected_from_imports):
        if p not in current_exact:
            authoritative_missing.append((p, "relative_import"))
    for p in sorted(expected_from_tree):
        if p not in current_exact and p not in expected_from_imports:
            authoritative_missing.append((p, "directory_tree"))

    if not authoritative_missing:
        return filename_repairs

    # Helper indexes on missing authoritative targets
    by_lower: Dict[str, Tuple[str, str]] = {}
    by_zero_o: Dict[str, Tuple[str, str]] = {}
    by_skeleton: Dict[str, List[Tuple[str, str]]] = defaultdict(list)

    for auth_p, src in authoritative_missing:
        by_lower.setdefault(auth_p.lower(), (auth_p, src))
        zo = re.sub(r"[0o]", "0", auth_p.lower())
        by_zero_o.setdefault(zo, (auth_p, src))
        by_skeleton[_ocr_path_skeleton(auth_p)].append((auth_p, src))

    claimed_targets: Set[str] = set()

    for f in vfs_files:
        if f.get("tag_status") == "generated":
            continue
        cur = _norm_rel(f.get("normalized_path") or f.get("path") or "")
        if not cur:
            continue
        # If cur is already an exact match in expected_from_imports, keep it
        if cur in expected_from_imports:
            continue

        cur_ext = Path(cur).suffix.lower()
        match_target: Optional[str] = None
        match_source = ""
        reason = ""

        # Strategy 1: Exact case-insensitive match (symmetric-letter casing fix)
        cand = by_lower.get(cur.lower())
        if cand and cand[0] != cur and cand[0] not in claimed_targets and Path(cand[0]).suffix.lower() == cur_ext:
            match_target, match_source = cand
            reason = "case_mismatch"

        # Strategy 2: Digit/letter 0 <-> O match (`Copilot0verlay` -> `CopilotOverlay`)
        if not match_target:
            zo_key = re.sub(r"[0o]", "0", cur.lower())
            cand = by_zero_o.get(zo_key)
            if cand and cand[0] != cur and cand[0] not in claimed_targets and Path(cand[0]).suffix.lower() == cur_ext:
                match_target, match_source = cand
                reason = "digit_letter_swap"

        # Strategy 3: Path-separator merge (`dagllayout.ts` -> `dag/layout.ts`, `daglConfigSteps.tsx` -> `dag/ConfigSteps.tsx`)
        if not match_target:
            skel = _ocr_path_skeleton(cur)
            cands = [
                (ap, src)
                for ap, src in by_skeleton.get(skel, [])
                if ap != cur and ap not in claimed_targets and Path(ap).suffix.lower() == cur_ext
            ]
            if len(cands) == 1:
                match_target, match_source = cands[0]
                reason = "path_separator_merge"

        # Strategy 4: Same directory + same extension + shared prefix/suffix (e.g. `figma-line -kflow.ts` -> `figma-workflow.ts`)
        if not match_target and (" " in Path(cur).name or " -k" in cur or "--" in Path(cur).name):
            cur_dir = posixpath.dirname(cur)
            cur_stem = Path(cur).stem.lower()
            fuzzy_cands: List[Tuple[float, str, str]] = []
            for ap, src in authoritative_missing:
                if ap in claimed_targets or Path(ap).suffix.lower() != cur_ext:
                    continue
                if posixpath.dirname(ap).lower() != cur_dir.lower():
                    continue
                ap_stem = Path(ap).stem.lower()
                ratio = difflib.SequenceMatcher(None, cur_stem, ap_stem).ratio()
                if ratio >= 0.55 and (cur_stem[:4] == ap_stem[:4] or cur_stem[-4:] == ap_stem[-4:]):
                    fuzzy_cands.append((ratio, ap, src))
            fuzzy_cands.sort(reverse=True)
            if len(fuzzy_cands) == 1 or (len(fuzzy_cands) > 1 and fuzzy_cands[0][0] - fuzzy_cands[1][0] >= 0.15):
                match_target, match_source = fuzzy_cands[0][1], fuzzy_cands[0][2]
                reason = "corrupted_stem_fuzzy"

        if match_target:
            claimed_targets.add(match_target)
            f["renamed_from"] = cur
            f["normalized_path"] = match_target
            f["path"] = match_target
            f["short_name"] = Path(match_target).name
            filename_repairs.append({
                "rule_id": f"FILENAME_{reason.upper()}",
                "category": "filename_repair",
                "old_path": cur,
                "new_path": match_target,
                "reason": reason,
                "matched_by": match_source,
                "tag_start_md_line": int(f.get("tag_start_md_line") or f.get("start_md_line") or 0),
                "source_frame_ids": list(f.get("source_frame_ids") or []),
            })

    return filename_repairs


# ---------------------------------------------------------------------------
# 4. Column-0 Lost-Indentation Risk Detector
# ---------------------------------------------------------------------------

TOP_LEVEL_START_RE = re.compile(
    r"^(?:import\b|export\b|function\b|async\s+function\b|class\b|interface\b|type\b|enum\b|"
    r"declare\b|module\b|namespace\b|/\*\*|/\*|\*/|//|@media\b|@keyframes\b|@import\b|"
    r"[}\])];?\s*$)"
)


def detect_col0_risk_lines(lines: List[str], ext: str) -> Set[int]:
    """
    Identifies 1-based line numbers that start at column 0 inside an indented block
    (where surrounding non-empty lines within ±3 lines are indented >= 2 spaces).
    Empirically, >60% of OCR code corruptions cluster on these lost-indentation lines.
    """
    risk_lines: Set[int] = set()
    if _norm_ext(ext) not in (CODE_EXTS | CSS_EXTS | JSON_EXTS):
        return risk_lines
    ext = _norm_ext(ext)

    n = len(lines)
    indents: List[Optional[int]] = []
    for ln in lines:
        if not ln.strip():
            indents.append(None)
        else:
            indents.append(len(ln) - len(ln.lstrip(" \t")))

    for i, ln in enumerate(lines):
        if indents[i] != 0:
            continue
        stripped = ln.strip()
        if not stripped:
            continue
        if ext.lower() in CODE_EXTS and TOP_LEVEL_START_RE.match(stripped):
            continue
        if ext.lower() in CSS_EXTS and stripped.startswith((".", "#", ":", "@", "/*", "*/", "}", "body", "html", "button", "input", "div", "span")):
            continue
        # Look for nearest non-empty line before and after (within 4 lines)
        prev_indent = None
        for j in range(i - 1, max(-1, i - 5), -1):
            if indents[j] is not None:
                prev_indent = indents[j]
                break
        next_indent = None
        for j in range(i + 1, min(n, i + 5)):
            if indents[j] is not None:
                next_indent = indents[j]
                break
        if prev_indent is not None and prev_indent >= 2 and (next_indent is None or next_indent >= 2):
            risk_lines.add(i + 1)

    return risk_lines


# ---------------------------------------------------------------------------
# 5. Line-Level Context-Aware OCR Character & Multi-Char Auto-Resolution
# ---------------------------------------------------------------------------

def collect_declared_symbols(vfs_files: List[Dict[str, Any]]) -> Dict[str, str]:
    """
    Collects unambiguous project-declared identifier names across VFS code files:
      `lowercase_name -> canonical_declared_name`
    Only keeps symbols where a single canonical casing dominates (avoids collisions).
    """
    counts_by_lower: Dict[str, Counter] = defaultdict(Counter)
    for f in vfs_files:
        ext = (f.get("ext") or Path(f.get("normalized_path") or f.get("path") or "").suffix).lower()
        if ext not in CODE_EXTS:
            continue
        content = f.get("content") or ""
        for m in DECLARED_SYMBOL_RE.finditer(content):
            name = m.group(1)
            # Only consider camelCase or PascalCase identifiers (contain at least one uppercase and one lowercase)
            if any(c.isupper() for c in name) and any(c.islower() for c in name):
                counts_by_lower[name.lower()][name] += 1

    result: Dict[str, str] = {}
    for low, ctr in counts_by_lower.items():
        if len(ctr) == 1:
            result[low] = next(iter(ctr.keys()))
        else:
            top2 = ctr.most_common(2)
            if top2[0][1] >= top2[1][1] * 2:
                result[low] = top2[0][0]
    return result


def auto_resolve_ocr_line(
    line: str,
    ext: str = ".ts",
    col0_risk: bool = False,
    declared_symbols: Optional[Dict[str, str]] = None,
) -> Tuple[str, List[Dict[str, Any]]]:
    """
    Applies high-precision, context-aware pre-compile OCR character & combination auto-fixes
    to a single line of code / CSS / JSON / .env.

    Returns `(fixed_line, applied_fixes)` where each fix records:
      `{rule_id, category, before, after, description}`
    """
    if not line or not line.strip():
        return line, []

    ext_l = _norm_ext(ext)
    cur = line
    fixes: List[Dict[str, Any]] = []

    def _apply(rule_id: str, category: str, new_val: str, description: str) -> None:
        nonlocal cur
        if new_val != cur:
            fixes.append({
                "rule_id": rule_id,
                "category": category,
                "before": cur,
                "after": new_val,
                "description": description,
            })
            cur = new_val

    # ---- A. Non-ASCII / Fullwidth CJK Leaks (all code/CSS/JSON) ----
    if any(ord(ch) > 127 for ch in cur):
        if "\u300d" in cur:  # 」
            # In TS union lines (`'a' 」 'b'`) -> `|`, otherwise `]`
            if re.search(r"['\"`\w]\s*\u300d\s*['\"`\w]", cur):
                _apply("NONASCII_CORNER_TO_PIPE", "non_ascii_leak", cur.replace("\u300d", "|"), "Replaced fullwidth '」' with '|'")
            else:
                _apply("NONASCII_CORNER_TO_BRACKET", "non_ascii_leak", cur.replace("\u300d", "]"), "Replaced fullwidth '」' with ']'")
        if "\u3011" in cur:  # 】
            # Usually closing paren `)` (e.g. `typeof id === 'number'】 ?? []`)
            _apply("NONASCII_LENTICULAR_TO_PAREN", "non_ascii_leak", cur.replace("\u3011", ")"), "Replaced fullwidth '】' with ')'")
        if "\uff0a" in cur:  # ＊
            _apply("NONASCII_FULLWIDTH_STAR", "non_ascii_leak", cur.replace("\uff0a", "*"), "Replaced fullwidth '＊' with '*'")
        if "\uff06" in cur:  # ＆
            _apply("NONASCII_FULLWIDTH_AMP", "non_ascii_leak", cur.replace("\uff06", "&"), "Replaced fullwidth '＆' with '&'")
        if "\uff0c" in cur:  # ，
            _apply("NONASCII_FULLWIDTH_COMMA", "non_ascii_leak", cur.replace("\uff0c", ","), "Replaced fullwidth '，' with ','")
        if "\u2032" in cur:  # ′
            _apply("NONASCII_PRIME_TO_BACKTICK", "non_ascii_leak", cur.replace("\u2032", "`"), "Replaced prime '′' with backtick '`'")
        if "\uff1a" in cur:  # ：
            _apply("NONASCII_FULLWIDTH_COLON", "non_ascii_leak", cur.replace("\uff1a", ":"), "Replaced fullwidth '：' with ':'")
        if "\uff1b" in cur:  # ；
            _apply("NONASCII_FULLWIDTH_SEMI", "non_ascii_leak", cur.replace("\uff1b", ";"), "Replaced fullwidth '；' with ';'")
        if "\uff08" in cur or "\uff09" in cur:  # （ ）
            _apply("NONASCII_FULLWIDTH_PARENS", "non_ascii_leak", cur.replace("\uff08", "(").replace("\uff09", ")"), "Replaced fullwidth parentheses with ASCII '()'")
        if "\uff5b" in cur or "\uff5d" in cur:  # ｛ ｝
            _apply("NONASCII_FULLWIDTH_BRACES", "non_ascii_leak", cur.replace("\uff5b", "{").replace("\uff5d", "}"), "Replaced fullwidth braces with ASCII '{}'")
        if "\uff3b" in cur or "\uff3d" in cur:  # ［ ］
            _apply("NONASCII_FULLWIDTH_BRACKETS", "non_ascii_leak", cur.replace("\uff3b", "[").replace("\uff3d", "]"), "Replaced fullwidth brackets with ASCII '[]'")
        if "\u201c" in cur or "\u201d" in cur:  # “ ”
            if ext_l in JSON_EXTS or ext_l in YAML_EXTS or ext_l in SHELL_EXTS or ext_l in CODE_EXTS:
                _apply("NONASCII_SMART_DQUOTE", "non_ascii_leak", cur.replace("\u201c", '"').replace("\u201d", '"'), "Replaced smart double quotes with ASCII '\"'")
        if "\u2018" in cur and not re.search(r"/[^/]*\u2018[^/]*/", cur):  # ‘ (avoid regex char class)
            repl = "`" if "${" in cur else "'"
            _apply("NONASCII_LQUOTE", "non_ascii_leak", cur.replace("\u2018", repl), f"Replaced smart quote '‘' with {repl!r}")
        if "\u2019" in cur and ext_l in (JSON_EXTS | YAML_EXTS | SHELL_EXTS | CODE_EXTS) and not re.search(r"/[^/]*\u2019[^/]*/", cur):
            _apply("NONASCII_RQUOTE", "non_ascii_leak", cur.replace("\u2019", "'"), "Replaced smart right quote '’' with ASCII \"'\"")
        if "\u039b" in cur and "gv" in cur:  # Λgv -> </svg> or <g>
            _apply("NONASCII_LAMBDA_SVG", "comments_jsx", cur.replace("\u039bgv", "</svg>"), "Replaced OCR 'Λgv' with '</svg>'")

    # ---- B. JSON-specific pre-compile repairs ----
    if ext_l in JSON_EXTS:
        # Strip stray OCR tick after structural comma/brace (`        }, \``)
        if re.match(r"^\s*[\}\]],?\s+[`'\.]+$", cur):
            _apply("JSON_STRAY_TRAILING_TICK", "json_env_integrity", re.sub(r"\s+[`'\.]+$", "", cur), "Removed stray trailing tick after JSON bracket")
        # Fix `l"` / `I"` escaped-quote corruption ONLY inside JSON strings that already contain an escaped quote `\"`
        # AND still have an outer closing quote afterward — NEVER corrupt valid `"WI",` / `"API",` / `"email",` endings!
        if (
            re.match(r'^\s*"[^"]+":\s*"', cur)
            and '\\"' in cur
            and not re.fullmatch(r'\s*"[^"\\]+"\s*:\s*"[^"\\]*"\s*,?\s*', cur)
        ):
            fixed_j = re.sub(r'(?<=[^\\])I"(?=\s*[,.\sA-Za-z][^"]*?"\s*,?\s*$)', r'\\"', cur)
            fixed_j = re.sub(r'(?<=[^\\l])l"(?=\s*[,.\s][^"]*?"\s*,?\s*$)', r'\\"', fixed_j)
            _apply("JSON_ESCAPED_QUOTE_OCR", "json_env_integrity", fixed_j, "Repaired OCR 'l\"'/'I\"' escaped quote inside JSON string")
        # Fix invalid `\l` backslash escape in Windows paths inside JSON
        if "\\l" in cur or "\\I" in cur:
            fixed_p = cur.replace("\\l\\", "\\\\").replace("\\I\\", "\\\\")
            _apply("JSON_BAD_BACKSLASH_ESCAPE", "json_env_integrity", fixed_p, "Repaired invalid '\\l'/'\\I' path escape in JSON")
        return cur, fixes

    # ---- C. CSS-specific pre-compile repairs ----
    if ext_l in CSS_EXTS:
        # `1inear-gradient` -> `linear-gradient`
        if "1inear-gradient" in cur:
            _apply("CSS_LINEAR_GRADIENT_1", "digit_letter_swaps", cur.replace("1inear-gradient", "linear-gradient"), "Replaced '1inear-gradient' with 'linear-gradient'")
        # Merged pixel values (`9px10px` / `8px1opx` -> `9px 10px` / `8px 1opx`, `0 03opx` -> `0 0 3opx`)
        css_sp = re.sub(r"(\d+[oO]?\d*px)(\d+[oO]?\d*px)", r"\1 \2", cur)
        css_sp = re.sub(r"\b0\s+0(\d+[oO]?\d*px)", r"0 0 \1", css_sp)
        if css_sp != cur:
            _apply("CSS_MERGED_VALUES", "merged_tokens", css_sp, "Inserted missing space between merged CSS numeric values")
        # `4opx`, `1o0%`, `3opx`, `1opx`
        css_num = re.sub(
            r"\b(\d+)[oO](\d*)(px|%|em|rem|vh|vw|s|ms)(?![A-Za-z0-9_])",
            lambda m: f"{m.group(1)}0{m.group(2).replace('o', '0').replace('O', '0')}{m.group(3)}",
            cur,
        )
        if css_num != cur:
            _apply("CSS_UNIT_ZERO_O", "digit_letter_swaps", css_num, "Fixed 'o'/'O' -> '0' in CSS dimension unit")
        # `font-weight: 6oo` / `7oo` / `4oo` / `5oo`
        css_wt = re.sub(r"\b(font-weight\s*:\s*\d)[oO]{2}\b", r"\g<1>00", cur)
        if css_wt != cur:
            _apply("CSS_FONT_WEIGHT_OO", "digit_letter_swaps", css_wt, "Fixed 'oo' -> '00' in CSS font-weight")
        # `min-width: O` / `padding: O` / `minmax(o, 1fr)`
        css_z = re.sub(r"(:\s*)[oO](\s*[;!}])", r"\g<1>0\2", cur)
        css_z = re.sub(r"\bminmax\(\s*[oO]\s*,", "minmax(0,", css_z)
        if css_z != cur:
            _apply("CSS_SOLO_ZERO_O", "digit_letter_swaps", css_z, "Fixed standalone 'O'/'o' -> '0' in CSS property")
        # Hex colors with 'o'/'O' (`#eof2fe`, `#a7f3do`, `#1o232e`, `#6oa5fa`)
        def _fix_hex(m: re.Match) -> str:
            hx = m.group(1)
            if len(hx) in (3, 6, 8) and re.fullmatch(r"[0-9a-fA-FoO]+", hx) and ("o" in hx or "O" in hx):
                return "#" + hx.replace("o", "0").replace("O", "0")
            return m.group(0)
        css_hex = re.sub(r"#([0-9a-fA-FoO]{3,8})\b", _fix_hex, cur)
        if css_hex != cur:
            _apply("CSS_HEX_ZERO_O", "digit_letter_swaps", css_hex, "Fixed 'o'/'O' -> '0' in CSS hex color")
        # Corrupted empty content (`content: -';` -> `content: '';`)
        if "content:" in cur and ("-'" in cur or "-''" in cur):
            _apply("CSS_EMPTY_CONTENT_QUOTE", "template_quotes", re.sub(r"content:\s*-'{1,2}", "content: ''", cur), "Repaired OCR empty CSS content string")
        # Attribute selector closing `[type="checkbox"J` / `j]`
        css_attr = re.sub(r'(\[[^\]]*"[^"]*")([jJ])(?=[\s:,{\)])', r"\1]", cur)
        if css_attr != cur:
            _apply("CSS_ATTR_BRACKET_J", "delimiters_brackets", css_attr, "Replaced OCR 'j'/'J' with ']' in CSS attribute selector")
        # Duplicate brace tail `}color);}`
        css_dup = re.sub(r"\}[a-zA-Z0-9_-]+\);\}", "}", cur)
        if css_dup != cur:
            _apply("CSS_DUPLICATE_TAIL", "delimiters_brackets", css_dup, "Removed OCR duplicated CSS closing fragment")
        return cur, fixes

    # ---- D. TypeScript / TSX / JavaScript Pre-Compile Rules ----
    if ext_l not in CODE_EXTS:
        return cur, fixes

    # D0. Split merged keywords/tokens first so downstream statement rules see clean keywords
    for rule_id, pat, repl, desc in MERGED_TOKEN_RULES:
        if pat.search(cur):
            _apply(rule_id, "merged_tokens", pat.sub(repl, cur), desc)

    # D0b. Leading stray gutter digits/chars before top-level keywords, and `Const ` -> `const `
    lead_bleed = re.sub(
        r"^(\s*)(?:[oO]\d{0,3}|[iIl]\d{0,2})(?=\s+(?:import|export|const|let|var|type|interface|function|class|async)\b)\s+",
        r"\1",
        cur,
    )
    if lead_bleed != cur:
        _apply("BOUNDARY_GUTTER_PREFIX_BLEED", "boundary_cleanup", lead_bleed, "Stripped OCR stray gutter prefix before top-level declaration")

    kw_case = re.sub(r"^(\s*(?:export\s+)?)Const(\s+)", r"\1const\2", cur)
    if kw_case != cur:
        _apply("SYMMETRIC_CONST_CASE", "symmetric_case", kw_case, "Restored OCR capitalized keyword 'Const' -> 'const'")

    # D0c. `[[ ` OCR corruption of `// ` single-line comments (e.g. `[[ ================`)
    if re.match(r"^\s*\[\[\s+", cur):
        _apply("COMMENT_DOUBLE_BRACKET_OCR", "comments_jsx", re.sub(r"^(\s*)\[\[(\s+)", r"\1//\2", cur), "Replaced OCR '[[' line comment with '//'")

    # D0d. Missing closing `}` before `from '...'` in single-line imports (`import { a, b  from 'react';`)
    if "import" in cur and "{" in cur and "}" not in cur and "from " in cur:
        imp_brace = re.sub(
            r"^(\s*import\s+(?:type\s+)?(?:[A-Za-z_$][\w$]*\s*,\s*)?\{[^}]+?)\s+(from\s+['\"][^'\"]+['\"])",
            r"\1 } \2",
            cur,
        )
        if imp_brace != cur:
            _apply("DELIM_IMPORT_MISSING_CLOSE_BRACE", "delimiters_brackets", imp_brace, "Restored missing closing '}' before 'from' in import statement")

    stripped = cur.strip()

    # D1. JSDoc & JSX delimiter combinations (`[>>`, `>[`, `[>`, `>[>`, `>>`)
    if stripped == "[>>":
        _apply("JSDOC_OPEN_COMBO", "comments_jsx", cur.replace("[>>", "/**"), "Replaced OCR '[>>' with JSDoc '/**'")
    elif stripped == ">[":
        _apply("JSDOC_CLOSE_COMBO", "comments_jsx", cur.replace(">[", "*/"), "Replaced OCR '>[' with JSDoc '*/'")
    elif "[>>" in cur and ">[" in cur:
        _apply("JSDOC_INLINE_COMBO", "comments_jsx", cur.replace("[>>", "/**").replace(">[", "*/"), "Replaced inline OCR '[>>' / '>[' with '/**' / '*/'")

    if ext_l in (".tsx", ".jsx"):
        if ">[>>" in cur:
            _apply("JSX_CLOSE_ANCHOR", "comments_jsx", cur.replace(">[>>", "</a>"), "Replaced OCR '>[>>' with '</a>'")
        if stripped in (">[>", ">[>;", ">[>)", ">[>},"):
            _apply("JSX_FRAG_CLOSE", "comments_jsx", cur.replace(">[>", "</>"), "Replaced OCR '>[>' with JSX Fragment '</>'")
        elif stripped == ">>":
            _apply("JSX_FRAG_OPEN", "comments_jsx", cur.replace(">>", "<>"), "Replaced OCR '>>' with JSX Fragment '<>'")
        elif "[>" in cur and not re.search(r"\[>=", cur):
            _apply("JSX_SELF_CLOSE_BRACKET", "comments_jsx", cur.replace("[>", "/>"), "Replaced OCR '[>' with JSX self-closing '/>'")

    # D2. Corrupted arrow `= >` -> `=>`
    if "= >" in cur:
        _apply("OP_SPLIT_ARROW", "delimiters_brackets", cur.replace("= >", "=>"), "Joined split arrow '= >' -> '=>'")

    # D3. Logical OR (`ll`, `Il`, `II`, `I Il`, `|l`, `l|`, `I|`)
    or_fixed = re.sub(r"(?<=[\w\)\]'\"`])\s+(?:I\s+Il|ll|Il|II|\|l|l\||I\|)\s+(?=[\w!\(\['\"`])", " || ", cur)
    if or_fixed != cur:
        _apply("OP_LOGICAL_OR_OCR", "operators_pipes_escapes", or_fixed, "Replaced OCR 'll'/'Il'/'II'/'I Il'/'|l' with logical OR '||'")

    # D4. TypeScript Union Pipe (`I` / `l` between TS types)
    if ext_l in TS_EXTS:
        union_fixed = re.sub(
            r"\b(string|number|boolean|any|void|null|undefined|unknown|never|Record<[^>]+>|JSX\.Element|HTMLElement|HTMLInputElement|HTMLSelectElement|HTMLTextAreaElement|HTMLDivElement)\s+[Il]\s+(?=(?:string|number|boolean|any|void|null|undefined|unknown|never|HTMLElement|HTMLSelectElement|HTMLTextAreaElement|Record<|Array<|\{))",
            r"\1 | ",
            cur,
        )
        union_fixed = re.sub(
            r"\b(string|number|boolean|number\[\]|string\[\])\s+l(undefined|null)\b",
            r"\1 | \2",
            union_fixed,
        )
        # Leading union branch `I { kind:` -> `| { kind:`
        union_fixed = re.sub(r"^(\s*)I(\s+\{\s*[a-zA-Z_])", r"\1|\2", union_fixed)
        if union_fixed != cur:
            _apply("TS_UNION_PIPE_OCR", "operators_pipes_escapes", union_fixed, "Replaced OCR 'I'/'l' with TypeScript union '|'")

    # D5. Template literals & broken `${...}` interpolations & empty strings
    # Broken interpolation delimiters: `$(ident}`, `${ident)`, `$ident}`, `$s{...}`, `/s{...}` in URL strings
    interp_fixed = re.sub(r"\$\(([A-Za-z_][A-Za-z0-9_.\[\]?]*)\}", r"${\1}", cur)
    interp_fixed = re.sub(r"\$\{([A-Za-z_][A-Za-z0-9_.\[\]?]*)\)(?=[^)]*(?:[`'\"]|$))", r"${\1}", interp_fixed)
    interp_fixed = re.sub(r"(?<!\$)\$([A-Za-z_][A-Za-z0-9_]*)\}", r"${\1}", interp_fixed)
    interp_fixed = re.sub(r"\$s\{", "${", interp_fixed)
    interp_fixed = re.sub(r"(/[a-zA-Z0-9_-]+/)s\{", r"\1${", interp_fixed)
    if interp_fixed != cur:
        _apply("TPL_BROKEN_INTERP", "template_quotes", interp_fixed, "Repaired broken template interpolation delimiters -> '${...}'")

    # Missing opening backtick on URL template call (`fetch(/api/.../${...}')` -> ``fetch(`/api/.../${...}`)``)
    url_tpl = re.sub(r"(\(\s*)(/[a-zA-Z0-9_./-]*\$\{[^'\n)]*\}[a-zA-Z0-9_./?-]*)'", r"\1`\2`", cur)
    if url_tpl != cur:
        _apply("TPL_MISSING_OPEN_BACKTICK_URL", "template_quotes", url_tpl, "Restored backticks around URL template literal")

    # Single-quoted string containing `${...}` -> backticks
    if "${" in cur and "'" in cur and "`" not in cur:
        tpl_fixed = re.sub(r"'([^'\n]*\$\{[^'\n]*\}(?:[^'\n]*))'", r"`\1`", cur)
        if tpl_fixed != cur:
            _apply("TPL_SINGLE_QUOTE_TO_BACKTICK", "template_quotes", tpl_fixed, "Converted single-quoted template literal containing '${...}' to backticks")

    # Corrupted empty strings `-'`, `-''`, `useState(')` -> `''`
    empty_fixed = re.sub(r"(\?|\:|\?\?|=|\(|,)\s*-'{1,2}(?=\s*[,;)\]}])", r"\1 ''", cur)
    empty_fixed = re.sub(r"(\?\s*[^:;]+:\s*);(\s*)$", r"\1'' ;\2", empty_fixed).replace("'' ;", "'';")
    empty_fixed = re.sub(r"\b(use[Ss]tate|useRef)\(\s*'\s*\)", r"\1('')", empty_fixed)
    if empty_fixed != cur:
        _apply("STR_EMPTY_QUOTE_OCR", "template_quotes", empty_fixed, "Restored corrupted empty string literal ''")

    # D6. Closing brackets/parens/braces combinations
    # `}];` or `}};` at statement end -> `});` (when line starts with whitespace + closers, e.g. callback/test end)
    if re.match(r"^\s*\}\];\s*$", cur):
        _apply("DELIM_CLOSE_OBJ_BRACKET_SEMI", "delimiters_brackets", cur.replace("}];", "});"), "Replaced OCR '}];' with '});'")
    elif re.match(r"^\s*\}\};\s*$", cur):
        _apply("DELIM_CLOSE_DOUBLE_BRACE_SEMI", "delimiters_brackets", cur.replace("}};", "});"), "Replaced OCR '}};' with '});'")
    elif re.match(r"^\s*\}\}\];\s*$", cur):
        _apply("DELIM_CLOSE_TRIPLE_SEMI", "delimiters_brackets", cur.replace("}}];", "}));"), "Replaced OCR '}}];' with '}));'")
    elif re.match(r"^\s*\]\s*;\s*\[\s*$", cur) or re.match(r"^\s*\}\s*;\s*\{\s*$", cur):
        _apply("DELIM_TERNARY_PARENS", "delimiters_brackets", re.sub(r"[\]\}]\s*;\s*[\[\{]", ") : (", cur), "Replaced OCR ternary separator '] ; [' / '} ; {' with ') : ('")

    # `{))` -> `}))` (e.g. `y: index * ROW_HEIGHT {));`)
    if "{))" in cur:
        _apply("DELIM_INVERTED_CLOSE_BRACE", "delimiters_brackets", cur.replace("{))", "}))"), "Replaced OCR '{))' with '}))'")

    # `Array<l prop:` -> `Array<{ prop:`
    arr_fixed = re.sub(r"\bArray<l\s+", "Array<{ ", cur)
    if arr_fixed != cur:
        _apply("DELIM_ARRAY_OPEN_BRACE", "delimiters_brackets", arr_fixed, "Replaced OCR 'Array<l ' with 'Array<{ '")

    # Empty array bracket corruption: `string[l`, `string[J`, `?? [l)` -> `[]`
    empty_arr_fixed = re.sub(r"\[[lJ](?=[\s,;)\]}|&?]|$)", "[]", cur)
    if empty_arr_fixed != cur:
        _apply("DELIM_EMPTY_ARRAY_BRACKET_OCR", "delimiters_brackets", empty_arr_fixed, "Replaced OCR '[l'/'[J' with '[]'")

    # `] {` -> `) {` on standalone closing paren line
    if re.match(r"^\s*\]\s*\{\s*$", cur):
        _apply("DELIM_CLOSE_PAREN_BRACE", "delimiters_brackets", cur.replace("]", ")"), "Replaced OCR '] {' with ') {'")

    # Missing opening `{` on array-of-objects literal item (`   value: 'a', label: 'A' },`)
    if "{" not in cur and re.match(r"^(\s+)[a-zA-Z_]\w*\s*:\s*[^,{]+\}\s*,?\s*$", cur):
        _apply("DELIM_OBJ_LITERAL_MISSING_OPEN_BRACE", "delimiters_brackets", re.sub(r"^(\s+)", r"\1{ ", cur, count=1), "Restored missing opening '{' on object literal line")

    # JSX expression opening `[` instead of `{` (`<code>[activeSchema}</code>`)
    if ext_l in (".tsx", ".jsx") and re.search(r">\[([A-Za-z_][A-Za-z0-9_.?]*)\}<", cur):
        _apply("JSX_EXPR_OPEN_BRACKET", "comments_jsx", re.sub(r">\[([A-Za-z_][A-Za-z0-9_.?]*)\}<", r">{\1}<", cur), "Replaced OCR '>[ident}<' with '>{ident}<'")

    # Trailing `j` or `J` replacing `]` after quoted strings / identifiers inside brackets (`['a'J.` / `[openj` / `identJ)`)
    j_fixed = re.sub(r"(['\"])([jJ])(?=\s*[\.\,\;\)\}\]]|$)", r"\1]", cur)
    j_fixed = re.sub(r"\[([A-Za-z0-9_,\s-]+)([jJ])(?=\))", r"[\1]", j_fixed)
    j_fixed = re.sub(r"(\[[^\]]+\])([jJ])(?=\s*[,\;\)\.])", r"\1]", j_fixed)
    if j_fixed != cur:
        _apply("DELIM_J_TO_CLOSE_BRACKET", "delimiters_brackets", j_fixed, "Replaced OCR 'j'/'J' with closing bracket ']'")

        # Trailing `:` instead of `;` on statements, class fields, and interface/type properties
    if cur.rstrip().endswith(":") and "?" not in cur:
        if re.match(r"^\s*(?:import|export|return|throw|const|let|var|type|await|private|public|protected|readonly)\b", cur):
            _apply("PUNCT_TRAILING_COLON_TO_SEMI", "delimiters_brackets", cur.rstrip()[:-1] + ";", "Replaced trailing statement/field ':' with ';'")
        elif re.match(r"^\s+[a-zA-Z_]\w*\??\s*:\s*(?:string|number|boolean|any|unknown|void|never|null|undefined|[A-Z][A-Za-z0-9_<>\[\]| ]+):\s*$", cur):
            _apply("PUNCT_PROP_TRAILING_COLON_TO_SEMI", "delimiters_brackets", cur.rstrip()[:-1] + ";", "Replaced trailing type-property ':' with ';'")
    elif cur.rstrip().endswith(":") and re.match(r"^\s+[a-zA-Z_]\w*\?:\s*(?:string|number|boolean|any|unknown|void|never|null|undefined|[A-Z][A-Za-z0-9_<>\[\]| ]+):\s*$", cur):
        _apply("PUNCT_PROP_TRAILING_COLON_TO_SEMI", "delimiters_brackets", cur.rstrip()[:-1] + ";", "Replaced trailing optional type-property ':' with ';'")

    # Dropped TS union pipe (`string  number | boolean` -> `string | number | boolean`)
    if ext_l in TS_EXTS and "  " in cur:
        dp_fixed = re.sub(
            r"\b(string|number|boolean|null|undefined)\s{2,}(string|number|boolean|null|undefined)\b",
            r"\1 | \2",
            cur,
        )
        if dp_fixed != cur:
            _apply("TS_DROPPED_UNION_PIPE", "operators_pipes_escapes", dp_fixed, "Restored dropped TypeScript union '|' between primitive types")

    # Period `.` instead of `,` inside `import { A.B } from ...`
    if re.match(r"^\s*import\s+\{", cur) and "}" in cur:
        imp_fixed = re.sub(r"(\{[^}]*?)\b([A-Z][A-Za-z0-9_]*)\.([A-Z][A-Za-z0-9_]*)\b", r"\1\2, \3", cur)
        if imp_fixed != cur:
            _apply("PUNCT_IMPORT_DOT_TO_COMMA", "delimiters_brackets", imp_fixed, "Replaced OCR '.' with ',' in import specifier list")

    # D7. Digit ↔ Letter swaps (`0` <-> `o`/`O`, `g` -> `q`)
    digit_fixed = cur
    # Comparisons & initializers: `=== o`, `!== o`, `> o`, `< o`, `>= 1o`, `?? o`, `= O;`, `[O]`
    digit_fixed = re.sub(r"(===|!==|>=|<=|>|<|\?\?)\s+o\b", r"\1 0", digit_fixed)
    digit_fixed = re.sub(r"(===|!==|>=|<=|>|<|\?\?)\s+1o\b", r"\1 10", digit_fixed)
    digit_fixed = re.sub(r"(\blet\s+[A-Za-z_]\w*\s*=\s*)O(\s*;)", r"\g<1>0\2", digit_fixed)
    digit_fixed = re.sub(r"\[O\]", "[0]", digit_fixed)
    digit_fixed = re.sub(r"(?<![A-Za-z0-9_$])(\d+)[oO](\d*)(?![A-Za-z0-9_xX])", lambda m: f"{m.group(1)}0{m.group(2)}", digit_fixed)
    digit_fixed = re.sub(r"\b(\d)oo\b", r"\g<1>00", digit_fixed)
    digit_fixed = re.sub(r"\b(\d)[oO]0\b", r"\g<1>00", digit_fixed)
    # Single-quoted color/word closed with stray backtick (`'#f87171\`` -> `'#f87171'`)
    if "'" in digit_fixed and "`" in digit_fixed and "${" not in digit_fixed:
        digit_fixed = re.sub(r"'([#A-Za-z0-9_.\-/]+)`", r"'\1'", digit_fixed)
    digit_fixed = re.sub(r"a-zA-Zo-9", "a-zA-Z0-9", digit_fixed)
    digit_fixed = re.sub(r"\breg\.(query|body|params|headers)\b", r"req.\1", digit_fixed)
    if digit_fixed != cur:
        _apply("DIGIT_LETTER_SWAP", "digit_letter_swaps", digit_fixed, "Fixed OCR digit/letter swap ('o'/'O' -> '0' or 'reg.' -> 'req.')")

    # D8. Regex & newline escape repairs (`\r?in+`, `\Id+`, `^_+l_+$`, `.join('(n')`)
    esc_fixed = cur
    esc_fixed = esc_fixed.replace(r"/\r?in+/", r"/\r?\n+/")
    esc_fixed = esc_fixed.replace(r"\Id+", r"\d+")
    esc_fixed = esc_fixed.replace(r"^_+l_+$", r"^_+|_+$")
    esc_fixed = esc_fixed.replace(".join('(n')", r".join('\n')")
    if esc_fixed != cur:
        _apply("REGEX_ESCAPE_OCR", "operators_pipes_escapes", esc_fixed, "Repaired OCR-corrupted regex/newline escape sequence")

    # D9. Symmetric-letter case degradation (canonical globals/React/SQL + ALL_CAPS lowercase 'o' + project declared symbols)
    case_fixed = cur
    for bad_tok, good_tok in CANONICAL_CASE_MAP.items():
        if bad_tok in case_fixed:
            case_fixed = re.sub(rf"(?<![A-Za-z0-9_]){re.escape(bad_tok)}(?![A-Za-z0-9_])", good_tok, case_fixed)
    # Restore lowercase 'o' inside ALL_CAPS_CONSTANTS (e.g. GRoUP_oPTIoNS -> GROUP_OPTIONS)
    case_fixed = re.sub(
        r"\b(?=[A-Z0-9_o]*_[A-Z0-9_o]*)(?=[A-Z0-9_o]*o)[A-Z][A-Z0-9_o]{3,}\b",
        lambda m: m.group(0).replace("o", "O") if sum(1 for c in m.group(0) if c.isupper()) >= 3 else m.group(0),
        case_fixed,
    )
    if declared_symbols:
        def _align_symbol(m: re.Match) -> str:
            tok = m.group(0)
            canon = declared_symbols.get(tok.lower())
            if canon and canon != tok:
                # Only repair when differing purely in symmetric x-height letters (s,w,o,c,u,v,x,z,p,k)
                diffs = [a.lower() for a, b in zip(tok, canon) if a != b]
                if diffs and all(ch in "swocuvxzpk" for ch in diffs):
                    return canon
            return tok
        # Avoid modifying string literal interiors for project symbol alignment unless on col0_risk lines
        if not ("'" in case_fixed or '"' in case_fixed or "`" in case_fixed):
            case_fixed = re.sub(r"\b[A-Za-z_][A-Za-z0-9_]{3,}\b", _align_symbol, case_fixed)
    if case_fixed != cur:
        _apply("SYMMETRIC_CASE_RESTORE", "symmetric_case", case_fixed, "Restored canonical symmetric-letter casing")

    # D10. Re-check merged SQL tokens created after symmetric case restore (e.g. wHEREis_deleted -> WHEREis_deleted -> WHERE is_deleted)
    for rule_id, pat, repl, desc in MERGED_TOKEN_RULES:
        if pat.search(cur):
            _apply(rule_id, "merged_tokens", pat.sub(repl, cur), desc)

    return cur, fixes


def auto_resolve_multiline_ocr_blocks(
    lines: List[str],
    ext: str,
) -> Tuple[List[str], Dict[int, List[Dict[str, Any]]]]:
    """
    Applies safe, high-precision multi-line OCR context repairs across a file:
      1. Multi-line `import {` block where the closing `}` before `from '...'` was dropped by OCR.
      2. Standalone `];` / `]};` immediately following a JSX closing tag (`</...>`) -> `);` / `));`.
    Returns `(updated_lines, extra_fixes_by_line)`.
    """
    ext_l = _norm_ext(ext)
    if ext_l not in CODE_EXTS or not lines:
        return lines, {}

    out = list(lines)
    extra: Dict[int, List[Dict[str, Any]]] = defaultdict(list)

    def _rec(ln_1: int, rule_id: str, category: str, before: str, after: str, desc: str) -> None:
        out[ln_1 - 1] = after
        extra[ln_1].append({
            "rule_id": rule_id,
            "category": category,
            "before": before,
            "after": after,
            "description": desc,
        })

    in_multiline_import = False
    for idx in range(len(out)):
        ln_1 = idx + 1
        cur = out[idx]
        st = cur.strip()

        # 1. Track multi-line `import {` without closing `}`
        if re.match(r"^import\s+(?:type\s+)?(?:[A-Za-z_$][\w$]*\s*,\s*)?\{[^}]*$", st):
            in_multiline_import = True
        elif in_multiline_import:
            if "}" in st:
                in_multiline_import = False
            elif re.match(r"^from\s+['\"][^'\"]+['\"]", st):
                new_ln = re.sub(r"^(\s*)from\b", r"\1} from", cur, count=1)
                _rec(ln_1, "DELIM_MULTILINE_IMPORT_CLOSE_BRACE", "delimiters_brackets", cur, new_ln, "Restored missing closing '}' before multi-line import 'from'")
                in_multiline_import = False
            elif st.startswith(("export ", "const ", "let ", "function ", "class ", "interface ")):
                in_multiline_import = False

        # 2. JSX closing tag followed on next line by `];` or `]};` -> `);` / `));`
        if ext_l in (".tsx", ".jsx") and idx > 0 and st in ("];", "]};"):
            prev_st = out[idx - 1].strip()
            if prev_st.endswith(">") and ("</" in prev_st or "/>" in prev_st):
                repl = ");" if st == "];" else "));"
                new_ln = cur.replace(st, repl, 1)
                _rec(ln_1, "JSX_RETURN_CLOSE_BRACKET", "comments_jsx", cur, new_ln, f"Replaced JSX return closer '{st}' with '{repl}'")

    return out, dict(extra)


def generate_enhanced_repair_candidates(
    line_text: str,
    diag_message: str = "",
    ext: str = ".ts",
    declared_symbols: Optional[Dict[str, str]] = None,
) -> List[str]:
    """
    Combines our full empirical OCR auto-resolution pass with targeted AST-diagnostic-driven
    trial repair candidates for Node 11 (`AstCompilerValidatorNode`).
    """
    s = line_text or ""
    if not s.strip():
        return []

    candidates: List[str] = []

    def _add(cand: str) -> None:
        if cand and cand != s and cand not in candidates:
            candidates.append(cand)

    # 1. Full deterministic pre-compile OCR auto-fix as top candidate
    auto_fixed, _ = auto_resolve_ocr_line(s, ext=ext, col0_risk=True, declared_symbols=declared_symbols)
    _add(auto_fixed)

    # 2. Odd backticks / single-quote template literals
    if s.count("`") % 2 == 1:
        if "'" in s and "${" in s:
            _add(re.sub(r"'([^']*?\$?\{[^`']*?)'", r"`\1`", s))
            _add(s.replace("'", "`", 1))
            r_idx = s.rfind("'")
            if r_idx >= 0:
                _add(s[:r_idx] + "`" + s[r_idx + 1 :])
        m_trail = re.search(r"([;,)\]}]*)\s*$", s)
        if m_trail:
            split_pos = m_trail.start(1)
            _add(s[:split_pos] + "`" + s[split_pos:])

    # 3. Unclosed single/double quotes
    sq_count = len(re.findall(r"(?<!\\)'", s))
    if sq_count % 2 == 1 and "`" not in s:
        m_trail = re.search(r"([;,)\]}]*)\s*$", s)
        if m_trail:
            split_pos = m_trail.start(1)
            _add(s[:split_pos] + "'" + s[split_pos:])

    dq_count = len(re.findall(r'(?<!\\)"', s))
    if dq_count % 2 == 1 and "`" not in s:
        m_trail = re.search(r"([;,)\]}]*)\s*$", s)
        if m_trail:
            split_pos = m_trail.start(1)
            _add(s[:split_pos] + '"' + s[split_pos:])

    # 4. Bracket/brace/paren mismatches guided by TS diagnostic message
    if "{" in s and ")" in s and "}" not in s:
        _add(re.sub(r"\{([^}]*?)\)", r"{\1}", s))
        if s.rstrip().endswith(")"):
            _add(s.rstrip()[:-1] + "}")
    if "(" in s and "}" in s and ")" not in s:
        _add(re.sub(r"\(([^)]*?)\}", r"(\1)", s))
        if s.rstrip().endswith("}"):
            _add(s.rstrip()[:-1] + ")")
    if "]" in s and s.rstrip().endswith("];"):
        _add(s.rstrip()[:-2] + ");")
    if s.rstrip().endswith("}];"):
        _add(s.rstrip()[:-3] + "});")
    if s.rstrip().endswith("}};"):
        _add(s.rstrip()[:-3] + "});")
    if (s.count("(") > s.count(")")) and ("';' expected" in diag_message or "')' expected" in diag_message):
        m_semi = re.search(r"(;?\s*)$", s)
        if m_semi:
            pos = m_semi.start(1)
            _add(s[:pos] + ")" + s[pos:])
    if "'}' expected" in diag_message and not s.rstrip().endswith("}"):
        _add(s.rstrip() + " }")
    if "';' expected" in diag_message and not s.rstrip().endswith(";"):
        _add(s.rstrip() + ";")
    if re.match(r"^\s*[a-zA-Z_$][a-zA-Z0-9_$]*\??\s*;\s*[a-zA-Z0-9_$'\"`{\[(]", s):
        _add(re.sub(r"^(\s*[a-zA-Z_$][a-zA-Z0-9_$]*\??)\s*;\s*", r"\1: ", s, count=1))

    return candidates


# ---------------------------------------------------------------------------
# 6. Structured Diff Builder (with Inline Char Spans & Gutter Lineage)
# ---------------------------------------------------------------------------

_MAX_INLINE_DIFF_MID_CHARS = 600
_MAX_DIFF_LINE_DISPLAY_CHARS = 2400
_LONG_LINE_CONTEXT_CHARS = 180


def _common_prefix_len_fast(a: str, b: str) -> int:
    """C-speed O(N log N -> effectively O(N) via memcmp) common prefix length."""
    lo, hi = 0, min(len(a), len(b))
    if hi == 0 or a[0] != b[0]:
        return 0
    if a[:hi] == b[:hi]:
        return hi
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if a[:mid] == b[:mid]:
            lo = mid
        else:
            hi = mid - 1
    return lo


def _common_suffix_len_fast(a: str, b: str, max_len: int) -> int:
    """C-speed common suffix length bounded by `max_len`."""
    if max_len <= 0 or a[-1] != b[-1]:
        return 0
    if a[len(a) - max_len:] == b[len(b) - max_len:]:
        return max_len
    lo, hi = 0, max_len
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if a[len(a) - mid:] == b[len(b) - mid:]:
            lo = mid
        else:
            hi = mid - 1
    return lo


def _truncate_diff_line_preview(text: str, focus_start: int = 0, max_chars: int = _MAX_DIFF_LINE_DISPLAY_CHARS) -> str:
    if len(text) <= max_chars:
        return text
    half = max_chars // 2
    start = max(0, min(focus_start - 160, len(text) - max_chars))
    end = min(len(text), start + max_chars)
    prefix = f"…[{start} chars]…" if start > 0 else ""
    suffix = f"…[+{len(text) - end} chars]" if end < len(text) else ""
    return f"{prefix}{text[start:end]}{suffix}"


def _inline_char_diff(before: str, after: str) -> List[Dict[str, str]]:
    """
    Fast, bounded inline character diff that NEVER hits O(N^2)/O(N^3) SequenceMatcher hangs
    on giant minified/JSON lines (e.g. 937KB single-line bundles).
    1. Trims identical prefix & suffix at C memcmp speed.
    2. Runs exact SequenceMatcher only when the differing middle span is <= 600 chars.
    3. Emits compact bounded context ops for huge minified lines so JSON stays fast & small.
    """
    before = before or ""
    after = after or ""
    if before == after:
        if not before:
            return []
        return [{"type": "equal", "text": _truncate_diff_line_preview(before, 0, _MAX_DIFF_LINE_DISPLAY_CHARS)}]

    is_huge_line = max(len(before), len(after)) > _MAX_DIFF_LINE_DISPLAY_CHARS
    pref_len = _common_prefix_len_fast(before, after)
    rem_max = min(len(before) - pref_len, len(after) - pref_len)
    suff_len = _common_suffix_len_fast(before, after, rem_max) if rem_max > 0 else 0

    b_end = len(before) - suff_len
    a_end = len(after) - suff_len
    mid_b = before[pref_len:b_end]
    mid_a = after[pref_len:a_end]

    ops: List[Dict[str, str]] = []
    if pref_len > 0:
        if is_huge_line and pref_len > _LONG_LINE_CONTEXT_CHARS:
            ops.append({"type": "equal", "text": f"…[{pref_len - _LONG_LINE_CONTEXT_CHARS} chars]…{before[pref_len - _LONG_LINE_CONTEXT_CHARS:pref_len]}"})
        else:
            ops.append({"type": "equal", "text": before[:pref_len]})

    if len(mid_b) <= _MAX_INLINE_DIFF_MID_CHARS and len(mid_a) <= _MAX_INLINE_DIFF_MID_CHARS:
        sm = difflib.SequenceMatcher(None, mid_b, mid_a, autojunk=False)
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag == "equal":
                ops.append({"type": "equal", "text": mid_b[i1:i2]})
            elif tag == "delete":
                ops.append({"type": "delete", "text": mid_b[i1:i2]})
            elif tag == "insert":
                ops.append({"type": "insert", "text": mid_a[j1:j2]})
            elif tag == "replace":
                ops.append({"type": "delete", "text": mid_b[i1:i2]})
                ops.append({"type": "insert", "text": mid_a[j1:j2]})
    else:
        # Huge differing middle span (e.g. multi-edit 100KB+ minified JSON): emit bounded summary without O(N^2) diff
        if mid_b:
            snippet_b = mid_b[:_MAX_INLINE_DIFF_MID_CHARS] + (
                f"…[+{len(mid_b) - _MAX_INLINE_DIFF_MID_CHARS} chars]" if len(mid_b) > _MAX_INLINE_DIFF_MID_CHARS else ""
            )
            ops.append({"type": "delete", "text": snippet_b})
        if mid_a:
            snippet_a = mid_a[:_MAX_INLINE_DIFF_MID_CHARS] + (
                f"…[+{len(mid_a) - _MAX_INLINE_DIFF_MID_CHARS} chars]" if len(mid_a) > _MAX_INLINE_DIFF_MID_CHARS else ""
            )
            ops.append({"type": "insert", "text": snippet_a})

    if suff_len > 0:
        if is_huge_line and suff_len > _LONG_LINE_CONTEXT_CHARS:
            ops.append({"type": "equal", "text": f"{before[b_end:b_end + _LONG_LINE_CONTEXT_CHARS]}…[+{suff_len - _LONG_LINE_CONTEXT_CHARS} chars]"})
        else:
            ops.append({"type": "equal", "text": before[b_end:]})

    return ops


def build_file_diff_entry(
    file_entry: Dict[str, Any],
    raw_content: str,
    fixed_content: str,
    file_line_map: Dict[int, Dict[str, Any]],
    line_fixes_by_ln: Dict[int, List[Dict[str, Any]]],
    boundary_fixes: Optional[List[Dict[str, Any]]] = None,
    ast_heals: Optional[List[Dict[str, Any]]] = None,
    col0_lines: Optional[Set[int]] = None,
    leading_stripped: int = 0,
) -> Dict[str, Any]:
    """
    Produces a rich per-file diff entry correlating every changed line with:
      - `file_line`, `part_number`, `part_line`, `bundle_line`
      - `frame_id`, `page_index`, `image_gutter_line`, `gutter_bbox`, `line_bbox`
      - `before`, `after`, `inline_ops`, `rules`, `categories`, `col0_risk`, `stage`
    """
    norm_path = _norm_rel(file_entry.get("normalized_path") or file_entry.get("path") or "")
    raw_lines = (raw_content or "").split("\n")
    fixed_lines = (fixed_content or "").split("\n")
    col0_set = col0_lines or set()
    b_fixes = boundary_fixes or []
    ast_by_ln: Dict[int, List[Dict[str, Any]]] = defaultdict(list)
    for h in ast_heals or []:
        fl = int(h.get("file_line") or 0)
        if fl > 0:
            ast_by_ln[fl].append(h)

    changed_lines: List[Dict[str, Any]] = []
    # Record boundary fixes (stripped header/footer/part bleed lines)
    for bf in b_fixes:
        fl = int(bf.get("file_line") or 1)
        lm = file_line_map.get(min(fl, max(1, len(fixed_lines)))) or {}
        bf_before = bf.get("before", "") or ""
        bf_after = bf.get("after", "") or ""
        bf_pref = _common_prefix_len_fast(bf_before, bf_after) if max(len(bf_before), len(bf_after)) > _MAX_DIFF_LINE_DISPLAY_CHARS else 0
        changed_lines.append({
            "file_line": fl,
            "bundle_line": lm.get("bundle_line") or (int(file_entry.get("tag_start_md_line") or 0) + fl),
            "part_number": lm.get("part_number", 1),
            "total_parts": lm.get("total_parts", 1),
            "part_line": lm.get("part_line", fl),
            "frame_id": lm.get("frame_id", ""),
            "page_index": lm.get("page_index", 0),
            "image_gutter_line": lm.get("image_gutter_line") or lm.get("bundle_line") or fl,
            "gutter_bbox": lm.get("gutter_bbox"),
            "line_bbox": lm.get("line_bbox"),
            "before": _truncate_diff_line_preview(bf_before, bf_pref),
            "after": _truncate_diff_line_preview(bf_after, bf_pref),
            "inline_ops": _inline_char_diff(bf_before, bf_after),
            "rules": [bf.get("rule_id", "BOUNDARY_CLEANUP")],
            "categories": ["boundary_cleanup"],
            "descriptions": [bf.get("description", "Boundary cleanup")],
            "col0_risk": False,
            "stage": "pre_compile_boundary",
        })

    # Compare line-by-line offset by `leading_stripped`
    for idx, fixed_ln in enumerate(fixed_lines):
        file_ln = idx + 1
        raw_idx = idx + leading_stripped
        orig_ln = raw_lines[raw_idx] if 0 <= raw_idx < len(raw_lines) else ""
        if orig_ln == fixed_ln and file_ln not in ast_by_ln:
            continue
        lm = file_line_map.get(file_ln) or {}
        pre_fixes = line_fixes_by_ln.get(file_ln, [])
        ast_items = ast_by_ln.get(file_ln, [])
        rules = [fx["rule_id"] for fx in pre_fixes] + [f"AST_TS{h.get('diagnostic_code', '')}" for h in ast_items]
        cats = list(dict.fromkeys(
            [fx["category"] for fx in pre_fixes] + (["ast_compile_heal"] if ast_items else [])
        ))
        descs = [fx["description"] for fx in pre_fixes] + [
            f"AST Compile Heal: {h.get('diagnostic_message', 'syntax fixed')}" for h in ast_items
        ]
        stage = "pre_compile+ast" if (pre_fixes and ast_items) else ("ast_compile_heal" if ast_items else "pre_compile")
        is_huge = max(len(orig_ln), len(fixed_ln)) > _MAX_DIFF_LINE_DISPLAY_CHARS
        focus_pos = _common_prefix_len_fast(orig_ln, fixed_ln) if is_huge else 0
        changed_lines.append({
            "file_line": file_ln,
            "bundle_line": lm.get("bundle_line") or (int(file_entry.get("start_md_line") or 0) + file_ln),
            "part_number": lm.get("part_number", 1),
            "total_parts": lm.get("total_parts", 1),
            "part_line": lm.get("part_line", file_ln),
            "frame_id": lm.get("frame_id", ""),
            "page_index": lm.get("page_index", 0),
            "image_gutter_line": lm.get("image_gutter_line") or lm.get("bundle_line") or file_ln,
            "gutter_bbox": lm.get("gutter_bbox"),
            "line_bbox": lm.get("line_bbox"),
            "before": _truncate_diff_line_preview(orig_ln, focus_pos),
            "after": _truncate_diff_line_preview(fixed_ln, focus_pos),
            "before_truncated": is_huge,
            "before_length": len(orig_ln),
            "after_length": len(fixed_ln),
            "inline_ops": _inline_char_diff(orig_ln, fixed_ln),
            "rules": rules or ["OCR_POST_FIX"],
            "categories": cats or ["delimiters_brackets"],
            "descriptions": descs,
            "col0_risk": file_ln in col0_set,
            "stage": stage,
        })

    # Guard unified_diff against multi-MB single lines or massive files
    unified: List[str] = []
    if changed_lines and (len(raw_lines) + len(fixed_lines)) <= 20000:
        safe_raw = [ln if len(ln) <= 1000 else f"{ln[:1000]}…[+{len(ln) - 1000} chars]" for ln in raw_lines]
        safe_fixed = [ln if len(ln) <= 1000 else f"{ln[:1000]}…[+{len(ln) - 1000} chars]" for ln in fixed_lines]
        for u_ln in difflib.unified_diff(
            safe_raw,
            safe_fixed,
            fromfile=f"ocr_raw/{file_entry.get('renamed_from') or norm_path}",
            tofile=f"vfs_corrected/{norm_path}",
            lineterm="",
            n=2,
        ):
            unified.append(u_ln)
            if len(unified) >= 400:
                break

    first_lm = next(iter(file_line_map.values()), {})
    return {
        "file_path": norm_path,
        "renamed_from": file_entry.get("renamed_from"),
        "ext": file_entry.get("ext") or Path(norm_path).suffix.lower(),
        "part_number": first_lm.get("part_number", 1),
        "total_parts": first_lm.get("total_parts", 1),
        "total_lines": len(fixed_lines),
        "changed_lines_count": len(changed_lines),
        "col0_risk_count": len(col0_set),
        "categories": sorted({c for item in changed_lines for c in item["categories"]}),
        "changed_lines": changed_lines,
        "unified_diff": "\n".join(unified[:400]),
    }


# ---------------------------------------------------------------------------
# 7. Dual Scoring Engine (Raw OCR Score + OCR Correction Score + Combined Score)
# ---------------------------------------------------------------------------

def compute_dual_ocr_and_correction_scores(
    vfs_files: List[Dict[str, Any]],
    diff_files: List[Dict[str, Any]],
    filename_repairs: List[Dict[str, Any]],
    structural_anomalies: List[Dict[str, Any]],
    category_counts: Dict[str, int],
    col0_total: int,
    markers_summary: Optional[Dict[str, Any]] = None,
    distinct_metrics_summary: Optional[Dict[str, Any]] = None,
    compilation_summary: Optional[Dict[str, Any]] = None,
    hierarchical_line_map: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Computes distinct, transparent scores for BOTH:
      1. `raw_ocr_score_pct`: Quality of the initial OCR capture BEFORE post-processing.
      2. `correction_score_pct`: Effectiveness of the pre-compile + AST compile-check remediation.
      3. `combined_quality_score_pct`: Post-remediation readiness score of the reconstructed VFS.
    Includes category breakdown, per-part scores, and per-file scores.
    """
    non_gen = [f for f in vfs_files if f.get("tag_status") != "generated"]
    total_files = max(1, len(non_gen))
    total_lines = max(1, sum(max(1, len((f.get("content") or "").split("\n"))) for f in non_gen))

    changed_lines_total = sum(int(df.get("changed_lines_count") or 0) for df in diff_files)
    total_fixes_applied = sum(int(v) for v in category_counts.values())

    # --- 1. RAW OCR SCORE (0..100) ---
    # 1a. Clean lines ratio (lines requiring no OCR repair)
    clean_lines_pct = round(max(0.0, (1.0 - (changed_lines_total / total_lines)) * 100.0), 2)

    # 1b. Fast O(changed_lines) character-level fidelity between raw OCR and corrected VFS
    # Avoids O(N^2) SequenceMatcher over full 40KB+ files!
    total_chars_all = 0
    total_changed_chars = 0
    for f in non_gen:
        cur_c = f.get("content") or ""
        total_chars_all += max(1, len(cur_c))
    for df in diff_files:
        for chg in df.get("changed_lines") or []:
            b_str = chg.get("before") or ""
            a_str = chg.get("after") or ""
            ops = chg.get("inline_ops") or []
            if ops:
                delta_c = sum(len(op.get("text") or "") for op in ops if op.get("type") in ("delete", "insert"))
                total_changed_chars += max(1, delta_c // 2)
            else:
                total_changed_chars += abs(len(a_str) - len(b_str)) + 2
    char_fidelity_pct = round(max(0.0, (1.0 - (total_changed_chars / max(1, total_chars_all))) * 100.0), 2)

    # 1c. Tag, boundary & filename integrity before correction
    ms = markers_summary or {}
    dms = distinct_metrics_summary or {}
    paired = int(ms.get("paired_markers_count") or len(non_gen))
    total_starts = max(1, int(ms.get("total_start_markers") or len(non_gen)))
    marker_pair_pct = min(100.0, (paired / total_starts) * 100.0)
    clean_filename_pct = max(0.0, (1.0 - (len(filename_repairs) / total_files)) * 100.0)
    metrics_ocr_pct = float(dms.get("overall_ocr_accuracy_pct", 100.0)) if dms else 100.0
    tag_boundary_fidelity_pct = round(0.4 * marker_pair_pct + 0.3 * clean_filename_pct + 0.3 * metrics_ocr_pct, 2)

    # 1d. Indentation integrity (100% - % of column-0 risk lines)
    indentation_integrity_pct = round(max(0.0, (1.0 - (col0_total / total_lines)) * 100.0), 2)

    raw_ocr_score_pct = round(
        0.35 * clean_lines_pct
        + 0.35 * char_fidelity_pct
        + 0.20 * tag_boundary_fidelity_pct
        + 0.10 * indentation_integrity_pct,
        2,
    )

    # --- 2. OCR CORRECTION / POST-PROCESS SCORE (0..100) ---
    comp = compilation_summary or {}
    comp_total_files = max(1, int(comp.get("total_files") or len(non_gen)))
    comp_ok_files = int(comp.get("compilable_files") if comp else len(non_gen))
    final_syntax_errors = int(comp.get("syntax_errors_count") or 0)
    initial_syntax_errors = int(comp.get("initial_syntax_errors_count") or final_syntax_errors)
    ast_healed = int(comp.get("auto_healed_lines_count") or 0)

    unresolved_critical = sum(1 for a in structural_anomalies if a.get("severity") == "critical")
    unresolved_issues = final_syntax_errors + unresolved_critical
    resolved_issues = total_fixes_applied + ast_healed
    detected_issues = resolved_issues + unresolved_issues

    if detected_issues == 0:
        issue_resolution_rate_pct = 100.0
    else:
        issue_resolution_rate_pct = round((resolved_issues / detected_issues) * 100.0, 2)

    # Compile error reduction across pre-compile + AST compile healing
    estimated_pre_fix_errors = max(initial_syntax_errors, resolved_issues + final_syntax_errors)
    if estimated_pre_fix_errors == 0:
        compile_error_reduction_pct = 100.0
    else:
        compile_error_reduction_pct = round(
            max(0.0, (1.0 - (final_syntax_errors / estimated_pre_fix_errors)) * 100.0),
            2,
        )

    compilable_files_pct = round(min(100.0, (comp_ok_files / comp_total_files) * 100.0), 2)

    correction_score_pct = round(
        0.45 * issue_resolution_rate_pct
        + 0.30 * compile_error_reduction_pct
        + 0.25 * compilable_files_pct,
        2,
    )

    # --- 3. COMBINED POST-PROCESSED QUALITY SCORE ---
    combined_quality_score_pct = round(
        0.35 * raw_ocr_score_pct + 0.65 * correction_score_pct,
        2,
    )

    def _grade(score: float) -> str:
        if score >= 97.0:
            return "A+"
        if score >= 93.0:
            return "A"
        if score >= 88.0:
            return "B+"
        if score >= 80.0:
            return "B"
        if score >= 70.0:
            return "C"
        return "D"

    # Category breakdown for UI chips & chart
    category_breakdown: List[Dict[str, Any]] = []
    for cat_key, meta in CATEGORY_META.items():
        cnt = int(category_counts.get(cat_key, 0))
        if cat_key == "ast_compile_heal":
            cnt = max(cnt, ast_healed)
        if cnt > 0:
            category_breakdown.append({
                "category": cat_key,
                "label": meta["label"],
                "color": meta["color"],
                "auto_resolved_count": cnt,
            })
    category_breakdown.sort(key=lambda item: item["auto_resolved_count"], reverse=True)

    # Per-file scorecards
    diags_by_file: Dict[str, int] = Counter()
    for d in comp.get("diagnostics") or []:
        fp = _norm_rel(d.get("normalized_path") or d.get("file") or "")
        if fp:
            diags_by_file[fp] += 1

    diff_by_file = {df["file_path"]: df for df in diff_files}
    per_file_scores: Dict[str, Dict[str, Any]] = {}
    for f in non_gen:
        fp = _norm_rel(f.get("normalized_path") or f.get("path") or "")
        if not fp:
            continue
        f_lines = max(1, len((f.get("content") or "").split("\n")))
        df = diff_by_file.get(fp)
        f_changed = int(df["changed_lines_count"]) if df else 0
        f_rem_errs = int(diags_by_file.get(fp, 0))
        f_raw = round(max(0.0, (1.0 - (f_changed / f_lines)) * 100.0), 1)
        f_corr = 100.0 if (f_changed + f_rem_errs) == 0 else round((f_changed / (f_changed + f_rem_errs)) * 100.0, 1)
        per_file_scores[fp] = {
            "file_path": fp,
            "raw_ocr_score_pct": f_raw,
            "correction_score_pct": f_corr,
            "changed_lines": f_changed,
            "remaining_errors": f_rem_errs,
            "renamed_from": f.get("renamed_from"),
        }

    # Per-part scorecards
    per_part_scores: List[Dict[str, Any]] = []
    for part in (hierarchical_line_map or {}).get("parts") or []:
        p_files = part.get("files") or []
        if not p_files:
            continue
        p_raw_avg = round(
            sum(per_file_scores.get(pf["normalized_path"], {}).get("raw_ocr_score_pct", 100.0) for pf in p_files)
            / len(p_files),
            1,
        )
        p_corr_avg = round(
            sum(per_file_scores.get(pf["normalized_path"], {}).get("correction_score_pct", 100.0) for pf in p_files)
            / len(p_files),
            1,
        )
        per_part_scores.append({
            "part_number": part.get("part_number", 1),
            "total_parts": part.get("total_parts", 1),
            "part_name": part.get("part_name", ""),
            "files_count": len(p_files),
            "fixed_lines_count": int(part.get("fixed_lines_count") or 0),
            "col0_risk_lines": int(part.get("col0_risk_lines") or 0),
            "raw_ocr_score_pct": p_raw_avg,
            "correction_score_pct": p_corr_avg,
        })

    return {
        "raw_ocr_score_pct": raw_ocr_score_pct,
        "raw_ocr_grade": _grade(raw_ocr_score_pct),
        "correction_score_pct": correction_score_pct,
        "correction_grade": _grade(correction_score_pct),
        "combined_quality_score_pct": combined_quality_score_pct,
        "combined_grade": _grade(combined_quality_score_pct),
        "sub_scores": {
            "clean_lines_pct": clean_lines_pct,
            "char_fidelity_pct": char_fidelity_pct,
            "tag_boundary_fidelity_pct": tag_boundary_fidelity_pct,
            "indentation_integrity_pct": indentation_integrity_pct,
            "issue_resolution_rate_pct": issue_resolution_rate_pct,
            "compile_error_reduction_pct": compile_error_reduction_pct,
            "compilable_files_pct": compilable_files_pct,
        },
        "counts": {
            "total_files": len(non_gen),
            "files_modified": sum(1 for df in diff_files if df.get("changed_lines_count", 0) > 0),
            "total_lines": total_lines,
            "changed_lines": changed_lines_total,
            "total_fixes_applied": resolved_issues,
            "pre_compile_fixes": total_fixes_applied,
            "ast_compile_heals": ast_healed,
            "filename_repairs": len(filename_repairs),
            "col0_risk_lines": col0_total,
            "structural_anomalies": len(structural_anomalies),
            "remaining_compiler_errors": final_syntax_errors,
        },
        "category_breakdown": category_breakdown,
        "per_part_scores": per_part_scores,
        "per_file_scores": per_file_scores,
        "scored_at": datetime.now().isoformat(),
    }


# ---------------------------------------------------------------------------
# 7b. Bundle CODESCAN_FILE_START Attribute Comparison Audit (Size / Lines / Chars)
# ---------------------------------------------------------------------------

def build_bundle_attribute_audit(
    vfs_files: List[Dict[str, Any]],
    markers_summary: Optional[Dict[str, Any]] = None,
    part_header_metadata: Optional[Dict[str, Any]] = None,
    compilation_summary: Optional[Dict[str, Any]] = None,
    sandbox_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Compares each file's original `CODESCAN_FILE_START` attributes (`size`, `lines`, `chars`)
    against both the auto-fixed VFS content and (when materialized) the physical file in the sandbox.
    Determines exactly how many files match all attributes vs require OCR/compile correction.
    """
    non_gen = [f for f in vfs_files if f.get("tag_status") != "generated"]
    diags_by_file: Dict[str, int] = Counter()
    for d in (compilation_summary or {}).get("diagnostics") or []:
        fp = _norm_rel(d.get("normalized_path") or d.get("file") or "")
        if fp:
            diags_by_file[fp] += 1

    per_file: List[Dict[str, Any]] = []
    size_matched = 0
    lines_matched = 0
    chars_matched = 0
    all_three_matched = 0
    needs_correction = 0
    disk_verified = 0

    for f in non_gen:
        fp = _norm_rel(f.get("normalized_path") or f.get("path") or "")
        if not fp:
            continue
        content = f.get("content") or ""
        raw_content = f.get("raw_content") if f.get("raw_content") is not None else content

        exp_size = int(f.get("expected_size") or f.get("size") or 0)
        exp_lines = int(f.get("expected_lines") or 0)
        exp_chars = int(f.get("expected_chars") or 0)

        act_size = len(content.encode("utf-8"))
        act_lines = len(content.split("\n")) if content else 0
        act_chars = len(content)

        raw_size = len(raw_content.encode("utf-8"))
        raw_lines = len(raw_content.split("\n")) if raw_content else 0
        raw_chars = len(raw_content)

        # Optional comparison against physical sandbox file on disk
        disk_size = None
        disk_lines = None
        disk_chars = None
        disk_matches_vfs = None
        if sandbox_dir is not None:
            cand_disk = (sandbox_dir / fp).resolve()
            if str(cand_disk).startswith(str(sandbox_dir.resolve())) and cand_disk.exists() and cand_disk.is_file():
                try:
                    d_txt = cand_disk.read_text(encoding="utf-8", errors="replace")
                    disk_size = len(d_txt.encode("utf-8"))
                    disk_lines = len(d_txt.split("\n")) if d_txt else 0
                    disk_chars = len(d_txt)
                    disk_matches_vfs = (disk_size == act_size and disk_lines == act_lines)
                    disk_verified += 1
                except Exception:
                    pass

        # Account for Windows CRLF (\r\n), LF (\n), optional EOF newline (+1/+2), and UTF-8 multi-byte chars
        from services.file_type_ocr_tuner import exact_lf_crlf_match as _exact_eol_match

        crlf_extra = max(0, act_lines - 1)
        exact_sz, chosen_sz, size_delta, _ = _exact_eol_match(
            exp_size, act_size, act_size + crlf_extra
        )
        exact_ln = (exp_lines == 0) or (act_lines == exp_lines)
        utf8_extra = max(0, act_size - act_chars)
        eff_exp_chars = (
            max(0, exp_chars - utf8_extra)
            if (exp_chars > 0 and exp_size > 0 and exp_chars == exp_size and utf8_extra > 0 and exact_sz)
            else exp_chars
        )
        exact_ch, chosen_ch, chars_delta, _ = _exact_eol_match(
            eff_exp_chars, act_chars, act_chars + crlf_extra
        )
        sz_ok = exact_sz
        ln_ok = exact_ln
        ch_ok = exact_ch

        if exact_sz:
            size_matched += 1
        if exact_ln:
            lines_matched += 1
        if exact_ch:
            chars_matched += 1
        if exact_sz and exact_ln and exact_ch:
            all_three_matched += 1

        ts_errs = int(diags_by_file.get(fp, 0))
        lines_delta = (act_lines - exp_lines) if exp_lines > 0 else 0

        reasons: List[str] = []
        if exp_lines > 0 and lines_delta != 0:
            reasons.append(f"lines Δ{lines_delta:+d} ({act_lines}/{exp_lines})")
        if exp_chars > 0 and chars_delta != 0:
            reasons.append(f"chars Δ{chars_delta:+d} ({act_chars}/{exp_chars})")
        if exp_size > 0 and size_delta != 0:
            reasons.append(f"size Δ{size_delta:+d}B ({act_size}/{exp_size}B)")
        if not f.get("markers_paired", True):
            reasons.append("unclosed CODESCAN_FILE_END")
        if ts_errs > 0:
            reasons.append(f"{ts_errs} TS compile error(s)")

        if ts_errs > 0 or (exp_lines > 0 and abs(lines_delta) >= 5) or not f.get("markers_paired", True):
            severity = "critical"
        elif (exp_lines > 0 and lines_delta != 0) or not sz_ok or not ch_ok:
            severity = "warning"
        elif reasons:
            severity = "minor"
        else:
            severity = "matched"

        file_needs_fix = bool(ts_errs > 0 or not (exact_sz and exact_ln and exact_ch) or not f.get("markers_paired", True))
        if file_needs_fix:
            needs_correction += 1

        # Update file entry live attribute metrics after post-processing
        f["actual_size"] = act_size
        f["actual_lines"] = act_lines
        f["actual_chars"] = act_chars
        f["size_delta"] = size_delta
        f["line_count_delta"] = lines_delta
        f["chars_delta"] = chars_delta
        f["size_matches"] = exact_sz
        f["lines_matches"] = exact_ln
        f["line_count_matches"] = exact_ln
        f["chars_matches"] = exact_ch
        f["all_metrics_match"] = bool(exact_sz and exact_ln and exact_ch and f.get("markers_paired", True))

        per_file.append({
            "file_path": fp,
            "renamed_from": f.get("renamed_from"),
            "part_number": int(f.get("part_number") or 1),
            "tag_start_md_line": int(f.get("tag_start_md_line") or f.get("start_md_line") or 0),
            "end_md_line": int(f.get("end_md_line") or 0),
            "expected_size": exp_size,
            "raw_size": raw_size,
            "actual_size": act_size,
            "size_delta": size_delta,
            "size_matches": exact_sz,
            "expected_lines": exp_lines,
            "raw_lines": raw_lines,
            "actual_lines": act_lines,
            "lines_delta": lines_delta,
            "lines_matches": exact_ln,
            "expected_chars": exp_chars,
            "raw_chars": raw_chars,
            "actual_chars": act_chars,
            "chars_delta": chars_delta,
            "chars_matches": exact_ch,
            "disk_size": disk_size,
            "disk_lines": disk_lines,
            "disk_chars": disk_chars,
            "disk_matches_vfs": disk_matches_vfs,
            "markers_paired": bool(f.get("markers_paired", True)),
            "pre_compile_fixes_count": int(f.get("pre_compile_fixes_count") or 0),
            "ts_errors_count": ts_errs,
            "needs_correction": file_needs_fix,
            "severity": severity,
            "reasons": reasons,
            "source_frame_ids": list(f.get("source_frame_ids") or [])[:4],
        })

    declared_total = int((part_header_metadata or {}).get("total_project_files") or len(non_gen))
    if declared_total < len(non_gen):
        declared_total = len(non_gen)
    per_file.sort(key=lambda item: ({"critical": 0, "warning": 1, "minor": 2, "matched": 3}.get(item["severity"], 4), -item["ts_errors_count"], -abs(item["lines_delta"])))

    return {
        "declared_total_project_files": declared_total,
        "extracted_files_count": len(non_gen),
        "missing_files_count": max(0, declared_total - len(non_gen)),
        "size_matched_count": size_matched,
        "lines_matched_count": lines_matched,
        "chars_matched_count": chars_matched,
        "all_attributes_matched_count": all_three_matched,
        "all_attributes_exact_100pct": bool(len(non_gen) > 0 and needs_correction == 0 and all_three_matched == len(non_gen) and max(0, declared_total - len(non_gen)) == 0),
        "files_needing_correction_count": needs_correction,
        "disk_verified_files_count": disk_verified,
        "paired_markers_count": int((markers_summary or {}).get("paired_markers_count") or sum(1 for x in per_file if x["markers_paired"])),
        "per_file_audit": per_file,
    }


# ---------------------------------------------------------------------------
# 8. Main Entry Point: Full Pre-Compile Post-Process Pipeline
# ---------------------------------------------------------------------------

def run_pre_compile_ocr_post_process(
    vfs_files: List[Dict[str, Any]],
    md_lines: List[str],
    directory_tree: Optional[Dict[str, Any]] = None,
    explicit_parts: Optional[List[Dict[str, Any]]] = None,
    part_header_metadata: Optional[Dict[str, Any]] = None,
    markers_summary: Optional[Dict[str, Any]] = None,
    distinct_metrics_summary: Optional[Dict[str, Any]] = None,
    document_lines: Optional[Dict[int, Any]] = None,
    captured_frames: Optional[Dict[str, Dict[str, Any]]] = None,
    project_id: Optional[str] = None,
    enable_autofix: bool = True,
    enable_filename_normalization: bool = True,
    enable_col0_audit: bool = True,
    frames_by_part: Optional[Dict[int, Dict[str, Dict[str, Any]]]] = None,
    part_project_ids: Optional[Dict[int, str]] = None,
) -> Dict[str, Any]:
    """
    Executes the complete Phase 2 -> Phase 3 pre-compile OCR validation, hierarchical lineage
    correlation, auto-substitution, diff generation, and dual scoring pipeline over `vfs_files`.

    Mutates `vfs_files` in place with:
      - `raw_content` (snapshot prior to pre-compile fixes)
      - `content` (auto-resolved output ready for memfs/TS compilation)
      - `start_md_line` adjusted if leading leaked fence/meta lines were stripped
      - `normalized_path` & `renamed_from` if filename normalization repaired the path
      - `pre_compile_fixes_count`, `col0_risk_lines`, `part_number`, `part_start_line`, `part_end_line`
    """
    part_segments = extract_part_segments(
        md_lines=md_lines,
        explicit_parts=explicit_parts,
        fallback_part_header=part_header_metadata,
        project_id=project_id,
    )

    category_counts: Counter = Counter()
    structural_anomalies: List[Dict[str, Any]] = []
    boundary_fixes_by_file: Dict[str, List[Dict[str, Any]]] = {}
    leading_stripped_by_file: Dict[str, int] = {}

    # Stage 1: Snapshot raw_content & strip extraction boundary artifacts
    for f in vfs_files:
        if f.get("tag_status") == "generated":
            continue
        if "raw_content" not in f or f["raw_content"] is None:
            f["raw_content"] = f.get("content") or ""
        norm_p = _norm_rel(f.get("normalized_path") or f.get("path") or "")
        ext = _norm_ext(f.get("ext"), norm_p)

        if enable_autofix and not bool(f.get("all_metrics_match")):
            cleaned, lead_strip, b_fixes, anoms = strip_file_extraction_artifacts(
                f["raw_content"], ext=ext, file_path=norm_p
            )
            f["content"] = cleaned
            if lead_strip > 0 and int(f.get("start_md_line") or 0) > 0:
                f["start_md_line"] = int(f["start_md_line"]) + lead_strip
            leading_stripped_by_file[norm_p] = lead_strip
            boundary_fixes_by_file[norm_p] = b_fixes
            for bf in b_fixes:
                category_counts[bf["category"]] += 1
            structural_anomalies.extend(anoms)
        else:
            leading_stripped_by_file[norm_p] = 0
            boundary_fixes_by_file[norm_p] = []

    # Stage 2: Cross-file VFS filename & import path normalization
    filename_repairs: List[Dict[str, Any]] = []
    if enable_filename_normalization:
        filename_repairs = normalize_vfs_filenames_and_imports(vfs_files, directory_tree=directory_tree)
        for fr in filename_repairs:
            category_counts["filename_repair"] += 1
            old_p = fr["old_path"]
            new_p = fr["new_path"]
            if old_p in boundary_fixes_by_file:
                boundary_fixes_by_file[new_p] = boundary_fixes_by_file.pop(old_p)
            if old_p in leading_stripped_by_file:
                leading_stripped_by_file[new_p] = leading_stripped_by_file.pop(old_p)

    # Stage 3: Collect declared symbols across VFS for project-wide symmetric-letter casing alignment
    declared_symbols = collect_declared_symbols(vfs_files) if enable_autofix else {}

    # Stage 4: Column-0 risk detection & line-level OCR character/multi-char auto-resolution
    line_fixes_by_file: Dict[str, Dict[int, List[Dict[str, Any]]]] = {}
    col0_lines_by_file: Dict[str, Set[int]] = {}
    col0_total = 0

    for f in vfs_files:
        if f.get("tag_status") == "generated":
            continue
        norm_p = _norm_rel(f.get("normalized_path") or f.get("path") or "")
        ext = _norm_ext(f.get("ext"), norm_p)
        lines = (f.get("content") or "").split("\n")

        col0_set = detect_col0_risk_lines(lines, ext=ext) if enable_col0_audit else set()
        col0_lines_by_file[norm_p] = col0_set
        col0_total += len(col0_set)

        file_fixes: Dict[int, List[Dict[str, Any]]] = {}
        file_already_exact = bool(f.get("all_metrics_match"))
        if enable_autofix and not file_already_exact:
            new_lines: List[str] = []
            for idx, ln_txt in enumerate(lines):
                file_ln = idx + 1
                fixed_ln, ln_fixes = auto_resolve_ocr_line(
                    ln_txt,
                    ext=ext,
                    col0_risk=(file_ln in col0_set),
                    declared_symbols=declared_symbols,
                )
                new_lines.append(fixed_ln)
                if ln_fixes:
                    file_fixes[file_ln] = ln_fixes
                    for fx in ln_fixes:
                        category_counts[fx["category"]] += 1
            # Multi-line contextual OCR repairs (missing import `}` before `from`, JSX `];` closers)
            new_lines, ml_fixes = auto_resolve_multiline_ocr_blocks(new_lines, ext=ext)
            for ml_ln, ml_list in ml_fixes.items():
                file_fixes.setdefault(ml_ln, []).extend(ml_list)
                for fx in ml_list:
                    category_counts[fx["category"]] += 1
            f["content"] = "\n".join(new_lines)
            f["actual_lines"] = len(new_lines)
            f["actual_chars"] = len(f["content"])
            f["actual_size"] = len(f["content"].encode("utf-8"))

        line_fixes_by_file[norm_p] = file_fixes
        f["col0_risk_lines"] = sorted(col0_set)
        f["pre_compile_fixes_count"] = sum(len(v) for v in file_fixes.values()) + len(boundary_fixes_by_file.get(norm_p, []))

        # Attach part provenance directly on the VFS file entry
        tag_ln = int(f.get("tag_start_md_line") or f.get("start_md_line") or 1)
        p_num, p_tot, p_name, part_start_ln = resolve_part_for_bundle_line(tag_ln, part_segments)
        _, _, _, part_end_ln = resolve_part_for_bundle_line(int(f.get("end_md_line") or tag_ln), part_segments)
        f["part_number"] = p_num
        f["total_parts"] = p_tot
        f["part_name"] = p_name
        f["part_start_line"] = part_start_ln
        f["part_end_line"] = part_end_ln

    # Stage 5: Build hierarchical Part -> File -> Line <-> Bundle Part Line <-> Source Image Gutter map
    hierarchical_line_map = build_hierarchical_line_map(
        vfs_files=vfs_files,
        part_segments=part_segments,
        document_lines=document_lines,
        captured_frames=captured_frames,
        line_fixes_by_file=line_fixes_by_file,
        col0_lines_by_file=col0_lines_by_file,
        frames_by_part=frames_by_part,
        part_project_ids=part_project_ids,
    )

    # Propagate per-part correlated source_frame_ids back onto each VFS file entry
    for part_entry in hierarchical_line_map.get("parts") or []:
        for pf in part_entry.get("files") or []:
            if pf.get("source_frame_ids"):
                for vf in vfs_files:
                    if _norm_rel(vf.get("normalized_path") or vf.get("path") or "") == pf["normalized_path"]:
                        vf["source_frame_ids"] = list(pf["source_frame_ids"])
                        break

    # Stage 5b: Build per-file CODESCAN_FILE_START attribute comparison audit (size / lines / chars)
    bundle_attribute_audit = build_bundle_attribute_audit(
        vfs_files=vfs_files,
        markers_summary=markers_summary,
        part_header_metadata=part_header_metadata,
        compilation_summary=None,
    )

    # Stage 6: Build structured per-file diffs with inline char spans & gutter links
    diff_files: List[Dict[str, Any]] = []
    for f in vfs_files:
        if f.get("tag_status") == "generated":
            continue
        norm_p = _norm_rel(f.get("normalized_path") or f.get("path") or "")
        df = build_file_diff_entry(
            file_entry=f,
            raw_content=f.get("raw_content") or "",
            fixed_content=f.get("content") or "",
            file_line_map=hierarchical_line_map["by_file"].get(norm_p, {}),
            line_fixes_by_ln=line_fixes_by_file.get(norm_p, {}),
            boundary_fixes=boundary_fixes_by_file.get(norm_p, []),
            col0_lines=col0_lines_by_file.get(norm_p, set()),
            leading_stripped=leading_stripped_by_file.get(norm_p, 0),
        )
        if df["changed_lines_count"] > 0 or df.get("renamed_from"):
            diff_files.append(df)

    # Stage 7: Compute Dual Scores (baseline pre-compile; refreshed again after Node 11 AST compile check)
    dual_scores = compute_dual_ocr_and_correction_scores(
        vfs_files=vfs_files,
        diff_files=diff_files,
        filename_repairs=filename_repairs,
        structural_anomalies=structural_anomalies,
        category_counts=dict(category_counts),
        col0_total=col0_total,
        markers_summary=markers_summary,
        distinct_metrics_summary=distinct_metrics_summary,
        compilation_summary=None,
        hierarchical_line_map=hierarchical_line_map,
    )

    pre_compile_report = {
        "status": "completed",
        "executed_at": datetime.now().isoformat(),
        "enable_autofix": enable_autofix,
        "enable_filename_normalization": enable_filename_normalization,
        "enable_col0_audit": enable_col0_audit,
        "part_segments": part_segments,
        "filename_repairs": filename_repairs,
        "structural_anomalies": structural_anomalies,
        "category_counts": dict(category_counts),
        "col0_risk_lines_count": col0_total,
        "diff_files_count": len(diff_files),
        "total_changed_lines": sum(int(df["changed_lines_count"]) for df in diff_files),
        "total_fixes_applied": sum(int(v) for v in category_counts.values()),
        "diff_files": diff_files,
        "scores": dual_scores,
        "bundle_attribute_audit": bundle_attribute_audit,
        "_internal_line_fixes_by_file": line_fixes_by_file,
        "_internal_boundary_fixes_by_file": boundary_fixes_by_file,
        "_internal_leading_stripped_by_file": leading_stripped_by_file,
        "_internal_col0_lines_by_file": {k: sorted(v) for k, v in col0_lines_by_file.items()},
    }

    return {
        "vfs_files": vfs_files,
        "part_segments": part_segments,
        "hierarchical_line_map": hierarchical_line_map,
        "pre_compile_report": pre_compile_report,
        "diff_files": diff_files,
        "filename_repairs": filename_repairs,
        "structural_anomalies": structural_anomalies,
        "ocr_and_correction_scores": dual_scores,
        "bundle_attribute_audit": bundle_attribute_audit,
    }


def merge_ast_heals_into_diff_and_scores(
    vfs_files: List[Dict[str, Any]],
    pre_compile_report: Dict[str, Any],
    hierarchical_line_map: Dict[str, Any],
    compilation_summary: Dict[str, Any],
    markers_summary: Optional[Dict[str, Any]] = None,
    distinct_metrics_summary: Optional[Dict[str, Any]] = None,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """
    Called after Node 11 (AST & TypeScript Compiler Check) finishes so that:
      - Any compiler-driven auto-healed lines are merged into the unified `diff_files`
      - `ocr_and_correction_scores` reflects BOTH pre-compile substitutions AND AST compile-check results!
    """
    healed_lines = compilation_summary.get("healed_lines") or []
    ast_by_file: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for h in healed_lines:
        fp = _norm_rel(h.get("normalized_path") or h.get("file_path") or "")
        if fp:
            ast_by_file[fp].append(h)

    line_fixes_by_file = pre_compile_report.get("_internal_line_fixes_by_file") or {}
    boundary_fixes_by_file = pre_compile_report.get("_internal_boundary_fixes_by_file") or {}
    leading_stripped_by_file = pre_compile_report.get("_internal_leading_stripped_by_file") or {}
    col0_raw = pre_compile_report.get("_internal_col0_lines_by_file") or {}
    col0_by_file = {k: set(v) for k, v in col0_raw.items()}

    diff_files: List[Dict[str, Any]] = []
    for f in vfs_files:
        if f.get("tag_status") == "generated":
            continue
        norm_p = _norm_rel(f.get("normalized_path") or f.get("path") or "")
        df = build_file_diff_entry(
            file_entry=f,
            raw_content=f.get("raw_content") if f.get("raw_content") is not None else (f.get("content") or ""),
            fixed_content=f.get("content") or "",
            file_line_map=(hierarchical_line_map.get("by_file") or {}).get(norm_p, {}),
            line_fixes_by_ln=line_fixes_by_file.get(norm_p, {}),
            boundary_fixes=boundary_fixes_by_file.get(norm_p, []),
            ast_heals=ast_by_file.get(norm_p, []),
            col0_lines=col0_by_file.get(norm_p, set()),
            leading_stripped=int(leading_stripped_by_file.get(norm_p, 0)),
        )
        if df["changed_lines_count"] > 0 or df.get("renamed_from"):
            diff_files.append(df)

    category_counts = dict(pre_compile_report.get("category_counts") or {})
    if healed_lines:
        category_counts["ast_compile_heal"] = len(healed_lines)

    dual_scores = compute_dual_ocr_and_correction_scores(
        vfs_files=vfs_files,
        diff_files=diff_files,
        filename_repairs=pre_compile_report.get("filename_repairs") or [],
        structural_anomalies=pre_compile_report.get("structural_anomalies") or [],
        category_counts=category_counts,
        col0_total=int(pre_compile_report.get("col0_risk_lines_count") or 0),
        markers_summary=markers_summary,
        distinct_metrics_summary=distinct_metrics_summary,
        compilation_summary=compilation_summary,
        hierarchical_line_map=hierarchical_line_map,
    )

    pre_compile_report["diff_files"] = diff_files
    pre_compile_report["diff_files_count"] = len(diff_files)
    pre_compile_report["total_changed_lines"] = sum(int(df["changed_lines_count"]) for df in diff_files)
    pre_compile_report["category_counts"] = category_counts
    pre_compile_report["scores"] = dual_scores
    return diff_files, dual_scores


def serialize_pre_compile_report_public(report: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Strips private `_internal_*` keys before sending over FastAPI JSON / WebSocket."""
    if not isinstance(report, dict):
        return {}
    return {k: v for k, v in report.items() if not str(k).startswith("_internal_")}
