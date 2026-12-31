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

from datetime import datetime
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

CODESCAN_MAP_START_RE = re.compile(
    r"^\s*(?:<[!=—\-–\s]{0,6})?\s*(?:C?[O0]?D?E?SCAN|C[O0]DESCAN)[_\-\s]*MAP[_\-\s]*START\b.*$",
    re.IGNORECASE,
)
CODESCAN_MAP_END_RE = re.compile(
    r"^\s*(?:<[!=—\-–\s]{0,6})?\s*(?:C?[O0]?D?E?SCAN|C[O0]DESCAN)[_\-\s]*MAP[_\-\s]*END\b.*$",
    re.IGNORECASE,
)

_RE_MAP_JSON_FENCE_OPEN = re.compile(
    r"^\s*(?:(?:`{2,4}|'{3,4}|\"{3,4})\s*(?:json|jsonc)?|(?:''|\"\")\s*(?:json|jsonc))\s*$",
    re.IGNORECASE,
)
_RE_MAP_JSON_FENCE_CLOSE = re.compile(r"^\s*(?:`{2,4}|'{3,4}|\"{3,4})\s*$")
_RE_STRAY_OFFLINE_LINE = re.compile(r"^\s*[•·\-–—*]?\s*offline\s*[.,;:]?\s*$", re.IGNORECASE)
_RE_LEADING_GUTTER_ON_JSON = re.compile(r"^\s*\d{1,6}\s+(?=[{\[\]\"'}`])")
_RE_OCR_NUMERIC_VAL = re.compile(
    r'(":\s*)([\-+]?[\doOlI|SsBgqZ]+(?:\.[\doOlI|SsBgqZ]+)?)(\s*(?:[,}\]\r\n]|$|\.(?=\s*$)|[,.:;\'"]{2,}(?=\s*$)))'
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
_OCR_DIGIT_FIX = str.maketrans({
    "o": "0",
    "O": "0",
    "l": "1",
    "I": "1",
    "|": "1",
    "S": "5",
    "s": "5",
    "B": "8",
    "g": "8",
    "q": "9",
    "Z": "2",
})
_SMART_PUNCT_FIX = str.maketrans({
    "\u201c": '"',
    "\u201d": '"',
    "\u2018": "'",
    "\u2019": "'",
    "\uff02": '"',
    "\uff07": "'",
    "\uff08": "(",
    "\uff09": ")",
    "\uff0e": ".",
    "\uff10": "0",
    "\uff11": "1",
    "\uff12": "2",
    "\uff13": "3",
    "\uff14": "4",
    "\uff15": "5",
    "\uff16": "6",
    "\uff17": "7",
    "\uff18": "8",
    "\uff19": "9",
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
    s = str(val).strip().translate(_SMART_PUNCT_FIX).replace(",", "")
    if re.fullmatch(r"[+-]?[\doOlI|SsBgqZ]+(?:\.[\doOlI|SsBgqZ]+)?", s):
        s = s.translate(_OCR_DIGIT_FIX)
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
    s = str(val).strip().translate(_SMART_PUNCT_FIX).replace(",", "")
    if re.fullmatch(r"[+-]?[\doOlI|SsBgqZ]+(?:\.[\doOlI|SsBgqZ]+)?", s):
        s = s.translate(_OCR_DIGIT_FIX)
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
        if ch == "\n":
            # Raw newlines cannot appear inside a JSON string; prevent an unclosed
            # literal on one OCR line from inverting `in_string` for the rest of the doc.
            in_string = False
            out.append(ch)
            i += 1
            continue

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
            if nxt == '"':
                eol = text.find("\n", i + 2)
                rest_of_line = text[i + 2 : eol] if eol >= 0 else text[i + 2 :]
                rest_stripped = rest_of_line.lstrip(" \t\r")
                rem_quotes = 0
                k = 0
                while k < len(rest_of_line):
                    if rest_of_line[k] == "\\":
                        k += 2
                        continue
                    if rest_of_line[k] == '"':
                        rem_quotes += 1
                    k += 1
                # A single trailing backslash immediately before the string's closing quote
                # (no closing quote remaining on this line, or even count followed by a JSON
                # delimiter) must be escaped as `\\"` and close the string cleanly!
                if rem_quotes == 0 or (
                    rem_quotes % 2 == 0
                    and (not rest_stripped or rest_stripped[0] in (",", "}", "]", ":"))
                ):
                    out.append("\\\\")
                    out.append('"')
                    in_string = False
                    i += 2
                    continue
                out.append("\\")
                out.append('"')
                i += 2
                continue
            if nxt in ("\\", "/"):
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


_RE_MISSING_COLON_KV_LINE = re.compile(
    r'^(\s*"(?:schemaVersion|projectName|generatedBy|generatedAt|totalParts|totalProjectFiles|'
    r'totalSize|totalSizeBytes|totalPartFileBytes|totalLines|totalChars|parts|fileName|part|'
    r'partIndex|filesInPart|partSize|partSizeBytes|partFileBytes|partTotalLines|partTotalChars|'
    r'directoryStructure|path|files|name|startLine|endLine|code_scan_index|#|lines|bytes|'
    r'folderSlug|techStack|techStackFolder)")\s+([\-+]?[\doOlI|SsBgqZ]+[,.:;]?|".*|[\[\{].*)$'
)
_RE_BARE_PATH_KV_LINE = re.compile(r'^(\s*)"path"\s*:\s*,?\s*$')
_RE_MISSING_OPEN_QUOTE_STRING_VAL = re.compile(
    r'^(\s*"[^"\r\n]+"\s*:\s*)([^"\[\{\s][^"\r\n]*)("\s*[,.:;]?)\s*$'
)
_RE_UNQUOTED_KNOWN_STRING_VAL = re.compile(
    r'^(\s*"(?:schemaVersion|projectName|generatedBy|generatedAt|totalSize|fileName|part|partSize|path|name)"\s*:\s*)([^"\[\{\s][^"\r\n]*?)\s*([,.:;]?)\s*$'
)
_RE_PROJ_NAME_KV_LINE = re.compile(r'^\s*"projectName"\s*:\s*"([^"]+)"')
_RE_DIR_STRUCT_START_LINE = re.compile(r'^\s*"(?:directoryStructure|directory_structure)"\s*:\s*\[')
_RE_PART_FILENAME_LINE = re.compile(r'^\s*"(?:fileName|file_name)"\s*:')
_RE_CSI_START_LINE = re.compile(r'^\s*"(?:code_scan_index|codeScanIndex)"\s*:\s*\{')
_RE_NAME_KV_LINE = re.compile(r'^\s*"name"\s*:\s*"([^"]+)"')
_RE_PATH_KV_LINE = re.compile(r'^\s*"path"\s*:\s*"([^"]*)"')
_RE_MID_STRING_QUOTE_SPLIT = re.compile(
    r'^(\s*"(?:path|name|fileName)"\s*:\s*")([^"]*?)"\s*[,.:;]\s+([^"]+)"\s*([,.:;]?)\s*$'
)
_RE_STRING_BAD_EOL_PUNCT = re.compile(r'^(\s*"[^"\r\n]+"\s*:\s*"(?:[^"\\]|\\.)*")[:.;]\s*$')
_RE_STRING_TRAILING_OCR_JUNK = re.compile(
    r'^(\s*"[^"\r\n]+"\s*:\s*"(?:[^"\\]|\\.)*")(\s*(?:[,.:;\'"\-?_~`|•·*]+|[,.:;]\s*["\',.:;\-?_~`|•·*cCsSoO0]{1,6})\s*)$'
)
_RE_NUM_BAD_EOL_PERIOD = re.compile(r'^(\s*"[^"\r\n]+"\s*:\s*-?\d+)(?:\.|[,.:;\'"]{2,})\s*$')
_RE_UNCLOSED_STRING_LINE = re.compile(r'^(\s*"(?:path|name|fileName|projectName|generatedBy|generatedAt|totalSize|part|partSize)"\s*:\s*"[^"\r\n]+)$')


def _fix_ocr_numeric_val_match(m: re.Match) -> str:
    val_tok = m.group(2)
    core = val_tok.lstrip("+-").replace(".", "")
    if not core:
        return m.group(0)
    if (
        any(c.isdigit() for c in core)
        or val_tok in ("l", "I", "O", "o", "|", "S", "s", "B", "g", "q", "Z")
        or (len(core) <= 4 and all(c in "oOlI|" for c in core))
    ):
        fixed = val_tok.translate(_OCR_DIGIT_FIX)
        return f"{m.group(1)}{fixed}{m.group(3)}"
    return m.group(0)


def repair_ocr_json_text(raw_json: str, *, default_project_name: str = "") -> str:
    r"""
    Repairs common OCR artifacts in pretty-printed JSON captured from Teams Markdown editor:
      - Smart quotes / fullwidth punctuation & digits
      - Stray leading gutter line numbers, non-JSON `Offline` lines, and OCR'd fence lines
      - Missing colons after canonical JSON keys (`"#" 111.` -> `"#": 111,`, `"#" 31,` -> `"#": 31,`)
      - Bare value-less `"path":` lines reconstructed deterministically from `projectName` / dir `"path"` / file `"name"`
      - Missing opening quote on string values (`"path": CommonUI/src/.../foo.tsx",`)
      - Mid-string premature `", ` splits on wrapped `"path"` values (`".../custom-", handlers/a.ts",`)
      - Misread trailing `":`, `";`, or `".` instead of `",` on string/numeric lines
      - Truncated unclosed string literals missing closing `",`
      - Unescaped Windows backslashes (including trailing `\` before closing `"`) inside string literals
      - OCR digit confusions (`l`, `I`, `O`, `|`, `S`, `s`, `B`, `g`, `q`, `Z`) inside numeric property values
      - Trailing commas, stray line-end semicolons, and missing commas between lines
    """
    if not raw_json:
        return ""
    cleaned_lines: List[str] = []
    cur_project_name = str(default_project_name or "").strip()
    cur_dir_path = ""
    cur_file_name = ""
    in_csi = False

    for raw_ln in raw_json.splitlines():
        ln = raw_ln.translate(_SMART_PUNCT_FIX)
        ln = _RE_LEADING_GUTTER_ON_JSON.sub("", ln)
        if (
            _RE_MAP_JSON_FENCE_OPEN.match(ln)
            or _RE_MAP_JSON_FENCE_CLOSE.match(ln)
            or _RE_STRAY_OFFLINE_LINE.match(ln)
        ):
            continue
        # Repair missing colon after canonical JSON key (`"#" 111.`, `"#" 31,`, etc.)
        m_nc = _RE_MISSING_COLON_KV_LINE.match(ln)
        if m_nc:
            ln = f"{m_nc.group(1)}: {m_nc.group(2)}"
        # Schema-aware reconstruction for bare value-less `"path":` lines (`"path":` / `"path":,`)
        m_bp = _RE_BARE_PATH_KV_LINE.match(ln)
        if m_bp:
            indent = m_bp.group(1)
            if in_csi:
                if cur_file_name:
                    rel_p = (
                        f"{cur_dir_path}/{cur_file_name}"
                        if (cur_dir_path and cur_dir_path not in (".", "Root"))
                        else cur_file_name
                    )
                else:
                    rel_p = cur_dir_path
                if rel_p and cur_project_name and not (
                    rel_p.lower().startswith(cur_project_name.lower() + "/")
                    or rel_p.lower() == cur_project_name.lower()
                ):
                    full_p = f"{cur_project_name}/{rel_p}"
                else:
                    full_p = rel_p
                full_p = re.sub(r"/+", "/", full_p) if full_p else ""
                ln = f'{indent}"path": {json.dumps(full_p)},'
            else:
                ln = f'{indent}"path": {json.dumps(cur_dir_path or ".")},'
        # Repair missing opening quote on string values (e.g. `"path": CommonUI/src/.../foo.tsx",`)
        m_moq = _RE_MISSING_OPEN_QUOTE_STRING_VAL.match(ln)
        if m_moq:
            ln = f'{m_moq.group(1)}"{m_moq.group(2)}{m_moq.group(3)}'
        else:
            m_uqs = _RE_UNQUOTED_KNOWN_STRING_VAL.match(ln)
            if m_uqs and m_uqs.group(2).strip().lower() not in ("null", "true", "false"):
                ln = f'{m_uqs.group(1)}"{m_uqs.group(2).strip()}"{m_uqs.group(3)}'
        # Repair mid-string premature `", ` split on wrapped path lines
        m_ms = _RE_MID_STRING_QUOTE_SPLIT.match(ln)
        if m_ms:
            ln = f'{m_ms.group(1)}{m_ms.group(2)}{m_ms.group(3)}",'
        # Repair trailing `":`, `";`, or `".` misread from `",` on string values
        m_ep = _RE_STRING_BAD_EOL_PUNCT.match(ln)
        if m_ep:
            ln = f"{m_ep.group(1)},"
        else:
            # Repair multi-char OCR trailing garbage after a valid JSON string value
            # (e.g. `"part": " of 1",.",` -> `"part": " of 1",`, `"name": "x.md".,` -> `"name": "x.md",`)
            m_tj = _RE_STRING_TRAILING_OCR_JUNK.match(ln)
            if m_tj and m_tj.group(2).strip() not in ("", ","):
                ln = f"{m_tj.group(1)},"
        # Repair OCR digit confusions BEFORE checking trailing `.` on numeric lines (`"#": 11l.` -> `"#": 111,`)
        ln = _RE_OCR_NUMERIC_VAL.sub(_fix_ocr_numeric_val_match, ln)
        # Repair trailing `.` or corrupted multi-punct instead of `,` on integer values (`"#": 111.`)
        m_np = _RE_NUM_BAD_EOL_PERIOD.match(ln)
        if m_np:
            ln = f"{m_np.group(1)},"
        # Repair unclosed truncated string literal missing closing `",`
        m_uc = _RE_UNCLOSED_STRING_LINE.match(ln)
        if m_uc:
            ln = f'{m_uc.group(1)}",'

        # Track schema context (`projectName`, `directoryStructure[].path`, `files[].name`, `code_scan_index`)
        s_trk = ln.strip()
        m_proj = _RE_PROJ_NAME_KV_LINE.match(ln)
        if m_proj:
            cur_project_name = m_proj.group(1).strip()
        elif _RE_PART_FILENAME_LINE.match(ln) or _RE_DIR_STRUCT_START_LINE.match(ln):
            in_csi = False
            cur_dir_path = ""
            cur_file_name = ""
        elif _RE_CSI_START_LINE.match(ln):
            in_csi = True
        elif s_trk in ("}", "},"):
            if in_csi:
                in_csi = False
            else:
                cur_file_name = ""
        elif s_trk == "{" and not in_csi:
            cur_file_name = ""
        elif not in_csi:
            m_nm = _RE_NAME_KV_LINE.match(ln)
            if m_nm:
                cur_file_name = m_nm.group(1).strip()
            else:
                m_dp = _RE_PATH_KV_LINE.match(ln)
                if m_dp:
                    cur_dir_path = m_dp.group(1).strip().strip("/")
        elif not cur_project_name:
            m_cp = _RE_PATH_KV_LINE.match(ln)
            if m_cp:
                cp_val = m_cp.group(1).strip().strip("/")
                expected_tail = (
                    f"/{cur_dir_path}/{cur_file_name}"
                    if (cur_dir_path and cur_dir_path not in (".", "Root") and cur_file_name)
                    else (f"/{cur_file_name}" if cur_file_name else "")
                )
                if expected_tail and cp_val.lower().endswith(expected_tail.lower()) and len(cp_val) > len(expected_tail):
                    cur_project_name = cp_val[: len(cp_val) - len(expected_tail)].strip("/")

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
    text = _RE_OCR_NUMERIC_VAL.sub(_fix_ocr_numeric_val_match, text)
    text = _RE_MISSING_COMMA_BETWEEN_PROPS.sub(r"\1,\n\2", text)
    text = _RE_MISSING_COMMA_BETWEEN_OBJS.sub(r"},\n\1", text)
    text = _RE_TRAILING_COMMA.sub(r"\1", text)
    return text


def _extract_top_level_map_header_fields(text: str) -> Dict[str, Any]:
    """
    Extracts top-level scalar header fields (`schemaVersion`, `projectName`, `generatedBy`,
    `generatedAt`, `totalParts`, `totalProjectFiles`, `totalSize`, `totalSizeBytes`,
    `totalPartFileBytes`, `totalLines`, `totalChars`) directly from `_map.md` JSON text
    even when a gapped legacy scan truncated `"parts": [...]`.
    """
    if not text:
        return {}
    # Restrict search to the header region before `"parts": [` when present so per-part fields don't collide
    parts_pos = text.find('"parts"')
    hdr_region = text[:parts_pos] if parts_pos > 0 else text[:1600]
    out: Dict[str, Any] = {}
    for key in ("schemaVersion", "projectName", "generatedBy", "generatedAt", "totalSize"):
        m = re.search(rf'"{key}"\s*:\s*"([^"]*)"', hdr_region)
        if m:
            out[key] = m.group(1).strip()
    for key in ("totalParts", "totalProjectFiles", "totalSizeBytes", "totalPartFileBytes", "totalLines", "totalChars"):
        m = re.search(rf'"{key}"\s*:\s*(-?\d+)', hdr_region)
        if m:
            try:
                out[key] = int(m.group(1))
            except Exception:
                pass
    return out


def _extract_balanced_objects_from_parts_array(text: str) -> List[Dict[str, Any]]:
    """
    Last-resort resilient extractor: if a single page in a huge `_map.md` had severe OCR
    corruption preventing whole-document `json.loads`, recover every intact part object
    inside `"parts": [ ... ]` individually so valid parts are not lost.
    """
    m_parts = re.search(r'"parts"\s*:\s*\[', text)
    if not m_parts:
        return []
    hdr_proj = str(_extract_top_level_map_header_fields(text).get("projectName") or "").strip()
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
            if ch == "\n":
                in_str = False
                escape = False
            elif escape:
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
            depth = max(0, depth - 1)
            if depth == 0 and obj_start >= 0:
                snippet = text[obj_start : i + 1]
                parsed_part: Any = None
                try:
                    parsed_part = json.loads(snippet)
                except Exception:
                    try:
                        repaired_snippet = repair_ocr_json_text(snippet, default_project_name=hdr_proj)
                        if repaired_snippet:
                            parsed_part = json.loads(repaired_snippet)
                    except Exception:
                        parsed_part = None
                if isinstance(parsed_part, dict) and (
                    parsed_part.get("fileName")
                    or parsed_part.get("file_name")
                    or parsed_part.get("partIndex")
                    or parsed_part.get("part_index")
                ):
                    recovered.append(parsed_part)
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
    Normalizes one `MarkdownMapPartEntry` from `_map.md` into Rehydrate's unified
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

    # Sort codescan_index by monotonic `start_line` (authoritative file order inside the part)
    # when line bounds are present, falling back to `#` and path. Also repair any OCR doubled
    # `#` index (e.g. `"#": 33` inside a 4-file part between file #2 and file #4 -> `#3`).
    all_have_start = bool(codescan_index) and all(int(e.get("start_line") or 0) > 0 for e in codescan_index)
    if all_have_start:
        codescan_index.sort(
            key=lambda e: (
                int(e["start_line"]),
                e["file_number"] if e["file_number"] > 0 else 999999,
                e["path"],
            )
        )
    else:
        codescan_index.sort(
            key=lambda e: (
                e["file_number"] if e["file_number"] > 0 else 999999,
                e["start_line"] if e["start_line"] > 0 else 999999,
                e["path"],
            )
        )
    n_idx = len(codescan_index)
    for seq_idx, entry in enumerate(codescan_index, start=1):
        cur_fn = int(entry.get("file_number") or 0)
        if cur_fn <= 0 or (all_have_start and cur_fn > max(n_idx, _safe_int(rp.get("filesInPart", rp.get("files_in_part")), 0))):
            entry["file_number"] = seq_idx
            for fr_item in file_ranges:
                if fr_item.get("path") == entry.get("path") and int(fr_item.get("start_line") or 0) == int(entry.get("start_line") or 0):
                    fr_item["file_number"] = seq_idx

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

    default_single_stem = (
        re.sub(r"[_\-\s]+map(?:\.(?:md|markdown))?$", "", Path(map_file_name).name, flags=re.IGNORECASE).strip(" _-.")
        if map_file_name
        else ""
    ) or base_prefix or "Bundle"
    resolved_file_name = file_name or (
        f"{default_single_stem}.md" if total_parts <= 1 else f"{base_prefix or 'Bundle'}_part{part_index}.md"
    )

    clean_part_label = part_str if _RE_PART_RATIO.search(part_str or "") else f"{part_index} of {total_parts}"
    normalized: Dict[str, Any] = {
        "part_number": part_index,
        "stack_part_number": part_index,
        "stack_total_parts": total_parts,
        "total_parts": total_parts,
        "part_label": clean_part_label,
        "scope_label": f"MD {part_index} / {total_parts}",
        "file_name": resolved_file_name,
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


def _coerce_single_file_map_schema(
    cand: Any,
    map_file_name: str = "",
) -> Optional[Dict[str, Any]]:
    """
    Accepts BOTH multi-part `parts: [...]` schemas AND single-markdown ("no parts")
    `_map.md` JSON payloads where:
      - `parts` is a 1-element list (optionally omitting `partIndex` / `part` / `totalParts`), OR
      - `parts` is omitted / empty, and `directoryStructure`, `files`, or `code_scan_index`
        lives directly at the top level of the JSON object!
    Normalizes any single-file ("no parts") object into a canonical 1-part schema so all
    downstream validators, sidebar hydrators, and audit checks work identically.
    """
    if not isinstance(cand, dict):
        return None

    map_stem = (
        re.sub(r"[_\-\s]+map(?:\.(?:md|markdown))?$", "", Path(map_file_name).name, flags=re.IGNORECASE).strip(" _-.")
        if map_file_name
        else ""
    )

    def _derive_single_filename(obj: Dict[str, Any]) -> str:
        for k in ("fileName", "file_name", "outputFile", "output_file", "markdownFile", "markdown_file", "sourceFile", "source_file"):
            v = str(obj.get(k) or "").strip()
            if v:
                return v if v.lower().endswith((".md", ".markdown")) else f"{v}.md"
        stem = map_stem or str(obj.get("projectName") or obj.get("project_name") or "").strip() or "document"
        return stem if stem.lower().endswith((".md", ".markdown")) else f"{stem}.md"

    def _group_flat_files_to_dir_struct(raw_files_list: List[Any]) -> List[Dict[str, Any]]:
        grouped: Dict[str, List[Dict[str, Any]]] = {}
        for idx_f, entry in enumerate(raw_files_list, start=1):
            if not isinstance(entry, dict):
                continue
            csi_raw = entry.get("code_scan_index") or entry.get("codeScanIndex")
            csi = dict(csi_raw) if isinstance(csi_raw, dict) else {}
            raw_path = str(csi.get("path") or entry.get("path") or entry.get("filePath") or entry.get("name") or "").strip()
            norm_p = _normalize_vfs_path_local(raw_path)
            short_nm = str(entry.get("name") or (Path(norm_p).name if norm_p else raw_path)).strip()
            if not short_nm and not norm_p:
                continue
            dir_p = str(entry.get("dirPath") or entry.get("dir_path") or "").strip()
            if not dir_p:
                parent_s = str(Path(norm_p).parent).replace("\\", "/") if "/" in norm_p else "Root"
                dir_p = "Root" if parent_s in ("", ".") else parent_s
            sl = _safe_int(entry.get("startLine", entry.get("start_line")), 0)
            el = _safe_int(entry.get("endLine", entry.get("end_line")), 0)
            fnum = _safe_int(csi.get("#", entry.get("#", entry.get("index", entry.get("file_number")))), idx_f)
            flines = _safe_int(csi.get("lines", entry.get("lines")), 0)
            fbytes = _safe_int(csi.get("bytes", csi.get("size", entry.get("bytes", entry.get("size")))), 0)
            grouped.setdefault(dir_p, []).append({
                "name": short_nm,
                "startLine": sl,
                "endLine": el,
                "code_scan_index": {
                    "#": fnum,
                    "path": raw_path or norm_p,
                    "lines": flines,
                    "bytes": fbytes,
                },
            })
        return [{"path": dp, "files": fl} for dp, fl in grouped.items()]

    raw_parts = cand.get("parts")
    if isinstance(raw_parts, list) and len(raw_parts) > 0:
        out = dict(cand)
        tot_p = max(_safe_int(out.get("totalParts", out.get("total_parts")), 0), len(raw_parts))
        fixed_parts: List[Dict[str, Any]] = []
        for idx_p, pt in enumerate(raw_parts, start=1):
            if not isinstance(pt, dict):
                continue
            pt_cp = dict(pt)
            if not pt_cp.get("fileName") and not pt_cp.get("file_name") and tot_p == 1:
                pt_cp["fileName"] = _derive_single_filename(out)
            if _safe_int(pt_cp.get("partIndex", pt_cp.get("part_index")), 0) <= 0:
                pt_cp["partIndex"] = idx_p
            if _safe_int(pt_cp.get("totalParts", pt_cp.get("total_parts")), 0) <= 0:
                pt_cp["totalParts"] = tot_p
            if not pt_cp.get("part"):
                pt_cp["part"] = f"{pt_cp['partIndex']} of {pt_cp['totalParts']}"
            if pt_cp.get("directoryStructure") is None and pt_cp.get("directory_structure") is None:
                flat_src = pt_cp.get("files") or pt_cp.get("code_scan_index") or pt_cp.get("codescan_index")
                if isinstance(flat_src, list) and flat_src:
                    pt_cp["directoryStructure"] = _group_flat_files_to_dir_struct(flat_src)
            fixed_parts.append(pt_cp)
        if fixed_parts:
            out["totalParts"] = max(tot_p, len(fixed_parts))
            out["parts"] = fixed_parts
            return out
        return None

    # Flat single-markdown ("no parts") JSON schema: no `parts` array (or empty `parts`),
    # with `directoryStructure` / `files` / `code_scan_index` directly at top level.
    raw_dirs = cand.get("directoryStructure")
    if raw_dirs is None:
        raw_dirs = cand.get("directory_structure")
    dir_struct_list: List[Dict[str, Any]] = [d for d in (raw_dirs or []) if isinstance(d, dict)] if isinstance(raw_dirs, list) else []

    if not dir_struct_list:
        for flat_key in ("files", "code_scan_index", "codescan_index", "codeScanIndex"):
            flat_val = cand.get(flat_key)
            if isinstance(flat_val, list) and flat_val:
                dir_struct_list = _group_flat_files_to_dir_struct(flat_val)
                break

    has_single_file_signals = bool(
        dir_struct_list
        or cand.get("fileName")
        or cand.get("file_name")
        or cand.get("outputFile")
        or cand.get("markdownFile")
        or (cand.get("projectName") and any(cand.get(k) for k in ("totalProjectFiles", "totalLines", "totalSizeBytes", "filesInPart")))
    )
    if not has_single_file_signals:
        return None

    single_fn = _derive_single_filename(cand)
    flattened_files_cnt = sum(len(d.get("files") or []) for d in dir_struct_list)
    files_cnt = _safe_int(
        cand.get("filesInPart", cand.get("totalProjectFiles", cand.get("totalFiles", cand.get("files_in_part")))),
        0,
    ) or flattened_files_cnt
    size_bytes = _safe_int(
        cand.get("partSizeBytes", cand.get("totalSizeBytes", cand.get("sizeBytes", cand.get("total_size_bytes")))),
        0,
    )
    file_bytes = _safe_int(
        cand.get("partFileBytes", cand.get("totalPartFileBytes", cand.get("fileBytes"))),
        0,
    ) or size_bytes
    size_label = str(cand.get("partSize") or cand.get("totalSize") or (_format_size_kb_label(size_bytes) if size_bytes > 0 else "")).strip()
    tot_lines = _safe_int(cand.get("partTotalLines", cand.get("totalLines", cand.get("total_lines"))), 0)
    tot_chars = _safe_int(cand.get("partTotalChars", cand.get("totalChars", cand.get("total_chars"))), 0)
    proj_name = str(cand.get("projectName") or cand.get("project_name") or map_stem or re.sub(r"\.(?:md|markdown)$", "", single_fn, flags=re.IGNORECASE)).strip()

    single_part_obj: Dict[str, Any] = {
        "fileName": single_fn,
        "part": "1 of 1",
        "partIndex": 1,
        "totalParts": 1,
        "filesInPart": files_cnt,
        "totalProjectFiles": files_cnt,
        "partSize": size_label,
        "partSizeBytes": size_bytes,
        "partFileBytes": file_bytes,
        "partTotalLines": tot_lines,
        "partTotalChars": tot_chars,
        "directoryStructure": dir_struct_list,
    }
    return {
        **cand,
        "schemaVersion": str(cand.get("schemaVersion") or "1.0"),
        "projectName": proj_name,
        "generatedBy": str(cand.get("generatedBy") or "Analyzer"),
        "generatedAt": str(cand.get("generatedAt") or ""),
        "totalParts": 1,
        "totalProjectFiles": files_cnt,
        "totalSize": size_label,
        "totalSizeBytes": size_bytes,
        "totalPartFileBytes": file_bytes,
        "totalLines": tot_lines,
        "totalChars": tot_chars,
        "parts": [single_part_obj],
    }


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
    # Strip optional ```json ... ``` (or OCR'd '''json / """json) wrapper
    fence_m = re.match(
        r"^(?:`{2,4}|'{2,4}|\"{2,4})(?:json|jsonc)?\s*\r?\n([\s\S]*?)\r?\n(?:`{2,4}|'{3,4}|\"{3,4})\s*$",
        raw_json_block,
        re.IGNORECASE,
    )
    if fence_m:
        raw_json_block = fence_m.group(1).strip()

    parsed_schema: Optional[Dict[str, Any]] = None
    parse_mode = "none"
    parse_error: Optional[str] = None
    ocr_repaired = False

    if raw_json_block:
        # 1. Strict JSON parse (supports both multi-part `parts: [...]` and flat single-file "no parts" schemas)
        try:
            cand = json.loads(raw_json_block)
            coerced = _coerce_single_file_map_schema(cand, map_file_name=map_file_name)
            if coerced is not None:
                parsed_schema = coerced
                parse_mode = "strict_json"
        except Exception as e1:
            parse_error = str(e1)

        # 2. OCR-repaired JSON parse
        if parsed_schema is None:
            repaired_txt = repair_ocr_json_text(raw_json_block)
            if repaired_txt:
                try:
                    cand2 = json.loads(repaired_txt)
                    coerced2 = _coerce_single_file_map_schema(cand2, map_file_name=map_file_name)
                    if coerced2 is not None:
                        parsed_schema = coerced2
                        parse_mode = "ocr_repaired_json"
                        ocr_repaired = True
                        parse_error = None
                except Exception as e2:
                    parse_error = str(e2)
                    # 3. Resilient per-part JSON object extraction
                    rec_parts = _extract_balanced_objects_from_parts_array(repaired_txt)
                    hdr_fields = _extract_top_level_map_header_fields(repaired_txt)
                    if rec_parts:
                        parsed_schema = {
                            "schemaVersion": hdr_fields.get("schemaVersion", "1.0"),
                            "projectName": hdr_fields.get("projectName", ""),
                            "generatedBy": hdr_fields.get("generatedBy", "Analyzer"),
                            "generatedAt": hdr_fields.get("generatedAt", ""),
                            "totalParts": int(hdr_fields.get("totalParts") or len(rec_parts)),
                            "totalProjectFiles": int(hdr_fields.get("totalProjectFiles") or 0),
                            "totalSize": hdr_fields.get("totalSize", ""),
                            "totalSizeBytes": int(hdr_fields.get("totalSizeBytes") or 0),
                            "totalPartFileBytes": int(hdr_fields.get("totalPartFileBytes") or 0),
                            "totalLines": int(hdr_fields.get("totalLines") or 0),
                            "totalChars": int(hdr_fields.get("totalChars") or 0),
                            "parts": rec_parts,
                        }
                        parse_mode = "partial_parts_recovery"
                        ocr_repaired = True

    if parsed_schema is None:
        partial_hdr = _extract_top_level_map_header_fields(repair_ocr_json_text(raw_json_block) or raw_json_block)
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
            "partial_header": partial_hdr,
            "project_name": str(partial_hdr.get("projectName") or ""),
            "generated_by": str(partial_hdr.get("generatedBy") or ""),
            "generated_at": str(partial_hdr.get("generatedAt") or ""),
            "parts": [],
            "total_parts": int(partial_hdr.get("totalParts") or 0),
            "total_project_files": int(partial_hdr.get("totalProjectFiles") or 0),
            "total_size_kb": round(int(partial_hdr.get("totalSizeBytes") or 0) / 1024.0, 2) if partial_hdr.get("totalSizeBytes") else 0.0,
            "total_size_bytes": int(partial_hdr.get("totalSizeBytes") or 0),
            "total_lines": int(partial_hdr.get("totalLines") or 0),
            "total_chars": int(partial_hdr.get("totalChars") or 0),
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

    # Preserve declared root schema totals across all parsed maps so partial recovery
    # never overwrites declared totals (e.g. 9 -> 7 parts or 150,255 -> truncated lines)!
    declared_total_parts = 0
    declared_proj_files = 0
    declared_size_bytes = 0
    declared_file_bytes = 0
    declared_lines = 0
    declared_chars = 0
    for pm in valid_maps:
        pm_schema = pm.get("schema") or pm.get("raw_schema")
        if not isinstance(pm_schema, dict):
            pm_schema = {}
        pm_parts_len = len(pm.get("parts") or [])
        declared_total_parts += max(
            _safe_int(pm.get("total_parts"), 0),
            _safe_int(pm_schema.get("totalParts", pm_schema.get("total_parts")), 0),
            pm_parts_len,
        )
        declared_proj_files = max(
            declared_proj_files,
            _safe_int(pm.get("total_project_files"), 0),
            _safe_int(pm_schema.get("totalProjectFiles", pm_schema.get("total_project_files")), 0),
        )
        declared_size_bytes += max(
            _safe_int(pm.get("total_size_bytes"), 0),
            _safe_int(pm_schema.get("totalSizeBytes", pm_schema.get("total_size_bytes")), 0),
        )
        declared_file_bytes += max(
            _safe_int(pm.get("total_part_file_bytes"), 0),
            _safe_int(pm_schema.get("totalPartFileBytes", pm_schema.get("total_part_file_bytes")), 0),
        )
        declared_lines += max(
            _safe_int(pm.get("total_lines"), 0),
            _safe_int(pm_schema.get("totalLines", pm_schema.get("total_lines")), 0),
        )
        declared_chars += max(
            _safe_int(pm.get("total_chars"), 0),
            _safe_int(pm_schema.get("totalChars", pm_schema.get("total_chars")), 0),
        )

    tot_parts = max(declared_total_parts, len(unified_parts))
    for pt in unified_parts:
        pt["total_parts"] = tot_parts
        pt["scope_label"] = f"MD {pt['part_number']} / {tot_parts}"
        if is_multi_map:
            pt["part_label"] = f"{pt['part_number']} of {tot_parts}"

    sum_files = sum(int(p.get("files_in_part") or 0) for p in unified_parts)
    max_proj_files = max([int(p.get("total_project_files") or 0) for p in unified_parts] or [0])
    resolved_proj_files = max(declared_proj_files, max_proj_files, sum_files)
    sum_size_bytes = sum(int(p.get("part_size_bytes") or 0) for p in unified_parts)
    sum_file_bytes = sum(int(p.get("part_file_bytes") or p.get("part_size_bytes") or 0) for p in unified_parts)
    resolved_size_bytes = max(declared_size_bytes, sum_size_bytes)
    resolved_file_bytes = max(declared_file_bytes, sum_file_bytes, resolved_size_bytes)
    resolved_size_kb = round(resolved_size_bytes / 1024.0, 2)
    sum_lines = sum(int(p.get("declared_lines") or 0) for p in unified_parts)
    resolved_lines = max(declared_lines, sum_lines)
    sum_chars = sum(int(p.get("declared_chars") or 0) for p in unified_parts)
    resolved_chars = max(declared_chars, sum_chars)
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
        "total_bundle_size_kb": resolved_size_kb,
        "total_bundle_size_bytes": resolved_size_bytes,
        "total_part_file_bytes": resolved_file_bytes,
        "total_bundle_lines": resolved_lines,
        "total_bundle_chars": resolved_chars,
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
        "total_size_kb": resolved_size_kb,
        "total_size_bytes": resolved_size_bytes,
        "total_lines": resolved_lines,
        "total_chars": resolved_chars,
        "bundle_totals": bundle_totals,
        "map_complete": all(bool(m.get("map_complete")) for m in valid_maps) and len(unified_parts) >= tot_parts,
    }


def _format_size_human_label(size_bytes: int) -> str:
    if size_bytes <= 0:
        return "0 B"
    if size_bytes >= 1024 * 1024:
        return f"{size_bytes / (1024.0 * 1024.0):.2f} MB"
    if size_bytes >= 1024:
        return f"{size_bytes / 1024.0:.1f} KB"
    return f"{size_bytes} B"


def build_recreated_map_json(
    project_name: str,
    parts: List[Dict[str, Any]],
    *,
    schema_version: str = "1.0",
    generated_by: str = "Analyzer",
    generated_at: str = "",
    raw_schema: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Produces the canonical Analyzer `map.json` object (`schemaVersion`, `projectName`,
    `totalParts`, `totalProjectFiles`, `totalSize`, `totalSizeBytes`, `totalLines`,
    `totalChars`, `parts: [...]`) either from an intact `raw_schema` or rebuilt cleanly
    from normalized part entries hydrated from `_map.md`.
    """
    if isinstance(raw_schema, dict) and isinstance(raw_schema.get("parts"), list):
        if raw_schema["parts"] or any(
            raw_schema.get(k) for k in ("totalProjectFiles", "totalLines", "totalChars", "generatedAt")
        ):
            return raw_schema

    norm_parts = [p for p in (parts or []) if isinstance(p, dict)]
    schema_parts: List[Dict[str, Any]] = []
    tot_parts = max(len(norm_parts), max((_safe_int(p.get("total_parts"), 0) for p in norm_parts), default=0), 1)

    total_files_sum = 0
    total_size_bytes = 0
    total_part_file_bytes = 0
    total_lines = 0
    total_chars = 0

    for idx, pt in enumerate(norm_parts, start=1):
        pno = _safe_int(pt.get("part_number"), idx)
        ds_obj = pt.get("directory_structure") if isinstance(pt.get("directory_structure"), dict) else {}
        ds_dirs = [d for d in (ds_obj.get("directories") or []) if isinstance(d, dict)]

        if not ds_dirs:
            # Rebuild grouped directoryStructure from codescan_index / file_ranges
            grouped: Dict[str, List[Dict[str, Any]]] = {}
            src_entries = list(pt.get("codescan_index") or ds_obj.get("file_ranges") or [])
            for f_i, entry in enumerate(src_entries, start=1):
                if not isinstance(entry, dict):
                    continue
                raw_p = str(entry.get("path") or entry.get("normalized_path") or entry.get("short_name") or "").strip()
                norm_p = _normalize_vfs_path_local(raw_p)
                short_nm = str(entry.get("short_name") or (Path(norm_p).name if norm_p else raw_p))
                dir_p = str(entry.get("dir_path") or "").strip()
                if not dir_p:
                    parent_str = str(Path(norm_p).parent).replace("\\", "/") if "/" in norm_p else "Root"
                    dir_p = "Root" if parent_str in ("", ".") else parent_str
                grouped.setdefault(dir_p, []).append({
                    "name": short_nm,
                    "startLine": _safe_int(entry.get("start_line"), 0),
                    "endLine": _safe_int(entry.get("end_line"), 0),
                    "code_scan_index": {
                        "#": _safe_int(entry.get("file_number"), f_i),
                        "path": raw_p or norm_p,
                        "lines": _safe_int(entry.get("lines"), 0),
                        "bytes": _safe_int(entry.get("size", entry.get("bytes")), 0),
                    },
                })
            ds_dirs = [{"path": dp, "files": flist} for dp, flist in grouped.items()]

        files_in_part = _safe_int(pt.get("files_in_part"), 0) or sum(len(d.get("files") or []) for d in ds_dirs)
        p_size_bytes = _safe_int(pt.get("part_size_bytes"), 0) or int(round(_safe_float(pt.get("part_size_kb"), 0.0) * 1024.0))
        p_file_bytes = _safe_int(pt.get("part_file_bytes"), 0) or p_size_bytes
        p_lines = _safe_int(pt.get("declared_lines"), 0)
        p_chars = _safe_int(pt.get("declared_chars"), 0)

        total_files_sum += files_in_part
        total_size_bytes += p_size_bytes
        total_part_file_bytes += p_file_bytes
        total_lines += p_lines
        total_chars += p_chars

        schema_parts.append({
            "fileName": str(pt.get("file_name") or pt.get("part_file_name") or f"{project_name}_part{pno}.md"),
            "part": f"{pno} of {tot_parts}",
            "partIndex": pno,
            "totalParts": tot_parts,
            "filesInPart": files_in_part,
            "totalProjectFiles": _safe_int(pt.get("total_project_files"), 0) or total_files_sum,
            "partSize": str(pt.get("part_size_label") or _format_size_kb_label(p_size_bytes)),
            "partSizeBytes": p_size_bytes,
            "partFileBytes": p_file_bytes,
            "partTotalLines": p_lines,
            "partTotalChars": p_chars,
            "directoryStructure": ds_dirs,
        })

    resolved_total_files = max(
        total_files_sum,
        max((_safe_int(p.get("total_project_files"), 0) for p in norm_parts), default=0),
    )
    for sp in schema_parts:
        if resolved_total_files > 0:
            sp["totalProjectFiles"] = resolved_total_files

    return {
        "schemaVersion": schema_version or "1.0",
        "projectName": project_name or "Bundle",
        "generatedBy": generated_by or "Analyzer",
        "generatedAt": generated_at or "",
        "totalParts": tot_parts,
        "totalProjectFiles": resolved_total_files,
        "totalSize": _format_size_human_label(total_size_bytes),
        "totalSizeBytes": total_size_bytes,
        "totalPartFileBytes": total_part_file_bytes,
        "totalLines": total_lines,
        "totalChars": total_chars,
        "parts": schema_parts,
    }


def render_stitched_map_markdown(
    recreated_map_json: Dict[str, Any],
    project_name: str = "",
) -> str:
    """Renders a canonical stitched `_map.md` document from a `map.json` schema object."""
    pname = project_name or str(recreated_map_json.get("projectName") or "Bundle")
    gen_by = str(recreated_map_json.get("generatedBy") or "Analyzer")
    gen_at = str(recreated_map_json.get("generatedAt") or "")
    tot_parts = _safe_int(recreated_map_json.get("totalParts"), len(recreated_map_json.get("parts") or []))
    tot_files = _safe_int(recreated_map_json.get("totalProjectFiles"), 0)
    json_str = json.dumps(recreated_map_json, indent=2)
    return (
        f"# {pname} (Bundle Map)\n\n"
        f"> **Generated by {gen_by}**{f' | {gen_at}' if gen_at else ''}\n"
        f"> Total Parts: **{tot_parts}** | Total Project Files: **{tot_files}**\n\n"
        f"<!-- CODESCAN_MAP_START -->\n"
        f"```json\n"
        f"{json_str}\n"
        f"```\n"
        f"<!-- CODESCAN_MAP_END -->\n"
    )


def get_bundle_maps_dir() -> Path:
    """Resolves the active `bundle_maps` storage directory alongside the active SQLite DB."""
    import db
    from services import state
    db_path_cfg = getattr(db, "DB_PATH", None)
    if db_path_cfg:
        return Path(db_path_cfg).parent / "bundle_maps"
    frames_dir_cfg = getattr(state, "FRAMES_DIR", None)
    if frames_dir_cfg:
        return Path(frames_dir_cfg).parent / "data" / "bundle_maps"
    return Path(__file__).resolve().parents[1] / "storage" / "data" / "bundle_maps"


def _normalize_slug_token(raw: str) -> str:
    s = str(raw or "").strip().lower()
    s = re.sub(r"^bundle_", "", s)
    s = re.sub(r"(?:_map[._]md|_map\.json|_part\d+[._]md|[._]md|\.json)$", "", s, flags=re.IGNORECASE)
    return re.sub(r"[^a-z0-9]+", "", s)


def _slugs_match(a: str, b: str) -> bool:
    na = _normalize_slug_token(a)
    nb = _normalize_slug_token(b)
    if not na or not nb:
        return False
    if na == nb:
        return True
    if len(na) >= 5 and len(nb) >= 5 and (na in nb or nb in na):
        return True
    return False


def discover_map_frames_on_disk(
    bundle_id: str = "",
    bundle_name: str = "",
    map_file_name: str = "",
) -> List[Dict[str, Any]]:
    """
    Scans `FRAMES_DIR` for captured `p0_map_<slug>_pg<N>.png` screenshots matching a bundle/map
    and returns them ordered naturally by page index (`1..N`).
    """
    import config
    import db
    from services import state

    candidate_slugs = [
        s for s in (map_file_name, bundle_name, bundle_id)
        if str(s or "").strip()
    ]
    if not candidate_slugs:
        return []

    search_dirs: List[Path] = []
    primary_frames_dir = getattr(state, "FRAMES_DIR", None) or getattr(config, "FRAMES_DIR", None)
    if primary_frames_dir:
        try:
            p_fd = Path(primary_frames_dir)
            if p_fd.exists():
                search_dirs.append(p_fd)
        except Exception:
            pass

    pg_re = re.compile(r"^(p0_map_(.+)_pg(\d+))\.png$", re.IGNORECASE)
    matched: List[Dict[str, Any]] = []
    seen_ids = set()

    for fdir in search_dirs:
        try:
            for ent in fdir.iterdir():
                if not ent.is_file():
                    continue
                m = pg_re.match(ent.name)
                if not m:
                    continue
                frame_id = m.group(1)
                if frame_id in seen_ids:
                    continue
                slug_part = m.group(2)
                pg_num = int(m.group(3))
                if any(_slugs_match(slug_part, cand) for cand in candidate_slugs):
                    seen_ids.add(frame_id)
                    try:
                        st = ent.stat()
                        f_sz = int(st.st_size)
                        mtime_iso = datetime.fromtimestamp(st.st_mtime).isoformat()
                        v_tok = f"{int(st.st_mtime * 1000)}_{f_sz}"
                    except Exception:
                        f_sz = 0
                        mtime_iso = ""
                        v_tok = ""
                    v_amp = f"&v={v_tok}" if v_tok else ""
                    matched.append({
                        "page_index": pg_num,
                        "frame_id": frame_id,
                        "filename": ent.name,
                        "file_path": str(ent),
                        "file_size": f_sz,
                        "image_url": f"/api/frames/{frame_id}/image",
                        "thumbnail_url": f"/api/frames/{frame_id}/thumbnail?w=320&h=256&q=80&fmt=webp{v_amp}",
                        "top_line": 0,
                        "bottom_line": 0,
                        "lines_count": 0,
                        "has_codescan_map_start": pg_num == 1,
                        "has_codescan_map_end": False,
                        "captured_at": mtime_iso,
                        "exists": True,
                    })
        except Exception:
            continue

    matched.sort(key=lambda x: (int(x.get("page_index") or 0), str(x.get("frame_id") or "")))
    if matched:
        matched[-1]["has_codescan_map_end"] = True
    return matched


def _load_matching_snapshot_json(
    bundle_id: str,
    bundle_name: str = "",
    map_file_name: str = "",
) -> Tuple[Optional[Dict[str, Any]], str]:
    maps_dir = get_bundle_maps_dir()
    if not maps_dir.exists():
        return None, ""

    def _snap_quality_key(data: Dict[str, Any], is_exact: bool) -> Tuple[int, int, int, int, int]:
        parts_list = data.get("parts") or []
        audit_obj = data.get("audit") if isinstance(data.get("audit"), dict) else {}
        audit_passed = 1 if audit_obj.get("passed") else 0
        tot_files = int(data.get("total_project_files") or (data.get("totals") or {}).get("total_project_files") or 0)
        return (
            1 if (len(parts_list) > 0 or tot_files > 0) else 0,
            audit_passed,
            tot_files,
            len(parts_list),
            1 if is_exact else 0,
        )

    best_data: Optional[Dict[str, Any]] = None
    best_path = ""
    best_rank: Tuple[int, int, int, int, int] = (-1, -1, -1, -1, -1)

    safe_bid = re.sub(r"[^a-zA-Z0-9_.-]+", "_", str(bundle_id or "")).strip("_")
    exact_path: Optional[Path] = None
    if safe_bid:
        exact = maps_dir / f"{safe_bid}_map.json"
        if exact.exists() and exact.is_file():
            exact_path = exact
            try:
                exact_data = json.loads(exact.read_text(encoding="utf-8"))
                if isinstance(exact_data, dict):
                    rk = _snap_quality_key(exact_data, True)
                    if rk[0] == 1 and rk[1] == 1:
                        return exact_data, str(exact)
                    best_data, best_path, best_rank = exact_data, str(exact), rk
            except Exception:
                pass

    candidates = [s for s in (bundle_id, bundle_name, map_file_name) if str(s or "").strip()]
    for fp in sorted(maps_dir.glob("*_map.json")):
        if exact_path is not None and fp == exact_path:
            continue
        try:
            data = json.loads(fp.read_text(encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(data, dict):
            continue
        snap_tokens = [
            str(data.get("bundle_id") or ""),
            str(data.get("bundle_name") or ""),
            str(data.get("map_file_name") or ""),
            fp.stem,
        ]
        if any(_slugs_match(c, st) for c in candidates for st in snap_tokens if st):
            rk = _snap_quality_key(data, False)
            if rk > best_rank:
                best_data, best_path, best_rank = data, str(fp), rk
    if best_data is not None:
        return best_data, best_path
    return None, ""


_INCOMPLETE_MAP_PARSE_MODES = frozenset({
    "none",
    "capturing_live",
    "captured_pending_ocr",
    "blocked_by_gaps",
    "partial_capture_error",
    "partial_live_capture",
    "partial_parts_recovery",
    "frames_only",
})
_INCOMPLETE_MAP_OCR_SOURCES = frozenset({
    "pending_ocr",
    "unscanned_captures",
    "blocked_by_gaps",
})
_VALID_PARSED_MAP_MODES = frozenset({
    "strict_json",
    "json_strict",
    "ocr_repaired_json",
    "schema_direct",
    "lenient_json",
    "reocr_json",
    "json_repaired",
})


def is_bundle_map_snapshot_successfully_parsed(
    snap_data: Any,
    *,
    expected_map_file_name: str = "",
    tech_stack_folder: str = "",
) -> bool:
    """
    Returns True ONLY when a persisted `<bundle_id>_map.json` snapshot represents a
    complete, successfully parsed `_map.json` (0 capture gaps, all declared parts parsed,
    not pending/live/blocked/partial), so `_map.md` image capture & OCR do not need to run again.
    """
    if not isinstance(snap_data, dict):
        return False
    if bool(snap_data.get("live_capturing")):
        return False
    if bool(snap_data.get("ocr_blocked_by_gaps")):
        return False
    if snap_data.get("pre_ocr_gate_passed") is False:
        return False

    parse_mode = str(snap_data.get("parse_mode") or "").strip().lower()
    if parse_mode in _INCOMPLETE_MAP_PARSE_MODES:
        return False

    ocr_src = str(snap_data.get("ocr_lines_source") or "").strip().lower()
    if ocr_src in _INCOMPLETE_MAP_OCR_SOURCES:
        return False

    audit = snap_data.get("audit") if isinstance(snap_data.get("audit"), dict) else None
    gap_count = int(snap_data.get("gap_count") or snap_data.get("capture_gap_count") or 0)
    missing_lines = int(snap_data.get("missing_lines_count") or 0)
    if audit is not None:
        gap_count = max(gap_count, int(audit.get("gap_count") or 0))
        missing_lines = max(missing_lines, int(audit.get("missing_lines_count") or 0))
        cov_val = audit.get("coverage_pct")
        if cov_val is not None:
            try:
                if float(cov_val) < 100.0:
                    return False
            except Exception:
                pass
    if gap_count > 0 or missing_lines > 0:
        return False

    parts_raw = [p for p in (snap_data.get("parts") or []) if isinstance(p, dict)]
    raw_schema = snap_data.get("raw_schema") if isinstance(snap_data.get("raw_schema"), dict) else None
    schema_parts = (
        [p for p in (raw_schema.get("parts") or []) if isinstance(p, dict)]
        if (raw_schema and isinstance(raw_schema.get("parts"), list))
        else []
    )
    eff_parts = parts_raw if parts_raw else schema_parts
    if not eff_parts:
        return False

    declared_tot = int(
        snap_data.get("total_parts")
        or (raw_schema.get("totalParts") if raw_schema else 0)
        or 0
    )
    if declared_tot > 0 and len(eff_parts) < declared_tot:
        return False

    has_substantive_part = any(
        bool(
            p.get("file_name")
            or p.get("fileName")
            or p.get("codescan_index")
            or p.get("directory_structure")
            or p.get("directoryStructure")
            or int(p.get("files_in_part") or p.get("filesInPart") or 0) > 0
            or int(p.get("declared_lines") or p.get("partTotalLines") or 0) > 0
        )
        for p in eff_parts
    )
    if not has_substantive_part:
        return False

    stop_gate_val = snap_data.get("stop_gate_triggered")
    audit_passed = bool(audit and audit.get("passed"))
    if stop_gate_val is False and not audit_passed and parse_mode != "schema_direct":
        return False
    if not (stop_gate_val is True or audit_passed or parse_mode in _VALID_PARSED_MAP_MODES):
        return False

    snap_map_files: List[str] = []
    if isinstance(snap_data.get("map_files"), list):
        snap_map_files.extend(str(m).strip() for m in snap_data["map_files"] if str(m or "").strip())
    if snap_data.get("map_file_name"):
        snap_map_files.append(str(snap_data["map_file_name"]).strip())
    for pt in eff_parts:
        pmf = str(pt.get("map_file_name") or "").strip()
        if pmf:
            snap_map_files.append(pmf)

    exp_mfn = str(expected_map_file_name or "").strip()
    if exp_mfn and snap_map_files:
        exp_low = exp_mfn.lower()
        exact_mfn_hit = any(sm.lower() == exp_low for sm in snap_map_files)
        if not exact_mfn_hit and not any(_slugs_match(exp_mfn, sm) for sm in snap_map_files):
            return False

    exp_stack = str(tech_stack_folder or "").strip()
    if exp_stack:
        exp_stack_norm = re.sub(r"[^a-z0-9]+", "", exp_stack.lower())
        stack_matched = any(
            re.sub(r"[^a-z0-9]+", "", str(pt.get("tech_stack_folder") or pt.get("folderSlug") or "").lower()) == exp_stack_norm
            for pt in eff_parts
        )
        if not stack_matched:
            if not (exp_mfn and any(sm.lower() == exp_mfn.lower() for sm in snap_map_files)):
                return False

    return True


def load_parsed_bundle_map_snapshot(
    bundle_id: str,
    bundle_name: str = "",
    map_file_name: str = "",
    *,
    tech_stack_folder: str = "",
    filter_tech_stack: bool = False,
) -> Optional[Dict[str, Any]]:
    """
    Loads an already-parsed `<bundle_id>_map.json` snapshot from disk if (and only if)
    it matches the requested bundle identity and passed parsing cleanly (0 gaps, all parts parsed).
    Returns a normalized result dict directly consumable by `PartMetadataScanNode`, or `None`
    when live image capture / disk OCR is still required.
    """
    from services import state

    snap_data, snap_path = _load_matching_snapshot_json(bundle_id, bundle_name, map_file_name)
    if not isinstance(snap_data, dict):
        return None

    # Strict bundle identity verification so similarly-named bundles (e.g. MockInsuranceProviderAdapter
    # vs InsuranceProviderAdapter, or distinct timestamped bundles) can NEVER cross-match!
    def _is_meaningful_ref(val: Any) -> bool:
        s = str(val or "").strip()
        return bool(s and s.lower() not in ("bundle", "bundle_bundle"))

    req_refs = [str(r).strip() for r in (bundle_id, bundle_name, map_file_name) if _is_meaningful_ref(r)]
    snap_refs: List[str] = []
    for k in ("bundle_id", "bundle_name", "map_file_name"):
        if _is_meaningful_ref(snap_data.get(k)):
            snap_refs.append(str(snap_data[k]).strip())
    if isinstance(snap_data.get("map_files"), list):
        for mf in snap_data["map_files"]:
            if _is_meaningful_ref(mf):
                snap_refs.append(str(mf).strip())

    if req_refs and snap_refs:
        identity_ok = False
        for rr in req_refs:
            rr_low = rr.lower()
            for sr in snap_refs:
                if rr_low == sr.lower() or state._identifiers_match_same_bundle(rr, sr):
                    identity_ok = True
                    break
            if identity_ok:
                break
        if not identity_ok:
            return None

    if not is_bundle_map_snapshot_successfully_parsed(
        snap_data,
        expected_map_file_name=map_file_name,
        tech_stack_folder=tech_stack_folder,
    ):
        return None

    raw_schema = snap_data.get("raw_schema") if isinstance(snap_data.get("raw_schema"), dict) else {}
    resolved_mfn = str(
        map_file_name
        or snap_data.get("map_file_name")
        or (snap_data.get("map_files")[0] if isinstance(snap_data.get("map_files"), list) and snap_data["map_files"] else "")
        or ""
    ).strip()
    parts_src = [p for p in (snap_data.get("parts") or []) if isinstance(p, dict)]
    if not parts_src and isinstance(raw_schema.get("parts"), list):
        parts_src = [p for p in raw_schema["parts"] if isinstance(p, dict)]

    norm_parts: List[Dict[str, Any]] = []
    for pt in parts_src:
        if ("directoryStructure" in pt or "fileName" in pt) and "part_number" not in pt:
            norm_parts.append(
                normalize_map_part_entry(
                    pt,
                    raw_schema,
                    map_file_name=resolved_mfn,
                    fallback_tech_stack=str(pt.get("tech_stack_folder") or tech_stack_folder or ""),
                )
            )
        else:
            norm_parts.append(dict(pt))

    if filter_tech_stack and tech_stack_folder:
        ts_norm = re.sub(r"[^a-z0-9]+", "", str(tech_stack_folder).lower())
        filtered = [
            pt for pt in norm_parts
            if re.sub(r"[^a-z0-9]+", "", str(pt.get("tech_stack_folder") or "").lower()) == ts_norm
        ]
        if filtered:
            norm_parts = filtered

    if not norm_parts:
        return None

    map_frames = [dict(mf) for mf in (snap_data.get("map_frames") or []) if isinstance(mf, dict)]
    ocr_map_lines = [dict(ol) for ol in (snap_data.get("ocr_map_lines") or []) if isinstance(ol, dict)]
    stitched_md = str(snap_data.get("stitched_markdown") or "")
    snap_audit = dict(snap_data["audit"]) if isinstance(snap_data.get("audit"), dict) else None
    tot_parts = int(snap_data.get("total_parts") or raw_schema.get("totalParts") or len(norm_parts))
    tot_files = int(
        snap_data.get("total_project_files")
        or raw_schema.get("totalProjectFiles")
        or sum(int(p.get("files_in_part") or 0) for p in norm_parts)
    )
    tot_bytes = int(
        snap_data.get("total_size_bytes")
        or raw_schema.get("totalSizeBytes")
        or sum(int(p.get("part_size_bytes") or 0) for p in norm_parts)
    )
    tot_lines = int(
        snap_data.get("total_lines")
        or raw_schema.get("totalLines")
        or sum(int(p.get("declared_lines") or 0) for p in norm_parts)
    )
    tot_chars = int(
        snap_data.get("total_chars")
        or raw_schema.get("totalChars")
        or sum(int(p.get("declared_chars") or 0) for p in norm_parts)
    )

    return {
        "success": True,
        "reused_parsed_map_json": True,
        "image_capture_skipped": True,
        "snapshot_path": snap_path,
        "captured_at": str(snap_data.get("captured_at") or ""),
        "source": "bundle_map",
        "parse_mode": str(snap_data.get("parse_mode") or "strict_json"),
        "ocr_lines_source": str(snap_data.get("ocr_lines_source") or ("captured_ocr" if ocr_map_lines else "parsed_map_json")),
        "bundle_id": str(snap_data.get("bundle_id") or bundle_id),
        "project_name": str(snap_data.get("bundle_name") or raw_schema.get("projectName") or bundle_name),
        "generated_by": str(raw_schema.get("generatedBy") or "Analyzer"),
        "generated_at": str(raw_schema.get("generatedAt") or snap_data.get("captured_at") or ""),
        "map_file_name": resolved_mfn or str(snap_data.get("map_file_name") or ""),
        "map_files": list(snap_data.get("map_files") or ([resolved_mfn] if resolved_mfn else [])),
        "tech_stack_folder": str(tech_stack_folder or ""),
        "total_parts": tot_parts,
        "total_project_files": tot_files,
        "total_size_kb": float(snap_data.get("total_size_kb") or round(tot_bytes / 1024.0, 2)),
        "total_size_bytes": tot_bytes,
        "total_lines": tot_lines,
        "total_chars": tot_chars,
        "has_map_start": True,
        "has_map_end": bool(snap_data.get("stop_gate_triggered", True)),
        "map_start_line": int(snap_data.get("map_start_line") or 1),
        "map_end_line": int(snap_data.get("map_end_line") or snap_data.get("map_eof_total_lines") or 0),
        "map_eof_total_lines": int(snap_data.get("map_eof_total_lines") or snap_data.get("map_end_line") or 0),
        "offline_overlay_detected": bool(snap_data.get("offline_overlay_detected", False)),
        "eof_probe_method": str(snap_data.get("eof_probe_method") or "parsed_map_json"),
        "duplicates_skipped": int(snap_data.get("duplicates_skipped") or 0),
        "gap_count": 0,
        "capture_gap_count": 0,
        "missing_lines_count": 0,
        "gap_ranges": [],
        "reposition_count": int(snap_data.get("reposition_count") or 0),
        "surgical_fills_count": int(snap_data.get("surgical_fills_count") or 0),
        "pre_ocr_gate_passed": True,
        "ocr_blocked_by_gaps": False,
        "stop_gate_triggered": bool(snap_data.get("stop_gate_triggered", True)),
        "stop_gate_reason": str(snap_data.get("stop_gate_reason") or "reused_parsed_map_json"),
        "map_frames": map_frames,
        "map_frames_captured": max(int(snap_data.get("map_frames_captured") or 0), len(map_frames)),
        "ocr_map_lines": ocr_map_lines,
        "stitched_markdown": stitched_md,
        "raw_schema": raw_schema if raw_schema else None,
        "schema": raw_schema if raw_schema else None,
        "parts": norm_parts,
        "audit": snap_audit,
        "attempts": 0,
    }


def resolve_bundle_map_artifact(
    bundle_id: str,
    bundle_name: str = "",
    map_file_name: str = "",
) -> Dict[str, Any]:
    """
    Resolves the complete `_map.md` inspection artifact for a bundle/project:
      - `map_frames`: captured `_map.md` screenshots with image/thumbnail URLs & line spans
      - `ocr_map_lines` & `stitched_markdown`: line-numbered stitched OCR text of `_map.md`
      - `recreated_map_json`: canonical Analyzer `map.json` object reconstructed from `_map.md`
      - `parts`: normalized per-part summaries with `directory_structure` & `codescan_index`
      - `totals`: authoritative bundle-wide totals
    """
    import db
    from alignment_engine import derive_bundle_map_filename
    from services import state

    bid = str(bundle_id or "").strip()
    db_parts = db.get_bundle_projects(bid) if bid else []
    if not db_parts and bid:
        single_proj = db.get_project(bid)
        if single_proj:
            db_parts = [single_proj]

    resolved_bname = (
        str(bundle_name or "").strip()
        or next((str(p.get("bundle_name") or "").strip() for p in db_parts if p.get("bundle_name")), "")
        or next((str(p.get("name") or "").strip() for p in db_parts if p.get("name")), "")
        or re.sub(r"^bundle_", "", bid)
    )

    snap_data, snap_path = _load_matching_snapshot_json(bid, resolved_bname, map_file_name)

    mp_state = dict(getattr(state, "multipart_bundle_state", {}) or {})
    mp_matches = bool(
        mp_state
        and any(
            _slugs_match(c, m)
            for c in (bid, resolved_bname, map_file_name) if c
            for m in (mp_state.get("bundle_id"), mp_state.get("base_prefix"), mp_state.get("map_file_name")) if m
        )
    )

    eff_map_fn = (
        str(map_file_name or "").strip()
        or str((snap_data or {}).get("map_file_name") or "").strip()
        or (str(mp_state.get("map_file_name") or "").strip() if mp_matches else "")
        or next(
            (
                str((p.get("part_header") or {}).get("map_file_name") or (p.get("p0_verification") or {}).get("map_file_name") or "").strip()
                for p in db_parts
                if (p.get("part_header") or {}).get("map_file_name") or (p.get("p0_verification") or {}).get("map_file_name")
            ),
            "",
        )
        or (derive_bundle_map_filename(resolved_bname) if resolved_bname else "bundle_map.md")
    )

    # 1. Resolve normalized parts (prefer real parsed snapshot -> live multipart_bundle_state -> SQLite DB parts)
    snap_parse_mode = str((snap_data or {}).get("parse_mode") or "").strip().lower()
    snap_ocr_src = str((snap_data or {}).get("ocr_lines_source") or "").strip().lower()
    snap_has_ocr_lines = bool(isinstance((snap_data or {}).get("ocr_map_lines"), list) and len((snap_data or {}).get("ocr_map_lines") or []) > 0)
    snap_has_stitched_md = bool(isinstance((snap_data or {}).get("stitched_markdown"), str) and str((snap_data or {}).get("stitched_markdown") or "").strip())
    snap_is_pre_ocr_or_blocked = bool(
        snap_data is not None
        and not snap_has_ocr_lines
        and not snap_has_stitched_md
        and (
            snap_parse_mode in ("captured_pending_ocr", "capturing_live", "blocked_by_gaps", "partial_capture_error", "frames_only")
            or snap_ocr_src in ("pending_ocr", "unscanned_captures", "none")
            or bool((snap_data or {}).get("ocr_blocked_by_gaps"))
        )
    )

    parts: List[Dict[str, Any]] = []
    if isinstance((snap_data or {}).get("parts"), list) and snap_data["parts"]:
        parts = [dict(p) for p in snap_data["parts"] if isinstance(p, dict)]
    elif not snap_is_pre_ocr_or_blocked and mp_matches and isinstance(mp_state.get("predetermined_parts"), list) and mp_state["predetermined_parts"]:
        parts = [dict(p) for p in mp_state["predetermined_parts"] if isinstance(p, dict)]
    elif not snap_is_pre_ocr_or_blocked and db_parts:
        for idx, dp in enumerate(sorted(db_parts, key=lambda r: int(r.get("part_number") or 0)), start=1):
            p_hdr = dict(dp.get("part_header") or {})
            pno = int(dp.get("part_number") or p_hdr.get("part_number") or idx)
            tot_p = max(int(dp.get("total_parts") or p_hdr.get("total_parts") or len(db_parts)), len(db_parts))
            parts.append({
                "part_number": pno,
                "total_parts": tot_p,
                "part_label": f"{pno} of {tot_p}",
                "project_id": dp.get("id", ""),
                "file_name": dp.get("part_file_name") or p_hdr.get("file_name") or dp.get("name") or f"{resolved_bname}_part{pno}.md",
                "files_in_part": int(dp.get("files_in_part") or dp.get("declared_files_in_part") or len(dp.get("codescan_index") or [])),
                "total_project_files": int(dp.get("total_project_files") or 0),
                "part_size_kb": float(dp.get("part_size_kb") or dp.get("declared_part_size_kb") or 0.0),
                "part_size_bytes": int(dp.get("part_size_bytes") or dp.get("declared_part_size_bytes") or 0),
                "declared_lines": int(dp.get("declared_lines") or dp.get("declared_part_lines") or 0),
                "declared_chars": int(dp.get("declared_chars") or dp.get("declared_part_chars") or 0),
                "expected_markdown_lines": int(p_hdr.get("expected_markdown_lines") or dp.get("target_total_lines") or 0),
                "directory_structure": dict(dp.get("directory_structure") or {}),
                "codescan_index": list(dp.get("codescan_index") or []),
                "p0_verification": dict(dp.get("p0_verification") or {}),
                "source": "bundle_map",
                "map_file_name": eff_map_fn,
            })

    # 2. Resolve map_frames (prefer active live G1 capture frames, else merge snapshot metadata with PNGs on disk)
    bms_live = mp_state.get("bundle_map_summary") if (mp_matches and isinstance(mp_state.get("bundle_map_summary"), dict)) else {}
    live_capturing_now = bool(bms_live.get("live_capturing"))
    live_mem_frames = list(bms_live.get("map_frames") or []) if isinstance(bms_live.get("map_frames"), list) else []

    disk_frames = discover_map_frames_on_disk(bid, resolved_bname, eff_map_fn)
    disk_by_id = {f["frame_id"]: f for f in disk_frames}
    snap_frames_raw = (
        live_mem_frames
        if (live_capturing_now or (live_mem_frames and not (snap_data or {}).get("map_frames")))
        else list((snap_data or {}).get("map_frames") or [])
    )
    map_frames: List[Dict[str, Any]] = []
    seen_fids = set()
    # Check session DB `frame_images` only for snapshot frames absent from disk so ghost/deleted PNGs
    # never render broken `<img>` icons in the Map viewer or sidebar strip.
    from services.frame_image_store import fetch_frame_highres_from_db
    for sf in snap_frames_raw:
        if not isinstance(sf, dict):
            continue
        fid = str(sf.get("frame_id") or "").strip()
        if not fid or fid in seen_fids:
            continue
        seen_fids.add(fid)
        df = disk_by_id.get(fid)
        fpath_val = str(sf.get("file_path") or (df["file_path"] if df else ""))
        exists_on_disk = bool(df is not None or (fpath_val and Path(fpath_val).exists()))
        exists_in_db = False
        if not exists_on_disk and not live_capturing_now:
            try:
                db_blob = fetch_frame_highres_from_db(fid)
                exists_in_db = bool(db_blob and db_blob.get("data"))
            except Exception:
                exists_in_db = False
        exists_flag = bool(exists_on_disk or exists_in_db)
        if not exists_flag and not live_capturing_now:
            # Skip deleted ghost frames that exist neither on disk nor in `frame_images` DB
            continue
        v_tok = ""
        if fpath_val:
            try:
                p_fp = Path(fpath_val)
                if p_fp.exists():
                    p_st = p_fp.stat()
                    v_tok = f"{int(p_st.st_mtime * 1000)}_{int(p_st.st_size)}"
            except Exception:
                v_tok = ""
        v_amp = f"&v={v_tok}" if v_tok else ""
        map_frames.append({
            "page_index": int(sf.get("page_index") or (df["page_index"] if df else len(map_frames) + 1)),
            "frame_id": fid,
            "filename": str(sf.get("filename") or (df["filename"] if df else f"{fid}.png")),
            "file_path": fpath_val,
            "file_size": int(sf.get("file_size") or (df["file_size"] if df else 0)),
            "image_url": f"/api/frames/{fid}/image",
            "thumbnail_url": f"/api/frames/{fid}/thumbnail?w=320&h=256&q=80&fmt=webp{v_amp}",
            "top_line": int(sf.get("top_line") or 0),
            "bottom_line": int(sf.get("bottom_line") or 0),
            "lines_count": int(sf.get("lines_count") or 0),
            "has_codescan_map_start": bool(sf.get("has_codescan_map_start")),
            "has_codescan_map_end": bool(sf.get("has_codescan_map_end")),
            "captured_at": str(sf.get("captured_at") or (df["captured_at"] if df else "")),
            "exists": exists_flag,
        })
    # Fall back to raw disk frames, then session DB `frame_images` when neither live memory nor snapshot has recorded frames yet
    if not map_frames and not live_capturing_now:
        for df in disk_frames:
            if df["frame_id"] not in seen_fids:
                seen_fids.add(df["frame_id"])
                map_frames.append(df)
    if not map_frames and not live_capturing_now:
        try:
            from services.session_db_manager import session_db_manager
            db_map_frames = session_db_manager.list_map_frames_for_bundle(
                bid,
                resolved_bname,
                eff_map_fn,
            )
            for dbf in db_map_frames:
                if dbf["frame_id"] not in seen_fids:
                    seen_fids.add(dbf["frame_id"])
                    map_frames.append(dbf)
        except Exception:
            pass
    map_frames.sort(key=lambda x: (int(x.get("page_index") or 0), str(x.get("frame_id") or "")))

    # 3. Build canonical recreated map.json (ONLY from real parsed _map.md parts — NEVER from empty OneDrive folder stubs!)
    has_real_map_part_content = any(
        isinstance(p, dict)
        and (
            bool(p.get("codescan_index"))
            or bool(p.get("directory_structure"))
            or int(p.get("files_in_part") or 0) > 0
            or int(p.get("declared_lines") or 0) > 0
            or int(p.get("declared_chars") or 0) > 0
        )
        for p in parts
    )
    snap_parts_have_real_content = any(
        isinstance(p, dict)
        and (
            bool(p.get("codescan_index"))
            or bool(p.get("directory_structure"))
            or int(p.get("files_in_part") or 0) > 0
            or int(p.get("declared_lines") or 0) > 0
            or int(p.get("declared_chars") or 0) > 0
        )
        for p in ((snap_data or {}).get("parts") or [])
    )
    raw_schema = (snap_data or {}).get("raw_schema") or (snap_data or {}).get("recreated_map_json")

    def _schema_has_real_parts(schema_cand: Any) -> bool:
        return bool(
            isinstance(schema_cand, dict)
            and isinstance(schema_cand.get("parts"), list)
            and len(schema_cand["parts"]) > 0
            and any(
                isinstance(rp, dict)
                and (
                    bool(rp.get("directoryStructure"))
                    or int(rp.get("filesInPart") or 0) > 0
                    or int(rp.get("partTotalLines") or 0) > 0
                )
                for rp in schema_cand["parts"]
            )
        )

    snap_raw_schema_has_real_parts = _schema_has_real_parts(raw_schema)
    raw_schema_has_real_parts = snap_raw_schema_has_real_parts

    # Fallback to session DB `bundle_maps.raw_json` (`raw_schema`) if disk snapshot lacks `raw_schema`
    if not raw_schema_has_real_parts and not snap_is_pre_ocr_or_blocked:
        try:
            from services.session_db_manager import session_db_manager
            db_rec_bids = []
            snap_bid = str((snap_data or {}).get("bundle_id") or "").strip()
            if snap_bid:
                db_rec_bids.append(snap_bid)
            if bid and bid not in db_rec_bids:
                db_rec_bids.append(bid)
            for cand_bid in db_rec_bids:
                db_map_rec = session_db_manager.get_bundle_map_record(bundle_id=cand_bid)
                if isinstance(db_map_rec, dict) and _schema_has_real_parts(db_map_rec.get("raw_schema")):
                    raw_schema = db_map_rec["raw_schema"]
                    raw_schema_has_real_parts = True
                    break
        except Exception:
            pass

    snap_has_real_parsed_data = bool(snap_parts_have_real_content or snap_raw_schema_has_real_parts)
    # Allow building `recreated_map_json` whenever real parsed snapshot/schema exists (never drop
    # to `{}` during the post-OCR DB hydration window when `live_capturing_now` has not yet flipped).
    # Only gate on `not live_capturing_now` when `snap_data` has NO real parsed parts/schema yet.
    if (
        (not snap_is_pre_ocr_or_blocked)
        and (has_real_map_part_content or raw_schema_has_real_parts)
        and (not live_capturing_now or snap_has_real_parsed_data)
    ):
        recreated_map_json = build_recreated_map_json(
            project_name=str((snap_data or {}).get("bundle_name") or resolved_bname or "Bundle"),
            parts=parts,
            generated_at=str((snap_data or {}).get("captured_at") or ""),
            raw_schema=raw_schema if isinstance(raw_schema, dict) else None,
        )
    else:
        recreated_map_json = {}

    # 4. Resolve OCR stitched lines & stitched `_map.md`
    ocr_map_lines: List[Dict[str, Any]] = []
    ocr_lines_source = "none"
    needs_reocr = False
    raw_ocr_lines = (snap_data or {}).get("ocr_map_lines")
    if isinstance(raw_ocr_lines, list) and raw_ocr_lines:
        ocr_map_lines = [dict(r) for r in raw_ocr_lines if isinstance(r, dict)]
        ocr_lines_source = str((snap_data or {}).get("ocr_lines_source") or "captured_ocr")
    elif isinstance((snap_data or {}).get("stitched_markdown"), str) and snap_data["stitched_markdown"].strip():
        st_lines = snap_data["stitched_markdown"].splitlines()
        ocr_map_lines = [
            {"line_number": i, "text": ln, "confidence": 1.0, "frame_id": "", "page_index": 0}
            for i, ln in enumerate(st_lines, start=1)
        ]
        ocr_lines_source = str((snap_data or {}).get("ocr_lines_source") or "source_markdown")
    elif live_capturing_now or snap_parse_mode == "captured_pending_ocr" or snap_ocr_src == "pending_ocr":
        # Live map capture or Phase 2 parallel OCR is currently running: NEVER fabricate fake 136-line SNAPSHOT stubs!
        ocr_map_lines = []
        ocr_lines_source = "pending_ocr"
        needs_reocr = False
    elif bool((snap_data or {}).get("ocr_blocked_by_gaps")) or snap_parse_mode == "blocked_by_gaps":
        # Pre-OCR Gate blocked OCR due to capture gaps: keep OCR lines honestly empty (do NOT fabricate stub JSON!).
        ocr_map_lines = []
        ocr_lines_source = "blocked_by_gaps"
        needs_reocr = False
    elif snap_data is None and map_frames and not raw_schema_has_real_parts:
        # Captured PNG screenshots exist on disk, but no stitched OCR snapshot or hydrated DB schema was saved yet.
        # NEVER fabricate fake zero-filled JSON or fake P1..PN line badges — flag `needs_reocr` honestly!
        ocr_map_lines = []
        ocr_lines_source = "unscanned_captures"
        needs_reocr = True
    elif (parts and has_real_map_part_content) or (raw_schema_has_real_parts and recreated_map_json):
        # Hydrated snapshot/parts/DB schema with REAL parsed files/lines/directoryStructure (no raw OCR lines):
        # render canonical markdown WITHOUT fake P1..PN page badges
        rebuilt_md = render_stitched_map_markdown(recreated_map_json, project_name=resolved_bname)
        st_lines = rebuilt_md.splitlines()
        for i, ln in enumerate(st_lines, start=1):
            ocr_map_lines.append({
                "line_number": i,
                "text": ln,
                "confidence": 1.0,
                "frame_id": "",
                "page_index": 0,
            })
        ocr_lines_source = "reconstructed_from_snapshot"
    elif map_frames:
        ocr_map_lines = []
        ocr_lines_source = "unscanned_captures"
        needs_reocr = True

    stitched_markdown = (
        str((snap_data or {}).get("stitched_markdown") or "")
        or "\n".join(str(r.get("text") or "") for r in ocr_map_lines)
    )
    map_size_bytes = int((snap_data or {}).get("map_size_bytes") or 0)
    if map_size_bytes <= 0:
        if stitched_markdown:
            map_size_bytes = len(stitched_markdown.encode("utf-8"))
        elif snap_path and Path(snap_path).exists():
            try:
                map_size_bytes = int(Path(snap_path).stat().st_size)
            except Exception:
                map_size_bytes = 0

    tot_parts = max(
        int((snap_data or {}).get("total_parts") or 0),
        int(recreated_map_json.get("totalParts") or 0),
        len(parts),
    )
    tot_files = max(
        int((snap_data or {}).get("total_project_files") or 0),
        int(recreated_map_json.get("totalProjectFiles") or 0),
        sum(int(p.get("files_in_part") or 0) for p in parts),
    )
    tot_lines = max(
        int((snap_data or {}).get("total_lines") or 0),
        int(recreated_map_json.get("totalLines") or 0),
        sum(int(p.get("declared_lines") or 0) for p in parts),
    )
    tot_chars = max(
        int((snap_data or {}).get("total_chars") or 0),
        int(recreated_map_json.get("totalChars") or 0),
        sum(int(p.get("declared_chars") or 0) for p in parts),
    )
    tot_size_bytes = max(
        int((snap_data or {}).get("total_size_bytes") or 0),
        int(recreated_map_json.get("totalSizeBytes") or 0),
        sum(int(p.get("part_size_bytes") or 0) for p in parts),
    )
    tot_size_kb = round(tot_size_bytes / 1024.0, 2) if tot_size_bytes > 0 else float((snap_data or {}).get("total_size_kb") or 0.0)

    map_start_ln = int((snap_data or {}).get("map_start_line") or 0)
    map_end_ln = int((snap_data or {}).get("map_end_line") or 0)
    if map_start_ln <= 0 and ocr_map_lines:
        for r in ocr_map_lines[:20]:
            if CODESCAN_MAP_START_RE.match(str(r.get("text") or "").strip()):
                map_start_ln = int(r.get("line_number") or 0)
                break
    if map_end_ln <= 0 and ocr_map_lines:
        for r in reversed(ocr_map_lines[-20:]):
            if CODESCAN_MAP_END_RE.match(str(r.get("text") or "").strip()):
                map_end_ln = int(r.get("line_number") or 0)
                break

    # Compute or reuse mathematical integrity audit report
    audit_report = (snap_data or {}).get("audit")
    if not isinstance(audit_report, dict) or not audit_report.get("checks"):
        try:
            from services.map_ocr_engine import validate_bundle_map_integrity
            audit_report = validate_bundle_map_integrity(
                recreated_map_json if not needs_reocr else {},
                ocr_map_lines=ocr_map_lines,
                map_frames=map_frames,
                map_start_line=map_start_ln,
                map_end_line=map_end_ln,
                stop_gate_triggered=bool((snap_data or {}).get("stop_gate_triggered", map_end_ln > 0)),
            )
        except Exception:
            audit_report = None

    # Compute exact gap metrics (including for legacy snapshots that didn't store top-level `gap_count`)
    audit_missing_ranges = list((audit_report or {}).get("missing_line_ranges") or []) if isinstance(audit_report, dict) else []
    eff_gap_ranges = list((snap_data or {}).get("gap_ranges") or audit_missing_ranges)
    eff_gap_count = int(
        (snap_data or {}).get("gap_count")
        if (snap_data or {}).get("gap_count") is not None
        else ((audit_report or {}).get("gap_count") if isinstance(audit_report, dict) and (audit_report or {}).get("gap_count") is not None else len(eff_gap_ranges))
    )
    eff_missing_lines = int(
        (snap_data or {}).get("missing_lines_count")
        if (snap_data or {}).get("missing_lines_count") is not None
        else (int((audit_report or {}).get("missing_lines_count") or 0) if isinstance(audit_report, dict) else sum((b - a + 1) for a, b in eff_gap_ranges))
    )
    eff_reposition_count = int((snap_data or {}).get("reposition_count") or 0)
    eff_surgical_fills = int((snap_data or {}).get("surgical_fills_count") or 0)
    eff_ocr_blocked = bool((snap_data or {}).get("ocr_blocked_by_gaps", False))
    eff_gate_passed = bool(
        (snap_data or {}).get("pre_ocr_gate_passed")
        if (snap_data or {}).get("pre_ocr_gate_passed") is not None
        else (eff_gap_count == 0 and not needs_reocr and not eff_ocr_blocked and (len(ocr_map_lines) > 0 or len(parts) > 0))
    )
    if isinstance(audit_report, dict) and "gap_count" not in audit_report:
        audit_report["gap_count"] = eff_gap_count

    found = bool(snap_data is not None or len(map_frames) > 0 or len(parts) > 0)
    return {
        "status": "ok",
        "found": found,
        "needs_reocr": needs_reocr,
        "bundle_id": str((snap_data or {}).get("bundle_id") or bid),
        "bundle_name": str((snap_data or {}).get("bundle_name") or resolved_bname),
        "map_file_name": eff_map_fn,
        "map_files": list((snap_data or {}).get("map_files") or ([eff_map_fn] if eff_map_fn else [])),
        "map_snapshot_path": snap_path,
        "captured_at": str((snap_data or {}).get("captured_at") or (map_frames[0]["captured_at"] if map_frames else "")),
        "parse_mode": str(
            (snap_data or {}).get("parse_mode")
            or ("snapshot" if snap_data else ("hydrated" if raw_schema_has_real_parts else ("frames_only" if map_frames else "hydrated")))
        ),
        "ocr_lines_source": ocr_lines_source,
        "stop_gate_triggered": bool((snap_data or {}).get("stop_gate_triggered", map_end_ln > 0)),
        "stop_gate_reason": str((snap_data or {}).get("stop_gate_reason") or ("codescan_map_end_reached" if map_end_ln > 0 else "")),
        "map_start_line": map_start_ln,
        "map_end_line": map_end_ln,
        "map_eof_total_lines": int((snap_data or {}).get("map_eof_total_lines") or bms_live.get("map_eof_total_lines") or map_end_ln or 0),
        "live_capturing": live_capturing_now,
        "offline_overlay_detected": bool((snap_data or {}).get("offline_overlay_detected", False)),
        "eof_probe_method": str((snap_data or {}).get("eof_probe_method") or ""),
        "duplicates_skipped": int((snap_data or {}).get("duplicates_skipped") or (snap_data or {}).get("duplicates_removed") or 0),
        "gap_count": eff_gap_count,
        "capture_gap_count": int((snap_data or {}).get("capture_gap_count") if (snap_data or {}).get("capture_gap_count") is not None else eff_gap_count),
        "missing_lines_count": eff_missing_lines,
        "gap_ranges": eff_gap_ranges[:40],
        "reposition_count": eff_reposition_count,
        "surgical_fills_count": eff_surgical_fills,
        "pre_ocr_gate_passed": eff_gate_passed,
        "ocr_blocked_by_gaps": eff_ocr_blocked,
        "map_size_bytes": map_size_bytes,
        "map_size_kb": round(map_size_bytes / 1024.0, 1) if map_size_bytes > 0 else 0.0,
        "audit": audit_report,
        "master_diff_summary": (snap_data or {}).get("master_diff_summary") or None,
        "totals": {
            "total_parts": tot_parts,
            "total_project_files": tot_files,
            "total_lines": tot_lines,
            "total_chars": tot_chars,
            "total_size_bytes": tot_size_bytes,
            "total_size_kb": tot_size_kb,
            "total_size_label": _format_size_human_label(tot_size_bytes),
            "map_frames_captured": len(map_frames) if map_frames else int((snap_data or {}).get("map_frames_captured") or 0),
            "stitched_lines_count": len(ocr_map_lines),
        },
        "map_frames": map_frames,
        "ocr_map_lines": ocr_map_lines,
        "stitched_markdown": stitched_markdown,
        "recreated_map_json": recreated_map_json,
        "parts": parts,
    }


_SUMMARIES_CACHE: Dict[str, Any] = {"key": None, "ts": 0.0, "data": None}
# Per-snapshot lightweight metadata cache keyed by `(abs_path, mtime_ns, size)` so multi-MB
# `*_map.json` files (e.g. 3.3MB DIXUI_impact) are NEVER re-read or re-parsed unless modified!
_SNAPSHOT_META_CACHE: Dict[Tuple[str, int, int], Dict[str, Any]] = {}
# Per-snapshot lightweight frames + OCR-lines-by-number cache keyed by `(abs_path, mtime_ns, size)`
# so mobile CoverFlow `/api/monitor/recent-captures` and `/api/monitor/frame-ocr` respond in <50ms!
_LIGHTWEIGHT_MAP_FRAMES_CACHE: Dict[Tuple[str, int, int], Dict[str, Any]] = {}
# Decoupled `p0_map_*.png` directory scan cache so normal `frame_*.png` saves during G3 capture
# never trigger re-scanning 10,000+ PNG files on every poll!
_DISK_MAP_SCAN_CACHE: Dict[str, Any] = {"dir": "", "ts": 0.0, "entries": []}


def invalidate_bundle_map_summaries_cache() -> None:
    _SUMMARIES_CACHE["key"] = None
    _SUMMARIES_CACHE["ts"] = 0.0
    _SUMMARIES_CACHE["data"] = None
    _SNAPSHOT_META_CACHE.clear()
    _LIGHTWEIGHT_MAP_FRAMES_CACHE.clear()
    _DISK_MAP_SCAN_CACHE["ts"] = 0.0


def _find_best_snapshot_path_lightweight(
    bundle_id: str = "",
    bundle_name: str = "",
    map_file_name: str = "",
) -> Optional[Path]:
    """Selects the highest-quality matching `*_map.json` snapshot using mtime-cached metadata."""
    maps_dir = get_bundle_maps_dir()
    if not maps_dir.exists():
        return None

    def _rank_meta(meta: Dict[str, Any], is_exact: bool) -> Tuple[int, int, int, int, int, int]:
        aud = meta.get("audit") if isinstance(meta.get("audit"), dict) else {}
        return (
            1 if int(meta.get("map_frames_count") or 0) > 0 else 0,
            1 if int(meta.get("total_parts") or 0) > 0 or int(meta.get("total_project_files") or 0) > 0 else 0,
            1 if aud.get("passed") else 0,
            int(meta.get("stitched_lines_count") or 0),
            int(meta.get("total_project_files") or 0),
            1 if is_exact else 0,
        )

    best_fp: Optional[Path] = None
    best_rank: Tuple[int, int, int, int, int, int] = (-1, -1, -1, -1, -1, -1)

    safe_bid = re.sub(r"[^a-zA-Z0-9_.-]+", "_", str(bundle_id or "")).strip("_")
    exact_path: Optional[Path] = None
    if safe_bid:
        exact = maps_dir / f"{safe_bid}_map.json"
        if exact.exists() and exact.is_file():
            exact_path = exact
            meta = _extract_lightweight_snapshot_meta(exact)
            if meta is not None:
                best_fp = exact
                best_rank = _rank_meta(meta, True)
                if best_rank[0] == 1 and best_rank[1] == 1 and best_rank[3] > 0:
                    return exact

    candidates = [s for s in (bundle_id, bundle_name, map_file_name) if str(s or "").strip()]
    if not candidates:
        return best_fp

    for fp in sorted(maps_dir.glob("*_map.json")):
        if exact_path is not None and fp == exact_path:
            continue
        meta = _extract_lightweight_snapshot_meta(fp)
        if meta is None:
            continue
        snap_tokens = [
            str(meta.get("bundle_id") or ""),
            str(meta.get("bundle_name") or ""),
            str(meta.get("map_file_name") or ""),
            fp.stem,
        ]
        if any(_slugs_match(c, st) for c in candidates for st in snap_tokens if st):
            rk = _rank_meta(meta, False)
            if rk > best_rank:
                best_fp = fp
                best_rank = rk
    return best_fp


def load_map_frames_lightweight(
    bundle_id: str = "",
    bundle_name: str = "",
    map_file_name: str = "",
) -> Dict[str, Any]:
    """
    Fast, mtime-cached loader for `_map.md` frames & OCR lines used by mobile CoverFlow
    (`/api/monitor/recent-captures`) and frame OCR inspection (`/api/monitor/frame-ocr`).

    Avoids calling `resolve_bundle_map_artifact(...)` (which re-parses multi-MB JSON and
    calls `stat()` on every PNG every request). Returns in <5ms on cache hit.
    """
    bid = str(bundle_id or "").strip()
    bname = str(bundle_name or "").strip()
    mfn = str(map_file_name or "").strip()

    best_fp = _find_best_snapshot_path_lightweight(bid, bname, mfn)
    cached_payload: Optional[Dict[str, Any]] = None
    if best_fp is not None:
        try:
            st = best_fp.stat()
            cache_key = (str(best_fp.resolve()), int(st.st_mtime_ns), int(st.st_size))
        except Exception:
            cache_key = None
        if cache_key is not None:
            cached_payload = _LIGHTWEIGHT_MAP_FRAMES_CACHE.get(cache_key)
        if cached_payload is None:
            try:
                raw = json.loads(best_fp.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    frames_norm: List[Dict[str, Any]] = []
                    seen_ids = set()
                    for idx, sf in enumerate(raw.get("map_frames") or [], start=1):
                        if not isinstance(sf, dict):
                            continue
                        fid = str(sf.get("frame_id") or sf.get("filename") or "").strip().replace(".png", "")
                        if not fid or fid in seen_ids:
                            continue
                        seen_ids.add(fid)
                        pg = int(sf.get("page_index") or idx)
                        top_l = int(sf.get("top_line") or 0)
                        bot_l = int(sf.get("bottom_line") or 0)
                        l_cnt = int(
                            sf.get("lines_count")
                            or (bot_l - top_l + 1 if (top_l > 0 and bot_l >= top_l) else 0)
                        )
                        frames_norm.append({
                            "page_index": pg,
                            "frame_id": fid,
                            "filename": str(sf.get("filename") or f"{fid}.png"),
                            "file_path": str(sf.get("file_path") or ""),
                            "file_size": int(sf.get("file_size") or 0),
                            "top_line": top_l,
                            "bottom_line": bot_l,
                            "lines_count": l_cnt,
                            "has_codescan_map_start": bool(sf.get("has_codescan_map_start")),
                            "has_codescan_map_end": bool(sf.get("has_codescan_map_end")),
                            "captured_at": str(sf.get("captured_at") or ""),
                            "exists": True,
                        })
                    frames_norm.sort(key=lambda x: (int(x.get("page_index") or 0), str(x.get("frame_id") or "")))

                    ocr_lines_by_num: Dict[int, str] = {}
                    ocr_lines_by_frame: Dict[str, List[Dict[str, Any]]] = {}
                    ocr_lines_by_page: Dict[int, List[Dict[str, Any]]] = {}
                    for ol in raw.get("ocr_map_lines") or []:
                        if not isinstance(ol, dict):
                            continue
                        ln = int(ol.get("line_number") or 0)
                        if ln <= 0:
                            continue
                        txt = str(ol.get("text") if ol.get("text") is not None else "")
                        conf = float(ol.get("confidence") or 0.0)
                        fid_l = str(ol.get("frame_id") or "").strip().replace(".png", "")
                        pg_l = int(ol.get("page_index") or 0)
                        entry = {
                            "line_number": ln,
                            "text": txt,
                            "confidence": conf,
                            "frame_id": fid_l,
                            "page_index": pg_l,
                        }
                        if ln not in ocr_lines_by_num:
                            ocr_lines_by_num[ln] = txt
                        if fid_l:
                            ocr_lines_by_frame.setdefault(fid_l, []).append(entry)
                        if pg_l > 0:
                            ocr_lines_by_page.setdefault(pg_l, []).append(entry)

                    payload = {
                        "bundle_id": str(raw.get("bundle_id") or bid),
                        "bundle_name": str(raw.get("bundle_name") or bname),
                        "map_file_name": str(raw.get("map_file_name") or mfn),
                        "map_eof_total_lines": max(
                            int(raw.get("map_eof_total_lines") or 0),
                            int(raw.get("map_end_line") or 0),
                            len(ocr_lines_by_num),
                        ),
                        "map_end_line": int(raw.get("map_end_line") or 0),
                        "map_frames": frames_norm,
                        "ocr_lines_by_num": ocr_lines_by_num,
                        "ocr_lines_by_frame": ocr_lines_by_frame,
                        "ocr_lines_by_page": ocr_lines_by_page,
                        "snapshot_path": str(best_fp),
                    }
                    if cache_key is not None:
                        fp_str = cache_key[0]
                        for old_k in [k for k in _LIGHTWEIGHT_MAP_FRAMES_CACHE.keys() if k[0] == fp_str and k != cache_key]:
                            _LIGHTWEIGHT_MAP_FRAMES_CACHE.pop(old_k, None)
                        _LIGHTWEIGHT_MAP_FRAMES_CACHE[cache_key] = payload
                    cached_payload = payload
            except Exception:
                cached_payload = None

    if cached_payload is not None and cached_payload.get("map_frames"):
        return cached_payload

    # Fallback: discover frames on disk, then session DB `frame_images`
    eff_bid = str((cached_payload or {}).get("bundle_id") or bid)
    eff_bname = str((cached_payload or {}).get("bundle_name") or bname)
    eff_mfn = str((cached_payload or {}).get("map_file_name") or mfn)
    fallback_frames: List[Dict[str, Any]] = []
    if eff_bid or eff_bname or eff_mfn:
        try:
            fallback_frames = discover_map_frames_on_disk(eff_bid, eff_bname, eff_mfn) or []
        except Exception:
            fallback_frames = []
        if not fallback_frames:
            try:
                from services.session_db_manager import session_db_manager
                fallback_frames = session_db_manager.list_map_frames_for_bundle(eff_bid, eff_bname, eff_mfn) or []
            except Exception:
                fallback_frames = []

    return {
        "bundle_id": eff_bid,
        "bundle_name": eff_bname,
        "map_file_name": eff_mfn,
        "map_eof_total_lines": int((cached_payload or {}).get("map_eof_total_lines") or 0),
        "map_end_line": int((cached_payload or {}).get("map_end_line") or 0),
        "map_frames": fallback_frames,
        "ocr_lines_by_num": dict((cached_payload or {}).get("ocr_lines_by_num") or {}),
        "ocr_lines_by_frame": dict((cached_payload or {}).get("ocr_lines_by_frame") or {}),
        "ocr_lines_by_page": dict((cached_payload or {}).get("ocr_lines_by_page") or {}),
        "snapshot_path": str((cached_payload or {}).get("snapshot_path") or ""),
    }


def get_map_frame_ocr_lines(
    bundle_id: str = "",
    bundle_name: str = "",
    map_file_name: str = "",
    *,
    frame_id: str = "",
    top_line: int = 0,
    bottom_line: int = 0,
    page_index: int = 0,
) -> List[Dict[str, Any]]:
    """Returns stitched OCR lines belonging to a specific `_map.md` capture frame (<5ms cached)."""
    lw = load_map_frames_lightweight(bundle_id, bundle_name, map_file_name)
    by_num: Dict[int, str] = lw.get("ocr_lines_by_num") or {}
    by_frame: Dict[str, List[Dict[str, Any]]] = lw.get("ocr_lines_by_frame") or {}
    by_page: Dict[int, List[Dict[str, Any]]] = lw.get("ocr_lines_by_page") or {}

    fid = str(frame_id or "").strip().replace(".png", "")
    tl = int(top_line or 0)
    bl = int(bottom_line or 0)
    pg = int(page_index or 0)

    if (tl <= 0 or bl < tl) and (fid or pg > 0):
        for mf in lw.get("map_frames") or []:
            if (fid and str(mf.get("frame_id") or "") == fid) or (pg > 0 and int(mf.get("page_index") or 0) == pg):
                if tl <= 0:
                    tl = int(mf.get("top_line") or 0)
                if bl <= 0:
                    bl = int(mf.get("bottom_line") or 0)
                if pg <= 0:
                    pg = int(mf.get("page_index") or 0)
                if not fid:
                    fid = str(mf.get("frame_id") or "")
                break

    out: List[Dict[str, Any]] = []
    if fid and fid in by_frame:
        out = [dict(x) for x in by_frame[fid]]
    elif tl > 0 and bl >= tl and by_num:
        for ln in range(tl, bl + 1):
            if ln in by_num:
                out.append({
                    "line_number": ln,
                    "text": by_num[ln],
                    "confidence": 0.0,
                    "frame_id": fid,
                    "page_index": pg,
                })
    elif pg > 0 and pg in by_page:
        out = [dict(x) for x in by_page[pg]]

    # Fill any gaps within frame span using global ocr_lines_by_num if line bounds exist
    if tl > 0 and bl >= tl and by_num and len(out) < (bl - tl + 1):
        have = {int(x.get("line_number") or 0) for x in out}
        for ln in range(tl, bl + 1):
            if ln not in have and ln in by_num:
                out.append({
                    "line_number": ln,
                    "text": by_num[ln],
                    "confidence": 0.0,
                    "frame_id": fid,
                    "page_index": pg,
                })

    out.sort(key=lambda x: int(x.get("line_number") or 0))
    return out


def _extract_lightweight_snapshot_meta(fp: Path) -> Optional[Dict[str, Any]]:
    try:
        st = fp.stat()
        key = (str(fp.resolve()), int(st.st_mtime_ns), int(st.st_size))
    except Exception:
        return None
    cached = _SNAPSHOT_META_CACHE.get(key)
    if cached is not None:
        return cached
    try:
        data = json.loads(fp.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return None
        audit = data.get("audit") if isinstance(data.get("audit"), dict) else None
        gap_ranges = list(data.get("gap_ranges") or (audit or {}).get("missing_line_ranges") or [])
        meta = {
            "bundle_id": str(data.get("bundle_id") or "").strip(),
            "bundle_name": str(data.get("bundle_name") or "").strip(),
            "map_file_name": str(data.get("map_file_name") or "").strip(),
            "map_size_bytes": int(data.get("map_size_bytes") or 0),
            "file_size_bytes": int(st.st_size),
            "map_frames_count": len(data.get("map_frames") or []) or int(data.get("map_frames_captured") or 0),
            "stitched_lines_count": len(data.get("ocr_map_lines") or []),
            "gap_count": int(
                data.get("gap_count")
                if data.get("gap_count") is not None
                else ((audit or {}).get("gap_count") if audit and audit.get("gap_count") is not None else len(gap_ranges))
            ),
            "missing_lines_count": int(data.get("missing_lines_count") or (audit or {}).get("missing_lines_count") or 0),
            "pre_ocr_gate_passed": data.get("pre_ocr_gate_passed"),
            "ocr_blocked_by_gaps": bool(data.get("ocr_blocked_by_gaps", False)),
            "total_parts": int(data.get("total_parts") or len(data.get("parts") or [])),
            "total_project_files": int(data.get("total_project_files") or 0),
            "total_lines": int(data.get("total_lines") or 0),
            "total_chars": int(data.get("total_chars") or 0),
            "total_size_bytes": int(data.get("total_size_bytes") or 0),
            "parse_mode": str(data.get("parse_mode") or "snapshot"),
            "audit": audit,
            "captured_at": str(data.get("captured_at") or ""),
        }
        # Prune older mtime versions for the same file path
        fp_str = key[0]
        for old_k in [k for k in _SNAPSHOT_META_CACHE.keys() if k[0] == fp_str and k != key]:
            _SNAPSHOT_META_CACHE.pop(old_k, None)
        _SNAPSHOT_META_CACHE[key] = meta
        return meta
    except Exception:
        return None


def list_bundle_map_summaries() -> Dict[str, Dict[str, Any]]:
    """
    Returns lightweight `_map.md` metadata summaries for every known bundle (from SQLite projects,
    `bundle_maps/*_map.json` snapshots, and `p0_map_*.png` captures on disk) with per-file mtime
    caching and decoupled `p0_map_*.png` scandir caching so `/api/projects/bundle-maps` responds in < 5ms.
    """
    import time as _t
    import config
    import db
    from alignment_engine import derive_bundle_map_filename
    from services import state

    maps_dir = get_bundle_maps_dir()
    frames_dir = Path(getattr(state, "FRAMES_DIR", None) or getattr(config, "FRAMES_DIR", "."))
    try:
        maps_mt = maps_dir.stat().st_mtime if maps_dir.exists() else 0.0
        db_st = Path(db.DB_PATH).stat() if Path(db.DB_PATH).exists() else None
        db_sig = (db_st.st_mtime_ns, db_st.st_size) if db_st else (0, 0)
    except Exception:
        maps_mt = 0.0
        db_sig = (0, 0)
    mp_live_state = dict(getattr(state, "multipart_bundle_state", {}) or {})
    live_bms_overlay = mp_live_state.get("bundle_map_summary") if isinstance(mp_live_state.get("bundle_map_summary"), dict) else {}
    live_bms_active = bool(live_bms_overlay.get("live_capturing"))
    live_sig = (
        str(live_bms_overlay.get("bundle_id") or ""),
        int(live_bms_overlay.get("map_frames_captured") or 0),
        live_bms_active,
    )
    cache_key = (str(db.DB_PATH), str(frames_dir), maps_mt, db_sig, live_sig)
    now_ts = _t.monotonic()
    if (
        _SUMMARIES_CACHE["key"] == cache_key
        and _SUMMARIES_CACHE["data"] is not None
        and (now_ts - float(_SUMMARIES_CACHE["ts"])) < 5.0
    ):
        return dict(_SUMMARIES_CACHE["data"])

    # Cached single-pass os.scandir over FRAMES_DIR for `p0_map_*.png` (8s TTL so non-map frame writes don't thrash!)
    import os as _os
    frames_dir_str = str(frames_dir)
    if (
        _DISK_MAP_SCAN_CACHE["dir"] == frames_dir_str
        and (now_ts - float(_DISK_MAP_SCAN_CACHE["ts"])) < 8.0
    ):
        all_disk_map_entries = list(_DISK_MAP_SCAN_CACHE["entries"])
    else:
        _pg_re = re.compile(r"^(p0_map_(.+)_pg(\d+))\.png$", re.IGNORECASE)
        all_disk_map_entries = []
        if frames_dir.exists():
            try:
                with _os.scandir(frames_dir) as it:
                    for ent in it:
                        nm = ent.name
                        if not (nm.startswith("p0_map_") and nm.endswith(".png")):
                            continue
                        m = _pg_re.match(nm)
                        if not m:
                            continue
                        all_disk_map_entries.append((m.group(2), int(m.group(3)), nm))
            except Exception:
                pass
        _DISK_MAP_SCAN_CACHE["dir"] = frames_dir_str
        _DISK_MAP_SCAN_CACHE["ts"] = now_ts
        _DISK_MAP_SCAN_CACHE["entries"] = all_disk_map_entries

    def _count_disk_frames_fast(cands: Tuple[str, ...]) -> Tuple[int, str]:
        cnt = 0
        first_nm = ""
        first_pg = 999999
        valid_c = [c for c in cands if c]
        for slug_p, pg_n, fn in all_disk_map_entries:
            if any(_slugs_match(slug_p, c) for c in valid_c):
                cnt += 1
                if pg_n < first_pg:
                    first_pg = pg_n
                    first_nm = fn
        ts_iso = ""
        if first_nm:
            try:
                ts_iso = datetime.fromtimestamp((frames_dir / first_nm).stat().st_mtime).isoformat()
            except Exception:
                ts_iso = ""
        return cnt, ts_iso

    summaries: Dict[str, Dict[str, Any]] = {}
    snapshots: List[Tuple[Path, Dict[str, Any]]] = []
    if maps_dir.exists():
        for fp in sorted(maps_dir.glob("*_map.json")):
            meta = _extract_lightweight_snapshot_meta(fp)
            if meta is not None:
                snapshots.append((fp, meta))

    # Collect unique bundle_ids from SQLite projects
    bundle_meta: Dict[str, Dict[str, Any]] = {}
    try:
        for p in db.get_projects():
            bid = str(p.get("bundle_id") or "").strip()
            if not bid:
                continue
            entry = bundle_meta.setdefault(bid, {
                "bundle_id": bid,
                "bundle_name": str(p.get("bundle_name") or p.get("name") or bid),
                "parts_count": 0,
                "total_parts": int(p.get("total_parts") or 0),
                "total_files": 0,
                "total_lines": 0,
                "total_size_bytes": 0,
                "map_file_name": "",
            })
            entry["parts_count"] += 1
            entry["total_parts"] = max(entry["total_parts"], int(p.get("total_parts") or 0), int(p.get("part_number") or 0))
            entry["total_files"] += int(p.get("files_in_part") or p.get("declared_files_in_part") or len(p.get("codescan_index") or []))
            entry["total_lines"] += int(p.get("declared_lines") or p.get("declared_part_lines") or 0)
            entry["total_size_bytes"] += int(p.get("part_size_bytes") or p.get("declared_part_size_bytes") or round(float(p.get("part_size_kb") or 0.0) * 1024.0))
            p_mfn = str((p.get("part_header") or {}).get("map_file_name") or (p.get("p0_verification") or {}).get("map_file_name") or "").strip()
            if p_mfn and not entry["map_file_name"]:
                entry["map_file_name"] = p_mfn
    except Exception:
        pass

    def _score_snapshot_candidate(fp_c: Path, sd: Dict[str, Any], target_bid: str) -> Tuple[int, int, int, str]:
        """
        Ranks matching `_map.json` snapshots so an audited `strict_json` snapshot (e.g.
        `bundle_mockinsuranceprovideradapter_map.json`) ALWAYS beats an alphabetically-earlier
        empty `captured_pending_ocr` pre-OCR snapshot (`bundle_mockinsuranceprovideradapter_develop_map.json`).
        """
        pm = str(sd.get("parse_mode") or "").strip().lower()
        aud = sd.get("audit") if isinstance(sd.get("audit"), dict) else None
        stitched = int(sd.get("stitched_lines_count") or 0)
        tot_files = int(sd.get("total_project_files") or 0)
        exact_bid = 1 if str(sd.get("bundle_id") or "").strip().lower() == target_bid.strip().lower() else 0
        rank = 0
        if aud and aud.get("passed"):
            rank += 1000
        elif aud:
            rank += 400
        if pm == "strict_json":
            rank += 500
        elif pm == "captured_pending_ocr":
            rank -= 300
        if stitched > 0:
            rank += 250
        if tot_files > 0:
            rank += 100
        if exact_bid:
            rank += 75
        return (rank, stitched, tot_files, str(sd.get("captured_at") or ""))

    db_map_counts: Dict[str, Tuple[int, str]] = {}
    try:
        from services.session_db_manager import session_db_manager
        db_map_counts = session_db_manager.count_map_frames_by_bundle() or {}
    except Exception:
        db_map_counts = {}

    def _lookup_db_map_count(target_bid: str, target_bname: str, target_mfn: str) -> Tuple[int, str]:
        if target_bid in db_map_counts:
            return db_map_counts[target_bid]
        best_cnt, best_ts = 0, ""
        for k_bid, (k_cnt, k_ts) in db_map_counts.items():
            if any(_slugs_match(k_bid, c) for c in (target_bid, target_bname, target_mfn) if c):
                if k_cnt > best_cnt:
                    best_cnt, best_ts = k_cnt, k_ts
        return best_cnt, best_ts

    consumed_snapshot_paths: set[str] = set()
    consumed_map_files_low: set[str] = set()

    for bid, bm in bundle_meta.items():
        bname = bm["bundle_name"]
        matched_candidates: List[Tuple[Path, Dict[str, Any]]] = []
        for fp, sdata in snapshots:
            if any(
                _slugs_match(c, st)
                for c in (bid, bname, bm["map_file_name"]) if c
                for st in (sdata.get("bundle_id"), sdata.get("bundle_name"), sdata.get("map_file_name"), fp.stem) if st
            ):
                matched_candidates.append((fp, sdata))
                consumed_snapshot_paths.add(str(fp))
                smfn_c = str(sdata.get("map_file_name") or "").strip().lower()
                if smfn_c:
                    consumed_map_files_low.add(smfn_c)

        matched_snap: Optional[Dict[str, Any]] = None
        matched_fp: Optional[Path] = None
        if matched_candidates:
            matched_candidates.sort(
                key=lambda pair: _score_snapshot_candidate(pair[0], pair[1], bid),
                reverse=True,
            )
            matched_fp, matched_snap = matched_candidates[0]

        mfn = str(
            (matched_snap or {}).get("map_file_name")
            or bm["map_file_name"]
            or derive_bundle_map_filename(bname)
        )
        disk_cnt, disk_first_ts = _count_disk_frames_fast((bid, bname, mfn))
        db_cnt, db_first_ts = _lookup_db_map_count(bid, bname, mfn)
        snap_frames_cnt = int((matched_snap or {}).get("map_frames_count") or 0)
        frames_cnt = snap_frames_cnt if (matched_snap is not None and snap_frames_cnt > 0) else max(disk_cnt, db_cnt, snap_frames_cnt)
        frames_cnt = max(frames_cnt, db_cnt)
        map_bytes = int((matched_snap or {}).get("map_size_bytes") or (matched_snap or {}).get("file_size_bytes") or 0)

        snap_audit = matched_snap.get("audit") if isinstance(matched_snap, dict) and isinstance(matched_snap.get("audit"), dict) else None
        snap_gap_cnt = int((matched_snap or {}).get("gap_count") or 0)
        pre_gate_val = (matched_snap or {}).get("pre_ocr_gate_passed")
        already_hydrated_bundle = bool(bm["total_files"] > 0 and bm["parts_count"] > 0)
        summaries[bid] = {
            "bundle_id": bid,
            "bundle_name": str((matched_snap or {}).get("bundle_name") or bname),
            "map_file_name": mfn,
            "map_size_bytes": map_bytes,
            "map_size_kb": round(map_bytes / 1024.0, 1) if map_bytes > 0 else 0.0,
            "map_frames_captured": frames_cnt,
            "stitched_lines_count": int((matched_snap or {}).get("stitched_lines_count") or 0),
            "gap_count": snap_gap_cnt,
            "missing_lines_count": int((matched_snap or {}).get("missing_lines_count") or 0),
            "pre_ocr_gate_passed": bool(pre_gate_val if pre_gate_val is not None else (snap_gap_cnt == 0 and matched_snap is not None)),
            "ocr_blocked_by_gaps": bool((matched_snap or {}).get("ocr_blocked_by_gaps", False)),
            "total_parts": max(int((matched_snap or {}).get("total_parts") or 0), bm["total_parts"], bm["parts_count"]),
            "total_project_files": max(int((matched_snap or {}).get("total_project_files") or 0), bm["total_files"]),
            "total_lines": max(int((matched_snap or {}).get("total_lines") or 0), bm["total_lines"]),
            "total_chars": int((matched_snap or {}).get("total_chars") or 0),
            "total_size_bytes": max(int((matched_snap or {}).get("total_size_bytes") or 0), bm["total_size_bytes"]),
            "parse_mode": str((matched_snap or {}).get("parse_mode") or ("snapshot" if matched_snap else ("hydrated" if already_hydrated_bundle else ("frames_only" if frames_cnt > 0 else "pending")))),
            "has_snapshot": matched_snap is not None,
            "has_map_frames": frames_cnt > 0,
            "needs_reocr": bool(matched_snap is None and frames_cnt > 0 and not already_hydrated_bundle),
            "audit": snap_audit,
            "captured_at": str((matched_snap or {}).get("captured_at") or disk_first_ts or db_first_ts),
        }

    # Include standalone snapshots whose bundle_id isn't yet in SQLite (skip alias snapshots already consumed above!)
    # Group standalone snapshots by map_file_name so aliases don't create duplicate sidebar cards.
    standalone_best: Dict[str, Tuple[Path, Dict[str, Any]]] = {}
    for fp, sdata in snapshots:
        if str(fp) in consumed_snapshot_paths:
            continue
        smfn_low = str(sdata.get("map_file_name") or "").strip().lower()
        if smfn_low and smfn_low in consumed_map_files_low:
            continue
        sbid = str(sdata.get("bundle_id") or fp.stem.replace("_map", "")).strip()
        if not sbid or sbid in summaries:
            continue
        dedup_k = smfn_low or sbid.lower()
        prev = standalone_best.get(dedup_k)
        if prev is None or _score_snapshot_candidate(fp, sdata, sbid) > _score_snapshot_candidate(prev[0], prev[1], str(prev[1].get("bundle_id") or "")):
            standalone_best[dedup_k] = (fp, sdata)

    for fp, sdata in standalone_best.values():
        sbid = str(sdata.get("bundle_id") or fp.stem.replace("_map", "")).strip()
        if sbid and sbid not in summaries:
            sbname = str(sdata.get("bundle_name") or sbid)
            smfn = str(sdata.get("map_file_name") or derive_bundle_map_filename(sbname))
            disk_cnt, _ = _count_disk_frames_fast((sbid, sbname, smfn))
            frames_cnt = max(disk_cnt, int(sdata.get("map_frames_count") or 0))
            map_bytes = int(sdata.get("map_size_bytes") or sdata.get("file_size_bytes") or 0)
            summaries[sbid] = {
                "bundle_id": sbid,
                "bundle_name": sbname,
                "map_file_name": smfn,
                "map_size_bytes": map_bytes,
                "map_size_kb": round(map_bytes / 1024.0, 1) if map_bytes > 0 else 0.0,
                "map_frames_captured": frames_cnt,
                "stitched_lines_count": int(sdata.get("stitched_lines_count") or 0),
                "total_parts": int(sdata.get("total_parts") or 0),
                "total_project_files": int(sdata.get("total_project_files") or 0),
                "total_lines": int(sdata.get("total_lines") or 0),
                "total_chars": int(sdata.get("total_chars") or 0),
                "total_size_bytes": int(sdata.get("total_size_bytes") or 0),
                "parse_mode": str(sdata.get("parse_mode") or "snapshot"),
                "has_snapshot": True,
                "has_map_frames": frames_cnt > 0,
                "needs_reocr": False,
                "audit": sdata.get("audit") if isinstance(sdata, dict) else None,
                "captured_at": str(sdata.get("captured_at") or ""),
            }
    # Overlay active session's live in-memory map capture progress so Web UI & Monitor show exact real-time counts
    if live_bms_overlay and str(live_bms_overlay.get("bundle_id") or "").strip():
        lbid = str(live_bms_overlay["bundle_id"]).strip()
        lbname = str(live_bms_overlay.get("bundle_name") or mp_live_state.get("base_prefix") or lbid).strip()
        lmfn = str(live_bms_overlay.get("map_file_name") or mp_live_state.get("map_file_name") or derive_bundle_map_filename(lbname)).strip()
        l_frames = int(live_bms_overlay.get("map_frames_captured") or len(live_bms_overlay.get("map_frames") or []))
        if live_bms_active or lbid not in summaries:
            existing_sum = summaries.get(lbid, {})
            summaries[lbid] = {
                **existing_sum,
                "bundle_id": lbid,
                "bundle_name": lbname,
                "map_file_name": lmfn,
                "map_size_bytes": int(existing_sum.get("map_size_bytes") or 0),
                "map_size_kb": float(existing_sum.get("map_size_kb") or 0.0),
                "map_frames_captured": l_frames if live_bms_active else max(l_frames, int(existing_sum.get("map_frames_captured") or 0)),
                "stitched_lines_count": int(existing_sum.get("stitched_lines_count") or 0),
                "total_parts": max(int(live_bms_overlay.get("total_parts") or 0), int(existing_sum.get("total_parts") or 0)),
                "total_project_files": int(existing_sum.get("total_project_files") or 0),
                "total_lines": int(existing_sum.get("total_lines") or 0),
                "total_chars": int(existing_sum.get("total_chars") or 0),
                "total_size_bytes": int(existing_sum.get("total_size_bytes") or 0),
                "parse_mode": "capturing_live" if live_bms_active else str(existing_sum.get("parse_mode") or "frames_only"),
                "has_snapshot": bool(existing_sum.get("has_snapshot", False)),
                "has_map_frames": l_frames > 0 or bool(existing_sum.get("has_map_frames", False)),
                "live_capturing": live_bms_active,
                "map_eof_total_lines": int(live_bms_overlay.get("map_eof_total_lines") or existing_sum.get("map_eof_total_lines") or 0),
                "needs_reocr": False if live_bms_active else bool(existing_sum.get("needs_reocr", False)),
                "audit": existing_sum.get("audit"),
                "captured_at": str(live_bms_overlay.get("captured_at") or existing_sum.get("captured_at") or ""),
            }

    _SUMMARIES_CACHE["key"] = cache_key
    _SUMMARIES_CACHE["ts"] = _t.monotonic()
    _SUMMARIES_CACHE["data"] = json.loads(json.dumps(summaries))
    return summaries
