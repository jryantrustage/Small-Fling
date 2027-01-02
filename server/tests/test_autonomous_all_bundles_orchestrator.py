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
