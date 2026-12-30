import copy
import hashlib
import sys
from pathlib import Path

import pytest

SERVER_DIR = Path(__file__).resolve().parent
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

import db  # noqa: E402
from dag_nodes.ast_compiler_validator_node import AstCompilerValidatorNode  # noqa: E402
from dag_nodes.base import DagBlackboard  # noqa: E402
from dag_nodes.document_assemble_node import DocumentAssembleNode  # noqa: E402
from dag_nodes.markdown_tag_parser_node import MarkdownTagParserNode  # noqa: E402
from dag_nodes.sandbox_ide_node import SandboxIdeNode  # noqa: E402
from services import master_registry_service as mrs  # noqa: E402
from services import state  # noqa: E402


@pytest.fixture
def isolated_sync_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    test_db_path = tmp_path / "rehydrate_g4_g5_sync_test.db"
    monkeypatch.setattr(db, "DB_PATH", test_db_path)
    monkeypatch.setattr(state, "FRAMES_DIR", tmp_path / "frames")
    (tmp_path / "frames").mkdir(parents=True, exist_ok=True)
    db.close_thread_connection()
    db.init_db()

    orig_mp = copy.deepcopy(state.multipart_bundle_state)
    orig_tel = copy.deepcopy(state.latest_telemetry)
    orig_dag = copy.deepcopy(state.dag_state)
    orig_orch = copy.deepcopy(state.orchestration_state)
    orig_doc = dict(state.document_lines)
    orig_frames = dict(state.captured_frames)
    orig_ws = dict(getattr(state, "analyzer_workspaces", {}) or {})
    orig_cur = state.get_current_project_id()

    state.document_lines.clear()
    state.captured_frames.clear()
    state.analyzer_workspaces = {}
    state.multipart_bundle_state.clear()

    yield tmp_path

    state.multipart_bundle_state.clear()
    state.multipart_bundle_state.update(orig_mp)
    state.latest_telemetry.clear()
    state.latest_telemetry.update(orig_tel)
    state.dag_state.clear()
    state.dag_state.update(orig_dag)
    state.orchestration_state.clear()
    state.orchestration_state.update(orig_orch)
    state.document_lines.clear()
    state.document_lines.update(orig_doc)
    state.captured_frames.clear()
    state.captured_frames.update(orig_frames)
    state.analyzer_workspaces = orig_ws
    if orig_cur:
        state.CURRENT_PROJECT_ID = orig_cur
    db.close_thread_connection()


def _build_codescan_block(
    *,
    file_num: int,
    rel_path: str,
    ext: str,
    lang: str,
    content: str,
    start_line: int,
    override_size: int | None = None,
) -> tuple[list[str], dict]:
    """Builds exact header + CODESCAN_FILE_START + fence + body + fence + CODESCAN_FILE_END lines."""
    body_lines = content.split("\n")
    actual_lines = len(body_lines)
    actual_size = len(content.encode("utf-8"))
    actual_chars = len(content)
    decl_size = actual_size if override_size is None else override_size
    # start_line = tag line; +1 fence_open; +actual_lines body; +1 fence_close; +1 end_tag
    end_line = start_line + 1 + actual_lines + 2
    lines = [
        f"### {file_num}. `{rel_path}`",
        (
            f'<!-- CODESCAN_FILE_START path="{rel_path}" type="{ext}" '
            f'size="{decl_size}" lines="{actual_lines}" chars="{actual_chars}" '
            f'startLine="{start_line}" endLine="{end_line}" -->'
        ),
        f"```{lang}",
        *body_lines,
        "```",
        "<!-- CODESCAN_FILE_END -->",
    ]
    index_entry = {
        "file_number": file_num,
        "path": rel_path,
        "normalized_path": rel_path,
        "short_name": Path(rel_path).name,
        "type": ext,
        "start_line": start_line,
        "end_line": end_line,
        "lines": actual_lines,
        "size": decl_size,
        "bytes": decl_size,
        "chars": actual_chars,
    }
    return lines, index_entry


def _flatten_vfs_tree(nodes: list[dict]) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for n in nodes or []:
        if n.get("type") == "directory":
            out.update(_flatten_vfs_tree(n.get("children") or []))
        elif n.get("type") == "file":
            out[str(n.get("path") or "")] = n
    return out


@pytest.mark.asyncio
async def test_g5_master_hydration_cross_file_ts_compile_promotion_and_sandbox(isolated_sync_env: Path):
    # 1. Seed a 100%-confirmed master file (`src/types.ts`) in `master_repo/insurance-app/src/types.ts`
    types_content = (
        "export interface QuotePayload {\n"
        "  id: string;\n"
        "  amount: number;\n"
        "}"
    )
    types_lines = len(types_content.split("\n"))
    types_bytes = len(types_content.encode("utf-8"))
    types_chars = len(types_content)

    m_types = db.upsert_confirmed_master_file(
        "insurance-app",
        "src/types.ts",
        types_content,
        full_path="InsuranceApp/src/types.ts",
        declared_lines=types_lines,
        declared_bytes=types_bytes,
        declared_chars=types_chars,
        verified_100pct=True,
        source_bundle_id="bundle_prev_scan",
        source_project_id="proj_prev_1",
        last_verified_scan_id="scan_prev_001",
    )
    master_types_path = Path(m_types["master_disk_path"])
    assert master_types_path.is_file()
    assert "master_repo" in master_types_path.parts
    assert master_types_path.read_text(encoding="utf-8") == types_content

    # 2. Prepare 4 newly captured files in Part 1 (`types.ts` will be auto-skipped & NOT in document_lines!):
    #    - consumer.ts: imports QuotePayload from ./types, exact metrics, 0 AST errors -> PROMOTE!
    #    - broken_ast.ts: exact metrics, TS syntax error -> MUST NOT PROMOTE!
    #    - size_mismatch.ts: valid TS AST, wrong declared size -> MUST NOT PROMOTE!
    #    - styles.css: valid CSS, exact metrics -> PROMOTE!
    consumer_content = (
        "import { QuotePayload } from './types';\n"
        "\n"
        "export function formatQuote(q: QuotePayload): string {\n"
        "  return `${q.id}:${q.amount}`;\n"
        "}"
    )
    broken_ast_content = (
        "export const broken = ;\n"
        "export const after = 2;"
    )
    size_mismatch_content = (
        "export const validSyntax = 42;\n"
        "export const label = 'ok';"
    )
    styles_content = (
        ".quote-card {\n"
        "  display: flex;\n"
        "  color: #112233;\n"
        "}"
    )

    # Assemble OCR'd document_lines starting after skipped file #1 (lines 1..10 belong to skipped types.ts)
    doc_line_map: dict[int, str] = {}
    cursor = 15

    consumer_blk, idx_consumer = _build_codescan_block(
        file_num=2,
        rel_path="InsuranceApp/src/consumer.ts",
        ext=".ts",
        lang="ts",
        content=consumer_content,
        start_line=cursor + 1,
    )
    for offset, txt in enumerate(consumer_blk):
        doc_line_map[cursor + offset] = txt
    cursor += len(consumer_blk) + 2

    broken_blk, idx_broken = _build_codescan_block(
        file_num=3,
        rel_path="InsuranceApp/src/broken_ast.ts",
        ext=".ts",
        lang="ts",
        content=broken_ast_content,
        start_line=cursor + 1,
    )
    for offset, txt in enumerate(broken_blk):
        doc_line_map[cursor + offset] = txt
    cursor += len(broken_blk) + 2

    mismatch_blk, idx_mismatch = _build_codescan_block(
        file_num=4,
        rel_path="InsuranceApp/src/size_mismatch.ts",
        ext=".ts",
        lang="ts",
        content=size_mismatch_content,
        start_line=cursor + 1,
        override_size=999,
    )
    for offset, txt in enumerate(mismatch_blk):
        doc_line_map[cursor + offset] = txt
    cursor += len(mismatch_blk) + 2

    css_blk, idx_css = _build_codescan_block(
        file_num=5,
        rel_path="InsuranceApp/src/styles.css",
        ext=".css",
        lang="css",
        content=styles_content,
        start_line=cursor + 1,
    )
    for offset, txt in enumerate(css_blk):
        doc_line_map[cursor + offset] = txt
    max_md_line = cursor + len(css_blk)

    idx_types = {
        "file_number": 1,
        "path": "InsuranceApp/src/types.ts",
        "normalized_path": "InsuranceApp/src/types.ts",
        "short_name": "types.ts",
        "type": ".ts",
        "start_line": 2,
        "end_line": 9,
        "lines": types_lines,
        "size": types_bytes,
        "bytes": types_bytes,
        "chars": types_chars,
    }

    # 3. Create project in SQLite & run G1 master diff ingestion (`ingest_map_scan_and_classify`)
    proj = db.create_project(
        "InsuranceApp_impact_part1.md",
        description="InsuranceApp Part 1",
        target_total_lines=max_md_line,
        bundle_id="bundle_insuranceapp_sync_test",
        bundle_name="InsuranceApp_impact",
        part_number=1,
        total_parts=1,
        part_file_name="InsuranceApp_impact_part1.md",
    )
    pid = proj["id"]
    state.CURRENT_PROJECT_ID = pid

    g1_res = mrs.ingest_map_scan_and_classify(
        bundle_id="bundle_insuranceapp_sync_test",
        bundle_name="InsuranceApp_impact",
        map_file_name="InsuranceApp_impact_map.md",
        hydrated_parts=[
            {
                "part_number": 1,
                "project_id": pid,
                "file_name": "InsuranceApp_impact_part1.md",
                "files_in_part": 5,
                "declared_lines": max_md_line,
                "part_size_bytes": 1500,
                "declared_chars": 1500,
                "codescan_index": [idx_types, idx_consumer, idx_broken, idx_mismatch, idx_css],
            }
        ],
    )
    scan_id = g1_res["scan_id"]
    assert scan_id
    assert g1_res["master_diff_summary"]["unchanged_skipped"] == 1
    assert g1_res["master_diff_summary"]["new"] == 4

    # Persist ONLY the 4 newly captured files' lines in SQLite + state.document_lines (`types.ts` is ABSENT!)
    db.save_document_lines(
        pid,
        {ln: {"text": txt, "confidence": 1.0, "frame_id": "f1", "verified": True} for ln, txt in doc_line_map.items()},
    )
    for ln, txt in doc_line_map.items():
        state.document_lines[ln] = state.MasterLine(txt, line_number=ln, frame_id="f1", status="verified")

    # 4. Run G5 Node 10 (`MarkdownTagParserNode`) -> read-through hydration must inject `types.ts` from disk
    bb = DagBlackboard(project_id=pid, config={"self_heal_corrupted_tags": False, "enable_pre_compile_autofix": False})
    n10 = MarkdownTagParserNode()
    n10_res = await n10.execute_core(bb)
    assert n10_res.status == "success"

    vfs_files = bb.metadata["vfs_files"]
    by_norm = {f["normalized_path"]: f for f in vfs_files}
    assert "InsuranceApp/src/types.ts" in by_norm
    assert "InsuranceApp/src/consumer.ts" in by_norm
    assert "InsuranceApp/src/broken_ast.ts" in by_norm
    assert "InsuranceApp/src/size_mismatch.ts" in by_norm
    assert "InsuranceApp/src/styles.css" in by_norm

    hydrated_types = by_norm["InsuranceApp/src/types.ts"]
    assert hydrated_types["hydrated_from_master"] is True
    assert hydrated_types["all_metrics_match"] is True
    assert hydrated_types["markers_paired"] is True
    assert hydrated_types["tag_status"] == "master_reused"
    assert hydrated_types["master_file_id"] == m_types["master_file_id"]
    assert hydrated_types["content"] == types_content
    assert bb.metadata["master_hydration_summary"]["hydrated_count"] == 1

    # 5. Run G5 Node 11 (`AstCompilerValidatorNode`) -> compiles combined VFS & promotes verified 0-error files
    bb.config = {
        "auto_heal_syntax_errors": False,
        "validate_css_and_json": True,
        "check_cross_file_imports": True,
    }
    n11 = AstCompilerValidatorNode()
    n11_res = await n11.execute_core(bb)
    assert n11_res.status == "success"

    comp = bb.metadata["compilation_summary"]
    # Cross-file import `import { QuotePayload } from './types'` MUST resolve with ZERO missing-module errors!
    assert comp["missing_local_module_errors_count"] == 0
    assert comp["master_hydrated_files_count"] == 1
    consumer_sem_ts2307 = [
        d for d in (comp.get("semantic_diagnostics") or [])
        if str(d.get("code") or "") == "TS2307" and "consumer.ts" in str(d.get("normalized_path") or "")
    ]
    assert consumer_sem_ts2307 == [], f"Unexpected missing-module error on consumer.ts: {consumer_sem_ts2307}"

    # Verify promotion results: ONLY `consumer.ts` and `styles.css` promoted!
    promo = bb.metadata["master_promotion"]
    assert promo["promoted_count"] == 2
    assert promo["skipped_ast_errors_count"] == 1  # broken_ast.ts
    assert promo["skipped_unverified_attrs_count"] == 1  # size_mismatch.ts

    # Verify `consumer.ts` persisted in `platform_master_files` and written to `master_repo/insurance-app/src/consumer.ts`
    m_consumer = db.get_master_file("insurance-app", "src/consumer.ts")
    assert m_consumer is not None
    assert m_consumer["is_100pct_confirmed"] == 1
    assert m_consumer["verified_100pct"] == 1
    assert m_consumer["content_sha256"] == hashlib.sha256(consumer_content.encode("utf-8")).hexdigest()
    assert m_consumer["verified_lines"] == len(consumer_content.split("\n"))
    assert m_consumer["verified_bytes"] == len(consumer_content.encode("utf-8"))
    assert m_consumer["verified_chars"] == len(consumer_content)
    assert m_consumer["confirmed_at"]
    assert m_consumer["last_verified_scan_id"] == scan_id
    consumer_disk = Path(m_consumer["master_disk_path"])
    assert consumer_disk.is_file()
    assert consumer_disk == (isolated_sync_env / "master_repo" / "insurance-app" / "src" / "consumer.ts").resolve()
    assert consumer_disk.read_text(encoding="utf-8") == consumer_content

    # Verify `styles.css` promoted too
    m_css = db.get_master_file("insurance-app", "src/styles.css")
    assert m_css is not None
    assert m_css["is_100pct_confirmed"] == 1
    assert Path(m_css["master_disk_path"]).is_file()

    # Verify `broken_ast.ts` and `size_mismatch.ts` were NOT promoted
    assert db.get_master_file("insurance-app", "src/broken_ast.ts") is None
    assert db.get_master_file("insurance-app", "src/size_mismatch.ts") is None

    # 6. Run G5 Node 12 (`SandboxIdeNode`) -> writes complete cumulative workspace (captured + master-hydrated) to disk!
    n12 = SandboxIdeNode()
    n12_res = await n12.execute_core(bb)
    assert n12_res.status == "success"

    sandbox_dir = Path(n12_res.data["sandbox_dir"])
    assert (sandbox_dir / "InsuranceApp" / "src" / "types.ts").read_text(encoding="utf-8") == types_content
    assert (sandbox_dir / "InsuranceApp" / "src" / "consumer.ts").read_text(encoding="utf-8") == consumer_content
    assert (sandbox_dir / "InsuranceApp" / "src" / "styles.css").read_text(encoding="utf-8") == styles_content

    flat_tree = _flatten_vfs_tree(n12_res.data["vfs_tree"])
    assert flat_tree["InsuranceApp/src/types.ts"]["hydrated_from_master"] is True
    assert flat_tree["InsuranceApp/src/types.ts"]["tag_status"] == "master_reused"
    assert flat_tree["InsuranceApp/src/consumer.ts"]["promoted_to_master"] is True

    # 6b. Verify SandboxIdeNode also hydrates auto-skipped master files if invoked with captured-only VFS
    bb_direct = DagBlackboard(
        project_id=pid,
        metadata={
            "vfs_files": [f for f in vfs_files if not f.get("hydrated_from_master")],
            "compilation_summary": comp,
        },
    )
    n12_direct_res = await n12.execute_core(bb_direct)
    assert n12_direct_res.status == "success"
    assert n12_direct_res.data["master_hydration_summary"]["hydrated_count"] == 1
    assert (Path(n12_direct_res.data["sandbox_dir"]) / "InsuranceApp" / "src" / "types.ts").read_text(encoding="utf-8") == types_content

    # 7. Closed-loop Scan #2 proof: re-diffing the same `_map.md` now auto-skips `types.ts`, `consumer.ts`, AND `styles.css`!
    g1_res_2 = mrs.ingest_map_scan_and_classify(
        bundle_id="bundle_insuranceapp_sync_test_v2",
        bundle_name="InsuranceApp_impact",
        map_file_name="InsuranceApp_impact_map.md",
        hydrated_parts=[
            {
                "part_number": 1,
                "project_id": pid,
                "file_name": "InsuranceApp_impact_part1.md",
                "files_in_part": 5,
                "declared_lines": max_md_line,
                "part_size_bytes": 1500,
                "declared_chars": 1500,
                "codescan_index": [idx_types, idx_consumer, idx_broken, idx_mismatch, idx_css],
            }
        ],
    )
    assert g1_res_2["master_diff_summary"]["unchanged_skipped"] == 3
    assert g1_res_2["master_diff_summary"]["new"] == 2


@pytest.mark.asyncio
async def test_g4_document_assemble_promotes_verified_non_ast_and_defers_ts_to_g5(isolated_sync_env: Path):
    sql_content = "SELECT id, status\nFROM quotes\nWHERE active = 1;"
    ts_content = "export const version = '1.0.0';\nexport const ready = true;"

    doc_line_map: dict[int, str] = {}
    cursor = 1
    sql_blk, idx_sql = _build_codescan_block(
        file_num=1,
        rel_path="InsuranceApp/db/queries.sql",
        ext=".sql",
        lang="sql",
        content=sql_content,
        start_line=cursor + 1,
    )
    for off, txt in enumerate(sql_blk):
        doc_line_map[cursor + off] = txt
    cursor += len(sql_blk) + 2

    ts_blk, idx_ts = _build_codescan_block(
        file_num=2,
        rel_path="InsuranceApp/src/version.ts",
        ext=".ts",
        lang="ts",
        content=ts_content,
        start_line=cursor + 1,
    )
    for off, txt in enumerate(ts_blk):
        doc_line_map[cursor + off] = txt
    total_lines = cursor + len(ts_blk)

    proj = db.create_project(
        "InsuranceApp_impact_part1.md",
        description="G4 promotion test",
        target_total_lines=total_lines,
        bundle_id="bundle_g4_promo",
        bundle_name="InsuranceApp_impact",
        part_number=1,
        total_parts=1,
        part_file_name="InsuranceApp_impact_part1.md",
    )
    pid = proj["id"]
    state.CURRENT_PROJECT_ID = pid

    g1_res = mrs.ingest_map_scan_and_classify(
        bundle_id="bundle_g4_promo",
        bundle_name="InsuranceApp_impact",
        map_file_name="InsuranceApp_impact_map.md",
        hydrated_parts=[
            {
                "part_number": 1,
                "project_id": pid,
                "file_name": "InsuranceApp_impact_part1.md",
                "files_in_part": 2,
                "declared_lines": total_lines,
                "part_size_bytes": 400,
                "declared_chars": 400,
                "codescan_index": [idx_sql, idx_ts],
            }
        ],
    )
    scan_id = g1_res["scan_id"]

    db.save_document_lines(
        pid,
        {ln: {"text": txt, "confidence": 1.0, "frame_id": "f1", "verified": True} for ln, txt in doc_line_map.items()},
    )
    for ln, txt in doc_line_map.items():
        state.document_lines[ln] = state.MasterLine(txt, line_number=ln, frame_id="f1", status="verified")

    # 1. Run G4 `DocumentAssembleNode` at completion
    bb = DagBlackboard(
        project_id=pid,
        total_lines=total_lines,
        bottom_line=total_lines,
        config={"skip_attribute_reconciliation": True, "auto_save_markdown": False},
    )
    g4 = DocumentAssembleNode()
    g4_res = await g4.execute_core(bb)
    assert g4_res.status == "success"
    assert g4_res.is_complete is True

    g4_promo = g4_res.data["master_promotion"]
    assert g4_promo["promoted_count"] == 1
    assert g4_promo["deferred_for_ast_count"] == 1

    # Non-AST `.sql` file promoted immediately in G4 with `last_verified_scan_id`
    m_sql = db.get_master_file("insurance-app", "db/queries.sql")
    assert m_sql is not None
    assert m_sql["is_100pct_confirmed"] == 1
    assert m_sql["last_verified_scan_id"] == scan_id
    assert Path(m_sql["master_disk_path"]).read_text(encoding="utf-8") == sql_content

    # `.ts` file was properly deferred until G5 AST validation
    assert db.get_master_file("insurance-app", "src/version.ts") is None

    # 2. Run G5 Node 10 + Node 11 -> `.ts` file passes AST with 0 errors and promotes!
    bb_g5 = DagBlackboard(project_id=pid, config={"self_heal_corrupted_tags": False, "enable_pre_compile_autofix": False})
    await MarkdownTagParserNode().execute_core(bb_g5)
    bb_g5.config = {"auto_heal_syntax_errors": False, "check_cross_file_imports": True}
    await AstCompilerValidatorNode().execute_core(bb_g5)

    m_ts = db.get_master_file("insurance-app", "src/version.ts")
    assert m_ts is not None
    assert m_ts["is_100pct_confirmed"] == 1
    assert m_ts["last_verified_scan_id"] == scan_id
    assert Path(m_ts["master_disk_path"]).read_text(encoding="utf-8") == ts_content
