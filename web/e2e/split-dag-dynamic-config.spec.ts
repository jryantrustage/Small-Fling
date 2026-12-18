import { test, expect } from '@playwright/test';

const MOCK_G3_DESCRIPTORS = [
  {
    descriptor_id: 'grp_g3_exec_mode',
    scope_type: 'group',
    scope_id: 'part_capture_alignment',
    logic_step_key: 'capture_strategy',
    field_key: 'execution_mode',
    label: 'Capture Execution Mode',
    description: 'Decoupled Burst captures all 0-gap PNG pages fast before G4 parallel OCR.',
    data_type: 'select',
    ui_widget: 'select',
    default_value: 'decoupled_burst',
    value: 'decoupled_burst',
    is_overridden: false,
    options: [
      { value: 'decoupled_burst', label: 'Decoupled Burst Capture -> G4 Batch OCR (Fast, Recommended)' },
      { value: 'coupled_per_page', label: 'Legacy Coupled Per-Page OCR' },
    ],
  },
  {
    descriptor_id: 'grp_g3_zero_gap',
    scope_type: 'group',
    scope_id: 'part_capture_alignment',
    logic_step_key: 'capture_strategy',
    field_key: 'require_zero_gaps_before_ocr',
    label: 'Require 0-Gap Gate Before G4 OCR',
    description: 'Enforces gap_count == 0 across 1..EOF before triggering G4 OCR.',
    data_type: 'boolean',
    ui_widget: 'toggle',
    default_value: true,
    value: true,
    is_overridden: false,
    options: [],
  },
];

const MOCK_WRAP_NODE_STEPS = [
  {
    step_id: 'pwa_1',
    node_id: 'part_wrap_align',
    step_order: 1,
    step_key: 'wrap_detection',
    title: 'Non-Gutter Word-Wrap Detection',
    description: 'Detects 0-gutter continuation pages and bottom-wrapped lines.',
    handler_hint: 'detect_line_wrap_state',
  },
  {
    step_id: 'pwa_2',
    node_id: 'part_wrap_align',
    step_order: 2,
    step_key: 'anchor_tracking',
    title: 'Text Anchor & Visual-Row Stride Calculation',
    description: 'Tracks bottom_text_anchor and target_top_text_anchor.',
    handler_hint: 'part_wrap_align_node',
  },
];

const MOCK_WRAP_NODE_DESCRIPTORS = [
  {
    descriptor_id: 'nd_pwa_en',
    scope_type: 'node',
    scope_id: 'part_wrap_align',
    logic_step_key: 'wrap_detection',
    field_key: 'enable_word_wrap_tracking',
    label: 'Enable Non-Gutter Word-Wrap Tracking',
    description: 'Activates character-tracking mode for wrapped continuation screens.',
    data_type: 'boolean',
    ui_widget: 'toggle',
    default_value: true,
    value: true,
    is_overridden: false,
    options: [],
  },
  {
    descriptor_id: 'nd_pwa_stride',
    scope_type: 'node',
    scope_id: 'part_wrap_align',
    logic_step_key: 'anchor_tracking',
    field_key: 'wrap_visual_row_stride',
    label: 'Wrapped Visual-Row Stride',
    description: 'Visual rows scrolled per page flip in character-tracking mode.',
    data_type: 'integer',
    ui_widget: 'number_input',
    default_value: 20,
    value: 20,
    min_value: 8,
    max_value: 30,
    step_value: 1,
    unit: 'rows',
    is_overridden: false,
    options: [],
  },
];

test.describe('Refactored Split DAG Groups (G1..G5 + R), Standardized Nodes & SQL Dynamic Config', () => {
  test('renders clean G1..G5 + R groups with standardized per-group nodes and saves SQL-driven group & node configs', async ({ page }) => {
    const savedGroupConfigs: Array<Record<string, any>> = [];
    const savedNodeConfigs: Array<Record<string, any>> = [];
    let resetCalled = false;

    const mockDagStatus = {
      status: 'success',
      active_node: '',
      target_total_lines: 1200,
      current_top_line: 1,
      current_bottom_line: 25,
      current_page: 1,
      loop_running: false,
      dag: {
        groups: {
          bundle_map_acquisition: { id: 'bundle_map_acquisition', phase_code: 'G1', status: 'completed', config: {} },
          part_initialization: { id: 'part_initialization', phase_code: 'G2', status: 'completed', config: {} },
          part_capture_alignment: {
            id: 'part_capture_alignment',
            phase_code: 'G3',
            status: 'idle',
            config: { execution_mode: 'decoupled_burst', require_zero_gaps_before_ocr: true },
            config_descriptors: MOCK_G3_DESCRIPTORS,
          },
          part_ocr_reproduction: { id: 'part_ocr_reproduction', phase_code: 'G4', status: 'idle', config: { ocr_concurrency_workers: 4 } },
          post_capture_analyzer: { id: 'post_capture_analyzer', phase_code: 'G5', status: 'idle', config: {} },
          troubleshooting: { id: 'troubleshooting', phase_code: 'R', status: 'idle', config: {} },
        },
        nodes: {
          frame_acquire: { id: 'frame_acquire', status: 'completed', config: { fast_mode: true } },
          part_gutter_align: { id: 'part_gutter_align', status: 'completed', top_line: 1, bottom_line: 25, reposition_count: 0, config: {} },
          part_wrap_align: {
            id: 'part_wrap_align',
            status: 'completed',
            character_tracking_mode: false,
            config: { enable_word_wrap_tracking: true, wrap_visual_row_stride: 20 },
            logic_steps: MOCK_WRAP_NODE_STEPS,
            config_descriptors: MOCK_WRAP_NODE_DESCRIPTORS,
          },
          arrow_down: { id: 'arrow_down', status: 'idle', config: {} },
          verification_trigger: { id: 'verification_trigger', status: 'idle', config: {} },
          batch_frames_ocr: { id: 'batch_frames_ocr', status: 'idle', config: {} },
          file_marker_detect: { id: 'file_marker_detect', status: 'idle', config: {} },
          document_assemble: { id: 'document_assemble', status: 'idle', config: {} },
        },
        edges: [
          { id: 'markdown_file_change->init_end', from: 'markdown_file_change', to: 'init_end', enabled: true },
          { id: 'reset_home->frame_acquire', from: 'reset_home', to: 'frame_acquire', enabled: true },
          { id: 'verification_trigger->batch_frames_ocr', from: 'verification_trigger', to: 'batch_frames_ocr', enabled: true },
          { id: 'document_assemble->markdown_tag_parser', from: 'document_assemble', to: 'markdown_tag_parser', enabled: true },
          { id: 'frame_acquire->troubleshoot_recovery', from: 'frame_acquire', to: 'troubleshoot_recovery', enabled: true },
        ],
      },
    };

    await page.routeWebSocket('**/ws', ws => {
      ws.onMessage(() => {});
    });

    await page.route('**/api/**', async route => {
      const url = route.request().url();
      const method = route.request().method();

      if (url.includes('/api/dag/status')) {
        return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(mockDagStatus) });
      }
      if (url.includes('/api/dag/groups/part_capture_alignment/config')) {
        if (method === 'POST') {
          const payload = route.request().postDataJSON();
          savedGroupConfigs.push(payload);
          mockDagStatus.dag.groups.part_capture_alignment.config = {
            ...mockDagStatus.dag.groups.part_capture_alignment.config,
            ...(payload.config || payload),
          };
          return route.fulfill({
            status: 200,
            contentType: 'application/json',
            body: JSON.stringify({
              status: 'success',
              group_id: 'part_capture_alignment',
              config: mockDagStatus.dag.groups.part_capture_alignment.config,
              config_descriptors: MOCK_G3_DESCRIPTORS,
            }),
          });
        }
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            status: 'success',
            group_id: 'part_capture_alignment',
            config: mockDagStatus.dag.groups.part_capture_alignment.config,
            config_descriptors: MOCK_G3_DESCRIPTORS,
          }),
        });
      }
      if (url.includes('/api/dag/nodes/part_wrap_align/config')) {
        if (method === 'POST') {
          const payload = route.request().postDataJSON();
          savedNodeConfigs.push(payload);
          return route.fulfill({
            status: 200,
            contentType: 'application/json',
            body: JSON.stringify({
              status: 'success',
              node_id: 'part_wrap_align',
              config: payload.config || payload,
              config_descriptors: MOCK_WRAP_NODE_DESCRIPTORS,
              logic_steps: MOCK_WRAP_NODE_STEPS,
            }),
          });
        }
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            status: 'success',
            node_id: 'part_wrap_align',
            config: mockDagStatus.dag.nodes.part_wrap_align.config,
            config_descriptors: MOCK_WRAP_NODE_DESCRIPTORS,
            logic_steps: MOCK_WRAP_NODE_STEPS,
          }),
        });
      }
      if (url.includes('/api/dag/catalog/reset')) {
        resetCalled = true;
        return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ status: 'success', removed_overrides: 1 }) });
      }
      if (url.includes('/api/projects')) {
        return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([]) });
      }
      return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ status: 'ok', frames: [], lines: [] }) });
    });

    await page.setViewportSize({ width: 1600, height: 920 });
    await page.goto('/', { waitUntil: 'domcontentloaded' });

    // 1. Verify clean sequential G1..G5 + R group containers exist (NO P0!)
    const scopeRail = page.getByTestId('dag-group-scope-rail');
    await expect(scopeRail).toBeVisible({ timeout: 10000 });
    await expect(scopeRail).toContainText('G1');
    await expect(scopeRail).toContainText('G2');
    await expect(scopeRail).toContainText('G3');
    await expect(scopeRail).toContainText('G4');
    await expect(scopeRail).toContainText('R');
    await expect(scopeRail).toContainText('G5');
    await expect(scopeRail).not.toContainText('P0');

    // 2. Verify split G3 Capture & Align nodes with per-group 1..5 numbering & standardized names
    const g3 = page.getByTestId('dag-group-G3');
    await expect(g3).toBeVisible();
    await expect(g3.getByTestId('g3-execution-mode-chip')).toContainText('FAST BURST');
    await expect(g3.getByTestId('dag-ribbon-node-frame_acquire')).toContainText('Image Capture');
    await expect(g3.getByTestId('dag-ribbon-node-part_gutter_align')).toContainText('Gutter Align');
    await expect(g3.getByTestId('dag-ribbon-node-part_wrap_align')).toContainText('Wrap Align');
    await expect(g3.getByTestId('dag-ribbon-node-arrow_down')).toContainText('Flip Page');
    await expect(g3.getByTestId('dag-ribbon-node-verification_trigger')).toContainText('0-Gap Gate');

    // 3. Verify split G4 OCR & Reproduce nodes with per-group 1..5 numbering & standardized names
    const g4 = page.getByTestId('dag-group-G4');
    await expect(g4).toBeVisible();
    await expect(g4.getByTestId('dag-ribbon-node-batch_frames_ocr')).toContainText('OCR Scan');
    await expect(g4.getByTestId('dag-ribbon-node-frame_ocr')).toContainText('Verify Pos');
    await expect(g4.getByTestId('dag-ribbon-node-file_marker_detect')).toContainText('Verify File Type');
    await expect(g4.getByTestId('dag-ribbon-node-document_assemble')).toContainText('Stitch / Repro');

    // 4. Open G3 Dynamic SQL Group Config modal -> toggle execution_mode & save
    await page.getByTestId('dag-group-config-btn-G3').click();
    const sqlPanel = page.getByTestId('dynamic-sql-config-panel');
    await expect(sqlPanel).toBeVisible({ timeout: 5000 });
    await expect(page.getByTestId('dynamic-field-execution_mode')).toBeVisible();
    await page.getByTestId('dynamic-input-execution_mode').selectOption('coupled_per_page');
    await page.getByRole('button', { name: /Save Configuration/i }).click();
    await expect.poll(() => savedGroupConfigs.length).toBe(1);
    expect(savedGroupConfigs[0].config.execution_mode).toBe('coupled_per_page');

    // 5. Open Word-Wrap Alignment node popover -> Open Full Node Config -> verify SQL logic steps + dynamic fields + reset
    await page.getByTestId('dag-ribbon-node-part_wrap_align').click();
    await page.getByRole('button', { name: /Configure Choices/i }).click();
    await page.getByRole('button', { name: /Open Full Node Config/i }).click();
    await expect(page.getByTestId('logic-step-section-wrap_detection')).toContainText('Step 1: Non-Gutter Word-Wrap Detection');
    await expect(page.getByTestId('logic-step-section-anchor_tracking')).toContainText('Step 2: Text Anchor & Visual-Row Stride Calculation');
    await page.getByTestId('dynamic-input-wrap_visual_row_stride').fill('16');
    await page.getByTestId('reset-sql-defaults-btn').click();
    await expect.poll(() => resetCalled).toBe(true);
    await page.getByRole('button', { name: /Save Configuration/i }).click();
    await expect.poll(() => savedNodeConfigs.length).toBe(1);
  });
});
