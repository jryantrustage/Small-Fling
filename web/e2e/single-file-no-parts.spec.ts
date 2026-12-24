import { test, expect, type Page, type Route } from '@playwright/test';

interface MockProject {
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
  declared_lines?: number;
  declared_files_in_part?: number;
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

const EXISTING_INSURANCE_PROJECT: MockProject = {
  id: 'proj_ins_part8',
  name: 'InsuranceApp_impact_part8',
  bundle_id: 'bundle_insuranceapp_impact',
  bundle_name: 'InsuranceApp_impact',
  part_number: 8,
  total_parts: 8,
  part_file_name: 'InsuranceApp_impact_part8.md',
  is_active: 1,
  status: 'active',
  frame_count: 0,
  line_count: 0,
  target_total_lines: 934,
  declared_lines: 934,
  declared_files_in_part: 16,
  codescan_index: [],
};

const SINGLE_FILE_PROMPTS_PROJECT: MockProject = {
  id: 'proj_prompts_single',
  name: 'prompts',
  bundle_id: 'bundle_prompts',
  bundle_name: 'prompts',
  part_number: 1,
  total_parts: 1,
  part_file_name: 'prompts.md',
  is_active: 1,
  status: 'active',
  frame_count: 0,
  line_count: 0,
  target_total_lines: 56,
  declared_lines: 34,
  declared_files_in_part: 3,
  codescan_index: [
    {
      file_number: 1,
      path: 'prompts/system_prompt.md',
      normalized_path: 'prompts/system_prompt.md',
      type: '.md',
      lines: 18,
      chars: 320,
      size: 320,
      start_line: 3,
      end_line: 24,
      verification_status: 'pending',
    },
    {
      file_number: 2,
      path: 'prompts/code_review.md',
      normalized_path: 'prompts/code_review.md',
      type: '.md',
      lines: 12,
      chars: 240,
      size: 240,
      start_line: 28,
      end_line: 43,
      verification_status: 'pending',
    },
    {
      file_number: 3,
      path: 'README.md',
      normalized_path: 'README.md',
      type: '.md',
      lines: 4,
      chars: 95,
      size: 95,
      start_line: 47,
      end_line: 54,
      verification_status: 'pending',
    },
  ],
};

async function installSingleFileMocks(page: Page, state: {
  projects: MockProject[];
  activeProjectId: string | null;
  bundleMaps: Record<string, any>;
  autoCreatePayloads: any[];
  g1RunPayloads: Array<{ group: string; body: any }>;
  loopStartPayloads: any[];
}) {
  const createPromptsProjectFromMap = () => {
    // Ensure pre-existing InsuranceApp project is NEVER mutated
    state.projects = [
      { ...SINGLE_FILE_PROMPTS_PROJECT, is_active: 1 },
      ...state.projects
        .filter((p) => p.id !== SINGLE_FILE_PROMPTS_PROJECT.id)
        .map((p) => ({ ...p, is_active: 0 })),
    ];
    state.activeProjectId = SINGLE_FILE_PROMPTS_PROJECT.id;
    state.bundleMaps['bundle_prompts'] = {
      bundle_id: 'bundle_prompts',
      bundle_name: 'prompts',
      map_file_name: 'prompts_map.md',
      map_size_kb: 2.9,
      map_size_bytes: 2998,
      map_frames_captured: 1,
      total_parts: 1,
      total_project_files: 3,
      total_lines: 34,
      total_chars: 655,
      parse_mode: 'strict_json',
      stop_gate_triggered: true,
    };
  };

  await page.route('**/api/**', async (route: Route) => {
    const req = route.request();
    const url = new URL(req.url());
    const path = url.pathname;
    const method = req.method();
    const activeProj = state.activeProjectId
      ? state.projects.find((p) => p.id === state.activeProjectId) || null
      : null;

    if (path === '/api/health') {
      return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ status: 'ok' }) });
    }
    if (path === '/api/sessions' && method === 'GET') {
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          status: 'success',
          current_session_id: 'default',
          sessions: [
            {
              session_id: 'default',
              name: 'Primary Session',
              is_default: true,
              is_current: true,
              active_project_id: state.activeProjectId,
              active_project_name: activeProj?.name || '',
              device_model: 'pixel_8',
              device_serial: 'MOCK_PIXEL8',
              ws_connections: 1,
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
            },
          ],
        }),
      });
    }
    if (path === '/api/projects' && method === 'GET') {
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(
          state.projects.map((p) => ({
            ...p,
            is_active: p.id === state.activeProjectId ? 1 : 0,
          }))
        ),
      });
    }
    if (path === '/api/projects/auto-create-and-run' && method === 'POST') {
      const body = req.postDataJSON() || {};
      state.autoCreatePayloads.push(body);
      createPromptsProjectFromMap();
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          status: 'started',
          pipeline: 'auto_new_project_full_dag',
          running: true,
          project: state.projects.find((p) => p.id === SINGLE_FILE_PROMPTS_PROJECT.id),
          projects: state.projects,
          message: 'Created single-file project prompts from prompts_map.md',
        }),
      });
    }
    const gRunMatch = path.match(/^\/api\/dag\/groups\/([^/]+)\/run$/);
    if (gRunMatch && method === 'POST') {
      const grp = decodeURIComponent(gRunMatch[1]);
      const body = req.postDataJSON() || {};
      state.g1RunPayloads.push({ group: grp, body });
      if (grp === 'markdown_file_change' || grp === 'bundle_map_acquisition') {
        createPromptsProjectFromMap();
      }
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          status: 'success',
          group: grp,
          project: state.projects.find((p) => p.id === SINGLE_FILE_PROMPTS_PROJECT.id),
          projects: state.projects,
          predetermined_parts: [
            { part_number: 1, total_parts: 1, file_name: 'prompts.md', base_prefix: 'prompts', files_in_part: 3 },
          ],
          multipart_state: {
            is_multipart: false,
            bundle_id: 'bundle_prompts',
            base_prefix: 'prompts',
            folder_name: 'Analyzer_12-23-05',
            map_file_name: 'prompts_map.md',
            current_part: 1,
            total_parts: 1,
            available_parts: [1],
            predetermined_parts: [
              { part_number: 1, total_parts: 1, file_name: 'prompts.md', base_prefix: 'prompts', files_in_part: 3 },
            ],
          },
        }),
      });
    }
    if (path === '/api/dag/loop/start' && method === 'POST') {
      const body = req.postDataJSON() || {};
      state.loopStartPayloads.push(body);
      createPromptsProjectFromMap();
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          status: 'started',
          pipeline: 'auto_new_project_full_dag',
          running: true,
        }),
      });
    }
    if (path === '/api/bundle-maps' && method === 'GET') {
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ status: 'success', summaries: state.bundleMaps }),
      });
    }
    if (path.startsWith('/api/bundle-maps/') && method === 'GET') {
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          status: 'success',
          bundle_id: 'bundle_prompts',
          bundle_name: 'prompts',
          map_file_name: 'prompts_map.md',
          map_frames: [],
          ocr_map_lines: [],
          stitched_markdown: '# prompts (Bundle Map)',
          raw_schema: { projectName: 'prompts', totalParts: 1, totalProjectFiles: 3, parts: [] },
        }),
      });
    }
    if (path === '/api/dag/status' && method === 'GET') {
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          status: 'success',
          active_project: activeProj,
          capture_loop_running: false,
          p0_running: false,
          auto_pipeline_running: false,
          running_groups: [],
          running_group_codes: [],
          is_any_dag_running: false,
          dag: {
            groups: {
              bundle_map_acquisition: { id: 'bundle_map_acquisition', status: 'idle', nodes: ['markdown_file_change', 'part_metadata_scan', 'map_position_verify', 'part_directory_structure', 'part_codescan_index'] },
              part_initialization: { id: 'part_initialization', status: 'idle', nodes: ['init_end', 'reset_home'] },
              part_capture_alignment: { id: 'part_capture_alignment', status: 'idle', nodes: ['frame_acquire', 'part_gutter_align', 'part_wrap_align', 'arrow_down', 'verification_trigger'] },
              part_ocr_reproduction: { id: 'part_ocr_reproduction', status: 'idle', nodes: ['batch_frames_ocr', 'local_ai_ocr', 'frame_ocr', 'file_marker_detect', 'document_assemble'] },
              troubleshooting: { id: 'troubleshooting', status: 'idle', nodes: ['troubleshoot_recovery'] },
              post_capture_analyzer: { id: 'post_capture_analyzer', status: 'idle', nodes: ['markdown_tag_parser', 'ast_compiler_validator', 'sandbox_ide'] },
            },
            nodes: {
              markdown_file_change: { id: 'markdown_file_change', status: 'idle', map_file_name: state.bundleMaps['bundle_prompts'] ? 'prompts_map.md' : '' },
              part_metadata_scan: { id: 'part_metadata_scan', status: 'idle' },
              map_position_verify: { id: 'map_position_verify', status: 'idle' },
              part_directory_structure: { id: 'part_directory_structure', status: 'idle' },
              part_codescan_index: { id: 'part_codescan_index', status: 'idle' },
              init_end: { id: 'init_end', status: 'idle', total_lines: activeProj?.target_total_lines || 0 },
              reset_home: { id: 'reset_home', status: 'idle' },
              frame_acquire: { id: 'frame_acquire', status: 'idle' },
              part_gutter_align: { id: 'part_gutter_align', status: 'idle' },
              part_wrap_align: { id: 'part_wrap_align', status: 'idle' },
              arrow_down: { id: 'arrow_down', status: 'idle' },
              verification_trigger: { id: 'verification_trigger', status: 'idle' },
              batch_frames_ocr: { id: 'batch_frames_ocr', status: 'idle' },
              local_ai_ocr: { id: 'local_ai_ocr', status: 'idle' },
              frame_ocr: { id: 'frame_ocr', status: 'idle' },
              file_marker_detect: { id: 'file_marker_detect', status: 'idle' },
              document_assemble: { id: 'document_assemble', status: 'idle' },
              troubleshoot_recovery: { id: 'troubleshoot_recovery', status: 'idle' },
              markdown_tag_parser: { id: 'markdown_tag_parser', status: 'idle' },
              ast_compiler_validator: { id: 'ast_compiler_validator', status: 'idle' },
              sandbox_ide: { id: 'sandbox_ide', status: 'idle' },
            },
            edges: [],
          },
          loop_diagnosis: { status: 'ready', frontier_line: 0, next_expected_top_line: 1 },
          multipart_bundle: state.bundleMaps['bundle_prompts']
            ? {
                is_multipart: false,
                bundle_id: 'bundle_prompts',
                base_prefix: 'prompts',
                folder_name: 'Analyzer_12-23-05',
                map_file_name: 'prompts_map.md',
                current_part: 1,
                total_parts: 1,
                available_parts: [1],
                predetermined_parts: [{ part_number: 1, total_parts: 1, file_name: 'prompts.md', base_prefix: 'prompts', files_in_part: 3 }],
              }
            : {},
        }),
      });
    }
    if (path === '/api/frames') {
      return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([]) });
    }
    if (path === '/api/document') {
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ total_lines: 0, issue_count: 0, min_line: 0, max_line: 0, lines: [] }),
      });
    }
    if (path === '/api/telemetry') {
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ current_page: 1, current_top_line: 0, current_bottom_line: 0, target_total_lines: activeProj?.target_total_lines || 0, phase: 'READY' }),
      });
    }
    if (path === '/api/device/info') {
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ connected: true, active_serial: 'MOCK_PIXEL8', model: 'pixel_8', devices: [{ serial: 'MOCK_PIXEL8', model: 'pixel_8', status: 'device' }] }),
      });
    }
    if (path === '/api/device/alignment') {
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ aligned: false, file_name: '', is_folder_view: true, folder_name: 'Analyzer_12-23-05' }),
      });
    }
    return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ status: 'ok' }) });
  });
}

test.describe('Single-Markdown ("No Parts") triggers & sidebar hydration', () => {
  test('+ New, Bundle & Map Detect, G1 Play, and Run Pipeline all create single-file prompts project without binding unrelated active project', async ({ page }) => {
    const state = {
      projects: [{ ...EXISTING_INSURANCE_PROJECT }],
      activeProjectId: EXISTING_INSURANCE_PROJECT.id as string | null,
      bundleMaps: {} as Record<string, any>,
      autoCreatePayloads: [] as any[],
      g1RunPayloads: [] as Array<{ group: string; body: any }>,
      loopStartPayloads: [] as any[],
    };

    await installSingleFileMocks(page, state);
    await page.goto('/');
    await expect(page.getByTestId('matrix-capture-studio')).toBeVisible();

    // Expand left Projects sidebar if collapsed into the narrow rail
    const expandRailBtn = page.getByRole('button', { name: 'Expand Projects Left Sidebar' });
    await expandRailBtn.waitFor({ state: 'visible', timeout: 4000 }).catch(() => {});
    if (await expandRailBtn.isVisible().catch(() => false)) {
      await expandRailBtn.click();
    }

    // 1. Click "Bundle & Map Detect" while InsuranceApp_impact_part8 is active -> MUST NOT pass unrelated project_id!
    await page.getByTestId('scan-folder-bundle-btn').click();
    await expect.poll(() => state.g1RunPayloads.length).toBeGreaterThanOrEqual(1);
    const bdReq = state.g1RunPayloads[0];
    expect(bdReq.body.mode).toBe('scan_folder');
    expect(bdReq.body.project_id).toBeUndefined();

    // Single-file `prompts` project & its MAP prompts_map.md card + 3 embedded .md files should appear!
    const promptsBundleCard = page.locator('[data-testid="project-bundle-card"][data-bundle-id="bundle_prompts"]');
    await expect(promptsBundleCard).toBeVisible();
    const promptsChevron = promptsBundleCard.getByTestId('bundle-toggle-parts-btn').first();
    if (!(await promptsBundleCard.getByTestId('bundle-map-card').isVisible().catch(() => false))) {
      await promptsChevron.click();
    }
    await expect(promptsBundleCard.getByTestId('bundle-map-card')).toContainText('prompts_map.md');
    await expect(promptsBundleCard.getByTestId('bundle-part-card').first()).toContainText('prompts.md');

    // Expand `prompts.md` part card to confirm all 3 embedded `.md` files are listed!
    const partChevron = promptsBundleCard.getByTestId('part-files-chevron').first();
    if ((await partChevron.getAttribute('data-expanded')) !== 'true') {
      await partChevron.click();
    }
    await expect(promptsBundleCard.getByText('system_prompt.md')).toBeVisible();
    await expect(promptsBundleCard.getByText('code_review.md')).toBeVisible();
    await expect(promptsBundleCard.getByText('README.md')).toBeVisible();

    // 2. Click G1 Play button on top-right of G1 ribbon -> MUST NOT pass unrelated project_id!
    state.g1RunPayloads.length = 0;
    const g1PlayBtn = page.getByTestId('dag-group-run-btn-G1');
    await expect(g1PlayBtn).toBeVisible();
    await g1PlayBtn.click();
    await expect.poll(() => state.g1RunPayloads.length).toBeGreaterThanOrEqual(1);
    expect(state.g1RunPayloads[0].body.mode).toBe('scan_folder');
    expect(state.g1RunPayloads[0].body.project_id).toBeUndefined();

    // 3. Click "+ New" -> sends strict_new_project=true & abort_active_scan=true
    await page.getByTestId('sidebar-new-project-btn').click();
    await expect.poll(() => state.autoCreatePayloads.length).toBeGreaterThanOrEqual(1);
    expect(state.autoCreatePayloads[0].strict_new_project).toBe(true);
    expect(state.autoCreatePayloads[0].abort_active_scan).toBe(true);

    // Wait for the newly created single-file `prompts` project (target 56 lines) to finish hydrating in the navbar
    await expect(page.getByText('56', { exact: true }).first()).toBeVisible();
    await expect(page.getByTestId('sidebar-new-project-btn')).toBeEnabled();

    // 4. Click "Run Pipeline" -> triggers POST /api/dag/loop/start cleanly
    const runBtn = page.getByTestId('primary-pipeline-cta-btn');
    await expect(runBtn).toBeVisible();
    await expect(runBtn).toHaveText('Run Pipeline');
    await runBtn.click();
    await expect.poll(() => state.loopStartPayloads.length).toBeGreaterThanOrEqual(1);
  });
});
