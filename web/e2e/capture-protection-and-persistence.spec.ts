import { test, expect, type Page } from '@playwright/test';
import path from 'path';

const SCRATCH_DIR = 'C:\\Users\\aspfo\\.gemini\\antigravity\\brain\\e47cd460-1f11-41e2-bdb1-01fd35dee2e3\\scratch';

interface MockStudioOptions {
  captureRunning: boolean;
}

async function installMockStudioApi(page: Page, opts: MockStudioOptions) {
  let captureRunning = opts.captureRunning;
  let activeProjectId = 'proj_commonui_p1';

  const apiLog: Array<{ method: string; url: string; body?: any }> = [];

  const commonUiFiles = [
    {
      file_number: 1,
      path: 'commonui_develop/src/Button.tsx',
      normalized_path: 'commonui_develop/src/Button.tsx',
      short_name: 'Button.tsx',
      type: '.tsx',
      lines: 42,
      size: 1240,
      chars: 1240,
      start_line: 10,
      end_line: 55,
      actual_lines: 42,
      actual_size: 1240,
      actual_chars: 1240,
      markers_paired: true,
      start_marker_detected: true,
      verification_status: 'matched',
      source_frame_ids: ['frame_com_1', 'frame_com_2'],
    },
  ];

  const insuranceP1Files = [
    {
      file_number: 1,
      path: 'InsuranceApp_Impact/launch.json',
      normalized_path: 'InsuranceApp_Impact/launch.json',
      short_name: 'launch.json',
      type: '.json',
      lines: 18,
      size: 532,
      chars: 532,
      start_line: 12,
      end_line: 34,
      actual_lines: 18,
      actual_size: 532,
      actual_chars: 532,
      markers_paired: true,
      start_marker_detected: true,
      verification_status: 'matched',
      source_frame_ids: ['frame_ins_1', 'frame_ins_2'],
    },
    {
      file_number: 2,
      path: 'InsuranceApp_Impact/README.txt',
      normalized_path: 'InsuranceApp_Impact/README.txt',
      short_name: 'README.txt',
      type: '.txt',
      lines: 21,
      size: 985,
      chars: 985,
      start_line: 40,
      end_line: 66,
      actual_lines: 21,
      actual_size: 985,
      actual_chars: 985,
      markers_paired: true,
      start_marker_detected: true,
      verification_status: 'matched',
      source_frame_ids: ['frame_ins_2'],
    },
  ];

  const insuranceP2Files = [
    {
      file_number: 1,
      path: 'InsuranceApp_Impact/src/PolicyService.ts',
      normalized_path: 'InsuranceApp_Impact/src/PolicyService.ts',
      short_name: 'PolicyService.ts',
      type: '.ts',
      lines: 64,
      size: 2100,
      chars: 2100,
      start_line: 10,
      end_line: 80,
      actual_lines: 64,
      actual_size: 2100,
      actual_chars: 2100,
      markers_paired: true,
      start_marker_detected: true,
      verification_status: 'matched',
      source_frame_ids: ['frame_ins2_1'],
    },
  ];

  const buildProjects = () => [
    {
      id: 'proj_commonui_p1',
      name: 'commonui_develop_part1',
      bundle_id: 'bundle_commonui_develop',
      bundle_name: 'commonui_develop',
      part_number: 1,
      total_parts: 2,
      part_file_name: 'commonui_develop_part1.md',
      status: captureRunning ? 'capturing' : 'completed',
      is_active: activeProjectId === 'proj_commonui_p1',
      frame_count: 2,
      line_count: 88,
      total_lines: 88,
      target_total_lines: 420,
      files_in_part: 1,
      codescan_index: commonUiFiles,
      codescan_index_summary: { total: 1, matched: 1, mismatch: 0, partial: 0, pending: 0 },
    },
    {
      id: 'proj_ins_p1',
      name: 'InsuranceApp_Impact_part1',
      bundle_id: 'bundle_insuranceapp_impact',
      bundle_name: 'InsuranceApp_Impact',
      part_number: 1,
      total_parts: 2,
      part_file_name: 'InsuranceApp_Impact_part1.md',
      status: 'completed',
      is_active: activeProjectId === 'proj_ins_p1',
      frame_count: 2,
      line_count: 100,
      total_lines: 100,
      target_total_lines: 100,
      files_in_part: 2,
      codescan_index: insuranceP1Files,
      codescan_index_summary: { total: 2, matched: 2, mismatch: 0, partial: 0, pending: 0 },
    },
    {
      id: 'proj_ins_p2',
      name: 'InsuranceApp_Impact_part2',
      bundle_id: 'bundle_insuranceapp_impact',
      bundle_name: 'InsuranceApp_Impact',
      part_number: 2,
      total_parts: 2,
      part_file_name: 'InsuranceApp_Impact_part2.md',
      status: 'completed',
      is_active: activeProjectId === 'proj_ins_p2',
      frame_count: 1,
      line_count: 85,
      total_lines: 85,
      target_total_lines: 85,
      files_in_part: 1,
      codescan_index: insuranceP2Files,
      codescan_index_summary: { total: 1, matched: 1, mismatch: 0, partial: 0, pending: 0 },
    },
  ];

  const framesByProject: Record<string, any[]> = {
    proj_commonui_p1: [
      { frame_id: 'frame_com_1', project_id: 'proj_commonui_p1', filename: 'frame_com_1.png', page_index: 1, top_line: 1, bottom_line: 44, safe_bottom_line: 44, status: 'processed', created_at: '2026-12-28T10:00:01Z', extracted_line_count: 44 },
      { frame_id: 'frame_com_2', project_id: 'proj_commonui_p1', filename: 'frame_com_2.png', page_index: 2, top_line: 45, bottom_line: 88, safe_bottom_line: 88, status: 'processed', created_at: '2026-12-28T10:00:02Z', extracted_line_count: 44 },
    ],
    proj_ins_p1: [
      { frame_id: 'frame_ins_1', project_id: 'proj_ins_p1', filename: 'frame_ins_1.png', page_index: 1, top_line: 1, bottom_line: 30, safe_bottom_line: 30, status: 'processed', created_at: '2026-12-28T09:00:01Z', extracted_line_count: 30 },
      { frame_id: 'frame_ins_2', project_id: 'proj_ins_p1', filename: 'frame_ins_2.png', page_index: 2, top_line: 31, bottom_line: 70, safe_bottom_line: 70, status: 'processed', created_at: '2026-12-28T09:00:02Z', extracted_line_count: 40 },
    ],
    proj_ins_p2: [
      { frame_id: 'frame_ins2_1', project_id: 'proj_ins_p2', filename: 'frame_ins2_1.png', page_index: 1, top_line: 1, bottom_line: 85, safe_bottom_line: 85, status: 'processed', created_at: '2026-12-28T09:10:01Z', extracted_line_count: 85 },
    ],
  };

  const docsByProject: Record<string, any> = {
    proj_commonui_p1: {
      total_lines: 88, issue_count: 0, min_line: 1, max_line: 88,
      lines: [
        { line_number: 10, gutter_number: 10, text: 'export const Button = () => <button />;', status: 'verified', source_frame_id: 'frame_com_1' },
        { line_number: 45, gutter_number: 45, text: 'export default Button;', status: 'verified', source_frame_id: 'frame_com_2' },
      ],
    },
    proj_ins_p1: {
      total_lines: 100, issue_count: 0, min_line: 1, max_line: 100,
      lines: [
        { line_number: 12, gutter_number: 12, text: '{ "version": "0.2.0" }', status: 'verified', source_frame_id: 'frame_ins_1' },
        { line_number: 40, gutter_number: 40, text: 'InsuranceApp Impact README', status: 'verified', source_frame_id: 'frame_ins_2' },
      ],
    },
    proj_ins_p2: {
      total_lines: 85, issue_count: 0, min_line: 1, max_line: 85,
      lines: [
        { line_number: 10, gutter_number: 10, text: 'export class PolicyService {}', status: 'verified', source_frame_id: 'frame_ins2_1' },
      ],
    },
  };

  // Transparent 1x1 PNG for thumbnails & live preview
  const tinyPng = Buffer.from(
    'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==',
    'base64'
  );

  await page.routeWebSocket('**/ws*', (ws) => {
    ws.onMessage(() => {});
  });

  await page.route('**/*', async (route) => {
    const req = route.request();
    const urlStr = req.url();
    const u = new URL(urlStr);
    const p = u.pathname;

    if (!p.startsWith('/api/')) {
      return route.continue();
    }

    let parsedBody: any = undefined;
    if (req.method() !== 'GET') {
      try { parsedBody = req.postDataJSON(); } catch {}
    }
    apiLog.push({ method: req.method(), url: p + u.search, body: parsedBody });

    const json = (data: any, status = 200) =>
      route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(data) });

    if (p === '/api/health') return json({ status: 'ok' });
    if (p === '/api/projects') return json(buildProjects());
    if (p === '/api/projects/bundle-maps') {
      return json({
        bundle_maps: {
          bundle_commonui_develop: { bundle_id: 'bundle_commonui_develop', bundle_name: 'commonui_develop', map_file_name: 'commonui_develop_map.md', total_project_files: 12, total_lines: 840, total_parts: 2 },
          bundle_insuranceapp_impact: { bundle_id: 'bundle_insuranceapp_impact', bundle_name: 'InsuranceApp_Impact', map_file_name: 'InsuranceApp_Impact_map.md', total_project_files: 3, total_lines: 185, total_parts: 2 },
        },
      });
    }

    // Read-only inspect-view endpoint
    const inspectMatch = p.match(/^\/api\/projects\/([^/]+)\/inspect-view$/);
    if (inspectMatch) {
      const pid = decodeURIComponent(inspectMatch[1]);
      const all = buildProjects();
      const proj = all.find((x) => x.id === pid) || all[0];
      return json({
        status: 'analyzing_readonly',
        read_only: true,
        capture_protected: captureRunning,
        capturing: {
          is_capturing: captureRunning,
          project_id: activeProjectId,
          project_name: 'commonui_develop_part1',
          bundle_id: 'bundle_commonui_develop',
          bundle_name: 'commonui_develop',
        },
        project: proj,
        projects: all,
        frames: framesByProject[pid] || [],
        document: docsByProject[pid] || { total_lines: 0, issue_count: 0, min_line: 0, max_line: 0, lines: [] },
      });
    }

    // Project activate endpoint
    const activateMatch = p.match(/^\/api\/projects\/([^/]+)\/activate$/);
    if (activateMatch && req.method() === 'POST') {
      const pid = decodeURIComponent(activateMatch[1]);
      const abortFlag = Boolean(parsedBody?.abort_active_capture);
      if (captureRunning && pid !== activeProjectId && !abortFlag) {
        const all = buildProjects();
        const proj = all.find((x) => x.id === pid) || all[0];
        return json({
          status: 'analyzing_readonly',
          read_only: true,
          capture_protected: true,
          project: proj,
          projects: all,
          frames: framesByProject[pid] || [],
          document: docsByProject[pid],
        });
      }
      if (abortFlag) captureRunning = false;
      activeProjectId = pid;
      const all = buildProjects();
      const proj = all.find((x) => x.id === pid) || all[0];
      return json({
        status: 'success',
        project: proj,
        projects: all,
        frames: framesByProject[pid] || [],
        document: docsByProject[pid],
      });
    }

    const csIdxMatch = p.match(/^\/api\/projects\/([^/]+)\/codescan-index$/);
    if (csIdxMatch) {
      const pid = decodeURIComponent(csIdxMatch[1]);
      const proj = buildProjects().find((x) => x.id === pid);
      return json({ codescan_index: proj?.codescan_index || [], codescan_index_summary: proj?.codescan_index_summary });
    }

    if (p === '/api/frames') {
      const pid = u.searchParams.get('project_id') || activeProjectId;
      return json(framesByProject[pid] || []);
    }
    if (p === '/api/document') {
      const pid = u.searchParams.get('project_id') || activeProjectId;
      return json(docsByProject[pid] || { total_lines: 0, issue_count: 0, min_line: 0, max_line: 0, lines: [] });
    }
    if (p === '/api/document/lines') {
      const pid = u.searchParams.get('project_id') || activeProjectId;
      const d = docsByProject[pid] || { total_lines: 0, min_line: 0, max_line: 0, lines: [] };
      return json({ ...d, from_line: 1, to_line: d.max_line || 60 });
    }
    if (p === '/api/telemetry') {
      return json({
        capture_loop_running: captureRunning,
        telemetry: {
          phase: captureRunning ? 'CAPTURE_LOOP' : 'IDLE',
          current_top_line: 45,
          current_bottom_line: 88,
          current_page: 2,
          target_total_lines: 420,
        },
      });
    }
    if (p === '/api/dag/status') {
      return json({
        capture_loop_running: captureRunning,
        is_any_dag_running: captureRunning,
        p0_running: false,
        auto_pipeline_running: false,
        running_groups: captureRunning ? ['part_capture_alignment'] : [],
        running_group_codes: captureRunning ? ['G3'] : [],
        dag: {
          groups: {
            part_capture_alignment: { status: captureRunning ? 'running' : 'idle' },
          },
          nodes: {},
        },
      });
    }
    if (p === '/api/dag/multipart/status') {
      return json({
        status: 'success',
        multipart_state: {
          auto_chain_enabled: true,
          is_multipart: true,
          bundle_id: 'bundle_commonui_develop',
          base_prefix: 'commonui_develop',
          map_file_name: 'commonui_develop_map.md',
          current_part: 1,
          total_parts: 2,
        },
      });
    }
    if (p === '/api/dag/multipart/activate-part' && req.method() === 'POST') {
      const targetPart = Number(parsedBody?.part_number || 1);
      const targetBundle = String(parsedBody?.bundle_id || '');
      const pid = targetBundle === 'bundle_insuranceapp_impact'
        ? (targetPart === 2 ? 'proj_ins_p2' : 'proj_ins_p1')
        : 'proj_commonui_p1';
      if (!captureRunning || parsedBody?.abort_active_capture) {
        if (parsedBody?.abort_active_capture) captureRunning = false;
        activeProjectId = pid;
      }
      const all = buildProjects();
      const proj = all.find((x) => x.id === pid) || all[0];
      return json({
        status: captureRunning && pid !== activeProjectId ? 'analyzing_readonly' : 'success',
        read_only: captureRunning && pid !== activeProjectId,
        project: proj,
        projects: all,
        frames: framesByProject[pid] || [],
        document: docsByProject[pid],
      });
    }
    if (p === '/api/sessions') {
      return json({
        current_session_id: 'default',
        capturing_session_id: 'default',
        capturing_project_id: 'proj_commonui_p1',
        capturing_project_name: 'commonui_develop_part1',
        is_capture_active: captureRunning,
        sessions: [
          {
            session_id: 'default',
            name: 'Capture',
            description: 'Capture',
            short_description: '2 projects · 62%',
            is_default: true,
            stage_role: 'capturing',
            capturing_project_id: 'proj_commonui_p1',
            active_project_id: 'proj_commonui_p1',
            active_project_name: 'commonui_develop_part1',
            is_any_dag_running: captureRunning,
            capture_loop_running: captureRunning,
            running_group_codes: captureRunning ? ['G3'] : [],
            device_model: 'pixel_8',
            ws_connections: 1,
            projects_count: 3,
            bundles_count: 2,
            overall_completion_pct: 62,
            capture_pct: 60,
            ocr_pct: 65,
            sandbox_pct: 60,
            projects_summary: [
              { project_id: 'proj_commonui_p1', name: 'commonui_develop', is_active: true, project_role: 'capturing', completion_pct: 25, capture_pct: 25, ocr_pct: 25, sandbox_pct: 0 },
              { project_id: 'proj_ins_p1', name: 'InsuranceApp_Impact', is_active: false, project_role: 'analyzing', completion_pct: 100, capture_pct: 100, ocr_pct: 100, sandbox_pct: 100 },
            ],
          },
          {
            session_id: 'stage_2',
            name: 'Stage 2',
            description: 'Analyzing Stage 2',
            short_description: '1 project · 100%',
            is_default: false,
            stage_role: 'analyzing',
            capturing_project_id: null,
            active_project_id: 'proj_mock_p1',
            active_project_name: 'MockInsuranceProviderAdapter',
            is_any_dag_running: false,
            capture_loop_running: false,
            running_group_codes: [],
            device_model: 'pixel_8',
            ws_connections: 0,
            projects_count: 1,
            bundles_count: 1,
            overall_completion_pct: 100,
            capture_pct: 100,
            ocr_pct: 100,
            sandbox_pct: 100,
            projects_summary: [
              { project_id: 'proj_mock_p1', name: 'MockInsuranceProviderAdapter', is_active: true, project_role: 'analyzing', completion_pct: 100, capture_pct: 100, ocr_pct: 100, sandbox_pct: 100 },
            ],
          },
        ],
      });
    }
    if (p.startsWith('/api/analyzer/workspace/')) {
      const pid = decodeURIComponent(p.split('/').pop() || '');
      const proj = buildProjects().find((x) => x.id === pid);
      const vfsFiles = (proj?.codescan_index || []).map((f: any) => ({
        path: f.path,
        normalized_path: f.normalized_path,
        ext: f.type,
        content: `// Content of ${f.short_name} (${pid})\nexport const ok = true;\n`,
        start_md_line: f.start_line,
        end_md_line: f.end_line,
        expected_lines: f.lines,
        actual_lines: f.actual_lines,
        expected_size: f.size,
        actual_size: f.actual_size,
        all_metrics_match: true,
        source_frame_ids: f.source_frame_ids,
      }));
      return json({
        vfs_files: vfsFiles,
        diagnostics: [],
        compilation_summary: { total_files: vfsFiles.length, compilable_files: vfsFiles.length, syntax_errors_count: 0 },
        ocr_and_correction_scores: null,
      });
    }
    if (p === '/api/ocr/inspect') {
      const fid = u.searchParams.get('image_id') || 'frame_ins_1';
      return json({
        image_id: fid,
        image_url: `/api/frames/${fid}/image`,
        image_width: 1920,
        image_height: 1080,
        top_line: 1,
        bottom_line: 40,
        model_used: 'RapidOCR',
        lines: [
          { line_number: 12, gutter_number: 12, text: `Inspected ${fid} line 12`, confidence: 0.99 },
        ],
        bounding_boxes: {},
      });
    }
    if (p.endsWith('/thumbnail') || p.endsWith('/image') || p.includes('/stream')) {
      return route.fulfill({ status: 200, contentType: 'image/png', body: tinyPng });
    }
    if (p === '/api/device/info') return json({ connected: true, active_model: 'pixel_8', active_serial: '192.168.86.85:35681', pixel_8_available: true, devices: [] });
    if (p === '/api/device/alignment') return json({ is_aligned: true, status: 'aligned', file_name: 'commonui_develop_part1.md', first_line_number: 45, last_line_number: 88, boxes: {}, classifiers: { issues: [], has_issues: false, issue_count: 0 } });
    if (p === '/api/device/desktop-mode') return json({ desktop_mode_enabled: true, desktop_keyboard_prohibited: true });
    if (p === '/api/config') return json({ api_key_configured: false, auto_enter_pin: true });
    if (p === '/api/pipeline/mode') return json({ pipeline_mode: 'local' });
    if (p === '/api/recapture-queue') return json([]);
    if (p === '/api/dag/config/headless-mode') return json({ headless_mode: false });
    if (p === '/api/dag/headless/telemetry') return json({ telemetry: null });

    return json({ status: 'ok' });
  });

  return {
    getApiLog: () => apiLog,
    isCaptureRunning: () => captureRunning,
    getActiveProjectId: () => activeProjectId,
  };
}

test.describe('Capture Protection, Single-Capturing Stages & Persistent Explorer/Selection Chain', () => {
  test('prompts on switching project during active capture; choosing No analyzes read-only without interrupting DAG or re-prompting', async ({ page }) => {
    const mock = await installMockStudioApi(page, { captureRunning: true });
    page.on('pageerror', (err) => console.log('PAGEERROR:', err.message, err.stack));
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto('/', { waitUntil: 'domcontentloaded' });
    await page.evaluate(() => localStorage.clear());
    await page.reload({ waitUntil: 'domcontentloaded' });

    await expect(page.getByTestId('simultaneous-workbench')).toBeVisible({ timeout: 10000 });
    await expect(page.locator('[data-testid="project-bundle-card"][data-bundle-id="bundle_commonui_develop"]')).toBeVisible({ timeout: 10000 });
    await expect(page.locator('[data-testid="project-bundle-card"][data-bundle-id="bundle_insuranceapp_impact"]')).toBeVisible({ timeout: 10000 });

    // Confirm commonui_develop has CAPTURING badge in Explorer
    await expect(page.getByTestId('bundle-role-capturing-bundle_commonui_develop')).toBeVisible();

    // 1. Expand InsuranceApp_Impact bundle — expanding the tree alone MUST NOT prompt or interrupt!
    const insBundle = page.locator('[data-testid="project-bundle-card"][data-bundle-id="bundle_insuranceapp_impact"]');
    await insBundle.getByTestId('bundle-toggle-parts-btn').click();
    const insPart1Card = insBundle.locator('[data-testid="bundle-part-card"][data-part-id="proj_ins_p1"]');
    await expect(insPart1Card).toBeVisible();
    await expect(page.locator('.modal-card')).toHaveCount(0);

    // 2. Click InsuranceApp_Impact Part 1 while commonui_develop is actively capturing -> MUST show Abort confirmation modal!
    await insPart1Card.click();
    const confirmModal = page.locator('.modal-card');
    await expect(confirmModal).toBeVisible({ timeout: 5000 });
    await expect(confirmModal).toContainText('Active Capture in Progress');
    await expect(confirmModal).toContainText('commonui_develop');

    // Capture screenshot of the confirmation modal
    await page.screenshot({ path: path.join(SCRATCH_DIR, 'capture_abort_prompt_modal.png') });

    // 3. Click "No — Keep Capturing & Analyze"
    await confirmModal.getByRole('button', { name: /No — Keep Capturing & Analyze/i }).click();
    await expect(confirmModal).toHaveCount(0);

    // Verify Analyzing-During-Capture banner is shown & ZERO abort/activate/device-switch calls happened!
    const banner = page.getByTestId('analyzing-during-capture-banner');
    await expect(banner).toBeVisible();
    await expect(page.getByTestId('analyzing-banner-capturing-name')).toContainText('commonui_develop');
    await expect(page.getByTestId('analyzing-banner-analyzing-name')).toContainText('InsuranceApp_Impact');
    expect(mock.isCaptureRunning()).toBe(true);
    expect(mock.getActiveProjectId()).toBe('proj_commonui_p1');

    const disruptiveCalls = mock.getApiLog().filter(
      (entry) =>
        entry.url.includes('/activate') ||
        entry.url.includes('/abort-scan') ||
        entry.url.includes('/stop')
    );
    expect(disruptiveCalls, 'No /activate, /activate-part, /stop or /abort calls may be sent when user answers No').toHaveLength(0);

    // Screenshot showing simultaneous live capture + non-disruptive read-only analysis banner
    await page.screenshot({ path: path.join(SCRATCH_DIR, 'analyzing_during_capture_banner.png') });

    // 4. Subsequent navigations (expanding Part 1 files, clicking launch.json, switching to Part 2) must NEVER re-prompt or interrupt capture!
    await insPart1Card.getByTestId('part-files-chevron').click();
    const launchFile = insPart1Card.locator('[data-testid="codescan-file-chip"][data-normalized-path="InsuranceApp_Impact/launch.json"]');
    await expect(launchFile).toBeVisible();
    await launchFile.click();
    await expect(page.locator('.modal-card')).toHaveCount(0);

    const insPart2Card = insBundle.locator('[data-testid="bundle-part-card"][data-part-id="proj_ins_p2"]');
    await insPart2Card.click();
    await expect(page.locator('.modal-card')).toHaveCount(0);
    await expect(page.getByTestId('analyzing-banner-analyzing-name')).toContainText('InsuranceApp_Impact_part2');
    expect(mock.isCaptureRunning()).toBe(true);
    expect(mock.getActiveProjectId()).toBe('proj_commonui_p1');

    // 5. Verify Stages menu designates strictly ONE Capturing stage/project and all others Analyzing!
    await page.getByTestId('session-manager-btn').click();
    const stagesPopover = page.getByTestId('session-manager-popover');
    await expect(stagesPopover).toBeVisible();
    await expect(stagesPopover.getByTestId('stage-role-badge-capturing')).toHaveCount(1);
    await expect(stagesPopover.getByTestId('stage-role-badge-analyzing')).toHaveCount(1);
    await expect(stagesPopover.getByTestId('stage-project-role-capturing')).toHaveCount(1);
    await expect(stagesPopover.getByTestId('stage-project-role-analyzing')).toHaveCount(2);
    await page.screenshot({ path: path.join(SCRATCH_DIR, 'stages_capturing_vs_analyzing.png') });
    await page.keyboard.press('Escape');

    // 6. Click "Return to Capturing" -> seamlessly returns to commonui_develop with ZERO /activate calls!
    await page.getByTestId('return-to-capturing-btn').click();
    await expect(banner).toHaveCount(0);
    await expect(page.getByTestId('navbar-active-project-pill')).toContainText('Pt 1/2');
    expect(mock.isCaptureRunning()).toBe(true);
    const postReturnDisruptive = mock.getApiLog().filter(
      (entry) => entry.url.includes('/activate') || entry.url.includes('/abort-scan') || entry.url.includes('/stop')
    );
    expect(postReturnDisruptive).toHaveLength(0);
  });

  test('persists Explorer tree expansions and chained descending selections across project switches and page reload', async ({ page }) => {
    await installMockStudioApi(page, { captureRunning: false });
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto('/', { waitUntil: 'domcontentloaded' });
    await page.evaluate(() => localStorage.clear());
    await page.reload({ waitUntil: 'domcontentloaded' });

    await expect(page.getByTestId('simultaneous-workbench')).toBeVisible({ timeout: 10000 });

    const insBundle = page.locator('[data-testid="project-bundle-card"][data-bundle-id="bundle_insuranceapp_impact"]');
    const comBundle = page.locator('[data-testid="project-bundle-card"][data-bundle-id="bundle_commonui_develop"]');
    await expect(insBundle).toBeVisible({ timeout: 10000 });
    await expect(comBundle).toBeVisible({ timeout: 10000 });

    // 1. Expand InsuranceApp_Impact -> click Part 1 -> expand Part 1 files -> expand launch.json nested frames -> select frame_ins_2
    await insBundle.getByTestId('bundle-toggle-parts-btn').click();
    const insPart1Card = insBundle.locator('[data-testid="bundle-part-card"][data-part-id="proj_ins_p1"]');
    await insPart1Card.click();
    await expect(insPart1Card).toHaveClass(/active/);

    await insPart1Card.getByTestId('part-files-chevron').click();
    const launchFile = insPart1Card.locator('[data-testid="codescan-file-chip"][data-normalized-path="InsuranceApp_Impact/launch.json"]');
    await expect(launchFile).toBeVisible();
    await launchFile.click();
    await expect(launchFile).toHaveAttribute('data-expanded', 'true');

    // Expand nested frames under launch.json and select Frame 2 (frame_ins_2)
    await launchFile.getByTestId('file-frames-toggle-btn').click();
    const insFrame2 = launchFile.locator('[data-testid="sidebar-nested-frame-item"][data-frame-id="frame_ins_2"]');
    await expect(insFrame2).toBeVisible();
    await insFrame2.click();
    await expect(insFrame2).toHaveClass(/active/);

    // 2. Switch to commonui_develop -> expand -> select Button.tsx -> expand frames -> select frame_com_2
    await comBundle.getByTestId('bundle-toggle-parts-btn').click();
    const comPart1Card = comBundle.locator('[data-testid="bundle-part-card"][data-part-id="proj_commonui_p1"]');
    await comPart1Card.click();
    await expect(comPart1Card).toHaveClass(/active/);

    await comPart1Card.getByTestId('part-files-chevron').click();
    const buttonFile = comPart1Card.locator('[data-testid="codescan-file-chip"][data-normalized-path="commonui_develop/src/Button.tsx"]');
    await expect(buttonFile).toBeVisible();
    await buttonFile.click();
    await expect(buttonFile).toHaveAttribute('data-expanded', 'true');
    await buttonFile.getByTestId('file-frames-toggle-btn').click();
    const comFrame2 = buttonFile.locator('[data-testid="sidebar-nested-frame-item"][data-frame-id="frame_com_2"]');
    await expect(comFrame2).toBeVisible();
    await comFrame2.click();
    await expect(comFrame2).toHaveClass(/active/);

    // 3. Switch BACK to InsuranceApp_Impact Part 1 -> Explorer tree + launch.json + frame_ins_2 MUST all still be restored!
    await insPart1Card.locator('.sidebar-part-top-row').click();
    await expect(insPart1Card).toHaveClass(/active/);
    await expect(launchFile).toBeVisible();
    await expect(launchFile).toHaveAttribute('data-expanded', 'true');
    await expect(insFrame2).toBeVisible();
    await expect(insFrame2).toHaveClass(/active/);

    // 4. Reload the page -> Explorer tree expansions & saved chained selection MUST persist via localStorage!
    await page.reload({ waitUntil: 'domcontentloaded' });
    await expect(page.getByTestId('simultaneous-workbench')).toBeVisible({ timeout: 10000 });
    await expect(insPart1Card).toBeVisible({ timeout: 10000 });
    await expect(comPart1Card).toBeVisible({ timeout: 10000 });
    await expect(launchFile).toBeVisible();
    await expect(insFrame2).toBeVisible();
    await expect(insFrame2).toHaveClass(/active/);
  });
});
