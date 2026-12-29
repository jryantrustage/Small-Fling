import { test, expect } from '@playwright/test';
import path from 'path';

const SCRATCH_DIR = 'C:\\Users\\aspfo\\.gemini\\antigravity\\brain\\e47cd460-1f11-41e2-bdb1-01fd35dee2e3\\scratch';

const TINY_PNG = Buffer.from(
  'iVBORw0KGgoAAAANSUhEUgAAAAgAAAAFCAIAAAD38zoCAAAAH0lEQVR42mP8z8BQz0AEYBxVMLqAiYGJgRFOIxAAADqIAQ3l+20NAAAAAElFTkSuQmCC',
  'base64'
);

const PROJECT_ID = 'proj_dixui_part1';
const BUNDLE_ID = 'bundle_dixui_monaco_e2e';

const TYPES_TS_PATH = 'DIXUI/src/components/atoms/ChasePaymentModal/types.ts';
const TOUR_TS_PATH = 'DIXUI/src/components/atoms/ChasePaymentModal/tourBridgeClient.ts';
const UTILS_TSX_PATH = 'DIXUI/src/components/atoms/ChasePaymentModal/utils.tsx';
const HOOK_TS_PATH = 'DIXUI/src/hooks/usePayment.ts';
const PIPELINE_YML_PATH = 'DIXUI/pipelines/buildAndRelease.yml';
const STAGE_YML_PATH = 'DIXUI/pipelines/stageBuild.yml';

const TYPES_TS_CONTENT = [
  'export interface ChaseTransactionErrorEvent {',
  '  field: string;',
  '  status_code: number;',
  '  status_message: string;',
  '}',
  '',
  'export interface ChasePaymentModalBodyProps {',
  '  brokenField: ;;',
  '  insuranceAppId: string;',
  '  amountCents: number;',
  '}',
].join('\n');

const TYPES_TS_RAW = TYPES_TS_CONTENT.replace('status_code: number;', 'status_code: numbr;');

const TOUR_TS_CONTENT = [
  'function normalizeText(value: string | null): string {',
  '  if (!value) return "";',
  '  return value.replace(/\\s+/g, " ").trim();',
  '}',
  '',
  'export function extractControlLabel(el: Element): string {',
  '  const labelled = el.getAttribute("aria-labelledby");',
  '  if (labelled && labelled.length > 0) {',
  '    const labelText = normalizeText(labelled);',
  '    if (labelText) return labelText;',
  '  }',
  '  const placeholder = normalizeText(el.getAttribute("placeholder"));',
  '  if (placeholder) return placeholder;',
  '  const nameAttr = normalizeText(el.getAttribute("name"));',
  '  if (nameAttr) return nameAttr;',
  '  return "";',
  '}',
].join('\n');

const TOUR_TS_RAW = TOUR_TS_CONTENT
  .replace('if (labelled && labelled.length > 0) {', 'if (labelled && labelled.length > 0) (')
  .replace('if (placeholder) return placeholder;', 'if (placeholder) retrn placeholder;');

const UTILS_TSX_CONTENT = [
  'import React from "react";',
  'export const formatCurrency = (cents: number): string => {',
  '  const dollars = (cents / 100).toFixed(2);',
  '  return `$${dollars}`;',
  '};',
  'export const Badge: React.FC<{ label: string }> = ({ label }) => {',
  '  return <span>{label}</span>;',
  '};',
].join('\n');

const HOOK_TS_CONTENT = [
  'export function usePaymentStatus(code: number): string {',
  '  if (code === 200) return "settled";',
  '  return "pending";',
  '}',
].join('\n');

const VFS_FILES = [
  {
    index: 1,
    path: TYPES_TS_PATH,
    normalized_path: TYPES_TS_PATH,
    ext: '.ts',
    expected_size: TYPES_TS_CONTENT.length,
    actual_size: TYPES_TS_CONTENT.length,
    size_matches: true,
    expected_lines: TYPES_TS_CONTENT.split('\n').length,
    actual_lines: TYPES_TS_CONTENT.split('\n').length,
    lines_matches: true,
    expected_chars: TYPES_TS_CONTENT.length,
    actual_chars: TYPES_TS_CONTENT.length,
    chars_matches: true,
    markers_paired: true,
    all_metrics_match: true,
    content: TYPES_TS_CONTENT,
    tag_start_md_line: 10,
    start_md_line: 11,
    end_md_line: 23,
    part_number: 1,
    total_parts: 2,
    source_frame_ids: ['frame_00001_00024'],
    tag_status: 'valid',
    pre_compile_fixes_count: 1,
  },
  {
    index: 2,
    path: TOUR_TS_PATH,
    normalized_path: TOUR_TS_PATH,
    ext: '.ts',
    expected_size: TOUR_TS_CONTENT.length,
    actual_size: TOUR_TS_CONTENT.length,
    size_matches: true,
    expected_lines: TOUR_TS_CONTENT.split('\n').length,
    actual_lines: TOUR_TS_CONTENT.split('\n').length,
    lines_matches: true,
    expected_chars: TOUR_TS_CONTENT.length,
    actual_chars: TOUR_TS_CONTENT.length,
    chars_matches: true,
    markers_paired: true,
    all_metrics_match: true,
    content: TOUR_TS_CONTENT,
    tag_start_md_line: 100,
    start_md_line: 101,
    end_md_line: 119,
    part_number: 1,
    total_parts: 2,
    source_frame_ids: ['frame_00100_00125'],
    tag_status: 'valid',
    pre_compile_fixes_count: 2,
  },
  {
    index: 3,
    path: UTILS_TSX_PATH,
    normalized_path: UTILS_TSX_PATH,
    ext: '.tsx',
    expected_size: 5271,
    actual_size: 5234,
    size_matches: false,
    expected_lines: 137,
    actual_lines: 135,
    lines_matches: false,
    expected_chars: 5271,
    actual_chars: 5234,
    chars_matches: false,
    markers_paired: true,
    all_metrics_match: false,
    content: UTILS_TSX_CONTENT,
    tag_start_md_line: 130,
    start_md_line: 131,
    end_md_line: 266,
    part_number: 1,
    total_parts: 2,
    source_frame_ids: ['frame_00130_00160', 'frame_00161_00190'],
    tag_status: 'valid',
    mismatch_reasons: ['size mismatch (5234B vs 5271B)'],
  },
  {
    index: 4,
    path: HOOK_TS_PATH,
    normalized_path: HOOK_TS_PATH,
    ext: '.ts',
    expected_size: HOOK_TS_CONTENT.length,
    actual_size: HOOK_TS_CONTENT.length,
    size_matches: true,
    expected_lines: HOOK_TS_CONTENT.split('\n').length,
    actual_lines: HOOK_TS_CONTENT.split('\n').length,
    lines_matches: true,
    expected_chars: HOOK_TS_CONTENT.length,
    actual_chars: HOOK_TS_CONTENT.length,
    chars_matches: true,
    markers_paired: true,
    all_metrics_match: true,
    content: HOOK_TS_CONTENT,
    tag_start_md_line: 270,
    start_md_line: 271,
    end_md_line: 276,
    part_number: 1,
    total_parts: 2,
    source_frame_ids: ['frame_00270_00290'],
    tag_status: 'valid',
    pre_compile_fixes_count: 0,
  },
];

const ALL_DIAGNOSTICS = [
  {
    file: TYPES_TS_PATH,
    normalized_path: TYPES_TS_PATH,
    line: 8,
    column: 16,
    code: 1110,
    category: 'error',
    message: 'Type expected.',
    global_md_line: 19,
    frame_id: 'frame_00001_00024',
    snippet: '  brokenField: ;;',
  },
  {
    file: UTILS_TSX_PATH,
    normalized_path: UTILS_TSX_PATH,
    line: 4,
    column: 12,
    code: 1005,
    category: 'error',
    message: "';' expected.",
    global_md_line: 135,
    frame_id: 'frame_00130_00160',
    snippet: '  return `$${dollars}`;',
  },
  {
    file: UTILS_TSX_PATH,
    normalized_path: UTILS_TSX_PATH,
    line: 7,
    column: 10,
    code: 2304,
    category: 'error',
    message: "Cannot find name 'label'.",
    global_md_line: 138,
    frame_id: 'frame_00130_00160',
    snippet: '  return <span>{label}</span>;',
  },
];

const BUNDLE_DATASET_RESPONSE = {
  status: 'ok',
  project_id: PROJECT_ID,
  bundle_id: BUNDLE_ID,
  bundle_name: 'DIXUI_impact',
  total_parts: 2,
  parts: [
    { part_number: 1, total_parts: 2, part_project_id: PROJECT_ID, part_file_name: 'DIXUI_impact_part1.md', part_frames_count: 4 },
    { part_number: 2, total_parts: 2, part_project_id: 'proj_dixui_part2', part_file_name: 'DIXUI_impact_part2.md', part_frames_count: 1 },
  ],
  rows: [
    {
      id: `p1:${TYPES_TS_PATH}`,
      file_number: 1,
      bundle_id: BUNDLE_ID,
      bundle_name: 'DIXUI_impact',
      part_number: 1,
      total_parts: 2,
      part_project_id: PROJECT_ID,
      part_file_name: 'DIXUI_impact_part1.md',
      path: TYPES_TS_PATH,
      normalized_path: TYPES_TS_PATH,
      short_name: 'types.ts',
      dir_path: 'DIXUI/src/components/atoms/ChasePaymentModal',
      ext: '.ts',
      expected_lines: 11,
      actual_lines: 11,
      lines_delta: 0,
      lines_matches: true,
      expected_size: TYPES_TS_CONTENT.length,
      actual_size: TYPES_TS_CONTENT.length,
      size_delta: 0,
      size_matches: true,
      expected_chars: TYPES_TS_CONTENT.length,
      actual_chars: TYPES_TS_CONTENT.length,
      chars_delta: 0,
      chars_matches: true,
      markers_paired: true,
      images_count: 1,
      has_images: true,
      ocr_parsed: true,
      has_vfs_content: true,
      ast_error_count: 1,
      pre_compile_fixes_count: 1,
      parsed_100pct: true,
      accuracy_pct: 100,
      variance_pct: 0,
      variance_kinds: ['ast'],
      status: 'failure',
      start_md_line: 10,
      end_md_line: 23,
      source_frame_ids: ['frame_00001_00024'],
      mismatch_reasons: [],
    },
    {
      id: `p1:${TOUR_TS_PATH}`,
      file_number: 2,
      bundle_id: BUNDLE_ID,
      bundle_name: 'DIXUI_impact',
      part_number: 1,
      total_parts: 2,
      part_project_id: PROJECT_ID,
      part_file_name: 'DIXUI_impact_part1.md',
      path: TOUR_TS_PATH,
      normalized_path: TOUR_TS_PATH,
      short_name: 'tourBridgeClient.ts',
      dir_path: 'DIXUI/src/components/atoms/ChasePaymentModal',
      ext: '.ts',
      expected_lines: 17,
      actual_lines: 17,
      lines_delta: 0,
      lines_matches: true,
      expected_size: TOUR_TS_CONTENT.length,
      actual_size: TOUR_TS_CONTENT.length,
      size_delta: 0,
      size_matches: true,
      expected_chars: TOUR_TS_CONTENT.length,
      actual_chars: TOUR_TS_CONTENT.length,
      chars_delta: 0,
      chars_matches: true,
      markers_paired: true,
      images_count: 1,
      has_images: true,
      ocr_parsed: true,
      has_vfs_content: true,
      ast_error_count: 0,
      pre_compile_fixes_count: 2,
      parsed_100pct: true,
      accuracy_pct: 100,
      variance_pct: 0,
      variance_kinds: [],
      status: 'success',
      start_md_line: 100,
      end_md_line: 119,
      source_frame_ids: ['frame_00100_00125'],
      mismatch_reasons: [],
    },
    {
      id: `p1:${UTILS_TSX_PATH}`,
      file_number: 3,
      bundle_id: BUNDLE_ID,
      bundle_name: 'DIXUI_impact',
      part_number: 1,
      total_parts: 2,
      part_project_id: PROJECT_ID,
      part_file_name: 'DIXUI_impact_part1.md',
      path: UTILS_TSX_PATH,
      normalized_path: UTILS_TSX_PATH,
      short_name: 'utils.tsx',
      dir_path: 'DIXUI/src/components/atoms/ChasePaymentModal',
      ext: '.tsx',
      expected_lines: 137,
      actual_lines: 135,
      lines_delta: -2,
      lines_matches: false,
      expected_size: 5271,
      actual_size: 5234,
      size_delta: -37,
      size_matches: false,
      expected_chars: 5271,
      actual_chars: 5234,
      chars_delta: -37,
      chars_matches: false,
      markers_paired: true,
      images_count: 2,
      has_images: true,
      ocr_parsed: true,
      has_vfs_content: true,
      ast_error_count: 2,
      pre_compile_fixes_count: 0,
      parsed_100pct: false,
      accuracy_pct: 99.04,
      variance_pct: 0.96,
      variance_kinds: ['lines', 'size', 'chars', 'ast'],
      status: 'failure',
      start_md_line: 130,
      end_md_line: 266,
      source_frame_ids: ['frame_00130_00160', 'frame_00161_00190'],
      mismatch_reasons: ['size mismatch (5234B vs 5271B)'],
    },
    {
      id: `p1:${HOOK_TS_PATH}`,
      file_number: 4,
      bundle_id: BUNDLE_ID,
      bundle_name: 'DIXUI_impact',
      part_number: 1,
      total_parts: 2,
      part_project_id: PROJECT_ID,
      part_file_name: 'DIXUI_impact_part1.md',
      path: HOOK_TS_PATH,
      normalized_path: HOOK_TS_PATH,
      short_name: 'usePayment.ts',
      dir_path: 'DIXUI/src/hooks',
      ext: '.ts',
      expected_lines: 4,
      actual_lines: 4,
      lines_delta: 0,
      lines_matches: true,
      expected_size: HOOK_TS_CONTENT.length,
      actual_size: HOOK_TS_CONTENT.length,
      size_delta: 0,
      size_matches: true,
      expected_chars: HOOK_TS_CONTENT.length,
      actual_chars: HOOK_TS_CONTENT.length,
      chars_delta: 0,
      chars_matches: true,
      markers_paired: true,
      images_count: 1,
      has_images: true,
      ocr_parsed: true,
      has_vfs_content: true,
      ast_error_count: 0,
      pre_compile_fixes_count: 0,
      parsed_100pct: true,
      accuracy_pct: 100,
      variance_pct: 0,
      variance_kinds: [],
      status: 'success',
      start_md_line: 270,
      end_md_line: 276,
      source_frame_ids: ['frame_00270_00290'],
      mismatch_reasons: [],
    },
    {
      id: `p2:${PIPELINE_YML_PATH}`,
      file_number: 5,
      bundle_id: BUNDLE_ID,
      bundle_name: 'DIXUI_impact',
      part_number: 2,
      total_parts: 2,
      part_project_id: 'proj_dixui_part2',
      part_file_name: 'DIXUI_impact_part2.md',
      path: PIPELINE_YML_PATH,
      normalized_path: PIPELINE_YML_PATH,
      short_name: 'buildAndRelease.yml',
      dir_path: 'DIXUI/pipelines',
      ext: '.yml',
      expected_lines: 33,
      actual_lines: 0,
      lines_delta: 0,
      lines_matches: false,
      expected_size: 1120,
      actual_size: 0,
      size_delta: 0,
      size_matches: false,
      expected_chars: 1120,
      actual_chars: 0,
      chars_delta: 0,
      chars_matches: false,
      markers_paired: false,
      images_count: 2,
      has_images: true,
      ocr_parsed: false,
      has_vfs_content: false,
      ast_error_count: 0,
      pre_compile_fixes_count: 0,
      parsed_100pct: false,
      accuracy_pct: 0,
      variance_pct: 100,
      variance_kinds: [],
      status: 'images',
      start_md_line: 1027,
      end_md_line: 1063,
      source_frame_ids: ['frame_p2_1', 'frame_p2_2'],
      mismatch_reasons: [],
    },
    {
      id: `p2:${STAGE_YML_PATH}`,
      file_number: 6,
      bundle_id: BUNDLE_ID,
      bundle_name: 'DIXUI_impact',
      part_number: 2,
      total_parts: 2,
      part_project_id: 'proj_dixui_part2',
      part_file_name: 'DIXUI_impact_part2.md',
      path: STAGE_YML_PATH,
      normalized_path: STAGE_YML_PATH,
      short_name: 'stageBuild.yml',
      dir_path: 'DIXUI/pipelines',
      ext: '.yml',
      expected_lines: 45,
      actual_lines: 0,
      lines_delta: 0,
      lines_matches: false,
      expected_size: 1580,
      actual_size: 0,
      size_delta: 0,
      size_matches: false,
      expected_chars: 1580,
      actual_chars: 0,
      chars_delta: 0,
      chars_matches: false,
      markers_paired: false,
      images_count: 0,
      has_images: false,
      ocr_parsed: false,
      has_vfs_content: false,
      ast_error_count: 0,
      pre_compile_fixes_count: 0,
      parsed_100pct: false,
      accuracy_pct: 0,
      variance_pct: 100,
      variance_kinds: [],
      status: 'pending',
      start_md_line: 1070,
      end_md_line: 1118,
      source_frame_ids: [],
      mismatch_reasons: [],
    },
  ],
  total_rows: 6,
};

async function installAnalyzerMocks(page: any) {
  await page.routeWebSocket('**/ws*', (ws: any) => {
    ws.onMessage(() => {});
  });

  const tourLines = TOUR_TS_CONTENT.split('\n');
  const ocrFrameRows = tourLines.map((txt, idx) => ({
    line_number: 102 + idx,
    text: txt,
    confidence: 0.99,
    source_frame_id: 'frame_00100_00125',
  }));

  await page.route('**/api/**', async (route: any) => {
    const reqUrl = route.request().url();
    const url = new URL(reqUrl);
    const p = url.pathname;

    if (p.endsWith('/api/health')) {
      return route.fulfill({ json: { status: 'ok', active_project_id: PROJECT_ID, db_ready: true } });
    }
    if (p.includes('/api/device/info') || p.endsWith('/api/devices')) {
      return route.fulfill({ json: { connected: false, devices: [], active_serial: '' } });
    }
    if (p.endsWith('/api/sessions')) {
      return route.fulfill({
        json: {
          status: 'ok',
          active_session_id: 'default',
          sessions: [
            {
              session_id: 'default',
              name: 'Capture',
              role: 'capturing',
              is_active: true,
              projects: [{ project_id: PROJECT_ID, name: 'DIXUI_impact_part1.md', bundle_name: 'DIXUI_impact' }],
            },
          ],
        },
      });
    }
    if (p.endsWith('/api/projects/bundle-maps')) {
      return route.fulfill({ json: { status: 'ok', bundle_maps: {} } });
    }
    if (p.endsWith('/api/projects')) {
      return route.fulfill({
        json: [
          {
            id: PROJECT_ID,
            name: 'DIXUI_impact_part1.md',
            part_file_name: 'DIXUI_impact_part1.md',
            bundle_id: BUNDLE_ID,
            bundle_name: 'DIXUI_impact',
            part_number: 1,
            total_parts: 2,
            is_active: true,
            status: 'completed',
            line_count: 276,
            total_lines: 276,
            target_eof: 276,
            frame_count: 2,
            files_in_part: 4,
            codescan_index: [],
          },
        ],
      });
    }
    if (p.includes('/api/frames/') && (p.endsWith('/image') || p.endsWith('/thumbnail'))) {
      return route.fulfill({ status: 200, contentType: 'image/png', body: TINY_PNG });
    }
    if (p.endsWith('/api/frames')) {
      return route.fulfill({
        json: [
          {
            frame_id: 'frame_00001_00024',
            filename: 'frame_00001_00024.png',
            page_index: 1,
            top_line: 1,
            bottom_line: 24,
            status: 'verified',
            extracted_line_count: 24,
            created_at: '2026-12-28T15:00:00Z',
          },
          {
            frame_id: 'frame_00100_00125',
            filename: 'frame_00100_00125.png',
            page_index: 2,
            top_line: 102,
            bottom_line: 118,
            status: 'verified',
            extracted_line_count: tourLines.length,
            created_at: '2026-12-28T15:00:05Z',
          },
        ],
      });
    }
    if (p.endsWith('/api/document')) {
      return route.fulfill({
        json: {
          total_lines: 276,
          issue_count: 0,
          min_line: 1,
          max_line: 276,
          lines: ocrFrameRows,
        },
      });
    }
    if (p.includes('/api/ocr/inspect')) {
      return route.fulfill({
        json: {
          status: 'ok',
          project_id: PROJECT_ID,
          frame_id: 'frame_00100_00125',
          top_line: 102,
          bottom_line: 118,
          image_width: 1920,
          image_height: 1080,
          lines: ocrFrameRows,
        },
      });
    }
    if (p.endsWith('/api/dag/status') || p.endsWith('/api/dag/state')) {
      return route.fulfill({
        json: { status: 'ok', capture_loop_running: false, running_groups: [], dag: { nodes: {}, groups: {} } },
      });
    }
    if (p.endsWith('/api/dag/multipart/status')) {
      return route.fulfill({
        json: {
          status: 'ok',
          multipart_state: {
            auto_chain_enabled: true,
            is_multipart: true,
            bundle_id: BUNDLE_ID,
            bundle_name: 'DIXUI_impact',
            current_part: 1,
            total_parts: 2,
            predetermined_parts: [],
          },
        },
      });
    }
    if (p.endsWith('/api/dag/config')) {
      return route.fulfill({ json: { descriptors: [] } });
    }
    if (p.endsWith('/api/troubleshooting/status') || p.endsWith('/api/qualifiers/status')) {
      return route.fulfill({ json: { status: 'ok', active: false, qualifiers: {} } });
    }
    if (p.includes('/api/analyzer/workspace/') && p.endsWith('/bundle-dataset')) {
      return route.fulfill({ json: BUNDLE_DATASET_RESPONSE });
    }
    if (p.includes('/api/analyzer/workspace/') && p.endsWith('/file-ast')) {
      const fp = url.searchParams.get('file_path') || '';
      const diags = ALL_DIAGNOSTICS.filter((d) => d.normalized_path === fp);
      const vfs = VFS_FILES.find((f) => f.normalized_path === fp);
      const raw =
        fp === TYPES_TS_PATH
          ? TYPES_TS_RAW
          : fp === TOUR_TS_PATH
            ? TOUR_TS_RAW
            : vfs?.content || '';
      return route.fulfill({
        json: {
          status: 'ok',
          project_id: PROJECT_ID,
          file_path: fp,
          content: vfs?.content || '',
          raw_content: raw,
          has_diff: raw !== (vfs?.content || ''),
          diagnostics: diags,
          syntactic_diagnostics: diags,
          semantic_diagnostics: [],
          ast_error_count: diags.length,
          parsed_100pct: Boolean(vfs?.all_metrics_match),
          accuracy_pct: vfs?.all_metrics_match ? 100 : 99.04,
          variance_pct: vfs?.all_metrics_match ? 0 : 0.96,
          variance_kinds: vfs?.all_metrics_match ? (diags.length > 0 ? ['ast'] : []) : ['lines', 'size', 'chars', 'ast'],
        },
      });
    }
    if (p.includes('/api/analyzer/workspace/') && p.endsWith('/frame-correlations')) {
      const fp = url.searchParams.get('file_path') || '';
      const byLine: Record<string, any> = {};
      if (fp === TOUR_TS_PATH) {
        tourLines.forEach((_, idx) => {
          const fl = idx + 1;
          byLine[String(fl)] = {
            part_number: 1,
            part_line: 101 + fl,
            image_gutter_line: 101 + fl,
            bundle_line: 101 + fl,
            frame_id: 'frame_00100_00125',
            fix_count: fl === 8 || fl === 13 ? 1 : 0,
            fix_rules: fl === 8 ? ['paren_repair'] : fl === 13 ? ['typo_repair'] : [],
          };
        });
      }
      return route.fulfill({ json: { status: 'ok', file_lines: byLine, lines_by_gutter: {} } });
    }
    if (p.includes('/api/analyzer/workspace/')) {
      return route.fulfill({
        json: {
          status: 'ok',
          project_id: PROJECT_ID,
          vfs_files: VFS_FILES,
          diagnostics: ALL_DIAGNOSTICS,
          file_diagnostics_counts: {
            [TYPES_TS_PATH]: 1,
            [UTILS_TSX_PATH]: 2,
          },
          compilation_summary: {
            total_files: VFS_FILES.length,
            compilable_files: 2,
            diagnostics: ALL_DIAGNOSTICS,
          },
          diff_files: [
            {
              file_path: TYPES_TS_PATH,
              ext: '.ts',
              part_number: 1,
              total_parts: 2,
              total_lines: 11,
              changed_lines_count: 1,
              col0_risk_count: 0,
              categories: ['ocr_typo'],
              changed_lines: [
                {
                  file_line: 3,
                  bundle_line: 14,
                  part_number: 1,
                  total_parts: 2,
                  part_line: 14,
                  frame_id: 'frame_00001_00024',
                  page_index: 1,
                  image_gutter_line: 14,
                  before: '  status_code: numbr;',
                  after: '  status_code: number;',
                  inline_ops: [],
                  rules: ['ocr_typo'],
                },
              ],
              unified_diff: '',
            },
            {
              file_path: TOUR_TS_PATH,
              ext: '.ts',
              part_number: 1,
              total_parts: 2,
              total_lines: 17,
              changed_lines_count: 2,
              col0_risk_count: 0,
              categories: ['paren_repair', 'ocr_typo'],
              changed_lines: [
                {
                  file_line: 8,
                  bundle_line: 109,
                  part_number: 1,
                  total_parts: 2,
                  part_line: 109,
                  frame_id: 'frame_00100_00125',
                  page_index: 2,
                  image_gutter_line: 109,
                  before: '  if (labelled && labelled.length > 0) (',
                  after: '  if (labelled && labelled.length > 0) {',
                  inline_ops: [],
                  rules: ['paren_repair'],
                },
                {
                  file_line: 13,
                  bundle_line: 114,
                  part_number: 1,
                  total_parts: 2,
                  part_line: 114,
                  frame_id: 'frame_00100_00125',
                  page_index: 2,
                  image_gutter_line: 114,
                  before: '  if (placeholder) retrn placeholder;',
                  after: '  if (placeholder) return placeholder;',
                  inline_ops: [],
                  rules: ['ocr_typo'],
                },
              ],
              unified_diff: '',
            },
          ],
          hierarchical_line_map: {
            bundle: { total_parts: 2 },
            parts: [{ part_number: 1, project_id: PROJECT_ID, bundle_start_line: 1 }],
            by_file: {},
          },
          ocr_and_correction_scores: {
            raw_ocr_score_pct: 99.4,
            raw_ocr_grade: 'A+',
            correction_score_pct: 96.2,
            correction_grade: 'A',
            combined_quality_score_pct: 98.1,
            combined_grade: 'A+',
            counts: {
              changed_lines: 3,
              total_fixes_applied: 3,
              pre_compile_fixes: 3,
              ast_compile_heals: 0,
              files_modified: 2,
              total_files: 4,
              remaining_compiler_errors: 3,
            },
            category_breakdown: [],
          },
        },
      });
    }

    return route.fulfill({ json: { status: 'ok' } });
  });
}

test.describe('Redesigned Analyzer & Sandbox IDE: VFS Tree, Monaco + Minimap, and Bundle Table View', () => {
  test('1. VFS Branch Hierarchy (100% Parsed scope, search chips, Diff chip) + Real Monaco Editor with Minimap & Isolated Selected-File AST Errors', async ({ page }) => {
    await installAnalyzerMocks(page);
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto('/');
    await page.waitForSelector('#root', { state: 'visible', timeout: 15000 });

    // Solo the Analyzer & Sandbox IDE pane for clear full-width testing & visual inspection
    await page.getByTestId('workbench-tile-analyzer_sandbox-solo-btn').click();
    const analyzerWs = page.getByTestId('analyzer-sandbox-workspace');
    await expect(analyzerWs).toBeVisible({ timeout: 10000 });

    // 1. VFS Branch Hierarchy renders nested folders & defaults to 100% Parsed (3)
    const vfsTree = analyzerWs.getByTestId('vfs-branch-hierarchy-tree');
    await expect(vfsTree).toBeVisible();
    await expect(vfsTree.getByTestId('vfs-filter-100pct-btn')).toHaveClass(/active/);
    await expect(vfsTree.getByTestId('vfs-filter-100pct-btn')).toContainText('100% Parsed (3)');
    await expect(vfsTree.getByTestId('vfs-filter-all-btn')).toContainText('All (4)');

    // Only the 3 100%-parsed files are shown initially (partial utils.tsx is excluded!)
    await expect(vfsTree.locator(`[data-vfs-tree-path="${TYPES_TS_PATH}"]`)).toBeVisible();
    await expect(vfsTree.locator(`[data-vfs-tree-path="${TOUR_TS_PATH}"]`)).toBeVisible();
    await expect(vfsTree.locator(`[data-vfs-tree-path="${HOOK_TS_PATH}"]`)).toBeVisible();
    await expect(vfsTree.locator(`[data-vfs-tree-path="${UTILS_TSX_PATH}"]`)).toHaveCount(0);

    // 2. Real Monaco Editor mounts with Minimap & isolates AST strictly to types.ts (1 error, NOT utils.tsx's 2!)
    const monacoShell = analyzerWs.getByTestId('monaco-vfs-editor');
    await expect(monacoShell).toBeVisible();
    await expect(monacoShell.locator('.monaco-editor').first()).toBeVisible({ timeout: 15000 });
    await expect(monacoShell.locator('.minimap').first()).toBeVisible({ timeout: 10000 });

    await expect(monacoShell.getByTestId('monaco-active-file-path')).toContainText(TYPES_TS_PATH);
    await expect(monacoShell.getByTestId('monaco-parse-status-pill')).toContainText('100% Parsed');
    await expect(monacoShell.getByTestId('monaco-selected-file-ast-badge')).toContainText('File AST: 1');

    const astRows = monacoShell.getByTestId('monaco-selected-file-ast-row');
    await expect(astRows).toHaveCount(1);
    await expect(astRows.first()).toContainText('TS1110');
    await expect(astRows.first()).toContainText('Ln 8:16');

    // 3. Search `return` in VFS Branch Hierarchy -> removable chip, match pills (5x, 2x), Monaco find bar (1/5)
    const vfsSearch = vfsTree.getByTestId('vfs-branch-search-input');
    await vfsSearch.fill('return');
    await expect(vfsTree.getByTestId('vfs-search-chips-row')).toContainText('return');

    const tourLeaf = vfsTree.locator(`[data-vfs-tree-path="${TOUR_TS_PATH}"]`);
    await expect(tourLeaf).toBeVisible();
    await expect(tourLeaf.getByTestId('vfs-match-pill')).toContainText('6×');

    // Click tourBridgeClient.ts filename -> Monaco Code Editor opens it, AST resets strictly to 0, Find bar shows 1/6
    await tourLeaf.locator('.vfs-branch-file-left').click();
    await expect(monacoShell.getByTestId('monaco-code-editor-host')).toBeVisible();
    await expect(monacoShell.getByTestId('monaco-active-file-path')).toContainText(TOUR_TS_PATH);
    await expect(monacoShell.getByTestId('monaco-selected-file-ast-badge')).toContainText('File AST: 0');
    await expect(monacoShell.getByTestId('monaco-selected-file-ast-clean')).toContainText('tourBridgeClient.ts');
    await expect(monacoShell.getByTestId('monaco-find-counter')).toContainText('1/6');

    // Step through find matches inside Monaco
    await monacoShell.getByTestId('monaco-find-next').click();
    await expect(monacoShell.getByTestId('monaco-find-counter')).toContainText('2/6');

    await page.screenshot({ path: path.join(SCRATCH_DIR, 'analyzer_monaco_vfs_1440.png') });

    // 4. Toggle Monaco Diff View via purple Diff chip on tourBridgeClient.ts
    await tourLeaf.getByTestId('vfs-diff-chip').click();
    await expect(monacoShell.getByTestId('monaco-diff-editor-host')).toBeVisible({ timeout: 10000 });
    await expect(monacoShell.locator('.monaco-diff-editor')).toBeVisible({ timeout: 10000 });
    await page.screenshot({ path: path.join(SCRATCH_DIR, 'analyzer_monaco_diff_1440.png') });

    // Toggle back to normal Monaco Code Editor + verify Map toggle works
    await monacoShell.getByTestId('monaco-toggle-diff-btn').click();
    await expect(monacoShell.getByTestId('monaco-code-editor-host')).toBeVisible({ timeout: 10000 });
    await monacoShell.getByTestId('monaco-toggle-minimap-btn').click();
    await expect(monacoShell.getByTestId('monaco-toggle-minimap-btn')).not.toHaveClass(/active/);
    await monacoShell.getByTestId('monaco-toggle-minimap-btn').click();
    await expect(monacoShell.getByTestId('monaco-toggle-minimap-btn')).toHaveClass(/active/);

    // 5. Switch scope to All (4) -> partial-parsed utils.tsx appears & shows ONLY its 2 isolated AST errors
    await vfsSearch.fill('');
    await vfsTree.getByTestId('vfs-filter-all-btn').click();
    const utilsLeaf = vfsTree.locator(`[data-vfs-tree-path="${UTILS_TSX_PATH}"]`);
    await expect(utilsLeaf).toBeVisible();
    await utilsLeaf.click();
    await expect(monacoShell.getByTestId('monaco-parse-status-pill')).toContainText('Partial');
    await expect(monacoShell.getByTestId('monaco-selected-file-ast-badge')).toContainText('File AST: 2');
    await expect(monacoShell.getByTestId('monaco-selected-file-ast-row')).toHaveCount(2);
  });

  test('2. OCR Line Inspector correlates directly to VFS Tree selection and Monaco Minimap line emphasis', async ({ page }) => {
    await installAnalyzerMocks(page);
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto('/');
    await page.waitForSelector('#root', { state: 'visible', timeout: 15000 });

    const ocrWs = page.getByTestId('ocr-line-inspector-workspace');
    const analyzerWs = page.getByTestId('analyzer-sandbox-workspace');
    await expect(ocrWs).toBeVisible({ timeout: 10000 });
    await expect(analyzerWs).toBeVisible({ timeout: 10000 });

    // Click Gutter Line 112 inside OCR Line Inspector (corresponds to tourBridgeClient.ts line 11)
    const gutterRow112 = ocrWs.locator('tr[data-gutter-row="112"]');
    await expect(gutterRow112).toBeVisible({ timeout: 10000 });
    await gutterRow112.click();

    // Verify VFS Tree selects tourBridgeClient.ts AND Monaco updates active path & correlated badge
    const monacoShell = analyzerWs.getByTestId('monaco-vfs-editor');
    await expect(monacoShell.getByTestId('monaco-active-file-path')).toContainText(TOUR_TS_PATH, { timeout: 10000 });
    await expect(analyzerWs.locator(`[data-vfs-tree-path="${TOUR_TS_PATH}"]`)).toHaveClass(/active/);
    await expect(monacoShell.locator('.monaco-corr-badge')).toContainText('G112');
    await expect(monacoShell.locator('.monaco-correlated-line-bg').first()).toBeVisible({ timeout: 5000 });
  });

  test('3. Bundle Markdown Table View supports attribute search, filters, sorting, multi-axis grouping & rollups, and opens files back into Sandbox Monaco', async ({ page }) => {
    await installAnalyzerMocks(page);
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto('/');
    await page.waitForSelector('#root', { state: 'visible', timeout: 15000 });

    await page.getByTestId('workbench-tile-analyzer_sandbox-solo-btn').click();
    const analyzerWs = page.getByTestId('analyzer-sandbox-workspace');
    await expect(analyzerWs).toBeVisible({ timeout: 10000 });

    // Switch to Table View
    await analyzerWs.getByTestId('analyzer-view-table').click();
    const tableView = analyzerWs.getByTestId('analyzer-bundle-table-view');
    await expect(tableView).toBeVisible({ timeout: 10000 });

    // VFS sidebar auto-hides in Table View so table spans full width
    await expect(analyzerWs.getByTestId('vfs-branch-hierarchy-tree')).toHaveCount(0);

    // 1. Verify Project-Level Rollup Bar displays parts, files, dirs, file types, size/chars/lines & status counts
    const rollupBar = tableView.getByTestId('table-project-rollup-bar');
    await expect(rollupBar).toContainText('DIXUI_impact');
    await expect(rollupBar).toContainText('2P · 6/6 Files · 3 Dirs');
    await expect(rollupBar.getByTestId('rollup-status-counts')).toContainText('Success: 2');
    await expect(rollupBar.getByTestId('rollup-status-counts')).toContainText('Failure: 2');
    await expect(rollupBar.getByTestId('rollup-status-counts')).toContainText('OCR Parsed: 4');
    await expect(rollupBar.getByTestId('rollup-file-types')).toContainText('.ts');
    await expect(rollupBar.getByTestId('rollup-file-types')).toContainText('.tsx');
    await expect(rollupBar.getByTestId('rollup-file-types')).toContainText('.yml');

    // Default grouping: Project -> Part -> File (2 Part rollup rows + 6 File rows)
    await expect(tableView.getByTestId('table-group-rollup-row')).toHaveCount(2);
    await expect(tableView.getByTestId('table-file-row')).toHaveCount(6);
    await page.screenshot({ path: path.join(SCRATCH_DIR, 'analyzer_table_view_1440.png') });

    // 2. Test Grouping by Directory Path, File Type, Status, and Accuracy Variance
    const groupSelect = tableView.getByTestId('table-group-by-select');
    await groupSelect.selectOption('dir_path');
    await expect(tableView.getByTestId('table-group-rollup-row')).toHaveCount(3);

    await groupSelect.selectOption('ext');
    await expect(tableView.getByTestId('table-group-rollup-row')).toHaveCount(3);

    await groupSelect.selectOption('status');
    await expect(tableView.getByTestId('table-group-rollup-row')).toHaveCount(4);

    await groupSelect.selectOption('variance');
    expect(await tableView.getByTestId('table-group-rollup-row').count()).toBeGreaterThanOrEqual(3);

    await groupSelect.selectOption('part');

    // 3. Test Hydration Attribute Search queries
    const attrSearch = tableView.getByTestId('table-attr-search-input');
    await attrSearch.fill('ext:.tsx ast>0');
    await expect(tableView.getByTestId('table-file-row')).toHaveCount(1);
    await expect(tableView.getByTestId('table-file-row').first()).toContainText('utils.tsx');

    await attrSearch.fill('status:images');
    await expect(tableView.getByTestId('table-file-row')).toHaveCount(5);

    await attrSearch.fill('part:2 status:images');
    await expect(tableView.getByTestId('table-file-row')).toHaveCount(1);
    await expect(tableView.getByTestId('table-file-row').first()).toContainText('buildAndRelease.yml');

    await attrSearch.fill('variance:size');
    await expect(tableView.getByTestId('table-file-row')).toHaveCount(1);
    await expect(tableView.getByTestId('table-file-row').first()).toContainText('utils.tsx');

    await attrSearch.fill('');
    await expect(tableView.getByTestId('table-file-row')).toHaveCount(6);

    // 4. Test Variance Filter dropdown
    await tableView.getByTestId('table-variance-filter-select').selectOption('exact_100');
    await expect(tableView.getByTestId('table-file-row')).toHaveCount(2);
    await tableView.getByTestId('table-reset-filters-btn').click();
    await expect(tableView.getByTestId('table-file-row')).toHaveCount(6);

    // 5. Click IDE on types.ts in Table View -> jumps cleanly back to Sandbox (VFS + Monaco) with types.ts open!
    const typesRow = tableView.locator(`tr[data-normalized-path="${TYPES_TS_PATH}"]`);
    await typesRow.getByTestId('table-open-monaco-btn').click();

    await expect(analyzerWs.getByTestId('vfs-branch-hierarchy-tree')).toBeVisible({ timeout: 10000 });
    await expect(analyzerWs.getByTestId('monaco-active-file-path')).toContainText(TYPES_TS_PATH);
    await expect(analyzerWs.getByTestId('monaco-selected-file-ast-badge')).toContainText('File AST: 1');
  });
});
