"""
Consolidated Analyzer Bundle Map (`[project name]_map.md`) Parser, OCR JSON Repairer,
Normalizer, and 4-Tier Validator.

Replaces the legacy per-part top-of-file header, ASCII Directory Structure, and
CODESCAN_INDEX table parsing with single-pass parsing of Analyzer's consolidated
`[project name]_map.md` schema:

  <!-- CODESCAN_MAP_START -->
  ```json
  {
    "schemaVersion": "1.0",
    "projectName": "...",
    "generatedBy": "Analyzer",
    "generatedAt": "...",
    "totalParts": 6,
    "totalProjectFiles": 342,
    "totalSize": "4.20 MB",
    "totalSizeBytes": 4404019,
    "totalPartFileBytes": 4450000,
    "totalLines": 85000,
    "totalChars": 4404019,
    "parts": [
      {
        "fileName": "Project_part1.md",
        "part": "1 of 6",
        "partIndex": 1,
        "totalParts": 6,
        "filesInPart": 50,
        "totalProjectFiles": 342,
        "partSize": "838.2 KB",
        "partSizeBytes": 858316,
        "partFileBytes": 865120,
        "partTotalLines": 17788,
        "partTotalChars": 858327,
        "directoryStructure": [
          {
            "path": "src/components",
            "files": [
              {
                "name": "App.tsx",
                "startLine": 3,
                "endLine": 120,
                "code_scan_index": {
                  "#": 1,
                  "path": "src/components/App.tsx",
                  "lines": 114,
                  "bytes": 3834
                }
              }
            ]
          }
        ]
      }
    ]
  }
  ```
  <!-- CODESCAN_MAP_END -->
"""

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

CODESCAN_MAP_START_RE = re.compile(
    r"^\s*(?:<[!=—\-–\s]{0,6})?\s*C[O0]DESCAN[_\-\s]*MAP[_\-\s]*START\b.*$",
    re.IGNORECASE,
)
CODESCAN_MAP_END_RE = re.compile(
    r"^\s*(?:<[!=—\-–\s]{0,6})?\s*C[O0]DESCAN[_\-\s]*MAP[_\-\s]*END\b.*$",
    re.IGNORECASE,
)

_RE_MAP_JSON_FENCE_OPEN = re.compile(r"^\s*`{2,4}\s*(?:json|jsonc)?\s*$", re.IGNORECASE)
_RE_MAP_JSON_FENCE_CLOSE = re.compile(r"^\s*`{2,4}\s*$")
_RE_LEADING_GUTTER_ON_JSON = re.compile(r"^\s*\d{1,6}\s+(?=[{\[\]\"'}`])")
_RE_OCR_NUMERIC_VAL = re.compile(
    r'(":\s*)([\-+]?[\doOlI|]+(?:\.[\doOlI|]+)?)(\s*[,}\]\r\n])'
)
_RE_TRAILING_COMMA = re.compile(r",(\s*[}\]])")
_RE_SEMICOLON_LINE_END = re.compile(r";\s*$", re.MULTILINE)
_RE_MISSING_COMMA_BETWEEN_PROPS = re.compile(
    r'((?:"(?:[^"\\]|\\.)*"|true|false|null|\-?\d+(?:\.\d+)?|[\}\]]))\s*\n(\s*"[^"\r\n]+"\s*:)',
    re.IGNORECASE,
)
_RE_MISSING_COMMA_BETWEEN_OBJS = re.compile(r"\}\s*\n(\s*\{)")
_RE_SIZE_LABEL = re.compile(r"([\d,]+(?:\.\d+)?)\s*(MB|KB|B)\b", re.IGNORECASE)
_RE_PART_RATIO = re.compile(r"(\d+)\s*(?:of|/)\s*(\d+)", re.IGNORECASE)
_OCR_DIGIT_FIX = str.maketrans({"o": "0", "O": "0", "l": "1", "I": "1", "|": "1"})
_SMART_PUNCT_FIX = str.maketrans({
    "\u201c": '"',
    "\u201d": '"',
    "\u2018": "'",
    "\u2019": "'",
    "\uff02": '"',
    "\uff07": "'",
    "\uff1a": ":",
    "\uff0c": ",",
    "\uff1b": ";",
    "\uff5b": "{",
    "\uff5d": "}",
    "\uff3b": "[",
    "\uff3d": "]",
})


def _normalize_vfs_path_local(raw_path: str) -> str:
    s = str(raw_path or "").strip().strip("`'\"")
    if not s:
        return ""
    s = s.replace("\\", "/")
    s = re.sub(r"^[a-zA-Z]:/+", "", s)
    s = re.sub(r"/+", "/", s)
    s = re.sub(r"^\./+", "", s)
    return s.strip("/")


def _safe_int(val: Any, default: int = 0) -> int:
    if val is None or isinstance(val, bool):
        return default
    if isinstance(val, (int, float)):
        return int(val)
    s = str(val).strip().translate(_OCR_DIGIT_FIX).replace(",", "")
    m = re.search(r"-?\d+", s)
    if not m:
        return default
    try:
        return int(m.group(0))
    except Exception:
        return default


def _safe_float(val: Any, default: float = 0.0) -> float:
    if val is None or isinstance(val, bool):
        return default
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val).strip().translate(_OCR_DIGIT_FIX).replace(",", "")
    m = re.search(r"-?\d+(?:\.\d+)?", s)
    if not m:
        return default
    try:
        return float(m.group(0))
    except Exception:
        return default


def _parse_size_label_to_bytes(size_label: str) -> int:
    m = _RE_SIZE_LABEL.search(str(size_label or ""))
    if not m:
        return 0
    num = _safe_float(m.group(1), 0.0)
    unit = m.group(2).upper()
    if unit == "MB":
        return int(round(num * 1024.0 * 1024.0))
    if unit == "KB":
        return int(round(num * 1024.0))
    return int(round(num))


def _format_size_kb_label(size_bytes: int) -> str:
    if size_bytes <= 0:
        return "0.0 KB"
    return f"{size_bytes / 1024.0:.1f} KB"


def _repair_unescaped_backslashes_in_json(text: str) -> str:
    r"""
    Repairs single unescaped backslashes inside JSON string literals caused by OCR
    dropping one backslash from Windows paths (e.g. `"C:\\Projects\\test\\App.ts"` OCR'd
    as `"C:\Projects\test\App.ts"`), while preserving valid JSON escapes.
    """
    out: List[str] = []
    in_string = False
    n = len(text)
    i = 0
    while i < n:
        ch = text[i]
        if not in_string:
            if ch == '"':
                in_string = True
            out.append(ch)
            i += 1
            continue

        # Inside a JSON double-quoted string literal
        if ch == '"':
            in_string = False
            out.append(ch)
            i += 1
            continue

        if ch == "\\":
            if i + 1 >= n:
                out.append("\\\\")
                i += 1
                continue
            nxt = text[i + 1]
            if nxt in ("\\", '"', "/"):
                out.append("\\")
                out.append(nxt)
                i += 2
                continue
            if nxt == "u" and i + 5 < n and all(c in "0123456789abcdefABCDEF" for c in text[i + 2 : i + 6]):
                out.append(text[i : i + 6])
                i += 6
                continue
            # If `\b`, `\f`, `\n`, `\r`, `\t` is immediately followed by path/identifier chars
            # (e.g. `\node_modules`, `\tests`, `\build`, `\features`, `\routes`), it's a Windows path!
            if nxt in ("b", "f", "n", "r", "t"):
                after_nxt = text[i + 2] if (i + 2) < n else ""
                if after_nxt and (after_nxt.isalnum() or after_nxt in ("_", "-", ".", "\\", "/")):
                    out.append("\\\\")
                    out.append(nxt)
                    i += 2
                    continue
                out.append("\\")
                out.append(nxt)
                i += 2
                continue
            # Any other escape char (like `\P`, `\I`, `\s`, `\A`) is invalid JSON -> double backslash
            out.append("\\\\")
            out.append(nxt)
            i += 2
            continue

        out.append(ch)
        i += 1
    return "".join(out)


def repair_ocr_json_text(raw_json: str) -> str:
    """
    Repairs common OCR artifacts in pretty-printed JSON captured from Teams Markdown editor:
      - Smart quotes / fullwidth punctuation
      - Stray leading gutter line numbers on JSON lines
      - Unescaped Windows backslashes inside string literals
      - OCR digit confusions (`l`, `I`, `O`, `|`) inside numeric property values
      - Trailing commas, stray line-end semicolons, and missing commas between lines
    """
    if not raw_json:
        return ""
    cleaned_lines: List[str] = []
    for raw_ln in raw_json.splitlines():
        ln = raw_ln.translate(_SMART_PUNCT_FIX)
        ln = _RE_LEADING_GUTTER_ON_JSON.sub("", ln)
        if _RE_MAP_JSON_FENCE_OPEN.match(ln) or _RE_MAP_JSON_FENCE_CLOSE.match(ln):
            continue
        cleaned_lines.append(ln)
    text = "\n".join(cleaned_lines).strip()
    if not text:
        return ""

    # Trim any non-JSON preamble/postamble outside outer `{ ... }`
    first_brace = text.find("{")
    last_brace = text.rfind("}")
    if first_brace >= 0 and last_brace > first_brace:
        text = text[first_brace : last_brace + 1]

    text = _repair_unescaped_backslashes_in_json(text)
    text = _RE_SEMICOLON_LINE_END.sub(",", text)

    def _fix_num_match(m: re.Match) -> str:
        val_tok = m.group(2)
        if any(c.isdigit() for c in val_tok) or val_tok in ("l", "I", "O", "o", "|"):
            fixed = val_tok.translate(_OCR_DIGIT_FIX)
            return f"{m.group(1)}{fixed}{m.group(3)}"
        return m.group(0)

    text = _RE_OCR_NUMERIC_VAL.sub(_fix_num_match, text)
    text = _RE_MISSING_COMMA_BETWEEN_PROPS.sub(r"\1,\n\2", text)
    text = _RE_MISSING_COMMA_BETWEEN_OBJS.sub(r"},\n\1", text)
    text = _RE_TRAILING_COMMA.sub(r"\1", text)
    return text


def _extract_balanced_objects_from_parts_array(text: str) -> List[Dict[str, Any]]:
    """
    Last-resort resilient extractor: if a single page in a huge `_map.md` had severe OCR
    corruption preventing whole-document `json.loads`, recover every intact part object
    inside `"parts": [ ... ]` individually so valid parts are not lost.
    """
    m_parts = re.search(r'"parts"\s*:\s*\[', text)
    if not m_parts:
        return []
    start_idx = m_parts.end()
    n = len(text)
    i = start_idx
    recovered: List[Dict[str, Any]] = []
    depth = 0
    in_str = False
    escape = False
    obj_start = -1

    while i < n:
        ch = text[i]
        if in_str:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_str = False
            i += 1
            continue

        if ch == '"':
            in_str = True
        elif ch == "{":
            if depth == 0:
                obj_start = i
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0 and obj_start >= 0:
                snippet = text[obj_start : i + 1]
                try:
                    parsed_part = json.loads(snippet)
                    if isinstance(parsed_part, dict) and (
                        parsed_part.get("fileName")
                        or parsed_part.get("file_name")
                        or parsed_part.get("partIndex")
                        or parsed_part.get("part_index")
                    ):
                        recovered.append(parsed_part)
                except Exception:
                    pass
                obj_start = -1
        elif ch == "]" and depth == 0:
            break
        i += 1
    return recovered


def render_ascii_tree_from_map_directory_structure(
    directory_structure: List[Dict[str, Any]],
    root_label: str = ".",
) -> str:
    """
    Renders a clean ASCII directory tree with `[Lstart-Lend]` bounds directly from
    a `_map.md` part's nested `directoryStructure` array for sidebar Tree preview.
    """
    dirs = [d for d in (directory_structure or []) if isinstance(d, dict)]
    if not dirs:
        return ""
    sorted_dirs = sorted(dirs, key=lambda d: str(d.get("path") or "Root").lower())
    lines: List[str] = [root_label or "."]
    for d_idx, d_entry in enumerate(sorted_dirs):
        is_last_dir = d_idx == len(sorted_dirs) - 1
        dir_path = str(d_entry.get("path") or "Root").strip() or "Root"
        dir_prefix = "└── " if is_last_dir else "├── "
        child_indent = "    " if is_last_dir else "│   "
        lines.append(f"{dir_prefix}{dir_path.rstrip('/')}/")
        files = [f for f in (d_entry.get("files") or []) if isinstance(f, dict)]
        for f_idx, f_entry in enumerate(files):
            is_last_file = f_idx == len(files) - 1
            f_prefix = "└── " if is_last_file else "├── "
            fname = str(f_entry.get("name") or "").strip()
            sl = _safe_int(f_entry.get("startLine", f_entry.get("start_line")), 0)
            el = _safe_int(f_entry.get("endLine", f_entry.get("end_line")), 0)
            range_str = f" [L{sl}-L{el}]" if (sl > 0 and el >= sl) else ""
            lines.append(f"{child_indent}{f_prefix}{fname}{range_str}")
    return "\n".join(lines)


def correlate_bundle_map_part_metadata(
    part_entry: Dict[str, Any],
    dir_structure: Optional[Dict[str, Any]] = None,
    codescan_index: Optional[List[Dict[str, Any]]] = None,
    *,
    map_file_name: str = "",
    map_frames_captured: int = 0,
    map_end_line: int = 0,
    stop_gate_triggered: bool = False,
    verification_error: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Validates internal consistency of a single part extracted from `[project name]_map.md`:
      - Part header attributes (`fileName`, `partIndex`, `totalParts`, `filesInPart`,
        `partSizeBytes`, `partTotalLines`, `partTotalChars`)
      - Nested `directoryStructure` (`path`, `files[]` with `name`, `startLine`, `endLine`)
      - Nested `code_scan_index` (`#`, `path`, `lines`, `bytes`)

    Supports either a single normalized `part_entry` dict OR explicit `(part_header, dir_structure, codescan_index)` args.

    Computes deterministic 4-tier verification statuses:
      - `undetermined` (grey)
      - `matched`      (green, 100%)
      - `partial`      (orange, >0% and <100%)
      - `error`        (red)
    """
    pt = dict(part_entry or {})
    ds = dict(dir_structure if dir_structure is not None else (pt.get("directory_structure") or {}))
    dir_files = [dict(f) for f in (ds.get("file_ranges") or []) if isinstance(f, dict)]
    idx_entries = [
        dict(e)
        for e in (codescan_index if codescan_index is not None else (pt.get("codescan_index") or []))
        if isinstance(e, dict)
    ]

    header_files = _safe_int(pt.get("files_in_part"), 0)
    part_size_bytes = _safe_int(pt.get("part_size_bytes"), 0)
    part_size_kb = _safe_float(pt.get("part_size_kb"), 0.0)
    decl_lines = _safe_int(pt.get("declared_lines"), 0)
    decl_chars = _safe_int(pt.get("declared_chars"), 0)
    dir_count = len(dir_files)
    idx_count = len(idx_entries)
    has_err = bool(verification_error)

    discrepancies: List[str] = []
    if verification_error:
        discrepancies.append(str(verification_error))

    # 1. Header check
    hdr_checks = [
        bool(pt.get("file_name")),
        _safe_int(pt.get("part_number"), 0) > 0,
        _safe_int(pt.get("total_parts"), 0) > 0,
        header_files > 0,
        (part_size_bytes > 0 or part_size_kb > 0),
        decl_lines > 0,
        decl_chars > 0,
    ]
    if has_err:
        header_status, header_match_pct = "error", 0.0
    elif not any(hdr_checks):
        header_status, header_match_pct = "undetermined", 0.0
    elif all(hdr_checks):
        header_status, header_match_pct = "matched", 100.0
    else:
        header_match_pct = round((sum(1 for ok in hdr_checks if ok) / len(hdr_checks)) * 100.0, 1)
        header_status = "partial"
        discrepancies.append(f"Part header attributes incomplete ({header_match_pct}%)")

    # 2. Directory Structure check
    counts_match = bool(
        (header_files > 0 and dir_count == header_files and idx_count == header_files)
        or (header_files <= 0 and dir_count > 0 and dir_count == idx_count)
    )
    if header_files > 0 and dir_count != header_files:
        discrepancies.append(f"Header filesInPart ({header_files}) != directoryStructure files ({dir_count})")
    if header_files > 0 and idx_count != header_files:
        discrepancies.append(f"Header filesInPart ({header_files}) != code_scan_index entries ({idx_count})")

    ranged_ok = sum(
        1 for fr in dir_files
        if _safe_int(fr.get("start_line"), 0) > 0 and _safe_int(fr.get("end_line"), 0) >= _safe_int(fr.get("start_line"), 0)
    )
    if has_err:
        dir_tree_status, dir_tree_match_pct = "error", 0.0
    elif dir_count == 0:
        dir_tree_status = "error" if header_files > 0 else "undetermined"
        dir_tree_match_pct = 0.0
    elif counts_match and ranged_ok == dir_count:
        dir_tree_status, dir_tree_match_pct = "matched", 100.0
    else:
        denom = max(header_files, dir_count, 1)
        dir_tree_match_pct = round(min(99.9, (min(ranged_ok, denom) / denom) * 100.0), 1)
        dir_tree_status = "partial"

    # 3. Nested code_scan_index per-file validation (per-part numbering 1..N)
    correlated_entries: List[Dict[str, Any]] = []
    range_matched_count = 0
    range_mismatch_count = 0
    sum_idx_lines = 0
    sum_idx_bytes = 0

    for seq_i, entry in enumerate(idx_entries, start=1):
        cp = dict(entry)
        fnum = _safe_int(cp.get("file_number"), 0)
        raw_p = str(cp.get("path") or "").strip()
        sl = _safe_int(cp.get("start_line"), 0)
        el = _safe_int(cp.get("end_line"), 0)
        ln_cnt = _safe_int(cp.get("lines"), 0)
        sz_bytes = _safe_int(cp.get("size"), 0)
        sum_idx_lines += max(0, ln_cnt)
        sum_idx_bytes += max(0, sz_bytes)

        p0_reasons: List[str] = []
        valid_bounds = bool(sl > 0 and el >= sl)
        if valid_bounds:
            range_matched_count += 1
        else:
            range_mismatch_count += 1
            p0_reasons.append(f"Invalid line bounds L{sl}-L{el}")

        checks = [
            fnum > 0,
            bool(raw_p),
            valid_bounds,
            ln_cnt >= 0 and (ln_cnt > 0 or sz_bytes == 0),
            sz_bytes >= 0,
        ]
        if fnum <= 0:
            p0_reasons.append("Missing '#' file number in code_scan_index")
        if not raw_p:
            p0_reasons.append("Missing path in code_scan_index")

        if has_err or not valid_bounds:
            file_p0_status = "error"
            file_p0_pct = 0.0
        elif all(checks):
            file_p0_status = "matched"
            file_p0_pct = 100.0
        else:
            file_p0_status = "partial"
            file_p0_pct = round((sum(1 for ok in checks if ok) / len(checks)) * 100.0, 1)

        cp["index_populated"] = True
        cp["dir_structure_matched"] = True
        cp["dir_start_line"] = sl
        cp["dir_end_line"] = el
        cp["dir_range_aligned"] = valid_bounds
        cp["p0_verification_status"] = file_p0_status
        cp["p0_match_pct"] = file_p0_pct
        cp["p0_mismatch_reasons"] = p0_reasons
        cp.setdefault("verification_status", "pending")
        cp["source"] = "bundle_map"
        correlated_entries.append(cp)

    if decl_lines > 0 and idx_count > 0 and sum_idx_lines > 0 and sum_idx_lines != decl_lines:
        discrepancies.append(f"Sum of code_scan_index lines ({sum_idx_lines}) != partTotalLines ({decl_lines})")
    if part_size_bytes > 0 and idx_count > 0 and sum_idx_bytes > 0 and sum_idx_bytes != part_size_bytes:
        discrepancies.append(f"Sum of code_scan_index bytes ({sum_idx_bytes}) != partSizeBytes ({part_size_bytes})")

    if has_err:
        idx_status, idx_match_pct = "error", 0.0
    elif idx_count == 0:
        idx_status = "error" if header_files > 0 else "undetermined"
        idx_match_pct = 0.0
    else:
        file_matched_cnt = sum(1 for e in correlated_entries if e.get("p0_verification_status") == "matched")
        file_error_cnt = sum(1 for e in correlated_entries if e.get("p0_verification_status") == "error")
        if counts_match and file_matched_cnt == idx_count and file_error_cnt == 0 and not discrepancies:
            idx_status, idx_match_pct = "matched", 100.0
        elif file_error_cnt == idx_count:
            idx_status, idx_match_pct = "error", 0.0
        else:
            avg_pct = sum(float(e.get("p0_match_pct") or 0.0) for e in correlated_entries) / max(1, idx_count)
            count_factor = 1.0 if counts_match else (min(idx_count, max(header_files, dir_count, 1)) / max(idx_count, header_files, dir_count, 1))
            # Mild penalty if sum of lines/bytes differs from part header totals
            totals_factor = 0.95 if discrepancies else 1.0
            idx_match_pct = round(min(99.9, avg_pct * count_factor * totals_factor), 1)
            idx_status = "partial"

    section_statuses = [header_status, dir_tree_status, idx_status]
    if "error" in section_statuses:
        overall_p0_status = "error"
    elif all(s == "matched" for s in section_statuses):
        overall_p0_status = "matched"
    elif any(s in ("matched", "partial") for s in section_statuses):
        overall_p0_status = "partial"
    else:
        overall_p0_status = "undetermined"

    p0_counts = {
        "total": len(correlated_entries),
        "matched": sum(1 for e in correlated_entries if e.get("p0_verification_status") == "matched"),
        "partial": sum(1 for e in correlated_entries if e.get("p0_verification_status") == "partial"),
        "error": sum(1 for e in correlated_entries if e.get("p0_verification_status") == "error"),
        "undetermined": sum(1 for e in correlated_entries if e.get("p0_verification_status") == "undetermined"),
    }

    eff_map_name = map_file_name or str(pt.get("map_file_name") or "")
    p0_verification = {
        "source": "bundle_map",
        "map_file_name": eff_map_name,
        "map_frames_captured": int(map_frames_captured or 0),
        "map_end_line": int(map_end_line or 0),
        "stop_gate_triggered": bool(stop_gate_triggered),
        "overall_status": overall_p0_status,
        "header_status": header_status,
        "header_match_pct": header_match_pct,
        "dir_tree_status": dir_tree_status,
        "dir_tree_match_pct": dir_tree_match_pct,
        "dir_tree_completed": bool(ds.get("has_directory_structure") or dir_count > 0),
        "codescan_index_status": idx_status,
        "codescan_index_match_pct": idx_match_pct,
        "p0_file_counts": p0_counts,
        "discrepancies": discrepancies,
        "error": verification_error,
    }
    summary = (
        f"Map Header={header_files or '?'}f · DirTree={dir_count}f · Index={idx_count}f"
        + (f" ({range_matched_count}/{idx_count} ranges valid)" if idx_count > 0 else "")
    )
    return {
        "status": overall_p0_status,
        "overall_p0_status": overall_p0_status,
        "header_status": header_status,
        "header_match_pct": header_match_pct,
        "dir_tree_status": dir_tree_status,
        "dir_tree_match_pct": dir_tree_match_pct,
        "codescan_index_status": idx_status,
        "codescan_index_match_pct": idx_match_pct,
        "p0_file_counts": p0_counts,
        "p0_verification": p0_verification,
        "header_files_in_part": header_files,
        "dir_structure_files_count": dir_count,
        "codescan_index_files_count": idx_count,
        "counts_match": counts_match,
        "range_matched_count": range_matched_count,
        "range_mismatch_count": range_mismatch_count,
        "correlated_entries": correlated_entries,
        "dir_file_ranges": dir_files,
        "discrepancies": discrepancies,
        "error": verification_error,
        "summary": summary,
    }


def normalize_map_part_entry(
    raw_part: Dict[str, Any],
    schema_meta: Optional[Dict[str, Any]] = None,
    fallback_index: int = 1,
    map_file_name: str = "",
    fallback_tech_stack: str = "",
) -> Dict[str, Any]:
    """
    Normalizes one `MarkdownMapPartEntry` from `_map.md` into Small-Fling's unified
    per-part structure containing:
      - Header attributes (`file_name`, `part_number`, `total_parts`, `files_in_part`,
        `total_project_files`, `part_size_kb`, `part_size_bytes`, `part_file_bytes`,
        `declared_lines`, `declared_chars`, `expected_markdown_lines`)
      - `directory_structure` (`directories`, `file_ranges`, `raw_tree`, `file_count`)
      - `codescan_index` (sorted per-part `1..N` entries from nested `code_scan_index`)
      - `correlation` & `p0_verification`
    """
    from alignment_engine import parse_multipart_markdown_filename, split_bundle_and_tech_stack

    meta = dict(schema_meta or {})
    rp = dict(raw_part or {})

    file_name = str(rp.get("fileName") or rp.get("file_name") or "").strip()
    part_str = str(rp.get("part") or "").strip()
    m_ratio = _RE_PART_RATIO.search(part_str)
    ratio_idx = _safe_int(m_ratio.group(1), 0) if m_ratio else 0
    ratio_tot = _safe_int(m_ratio.group(2), 0) if m_ratio else 0

    mp_fn = parse_multipart_markdown_filename(file_name) if file_name else {}
    part_index = (
        _safe_int(rp.get("partIndex", rp.get("part_index")), 0)
        or ratio_idx
        or _safe_int(mp_fn.get("part_number"), 0)
        or max(1, int(fallback_index))
    )
    total_parts = (
        _safe_int(rp.get("totalParts", rp.get("total_parts")), 0)
        or ratio_tot
        or _safe_int(meta.get("totalParts", meta.get("total_parts")), 0)
        or part_index
    )

    stack_folder = str(
        rp.get("folderSlug")
        or rp.get("folder_slug")
        or meta.get("folderSlug")
        or meta.get("folder_slug")
        or fallback_tech_stack
        or mp_fn.get("tech_stack_folder")
        or (split_bundle_and_tech_stack(file_name).get("tech_stack_folder") if file_name else "")
        or ""
    ).strip()
    stack_id = str(rp.get("stackId") or rp.get("stack_id") or meta.get("stackId") or "").strip()
    stack_name = str(rp.get("stackName") or rp.get("stack_name") or meta.get("stackName") or "").strip()
    stack_category = str(rp.get("stackCategory") or rp.get("stack_category") or meta.get("stackCategory") or "").strip()
    tech_stack_label = f"{stack_name} [{stack_category}]" if (stack_name and stack_category) else stack_name

    raw_dirs = rp.get("directoryStructure")
    if raw_dirs is None:
        raw_dirs = rp.get("directory_structure")
    dir_entries: List[Dict[str, Any]] = [dict(d) for d in (raw_dirs or []) if isinstance(d, dict)]

    file_ranges: List[Dict[str, Any]] = []
    codescan_index: List[Dict[str, Any]] = []
    max_end_line = 0
    sum_file_lines = 0
    sum_file_bytes = 0

    for d_entry in dir_entries:
        dir_path = str(d_entry.get("path") or "Root").strip() or "Root"
        d_files = [f for f in (d_entry.get("files") or []) if isinstance(f, dict)]
        for f_entry in d_files:
            fname = str(f_entry.get("name") or "").strip()
            sl = _safe_int(f_entry.get("startLine", f_entry.get("start_line")), 0)
            el = _safe_int(f_entry.get("endLine", f_entry.get("end_line")), 0)
            if el > max_end_line:
                max_end_line = el

            csi = f_entry.get("code_scan_index")
            if not isinstance(csi, dict):
                csi = f_entry.get("codeScanIndex") if isinstance(f_entry.get("codeScanIndex"), dict) else {}

            fnum = _safe_int(csi.get("#", csi.get("index", csi.get("file_number"))), 0)
            full_path = str(csi.get("path") or "").strip()
            if not full_path:
                full_path = fname if dir_path in ("", ".", "Root") else f"{dir_path.rstrip('/')}/{fname}"
            norm_path = _normalize_vfs_path_local(full_path)
            short_name = fname or (Path(norm_path).name if norm_path else full_path)
            f_lines = _safe_int(csi.get("lines"), 0)
            f_bytes = _safe_int(csi.get("bytes", csi.get("size")), 0)
            sum_file_lines += max(0, f_lines)
            sum_file_bytes += max(0, f_bytes)
            ext = Path(norm_path or short_name).suffix.lower() if (norm_path or short_name) else ""

            file_ranges.append({
                "path": full_path,
                "dir_path": dir_path,
                "normalized_path": norm_path,
                "short_name": short_name,
                "start_line": sl,
                "end_line": el,
                "has_line_range": bool(sl > 0 and el >= sl),
                "file_number": fnum,
                "lines": f_lines,
                "size": f_bytes,
            })

            codescan_index.append({
                "file_number": fnum,
                "path": full_path,
                "normalized_path": norm_path,
                "short_name": short_name,
                "dir_path": dir_path,
                "start_line": sl,
                "end_line": el,
                "lines": f_lines,
                "size": f_bytes,
                "type": ext,
                "chars": 0,
                "verification_status": "pending",
                "index_populated": True,
                "dir_structure_matched": True,
                "dir_start_line": sl,
                "dir_end_line": el,
                "dir_range_aligned": bool(sl > 0 and el >= sl),
                "source": "bundle_map",
            })

    # Sort codescan_index by per-part `#` (1..N) and start_line
    codescan_index.sort(
        key=lambda e: (
            e["file_number"] if e["file_number"] > 0 else 999999,
            e["start_line"] if e["start_line"] > 0 else 999999,
            e["path"],
        )
    )
    # Assign sequential fallback numbering only if `#` was dropped by OCR
    for seq_idx, entry in enumerate(codescan_index, start=1):
        if entry["file_number"] <= 0:
            entry["file_number"] = seq_idx

    files_in_part = _safe_int(rp.get("filesInPart", rp.get("files_in_part")), 0) or len(codescan_index)
    total_project_files = (
        _safe_int(rp.get("totalProjectFiles", rp.get("total_project_files")), 0)
        or _safe_int(meta.get("totalProjectFiles", meta.get("total_project_files")), 0)
        or files_in_part
    )

    part_size_label = str(rp.get("partSize") or rp.get("part_size") or "").strip()
    part_size_bytes = (
        _safe_int(rp.get("partSizeBytes", rp.get("part_size_bytes")), 0)
        or _parse_size_label_to_bytes(part_size_label)
        or sum_file_bytes
    )
    part_file_bytes = _safe_int(rp.get("partFileBytes", rp.get("part_file_bytes")), 0) or part_size_bytes
    part_size_kb = round(part_size_bytes / 1024.0, 2) if part_size_bytes > 0 else 0.0
    if not part_size_label and part_size_bytes > 0:
        part_size_label = _format_size_kb_label(part_size_bytes)

    declared_lines = _safe_int(rp.get("partTotalLines", rp.get("part_total_lines")), 0) or sum_file_lines
    declared_chars = _safe_int(rp.get("partTotalChars", rp.get("part_total_chars")), 0)

    # Exact 1-based EOF line of headerless split part:
    # Last file's `<!-- CODESCAN_FILE_END -->` is at `max_end_line`, followed by blank line (+1) and `---` (+2).
    expected_markdown_lines = (max_end_line + 2) if max_end_line > 0 else declared_lines

    raw_tree = render_ascii_tree_from_map_directory_structure(dir_entries)
    ranged_count = sum(1 for fr in file_ranges if fr.get("has_line_range"))
    count_matched = bool(files_in_part > 0 and len(file_ranges) == files_in_part)

    directory_structure_obj: Dict[str, Any] = {
        "has_directory_structure": bool(dir_entries or file_ranges),
        "directory_structure_complete": bool(dir_entries and count_matched and ranged_count == len(file_ranges)),
        "source": "bundle_map",
        "map_file_name": map_file_name,
        "directories": dir_entries,
        "file_ranges": file_ranges,
        "file_count": len(file_ranges),
        "ranged_file_count": ranged_count,
        "header_files_in_part": files_in_part,
        "count_matched": count_matched,
        "raw_tree": raw_tree,
    }

    base_prefix = str(
        mp_fn.get("parent_bundle_name")
        or mp_fn.get("base_prefix")
        or meta.get("projectName")
        or ""
    ).strip()

    normalized: Dict[str, Any] = {
        "part_number": part_index,
        "stack_part_number": part_index,
        "stack_total_parts": total_parts,
        "total_parts": total_parts,
        "part_label": part_str or f"{part_index} of {total_parts}",
        "scope_label": f"MD {part_index} / {total_parts}",
        "file_name": file_name or f"{base_prefix or 'Bundle'}_part{part_index}.md",
        "base_prefix": base_prefix,
        "file_part_tag": f"part{part_index}",
        "part_title_tag": f"(Part {part_index} of {total_parts})",
        "tech_stack_folder": stack_folder,
        "tech_stack_label": tech_stack_label,
        "stack_id": stack_id,
        "stack_name": stack_name,
        "stack_category": stack_category,
        "files_in_part": files_in_part,
        "total_project_files": total_project_files,
        "part_size_kb": part_size_kb,
        "part_size_bytes": part_size_bytes,
        "part_file_bytes": part_file_bytes,
        "part_size_label": part_size_label,
        "declared_lines": declared_lines,
        "declared_chars": declared_chars,
        "expected_markdown_lines": expected_markdown_lines,
        "target_total_lines": expected_markdown_lines,
        "generated_by_found": bool(meta.get("generatedBy")),
        "generated_by_label": str(meta.get("generatedBy") or "Analyzer"),
        "generated_at": str(meta.get("generatedAt") or ""),
        "source": "bundle_map",
        "map_file_name": map_file_name,
        "header_verified": bool(files_in_part > 0 and (declared_lines > 0 or part_size_bytes > 0)),
        "metadata_complete": bool(
            file_name
            and files_in_part > 0
            and part_size_bytes > 0
            and declared_lines > 0
            and declared_chars > 0
        ),
        "directory_structure": directory_structure_obj,
        "directory_structure_file_count": len(file_ranges),
        "directory_structure_file_ranges": file_ranges,
        "codescan_index": codescan_index,
        "codescan_index_count": len(codescan_index),
        "codescan_index_complete": bool(len(codescan_index) > 0 and len(codescan_index) == files_in_part),
        "codescan_index_checked": True,
        "replace_codescan_index": True,
        "status": "pending",
    }

    corr = correlate_bundle_map_part_metadata(normalized)
    normalized["codescan_index"] = corr["correlated_entries"]
    normalized["directory_structure"]["verification_status"] = corr["dir_tree_status"]
    normalized["directory_structure"]["match_pct"] = corr["dir_tree_match_pct"]
    normalized["correlation"] = corr
    normalized["correlation_status"] = corr["overall_p0_status"]
    normalized["correlation_summary"] = corr["summary"]
    normalized["p0_verification"] = {
        "source": "bundle_map",
        "map_file_name": map_file_name,
        "overall_status": corr["overall_p0_status"],
        "header_status": corr["header_status"],
        "header_match_pct": corr["header_match_pct"],
        "dir_tree_status": corr["dir_tree_status"],
        "dir_tree_match_pct": corr["dir_tree_match_pct"],
        "dir_tree_completed": bool(directory_structure_obj["has_directory_structure"] and len(file_ranges) > 0),
        "codescan_index_status": corr["codescan_index_status"],
        "codescan_index_match_pct": corr["codescan_index_match_pct"],
        "p0_file_counts": corr["p0_file_counts"],
        "discrepancies": corr["discrepancies"],
        "error": corr["error"],
    }
    return normalized


def parse_bundle_map_markdown(
    md_input: Union[str, List[str], Dict[int, Any]],
    map_file_name: str = "",
    start_line_offset: int = 1,
    tech_stack_folder: str = "",
) -> Dict[str, Any]:
    """
    Parses a consolidated Analyzer `[project name]_map.md` document (either raw text,
    list of lines, or `{line_number: text|dict}` OCR map) containing:
      `<!-- CODESCAN_MAP_START -->`
      ```json
      { "schemaVersion": "1.0", ..., "parts": [...] }
      ```
      `<!-- CODESCAN_MAP_END -->`

    Supports strict `json.loads` first, followed by OCR JSON repair and resilient
    per-part recovery so minor OCR glitches never break initialization.
    """
    lines_with_nums: List[Tuple[int, str]] = []
    if isinstance(md_input, str):
        for idx, ln in enumerate(md_input.splitlines()):
            lines_with_nums.append((start_line_offset + idx, ln))
    elif isinstance(md_input, dict):
        for k in sorted(md_input.keys(), key=lambda x: int(x)):
            v = md_input[k]
            txt = v.get("text", "") if isinstance(v, dict) else str(v or "")
            lines_with_nums.append((int(k), str(txt)))
    elif isinstance(md_input, list):
        for idx, item in enumerate(md_input):
            if isinstance(item, dict):
                ln_n = int(item.get("line_number") or (start_line_offset + idx))
                lines_with_nums.append((ln_n, str(item.get("text") or "")))
            else:
                lines_with_nums.append((start_line_offset + idx, str(item or "")))

    map_start_line = 0
    map_end_line = 0
    has_map_start = False
    has_map_end = False
    json_lines: List[str] = []
    in_map_block = False

    for ln_num, raw_txt in lines_with_nums:
        stripped = str(raw_txt or "").strip()
        if CODESCAN_MAP_START_RE.match(stripped):
            has_map_start = True
            if map_start_line <= 0:
                map_start_line = ln_num
            in_map_block = True
            continue
        if CODESCAN_MAP_END_RE.match(stripped):
            has_map_end = True
            map_end_line = ln_num
            in_map_block = False
            break
        if in_map_block:
            json_lines.append(str(raw_txt or ""))

    # Fallback: if OCR clipped the HTML comment tags, extract between ```json ... ``` or outermost `{ ... }`
    if not json_lines and lines_with_nums:
        all_lines = [t for _, t in lines_with_nums]
        in_fence = False
        for t in all_lines:
            if not in_fence and _RE_MAP_JSON_FENCE_OPEN.match(t.strip()):
                in_fence = True
                continue
            if in_fence and _RE_MAP_JSON_FENCE_CLOSE.match(t.strip()):
                break
            if in_fence:
                json_lines.append(t)
        if not json_lines:
            joined_all = "\n".join(all_lines)
            fb = joined_all.find("{")
            lb = joined_all.rfind("}")
            if fb >= 0 and lb > fb:
                json_lines = joined_all[fb : lb + 1].splitlines()

    raw_json_block = "\n".join(json_lines).strip()
    # Strip optional ```json ... ``` wrapper
    fence_m = re.match(r"^`{2,4}(?:json|jsonc)?\s*\r?\n([\s\S]*?)\r?\n`{2,4}\s*$", raw_json_block, re.IGNORECASE)
    if fence_m:
        raw_json_block = fence_m.group(1).strip()

    parsed_schema: Optional[Dict[str, Any]] = None
    parse_mode = "none"
    parse_error: Optional[str] = None
    ocr_repaired = False

    if raw_json_block:
        # 1. Strict JSON parse
        try:
            cand = json.loads(raw_json_block)
            if isinstance(cand, dict) and isinstance(cand.get("parts"), list):
                parsed_schema = cand
                parse_mode = "strict_json"
        except Exception as e1:
            parse_error = str(e1)

        # 2. OCR-repaired JSON parse
        if parsed_schema is None:
            repaired_txt = repair_ocr_json_text(raw_json_block)
            if repaired_txt:
                try:
                    cand2 = json.loads(repaired_txt)
                    if isinstance(cand2, dict) and isinstance(cand2.get("parts"), list):
                        parsed_schema = cand2
                        parse_mode = "ocr_repaired_json"
                        ocr_repaired = True
                        parse_error = None
                except Exception as e2:
                    parse_error = str(e2)
                    # 3. Resilient per-part JSON object extraction
                    rec_parts = _extract_balanced_objects_from_parts_array(repaired_txt)
                    if rec_parts:
                        proj_m = re.search(r'"projectName"\s*:\s*"([^"]+)"', repaired_txt)
                        tot_p_m = re.search(r'"totalParts"\s*:\s*(\d+)', repaired_txt)
                        tot_f_m = re.search(r'"totalProjectFiles"\s*:\s*(\d+)', repaired_txt)
                        parsed_schema = {
                            "schemaVersion": "1.0",
                            "projectName": proj_m.group(1) if proj_m else "",
                            "generatedBy": "Analyzer",
                            "generatedAt": "",
                            "totalParts": int(tot_p_m.group(1)) if tot_p_m else len(rec_parts),
                            "totalProjectFiles": int(tot_f_m.group(1)) if tot_f_m else 0,
                            "parts": rec_parts,
                        }
                        parse_mode = "partial_parts_recovery"
                        ocr_repaired = True

    if parsed_schema is None:
        return {
            "success": False,
            "found": False,
            "source": "bundle_map",
            "map_complete": False,
            "has_map_start": has_map_start,
            "has_map_end": has_map_end,
            "map_start_line": map_start_line,
            "map_end_line": map_end_line,
            "map_file_name": map_file_name,
            "tech_stack_folder": tech_stack_folder,
            "parse_mode": parse_mode,
            "ocr_repaired": ocr_repaired,
            "error": parse_error or "No CODESCAN_MAP JSON payload found",
            "schema": None,
            "parts": [],
            "total_parts": 0,
            "total_project_files": 0,
            "total_size_kb": 0.0,
            "total_size_bytes": 0,
            "total_lines": 0,
            "total_chars": 0,
            "bundle_totals": {},
        }

    raw_parts = [p for p in (parsed_schema.get("parts") or []) if isinstance(p, dict)]
    normalized_parts = [
        normalize_map_part_entry(
            rp,
            schema_meta=parsed_schema,
            fallback_index=idx,
            map_file_name=map_file_name,
            fallback_tech_stack=tech_stack_folder,
        )
        for idx, rp in enumerate(raw_parts, start=1)
    ]
    normalized_parts.sort(key=lambda p: int(p.get("part_number") or 0))

    total_parts = max(
        _safe_int(parsed_schema.get("totalParts", parsed_schema.get("total_parts")), 0),
        len(normalized_parts),
    )
    sum_files = sum(int(p.get("files_in_part") or 0) for p in normalized_parts)
    total_project_files = max(
        _safe_int(parsed_schema.get("totalProjectFiles", parsed_schema.get("total_project_files")), 0),
        sum_files,
    )
    total_size_bytes = max(
        _safe_int(parsed_schema.get("totalSizeBytes", parsed_schema.get("total_size_bytes")), 0),
        sum(int(p.get("part_size_bytes") or 0) for p in normalized_parts),
    )
    total_part_file_bytes = max(
        _safe_int(parsed_schema.get("totalPartFileBytes", parsed_schema.get("total_part_file_bytes")), 0),
        sum(int(p.get("part_file_bytes") or 0) for p in normalized_parts),
    )
    total_size_kb = round(total_size_bytes / 1024.0, 2) if total_size_bytes > 0 else 0.0
    total_lines = max(
        _safe_int(parsed_schema.get("totalLines", parsed_schema.get("total_lines")), 0),
        sum(int(p.get("declared_lines") or 0) for p in normalized_parts),
    )
    total_chars = max(
        _safe_int(parsed_schema.get("totalChars", parsed_schema.get("total_chars")), 0),
        sum(int(p.get("declared_chars") or 0) for p in normalized_parts),
    )

    verified_cnt = sum(1 for p in normalized_parts if p.get("header_verified"))
    project_name = str(parsed_schema.get("projectName") or parsed_schema.get("project_name") or "").strip()

    bundle_totals = {
        "is_multipart": total_parts > 1 or len(normalized_parts) > 1,
        "bundle_name": project_name,
        "map_file_name": map_file_name,
        "schema_version": str(parsed_schema.get("schemaVersion") or "1.0"),
        "source": "bundle_map",
        "total_parts": total_parts,
        "total_project_files": total_project_files,
        "export_total_files": _safe_int(parsed_schema.get("exportTotalFiles"), 0) or total_project_files,
        "sum_files_across_parts": sum_files,
        "total_bundle_size_kb": total_size_kb,
        "total_bundle_size_bytes": total_size_bytes,
        "total_part_file_bytes": total_part_file_bytes,
        "total_size_label": str(parsed_schema.get("totalSize") or _format_size_kb_label(total_size_bytes)),
        "total_bundle_lines": total_lines,
        "total_bundle_chars": total_chars,
        "verified_headers_count": verified_cnt,
        "all_parts_headers_read": bool(len(normalized_parts) >= total_parts and verified_cnt == len(normalized_parts) and len(normalized_parts) > 0),
        "parts": normalized_parts,
    }

    map_complete = bool(
        len(normalized_parts) > 0
        and (has_map_end or (total_parts > 0 and len(normalized_parts) >= total_parts))
        and parse_mode != "partial_parts_recovery"
    )

    resolved_stack_slug = str(parsed_schema.get("folderSlug") or tech_stack_folder or "").strip()
    return {
        "success": len(normalized_parts) > 0,
        "found": len(normalized_parts) > 0,
        "source": "bundle_map",
        "map_complete": map_complete,
        "has_map_start": has_map_start,
        "has_map_end": has_map_end,
        "map_start_line": map_start_line,
        "map_end_line": map_end_line,
        "map_file_name": map_file_name,
        "schema_version": str(parsed_schema.get("schemaVersion") or "1.0"),
        "project_name": project_name,
        "generated_by": str(parsed_schema.get("generatedBy") or "Analyzer"),
        "generated_at": str(parsed_schema.get("generatedAt") or ""),
        "stack_id": str(parsed_schema.get("stackId") or ""),
        "stack_name": str(parsed_schema.get("stackName") or ""),
        "stack_category": str(parsed_schema.get("stackCategory") or ""),
        "folder_slug": resolved_stack_slug,
        "tech_stack_folder": resolved_stack_slug,
        "parse_mode": parse_mode,
        "ocr_repaired": ocr_repaired,
        "error": parse_error,
        "schema": parsed_schema,
        "parts": normalized_parts,
        "total_parts": total_parts,
        "total_project_files": total_project_files,
        "total_size_kb": total_size_kb,
        "total_size_bytes": total_size_bytes,
        "total_lines": total_lines,
        "total_chars": total_chars,
        "bundle_totals": bundle_totals,
    }


def merge_parsed_bundle_maps(
    parsed_maps: List[Dict[str, Any]],
    bundle_name: str = "",
    bundle_id: str = "",
) -> Dict[str, Any]:
    """
    Merges one or more parsed `_map.md` results (e.g. a single flat `<project>_map.md`
    OR multiple per-tech-stack `_map.md` files such as `typescript-frontend` + `shared-config`)
    into ONE unified bundle manifest with sequential bundle-wide `part_number` (1..N)
    while preserving each part's `stack_part_number`, `stack_total_parts`, and `tech_stack_folder`.
    """
    valid_maps = [m for m in (parsed_maps or []) if isinstance(m, dict) and m.get("parts")]
    if not valid_maps:
        return {
            "success": False,
            "found": False,
            "parts": [],
            "total_parts": 0,
            "total_project_files": 0,
            "total_size_kb": 0.0,
            "total_size_bytes": 0,
            "total_lines": 0,
            "total_chars": 0,
            "bundle_totals": {},
            "map_file_name": "",
            "map_files": [],
            "map_files_scanned": [],
            "tech_stack_folders": [],
        }

    is_multi_map = len(valid_maps) > 1
    unified_parts: List[Dict[str, Any]] = []
    map_files_scanned: List[str] = []
    bundle_seq = 0

    for pm in valid_maps:
        m_fn = str(pm.get("map_file_name") or "").strip()
        if m_fn:
            map_files_scanned.append(m_fn)
        stack_slug = str(pm.get("folder_slug") or "").strip()
        pm_parts = sorted(list(pm.get("parts") or []), key=lambda p: int(p.get("part_number") or 0))
        stack_tot = max(int(pm.get("total_parts") or 0), len(pm_parts), 1)
        for pt in pm_parts:
            bundle_seq += 1
            item = dict(pt)
            local_pno = int(item.get("stack_part_number") or item.get("part_number") or 1)
            item["stack_part_number"] = local_pno
            item["stack_total_parts"] = stack_tot
            if stack_slug and not item.get("tech_stack_folder"):
                item["tech_stack_folder"] = stack_slug
            if is_multi_map:
                item["part_number"] = bundle_seq
            else:
                item["part_number"] = local_pno
            if bundle_name:
                item["base_prefix"] = bundle_name
            unified_parts.append(item)

    unified_parts.sort(key=lambda p: int(p.get("part_number") or 0))
    tot_parts = len(unified_parts)
    for pt in unified_parts:
        pt["total_parts"] = tot_parts
        pt["scope_label"] = f"MD {pt['part_number']} / {tot_parts}"
        if is_multi_map:
            pt["part_label"] = f"{pt['part_number']} of {tot_parts}"

    sum_files = sum(int(p.get("files_in_part") or 0) for p in unified_parts)
    max_proj_files = max([int(p.get("total_project_files") or 0) for p in unified_parts] or [0])
    resolved_proj_files = max(max_proj_files, sum_files)
    sum_size_bytes = sum(int(p.get("part_size_bytes") or 0) for p in unified_parts)
    sum_file_bytes = sum(int(p.get("part_file_bytes") or p.get("part_size_bytes") or 0) for p in unified_parts)
    sum_size_kb = round(sum_size_bytes / 1024.0, 2)
    sum_lines = sum(int(p.get("declared_lines") or 0) for p in unified_parts)
    sum_chars = sum(int(p.get("declared_chars") or 0) for p in unified_parts)
    verified_cnt = sum(1 for p in unified_parts if p.get("header_verified"))

    eff_bname = bundle_name or str(valid_maps[0].get("project_name") or "Bundle")
    bundle_totals = {
        "is_multipart": tot_parts > 1,
        "bundle_id": bundle_id,
        "bundle_name": eff_bname,
        "source": "bundle_map",
        "map_file_name": map_files_scanned[0] if map_files_scanned else "",
        "map_files_scanned": map_files_scanned,
        "total_parts": tot_parts,
        "total_project_files": resolved_proj_files,
        "sum_files_across_parts": sum_files,
        "total_bundle_size_kb": sum_size_kb,
        "total_bundle_size_bytes": sum_size_bytes,
        "total_part_file_bytes": sum_file_bytes,
        "total_bundle_lines": sum_lines,
        "total_bundle_chars": sum_chars,
        "verified_headers_count": verified_cnt,
        "all_parts_headers_read": bool(verified_cnt >= tot_parts and tot_parts > 0),
        "parts": unified_parts,
    }

    tech_stack_folders: List[str] = []
    for pt in unified_parts:
        st_f = str(pt.get("tech_stack_folder") or "").strip()
        if st_f and st_f not in tech_stack_folders:
            tech_stack_folders.append(st_f)

    return {
        "success": tot_parts > 0,
        "found": tot_parts > 0,
        "project_name": eff_bname,
        "map_file_name": map_files_scanned[0] if map_files_scanned else "",
        "map_files": map_files_scanned,
        "map_files_scanned": map_files_scanned,
        "tech_stack_folders": tech_stack_folders,
        "parts": unified_parts,
        "total_parts": tot_parts,
        "total_project_files": resolved_proj_files,
        "total_size_kb": sum_size_kb,
        "total_size_bytes": sum_size_bytes,
        "total_lines": sum_lines,
        "total_chars": sum_chars,
        "bundle_totals": bundle_totals,
        "map_complete": all(bool(m.get("map_complete")) for m in valid_maps),
    }
