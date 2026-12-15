import { test, expect } from '@playwright/test';

const MOCK_CODESCAN_INDEX = [
  {
    file_number: 1,
    path: 'C:\\Projects\\Analyzer\\.vscode\\launch.json',
    normalized_path: '.vscode/launch.json',
    short_name: 'launch.json',
    start_line: 88,
    end_line: 239,
    lines: 148,
    size: 4170,
    type: '.json',
    chars: 4168,
    verification_status: 'matched',
    scanned: true,
    markers_paired: true,
    start_marker_detected: true,
    actual_start_line: 88,
    actual_end_line: 239,
    actual_lines: 148,
    actual_size: 4170,
    actual_chars: 4168,
    actual_type: '.json',
    attribute_checks: {
      start_line: { expected: 88, actual: 88, delta: 0, matched: true },
      end_line: { expected: 239, actual: 239, delta: 0, matched: true },
      lines: { expected: 148, actual: 148, delta: 0, matched: true },
      size: { expected: 4170, actual: 4170, delta: 0, matched: true },
      chars: { expected: 4168, actual: 4168, delta: 0, matched: true },
      type: { expected: '.json', actual: '.json', matched: true },
    },
    mismatch_reasons: [],
  },
  {
    file_number: 2,
    path: 'C:\\Projects\\Analyzer\\.vscode\\tasks.json',
    normalized_path: '.vscode/tasks.json',
    short_name: 'tasks.json',
    start_line: 245,
    end_line: 292,
    lines: 44,
    size: 885,
    type: '.json',
    chars: 885,
    verification_status: 'mismatch',
    scanned: true,
    markers_paired: true,
    start_marker_detected: true,
    actual_start_line: 245,
    actual_end_line: 292,
    actual_lines: 44,
    actual_size: 890,
    actual_chars: 890,
    actual_type: '.json',
    attribute_checks: {
      start_line: { expected: 245, actual: 245, delta: 0, matched: true },
      end_line: { expected: 292, actual: 292, delta: 0, matched: true },
      lines: { expected: 44, actual: 44, delta: 0, matched: true },
      size: { expected: 885, actual: 890, delta: 5, matched: false },
      chars: { expected: 885, actual: 890, delta: 5, matched: false },
      type: { expected: '.json', actual: '.json', matched: true },
    },
    mismatch_reasons: ['size mismatch (890B vs 885B)', 'chars mismatch (890 vs 885)'],
  },
  {
    file_number: 3,
    path: 'C:\\Projects\\Analyzer\\e2e\\helpers\\copilotPlaywrightRunner.ts',
    normalized_path: 'e2e/helpers/copilotPlaywrightRunner.ts',
    short_name: 'copilotPlaywrightRunner.ts',
    start_line: 298,
    end_line: 446,
    lines: 145,
    size: 5109,
    type: '.ts',
    chars: 0,
    verification_status: 'pending',
    scanned: false,
    markers_paired: false,
    start_marker_detected: false,
    mismatch_reasons: [],
  },
];

const MOCK_SUMMARY = {
  total: 3,
  matched: 1,
  mismatch: 1,
  pending: 1,
  has_index: true,
};

test.describe('Left Sidebar CODESCAN_INDEX Expandable Part Chips & Live VFS Verification Colors', () => {
  test('expands part chevron (> to v), shows filenames with mouseover full path, attribute chips, and green/red/grey verification states', async ({ page }) => {
    const mockProject = {
      id: 'proj_analyzer_p1',
      name: 'Analyzer_monolythic_part1.md',
      description: 'Part 1 of 4',
      target_total_lines: 25876,
      status: 'active',
      is_active: 1,
      created_at: '2026-12-13T10:00:00',
      updated_at: '2026-12-13T10:00:00',
      frame_count: 15,
      line_count: 295,
      verified_lines: 295,
      total_lines: 295,
      bundle_id: 'bundle_analyzer_monolythic',
      bundle_name: 'Analyzer_monolythic',
      part_number: 1,
      total_parts: 2,
      part_file_name: 'Analyzer_monolythic_part1.md',
      is_bundle_part: true,
      declared_files_in_part: 3,
      files_in_part: 3,
      total_project_files: 6,
      declared_part_size_kb: 1003.1,
      part_size_kb: 1003.1,
      declared_part_lines: 25876,
      declared_lines: 25876,
      declared_part_chars: 1027073,
      declared_chars: 1027073,
      codescan_index: MOCK_CODESCAN_INDEX,
      codescan_index_summary: MOCK_SUMMARY,
    };

    const mockMultipart = {
      auto_chain_enabled: true,
      is_multipart: true,
      bundle_id: 'bundle_analyzer_monolythic',
      base_prefix: 'Analyzer_monolythic',
      current_part: 1,
      total_parts: 2,
      active_file_name: 'Analyzer_monolythic_part1.md',
      available_parts: [1, 2],
      predetermined_parts: [
        {
          file_name: 'Analyzer_monolythic_part1.md',
          part_number: 1,
          total_parts: 2,
          status: 'scanning',
          files_in_part: 3,
          part_size_kb: 1003.1,
          declared_lines: 25876,
          declared_chars: 1027073,
          header_verified: true,
          codescan_index: MOCK_CODESCAN_INDEX,
          codescan_index_summary: MOCK_SUMMARY,
        },
        {
          file_name: 'Analyzer_monolythic_part2.md',
          part_number: 2,
          total_parts: 2,
          status: 'pending',
          files_in_part: 3,
          part_size_kb: 980.0,
          declared_lines: 22000,
          declared_chars: 910000,
          header_verified: true,
          codescan_index: [
            {
              file_number: 1,
              path: 'C:\\Projects\\Analyzer\\src\\App.tsx',
              normalized_path: 'src/App.tsx',
              short_name: 'App.tsx',
              start_line: 60,
              end_line: 420,
              lines: 357,
              size: 14200,
              type: '.tsx',
              chars: 0,
              verification_status: 'pending',
            },
          ],
          codescan_index_summary: { total: 1, matched: 0, mismatch: 0, pending: 1, has_index: true },
        },
      ],
      bundle_totals: {
        total_parts: 2,
        total_project_files: 6,
        total_bundle_size_kb: 1983.1,
        total_bundle_lines: 47876,
        total_bundle_chars: 1937073,
      },
    };

    // Isolate WebSocket & unmocked background polling routes from any live backend on port 8000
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
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify([mockProject]),
      });
    });
    await page.route('**/api/projects/active', async route => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(mockProject),
      });
    });
    await page.route('**/api/dag/multipart/status', async route => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ status: 'ok', multipart_state: mockMultipart }),
      });
    });
    await page.route('**/api/device/alignment', async route => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          status: 'aligned',
          is_aligned: true,
          file_name: 'Analyzer_monolythic_part1.md',
          part_number: 1,
          total_parts: 2,
          is_multipart: true,
        }),
      });
    });
    await page.route('**/api/dag/config/headless-mode', async route => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ headless_mode: false }),
      });
    });
    await page.route('**/api/dag/status', async route => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ running: false, nodes: {}, groups: {} }),
      });
    });
    await page.route('**/api/telemetry', async route => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          phase: 'STANDBY',
          current_top_line: 245,
          current_bottom_line: 295,
          target_total_lines: 25876,
          codescan_index: MOCK_CODESCAN_INDEX,
          codescan_index_summary: MOCK_SUMMARY,
        }),
      });
    });

    await page.goto('/', { waitUntil: 'domcontentloaded' });

    // Ensure the left sidebar is open (if collapsed on startup, click to expand)
    const collapsedRail = page.getByTestId('projects-collapsed-rail');
    if (await collapsedRail.isVisible().catch(() => false)) {
      await collapsedRail.click();
    }

    // 1. Verify top strip part chevron (> -> v) expands Part 1 files
    const stripChevron1 = page.getByTestId('strip-part-chevron-1');
    await expect(stripChevron1).toBeVisible({ timeout: 10000 });
    await expect(stripChevron1).toHaveAttribute('data-expanded', 'false');
    await stripChevron1.click();
    await expect(stripChevron1).toHaveAttribute('data-expanded', 'true');

    const stripList = page.getByTestId('predetermined-parts-strip').getByTestId('part-codescan-files-list-1');
    await expect(stripList).toBeVisible();
    await expect(stripList.getByTestId('codescan-file-chip')).toHaveCount(3);
    // Collapse strip again so we cleanly test the main bundle-part-card chevron next
    await stripChevron1.click();
    await expect(stripChevron1).toHaveAttribute('data-expanded', 'false');

    // 2. Ensure the bundle parts drawer is expanded (avoid racing with auto-expand useEffect),
    // then click the part chevron to the left of MD 1 / 2
    const drawer = page.getByTestId('bundle-parts-drawer');
    const toggleBtn = page.getByTestId('bundle-toggle-parts-btn');
    await expect(toggleBtn).toBeVisible({ timeout: 10000 });
    const toggleLabel = ((await toggleBtn.textContent()) || '').trim();
    if (!toggleLabel.includes('Hide Queue')) {
      await toggleBtn.click();
    }
    await expect(drawer).toBeVisible({ timeout: 10000 });
    const partCard = page.getByTestId('bundle-part-card').first();
    await expect(partCard).toBeVisible({ timeout: 10000 });
    const partChevron = partCard.getByTestId('part-files-chevron');
    await expect(partChevron).toBeVisible();
    await expect(partChevron).toHaveAttribute('data-expanded', 'false');

    await partChevron.click();
    await expect(partChevron).toHaveAttribute('data-expanded', 'true');

    const fileList = partCard.getByTestId('part-codescan-files-list-1');
    await expect(fileList).toBeVisible();
    const chips = fileList.getByTestId('codescan-file-chip');
    await expect(chips).toHaveCount(3);

    // 3. Verify File #1 (matched -> green border, short name, mouseover full path, all attributes)
    const chip1 = chips.nth(0);
    await expect(chip1).toHaveAttribute('data-verification-status', 'matched');
    await expect(chip1.getByTestId('codescan-file-name')).toHaveText('launch.json');
    await expect(chip1.getByTestId('codescan-file-name')).toHaveAttribute(
      'title',
      'C:\\Projects\\Analyzer\\.vscode\\launch.json'
    );
    await expect(chip1.getByTestId('codescan-attr-number')).toHaveText('#1');
    await expect(chip1.getByTestId('codescan-attr-startline')).toHaveText('S:88');
    await expect(chip1.getByTestId('codescan-attr-endline')).toHaveText('E:239');
    await expect(chip1.getByTestId('codescan-attr-lines')).toHaveText('148 ln');
    await expect(chip1.getByTestId('codescan-attr-size')).toContainText('KB');
    await expect(chip1.getByTestId('codescan-attr-type')).toHaveText('.json');
    await expect(chip1.getByTestId('codescan-attr-chars')).toContainText('4,168 ch');
    const chip1Border = await chip1.evaluate(el => getComputedStyle(el).borderColor);
    expect(chip1Border).toBe('rgb(34, 197, 94)'); // #22c55e green border!

    // 4. Verify File #2 (mismatch -> red highlight & mismatch note)
    const chip2 = chips.nth(1);
    await expect(chip2).toHaveAttribute('data-verification-status', 'mismatch');
    await expect(chip2.getByTestId('codescan-file-name')).toHaveText('tasks.json');
    await expect(chip2.getByTestId('codescan-file-mismatch-note')).toContainText('size mismatch');
    const chip2Border = await chip2.evaluate(el => getComputedStyle(el).borderColor);
    expect(chip2Border).toBe('rgb(248, 81, 73)'); // #f85149 red border!
    const chip2Bg = await chip2.evaluate(el => getComputedStyle(el).backgroundColor);
    expect(chip2Bg).toContain('248, 81, 73');

    // 5. Verify File #3 (pending -> grey color)
    const chip3 = chips.nth(2);
    await expect(chip3).toHaveAttribute('data-verification-status', 'pending');
    await expect(chip3.getByTestId('codescan-file-name')).toHaveText('copilotPlaywrightRunner.ts');
    await expect(chip3.getByTestId('codescan-file-name')).toHaveAttribute(
      'title',
      'C:\\Projects\\Analyzer\\e2e\\helpers\\copilotPlaywrightRunner.ts'
    );
    const chip3Color = await chip3.getByTestId('codescan-file-name').evaluate(el => getComputedStyle(el).color);
    expect(chip3Color).toBe('rgb(139, 148, 158)'); // #8b949e grey!

    // 6. Verify queued Part 2 chevron ALSO expands preemptive P0 indexed files!
    const queuedCard = page.getByTestId('bundle-queued-part-card').first();
    await expect(queuedCard).toBeVisible();
    const queuedChevron = queuedCard.getByTestId('part-files-chevron');
    await queuedChevron.click();
    await expect(queuedChevron).toHaveAttribute('data-expanded', 'true');
    const queuedList = queuedCard.getByTestId('part-codescan-files-list-2');
    await expect(queuedList.getByTestId('codescan-file-name')).toHaveText('App.tsx');

    // Capture full visual screenshot of the expanded sidebar with matched (green), mismatch (red), and pending (grey) chips
    await page.screenshot({ path: 'test-results/sidebar-codescan-index-verified.png', fullPage: false });
  });

  test('isolates part files by codescan_index_project_id so another part cannot leak into Part 1', async ({ page }) => {
    const part1Project = {
      id: 'proj_dixui_part1',
      name: 'DIXUI_impact_typescript-frontend_part1',
      description: 'Part 1 of 13',
      status: 'idle',
      is_active: true,
      bundle_id: 'bundle_dixui',
      bundle_name: 'DIXUI_impact_typescript-frontend',
      part_number: 1,
      total_parts: 13,
      part_file_name: 'DIXUI_impact_typescript-frontend_part1.md',
      frame_count: 0,
      line_count: 0,
      total_lines: 0,
      verified_lines: 0,
      target_total_lines: 223,
      declared_part_lines: 223,
      declared_files_in_part: 2,
      declared_part_size_kb: 8.1,
      declared_part_chars: 8297,
      codescan_index: [
        {
          file_number: 1,
          path: 'DIXUI\\.storybook\\fonts.d.ts',
          normalized_path: 'DIXUI/.storybook/fonts.d.ts',
          short_name: 'fonts.d.ts',
          start_line: 41,
          end_line: 50,
          lines: 6,
          size: 190,
          type: '.ts',
          chars: 0,
          verification_status: 'pending',
        },
        {
          file_number: 7,
          path: 'DIXUI\\public\\no-cache\\web.config',
          normalized_path: 'DIXUI/public/no-cache/web.config',
          short_name: 'web.config',
          start_line: 311,
          end_line: 321,
          lines: 7,
          size: 280,
          type: '.config',
          chars: 0,
          verification_status: 'pending',
        },
      ],
      codescan_index_summary: { total: 2, matched: 0, mismatch: 0, pending: 2, has_index: true },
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
      await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([part1Project]) });
    });
    await page.route('**/api/projects/active', async route => {
      await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(part1Project) });
    });
    await page.route('**/api/dag/multipart/status', async route => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          status: 'ok',
          multipart_state: {
            is_multipart: true,
            bundle_id: 'bundle_dixui',
            base_prefix: 'DIXUI_impact_typescript-frontend',
            current_part: 1,
            total_parts: 13,
            predetermined_parts: [
              {
                part_number: 1,
                total_parts: 13,
                file_name: 'DIXUI_impact_typescript-frontend_part1.md',
                files_in_part: 2,
                declared_lines: 223,
                codescan_index: part1Project.codescan_index,
                codescan_index_summary: part1Project.codescan_index_summary,
              },
            ],
          },
        }),
      });
    });
    // Telemetry intentionally carries a DIFFERENT project's codescan_index (Part 3's ProductService.ts)!
    await page.route('**/api/telemetry', async route => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          phase: 'STANDBY',
          codescan_index_project_id: 'proj_dixui_part3_different',
          codescan_index: [
            {
              file_number: 19,
              path: 'DIXUI\\src\\services\\ProductService.ts',
              normalized_path: 'DIXUI/src/services/ProductService.ts',
              short_name: 'ProductService.ts',
              start_line: 1030,
              end_line: 1065,
              lines: 32,
              size: 1151,
              verification_status: 'pending',
            },
          ],
          codescan_index_summary: { total: 1, matched: 0, mismatch: 0, pending: 1, has_index: true },
        }),
      });
    });

    await page.goto('/', { waitUntil: 'domcontentloaded' });
    const collapsedRail = page.getByTestId('projects-collapsed-rail');
    if (await collapsedRail.isVisible().catch(() => false)) {
      await collapsedRail.click();
    }

    const drawer = page.getByTestId('bundle-parts-drawer');
    const toggleBtn = page.getByTestId('bundle-toggle-parts-btn');
    await expect(toggleBtn).toBeVisible({ timeout: 10000 });
    if (!(((await toggleBtn.textContent()) || '').includes('Hide Queue'))) {
      await toggleBtn.click();
    }
    await expect(drawer).toBeVisible({ timeout: 10000 });

    const partCard = page.getByTestId('bundle-part-card').first();
    await partCard.getByTestId('part-files-chevron').click();
    const fileList = partCard.getByTestId('part-codescan-files-list-1');
    await expect(fileList).toBeVisible();
    const names = await fileList.getByTestId('codescan-file-name').allTextContents();
    expect(names).toEqual(['fonts.d.ts', 'web.config']);
    expect(names).not.toContain('ProductService.ts');
  });

  test('groups typescript-frontend and shared-config tech-stack parts into ONE unified DIXUI_impact bundle with stack badges', async ({ page }) => {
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
          start_line: 41,
          end_line: 50,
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
          start_line: 30,
          end_line: 70,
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
    await page.route('**/api/dag/multipart/status', async route => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          status: 'ok',
          multipart_state: {
            is_multipart: true,
            bundle_id: 'bundle_dixui_impact',
            base_prefix: 'DIXUI_impact',
            category_folder: 'FICUS_Platform',
            tech_stack_folders: ['typescript-frontend', 'shared-config'],
            current_part: 1,
            total_parts: 2,
            predetermined_parts: [
              {
                part_number: 1,
                stack_part_number: 1,
                stack_total_parts: 1,
                tech_stack_folder: 'typescript-frontend',
                total_parts: 2,
                file_name: 'DIXUI_impact_typescript-frontend_part1.md',
                codescan_index: fePart1.codescan_index,
                codescan_index_summary: fePart1.codescan_index_summary,
              },
              {
                part_number: 2,
                stack_part_number: 1,
                stack_total_parts: 1,
                tech_stack_folder: 'shared-config',
                total_parts: 2,
                file_name: 'DIXUI_impact_shared-config_part1.md',
                codescan_index: cfgPart1.codescan_index,
                codescan_index_summary: cfgPart1.codescan_index_summary,
              },
            ],
          },
        }),
      });
    });

    await page.goto('/', { waitUntil: 'domcontentloaded' });
    const collapsedRail = page.getByTestId('projects-collapsed-rail');
    if (await collapsedRail.isVisible().catch(() => false)) {
      await collapsedRail.click();
    }

    // Both tech-stack folders must appear under ONE unified bundle card
    await expect(page.getByTestId('project-bundle-card')).toHaveCount(1);
    const drawer = page.getByTestId('bundle-parts-drawer');
    const toggleBtn = page.getByTestId('bundle-toggle-parts-btn');
    await expect(toggleBtn).toBeVisible({ timeout: 10000 });
    if (!(((await toggleBtn.textContent()) || '').includes('Hide Queue'))) {
      await toggleBtn.click();
    }
    await expect(drawer).toBeVisible({ timeout: 10000 });

    await expect(drawer.getByTestId('bundle-part-card')).toHaveCount(2);
    await expect(drawer.getByTestId('part-tech-stack-badge-1')).toHaveText('typescript-frontend');
    await expect(drawer.getByTestId('part-tech-stack-badge-2')).toHaveText('shared-config');
  });

  test('Phase 0 DAG ribbon displays 0 Bundle -> 0b Header -> 0c DirTree -> 0d Index with Stop Gate inspectors', async ({ page }) => {
    const p0Project = {
      id: 'proj_dixui_p0_1',
      name: 'DIXUI_impact_part1.md',
      bundle_id: 'bundle_dixui_impact',
      bundle_name: 'DIXUI_impact',
      part_number: 1,
      total_parts: 9,
      part_file_name: 'DIXUI_impact_part1.md',
      status: 'active',
      is_active: true,
      target_total_lines: 320,
      line_count: 40,
      max_line: 40,
      frame_count: 2,
      declared_files_in_part: 9,
      total_project_files: 543,
      declared_part_size_kb: 12.4,
      declared_part_lines: 320,
      declared_part_chars: 12700,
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
            title: 'Bundle Detect & Preamble Capture',
            nodes: ['markdown_file_change', 'part_metadata_scan', 'part_directory_structure', 'part_codescan_index'],
            status: 'completed',
          },
        },
        nodes: {
          markdown_file_change: { id: 'markdown_file_change', status: 'completed', total_parts: 9, current_part: 1 },
          part_metadata_scan: {
            id: 'part_metadata_scan',
            status: 'completed',
            total_parts: 9,
            verified_parts_count: 1,
            total_preamble_frames_saved: 2,
            parts_metadata: [
              {
                part_number: 1,
                total_parts: 9,
                part_label: '1 of 9',
                files_in_part: 9,
                part_size_label: '12.4 KB',
                declared_lines: 320,
                declared_chars: 12700,
                preamble_frames_saved: 2,
                header_verified: true,
                attempts: 1,
              },
            ],
          },
          part_directory_structure: {
            id: 'part_directory_structure',
            status: 'completed',
            total_parts: 9,
            parts_processed_count: 1,
            total_directory_files: 9,
            latest_file_ranges: [
              { path: '.storybook/fonts.d.ts', short_name: 'fonts.d.ts', start_line: 41, end_line: 50, has_line_range: true },
              { path: 'src/App.tsx', short_name: 'App.tsx', start_line: 361, end_line: 410, has_line_range: true },
            ],
            parts_directory_structure: [
              {
                part_number: 1,
                part_label: '1 of 9',
                dir_file_count: 9,
                header_files_in_part: 9,
                ranged_file_count: 9,
                count_matched: true,
                status: 'matched',
              },
            ],
          },
          part_codescan_index: {
            id: 'part_codescan_index',
            status: 'completed',
            total_parts: 9,
            indexed_parts_count: 1,
            total_preamble_frames_saved: 2,
            total_indexed_files: 9,
            stop_gate_active: true,
            last_index_end_line: 40,
            last_stop_gate_reason: 'Stopped at <!-- CODESCAN_INDEX_END --> (Line 40) — 2 preamble frame(s) captured',
            parts_index_summary: [
              {
                part_number: 1,
                part_label: '1 of 9',
                preamble_frames_saved: 2,
                dir_structure_files_count: 9,
                codescan_index_count: 9,
                codescan_index_end_line: 40,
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
          { id: 'part_codescan_index->part_metadata_scan', from: 'part_codescan_index', to: 'part_metadata_scan', enabled: true, is_loopback: true },
          { id: 'part_codescan_index->init_end', from: 'part_codescan_index', to: 'init_end', enabled: true },
          { id: 'markdown_file_change->init_end', from: 'markdown_file_change', to: 'init_end', enabled: true },
        ],
      },
    };

    await page.route('**/api/**', async route => {
      await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ status: 'ok' }) });
    });
    await page.route('**/api/projects', async route => {
      await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([p0Project]) });
    });
    await page.route('**/api/projects/active', async route => {
      await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(p0Project) });
    });
    await page.route('**/api/dag/status', async route => {
      await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(mockDagStatus) });
    });
    await page.route('**/api/frames', async route => {
      await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([]) });
    });

    await page.goto('/', { waitUntil: 'domcontentloaded' });

    const p0Group = page.getByTestId('dag-phase-0');
    await expect(p0Group).toBeVisible({ timeout: 10000 });
    await expect(p0Group.getByTestId('dag-ribbon-node-markdown_file_change')).toBeVisible();
    await expect(p0Group.getByTestId('dag-ribbon-node-part_metadata_scan')).toBeVisible();
    await expect(p0Group.getByTestId('dag-ribbon-node-part_directory_structure')).toBeVisible();
    await expect(p0Group.getByTestId('dag-ribbon-node-part_codescan_index')).toBeVisible();
    await expect(p0Group.getByTestId('dag-phase0-preamble-chip')).toContainText('2F');
    await expect(p0Group.getByTestId('dag-phase0-preamble-chip')).toContainText('END✔');

    // Click Node 0c (DirTree) and inspect extracted files + [Lstart-Lend] ranges
    await p0Group.getByTestId('dag-ribbon-node-part_directory_structure').click();
    const dirModal = page.getByTestId('dag-node-popover-part_directory_structure');
    await expect(dirModal).toBeVisible();
    const dirInspector = dirModal.getByTestId('part-directory-structure-inspector');
    await expect(dirInspector).toBeVisible();
    await expect(dirInspector).toContainText('.storybook/fonts.d.ts');
    await expect(dirInspector).toContainText('[L41-L50]');
    await expect(dirInspector).toContainText('MATCH');
    await dirModal.getByRole('button', { name: 'Close node modal' }).click();
    await expect(dirModal).toBeHidden();

    // Click Node 0d (Index & Stop) and inspect CODESCAN_INDEX_END Stop Gate banner
    await p0Group.getByTestId('dag-ribbon-node-part_codescan_index').click();
    const idxModal = page.getByTestId('dag-node-popover-part_codescan_index');
    await expect(idxModal).toBeVisible();
    const idxInspector = idxModal.getByTestId('part-codescan-index-inspector');
    await expect(idxInspector).toBeVisible();
    await expect(idxModal.getByTestId('p0-stop-gate-banner')).toContainText('CODESCAN_INDEX_END');
    await expect(idxInspector).toContainText('2F');
    await expect(idxInspector).toContainText('9→9');
    await expect(idxInspector).toContainText('MATCHED');
  });

  test('auto-flips chevron (> to v) on DirTree OCR intake, merges index into same file node, and displays 4-color P0 chips (grey/green/orange/red)', async ({ page }) => {
    const bundleId = 'bundle_insuranceapp';
    const part1Initial = {
      id: 'proj_ins_p1',
      name: 'InsuranceApp_part1.md',
      description: 'Part 1 of 4',
      target_total_lines: 300,
      status: 'active',
      is_active: 1,
      created_at: '2026-12-14T21:30:00Z',
      updated_at: '2026-12-14T21:30:00Z',
      frame_count: 0,
      line_count: 0,
      verified_lines: 0,
      total_lines: 0,
      bundle_id: bundleId,
      bundle_name: 'InsuranceApp',
      part_number: 1,
      total_parts: 4,
      part_file_name: 'InsuranceApp_part1.md',
      is_bundle_part: true,
      files_in_part: 2,
      total_project_files: 8,
      part_size_kb: 18.4,
      declared_lines: 300,
      declared_chars: 18800,
      codescan_index: [],
      codescan_index_summary: { total: 0, matched: 0, mismatch: 0, pending: 0, has_index: false },
    };

    const p0CompletedDagStatus = {
      status: 'success',
      dag: {
        groups: {
          markdown_file_change: {
            id: 'markdown_file_change',
            title: 'Bundle Detect & Preamble Capture',
            nodes: ['markdown_file_change', 'part_metadata_scan', 'part_directory_structure', 'part_codescan_index'],
            status: 'completed',
            p0_parts_summary: [
              // Part 1: 100% Matched -> GREEN
              {
                part_number: 1,
                total_parts: 4,
                file_name: 'InsuranceApp_part1.md',
                files_in_part: 2,
                total_project_files: 8,
                part_size_kb: 18.4,
                declared_lines: 300,
                declared_chars: 18800,
                preamble_frames_saved: 3,
                preamble_sections_captured: ['header', 'directory_structure', 'codescan_index'],
                overall_p0_status: 'matched',
                header_status: 'matched',
                header_match_pct: 100,
                dir_tree_status: 'matched',
                dir_tree_match_pct: 100,
                codescan_index_status: 'matched',
                codescan_index_match_pct: 100,
                directory_structure: {
                  has_directory_structure: true,
                  file_count: 2,
                  ranged_file_count: 2,
                  raw_tree: '.\n└── InsuranceApp/\n    ├── src/App.ts [L92-L120]\n    └── src/api.ts [L125-L180]',
                  file_ranges: [
                    { path: 'InsuranceApp/src/App.ts', normalized_path: 'InsuranceApp/src/App.ts', short_name: 'App.ts', start_line: 92, end_line: 120, has_line_range: true },
                    { path: 'InsuranceApp/src/api.ts', normalized_path: 'InsuranceApp/src/api.ts', short_name: 'api.ts', start_line: 125, end_line: 180, has_line_range: true },
                  ],
                  verification_status: 'matched',
                  match_pct: 100,
                },
                codescan_index: [
                  {
                    file_number: 295,
                    path: 'C:\\Projects\\InsuranceApp\\src\\App.ts',
                    normalized_path: 'InsuranceApp/src/App.ts',
                    short_name: 'App.ts',
                    start_line: 92,
                    end_line: 120,
                    lines: 29,
                    size: 1240,
                    verification_status: 'pending',
                    p0_verification_status: 'matched',
                    p0_match_pct: 100,
                    index_populated: true,
                  },
                ],
              },
              // Part 2: <100% Partial Match -> ORANGE
              {
                part_number: 2,
                total_parts: 4,
                file_name: 'InsuranceApp_part2.md',
                files_in_part: 2,
                total_project_files: 8,
                part_size_kb: 14.2,
                declared_lines: 240,
                declared_chars: 14500,
                preamble_frames_saved: 2,
                preamble_sections_captured: ['header', 'directory_structure', 'codescan_index'],
                overall_p0_status: 'partial',
                header_status: 'partial',
                header_match_pct: 75,
                dir_tree_status: 'partial',
                dir_tree_match_pct: 50,
                codescan_index_status: 'partial',
                codescan_index_match_pct: 60,
                directory_structure: {
                  has_directory_structure: true,
                  file_count: 1,
                  ranged_file_count: 1,
                  file_ranges: [{ path: 'InsuranceApp/src/auth.ts', short_name: 'auth.ts', start_line: 50, end_line: 110, has_line_range: true }],
                  verification_status: 'partial',
                  match_pct: 50,
                },
                codescan_index: [
                  {
                    file_number: 297,
                    path: 'C:\\Projects\\InsuranceApp\\src\\auth.ts',
                    normalized_path: 'InsuranceApp/src/auth.ts',
                    short_name: 'auth.ts',
                    start_line: 55,
                    end_line: 110,
                    lines: 56,
                    size: 2100,
                    verification_status: 'pending',
                    p0_verification_status: 'partial',
                    p0_match_pct: 60,
                    p0_mismatch_reasons: ['DirTree [L50-L110] != Index [L55-L110]'],
                    index_populated: true,
                  },
                ],
              },
              // Part 3: Undetermined -> GREY
              {
                part_number: 3,
                total_parts: 4,
                file_name: 'InsuranceApp_part3.md',
                files_in_part: 0,
                part_size_kb: 0,
                declared_lines: 0,
                declared_chars: 0,
                preamble_frames_saved: 0,
                overall_p0_status: 'undetermined',
                header_status: 'undetermined',
                dir_tree_status: 'undetermined',
                codescan_index_status: 'undetermined',
                codescan_index: [
                  {
                    file_number: 298,
                    path: 'C:\\Projects\\InsuranceApp\\src\\pending.ts',
                    normalized_path: 'InsuranceApp/src/pending.ts',
                    short_name: 'pending.ts',
                    start_line: 40,
                    end_line: 88,
                    lines: 49,
                    size: 1620,
                    verification_status: 'pending',
                    p0_verification_status: 'undetermined',
                    index_populated: true,
                  },
                ],
              },
              // Part 4: Error during verification -> RED
              {
                part_number: 4,
                total_parts: 4,
                file_name: 'InsuranceApp_part4.md',
                files_in_part: 2,
                part_size_kb: 11.0,
                declared_lines: 180,
                declared_chars: 11200,
                preamble_frames_saved: 1,
                overall_p0_status: 'error',
                header_status: 'error',
                dir_tree_status: 'error',
                codescan_index_status: 'error',
                codescan_index: [
                  {
                    file_number: 299,
                    path: 'C:\\Projects\\InsuranceApp\\src\\broken.ts',
                    normalized_path: 'InsuranceApp/src/broken.ts',
                    short_name: 'broken.ts',
                    start_line: 30,
                    end_line: 70,
                    lines: 41,
                    size: 980,
                    verification_status: 'pending',
                    p0_verification_status: 'error',
                    p0_mismatch_reasons: ['Verification error: OCR timeout'],
                    index_populated: true,
                  },
                ],
              },
            ],
          },
        },
        nodes: {
          markdown_file_change: { id: 'markdown_file_change', status: 'completed', total_parts: 4, current_part: 1 },
          part_metadata_scan: { id: 'part_metadata_scan', status: 'completed', total_parts: 4, verified_parts_count: 3 },
          part_directory_structure: { id: 'part_directory_structure', status: 'completed', total_parts: 4, parts_processed_count: 4 },
          part_codescan_index: { id: 'part_codescan_index', status: 'completed', total_parts: 4, indexed_parts_count: 4, total_preamble_frames_saved: 6, stop_gate_active: true },
        },
        edges: [],
      },
    };

    let activeWs: any = null;
    await page.routeWebSocket('**/ws', ws => {
      activeWs = ws;
      ws.onMessage(() => {});
    });

    let serveCompletedDag = false;
    await page.route('**/api/**', async route => {
      await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ status: 'ok', frames: [], lines: [], total_lines: 0 }) });
    });
    await page.route('**/api/projects', async route => {
      await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([part1Initial]) });
    });
    await page.route('**/api/projects/active', async route => {
      await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(part1Initial) });
    });
    await page.route('**/api/dag/multipart/status', async route => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          status: 'ok',
          multipart_state: {
            is_multipart: true,
            bundle_id: bundleId,
            base_prefix: 'InsuranceApp',
            current_part: 1,
            total_parts: 4,
            predetermined_parts: [
              { part_number: 1, total_parts: 4, file_name: 'InsuranceApp_part1.md', files_in_part: 2, part_size_kb: 18.4, declared_lines: 300, declared_chars: 18800, header_verified: true },
              { part_number: 2, total_parts: 4, file_name: 'InsuranceApp_part2.md', files_in_part: 2, part_size_kb: 14.2, declared_lines: 240, declared_chars: 14500, header_verified: true },
              { part_number: 3, total_parts: 4, file_name: 'InsuranceApp_part3.md', files_in_part: 0, header_verified: false },
              { part_number: 4, total_parts: 4, file_name: 'InsuranceApp_part4.md', files_in_part: 2, header_verified: false },
            ],
          },
        }),
      });
    });
    await page.route('**/api/dag/status', async route => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(serveCompletedDag ? p0CompletedDagStatus : { running: false, dag: { nodes: {}, groups: {} } }),
      });
    });

    await page.goto('/', { waitUntil: 'domcontentloaded' });
    const collapsedRail = page.getByTestId('projects-collapsed-rail');
    if (await collapsedRail.isVisible().catch(() => false)) {
      await collapsedRail.click();
    }

    // Open bundle drawer and confirm Part 1 chevron starts pointing RIGHT (collapsed)
    const toggleBtn = page.getByTestId('bundle-toggle-parts-btn');
    await expect(toggleBtn).toBeVisible({ timeout: 10000 });
    if (!(((await toggleBtn.textContent()) || '').includes('Hide Queue'))) {
      await toggleBtn.click();
    }
    const part1Card = page.getByTestId('bundle-part-card').first();
    const part1Chevron = part1Card.getByTestId('part-files-chevron');
    await expect(part1Chevron).toHaveAttribute('data-expanded', 'false');

    // Step A: Emit Node 0c Directory Structure completion via WebSocket -> chevron MUST auto-flip > to v!
    await expect.poll(() => Boolean(activeWs)).toBe(true);
    activeWs.send(JSON.stringify({
      type: 'part_directory_structure_updated',
      project_id: 'proj_ins_p1',
      bundle_id: bundleId,
      part_number: 1,
      total_parts: 4,
      file_name: 'InsuranceApp_part1.md',
      auto_expand_chevron: true,
      directory_structure: {
        has_directory_structure: true,
        file_count: 2,
        ranged_file_count: 2,
        raw_tree: '.\n└── InsuranceApp/\n    ├── src/App.ts [L92-L120]\n    └── src/api.ts [L125-L180]',
        file_ranges: [
          { path: 'InsuranceApp/src/App.ts', normalized_path: 'InsuranceApp/src/App.ts', short_name: 'App.ts', start_line: 92, end_line: 120, has_line_range: true },
          { path: 'InsuranceApp/src/api.ts', normalized_path: 'InsuranceApp/src/api.ts', short_name: 'api.ts', start_line: 125, end_line: 180, has_line_range: true },
        ],
        verification_status: 'undetermined',
      },
      file_ranges: [
        { path: 'InsuranceApp/src/App.ts', normalized_path: 'InsuranceApp/src/App.ts', short_name: 'App.ts', start_line: 92, end_line: 120, has_line_range: true },
        { path: 'InsuranceApp/src/api.ts', normalized_path: 'InsuranceApp/src/api.ts', short_name: 'api.ts', start_line: 125, end_line: 180, has_line_range: true },
      ],
      codescan_index: [
        {
          file_number: 1,
          path: 'InsuranceApp/src/App.ts',
          normalized_path: 'InsuranceApp/src/App.ts',
          short_name: 'App.ts',
          start_line: 92,
          end_line: 120,
          lines: 29,
          size: 0,
          verification_status: 'pending',
          p0_verification_status: 'undetermined',
          index_populated: false,
          source: 'directory_structure',
        },
        {
          file_number: 2,
          path: 'InsuranceApp/src/api.ts',
          normalized_path: 'InsuranceApp/src/api.ts',
          short_name: 'api.ts',
          start_line: 125,
          end_line: 180,
          lines: 56,
          size: 0,
          verification_status: 'pending',
          p0_verification_status: 'undetermined',
          index_populated: false,
          source: 'directory_structure',
        },
      ],
    }));

    // Chevron flipped automatically from right to down!
    await expect(part1Chevron).toHaveAttribute('data-expanded', 'true', { timeout: 5000 });
    const p1List = part1Card.getByTestId('part-codescan-files-list-1');
    await expect(p1List).toBeVisible();
    await expect(p1List.getByTestId('part-dirtree-chip-1')).toBeVisible();
    await expect(p1List.getByTestId('codescan-file-chip')).toHaveCount(2);
    const seededChip0 = p1List.getByTestId('codescan-file-chip').nth(0);
    await expect(seededChip0).toHaveAttribute('data-index-populated', 'false');
    await expect(seededChip0.getByTestId('codescan-attr-startline')).toHaveText('S:92');
    await expect(seededChip0.getByTestId('codescan-attr-endline')).toHaveText('E:120');

    // Step B: Emit Node 0d CODESCAN_INDEX update -> attributes merge into the SAME 2 file nodes (no duplicates)!
    activeWs.send(JSON.stringify({
      type: 'codescan_index_updated',
      project_id: 'proj_ins_p1',
      bundle_id: bundleId,
      part_number: 1,
      codescan_index: [
        {
          file_number: 295,
          path: 'C:\\Projects\\InsuranceApp\\src\\App.ts',
          normalized_path: 'InsuranceApp/src/App.ts',
          short_name: 'App.ts',
          start_line: 92,
          end_line: 120,
          lines: 29,
          size: 1240,
          verification_status: 'pending',
          p0_verification_status: 'matched',
          p0_match_pct: 100,
          index_populated: true,
        },
        {
          file_number: 296,
          path: 'C:\\Projects\\InsuranceApp\\src\\api.ts',
          normalized_path: 'InsuranceApp/src/api.ts',
          short_name: 'api.ts',
          start_line: 125,
          end_line: 180,
          lines: 56,
          size: 2400,
          verification_status: 'pending',
          p0_verification_status: 'matched',
          p0_match_pct: 100,
          index_populated: true,
        },
      ],
      p0_verification: {
        overall_status: 'matched',
        header_status: 'matched',
        header_match_pct: 100,
        dir_tree_status: 'matched',
        dir_tree_match_pct: 100,
        codescan_index_status: 'matched',
        codescan_index_match_pct: 100,
        preamble_frames_saved: 3,
        preamble_sections_captured: ['header', 'directory_structure', 'codescan_index'],
      },
      frame_count: 3,
    }));

    await expect(p1List.getByTestId('codescan-file-chip')).toHaveCount(2);
    const mergedChip0 = p1List.getByTestId('codescan-file-chip').nth(0);
    await expect(mergedChip0).toHaveAttribute('data-index-populated', 'true', { timeout: 5000 });
    await expect(mergedChip0.getByTestId('codescan-attr-number')).toHaveText('#295');
    await expect(mergedChip0.getByTestId('codescan-attr-lines')).toHaveText('29 ln');
    await expect(mergedChip0.getByTestId('codescan-attr-size')).toContainText('1.2 KB');
    await expect(mergedChip0).toHaveCSS('border-color', 'rgb(34, 197, 94)'); // Green

    // Step C: P0 DAG group completes -> P0 Completion Panel displays all 4 parts with Grey / Green / Orange / Red border chips!
    serveCompletedDag = true;
    const p0Panel = page.getByTestId('p0-completion-chips-panel');
    await expect(p0Panel).toBeVisible({ timeout: 10000 });

    // Part 1 (100% matched -> GREEN #22c55e)
    await expect(p0Panel.getByTestId('p0-header-chip-1')).toHaveCSS('border-color', 'rgb(34, 197, 94)');
    await expect(p0Panel.getByTestId('p0-dirtree-chip-1')).toHaveCSS('border-color', 'rgb(34, 197, 94)');
    await expect(p0Panel.getByTestId('p0-index-section-chip-1')).toHaveCSS('border-color', 'rgb(34, 197, 94)');
    await expect(p0Panel.getByTestId('p0-index-file-chip-1-295')).toHaveCSS('border-color', 'rgb(34, 197, 94)');

    // Part 2 (<100% match -> ORANGE #f97316)
    await expect(p0Panel.getByTestId('p0-header-chip-2')).toHaveCSS('border-color', 'rgb(249, 115, 22)');
    await expect(p0Panel.getByTestId('p0-dirtree-chip-2')).toHaveCSS('border-color', 'rgb(249, 115, 22)');
    await expect(p0Panel.getByTestId('p0-index-section-chip-2')).toHaveCSS('border-color', 'rgb(249, 115, 22)');
    await expect(p0Panel.getByTestId('p0-index-file-chip-2-297')).toHaveCSS('border-color', 'rgb(249, 115, 22)');

    // Part 3 (undetermined -> GREY #8b949e)
    await expect(p0Panel.getByTestId('p0-header-chip-3')).toHaveCSS('border-color', 'rgb(139, 148, 158)');
    await expect(p0Panel.getByTestId('p0-dirtree-chip-3')).toHaveCSS('border-color', 'rgb(139, 148, 158)');
    await expect(p0Panel.getByTestId('p0-index-section-chip-3')).toHaveCSS('border-color', 'rgb(139, 148, 158)');
    await expect(p0Panel.getByTestId('p0-index-file-chip-3-298')).toHaveCSS('border-color', 'rgb(139, 148, 158)');

    // Part 4 (error during verification -> RED #f85149)
    await expect(p0Panel.getByTestId('p0-header-chip-4')).toHaveCSS('border-color', 'rgb(248, 81, 73)');
    await expect(p0Panel.getByTestId('p0-dirtree-chip-4')).toHaveCSS('border-color', 'rgb(248, 81, 73)');
    await expect(p0Panel.getByTestId('p0-index-section-chip-4')).toHaveCSS('border-color', 'rgb(248, 81, 73)');
    await expect(p0Panel.getByTestId('p0-index-file-chip-4-299')).toHaveCSS('border-color', 'rgb(248, 81, 73)');
  });
});
