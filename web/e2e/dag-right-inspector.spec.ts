import { test, expect } from '@playwright/test';
import path from 'path';

const SCRATCH_DIR = 'C:\\Users\\aspfo\\.gemini\\antigravity\\brain\\e47cd460-1f11-41e2-bdb1-01fd35dee2e3\\scratch';

test.describe('Full-Height Right Sidebar DAG Node & Connector Inspector (Map-Style Tabless Surface)', () => {
  test('opens DAG node and connector selection in full-vertical right sidebar with all 3 surface columns and zero tabs', async ({ page }) => {
    const savedConfigs: Array<{ nodeId: string; body: any }> = [];
    const toggledConnectors: Array<{ from_node: string; to_node: string; enabled: boolean }> = [];
    const edgeEnabledState: Record<string, boolean> = {
      'verification_trigger->batch_frames_ocr': true,
      'frame_acquire->part_gutter_align': true,
    };

    const tinyPng = Buffer.from(
      'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==',
      'base64'
    );

    await page.routeWebSocket('**/ws*', (ws) => {
      ws.onMessage(() => {});
    });

    await page.route('**/api/**', async (route) => {
      const req = route.request();
      const u = new URL(req.url());
      const p = u.pathname;
      const json = (data: any, status = 200) =>
        route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(data) });

      if (p === '/api/health') return json({ status: 'ok' });
      if (p === '/api/projects') {
        return json([
          {
            id: 'proj_dixui_p1',
            name: 'DIXUI_impact_part1',
            bundle_id: 'bundle_dixui_impact',
            bundle_name: 'DIXUI_impact',
            part_number: 1,
            total_parts: 8,
            part_file_name: 'DIXUI_impact_part1.md',
            status: 'capturing',
            is_active: true,
            frame_count: 12,
            line_count: 240,
            total_lines: 240,
            target_total_lines: 1200,
            files_in_part: 4,
            codescan_index: [],
          },
        ]);
      }
      if (p === '/api/projects/bundle-maps') {
        return json({
          bundle_maps: {
            bundle_dixui_impact: {
              bundle_id: 'bundle_dixui_impact',
              bundle_name: 'DIXUI_impact',
              map_file_name: 'DIXUI_impact_map.md',
              total_project_files: 42,
              total_lines: 5466,
              total_parts: 8,
              map_frames_captured: 236,
            },
          },
        });
      }
      if (p === '/api/frames') return json([]);
      if (p === '/api/document' || p === '/api/document/lines') {
        return json({ total_lines: 240, issue_count: 0, min_line: 1, max_line: 240, lines: [] });
      }
      if (p === '/api/telemetry') {
        return json({
          capture_loop_running: true,
          telemetry: { phase: 'CAPTURE_LOOP', current_top_line: 200, current_bottom_line: 240, current_page: 12, target_total_lines: 1200 },
        });
      }
      if (p === '/api/dag/status') {
        return json({
          capture_loop_running: true,
          is_any_dag_running: true,
          running_groups: ['part_capture_alignment'],
          running_group_codes: ['G3'],
          current_page: 12,
          current_bottom_line: 240,
          target_total_lines: 1200,
          trigger_decision: { allowed: true, prevented: false, reasons: [] },
          dag: {
            semaphore_group2_to_3: true,
            semaphore_group3_to_4: true,
            groups: {
              part_capture_alignment: { status: 'running', config: { execution_mode: 'decoupled_burst' } },
              bundle_map_acquisition: { status: 'completed' },
            },
            nodes: {
              part_metadata_scan: {
                status: 'completed',
                duration_ms: 420,
                verified_parts_count: 8,
                total_parts: 8,
                map_frames_captured: 236,
                parts_metadata: [
                  { part_number: 1, total_parts: 8, files_in_part: 12, declared_lines: 1200, part_size_label: '336 KB', header_verified: true },
                  { part_number: 2, total_parts: 8, files_in_part: 18, declared_lines: 2400, part_size_label: '909 KB', header_verified: true },
                ],
              },
              part_wrap_align: {
                status: 'completed',
                duration_ms: 38,
                timings: { duration_ms: 38, precheck_ms: 4, action_ms: 30, healing_ms: 4 },
                attached_actions: ['keyboard_detected_close', 'view_mode_to_edit_mode'],
                config: { wrap_visual_row_stride: 20, enable_anchor_rollback: true },
              },
            },
            edges: Object.entries(edgeEnabledState).map(([k, enabled]) => {
              const [from, to] = k.split('->');
              return { from, to, enabled };
            }),
          },
        });
      }
      if (p === '/api/dag/nodes/part_wrap_align/config' && req.method() === 'GET') {
        return json({
          config: { wrap_visual_row_stride: 20, enable_anchor_rollback: true },
          attached_actions: ['keyboard_detected_close', 'view_mode_to_edit_mode'],
          logic_steps: [
            { step_id: 'ls_1', node_id: 'part_wrap_align', step_order: 1, step_key: 'wrap_detection', title: 'Non-Gutter Word-Wrap Detection', description: 'Detects wrapped continuation rows without gutter numbers.' },
            { step_id: 'ls_2', node_id: 'part_wrap_align', step_order: 2, step_key: 'anchor_tracking', title: 'Text Anchor & Visual-Row Stride Calculation', description: 'Advances wrapped content using calibrated visual-row stride.' },
          ],
          config_descriptors: [
            { descriptor_id: 'd1', scope_type: 'node', scope_id: 'part_wrap_align', logic_step_key: 'wrap_detection', field_key: 'enable_anchor_rollback', label: 'Enable Anchor Rollback', data_type: 'boolean', ui_widget: 'toggle', default_value: true, value: true, description: 'Backtrack when wrapped lines skip an anchor line.' },
            { descriptor_id: 'd2', scope_type: 'node', scope_id: 'part_wrap_align', logic_step_key: 'anchor_tracking', field_key: 'wrap_visual_row_stride', label: 'Visual Row Stride', data_type: 'integer', ui_widget: 'number', default_value: 20, value: 20, min_value: 8, max_value: 40, step_value: 1, unit: 'rows', description: 'Number of visual rows advanced per wrapped page burst.' },
          ],
        });
      }
      if (p.match(/^\/api\/dag\/nodes\/[^/]+\/config$/) && req.method() === 'GET') {
        return json({ config: {}, attached_actions: ['keyboard_detected_close'], logic_steps: [], config_descriptors: [] });
      }
      if (p.match(/^\/api\/dag\/nodes\/[^/]+\/config$/) && req.method() === 'POST') {
        const nid = p.split('/')[4];
        savedConfigs.push({ nodeId: nid, body: req.postDataJSON() });
        return json({ status: 'ok', config: req.postDataJSON()?.config || {} });
      }
      if (p === '/api/dag/connectors/toggle' && req.method() === 'POST') {
        const body = req.postDataJSON();
        edgeEnabledState[`${body.from_node}->${body.to_node}`] = Boolean(body.enabled);
        toggledConnectors.push(body);
        return json({ status: 'ok', enabled: Boolean(body.enabled) });
      }
      if (p === '/api/dag/observations/actions') {
        return json({
          actions: [
            { action_id: 'keyboard_detected_close', label: 'Virtual Keyboard Guard', description: 'Dismiss soft keyboard', hook_phase: 'pre', is_compounding: false, priority: 10 },
            { action_id: 'view_mode_to_edit_mode', label: 'Edit Mode Enforcer', description: 'Ensure single-pane edit mode', hook_phase: 'pre', is_compounding: false, priority: 20 },
            { action_id: 'light_mode_to_dark_mode', label: 'Dark Theme Enforcer', description: 'Switch light theme to dark mode', hook_phase: 'pre', is_compounding: false, priority: 25 },
          ],
        });
      }
      if (p === '/api/sessions') {
        return json({
          current_session_id: 'default',
          sessions: [
            { session_id: 'default', name: 'Capture', is_default: true, stage_role: 'capturing', capturing_project_id: 'proj_dixui_p1', active_project_id: 'proj_dixui_p1', is_any_dag_running: true, capture_loop_running: true, running_group_codes: ['G3'], device_model: 'pixel_8', ws_connections: 1, projects_summary: [] },
          ],
        });
      }
      if (p.startsWith('/api/analyzer/workspace/')) {
        return json({ vfs_files: [], diagnostics: [], compilation_summary: { total_files: 0, compilable_files: 0, syntax_errors_count: 0 }, ocr_and_correction_scores: null });
      }
      if (p.endsWith('/thumbnail') || p.endsWith('/image') || p.includes('/stream')) {
        return route.fulfill({ status: 200, contentType: 'image/png', body: tinyPng });
      }
      if (p === '/api/device/info') return json({ connected: true, active_model: 'pixel_8', active_serial: '192.168.86.85:35681', pixel_8_available: true, devices: [] });
      if (p === '/api/device/alignment') return json({ is_aligned: true, status: 'aligned', file_name: 'DIXUI_impact_part1.md', first_line_number: 200, last_line_number: 240, boxes: {}, classifiers: { issues: [], has_issues: false, issue_count: 0 } });
      if (p === '/api/device/desktop-mode') return json({ desktop_mode_enabled: true, desktop_keyboard_prohibited: true });
      if (p === '/api/config') return json({ api_key_configured: false, auto_enter_pin: true });
      if (p === '/api/pipeline/mode') return json({ pipeline_mode: 'local' });
      if (p === '/api/recapture-queue') return json([]);
      if (p === '/api/dag/multipart/status') return json({ status: 'success', multipart_state: { auto_chain_enabled: true, is_multipart: true, bundle_id: 'bundle_dixui_impact', current_part: 1, total_parts: 8 } });
      if (p === '/api/dag/config/headless-mode') return json({ headless_mode: false });
      if (p === '/api/dag/headless/telemetry') return json({ telemetry: null });
      return json({ status: 'ok' });
    });

    const consoleErrors: string[] = [];
    page.on('pageerror', (err) => consoleErrors.push(err.message));

    await page.setViewportSize({ width: 1680, height: 940 });
    await page.goto('/', { waitUntil: 'domcontentloaded' });
    // Configure Explorer + DAG open (matching user screenshot layout) and verify full-height right sidebar on click
    await page.evaluate(() => {
      localStorage.clear();
      localStorage.setItem(
        'rehydrate_simultaneous_panes_v1',
        JSON.stringify({
          explorer: true,
          dag: true,
          live_cam: false,
          ocr_inspector: false,
          analyzer_sandbox: false,
          verified_lines: false,
          bundle_map: false,
          file_audit: false,
          frame_trace: false,
          dag_inspector: false,
        })
      );
    });
    await page.reload({ waitUntil: 'domcontentloaded' });

    await expect(page.getByTestId('comprehensive-dag-workspace')).toBeVisible({ timeout: 10000 });
    await expect(page.getByTestId('workbench-right-sidebar-column')).toHaveCount(0);

    // 1. Click a DAG Node (part_wrap_align) -> MUST open full-vertical right sidebar with ALL 3 columns surfaced (ZERO modal, ZERO tabs!)
    await page.getByTestId('dag-ribbon-node-part_wrap_align').click();

    const rightCol = page.getByTestId('workbench-right-sidebar-column');
    await expect(rightCol).toBeVisible({ timeout: 5000 });
    await expect(page.locator('.dag-detail-modal-backdrop')).toHaveCount(0);
    await expect(page.locator('.dag-detail-modal-tabs')).toHaveCount(0);

    // Assert full vertical space similar to Map
    const wbBox = (await page.getByTestId('simultaneous-workbench').boundingBox())!;
    const dagBox = (await page.getByTestId('workbench-tile-dag').boundingBox())!;
    const rightBox = (await rightCol.boundingBox())!;
    expect(rightBox.x, 'DAG Inspector must open in the right sidebar section to the right of DAG').toBeGreaterThan(dagBox.x + dagBox.width - 5);
    expect(rightBox.height, 'DAG Inspector must take full vertical height of the workbench').toBeGreaterThanOrEqual(wbBox.height - 16);

    // Assert ALL 3 surface columns are simultaneously visible side-by-side (mimicking Map All 3 layout)
    await expect(page.getByTestId('dag-inspector-pane-details')).toBeVisible();
    await expect(page.getByTestId('dag-inspector-pane-config')).toBeVisible();
    await expect(page.getByTestId('dag-inspector-pane-connectors')).toBeVisible();

    // Verify dynamic SQL logic steps & fields are surfaced inline (no extra modal or tab click required!)
    await expect(page.getByTestId('logic-step-section-wrap_detection')).toBeVisible();
    await expect(page.getByTestId('logic-step-section-anchor_tracking')).toBeVisible();
    await page.getByTestId('dynamic-input-wrap_visual_row_stride').fill('16');
    await page.getByTestId('dag-inspector-save-config-btn').click();
    await expect.poll(() => savedConfigs.length).toBe(1);
    expect(savedConfigs[0].nodeId).toBe('part_wrap_align');
    expect(savedConfigs[0].body.config.wrap_visual_row_stride).toBe(16);

    await page.screenshot({ path: path.join(SCRATCH_DIR, 'dag_right_inspector_node_1680.png') });

    // 2. Click a DAG Bridge Connector Pill (0-GAP · G3 -> G4) -> right sidebar switches seamlessly to 3-column Connector Inspector!
    await page.getByTestId('dag-bridge-verification_trigger-batch_frames_ocr').click();
    const inspectorRoot = page.getByTestId('dag-inspector-workspace');
    await expect(inspectorRoot).toHaveAttribute('data-inspector-kind', 'connector');
    await expect(page.getByTestId('dag-inspector-pane-connector-flow')).toBeVisible();
    await expect(page.getByTestId('dag-inspector-pane-connector-gate')).toBeVisible();
    await expect(page.getByTestId('dag-inspector-pane-connector-endpoints')).toBeVisible();
    await expect(page.getByTestId('dag-connector-status-badge')).toContainText('LINKED');

    // Sever connector directly from header CTA and verify SQLite POST call
    await page.getByTestId('dag-connector-toggle-btn').click();
    await expect.poll(() => toggledConnectors.length).toBe(1);
    expect(toggledConnectors[0]).toEqual({ from_node: 'verification_trigger', to_node: 'batch_frames_ocr', enabled: false });

    await page.screenshot({ path: path.join(SCRATCH_DIR, 'dag_right_inspector_connector_1680.png') });

    // 3. Click a regular non-bridge SVG pipeline edge (frame_acquire -> part_gutter_align) -> selects that connector cleanly!
    await page.getByTestId('dag-edge-frame_acquire-part_gutter_align').click({ force: true });
    await expect(inspectorRoot).toHaveAttribute('data-inspector-connector', 'frame_acquire->part_gutter_align');

    // 4. Jump from Connector Inspector to Source Node via Endpoint card
    await page.getByTestId('dag-connector-jump-source').click();
    await expect(inspectorRoot).toHaveAttribute('data-inspector-kind', 'node');
    await expect(inspectorRoot).toHaveAttribute('data-inspector-node-id', 'frame_acquire');

    // 5. Verify full-vertical right sidebar ALSO holds 100% height when bottom panes (OCR + Sandbox) are open simultaneously!
    await page.getByTestId('pane-toggle-ocr_inspector').click();
    await page.getByTestId('pane-toggle-analyzer_sandbox').click();
    await page.waitForTimeout(350);
    const rightBoxWithBottom = (await rightCol.boundingBox())!;
    const wbBoxWithBottom = (await page.getByTestId('simultaneous-workbench').boundingBox())!;
    expect(rightBoxWithBottom.height, 'Right sidebar must remain full vertical height even with bottom panes open').toBeGreaterThanOrEqual(wbBoxWithBottom.height - 16);

    await page.screenshot({ path: path.join(SCRATCH_DIR, 'dag_right_inspector_with_bottom_panes.png') });

    // 6. Close button cleanly dismisses the right sidebar
    await page.getByTestId('close-dag-inspector-btn').click();
    await expect(rightCol).toHaveCount(0);
    expect(consoleErrors).toEqual([]);
  });
});
