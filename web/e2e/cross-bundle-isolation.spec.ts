import { test, expect } from '@playwright/test';

test.describe('Cross-bundle isolation guards', () => {
  test('never leaks DevAnalysis dagP0PartsByNum[2] into CommonUI_develop_part2 and never nests CommonUI_develop_part2 inside DIXUI_impact', async ({ page }) => {
    const mockProjects = [
      {
        id: 'proj_dixui_p1',
        name: 'DIXUI_impact_part1',
        part_file_name: 'DIXUI_impact_part1.md',
        bundle_id: 'bundle_dixui_impact',
        bundle_name: 'DIXUI_impact',
        part_number: 1,
        total_parts: 8,
        frame_count: 100,
        line_count: 9959,
        total_lines: 9959,
        is_active: false,
        status: 'completed',
        codescan_index: [],
      },
      // Legacy corrupted DB row: part_file_name is CommonUI_develop_part2.md,
      // but bundle_id / bundle_name erroneously point to DIXUI_impact.
      {
        id: 'proj_legacy_corrupted_commonui_p2',
        name: 'CommonUI_develop_part2',
        part_file_name: 'CommonUI_develop_part2.md',
        bundle_id: 'bundle_dixui_impact',
        bundle_name: 'DIXUI_impact',
        part_number: 2,
        total_parts: 9,
        frame_count: 211,
        line_count: 6534,
        total_lines: 6534,
        declared_part_lines: 0,
        is_active: true,
        status: 'active',
        codescan_index: [],
      },
    ];

    // Stale global G1 DAG summary belonging to analyzer-port-changes (DevAnalysis)
    const staleDagStatus = {
      is_any_dag_running: false,
      capture_loop_running: false,
      p0_running: false,
      auto_pipeline_running: false,
      running_groups: [],
      running_group_codes: [],
      dag: {
        groups: {
          markdown_file_change: {
            status: 'completed',
            bundle_id: 'bundle_analyzer_port_changes',
            bundle_name: 'analyzer-port-changes_26-12-30-10-13am',
            p0_parts_summary: [
              {
                part_number: 2,
                file_name: 'analyzer-port-changes_26-12-30-10-13am_part2.md',
                base_prefix: 'analyzer-port-changes_26-12-30-10-13am',
                bundle_id: 'bundle_analyzer_port_changes',
                bundle_name: 'analyzer-port-changes_26-12-30-10-13am',
                files_in_part: 13,
                declared_lines: 19796,
                declared_chars: 933824,
                part_size_kb: 912.4,
              },
            ],
          },
        },
        nodes: {
          part_codescan_index: {
            parts_index_summary: [
              {
                part_number: 2,
                file_name: 'analyzer-port-changes_26-12-30-10-13am_part2.md',
                bundle_id: 'bundle_analyzer_port_changes',
                entries: [
                  {
                    file_number: 1,
                    path: 'c:\\DevAnalysis\\internal-open-source\\analyzer-port-changes\\src\\components\\CrossLayerTraceModal.tsx',
                    normalized_path: 'DevAnalysis/internal-open-source/analyzer-port-changes/src/components/CrossLayerTraceModal.tsx',
                    short_name: 'CrossLayerTraceModal.tsx',
                    start_line: 1,
                    end_line: 590,
                    lines: 590,
                    size_bytes: 27000,
                    index_populated: true,
                  },
                ],
              },
            ],
          },
        },
      },
    };

    await page.route('**/api/**', async (route) => {
      const url = route.request().url();
      if (url.includes('/api/projects/proj_legacy_corrupted_commonui_p2/frames')) {
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            frames: [
              {
                id: 'f1',
                frame_number: 1,
                image_path: 'frame_00001.png',
                min_line: 1,
                max_line: 25,
                line_count: 25,
                ocr_status: 'completed',
              },
            ],
          }),
        });
      }
      if (url.includes('/api/projects') && !url.includes('/frames') && !url.includes('/lines')) {
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify(mockProjects),
        });
      }
      if (url.includes('/api/dag/status')) {
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify(staleDagStatus),
        });
      }
      if (url.includes('/api/dag/multipart/status')) {
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({ is_multipart: false, predetermined_parts: [] }),
        });
      }
      if (url.includes('/api/dag/bundle-maps')) {
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({ summaries: [] }),
        });
      }
      if (url.includes('/api/sessions')) {
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({ sessions: [{ id: 'default', name: 'Default' }], current_session_id: 'default' }),
        });
      }
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({}),
      });
    });

    await page.goto('/');
    await page.waitForTimeout(800);

    // 1. DIXUI_impact bundle card must NOT contain CommonUI_develop_part2.md
    const dixBundleCard = page.locator('[data-testid="project-bundle-card"][data-bundle-id="bundle_dixui_impact"]');
    await expect(dixBundleCard).toBeVisible();
    await dixBundleCard.getByTestId('bundle-toggle-parts-btn').click();
    await expect(dixBundleCard).toContainText('DIXUI_impact_part1.md');
    await expect(dixBundleCard).not.toContainText('CommonUI_develop_part2.md');

    // 2. CommonUI_develop bundle card MUST exist separately and must NOT contain DevAnalysis / CrossLayerTraceModal.tsx
    const commonUiCard = page.locator('[data-testid="project-bundle-card"][data-bundle-id="bundle_commonui_develop"]');
    await expect(commonUiCard).toBeVisible();
    await commonUiCard.getByTestId('bundle-toggle-parts-btn').click();
    await expect(commonUiCard).toContainText('CommonUI_develop_part2.md');
    await expect(commonUiCard).not.toContainText('DevAnalysis');
    await expect(commonUiCard).not.toContainText('CrossLayerTraceModal.tsx');
    await expect(commonUiCard).not.toContainText('19,796');
  });
});
