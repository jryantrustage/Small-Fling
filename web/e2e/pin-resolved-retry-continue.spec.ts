import { expect, test } from '@playwright/test';

test.describe('Stall Notice — PIN Resolved · Retry & Continue DAG', () => {
  test('shows PIN Resolved · Continue DAG, handles still_locked -> Force Continue -> resumed cleanly', async ({ page }) => {
    await page.addInitScript(() => {
      window.localStorage.setItem('rehydrate_hide_arch_dashboard_on_launch', 'true');
    });

    let retryCallCount = 0;
    const retryPayloads: Array<Record<string, unknown>> = [];
    let isResolved = false;

    const buildMonitorSnapshot = () => ({
      status: 'success',
      config: {
        enabled: true,
        secondary_alerts_enabled: true,
        secondary_status_updates_enabled: true,
        secondary_device_model: 'pixel_10',
        secondary_device_serial: '192.168.86.99:39039',
        primary_overlay_enabled: true,
        auto_start_primary_overlay: true,
        capture_delay_threshold_burst_s: 60,
        capture_delay_threshold_coupled_s: 120,
        dag_step_delay_threshold_s: 120,
        alert_cooldown_s: 120,
      },
      primary_device: { connected: true, serial: '192.168.86.98:36991', overlay_enabled: true, auto_start: true },
      secondary_device: { connected: true, serial: '192.168.86.99:39039', model: 'pixel_10', alerts_enabled: true },
      alert_active: !isResolved,
      evaluation: isResolved
        ? {
            is_running: true,
            status: 'RUNNING',
            project_id: 'proj_commonui_pt2',
            project_name: 'CommonUI_develop',
            part_number: 2,
            part_label: 'Part 2/9',
            part_file_name: 'CommonUI_develop_part2.md',
            active_file_name: 'CommonUI_develop_part2.md',
            line_label: 'Ln 11,845 / 29,052',
            active_node_label: 'G3.1 Image Capture',
            map_summary: 'CommonUI_develop Part 2/9 · 92 files',
            capture_idle_seconds: 0,
            process_idle_seconds: 0,
            capture_threshold_seconds: 60,
            dag_step_threshold_seconds: 120,
            stall_detected: false,
            pipeline_halted: false,
            is_halted: false,
            pin_lockout_active: false,
            stall_source: 'none',
            stall_reason: '',
            delay_seconds: 0,
          }
        : {
            is_running: false,
            status: 'HALTED',
            project_id: 'proj_commonui_pt2',
            project_name: 'CommonUI_develop',
            part_number: 2,
            part_label: 'Part 2/9',
            part_file_name: 'CommonUI_develop_part2.md',
            active_file_name: 'CommonUI_develop_part2.md',
            line_label: 'Ln 11,844 / 29,052',
            active_node_label: 'Recovery / Teams PIN',
            halted_node_label: 'Recovery / Teams PIN',
            map_summary: 'CommonUI_develop Part 2/9 · 92 files',
            capture_idle_seconds: 14,
            process_idle_seconds: 14,
            capture_threshold_seconds: 60,
            dag_step_threshold_seconds: 120,
            stall_detected: true,
            pipeline_halted: true,
            is_halted: true,
            pin_lockout_active: true,
            waiting_for_manual_pin_resolution: true,
            can_retry_continue_dag: true,
            stall_source: 'teams_incorrect_pin',
            halt_error: "Teams rejected PIN with 'Incorrect PIN' on single attempt",
            stall_reason:
              "SEVERE: Pipeline halted on Recovery / Teams PIN — Teams rejected PIN with 'Incorrect PIN' (CommonUI_develop Part 2/9 · CommonUI_develop_part2.md · Ln 11,844/29,052)",
            delay_seconds: 14,
          },
      recent_alerts: [
        {
          timestamp_iso: '2027-01-01T12:45:00',
          event_kind: 'pipeline_halted',
          title: '🚨 URGENT / HIGH PRIORITY: Teams Incorrect PIN — Process Stopped',
          message: "Teams rejected PIN with 'Incorrect PIN' — automated input STOPPED immediately.",
          project_id: 'proj_commonui_pt2',
          project_name: 'CommonUI_develop',
          part_number: 2,
          part_label: 'Part 2/9',
          part_file_name: 'CommonUI_develop_part2.md',
          delivered: true,
          is_test: false,
        },
      ],
    });

    await page.route('**/api/sessions', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          sessions: [{ id: 'default', name: 'Primary', is_default: true, status: 'HALTED' }],
          active_session_id: 'default',
        }),
      });
    });

    await page.route('**/api/projects', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ projects: [], bundles: [] }),
      });
    });

    await page.route('**/api/dag/status**', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          dag: { nodes: {}, groups: {} },
          orchestration: { status: isResolved ? 'RUNNING' : 'HALTED' },
          telemetry: {},
        }),
      });
    });

    await page.route('**/api/monitor/status**', async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(buildMonitorSnapshot()),
      });
    });

    await page.route('**/api/monitor/retry-continue-dag', async (route) => {
      retryCallCount += 1;
      const body = route.request().postDataJSON() as Record<string, unknown>;
      retryPayloads.push(body);
      if (retryCallCount === 1) {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            status: 'still_locked',
            recovered: false,
            pin_still_required: true,
            message: "Teams PIN / 'Incorrect PIN' screen is still visible on Pixel 8 Desktop.",
            monitor: buildMonitorSnapshot(),
          }),
        });
      } else {
        isResolved = true;
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            status: 'resumed',
            recovered: true,
            pin_still_required: false,
            pin_lockout_cleared: true,
            worker_spawned: true,
            resume_target_line: 11845,
            message: 'Teams PIN resolved — DAG flow automatically continued at Ln 11,845',
            monitor: buildMonitorSnapshot(),
          }),
        });
      }
    });

    await page.goto('/');

    // Open the Stall / Pipeline Halted monitor popover in the navbar
    const pillBtn = page.getByTestId('device-monitor-pill-btn');
    await expect(pillBtn).toBeVisible({ timeout: 10000 });
    await pillBtn.click();

    const popover = page.getByTestId('device-monitor-popover');
    await expect(popover).toBeVisible();

    // Auto-continue passive read-only hint + PIN Resolved · Continue DAG CTA are visible
    await expect(page.getByTestId('pin-auto-continue-hint')).toBeVisible();
    const retryBtn = page.getByTestId('stall-retry-continue-dag-btn');
    await expect(retryBtn).toContainText('PIN Resolved · Continue DAG');

    // Recent Pixel 10 alert card also exposes a retry-continue CTA
    await expect(page.getByTestId('recent-alert-retry-continue-btn-0')).toContainText('PIN Resolved · Continue DAG');

    // Click 1 -> backend reports screen still locked -> shows warning + reveals Force Continue
    await retryBtn.click();
    await expect(page.getByTestId('device-monitor-feedback')).toContainText('still visible on Pixel 8');
    expect(retryPayloads[0]?.verify_screen_first).toBe(true);
    expect(retryPayloads[0]?.reset_pin_lockout).toBe(true);

    const forceBtn = page.getByTestId('stall-force-continue-dag-btn');
    await expect(forceBtn).toBeVisible();

    // Click 2 -> Force Continue (verify_screen_first=false) -> resumes DAG & clears HALTED notice!
    await forceBtn.click();
    await expect(page.getByTestId('device-monitor-feedback')).toContainText('DAG flow automatically continued at Ln 11,845');
    expect(retryPayloads[1]?.verify_screen_first).toBe(false);
    await expect(page.getByTestId('stall-retry-continue-actions')).toHaveCount(0);
  });
});
