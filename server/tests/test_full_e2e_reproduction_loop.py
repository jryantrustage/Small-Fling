"""
Comprehensive regression & E2E invariants test suite for 100% map-driven OCR reproduction,
per-file-type OCR tuning, real Node TS AST validation, and G4 -> G5 writeback.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest

SERVER_DIR = Path(__file__).resolve().parents[1]
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

from dag_nodes.markdown_tag_parser_node import verify_codescan_file_markers_and_metrics
from ocr_engine import join_wrapped_row_slices
from services.bundle_map_parser import _load_matching_snapshot_json
from services.file_type_ocr_tuner import (
    apply_filetype_tuning_rules,
    exact_lf_crlf_match,
    get_ocr_tuning_for_file,
    reconcile_whitespace_encoding_with_map,
    validate_file_syntax_for_tuning,
)
from services.map_ocr_engine import _erase_blinking_caret_inplace
from services.ocr_post_processor import build_bundle_attribute_audit
from services.part_fast_ocr_engine import decode_extended_code_glyphs


def test_exact_eol_and_utf8_unified_across_parser_and_audit():
    """Trailing LF/CRLF EOF newlines and UTF-8 multi-byte comments match 100% across Node 10 & Bundle Audit."""
    code_lines = [
        "// Rule comment \u2014 keep em-dash",
        "export const x = 1;",
    ]
    body = "\n".join(code_lines)
    exp_bytes_crlf_eof = len(body.replace("\n", "\r\n").encode("utf-8")) + 2
    # Simulate _map.md defaulting expected_chars == expected_bytes while UTF-8 em-dash adds +2 bytes
    md_lines = [
        "### 1. `src/sample.ts`",
        "",
        f'<!-- CODESCAN_FILE_START path="src/sample.ts" type=".ts" size="{exp_bytes_crlf_eof}" lines="2" chars="{exp_bytes_crlf_eof}" startLine="3" endLine="8" -->',
        "```typescript",
        *code_lines,
        "```",
        "<!-- CODESCAN_FILE_END -->",
    ]
    ver = verify_codescan_file_markers_and_metrics(md_lines, project_id=None, self_heal=False, recover_wrapped_from_png=False)
    vfs = ver["vfs_files"]
    assert len(vfs) == 1
    assert vfs[0]["size_matches"] is True
    assert vfs[0]["chars_matches"] is True
    assert vfs[0]["lines_matches"] is True
    assert vfs[0]["all_metrics_match"] is True

    audit = build_bundle_attribute_audit(vfs, ver["markers_summary"], {"total_project_files": 1}, {"diagnostics": []})
    assert audit["all_attributes_exact_100pct"] is True
    assert audit["files_needing_correction_count"] == 0


def test_blinking_monochrome_grey_caret_erased_without_touching_colored_code():
    """2px-wide monochrome grey (#ADADAD) Teams blinking caret at col-0 is erased cleanly."""
    bg = np.array([31, 31, 31], dtype=np.uint8)
    body = np.full((32, 120, 3), bg, dtype=np.uint8)
    # Draw 2px grey blinking caret at x=8..9, y=4..27 (24px tall)
    body[4:28, 8:10] = [173, 173, 173]
    # Draw orange syntax-highlighted code at x=30..60
    body[10:22, 30:60] = [82, 113, 173]

    erased = _erase_blinking_caret_inplace(body, bg.astype(np.float64), scale_y=1.0)
    assert erased >= 1
    # Caret pixels restored to background
    assert int(np.max(np.abs(body[4:28, 8:10].astype(int) - 31))) == 0
    # Colored code pixels completely untouched
    assert body[15, 45].tolist() == [82, 113, 173]


def test_geometric_glyph_decoder_never_misclassifies_lowercase_letters_as_gt():
    """Short lowercase identifiers like `res` or `n,` must return '' so RapidOCR recognizes them."""
    # Construct a solid 9x11 lowercase-letter-shaped mask (`r`, `e`, `s` or `n`)
    fg = np.zeros((27, 36), dtype=bool)
    fg[9:20, 2:10] = True
    fg[9:20, 14:22] = True
    fg[9:20, 26:34] = True
    decoded = decode_extended_code_glyphs(fg, char_pitch_x=11.51)
    assert ">" not in decoded
    assert decoded == ""


def test_typescript_systematic_ocr_rules_and_real_node_ast():
    """All 11 systematic TS/JS OCR patterns repair cleanly and pass real Node TS AST validation."""
    cfg = get_ocr_tuning_for_file("src/routers/sample.router.ts", ".ts")
    raw_lines = [
        "**",
        "/**",
        " * Router comment",
        " */",
        "import {",
        "  Router,",
        "  type Response.",
        "} from 'express':",
        "import type { Foo } from *#src/types.ts';",
        "const  ={",
        "  GET: '/get',",
        "  EMPTY: '*,",
        "  PATH: Paths.Health.Info.PATH.",
        "} as const;",
        "export type Sample = {",
        "  id: string; 1/ @PK",
        "  name?: string: // inline note",
        "  code: string.",
        "  items: Foo[l:",
        "I payload: string[];",
        "};",
        "export function helper(a: string | number I boolean, d = new Date(): string {",
        "  // ok",
        "  /I Leading comment",
        "  Il Prose comment line",
        "  const router = Router();",
        "  router.get(P.GET, async (-, res) => {",
        "    const msg = `val=${pp(a}`;",
        "    res.status(HttpStatusCodes.0K).json(msg);",
        "  }];",
        "  return `${a}`;",
        "}",
    ]
    repaired, fixes = apply_filetype_tuning_rules(
        raw_lines, list(range(1, len(raw_lines) + 1)), cfg, full_path="src/routers/sample.router.ts", ext=".ts"
    )
    assert len(fixes) >= 12
    assert repaired[0] == ""  # row-bleed `**` before `/**` blanked
    assert repaired[6] == "  type Response,"
    assert repaired[7] == "} from 'express';"
    assert repaired[8] == "import type { Foo } from '#src/types.ts';"
    assert repaired[9] == "const P = {"
    assert repaired[11] == "  EMPTY: '',"
    assert repaired[12] == "  PATH: Paths.Health.Info.PATH,"
    assert repaired[15] == "  id: string; // @PK"
    assert repaired[16] == "  name?: string; // inline note"
    assert repaired[17] == "  code: string;"
    assert repaired[18] == "  items: Foo[];"
    assert repaired[19] == "  payload: string[];"
    assert repaired[21] == "export function helper(a: string | number | boolean, d = new Date()): string {"
    assert repaired[23] == "  // Leading comment"
    assert repaired[24] == "  // Prose comment line"
    assert repaired[26] == "  router.get(P.GET, async (_, res) => {"
    assert repaired[27] == "    const msg = `val=${pp(a)}`;"
    assert repaired[28] == "    res.status(HttpStatusCodes.OK).json(msg);"
    assert repaired[29] == "  });"

    syn_ok, syn_err, _ = validate_file_syntax_for_tuning("\n".join(repaired), cfg, ext=".ts")
    assert syn_ok is True, f"Expected real Node TS AST pass, got: {syn_err}"


def test_join_wrapped_row_slices_preserves_indent_and_arrow_space():
    joined = join_wrapped_row_slices([
        "      format: (contractNumber: string) =>",
        "`${ORGANIZATION_BASE}/organization/${pp(contractNumber)}`",
    ])
    assert joined == "      format: (contractNumber: string) => `${ORGANIZATION_BASE}/organization/${pp(contractNumber)}`"


def test_whitespace_tab_recovery_supports_crlf_eof():
    cfg = get_ocr_tuning_for_file("src/Paths.ts", ".ts")
    lines = [
        "const P = {",
        "  a: {",
        "      x: 1,",
        "      y: 2,",
        "      z: 3,",
        "  },",
        "};",
    ]
    # Original file had 3 literal tabs (`  \t` instead of `      `) + CRLF + trailing CRLF (+2)
    tab_body = "\r\n".join([
        "const P = {",
        "  a: {",
        "  \tx: 1,",
        "  \ty: 2,",
        "  \tz: 3,",
        "  },",
        "};",
    ]) + "\r\n"
    mf = {"expected_lines": len(lines), "expected_bytes": len(tab_body.encode("utf-8"))}
    out_lines, ws_fixes = reconcile_whitespace_encoding_with_map(
        lines, list(range(1, len(lines) + 1)), mf, cfg, ext=".ts"
    )
    assert len(ws_fixes) == 3
    out_body = "\n".join(out_lines)
    ok, _, delta, _ = exact_lf_crlf_match(
        mf["expected_bytes"],
        len(out_body.encode("utf-8")),
        len(out_body.replace("\n", "\r\n").encode("utf-8")),
    )
    assert ok is True and delta == 0


def test_load_bundle_map_snapshot_prefers_audited_over_empty_alias(tmp_path, monkeypatch):
    monkeypatch.setattr("services.bundle_map_parser.get_bundle_maps_dir", lambda: tmp_path)
    (tmp_path / "bundle_mockadapter_develop_map.json").write_text(
        json.dumps({"bundle_id": "bundle_mockadapter_develop", "bundle_name": "MockAdapter_develop", "parts": []}),
        encoding="utf-8",
    )
    (tmp_path / "bundle_mockadapter_map.json").write_text(
        json.dumps({
            "bundle_id": "bundle_mockadapter",
            "bundle_name": "MockAdapter",
            "parts": [{"part_number": 1, "files_in_part": 69}],
            "totals": {"total_project_files": 69},
            "audit": {"passed": True},
        }),
        encoding="utf-8",
    )
    data, path_str = _load_matching_snapshot_json("bundle_mockadapter_develop", "MockAdapter_develop")
    assert data is not None
    assert data["bundle_id"] == "bundle_mockadapter"
    assert "bundle_mockadapter_map.json" in path_str


def test_wrapped_line_stitch_preserves_indent_spaces_and_dedups_short_tail():
    """Single-frame wrapped lines preserve leading indent & word-wrap spacing; multi-frame tails never duplicate."""
    from services.wrap_gutter_stamp_service import stitch_wrapped_page_chunks

    single_txt = '    "install:clean": "node -e \\"fs.rmSync(\'a\'); fs.rmSync(\'b\')\\" && npm i",'
    out1, _ = stitch_wrapped_page_chunks([{
        "frame_id": "f1",
        "text": single_txt,
        "visual_rows": [
            '    "install:clean": "node -e \\"fs.rmSync(\'a\');',
            'fs.rmSync(\'b\')\\" && npm i",',
        ],
        "is_root_chunk": True,
        "page_index": 1,
        "order_idx": 0,
    }])
    assert out1 == single_txt

    # Leading wrapped continuation `care?",` already at tail of chunk 0 must NOT duplicate!
    root_json = '            "description": "Are you advised to receive hospice care?",'
    out2, _ = stitch_wrapped_page_chunks([
        {"frame_id": "f1", "text": root_json, "visual_rows": ['            "description": "Are you advised to receive hospice', 'care?",'], "is_root_chunk": True, "page_index": 1, "order_idx": 0},
        {"frame_id": "f2", "text": 'care?",', "visual_rows": None, "is_root_chunk": False, "page_index": 2, "order_idx": 1},
    ])
    assert out2 == root_json


def test_specialist_tuner_fixes_from_space_nested_generic_semver_and_yaml():
    cfg_ts = get_ocr_tuning_for_file("src/services/LifeService.ts", ".ts")
    ts_in = [
        "import { Foo } from'#src/entities/Foo.ts';",
        "const r = readResponse<GeneralResponse<Foo>(DIR, 'a.json');",
        "function f(flag?:boolean) { return flag; }",
        '      "indent": O.',
    ]
    ts_out, _ = apply_filetype_tuning_rules(ts_in, [1, 2, 3, 4], cfg_ts, full_path="src/services/LifeService.ts", ext=".ts")
    assert ts_out[0] == "import { Foo } from '#src/entities/Foo.ts';"
    assert ts_out[1] == "const r = readResponse<GeneralResponse<Foo>>(DIR, 'a.json');"
    assert ts_out[2] == "function f(flag?: boolean) { return flag; }"
    assert ts_out[3] == '      "indent": 0,'

    cfg_json = get_ocr_tuning_for_file("package.json", ".json")
    j_in = [
        "{",
        '  "node": "^22.18.0 |↓ ^24.0.0 || >=26.0.0",',
        '  "typescript-eslint": "A8.71.1"',
        "}",
    ]
    j_out, _ = apply_filetype_tuning_rules(j_in, [1, 2, 3, 4], cfg_json, full_path="package.json", ext=".json")
    assert j_out[1] == '  "node": "^22.18.0 || ^24.0.0 || >=26.0.0",'
    assert j_out[2] == '  "typescript-eslint": "^8.71.1"'

    cfg_yml = get_ocr_tuning_for_file("pipelines/stageBuild.yml", ".yml")
    y_in = [
        "          inputs:.",
        '            echo "##vso[task.setvariable Variable=NPM_CONFIG_USERCONFIGJ$(Agent.TempDirectory)/a"',
    ]
    y_out, _ = apply_filetype_tuning_rules(y_in, [1, 2], cfg_yml, full_path="pipelines/stageBuild.yml", ext=".yml")
    assert y_out[0] == "          inputs:"
    assert y_out[1] == '            echo "##vso[task.setvariable Variable=NPM_CONFIG_USERCONFIG]$(Agent.TempDirectory)/a"'

