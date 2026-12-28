import { test, expect } from '@playwright/test';
import path from 'path';

const SCRATCH_DIR = 'C:\\Users\\aspfo\\.gemini\\antigravity\\brain\\e47cd460-1f11-41e2-bdb1-01fd35dee2e3\\scratch';

test.describe('Connection Startup, Retry Countdown & State Synchronization Recovery', () => {
  test('shows establishing connection on startup, live countdown on interruption, and data-sync progress bar with prior state reconciliation', async ({ page }) => {
    let simulateInitialWarmup = true;
    let simulateOutage = false;
    let driftServerActiveProjectAfterRestart = false;
    const outageRequests: string[] = [];
    const activateCalls: string[] = [];
    let healthAttempts = 0;

    const mockProjects = [
      {
        id: 'proj_prior_p1',
        name: 'InsuranceApp_part1.md',
        bundle_id: 'bundle_sync_test',
        bundle_name: 'InsuranceApp',
        part_number: 1,
        total_parts: 2,
        is_active: 1,
        status: 'active',
        frame_count: 5,
        line_count: 120,
        verified_lines: 120,
        total_lines: 120,
        target_total_lines: 120,
      },
      {
        id: 'proj_other_p2',
        name: 'InsuranceApp_part2.md',
        bundle_id: 'bundle_sync_test',
        bundle_name: 'InsuranceApp',
        part_number: 2,
        total_parts: 2,
        is_active: 0,
        status: 'pending',
        frame_count: 1,
        line_count: 20,
        verified_lines: 20,
        total_lines: 20,
        target_total_lines: 100,
      },
    ];

    await page.routeWebSocket('**/ws', (ws) => {
      ws.onMessage(() => {});
    });

    await page.route('**/api/**', async (route) => {
      const url = new URL(route.request().url());
      const pathAndQuery = `${url.pathname}${url.search}`;

      // Simulate brief startup warmup delay on first /api/health probe
      if (simulateInitialWarmup && url.pathname === '/api/health') {
        healthAttempts += 1;
        await new Promise((r) => setTimeout(r, 900));
        if (healthAttempts === 1) {
          await route.fulfill({
            status: 503,
            contentType: 'application/json',
            body: JSON.stringify({ status: 'unavailable', supervisor_status: 'starting' }),
          });
          return;
        }
        simulateInitialWarmup = false;
        await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ status: 'ok' }) });
        return;
      }

      if (simulateOutage) {
        outageRequests.push(pathAndQuery);
        await route.fulfill({
          status: 503,
          contentType: 'application/json',
          headers: { 'Retry-After': '2', 'X-Rehydrate-Proxy-Error': 'ECONNREFUSED' },
          body: JSON.stringify({
            status: 'unavailable',
            code: 'ECONNREFUSED',
            backend_down: true,
            supervisor_status: 'restarting',
            url: pathAndQuery,
            message: 'FastAPI backend restarting — reconnecting...',
          }),
        });
        return;
      }

      // Add a small controlled delay during post-countdown hydration so the determinate progress bar is visibly verified
      if (driftServerActiveProjectAfterRestart && (url.pathname === '/api/projects' || url.pathname === '/api/frames')) {
        await new Promise((r) => setTimeout(r, 350));
      }

      if (url.pathname === '/api/health') {
        await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ status: 'ok' }) });
        return;
      }

      if (url.pathname === '/api/projects' && route.request().method() === 'GET') {
        // After server restart, simulate server defaulting active project to proj_other_p2 instead of prior proj_prior_p1
        const payload = mockProjects.map((p) => ({
          ...p,
          is_active: driftServerActiveProjectAfterRestart
            ? (p.id === 'proj_other_p2' ? 1 : 0)
            : (p.id === 'proj_prior_p1' ? 1 : 0),
        }));
        await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(payload) });
        return;
      }

      if (url.pathname.match(/^\/api\/projects\/[^/]+\/activate$/) && route.request().method() === 'POST') {
        activateCalls.push(url.pathname);
        driftServerActiveProjectAfterRestart = false;
        await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ status: 'success' }) });
        return;
      }

      if (url.pathname === '/api/projects/bundle-maps') {
        await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ bundle_maps: {} }) });
        return;
      }
      if (url.pathname === '/api/document') {
        await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ total_lines: 120, issue_count: 0, min_line: 1, max_line: 120, lines: [] }) });
        return;
      }
      if (url.pathname === '/api/frames' || url.pathname === '/api/recapture-queue') {
        await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([]) });
        return;
      }
      if (url.pathname === '/api/config') {
        await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ api_key_configured: false, auto_enter_pin: false }) });
        return;
      }
      if (url.pathname === '/api/pipeline/mode') {
        await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ pipeline_mode: 'local' }) });
        return;
      }
      if (url.pathname === '/api/telemetry') {
        await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ phase: 'STANDBY', capture_loop_running: false }) });
        return;
      }
      if (url.pathname === '/api/dag/status') {
        await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ capture_loop_running: false, running: false, nodes: {}, groups: {} }) });
        return;
      }
      if (url.pathname === '/api/dag/multipart/status') {
        await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ status: 'ok', multipart_state: { is_multipart: false, available_parts: [], exported_parts: [], auto_chain_enabled: true } }) });
        return;
      }
      if (url.pathname === '/api/sessions') {
        await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ sessions: [{ id: 'sess_e2e', name: 'Session E2E', is_active: true }], active_session_id: 'sess_e2e' }) });
        return;
      }

      await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ status: 'ok' }) });
    });

    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto('/', { waitUntil: 'domcontentloaded' });

    // 1. Startup must show calm "Establishing connection to server..." — NEVER a red unreachable failure banner!
    const establishingBanner = page.getByTestId('backend-establishing-banner');
    await expect(establishingBanner).toBeVisible({ timeout: 4000 });
    await expect(establishingBanner).toContainText(/Establishing connection to server/i);
    await expect(page.getByTestId('backend-unreachable-banner')).toHaveCount(0);
    await page.screenshot({ path: path.join(SCRATCH_DIR, 'conn_phase1_establishing.png') });

    // Once startup connects, sync progress completes and both banners clear
    await expect(establishingBanner).toHaveCount(0, { timeout: 10000 });
    await expect(page.getByTestId('backend-sync-banner')).toHaveCount(0, { timeout: 10000 });
    await expect(page.getByTestId('backend-unreachable-banner')).toHaveCount(0);

    // 2. Interrupt the live connection -> must show "Attempting retry connection in <countdown> seconds"
    simulateOutage = true;
    driftServerActiveProjectAfterRestart = true;

    const countdownBanner = page.getByTestId('backend-unreachable-banner');
    await expect(countdownBanner).toBeVisible({ timeout: 10000 });
    await expect(countdownBanner).toHaveAttribute('data-connection-phase', 'retry_countdown');
    await expect(countdownBanner).toContainText(/Attempting retry connection in \d+ seconds?/i);
    await expect(page.getByTestId('backend-retry-now-btn')).toBeVisible();

    const firstVal = Number(await page.getByTestId('backend-retry-countdown-value').textContent());
    expect(firstVal).toBeGreaterThanOrEqual(2);
    await page.screenshot({ path: path.join(SCRATCH_DIR, 'conn_phase2_countdown.png') });

    // 3. Verify countdown ticks down AND offline circuit breaker blocks /api/device/* and /api/frames storms
    outageRequests.length = 0;
    await page.waitForTimeout(1600);
    const secondVal = Number(await page.getByTestId('backend-retry-countdown-value').textContent());
    expect(secondVal).toBeLessThan(firstVal);
    expect(outageRequests.filter((p) => p.startsWith('/api/device/')).length).toBe(0);
    expect(outageRequests.filter((p) => p === '/api/frames').length).toBe(0);

    // 4. Restore server BEFORE countdown hits 0 — wait for countdown to naturally expire and launch Data Initialization Progress Bar!
    simulateOutage = false;
    const syncBanner = page.getByTestId('backend-sync-banner');
    await expect(syncBanner).toBeVisible({ timeout: 8000 });
    await expect(page.getByTestId('backend-sync-progress-bar')).toBeVisible();
    await page.screenshot({ path: path.join(SCRATCH_DIR, 'conn_phase3_sync_progress.png') });

    // Verify server-side active project was automatically reconciled back to prior local selection (proj_prior_p1)!
    await expect.poll(() => activateCalls.length, { timeout: 8000 }).toBeGreaterThanOrEqual(1);
    expect(activateCalls[0]).toContain('/api/projects/proj_prior_p1/activate');

    // Sync banner clears cleanly after hitting 100%
    await expect(syncBanner).toHaveCount(0, { timeout: 10000 });
    await expect(countdownBanner).toHaveCount(0);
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
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(url.pathname === '/api/projects' || url.pathname === '/api/frames' || url.pathname === '/api/recapture-queue' ? [] : { status: 'ok' }),
      });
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

    await page.route('**/api/**', async (route) => {
      const url = new URL(route.request().url());
      if (url.pathname === '/api/frames' || url.pathname === '/api/recapture-queue') {
        await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([]) });
        return;
      }
      await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ status: 'ok' }) });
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

    // Simultaneous workbench shows Explorer & OCR Inspector immediately without view switching
    await expect(page.getByTestId('workbench-tile-ocr_inspector')).toBeVisible({ timeout: 10000 });

    // Click Part 2 card in the Explorer sidebar (simultaneous with OCR Inspector)
    const part2Card = page.getByTestId('bundle-part-card').filter({ hasText: 'InsuranceApp_part2.md' });
    await expect(part2Card).toBeVisible({ timeout: 10000 });
    await part2Card.click();

    await expect.poll(() => activatePayloads.length, { timeout: 5000 }).toBeGreaterThanOrEqual(1);
    expect(activatePayloads[0].part_number).toBe(2);
    expect(activatePayloads[0].switch_device_file).toBe(false);
    await expect(page.getByTestId('vite-failover-banner')).toHaveCount(0);
    await expect(page.getByTestId('backend-unreachable-banner')).toHaveCount(0);
  });
});
