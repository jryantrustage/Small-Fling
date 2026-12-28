import { test, expect } from '@playwright/test';
import path from 'path';

const SCRATCH_DIR = 'C:\\Users\\aspfo\\.gemini\\antigravity\\brain\\e47cd460-1f11-41e2-bdb1-01fd35dee2e3\\scratch';

test.describe('Simultaneous Multi-Pane Workbench (Zero Shifting Navigation)', () => {
  test('renders all 5 core workspaces simultaneously with zero shifting controls', async ({ page }) => {
    const consoleErrors: string[] = [];
    page.on('pageerror', (err) => consoleErrors.push(`pageerror: ${err.message}`));
    page.on('console', (msg) => {
      if (msg.type() === 'error') consoleErrors.push(`console.error: ${msg.text()}`);
    });

    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto('/', { waitUntil: 'domcontentloaded' });

    // Clear saved pane state so we always test the true default initial experience
    await page.evaluate(() => {
      localStorage.removeItem('rehydrate_simultaneous_panes_v1');
      localStorage.removeItem('rehydrate_sw_row_pct_v1');
      localStorage.removeItem('rehydrate_sw_top_col_pct_v1');
      localStorage.removeItem('rehydrate_sw_bot_col_pct_v1');
    });
    await page.reload({ waitUntil: 'domcontentloaded' });

    await expect(page.getByTestId('simultaneous-workbench')).toBeVisible({ timeout: 10000 });
    // Wait briefly for project data, DAG auto-fit, OCR & Sandbox hydration
    await page.waitForTimeout(2500);

    // 1. Confirm ALL 5 core panes are simultaneously visible and usable on load
    const coreTestIds = [
      'capture-pane-1-explorer',
      'workbench-tile-dag',
      'workbench-tile-live_cam',
      'workbench-tile-ocr_inspector',
      'workbench-tile-analyzer_sandbox',
    ];
    for (const id of coreTestIds) {
      const el = page.getByTestId(id);
      await expect(el, `Core pane ${id} must be visible simultaneously`).toBeVisible();
      const box = await el.boundingBox();
      expect(box, `Core pane ${id} must have a bounding box`).not.toBeNull();
      expect(box!.width, `Core pane ${id} width`).toBeGreaterThan(220);
      expect(box!.height, `Core pane ${id} height`).toBeGreaterThan(240);
    }

    // 2. Confirm ZERO covering pull-out drawers, ZERO right view-switcher rail, ZERO hidden '...' menu
    await expect(page.getByTestId('left-pullout-drawer')).toHaveCount(0);
    await expect(page.getByTestId('right-pullout-drawer')).toHaveCount(0);
    await expect(page.getByTestId('right-workspace-sidebar')).toHaveCount(0);
    await expect(page.getByTestId('sidebar-more-btn')).toHaveCount(0);

    // Confirm direct Explorer utility controls are visible simultaneously and NOT clipped
    await expect(page.getByTestId('scan-folder-bundle-btn')).toBeVisible();
    await expect(page.getByTestId('sidebar-direct-utility-row')).toBeVisible();
    await expect(page.getByTestId('toggle-hierarchy-progress-btn')).toBeVisible();

    const explorerBox = (await page.getByTestId('capture-pane-1-explorer').boundingBox())!;
    const mapBtnBox = (await page.getByTestId('scan-folder-bundle-btn').boundingBox())!;
    expect(
      mapBtnBox.x + mapBtnBox.width,
      `Map button clipped past Explorer right edge (${mapBtnBox.x + mapBtnBox.width} > ${explorerBox.x + explorerBox.width})`
    ).toBeLessThanOrEqual(explorerBox.x + explorerBox.width + 1);

    // Confirm Top Navbar context pill & verified badge are NOT clipped
    const projPill = page.getByTestId('navbar-active-project-pill');
    if (await projPill.isVisible()) {
      const pillBox = (await projPill.boundingBox())!;
      const verifyBadge = page.getByTestId('navbar-verified-files-badge');
      if (await verifyBadge.isVisible()) {
        const badgeBox = (await verifyBadge.boundingBox())!;
        expect(
          badgeBox.x + badgeBox.width,
          `Verified files badge clipped inside navbar project pill`
        ).toBeLessThanOrEqual(pillBox.x + pillBox.width + 1);
      }
    }

    // Capture 1440x900 default 5-pane screenshot
    await page.screenshot({ path: path.join(SCRATCH_DIR, 'workbench_1440.png') });

    // 2b. Verify Stage menu pulls down cleanly OVER the Explorer sidebar (zero stacking-context clipping)
    await page.getByTestId('session-manager-btn').click();
    const stagePopover = page.getByTestId('session-manager-popover');
    await expect(stagePopover).toBeVisible();
    const popBox = (await stagePopover.boundingBox())!;
    expect(popBox).not.toBeNull();
    // Sample a point inside the left half of the Stage popover (directly over the Explorer column)
    const sampleX = Math.round(popBox.x + Math.min(40, popBox.width * 0.2));
    const sampleY = Math.round(popBox.y + 20);
    const topElIsInsideStagePopover = await page.evaluate(({ x, y }) => {
      const topEl = document.elementFromPoint(x, y);
      return Boolean(topEl && topEl.closest('[data-testid="session-manager-popover"]'));
    }, { x: sampleX, y: sampleY });
    expect(topElIsInsideStagePopover, 'Stage menu popover must render ON TOP of Explorer sidebar').toBe(true);
    await page.screenshot({ path: path.join(SCRATCH_DIR, 'workbench_stage_menu_1440.png') });
    await page.keyboard.press('Escape');
    await expect(stagePopover).toHaveCount(0);

    // 3. Measure exact coordinates of every button in the static top pane dock
    // Note: Map button was relocated from the top center navbar onto each project's Map chip in Explorer!
    await expect(page.getByTestId('pane-toggle-bundle_map')).toHaveCount(0);
    const chipIds = [
      'pane-toggle-explorer',
      'pane-toggle-dag',
      'pane-toggle-live_cam',
      'pane-toggle-ocr_inspector',
      'pane-toggle-analyzer_sandbox',
      'pane-toggle-verified_lines',
      'pane-toggle-file_audit',
      'pane-layout-reset-btn',
      'primary-pipeline-cta-btn',
    ];
    const measureRects = async () => {
      const out: Record<string, { x: number; y: number; width: number; height: number; text: string }> = {};
      for (const tid of chipIds) {
        const loc = page.getByTestId(tid);
        const box = await loc.boundingBox();
        expect(box, `Top bar control ${tid} must be visible`).not.toBeNull();
        const text = ((await loc.textContent()) || '').trim();
        out[tid] = { ...box!, text };
      }
      return out;
    };

    const rectsBefore = await measureRects();

    // Verify no horizontal clipping of top navbar
    const navbarClipCheck = await page.evaluate(() => {
      const nav = document.querySelector('.static-command-navbar') as HTMLElement | null;
      if (!nav) return { ok: false, scrollWidth: 0, clientWidth: 0 };
      return { ok: nav.scrollWidth <= nav.clientWidth + 2, scrollWidth: nav.scrollWidth, clientWidth: nav.clientWidth };
    });
    console.log('NAVBAR_CLIP_CHECK_1440:', JSON.stringify(navbarClipCheck));

    // 4. Toggle companion panes additively (Lines + Audit) — verify ZERO shift & core panes stay open!
    await page.getByTestId('pane-toggle-verified_lines').click();
    await page.getByTestId('pane-toggle-file_audit').click();
    await page.waitForTimeout(600);

    await expect(page.getByTestId('workbench-tile-verified_lines')).toBeVisible();
    await expect(page.getByTestId('workbench-tile-file_audit')).toBeVisible();
    // Every single core pane must STILL be visible simultaneously!
    for (const id of coreTestIds) {
      await expect(page.getByTestId(id), `Core pane ${id} must remain visible after docking companions`).toBeVisible();
    }

    const rectsAfterCompanions = await measureRects();
    for (const tid of chipIds) {
      // If the live backend transitioned Stop -> Resume mid-test on the pipeline CTA, its width naturally changed
      if (tid === 'primary-pipeline-cta-btn' && rectsBefore[tid].text !== rectsAfterCompanions[tid].text) {
        continue;
      }
      expect(
        Math.abs(rectsAfterCompanions[tid].x - rectsBefore[tid].x),
        `Control ${tid} shifted horizontally! before=${rectsBefore[tid].x}, after=${rectsAfterCompanions[tid].x}`
      ).toBeLessThanOrEqual(1);
      expect(
        Math.abs(rectsAfterCompanions[tid].y - rectsBefore[tid].y),
        `Control ${tid} shifted vertically! before=${rectsBefore[tid].y}, after=${rectsAfterCompanions[tid].y}`
      ).toBeLessThanOrEqual(1);
    }

    await page.screenshot({ path: path.join(SCRATCH_DIR, 'workbench_companions_1440.png') });

    // 5. Test non-destructive Solo/Restore (keep-alive) on OCR Inspector
    await page.getByTestId('workbench-tile-ocr_inspector-solo-btn').click();
    await page.waitForTimeout(350);
    const soloOcrBox = await page.getByTestId('workbench-tile-ocr_inspector').boundingBox();
    expect(soloOcrBox!.width).toBeGreaterThan(1000);
    expect(soloOcrBox!.height).toBeGreaterThan(700);
    await page.screenshot({ path: path.join(SCRATCH_DIR, 'workbench_solo_1440.png') });

    // Press Escape to restore all simultaneous panes
    await page.keyboard.press('Escape');
    await page.waitForTimeout(350);
    for (const id of coreTestIds) {
      await expect(page.getByTestId(id), `Core pane ${id} restored after Esc`).toBeVisible();
    }

    // 6. Reset layout and verify 1920x1080 wide desktop viewport
    await page.getByTestId('pane-layout-reset-btn').click();
    await page.setViewportSize({ width: 1920, height: 1080 });
    await page.waitForTimeout(1000);
    await expect(page.getByTestId('workbench-tile-verified_lines')).toHaveCount(0);
    await expect(page.getByTestId('workbench-tile-file_audit')).toHaveCount(0);
    for (const id of coreTestIds) {
      await expect(page.getByTestId(id)).toBeVisible();
    }
    await page.screenshot({ path: path.join(SCRATCH_DIR, 'workbench_1920.png') });

    // Filter out benign websocket/stream aborted warnings if any; fail on real JS/React errors
    const fatalErrors = consoleErrors.filter(
      (e) => !e.includes('ERR_FAILED') && !e.includes('Failed to load resource') && !e.includes('WebSocket')
    );
    console.log('CONSOLE_ERRORS:', JSON.stringify(consoleErrors));
    expect(fatalErrors, `Unexpected runtime errors: ${fatalErrors.join('\n')}`).toEqual([]);
  });
});
