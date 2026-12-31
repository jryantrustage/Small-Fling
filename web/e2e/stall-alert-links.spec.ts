import { expect, test } from '@playwright/test';

const TINY_PNG_BASE64 =
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==';
const TINY_PNG_BUFFER = Buffer.from(TINY_PNG_BASE64, 'base64');

test.describe('Stall Alert Links -> Map & Part OCR Drawers', () => {
  test('opens MapOcrSlideoutDrawer at Pg 65 / L1344 and PartFrameOcrSlideoutDrawer at L11844', async ({ page }) => {
    await page.addInitScript(() => {
      window.localStorage.setItem('rehydrate_hide_arch_dashboard_on_launch', 'true');
    });
    const projectCommonPt2 = {
      id: 'proj_commonui_pt2',
      name: 'CommonUI_develop_part2.md',
      bundle_id: 'bundle_commonui_develop',
      bundle_name: 'CommonUI_develop',
      part_number: 2,
      total_parts: 9,
      part_file_name: 'CommonUI_develop_part2.md',
      status: 'capturing',
      total_lines: 29052,
      target_total_lines: 29052,
      frame_count: 2,
      codescan_index: [],
    };

    const mapArtifact = {
      status: 'ok',
      found: true,
      needs_reocr: false,
      bundle_id: 'bundle_commonui_develop',
      bundle_name: 'CommonUI_develop',
      map_file_name: 'CommonUI_develop_map.md',
      parse_mode: 'partial_parts_recovery',
      ocr_lines_source: 'captured_ocr',
      map_frames_captured: 2,
      map_eof_total_lines: 21781,
      totals: {
        total_parts: 9,
        total_project_files: 100,
        total_lines: 29052,
        total_chars: 100000,
        total_size_bytes: 100000,
        total_size_kb: 97.6,
        total_size_label: '97.6 KB',
        map_frames_captured: 2,
        stitched_lines_count: 4,
      },
      map_frames: [
        {
          page_index: 64,
          frame_id: 'p0_map_commonui_develop_map_md_pg64',
          filename: 'p0_map_commonui_develop_map_md_pg64.png',
          file_size: 168000,
          image_url: '/api/frames/p0_map_commonui_develop_map_md_pg64/image',
          thumbnail_url: '/api/frames/p0_map_commonui_develop_map_md_pg64/thumbnail',
          top_line: 1321,
          bottom_line: 1341,
          lines_count: 21,
          exists: true,
        },
        {
          page_index: 65,
          frame_id: 'p0_map_commonui_develop_map_md_pg65',
          filename: 'p0_map_commonui_develop_map_md_pg65.png',
          file_size: 173965,
          image_url: '/api/frames/p0_map_commonui_develop_map_md_pg65/image',
          thumbnail_url: '/api/frames/p0_map_commonui_develop_map_md_pg65/thumbnail',
          top_line: 1342,
          bottom_line: 1365,
          lines_count: 24,
          exists: true,
        },
      ],
      ocr_map_lines: [
        { line_number: 1342, text: '  "path": "CommonUI/src/ContextMenu.tsx",', frame_id: 'p0_map_commonui_develop_map_md_pg65', page_index: 65 },
        { line_number: 1343, text: '  "lines": 98,', frame_id: 'p0_map_commonui_develop_map_md_pg65', page_index: 65 },
        { line_number: 1344, text: '  "bytes": 3382', frame_id: 'p0_map_commonui_develop_map_md_pg65', page_index: 65 },
        { line_number: 1345, text: '}', frame_id: 'p0_map_commonui_develop_map_md_pg65', page_index: 65 },
      ],
      parts: [],
    };

    const partFrames = [
      {
        frame_id: 'part_pt2_pg100',
        page_index: 100,
        filename: 'part_pt2_pg100.png',
        file_size: 190000,
        top_line: 11830,
        bottom_line: 11860,
        status: 'captured',
        image_url: '/api/frames/part_pt2_pg100/image',
        thumbnail_url: '/api/frames/part_pt2_pg100/thumbnail',
      },
    ];

    const monitorSnapshot = {
      status: 'success',
      config: {
        enabled: true,
        secondary_alerts_enabled: true,
        secondary_status_updates_enabled: true,
        secondary_device_model: 'pixel_10',
        secondary_device_serial: '192.168.86.99:39039',
        primary_overlay_enabled: true,
        auto_start_primary_overlay: true,
        capture_delay_threshold_burst_s: 60,
        capture_delay_threshold_coupled_s: 120,
        dag_step_delay_threshold_s: 120,
        alert_cooldown_s: 120,
      },
      primary_device: { connected: true, serial: '192.168.86.98:36991', overlay_enabled: true, auto_start: true },
      secondary_device: { connected: true, serial: '192.168.86.99:39039', model: 'pixel_10', alerts_enabled: true },
      alert_active: true,
      evaluation: {
        is_running: true,
        status: 'STALLED',
        bundle_id: 'bundle_commonui_develop',
        project_id: 'proj_commonui_pt2',
        project_name: 'CommonUI_develop',
        part_number: 2,
        part_label: 'Part 2/9',
        part_file_name: 'CommonUI_develop_part2.md',
        part_line: 11844,
        map_file_name: 'CommonUI_develop_map.md',
        map_page: 65,
        map_line: 1344,
        active_file_name: 'CommonUI_develop_map.md',
        line_label: 'Map Pg 65',
        active_node_label: 'G1.2 Map Scan',
        map_summary: 'CommonUI_develop Part 2/9 Ln 11,844/29,052',
        capture_idle_seconds: 0,
        process_idle_seconds: 2019.7,
        capture_threshold_seconds: 60,
        dag_step_delay_threshold_seconds: 120,
        dag_step_threshold_seconds: 120,
        stall_detected: true,
        stall_source: 'data_driven_process',
        stall_reason: "Data-driven step stalled (33m 40s) on G1.2 Map Scan Scanning 'CommonUI_develop_map.md' 1344/1570 — CommonUI_develop Part 2/9 Ln 11,844/29,052",
        delay_seconds: 2019.7,
      },
      recent_alerts: [
        {
          timestamp_iso: '2026-12-31T07:38:33',
          event_kind: 'stall',
          title: 'Rehydrate Stall Alert (Part 2/9)',
          message: "Data-driven step stalled on G1.2 Map Scan — CommonUI_develop_map.md · Part 2/9 Ln 11,844/29,052",
          bundle_id: 'bundle_commonui_develop',
          project_id: 'proj_commonui_pt2',
          project_name: 'CommonUI_develop',
          map_file_name: 'CommonUI_develop_map.md',
          map_page: 65,
          map_line: 1344,
          part_number: 2,
          part_label: 'Part 2/9',
          part_file_name: 'CommonUI_develop_part2.md',
          part_line: 11844,
          delivered: true,
          is_test: false,
        },
      ],
    };

    await page.route('**/api/**', async (route) => {
      const url = route.request().url();
      if (url.includes('/image') || url.includes('/thumbnail')) {
        await route.fulfill({ status: 200, contentType: 'image/png', body: TINY_PNG_BUFFER });
        return;
      }
      if (url.includes('/api/monitor/status')) {
        await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(monitorSnapshot) });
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
                map_frames_captured: 2,
                has_snapshot: true,
                has_map_frames: true,
              },
            },
          }),
        });
        return;
      }
      if (url.includes('/api/projects/bundle/bundle_commonui_develop/map')) {
        await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(mapArtifact) });
        return;
      }
      if (url.includes('/api/projects')) {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({ status: 'ok', projects: [projectCommonPt2], active_project_id: projectCommonPt2.id }),
        });
        return;
      }
      if (url.includes('/api/frames?project_id=')) {
        await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ frames: partFrames }) });
        return;
      }
      if (url.includes('/api/ocr/inspect?image_id=part_pt2_pg100')) {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            image_id: 'part_pt2_pg100',
            project_id: 'proj_commonui_pt2',
            page_index: 100,
            image_url: '/api/frames/part_pt2_pg100/image',
            image_width: 1920,
            image_height: 1080,
            top_line: 11842,
            bottom_line: 11845,
            model_used: 'OCR',
            lines: [
              { line_number: 11842, text: 'export function Demo() {' },
              { line_number: 11843, text: '  const count = 42;' },
              { line_number: 11844, text: '  return <div>{count}</div>;' },
              { line_number: 11845, text: '}' },
            ],
            bounding_boxes: {},
          }),
        });
        return;
      }
      if (url.includes('/api/sessions')) {
        await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ sessions: [{ session_id: 'default', name: 'Capture' }] }) });
        return;
      }
      await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ status: 'ok', frames: [], lines: [], vfs_files: [] }) });
    });

    await page.goto('/');
    const pill = page.getByTestId('device-monitor-pill-btn');
    await expect(pill).toBeVisible();
    await pill.click();

    // 1. Click Map Capture & OCR button in stall alert card
    const mapBtn = page.getByTestId('stall-ev-open-map-btn');
    await expect(mapBtn).toBeVisible();
    await mapBtn.click();

    // Map drawer should open on Pg 65 with Line 1344 highlighted as alert target
    const mapDrawer = page.getByTestId('map-ocr-slideout-drawer');
    await expect(mapDrawer).toBeVisible();
    await expect(mapDrawer).toContainText('Pg 65');
    await expect(page.getByTestId('map-drawer-active-image')).toBeVisible();
    const targetRow = page.locator('[data-testid="map-drawer-ocr-row"][data-line-number="1344"]');
    await expect(targetRow).toBeVisible();
    await expect(targetRow).toHaveAttribute('data-alert-target', 'true');
    await expect(targetRow).toContainText('3382');

    // 2. Reopen Stall Alert popover and click Part Capture & OCR button
    await pill.click();
    const partBtn = page.getByTestId('stall-ev-open-part-btn');
    await expect(partBtn).toBeVisible();
    await partBtn.click();

    // Part frame drawer should open at target line 11844 with OCR text visible
    const partDrawer = page.getByTestId('part-frame-ocr-slideout-drawer');
    await expect(partDrawer).toBeVisible();
    await expect(page.getByTestId('part-frame-drawer-active-image')).toBeVisible();
    const partLineRow = page.locator('[data-testid="part-frame-drawer-ocr-row"][data-part-ocr-line="11844"]');
    await expect(partLineRow).toBeVisible();
    await expect(partLineRow).toContainText('return <div>{count}</div>;');
  });
});
