export interface DagNodeState {
  id: string;
  name: string;
  subhead: string;
  status: 'idle' | 'active' | 'completed' | 'error' | 'prevented';
  metric?: string;
  details?: string;
}

export interface QualifierConfigItem {
  name: string;
  description: string;
  enabled: boolean;
  severity: string;
  issue_detected?: boolean;
  details?: string;
}

export interface Node5ConfigState {
  prevent_trigger_on_issue: boolean;
  qualifiers: Record<string, QualifierConfigItem>;
}

export interface TriggerDecisionState {
  allowed: boolean;
  prevented: boolean;
  reasons: string[];
  evaluated_at?: string | null;
  qualifier_statuses?: Record<string, any>;
}

export interface PerformanceDiagnosis {
  nodeId: string;
  title: string;
  category: 'HEALTHY' | 'AUTO_HEALING_CHURN' | 'OCR_BOTTLENECK' | 'ADB_SCREENSHOT_OVERHEAD' | 'PRECHECK_BLOCKING' | 'VIEWPORT_SCROLL_LAG' | 'UNRESOLVED_ERROR';
  severity: 'healthy' | 'warning' | 'critical';
  summary: string;
  evidence: string[];
  remediations: string[];
  metrics: {
    duration_ms: number;
    precheck_ms: number;
    action_ms: number;
    healing_ms: number;
    ocr_latency_ms: number;
    capture_rtt_ms: number;
    precheck_pct: number;
    action_pct: number;
    healing_pct: number;
  };
  markdown_prompt: string;
  promptDataUri: string;
  dagPositioningPrompt?: string;
  telemetrySteeringPrompt?: string;
}

export type DagGroup =
  | 'bundle_map_acquisition'
  | 'part_initialization'
  | 'part_capture_alignment'
  | 'part_ocr_reproduction'
  | 'post_capture_analyzer'
  | 'troubleshooting'
  // Legacy aliases retained for backward compatibility with historical telemetry/events
  | 'markdown_file_change'
  | 'initialize'
  | 'capture_entire_markdown'
  | 'position_navigation'
  | 'verify_assemble';

export type DagPhase =
  | 'G1'
  | 'G2'
  | 'G3'
  | 'G4'
  | 'G5'
  | 'R'
  | 'phase0_file_change'
  | 'phase1_init'
  | 'phase2_capture'
  | 'phase3_analyzer'
  | 'phase_t_troubleshoot';

export interface DagLogicStep {
  step_id: string;
  node_id: string;
  step_order: number;
  step_key: string;
  title: string;
  description: string;
  handler_hint?: string;
  is_optional?: boolean;
}

export interface DagConfigOption {
  value: string;
  label: string;
}

export interface DagConfigDescriptor {
  descriptor_id: string;
  scope_type: 'group' | 'node';
  scope_id: string;
  logic_step_key: string;
  field_key: string;
  label: string;
  description: string;
  data_type: 'boolean' | 'integer' | 'number' | 'string' | 'select' | 'json';
  ui_widget: string;
  default_value: any;
  value: any;
  is_overridden?: boolean;
  min_value?: number | null;
  max_value?: number | null;
  step_value?: number | null;
  unit?: string;
  options?: DagConfigOption[];
  is_required?: boolean;
  is_advanced?: boolean;
  display_order?: number;
  updated_at?: string | null;
}

export interface DagCatalogGroup {
  group_id: string;
  id: string;
  phase_code: 'G1' | 'G2' | 'G3' | 'G4' | 'G5' | 'R' | string;
  display_order: number;
  name: string;
  title: string;
  short_label: string;
  description: string;
  accent_color: string;
  execution_strategy: string;
  legacy_aliases: string[];
  is_conditional: boolean;
  is_enabled: boolean;
  nodes: string[];
  config_descriptors: DagConfigDescriptor[];
  config: Record<string, any>;
}

export interface DagCatalogNode {
  node_id: string;
  id: string;
  group_id: string;
  step_order: number;
  step_badge: string;
  standard_name: string;
  compact_label: string;
  title: string;
  subhead: string;
  description: string;
  logic_role: string;
  accent_color: string;
  position: { x: number; y: number };
  legacy_aliases: string[];
  is_enabled: boolean;
  logic_steps: DagLogicStep[];
  config_descriptors: DagConfigDescriptor[];
  config: Record<string, any>;
}

export interface DagCatalogResponse {
  status: string;
  groups_ordered: DagCatalogGroup[];
  groups: Record<string, DagCatalogGroup>;
  nodes_ordered: DagCatalogNode[];
  nodes: Record<string, DagCatalogNode>;
  edges: DagEdge[];
  group_aliases: Record<string, string>;
  node_aliases: Record<string, string>;
}

export interface TroubleshootingStepState {
  id: string;
  step: number;
  label: string;
  description?: string;
  status: 'pending' | 'running' | 'passed' | 'healed' | 'skipped' | 'blocked' | 'failed';
  detail?: string;
  duration_ms?: number;
}

export interface TeamsPinGuardState {
  locked: boolean;
  attempts_this_incident: number;
  max_auto_attempts: number;
  last_attempt_ts?: string | null;
  last_outcome?: string;
  last_display_target?: string | null;
  failure_reason?: string | null;
  error_text_detected?: string | null;
  can_auto_retry: boolean;
  last_reset_reason?: string | null;
  last_reset_ts?: string | null;
  last_verified_ts?: string | null;
}

export interface NodeMeta {
  id: string;
  step: string;
  shortName: string;
  fullName: string;
  subhead: string;
  desc: string;
  group: DagGroup;
  accentColor: string;
  hasConfig?: boolean;
}

export interface NodeLiveStatus {
  isRunning: boolean;
  isActive: boolean;
  isError: boolean;
  isAborted?: boolean;
  isDone: boolean;
  statusLabel: string;
  metricLabel: string;
  evaluator: string | null;
  healingStep: string | null;
  telemetryInsight: string | null;
  color: string;
  startedAt: string | null;
  finishedAt: string | null;
  durationMs: number | null;
  timings?: Record<string, any> | null;
  dagContext?: Record<string, any> | null;
  traceInsights?: string[] | null;
  nodeError?: string | null;
}

export interface DagEdge {
  id?: string;
  from: string;
  to: string;
  enabled?: boolean;
  label?: string;
  is_loopback?: boolean;
  has_semaphore?: boolean;
  condition?: string;
}

export interface LoopDiagnosisData {
  status?: string;
  project_id?: string | null;
  project_name?: string | null;
  loop_running: boolean;
  headless_status: string;
  orchestration_status: string;
  frontier_line: number;
  next_expected_top_line: number;
  target_total_lines: number;
  completion_percent: number;
  is_complete: boolean;
  is_stalled?: boolean;
  stall_seconds?: number;
  stalled_node?: string | null;
  total_frames: number;
  captured_frames_count?: number;
  regressed_frames_count: number;
  manual_attention_required: boolean;
  can_resume: boolean;
  halt_reason: string;
  failed_node_id?: string | null;
  recommended_action: string;
}

export interface CurrentScanPageDetails {
  bundle_name?: string;
  part_number: number;
  total_parts: number;
  part_label?: string;
  part_file_name?: string;
  files_in_part?: number;
  detected_files_count?: number;
  page_index: number;
  frame_id?: string;
  image_filename?: string;
  image_url?: string;
  top_line: number;
  bottom_line: number;
  target_total_lines?: number;
  in_file_contents_section?: boolean;
  file_contents_start_line?: number;
  updated_at?: string;
}

export interface ActiveFileMarkerDetails {
  file_number?: number | null;
  heading_path?: string;
  heading_md_line?: number | null;
  heading_frame_id?: string;
  path: string;
  patth?: string;
  raw_path_attr_name?: string;
  normalized_path?: string;
  short_name?: string;
  type: string;
  size: number;
  lines: number;
  chars: number;
  has_all_attributes?: boolean;
  needs_ai_recheck?: boolean;
  is_wrapped?: boolean;
  canonical_tag?: string;
  raw_marker_text?: string;
  md_line?: number;
  marker_md_line?: number;
  frame_id?: string;
  image_filename?: string;
  image_url?: string;
  page_index?: number;
  part_number?: number;
  total_parts?: number;
  part_file_name?: string;
  bundle_name?: string;
  status?: string;
  end_md_line?: number;
  detected_at?: string;
}

export interface PartMetadataRow {
  part_number: number;
  total_parts: number;
  part_label?: string;
  project_id?: string;
  file_name: string;
  source?: string;
  map_file_name?: string;
  map_frames_captured?: number;
  tech_stack_folder?: string;
  files_in_part: number;
  total_project_files?: number;
  part_size_kb: number;
  part_size_label?: string;
  declared_lines: number;
  expected_markdown_lines?: number;
  declared_chars: number;
  generated_by_label?: string;
  generated_at?: string;
  pipe_attributes?: Record<string, string>;
  directory_structure?: Record<string, any>;
  directory_structure_file_count?: number;
  directory_structure_file_ranges?: Array<Record<string, any>>;
  codescan_index?: Array<Record<string, any>>;
  codescan_index_count?: number;
  codescan_index_complete?: boolean;
  codescan_index_start_line?: number;
  codescan_index_end_line?: number;
  map_end_line?: number;
  stop_gate_triggered?: boolean;
  stop_gate_reason?: string;
  p0_verification?: Record<string, any>;
  overall_p0_status?: 'undetermined' | 'matched' | 'partial' | 'error' | string;
  header_status?: 'undetermined' | 'matched' | 'partial' | 'error' | string;
  header_match_pct?: number;
  dir_tree_status?: 'undetermined' | 'matched' | 'partial' | 'error' | string;
  dir_tree_match_pct?: number;
  codescan_index_status?: 'undetermined' | 'matched' | 'partial' | 'error' | string;
  codescan_index_match_pct?: number;
  attempts?: number;
  header_verified?: boolean;
  metadata_complete?: boolean;
  status?: string;
}

export interface DagStatusData {
  dag?: {
    current_active_node?: string;
    current_active_group?: string;
    groups?: Record<string, any>;
    nodes?: Record<string, any>;
    edges?: DagEdge[];
    semaphore_group2_to_3?: boolean;
    semaphore_group3_to_4?: boolean;
    semaphore_status?: 'open' | 'blocked';
    semaphore_group2_to_3_status?: 'open' | 'blocked';
    semaphore_group3_to_4_status?: 'open' | 'blocked';
    bypass_live_ocr?: boolean;
    headless_mode?: boolean;
  };
  active_node: string;
  loop_running?: boolean;
  capture_loop_running?: boolean;
  p0_running?: boolean;
  auto_pipeline_running?: boolean;
  loop_diagnosis?: LoopDiagnosisData;
  current_scan_page?: CurrentScanPageDetails | null;
  active_file_marker?: ActiveFileMarkerDetails | null;
  troubleshooting?: Record<string, any> | null;
  teams_pin_guard?: TeamsPinGuardState | null;
  target_total_lines: number;
  current_top_line: number;
  current_bottom_line: number;
  current_page: number;
  is_keyboard_guarded: boolean;
  desktop_keyboard_prohibited?: boolean;
  desktop_mode_enabled?: boolean;
  bypass_live_ocr?: boolean;
  headless_mode?: boolean;
  arrow_step_count: number;
  verification_trigger_fired: boolean;
  ocr_worker_active: boolean;
  ocr_latency_ms: number;
  node_5_config?: Node5ConfigState;
  trigger_decision?: TriggerDecisionState;
}

export const NODES_METADATA: NodeMeta[] = [
  // G1 · Bundle & Map Acquisition (steps 1..5 scoped to G1)
  {
    id: 'markdown_file_change',
    step: '1',
    shortName: 'Detect Bundle',
    fullName: '1. DETECT BUNDLE & MAP QUEUE',
    subhead: 'Discover _map.md & Split Parts 1..N',
    desc: 'Discovers the active Teams/OneDrive markdown bundle (including tech-stack subfolders), separates consolidated `_map.md` from headerless `_part#.md` files, and builds the MD 1 / N queue.',
    group: 'bundle_map_acquisition',
    accentColor: '#d2a8ff',
    hasConfig: true
  },
  {
    id: 'part_metadata_scan',
    step: '2',
    shortName: 'Image Capture',
    fullName: '2. IMAGE CAPTURE (_map.md)',
    subhead: 'Decoupled Fast Map Capture & Hydration',
    desc: 'Opens ONLY the consolidated `[project name]_map.md` file up to `<!-- CODESCAN_MAP_END -->`, captures frames decoupled from full-body OCR, parses map.json, and hydrates every part SQLite project.',
    group: 'bundle_map_acquisition',
    accentColor: '#c084fc',
    hasConfig: true
  },
  {
    id: 'map_position_verify',
    step: '3',
    shortName: 'Gutter Alignment',
    fullName: '3. GUTTER ALIGNMENT & 0-GAP GATE',
    subhead: 'Bottom->Top Alignment • Immediate Up-Arrow • 0 Gaps',
    desc: 'Closed-loop gutter position verifier & immediate Up-Arrow repositioner placing each previous page bottom line cleanly on top. Enforces a hard 0-gap gate before OCR parsing begins.',
    group: 'bundle_map_acquisition',
    accentColor: '#10b981',
    hasConfig: true
  },
  {
    id: 'part_directory_structure',
    step: '4',
    shortName: 'Map Structure',
    fullName: '4. STITCH / REPRODUCE MAP TREE',
    subhead: 'Hydrate Nested directoryStructure [Lstart-Lend]',
    desc: 'Hydrates every part\'s nested `directoryStructure` (folder paths and `[Lstart-Lend]` line bounds inside each headerless `_part#.md` file) from `_map.md` and correlates file counts against `filesInPart`.',
    group: 'bundle_map_acquisition',
    accentColor: '#a855f7',
    hasConfig: true
  },
  {
    id: 'part_codescan_index',
    step: '5',
    shortName: 'Verify File Type',
    fullName: '5. VERIFY FILE TYPE & INDEX (MAP)',
    subhead: 'Hydrate code_scan_index • Stop at MAP_END',
    desc: 'Hydrates and cross-validates every part\'s nested `code_scan_index` (`#`, `path`, `type`, `lines`, `bytes`, `startLine`, `endLine`) from `_map.md` into SQLite without polluting split-part frames.',
    group: 'bundle_map_acquisition',
    accentColor: '#22d3ee',
    hasConfig: true
  },
  // G2 · Part Initialization (steps 1..2 scoped to G2)
  {
    id: 'init_end',
    step: '1',
    shortName: 'Calibrate EOF',
    fullName: '1. CALIBRATE EOF (CTRL+END)',
    subhead: 'HID Ctrl + End & Offline-Aware EOF Probe',
    desc: 'Sends HID Ctrl+End keys, verifies gutter at physical EOF (accounting for Offline overlay), and calibrates total lines.',
    group: 'part_initialization',
    accentColor: '#58a6ff',
    hasConfig: true
  },
  {
    id: 'reset_home',
    step: '2',
    shortName: 'Flip to Home',
    fullName: '2. FLIP TO HOME (CTRL+HOME)',
    subhead: 'HID Ctrl + Home & Verify Line 1 Top',
    desc: 'Sends HID Ctrl+Home to return to Line 1, then verifies Line 1 sits cleanly on top in the gutter.',
    group: 'part_initialization',
    accentColor: '#a371f7',
    hasConfig: true
  },
  // G3 · Capture & Align — Decoupled High-Speed Image Capture & Alignment (steps 1..5 scoped to G3)
  {
    id: 'frame_acquire',
    step: '1',
    shortName: 'Image Capture',
    fullName: '1. IMAGE CAPTURE (DECOUPLED)',
    subhead: 'Lossless PNG • Modal / Fullscreen / Dup Guards',
    desc: 'Captures external display screenshot decoupled from OCR with mini-modal dismissal, unmaximized window □ maximize guard, focus-ring check, and duplicate MAD/hash blocking.',
    group: 'part_capture_alignment',
    accentColor: '#00ff9d',
    hasConfig: true
  },
  {
    id: 'part_gutter_align',
    step: '2',
    shortName: 'Gutter Alignment',
    fullName: '2. GUTTER ALIGNMENT',
    subhead: 'Fast Gutter Probe • Caret Tracker • 0-Gap Rollback',
    desc: 'Sub-150ms gutter-strip bounds probe + 2ms blinking-caret row detector verifying bottom->top continuity, monotonic frontier guard, and immediate Up-Arrow overshoot rollback.',
    group: 'part_capture_alignment',
    accentColor: '#10b981',
    hasConfig: true
  },
  {
    id: 'part_wrap_align',
    step: '3',
    shortName: 'Word-Wrap Alignment',
    fullName: '3. WORD-WRAP ALIGNMENT',
    subhead: 'Non-Gutter Content • Anchor & Visual-Row Stride',
    desc: 'Dedicated non-gutter word-wrap / character-tracking alignment tracking bottom/target text anchors on long minified lines, rejecting bright non-editor frames, and verifying pixel-level forward progress.',
    group: 'part_capture_alignment',
    accentColor: '#f472b6',
    hasConfig: true
  },
  {
    id: 'arrow_down',
    step: '4',
    shortName: 'Flip Page',
    fullName: '4. FLIP PAGE (ACCELERATED BURST)',
    subhead: 'Visual-Row Burst • Passive Settle • Offline EOF',
    desc: 'Dispatches caret-aware accelerated Down-Arrow bursts with upfront IME suppression, passive settle polling (eliminating double-jumps), focus-ring inner tap recovery, and Offline-aware EOF detection.',
    group: 'part_capture_alignment',
    accentColor: '#ffa657',
    hasConfig: true
  },
  {
    id: 'verification_trigger',
    step: '5',
    shortName: 'Verify Gate',
    fullName: '5. VERIFY GATE (0-GAP & QUALIFIERS)',
    subhead: 'Pre-OCR 0-Gap Audit • Surgical Fill • Qualifiers',
    desc: 'Audits captured frame coverage across 1..EOF (running surgical gap-fill sweeps if any gap exists) and evaluates blocking qualifiers before handing off to G4 OCR & Reproduction.',
    group: 'part_capture_alignment',
    accentColor: '#58a6ff',
    hasConfig: true
  },
  // G4 · OCR & Reproduce — Decoupled Parallel OCR, Verify & Stitch (steps 1..5 scoped to G4)
  {
    id: 'batch_frames_ocr',
    step: '1',
    shortName: 'OCR Scan',
    fullName: '1. OCR SCAN (PARALLEL BATCH)',
    subhead: 'Bounded Worker Pool • Row-Locked RapidOCR',
    desc: 'Runs high-precision row-locked RapidOCR across all 0-gap captured PNG frames in strict ascending order using a bounded parallel worker pool and assembles wrapped continuation chunks.',
    group: 'part_ocr_reproduction',
    accentColor: '#00ff9d',
    hasConfig: true
  },
  {
    id: 'local_ai_ocr',
    step: '2',
    shortName: 'AI OCR',
    fullName: '2. AI OCR (VISION / FALLBACK)',
    subhead: 'MiniCPM-V / Gemini Precision Pass',
    desc: 'Optional multimodal vision transcription (MiniCPM-V Ollama or Gemini Cloud) for targeted hard frames, steering-guided repairs, or legacy per-page coupled mode.',
    group: 'part_ocr_reproduction',
    accentColor: '#388bfd',
    hasConfig: true
  },
  {
    id: 'frame_ocr',
    step: '3',
    shortName: 'Verify Position',
    fullName: '3. VERIFY POSITION (1:1 ROW LOCK)',
    subhead: '1:1 Physical Row Position Verifier',
    desc: 'Verifies every OCR line maps 1:1 to its physical image row slice, resolves wrapped continuation rows, and auto-repairs any shifted rows.',
    group: 'part_ocr_reproduction',
    accentColor: '#8957e5',
    hasConfig: true
  },
  {
    id: 'file_marker_detect',
    step: '4',
    shortName: 'Verify File Type',
    fullName: '4. VERIFY FILE TYPE & CODESCAN ATTRS',
    subhead: '### N. `path` • Type / Size / Lines / Chars',
    desc: 'Detects `### <num>. `<path>`` headings and `<!-- CODESCAN_FILE_START/END -->` tags, validates file type, byte size, lines, and chars against `_map.md` codescan_index, and links source frames.',
    group: 'part_ocr_reproduction',
    accentColor: '#22d3ee',
    hasConfig: true
  },
  {
    id: 'document_assemble',
    step: '5',
    shortName: 'Stitch / Reproduce',
    fullName: '5. STITCH / REPRODUCE MARKDOWN',
    subhead: 'Overlap Merge • Steering Repair • Export',
    desc: 'Deterministically stitches verified code lines and wrapped chunks into continuous reproduced markdown, auto-repairs metric mismatches from source PNGs, exports .md, and chains next part or G5.',
    group: 'part_ocr_reproduction',
    accentColor: '#bc8cff',
    hasConfig: true
  },
  // G5 · Analyzer & Sandbox IDE (steps 1..3 scoped to G5)
  {
    id: 'markdown_tag_parser',
    step: '1',
    shortName: 'Parse VFS',
    fullName: '1. PARSE VFS & PRE-COMPILE FIX',
    subhead: 'Meta Tags • Lineage • OCR Substitutions',
    desc: 'Correlates CODESCAN meta tags across bundle parts to VFS files & source image gutters, auto-resolves common OCR issues pre-compile, and builds diff & baseline scores.',
    group: 'post_capture_analyzer',
    accentColor: '#38bdf8',
    hasConfig: true
  },
  {
    id: 'ast_compiler_validator',
    step: '2',
    shortName: 'Verify AST',
    fullName: '2. VERIFY AST & TYPESCRIPT COMPILE',
    subhead: 'memfs AST • Auto-Heal • Dual Scores',
    desc: 'Validates all pre-fixed VFS files with TypeScript Compiler API in memfs, auto-heals remaining syntax errors from source crops, and computes dual OCR + Correction scores.',
    group: 'post_capture_analyzer',
    accentColor: '#f59e0b',
    hasConfig: true
  },
  {
    id: 'sandbox_ide',
    step: '3',
    shortName: 'Sandbox IDE',
    fullName: '3. SANDBOX IDE & DIFF READY',
    subhead: 'Diff View • Dual Scores • Monaco IDE',
    desc: 'Materializes VFS files to disk and publishes interactive OCR Diff View, dual OCR/Correction scores, and Part → File → Gutter lineage connectors.',
    group: 'post_capture_analyzer',
    accentColor: '#10b981',
    hasConfig: true
  },
  // R · Recovery Detour
  {
    id: 'troubleshoot_recovery',
    step: 'R',
    shortName: 'Auth & Recovery',
    fullName: 'R. AUTH & SURFACE RECOVERY',
    subhead: 'Tracking Loss · Phone PIN 2992 Guard',
    desc: 'Triggered automatically when line-number or wrapped content tracking is lost. Audits Phone & Desktop Corporate Portal auth, submits Teams PIN 2992 at most once with lockout circuit-breaker protection, restores editor modes, and realigns frontier.',
    group: 'troubleshooting',
    accentColor: '#f59e0b',
    hasConfig: true
  }
];

export interface Dag2NodeExecutionRecord {
  node_id: string;
  name: string;
  status: string;
  started_at_ms: number;
  finished_at_ms: number;
  duration_ms: number;
  details?: Record<string, any>;
}

export interface Dag2LoopExecutionRecord {
  loop_index: number;
  loop_id: string;
  status: string;
  started_at_ms: number;
  finished_at_ms: number;
  duration_ms: number;
  duration_formatted: string;
  nodes: Dag2NodeExecutionRecord[];
}

export interface Dag2Bottleneck {
  rank: number;
  node_id: string;
  name: string;
  time_spent: string;
  percentage: number;
  root_cause: string;
  remediation: string;
}

export interface Dag2NodeStatistic {
  node_id: string;
  name: string;
  total_ms: number;
  total_formatted: string;
  avg_ms: number;
  avg_formatted: string;
  percentage_of_total: number;
}

export interface Dag2LineDiscrepancy {
  type: string;
  expected_char: string;
  ocr_char: string;
  description: string;
}

export interface Dag2LineDiagnostics {
  image_processing?: string;
  dpi_resolution?: string;
  model_tuning?: string;
}

export interface Dag2SampledLineAudit {
  line_number: number;
  ocr_text: string;
  gemini_reference_text: string;
  accuracy_percent: number;
  status: 'perfect_match' | 'minor_discrepancy' | 'mismatch';
  character_diff_summary: string;
  discrepancies?: Dag2LineDiscrepancy[];
  diagnostics?: Dag2LineDiagnostics;
}

export interface Dag2SystemRecommendations {
  device_dpi?: string;
  display_resolution?: string;
  ocr_image_preprocessing?: string;
  model_temperature_and_prompt?: string;
}

export interface Dag2AccuracyAudit {
  status: string;
  audited_at?: string;
  model_auditor?: string;
  overall_accuracy_percent: number;
  character_error_rate_pct: number;
  audited_lines_count: number;
  perfect_matches_count: number;
  sampled_lines: Dag2SampledLineAudit[];
  system_recommendations?: Dag2SystemRecommendations;
}

export interface DiagnosticsStopRestartEvent {
  id: string;
  timestamp_iso: string;
  timestamp_ms: number;
  event_type: string;
  loop_index: number;
  page_index: number;
  top_line: number;
  bottom_line: number;
  target_top_line: number;
  node_id?: string | null;
  reason: string;
  recovery_action?: string | null;
  downtime_ms?: number;
  downtime_formatted?: string | null;
}

export interface DiagnosticsLoopRunRecord {
  loop_index: number;
  loop_id: string;
  page_index: number;
  frame_id?: string | null;
  top_line: number;
  bottom_line: number;
  target_next_top: number;
  extracted_lines: number;
  started_at_iso: string;
  started_at_ms: number;
  finished_at_iso: string;
  finished_at_ms: number;
  duration_ms: number;
  duration_formatted: string;
  status: string;
  failed_node?: string | null;
  error_reason?: string | null;
  recovery_applied?: string | null;
  arrows_pressed?: number;
  node_timings?: Record<string, number>;
}

export interface CodeScanStartTraceRecord {
  path: string;
  normalized_path?: string;
  short_name?: string;
  type: string;
  size: number;
  lines: number;
  chars: number;
  md_line?: number;
  end_md_line?: number | null;
  frame_id?: string;
  page_index?: number;
  source_node?: string;
  detected_at_iso?: string;
  status?: string;
  actual_size?: number;
  actual_lines?: number;
  actual_chars?: number;
  all_metrics_match?: boolean;
  process_accuracy?: ProcessAccuracyMetrics;
}

export interface ProcessAccuracyMetrics {
  capture_accuracy_pct?: number;
  ocr_accuracy_pct?: number;
  position_accuracy_pct?: number;
  assembly_accuracy_pct?: number;
  overall_accuracy_pct?: number;
  verified_files_count?: number;
  mismatched_files_count?: number;
}

export interface ProjectDiagnosticsTrace {
  project_id?: string | null;
  project_name?: string | null;
  target_total_lines: number;
  metadata_driver_active?: boolean;
  bundle_metadata_driver?: Record<string, any>;
  part_metadata_driver?: Record<string, any>;
  codescan_start_traces?: CodeScanStartTraceRecord[];
  active_codescan_file?: Record<string, any> | null;
  process_accuracy?: ProcessAccuracyMetrics;
  project_started_at_iso?: string | null;
  project_started_at_ms?: number | null;
  first_line_acquired_at_iso?: string | null;
  first_line_acquired_at_ms?: number | null;
  first_frame_id?: string | null;
  last_line_acquired_at_iso?: string | null;
  last_line_acquired_at_ms?: number | null;
  last_frame_id?: string | null;
  highest_line_acquired: number;
  completed_at_iso?: string | null;
  completed_at_ms?: number | null;
  is_completed: boolean;
  current_status: string;
  last_stop_at_iso?: string | null;
  last_stop_at_ms?: number | null;
  last_stop_reason?: string | null;
  total_captured_frames?: number;
  total_assembled_lines?: number;
  completion_percent?: number;
  loop_running?: boolean;
  summary_metrics?: {
    total_loop_runs: number;
    successful_runs: number;
    failed_runs: number;
    auto_recovered_runs: number;
    total_stops: number;
    total_manual_restarts: number;
    total_auto_recoveries: number;
    total_elapsed_ms: number;
    total_elapsed_formatted: string;
    total_active_ms: number;
    total_active_formatted: string;
    total_downtime_ms: number;
    total_downtime_formatted: string;
    avg_loop_duration_ms: number;
    avg_loop_duration_formatted: string;
  };
  stop_and_restart_log: DiagnosticsStopRestartEvent[];
  loop_runs: DiagnosticsLoopRunRecord[];
  lifecycle_events: DiagnosticsStopRestartEvent[];
}

export interface Dag2PerformanceReport {
  status: string;
  generated_at?: string;
  summary: {
    total_loops: number;
    total_elapsed_ms: number;
    total_elapsed_formatted: string;
    average_loop_ms: number;
    average_loop_formatted: string;
    min_loop_ms: number;
    min_loop_formatted: string;
    max_loop_ms: number;
    max_loop_formatted: string;
    trend: string;
  };
  loops: Dag2LoopExecutionRecord[];
  node_statistics: Dag2NodeStatistic[];
  bottlenecks: Dag2Bottleneck[];
  accuracy_audit?: Dag2AccuracyAudit;
  diagnostics_trace?: ProjectDiagnosticsTrace;
  ai_optimization_prompt: string;
}

/* ==========================================================================
   PHASE 2 -> PHASE 3 PRE-COMPILE OCR POST-PROCESSING, DIFF, LINEAGE & SCORES
   ========================================================================== */

export interface InlineDiffOp {
  type?: 'equal' | 'delete' | 'insert';
  text?: string;
  op?: 'equal' | 'replace' | 'delete' | 'insert';
  before?: string;
  after?: string;
}

export interface DiffLineChange {
  file_line: number;
  bundle_line: number;
  part_number: number;
  total_parts: number;
  part_line: number;
  frame_id: string;
  page_index: number;
  image_gutter_line: number;
  gutter_bbox?: any;
  line_bbox?: any;
  before: string;
  after: string;
  inline_ops: InlineDiffOp[];
  rules: string[];
  categories: string[];
  descriptions: string[];
  col0_risk: boolean;
  stage: 'pre_compile' | 'ast_compile_heal' | 'pre_compile+ast' | string;
}

export interface DiffFileEntry {
  file_path: string;
  renamed_from?: string | null;
  ext: string;
  part_number: number;
  total_parts: number;
  total_lines: number;
  changed_lines_count: number;
  col0_risk_count: number;
  categories: string[];
  changed_lines: DiffLineChange[];
  unified_diff: string;
}

export interface FilenameRepair {
  old_path: string;
  new_path: string;
  reason: string;
  matched_by: string;
  tag_start_md_line: number;
  source_frame_ids: string[];
}

export interface StructuralAnomaly {
  type: string;
  severity: 'info' | 'warning' | 'critical' | string;
  file_path: string;
  detail: string;
  trimmed_lines?: number;
  max_blank_run?: number;
  brace_delta?: number;
}

export interface ScoreCategoryBreakdown {
  category: string;
  label: string;
  color: string;
  auto_resolved_count: number;
}

export interface PartScoreSummary {
  part_number: number;
  total_parts: number;
  part_name: string;
  files_count: number;
  fixed_lines_count: number;
  col0_risk_lines: number;
  raw_ocr_score_pct: number;
  correction_score_pct: number;
}

export interface FileScoreSummary {
  file_path: string;
  raw_ocr_score_pct: number;
  correction_score_pct: number;
  changed_lines: number;
  remaining_errors: number;
  renamed_from?: string | null;
}

export interface OcrAndCorrectionScores {
  raw_ocr_score_pct: number;
  raw_ocr_grade: string;
  correction_score_pct: number;
  correction_grade: string;
  combined_quality_score_pct: number;
  combined_grade: string;
  sub_scores: {
    clean_lines_pct: number;
    char_fidelity_pct: number;
    tag_boundary_fidelity_pct: number;
    indentation_integrity_pct: number;
    issue_resolution_rate_pct: number;
    compile_error_reduction_pct: number;
    compilable_files_pct: number;
  };
  counts: {
    total_files: number;
    files_modified: number;
    total_lines: number;
    changed_lines: number;
    total_fixes_applied: number;
    pre_compile_fixes: number;
    ast_compile_heals: number;
    filename_repairs: number;
    col0_risk_lines: number;
    structural_anomalies: number;
    remaining_compiler_errors: number;
  };
  category_breakdown: ScoreCategoryBreakdown[];
  per_part_scores: PartScoreSummary[];
  per_file_scores: Record<string, FileScoreSummary>;
  scored_at?: string;
}

export interface HierarchicalLineRecord {
  file_path: string;
  file_line: number;
  bundle_line: number;
  part_number: number;
  total_parts: number;
  part_name?: string;
  part_line: number;
  frame_id: string;
  page_index: number;
  image_gutter_line: number;
  gutter_bbox?: any;
  line_bbox?: any;
  col0_risk?: boolean;
  fix_count?: number;
  fixes_applied?: string[] | number;
  fix_rules?: string[];
  fix_categories?: string[];
}

export interface HierarchicalPartFile {
  normalized_path: string;
  renamed_from?: string | null;
  ext: string;
  tag_start_md_line: number;
  content_start_md_line: number;
  end_md_line: number;
  part_tag_start_line: number;
  part_content_start_line: number;
  part_end_line: number;
  file_line_count: number;
  expected_lines: number;
  actual_lines: number;
  markers_paired: boolean;
  all_metrics_match: boolean;
  source_frame_ids: string[];
  col0_risk_count: number;
  fixed_lines_count: number;
  total_fixes_count: number;
}

export interface HierarchicalPartEntry {
  part_number: number;
  total_parts: number;
  part_name: string;
  project_id?: string;
  bundle_start_line: number;
  bundle_end_line: number;
  line_count: number;
  files_count: number;
  mapped_file_lines: number;
  col0_risk_lines: number;
  fixed_lines_count: number;
  files: HierarchicalPartFile[];
}

export interface HierarchicalFrameSummary {
  frame_id: string;
  page_index: number;
  part_numbers: number[];
  file_paths: string[];
  mapped_lines_count: number;
  min_bundle_line?: number;
  max_bundle_line?: number;
}

export interface HierarchicalLineMap {
  hierarchy_version?: number;
  bundle?: {
    total_parts: number;
    total_bundle_lines: number;
    total_mapped_files: number;
    total_mapped_lines: number;
    total_correlated_frames: number;
  };
  parts?: HierarchicalPartEntry[];
  by_file?: Record<string, Record<string, HierarchicalLineRecord>>;
  by_bundle_line?: Record<string, HierarchicalLineRecord>;
  by_md_line?: Record<string, HierarchicalLineRecord>;
  by_part_line?: Record<string, HierarchicalLineRecord>;
  by_frame?: Record<string, HierarchicalFrameSummary>;
}

export interface PreCompileReport {
  status: string;
  executed_at?: string;
  enable_autofix?: boolean;
  enable_filename_normalization?: boolean;
  enable_col0_audit?: boolean;
  part_segments?: any[];
  filename_repairs?: FilenameRepair[];
  structural_anomalies?: StructuralAnomaly[];
  category_counts?: Record<string, number>;
  col0_risk_lines_count?: number;
  diff_files_count?: number;
  total_changed_lines?: number;
  total_fixes_applied?: number;
  diff_files?: DiffFileEntry[];
  scores?: OcrAndCorrectionScores;
}

export interface CrossSurfaceInspectorTarget {
  frameId?: string;
  lineNumber?: number;
  sourceLabel?: string;
}

export interface CrossSurfaceAnalyzerTarget {
  filePath?: string;
  fileLine?: number;
  bundleLine?: number;
  viewMode?: 'editor' | 'diff' | 'lineage' | 'bridge';
  projectId?: string;
  partNumber?: number;
}

export interface CrossSurfaceLineSync {
  /** Monotonically increasing sequence number for deduplication & echo-loop prevention */
  seq: number;
  /** Which surface originated this line selection change */
  source: 'ocr_inspector' | 'analyzer_reproduced_md' | 'analyzer_editor';
  /** Active project ID when emitted */
  projectId?: string;
  /** Source frame ID containing the gutter line */
  frameId?: string;
  /** Part number within a multi-part bundle (1-based) */
  partNumber?: number;
  /** Part-specific project ID */
  partProjectId?: string;
  /** Part-local gutter line number shown in the OCR frame */
  gutterLine?: number;
  /** Global stitched bundle markdown line number */
  bundleLine?: number;
  /** Normalized VFS relative file path */
  filePath?: string;
  /** 1-based line inside the VFS file (null for non-code markdown rows like tags/headings) */
  fileLine?: number | null;
}

export interface FileAttributeAuditItem {
  file_path: string;
  renamed_from?: string | null;
  part_number: number;
  tag_start_md_line: number;
  end_md_line: number;
  expected_size: number;
  raw_size: number;
  actual_size: number;
  size_delta: number;
  size_matches: boolean;
  expected_lines: number;
  raw_lines: number;
  actual_lines: number;
  lines_delta: number;
  lines_matches: boolean;
  expected_chars: number;
  raw_chars: number;
  actual_chars: number;
  chars_delta: number;
  chars_matches: boolean;
  disk_size?: number | null;
  disk_lines?: number | null;
  disk_chars?: number | null;
  disk_matches_vfs?: boolean | null;
  markers_paired: boolean;
  pre_compile_fixes_count: number;
  ts_errors_count: number;
  needs_correction: boolean;
  severity: 'critical' | 'warning' | 'minor' | 'matched' | string;
  reasons: string[];
  source_frame_ids: string[];
}

export interface BundleAttributeAudit {
  declared_total_project_files: number;
  extracted_files_count: number;
  missing_files_count: number;
  size_matched_count: number;
  lines_matched_count: number;
  chars_matched_count: number;
  all_attributes_matched_count: number;
  files_needing_correction_count: number;
  disk_verified_files_count: number;
  paired_markers_count: number;
  per_file_audit: FileAttributeAuditItem[];
}

export interface RootCauseAnalysisItem {
  file_path: string;
  file_line: number;
  column: number;
  code: string;
  message: string;
  part_number: number;
  part_project_id?: string;
  part_line: number;
  bundle_line: number;
  image_gutter_line: number;
  frame_id: string;
  page_index: number;
  image_exists_on_disk: boolean;
  root_cause_category: string;
  root_cause_summary: string;
  solution_proposed: string;
  solution_applied?: string | null;
  healed_via: string;
  resolved: boolean;
  before: string;
  after: string;
  attribute_deltas: {
    size_delta: number;
    lines_delta: number;
    chars_delta: number;
  };
}

export interface ReproducedMarkdownRow {
  bundle_line: number;
  part_number: number;
  part_line: number;
  image_gutter_line: number;
  file_line: number | null;
  kind: 'heading' | 'start_tag' | 'fence_open' | 'code' | 'fence_close' | 'end_tag' | 'context' | string;
  raw_text: string;
  vfs_text: string | null;
  changed: boolean;
  frame_id: string;
  page_index: number;
  part_project_id?: string;
  has_fix: boolean;
  has_ts_error: boolean;
}

export interface ReproducedMarkdownBlock {
  status: string;
  project_id: string;
  file_path: string;
  part_number: number;
  tag_start_md_line: number;
  end_md_line: number;
  window_start_bundle_line?: number;
  window_end_bundle_line?: number;
  expected_size: number;
  actual_size: number;
  expected_lines: number;
  actual_lines: number;
  expected_chars: number;
  actual_chars: number;
  total_file_lines: number;
  truncated: boolean;
  rows: ReproducedMarkdownRow[];
}
