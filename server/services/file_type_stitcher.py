r"""
File-Type-Specific OCR Line Stitcher & Part Target Assurance Engine
(`server/services/file_type_stitcher.py`).

Used in Group G4 (`part_ocr_reproduction`) after G3 captures all verified 0-gap frames:
  1. Maps every line number `1..EOF` in a part's OCR'd markdown to its exact embedded
     file path and file type using live `### N. \`path\`` headings,
     `<!-- CODESCAN_FILE_START ... -->` / `<!-- CODESCAN_FILE_END -->` tags, fenced
     code-block languages, and `_map.md` hydrated `directoryStructure` / `code_scan_index`.
  2. Stitches and normalizes each line specifically according to its resolved file type
     (`map_json`, `typescript`, `javascript`, `json`, `css`, `python`, `sql`, `html_xml`,
     `yaml`, `env_config`, `shell`, `markdown`) while preserving exact indentation and
     recording per-file-type telemetry.
  3. Runs a deterministic Part Target Assurance check verifying 0-gap line coverage across
     `1..target_total_lines` (Offline-overlay aware) and file-marker parity against `_map.md`
     so each part is completed once with its target fully assured.
"""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

_FENCE_OPEN_RE = re.compile(r"^\s*`{3,}\s*([A-Za-z0-9_+#.-]*)\s*$")
_FENCE_CLOSE_RE = re.compile(r"^\s*`{3,}\s*$")
_BROKEN_FENCE_RE = re.compile(r"^(\s*)[`'\u2018\u2019\u2032~]{2,6}(\s*[A-Za-z0-9_+#.-]*\s*)$")
_BROKEN_CLOSE_FENCE_RE = re.compile(r"^\s*(?:`{2,6}|['\u2018\u2019\u2032]{3,6}|~{3,6})\s*$")
_FAINT_OPEN_FENCE_LANG_RE = re.compile(
    r"^(\s*)(?:`{1,4}|[\s`'*'\u2018\u2019\u2032\"\-.,~]{0,5})"
    r"(typescript|tsx|ts|mts|cts|javascript|jsx|js|mjs|cjs|jsonc|json|css|scss|sass|less|"
    r"html|htm|xml|svg|markdown|mdx|md|yaml|yml|sql|sh|bash|zsh|shell|powershell|pwsh|ps1|"
    r"bat|cmd|python|py|text|plaintext|txt|env|dotenv|ini|toml|cfg|conf|properties|"
    r"ignore|gitignore|prettierignore|dockerignore|dockerfile|makefile|vue|svelte|"
    r"graphql|gql|prisma|proto|tf|hcl|cs|csharp|java|go|rust|rs|rb|php|c|cpp|csv|tsv)\s*$",
    re.IGNORECASE,
)

_FULLWIDTH_BASIC_TRANS = str.maketrans({
    "\uff1a": ":",
    "\uff0c": ",",
    "\uff1b": ";",
    "\uff08": "(",
    "\uff09": ")",
    "\uff3b": "[",
    "\uff3d": "]",
    "\uff5b": "{",
    "\uff5d": "}",
    "\uff1d": "=",
    "\uff1c": "<",
    "\uff1e": ">",
    "\u201c": '"',
    "\u201d": '"',
    "\u2018": "'",
    "\u2019": "'",
    "\u2032": "`",
})

_SQL_MERGED_RULES: List[Tuple[str, re.Pattern, str, str]] = [
    ("SQL_NOT_NULL", re.compile(r"\bNOTNULL\b"), "NOT NULL", "Split merged SQL 'NOTNULL' -> 'NOT NULL'"),
    ("SQL_ON_CONFLICT", re.compile(r"\bONCONFLICT\("), "ON CONFLICT(", "Split merged SQL 'ONCONFLICT(' -> 'ON CONFLICT('"),
    ("SQL_PRIMARY_KEY", re.compile(r"\bPRIMARYKEY\b"), "PRIMARY KEY", "Split merged SQL 'PRIMARYKEY' -> 'PRIMARY KEY'"),
    ("SQL_FOREIGN_KEY", re.compile(r"\bFOREIGNKEY\b"), "FOREIGN KEY", "Split merged SQL 'FOREIGNKEY' -> 'FOREIGN KEY'"),
    ("SQL_IF_NOT_EXISTS", re.compile(r"\bIFNOTEXISTS\b"), "IF NOT EXISTS", "Split merged SQL 'IFNOTEXISTS' -> 'IF NOT EXISTS'"),
    ("SQL_ORDER_BY", re.compile(r"\bORDERBY\b"), "ORDER BY", "Split merged SQL 'ORDERBY' -> 'ORDER BY'"),
    ("SQL_GROUP_BY", re.compile(r"\bGROUPBY\b"), "GROUP BY", "Split merged SQL 'GROUPBY' -> 'GROUP BY'"),
    ("SQL_LEFT_JOIN", re.compile(r"\bLEFTJOIN\b"), "LEFT JOIN", "Split merged SQL 'LEFTJOIN' -> 'LEFT JOIN'"),
    ("SQL_INNER_JOIN", re.compile(r"\bINNERJOIN\b"), "INNER JOIN", "Split merged SQL 'INNERJOIN' -> 'INNER JOIN'"),
    ("SQL_CREATE_TABLE", re.compile(r"\bCREATETABLE\b"), "CREATE TABLE", "Split merged SQL 'CREATETABLE' -> 'CREATE TABLE'"),
]

_PY_MERGED_RULES: List[Tuple[str, re.Pattern, str, str]] = [
    ("PY_RETURN_NONE", re.compile(r"\breturnNone\b"), "return None", "Split merged Python 'returnNone' -> 'return None'"),
    ("PY_RETURN_TRUE", re.compile(r"\breturnTrue\b"), "return True", "Split merged Python 'returnTrue' -> 'return True'"),
    ("PY_RETURN_FALSE", re.compile(r"\breturnFalse\b"), "return False", "Split merged Python 'returnFalse' -> 'return False'"),
    ("PY_IS_NONE", re.compile(r"\bisNone\b"), "is None", "Split merged Python 'isNone' -> 'is None'"),
    ("PY_IS_NOT_NONE", re.compile(r"\bisnotNone\b"), "is not None", "Split merged Python 'isnotNone' -> 'is not None'"),
    ("PY_ASYNC_DEF", re.compile(r"\basyncdef\b"), "async def", "Split merged Python 'asyncdef' -> 'async def'"),
]

_EXT_TO_FILE_TYPE: Dict[str, str] = {
    ".ts": "typescript",
    ".tsx": "typescript",
    ".mts": "typescript",
    ".cts": "typescript",
    ".js": "javascript",
    ".jsx": "javascript",
    ".mjs": "javascript",
    ".cjs": "javascript",
    ".json": "json",
    ".jsonc": "json",
    ".css": "css",
    ".scss": "css",
    ".sass": "css",
    ".less": "css",
    ".py": "python",
    ".pyi": "python",
    ".sql": "sql",
    ".html": "html_xml",
    ".htm": "html_xml",
    ".xml": "html_xml",
    ".svg": "html_xml",
    ".yml": "yaml",
    ".yaml": "yaml",
    ".env": "env_config",
    ".properties": "env_config",
    ".ini": "env_config",
    ".toml": "env_config",
    ".cfg": "env_config",
    ".sh": "shell",
    ".bash": "shell",
    ".zsh": "shell",
    ".ps1": "shell",
    ".pwsh": "shell",
    ".bat": "shell",
    ".cmd": "shell",
    ".md": "markdown",
    ".markdown": "markdown",
    ".mdx": "markdown",
    ".prettierignore": "env_config",
    ".gitignore": "env_config",
    ".dockerignore": "env_config",
    ".eslintignore": "env_config",
    ".npmrc": "env_config",
    ".yarnrc": "env_config",
    ".editorconfig": "env_config",
    ".prettierrc": "json",
    ".eslintrc": "json",
    ".babelrc": "json",
    ".txt": "text",
    ".csv": "text",
    ".tsv": "text",
}

_DOTFILE_TO_FILE_TYPE: Dict[str, Tuple[str, str]] = {
    ".prettierignore": ("env_config", ".prettierignore"),
    ".gitignore": ("env_config", ".gitignore"),
    ".dockerignore": ("env_config", ".dockerignore"),
    ".eslintignore": ("env_config", ".eslintignore"),
    ".npmrc": ("env_config", ".npmrc"),
    ".yarnrc": ("env_config", ".yarnrc"),
    ".editorconfig": ("env_config", ".editorconfig"),
    ".prettierrc": ("json", ".prettierrc"),
    ".eslintrc": ("json", ".eslintrc"),
    ".babelrc": ("json", ".babelrc"),
    "dockerfile": ("shell", ".dockerfile"),
    "makefile": ("shell", ".makefile"),
}

_EXT_TO_CANONICAL_FENCE_LANG: Dict[str, str] = {
    ".ts": "ts",
    ".mts": "ts",
    ".cts": "ts",
    ".tsx": "tsx",
    ".js": "js",
    ".mjs": "js",
    ".cjs": "js",
    ".jsx": "jsx",
    ".json": "json",
    ".jsonc": "jsonc",
    ".css": "css",
    ".scss": "scss",
    ".sass": "sass",
    ".less": "less",
    ".py": "python",
    ".pyi": "python",
    ".sql": "sql",
    ".html": "html",
    ".htm": "html",
    ".xml": "xml",
    ".svg": "xml",
    ".yml": "yaml",
    ".yaml": "yaml",
    ".ps1": "powershell",
    ".pwsh": "powershell",
    ".sh": "bash",
    ".bash": "bash",
    ".zsh": "bash",
    ".bat": "bat",
    ".cmd": "bat",
    ".md": "markdown",
    ".mdx": "mdx",
    ".env": "env",
    ".ini": "ini",
    ".toml": "toml",
}

_LANG_TO_FILE_TYPE_AND_EXT: Dict[str, Tuple[str, str]] = {
    "ts": ("typescript", ".ts"),
    "typescript": ("typescript", ".ts"),
    "tsx": ("typescript", ".tsx"),
    "js": ("javascript", ".js"),
    "javascript": ("javascript", ".js"),
    "jsx": ("javascript", ".jsx"),
    "json": ("json", ".json"),
    "jsonc": ("json", ".json"),
    "css": ("css", ".css"),
    "scss": ("css", ".scss"),
    "less": ("css", ".less"),
    "py": ("python", ".py"),
    "python": ("python", ".py"),
    "sql": ("sql", ".sql"),
    "html": ("html_xml", ".html"),
    "xml": ("html_xml", ".xml"),
    "svg": ("html_xml", ".svg"),
    "yml": ("yaml", ".yml"),
    "yaml": ("yaml", ".yaml"),
    "env": ("env_config", ".env"),
    "dotenv": ("env_config", ".env"),
    "ini": ("env_config", ".ini"),
    "toml": ("env_config", ".toml"),
    "sh": ("shell", ".sh"),
    "bash": ("shell", ".sh"),
    "powershell": ("shell", ".ps1"),
    "ps1": ("shell", ".ps1"),
    "md": ("markdown", ".md"),
    "markdown": ("markdown", ".md"),
}


def _line_val_to_text(val: Any) -> str:
    if isinstance(val, dict):
        return str(val.get("text") or "")
    if hasattr(val, "text"):
        return str(getattr(val, "text") or "")
    return str(val or "")


def classify_file_type(
    file_path: str = "",
    declared_type: str = "",
    fence_lang: str = "",
    *,
    is_map_file: bool = False,
) -> Tuple[str, str]:
    """
    Returns `(canonical_file_type, normalized_ext)` for a given path, declared
    CODESCAN `type`, or fenced language tag.
    """
    fp_clean = str(file_path or "").strip()
    if is_map_file or fp_clean.lower().endswith("_map.md"):
        return "map_json", ".json"

    name_low = Path(fp_clean).name.lower() if fp_clean else ""
    if name_low == ".env" or name_low.startswith(".env."):
        return "env_config", ".env"
    if name_low in _DOTFILE_TO_FILE_TYPE:
        return _DOTFILE_TO_FILE_TYPE[name_low]

    ext = Path(fp_clean).suffix.lower() if fp_clean else ""
    if not ext and declared_type:
        dt_clean = str(declared_type or "").strip().lower()
        if dt_clean.startswith("."):
            ext = dt_clean
        elif dt_clean in _LANG_TO_FILE_TYPE_AND_EXT:
            return _LANG_TO_FILE_TYPE_AND_EXT[dt_clean]
        elif f".{dt_clean}" in _EXT_TO_FILE_TYPE:
            ext = f".{dt_clean}"

    if ext in _EXT_TO_FILE_TYPE:
        return _EXT_TO_FILE_TYPE[ext], ext

    fl_clean = str(fence_lang or "").strip().lower()
    if fl_clean in _LANG_TO_FILE_TYPE_AND_EXT:
        return _LANG_TO_FILE_TYPE_AND_EXT[fl_clean]

    return "text", ext or ".txt"


def resolve_line_file_type_map(
    lines_by_num: Dict[int, Any],
    *,
    project: Optional[Dict[str, Any]] = None,
    is_map_file: bool = False,
) -> Dict[int, Dict[str, Any]]:
    """
    Maps every line number in `lines_by_num` to its exact file context:
      `{file_type, ext, file_path, is_wrapper_line, is_fence_line, source}`
    Combines live markdown headings & CODESCAN markers with `_map.md` hydrated
    `codescan_index` / `directory_structure` line ranges as fallback.
    """
    from dag_nodes.markdown_tag_parser_node import (
        CODESCAN_END_RESILIENT_RE,
        CODESCAN_START_RESILIENT_RE,
        parse_codescan_start_attributes,
        parse_file_heading_line,
    )

    proj = project if isinstance(project, dict) else {}
    proj_fn = str(proj.get("part_file_name") or proj.get("name") or "").strip()
    eff_is_map = bool(is_map_file or proj_fn.lower().endswith("_map.md"))

    # Pre-index `_map.md` hydrated line ranges (`codescan_index` & `directory_structure.file_ranges`)
    hydrated_ranges: List[Tuple[int, int, str, str, str]] = []
    for idx_entry in (proj.get("codescan_index") or []):
        if not isinstance(idx_entry, dict):
            continue
        sl = int(idx_entry.get("start_line") or idx_entry.get("startLine") or 0)
        el = int(idx_entry.get("end_line") or idx_entry.get("endLine") or 0)
        ep = str(idx_entry.get("path") or idx_entry.get("file_path") or "").strip()
        et = str(idx_entry.get("type") or "").strip()
        if sl > 0 and el >= sl and ep:
            ft, ex = classify_file_type(ep, et)
            hydrated_ranges.append((sl, el, ep, ft, ex))

    dir_struct = proj.get("directory_structure")
    if isinstance(dir_struct, dict):
        for fr in (dir_struct.get("file_ranges") or []):
            if not isinstance(fr, dict):
                continue
            sl = int(fr.get("start_line") or fr.get("startLine") or 0)
            el = int(fr.get("end_line") or fr.get("endLine") or 0)
            ep = str(fr.get("path") or fr.get("name") or "").strip()
            if sl > 0 and el >= sl and ep:
                ft, ex = classify_file_type(ep)
                hydrated_ranges.append((sl, el, ep, ft, ex))

    def _lookup_hydrated(ln_num: int) -> Optional[Tuple[str, str, str]]:
        for sl, el, ep, ft, ex in hydrated_ranges:
            if sl <= ln_num <= el:
                return ep, ft, ex
        return None

    sorted_lns = sorted(int(k) for k in lines_by_num.keys() if int(k) > 0)
    line_map: Dict[int, Dict[str, Any]] = {}

    in_map_block = eff_is_map
    pending_heading_path = ""
    active_file_path = ""
    active_file_type = "map_json" if eff_is_map else "markdown"
    active_ext = ".json" if eff_is_map else ".md"
    in_file_block = False
    just_saw_codescan_start = False
    in_code_fence = False
    fence_file_type = ""
    fence_ext = ""

    for ln_idx, ln in enumerate(sorted_lns):
        txt = _line_val_to_text(lines_by_num[ln])
        s = txt.strip()
        low_ns = re.sub(r"\s+", "", s.lower())
        next_s = _line_val_to_text(lines_by_num[sorted_lns[ln_idx + 1]]).strip() if (ln_idx + 1) < len(sorted_lns) else ""

        # Consolidated _map.md markers
        if "codescan_map_start" in low_ns:
            in_map_block = True
            line_map[ln] = {
                "file_type": "markdown",
                "ext": ".md",
                "file_path": proj_fn or "_map.md",
                "is_wrapper_line": True,
                "is_fence_line": False,
                "source": "map_marker",
            }
            continue
        if "codescan_map_end" in low_ns:
            in_map_block = False
            line_map[ln] = {
                "file_type": "markdown",
                "ext": ".md",
                "file_path": proj_fn or "_map.md",
                "is_wrapper_line": True,
                "is_fence_line": False,
                "source": "map_marker",
            }
            continue

        if in_map_block:
            is_fence = bool(_FENCE_OPEN_RE.match(s) or _FENCE_CLOSE_RE.match(s))
            line_map[ln] = {
                "file_type": "markdown" if is_fence else "map_json",
                "ext": ".md" if is_fence else ".json",
                "file_path": proj_fn or "_map.md",
                "is_wrapper_line": False,
                "is_fence_line": is_fence,
                "source": "map_block",
            }
            continue

        # File heading (`### N. \`path/to/file.ext\``) — never match headings inside an open file block
        # (especially embedded `.md` files containing numbered headings like `### 1. Step One`)!
        if not in_file_block:
            hdr = parse_file_heading_line(s)
            if hdr and hdr.get("path"):
                pending_heading_path = str(hdr["path"]).strip()
                line_map[ln] = {
                    "file_type": "markdown",
                    "ext": ".md",
                    "file_path": pending_heading_path,
                    "is_wrapper_line": True,
                    "is_fence_line": False,
                    "source": "file_heading",
                }
                continue

        # CODESCAN_FILE_START marker
        if CODESCAN_START_RESILIENT_RE.search(s):
            attrs = parse_codescan_start_attributes(s, fallback_path=pending_heading_path)
            active_file_path = str(attrs.get("path") or pending_heading_path or "").strip()
            active_file_type, active_ext = classify_file_type(
                active_file_path,
                declared_type=str(attrs.get("type") or ""),
            )
            in_file_block = True
            just_saw_codescan_start = True
            in_code_fence = False
            pending_heading_path = ""
            line_map[ln] = {
                "file_type": "markdown",
                "ext": ".md",
                "file_path": active_file_path,
                "is_wrapper_line": True,
                "is_fence_line": False,
                "source": "codescan_start",
            }
            continue

        # CODESCAN_FILE_END marker
        if CODESCAN_END_RESILIENT_RE.search(s):
            closed_path = active_file_path
            in_file_block = False
            just_saw_codescan_start = False
            in_code_fence = False
            fence_file_type = ""
            fence_ext = ""
            active_file_path = ""
            active_file_type = "markdown"
            active_ext = ".md"
            line_map[ln] = {
                "file_type": "markdown",
                "ext": ".md",
                "file_path": closed_path,
                "is_wrapper_line": True,
                "is_fence_line": False,
                "source": "codescan_end",
            }
            continue

        # Fenced code block delimiter (```lang, ```, OR Teams Dark Mode low-contrast opening fence like `'json` / `json` right after CODESCAN_FILE_START,
        # OR broken closing fence like `'''` / `~~~` right before CODESCAN_FILE_END).
        # Inside embedded `.md` files (`active_file_type == "markdown"`), preserve nested code fences verbatim:
        # only treat the line right after CODESCAN_FILE_START as outer open fence and the line right before
        # CODESCAN_FILE_END as outer close fence!
        is_inner_md_body = bool(
            in_file_block
            and active_file_type == "markdown"
            and in_code_fence
            and not CODESCAN_END_RESILIENT_RE.search(next_s)
        )
        m_f = None if is_inner_md_body else (_FENCE_OPEN_RE.match(s) or _BROKEN_FENCE_RE.match(s))
        m_faint_open = (
            _FAINT_OPEN_FENCE_LANG_RE.match(s)
            if (not is_inner_md_body and not m_f and just_saw_codescan_start and in_file_block and not in_code_fence)
            else None
        )
        is_broken_close_before_end = bool(
            not is_inner_md_body
            and not m_f
            and not m_faint_open
            and in_file_block
            and in_code_fence
            and _BROKEN_CLOSE_FENCE_RE.match(s)
            and CODESCAN_END_RESILIENT_RE.search(next_s)
        )
        if m_f or m_faint_open or is_broken_close_before_end:
            just_saw_codescan_start = False
            if m_faint_open:
                lang_tok = (m_faint_open.group(2) or "").strip().lower()
            elif m_f:
                lang_tok = (m_f.group(1) if len(m_f.groups()) == 1 else m_f.group(2)).strip().lower()
            else:
                lang_tok = ""
            if not in_code_fence and not is_broken_close_before_end:
                in_code_fence = True
                if lang_tok and not active_file_path:
                    fence_file_type, fence_ext = classify_file_type("", "", lang_tok)
                elif lang_tok and active_file_type in ("text", "markdown"):
                    fence_file_type, fence_ext = classify_file_type(active_file_path, "", lang_tok)
                else:
                    fence_file_type, fence_ext = active_file_type, active_ext
                expected_lang = lang_tok or _EXT_TO_CANONICAL_FENCE_LANG.get(active_ext, "")
            else:
                in_code_fence = False
                fence_file_type = ""
                fence_ext = ""
                expected_lang = ""
            line_map[ln] = {
                "file_type": "markdown",
                "ext": ".md",
                "file_path": active_file_path,
                "is_wrapper_line": False,
                "is_fence_line": True,
                "fence_kind": "close" if (not in_code_fence) else "open",
                "expected_fence_lang": expected_lang,
                "source": "code_fence_faint" if (m_faint_open or is_broken_close_before_end) else "code_fence",
            }
            continue

        just_saw_codescan_start = False

        # Regular content line
        if in_file_block and active_file_path:
            ft_out = fence_file_type or active_file_type
            ex_out = fence_ext or active_ext
            line_map[ln] = {
                "file_type": ft_out,
                "ext": ex_out,
                "file_path": active_file_path,
                "is_wrapper_line": False,
                "is_fence_line": False,
                "source": "codescan_block",
            }
            continue

        if in_code_fence and fence_file_type:
            line_map[ln] = {
                "file_type": fence_file_type,
                "ext": fence_ext,
                "file_path": pending_heading_path or active_file_path,
                "is_wrapper_line": False,
                "is_fence_line": False,
                "source": "code_fence_body",
            }
            continue

        # Fallback to `_map.md` hydrated line ranges if live tag was degraded
        hyd = _lookup_hydrated(ln)
        if hyd is not None:
            h_path, h_ft, h_ex = hyd
            line_map[ln] = {
                "file_type": h_ft,
                "ext": h_ex,
                "file_path": h_path,
                "is_wrapper_line": False,
                "is_fence_line": False,
                "source": "map_hydrated_range",
            }
            continue

        line_map[ln] = {
            "file_type": "markdown",
            "ext": ".md",
            "file_path": "",
            "is_wrapper_line": False,
            "is_fence_line": False,
            "source": "markdown_default",
        }

    return line_map


def stitch_and_normalize_line_for_file_type(
    line_text: str,
    *,
    file_type: str,
    ext: str = "",
    is_wrapper_line: bool = False,
    is_fence_line: bool = False,
    fence_kind: str = "",
    expected_fence_lang: str = "",
) -> Tuple[str, List[Dict[str, Any]]]:
    """
    Applies safe, deterministic, file-type-specific OCR line normalization while strictly
    preserving leading indentation and blank lines.
    """
    if not line_text or not line_text.strip():
        return line_text, []

    cur = line_text
    fixes: List[Dict[str, Any]] = []

    def _rec(rule_id: str, new_val: str, desc: str) -> None:
        nonlocal cur
        if new_val != cur:
            fixes.append({
                "rule_id": rule_id,
                "file_type": file_type,
                "before": cur,
                "after": new_val,
                "description": desc,
            })
            cur = new_val

    if is_fence_line:
        if _FENCE_OPEN_RE.match(cur.strip()):
            return cur, fixes
        m_bf = _BROKEN_FENCE_RE.match(cur)
        if m_bf:
            _rec("FENCE_BACKTICK_REPAIR", f"{m_bf.group(1)}```{m_bf.group(2).strip()}", "Normalized OCR code fence backticks")
            return cur, fixes
        m_fl = _FAINT_OPEN_FENCE_LANG_RE.match(cur)
        if m_fl:
            lang_clean = (m_fl.group(2) or expected_fence_lang or "").strip().lower()
            _rec("FENCE_FAINT_OPEN_REPAIR", f"```{lang_clean}", f"Restored low-contrast dark-mode opening code fence ```{lang_clean}")
            return cur, fixes
        if fence_kind == "close" or _BROKEN_CLOSE_FENCE_RE.match(cur):
            _rec("FENCE_FAINT_CLOSE_REPAIR", "```", "Restored low-contrast dark-mode closing code fence ```")
            return cur, fixes
        return cur, fixes

    if is_wrapper_line:
        # Repair common OCR glitches on CODESCAN wrapper lines without touching path case
        t_fix = cur.translate(_FULLWIDTH_BASIC_TRANS)
        t_fix = t_fix.replace("\u2192", "-->").replace("\u2014>", "-->").replace("\u2013>", "-->")
        t_fix = re.sub(r"\bpatth\s*=", "path=", t_fix, flags=re.IGNORECASE)
        if re.search(r"CODESCAN_(?:FILE|MAP)_(?:START|END)", t_fix, flags=re.IGNORECASE):
            t_fix = re.sub(r"\s*-+\s*>\s*$", " -->", t_fix)
        _rec("WRAPPER_CODESCAN_NORMALIZE", t_fix, "Normalized CODESCAN markdown wrapper tag")
        return cur, fixes

    if file_type == "map_json":
        from services.map_ocr_engine import canonicalize_map_line
        indent_m = re.match(r"^(\s*)", cur)
        indent_str = indent_m.group(1) if indent_m else ""
        canon = canonicalize_map_line(
            cur,
            indent_prefix=indent_str,
            allow_close_unterminated=False,
        )
        _rec("MAP_JSON_CANONICALIZE", canon, "Canonicalized consolidated _map.md JSON line")
        return cur, fixes

    if file_type in ("typescript", "javascript", "css", "json"):
        from services.ocr_post_processor import auto_resolve_ocr_line
        eff_ext = ext or (".ts" if file_type == "typescript" else (".js" if file_type == "javascript" else (".css" if file_type == "css" else ".json")))
        if file_type == "json" and any(ord(ch) > 127 for ch in cur):
            _rec("JSON_FULLWIDTH_CLEAN", cur.translate(_FULLWIDTH_BASIC_TRANS), "Normalized fullwidth punctuation in JSON")
        resolved, sub_fixes = auto_resolve_ocr_line(cur, ext=eff_ext)
        if resolved != cur:
            cur = resolved
            for sf in sub_fixes:
                fixes.append({
                    "rule_id": sf.get("rule_id", "POST_PROC"),
                    "file_type": file_type,
                    "before": sf.get("before", ""),
                    "after": sf.get("after", ""),
                    "description": sf.get("description", ""),
                })
        return cur, fixes

    if file_type == "python":
        if any(ord(ch) > 127 for ch in cur):
            _rec("PY_FULLWIDTH_CLEAN", cur.translate(_FULLWIDTH_BASIC_TRANS), "Normalized fullwidth punctuation in Python line")
        for rid, pat, repl, desc in _PY_MERGED_RULES:
            if pat.search(cur):
                _rec(rid, pat.sub(repl, cur), desc)
        return cur, fixes

    if file_type == "sql":
        if any(ord(ch) > 127 for ch in cur):
            _rec("SQL_FULLWIDTH_CLEAN", cur.translate(_FULLWIDTH_BASIC_TRANS), "Normalized fullwidth punctuation in SQL line")
        for rid, pat, repl, desc in _SQL_MERGED_RULES:
            if pat.search(cur):
                _rec(rid, pat.sub(repl, cur), desc)
        return cur, fixes

    if file_type == "html_xml":
        if any(ord(ch) > 127 for ch in cur):
            _rec("HTML_FULLWIDTH_CLEAN", cur.translate(_FULLWIDTH_BASIC_TRANS), "Normalized fullwidth tags/quotes in HTML/XML line")
        _rec("HTML_CLOSING_TAG_SPACE", re.sub(r"<\s+/\s*([A-Za-z][\w:-]*)\s*>", r"</\1>", cur), "Fixed stray space in HTML/XML closing tag")
        return cur, fixes

    if file_type == "yaml":
        if any(ord(ch) > 127 for ch in cur):
            _rec("YAML_FULLWIDTH_CLEAN", cur.translate(_FULLWIDTH_BASIC_TRANS), "Normalized fullwidth punctuation in YAML line")
        return cur, fixes

    if file_type == "env_config":
        if any(ord(ch) > 127 for ch in cur):
            _rec("ENV_FULLWIDTH_CLEAN", cur.translate(_FULLWIDTH_BASIC_TRANS), "Normalized fullwidth punctuation in config/.env line")
        return cur, fixes

    if file_type == "shell":
        if any(ord(ch) > 127 for ch in cur):
            _rec("SHELL_FULLWIDTH_CLEAN", cur.translate(_FULLWIDTH_BASIC_TRANS), "Normalized fullwidth punctuation in shell/PowerShell line")
        return cur, fixes

    # Markdown / plain text: only strip unambiguous fullwidth CJK leaks
    if any(ord(ch) > 127 for ch in cur):
        t_clean = cur.replace("\uff0c", ",").replace("\uff1a", ":").replace("\u2032", "`")
        _rec("TEXT_FULLWIDTH_LEAK", t_clean, f"Normalized fullwidth OCR leak in {file_type} line")
    return cur, fixes


def stitch_and_normalize_lines_by_file_type(
    document_lines_map: Dict[int, Any],
    *,
    project: Optional[Dict[str, Any]] = None,
    is_map_file: bool = False,
) -> Dict[str, Any]:
    """
    Runs file-type-specific stitching and normalization across all lines in
    `document_lines_map` in-place (preserving `MasterLine` / metadata wrappers)
    and returns a structured per-file-type telemetry report.
    """
    from services import state

    line_map = resolve_line_file_type_map(
        document_lines_map,
        project=project,
        is_map_file=is_map_file,
    )

    type_line_counts: Counter[str] = Counter()
    type_fix_counts: Counter[str] = Counter()
    distinct_paths: set[str] = set()
    lines_modified = 0
    total_fixes = 0
    sample_fixes: List[Dict[str, Any]] = []

    for ln in sorted(line_map.keys()):
        ctx = line_map[ln]
        ft = str(ctx.get("file_type") or "markdown")
        ext = str(ctx.get("ext") or "")
        fp = str(ctx.get("file_path") or "")
        is_wrap = bool(ctx.get("is_wrapper_line"))
        is_fence = bool(ctx.get("is_fence_line"))

        type_line_counts[ft] += 1
        if fp:
            distinct_paths.add(fp)

        raw_val = document_lines_map.get(ln)
        raw_txt = _line_val_to_text(raw_val)
        new_txt, line_fixes = stitch_and_normalize_line_for_file_type(
            raw_txt,
            file_type=ft,
            ext=ext,
            is_wrapper_line=is_wrap,
            is_fence_line=is_fence,
            fence_kind=str(ctx.get("fence_kind") or ""),
            expected_fence_lang=str(ctx.get("expected_fence_lang") or ""),
        )

        # Preserve MasterLine or dict metadata while tagging resolved file_type & file_path
        if hasattr(raw_val, "meta"):
            meta = dict(getattr(raw_val, "meta") or {})
            meta["file_type"] = ft
            if fp:
                meta["file_path"] = fp
            if line_fixes:
                meta["file_type_fixes"] = [f["rule_id"] for f in line_fixes]
            if new_txt != raw_txt:
                document_lines_map[ln] = state.MasterLine(new_txt, **meta)
            else:
                raw_val.meta.update(meta)
        elif isinstance(raw_val, dict):
            raw_val["text"] = new_txt
            raw_val["file_type"] = ft
            if fp:
                raw_val["file_path"] = fp
            if line_fixes:
                raw_val["file_type_fixes"] = [f["rule_id"] for f in line_fixes]
        else:
            if new_txt != raw_txt:
                document_lines_map[ln] = state.MasterLine(
                    new_txt,
                    line_number=ln,
                    gutter_number=ln,
                    file_type=ft,
                    file_path=fp,
                )

        if new_txt != raw_txt and line_fixes:
            lines_modified += 1
            total_fixes += len(line_fixes)
            type_fix_counts[ft] += len(line_fixes)
            if len(sample_fixes) < 40:
                sample_fixes.append({
                    "line_number": ln,
                    "file_type": ft,
                    "file_path": fp,
                    "rules": [f["rule_id"] for f in line_fixes],
                    "before": raw_txt[:160],
                    "after": new_txt[:160],
                })

    return {
        "total_lines_processed": len(line_map),
        "lines_modified": lines_modified,
        "total_fixes_applied": total_fixes,
        "file_type_line_counts": dict(type_line_counts),
        "file_type_fix_counts": dict(type_fix_counts),
        "detected_file_types": sorted(ft for ft in type_line_counts.keys() if ft != "markdown" or len(type_line_counts) == 1),
        "detected_files_count": len(distinct_paths),
        "sample_fixes": sample_fixes,
    }


def verify_part_target_assurance(
    *,
    project: Optional[Dict[str, Any]] = None,
    frames: Optional[List[Dict[str, Any]]] = None,
    document_lines: Optional[Dict[int, Any]] = None,
    codescan_verification: Optional[Dict[str, Any]] = None,
    offline_overlay_detected: bool = False,
    require_exact_attributes: bool = True,
) -> Dict[str, Any]:
    """
    Verifies whether a split part (or standalone project) has satisfied:
      1. Its authoritative target line count & 0-gap line/frame continuity across `1..target_total_lines`
         (Offline-overlay aware), AND
      2. 100% exact part-level and file-level attribute precision against `_map.md` & `CODESCAN_FILE_START`
         (`filesInPart`, `partTotalLines`, `partSizeBytes`, `partTotalChars`, and every file's `path`,
         `type`, `startLine`, `endLine`, `lines`, `chars`, `size`, and paired `START/END` markers).
    """
    from dag_nodes.part_gutter_align_node import audit_part_frames_zero_gap
    from services.attribute_reconciliation_service import evaluate_part_and_files_attributes
    from services.map_ocr_engine import compute_missing_line_ranges
    from services.part_skip_service import (
        expand_skipped_lines_set,
        extract_skipped_line_ranges,
        is_entire_part_skipped,
        is_file_entry_skipped,
    )

    proj = project if isinstance(project, dict) else {}
    part_hdr = proj.get("part_header") if isinstance(proj.get("part_header"), dict) else {}
    idx_list = proj.get("codescan_index") if isinstance(proj.get("codescan_index"), list) else []

    max_idx_end = max(
        (int(e.get("end_line") or e.get("endLine") or 0) for e in idx_list if isinstance(e, dict)),
        default=0,
    )
    expected_md_lines = int(part_hdr.get("expected_markdown_lines") or 0)
    proj_target_lines = int(proj.get("target_total_lines") or 0)
    decl_part_lines = int(proj.get("declared_part_lines") or 0)

    if max_idx_end > 0 and proj_target_lines > max_idx_end + 15:
        # Guard against corrupted/stale init_end target_total_lines (e.g. gutter OCR misread or
        # previous part's EOF leaking into this part). `_map.md` `max_idx_end` is authoritative!
        if max_idx_end <= expected_md_lines <= max_idx_end + 15:
            effective_target_lines = expected_md_lines
        else:
            effective_target_lines = max_idx_end + 3
    elif proj_target_lines > 0:
        effective_target_lines = proj_target_lines
    elif expected_md_lines > 0:
        effective_target_lines = expected_md_lines
    elif decl_part_lines > 0:
        effective_target_lines = decl_part_lines
    elif max_idx_end > 0:
        effective_target_lines = max_idx_end
    else:
        effective_target_lines = 0

    # Never allow code-only `part_total_lines` (e.g. Part 7 = 901 vs endLine = 907) to mark a part
    # complete before its final `<!-- CODESCAN_FILE_END -->` wrapper line (`max_idx_end`)!
    if max_idx_end > 0 and effective_target_lines < max_idx_end + 1:
        effective_target_lines = (
            expected_md_lines
            if (max_idx_end + 1 <= expected_md_lines <= max_idx_end + 15)
            else (max_idx_end + 1)
        )

    frames_list = list(frames or [])
    doc_map = document_lines if isinstance(document_lines, dict) else {}
    all_doc_line_nums = sorted(int(k) for k in doc_map.keys() if int(k) > 0)
    phantom_bound = (
        max(effective_target_lines, max_idx_end) + 15
        if (max_idx_end > 0 or effective_target_lines > 0)
        else 0
    )
    phantom_doc_lines = [k for k in all_doc_line_nums if phantom_bound > 0 and k > phantom_bound]
    doc_line_nums = [k for k in all_doc_line_nums if phantom_bound <= 0 or k <= phantom_bound]
    max_doc_line = doc_line_nums[-1] if doc_line_nums else 0
    min_doc_line = doc_line_nums[0] if doc_line_nums else 0

    offline_tol = 4 if offline_overlay_detected else 0
    # CodeScan markdown bundles end with `<!-- CODESCAN_FILE_END -->` (`max_idx_end`), followed by
    # 1-4 trailing separator/blank EOF lines (`""`, `---`, `""`) that often sit beneath the Teams
    # bottom-left Cloud/Offline badge. When every line through `max_idx_end` is covered with 0 gaps,
    # do not fail capture/OCR assurance over trailing separator/blank lines past the last file's `END` marker!
    trailing_eof_tol = (
        (effective_target_lines - max_idx_end)
        if (max_idx_end > 0 and 0 < (effective_target_lines - max_idx_end) <= 4)
        else 0
    )
    eff_eof_tol = max(offline_tol, trailing_eof_tol)
    skipped_ranges = extract_skipped_line_ranges(proj, codescan_index=idx_list, target_total_lines=effective_target_lines)
    skipped_lines_set = expand_skipped_lines_set(skipped_ranges)
    all_files_skipped = is_entire_part_skipped(proj, codescan_index=idx_list)
    skipped_files_count = sum(1 for e in idx_list if is_file_entry_skipped(e))

    eff_frame_eof = max(
        effective_target_lines,
        max((int(f.get("bottom_line") or 0) for f in frames_list), default=0),
        max((hi for _, hi in skipped_ranges), default=0),
    )
    frame_audit = audit_part_frames_zero_gap(
        frames_list,
        eof_line=eff_frame_eof,
        skipped_line_ranges=skipped_ranges,
    ) if (frames_list or skipped_ranges) else {
        "eof_line": effective_target_lines,
        "gap_count": 1 if effective_target_lines > 0 else 0,
        "missing_lines_count": effective_target_lines,
        "gap_ranges": [[1, effective_target_lines]] if effective_target_lines > 0 else [],
        "coverage_pct": 0.0,
        "pre_ocr_gate_passed": False,
    }
    max_frame_bottom = max(
        max((int(f.get("bottom_line") or 0) for f in frames_list), default=0),
        max((hi for _, hi in skipped_ranges), default=0),
    )
    frame_target_reached = bool(
        all_files_skipped
        or (
            effective_target_lines > 0
            and max_frame_bottom >= max(1, effective_target_lines - eff_eof_tol)
        )
    )
    covered_frame_lines = {
        ln
        for f in frames_list
        for ln in range(max(1, int(f.get("top_line") or 0)), int(f.get("bottom_line") or 0) + 1)
        if int(f.get("top_line") or 0) > 0 and int(f.get("bottom_line") or 0) >= int(f.get("top_line") or 0)
    } | skipped_lines_set
    frame_gaps_adj = (
        compute_missing_line_ranges(
            list(covered_frame_lines),
            start_line=1,
            end_line=max(1, effective_target_lines - eff_eof_tol),
        )
        if ((frames_list or skipped_ranges) and effective_target_lines > 0)
        else []
    )
    frame_coverage_assured = bool(
        all_files_skipped
        or ((frames_list or skipped_ranges) and frame_target_reached and len(frame_gaps_adj) == 0)
    )

    ocr_check_end = max(1, effective_target_lines - eff_eof_tol) if effective_target_lines > 0 else max_doc_line
    covered_ocr_lines = sorted(set(doc_line_nums) | skipped_lines_set)
    ocr_gap_ranges = (
        compute_missing_line_ranges(covered_ocr_lines, start_line=1, end_line=ocr_check_end)
        if (covered_ocr_lines and ocr_check_end > 0)
        else ([[1, ocr_check_end]] if ocr_check_end > 0 else [])
    )
    ocr_gap_count = len(ocr_gap_ranges)
    ocr_missing_lines = sum((hi - lo + 1) for lo, hi in ocr_gap_ranges)
    eff_max_doc_or_skip = max(max_doc_line, max(skipped_lines_set, default=0))
    ocr_target_reached = bool(
        all_files_skipped
        or (
            effective_target_lines > 0
            and eff_max_doc_or_skip >= max(1, effective_target_lines - eff_eof_tol)
        )
    )
    target_lines_assured = bool(
        all_files_skipped
        or (covered_ocr_lines and ocr_target_reached and ocr_gap_count == 0)
    )

    # Exact Part & File Attribute Precision Audit
    attr_eval: Dict[str, Any] = {}
    if doc_line_nums:
        md_arr = [_line_val_to_text(doc_map.get(ln_i, "")) for ln_i in range(1, max_doc_line + 1)]
        attr_eval = evaluate_part_and_files_attributes(
            md_arr,
            project_id=str(proj.get("id") or "") or None,
            project=proj,
            codescan_verification=codescan_verification if (isinstance(codescan_verification, dict) and "vfs_files" in codescan_verification) else None,
            offline_overlay_detected=offline_overlay_detected,
        )

    expected_files_count = int(
        attr_eval.get("total_expected_files")
        or proj.get("declared_files_in_part")
        or len(idx_list)
        or 0
    )
    cs_ver = codescan_verification if isinstance(codescan_verification, dict) else {}
    ms_sum = cs_ver.get("markers_summary") if isinstance(cs_ver.get("markers_summary"), dict) else {}
    detected_files_count = int(
        (attr_eval.get("part_attributes") or {}).get("actual_files_in_part")
        or len(cs_ver.get("files") or [])
        or ms_sum.get("paired_markers_count")
        or 0
    )
    unclosed_markers = int(
        (attr_eval.get("part_attributes") or {}).get("unclosed_start_markers")
        or ms_sum.get("unclosed_start_markers_count")
        or 0
    )
    files_parity_ok = bool(
        expected_files_count <= 0
        or (detected_files_count >= expected_files_count and unclosed_markers == 0)
    )

    has_declared_attrs = bool(attr_eval.get("has_declared_attributes", False))
    attributes_assured = bool(attr_eval.get("exact_100pct_match", True)) if doc_line_nums else (not has_declared_attrs)
    part_attributes_match = bool(attr_eval.get("all_part_attributes_match", True)) if doc_line_nums else True
    file_attributes_match = bool(attr_eval.get("all_file_attributes_match", True)) if doc_line_nums else True
    part_attr_discrepancies = list(attr_eval.get("part_discrepancies") or [])
    mismatched_files_count = int(attr_eval.get("mismatched_files_count") or 0)
    matched_files_count = int(attr_eval.get("matched_files_count") or 0)
    missing_indexed_files_count = int(attr_eval.get("missing_indexed_files_count") or 0)

    reasons: List[str] = []
    if effective_target_lines <= 0:
        reasons.append("target_total_lines is not calibrated (> 0 required)")
    if not ocr_target_reached and effective_target_lines > 0:
        reasons.append(f"OCR max line {max_doc_line:,} < target {effective_target_lines:,}")
    if ocr_gap_count > 0:
        reasons.append(f"{ocr_gap_count} missing line range(s) ({ocr_missing_lines:,} line(s)) across 1..{ocr_check_end:,}")
    if expected_files_count > 0 and detected_files_count < expected_files_count:
        reasons.append(f"detected {detected_files_count}/{expected_files_count} expected files")
    if unclosed_markers > 0:
        reasons.append(f"{unclosed_markers} unclosed CODESCAN_FILE_START marker(s)")
    if has_declared_attrs and not attributes_assured:
        if mismatched_files_count > 0:
            reasons.append(f"{mismatched_files_count} file(s) have attribute mismatches vs _map.md / CODESCAN_FILE_START")
        for pd_msg in part_attr_discrepancies[:4]:
            if pd_msg not in reasons:
                reasons.append(pd_msg)

    target_assured = bool(
        all_files_skipped
        or (
            target_lines_assured
            and (attributes_assured if (require_exact_attributes and has_declared_attrs) else True)
        )
    )
    return {
        "target_assured": target_assured,
        "all_files_skipped": all_files_skipped,
        "skipped_files_count": skipped_files_count,
        "skipped_line_ranges": [[int(lo), int(hi)] for lo, hi in skipped_ranges],
        "target_lines_assured": target_lines_assured,
        "attributes_assured": attributes_assured,
        "part_attributes_match": part_attributes_match,
        "file_attributes_match": file_attributes_match,
        "has_declared_attributes": has_declared_attrs,
        "frame_coverage_assured": frame_coverage_assured,
        "files_parity_ok": files_parity_ok,
        "effective_target_lines": effective_target_lines,
        "expected_markdown_lines": expected_md_lines,
        "max_frame_bottom": max_frame_bottom,
        "frame_count": len(frames_list),
        "frame_gap_count": len(frame_gaps_adj),
        "frame_gap_ranges": frame_gaps_adj[:20],
        "min_doc_line": min_doc_line,
        "max_doc_line": max_doc_line,
        "doc_line_count": len(doc_line_nums),
        "phantom_lines_ignored_count": len(phantom_doc_lines),
        "ocr_gap_count": ocr_gap_count,
        "ocr_missing_lines": ocr_missing_lines,
        "ocr_gap_ranges": ocr_gap_ranges[:20],
        "expected_files_count": expected_files_count,
        "detected_files_count": detected_files_count,
        "matched_files_count": matched_files_count,
        "mismatched_files_count": mismatched_files_count,
        "missing_indexed_files_count": missing_indexed_files_count,
        "unclosed_markers": unclosed_markers,
        "part_attributes": attr_eval.get("part_attributes") or {},
        "part_attribute_discrepancies": part_attr_discrepancies,
        "offline_overlay_detected": bool(offline_overlay_detected),
        "reasons": reasons,
    }
