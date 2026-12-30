"""
End-to-End Platform Master Registry Test Suite
(`server/tests/test_platform_master_registry.py`)

Verifies the complete lifecycle of the permanent cumulative Platform Master Store:
  1. Seeding and alias-aware resolution of all 7 platform projects
     (including `Mock Insurance Provider Adapter` -> `mock-ipa`).
  2. Scan #1 `_map.md` ingestion: all files classified as `new` (`auto_skipped = False`).
  3. Promotion of 100%-confirmed files into `platform_master_files` and `master_repo/` on disk.
  4. Scan #2 `_map.md` ingestion where 1 file has changed `lines`/`bytes` and the rest match:
       - Unchanged files marked `unchanged_master_match` with `skipped = True` & `auto_skipped_master = True`.
       - Modified file marked `modified` with `skipped = False`.
       - Diff API reports exact `lines_delta` and `bytes_delta`.
  5. G5 VFS hydration (`MarkdownTagParserNode` + `AstCompilerValidatorNode` + `SandboxIdeNode`):
       - Auto-skipped files loaded directly from `master_disk_path` into `vfs_files` alongside
         the newly captured modified file with `hydrated_from_master = True`.
       - Cross-file TypeScript compilation resolves imports between newly captured and
         master-hydrated files with zero missing-module errors.
       - Sandbox materializes the complete cumulative workspace on disk.
"""

import copy
import hashlib
import sys
from pathlib import Path

import pytest

SERVER_DIR = Path(__file__).resolve().parent.parent
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

import db  # noqa: E402
from dag_nodes.ast_compiler_validator_node import AstCompilerValidatorNode  # noqa: E402
from dag_nodes.base import DagBlackboard  # noqa: E402
from dag_nodes.markdown_tag_parser_node import MarkdownTagParserNode  # noqa: E402
from dag_nodes.sandbox_ide_node import SandboxIdeNode  # noqa: E402
from services import master_registry_service as mrs  # noqa: E402
from services import state  # noqa: E402


@pytest.fixture
def isolated_platform_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    test_db_path = tmp_path / "rehydrate_platform_registry_e2e.db"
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


def _build_file_markdown_block(
    *,
    file_num: int,
    rel_path: str,
    ext: str,
    lang: str,
    content: str,
    start_line: int,
) -> tuple[list[str], dict]:
    body_lines = content.split("\n")
    n_lines = len(body_lines)
    n_bytes = len(content.encode("utf-8"))
    n_chars = len(content)
    # start_line = CODESCAN_FILE_START tag line; +1 fence open; +n_lines body; +1 fence close; +1 END tag
    end_line = start_line + 1 + n_lines + 2
    block_lines = [
        f"### {file_num}. `{rel_path}`",
        (
            f'<!-- CODESCAN_FILE_START path="{rel_path}" type="{ext}" '
            f'size="{n_bytes}" lines="{n_lines}" chars="{n_chars}" '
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
        "lines": n_lines,
        "size": n_bytes,
        "bytes": n_bytes,
        "chars": n_chars,
    }
    return block_lines, index_entry


def test_seed_and_resolution_of_all_seven_platform_projects(isolated_platform_env: Path):
    seeded = db.get_platform_projects_dashboard()
    assert len(seeded) == 8
    seeded_ids = [p["platform_project_id"] for p in seeded]
    assert seeded_ids[0] == "dixui"
    assert set(seeded_ids) == {
        "dixui",
        "insurance-provider-adapter",
        "common-ui",
        "astro-ui",
        "insurance-app",
        "life-product-config",
        "mock-ipa",
        "entity-upgrader",
    }

    # Verify alias resolution across all 8 canonical platform projects (including DIXUI root
    # separated from InsuranceApp, and spaced "Mock Insurance Provider Adapter" -> `mock-ipa`).
    cases = [
        ("DIXUI/src/components/Quote.tsx", "DIXUI_impact", "dixui", "src/components/Quote.tsx"),
        ("dix-ui/src/index.tsx", "", "dixui", "src/index.tsx"),
        ("InsuranceProviderAdapter/src/adapter.ts", "", "insurance-provider-adapter", "src/adapter.ts"),
        ("ipa/src/client.ts", "", "insurance-provider-adapter", "src/client.ts"),
        ("CommonUI/src/Button.tsx", "", "common-ui", "src/Button.tsx"),
        ("AstroUI/src/pages/home.astro", "", "astro-ui", "src/pages/home.astro"),
        ("InsuranceApp/src/App.tsx", "", "insurance-app", "src/App.tsx"),
        ("LifeProductConfig/rules/term.json", "", "life-product-config", "rules/term.json"),
        ("generator/src/build.ts", "", "life-product-config", "src/build.ts"),
        ("Mock Insurance Provider Adapter/src/mockServer.ts", "", "mock-ipa", "src/mockServer.ts"),
        ("src/mockServer.ts", "Mock Insurance Provider Adapter", "mock-ipa", "src/mockServer.ts"),
        ("MockInsuranceProviderAdapter/src/routes/quote.ts", "MockInsuranceProviderAdapter_develop", "mock-ipa", "src/routes/quote.ts"),
        ("mock-ipa/src/index.ts", "", "mock-ipa", "src/index.ts"),
        ("EntityUpgrader/src/upgrader.ts", "", "entity-upgrader", "src/upgrader.ts"),
    ]
    for raw_path, bundle_name, expected_pid, expected_norm in cases:
        resolved = db.resolve_platform_project_for_path(raw_path, bundle_name=bundle_name)
        assert resolved is not None, f"Failed to resolve ({raw_path!r}, bundle={bundle_name!r})"
        assert resolved["platform_project_id"] == expected_pid
        assert resolved["normalized_path"] == expected_norm


@pytest.mark.asyncio
async def test_two_scan_platform_master_lifecycle_diff_promotion_and_g5_hydration(
    isolated_platform_env: Path,
):
    # =========================================================================
    # SCAN #1: First encounter of 3 files in Mock Insurance Provider Adapter
    # =========================================================================
    types_src = (
        "export interface MockQuote {\n"
        "  quoteId: string;\n"
        "  premiumCents: number;\n"
        "}"
    )
    helpers_src = (
        "export function formatCents(cents: number): string {\n"
        "  return `$${(cents / 100).toFixed(2)}`;\n"
        "}"
    )
    handler_v1_src = (
        "import { MockQuote } from './types';\n"
        "import { formatCents } from './helpers';\n"
        "\n"
        "export function renderQuote(q: MockQuote): string {\n"
        "  return `${q.quoteId}: ${formatCents(q.premiumCents)}`;\n"
        "}"
    )

    scan1_lines: dict[int, str] = {}
    cursor = 1
    blk1_types, idx1_types = _build_file_markdown_block(
        file_num=1,
        rel_path="MockInsuranceProviderAdapter/src/types.ts",
        ext=".ts",
        lang="ts",
        content=types_src,
        start_line=cursor + 1,
    )
    for off, txt in enumerate(blk1_types):
        scan1_lines[cursor + off] = txt
    cursor += len(blk1_types) + 2

    blk1_helpers, idx1_helpers = _build_file_markdown_block(
        file_num=2,
        rel_path="MockInsuranceProviderAdapter/src/helpers.ts",
        ext=".ts",
        lang="ts",
        content=helpers_src,
        start_line=cursor + 1,
    )
    for off, txt in enumerate(blk1_helpers):
        scan1_lines[cursor + off] = txt
    cursor += len(blk1_helpers) + 2

    blk1_handler, idx1_handler = _build_file_markdown_block(
        file_num=3,
        rel_path="MockInsuranceProviderAdapter/src/handler.ts",
        ext=".ts",
        lang="ts",
        content=handler_v1_src,
        start_line=cursor + 1,
    )
    for off, txt in enumerate(blk1_handler):
        scan1_lines[cursor + off] = txt
    scan1_max_line = cursor + len(blk1_handler)

    proj1 = db.create_project(
        "MockInsuranceProviderAdapter_develop_part1.md",
        description="Scan 1 Part 1",
        target_total_lines=scan1_max_line,
        bundle_id="bundle_mock_ipa_scan1",
        bundle_name="MockInsuranceProviderAdapter_develop",
        part_number=1,
        total_parts=1,
        part_file_name="MockInsuranceProviderAdapter_develop_part1.md",
    )
    pid1 = proj1["id"]
    state.CURRENT_PROJECT_ID = pid1

    # 1. Scan #1 `_map.md` ingestion -> ALL 3 files MUST be `new` (`auto_skipped = False`)
    ingest1 = mrs.ingest_map_scan_and_classify(
        bundle_id="bundle_mock_ipa_scan1",
        bundle_name="MockInsuranceProviderAdapter_develop",
        map_file_name="MockInsuranceProviderAdapter_develop_map.md",
        hydrated_parts=[
            {
                "part_number": 1,
                "project_id": pid1,
                "file_name": "MockInsuranceProviderAdapter_develop_part1.md",
                "files_in_part": 3,
                "declared_lines": scan1_max_line,
                "part_size_bytes": 600,
                "declared_chars": 600,
                "codescan_index": [idx1_types, idx1_helpers, idx1_handler],
            }
        ],
    )
    scan1_id = ingest1["scan_id"]
    assert scan1_id
    assert ingest1["master_diff_summary"]["new"] == 3
    assert ingest1["master_diff_summary"]["unchanged_skipped"] == 0
    assert ingest1["master_diff_summary"]["modified"] == 0

    proj1_after_g1 = db.get_project(pid1)
    assert len(proj1_after_g1["codescan_index"]) == 3
    for entry in proj1_after_g1["codescan_index"]:
        assert entry["change_status"] == "new"
        assert entry["auto_skipped"] is False
        assert entry["auto_skipped_master"] is False
        assert entry["skipped"] is False

    # 2. Populate Scan #1 OCR lines and run G5 (`MarkdownTagParserNode` -> `AstCompilerValidatorNode`)
    #    to verify and promote all 3 files to `platform_master_files` & `master_repo/mock-ipa/` on disk!
    db.save_document_lines(
        pid1,
        {ln: {"text": txt, "confidence": 1.0, "frame_id": "s1_f1", "verified": True} for ln, txt in scan1_lines.items()},
    )
    for ln, txt in scan1_lines.items():
        state.document_lines[ln] = state.MasterLine(txt, line_number=ln, frame_id="s1_f1", status="verified")

    bb1 = DagBlackboard(project_id=pid1, config={"self_heal_corrupted_tags": False, "enable_pre_compile_autofix": False})
    n10_s1 = await MarkdownTagParserNode().execute_core(bb1)
    assert n10_s1.status == "success"

    bb1.config = {"auto_heal_syntax_errors": False, "check_cross_file_imports": True}
    n11_s1 = await AstCompilerValidatorNode().execute_core(bb1)
    assert n11_s1.status == "success"
    assert bb1.metadata["compilation_summary"]["syntax_errors_count"] == 0
    assert bb1.metadata["compilation_summary"]["missing_local_module_errors_count"] == 0
    assert bb1.metadata["master_promotion"]["promoted_count"] == 3

    # Verify all 3 files exist in `platform_master_files` AND on disk under `<tmp>/master_repo/mock-ipa/...`
    for rel_norm, expected_src in (
        ("src/types.ts", types_src),
        ("src/helpers.ts", helpers_src),
        ("src/handler.ts", handler_v1_src),
    ):
        row = db.get_master_file("mock-ipa", rel_norm)
        assert row is not None
        assert row["is_100pct_confirmed"] == 1
        assert row["verified_100pct"] == 1
        assert row["content_sha256"] == hashlib.sha256(expected_src.encode("utf-8")).hexdigest()
        assert row["verified_lines"] == len(expected_src.split("\n"))
        assert row["verified_bytes"] == len(expected_src.encode("utf-8"))
        assert row["verified_chars"] == len(expected_src)
        assert row["last_verified_scan_id"] == scan1_id
        disk_file = Path(row["master_disk_path"])
        assert disk_file.is_file()
        assert disk_file == (isolated_platform_env / "master_repo" / "mock-ipa" / rel_norm).resolve()
        assert disk_file.read_text(encoding="utf-8") == expected_src

    # =========================================================================
    # SCAN #2: `types.ts` & `helpers.ts` unchanged; `handler.ts` modified!
    # =========================================================================
    handler_v2_src = (
        "import { MockQuote } from './types';\n"
        "import { formatCents } from './helpers';\n"
        "\n"
        "export function renderQuote(q: MockQuote, currency = 'USD'): string {\n"
        "  const formatted = formatCents(q.premiumCents);\n"
        "  return `[${currency}] ${q.quoteId}: ${formatted}`;\n"
        "}"
    )

    # In Scan #2, only the modified file (`handler.ts`) is captured into `document_lines`
    # (`types.ts` and `helpers.ts` are auto-skipped and NEVER captured into `document_lines`!).
    scan2_lines: dict[int, str] = {}
    handler2_start_cursor = 30
    blk2_handler, idx2_handler = _build_file_markdown_block(
        file_num=3,
        rel_path="MockInsuranceProviderAdapter/src/handler.ts",
        ext=".ts",
        lang="ts",
        content=handler_v2_src,
        start_line=handler2_start_cursor + 1,
    )
    for off, txt in enumerate(blk2_handler):
        scan2_lines[handler2_start_cursor + off] = txt
    scan2_max_line = handler2_start_cursor + len(blk2_handler)

    proj2 = db.create_project(
        "MockInsuranceProviderAdapter_develop_part1.md",
        description="Scan 2 Part 1",
        target_total_lines=scan2_max_line,
        bundle_id="bundle_mock_ipa_scan2",
        bundle_name="MockInsuranceProviderAdapter_develop",
        part_number=1,
        total_parts=1,
        part_file_name="MockInsuranceProviderAdapter_develop_part1.md",
    )
    pid2 = proj2["id"]
    state.CURRENT_PROJECT_ID = pid2
    state.document_lines.clear()

    ingest2 = mrs.ingest_map_scan_and_classify(
        bundle_id="bundle_mock_ipa_scan2",
        bundle_name="MockInsuranceProviderAdapter_develop",
        map_file_name="MockInsuranceProviderAdapter_develop_map.md",
        hydrated_parts=[
            {
                "part_number": 1,
                "project_id": pid2,
                "file_name": "MockInsuranceProviderAdapter_develop_part1.md",
                "files_in_part": 3,
                "declared_lines": scan2_max_line,
                "part_size_bytes": 750,
                "declared_chars": 750,
                "codescan_index": [dict(idx1_types), dict(idx1_helpers), idx2_handler],
            }
        ],
    )
    scan2_id = ingest2["scan_id"]
    assert scan2_id
    assert ingest2["master_diff_summary"]["unchanged_skipped"] == 2
    assert ingest2["master_diff_summary"]["modified"] == 1
    assert ingest2["master_diff_summary"]["new"] == 0

    proj2_idx = {e["short_name"]: e for e in db.get_project(pid2)["codescan_index"]}
    for unchanged_name in ("types.ts", "helpers.ts"):
        e = proj2_idx[unchanged_name]
        assert e["change_status"] == "unchanged_master_match"
        assert e["skipped"] is True
        assert e["auto_skipped"] is True
        assert e["auto_skipped_master"] is True
        assert e["master_file_id"]

    mod_e = proj2_idx["handler.ts"]
    assert mod_e["change_status"] == "modified"
    assert mod_e["skipped"] is False
    assert mod_e["auto_skipped"] is False
    assert mod_e["auto_skipped_master"] is False

    # Verify scan diff reports exact `lines_delta` and `bytes_delta` for the modified file
    scan2_diff = db.get_platform_scan_diff(scan2_id)
    assert scan2_diff is not None
    assert len(scan2_diff["modified_files"]) == 1
    mod_diff = scan2_diff["modified_files"][0]
    assert mod_diff["normalized_path"] == "src/handler.ts"
    assert mod_diff["lines_delta"] == len(handler_v2_src.split("\n")) - len(handler_v1_src.split("\n"))
    assert mod_diff["bytes_delta"] == len(handler_v2_src.encode("utf-8")) - len(handler_v1_src.encode("utf-8"))

    # =========================================================================
    # G5 VFS HYDRATION + CROSS-FILE AST COMPILE + CUMULATIVE SANDBOX WRITE
    # =========================================================================
    db.save_document_lines(
        pid2,
        {ln: {"text": txt, "confidence": 1.0, "frame_id": "s2_f1", "verified": True} for ln, txt in scan2_lines.items()},
    )
    for ln, txt in scan2_lines.items():
        state.document_lines[ln] = state.MasterLine(txt, line_number=ln, frame_id="s2_f1", status="verified")

    bb2 = DagBlackboard(project_id=pid2, config={"self_heal_corrupted_tags": False, "enable_pre_compile_autofix": False})
    n10_s2 = await MarkdownTagParserNode().execute_core(bb2)
    assert n10_s2.status == "success"

    vfs2 = {f["normalized_path"]: f for f in bb2.metadata["vfs_files"]}
    assert set(vfs2.keys()) == {
        "MockInsuranceProviderAdapter/src/types.ts",
        "MockInsuranceProviderAdapter/src/helpers.ts",
        "MockInsuranceProviderAdapter/src/handler.ts",
    }

    # Auto-skipped files hydrated directly from `master_disk_path` with `hydrated_from_master = True`
    for norm_k, expected_src in (
        ("MockInsuranceProviderAdapter/src/types.ts", types_src),
        ("MockInsuranceProviderAdapter/src/helpers.ts", helpers_src),
    ):
        hf = vfs2[norm_k]
        assert hf["hydrated_from_master"] is True
        assert hf["all_metrics_match"] is True
        assert hf["markers_paired"] is True
        assert hf["tag_status"] == "master_reused"
        assert hf["content"] == expected_src
        assert Path(hf["master_disk_path"]).is_file()

    # Newly captured modified file is NOT master-hydrated
    cap_handler = vfs2["MockInsuranceProviderAdapter/src/handler.ts"]
    assert not cap_handler.get("hydrated_from_master")
    assert cap_handler["content"] == handler_v2_src

    # Combined VFS compiles cleanly with zero missing-module errors & promotes updated `handler.ts`!
    bb2.config = {"auto_heal_syntax_errors": False, "check_cross_file_imports": True}
    n11_s2 = await AstCompilerValidatorNode().execute_core(bb2)
    assert n11_s2.status == "success"
    assert bb2.metadata["compilation_summary"]["syntax_errors_count"] == 0
    assert bb2.metadata["compilation_summary"]["missing_local_module_errors_count"] == 0
    assert bb2.metadata["compilation_summary"]["master_hydrated_files_count"] == 2
    assert bb2.metadata["master_promotion"]["promoted_count"] == 1

    # Master store & `master_repo/` now hold v2 of `handler.ts`
    updated_master_handler = db.get_master_file("mock-ipa", "src/handler.ts")
    assert updated_master_handler is not None
    assert updated_master_handler["content"] == handler_v2_src
    assert updated_master_handler["last_verified_scan_id"] == scan2_id
    assert Path(updated_master_handler["master_disk_path"]).read_text(encoding="utf-8") == handler_v2_src

    # Sandbox materializes ALL 3 cumulative files (1 newly captured + 2 master-hydrated) to disk!
    n12_s2 = await SandboxIdeNode().execute_core(bb2)
    assert n12_s2.status == "success"
    sbx_dir = Path(n12_s2.data["sandbox_dir"])
    assert (sbx_dir / "MockInsuranceProviderAdapter" / "src" / "types.ts").read_text(encoding="utf-8") == types_src
    assert (sbx_dir / "MockInsuranceProviderAdapter" / "src" / "helpers.ts").read_text(encoding="utf-8") == helpers_src
    assert (sbx_dir / "MockInsuranceProviderAdapter" / "src" / "handler.ts").read_text(encoding="utf-8") == handler_v2_src
