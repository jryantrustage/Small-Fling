"""
Regression unit tests for Rehydrate OCR, file-type tuning, wrap-page overlap stitching,
phantom EOF target guards, and Uvicorn per-logger queue isolation.
Pure in-memory tests — never touch production SQLite databases.
"""

import logging
import sys
from pathlib import Path

import numpy as np

SERVER_DIR = Path(__file__).resolve().parent
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

from services.file_type_ocr_tuner import (
    apply_filetype_tuning_rules,
    diagnose_file_mismatch_from_sandbox,
    get_ocr_tuning_for_file,
    validate_file_syntax_for_tuning,
)
from services.file_type_stitcher import verify_part_target_assurance
from services.file_verification_swarm import _extract_file_code_body
from services.wrap_gutter_stamp_service import find_wrapped_page_row_overlap, stitch_wrapped_page_chunks
from services.runtime_diagnostics import _PassthroughQueueHandler


def test_wrap_overlap_supports_11_plus_rows_and_bottom_edge_occluded_k1():
    # 1. 11-row overlap (previously missed when max_overlap was capped at 10)
    prev = [f"Row {i:02d} of the prescription drug record authorization paragraph text." for i in range(22)]
    nxt = prev[11:] + ["Final tail row 22 of the authorization text.',"]
    ov = find_wrapped_page_row_overlap(prev, nxt)
    assert ov["overlap_rows"] == 11

    stitched, meta = stitch_wrapped_page_chunks([
        {"frame_id": "f1", "visual_rows": prev, "page_index": 1, "is_root_chunk": True},
        {"frame_id": "f2", "visual_rows": nxt, "page_index": 2, "is_root_chunk": False},
    ])
    assert meta["total_overlap_rows_deduped"] == 11
    assert stitched.count("Row 15") == 1
    assert "Final tail row 22" in stitched

    # 2. 1-row overlap with heavy bottom-edge OCR noise on the left half (P1 #7 L5099 pattern)
    prev_noisy = [
        "contracted for by the Company related to my application and insurance-related functions, as ",
        "bermitted or reqUired bv iaw. or as I fUrther' authorize. Health information shared for these ",
    ]
    nxt_clean = [
        "permitted or required by law, or as I further authorize. Health information shared for these ",
        "purposes is not subject to federal health information privacy laws.",
    ]
    ov1 = find_wrapped_page_row_overlap(prev_noisy, nxt_clean)
    assert ov1["overlap_rows"] == 1

    stitched1, _ = stitch_wrapped_page_chunks([
        {"frame_id": "f1", "visual_rows": prev_noisy, "page_index": 1, "is_root_chunk": True},
        {"frame_id": "f2", "visual_rows": nxt_clean, "page_index": 2, "is_root_chunk": False},
    ])
    # Clean top row from page 2 replaces noisy bottom row from page 1!
    assert "permitted or required by law" in stitched1
    assert "bermitted" not in stitched1


def test_extract_file_code_body_recovers_garbled_opening_fence():
    raw_pairs = [
        (10, '<!-- CODESCAN_FILE_START path="a/b/demo.yaml" type=".yaml" size="20" lines="2" chars="20" startLine="10" endLine="15" -->'),
        (11, "   yaml"),  # garbled opening fence (missing backticks)
        (12, "variables:"),
        (13, "  env: prod"),
        (14, "```"),
        (15, "<!-- CODESCAN_FILE_END -->"),
    ]
    mf = {"start_line": 10, "end_line": 15, "expected_lines": 2, "file_type": ".yaml", "name": "demo.yaml"}
    _, _, _, _, _, _, body = _extract_file_code_body(raw_pairs, map_file=mf)
    assert [t for _, t in body] == ["variables:", "  env: prod"]


def test_filetype_tuner_yaml_ps1_sql_ts_json_rules():
    # YAML: Azure Pipelines ${{ ... }}}, https:/ /, missing colon space, fullwidth digits, $web
    yaml_cfg = get_ocr_tuning_for_file("pipelines/stageRelease.yml", ".yml")
    yaml_lines = [
        "variables:",
        "  - name: API_URL",
        "    value: https:/ /dev1api.example.com",
        "  - name: CODE",
        "    code:０",
        "  - stage: DeployS{{ parameters.environment 1}",
        "    displayName: Deploy ${{ parameters.environment }}}",
        "    kubernetesCluster: '${{ variables.AKS_NAME }}",
        """    inlineScript: 'az storage blob upload -d "'Sweb"'""",
    ]
    y_fix, _ = apply_filetype_tuning_rules(yaml_lines, list(range(1, len(yaml_lines) + 1)), yaml_cfg, ext=".yml")
    assert y_fix[2] == "    value: https://dev1api.example.com"
    assert y_fix[4] == "    code: 0"
    assert y_fix[5] == "  - stage: Deploy${{ parameters.environment }}"
    assert y_fix[6] == "    displayName: Deploy ${{ parameters.environment }}"
    assert y_fix[7] == "    kubernetesCluster: '${{ variables.AKS_NAME }}'"
    assert '`$' in y_fix[8]

    # PowerShell: `} I ConvertTo-Json`, `@(` closed by `]`, `\'n` -> `` `n ``, param `.` -> `,`
    ps_cfg = get_ocr_tuning_for_file("scripts/notify.ps1", ".ps1")
    ps_lines = [
        "param (",
        "    [string]$Title.",
        "    [string]$Url",
        ")",
        "$body = @{",
        '    "items" = @(',
        "        @{",
        '            "type" = "TextBlock"',
        "        }",
        "    ]",
        "} I ConvertTo-Json -Depth 20",
        'Write-Host "================ \'n"',
    ]
    p_fix, _ = apply_filetype_tuning_rules(ps_lines, list(range(1, len(ps_lines) + 1)), ps_cfg, ext=".ps1")
    assert p_fix[1] == "    [string]$Title,"
    assert p_fix[9] == "    )"
    assert p_fix[10] == "} | ConvertTo-Json -Depth 20"
    assert "`n" in p_fix[11]
    syn_ok, syn_err, _ = validate_file_syntax_for_tuning("\n".join(p_fix), ps_cfg, ext=".ps1")
    assert syn_ok is not False, syn_err

    # TypeScript: jest.fn(k) =>, [k]l), expect(...).toThrow(, [1), {==, **, 20O, PascalCase union I, `; II `
    ts_cfg = get_ocr_tuning_for_file("src/test.ts", ".ts")
    ts_lines = [
        "import type  Foo ] from './Foo.is':",
        "export type Res = SuccessRes I FailedRes;",
        "const fn = jest.fn(key) => headers[key]l);",
        "const arr = x ?? [1;",
        "const ok = a {== b;",
        "const empty = **;",
        "const code = 20O;",
        "const msg = \"hello';",
        "const x: string = 'a'; II inline comment",
        "const c = expect(() => run(a).toThrow('err');",
    ]
    t_fix, _ = apply_filetype_tuning_rules(ts_lines, list(range(1, len(ts_lines) + 1)), ts_cfg, ext=".ts")
    assert t_fix[0] == "import type { Foo } from './Foo.js';"
    assert t_fix[1] == "export type Res = SuccessRes | FailedRes;"
    assert t_fix[2] == "const fn = jest.fn((key) => headers[key]);"
    assert t_fix[3] == "const arr = x ?? [];"
    assert t_fix[4] == "const ok = a !== b;"
    assert t_fix[5] == "const empty = '';"
    assert t_fix[6] == "const code = 200;"
    assert t_fix[7] == "const msg = 'hello';"
    assert t_fix[8] == "const x: string = 'a'; // inline comment"
    assert t_fix[9] == "const c = expect(() => run(a)).toThrow('err');"

    # SQL: `SET Col ='...'`, `+NCHAR(`, `[TOKENJ.`, `***` -> `'*'`, `word/ word`
    sql_cfg = get_ocr_tuning_for_file("db/update.sql", ".sql")
    sql_lines = [
        "SET App_Language_Text ='manager/ pharmaceutical' +NCHAR(10);",
        "VALUES ('A', ***, 'System');",
        "REFERENCES [TOKENJ.Table_tb (ID);",
    ]
    s_fix, _ = apply_filetype_tuning_rules(sql_lines, list(range(1, len(sql_lines) + 1)), sql_cfg, ext=".sql")
    assert s_fix[0] == "SET App_Language_Text = 'manager / pharmaceutical' + NCHAR(10);"
    assert s_fix[1] == "VALUES ('A', '*', 'System');"
    assert s_fix[2] == "REFERENCES [TOKEN].Table_tb (ID);"


def test_verify_part_target_assurance_clamps_phantom_inflated_target():
    # Simulates Part 4's real bug: _map.md max_idx_end=18195, frames cover 1..18196,
    # while stale init_end wrote target_total_lines=20459 (+2,264 bogus lines!)
    proj = {
        "id": "proj_test_p4",
        "target_total_lines": 20459,
        "codescan_index": [{"file_number": 69, "path": "a.json", "start_line": 17266, "end_line": 18195, "lines": 926}],
    }
    frames = [{"frame_id": "f1", "top_line": 1, "bottom_line": 18196}]
    res = verify_part_target_assurance(project=proj, frames=frames, document_lines={}, require_exact_attributes=False)
    assert res["effective_target_lines"] == 18198
    assert res["frame_coverage_assured"] is True


def test_median_calibrated_monospace_outlier_pinpoints_single_char_insertion():
    # Simulates dev.yaml L37 (`do01` vs `d01`): all exact lines have est - len = +0.46,
    # while L37 has est - len = -0.63 (raw delta 0.63 < 0.75, calibrated delta 1.09 >= 0.68!)
    body_pairs = [(i, "value: abcdefghij") for i in range(1, 10)]
    body_pairs[4] = (5, "value: abcdefghijX")  # +1 hallucinated char
    diags = {i: {"est_monospace_chars": 17.46, "y_top": 100, "y_bottom": 127, "confidence": 0.99} for i in range(1, 10)}
    diags[5] = {"est_monospace_chars": 17.37, "y_top": 100, "y_bottom": 127, "confidence": 0.99}
    mf = {"name": "dev.yaml", "file_type": ".yaml", "expected_lines": 9, "expected_bytes": 161}
    out = diagnose_file_mismatch_from_sandbox(mf, "\n".join(t for _, t in body_pairs), body_pairs, line_diagnostics=diags)
    suspect_lns = [s["line_number"] for s in out["suspect_lines"]]
    assert 5 in suspect_lns


def test_passthrough_queue_handler_preserves_uvicorn_access_args():
    import queue
    q: queue.SimpleQueue = queue.SimpleQueue()
    qh = _PassthroughQueueHandler(q)
    rec = logging.LogRecord(
        name="uvicorn.access",
        level=logging.INFO,
        pathname="",
        lineno=0,
        msg='%s - "%s %s HTTP/%s" %d',
        args=("127.0.0.1:1234", "GET", "/api/health", "1.1", 200),
        exc_info=None,
    )
    prepared = qh.prepare(rec)
    assert prepared.args == ("127.0.0.1:1234", "GET", "/api/health", "1.1", 200)
