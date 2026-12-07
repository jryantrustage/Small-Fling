import { test, expect } from '@playwright/test';

test.describe('Frames Filmstrip, Workspace State Persistence & Bidirectional Line Sync', () => {
  test.setTimeout(90000);

  test('1. Frames Filmstrip renders, virtualizes, caches thumbnails, and fast-scrolls with horizontal fader', async ({ page }) => {
    const thumbRequests: string[] = [];
    page.on('request', (req) => {
      if (req.url().includes('/thumbnail?')) {
        thumbRequests.push(req.url());
      }
    });

    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto('/');
    await page.waitForSelector('#root', { state: 'visible', timeout: 15000 });

    // Switch to Tab 2: OCR Line Inspector
    const ocrTab = page.getByRole('tab', { name: /2\. OCR Line Inspector/i });
    await expect(ocrTab).toBeVisible({ timeout: 10000 });
    await ocrTab.click();

    const workspace = page.getByTestId('ocr-line-inspector-workspace');
    await expect(workspace).toBeVisible({ timeout: 10000 });

    const strip = workspace.getByTestId('virtualized-frame-strip');
    await expect(strip).toBeVisible({ timeout: 10000 });

    // Wait for frames and initial cards to mount
    await expect(strip.locator('.virtualized-frame-row .frame-card').first()).toBeVisible({ timeout: 10000 });

    // 1. Verify scrollable layout (NOT expanded to 200,000px!)
    const metrics = await strip.evaluate((el) => ({
      clientHeight: el.clientHeight,
      scrollHeight: el.scrollHeight,
      renderedRows: el.querySelectorAll('.virtualized-frame-row').length,
    }));
    expect(metrics.clientHeight).toBeGreaterThan(250);
    expect(metrics.clientHeight).toBeLessThan(1100);
    expect(metrics.scrollHeight).toBeGreaterThan(metrics.clientHeight * 2);
    // Endless virtualization: only a small slice of rows is rendered in the DOM
    expect(metrics.renderedRows).toBeGreaterThan(2);
    expect(metrics.renderedRows).toBeLessThan(60);

    // 2. Verify thumbnails actually load via JIT WebP endpoint
    await page.waitForFunction(
      () => {
        const imgs = Array.from(
          document.querySelectorAll('[data-testid="ocr-line-inspector-workspace"] [data-testid="virtualized-frame-strip"] img')
        ) as HTMLImageElement[];
        return imgs.length > 0 && imgs.some((img) => img.complete && img.naturalWidth > 0);
      },
      { timeout: 10000 }
    );
    expect(thumbRequests.length).toBeGreaterThan(0);

    // Capture screenshot of fixed initial filmstrip
    await page.screenshot({ path: 'test-results/screenshots/filmstrip_01_initial.png' });

    // 3. Test horizontal fader fast-scroll to middle (~50%) and end (100%) and back to start (0%)
    const slider = workspace.getByTestId('frame-strip-range-slider');
    await expect(slider).toBeVisible();
    const maxVal = Number(await slider.getAttribute('max'));
    expect(maxVal).toBeGreaterThan(10);

    const midIdx = Math.floor(maxVal / 2);
    await slider.fill(String(midIdx));
    await slider.dispatchEvent('input');
    await slider.dispatchEvent('change');
    await page.waitForTimeout(200);

    const midState = await strip.evaluate((el) => {
      const rect = el.getBoundingClientRect();
      const rows = Array.from(el.querySelectorAll('.virtualized-frame-row')) as HTMLElement[];
      const visibleInViewport = rows.filter((r) => {
        const rr = r.getBoundingClientRect();
        return rr.bottom > rect.top && rr.top < rect.bottom;
      }).length;
      return { scrollTop: el.scrollTop, visibleInViewport, totalRendered: rows.length };
    });
    expect(midState.scrollTop).toBeGreaterThan(500);
    expect(midState.visibleInViewport).toBeGreaterThan(0);

    // Scrub all the way to the end (100%)
    await slider.fill(String(maxVal));
    await slider.dispatchEvent('input');
    await slider.dispatchEvent('change');
    await page.waitForTimeout(300);

    const endState = await strip.evaluate((el) => {
      const rect = el.getBoundingClientRect();
      const rows = Array.from(el.querySelectorAll('.virtualized-frame-row')) as HTMLElement[];
      const visibleInViewport = rows.filter((r) => {
        const rr = r.getBoundingClientRect();
        return rr.bottom > rect.top && rr.top < rect.bottom;
      }).length;
      return {
        scrollTop: el.scrollTop,
        maxScroll: el.scrollHeight - el.clientHeight,
        visibleInViewport,
      };
    });
    expect(endState.scrollTop).toBeGreaterThan(endState.maxScroll - 40);
    expect(endState.visibleInViewport).toBeGreaterThan(0);

    // Wait for thumbnails at end to load, then capture screenshot
    await page.waitForFunction(
      () => {
        const imgs = Array.from(
          document.querySelectorAll('[data-testid="ocr-line-inspector-workspace"] [data-testid="virtualized-frame-strip"] img')
        ) as HTMLImageElement[];
        return imgs.length > 0 && imgs.some((img) => img.complete && img.naturalWidth > 0);
      },
      { timeout: 10000 }
    );
    await page.screenshot({ path: 'test-results/screenshots/filmstrip_02_fader_end.png' });

    // Scrub back to top (0) and verify cached thumbnails render instantly without broken frames
    await slider.fill('0');
    await slider.dispatchEvent('input');
    await slider.dispatchEvent('change');
    await page.waitForTimeout(200);

    const backTopState = await strip.evaluate((el) => {
      const imgs = Array.from(el.querySelectorAll('img')) as HTMLImageElement[];
      return {
        scrollTop: el.scrollTop,
        loadedCount: imgs.filter((i) => i.complete && i.naturalWidth > 0).length,
      };
    });
    expect(backTopState.scrollTop).toBeLessThan(10);
    expect(backTopState.loadedCount).toBeGreaterThan(0);
  });

  test('2. Preserves OCR Inspector & Analyzer Sandbox state across tab switching AND syncs line selection bidirectionally', async ({ page }) => {
    let workspaceFetchCount = 0;
    page.on('request', (req) => {
      if (/\/api\/analyzer\/workspace\/[^/]+$/.test(new URL(req.url()).pathname)) {
        workspaceFetchCount += 1;
      }
    });

    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto('/');
    await page.waitForSelector('#root', { state: 'visible', timeout: 15000 });

    const captureTab = page.getByRole('tab', { name: /1\. Capture & DAG Flow/i });
    const ocrTab = page.getByRole('tab', { name: /2\. OCR Line Inspector/i });
    const analyzerTab = page.getByRole('tab', { name: /3\. Analyzer & Sandbox IDE/i });

    // --- Step A: Open OCR Line Inspector, customize state & select line 75 (Page 4 -> .vscode/launch.json line 4) ---
    await ocrTab.click();
    const ocrWs = page.getByTestId('ocr-line-inspector-workspace');
    await expect(ocrWs).toBeVisible({ timeout: 10000 });

    // Zoom in once (100% -> 125%) to test state persistence
    await ocrWs.locator('button[title="Zoom In"]').click();
    await expect(ocrWs).toContainText('125%');

    // Jump filmstrip to Line 75 via Pg#/L# jump input
    const jumpInput = ocrWs.getByTestId('frame-strip-jump-input');
    await jumpInput.fill('L75');
    await jumpInput.press('Enter');

    // Wait for Gutter row 75 to appear in OCR Line Inspector table, then click it
    const row75 = ocrWs.locator('tr[data-gutter-row="75"]');
    await expect(row75).toBeVisible({ timeout: 10000 });
    await row75.click();
    await expect(row75).toHaveClass(/selected/);

    // Remember filmstrip scrollTop before switching tabs
    const stripBeforeSwitch = await ocrWs.getByTestId('virtualized-frame-strip').evaluate((el) => el.scrollTop);

    // --- Step B: Switch to Analyzer Sandbox -> Verify synced to line 75 in Reproduced Markdown ---
    await analyzerTab.click();
    const analyzerWs = page.getByTestId('analyzer-sandbox-workspace');
    await expect(analyzerWs).toBeVisible({ timeout: 10000 });

    const bridgePanel = analyzerWs.getByTestId('md-vfs-bridge-panel');
    await expect(bridgePanel).toBeVisible({ timeout: 15000 });

    // Wait for Reproduced Markdown row for bundle/gutter line 75 to be selected!
    const mdRow75 = bridgePanel.locator('[data-md-bundle-line="75"]');
    await expect(mdRow75).toBeVisible({ timeout: 15000 });
    await expect(mdRow75).toHaveClass(/selected/);

    const fetchesAfterInitialAnalyzerLoad = workspaceFetchCount;
    expect(fetchesAfterInitialAnalyzerLoad).toBeGreaterThanOrEqual(1);

    await page.screenshot({ path: 'test-results/screenshots/sync_01_ocr_to_analyzer_L75.png' });

    // --- Step C: In Analyzer Sandbox Reproduced Markdown, select a DIFFERENT line (e.g. L100 -> Page 5, frame_00097_00120) ---
    const mdRow100 = bridgePanel.locator('[data-md-bundle-line="100"]');
    await expect(mdRow100).toBeVisible({ timeout: 10000 });
    await mdRow100.click();
    await expect(mdRow100).toHaveClass(/selected/);

    // Also enter a filter string in Analyzer VFS search to verify state persistence
    const vfsFilterInput = analyzerWs.locator('input[placeholder="Filter VFS files..."]');
    await vfsFilterInput.fill('launch');
    await expect(vfsFilterInput).toHaveValue('launch');

    // --- Step D: Switch back to OCR Line Inspector -> Verify saved state (125% zoom) AND synced to line 100! ---
    await ocrTab.click();
    await expect(ocrWs).toBeVisible();

    // State persisted: zoom is STILL 125%!
    await expect(ocrWs).toContainText('125%');

    // Synced from Reproduced Markdown: frame jumped to Ln 97-120 and Gutter row 100 is selected!
    const row100 = ocrWs.locator('tr[data-gutter-row="100"]');
    await expect(row100).toBeVisible({ timeout: 10000 });
    await expect(row100).toHaveClass(/selected/);

    // Verify glowing overlay beam renders after switching back!
    await expect(ocrWs.getByTestId('ocr-source-to-table-beam')).toBeVisible({ timeout: 5000 });

    await page.screenshot({ path: 'test-results/screenshots/sync_02_analyzer_to_ocr_L100.png' });

    // --- Step E: Switch to Capture & DAG Flow, then back to Analyzer Sandbox -> Verify Analyzer state persisted with ZERO workspace re-fetches ---
    await captureTab.click();
    await page.waitForTimeout(300);
    await analyzerTab.click();
    await expect(analyzerWs).toBeVisible();

    // Saved filter and selected reproduced markdown line 100 are STILL intact!
    await expect(vfsFilterInput).toHaveValue('launch');
    await expect(bridgePanel.locator('[data-md-bundle-line="100"]')).toHaveClass(/selected/);
    // Keep-alive avoided re-fetching /api/analyzer/workspace/{pid}!
    expect(workspaceFetchCount).toBe(fetchesAfterInitialAnalyzerLoad);

    // And switching back to OCR Inspector without changing selection keeps filmstrip & L100 intact
    await ocrTab.click();
    await expect(ocrWs.locator('tr[data-gutter-row="100"]')).toHaveClass(/selected/);
    const stripAfterRoundTrip = await ocrWs.getByTestId('virtualized-frame-strip').evaluate((el) => el.scrollTop);
    expect(stripAfterRoundTrip).toBeGreaterThanOrEqual(stripBeforeSwitch);
  });

  test('3. Syncs OCR Line Inspector when selecting a VFS file (e.g. .vscode/settings.json) or marker row in Reproduced Markdown, and vice versa', async ({ page }) => {
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto('/');
    await page.waitForSelector('#root', { state: 'visible', timeout: 15000 });

    const ocrTab = page.getByRole('tab', { name: /2\. OCR Line Inspector/i });
    const analyzerTab = page.getByRole('tab', { name: /3\. Analyzer & Sandbox IDE/i });

    // Open Analyzer Sandbox first and click .vscode/settings.json in the VFS File Tree (matches user screenshot)
    await analyzerTab.click();
    const analyzerWs = page.getByTestId('analyzer-sandbox-workspace');
    await expect(analyzerWs).toBeVisible({ timeout: 10000 });

    const settingsTreeItem = analyzerWs.locator('[data-vfs-tree-path=".vscode/settings.json"]');
    await expect(settingsTreeItem).toBeVisible({ timeout: 15000 });
    await settingsTreeItem.click();

    const bridgePanel = analyzerWs.getByTestId('md-vfs-bridge-panel');
    const mdRow177 = bridgePanel.locator('[data-md-bundle-line="177"]');
    await expect(mdRow177).toBeVisible({ timeout: 10000 });
    await expect(mdRow177).toHaveClass(/selected/);

    // Switch directly to OCR Line Inspector -> MUST already be synced to G177 (frame_00169_00192...)!
    await ocrTab.click();
    const ocrWs = page.getByTestId('ocr-line-inspector-workspace');
    await expect(ocrWs).toBeVisible();

    const row177 = ocrWs.locator('tr[data-gutter-row="177"]');
    await expect(row177).toBeVisible({ timeout: 10000 });
    await expect(row177).toHaveClass(/selected/);
    await expect(ocrWs.getByTestId('ocr-source-to-table-beam')).toBeVisible({ timeout: 5000 });

    // Switch back to Analyzer Sandbox -> click non-code marker row G175 (CODESCAN_FILE_START)
    await analyzerTab.click();
    await expect(settingsTreeItem).toHaveClass(/active/);
    const mdRow175 = bridgePanel.locator('[data-md-bundle-line="175"]');
    await expect(mdRow175).toBeVisible({ timeout: 5000 });
    await mdRow175.click();
    await expect(mdRow175).toHaveClass(/selected/);

    // Switch to OCR Line Inspector -> synced to Gutter 175!
    await ocrTab.click();
    const row175 = ocrWs.locator('tr[data-gutter-row="175"]');
    await expect(row175).toBeVisible({ timeout: 10000 });
    await expect(row175).toHaveClass(/selected/);

    // Now click Gutter 180 in OCR Line Inspector -> switch back to Analyzer Sandbox -> synced to G180!
    const row180 = ocrWs.locator('tr[data-gutter-row="180"]');
    await row180.click();
    await expect(row180).toHaveClass(/selected/);

    await analyzerTab.click();
    const mdRow180 = bridgePanel.locator('[data-md-bundle-line="180"]');
    await expect(mdRow180).toBeVisible({ timeout: 5000 });
    await expect(mdRow180).toHaveClass(/selected/);
    await page.screenshot({ path: 'test-results/screenshots/sync_03_settings_json_G180.png' });
  });

  test('4. Views Reproduced Markdown and associated Scanned Line inline in Analyzer Sandbox and OCR Inspector without switching views', async ({ page }) => {
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto('/');
    await page.waitForSelector('#root', { state: 'visible', timeout: 15000 });

    const ocrTab = page.getByRole('tab', { name: /2\. OCR Line Inspector/i });
    const analyzerTab = page.getByRole('tab', { name: /3\. Analyzer & Sandbox IDE/i });

    // --- Part A: Analyzer Sandbox VFS Editor + Inline Reproduced MD <-> Scanned Line Dock (matches user's TS1005 tourManifest screenshot!) ---
    await analyzerTab.click();
    const analyzerWs = page.getByTestId('analyzer-sandbox-workspace');
    await expect(analyzerWs).toBeVisible({ timeout: 10000 });

    // Wait for TS Compiler Diagnostics to load, then click the first diagnostic card (tourManifest.ts:2644 -> G5691)
    const firstDiag = analyzerWs.locator('.diagnostic-card-item').first();
    await expect(firstDiag).toBeVisible({ timeout: 15000 });
    await firstDiag.click();

    // Confirm we are in VFS Editor (still in Analyzer Sandbox — zero tab switching)
    await expect(analyzerWs.getByTestId('monaco-vfs-editor')).toBeVisible({ timeout: 10000 });

    // Open the inline "MD + Scanned" companion dock right inside Analyzer Sandbox
    const toggleInlineBtn = analyzerWs.getByTestId('toggle-inline-md-scan-btn');
    await expect(toggleInlineBtn).toBeVisible();
    await toggleInlineBtn.click();

    const inlineDock = analyzerWs.getByTestId('inline-md-scan-panel');
    await expect(inlineDock).toBeVisible({ timeout: 10000 });

    // Verify Reproduced Markdown lines AND Scanned Frame + Y-band AND Scanned Crop Strip are ALL visible side-by-side!
    const inlineMdRows = inlineDock.locator('[data-inline-md-line]');
    await expect(inlineMdRows.first()).toBeVisible({ timeout: 10000 });
    expect(await inlineMdRows.count()).toBeGreaterThan(5);

    const selectedInlineMdRow = inlineDock.locator('.inline-md-row.selected');
    await expect(selectedInlineMdRow).toBeVisible({ timeout: 10000 });
    const initialGutterAttr = await selectedInlineMdRow.getAttribute('data-inline-md-line');
    expect(Number(initialGutterAttr)).toBeGreaterThan(0);

    // Verify scanned frame image actually loads inside the inline dock
    await page.waitForFunction(
      () => {
        const img = document.querySelector(
          '[data-testid="inline-scanned-frame-canvas"] img'
        ) as HTMLImageElement | null;
        return Boolean(img && img.complete && img.naturalWidth > 0);
      },
      { timeout: 10000 }
    );
    await expect(inlineDock.getByTestId('inline-scanned-crop-strip')).toBeVisible();

    await page.screenshot({ path: 'test-results/screenshots/inline_01_analyzer_editor_md_and_scanned.png' });

    // Click the previous line right inside the inline Reproduced Markdown list (zero view switching!)
    const prevGutter = Number(initialGutterAttr) - 1;
    const prevInlineRow = inlineDock.locator(`[data-inline-md-line="${prevGutter}"]`);
    if (await prevInlineRow.isVisible()) {
      await prevInlineRow.click();
      await expect(prevInlineRow).toHaveClass(/selected/);
    }

    // Verify Full Frame mode toggle works inline too
    await inlineDock.getByTestId('inline-scan-mode-full').click();
    await page.waitForTimeout(250);
    await inlineDock.getByTestId('inline-scan-mode-context').click();

    // --- Part B: OCR Line Inspector Inline Reproduced MD Drawer (no view switching needed to inspect MD/VFS!) ---
    await ocrTab.click();
    const ocrWs = page.getByTestId('ocr-line-inspector-workspace');
    await expect(ocrWs).toBeVisible({ timeout: 10000 });

    const ocrInlineMdToggle = ocrWs.getByTestId('toggle-ocr-inline-md-btn');
    await expect(ocrInlineMdToggle).toBeVisible();
    await ocrInlineMdToggle.click();

    const ocrInlineDrawer = ocrWs.getByTestId('ocr-inline-reproduced-md-drawer');
    await expect(ocrInlineDrawer).toBeVisible({ timeout: 10000 });
    await expect(ocrInlineDrawer.locator('.inline-md-row.selected')).toBeVisible({ timeout: 10000 });

    await page.screenshot({ path: 'test-results/screenshots/inline_02_ocr_inspector_md_drawer.png' });

    // Verify both inline drawer open states are saved when switching back to Analyzer Sandbox!
    await analyzerTab.click();
    await expect(analyzerWs.getByTestId('inline-md-scan-panel')).toBeVisible({ timeout: 5000 });
  });
});
