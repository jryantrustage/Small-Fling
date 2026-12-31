import { test, expect } from '@playwright/test';

const TINY_PNG = Buffer.from(
  'iVBORw0KGgoAAAANSUhEUgAAAAgAAAAFCAIAAAD38zoCAAAAH0lEQVR42mP8z8BQz0AEYBxVMLqAiYGJgRFOIxAAADqIAQ3l+20NAAAAAElFTkSuQmCC',
  'base64'
);

const BUNDLE_ID = 'bundle_commonui_dev';
const BUNDLE_NAME = 'CommonUI_develop';
const MAP_FILE = 'CommonUI_develop_map.md';
const PART1_ID = 'proj_commonui_part1';
const PART2_ID = 'proj_commonui_part2';

const PART1_FILES = [
  {
    file_number: 1,
    path: 'server/slicer/correlator/crossProjectCorrelator.ts',
    normalized_path: 'server/slicer/correlator/crossProjectCorrelator.ts',
    dir_path: 'server/slicer/correlator',
    short_name: 'crossProjectCorrelator.ts',
    type: '.ts',
    size: 51200,
    lines: 1162,
    chars: 51200,
    start_line: 3,
    end_line: 1168,
    markers_paired: true,
    start_marker_detected: true,
    verification_status: 'matched',
    source_frame_ids: ['p1_f1', 'p1_f2', 'p1_f3'],
  },
  {
    file_number: 2,
    path: 'server/slicer/correlator/types.ts',
    normalized_path: 'server/slicer/correlator/types.ts',
    dir_path: 'server/slicer/correlator',
    short_name: 'types.ts',
    type: '.ts',
    size: 10240,
    lines: 418,
    chars: 10240,
    start_line: 1200,
    end_line: 1620,
    markers_paired: false,
    start_marker_detected: false,
    verification_status: 'pending',
    source_frame_ids: [],
  },
];

const PART2_FILES = [
  {
    file_number: 1,
    path: 'src/components/Button.tsx',
    normalized_path: 'src/components/Button.tsx',
    dir_path: 'src/components',
    short_name: 'Button.tsx',
    type: '.tsx',
    size: 4200,
    lines: 140,
    chars: 4200,
    start_line: 5,
    end_line: 148,
    markers_paired: true,
    start_marker_detected: true,
    verification_status: 'matched',
    source_frame_ids: ['p2_f1', 'p2_f2'],
  },
];

const PART1_FRAMES = [
  {
    frame_id: 'p1_f1',
    filename: 'p1_correlator_pg1.png',
    page_index: 1,
    top_line: 1,
    bottom_line: 40,
    file_size: 184200,
    status: 'verified',
    extracted_line_count: 40,
    created_at: '2026-12-30T10:00:00Z',
  },
  {
    frame_id: 'p1_f2',
    filename: 'p1_correlator_pg2.png',
    page_index: 2,
    top_line: 41,
    bottom_line: 80,
    file_size: 179100,
    status: 'verified',
    extracted_line_count: 40,
    created_at: '2026-12-30T10:00:05Z',
  },
  {
    frame_id: 'p1_f3',
    filename: 'p1_correlator_pg3.png',
    page_index: 3,
    top_line: 81,
    bottom_line: 120,
    file_size: 175600,
    status: 'captured_pending_ocr',
    extracted_line_count: 0,
    created_at: '2026-12-30T10:00:10Z',
  },
];

const PART2_FRAMES = [
  {
    frame_id: 'p2_f1',
    filename: 'p2_button_pg1.png',
    page_index: 1,
    top_line: 1,
    bottom_line: 75,
    file_size: 162400,
    status: 'verified',
    extracted_line_count: 75,
    created_at: '2026-12-30T10:05:00Z',
  },
  {
    frame_id: 'p2_f2',
    filename: 'p2_button_pg2.png',
    page_index: 2,
    top_line: 76,
    bottom_line: 150,
    file_size: 158900,
    status: 'verified',
    extracted_line_count: 75,
    created_at: '2026-12-30T10:05:05Z',
  },
];

const INSPECT_BY_FRAME: Record<string, any> = {
  p1_f1: {
    status: 'success',
    image_id: 'p1_f1',
    project_id: PART1_ID,
    page_index: 1,
    image_name: 'p1_correlator_pg1.png',
    image_url: '/api/frames/p1_f1/image',
    image_width: 1920,
    image_height: 1080,
    top_line: 1,
    bottom_line: 40,
    model_used: 'MiniCPM-V + RapidOCR',
    lines: [
      { line_number: 1, gutter_number: 1, text: '# Part 1 Header', status: 'verified' },
      { line_number: 3, gutter_number: 3, text: '<!-- CODESCAN_FILE_START path="server/slicer/correlator/crossProjectCorrelator.ts" -->', status: 'verified' },
      { line_number: 4, gutter_number: 4, text: 'export function correlateProjects(a: string, b: string) {', status: 'verified' },
      { line_number: 5, gutter_number: 5, text: '  return `${a}::${b}`;', status: 'verified' },
    ],
    bounding_boxes: {
      code_boxes: {
        '1': { x: 94, y: 280, width: 1600, height: 24 },
        '3': { x: 94, y: 310, width: 1600, height: 24 },
        '4': { x: 94, y: 340, width: 1600, height: 24 },
        '5': { x: 94, y: 370, width: 1600, height: 24 },
      },
    },
  },
  p1_f2: {
    status: 'success',
    image_id: 'p1_f2',
    project_id: PART1_ID,
    page_index: 2,
    image_name: 'p1_correlator_pg2.png',
    image_url: '/api/frames/p1_f2/image',
    image_width: 1920,
    image_height: 1080,
    top_line: 41,
    bottom_line: 80,
    model_used: 'MiniCPM-V + RapidOCR',
    lines: [
      { line_number: 41, gutter_number: 41, text: '  const correlationScore = computeSimilarity(left, right);', status: 'verified' },
      { line_number: 42, gutter_number: 42, text: '  return { matched: correlationScore > 0.9 };', status: 'verified' },
    ],
    bounding_boxes: { code_boxes: {} },
  },
  p1_f3: {
    status: 'success',
    pending_ocr: true,
    image_id: 'p1_f3',
    project_id: PART1_ID,
    page_index: 3,
    image_name: 'p1_correlator_pg3.png',
    image_url: '/api/frames/p1_f3/image',
    image_width: 1920,
    image_height: 1080,
    top_line: 81,
    bottom_line: 120,
    model_used: 'Pending G4 OCR',
    lines: [],
    bounding_boxes: {},
  },
  p2_f1: {
    status: 'success',
    image_id: 'p2_f1',
    project_id: PART2_ID,
    page_index: 1,
    is_cross_part: true,
    image_name: 'p2_button_pg1.png',
    image_url: '/api/frames/p2_f1/image',
    image_width: 1920,
    image_height: 1080,
    top_line: 1,
    bottom_line: 75,
    model_used: 'MiniCPM-V + RapidOCR',
    lines: [
      { line_number: 5, gutter_number: 5, text: 'export const Button: React.FC = () => <button>Click</button>;', status: 'verified' },
    ],
    bounding_boxes: { code_boxes: {} },
  },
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
  map_start_line: 1,
  map_end_line: 100,
  map_eof_total_lines: 100,
  gap_count: 0,
  missing_lines_count: 0,
  pre_ocr_gate_passed: true,
  totals: { total_parts: 2, total_project_files: 3, total_lines: 1720, map_frames_captured: 1, stitched_lines_count: 2 },
  map_frames: [
    {
      page_index: 1,
      frame_id: 'map_pg1',
      filename: 'map_pg1.png',
      file_size: 120000,
      image_url: '/api/frames/map_pg1/image',
      thumbnail_url: '/api/frames/map_pg1/thumbnail',
      top_line: 1,
      bottom_line: 30,
      lines_count: 30,
      has_codescan_map_start: true,
      has_codescan_map_end: true,
      exists: true,
    },
  ],
  ocr_map_lines: [{ line_number: 1, text: '# CommonUI_develop_map.md', frame_id: 'map_pg1', page_index: 1 }],
  recreated_map_json: { projectName: 'CommonUI', totalParts: 2 },
  parts: [
    { part_number: 1, file_name: 'CommonUI_develop_part1.md', files_in_part: 2 },
    { part_number: 2, file_name: 'CommonUI_develop_part2.md', files_in_part: 1 },
  ],
};

test.describe('Part File Camera Images Link & OCR Inspector Slide-Out Drawer', () => {
  test('expands nested images under part files, opens slide-out Image + OCR Inspector, and supports non-active parts read-only', async ({ page }) => {
    const consoleErrors: string[] = [];
    page.on('pageerror', (err) => consoleErrors.push(`pageerror: ${err.message}`));
    page.on('console', (msg) => {
      if (msg.type() === 'error') consoleErrors.push(`console.error: ${msg.text()}`);
    });

    let part2ReadonlyFramesFetched = 0;
    let projectSwitchCalls = 0;

    await page.routeWebSocket('**/ws*', (ws) => {
      ws.onMessage(() => {});
    });

    await page.route('**/api/**', async (route) => {
      const url = route.request().url();
      const parsed = new URL(url);
      const pathname = parsed.pathname;

      if (pathname.includes('/api/frames/') && (pathname.endsWith('/image') || pathname.endsWith('/thumbnail'))) {
        await route.fulfill({ status: 200, contentType: 'image/png', body: TINY_PNG });
        return;
      }

      if (pathname === '/api/ocr/inspect') {
        const imgId = parsed.searchParams.get('image_id') || 'p1_f1';
        const rescan = parsed.searchParams.get('rescan') === 'true';
        const basePayload = INSPECT_BY_FRAME[imgId] || INSPECT_BY_FRAME.p1_f1;
        if (imgId === 'p1_f3' && rescan) {
          await route.fulfill({
            status: 200,
            contentType: 'application/json',
            body: JSON.stringify({
              ...basePayload,
              pending_ocr: false,
              model_used: 'RapidOCR (Rescanned)',
              lines: [{ line_number: 81, gutter_number: 81, text: 'export const RESCANNED_LINE = true;', status: 'verified' }],
            }),
          });
          return;
        }
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify(basePayload),
        });
        return;
      }

      if (pathname === '/api/frames') {
        const reqPid = parsed.searchParams.get('project_id');
        if (reqPid === PART2_ID) {
          part2ReadonlyFramesFetched += 1;
          await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(PART2_FRAMES) });
          return;
        }
        await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(PART1_FRAMES) });
        return;
      }

      if (pathname.includes('/api/projects/') && pathname.endsWith('/activate')) {
        projectSwitchCalls += 1;
        await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ status: 'ok' }) });
        return;
      }

      if (pathname.includes('/api/projects/bundle/') && pathname.endsWith('/map')) {
        await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(MOCK_MAP_ARTIFACT) });
        return;
      }

      if (pathname === '/api/projects/bundle-maps') {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            status: 'ok',
            bundle_maps: {
              [BUNDLE_ID]: {
                bundle_id: BUNDLE_ID,
                bundle_name: BUNDLE_NAME,
                map_file_name: MAP_FILE,
                total_parts: 2,
                total_project_files: 3,
                total_lines: 1720,
                map_frames_captured: 1,
                stitched_lines_count: 2,
                parse_mode: 'strict_json',
                stop_gate_triggered: true,
                map_eof_total_lines: 100,
                gap_count: 0,
              },
            },
          }),
        });
        return;
      }

      if (pathname === '/api/projects') {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify([
            {
              id: PART1_ID,
              name: 'CommonUI_develop_part1.md',
              part_file_name: 'CommonUI_develop_part1.md',
              bundle_id: BUNDLE_ID,
              bundle_name: BUNDLE_NAME,
              part_number: 1,
              total_parts: 2,
              is_active: true,
              status: 'active',
              frame_count: PART1_FRAMES.length,
              line_count: 120,
              total_lines: 120,
              declared_lines: 1580,
              files_in_part: PART1_FILES.length,
              codescan_index: PART1_FILES,
            },
            {
              id: PART2_ID,
              name: 'CommonUI_develop_part2.md',
              part_file_name: 'CommonUI_develop_part2.md',
              bundle_id: BUNDLE_ID,
              bundle_name: BUNDLE_NAME,
              part_number: 2,
              total_parts: 2,
              is_active: false,
              status: 'completed',
              frame_count: PART2_FRAMES.length,
              line_count: 150,
              total_lines: 150,
              declared_lines: 140,
              files_in_part: PART2_FILES.length,
              codescan_index: PART2_FILES,
            },
          ]),
        });
        return;
      }

      if (pathname === '/api/health') {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({ status: 'ok', active_project_id: PART1_ID, db_ready: true }),
        });
        return;
      }

      if (pathname === '/api/document') {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({ total_lines: 120, issue_count: 0, min_line: 1, max_line: 120, lines: [] }),
        });
        return;
      }

      if (pathname === '/api/dag/status') {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({ status: 'ok', capture_loop_running: false, running_groups: [], dag: { nodes: {}, groups: {} } }),
        });
        return;
      }

      if (pathname === '/api/dag/multipart/status') {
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
              total_parts: 2,
            },
          }),
        });
        return;
      }

      await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ status: 'ok' }) });
    });

    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto('/', { waitUntil: 'domcontentloaded' });
    await page.evaluate(() => {
      localStorage.removeItem('rehydrate_simultaneous_panes_v1');
      localStorage.removeItem('rehydrate_explorer_tree_v1');
    });
    await page.reload({ waitUntil: 'domcontentloaded' });
    await expect(page.getByTestId('simultaneous-workbench')).toBeVisible({ timeout: 10000 });

    const bundleCard = page.getByTestId('project-bundle-card').first();
    await expect(bundleCard).toBeVisible({ timeout: 10000 });
    if (!(await bundleCard.getByTestId('bundle-map-card').isVisible().catch(() => false))) {
      await bundleCard.getByTestId('bundle-toggle-parts-btn').click();
    }

    // Expand Part 1 files
    const part1Card = bundleCard.locator('[data-testid="bundle-part-card"][data-part-number="1"]');
    await expect(part1Card).toBeVisible();
    const part1Chevron = part1Card.getByTestId('part-files-chevron');
    if ((await part1Chevron.getAttribute('data-expanded')) !== 'true') {
      await part1Chevron.click();
    }

    // 1. Both crossProjectCorrelator.ts (3 frames) AND types.ts (0 frames) display the camera toggle pill!
    const corrChip = part1Card.locator('[data-testid="codescan-file-chip"][data-normalized-path="server/slicer/correlator/crossProjectCorrelator.ts"]');
    const typesChip = part1Card.locator('[data-testid="codescan-file-chip"][data-normalized-path="server/slicer/correlator/types.ts"]');
    await expect(corrChip.getByTestId('file-frames-toggle-btn')).toBeVisible();
    await expect(corrChip.getByTestId('file-frames-toggle-btn')).toContainText('3');
    await expect(typesChip.getByTestId('file-frames-toggle-btn')).toBeVisible();
    await expect(typesChip.getByTestId('file-frames-toggle-btn')).toContainText('0');

    // Expanding 0-frame file shows clean empty state
    await typesChip.getByTestId('file-frames-toggle-btn').click();
    await expect(typesChip.getByTestId('file-captures-empty')).toContainText('types.ts');
    await typesChip.getByTestId('file-frames-toggle-btn').click();

    // 2. Expanding camera pill on crossProjectCorrelator.ts shows full map.json-style navigator + nested frames!
    await corrChip.getByTestId('file-frames-toggle-btn').click();
    const nestedList = corrChip.getByTestId('file-nested-frames-list');
    await expect(nestedList).toBeVisible();
    await expect(nestedList.getByTestId('file-captures-navigator')).toBeVisible();
    await expect(nestedList.getByTestId('file-thumb-slider')).toBeVisible();
    await expect(nestedList.getByTestId('file-thumb-jump-input')).toBeVisible();
    await expect(nestedList.getByTestId('file-thumb-center-btn')).toBeVisible();
    await expect(nestedList.getByTestId('file-thumb-density-toggle')).toBeVisible();
    await expect(nestedList.getByTestId('sidebar-nested-frame-item')).toHaveCount(3);

    // Compact / Thumb toggle works identically to map.json
    await nestedList.getByTestId('file-thumb-density-toggle').click();
    await expect(nestedList.getByTestId('file-thumb-density-toggle')).toContainText('Thumb');
    await nestedList.getByTestId('file-thumb-density-toggle').click();
    await expect(nestedList.getByTestId('file-thumb-density-toggle')).toContainText('Compact');

    // 3. Clicking Pg 1 nested image opens the left-anchored PartFrameOcrSlideoutDrawer beside Explorer!
    await expect(page.getByTestId('part-frame-ocr-slideout-drawer')).toHaveCount(0);
    await nestedList.locator('[data-testid="sidebar-nested-frame-item"][data-frame-id="p1_f1"]').click();

    const drawer = page.getByTestId('part-frame-ocr-slideout-drawer');
    await expect(drawer).toBeVisible();
    await expect(drawer.getByTestId('part-frame-drawer-title')).toContainText('crossProjectCorrelator.ts');
    await expect(drawer.getByTestId('part-frame-drawer-page-pill')).toContainText('Pg 1/3');
    await expect(drawer.getByTestId('part-frame-drawer-active-image')).toBeVisible();
    await expect(drawer.getByTestId('part-frame-drawer-ocr-pane')).toBeVisible();
    await expect(drawer.getByTestId('part-frame-drawer-ocr-lines')).toContainText('export function correlateProjects');

    // Verify drawer opens adjacent to Explorer (does not cover Explorer)
    const explorerBox = (await page.getByTestId('capture-pane-1-explorer').boundingBox())!;
    const drawerBox = (await drawer.boundingBox())!;
    expect(drawerBox.x).toBeGreaterThanOrEqual(explorerBox.x + explorerBox.width - 2);

    // Capture verification screenshot showing nested file captures + slide-out Image & OCR Inspector drawer
    await page.screenshot({
      path: 'C:/Users/aspfo/.gemini/antigravity/brain/afa1244b-7530-4a9a-8052-5f2487d273f6/scratch/part_file_ocr_drawer_1440.png',
    });

    // File range filter hides line 1 (outside L3..L1168)
    await expect(drawer.getByTestId('part-frame-drawer-ocr-row')).toHaveCount(4);
    await drawer.getByTestId('part-frame-drawer-file-only').check();
    await expect(drawer.getByTestId('part-frame-drawer-ocr-row')).toHaveCount(3);
    await drawer.getByTestId('part-frame-drawer-file-only').uncheck();

    // Jump via Pg# / L# inside sidebar nested navigator -> syncs drawer to Pg 2!
    await nestedList.getByTestId('file-thumb-jump-input').fill('L42');
    await nestedList.getByTestId('file-thumb-jump-btn').click();
    await expect(drawer.getByTestId('part-frame-drawer-page-pill')).toContainText('Pg 2/3');
    await expect(drawer.getByTestId('part-frame-drawer-ocr-lines')).toContainText('computeSimilarity');

    // Step to Pg 3 (pending OCR) -> shows OCR Pending state & Run OCR Now works!
    await drawer.getByTestId('part-frame-drawer-next-btn').click();
    await expect(drawer.getByTestId('part-frame-drawer-page-pill')).toContainText('Pg 3/3');
    await expect(drawer.getByTestId('part-frame-drawer-ocr-pending')).toBeVisible();
    await drawer.getByTestId('part-frame-drawer-run-ocr-btn').click();
    await expect(drawer.getByTestId('part-frame-drawer-ocr-lines')).toContainText('RESCANNED_LINE');

    // Switch drawer modes: Full OCR Inspector & OCR Only & back to Image + OCR
    await drawer.getByTestId('part-frame-drawer-mode-full-inspector').click();
    await expect(drawer.getByTestId('part-frame-drawer-full-inspector')).toBeVisible();
    await drawer.getByTestId('part-frame-drawer-mode-ocr-only').click();
    await expect(drawer.getByTestId('part-frame-drawer-image-pane')).toHaveCount(0);
    await expect(drawer.getByTestId('part-frame-drawer-ocr-pane')).toBeVisible();
    await drawer.getByTestId('part-frame-drawer-mode-image-ocr').click();
    await expect(drawer.getByTestId('part-frame-drawer-image-pane')).toBeVisible();

    // 4. Mutual exclusion with Map drawer: opening map.json closes PartFrameOcrSlideoutDrawer
    await bundleCard.getByTestId('sidebar-map-json-raw-btn').click();
    await expect(page.getByTestId('map-ocr-slideout-drawer')).toBeVisible();
    await expect(page.getByTestId('part-frame-ocr-slideout-drawer')).toHaveCount(0);

    // 5. Non-active Part 2: expanding Part 2 lazily loads frames read-only without switching active project!
    const part2Card = bundleCard.locator('[data-testid="bundle-part-card"][data-part-number="2"]');
    await expect(part2Card).toBeVisible();
    await part2Card.getByTestId('part-files-chevron').click();
    await expect.poll(() => part2ReadonlyFramesFetched).toBeGreaterThanOrEqual(1);
    expect(projectSwitchCalls).toBe(0);

    const buttonChip = part2Card.locator('[data-testid="codescan-file-chip"][data-normalized-path="src/components/Button.tsx"]');
    await expect(buttonChip.getByTestId('file-frames-toggle-btn')).toContainText('2');
    await buttonChip.getByTestId('file-frames-toggle-btn').click();
    await buttonChip.locator('[data-testid="sidebar-nested-frame-item"][data-frame-id="p2_f1"]').click();

    // Opening Part 2 frame closes Map drawer and opens PartFrameOcrSlideoutDrawer for Part 2 Button.tsx!
    await expect(page.getByTestId('map-ocr-slideout-drawer')).toHaveCount(0);
    await expect(drawer).toBeVisible();
    await expect(drawer.getByTestId('part-frame-drawer-title')).toContainText('Button.tsx');
    await expect(drawer.getByTestId('part-frame-drawer-ocr-lines')).toContainText('export const Button');

    // Close cleanly via close button
    await drawer.getByTestId('part-frame-drawer-close-btn').click();
    await expect(page.getByTestId('part-frame-ocr-slideout-drawer')).toHaveCount(0);

    const fatalErrors = consoleErrors.filter(
      (e) => !e.includes('ERR_FAILED') && !e.includes('Failed to load resource') && !e.includes('WebSocket')
    );
    expect(fatalErrors, `Unexpected runtime errors: ${fatalErrors.join('\n')}`).toEqual([]);
  });
});
