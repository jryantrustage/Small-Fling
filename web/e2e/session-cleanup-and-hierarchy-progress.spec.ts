import { test, expect, type Route } from '@playwright/test';

const TINY_PNG_B64 =
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==';
const TINY_PNG_BUF = Buffer.from(TINY_PNG_B64, 'base64');

test.describe('Session Bulk Delete, Session Pull-Down Summaries & Hierarchy Phase Progress', () => {
  test('displays session project completion summaries, 3-phase hierarchy progress, clear-all projects, and delete-all sessions', async ({ page }) => {
    let projectsList: any[] = [
      {
        id: 'proj_dixui_p1',
        name: 'DIXUI_part1.md',
        description: 'Part 1 of 2',
        bundle_id: 'bundle_dixui',
        bundle_name: 'DIXUI',
        part_number: 1,
        total_parts: 2,
        part_file_name: 'DIXUI_part1.md',
        is_active: 1,
        status: 'active',
        target_total_lines: 20,
        declared_lines: 20,
        declared_files_in_part: 2,
        files_in_part: 2,
        frame_count: 2,
        line_count: 20,
        codescan_index: [],
      },
      {
        id: 'proj_dixui_p2',
        name: 'DIXUI_part2.md',
        description: 'Part 2 of 2',
        bundle_id: 'bundle_dixui',
        bundle_name: 'DIXUI',
        part_number: 2,
        total_parts: 2,
        part_file_name: 'DIXUI_part2.md',
        is_active: 0,
        status: 'active',
        target_total_lines: 10,
        declared_lines: 10,
        declared_files_in_part: 1,
        files_in_part: 1,
        frame_count: 1,
        line_count: 2,
        codescan_index: [],
      },
    ];

    let sessionsList: any[] = [
      {
        session_id: 'default',
        name: 'Primary Session',
        is_default: true,
        is_current: true,
        db_backend: 'postgres',
        db_name: 'small_fling_sess_default',
        active_project_id: 'proj_dixui_p1',
        active_project_name: 'DIXUI_part1.md',
        projects_count: 2,
        overall_completion_pct: 53.3,
        projects_summary: [
          {
            project_id: 'proj_dixui_p1',
            name: 'DIXUI_part1.md',
            bundle_id: 'bundle_dixui',
            bundle_name: 'DIXUI',
            part_number: 1,
            total_parts: 2,
            is_active: true,
            completion_pct: 83.3,
            capture_pct: 100,
            ocr_pct: 100,
            sandbox_pct: 50,
          },
          {
            project_id: 'proj_dixui_p2',
            name: 'DIXUI_part2.md',
            bundle_id: 'bundle_dixui',
            bundle_name: 'DIXUI',
            part_number: 2,
            total_parts: 2,
            is_active: false,
            completion_pct: 23.3,
            capture_pct: 50,
            ocr_pct: 20,
            sandbox_pct: 0,
          },
        ],
        device_model: 'pixel_8',
        device_serial: 'PIXEL8_TEST',
        ws_connections: 1,
        running_groups: [],
        running_group_codes: [],
        is_any_dag_running: false,
        frame_count: 2,
        line_count: 20,
      },
      {
        session_id: 'sess_lab2',
        name: 'Secondary Lab',
        is_default: false,
        is_current: false,
        db_backend: 'postgres',
        db_name: 'small_fling_sess_sess_lab2',
        active_project_id: null,
        active_project_name: '',
        projects_count: 0,
        overall_completion_pct: 0,
        projects_summary: [],
        device_model: 'pixel_8',
        device_serial: 'PIXEL8_TEST',
        ws_connections: 0,
        running_groups: [],
        running_group_codes: [],
        is_any_dag_running: false,
        frame_count: 0,
        line_count: 0,
      },
    ];

    let deleteSessionProjectsCalled = 0;
    let deleteAllSessionsCalled = 0;

    const buildHierarchyPayload = () => {
      if (projectsList.length === 0) {
        return {
          status: 'success',
          session_id: 'default',
          projects_count: 0,
          bundles_count: 0,
          overall_reproduction: {
            overall_pct: 0,
            total_projects: 0,
            total_parts: 0,
            total_files: 0,
            phases: {
              image_capture: { pct: 0, completed: 0, total: 0, status: 'pending' },
              ocr_inspect: { pct: 0, completed: 0, total: 0, status: 'pending' },
              sandbox_ide: { pct: 0, completed: 0, total: 0, status: 'pending' },
            },
          },
          bundles: [],
        };
      }
      return {
        status: 'success',
        session_id: 'default',
        projects_count: 2,
        bundles_count: 1,
        overall_reproduction: {
          overall_pct: 53.3,
          total_projects: 1,
          total_parts: 2,
          total_files: 3,
          phases: {
            image_capture: { pct: 75, completed: 25, total: 30, frames_count: 3, status: 'in_progress' },
            ocr_inspect: { pct: 60, completed: 22, total: 30, status: 'in_progress' },
            sandbox_ide: { pct: 25, completed: 1, recreated: 1, total: 3, status: 'in_progress' },
          },
        },
        bundles: [
          {
            bundle_id: 'bundle_dixui',
            name: 'DIXUI',
            is_bundle: true,
            is_active: true,
            overall_pct: 53.3,
            phases: {
              image_capture: { pct: 75, completed: 25, total: 30, frames_count: 3, status: 'in_progress' },
              ocr_inspect: { pct: 60, completed: 22, total: 30, status: 'in_progress' },
              sandbox_ide: { pct: 25, completed: 1, recreated: 1, total: 3, status: 'in_progress' },
            },
            parts_reproduction: {
              completed_parts: 0,
              created_parts: 2,
              total_parts: 2,
              overall_pct: 53.3,
              phases: {
                image_capture: { pct: 50, completed: 1, total: 2, status: 'in_progress' },
                ocr_inspect: { pct: 50, completed: 1, total: 2, status: 'in_progress' },
                sandbox_ide: { pct: 0, completed: 0, total: 2, status: 'pending' },
              },
            },
            files_reproduction: {
              total_files: 3,
              overall_pct: 55.6,
              phases: {
                image_capture: { pct: 67, completed: 2, total: 3, status: 'in_progress' },
                ocr_inspect: { pct: 67, completed: 2, total: 3, status: 'in_progress' },
                sandbox_ide: { pct: 33, completed: 1, total: 3, status: 'in_progress' },
              },
            },
            parts: [
              {
                project_id: 'proj_dixui_p1',
                bundle_id: 'bundle_dixui',
                bundle_name: 'DIXUI',
                part_number: 1,
                total_parts: 2,
                name: 'DIXUI_part1.md',
                file_name: 'DIXUI_part1.md',
                status: 'active',
                is_active: true,
                overall_pct: 83.3,
                phases: {
                  image_capture: { pct: 100, completed: 20, total: 20, frames_count: 2, status: 'completed' },
                  ocr_inspect: { pct: 100, completed: 20, total: 20, status: 'completed' },
                  sandbox_ide: { pct: 50, completed: 1, recreated: 1, total: 2, status: 'in_progress' },
                },
                files_reproduction: {
                  total_files: 2,
                  overall_pct: 83.3,
                  phases: {
                    image_capture: { pct: 100, completed: 2, total: 2, status: 'completed' },
                    ocr_inspect: { pct: 100, completed: 2, total: 2, status: 'completed' },
                    sandbox_ide: { pct: 50, completed: 1, total: 2, status: 'in_progress' },
                  },
                },
                files: [
                  {
                    file_number: 1,
                    name: 'fonts.d.ts',
                    dir_path: '.storybook',
                    path: 'DIXUI/.storybook/fonts.d.ts',
                    normalized_path: 'DIXUI/.storybook/fonts.d.ts',
                    start_line: 1,
                    end_line: 10,
                    expected_lines: 6,
                    expected_bytes: 120,
                    swarm_status: 'verified',
                    overall_pct: 100,
                    phases: {
                      image_capture: { pct: 100, completed: 10, total: 10, status: 'completed' },
                      ocr_inspect: { pct: 100, completed: 6, total: 6, status: 'completed' },
                      sandbox_ide: { pct: 100, completed: 1, total: 1, recreated: true, matched: true, status: 'completed' },
                    },
                  },
                  {
                    file_number: 2,
                    name: 'preview.ts',
                    dir_path: '.storybook',
                    path: 'DIXUI/.storybook/preview.ts',
                    normalized_path: 'DIXUI/.storybook/preview.ts',
                    start_line: 11,
                    end_line: 20,
                    expected_lines: 6,
                    expected_bytes: 120,
                    swarm_status: 'pending',
                    overall_pct: 66.7,
                    phases: {
                      image_capture: { pct: 100, completed: 10, total: 10, status: 'completed' },
                      ocr_inspect: { pct: 100, completed: 6, total: 6, status: 'completed' },
                      sandbox_ide: { pct: 0, completed: 0, total: 1, recreated: false, matched: false, status: 'pending' },
                    },
                  },
                ],
              },
            ],
          },
        ],
      };
    };

    await page.route('**/api/**', async (route: Route) => {
      const url = new URL(route.request().url());
      const path = url.pathname;
      const method = route.request().method();

      if (path === '/api/health') {
        return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ status: 'ok' }) });
      }
      if (path === '/api/sessions' && method === 'GET') {
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({ status: 'success', current_session_id: 'default', sessions: sessionsList }),
        });
      }
      if (path === '/api/sessions' && method === 'DELETE') {
        deleteAllSessionsCalled += 1;
        projectsList = [];
        sessionsList = [
          {
            ...sessionsList[0],
            active_project_id: null,
            active_project_name: '',
            projects_count: 0,
            overall_completion_pct: 0,
            projects_summary: [],
          },
        ];
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({ status: 'success', projects: [], sessions: sessionsList }),
        });
      }
      if (path.endsWith('/projects') && path.startsWith('/api/sessions/') && method === 'DELETE') {
        deleteSessionProjectsCalled += 1;
        projectsList = [];
        sessionsList = sessionsList.map((s) =>
          s.session_id === 'default'
            ? { ...s, active_project_id: null, active_project_name: '', projects_count: 0, overall_completion_pct: 0, projects_summary: [] }
            : s
        );
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            status: 'success',
            session_id: 'default',
            deleted_projects: { deleted_project_ids: ['proj_dixui_p1', 'proj_dixui_p2'], dropped_tables: [] },
            projects: [],
            sessions: sessionsList,
          }),
        });
      }
      if (path === '/api/projects/progress-hierarchy') {
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify(buildHierarchyPayload()),
        });
      }
      if (path === '/api/projects') {
        return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(projectsList) });
      }
      if (path === '/api/projects/active') {
        return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(projectsList[0] || null) });
      }
      if (path === '/api/projects/bundle-maps') {
        return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ summaries: {} }) });
      }
      if (path === '/api/frames') {
        return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([]) });
      }
      if (path.includes('/thumbnail') || path.includes('/image') || path === '/api/screen/latest') {
        return route.fulfill({ status: 200, contentType: 'image/png', body: TINY_PNG_BUF });
      }
      if (path === '/api/document') {
        return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ total_lines: 0, issue_count: 0, min_line: 0, max_line: 0, lines: [] }) });
      }
      if (path === '/api/telemetry') {
        return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ telemetry: { phase: 'IDLE' }, multipart_state: { auto_chain_enabled: true } }) });
      }
      if (path === '/api/dag/status' || path === '/api/dag/catalog') {
        return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ status: 'ok', dag: { groups: {}, nodes: {}, edges: [] }, groups: [], nodes: [], edges: [], running_groups: [], running_group_codes: [], is_any_dag_running: false }) });
      }
      if (path === '/api/device/info') {
        return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ connected: true, device_model: 'pixel_8', lines_per_page: 24 }) });
      }
      if (path === '/api/device/profiles') {
        return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ profiles: [] }) });
      }
      return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ status: 'ok' }) });
    });

    await page.goto('/?session=default');

    // 1. Open Session Pull-Down and verify project names & completion percentages!
    await page.getByTestId('session-manager-btn').click();
    const popover = page.getByTestId('session-manager-popover');
    await expect(popover).toBeVisible();
    await expect(page.getByTestId('session-overall-pct-default')).toContainText('53% avg');
    await expect(page.getByTestId('session-project-item-proj_dixui_p1')).toContainText('DIXUI_part1.md');
    await expect(page.getByTestId('session-project-pct-proj_dixui_p1')).toHaveText('83%');
    await expect(page.getByTestId('session-project-item-proj_dixui_p2')).toContainText('DIXUI_part2.md');
    await expect(page.getByTestId('session-project-pct-proj_dixui_p2')).toHaveText('23%');
    await expect(page.getByTestId('clear-session-projects-btn-default')).toBeVisible();
    await expect(page.getByTestId('delete-all-sessions-btn')).toBeVisible();

    // Close Session Pull-Down
    await page.keyboard.press('Escape');
    await expect(popover).toBeHidden();

    // Ensure Projects Left Sidebar is expanded
    const closeDevBtn = page.getByRole('button', { name: 'Close Device Studio' });
    if (await closeDevBtn.isVisible().catch(() => false)) {
      await closeDevBtn.click();
    }
    const expandRailBtn = page.getByRole('button', { name: 'Expand Projects Left Sidebar' });
    if (await expandRailBtn.isVisible().catch(() => false)) {
      await expandRailBtn.click();
    }

    // 2. Open Hierarchy Progress panel in Left Sidebar and verify all 3 levels x 3 phases!
    await page.getByTestId('toggle-hierarchy-progress-btn').click();
    const hPanel = page.getByTestId('hierarchy-progress-panel');
    await expect(hPanel).toBeVisible();
    await expect(page.getByTestId('hierarchy-overall-image_capture')).toContainText('75%');
    await expect(page.getByTestId('hierarchy-overall-ocr_inspect')).toContainText('60%');
    await expect(page.getByTestId('hierarchy-overall-sandbox_ide')).toContainText('25%');

    // Level 2: Overall Project Parts Reproduction rollup visible inside auto-expanded active bundle
    await expect(page.getByTestId('hierarchy-parts-rollup-bundle_dixui')).toContainText('Project Parts Reproduction');
    await expect(page.getByTestId('hierarchy-parts-rollup-bundle_dixui')).toContainText('0/2 parts');

    // Level 3: Expand Part 1 -> verify Files of Part Reproduction rollup & per-file phase pills
    await page.getByTestId('hierarchy-part-toggle-proj_dixui_p1').click();
    await expect(page.getByTestId('hierarchy-files-rollup-proj_dixui_p1')).toContainText('Files of Part Reproduction');
    await expect(page.getByTestId('hierarchy-file-proj_dixui_p1-1')).toContainText('fonts.d.ts');
    await expect(page.getByTestId('hierarchy-file-proj_dixui_p1-1')).toContainText('SBX 100%');
    await expect(page.getByTestId('hierarchy-file-proj_dixui_p1-2')).toContainText('preview.ts');
    await expect(page.getByTestId('hierarchy-file-proj_dixui_p1-2')).toContainText('SBX 0%');

    // 3. Click Left Sidebar "Clear All" (Delete All Projects of Session) and confirm modal!
    await page.getByTestId('delete-all-session-projects-btn').click();
    await page.getByRole('button', { name: 'Delete All Projects' }).click();
    await expect.poll(() => deleteSessionProjectsCalled).toBe(1);
    await expect(page.getByTestId('projects-sidebar-list')).toContainText('No projects yet.');

    // 4. Open Session Pull-Down and click "Delete All" -> "Confirm All?" (Delete All Sessions)
    await page.getByTestId('session-manager-btn').click();
    await page.getByTestId('delete-all-sessions-btn').click();
    await expect(page.getByTestId('delete-all-sessions-btn')).toContainText('Confirm All?');
    await page.getByTestId('delete-all-sessions-btn').click();
    await expect.poll(() => deleteAllSessionsCalled).toBe(1);
    await expect(page.getByTestId('session-row-sess_lab2')).toHaveCount(0);
    await expect(page.getByTestId('session-row-default')).toBeVisible();
  });
});
