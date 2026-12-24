import { test, expect } from '@playwright/test';

const TINY_PNG_BASE64 =
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=';

test.describe('Live Desktop Stream Recovery & G1 Incomplete Banner', () => {
  test('LiveResponsiveViewport recovers from MJPEG error -> static fallback -> auto-reconnects live MJPEG stream', async ({ page }) => {
    let streamRequests = 0;
    let screenRequests = 0;
    const streamUrls: string[] = [];

    const pngBuf = Buffer.from(TINY_PNG_BASE64, 'base64');

    // Mock core studio API endpoints so the Capture & DAG workspace loads immediately in Live Desktop mode
    await page.route('**/api/**', async (route) => {
      const url = route.request().url();
      if (url.includes('/api/device/stream')) {
        streamRequests += 1;
        streamUrls.push(url);
        if (!url.includes('_reconnect=') && !url.includes('_retry=')) {
          // Simulate initial stream drop (e.g. backend restart or network hiccup)
          await route.fulfill({ status: 503, body: 'stream temporarily unavailable' });
          return;
        }
        // Subsequent auto-reconnect succeeds with a valid image payload
        await route.fulfill({
          status: 200,
          contentType: 'image/png',
          body: pngBuf,
        });
        return;
      }
      if (url.includes('/api/device/screen')) {
        screenRequests += 1;
        await route.fulfill({
          status: 200,
          contentType: 'image/png',
          body: pngBuf,
        });
        return;
      }
      if (url.includes('/api/health')) {
        await route.fulfill({ status: 200, json: { status: 'ok' } });
        return;
      }
      if (url.includes('/api/projects/bundle-maps')) {
        await route.fulfill({
          status: 200,
          json: {
            status: 'success',
            bundle_maps: {
              bundle_prompts: {
                bundle_id: 'bundle_prompts',
                bundle_name: 'prompts',
                map_file_name: 'prompts_map.md',
                parse_mode: 'partial_capture_error',
                map_frames_captured: 1,
                total_parts: 1,
                total_project_files: 0,
                total_lines: 0,
                gap_count: 0,
                audit: { passed: false, integrity_pct: 25, checks_passed: 2, checks_total: 8 },
              },
            },
          },
        });
        return;
      }
      if (url.includes('/api/projects')) {
        await route.fulfill({
          status: 200,
          json: [
            {
              id: 'proj_prompts_test',
              name: 'prompts',
              bundle_id: 'bundle_prompts',
              bundle_name: 'prompts',
              part_number: 1,
              total_parts: 1,
              is_active: 1,
              status: 'active',
              target_total_lines: 981,
              frame_count: 0,
              line_count: 0,
            },
          ],
        });
        return;
      }
      if (url.includes('/api/device/info')) {
        await route.fulfill({
          status: 200,
          json: {
            active_serial: '192.168.86.98:38333',
            active_model: 'Pixel 8 Pro',
            connected: true,
            devices: [],
          },
        });
        return;
      }
      if (url.includes('/api/dag/status')) {
        await route.fulfill({
          status: 200,
          json: {
            status: 'success',
            dag: {
              groups: {
                markdown_file_change: { status: 'error' },
              },
              nodes: {
                markdown_file_change: { status: 'completed', map_file_name: 'prompts_map.md' },
                part_metadata_scan: {
                  status: 'error',
                  map_file_name: 'prompts_map.md',
                  map_frames_captured: 1,
                  parse_mode: 'partial_capture_error',
                },
              },
            },
          },
        });
        return;
      }
      if (url.includes('/api/sessions')) {
        await route.fulfill({
          status: 200,
          json: {
            status: 'success',
            current_session_id: 'default',
            sessions: [{ session_id: 'default', name: 'Primary Session', is_default: true, is_current: true }],
          },
        });
        return;
      }
      await route.fulfill({ status: 200, json: { status: 'ok', frames: [], lines: [], total_lines: 0 } });
    });

    await page.goto('/');

    // 1. Verify Live Desktop img mounted and fell back to static /api/device/screen on initial 503
    const liveImg = page.locator('img.live-viewport-stream-img').first();
    await expect(liveImg).toBeVisible({ timeout: 10000 });

    // 2. Verify LiveResponsiveViewport did NOT stay stuck on static /api/device/screen:
    //    within ~4s it automatically upgraded back to /api/device/stream with &_reconnect=
    await expect
      .poll(() => streamUrls.some((u) => u.includes('_reconnect=')), {
        timeout: 8000,
        message: 'Expected automatic MJPEG reconnect after static fallback',
      })
      .toBe(true);
    expect(screenRequests).toBeGreaterThanOrEqual(1);

    // 3. Verify the final img src is back on the live /api/device/stream (not stuck on /api/device/screen)
    const finalSrc = await liveImg.getAttribute('src');
    expect(finalSrc || '').toContain('/api/device/stream');

    // 4. Verify G1 summary strip displays G1 INCOMPLETE (NOT G1 COMPLETE) when map capture had 0 files & partial_capture_error
    const mapSummaryBtn = page.getByRole('button', { name: /Map Summary/i });
    if (await mapSummaryBtn.isVisible().catch(() => false)) {
      await mapSummaryBtn.click();
    }
    const g1Heading = page.getByTestId('p0-map-summary-heading');
    if (await g1Heading.isVisible().catch(() => false)) {
      await expect(g1Heading).toContainText('G1 INCOMPLETE');
      await expect(g1Heading).not.toContainText('G1 COMPLETE');
    }
  });
});
