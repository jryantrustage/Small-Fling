import { expect, test } from '@playwright/test';

test.describe('Autonomous Halt Remediation DAG Flow (R.1 -> R.2 -> R.3 -> G3.1)', () => {
  test('renders all 3 Group R recovery nodes with live halt classification, circuit breaker, and resume state', async ({ page }) => {
    await page.addInitScript(() => {
      window.localStorage.setItem('rehydrate_hide_arch_dashboard_on_launch', 'true');
    });

    const projectCommonPt2 = {
      id: 'proj_commonui_pt2',
      name: 'CommonUI_develop_part2.md',
      bundle_id: 'bundle_commonui_develop',
      bundle_name: 'CommonUI_develop',
      part_number: 2,
      total_parts: 9,
      part_file_name: 'CommonUI_develop_part2.md',
      is_active: true,
      status: 'active',
      total_lines: 29052,
      target_total_lines: 29052,
      frame_count: 566,
      codescan_index: [],
    };

    const dagPayload = {
      status: 'success',
      dag: {
        current_active_node: null,
        groups: {
          troubleshooting: {
            id: 'troubleshooting',
            status: 'completed',
            nodes: ['halt_diagnostics', 'troubleshoot_recovery', 'auto_resume_handoff'],
            progress: { percent: 100, stage: 'R.3 Auto-Recovered spurious_loop_drop -> Resuming G3.1 at Ln 11,845', status: 'completed' },
          },
        },
        nodes: {
          halt_diagnostics: {
            id: 'halt_diagnostics',
            status: 'completed',
            classification: 'spurious_loop_drop',
            remediation_playbook: 'spurious_loop_drop',
            exact_root_cause: 'Capture worker exited unexpectedly at Ln 11,844/29,052',
            circuit_breaker: { allowed: true, tripped: false, zero_progress_attempts: 1, max_per_frontier: 3 },
            telemetry_insight: 'R.1 Classified spurious_loop_drop (1/3 @ Ln 11,844)',
          },
          troubleshoot_recovery: {
            id: 'troubleshoot_recovery',
            status: 'completed',
            recovered: true,
            lockout_protected: false,
            teams_pin_guard: { locked: false, attempts_this_incident: 0, max_auto_attempts: 1 },
            steps: [
              { id: 'check_tracking_signal', step: 1, label: 'Line & Content Tracking Check', status: 'passed', detail: 'OK' },
              { id: 'inspect_phone_and_desktop_auth', step: 2, label: 'Phone & Desktop Corporate Portal Audit', status: 'passed', detail: 'OK' },
              { id: 'teams_pin_single_attempt_guarded', step: 3, label: 'Guarded Teams PIN (2992) & Lockout Breaker', status: 'passed', detail: 'OK' },
              { id: 'restore_editor_surface', step: 4, label: 'Restore Editor Window', status: 'healed', detail: 'Re-opened target part .md' },
              { id: 'reacquire_line_or_content_tracking', step: 5, label: 'Re-Verify Tracking & Align Frontier', status: 'passed', detail: 'Ln 11845' },
            ],
          },
          auto_resume_handoff: {
            id: 'auto_resume_handoff',
            status: 'completed',
            ready_to_resume: true,
            worker_spawned: true,
            resume_target_line: 11845,
            telemetry_insight: 'R.3 Auto-Recovered spurious_loop_drop -> Resuming G3.1 at Ln 11,845',
          },
        },
        edges: [
          { id: 'frame_acquire->halt_diagnostics', from: 'frame_acquire', to: 'halt_diagnostics', enabled: true },
          { id: 'halt_diagnostics->troubleshoot_recovery', from: 'halt_diagnostics', to: 'troubleshoot_recovery', enabled: true },
          { id: 'troubleshoot_recovery->auto_resume_handoff', from: 'troubleshoot_recovery', to: 'auto_resume_handoff', enabled: true },
          { id: 'auto_resume_handoff->frame_acquire', from: 'auto_resume_handoff', to: 'frame_acquire', enabled: true },
        ],
      },
    };

    await page.route('**/api/**', async (route) => {
      const url = route.request().url();
      if (url.includes('/api/dag/status')) {
        await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(dagPayload) });
        return;
      }
      if (url.includes('/api/projects') && !url.includes('/bundle') && !url.includes('/frames') && !url.includes('/document')) {
        await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([projectCommonPt2]) });
        return;
      }
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ status: 'ok', bundle_maps: {}, sessions: [], frames: [], lines: [], vfs_files: [] }),
      });
    });

    await page.goto('/');
    await expect(page.getByTestId('rehydrate-studio')).toBeVisible({ timeout: 10000 });

    // Verify all 3 closed-loop Recovery Detour nodes render in the Comprehensive DAG Flow canvas
    const r1Node = page.getByTestId('dag-ribbon-node-halt_diagnostics');
    const r2Node = page.getByTestId('dag-ribbon-node-troubleshoot_recovery');
    const r3Node = page.getByTestId('dag-ribbon-node-auto_resume_handoff');

    await expect(r1Node).toBeVisible({ timeout: 10000 });
    await expect(r2Node).toBeVisible({ timeout: 10000 });
    await expect(r3Node).toBeVisible({ timeout: 10000 });

    await expect(r1Node).toContainText('Halt Classifier');
    await expect(r1Node).toContainText('spurious_loop_drop (1/3)');
    await expect(r2Node).toContainText('Auth & Surface');
    await expect(r2Node).toContainText('PIN 2992 GUARD: ARMED');
    await expect(r3Node).toContainText('Realign & Resume');
    await expect(r3Node).toContainText('11,845');

    // Regression check: dispatching `rehydrate:dag-state-reset` must NEVER trigger
    // React's "Cannot update a component (`AppContent`) while rendering a different component (`FlowDag`)" error!
    const reactRenderErrors: string[] = [];
    page.on('console', (msg) => {
      if (msg.type() === 'error' && msg.text().includes('Cannot update a component')) {
        reactRenderErrors.push(msg.text());
      }
    });
    await page.evaluate(() => {
      window.dispatchEvent(
        new CustomEvent('rehydrate:dag-state-reset', {
          detail: { dag: { groups: {}, nodes: {}, edges: [] }, running_groups: [], is_any_dag_running: false },
        })
      );
      window.dispatchEvent(
        new CustomEvent('rehydrate:map-frame-captured', {
          detail: {
            bundle_id: 'bundle_commonui_develop',
            bundle_name: 'CommonUI_develop',
            map_file_name: 'CommonUI_develop_map.md',
            frame: { frame_id: 'p0_test_pg1', page_index: 1, top_line: 1, bottom_line: 20 },
          },
        })
      );
    });
    await page.waitForTimeout(400);
    expect(reactRenderErrors).toEqual([]);
  });
});
