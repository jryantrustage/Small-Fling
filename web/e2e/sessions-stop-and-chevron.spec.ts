import { test, expect, type Page, type Route } from '@playwright/test';

interface MockBundleProject {
  id: string;
  name: string;
  bundle_id: string;
  bundle_name: string;
  part_number: number;
  total_parts: number;
  part_file_name: string;
  is_active: number;
  status: string;
  frame_count: number;
  line_count: number;
  target_total_lines: number;
  codescan_index: Array<{
    file_number: number;
    path: string;
    normalized_path: string;
    type: string;
    lines: number;
    chars: number;
    size: number;
    start_line: number;
    end_line: number;
    verification_status: string;
  }>;
}

const PROJECTS_FIXTURE: MockBundleProject[] = [
  {
    id: 'proj_dixui_1',
    name: 'DIXUI_impact_part1.md',
    bundle_id: 'bundle_dixui_impact',
    bundle_name: 'DIXUI_impact',
    part_number: 1,
    total_parts: 2,
    part_file_name: 'DIXUI_impact_part1.md',
    is_active: 1,
    status: 'completed',
    frame_count: 10,
    line_count: 500,
    target_total_lines: 500,
    codescan_index: [
      {
        file_number: 1,
        path: 'DIXUI/src/index.ts',
        normalized_path: 'DIXUI/src/index.ts',
        type: '.ts',
        lines: 20,
        chars: 400,
        size: 400,
        start_line: 3,
        end_line: 23,
        verification_status: 'matched',
      },
    ],
  },
  {
    id: 'proj_ins_1',
    name: 'InsuranceApp_impact_part1.md',
    bundle_id: 'bundle_insuranceapp_impact',
    bundle_name: 'InsuranceApp_impact',
    part_number: 1,
    total_parts: 2,
    part_file_name: 'InsuranceApp_impact_part1.md',
    is_active: 0,
    status: 'completed',
    frame_count: 12,
    line_count: 600,
    target_total_lines: 600,
    codescan_index: [
      {
        file_number: 1,
        path: 'InsuranceApp/src/app.ts',
        normalized_path: 'InsuranceApp/src/app.ts',
        type: '.ts',
        lines: 30,
        chars: 600,
        size: 600,
        start_line: 3,
        end_line: 33,
        verification_status: 'matched',
      },
    ],
  },
];

async function installStudioMocks(page: Page, state: {
  runningGroups: string[];
  runningGroupCodes: string[];
  stopGroupCalls: string[];
  stopAllCalls: number;
  abortScanCalls: Array<{ detach_project?: boolean }>;
  loopStartCalls: Array<{ force_fresh_run?: boolean; resume_from_line?: number }>;
  autoCreateCalls: Array<{ abort_active_scan?: boolean; strict_new_project?: boolean }>;
  haltedState?: boolean;
  detachedState?: boolean;
  sessions: Array<{
    session_id: string;
    name: string;
    is_default: boolean;
    active_project_id: string;
    active_project_name: string;
    device_model: string;
    device_serial: string;
    ws_connections: number;
    running_groups: string[];
    running_group_codes: string[];
    is_any_dag_running: boolean;
    capture_loop_running: boolean;
    p0_running: boolean;
    auto_pipeline_running: boolean;
    active_node: string | null;
    phase: string;
    status_message: string;
    frame_count: number;
    line_count: number;
    created_at: string;
    last_active_at: string;
  }>;
  sessionHeadersSeen: Set<string>;
  activeProjectBySession: Record<string, string>;
  staleMultipartForOtherBundle?: boolean;
}) {
  await page.route('**/api/**', async (route: Route) => {
    const req = route.request();
    const url = new URL(req.url());
    const path = url.pathname;
    const method = req.method();
    const sid = req.headers()['x-small-fling-session'] || 'default';
    state.sessionHeadersSeen.add(sid);

    if (!state.sessions.some((s) => s.session_id === sid)) {
      state.sessions.push({
        session_id: sid,
        name: sid === 'default' ? 'Primary Session' : `Session ${state.sessions.length + 1}`,
        is_default: sid === 'default',
        active_project_id: state.activeProjectBySession[sid] || 'proj_dixui_1',
        active_project_name: 'DIXUI_impact_part1.md',
        device_model: 'pixel_8',
        device_serial: '',
        ws_connections: 1,
        running_groups: [...state.runningGroups],
        running_group_codes: [...state.runningGroupCodes],
        is_any_dag_running: state.runningGroups.length > 0,
        capture_loop_running: state.runningGroupCodes.includes('G3'),
        p0_running: state.runningGroupCodes.includes('G1'),
        auto_pipeline_running: state.runningGroups.length > 0,
        active_node: state.runningGroupCodes.includes('G1') ? 'part_metadata_scan' : null,
        phase: state.runningGroups.length > 0 ? 'DAG_RUNNING' : 'IDLE',
        status_message: 'Ready',
        frame_count: 10,
        line_count: 500,
        created_at: new Date().toISOString(),
        last_active_at: new Date().toISOString(),
      });
    }

    const activePid = state.activeProjectBySession[sid] || 'proj_dixui_1';
    const sessionProjects = PROJECTS_FIXTURE.map((p) => ({
      ...p,
      ...(state.haltedState && p.id === activePid ? { status: 'active', line_count: 25, target_total_lines: 500 } : {}),
      is_active: p.id === activePid ? 1 : 0,
    }));

    if (path === '/api/health') {
      return route.fulfill({ json: { status: 'healthy', total_lines: 500, total_frames: 10 } });
    }
    if (path === '/api/sessions' && method === 'GET') {
      return route.fulfill({
        json: {
          status: 'success',
          current_session_id: sid,
          sessions: state.sessions.map((s) => ({
            ...s,
            is_current: s.session_id === sid,
            running_groups: s.session_id === sid ? [...state.runningGroups] : s.running_groups,
            running_group_codes: s.session_id === sid ? [...state.runningGroupCodes] : s.running_group_codes,
            is_any_dag_running: s.session_id === sid ? state.runningGroups.length > 0 : s.is_any_dag_running,
          })),
        },
      });
    }
    if (path === '/api/sessions' && method === 'POST') {
      const newSid = `sess_new_${state.sessions.length + 1}`;
      const created = {
        session_id: newSid,
        name: `Session ${state.sessions.length + 1}`,
        is_default: false,
        active_project_id: 'proj_dixui_1',
        active_project_name: 'DIXUI_impact_part1.md',
        device_model: 'pixel_8',
        device_serial: '',
        ws_connections: 0,
        running_groups: [],
        running_group_codes: [],
        is_any_dag_running: false,
        capture_loop_running: false,
        p0_running: false,
        auto_pipeline_running: false,
        active_node: null,
        phase: 'IDLE',
        status_message: 'Ready',
        frame_count: 0,
        line_count: 0,
        created_at: new Date().toISOString(),
        last_active_at: new Date().toISOString(),
      };
      state.sessions.push(created);
      return route.fulfill({ json: { status: 'success', session: created, sessions: state.sessions } });
    }
    if (path.startsWith('/api/sessions/') && method === 'DELETE') {
      const delSid = decodeURIComponent(path.replace('/api/sessions/', ''));
      state.sessions = state.sessions.filter((s) => s.session_id !== delSid || s.is_default);
      return route.fulfill({ json: { status: 'success', terminated_session_id: delSid, sessions: state.sessions } });
    }
    if (path === '/api/projects' && method === 'GET') {
      if (state.detachedState) {
        return route.fulfill({ json: sessionProjects.map((p) => ({ ...p, is_active: 0 })) });
      }
      return route.fulfill({ json: sessionProjects });
    }
    if (path === '/api/projects/auto-create-and-run' && method === 'POST') {
      const body = req.postDataJSON() || {};
      state.autoCreateCalls.push(body);
      state.haltedState = false;
      state.detachedState = true;
      return route.fulfill({ json: { status: 'started', running: true, message: 'Started isolated new scan from _map.md' } });
    }
    if (path.match(/^\/api\/projects\/[^/]+\/activate$/) && method === 'POST') {
      const pid = decodeURIComponent(path.split('/')[3]);
      state.activeProjectBySession[sid] = pid;
      const proj = sessionProjects.find((p) => p.id === pid) || sessionProjects[0];
      return route.fulfill({
        json: {
          status: 'success',
          project: { ...proj, is_active: 1 },
          projects: PROJECTS_FIXTURE.map((p) => ({ ...p, is_active: p.id === pid ? 1 : 0 })),
          frames: [],
          document: { total_lines: 0, issue_count: 0, min_line: 0, max_line: 0, lines: [] },
        },
      });
    }
    if (path === '/api/projects/bundle-maps') {
      return route.fulfill({
        json: {
          status: 'ok',
          bundle_maps: {
            bundle_dixui_impact: {
              bundle_id: 'bundle_dixui_impact',
              bundle_name: 'DIXUI_impact',
              map_file_name: 'DIXUI_impact_map.md',
              total_parts: 2,
              total_project_files: 435,
              total_lines: 109513,
              map_size_kb: 166.8,
              map_frames_captured: 253,
            },
            bundle_insuranceapp_impact: {
              bundle_id: 'bundle_insuranceapp_impact',
              bundle_name: 'InsuranceApp_impact',
              map_file_name: 'InsuranceApp_impact_map.md',
              total_parts: 2,
              total_project_files: 377,
              total_lines: 98973,
              map_size_kb: 143.2,
              map_frames_captured: 215,
            },
          },
        },
      });
    }
    if (path === '/api/dag/status') {
      const isG1 = state.runningGroupCodes.includes('G1');
      const isG3 = state.runningGroupCodes.includes('G3');
      return route.fulfill({
        json: {
          status: 'success',
          session_id: sid,
          active_node: isG1 ? 'part_metadata_scan' : isG3 ? 'frame_acquire' : '',
          capture_loop_running: isG3,
          p0_running: isG1,
          auto_pipeline_running: state.runningGroups.length > 0,
          running_groups: [...state.runningGroups],
          running_group_codes: [...state.runningGroupCodes],
          is_any_dag_running: state.runningGroups.length > 0,
          target_total_lines: 500,
          current_top_line: 1,
          current_bottom_line: 25,
          current_page: 1,
          loop_diagnosis: state.haltedState
            ? {
                status: 'ATTENTION_REQUIRED',
                loop_running: false,
                headless_status: 'STOPPED',
                orchestration_status: 'PAUSED',
                frontier_line: 25,
                next_expected_top_line: 26,
                target_total_lines: 500,
                completion_percent: 5,
                is_complete: false,
                manual_attention_required: true,
                can_resume: true,
                halt_reason: 'Capture loop paused before reaching target total lines.',
                recommended_action: 'Resume or abort',
                total_frames: 1,
                regressed_frames_count: 0,
              }
            : {
                status: state.detachedState ? 'ABORTED' : 'IDLE',
                loop_running: isG3,
                headless_status: 'IDLE',
                orchestration_status: 'IDLE',
                frontier_line: state.detachedState ? 0 : 25,
                next_expected_top_line: state.detachedState ? 1 : 26,
                target_total_lines: state.detachedState ? 0 : 500,
                completion_percent: 0,
                is_complete: false,
                manual_attention_required: false,
                can_resume: !state.detachedState,
                halt_reason: '',
                recommended_action: '',
                total_frames: state.detachedState ? 0 : 1,
                regressed_frames_count: 0,
              },
          dag: {
            current_active_node: isG1 ? 'part_metadata_scan' : isG3 ? 'frame_acquire' : null,
            groups: {
              markdown_file_change: {
                status: isG1 ? 'active' : 'completed',
                bundle_map_summary: {
                  bundle_id: 'bundle_dixui_impact',
                  bundle_name: 'DIXUI_impact',
                  map_file_name: 'DIXUI_impact_map.md',
                  total_project_files: 435,
                },
              },
              bundle_map_acquisition: { status: isG1 ? 'active' : 'completed' },
              part_initialization: { status: 'idle' },
              part_capture_alignment: { status: isG3 ? 'active' : 'idle' },
              part_ocr_reproduction: { status: 'idle' },
              post_capture_analyzer: { status: 'idle' },
              troubleshooting: { status: 'idle' },
            },
            nodes: {
              markdown_file_change: { status: isG1 ? 'completed' : 'idle', is_active: false },
              part_metadata_scan: { status: isG1 ? 'active' : 'idle', is_active: isG1 },
              map_position_verify: { status: 'idle', is_active: false },
              part_directory_structure: {
                status: 'completed',
                is_active: false,
                parts_directory_structure: [
                  { bundle_id: 'bundle_dixui_impact', project_id: 'proj_dixui_1', part_number: 1, dir_file_count: 1, file_ranges: [{ path: 'DIXUI/src/index.ts', start_line: 3, end_line: 23 }] },
                ],
              },
              part_codescan_index: { status: 'completed', is_active: false },
              frame_acquire: { status: isG3 ? 'active' : 'idle', is_active: isG3 },
            },
            edges: [],
          },
        },
      });
    }
    if (path.match(/^\/api\/dag\/groups\/[^/]+\/stop$/) && method === 'POST') {
      const gid = decodeURIComponent(path.split('/')[4]);
      state.stopGroupCalls.push(gid);
      if (gid === 'bundle_map_acquisition' || gid === 'G1') {
        state.runningGroups = state.runningGroups.filter((g) => g !== 'bundle_map_acquisition');
        state.runningGroupCodes = state.runningGroupCodes.filter((c) => c !== 'G1');
      } else if (gid === 'part_capture_alignment' || gid === 'G3') {
        state.runningGroups = state.runningGroups.filter((g) => g !== 'part_capture_alignment');
        state.runningGroupCodes = state.runningGroupCodes.filter((c) => c !== 'G3');
      }
      return route.fulfill({
        json: {
          status: 'stopped',
          group_id: gid,
          running_groups: [...state.runningGroups],
          running_group_codes: [...state.runningGroupCodes],
          is_any_dag_running: state.runningGroups.length > 0,
        },
      });
    }
    if (path === '/api/dag/stop-all' && method === 'POST') {
      state.stopAllCalls += 1;
      state.runningGroups = [];
      state.runningGroupCodes = [];
      return route.fulfill({
        json: { status: 'stopped', running_groups: [], running_group_codes: [], is_any_dag_running: false },
      });
    }
    if (path === '/api/dag/abort-scan' && method === 'POST') {
      const body = req.postDataJSON() || {};
      state.abortScanCalls.push(body);
      state.runningGroups = [];
      state.runningGroupCodes = [];
      state.haltedState = false;
      if (body.detach_project) state.detachedState = true;
      return route.fulfill({
        json: {
          status: 'aborted',
          detached: Boolean(body.detach_project),
          active_project: body.detach_project ? null : sessionProjects[0],
          projects: body.detach_project ? sessionProjects.map((p) => ({ ...p, is_active: 0 })) : sessionProjects,
          running_groups: [],
          running_group_codes: [],
          is_any_dag_running: false,
        },
      });
    }
    if (path === '/api/dag/loop/start' && method === 'POST') {
      const body = req.postDataJSON() || {};
      state.loopStartCalls.push(body);
      state.runningGroups = ['part_capture_alignment'];
      state.runningGroupCodes = ['G3'];
      state.haltedState = false;
      return route.fulfill({ json: { status: 'started' } });
    }
    if (path === '/api/dag/multipart/status') {
      return route.fulfill({
        json: {
          status: 'success',
          multipart_state: state.staleMultipartForOtherBundle
            ? {
                auto_chain_enabled: true,
                is_multipart: false,
                bundle_id: null,
                base_prefix: '',
                folder_name: '',
                map_file_name: 'CommonUi_develop_map.md',
                bundle_map_summary: {
                  bundle_id: 'bundle_commonui_develop',
                  bundle_name: 'CommonUI_develop',
                  map_file_name: 'CommonUi_develop_map.md',
                },
                predetermined_parts: [],
              }
            : {
                auto_chain_enabled: true,
                is_multipart: true,
                bundle_id: 'bundle_dixui_impact',
                base_prefix: 'DIXUI_impact',
                folder_name: 'DIXUI_impact',
                map_file_name: 'DIXUI_impact_map.md',
                predetermined_parts: [{ part_number: 1, file_name: 'DIXUI_impact_part1.md', base_prefix: 'DIXUI_impact' }],
              },
        },
      });
    }
    if (path === '/api/telemetry') {
      return route.fulfill({
        json: {
          telemetry: { phase: state.runningGroups.length > 0 ? 'DAG_RUNNING' : 'IDLE', current_top_line: 1, current_bottom_line: 25, target_total_lines: 500 },
          capture_loop_running: state.runningGroupCodes.includes('G3'),
          running_groups: [...state.runningGroups],
          running_group_codes: [...state.runningGroupCodes],
          is_any_dag_running: state.runningGroups.length > 0,
        },
      });
    }
    if (path === '/api/document') {
      return route.fulfill({ json: { total_lines: 25, issue_count: 0, min_line: 1, max_line: 25, lines: [] } });
    }
    if (path === '/api/frames') {
      return route.fulfill({ json: { frames: [] } });
    }
    if (path === '/api/device' || path === '/api/device/info') {
      return route.fulfill({ json: { connected: true, active_model: 'pixel_8', pixel_8_available: true, devices: [] } });
    }
    if (path === '/api/config') {
      return route.fulfill({ json: { has_api_key: true, auto_enter_pin: true } });
    }
    if (path === '/api/pipeline/mode') {
      return route.fulfill({ json: { pipeline_mode: 'local', mode: 'local', ocr_engine: 'minicpm' } });
    }
    return route.fulfill({ json: { status: 'ok' } });
  });
}

test.describe('Per-group Stop, Unified Stop CTA, Chevron Persistence, Cross-Bundle Map Isolation & Multi-Session Concurrency', () => {
  test('per-group Stop buttons and unified top-right Stop CTA control running DAG groups', async ({ page }) => {
    const mockState = {
      runningGroups: ['bundle_map_acquisition', 'part_capture_alignment'],
      runningGroupCodes: ['G1', 'G3'],
      stopGroupCalls: [] as string[],
      stopAllCalls: 0,
      abortScanCalls: [] as Array<{ detach_project?: boolean }>,
      loopStartCalls: [] as Array<{ force_fresh_run?: boolean; resume_from_line?: number }>,
      autoCreateCalls: [] as Array<{ abort_active_scan?: boolean; strict_new_project?: boolean }>,
      sessions: [],
      sessionHeadersSeen: new Set<string>(),
      activeProjectBySession: {} as Record<string, string>,
    };
    await installStudioMocks(page, mockState);
    await page.goto('/');

    // Both G1 and G3 show individual Stop buttons; top-right button flips to red "Stop"
    const g1Stop = page.getByTestId('dag-group-stop-btn-G1');
    const g3Stop = page.getByTestId('dag-group-stop-btn-G3');
    const topCta = page.getByTestId('primary-pipeline-cta-btn');

    await expect(g1Stop).toBeVisible();
    await expect(g3Stop).toBeVisible();
    await expect(topCta).toHaveText('Stop');
    await expect(topCta).toHaveClass(/stop/);

    // Clicking G1 Stop stops ONLY G1 while G3 stays running and top CTA stays Stop
    await g1Stop.click();
    await expect.poll(() => mockState.stopGroupCalls).toContain('bundle_map_acquisition');
    await expect(page.getByTestId('dag-group-run-btn-G1')).toBeVisible();
    await expect(g3Stop).toBeVisible();
    await expect(topCta).toHaveText('Stop');

    // Clicking top-right Stop calls /api/dag/stop-all and reverts all buttons back to Run/Resume
    await topCta.click();
    await expect.poll(() => mockState.stopAllCalls).toBeGreaterThanOrEqual(1);
    await expect(page.getByTestId('dag-group-run-btn-G3')).toBeVisible();
    await expect(topCta).not.toHaveText('Stop');
  });

  test('collapsing bundle and part chevrons stays collapsed across polls and prevents cross-bundle map bleed', async ({ page }) => {
    const mockState = {
      runningGroups: [] as string[],
      runningGroupCodes: [] as string[],
      stopGroupCalls: [] as string[],
      stopAllCalls: 0,
      abortScanCalls: [] as Array<{ detach_project?: boolean }>,
      loopStartCalls: [] as Array<{ force_fresh_run?: boolean; resume_from_line?: number }>,
      autoCreateCalls: [] as Array<{ abort_active_scan?: boolean; strict_new_project?: boolean }>,
      sessions: [],
      sessionHeadersSeen: new Set<string>(),
      activeProjectBySession: {} as Record<string, string>,
      staleMultipartForOtherBundle: true,
    };
    await installStudioMocks(page, mockState);
    await page.goto('/');

    // Open left Projects sidebar if collapsed into the narrow rail
    const expandRailBtn = page.getByRole('button', { name: 'Expand Projects Left Sidebar' });
    await expandRailBtn.waitFor({ state: 'visible', timeout: 5000 }).catch(() => {});
    if (await expandRailBtn.isVisible().catch(() => false)) {
      await expandRailBtn.click();
    }

    const dixuiCard = page.locator('[data-testid="project-bundle-card"][data-bundle-id="bundle_dixui_impact"]');
    const insCard = page.locator('[data-testid="project-bundle-card"][data-bundle-id="bundle_insuranceapp_impact"]');
    await expect(dixuiCard).toBeVisible();
    await expect(insCard).toBeVisible();

    // Ensure DIXUI map card shows DIXUI_impact_map.md, NEVER CommonUi_develop_map.md
    if (!(await dixuiCard.getByTestId('bundle-map-card').isVisible())) {
      await dixuiCard.getByTestId('bundle-toggle-parts-btn').click();
    }
    await expect(dixuiCard.getByTestId('bundle-map-card')).toContainText('DIXUI_impact_map.md');
    await expect(dixuiCard.getByTestId('bundle-map-card')).not.toContainText('CommonUi_develop_map.md');

    // Collapse DIXUI bundle chevron -> MUST remain collapsed across polls AND when selecting InsuranceApp!
    await dixuiCard.getByTestId('bundle-toggle-parts-btn').click();
    await expect(dixuiCard.getByTestId('bundle-part-card')).toHaveCount(0);
    await page.waitForTimeout(2200);
    await expect(dixuiCard.getByTestId('bundle-part-card')).toHaveCount(0);

    // Select a different project (InsuranceApp) -> DIXUI MUST STILL stay collapsed!
    await insCard.getByTestId('bundle-toggle-parts-btn').click();
    await insCard.getByTestId('bundle-part-card').first().click();
    await page.waitForTimeout(1600);
    await expect(dixuiCard.getByTestId('bundle-part-card')).toHaveCount(0);

    // Expand DIXUI then collapse its Part 1 files chevron -> MUST stay collapsed across polls
    await dixuiCard.getByTestId('bundle-toggle-parts-btn').click();
    const part1Chevron = dixuiCard.locator('[data-testid="part-files-chevron"][data-part-number="1"]');
    await expect(part1Chevron).toBeVisible();
    if ((await part1Chevron.getAttribute('data-expanded')) !== 'true') {
      await part1Chevron.click();
    }
    await expect(part1Chevron).toHaveAttribute('data-expanded', 'true');
    await part1Chevron.click();
    await expect(part1Chevron).toHaveAttribute('data-expanded', 'false');
    await page.waitForTimeout(1800);
    await expect(part1Chevron).toHaveAttribute('data-expanded', 'false');
  });

  test('two browser windows get unique session IDs and Session Manager supports create, switch, and terminate', async ({ context }) => {
    const mockState = {
      runningGroups: [] as string[],
      runningGroupCodes: [] as string[],
      stopGroupCalls: [] as string[],
      stopAllCalls: 0,
      abortScanCalls: [] as Array<{ detach_project?: boolean }>,
      loopStartCalls: [] as Array<{ force_fresh_run?: boolean; resume_from_line?: number }>,
      autoCreateCalls: [] as Array<{ abort_active_scan?: boolean; strict_new_project?: boolean }>,
      sessions: [],
      sessionHeadersSeen: new Set<string>(),
      activeProjectBySession: {} as Record<string, string>,
    };

    const page1 = await context.newPage();
    const page2 = await context.newPage();
    await installStudioMocks(page1, mockState);
    await installStudioMocks(page2, mockState);

    await page1.goto('/');
    await page2.goto('/');

    await expect(page1.getByTestId('session-manager-btn')).toBeVisible();
    await expect(page2.getByTestId('session-manager-btn')).toBeVisible();

    // Two distinct windows must generate two distinct X-Small-Fling-Session IDs!
    await expect.poll(() => mockState.sessionHeadersSeen.size).toBeGreaterThanOrEqual(2);

    // Open Session Manager popover on page1, create a new session, verify switch & terminate
    await page1.getByTestId('session-manager-btn').click();
    const popover = page1.getByTestId('session-manager-popover');
    await expect(popover).toBeVisible();

    const beforeCount = mockState.sessions.length;
    await page1.getByTestId('new-session-btn').click();
    await expect.poll(() => mockState.sessions.length).toBeGreaterThan(beforeCount);

    // Re-open popover and terminate the newly created session
    await page1.getByTestId('session-manager-btn').click();
    const createdSess = mockState.sessions[mockState.sessions.length - 1];
    await expect(page1.getByTestId(`session-row-${createdSess.session_id}`)).toBeVisible();
    await page1.getByTestId(`terminate-session-btn-${createdSess.session_id}`).click();
    await expect.poll(() => mockState.sessions.some((s) => s.session_id === createdSess.session_id)).toBe(false);

    await page1.close();
    await page2.close();
  });

  test('provides Abort Scan button, Resume/Run/Stop toggle, and safe isolated + New launch', async ({ page }) => {
    const mockState = {
      runningGroups: [] as string[],
      runningGroupCodes: [] as string[],
      stopGroupCalls: [] as string[],
      stopAllCalls: 0,
      abortScanCalls: [] as Array<{ detach_project?: boolean }>,
      loopStartCalls: [] as Array<{ force_fresh_run?: boolean; resume_from_line?: number }>,
      autoCreateCalls: [] as Array<{ abort_active_scan?: boolean; strict_new_project?: boolean }>,
      haltedState: true,
      detachedState: false,
      sessions: [],
      sessionHeadersSeen: new Set<string>(),
      activeProjectBySession: {} as Record<string, string>,
    };
    await installStudioMocks(page, mockState);
    await page.goto('/');

    // 1. Halted scan shows LOOP HALTED banner with Abort Scan button, navbar Abort button, and Resume/Run toggle
    await expect(page.getByTestId('loop-attention-banner')).toBeVisible();
    await expect(page.getByTestId('abort-scan-banner-btn')).toBeVisible();
    await expect(page.getByTestId('navbar-abort-scan-btn')).toBeVisible();
    await expect(page.getByTestId('pipeline-mode-toggle')).toBeVisible();

    const topCta = page.getByTestId('primary-pipeline-cta-btn');
    await expect(topCta).toContainText('Resume');

    // 2. Toggle between Resume -> Run -> Stop
    await page.getByTestId('pipeline-mode-run-btn').click();
    await expect(topCta).toHaveText('Run Pipeline');
    await page.getByTestId('pipeline-mode-resume-btn').click();
    await expect(topCta).toContainText('Resume');

    // Switch back to Run and start -> flips to Stop, sends force_fresh_run: true
    await page.getByTestId('pipeline-mode-run-btn').click();
    await topCta.click();
    await expect.poll(() => mockState.loopStartCalls.length).toBeGreaterThanOrEqual(1);
    expect(mockState.loopStartCalls[0].force_fresh_run).toBe(true);
    await expect(topCta).toHaveText('Stop');

    // Click Stop -> stops all running DAG groups
    await topCta.click();
    await expect.poll(() => mockState.stopAllCalls).toBeGreaterThanOrEqual(1);

    // 3. Re-enable halted banner and click Abort Scan -> calls /api/dag/abort-scan & dismisses banner
    mockState.haltedState = true;
    await expect(page.getByTestId('abort-scan-banner-btn')).toBeVisible();
    await page.getByTestId('abort-scan-banner-btn').click();
    await expect.poll(() => mockState.abortScanCalls.length).toBeGreaterThanOrEqual(1);
    expect(mockState.abortScanCalls[0].detach_project).toBe(true);
    await expect(page.getByTestId('loop-attention-banner')).toHaveCount(0);

    // 4. Clicking + New sends strict_new_project=true & abort_active_scan=true
    const expandRailBtn = page.getByRole('button', { name: 'Expand Projects Left Sidebar' });
    if (await expandRailBtn.isVisible().catch(() => false)) {
      await expandRailBtn.click();
    }
    await page.getByTestId('sidebar-new-project-btn').click();
    await expect.poll(() => mockState.autoCreateCalls.length).toBeGreaterThanOrEqual(1);
    expect(mockState.autoCreateCalls[0].strict_new_project).toBe(true);
    expect(mockState.autoCreateCalls[0].abort_active_scan).toBe(true);
  });
});
