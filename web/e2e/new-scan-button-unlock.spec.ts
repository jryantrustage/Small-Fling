import { test, expect } from '@playwright/test';

test.describe('New Scan & Map Buttons Unlock After Completion (DAG Pane Closed)', () => {
  test('unlocks + New and Map buttons via WebSocket dag_updated and /api/dag/status reconciliation even when DAG pane is closed', async ({ page }) => {
    const pageErrors: string[] = [];
    page.on('pageerror', (err) => {
      pageErrors.push(err.message);
      console.error('PAGEERROR:', err.message);
    });

    let p0ActiveOnServer = true;
    let autoCreateCalled = 0;
    let wsServer: any = null;

    await page.routeWebSocket('**/ws*', (ws) => {
      wsServer = ws;
      ws.onMessage(() => {});
    });

    await page.route('**/api/**', async (route) => {
      const url = new URL(route.request().url());
      const p = url.pathname;

      if (p.endsWith('/api/health')) {
        return route.fulfill({ json: { status: 'ok', db_ready: true } });
      }
      if (p.endsWith('/api/sessions')) {
        return route.fulfill({
          json: {
            status: 'ok',
            active_session_id: 'default',
            sessions: [{ session_id: 'default', name: 'Capture', role: 'capturing', is_active: true, projects: [] }],
          },
        });
      }
      if (p.endsWith('/api/projects')) {
        return route.fulfill({
          json: [
            {
              id: 'proj_dixui_p8',
              name: 'DIXUI_impact_part8.md',
              part_file_name: 'DIXUI_impact_part8.md',
              bundle_id: 'bundle_dixui',
              bundle_name: 'DIXUI_impact',
              part_number: 8,
              total_parts: 8,
              is_active: true,
              status: 'completed',
              line_count: 16289,
              total_lines: 16289,
              frame_count: 831,
            },
          ],
        });
      }
      if (p.endsWith('/api/projects/auto-create-and-run')) {
        autoCreateCalled += 1;
        return route.fulfill({
          json: { status: 'started', message: 'Starting fresh scan...' },
        });
      }
      if (p.endsWith('/api/dag/status')) {
        return route.fulfill({
          json: {
            status: 'success',
            capture_loop_running: false,
            p0_running: p0ActiveOnServer,
            auto_pipeline_running: false,
            is_any_dag_running: p0ActiveOnServer,
            running_groups: p0ActiveOnServer ? ['bundle_map_acquisition'] : [],
            running_group_codes: p0ActiveOnServer ? ['G1'] : [],
            dag: {
              groups: {},
              nodes: {},
            },
            loop_diagnosis: {
              loop_running: false,
              status: 'COMPLETED',
              is_complete: true,
              frontier_line: 16289,
              target_total_lines: 16289,
              verified_lines_count: 16289,
              captured_frames_count: 831,
              completion_percent: 100,
            },
          },
        });
      }
      if (p.endsWith('/api/dag/multipart/status')) {
        return route.fulfill({
          json: {
            status: 'ok',
            multipart_state: { auto_chain_enabled: true, is_multipart: true, current_part: 8, total_parts: 8, predetermined_parts: [] },
          },
        });
      }
      if (p.endsWith('/api/frames')) {
        return route.fulfill({ json: [] });
      }
      if (p.endsWith('/api/document')) {
        return route.fulfill({ json: { total_lines: 16289, issue_count: 0, min_line: 1, max_line: 16289, lines: [] } });
      }
      if (p.includes('/api/device/info') || p.endsWith('/api/devices')) {
        return route.fulfill({ json: { connected: true, devices: [], active_serial: '192.168.86.98:33037' } });
      }
      return route.fulfill({ json: { status: 'ok' } });
    });

    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto('/');
    await page.waitForSelector('#root', { state: 'visible', timeout: 15000 });

    const newBtn = page.getByTestId('sidebar-new-project-btn');
    const mapBtn = page.getByTestId('scan-folder-bundle-btn');
    await expect(newBtn).toBeVisible({ timeout: 10000 });
    await expect(mapBtn).toBeVisible();

    // Initially G1 (p0_running) is active -> Map button shows "..." while + New remains enabled!
    await expect(mapBtn).toBeDisabled();
    await expect(mapBtn).toContainText('...');
    await expect(newBtn).toBeEnabled();

    // Close the DAG Flow pane (exact scenario from user screenshot!)
    const dagToggle = page.getByTestId('pane-toggle-dag');
    if (await dagToggle.isVisible()) {
      await dagToggle.click();
    }
    await expect(page.getByTestId('workbench-tile-dag')).toHaveCount(0);

    // Backend finishes G1 and broadcasts `dag_updated` over WebSocket while DAG pane is closed
    p0ActiveOnServer = false;
    if (wsServer) {
      wsServer.send(
        JSON.stringify({
          type: 'dag_updated',
          p0_running: false,
          capture_loop_running: false,
          auto_pipeline_running: false,
          is_any_dag_running: false,
          running_groups: [],
          running_group_codes: [],
          dag: {
            groups: {},
            nodes: {},
          },
        })
      );
    }

    // Both Map and + New MUST immediately unlock without needing the DAG pane open!
    await expect(mapBtn).toBeEnabled({ timeout: 6000 });
    await expect(mapBtn).toContainText('Map');
    await expect(newBtn).toBeEnabled();

    // Clicking + New cleanly launches a new scan
    await newBtn.click();
    await expect.poll(() => autoCreateCalled).toBe(1);
    expect(pageErrors).toEqual([]);
  });
});
