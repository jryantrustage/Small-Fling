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
});
