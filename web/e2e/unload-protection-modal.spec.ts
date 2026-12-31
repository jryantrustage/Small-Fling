import { expect, test } from '@playwright/test';

async function mockStudioRoutes(page: import('@playwright/test').Page, opts: { activeCapture: boolean }) {
  const proj = {
    id: 'proj_commonui_pt2',
    name: 'CommonUI_develop_part2.md',
    bundle_id: 'bundle_commonui_develop',
    bundle_name: 'CommonUI_develop',
    part_number: 2,
    total_parts: 9,
    part_file_name: 'CommonUI_develop_part2.md',
    status: opts.activeCapture ? 'capturing' : 'idle',
    is_active: true,
    total_lines: 29052,
    target_total_lines: 29052,
    max_line: 11844,
    line_count: 11844,
    frame_count: 380,
    codescan_index: [],
  };

  await page.route('**/api/**', async (route) => {
    const url = route.request().url();
    if (url.includes('/api/projects/bundle-maps')) {
      await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ status: 'ok', bundle_maps: {} }) });
      return;
    }
    if (url.includes('/api/projects')) {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify([proj]),
      });
      return;
    }
    if (url.includes('/api/dag/status')) {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          status: 'ok',
          capture_loop_running: opts.activeCapture,
          is_any_dag_running: opts.activeCapture,
          running_group_codes: opts.activeCapture ? ['G3', 'G4'] : [],
          active_node: opts.activeCapture ? 'frame_acquire' : '',
          dag: {
            current_active_node: opts.activeCapture ? 'frame_acquire' : '',
            nodes: {
              frame_acquire: { label: 'G3.1 Image Capture', status: opts.activeCapture ? 'running' : 'idle' },
            },
            groups: {
              capture_entire_markdown: {
                label: 'G3 Capture',
                status: opts.activeCapture ? 'running' : 'idle',
                stage: opts.activeCapture ? 'Capturing Part 2/9' : '',
              },
            },
          },
        }),
      });
      return;
    }
    if (url.includes('/api/sessions')) {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ sessions: [{ session_id: 'default', name: 'Capture' }] }),
      });
      return;
    }
    if (url.includes('/api/document/lines')) {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ total_lines: 29052, min_line: 1, max_line: 11844, lines: [] }),
      });
      return;
    }
    if (url.includes('/api/status') || url.includes('/api/telemetry')) {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          status: 'ok',
          is_running: opts.activeCapture,
          capture_loop_running: opts.activeCapture,
          current_bottom_line: 11844,
          target_total_lines: 29052,
        }),
      });
      return;
    }
    await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ status: 'ok', frames: [], lines: [], vfs_files: [] }) });
  });
}

test.describe('Context-Aware Unload Protection Modal', () => {
  test.beforeEach(async ({ page }) => {
    await page.addInitScript(() => {
      window.localStorage.setItem('rehydrate_hide_arch_dashboard_on_launch', 'true');
    });
  });

  test('intercepts Ctrl+R during active capture, displays precise activity & impact, and reloads cleanly on confirm', async ({ page }) => {
    await mockStudioRoutes(page, { activeCapture: true });
    await page.goto('/');
    await expect(page.getByTestId('rehydrate-studio')).toBeVisible();
    await expect(page.getByRole('banner')).toContainText('CommonUI_develop');

    // Trigger reload shortcut via F5 -> opens rich unload modal
    await page.keyboard.press('F5');
    const modal = page.getByTestId('unload-protection-modal');
    await expect(modal).toBeVisible();
    await expect(modal).toHaveAttribute('data-trigger', 'keyboard_reload');
    await expect(modal).toContainText('CommonUI_develop_part2.md');
    await expect(modal).toContainText('Part 2/9');
    await expect(modal).toContainText('11,844');
    await expect(page.getByTestId('unload-activity-capture')).toBeVisible();
    await expect(page.getByTestId('unload-impact-safe')).toContainText('continue running uninterrupted on FastAPI');
    await expect(page.getByTestId('unload-impact-affected')).toContainText('WebSocket telemetry');

    // Staying closes the modal without reloading
    const stayBtn = page.getByRole('button', { name: 'Stay in Rehydrate' });
    await stayBtn.click();
    await expect(modal).toBeHidden();

    // Re-trigger via Ctrl+R and confirm reload -> reloads cleanly without blocking
    await page.keyboard.press('Control+r');
    await expect(modal).toBeVisible();

    let nativeBeforeUnloadFired = false;
    page.on('dialog', async (d) => {
      nativeBeforeUnloadFired = true;
      await d.accept();
    });

    const reloadBtn = page.getByRole('button', { name: 'Reload Workspace Now' });
    await Promise.all([
      page.waitForNavigation({ waitUntil: 'domcontentloaded' }),
      reloadBtn.click(),
    ]);
    expect(nativeBeforeUnloadFired).toBe(false);
    await expect(page.getByTestId('rehydrate-studio')).toBeVisible();
  });

  test('shows calm idle activity state on Ctrl+R and intercepts browser Back via popstate', async ({ page }) => {
    await mockStudioRoutes(page, { activeCapture: false });
    await page.goto('/');
    await expect(page.getByTestId('rehydrate-studio')).toBeVisible();

    await page.keyboard.press('Control+r');
    const modal = page.getByTestId('unload-protection-modal');
    await expect(modal).toBeVisible();
    await expect(page.getByTestId('unload-activity-idle')).toBeVisible();
    await expect(modal).toContainText('Workspace Idle — Safe to Reload');

    await page.getByRole('button', { name: 'Stay in Rehydrate' }).click();
    await expect(modal).toBeHidden();

    // Trigger popstate (browser Back) -> opens the modal with back_navigation trigger
    await page.evaluate(() => {
      window.dispatchEvent(new PopStateEvent('popstate'));
    });
    await expect(modal).toBeVisible();
    await expect(modal).toHaveAttribute('data-trigger', 'back_navigation');
    await expect(page.getByRole('button', { name: 'Leave Page Anyway' })).toBeVisible();
  });
});
