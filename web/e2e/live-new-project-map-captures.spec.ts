import { test, expect, type Route } from '@playwright/test';

const TINY_PNG_B64 =
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==';
const TINY_PNG_BUF = Buffer.from(TINY_PNG_B64, 'base64');

test.describe('New Project + Live Bundle Detection & Map Image Display', () => {
  test('displays newly detected project and live _map.md captured images during G1 scan', async ({ page }) => {
    const state = {
      projects: [] as any[],
      activeProjectId: null as string | null,
      bundleMaps: {} as Record<string, any>,
      mapFrames: [] as any[],
      g1Running: false,
      multipartState: {
        auto_chain_enabled: true,
        is_multipart: false,
        bundle_id: '',
        base_prefix: '',
        folder_name: '',
        map_file_name: '',
        current_part: null as number | null,
        total_parts: null as number | null,
        available_parts: [] as number[],
        predetermined_parts: [] as any[],
        exported_parts: [] as any[],
      },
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
                active_project_id: state.activeProjectId,
                active_project_name: activeProj?.name || null,
                running_groups: state.g1Running ? ['bundle_map_acquisition'] : [],
                running_group_codes: state.g1Running ? ['G1'] : [],
                is_any_dag_running: state.g1Running,
              },
            ],
          }),
        });
      }
      if (path === '/api/projects' && method === 'GET') {
        return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(state.projects) });
      }
      if (path === '/api/projects/active' && method === 'GET') {
        return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(activeProj) });
      }
      if (path === '/api/projects/bundle-maps' && method === 'GET') {
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({ status: 'ok', bundle_maps: state.bundleMaps }),
        });
      }
      if (path === '/api/projects/bundle/bundle_commonui_develop/map' && method === 'GET') {
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            status: 'ok',
            found: state.mapFrames.length > 0,
            bundle_id: 'bundle_commonui_develop',
            bundle_name: 'CommonUI_develop',
            map_file_name: 'CommonUI_develop_map.md',
            map_files: ['CommonUI_develop_map.md'],
            parse_mode: 'capturing_live',
            map_eof_total_lines: 21781,
            live_capturing: state.g1Running,
            totals: {
              total_parts: 9,
              total_project_files: 0,
              total_lines: 0,
              total_chars: 0,
              total_size_bytes: 0,
              total_size_kb: 0,
              map_frames_captured: state.mapFrames.length,
              stitched_lines_count: 0,
            },
            map_frames: state.mapFrames,
            ocr_map_lines: [],
            stitched_markdown: '',
            recreated_map_json: {},
            parts: [],
          }),
        });
      }
      if (path === '/api/projects/auto-create-and-run' && method === 'POST') {
        // Simulate immediate bundle detection creating the project & starting live _map.md capture!
        const newProj = {
          id: 'proj_commonui_p1',
          name: 'CommonUI_develop_part1',
          description: 'Multi-Part Bundle Part 1/9 (CommonUI_develop_part1.md)',
          bundle_id: 'bundle_commonui_develop',
          bundle_name: 'CommonUI_develop',
          part_number: 1,
          total_parts: 9,
          part_file_name: 'CommonUI_develop_part1.md',
          is_active: 1,
          status: 'active',
          frame_count: 0,
          line_count: 0,
          target_total_lines: 0,
          created_at: '2026-12-25T09:10:00',
          updated_at: '2026-12-25T09:10:00',
        };
        state.projects = [newProj];
        state.activeProjectId = newProj.id;
        state.g1Running = true;
        state.mapFrames = [
          {
            page_index: 1,
            frame_id: 'p0_map_commonui_develop_map_md_pg1',
            filename: 'p0_map_commonui_develop_map_md_pg1.png',
            file_size: 120000,
            top_line: 1,
            bottom_line: 24,
            lines_count: 24,
            captured_at: '2026-12-25T09:10:02',
            exists: true,
            image_url: '/api/frames/p0_map_commonui_develop_map_md_pg1/image',
            thumbnail_url: '/api/frames/p0_map_commonui_develop_map_md_pg1/thumbnail?w=384&h=216&q=80&fmt=webp&v=1',
          },
          {
            page_index: 2,
            frame_id: 'p0_map_commonui_develop_map_md_pg2',
            filename: 'p0_map_commonui_develop_map_md_pg2.png',
            file_size: 122000,
            top_line: 25,
            bottom_line: 48,
            lines_count: 24,
            captured_at: '2026-12-25T09:10:04',
            exists: true,
            image_url: '/api/frames/p0_map_commonui_develop_map_md_pg2/image',
            thumbnail_url: '/api/frames/p0_map_commonui_develop_map_md_pg2/thumbnail?w=384&h=216&q=80&fmt=webp&v=2',
          },
        ];
        state.bundleMaps['bundle_commonui_develop'] = {
          bundle_id: 'bundle_commonui_develop',
          bundle_name: 'CommonUI_develop',
          map_file_name: 'CommonUI_develop_map.md',
          map_frames_captured: 2,
          map_eof_total_lines: 21781,
          live_capturing: true,
          has_map_frames: true,
          total_parts: 9,
          total_project_files: 0,
          total_lines: 0,
        };
        state.multipartState = {
          ...state.multipartState,
          is_multipart: true,
          bundle_id: 'bundle_commonui_develop',
          base_prefix: 'CommonUI_develop',
          folder_name: 'CommonUI_develop',
          map_file_name: 'CommonUI_develop_map.md',
          current_part: 1,
          total_parts: 9,
          available_parts: [1, 2, 3, 4, 5, 6, 7, 8, 9],
          predetermined_parts: [
            { part_number: 1, total_parts: 9, file_name: 'CommonUI_develop_part1.md', base_prefix: 'CommonUI_develop' },
          ],
        };
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            status: 'started',
            pipeline: 'auto_new_project_full_dag',
            running: true,
            message: 'Started G1 map capture for CommonUI_develop',
          }),
        });
      }
      if (path.startsWith('/api/frames/') && (path.endsWith('/thumbnail') || path.endsWith('/image'))) {
        return route.fulfill({ status: 200, contentType: 'image/png', body: TINY_PNG_BUF });
      }
      if (path === '/api/frames' && method === 'GET') {
        // Part 1 still has 0 SQLite part frames during G1 _map.md capture!
        return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([]) });
      }
      if (path.startsWith('/api/document')) {
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({ total_lines: 0, issue_count: 0, min_line: 0, max_line: 0, lines: [] }),
        });
      }
      if (path === '/api/dag/multipart/status') {
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({ status: 'success', multipart_state: state.multipartState }),
        });
      }
      if (path === '/api/dag/status' || path === '/api/dag/catalog') {
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            status: 'success',
            p0_running: state.g1Running,
            auto_pipeline_running: state.g1Running,
            is_any_dag_running: state.g1Running,
            capture_loop_running: false,
            running_groups: state.g1Running ? ['bundle_map_acquisition'] : [],
            running_group_codes: state.g1Running ? ['G1'] : [],
            dag: {
              groups: {
                markdown_file_change: {
                  status: state.g1Running ? 'active' : 'idle',
                  progress: state.g1Running
                    ? { percent: 18, stage: "[0b Map Capture] Capturing 'CommonUI_develop_map.md' Pg 2 (Ln 48/21,781)...", status: 'running' }
                    : null,
                },
                bundle_map_acquisition: { status: state.g1Running ? 'active' : 'idle' },
              },
              nodes: {
                part_metadata_scan: {
                  status: state.g1Running ? 'active' : 'idle',
                  is_active: state.g1Running,
                  map_file_name: state.g1Running ? 'CommonUI_develop_map.md' : '',
                  map_frames_captured: state.mapFrames.length,
                },
              },
            },
          }),
        });
      }
      if (path === '/api/telemetry') {
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            capture_loop_running: false,
            telemetry: {
              current_top_line: state.g1Running ? 25 : 0,
              current_bottom_line: state.g1Running ? 48 : 0,
              current_page: state.mapFrames.length,
              status_message: state.g1Running ? 'Capturing CommonUI_develop_map.md' : 'Ready',
            },
          }),
        });
      }
      if (path === '/api/device/info') {
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            status: 'ok',
            connected: true,
            active_serial: 'PIXEL8_TEST',
            active_model: 'Pixel 8 Pro',
            device_model: 'pixel_8',
            pixel_8_available: true,
            devices: [{ serial: 'PIXEL8_TEST', model: 'pixel_8', displayName: 'Pixel 8', state: 'device' }],
            displays: { desktop: true, phone: true },
          }),
        });
      }
      if (path === '/api/device/alignment') {
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            is_aligned: true,
            status: 'aligned',
            file_name: state.g1Running ? 'CommonUI_develop_map.md' : '',
            first_line_number: state.g1Running ? 25 : 0,
            last_line_number: state.g1Running ? 48 : 0,
            boxes: {},
            classifiers: { issues: [], has_issues: false, issue_count: 0 },
          }),
        });
      }
      if (path === '/api/device/desktop-mode') {
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({ status: 'ok', desktop_mode_enabled: true, desktop_keyboard_prohibited: true }),
        });
      }
      if (path === '/api/device/stream' || path === '/api/device/screen') {
        return route.fulfill({ status: 200, contentType: 'image/png', body: TINY_PNG_BUF });
      }
      if (path === '/api/config') {
        return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ api_key_configured: false, auto_enter_pin: true }) });
      }
      if (path === '/api/pipeline/mode') {
        return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ pipeline_mode: 'local' }) });
      }
      if (path === '/api/recapture-queue') {
        return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([]) });
      }
      if (path === '/api/dag/config/headless-mode') {
        return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ headless_mode: false }) });
      }
      if (path === '/api/dag/headless/telemetry') {
        return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ telemetry: null }) });
      }
      return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ status: 'ok' }) });
    });

    await page.goto('/');
    await expect(page.getByTestId('matrix-capture-studio')).toBeVisible();

    // Close Device Studio modal if auto-opened on mock displays
    const closeDeviceStudioBtn = page.getByRole('button', { name: 'Close Device Studio' });
    if (await closeDeviceStudioBtn.isVisible().catch(() => false)) {
      await closeDeviceStudioBtn.click();
    }

    // Expand left sidebar and verify empty initial state
    const expandRailBtn = page.getByRole('button', { name: 'Expand Projects Left Sidebar' });
    await expandRailBtn.waitFor({ state: 'visible', timeout: 4000 }).catch(() => {});
    if (await expandRailBtn.isVisible().catch(() => false)) {
      await expandRailBtn.click();
    }
    await expect(page.getByTestId('projects-slideout-sidebar')).toBeVisible();
    await expect(page.getByText('PROJECTS (0)')).toBeVisible();

    // Click "+ New"
    await page.getByTestId('sidebar-new-project-btn').click();

    // 1. Project MUST appear immediately in the left sidebar during the G1 scan!
    await expect(page.getByText('PROJECTS (1)')).toBeVisible({ timeout: 8000 });
    await expect(page.getByTestId('project-bundle-card')).toContainText('CommonUI_develop');

    // 2. Live captured `_map.md` images MUST appear immediately in the Capture Workspace frames panel!
    await expect(page.getByTestId('live-map-frames-header')).toContainText('Map Captures (2)', { timeout: 8000 });
    await expect(page.locator('#frame-card-p0_map_commonui_develop_map_md_pg1')).toBeVisible();
    await expect(page.locator('#frame-card-p0_map_commonui_develop_map_md_pg2')).toBeVisible();

    // 3. Clicking a live map frame opens it in Single Frame view with its captured image!
    await page.locator('#frame-card-p0_map_commonui_develop_map_md_pg2').click();
    await expect(page.getByText('SELECTED: Pg 2 / 2')).toBeVisible();
    await expect(page.locator('img[alt="p0_map_commonui_develop_map_md_pg2"][src*="/thumbnail"]')).toBeVisible();
    await expect(page.locator('img[alt="p0_map_commonui_develop_map_md_pg2"][src*="/image"]')).toBeVisible();

    // 4. Clicking "Map Inspector" opens the full 3-pane Bundle Map Inspector with the live captures
    await page.getByTestId('open-live-map-inspector-btn').click();
    await expect(page.getByTestId('bundle-map-inspector-workspace')).toBeVisible();
    await expect(page.getByTestId('bundle-map-inspector-title')).toHaveText('CommonUI_develop_map.md');
  });
});
