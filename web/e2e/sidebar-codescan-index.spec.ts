import { test, expect } from '@playwright/test';

// 1x1 dark navy PNG data for mocked map capture image/thumbnail routes
const TINY_PNG_BYTES = Buffer.from(
  'iVBORw0KGgoAAAANSUhEUgAAAAQAAAADCAIAAAA7ljmRAAAAD0lEQVR4nGNg+M/AQAoAAQ4ABAEy2y2fAAAAAElFTkSuQmCC',
  'base64'
);

const MOCK_CODESCAN_INDEX = [
  {
    file_number: 1,
    path: 'C:\\Projects\\InsuranceApp\\.vscode\\launch.json',
    normalized_path: 'InsuranceApp/.vscode/launch.json',
    short_name: 'launch.json',
    dir_path: 'InsuranceApp/.vscode',
    start_line: 3,
    end_line: 25,
    lines: 18,
    size: 532,
    type: '.json',
    chars: 532,
    verification_status: 'matched',
    scanned: true,
    markers_paired: true,
    start_marker_detected: true,
    actual_start_line: 3,
    actual_end_line: 25,
    actual_lines: 18,
    actual_size: 532,
    actual_chars: 532,
    actual_type: '.json',
    mismatch_reasons: [],
  },
  {
    file_number: 2,
    path: 'C:\\Projects\\InsuranceApp\\dlx-insurance-app-service.yaml',
    normalized_path: 'InsuranceApp/dlx-insurance-app-service.yaml',
    short_name: 'dlx-insurance-app-service.yaml',
    dir_path: 'InsuranceApp',
    start_line: 31,
    end_line: 4795,
    lines: 4758,
    size: 179200,
    type: '.yaml',
    chars: 179150,
    verification_status: 'mismatch',
    scanned: true,
    markers_paired: true,
    start_marker_detected: true,
    mismatch_reasons: ['size mismatch (179210B vs 179200B)'],
  },
  {
    file_number: 3,
    path: 'C:\\Projects\\InsuranceApp\\api\\README.txt',
    normalized_path: 'InsuranceApp/api/README.txt',
    short_name: 'README.txt',
    dir_path: 'InsuranceApp/api',
    start_line: 4801,
    end_line: 4828,
    lines: 21,
    size: 985,
    type: '.txt',
    chars: 985,
    verification_status: 'pending',
    scanned: false,
    markers_paired: false,
    start_marker_detected: false,
    mismatch_reasons: [],
  },
  {
    file_number: 4,
    path: 'C:\\Projects\\InsuranceApp\\database\\1000_create.sql',
    normalized_path: 'InsuranceApp/database/1000_create.sql',
    short_name: '1000_create.sql',
    dir_path: 'InsuranceApp/database',
    start_line: 4834,
    end_line: 4872,
    lines: 33,
    size: 2048,
    type: '.sql',
    chars: 2048,
    verification_status: 'pending',
    scanned: false,
    markers_paired: false,
    start_marker_detected: false,
    mismatch_reasons: [],
  },
];

const MOCK_SUMMARY = {
  total: 4,
  matched: 1,
  mismatch: 1,
  pending: 2,
  has_index: true,
};

const MOCK_RECREATED_MAP_JSON = {
  schemaVersion: '1.0',
  projectName: 'InsuranceApp_impact',
  generatedBy: 'Analyzer (Platform Scan)',
  generatedAt: '2026-12-17T10:00:00.000Z',
  totalParts: 2,
  totalProjectFiles: 376,
  totalSize: '5.5 MB',
  totalSizeBytes: 5767168,
  totalLines: 98696,
  totalChars: 4512000,
  parts: [
    {
      fileName: 'InsuranceApp_impact_part1.md',
      part: '1 of 2',
      partIndex: 1,
      totalParts: 2,
      filesInPart: 4,
      totalProjectFiles: 376,
      partSize: '991.0 KB',
      partSizeBytes: 1014784,
      partTotalLines: 19890,
      partTotalChars: 1003454,
      directoryStructure: [
        {
          path: 'InsuranceApp/.vscode',
          files: [
            {
              name: 'launch.json',
              startLine: 3,
              endLine: 25,
              code_scan_index: { '#': 1, path: 'C:\\Projects\\InsuranceApp\\.vscode\\launch.json', lines: 18, bytes: 532 },
            },
          ],
        },
        {
          path: 'InsuranceApp/database',
          files: [
            {
              name: '1000_create.sql',
              startLine: 4834,
              endLine: 4872,
              code_scan_index: { '#': 4, path: 'C:\\Projects\\InsuranceApp\\database\\1000_create.sql', lines: 33, bytes: 2048 },
            },
          ],
        },
      ],
    },
    {
      fileName: 'InsuranceApp_impact_part2.md',
      part: '2 of 2',
      partIndex: 2,
      totalParts: 2,
      filesInPart: 1,
      totalProjectFiles: 376,
      partSize: '820.0 KB',
      partSizeBytes: 839680,
      partTotalLines: 14200,
      partTotalChars: 680000,
      directoryStructure: [
        {
          path: 'InsuranceApp/src',
          files: [
            {
              name: 'App.tsx',
              startLine: 3,
              endLine: 365,
              code_scan_index: { '#': 1, path: 'C:\\Projects\\InsuranceApp\\src\\App.tsx', lines: 357, bytes: 14200 },
            },
          ],
        },
      ],
    },
  ],
};

const MOCK_MAP_ARTIFACT = {
  found: true,
  bundle_id: 'bundle_insuranceapp_impact',
  bundle_name: 'InsuranceApp_impact',
  map_file_name: 'InsuranceApp_impact_map.md',
  map_files: ['InsuranceApp_impact_map.md'],
  map_size_bytes: 146534,
  map_size_kb: 143.1,
  parse_mode: 'strict_json',
  ocr_lines_source: 'captured_ocr',
  stop_gate_triggered: true,
  stop_gate_reason: 'codescan_map_end_reached',
  map_start_line: 4,
  map_end_line: 18,
  map_eof_total_lines: 18,
  offline_overlay_detected: true,
  eof_probe_method: 'codescan_map_end_marker',
  captured_at: '2026-12-17T10:00:00.000Z',
  map_frames: [
    {
      page_index: 1,
      frame_id: 'p0_map_insuranceapp_impact_map_md_pg1',
      filename: 'p0_map_insuranceapp_impact_map_md_pg1.png',
      file_size: 245120,
      top_line: 1,
      bottom_line: 10,
      lines_count: 10,
      has_codescan_map_start: true,
      has_codescan_map_end: false,
      image_url: '/api/frames/p0_map_insuranceapp_impact_map_md_pg1/image',
      thumbnail_url: '/api/frames/p0_map_insuranceapp_impact_map_md_pg1/thumbnail?w=320&h=180&q=78&fmt=webp',
    },
    {
      page_index: 2,
      frame_id: 'p0_map_insuranceapp_impact_map_md_pg2',
      filename: 'p0_map_insuranceapp_impact_map_md_pg2.png',
      file_size: 198400,
      top_line: 11,
      bottom_line: 18,
      lines_count: 8,
      has_codescan_map_start: false,
      has_codescan_map_end: true,
      image_url: '/api/frames/p0_map_insuranceapp_impact_map_md_pg2/image',
      thumbnail_url: '/api/frames/p0_map_insuranceapp_impact_map_md_pg2/thumbnail?w=320&h=180&q=78&fmt=webp',
    },
  ],
  ocr_map_lines: [
    { line_number: 1, text: '# InsuranceApp_impact (Bundle Map)', confidence: 0.99, frame_id: 'p0_map_insuranceapp_impact_map_md_pg1', page_index: 1 },
    { line_number: 4, text: '<!-- CODESCAN_MAP_START -->', confidence: 0.99, frame_id: 'p0_map_insuranceapp_impact_map_md_pg1', page_index: 1 },
    { line_number: 5, text: '```json', confidence: 0.99, frame_id: 'p0_map_insuranceapp_impact_map_md_pg1', page_index: 1 },
    { line_number: 6, text: '  "projectName": "InsuranceApp_impact",', confidence: 0.99, frame_id: 'p0_map_insuranceapp_impact_map_md_pg1', page_index: 1 },
    { line_number: 7, text: '  "totalParts": 2,', confidence: 0.99, frame_id: 'p0_map_insuranceapp_impact_map_md_pg1', page_index: 1 },
    { line_number: 12, text: '  "fileName": "InsuranceApp_impact_part1.md",', confidence: 0.99, frame_id: 'p0_map_insuranceapp_impact_map_md_pg2', page_index: 2 },
    { line_number: 17, text: '```', confidence: 0.99, frame_id: 'p0_map_insuranceapp_impact_map_md_pg2', page_index: 2 },
    { line_number: 18, text: '<!-- CODESCAN_MAP_END -->', confidence: 0.99, frame_id: 'p0_map_insuranceapp_impact_map_md_pg2', page_index: 2 },
  ],
  stitched_markdown: '# InsuranceApp_impact (Bundle Map)\n<!-- CODESCAN_MAP_START -->\n```json\n{}\n```\n<!-- CODESCAN_MAP_END -->\n',
  recreated_map_json: MOCK_RECREATED_MAP_JSON,
  parts: MOCK_RECREATED_MAP_JSON.parts,
  audit: {
    passed: true,
    integrity_pct: 100.0,
    checks_passed: 8,
    checks_total: 8,
    coverage_pct: 100.0,
    total_expected_lines: 18,
    captured_unique_lines: 18,
    missing_lines_count: 0,
    missing_line_ranges: [],
    discrepancies: [],
    warnings: [],
    checks: [
      { id: 'line_continuity', label: 'Line Continuity (Zero Gaps)', passed: true, detail: '100% continuous (18/18 lines, 0 gaps)', severity: 'ok' },
      { id: 'map_end_stop_gate', label: 'CODESCAN_MAP_END Stop Gate', passed: true, detail: 'Reached at Line 18', severity: 'ok' },
      { id: 'parts_completeness', label: 'Parts Completeness', passed: true, detail: '2/2 parts indexed sequentially', severity: 'ok' },
      { id: 'file_count_checksum', label: 'File Count Checksum', passed: true, detail: '376/376 files verified across all 2 parts', severity: 'ok' },
      { id: 'line_count_checksum', label: 'Line Count Checksum', passed: true, detail: 'sum(partTotalLines)=98,696 == totalLines=98,696', severity: 'ok' },
      { id: 'byte_size_checksum', label: 'Byte Size Checksum', passed: true, detail: 'sum(partSizeBytes)=5,767,168 == totalSizeBytes=5,767,168', severity: 'ok' },
      { id: 'char_count_checksum', label: 'Character Count Checksum', passed: true, detail: 'sum(partTotalChars)=4,512,000 == totalChars=4,512,000', severity: 'ok' },
      { id: 'file_invariants', label: 'Per-File Bounds & Path Consistency', passed: true, detail: 'All 376 files have valid monotonic bounds & matching paths', severity: 'ok' },
    ],
  },
  totals: {
    total_parts: 2,
    total_project_files: 376,
    total_lines: 98696,
    total_chars: 4512000,
    total_size_bytes: 5767168,
    map_frames_captured: 2,
    stitched_lines_count: 8,
  },
};

test.describe('Redesigned Left Sidebar, Project _map Inspector, and Consolidated DAG 0 Summary', () => {
  test('renders redesigned project sidebar, opens _map captures + OCR map + recreated map.json, and filters selected part files', async ({ page }) => {
    const mockProject = {
      id: 'proj_insurance_p1',
      name: 'InsuranceApp_impact_part1.md',
      description: 'Part 1 of 2',
      target_total_lines: 19890,
      status: 'active',
      is_active: 1,
      created_at: '2026-12-17T10:00:00',
      updated_at: '2026-12-17T10:00:00',
      frame_count: 41,
      line_count: 4820,
      verified_lines: 4820,
      total_lines: 4820,
      bundle_id: 'bundle_insuranceapp_impact',
      bundle_name: 'InsuranceApp_impact',
      part_number: 1,
      total_parts: 2,
      part_file_name: 'InsuranceApp_impact_part1.md',
      is_bundle_part: true,
      declared_files_in_part: 4,
      files_in_part: 4,
      total_project_files: 376,
      declared_part_size_kb: 991.0,
      part_size_kb: 991.0,
      declared_part_lines: 19890,
      declared_lines: 19890,
      declared_part_chars: 1003454,
      declared_chars: 1003454,
      codescan_index: MOCK_CODESCAN_INDEX,
      codescan_index_summary: MOCK_SUMMARY,
    };

    const mockMultipart = {
      auto_chain_enabled: true,
      is_multipart: true,
      bundle_id: 'bundle_insuranceapp_impact',
      base_prefix: 'InsuranceApp_impact',
      map_file_name: 'InsuranceApp_impact_map.md',
      current_part: 1,
      total_parts: 2,
      active_file_name: 'InsuranceApp_impact_part1.md',
      available_parts: [1, 2],
      bundle_map_summary: {
        bundle_id: 'bundle_insuranceapp_impact',
        bundle_name: 'InsuranceApp_impact',
        map_file_name: 'InsuranceApp_impact_map.md',
        map_size_bytes: 146534,
        map_size_kb: 143.1,
        map_frames_captured: 2,
        stitched_lines_count: 8,
        parse_mode: 'strict_json',
        stop_gate_triggered: true,
        map_end_line: 18,
        total_parts: 2,
        total_project_files: 376,
        total_bundle_lines: 98696,
        total_bundle_size_bytes: 5767168,
      },
      predetermined_parts: [
        {
          file_name: 'InsuranceApp_impact_part1.md',
          part_number: 1,
          total_parts: 2,
          status: 'scanning',
          files_in_part: 4,
          part_size_kb: 991.0,
          declared_lines: 19890,
          declared_chars: 1003454,
          header_verified: true,
          codescan_index: MOCK_CODESCAN_INDEX,
          codescan_index_summary: MOCK_SUMMARY,
        },
        {
          file_name: 'InsuranceApp_impact_part2.md',
          part_number: 2,
          total_parts: 2,
          status: 'pending',
          files_in_part: 1,
          part_size_kb: 820.0,
          declared_lines: 14200,
          declared_chars: 680000,
          header_verified: true,
          codescan_index: [
            {
              file_number: 1,
              path: 'C:\\Projects\\InsuranceApp\\src\\App.tsx',
              normalized_path: 'InsuranceApp/src/App.tsx',
              short_name: 'App.tsx',
              dir_path: 'InsuranceApp/src',
              start_line: 3,
              end_line: 365,
              lines: 357,
              size: 14200,
              type: '.tsx',
              chars: 14200,
              verification_status: 'pending',
            },
          ],
          codescan_index_summary: { total: 1, matched: 0, mismatch: 0, pending: 1, has_index: true },
        },
      ],
      bundle_totals: {
        total_parts: 2,
        total_project_files: 376,
        total_bundle_size_kb: 5632.0,
        total_bundle_size_bytes: 5767168,
        total_bundle_lines: 98696,
        total_bundle_chars: 4512000,
        map_file_name: 'InsuranceApp_impact_map.md',
        map_size_kb: 143.1,
        map_frames_captured: 2,
      },
    };

    await page.routeWebSocket('**/ws', ws => {
      ws.onMessage(() => {});
    });
    await page.route('**/api/**', async route => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ status: 'ok', frames: [], lines: [], total_lines: 0 }),
      });
    });
    await page.route('**/api/frames/*/image', async route => {
      await route.fulfill({ status: 200, contentType: 'image/png', body: TINY_PNG_BYTES });
    });
    await page.route('**/api/frames/*/thumbnail*', async route => {
      await route.fulfill({ status: 200, contentType: 'image/png', body: TINY_PNG_BYTES });
    });
    await page.route('**/api/projects', async route => {
      await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([mockProject]) });
    });
    await page.route('**/api/projects/active', async route => {
      await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(mockProject) });
    });
    await page.route('**/api/projects/bundle-maps', async route => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          status: 'ok',
          bundle_maps: {
            bundle_insuranceapp_impact: mockMultipart.bundle_map_summary,
          },
        }),
      });
    });
    await page.route('**/api/projects/bundle/*/map/reocr', async route => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          status: 'ok',
          reocr: {
            status: 'ok',
            frames_scanned: 2,
            unique_lines_stitched: 18,
            parts_parsed: 2,
            audit: MOCK_MAP_ARTIFACT.audit,
          },
          artifact: MOCK_MAP_ARTIFACT,
        }),
      });
    });
    await page.route('**/api/projects/bundle/*/map*', async route => {
      if (route.request().method() === 'POST') {
        await route.fallback();
        return;
      }
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(MOCK_MAP_ARTIFACT),
      });
    });
    await page.route('**/api/dag/multipart/status', async route => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ status: 'ok', multipart_state: mockMultipart }),
      });
    });
    await page.route('**/api/dag/status', async route => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ running: false, dag: { nodes: {}, groups: {} } }),
      });
    });
    await page.route('**/api/telemetry', async route => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          phase: 'STANDBY',
          codescan_index_project_id: 'proj_insurance_p1',
          codescan_index: MOCK_CODESCAN_INDEX,
          codescan_index_summary: MOCK_SUMMARY,
        }),
      });
    });

    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto('/', { waitUntil: 'domcontentloaded' });

    const collapsedRail = page.getByTestId('projects-collapsed-rail');
    if (await collapsedRail.isVisible().catch(() => false)) {
      await collapsedRail.click();
    }

    // 1. Verify redesigned project bundle header (name, circular count badge, emerald TLC • 376f)
    const bundleCard = page.getByTestId('project-bundle-card').first();
    await expect(bundleCard).toBeVisible({ timeout: 10000 });
    await expect(bundleCard.getByTestId('bundle-parts-count')).toHaveText('2');
    await expect(bundleCard.getByTestId('bundle-card-tlc-row')).toContainText('98,696 TLC');
    await expect(bundleCard.getByTestId('bundle-card-tlc-row')).toContainText('376f');

    // Expand bundle card if collapsed
    const mapCard = bundleCard.getByTestId('bundle-map-card');
    if (!(await mapCard.isVisible().catch(() => false))) {
      await bundleCard.getByTestId('bundle-toggle-parts-btn').click();
    }
    await expect(mapCard).toBeVisible({ timeout: 10000 });
    await expect(mapCard).toContainText('MAP');
    await expect(mapCard).toContainText('InsuranceApp_impact_map.md');
    await expect(mapCard.getByTestId('bundle-map-meta-pill')).toContainText('Files: 376');
    await expect(mapCard.getByTestId('bundle-map-meta-pill')).toContainText('Map: 143.1 KB');

    // 2. Expand Part 1 chevron (> -> v) and verify sleek file rows + search filter + verification borders
    const partCard = bundleCard.getByTestId('bundle-part-card').first();
    await expect(partCard).toBeVisible();
    await expect(partCard.getByTestId('part-meta-pill-1')).toContainText('Files: 4');
    await expect(partCard.getByTestId('part-meta-pill-1')).toContainText('Lines: 19,890');
    await expect(partCard.getByTestId('part-meta-pill-1')).toContainText('Size: 991.0 KB');

    const partChevron = partCard.getByTestId('part-files-chevron');
    if ((await partChevron.getAttribute('data-expanded')) !== 'true') {
      await partChevron.click();
    }
    await expect(partChevron).toHaveAttribute('data-expanded', 'true');

    const fileList = partCard.getByTestId('part-codescan-files-list-1');
    await expect(fileList).toBeVisible();
    const rows = fileList.getByTestId('codescan-file-chip');
    await expect(rows).toHaveCount(4);

    // Verify File #1 (launch.json -> matched green accent, compact 18L 532B metrics, tooltip full path)
    const row1 = rows.nth(0);
    await expect(row1).toHaveAttribute('data-verification-status', 'matched');
    await expect(row1.getByTestId('codescan-file-name')).toHaveText('launch.json');
    await expect(row1.getByTestId('codescan-file-name')).toHaveAttribute('title', 'C:\\Projects\\InsuranceApp\\.vscode\\launch.json');
    await expect(row1.getByTestId('codescan-attr-lines')).toHaveText('18L');
    await expect(row1.getByTestId('codescan-attr-size')).toHaveText('532B');
    // Select launch.json to show cyan-teal highlight matching the reference screenshot
    await row1.click();

    // Verify File #2 (mismatch -> red note, 4,758L 175K)
    const row2 = rows.nth(1);
    await expect(row2).toHaveAttribute('data-verification-status', 'mismatch');
    await expect(row2.getByTestId('codescan-attr-lines')).toHaveText('4,758L');
    await expect(row2.getByTestId('codescan-attr-size')).toHaveText('175K');
    await expect(row2.getByTestId('codescan-file-mismatch-note')).toContainText('size mismatch');

    // Capture screenshot of the redesigned sidebar with _map card + expanded Part 1 + selected launch.json!
    await page.screenshot({ path: 'test-results/redesigned-left-sidebar.png', fullPage: false });

    // Filter files using the inline search pill
    const filterInput = fileList.getByTestId('part-files-filter-input-1');
    await filterInput.fill('sql');
    await expect(fileList.getByTestId('codescan-file-chip')).toHaveCount(1);
    await expect(fileList.getByTestId('codescan-file-name').first()).toHaveText('1000_create.sql');
    await filterInput.fill('');
    await expect(fileList.getByTestId('codescan-file-chip')).toHaveCount(4);

    // 3. Expand queued Part 2 chevron to inspect its mapped files
    const queuedCard = bundleCard.getByTestId('bundle-queued-part-card').first();
    await expect(queuedCard).toBeVisible();
    await queuedCard.getByTestId('part-files-chevron').click();
    await expect(queuedCard.getByTestId('part-codescan-files-list-2').getByTestId('codescan-file-name')).toHaveText('App.tsx');

    // 4. Click the amber `_map.md` card -> opens 3-pane BundleMapInspectorWorkspace!
    await mapCard.click();
    await expect(mapCard).toHaveAttribute('data-selected', 'true');

    const mapWorkspace = page.getByTestId('bundle-map-inspector-workspace');
    await expect(mapWorkspace).toBeVisible({ timeout: 10000 });
    await expect(mapWorkspace.getByTestId('bundle-map-inspector-title')).toHaveText('InsuranceApp_impact_map.md');
    await expect(mapWorkspace.getByTestId('bundle-map-parse-mode')).toContainText('strict_json');

    // Verify Integrity Audit Badge, Total Gap Count Badge (0 Gaps ✔), and Pre-OCR Gate pill
    const gapBadge = mapWorkspace.getByTestId('bundle-map-gap-count-badge');
    await expect(gapBadge).toBeVisible();
    await expect(gapBadge).toContainText('Gaps: 0');
    const captureGapPill = mapWorkspace.getByTestId('bundle-map-capture-gaps-pill');
    await expect(captureGapPill).toBeVisible();
    await expect(captureGapPill).toContainText('Gaps: 0');
    await expect(captureGapPill).toContainText('Pre-OCR Gate');

    const auditBadge = mapWorkspace.getByTestId('bundle-map-audit-badge');
    await expect(auditBadge).toBeVisible();
    await expect(auditBadge).toContainText('100% AUDIT PASS (8/8)');
    await auditBadge.click();
    const auditPanel = mapWorkspace.getByTestId('bundle-map-audit-panel');
    await expect(auditPanel).toBeVisible();
    await expect(auditPanel.getByTestId('bundle-map-audit-check-line_continuity')).toContainText('0 gaps');
    await expect(auditPanel.getByTestId('bundle-map-audit-check-file_count_checksum')).toContainText('376/376');

    const reocrBtn = mapWorkspace.getByTestId('bundle-map-reocr-btn');
    await expect(reocrBtn).toBeVisible();
    await reocrBtn.click();
    await expect(mapWorkspace.getByTestId('bundle-map-reocr-note')).toContainText('100% audit (8/8)');

    // Pane 1: Image captures + horizontal scrubber navigation bar + uniform thumbnail strip
    const capturesPane = mapWorkspace.getByTestId('bundle-map-captures-pane');
    await expect(capturesPane).toBeVisible();
    await expect(capturesPane.getByTestId('bundle-map-active-image')).toBeVisible();
    await expect(mapWorkspace.getByTestId('bundle-map-eof-tag')).toContainText('EOF L18');
    await expect(mapWorkspace.getByTestId('bundle-map-eof-tag')).toContainText('Offline✔');
    await expect(capturesPane.getByTestId('bundle-map-thumb-scrubber')).toBeVisible();
    await expect(capturesPane.getByTestId('bundle-map-thumb-slider')).toBeVisible();
    await expect(capturesPane.getByTestId('bundle-map-thumb-1')).toBeVisible();
    await expect(capturesPane.getByTestId('bundle-map-thumb-2')).toBeVisible();

    // Test direct Line# jump (`L12` -> jumps cleanly to Page 2) & First/Last buttons & Compact toggle
    const jumpInput = capturesPane.getByTestId('bundle-map-thumb-jump-input');
    await jumpInput.fill('L12');
    await jumpInput.press('Enter');
    await expect(capturesPane).toContainText('Pg 2 / 2');
    await expect(capturesPane).toContainText('MAP_END');

    await capturesPane.getByTestId('bundle-map-thumb-first').click();
    await expect(capturesPane).toContainText('Pg 1 / 2');

    await capturesPane.getByTestId('bundle-map-thumb-density-toggle').click();
    await expect(capturesPane.getByTestId('bundle-map-thumb-density-toggle')).toContainText('Thumb');
    await capturesPane.getByTestId('bundle-map-thumb-density-toggle').click();
    await expect(capturesPane.getByTestId('bundle-map-thumb-density-toggle')).toContainText('Compact');

    // Pane 2: Stitched OCR _map.md lines
    const ocrPane = mapWorkspace.getByTestId('bundle-map-ocr-pane');
    await expect(ocrPane).toBeVisible();
    await expect(ocrPane.getByTestId('bundle-map-ocr-lines')).toContainText('CODESCAN_MAP_START');
    await expect(ocrPane.getByTestId('bundle-map-ocr-lines')).toContainText('CODESCAN_MAP_END');

    // Clicking Page 2 thumbnail switches active frame to Pg 2 (with MAP_END badge) & centers thumbnail
    await capturesPane.getByTestId('bundle-map-thumb-2').click();
    await expect(capturesPane).toContainText('Pg 2 / 2');
    await expect(capturesPane).toContainText('MAP_END');
    await capturesPane.getByTestId('bundle-map-thumb-center-btn').click();

    // Pane 3: Recreated map.json (Structured Parts Tree & Raw JSON)
    const jsonPane = mapWorkspace.getByTestId('bundle-map-json-pane');
    await expect(jsonPane).toBeVisible();
    await expect(jsonPane.getByTestId('bundle-map-structured-parts')).toContainText('InsuranceApp_impact_part1.md');
    await expect(jsonPane.getByTestId('bundle-map-structured-parts')).toContainText('launch.json');

    // Capture screenshot of the 3-pane _map inspector workspace!
    await page.screenshot({ path: 'test-results/bundle-map-inspector-workspace.png', fullPage: false });

    // Switch to Raw JSON tab and verify canonical map.json text
    await jsonPane.getByTestId('bundle-map-tab-raw-json').click();
    await expect(jsonPane.getByTestId('bundle-map-raw-json')).toContainText('"schemaVersion": "1.0"');
    await expect(jsonPane.getByTestId('bundle-map-raw-json')).toContainText('"projectName": "InsuranceApp_impact"');

    // Close map inspector returns to main workspace
    await mapWorkspace.getByTestId('close-bundle-map-inspector-btn').click();
    await expect(mapWorkspace).toBeHidden();
  });

  test('isolates part files by codescan_index_project_id and unifies multi-tech-stack folders under one bundle card', async ({ page }) => {
    const fePart1 = {
      id: 'proj_dixui_fe_p1',
      name: 'DIXUI_impact_typescript-frontend_part1',
      description: 'Multi-Part Bundle Part 1/2 [typescript-frontend]',
      status: 'active',
      is_active: 1,
      bundle_id: 'bundle_dixui_impact',
      bundle_name: 'DIXUI_impact',
      part_number: 1,
      total_parts: 2,
      part_file_name: 'DIXUI_impact_typescript-frontend_part1.md',
      tech_stack_folder: 'typescript-frontend',
      stack_part_number: 1,
      stack_total_parts: 1,
      category_folder: 'FICUS_Platform',
      frame_count: 0,
      line_count: 0,
      total_lines: 0,
      verified_lines: 0,
      target_total_lines: 223,
      declared_part_lines: 223,
      declared_files_in_part: 1,
      codescan_index: [
        {
          file_number: 1,
          path: 'DIXUI\\.storybook\\fonts.d.ts',
          normalized_path: 'DIXUI/.storybook/fonts.d.ts',
          short_name: 'fonts.d.ts',
          dir_path: 'DIXUI/.storybook',
          start_line: 3,
          end_line: 12,
          lines: 6,
          size: 190,
          verification_status: 'pending',
        },
      ],
      codescan_index_summary: { total: 1, matched: 0, mismatch: 0, pending: 1, has_index: true },
    };
    const cfgPart1 = {
      id: 'proj_dixui_cfg_p1',
      name: 'DIXUI_impact_shared-config_part1',
      description: 'Multi-Part Bundle Part 2/2 [shared-config]',
      status: 'idle',
      is_active: 0,
      bundle_id: 'bundle_dixui_impact',
      bundle_name: 'DIXUI_impact',
      part_number: 2,
      total_parts: 2,
      part_file_name: 'DIXUI_impact_shared-config_part1.md',
      tech_stack_folder: 'shared-config',
      stack_part_number: 1,
      stack_total_parts: 1,
      category_folder: 'FICUS_Platform',
      frame_count: 0,
      line_count: 0,
      total_lines: 0,
      verified_lines: 0,
      target_total_lines: 85,
      declared_part_lines: 85,
      declared_files_in_part: 1,
      codescan_index: [
        {
          file_number: 1,
          path: 'DIXUI\\package.json',
          normalized_path: 'DIXUI/package.json',
          short_name: 'package.json',
          dir_path: 'DIXUI',
          start_line: 3,
          end_line: 43,
          lines: 37,
          size: 1400,
          verification_status: 'pending',
        },
      ],
      codescan_index_summary: { total: 1, matched: 0, mismatch: 0, pending: 1, has_index: true },
    };

    await page.routeWebSocket('**/ws', ws => {
      ws.onMessage(() => {});
    });
    await page.route('**/api/**', async route => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ status: 'ok', frames: [], lines: [], total_lines: 0 }),
      });
    });
    await page.route('**/api/projects', async route => {
      await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([fePart1, cfgPart1]) });
    });
    await page.route('**/api/projects/active', async route => {
      await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(fePart1) });
    });
    // Intentionally send a different project's codescan_index in telemetry to verify strict isolation
    await page.route('**/api/telemetry', async route => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          phase: 'STANDBY',
          codescan_index_project_id: 'proj_unrelated_other_part',
          codescan_index: [
            {
              file_number: 99,
              path: 'DIXUI/src/LeakedFile.ts',
              normalized_path: 'DIXUI/src/LeakedFile.ts',
              short_name: 'LeakedFile.ts',
              start_line: 100,
              end_line: 200,
              lines: 90,
              size: 3200,
              verification_status: 'pending',
            },
          ],
        }),
      });
    });

    await page.goto('/', { waitUntil: 'domcontentloaded' });
    const collapsedRail = page.getByTestId('projects-collapsed-rail');
    if (await collapsedRail.isVisible().catch(() => false)) {
      await collapsedRail.click();
    }

    await expect(page.getByTestId('project-bundle-card')).toHaveCount(1);
    const drawer = page.getByTestId('bundle-parts-drawer');
    if (!(await drawer.isVisible().catch(() => false))) {
      await page.getByTestId('bundle-toggle-parts-btn').click();
    }
    await expect(drawer).toBeVisible({ timeout: 10000 });

    await expect(drawer.getByTestId('bundle-part-card')).toHaveCount(2);
    await expect(drawer.getByTestId('part-tech-stack-badge-1')).toHaveText('typescript-frontend');
    await expect(drawer.getByTestId('part-tech-stack-badge-2')).toHaveText('shared-config');

    const p1Card = drawer.getByTestId('bundle-part-card').nth(0);
    await p1Card.getByTestId('part-files-chevron').click();
    const p1Names = await p1Card.getByTestId('codescan-file-name').allTextContents();
    expect(p1Names).toEqual(['fonts.d.ts']);
    expect(p1Names).not.toContain('LeakedFile.ts');
  });

  test('DAG 0 completion summary displays consolidated _map.md captures, OCR lines, map.json, hydrated parts, and opens _map inspector', async ({ page }) => {
    const p0Project = {
      id: 'proj_ins_p0_1',
      name: 'InsuranceApp_impact_part1.md',
      bundle_id: 'bundle_insuranceapp_impact',
      bundle_name: 'InsuranceApp_impact',
      part_number: 1,
      total_parts: 2,
      part_file_name: 'InsuranceApp_impact_part1.md',
      status: 'active',
      is_active: true,
      target_total_lines: 19890,
      line_count: 0,
      max_line: 0,
      frame_count: 0,
      declared_files_in_part: 4,
      total_project_files: 376,
      declared_part_size_kb: 991.0,
      declared_part_lines: 19890,
      declared_part_chars: 1003454,
      codescan_index: MOCK_CODESCAN_INDEX,
      codescan_index_summary: MOCK_SUMMARY,
      created_at: new Date().toISOString(),
    };

    const mockDagStatus = {
      status: 'success',
      dag: {
        groups: {
          markdown_file_change: {
            id: 'markdown_file_change',
            title: 'Bundle Detect & Map Hydration',
            nodes: ['markdown_file_change', 'part_metadata_scan', 'part_directory_structure', 'part_codescan_index'],
            status: 'completed',
            bundle_map_summary: {
              bundle_id: 'bundle_insuranceapp_impact',
              bundle_name: 'InsuranceApp_impact',
              map_file_name: 'InsuranceApp_impact_map.md',
              map_size_bytes: 146534,
              map_size_kb: 143.1,
              map_frames_captured: 2,
              stitched_lines_count: 8,
              parse_mode: 'strict_json',
              stop_gate_triggered: true,
              map_end_line: 18,
              total_parts: 2,
              total_project_files: 376,
              total_bundle_lines: 98696,
              total_bundle_chars: 4512000,
              total_bundle_size_kb: 5632.0,
              audit: MOCK_MAP_ARTIFACT.audit,
            },
            p0_parts_summary: [
              {
                part_number: 1,
                total_parts: 2,
                file_name: 'InsuranceApp_impact_part1.md',
                bundle_id: 'bundle_insuranceapp_impact',
                files_in_part: 4,
                total_project_files: 376,
                part_size_kb: 991.0,
                declared_lines: 19890,
                declared_chars: 1003454,
                expected_markdown_lines: 4874,
                map_file_name: 'InsuranceApp_impact_map.md',
                map_frames_captured: 2,
                overall_p0_status: 'matched',
                codescan_index: MOCK_CODESCAN_INDEX,
                directory_structure: {
                  has_directory_structure: true,
                  directories: [{ path: 'InsuranceApp/.vscode' }, { path: 'InsuranceApp/database' }],
                  file_count: 4,
                },
              },
              {
                part_number: 2,
                total_parts: 2,
                file_name: 'InsuranceApp_impact_part2.md',
                bundle_id: 'bundle_insuranceapp_impact',
                files_in_part: 1,
                total_project_files: 376,
                part_size_kb: 820.0,
                declared_lines: 14200,
                declared_chars: 680000,
                expected_markdown_lines: 367,
                map_file_name: 'InsuranceApp_impact_map.md',
                map_frames_captured: 2,
                overall_p0_status: 'matched',
                codescan_index: [
                  {
                    file_number: 1,
                    path: 'C:\\Projects\\InsuranceApp\\src\\App.tsx',
                    normalized_path: 'InsuranceApp/src/App.tsx',
                    short_name: 'App.tsx',
                    dir_path: 'InsuranceApp/src',
                    start_line: 3,
                    end_line: 365,
                    lines: 357,
                    size: 14200,
                    verification_status: 'pending',
                    p0_verification_status: 'matched',
                  },
                ],
                directory_structure: {
                  has_directory_structure: true,
                  directories: [{ path: 'InsuranceApp/src' }],
                  file_count: 1,
                },
              },
            ],
          },
        },
        nodes: {
          markdown_file_change: {
            id: 'markdown_file_change',
            status: 'completed',
            total_parts: 2,
            current_part: 1,
            map_file_name: 'InsuranceApp_impact_map.md',
          },
          part_metadata_scan: {
            id: 'part_metadata_scan',
            status: 'completed',
            total_parts: 2,
            verified_parts_count: 2,
            map_file_name: 'InsuranceApp_impact_map.md',
            map_frames_captured: 2,
            stitched_lines_count: 8,
            map_size_kb: 143.1,
            parse_mode: 'strict_json',
            stop_gate_triggered: true,
            map_end_line: 18,
          },
          part_directory_structure: {
            id: 'part_directory_structure',
            status: 'completed',
            total_parts: 2,
            parts_processed_count: 2,
            total_directory_files: 5,
            latest_file_ranges: [
              { path: 'InsuranceApp/.vscode/launch.json', short_name: 'launch.json', start_line: 3, end_line: 25, has_line_range: true },
            ],
            parts_directory_structure: [
              { part_number: 1, part_label: '1 of 2', dir_file_count: 4, header_files_in_part: 4, ranged_file_count: 4, count_matched: true, status: 'matched' },
            ],
          },
          part_codescan_index: {
            id: 'part_codescan_index',
            status: 'completed',
            total_parts: 2,
            indexed_parts_count: 2,
            map_frames_captured: 2,
            total_indexed_files: 5,
            stop_gate_active: true,
            last_index_end_line: 18,
            last_stop_gate_reason: 'Stopped at <!-- CODESCAN_MAP_END --> (Line 18) in InsuranceApp_impact_map.md',
            parts_index_summary: [
              {
                part_number: 1,
                part_label: '1 of 2',
                map_frames_captured: 2,
                dir_structure_files_count: 4,
                codescan_index_count: 4,
                codescan_index_end_line: 18,
                stop_gate_triggered: true,
                correlation_status: 'matched',
              },
            ],
          },
        },
        edges: [
          { id: 'markdown_file_change->part_metadata_scan', from: 'markdown_file_change', to: 'part_metadata_scan', enabled: true },
          { id: 'part_metadata_scan->part_directory_structure', from: 'part_metadata_scan', to: 'part_directory_structure', enabled: true },
          { id: 'part_directory_structure->part_codescan_index', from: 'part_directory_structure', to: 'part_codescan_index', enabled: true },
          { id: 'part_codescan_index->init_end', from: 'part_codescan_index', to: 'init_end', enabled: true },
        ],
      },
    };

    await page.routeWebSocket('**/ws', ws => {
      ws.onMessage(() => {});
    });
    await page.route('**/api/**', async route => {
      await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ status: 'ok' }) });
    });
    await page.route('**/api/frames/*/image', async route => {
      await route.fulfill({ status: 200, contentType: 'image/png', body: TINY_PNG_BYTES });
    });
    await page.route('**/api/frames/*/thumbnail*', async route => {
      await route.fulfill({ status: 200, contentType: 'image/png', body: TINY_PNG_BYTES });
    });
    await page.route('**/api/projects', async route => {
      await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([p0Project]) });
    });
    await page.route('**/api/projects/active', async route => {
      await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(p0Project) });
    });
    await page.route('**/api/projects/bundle/*/map*', async route => {
      await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(MOCK_MAP_ARTIFACT) });
    });
    await page.route('**/api/dag/status', async route => {
      await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(mockDagStatus) });
    });
    await page.route('**/api/frames', async route => {
      await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([]) });
    });

    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto('/', { waitUntil: 'domcontentloaded' });

    // Verify Phase 0 ribbon badge shows consolidated map captures & END✔
    const p0Group = page.getByTestId('dag-phase-0');
    await expect(p0Group).toBeVisible({ timeout: 10000 });
    await expect(p0Group.getByTestId('dag-phase0-map-chip')).toContainText('2F');
    await expect(p0Group.getByTestId('dag-phase0-map-chip')).toContainText('END✔');

    // Verify DAG 0 completion summary panel displays consolidated _map.md metrics
    const p0Panel = page.getByTestId('p0-completion-chips-panel');
    await expect(p0Panel).toBeVisible({ timeout: 10000 });
    await expect(p0Panel.getByTestId('p0-map-summary-heading')).toContainText('DAG 0 COMPLETE — InsuranceApp_impact_map.md');
    await expect(p0Panel).toContainText('2 Captures');
    await expect(p0Panel).toContainText('8 OCR Lines');
    await expect(p0Panel).toContainText('Map: 143.1 KB');
    await expect(p0Panel).toContainText('map.json (strict_json)');
    await expect(p0Panel).toContainText('CODESCAN_MAP_END L18');
    await expect(p0Panel.getByTestId('p0-map-gap-count-pill')).toContainText('Gaps: 0');
    await expect(p0Panel.getByTestId('p0-map-audit-pill')).toContainText('100% VALID (8/8)');
    await expect(p0Panel.getByTestId('p0-map-totals-bar')).toContainText('98,696 TLC');
    await expect(p0Panel.getByTestId('p0-map-totals-bar')).toContainText('376');

    // Expand Part 1 mapped files inside the DAG 0 summary card
    await p0Panel.getByTestId('p0-part-files-toggle-1').click();
    await expect(p0Panel.getByTestId('p0-index-file-chip-1-1')).toContainText('launch.json');

    await page.screenshot({ path: 'test-results/dag0-map-completion-summary.png', fullPage: false });

    // Click "Inspect _map Captures & map.json" inside DAG 0 summary -> opens the 3-pane _map inspector!
    await p0Panel.getByTestId('p0-summary-inspect-map-btn').click();
    await expect(page.getByTestId('bundle-map-inspector-workspace')).toBeVisible({ timeout: 10000 });
    await expect(page.getByTestId('bundle-map-inspector-title')).toHaveText('InsuranceApp_impact_map.md');
  });

  test('clicking + New skips Create New Project modal and auto-detects bundle to run full DAG pipeline', async ({ page }) => {
    const autoRunRequests: Array<Record<string, any>> = [];
    let legacyCreateProjectCalled = false;

    await page.routeWebSocket('**/ws', ws => {
      ws.onMessage(() => {});
    });
    await page.route('**/api/**', async route => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ status: 'ok', frames: [], lines: [], total_lines: 0 }),
      });
    });
    await page.route('**/api/projects', async route => {
      if (route.request().method() === 'POST') {
        legacyCreateProjectCalled = true;
      }
      await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([]) });
    });
    await page.route('**/api/projects/active', async route => {
      await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(null) });
    });
    await page.route('**/api/projects/auto-create-and-run', async route => {
      const body = route.request().postDataJSON?.() ?? {};
      autoRunRequests.push(body);
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          status: 'started',
          pipeline: 'auto_new_project_full_dag',
          running: true,
          stages: ['markdown_file_change', 'open_part', 'initialize', 'capture_entire_markdown', 'post_capture_analyzer'],
          message: 'Auto-detecting bundle name, creating project, and launching full DAG pipeline (P0 -> P1 -> P2 -> P3)...',
        }),
      });
    });
    await page.route('**/api/device/info', async route => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ active_serial: 'PIXEL8-E2E', active_model: 'pixel_8' }),
      });
    });
    await page.route('**/api/dag/status', async route => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ running: false, auto_pipeline_running: autoRunRequests.length > 0, dag: { nodes: {}, groups: {} } }),
      });
    });

    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto('/', { waitUntil: 'domcontentloaded' });

    const collapsedRail = page.getByTestId('projects-collapsed-rail');
    if (await collapsedRail.isVisible().catch(() => false)) {
      await collapsedRail.click();
    }

    const newBtn = page.getByTestId('sidebar-new-project-btn');
    await expect(newBtn).toBeVisible({ timeout: 10000 });
    await newBtn.click();

    // Must NOT open any "Create New Project" modal dialog or prompt for a project name
    await expect(page.getByText('Create New Project')).toHaveCount(0);
    await expect(page.getByPlaceholder('e.g. Small-Fling Core')).toHaveCount(0);

    // Must immediately dispatch POST /api/projects/auto-create-and-run with async_run: true
    await expect.poll(() => autoRunRequests.length, { timeout: 5000 }).toBe(1);
    expect(autoRunRequests[0]).toMatchObject({
      async_run: true,
      serial: 'PIXEL8-E2E',
    });
    expect(legacyCreateProjectCalled).toBe(false);
  });

  test('Single-click expands file chip with color-coded validation chips & collapses others; double-click opens file in Analyzer & Sandbox IDE', async ({ page }) => {
    const mockPartId = 'proj_dixui_part1_e2e';
    let codescanGetHits = 0;

    const initialIndex = [
      {
        file_number: 1,
        path: 'DIXUI/.storybook/fonts.d.ts',
        normalized_path: 'DIXUI/.storybook/fonts.d.ts',
        short_name: 'fonts.d.ts',
        start_line: 3,
        end_line: 12,
        lines: 6,
        size: 122,
        type: '.ts',
        chars: 0,
        verification_status: 'mismatch',
        scanned: true,
        markers_paired: true,
        start_marker_detected: true,
        actual_start_line: 3,
        actual_end_line: 12,
        actual_lines: 7,
        actual_size: 160,
        actual_chars: 160,
        actual_type: '.ts',
        attribute_checks: {},
        mismatch_reasons: ['lines mismatch (7 vs 6)', 'size mismatch (160B vs 122B)'],
        source_frame_ids: ['frame_00001_00020'],
        source: 'bundle_map',
        index_populated: true,
      },
      {
        file_number: 2,
        path: 'DIXUI/.storybook/tsconfig.json',
        normalized_path: 'DIXUI/.storybook/tsconfig.json',
        short_name: 'tsconfig.json',
        start_line: 177,
        end_line: 189,
        lines: 9,
        size: 158,
        type: '.json',
        chars: 158,
        verification_status: 'matched',
        scanned: true,
        markers_paired: true,
        start_marker_detected: true,
        actual_start_line: 177,
        actual_end_line: 189,
        actual_lines: 9,
        actual_size: 158,
        actual_chars: 158,
        actual_type: '.json',
        attribute_checks: {
          start_line: { expected: 177, actual: 177, delta: 0, matched: true },
          end_line: { expected: 189, actual: 189, delta: 0, matched: true },
          lines: { expected: 9, actual: 9, delta: 0, matched: true },
          size: { expected: 158, actual: 158, delta: 0, matched: true },
          chars: { expected: 158, actual: 158, delta: 0, matched: true },
          type: { expected: '.json', actual: '.json', matched: true },
          path: { expected: 'DIXUI/.storybook/tsconfig.json', actual: 'DIXUI/.storybook/tsconfig.json', matched: true },
        },
        mismatch_reasons: [],
        source_frame_ids: ['frame_00175_00195'],
        source: 'bundle_map',
        index_populated: true,
      },
      {
        file_number: 3,
        path: 'DIXUI/src/components/FutureButton.tsx',
        normalized_path: 'DIXUI/src/components/FutureButton.tsx',
        short_name: 'FutureButton.tsx',
        start_line: 5600,
        end_line: 5650,
        lines: 46,
        size: 1420,
        type: '.tsx',
        chars: 1420,
        verification_status: 'pending',
        scanned: false,
        markers_paired: false,
        start_marker_detected: false,
        attribute_checks: {},
        mismatch_reasons: [],
        source: 'bundle_map',
        index_populated: true,
      },
    ];

    const hydratedIndexWithChecks = [
      {
        ...initialIndex[0],
        attribute_checks: {
          start_line: { expected: 3, actual: 3, delta: 0, matched: true },
          end_line: { expected: 12, actual: 12, delta: 0, matched: true },
          lines: { expected: 6, actual: 7, delta: 1, matched: false },
          size: { expected: 122, actual: 160, delta: 38, matched: false },
          chars: { expected: 0, actual: 160, delta: 0, matched: true },
          type: { expected: '.ts', actual: '.ts', matched: true },
          path: { expected: 'DIXUI/.storybook/fonts.d.ts', actual: 'DIxUI/.storybook/fonts.d.ts', matched: true },
        },
      },
      initialIndex[1],
      initialIndex[2],
    ];

    const mockProject = {
      id: mockPartId,
      name: 'DIXUI_impact_part1',
      description: 'Part 1 of DIXUI_impact',
      target_total_lines: 10471,
      status: 'active',
      is_active: 1,
      created_at: '2026-12-18T07:30:00',
      updated_at: '2026-12-18T12:20:00',
      frame_count: 10,
      line_count: 250,
      total_lines: 250,
      bundle_id: 'bundle_dixui_e2e',
      bundle_name: 'DIXUI_impact',
      part_number: 1,
      total_parts: 2,
      part_file_name: 'DIXUI_impact_part1.md',
      is_bundle_part: true,
      files_in_part: 3,
      declared_lines: 9959,
      declared_chars: 328400,
      part_size_kb: 320,
      codescan_index: initialIndex,
      codescan_index_summary: { total: 3, matched: 1, mismatch: 1, pending: 1, has_index: true },
    };

    await page.route('**/api/**', async route => {
      const url = route.request().url();
      if (url.includes(`/api/projects/${mockPartId}/codescan-index`)) {
        codescanGetHits += 1;
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            status: 'ok',
            project_id: mockPartId,
            part_number: 1,
            codescan_index: hydratedIndexWithChecks,
            codescan_index_summary: { total: 3, matched: 1, mismatch: 1, pending: 1, has_index: true },
          }),
        });
        return;
      }
      if (url.includes(`/api/analyzer/workspace/${mockPartId}/reproduced-markdown-block`)) {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            status: 'ok',
            file_path: 'DIXUI/.storybook/tsconfig.json',
            part_number: 1,
            start_md_line: 177,
            end_md_line: 189,
            lines: [
              { md_line: 177, part_line: 177, text: '<!-- CODESCAN_FILE_START path="DIXUI/.storybook/tsconfig.json" -->', role: 'start_tag' },
              { md_line: 179, part_line: 179, file_line: 1, text: '{', role: 'code' },
            ],
          }),
        });
        return;
      }
      if (url.includes(`/api/analyzer/workspace/${mockPartId}`)) {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            status: 'ok',
            project_id: mockPartId,
            vfs_files: [
              {
                path: 'DIXUI/.storybook/fonts.d.ts',
                normalized_path: 'DIXUI/.storybook/fonts.d.ts',
                ext: '.ts',
                content: 'declare module "*.woff2";\n',
                tag_start_md_line: 3,
                start_md_line: 5,
                end_md_line: 12,
                expected_lines: 6,
                actual_lines: 7,
                expected_size: 122,
                actual_size: 160,
                expected_chars: 0,
                actual_chars: 160,
                part_number: 1,
                source_frame_ids: ['frame_00001_00020'],
                tag_status: 'valid',
              },
              {
                path: 'DIXUI/.storybook/tsconfig.json',
                normalized_path: 'DIXUI/.storybook/tsconfig.json',
                ext: '.json',
                content: '{\n  "extends": "../tsconfig.json"\n}\n',
                tag_start_md_line: 177,
                start_md_line: 179,
                end_md_line: 189,
                expected_lines: 9,
                actual_lines: 9,
                expected_size: 158,
                actual_size: 158,
                expected_chars: 158,
                actual_chars: 158,
                part_number: 1,
                source_frame_ids: ['frame_00175_00195'],
                tag_status: 'valid',
              },
            ],
            diagnostics: [],
            compilation_summary: { error_count: 0, file_count: 2 },
            diff_files: [],
            ocr_scores: { raw_ocr_score: 97.6, fix_score: 80.0, combined_score: 91.0 },
          }),
        });
        return;
      }
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ status: 'ok', frames: [], lines: [], total_lines: 0 }),
      });
    });

    await page.route('**/api/projects', async route => {
      await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([mockProject]) });
    });
    await page.route('**/api/projects/active', async route => {
      await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(mockProject) });
    });
    await page.route('**/api/projects/bundle-maps', async route => {
      await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ status: 'ok', bundle_maps: {} }) });
    });
    await page.route('**/api/telemetry', async route => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          telemetry: {
            codescan_index: initialIndex,
            codescan_index_summary: mockProject.codescan_index_summary,
            codescan_index_project_id: mockPartId,
          },
          token_stats: {},
          alignment: {},
          document_summary: { total_lines: 250, verified_lines: 250 },
        }),
      });
    });
    await page.route('**/api/dag/status', async route => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ running: false, dag: { nodes: {}, groups: {} } }),
      });
    });

    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto('/', { waitUntil: 'domcontentloaded' });

    const collapsedRail = page.getByTestId('projects-collapsed-rail');
    if (await collapsedRail.isVisible().catch(() => false)) {
      await collapsedRail.click();
    }

    const bundleCard = page.getByTestId('project-bundle-card').first();
    await expect(bundleCard).toBeVisible({ timeout: 10000 });
    const partCard = bundleCard.getByTestId('bundle-part-card').first();
    if (!(await partCard.isVisible().catch(() => false))) {
      await bundleCard.getByTestId('bundle-toggle-parts-btn').click();
    }
    await expect(partCard).toBeVisible({ timeout: 10000 });
    const partChevron = partCard.getByTestId('part-files-chevron');
    if ((await partChevron.getAttribute('data-expanded')) !== 'true') {
      await partChevron.click();
    }

    const fileList = partCard.getByTestId('part-codescan-files-list-1');
    const chips = fileList.getByTestId('codescan-file-chip');
    await expect(chips).toHaveCount(3);

    const fontsChip = chips.nth(0);
    const tsconfigChip = chips.nth(1);
    const futureChip = chips.nth(2);

    // Measure original collapsed height of fonts.d.ts
    const fontsHeightBefore = (await fontsChip.boundingBox())!.height;
    await expect(fontsChip).toHaveAttribute('data-expanded', 'false');
    await expect(fontsChip.getByTestId('codescan-validation-details')).toHaveCount(0);

    // 1. Single-click fonts.d.ts -> loads validation details & expands height slightly with color-coded chips
    await fontsChip.click();
    await expect.poll(() => codescanGetHits, { timeout: 5000 }).toBeGreaterThanOrEqual(1);
    await expect(fontsChip).toHaveAttribute('data-expanded', 'true');
    const fontsDetails = fontsChip.getByTestId('codescan-validation-details');
    await expect(fontsDetails).toBeVisible();

    const fontsHeightExpanded = (await fontsChip.boundingBox())!.height;
    expect(fontsHeightExpanded).toBeGreaterThan(fontsHeightBefore + 20);
    expect(fontsHeightExpanded).toBeLessThan(fontsHeightBefore + 140);

    // Verify Green (pass), Red (fail), and Orange (other issue) tiny chips + mouseover tooltips
    const linesAttr = fontsDetails.locator('[data-attr-key="lines"]');
    await expect(linesAttr).toHaveAttribute('data-chip-state', 'fail');
    await expect(linesAttr).toHaveText('Ln 6≠7');
    await expect(linesAttr).toHaveAttribute('title', /Expected: 6 ln[\s\S]*Determined: 7 ln/);

    const sizeAttr = fontsDetails.locator('[data-attr-key="size"]');
    await expect(sizeAttr).toHaveAttribute('data-chip-state', 'fail');
    await expect(sizeAttr).toHaveText('Size 122B≠160B');
    await expect(sizeAttr).toHaveAttribute('title', /Expected: 122 B[\s\S]*Determined: 160 B/);

    const startAttr = fontsDetails.locator('[data-attr-key="start_line"]');
    await expect(startAttr).toHaveAttribute('data-chip-state', 'pass');
    await expect(startAttr).toHaveText('Start 3/3');

    const charsAttr = fontsDetails.locator('[data-attr-key="chars"]');
    await expect(charsAttr).toHaveAttribute('data-chip-state', 'warning');
    await expect(charsAttr).toHaveAttribute('title', /OTHER ISSUE[\s\S]*Expected: 0[\s\S]*Determined: 160 chars/);

    const pathAttr = fontsDetails.locator('[data-attr-key="path"]');
    await expect(pathAttr).toHaveAttribute('data-chip-state', 'warning');
    await expect(pathAttr).toHaveAttribute('title', /DIXUI\/\.storybook\/fonts\.d\.ts[\s\S]*DIxUI\/\.storybook\/fonts\.d\.ts/);

    await page.screenshot({ path: 'test-results/part-file-chip-expanded-validation.png', fullPage: false });

    // 2. Single-click FutureButton.tsx (unverified) -> collapses fonts.d.ts back to original height & shows Grey chips
    await futureChip.click();
    await expect(fontsChip).toHaveAttribute('data-expanded', 'false');
    await expect(fontsChip.getByTestId('codescan-validation-details')).toHaveCount(0);
    const fontsHeightAfterCollapse = (await fontsChip.boundingBox())!.height;
    expect(Math.abs(fontsHeightAfterCollapse - fontsHeightBefore)).toBeLessThanOrEqual(2);

    await expect(futureChip).toHaveAttribute('data-expanded', 'true');
    const futureDetails = futureChip.getByTestId('codescan-validation-details');
    await expect(futureDetails.locator('[data-attr-key="lines"]')).toHaveAttribute('data-chip-state', 'unverified');
    await expect(futureDetails.locator('[data-attr-key="size"]')).toHaveAttribute('data-chip-state', 'unverified');

    // 3. Double-click tsconfig.json -> switches view to Analyzer & Sandbox IDE and selects tsconfig.json in VFS tree!
    await tsconfigChip.dblclick();
    await expect(tsconfigChip).toHaveAttribute('data-expanded', 'true');
    await expect(futureChip).toHaveAttribute('data-expanded', 'false');

    const analyzerKeepalive = page.getByTestId('workspace-keepalive-analyzer-sandbox');
    await expect(analyzerKeepalive).toBeVisible({ timeout: 10000 });
    const analyzerWs = page.getByTestId('analyzer-sandbox-workspace');
    await expect(analyzerWs).toBeVisible({ timeout: 10000 });

    const vfsTsconfigItem = analyzerWs.locator('[data-vfs-tree-path="DIXUI/.storybook/tsconfig.json"]');
    await expect(vfsTsconfigItem).toBeVisible({ timeout: 10000 });
    await expect(vfsTsconfigItem).toHaveClass(/active/);

    await page.screenshot({ path: 'test-results/part-file-chip-dblclick-analyzer-ide.png', fullPage: false });
  });
});
