import { test, expect } from '@playwright/test';

test.describe('FastAPI Backend Unreachable (HTTP 503) Reproduction & Recovery', () => {
  test('reproduces HTTP 503 outage, engages offline circuit-breaker, and auto-recovers on HTTP 200', async ({ page }) => {
    let simulateOutage = false;
    const outageRequests: string[] = [];

    // Intercept API traffic so we can deterministically reproduce the exact HTTP 503 ECONNREFUSED state
    await page.route('**/api/**', async (route) => {
      const url = new URL(route.request().url());
      const pathAndQuery = `${url.pathname}${url.search}`;
      if (simulateOutage) {
        outageRequests.push(pathAndQuery);
        await route.fulfill({
          status: 503,
          contentType: 'application/json',
          headers: { 'Retry-After': '2', 'X-Small-Fling-Proxy-Error': 'ECONNREFUSED' },
          body: JSON.stringify({
            status: 'unavailable',
            code: 'ECONNREFUSED',
            backend_down: true,
            supervisor_status: 'restarting',
            url: pathAndQuery,
            message: 'FastAPI backend restarting — reconnecting...',
            detail: 'ECONNREFUSED: connect ECONNREFUSED 127.0.0.1:8000',
          }),
        });
        return;
      }
      await route.continue();
    });

    await page.goto('/', { waitUntil: 'domcontentloaded' });

    // 1. Live baseline: backend must be healthy with no unreachable banner
    await expect(page.getByTestId('backend-unreachable-banner')).toHaveCount(0, { timeout: 10000 });
    const healthRes = await page.request.get('/api/health');
    expect(healthRes.status()).toBe(200);
    const projRes = await page.request.get('/api/projects');
    expect(projRes.status()).toBe(200);
    const docRes = await page.request.get('/api/document?summary_only=true');
    expect(docRes.status()).toBe(200);

    // 2. Reproduce HTTP 503 outage (exact proxy response when port 8000 is down)
    simulateOutage = true;

    const banner = page.getByTestId('backend-unreachable-banner');
    await expect(banner).toBeVisible({ timeout: 10000 });
    await expect(banner).toContainText(/FastAPI backend restarting on port 8000|FastAPI backend unreachable/);
    await expect(page.getByTestId('backend-retry-now-btn')).toBeVisible();

    // 3. Verify offline circuit-breaker: after banner appears, App polling probes /api/health
    // instead of blasting /api/device/info, /api/frames, /api/config every 1.2s
    outageRequests.length = 0;
    await page.waitForTimeout(2800);
    const healthProbeCount = outageRequests.filter((p) => p === '/api/health').length;
    const devicePollCount = outageRequests.filter((p) => p.startsWith('/api/device/')).length;
    const framesPollCount = outageRequests.filter((p) => p === '/api/frames').length;
    expect(healthProbeCount).toBeGreaterThanOrEqual(1);
    expect(devicePollCount).toBe(0);
    expect(framesPollCount).toBe(0);

    // 4. Restore backend HTTP 200 and confirm automatic UI recovery without page reload
    simulateOutage = false;
    await page.getByTestId('backend-retry-now-btn').click();
    await expect(banner).toHaveCount(0, { timeout: 10000 });
  });

  test('prevents false-positive Vite failover while /@vite/client is alive, and fails over cleanly when Vite is truly down', async ({ page }) => {
    let fail5173Api = false;
    let failViteClient = false;
    let viteClientProbeCount = 0;

    await page.routeWebSocket('**/ws', (ws) => {
      ws.onMessage(() => {});
    });

    await page.route('**/@vite/client', async (route) => {
      viteClientProbeCount += 1;
      if (failViteClient) {
        await route.abort('connectionrefused');
        return;
      }
      if (route.request().method() === 'HEAD') {
        await route.fulfill({ status: 200, contentType: 'application/javascript', body: '' });
        return;
      }
      await route.continue();
    });

    await page.route('**/api/**', async (route) => {
      const url = new URL(route.request().url());
      if (url.port === '8000') {
        if (url.pathname === '/api/health') {
          await route.fulfill({
            status: 200,
            contentType: 'application/json',
            headers: { 'Access-Control-Allow-Origin': '*' },
            body: JSON.stringify({ status: 'ok' }),
          });
          return;
        }
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          headers: { 'Access-Control-Allow-Origin': '*' },
          body: JSON.stringify(url.pathname === '/api/projects' || url.pathname === '/api/frames' || url.pathname === '/api/recapture-queue' ? [] : { status: 'ok' }),
        });
        return;
      }
      if (fail5173Api) {
        await route.abort('connectionrefused');
        return;
      }
      await route.continue();
    });

    await page.goto('/', { waitUntil: 'domcontentloaded' });
    await expect(page.getByTestId('vite-failover-banner')).toHaveCount(0, { timeout: 10000 });

    // Phase 1: Simulate saturated/failing API requests while Vite dev server (/@vite/client) is still alive.
    // Must NOT show false-positive "Vite dev server (port 5173) unreachable" failover banner!
    viteClientProbeCount = 0;
    fail5173Api = true;
    await page.waitForTimeout(3200);
    expect(viteClientProbeCount).toBeGreaterThanOrEqual(1);
    await expect(page.getByTestId('vite-failover-banner')).toHaveCount(0);

    // Phase 2: Now simulate Vite itself actually going down (/@vite/client connection refused) while :8000 is alive.
    // Genuine live failover banner must activate!
    failViteClient = true;
    await expect(page.getByTestId('vite-failover-banner')).toBeVisible({ timeout: 10000 });
    await expect(page.getByTestId('vite-failover-banner')).toContainText(/Vite dev server \(port 5173\) unreachable/);

    // Phase 3: Restore Vite proxy and confirm automatic recovery back to primary connection
    failViteClient = false;
    fail5173Api = false;
    await expect(page.getByTestId('vite-failover-banner')).toHaveCount(0, { timeout: 10000 });
  });

  test('switching bundle parts in OCR Line Inspector sends switch_device_file=false without device hijack', async ({ page }) => {
    const activatePayloads: any[] = [];

    const mockProjects = [
      {
        id: 'proj_bundle_p1',
        name: 'InsuranceApp_part1.md',
        bundle_id: 'bundle_insurance_e2e',
        bundle_name: 'InsuranceApp',
        part_number: 1,
        total_parts: 2,
        part_file_name: 'InsuranceApp_part1.md',
        is_bundle_part: true,
        is_active: 1,
        status: 'active',
        frame_count: 2,
        line_count: 50,
        verified_lines: 50,
        total_lines: 50,
        target_total_lines: 100,
      },
      {
        id: 'proj_bundle_p2',
        name: 'InsuranceApp_part2.md',
        bundle_id: 'bundle_insurance_e2e',
        bundle_name: 'InsuranceApp',
        part_number: 2,
        total_parts: 2,
        part_file_name: 'InsuranceApp_part2.md',
        is_bundle_part: true,
        is_active: 0,
        status: 'pending',
        frame_count: 1,
        line_count: 25,
        verified_lines: 25,
        total_lines: 25,
        target_total_lines: 100,
      },
    ];

    const mockMultipart = {
      auto_chain_enabled: true,
      is_multipart: true,
      bundle_id: 'bundle_insurance_e2e',
      base_prefix: 'InsuranceApp',
      current_part: 1,
      total_parts: 2,
      active_file_name: 'InsuranceApp_part1.md',
      available_parts: [1, 2],
      predetermined_parts: [
        { file_name: 'InsuranceApp_part1.md', part_number: 1, total_parts: 2, status: 'scanning', files_in_part: 2, declared_lines: 100 },
        { file_name: 'InsuranceApp_part2.md', part_number: 2, total_parts: 2, status: 'completed', files_in_part: 2, declared_lines: 100 },
      ],
    };

    await page.routeWebSocket('**/ws', (ws) => {
      ws.onMessage(() => {});
    });

    await page.route('**/api/projects', async (route) => {
      await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(mockProjects) });
    });
    await page.route('**/api/dag/multipart/status', async (route) => {
      await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ status: 'ok', multipart_state: mockMultipart }) });
    });
    await page.route('**/api/device/alignment', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ status: 'aligned', is_aligned: true, file_name: 'InsuranceApp_part1.md', part_number: 1, total_parts: 2, is_multipart: true }),
      });
    });
    await page.route('**/api/dag/status', async (route) => {
      await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ capture_loop_running: false, running: false, nodes: {}, groups: {} }) });
    });
    await page.route('**/api/telemetry', async (route) => {
      await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ phase: 'STANDBY', capture_loop_running: false }) });
    });
    await page.route('**/api/dag/multipart/activate-part', async (route) => {
      const body = route.request().postDataJSON();
      activatePayloads.push(body);
      const pn = Number(body?.part_number || 2);
      const activeP = mockProjects.find((p) => p.part_number === pn) || mockProjects[1];
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          status: 'success',
          project: { ...activeP, is_active: 1 },
          projects: mockProjects.map((p) => ({ ...p, is_active: p.part_number === pn ? 1 : 0 })),
          frames: [],
          document: { total_lines: activeP.total_lines, issue_count: 0, min_line: 1, max_line: activeP.total_lines, lines: [] },
          multipart_state: { ...mockMultipart, current_part: pn, active_file_name: activeP.part_file_name },
          part_number: pn,
          device_switch_queued: false,
        }),
      });
    });

    await page.goto('/', { waitUntil: 'domcontentloaded' });

    const collapsedRail = page.getByTestId('projects-collapsed-rail');
    if (await collapsedRail.isVisible().catch(() => false)) {
      await collapsedRail.click();
    }

    // Switch to OCR Line Inspector mode
    await page.getByRole('tab', { name: /OCR Line Inspector/i }).click();

    // Click Part 2 chip in the left sidebar strip
    const part2Chip = page.getByTestId('strip-part-chip-2');
    await expect(part2Chip).toBeVisible({ timeout: 10000 });
    await part2Chip.locator('span').last().click();

    await expect.poll(() => activatePayloads.length, { timeout: 5000 }).toBeGreaterThanOrEqual(1);
    expect(activatePayloads[0].part_number).toBe(2);
    expect(activatePayloads[0].switch_device_file).toBe(false);
    await expect(page.getByTestId('vite-failover-banner')).toHaveCount(0);
    await expect(page.getByTestId('backend-unreachable-banner')).toHaveCount(0);
  });
});
