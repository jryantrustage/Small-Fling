import { test, expect } from '@playwright/test';

const TINY_PNG_BYTES = Buffer.from(
  'iVBORw0KGgoAAAANSUhEUgAAAAQAAAADCAIAAAA7ljmRAAAAD0lEQVR4nGNg+M/AQAoAAQ4ABAEy2y2fAAAAAElFTkSuQmCC',
  'base64'
);

const MOCK_FILES = [
  {
    file_number: 1,
    path: 'MockInsuranceProviderAdapter/src/index.ts',
    normalized_path: 'MockInsuranceProviderAdapter/src/index.ts',
    short_name: 'index.ts',
    dir_path: 'MockInsuranceProviderAdapter/src',
    start_line: 120,
    end_line: 165,
    lines: 42,
    size: 1420,
    type: '.ts',
    chars: 1418,
    verification_status: 'matched',
    scanned: true,
    markers_paired: true,
    start_marker_detected: true,
    actual_start_line: 120,
    actual_end_line: 165,
    actual_lines: 42,
    actual_size: 1420,
    actual_chars: 1418,
    source_frame_ids: ['frame_file1_pg3', 'frame_file1_pg4'],
    mismatch_reasons: [],
  },
  {
    file_number: 2,
    path: 'MockInsuranceProviderAdapter/package-lock.json',
    normalized_path: 'MockInsuranceProviderAdapter/package-lock.json',
    short_name: 'package-lock.json',
    dir_path: 'MockInsuranceProviderAdapter',
    start_line: 200,
    end_line: 260,
    lines: 58,
    size: 2100,
    type: '.json',
    chars: 2100,
    verification_status: 'matched',
    scanned: true,
    markers_paired: true,
    start_marker_detected: true,
    actual_start_line: 200,
    actual_end_line: 260,
    actual_lines: 58,
    actual_size: 2100,
    actual_chars: 2100,
    source_frame_ids: ['frame_file2_pg5'],
    value_triage: {
      tier: 'low_value',
      reason: 'Auto-generated lockfile',
    },
    mismatch_reasons: [],
  },
];

// Frames:
// - Pg 1 (Ln 1..48) and Pg 2 (Ln 49..96) are BEFORE any file begin/end tags -> MUST nest under Part (Part-Level Frames banner)!
// - Pg 3 (Ln 115..148) and Pg 4 (Ln 145..170) overlap File #1 (Ln 120..165) -> MUST nest under File #1!
// - Pg 5 (Ln 198..262) overlaps File #2 (Ln 200..260) -> MUST nest under File #2!
// - Pg 6 (Ln 300..340) is AFTER all file tags (part footer) -> MUST nest under Part!
const MOCK_FRAMES = [
  {
    frame_id: 'frame_part_hdr_pg1',
    filename: 'frame_part_hdr_pg1.png',
    page_index: 1,
    top_line: 1,
    safe_bottom_line: 48,
    bottom_line: 48,
    file_size: 180000,
    status: 'processed',
    created_at: '2026-12-26T18:00:01.000Z',
    extracted_line_count: 48,
  },
  {
    frame_id: 'frame_part_hdr_pg2',
    filename: 'frame_part_hdr_pg2.png',
    page_index: 2,
    top_line: 49,
    safe_bottom_line: 96,
    bottom_line: 96,
    file_size: 182000,
    status: 'processed',
    created_at: '2026-12-26T18:00:02.000Z',
    extracted_line_count: 48,
  },
  {
    frame_id: 'frame_file1_pg3',
    filename: 'frame_file1_pg3.png',
    page_index: 3,
    top_line: 115,
    safe_bottom_line: 148,
    bottom_line: 148,
    file_size: 190000,
    status: 'processed',
    created_at: '2026-12-26T18:00:03.000Z',
    extracted_line_count: 34,
  },
  {
    frame_id: 'frame_file1_pg4',
    filename: 'frame_file1_pg4.png',
    page_index: 4,
    top_line: 145,
    safe_bottom_line: 170,
    bottom_line: 170,
    file_size: 191000,
    status: 'processed',
    created_at: '2026-12-26T18:00:04.000Z',
    extracted_line_count: 26,
  },
  {
    frame_id: 'frame_file2_pg5',
    filename: 'frame_file2_pg5.png',
    page_index: 5,
    top_line: 198,
    safe_bottom_line: 262,
    bottom_line: 262,
    file_size: 195000,
    status: 'processed',
    created_at: '2026-12-26T18:00:05.000Z',
    extracted_line_count: 65,
  },
  {
    frame_id: 'frame_part_ftr_pg6',
    filename: 'frame_part_ftr_pg6.png',
    page_index: 6,
    top_line: 300,
    safe_bottom_line: 340,
    bottom_line: 340,
    file_size: 165000,
    status: 'processed',
    created_at: '2026-12-26T18:00:06.000Z',
    extracted_line_count: 41,
  },
];

const MOCK_PROJECT = {
  id: 'proj_consolidated_layout_1',
  name: 'MockInsuranceProviderAdapter_develop_part1',
  bundle_id: 'bundle_mock_ins',
  bundle_name: 'MockInsuranceProviderAdapter_develop',
  part_number: 1,
  total_parts: 1,
  part_file_name: 'MockInsuranceProviderAdapter_develop_part1.md',
  status: 'completed',
  frame_count: MOCK_FRAMES.length,
  line_count: 340,
  total_lines: 340,
  target_total_lines: 340,
  max_line: 340,
  files_in_part: 2,
  declared_lines: 340,
  declared_chars: 9500,
  part_size_kb: 9.5,
  codescan_index: MOCK_FILES,
  codescan_index_summary: { total: 2, matched: 2, mismatch: 0, pending: 0, has_index: true },
};

test.describe('Consolidated Left Sidebar, Left File Audit Fly-Out, & Right Workspace Sidebar', () => {
  test('renders unified Projects+Frames tree, Left File Audit fly-out, redesigned top bar, and Right Sidebar + Lower Views fly-out', async ({ page }) => {
    await page.routeWebSocket('**/ws', (ws) => {
      ws.onMessage(() => {});
    });

    await page.route('**/api/**', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ status: 'ok', frames: [], lines: [], total_lines: 0 }),
      });
    });
    await page.route('**/api/frames/*/image*', async (route) => {
      await route.fulfill({ status: 200, contentType: 'image/png', body: TINY_PNG_BYTES });
    });
    await page.route('**/api/frames/*/thumbnail*', async (route) => {
      await route.fulfill({ status: 200, contentType: 'image/png', body: TINY_PNG_BYTES });
    });
    await page.route('**/api/projects', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify([MOCK_PROJECT]),
      });
    });
    await page.route('**/api/projects/active', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(MOCK_PROJECT),
      });
    });
    await page.route('**/api/projects/*/codescan-index*', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          status: 'ok',
          codescan_index: MOCK_FILES,
          summary: MOCK_PROJECT.codescan_index_summary,
        }),
      });
    });
    await page.route('**/api/frames*', async (route) => {
      const url = route.request().url();
      if (url.includes('/image') || url.includes('/thumbnail')) {
        await route.fulfill({ status: 200, contentType: 'image/png', body: TINY_PNG_BYTES });
        return;
      }
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(MOCK_FRAMES),
      });
    });
    await page.route('**/api/document*', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          total_lines: 340,
          issue_count: 0,
          min_line: 1,
          max_line: 340,
          lines: [
            { line_number: 1, text: '# MockInsuranceProviderAdapter_develop_part1.md', confidence: 0.99, status: 'verified', frame_id: 'frame_part_hdr_pg1' },
            { line_number: 120, text: '### FILE_BEGIN: MockInsuranceProviderAdapter/src/index.ts', confidence: 0.99, status: 'verified', frame_id: 'frame_file1_pg3' },
          ],
        }),
      });
    });
    await page.route('**/api/dag/status', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          status: 'success',
          capture_loop_running: true,
          is_any_dag_running: true,
          running_groups: ['part_capture_alignment'],
          running_group_codes: ['G3'],
          active_node: 'frame_acquire',
          current_page: 6,
          current_top_line: 300,
          current_bottom_line: 340,
          target_total_lines: 340,
          dag: {
            current_active_node: 'frame_acquire',
            current_active_group: 'part_capture_alignment',
            groups: {
              bundle_map_acquisition: { status: 'completed' },
              part_initialization: { status: 'completed' },
              part_capture_alignment: { status: 'active' },
              part_ocr_reproduction: { status: 'completed' },
              post_capture_analyzer: { status: 'idle' },
              troubleshooting: { status: 'idle' },
            },
            nodes: {
              markdown_file_change: { status: 'completed', duration_ms: 420 },
              part_metadata_scan: { status: 'completed', duration_ms: 1120 },
              map_position_verify: { status: 'completed', duration_ms: 190 },
              part_directory_structure: { status: 'completed', duration_ms: 85 },
              part_codescan_index: { status: 'completed', duration_ms: 110 },
              init_end: { status: 'completed', duration_ms: 610 },
              reset_home: { status: 'completed', duration_ms: 340 },
              frame_acquire: { status: 'active', duration_ms: 145, page_index: 6, top_line: 300, bottom_line: 340 },
              part_gutter_align: { status: 'completed', duration_ms: 92 },
              batch_frames_ocr: { status: 'completed', duration_ms: 1840 },
              document_assemble: { status: 'completed', duration_ms: 410 },
            },
            edges: [],
          },
          datastore_stats: {
            projects_count: 1,
            sessions_count: 1,
            bundle_maps_count: 1,
            map_parts_count: 1,
            map_files_count: 2,
            frames_count: 6,
            frames_processed_count: 6,
            frames_error_count: 0,
            frames_bytes_total: 1103000,
            document_lines_count: 340,
            verified_lines_count: 340,
            document_max_line: 340,
            vfs_files_count: 2,
            vfs_compilable_count: 2,
            vfs_syntax_errors: 0,
            verification_runs_count: 4,
            files_matched_count: 2,
            files_total_count: 2,
            dag_config_overrides_count: 3,
            dag_edges_enabled_count: 25,
            dag_edges_total_count: 25,
            device_profiles_count: 2,
            reproduced_md_count: 1,
            telemetry_records_count: 12,
          },
        }),
      });
    });
    await page.route('**/api/device/info', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ connected: true, active_serial: 'emulator-5554', pixel_8_available: true, devices: [] }),
      });
    });

    await page.goto('/');
    await page.waitForSelector('[data-testid="matrix-capture-studio"]');

    // 0. Verify Comprehensive All-Inclusive DAG is relocated to the FULL CENTER AREA (no top mini ribbon!)
    await expect(page.locator('.dag-pipeline-ribbon-wrapper')).toHaveCount(0);
    const centerDagStage = page.getByTestId('center-dag-main-stage');
    await expect(centerDagStage).toBeVisible();
    const compDag = page.getByTestId('comprehensive-dag-workspace');
    await expect(compDag).toBeVisible();

    // Verify all 4 layers exist: Triggers, 6 Stage Groups (G1..G5 + R), Node Underlying Actions, and 7 Live SQLite Stores
    await expect(page.getByTestId('cdag-trigger-trig_adb_hid')).toBeVisible();
    await expect(page.getByTestId('cdag-trigger-trig_semaphore')).toBeVisible();
    await expect(page.getByTestId('cdag-stage-G1')).toBeVisible();
    await expect(page.getByTestId('cdag-stage-G2')).toBeVisible();
    await expect(page.getByTestId('cdag-stage-G3')).toBeVisible();
    await expect(page.getByTestId('cdag-stage-G4')).toBeVisible();
    await expect(page.getByTestId('cdag-stage-G5')).toBeVisible();
    await expect(page.getByTestId('cdag-stage-R')).toBeVisible();
    await expect(page.getByTestId('cdag-node-actions-frame_acquire')).toBeVisible();
    await expect(page.getByTestId('cdag-recovery-pathway')).toBeVisible();
    await expect(page.getByTestId('cdag-store-store_frames')).toContainText('6 PNGs');
    await expect(page.getByTestId('cdag-store-store_document_lines')).toContainText('340 / 340 verified');
    await expect(page.getByTestId('cdag-store-store_vfs_sandbox')).toContainText('2 VFS');
    await expect(page.getByTestId('cdag-live-status-pill')).toContainText('LIVE: G3.1 Image Capture');

    // Capture full-center Comprehensive DAG screenshot!
    await page.screenshot({
      path: 'C:/Users/aspfo/.gemini/antigravity/brain/e47cd460-1f11-41e2-bdb1-01fd35dee2e3/scratch/ui_center_comprehensive_dag.png',
    });

    // 1. Verify Left Sidebar is consolidated (NO 2-tab Projects | Frames switcher)
    await expect(page.getByTestId('pane1-tab-projects')).toHaveCount(0);
    await expect(page.getByTestId('pane1-tab-frames')).toHaveCount(0);
    await expect(page.getByTestId('capture-pane1-projects-host')).toBeVisible();
    await expect(page.getByTestId('sidebar-consolidated-frames-count')).toContainText('6F');

    // Expand bundle card first if collapsed, then expand the part chevron so files & part-only frames appear
    const bundleToggle = page.getByTestId('bundle-toggle-parts-btn').first();
    if ((await bundleToggle.count()) > 0 && (await page.getByTestId('part-files-chevron').count()) === 0) {
      await bundleToggle.click();
    }
    const partChevron = page.getByTestId('part-files-chevron').first();
    const isExpanded = await partChevron.getAttribute('data-expanded');
    if (isExpanded !== 'true') {
      await partChevron.click();
    }

    // 2. Verify Part-Level Frames (Pg 1, Pg 2, Pg 6 outside file begin..end tags) nest under Part in collapsible banner
    const partOnlyBanner = page.getByTestId('part-only-frames-banner-1');
    await expect(partOnlyBanner).toBeVisible();
    await expect(partOnlyBanner).toContainText('3 part frames');
    await page.getByTestId('part-only-frames-toggle-1').click();
    const partOnlyList = page.getByTestId('part-only-frames-list-1');
    await expect(partOnlyList).toBeVisible();
    await expect(partOnlyList.locator('[data-testid="sidebar-nested-frame-item"][data-frame-id="frame_part_hdr_pg1"]')).toBeVisible();
    await expect(partOnlyList.locator('[data-testid="sidebar-nested-frame-item"][data-frame-id="frame_part_hdr_pg2"]')).toBeVisible();
    await expect(partOnlyList.locator('[data-testid="sidebar-nested-frame-item"][data-frame-id="frame_part_ftr_pg6"]')).toBeVisible();

    // 3. Verify File-Level Frames nest directly under File #1 (index.ts -> Pg 3 & Pg 4)
    const file1FramesToggle = page.locator('[data-testid="file-frames-toggle-btn"][data-file-number="1"]');
    await expect(file1FramesToggle).toBeVisible();
    await expect(file1FramesToggle).toContainText('2');
    await file1FramesToggle.click();
    const file1NestedFrames = page.getByTestId('file-nested-frames-list').first();
    await expect(file1NestedFrames).toBeVisible();
    await expect(file1NestedFrames.locator('[data-testid="sidebar-nested-frame-item"][data-frame-id="frame_file1_pg3"]')).toBeVisible();
    await expect(file1NestedFrames.locator('[data-testid="sidebar-nested-frame-item"][data-frame-id="frame_file1_pg4"]')).toBeVisible();

    // 4. Click File #1 name row -> File Audit MUST open as a LEFT fly-out drawer anchored to Left Sidebar (NOT right drawer!)
    await page.locator('[data-testid="codescan-file-chip"][data-file-number="1"] [data-testid="codescan-file-name"]').click();
    const leftAuditDrawer = page.getByTestId('left-file-audit-flyout');
    await expect(leftAuditDrawer).toBeVisible();
    await expect(leftAuditDrawer).toHaveAttribute('data-sheet-side', 'left');
    await expect(leftAuditDrawer).toHaveAttribute('data-sheet-kind', 'file_audit');
    await expect(leftAuditDrawer).toContainText('File Audit');
    await expect(leftAuditDrawer).toContainText('index.ts');

    // Capture screenshot #1: Consolidated Left Sidebar + Nested File/Part Frames + Left File Audit Fly-Out + Right Sidebar
    await page.screenshot({
      path: 'C:/Users/aspfo/.gemini/antigravity/brain/e47cd460-1f11-41e2-bdb1-01fd35dee2e3/scratch/ui_left_audit_flyout.png',
    });

    // Close Left File Audit drawer
    await page.getByTestId('left-file-audit-flyout-close').click();
    await expect(leftAuditDrawer).toHaveCount(0);

    // 5. Verify Top Mid-Section has sleek status strip (NO 1/2/3 workspace mode pills in navbar center)
    const centerStrip = page.getByTestId('navbar-center-status-strip');
    await expect(centerStrip).toBeVisible();
    await expect(centerStrip).toContainText('MockInsuranceProviderAdapter_develop');
    await expect(centerStrip).toContainText('Capture & DAG Flow');
    await expect(page.locator('.navbar-center .workspace-mode-pill')).toHaveCount(0);

    // 6. Verify Right Workspace Sidebar houses the 3 main workspace buttons + Sub-Views Fly-Out
    const rightSidebar = page.getByTestId('right-workspace-sidebar');
    await expect(rightSidebar).toBeVisible();
    await expect(page.getByTestId('right-nav-capture-dag')).toHaveAttribute('aria-selected', 'true');
    await expect(page.getByTestId('right-nav-ocr-inspector')).toBeVisible();
    await expect(page.getByTestId('right-nav-analyzer-sandbox')).toBeVisible();

    // Open Right Lower-Level Views Fly-Out Drawer
    await page.getByTestId('right-rail-flyout-lower-views').click();
    const rightFlyout = page.getByTestId('right-lower-views-flyout');
    await expect(rightFlyout).toBeVisible();
    await expect(rightFlyout).toHaveAttribute('data-sheet-side', 'right');
    await expect(rightFlyout).toHaveAttribute('data-sheet-kind', 'lower_views');
    await expect(page.getByTestId('lower-views-drawer-content')).toBeVisible();
    // Confirm File Audit is NOT a tab in the right drawer!
    await expect(page.getByTestId('side-sheet-tab-file_audit')).toHaveCount(0);

    // Capture screenshot #2: Right Workspace Sidebar + Lower-Level Views Fly-Out Drawer
    await page.screenshot({
      path: 'C:/Users/aspfo/.gemini/antigravity/brain/e47cd460-1f11-41e2-bdb1-01fd35dee2e3/scratch/ui_right_lower_views_flyout.png',
    });

    // Open Verified Lines Fly-Out Drawer directly from Right Sidebar
    await page.getByTestId('right-rail-flyout-verified-lines').click();
    await expect(rightFlyout).toHaveAttribute('data-sheet-kind', 'verified_lines');
    await expect(rightFlyout).toContainText('Verified Lines');
    await page.getByTestId('right-lower-views-flyout-close').click();

    // Verify Pixel View button is REMOVED from top navbar & Studio drawer is REMOVED from right sidebar
    await expect(page.locator('.unified-top-navbar .device-target-pill:not(.session-manager-pill)')).toHaveCount(0);
    await expect(page.getByTestId('right-rail-flyout-device-studio')).toHaveCount(0);

    // Open Studio Settings -> Pixel & ADB Studio tab renders the complete Device & Hardware Studio!
    await page.getByTestId('navbar-settings-btn').click();
    await expect(page.getByTestId('settings-tab-adb-studio')).toBeVisible();
    await page.getByTestId('settings-tab-adb-studio').click();
    const adbStudioPanel = page.getByTestId('device-studio-panel');
    await expect(adbStudioPanel).toBeVisible();
    await expect(adbStudioPanel).toContainText('PIXEL VIEW & ADB HARDWARE STUDIO');
    await expect(adbStudioPanel).toContainText('PIXEL 8');

    // Capture screenshot #3: Studio Settings Modal -> Pixel & ADB Hardware Studio Tab
    await page.screenshot({
      path: 'C:/Users/aspfo/.gemini/antigravity/brain/e47cd460-1f11-41e2-bdb1-01fd35dee2e3/scratch/ui_settings_pixel_adb_studio.png',
    });

    // Close Settings modal
    await page.keyboard.press('Escape');
    await expect(adbStudioPanel).toHaveCount(0);

    // Navigate to Analyzer & Sandbox IDE via Right Workspace Sidebar
    await page.getByTestId('right-nav-analyzer-sandbox').click();
    await expect(page.getByTestId('right-nav-analyzer-sandbox')).toHaveAttribute('aria-selected', 'true');
    await expect(centerStrip).toContainText('Analyzer & Sandbox IDE');
  });
});
