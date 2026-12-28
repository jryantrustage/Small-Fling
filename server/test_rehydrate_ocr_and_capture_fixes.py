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

    # SQL: preserve verbatim `SET Col ='...'` (no synthetic space after `=`), `+NCHAR(`, `[TOKENJ.`, `***` -> `'*'`, `word/ word`
    sql_cfg = get_ocr_tuning_for_file("db/update.sql", ".sql")
    sql_lines = [
        "SET App_Language_Text ='manager/ pharmaceutical' +NCHAR(10);",
        "VALUES ('A', ***, 'System');",
        "REFERENCES [TOKENJ.Table_tb (ID);",
    ]
    s_fix, _ = apply_filetype_tuning_rules(sql_lines, list(range(1, len(sql_lines) + 1)), sql_cfg, ext=".sql")
    assert s_fix[0] == "SET App_Language_Text ='manager / pharmaceutical' + NCHAR(10);"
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


def test_batch7_to_9_ts_and_postman_json_and_jsonc_url_validator():
    from services.file_type_ocr_tuner import (
        reconcile_whitespace_encoding_with_map,
        validate_file_syntax_for_tuning,
    )

    # TS Batch 7-9 + stack-aware closing delimiter repair
    ts_cfg = get_ocr_tuning_for_file("src/utils/MapUtils.ts", ".ts")
    ts_lines = [
        "const ret: [string, T] I undefined = undefined;",
        "const cfg = init || (f} as RequestInit);",
        "const ok = fullName [=- undefined;",
        "const arr = [['FIELD-1', '123'J];",
        "const exp = expect.objectContaining({",
        "    a: 1",
        "}];",
        "if (cnt >0)) {",
        "    return \";",
        ")else if(a) {",
        "    fn(corrId, app.\"PaymentsUtils.updateAppFields');",
        "}",
    ]
    fixed, _ = apply_filetype_tuning_rules(ts_lines, list(range(1, len(ts_lines) + 1)), ts_cfg, ext=".ts")
    assert fixed[0] == "const ret: [string, T] | undefined = undefined;"
    assert fixed[1] == "const cfg = init || ({} as RequestInit);"
    assert fixed[2] == "const ok = fullName !== undefined;"
    assert fixed[3] == "const arr = [['FIELD-1', '123']];"
    assert fixed[6] == "});"
    assert fixed[7] == "if (cnt > 0) {"
    assert fixed[8] == "    return '';"
    assert fixed[9] == "} else if (a) {"
    assert fixed[10] == "    fn(corrId, app, 'PaymentsUtils.updateAppFields');"

    # Postman JSON pure tab-indent recovery + escaped newline fixes + URL-safe JSONC validator
    j_cfg = get_ocr_tuning_for_file("test/Postman/App.postman_collection.json", ".json")
    j_lines = [
        "{",
        '    "info": {',
        '        "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json",',
        '        "raw": "{\\rin    \\"k\\": \\"v\\"\\rΛn}",',
        '        "exec": [',
        "            ````",
        "        ]",
        "    }",
        "}",
    ]
    jf, _ = apply_filetype_tuning_rules(j_lines, list(range(1, len(j_lines) + 1)), j_cfg, ext=".json")
    assert jf[3] == '        "raw": "{\\r\\n    \\"k\\": \\"v\\"\\r\\n}",'
    assert jf[5] == '            ""'
    # Build expected bytes for pure-tab equivalent of jf
    tab_equiv = "\n".join(("\t" * ((len(s) - len(s.lstrip(" "))) // 4)) + s.lstrip(" ") for s in jf)
    mf = {"expected_lines": len(jf), "expected_bytes": len(tab_equiv.encode("utf-8"))}
    jf_tabs, _ = reconcile_whitespace_encoding_with_map(jf, list(range(1, len(jf) + 1)), mf, j_cfg, ext=".json")
    assert "\n".join(jf_tabs) == tab_equiv

    # URL `https://` on line 3 must NOT corrupt error line reporting when a real error exists on line 6!
    broken_json = "\n".join([
        "{",
        '  "info": {',
        '    "schema": "https://schema.getpostman.com/json/collection.json",',
        '    "ok": true',
        "  },",
        '  "bad": [ "a" "b" ]',
        "}",
    ])
    syn_ok, syn_err, err_ln = validate_file_syntax_for_tuning(broken_json, j_cfg, ext=".json")
    assert syn_ok is False
    assert err_ln == 6, f"Expected error on line 6, got line {err_ln}: {syn_err}"


def test_wrap_anchor_backtrack_steps_down_when_prev_top_anchor_visible():
    import asyncio
    import numpy as np
    from dag_nodes.part_gap_backtrack_node import execute_wrap_anchor_backtrack

    dispatched = []
    dummy_img = np.zeros((100, 100, 3), dtype=np.uint8)

    async def fake_dispatch(delta: int):
        dispatched.append(delta)

    async def fake_settle(_prev):
        return b"png", dummy_img, True

    def fake_locate(_img, bot_anc, tgt_top, win=None, dpi_factor=1.0):
        # Before stepping down, bottom anchor is off-bottom (not found) while prev_top_anchor IS visible at row 7!
        if not dispatched:
            if tgt_top == "PREV_TOP_UNIQUE":
                return {"found": True, "target_top_row_idx": 7}
            return {"found": False, "target_top_row_idx": None}
        # After stepping DOWN (+delta > 0), bottom anchor is now cleanly at row 1!
        if dispatched[-1] > 0 and tgt_top != "PREV_TOP_UNIQUE":
            return {"found": True, "target_top_row_idx": 1}
        return {"found": False, "target_top_row_idx": None}

    res = asyncio.run(
        execute_wrap_anchor_backtrack(
            parent_line=10747,
            pd_from_parent=13,
            cur_snap=b"png",
            cur_img=dummy_img,
            prev_bottom_anchor="BOT_ANC",
            prev_target_top_anchor="TGT_TOP_UNIQUE",
            prev_anchor_window=["", "", "", "BOT_ANC", "TGT_TOP_UNIQUE", ""],
            initial_loc={"found": False, "target_top_row_idx": None},
            visible_visual_rows=23,
            caret_pos="top",
            wrap_pd_overlap_up=4,
            dpi_factor=1.0,
            max_wrap_attempts=5,
            dispatch_arrows_fn=fake_dispatch,
            wait_settle_fn=fake_settle,
            locate_anchor_fn=fake_locate,
            prev_top_anchor="PREV_TOP_UNIQUE",
        )
    )
    assert res["recovered"] is True
    assert dispatched and dispatched[0] > 0, f"Expected DOWN step on undershoot, got {dispatched}"


def test_batch10_ts_sql_json_and_embedded_hexdump_parity_tuner():
    # 1. Self-verifying 16-byte Fiddler/xxd hexdump parity repair inside JSON string
    j_cfg = get_ocr_tuning_for_file("InsuranceApp/test/Postman/App.postman_collection.json", ".json")
    raw_hex_line = (
        '    "b0dy": "'
        "00003fe0: 73 8E 18 BF C6 F8 19 CA 4E 50 5A 47 E8 0B 25 F4 .:.NPZG..%.Ir\\n"
        "00003ff0: 48 0E 2E C9 F6 08 B7 7A 99 11 62 3A 64 DA 55 AA ..Z..b:d.U.Ir\\nIrIn"
        '00000000: 9E A1 CA 09 22 D7 11 F6 5C 4E 3E 90 E3 8B 3C 56 ....1"...11N>...<VIrIn"'
    )
    jf, _ = apply_filetype_tuning_rules([raw_hex_line], [631], j_cfg, ext=".json")
    expected_hex_line = (
        '    "body": "'
        "00003fe0: 73 8E 18 BF C6 F8 19 CA 4E 50 5A 47 E8 0B 25 F4    s.......NPZG..%.\\r\\n"
        "00003ff0: 48 0E 2E C9 F6 08 B7 7A 99 11 62 3A 64 DA 55 AA    H......z..b:d.U.\\r\\n\\r\\n"
        '00000000: 9E A1 CA 09 22 D7 11 F6 5C 4E 3E 90 E3 8B 3C 56    ....\\"...\\\\N>...<V\\r\\n"'
    )
    assert jf[0] == expected_hex_line

    # 2. JSON unclosed empty string + fullwidth brackets + Postman path param
    j_misc = [
        "{",
        '  "value": "',
        '  "item":［',
        '    ": documentId"',
        "  1.",
        "}",
    ]
    jm, _ = apply_filetype_tuning_rules(j_misc, list(range(1, len(j_misc) + 1)), j_cfg, ext=".json")
    assert jm[1] == '  "value": "",'
    assert jm[2] == '  "item": ['
    assert jm[3] == '    ":documentId"'
    assert jm[4] == "  ],"

    # 3. TypeScript Batch 10 rules
    ts_cfg = get_ocr_tuning_for_file("src/validators/Validator.test.ts", ".ts")
    ts_lines = [
        "import { v4 as uuidv4} from 'uid';",
        "if (!!lerr) {",
        "  const req = { body:←",
        "    action: 'X',",
        "  };",
        "  const rc = ([ insuranceApp: app } as RequestContext;",
        "  if (1Object.values(AppExperience).includes(x)) {",
        "    expect(dataFieldIsComplete(c, d, buildMap[[l))).toBe(false);",
        "    expect(dataFieldIsComplete(c, d, buildMap([['FIELD-1', nulljl))).toBe(false);",
        "    validate(req, res, () => {0);",
        "    return readResponse().then((r) => ({",
        "      return r;",
        "    });",
        "  }",
        "}",
    ]
    tf, _ = apply_filetype_tuning_rules(ts_lines, list(range(1, len(ts_lines) + 1)), ts_cfg, ext=".ts")
    assert tf[0] == "import { v4 as uuidv4 } from 'uuid';"
    assert tf[1] == "if (!!err) {"
    assert tf[2] == "  const req = { body: {"
    assert tf[5] == "  const rc = { insuranceApp: app } as RequestContext;"
    assert tf[6] == "  if (!Object.values(AppExperience).includes(x)) {"
    assert tf[7] == "    expect(dataFieldIsComplete(c, d, buildMap([]))).toBe(false);"
    assert tf[8] == "    expect(dataFieldIsComplete(c, d, buildMap([['FIELD-1', null]]))).toBe(false);"
    assert tf[9] == "    validate(req, res, () => {});"
    assert tf[10] == "    return readResponse().then((r) => {"

    # 4. SQL Batch 10 rules
    sql_cfg = get_ocr_tuning_for_file("database/3506870.sql", ".sql")
    sql_lines = [
        "  AND Product_Code = °2024 MSIWLALB'",
        "  AND REPLACE(States_List, ' ', *\") LIKE *%,CA,%*",
    ]
    sf, _ = apply_filetype_tuning_rules(sql_lines, [1, 2], sql_cfg, ext=".sql")
    assert sf[0] == "  AND Product_Code = '2024 MSIWLALB'"
    assert sf[1] == "  AND REPLACE(States_List, ' ', '') LIKE '%,CA,%'"


def test_verify_part_target_assurance_raises_underestimated_target_to_max_end_line():
    # Part 7 bug: code-only line count `901` < markdown `endLine = 907` caused premature stop at L903!
    proj = {
        "target_total_lines": 901,
        "declared_part_lines": 901,
        "codescan_index": [{"file_number": 1, "start_line": 3, "end_line": 907}],
    }
    frames = [{"page_index": 1, "top_line": 1, "bottom_line": 903}]
    ta = verify_part_target_assurance(project=proj, frames=frames, document_lines={}, require_exact_attributes=False)
    assert ta["effective_target_lines"] == 908
    assert ta["frame_coverage_assured"] is False


def test_navigate_zero_gutter_mega_wrap_uses_ctrl_end_and_never_falsely_returns_reached():
    import asyncio
    from unittest.mock import AsyncMock, patch
    import cv2
    import numpy as np
    from services import adb_service, state

    # Encode a small dummy PNG (height < 500 so fast probe is bypassed and mocked detect_top_line_from_image runs)
    dummy = np.full((300, 400, 3), 24, dtype=np.uint8)
    ok, enc = cv2.imencode(".png", dummy)
    assert ok
    png_bytes = enc.tobytes()

    combos = []
    call_idx = {"n": 0}

    async def fake_combo(k1, k2, serial=None, caller_node=""):
        combos.append((k1, k2))

    def fake_detect_top(_img, target_top=1, dpi_factor=1.0):
        call_idx["n"] += 1
        # Attempt 1: trapped inside 0-gutter L631 mega-wrap!
        if call_idx["n"] == 1:
            return 0, {"gutter": [], "avg_pitch": 27.0}
        # Attempt 2 (after Ctrl+End 113+123): landed at EOF L887..L908!
        g = [(100 + i * 10, 887 + i) for i in range(22)]
        return 887, {"gutter": g, "avg_pitch": 10.0, "bottom_gutter_line": 908}

    def fake_wrap_state(_img, dpi_factor=1.0, gutter=None):
        if not gutter:
            return {"content_row_count": 20, "top_text_anchor": "00003b00:", "bottom_text_anchor": "00003c90:"}
        return {"is_bottom_wrapped": False, "content_row_count": 20}

    orig_tel = state.latest_telemetry.get("target_total_lines")
    try:
        state.latest_telemetry["target_total_lines"] = 909
        with patch.object(adb_service, "get_active_adb_serial", new=AsyncMock(return_value="192.168.86.98:40453")), \
             patch.object(adb_service, "detect_external_display_id", new=AsyncMock(return_value=4)), \
             patch.object(adb_service, "fetch_current_display_dpi_factor", new=AsyncMock(return_value=(1.0, 160))), \
             patch.object(adb_service, "dismiss_keyboard", new=AsyncMock(return_value=None)), \
             patch.object(adb_service, "run_adb_shell", new=AsyncMock(return_value="")), \
             patch.object(adb_service, "capture_external_screenshot", new=AsyncMock(return_value=png_bytes)), \
             patch.object(adb_service, "send_hid_keycombination", new=AsyncMock(side_effect=fake_combo)), \
             patch("db.get_active_project", return_value={"id": "proj_p7", "target_total_lines": 909, "codescan_index": [{"end_line": 907}]}), \
             patch("ocr_engine.detect_top_line_from_image", side_effect=fake_detect_top), \
             patch("ocr_engine.find_gutter_numbers_cluster", return_value=[]), \
             patch("ocr_engine.detect_line_wrap_state", side_effect=fake_wrap_state), \
             patch("ocr_engine.detect_editor_outer_focus_ring_cv", return_value={"detected": False}), \
             patch("ocr_engine.detect_offline_editor_overlay", return_value={"detected": False}):
            res = asyncio.run(
                adb_service.navigate_to_target_top_line(
                    target_top=904,
                    character_tracking_mode=False,
                    max_attempts=4,
                    caller_node="auto_resume",
                )
            )
            assert (113, 123) in combos, f"Expected Ctrl+End (113,123) on 0-gutter near-EOF seek, got {combos}"
            assert res.get("eof_reached") is True or res.get("actual_bottom", 0) >= 908

            # Now verify when STILL stuck in 0-gutter after max_attempts with character_tracking_mode=False:
            # MUST NEVER return reached=True or character_tracking_mode=True!
            with patch("ocr_engine.detect_top_line_from_image", return_value=(0, {"gutter": [], "avg_pitch": 27.0})):
                res_stuck = asyncio.run(
                    adb_service.navigate_to_target_top_line(
                        target_top=500,
                        character_tracking_mode=False,
                        max_attempts=2,
                        caller_node="auto_resume",
                    )
                )
                assert res_stuck.get("reached") is False
                assert not res_stuck.get("character_tracking_mode")
    finally:
        state.latest_telemetry["target_total_lines"] = orig_tel


def test_lone_double_quote_decode_env_pem_and_pre_ocr_gate_clamp(tmp_path):
    import numpy as np
    from services.part_fast_ocr_engine import decode_extended_code_glyphs
    from services.part_decoupled_capture_service import check_part_pre_ocr_capture_gate
    from dag_nodes.sandbox_ide_node import prune_orphaned_sandboxes

    # 1. Lone double-quote `"` (two narrow upper-half vertical ticks within 7px) decodes to '"' (not '``')
    fg = np.zeros((24, 10), dtype=bool)
    fg[2:8, 1:3] = True
    fg[2:8, 5:7] = True
    assert decode_extended_code_glyphs(fg, char_pitch_x=11.51) == '"'

    # 2. `.env` PEM key + Postman HTML-in-JSON + jest.config.mjs fixes
    env_cfg = get_ocr_tuning_for_file("InsuranceApp/.env", ".env")
    env_in = ['INTERNAL_JWT_PUBLIC_KEY=---BEGIN PUBLIC KEY-----InMIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AΛn----END PUBLIC KEY---~n']
    env_out, _ = apply_filetype_tuning_rules(env_in, [1], env_cfg, ext=".env")
    assert env_out[0] == r"INTERNAL_JWT_PUBLIC_KEY=-----BEGIN PUBLIC KEY-----\nMIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8A\n-----END PUBLIC KEY-----\n"

    j_cfg = get_ocr_tuning_for_file("InsuranceApp/test/Postman/Product.postman_collection.json", ".json")
    j_out, _ = apply_filetype_tuning_rules(['  "<th scope=}"row\\">x</th>\\r",', '  Ir""'], [1, 2], j_cfg, ext=".json")
    assert j_out[0] == r'  "<th scope=\"row\">x</th>\r",'
    assert j_out[1] == '  ""'

    # 3. Pre-OCR Gate clamps stale phantom target_total_lines (10718 -> 4049) against max(end_line)
    proj = {
        "id": "proj_mock",
        "name": "MockInsuranceProviderAdapter_develop",
        "target_total_lines": 10718,
        "codescan_index": [{"file_number": 69, "start_line": 4020, "end_line": 4048}],
    }
    frames = [{"page_index": 1, "top_line": 1, "bottom_line": 4049}]
    gate = check_part_pre_ocr_capture_gate("proj_mock", project=proj, frames=frames)
    assert gate["passed"] is True
    assert gate["effective_target_lines"] == 4049

    # 4. Sandbox orphan pruner removes deleted proj_* folders while keeping active ones
    sb = tmp_path / "sandbox"
    (sb / "proj_active").mkdir(parents=True)
    (sb / "proj_orphan_1").mkdir(parents=True)
    (sb / "proj_orphan_1" / "index.ts").write_text("export {};\n", encoding="utf-8")
    pr = prune_orphaned_sandboxes(tmp_path, keep_project_ids={"proj_active"}, active_project_id="proj_active")
    assert pr["removed_dirs"] == 1
    assert (sb / "proj_active").exists()
    assert not (sb / "proj_orphan_1").exists()


def test_batch11_wrap_rollback_postman_json_and_ts_convergence():
    import json
    from services.wrap_gutter_stamp_service import stitch_wrapped_page_chunks
    from services.file_type_ocr_tuner import (
        reconcile_whitespace_encoding_with_map,
        validate_file_syntax_for_tuning,
    )

    # 1. Wrap stitcher: 6+-row capture-resume rollback rewind dedup (zero duplicate blocks when rewound > 1 page back!)
    base_rows = [f'        "fieldCode": "FIELD-ITEM-{i:02d}", "value": "val-{i:02d}",' for i in range(1, 35)]
    chunk1 = {"frame_id": "f1", "text": " ".join(base_rows[:30]), "visual_rows": base_rows[:30], "is_root_chunk": True, "page_index": 1, "order_idx": 0}
    # Rewound page re-captures rows 5..20 (completely inside chunk1, 0 tail overlap) -> rollback_duplicate_skipped!
    chunk2 = {"frame_id": "f2", "text": " ".join(base_rows[5:20]), "visual_rows": base_rows[5:20], "is_root_chunk": False, "page_index": 2, "order_idx": 1}
    # Resumed page bridges rows 22..34 -> multi_row_exact / rollback_resume_bridge!
    chunk3 = {"frame_id": "f3", "text": " ".join(base_rows[22:34]), "visual_rows": base_rows[22:34], "is_root_chunk": False, "page_index": 3, "order_idx": 2}
    stitched_rb, meta_rb = stitch_wrapped_page_chunks([chunk1, chunk2, chunk3])
    assert meta_rb["boundaries"][0]["method"] == "rollback_duplicate_skipped"
    assert stitched_rb.count("FIELD-ITEM-10") == 1
    assert "FIELD-ITEM-34" in stitched_rb

    # 2. Wrap stitcher: Offline-pill left-clipped single-row leading continuation replaces clipped row cleanly
    c_prev = {
        "frame_id": "p1",
        "text": '"raw": "{\\"dateOfBirth\\": 960-01-15\\",\\"gender\\":\\"Male\\"}"',
        "visual_rows": [
            '                  "raw": "{\\r\\n    \\"applicant\\": {\\r\\n        \\"dateOfBirth\\": ',
            '   960-01-15\\",\\r\\n        \\"gender\\": \\"Male\\"\\r\\n    }r\\n", ',
        ],
        "is_root_chunk": True,
        "page_index": 1,
        "order_idx": 0,
    }
    c_next = {
        "frame_id": "p2",
        "text": '\\"1960-01-15\\",\\r\\n        \\"gender\\": \\"Male\\"\\r\\n    rn)",',
        "visual_rows": ['\\"1960-01-15\\",\\r\\n        \\"gender\\": \\"Male\\"\\r\\n    rn)",'],
        "is_root_chunk": False,
        "page_index": 2,
        "order_idx": 1,
    }
    st_off, meta_off = stitch_wrapped_page_chunks([c_prev, c_next])
    assert meta_off["boundaries"][0]["overlap_rows"] == 1
    assert '\\"1960-01-15\\"' in st_off
    assert "960-01-15" in st_off and st_off.count("960-01-15") == 1

    # 3. Wrap stitcher: single_row_delim_fuzzy_keep_prev keeps cleaner bottom row
    c_kp1 = {"frame_id": "k1", "text": '"x": "{{searchString}}",', "visual_rows": ['"x": ', '{{searchString}}",'], "is_root_chunk": True, "page_index": 1, "order_idx": 0}
    c_kp2 = {"frame_id": "k2", "text": '((searchstring)",', "visual_rows": ['((searchstring)",'], "is_root_chunk": False, "page_index": 2, "order_idx": 1}
    st_kp, meta_kp = stitch_wrapped_page_chunks([c_kp1, c_kp2])
    assert meta_kp["boundaries"][0]["method"] == "single_row_delim_fuzzy_keep_prev"
    assert "{{searchString}}" in st_kp and "((searchstring)" not in st_kp

    # 4. Postman JSON: `{{ficus-access-token}}` NOT corrupted to `{{{f`, `[}` -> `[]`, JSON never gets fake mixed tabs
    j_cfg = get_ocr_tuning_for_file("InsuranceApp/test/Postman/App.postman_collection.json", ".json")
    j_in = [
        "{",
        '  "token": "{{ficus-access-token}}",',
        '  "body": "{\\n    \\"payload\\": {\\n        \\"riders\\": [},\\n        \\"count\\": o\\n    }\\n}",',
        '  "v": "v\\"',
        "}",
    ]
    j_out, _ = apply_filetype_tuning_rules(j_in, list(range(1, len(j_in) + 1)), j_cfg, ext=".json")
    assert j_out[1] == '  "token": "{{ficus-access-token}}",'
    inner_obj = json.loads(json.loads("{" + j_out[2].strip().rstrip(",") + "}")["body"])
    assert inner_obj == {"payload": {"riders": [], "count": 0}}
    # Verify WHITESPACE_TAB_STOP_RECOVERY never injects bogus tabs into 2-space `.json`
    j_2sp = ["{", '  "a": {', '      "b": 1', "  }", "}"]
    j_rec, _ = reconcile_whitespace_encoding_with_map(j_2sp, [1, 2, 3, 4, 5], {"expected_lines": 5, "expected_bytes": len("\n".join(j_2sp)) - 3}, j_cfg, ext=".json")
    assert all("\t" not in s for s in j_rec)

    # 5. JSON_SIBLING_JSONOBJ_CONSISTENCY recovers prefix-clipped `segmentJSON` from valid `segmentJsonObj` twin
    twin_pad = "x" * 180
    twin_in = [
        "{",
        '        "completed": false,',
        f'Submit\\",\\"segmentSubTitle\\":\\"{twin_pad}\\",\\"segmentNumber\\":15,\\"visited\\": faIse}}",',
        '        "segmentJsonObj": {',
        '          "segmentCode": "SEGMENT-REVIEW-AND-SUBMIT",',
        f'          "segmentSubTitle": "{twin_pad}",',
        '          "segmentNumber": 15,',
        '          "visited": false',
        "        }",
        "}",
    ]
    twin_out, _ = apply_filetype_tuning_rules(twin_in, list(range(1, len(twin_in) + 1)), j_cfg, ext=".json")
    assert twin_out[2].startswith('        "segmentJSON": "{\\"segmentCode\\":\\"SEGMENT-REVIEW-AND-SUBMIT\\"')

    # 6. TS 3-pass convergence, ES6 shorthand objects, template keys, scoped `expect()`, camelCase import CTC dedup
    ts_cfg = get_ocr_tuning_for_file("src/controllers/DirectToConsumerController.test.ts", ".ts")
    ts_in = [
        "import { dlxTenantApiClient } from '../utils/DlxTenantApiClient.js';",
        "import type { DataField } from '../models/DataField.js';",
        "const headers = {",
        "    'Authorization': 'Bearer ${jwt}',",
        "};",
        "const fn = (usage: 'input' I 'progress' I 'submit', dataFields: DataField[]) => {",
        "    jest.spyOn(cache, 'get').mockReturnValueonce{f}:",
        "    const arr = [f coverage, premium }];",
        "    const mapped = pairs.map([fieldCode, value]) => (f fieldCode, value });",
        "    const seq = segs.map((s) => '($(s.a),$(s.b)'));",
        "    const rx = /^[0,2][1-9]Id(7]}$/.test(routing);",
        "    const x = await dlxTenantaApiclient.getTenant(corrId);",
        "    records.forEach(language) => expect(language).toBe(expected);",
        "    if (dataFields.length ≥ 0) {",
        "        for (let ) = O; } < dataFields.length; j++) {",
        "            // JSoON check",
        "        }",
        "    }",
        "    return [arr, mapped, seq, rx, x, usage, headers];",
        "};",
    ]
    ts_out, _ = apply_filetype_tuning_rules(ts_in, list(range(1, len(ts_in) + 1)), ts_cfg, ext=".ts")
    assert ts_out[3] == "    'Authorization': `Bearer ${jwt}`,"
    assert ts_out[5] == "const fn = (usage: 'input' | 'progress' | 'submit', dataFields: DataField[]) => {"
    assert ts_out[6] == "    jest.spyOn(cache, 'get').mockReturnValueOnce({});"
    assert ts_out[7] == "    const arr = [{ coverage, premium }];"
    assert ts_out[8] == "    const mapped = pairs.map(([fieldCode, value]) => ({ fieldCode, value }));"
    assert ts_out[9] == "    const seq = segs.map((s) => `(${s.a},${s.b})`);"
    assert ts_out[10] == r"    const rx = /^[0,2][1-9]\d{7}$/.test(routing);"
    assert ts_out[11] == "    const x = await dlxTenantApiClient.getTenant(corrId);"
    assert ts_out[12] == "    records.forEach((language) => expect(language).toBe(expected));"
    assert ts_out[13] == "    if (dataFields.length > 0) {"
    assert ts_out[14] == "        for (let j = 0; j < dataFields.length; j++) {"
    assert ts_out[15] == "            // JSON check"
    syn_ok, syn_err, _ = validate_file_syntax_for_tuning("\n".join(ts_out), ts_cfg, ext=".ts")
    assert syn_ok is True, f"Expected valid TS syntax, got {syn_err}"


def test_reconcile_eof_and_target_assurance_immune_to_phantom_global_lines(monkeypatch):
    """
    Regression for G5->G4 DAG node failure: phantom multi-part global lines (e.g. L94295/L95112
    leaked into a single-part L1..L1078 project) must NEVER inflate `target_total_lines` or fail
    `verify_part_target_assurance` when `_map.md` `max_idx_end` defines authoritative part bounds.
    """
    from services import state
    from services.file_type_stitcher import verify_part_target_assurance
    import db as _db

    fake_proj = {
        "id": "proj_part8_phantom_test",
        "target_total_lines": 95112,
        "declared_part_lines": 1078,
        "part_header": {"expected_markdown_lines": 1079, "part_number": 8},
        "codescan_index": [
            {"file_number": 1, "path": "a.json", "start_line": 3, "end_line": 1078, "lines": 1070, "size": 0},
        ],
    }
    doc_lines = {ln: state.MasterLine(f"line {ln}", line_number=ln) for ln in range(1, 1079)}
    # Inject phantom multi-part global line keys that previously blew up Part 8!
    doc_lines[94295] = state.MasterLine('    "value": "phantom"', line_number=94295)
    doc_lines[95112] = state.MasterLine("export default config;", line_number=95112)
    frames = [{"frame_id": "f1", "top_line": 1, "bottom_line": 1078}]

    ta = verify_part_target_assurance(
        project=fake_proj,
        frames=frames,
        document_lines=doc_lines,
        offline_overlay_detected=False,
        require_exact_attributes=False,
    )
    assert ta["effective_target_lines"] == 1079
    assert ta["max_doc_line"] == 1078
    assert ta["phantom_lines_ignored_count"] == 2
    assert ta["ocr_gap_count"] == 0
    assert ta["target_lines_assured"] is True

    # Also verify `reconcile_eof_total_lines_and_complete_project` clamps & prunes phantom keys
    saved_targets = []
    saved_statuses = []
    monkeypatch.setattr(_db, "get_project", lambda pid: dict(fake_proj) if pid == fake_proj["id"] else None)
    monkeypatch.setattr(_db, "update_project_target_lines", lambda pid, ttl: saved_targets.append((pid, ttl)))
    monkeypatch.setattr(_db, "update_project_status", lambda pid, st: saved_statuses.append((pid, st)))
    monkeypatch.setattr(state, "document_lines", dict(doc_lines))
    monkeypatch.setattr(state, "captured_frames", {"f1": {"top_line": 1, "bottom_line": 1078}})

    res = state.reconcile_eof_total_lines_and_complete_project(
        actual_eof_line=95112,
        project_id=fake_proj["id"],
        eof_reason="test_phantom_guard",
    )
    assert res["target_total_lines"] == 1079
    assert 94295 not in state.document_lines
    assert 95112 not in state.document_lines
    assert saved_targets and saved_targets[-1] == (fake_proj["id"], 1079)


def test_deferred_wrap_stitch_and_wrapped_codescan_marker_normalization(monkeypatch):
    """
    Regression for 154s event-loop stalls (`O(K^2)` synchronous wrap stitching) and wrapped
    `<1-- CODESCAN_FILE_START` opener corruption (Part 8 L104):
    - `append_wrapped_continuation_line(..., defer_stitch=True)` defers stitching until
      `finalize_wrapped_lines` performs a single O(K) pass.
    - `stitch_wrapped_page_chunks` normalizes `<1--` / `<|--` / `<l--` -> `<!--` on CODESCAN markers.
    """
    from services import state
    from services.wrap_gutter_stamp_service import stitch_wrapped_page_chunks

    # 1. Single-chunk and multi-chunk `<1-- CODESCAN_FILE_START` normalization
    st1, _ = stitch_wrapped_page_chunks([{
        "frame_id": "f_l104",
        "text": '<1-- CODESCAN_FILE_START path="Tenant.json" type="json" size="787" -- >',
        "visual_rows": ['<1-- CODESCAN_FILE_START path="Tenant.json" ', 'type="json" size="787" -- >'],
        "is_root_chunk": True,
        "page_index": 1,
        "order_idx": 0,
    }])
    assert st1.startswith("<!-- CODESCAN_FILE_START ")
    assert st1.endswith(" -->")

    # 2. Deferred O(K) stitching accumulates chunks without stitching until `finalize_wrapped_lines`
    monkeypatch.setattr(state, "document_lines", {})
    state.append_wrapped_continuation_line(
        104,
        "frame_root",
        '<|-- CODESCAN_FILE_START path="Tenant Service.postman_collection.json" ',
        is_root_chunk=True,
        page_index=1,
        visual_rows=['<|-- CODESCAN_FILE_START path="Tenant Service.postman_collection.json" '],
        defer_stitch=True,
    )
    state.append_wrapped_continuation_line(
        104,
        "frame_cont",
        'type="json" lines="43" size="787" -->',
        is_root_chunk=False,
        page_index=2,
        visual_rows=['type="json" lines="43" size="787" -->'],
        defer_stitch=True,
    )
    assert state.document_lines[104].meta["wrap_stitch_report"]["deferred"] is True
    out = state.finalize_wrapped_lines([104])
    assert 104 in out
    assert out[104].startswith('<!-- CODESCAN_FILE_START path="Tenant Service.postman_collection.json"')
    assert 'size="787" -->' in out[104]
    assert not state.document_lines[104].meta["wrap_stitch_report"].get("deferred")


def test_json_tab_indent_depth_env_and_wave24_ts_tuning():
    """
    Regression for Part 8 tab-indented `.json`, `.env`, and Wave-24 `.ts` AST fixes:
    - Tab-indented `.json` recovers col-0 Offline-pill missing `\t` tabs via nesting depth + `"{{var}"`
    - `.env` repairs `# =====` short dividers, `this.env` -> `this .env`, and 64+-2 PEM chunk splits
    - Wave-24 TS rules resolve all 6 remaining TS syntax patterns to 0 AST errors.
    """
    from services.file_type_ocr_tuner import (
        get_ocr_tuning_for_file,
        apply_filetype_tuning_rules,
        validate_file_syntax_for_tuning,
    )

    # 1. Tab-indented Postman JSON with col-0 Offline-pill dropped tabs & single-brace `{{tenantkey}`
    j_cfg = get_ocr_tuning_for_file("InsuranceApp/test/Postman/Tenant Service.postman_collection.json", ".json")
    j_in = [
        "{",
        '\t"item": [',
        "\t\t{",
        '"name": "Tenant Info",',
        '\t\t\t"url": {',
        '"path": [',
        '"v1",',
        '\t\t\t\t\t"tenants"',
        "\t\t\t\t],",
        '\t\t\t\t"value": "{{tenantkey}"',
        "\t\t\t}",
        "\t\t}",
        "\t]",
        "}",
    ]
    j_out, j_fxs = apply_filetype_tuning_rules(j_in, list(range(1, len(j_in) + 1)), j_cfg, ext=".json")
    assert j_out[3] == '\t\t\t"name": "Tenant Info",'
    assert j_out[5] == '\t\t\t\t"path": ['
    assert j_out[6] == '\t\t\t\t\t"v1",'
    assert j_out[9] == '\t\t\t\t"value": "{{tenantkey}}"'
    assert any(fx["rule_id"] == "JSON_TAB_INDENT_DEPTH_REPAIR" for fx in j_fxs)

    # 2. `.env` `# =====` short section dividers + `this.env` + PEM 63-char chunk `/n` split
    env_cfg = get_ocr_tuning_for_file("InsuranceApp/.env", ".env")
    env_in = [
        "#",
        "# Header line",
        "#",
        "",
        "#",
        "NODE_TLS_REJECT_UNAUTHORIZED=0",
        "# Must be done in the shell, not this.env file.",
        "#n",
        'REDIRECT_URL_BASE="http://localhost:3030"',
        "#'innn",
        'AGENT_TOKEN_SERVICE_ACCOUNT="SA-FICUS-D"',
        "INTERNAL_JWT_PUBLIC_KEY=-----BEGIN PUBLIC KEY-----\\n" + ("A" * 63) + "/n" + ("B" * 64) + "In" + ("C" * 8) + "\\n-----END PUBLIC KEY-----\\n",
    ]
    env_out, _ = apply_filetype_tuning_rules(env_in, list(range(1, len(env_in) + 1)), env_cfg, full_path="InsuranceApp/.env", ext=".env")
    # Header box bare `#` stays untouched, while dividers before `UPPER_CASE=` restore to `# =====`
    assert env_out[0] == "#"
    assert env_out[2] == "#"
    assert env_out[4] == "# ====="
    assert env_out[6] == "# Must be done in the shell, not this .env file."
    assert env_out[7] == "# ====="
    assert env_out[9] == "# ====="
    assert env_out[11].count("\\n") == 5

    # 3. Wave-24 TS AST rules (all 6 patterns)
    ts_cfg = get_ocr_tuning_for_file("InsuranceApp/src/utils/Wave24Sample.ts", ".ts")
    ts_in = [
        "const testCase = () => {",
        "    logger.debug('x', {",
        "        variantPreviews: variants.map((v) => v.substring(0, 40),",
        "    });",
        "    const sel = arr.find(() => {",
        "        return false;",
        '    })??";',
        "    const isoMatch = /^ld{4}-(Id(2))-(Id(2)/.exec(billingPaymentDate);",
        "    if (tobaccouse === '1' |l tobaccouse === 'true' |l tobaccouse == 'yes') {",
        "        const ok = val.localeCompare('true') \"nm o;",
        "        const ok2 = val.localeCompare('true') -\" 0;",
        "        const m = acctNo.replace(/.(?=.{4,i$)/g, ***);",
        "        const s = x.slice(",
        "            -4",
        "        ): // only last 4",
        "        return [ok, ok2, m, s, isoMatch];",
        "    } else if (NON_NAIC_STATES.has(state) {",
        "        const q = setTenantSchemaWithString(",
        "            schema,",
        "            'SELECT TOP 1 a.ID",
        "            FROM tenant.App a",
        "            WHERE a.ID = @id'",
        "        );",
        "        return ( a, sel ;",
        "    }",
        "    const resp = {",
        "        url: '${base}?rid=${rid}${",
        "            pid ? `&pid=${pid}`",
        "            …",
        "        、",
        "    };",
        "    return resp;",
        "};",
    ]
    ts_out, _ = apply_filetype_tuning_rules(ts_in, list(range(1, len(ts_in) + 1)), ts_cfg, ext=".ts")
    assert ts_out[2] == "        variantPreviews: variants.map((v) => v.substring(0, 40)),"
    assert ts_out[6] == "    }) ?? '';"
    assert ts_out[7] == r"    const isoMatch = /^\d{4}-(\d{2})-(\d{2})/.exec(billingPaymentDate);"
    assert ts_out[8] == "    if (tobaccouse === '1' || tobaccouse === 'true' || tobaccouse == 'yes') {"
    assert ts_out[9] == "        const ok = val.localeCompare('true') === 0;"
    assert ts_out[10] == "        const ok2 = val.localeCompare('true') === 0;"
    assert ts_out[11] == "        const m = acctNo.replace(/.(?=.{4,}$)/g, '*');"
    assert ts_out[14] == "        ); // only last 4"
    assert ts_out[16] == "    } else if (NON_NAIC_STATES.has(state)) {"
    assert ts_out[19].endswith("`SELECT TOP 1 a.ID")
    assert ts_out[21].endswith("@id`")
    assert ts_out[23] == "        return { a, sel };"
    assert ts_out[29].strip() == "}`,"
    syn_ok, syn_err, _ = validate_file_syntax_for_tuning("\n".join(ts_out), ts_cfg, ext=".ts")
    assert syn_ok is True, f"Expected Wave-24 TS sample to parse cleanly, got {syn_err}"


def test_ast_compiler_validator_uses_part_line_and_never_writes_global_line(monkeypatch):
    """
    Regression for G5 `ast_compiler_validator_node`: AST-healed lines in a multi-part bundle MUST
    persist using `part_line` (NEVER `global_md_line`), clamp strictly within the part's valid line
    bounds, and NEVER pollute another active part's `state.document_lines`.
    """
    import asyncio
    import dag_nodes.ast_compiler_validator_node as _acvn
    from dag_nodes.ast_compiler_validator_node import AstCompilerValidatorNode
    from dag_nodes.base import DagBlackboard
    from services import state
    import db as _db

    saved_db_lines = []
    monkeypatch.setattr(_db, "get_project", lambda pid: {
        "id": pid,
        "codescan_index": [{"file_number": 1, "start_line": 1, "end_line": 1078, "lines": 100, "size": 1000}],
        "part_header": {"expected_markdown_lines": 1079},
    })
    monkeypatch.setattr(_db, "save_document_line", lambda pid, ln, txt, **kw: saved_db_lines.append((pid, ln, txt)))
    monkeypatch.setattr(_db, "save_vfs_files", lambda pid, vfs: None)
    monkeypatch.setattr(_db, "get_frames", lambda pid: [])
    monkeypatch.setattr(state, "get_current_project_id", lambda: "proj_part8")
    monkeypatch.setattr(state, "document_lines", {47: state.MasterLine("const x = 1;", line_number=47)})
    monkeypatch.setattr(state, "captured_frames", {})
    monkeypatch.setattr(state, "analyzer_workspaces", {})
    monkeypatch.setattr(state, "save_persisted_state", lambda *a, **kw: None)

    # Simulate initial AST error on file_line=1 of Part 8 (`part_line=47`, `bundle_line=94295`)
    # and a successful candidate heal that drops errors from 1 -> 0!
    def _fake_validate(files, *args, **kwargs):
        f0 = files[0]
        content = str(f0.get("content") or "")
        if "const x = 1;;" in content:
            return {
                "syntax_errors_count": 1,
                "files_with_errors": 1,
                "diagnostics": [{
                    "file": f0["path"],
                    "line": 1,
                    "column": 1,
                    "code": "TS1005",
                    "message": "';' expected.",
                }],
            }
        return {"syntax_errors_count": 0, "files_with_errors": 0, "diagnostics": []}

    monkeypatch.setattr(_acvn._ts_worker_client, "validate_files_sync", _fake_validate)
    monkeypatch.setattr(
        "dag_nodes.ast_compiler_validator_node.generate_ocr_symbol_repair_candidates",
        lambda orig, msg, **kw: ["const x = 1;"],
    )

    bb = DagBlackboard(
        project_id="proj_part8",
        config={"enable_auto_heal": True, "max_heal_wall_seconds": 5.0},
    )
    bb.metadata["vfs_files"] = [{
        "path": "InsuranceApp/src/sample.ts",
        "normalized_path": "InsuranceApp/src/sample.ts",
        "content": "const x = 1;;",
        "part_number": 8,
        "tag_start_md_line": 94294,
    }]
    bb.metadata["hierarchical_line_map"] = {
        "by_file": {
            "InsuranceApp/src/sample.ts": {
                1: {
                    "bundle_line": 94295,
                    "part_number": 8,
                    "part_line": 47,
                    "part_project_id": "proj_part8",
                    "image_gutter_line": 47,
                    "frame_id": "frame_00040_00060",
                }
            }
        }
    }

    node = AstCompilerValidatorNode()
    res = asyncio.run(node.execute_core(bb))
    assert res.status == "success"
    # MUST have persisted line 47 (part_line), NEVER 94295 (global_md_line)!
    assert saved_db_lines == [("proj_part8", 47, "const x = 1;")]
    assert 47 in state.document_lines and str(state.document_lines[47]) == "const x = 1;"
    assert 94295 not in state.document_lines


def test_extensionless_dockerfile_and_zero_byte_dotfile_part_assurance():
    """
    Regression for Part 8 `document_assemble` / `verify_part_target_assurance`:
    - Extensionless files like `Dockerfile` with genuine `type=""` MUST satisfy `has_all_attributes=True`.
    - 0-byte empty dotfiles (`.eslintignore`, `.prettierignore`, `size="0" lines="0"`) rendered with
      a blank line inside empty ```...``` fences MUST count as 0 logical lines (not +1 each) so
      `partTotalLines` matches `_map.md` exactly!
    """
    from dag_nodes.markdown_tag_parser_node import (
        parse_codescan_start_attributes,
        verify_codescan_file_markers_and_metrics,
    )

    df_tag = '<!-- CODESCAN_FILE_START path="InsuranceApp/Root/Dockerfile" type="" size="14" lines="1" chars="14" startLine="1" endLine="5" -->'
    parsed_df = parse_codescan_start_attributes(df_tag)
    assert parsed_df["has_all_attributes"] is True
    assert parsed_df["type"] == ""

    md_lines = [
        df_tag,
        "```",
        "FROM node:22\n".strip(),
        "```",
        "<!-- CODESCAN_FILE_END -->",
        '<!-- CODESCAN_FILE_START path="InsuranceApp/Root/.eslintignore" type="eslintignore" size="0" lines="0" chars="0" startLine="6" endLine="10" -->',
        "```",
        "",
        "```",
        "<!-- CODESCAN_FILE_END -->",
    ]
    ver = verify_codescan_file_markers_and_metrics(md_lines, self_heal=False, recover_wrapped_from_png=False)
    vfs = ver["vfs_files"]
    assert len(vfs) == 2
    assert vfs[0]["all_metrics_match"] is True
    assert vfs[0]["mismatch_reasons"] == []
    assert vfs[1]["actual_lines"] == 0
    assert sum(f["actual_lines"] for f in vfs) == 1





