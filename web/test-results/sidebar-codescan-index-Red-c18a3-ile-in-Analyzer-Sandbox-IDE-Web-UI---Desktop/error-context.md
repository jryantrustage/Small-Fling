# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: sidebar-codescan-index.spec.ts >> Redesigned Left Sidebar, Project _map Inspector, and Consolidated DAG 0 Summary >> Single-click expands file chip with color-coded validation chips & collapses others; double-click opens file in Analyzer & Sandbox IDE
- Location: e2e\sidebar-codescan-index.spec.ts:1102:3

# Error details

```
Error: expect(locator).toHaveAttribute(expected) failed

Locator:  getByTestId('project-bundle-card').first().getByTestId('bundle-part-card').first().getByTestId('part-codescan-files-list-1').getByTestId('codescan-file-chip').first().getByTestId('codescan-validation-details').locator('[data-attr-key="path"]')
Expected: "warning"
Received: "unverified"
Timeout:  5000ms

Call log:
  - Expect "toHaveAttribute" getByTestId('project-bundle-card').first().getByTestId('bundle-part-card').first().getByTestId('part-codescan-files-list-1').getByTestId('codescan-file-chip').first().getByTestId('codescan-validation-details').locator('[data-attr-key="path"]') with timeout 5000ms
  - waiting for getByTestId('project-bundle-card').first().getByTestId('bundle-part-card').first().getByTestId('part-codescan-files-list-1').getByTestId('codescan-file-chip').first().getByTestId('codescan-validation-details').locator('[data-attr-key="path"]')
    13 × locator resolved to <span data-attr-key="path" data-chip-state="unverified" data-testid="codescan-validation-chip" class="codescan-attr-tiny-chip attr-chip-unverified" title="File Path — UNVERIFIED↵Expected: DIXUI/.storybook/fonts.d.ts↵Determined: Not yet determined↵Note: Pending OCR scan / verification.">Path —</span>
       - unexpected value "unverified"

```

```yaml
- text: Path —
```

# Test source

```ts
  1326 |       });
  1327 |     });
  1328 | 
  1329 |     await page.route('**/api/projects', async route => {
  1330 |       await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([mockProject]) });
  1331 |     });
  1332 |     await page.route('**/api/projects/active', async route => {
  1333 |       await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(mockProject) });
  1334 |     });
  1335 |     await page.route('**/api/projects/bundle-maps', async route => {
  1336 |       await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ status: 'ok', bundle_maps: {} }) });
  1337 |     });
  1338 |     await page.route('**/api/telemetry', async route => {
  1339 |       await route.fulfill({
  1340 |         status: 200,
  1341 |         contentType: 'application/json',
  1342 |         body: JSON.stringify({
  1343 |           telemetry: {
  1344 |             codescan_index: initialIndex,
  1345 |             codescan_index_summary: mockProject.codescan_index_summary,
  1346 |             codescan_index_project_id: mockPartId,
  1347 |           },
  1348 |           token_stats: {},
  1349 |           alignment: {},
  1350 |           document_summary: { total_lines: 250, verified_lines: 250 },
  1351 |         }),
  1352 |       });
  1353 |     });
  1354 |     await page.route('**/api/dag/status', async route => {
  1355 |       await route.fulfill({
  1356 |         status: 200,
  1357 |         contentType: 'application/json',
  1358 |         body: JSON.stringify({ running: false, dag: { nodes: {}, groups: {} } }),
  1359 |       });
  1360 |     });
  1361 | 
  1362 |     await page.setViewportSize({ width: 1440, height: 900 });
  1363 |     await page.goto('/', { waitUntil: 'domcontentloaded' });
  1364 | 
  1365 |     const collapsedRail = page.getByTestId('projects-collapsed-rail');
  1366 |     if (await collapsedRail.isVisible().catch(() => false)) {
  1367 |       await collapsedRail.click();
  1368 |     }
  1369 | 
  1370 |     const bundleCard = page.getByTestId('project-bundle-card').first();
  1371 |     await expect(bundleCard).toBeVisible({ timeout: 10000 });
  1372 |     const partCard = bundleCard.getByTestId('bundle-part-card').first();
  1373 |     if (!(await partCard.isVisible().catch(() => false))) {
  1374 |       await bundleCard.getByTestId('bundle-toggle-parts-btn').click();
  1375 |     }
  1376 |     await expect(partCard).toBeVisible({ timeout: 10000 });
  1377 |     const partChevron = partCard.getByTestId('part-files-chevron');
  1378 |     if ((await partChevron.getAttribute('data-expanded')) !== 'true') {
  1379 |       await partChevron.click();
  1380 |     }
  1381 | 
  1382 |     const fileList = partCard.getByTestId('part-codescan-files-list-1');
  1383 |     const chips = fileList.getByTestId('codescan-file-chip');
  1384 |     await expect(chips).toHaveCount(3);
  1385 | 
  1386 |     const fontsChip = chips.nth(0);
  1387 |     const tsconfigChip = chips.nth(1);
  1388 |     const futureChip = chips.nth(2);
  1389 | 
  1390 |     // Measure original collapsed height of fonts.d.ts
  1391 |     const fontsHeightBefore = (await fontsChip.boundingBox())!.height;
  1392 |     await expect(fontsChip).toHaveAttribute('data-expanded', 'false');
  1393 |     await expect(fontsChip.getByTestId('codescan-validation-details')).toHaveCount(0);
  1394 | 
  1395 |     // 1. Single-click fonts.d.ts -> loads validation details & expands height slightly with color-coded chips
  1396 |     await fontsChip.click();
  1397 |     await expect.poll(() => codescanGetHits, { timeout: 5000 }).toBeGreaterThanOrEqual(1);
  1398 |     await expect(fontsChip).toHaveAttribute('data-expanded', 'true');
  1399 |     const fontsDetails = fontsChip.getByTestId('codescan-validation-details');
  1400 |     await expect(fontsDetails).toBeVisible();
  1401 | 
  1402 |     const fontsHeightExpanded = (await fontsChip.boundingBox())!.height;
  1403 |     expect(fontsHeightExpanded).toBeGreaterThan(fontsHeightBefore + 20);
  1404 |     expect(fontsHeightExpanded).toBeLessThan(fontsHeightBefore + 140);
  1405 | 
  1406 |     // Verify Green (pass), Red (fail), and Orange (other issue) tiny chips + mouseover tooltips
  1407 |     const linesAttr = fontsDetails.locator('[data-attr-key="lines"]');
  1408 |     await expect(linesAttr).toHaveAttribute('data-chip-state', 'fail');
  1409 |     await expect(linesAttr).toHaveText('Ln 6≠7');
  1410 |     await expect(linesAttr).toHaveAttribute('title', /Expected: 6 ln[\s\S]*Determined: 7 ln/);
  1411 | 
  1412 |     const sizeAttr = fontsDetails.locator('[data-attr-key="size"]');
  1413 |     await expect(sizeAttr).toHaveAttribute('data-chip-state', 'fail');
  1414 |     await expect(sizeAttr).toHaveText('Size 122B≠160B');
  1415 |     await expect(sizeAttr).toHaveAttribute('title', /Expected: 122 B[\s\S]*Determined: 160 B/);
  1416 | 
  1417 |     const startAttr = fontsDetails.locator('[data-attr-key="start_line"]');
  1418 |     await expect(startAttr).toHaveAttribute('data-chip-state', 'pass');
  1419 |     await expect(startAttr).toHaveText('Start 3/3');
  1420 | 
  1421 |     const charsAttr = fontsDetails.locator('[data-attr-key="chars"]');
  1422 |     await expect(charsAttr).toHaveAttribute('data-chip-state', 'warning');
  1423 |     await expect(charsAttr).toHaveAttribute('title', /OTHER ISSUE[\s\S]*Expected: 0[\s\S]*Determined: 160 chars/);
  1424 | 
  1425 |     const pathAttr = fontsDetails.locator('[data-attr-key="path"]');
> 1426 |     await expect(pathAttr).toHaveAttribute('data-chip-state', 'warning');
       |                            ^ Error: expect(locator).toHaveAttribute(expected) failed
  1427 |     await expect(pathAttr).toHaveAttribute('title', /DIXUI\/\.storybook\/fonts\.d\.ts[\s\S]*DIxUI\/\.storybook\/fonts\.d\.ts/);
  1428 | 
  1429 |     await page.screenshot({ path: 'test-results/part-file-chip-expanded-validation.png', fullPage: false });
  1430 | 
  1431 |     // 2. Single-click FutureButton.tsx (unverified) -> collapses fonts.d.ts back to original height & shows Grey chips
  1432 |     await futureChip.click();
  1433 |     await expect(fontsChip).toHaveAttribute('data-expanded', 'false');
  1434 |     await expect(fontsChip.getByTestId('codescan-validation-details')).toHaveCount(0);
  1435 |     const fontsHeightAfterCollapse = (await fontsChip.boundingBox())!.height;
  1436 |     expect(Math.abs(fontsHeightAfterCollapse - fontsHeightBefore)).toBeLessThanOrEqual(2);
  1437 | 
  1438 |     await expect(futureChip).toHaveAttribute('data-expanded', 'true');
  1439 |     const futureDetails = futureChip.getByTestId('codescan-validation-details');
  1440 |     await expect(futureDetails.locator('[data-attr-key="lines"]')).toHaveAttribute('data-chip-state', 'unverified');
  1441 |     await expect(futureDetails.locator('[data-attr-key="size"]')).toHaveAttribute('data-chip-state', 'unverified');
  1442 | 
  1443 |     // 3. Double-click tsconfig.json -> switches view to Analyzer & Sandbox IDE and selects tsconfig.json in VFS tree!
  1444 |     await tsconfigChip.dblclick();
  1445 |     await expect(tsconfigChip).toHaveAttribute('data-expanded', 'true');
  1446 |     await expect(futureChip).toHaveAttribute('data-expanded', 'false');
  1447 | 
  1448 |     const analyzerKeepalive = page.getByTestId('workspace-keepalive-analyzer-sandbox');
  1449 |     await expect(analyzerKeepalive).toBeVisible({ timeout: 10000 });
  1450 |     const analyzerWs = page.getByTestId('analyzer-sandbox-workspace');
  1451 |     await expect(analyzerWs).toBeVisible({ timeout: 10000 });
  1452 | 
  1453 |     const vfsTsconfigItem = analyzerWs.locator('[data-vfs-tree-path="DIXUI/.storybook/tsconfig.json"]');
  1454 |     await expect(vfsTsconfigItem).toBeVisible({ timeout: 10000 });
  1455 |     await expect(vfsTsconfigItem).toHaveClass(/active/);
  1456 | 
  1457 |     await page.screenshot({ path: 'test-results/part-file-chip-dblclick-analyzer-ide.png', fullPage: false });
  1458 |   });
  1459 | });
  1460 | 
```