import { test, expect } from '@playwright/test';
import path from 'path';

const SCRATCH_DIR = 'C:\\Users\\aspfo\\.gemini\\antigravity\\brain\\e47cd460-1f11-41e2-bdb1-01fd35dee2e3\\scratch';

// Tiny valid 1x1 PNG data buffer so thumbnails & full-res previews load with naturalWidth > 0
const TINY_PNG = Buffer.from(
  'iVBORw0KGgoAAAANSUhEUgAAAAgAAAAFCAIAAAD38zoCAAAAH0lEQVR42mP8z8BQz0AEYBxVMLqAiYGJgRFOIxAAADqIAQ3l+20NAAAAAElFTkSuQmCC',
  'base64'
);

const BUNDLE_ID = 'bundle_dixui_impact';
const BUNDLE_NAME = 'DIXUI_impact';
const MAP_FILE = 'DIXUI_impact_map.md';
const PART1_ID = 'proj_dixui_part1';

const PART1_FILES = [
  {
    file_number: 1,
    path: 'DIXUI/.storybook/fonts.d.ts',
    normalized_path: 'DIXUI/.storybook/fonts.d.ts',
    dir_path: 'DIXUI/.storybook',
    short_name: 'fonts.d.ts',
    type: '.ts',
    size: 122,
    lines: 6,
    chars: 122,
    start_line: 3,
    end_line: 12,
    actual_lines: 6,
    actual_size: 122,
    markers_paired: true,
    start_marker_detected: true,
    verification_status: 'matched',
    source_frame_ids: ['part1_f1'],
  },
  {
    file_number: 2,
    path: 'DIXUI/.storybook/main.js',
    normalized_path: 'DIXUI/.storybook/main.js',
    dir_path: 'DIXUI/.storybook',
    short_name: 'main.js',
    type: '.js',
    size: 485,
    lines: 21,
    chars: 485,
    start_line: 18,
    end_line: 42,
    actual_lines: 21,
    actual_size: 89,
    markers_paired: true,
    start_marker_detected: true,
    verification_status: 'mismatch',
    mismatch_reasons: ['size mismatch (89B vs 485B)'],
    source_frame_ids: ['part1_f1', 'part1_f2'],
  },
  {
    file_number: 3,
    path: 'DIXUI/.storybook/preview.jsx',
    normalized_path: 'DIXUI/.storybook/preview.jsx',
    dir_path: 'DIXUI/.storybook',
    short_name: 'preview.jsx',
    type: '.jsx',
    size: 4168,
    lines: 120,
    chars: 4168,
    start_line: 48,
    end_line: 171,
    actual_lines: 120,
    actual_size: 4168,
    markers_paired: true,
    start_marker_detected: true,
    verification_status: 'matched',
    source_frame_ids: ['part1_f2'],
  },
  {
    file_number: 4,
    path: 'DIXUI/.storybook/tsconfig.json',
    normalized_path: 'DIXUI/.storybook/tsconfig.json',
    dir_path: 'DIXUI/.storybook',
    short_name: 'tsconfig.json',
    type: '.json',
    size: 158,
    lines: 9,
    chars: 158,
    start_line: 177,
    end_line: 189,
    actual_lines: 9,
    actual_size: 158,
    markers_paired: true,
    start_marker_detected: true,
    verification_status: 'matched',
    source_frame_ids: ['part1_f2'],
  },
  {
    file_number: 5,
    path: 'DIXUI/.vscode/launch.json',
    normalized_path: 'DIXUI/.vscode/launch.json',
    dir_path: 'DIXUI/.vscode',
    short_name: 'launch.json',
    type: '.json',
    size: 603,
    lines: 19,
    chars: 603,
    start_line: 195,
    end_line: 217,
    actual_lines: 19,
    actual_size: 603,
    markers_paired: true,
    start_marker_detected: true,
    verification_status: 'matched',
    source_frame_ids: ['part1_f2'],
  },
  {
    file_number: 6,
    path: 'DIXUI/pipelines/buildAndRelease.yml',
    normalized_path: 'DIXUI/pipelines/buildAndRelease.yml',
    dir_path: 'DIXUI/pipelines',
    short_name: 'buildAndRelease.yml',
    type: '.yml',
    size: 1120,
    lines: 33,
    chars: 1120,
    start_line: 223,
    end_line: 260,
    actual_lines: 33,
    actual_size: 1120,
    markers_paired: true,
    start_marker_detected: true,
    verification_status: 'matched',
    source_frame_ids: ['part1_f3'],
  },
  {
    file_number: 7,
    path: 'DIXUI/pipelines/scripts/sendTeamsNotification.ps1',
    normalized_path: 'DIXUI/pipelines/scripts/sendTeamsNotification.ps1',
    dir_path: 'DIXUI/pipelines/scripts',
    short_name: 'sendTeamsNotification.ps1',
    type: '.ps1',
    size: 3480,
    lines: 95,
    chars: 3480,
    start_line: 266,
    end_line: 365,
    actual_lines: 95,
    actual_size: 3480,
    markers_paired: true,
    start_marker_detected: true,
    verification_status: 'matched',
    source_frame_ids: ['part1_f3'],
  },
];

const MOCK_MAP_FRAMES = Array.from({ length: 12 }, (_, idx) => {
  const pg = idx + 1;
  const topLine = idx === 0 ? 1 : idx * 24;
  const bottomLine = topLine + 25;
  return {
    page_index: pg,
    frame_id: `p0_map_dixui_pg${pg}`,
    filename: `p0_map_dixui_impact_map_md_pg${pg}.png`,
    file_size: 223700 - idx * 800,
    image_url: `/api/frames/p0_map_dixui_pg${pg}/image`,
    thumbnail_url: `/api/frames/p0_map_dixui_pg${pg}/thumbnail`,
    top_line: topLine,
    safe_bottom_line: bottomLine,
    bottom_line: bottomLine,
    lines_count: 26,
    has_codescan_map_start: pg === 1,
    has_codescan_map_end: pg === 12,
    captured_at: '2026-12-28T12:00:00Z',
    exists: true,
  };
});

const MOCK_OCR_LINES = [
  { line_number: 1, text: '# DIXUI (Bundle Map)', frame_id: 'p0_map_dixui_pg1', page_index: 1 },
  { line_number: 6, text: '<!-- CODESCAN_MAP_START -->', frame_id: 'p0_map_dixui_pg1', page_index: 1 },
  { line_number: 7, text: '```json', frame_id: 'p0_map_dixui_pg1', page_index: 1 },
  { line_number: 8, text: '{', frame_id: 'p0_map_dixui_pg1', page_index: 1 },
  { line_number: 9, text: '  "schemaVersion": "1.0",', frame_id: 'p0_map_dixui_pg1', page_index: 1 },
  { line_number: 10, text: '  "projectName": "DIXUI",', frame_id: 'p0_map_dixui_pg1', page_index: 1 },
  { line_number: 25, text: '  "totalParts": 8,', frame_id: 'p0_map_dixui_pg2', page_index: 2 },
  { line_number: 28, text: '  "totalProjectFiles": 435,', frame_id: 'p0_map_dixui_pg2', page_index: 2 },
  { line_number: 52, text: '  "fileName": "DIXUI_impact_part1.md",', frame_id: 'p0_map_dixui_pg3', page_index: 3 },
  { line_number: 76, text: '  "path": "DIXUI/.storybook/fonts.d.ts",', frame_id: 'p0_map_dixui_pg4', page_index: 4 },
  { line_number: 100, text: '  "path": "DIXUI/.vscode/launch.json",', frame_id: 'p0_map_dixui_pg5', page_index: 5 },
  { line_number: 270, text: '<!-- CODESCAN_MAP_END -->', frame_id: 'p0_map_dixui_pg12', page_index: 12 },
];

const MOCK_AUDIT = {
  passed: true,
  integrity_pct: 100,
  checks_passed: 8,
  checks_total: 8,
  coverage_pct: 100.0,
  total_expected_lines: 5465,
  captured_unique_lines: 5465,
  gap_count: 0,
  missing_lines_count: 0,
  missing_line_ranges: [],
  discrepancies: [],
  warnings: [],
  checks: [
    { id: 'eof_match', label: 'EOF Calibration Match', passed: true, detail: 'L5,465 == L5,465 (Offline✔)', severity: 'ok' },
    { id: 'zero_gaps', label: 'Zero Line Gaps', passed: true, detail: '0 missing lines across 12 pages', severity: 'ok' },
    { id: 'start_end_markers', label: 'MAP START/END Markers', passed: true, detail: 'CODESCAN_MAP_START..END paired', severity: 'ok' },
    { id: 'strict_json', label: 'Strict JSON Schema', passed: true, detail: 'Valid JSON parsed cleanly', severity: 'ok' },
    { id: 'parts_sum', label: 'Parts Count Checksum', passed: true, detail: '8 parts verified', severity: 'ok' },
    { id: 'files_sum', label: 'Files Count Checksum', passed: true, detail: '435 files verified', severity: 'ok' },
    { id: 'lines_sum', label: 'Total Lines Checksum', passed: true, detail: '128,821 lines verified', severity: 'ok' },
    { id: 'bytes_sum', label: 'Total Size Checksum', passed: true, detail: '5.36 MB verified', severity: 'ok' },
  ],
};

const MOCK_MAP_ARTIFACT = {
  status: 'ok',
  found: true,
  bundle_id: BUNDLE_ID,
  bundle_name: BUNDLE_NAME,
  map_file_name: MAP_FILE,
  map_files: [MAP_FILE],
  parse_mode: 'strict_json',
  ocr_lines_source: 'captured_ocr',
  stop_gate_triggered: true,
  map_start_line: 6,
  map_end_line: 5465,
  map_eof_total_lines: 5465,
  offline_overlay_detected: true,
  gap_count: 0,
  missing_lines_count: 0,
  pre_ocr_gate_passed: true,
  map_size_bytes: 171008,
  map_size_kb: 167.0,
  audit: MOCK_AUDIT,
  totals: {
    total_parts: 8,
    total_project_files: 435,
    total_lines: 128821,
    total_chars: 5617590,
    total_size_bytes: 5617590,
    total_size_kb: 5485.9,
    map_frames_captured: MOCK_MAP_FRAMES.length,
    stitched_lines_count: 5465,
  },
  map_frames: MOCK_MAP_FRAMES,
  ocr_map_lines: MOCK_OCR_LINES,
  stitched_markdown: MOCK_OCR_LINES.map((l) => l.text).join('\n'),
  recreated_map_json: {
    schemaVersion: '1.0',
    projectName: 'DIXUI',
    totalParts: 8,
    totalProjectFiles: 435,
    totalLines: 128821,
    parts: [{ partIndex: 1, fileName: 'DIXUI_impact_part1.md', filesInPart: 57 }],
  },
  parts: [{ part_number: 1, file_name: 'DIXUI_impact_part1.md', files_in_part: 57 }],
};

const MOCK_MAP_SUMMARY = {
  bundle_id: BUNDLE_ID,
  bundle_name: BUNDLE_NAME,
  map_file_name: MAP_FILE,
  parse_mode: 'strict_json',
  stop_gate_triggered: true,
  map_start_line: 6,
  map_end_line: 5465,
  map_eof_total_lines: 5465,
  offline_overlay_detected: true,
  gap_count: 0,
  missing_lines_count: 0,
  pre_ocr_gate_passed: true,
  map_size_bytes: 171008,
  map_size_kb: 167.0,
  map_frames_captured: MOCK_MAP_FRAMES.length,
  stitched_lines_count: 5465,
  total_parts: 8,
  total_project_files: 435,
  total_lines: 128821,
  total_size_bytes: 5617590,
  audit: MOCK_AUDIT,
};

test.describe('Map Redesign, Left OCR Slide-Out Drawer & Nested Part Folder Tree', () => {
  test('verifies all 6 layout/refactor requirements end-to-end', async ({ page }) => {
    const consoleErrors: string[] = [];
    page.on('pageerror', (err) => consoleErrors.push(`pageerror: ${err.message}`));
    page.on('console', (msg) => {
      if (msg.type() === 'error') consoleErrors.push(`console.error: ${msg.text()}`);
    });

    let reocrCalled = 0;

    await page.routeWebSocket('**/ws*', (ws) => {
      ws.onMessage(() => {});
    });

    await page.route('**/api/**', async (route) => {
      const url = route.request().url();
      const method = route.request().method();

      if (url.includes('/api/frames/') && (url.includes('/image') || url.includes('/thumbnail'))) {
        await route.fulfill({ status: 200, contentType: 'image/png', body: TINY_PNG });
        return;
      }

      if (url.includes('/api/projects/bundle/') && url.includes('/map/reocr') && method === 'POST') {
        reocrCalled += 1;
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            status: 'ok',
            artifact: MOCK_MAP_ARTIFACT,
            reocr: {
              frames_scanned: MOCK_MAP_FRAMES.length,
              unique_lines_stitched: 5465,
              duplicates_removed: 0,
              audit: MOCK_AUDIT,
            },
          }),
        });
        return;
      }

      if (url.includes('/api/projects/bundle/') && url.includes('/map')) {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify(MOCK_MAP_ARTIFACT),
        });
        return;
      }

      if (url.includes('/api/projects/bundle-maps')) {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({ status: 'ok', bundle_maps: { [BUNDLE_ID]: MOCK_MAP_SUMMARY } }),
        });
        return;
      }

      if (url.includes('/api/health')) {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({ status: 'ok', active_project_id: PART1_ID, db_ready: true }),
        });
        return;
      }

      if (url.includes('/api/sessions')) {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            status: 'ok',
            active_session_id: 'default',
            sessions: [
              {
                session_id: 'default',
                name: 'Capture',
                role: 'capturing',
                is_active: true,
                projects: [{ project_id: PART1_ID, name: 'DIXUI_impact_part1.md', bundle_name: BUNDLE_NAME }],
              },
            ],
          }),
        });
        return;
      }

      if (url.includes('/api/projects')) {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify([
            {
              id: PART1_ID,
              name: 'DIXUI_impact_part1.md',
              part_file_name: 'DIXUI_impact_part1.md',
              bundle_id: BUNDLE_ID,
              bundle_name: BUNDLE_NAME,
              part_number: 1,
              total_parts: 8,
              is_active: true,
              status: 'completed',
              frame_count: 3,
              line_count: 365,
              total_lines: 365,
              declared_lines: 9959,
              declared_chars: 328400,
              files_in_part: PART1_FILES.length,
              part_size_kb: 320.7,
              codescan_index: PART1_FILES,
              codescan_index_summary: { total: PART1_FILES.length, matched: 6, mismatch: 1, partial: 0, pending: 0 },
            },
          ]),
        });
        return;
      }

      if (url.includes('/api/frames')) {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify([
            { frame_id: 'part1_f1', filename: 'part1_f1.png', page_index: 1, top_line: 1, bottom_line: 45, status: 'verified', extracted_line_count: 45, created_at: '2026-12-28T12:00:00Z' },
            { frame_id: 'part1_f2', filename: 'part1_f2.png', page_index: 2, top_line: 46, bottom_line: 220, status: 'verified', extracted_line_count: 175, created_at: '2026-12-28T12:00:05Z' },
            { frame_id: 'part1_f3', filename: 'part1_f3.png', page_index: 3, top_line: 221, bottom_line: 365, status: 'verified', extracted_line_count: 145, created_at: '2026-12-28T12:00:10Z' },
          ]),
        });
        return;
      }

      if (url.includes('/api/document')) {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({ total_lines: 365, issue_count: 0, min_line: 1, max_line: 365, lines: [] }),
        });
        return;
      }

      if (url.includes('/api/dag/status')) {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            status: 'ok',
            capture_loop_running: false,
            running_groups: [],
            dag: { nodes: {}, groups: {} },
          }),
        });
        return;
      }

      if (url.includes('/api/dag/multipart/status')) {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            status: 'ok',
            multipart_state: {
              auto_chain_enabled: true,
              is_multipart: true,
              bundle_id: BUNDLE_ID,
              bundle_name: BUNDLE_NAME,
              base_prefix: BUNDLE_NAME,
              map_file_name: MAP_FILE,
              current_part: 1,
              total_parts: 8,
              bundle_map_summary: MOCK_MAP_SUMMARY,
              predetermined_parts: [],
            },
          }),
        });
        return;
      }

      if (url.includes('/api/device/info') || url.includes('/api/devices')) {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({ connected: false, devices: [], active_serial: '' }),
        });
        return;
      }

      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ status: 'ok' }),
      });
    });

    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto('/', { waitUntil: 'domcontentloaded' });
    await page.evaluate(() => {
      localStorage.removeItem('rehydrate_simultaneous_panes_v1');
      localStorage.removeItem('rehydrate_explorer_tree_v1');
    });
    await page.reload({ waitUntil: 'domcontentloaded' });
    await expect(page.getByTestId('simultaneous-workbench')).toBeVisible({ timeout: 10000 });

    // Ensure the DIXUI_impact bundle card is expanded
    const bundleCard = page.getByTestId('project-bundle-card').first();
    await expect(bundleCard).toBeVisible({ timeout: 10000 });
    if (!(await bundleCard.getByTestId('bundle-map-card').isVisible().catch(() => false))) {
      await bundleCard.getByTestId('bundle-toggle-parts-btn').click();
    }

    // -------------------------------------------------------------------------
    // REQUIREMENT 1 (Pink Box): Map button removed from top center navbar & placed on project Map icon area
    // -------------------------------------------------------------------------
    await expect(page.getByTestId('pane-toggle-bundle_map')).toHaveCount(0);
    const projectMapBtn = bundleCard.getByTestId('project-map-toggle-btn');
    await expect(projectMapBtn).toBeVisible();
    await expect(projectMapBtn).toContainText('MAP');

    // -------------------------------------------------------------------------
    // REQUIREMENT 2 (Red Box): Consolidated Map Chip displays parse mode, END/EOF, Gaps:0, Audit 8/8 & actions
    // -------------------------------------------------------------------------
    const mapCard = bundleCard.getByTestId('bundle-map-card');
    await expect(mapCard).toContainText(MAP_FILE);
    await expect(mapCard.getByTestId('sidebar-map-parse-mode')).toContainText('strict_json');
    await expect(mapCard.getByTestId('sidebar-map-stopgate')).toContainText('END L5,465');
    await expect(mapCard.getByTestId('sidebar-map-eof-tag')).toContainText('EOF L5,465');
    await expect(mapCard.getByTestId('sidebar-map-gap-badge')).toContainText('Gaps: 0');
    await expect(mapCard.getByTestId('sidebar-map-audit-badge')).toContainText('AUDIT 8/8');

    // Expand inline 8-check Audit matrix inside the Map Chip
    await mapCard.getByTestId('sidebar-map-audit-badge').click();
    const auditPanel = mapCard.getByTestId('sidebar-map-audit-panel');
    await expect(auditPanel).toBeVisible();
    await expect(auditPanel.getByTestId('sidebar-map-audit-check-eof_match')).toBeVisible();
    await expect(auditPanel.getByTestId('sidebar-map-audit-check-bytes_sum')).toBeVisible();

    // Verify consolidated actions bar & Re-OCR button wired properly
    await expect(mapCard.getByTestId('sidebar-map-copy-json-btn')).toBeVisible();
    await expect(mapCard.getByTestId('sidebar-map-dl-json-btn')).toBeVisible();
    await expect(mapCard.getByTestId('sidebar-map-dl-md-btn')).toBeVisible();
    await expect(mapCard.getByTestId('sidebar-map-refresh-btn')).toBeVisible();
    await mapCard.getByTestId('sidebar-map-reocr-btn').click();
    await expect.poll(() => reocrCalled).toBe(1);
    await expect(mapCard.getByTestId('sidebar-map-reocr-note')).toBeVisible();
    // Collapse audit panel for cleaner screenshot next
    await mapCard.getByTestId('sidebar-map-audit-badge').click();

    // -------------------------------------------------------------------------
    // REQUIREMENT 5 + 3 (Nested `map.json` File Card + Yellow Box Full Map Image Captures Navigator)
    // -------------------------------------------------------------------------
    const mapJsonCard = bundleCard.getByTestId('sidebar-map-json-file-card');
    await expect(mapJsonCard).toBeVisible();
    await expect(mapJsonCard.getByTestId('sidebar-map-json-filename')).toHaveText('map.json');
    await expect(mapJsonCard.getByTestId('sidebar-map-json-raw-btn')).toBeVisible();

    // Expand images nested hierarchically under `map.json`
    const mapJsonFramesToggle = mapJsonCard.getByTestId('map-json-frames-toggle-btn');
    await expect(mapJsonFramesToggle).toContainText('12');
    await mapJsonFramesToggle.click();

    const capturesHierarchy = mapJsonCard.getByTestId('map-json-captures-hierarchy');
    await expect(capturesHierarchy).toBeVisible();
    const capturesNav = capturesHierarchy.getByTestId('sidebar-map-captures-navigator');
    await expect(capturesNav).toBeVisible();
    await expect(capturesNav.getByTestId('sidebar-map-thumb-slider')).toBeVisible();
    await expect(capturesNav.getByTestId('sidebar-map-thumb-jump-input')).toBeVisible();
    await expect(capturesNav.getByTestId('sidebar-map-thumb-center-btn')).toBeVisible();
    await expect(capturesNav.getByTestId('sidebar-map-thumb-density-toggle')).toBeVisible();

    // Verify Compact/Thumb toggle works
    await capturesNav.getByTestId('sidebar-map-thumb-density-toggle').click();
    await expect(capturesNav.getByTestId('sidebar-map-thumb-density-toggle')).toContainText('Thumb');
    await capturesNav.getByTestId('sidebar-map-thumb-density-toggle').click();
    await expect(capturesNav.getByTestId('sidebar-map-thumb-density-toggle')).toContainText('Compact');

    // -------------------------------------------------------------------------
    // REQUIREMENT 4 (Green Box): Clicking a nested map image slides out Left Sidebar Map Image + OCR Stitched Drawer
    // -------------------------------------------------------------------------
    await expect(page.getByTestId('map-ocr-slideout-drawer')).toHaveCount(0);
    await capturesHierarchy.getByTestId('sidebar-map-frame-3').click();

    const mapDrawer = page.getByTestId('map-ocr-slideout-drawer');
    await expect(mapDrawer).toBeVisible();
    await expect(mapDrawer.getByTestId('map-drawer-page-pill')).toContainText('Pg 3/12');
    await expect(mapDrawer.getByTestId('map-drawer-image-pane')).toBeVisible();
    await expect(mapDrawer.getByTestId('map-drawer-active-image')).toBeVisible();
    await expect(mapDrawer.getByTestId('map-drawer-ocr-pane')).toBeVisible();
    await expect(mapDrawer.getByTestId('map-drawer-ocr-lines')).toContainText('DIXUI_impact_part1.md');

    // Confirm drawer slides out cleanly adjacent to the Explorer sidebar (never covers Explorer!)
    const explorerBox = (await page.getByTestId('capture-pane-1-explorer').boundingBox())!;
    const drawerBox = (await mapDrawer.boundingBox())!;
    expect(drawerBox.x, 'Map slide-out drawer must emerge from the right edge of Explorer').toBeGreaterThanOrEqual(
      explorerBox.x + explorerBox.width - 2
    );

    // Jump via Pg#/L# input inside Explorer's nested map.json captures navigator -> syncs drawer to Pg 4!
    await capturesNav.getByTestId('sidebar-map-thumb-jump-input').fill('L76');
    await capturesNav.getByTestId('sidebar-map-thumb-jump-btn').click();
    await expect(mapDrawer.getByTestId('map-drawer-page-pill')).toContainText('Pg 4/12');
    await expect(capturesNav.getByTestId('sidebar-map-thumb-position')).toContainText('Pg 4/12');

    // Test "Pg N only" filter inside OCR drawer
    await mapDrawer.getByTestId('map-drawer-only-active-page').check();
    await expect(mapDrawer.getByTestId('map-drawer-ocr-row')).toHaveCount(1);
    await expect(mapDrawer.getByTestId('map-drawer-ocr-row').first()).toContainText('DIXUI/.storybook/fonts.d.ts');
    await mapDrawer.getByTestId('map-drawer-only-active-page').uncheck();

    // Clicking an OCR line from Pg 5 syncs the selected image back to Pg 5
    await mapDrawer.locator('[data-testid="map-drawer-ocr-row"][data-line-number="100"]').click();
    await expect(mapDrawer.getByTestId('map-drawer-page-pill')).toContainText('Pg 5/12');

    // Capture screenshot with Consolidated Map Chip + Nested map.json + Captures + Left Slide-Out Map OCR Drawer open!
    await page.screenshot({ path: path.join(SCRATCH_DIR, 'map_redesign_slideout_drawer_1440.png') });

    // Test Raw map.json view inside drawer + Maximize/Restore + Close via pink MAP toggle button
    await mapDrawer.getByTestId('map-drawer-mode-image-json').click();
    await expect(mapDrawer.getByTestId('map-drawer-raw-json')).toContainText('"projectName": "DIXUI"');

    await mapDrawer.getByTestId('map-drawer-maximize-btn').click();
    await expect(mapDrawer).toHaveAttribute('data-maximized', 'true');
    const maxDrawerBox = (await mapDrawer.boundingBox())!;
    expect(maxDrawerBox.width).toBeGreaterThan(drawerBox.width + 100);
    await mapDrawer.getByTestId('map-drawer-maximize-btn').click();
    await expect(mapDrawer).toHaveAttribute('data-maximized', 'false');

    // Pink-box MAP toggle button closes the drawer cleanly
    await projectMapBtn.click();
    await expect(page.getByTestId('map-ocr-slideout-drawer')).toHaveCount(0);

    // Collapse map.json images so we have clean visibility of Part 1's nested folder tree
    await mapJsonFramesToggle.click();

    // -------------------------------------------------------------------------
    // REQUIREMENT 6 (Blue Box): Bundle Part Files Render as True Nested Hierarchical Folder Tree
    // -------------------------------------------------------------------------
    const part1Card = bundleCard.locator('[data-testid="bundle-part-card"][data-part-number="1"]');
    await expect(part1Card).toBeVisible();
    const part1Chevron = part1Card.getByTestId('part-files-chevron');
    if ((await part1Chevron.getAttribute('data-expanded')) !== 'true') {
      await part1Chevron.click();
    }

    const folderTree = part1Card.getByTestId('part-folder-tree-1');
    await expect(folderTree).toBeVisible();

    // Verify true nested hierarchy: DIXUI -> .storybook, .vscode, pipelines -> scripts
    const dixuiFolder = folderTree.locator('[data-testid="codescan-folder-node"][data-folder-path="DIXUI"]');
    const storybookFolder = dixuiFolder.locator('[data-testid="codescan-folder-node"][data-folder-path="DIXUI/.storybook"]');
    const vscodeFolder = dixuiFolder.locator('[data-testid="codescan-folder-node"][data-folder-path="DIXUI/.vscode"]');
    const pipelinesFolder = dixuiFolder.locator('[data-testid="codescan-folder-node"][data-folder-path="DIXUI/pipelines"]');
    const scriptsFolder = pipelinesFolder.locator('[data-testid="codescan-folder-node"][data-folder-path="DIXUI/pipelines/scripts"]');

    await expect(dixuiFolder).toBeVisible();
    await expect(storybookFolder).toBeVisible();
    await expect(vscodeFolder).toBeVisible();
    await expect(pipelinesFolder).toBeVisible();
    await expect(scriptsFolder).toBeVisible();

    // Verify files live inside their exact nested parent folders
    await expect(storybookFolder.locator('[data-testid="codescan-file-chip"][data-normalized-path="DIXUI/.storybook/fonts.d.ts"]')).toBeVisible();
    await expect(storybookFolder.locator('[data-testid="codescan-file-chip"][data-normalized-path="DIXUI/.storybook/main.js"]')).toBeVisible();
    await expect(vscodeFolder.locator('[data-testid="codescan-file-chip"][data-normalized-path="DIXUI/.vscode/launch.json"]')).toBeVisible();
    await expect(scriptsFolder.locator('[data-testid="codescan-file-chip"][data-normalized-path="DIXUI/pipelines/scripts/sendTeamsNotification.ps1"]')).toBeVisible();

    // Verify ZERO redundant inline `.sidebar-map-file-dir` directory comments after filenames!
    await expect(folderTree.locator('.sidebar-map-file-dir')).toHaveCount(0);

    // Verify nested file frames toggle still works inside the hierarchical tree
    const mainJsChip = storybookFolder.locator('[data-testid="codescan-file-chip"][data-normalized-path="DIXUI/.storybook/main.js"]');
    await mainJsChip.getByTestId('file-frames-toggle-btn').click();
    await expect(mainJsChip.getByTestId('file-nested-frames-list')).toBeVisible();

    // Capture screenshot of the nested hierarchical folder tree in Part 1!
    await page.screenshot({ path: path.join(SCRATCH_DIR, 'part_nested_folder_tree_1440.png') });

    // Verify collapsing `.storybook` hides its files and persists across reload!
    await storybookFolder.getByTestId('codescan-folder-toggle-btn').first().click();
    await expect(storybookFolder).toHaveAttribute('data-expanded', 'false');
    await expect(storybookFolder.locator('[data-testid="codescan-file-chip"]')).toHaveCount(0);

    // Typing a filter query auto-expands matching collapsed folders!
    const filterInput = part1Card.getByTestId('part-files-filter-input-1');
    await filterInput.fill('fonts.d.ts');
    await expect(storybookFolder.locator('[data-testid="codescan-file-chip"][data-normalized-path="DIXUI/.storybook/fonts.d.ts"]')).toBeVisible();
    await filterInput.fill('');
    await expect(storybookFolder).toHaveAttribute('data-expanded', 'false');

    // Reload and verify `.storybook` stayed collapsed!
    await page.reload({ waitUntil: 'domcontentloaded' });
    await expect(page.getByTestId('simultaneous-workbench')).toBeVisible({ timeout: 10000 });
    const reloadedBundle = page.getByTestId('project-bundle-card').first();
    await expect(reloadedBundle).toBeVisible({ timeout: 10000 });
    if (!(await reloadedBundle.getByTestId('bundle-map-card').isVisible().catch(() => false))) {
      await reloadedBundle.getByTestId('bundle-toggle-parts-btn').click();
    }
    const reloadedPart1 = reloadedBundle.locator('[data-testid="bundle-part-card"][data-part-number="1"]');
    if ((await reloadedPart1.getByTestId('part-files-chevron').getAttribute('data-expanded')) !== 'true') {
      await reloadedPart1.getByTestId('part-files-chevron').click();
    }
    await expect(
      reloadedPart1.locator('[data-testid="codescan-folder-node"][data-folder-path="DIXUI/.storybook"]')
    ).toHaveAttribute('data-expanded', 'false');

    const fatalErrors = consoleErrors.filter(
      (e) => !e.includes('ERR_FAILED') && !e.includes('Failed to load resource') && !e.includes('WebSocket')
    );
    expect(fatalErrors, `Unexpected runtime errors: ${fatalErrors.join('\n')}`).toEqual([]);
  });
});
