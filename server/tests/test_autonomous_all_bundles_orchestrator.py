"""
Unit tests verifying all 6 autonomous multi-bundle hardening fixes:
  1. Styled-components / tagged template literal backtick repair (`css'`, `styled(CoreButton)'`, `';`).
  2. Single-line interpolated string `'...${expr}...'` -> backticks.
  3. Cross-project `document_lines` pollution detection.
  4. `_extract_codescan_index_from_map_part` parses `recreated_map_json` part entries accurately.
  5. G3 pre-capture editor title identity guard blocks capture when wrong file is open.
"""

import asyncio
import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch

SERVER_DIR = Path(__file__).resolve().parents[1]
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))


def test_styled_components_tagged_template_backtick_repair():
    from services.file_type_ocr_tuner import (
        apply_filetype_tuning_rules,
        get_ocr_tuning_for_file,
        validate_file_syntax_for_tuning,
    )

    sample = [
        "import styled, { css } from 'styled-components';",
        "const trackHeight = 4;",
        "const rangeTrackStyle = css'",
        "  position: relative;",
        "  height: ${trackHeight}px;",
        "';",
        "export const PdfNavButton = styled(CoreButton)'",
        "  min-width: 120px;",
        "';",
        "export const label = 'Height is ${trackHeight}px';",
    ]
    cfg = get_ocr_tuning_for_file("CommonUI/src/components/atoms/RangeInput/styles.tsx", ".tsx")
    repaired, fixes = apply_filetype_tuning_rules(
        sample,
        list(range(1, len(sample) + 1)),
        cfg,
        full_path="CommonUI/src/components/atoms/RangeInput/styles.tsx",
        ext=".tsx",
    )
    assert repaired[2] == "const rangeTrackStyle = css`"
    assert repaired[5] == "`;"
    assert repaired[6] == "export const PdfNavButton = styled(CoreButton)`"
    assert repaired[8] == "`;"
    assert repaired[9] == "export const label = `Height is ${trackHeight}px`;"
    syn_ok, _, syn_err = validate_file_syntax_for_tuning("\n".join(repaired), cfg, ext=".tsx")
    assert syn_ok is True, f"Unexpected syntax error after repair: {syn_err}"
    assert any(f.get("rule_id") == "TS_STYLED_TAGGED_TEMPLATE_BACKTICK" for f in fixes)


def test_extract_codescan_index_from_map_part_and_pollution_detector():
    from services.autonomous_bundle_orchestrator import (
        _detect_document_lines_pollution,
        _extract_codescan_index_from_map_part,
    )

    part_obj = {
        "fileName": "DIXUI_impact_part2.md",
        "partIndex": 2,
        "directoryStructure": [
            {
                "path": "src/components/atoms/EditCoverageModal/__test__",
                "files": [
                    {
                        "name": "mockQuote.json",
                        "startLine": 3,
                        "endLine": 19314,
                        "code_scan_index": {
                            "#": 1,
                            "path": "DIXUI/src/components/atoms/EditCoverageModal/__test__/mockQuote.json",
                            "lines": 19308,
                            "bytes": 930569,
                        },
                    }
                ],
            }
        ],
    }
    cs = _extract_codescan_index_from_map_part(part_obj, bundle_name="DIXUI_impact")
    assert len(cs) == 1
    assert cs[0]["path"] == "DIXUI/src/components/atoms/EditCoverageModal/__test__/mockQuote.json"
    assert cs[0]["lines"] == 19308
    assert cs[0]["bytes"] == 930569
    assert cs[0]["endLine"] == 19314

    polluted, reason = _detect_document_lines_pollution(
        {"codescan_index": [{"path": "InsuranceApp/src/controllers/DirectToConsumerController.ts"}]},
        {
            1: {"text": "import x from 'y';"},
            7: {"text": '        "_postman_id": "b9052e0f-a8a4-43a6-98a8-eabf8fbb7a0e",'},
            263: {"text": '            "raw": "{{ipaHost}}/v1/internal"'},
        },
    )
    assert polluted is True
    assert "Postman JSON bleed" in reason


def test_g3_pre_capture_title_identity_guard_blocks_wrong_file():
    from services import adb_service as adb, part_decoupled_capture_service as pdcs, ui_automator_service as uia
    import db

    fake_proj = {
        "id": "proj_wrong_file_guard",
        "name": "analyzer-port-changes_part3",
        "part_file_name": "analyzer-port-changes_26-12-30-10-13am_part3.md",
        "bundle_name": "analyzer-port-changes",
        "part_number": 3,
        "total_parts": 3,
        "target_total_lines": 15521,
        "codescan_index": [],
    }

    async def _run():
        with patch.object(adb, "get_active_adb_serial", AsyncMock(return_value="192.168.86.98:36991")), \
             patch.object(adb, "detect_external_display_id", AsyncMock(return_value=2)), \
             patch.object(adb, "fetch_current_display_dpi_factor", AsyncMock(return_value=(1.0, 131))), \
             patch.object(db, "get_project", return_value=fake_proj), \
             patch.object(db, "get_frames", return_value=[]), \
             patch.object(
                 uia,
                 "ensure_target_part_file_open_for_capture",
                 AsyncMock(return_value={
                     "ok": False,
                     "opened_file_name": "CommonUI_develop_part3.md",
                     "error": "Wrong file open: CommonUI_develop_part3.md != analyzer-port-changes_part3.md",
                 }),
             ):
            return await pdcs.run_decoupled_part_capture_group(
                serial="192.168.86.98:36991",
                project_id="proj_wrong_file_guard",
                display_id=2,
                force_recapture=True,
            )

    res = asyncio.run(_run())
    assert res["status"] == "error"
    assert res["stop_reason"] == "wrong_file_open"
    assert "CommonUI_develop_part3.md" in res["error"]


def test_jsx_self_closing_tag_directive_comment_styled_closer_and_json_cursor_noise():
    from services.file_type_ocr_tuner import (
        apply_filetype_tuning_rules,
        get_ocr_tuning_for_file,
        validate_file_syntax_for_tuning,
    )

    # 1. Missing standalone JSX `/>` + already-backtick styled-components closer `';` + missing `/*` on eslint directive
    tsx_sample = [
        "   eslint-disable class-methods-use-this */",
        "import React from 'react';",
        "import styled from 'styled-components';",
        "export const SCBox = styled.div`",
        "  margin-left: 4px;",
        "';",
        "export const SCStar = styled.div*",
        "  padding: 0px;",
        "';",
        "export const Demo = () => {",
        "  return (",
        "    <DynamicInputField",
        "      dataField={{ a: 1 }}",
        "      onChange={(n, v): void => console.log(n, v)}",
        "",
        "  );",
        "};",
    ]
    cfg_tsx = get_ocr_tuning_for_file("CommonUI/src/Demo.stories.tsx", ".tsx")
    rep_tsx, _ = apply_filetype_tuning_rules(
        tsx_sample,
        list(range(1, len(tsx_sample) + 1)),
        cfg_tsx,
        full_path="CommonUI/src/Demo.stories.tsx",
        ext=".tsx",
    )
    assert rep_tsx[0] == "/* eslint-disable class-methods-use-this */"
    assert rep_tsx[5] == "`;"
    assert rep_tsx[6] == "export const SCStar = styled.div`"
    assert rep_tsx[8] == "`;"
    assert rep_tsx[14] == "    />"
    syn_ok, _, syn_err = validate_file_syntax_for_tuning("\n".join(rep_tsx), cfg_tsx, ext=".tsx")
    assert syn_ok is True, f"Unexpected TSX syntax error: {syn_err}"

    # 2. JSON trailing cursor noise after comma (`"label": "May 01",--` -> `"label": "May 01",`)
    json_sample = [
        "{",
        '  "label": "May 01",--',
        '  "value": "2025-05-01"',
        "}",
    ]
    cfg_json = get_ocr_tuning_for_file("DIXUI/mock.json", ".json")
    rep_json, _ = apply_filetype_tuning_rules(
        json_sample,
        list(range(1, len(json_sample) + 1)),
        cfg_json,
        full_path="DIXUI/mock.json",
        ext=".json",
    )
    assert rep_json[1] == '  "label": "May 01",'
    j_ok, _, j_err = validate_file_syntax_for_tuning("\n".join(rep_json), cfg_json, ext=".json")
    assert j_ok is True, f"Unexpected JSON syntax error: {j_err}"


def test_wrap_align_trusts_gutter_and_wrap_exit_backtrack_never_rewinds_to_line_1():
    import numpy as np
    from dag_nodes.part_wrap_align_node import analyze_word_wrap_frame
    from dag_nodes.part_gap_backtrack_node import execute_gutter_gap_backtrack
    import ocr_engine

    # 1. When gutter probe already found L1..L7, analyze_word_wrap_frame MUST NOT classify as 0-gutter continuation!
    dark_img = np.full((768, 960, 3), 24, dtype=np.uint8)
    with patch.object(
        ocr_engine,
        "detect_line_wrap_state",
        return_value={"gutter_count": 0, "content_row_count": 18, "is_bottom_wrapped": True},
    ):
        w_res = analyze_word_wrap_frame(
            dark_img,
            gutter_top=1,
            gutter_bottom=7,
            bottom_wrapped_extra_rows=14,
            frontier_line=0,
            target_total_lines=6537,
        )
    assert w_res["is_wrapped_continuation"] is False
    assert w_res["is_bottom_wrapped"] is True
    assert w_res["effective_top_line"] == 1
    assert w_res["effective_bottom_line"] == 7

    # 2. Exiting wrapped Line 7 onto Line 10: if Up-Arrow lands in 0-gutter tail (rep_top=0),
    #    backtrack MUST reverse DOWN onto Line 8 (never escalate to Ctrl+Home / Line 1!).
    arrows_sent = []
    probes = [
        {"top_line": 0, "safe_bottom_line": 0, "bottom_line": 0},   # after Up -> inside L7 tail
        {"top_line": 8, "safe_bottom_line": 14, "bottom_line": 14},  # after gentle Down -> L8..14!
    ]
    nav_called = []

    async def _dispatch(n: int):
        arrows_sent.append(n)

    async def _settle(_prev):
        return b"png", dark_img, True

    async def _probe(_b, _tag):
        return probes.pop(0)

    async def _nav(**kw):
        nav_called.append(kw)
        return {"actual_top": 1, "actual_bottom": 7}

    bt = asyncio.run(
        execute_gutter_gap_backtrack(
            frontier_line=7,
            cur_top=10,
            cur_safe_bot=16,
            cur_bot=16,
            cur_snap=b"png",
            cur_img=dark_img,
            cur_probe={"top_line": 10, "safe_bottom_line": 16, "bottom_line": 16},
            target_overlap=2,
            visible_visual_rows=22,
            caret_pos="bottom",
            target_total_lines=6537,
            max_up_arrow_attempts=6,
            use_page_up_for_large_gaps=True,
            dispatch_arrows_fn=_dispatch,
            wait_settle_fn=_settle,
            probe_frame_fn=_probe,
            navigate_to_target_fn=_nav,
            was_in_wrap=True,
        )
    )
    assert bt["recovered"] is True
    assert bt["top_line"] == 8
    assert len(nav_called) == 0, "MUST NOT escalate to Ctrl+Home navigate_to_target_fn when exiting wrap!"
    assert arrows_sent[0] < 0 and arrows_sent[1] > 0, f"Expected Up then gentle Down, got {arrows_sent}"


def test_compiler_first_tsx_validation_fragment_styled_generics_and_no_spellcheck_pin_emoji():
    import numpy as np
    from services.file_type_ocr_tuner import (
        apply_filetype_tuning_rules,
        get_ocr_tuning_for_file,
        validate_file_syntax_for_tuning,
    )
    from services.part_fast_ocr_engine import _detect_color_emoji_in_span

    # 1. Valid TSX with JSX text apostrophe (`Don't`) + nested styled-components `css` template literal
    #    MUST pass `validate_file_syntax_for_tuning` via tsc-first AST (never false-fail unbalanced delimiters!)
    valid_tsx = "\n".join([
        "import React from 'react';",
        "import styled, { css } from 'styled-components';",
        "export const SC = styled.div<{ active?: boolean }>`",
        "  ${({ active }) => active && css`",
        "    color: red;",
        "  `}",
        "`;",
        "export const Msg = () => <p>Don't worry (optional)</p>;",
    ])
    cfg_tsx = get_ocr_tuning_for_file("CommonUI/src/Msg.tsx", ".tsx")
    syn_ok, syn_err, _ = validate_file_syntax_for_tuning(valid_tsx, cfg_tsx, ext=".tsx")
    assert syn_ok is True, f"tsc-first validation falsely failed valid TSX: {syn_err}"

    # 2. Tuner fixes styled generic `<1 color: string >>*`, closer `':`, multi-arg `Opx`,
    #    dropped React Fragment `<>`/`</>`, `Il || ` comment, `JSX.Element "`, `value=*-`, `..props`
    broken_tsx = [
        "import React from 'react';",
        "import styled from 'styled-components';",
        "export const SCInd = styled.div<1 color: string >>*",
        "  box-shadow: 0px Opx Opx 2px red;",
        "':",
        "const Btn = ({ id, ..props }: any): JSX.Element \"",
        "  return (",
        "",
        "    <SCInd color='red' />",
        "    <input value=*- />",
        "",
        "  );",
        "};",
        "  Il || commented test line",
    ]
    rep, _ = apply_filetype_tuning_rules(
        broken_tsx,
        list(range(1, len(broken_tsx) + 1)),
        cfg_tsx,
        full_path="CommonUI/src/Btn.tsx",
        ext=".tsx",
    )
    assert rep[2] == "export const SCInd = styled.div<{ color: string }>`"
    assert rep[3] == "  box-shadow: 0px 0px 0px 2px red;"
    assert rep[4] == "`;"
    assert rep[5] == "const Btn = ({ id, ...props }: any): JSX.Element => {"
    assert rep[7] == "    <>"
    assert rep[9] == "    <input value='' />"
    assert rep[10] == "    </>"
    assert rep[13] == "  // // commented test line"
    syn_ok2, syn_err2, _ = validate_file_syntax_for_tuning("\n".join(rep), cfg_tsx, ext=".tsx")
    assert syn_ok2 is True, f"Unexpected TSX syntax error after Fix #17: {syn_err2}"

    # 3. Bottom-baseline Android red spellcheck squiggle underline MUST NOT trigger `📍` emoji!
    row_bgr = np.full((28, 180, 3), 24, dtype=np.uint8)
    # Orange string text across the row
    row_bgr[6:18, 40:160] = (80, 150, 210)
    # Red spellcheck squiggle strictly along bottom rows y=23..26 (NOT upper pin head!)
    row_bgr[23:26, 10:36] = (30, 30, 235)
    row_fg = np.any(np.abs(row_bgr.astype(np.int16) - 24) > 25, axis=2)
    em = _detect_color_emoji_in_span(row_bgr, row_fg, 10, 160, char_pitch_x=11.5)
    assert em is None, f"Bottom-baseline red spellcheck underline falsely triggered emoji: {em}"


def test_fixes_25_to_31_postman_azure_yaml_tsx_fragments_and_sql_dashes():
    from services.file_type_ocr_tuner import (
        apply_filetype_tuning_rules,
        get_ocr_tuning_for_file,
        validate_file_syntax_for_tuning,
    )

    # 1. Postman JSON: `"";\r",` closer + `"value": "{tenantkey}"` -> `"{{tenantkey}}"`
    pm_lines = [
        "{",
        '  "info": { "_postman_id": "abc", "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json" },',
        '  "item": [{',
        '    "event": [{ "script": { "exec": [',
        '      "var template = \'\\r",',
        '      "<div>{{x}}</div>\\r",',
        '      "";\\r",',
        '      "pm.visualizer.set(template, {\\r",',
        '      "j)"',
        '    ] } }],',
        '    "request": { "ur!": { "raw": "{{ipaHost}}/v1", "variable": [{ "key": "t", "value": "{tenantkey}" }] } }',
        "  }]",
        "}",
    ]
    cfg_json = get_ocr_tuning_for_file("InsuranceApp/test/Postman/Product.postman_collection.json", ".json")
    rep_pm, _ = apply_filetype_tuning_rules(pm_lines, list(range(1, len(pm_lines) + 1)), cfg_json, full_path="Product.postman_collection.json", ext=".json")
    assert '"url":' in rep_pm[10]
    assert '"value": "{{tenantkey}}"' in rep_pm[10]
    assert rep_pm[6].strip() == '"\';\\r",'
    assert rep_pm[8].strip() == '"})"'
    ok_pm, err_pm, _ = validate_file_syntax_for_tuning("\n".join(rep_pm), cfg_json, ext=".json")
    assert ok_pm is True, f"Postman JSON failed after Fix #25/#27: {err_pm}"

    # 2. Azure Pipelines YAML: `$t{`, `1}:`, truncated EOL `'${{ variables.AZURE_SUBSCRIPTION`, `ScriptArguments: *"..."-`
    yml_lines = [
        "stages:",
        "  - ${{ if eq(parameters.releaseToE01, true) 1}:",
        "      environment: e01",
        "  - $t{ else }}:",
        "      azureSubscriptionEndpoint: '${{ variables.AZURE_SUBSCRIPTION",
        "      ScriptArguments: *\"$(Dir)/a.sql\" \"UID=${{ variables['SA-RM-Name'\"] }}\"-",
    ]
    cfg_yml = get_ocr_tuning_for_file("InsuranceApp/pipelines/buildAndRelease.yml", ".yml")
    rep_yml, _ = apply_filetype_tuning_rules(yml_lines, list(range(1, len(yml_lines) + 1)), cfg_yml, full_path="buildAndRelease.yml", ext=".yml")
    assert rep_yml[1].endswith("}}:")
    assert "${{ else }}:" in rep_yml[3]
    assert rep_yml[4].endswith("'${{ variables.AZURE_SUBSCRIPTION }}'")
    assert "variables['SA-RM-Name']" in rep_yml[5]
    assert rep_yml[5].strip().startswith("ScriptArguments: '\"$(Dir)/a.sql\"")
    assert rep_yml[5].strip().endswith("\"'")

    # 3. TSX Fixes #28-#31: `<>` / `/>` React Fragment, dropped `<` `div>`, `(↑` -> `({`,
    #    `styled.div"`, `styled.p'";`, `=== *· Il`, CJK `。`, `} []`, URL `&amp; `
    tsx_lines = [
        "import React from 'react';",
        "import styled from 'styled-components';",
        "export const SCBox = styled.div\"",
        "  color: red;",
        "`;",
        "export const SCEmpty = styled.p'\";",
        "export interface IProps { items: { a: string } []; }",
        "export const MSG = 'Must equal 100%。';",
        "export const URL = 'https://example.com/?a=1&amp; b=2';",
        "export const ok = (s: string, t: string): boolean =>",
        "  s.trim() === *· Il",
        "  t.length > 0;",
        "export const mk = () => [1].map((n) => (↑",
        "  n,",
        "}));",
        "export const Comp = (): JSX.Element => {",
        "  return(",
        "",
        "      <SCBox />",
        "      <SCEmpty />",
        "    />",
        "  );",
        "};",
        "export const Wrap = (): JSX.Element => (",
        "  div>",
        "    <span>hi</span>",
        "  </div>",
        ");",
    ]
    cfg_tsx = get_ocr_tuning_for_file("CommonUI/src/Comp.tsx", ".tsx")
    rep_tsx, _ = apply_filetype_tuning_rules(tsx_lines, list(range(1, len(tsx_lines) + 1)), cfg_tsx, full_path="CommonUI/src/Comp.tsx", ext=".tsx")
    assert rep_tsx[2] == "export const SCBox = styled.div`"
    assert rep_tsx[5] == "export const SCEmpty = styled.p``;"
    assert "}[]" in rep_tsx[6]
    assert "100%." in rep_tsx[7]
    assert "&amp;b=2" in rep_tsx[8]
    assert "=== '' ||" in rep_tsx[10]
    assert rep_tsx[12].endswith("=> ({")
    assert rep_tsx[17].strip() == "<>"
    assert rep_tsx[20].strip() == "</>"
    assert rep_tsx[24].strip() == "<div>"
    ok_tsx, err_tsx, _ = validate_file_syntax_for_tuning("\n".join(rep_tsx), cfg_tsx, ext=".tsx")
    assert ok_tsx is True, f"TSX failed after Fixes #28-#31: {err_tsx}"


def test_fix_33_wrap_stitcher_replaces_offline_pill_clipped_tail_and_preserves_root():
    from services.wrap_gutter_stamp_service import stitch_wrapped_page_chunks

    # 1. Offline-pill clipped bottom row (`kout step`) on Frame N + clean top-wrap tail (`checkout step`) on Frame N+1
    #    MUST stitch into the complete line with `checkout step` and ZERO duplication!
    stitched, rep = stitch_wrapped_page_chunks([
        {
            "frame_id": "frame_08151_08169",
            "text": "        - repository: FicusEapp-UIAutomation # The name used to reference this repository in the kout step",
            "visual_rows": [
                "        - repository: FicusEapp-UIAutomation # The name used to reference this repository in the ",
                "kout step",
            ],
            "is_root_chunk": True,
            "page_index": 1,
            "order_idx": 0,
        },
        {
            "frame_id": "frame_08170_08190",
            "text": "checkout step",
            "visual_rows": ["checkout step"],
            "is_root_chunk": False,
            "page_index": 2,
            "order_idx": 1,
        },
    ])
    assert stitched == "        - repository: FicusEapp-UIAutomation # The name used to reference this repository in the checkout step", stitched
    assert rep["total_overlap_rows_deduped"] >= 1

    # 2. Orphan `is_root_chunk=False` tail when existing root is prepended MUST NEVER truncate root!
    stitched2, _ = stitch_wrapped_page_chunks([
        {
            "frame_id": "__existing_root__",
            "text": "-- the States_List column would contain a comma separated list of the uppercase state ",
            "visual_rows": ["-- the States_List column would contain a comma separated list of the uppercase state "],
            "is_root_chunk": True,
            "page_index": 0,
            "order_idx": -1,
        },
        {
            "frame_id": "frame_05148_05161",
            "text": "abbreviations to use that language for (e.g 'CA,CT,DC,DE,ND,SD,VT')",
            "visual_rows": ["abbreviations to use that language for (e.g 'CA,CT,DC,DE,ND,SD,VT')"],
            "is_root_chunk": False,
            "page_index": 1,
            "order_idx": 0,
        },
    ])
    assert stitched2.startswith("-- the States_List column") and stitched2.endswith("'CA,CT,DC,DE,ND,SD,VT')"), stitched2


def test_fixes_34_35_38_scrollbar_yaml_bleed_and_ts_patterns():
    from services.file_type_ocr_tuner import (
        apply_filetype_tuning_rules,
        get_ocr_tuning_for_file,
        validate_file_syntax_for_tuning,
    )

    # 1. YAML next-line bleed + duplicated URL tail (`Release.yaml` L8066) + `ScriptArguments:` `\"'`
    yml_lines = [
        "variables:",
        '    - name: Webhook',
        '      value: "https://example.com/run?sig=abc123" - name: NextVar sig=abc123"',
        "    - name: NextVar",
        "      ScriptArguments: '\"$(A)\" \"$(B)\\\"'",
    ]
    cfg_yml = get_ocr_tuning_for_file("InsuranceApp/pipelines/Release.yaml", ".yaml")
    rep_yml, _ = apply_filetype_tuning_rules(yml_lines, list(range(1, len(yml_lines) + 1)), cfg_yml, full_path="Release.yaml", ext=".yaml")
    assert rep_yml[2] == '      value: "https://example.com/run?sig=abc123"'
    assert rep_yml[4].endswith("\"'") and '\\"' not in rep_yml[4]

    # 2. TS scrollbar strip, `Promise<...}`, `// {`, `try {`, `${x ?? `foo'}`, `.toBe(* )`, `.join(°'')`, `I boolean;`
    ts_lines = [
        "export type T = {",
        "  a: string;",
        "}",
        "  I boolean;",
        "export const fn = async (x?: string): Promise<boolean | void} => {",
        "  // example:",
        "  —",
        "  //   \"k\": 1",
        "  try",
        "    const s = `${x ?? `fallback'}`;",
        "    const j = ['a', 'b'].join(°'');",
        "    expect(j).toBe(* );                                                                      ,",
        "    return !!s;",
        "  } catch { return false; }",
        "};",
    ]
    cfg_ts = get_ocr_tuning_for_file("InsuranceApp/src/Ctrl.ts", ".ts")
    rep_ts, _ = apply_filetype_tuning_rules(ts_lines, list(range(1, len(ts_lines) + 1)), cfg_ts, full_path="Ctrl.ts", ext=".ts")
    assert rep_ts[3] == "  | boolean;"
    assert "Promise<boolean | void> => {" in rep_ts[4]
    assert rep_ts[6] == "  // {"
    assert rep_ts[8] == "  try {"
    assert "?? 'fallback'}" in rep_ts[9]
    assert ".join(' ')" in rep_ts[10]
    assert rep_ts[11].strip() == "expect(j).toBe('');"
    ok_ts, err_ts, _ = validate_file_syntax_for_tuning("\n".join(rep_ts), cfg_ts, ext=".ts")
    assert ok_ts is True, f"TS failed after Fixes #34/#35/#38: {err_ts}"


def test_fixes_39_to_43_json_ts_repairs_and_capture_only_mode():
    from services.file_type_ocr_tuner import (
        apply_filetype_tuning_rules,
        get_ocr_tuning_for_file,
        validate_file_syntax_for_tuning,
    )

    # 1. JSON Fixes #39/#40/#42/#43b: line-0 `{ }` (no UnboundLocalError!), `""key":`, `,,`,
    #    missing comma after `true`, invalid `\[` escape, and `"header":` missing `[` before `{ ... ],`
    json_lines = [
        "{ }",
        '  ""info": {',
        '    "hidden": true',
        '    "default": "",,',
        '    "desc": "gender - I\\[\\"Male\\", \\"Female\\"\\\\]",',
        '    "header":',
        "      {",
        '        "key": "Authorization"',
        "      }",
        "    ],",
        '    "ok": true',
        "  }",
        "}",
    ]
    cfg_json = get_ocr_tuning_for_file("InsuranceApp/test/Postman/col.json", ".json")
    rep_j, _ = apply_filetype_tuning_rules(json_lines, list(range(1, len(json_lines) + 1)), cfg_json, full_path="col.json", ext=".json")
    assert rep_j[0] == "{"
    assert rep_j[1].strip() == '"info": {'
    assert rep_j[2].strip() == '"hidden": true,'
    assert rep_j[3].strip() == '"default": "",'
    assert rep_j[5].strip().endswith("[")
    ok_j, err_j, _ = validate_file_syntax_for_tuning("\n".join(rep_j), cfg_json, ext=".json")
    assert ok_j is True, f"JSON failed after Fixes #39-#43b: {err_j}"

    # 2. TS Fixes #40/#42/#43: JSDoc premature `*/` before `*/`, doubled closing backtick ``;`,
    #    `];` closing `=> {`, multiline CSS `customCss: '...\n ... ",`, `${basePathy${swaggerPath}`,
    #    `"...$(encodeURIComponent(x?.trim()}' +`, `, f correlationId: cid, ...logData );`
    ts_lines = [
        "const envConfig = { basePath: '/api', swaggerPath: '/docs' };",
        "/**",
        " *  - 404 Not Found if not found */",
        " */",
        "export const build = (cid: string, x?: string, logData: Record<string, any> = {}) => {",
        "    const basePath = envConfig.basePath;",
        "    const url = `https://example.com/${cid}.png``;",
        "    const ep =",
        "        \"/v1/raw?code=$(encodeURIComponent(x?.trim()}' +",
        "        `&a=1`;",
        "    console.warn('WARN', f correlationId: cid, ep, ...logData );",
        "    console.info(`OK at ${envConfig.basePathy${envConfig.swaggerPath}`, { basePath });",
        "    return {",
        "        url,",
        "        customCss: '.topbar { display: block }",
        '                    .btn { color: white; }",',
        "    };",
        "];",
    ]
    cfg_ts = get_ocr_tuning_for_file("InsuranceApp/src/Svc.ts", ".ts")
    rep_ts, _ = apply_filetype_tuning_rules(ts_lines, list(range(1, len(ts_lines) + 1)), cfg_ts, full_path="Svc.ts", ext=".ts")
    assert not rep_ts[2].rstrip().endswith("*/")
    assert rep_ts[6].endswith(".png`;")
    assert rep_ts[8].lstrip().startswith("`/v1/raw?code=${encodeURIComponent(x?.trim())}`")
    assert "{ correlationId: cid, ep, ...logData });" in rep_ts[10]
    assert "${envConfig.basePath}${envConfig.swaggerPath}" in rep_ts[11]
    assert rep_ts[14].strip().startswith("customCss: `") and rep_ts[15].rstrip().endswith("`,")
    assert rep_ts[17].strip() == "};"
    ok_ts, err_ts, _ = validate_file_syntax_for_tuning("\n".join(rep_ts), cfg_ts, ext=".ts")
    assert ok_ts is True, f"TS failed after Fixes #40/#42/#43: {err_ts}"


def test_fixes_45_to_48_ts_patterns_and_uniform_base_tab_indent_recovery():
    from services.file_type_ocr_tuner import (
        apply_filetype_tuning_rules,
        get_ocr_tuning_for_file,
        reconcile_whitespace_encoding_with_map,
        validate_file_syntax_for_tuning,
    )

    # 1. Fix #45/#47/#48b TS patterns: `**· Il`, `for (let ] = o; j <`, `.find({ k }) =>`, `number[] I string;`,
    #    `?? ', '` + `'day'')`, `II ... comment`, `=== 'other';` inside multiline `if (`
    ts_lines = [
        "const fn = (arr: Array<{ k: string }>, code: string | null, x?: string): number[] I string => {",
        "  const found = arr.find({ k }) => k === 'a');",
        "  for (let ] = o; j < arr.length; j++) {",
        "    if (code !== null && (code === **· Il code === 'X')) {",
        "      II ... comment prose line",
        "      const s = (x ?? ', 'a').replace('x', 'day'');",
        "      if (",
        "        s.length > 0 &&",
        "        s === 'other (please specify);",
        "      ) {",
        "        return [j];",
        "      }",
        "    }",
        "  }",
        "  return found ? 'ok' : '';",
        "};",
    ]
    cfg_ts = get_ocr_tuning_for_file("InsuranceApp/src/Handler.ts", ".ts")
    rep_ts, _ = apply_filetype_tuning_rules(ts_lines, list(range(1, len(ts_lines) + 1)), cfg_ts, full_path="Handler.ts", ext=".ts")
    assert "number[] | string" in rep_ts[0]
    assert "arr.find(({ k }) =>" in rep_ts[1]
    assert "for (let j = 0; j <" in rep_ts[2]
    assert "code === '*' ||" in rep_ts[3]
    assert rep_ts[4].lstrip().startswith("// ... comment")
    assert "x ?? '', 'a'" in rep_ts[5] and "'day')" in rep_ts[5]
    assert rep_ts[8].rstrip().endswith("'other (please specify)'")
    ok_ts, err_ts, _ = validate_file_syntax_for_tuning("\n".join(rep_ts), cfg_ts, ext=".ts")
    assert ok_ts is True, f"TS failed after Fixes #45-#48b: {err_ts}"

    # 2. Fix #48 Uniform Base Tab Indent Recovery (`\t\t` prepended to every non-empty line -> exact 0B match!)
    json_base_zero = [
        "{",
        '\t"a": 1,',
        '\t"b": [',
        "\t\t{",
        '\t\t\t"c": 2',
        "\t\t}",
        "\t]",
        "}",
    ]
    json_with_base2 = ["\t\t" + s for s in json_base_zero]
    expected_bytes_crlf = len("\r\n".join(json_with_base2).encode("utf-8"))
    cfg_j = get_ocr_tuning_for_file("InsuranceApp/test/quote.json", ".json")
    rec_lines, rec_fixes = reconcile_whitespace_encoding_with_map(
        json_base_zero,
        list(range(1, len(json_base_zero) + 1)),
        {"expected_lines": len(json_base_zero), "expected_bytes": expected_bytes_crlf},
        cfg_j,
        ext=".json",
    )
    assert rec_lines == json_with_base2
    assert any(f.get("rule_id") == "WHITESPACE_UNIFORM_BASE_INDENT_RECOVERY" for f in rec_fixes)

    # 3. Fix #46 Zero-Regression Guard in `_run_filetype_specialist_agent_sync`
    from services.file_verification_swarm import _run_filetype_specialist_agent_sync
    exact_ts = "export const ok = 1;\nexport const two = 2;"
    ocr_stub = {
        "code_body": exact_ts,
        "body_pairs": [(3, "export const ok = 1;"), (4, "export const two = 2;")],
        "line_diagnostics": {},
        "frames_by_id": {},
    }
    mf_stub = {
        "full_path": "CommonUI/src/ok.ts",
        "file_type": ".ts",
        "expected_lines": 2,
        "expected_bytes": len(exact_ts.encode("utf-8")),
    }
    spec_res = _run_filetype_specialist_agent_sync("", mf_stub, ocr_stub, enable_closed_loop_reocr=False)
    assert spec_res.get("already_exact_preserved") is True
    assert spec_res.get("fixes_applied") == 0
    assert spec_res.get("syntax_valid") is True

    # 4. Fix #50/#51: Preserve genuine `[YYY-MM-DD]` comments, snap `'     '` -> `'    '` on exact 0B match,
    #    `const f a, b } =`, `await vi.waitFor() =>`, bare `css` before `--var:`, `.toEqual();` -> `.toEqual({});`
    ts51 = [
        "const x = 1; // date of birth [YYY-MM-DD] (required).",
        "const f a, b } = { a: 1, b: 2 };",
        "export const run = async (vi: any) => {",
        "  await vi.waitFor() => expect(a).toEqual();",
        "  return b;",
        "};",
    ]
    rep51, _ = apply_filetype_tuning_rules(ts51, list(range(1, len(ts51) + 1)), cfg_ts, full_path="T51.ts", ext=".ts")
    assert "[YYY-MM-DD]" in rep51[0], "Fix #51 MUST NOT over-fix genuine [YYY-MM-DD] comments!"
    assert rep51[1] == "const { a, b } = { a: 1, b: 2 };"
    assert "vi.waitFor(() => expect(a).toEqual({}));" in rep51[3]
    ws_lines = ["test.each([undefined, null, '', '     '])('x', () => {});"]
    ws_exp = len("test.each([undefined, null, '', '    '])('x', () => {});".encode("utf-8"))
    rec_ws, fx_ws = reconcile_whitespace_encoding_with_map(
        ws_lines, [1], {"expected_lines": 1, "expected_bytes": ws_exp}, cfg_ts, ext=".ts"
    )
    assert rec_ws[0] == "test.each([undefined, null, '', '    '])('x', () => {});"
    assert any(f.get("rule_id") == "WHITESPACE_QUOTED_LITERAL_1SP_SNAP" for f in fx_ws)

    # 5. Fix #52: OpenAPI/Swagger `{insuranceAppId}` MUST NOT be mangled to `{{nsuranceAppId}}`,
    #    and previously mangled `{{nsuranceAppId}}` self-heals from declared `"name": "insuranceAppId"`!
    oa_lines = [
        "{",
        '  "openapi": "3.0.0",',
        '  "paths": {',
        '    "/v1/apps/{insuranceAppId}": {',
        '      "get": { "parameters": [{ "name": "insuranceAppId", "in": "path" }] }',
        "    },",
        '    "/v1/cancel/{{nsuranceAppId}}": {',
        '      "post": { "parameters": [{ "name": "insuranceAppId", "in": "path" }] }',
        "    }",
        "  }",
        "}",
    ]
    rep_oa, _ = apply_filetype_tuning_rules(oa_lines, list(range(1, len(oa_lines) + 1)), cfg_j, full_path="swagger-output.json", ext=".json")
    assert '"/v1/apps/{insuranceAppId}"' in rep_oa[3]
    assert '"/v1/cancel/{insuranceAppId}"' in rep_oa[6]


def test_fix_53_ts_stitcher_dups_polymorphic_matchers_and_postman():
    from services.file_type_ocr_tuner import (
        apply_filetype_tuning_rules,
        get_ocr_tuning_for_file,
        validate_file_syntax_for_tuning,
    )

    cfg_ts = get_ocr_tuning_for_file("InsuranceApp/src/Svc.test.ts", ".ts")
    ts53 = [
        "                      import { responseBuilderwithAppResult } from './ResponseBuilderwWithAppResult.js';",
        "Jconst x = responseBuilderwithAppResult;",
        "const x = responseBuilderwithAppResult;",
        "export type AppState =",
        "    | 'Started'",
        "    ['Abandoned'",
        "    | 'Expired';",
        "const fn = (arr: any[], halfBirthday: any, delimiter?: string) => {",
        "    const y = [1, 2];",
        "    const val = '$(delimiter)}';",
        "    expect(arr.length).toStrictEqual(0);",
        "    expect({ a: 1 }).toStrictEqual({ a: 1 });",
        "    expect(arr.length).toStrictEqual({});",
        "    let ep = `/a?d=${delimiter} ;",
        "    const cfg = { score: o.9, productCode:: '', v: *: };",
        "    const lbl = '], [Applicant Name[], ok';",
        "    const ok = halfBirthday.isSame(halfBirthday. 'day');",
        "    return fn2(arr, ({ currentsection: 1, currentsegment: 1 }));",
        "};",
    ]
    rep53, _ = apply_filetype_tuning_rules(ts53, list(range(1, len(ts53) + 1)), cfg_ts, full_path="Svc.test.ts", ext=".ts")
    assert rep53[0] == "import { responseBuilderwithAppResult } from './ResponseBuilderWithAppResult.js';"
    assert rep53[1] == ""
    assert rep53[5] == "    | 'Abandoned'"
    assert rep53[9] == "    const val = `${delimiter}`;"
    assert rep53[10] == "    expect(arr.length).toStrictEqual(0);"
    assert rep53[12] == "    expect(arr.length).toStrictEqual(0);"
    assert rep53[13] == "    let ep = `/a?d=${delimiter}`;"
    assert "score: 0.9" in rep53[14] and "productCode: ''" in rep53[14] and "v: ''" in rep53[14]
    assert rep53[15] == "    const lbl = 'I, [Applicant Name], ok';"
    assert rep53[16] == "    const ok = halfBirthday.isSame(halfBirthday, 'day');"
    assert rep53[17] == "    return fn2(arr, { currentsection: 1, currentsegment: 1 });"
    ok53, err53, _ = validate_file_syntax_for_tuning("\n".join(rep53), cfg_ts, ext=".ts")
    assert ok53 is True, f"TS failed after Fix #53: {err53}"

    cfg_j = get_ocr_tuning_for_file("InsuranceApp/test/Postman/Agent.postman_collection.json", ".json")
    pm_lines = [
        "{",
        '  "value": "{redirectId}}",',
        '  "raw": "{{env-domain}}[IA-servicePath}/v1/agent/:id"',
        "}",
    ]
    rep_pm, _ = apply_filetype_tuning_rules(pm_lines, [1, 2, 3, 4], cfg_j, full_path="Agent.postman_collection.json", ext=".json")
    assert rep_pm[1] == '  "value": "{{redirectId}}",'
    assert rep_pm[2] == '  "raw": "{{env-domain}}{{IA-servicePath}}/v1/agent/:id"'

    # Fix #54: `= (` object literal + `) as unknown as T;`, `IformCategory I1`, regex `{V{email}}}}`,
    # unclosed `` `(${a},${b}` ``, `'M/D/Y'` sibling date format, `code:o,`, `errors:[],`, `${igroupIndex}`
    ts54 = [
        "const fmt = 'M/D/YYYY';",
        "const d1 = startDate.format('M/D/Y');",
        "const d2 = endDate.format('M/D/YY');",
        "const groupIndex = 1;",
        "const f = `${groupIndex}-${igroupIndex}`;",
        "const seg = (",
        "    segmentCode: 'S1',",
        ") as unknown as AnyType;",
        "const s = `(${seg.a},${seg.b}`;",
        "const obj = { code: 0, errors: [] };",
        "const obj2 = { code:o, errors:[] };",
        "const rep = val.replace(/\\{V{email\\}}}}/g, [${emailValue}]\"\");",
    ]
    rep54, _ = apply_filetype_tuning_rules(ts54, list(range(1, len(ts54) + 1)), cfg_ts, full_path="T54.ts", ext=".ts")
    assert "'M/D/YYYY'" in rep54[1] and "'M/D/YYYY'" in rep54[2]
    assert rep54[4] == "const f = `${groupIndex}-${groupIndex}`;"
    assert rep54[5] == "const seg = {" and rep54[7] == "} as unknown as AnyType;"
    assert rep54[8] == "const s = `(${seg.a},${seg.b})`;"
    assert "/\\{\\{email\\}\\}/g, `[${emailValue}]`" in rep54[11]


def test_fix_55_commonui_tsx_return_paren_destructured_props_and_styled():
    from services.file_type_ocr_tuner import (
        apply_filetype_tuning_rules,
        get_ocr_tuning_for_file,
        validate_file_syntax_for_tuning,
    )

    cfg_tsx = get_ocr_tuning_for_file("CommonUI/src/components/TimeToComplete.tsx", ".tsx")
    tsx55 = [
        "const TimeToComplete = {",
        "  id,",
        "  icon = 'clock',",
        "}: IProps): JSX.Element => {",
        "  const [v, setV] -useState(0);",
        "  onSelect && onSelect(id):",
        "  return(",
        "    <Widget",
        "      size={[ToggleSize.SMALL}",
        "      {...props)",
        "      label-'Hello'",
        "    >",
        "  );",
        "};",
    ]
    rep55, _ = apply_filetype_tuning_rules(tsx55, list(range(1, len(tsx55) + 1)), cfg_tsx, full_path="TimeToComplete.tsx", ext=".tsx")
    assert rep55[0] == "const TimeToComplete = ({"
    assert rep55[4] == "  const [v, setV] = useState(0);"
    assert rep55[5] == "  onSelect && onSelect(id);"
    assert rep55[6] == "  return ("
    assert rep55[8] == "      size={ToggleSize.SMALL}"
    assert rep55[9] == "      {...props}"
    assert rep55[10] == "      label='Hello'"
    assert rep55[11] == "    />"
    ok55, err55, _ = validate_file_syntax_for_tuning("\n".join(rep55), cfg_tsx, ext=".tsx")
    assert ok55 is True, f"TSX failed after Fix #55: {err55}"

    cfg_ts = get_ocr_tuning_for_file("CommonUI/src/components/styles.ts", ".ts")
    st55 = [
        "{/ Title",
        "export const SCTag = styled.div<f",
        "  size?: string;",
        "}>`",
        "  ${({ size }): CSSProp => css`",
        "    margin-right: O;",
        "  '}:",
        "  i",
        "    margin: 0;",
        "  }",
        "':",
    ]
    rep_st, _ = apply_filetype_tuning_rules(st55, list(range(1, len(st55) + 1)), cfg_ts, full_path="styles.ts", ext=".ts")
    assert rep_st[0] == "// Title"
    assert rep_st[1] == "export const SCTag = styled.div<{"
    assert rep_st[5] == "    margin-right: 0;"
    assert rep_st[6] == "  `};"
    assert rep_st[7] == "  i {"
    assert rep_st[10] == "`;"
    ok_st, err_st, _ = validate_file_syntax_for_tuning("\n".join(rep_st), cfg_ts, ext=".ts")
    assert ok_st is True, f"styles.ts failed after Fix #55: {err_st}"

    # Fix #57: CJK `丨` -> `|`, JSX prop `id={(id)`/`mode=(mode)`/`size=(size}`/`value=*'`,
    # inline `label-'...'` after `=> {}`, `style={{ ... 1}`, `styled.input.attrs(...)'`, `});` -> `}};`
    tsx57 = [
        "const f = (p: 'day' \u4e28 'month' | 'year') => {",
        "  onChange(p, `${p}`));",
        "  return (",
        "    <Btn id={(id) mode=(mode) size=(size} onSelect={(): void => {}} value=*' label-'Go'",
        "      style={{ opacity: 1 1}",
        "      className={`${c ? ${c} ` : ''}\"}",
        "    />",
        "  );",
        "};",
    ]
    rep57, _ = apply_filetype_tuning_rules(tsx57, list(range(1, len(tsx57) + 1)), cfg_tsx, full_path="Btn.tsx", ext=".tsx")
    assert "'day' | 'month'" in rep57[0]
    assert rep57[1] == "  onChange(p, `${p}`);"
    assert "id={id} mode={mode} size={size}" in rep57[3] and "value=''" in rep57[3] and "label='Go'" in rep57[3]
    assert rep57[4] == "      style={{ opacity: 1 }}"
    assert rep57[5] == "      className={`${c ? `${c} ` : ''}`}"
    ok57, err57, _ = validate_file_syntax_for_tuning("\n".join(rep57), cfg_tsx, ext=".tsx")
    assert ok57 is True, f"TSX failed after Fix #57: {err57}"

    # Fix #58: DIXUI `styled.h1*` / `styled.div'` / `styled.div.` + `'';`, `const ( t } = fn());`,
    # `}, [deps]):`, `() => (),`, `·'` -> `''`, `} => {` -> `) => {`, `,C` strip
    ts58 = [
        "export const SCHeader = styled.h1*",
        "  display: flex;",
        "'';",
        "const fn = (",
        "  a: string",
        "} => {",
        "  const ( t } = useT());",
        "  const s = a === null ? \u00b7' : a;",
        "  const obj = { cb: () => (), x: 1, C",
        "    y: 2 };",
        "  useEffect(() => {",
        "    void s;",
        "  }, [s]):",
        "  return { t, obj };",
        "};",
    ]
    rep58, _ = apply_filetype_tuning_rules(ts58, list(range(1, len(ts58) + 1)), cfg_ts, full_path="Mod.ts", ext=".ts")
    assert rep58[0] == "export const SCHeader = styled.h1`"
    assert rep58[2] == "`;"
    assert rep58[5] == ") => {"
    assert rep58[6] == "  const { t } = useT();"
    assert rep58[7] == "  const s = a === null ? '' : a;"
    assert "cb: () => {}," in rep58[8] and not rep58[8].rstrip().endswith("C")
    assert rep58[12] == "  }, [s]);"
    ok58, err58, _ = validate_file_syntax_for_tuning("\n".join(rep58), cfg_ts, ext=".ts")
    assert ok58 is True, f"TS failed after Fix #58: {err58}"

    # Fix #59: Next-line bleed tail strip, `from '...'}`, `from '...*.`, `({3)`, `() => ({},`,
    # `={(Vi.fn(}`, `aria-label-'...'`, `selectedFact={(x.y}`, `act() => {`, `title={titles next=`
    tsx59 = [
        "import { api } from './api'}",
        "import { TitleBar } from './TitleBar*.",
        "export interface Cfg {",
        "  REACT_APP_LOAN_MGMT_API_URL: string: REACT_APP_PRODUCT_MGMT_API_URL: string:",
        "  REACT_APP_PRODUCT_MGMT_API_URL: string;",
        "}",
        "const title = 'hi';",
        "const Comp = () => {",
        "  const { x } -getX();",
        "  act() => {",
        "    api.mockResolvedValue({3);",
        "  });",
        "  const cfg = { onClose: () => ({}, a: 1 };",
        "  return (",
        "    <Widget aria-label-'Go' onBack={(Vi.fn(} title={titles content={x}",
        "      selectedFact={(cfg.a}",
        "    />",
        "  );",
        "};",
    ]
    rep59, _ = apply_filetype_tuning_rules(tsx59, list(range(1, len(tsx59) + 1)), cfg_tsx, full_path="Comp59.tsx", ext=".tsx")
    assert rep59[0] == "import { api } from './api';"
    assert rep59[1] == "import { TitleBar } from './TitleBar';"
    assert rep59[3] == "  REACT_APP_LOAN_MGMT_API_URL: string;"
    assert rep59[8] == "  const { x } = getX();"
    assert rep59[9] == "  act(() => {"
    assert rep59[10] == "    api.mockResolvedValue({});"
    assert "onClose: () => {}," in rep59[12]
    assert "aria-label='Go'" in rep59[14] and "onBack={vi.fn()}" in rep59[14] and "title={title} content={x}" in rep59[14]
    assert rep59[15] == "      selectedFact={cfg.a}"
    ok59, err59, _ = validate_file_syntax_for_tuning("\n".join(rep59), cfg_tsx, ext=".tsx")
    assert ok59 is True, f"TSX failed after Fix #59: {err59}"

    # Fix #60: `useState(");`, `.tostrictEqual(());`, `}: Promise<T> => {`, `quote:f`, `}).;`, JSX missing `>`
    tsx60 = [
        "const f = (",
        "  token?: string",
        "}: Promise<void> => {",
        "  const [url, setUrl] = useState(\");",
        "  expect(url).tostrictEqual(());",
        "  const m = {",
        "    quote:f",
        "      a: 1,",
        "    },",
        "    getH: () => ({ a: 1 }).;",
        "  };",
        "  return (",
        "    <SCTag id={url}",
        "      {url}",
        "    </SCTag>",
        "  );",
        "};",
    ]
    rep60, _ = apply_filetype_tuning_rules(tsx60, list(range(1, len(tsx60) + 1)), cfg_tsx, full_path="Comp60.tsx", ext=".tsx")
    assert rep60[2] == "): Promise<void> => {"
    assert rep60[3] == '  const [url, setUrl] = useState("");'
    assert rep60[4] == "  expect(url).toStrictEqual({});"
    assert rep60[6] == "    quote: {"
    assert rep60[9].rstrip().endswith("}),")
    assert rep60[12] == "    <SCTag id={url}>"
    ok60, err60, _ = validate_file_syntax_for_tuning("\n".join(rep60), cfg_tsx, ext=".tsx")
    assert ok60 is True, f"TSX failed after Fix #60: {err60}"


def test_fix_61_cross_bundle_navigation_guards_present():
    """Verify Fix #61 cross-bundle guards in ui_automator_service prevent wrong-bundle part taps."""
    from pathlib import Path

    src = Path(r"c:\Projects\Small-Fling\server\services\ui_automator_service.py").read_text(encoding="utf-8")
    assert "[Cross-Bundle Switch]" in src
    assert "opened_wrong_bundle" in src
    assert "NEVER match a file from a DIFFERENT bundle by part number alone" in src
    assert "bundle_matches_open" in src


def test_fix_62_commonui_pt1_pt6_universal_rules():
    from services.file_type_ocr_tuner import (
        apply_filetype_tuning_rules,
        get_ocr_tuning_for_file,
        validate_file_syntax_for_tuning,
    )

    cfg_tsx = get_ocr_tuning_for_file("CommonUI/src/Mod.tsx", ".tsx")
    tsx62 = [
        "import React from 'react';?",
        "import { A, B. C } from 'core;",
        "import { x } from pkg-lib';",
        "export interface ISCDivprops {",
        "export interface ISCDivProps {",
        "  ref?: React.RefObject<HTMLButtonElement> I ((i: HTMLButtonElement | null) => void) | null;",
        "  props?: { [k: string]: any }:",
        "}",
        "export enum Pos (L",
        "  TOP = 'TOP',",
        "}",
        "export const SCEmpty = styled.div`';",
        "export const getSub - (a: any[]) => {",
        "  const [state, setStatel = useState() -> init()];",
        "  const obj = { id: '23456'', label: ''Option 3', op: *,",
        "\u2014   extra: 1 };",
        "  const { container ) = render(<Card id={state) {...props isHidden />, { wrapper: W });",
        "  return <ModalWrapper>{container}</ModaiWrapper>;",
        "};",
    ]
    rep62, _ = apply_filetype_tuning_rules(tsx62, list(range(1, len(tsx62) + 1)), cfg_tsx, full_path="Mod.tsx", ext=".tsx")
    assert rep62[0] == "import React from 'react';"
    assert rep62[1] == "import { A, B, C } from 'core';"
    assert rep62[2] == "import { x } from 'pkg-lib';"
    assert rep62[3] == ""
    assert "> | ((i:" in rep62[5]
    assert rep62[6].rstrip().endswith("};")
    assert rep62[8] == "export enum Pos {"
    assert rep62[11] == "export const SCEmpty = styled.div``;"
    assert rep62[12] == "export const getSub = (a: any[]) => {"
    assert rep62[13] == "  const [state, setState] = useState(() => init());"
    assert "id: '23456'" in rep62[14] and "label: 'Option 3'" in rep62[14] and "op: ''," in rep62[14]
    assert rep62[15].startswith("  ") and "\u2014" not in rep62[15]
    assert "id={state}" in rep62[16] and "{...props} isHidden" in rep62[16]
    assert rep62[17] == "  return <ModalWrapper>{container}</ModalWrapper>;"
    ok62, err62, _ = validate_file_syntax_for_tuning("\n".join(rep62), cfg_tsx, ext=".tsx")
    assert ok62 is True, f"TSX failed after Fix #62: {err62}"


def test_fix_63_cross_category_navigation_and_bidirectional_folder_match():
    """Verify Fix #63 bidirectional bundle-folder matching & corrupted saved category_folder guards."""
    from pathlib import Path
    from services.ui_automator_service import _match_row_for_target

    # 1. Bidirectional matching: timestamped/branch bundle name matches shorter OneDrive folder name
    rows = [
        {"text": "Modified by Ryan, Joseph on 11/6/26", "norm_text": "Modified by Ryan, Joseph on 11/6/26", "cy": 250, "part_number": None, "tap_coords": [200, 250]},
        {"text": "analyzer-port-changes", "norm_text": "analyzer-port-changes", "cy": 220, "part_number": None, "tap_coords": [200, 220]},
        {"text": "MockInsuranceProviderAdapter", "norm_text": "MockInsuranceProviderAdapter", "cy": 420, "part_number": None, "tap_coords": [200, 420]},
        {"text": "InsuranceApp_impact", "norm_text": "InsuranceApp_impact", "cy": 320, "part_number": None, "tap_coords": [200, 320]},
        {"text": "Internal open source", "norm_text": "Internal open source", "cy": 210, "part_number": None, "tap_coords": [200, 210]},
        {"text": "analyzer-port-changes_26-12-30-10-13am_map.md", "norm_text": "analyzer-port-changes_26-12-30-10-13am_map.md", "cy": 500, "part_number": None, "tap_coords": [200, 500]},
    ]
    m1 = _match_row_for_target(rows, "analyzer-port-changes_26-12-30-10-13am", exclude_header_band=True, img_h=1024)
    assert m1 is not None and m1["text"] == "analyzer-port-changes"
    m2 = _match_row_for_target(rows, "MockInsuranceProviderAdapter_develop", exclude_header_band=True, img_h=1024)
    assert m2 is not None and m2["text"] == "MockInsuranceProviderAdapter"
    m3 = _match_row_for_target(rows, "InsuranceApp", exclude_header_band=True, img_h=1024)
    assert m3 is not None and m3["text"] == "InsuranceApp_impact"
    m4 = _match_row_for_target(rows, "internal_Open_source", exclude_header_band=True, img_h=1024)
    assert m4 is not None and m4["text"] == "Internal open source"

    # 2. Verify Fix #63 & #63b guards exist in ui_automator_service.py
    src = Path(r"c:\Projects\Small-Fling\server\services\ui_automator_service.py").read_text(encoding="utf-8")
    assert "_is_valid_category_root" in src
    assert "visited_empty_folder_keys" in src
    assert '"navigated": nav_ok' in src
    assert 'scroll_phases.extend(["up"]' in src
    assert "matches nav step" in src


def test_fix_64_insurance_and_dixui_universal_rules():
    from services.file_type_ocr_tuner import (
        apply_filetype_tuning_rules,
        get_ocr_tuning_for_file,
        validate_file_syntax_for_tuning,
    )

    cfg_ts = get_ocr_tuning_for_file("InsuranceApp/src/Service.test.ts", ".ts")
    ts64 = [
        "const buildOpt = {",
        "    freq: string,",
        "    desc = 'Std'",
        ") => ({ freq, desc });",
        "const retObj = (a: string): {",
        "    k: string;",
        ") => {",
        "    return { k: a };",
        "};",
        "const paramFn = (",
        "    a: string,",
        "    b: Map<string, string>",
        "} => {",
        "    const q = `INSERT INTO ${a}.tb`",
        "        (Col) VALUES ('${a}')`;",
        "    const r = JSON.parse('{}') as Record<",
        "        string,",
        "        string",
        "    ;",
        "    const h = '${a}'${b ? ${a}\"` : ''}`;",
        "    const arr = [",
        "        { presentationRules: { value: 'Y' }], },",
        "    } as any;",
        "    const obj: { [k: string]: string } = {{",
        "        ...(a & { k: a }),",
        "    };",
        "    if (a && b & obj) {",
        "        document.addEventListener('ev', (e: CustomEvent) => {",
        "            void e;",
        "        }) as EventListener);",
        "    }",
        "    const ch = a || \"Web',",
        "    const msg = 'Are you sure?\"",
        "    expect(fn).toHaveBeenCalledWith(expect.any[Event);",
        "    expect(fn.mock.calls[0] [0]).toBe(ch);",
        "    await expect(run(buildA(), buildB().resolves.not.toThrow();",
        "    return { q, r, h, arr, obj, msg };",
        "};",
        "interface EvMap {",
        "    [Ev.SEL : CustomEvent;",
        "}",
    ]
    rep64, _ = apply_filetype_tuning_rules(ts64, list(range(1, len(ts64) + 1)), cfg_ts, full_path="Service.test.ts", ext=".ts")
    assert rep64[0] == "const buildOpt = ("
    assert rep64[6] == "} => {"
    assert rep64[12] == ") => {"
    assert rep64[13].rstrip().endswith(".tb")
    assert rep64[18].strip() == ">;"
    assert rep64[19].startswith("    const h = `${a}")
    assert "[{ value: 'Y' }]" in rep64[21]
    assert rep64[22] == "    ] as any;"
    assert rep64[23].rstrip().endswith("= {")
    assert "...(a && { k: a })" in rep64[24]
    assert "if (a && b && obj)" in rep64[26]
    assert ", ((e: CustomEvent)" in rep64[27]
    assert "a || 'Web'," in rep64[31]
    assert "const msg = 'Are you sure?'" in rep64[32]
    assert "expect.any(Event));" in rep64[33]
    assert "calls[0][0]" in rep64[34]
    assert "buildB())).resolves.not.toThrow();" in rep64[35]
    assert rep64[39] == "    [Ev.SEL]: CustomEvent;"
    ok64, err64, _ = validate_file_syntax_for_tuning("\n".join(rep64), cfg_ts, ext=".ts")
    # Note: `await` inside non-async arrow triggers only TS1308, syntax otherwise parses cleanly; wrap async check:
    rep64_async = list(rep64)
    rep64_async[9] = "const paramFn = async ("
    rep64_async[31] = "    const ch = a || 'Web';"
    ok64, err64, _ = validate_file_syntax_for_tuning("\n".join(rep64_async), cfg_ts, ext=".ts")
    assert ok64 is True, f"TS failed after Fix #64: {err64}"


def test_fix_66_json_ctc_trademark_and_typographic_apostrophe():
    from services.file_type_ocr_tuner import (
        apply_filetype_tuning_rules,
        get_ocr_tuning_for_file,
        reconcile_whitespace_encoding_with_map,
    )

    cfg_j = get_ocr_tuning_for_file("DIXUI/src/mocks/mock-get-insurance-app-test.json", ".json")
    j_lines = [
        "{",
        '    "name": "TruStage@ Advantage Whole Life",',
        '    "productName": "TrusStage@ Advantage Whole Life",',
        '    "email": "user@trustage.com",',
        '    "groupTitle": "We\'ve put together your best offer- check it out!",',
        '    "progressegmentcount": 3,',
        '    "coverageAmount": 40000,',
        '    "analytics": {',
        '        "coverageAmount": "4000",',
        '        "urlStartOver": "https://ww.trustage.com",',
        '        "partnerLogoUrl": "https:/trustageimagesd01.azureedge.net/logo.png"',
        "    }",
        "}",
    ]
    rep_j, _ = apply_filetype_tuning_rules(j_lines, list(range(1, len(j_lines) + 1)), cfg_j, full_path="mock-test.json", ext=".json")
    assert rep_j[1] == '    "name": "TruStage\u00ae Advantage Whole Life",'
    assert rep_j[2] == '    "productName": "TruStage\u00ae Advantage Whole Life",'
    assert rep_j[3] == '    "email": "user@trustage.com",'
    assert rep_j[5] == '    "progressSegmentCount": 3,'
    assert rep_j[8] == '        "coverageAmount": "40000",'
    assert rep_j[9] == '        "urlStartOver": "https://www.trustage.com",'
    assert rep_j[10] == '        "partnerLogoUrl": "https://trustageimagesd01.azureedge.net/logo.png"'

    # Verify typographic apostrophe exact-byte reconciliation (`We've` -> `We\u2019ve`, +2B UTF-8)
    expected_with_curly = "\n".join(rep_j).replace("We've", "We\u2019ve")
    rec_j, fx_j = reconcile_whitespace_encoding_with_map(
        rep_j,
        list(range(1, len(rep_j) + 1)),
        {"expected_lines": len(rep_j), "expected_bytes": len(expected_with_curly.encode("utf-8"))},
        cfg_j,
        ext=".json",
    )
    assert "We\u2019ve" in rec_j[4]
    assert any(f.get("rule_id") == "JSON_TYPOGRAPHIC_APOSTROPHE_RECONCILE" for f in fx_j)


def test_fix_67_universal_ts_tsx_cluster():
    from services.file_type_ocr_tuner import (
        apply_filetype_tuning_rules,
        get_ocr_tuning_for_file,
        validate_file_syntax_for_tuning,
    )

    cfg_tsx = get_ocr_tuning_for_file("DIXUI/src/App.tsx", ".tsx")
    tsx67 = [
        "^*",
        " * Header comment",
        " */",
        "export const Default = {f x = 1 }): JSX.Element F> (",
        "  <Box props={{ ...p, x 1} f.. .rest} />",
        ");",
        "const fn = async (a: string): Promise<{ k: string: v: string } | undefined> => {",
        "  I[] Handle comment",
        "  /[TODO]: WIP",
        "  let lcv = 0;",
        "  ++1cv;",
        "  const r = [{ path: ***, arr: ['A.',*,*,''] }];",
        "  const ok = a === '[::1]' I| a === 'x';",
        "  const arr = [",
        "    { fieldCode: 'F1', value: 'v1' .",
        "  ];",
        "  const opt = [1 coverage: '10000', premium: 1.84', default:'`, ]];",
        "  const mp = fn(buildMap([['FIELD-2', 'Y'));",
        "  const s = (",
        "    'Are you applying?",
        "  );",
        "  const ph = 'Phone (239) 423-1189\u00b0",
        "  await waitFor(() => expect(check(\")).toBeNull));",
        "  expect(mockFn).toHaveBeenCalledWith('k', { a: 1 }):});",
        "  switch (a) {",
        "    case 'a';",
        "      break;",
        "  }",
        "  const spread = {",
        "    ..(ok && { ok }),",
        "  };",
        "  return ok ? { k: s, v: ph } : undefined;",
        "};",
    ]
    rep67, _ = apply_filetype_tuning_rules(tsx67, list(range(1, len(tsx67) + 1)), cfg_tsx, full_path="App.tsx", ext=".tsx")
    assert rep67[0] == "/**"
    assert rep67[3] == "export const Default = ({ x = 1 }): JSX.Element => ("
    assert "x }}" in rep67[4] and "{...rest}" in rep67[4]
    assert "k: string; v: string" in rep67[6]
    assert rep67[7] == "  // Handle comment"
    assert rep67[8] == "  // [TODO]: WIP"
    assert rep67[10] == "  ++lcv;"
    assert "path: '*'" in rep67[11] and "['A.','','','']" in rep67[11]
    assert "|| a === 'x'" in rep67[12]
    assert rep67[14].rstrip().endswith("},")
    assert "{ coverage: '10000', premium: '1.84', default: '', }" in rep67[16]
    assert "buildMap([['FIELD-2', 'Y']]))" in rep67[17]
    assert rep67[19] == "    'Are you applying?'"
    assert rep67[21] == "  const ph = 'Phone (239) 423-1189'"
    assert 'expect(check("")).toBeNull());' in rep67[22]
    assert rep67[23].rstrip().endswith("});")
    assert rep67[25] == "    case 'a':"
    assert rep67[29] == "    ...(ok && { ok }),"
    ok67, err67, _ = validate_file_syntax_for_tuning("\n".join(rep67), cfg_tsx, ext=".tsx")
    assert ok67 is True, f"TSX failed after Fix #67: {err67}"


def test_fix_68_sniper_zero_delta_rules():
    from services.file_type_ocr_tuner import (
        apply_filetype_tuning_rules,
        get_ocr_tuning_for_file,
        validate_file_syntax_for_tuning,
    )

    cfg_ts = get_ocr_tuning_for_file("DIXUI/src/Mod.ts", ".ts")
    ts68 = [
        "^*",
        "eslint-disable",
        "*/",
        'II "Content is cached for offline use." message.',
        "const fn = (ev: any) => {",
        '  const { a, b \u2192"',
        "    ev as any;",
        "  setErr((prev) => (ft",
        "    ...prev,",
        "    a,",
        "  )));",
        "  const r = {",
        "    title: 'Hello'.",
        "    text: () => Promise.resolve(JSON.stringify(b),",
        "  };",
        "  const q = [1 k: 'v', n: 10 }];",
        "  expect(parse(a).tostrictEqual(t",
        "    k: '1',",
        "  });",
        "  expect(fmt(1)).toEqual('12.35% );",
        "  return { r, q };",
        "};",
    ]
    rep68, _ = apply_filetype_tuning_rules(ts68, list(range(1, len(ts68) + 1)), cfg_ts, full_path="Mod.ts", ext=".ts")
    assert rep68[0] == "/*"
    assert rep68[3] == '// "Content is cached for offline use." message.'
    assert rep68[5] == "  const { a, b } ="
    assert rep68[7] == "  setErr((prev) => ({"
    assert rep68[10] == "  }));"
    assert rep68[12] == "    title: 'Hello',"
    assert rep68[13].rstrip().endswith(")),")
    assert "[{ k: 'v', n: 10 }]" in rep68[15]
    assert rep68[16] == "  expect(parse(a)).toStrictEqual({"
    assert rep68[19] == "  expect(fmt(1)).toEqual('12.35%');"
    ok68, err68, _ = validate_file_syntax_for_tuning("\n".join(rep68), cfg_ts, ext=".ts")
    assert ok68 is True, f"TS failed after Fix #68: {err68}"

    cfg_j = get_ocr_tuning_for_file("InsuranceApp/test/req.json", ".json")
    j68 = ['{', '  "items": [{', '    "value": "}, {', '  }]', '}']
    rep_j68, _ = apply_filetype_tuning_rules(j68, [1, 2, 3, 4, 5], cfg_j, full_path="req.json", ext=".json")
    assert rep_j68[2] == '    "value": ""'


def test_fix_69_zero_delta_snipers():
    from services.file_type_ocr_tuner import (
        apply_filetype_tuning_rules,
        get_ocr_tuning_for_file,
        validate_file_syntax_for_tuning,
    )

    cfg_tsx = get_ocr_tuning_for_file("DIXUI/src/Pdf.test.tsx", ".tsx")
    tsx69 = [
        "const headers = {",
        "  'Authorization': user ? `Bearer ${user.token}` : '',",
        "};",
        "type Ev =",
        "  | EventA",
        "  I EventMap[Key];",
        "const mock = mockFetch(() => jsonResponse{\u2191 payload: 'ok' });",
        "const opt = buildOpt('Q', [[{ k: 'v' }]);",
        "test.each([",
        "  ['16', truel.",
        "])('rejects'. async (v) => {",
        "  return (",
        "    <div",
        "      className={(Object.keys(headers).length ? 'ok' : ''}",
        "    />",
        "  );",
        "});",
    ]
    rep69, _ = apply_filetype_tuning_rules(tsx69, list(range(1, len(tsx69) + 1)), cfg_tsx, full_path="Pdf.test.tsx", ext=".tsx")
    assert rep69[1].startswith("  'Authorization':")
    assert rep69[5] == "  | EventMap[Key];"
    assert "jsonResponse({ payload: 'ok' })" in rep69[6]
    assert "buildOpt('Q', [{ k: 'v' }])" in rep69[7]
    assert rep69[9] == "  ['16', true],"
    assert "])('rejects', async (v) => {" in rep69[10]
    assert "className={(Object.keys(headers).length ? 'ok' : '')}" in rep69[13]
    ok69, err69, _ = validate_file_syntax_for_tuning("\n".join(rep69), cfg_tsx, ext=".tsx")
    assert ok69 is True, f"TSX failed after Fix #69: {err69}"


def test_fix_70_wrap_stitch_dedup_and_universal_ts_rules():
    from services.file_type_ocr_tuner import (
        apply_filetype_tuning_rules,
        get_ocr_tuning_for_file,
        reconcile_whitespace_encoding_with_map,
        validate_file_syntax_for_tuning,
    )
    from services.wrap_gutter_stamp_service import stitch_wrapped_page_chunks

    # 1) Fix #70a: Contained-tail duplicate guard & giant single-element visual_rows fallback
    full_json_val = (
        '        "specificationJSON": "{\\"sections\\": [{\\"sectionCode\\":\\"SETUP\\",\\"isUsed\\":true,'
        '\\"settings\\":[{\\"settingCode\\":\\"CORE-PRODUCT-START-DATE\\",\\"value\\":\\"01/10/2025\\"},'
        '{\\"settingCode\\":\\"CORE-PRODUCT-CATEGORY\\",\\"value\\":\\"TruStage\\"},'
        '{\\"settingCode\\":\\"PRODUCT-PLUS-AVAILABLE-AS-OFFER\\",\\"value\\":\\"true\\"}]}]}",'
    )
    tail_rows = [
        '{\\"settingCode\\":\\"CORE-PRODUCT-CATEGORY\\",\\"value\\":\\"TruStage\\"},',
        '{\\"settingCode\\":\\"PRODUCT-PLUS-AVAILABLE-AS-OFFER\\",\\"value\\":\\"true\\"}]}]}",',
    ]
    stitched, _ = stitch_wrapped_page_chunks([
        {"frame_id": "f_root", "text": full_json_val, "visual_rows": [full_json_val], "is_root_chunk": True, "page_index": 1, "order_idx": 0},
        {"frame_id": "f_tail", "text": "".join(tail_rows), "visual_rows": tail_rows, "is_root_chunk": False, "page_index": 2, "order_idx": 1},
    ])
    assert stitched == full_json_val, f"Expected no duplication, got len={len(stitched)} vs {len(full_json_val)}"

    # 2) Fix #70b: Unclosed star-banner, inline `I/`, `return '";`, bare `logData = (`, dropped SQL backticks,
    #    `buildMap([['K', 'Y'))`, split PascalCase, `})`, `''.'X'`, `,2000);`, `delete x['k']:`, `Promise<l [k: string]: string => {`,
    #    `fn[arg(x))`, `maxLength: 51 ))`, `useMemo(..., [a];`, `,};` bleed, `: f k: v`, and `\u00d7 -> x` reconcile!
    cfg_ts = get_ocr_tuning_for_file("InsuranceApp/src/Mod.ts", ".ts")
    ts70 = [
        "/**'***********************************************************************************",
        "const AnalyticsEvent = { KEY: 'k' } as const;",
        "type Ev =",
        "  I GlobalEventHandlersEventMap[Analytics Event.KEY]",
        "  | Event;",
        "export class Svc {",
        "  private hashValues = async (data: { [k: string]: string }): Promise<l [k: string]: string => {",
        "    let logData: any = {};",
        "    logData = (",
        "      a: 1,",
        "    };",
        "    const q = setSql(",
        "      schema,",
        "",
        "      BEGIN TRANSACTION",
        "      UPDATE t SET x = ${logData.a}",
        "      COMMIT",
        "",
        "    );",
        "    setTimeout(() => {",
        "      console.log(q);",
        "    ,2000);",
        "    delete logData['k']:",
        "    const x = fn('A') I/ inline comment",
        "    if (!x) {",
        "      return '\";",
        "    }",
        "    expect(checkAge[dateStr(new Date())).toBe(false);",
        "    expect(checkAge(dateStr(x).toBe(true);",
        "    expect(check(x, buildMap([['FIELD-2', 'Y']))).toBe(false);",
        "    expect(getSize({ ...data, maxLength: 51 )).toBe('1');",
        "    const o = { segment: { segmentTitle: 'Final Rate' });",
        "    const c = callFn(x, ''.'MedicalChk', false);",
        "    const m = useMemo(() => expand(o, c), [o, c];",
        "    const d = { data: f enabled: true, k: 1 },",
        "      z: 'a',};",
        "    };",
        "    return data;",
        "  };",
        "}",
    ]
    rep70, _ = apply_filetype_tuning_rules(ts70, list(range(1, len(ts70) + 1)), cfg_ts, full_path="Mod.ts", ext=".ts")
    assert rep70[0].endswith("*/")
    assert rep70[3] == "  | GlobalEventHandlersEventMap[AnalyticsEvent.KEY]"
    assert "Promise<{ [k: string]: string }> => {" in rep70[6]
    assert rep70[8] == "    logData = {"
    assert rep70[13].strip() == "`" and rep70[17].strip() == "`"
    assert rep70[21] == "    }, 2000);"
    assert rep70[22] == "    delete logData['k'];"
    assert rep70[23] == "    const x = fn('A') // inline comment"
    assert rep70[25] == "      return '';"
    assert "checkAge(dateStr(new Date()))" in rep70[27]
    assert "expect(checkAge(dateStr(x))).toBe(true);" in rep70[28]
    assert "buildMap([['FIELD-2', 'Y']]))" in rep70[29]
    assert "maxLength: 5 }))" in rep70[30]
    assert "{ segment: { segmentTitle: 'Final Rate' } }" in rep70[31]
    assert "'', 'MedicalChk'" in rep70[32]
    assert rep70[33].endswith("]);")
    assert "data: { enabled: true" in rep70[34]
    assert rep70[35] == "      z: 'a',"
    ok70, err70, _ = validate_file_syntax_for_tuning("\n".join(rep70), cfg_ts, ext=".ts")
    assert ok70 is True, f"TS failed after Fix #70: {err70}"

    # Case 0E: `// n × m case` -> `// n x m case` when exact 0B
    t_lines = ["export const f = 1;", "// n \u00d7 m case"]
    exp_b = len("export const f = 1;\n// n x m case".encode("utf-8"))
    rec_x, rfix = reconcile_whitespace_encoding_with_map(
        t_lines, [1, 2], {"expected_lines": 2, "expected_bytes": exp_b}, cfg_ts, ext=".ts"
    )
    assert rec_x[1] == "// n x m case" and rfix and rfix[0]["rule_id"] == "TS_COMMENT_TIMES_SIGN_RECONCILE"


def test_fix_71_json_typographic_dash_and_ins_layer2():
    from services.file_type_ocr_tuner import (
        apply_filetype_tuning_rules,
        get_ocr_tuning_for_file,
        reconcile_whitespace_encoding_with_map,
        validate_file_syntax_for_tuning,
    )

    cfg_j = get_ocr_tuning_for_file("DIXUI/src/mocks/tawl.json", ".json")
    j71 = [
        "{",
        '  "riders": [),',
        '  "value": "DE"",',
        '  "title": "We\'re showing your maximum rate - your final monthly payment could be lower.",',
        '  "message": "Knowing this is the most you\'d pay."',
        "}",
    ]
    rep_j, _ = apply_filetype_tuning_rules(j71, [1, 2, 3, 4, 5, 6], cfg_j, full_path="tawl.json", ext=".json")
    assert rep_j[1] == '  "riders": [],'
    assert rep_j[2] == '  "value": "DE",'
    exp_j = "\r\n".join([
        "{",
        '  "riders": [],',
        '  "value": "DE",',
        '  "title": "We\u2019re showing your maximum rate \u2013 your final monthly payment could be lower.",',
        '  "message": "Knowing this is the most you\u2019d pay."',
        "}",
    ])
    rec_j, rfix_j = reconcile_whitespace_encoding_with_map(
        rep_j, [1, 2, 3, 4, 5, 6], {"expected_lines": 6, "expected_bytes": len(exp_j.encode("utf-8"))}, cfg_j, ext=".json"
    )
    assert "\u2019" in rec_j[3] and "\u2013" in rec_j[3] and "\u2019" in rec_j[4]
    assert rfix_j and rfix_j[0]["rule_id"] == "JSON_TYPOGRAPHIC_APOSTROPHE_RECONCILE"

    cfg_ts = get_ocr_tuning_for_file("InsuranceApp/src/Svc.ts", ".ts")
    ts71 = [
        "   Update the product application data for an agent-assisted product application",
        "// - requires a JWT",
        "export const run = (m: Map<string, string>, r: any, raw: string) => {",
        "  const phone = m.get('K') || '833-492-1399\u00b0",
        "  const v = r ? 1",
        "    : 0:",
        "  (m.get as any).mockRejectedValue(new Error('fail')):",
        "  const canon = raw.toLowerCase() === `weight' ? `weight' : raw;",
        "  const parts = [r].map((x) => `a $(this.fmt(String(x.cov)} ${x.name}`)));",
        "  expect(check(r, [) as FieldGroup)).toBe(true);",
        "  return { phone, v, canon, parts };",
        "};",
    ]
    rep71, _ = apply_filetype_tuning_rules(ts71, list(range(1, len(ts71) + 1)), cfg_ts, full_path="Svc.ts", ext=".ts")
    assert rep71[0].startswith("// Update the product")
    assert rep71[3].endswith("'833-492-1399'")
    assert rep71[5] == "    : 0;"
    assert rep71[6].endswith("));")
    assert "=== 'weight' ? 'weight'" in rep71[7]
    assert "${this.fmt(String(x.cov))}" in rep71[8] and rep71[8].endswith("`);")
    assert "{} as FieldGroup" in rep71[9]
    ok71, err71, _ = validate_file_syntax_for_tuning("\n".join(rep71), cfg_ts, ext=".ts")
    assert ok71 is True, f"TS failed after Fix #71: {err71}"


def test_fix_72_json_sibling_id_drop_and_lastfourssn():
    from services.file_type_ocr_tuner import apply_filetype_tuning_rules, get_ocr_tuning_for_file

    cfg_j = get_ocr_tuning_for_file("DIXUI/src/mocks/pay.json", ".json")
    j72 = [
        "{",
        '  "externalApp": {',
        '    "policyNumber": "LC6155183"',
        "  },",
        '  "analytics": {',
        '    "policyNumber": "L6155183"',
        "  },",
        '  "lastFourssN": "911"',
        "}",
    ]
    rep72, _ = apply_filetype_tuning_rules(j72, list(range(1, len(j72) + 1)), cfg_j, full_path="pay.json", ext=".json")
    assert rep72[5] == '    "policyNumber": "LC6155183"'
    assert rep72[7] == '  "lastFourssN": "9111"'


def test_fix_73_json_in_json_unescaped_quotes():
    import json
    from services.file_type_ocr_tuner import apply_filetype_tuning_rules, get_ocr_tuning_for_file

    cfg_j = get_ocr_tuning_for_file("DIXUI/src/mocks/tawl.json", ".json")
    j73 = [
        "{",
        r'  "specificationJSON": "{\"valueType\":\"text-entryl",\"isUsed\": t"ue,\"displayValue\":\"\"", {\"k\":\"while yot" app\",\"url\":\"a.pdf)"}",',
        '  "ok": true',
        "}",
    ]
    rep73, _ = apply_filetype_tuning_rules(j73, [1, 2, 3, 4], cfg_j, full_path="tawl.json", ext=".json")
    parsed = json.loads("\n".join(rep73))
    assert "specificationJSON" in parsed and "while your app" in parsed["specificationJSON"]


def test_fix_74_multiword_json_quote_and_ts_final_rules():
    import json
    from services.file_type_ocr_tuner import (
        apply_filetype_tuning_rules,
        get_ocr_tuning_for_file,
        validate_file_syntax_for_tuning,
    )

    cfg_j = get_ocr_tuning_for_file("DIXUI/src/mocks/tawl.json", ".json")
    j74 = [
        "{",
        r'  "content": "please click I"Add a secondary addressee\" and complete.",',
        '  "metadataJSON": "{\\",',
        '  "ok": true',
        "}",
    ]
    rep_j74, _ = apply_filetype_tuning_rules(j74, [1, 2, 3, 4, 5], cfg_j, full_path="tawl.json", ext=".json")
    parsed74 = json.loads("\n".join(rep_j74))
    assert parsed74["metadataJSON"] == "{}"
    assert '"Add a secondary addressee"' in parsed74["content"]

    cfg_ts = get_ocr_tuning_for_file("InsuranceApp/src/App.ts", ".ts")
    ts74 = [
        "export const run = (req: any, n: number) => {",
        "  const a = fn(",
        "    null,I/ no JWT",
        "    n",
        "  );",
        '  const sql = setSql(',
        '    "SELECT * FROM t " +',
        '    \u00b7 ORDER BY id DESC *',
        "  );",
        "  const f = n.toLocaleString('en-US', {",
        "    maximumFractionDigits: 2,",
        '  )";',
        "  const addr = `${req.a1}, ${req.a2 ?\"${req.a2}, ~ : ''}$s(req.city)`;",
        "  return { a, sql, f, addr };",
        "};",
    ]
    rep74, _ = apply_filetype_tuning_rules(ts74, list(range(1, len(ts74) + 1)), cfg_ts, full_path="App.ts", ext=".ts")
    assert rep74[2] == "    null, // no JWT"
    assert rep74[7] == '    " ORDER BY id DESC "'
    assert rep74[11] == "  });"
    assert "${req.city}" in rep74[12] and "? `${req.a2}, ` : ''" in rep74[12]
    ok74, err74, _ = validate_file_syntax_for_tuning("\n".join(rep74), cfg_ts, ext=".ts")
    assert ok74 is True, f"TS failed after Fix #74: {err74}"


def test_fix_75_commonui_high_multiplier_rules():
    from services.file_type_ocr_tuner import (
        apply_filetype_tuning_rules,
        get_ocr_tuning_for_file,
        validate_file_syntax_for_tuning,
    )

    cfg_tsx = get_ocr_tuning_for_file("CommonUI/src/Comp.tsx", ".tsx")
    tsx75 = [
        "export interface IProps {",
        "  children: JSX.Element | JSX.Element[] 1 string;",
        "  onChange?: (e: any) => any:",
        "  /** next prop */",
        "  label?: string;",
        "}",
        "export const SCWrap = styled.div<IProps>*",
        "  display: flex;",
        "  ${(): false I FlattenInterpolation<ThemeProps<any>> | undefined => Theme.getFontStyles('body1')}",
        "';",
        "export const fn = (",
        "  s: FlattenInterpolation<ThemeProps<any>,",
        "  flag: boolean",
        "): FlattenInterpolation<ThemeProps<any>> I undefined => {",
        "  const m = { 1oanAmount: 123, label: 'Craig Krenzel**, };",
        "  expect(cb).toHaveBeenCalledWith('k', \"{\"a\":\"1\"}', { m });",
        "  return undefined;",
        "};",
        "export const Comp = ({ displayMode, tabIndex, idx = *\u00b0 }: any) => (",
        "  <Box",
        "    displayMode={[displayMode}",
        "    tabIndex={[tabIndex}",
        "    src='https://example.com/a.svg?123#",
        "    errorMessage='Custom error*",
        "    handleNavigation={(): any => {} />",
        ");",
    ]
    rep75, _ = apply_filetype_tuning_rules(tsx75, list(range(1, len(tsx75) + 1)), cfg_tsx, full_path="Comp.tsx", ext=".tsx")
    assert rep75[1] == "  children: JSX.Element | JSX.Element[] | string;"
    assert rep75[2] == "  onChange?: (e: any) => any;"
    assert rep75[6] == "export const SCWrap = styled.div<IProps>`"
    assert "false | FlattenInterpolation" in rep75[8]
    assert rep75[9] == "`;"
    assert rep75[11].rstrip().endswith(">,")
    assert "> | undefined => {" in rep75[13]
    assert "loanAmount: 123" in rep75[14] and "label: 'Craig Krenzel'," in rep75[14]
    assert "'{\"a\":\"1\"}'" in rep75[15]
    assert "idx = ''" in rep75[18]
    assert rep75[20] == "    displayMode={displayMode}"
    assert rep75[21] == "    tabIndex={tabIndex}"
    assert rep75[22].endswith("'")
    assert rep75[23].endswith("'")
    assert "=> {}} />" in rep75[24]
    ok75, err75, _ = validate_file_syntax_for_tuning("\n".join(rep75), cfg_tsx, ext=".tsx")
    assert ok75 is True, f"TSX failed after Fix #75: {err75}"


def test_fix_76_commonui_tier2_universal_rules():
    from services.file_type_ocr_tuner import (
        apply_filetype_tuning_rules,
        get_ocr_tuning_for_file,
        validate_file_syntax_for_tuning,
    )

    cfg_tsx = get_ocr_tuning_for_file("CommonUI/src/Atom.tsx", ".tsx")
    tsx76 = [
        "export interface IAtom {",
        "  'className'?: string;Ls",
        "}",
        "export const SCIcon = styled.diy<f position: string; size: number j>`",
        "  border: 1px solid ${[Theme.getColor('error')};",
        "  color: ${({ theme }) => Theme.getColor('c1') {↑ theme }};",
        "  ${({ isSecondary }: any) => hoverState('a', 'b', {isSecondary 1)}",
        "`;",
        "export const Atom = (idx: string, className: string, range: number[]) => {",
        "  const idPostFix = idx !== '' ? `_${idx}` : ;",
        "  const alt = idx == ** ? '_$(idx)}' : '';",
        "  const dots = Array.from([ length: 3 )).map((_, i) => i);",
        "  if (dots.length > 0) return range[0]:",
        "  useEffect(() => {",
        "    if (idx & IclassName) { console.log(idPostFix, alt); }",
        "  },[idx]);",
        "  const cfg = { onClick: (): void => ({}, ok: 1 };",
        "  expect(cb).toHaveBeenCalledWith('k', \"\"Percentage_Value\":\"0\")', f",
        "    option: cfg,",
        "  });",
        "  return (",
        "    <Box",
        "      labelledBy-='test'",
        "      size={ButtonSizes['${idx}` as ButtonSizes}}",
        "      onChange=(e): void => console.log(e)",
        "      position={Position.MIDDLE_RIGHT}-",
        "      <p>Hello",
        "      /p>",
        "    </Box>",
        "  );",
        "};",
    ]
    rep76, _ = apply_filetype_tuning_rules(tsx76, list(range(1, len(tsx76) + 1)), cfg_tsx, full_path="Atom.tsx", ext=".tsx")
    assert rep76[1] == "  'className'?: string;"
    assert rep76[3] == "export const SCIcon = styled.div<{ position: string; size: number }>`"
    assert "${Theme.getColor('error')}" in rep76[4]
    assert "({ theme })}" in rep76[5]
    assert "{ isSecondary })" in rep76[6]
    assert rep76[9].endswith(": '';")
    assert "idx == '' ? `_${idx}` : '';" in rep76[10]
    assert "Array.from({ length: 3 })" in rep76[11]
    assert rep76[12].endswith("range[0];")
    assert "if (idx && !className)" in rep76[14]
    assert rep76[15] == "  }, [idx]);"
    assert "onClick: (): void => {}," in rep76[16]
    assert "'{\"Percentage_Value\":\"0\"}', {" in rep76[17]
    assert "labelledBy='test'" in rep76[22]
    assert "ButtonSizes[`${idx}` as ButtonSizes]}" in rep76[23]
    assert "onChange={(e): void => console.log(e)}" in rep76[24]
    assert rep76[25].endswith(">")
    assert rep76[27] == "      </p>"
    ok76, err76, _ = validate_file_syntax_for_tuning("\n".join(rep76), cfg_tsx, ext=".tsx")
    assert ok76 is True, f"TSX failed after Fix #76: {err76}"


def test_fix_77_dixui8_commonui1_and_jsdoc_double_space():
    from services.file_type_ocr_tuner import (
        apply_filetype_tuning_rules,
        get_ocr_tuning_for_file,
        reconcile_whitespace_encoding_with_map,
        validate_file_syntax_for_tuning,
    )

    cfg_tsx = get_ocr_tuning_for_file("DIXUI/src/Auth.tsx", ".tsx")
    tsx77 = [
        "const SC = styled.div`",
        "  color: ${\u2191 colorScheme, theme }): string => colorScheme;",
        "`;",
        "export const run = (",
        "  lcv: number,",
        "  fieldAction: string = **",
        "}: {",
        "  a: string;",
        "} => {",
        "  const x = arr[1cv++];",
        "  const y = arr[11;",
        "  const z = calls[0[0];",
        "  const hdr = { 'x-id': x || \", sep: : \u00b7 };",
        "  const norm = (data: { [k: stringl: string }): { [k: stringl: string } => data;",
        "  const onErr = (ev: GlobalEventHandlersEventMap[AnalyticsEvent.FIELD_ERRORJ) => ev;",
        "  const btn = screen.getByLabelText'click');",
        "  useMemo(() => x, [x];",
        "  return (",
        "    <div>",
        "      {x & <span />}",
        "      <Bar subtype=(LoanSubType.NEW)",
        "      );",
        "    </div>",
        "  );",
        "};",
    ]
    rep77, _ = apply_filetype_tuning_rules(tsx77, list(range(1, len(tsx77) + 1)), cfg_tsx, full_path="Auth.tsx", ext=".tsx")
    assert "${({ colorScheme, theme }): string =>" in rep77[1]
    assert rep77[5] == "  fieldAction: string = ''"
    assert rep77[6] == "): {"
    assert "arr[lcv++]" in rep77[9]
    assert rep77[10] == "  const y = arr[1];"
    assert rep77[11] == "  const z = calls[0][0];"
    assert "x || ''," in rep77[12] and "sep: '' }" in rep77[12]
    assert "[k: string]: string" in rep77[13] and "stringl" not in rep77[13]
    assert "[AnalyticsEvent.FIELD_ERROR])" in rep77[14]
    assert "screen.getByLabelText('click')" in rep77[15]
    assert rep77[16] == "  useMemo(() => x, [x]);"
    assert "{x && <span />}" in rep77[19]
    assert "subtype={LoanSubType.NEW} />" in rep77[20]

    # Case 0F: JSDoc double-space reconcile (`     *  for the` -> `     * for the`)
    cfg_ts = get_ocr_tuning_for_file("InsuranceApp/src/Seg.ts", ".ts")
    j_lines = ["/**", " *  for the segments.", " */", "export const a = 1;"]
    exp_b = len("/**\n * for the segments.\n */\nexport const a = 1;".encode("utf-8"))
    rec_j, rfix_j = reconcile_whitespace_encoding_with_map(
        j_lines, [1, 2, 3, 4], {"expected_lines": 4, "expected_bytes": exp_b}, cfg_ts, ext=".ts"
    )
    assert rec_j[1] == " * for the segments." and rfix_j and rfix_j[0]["rule_id"] == "TS_JSDOC_DOUBLE_SPACE_RECONCILE"


def test_fix_78_commonui_styled_and_tsx_universal_rules():
    from services.file_type_ocr_tuner import (
        apply_filetype_tuning_rules,
        get_ocr_tuning_for_file,
        validate_file_syntax_for_tuning,
    )

    cfg_tsx = get_ocr_tuning_for_file("CommonUI/src/Card.tsx", ".tsx")
    tsx78 = [
        "import { OfferImage } from './OfferImage';",
        "export interface ICard {",
        "  children: (props: { cancel: () => any \u2192) => JSX.Element | stringi",
        "}",
        "export const SCCol = styled.div';",
        "export const SCCard = styled.div<{",
        "  displayMode?: string;",
        "\u2192>",
        "  padding: 24px;",
        "  ${({ displayMode }): CSSProp => css`",
        "    color: ${Theme.getColor('c1')",
        "  `;",
        "  ${({ useBrand }): CSSProp => css`",
        "    color: red;",
        "  `",
        "  ${\u2191 isGhost, size }} => isGhost && size === 1 & ghostSmall}",
        "  max-width: ${({ nowrap } => (nowrap ? 'fit-content' : '156px')};",
        "  background-color: $t(props): IPropsHook => props.bg};",
        "  ${props}: CSSProp => props.css};",
        "  content: *${({ inc }): string => (inc ? *+* : *-')}';",
        ";",
        "export const SCBtn = styled.button.attrs<{",
        "  ariaExpanded: boolean;",
        "}>({ ariaExpanded }) => ({",
        "  'aria-expanded': ariaExpanded,",
        "}),",
        "  cursor: pointer;",
        "`;",
        "export const Card = (props: any) => {",
        "  const {",
        "    id,",
        "  \u2192= props;",
        "  const opts = [",
        "  ( value: 'A', label: 'A' },",
        "  ];",
        "  const inputClassName = '$(rest.className ?? ''}$(error ? \u00b7 invalid' : '}';",
        "  const cfg = props.cfg || ();",
        "  if (!id & id !== 0) return \"*;",
        "  // arrange",
        "    { act",
        "  expect(screen.getByText(new RegExp(^$(props.label)\")).toBeInTheDocument());",
        "  return (",
        "    <div id={encodeURI(`${id}Lbl`)>>",
        "      <label id={`${id}-label'}>Hi</label>",
        "      <button className={\"Button $(id) $(cfg)}\"} />",
        "      <0fferImage (..props) size={Size,LARGE} onClick={() => {",
        "        console.log(1);",
        "      >",
        "      </OfferImage>",
        "      (opts.map((el, i) => {",
        "        <span key={i} />",
        "      ))}",
        "      (id && !cfg &(",
        "        <span />",
        "      ]}",
        "      <span />06606",
        "    </div>",
        "  ];",
        "};",
    ]
    rep78, _ = apply_filetype_tuning_rules(tsx78, list(range(1, len(tsx78) + 1)), cfg_tsx, full_path="Card.tsx", ext=".tsx")
    assert rep78[2] == "  children: (props: { cancel: () => any }) => JSX.Element | string;"
    assert rep78[4] == "export const SCCol = styled.div``;"
    assert rep78[7] == "}>`"
    assert rep78[10].endswith("}")
    assert rep78[11] == "  `};"
    assert rep78[14] == "  `};"
    assert "${({ isGhost, size }) => isGhost && size === 1 && ghostSmall}" in rep78[15]
    assert "${({ nowrap }) =>" in rep78[16]
    assert "${(props): IPropsHook =>" in rep78[17]
    assert "${(props): CSSProp =>" in rep78[18]
    assert "content: '${({ inc }): string => (inc ? '+' : '-')}';" in rep78[19]
    assert rep78[20] == "`;"
    assert rep78[23] == "}>(({ ariaExpanded }) => ({"
    assert rep78[25] == "}))`"
    assert rep78[31] == "  } = props;"
    assert rep78[33] == "  { value: 'A', label: 'A' },"
    assert "`${rest.className ?? ''}${error ? ' invalid' : ''}`;" in rep78[35]
    assert "props.cfg || {};" in rep78[36]
    assert "if (!id && id !== 0) return '';" in rep78[37]
    assert rep78[39] == "    // act"
    assert "expect(screen.getByText(new RegExp(`^${props.label}`))).toBeInTheDocument();" in rep78[40]
    assert rep78[42].endswith("}>")
    assert "id={`${id}-label`}>" in rep78[43]
    assert "className={`Button ${id} ${cfg}`}" in rep78[44]
    assert "<OfferImage {...props} size={Size.LARGE}" in rep78[45]
    assert rep78[47] == "      }}>"
    assert rep78[49] == "      {opts.map((el, i) => ("
    assert rep78[52] == "      {id && !cfg && ("
    assert rep78[54] == "      )}"
    assert rep78[55] == "      <span />"
    assert rep78[57] == "  );"
    ok78, err78, _ = validate_file_syntax_for_tuning("\n".join(rep78), cfg_tsx, ext=".tsx")
    assert ok78 is True, f"TSX failed after Fix #78: {err78}"


def test_fix_79_commonui1_and_dixui8_universal_rules():
    from services.file_type_ocr_tuner import (
        apply_filetype_tuning_rules,
        get_ocr_tuning_for_file,
        validate_file_syntax_for_tuning,
    )

    cfg_tsx = get_ocr_tuning_for_file("CommonUI/src/Demo.tsx", ".tsx")
    tsx79 = [
        "import { ReactComponent as groupSelection.1 } from './svg/group-selection.svg';",
        "const SCDropdownUtilityStoryWrapper = styled.div``;",
        "export const SCBtn = styled.g<Partial<IProps>>~",
        "  background-color: ${mode === 1",
        "    ? 'a'",
        "    : 'b';",
        "  opacity: ${({ disabled }): string => (disabled ? '${Theme.getOpacityValue('40%')}` : '1')};",
        "  width: ${({ crop }) => `${crop}px\"};",
        "  height: ${( styleSize: size )}}: string => (size === 1 ? '40px' : '20px')};",
        "  ${({ pos, size }) =>",
        "    pos === 1",
        "      ? 'right: 0; top: calc(50% - $(size / 2)px)",
        "      : null}",
        "  ${({ a }) => a ? css`",
        "    color: red;",
        "  `)",
        "  css`",
        "    color: blue;",
        "  `}",
        "`;",
        "export const Demo = (",
        "  spotName: string = *.",
        ") => {",
        "  const fn = useCallback((v: any) => {",
        "    let descendant = null;",
        "    descendant - v:",
        "    let result = '';",
        "    result += '' highlighted';",
        "    const m = v == ''male' ? 'm':'f\";",
        "    const obj = { ...(v !== undefined && {{ v ), segment: ( } as never };",
        "    return { descendant, result, m, obj;",
        "  },[v]];",
        "  const deb = useRef(debounce(() => {",
        "    fn(1);",
        "  ,200}",
        "  ).current;",
        "  const RouteWrapper = ({ children }: any): JSX.Element => {return(",
        "    return (",
        "      <SCDropdownUtilitxStorxWrapper",
        "        className={`${spotName || ''} ${fn ? 'on' : ''}'}",
        "        style={{",
        "          overflow: 'hidden',",
        "        >",
        "        <input id='a' type='checkbox' className='Checkbox",
        "        <label htmlFor='a'>{children}</label>",
        "        <Btn",
        "          onChange={name, value}: { name: any; value: any } => ({ name, value })}",
        "          onClick={(): void => console.log('ok')",
        "        />",
        "      </SCDropdownUtilityStoryWrapper>",
        "    );",
        "  };",
        "  return RouteWrapper;",
        "};",
    ]
    rep79, _ = apply_filetype_tuning_rules(tsx79, list(range(1, len(tsx79) + 1)), cfg_tsx, full_path="Demo.tsx", ext=".tsx")
    assert "as groupSelectionn }" in rep79[0]
    assert rep79[2].endswith(">`")
    assert rep79[5] == "    : 'b'};"
    assert "`${Theme.getOpacityValue('40%')}`" in rep79[6]
    assert "`${crop}px`};" in rep79[7]
    assert "${({ styleSize: size }):" in rep79[8]
    assert "`right: 0; top: calc(50% - ${size / 2}px)`" in rep79[11]
    assert rep79[15] == "  ` :"
    assert rep79[21] == "  spotName: string = ''"
    assert rep79[25] == "    descendant = v;"
    assert rep79[27] == "    result += ' highlighted';"
    assert "v == 'male' ? 'm':'f';" in rep79[28]
    assert "&& { v }), segment: {} as never" in rep79[29]
    assert rep79[30] == "    return { descendant, result, m, obj };"
    assert rep79[31] == "  }, [v]);"
    assert rep79[34] == "  }, 200"
    assert rep79[36].endswith("=> {")
    assert "<SCDropdownUtilityStoryWrapper" in rep79[38]
    assert rep79[39].endswith("`}")
    assert rep79[42] == "        }}>"
    assert rep79[43].endswith("className='Checkbox' />")
    assert "onChange={(name, value):" in rep79[46]
    assert rep79[47].endswith("}")


def test_fix_80_json_in_ts_and_trailing_space_reconcile():
    from services.file_type_ocr_tuner import (
        apply_filetype_tuning_rules,
        get_ocr_tuning_for_file,
        reconcile_whitespace_encoding_with_map,
    )

    cfg_ts = get_ocr_tuning_for_file("DIXUI/src/auth.ts", ".ts")
    t_lines = [r"""const s = '{"errors": [\\"code":"ERR_1"]}';"""]
    rep80, _ = apply_filetype_tuning_rules(t_lines, [1], cfg_ts, full_path="auth.ts", ext=".ts")
    assert rep80[0] == r"""const s = '{"errors": [{"code":"ERR_1"]}';"""

    sp_lines = [
        "const a = url.searchParams.get('from ');",
        "url.searchParams.set('from ', '1');",
    ]
    exp_b = len("const a = url.searchParams.get('from');\nurl.searchParams.set('from', '1');".encode("utf-8"))
    rec_sp, rfix_sp = reconcile_whitespace_encoding_with_map(
        sp_lines, [1, 2], {"expected_lines": 2, "expected_bytes": exp_b}, cfg_ts, ext=".ts"
    )
    assert rec_sp == [
        "const a = url.searchParams.get('from');",
        "url.searchParams.set('from', '1');",
    ]
    assert rfix_sp and rfix_sp[0]["rule_id"] == "TS_SHORT_LITERAL_TRAILING_SPACE_RECONCILE"


def test_fix_81_dixui6_offline_pill_and_context_rules():
    from services.file_type_ocr_tuner import (
        apply_filetype_tuning_rules,
        get_ocr_tuning_for_file,
        reconcile_whitespace_encoding_with_map,
    )

    cfg_json = get_ocr_tuning_for_file("DIXUI/src/mock.json", ".json")
    j81, _ = apply_filetype_tuning_rules(['{', '  "value": """,', '  "ok": true', '}'], [1, 2, 3, 4], cfg_json, full_path="mock.json", ext=".json")
    assert j81[1] == '  "value": "",'

    cfg_tsx = get_ocr_tuning_for_file("DIXUI/src/Ctx.tsx", ".tsx")
    tsx81 = [
        "import React from 'react';",
        "   ort { A } from 'pkg'; ort { B } from 'b';",
        "import { B } from 'b';",
        "import { C } fror 'c';",
        "export interface ICtx {",
        "  setFormData: React.Dispatch<React.SetStateAction<Record<string, string> I undefined>;",
        "}",
        "export const SC = styled(Wrap)<[ $in?: boolean }>*",
        "  min-height: ${\u2191 $in }}: string => ($in ? '100vh' : 'unset')};",
        "  & \u221a h1 { margin: 0; }",
        "`;",
        "export const Ctx = createContext<ICtx>{} as ICtx);",
        "export const Ctx2 = createContext<ICtx>() as ICtx);:",
        "export const run = (loading: boolean, ..args: any[]) => {",
        "  if (!loading) {",
        "    throw new Error('err');}",
        "  }",
        "  const fn = useCallback(() => {",
        "    api.go()?.then() =>{",
        "      console.log(args):",
        "    });",
        "  },[1loading]);",
        "  const x = useCallback(() => {",
        "    return fn();",
        "  },[]);",
        "  const spy = () => [\u300a get: () => 'x' }];",
        "  const m = {",
        "    ...(await vi.importActual('react-router-dom'),",
        "  };",
        "  return (",
        "    <>",
        "      1/ </span>",
        "      {loading && <Modal Content={[Unsupported} show={loading} />",
        "      <Prov initial=(getApp(}>",
        "        {x}",
        "      </Prov>",
        "    </>",
        "  );",
        "};",
    ]
    rep81, _ = apply_filetype_tuning_rules(tsx81, list(range(1, len(tsx81) + 1)), cfg_tsx, full_path="Ctx.tsx", ext=".tsx")
    assert rep81[1] == "import { A } from 'pkg';"
    assert rep81[3] == "import { C } from 'c';"
    assert "Record<string, string> | undefined>>;" in rep81[5]
    assert rep81[7] == "export const SC = styled(Wrap)<{ $in?: boolean }>`"
    assert "${({ $in }): string =>" in rep81[8]
    assert rep81[9] == "  & > h1 { margin: 0; }"
    assert rep81[11] == "export const Ctx = createContext<ICtx>({} as ICtx);"
    assert rep81[12] == "export const Ctx2 = createContext<ICtx>({} as ICtx);"
    assert "...args: any[]" in rep81[13]
    assert rep81[15] == "    throw new Error('err');"
    assert "?.then(() => {" in rep81[18]
    assert rep81[19] == "      console.log(args);"
    assert "[loading]" in rep81[21]
    assert rep81[24] == "  }, []);"
    assert "[{ get: () => 'x' }]" in rep81[25]
    assert "importActual('react-router-dom'))," in rep81[27]
    assert rep81[31] == "      // </span>"
    assert "Content={Unsupported}" in rep81[32] and rep81[32].endswith("/>}")
    assert "initial={getApp()}>" in rep81[33]

    # Case 0H: JSX `{children} </Tag>` & JSDoc `''ident'` exact-0B reconcile
    j_src = ["<Prov>{children} </Prov>"]
    rec_jh, rfix_jh = reconcile_whitespace_encoding_with_map(
        j_src, [1], {"expected_lines": 1, "expected_bytes": len("<Prov>{children}</Prov>")}, cfg_tsx, ext=".tsx"
    )
    assert rec_jh == ["<Prov>{children}</Prov>"] and rfix_jh[0]["rule_id"] == "TSX_CHILD_CLOSE_SPACE_RECONCILE"
    d_src = ["/**", " * defaults to ''modal__FIELD'", " */"]
    rec_dq, rfix_dq = reconcile_whitespace_encoding_with_map(
        d_src, [1, 2, 3], {"expected_lines": 3, "expected_bytes": len("/**\n * defaults to 'modal__FIELD'\n */")}, cfg_tsx, ext=".tsx"
    )
    assert rec_dq[1] == " * defaults to 'modal__FIELD'" and rfix_dq[0]["rule_id"] == "TS_JSDOC_DOUBLED_QUOTE_RECONCILE"


def test_fix_82_missing_lines_only_surgical_pickup(monkeypatch):
    import asyncio
    from services import autonomous_bundle_orchestrator as abo
    from services import ocr_service
    from services import file_verification_swarm as fvs_mod

    # Simulate a large 2-file part with 100 frames where 96 frames are already cleanly in DB
    # and only 4 frames (lines 961..1000) are missing: Fix #82 MUST only rescan those 4 frames!
    frames = [{"frame_id": f"f_{i:03d}", "top_line": i * 10 + 1, "bottom_line": (i + 1) * 10} for i in range(100)]
    doc_lines = {ln: {"text": f"line {ln}"} for ln in range(1, 961)}
    fake_proj = {
        "id": "p_big2",
        "codescan_index": [
            {"file_number": 1, "start_line": 1, "end_line": 800, "verification_status": "partial"},
            {"file_number": 2, "start_line": 801, "end_line": 1000, "verification_status": "partial"},
        ],
    }
    rescanned_fids = []

    async def fake_rescan(project_id, frame_ids=None, clear_existing=True, **kwargs):
        rescanned_fids.extend(frame_ids or [])
        return {"status": "ok"}

    async def fake_verify(*args, **kwargs):
        return {"status": "ok"}

    async def fake_g5(*args, **kwargs):
        return {"status": "ok"}

    fake_matrix = {
        "all_verified_100pct": False,
        "captured_parts": 1,
        "total_parts": 1,
        "matched_files": 0,
        "total_files": 2,
        "match_pct": 0.0,
        "bundles": [{
            "bundle_id": "b_an",
            "parts": [{
                "project_id": "p_big2",
                "part_file_name": "analyzer_part3.md",
                "capture_complete": True,
                "ocr_verified_100pct": False,
                "target_total_lines": 1000,
                "doc_lines_count": 960,
                "files_total": 2,
                "files_matched": 0,
                "frames_count": 100,
                "next_action": "ocr_and_verify",
            }],
        }],
    }
    from routers import dag_helpers as dh_mod
    monkeypatch.setattr(abo, "reconcile_all_bundle_manifests", lambda **kw: {"created_parts": [], "rehomed_frames": [], "purged_disk_files": []})
    monkeypatch.setattr(abo, "compute_all_bundles_verification_matrix", lambda: fake_matrix)
    monkeypatch.setattr(abo.db, "get_project", lambda pid: fake_proj)
    monkeypatch.setattr(abo.db, "get_frames", lambda pid, include_boxes=True: frames)
    monkeypatch.setattr(abo.db, "get_document_lines", lambda pid: doc_lines)
    monkeypatch.setattr(ocr_service, "sequential_rescan_all_frames_task", fake_rescan)
    monkeypatch.setattr(fvs_mod.file_verification_swarm, "verify_project_files", fake_verify)
    monkeypatch.setattr(dh_mod, "execute_dag_group_post_capture_analyzer", fake_g5)

    asyncio.run(abo.run_autonomous_all_bundles_pipeline(run_capture=False, run_ocr_and_verify=True, max_passes=1))
    assert rescanned_fids == ["f_096", "f_097", "f_098", "f_099"], f"Expected only 4 missing frames, got {len(rescanned_fids)}: {rescanned_fids[:10]}"


def test_fix_83_dixui6_hooks_and_context_layer2_rules():
    from services.file_type_ocr_tuner import (
        apply_filetype_tuning_rules,
        get_ocr_tuning_for_file,
    )

    cfg_tsx = get_ocr_tuning_for_file("DIXUI/src/Hooks.tsx", ".tsx")
    tsx83 = [
        "import { X } from../..I..I../types/customTypes';",
        "export interface IA {",
        "  setApp: React.Dispatch<React.SetStateAction<IApp | undefined>>>;",
        "}",
        "export const SC = styled.div`",
        "  height: ${t height }}: string => (height ? `${height}` : '240px')};",
        "`;",
        "export const AppProviders = ({ children }: ([ children?: React.ReactNode ]): JSX.Element => (",
        "  <div>",
        "    <SCModalTitle>{t('TITLE'}</SCModalTitle>",
        "    <SCModalMarkdown text={t('BODY') />",
        "    <span>{user?.token ?? '\"j</span>",
        "  </div>",
        ");",
        "export const fn = (items?: Item[] => {",
        "  const [d, setD] = useState<ITenant>(0) as ITenant);",
        "  const [e, setE] = useState<Record<string, Record<string, string>(1)};",
        "  const c = cond",
        "    ? 'yes'",
        "    :;",
        "  this.setState({ error 9);",
        "  navigate(gen(R.sum, { id: x.id 3));",
        "  const m = {",
        "    ...ctx",
        "    onSubmit: ctx.onSubmit ?? (() => {{),",
        "  };",
        "  api.get().then({ a, b }) => { console.log(a, b); });",
        "  setInterval(() => {",
        "    fn();",
        "  }, delay):",
        "  const msg = findByText(",
        "    'Call us at 1-833-374-1549*",
        "  );",
        "  const blob = ({",
        "    text: async () => 'x',",
        "  as Blob):",
        "  const mockFn = realFn as vi.MockedFunction<",
        "    typeof realFn",
        "  ;",
        "  return { d, e, c, m, msg, blob, mockFn };",
        "};",
    ]
    rep83, _ = apply_filetype_tuning_rules(tsx83, list(range(1, len(tsx83) + 1)), cfg_tsx, full_path="Hooks.tsx", ext=".tsx")
    assert rep83[0] == "import { X } from '../../../../types/customTypes';"
    assert "IApp | undefined>>;" in rep83[2]
    assert "${({ height }): string =>" in rep83[5]
    assert "({ children }: { children?: React.ReactNode }):" in rep83[7]
    assert "{t('TITLE')}</SCModalTitle>" in rep83[9]
    assert "text={t('BODY')} />" in rep83[10]
    assert "{user?.token ?? ''}</span>" in rep83[11]
    assert "(items?: Item[]) => {" in rep83[14]
    assert "useState<ITenant>({} as ITenant);" in rep83[15]
    assert "useState<Record<string, Record<string, string>>>({});" in rep83[16]
    assert rep83[19] == "    : '';"
    assert rep83[20] == "  this.setState({ error });"
    assert rep83[21] == "  navigate(gen(R.sum, { id: x.id }));"
    assert rep83[23] == "    ...ctx,"
    assert "(() => {})," in rep83[24]
    assert ".then(({ a, b }) => {" in rep83[26]
    assert rep83[29] == "  }, delay);"
    assert rep83[31] == "    'Call us at 1-833-374-1549'"
    assert rep83[35] == "  } as Blob);"
    assert rep83[38] == "  >;"


def test_fix_84_closed_loop_reocr_uses_local_window_on_large_files(monkeypatch, tmp_path):
    import cv2
    import numpy as np
    from services import file_type_ocr_tuner as fto

    # Build a synthetic 400-line TS file with 1 broken line at index 200 and verify
    # `run_closed_loop_targeted_reocr` calls `apply_filetype_tuning_rules` ONLY on an 81-line window (NOT all 400 lines!)
    img = np.full((120, 400, 3), 30, dtype=np.uint8)
    img[30:55, 60:220] = 220
    img_p = tmp_path / "frame_00195_00210.png"
    cv2.imwrite(str(img_p), img)

    body_pairs = [(i + 1, f"export const v{i} = {i};") for i in range(400)]
    body_pairs[200] = (201, "export const v200 = ;")
    exp_body = "\n".join(f"export const v{i} = {i};" for i in range(400))

    seen_lens = []
    orig_apply = fto.apply_filetype_tuning_rules

    def spy_apply(lines_in, line_nums, cfg, **kwargs):
        seen_lens.append(len(lines_in))
        return orig_apply(lines_in, line_nums, cfg, **kwargs)

    class FakeOcr:
        def text_recognizer(self, crops):
            return [("export const v200 = 200;", 0.99)], 0.01

    monkeypatch.setattr(fto, "apply_filetype_tuning_rules", spy_apply)
    import ocr_engine
    monkeypatch.setattr(ocr_engine, "get_rapid_ocr", lambda: FakeOcr())
    monkeypatch.setattr(ocr_engine, "detect_editor_gutter_geometry", lambda *a, **k: {"x_code_start": 40})
    monkeypatch.setattr(ocr_engine, "compute_editor_code_x_end", lambda w, x, s: w - 10)

    repaired, fixes = fto.run_closed_loop_targeted_reocr(
        {"file_number": 1, "full_path": "big.ts", "file_type": ".ts", "expected_lines": 400, "expected_bytes": len(exp_body.encode("utf-8"))},
        body_pairs,
        {201: {"frame_id": "frame_00195_00210", "y_top": 28, "y_bottom": 56, "conf": 0.70}},
        frames_by_id={"frame_00195_00210": str(img_p)},
    )
    assert seen_lens and max(seen_lens) <= 85, f"Expected local <=85-line window, got {seen_lens}"
    assert repaired[200][1] == "export const v200 = 200;"
    assert fixes and fixes[0]["rule_id"] == "CLOSED_LOOP_TARGETED_REOCR"


def test_fix_85_json_string_ocr_and_commonui1_tsx_rules():
    import json
    from services.file_type_ocr_tuner import (
        apply_filetype_tuning_rules,
        get_ocr_tuning_for_file,
    )

    cfg_json = get_ocr_tuning_for_file("DIXUI/src/mock.json", ".json")
    j_in = [
        '{',
        '  "exts": [".ogg",? ".mp3"],',
        '  "ogg": ".ogg",?',
        '  "height": "5" 10\\"",',
        '  "company": "MEMBERS (\\"Companyl") ok",',
        '  "html": "<b class=\\"h\\">Premiums<"b>",',
        '  "ack": "best of my k"owledge, "EMEMBER this"',
        '}',
    ]
    j_out, _ = apply_filetype_tuning_rules(j_in, list(range(1, len(j_in) + 1)), cfg_json, full_path="mock.json", ext=".json")
    assert j_out[2] == '  "ogg": ".ogg",'
    assert j_out[3] == '  "height": "5\' 10\\"",'
    assert '(\\"Company\\")' in j_out[4]
    assert 'Premiums</b>' in j_out[5]
    assert 'knowledge, REMEMBER this' in j_out[6]
    # All repaired lines (except line 1 intentional test) parse cleanly as JSON
    parsed = json.loads("\n".join([j_out[0]] + j_out[2:]))
    assert parsed["height"] == "5' 10\""

    cfg_tsx = get_ocr_tuning_for_file("CommonUI/src/Atom.tsx", ".tsx")
    tsx85 = [
        "export const SCRadio = styled.div<Partial<IProps>>`pacity: ${({ disabled }): string => (disabled ? '0.4' : '1')};",
        "  opacity: ${({ disabled }): string => (disabled ? '0.4' : '1')};",
        "  border-color: ${({ checked, errorText, disabled ): IPropsHook | string => {",
        "    return checked ? 'red' : 'blue';",
        "  }};",
        "  ${({ m }): false | FlattenInterpolation<ThemeProps<any> | undefined => m && css`color: red;`}",
        "`;",
        "const iconMap = {",
        "  [ICON_TYPES.CHEVRON_DISABLED) : chevronDisabled,",
        "};",
        "export const Atom = (props: any) => {",
        "  const nv = getValueInBoundaries(props.value || 0) + props.gain);",
        "  props.item?.action && props.item.action():",
        "  fireEvent.change(el, { target: {{} );",
        "  return (",
        "    <Box",
        "      value-*-",
        "      ariaLabel'previous-button'",
        "      className={\"FilterAccordion'}",
        "      expandedChildren=t",
        "        <SCSROnlyLabel {. .getLabelProps()>Hi</SCSROnlyLabel>",
        "      }",
        "    >",
        "      (allSizes.map((f size, crop )) => {",
        "        <span key={size}>{crop}</span>",
        "      ))}",
        "    </Box>",
        "  );",
        "};",
    ]
    rep85, _ = apply_filetype_tuning_rules(tsx85, list(range(1, len(tsx85) + 1)), cfg_tsx, full_path="Atom.tsx", ext=".tsx")
    assert rep85[0] == "export const SCRadio = styled.div<Partial<IProps>>`"
    assert "${({ checked, errorText, disabled }): IPropsHook | string => {" in rep85[2]
    assert "FlattenInterpolation<ThemeProps<any>> | undefined" in rep85[5]
    assert rep85[8] == "  [ICON_TYPES.CHEVRON_DISABLED]: chevronDisabled,"
    assert "getValueInBoundaries((props.value || 0) + props.gain);" in rep85[11]
    assert rep85[12] == "  props.item?.action && props.item.action();"
    assert rep85[13] == "  fireEvent.change(el, { target: {} });"
    assert rep85[16] == "      value=''"
    assert rep85[17] == "      ariaLabel='previous-button'"
    assert rep85[18] == "      className={'FilterAccordion'}"
    assert rep85[19] == "      expandedChildren={"
    assert "{...getLabelProps()}>" in rep85[20]
    assert rep85[23] == "      {allSizes.map(({ size, crop }) => ("


def test_fix_86_json_cjk_comma_null1_and_key_semicolon():
    import json
    from services.file_type_ocr_tuner import apply_filetype_tuning_rules, get_ocr_tuning_for_file

    cfg_json = get_ocr_tuning_for_file("analyzer/scan-config.json", ".json")
    j86 = [
        '{',
        '  "exts": [',
        '    ".gz"\u3001',
        '    ".tgz"',
        '  ],',
        '  ""value";"IL",',
        '  "modalTitle": nul1,',
        '  "copy": "Done.\u039bninNext\\nincEnd"',
        '}',
    ]
    out86, _ = apply_filetype_tuning_rules(j86, list(range(1, len(j86) + 1)), cfg_json, full_path="scan-config.json", ext=".json")
    assert out86[2] == '    ".gz",'
    assert out86[5] == '  "value": "IL",'
    assert out86[6] == '  "modalTitle": null,'
    assert out86[7] == '  "copy": "Done.\\n\\nNext\\n\\nEnd"'
    parsed = json.loads("\n".join(out86))
    assert parsed["value"] == "IL" and parsed["modalTitle"] is None


def test_fix_87_analyzer_pt2_union_import_and_object_rules():
    from services.file_type_ocr_tuner import apply_filetype_tuning_rules, get_ocr_tuning_for_file, validate_file_syntax_for_tuning

    cfg_tsx = get_ocr_tuning_for_file("analyzer/src/DualConsole.tsx", ".tsx")
    tsx87 = [
        "import {",
        "  CompilerLog, type ProjectChip, VFSNode, ParsableConfig.",
        "  extractVFS, startProcess,",
        "} from './utils';",
        "export interface ITrace {",
        "  edges: Array<{ fromId: string: toId: string; protocol: string >;",
        "}",
        "export const Demo = () => {",
        "  const [f1, setF1] = useState<'all' | 'warn' | 'error'  'hmr'>('all'):",
        "  const [f2, setF2] = useState<'all' | 'hmr' I 'error'>('all');",
        "  const steps = [",
        "    { id: 'extract', label: 'Sync Sandbox'. shortLabel: 'Sync', status: 'idle' },",
        "  ];",
        "  return { f1, f2, steps };",
        "};",
    ]
    rep87, _ = apply_filetype_tuning_rules(tsx87, list(range(1, len(tsx87) + 1)), cfg_tsx, full_path="DualConsole.tsx", ext=".tsx")
    assert rep87[1].endswith("ParsableConfig,")
    assert rep87[5] == "  edges: Array<{ fromId: string; toId: string; protocol: string }>;"
    assert "'error' | 'hmr'>('all');" in rep87[8]
    assert "'hmr' | 'error'>('all');" in rep87[9]
    assert "label: 'Sync Sandbox', shortLabel: 'Sync'," in rep87[11]
    ok87, err87, _ = validate_file_syntax_for_tuning("\n".join(rep87), cfg_tsx, ext=".tsx")
    assert ok87 is True, f"TSX failed after Fix #87: {err87}"


def test_fix_88_dixui3_zero_byte_universal_rules():
    from services.file_type_ocr_tuner import apply_filetype_tuning_rules, get_ocr_tuning_for_file

    cfg_tsx = get_ocr_tuning_for_file("DIXUI/src/TitleBar.tsx", ".tsx")
    tsx88 = [
        "import { LS_CONSTANTS } from 'constants';",
        "export const SCWrap = styled(SCBase)<{ isTitleBarInUse: boolean j>`",
        "  display: flex;",
        "`;",
        "const VoiceWrapper = {t children }: any) => {",
        "  const cfg = {",
        "    valuesList: [2.22]",
        "    coverageAmount: 10000,",
        "    handleAddRemove: () => ((),",
        "  };",
        "  const { a } = titleBarCopy:",
        "  const arr = [g1, ..-pmtGroups];",
        "  const show = LSService.getItem(LS CONSTANTS.EXTERNAL_FOOTER) === 'true';",
        "  const idx = text.indexOf(****);",
        "  map.set(fieldCode. []);",
        "  expect(getHeightValue({0)).toBeUndefined();",
        "  vi.advanceTimersByTime(INACTIVITY_TIMEOUT - MODAL_TIMEOUT) * 0.75);",
        "  fn(",
        "    seg as LoanEntities.ISectionSegment.",
        "    'FIELD-CITIZENSHIP''",
        "  );",
        "  return (",
        "    <TitleBarModule.TitleBarContext.Prcvider",
        "      branding={{",
        "        cobrandingPartner: { ...mock, logoUrl: '' }.",
        "      >",
        "      <SCAmountHeader>{t('KEY', { frequency: billingFreq )}</SCAmountHeader>",
        "      <Box style={(0)) />",
        "    </TitleBarModule.TitleBarContext.Provider>",
        "  );",
        "};",
    ]
    rep88, _ = apply_filetype_tuning_rules(tsx88, list(range(1, len(tsx88) + 1)), cfg_tsx, full_path="TitleBar.tsx", ext=".tsx")
    assert rep88[1] == "export const SCWrap = styled(SCBase)<{ isTitleBarInUse: boolean }>`"
    assert rep88[4] == "const VoiceWrapper = ({ children }: any) => {"
    assert rep88[6] == "    valuesList: [2.22],"
    assert rep88[8] == "    handleAddRemove: () => {},"
    assert rep88[10] == "  const { a } = titleBarCopy;"
    assert rep88[11] == "  const arr = [g1, ...pmtGroups];"
    assert "LS_CONSTANTS.EXTERNAL_FOOTER" in rep88[12]
    assert "text.indexOf('**');" in rep88[13]
    assert rep88[14] == "  map.set(fieldCode, []);"
    assert rep88[15] == "  expect(getHeightValue({})).toBeUndefined();"
    assert "vi.advanceTimersByTime((INACTIVITY_TIMEOUT - MODAL_TIMEOUT) * 0.75);" in rep88[16]
    assert rep88[18].endswith("ISectionSegment,")
    assert rep88[19] == "    'FIELD-CITIZENSHIP'"
    assert "<TitleBarModule.TitleBarContext.Provider" in rep88[22]
    assert rep88[24].endswith("},")
    assert rep88[25] == "      }}>"
    assert "{t('KEY', { frequency: billingFreq })}</SCAmountHeader>" in rep88[26]
    assert "style={{}}" in rep88[27]


def test_fix_89_wrap_blank_locked_tier2_guard_and_insurance_dixui4_rules(monkeypatch, tmp_path):
    from services import file_type_ocr_tuner as tuner
    from services.file_type_ocr_tuner import apply_filetype_tuning_rules, get_ocr_tuning_for_file

    # 1. Verify Fix #89c universal rules (InsuranceApp + DIXUI Pt4)
    cfg_tsx = get_ocr_tuning_for_file("InsuranceApp/src/Handler.tsx", ".tsx")
    tsx89 = [
        "import { getForm, hasLoad } from \u00b7./utils';",
        "export const fmt = (rounded: number, hasDecimals: boolean) => {",
        "  return `$${rounded.toLocaleString('en-US', {",
        "    minimumFractionDigits: hasDecimals ? 2 : 0,",
        "    maximumFractionDigits: 2,",
        "  });",
        "};",
        "const seg = {",
        "  dataFields: [{ fieldCode: 'FIELD-DISCLOSURES', fieldLabel  as any],",
        "};",
        "const err = {",
        "  apiError: new ApiError(",
        "    'RC_NO_REPLACEMENT',",
        "    'Cannot process online'",
        "  ],",
        "};",
        "const resp = {",
        "  url: `${base}?rid=${id}${",
        "    x !== null",
        "      ? `&pid=${x}`",
        "      :",
        "  .",
        "};",
        "const jwt = 'bearer eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9.eyJpYXQiOjE1MDk2MjY2NjMs ImNVbnN1bWVySWQiOiJGQzM xREUzOCJ9.sig';",
        "const j1 = '[\\\"fieldCode\":\"A\",\"value\":\"1\"}, {\"fieldCode\":\"B\",\"value\":\"2\"}]';",
        "const j2 = '[I\"fieldCode\":\"A\",\"value\":\"false\"}I';",
        "flushSync()} => {",
        "  expect(screen.getAl1ByText('FINAL_RATE (frequency=Semiannual))).toHaveLength(2);",
        "});",
    ]
    rep89, _ = apply_filetype_tuning_rules(tsx89, list(range(1, len(tsx89) + 1)), cfg_tsx, full_path="Handler.tsx", ext=".tsx")
    assert rep89[0] == "import { getForm, hasLoad } from './utils';"
    assert rep89[5] == "  })}`;"
    assert rep89[8] == "  dataFields: [{ fieldCode: 'FIELD-DISCLOSURES', fieldLabel } as any],"
    assert rep89[14] == "  ),"
    assert rep89[20] == "      : ''"
    assert rep89[21] == "  }`,"
    assert " " not in rep89[23].split("bearer ", 1)[1]
    assert rep89[24] == 'const j1 = \'[{"fieldCode":"A","value":"1"},{"fieldCode":"B","value":"2"}]\';'
    assert rep89[25] == 'const j2 = \'[{"fieldCode":"A","value":"false"}]\';'
    assert rep89[26] == "flushSync(() => {"
    assert rep89[27] == "  expect(screen.getAllByText('FINAL_RATE (frequency=Semiannual)')).toHaveLength(2);"

    # 2. Verify Fix #89b Tier-2 guard: NEVER let single-row targeted Re-OCR chop Row 2 off a wrapped line!
    import cv2
    import numpy as np

    fake_png = tmp_path / "frame_00016_00027.png"
    img = np.full((300, 1280, 3), 24, dtype=np.uint8)
    # Paint fake code ink along single row y=50..68 (~80 chars wide = ~920px)
    img[50:68, 120:1040] = (200, 150, 90)
    cv2.imwrite(str(fake_png), img)

    # Mock gutter map where line 23 -> line 24 spans 54px (2.0 * pitch_y = 2 wrapped visual rows!)
    import services.map_ocr_engine as moe
    import ocr_engine as oe

    monkeypatch.setattr(
        moe,
        "probe_map_gutter_bounds_fast",
        lambda *_a, **_kw: {"gutter_map": [(59.0, 23), (113.0, 24)], "pitch_y": 27.0},
    )
    monkeypatch.setattr(oe, "detect_editor_gutter_geometry", lambda *_a, **_kw: {"x_code_start": 100})
    monkeypatch.setattr(oe, "compute_editor_code_x_end", lambda w, xcs, sc: w - 20)

    called_rec = []

    class _DummyRec:
        def __call__(self, crops):
            called_rec.append(len(crops))
            return [("import mockAppPaymentMethod from '../../../mocks/mock-api/mock-get-insurance-app-", 0.99)] * len(crops), None

    class _DummyOcr:
        text_recognizer = _DummyRec()

    monkeypatch.setattr(oe, "get_rapid_ocr", lambda: _DummyOcr())

    wrapped_line = "import mockAppPaymentMethod from '../../../mocks/moc`-api/mock-get-insurance-app-payment_method.json';"
    pairs = [(23, wrapped_line), (24, "export const ok = 1;")]
    mf = {
        "full_path": "DIXUI/src/App.stories.tsx",
        "file_type": ".tsx",
        "expected_bytes": len("\n".join(t for _, t in pairs).encode("utf-8")) + 1,
        "expected_lines": 2,
    }
    out_pairs, fixes = tuner.run_closed_loop_targeted_reocr(
        mf,
        pairs,
        {23: {"confidence": 0.75, "frame_id": "frame_00016_00027"}},
        frames_by_id={"frame_00016_00027": str(fake_png)},
    )
    assert out_pairs[0][1] == wrapped_line, f"Wrapped line was chopped! Got: {out_pairs[0][1]!r}"
    assert not called_rec, f"Expected multi-row wrapped line to skip single-row rec_fn, got {called_rec}"


def test_fix_90_insurance_and_dixui4_syntax_and_styles_rules():
    from services.file_type_ocr_tuner import apply_filetype_tuning_rules, get_ocr_tuning_for_file

    cfg_tsx = get_ocr_tuning_for_file("DIXUI/src/Page.tsx", ".tsx")
    tsx90 = [
        "export const ChasePaymentPage = (({",
        "    insuranceAppResponse: provided,",
        ":\u2190:\u00b7\u00b7:\u00b7\u00b7",
        "    insuranceAppResponse?: IInsuranceApp;",
        "}): JSX.Element => {",
        '    const id = `${map.get("k")?.value ?? \'\'}`".trim();',
        '    const msg = `Invalid "coverage" of ${riderCoverage ?? \'???\') for "${code}".`;',
        "    const tok = (JSON.parse(u) as { access_token?: string 1)?.access_token;",
        "    const sel = arr.find((x) => {",
        "        return false;",
        "    ) ?? ;",
        "    const req = {",
        "        payload: {},",
        "    as any;",
        "    const calc = () => {",
        "        return {",
        "            riderPayment: total + Number.parseFloat(sanitizeMoney(amt),",
        "        );",
        "    };",
        "    clear([",
        "        errorMessage",
        "            ListedRoutes.appResume,",
        "    ]);",
        "    const row = { fieldCode: 'A', value: '$8.80* },",
        "    test.each`",
        "        code | type",
        "        $f` 2016 siterm80 `} | ${'Term'}",
        "        ${'PREFIX 2016`} | ${'Term'}",
        "    (",
        "        'desc',",
        "        () => {}",
        "    );",
        "    return null;",
        "};",
        "export const SCForm = styled.div`",
        "    ${({ on }) => !on && css`",
        "        height: 0px;",
        "    `};",
        "`;",
    ]
    rep90, _ = apply_filetype_tuning_rules(tsx90, list(range(1, len(tsx90) + 1)), cfg_tsx, full_path="Page.tsx", ext=".tsx")
    assert rep90[0] == "export const ChasePaymentPage = ({"
    assert rep90[2] == "}: {"
    assert rep90[5] == '    const id = `${map.get("k")?.value ?? \'\'}`.trim();'
    assert rep90[6] == '    const msg = `Invalid "coverage" of ${riderCoverage ?? \'???\'} for "${code}".`;'
    assert rep90[7] == "    const tok = (JSON.parse(u) as { access_token?: string })?.access_token;"
    assert rep90[10] == "    }) ?? '';"
    assert rep90[13] == "    } as any;"
    assert rep90[16] == "            riderPayment: total + Number.parseFloat(sanitizeMoney(amt)),"
    assert rep90[17] == "        };"
    assert rep90[20] == "        errorMessage("
    assert rep90[23] == "    const row = { fieldCode: 'A', value: '$8.80' },"
    assert rep90[26] == "        ${'2016 siterm80'} | ${'Term'}"
    assert rep90[27] == "        ${'PREFIX 2016'} | ${'Term'}"
    assert rep90[28] == "    `("
    assert rep90[37] == "    `}"


def test_fix_91_navigate_teams_onedrive_imports_is_markdown_map_filename():
    import inspect
    from services import ui_automator_service as uas

    src = inspect.getsource(uas.navigate_teams_onedrive_path_to_markdown)
    assert "from alignment_engine import is_markdown_map_filename" in src
    assert "want_map = bool(is_markdown_map_filename(eff_file))" in src


def test_fix_92_dixui1_and_dixui4_universal_rules():
    from services.file_type_ocr_tuner import apply_filetype_tuning_rules, get_ocr_tuning_for_file

    cfg_tsx = get_ocr_tuning_for_file("DIXUI/src/App.tsx", ".tsx")
    tsx92 = [
        "import a from '../../../mocks/mock-api/a.json';",
        "import b from '../../../mocks/mock-api/b.json';",
        "import c from '../../../mocks/mock-api/c.json';",
        "import d from '../../../mocks/moc'-api/d.json';",
        "export const Comp = ({ modalType }: Props): JSX.Element - null => {",
        "    const [pmtDetails, setPmtDetailsl = useState<string>('');",
        "    let segs: string[] = [SegmentCode.A, SegmentCode.B[];",
        "    mockApi.mockResolvedValue());",
        "    mockApi.mockResolvedValue({ payload: [{ productCode: 'TERM' }, { productCode: 'GAWL' } });",
        "    const { container } = render(<CardTag id='' type={CardTagType.APPROVED} />));",
        "    const note = { value: +**NOTE:'* modal dimensions differ.', };",
        "    const ctx = { handleSet: () => ({), };",
        "    const f = async (",
        "        token?: string",
        "    }: Promise<void> => {",
        "        return JSON.parse(JSON.stringify(mockApp).payload as any;",
        "    );",
        "    useEffect(() => {",
        "        poll();",
        "    1, pollingInterval):",
        "    useEffect(() => {",
        "        fetchUrl();",
        "    }, [a, b, navigatel);",
        "    return (",
        "        <Ctx.Provider",
        "            value={{",
        "                showLoading: true,",
        "            >",
        "            <Child />",
        "        </Ctx.Provider>",
        "    );",
        "};",
    ]
    rep92, _ = apply_filetype_tuning_rules(tsx92, list(range(1, len(tsx92) + 1)), cfg_tsx, full_path="App.tsx", ext=".tsx")
    assert rep92[3] == "import d from '../../../mocks/mock-api/d.json';"
    assert rep92[4] == "export const Comp = ({ modalType }: Props): JSX.Element | null => {"
    assert rep92[5] == "    const [pmtDetails, setPmtDetails] = useState<string>('');"
    assert rep92[6] == "    let segs: string[] = [SegmentCode.A, SegmentCode.B];"
    assert rep92[7] == "    mockApi.mockResolvedValue({});"
    assert rep92[8] == "    mockApi.mockResolvedValue({ payload: [{ productCode: 'TERM' }, { productCode: 'GAWL' }] });"
    assert rep92[9] == "    const { container } = render(<CardTag id='' type={CardTagType.APPROVED} />);"
    assert rep92[10] == "    const note = { value: '**NOTE:** modal dimensions differ.', };"
    assert rep92[11] == "    const ctx = { handleSet: () => {}, };"
    assert rep92[14] == "    ): Promise<void> => {"
    assert rep92[15] == "        return JSON.parse(JSON.stringify(mockApp)).payload as any;"
    assert rep92[16] == "    };"
    assert rep92[19] == "    }, pollingInterval);"
    assert rep92[22] == "    }, [a, b, navigate]);"
    assert rep92[27] == "            }}>"


def test_fix_93_gap_backtrack_climbs_past_intervening_wrapped_lines():
    import asyncio
    import numpy as np
    from dag_nodes.part_gap_backtrack_node import execute_gutter_gap_backtrack

    dummy_img = np.zeros((100, 100, 3), dtype=np.uint8)
    arrows_sent = []
    page_ups_sent = []

    # Simulate CommonUI Pt8 EOF overshoot: frontier=13470 (was_in_wrap=True), screen landed at L13523!
    # Stepping Up enters intervening 0-gutter wrapped line L13522 (top=0), then PageUp climbs to L13471..13478!
    probe_seq = [
        {"top_line": 0, "safe_bottom_line": 0, "bottom_line": 0, "caret_zone": "top"},
        {"top_line": 13471, "safe_bottom_line": 13478, "bottom_line": 13478, "caret_zone": "top"},
    ]

    async def _disp(delta: int):
        arrows_sent.append(delta)

    async def _pgup(n: int):
        page_ups_sent.append(n)

    async def _settle(_prev):
        return b"png", dummy_img, True

    async def _probe(_raw, _tag):
        return probe_seq.pop(0) if probe_seq else {"top_line": 13471, "safe_bottom_line": 13478, "bottom_line": 13478}

    async def _nav(**_kw):
        return {}

    res = asyncio.run(
        execute_gutter_gap_backtrack(
            frontier_line=13470,
            cur_top=13523,
            cur_safe_bot=13527,
            cur_bot=13528,
            cur_snap=b"png",
            cur_img=dummy_img,
            cur_probe={"top_line": 13523, "safe_bottom_line": 13527, "bottom_line": 13528, "caret_zone": "bottom"},
            target_overlap=0,
            visible_visual_rows=22,
            caret_pos="bottom",
            target_total_lines=13527,
            max_up_arrow_attempts=6,
            use_page_up_for_large_gaps=True,
            dispatch_arrows_fn=_disp,
            wait_settle_fn=_settle,
            probe_frame_fn=_probe,
            navigate_to_target_fn=_nav,
            dispatch_page_up_fn=_pgup,
            was_in_wrap=True,
        )
    )
    assert res["recovered"] is True, f"Expected backtrack to climb past intervening 0-gutter wrap, got {res}"
    assert res["top_line"] == 13471
    assert page_ups_sent, f"Expected PageUp to climb past intervening 0-gutter wrap, arrows={arrows_sent}"
    assert all(a < 0 for a in arrows_sent), f"Should NEVER reverse downward into L13523 when far past frontier: {arrows_sent}"


def test_fix_94_analyzer_pt2_universal_rules():
    from services.file_type_ocr_tuner import apply_filetype_tuning_rules, get_ocr_tuning_for_file

    cfg_tsx = get_ocr_tuning_for_file("analyzer/src/App.tsx", ".tsx")
    tsx94 = [
        "import type {",
        "  FolderDeleteArtifactFile, FolderDeleteScheduleArtifact.",
        "  FolderDeleteDbArtifact,",
        "} from './types';",
        "import { IframeInspectorDrawer.} from './IframeInspectorDrawer';",
        "import {",
        "  Trash2, Wand2, \u00d7",
        "} from 'lucide-react';",
        "export type DistributedTraceTier = 'dom' | 'frontend' | 'backend'  'orm' | 'microservice';",
        "export type TourElementId = GeneratedTourElementId I (string & {});",
        'export type CharCategory = \'Compact (<500)\' | "Massive (>10000)\';',
        "export type Act =",
        "  | { type: 'START' }",
        "  I{ type: 'STOP'}",
        "export function subscribeCursor(listener. (state: S) => void): () => void {",
        "  const hostPort = typeof window !== 'undefined' && window.location.port ? window.location.port:3000';",
        "  if (absSec < 60) return diff >= 0 ? 'in ${absSec}s` : '${absSec}s ago';",
        "  const saved = JSON.parse(window.localStorage.getItem('k') || '{}';",
        "  const cfgs = [",
        "    'vite.config.cts'",
        "  1 as const;",
        "  return () => {};",
        "}",
    ]
    rep94, _ = apply_filetype_tuning_rules(tsx94, list(range(1, len(tsx94) + 1)), cfg_tsx, full_path="App.tsx", ext=".tsx")
    assert rep94[1].endswith("FolderDeleteScheduleArtifact,")
    assert rep94[4] == "import { IframeInspectorDrawer } from './IframeInspectorDrawer';"
    assert rep94[6] == "  Trash2, Wand2, X"
    assert "'backend' | 'orm'" in rep94[8]
    assert rep94[9] == "export type TourElementId = GeneratedTourElementId | (string & {});"
    assert rep94[10] == "export type CharCategory = 'Compact (<500)' | 'Massive (>10000)';"
    assert rep94[13].startswith("  | { type: 'STOP'")
    assert rep94[14] == "export function subscribeCursor(listener: (state: S) => void): () => void {"
    assert ": '3000';" in rep94[15]
    assert "`in ${absSec}s` : `${absSec}s ago`" in rep94[16]
    assert rep94[17].endswith("|| '{}');")
    assert rep94[20] == "  ] as const;"


def test_fix_95_analyzer_discriminated_union_and_inline_rules():
    from services.file_type_ocr_tuner import apply_filetype_tuning_rules, get_ocr_tuning_for_file

    cfg_tsx = get_ocr_tuning_for_file("analyzer/src/Types.tsx", ".tsx")
    tsx95 = [
        "export type Evt =",
        "  I{ type: 'launch'; slotId: string }",
        "  | { type: 'clear'; slotId: string }",
        "  I( type: 'SET_PLAYING'; isPlaying: boolean )",
        "  I( type: 'COMPLETE'; stepId?: string }",
        "export type Kind =",
        "  | 'selector'",
        "  I'custom-predicate';",
        "export interface BaseRes { success: boolean; error?: string: }",
        "export const run = (detail: any, absHr: number, diff: number) => {",
        "  if (detail?.session) setActive(detail.session):",
        "  iframeRef.current?.contentWindow?.postMessage(payload, **');",
        "  const s = diff >= 0 ? `in ${absHr}h` : ${absHr}h ago`;",
        "  emit({",
        "    targetRect: cur.r ? { ...cur.r } : null);",
        "  });",
        "  return s;",
        "};",
    ]
    rep95, _ = apply_filetype_tuning_rules(tsx95, list(range(1, len(tsx95) + 1)), cfg_tsx, full_path="Types.tsx", ext=".tsx")
    assert rep95[1] == "  | { type: 'launch'; slotId: string }"
    assert rep95[3] == "  | { type: 'SET_PLAYING'; isPlaying: boolean }"
    assert rep95[4] == "  | { type: 'COMPLETE'; stepId?: string }"
    assert rep95[7] == "  | 'custom-predicate';"
    assert rep95[8] == "export interface BaseRes { success: boolean; error?: string; }"
    assert rep95[10] == "  if (detail?.session) setActive(detail.session);"
    assert rep95[11] == "  iframeRef.current?.contentWindow?.postMessage(payload, '*');"
    assert rep95[12] == "  const s = diff >= 0 ? `in ${absHr}h` : `${absHr}h ago`;"
    assert rep95[14] == "    targetRect: cur.r ? { ...cur.r } : null"


def test_fix_96_commonui6_zero_to_two_byte_universal_rules():
    from services.file_type_ocr_tuner import apply_filetype_tuning_rules, get_ocr_tuning_for_file

    cfg_tsx = get_ocr_tuning_for_file("CommonUI/src/Comp.tsx", ".tsx")
    tsx96 = [
        "import { authActions } trom 'store/authentication';",
        "export interface IProps {",
        "  onChange: (accountId. string, errs: any) => void;",
        "  stepDefinitions?: ISteps; I definition of each step in the modal flow",
        "}",
        "export const allFacts: IFact['type']l] = ['number'];",
        "export const fn = (): null [(",
        "  notification: INotification;",
        "} => null;",
        "export const Demo = ({",
        "  parentIndex = 0",
        "} => {",
        "  const ok = parent.items.length > O;",
        "  const cfg = {",
        "    mode:''view\",",
        "  };",
        "  const s = styled.div`",
        "    ${({ on }) => on && css`",
        "      color: red;",
        "    `",
        "    ${Theme.getFontStyles('label1')}",
        "  `;",
        "  return (",
        "    <UserContext.Provider value={\u2191 token }>",
        "      <InvalidUnlockContent duratio.1={3000} />",
        "      <Rule {..\u00b7getRuleProps()} />",
        "      <SignInWizard f...f ...mockProps, onClose: jest.fn() 1} />",
        "      <Box",
        "        hasBorderBottom={ok} ref={ref}>",
        "        ref={ref}>",
        "        <Btn",
        "          onClick={(): void => onClickExpand()",
        "          aria-expanded={ok}",
        "          onChange={(event): void => {}",
        "            handleChange(event);",
        "          }}",
        "        />",
        "        {t('BODY',\u2191",
        "          a,",
        "        })}",
        "        {listItems?.map({ text, subText }, index) => {",
        "          <span key={index}>{text}</span>",
        "        ))}",
        "      </Box>",
        "    </UserContext.Provider>",
        "  );",
        "};",
    ]
    rep96, _ = apply_filetype_tuning_rules(tsx96, list(range(1, len(tsx96) + 1)), cfg_tsx, full_path="Comp.tsx", ext=".tsx")
    assert rep96[0] == "import { authActions } from 'store/authentication';"
    assert rep96[2] == "  onChange: (accountId: string, errs: any) => void;"
    assert rep96[3] == "  stepDefinitions?: ISteps; // definition of each step in the modal flow"
    assert rep96[5] == "export const allFacts: IFact['type'][] = ['number'];"
    assert rep96[6] == "export const fn = (): null | {"
    assert rep96[11] == "}) => {"
    assert rep96[12] == "  const ok = parent.items.length > 0;"
    assert rep96[14] == "    mode: 'view',"
    assert rep96[19] in ("    `}", "    `};")
    assert rep96[23] == "    <UserContext.Provider value={{ token }}>"
    assert rep96[24] == "      <InvalidUnlockContent duration={3000} />"
    assert rep96[25] == "      <Rule {...getRuleProps()} />"
    assert rep96[26] == "      <SignInWizard {...{...mockProps, onClose: jest.fn()}} />"
    assert rep96[28] == "        hasBorderBottom={ok}"
    assert rep96[31] == "          onClick={(): void => onClickExpand()}"
    assert rep96[33] == "          onChange={(event): void => {"
    assert rep96[37] == "        {t('BODY', {"
    assert rep96[40] == "        {listItems?.map(({ text, subText }, index) => ("


def test_fix_97_prune_disconnected_wrap_tail_frames():
    """
    Fix #97 regression test:
    When a trailing 0-gutter wrap chain's first frame (PD1) has `stitch_overlap_rows == 0`
    (`OVLP:0r`, proving an interrupted recovery jump landed in a different wrapped font line),
    `prune_disconnected_wrap_tail_frames` deletes ONLY that corrupted trailing wrap chain and
    leaves the preceding guttered anchor frame intact. Healthy wrap chains (`stitch_overlap_rows >= 1`)
    are NEVER pruned.
    """
    from services.part_decoupled_capture_service import prune_disconnected_wrap_tail_frames

    deleted_ids = []
    frames_bad = [
        {"frame_id": "frame_13444_13465", "top_line": 13444, "bottom_line": 13465, "wrap_telemetry": {}},
        {"frame_id": "frame_13466_13470", "top_line": 13466, "bottom_line": 13470, "wrap_telemetry": {}},
        {
            "frame_id": "frame_13470_13470_wrap0629",
            "top_line": 13470,
            "bottom_line": 13470,
            "wrap_telemetry": {"is_zero_gutter": True, "parent_line": 13470, "pd_from_parent": 1, "stitch_overlap_rows": 0},
        },
        {
            "frame_id": "frame_13470_13470_wrap0630",
            "top_line": 13470,
            "bottom_line": 13470,
            "wrap_telemetry": {"is_zero_gutter": True, "parent_line": 13470, "pd_from_parent": 2, "stitch_overlap_rows": 4},
        },
    ]
    kept, pruned = prune_disconnected_wrap_tail_frames(
        frames_bad,
        project_id="proj_test",
        delete_fn=lambda fid: deleted_ids.append(fid),
    )
    assert [f["frame_id"] for f in kept] == ["frame_13444_13465", "frame_13466_13470"]
    assert [f["frame_id"] for f in pruned] == ["frame_13470_13470_wrap0629", "frame_13470_13470_wrap0630"]
    assert deleted_ids == ["frame_13470_13470_wrap0629", "frame_13470_13470_wrap0630"]

    # Healthy wrap chain (stitch_overlap_rows > 0 on PD1) MUST NOT be pruned!
    deleted_ok = []
    frames_ok = [
        {"frame_id": "frame_13466_13470", "top_line": 13466, "bottom_line": 13470, "wrap_telemetry": {}},
        {
            "frame_id": "frame_13470_13470_wrap0629",
            "top_line": 13470,
            "bottom_line": 13470,
            "wrap_telemetry": {"is_zero_gutter": True, "parent_line": 13470, "pd_from_parent": 1, "stitch_overlap_rows": 3},
        },
    ]
    kept_ok, pruned_ok = prune_disconnected_wrap_tail_frames(
        frames_ok,
        project_id="proj_test",
        delete_fn=lambda fid: deleted_ok.append(fid),
    )
    assert len(kept_ok) == 2
    assert pruned_ok == []
    assert deleted_ok == []


































