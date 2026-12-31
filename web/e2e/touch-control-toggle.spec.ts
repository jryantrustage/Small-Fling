import { test, expect } from '@playwright/test';

const TINY_PNG = Buffer.from(
  'iVBORw0KGgoAAAANSUhEUgAAAAgAAAAFCAIAAAD38zoCAAAAH0lEQVR42mP8z8BQz0AEYBxVMLqAiYGJgRFOIxAAADqIAQ3l+20NAAAAAElFTkSuQmCC',
  'base64'
);

test.describe('Capture Screen Touch Control Toggle', () => {
  test('defaults to disabled and blocks desktop touch commands until enabled', async ({ page }) => {
    const tapRequests: Array<{ url: string; body: any }> = [];

    await page.routeWebSocket('**/ws*', (ws) => {
      ws.onMessage(() => {});
    });

    await page.route('**/api/**', async (route) => {
      const url = route.request().url();
      const parsed = new URL(url);
      const pathname = parsed.pathname;

      if (pathname === '/api/device/display-tap' || pathname === '/api/device/phone-tap') {
        let body: any = null;
        try {
          body = route.request().postDataJSON();
        } catch {}
        tapRequests.push({ url: pathname, body });
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({ status: 'ok', mode: body?.mode || 'desktop', x: 960, y: 540 }),
        });
        return;
      }

      if (pathname === '/api/device/stream' || pathname === '/api/device/screen') {
        await route.fulfill({ status: 200, contentType: 'image/png', body: TINY_PNG });
        return;
      }

      if (pathname === '/api/health') {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({ status: 'healthy', active_project_id: 'proj_touch_1', db_ready: true }),
        });
        return;
      }

      if (pathname === '/api/projects') {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify([
            {
              id: 'proj_touch_1',
              name: 'TouchDemo_part1.md',
              part_file_name: 'TouchDemo_part1.md',
              bundle_id: 'bundle_touch',
              bundle_name: 'TouchDemo',
              part_number: 1,
              total_parts: 1,
              is_active: true,
              status: 'active',
              frame_count: 0,
              line_count: 0,
              total_lines: 0,
            },
          ]),
        });
        return;
      }

      if (pathname === '/api/device/info' || pathname === '/api/devices') {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({ connected: true, devices: [], active_serial: '192.168.86.98:33037' }),
        });
        return;
      }

      if (pathname === '/api/frames') {
        await route.fulfill({ status: 200, contentType: 'application/json', body: '[]' });
        return;
      }

      if (pathname === '/api/document') {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({ total_lines: 0, issue_count: 0, min_line: 0, max_line: 0, lines: [] }),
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

      await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ status: 'ok' }) });
    });

    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto('/', { waitUntil: 'domcontentloaded' });
    await page.evaluate(() => {
      localStorage.removeItem('rehydrate_simultaneous_panes_v1');
    });
    await page.reload({ waitUntil: 'domcontentloaded' });
    await expect(page.getByTestId('simultaneous-workbench')).toBeVisible({ timeout: 10000 });

    const touchToggle = page.getByTestId('live-touch-control-toggle').first();
    const liveImg = page.locator('.live-viewport-stream-img').first();
    await expect(touchToggle).toBeVisible({ timeout: 10000 });
    await expect(liveImg).toBeVisible({ timeout: 10000 });

    // 1. Default state is DISABLED ("TOUCH OFF", aria-pressed="false")
    await expect(touchToggle).toHaveAttribute('aria-pressed', 'false');
    await expect(touchToggle).toHaveAttribute('data-touch-enabled', 'false');
    await expect(touchToggle).toContainText('TOUCH OFF');
    await expect(liveImg).toHaveCSS('cursor', 'default');

    // 2. Clicking the live capture screen while disabled MUST NOT send any touch commands
    await liveImg.click({ position: { x: 80, y: 50 } });
    await page.waitForTimeout(250);
    expect(tapRequests).toHaveLength(0);

    // 3. Enable Touch Control -> state flips to "TOUCH ON" and cursor becomes pointer
    await touchToggle.click();
    await expect(touchToggle).toHaveAttribute('aria-pressed', 'true');
    await expect(touchToggle).toHaveAttribute('data-touch-enabled', 'true');
    await expect(touchToggle).toContainText('TOUCH ON');
    await expect(liveImg).toHaveCSS('cursor', 'pointer');

    // 4. Clicking the live capture screen while enabled DOES send desktop touch command
    await liveImg.click({ position: { x: 80, y: 50 } });
    await expect.poll(() => tapRequests.length).toBe(1);
    expect(tapRequests[0].url).toBe('/api/device/display-tap');
    expect(tapRequests[0].body?.mode).toBe('desktop');
    expect(typeof tapRequests[0].body?.norm_x).toBe('number');
    expect(typeof tapRequests[0].body?.norm_y).toBe('number');

    // 5. Disable Touch Control again -> subsequent clicks are blocked again
    await touchToggle.click();
    await expect(touchToggle).toHaveAttribute('aria-pressed', 'false');
    await expect(touchToggle).toContainText('TOUCH OFF');
    await liveImg.click({ position: { x: 90, y: 60 } });
    await page.waitForTimeout(250);
    expect(tapRequests).toHaveLength(1);
  });
});
