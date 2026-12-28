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
    assert fixed[9] == "} else if(a) {"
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
        "00003fe0: 73 8E 18 BF C6 F8 19 CA 4E 50 5A 47 E8 0B 25 F4  s.......NPZG..%.\\r\\n"
        "00003ff0: 48 0E 2E C9 F6 08 B7 7A 99 11 62 3A 64 DA 55 AA  H......z..b:d.U.\\r\\n\\r\\n"
        '00000000: 9E A1 CA 09 22 D7 11 F6 5C 4E 3E 90 E3 8B 3C 56  ....\\"...\\\\N>...<V\\r\\n"'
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
    assert tf[5] == "  const rc = ({ insuranceApp: app } as RequestContext;"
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

