"""
`_map.md`-Driven File-Type Swarm Router & Reproduction Value Triage Alert Service
(`server/services/file_value_triage_service.py`).

Uses the parsed `_map.md` JSON (`bundle_maps`, `map_parts`, `map_files`, `codescan_index`)
— and optional sampled OCR content — to:

  1. Assign every file to its most effective specialized **File-Type Swarm Profile**
     (`structured_json`, `typescript_js`, `indent_sensitive_config`, `shell_devops`,
     `stylesheet`, `markup_vector`, `sql_schema`, `markdown_docs`, `dotfile_env_plain`,
     `binary_or_non_text`) so the File Verification Agent Swarm applies tailored OCR
     decoding, pixel verification, post-processing, and syntax validation per file type.
  2. Proactively identify and **alert the user** to any file type or content that may NOT
     be valuable or cost-effective to capture, replicate, and reproduce (e.g. binary assets,
     source maps `.map`, lockfiles `package-lock.json`, `dist/`/`build/` artifacts, minified
     bundles, generated manifests, massive Postman/OpenAPI JSON dumps, Jest `.snap` snapshots,
     heavy icon `.svg` coordinate blobs, oversized mock/fixture JSON payloads, and extreme
     single-line word-wrapped files) — estimating exact pages, lines, bytes, and minutes saved
     if skipped via `part_skip_service`.
"""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# ---------------------------------------------------------------------------
# File-Type -> Specialized Swarm Profile Registry
# ---------------------------------------------------------------------------

BINARY_NON_TEXT_EXTS = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".bmp", ".tiff", ".tif", ".avif",
    ".woff", ".woff2", ".ttf", ".otf", ".eot",
    ".pdf", ".zip", ".gz", ".tgz", ".tar", ".bz2", ".xz", ".7z", ".rar",
    ".exe", ".dll", ".so", ".dylib", ".wasm", ".bin", ".dat",
    ".mp3", ".wav", ".ogg", ".mp4", ".webm", ".mov", ".avi",
    ".sqlite", ".sqlite3", ".db", ".p12", ".pfx", ".jks", ".jar", ".class", ".pyc", ".pyd",
    ".xls", ".xlsx", ".doc", ".docx", ".ppt", ".pptx",
}

LOCKFILE_NAMES = {
    "package-lock.json",
    "npm-shrinkwrap.json",
    "yarn.lock",
    "pnpm-lock.yaml",
    "bun.lockb",
    "bun.lock",
    "poetry.lock",
    "pipfile.lock",
    "uv.lock",
    "cargo.lock",
    "composer.lock",
    "gemfile.lock",
    "go.sum",
    "packages.lock.json",
}

TRIVIAL_DOTFILES = {
    ".gitignore",
    ".prettierignore",
    ".eslintignore",
    ".dockerignore",
    ".npmignore",
    ".editorconfig",
    ".gitattributes",
}

BUILD_ARTIFACT_DIR_SEGMENTS = {
    "dist",
    "build",
    "out",
    ".next",
    ".nuxt",
    ".output",
    "coverage",
    ".nyc_output",
    ".cache",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    "target",
    "storybook-static",
}

_HASHED_BUNDLE_NAME_RE = re.compile(
    r"^(?:index|main|vendor|chunk|app|bundle|runtime|polyfills)[.-][A-Za-z0-9_-]{6,}\.(?:js|mjs|cjs|css)$",
    re.IGNORECASE,
)
_MINIFIED_NAME_RE = re.compile(r"\.(?:min|bundle|chunk)\.(?:js|mjs|cjs|css)$", re.IGNORECASE)
_GENERATED_PATH_RE = re.compile(
    r"(?:^|/)(?:generated|__generated__|codegen|auto[-_]?generated)(?:/|$)|\.(?:generated|gen|pb|g)\.[a-z0-9]+$",
    re.IGNORECASE,
)
_POSTMAN_OR_SWAGGER_RE = re.compile(
    r"(?:postman_collection|postman_environment|swagger|openapi)\.json$|(?:^|/)postman(?:/|$)",
    re.IGNORECASE,
)
_MOCK_FIXTURE_PATH_RE = re.compile(
    r"(?:^|/)(?:__mocks__|mocks?|fixtures?|mock[-_]?data|responses|test[-_]?data|stubs?)(?:/|$)|(?:^|[/_.-])(?:mock|fixture|stub|raw)[A-Za-z0-9_.-]*\.json$",
    re.IGNORECASE,
)
_GENERATED_CONTENT_HEADER_RE = re.compile(
    r"(?:@generated\b|auto[- ]?generated|do not edit|this file (?:was|is) automatically generated|eslint-disable.*generated)",
    re.IGNORECASE,
)
_BASE64_BLOB_RE = re.compile(r"(?:data:[a-z]+/[a-z0-9.+-]+;base64,[A-Za-z0-9+/=]{120,}|[A-Za-z0-9+/]{240,}={0,2})")
_SVG_HEAVY_PATH_RE = re.compile(r"""<path\b[^>]*\bd=["'][^"']{180,}["']""", re.IGNORECASE)

SWARM_PROFILES: Dict[str, Dict[str, Any]] = {
    "structured_json": {
        "profile_id": "structured_json",
        "label": "Structured JSON Agent",
        "extensions": [".json", ".jsonc", ".prettierrc", ".eslintrc", ".babelrc"],
        "validators": ["json_parse", "brace_balance", "colon_spacing", "exact_byte_delta"],
        "ocr_hints": [
            "enforce_json_colon_space",
            "verify_trailing_comma_vs_period",
            "decode_short_braces_brackets",
            "preserve_monospace_indent",
        ],
    },
    "typescript_js": {
        "profile_id": "typescript_js",
        "label": "TypeScript / JavaScript Agent",
        "extensions": [".ts", ".tsx", ".mts", ".cts", ".js", ".jsx", ".mjs", ".cjs"],
        "validators": ["brace_balance", "jsdoc_delimiters", "template_backticks", "exact_byte_delta"],
        "ocr_hints": [
            "decode_comment_banners",
            "decode_jsdoc_slash_star",
            "verify_backtick_vs_single_quote",
            "verify_union_pipe_vs_I",
            "verify_cap_height_case",
            "preserve_internal_spacing",
        ],
    },
    "indent_sensitive_config": {
        "profile_id": "indent_sensitive_config",
        "label": "YAML / Python Indentation Agent",
        "extensions": [".yml", ".yaml", ".py", ".pyi"],
        "validators": ["yaml_or_python_parse", "indent_grid_lock", "exact_byte_delta"],
        "ocr_hints": [
            "strict_monospace_indent_snap",
            "erase_col0_caret",
            "preserve_hash_comment_spacing",
        ],
    },
    "shell_devops": {
        "profile_id": "shell_devops",
        "label": "Shell / PowerShell / DevOps Agent",
        "extensions": [".ps1", ".pwsh", ".sh", ".bash", ".zsh", ".bat", ".cmd", ".dockerfile", ".makefile"],
        "validators": ["paren_vs_brace_balance", "sigil_preservation", "exact_byte_delta"],
        "ocr_hints": [
            "disambiguate_paren_vs_brace",
            "preserve_dollar_variables",
            "preserve_monospace_indent",
        ],
    },
    "stylesheet": {
        "profile_id": "stylesheet",
        "label": "CSS / SCSS Stylesheet Agent",
        "extensions": [".css", ".scss", ".sass", ".less"],
        "validators": ["brace_balance", "hex_color_integrity", "exact_byte_delta"],
        "ocr_hints": ["preserve_hex_colors", "verify_colon_semicolon", "decode_short_braces_brackets"],
    },
    "markup_vector": {
        "profile_id": "markup_vector",
        "label": "HTML / XML / SVG Markup Agent",
        "extensions": [".html", ".htm", ".xml", ".svg"],
        "validators": ["tag_balance", "attribute_quotes", "exact_byte_delta"],
        "ocr_hints": ["preserve_angle_brackets", "handle_long_wrapped_attributes"],
    },
    "sql_schema": {
        "profile_id": "sql_schema",
        "label": "SQL Query / DDL Agent",
        "extensions": [".sql"],
        "validators": ["sql_keyword_spacing", "quote_balance", "exact_byte_delta"],
        "ocr_hints": ["split_merged_sql_keywords", "preserve_single_quotes"],
    },
    "markdown_docs": {
        "profile_id": "markdown_docs",
        "label": "Markdown Documentation Agent",
        "extensions": [".md", ".markdown", ".mdx"],
        "validators": ["preserve_nested_fences", "exact_byte_delta"],
        "ocr_hints": ["never_strip_inner_fences", "preserve_markdown_headings"],
    },
    "dotfile_env_plain": {
        "profile_id": "dotfile_env_plain",
        "label": "Dotfile / Env / Plaintext Agent",
        "extensions": [
            ".env", ".ini", ".toml", ".cfg", ".conf", ".properties",
            ".gitignore", ".prettierignore", ".eslintignore", ".dockerignore",
            ".editorconfig", ".npmrc", ".yarnrc", ".txt", ".csv", ".tsv",
        ],
        "validators": ["verbatim_preservation", "exact_byte_delta"],
        "ocr_hints": ["skip_code_keyword_rewrites", "preserve_leading_dots_and_globs"],
    },
    "binary_or_non_text": {
        "profile_id": "binary_or_non_text",
        "label": "Non-Text / Binary Alert Agent",
        "extensions": sorted(BINARY_NON_TEXT_EXTS),
        "validators": ["non_reproducible_alert"],
        "ocr_hints": ["recommend_skip_binary"],
    },
}

_EXT_TO_PROFILE_ID: Dict[str, str] = {}
for _pid, _pmeta in SWARM_PROFILES.items():
    for _ext in _pmeta["extensions"]:
        _EXT_TO_PROFILE_ID[_ext] = _pid


_VALID_EXT_RE = re.compile(r"^\.[a-z0-9][a-z0-9_-]{0,14}$")


def normalize_file_extension(file_path: str = "", file_type: str = "") -> str:
    """
    Returns a clean lowercase file extension (e.g. `.ts`, `.json`), preferring the canonical
    suffix from `file_path` whenever `file_type` is missing or OCR-corrupted (e.g. `.,ts`).
    """
    clean_p = str(file_path or "").strip().replace("\\", "/")
    path_ext = Path(clean_p).suffix.lower() if clean_p else ""
    if path_ext and _VALID_EXT_RE.match(path_ext):
        return path_ext
    ft_raw = str(file_type or "").strip().lower()
    if ft_raw:
        # Strip OCR comma/punctuation noise between `.` and letters (e.g. `.,ts` -> `.ts`)
        ft_clean = re.sub(r"^[.,;:\s]+", ".", ft_raw)
        if not ft_clean.startswith("."):
            ft_clean = f".{ft_clean}"
        if _VALID_EXT_RE.match(ft_clean):
            return ft_clean
    return path_ext or ft_raw


def resolve_file_type_swarm_profile(
    file_path: str = "",
    file_type: str = "",
) -> Dict[str, Any]:
    """
    Resolves the most effective specialized Agent Swarm Profile for a file path / extension.
    """
    clean_p = str(file_path or "").strip().replace("\\", "/")
    name_low = Path(clean_p).name.lower() if clean_p else ""
    ext = normalize_file_extension(clean_p, file_type)

    if name_low in ("dockerfile", "makefile"):
        return dict(SWARM_PROFILES["shell_devops"])
    if name_low == ".env" or name_low.startswith(".env."):
        return dict(SWARM_PROFILES["dotfile_env_plain"])
    if name_low in (".prettierrc", ".eslintrc", ".babelrc"):
        return dict(SWARM_PROFILES["structured_json"])
    if name_low in TRIVIAL_DOTFILES or name_low in (".npmrc", ".yarnrc"):
        return dict(SWARM_PROFILES["dotfile_env_plain"])

    pid = _EXT_TO_PROFILE_ID.get(ext, "dotfile_env_plain")
    return dict(SWARM_PROFILES[pid])


def assess_file_reproduction_value(
    map_file: Dict[str, Any],
    *,
    content_sample: Optional[str] = None,
    bundle_svg_count: int = 0,
    avg_lines_per_page: float = 20.5,
    avg_seconds_per_page: float = 8.0,
) -> Dict[str, Any]:
    """
    Evaluates a single `_map.md` file entry (and optional OCR content sample) to determine:
      - `swarm_profile`: which specialized agent profile should verify it
      - `value_tier`: `'high' | 'medium' | 'low_value' | 'non_reproducible'`
      - `should_alert`: whether the user should be alerted about this file
      - `alert_category`: machine-readable category (e.g. `lockfile`, `source_map`, `binary_asset`,
        `minified_bundle`, `build_artifact`, `generated_code`, `postman_or_api_dump`,
        `test_snapshot`, `svg_icon_asset`, `large_mock_fixture`, `huge_single_line_wrap`, `embedded_base64_blob`)
      - `severity`: `'high' | 'medium' | 'info' | 'none'`
      - `recommended_action`: `'skip_recommended' | 'review' | 'keep'`
      - `reason`: plain-English explanation of why replicating/OCRing this file may have low ROI
      - `estimated_pages_saved`, `estimated_seconds_saved`
    """
    full_path = str(
        map_file.get("full_path")
        or map_file.get("normalized_path")
        or map_file.get("path")
        or map_file.get("name")
        or ""
    ).strip().replace("\\", "/")
    name = str(map_file.get("name") or (Path(full_path).name if full_path else "")).strip()
    name_low = name.lower()
    path_low = full_path.lower()
    ext = str(map_file.get("file_type") or map_file.get("type") or (Path(name).suffix.lower() if name else "")).strip().lower()
    if ext and not ext.startswith("."):
        ext = f".{ext}"

    exp_lines = int(map_file.get("expected_lines") or map_file.get("lines") or 0)
    exp_bytes = int(map_file.get("expected_bytes") or map_file.get("size") or map_file.get("bytes") or 0)
    exp_chars = int(map_file.get("expected_chars") or map_file.get("chars") or exp_bytes)
    start_ln = int(map_file.get("start_line") or map_file.get("startLine") or 0)
    end_ln = int(map_file.get("end_line") or map_file.get("endLine") or 0)
    md_span = max(exp_lines, (end_ln - start_ln + 1) if (start_ln > 0 and end_ln >= start_ln) else exp_lines)
    avg_cpl = round(float(exp_bytes) / float(max(1, exp_lines)), 1) if exp_lines > 0 else float(exp_bytes)

    profile = resolve_file_type_swarm_profile(full_path, ext)
    dir_parts = [seg.lower() for seg in full_path.split("/")[:-1] if seg]

    # Estimate capture + OCR cost if this file wraps heavily (each ~95 chars wraps onto a visual row in Teams 1280px)
    est_visual_rows = max(md_span, int(round(exp_bytes / 82.0))) if avg_cpl > 110 else md_span
    est_pages = max(1, int(round(est_visual_rows / max(10.0, avg_lines_per_page)))) if est_visual_rows > 0 else 0
    est_seconds = round(est_pages * avg_seconds_per_page, 1)

    value_tier = "high"
    alert_category = ""
    severity = "none"
    recommended_action = "keep"
    reasons: List[str] = []

    # 1. Binary / media / font / archive files -> non-reproducible via text OCR
    if ext in BINARY_NON_TEXT_EXTS:
        value_tier = "non_reproducible"
        alert_category = "binary_asset"
        severity = "high"
        recommended_action = "skip_recommended"
        reasons.append(f"Binary/media asset ({ext}, {exp_bytes:,}B) cannot be faithfully reproduced from text OCR.")

    # 2. Source maps (`.map` — e.g. 154 files / 1.79 MB in Matrix!)
    elif ext == ".map" or name_low.endswith((".js.map", ".css.map", ".mjs.map")):
        value_tier = "low_value"
        alert_category = "source_map"
        severity = "high"
        recommended_action = "skip_recommended"
        reasons.append(f"Generated source map ({exp_bytes:,}B, {exp_lines:,}L) — regenerated automatically by build tooling.")

    # 3. Dependency lockfiles (`package-lock.json`, `yarn.lock`, etc.)
    elif name_low in LOCKFILE_NAMES:
        value_tier = "low_value"
        alert_category = "lockfile"
        severity = "high"
        recommended_action = "skip_recommended"
        reasons.append(f"Auto-generated dependency lockfile ({name}, {exp_bytes:,}B, {exp_lines:,}L) — recreated by package manager.")

    # 4. Compiled / build output directories (`dist/`, `build/`, `coverage/`, etc.)
    elif any(seg in BUILD_ARTIFACT_DIR_SEGMENTS for seg in dir_parts):
        hit_dir = next(seg for seg in dir_parts if seg in BUILD_ARTIFACT_DIR_SEGMENTS)
        value_tier = "low_value"
        alert_category = "build_artifact"
        severity = "high"
        recommended_action = "skip_recommended"
        reasons.append(f"Compiled/build artifact under '{hit_dir}/' ({exp_bytes:,}B, {exp_lines:,}L) — derived from source.")

    # 5. Minified / hashed bundles (`*.min.js`, `index-Cu6Gfhzl.js`, or extreme single-line wall; SVGs handled in #9)
    elif _MINIFIED_NAME_RE.search(name_low) or _HASHED_BUNDLE_NAME_RE.match(name_low) or (ext != ".svg" and avg_cpl >= 240.0 and exp_bytes >= 3000):
        value_tier = "low_value"
        alert_category = "minified_bundle"
        severity = "high"
        recommended_action = "skip_recommended"
        reasons.append(
            f"Minified/bundled payload ({exp_bytes:,}B across {exp_lines:,}L, avg {avg_cpl:.0f} chars/line) — "
            f"heavy horizontal wrapping and minimal source value."
        )

    # 6. Postman collections & massive Swagger/OpenAPI JSON dumps (e.g. 1.26 MB!)
    elif _POSTMAN_OR_SWAGGER_RE.search(path_low) or (ext == ".json" and exp_bytes >= 80_000 and any(seg in ("docs", "doc", "postman", "swagger", "openapi") for seg in dir_parts)):
        value_tier = "low_value"
        alert_category = "postman_or_api_dump"
        severity = "high"
        recommended_action = "skip_recommended"
        reasons.append(f"Large machine-exported API/Postman JSON dump ({exp_bytes:,}B, {exp_lines:,}L) — high OCR cost, low source-code value.")

    # 7. Jest / Vitest snapshot files (`*.snap`)
    elif ext == ".snap" or "__snapshots__" in dir_parts:
        value_tier = "low_value"
        alert_category = "test_snapshot"
        severity = "medium"
        recommended_action = "skip_recommended"
        reasons.append(f"Auto-generated test snapshot ({exp_bytes:,}B, {exp_lines:,}L) — regenerated by test runner.")

    # 8. Auto-generated source/manifest files (path pattern or content header)
    elif _GENERATED_PATH_RE.search(path_low) or (content_sample and _GENERATED_CONTENT_HEADER_RE.search(content_sample[:1200])):
        value_tier = "low_value"
        alert_category = "generated_code"
        severity = "high" if exp_bytes >= 20_000 else "medium"
        recommended_action = "skip_recommended" if exp_bytes >= 20_000 else "review"
        reasons.append(f"Auto-generated file ({exp_bytes:,}B, {exp_lines:,}L) — likely regenerable from source definitions.")

    # 9. SVG vector icon assets (e.g. CommonUI's 66 `.svg` files with `<path d="M...">` blobs)
    elif ext == ".svg":
        heavy_svg = bool(
            exp_bytes >= 2048
            or avg_cpl >= 140.0
            or bundle_svg_count >= 10
            or (content_sample and _SVG_HEAVY_PATH_RE.search(content_sample))
        )
        value_tier = "low_value"
        alert_category = "svg_icon_asset"
        severity = "medium" if heavy_svg else "info"
        recommended_action = "skip_recommended" if (exp_bytes >= 4096 or avg_cpl >= 180.0) else "review"
        reasons.append(
            f"SVG vector graphic asset ({exp_bytes:,}B, {exp_lines:,}L, avg {avg_cpl:.0f} chars/line) — "
            f"coordinate path strings have high OCR wrap error rate and low code-logic value."
        )

    # 10. Oversized mock / test fixture / raw API response JSON payloads
    elif ext == ".json" and _MOCK_FIXTURE_PATH_RE.search(path_low) and (exp_bytes >= 10_000 or exp_lines >= 200):
        value_tier = "low_value"
        alert_category = "large_mock_fixture"
        severity = "high" if exp_bytes >= 50_000 else "medium"
        recommended_action = "skip_recommended" if exp_bytes >= 50_000 else "review"
        reasons.append(
            f"Large static mock/fixture JSON payload ({exp_bytes:,}B, {exp_lines:,}L) — "
            f"high capture/OCR time for static test data."
        )

    # 11. Any file with extreme single-line wrapping (`avg_cpl >= 180` and `bytes >= 2000`)
    elif avg_cpl >= 180.0 and exp_bytes >= 2000:
        value_tier = "low_value"
        alert_category = "huge_single_line_wrap"
        severity = "medium"
        recommended_action = "review"
        reasons.append(
            f"Extreme average line length ({avg_cpl:.0f} chars/line across {exp_lines:,}L / {exp_bytes:,}B) — "
            f"causes heavy multi-page word wrapping during capture & OCR."
        )

    # 12. Embedded base64 blobs discovered inside content sample
    elif content_sample and _BASE64_BLOB_RE.search(content_sample):
        value_tier = "non_reproducible"
        alert_category = "embedded_base64_blob"
        severity = "high"
        recommended_action = "review"
        reasons.append("Contains large embedded Base64 binary blob — single-char OCR noise corrupts encoded payload.")

    # 13. Trivial ignore / boilerplate files (medium tier, no intrusive alert)
    elif name_low in TRIVIAL_DOTFILES:
        value_tier = "medium"
        recommended_action = "keep"

    should_alert = value_tier in ("low_value", "non_reproducible")
    already_skipped = bool(
        map_file.get("skipped")
        or str(map_file.get("verification_status") or map_file.get("swarm_status") or "").lower() == "skipped"
    )

    return {
        "file_number": int(map_file.get("file_number") or map_file.get("#") or 0),
        "path": full_path,
        "name": name,
        "file_type": ext,
        "start_line": start_ln,
        "end_line": end_ln,
        "expected_lines": exp_lines,
        "expected_bytes": exp_bytes,
        "expected_chars": exp_chars,
        "avg_chars_per_line": avg_cpl,
        "swarm_profile": profile["profile_id"],
        "swarm_profile_label": profile["label"],
        "value_tier": value_tier,
        "should_alert": should_alert,
        "alert_category": alert_category,
        "severity": severity,
        "recommended_action": recommended_action,
        "reason": "; ".join(reasons),
        "estimated_pages_saved": est_pages if should_alert else 0,
        "estimated_seconds_saved": est_seconds if should_alert else 0.0,
        "already_skipped": already_skipped,
    }


def evaluate_files_value_triage(
    map_files: List[Dict[str, Any]],
    *,
    content_samples_by_path: Optional[Dict[str, str]] = None,
    bundle_id: str = "",
    project_id: str = "",
    part_index: int = 0,
) -> Dict[str, Any]:
    """
    Runs `_map.md` pre-capture / live reproduction value triage across an entire part or bundle.
    Produces actionable user alerts highlighting any file type or content that may not be
    valuable to replicate and reproduce, along with specialized swarm profile assignments.
    """
    samples = content_samples_by_path or {}
    svg_count = sum(
        1
        for mf in (map_files or [])
        if isinstance(mf, dict)
        and str(mf.get("file_type") or Path(str(mf.get("full_path") or mf.get("path") or mf.get("name") or "")).suffix).lower() == ".svg"
    )

    assessments: List[Dict[str, Any]] = []
    alerts: List[Dict[str, Any]] = []
    tier_counts: Counter[str] = Counter()
    category_counts: Counter[str] = Counter()
    profile_counts: Counter[str] = Counter()

    total_bytes = 0
    total_lines = 0
    flagged_bytes = 0
    flagged_lines = 0
    est_pages_saved = 0
    est_seconds_saved = 0.0

    for mf in (map_files or []):
        if not isinstance(mf, dict):
            continue
        fp_key = str(mf.get("normalized_path") or mf.get("full_path") or mf.get("path") or "").strip().replace("\\", "/")
        sample_txt = samples.get(fp_key) or samples.get(fp_key.lower())
        res = assess_file_reproduction_value(
            mf,
            content_sample=sample_txt,
            bundle_svg_count=svg_count,
        )
        assessments.append(res)
        tier_counts[res["value_tier"]] += 1
        profile_counts[res["swarm_profile"]] += 1
        total_bytes += int(res["expected_bytes"] or 0)
        total_lines += int(res["expected_lines"] or 0)
        if res["should_alert"]:
            alerts.append(res)
            category_counts[res["alert_category"]] += 1
            flagged_bytes += int(res["expected_bytes"] or 0)
            flagged_lines += int(res["expected_lines"] or 0)
            est_pages_saved += int(res["estimated_pages_saved"] or 0)
            est_seconds_saved += float(res["estimated_seconds_saved"] or 0.0)

    # Sort alerts: non_reproducible / high severity first, then largest byte footprint
    sev_rank = {"high": 0, "medium": 1, "info": 2, "none": 3}
    alerts.sort(key=lambda a: (sev_rank.get(a["severity"], 9), -int(a["expected_bytes"] or 0), int(a["file_number"] or 0)))

    skip_rec_cnt = sum(1 for a in alerts if a["recommended_action"] == "skip_recommended" and not a["already_skipped"])
    review_cnt = sum(1 for a in alerts if a["recommended_action"] == "review" and not a["already_skipped"])
    flagged_bytes_pct = round(100.0 * flagged_bytes / max(1, total_bytes), 1) if total_bytes > 0 else 0.0
    flagged_lines_pct = round(100.0 * flagged_lines / max(1, total_lines), 1) if total_lines > 0 else 0.0
    est_minutes_saved = round(est_seconds_saved / 60.0, 1)

    headline = ""
    if alerts:
        top_cats = ", ".join(f"{cnt} {cat.replace('_', ' ')}" for cat, cnt in category_counts.most_common(4))
        headline = (
            f"⚠️ {len(alerts)} low-value / non-reproducible file(s) detected ({top_cats}) — "
            f"{flagged_bytes / 1024.0:.1f} KB ({flagged_bytes_pct:.1f}% of bytes, ~{est_pages_saved} pages / ~{est_minutes_saved} min)"
        )

    return {
        "bundle_id": bundle_id,
        "project_id": project_id,
        "part_index": part_index,
        "has_alerts": len(alerts) > 0,
        "headline": headline,
        "summary": {
            "total_files": len(assessments),
            "high_value_files": int(tier_counts.get("high", 0)),
            "medium_value_files": int(tier_counts.get("medium", 0)),
            "low_value_files": int(tier_counts.get("low_value", 0)),
            "non_reproducible_files": int(tier_counts.get("non_reproducible", 0)),
            "flagged_count": len(alerts),
            "skip_recommended_count": skip_rec_cnt,
            "review_count": review_cnt,
            "flagged_bytes": flagged_bytes,
            "flagged_lines": flagged_lines,
            "total_bytes": total_bytes,
            "total_lines": total_lines,
            "flagged_bytes_pct": flagged_bytes_pct,
            "flagged_lines_pct": flagged_lines_pct,
            "estimated_pages_saved": est_pages_saved,
            "estimated_minutes_saved": est_minutes_saved,
            "category_counts": dict(category_counts),
            "swarm_profile_counts": dict(profile_counts),
        },
        "alerts": alerts,
        "assessments": assessments,
    }


def apply_recommended_value_triage_skips(
    *,
    project_id: Optional[str] = None,
    bundle_id: Optional[str] = None,
    part_number: int = 0,
    file_numbers: Optional[List[int]] = None,
    include_review: bool = False,
    session_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Applies user-approved skip flags for flagged low-value / non-reproducible files
    using `part_skip_service.set_file_skip_flag` so capture & OCR skip them cleanly!
    """
    from services.map_driven_workflow_service import ensure_project_map_files_seeded
    from services.part_skip_service import set_file_skip_flag

    bid = str(bundle_id or "").strip()
    pno = int(part_number or 0)
    map_files: List[Dict[str, Any]] = []
    if project_id:
        bid_r, pno_r, map_files = ensure_project_map_files_seeded(project_id, session_id=session_id)
        bid = bid or bid_r
        pno = pno or pno_r

    triage = evaluate_files_value_triage(
        map_files,
        bundle_id=bid,
        project_id=str(project_id or ""),
        part_index=pno,
    )
    allowed_fnums = {int(n) for n in file_numbers} if file_numbers else None
    skipped_applied: List[Dict[str, Any]] = []
    for alert in triage["alerts"]:
        fnum = int(alert["file_number"] or 0)
        if allowed_fnums is not None and fnum not in allowed_fnums:
            continue
        if allowed_fnums is None:
            if not include_review and alert["recommended_action"] != "skip_recommended":
                continue
        if alert["already_skipped"]:
            continue
        res = set_file_skip_flag(
            file_path=alert["path"],
            file_number=fnum,
            skipped=True,
            reason=f"[Value Triage: {alert['alert_category']}] {alert['reason']}",
            project_id=project_id,
            bundle_id=bid or None,
            part_number=pno,
        )
        if res.get("updated"):
            skipped_applied.append({
                "file_number": fnum,
                "path": alert["path"],
                "alert_category": alert["alert_category"],
                "reason": alert["reason"],
            })

    return {
        "status": "ok",
        "project_id": project_id or "",
        "bundle_id": bid,
        "part_number": pno,
        "skipped_count": len(skipped_applied),
        "skipped_files": skipped_applied,
        "triage": triage,
    }
