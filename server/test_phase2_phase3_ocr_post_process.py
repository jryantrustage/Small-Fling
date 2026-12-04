"""
Unit & Integration Tests for Phase 2 -> Phase 3 OCR Pre-Compile Validation,
Hierarchical Part->File->Line<->Gutter Correlation, Auto-Resolution, Diff View & Dual Scoring.
"""

import asyncio
import json
import sys
from pathlib import Path

import pytest

SERVER_DIR = Path(__file__).resolve().parent
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

from services.ocr_post_processor import (
    auto_resolve_ocr_line,
    detect_col0_risk_lines,
    extract_part_segments,
    normalize_vfs_filenames_and_imports,
    run_pre_compile_ocr_post_process,
    strip_file_extraction_artifacts,
)
from dag_nodes.base import DagBlackboard
from dag_nodes.markdown_tag_parser_node import MarkdownTagParserNode
from dag_nodes.ast_compiler_validator_node import AstCompilerValidatorNode
from dag_nodes.sandbox_ide_node import SandboxIdeNode
from services import state


def test_auto_resolve_all_empirical_ocr_categories():
    # 1. Non-ASCII / fullwidth leaks
    out, fixes = auto_resolve_ocr_line("const ids = items.filter((id): id is number => typeof id === 'number'】 ?? [];", ".ts")
    assert "】" not in out and "typeof id === 'number')" in out
    assert any(f["category"] == "non_ascii_leak" for f in fixes)

    out2, _ = auto_resolve_ocr_line("type Mode = 'json' 」 'workbook';", ".ts")
    assert out2 == "type Mode = 'json' | 'workbook';"

    out3, _ = auto_resolve_ocr_line("const ms = 365 ＊ 86400;", ".ts")
    assert "365 * 86400" in out3

    # 2. Single-quoted template literals & broken interpolations & empty strings
    out4, _ = auto_resolve_ocr_line("const msg = 'Bearer $(token}';", ".ts")
    assert out4 == "const msg = `Bearer ${token}`;"

    out5, _ = auto_resolve_ocr_line("const val = ok ? text : -';", ".ts")
    assert out5 == "const val = ok ? text : '';"

    # 3. Delimiter closers & Array<l & trailing colon & import dot
    out6, _ = auto_resolve_ocr_line("  }];", ".ts")
    assert out6 == "  });"
    out7, _ = auto_resolve_ocr_line("  }};", ".ts")
    assert out7 == "  });"
    out8, _ = auto_resolve_ocr_line("function f(items: Array<l id: string }>) {", ".ts")
    assert "Array<{ id: string }>" in out8
    out9, _ = auto_resolve_ocr_line("thrownew Error('boom'):", ".ts")
    assert out9 == "throw new Error('boom');"
    out10, _ = auto_resolve_ocr_line("import { History.Image, Play } from 'lucide-react';", ".tsx")
    assert "History, Image" in out10

    # 4. Logical OR & TypeScript union pipes
    out11, _ = auto_resolve_ocr_line("if (!a ll !b Il c II d) return;", ".ts")
    assert out11 == "if (!a || !b || c || d) return;"
    out12, _ = auto_resolve_ocr_line("export function resolve(p: string I null, q: string lundefined) {", ".ts")
    assert "string | null" in out12 and "string | undefined" in out12

    # 5. JSDoc & JSX combos
    out13, _ = auto_resolve_ocr_line("  [>>", ".ts")
    assert out13 == "  /**"
    out14, _ = auto_resolve_ocr_line("  >[", ".ts")
    assert out14 == "  */"
    out15, _ = auto_resolve_ocr_line("  <Icon size={16} [>", ".tsx")
    assert out15 == "  <Icon size={16} />"
    out16, _ = auto_resolve_ocr_line("  >>", ".tsx")
    assert out16 == "  <>"
    out17, _ = auto_resolve_ocr_line("  >[>", ".tsx")
    assert out17 == "  </>"

    # 6. Digit / letter swaps & CSS
    out18, _ = auto_resolve_ocr_line("for (let i = O; i < 1oo; i++) { if (arr[O] === o) break; }", ".ts")
    assert "let i = 0; i < 100" in out18 and "arr[0] === 0" in out18
    out19, _ = auto_resolve_ocr_line(".box { width: 1o0%; padding: 9px1opx; font-weight: 6oo; background: #eof2fe; min-width: O; }", ".css")
    assert "100%" in out19 and "9px 10px" in out19 and "600" in out19 and "#e0f2fe" in out19 and "min-width: 0;" in out19
    out20, _ = auto_resolve_ocr_line(".bg { background: 1inear-gradient(90deg, #1o232e, #a7f3do); }", ".css")
    assert "linear-gradient" in out20 and "#10232e" in out20 and "#a7f3d0" in out20

    # 7. Symmetric-letter casing & merged tokens
    out21, _ = auto_resolve_ocr_line("const [x, setX] = usestate(JsoN.stringify(data));", ".tsx")
    assert "useState(JSON.stringify(data))" in out21
    out22, _ = auto_resolve_ocr_line("const sql = 'SELEcT id FRoM items wHEREis_deleted = 0';", ".ts")
    assert "SELECT id FROM items WHERE is_deleted = 0" in out22

    # 8. JSON repairs
    out23, _ = auto_resolve_ocr_line('  "value": "Click \\"Yesl" to continue",', ".json")
    assert '\\"Yes\\"' in out23


def test_boundary_stripping_and_filename_normalization():
    raw_tsx = 'chars="28208" -->\n```typescript\nimport { computeDagLayout } from "./dag/layout";\nexport const x = 1;\n```\n'
    cleaned, lead_strip, b_fixes, anoms = strip_file_extraction_artifacts(raw_tsx, ".tsx", "src/web/App.tsx")
    assert lead_strip == 2
    assert cleaned.startswith('import { computeDagLayout }')
    assert not cleaned.endswith("```")
    assert len(b_fixes) == 3

    # Multi-part bundle header bleed at EOF
    bleed_ts = (
        "export const a = 1;\n\n"
        "# DemoProject (Part 2 of 3)\n"
        "> **Generated by Analyser** / 2026-12-01\n"
        "## Directory Structure (Part 2 of 3)\n"
        "```\n├── src/a.ts\n```"
    )
    cleaned2, _, b_fixes2, anoms2 = strip_file_extraction_artifacts(bleed_ts, ".ts", "src/a.ts")
    assert cleaned2 == "export const a = 1;"
    assert any(f["rule_id"] == "BOUNDARY_TRIM_PART_HEADER_BLEED" for f in b_fixes2)
    assert any(a["type"] == "part_boundary_bleed_trimmed" for a in anoms2)

    # Filename normalization via cross-file imports
    vfs = [
        {
            "path": "src/web/App.tsx",
            "normalized_path": "src/web/App.tsx",
            "ext": ".tsx",
            "content": (
                "import { computeLayout } from './dag/layout';\n"
                "import { CopilotOverlay } from './CopilotOverlay';\n"
                "import { WorkflowToolbar } from './dag/WorkflowToolbar';\n"
                "import { runFigma } from '../figma-workflow.js';\n"
            ),
            "tag_start_md_line": 10,
            "start_md_line": 11,
            "end_md_line": 16,
            "source_frame_ids": ["frame_0001"],
        },
        {"path": "src/web/dagllayout.ts", "normalized_path": "src/web/dagllayout.ts", "ext": ".ts", "content": "export const computeLayout = () => 1;", "tag_start_md_line": 20, "start_md_line": 21, "end_md_line": 23, "source_frame_ids": ["frame_0001"]},
        {"path": "src/web/Copilot0verlay.tsx", "normalized_path": "src/web/Copilot0verlay.tsx", "ext": ".tsx", "content": "export const CopilotOverlay = () => null;", "tag_start_md_line": 30, "start_md_line": 31, "end_md_line": 33, "source_frame_ids": ["frame_0002"]},
        {"path": "src/web/dag/workflowToolbar.tsx", "normalized_path": "src/web/dag/workflowToolbar.tsx", "ext": ".tsx", "content": "export const WorkflowToolbar = () => null;", "tag_start_md_line": 40, "start_md_line": 41, "end_md_line": 43, "source_frame_ids": ["frame_0002"]},
        {"path": "src/figma-line -kflow.ts", "normalized_path": "src/figma-line -kflow.ts", "ext": ".ts", "content": "export const runFigma = () => true;", "tag_start_md_line": 50, "start_md_line": 51, "end_md_line": 53, "source_frame_ids": ["frame_0003"]},
    ]
    repairs = normalize_vfs_filenames_and_imports(vfs)
    repaired_map = {r["old_path"]: r["new_path"] for r in repairs}
    assert repaired_map["src/web/dagllayout.ts"] == "src/web/dag/layout.ts"
    assert repaired_map["src/web/Copilot0verlay.tsx"] == "src/web/CopilotOverlay.tsx"
    assert repaired_map["src/web/dag/workflowToolbar.tsx"] == "src/web/dag/WorkflowToolbar.tsx"
    assert repaired_map["src/figma-line -kflow.ts"] == "src/figma-workflow.ts"


def test_end_to_end_phase3_hierarchical_lineage_diff_and_dual_scores(monkeypatch):
    import shutil
    import db
    import dag_nodes.markdown_tag_parser_node as m_n10
    import dag_nodes.ast_compiler_validator_node as m_n11
    import dag_nodes.sandbox_ide_node as m_n12

    monkeypatch.setattr(db, "save_vfs_files", lambda *a, **k: None)
    monkeypatch.setattr(state, "save_persisted_state", lambda *a, **k: None)
    monkeypatch.setattr(m_n10, "resolve_project_id", lambda pid: pid or "test_phase3_postproc")
    monkeypatch.setattr(m_n11, "resolve_project_id", lambda pid: pid or "test_phase3_postproc")
    monkeypatch.setattr(m_n12, "resolve_project_id", lambda pid: pid or "test_phase3_postproc")
    # Construct a 2-part stitched markdown document with real OCR defects across both parts
    part1_lines = [
        "# SampleBundle (Part 1 of 2)",
        "> **Generated by Analyser** / 2026-12-03T12:00:00Z",
        "> Part: **1 of 2** / Files in this part: **1** (Total project files: **2**)",
        "",
        "### 1. `src/helper.ts`",
        '<!-- CODESCAN_FILE_START path="src/helper.ts" type="ts" size="180" lines="6" chars="180" -->',
        "```typescript",
        "export function formatLabel(val: string I null): string {",
        "  if (!val ll val.length === o) {",
        "const fallback = 'empty-${val}';",
        "    return fallback;",
        "  }",
        "  return val.tostring();",
        "}",
        "```",
        "<!-- CODESCAN_FILE_END -->",
    ]
    part2_lines = [
        "# SampleBundle (Part 2 of 2)",
        "> **Generated by Analyser** / 2026-12-03T12:00:00Z",
        "> Part: **2 of 2** / Files in this part: **1** (Total project files: **2**)",
        "",
        "### 1. `src/styles.css`",
        '<!-- CODESCAN_FILE_START path="src/styles.css" type="css" size="70" lines="3" chars="70" -->',
        "'css",
        ".card { width: 1o0%; padding: 8px1opx; color: #eof2fe; }",
        "```",
        "<!-- CODESCAN_FILE_END -->",
    ]
    full_md_lines = part1_lines + part2_lines
    full_md = "\n".join(full_md_lines)

    # Mock document_lines & captured_frames to test 1:1 gutter correlation
    orig_doc_lines = dict(state.document_lines)
    orig_frames = dict(state.captured_frames)
    try:
        state.document_lines.clear()
        state.captured_frames.clear()
        state.captured_frames["frame_p1_001"] = {
            "frame_id": "frame_p1_001",
            "page_index": 1,
            "top_line": 1,
            "bottom_line": len(part1_lines),
            "bounding_boxes": {
                "line_boxes": {ln: [90, 100 + ln * 20, 1800, 118 + ln * 20] for ln in range(1, len(part1_lines) + 1)},
                "gutter_boxes": {ln: [10, 100 + ln * 20, 80, 118 + ln * 20] for ln in range(1, len(part1_lines) + 1)},
            },
        }
        state.captured_frames["frame_p2_001"] = {
            "frame_id": "frame_p2_001",
            "page_index": 2,
            "top_line": len(part1_lines) + 1,
            "bottom_line": len(full_md_lines),
            "bounding_boxes": {
                "line_boxes": {ln: [90, 100 + (ln - len(part1_lines)) * 20, 1800, 118 + (ln - len(part1_lines)) * 20] for ln in range(len(part1_lines) + 1, len(full_md_lines) + 1)},
                "gutter_boxes": {ln: [10, 100 + (ln - len(part1_lines)) * 20, 80, 118 + (ln - len(part1_lines)) * 20] for ln in range(len(part1_lines) + 1, len(full_md_lines) + 1)},
            },
        }
        for i, txt in enumerate(full_md_lines, start=1):
            fid = "frame_p1_001" if i <= len(part1_lines) else "frame_p2_001"
            state.document_lines[i] = state.MasterLine(txt, line_number=i, gutter_number=i, frame_id=fid, confidence=0.92)

        bb = DagBlackboard(project_id="test_phase3_postproc", payload={"markdown": full_md})
        n10 = MarkdownTagParserNode()
        r10 = asyncio.run(n10.execute_core(bb))
        assert r10.status == "success"

        n11 = AstCompilerValidatorNode()
        r11 = asyncio.run(n11.execute_core(bb))
        assert r11.status == "success"

        n12 = SandboxIdeNode()
        r12 = asyncio.run(n12.execute_core(bb))
        assert r12.status == "success"

        ws = state.analyzer_workspaces["test_phase3_postproc"]
        hmap = ws["hierarchical_line_map"]
        scores = ws["ocr_and_correction_scores"]
        diffs = ws["diff_files"]

        # Verify hierarchical Part -> File -> Line <-> Bundle Part Line <-> Source Image Gutter
        assert hmap["bundle"]["total_parts"] == 2
        assert len(hmap["parts"]) == 2
        helper_line3 = hmap["by_file"]["src/helper.ts"][3]
        assert helper_line3["part_number"] == 1
        assert helper_line3["frame_id"] == "frame_p1_001"
        assert helper_line3["image_gutter_line"] == helper_line3["bundle_line"]
        assert helper_line3["col0_risk"] is True
        assert helper_line3["gutter_bbox"] is not None

        css_line1 = hmap["by_file"]["src/styles.css"][1]
        assert css_line1["part_number"] == 2
        assert css_line1["frame_id"] == "frame_p2_001"
        assert css_line1["part_line"] == css_line1["bundle_line"] - len(part1_lines)

        # Verify pre-compile auto-fixes made src/helper.ts compile with 0 TS syntax errors!
        assert ws["compilation_summary"]["syntax_errors_count"] == 0
        helper_file = next(f for f in ws["vfs_files"] if f["normalized_path"] == "src/helper.ts")
        assert "string | null" in helper_file["content"]
        assert "(!val || val.length === 0)" in helper_file["content"]
        assert "`empty-${val}`" in helper_file["content"]
        assert "val.toString()" in helper_file["content"]

        css_file = next(f for f in ws["vfs_files"] if f["normalized_path"] == "src/styles.css")
        assert "100%" in css_file["content"] and "8px 10px" in css_file["content"] and "#e0f2fe" in css_file["content"]

        # Verify Diff View entries & Dual Scores
        assert len(diffs) == 2
        assert scores["raw_ocr_score_pct"] < 100.0
        assert scores["correction_score_pct"] >= 95.0
        assert scores["combined_quality_score_pct"] > scores["raw_ocr_score_pct"]
        assert scores["counts"]["total_fixes_applied"] >= 6
        assert len(scores["per_part_scores"]) == 2
    finally:
        state.document_lines.clear()
        state.document_lines.update(orig_doc_lines)
        state.captured_frames.clear()
        state.captured_frames.update(orig_frames)
        state.analyzer_workspaces.pop("test_phase3_postproc", None)
        sb = SERVER_DIR / "storage" / "sandbox" / "test_phase3_postproc"
        if sb.exists():
            shutil.rmtree(sb, ignore_errors=True)


def test_fastapi_analyzer_endpoints_and_dag_connector_toggle(monkeypatch):
    import shutil
    import db
    import dag_nodes.markdown_tag_parser_node as m_n10
    import dag_nodes.ast_compiler_validator_node as m_n11
    import dag_nodes.sandbox_ide_node as m_n12
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from routers import analyzer_sandbox, orchestration

    monkeypatch.setattr(db, "save_vfs_files", lambda *a, **k: None)
    monkeypatch.setattr(state, "save_persisted_state", lambda *a, **k: None)
    monkeypatch.setattr(m_n10, "resolve_project_id", lambda pid: pid or "test_api_pid")
    monkeypatch.setattr(m_n11, "resolve_project_id", lambda pid: pid or "test_api_pid")
    monkeypatch.setattr(m_n12, "resolve_project_id", lambda pid: pid or "test_api_pid")
    monkeypatch.setattr(analyzer_sandbox, "resolve_project_id", lambda pid: pid or "test_api_pid")

    test_app = FastAPI()
    test_app.include_router(analyzer_sandbox.router)
    test_app.include_router(orchestration.router)
    client = TestClient(test_app)

    md_doc = "\n".join([
        "# ApiBundle (Part 1 of 1)",
        "> **Generated by Analyser** / 2026-12-03T12:00:00Z",
        "> Part: **1 of 1** / Files in this part: **2** (Total project files: **2**)",
        "",
        "### 1. `src/App.tsx`",
        '<!-- CODESCAN_FILE_START path="src/App.tsx" type="tsx" size="140" lines="4" chars="140" -->',
        "```tsx",
        "import { CopilotOverlay } from './CopilotOverlay';",
        "export const App = (ok: boolean) => {",
        "  return ok ? 'hi-${ok}' : -';",
        "};",
        "```",
        "<!-- CODESCAN_FILE_END -->",
        "",
        "### 2. `src/Copilot0verlay.tsx`",
        '<!-- CODESCAN_FILE_START path="src/Copilot0verlay.tsx" type="tsx" size="60" lines="2" chars="60" -->',
        "```tsx",
        "export const CopilotOverlay = () => null;",
        "```",
        "<!-- CODESCAN_FILE_END -->",
    ])

    orig_doc_lines = dict(state.document_lines)
    orig_frames = dict(state.captured_frames)
    try:
        state.document_lines.clear()
        state.captured_frames.clear()
        for i, txt in enumerate(md_doc.split("\n"), start=1):
            state.document_lines[i] = state.MasterLine(txt, line_number=i, gutter_number=i, frame_id="frame_api_01", confidence=0.95)
        state.captured_frames["frame_api_01"] = {
            "frame_id": "frame_api_01",
            "page_index": 1,
            "top_line": 1,
            "bottom_line": len(md_doc.split("\n")),
        }

        # 1. Run pre-compile fixes & AST check endpoint
        res = client.post("/api/analyzer/workspace/test_api_pid/run-pre-compile-fixes", json={"markdown": md_doc})
        assert res.status_code == 200
        body = res.json()
        assert body["status"] == "ok"
        assert body["ocr_and_correction_scores"]["correction_score_pct"] >= 90.0
        assert body["ocr_and_correction_scores"]["raw_ocr_score_pct"] < 100.0
        assert any(r["old_path"] == "src/Copilot0verlay.tsx" and r["new_path"] == "src/CopilotOverlay.tsx" for r in body["filename_repairs"])
        assert len(body["diff_files"]) >= 1
        assert "_internal_line_fixes_by_file" not in (body.get("pre_compile_report") or {})

        # 2. Query hierarchical line-correlation endpoint by file+line, bundle_line, part+part_line, and frame_id
        c1 = client.get("/api/analyzer/workspace/test_api_pid/line-correlation", params={"file_path": "src/App.tsx", "file_line": 3})
        assert c1.status_code == 200
        corr1 = c1.json()["correlation"]
        assert corr1["file_path"] == "src/App.tsx"
        assert corr1["file_line"] == 3
        assert corr1["frame_id"] == "frame_api_01"
        assert corr1["fix_count"] >= 1
        assert len(corr1["fixes_applied"]) >= 1
        assert len(corr1["fix_rules"]) >= 1

        c2 = client.get("/api/analyzer/workspace/test_api_pid/line-correlation", params={"bundle_line": corr1["bundle_line"]})
        assert c2.status_code == 200
        assert c2.json()["correlation"]["file_line"] == 3

        c3 = client.get("/api/analyzer/workspace/test_api_pid/line-correlation", params={"part_number": 1, "part_line": corr1["part_line"]})
        assert c3.status_code == 200
        assert c3.json()["correlation"]["file_path"] == "src/App.tsx"

        c4 = client.get("/api/analyzer/workspace/test_api_pid/line-correlation", params={"frame_id": "frame_api_01"})
        assert c4.status_code == 200
        assert "src/App.tsx" in c4.json()["frame_correlation"]["file_paths"]

        # 3. Verify both /api/dag/connectors/toggle and /api/dag/edges/toggle work for Phase 2 -> Phase 3 bridge
        t1 = client.post("/api/dag/edges/toggle", json={"from_node": "document_assemble", "to_node": "markdown_tag_parser", "enabled": False})
        assert t1.status_code == 200
        t2 = client.post("/api/dag/connectors/toggle", json={"from_node": "document_assemble", "to_node": "markdown_tag_parser", "enabled": True})
        assert t2.status_code == 200
    finally:
        state.document_lines.clear()
        state.document_lines.update(orig_doc_lines)
        state.captured_frames.clear()
        state.captured_frames.update(orig_frames)
        state.analyzer_workspaces.pop("test_api_pid", None)
        sb = SERVER_DIR / "storage" / "sandbox" / "test_api_pid"
        if sb.exists():
            shutil.rmtree(sb, ignore_errors=True)
