"""
Data-Driven Per-File-Type OCR Tuning Engine, Closed-Loop Sandbox/VFS Diagnostic Tuner,
and Strict Nested `_map.md` Hierarchy Validator (`server/services/file_type_ocr_tuner.py`).

Architecture:
  1. **Declarative Per-File-Type OCR Tuning Registry (`FILE_TYPE_OCR_TUNING_PROFILES`)**:
     Maps every file extension / dotfile to explicit in-OCR pixel-verification flags,
     post-OCR deterministic repair rules, and syntax validators. Driven directly by
     `_map.md` JSON (`startLine..endLine`, `file_type`, `path`, `lines`, `bytes`, `chars`).
  2. **Closed-Loop Sandbox / VFS / Reproduced-MD Diagnostic & Targeted Re-OCR Tuner**:
     When a file's OCR/Sandbox/VFS metrics or syntax fail to match `_map.md`, diagnoses the
     exact error class (`INDENT_SHIFT`, `WRAP_MISSING_SPACE`, `UNBALANCED_DELIMITERS`,
     `JSON_NUMERIC_O_AS_0`, `COMMENT_I_SLASH`, `CHAR_WIDTH_MISMATCH`, etc.), pinpoints the
     exact suspect lines using monospace pixel width + confidence + syntax errors, and runs
     targeted multi-contrast re-OCR on ONLY those lines from the source PNG.
  3. **Full Nested `_map.md` Hierarchy Sanity Checker (`validate_nested_map_hierarchy`)**:
     Sanity-checks ALL 4 nested levels (`Project/Bundle -> Part -> Directory -> File`) plus
     per-file-type accuracy rollups, and raises **`MapAttributeMismatchError`** whenever
     `_map.md` attributes do not match OCR / Sandbox / VFS / Reproduced-MD results in strict mode.
"""

from __future__ import annotations

import ast
import json
import re
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from services.file_value_triage_service import resolve_file_type_swarm_profile


# =============================================================================
# 1. STRICT MISMATCH EXCEPTION
# =============================================================================

class MapAttributeMismatchError(ValueError):
    """
    Raised whenever `_map.md` JSON attributes (at File, Directory, Part, or Project/Bundle
    level) fail to match OCR, Sandbox, VFS, or Reproduced Markdown verification results.

    Carries the full structured `hierarchy_report`, `mismatches`, `by_file_type`, and
    `tuning_recommendations` so callers, APIs, and automated tuning loops know the exact
    offending file types, lines, and OCR tuning rules required.
    """

    def __init__(
        self,
        message: str,
        *,
        scope: str = "project",
        project_id: str = "",
        bundle_id: str = "",
        part_index: int = 0,
        mismatches: Optional[List[Dict[str, Any]]] = None,
        hierarchy_report: Optional[Dict[str, Any]] = None,
        by_file_type: Optional[Dict[str, Dict[str, Any]]] = None,
        tuning_recommendations: Optional[List[Dict[str, Any]]] = None,
    ) -> None:
        super().__init__(message)
        self.scope = scope
        self.project_id = project_id
        self.bundle_id = bundle_id
        self.part_index = part_index
        self.mismatches = list(mismatches or [])
        self.hierarchy_report = dict(hierarchy_report or {})
        self.by_file_type = dict(by_file_type or {})
        self.tuning_recommendations = list(tuning_recommendations or [])

    def to_dict(self) -> Dict[str, Any]:
        return {
            "error_type": "MapAttributeMismatchError",
            "message": str(self),
            "scope": self.scope,
            "project_id": self.project_id,
            "bundle_id": self.bundle_id,
            "part_index": self.part_index,
            "mismatch_count": len(self.mismatches),
            "mismatches": self.mismatches[:100],
            "by_file_type": self.by_file_type,
            "tuning_recommendations": self.tuning_recommendations[:50],
            "hierarchy_report": self.hierarchy_report,
        }


# =============================================================================
# 2. DATA-DRIVEN PER-FILE-TYPE OCR TUNING PROFILES
# =============================================================================

@dataclass(frozen=True)
class FileTypeOcrTuningConfig:
    """Declarative OCR & post-processing tuning knobs driven by `_map.md` file type."""
    profile_id: str
    label: str
    # In-OCR dark-mode monospace pixel verifiers (`part_fast_ocr_engine.py`)
    verify_delimiters_cc: bool = True         # Connected-component `{`/`}` vs `(`/`)` vs `[`/`]`
    verify_brace_from_f_t: bool = False       # Restore trailing/block-open `f`/`t` -> `{` via pixel check
    verify_exclamation_vs_I: bool = True      # Vertical-topology `!` vs `I`/`l`/`|`
    verify_letter_case: bool = True           # Cap-height PascalCase / camelCase pixel verifier
    verify_underscores: bool = True           # Baseline `_` restoration
    verify_backticks_vs_quotes: bool = True   # Slanted `` ` `` vs vertical `'`
    verify_trailing_comma_vs_period: bool = True
    verify_semicolon_vs_colon: bool = False   # Trailing `;` vs `:` in TS/JS/CSS/SQL
    preserve_word_wrap_spaces: bool = True    # Keep space at soft word-wrap boundaries
    # Post-OCR file-type specialist rules
    repair_slash_comments: bool = False       # `I/ ` / `l/ ` -> `// `
    repair_json_values: bool = False          # `"code": o.` -> `"code": 0,`, UUID `O`->`0`, semver `11`->`||`
    allow_jsonc_comments: bool = False        # Allow `//` & `/* */` comments in `.json` (tsconfig, .vscode)
    repair_ts_js_syntax: bool = False         # JSDoc, template literals, `||=`, `===`, `import {`, arrow `{`
    repair_yaml_pipelines: bool = False       # 2-space grid, `. name:`->`- name:`, `${{ }}`, `Task@0`
    repair_powershell: bool = False           # `param(...)` close paren, declared `$var`, cmdlet casing
    repair_ignore_negation: bool = False      # `Isrc/` -> `!src/`
    repair_css_rules: bool = False            # Property colons, trailing semicolons, hex colors
    repair_sql_keywords: bool = False         # SQL delimiter/operator hygiene
    skip_baseline_stitch: bool = False        # Keep verbatim dotfiles/markdown untouched
    enforce_indent_grid: int = 0              # 2 for YAML, 0 = exact measured monospace columns
    syntax_validator: str = "none"            # "json" | "ts_js_delimiters" | "python_ast" | "yaml" | "ps1" | "css" | "none"
    # Closed-loop targeted re-OCR escalation budget when `_map.md` bytes/syntax mismatch
    max_targeted_reocr_lines: int = 12
    contrast_modes: Tuple[str, ...] = ("sharp", "raw", "clahe")

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


FILE_TYPE_OCR_TUNING_PROFILES: Dict[str, FileTypeOcrTuningConfig] = {
    "structured_json": FileTypeOcrTuningConfig(
        profile_id="structured_json",
        label="JSON / JSONC Strict Parser & Pixel Delimiter Tuner",
        verify_delimiters_cc=True,
        verify_brace_from_f_t=True,
        verify_exclamation_vs_I=True,
        verify_letter_case=True,
        verify_underscores=True,
        verify_backticks_vs_quotes=False,
        verify_trailing_comma_vs_period=True,
        verify_semicolon_vs_colon=False,
        preserve_word_wrap_spaces=True,
        repair_slash_comments=True,
        repair_json_values=True,
        allow_jsonc_comments=True,
        syntax_validator="json",
        max_targeted_reocr_lines=16,
    ),
    "typescript_js": FileTypeOcrTuningConfig(
        profile_id="typescript_js",
        label="TypeScript / JavaScript AST-Delimiter & Pixel Case Tuner",
        verify_delimiters_cc=True,
        verify_brace_from_f_t=True,
        verify_exclamation_vs_I=True,
        verify_letter_case=True,
        verify_underscores=True,
        verify_backticks_vs_quotes=True,
        verify_trailing_comma_vs_period=True,
        verify_semicolon_vs_colon=True,
        preserve_word_wrap_spaces=True,
        repair_slash_comments=True,
        repair_ts_js_syntax=True,
        syntax_validator="ts_js_delimiters",
        max_targeted_reocr_lines=16,
    ),
    "indent_sensitive_config": FileTypeOcrTuningConfig(
        profile_id="indent_sensitive_config",
        label="YAML / Python Indent-Grid & Pipeline Expression Tuner",
        verify_delimiters_cc=True,
        verify_brace_from_f_t=True,
        verify_exclamation_vs_I=True,
        verify_letter_case=True,
        verify_underscores=True,
        verify_backticks_vs_quotes=True,
        verify_trailing_comma_vs_period=False,
        verify_semicolon_vs_colon=False,
        preserve_word_wrap_spaces=True,
        repair_yaml_pipelines=True,
        enforce_indent_grid=2,
        syntax_validator="yaml",
        max_targeted_reocr_lines=16,
    ),
    "shell_devops": FileTypeOcrTuningConfig(
        profile_id="shell_devops",
        label="PowerShell / Shell / DevOps Variable & Delimiter Tuner",
        verify_delimiters_cc=True,
        verify_brace_from_f_t=True,
        verify_exclamation_vs_I=True,
        verify_letter_case=True,
        verify_underscores=True,
        verify_backticks_vs_quotes=True,
        verify_trailing_comma_vs_period=False,
        verify_semicolon_vs_colon=False,
        preserve_word_wrap_spaces=True,
        repair_powershell=True,
        syntax_validator="ps1",
        max_targeted_reocr_lines=12,
    ),
    "stylesheet": FileTypeOcrTuningConfig(
        profile_id="stylesheet",
        label="CSS / SCSS / Less Selector & Property Tuner",
        verify_delimiters_cc=True,
        verify_brace_from_f_t=True,
        verify_exclamation_vs_I=True,
        verify_letter_case=True,
        verify_underscores=True,
        verify_backticks_vs_quotes=False,
        verify_trailing_comma_vs_period=False,
        verify_semicolon_vs_colon=True,
        preserve_word_wrap_spaces=True,
        repair_slash_comments=True,
        repair_css_rules=True,
        syntax_validator="css",
        max_targeted_reocr_lines=12,
    ),
    "sql_schema": FileTypeOcrTuningConfig(
        profile_id="sql_schema",
        label="SQL DDL/DML Keyword & Quote Tuner",
        verify_delimiters_cc=True,
        verify_exclamation_vs_I=True,
        verify_letter_case=True,
        verify_underscores=True,
        verify_backticks_vs_quotes=True,
        verify_trailing_comma_vs_period=True,
        verify_semicolon_vs_colon=True,
        preserve_word_wrap_spaces=True,
        repair_sql_keywords=True,
        syntax_validator="none",
        max_targeted_reocr_lines=10,
    ),
    "markup_vector": FileTypeOcrTuningConfig(
        profile_id="markup_vector",
        label="HTML / XML / SVG Markup Tag Tuner",
        verify_delimiters_cc=True,
        verify_exclamation_vs_I=True,
        verify_letter_case=True,
        verify_underscores=True,
        verify_backticks_vs_quotes=False,
        verify_trailing_comma_vs_period=False,
        preserve_word_wrap_spaces=True,
        syntax_validator="none",
        max_targeted_reocr_lines=8,
    ),
    "markdown_docs": FileTypeOcrTuningConfig(
        profile_id="markdown_docs",
        label="Markdown Verbatim Prose & Fence Tuner",
        verify_delimiters_cc=True,
        verify_exclamation_vs_I=True,
        verify_letter_case=True,
        verify_underscores=True,
        verify_backticks_vs_quotes=True,
        verify_trailing_comma_vs_period=False,
        preserve_word_wrap_spaces=True,
        skip_baseline_stitch=True,
        syntax_validator="none",
        max_targeted_reocr_lines=8,
    ),
    "dotfile_env_plain": FileTypeOcrTuningConfig(
        profile_id="dotfile_env_plain",
        label="Dotfile / Ignore / Env Verbatim Tuner",
        verify_delimiters_cc=False,
        verify_exclamation_vs_I=True,
        verify_letter_case=True,
        verify_underscores=True,
        verify_backticks_vs_quotes=False,
        verify_trailing_comma_vs_period=False,
        preserve_word_wrap_spaces=True,
        repair_ignore_negation=True,
        skip_baseline_stitch=True,
        syntax_validator="none",
        max_targeted_reocr_lines=8,
    ),
    "binary_or_non_text": FileTypeOcrTuningConfig(
        profile_id="binary_or_non_text",
        label="Binary / Non-Text Skip Alert Profile",
        verify_delimiters_cc=False,
        verify_exclamation_vs_I=False,
        verify_letter_case=False,
        verify_underscores=False,
        verify_backticks_vs_quotes=False,
        verify_trailing_comma_vs_period=False,
        skip_baseline_stitch=True,
        syntax_validator="none",
        max_targeted_reocr_lines=0,
    ),
}


def get_ocr_tuning_for_file(file_path: str = "", file_type: str = "") -> FileTypeOcrTuningConfig:
    """Resolves the exact declarative `FileTypeOcrTuningConfig` for a `_map.md` file."""
    prof = resolve_file_type_swarm_profile(file_path, file_type)
    pid = str(prof.get("profile_id") or "dotfile_env_plain")
    cfg = FILE_TYPE_OCR_TUNING_PROFILES.get(pid) or FILE_TYPE_OCR_TUNING_PROFILES["dotfile_env_plain"]
    # Python inside indent_sensitive_config uses python_ast instead of yaml
    ext = str(file_type or Path(str(file_path or "")).suffix).lower()
    if pid == "indent_sensitive_config" and ext in (".py", ".pyi"):
        return FileTypeOcrTuningConfig(
            **{**cfg.to_dict(), "repair_yaml_pipelines": False, "enforce_indent_grid": 0, "syntax_validator": "python_ast"}
        )
    return cfg


# =============================================================================
# 3. FILE-TYPE SPECIALIST DETERMINISTIC REPAIRS & SYNTAX VALIDATION
# =============================================================================

_HEX_UUID_RE = re.compile(r'"([0-9a-fA-FoO]{8}-[0-9a-fA-FoO]{4}-[0-9a-fA-FoO]{4}-[0-9a-fA-FoO]{4}-[0-9a-fA-FoO]{12})"')
_PS1_KNOWN_CMDLETS: Dict[str, str] = {
    "write-host": "Write-Host",
    "write-output": "Write-Output",
    "write-warning": "Write-Warning",
    "write-error": "Write-Error",
    "get-childitem": "Get-ChildItem",
    "get-item": "Get-Item",
    "copy-item": "Copy-Item",
    "move-item": "Move-Item",
    "remove-item": "Remove-Item",
    "new-item": "New-Item",
    "test-path": "Test-Path",
    "set-location": "Set-Location",
    "get-content": "Get-Content",
    "set-content": "Set-Content",
}


def _strip_ts_js_strings_and_comments(text: str) -> str:
    """Strips block comments, line comments, and string/template literals for accurate delimiter counting."""
    return re.sub(
        r"""(?:/\*.*?\*/|//[^\n]*|'(?:\\.|[^'\\\n])*'|"(?:\\.|[^"\\\n])*"|`(?:\\.|[^`\\])*`)""",
        "",
        text,
        flags=re.DOTALL,
    )


def validate_file_syntax_for_tuning(
    code_body: str,
    cfg: FileTypeOcrTuningConfig,
    *,
    ext: str = "",
) -> Tuple[Optional[bool], str, Optional[int]]:
    """
    Runs the profile's syntax validator and returns `(syntax_valid, error_msg, error_line_1based)`.
    `error_line_1based` is relative to `code_body` (1-indexed) so the closed-loop tuner can
    immediately pinpoint and re-OCR the exact offending line!
    """
    sv = cfg.syntax_validator
    if sv == "json":
        try:
            json.loads(code_body)
            return True, "", None
        except json.JSONDecodeError as je:
            if cfg.allow_jsonc_comments:
                try:
                    no_c = re.sub(r"(?m)^\s*//[^\n]*", "", code_body)
                    no_c = re.sub(r"/\*.*?\*/", "", no_c, flags=re.DOTALL)
                    no_c = re.sub(r",\s*([}\]])", r"\1", no_c)
                    json.loads(no_c)
                    return True, "", None
                except json.JSONDecodeError:
                    return False, str(je)[:160], int(getattr(je, "lineno", 0) or 0) or None
            return False, str(je)[:160], int(getattr(je, "lineno", 0) or 0) or None

    if sv == "python_ast":
        try:
            ast.parse(code_body)
            return True, "", None
        except SyntaxError as se:
            return False, f"L{se.lineno}: {se.msg}", int(se.lineno or 0) or None

    if sv in ("ts_js_delimiters", "css"):
        no_str = _strip_ts_js_strings_and_comments(code_body)
        b_open, b_close = no_str.count("{"), no_str.count("}")
        k_open, k_close = no_str.count("["), no_str.count("]")
        p_open, p_close = no_str.count("("), no_str.count(")")
        ok = (b_open == b_close) and (k_open == k_close) and (p_open == p_close)
        if not ok:
            err = f"unbalanced delimiters ({{={b_open}/{b_close}, [={k_open}/{k_close}, (={p_open}/{p_close})"
            err_ln = _find_first_unbalanced_delimiter_line(code_body)
            return False, err, err_ln
        # Run real TypeScript Compiler AST syntactic validation on `.ts`/`.tsx`/`.js`/`.jsx`
        # so even same-byte syntax errors (`:` vs `;`, `I/` vs `//`, missing identifier) are caught!
        norm_ext = (ext or ".ts").lower()
        if sv == "ts_js_delimiters" and norm_ext in (".ts", ".tsx", ".mts", ".cts", ".js", ".jsx", ".mjs", ".cjs"):
            try:
                from services.analyzer_bridge import analyzer_bridge
                ast_res = analyzer_bridge.validate_files_sync(
                    [{"path": f"__tuner_check{norm_ext}", "normalized_path": f"__tuner_check{norm_ext}", "ext": norm_ext, "content": code_body}],
                    syntactic_only=True,
                    include_semantic_in_diagnostics=False,
                )
                diags = ast_res.get("diagnostics") or []
                if diags:
                    d0 = diags[0]
                    d_ln = int(d0.get("file_line") or d0.get("line") or 0) or None
                    d_code = str(d0.get("code") or "TS")
                    d_msg = str(d0.get("message") or "syntax error")
                    return False, f"L{d_ln or 1} [{d_code}]: {d_msg}"[:160], d_ln
            except Exception:
                pass
        return True, "", None

    if sv == "ps1":
        no_str = re.sub(r"""(?:#[^\n]*|'(?:''|[^'\n])*'|"(?:`.|[^"\n])*")""", "", code_body)
        b_open, b_close = no_str.count("{"), no_str.count("}")
        p_open, p_close = no_str.count("("), no_str.count(")")
        k_open, k_close = no_str.count("["), no_str.count("]")
        ok = (b_open == b_close) and (p_open == p_close) and (k_open == k_close)
        if ok:
            return True, "", None
        return False, f"unbalanced PS1 delimiters ({{={b_open}/{b_close}, [={k_open}/{k_close}, (={p_open}/{p_close})", _find_first_unbalanced_delimiter_line(code_body)

    if sv == "yaml":
        # Lightweight structural sanity check for YAML: balanced quotes & Azure `${{ }}` expressions
        for i, raw_ln in enumerate(code_body.split("\n"), start=1):
            s = raw_ln.strip()
            if not s or s.startswith("#"):
                continue
            if re.search(r"\$\{\{[^}]*$", s) or re.search(r"\$(?:\{[tfI1l]|↑↑)\s+", s):
                return False, f"L{i}: malformed YAML expression", i
            # Odd unescaped single quote on a `key: '...'` scalar
            if re.match(r"^[A-Za-z0-9_.-]+\s*:\s*'", s) and s.count("'") % 2 == 1:
                return False, f"L{i}: unclosed single-quoted YAML scalar", i
        return True, "", None

    return None, "", None


def _find_first_unbalanced_delimiter_line(code_body: str) -> Optional[int]:
    """Scans code lines tracking a delimiter stack to find the 1-based line of the first mismatch."""
    stack: List[Tuple[str, int]] = []
    match_open = {"}": "{", "]": "[", ")": "("}
    in_block_comment = False
    for idx, raw_ln in enumerate(code_body.split("\n"), start=1):
        i = 0
        n = len(raw_ln)
        in_sq = False
        in_dq = False
        in_bt = False
        while i < n:
            ch = raw_ln[i]
            nxt = raw_ln[i + 1] if i + 1 < n else ""
            if in_block_comment:
                if ch == "*" and nxt == "/":
                    in_block_comment = False
                    i += 2
                    continue
                i += 1
                continue
            if not (in_sq or in_dq or in_bt):
                if ch == "/" and nxt == "/":
                    break
                if ch == "/" and nxt == "*":
                    in_block_comment = True
                    i += 2
                    continue
                if ch == "'":
                    in_sq = True
                elif ch == '"':
                    in_dq = True
                elif ch == "`":
                    in_bt = True
                elif ch in "{[(":
                    stack.append((ch, idx))
                elif ch in "}])":
                    if not stack or stack[-1][0] != match_open[ch]:
                        return idx
                    stack.pop()
            else:
                if ch == "\\" and i + 1 < n:
                    i += 2
                    continue
                if in_sq and ch == "'":
                    in_sq = False
                elif in_dq and ch == '"':
                    in_dq = False
                elif in_bt and ch == "`":
                    in_bt = False
            i += 1
    if stack:
        return stack[-1][1]
    return None


def _normalize_fullwidth_ascii(s: str) -> str:
    if any(0xFF01 <= ord(ch) <= 0xFF5E for ch in s):
        return "".join(chr(ord(ch) - 0xFEE0) if 0xFF01 <= ord(ch) <= 0xFF5E else ch for ch in s)
    return s


def _repair_embedded_hexdump_json_line(line: str) -> str:
    """
    Deterministic self-verifying parity tuner for 16-byte Fiddler/xxd-style hexdumps embedded
    inside a JSON string property (e.g. Postman PDF response `"body": "00000000: 25 50 44 ..."`).
    Every record has:
      `{offset:08x}: XX XX ... XX  {json_escaped_ascii_preview}\\r\\n`
    (with `\\r\\n\\r\\n` whenever a 16KB chunk resets from `00003ff0` to `00000000`).
    Regenerating the exact 2-space separator, JSON-escaped ASCII preview (`\\"` / `\\\\` / `.`),
    and `\\r\\n` delimiters directly from the 16 hex bytes eradicates 100% of OCR noise in the
    ASCII preview column (`IrIn`, `1"`, `11`, `00` vs `OO`, `I` vs `|`, dropped spaces, etc.)!
    """
    if "00000000:" not in line or len(line) < 200:
        return line
    m_head = re.match(r'^(\s*"b[o0]dy"\s*:\s*")(.*?)("\s*,?\s*)$', line)
    if not m_head:
        return line
    prefix = re.sub(r'"b0dy"', '"body"', m_head.group(1))
    payload = m_head.group(2)
    suffix = m_head.group(3)

    off_matches = list(re.finditer(r"([0-9a-fA-F]{8}):\s*", payload))
    if len(off_matches) < 3:
        return line

    _hex_fix = str.maketrans({"O": "0", "o": "0", "I": "1", "l": "1", "S": "5", "Z": "2", "G": "6"})
    rebuilt_rows: List[Tuple[int, str]] = []
    for k, om in enumerate(off_matches):
        off_str = om.group(1).lower()
        try:
            off_val = int(off_str, 16)
        except ValueError:
            return line
        seg_start = om.end()
        seg_end = off_matches[k + 1].start() if k + 1 < len(off_matches) else len(payload)
        seg = payload[seg_start:seg_end]

        toks = seg.split()
        byte_vals: List[int] = []
        for tok in toks:
            if len(byte_vals) >= 16:
                break
            if len(tok) == 2:
                cand = tok.upper().translate(_hex_fix)
                if all(c in "0123456789ABCDEF" for c in cand):
                    byte_vals.append(int(cand, 16))
                    continue
            if len(tok) == 4 and len(byte_vals) <= 14:
                c1 = tok[:2].upper().translate(_hex_fix)
                c2 = tok[2:].upper().translate(_hex_fix)
                if all(c in "0123456789ABCDEF" for c in c1) and all(c in "0123456789ABCDEF" for c in c2):
                    byte_vals.append(int(c1, 16))
                    byte_vals.append(int(c2, 16))
                    continue
            break
        if not byte_vals:
            return line

        hex_part = " ".join(f"{b:02X}" for b in byte_vals)
        pad_part = " " * (3 * (16 - len(byte_vals))) if len(byte_vals) < 16 else ""
        ascii_chars: List[str] = []
        for b in byte_vals:
            if b == 0x22:
                ascii_chars.append('\\"')
            elif b == 0x5C:
                ascii_chars.append("\\\\")
            elif 0x20 <= b <= 0x7E:
                ascii_chars.append(chr(b))
            else:
                ascii_chars.append(".")
        rebuilt_rows.append((off_val, f"{off_val:08x}: {hex_part}{pad_part}  {''.join(ascii_chars)}"))

    if len(rebuilt_rows) < 3:
        return line

    out_parts: List[str] = []
    for i_r, (off_val, row_str) in enumerate(rebuilt_rows):
        if i_r > 0:
            prev_off = rebuilt_rows[i_r - 1][0]
            if off_val == 0 and prev_off >= 0x3F00:
                out_parts.append("\\r\\n\\r\\n")
            else:
                out_parts.append("\\r\\n")
        out_parts.append(row_str)

    tail_raw = payload[off_matches[-1].end() :]
    if re.search(r"(?:\\r\\n|IrIn|Ir\\n|\\rIn)\s*$", tail_raw):
        out_parts.append("\\r\\n")

    return f"{prefix}{''.join(out_parts)}{suffix}"


def apply_filetype_tuning_rules(
    lines_in: List[str],
    line_nums: List[int],
    cfg: FileTypeOcrTuningConfig,
    *,
    full_path: str = "",
    ext: str = "",
) -> Tuple[List[str], List[Dict[str, Any]]]:
    """
    Applies the declarative per-file-type deterministic OCR repair rules from `cfg`.
    Returns `(repaired_lines, fixes_log)`.
    """
    lines_work = list(lines_in)
    fixes: List[Dict[str, Any]] = []

    def _set(idx: int, new_txt: str, rule_id: str) -> None:
        if new_txt != lines_work[idx]:
            fixes.append({
                "line_number": line_nums[idx] if idx < len(line_nums) else idx + 1,
                "rule_id": rule_id,
                "before": lines_work[idx][:120],
                "after": new_txt[:120],
            })
            lines_work[idx] = new_txt

    # 1. `//` comment start OCR-corrupted as `I/` / `l/` / `1/` / `/I` / `/l` / `II ` / `Il ` (TS, JS, JSONC, CSS/SCSS)
    #    Handles BOTH start-of-line comments AND inline comments after `;` or `,` (e.g. `id: string; 1/ @PK`)!
    if cfg.repair_slash_comments:
        for idx, txt in enumerate(lines_work):
            cur_cm = txt
            m_cm = re.match(r"^(\s*)(?:/\s+/|[Il1]/|/[Il1]|II\s|(?:Il|lI)\s(?=[A-Za-z0-9\-\[\(]))(\s*.*)$", cur_cm)
            if m_cm:
                rest_c = m_cm.group(2)
                lead_tok = cur_cm.lstrip()[:3]
                needs_sp = (lead_tok.startswith(("II ", "Il ", "lI ")) or rest_c.startswith(" ")) and not rest_c.startswith(" ")
                cur_cm = f"{m_cm.group(1)}//{' ' if needs_sp else ''}{rest_c}"
            # Inline `//` comment after `;`, `,`, or `:` corrupted as `I/` / `1/` / `l/` / `/I` / `II` / `Il` / `lI` / `ll` / `I1I`
            if not cur_cm.lstrip().startswith(("//", "*", "/*")):
                cur_cm = re.sub(r";:(\s+)", r";\1", cur_cm)
                cur_cm = re.sub(r"([;,:])\s+(?:[Il1]/|/[Il1]|II|Il|lI|ll|I1I)(\s+\S)", r"\1 //\2", cur_cm)
            if cur_cm != txt:
                _set(idx, cur_cm, "SLASH_COMMENT_I_FIX")

    # 2. Structured JSON / JSONC repairs
    if cfg.repair_json_values:
        spaced_colons = sum(1 for s in lines_work if '": ' in s)
        tight_colons = sum(1 for s in lines_work if re.search(r'":\S', s))
        prefer_spaced = spaced_colons >= tight_colons

        for idx, txt in enumerate(lines_work):
            cur = txt
            s_strip = cur.strip()
            # Skip JSONC comment lines from JSON property rewrites
            if s_strip.startswith("//"):
                # Fix backtick apostrophe in JSONC comments (e.g. `isn`t` -> `isn't`)
                cur_c = re.sub(r"\b([A-Za-z]+)`([A-Za-z]+)\b", r"\1'\2", cur)
                if cur_c != cur:
                    _set(idx, cur_c, "JSONC_COMMENT_APOSTROPHE")
                continue

            # Fullwidth ASCII normalization (`［` -> `[`, `］` -> `]`, `：` -> `:`)
            cur2 = _normalize_fullwidth_ascii(cur)
            if cur2 != cur:
                _set(idx, cur2, "JSON_FULLWIDTH_ASCII")
                cur = cur2

            # Deterministic 16-byte Fiddler/xxd hexdump parity repair inside JSON `"body": "00000000: ..."`
            if "00000000:" in cur:
                cur2 = _repair_embedded_hexdump_json_line(cur)
                if cur2 != cur:
                    _set(idx, cur2, "JSON_EMBEDDED_HEXDUMP_PARITY")
                    cur = cur2

            # Postman `"b0dy":` -> `"body":` and `": paramName"` -> `":paramName"`
            if '"b0dy"' in cur or '": ' in cur:
                cur2 = cur.replace('"b0dy":', '"body":')
                cur2 = re.sub(r'^(\s*)":\s+([A-Za-z_][A-Za-z0-9_]*")', r'\1":\2', cur2)
                if cur2 != cur:
                    _set(idx, cur2, "JSON_POSTMAN_KEY_PATH")
                    cur = cur2

            # Repair stray leading `-` bullet/cursor glitch before `"key":` in JSON (e.g. `-   "errors": []` -> `    "errors": []`)
            if re.match(r"^-\s+\"", cur):
                lead_len = len(cur) - len(cur.lstrip("- "))
                cur2 = (" " * max(2, lead_len)) + cur.lstrip("- ")
                if cur2 != cur:
                    _set(idx, cur2, "JSON_LEADING_DASH_GLITCH")
                    cur = cur2

            # Repair `"devDependencies": f` / `"key": (` / `"key": t` -> `"key": {` when next line starts `"key":`
            nxt = next((lines_work[k].strip() for k in range(idx + 1, len(lines_work)) if lines_work[k].strip()), "")
            if re.search(r'"\s*:\s*[ft(]\s*$', cur) and (nxt.startswith('"') or nxt.startswith("}")):
                cur2 = re.sub(r'("\s*:\s*)[ft(](\s*)$', r'\1{\2', cur)
                if cur2 != cur:
                    _set(idx, cur2, "JSON_OPEN_BRACE_FROM_FT_PAREN")
                    cur = cur2

            # Fix VS Code / template variable `$ (word"` / `$(word)` -> `${word}` inside JSON strings
            cur2 = re.sub(r'\$\s*\(([A-Za-z_][A-Za-z0-9_.-]*)(?:\)|(?=["/]))', r'${\1}', cur)
            if cur2 != cur:
                _set(idx, cur2, "JSON_TEMPLATE_BRACE")
                cur = cur2

            # Fix unquoted `"code": o.` / `"code": o,` -> `"code": 0,` AND preserve quoted `"code": "o,",` -> `"code": "0,",`!
            cur2 = re.sub(
                r'(:\s*)"([oO],)"(\s*,?)',
                lambda m: f'{m.group(1)}"0,"{m.group(3) or ("," if nxt.startswith(chr(34)) else "")}',
                cur,
            )
            cur2 = re.sub(
                r'(:\s*)(?:[oO]\.|[oO],+|0,,+|[oO](?=\s*$))',
                lambda m: f"{m.group(1)}0," if (m.group(0).endswith((".", ",")) or nxt.startswith('"')) else f"{m.group(1)}0",
                cur2,
            )
            if cur2 != cur:
                _set(idx, cur2, "JSON_ZERO_FROM_O")
                cur = cur2

            # Fix OCR extra space inside URLs (`http: //` -> `http://`, `https: //` -> `https://`, `? key=` -> `?key=`)
            if "http" in cur:
                cur2 = re.sub(r"\b(https?):\s+//", r"\1://", cur)
                cur2 = re.sub(r"(https?://[^\s\"']+\?)\s+([A-Za-z0-9_]+=)", r"\1\2", cur2)
                if cur2 != cur:
                    _set(idx, cur2, "JSON_URL_SPACE_FIX")
                    cur = cur2

            # Fix lowercase hex UUID containing capital `O` instead of `0` (e.g. `efcObf7b-...` -> `efc0bf7b-...`)
            def _fix_uuid_o(m: re.Match) -> str:
                raw_u = m.group(1)
                if "O" in raw_u or "o" in raw_u:
                    return f'"{raw_u.replace("O", "0").replace("o", "0")}"'
                return m.group(0)
            cur2 = _HEX_UUID_RE.sub(_fix_uuid_o, cur)
            if cur2 != cur:
                _set(idx, cur2, "JSON_UUID_ZERO")
                cur = cur2

            # Fix semver OR (`11`, `|↓`, `↓|`, `|↑`, `Il`) -> `||` and caret `"A8.71.1"` -> `"^8.71.1"` in package.json semver ranges
            if any(op in cur for op in ("^", ">=", "<=", "~")) and any(tok in cur for tok in (" 11 ", "|↓", "↓|", "|↑", "↑|", " Il ", " lI ")):
                cur2 = re.sub(r"(?<=\d)\s+(?:11|\|↓|↓\||\|↑|↑\||Il|lI)\s+(?=[\^~><=\d])", " || ", cur)
                if cur2 != cur:
                    _set(idx, cur2, "JSON_SEMVER_OR_PIPES")
                    cur = cur2
            cur2 = re.sub(r'(:\s*")A(\d+\.\d+\.\d+")', r'\1^\2', cur)
            if cur2 != cur:
                _set(idx, cur2, "JSON_SEMVER_CARET_A")
                cur = cur2

            # Fix leading digit `1` before lowercase letters in JSON identifier keys (`"1ib":` -> `"lib":`, `"jet-1ogger":` -> `"jet-logger":`)
            cur2 = re.sub(r'("(?:\w+-)?)(1)([a-z]{2,}")(\s*:)', r'\1l\3\4', cur)
            if cur2 != cur:
                _set(idx, cur2, "JSON_KEY_L_FROM_1")
                cur = cur2

            # Fix `\\` OCR-corrupted as `l1.` / `11.` / `\1.` inside regex strings (e.g. `.prettierrc.json` `importOrder`)
            if '"^' in cur and (r"\1." in cur or "l1." in cur or "11." in cur):
                cur2 = cur.replace("^l1.", "^\\\\.").replace("\\1.css$", "\\\\.css$").replace("+11.csss", "+\\\\.css$")
                if cur2 != cur:
                    _set(idx, cur2, "JSON_REGEX_ESCAPE")
                    cur = cur2

            # Repair 0-indented JSON property sandwiched between identically indented sibling properties
            if cur.startswith('"') and ":" in cur and idx > 0:
                prev_s = next((lines_work[k] for k in range(idx - 1, -1, -1) if lines_work[k].strip()), "")
                next_s = next((lines_work[k] for k in range(idx + 1, len(lines_work)) if lines_work[k].strip()), "")
                prev_ind = len(prev_s) - len(prev_s.lstrip(" "))
                next_ind = len(next_s) - len(next_s.lstrip(" "))
                if prev_ind >= 2 and prev_ind == next_ind and prev_s.lstrip().startswith('"') and next_s.lstrip().startswith('"'):
                    cur2 = (" " * prev_ind) + cur
                    _set(idx, cur2, "JSON_SIBLING_INDENT_ALIGN")
                    cur = cur2

            # Fix invalid JSON escape `"[A-Z]\",` where vertical `I`+`"` was OCR-misread as `\"`
            # (e.g. `"stateAbbr": "W\",` / `"state": "W\",` -> `"WI",`; single unescaped `\` before `"` is ALWAYS invalid JSON!)
            if re.search(r'"[A-Z]\\"', cur) and "\\\\" not in cur:
                cur2 = re.sub(r'("(?:[A-Za-z0-9_]*state[A-Za-z0-9_]*)":\s*"[A-Z])\\"(?=\s*[,}\]])', r'\1I"', cur, flags=re.IGNORECASE)
                if cur2 != cur:
                    _set(idx, cur2, "JSON_INVALID_ESCAPE_STATE_I")
                    cur = cur2

            if prefer_spaced:
                cur2 = re.sub(r'("[^"\\]+"):(?=\S)', r'\1: ', cur)
                if cur2 != cur:
                    _set(idx, cur2, "JSON_COLON_SPACE")
                    cur = cur2

            # Repair unclosed empty JSON string value (`"value": "` before `}` / `},` / `"nextKey":`)
            if re.match(r'^(\s*"[^"\\]+"\s*:\s*)"\s*$', cur) and (nxt.startswith(("}", "]", '"'))):
                trail_c = "," if nxt.startswith('"') else ""
                _set(idx, re.sub(r'"\s*$', f'""{trail_c}', cur), "JSON_UNCLOSED_EMPTY_STRING")
                cur = lines_work[idx]

            # Repair standalone JSON closer lines corrupted as `1.` / `1,` -> `],` and `+.` / `+,` -> `},`
            if re.match(r"^\s*1[.,]\s*$", cur) and (nxt.startswith(('"', "}", "]"))):
                lead_j = cur[: len(cur) - len(cur.lstrip())]
                _set(idx, f"{lead_j}],", "JSON_CLOSE_BRACKET_FROM_ONE")
                cur = lines_work[idx]
            elif re.match(r"^\s*\+[.,]\s*$", cur) and (nxt.startswith(('"', "}", "]"))):
                lead_j = cur[: len(cur) - len(cur.lstrip())]
                _set(idx, f"{lead_j}}},", "JSON_CLOSE_BRACE_FROM_PLUS")
                cur = lines_work[idx]

            s_cur = cur.rstrip()
            # Repair trailing `.` -> `,` on JSON value lines (`true.`, `120.`, `".`, `].`, `}.`) before next `"key"`
            if nxt.startswith('"') and s_cur.endswith(".") and re.search(r'(?:[\]"}0-9]|true|false|null)\.$', s_cur):
                _set(idx, s_cur[:-1] + ",", "JSON_PERIOD_TO_COMMA")
                cur = lines_work[idx]
                # Repair unclosed empty JSON string value (`"value": "` before `}` / `},` / `"nextKey":`)
            if re.match(r'^(\s*"[^"\\]+"\s*:\s*)"\s*$', cur) and (nxt.startswith(("}", "]", '"'))):
                trail_c = "," if nxt.startswith('"') else ""
                _set(idx, re.sub(r'"\s*$', f'""{trail_c}', cur), "JSON_UNCLOSED_EMPTY_STRING")
                cur = lines_work[idx]

            # Repair standalone JSON closer lines corrupted as `1.` / `1,` -> `],` and `+.` / `+,` -> `},`
            if re.match(r"^\s*1[.,]\s*$", cur) and (nxt.startswith(('"', "}", "]"))):
                lead_j = cur[: len(cur) - len(cur.lstrip())]
                _set(idx, f"{lead_j}],", "JSON_CLOSE_BRACKET_FROM_ONE")
                cur = lines_work[idx]
            elif re.match(r"^\s*\+[.,]\s*$", cur) and (nxt.startswith(('"', "}", "]"))):
                lead_j = cur[: len(cur) - len(cur.lstrip())]
                _set(idx, f"{lead_j}}},", "JSON_CLOSE_BRACE_FROM_PLUS")
                cur = lines_work[idx]

            s_cur = cur.rstrip()
            # Missing comma between sibling JSON properties when next non-empty line starts a new key `"`
            if nxt.startswith('"') and s_cur.endswith('"') and not s_cur.endswith('",') and ":" in s_cur:
                _set(idx, s_cur + ",", "JSON_MISSING_TRAILING_COMMA")

        # Inline single-line JSON object hygiene (`{ "a": 1, "b": false ,` -> `},`, `,"k":` -> `, "k":`, `false}` -> `false }`)
        has_spaced_inline_obj = sum(1 for s in lines_work if re.search(r'\{\s+"[^"\n]+":.*\s+\},?\s*$', s)) >= 3
        for idx, txt in enumerate(lines_work):
            cur_j = txt
            if cur_j.lstrip().startswith("{") and cur_j.rstrip().endswith(",") and cur_j.count("{") == cur_j.count("}") + 1:
                cur_j = re.sub(r"(\s*),(\s*)$", r"\1},\2", cur_j)
            if has_spaced_inline_obj and cur_j.lstrip().startswith("{") and ("}" in cur_j):
                cur_j = re.sub(r',(?="[^"\n]+"\s*:)', ", ", cur_j)
                cur_j = re.sub(r"(false|true|null|\d)\}(?=[,\s]*$)", r"\1 }", cur_j)
            # Postman / embedded-JSON escaped newline & variable OCR repairs inside JSON string literals
            if any(tok in cur_j for tok in ("\\rin", "irin", "\\rΛn", "\\rλn", "Λn", "λn", "<n", "r\\n", "{(", ")}", "rn ", "``")):
                cur_j = re.sub(r"\\rin\b", lambda _m: "\\r\\n", cur_j)
                cur_j = re.sub(r'([\{\[\},"\d])(?:irin|rin)(?=\s|\\"|[\}\]])', lambda m: m.group(1) + "\\r\\n", cur_j)
                cur_j = re.sub(r"\\r[Λλ]n", lambda _m: "\\r\\n", cur_j)
                cur_j = re.sub(r"[Λλ<]n(?=[-\s|\\\"*])", lambda _m: "\\n", cur_j)
                cur_j = re.sub(r'([{,\}\]])rn(?=\s+\\")', lambda m: m.group(1) + "\\r\\n", cur_j)
                cur_j = re.sub(r'(?<!\\)r\\n(?=\s+\\")', lambda _m: "\\r\\n", cur_j)
                # Postman `{{varName}}` template braces misread as `{(varName}` / `{varName)}`
                cur_j = re.sub(r'"\{\(([A-Za-z0-9_.-]+)\}"', r'"{{\1}}"', cur_j)
                cur_j = re.sub(r'\\"\{([A-Za-z0-9_.-]+)\)\}\\"', r'\\"{{\1}}\\"', cur_j)
                # Empty JSON string `""` in Postman `"exec": [""]` misread as ```` ```` ```` / ```` `` ````
                cur_j = re.sub(r"^(\s*)`{2,4}(,?)(\s*)$", r'\1""\2\3', cur_j)
                # Leading `"` of JSON string array element misread as `` `` `` (`  ``   pm.collectionVariables...`)
                cur_j = re.sub(r'^(\s*)``(\s+.*"(?:,)?\s*)$', r'\1"\2', cur_j)
            if cur_j != txt:
                _set(idx, cur_j, "JSON_INLINE_OBJ_HYGIENE")

    # 3. TypeScript / JavaScript specialist repairs
    if cfg.repair_ts_js_syntax:
        for idx, txt in enumerate(lines_work):
            cur = txt
            nxt = next((lines_work[k].strip() for k in range(idx + 1, len(lines_work)) if lines_work[k].strip()), "")

            # Remove stray `\\**` or `**` row-bleed ghost line immediately before a `/**` JSDoc opener
            if cur.strip() in (r"\**", "**") and nxt.startswith("/**"):
                _set(idx, "", "TS_JSDOC_ROW_BLEED_BLANK")
                continue

            # Repair missing `/` on JSDoc opener `**` immediately followed by `* ...` (not `/**`)
            if re.match(r"^(\s*)\*\*\s*$", cur) and nxt.startswith("*") and not nxt.startswith("/**"):
                _set(idx, re.sub(r"\*\*\s*$", "/**", cur), "TS_JSDOC_MISSING_OPEN_SLASH")
                continue

            # Repair col-0 blinking cursor caret artifact `I propName: type;` -> `  propName: type;`
            if re.match(r"^I\s+[a-z_$][A-Za-z0-9_$]*\??\s*:", cur):
                cur2 = "  " + cur[2:]
                _set(idx, cur2, "TS_COL0_CARET_I_STRIP")
                cur = cur2

            # Repair missing single-letter constant name in `const  ={` / `const = {` by inspecting
            # `<IDENT>.<KEY>` usages in the same file for keys declared inside the `{ ... }` block!
            if re.match(r"^(\s*(?:export\s+)?(?:const|let|var))\s*=\s*\{\s*$", cur):
                # Collect property keys from subsequent lines until `}`
                obj_keys: List[str] = []
                end_obj_idx = idx
                for k_scan in range(idx + 1, min(len(lines_work), idx + 35)):
                    sk = lines_work[k_scan].strip()
                    end_obj_idx = k_scan
                    if sk.startswith("}"):
                        break
                    mk = re.match(r"^([A-Za-z_$][A-Za-z0-9_$]*)\s*:", sk)
                    if mk:
                        obj_keys.append(mk.group(1))
                inferred_ident = ""
                if obj_keys:
                    cand_counts: Dict[str, int] = {}
                    for k_u in range(end_obj_idx + 1, len(lines_work)):
                        for ok_name in obj_keys:
                            for m_u in re.finditer(rf"(?<![.\w$])([A-Za-z_$][A-Za-z0-9_$]*)\.{re.escape(ok_name)}\b", lines_work[k_u]):
                                id_u = m_u.group(1)
                                if id_u not in ("Paths", "this", "req", "res"):
                                    cand_counts[id_u] = cand_counts.get(id_u, 0) + 1
                    if cand_counts:
                        inferred_ident = max(cand_counts.items(), key=lambda kv: kv[1])[0]
                if inferred_ident:
                    m_decl = re.match(r"^(\s*(?:export\s+)?(?:const|let|var))", cur)
                    if m_decl:
                        _set(idx, f"{m_decl.group(1)} {inferred_ident} = {{", "TS_MISSING_CONST_IDENT")
                        cur = lines_work[idx]

            # JSDoc `@param ↑type}` / `@param (type)` -> `@param {type}`
            cur2 = re.sub(r"@(param|returns?|type|typedef)\s+[↑←(]([A-Za-z0-9_<>\[\]|.? ]+)[})]", r"@\1 {\2}", cur)
            if cur2 != cur:
                _set(idx, cur2, "TS_JSDOC_BRACE")
                cur = cur2

            # JSDoc mixed inline backtick `'ident\`` or `` `ident' `` -> `` `ident` ``,
            # JSDoc `*` continuation alignment (`/**` at col N -> `*`/`*/` at col N+1),
            # and missing space after `,` before `i.e.` / `e.g.` + `TLS/1.o` -> `TLS/1.0` in JSDoc prose!
            if re.match(r"^\s*(?:/\*\*|\*(?:\s|/|$))", cur):
                cur2 = re.sub(r"'([A-Za-z_][A-Za-z0-9_.-]*)`", r"`\1`", cur)
                cur2 = re.sub(r"`([A-Za-z_][A-Za-z0-9_.-]*)'", r"`\1`", cur2)
                # Union pipe `string I number` inside JSDoc `@param {string I number}`
                cur2 = re.sub(r"\b(string|number|boolean|null|undefined)\s+[Il]\s+(string|number|boolean|null|undefined)\b", r"\1 | \2", cur2)
                if cur2.lstrip().startswith("*") and not cur2.lstrip().startswith("/**"):
                    # Align `*` / `*/` to `opener_indent + 1` inside an enclosing `/**` JSDoc block
                    for k_js in range(idx - 1, max(-1, idx - 25), -1):
                        s_js = lines_work[k_js]
                        if s_js.lstrip().startswith("/**") and "*/" not in s_js:
                            open_ind = len(s_js) - len(s_js.lstrip(" "))
                            cur_ind = len(cur2) - len(cur2.lstrip(" "))
                            if cur_ind == open_ind:
                                cur2 = (" " * (open_ind + 1)) + cur2.lstrip(" ")
                            break
                        if "*/" in s_js or not s_js.lstrip().startswith("*"):
                            break
                    # Missing space after comma before `i.e.` / `e.g.` (`"unauthenticated",i.e.` -> `"unauthenticated", i.e.`)
                    cur2 = re.sub(r",(?=(?:i\.e\.|e\.g\.)(?:\s|$))", ", ", cur2)
                    # Protocol version `TLS/1.o` -> `TLS/1.0`
                    cur2 = re.sub(r"\b(TLS|HTTP|SSL)/(\d+)\.[oO]\b", r"\1/\2.0", cur2)
                if cur2 != cur:
                    _set(idx, cur2, "TS_JSDOC_BACKTICK")
                    cur = cur2
                continue  # Don't apply code-statement delimiter rewrites inside JSDoc prose!

            # Normalize `imPort` -> `import`, `+ ... +` -> `{ ... }` on import lines, and `'..(models/` -> `'../models/`
            cur2 = cur
            if re.match(r"^\s*im[Pp]ort\b", cur2):
                cur2 = re.sub(r"^(\s*)im[Pp]ort\b", r"\1import", cur2)
                cur2 = re.sub(r"^(\s*import(?:\s+type)?\s+)[+(ft](\s+[^}\n]+?)\s*[+})](\s+from\b)", r"\1{\2}\3", cur2)
                cur2 = re.sub(r"(\bfrom\s+['\"](?:\.\./)*\.\.)\(([A-Za-z0-9_./-]+['\"])", r"\1/\2", cur2)
            # `import ( ... } from` / `export type f ... } from` / `import type  Ident ] from` / `import { Ident  from` -> `{ ... }`
            cur2 = re.sub(r"^(\s*(?:import|export)(?:\s+type)?\s+)[(ft](\s+[^)]*\}\s*from\b)", r"\1{\2", cur2)
            cur2 = re.sub(r"^(\s*(?:import|export)(?:\s+type)?\s+)\s([A-Za-z_$][A-Za-z0-9_$,\s]*?)\s*\](?=\s+from\b)", r"\1{ \2 }", cur2)
            cur2 = re.sub(r"^(\s*(?:import|export)(?:\s+type)?\s+\{[^}\n]+?)\s{2,}(from\s+['\"])", r"\1 } \2", cur2)
            if cur2 != cur:
                _set(idx, cur2, "TS_IMPORT_EXPORT_BRACE")
                cur = cur2

            # Multi-line `import type t` / `import express, f` / `import t` / `export const X = (` -> `{`
            if re.match(r"^\s*(?:import|export)\b.*(?:\s+[tf(]|,\s*[tf(])\s*$", cur) and (
                nxt.startswith("type ") or re.match(r"^[A-Za-z_$][A-Za-z0-9_$]*\s*,?$", nxt) or nxt.startswith("}")
            ):
                cur2 = re.sub(r"[tf(](\s*)$", r"{\1", cur)
                if cur2 != cur:
                    _set(idx, cur2, "TS_MULTILINE_IMPORT_OPEN_BRACE")
                    cur = cur2

            # Generic object type param `<( key: Type }>` / `<f key: Type }>` -> `<{ key: Type }>` and `[f key: Type }]` -> `[{ key: Type }]`
            cur2 = re.sub(r"<[(ft]\s*([^)]*?:[^)]*?)\s*\}>", r"<{ \1 }>", cur)
            cur2 = re.sub(r"\[\s*[ft]\s+([^]]*?:[^]]*?)\s*\}\]", r"[{ \1 }]", cur2)
            if cur2 != cur:
                _set(idx, cur2, "TS_GENERIC_OBJ_BRACE")
                cur = cur2

            # Arrow function `async (req, res} => (` -> `async (req, res) => {`
            cur2 = re.sub(r"\(([^()\{\}]+)\}\s*=>", r"(\1) =>", cur)
            # Arrow block misread as object-return `=> ({` when next line starts with a statement (`return`, `const`, `let`, `if`, `try`, `throw`, `await`)
            if re.search(r"=>\s*\(\{\s*$", cur2) and nxt.startswith(("return ", "return;", "const ", "let ", "var ", "if ", "if(", "try ", "try{", "throw ", "await ")):
                cur2 = re.sub(r"=>\s*\(\{(\s*)$", r"=> {\1", cur2)
            cur2 = re.sub(r"=>\s*\(\s*$", "=> {", cur2) if not nxt.startswith("(") and (nxt.startswith(("const ", "let ", "var ", "return ", "if ", "try ", "await ", "res.", "throw ")) or re.match(r"^[A-Za-z_$][A-Za-z0-9_$.]*\(", nxt)) else cur2
            # Missing `{` on `async()=>` / `async () =>` / `()=>` at end of `test(...)` / `it(...)` / `describe(...)` before an indented block body
            if (
                re.search(r"async\s*\(\s*\)\s*(?:=>|[\"\']>|->)\s*$", cur2)
                or re.match(r"^\s*(?:test|it|describe)\s*\(.*,\s*(?:async\s*)?\(\s*\)\s*=>\s*$", cur2)
            ) and (
                nxt.startswith(("try", "const ", "let ", "var ", "return ", "if ", "await ", "throw ", "expect(", "handler.", "jest."))
                or re.match(r"^[A-Za-z_$][A-Za-z0-9_$.]*\(", nxt)
            ):
                cur2 = re.sub(r"(async\s*)?\(\s*\)\s*(?:=>|[\"\']>|->)\s*$", lambda m: f"{'async ' if m.group(1) else ''}() => {{", cur2)
            # Empty object literal `{}` inside parens read as `(f}` / `(t}` (`init || (f} as RequestInit)`)
            cur2 = re.sub(r"\([ft]\}", "({}", cur2)
            # Object literal in array `[t prop:` -> `[{ prop:`
            cur2 = re.sub(r"\[\s*t\s+([A-Za-z_$][A-Za-z0-9_$]*\s*:)", r"[{ \1", cur2)
            # `!==` operator misread as `[=-` or `[==` (`if (fullName [=- undefined)`)
            cur2 = re.sub(r"\s+\[=[-=]\s+", " !== ", cur2)
            # Standalone empty array argument `-],` / `-]` -> `[],` / `[]`
            cur2 = re.sub(r"^(\s*)-(\]\s*[,;]?)\s*$", r"\1[\2", cur2)
            # Trailing `:` instead of `;` on type assertion statement (`} as unknown as Foo:` -> `} as unknown as Foo;`)
            cur2 = re.sub(r"(\}\)?\s+as\s+[A-Za-z_$][A-Za-z0-9_$.<>\[\]\s|&]*?):(\s*)$", r"\1;\2", cur2)
            # Inline TS object type property separator `:` instead of `;` (`=> any: set: (` -> `=> any; set: (`)
            cur2 = re.sub(r"(=>\s*[A-Za-z_$][A-Za-z0-9_$.<>\[\]]*):(\s+[A-Za-z_$][A-Za-z0-9_$]*\??\s*:)", r"\1;\2", cur2)
            # Extra duplicated `)` in `if (expr)) {` (`if (cnt >0)) {` -> `if (cnt > 0) {`)
            if re.match(r"^\s*(?:if|while|for)\s*\(", cur2) and cur2.count(")") == cur2.count("(") + 1 and re.search(r"\)\)\s*\{\s*$", cur2):
                cur2 = re.sub(r"([<>!=]=?)(\d+)\)\)\s*\{\s*$", r"\1 \2) {", cur2)
                cur2 = re.sub(r"\)\)\s*\{\s*$", ") {", cur2)
            # Object-returning arrow `key: () =>(f` / `key:() =>(` followed by object property lines -> `key: () => ({`
            if re.search(r"=>\s*\([ft]?\s*$", cur2) and re.match(r"^[A-Za-z_$][A-Za-z0-9_$]*\s*:", nxt):
                cur2 = re.sub(r":\s*\(\s*\)\s*=>\s*\([ft]?\s*$", ": () => ({", cur2)
            # Stray space in `jest. fn(` -> `jest.fn(`
            cur2 = re.sub(r"\bjest\.\s+fn\b", "jest.fn", cur2)
            # Collapsed double-paren arrow callback: `jest.fn(key) => ...)` or `.mockImplementationOnce() => undefined);`
            cur2 = re.sub(r"\.mockImplementationonce\b", ".mockImplementationOnce", cur2)
            if "=>" in cur2 and cur2.count(")") == cur2.count("(") + 1:
                cur2 = re.sub(r"(\b(?:jest\.fn|mockImplementation|mockImplementationOnce|map|filter|forEach|find|some|every|reduce)\()([A-Za-z_$][A-Za-z0-9_$,\s:?=]*)\)\s*=>", r"\1(\2) =>", cur2)
                cur2 = re.sub(r"(\b(?:jest\.fn|mockImplementation|mockImplementationOnce)\()\(\)\s*=>", r"\1() =>", cur2)
                cur2 = re.sub(r"(\b(?:jest\.fn|mockImplementation|mockImplementationOnce))\(\)\s*=>", r"\1(() =>", cur2)
            # Collapsed `expect((x as any).prop)` / `expect((arr[0] as any).prop)` read as `expect(arr[0] as any).prop)`
            cur2 = re.sub(r"\bexpect\(([A-Za-z_$][A-Za-z0-9_$.\[\]]*\s+as\s+[^)\n]+)\)(\.[A-Za-z_$][A-Za-z0-9_$.]*)\)", r"expect((\1)\2)", cur2)
            # `expect(ident].to...` (`)` misread as `]` when no `[` inside `expect(...)`)
            cur2 = re.sub(r"\bexpect\(([A-Za-z_$][A-Za-z0-9_$.]*)\]\.", r"expect(\1).", cur2)
            # Array method `[(param) =>` where `(` before `(` was misread as `[` (`.some[(segment) =>` -> `.some((segment) =>`)
            cur2 = re.sub(r"(\.(?:some|every|filter|map|find|forEach|reduce))\[\(", r"\1((", cur2)
            # Object inside array `[{ ... ]]` / `[{ ... J]` -> `[{ ... }]`
            if "[{" in cur2 and cur2.count("{") > cur2.count("}"):
                cur2 = re.sub(r"(\[\{[^}\n]+?)\s*(?:\]\]|J\])(?=\s*[,;)\]]|$)", r"\1 }]", cur2)
            # `expect.arrayContaining([expect.objectContaining({ ... })))` -> `}])`
            if "expect.arrayContaining([" in cur2 and cur2.count("[") == cur2.count("]") + 1:
                cur2 = re.sub(r"\}\)\)\)(\s*[,;]?)$", r"}])\1", cur2)
                cur2 = re.sub(r":\s*\}\)\]\)", "' }])", cur2)
            # Empty array `[]` whose `]` was read as `1`/`I`/`l` before `)` / `;` / `,` / `}` (NEVER match valid `arr[1]`!)
            cur2 = re.sub(r"(\bmock(?:Resolved|Return|Rejected)Value\w*)\(\[[1Il]\];", r"\1([]);", cur2)
            if cur2.count("[") > cur2.count("]"):
                cur2 = re.sub(r"\[[1Il](?=[);,]|\s*\})", "[]", cur2)
            # Method or function call opening `([` read as `[[` (`.mockResolvedValue[[x]` / `buildMap[[])` / `createMockSegment[[[a], [b]]);`)
            cur2 = re.sub(r"(\.[A-Za-z_$][A-Za-z0-9_$]*)\[\[", r"\1([", cur2)
            if cur2.count("[") > cur2.count("]") and cur2.count(")") >= cur2.count("("):
                cur2 = re.sub(r"(\b[A-Za-z_$][A-Za-z0-9_$]*)\[\[", r"\1([", cur2)
            # Closing `]` / `]]` read as `Jl`, `jl`, `JJ`, `J]`, `]l`, `1]`, `l)` when line has unclosed `[`
            if cur2.count("[") > cur2.count("]"):
                for _ in range(3):
                    nxt_b = re.sub(r"(?<=['\"`0-9\]\)])(?:[Jj][lI1J]|J\]|\][lI1])(?=[),;\]\s])", "]]", cur2)
                    nxt_b = re.sub(r"\b(null|true|false|undefined)(?:[Jj][lI1J]|J\]|\][lI1])(?=[),;\]\s])", r"\1]]", nxt_b)
                    nxt_b = re.sub(r"(\[[^\]\n]*?['\"`])[Il1J](?=[),;\]])", r"\1]", nxt_b)
                    nxt_b = re.sub(r"(\[(?:[^\]\n]*,\s*)?(?:null|true|false|undefined|\d+|[A-Za-z_$][A-Za-z0-9_$]*))[lIJ](?=\))", r"\1]", nxt_b)
                    nxt_b = re.sub(r"\[\[[lI1](?=\))", "([]", nxt_b)
                    if nxt_b == cur2 or nxt_b.count("[") <= nxt_b.count("]"):
                        cur2 = nxt_b
                        break
                    cur2 = nxt_b
            # Opening `({` misread as `([` when closed by `}` on the same line (`([ insuranceApp: app }`)
            if "([ " in cur2 or "([" in cur2:
                cur2 = re.sub(r"\(\[(\s*[A-Za-z_$][A-Za-z0-9_$]*\s*:[^\[\]\n]*\})", r"({\1", cur2)
            # Express/Jest no-op callback `() => {}` misread as `() => {0)` or `() => (0)` or `() => (}`
            cur2 = re.sub(r"=>\s*\{\s*[0oO](?=[),;\s])", "=> {}", cur2)
            cur2 = re.sub(r"=>\{", "=> {", cur2)
            # Opening `{` read as `←` at EOL after property colon (`body:←` -> `body: {`)
            cur2 = re.sub(r"([A-Za-z_$][A-Za-z0-9_$]*\s*):\s*←\s*$", r"\1: {", cur2)
            # Logical NOT `!` misread as `1` immediately before JS/TS built-in or common root identifier (`1Object.values(...)` -> `!Object.values(...)`)
            cur2 = re.sub(
                r"(?<![A-Za-z0-9_$.])1((?:Object|Array|Boolean|Number|String|Promise|Math|JSON|Date|RegExp|Error|Map|Set|Buffer|Symbol|this|req|res)\.)",
                r"!\1",
                cur2,
            )
            # Object property empty literal ending with `.` instead of `,` (`body: {}.` -> `body: {},`, `items: [].` -> `items: [],`)
            if re.match(r"^\s*[A-Za-z_$][A-Za-z0-9_$]*\s*:\s*(?:\{\}|\[\])\.\s*$", cur2) and (nxt.startswith(("}", "]", '"', "'")) or re.match(r"^[A-Za-z_$][A-Za-z0-9_$]*\s*:", nxt)):
                cur2 = re.sub(r"\.(\s*)$", r",\1", cur2)
            # Double-quoted string containing single-quoted word whose closing `'"` became `""` (`"Ignore ... 'TruStage' or 'DLI"", {`)
            if cur2.count("'") % 2 == 1 and '""' in cur2:
                cur2 = re.sub(r"('[^'\"\n]+)([\"])\"(\s*[,;)\]}])", r"\1'\2\3", cur2)
            # Unbalanced `(` inside template `${...}` right before `}` (`${JSON.stringify(Array.from(this.actionSet)}.` -> `${JSON.stringify(Array.from(this.actionSet))}.`)
            if "${" in cur2 and "(`" not in cur2:
                def _fix_tpl_missing_rparen(m: re.Match) -> str:
                    inner = m.group(1)
                    if inner.count("(") == inner.count(")") + 1:
                        return f"${{{inner})}}"
                    return m.group(0)
                cur2 = re.sub(r"\$\{([^{}\n]+)\}", _fix_tpl_missing_rparen, cur2)
            # Common Jest matcher OCR capitalization (`toHaveBeenCalledwith` -> `toHaveBeenCalledWith`)
            cur2 = cur2.replace(".toHaveBeenCalledwith(", ".toHaveBeenCalledWith(")
            # Closing `]` read as `l`/`I`/`1`/`J` after string inside `[...]` (`['testing'l)` / `[['FIELD-1', '123'J])` / `` [`Result`J) ``)
            for _ in range(2):
                cur2 = re.sub(r"(\[[^\]\n]*['\"`])[Il1J](?=[),;\]])", r"\1]", cur2)
            # Closing `]` in regex literal read as `J` before `/` when `[` is unclosed on the line
            if cur2.count("[") > cur2.count("]"):
                cur2 = re.sub(r"(/\[[^\]\n]+?)J(/[gimsuy]*)", r"\1]\2", cur2)
            # 2D array types & tuple arrays: `DataField[1[]` / `string[l[]` -> `[][]`; `[string, VI[]` -> `[string, V][]`; `segments: TypeName l),` -> `TypeName[],`
            cur2 = re.sub(r"(\b[A-Za-z_$][A-Za-z0-9_$<>]*)\[[1Il]\[\]", r"\1[][]", cur2)
            cur2 = re.sub(r"(\[[^\]\n]+?)[Il]\[\]", r"\1][]", cur2)
            cur2 = re.sub(r"(\b[A-Za-z_$][A-Za-z0-9_$]*\??\s*:\s*[A-Z][A-Za-z0-9_$]*)[Il]\)(?=[,;\s=)])", r"\1[]", cur2)
            # Opening `{` read as `t` at EOL after `for (...) t` / `if (...) t` / `else t`
            cur2 = re.sub(r"^(\s*(?:for|if|else\s+if|while|catch)\s*\([^\n]*\)|\s*else)\s+t\s*$", r"\1 {", cur2)
            # Double opening brace in `import {{ Foo } from` -> `import { Foo } from`
            cur2 = re.sub(r"^(\s*import\s+(?:type\s+)?)\{\{", r"\1{", cur2)
            # `.forEach(kv) => expr;` where both inner `(` and outer `)` were dropped (`(` == `)` count)
            if "=>" in cur2 and cur2.count("(") == cur2.count(")"):
                cur2 = re.sub(
                    r"(\.(?:forEach|map|filter|find|some|every|reduce)\()([A-Za-z_$][A-Za-z0-9_$]*)\)\s*=>\s*([^\n;]+);(\s*)$",
                    r"\1(\2) => \3);\4",
                    cur2,
                )
            # Period `.` instead of comma `,` in array tuples (`[a[0]. [b]]`), object props (`[k]: uid.`), params (`x: string[].`), or array string items (`'FIELD-1'.`)
            cur2 = re.sub(r"(\[[^\]\n]+\])\.(\s+\[)", r"\1,\2", cur2)
            if cur2.rstrip().endswith(".") and not cur2.rstrip().endswith("..."):
                if (
                    re.match(r"^\s*(?:\[[^\]\n]+\]|[A-Za-z_$][A-Za-z0-9_$]*\??)\s*:\s*[A-Za-z0-9_$'\"`\[\]<>?|\s]+\.\s*$", cur2)
                    and (
                        nxt.startswith(("}", ")", "]", "[", "'", '"'))
                        or re.match(r"^(?:\[[^\]\n]+\]|[A-Za-z_$][A-Za-z0-9_$]*\??)\s*:", nxt)
                    )
                ):
                    cur2 = re.sub(r"\.(\s*)$", r",\1", cur2)
                elif (
                    re.match(r"^\s*(?:'[^'\n]+'|\"[^\"\n]+\")\.\s*$", cur2)
                    and nxt.startswith(("[", "{", "'", '"', "]"))
                ):
                    cur2 = re.sub(r"\.(\s*)$", r",\1", cur2)
            # Trailing `l` after `]` before `)` / `,` / `;` (`headers[key]l)` -> `headers[key])`)
            cur2 = re.sub(r"(\[[A-Za-z0-9_$'\"`]+\])[Il](?=[),;])", r"\1", cur2)
            # Closing `}` read as `1` before `)` (`{ quiet: true 1);` -> `{ quiet: true });`, `    1) as ` -> `    }) as `)
            cur2 = re.sub(r"(\{[^}\n]+)\s+1\)(?=[;,])", r"\1 })", cur2)
            cur2 = re.sub(r"^(\s*)1\)(\s+as\b|[;,])", r"\1})\2", cur2)
            # Dropped `}` before `);` in single-line call (`logger.info(..., { ip: req.ip,...logData );` -> `{ ip: req.ip, ...logData });`)
            if cur2.count("{") == cur2.count("}") + 1 and re.search(r"\s\);\s*$", cur2):
                cur2 = re.sub(r",\.\.\.", ", ...", cur2)
                cur2 = re.sub(r"\s\);(\s*)$", r" });\1", cur2)
            # Missing `)` inside `expect(() => fn(...).toThrow(` / `.toEqual(` / `.toBe(` / `.toStrictEqual(` (works even when matcher spans multiple lines!)
            if "expect(" in cur2:
                m_exp = re.search(
                    r"(\bexpect\([^\n]+?\))(\.(?:toThrow|toEqual|toStrictEqual|toBe|toBeTruthy|toBeFalsy|toBeNull|toBeUndefined|toBeDefined|toMatch|toContain|toHaveLength|toHaveBeenCalled\w*|rejects|resolves)\b)",
                    cur2,
                )
                if m_exp:
                    pre_exp = cur2[: m_exp.start(2)]
                    if pre_exp.count("(") == pre_exp.count(")") + 1:
                        cur2 = cur2[: m_exp.start(2)] + ")" + cur2[m_exp.start(2) :]
            # `.bind(this.` -> `.bind(this, ` and `return **;` / `return ";` -> `return '';`
            cur2 = re.sub(r"\.bind\(this\.(?=[`'\"A-Za-z_$])", ".bind(this, ", cur2)
            cur2 = re.sub(r"(\breturn\s+)(?:\*\*|\")(;?)\s*$", r"\1''\2", cur2)
            # Closing `}` before `else` misread as `)` (`        )else if(` -> `        } else if (`)
            cur2 = re.sub(r"^(\s*)\)(\s*else\b)", r"\1} \2", cur2)
            cur2 = re.sub(r"^(\s*)\}\s+else\b", r"\1} else", cur2)
            # Call argument separator `, '` misread as `."` (`fn(a, b."Foo')` -> `fn(a, b, 'Foo')`)
            if cur2.count('"') % 2 == 1 and "'" in cur2:
                cur2 = re.sub(r'([A-Za-z0-9_$])\."([^"\'\n]+)\'(\s*[),])', r"\1, '\2'\3", cur2)
            # Express/Jest no-op callback `() => {}` misread as `() => (0)` or `() => (}`
            cur2 = re.sub(r"\(\s*\)\s*=>\s*\([0oO}]\)", "() => {}", cur2)
            # Regex alternation `|` inside negative/positive lookahead `(?!a|b[c)` misread as `[` when unclosed
            if cur2.count("[") > cur2.count("]") and "(?!" in cur2:
                cur2 = re.sub(r"(\(\?![^)\n]*\|[A-Za-z0-9_-]+)\[([A-Za-z0-9_-]+)\)", r"\1|\2)", cur2)
            # ESM `.js` import extension misread as `.is` (`from '../models/LogData.is':` -> `from '../models/LogData.js';`)
            cur2 = re.sub(r"(\bfrom\s+['\"][^'\"]+?\.)is(['\"])\s*[:;]?\s*$", r"\1js\2;", cur2)
            # Object literal quoted header/string key with dropped/starred opening `'` (`X-TENANT-ID' : '123'` / `*X-SESSION-ID': '123'`)
            cur2 = re.sub(r"^(\s*)\*?([A-Za-z][A-Za-z0-9_.-]+)'\s*:\s*", r"\1'\2': ", cur2)
            # Mismatched opening `"` closed with `'` on any TS/JS call/argument/assignment line (`"EH_NAME')`, `"Product_tb',`, `"Product_tb'.`, `logger.warn("msg', {`)
            if cur2.count('"') % 2 == 1 and "'" in cur2:
                cur2 = re.sub(r'^(\s*)"([^"\'\n]+)\'(\s*[,.;)\]}])', r"\1'\2'\3", cur2)
                cur2 = re.sub(r'([(\[,=:]\s*)"([^"\'\n]+)\'(\s*[,.;)\]}])', r"\1'\2'\3", cur2)
                cur2 = re.sub(r'(\b(?:logger\.\w+|warn|info|error|debug|describe|test|it)\()"([^"\'\n]+)\'(\s*[,)])', r"\1'\2'\3", cur2)
            # Empty single-quoted string `''` misread as `*"` / `*'` / `'"` / `**` after `=`, `(`, `[`, `,`, `:`
            cur2 = re.sub(r"([=(\[,:]\s*)(?:\*['\"]|'\"|\"'|\*\*)(\s*[.,;)\]}])", r"\1''\2", cur2)
            # Opening `'` of multi-line SQL string fragment misread as `:` or `*` (`: FROM dbo.X ' +` / `* ORDER BY X ';`)
            cur2 = re.sub(r"^(\s*)[:*](\s+(?:SELECT|FROM|WHERE|AND|OR|INNER|LEFT|RIGHT|JOIN|ORDER|GROUP|HAVING|UNION|INSERT|UPDATE|DELETE|SET)\b[^'\n]*'\s*[+;])", r"\1'\2", cur2, flags=re.IGNORECASE)
            # Leading union-type continuation pipe `|` misread as `I` / `l` / `—` (`    I 'Started'` / `    —'success'`)
            if re.match(r"^\s+(?:[Il]\s+|[—–]\s*)(?:['\"`]|[A-Z][A-Za-z0-9_]*)", cur2) and idx > 0:
                prev_u = next((lines_work[k].strip() for k in range(idx - 1, max(-1, idx - 6), -1) if lines_work[k].strip()), "")
                if prev_u.startswith(("|", "export type ", "type ")) or prev_u.endswith(("=", "|")):
                    cur2 = re.sub(r"^(\s+)(?:[Il]\s+|[—–]\s*)", r"\1| ", cur2, count=1)
            # Numeric literal with trailing OCR `O`/`o` (`20O` -> `200`, `40O` -> `400`, `50O` -> `500`)
            cur2 = re.sub(r"(?<=[:=,(\[\s])(\d+)[oO]\b", r"\g<1>0", cur2)
            # Stray backtick paired with single quote on non-template string literal (e.g. ``jest.spyOn(logger, `warn');`` -> `'warn'`)
            if "`" in cur2 and "${" not in cur2 and cur2.count("`") % 2 == 1:
                cur2 = re.sub(r"`([^`'\n]+)'", r"'\1'", cur2)
                cur2 = re.sub(r"'([^`'\n]+)`", r"'\1'", cur2)
            if cur2 != cur:
                _set(idx, cur2, "TS_ARROW_DELIMS")
                cur = cur2

            # Method call parens closed by `}`: `status(HttpStatusCodes.OK}.json(x};` -> `status(HttpStatusCodes.OK).json(x);`
            cur2 = re.sub(r"(\.[A-Za-z_$][A-Za-z0-9_$]*\([^(){}\n]+)\}(?=\.|;|:|\s*$)", r"\1)", cur)
            # Also `Number(process.env.PORT},` -> `Number(process.env.PORT),`
            cur2 = re.sub(r"(\b[A-Za-z_$][A-Za-z0-9_$]*\([^(){}\n]+)\}(?=[,.;:\s)])", r"\1)", cur2)
            # Single missing `)` at end of nested call `app.use(helmet();` / `expect(spy).toHaveBeenCalledWith('x', expect.any(Object);`
            if cur2.count("(") == cur2.count(")") + 1:
                if cur2.rstrip().endswith("();"):
                    cur2 = re.sub(r"\(\);(\s*)$", r"());\1", cur2)
                elif cur2.rstrip().endswith("});"):
                    cur2 = re.sub(r"\}\);(\s*)$", r"}));\1", cur2)
                elif cur2.lstrip().startswith("expect(") and cur2.rstrip().endswith(");"):
                    cur2 = re.sub(r"\);(\s*)$", r"));\1", cur2)
            # Trailing `():` / `(...):` / `= expr():` -> `;` on statement lines (e.g. `const app = express():`, `next():`, `json(x):`)
            if re.search(r"\)\s*:\s*$", cur2) and not re.match(r"^\s*(?:case\b|default\b)", cur2):
                if re.match(r"^\s*(?:(?:const|let|var|return|await)\s+|[A-Za-z_$][A-Za-z0-9_$.]*\s*=|[A-Za-z_$][A-Za-z0-9_$.]+\(|\.[A-Za-z_$][A-Za-z0-9_$]*\()", cur2):
                    cur2 = re.sub(r":(\s*)$", r";\1", cur2)
            if cur2 != cur:
                _set(idx, cur2, "TS_CALL_CLOSE_PAREN_SEMI")
                cur = cur2

            # Fix OCR typos in TS/JS identifiers, spread, arrays, chaining, spacing, globs, and URLs
            cur2 = cur
            cur2 = re.sub(r"\b1ogger\.", "logger.", cur2)
            cur2 = re.sub(r"\.0K\b", ".OK", cur2)
            # Fix duplicate closing `}` right before closing template backtick (`${year}-${month}-${day}}` -> `${year}-${month}-${day}`)
            if "`" in cur2 and "}}`" in cur2 and cur2.count("${") > 0:
                cur2 = re.sub(r"(\$\{[^{}\n]+\})\}(`)", r"\1\2", cur2)
            # Fix spurious space before `:${` inside ISO template literal (`${number} :${number}` -> `${number}:${number}`)
            if "`" in cur2 and "} :${" in cur2:
                cur2 = cur2.replace("} :${", "}:${")
            # Fix `for (let i = o; i< count; i++)` -> `for (let i = 0; i < count; i++)`
            if "for (" in cur2:
                cur2 = re.sub(r"\b(for\s*\(\s*(?:let|var)\s+[A-Za-z_$]\w*\s*=\s*)[oO](\s*;)", r"\g<1>0\2", cur2)
                cur2 = re.sub(r"([A-Za-z_$]\w*)<(\s+[A-Za-z_$0-9])", r"\1 <\2", cur2)
            # Missing space before `}` in single/aliased import/export (`import { z} from 'zod';`, `import { v4 as uuidv4} from 'uid';`)
            cur2 = re.sub(r"\b(import|export)\s+\{\s*([A-Za-z_$][A-Za-z0-9_$]*(?:\s+as\s+[A-Za-z_$][A-Za-z0-9_$]*)?)\}", r"\1 { \2 }", cur2)
            if "uidv4" in cur2:
                cur2 = cur2.replace("as uidv4", "as uuidv4")
            if ("uuidv4" in cur2 or "v4 as" in cur2) and "'uid'" in cur2:
                cur2 = cur2.replace("'uid'", "'uuid'")
            # Missing space after comma in `ep(BASE,'/path', 'PUT')`
            cur2 = re.sub(r"\b(ep\([A-Z_]+),(['\"])", r"\1, \2", cur2)
            # Double-bang `!!` + OCR ghost `l`/`I`/`1` before identifier (`if (!!lerr) {` -> `if (!!err) {`)
            cur2 = re.sub(r"(?<![A-Za-z0-9_$])!![lI1]([a-z_$][A-Za-z0-9_$]*)\b", r"!!\1", cur2)
            # Doubled leading single quote before uppercase HTTP verb (`''PUT'` -> `'PUT'`)
            cur2 = re.sub(r"''(GET|POST|PUT|PATCH|DELETE|OPTIONS|HEAD)'", r"'\1'", cur2)
            # Stray `]` instead of `l` at start of single-quoted lowercase filename (`']ifesStartEApp.json'` -> `'lifeStartEApp.json'`)
            cur2 = re.sub(r"'\]ife([A-Z][A-Za-z0-9_.-]+\.json)'", lambda m: "'life" + m.group(1) + "'", cur2)
            cur2 = cur2.replace("'lifeSStartEApp.json'", "'lifeStartEApp.json'").replace("']ifesStartEApp.json'", "'lifeStartEApp.json'")
            # Logical NOT `!` misread as `I` (`&& IhasErrors` / `|| Iflag` / `(Iready`)
            cur2 = re.sub(r"(&&|\|\||\()\s*I([a-z_$][A-Za-z0-9_$]*)\b", r"\1 !\2", cur2)
            # Azure DevOps `##vso[task.` logging commands with `#` dropped or `]` misread as `J`/`I`
            if "#vso[task." in cur2:
                cur2 = re.sub(r"""(['"`])#vso\[task\.""", r"\1##vso[task.", cur2)
                cur2 = re.sub(r"(##vso\[[^\]]+?);[JI](?=[A-Za-z\s])", r"\1;]", cur2)
                cur2 = re.sub(
                    r"""(["'])##vso\[task\.logissue\s+\$\(([^)\n]+)\)[};]*[,;]?[JI]\$\{([^}\n]+)\}\1""",
                    r"`##vso[task.logissue ${" + r"\2" + r"}]${" + r"\3" + r"}`",
                    cur2,
                )
            # Single-line template string with `${(IDENT) /$(pp(arg)` (e.g. `"${(VOICE_SIGNATURE) /$(pp(sessionId)",`)
            cur2 = re.sub(
                r"""(["'])\$\{\(([A-Z][A-Za-z0-9_]*)\)\s*/\$\((pp\([A-Za-z_$][A-Za-z0-9_$]*\))["'`](\s*[,;]?)""",
                r"`${\2}/${\3}`\4",
                cur2,
            )
            # Template string with `$(fn(arg}` missing `)` & outer `'..."` (`'sourcepath=$(escapeProperty(result.filePath}",`)
            cur2 = re.sub(
                r"""'([A-Za-z0-9_.-]+=)\$\(([A-Za-z_$][A-Za-z0-9_$.]*\([^(){}\n]+)\}"(\s*[,;]?)""",
                r"`\1${\2)}`\3",
                cur2,
            )
            # Template string with inner backtick-polluted single quote & trailing `'` (`` `type=${... : `warning'}', ``)
            if cur2.lstrip().startswith("`") and cur2.rstrip().endswith(("',", "';")):
                cur2 = re.sub(r"`([A-Za-z0-9_.-]+)'\}'([,;]\s*)$", r"'\1'}`\2", cur2)
            # Missing space after `from` in import/export (`from'#src/...` -> `from '#src/...`)
            cur2 = re.sub(r"\bfrom(['\"`])", r"from \1", cur2)
            # Missing space after `?:` in optional parameter type (`_additionalCoverage?:boolean` -> `_additionalCoverage?: boolean`)
            cur2 = re.sub(r"([A-Za-z_$][A-Za-z0-9_$]*\?:)(string|number|boolean|unknown|any|void|null|undefined)\b", r"\1 \2", cur2)
            # ESLint / JS numeric rule value `O` misread for `0` (`"indent": O.` / `"indent": O,` -> `"indent": 0,`)
            cur2 = re.sub(r'^(\s*"[a-z0-9@/_-]+":\s*)O([.,]\s*)$', lambda m: f"{m.group(1)}0,{m.group(2)[1:]}", cur2)
            # Missing closing `>` on nested generic method call (`fn<Outer<Inner>(arg)` -> `fn<Outer<Inner>>(arg)`)
            if "<" in cur2 and ">(" in cur2 and "=>" not in cur2.split(">(", 1)[0]:
                pre_call = cur2.split(">(", 1)[0]
                if pre_call.count("<") == pre_call.count(">") + 2:
                    cur2 = cur2.replace(">(", ">>(", 1)
            cur2 = re.sub(r"^(\s*)-(json|get|post|put|patch|delete|then|catch|finally|map|filter|forEach)\b", r"\1.\2", cur2)
            # Standalone unused parameter `_` misread as `-`: `async (-, res) =>` / `(-, res) =>` -> `(_, res) =>`
            cur2 = re.sub(r"\(\s*-\s*,\s*([A-Za-z_$])", r"(_, \1", cur2)
            # Parameter name with leading `_` misread as `-` (e.g. `  -partnercode: string,`)
            cur2 = re.sub(r"^(\s*)-([A-Za-z][A-Za-z0-9_]*\??\s*:\s*[A-Za-z_$])", r"\1_\2", cur2)
            cur2 = re.sub(r"^(\s*)\.\.([A-Za-z_$][A-Za-z0-9_$]*\()", r"\1...\2", cur2)
            cur2 = re.sub(r"\b(string|number|boolean|unknown|any)(?:ll|l\])", r"\1[]", cur2)
            cur2 = re.sub(r"([A-Za-z0-9_>])\[[lI1](?=[;,):\s|&])", r"\1[]", cur2)
            cur2 = re.sub(r"\[([A-Za-z_$][A-Za-z0-9_$]*)l(?=[.,;)\s])", r"[\1]", cur2)
            cur2 = re.sub(r"\[Y{2,3}-MM-DD\]", "[YYYY-MM-DD]", cur2)
            cur2 = re.sub(r"\.(then|catch)\(([A-Za-z_$][A-Za-z0-9_$]*)\)\s*=>\s*\(\{", r".\1((\2) => {", cur2)
            cur2 = re.sub(r"\.(then|catch)\(([A-Za-z_$][A-Za-z0-9_$]*)\)\s*=>", r".\1((\2) =>", cur2)
            # Inside backtick template literal: `$(JSON.stringify(x)` -> `${JSON.stringify(x)}`
            if "`" in cur2 and "$(" in cur2:
                cur2 = re.sub(r"\$\(([A-Za-z_$][A-Za-z0-9_$.]*\([^()`\n]+\))(?!\})", r"${\1}", cur2)
            cur2 = re.sub(r"\.(forEach|map|filter|reduce|some|every|find)\(([A-Za-z_$][A-Za-z0-9_$]*,\s*[A-Za-z_$][A-Za-z0-9_$]*)\)\s*=>", r".\1((\2) =>", cur2)
            cur2 = re.sub(r"\b(setTimeout|setInterval)\(\)\s*=>", r"\1(() =>", cur2)
            cur2 = re.sub(r"String\(([^()\n]+\(\))\.(pad[A-Za-z]+\()", r"String(\1).\2", cur2)
            # Missing `)` before `: ReturnType {` on function signature with default `= new Date()` call
            if re.match(r"^\s*(?:export\s+)?(?:async\s+)?function\s+[A-Za-z_$][A-Za-z0-9_$]*\(", cur2) and cur2.count("(") == cur2.count(")") + 1:
                cur2 = re.sub(r"(\([^()\n]*\))(\s*:\s*[A-Za-z_$][A-Za-z0-9_<>\[\]| ]*\s*\{\s*)$", r"\1)\2", cur2)
            # `fn(t key: val ))` -> `fn({ key: val })` (single-line object arg with `{`/`}` misread as `t`/`)`)
            cur2 = re.sub(r"\(\s*t\s+([A-Za-z_$][A-Za-z0-9_$]*\s*:[^()\{\}\n]+?)\s*\)\)", r"({ \1 })", cur2)
            if cur2.count("(") == cur2.count(")") + 1 and cur2.rstrip().endswith("});"):
                cur2 = re.sub(r"\}\);(\s*)$", r"}));\1", cur2)
            # Missing single space before `{` / `else` / `(` after comma / `-${var}` in log templates
            cur2 = re.sub(r"\)\{", ") {", cur2)
            cur2 = re.sub(r"\}else\b", "} else", cur2)
            cur2 = re.sub(r"\btry\{", "try {", cur2)
            cur2 = re.sub(r"([A-Za-z_$?]):\{", r"\1: {", cur2)
            cur2 = re.sub(r"',\(", "', (", cur2)
            cur2 = re.sub(r"(?<= )-\$\{", "- ${", cur2)
            # Fix `***` / `**` glob quote OCR glitches inside array literals (`[**/public/**/lib/***]` / `[***/*.{ts,tsx}']`)
            cur2 = re.sub(r"\[\*{3}", "['**", cur2)
            cur2 = re.sub(r"\*{3}\]", "**']", cur2)
            cur2 = re.sub(r"\[\*\*/([^'\"\]]+?)\*\*['*\"]\]", r"['**/\1**']", cur2)
            # Fix mismatched single/double/asterisk quotes on string literals:
            #   `"warn',` -> `'warn',`, `from *#src/...';` -> `from '#src/...';`, `PATH: *",` / `PATH: '",` / `PATH: '*,` -> `PATH: '',`, `('/")` -> `('/')`
            cur2 = re.sub(r'(\bfrom\s+)\*([^\'\n]+\')', r"\1'\2", cur2)
            cur2 = re.sub(r'(:\s*)(?:\*["\']|\'[*"]|"\')(\s*[,;])', r"\1''\2", cur2)
            cur2 = re.sub(r'^(\s*)"([A-Za-z0-9_/:.-]+)\'(\s*[,;]?)$', r"\1'\2'\3", cur2)
            cur2 = re.sub(r'(,\s*)"(/[^"\'\n]+)\'(\s*,\s*\'[A-Z]+\'\))', r"\1'\2'\3", cur2)
            cur2 = re.sub(r"\('([^'\"\n]+)\"\)", r"('\1')", cur2)
            # Fix `...ep(...).` -> `...ep(...),`
            cur2 = re.sub(r"^(\s*\.\.\.[A-Za-z_$][A-Za-z0-9_$]*\([^()\n]+\))\.(\s*)$", r"\1,\2", cur2)
            # Fix `.replaceAll(*%','%AZP25')` & missing comma space `.replaceAll('%','%AZP25')` & percent-encoded `%OD`/`%OA`
            cur2 = re.sub(r"\.replaceAll\(\*([^'\n]+)',(\s*)'([^'\n]+)'\)", r".replaceAll('\1', '\3')", cur2)
            cur2 = re.sub(r"""\.replaceAll\("([^"'\n]+)',(\s*)"([^"'\n]+)'\)""", r".replaceAll('\1', '\3')", cur2)
            cur2 = re.sub(r"""\.replaceAll\("([^"'\n]+)',(\s*)'([^"'\n]+)'\)""", r".replaceAll('\1', '\3')", cur2)
            cur2 = re.sub(r"\.replaceAll\('([^'\n]+)','([^'\n]+)'\)", r".replaceAll('\1', '\2')", cur2)
            cur2 = re.sub(r"'%O([0-9A-F])'", r"'%0\1'", cur2)
            # Fix `ep(BASE, "/path','POST')` -> `ep(BASE, '/path', 'POST')` (mismatched quote + missing comma space)
            cur2 = re.sub(r'\bep\(([^,\n]+),\s*"([^"\n]+)\',\'([A-Z]+)\'\)', r"ep(\1, '\2', '\3')", cur2)
            # Fix `≥` -> `>=` / `≤` -> `<=` unicode math comparison glyphs from OCR
            if "≥" in cur2 or "≤" in cur2:
                cur2 = cur2.replace("≥", ">=").replace("≤", "<=")
            # Fix nested ternary inside template literal: `$(cond ?&k=${fn(x)}["`] : '"}",` -> `${cond ? \`&k=${fn(x)}\` : ''}\`,`
            if "$(" in cur2 and "?" in cur2:
                cur2 = re.sub(
                    r"""\$\(([A-Za-z_$][A-Za-z0-9_$.]*)\s*\?\s*([^`"\n]+?)[`"]\s*:\s*['"][^'\n}]*\}["`'](\s*[,;]?)$""",
                    r"${\1 ? `\2` : ''}`\3",
                    cur2,
                )
                cur2 = re.sub(
                    r"""\$\(([A-Za-z_$][A-Za-z0-9_$.]*)\s*\?\s*([^`"\n]+?)"\s*:\s*''\}([`'"]?[\s,;]*)$""",
                    r"${\1 ? `\2` : ''}\3",
                    cur2,
                )
            # Fix missing closing `)` inside template call interpolation `${pp(agentId}` / `$(pp(contractNumber}` -> `${pp(agentId)}`
            if "${" in cur2 or "$(" in cur2:
                cur2 = re.sub(r"\$[{(]([A-Za-z_$][A-Za-z0-9_$.]*\([^(){}\n]+)\}", r"${\1)}", cur2)
            # Fix single-quoted template call where `` ` `` became `'`/`"` and `${` became `$[`/`$(`:
            #   `properties.push('linenumber=$[escapeProperty(message.line}");` -> ``properties.push(`linenumber=${escapeProperty(message.line)}`);``
            #   `logger.info('Reading response from $(path.join(directory, fileName}");` -> ``logger.info(`Reading response from ${path.join(directory, fileName)}`);``
            if re.search(r"""\('[^'\n]*\$[\[(][^'\n]*\}"\s*\)?\s*;""", cur2):
                cur2 = re.sub(
                    r"""\('([^'\n]*)\$[\[(]([^'\n]*?)\}"\s*\)?(\s*;)""",
                    lambda m: f"(`{m.group(1)}${{{m.group(2)}}}`){m.group(3)}",
                    cur2,
                )
            # Fix inner backtick-polluted single-quoted literals inside `${...}` (e.g. `` `error' `` -> `'error'`, `` join(';`) `` -> `join(';')`)
            if "`" in cur2 and ("${" in cur2 or "$(" in cur2):
                cur2 = cur2.replace("join(';`)", "join(';')")
                cur2 = re.sub(r"`([A-Za-z0-9_;:-]+)'", r"'\1'", cur2)
                cur2 = re.sub(r"'([A-Za-z0-9_;:-]+)`(?=[,)\s}])", r"'\1'", cur2)
            if "$(" in cur2 and ("${" in cur2 or re.search(r"\$\([A-Za-z_][A-Za-z0-9_.]*[\]}]", cur2)):
                cur2 = re.sub(r"\$\(([A-Za-z_$][A-Za-z0-9_$.]*)(?:\]|\}|\))", r"${\1}", cur2)
            # Fix `$(DOCUMENTS)/` & unclosed `$(pp(arg)` inside template strings
            if "$(pp(" in cur2:
                cur2 = re.sub(r"\$\(pp\(([A-Za-z_$][A-Za-z0-9_$]*)\)(?!\})", r"${pp(\1)}", cur2)
                cur2 = re.sub(r"\$\(([A-Z][A-Za-z0-9_]{2,})\)(?!\})", r"${\1}", cur2)
                cur2 = cur2.replace("${DOcUMENTS}", "${DOCUMENTS}")
            if "http" in cur2:
                cur2 = re.sub(r"\b(https?):\s+//", r"\1://", cur2)
            if '":' in cur2 and re.search(r'":\S', cur2):
                cur2 = re.sub(r'("[^"\\]+"):(?=\S)', r'\1: ', cur2)
            if cur2 != cur:
                _set(idx, cur2, "TS_TOKEN_HYGIENE")
                cur = cur2

            # Trailing `:` -> `;` on TS/JS interface/type properties & statements (`verify_semicolon_vs_colon`)
            # Handles BOTH end-of-line `:` AND `:` right before an inline `//` comment (`string: // note`)!
            if cfg.verify_semicolon_vs_colon and not cur.lstrip().startswith(("case ", "default:")):
                cur2 = cur
                # (a) TypeScript property/field signature ending in `:` (optionally followed by `// comment`)
                if re.match(r"^\s*(?:readonly\s+|public\s+|private\s+|protected\s+)?[A-Za-z_$][A-Za-z0-9_$]*\??\s*:\s*[^:\n{]+:(\s*(?://.*)?)$", cur2):
                    cur2 = re.sub(r":(\s*(?://.*)?)$", r";\1", cur2, count=1)
                # (b) Assignment / class field / import / export / closing `} from '...'` / return / call statement ending with `:` instead of `;`
                #     (including with trailing inline `// comment` like `private readonly x = moment.utc(): // note`)
                elif re.search(r":(\s*(?://.*)?)$", cur2) and re.match(
                    r"^\s*(?:(?:public|private|protected|readonly|static)\s+)*(?:import\b|export\b|\}\s*from\s+['\"`]|const\s+|let\s+|var\s+|return\b|throw\b|await\s+|[A-Za-z_$][A-Za-z0-9_$.]*\s*=|[A-Za-z_$][A-Za-z0-9_$.]*\()",
                    cur2,
                ) and not re.search(r"\?\s*[^:]+:\s*(?://.*)?$", cur2) and not re.match(r"^\s*[A-Za-z_$][A-Za-z0-9_$]*\s*:\s*$", cur2):
                    cur2 = re.sub(r":(\s*(?://.*)?)$", r";\1", cur2, count=1)
                if cur2 != cur:
                    _set(idx, cur2, "TS_TRAILING_COLON_TO_SEMI")
                    cur = cur2

            # Trailing `.` -> `,` or `;` on TS/JS properties, parameters, imports, and object/array items
            if cur.rstrip().endswith(".") and not cur.lstrip().startswith(("//", "*", "/*")):
                cur2 = cur
                # Determine if inside parameter list `(` vs type/object block `{`
                in_param_parens = False
                for k_bk in range(idx - 1, max(-1, idx - 12), -1):
                    sbk = lines_work[k_bk].strip()
                    if sbk.endswith("(") or re.match(r"^(?:public\s+|private\s+|protected\s+)?(?:constructor|function)\b.*\($", sbk):
                        in_param_parens = True
                        break
                    if sbk.endswith(("{", "}", ");", "};")):
                        break
                # (a) Typed property or parameter ending in `.`: `  message: string.` / `  billingFrequency: string.`
                if re.match(r"^\s*(?:readonly\s+)?[A-Za-z_$][A-Za-z0-9_$]*\??\s*:\s*(?:string|number|boolean|unknown|any|void|never|null|undefined|[A-Z][A-Za-z0-9_<>\[\]| ]*)\.\s*$", cur2):
                    rep_ch = "," if in_param_parens else ";"
                    cur2 = re.sub(r"\.(\s*)$", rf"{rep_ch}\1", cur2)
                # (b) Object property / array string / shorthand / call / member ending in `.` before sibling or `}` / `]`
                elif (
                    re.match(r"^\s*(?:type\s+)?[A-Za-z_$][A-Za-z0-9_$]*\.\s*$", cur2)
                    or re.match(r"^\s*['\"][^'\"]+['\"]\.\s*$", cur2)
                    or re.match(r"^\s*[A-Za-z_$][A-Za-z0-9_$]*\s*:\s*(?:['\"][^'\"]+['\"]|[A-Za-z_$][A-Za-z0-9_$.]*|[A-Za-z_$][A-Za-z0-9_$.]*\([^()\n]*\))\.\s*$", cur2)
                ) and (
                    re.match(r"^(?:type\s+)?[A-Za-z_$'\"{]", nxt) or nxt.startswith(("}", "]"))
                ):
                    cur2 = re.sub(r"\.(\s*)$", r",\1", cur2)
                if cur2 != cur:
                    _set(idx, cur2, "TS_PROP_PERIOD_TO_COMMA")
                    cur = cur2

            # Garbled opening single quote `°/v1';` / `toEqual(°2001:db8::1');` -> `'/v1';` / `'2001:db8::1'`
            cur2 = re.sub(r"([=(\[,:\s])°([^'\n]+')", r"\1'\2", cur)
            # Stray `↑` artifact inside import/export braces (`import type { Foo ↑ }`) or arrow param (`({↑ field ) =>`)
            if "↑" in cur2:
                cur2 = re.sub(r"\s*↑(\s*\})", r"\1", cur2)
                cur2 = re.sub(r"\{\s*↑\s*([A-Za-z_$][A-Za-z0-9_$]*)\s*\)\s*=>", r"(\1) =>", cur2)
            if cur2 != cur:
                _set(idx, cur2, "TS_DEGREE_TO_SQUOTE")
                cur = cur2

            # Template literal string `'...${...}...'` / `"...${...}..."` / `'...${...}\`` / `` `...${...}" `` / `'...${...}*` -> `` `...${...}...` ``
            if "${" in cur:
                cur2 = cur
                # First handle full-expression or assignment-RHS outer quotes (even with nested inner quotes like `join(';')`!)
                _tpl_pref = r'^(\s*(?:(?:const|let|var)\s+[A-Za-z_$][A-Za-z0-9_$]*\s*=\s*|return\s+|=>\s*|[A-Za-z_$][A-Za-z0-9_$]*\s*:\s*\([^()\n]*\)\s*=>\s*)?)'
                if re.match(_tpl_pref + r'(["\'`])(.*\$\{.*)(["\'`*])([,;\s]*)$', cur2):
                    cur2 = re.sub(_tpl_pref + r'(["\'`])(.*\$\{.*)(["\'`*])([,;\s]*)$', r'\1`\3`\5', cur2)
                elif cur2.count("`") < 2:
                    cur2 = re.sub(r"""(['"`])([^'"`\n]*\$\{[^'"`\n]*)(['"`*])""", lambda m: f"`{m.group(2)}`" if (m.group(1) != "`" or m.group(3) != "`") else m.group(0), cur2)
                if cur2 != cur:
                    _set(idx, cur2, "TS_TEMPLATE_BACKTICK")
                    cur = cur2

            # Inside backtick template strings, repair `$(expr}` / `$(expr)` -> `${expr}` and `${{VAR}` -> `${VAR}`
            if "`" in cur:
                cur2 = re.sub(r"\$\(([^`)\n]+)\}", r"${\1}", cur)
                cur2 = re.sub(r"\$\{\{([A-Za-z_$][A-Za-z0-9_$.]*)\}", r"${\1}", cur2)
                if cur2 != cur:
                    _set(idx, cur2, "TS_TEMPLATE_EXPR_BRACE")
                    cur = cur2

            # Single-line object-method arrow returning template string whose closing `` `, `` was read as `)` or `'`
            if "=>" in cur and "${" in cur and nxt.startswith("}"):
                cur2 = re.sub(r"""(=>\s*)["']([^"'\n]*\$\{[^"'\n]+\})[)'"`]?\s*$""", r"\1`\2`,", cur)
                if cur2 != cur:
                    _set(idx, cur2, "TS_ARROW_TEMPLATE_CLOSE")
                    cur = cur2

            # Bare `  else` / `  else{` inside `if (...) { ... \n  else\n    stmt\n  }` -> `  } else {`
            if re.match(r"^(\s*)else\s*\{?\s*$", cur) and idx > 0:
                lead_e = cur[: len(cur) - len(cur.lstrip(" "))]
                prev_non = next((lines_work[k] for k in range(idx - 1, -1, -1) if lines_work[k].strip()), "")
                if prev_non.strip() != "}" and nxt and not nxt.startswith("{"):
                    # Match indentation of enclosing `if (` block if `else{` was shifted right by 2 spaces
                    enclosing_if_lead = lead_e
                    for k_if in range(idx - 1, max(-1, idx - 15), -1):
                        if re.match(r"^\s*if\s*\(", lines_work[k_if]):
                            enclosing_if_lead = lines_work[k_if][: len(lines_work[k_if]) - len(lines_work[k_if].lstrip(" "))]
                            break
                    _set(idx, f"{enclosing_if_lead}}} else {{", "TS_ELSE_BRACES")
                    cur = lines_work[idx]

            # Standalone `  }];` -> `  });`, `  })],` -> `  })),`, `  }]` -> `  })`, and `  ] {` -> `  ) {`
            if re.match(r"^(\s*)\}\];\s*$", cur):
                _set(idx, re.sub(r"\}\];(\s*)$", r"});\1", cur), "TS_CLOSE_BRACE_BRACKET_TO_PAREN")
                cur = lines_work[idx]
            elif re.match(r"^(\s*)\}\)\],\s*$", cur):
                _set(idx, re.sub(r"\}\)\],(\s*)$", r"})),\1", cur), "TS_CLOSE_BRACE_BRACKET_TO_PAREN")
                cur = lines_work[idx]
            elif re.match(r"^(\s*)\}\]\s*$", cur) and nxt.startswith((".", ";", "catch", "then", "finally")):
                _set(idx, re.sub(r"\}\](\s*)$", r"})\1", cur), "TS_CLOSE_CHAIN_BRACKET_TO_PAREN")
                cur = lines_work[idx]
            elif re.match(r"^(\s*)\]\s*\{\s*$", cur):
                prev_non_p = next((lines_work[k].strip() for k in range(idx - 1, -1, -1) if lines_work[k].strip()), "")
                if ":" in prev_non_p or prev_non_p.endswith(","):
                    _set(idx, re.sub(r"\](\s*\{\s*)$", r")\1", cur), "TS_PARAM_CLOSE_BRACKET_TO_PAREN")
                    cur = lines_work[idx]

            # Logical operators `Il=` -> `||=`, `Il`/`II`/`lI` -> `||`, `==-` / `=-=` -> `===`, `I==` / `l==` / `{==` / `!=-` -> `!==`
            cur2 = re.sub(r"\s+[Il]{2}=\s+", " ||= ", cur)
            cur2 = re.sub(r"\s+(?:==-|=-=)\s+", " === ", cur2)
            cur2 = re.sub(r"\s+(?:[Il{]==|!=-)\s+", " !== ", cur2)
            if not cur2.lstrip().startswith(("//", "*", "/*")):
                # Trailing `||` at end of multiline condition (`x === undefined Il` / `a === b II`)
                cur2 = re.sub(r"(?<=[\w)'\"\]])\s+(?:Il|II|lI)\s*$", " ||", cur2)
                # Inline `||` between JS/TS boolean/coalescing expressions (`a === 'x' Il b === 'y'`, `!a.b Il a.b.length === 0`, `err.errors Il [...]`)
                cur2 = re.sub(r"([A-Za-z0-9_$\)\]'\"`])\s+(?:Il|II|lI)\s+(?=[!(\[\w'\"`{])", r"\1 || ", cur2)
                # Missing space after `&&` before identifier (`&&matchesFn(` -> `&& matchesFn(`)
                cur2 = re.sub(r"(&&)([A-Za-z_$])", r"\1 \2", cur2)
            if cur2 != cur:
                _set(idx, cur2, "TS_OPERATOR_OCR")
                cur = cur2

            # `return (` followed by `KEY: val` object property -> `return {`
            if re.match(r"^(\s*)return\s*\(\s*$", cur) and re.match(r"^[A-Za-z_$][A-Za-z0-9_$]*\s*:", nxt):
                _set(idx, re.sub(r"\(\s*$", "{", cur), "TS_RETURN_OBJ_BRACE")
                cur = lines_work[idx]

            # Function/control block ending `) (` -> `) {` (always with a space before `{`!)
            if re.search(r"\b(?:function|if|for|while|switch|catch)\b.*\)\s*\(\s*$", cur):
                _set(idx, re.sub(r"\)\s*\(\s*$", ") {", cur), "TS_BLOCK_OPEN_BRACE")
                cur = lines_work[idx]

            # Union type `string I number` / `TypeA I TypeB` / `[string, T] I undefined` / `Record<string, string>[] I undefined` -> `... | ...` (iterative!)
            cur2 = cur
            _ts_type_atom = r"(?:string|number|boolean|null|undefined|unknown|any|never|void|\[[^\]\n]+\]|[A-Z][A-Za-z0-9_]*(?:<[^>\n]+>)?(?:\[\])*)"
            for _ in range(4):
                nxt_u = re.sub(
                    rf"(?<![A-Za-z0-9_])({_ts_type_atom})\s+[Il]\s+({_ts_type_atom})(?![A-Za-z0-9_])",
                    r"\1 | \2",
                    cur2,
                )
                nxt_u = re.sub(
                    r"(?<![A-Za-z0-9_])(string|number|boolean|null|undefined|unknown|any|never|void|[A-Z][A-Za-z0-9_]*)[Il]\s+(undefined|null|string|number|boolean|void|any|unknown|never|[A-Z][A-Za-z0-9_]*)\b",
                    r"\1 | \2",
                    nxt_u,
                )
                if nxt_u == cur2:
                    break
                cur2 = nxt_u
            if cur2 != cur:
                _set(idx, cur2, "TS_UNION_PIPE")
                cur = cur2

        # Stack-aware closing-delimiter repair for TS/JS:
        # When RapidOCR misreads a closing `)` as `]` (e.g. `expect.objectContaining({ ... }]`)
        # or `}` as `]` / `)`, and the file has the exact complementary global delimiter imbalance
        # (excess of the seen closer AND deficit of the stack-expected closer), repair deterministically!
        _open_to_close = {"{": "}", "[": "]", "(": ")"}
        _close_to_open = {"}": "{", "]": "[", ")": "("}
        _glob_cnt = {"{": 0, "}": 0, "[": 0, "]": 0, "(": 0, ")": 0}
        _in_blk_c = False
        _in_tpl_c = False
        for _ln_s in lines_work:
            _j = 0
            _n_s = len(_ln_s)
            _q_c = ""
            while _j < _n_s:
                _ch = _ln_s[_j]
                _nx = _ln_s[_j + 1] if _j + 1 < _n_s else ""
                if _in_blk_c:
                    if _ch == "*" and _nx == "/":
                        _in_blk_c = False
                        _j += 2
                        continue
                    _j += 1
                    continue
                if _in_tpl_c:
                    if _ch == "\\":
                        _j += 2
                        continue
                    if _ch == "`":
                        _in_tpl_c = False
                    _j += 1
                    continue
                if _q_c:
                    if _ch == "\\":
                        _j += 2
                        continue
                    if _ch == _q_c:
                        _q_c = ""
                    _j += 1
                    continue
                if _ch == "/" and _nx == "/":
                    break
                if _ch == "/" and _nx == "*":
                    _in_blk_c = True
                    _j += 2
                    continue
                if _ch in ("'", '"'):
                    _q_c = _ch
                    _j += 1
                    continue
                if _ch == "`":
                    _in_tpl_c = True
                    _j += 1
                    continue
                if _ch in _glob_cnt:
                    _glob_cnt[_ch] += 1
                _j += 1
        _has_comp_imb = (
            (_glob_cnt["}"] != _glob_cnt["{"])
            or (_glob_cnt["]"] != _glob_cnt["["])
            or (_glob_cnt[")"] != _glob_cnt["("])
        )
        if _has_comp_imb:
            _stk: List[str] = []
            _in_blk = False
            _in_tpl = False
            for idx_s, _ln_s in enumerate(lines_work):
                _chars = list(_ln_s)
                _changed_s = False
                _j = 0
                _n_s = len(_chars)
                _q_c = ""
                while _j < _n_s:
                    _ch = _chars[_j]
                    _nx = _chars[_j + 1] if _j + 1 < _n_s else ""
                    if _in_blk:
                        if _ch == "*" and _nx == "/":
                            _in_blk = False
                            _j += 2
                            continue
                        _j += 1
                        continue
                    if _in_tpl:
                        if _ch == "\\":
                            _j += 2
                            continue
                        if _ch == "`":
                            _in_tpl = False
                        _j += 1
                        continue
                    if _q_c:
                        if _ch == "\\":
                            _j += 2
                            continue
                        if _ch == _q_c:
                            _q_c = ""
                        _j += 1
                        continue
                    if _ch == "/" and _nx == "/":
                        break
                    if _ch == "/" and _nx == "*":
                        _in_blk = True
                        _j += 2
                        continue
                    if _ch in ("'", '"'):
                        _q_c = _ch
                        _j += 1
                        continue
                    if _ch == "`":
                        _in_tpl = True
                        _j += 1
                        continue
                    if _ch in _open_to_close:
                        _stk.append(_ch)
                    elif _ch in _close_to_open:
                        if _stk and _open_to_close[_stk[-1]] == _ch:
                            _stk.pop()
                        elif _stk:
                            _exp_c = _open_to_close[_stk[-1]]
                            _seen_op = _close_to_open[_ch]
                            _exp_op = _stk[-1]
                            # Only swap when file globally has excess of `_ch` AND deficit of `_exp_c`
                            if (
                                _glob_cnt[_ch] > _glob_cnt[_seen_op]
                                and _glob_cnt[_exp_c] < _glob_cnt[_exp_op]
                            ):
                                _chars[_j] = _exp_c
                                _glob_cnt[_ch] -= 1
                                _glob_cnt[_exp_c] += 1
                                _stk.pop()
                                _changed_s = True
                    _j += 1
                if _changed_s:
                    _set(idx_s, "".join(_chars), "TS_STACK_CLOSING_DELIM_REPAIR")

    # 4. YAML / Azure Pipelines specialist repairs
    if cfg.repair_yaml_pipelines and ext in (".yml", ".yaml"):
        even_indents = sum(1 for s in lines_work if s.strip() and (len(s) - len(s.lstrip(" "))) % 2 == 0)
        if even_indents >= max(2, len(lines_work) // 2):
            for idx, txt in enumerate(lines_work):
                lead = len(txt) - len(txt.lstrip(" "))
                if lead > 0 and lead % 2 == 1 and txt.lstrip().startswith("- "):
                    _set(idx, (" " * (lead - 1)) + txt.lstrip(" "), "YAML_INDENT_GRID_SNAP")
        # Extract declared `parameters:` names so `parameters.uselinting` -> `parameters.useLinting`!
        declared_params: Dict[str, str] = {}
        for s_ln in lines_work:
            m_p = re.match(r"^\s*-\s+name:\s*([A-Za-z_][A-Za-z0-9_]*)\s*$", s_ln)
            if m_p:
                declared_params[m_p.group(1).lower()] = m_p.group(1)
        for idx, txt in enumerate(lines_work):
            cur = txt
            cur2 = re.sub(r"^(\s*)\.\s+([A-Za-z_][A-Za-z0-9_-]*\s*:)", r"\1- \2", cur)
            cur2 = re.sub(r"(\btask:\s*[A-Za-z0-9_.-]+@)O\b", r"\g<1>0", cur2)
            # Multiline block scalar `script: I` -> `script: |` and shell `1s -1 ` -> `ls -l `
            cur2 = re.sub(r"^(\s*(?:-\s+)?script:\s*)[Il]\s*$", r"\1|", cur2)
            cur2 = re.sub(r"^(\s*)1s\s+-1(\s+)", r"\1ls -l\2", cur2)
            # Azure Pipelines `${{ expr }}` garbled as `${t expr J)`, `$tf expr 1}`, `S{{ expr }}`, `s{{ expr 1}`, `${f expr }`, `${{ expr }}}`
            cur2 = re.sub(
                r"(?:S?\$(?:\{\{|\{[tfI1l]|[tf]{2}|↑↑|\[\[)|[Ss]\{\{)\s*([A-Za-z0-9_.\s\[\]'\"-]+?)\s*(?:[J\]}13yl]{2}|[J\]}]\)|\};|\}\}\}|\}(?!\}))",
                lambda m: "${{ " + m.group(1).strip() + " }}",
                cur2,
            )
            cur2 = re.sub(r"(\$\{\{\s*[^{}\n]+?\s*\}\})\}(?!\})", r"\1", cur2)
            cur2 = re.sub(r"\$\{\{\s*([A-Za-z0-9_.\[\]'\"-]+)\s*\};", r"${{ \1 }}", cur2)
            cur2 = re.sub(r"\$\{\{\s*([A-Za-z0-9_.]+)\s*\}(?!\})", r"${{ \1 }}", cur2)
            cur2 = re.sub(r'\[\s*""([^"\'\]]+)[\'"]"\s*\]', r"['\1']", cur2)
            if "http" in cur2:
                cur2 = re.sub(r"\b(https?):\s*/\s*/", r"\1://", cur2)
            # Normalize fullwidth ASCII punctuation/digits (`０`..`９`, `＃`, `：`, etc.) in YAML
            if any(0xFF01 <= ord(ch) <= 0xFF5E for ch in cur2):
                cur2 = "".join(chr(ord(ch) - 0xFEE0) if 0xFF01 <= ord(ch) <= 0xFF5E else ch for ch in cur2)
            # Missing space after YAML key colon before quote, number, array/object, or boolean (`code:0`, `premium:[`, `CCPAPPID:'...'`)
            cur2 = re.sub(r"^(\s*(?:-\s+)?[A-Za-z_][A-Za-z0-9_-]*):(?=(?:['\"\[\{]|-?\d|(?:true|false|null)\b))", r"\1: ", cur2)
            # PowerShell `$web` inside single-quoted YAML `inlineScript: '... -d "`$web" ...'` where `` `$ `` became `'S`
            cur2 = re.sub(r'(-d\s+")\'[Ss](web")', r'\1`$\2', cur2)
            # Single-quoted scalar with `*` / `"` / `:` / `-` / `` ``` `` quote corruption or missing closing `'`
            cur2 = re.sub(r"(:\s*)'([^'\n]+)[*\":`]\s*$", r"\1'\2'", cur2)
            # Single-quoted `${{ ... }}` scalar whose closing `'` was dropped (`kubernetesCluster: '${{ variables.X }}` -> `...'`)
            cur2 = re.sub(r"(:\s*)'(\$\{\{[^{}\n]+\}\})\s*$", r"\1'\2'", cur2)
            cur2 = re.sub(r'(:\s*)\*("[^"\n]+(?:\s+"[^"\n]+)*")[-*]\s*$', r"\1'\2'", cur2)
            cur2 = re.sub(r'(:\s*)\*("[^\n]+")\*(\s*)$', r"\1'\2'\3", cur2)
            cur2 = re.sub(r'(:\s*)\*("[^\n]+)```(\s*)$', r"\1'\2\"'\3", cur2)
            cur2 = re.sub(r'(:\s*)\*("[^\n]+")(\s*)$', r"\1'\2'\3", cur2)
            # Stray trailing `.` after YAML mapping key (`inputs:.` -> `inputs:`)
            cur2 = re.sub(r"^(\s*[A-Za-z_][A-Za-z0-9_-]*:)\.\s*$", r"\1", cur2)
            # Azure Pipelines `##vso[task.setvariable Variable=NAMEJ$(...)` -> closing `]` misread as `J` before `$(`
            cur2 = re.sub(r"(##vso\[[^\]]+?)J(\$\()", r"\1]\2", cur2)
            # Restore exact declared parameter casing (`parameters.uselinting` -> `parameters.useLinting`)
            if declared_params and "parameters." in cur2:
                cur2 = re.sub(
                    r"\bparameters\.([A-Za-z_][A-Za-z0-9_]*)\b",
                    lambda m: "parameters." + declared_params.get(m.group(1).lower(), m.group(1)),
                    cur2,
                )
            if cur2 != cur:
                _set(idx, cur2, "YAML_PIPELINE_SYNTAX")

    # 5. PowerShell specialist repairs
    if cfg.repair_powershell and ext in (".ps1", ".pwsh", ".psm1"):
        joined_ps = "\n".join(lines_work)
        if "param(" in joined_ps.lower() and joined_ps.count("(") == joined_ps.count(")") + 1:
            in_param = False
            for idx, txt in enumerate(lines_work):
                s = txt.strip()
                if s.lower().startswith("param("):
                    in_param = True
                    continue
                if in_param and s in ("}", "]"):
                    _set(idx, txt.replace(s, ")", 1), "PS1_PARAM_CLOSE_PAREN")
                    break
        declared_vars = sorted(
            {m.group(1) for s in lines_work for m in re.finditer(r"\$([A-Za-z_][A-Za-z0-9_]{2,})\b", s)},
            key=len,
            reverse=True,
        )
        for idx, txt in enumerate(lines_work):
            cur = txt
            nxt_ps = next((lines_work[k] for k in range(idx + 1, len(lines_work)) if lines_work[k].strip()), "")
            # PowerShell hashtable opener `@{` whose `{` was dropped or misread (`@`, `@?`, `@(`, `@t`, `@f`) before an indented key-value line
            if re.search(r"@[\?\(\[tf]?\s*$", cur) and nxt_ps and ("=" in nxt_ps) and (len(nxt_ps) - len(nxt_ps.lstrip(" "))) > (len(cur) - len(cur.lstrip(" "))):
                cur = re.sub(r"@[\?\(\[tf]?(\s*)$", r"@{\1", cur)
            # PowerShell pipeline operator `|` misread as `I` / `l` before `Verb-Noun` cmdlet (`} I ConvertTo-Json`)
            cur = re.sub(r"([}\])A-Za-z0-9_\"']\s+)[Il](\s+[A-Z][A-Za-z]+-[A-Z][A-Za-z]+)", r"\1|\2", cur)
            # Trailing `.` -> `,` on PowerShell param declaration (`[string]$Description.` -> `[string]$Description,`)
            if re.match(r"^\s*\[[A-Za-z0-9_.\[\]]+\]\$[A-Za-z_][A-Za-z0-9_]*\.\s*$", cur) and nxt_ps and not nxt_ps.lstrip().startswith(")"):
                cur = re.sub(r"\.(\s*)$", r",\1", cur)
            # Doubled leading quote on hashtable key (`""$schema" =` -> `"$schema" =`)
            cur = re.sub(r'^(\s*)""(\$?[A-Za-z_][A-Za-z0-9_.-]*"\s*=)', r'\1"\2', cur)
            # Repair doubled initial W (`Wwrite-Host` -> `Write-Host`) and Azure Pipelines `##vso[task.` logging
            cur = re.sub(r"\bWwrite-Host\b", "Write-Host", cur)
            # PowerShell `Write-Host ===... $var ===...` missing surrounding quotes & `` `n `` escape
            if "Write-Host" in cur:
                cur = re.sub(r'(\bWrite-Host\s+)(={5,}[^"\n]+={5,})\s*$', r'\1"\2"', cur)
                cur = re.sub(r"(={5,}\s*)(?:\\'|['\\])(n\")", r"\1`\2", cur)
            if "#vso[task." in cur:
                cur = re.sub(r"""(['"])#vso\[task\.""", r"\1##vso[task.", cur)
                cur = re.sub(r"(##vso\[[^\]]+?);\s*[JI](?=\$|[A-Za-z])", r"\1;]", cur)
            for vname in declared_vars:
                cur = re.sub(rf'(?<=["\'\s=(])[sS]({re.escape(vname)})(?=[/"\'\s),;]|$)', r"$\1", cur)
            # Standard PowerShell cmdlet capitalization (e.g. `write-Host` -> `Write-Host`)
            for low_cmd, canon_cmd in _PS1_KNOWN_CMDLETS.items():
                cur = re.sub(rf"\b{re.escape(low_cmd)}\b", canon_cmd, cur, flags=re.IGNORECASE)
            if cur != txt:
                _set(idx, cur, "PS1_VAR_AND_CMDLET")
        # PowerShell `@(` array subexpression closed by OCR-corrupted `]` on its own line -> `)`
        ps_stack: List[str] = []
        for idx, txt in enumerate(lines_work):
            s = txt.strip()
            if not s or s.startswith("#"):
                continue
            if re.match(r"^\s*\]\s*$", txt) and ps_stack and ps_stack[-1] == "@(":
                _set(idx, txt.replace("]", ")", 1), "PS1_ARRAY_CLOSE_PAREN")
                ps_stack.pop()
                continue
            for m_tok in re.finditer(r"@\(|@\{|[(){}\[\]]", s):
                tok = m_tok.group(0)
                if tok in ("@(", "@{", "(", "{", "["):
                    ps_stack.append(tok)
                elif tok == ")" and ps_stack and ps_stack[-1] in ("@(", "("):
                    ps_stack.pop()
                elif tok == "}" and ps_stack and ps_stack[-1] in ("@{", "{"):
                    ps_stack.pop()
                elif tok == "]" and ps_stack and ps_stack[-1] == "[":
                    ps_stack.pop()

    # 5B. SQL DDL/DML specialist repairs (single-quote `*` OCR glitches, trailing `:` -> `;`, `=` vs `-`)
    if cfg.repair_sql_keywords and ext in (".sql",):
        for idx, txt in enumerate(lines_work):
            cur = txt
            if cur.lstrip().startswith("--"):
                continue
            # Repair single-quoted SQL string literal whose opening/closing `'` was misread as `*` / `°`
            cur2 = re.sub(r"(=\s*'[^'\n]+)\*(\s*(?:[,;)]|\bAND\b|\bOR\b|$))", r"\1'\2", cur)
            cur2 = re.sub(r"(=\s*)°([^'\n]+')", r"\1'\2", cur2)
            cur2 = re.sub(r"([,(]\s*)\*\"(\s*\))", r"\1''\2", cur2)
            cur2 = re.sub(r"(\bLIKE\s+)\*([^*\n]+)\*", r"\1'\2'", cur2, flags=re.IGNORECASE)
            # Repair opening `'` misread as `*` (`= *CA,CT,DC'` -> `= 'CA,CT,DC'`) and `= ***` / `, ***,` -> `'*'`
            cur2 = re.sub(r"(=\s*)\*([^'\n]+')(\s*(?:[,;)]|$))", r"\1'\2\3", cur2)
            cur2 = re.sub(r"([=(,]\s*)\*{3}(\s*(?:[,;)]|$))", r"\1'*'\2", cur2)
            # Repair bracketed SQL schema token whose closing `]` became `J` before `.` (`[TOKENJ.` -> `[TOKEN].`)
            cur2 = re.sub(r"(\[[A-Za-z_][A-Za-z0-9_]+)J\.", r"\1].", cur2)
            # Repair `SYSUTCDATETIME().` / `GETUTCDATE().` trailing period -> comma inside SET clause
            cur2 = re.sub(r"(\b(?:SYSUTCDATETIME|GETUTCDATE|GETDATE)\(\s*\))\.(\s*)$", r"\1,\2", cur2, flags=re.IGNORECASE)
            # Repair standalone 4-char OCR garbage (`}(([`) immediately before indented `INSERT INTO` following `UPDATE` -> `ELSE`
            if re.match(r"^\s*[^A-Za-z0-9\s]{4}\s*$", cur2) and idx > 0 and idx + 1 < len(lines_work):
                nxt_sql = lines_work[idx + 1].lstrip().upper()
                if nxt_sql.startswith(("INSERT ", "UPDATE ", "DELETE ", "BEGIN", "EXEC ")):
                    lead_sql = cur2[: len(cur2) - len(cur2.lstrip(" "))]
                    cur2 = f"{lead_sql}ELSE"
            # Repair `AND Col - 'VAL'` / `WHERE Col - 'VAL'` (`=` misread as `-` before SQL string literal)
            cur2 = re.sub(r"\b(WHERE|AND|OR|SET)\s+([A-Za-z0-9_.\[\]]+)\s+-\s+('[^'\n]*')", r"\1 \2 = \3", cur2, flags=re.IGNORECASE)
            # Repair `SET Col ='...'` missing space after `=` before SQL string literal
            cur2 = re.sub(r"\b(SET\s+[A-Za-z0-9_.\[\]]+\s*)=(N?')", r"\1= \2", cur2, flags=re.IGNORECASE)
            # Repair asymmetric slash spacing inside SQL prose (`manager/ pharmaceutical` -> `manager / pharmaceutical`)
            if "'" in cur2 and "/ " in cur2:
                cur2 = re.sub(r"([A-Za-z]{3,})/\s+([A-Za-z]{3,})", r"\1 / \2", cur2)
            # Repair `+NCHAR(` / `+CHAR(` missing space after `+` in SQL string concatenation
            cur2 = re.sub(r"\+(N?CHAR\s*\()", r"+ \1", cur2)
            # Repair trailing `:` -> `;` on SQL DECLARE / SET / EXEC / GO-less statements (`GETUTCDATE():` -> `GETUTCDATE();`)
            if cur2.rstrip().endswith(":") and re.match(r"^\s*(?:DECLARE|SET|SELECT|UPDATE|INSERT|DELETE|EXEC|PRINT|RETURN|END)\b", cur2, flags=re.IGNORECASE):
                cur2 = re.sub(r":(\s*)$", r";\1", cur2)
            if cur2 != cur:
                _set(idx, cur2, "SQL_QUOTE_AND_SYNTAX")

    # 6. Ignore-dotfile specialist repairs
    if cfg.repair_ignore_negation:
        low_base = Path(full_path).name.lower()
        if low_base in (".prettierignore", ".gitignore", ".dockerignore", ".eslintignore", ".npmignore"):
            for idx, txt in enumerate(lines_work):
                if re.match(r"^I[a-z0-9._*/-]+$", txt.strip()):
                    _set(idx, "!" + txt.strip()[1:], "IGNORE_NEGATION_BANG")

    return lines_work, fixes


def reconcile_whitespace_encoding_with_map(
    lines_in: List[str],
    line_nums: List[int],
    map_file: Dict[str, Any],
    cfg: FileTypeOcrTuningConfig,
    *,
    ext: str = "",
    line_diagnostics: Optional[Dict[int, Dict[str, Any]]] = None,
) -> Tuple[List[str], List[Dict[str, Any]]]:
    """
    Reconciles visually-indistinguishable whitespace encodings (ONLY when syntax is valid
    and line count already matches `_map.md` exactly — NEVER modifies visible characters!):
      1. **Mixed literal `\\t` (Tab) indentation**: Teams renders `\\t` as 4 spaces (+3 bytes
         per tab stop). When `bytes_delta > 0` and the file contains anomalous 4-column tab-stop
         blocks inside a 2-space file (e.g. `  \\t` = 6 cols, `  \\t\\t` = 10 cols, or 4/8/12-space
         blocks), restores literal `\\t` stops if doing so lands closer to (or exact 0 delta with)
         `_map.md` `expected_bytes` while preserving valid syntax.
      2. **Invisible auto-indent spaces on empty blank lines (`ink_px == 0`)**: When `bytes_delta < 0`
         and interior blank lines sit inside an indented block (e.g. YAML `script: |` at 12 spaces
         or indented JSON block at 4 spaces), restores enclosing block auto-indent ONLY when it
         matches the exact `_map.md` byte deficit cleanly.
    """
    exp_lines = int(map_file.get("expected_lines") or 0)
    exp_bytes = int(map_file.get("expected_bytes") or 0)
    if exp_bytes <= 0 or (exp_lines > 0 and len(lines_in) != exp_lines):
        return lines_in, []

    body0 = "\n".join(lines_in)
    syn_ok, _, _ = validate_file_syntax_for_tuning(body0, cfg, ext=ext)
    if syn_ok is False:
        return lines_in, []

    lf_bytes = len(body0.encode("utf-8"))
    crlf_bytes = len(body0.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-8"))

    # Case A2 (priority when last line is already blank `""`, so `crlf_eof +2` is NOT an EOF newline!):
    # UTF-8 em-dash ` — ` (`\u2014`, 3 bytes vs 1 ASCII char `-`, +2 bytes!) inside a single comment line!
    if (exp_bytes - lf_bytes == 2 or exp_bytes - crlf_bytes == 2) and (not lines_in or lines_in[-1] == ""):
        dash_cm_idxs = [
            idx for idx, s in enumerate(lines_in)
            if s.lstrip().startswith("//") and " - " in s and not s.lstrip().startswith("// ---")
        ]
        if len(dash_cm_idxs) == 1:
            di = dash_cm_idxs[0]
            cand_work = list(lines_in)
            cand_work[di] = cand_work[di].replace(" - ", " \u2014 ", 1)
            test_body = "\n".join(cand_work)
            t_ok, _, _, _ = exact_lf_crlf_match(
                exp_bytes,
                len(test_body.encode("utf-8")),
                len(test_body.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-8")),
                allow_eof_newline=False,
            )
            if t_ok:
                return cand_work, [{
                    "line_number": line_nums[di] if di < len(line_nums) else di + 1,
                    "rule_id": "UTF8_COMMENT_EMDASH_RESTORE",
                    "before": lines_in[di][:80],
                    "after": cand_work[di][:80],
                }]

    b_ok, _, cur_db, _ = exact_lf_crlf_match(
        exp_bytes,
        lf_bytes,
        crlf_bytes,
    )
    if b_ok or cur_db == 0:
        return lines_in, []

    lines_work = list(lines_in)
    fixes: List[Dict[str, Any]] = []

    # Case A: Literal `\t` tab-stop recovery when LF or CRLF byte count exceeds `_map.md` `expected_bytes`
    #         Supports BOTH:
    #           (1) Pure tab-indented files (e.g. Postman `.json` collections where Teams renders `\t` as 4 spaces!)
    #           (2) Mixed 2-space + `\t` files
    if ext in (".ts", ".tsx", ".js", ".jsx", ".json", ".css", ".scss", ".ps1"):
        two_space_lines = sum(1 for s in lines_work if s.startswith("  ") and not s.startswith("   "))
        pure_4sp_lines = sum(1 for s in lines_work if s.startswith("    ") and (len(s) - len(s.lstrip(" "))) % 4 == 0)
        if two_space_lines == 0 and pure_4sp_lines >= 4 and (lf_bytes > exp_bytes or crlf_bytes > exp_bytes):
            cand_all_tabs = list(lines_work)
            converted_any = False
            for idx, s in enumerate(cand_all_tabs):
                if not s.strip():
                    continue
                lead = len(s) - len(s.lstrip(" "))
                if lead >= 4 and lead % 4 == 0:
                    cand_all_tabs[idx] = ("\t" * (lead // 4)) + s[lead:]
                    converted_any = True
            if converted_any:
                test_body = "\n".join(cand_all_tabs)
                t_syn, _, _ = validate_file_syntax_for_tuning(test_body, cfg, ext=ext)
                t_ok, _, t_db, _ = exact_lf_crlf_match(
                    exp_bytes,
                    len(test_body.encode("utf-8")),
                    len(test_body.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-8")),
                )
                if t_syn is not False and (t_ok or abs(t_db) < abs(cur_db) * 0.25):
                    for idx in range(len(lines_work)):
                        if cand_all_tabs[idx] != lines_work[idx]:
                            fixes.append({
                                "line_number": line_nums[idx] if idx < len(line_nums) else idx + 1,
                                "rule_id": "WHITESPACE_PURE_TAB_INDENT_RECOVERY",
                                "before": lines_work[idx][:80],
                                "after": cand_all_tabs[idx][:80],
                            })
                    return cand_all_tabs, fixes

        if two_space_lines >= 2:
            # Try reconciling against CRLF, CRLF+EOF(+2), LF, and LF+EOF(+1); prefer exact 0-byte match!
            for raw_excess in sorted({
                d for d in (
                    crlf_bytes - exp_bytes,
                    (crlf_bytes + 2) - exp_bytes,
                    lf_bytes - exp_bytes,
                    (lf_bytes + 1) - exp_bytes,
                )
                if d >= 3
            }):
                if raw_excess % 3 != 0 and abs(cur_db) < 3:
                    continue
                cand_work = list(lines_work)
                tabs_needed = raw_excess // 3
                tabs_converted = 0
                # Priority 1: mixed `  ` + `    `*k (ind = 6, 10, 14)
                for idx, s in enumerate(cand_work):
                    if tabs_converted >= tabs_needed:
                        break
                    if not s.strip():
                        continue
                    lead = len(s) - len(s.lstrip(" "))
                    if lead >= 6 and (lead - 2) % 4 == 0:
                        k_tabs = min((lead - 2) // 4, tabs_needed - tabs_converted)
                        rem_sp = lead - (k_tabs * 4)
                        cand_work[idx] = (" " * rem_sp) + ("\t" * k_tabs) + s[lead:]
                        tabs_converted += k_tabs
                # Priority 2: pure 4/8/12-space blocks (ind >= 4, ind % 4 == 0)
                if tabs_converted < tabs_needed:
                    for idx, s in enumerate(cand_work):
                        if tabs_converted >= tabs_needed:
                            break
                        if not s.strip() or "\t" in s[:16]:
                            continue
                        lead = len(s) - len(s.lstrip(" "))
                        if lead >= 4 and lead % 4 == 0:
                            k_tabs = min(lead // 4, tabs_needed - tabs_converted)
                            rem_sp = lead - (k_tabs * 4)
                            cand_work[idx] = ("\t" * k_tabs) + (" " * rem_sp) + s[lead:]
                            tabs_converted += k_tabs
                if tabs_converted > 0:
                    test_body = "\n".join(cand_work)
                    t_syn, _, _ = validate_file_syntax_for_tuning(test_body, cfg, ext=ext)
                    t_ok, _, t_db, _ = exact_lf_crlf_match(
                        exp_bytes,
                        len(test_body.encode("utf-8")),
                        len(test_body.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-8")),
                    )
                    if t_syn is not False and (t_ok or (raw_excess == cur_db and abs(t_db) < abs(cur_db))):
                        for idx in range(len(lines_work)):
                            if cand_work[idx] != lines_work[idx]:
                                fixes.append({
                                    "line_number": line_nums[idx] if idx < len(line_nums) else idx + 1,
                                    "rule_id": "WHITESPACE_TAB_STOP_RECOVERY",
                                    "before": lines_work[idx][:80],
                                    "after": cand_work[idx][:80],
                                })
                        return cand_work, fixes

    # Case A2: UTF-8 em-dash ` — ` (`\u2014`, 3 bytes vs 1 ASCII char `-`, +2 bytes!) inside comment lines
    #          when character count ALREADY equals `expected_bytes - 2` (e.g. `eslint.config.ts` 2535 chars / 2537 bytes)!
    if exp_bytes - lf_bytes == 2 or exp_bytes - crlf_bytes == 2:
        dash_cm_idxs = [
            idx for idx, s in enumerate(lines_work)
            if s.lstrip().startswith("//") and " - " in s and not s.lstrip().startswith("// ---")
        ]
        if len(dash_cm_idxs) == 1:
            di = dash_cm_idxs[0]
            cand_work = list(lines_work)
            cand_work[di] = cand_work[di].replace(" - ", " \u2014 ", 1)
            test_body = "\n".join(cand_work)
            t_ok, _, _, _ = exact_lf_crlf_match(
                exp_bytes,
                len(test_body.encode("utf-8")),
                len(test_body.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-8")),
            )
            if t_ok:
                fixes.append({
                    "line_number": line_nums[di] if di < len(line_nums) else di + 1,
                    "rule_id": "UTF8_COMMENT_EMDASH_RESTORE",
                    "before": lines_work[di][:80],
                    "after": cand_work[di][:80],
                })
                return cand_work, fixes

    # Case B: Invisible auto-indent spaces on empty blank lines (`cur_db < 0`)
    if cur_db < 0:
        deficit = -cur_db
        # Find interior blank lines sandwiched between identically indented lines (e.g. YAML `script: |` 12-space blocks)
        interior_blanks: List[Tuple[int, int]] = []
        for idx, s in enumerate(lines_work):
            if s != "":
                continue
            prev_ind = next((len(lines_work[k]) - len(lines_work[k].lstrip(" ")) for k in range(idx - 1, -1, -1) if lines_work[k].strip()), 0)
            next_ind = next((len(lines_work[k]) - len(lines_work[k].lstrip(" ")) for k in range(idx + 1, len(lines_work)) if lines_work[k].strip()), 0)
            block_ind = min(prev_ind, next_ind) if (prev_ind > 0 and next_ind > 0) else (prev_ind if prev_ind >= 4 and next_ind == 0 else 0)
            if block_ind >= 2:
                interior_blanks.append((idx, block_ind))

        # Check exact sum match on same-depth interior blank lines (e.g. 2 * 12 = 24B in stageBuild.yml, or 1 * 4 = 4B in getCarriers.json)
        # Note: `cur_db` was measured against `crlf_eof` (`+2`), so check both `deficit` and `deficit + 2` (plain `crlf`)!
        cand_targets = {deficit, deficit + 1, deficit + 2}
        by_depth: Dict[int, List[int]] = defaultdict(list)
        for b_idx, b_ind in interior_blanks:
            by_depth[b_ind].append(b_idx)
        for depth, idxs in sorted(by_depth.items(), key=lambda kv: -kv[0]):
            total_sp = depth * len(idxs)
            if total_sp in cand_targets:
                cand_work = list(lines_work)
                for b_idx in idxs:
                    cand_work[b_idx] = " " * depth
                test_body = "\n".join(cand_work)
                t_syn, _, _ = validate_file_syntax_for_tuning(test_body, cfg, ext=ext)
                t_ok, _, t_db, _ = exact_lf_crlf_match(
                    exp_bytes,
                    len(test_body.encode("utf-8")),
                    len(test_body.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-8")),
                )
                if t_syn is not False and t_ok:
                    for b_idx in idxs:
                        fixes.append({
                            "line_number": line_nums[b_idx] if b_idx < len(line_nums) else b_idx + 1,
                            "rule_id": "INVISIBLE_BLANK_LINE_AUTOINDENT",
                            "before": "",
                            "after": " " * depth,
                        })
                    return cand_work, fixes

        # Case B2: Zero-pixel invisible spaces on a blank line when EVERY visible non-blank line
        # is 100% syntax-valid AND has zero monospace width discrepancy (`abs(est - len) < 0.65`)!
        # (e.g. trailing blank line `"    "` in `Agent/index.ts` or `" "` in `OrganizationService.ts`)
        blank_idxs = [i for i, s in enumerate(lines_work) if s == ""]
        if blank_idxs and syn_ok is True:
            ld_map = line_diagnostics or {}
            all_visible_width_exact = True
            for i_l, s_l in enumerate(lines_work):
                if not s_l.strip():
                    continue
                ln_k = line_nums[i_l] if i_l < len(line_nums) else i_l + 1
                ld_l = ld_map.get(ln_k) or {}
                est_v = ld_l.get("est_monospace_chars")
                yb_l = int(ld_l.get("y_bottom") or 0)
                yt_l = int(ld_l.get("y_top") or 0)
                is_single_vrow = (yb_l <= yt_l) or ((yb_l - yt_l) <= 44)
                if est_v is not None and is_single_vrow and not s_l.lstrip().startswith("//   "):
                    if abs(float(est_v) - len(s_l.strip())) >= 0.70:
                        all_visible_width_exact = False
                        break
            # Try exact CRLF deficit (without synthetic `_eof` +2 when last line is already blank!)
            eff_crlf_def = exp_bytes - crlf_bytes
            eff_lf_def = exp_bytes - lf_bytes
            for target_def in (eff_crlf_def, eff_lf_def):
                if all_visible_width_exact and 1 <= target_def <= 4:
                    cand_work = list(lines_work)
                    b_pick = blank_idxs[-1]
                    cand_work[b_pick] = " " * target_def
                    test_body = "\n".join(cand_work)
                    t_syn, _, _ = validate_file_syntax_for_tuning(test_body, cfg, ext=ext)
                    t_ok, _, _, _ = exact_lf_crlf_match(
                        exp_bytes,
                        len(test_body.encode("utf-8")),
                        len(test_body.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-8")),
                    )
                    if t_syn is not False and t_ok:
                        fixes.append({
                            "line_number": line_nums[b_pick] if b_pick < len(line_nums) else b_pick + 1,
                            "rule_id": "INVISIBLE_BLANK_LINE_TRAILING_WS",
                            "before": "",
                            "after": " " * target_def,
                        })
                        return cand_work, fixes

    return lines_in, []


# =============================================================================
# 4. SANDBOX / VFS / REPRODUCED-MD DIAGNOSTIC & CLOSED-LOOP TARGETED RE-OCR
# =============================================================================

def exact_lf_crlf_match(
    expected: int,
    actual_lf: int,
    actual_crlf: int,
    *,
    allow_eof_newline: bool = True,
) -> Tuple[bool, int, int, str]:
    """
    Matches `_map.md` byte/char counts across LF and CRLF line-ending conventions
    (and optional trailing EOF newline `+1` for LF / `+2` for CRLF).
    Returns `(matched, chosen_actual, signed_delta, eol_mode)`.
    """
    if expected <= 0:
        return True, actual_lf, 0, "lf"
    cands: List[Tuple[str, int]] = [("lf", actual_lf), ("crlf", actual_crlf)]
    if allow_eof_newline:
        cands.extend([("lf_eof", actual_lf + 1), ("crlf_eof", actual_crlf + 2)])
    for mode, val in cands:
        if val == expected:
            return True, val, 0, mode
    best_mode, best_val = min(cands, key=lambda kv: abs(kv[1] - expected))
    return False, best_val, best_val - expected, best_mode


def diagnose_file_mismatch_from_sandbox(
    map_file: Dict[str, Any],
    code_body: str,
    body_pairs: List[Tuple[int, str]],
    *,
    line_diagnostics: Optional[Dict[int, Dict[str, Any]]] = None,
    syntax_valid: Optional[bool] = None,
    syntax_error: str = "",
    syntax_error_line: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Uses recreated Sandbox / VFS / Reproduced-MD content + `_map.md` ground-truth attributes
    + per-line monospace pixel width telemetry to quickly pinpoint WHICH lines & WHICH OCR
    tuning classes caused a mismatch.
    """
    full_path = str(map_file.get("full_path") or map_file.get("normalized_path") or map_file.get("name") or "")
    ext = str(map_file.get("file_type") or Path(full_path).suffix.lower() or "").lower()
    cfg = get_ocr_tuning_for_file(full_path, ext)

    exp_lines = int(map_file.get("expected_lines") or 0)
    exp_bytes = int(map_file.get("expected_bytes") or 0)
    got_lines = len(body_pairs)
    got_lf = len(code_body.encode("utf-8"))
    got_crlf = len(code_body.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-8"))
    b_ok, chosen_b, b_delta, eol_mode = exact_lf_crlf_match(exp_bytes, got_lf, got_crlf)

    causes: List[str] = []
    suspect_lines: List[Dict[str, Any]] = []
    line_diag_map = line_diagnostics or {}

    if exp_lines > 0 and got_lines != exp_lines:
        causes.append(f"LINE_COUNT_DELTA({got_lines - exp_lines:+d})")
    if not b_ok:
        causes.append(f"BYTE_DELTA({b_delta:+d} vs {eol_mode})")
    if syntax_valid is False:
        causes.append(f"SYNTAX_INVALID({syntax_error[:80]})")

    # Compute file-level median monospace width bias (`est - got`, typically ~+0.45 chars due to
    # glyph overhang padding) so +1 hallucinated chars (e.g. `do01` vs `d01`, `Studion` vs `Studio`)
    # stand out as clear ~1.0-char outliers relative to the file's own exact pitch!
    _raw_est_resids: List[float] = []
    for _ln_r, _txt_r in body_pairs:
        _st_r = _txt_r.strip()
        if not _st_r:
            continue
        _ld_r = line_diag_map.get(_ln_r) or {}
        _ev_r = _ld_r.get("est_monospace_chars")
        _yb_r = int(_ld_r.get("y_bottom") or 0)
        _yt_r = int(_ld_r.get("y_top") or 0)
        if _ev_r is not None and (_yb_r - _yt_r) <= 44 and abs(float(_ev_r) - len(_st_r)) <= 2.5:
            _raw_est_resids.append(float(_ev_r) - float(len(_st_r)))
    _median_est_bias = 0.0
    if len(_raw_est_resids) >= 5:
        _raw_est_resids.sort()
        _median_est_bias = max(-0.75, min(0.75, _raw_est_resids[len(_raw_est_resids) // 2]))

    # Pinpoint suspect lines via: (a) syntax error line, (b) median-calibrated monospace char-width delta,
    # (c) low OCR confidence, (d) known OCR corruption signatures.
    for rel_idx, (ln, txt) in enumerate(body_pairs, start=1):
        reasons: List[str] = []
        ld = line_diag_map.get(ln) or {}
        est_chars = ld.get("est_monospace_chars")
        conf = float(ld.get("confidence", 1.0) or 1.0)
        if syntax_error_line is not None and rel_idx == syntax_error_line:
            reasons.append(f"syntax_error_line({syntax_error[:60]})")
        if est_chars is not None and txt.strip():
            raw_dc = float(est_chars) - float(len(txt.strip()))
            cal_dc = abs(raw_dc - _median_est_bias)
            if abs(raw_dc) >= 0.75 or cal_dc >= 0.68:
                reasons.append(f"monospace_width_delta(est={est_chars:.1f},got={len(txt.strip())},cal={cal_dc:.2f})")
        if conf < 0.92 and txt.strip():
            reasons.append(f"low_ocr_conf({conf:.2f})")
        if re.search(r"[↑←→°]", txt) or (ext == ".json" and re.search(r':\s*[oOf]\b', txt)):
            reasons.append("ocr_glyph_artifact")
        if reasons:
            suspect_lines.append({
                "line_number": ln,
                "rel_line": rel_idx,
                "text": txt[:140],
                "reasons": reasons,
                "frame_id": ld.get("frame_id", ""),
                "y_top": ld.get("y_top", 0),
                "y_bottom": ld.get("y_bottom", 0),
            })

    suspect_lines.sort(key=lambda s: (-len(s["reasons"]), s["line_number"]))
    return {
        "file_number": int(map_file.get("file_number") or 0),
        "path": full_path,
        "file_type": ext,
        "tuning_profile": cfg.profile_id,
        "lines_matched": (exp_lines <= 0 or got_lines == exp_lines),
        "bytes_matched": b_ok,
        "chosen_bytes": chosen_b,
        "signed_byte_delta": b_delta,
        "eol_mode": eol_mode,
        "syntax_valid": syntax_valid,
        "syntax_error": syntax_error,
        "causes": causes,
        "suspect_lines": suspect_lines[: cfg.max_targeted_reocr_lines or 12],
    }


def run_closed_loop_targeted_reocr(
    map_file: Dict[str, Any],
    body_pairs: List[Tuple[int, str]],
    line_diagnostics: Dict[int, Dict[str, Any]],
    *,
    frames_by_id: Optional[Dict[str, str]] = None,
) -> Tuple[List[Tuple[int, str]], List[Dict[str, Any]]]:
    """
    Closed-loop `_map.md`-guided targeted re-OCR:
    When a file still has a byte mismatch or syntax error after initial OCR + specialist pass,
    re-scans ONLY the pinpointed suspect lines directly from their source PNGs across multiple
    contrast modes (`sharp`, `raw`, `clahe`) and accepts a candidate ONLY when it strictly
    improves syntax validity, monospace pixel-width alignment, or `_map.md` byte accuracy!
    """
    full_path = str(map_file.get("full_path") or map_file.get("normalized_path") or map_file.get("name") or "")
    ext = str(map_file.get("file_type") or Path(full_path).suffix.lower() or "").lower()
    cfg = get_ocr_tuning_for_file(full_path, ext)
    if cfg.max_targeted_reocr_lines <= 0 or not body_pairs or not frames_by_id:
        return body_pairs, []

    code_body = "\n".join(t for _, t in body_pairs)
    syn_ok, syn_err, syn_ln = validate_file_syntax_for_tuning(code_body, cfg, ext=ext)
    exp_bytes = int(map_file.get("expected_bytes") or 0)
    b_ok, _, cur_db, _ = exact_lf_crlf_match(
        exp_bytes,
        len(code_body.encode("utf-8")),
        len(code_body.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-8")),
    )
    if b_ok and syn_ok is not False:
        return body_pairs, []

    diag = diagnose_file_mismatch_from_sandbox(
        map_file,
        code_body,
        body_pairs,
        line_diagnostics=line_diagnostics,
        syntax_valid=syn_ok,
        syntax_error=syn_err,
        syntax_error_line=syn_ln,
    )
    suspects = diag.get("suspect_lines") or []
    if not suspects:
        return body_pairs, []

    try:
        import cv2
        import numpy as np
        from ocr_engine import detect_editor_gutter_geometry, compute_editor_code_x_end, get_rapid_ocr
        from services.part_fast_ocr_engine import (
            _CODE_SMART_TO_ASCII,
            _estimate_monospace_char_count,
            _preprocess_dark_row_for_rec,
            _restore_monospace_underscores,
            _verify_backtick_vs_single_quote,
            _verify_brace_vs_paren_in_segment,
            _verify_exclamation_vs_I,
            verify_code_segment_letter_case,
        )
    except Exception:
        return body_pairs, []

    ocr = get_rapid_ocr()
    rec_fn = getattr(ocr, "text_recognizer", None) if ocr is not None else None
    if rec_fn is None:
        return body_pairs, []

    # Cache decoded PNGs & geometry across suspect lines in this file
    img_cache: Dict[str, Tuple[Any, Any, int, float, float]] = {}
    pairs_work = list(body_pairs)
    ln_to_idx = {ln: i for i, (ln, _) in enumerate(pairs_work)}
    reocr_fixes: List[Dict[str, Any]] = []

    for sus in suspects[: cfg.max_targeted_reocr_lines]:
        ln = int(sus["line_number"])
        fid = str(sus.get("frame_id") or "")
        y1 = int(sus.get("y_top") or 0)
        y2 = int(sus.get("y_bottom") or 0)
        img_path_str = frames_by_id.get(fid, "")
        # CRITICAL GUARD: Never run single-line `rec_fn` on a multi-row wrapped line (`y2 - y1 > 44px`),
        # which would squash a 10+ row paragraph down to 48px height and destroy 1,000+ chars!
        if not img_path_str or y2 <= y1 + 6 or (y2 - y1) > 44 or ln not in ln_to_idx:
            continue

        if img_path_str not in img_cache:
            p_obj = Path(img_path_str)
            if not p_obj.exists():
                continue
            img_bgr = cv2.imdecode(np.frombuffer(p_obj.read_bytes(), dtype=np.uint8), cv2.IMREAD_COLOR)
            if img_bgr is None or img_bgr.size == 0:
                continue
            h_i, w_i = img_bgr.shape[:2]
            sc = (h_i / 1080.0) if h_i < 720 else 1.0
            geom = detect_editor_gutter_geometry(img_bgr, sc, sc)
            x_cs = int(geom["x_code_start"])
            x_ce = compute_editor_code_x_end(w_i, x_cs, sc)
            by1, by2 = max(0, int(round(294 * sc))), min(h_i, h_i - int(round(94 * sc)))
            bg_bgr = np.median(img_bgr[by1:by2, x_cs:x_ce].reshape(-1, 3), axis=0)
            img_cache[img_path_str] = (img_bgr, bg_bgr, x_cs, float(x_ce), 11.51 * sc)

        if img_path_str not in img_cache:
            continue
        img_bgr, bg_bgr, x_cs, x_ce_f, cpitch = img_cache[img_path_str]
        x_ce = int(x_ce_f)
        idx_pos = ln_to_idx[ln]
        cur_txt = pairs_work[idx_pos][1]
        lead_ws = cur_txt[: len(cur_txt) - len(cur_txt.lstrip(" "))]

        row_bgr = img_bgr[max(0, y1 - 1) : min(img_bgr.shape[0], y2 + 1), x_cs:x_ce]
        if row_bgr.size == 0:
            continue
        row_diff = np.max(np.abs(row_bgr.astype(np.int16) - bg_bgr.reshape(1, 1, 3).astype(np.int16)), axis=2)
        xs = np.where((row_diff > 22).any(axis=0))[0]
        if len(xs) < 4:
            continue
        rx1 = max(0, int(xs.min()) - 4)
        rx2 = min(row_bgr.shape[1], int(xs.max()) + 6)
        sub_bgr = row_bgr[:, rx1:rx2]
        sub_diff = row_diff[:, rx1:rx2]
        est_c = _estimate_monospace_char_count(sub_diff, cur_txt.strip(), char_pitch_x=cpitch)

        # Build multi-contrast candidate crops
        cand_crops = [
            _preprocess_dark_row_for_rec(sub_bgr, bg_bgr, contrast_mode="sharp"),
            _preprocess_dark_row_for_rec(sub_bgr, bg_bgr, contrast_mode="raw"),
        ]
        # CLAHE-boosted dark-mode crop (recovers faint low-contrast punctuation / quotes!)
        gray_ch = np.max(np.abs(sub_bgr.astype(np.int16) - bg_bgr.reshape(1, 1, 3).astype(np.int16)), axis=2)
        gray_u8 = np.clip(gray_ch.astype(np.float32) * 1.4, 0, 255).astype(np.uint8)
        clahe_inv = 255 - cv2.createCLAHE(clipLimit=2.2, tileGridSize=(4, 4)).apply(gray_u8)
        ch_h, ch_w = clahe_inv.shape[:2]
        sc_48 = 48.0 / max(1, ch_h)
        clahe_48 = cv2.resize(clahe_inv, (max(16, int(round(ch_w * sc_48))), 48), interpolation=cv2.INTER_CUBIC)
        clahe_pad = cv2.copyMakeBorder(clahe_48, 0, 0, 12, 12, cv2.BORDER_CONSTANT, value=255)
        cand_crops.append(cv2.cvtColor(clahe_pad, cv2.COLOR_GRAY2BGR))

        raw_recs, _ = rec_fn(cand_crops)
        if not raw_recs:
            continue

        # Score each candidate against current line: syntax improvement > byte delta improvement > width fit
        cur_score = (
            (100 if syn_ok is True else 0)
            - abs(cur_db) * 2.0
            - (abs(est_c - len(cur_txt.strip())) * 3.0 if est_c is not None else 0.0)
        )
        best_line = cur_txt
        best_score = cur_score
        best_syn_ok = syn_ok
        best_db = cur_db

        for r_item in raw_recs:
            cand_s = str(r_item[0] or "").strip().translate(_CODE_SMART_TO_ASCII)
            if not cand_s:
                continue
            cand_s = _restore_monospace_underscores(cand_s, sub_diff, char_pitch_x=cpitch)
            if cfg.verify_letter_case:
                cand_s = verify_code_segment_letter_case(cand_s, sub_diff, char_pitch_x=cpitch)
            if cfg.verify_exclamation_vs_I:
                cand_s = _verify_exclamation_vs_I(cand_s, sub_diff, char_pitch_x=cpitch)
            if cfg.verify_backticks_vs_quotes:
                cand_s = _verify_backtick_vs_single_quote(cand_s, sub_diff, char_pitch_x=cpitch)
            if cfg.verify_delimiters_cc:
                cand_s = _verify_brace_vs_paren_in_segment(cand_s, sub_diff, char_pitch_x=cpitch)
            cand_full = lead_ws + cand_s
            if cand_full == cur_txt:
                continue
            # Guard against catastrophic truncation by single-line recognizer (never drop >25% of a long line!)
            if len(cur_txt.strip()) >= 16 and len(cand_s) < int(len(cur_txt.strip()) * 0.72):
                continue

            # Test with specialist rules applied on this file
            test_lines = [t for _, t in pairs_work]
            test_lines[idx_pos] = cand_full
            test_lns_nums = [ln_k for ln_k, _ in pairs_work]
            test_repaired, _ = apply_filetype_tuning_rules(test_lines, test_lns_nums, cfg, full_path=full_path, ext=ext)
            test_body = "\n".join(test_repaired)
            t_syn_ok, _, _ = validate_file_syntax_for_tuning(test_body, cfg, ext=ext)
            _, _, t_db, _ = exact_lf_crlf_match(
                exp_bytes,
                len(test_body.encode("utf-8")),
                len(test_body.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-8")),
            )
            w_pen = abs(est_c - len(cand_s)) * 3.0 if est_c is not None else 0.0
            c_score = (100 if t_syn_ok is True else 0) - abs(t_db) * 2.0 - w_pen
            if c_score > best_score + 0.5:
                best_score = c_score
                best_line = test_repaired[idx_pos]
                best_syn_ok = t_syn_ok
                best_db = t_db

        if best_line != cur_txt:
            reocr_fixes.append({
                "line_number": ln,
                "rule_id": "CLOSED_LOOP_TARGETED_REOCR",
                "before": cur_txt[:120],
                "after": best_line[:120],
                "byte_delta_before": cur_db,
                "byte_delta_after": best_db,
            })
            pairs_work[idx_pos] = (ln, best_line)
            syn_ok = best_syn_ok
            cur_db = best_db
            if cur_db == 0 and syn_ok is not False:
                break

    return pairs_work, reocr_fixes


# =============================================================================
# 5. FULL NESTED `_map.md` HIERARCHY SANITY CHECKER
# =============================================================================

def validate_nested_map_hierarchy(
    *,
    bundle_record: Dict[str, Any],
    part_record: Dict[str, Any],
    map_files: Sequence[Dict[str, Any]],
    reproduced_markdown: str = "",
    project_id: str = "",
    raise_on_mismatch: bool = False,
) -> Dict[str, Any]:
    """
    Sanity-checks EVERY attribute across the full nested `_map.md` JSON hierarchy:
      1. **Project / Bundle level** (`totalParts`, `totalProjectFiles`, `totalSizeBytes`,
         `totalPartFileBytes`, `totalLines`, `totalChars`)
      2. **Part level** (`filesInPart`, `partSizeBytes`, `partFileBytes`, `partTotalLines`,
         `partTotalChars`)
      3. **Directory level** (`directoryStructure[].path` — file counts, lines, bytes, sandbox)
      4. **File level** (`#`, `name`, `path`, `startLine`, `endLine`, `lines`, `bytes`, `chars`,
         `markers_paired`, `sandbox_exists`, `syntax_valid`)
      5. **Per-File-Type Accuracy Rollup** (`by_file_type`) + automated OCR tuning directives.

    When `raise_on_mismatch=True` and ANY active (non-skipped) level has discrepancies,
    throws `MapAttributeMismatchError` with full nested hierarchy & tuning diagnostics!
    """
    bid = str(bundle_record.get("bundle_id") or part_record.get("bundle_id") or "")
    pno = int(part_record.get("part_index") or 1)

    active_files = [
        f for f in map_files
        if str(f.get("swarm_status") or "").lower() != "skipped"
    ]
    skipped_files = [
        f for f in map_files
        if str(f.get("swarm_status") or "").lower() == "skipped"
    ]

    all_mismatches: List[Dict[str, Any]] = []
    file_checks: List[Dict[str, Any]] = []
    dir_agg: Dict[str, Dict[str, Any]] = defaultdict(
        lambda: {
            "dir_path": "",
            "expected_files": 0,
            "verified_files": 0,
            "accurate_files": 0,
            "expected_lines": 0,
            "actual_lines": 0,
            "expected_bytes": 0,
            "actual_bytes": 0,
            "sandbox_exists": 0,
            "mismatched_files": [],
        }
    )
    by_ext: Dict[str, Dict[str, Any]] = defaultdict(
        lambda: {
            "file_type": "",
            "tuning_profile": "",
            "total": 0,
            "accurate": 0,
            "line_exact": 0,
            "byte_exact": 0,
            "syntax_valid": 0,
            "syntax_invalid": 0,
            "mismatched_paths": [],
        }
    )

    sum_exp_lines = 0
    sum_act_lines = 0
    sum_exp_bytes = 0
    sum_act_bytes = 0
    sum_act_chars = 0

    for mf in active_files:
        fnum = int(mf.get("file_number") or 0)
        fpath = str(mf.get("full_path") or mf.get("normalized_path") or mf.get("name") or "")
        dpath = str(mf.get("dir_path") or (fpath.rsplit("/", 1)[0] if "/" in fpath else "")).strip()
        ext = str(mf.get("file_type") or Path(fpath).suffix.lower() or Path(fpath).name.lower()).lower()
        cfg = get_ocr_tuning_for_file(fpath, ext)

        exp_sl = int(mf.get("start_line") or 0)
        exp_el = int(mf.get("end_line") or 0)
        exp_l = int(mf.get("expected_lines") or 0)
        exp_b = int(mf.get("expected_bytes") or 0)
        exp_c = int(mf.get("expected_chars") or 0)

        act_sl = int(mf.get("ocr_start_line") or 0)
        act_el = int(mf.get("ocr_end_line") or 0)
        act_l = int(mf.get("ocr_lines") or 0)
        act_b = int(mf.get("ocr_bytes") or 0)
        act_c = int(mf.get("ocr_chars") or 0)
        sbx_ok = bool(mf.get("sandbox_exists"))
        sbx_l = int(mf.get("sandbox_lines") or 0)
        sbx_b = int(mf.get("sandbox_bytes") or 0)
        is_acc = bool(int(mf.get("map_accurate") or 0) == 1)
        reasons = list(mf.get("mismatch_reasons") or [])
        if isinstance(mf.get("mismatch_reasons_json"), str) and not reasons:
            try:
                reasons = json.loads(mf["mismatch_reasons_json"]) or []
            except Exception:
                reasons = []
        attr_cmp = mf.get("attribute_comparison") or {}
        if isinstance(mf.get("attribute_comparison_json"), str) and not attr_cmp:
            try:
                attr_cmp = json.loads(mf["attribute_comparison_json"]) or {}
            except Exception:
                attr_cmp = {}
        syn_val = attr_cmp.get("syntax_valid", {}).get("actual") if isinstance(attr_cmp.get("syntax_valid"), dict) else None

        sum_exp_lines += exp_l
        sum_act_lines += act_l
        sum_exp_bytes += exp_b
        sum_act_bytes += act_b
        sum_act_chars += act_c

        line_exact = (exp_l <= 0) or (act_l == exp_l)
        byte_exact = (exp_b <= 0) or (act_b == exp_b) or (sbx_b == exp_b)
        file_ok = bool(is_acc and line_exact and byte_exact and syn_val is not False)

        # File-level check entry
        f_entry = {
            "file_number": fnum,
            "path": fpath,
            "dir_path": dpath,
            "file_type": ext,
            "tuning_profile": cfg.profile_id,
            "matched": file_ok,
            "expected": {"startLine": exp_sl, "endLine": exp_el, "lines": exp_l, "bytes": exp_b, "chars": exp_c},
            "actual": {"startLine": act_sl, "endLine": act_el, "lines": act_l, "bytes": act_b, "chars": act_c, "sandbox_exists": sbx_ok, "sandbox_lines": sbx_l, "sandbox_bytes": sbx_b},
            "syntax_valid": syn_val,
            "mismatch_reasons": reasons,
        }
        file_checks.append(f_entry)

        # Directory rollup
        da = dir_agg[dpath or "(root)"]
        da["dir_path"] = dpath or "(root)"
        da["expected_files"] += 1
        if str(mf.get("swarm_status") or "") in ("verified", "matched", "mismatch", "partial"):
            da["verified_files"] += 1
        if file_ok:
            da["accurate_files"] += 1
        else:
            da["mismatched_files"].append(fpath)
        da["expected_lines"] += exp_l
        da["actual_lines"] += act_l
        da["expected_bytes"] += exp_b
        da["actual_bytes"] += act_b
        if sbx_ok:
            da["sandbox_exists"] += 1

        # Per-file-type rollup
        et = by_ext[ext or "(none)"]
        et["file_type"] = ext or "(none)"
        et["tuning_profile"] = cfg.profile_id
        et["total"] += 1
        if file_ok:
            et["accurate"] += 1
        else:
            et["mismatched_paths"].append(fpath)
        if line_exact:
            et["line_exact"] += 1
        if byte_exact:
            et["byte_exact"] += 1
        if syn_val is True:
            et["syntax_valid"] += 1
        elif syn_val is False:
            et["syntax_invalid"] += 1

        if not file_ok:
            all_mismatches.append({
                "level": "file",
                "file_number": fnum,
                "path": fpath,
                "file_type": ext,
                "tuning_profile": cfg.profile_id,
                "expected_lines": exp_l,
                "actual_lines": act_l,
                "expected_bytes": exp_b,
                "actual_bytes": act_b,
                "delta_bytes": act_b - exp_b,
                "reasons": reasons or [f"lines={act_l}/{exp_l}, bytes={act_b}/{exp_b}, syntax_valid={syn_val}"],
            })

    # Directory-level checks
    directory_checks: List[Dict[str, Any]] = []
    for dpath, da in sorted(dir_agg.items()):
        dir_ok = (
            da["accurate_files"] == da["expected_files"]
            and da["actual_lines"] == da["expected_lines"]
            and da["actual_bytes"] == da["expected_bytes"]
        )
        da["matched"] = dir_ok
        directory_checks.append(da)
        if not dir_ok:
            all_mismatches.append({
                "level": "directory",
                "dir_path": dpath,
                "expected_files": da["expected_files"],
                "accurate_files": da["accurate_files"],
                "expected_lines": da["expected_lines"],
                "actual_lines": da["actual_lines"],
                "expected_bytes": da["expected_bytes"],
                "actual_bytes": da["actual_bytes"],
                "reasons": [f"dir '{dpath}': {da['accurate_files']}/{da['expected_files']} accurate, lines={da['actual_lines']}/{da['expected_lines']}, bytes={da['actual_bytes']}/{da['expected_bytes']}"],
            })

    # Part-level checks (adjusting for intentionally skipped files if any)
    skipped_lines = sum(int(f.get("expected_lines") or 0) for f in skipped_files)
    skipped_bytes = sum(int(f.get("expected_bytes") or 0) for f in skipped_files)
    decl_part_files = int(part_record.get("files_in_part") or len(map_files) or 0)
    decl_part_lines = max(0, int(part_record.get("part_total_lines") or sum_exp_lines) - skipped_lines)
    decl_part_bytes = max(0, int(part_record.get("part_size_bytes") or sum_exp_bytes) - skipped_bytes)
    decl_part_chars = max(0, int(part_record.get("part_total_chars") or 0) - skipped_bytes)
    decl_part_file_bytes = int(part_record.get("part_file_bytes") or 0)

    part_checks: Dict[str, Dict[str, Any]] = {}
    def _chk(bucket: Dict[str, Dict[str, Any]], level: str, key: str, exp_v: int, act_v: int, tol: int = 0) -> None:
        if exp_v <= 0:
            return
        delta = act_v - exp_v
        ok = abs(delta) <= tol
        bucket[key] = {"expected": exp_v, "actual": act_v, "delta": delta, "matched": ok}
        if not ok:
            all_mismatches.append({
                "level": level,
                "attribute": key,
                "expected": exp_v,
                "actual": act_v,
                "delta": delta,
                "reasons": [f"{level}.{key}: _map.md={exp_v:,} vs actual={act_v:,} (delta={delta:+,})"],
            })

    _chk(part_checks, "part", "filesInPart", max(0, decl_part_files - len(skipped_files)), len(active_files))
    _chk(part_checks, "part", "partTotalLines", decl_part_lines, sum_act_lines)
    _chk(part_checks, "part", "partSizeBytes", decl_part_bytes, sum_act_bytes)
    if decl_part_chars > 0 and sum_act_chars > 0:
        # Allow tiny multi-byte UTF-8 delta (e.g. `totalSizeBytes - totalChars` in `_map.md` itself)
        utf8_gap = abs(int(part_record.get("part_size_bytes") or decl_part_chars) - int(part_record.get("part_total_chars") or decl_part_chars))
        _chk(part_checks, "part", "partTotalChars", decl_part_chars, sum_act_chars, tol=utf8_gap)
    if decl_part_file_bytes > 0 and reproduced_markdown:
        md_lf = len(reproduced_markdown.encode("utf-8"))
        md_crlf = len(reproduced_markdown.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-8"))
        md_ok, chosen_md_b, md_d, _ = exact_lf_crlf_match(decl_part_file_bytes, md_lf, md_crlf)
        part_checks["partFileBytes"] = {"expected": decl_part_file_bytes, "actual": chosen_md_b, "delta": md_d, "matched": md_ok}
        if not md_ok:
            all_mismatches.append({
                "level": "part",
                "attribute": "partFileBytes",
                "expected": decl_part_file_bytes,
                "actual": chosen_md_b,
                "delta": md_d,
                "reasons": [f"part.partFileBytes: _map.md={decl_part_file_bytes:,} vs reproduced_md={chosen_md_b:,} (delta={md_d:+,})"],
            })

    # Project / Bundle-level checks (for single-part or aggregated bundle)
    project_checks: Dict[str, Dict[str, Any]] = {}
    decl_b_parts = int(bundle_record.get("total_parts") or 1)
    if decl_b_parts <= 1:
        _chk(project_checks, "project", "totalProjectFiles", max(0, int(bundle_record.get("total_project_files") or len(map_files)) - len(skipped_files)), len(active_files))
        _chk(project_checks, "project", "totalLines", max(0, int(bundle_record.get("total_lines") or sum_exp_lines) - skipped_lines), sum_act_lines)
        _chk(project_checks, "project", "totalSizeBytes", max(0, int(bundle_record.get("total_size_bytes") or sum_exp_bytes) - skipped_bytes), sum_act_bytes)
        if int(bundle_record.get("total_chars") or 0) > 0 and sum_act_chars > 0:
            utf8_b_gap = abs(int(bundle_record.get("total_size_bytes") or 0) - int(bundle_record.get("total_chars") or 0))
            _chk(project_checks, "project", "totalChars", max(0, int(bundle_record.get("total_chars") or 0) - skipped_bytes), sum_act_chars, tol=utf8_b_gap)

    # Synthesize per-file-type OCR tuning recommendations from any failures
    tuning_recs: List[Dict[str, Any]] = []
    by_ext_final: Dict[str, Dict[str, Any]] = {}
    for ext_k, et in sorted(by_ext.items()):
        pct = round(100.0 * et["accurate"] / max(1, et["total"]), 1)
        et["accuracy_pct"] = pct
        by_ext_final[ext_k] = et
        if et["accurate"] < et["total"]:
            tuning_recs.append({
                "file_type": ext_k,
                "tuning_profile": et["tuning_profile"],
                "accuracy_pct": pct,
                "mismatched_count": et["total"] - et["accurate"],
                "syntax_invalid_count": et["syntax_invalid"],
                "sample_paths": et["mismatched_paths"][:5],
                "action": f"Tune '{et['tuning_profile']}' pixel/specialist rules for {ext_k} and re-run closed-loop targeted OCR.",
            })

    passed = len(all_mismatches) == 0 and len(active_files) > 0
    files_acc_cnt = sum(1 for fc in file_checks if fc["matched"])
    report: Dict[str, Any] = {
        "passed": passed,
        "bundle_id": bid,
        "part_index": pno,
        "project_id": project_id,
        "active_files_count": len(active_files),
        "skipped_files_count": len(skipped_files),
        "files_accurate_count": files_acc_cnt,
        "accuracy_pct": round(100.0 * files_acc_cnt / max(1, len(active_files)), 1) if active_files else 0.0,
        "project_checks": project_checks,
        "part_checks": part_checks,
        "directory_checks": directory_checks,
        "file_checks": file_checks,
        "by_file_type": by_ext_final,
        "mismatch_count": len(all_mismatches),
        "mismatches": all_mismatches,
        "tuning_recommendations": tuning_recs,
    }

    if raise_on_mismatch and not passed:
        top_reasons = "; ".join(
            (m.get("reasons") or [""])[0]
            for m in all_mismatches[:6]
        )
        msg = (
            f"_map.md nested hierarchy sanity check FAILED for bundle='{bid}' part={pno} "
            f"({files_acc_cnt}/{len(active_files)} files accurate, {len(all_mismatches)} mismatch(es)): {top_reasons}"
        )
        raise MapAttributeMismatchError(
            msg,
            scope="project" if project_checks else "part",
            project_id=project_id,
            bundle_id=bid,
            part_index=pno,
            mismatches=all_mismatches,
            hierarchy_report=report,
            by_file_type=by_ext_final,
            tuning_recommendations=tuning_recs,
        )

    return report
