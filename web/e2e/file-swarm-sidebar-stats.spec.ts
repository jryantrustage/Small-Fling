import { test, expect, type Route } from '@playwright/test';

const TINY_PNG_B64 =
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==';
const TINY_PNG_BUF = Buffer.from(TINY_PNG_B64, 'base64');

test.describe('File-Level Background Swarm Stats & Session DB Badge', () => {
  test('renders dynamic session DB badge and per-file statistical attribute comparison pills on left sidebar chips', async ({ page }) => {
    const dixuiProject = {
      id: 'proj_dixui_part1',
      name: 'DIXUI_impact_part1',
      description: 'Multi-Part Bundle Part 1/8 (DIXUI_impact_part1.md)',
      bundle_id: 'bundle_dixui',
      bundle_name: 'DIXUI',
      part_number: 1,
      total_parts: 8,
      part_file_name: 'DIXUI_impact_part1.md',
      is_active: 1,
      status: 'active',
      target_total_lines: 9959,
      declared_lines: 9959,
      declared_part_lines: 9959,
      declared_part_size_bytes: 328436,
      declared_files_in_part: 2,
      files_in_part: 2,
      total_project_files: 435,
      frame_count: 1,
      line_count: 20,
      created_at: '2026-12-25T10:00:00',
      updated_at: '2026-12-25T10:05:00',
      codescan_index: [
        {
          file_number: 1,
          path: 'DIXUI/.storybook/fonts.d.ts',
          normalized_path: 'DIXUI/.storybook/fonts.d.ts',
          short_name: 'fonts.d.ts',
          dir_path: '.storybook',
          start_line: 3,
          end_line: 12,
          lines: 6,
          size: 122,
          type: '.ts',
          scanned: true,
          markers_paired: true,
          start_marker_detected: true,
          actual_start_line: 3,
          actual_end_line: 12,
          actual_lines: 6,
          actual_size: 122,
          verification_status: 'matched',
          swarm_status: 'verified',
          swarm_stats: {
            status: 'verified',
            compared: 10,
            matched: 10,
            mismatched: 0,
            accuracy_pct: 100,
            map_accurate: true,
            sandbox_exists: true,
            sandbox_path: 'DIXUI/.storybook/fonts.d.ts',
            sandbox_lines: 6,
            sandbox_bytes: 122,
            sandbox_matched: true,
          },
          attribute_checks: {
            file_number: { expected: 1, actual: 1, delta: 0, matched: true },
            dir_path: { expected: '.storybook', actual: '.storybook', matched: true },
            name: { expected: 'fonts.d.ts', actual: 'fonts.d.ts', matched: true },
            path: { expected: 'DIXUI/.storybook/fonts.d.ts', actual: 'DIXUI/.storybook/fonts.d.ts', matched: true },
            start_line: { expected: 3, actual: 3, delta: 0, matched: true },
            end_line: { expected: 12, actual: 12, delta: 0, matched: true },
            lines: { expected: 6, actual: 6, sandbox_actual: 6, delta: 0, matched: true },
            size: { expected: 122, actual: 122, sandbox_actual: 122, delta: 0, matched: true },
            markers: { expected: '2/2', actual: '2/2', matched: true },
            sandbox: { expected: '6L/122B', actual: '6L/122B', matched: true },
          },
        },
        {
          file_number: 2,
          path: 'DIXUI/.storybook/preview.ts',
          normalized_path: 'DIXUI/.storybook/preview.ts',
          short_name: 'preview.ts',
          dir_path: '.storybook',
          start_line: 14,
          end_line: 20,
          lines: 5,
          size: 56,
          type: '.ts',
          scanned: true,
          markers_paired: true,
          actual_start_line: 14,
          actual_end_line: 20,
          actual_lines: 2,
          actual_size: 56,
          verification_status: 'partial',
          swarm_status: 'partial',
          swarm_stats: {
            status: 'partial',
            compared: 10,
            matched: 8,
            mismatched: 2,
            accuracy_pct: 80,
            map_accurate: false,
            sandbox_exists: true,
            sandbox_path: 'DIXUI/.storybook/preview.ts',
            sandbox_lines: 2,
            sandbox_bytes: 56,
            sandbox_matched: false,
          },
          attribute_checks: {
            lines: { expected: 5, actual: 2, sandbox_actual: 2, delta: -3, matched: false },
            sandbox: { expected: '5L/56B', actual: '2L/56B', matched: false },
          },
          mismatch_reasons: ['lines mismatch (map=5 vs ocr=2, sbx=2)'],
        },
      ],
      codescan_index_summary: {
        total: 2,
        matched: 1,
        mismatch: 1,
        pending: 0,
        has_index: true,
      },
    };

    await page.route('**/api/**', async (route: Route) => {
      const url = new URL(route.request().url());
      const path = url.pathname;
      if (path === '/api/health') {
        return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ status: 'ok' }) });
      }
      if (path === '/api/sessions') {
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            status: 'success',
            current_session_id: 'default',
            sessions: [
              {
                session_id: 'default',
                name: 'Primary Session',
                is_default: true,
                is_current: true,
                db_backend: 'postgres',
                db_name: 'small_fling_sess_default',
                active_project_id: dixuiProject.id,
                active_project_name: dixuiProject.name,
                device_model: 'pixel_8',
                device_serial: 'PIXEL8_TEST',
                ws_connections: 1,
                running_groups: [],
                running_group_codes: [],
                is_any_dag_running: false,
                frame_count: 1,
                line_count: 20,
              },
            ],
          }),
        });
      }
      if (path === '/api/projects') {
        return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([dixuiProject]) });
      }
      if (path === '/api/projects/active') {
        return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(dixuiProject) });
      }
      if (path === '/api/projects/bundle-maps') {
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            status: 'ok',
            bundle_maps: {
              bundle_dixui: {
                bundle_id: 'bundle_dixui',
                bundle_name: 'DIXUI',
                map_file_name: 'DIXUI_impact_map.md',
                total_parts: 8,
                total_project_files: 435,
                total_lines: 128821,
                map_frames_captured: 10,
              },
            },
          }),
        });
      }
      if (path === '/api/frames') {
        return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([]) });
      }
      if (path === '/api/multipart/state') {
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            auto_chain_enabled: true,
            is_multipart: true,
            bundle_id: 'bundle_dixui',
            base_prefix: 'DIXUI',
            current_part: 1,
            total_parts: 8,
            available_parts: [1],
            predetermined_parts: [],
          }),
        });
      }
      if (path === '/api/dag/status') {
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({ status: 'success', dag: { groups: {}, nodes: {} } }),
        });
      }
      if (path === '/api/telemetry') {
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            capture_loop_running: false,
            telemetry: {
              codescan_index: dixuiProject.codescan_index,
              codescan_index_summary: dixuiProject.codescan_index_summary,
              codescan_index_project_id: dixuiProject.id,
            },
          }),
        });
      }
      if (path === '/api/device/info') {
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            status: 'ok',
            connected: true,
            active_serial: 'PIXEL8_TEST',
            device_model: 'pixel_8',
            displays: { desktop: true, phone: true },
          }),
        });
      }
      if (path === '/api/device/stream' || path === '/api/device/screen') {
        return route.fulfill({ status: 200, contentType: 'image/png', body: TINY_PNG_BUF });
      }
      return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ status: 'ok' }) });
    });

    await page.goto('/');
    await expect(page.getByTestId('matrix-capture-studio')).toBeVisible();

    // 1. Open Session Manager popover and confirm dynamic PostgreSQL session database badge is displayed!
    await page.getByTestId('session-manager-btn').click();
    await expect(page.getByTestId('session-db-badge-default')).toContainText('PG·default');
    await page.keyboard.press('Escape');

    // 2. Expand left Projects sidebar, expand DIXUI bundle and Part 1 files
    const closeDevBtn = page.getByRole('button', { name: 'Close Device Studio' });
    if (await closeDevBtn.isVisible().catch(() => false)) {
      await closeDevBtn.click();
    }
    const expandRailBtn = page.getByRole('button', { name: 'Expand Projects Left Sidebar' });
    if (await expandRailBtn.isVisible().catch(() => false)) {
      await expandRailBtn.click();
    }
    const bundleCard = page.locator('[data-testid="project-bundle-card"][data-bundle-id="bundle_dixui"]');
    await expect(bundleCard).toBeVisible();
    if (!(await bundleCard.getByTestId('bundle-part-card').first().isVisible().catch(() => false))) {
      await bundleCard.getByTestId('bundle-toggle-parts-btn').click();
    }
    const partChevron = bundleCard.getByTestId('part-files-chevron').first();
    if ((await partChevron.getAttribute('data-expanded')) !== 'true') {
      await partChevron.click();
    }

    // 3. Verify inline statistical swarm pills appear directly on BOTH left sidebar file chips!
    const fontsChip = bundleCard.locator('[data-testid="codescan-file-chip"][data-file-number="1"]');
    await expect(fontsChip).toBeVisible();
    await expect(fontsChip.getByTestId('codescan-swarm-stat-pill')).toHaveText('10/10✓·SBX');

    const previewChip = bundleCard.locator('[data-testid="codescan-file-chip"][data-file-number="2"]');
    await expect(previewChip).toBeVisible();
    await expect(previewChip.getByTestId('codescan-swarm-stat-pill')).toHaveText('8/10Δ');

    // 4. Click `fonts.d.ts` chip to inspect the expanded attribute-by-attribute comparison matrix!
    await fontsChip.click();
    const details = fontsChip.getByTestId('codescan-validation-details');
    await expect(details).toBeVisible();
    await expect(details).toContainText('Swarm 10/10 (100%)');
    await expect(details.locator('[data-attr-key="file_number"]')).toHaveText('#1/1');
    await expect(details.locator('[data-attr-key="dir_path"]')).toHaveText('Dir ✔');
    await expect(details.locator('[data-attr-key="name"]')).toHaveText('Name ✔');
    await expect(details.locator('[data-attr-key="sandbox"]')).toHaveText('SBX ✔');
  });
});
