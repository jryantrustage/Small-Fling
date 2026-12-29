import { test, expect } from '@playwright/test';
import path from 'path';

const SCRATCH_DIR = 'C:\\Users\\aspfo\\.gemini\\antigravity\\brain\\e47cd460-1f11-41e2-bdb1-01fd35dee2e3\\scratch';

test.describe('Connection Menu (Stall Monitor & Phone HUD) — Device Details & .env Storage', () => {
  test('designates 192.168.86.99:41863, stores in .env, and connects cleanly from the connection menu', async ({ page }) => {
    const pageErrors: string[] = [];
    page.on('pageerror', (err) => pageErrors.push(err.message));

    let connectedSecondary = false;
    let storedSecondary = {
      name: 'Pixel 10 Pro XL',
      model: 'pixel_10',
      host: '',
      port: '',
      serial: '',
      address: '',
    };
    let lastConnectBody: any = null;

    const buildMonitorSnap = () => ({
      status: 'success',
      config: {
        enabled: true,
        secondary_alerts_enabled: true,
        secondary_status_updates_enabled: true,
        secondary_device_name: storedSecondary.name,
        secondary_device_model: storedSecondary.model,
        secondary_device_host: storedSecondary.host,
        secondary_device_port: storedSecondary.port,
        secondary_device_serial: storedSecondary.serial,
        primary_device_name: 'Pixel 8 Pro',
        primary_device_model: 'pixel_8',
        primary_device_host: '192.168.86.98',
        primary_device_port: '33037',
        primary_device_serial: '192.168.86.98:33037',
        primary_overlay_enabled: true,
        auto_start_primary_overlay: true,
        capture_delay_threshold_burst_s: 60,
        capture_delay_threshold_coupled_s: 120,
        dag_step_delay_threshold_s: 120,
        alert_cooldown_s: 180,
      },
      env_devices: {
        primary: {
          name: 'Pixel 8 Pro',
          model: 'pixel_8',
          host: '192.168.86.98',
          port: '33037',
          serial: '192.168.86.98:33037',
          address: '192.168.86.98:33037',
        },
        secondary: storedSecondary,
      },
      available_devices: [
        { serial: '192.168.86.98:33037', model: 'Pixel_8', displayName: 'Pixel 8', status: 'device' },
        { serial: '192.168.86.99:41863', model: 'Pixel_10', displayName: 'Pixel 10', status: 'device' },
      ],
      primary_device: {
        connected: true,
        serial: '192.168.86.98:33037',
        name: 'Pixel 8 Pro',
        model: 'Pixel 8',
        host: '192.168.86.98',
        port: '33037',
        configured_address: '192.168.86.98:33037',
        overlay_enabled: true,
        auto_start: true,
      },
      secondary_device: {
        connected: connectedSecondary,
        serial: connectedSecondary ? storedSecondary.serial : null,
        name: storedSecondary.name,
        model: connectedSecondary ? 'Pixel 10 Pro XL' : storedSecondary.model,
        host: storedSecondary.host,
        port: storedSecondary.port,
        configured_address: storedSecondary.address,
        alerts_enabled: true,
        status_updates_enabled: true,
      },
      alert_active: false,
      evaluation: {
        is_running: false,
        status: 'IDLE',
        project_name: 'DIXUI_impact',
        part_label: 'Part 1/8',
        active_file_name: 'types.ts',
        line_label: 'Ln 120/9,959',
        active_node_label: 'G3.1 Image Capture',
        map_summary: '435 files',
        capture_idle_seconds: 0,
        process_idle_seconds: 0,
        capture_threshold_seconds: 60,
        dag_step_threshold_seconds: 120,
        stall_detected: false,
        stall_source: 'none',
        stall_reason: '',
        delay_seconds: 0,
      },
      recent_alerts: [],
    });

    await page.routeWebSocket('**/ws*', (ws) => {
      ws.onMessage(() => {});
    });

    await page.route('**/api/**', async (route) => {
      const url = new URL(route.request().url());
      const p = url.pathname;

      if (p.endsWith('/api/monitor/status')) {
        return route.fulfill({ json: buildMonitorSnap() });
      }
      if (p.endsWith('/api/monitor/device/connect')) {
        const body = route.request().postDataJSON();
        lastConnectBody = body;
        const addr = body.host && body.port ? `${body.host}:${body.port}` : body.serial || '';
        storedSecondary = {
          name: body.name || 'Pixel 10 Pro XL',
          model: body.model || 'pixel_10',
          host: body.host || '',
          port: body.port || '',
          serial: addr,
          address: addr,
        };
        connectedSecondary = true;
        return route.fulfill({
          json: {
            status: 'ok',
            connected: true,
            role: body.role || 'secondary',
            address: addr,
            serial: addr,
            detected_model: 'Pixel 10 Pro XL',
            saved_to_env: Boolean(body.save_to_env),
            env_keys: ['SECONDARY_DEVICE_NAME', 'SECONDARY_DEVICE_MODEL', 'SECONDARY_DEVICE_HOST', 'SECONDARY_DEVICE_PORT', 'SECONDARY_DEVICE_SERIAL'],
            monitor: buildMonitorSnap(),
          },
        });
      }
      if (p.endsWith('/api/health')) {
        return route.fulfill({ json: { status: 'ok', db_ready: true } });
      }
      if (p.endsWith('/api/sessions')) {
        return route.fulfill({
          json: { status: 'ok', active_session_id: 'default', sessions: [{ session_id: 'default', name: 'Capture', role: 'capturing', is_active: true, projects: [] }] },
        });
      }
      if (p.endsWith('/api/projects')) {
        return route.fulfill({ json: [] });
      }
      if (p.endsWith('/api/frames')) {
        return route.fulfill({ json: [] });
      }
      if (p.endsWith('/api/document')) {
        return route.fulfill({ json: { total_lines: 0, issue_count: 0, min_line: 0, max_line: 0, lines: [] } });
      }
      if (p.endsWith('/api/dag/status')) {
        return route.fulfill({ json: { status: 'ok', capture_loop_running: false, running_groups: [], dag: { nodes: {}, groups: {} } } });
      }
      if (p.endsWith('/api/dag/multipart/status')) {
        return route.fulfill({ json: { status: 'ok', multipart_state: { auto_chain_enabled: true, is_multipart: false, predetermined_parts: [] } } });
      }
      if (p.includes('/api/device/info') || p.endsWith('/api/devices')) {
        return route.fulfill({ json: { connected: true, devices: [], active_serial: '192.168.86.98:33037' } });
      }
      return route.fulfill({ json: { status: 'ok' } });
    });

    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto('/');
    await page.waitForSelector('#root', { state: 'visible', timeout: 15000 });

    // Open the P10 · HUD connection menu
    await page.getByTestId('device-monitor-pill-btn').click();
    const popover = page.getByTestId('device-monitor-popover');
    await expect(popover).toBeVisible();
    await expect(popover.getByTestId('secondary-connection-status')).toHaveText('Offline');
    await expect(popover.getByTestId('primary-connection-status')).toHaveText('Ready');

    // Open Secondary Device details / .env configuration form
    await popover.getByTestId('secondary-device-config-toggle').click();
    const configPanel = popover.getByTestId('secondary-device-config-panel');
    await expect(configPanel).toBeVisible();

    // Type full "192.168.86.99:41863" into IP/Host -> verifies smart auto-split into Host + Port + Serial!
    await configPanel.getByTestId('secondary-device-host-input').fill('192.168.86.99:41863');
    await expect(configPanel.getByTestId('secondary-device-host-input')).toHaveValue('192.168.86.99');
    await expect(configPanel.getByTestId('secondary-device-port-input')).toHaveValue('41863');
    await expect(configPanel.getByTestId('secondary-device-serial-input')).toHaveValue('192.168.86.99:41863');
    await expect(configPanel.getByTestId('secondary-save-env-checkbox')).toBeChecked();

    // Click "Connect & Save .env"
    await configPanel.getByTestId('secondary-connect-btn').click();

    await expect(popover.getByTestId('secondary-connection-status')).toHaveText('Connected');
    await expect(popover.getByTestId('secondary-device-address-summary')).toContainText('192.168.86.99:41863');
    await expect(popover.getByTestId('device-monitor-feedback')).toContainText('Connected to 192.168.86.99:41863');
    await expect(popover.getByTestId('device-monitor-feedback')).toContainText('Stored in .env');

    expect(lastConnectBody).toMatchObject({
      role: 'secondary',
      host: '192.168.86.99',
      port: '41863',
      serial: '192.168.86.99:41863',
      save_to_env: true,
      connect_now: true,
    });

    await page.screenshot({ path: path.join(SCRATCH_DIR, 'connection_menu_device_env_1440.png') });
    expect(pageErrors).toEqual([]);
  });
});
