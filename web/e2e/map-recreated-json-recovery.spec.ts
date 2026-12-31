import { expect, test } from '@playwright/test';

const TINY_PNG_BUFFER = Buffer.from(
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==',
  'base64'
);

test.describe('Map Drawer Recreated map.json Auto-Recovery (Never Stuck at {})', () => {
  test('auto-refetches populated recreated_map_json when sidebar initially cached empty {} artifact', async ({ page }) => {
    await page.addInitScript(() => {
      window.localStorage.setItem('rehydrate_hide_arch_dashboard_on_launch', 'true');
    });

    const projectCommon = {
      id: 'proj_commonui_pt1',
      name: 'CommonUI_develop_part1.md',
      bundle_id: 'bundle_commonui_develop',
      bundle_name: 'CommonUI_develop',
      part_number: 1,
      total_parts: 9,
      part_file_name: 'CommonUI_develop_part1.md',
      is_active: true,
      status: 'active',
      total_lines: 25216,
      target_total_lines: 25216,
      frame_count: 1,
      codescan_index: [],
    };

    let mapFetchCount = 0;
    const populatedSchema = {
      schemaVersion: '1.0',
      projectName: 'CommonUI',
      totalParts: 9,
      totalProjectFiles: 1816,
      totalLines: 150255,
      totalChars: 6911482,
      totalSizeBytes: 6912066,
      parts: [{ partIndex: 1, fileName: 'CommonUI_develop_part1.md', filesInPart: 445, partTotalLines: 25216 }],
    };

    const baseArtifact = {
      status: 'ok',
      found: true,
      needs_reocr: false,
      bundle_id: 'bundle_commonui_develop',
      bundle_name: 'CommonUI_develop',
      map_file_name: 'CommonUI_develop_map.md',
      parse_mode: 'strict_json',
      ocr_lines_source: 'captured_ocr',
      map_frames_captured: 1,
      map_eof_total_lines: 21781,
      totals: {
        total_parts: 9,
        total_project_files: 1816,
        total_lines: 150255,
        total_chars: 6911482,
        total_size_bytes: 6912066,
        total_size_kb: 6750.06,
        map_frames_captured: 1,
        stitched_lines_count: 21781,
      },
      audit: {
        passed: true,
        integrity_pct: 100,
        checks_passed: 8,
        checks_total: 8,
        gap_count: 0,
        missing_lines_count: 0,
        discrepancies: [],
        warnings: [],
        checks: [],
      },
      map_frames: [
        {
          frame_id: 'p0_map_commonui_develop_map_md_pg1570',
          page_index: 1,
          filename: 'p0_map_commonui_develop_map_md_pg1570.png',
          top_line: 21759,
          bottom_line: 21781,
          file_size: 146600,
          has_codescan_map_end: true,
          image_url: '/api/frames/p0_map_commonui_develop_map_md_pg1570/image',
          thumbnail_url: '/api/frames/p0_map_commonui_develop_map_md_pg1570/thumbnail',
        },
      ],
      ocr_map_lines: [
        { line_number: 21779, text: '}', confidence: 0.99, page_index: 1, frame_id: 'p0_map_commonui_develop_map_md_pg1570' },
        { line_number: 21780, text: '```', confidence: 0.99, page_index: 1, frame_id: 'p0_map_commonui_develop_map_md_pg1570' },
        { line_number: 21781, text: '<!-- CODESCAN_MAP_END -->', confidence: 0.99, page_index: 1, frame_id: 'p0_map_commonui_develop_map_md_pg1570' },
      ],
      stitched_markdown: '<!-- CODESCAN_MAP_START -->\n```json\n{}\n```\n<!-- CODESCAN_MAP_END -->',
      parts: [],
    };

    await page.route('**/api/**', async (route) => {
      const url = route.request().url();
      if (url.includes('/image') || url.includes('/thumbnail')) {
        await route.fulfill({ status: 200, contentType: 'image/png', body: TINY_PNG_BUFFER });
        return;
      }
      if (url.includes('/api/projects/bundle/bundle_commonui_develop/map')) {
        mapFetchCount += 1;
        // First 2 fetches simulate stale empty recreated_map_json (sidebar + initial drawer open);
        // the auto-recovery fetch returns the full 9-part JSON!
        const recreated = mapFetchCount <= 2 ? {} : populatedSchema;
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({ ...baseArtifact, recreated_map_json: recreated }),
        });
        return;
      }
      if (url.includes('/api/projects/bundle-maps')) {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            status: 'ok',
            bundle_maps: {
              bundle_commonui_develop: {
                bundle_id: 'bundle_commonui_develop',
                bundle_name: 'CommonUI_develop',
                map_file_name: 'CommonUI_develop_map.md',
                parse_mode: 'strict_json',
                total_parts: 9,
                total_project_files: 1816,
                total_lines: 150255,
                map_frames_captured: 1,
                stitched_lines_count: 21781,
                gap_count: 0,
                has_snapshot: true,
                has_map_frames: true,
                audit: baseArtifact.audit,
              },
            },
          }),
        });
        return;
      }
      if (url.includes('/api/projects') && !url.includes('/frames') && !url.includes('/document')) {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify([projectCommon]),
        });
        return;
      }
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ status: 'ok', sessions: [], frames: [], lines: [], vfs_files: [] }),
      });
    });

    await page.goto('/');
    await expect(page.getByTestId('rehydrate-studio')).toBeVisible({ timeout: 10000 });

    // Expand CommonUI_develop bundle if collapsed in Explorer sidebar
    const expandBundleBtn = page.getByRole('button', { name: /Expand CommonUI_develop/i });
    if (await expandBundleBtn.isVisible({ timeout: 3000 }).catch(() => false)) {
      await expandBundleBtn.click();
    }

    // Open Raw map.json drawer from sidebar (exact inner button, not outer card wrapper)
    const rawBtn = page.getByRole('button', { name: 'Raw', exact: true });
    await expect(rawBtn).toBeVisible({ timeout: 10000 });
    await rawBtn.click();

    // Drawer must auto-recover populated recreated_map_json instead of displaying stuck `1 {}`
    const jsonRefreshBtn = page.getByTestId('map-drawer-json-refresh-btn');
    await expect(jsonRefreshBtn).toBeVisible({ timeout: 10000 });
    await expect(page.locator('.map-drawer-pane.pane-json')).toContainText('"projectName": "CommonUI"', { timeout: 10000 });
    await expect(page.locator('.map-drawer-pane.pane-json')).toContainText('"totalParts": 9');
    await expect(page.locator('.map-drawer-pane.pane-json')).toContainText('"totalProjectFiles": 1816');
    expect(mapFetchCount).toBeGreaterThanOrEqual(3);
  });
});
