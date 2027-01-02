"""
Standalone DAG Node 10: Parse File Tags & VFS Tree (markdown_tag_parser)
Reads the reconstructed markdown (or stitches exported multi-part bundles in sequence),
parses the Directory Structure tree header and all CODESCAN_FILE_START / CODESCAN_FILE_END file blocks,
performs self-healing tag & boundary repair by re-cropping source PNG frames when tags are corrupted,
validates extracted line counts against tag attributes, and outputs blackboard.metadata["vfs_files"].
"""

import asyncio
import re
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple

import db
from alignment_engine import is_markdown_map_filename
from dag_nodes.base import BaseDagNode, DagBlackboard, NodeExecutionResult
from ocr_engine import _normalize_codescan_tags
from services import state
from services.accuracy_verifier import (
    find_frame_for_line,
    _re_ocr_strip_with_upscale,
    resolve_project_id,
)
from services.bundle_map_parser import (
    CODESCAN_MAP_START_RE,
    CODESCAN_MAP_END_RE,
)


HEADER_FILE_RE = re.compile(
    r"^\s*#{2,4}\s*([\doOlI]+)\.\s*[`'‘’\"]?([^`'‘’\"\r\n]+?)[`'‘’\"]?\s*$"
)

CODESCAN_INDEX_START_RE = re.compile(
    r"^\s*(?:<[!=—\-–\s]{0,6})?\s*C[O0]DESCAN[_\-\s]*INDEX[_\-\s]*START\b.*$",
    re.IGNORECASE,
)

CODESCAN_INDEX_END_RE = re.compile(
    r"^\s*(?:<[!=—\-–\s]{0,6})?\s*C[O0]DESCAN[_\-\s]*INDEX[_\-\s]*END\b.*$",
    re.IGNORECASE,
)

CODESCAN_START_RESILIENT_RE = re.compile(
    r"^\s*(?:<[!=—\-–\s]{0,6})?\s*C[O0]DESCAN[_\-\s]*FILE[_\-\s]*START\b(.*)$",
    re.IGNORECASE,
)

CODESCAN_END_RESILIENT_RE = re.compile(
    r"^\s*(?:<[!=—\-–\s]{0,6})?\s*C[O0]DESCAN[_\-\s]*FILE[_\-\s]*END\b.*$",
    re.IGNORECASE,
)

ATTR_PAIR_RE = re.compile(
    r'(?:^|(?<=[\s"\']))[0-9Il|]?(pat+h|type|size|[l1I|]ines|chars|start[l1I|]ine|end[l1I|]ine)\s*[=:]\s*["\']?([^"\'\s>]+(?:\s+[^"\'=<>]+)*?)["\']?(?=(?:\s+|(?<=["\']))[0-9Il|]?(?:pat+h|type|size|[l1I|]ines|chars|start[l1I|]ine|end[l1I|]ine)\s*[=:]|\s*[\-=—–]*>|\s*$)',
    re.IGNORECASE,
)

FILE_HEADING_TRIPLE_HASH_RE = re.compile(
    r"^\s*#{3}\s+([\doOlI]+)\.\s+[`'‘’]([^`'‘’\r\n]+?)[`'‘’]\s*$"
)
FILE_HEADING_TRIPLE_HASH_RELAXED_RE = re.compile(
    r"^\s*#{3}\s*([\doOlI]+)\.\s+(?:[`'‘’\"]([^`'‘’\"\r\n]+?)[`'‘’\"]?|([A-Za-z0-9_.\-/\\]+(?:/|\\|\.[A-Za-z0-9]{1,10})[A-Za-z0-9_.\-/\\]*))\s*$"
)
FILE_CONTENTS_SECTION_RE = re.compile(
    r"^\s*#{1,3}\s*File\s+Contents\b",
    re.IGNORECASE,
)
DIR_STRUCTURE_SECTION_RE = re.compile(
    r"^\s*#{1,3}\s*Directory\s+Structure\b",
    re.IGNORECASE,
)
CODESCAN_INDEX_HEADER_ROW_RE = re.compile(
    r"Path\s*[|I/l\s]+Start\s*Line\s*[|I/l\s]+End\s*Line\s*[|I/l\s]+Lines\s*[|I/l\s]+(?:Bytes|Size)",
    re.IGNORECASE,
)
_RE_QUOTED_INDEX_PATH = re.compile(
    r"[`'‘’＇\"]([^`'‘’＇\"\r\n]{2,}?(?:[/\\]|\.[A-Za-z0-9_]{1,12})[^`'‘’＇\"\r\n]*)[`'‘’＇\"]"
)

CODE_FENCE_OPEN_RE = re.compile(r"^\s*`{3,}([a-zA-Z0-9_\-+.#]*)\s*$")
CODE_FENCE_OPEN_RESILIENT_RE = re.compile(
    r"^\s*(?:`{1,4}|[\s`'*‘’\u2032\"\-.,~]{0,5})"
    r"(typescript|tsx|ts|mts|cts|javascript|jsx|js|mjs|cjs|jsonc|json|css|scss|sass|less|"
    r"html|htm|markdown|mdx|md|yaml|yml|xml|svg|sql|sh|bash|zsh|shell|python|py|"
    r"text|plaintext|txt|env|dotenv|powershell|pwsh|ps1|bat|cmd|ini|toml|cfg|conf|properties|"
    r"ignore|gitignore|prettierignore|dockerignore|dockerfile|makefile|vue|svelte|"
    r"graphql|gql|prisma|proto|tf|hcl|cs|csharp|java|go|rust|rs|rb|php|c|cpp|csv|tsv)\s*$|"
    r"^\s*(?:`{2,6}|['‘’\u2032]{3,6}|~{3,6})([a-zA-Z0-9_\-+.#]*)\s*$",
    re.IGNORECASE,
)
CODE_FENCE_CLOSE_RE = re.compile(r"^\s*`{3,}\s*$")
CODE_FENCE_CLOSE_RESILIENT_RE = re.compile(r"^\s*(?:`{2,6}|['‘’\u2032]{3,6}|~{3,6})\s*$")
_OCR_DIGIT_FIX_TABLE = str.maketrans({"o": "0", "O": "0", "l": "1", "I": "1", "|": "1"})
_RE_WIN_DRIVE = re.compile(r"^[a-zA-Z]:/+")
_RE_NON_DIGITS = re.compile(r"[^\d]")
_RE_DIR_STRUCTURE = re.compile(r"^#{1,3}\s*Directory\s+Structure\b", re.IGNORECASE)
_RE_TREE_ENTRY_PREFIX = re.compile(r"^[│├└─\s|+\\`]+(?:--+\s*)?")
_RE_TREE_LINE_RANGE_SUFFIX = re.compile(
    r"\s*[\[(]\s*[lLiI1]?\s*(\d[\doOlI|]*)\s*[-–—]\s*[lLiI1]?\s*(\d[\doOlI|]*)\s*[\])]\s*$",
    re.IGNORECASE,
)
_RE_TREE_CONNECTOR_CHARS = re.compile(r"^([│├└─|+\\`\s\-]*?)(?=[A-Za-z0-9._~@])")
_RE_INDEX_SEP_ROW = re.compile(r"^[\s|:\-—–=]+$")

_RE_FILE_PART_SUFFIX = re.compile(
    r"(?:^|[_\-\s])(part\s*(\d+))(?=\.md$|\b)",
    re.IGNORECASE,
)
_RE_MD_FILENAME_TOKEN = re.compile(
    r"([A-Za-z0-9][A-Za-z0-9_.\-]*\.md)\b",
    re.IGNORECASE,
)
_RE_PART_TITLE_HDR = re.compile(
    r"^\s*#+\s+([^\r\n(]+?)(?:\s*(\(\s*Part\s*[*'\"`_\s]*(\d+)\s+of\s+(\d+)\s*[*'\"`_\s]*\)))?\s*$",
    re.IGNORECASE,
)
_RE_PART_TITLE_NO_HASH = re.compile(
    r"^\s*([A-Za-z0-9][A-Za-z0-9_.\-\s]*?)\s*(\(\s*Part\s*[*'\"`_\s]*(\d+)\s+of\s+(\d+)\s*[*'\"`_\s]*\))\s*$",
    re.IGNORECASE,
)
_RE_PART_NUM_OF = re.compile(
    r"\bPart\s*[:\-]?\s*[*'\"`_\s]*([\doOlI|]+)\s*of\s*([\doOlI|]+)\b",
    re.IGNORECASE,
)
_RE_FILES_IN_PART = re.compile(
    r"\bFiles(?:\s+in\s+this\s+part)?\s*[:\-]?\s*[*'\"`_\s]*([\doOlI|,.\s]+)(?=[*'\"`_\s]*(?:\(|$|[|lI1/\\]|Total|Lines|Part))",
    re.IGNORECASE,
)
_RE_TOTAL_PROJECT_FILES = re.compile(
    r"\bTotal(?:\s+project)?\s+files\s*[:\-]?\s*[*'\"`_\s]*([\doOlI|,.\s]+)(?=[*'\"`_\s]*(?:\)|$|[|lI1/\\]|Lines|Part))",
    re.IGNORECASE,
)
_RE_PART_SIZE = re.compile(
    r"\b(?:Part\s+)?Size\s*[:\-]?\s*[*'\"`_\s]*([\doOlI|,.]+)\s*(KB|MB|B)?\b",
    re.IGNORECASE,
)
_RE_DECLARED_LINES = re.compile(
    r"\bLines\s*[:\-]?\s*[*'\"`_\s]*([\doOlI|,.\s]+)(?=[*'\"`_\s]*(?:[|lI1/\\]|$|Characters|Chars))",
    re.IGNORECASE,
)
_RE_DECLARED_CHARS = re.compile(
    r"\bCharacters\s*[:\-]?\s*[*'\"`_\s]*([\doOlI|,]+)",
    re.IGNORECASE,
)
_RE_GENERATED_BY = re.compile(
    r"Generated\s+by\s+(Analy[sz]er(?:\s*\([^)\r\n]*\))?)[*'\"`_\s]*(?:[|lI1/\\]\s*)?([0-9T:\-.Z]+)?",
    re.IGNORECASE,
)
_RE_TECH_STACK = re.compile(
    r"\bTechnology\s+Stack\s*[:\-]?\s*[*`_\s]*([^|\r\n]+)",
    re.IGNORECASE,
)
_RE_PIPE_SPLIT = re.compile(r"\s*\|\s*")
_RE_MD_DECOR = re.compile(r"[*`]+")


def parse_file_heading_line(line_text: str) -> Optional[Dict[str, Any]]:
    """
    Detects file heading lines matching:
      ### 235. `InsuranceProviderAdapter/src/services/MockQuoteTobaccoResponse.ts`
    (3 pound signs `###`, file number, period `.`, space, and backtick-wrapped path/filename,
    with minor OCR resilience for digit confusions or missing closing backtick).
    """
    raw = str(line_text or "").strip()
    if not raw or not raw.startswith("###"):
        return None
    m = FILE_HEADING_TRIPLE_HASH_RE.match(raw)
    strict_match = True
    if not m:
        m = FILE_HEADING_TRIPLE_HASH_RELAXED_RE.match(raw)
        strict_match = False
    if not m:
        return None
    raw_num = str(m.group(1) or "").translate(_OCR_DIGIT_FIX_TABLE)
    digits = _RE_NON_DIGITS.sub("", raw_num)
    if not digits:
        return None
    file_num = int(digits)
    raw_path = (m.group(2) or (m.group(3) if m.lastindex and m.lastindex >= 3 else "") or "").strip()
    if not raw_path:
        return None
    return {
        "file_number": file_num,
        "path": raw_path,
        "normalized_path": normalize_vfs_path(raw_path),
        "strict_backtick_match": strict_match,
        "raw_line": raw,
    }


def normalize_vfs_path(raw_path: str) -> str:
    r"""
    Normalizes an absolute Windows/Unix path from Analyzer headers (including OCR backslash
    corruptions where `\` was read as `l` or `I`, e.g.
    `C:\DevAnalysis\internal-0pen-source\Matrixlsrc\webldag\App.tsx`)
    into a clean project-relative VFS path (`src/web/dag/App.tsx`).
    """
    p = (raw_path or "").strip().strip("`").strip('"').strip("'").strip("‘").strip("’")
    p = p.replace("\\", "/")
    # Strip Windows drive prefix e.g. C:/
    p = _RE_WIN_DRIVE.sub("", p)
    p = p.lstrip("/")

    # Repair OCR `l`/`I` replacing `/` between well-known directory boundaries
    p = re.sub(
        r"(Matrix|CommonUI|Small-Fling|DIXUI|AstroUI)[lI](?=(?:src|\.vscode|output|scripts|e2e|tests|docs|public|packages|server|web|package\.json|tsconfig|vite|playwright|index\.html|_READ_ME|[A-Z_]+\.md))",
        r"\1/",
        p,
        flags=re.IGNORECASE,
    )
    p = re.sub(
        r"(^|/)src[lI](?=(?:web|features|workflows|shared|utils|components|types|hooks|dag|server|services|routers|[A-Za-z0-9_.\-]+\.(?:ts|tsx|js|jsx|css|json)))",
        r"\1src/",
        p,
    )
    p = re.sub(
        r"(^|/)web[lI](?=(?:dag|components|hooks|types|utils|styles|App|main|index|api))",
        r"\1web/",
        p,
    )
    p = re.sub(
        r"(^|/)(features|copilot-guide|generated|dag|components|hooks|types|workflows|output|scripts|e2e|tests|\.vscode|\.github)[lI](?=[A-Za-z0-9_.\-])",
        r"\1\2/",
        p,
    )
    # Collapse accidental double slash or `l` before folder name (`web/ldag` -> `web/dag`, `DevAnalysis/linternal-` -> `DevAnalysis/internal-`)
    p = re.sub(r"/(?:l)(internal-[o0]pen-source|dag|use[A-Z]|copilot-guide)", r"/\1", p)
    p = re.sub(r"/+", "/", p).lstrip("/")

    parts = [seg for seg in p.split("/") if seg and seg != "."]
    if not parts:
        return "unnamed.txt"

    # Strip known outer workspace roots:
    #   DevAnalysis / internal-[o0]pen-source / <ProjectName> / ...
    #   DevCode / <ProjectName> / ...
    low_parts = [seg.lower() for seg in parts]
    if len(parts) >= 4 and low_parts[0] in ("devanalysis", "devcode", "projects", "repos", "work", "workspace", "users"):
        if re.fullmatch(r"l?internal-[o0]pen-source", low_parts[1]):
            parts = parts[3:]
        else:
            parts = parts[2:]
    elif len(parts) >= 3 and low_parts[0] in ("devanalysis", "devcode", "projects", "repos", "work", "workspace", "users"):
        parts = parts[2:]
    elif len(parts) >= 2 and low_parts[0] in ("commonui", "matrix", "app", "client", "frontend"):
        parts = parts[1:]

    # Final safety: if an OCR-garbled root segment precedes a canonical repo root directory, anchor there
    canonical_roots = {"src", ".vscode", "output", "scripts", "e2e", "tests", "docs", "public", "packages"}
    for idx_s, seg in enumerate(parts):
        if seg.lower() in canonical_roots and idx_s > 0 and idx_s <= 3:
            # Only trim if preceding segments look like Windows root/org folders
            if any(re.search(r"dev|internal|matrix|project|repo|user", p_prev, re.I) for p_prev in parts[:idx_s]):
                parts = parts[idx_s:]
                break

    return "/".join(parts) if parts else (p or "unnamed.txt")


_OCR_PATH_CONFUSABLE_TRANS = str.maketrans({
    "0": "o",
    "1": "l",
    "|": "l",
    "5": "s",
    "8": "b",
})


def _fold_path_ocr_confusables(norm_path: str) -> str:
    low = (norm_path or "").strip().lower().replace("\\", "/")
    low = low.translate(_OCR_PATH_CONFUSABLE_TRANS)
    low = low.replace("rn", "m")
    return low


def paths_match_with_ocr_tolerance(path_a: str, path_b: str) -> bool:
    """
    Compares two VFS/file paths allowing case drift (e.g. `exclusiOns.md` vs `exclusions.md`)
    and 1-char OCR confusable glyph drift (`0`/`o`, `1`/`l`, `5`/`s`, `rn`/`m`) when paths
    share the same parent directory and filename structure.
    """
    na = normalize_vfs_path(path_a or "").strip().lower()
    nb = normalize_vfs_path(path_b or "").strip().lower()
    if not na or not nb:
        return False
    if na == nb:
        return True
    if _fold_path_ocr_confusables(na) == _fold_path_ocr_confusables(nb):
        return True
    pa, pb = Path(na), Path(nb)
    if _fold_path_ocr_confusables(str(pa.parent)) == _fold_path_ocr_confusables(str(pb.parent)):
        sa, sb = pa.name, pb.name
        if len(sa) == len(sb) and len(sa) >= 5:
            diffs = sum(1 for ca, cb in zip(sa, sb) if ca != cb)
            if diffs == 1:
                return True
    return False


def parse_codescan_start_attributes(line_text: str, fallback_path: str = "") -> Dict[str, Any]:
    """
    Resiliently extracts path (including OCR typo variants like `patth`), type, size, lines, chars,
    startLine, and endLine attributes from a CODESCAN_FILE_START tag.
    """
    attrs: Dict[str, str] = {}
    raw_path_attr_name = "path"
    for m in ATTR_PAIR_RE.finditer(line_text or ""):
        k_orig = m.group(1).lower()
        k = k_orig
        if k.startswith("pat"):
            raw_path_attr_name = k_orig
            k = "path"
        elif k.startswith("start") and k.endswith("ine"):
            k = "startLine"
        elif k.startswith("end") and k.endswith("ine"):
            k = "endLine"
        elif k.endswith("ines"):
            k = "lines"
        v = m.group(2).strip().strip('"').strip("'")
        attrs[k] = v
    # Preserve explicit empty `type=""` attribute for extensionless files (`Dockerfile`, `Makefile`, `LICENSE`, etc.)
    if "type" not in attrs and re.search(r'\btype\s*[=:]\s*(?:""|\'\')', line_text or "", re.IGNORECASE):
        attrs["type"] = ""

    raw_path = attrs.get("path") or fallback_path or ""
    if raw_path and ("\\" in raw_path or ":" in raw_path):
        raw_path = re.sub(
            r"(\.(?:vscode|github|husky|circleci|agents|config))[lI|\\](?=[A-Za-z0-9_.\-])",
            lambda m: m.group(1).lower() + "\\",
            raw_path,
            flags=re.IGNORECASE,
        )
    norm_path = normalize_vfs_path(raw_path)
    p_obj = Path(norm_path)
    ext = attrs.get("type") or p_obj.suffix or ""
    if not ext and p_obj.name.startswith(".") and len(p_obj.name) > 1:
        # Preserve dotfile identity (`.prettierignore`, `.gitignore`, `.env`, `.npmrc`, etc.)
        ext = p_obj.name.lower()
    if ext and not ext.startswith("."):
        ext = "." + ext

    def _to_int(val: Optional[str]) -> int:
        if not val:
            return 0
        fixed = str(val).translate(_OCR_DIGIT_FIX_TABLE)
        digits = _RE_NON_DIGITS.sub("", fixed)
        return int(digits) if digits else 0

    raw_size_str = attrs.get("size")
    raw_lines_str = attrs.get("lines")
    raw_chars_str = attrs.get("chars")
    raw_start_line_str = attrs.get("startLine")
    raw_end_line_str = attrs.get("endLine")
    expected_size = _to_int(raw_size_str)
    expected_lines = _to_int(raw_lines_str)
    expected_chars = _to_int(raw_chars_str)
    expected_start_line = _to_int(raw_start_line_str)
    expected_end_line = _to_int(raw_end_line_str)
    has_type_attr = bool(ext) or ("type" in attrs)
    has_all_attributes = bool(
        raw_path
        and has_type_attr
        and raw_size_str is not None
        and raw_lines_str is not None
        and raw_chars_str is not None
    )

    if raw_path:
        range_suffix = ""
        if expected_start_line > 0:
            range_suffix += f' startLine="{expected_start_line}"'
        if expected_end_line > 0:
            range_suffix += f' endLine="{expected_end_line}"'
        canonical_tag = (
            f'<!-- CODESCAN_FILE_START path="{raw_path}" type="{ext}" '
            f'size="{expected_size}" lines="{expected_lines}" chars="{expected_chars}"{range_suffix} -->'
        )
    else:
        canonical_tag = _normalize_codescan_tags(line_text.strip())

    return {
        "path": raw_path,
        "patth": raw_path,
        "raw_path_attr_name": raw_path_attr_name,
        "normalized_path": norm_path,
        "type": ext.lower(),
        "ext": ext.lower(),
        "size": expected_size,
        "lines": expected_lines,
        "chars": expected_chars,
        "start_line": expected_start_line,
        "end_line": expected_end_line,
        "expected_size": expected_size,
        "expected_lines": expected_lines,
        "expected_chars": expected_chars,
        "expected_start_line": expected_start_line,
        "expected_end_line": expected_end_line,
        "has_all_attributes": has_all_attributes,
        "raw_attributes": attrs,
        "canonical_tag": canonical_tag,
    }


def estimate_max_markdown_lines_for_part(declared_lines: int = 0, files_in_part: int = 0) -> int:
    """
    Analyzer's top header `Lines: **N**` reports total SOURCE CODE lines in the part,
    whereas `CODESCAN_INDEX` Start Line / End Line are 1-based MARKDOWN file lines
    (which also include the part header, `## Directory Structure`, `CODESCAN_INDEX`
    table, per-file headings, `CODESCAN_FILE_START/END` markers, and code fences —
    roughly 11-14 markdown lines per file plus ~30 lines of top header overhead).

    Returns a generous upper bound on valid markdown line numbers for this part,
    or 0 when `declared_lines <= 0`.
    """
    dl = int(declared_lines or 0)
    if dl <= 0:
        return 0
    fip = max(0, int(files_in_part or 0))
    if fip > 0:
        return dl + max(120, fip * 16 + 70)
    return dl + max(180, int(dl * 0.5) + 120)


def merge_codescan_index_entries(
    existing: Optional[List[Dict[str, Any]]],
    incoming: Optional[List[Dict[str, Any]]],
    overwrite_status: bool = False,
) -> List[Dict[str, Any]]:
    """
    Merges two CODESCAN_INDEX entry lists by `file_number` (or `normalized_path`),
    preserving richer non-zero attributes and live verification status.
    """
    by_num: Dict[int, Dict[str, Any]] = {}
    by_path: Dict[str, Dict[str, Any]] = {}
    ordered: List[Dict[str, Any]] = []

    for item in (existing or []):
        if not isinstance(item, dict):
            continue
        cp = dict(item)
        ordered.append(cp)
        fnum = int(cp.get("file_number") or 0)
        npath = str(cp.get("normalized_path") or cp.get("path") or "").strip().lower()
        if fnum > 0:
            by_num[fnum] = cp
        if npath:
            by_path[npath] = cp

    for inc in (incoming or []):
        if not isinstance(inc, dict):
            continue
        fnum = int(inc.get("file_number") or 0)
        npath = str(inc.get("normalized_path") or inc.get("path") or "").strip().lower()
        tgt = (by_num.get(fnum) if fnum > 0 else None) or (by_path.get(npath) if npath else None)
        if tgt is not None:
            was_skipped = bool(tgt.get("skipped")) or str(tgt.get("verification_status") or "").lower() == "skipped"
            for k, v in inc.items():
                if k in ("skipped", "skip_reason", "skipped_at"):
                    if k == "skipped" and was_skipped and not v and not overwrite_status:
                        continue
                    tgt[k] = v
                elif k in ("verification_status", "scanned", "markers_paired", "start_marker_detected", "attribute_checks", "mismatch_reasons"):
                    if not overwrite_status and k == "verification_status" and was_skipped and v != "skipped":
                        continue
                    if not overwrite_status and k == "verification_status" and v == "pending" and tgt.get("verification_status") in ("matched", "mismatch", "skipped"):
                        continue
                    tgt[k] = v
                elif v not in (None, "", 0, [], {}):
                    tgt[k] = v
                elif k not in tgt:
                    tgt[k] = v
            if was_skipped and not overwrite_status:
                tgt["skipped"] = True
                tgt["verification_status"] = "skipped"
            if fnum > 0:
                by_num[fnum] = tgt
            if npath:
                by_path[npath] = tgt
        else:
            cp = dict(inc)
            ordered.append(cp)
            if fnum > 0:
                by_num[fnum] = cp
            if npath:
                by_path[npath] = cp

    return sorted(
        ordered,
        key=lambda e: (
            int(e.get("file_number") or 0) if int(e.get("file_number") or 0) > 0 else 999999,
            int(e.get("start_line") or 0),
            str(e.get("path") or ""),
        ),
    )


def reconcile_codescan_index_with_vfs(
    index_entries: Optional[List[Dict[str, Any]]],
    vfs_files: Optional[List[Dict[str, Any]]],
    start_markers: Optional[List[Dict[str, Any]]] = None,
    current_bottom_line: int = 0,
    is_part_complete: bool = False,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """
    Cross-checks every file in the part's CODESCAN_INDEX against the actual VFS-extracted files
    and `<!-- CODESCAN_FILE_START ... -->` attributes (`type`, `chars`, `size`, `lines`, `startLine`, `endLine`).

    Assigns deterministic per-file `verification_status` for the Left Sidebar UI:
      - 'pending'  (grey):  file has not finished OCR yet
      - 'matched'  (green): OCR'd VFS attributes match CODESCAN_INDEX and CODESCAN_FILE_START
      - 'mismatch' (red):   one or more attributes (startLine, endLine, lines, size, chars, type, path, or pairing) do not match
    """
    base_entries: List[Dict[str, Any]] = [dict(e) for e in (index_entries or []) if isinstance(e, dict)]
    vfs_list = [vf for vf in (vfs_files or []) if isinstance(vf, dict)]
    marker_list = [sm for sm in (start_markers or []) if isinstance(sm, dict)]

    # Build lookup maps for VFS files
    vf_by_num: Dict[int, Dict[str, Any]] = {}
    vf_by_path: Dict[str, Dict[str, Any]] = {}
    vf_by_start: Dict[int, Dict[str, Any]] = {}
    used_vf_ids: set = set()

    for pos, vf in enumerate(vfs_list):
        vf_idx = int(vf.get("index") or 0)
        vf_npath = str(vf.get("normalized_path") or normalize_vfs_path(str(vf.get("path") or ""))).strip().lower()
        vf_sl = int(vf.get("tag_start_md_line") or 0)
        if vf_idx > 0 and vf_idx not in vf_by_num:
            vf_by_num[vf_idx] = vf
        if vf_npath and vf_npath not in vf_by_path:
            vf_by_path[vf_npath] = vf
        if vf_sl > 0 and vf_sl not in vf_by_start:
            vf_by_start[vf_sl] = vf

    # Fallback: if no CODESCAN_INDEX existed (older markdown format), synthesize sidebar entries from VFS files
    if not base_entries and vfs_list:
        for pos, vf in enumerate(vfs_list, start=1):
            raw_p = str(vf.get("path") or vf.get("normalized_path") or "")
            norm_p = str(vf.get("normalized_path") or normalize_vfs_path(raw_p))
            base_entries.append({
                "file_number": int(vf.get("index") or pos),
                "path": raw_p,
                "normalized_path": norm_p,
                "short_name": vf.get("short_name") or Path(norm_p or "unnamed").name,
                "start_line": int(vf.get("expected_start_line") or vf.get("tag_start_md_line") or 0),
                "end_line": int(vf.get("expected_end_line") or (vf.get("end_md_line") if vf.get("markers_paired") else 0) or 0),
                "lines": int(vf.get("expected_lines") or 0),
                "size": int(vf.get("expected_size") or 0),
                "type": str(vf.get("ext") or vf.get("type") or Path(norm_p).suffix.lower()),
                "chars": int(vf.get("expected_chars") or 0),
                "source": "file_marker",
            })

    reconciled: List[Dict[str, Any]] = []
    for entry in base_entries:
        fnum = int(entry.get("file_number") or 0)
        raw_p = str(entry.get("path") or "")
        norm_p = str(entry.get("normalized_path") or normalize_vfs_path(raw_p))
        norm_p_low = norm_p.strip().lower()
        short_name = str(entry.get("short_name") or Path(norm_p or raw_p.replace("\\", "/") or "unnamed").name)
        idx_start = int(entry.get("start_line") or 0)
        idx_end = int(entry.get("end_line") or 0)
        idx_lines = int(entry.get("lines") or 0)
        idx_size = int(entry.get("size") or 0)
        idx_type = str(entry.get("type") or Path(norm_p).suffix.lower() or "").lower()
        idx_chars = int(entry.get("chars") or 0)

        # Match corresponding VFS file (by exact path, OCR-tolerant path, file_number, or start_line within +-2)
        vf: Optional[Dict[str, Any]] = None
        if norm_p_low and norm_p_low in vf_by_path:
            vf = vf_by_path[norm_p_low]
        elif norm_p_low:
            for cand_v in vfs_list:
                if id(cand_v) in used_vf_ids:
                    continue
                if paths_match_with_ocr_tolerance(norm_p, str(cand_v.get("normalized_path") or cand_v.get("path") or "")):
                    vf = cand_v
                    break
        if vf is None and fnum > 0 and fnum in vf_by_num:
            cand = vf_by_num[fnum]
            cand_np = str(cand.get("normalized_path") or "").strip().lower()
            if (
                not norm_p_low
                or cand_np == norm_p_low
                or Path(cand_np).name == Path(norm_p_low).name
                or paths_match_with_ocr_tolerance(norm_p, cand_np)
            ):
                vf = cand
        if vf is None and idx_start > 0:
            for d_sl in (0, -1, 1, -2, 2):
                if (idx_start + d_sl) in vf_by_start:
                    vf = vf_by_start[idx_start + d_sl]
                    break

        if vf is not None:
            used_vf_ids.add(id(vf))

        # Check start_markers fallback for early type/chars enrichment
        sm_match: Optional[Dict[str, Any]] = None
        for sm in marker_list:
            sm_np = normalize_vfs_path(str(sm.get("path") or "")).strip().lower()
            sm_ln = int(sm.get("line_number") or sm.get("md_line") or 0)
            if (norm_p_low and sm_np == norm_p_low) or (idx_start > 0 and sm_ln > 0 and abs(sm_ln - idx_start) <= 2):
                sm_match = sm
                break

        marker_type = str(
            (vf.get("ext") or vf.get("type") if vf else "")
            or (sm_match.get("type") if sm_match else "")
            or idx_type
            or ""
        ).lower()
        if marker_type and not marker_type.startswith("."):
            marker_type = "." + marker_type

        marker_chars = int(
            (vf.get("expected_chars") if vf else 0)
            or (sm_match.get("chars") if sm_match else 0)
            or idx_chars
            or 0
        )
        marker_start_line = int(
            (vf.get("expected_start_line") if vf else 0)
            or (sm_match.get("start_line") if sm_match else 0)
            or 0
        )
        marker_end_line = int(
            (vf.get("expected_end_line") if vf else 0)
            or (sm_match.get("end_line") if sm_match else 0)
            or 0
        )
        marker_lines = int((vf.get("expected_lines") if vf else 0) or (sm_match.get("lines") if sm_match else 0) or 0)
        marker_size = int((vf.get("expected_size") if vf else 0) or (sm_match.get("size") if sm_match else 0) or 0)

        exp_start = idx_start or marker_start_line
        exp_end = idx_end or marker_end_line
        exp_lines = idx_lines or marker_lines
        exp_size = idx_size or marker_size
        exp_chars = marker_chars

        status = "pending"
        scanned = False
        markers_paired = False
        start_detected = bool(vf is not None or sm_match is not None)
        act_start = int(vf.get("tag_start_md_line") or 0) if vf else (int(sm_match.get("line_number") or 0) if sm_match else 0)
        act_end = int(vf.get("end_md_line") or 0) if (vf and vf.get("markers_paired")) else 0
        act_lines = int(vf.get("actual_lines") or 0) if vf else 0
        act_size = int(vf.get("actual_size") or 0) if vf else 0
        act_chars = int(vf.get("actual_chars") or 0) if vf else 0
        act_type = (Path(str(vf.get("normalized_path") or "")).suffix.lower() if vf else "") or marker_type
        fids = list(vf.get("source_frame_ids") or []) if vf else []
        mismatch_reasons: List[str] = []
        attr_checks: Dict[str, Dict[str, Any]] = {}

        if vf is not None and vf.get("markers_paired"):
            scanned = True
            markers_paired = True

            # 1. startLine check (actual tag start line vs index & start marker)
            sl_ok = True
            if exp_start > 0:
                sl_ok = (act_start == exp_start) and (marker_start_line <= 0 or marker_start_line == exp_start)
                if not sl_ok:
                    mismatch_reasons.append(f"startLine mismatch (actual L{act_start} vs expected L{exp_start})")
            attr_checks["start_line"] = {"expected": exp_start, "actual": act_start, "delta": (act_start - exp_start) if exp_start > 0 else 0, "matched": sl_ok}

            # 2. endLine check (actual tag end line vs index & start marker)
            el_ok = True
            if exp_end > 0:
                el_ok = (act_end == exp_end) and (marker_end_line <= 0 or marker_end_line == exp_end)
                if not el_ok:
                    mismatch_reasons.append(f"endLine mismatch (actual L{act_end} vs expected L{exp_end})")
            attr_checks["end_line"] = {"expected": exp_end, "actual": act_end, "delta": (act_end - exp_end) if exp_end > 0 else 0, "matched": el_ok}

            # 3. lines check (actual VFS code lines vs index & start marker)
            ln_ok = True
            if exp_lines > 0:
                ln_ok = (act_lines == exp_lines) and (marker_lines <= 0 or idx_lines <= 0 or marker_lines == idx_lines)
                if not ln_ok:
                    mismatch_reasons.append(f"lines mismatch ({act_lines} vs {exp_lines})")
            attr_checks["lines"] = {"expected": exp_lines, "actual": act_lines, "delta": (act_lines - exp_lines) if exp_lines > 0 else 0, "matched": ln_ok}

            # 4. size / bytes check (actual VFS UTF-8 byte length vs index & start marker)
            sz_ok = True
            if exp_size > 0:
                sz_ok = bool(vf.get("size_matches") if marker_size == exp_size else (act_size == exp_size)) and (marker_size <= 0 or idx_size <= 0 or marker_size == idx_size)
                if not sz_ok:
                    mismatch_reasons.append(f"size mismatch ({act_size}B vs {exp_size}B)")
            attr_checks["size"] = {"expected": exp_size, "actual": act_size, "delta": (act_size - exp_size) if exp_size > 0 else 0, "matched": sz_ok}

            # 5. chars check (from CODESCAN_FILE_START / index)
            ch_ok = True
            if exp_chars > 0:
                vf_exp_chars = int(vf.get("expected_chars") or 0)
                ch_ok = bool(vf.get("chars_matches") if (vf_exp_chars == exp_chars and vf_exp_chars > 0) else (act_chars == exp_chars))
                if not ch_ok:
                    mismatch_reasons.append(f"chars mismatch ({act_chars} vs {exp_chars})")
            attr_checks["chars"] = {"expected": exp_chars, "actual": act_chars, "delta": (act_chars - exp_chars) if exp_chars > 0 else 0, "matched": ch_ok}

            # 6. type check
            tp_ok = True
            if marker_type and act_type:
                tp_ok = (marker_type.lower() == act_type.lower())
                if not tp_ok:
                    mismatch_reasons.append(f"type mismatch ({act_type} vs {marker_type})")
            attr_checks["type"] = {"expected": marker_type, "actual": act_type, "matched": tp_ok}

            # 7. path check (allowing case/1-char OCR confusable drift between _map.md and CODESCAN_FILE_START)
            vf_norm_raw = str(vf.get("normalized_path") or "")
            vf_norm_low = vf_norm_raw.strip().lower()
            path_ok = (
                not norm_p_low
                or not vf_norm_low
                or vf_norm_low == norm_p_low
                or Path(vf_norm_low).name == Path(norm_p_low).name
                or paths_match_with_ocr_tolerance(norm_p, vf_norm_raw)
            )
            if not path_ok:
                mismatch_reasons.append(f"path mismatch ({vf.get('normalized_path')} vs {norm_p})")
            attr_checks["path"] = {"expected": norm_p, "actual": vf_norm_raw, "matched": path_ok}

            all_ok = bool(sl_ok and el_ok and ln_ok and sz_ok and ch_ok and tp_ok and path_ok)
            status = "matched" if all_ok else "mismatch"
        elif vf is not None and not vf.get("markers_paired"):
            # File started OCR; only mark mismatch if scan is already complete or clearly scrolled past end_line
            passed_end = bool(is_part_complete or (exp_end > 0 and current_bottom_line >= exp_end + 8))
            if passed_end:
                scanned = True
                status = "mismatch"
                mismatch_reasons.append("missing CODESCAN_FILE_END marker")
                attr_checks["end_line"] = {"expected": exp_end, "actual": 0, "delta": -exp_end if exp_end > 0 else 0, "matched": False}
            else:
                status = "pending"
        is_entry_skipped = bool(entry.get("skipped")) or str(entry.get("verification_status") or "").lower() == "skipped"
        if is_entry_skipped:
            status = "skipped"
            scanned = False
            mismatch_reasons = []
        elif is_part_complete and exp_end > 0 and vf is None:
            # Part finished capturing completely, yet this indexed file was never found in VFS
            scanned = True
            status = "mismatch"
            mismatch_reasons.append(f"file missing from OCR output (expected L{exp_start}-L{exp_end})")

        reconciled.append({
            "file_number": fnum,
            "path": raw_p,
            "normalized_path": norm_p,
            "short_name": short_name,
            "start_line": exp_start,
            "end_line": exp_end,
            "lines": exp_lines,
            "size": exp_size,
            "type": marker_type,
            "chars": exp_chars,
            "skipped": is_entry_skipped,
            "skip_reason": str(entry.get("skip_reason") or "") if is_entry_skipped else "",
            "verification_status": status,
            "scanned": scanned,
            "markers_paired": markers_paired,
            "start_marker_detected": start_detected,
            "actual_start_line": act_start,
            "actual_end_line": act_end,
            "actual_lines": act_lines,
            "actual_size": act_size,
            "actual_chars": act_chars,
            "actual_type": act_type,
            "attribute_checks": attr_checks,
            "mismatch_reasons": mismatch_reasons,
            "source_frame_ids": fids,
            "source": str(entry.get("source") or "codescan_index"),
            "index_md_line": int(entry.get("index_md_line") or 0),
            "dir_structure_matched": bool(entry.get("dir_structure_matched", False)),
            "dir_start_line": int(entry.get("dir_start_line") or 0),
            "dir_end_line": int(entry.get("dir_end_line") or 0),
            "dir_range_aligned": bool(entry.get("dir_range_aligned", False)),
            "index_populated": bool(entry.get("index_populated", str(entry.get("source") or "") != "directory_structure")),
            "p0_verification_status": str(entry.get("p0_verification_status") or "undetermined"),
            "p0_match_pct": float(entry.get("p0_match_pct") or 0.0),
            "p0_mismatch_reasons": list(entry.get("p0_mismatch_reasons") or []),
        })

    # Include any extra VFS files not present in index_entries (edge case)
    for vf in vfs_list:
        if id(vf) in used_vf_ids:
            continue
        raw_p = str(vf.get("path") or vf.get("normalized_path") or "")
        norm_p = str(vf.get("normalized_path") or normalize_vfs_path(raw_p))
        paired = bool(vf.get("markers_paired"))
        st = "pending" if not paired else ("matched" if vf.get("all_metrics_match") else "mismatch")
        reconciled.append({
            "file_number": int(vf.get("index") or (len(reconciled) + 1)),
            "path": raw_p,
            "normalized_path": norm_p,
            "short_name": vf.get("short_name") or Path(norm_p or "unnamed").name,
            "start_line": int(vf.get("expected_start_line") or vf.get("tag_start_md_line") or 0),
            "end_line": int(vf.get("expected_end_line") or (vf.get("end_md_line") if paired else 0) or 0),
            "lines": int(vf.get("expected_lines") or 0),
            "size": int(vf.get("expected_size") or 0),
            "type": str(vf.get("ext") or vf.get("type") or ""),
            "chars": int(vf.get("expected_chars") or 0),
            "verification_status": st,
            "scanned": paired,
            "markers_paired": paired,
            "start_marker_detected": True,
            "actual_start_line": int(vf.get("tag_start_md_line") or 0),
            "actual_end_line": int(vf.get("end_md_line") or 0) if paired else 0,
            "actual_lines": int(vf.get("actual_lines") or 0),
            "actual_size": int(vf.get("actual_size") or 0),
            "actual_chars": int(vf.get("actual_chars") or 0),
            "actual_type": str(vf.get("ext") or ""),
            "attribute_checks": {},
            "mismatch_reasons": list(vf.get("mismatch_reasons") or []),
            "source_frame_ids": list(vf.get("source_frame_ids") or []),
            "source": "file_marker",
        })

    reconciled.sort(
        key=lambda e: (
            int(e.get("file_number") or 0) if int(e.get("file_number") or 0) > 0 else 999999,
            int(e.get("start_line") or 0),
        )
    )

    skipped_cnt = sum(1 for e in reconciled if e.get("skipped") or e["verification_status"] == "skipped")
    matched_cnt = sum(1 for e in reconciled if not e.get("skipped") and e["verification_status"] == "matched")
    mismatch_cnt = sum(1 for e in reconciled if not e.get("skipped") and e["verification_status"] == "mismatch")
    pending_cnt = max(0, len(reconciled) - matched_cnt - mismatch_cnt - skipped_cnt)
    summary = {
        "total": len(reconciled),
        "matched": matched_cnt,
        "mismatch": mismatch_cnt,
        "skipped": skipped_cnt,
        "pending": pending_cnt,
        "has_index": len(reconciled) > 0,
    }
    return reconciled, summary


def extract_capture_image_metadata_markers(
    image_input: Any,
    fallback_top_line: int = 0,
    fallback_file_name: str = "",
    frame_id: str = "",
    page_index: int = 0,
) -> Dict[str, Any]:
    """
    Inspects a captured frame/screenshot (Dark-Mode editor, Light-Mode editor, or Markdown preview)
    during [Bundle Detect] or [Frame Acquire] to extract:
      1. Top title-bar filename & part suffix (e.g. `matrix_main_26-11-08-2-05pm_part2.md` -> `part2`)
      2. Top-of-file Part Header detail attributes (`part_number`, `total_parts`, `files_in_part`,
         `total_project_files`, `part_size_kb`, `declared_lines`, `declared_chars`)
      3. All visible `CODESCAN_FILE_START` (including multi-row wrapped tags) and `CODESCAN_FILE_END`
         content markers with `path`, `type`, `size`, `lines`, and `chars` attributes.

    When `image_input` is a Dark-Mode editor PNG path on disk, delegates to `worker_scan_image`
    so `_FRAME_SCAN_CACHE` is populated and downstream OCR nodes incur zero duplicate OCR work.
    """
    import cv2
    import numpy as np
    from ocr_engine import worker_scan_image, get_rapid_ocr

    img_path: Optional[Path] = None
    img_bgr: Optional[np.ndarray] = None

    if isinstance(image_input, (str, Path)):
        p_cand = Path(str(image_input))
        if p_cand.exists() and p_cand.is_file():
            img_path = p_cand
            img_bgr = cv2.imread(str(p_cand))
    elif isinstance(image_input, (bytes, bytearray)):
        if len(image_input) > 64:
            img_bgr = cv2.imdecode(np.frombuffer(image_input, dtype=np.uint8), cv2.IMREAD_COLOR)
    elif isinstance(image_input, np.ndarray):
        img_bgr = image_input

    if img_bgr is None or img_bgr.size == 0:
        return {
            "is_map_file": False,
            "has_codescan_map_start": False,
            "has_codescan_map_end": False,
            "codescan_map_start_line": 0,
            "codescan_map_end_line": 0,
            "detected_title_bar_file_name": "",
            "detected_title_bar_part": 0,
            "actual_part_number": 0,
            "title_bar_file_name": fallback_file_name or "",
            "codescan_starts": [],
            "codescan_ends": [],
            "logical_rows": [],
            "top_line": fallback_top_line or 0,
            "bottom_line": fallback_top_line or 0,
            "logical_rows_count": 0,
            "scan_mode": "unavailable",
        }

    h, w = img_bgr.shape[:2]
    # Keep ACTUAL detected title-bar filename strictly separate from caller's `fallback_file_name`
    # so we can ALWAYS verify which part is genuinely open on screen!
    detected_title_bar_file_name = ""
    detected_title_bar_part = 0
    if h >= 300 and img_bgr is not None:
        try:
            from alignment_engine import parse_multipart_markdown_filename
            ocr = get_rapid_ocr()
            # Teams/OneDrive document title bar sits at ~9%..21% height (below OS status bar + Teams window chrome)
            y_bar1 = max(0, int(round(h * 0.08)))
            y_bar2 = min(h, max(y_bar1 + 72, int(round(h * 0.22))))
            bar_crop = img_bgr[y_bar1:y_bar2, 0:int(round(w * 0.78))]
            if bar_crop.size > 0:
                bar_pad = cv2.copyMakeBorder(bar_crop, 80, 80, 24, 24, cv2.BORDER_REPLICATE)
                bar_res, _ = ocr(bar_pad)
                tb_tokens = []
                for entry in (bar_res or []):
                    t_str = str(entry[1] or "").strip()
                    if t_str:
                        tb_tokens.append((min(p[0] for p in entry[0]), t_str))
                tb_tokens.sort(key=lambda x: x[0])
                tb_joined = " ".join(t for _, t in tb_tokens)
                m_fn = _RE_MD_FILENAME_TOKEN.search(tb_joined)
                if not m_fn:
                    tb_rejoined = re.sub(r"([A-Za-z0-9])\s+(part\s*\d+)\b", r"\1_\2", tb_joined, flags=re.IGNORECASE)
                    tb_rejoined = re.sub(r"\s+\.?md\b", ".md", tb_rejoined, flags=re.IGNORECASE)
                    tb_rejoined = re.sub(r"(part)\s+(\d+)", r"\1\2", tb_rejoined, flags=re.IGNORECASE)
                    m_fn = _RE_MD_FILENAME_TOKEN.search(tb_rejoined)
                if m_fn:
                    detected_title_bar_file_name = m_fn.group(1).strip()
                    mp_tb = parse_multipart_markdown_filename(detected_title_bar_file_name)
                    if mp_tb.get("file_name"):
                        detected_title_bar_file_name = str(mp_tb["file_name"])
                    detected_title_bar_part = int(mp_tb.get("part_number") or 0)
        except Exception:
            pass

    title_bar_file_name = detected_title_bar_file_name or (fallback_file_name or "").strip()
    logical_rows: List[Dict[str, Any]] = []
    scan_mode = "rapid_ocr_visual_rows"
    top_line = int(fallback_top_line or 0)
    bottom_line = int(fallback_top_line or 0)
    leading_continuation = None

    # 1. Fast cached Dark-Mode editor scan when backed by a frame PNG on disk
    if img_path is not None:
        try:
            scan_res = worker_scan_image(str(img_path))
        except Exception:
            scan_res = {"invalid_editor_frame": True, "lines": []}
        ws_lines = scan_res.get("lines") or []
        ws_top = int(scan_res.get("top_line") or 0)
        ws_bot = int(scan_res.get("bottom_line") or 0)
        # Guard against orange focus border causing worker_scan_image to collapse 20+ lines into 1 garbled line!
        collapsed_single_line = bool(h >= 400 and len(ws_lines) <= 2 and (ws_bot - ws_top) <= 1)
        if not scan_res.get("invalid_editor_frame") and ws_lines and not collapsed_single_line:
            scan_mode = "worker_scan_cached"
            top_line = int(ws_top or top_line or 1)
            bottom_line = int(ws_bot or top_line)
            leading_continuation = scan_res.get("leading_wrapped_continuation")
            for item in ws_lines:
                logical_rows.append({
                    "line_number": int(item.get("line_number") or 0),
                    "text": str(item.get("text") or ""),
                    "is_wrapped": bool(item.get("is_wrapped")),
                    "confidence": float(item.get("confidence", 1.0) or 1.0),
                    "y_top": int(item.get("y_top") or 0),
                    "y_bottom": int(item.get("y_bottom") or 0),
                })

    # 2. Universal RapidOCR visual-row clustering fallback (Light Mode, Preview Mode, or raw ndarray)
    if not logical_rows:
        ocr = get_rapid_ocr()
        ocr_img = img_bgr
        pad_top = 0
        pad_left = 0
        if h < 220 or (w / max(1, h)) > 3.5:
            pad_top = max(90, int(round(max(0.0, w * 0.34 - h) * 0.5)))
            pad_left = 20
            ocr_img = cv2.copyMakeBorder(img_bgr, pad_top, pad_top, pad_left, pad_left, cv2.BORDER_REPLICATE)

        raw_res, _ = ocr(ocr_img)
        boxes: List[Dict[str, Any]] = []
        title_bar_boxes: List[Dict[str, Any]] = []
        heights: List[float] = []
        title_bar_max_y = min(88.0, h * 0.14) if h >= 240 else -1.0

        for entry in (raw_res or []):
            pts, txt, conf = entry[0], str(entry[1] or "").strip(), float(entry[2] or 0.0)
            if not txt:
                continue
            xs = [float(p[0]) - pad_left for p in pts]
            ys = [float(p[1]) - pad_top for p in pts]
            x1, x2 = min(xs), max(xs)
            y1, y2 = min(ys), max(ys)
            cy = 0.5 * (y1 + y2)
            bh = max(8.0, y2 - y1)

            if title_bar_max_y > 0 and cy <= title_bar_max_y:
                title_bar_boxes.append({"x1": x1, "text": txt})
                continue

            boxes.append({
                "x1": x1,
                "x2": x2,
                "y1": y1,
                "y2": y2,
                "cy": cy,
                "bh": bh,
                "text": txt,
                "conf": conf,
            })
            heights.append(bh)

        if title_bar_boxes and not title_bar_file_name:
            title_bar_boxes.sort(key=lambda b: b["x1"])
            tb_joined = " ".join(b["text"] for b in title_bar_boxes)
            m_fn_direct = _RE_MD_FILENAME_TOKEN.search(tb_joined)
            if m_fn_direct:
                title_bar_file_name = m_fn_direct.group(1).strip()
            else:
                # Reconstruct split title-bar tokens e.g. 'matrix_main_26-11-08-2-05pm part2 md' -> 'matrix_main_26-11-08-2-05pm_part2.md'
                tb_rejoined = re.sub(r"([A-Za-z0-9])\s+(part\s*\d+)\b", r"\1_\2", tb_joined, flags=re.IGNORECASE)
                tb_rejoined = re.sub(r"\s+\.?md\b", ".md", tb_rejoined, flags=re.IGNORECASE)
                tb_rejoined = re.sub(r"(part)\s+(\d+)", r"\1\2", tb_rejoined, flags=re.IGNORECASE)
                m_fn_rejoined = _RE_MD_FILENAME_TOKEN.search(tb_rejoined)
                if m_fn_rejoined:
                    title_bar_file_name = m_fn_rejoined.group(1).strip()

        boxes.sort(key=lambda b: (b["cy"], b["x1"]))
        med_bh = float(np.median(heights)) if heights else 20.0
        row_tol_y = max(9.5, 0.48 * med_bh)

        v_rows: List[List[Dict[str, Any]]] = []
        for b in boxes:
            if not v_rows:
                v_rows.append([b])
                continue
            prev_row = v_rows[-1]
            prev_cy = sum(x["cy"] for x in prev_row) / len(prev_row)
            if abs(b["cy"] - prev_cy) <= row_tol_y:
                prev_row.append(b)
            else:
                v_rows.append([b])

        parsed_vrows: List[Dict[str, Any]] = []
        gutter_x2_samples: List[float] = []
        for r_boxes in v_rows:
            r_boxes.sort(key=lambda x: x["x1"])
            first_b = r_boxes[0]
            first_t = first_b["text"].strip()
            gutter_ln: Optional[int] = None
            code_parts: List[str] = []
            code_min_x = first_b["x1"]

            if (
                re.fullmatch(r"\d{1,6}", first_t)
                and first_b["x1"] <= max(115.0, w * 0.11)
                and first_b["x2"] <= max(150.0, w * 0.14)
                and (len(r_boxes) == 1 or (r_boxes[1]["x1"] - first_b["x2"]) >= -1.0)
            ):
                gutter_ln = int(first_t)
                gutter_x2_samples.append(first_b["x2"])
                code_parts = [b["text"] for b in r_boxes[1:]]
                code_min_x = r_boxes[1]["x1"] if len(r_boxes) > 1 else (first_b["x2"] + 16.0)
            else:
                m_lead = (
                    re.match(
                        r"^(\d{1,6})\s+(#|>|`|\||├|└|\.|<!--|<[!—\-–]|C[O0]DESCAN|[A-Za-z\"'{}\[\]])",
                        first_t,
                        re.IGNORECASE,
                    )
                    if first_b["x1"] <= max(95.0, w * 0.09)
                    else None
                )
                if m_lead:
                    gutter_ln = int(m_lead.group(1))
                    gutter_x2_samples.append(first_b["x1"] + 28.0)
                    rem_first = first_t[len(m_lead.group(1)):].strip()
                    code_parts = ([rem_first] if rem_first else []) + [b["text"] for b in r_boxes[1:]]
                    code_min_x = first_b["x1"] + 32.0
                else:
                    code_parts = [b["text"] for b in r_boxes]

            mean_conf = sum(b["conf"] for b in r_boxes) / max(1, len(r_boxes))
            parsed_vrows.append({
                "gutter_ln": gutter_ln,
                "text": " ".join(p for p in code_parts if p).strip(),
                "code_min_x": code_min_x,
                "cy": sum(b["cy"] for b in r_boxes) / len(r_boxes),
                "conf": round(mean_conf, 3),
            })

        has_gutter_col = len(gutter_x2_samples) >= 1
        gutter_right_x = float(np.median(gutter_x2_samples)) if gutter_x2_samples else 50.0
        cy_diffs = [
            parsed_vrows[i + 1]["cy"] - parsed_vrows[i]["cy"]
            for i in range(len(parsed_vrows) - 1)
            if 10.0 <= (parsed_vrows[i + 1]["cy"] - parsed_vrows[i]["cy"]) <= 45.0
        ]
        med_pitch_y = float(np.median(cy_diffs)) if cy_diffs else max(18.0, med_bh * 1.25)
        first_gutter_idx = next(
            (idx_r for idx_r, vr in enumerate(parsed_vrows) if vr["gutter_ln"] is not None),
            -1,
        )
        seq_ln = max(1, fallback_top_line or 1)
        bottom_chrome_y = (h * 0.935) if h >= 400 else float(h + 1)

        for vr_idx, vr in enumerate(parsed_vrows):
            if vr["cy"] >= bottom_chrome_y:
                continue
            g_ln = vr["gutter_ln"]
            v_txt = vr["text"]
            # Skip Teams title-bar / formatting-toolbar chrome rows ('B I S H1 ...') that appear
            # ABOVE the first explicit editor gutter line so fallback_top_line never hallucinates
            # bogus high line numbers on an unscrolled viewport!
            if has_gutter_col and first_gutter_idx >= 0 and vr_idx < first_gutter_idx and g_ln is None:
                continue
            if g_ln is not None:
                seq_ln = g_ln + 1
                logical_rows.append({
                    "line_number": g_ln,
                    "had_explicit_gutter": True,
                    "last_cy": vr["cy"],
                    "text": v_txt,
                    "is_wrapped": False,
                    "confidence": vr["conf"],
                })
                continue

            # Blank-gutter continuation row immediately beneath an explicit gutter row OR wrapped CODESCAN_FILE_START tag
            if logical_rows:
                prev_entry = logical_rows[-1]
                prev_txt = prev_entry["text"].strip()
                dy_prev = vr["cy"] - float(prev_entry.get("last_cy") or vr["cy"])
                is_unclosed_start = bool(
                    CODESCAN_START_RESILIENT_RE.match(prev_txt)
                    and not prev_txt.endswith("-->")
                )
                is_code_col_wrap = bool(
                    has_gutter_col
                    and v_txt
                    and prev_txt
                    and prev_entry.get("had_explicit_gutter")
                    and vr["code_min_x"] >= (gutter_right_x + 4.0)
                    and 0.0 < dy_prev <= (1.85 * med_pitch_y)
                )
                if is_unclosed_start or is_code_col_wrap:
                    joiner = " " if (prev_txt and v_txt and not prev_txt.endswith(" ")) else ""
                    prev_entry["text"] = f"{prev_txt}{joiner}{v_txt}".strip()
                    prev_entry["is_wrapped"] = True
                    prev_entry["last_cy"] = vr["cy"]
                    continue

            logical_rows.append({
                "line_number": seq_ln,
                "had_explicit_gutter": False,
                "last_cy": vr["cy"],
                "text": v_txt,
                "is_wrapped": False,
                "confidence": vr["conf"],
            })
            seq_ln += 1

        explicit_numbered = [
            r["line_number"]
            for r in logical_rows
            if r.get("had_explicit_gutter") and r.get("line_number", 0) > 0
        ]
        numbered = explicit_numbered or [r["line_number"] for r in logical_rows if r.get("line_number", 0) > 0]
        if numbered:
            top_line = min(numbered)
            bottom_line = max(numbered)

    # 3. Extract CODESCAN_FILE_START, CODESCAN_FILE_END, CODESCAN_MAP_START/END, and top-of-file metadata
    codescan_starts: List[Dict[str, Any]] = []
    codescan_ends: List[Dict[str, Any]] = []
    has_codescan_map_start = False
    has_codescan_map_end = False
    codescan_map_start_line = 0
    codescan_map_end_line = 0
    pending_hdr_path = ""
    pending_hdr_idx: Optional[int] = None
    resolved_fid = frame_id or (img_path.stem if img_path else "")

    for row in logical_rows:
        ln_num = int(row.get("line_number") or 0)
        raw_txt = str(row.get("text") or "").strip()
        if not raw_txt:
            continue
        norm_txt = _normalize_codescan_tags(raw_txt)
        if CODESCAN_MAP_START_RE.match(norm_txt):
            has_codescan_map_start = True
            if codescan_map_start_line == 0:
                codescan_map_start_line = ln_num
            continue
        if CODESCAN_MAP_END_RE.match(norm_txt):
            has_codescan_map_end = True
            codescan_map_end_line = ln_num
            continue
        m_h = HEADER_FILE_RE.match(norm_txt) if norm_txt.startswith("#") else None
        if m_h:
            raw_hdr_idx = m_h.group(1).translate(_OCR_DIGIT_FIX_TABLE)
            pending_hdr_idx = int(_RE_NON_DIGITS.sub("", raw_hdr_idx) or "0") or None
            pending_hdr_path = m_h.group(2).strip()
            continue

        is_tag_cand = norm_txt.startswith("<") or ("codescan" in norm_txt.lower()) or ("c0descan" in norm_txt.lower())
        if is_tag_cand and scan_mode == "worker_scan_cached" and img_bgr is not None:
            cand_ok = bool(
                CODESCAN_START_RESILIENT_RE.match(norm_txt)
                and parse_codescan_start_attributes(norm_txt, fallback_path=pending_hdr_path).get("has_all_attributes")
            ) or bool(CODESCAN_END_RESILIENT_RE.match(norm_txt))
            if not cand_ok and int(row.get("y_bottom") or 0) > int(row.get("y_top") or 0):
                try:
                    from ocr_engine import compute_editor_code_x_end
                    yt = max(0, int(row["y_top"]) - 14)
                    yb = min(h, int(row["y_bottom"]) + 34)
                    cx1 = min(w - 20, max(0, int(round(w * 0.052))))
                    cx2 = compute_editor_code_x_end(w, cx1, (h / 1080.0) if h < 720 else 1.0)
                    band = img_bgr[yt:yb, cx1:cx2]
                    if band.size > 0:
                        band_pad = cv2.copyMakeBorder(band, 70, 70, 20, 20, cv2.BORDER_REPLICATE)
                        b_res, _ = get_rapid_ocr()(band_pad)
                        b_tokens = []
                        for be in (b_res or []):
                            b_pts, b_txt = be[0], str(be[1] or "").strip()
                            if b_txt:
                                b_cy = 0.5 * (min(p[1] for p in b_pts) + max(p[1] for p in b_pts))
                                b_x1 = min(p[0] for p in b_pts)
                                b_tokens.append((b_cy, b_x1, b_txt))
                        if b_tokens:
                            b_tokens.sort(key=lambda t: (round(t[0] / 18.0), t[1]))
                            recovered_txt = _normalize_codescan_tags(" ".join(t[2] for t in b_tokens))
                            if CODESCAN_START_RESILIENT_RE.match(recovered_txt) or CODESCAN_END_RESILIENT_RE.match(recovered_txt):
                                norm_txt = recovered_txt
                                raw_txt = recovered_txt
                except Exception:
                    pass

        if is_tag_cand and CODESCAN_START_RESILIENT_RE.match(norm_txt):
            p_attrs = parse_codescan_start_attributes(norm_txt, fallback_path=pending_hdr_path)
            short_nm = Path(p_attrs["normalized_path"] or p_attrs["path"] or "unnamed").name
            codescan_starts.append({
                "md_line": ln_num,
                "heading_index": pending_hdr_idx,
                "path": p_attrs["path"],
                "short_name": short_nm,
                "normalized_path": p_attrs["normalized_path"],
                "type": p_attrs["ext"],
                "size": p_attrs["size"],
                "lines": p_attrs["expected_lines"],
                "chars": p_attrs["expected_chars"],
                "start_line": p_attrs["expected_start_line"],
                "end_line": p_attrs["expected_end_line"],
                "has_all_attributes": p_attrs["has_all_attributes"],
                "is_wrapped": bool(row.get("is_wrapped")),
                "confidence": float(row.get("confidence", 1.0) or 1.0),
                "raw_text": raw_txt,
                "canonical_tag": p_attrs["canonical_tag"],
                "frame_id": resolved_fid,
                "page_index": int(page_index or 0),
            })
            pending_hdr_path = ""
            pending_hdr_idx = None
        elif is_tag_cand and CODESCAN_END_RESILIENT_RE.match(norm_txt):
            codescan_ends.append({
                "md_line": ln_num,
                "raw_text": raw_txt,
                "frame_id": resolved_fid,
                "page_index": int(page_index or 0),
            })

    header_lines: List[str] = []
    if top_line <= 18 or scan_mode == "rapid_ocr_visual_rows":
        for row in logical_rows:
            if int(row.get("line_number") or 0) <= 28 or len(header_lines) < 20:
                header_lines.append(str(row.get("text") or ""))

    clean_logical_rows = [
        {
            "line_number": int(r.get("line_number") or 0),
            "text": str(r.get("text") or ""),
            "confidence": round(float(r.get("confidence", 1.0) or 1.0), 3),
            "is_wrapped": bool(r.get("is_wrapped")),
        }
        for r in logical_rows
        if int(r.get("line_number") or 0) > 0
    ]

    resolved_title_name = detected_title_bar_file_name or title_bar_file_name or ""
    header_joined_lower = "\n".join(header_lines).lower()
    is_map_file = bool(
        is_markdown_map_filename(detected_title_bar_file_name)
        or is_markdown_map_filename(resolved_title_name)
        or is_markdown_map_filename(fallback_file_name)
        or has_codescan_map_start
        or has_codescan_map_end
        or "(bundle map)" in header_joined_lower
        or '"schemaversion"' in header_joined_lower
    )

    return {
        "is_map_file": is_map_file,
        "has_codescan_map_start": has_codescan_map_start,
        "has_codescan_map_end": has_codescan_map_end,
        "codescan_map_start_line": codescan_map_start_line,
        "codescan_map_end_line": codescan_map_end_line,
        "detected_title_bar_file_name": detected_title_bar_file_name,
        "detected_title_bar_part": detected_title_bar_part,
        "actual_part_number": detected_title_bar_part,
        "title_bar_file_name": resolved_title_name,
        "codescan_starts": codescan_starts,
        "codescan_ends": codescan_ends,
        "leading_wrapped_continuation": leading_continuation,
        "logical_rows": clean_logical_rows,
        "top_line": top_line,
        "bottom_line": bottom_line,
        "logical_rows_count": len(logical_rows),
        "scan_mode": scan_mode,
    }


def _resolve_authoritative_part_and_bundle_drivers(
    parsed_header: Dict[str, Any],
    project_id: Optional[str] = None,
    actual_part_files: int = 0,
    actual_part_lines: int = 0,
    actual_part_chars: int = 0,
    actual_part_size_kb: float = 0.0,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """
    Merges live parsed header attributes with pre-read [Bundle Detect] ground-truth attributes
    stored in SQLite (`projects`), `state.multipart_bundle_state`, and `state.project_diagnostics_trace`
    so every scan and OCR verification step is driven by complete part & bundle metadata even
    when top-of-file header lines are scrolled offscreen or partially occluded.
    """
    hdr = dict(parsed_header or {})
    mp_state = getattr(state, "multipart_bundle_state", {}) or {}
    diag_trace = getattr(state, "project_diagnostics_trace", {}) or {}
    trace_part_drv = dict(diag_trace.get("part_metadata_driver") or {})
    trace_bundle_drv = dict(diag_trace.get("bundle_metadata_driver") or {})

    proj_row: Optional[Dict[str, Any]] = None
    if project_id:
        try:
            proj_row = db.get_project(project_id)
        except Exception:
            proj_row = None

    eff_pid_str = str(project_id or (proj_row or {}).get("id") or "").strip()
    proj_bid_str = str((proj_row or {}).get("bundle_id") or "").strip()
    diag_pid_str = str(diag_trace.get("project_id") or "").strip()
    part_drv_bid_str = str(trace_part_drv.get("bundle_id") or "").strip()
    trace_bid_str = str(trace_bundle_drv.get("bundle_id") or "").strip()
    mp_bid_str = str(mp_state.get("bundle_id") or "").strip()

    # Strictly scope global trace / multipart drivers to the target project/bundle so stale
    # metadata from a previously scanned bundle never contaminates another project's Part 1!
    trace_proj_matches = bool(
        (not eff_pid_str)
        or (
            ((not diag_pid_str) or diag_pid_str == eff_pid_str)
            and ((not part_drv_bid_str) or (proj_bid_str and part_drv_bid_str == proj_bid_str))
            and ((not trace_bid_str) or (proj_bid_str and trace_bid_str == proj_bid_str))
            and (diag_pid_str == eff_pid_str or (proj_bid_str and proj_bid_str in (part_drv_bid_str, trace_bid_str)))
        )
    )
    hdr_bname_l = str(hdr.get("bundle_name") or "").strip().lower()
    tr_bname_l = str(trace_bundle_drv.get("bundle_name") or trace_bundle_drv.get("name") or "").strip().lower()
    trace_bname_matches = bool(
        hdr_bname_l
        and tr_bname_l
        and (
            hdr_bname_l == tr_bname_l
            or (
                hasattr(state, "_identifiers_match_same_bundle")
                and state._identifiers_match_same_bundle(hdr_bname_l, tr_bname_l)
            )
        )
    )
    trace_bundle_matches = bool(
        (not eff_pid_str)
        or (proj_bid_str and trace_bid_str and proj_bid_str == trace_bid_str)
        or (not trace_bid_str and trace_bname_matches)
        or (not proj_bid_str and not trace_bid_str and trace_proj_matches)
    )
    mp_bundle_matches = bool(
        (not eff_pid_str)
        or (proj_bid_str and mp_bid_str and proj_bid_str == mp_bid_str)
        or (not proj_bid_str and not mp_bid_str)
    )
    if not trace_proj_matches:
        trace_part_drv = {}
    if not trace_bundle_matches:
        trace_bundle_drv = {}
    if not mp_bundle_matches:
        mp_state = {}

    # Determine active part_number first so we only hydrate from matching part drivers
    part_num = int(hdr.get("part_number") or 0)
    if part_num <= 0 and proj_row:
        part_num = int(proj_row.get("part_number") or 0)
    if part_num <= 0:
        part_num = int(
            mp_state.get("current_part")
            or mp_state.get("active_part_number")
            or trace_part_drv.get("part_number")
            or 1
        )

    pred_parts = list(mp_state.get("predetermined_parts") or trace_bundle_drv.get("parts") or [])
    matching_pred: Dict[str, Any] = {}
    for pp in pred_parts:
        if int(pp.get("part_number") or 0) == part_num:
            matching_pred = dict(pp)
            break

    proj_hdr = dict((proj_row or {}).get("part_header") or {}) if proj_row else {}
    trace_matches_part = bool(trace_part_drv) and int(trace_part_drv.get("part_number") or 0) in (0, part_num)

    def _pick_int(key: str, *alt_vals: Any) -> int:
        v = int(hdr.get(key) or 0)
        if v > 0:
            return v
        for cand in alt_vals:
            try:
                iv = int(cand or 0)
                if iv > 0:
                    return iv
            except Exception:
                pass
        return 0

    def _pick_float(key: str, *alt_vals: Any) -> float:
        v = float(hdr.get(key) or 0.0)
        if v > 0:
            return round(v, 2)
        for cand in alt_vals:
            try:
                fv = float(cand or 0.0)
                if fv > 0:
                    return round(fv, 2)
            except Exception:
                pass
        return 0.0

    def _pick_str(key: str, *alt_vals: Any) -> str:
        v = str(hdr.get(key) or "").strip()
        if v:
            return v
        for cand in alt_vals:
            sv = str(cand or "").strip()
            if sv:
                return sv
        return ""

    total_parts = _pick_int(
        "total_parts",
        (proj_row or {}).get("total_parts"),
        mp_state.get("total_parts"),
        trace_part_drv.get("total_parts") if trace_matches_part else 0,
        trace_bundle_drv.get("total_parts"),
        len(pred_parts),
        1,
    )
    files_in_part = _pick_int(
        "files_in_part",
        matching_pred.get("files_in_part"),
        (proj_row or {}).get("declared_files_in_part"),
        proj_hdr.get("files_in_part"),
        trace_part_drv.get("files_in_part") if trace_matches_part else 0,
    )
    total_project_files = _pick_int(
        "total_project_files",
        matching_pred.get("total_project_files"),
        (proj_row or {}).get("total_project_files"),
        proj_hdr.get("total_project_files"),
        (mp_state.get("bundle_totals") or {}).get("total_project_files"),
        trace_bundle_drv.get("total_project_files"),
        trace_part_drv.get("total_project_files") if trace_matches_part else 0,
    )
    part_size_kb = _pick_float(
        "part_size_kb",
        matching_pred.get("part_size_kb"),
        (proj_row or {}).get("declared_part_size_kb"),
        proj_hdr.get("part_size_kb"),
        trace_part_drv.get("part_size_kb") if trace_matches_part else 0.0,
    )
    part_size_bytes = _pick_int(
        "part_size_bytes",
        matching_pred.get("part_size_bytes"),
        (proj_row or {}).get("declared_part_size_bytes"),
        proj_hdr.get("part_size_bytes"),
        trace_part_drv.get("part_size_bytes") if trace_matches_part else 0,
        int(round(part_size_kb * 1024.0)) if part_size_kb > 0 else 0,
    )
    declared_lines = _pick_int(
        "declared_lines",
        matching_pred.get("declared_lines"),
        (proj_row or {}).get("declared_part_lines"),
        proj_hdr.get("declared_lines"),
        trace_part_drv.get("declared_lines") if trace_matches_part else 0,
    )
    declared_chars = _pick_int(
        "declared_chars",
        matching_pred.get("declared_chars"),
        (proj_row or {}).get("declared_part_chars"),
        proj_hdr.get("declared_chars"),
        trace_part_drv.get("declared_chars") if trace_matches_part else 0,
    )
    expected_markdown_lines = _pick_int(
        "expected_markdown_lines",
        matching_pred.get("expected_markdown_lines"),
        proj_hdr.get("expected_markdown_lines"),
        trace_part_drv.get("expected_markdown_lines") if trace_matches_part else 0,
    )
    metadata_source = _pick_str(
        "source",
        matching_pred.get("source"),
        proj_hdr.get("source"),
        trace_part_drv.get("source") if trace_matches_part else "",
    )
    bundle_name = _pick_str(
        "bundle_name",
        (proj_row or {}).get("bundle_name"),
        mp_state.get("base_prefix"),
        mp_state.get("bundle_name"),
        trace_bundle_drv.get("bundle_name"),
        trace_part_drv.get("bundle_name") if trace_matches_part else "",
    )
    file_name = _pick_str(
        "file_name",
        matching_pred.get("file_name"),
        (proj_row or {}).get("part_file_name"),
        mp_state.get("active_file_name") if part_num == int(mp_state.get("current_part") or part_num) else "",
        proj_hdr.get("file_name"),
        trace_part_drv.get("file_name") if trace_matches_part else "",
    )
    is_multipart = bool(
        hdr.get("is_multipart")
        or total_parts > 1
        or mp_state.get("is_multipart")
        or (total_project_files > files_in_part > 0)
    )
    file_part_tag = _pick_str(
        "file_part_tag",
        matching_pred.get("file_part_tag"),
        proj_hdr.get("file_part_tag"),
        f"part{part_num}" if (part_num > 0 and is_multipart) else "",
    )
    part_title_tag = _pick_str(
        "part_title_tag",
        matching_pred.get("part_title_tag"),
        proj_hdr.get("part_title_tag"),
        f"(Part {part_num} of {total_parts})" if (part_num > 0 and total_parts > 0) else "",
    )
    has_part_header = bool(
        hdr.get("has_part_header")
        or declared_lines > 0
        or declared_chars > 0
        or files_in_part > 0
        or part_size_kb > 0
    )
    if not total_project_files and files_in_part > 0 and not is_multipart:
        total_project_files = files_in_part

    hdr.update({
        "has_part_header": has_part_header,
        "is_multipart": is_multipart,
        "bundle_name": bundle_name,
        "file_name": file_name,
        "file_part_tag": file_part_tag,
        "part_title_tag": part_title_tag,
        "part_label": f"{part_num} of {total_parts}" if (part_num > 0 and total_parts > 0) else "",
        "part_number": max(1, part_num),
        "total_parts": max(1, total_parts),
        "files_in_part": files_in_part,
        "total_project_files": total_project_files,
        "part_size_kb": part_size_kb,
        "part_size_bytes": part_size_bytes,
        "declared_lines": declared_lines,
        "declared_chars": declared_chars,
        "expected_markdown_lines": expected_markdown_lines,
        "source": metadata_source or ("bundle_map" if expected_markdown_lines > 0 else ""),
    })

    # Build aggregate bundle-wide telemetry across all parts (Part 1 .. total_parts)
    clean_hdr_slug = re.sub(r"[^a-z0-9]+", "_", str(bundle_name or "").lower()).strip("_")
    mp_bname_slug = re.sub(r"[^a-z0-9]+", "_", str(mp_state.get("base_prefix") or mp_state.get("bundle_name") or "").lower()).strip("_")
    tr_bname_slug = re.sub(r"[^a-z0-9]+", "_", str(trace_bundle_drv.get("bundle_name") or trace_bundle_drv.get("name") or "").lower()).strip("_")

    mp_matches_bundle = bool(
        not clean_hdr_slug
        or not mp_bname_slug
        or clean_hdr_slug[:10] in mp_bname_slug
        or mp_bname_slug[:10] in clean_hdr_slug
    )
    tr_matches_bundle = bool(
        not clean_hdr_slug
        or not tr_bname_slug
        or clean_hdr_slug[:10] in tr_bname_slug
        or tr_bname_slug[:10] in clean_hdr_slug
    )

    proj_bid = str((proj_row or {}).get("bundle_id") or "").strip()
    mp_bid = str(mp_state.get("bundle_id") or "").strip() if mp_matches_bundle else ""
    tr_bid = str(trace_bundle_drv.get("bundle_id") or "").strip() if tr_matches_bundle else ""
    if tr_bid and clean_hdr_slug and clean_hdr_slug[:8] not in tr_bid.lower():
        tr_bid = ""
    bundle_id = proj_bid or mp_bid or tr_bid or (f"bundle_{clean_hdr_slug}" if (clean_hdr_slug and is_multipart) else "")
    db_bundle_rows: Dict[int, Dict[str, Any]] = {}
    if bundle_id:
        try:
            for brow in db.get_bundle_projects(bundle_id):
                pno = int(brow.get("part_number") or 0)
                if pno > 0:
                    db_bundle_rows[pno] = brow
        except Exception:
            pass

    pred_by_part: Dict[int, Dict[str, Any]] = {}
    for pp in pred_parts:
        pno = int(pp.get("part_number") or 0)
        if pno > 0:
            pred_by_part[pno] = dict(pp)

    all_part_nums = sorted(
        set(range(1, max(1, hdr["total_parts"]) + 1))
        | set(db_bundle_rows.keys())
        | set(pred_by_part.keys())
    )
    parts_overview: List[Dict[str, Any]] = []
    sum_decl_files = 0
    sum_decl_size_kb = 0.0
    sum_decl_size_bytes = 0
    sum_decl_lines = 0
    sum_decl_chars = 0
    sum_cap_files = 0
    sum_cap_size_kb = 0.0
    sum_cap_lines = 0
    sum_cap_chars = 0
    completed_parts_count = 0
    verified_headers_count = 0

    for pno in all_part_nums:
        pp = pred_by_part.get(pno, {})
        br = db_bundle_rows.get(pno, {})
        is_curr = (pno == hdr["part_number"])

        p_files = (
            hdr["files_in_part"]
            if (is_curr and hdr["files_in_part"] > 0)
            else int(pp.get("files_in_part") or br.get("declared_files_in_part") or 0)
        )
        p_size_kb = (
            hdr["part_size_kb"]
            if (is_curr and hdr["part_size_kb"] > 0)
            else round(float(pp.get("part_size_kb") or br.get("declared_part_size_kb") or 0.0), 2)
        )
        p_size_bytes = (
            hdr["part_size_bytes"]
            if (is_curr and hdr["part_size_bytes"] > 0)
            else int(pp.get("part_size_bytes") or br.get("declared_part_size_bytes") or round(p_size_kb * 1024.0))
        )
        p_lines = (
            hdr["declared_lines"]
            if (is_curr and hdr["declared_lines"] > 0)
            else int(pp.get("declared_lines") or br.get("declared_part_lines") or br.get("target_total_lines") or 0)
        )
        p_chars = (
            hdr["declared_chars"]
            if (is_curr and hdr["declared_chars"] > 0)
            else int(pp.get("declared_chars") or br.get("declared_part_chars") or 0)
        )
        p_status = str(br.get("status") or pp.get("status") or ("in_progress" if is_curr else "pending"))
        if is_curr and actual_part_lines > 0 and p_status == "pending":
            p_status = "in_progress"
        is_done = p_status == "completed" or bool(pp.get("already_completed"))
        if is_done:
            completed_parts_count += 1

        br_cap_ln = max(
            int(br.get("max_line") or 0),
            int(br.get("line_count") or 0),
            int(br.get("captured_lines") or 0),
            int(pp.get("captured_lines") or 0),
        )
        if is_curr:
            c_files = actual_part_files
            c_lines = actual_part_lines
            c_chars = actual_part_chars
            c_size_kb = actual_part_size_kb
        elif is_done:
            c_files = p_files
            c_lines = br_cap_ln or p_lines
            c_chars = p_chars
            c_size_kb = p_size_kb
        else:
            c_files = 0
            c_lines = br_cap_ln
            c_chars = int(round(p_chars * min(1.0, c_lines / p_lines))) if (p_lines > 0 and c_lines > 0) else 0
            c_size_kb = round(p_size_kb * min(1.0, c_lines / p_lines), 2) if (p_lines > 0 and c_lines > 0) else 0.0

        hdr_verified = bool(
            pp.get("header_verified")
            or (is_curr and has_part_header)
            or (p_lines > 0 and (p_files > 0 or p_chars > 0))
        )
        if hdr_verified:
            verified_headers_count += 1

        prog_pct = (
            100.0 if is_done
            else (round(min(100.0, (c_lines / p_lines) * 100.0), 1) if p_lines > 0 else 0.0)
        )

        sum_decl_files += p_files
        sum_decl_size_kb += p_size_kb
        sum_decl_size_bytes += p_size_bytes
        sum_decl_lines += p_lines
        sum_decl_chars += p_chars
        sum_cap_files += c_files
        sum_cap_size_kb += c_size_kb
        sum_cap_lines += c_lines
        sum_cap_chars += c_chars

        parts_overview.append({
            "part_number": pno,
            "total_parts": hdr["total_parts"],
            "file_name": str(pp.get("file_name") or br.get("part_file_name") or (file_name if is_curr else "")),
            "file_part_tag": str(pp.get("file_part_tag") or (f"part{pno}" if is_multipart else "")),
            "files_in_part": p_files,
            "files_captured": c_files,
            "part_size_kb": round(p_size_kb, 2),
            "size_kb_captured": round(c_size_kb, 2),
            "declared_lines": p_lines,
            "captured_lines": c_lines,
            "declared_chars": p_chars,
            "chars_captured": c_chars,
            "status": "completed" if is_done else p_status,
            "header_verified": hdr_verified,
            "progress_pct": prog_pct,
        })

    resolved_total_proj_files = max(total_project_files, sum_decl_files)
    if resolved_total_proj_files > 0:
        hdr["total_project_files"] = resolved_total_proj_files

    mp_bt = (mp_state.get("bundle_totals") or {}) if mp_matches_bundle else {}
    tr_bt = trace_bundle_drv if tr_matches_bundle else {}
    resolved_bundle_size_kb = round(
        max(
            sum_decl_size_kb,
            float(mp_bt.get("total_bundle_size_kb") or 0.0),
            float(tr_bt.get("total_bundle_size_kb") or 0.0),
        ),
        2,
    )
    resolved_bundle_size_bytes = max(
        sum_decl_size_bytes,
        int(mp_bt.get("total_bundle_size_bytes") or 0),
        int(tr_bt.get("total_bundle_size_bytes") or 0),
        int(round(resolved_bundle_size_kb * 1024.0)),
    )
    resolved_bundle_lines = max(
        sum_decl_lines,
        int(mp_bt.get("total_bundle_lines") or 0),
        int(tr_bt.get("total_bundle_lines") or 0),
    )
    resolved_bundle_chars = max(
        sum_decl_chars,
        int(mp_bt.get("total_bundle_chars") or 0),
        int(tr_bt.get("total_bundle_chars") or 0),
    )

    bundle_summary = {
        "is_multipart": is_multipart,
        "bundle_id": bundle_id,
        "name": bundle_name,
        "bundle_name": bundle_name,
        "part_number": hdr["part_number"],
        "total_parts": hdr["total_parts"],
        "completed_parts_count": completed_parts_count,
        "verified_headers_count": verified_headers_count,
        "all_parts_headers_read": bool(verified_headers_count >= hdr["total_parts"] and hdr["total_parts"] > 0),
        "total_project_files": resolved_total_proj_files,
        "sum_files_across_parts": sum_decl_files,
        "bundle_files_captured": sum_cap_files,
        "total_bundle_size_kb": resolved_bundle_size_kb,
        "total_bundle_size_bytes": resolved_bundle_size_bytes,
        "bundle_size_kb_captured": round(sum_cap_size_kb, 2),
        "total_bundle_lines": resolved_bundle_lines,
        "bundle_lines_captured": sum_cap_lines,
        "total_bundle_chars": resolved_bundle_chars,
        "bundle_chars_captured": sum_cap_chars,
        "overall_progress_pct": (
            round(min(100.0, (sum_cap_lines / resolved_bundle_lines) * 100.0), 1)
            if resolved_bundle_lines > 0
            else (round(min(100.0, (completed_parts_count / max(1, hdr["total_parts"])) * 100.0), 1) if is_multipart else 0.0)
        ),
        "parts_overview": parts_overview,
    }
    return hdr, bundle_summary


def seed_codescan_entries_from_dir_structure(
    dir_structure: Optional[Dict[str, Any]],
    existing_entries: Optional[List[Dict[str, Any]]] = None,
) -> List[Dict[str, Any]]:
    """
    Seeds or updates per-file sidebar nodes directly from Node 0c (`## Directory Structure`)
    so the UI can flip the part's chevron (`>` -> `v`) immediately upon directory tree OCR
    intake, displaying every file with its `[Lstart-Lend]` Start Line & End Line before
    Node 0d populates `# | Path | Start Line | End Line | Lines | Bytes` in the SAME file nodes.
    """
    ds = dict(dir_structure or {})
    file_ranges = [dict(f) for f in (ds.get("file_ranges") or []) if isinstance(f, dict)]
    existing_list = [dict(e) for e in (existing_entries or []) if isinstance(e, dict)]

    by_norm_path: Dict[str, Dict[str, Any]] = {}
    by_range: Dict[Tuple[int, int], Dict[str, Any]] = {}
    for ex in existing_list:
        np = str(ex.get("normalized_path") or normalize_vfs_path(str(ex.get("path") or ""))).strip().lower()
        if np and np not in by_norm_path:
            by_norm_path[np] = ex
        sl = int(ex.get("start_line") or 0)
        el = int(ex.get("end_line") or 0)
        if sl > 0 and el >= sl and (sl, el) not in by_range:
            by_range[(sl, el)] = ex

    seeded: List[Dict[str, Any]] = []
    used_ex_ids: set = set()
    for pos, df in enumerate(file_ranges, start=1):
        raw_p = str(df.get("path") or "")
        norm_p = str(df.get("normalized_path") or normalize_vfs_path(raw_p))
        norm_low = norm_p.strip().lower()
        short_nm = str(df.get("short_name") or Path(norm_p or raw_p.replace("\\", "/") or "unnamed").name)
        d_sl = int(df.get("start_line") or 0)
        d_el = int(df.get("end_line") or 0)

        ex_match = (by_norm_path.get(norm_low) if norm_low else None) or (
            by_range.get((d_sl, d_el)) if (d_sl > 0 and d_el >= d_sl) else None
        )
        if ex_match is not None:
            used_ex_ids.add(id(ex_match))
            merged = dict(ex_match)
            merged.setdefault("file_number", int(df.get("file_index") or pos))
            merged["path"] = merged.get("path") or raw_p
            merged["normalized_path"] = merged.get("normalized_path") or norm_p
            merged["short_name"] = merged.get("short_name") or short_nm
            if not int(merged.get("start_line") or 0) and d_sl > 0:
                merged["start_line"] = d_sl
            if not int(merged.get("end_line") or 0) and d_el > 0:
                merged["end_line"] = d_el
            merged["dir_structure_matched"] = True
            merged["dir_start_line"] = d_sl
            merged["dir_end_line"] = d_el
            merged["dir_range_aligned"] = bool(
                d_sl > 0 and d_el >= d_sl
                and int(merged.get("start_line") or 0) == d_sl
                and int(merged.get("end_line") or 0) == d_el
            )
            seeded.append(merged)
        else:
            ext = Path(short_nm).suffix.lower() if "." in short_nm else ""
            seeded.append({
                "file_number": int(df.get("file_index") or pos),
                "path": raw_p,
                "normalized_path": norm_p,
                "short_name": short_nm,
                "start_line": d_sl,
                "end_line": d_el,
                "lines": 0,
                "size": 0,
                "type": ext,
                "chars": 0,
                "verification_status": "pending",
                "p0_verification_status": "undetermined",
                "p0_match_pct": 0.0,
                "p0_mismatch_reasons": [],
                "index_populated": False,
                "scanned": False,
                "markers_paired": False,
                "start_marker_detected": False,
                "attribute_checks": {},
                "mismatch_reasons": [],
                "source": "directory_structure",
                "dir_structure_matched": True,
                "dir_start_line": d_sl,
                "dir_end_line": d_el,
                "dir_range_aligned": False,
            })

    # Keep any existing indexed entries not yet matched in dir_ranges
    for ex in existing_list:
        if id(ex) not in used_ex_ids:
            seeded.append(dict(ex))

    # Order deterministically by start_line so DirTree rows align with CODESCAN_INDEX row order
    seeded.sort(
        key=lambda e: (
            int(e.get("start_line") or 0) if int(e.get("start_line") or 0) > 0 else 999999,
            int(e.get("file_number") or 0) if int(e.get("file_number") or 0) > 0 else 999999,
            str(e.get("normalized_path") or e.get("path") or "").lower(),
        )
    )
    return seeded


def _build_frame_range_index(project_id: Optional[str] = None) -> List[Tuple[int, int, str]]:
    """
    Single-pass O(F) frame interval index builder: fetches captured_frames + db.get_frames(project_id) ONCE
    so _collect_frames_for_line_range never queries SQLite inside a per-file loop.
    """
    ranges: List[Tuple[int, int, str]] = []
    seen_fids = set()
    all_frames = list(state.captured_frames.values())
    if project_id:
        try:
            all_frames.extend(db.get_frames(project_id))
        except Exception:
            pass
    for f in all_frames:
        fid = str(f.get("frame_id") or "")
        if not fid or fid in seen_fids:
            continue
        tl = int(f.get("top_line") or 0)
        bl = int(f.get("bottom_line") or 0)
        if tl > 0 and bl >= tl:
            seen_fids.add(fid)
            ranges.append((tl, bl, fid))
    return ranges


def _collect_frames_for_line_range(
    start_ln: int,
    end_ln: int,
    project_id: Optional[str] = None,
    preloaded_frame_ranges: Optional[List[Tuple[int, int, str]]] = None
) -> List[str]:
    """
    Returns ordered list of unique frame_ids covering markdown lines [start_ln, end_ln].
    """
    seen = set()
    frame_ids: List[str] = []

    if preloaded_frame_ranges is None:
        for ln in range(max(1, start_ln), max(start_ln, end_ln) + 1):
            entry = state.document_lines.get(ln)
            fid = ""
            if isinstance(entry, dict):
                fid = str(entry.get("frame_id") or "")
            elif hasattr(entry, "meta"):
                fid = str(entry.meta.get("frame_id") or "")
            if fid and fid != "manual" and fid not in seen:
                seen.add(fid)
                frame_ids.append(fid)

    # Also check frame top_line..bottom_line ranges using preloaded Pass-1 index when provided
    frame_ranges = (
        preloaded_frame_ranges
        if preloaded_frame_ranges is not None
        else _build_frame_range_index(project_id)
    )
    for item in frame_ranges:
        if isinstance(item, dict):
            fid = str(item.get("frame_id") or "")
            tl = int(item.get("top_line") or 0)
            bl = int(item.get("bottom_line") or 0)
        elif isinstance(item, (tuple, list)) and len(item) >= 3:
            tl, bl, fid = int(item[0] or 0), int(item[1] or 0), str(item[2] or "")
        else:
            continue
        if fid and tl > 0 and bl >= tl and tl <= end_ln and bl >= start_ln and fid not in seen:
            seen.add(fid)
            frame_ids.append(fid)

    return frame_ids


_RECOVERED_START_TAG_CACHE: Dict[Tuple[int, str], str] = {}


def _recover_wrapped_start_tag_from_frames(
    md_ln: int,
    raw_line: str,
    fallback_path: str = "",
    frame_id: str = "",
) -> Tuple[Optional[str], Optional[str]]:
    """
    When a CODESCAN_FILE_START tag at md_ln was wrapped across the bottom of a frame
    (missing size/lines/chars on subrow 0 while subrow 1 sits at yc + pitch_y),
    locates the frame PNG covering md_ln, extracts subrow 1 at yc + pitch_y, and
    reconstructs the complete canonical CODESCAN_FILE_START tag.
    """
    cache_key = (md_ln, fallback_path or "")
    if cache_key in _RECOVERED_START_TAG_CACHE:
        return _RECOVERED_START_TAG_CACHE[cache_key], frame_id or None

    img_path = find_frame_for_line(md_ln, frame_id=frame_id)
    if not img_path or not img_path.exists():
        repo_root = Path(__file__).resolve().parents[2]
        frames_dirs = [
            getattr(state, "FRAMES_DIR", repo_root / "server" / "storage" / "frames"),
            repo_root / "server" / "storage" / "frames",
            repo_root / "storage" / "frames",
        ]
        for fdir in frames_dirs:
            if not fdir or not fdir.exists():
                continue
            candidates = list(fdir.glob(f"frame_*_{md_ln:05d}_*.png")) + list(fdir.glob(f"frame_*_{md_ln}_*.png"))
            if candidates:
                img_path = sorted(candidates)[-1]
                break

    if not img_path or not img_path.exists():
        return None, None

    try:
        import cv2
        from ocr_engine import get_rapid_ocr, _recognize_row_slice_cached, worker_scan_image, join_wrapped_row_slices

        scan_res = worker_scan_image(str(img_path))
        lines_list = scan_res.get("lines") or []
        target_item = next((it for it in lines_list if int(it.get("line_number") or 0) == md_ln), None)
        if target_item is None and lines_list:
            target_item = lines_list[-1]

        combined_txt = str((target_item or {}).get("text") or raw_line)
        if "chars=" not in combined_txt.lower() and target_item is not None:
            yc = float(target_item.get("y_center") or 0.0)
            py = float(scan_res.get("pitch_y") or 27.0)
            img = cv2.imread(str(img_path))
            if img is not None and yc > 0:
                h, w = img.shape[:2]
                scale_x = float(w) / 960.0
                next_y = yc + py
                sy1 = max(0, int(round(next_y - 0.42 * py)))
                sy2 = min(h, int(round(next_y + 0.42 * py)))
                if sy2 > sy1 + 4:
                    from ocr_engine import compute_editor_code_x_end
                    ocr = get_rapid_ocr()
                    rx1_sub = int(round(105 * scale_x))
                    rx2_sub = compute_editor_code_x_end(w, rx1_sub, (h / 1080.0) if h < 720 else 1.0)
                    sub_txt, _ = _recognize_row_slice_cached(ocr, img[sy1:sy2, rx1_sub:rx2_sub])
                    if sub_txt:
                        cleaned_sub = re.sub(r"^(?:Offline|Saving|Saved)\s+", "", sub_txt.strip(), flags=re.IGNORECASE)
                        combined_txt = join_wrapped_row_slices([raw_line.rstrip(" ->"), cleaned_sub])

        parsed = parse_codescan_start_attributes(combined_txt, fallback_path=fallback_path)
        best_path = fallback_path if (fallback_path and len(fallback_path) >= len(parsed["path"])) else parsed["path"]
        if best_path and (parsed["expected_size"] > 0 or parsed["expected_lines"] > 0 or parsed["expected_chars"] > 0):
            ext = parsed["ext"] or Path(best_path.replace("\\", "/")).suffix.lower()
            if ext and not ext.startswith("."):
                ext = "." + ext
            reconstructed = (
                f'<!-- CODESCAN_FILE_START path="{best_path}" type="{ext}" '
                f'size="{parsed["expected_size"]}" lines="{parsed["expected_lines"]}" chars="{parsed["expected_chars"]}" -->'
            )
            if len(_RECOVERED_START_TAG_CACHE) >= 512:
                _RECOVERED_START_TAG_CACHE.clear()
            _RECOVERED_START_TAG_CACHE[cache_key] = reconstructed
            return reconstructed, img_path.stem
    except Exception:
        pass

    return None, (img_path.stem if img_path else None)


def _self_heal_tag_line_from_png(
    md_ln: int,
    raw_line: str,
    canonical_tag: str,
    project_id: Optional[str] = None,
    defer_db_commit: bool = False,
    fallback_path: str = "",
) -> Tuple[str, bool, Optional[str]]:
    """
    If a CODESCAN_FILE_START or CODESCAN_FILE_END tag at md_ln is corrupted in OCR,
    locates the source frame_id & PNG on disk, re-crops the exact Y-band (including wrapped
    subrow 1 at yc + pitch_y when a CODESCAN_FILE_START wraps at the bottom of a frame),
    re-verifies the tag, and patches state.document_lines[md_ln].
    """
    entry = state.document_lines.get(md_ln)
    fid = ""
    if isinstance(entry, dict):
        fid = str(entry.get("frame_id") or "")
    elif hasattr(entry, "meta"):
        fid = str(entry.meta.get("frame_id") or "")

    img_path = find_frame_for_line(md_ln, frame_id=fid)
    re_verified_txt = canonical_tag

    if "CODESCAN_FILE_START" in canonical_tag and (
        'size="0"' in canonical_tag or 'lines="0"' in canonical_tag or 'chars="0"' in canonical_tag
    ):
        recovered_tag, rec_fid = _recover_wrapped_start_tag_from_frames(
            md_ln=md_ln,
            raw_line=raw_line,
            fallback_path=fallback_path,
            frame_id=fid,
        )
        if recovered_tag:
            re_verified_txt = recovered_tag
            if rec_fid and not fid:
                fid = rec_fid

    if img_path and img_path.exists() and (
        "CODESCAN_FILE_END" in canonical_tag
        or ('size="0"' in re_verified_txt and 'lines="0"' in re_verified_txt)
    ):
        finfo = state.captured_frames.get(fid) or {}
        line_item = {
            "line_number": md_ln,
            "gutter_number": md_ln,
            "text": raw_line,
            "bbox": (finfo.get("bounding_boxes", {}).get("line_boxes", {}) or {}).get(md_ln),
            "gutter_bbox": (finfo.get("bounding_boxes", {}).get("gutter_boxes", {}) or {}).get(md_ln),
        }
        try:
            cropped_txt, blank_locked, _ = _re_ocr_strip_with_upscale(
                image_path=img_path,
                line_item=line_item,
                ln=md_ln,
                ref_txt=re_verified_txt,
            )
            if not blank_locked and cropped_txt:
                norm_cropped = _normalize_codescan_tags(cropped_txt.strip())
                if "CODESCAN_FILE_" in norm_cropped and norm_cropped.startswith("<!--") and norm_cropped.endswith("-->"):
                    if "CODESCAN_FILE_END" in norm_cropped or "chars=" in norm_cropped:
                        re_verified_txt = norm_cropped
        except Exception:
            pass

    # Repair in state.document_lines and SQLite DB
    if hasattr(state, "document_lines"):
        existing_ml = state.document_lines.get(md_ln)
        meta = (
            getattr(existing_ml, "meta", {}).copy()
            if (existing_ml and hasattr(existing_ml, "meta"))
            else (dict(existing_ml) if isinstance(existing_ml, dict) else {})
        )
        meta.update({
            "line_number": md_ln,
            "gutter_number": md_ln,
            "status": "verified",
            "tag_repaired": True,
            "frame_id": fid or (img_path.stem if img_path else ""),
            "updated_at": datetime.now().isoformat(),
        })
        state.document_lines[md_ln] = state.MasterLine(re_verified_txt, **meta)

    if project_id and not defer_db_commit:
        try:
            db.save_document_line(
                project_id=project_id,
                line_number=md_ln,
                text=re_verified_txt,
                confidence=1.0,
                frame_id=fid or (img_path.stem if img_path else ""),
                verified=True,
            )
        except Exception:
            pass

    return re_verified_txt, True, (fid or (img_path.stem if img_path else None))


def verify_codescan_file_markers_and_metrics(
    md_lines: List[str],
    project_id: Optional[str] = None,
    self_heal: bool = False,
    recover_wrapped_from_png: bool = True,
    preloaded_frame_ranges: Optional[List[Tuple[int, int, str]]] = None,
    preemptive_codescan_index: Optional[List[Dict[str, Any]]] = None,
    is_part_complete: bool = False,
    part_segments: Optional[List[Dict[str, Any]]] = None,
    fallback_stitch_from_map_bounds: bool = False,
) -> Dict[str, Any]:
    """
    Tracks all <!-- CODESCAN_INDEX_START/END --> and <!-- CODESCAN_FILE_START/END --> markers across md_lines,
    optionally self-heals OCR-corrupted tags/fences, and verifies distinctly for each file block whether:
      1. startLine & endLine match the CODESCAN_INDEX and CODESCAN_FILE_START attributes
      2. size  (expected_size vs actual UTF-8 byte size) matches
      3. lines (expected_lines vs actual line count) matches
      4. chars (expected_chars vs actual character count) matches
      5. start & end markers are properly paired.
    """
    # Load authoritative code_scan_index hydrated exclusively from consolidated `_map.md`
    # (via preemptive param, SQLite part project(s), or matching multipart_bundle_state).
    saved_idx_entries: List[Dict[str, Any]] = []
    proj_rec_for_idx: Optional[Dict[str, Any]] = None
    if preemptive_codescan_index is not None:
        saved_idx_entries = list(preemptive_codescan_index)
    elif part_segments and len(part_segments) > 1:
        # Stitched multi-part bundle: load hydrated `_map.md` codescan_index from every part project
        seen_seg_pids = set()
        for seg in part_segments:
            seg_pid = str((seg or {}).get("project_id") or "")
            if not seg_pid or seg_pid in seen_seg_pids:
                continue
            seen_seg_pids.add(seg_pid)
            try:
                seg_rec = db.get_project(seg_pid)
                if seg_rec and isinstance(seg_rec.get("codescan_index"), list):
                    saved_idx_entries.extend(list(seg_rec["codescan_index"]))
            except Exception:
                pass
    elif project_id:
        try:
            proj_rec_for_idx = db.get_project(project_id)
            if proj_rec_for_idx and isinstance(proj_rec_for_idx.get("codescan_index"), list):
                saved_idx_entries = list(proj_rec_for_idx["codescan_index"])
        except Exception:
            pass
    if not saved_idx_entries and project_id and proj_rec_for_idx:
        try:
            mp_state = getattr(state, "multipart_bundle_state", {}) or {}
            proj_bid = str(proj_rec_for_idx.get("bundle_id") or "")
            mp_bid = str(mp_state.get("bundle_id") or "")
            cur_pn = int(proj_rec_for_idx.get("part_number") or 0)
            if cur_pn > 0 and (not proj_bid or not mp_bid or proj_bid == mp_bid):
                for pp in (mp_state.get("predetermined_parts") or []):
                    if int(pp.get("part_number") or 0) == cur_pn and isinstance(pp.get("codescan_index"), list):
                        saved_idx_entries = list(pp["codescan_index"])
                        break
        except Exception:
            pass
    merged_index_entries = merge_codescan_index_entries(saved_idx_entries, [])
    idx_by_num = {int(e.get("file_number") or 0): e for e in merged_index_entries if int(e.get("file_number") or 0) > 0}
    idx_by_norm_path = {
        str(e.get("normalized_path") or "").strip().lower(): e
        for e in merged_index_entries
        if str(e.get("normalized_path") or "").strip()
    }
    idx_by_start_ln = {int(e.get("start_line") or 0): e for e in merged_index_entries if int(e.get("start_line") or 0) > 0}

    vfs_files: List[Dict[str, Any]] = []
    repaired_tags: List[Dict[str, Any]] = []
    line_count_mismatches: List[Dict[str, Any]] = []
    size_mismatches: List[Dict[str, Any]] = []
    chars_mismatches: List[Dict[str, Any]] = []
    metric_mismatches: List[Dict[str, Any]] = []

    start_markers: List[Dict[str, Any]] = []
    end_markers: List[Dict[str, Any]] = []
    unclosed_start_markers: List[Dict[str, Any]] = []
    orphan_end_markers: List[Dict[str, Any]] = []

    total_md_lines = len(md_lines)
    idx = 0
    pending_header_path: str = ""
    pending_header_index: Optional[int] = None
    pending_header_ln: int = 0

    while idx < total_md_lines:
        ln = idx + 1
        raw_line = md_lines[idx]
        stripped = raw_line.strip()
        if not stripped:
            idx += 1
            continue

        # 1. Check for ### <index>. `<filepath>` heading
        m_hdr = HEADER_FILE_RE.match(stripped) if stripped[0] == "#" else None
        if m_hdr:
            raw_idx_str = m_hdr.group(1).translate(_OCR_DIGIT_FIX_TABLE)
            pending_header_index = int(_RE_NON_DIGITS.sub("", raw_idx_str) or "0") or None
            pending_header_path = m_hdr.group(2).strip()
            pending_header_ln = ln
            idx += 1
            continue

        is_potential_tag = (stripped[0] == "<" or "codescan" in stripped.lower())

        # Check for orphan <!-- CODESCAN_FILE_END --> outside a file block
        if is_potential_tag and CODESCAN_END_RESILIENT_RE.match(stripped):
            canonical_end = "<!-- CODESCAN_FILE_END -->"
            if stripped != canonical_end and self_heal:
                rep_end, _, end_fid = _self_heal_tag_line_from_png(
                    ln, raw_line, canonical_end, project_id, True
                )
                md_lines[idx] = rep_end
                repaired_tags.append({
                    "line_number": ln,
                    "tag_type": "CODESCAN_FILE_END",
                    "original_text": stripped,
                    "repaired_text": rep_end,
                    "frame_id": end_fid or "",
                })
            orphan_info = {
                "line_number": ln,
                "raw_text": stripped,
                "paired_start_line": None,
                "is_orphan": True,
            }
            end_markers.append(orphan_info)
            orphan_end_markers.append(orphan_info)
            idx += 1
            continue

        # 2. Check for <!-- CODESCAN_FILE_START ... --> (including OCR-corrupted variants)
        m_start = CODESCAN_START_RESILIENT_RE.match(stripped) if is_potential_tag else None
        if m_start:
            tag_start_ln = ln
            parsed_attrs = parse_codescan_start_attributes(stripped, fallback_path=pending_header_path)

            # Handle unmerged multi-row wrapped CODESCAN_FILE_START in raw line arrays (2-4 visual rows,
            # e.g. Row 1: `<!-- CODESCAN_FILE_START`, Row 2: `path="..."`, Row 3: `type=".json" size="..." endLine="..." -->`)
            consumed_wrap_rows = 0
            while (
                consumed_wrap_rows < 3
                and (not parsed_attrs["has_all_attributes"] or not stripped.endswith("-->"))
                and (idx + 1 + consumed_wrap_rows) < total_md_lines
            ):
                next_cand = str(md_lines[idx + 1 + consumed_wrap_rows] or "").strip()
                if (
                    next_cand
                    and not CODE_FENCE_OPEN_RE.match(next_cand)
                    and not CODE_FENCE_OPEN_RESILIENT_RE.match(next_cand)
                    and (ATTR_PAIR_RE.search(next_cand) or next_cand.endswith("-->"))
                ):
                    stitched_cand = f"{stripped} {next_cand}".strip()
                    stitched_attrs = parse_codescan_start_attributes(stitched_cand, fallback_path=pending_header_path)
                    if (
                        len(stitched_attrs["raw_attributes"]) > len(parsed_attrs["raw_attributes"])
                        or (not stripped.endswith("-->") and next_cand.endswith("-->"))
                    ):
                        parsed_attrs = stitched_attrs
                        stripped = stitched_cand
                        raw_line = stitched_cand
                        consumed_wrap_rows += 1
                        if stripped.endswith("-->") and parsed_attrs["has_all_attributes"]:
                            break
                        continue
                break

            if not parsed_attrs["has_all_attributes"] and recover_wrapped_from_png:
                rec_tag, _ = _recover_wrapped_start_tag_from_frames(
                    md_ln=tag_start_ln,
                    raw_line=raw_line,
                    fallback_path=pending_header_path,
                )
                if rec_tag:
                    parsed_attrs = parse_codescan_start_attributes(rec_tag, fallback_path=pending_header_path)

            # Hydrate any missing attributes from capture-time codescan_start_traces driver if already detected
            if not parsed_attrs["has_all_attributes"]:
                diag_traces = (getattr(state, "project_diagnostics_trace", {}) or {}).get("codescan_start_traces") or []
                for tr_item in reversed(diag_traces):
                    tr_ln = int(tr_item.get("md_line") or 0)
                    tr_path = str(tr_item.get("path") or "")
                    if tr_ln == tag_start_ln or (parsed_attrs["path"] and tr_path and normalize_vfs_path(tr_path) == parsed_attrs["normalized_path"]):
                        if tr_item.get("canonical_tag"):
                            cand_tr = parse_codescan_start_attributes(str(tr_item["canonical_tag"]), fallback_path=pending_header_path)
                            if len(cand_tr["raw_attributes"]) > len(parsed_attrs["raw_attributes"]):
                                parsed_attrs = cand_tr
                                break

            if consumed_wrap_rows > 0:
                idx += consumed_wrap_rows

            canonical_start = parsed_attrs["canonical_tag"]
            tag_was_repaired = False

            is_clean_start_tag = (
                stripped.startswith("<!-- CODESCAN_FILE_START ")
                and stripped.endswith("-->")
                and bool(parsed_attrs["path"])
                and parsed_attrs["has_all_attributes"]
                and stripped == _normalize_codescan_tags(stripped)
            )
            if not is_clean_start_tag and self_heal:
                repaired_str, did_repair, src_fid = _self_heal_tag_line_from_png(
                    tag_start_ln,
                    raw_line,
                    canonical_start,
                    project_id,
                    True,
                    fallback_path=pending_header_path,
                )
                md_lines[tag_start_ln - 1] = repaired_str
                parsed_attrs = parse_codescan_start_attributes(repaired_str, fallback_path=pending_header_path)
                canonical_start = parsed_attrs["canonical_tag"]
                tag_was_repaired = did_repair
                repaired_tags.append({
                    "line_number": tag_start_ln,
                    "tag_type": "CODESCAN_FILE_START",
                    "original_text": stripped,
                    "repaired_text": repaired_str,
                    "frame_id": src_fid or "",
                })

            # Advance to opening code fence ```<lang> (including OCR-corrupted dark-mode fences like '   json',
            # "'json", "'''", or blank-OCR'd bare ``` when exact startLine/endLine/lines math proves row +1 is a fence!)
            idx += 1
            fence_open_ln = tag_start_ln
            fence_was_repaired = False
            open_fence_len = 3
            is_embedded_markdown = str(parsed_attrs.get("ext") or "").lower() in (".md", ".markdown", ".mdx")
            _exp_lines_for_fence = int(parsed_attrs.get("expected_lines") or 0)
            _exp_end_for_fence = int(parsed_attrs.get("expected_end_line") or 0)
            _exp_start_for_fence = int(parsed_attrs.get("expected_start_line") or 0)
            _exact_fenced_span = bool(
                _exp_lines_for_fence > 0
                and _exp_end_for_fence > 0
                and (_exp_end_for_fence - (_exp_start_for_fence or tag_start_ln)) == (_exp_lines_for_fence + 3)
            )
            if idx < total_md_lines:
                fence_cand = md_lines[idx].strip()
                m_fence_std = CODE_FENCE_OPEN_RE.match(fence_cand)
                m_fence_res = CODE_FENCE_OPEN_RESILIENT_RE.match(fence_cand) if not m_fence_std else None
                is_dim_blank_open_fence = bool(
                    not m_fence_std
                    and not m_fence_res
                    and _exact_fenced_span
                    and (not fence_cand or re.fullmatch(r"[`'‘’\u2032~.,\-]{1,4}", fence_cand))
                )
                if m_fence_std:
                    fence_open_ln = idx + 1
                    m_bt_cnt = re.match(r"^(`{3,})", fence_cand)
                    open_fence_len = len(m_bt_cnt.group(1)) if m_bt_cnt else 3
                    idx += 1
                elif m_fence_res or is_dim_blank_open_fence:
                    fence_open_ln = idx + 1
                    m_bt_res = re.match(r"^(`{3,})", fence_cand)
                    if m_bt_res:
                        open_fence_len = len(m_bt_res.group(1))
                    lang_tok = (
                        ((m_fence_res.group(1) or m_fence_res.group(2) or "").lower())
                        if m_fence_res
                        else (parsed_attrs.get("ext") or "").lstrip(".").lower()
                    )
                    canonical_fence = f"{'`' * open_fence_len}{lang_tok}"
                    if self_heal and fence_cand != canonical_fence:
                        md_lines[idx] = canonical_fence
                        fence_was_repaired = True
                        if hasattr(state, "document_lines") and fence_open_ln in state.document_lines:
                            ex_f = state.document_lines.get(fence_open_ln)
                            f_meta = getattr(ex_f, "meta", {}).copy() if hasattr(ex_f, "meta") else (dict(ex_f) if isinstance(ex_f, dict) else {})
                            f_meta["tag_repaired"] = True
                            state.document_lines[fence_open_ln] = state.MasterLine(canonical_fence, **f_meta)
                        repaired_tags.append({
                            "line_number": fence_open_ln,
                            "tag_type": "CODE_FENCE_OPEN",
                            "original_text": fence_cand,
                            "repaired_text": canonical_fence,
                            "frame_id": "",
                        })
                    idx += 1

            def _has_later_codescan_end_before_next_start(from_idx: int) -> bool:
                """Looks ahead inside the current block to confirm whether an explicit
                `<!-- CODESCAN_FILE_END -->` appears before any subsequent `CODESCAN_FILE_START`.
                Prevents inner markdown headings (`### 1. Step`) or nested code fences (` ``` `)
                inside embedded `.md` files from prematurely truncating the file."""
                for la_i in range(from_idx, total_md_lines):
                    la_s = md_lines[la_i].strip()
                    if not la_s:
                        continue
                    if "codescan" in la_s.lower() or la_s.startswith("<"):
                        if CODESCAN_END_RESILIENT_RE.match(la_s):
                            return True
                        if CODESCAN_START_RESILIENT_RE.match(la_s):
                            return False
                return False

            def _next_nonempty_is_codescan_start(from_idx: int) -> bool:
                for la_i in range(from_idx, min(total_md_lines, from_idx + 4)):
                    la_s = md_lines[la_i].strip()
                    if not la_s:
                        continue
                    return bool(CODESCAN_START_RESILIENT_RE.match(la_s))
                return False

            # Pre-resolve `_map.md` codescan_index entry for this file so missing/OCR-corrupted
            # `CODESCAN_FILE_END` tags can be bounded deterministically without swallowing the next file.
            pre_part_offset = 0
            if part_segments:
                for seg in part_segments:
                    b_s = int((seg or {}).get("bundle_start_line") or 0)
                    b_e = int((seg or {}).get("bundle_end_line") or 0)
                    if b_s > 0 and b_s <= tag_start_ln <= (b_e or total_md_lines):
                        pre_part_offset = max(0, b_s - 1)
                        break
            pre_local_start = max(1, tag_start_ln - pre_part_offset)
            pre_norm_p = str(parsed_attrs.get("normalized_path") or "").strip()
            pre_idx_entry = (
                idx_by_norm_path.get(pre_norm_p.lower())
                or next(
                    (
                        e for e in merged_index_entries
                        if pre_norm_p and paths_match_with_ocr_tolerance(pre_norm_p, str(e.get("normalized_path") or e.get("path") or ""))
                    ),
                    None,
                )
                or (idx_by_num.get(pending_header_index) if (pending_header_index and not (part_segments and len(part_segments) > 1)) else None)
                or idx_by_start_ln.get(pre_local_start)
                or idx_by_start_ln.get(pre_local_start - 1)
                or idx_by_start_ln.get(pre_local_start + 1)
            )
            map_bound_end_global = 0
            map_bound_exp_lines = int(parsed_attrs.get("expected_lines") or (pre_idx_entry.get("lines") if pre_idx_entry else 0) or 0)
            _pre_exp_end_local = int(parsed_attrs.get("expected_end_line") or (pre_idx_entry.get("end_line") if pre_idx_entry else 0) or 0)
            if _pre_exp_end_local > pre_local_start:
                map_bound_end_global = pre_part_offset + _pre_exp_end_local

            # Collect code lines until closing ``` or CODESCAN_FILE_END or next file block
            code_lines: List[str] = []
            fence_close_ln: Optional[int] = None
            tag_end_ln: Optional[int] = None
            has_explicit_end_marker = False
            end_marker_raw_text = ""
            end_tag_repaired = False
            bounded_by_map_end = False

            while idx < total_md_lines:
                cur_ln = idx + 1
                cur_raw = md_lines[idx]
                cur_strip = cur_raw.strip()

                # `_map.md` endLine boundary guard: if OCR garbled `<!-- CODESCAN_FILE_END -->` on
                # `map_bound_end_global` (and no clean end tag matched), stop cleanly at `map_bound_end_global`
                # once `expected_lines` are already collected so this file NEVER swallows the next file!
                if (
                    map_bound_end_global > 0
                    and cur_ln == map_bound_end_global
                    and not (cur_strip and (cur_strip[0] == "<" or "codescan" in cur_strip.lower()) and CODESCAN_END_RESILIENT_RE.match(cur_strip))
                    and map_bound_exp_lines > 0
                    and len(code_lines) >= map_bound_exp_lines
                ):
                    if code_lines and (
                        CODE_FENCE_CLOSE_RE.match(code_lines[-1].strip())
                        or CODE_FENCE_CLOSE_RESILIENT_RE.match(code_lines[-1].strip())
                        or (len(code_lines) == map_bound_exp_lines + 1 and not code_lines[-1].strip())
                    ):
                        code_lines.pop()
                        fence_close_ln = cur_ln - 1
                    tag_end_ln = cur_ln
                    has_explicit_end_marker = True
                    bounded_by_map_end = True
                    end_marker_raw_text = cur_strip or "<!-- CODESCAN_FILE_END -->"
                    idx += 1
                    break

                if cur_strip:
                    first_ch = cur_strip[0]
                    cur_is_tag = (first_ch == "<" or "codescan" in cur_strip.lower())

                    # Check if we hit CODESCAN_FILE_END directly
                    if cur_is_tag and CODESCAN_END_RESILIENT_RE.match(cur_strip):
                        tag_end_ln = cur_ln
                        has_explicit_end_marker = True
                        end_marker_raw_text = cur_strip
                        canonical_end = "<!-- CODESCAN_FILE_END -->"
                        if cur_strip != canonical_end and self_heal:
                            rep_end, did_rep_end, end_fid = _self_heal_tag_line_from_png(
                                cur_ln,
                                cur_raw,
                                canonical_end,
                                project_id,
                                True,
                            )
                            md_lines[idx] = rep_end
                            end_tag_repaired = did_rep_end
                            repaired_tags.append({
                                "line_number": cur_ln,
                                "tag_type": "CODESCAN_FILE_END",
                                "original_text": cur_strip,
                                "repaired_text": rep_end,
                                "frame_id": end_fid or "",
                            })
                        idx += 1
                        break

                    # Check if we hit next file header, next CODESCAN_FILE_START, or a new multi-part bundle boundary header.
                    # For embedded `.md` files (which routinely contain numbered headings like `## 1. Role` or
                    # `### 1. Instructions`), ONLY treat a heading as the next Analyzer file header when it is
                    # followed by `<!-- CODESCAN_FILE_START` (or when no later `CODESCAN_FILE_END` exists).
                    is_next_header_boundary = bool(
                        first_ch == "#"
                        and HEADER_FILE_RE.match(cur_strip)
                        and (
                            not is_embedded_markdown
                            or _next_nonempty_is_codescan_start(idx + 1)
                            or not _has_later_codescan_end_before_next_start(idx + 1)
                        )
                    )
                    if (
                        is_next_header_boundary
                        or (cur_is_tag and CODESCAN_START_RESILIENT_RE.match(cur_strip))
                        or (
                            first_ch == "#"
                            and _RE_PART_TITLE_HDR.match(cur_strip)
                            and "(Part " in cur_strip
                            and (not is_embedded_markdown or not _has_later_codescan_end_before_next_start(idx + 1))
                        )
                        or (
                            first_ch == ">"
                            and _RE_GENERATED_BY.search(cur_strip)
                            and (not is_embedded_markdown or not _has_later_codescan_end_before_next_start(idx + 1))
                        )
                    ):
                        tag_end_ln = cur_ln - 1
                        has_explicit_end_marker = False
                        break

                    # Check if we hit closing code fence ``` (or OCR-corrupted dark-mode closing fence `'''` / `~~~` / ` `` `)
                    is_close_fence_std = bool(first_ch == "`" and CODE_FENCE_CLOSE_RE.match(cur_strip))
                    is_close_fence_res = bool(not is_close_fence_std and CODE_FENCE_CLOSE_RESILIENT_RE.match(cur_strip))
                    if is_close_fence_std or is_close_fence_res:
                        cur_bt_len = len(cur_strip) if (is_close_fence_std and set(cur_strip) == {"`"}) else 3
                        next_strip = md_lines[idx + 1].strip() if (idx + 1) < total_md_lines else ""
                        next_is_end_tag = bool(CODESCAN_END_RESILIENT_RE.match(next_strip))
                        # For embedded `.md` files (or 4+-backtick outer fences): a nested inner fence
                        # (` ``` ` inside ````md ... ```` OR before a later `<!-- CODESCAN_FILE_END -->`)
                        # MUST remain part of the reproduced `.md` content, NOT close the file early!
                        fence_len_ok = bool(not is_close_fence_std or cur_bt_len >= open_fence_len or next_is_end_tag)
                        has_later_end = bool(
                            not next_is_end_tag
                            and (is_embedded_markdown or open_fence_len >= 4)
                            and _has_later_codescan_end_before_next_start(idx + 1)
                        )
                        if fence_len_ok and not has_later_end and (
                            next_is_end_tag
                            or (
                                is_close_fence_std
                                and (
                                    not next_strip
                                    or next_strip == "---"
                                    or HEADER_FILE_RE.match(next_strip)
                                    or CODESCAN_START_RESILIENT_RE.match(next_strip)
                                )
                            )
                        ):
                            fence_close_ln = cur_ln
                            if is_close_fence_res and self_heal:
                                md_lines[idx] = "`" * open_fence_len
                                fence_was_repaired = True
                                repaired_tags.append({
                                    "line_number": cur_ln,
                                    "tag_type": "CODE_FENCE_CLOSE",
                                    "original_text": cur_strip,
                                    "repaired_text": "`" * open_fence_len,
                                    "frame_id": "",
                                })
                            idx += 1
                            if idx < total_md_lines and CODESCAN_END_RESILIENT_RE.match(md_lines[idx].strip()):
                                tag_end_ln = idx + 1
                                has_explicit_end_marker = True
                                end_raw = md_lines[idx]
                                end_strip = end_raw.strip()
                                end_marker_raw_text = end_strip
                                canonical_end = "<!-- CODESCAN_FILE_END -->"
                                if end_strip != canonical_end and self_heal:
                                    rep_end, did_rep_end, end_fid = _self_heal_tag_line_from_png(
                                        tag_end_ln,
                                        end_raw,
                                        canonical_end,
                                        project_id,
                                        True,
                                    )
                                    md_lines[idx] = rep_end
                                    end_tag_repaired = did_rep_end
                                    repaired_tags.append({
                                        "line_number": tag_end_ln,
                                        "tag_type": "CODESCAN_FILE_END",
                                        "original_text": end_strip,
                                        "repaired_text": rep_end,
                                        "frame_id": end_fid or "",
                                    })
                                idx += 1
                            else:
                                tag_end_ln = fence_close_ln
                            break
                else:
                    # Blank-OCR'd dim closing ``` immediately before <!-- CODESCAN_FILE_END --> when exact line count already met!
                    if (
                        _exp_lines_for_fence > 0
                        and len(code_lines) == _exp_lines_for_fence
                        and (idx + 1) < total_md_lines
                        and CODESCAN_END_RESILIENT_RE.match(md_lines[idx + 1].strip())
                    ):
                        fence_close_ln = cur_ln
                        if self_heal:
                            md_lines[idx] = "```"
                            fence_was_repaired = True
                        idx += 1
                        tag_end_ln = idx + 1
                        has_explicit_end_marker = True
                        end_raw = md_lines[idx]
                        end_marker_raw_text = end_raw.strip()
                        idx += 1
                        break

                code_lines.append(cur_raw)
                idx += 1

            if tag_end_ln is None:
                tag_end_ln = total_md_lines

            # Resolve part-local line offset when verifying a stitched multi-part bundle
            part_line_offset = 0
            if part_segments:
                for seg in part_segments:
                    b_s = int((seg or {}).get("bundle_start_line") or 0)
                    b_e = int((seg or {}).get("bundle_end_line") or 0)
                    if b_s > 0 and b_s <= tag_start_ln <= (b_e or total_md_lines):
                        part_line_offset = max(0, b_s - 1)
                        break
            local_tag_start_ln = max(1, tag_start_ln - part_line_offset)
            local_tag_end_ln = max(1, tag_end_ln - part_line_offset)

            # Cross-reference preemptive CODESCAN_INDEX entry for this file block (including OCR-tolerant path match)
            matched_idx_entry = (
                pre_idx_entry
                or idx_by_norm_path.get(str(parsed_attrs.get("normalized_path") or "").strip().lower())
                or (idx_by_num.get(pending_header_index) if (pending_header_index and not (part_segments and len(part_segments) > 1)) else None)
                or idx_by_start_ln.get(local_tag_start_ln)
                or idx_by_start_ln.get(local_tag_start_ln - 1)
                or idx_by_start_ln.get(local_tag_start_ln + 1)
            )
            expected_start_line = int(
                parsed_attrs.get("expected_start_line")
                or (matched_idx_entry.get("start_line") if matched_idx_entry else 0)
                or 0
            )
            expected_end_line = int(
                parsed_attrs.get("expected_end_line")
                or (matched_idx_entry.get("end_line") if matched_idx_entry else 0)
                or 0
            )
            start_line_matches = bool(expected_start_line <= 0 or local_tag_start_ln == expected_start_line)
            end_line_matches = bool(
                expected_end_line <= 0 or (has_explicit_end_marker and local_tag_end_ln == expected_end_line)
            )

            resolved_path_val = (
                parsed_attrs["path"]
                or pending_header_path
                or (matched_idx_entry.get("path") if matched_idx_entry else "")
                or parsed_attrs["normalized_path"]
            )
            resolved_norm_path = parsed_attrs["normalized_path"] or normalize_vfs_path(resolved_path_val)
            resolved_ext = (
                parsed_attrs["ext"]
                or str((matched_idx_entry or {}).get("type") or "")
                or Path(resolved_norm_path).suffix.lower()
            )
            if resolved_ext and not resolved_ext.startswith("."):
                resolved_ext = "." + resolved_ext

            expected_lines = parsed_attrs["expected_lines"] or int((matched_idx_entry or {}).get("lines") or 0)
            expected_chars = parsed_attrs["expected_chars"] or int((matched_idx_entry or {}).get("chars") or 0)
            expected_size = parsed_attrs["size"] or int((matched_idx_entry or {}).get("size") or 0)

            start_marker_entry = {
                "line_number": tag_start_ln,
                "raw_text": stripped,
                "canonical_tag": canonical_start,
                "path": resolved_path_val,
                "type": resolved_ext,
                "size": expected_size,
                "lines": expected_lines,
                "chars": expected_chars,
                "start_line": expected_start_line,
                "end_line": expected_end_line,
                "has_all_attributes": parsed_attrs["has_all_attributes"],
                "paired_end_line": tag_end_ln if has_explicit_end_marker else None,
                "was_repaired": tag_was_repaired,
            }
            start_markers.append(start_marker_entry)
            if has_explicit_end_marker:
                end_markers.append({
                    "line_number": tag_end_ln,
                    "raw_text": end_marker_raw_text or "<!-- CODESCAN_FILE_END -->",
                    "paired_start_line": tag_start_ln,
                    "was_repaired": end_tag_repaired or bounded_by_map_end,
                    "is_orphan": False,
                })
            else:
                unclosed_start_markers.append(start_marker_entry)

            # Compute distinct metrics for lines, chars, size, and line boundaries.
            # Empty 0-byte files (e.g. `.eslintignore`, `.prettierignore` with `size="0" lines="0"`)
            # have 0 logical lines even when wrapped with a blank line inside empty ```...``` fences.
            if (
                expected_lines == 0
                and expected_size == 0
                and (not code_lines or (len(code_lines) == 1 and code_lines[0] == ""))
            ):
                actual_lines = 0
            else:
                actual_lines = len(code_lines)
            line_delta = (actual_lines - expected_lines) if expected_lines > 0 else 0
            lines_matches = bool(actual_lines == expected_lines) if expected_lines > 0 else (actual_lines == 0 or actual_lines > 0 or not code_lines)

            content_str = "\n".join(code_lines)
            content_crlf = "\r\n".join(code_lines)

            from services.file_type_ocr_tuner import exact_lf_crlf_match as _exact_eol_match

            actual_size_lf = len(content_str.encode("utf-8"))
            actual_size_crlf = len(content_crlf.encode("utf-8"))
            size_matches, actual_size, size_delta, _ = _exact_eol_match(
                expected_size, actual_size_lf, actual_size_crlf
            )

            actual_chars_lf = len(content_str)
            actual_chars_crlf = len(content_crlf)
            utf8_extra = max(0, actual_size_lf - actual_chars_lf)
            eff_expected_chars = expected_chars
            if (
                expected_chars > 0
                and expected_size > 0
                and expected_chars == expected_size
                and utf8_extra > 0
                and size_matches
            ):
                eff_expected_chars = max(0, expected_chars - utf8_extra)
            chars_matches, actual_chars, chars_delta, _ = _exact_eol_match(
                eff_expected_chars, actual_chars_lf, actual_chars_crlf
            )

            markers_paired = bool(has_explicit_end_marker)
            all_metrics_match = bool(
                size_matches
                and lines_matches
                and chars_matches
                and markers_paired
                and start_line_matches
                and end_line_matches
            )

            mismatch_reasons: List[str] = []
            if not markers_paired:
                mismatch_reasons.append("missing CODESCAN_FILE_END marker")
            if not parsed_attrs["has_all_attributes"]:
                mismatch_reasons.append("incomplete CODESCAN_FILE_START attributes")
            if expected_start_line > 0 and not start_line_matches:
                mismatch_reasons.append(f"startLine mismatch (L{tag_start_ln} vs expected L{expected_start_line})")
            if expected_end_line > 0 and markers_paired and not end_line_matches:
                mismatch_reasons.append(f"endLine mismatch (L{tag_end_ln} vs expected L{expected_end_line})")
            if expected_size > 0 and not size_matches:
                mismatch_reasons.append(f"size mismatch ({actual_size} vs {expected_size}, {size_delta:+d}B)")
            if expected_lines > 0 and not lines_matches:
                mismatch_reasons.append(f"lines mismatch ({actual_lines} vs {expected_lines}, {line_delta:+d})")
            if expected_chars > 0 and not chars_matches:
                mismatch_reasons.append(f"chars mismatch ({actual_chars} vs {expected_chars}, {chars_delta:+d})")

            source_fids = _collect_frames_for_line_range(
                pending_header_ln or tag_start_ln,
                tag_end_ln,
                project_id=project_id,
                preloaded_frame_ranges=preloaded_frame_ranges,
            )

            if not markers_paired:
                tag_status = "unpaired_marker"
            elif expected_lines > 0 and not lines_matches:
                tag_status = "line_count_mismatch"
            elif (
                (expected_size > 0 and not size_matches)
                or (expected_chars > 0 and not chars_matches)
                or (expected_start_line > 0 and not start_line_matches)
                or (expected_end_line > 0 and not end_line_matches)
            ):
                tag_status = "metric_mismatch"
            elif tag_was_repaired or end_tag_repaired or fence_was_repaired:
                tag_status = "repaired"
            else:
                tag_status = "verified"

            distinct_verification = {
                "size": {
                    "expected": expected_size,
                    "actual": actual_size,
                    "delta": size_delta,
                    "matches": size_matches,
                },
                "lines": {
                    "expected": expected_lines,
                    "actual": actual_lines,
                    "delta": line_delta,
                    "matches": lines_matches,
                },
                "chars": {
                    "expected": expected_chars,
                    "actual": actual_chars,
                    "delta": chars_delta,
                    "matches": chars_matches,
                },
                "start_line": {
                    "expected": expected_start_line,
                    "actual": tag_start_ln,
                    "delta": (tag_start_ln - expected_start_line) if expected_start_line > 0 else 0,
                    "matches": start_line_matches,
                },
                "end_line": {
                    "expected": expected_end_line,
                    "actual": tag_end_ln if has_explicit_end_marker else 0,
                    "delta": (tag_end_ln - expected_end_line) if (expected_end_line > 0 and has_explicit_end_marker) else 0,
                    "matches": end_line_matches,
                },
                "markers": {
                    "start_md_line": tag_start_ln,
                    "end_md_line": tag_end_ln,
                    "fence_open_md_line": fence_open_ln,
                    "fence_close_md_line": fence_close_ln,
                    "has_start_marker": True,
                    "has_end_marker": has_explicit_end_marker,
                    "paired": markers_paired,
                    "has_all_start_attributes": parsed_attrs["has_all_attributes"],
                },
                "all_match": all_metrics_match,
                "mismatch_reasons": mismatch_reasons,
            }

            vfs_entry = {
                "index": pending_header_index or int((matched_idx_entry or {}).get("file_number") or 0) or (len(vfs_files) + 1),
                "path": resolved_path_val,
                "normalized_path": resolved_norm_path,
                "ext": resolved_ext,
                "size": expected_size,
                "expected_size": expected_size,
                "actual_size": actual_size,
                "size_delta": size_delta,
                "size_matches": size_matches,
                "expected_lines": expected_lines,
                "actual_lines": actual_lines,
                "line_count_delta": line_delta,
                "lines_matches": lines_matches,
                "expected_chars": expected_chars,
                "actual_chars": actual_chars,
                "chars_delta": chars_delta,
                "chars_matches": chars_matches,
                "expected_start_line": expected_start_line,
                "expected_end_line": expected_end_line,
                "start_line_matches": start_line_matches,
                "end_line_matches": end_line_matches,
                "has_start_marker": True,
                "has_end_marker": has_explicit_end_marker,
                "markers_paired": markers_paired,
                "bounded_by_map_end": bounded_by_map_end,
                "all_metrics_match": all_metrics_match,
                "distinct_verification": distinct_verification,
                "mismatch_reasons": mismatch_reasons,
                "content": content_str,
                # start_md_line is set to fence_open_ln (the line immediately preceding code line 1)
                # so global_md_line = file_entry["start_md_line"] + file_line maps 1-based file_line to exact markdown line!
                "start_md_line": fence_open_ln,
                "tag_start_md_line": tag_start_ln,
                "header_md_line": pending_header_ln or tag_start_ln,
                "end_md_line": tag_end_ln,
                "source_frame_ids": source_fids,
                "tag_status": tag_status,
            }
            vfs_files.append(vfs_entry)

            mismatch_base = {
                "index": vfs_entry["index"],
                "path": vfs_entry["path"],
                "normalized_path": vfs_entry["normalized_path"],
                "expected_size": expected_size,
                "actual_size": actual_size,
                "size_delta": size_delta,
                "size_matches": size_matches,
                "expected_lines": expected_lines,
                "actual_lines": actual_lines,
                "line_count_delta": line_delta,
                "lines_matches": lines_matches,
                "expected_chars": expected_chars,
                "actual_chars": actual_chars,
                "chars_delta": chars_delta,
                "chars_matches": chars_matches,
                "markers_paired": markers_paired,
                "tag_start_md_line": tag_start_ln,
                "start_md_line": fence_open_ln,
                "end_md_line": tag_end_ln,
                "mismatch_reasons": mismatch_reasons,
                "source_frame_ids": source_fids,
            }
            if expected_lines > 0 and not lines_matches:
                line_count_mismatches.append(mismatch_base)
            if expected_size > 0 and not size_matches:
                size_mismatches.append(mismatch_base)
            if expected_chars > 0 and not chars_matches:
                chars_mismatches.append(mismatch_base)
            if not all_metrics_match:
                metric_mismatches.append(mismatch_base)

            pending_header_path = ""
            pending_header_index = None
            pending_header_ln = 0
            continue

        idx += 1

    # ── `_map.md` JSON ATTRIBUTE-GUIDED BOUNDARY FALLBACK STITCHING ──
    # When enabled (e.g. G5 VFS materialization in `MarkdownTagParserNode`), if any file declared in
    # `_map.md` JSON (`codescan_index`: path, startLine, endLine, lines, size/bytes, chars, type) still
    # had its `<!-- CODESCAN_FILE_START ... -->` marker OCR-garbled or missing, stitch it
    # deterministically from `md_lines[start_line..end_line]` using `_map.md` attributes!
    # Kept opt-in (`fallback_stitch_from_map_bounds=False` by default) so G4.5b strict attribute audit
    # still detects corrupted START tags and re-OCRs them from source PNGs first.
    if fallback_stitch_from_map_bounds and merged_index_entries and total_md_lines > 0 and (not part_segments or len(part_segments) <= 1):
        for ie in merged_index_entries:
            # Never synthesize blank OCR slices for skipped or auto-skipped master files;
            # auto-skipped master files are read-through hydrated from `master_disk_path` in G5.
            if ie.get("skipped") or ie.get("auto_skipped_master"):
                continue
            ie_path = str(ie.get("path") or ie.get("normalized_path") or "").strip()
            ie_norm = normalize_vfs_path(str(ie.get("normalized_path") or ie_path))
            ie_start = int(ie.get("start_line") or ie.get("startLine") or 0)
            ie_end = int(ie.get("end_line") or ie.get("endLine") or 0)
            ie_lines = int(ie.get("lines") or 0)
            ie_size = int(ie.get("size") or ie.get("bytes") or 0)
            ie_chars = int(ie.get("chars") or 0)
            ie_num = int(ie.get("file_number") or 0)
            ie_ext = str(ie.get("type") or Path(ie_norm).suffix.lower() or "").lower()
            if ie_ext and not ie_ext.startswith("."):
                ie_ext = "." + ie_ext
            if ie_start <= 0 or ie_end < ie_start or ie_start > total_md_lines:
                continue

            already_extracted = any(
                paths_match_with_ocr_tolerance(ie_norm, str(vf.get("normalized_path") or vf.get("path") or ""))
                or (
                    int(vf.get("tag_start_md_line") or 0) > 0
                    and abs(int(vf.get("tag_start_md_line") or 0) - ie_start) <= 2
                )
                for vf in vfs_files
            )
            if already_extracted:
                continue

            # Extract the slice `[ie_start..ie_end]` from `md_lines` and strip wrapper framing lines cleanly
            eff_end = min(total_md_lines, ie_end)
            raw_slice = list(md_lines[ie_start - 1 : eff_end])
            body_start_ln = ie_start
            fence_open_rec = ie_start
            fence_close_rec: Optional[int] = None

            # Strip optional leading heading / corrupted CODESCAN_FILE_START tag
            if raw_slice:
                first_s = raw_slice[0].strip()
                if (
                    HEADER_FILE_RE.match(first_s)
                    or CODESCAN_START_RESILIENT_RE.match(first_s)
                    or ("codescan" in first_s.lower() and ("start" in first_s.lower() or "path=" in first_s.lower() or "startline=" in first_s.lower()))
                    or ("startline=" in first_s.lower() and "endline=" in first_s.lower())
                    or (ie_lines > 0 and (eff_end - ie_start + 1) >= ie_lines + 3 and first_s.startswith("<"))
                ):
                    raw_slice.pop(0)
                    body_start_ln += 1
                    fence_open_rec = body_start_ln - 1
            # Strip optional opening fence (` ```lang `, dim fence, or blank OCR'd fence matching exact span math)
            if raw_slice:
                f_open_s = raw_slice[0].strip()
                if (
                    CODE_FENCE_OPEN_RE.match(f_open_s)
                    or CODE_FENCE_OPEN_RESILIENT_RE.match(f_open_s)
                    or (ie_lines > 0 and len(raw_slice) >= ie_lines + 2 and (not f_open_s or re.fullmatch(r"[`'‘’\u2032~.,\-]{1,4}", f_open_s)))
                ):
                    fence_open_rec = body_start_ln
                    raw_slice.pop(0)
                    body_start_ln += 1
            # Strip optional trailing CODESCAN_FILE_END / garbled end marker
            if raw_slice:
                last_s = raw_slice[-1].strip()
                if (
                    CODESCAN_END_RESILIENT_RE.match(last_s)
                    or ("codescan" in last_s.lower() and "end" in last_s.lower())
                    or (ie_lines > 0 and len(raw_slice) >= ie_lines + 2 and last_s.endswith("-->"))
                ):
                    raw_slice.pop()
            # Strip optional closing fence (` ``` `, `'''`, or dim blank fence matching exact expected_lines)
            if raw_slice:
                f_close_s = raw_slice[-1].strip()
                if (
                    CODE_FENCE_CLOSE_RE.match(f_close_s)
                    or CODE_FENCE_CLOSE_RESILIENT_RE.match(f_close_s)
                    or (ie_lines > 0 and len(raw_slice) == ie_lines + 1 and (not f_close_s or re.fullmatch(r"[`'‘’\u2032~.,\-]{1,4}", f_close_s)))
                ):
                    fence_close_rec = body_start_ln + len(raw_slice) - 1
                    raw_slice.pop()

            rec_content = "\n".join(raw_slice)
            rec_content_crlf = "\r\n".join(raw_slice)
            rec_actual_lines = len(raw_slice)
            rec_line_delta = (rec_actual_lines - ie_lines) if ie_lines > 0 else 0
            rec_lines_ok = bool(rec_actual_lines == ie_lines) if ie_lines > 0 else (rec_actual_lines > 0)

            rec_chars_lf = len(rec_content)
            rec_chars_crlf = len(rec_content_crlf)
            rec_actual_chars = (
                rec_chars_crlf
                if (ie_chars > 0 and rec_chars_crlf == ie_chars and rec_chars_lf != ie_chars)
                else rec_chars_lf
            )
            rec_chars_delta = (rec_actual_chars - ie_chars) if ie_chars > 0 else 0
            rec_chars_ok = bool(rec_actual_chars == ie_chars) if ie_chars > 0 else True

            rec_size_lf = len(rec_content.encode("utf-8"))
            rec_size_crlf = len(rec_content_crlf.encode("utf-8"))
            rec_actual_size = (
                rec_size_crlf
                if (ie_size > 0 and rec_size_crlf == ie_size and rec_size_lf != ie_size)
                else rec_size_lf
            )
            rec_size_delta = (rec_actual_size - ie_size) if ie_size > 0 else 0
            rec_size_ok = bool(rec_actual_size == ie_size) if ie_size > 0 else True

            rec_end_ok = bool(eff_end == ie_end)
            rec_paired = bool(eff_end >= ie_end and rec_actual_lines > 0)
            rec_all_ok = bool(rec_size_ok and rec_lines_ok and rec_chars_ok and rec_paired and rec_end_ok)
            rec_reasons: List[str] = []
            if not rec_paired:
                rec_reasons.append("incomplete map-bounded slice")
            if ie_size > 0 and not rec_size_ok:
                rec_reasons.append(f"size mismatch ({rec_actual_size} vs {ie_size}, {rec_size_delta:+d}B)")
            if ie_lines > 0 and not rec_lines_ok:
                rec_reasons.append(f"lines mismatch ({rec_actual_lines} vs {ie_lines}, {rec_line_delta:+d})")
            if ie_chars > 0 and not rec_chars_ok:
                rec_reasons.append(f"chars mismatch ({rec_actual_chars} vs {ie_chars}, {rec_chars_delta:+d})")

            rec_fids = _collect_frames_for_line_range(
                ie_start,
                eff_end,
                project_id=project_id,
                preloaded_frame_ranges=preloaded_frame_ranges,
            )
            rec_dv = {
                "size": {"expected": ie_size, "actual": rec_actual_size, "delta": rec_size_delta, "matches": rec_size_ok},
                "lines": {"expected": ie_lines, "actual": rec_actual_lines, "delta": rec_line_delta, "matches": rec_lines_ok},
                "chars": {"expected": ie_chars, "actual": rec_actual_chars, "delta": rec_chars_delta, "matches": rec_chars_ok},
                "start_line": {"expected": ie_start, "actual": ie_start, "delta": 0, "matches": True},
                "end_line": {"expected": ie_end, "actual": eff_end, "delta": eff_end - ie_end, "matches": rec_end_ok},
                "markers": {
                    "start_md_line": ie_start,
                    "end_md_line": eff_end,
                    "fence_open_md_line": fence_open_rec,
                    "fence_close_md_line": fence_close_rec,
                    "has_start_marker": False,
                    "has_end_marker": rec_paired,
                    "paired": rec_paired,
                    "has_all_start_attributes": True,
                    "stitched_from_map_bounds": True,
                },
                "all_match": rec_all_ok,
                "mismatch_reasons": rec_reasons,
            }
            rec_entry = {
                "index": ie_num or (len(vfs_files) + 1),
                "path": ie_path or ie_norm,
                "normalized_path": ie_norm,
                "ext": ie_ext,
                "size": ie_size,
                "expected_size": ie_size,
                "actual_size": rec_actual_size,
                "size_delta": rec_size_delta,
                "size_matches": rec_size_ok,
                "expected_lines": ie_lines,
                "actual_lines": rec_actual_lines,
                "line_count_delta": rec_line_delta,
                "lines_matches": rec_lines_ok,
                "expected_chars": ie_chars,
                "actual_chars": rec_actual_chars,
                "chars_delta": rec_chars_delta,
                "chars_matches": rec_chars_ok,
                "expected_start_line": ie_start,
                "expected_end_line": ie_end,
                "start_line_matches": True,
                "end_line_matches": rec_end_ok,
                "has_start_marker": False,
                "has_end_marker": rec_paired,
                "markers_paired": rec_paired,
                "stitched_from_map_bounds": True,
                "all_metrics_match": rec_all_ok,
                "distinct_verification": rec_dv,
                "mismatch_reasons": rec_reasons,
                "content": rec_content,
                "start_md_line": fence_open_rec,
                "tag_start_md_line": ie_start,
                "header_md_line": ie_start,
                "end_md_line": eff_end,
                "source_frame_ids": rec_fids,
                "tag_status": "repaired" if rec_all_ok else ("line_count_mismatch" if (ie_lines > 0 and not rec_lines_ok) else "metric_mismatch"),
            }
            vfs_files.append(rec_entry)
            start_markers.append({
                "line_number": ie_start,
                "raw_text": f"<!-- MAP_BOUND_STITCH path=\"{ie_path or ie_norm}\" startLine=\"{ie_start}\" endLine=\"{ie_end}\" -->",
                "canonical_tag": f"<!-- CODESCAN_FILE_START path=\"{ie_path or ie_norm}\" type=\"{ie_ext}\" size=\"{ie_size}\" lines=\"{ie_lines}\" chars=\"{ie_chars}\" startLine=\"{ie_start}\" endLine=\"{ie_end}\" -->",
                "path": ie_path or ie_norm,
                "type": ie_ext,
                "size": ie_size,
                "lines": ie_lines,
                "chars": ie_chars,
                "start_line": ie_start,
                "end_line": ie_end,
                "has_all_attributes": True,
                "paired_end_line": eff_end if rec_paired else None,
                "was_repaired": True,
            })
            if rec_paired:
                # Adopt any orphan `CODESCAN_FILE_END` previously recorded inside `[ie_start..eff_end]`
                # so the recovered file does not leave a spurious orphan_end_marker discrepancy!
                orphan_end_markers[:] = [
                    oe for oe in orphan_end_markers
                    if not (ie_start <= int(oe.get("line_number") or 0) <= eff_end)
                ]
                end_markers[:] = [
                    em for em in end_markers
                    if not (em.get("is_orphan") and ie_start <= int(em.get("line_number") or 0) <= eff_end)
                ]
                end_markers.append({
                    "line_number": eff_end,
                    "raw_text": "<!-- CODESCAN_FILE_END -->",
                    "paired_start_line": ie_start,
                    "was_repaired": True,
                    "is_orphan": False,
                })
            rec_mm_base = {
                "index": rec_entry["index"],
                "path": rec_entry["path"],
                "normalized_path": rec_entry["normalized_path"],
                "expected_size": ie_size,
                "actual_size": rec_actual_size,
                "size_delta": rec_size_delta,
                "size_matches": rec_size_ok,
                "expected_lines": ie_lines,
                "actual_lines": rec_actual_lines,
                "line_count_delta": rec_line_delta,
                "lines_matches": rec_lines_ok,
                "expected_chars": ie_chars,
                "actual_chars": rec_actual_chars,
                "chars_delta": rec_chars_delta,
                "chars_matches": rec_chars_ok,
                "markers_paired": rec_paired,
                "tag_start_md_line": ie_start,
                "start_md_line": fence_open_rec,
                "end_md_line": eff_end,
                "mismatch_reasons": rec_reasons,
                "source_frame_ids": rec_fids,
            }
            if ie_lines > 0 and not rec_lines_ok:
                line_count_mismatches.append(rec_mm_base)
            if ie_size > 0 and not rec_size_ok:
                size_mismatches.append(rec_mm_base)
            if ie_chars > 0 and not rec_chars_ok:
                chars_mismatches.append(rec_mm_base)
            if not rec_all_ok:
                metric_mismatches.append(rec_mm_base)

        vfs_files.sort(key=lambda vf_item: (int(vf_item.get("tag_start_md_line") or 0), int(vf_item.get("index") or 0)))

    total_files = len(vfs_files)
    size_matched_count = sum(1 for f in vfs_files if f.get("size_matches"))
    lines_matched_count = sum(1 for f in vfs_files if f.get("lines_matches"))
    chars_matched_count = sum(1 for f in vfs_files if f.get("chars_matches"))
    markers_paired_count = sum(1 for f in vfs_files if f.get("markers_paired"))
    all_three_matched_count = sum(
        1 for f in vfs_files if f.get("size_matches") and f.get("lines_matches") and f.get("chars_matches")
    )
    fully_verified_count = sum(1 for f in vfs_files if f.get("all_metrics_match"))

    # Split part markdown files are headerless; resolve authoritative part & bundle drivers strictly from `_map.md`-hydrated state/SQLite.
    full_part_str = "\n".join(md_lines)
    actual_part_lines = len(md_lines)
    actual_part_chars = len(full_part_str)
    actual_part_size_bytes = len(full_part_str.encode("utf-8"))
    actual_part_size_kb = round(actual_part_size_bytes / 1024.0, 1)

    parsed_inline_hdr: Dict[str, Any] = {}
    for _hl in md_lines[:5]:
        _m_ph = re.match(r"^\s*#\s+(.+?)\s*\(\s*Part\s+(\d+)\s+of\s+(\d+)\s*\)\s*$", str(_hl or ""), re.IGNORECASE)
        if _m_ph:
            parsed_inline_hdr["bundle_name"] = _m_ph.group(1).strip()
            parsed_inline_hdr["part_number"] = int(_m_ph.group(2))
            parsed_inline_hdr["total_parts"] = int(_m_ph.group(3))
            parsed_inline_hdr["is_multipart"] = int(_m_ph.group(3)) > 1
            break

    part_header, bundle_progress = _resolve_authoritative_part_and_bundle_drivers(
        parsed_inline_hdr,
        project_id=project_id,
        actual_part_files=total_files,
        actual_part_lines=actual_part_lines,
        actual_part_chars=actual_part_chars,
        actual_part_size_kb=actual_part_size_kb,
    )

    decl_files = part_header.get("files_in_part", 0) or total_files
    decl_lines = part_header.get("declared_lines", 0)
    expected_md_lines = int(part_header.get("expected_markdown_lines") or 0)
    effective_target_lines = expected_md_lines if expected_md_lines > 0 else decl_lines
    decl_chars = part_header.get("declared_chars", 0)
    decl_size_kb = part_header.get("part_size_kb", 0.0)

    def _ratio_acc(act: float, exp: float) -> float:
        if exp <= 0:
            return 100.0 if act > 0 else 0.0
        if act <= 0:
            return 0.0
        return round(max(0.0, 100.0 - (abs(act - exp) / exp) * 100.0), 2)

    doc_lines_map = getattr(state, "document_lines", {}) or {}
    file_acc_scores: List[float] = []
    cap_acc_scores: List[float] = []
    ocr_acc_scores: List[float] = []
    pos_acc_scores: List[float] = []
    asm_acc_scores: List[float] = []

    for vf in vfs_files:
        exp_sz = int(vf.get("expected_size") or 0)
        act_sz = int(vf.get("actual_size") or 0)
        exp_ln = int(vf.get("expected_lines") or 0)
        act_ln = int(vf.get("actual_lines") or 0)
        exp_ch = int(vf.get("expected_chars") or 0)
        act_ch = int(vf.get("actual_chars") or 0)
        paired = bool(vf.get("markers_paired"))
        dv_markers = (vf.get("distinct_verification") or {}).get("markers") or {}
        has_all_attrs = bool(dv_markers.get("has_all_start_attributes", True))
        has_open_fence = int(dv_markers.get("fence_open_md_line") or 0) > int(vf.get("tag_start_md_line") or 0)
        has_close_fence = bool(dv_markers.get("fence_close_md_line"))

        f_scores = []
        if exp_sz > 0:
            f_scores.append(_ratio_acc(act_sz, exp_sz))
        if exp_ln > 0:
            f_scores.append(_ratio_acc(act_ln, exp_ln))
        if exp_ch > 0:
            f_scores.append(_ratio_acc(act_ch, exp_ch))
        f_acc = round(sum(f_scores) / len(f_scores), 2) if f_scores else (100.0 if paired else 0.0)

        # Inspect per-line document_lines telemetry for capture/position/confidence signals
        s_md = max(1, int(vf.get("tag_start_md_line") or vf.get("start_md_line") or 1))
        e_md = max(s_md, int(vf.get("end_md_line") or s_md))
        span_total = max(1, e_md - s_md + 1)
        doc_present = 0
        pos_verified_cnt = 0
        unhealed_shifts = 0
        conf_sum = 0.0
        conf_cnt = 0
        if doc_lines_map:
            for m_ln in range(s_md, e_md + 1):
                dl_entry = doc_lines_map.get(m_ln)
                if dl_entry is None:
                    continue
                doc_present += 1
                meta = getattr(dl_entry, "meta", None)
                if not isinstance(meta, dict):
                    meta = dl_entry if isinstance(dl_entry, dict) else {}
                c_val = float(meta.get("confidence", 0.99) or 0.99)
                conf_sum += min(1.0, max(0.0, c_val))
                conf_cnt += 1
                if meta.get("position_verified", True):
                    pos_verified_cnt += 1
                if meta.get("shift_detected") and not meta.get("shift_repaired", True):
                    unhealed_shifts += 1

        frame_cov_pct = (
            round((doc_present / span_total) * 100.0, 2)
            if doc_lines_map
            else (100.0 if (vf.get("source_frame_ids") or act_ln > 0 or paired) else 95.0)
        )
        mean_conf_pct = round((conf_sum / conf_cnt) * 100.0, 2) if conf_cnt > 0 else 99.5

        # 1. Capture Process Accuracy (frame coverage + complete start-marker attributes + line capture completeness)
        attr_score = 100.0 if has_all_attrs else 80.0
        if paired:
            ln_cap_score = _ratio_acc(act_ln, exp_ln) if exp_ln > 0 else 100.0
            capture_acc = round(0.45 * frame_cov_pct + 0.35 * ln_cap_score + 0.20 * attr_score, 2)
        else:
            overflow_pen = 15.0 if (exp_ln > 0 and act_ln > exp_ln) else 0.0
            capture_acc = round(max(0.0, 0.70 * frame_cov_pct + 0.30 * attr_score - overflow_pen), 2)

        # 2. OCR Process Accuracy (driven by content marker size/lines/chars once closed; live confidence + bounds while active)
        if paired:
            ocr_acc = f_acc
        else:
            overflow_pen_ocr = 0.0
            if exp_ln > 0 and act_ln > exp_ln:
                overflow_pen_ocr += min(30.0, ((act_ln - exp_ln) / max(1, exp_ln)) * 100.0)
            if exp_ch > 0 and act_ch > exp_ch:
                overflow_pen_ocr += min(30.0, ((act_ch - exp_ch) / max(1, exp_ch)) * 100.0)
            ocr_acc = round(max(0.0, mean_conf_pct - overflow_pen_ocr), 2)

        # 3. Line Position Verification Accuracy (row-slice alignment + line count fidelity vs marker lines attribute)
        pos_base = (
            round(max(0.0, (pos_verified_cnt / max(1, doc_present)) * 100.0 - unhealed_shifts * 5.0), 2)
            if doc_present > 0
            else 100.0
        )
        if paired and exp_ln > 0:
            position_acc = round(0.50 * pos_base + 0.50 * _ratio_acc(act_ln, exp_ln), 2)
        else:
            position_acc = pos_base

        # 4. Document Assembly & Marker Pairing Accuracy (START/END pairing + fences + contiguous char fidelity)
        struct_pts = (
            (25.0 if has_all_attrs else 12.5)
            + (25.0 if has_open_fence else 15.0)
            + (25.0 if (paired or (exp_ln > 0 and act_ln <= exp_ln)) else 0.0)
            + (25.0 if (has_close_fence or not paired) else 12.5)
        )
        if paired and exp_ch > 0:
            assembly_acc = round(0.50 * struct_pts + 0.50 * _ratio_acc(act_ch, exp_ch), 2)
        else:
            assembly_acc = round(struct_pts, 2)

        overall_proc_acc = round(
            0.25 * capture_acc + 0.35 * ocr_acc + 0.20 * position_acc + 0.20 * assembly_acc,
            2,
        )
        file_scan_progress_pct = (
            100.0 if paired
            else (round(min(99.9, (act_ln / exp_ln) * 100.0), 1) if exp_ln > 0 else 50.0)
        )

        proc_acc_dict = {
            "capture_accuracy_pct": capture_acc,
            "ocr_accuracy_pct": ocr_acc,
            "position_accuracy_pct": position_acc,
            "assembly_accuracy_pct": assembly_acc,
            "overall_accuracy_pct": overall_proc_acc,
            "scan_progress_pct": file_scan_progress_pct,
        }

        vf["distinct_accuracy_pct"] = f_acc if paired else ocr_acc
        vf["process_accuracy"] = proc_acc_dict
        vf["scan_progress_pct"] = file_scan_progress_pct
        vf["short_name"] = Path(str(vf.get("normalized_path") or vf.get("path") or "file")).name
        vf["type"] = vf.get("ext") or ""
        if not paired:
            vf["lifecycle_status"] = "scanning_active"
        elif vf.get("all_metrics_match"):
            vf["lifecycle_status"] = "verified_100"
        else:
            vf["lifecycle_status"] = "mismatch_needs_rescan"

        cap_acc_scores.append(capture_acc)
        ocr_acc_scores.append(ocr_acc)
        pos_acc_scores.append(position_acc)
        asm_acc_scores.append(assembly_acc)
        if paired:
            file_acc_scores.append(f_acc)

    def _mean_or(vals: List[float], default_v: float) -> float:
        return round(sum(vals) / len(vals), 2) if vals else default_v

    default_acc = 100.0 if (total_files == 0 and actual_part_lines == 0) else 99.5
    overall_files_accuracy_pct = (
        round(sum(file_acc_scores) / len(file_acc_scores), 2)
        if file_acc_scores
        else (_mean_or(ocr_acc_scores, 0.0) if total_files > 0 else (100.0 if actual_part_lines == 0 else 0.0))
    )
    part_process_accuracy = {
        "capture_accuracy_pct": _mean_or(cap_acc_scores, default_acc if actual_part_lines > 0 else 0.0),
        "ocr_accuracy_pct": (
            overall_files_accuracy_pct
            if file_acc_scores
            else _mean_or(ocr_acc_scores, default_acc if actual_part_lines > 0 else 0.0)
        ),
        "position_accuracy_pct": _mean_or(pos_acc_scores, default_acc if actual_part_lines > 0 else 0.0),
        "assembly_accuracy_pct": _mean_or(asm_acc_scores, default_acc if actual_part_lines > 0 else 0.0),
        "overall_accuracy_pct": 0.0,
    }
    if vfs_files or actual_part_lines > 0:
        part_process_accuracy["overall_accuracy_pct"] = round(
            0.25 * part_process_accuracy["capture_accuracy_pct"]
            + 0.35 * part_process_accuracy["ocr_accuracy_pct"]
            + 0.20 * part_process_accuracy["position_accuracy_pct"]
            + 0.20 * part_process_accuracy["assembly_accuracy_pct"],
            2,
        )

    actual_code_lines_sum = sum(int(f.get("actual_lines") or 0) for f in vfs_files)
    actual_code_size_bytes_sum = sum(int(f.get("actual_size") or 0) for f in vfs_files)
    actual_code_chars_sum = sum(int(f.get("actual_chars") or 0) for f in vfs_files)
    decl_part_size_bytes = int(part_header.get("part_size_bytes") or 0)

    part_code_lines_matches = bool(
        decl_lines <= 0
        or (total_files > 0 and actual_code_lines_sum == decl_lines)
        or (total_files == 0 and actual_part_lines == decl_lines)
    )
    part_code_size_matches = bool(
        decl_part_size_bytes <= 0
        or (total_files > 0 and actual_code_size_bytes_sum == decl_part_size_bytes)
        or (total_files == 0 and actual_part_size_bytes == decl_part_size_bytes)
    )
    part_code_chars_matches = bool(
        decl_chars <= 0
        or (total_files > 0 and actual_code_chars_sum == decl_chars)
        or (total_files == 0 and actual_part_chars == decl_chars)
    )
    all_files_metrics_match = bool(
        total_files > 0
        and fully_verified_count == total_files
        and len(unclosed_start_markers) == 0
        and len(orphan_end_markers) == 0
    ) if (total_files > 0 or decl_files > 0) else True
    part_attributes_all_match = bool(
        (decl_files <= 0 or total_files == decl_files)
        and (effective_target_lines <= 0 or actual_part_lines == effective_target_lines)
        and part_code_lines_matches
        and part_code_size_matches
        and part_code_chars_matches
        and all_files_metrics_match
    )

    part_header_verification = {
        **part_header,
        "actual_files_in_part": total_files,
        "files_in_part_matches": bool(decl_files > 0 and total_files == decl_files),
        "actual_part_size_kb": actual_part_size_kb,
        "actual_part_size_bytes": actual_part_size_bytes,
        "actual_code_size_bytes_sum": actual_code_size_bytes_sum,
        "part_code_size_delta": (actual_code_size_bytes_sum - decl_part_size_bytes) if decl_part_size_bytes > 0 else 0,
        "part_code_size_matches": part_code_size_matches,
        "part_size_delta_kb": round(actual_part_size_kb - decl_size_kb, 2) if decl_size_kb > 0 else 0.0,
        "actual_lines": actual_part_lines,
        "actual_code_lines_sum": actual_code_lines_sum,
        "part_code_lines_delta": (actual_code_lines_sum - decl_lines) if decl_lines > 0 else 0,
        "part_code_lines_matches": part_code_lines_matches,
        "expected_markdown_lines": expected_md_lines,
        "lines_delta": (actual_part_lines - effective_target_lines) if effective_target_lines > 0 else 0,
        "lines_matches": bool(effective_target_lines > 0 and actual_part_lines == effective_target_lines),
        "actual_chars": actual_code_chars_sum if total_files > 0 else actual_part_chars,
        "actual_markdown_chars": actual_part_chars,
        "actual_code_chars_sum": actual_code_chars_sum,
        "chars_delta": ((actual_code_chars_sum if total_files > 0 else actual_part_chars) - decl_chars) if decl_chars > 0 else 0,
        "chars_matches": bool(decl_chars > 0 and part_code_chars_matches),
        "part_code_chars_matches": part_code_chars_matches,
        "all_files_attributes_match": all_files_metrics_match,
        "part_attributes_all_match": part_attributes_all_match,
        "overall_ocr_accuracy_pct": overall_files_accuracy_pct,
        "process_accuracy": part_process_accuracy,
    }

    markers_summary = {
        "total_start_markers": len(start_markers),
        "total_end_markers": len(end_markers),
        "paired_markers_count": markers_paired_count,
        "unclosed_start_markers_count": len(unclosed_start_markers),
        "orphan_end_markers_count": len(orphan_end_markers),
        "start_markers": start_markers,
        "end_markers": end_markers,
        "unclosed_start_markers": unclosed_start_markers,
        "orphan_end_markers": orphan_end_markers,
    }

    distinct_metrics_summary = {
        "total_files": total_files,
        "declared_files_in_part": part_header.get("files_in_part", 0),
        "declared_total_project_files": part_header.get("total_project_files", 0),
        "size_matched_count": size_matched_count,
        "size_mismatched_count": len(size_mismatches),
        "lines_matched_count": lines_matched_count,
        "lines_mismatched_count": len(line_count_mismatches),
        "chars_matched_count": chars_matched_count,
        "chars_mismatched_count": len(chars_mismatches),
        "markers_paired_count": markers_paired_count,
        "all_three_matched_count": all_three_matched_count,
        "fully_verified_count": fully_verified_count,
        "overall_ocr_accuracy_pct": overall_files_accuracy_pct,
        "process_accuracy": part_process_accuracy,
    }

    # Resolve the currently active file for the hierarchical task display
    cur_top = int(getattr(state, "latest_telemetry", {}).get("current_top_line") or 0)
    cur_bot = int(getattr(state, "latest_telemetry", {}).get("current_bottom_line") or actual_part_lines)
    active_file_entry: Optional[Dict[str, Any]] = None
    if vfs_files:
        for vf in reversed(vfs_files):
            if not vf.get("markers_paired"):
                active_file_entry = vf
                break
        if not active_file_entry and cur_bot > 0:
            for vf in reversed(vfs_files):
                s_ln = int(vf.get("tag_start_md_line") or vf.get("start_md_line") or 0)
                e_ln = int(vf.get("end_md_line") or 0)
                if s_ln <= cur_bot and (e_ln == 0 or e_ln >= max(1, cur_top)):
                    active_file_entry = vf
                    break
        if not active_file_entry:
            active_file_entry = vfs_files[-1]

    def _compact_file_view(vf: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "index": vf.get("index", 1),
            "total_in_part": part_header.get("files_in_part") or total_files or 1,
            "path": vf.get("path", ""),
            "normalized_path": vf.get("normalized_path", ""),
            "short_name": vf.get("short_name") or Path(str(vf.get("path") or "file")).name,
            "type": vf.get("ext") or vf.get("type") or "",
            "expected_size": vf.get("expected_size", 0),
            "actual_size": vf.get("actual_size", 0),
            "size_delta": vf.get("size_delta", 0),
            "size_matches": vf.get("size_matches", False),
            "expected_lines": vf.get("expected_lines", 0),
            "actual_lines": vf.get("actual_lines", 0),
            "line_count_delta": vf.get("line_count_delta", 0),
            "lines_matches": vf.get("lines_matches", False),
            "expected_chars": vf.get("expected_chars", 0),
            "actual_chars": vf.get("actual_chars", 0),
            "chars_delta": vf.get("chars_delta", 0),
            "chars_matches": vf.get("chars_matches", False),
            "markers_paired": vf.get("markers_paired", False),
            "all_metrics_match": vf.get("all_metrics_match", False),
            "distinct_accuracy_pct": vf.get("distinct_accuracy_pct", 0.0),
            "scan_progress_pct": vf.get("scan_progress_pct", 0.0),
            "process_accuracy": vf.get("process_accuracy") or part_process_accuracy,
            "lifecycle_status": vf.get("lifecycle_status", "scanning_active"),
            "tag_start_md_line": vf.get("tag_start_md_line", 0),
            "start_md_line": vf.get("start_md_line", 0),
            "end_md_line": vf.get("end_md_line", 0),
            "source_frame_ids": vf.get("source_frame_ids", []),
            "mismatch_reasons": vf.get("mismatch_reasons", []),
        }

    active_file_compact = _compact_file_view(active_file_entry) if active_file_entry else None

    # Build frame-to-OCR correlations and steering guide for instance data
    rescan_targets: List[Dict[str, Any]] = []
    for mm in metric_mismatches:
        if not mm.get("markers_paired"):
            # Still actively being scanned; do not flag as post-file rescan until CODESCAN_FILE_END is reached
            continue
        fids = mm.get("source_frame_ids") or []
        rescan_targets.append({
            "file_index": mm.get("index"),
            "path": mm.get("path"),
            "normalized_path": mm.get("normalized_path"),
            "md_line_range": [mm.get("tag_start_md_line", 0), mm.get("end_md_line", 0)],
            "code_line_range": [mm.get("start_md_line", 0) + 1, max(mm.get("start_md_line", 0) + 1, mm.get("end_md_line", 0) - 1)],
            "expected_size": mm.get("expected_size", 0),
            "actual_size": mm.get("actual_size", 0),
            "size_delta": mm.get("size_delta", 0),
            "expected_lines": mm.get("expected_lines", 0),
            "actual_lines": mm.get("actual_lines", 0),
            "line_count_delta": mm.get("line_count_delta", 0),
            "expected_chars": mm.get("expected_chars", 0),
            "actual_chars": mm.get("actual_chars", 0),
            "chars_delta": mm.get("chars_delta", 0),
            "mismatch_reasons": mm.get("mismatch_reasons", []),
            "correlated_frame_ids": fids,
            "source_frame_ids": fids,
            "steering_directive": (
                f"Re-scan frames {', '.join(fids[:4])} covering Ln {mm.get('tag_start_md_line')}..{mm.get('end_md_line')} "
                f"for {Path(str(mm.get('path') or '')).name}: "
                f"lines delta={mm.get('line_count_delta'):+d}, chars delta={mm.get('chars_delta'):+d}, size delta={mm.get('size_delta'):+d}B"
            ),
        })

    steering_prompt_hint = ""
    if active_file_compact:
        af = active_file_compact
        steering_prompt_hint = (
            f"ACTIVE_FILE_CONTEXT: path=\"{af['path']}\" type=\"{af['type']}\" "
            f"expected_size={af['expected_size']} expected_lines={af['expected_lines']} expected_chars={af['expected_chars']} "
            f"(captured: size={af['actual_size']} lines={af['actual_lines']} chars={af['actual_chars']}). "
            f"Preserve exact indentation, punctuation, and closing fence before <!-- CODESCAN_FILE_END -->."
        )

    reconciled_codescan_index, codescan_index_summary = reconcile_codescan_index_with_vfs(
        merged_index_entries,
        vfs_files,
        start_markers=start_markers,
        current_bottom_line=cur_bot or actual_part_lines,
        is_part_complete=is_part_complete,
    )
    next_expected_file = next(
        (e for e in reconciled_codescan_index if e.get("verification_status") == "pending"),
        None,
    )

    ocr_steering_guide = {
        "scan_scope": "multipart_bundle" if part_header.get("is_multipart") else "single_markdown",
        "part_header_driver": part_header_verification,
        "bundle_metadata_driver": bundle_progress,
        "active_file_driver": active_file_compact,
        "next_expected_file": next_expected_file,
        "codescan_index_summary": codescan_index_summary,
        "distinct_metrics_summary": distinct_metrics_summary,
        "process_accuracy": part_process_accuracy,
        "rescan_targets_count": len(rescan_targets),
        "rescan_targets": rescan_targets[:15],
        "steering_prompt_hint": steering_prompt_hint,
        "updated_at": datetime.now().isoformat(),
    }

    part_progress_pct = (
        round(min(100.0, (actual_part_lines / decl_lines) * 100.0), 1)
        if decl_lines > 0
        else (round(min(100.0, (total_files / decl_files) * 100.0), 1) if decl_files > 0 else 0.0)
    )
    bundle_progress["process_accuracy"] = part_process_accuracy

    hierarchical_progress = {
        "bundle": bundle_progress,
        "part": {
            "number": part_header.get("part_number", 1),
            "part_number": part_header.get("part_number", 1),
            "total_parts": part_header.get("total_parts", 1),
            "file_name": part_header.get("file_name", ""),
            "file_part_tag": part_header.get("file_part_tag", ""),
            "part_title_tag": part_header.get("part_title_tag", ""),
            "files_captured": total_files,
            "files_declared": part_header.get("files_in_part", 0) or codescan_index_summary.get("total", 0),
            "total_project_files": part_header.get("total_project_files", 0),
            "size_kb_captured": actual_part_size_kb,
            "size_kb_declared": part_header.get("part_size_kb", 0.0),
            "part_size_kb_captured": actual_part_size_kb,
            "part_size_kb_declared": part_header.get("part_size_kb", 0.0),
            "lines_captured": actual_part_lines,
            "lines_declared": part_header.get("declared_lines", 0),
            "chars_captured": actual_part_chars,
            "chars_declared": part_header.get("declared_chars", 0),
            "progress_pct": part_progress_pct,
            "overall_accuracy_pct": overall_files_accuracy_pct,
            "process_accuracy": part_process_accuracy,
            "verified_files_count": codescan_index_summary.get("matched", fully_verified_count) if codescan_index_summary.get("has_index") else fully_verified_count,
            "mismatched_files_count": codescan_index_summary.get("mismatch", len(rescan_targets)) if codescan_index_summary.get("has_index") else len(rescan_targets),
            "codescan_index_summary": codescan_index_summary,
        },
        "active_file": active_file_compact,
        "next_expected_file": next_expected_file,
        "codescan_index": reconciled_codescan_index,
        "codescan_index_summary": codescan_index_summary,
        "process_accuracy": part_process_accuracy,
    }

    return {
        "part_header_metadata": part_header_verification,
        "hierarchical_progress": hierarchical_progress,
        "ocr_steering_guide": ocr_steering_guide,
        "process_accuracy": part_process_accuracy,
        "codescan_index": reconciled_codescan_index,
        "codescan_index_summary": codescan_index_summary,
        "vfs_files": vfs_files,
        "repaired_tags": repaired_tags,
        "line_count_mismatches": line_count_mismatches,
        "size_mismatches": size_mismatches,
        "chars_mismatches": chars_mismatches,
        "metric_mismatches": metric_mismatches,
        "markers_summary": markers_summary,
        "distinct_metrics_summary": distinct_metrics_summary,
    }


def auto_rescan_mismatched_files_with_steering_guide(
    verify_result: Dict[str, Any],
    project_id: Optional[str] = None,
    max_files_per_pass: Optional[int] = 2,
    max_lines_per_file: int = 12,
    max_iterations: int = 1,
    use_vision_ai: bool = False,
) -> Dict[str, Any]:
    """
    Uses the instance-data `ocr_steering_guide` and frame-to-OCR correlation to perform targeted
    source-image re-scans on `CODESCAN_FILE_START`..`CODESCAN_FILE_END` blocks (and part-level
    attribute mismatches) whose `size`, `lines`, `chars`, `startLine`, `endLine`, `path`, or
    `type` attributes do not precisely match the OCR output.

    When `max_iterations >= 2` or `max_files_per_pass is None` (full part completion reconciliation),
    delegates to the full closed-loop iterative source-image convergence engine
    (`reconcile_part_attributes_from_source_images`) until 100% of part and file attributes match.
    """
    if not hasattr(state, "document_lines") or not state.document_lines:
        return {"rescanned_files": 0, "rescanned_lines": 0, "repairs": [], "exact_100pct_match": True}

    if max_files_per_pass is None or int(max_iterations or 1) >= 2:
        from services.attribute_reconciliation_service import reconcile_part_attributes_from_source_images

        rec_res = reconcile_part_attributes_from_source_images(
            project_id=project_id,
            max_iterations=max(2, int(max_iterations or 5)),
            use_vision_ai=bool(use_vision_ai),
            expand_to_all_file_lines_on_stubborn=True,
            max_lines_per_file_per_pass=max(40, int(max_lines_per_file or 40)),
        )
        return {
            "rescanned_files": int(rec_res.get("total_files_reconciled") or 0),
            "rescanned_lines": int(rec_res.get("total_lines_updated") or 0),
            "repairs": list(rec_res.get("repairs") or []),
            "exact_100pct_match": bool(rec_res.get("exact_100pct_match")),
            "iterations_run": int(rec_res.get("iterations_run") or 0),
            "part_attributes": rec_res.get("part_attributes") or {},
            "part_discrepancies": rec_res.get("part_discrepancies") or [],
            "unresolved_files": rec_res.get("unresolved_files") or [],
            "reconciliation_report": rec_res,
        }

    guide = verify_result.get("ocr_steering_guide") or {}
    targets = guide.get("rescan_targets") or []
    if not targets:
        return {"rescanned_files": 0, "rescanned_lines": 0, "repairs": [], "exact_100pct_match": True}

    healed_tracker: set = state.orchestration_state.setdefault("_steering_rescanned_file_spans", set())
    repairs: List[Dict[str, Any]] = []
    files_done = 0
    lines_done = 0

    for tgt in targets:
        if max_files_per_pass is not None and files_done >= max_files_per_pass:
            break
        span_range = tgt.get("md_line_range") or [0, 0]
        start_ln, end_ln = int(span_range[0] or 0), int(span_range[1] or 0)
        if start_ln <= 0 or end_ln <= start_ln:
            continue
        span_key = (project_id or "active", start_ln, end_ln)
        if span_key in healed_tracker:
            continue
        healed_tracker.add(span_key)

        # Find candidate lines inside [start_ln, end_ln] that have low confidence, wrap flags, or tag boundaries
        cand_lns: List[int] = []
        for ln in range(start_ln, end_ln + 1):
            entry = state.document_lines.get(ln)
            meta = getattr(entry, "meta", {}) if (entry and hasattr(entry, "meta")) else (entry if isinstance(entry, dict) else {})
            conf = float(meta.get("confidence", 1.0) or 1.0)
            if ln in (start_ln, start_ln + 1, end_ln - 1, end_ln) or conf < 0.985 or meta.get("shift_detected") or meta.get("is_wrapped"):
                cand_lns.append(ln)
        if not cand_lns:
            cand_lns = [start_ln, min(end_ln, start_ln + 1), max(start_ln, end_ln - 1), end_ln]
        cand_lns = sorted(set(cand_lns))[:max_lines_per_file]

        for ln in cand_lns:
            entry = state.document_lines.get(ln)
            old_txt = str(entry.get("text", "") if isinstance(entry, dict) else (entry or ""))
            meta = getattr(entry, "meta", {}) if (entry and hasattr(entry, "meta")) else (entry if isinstance(entry, dict) else {})
            fid = str(meta.get("frame_id") or "")
            img_path = find_frame_for_line(ln, frame_id=fid)
            if not img_path or not img_path.exists():
                continue
            finfo = state.captured_frames.get(fid) or {}
            line_item = {
                "line_number": ln,
                "gutter_number": ln,
                "text": old_txt,
                "bbox": (finfo.get("bounding_boxes", {}).get("line_boxes", {}) or {}).get(ln),
                "gutter_bbox": (finfo.get("bounding_boxes", {}).get("gutter_boxes", {}) or {}).get(ln),
            }
            try:
                # Pass ref_txt="" so _re_ocr_strip_with_upscale NEVER biases back to the erroneous old_txt!
                cropped_txt, blank_locked, _ = _re_ocr_strip_with_upscale(
                    image_path=img_path,
                    line_item=line_item,
                    ln=ln,
                    ref_txt="",
                )
                new_txt = "" if blank_locked else _normalize_codescan_tags(cropped_txt.rstrip("\r\n"))
                if new_txt != old_txt and (blank_locked or new_txt):
                    new_meta = dict(meta)
                    new_meta.update({
                        "line_number": ln,
                        "gutter_number": ln,
                        "is_blank": True if blank_locked else not bool(new_txt.strip()),
                        "blank_locked": bool(blank_locked),
                        "status": "verified",
                        "confidence": 0.99,
                        "rescanned_by_steering_guide": True,
                        "frame_id": fid or img_path.stem,
                        "updated_at": datetime.now().isoformat(),
                    })
                    state.document_lines[ln] = state.MasterLine(new_txt, **new_meta)
                    lines_done += 1
                    repairs.append({
                        "file_path": tgt.get("path"),
                        "line_number": ln,
                        "frame_id": fid or img_path.stem,
                        "before": old_txt[:80],
                        "after": new_txt[:80],
                    })
            except Exception:
                pass
        files_done += 1

    if lines_done > 0:
        try:
            state.save_persisted_state()
        except Exception:
            pass
    return {
        "rescanned_files": files_done,
        "rescanned_lines": lines_done,
        "repairs": repairs,
    }


class MarkdownTagParserNode(BaseDagNode):
    step = "10"
    id = "markdown_tag_parser"
    node_id = "markdown_tag_parser"
    title = "10. Parse File Tags & VFS Tree"
    short_name = "Parse VFS Tags"
    category = "post_capture_analyzer"
    accent_color = "#34d399"
    default_position = {"x": 2040.0, "y": 140.0}
    default_config = {
        "stitch_multipart_bundles": True,
        "self_heal_corrupted_tags": True,
        "validate_line_counts": True,
        "enable_pre_compile_autofix": True,
        "enable_filename_normalization": True,
        "enable_col0_audit": True,
    }
    config = default_config.copy()

    def __init__(self):
        super().__init__()
        self.attached_actions = []

    def _load_bundle_part_frames(
        self,
        part_segments: List[Dict[str, Any]],
        project_id: str,
    ) -> Tuple[Dict[int, Dict[str, Dict[str, Any]]], Dict[int, str]]:
        """
        Loads captured frame metadata from SQLite for every part in a multi-part bundle
        so Part 1 (gutter 1..N) and Part 2 (gutter 1..M) each map 1:1 to their own PNG frames.
        """
        frames_by_part: Dict[int, Dict[str, Dict[str, Any]]] = {}
        part_project_ids: Dict[int, str] = {}

        # Match part segments to SQLite projects if not already stamped
        all_projects = []
        try:
            all_projects = db.get_projects() or []
        except Exception:
            all_projects = []

        active_bundle_id = ""
        for p in all_projects:
            if p.get("id") == project_id and p.get("bundle_id"):
                active_bundle_id = str(p["bundle_id"])
                break

        bundle_siblings_by_part: Dict[int, str] = {}
        if active_bundle_id:
            for p in all_projects:
                if str(p.get("bundle_id") or "") == active_bundle_id:
                    pn = int(p.get("part_number") or 0)
                    if pn > 0 and p.get("id"):
                        bundle_siblings_by_part[pn] = str(p["id"])

        for seg in part_segments:
            pn = int(seg.get("part_number") or 1)
            pid = str(seg.get("project_id") or bundle_siblings_by_part.get(pn) or (project_id if len(part_segments) == 1 else ""))
            if pid:
                seg["project_id"] = pid
                part_project_ids[pn] = pid
                try:
                    raw_frames = db.get_frames(pid) or []
                    fdict: Dict[str, Dict[str, Any]] = {}
                    if isinstance(raw_frames, dict):
                        fdict = raw_frames
                    elif isinstance(raw_frames, list):
                        for fr in raw_frames:
                            if isinstance(fr, dict) and fr.get("frame_id"):
                                fdict[str(fr["frame_id"])] = fr
                    if fdict:
                        frames_by_part[pn] = fdict
                except Exception:
                    pass

        return frames_by_part, part_project_ids

    def _load_markdown_lines(self, blackboard: DagBlackboard, project_id: str) -> Tuple[List[str], List[str], List[Dict[str, Any]]]:
        """
        Loads reconstructed markdown lines from:
          1. Explicit blackboard payload / metadata
          2. Multi-part exported bundle in `state.multipart_bundle_state`
          3. Multi-part bundle directory on disk (`storage/bundles/<bundle_id>/*.md`) or sibling SQLite projects
          4. Active in-memory `state.document_lines` or SQLite `db.get_document_lines`
          5. Fallback `storage/reproduced_Matrix_main.md`
        Returns `(md_lines, source_descriptions, explicit_part_segments)`.
        """
        cfg = blackboard.config or self.get_config()
        if blackboard.payload and isinstance(blackboard.payload.get("markdown"), str):
            explicit_parts = blackboard.payload.get("part_segments") or []
            return blackboard.payload["markdown"].splitlines(), ["blackboard.payload.markdown"], explicit_parts

        if isinstance(blackboard.metadata.get("reconstructed_markdown"), str) and blackboard.metadata["reconstructed_markdown"]:
            explicit_parts = blackboard.metadata.get("part_segments") or []
            return blackboard.metadata["reconstructed_markdown"].splitlines(), ["blackboard.metadata.reconstructed_markdown"], explicit_parts

        # Check multi-part exported bundles (in-memory state AND persistent storage/bundles/<bundle_id>/)
        if cfg.get("stitch_multipart_bundles", True):
            # 2a. Look up bundle_id & sibling projects from SQLite
            all_projects = []
            try:
                all_projects = db.get_projects() or []
            except Exception:
                all_projects = []

            active_proj = next((p for p in all_projects if p.get("id") == project_id), None)
            if not active_proj and all_projects:
                active_proj = all_projects[0]
            bundle_id = str((active_proj or {}).get("bundle_id") or "")
            siblings = (
                [p for p in all_projects if bundle_id and str(p.get("bundle_id") or "") == bundle_id]
                if bundle_id
                else []
            )
            siblings_by_part = {
                int(p.get("part_number") or 0): p for p in siblings if int(p.get("part_number") or 0) > 0
            }

            # 2b. Authoritative Multi-part SQLite OCR `document_lines` stitch across sibling bundle parts FIRST!
            # (Prevents stale/cross-bundle-contaminated disk exports under `storage/bundles/<bundle_id>/*.md`
            # from overriding fresh, project-isolated SQLite `document_lines`!)
            if len(siblings_by_part) >= 1:
                stitched_lines = []
                sources = []
                part_segments = []
                sorted_pnos = sorted(siblings_by_part.keys())
                total_p = max(len(sorted_pnos), max(sorted_pnos))
                for pn in sorted_pnos:
                    sib = siblings_by_part[pn]
                    sib_pid = str(sib.get("id") or "")
                    sib_fn = str(sib.get("part_file_name") or sib.get("source_file_name") or sib.get("name") or f"part{pn}.md")
                    if not sib_pid or is_markdown_map_filename(sib_fn):
                        continue
                    sib_lines_map = db.get_document_lines(sib_pid)
                    if not sib_lines_map:
                        continue
                    max_k = max(int(k) for k in sib_lines_map.keys())
                    part_lines = [str((sib_lines_map.get(ln) or {}).get("text", "")) for ln in range(1, max_k + 1)]
                    b_start = len(stitched_lines) + 1
                    stitched_lines.extend(part_lines)
                    b_end = len(stitched_lines)
                    sources.append(f"db.document_lines[{sib_pid}] ({sib_fn}, 1..{max_k})")
                    part_segments.append({
                        "part_number": pn,
                        "total_parts": total_p,
                        "part_name": sib_fn,
                        "project_id": sib_pid,
                        "bundle_id": bundle_id,
                        "export_path": "",
                        "bundle_start_line": b_start,
                        "bundle_end_line": b_end,
                        "line_count": len(part_lines),
                    })
                if stitched_lines:
                    return stitched_lines, sources, part_segments

            # 2c. Fallback to disk bundle folder `storage/bundles/<bundle_id>/*.md` ONLY when SQLite has no lines
            project_root = Path(__file__).resolve().parent.parent.parent
            bundle_dir = project_root / "storage" / "bundles" / bundle_id if bundle_id else None
            disk_part_files: List[Tuple[int, Path]] = []
            if bundle_dir and bundle_dir.exists() and bundle_dir.is_dir():
                for md_p in sorted(bundle_dir.glob("*.md")):
                    if md_p.stat().st_size <= 0:
                        continue
                    if is_markdown_map_filename(md_p.name):
                        continue
                    m_pn = _RE_FILE_PART_SUFFIX.search(md_p.name)
                    pn = int(m_pn.group(2)) if m_pn else (len(disk_part_files) + 1)
                    disk_part_files.append((pn, md_p))
                disk_part_files.sort(key=lambda item: (item[0], item[1].name))

            if len(disk_part_files) >= 1 and (len(disk_part_files) > 1 or len(siblings) > 1):
                stitched_lines = []
                sources = []
                part_segments = []
                total_p = max(len(disk_part_files), max(pn for pn, _ in disk_part_files))
                for pn, ep in disk_part_files:
                    part_lines = ep.read_text(encoding="utf-8-sig", errors="replace").splitlines()
                    b_start = len(stitched_lines) + 1
                    stitched_lines.extend(part_lines)
                    b_end = len(stitched_lines)
                    sources.append(ep.name)
                    sib = siblings_by_part.get(pn) or {}
                    part_segments.append({
                        "part_number": pn,
                        "total_parts": total_p,
                        "part_name": ep.name,
                        "project_id": str(sib.get("id") or project_id or ""),
                        "bundle_id": bundle_id,
                        "export_path": str(ep),
                        "bundle_start_line": b_start,
                        "bundle_end_line": b_end,
                        "line_count": len(part_lines),
                    })
                if stitched_lines:
                    return stitched_lines, sources, part_segments

            # 2d. Fallback to in-memory multipart_bundle_state.exported_parts (ONLY matching bundle_id!)
            exported_parts = state.multipart_bundle_state.get("exported_parts", [])
            if len(exported_parts) > 1 and (
                not bundle_id
                or str(state.multipart_bundle_state.get("bundle_id") or "") == bundle_id
            ):
                stitched_lines = []
                sources = []
                part_segments = []
                sorted_parts = sorted(exported_parts, key=lambda r: (r.get("part_number") or 999, r.get("file_name") or ""))
                total_p = len(sorted_parts)
                for idx_p, part in enumerate(sorted_parts, start=1):
                    if part.get("is_map_file") or is_markdown_map_filename(str(part.get("file_name") or "")):
                        continue
                    ep = Path(part.get("export_path", ""))
                    if ep.exists() and ep.is_file() and not is_markdown_map_filename(ep.name):
                        part_lines = ep.read_text(encoding="utf-8-sig", errors="replace").splitlines()
                        b_start = len(stitched_lines) + 1
                        stitched_lines.extend(part_lines)
                        b_end = len(stitched_lines)
                        sources.append(ep.name)
                        pn = int(part.get("part_number") or idx_p)
                        sib = siblings_by_part.get(pn) or {}
                        part_segments.append({
                            "part_number": pn,
                            "total_parts": int(part.get("total_parts") or total_p),
                            "part_name": str(part.get("file_name") or ep.name),
                            "project_id": str(part.get("project_id") or sib.get("id") or project_id or ""),
                            "bundle_id": bundle_id,
                            "export_path": str(ep),
                            "bundle_start_line": b_start,
                            "bundle_end_line": b_end,
                            "line_count": len(part_lines),
                        })
                if stitched_lines:
                    return stitched_lines, sources, part_segments

        # Active in-memory state.document_lines (ONLY when it strictly belongs to the requested project_id!)
        active_db_proj = None
        try:
            active_db_proj = db.get_active_project()
        except Exception:
            active_db_proj = None
        active_db_pid = str((active_db_proj or {}).get("id") or state.get_current_project_id() or "")
        if state.document_lines and (not project_id or (active_db_pid and project_id == active_db_pid)):
            max_k = max(int(k) for k in state.document_lines.keys())
            lines = []
            for ln in range(1, max_k + 1):
                val = state.document_lines.get(ln, "")
                if isinstance(val, dict):
                    lines.append(str(val.get("text", "")))
                elif hasattr(val, "meta"):
                    lines.append(str(val))
                else:
                    lines.append(str(val))
            return lines, [f"state.document_lines (1..{max_k})"], []

        # SQLite document_lines for project_id
        project_exists_in_db = False
        if project_id:
            try:
                project_exists_in_db = db.get_project(project_id) is not None
            except Exception:
                project_exists_in_db = False
            db_lines = db.get_document_lines(project_id)
            if db_lines:
                max_k = max(int(k) for k in db_lines.keys())
                lines = [str((db_lines.get(ln) or {}).get("text", "")) for ln in range(1, max_k + 1)]
                return lines, [f"db.document_lines[{project_id}] (1..{max_k})"], []

        # Fallback to reproduced_Matrix_main.md ONLY when no concrete SQLite project was requested
        # (prevents stale/test markdown from leaking into newly created 0-line SQLite projects!)
        if not project_exists_in_db:
            fallback_md = Path(__file__).resolve().parents[2] / "storage" / "reproduced_Matrix_main.md"
            if fallback_md.exists():
                return fallback_md.read_text(encoding="utf-8-sig", errors="replace").splitlines(), [str(fallback_md)], []

        return [], [], []

    async def execute_core(self, blackboard: DagBlackboard) -> NodeExecutionResult:
        project_id = resolve_project_id(blackboard.project_id)
        blackboard.project_id = project_id
        cfg = blackboard.config or self.get_config()

        md_lines, sources, explicit_part_segments = await asyncio.to_thread(self._load_markdown_lines, blackboard, project_id)
        preloaded_frame_ranges = await asyncio.to_thread(_build_frame_range_index, project_id)
        frames_by_part, part_project_ids = await asyncio.to_thread(self._load_bundle_part_frames, explicit_part_segments, project_id)

        # Load consolidated `_map.md`-hydrated Directory Structure directly from SQLite (no legacy inline tree parsing)
        def _load_db_directory_tree() -> Dict[str, Any]:
            target_pids: List[str] = list(part_project_ids) if part_project_ids else ([project_id] if project_id else [])
            merged_dirs: List[Any] = []
            merged_files: List[Dict[str, Any]] = []
            merged_ranges: List[Dict[str, Any]] = []
            raw_chunks: List[str] = []
            seen_dirs = set()
            seen_files = set()
            for pid in target_pids:
                try:
                    rec = db.get_project(pid)
                except Exception:
                    rec = None
                ds = (rec or {}).get("directory_structure") if isinstance((rec or {}).get("directory_structure"), dict) else {}
                if not ds:
                    continue
                for d in (ds.get("directories") or []):
                    if isinstance(d, dict):
                        dp = str(d.get("path") or "").strip()
                        if dp and dp not in seen_dirs:
                            seen_dirs.add(dp)
                            merged_dirs.append(dict(d))
                        for df in (d.get("files") or []):
                            if isinstance(df, dict):
                                csi = df.get("code_scan_index") if isinstance(df.get("code_scan_index"), dict) else {}
                                fp = str(csi.get("path") or df.get("path") or df.get("name") or "").strip()
                                if fp and fp not in seen_files:
                                    seen_files.add(fp)
                                    merged_files.append(dict(df))
                    else:
                        ds_str = str(d).strip()
                        if ds_str and ds_str not in seen_dirs:
                            seen_dirs.add(ds_str)
                            merged_dirs.append(ds_str)
                for f in (ds.get("files") or []):
                    if isinstance(f, dict):
                        fpath = str(f.get("path") or f.get("name") or "").strip()
                        if fpath and fpath not in seen_files:
                            seen_files.add(fpath)
                            merged_files.append(dict(f))
                raw_fr = ds.get("file_ranges")
                if isinstance(raw_fr, list):
                    for rv in raw_fr:
                        if isinstance(rv, dict):
                            merged_ranges.append(dict(rv))
                elif isinstance(raw_fr, dict):
                    for rk, rv in raw_fr.items():
                        if isinstance(rv, dict):
                            merged_ranges.append({"path": rk, **rv})
                rt = str(ds.get("raw_tree") or "").strip()
                if rt:
                    raw_chunks.append(rt)
            return {
                "has_directory_structure": bool(merged_dirs or merged_files or merged_ranges or raw_chunks),
                "directories": merged_dirs,
                "files": merged_files,
                "file_ranges": merged_ranges,
                "entries": [str(r.get("normalized_path") or r.get("path") or r.get("short_name") or "") for r in merged_ranges if r],
                "file_count": len(merged_ranges) or len(merged_files),
                "raw_tree": "\n".join(raw_chunks),
                "source": "bundle_map",
            }
        dir_tree = await asyncio.to_thread(_load_db_directory_tree)

        total_md_lines = len(md_lines)
        # Skip expensive synchronous per-tag PNG re-OCR during initial multi-part stitched pass when tags are already complete
        use_tag_heal = bool(cfg.get("self_heal_corrupted_tags", True)) and len(explicit_part_segments) <= 1
        verify_res = await asyncio.to_thread(
            verify_codescan_file_markers_and_metrics,
            md_lines,
            project_id,
            use_tag_heal,
            len(explicit_part_segments) <= 1,
            preloaded_frame_ranges,
            None,
            False,
            explicit_part_segments,
            True,
        )

        vfs_files = verify_res["vfs_files"]
        repaired_tags = verify_res["repaired_tags"]
        line_count_mismatches = verify_res["line_count_mismatches"]
        size_mismatches = verify_res["size_mismatches"]
        chars_mismatches = verify_res["chars_mismatches"]
        metric_mismatches = verify_res["metric_mismatches"]
        markers_summary = verify_res["markers_summary"]
        distinct_metrics_summary = verify_res["distinct_metrics_summary"]
        part_header_metadata = verify_res.get("part_header_metadata", {})
        hierarchical_progress = verify_res.get("hierarchical_progress", {})
        ocr_steering_guide = verify_res.get("ocr_steering_guide", {})

        # Pre-compile OCR validation, hierarchical Part->File->Line<->Gutter map, auto-substitutions, diff, attribute audit & dual scoring
        from services.ocr_post_processor import (
            run_pre_compile_ocr_post_process,
            serialize_pre_compile_report_public,
        )
        post_res = await asyncio.to_thread(
            run_pre_compile_ocr_post_process,
            vfs_files,
            md_lines,
            dir_tree,
            explicit_part_segments,
            part_header_metadata,
            markers_summary,
            distinct_metrics_summary,
            getattr(state, "document_lines", {}),
            getattr(state, "captured_frames", {}),
            project_id,
            bool(cfg.get("enable_pre_compile_autofix", True)),
            bool(cfg.get("enable_filename_normalization", True)),
            bool(cfg.get("enable_col0_audit", True)),
            frames_by_part,
            part_project_ids,
        )
        vfs_files = post_res["vfs_files"]
        hierarchical_line_map = post_res["hierarchical_line_map"]
        pre_compile_report = post_res["pre_compile_report"]
        diff_files = post_res["diff_files"]
        filename_repairs = post_res["filename_repairs"]
        structural_anomalies = post_res["structural_anomalies"]
        ocr_and_correction_scores = post_res["ocr_and_correction_scores"]
        bundle_attribute_audit = post_res["bundle_attribute_audit"]

        # Two-way master sync (G5 read-through hydration): inject auto-skipped master files
        # directly from `master_disk_path` AFTER OCR post-processing so verified master files
        # are never altered by OCR auto-fixers and are present in the combined VFS for AST/Sandbox.
        master_hydration_summary: Dict[str, Any] = {"hydrated_count": 0, "total_master_hydrated_in_vfs": 0, "hydrated_files": []}
        try:
            from services.master_registry_service import hydrate_master_files_into_vfs
            vfs_files, master_hydration_summary = await asyncio.to_thread(
                hydrate_master_files_into_vfs,
                vfs_files,
                project_id=project_id,
                part_project_ids=part_project_ids,
            )
        except Exception as mh_err:
            print(f"[MarkdownTagParserNode] master hydration note: {mh_err}")

        if repaired_tags:
            try:
                await asyncio.to_thread(state.save_persisted_state)
            except Exception:
                pass

        blackboard.metadata["vfs_files"] = vfs_files
        blackboard.metadata["master_hydration_summary"] = master_hydration_summary
        blackboard.metadata["directory_tree"] = dir_tree
        blackboard.metadata["repaired_tags"] = repaired_tags
        blackboard.metadata["line_count_mismatches"] = line_count_mismatches
        blackboard.metadata["size_mismatches"] = size_mismatches
        blackboard.metadata["chars_mismatches"] = chars_mismatches
        blackboard.metadata["metric_mismatches"] = metric_mismatches
        blackboard.metadata["markers_summary"] = markers_summary
        blackboard.metadata["distinct_metrics_summary"] = distinct_metrics_summary
        process_accuracy = verify_res.get("process_accuracy", {})
        blackboard.metadata["part_header_metadata"] = part_header_metadata
        blackboard.metadata["hierarchical_progress"] = hierarchical_progress
        blackboard.metadata["ocr_steering_guide"] = ocr_steering_guide
        blackboard.metadata["process_accuracy"] = process_accuracy
        blackboard.metadata["hierarchical_line_map"] = hierarchical_line_map
        blackboard.metadata["pre_compile_report"] = pre_compile_report
        blackboard.metadata["diff_files"] = diff_files
        blackboard.metadata["filename_repairs"] = filename_repairs
        blackboard.metadata["structural_anomalies"] = structural_anomalies
        blackboard.metadata["ocr_and_correction_scores"] = ocr_and_correction_scores
        blackboard.metadata["bundle_attribute_audit"] = bundle_attribute_audit
        blackboard.metadata["frames_by_part"] = frames_by_part
        blackboard.metadata["part_project_ids"] = part_project_ids
        blackboard.metadata["stitched_md_lines"] = md_lines

        slim_scores = (
            {k: v for k, v in ocr_and_correction_scores.items() if k != "per_file_scores"}
            if isinstance(ocr_and_correction_scores, dict)
            else {}
        )
        compact_markers_summary = {
            k: (v[:50] if k in ("unclosed_start_markers", "orphan_end_markers") and isinstance(v, list) else v)
            for k, v in markers_summary.items()
            if k not in ("start_markers", "end_markers")
        }

        # When running a multi-part stitched bundle parse in G5 (`len(explicit_part_segments) > 1`),
        # store bundle-wide metadata under `bundle_*` keys instead of clobbering the active single-part
        # `part_header_metadata` / `ocr_steering_guide` (which otherwise pollutes single-part telemetry
        # with cross-part totals like `346/16 files`).
        is_multipart_stitched_parse = len(explicit_part_segments) > 1
        if hasattr(state, "latest_telemetry"):
            state.latest_telemetry["codescan_hierarchy"] = hierarchical_progress
            state.latest_telemetry["process_accuracy"] = process_accuracy
            state.latest_telemetry["ocr_and_correction_scores"] = slim_scores
            state.latest_telemetry["master_hydration_summary"] = master_hydration_summary
            if is_multipart_stitched_parse:
                state.latest_telemetry["bundle_part_header_metadata"] = part_header_metadata
                state.latest_telemetry["bundle_ocr_steering_guide"] = ocr_steering_guide
            else:
                state.latest_telemetry["part_header_metadata"] = part_header_metadata
                state.latest_telemetry["ocr_steering_guide"] = ocr_steering_guide
        if hasattr(state, "orchestration_state"):
            state.orchestration_state["codescan_hierarchy"] = hierarchical_progress
            state.orchestration_state["process_accuracy"] = process_accuracy
            state.orchestration_state["ocr_and_correction_scores"] = slim_scores
            if is_multipart_stitched_parse:
                state.orchestration_state["bundle_part_header_metadata"] = part_header_metadata
                state.orchestration_state["bundle_ocr_steering_guide"] = ocr_steering_guide
            else:
                state.orchestration_state["part_header_metadata"] = part_header_metadata
                state.orchestration_state["ocr_steering_guide"] = ocr_steering_guide
        if hasattr(state, "sync_codescan_verification_to_trace") and not is_multipart_stitched_parse:
            try:
                await asyncio.to_thread(state.sync_codescan_verification_to_trace, verify_res, True)
            except Exception:
                pass

        # Persist in state.analyzer_workspaces
        if not hasattr(state, "analyzer_workspaces"):
            state.analyzer_workspaces = {}
        ws_entry = state.analyzer_workspaces.setdefault(project_id, {})
        ws_entry.update({
            "project_id": project_id,
            "sources": sources,
            "directory_tree": dir_tree,
            "vfs_files": vfs_files,
            "repaired_tags": repaired_tags,
            "line_count_mismatches": line_count_mismatches,
            "size_mismatches": size_mismatches,
            "chars_mismatches": chars_mismatches,
            "metric_mismatches": metric_mismatches,
            "markers_summary": markers_summary,
            "distinct_metrics_summary": distinct_metrics_summary,
            "part_header_metadata": part_header_metadata,
            "hierarchical_progress": hierarchical_progress,
            "ocr_steering_guide": ocr_steering_guide,
            "hierarchical_line_map": hierarchical_line_map,
            "line_to_frame_map": hierarchical_line_map,
            "pre_compile_report": pre_compile_report,
            "diff_files": diff_files,
            "filename_repairs": filename_repairs,
            "structural_anomalies": structural_anomalies,
            "ocr_and_correction_scores": ocr_and_correction_scores,
            "bundle_attribute_audit": bundle_attribute_audit,
            "master_hydration_summary": master_hydration_summary,
            "_frames_by_part": frames_by_part,
            "_part_project_ids": part_project_ids,
            "_stitched_md_lines": md_lines,
            "parsed_at": datetime.now().isoformat(),
            "_vfs_dirty": True,
        })
        if project_id:
            try:
                await asyncio.to_thread(db.save_vfs_files, project_id, vfs_files)
                ws_entry["_vfs_dirty"] = False
            except Exception:
                pass

        public_pre_compile = serialize_pre_compile_report_public(pre_compile_report)
        summary_data = {
            "project_id": project_id,
            "sources": sources,
            "total_markdown_lines": total_md_lines,
            "vfs_files_count": len(vfs_files),
            "directory_tree_entries_count": len(dir_tree.get("entries", [])),
            "repaired_tags_count": len(repaired_tags),
            "line_count_mismatches_count": len(line_count_mismatches),
            "size_mismatches_count": len(size_mismatches),
            "chars_mismatches_count": len(chars_mismatches),
            "metric_mismatches_count": len(metric_mismatches),
            "markers_summary": markers_summary,
            "distinct_metrics_summary": distinct_metrics_summary,
            "part_header_metadata": part_header_metadata,
            "hierarchical_progress": hierarchical_progress,
            "ocr_steering_guide": ocr_steering_guide,
            "repaired_tags": repaired_tags,
            "line_count_mismatches": line_count_mismatches,
            "size_mismatches": size_mismatches,
            "chars_mismatches": chars_mismatches,
            "metric_mismatches": metric_mismatches,
            "vfs_files": vfs_files,
            "master_hydration_summary": master_hydration_summary,
            "pre_compile_report": public_pre_compile,
            "filename_repairs": filename_repairs,
            "structural_anomalies": structural_anomalies,
            "ocr_and_correction_scores": ocr_and_correction_scores,
            "hierarchical_line_map_bundle": hierarchical_line_map.get("bundle", {}),
        }

        fixes_applied = int(pre_compile_report.get("total_fixes_applied", 0) or 0)
        raw_ocr_pct = float(ocr_and_correction_scores.get("raw_ocr_score_pct", 100.0) or 0.0)
        fix_score_pct = float(ocr_and_correction_scores.get("correction_score_pct", 100.0) or 0.0)

        if self.id in state.dag_state.get("nodes", {}):
            state.dag_state["nodes"][self.id].update({
                "status": "completed",
                "vfs_files_count": len(vfs_files),
                "repaired_tags_count": len(repaired_tags),
                "line_count_mismatches_count": len(line_count_mismatches),
                "size_mismatches_count": len(size_mismatches),
                "chars_mismatches_count": len(chars_mismatches),
                "pre_compile_fixes_count": fixes_applied,
                "filename_repairs_count": len(filename_repairs),
                "col0_risk_lines_count": pre_compile_report.get("col0_risk_lines_count", 0),
                "ocr_and_correction_scores": slim_scores,
                "markers_summary": compact_markers_summary,
                "distinct_metrics_summary": distinct_metrics_summary,
                "part_header_metadata": part_header_metadata,
                "hierarchical_progress": hierarchical_progress,
                "ocr_steering_guide": ocr_steering_guide,
                "master_hydration_summary": master_hydration_summary,
                "evaluator": "VFS Tag, Hierarchical Lineage & Pre-Compile OCR Auto-Resolver",
                "healing_step": (
                    f"Auto-fixed {fixes_applied} OCR issue(s)"
                    + (f" · {len(filename_repairs)} filename(s)" if filename_repairs else "")
                    + (f" · {len(repaired_tags)} tag(s)" if repaired_tags else "")
                ) if (fixes_applied or filename_repairs or repaired_tags) else None,
                "telemetry_insight": (
                    f"{len(vfs_files)} files (START {markers_summary['total_start_markers']}/END {markers_summary['total_end_markers']}"
                    + (
                        f" · {master_hydration_summary['hydrated_count']} master reused"
                        if master_hydration_summary.get("hydrated_count", 0) > 0
                        else ""
                    )
                    + f") · {fixes_applied} fixes · OCR {raw_ocr_pct:.1f}% / Fix {fix_score_pct:.1f}%"
                ),
                "error": None,
            })

        return NodeExecutionResult(
            status="success",
            node_id=self.id,
            message=(
                f"Parsed {len(vfs_files)} VFS file(s) · {fixes_applied} pre-compile fix(es) · "
                f"OCR {raw_ocr_pct:.1f}% / Correction {fix_score_pct:.1f}%"
            ),
            data=summary_data,
        )

