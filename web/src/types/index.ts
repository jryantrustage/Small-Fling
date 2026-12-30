export interface CodescanAttributeCheck {
  expected: number | string;
  actual: number | string;
  sandbox_actual?: number | string;
  delta?: number;
  matched: boolean;
}

export interface FileValueTriageInfo {
  value_tier: 'high' | 'medium' | 'low_value' | 'non_reproducible';
  should_alert: boolean;
  alert_category?: string;
  severity?: 'high' | 'medium' | 'info' | 'none';
  recommended_action?: 'skip_recommended' | 'review' | 'keep';
  reason?: string;
  swarm_profile?: string;
  swarm_profile_label?: string;
  estimated_pages_saved?: number;
  estimated_seconds_saved?: number;
}

export interface FileSwarmStats {
  status: string;
  compared: number;
  matched: number;
  mismatched: number;
  accuracy_pct: number;
  map_accurate: boolean;
  sandbox_exists: boolean;
  sandbox_path?: string;
  sandbox_lines: number;
  sandbox_bytes: number;
  sandbox_chars?: number;
  sandbox_matched: boolean;
  swarm_profile?: string;
  swarm_profile_label?: string;
  specialist_fixes?: number;
  syntax_valid?: boolean | null;
  syntax_error?: string;
  value_tier?: string;
  value_alert?: boolean;
  value_alert_category?: string;
  value_alert_reason?: string;
  value_recommended_action?: string;
  duration_ms?: number;
  completed_at?: string;
}

export type P0VerificationStatus = 'undetermined' | 'matched' | 'partial' | 'error';

export interface DirectoryStructureFileRange {
  path: string;
  normalized_path?: string;
  short_name: string;
  start_line: number;
  end_line: number;
  has_line_range?: boolean;
  md_line?: number;
}

export interface DirectoryStructureData {
  source?: string;
  map_file_name?: string;
  has_directory_structure?: boolean;
  directory_structure_complete?: boolean;
  start_md_line?: number;
  end_md_line?: number;
  raw_tree?: string;
  file_ranges?: DirectoryStructureFileRange[];
  file_count?: number;
  ranged_file_count?: number;
  header_files_in_part?: number;
  count_matched?: boolean;
  verification_status?: P0VerificationStatus;
  match_pct?: number;
}

export interface P0PartVerificationData {
  source?: string;
  map_file_name?: string;
  map_frames_captured?: number;
  map_end_line?: number;
  overall_status?: P0VerificationStatus;
  header_status?: P0VerificationStatus;
  header_match_pct?: number;
  dir_tree_status?: P0VerificationStatus;
  dir_tree_match_pct?: number;
  dir_tree_completed?: boolean;
  codescan_index_status?: P0VerificationStatus;
  codescan_index_match_pct?: number;
  p0_file_counts?: {
    total?: number;
    matched?: number;
    partial?: number;
    error?: number;
    undetermined?: number;
  };
  stop_gate_triggered?: boolean;
  codescan_index_end_line?: number;
  discrepancies?: string[];
  error?: string | null;
}

export interface CodescanIndexEntry {
  file_number: number;
  path: string;
  normalized_path: string;
  short_name: string;
  dir_path?: string;
  start_line: number;
  end_line: number;
  lines: number;
  size: number;
  type?: string;
  chars?: number;
  skipped?: boolean;
  skip_reason?: string;
  auto_skipped?: boolean;
  auto_skipped_master?: boolean;
  master_file_id?: string | null;
  master_disk_path?: string;
  platform_project_id?: string;
  platform_normalized_path?: string;
  change_status?: 'unchanged_master_match' | 'unchanged_skip' | 'modified' | 'new' | 'unconfirmed_master' | string;
  force_recapture?: boolean;
  verification_status: 'pending' | 'undetermined' | 'matched' | 'partial' | 'mismatch' | 'error' | 'skipped';
  p0_verification_status?: P0VerificationStatus;
  p0_match_pct?: number;
  p0_mismatch_reasons?: string[];
  index_populated?: boolean;
  dir_structure_matched?: boolean;
  dir_start_line?: number;
  dir_end_line?: number;
  dir_range_aligned?: boolean;
  scanned?: boolean;
  markers_paired?: boolean;
  start_marker_detected?: boolean;
  actual_start_line?: number;
  actual_end_line?: number;
  actual_lines?: number;
  actual_size?: number;
  actual_chars?: number;
  actual_type?: string;
  attribute_checks?: Record<string, CodescanAttributeCheck>;
  mismatch_reasons?: string[];
  source_frame_ids?: string[];
  source?: string;
  swarm_status?: string;
  swarm_stats?: FileSwarmStats;
  value_triage?: FileValueTriageInfo | null;
}

export interface CodescanIndexSummary {
  total: number;
  matched: number;
  mismatch: number;
  skipped?: number;
  pending: number;
  has_index: boolean;
}

export interface PlatformLatestScanSummary {
  scan_id: string | null;
  bundle_id: string | null;
  bundle_name: string | null;
  map_file_name?: string | null;
  unchanged_skipped: number;
  modified: number;
  new: number;
  unconfirmed_master?: number;
  total_files?: number;
  estimated_lines_saved?: number;
  created_at?: string | null;
}

export type PlatformRepoKind =
  | 'frontend_root'
  | 'ui_library'
  | 'microservice'
  | 'internal_package'
  | 'generator'
  | 'mock_adapter'
  | 'tool';

export type PlatformRelationType =
  | 'root'
  | 'api_call'
  | 'package_dep'
  | 'mock_adapter'
  | 'shared_lib'
  | 'manual';

export type PlatformSourceStatus = 'captured' | 'partial' | 'awaiting_source';

export interface PlatformProjectLinkItem {
  link_id: string;
  source_project_id: string;
  target_project_id: string;
  link_type: Exclude<PlatformRelationType, 'root'>;
  reference_name: string;
  source_file_path: string;
  auto_discovered: boolean;
  metadata?: Record<string, any>;
  created_at?: string | null;
  updated_at?: string | null;
}

export interface PlatformProjectDashboardItem {
  platform_project_id: string;
  slug: string;
  display_name: string;
  path_aliases: string[];
  parent_project_id?: string | null;
  repo_kind?: PlatformRepoKind;
  relation_type?: PlatformRelationType;
  package_name?: string;
  api_env_var?: string;
  source_status?: PlatformSourceStatus;
  sort_order?: number;
  is_canonical?: boolean;
  discovered_from?: Record<string, any>;
  outgoing_links?: PlatformProjectLinkItem[];
  incoming_links?: PlatformProjectLinkItem[];
  total_master_files: number;
  confirmed_100pct_count: number;
  total_lines: number;
  total_bytes: number;
  total_chars?: number;
  last_confirmed_at?: string | null;
  last_scan_at?: string | null;
  latest_scan_summary: PlatformLatestScanSummary;
}

export interface PlatformHierarchyTreeNode extends PlatformProjectDashboardItem {
  depth: number;
  ancestor_ids: string[];
  child_count: number;
  descendant_count: number;
  subtree_master_files: number;
  subtree_confirmed_count: number;
  subtree_total_lines: number;
  subtree_total_bytes: number;
  awaiting_source_descendants: number;
  children: PlatformHierarchyTreeNode[];
}

export interface PlatformHierarchyResponse {
  status: string;
  root_project_id: string | null;
  roots: PlatformHierarchyTreeNode[];
  projects: PlatformProjectDashboardItem[];
  links: PlatformProjectLinkItem[];
  totals: {
    total_projects: number;
    captured_projects: number;
    awaiting_source_projects: number;
    total_master_files: number;
    confirmed_100pct_count: number;
    total_lines: number;
    total_bytes: number;
    total_links: number;
  };
}

export interface PlatformProjectFileItem {
  master_file_id?: string | null;
  platform_project_id: string;
  normalized_path: string;
  full_path?: string;
  dir_path: string;
  file_name?: string;
  ext: string;
  verified_lines: number;
  verified_bytes: number;
  verified_chars: number;
  scan_lines?: number;
  scan_bytes?: number;
  scan_chars?: number;
  is_100pct_confirmed: boolean;
  last_change_status: string;
  auto_skipped: boolean;
  confirmed_at?: string | null;
  master_disk_path?: string;
  content_sha256?: string;
  source_bundle_id?: string | null;
  source_project_id?: string | null;
  last_verified_scan_id?: string | null;
  scan_id?: string | null;
  part_number?: number | null;
  start_line?: number | null;
  end_line?: number | null;
}

export interface PlatformScanDiffFileItem {
  audit_id?: string;
  platform_project_id: string;
  normalized_path: string;
  dir_path: string;
  file_name: string;
  ext: string;
  project_id?: string | null;
  part_number?: number | null;
  start_line: number;
  end_line: number;
  change_status: string;
  auto_skipped: boolean;
  master_file_id?: string | null;
  is_100pct_confirmed: boolean;
  confirmed_at?: string | null;
  scan_lines: number;
  scan_bytes: number;
  scan_chars: number;
  master_lines: number | null;
  master_bytes: number | null;
  master_chars: number | null;
  lines_delta: number;
  bytes_delta: number;
  chars_delta: number;
  changed_attributes: string[];
}

export interface PlatformScanDiffResponse {
  status: string;
  scan_id: string;
  bundle_id: string;
  bundle_name: string;
  map_file_name: string;
  created_at: string;
  total_parts: number;
  total_files: number;
  summary: {
    total_files: number;
    unchanged_skipped: number;
    modified: number;
    new: number;
    unconfirmed_master: number;
    estimated_lines_saved: number;
  };
  files: PlatformScanDiffFileItem[];
  modified_files: PlatformScanDiffFileItem[];
}

export interface ProjectData {
  id: string;
  name: string;
  description: string;
  target_total_lines: number;
  status: string;
  is_active: number;
  created_at: string;
  updated_at: string;
  frame_count?: number;
  line_count?: number;
  min_line?: number | null;
  max_line?: number | null;
  device_model?: string;
  device_name?: string;
  device_serial?: string;
  target_dpi?: number;
  display_width?: number;
  display_height?: number;
  display_id?: number;
  lines_per_page?: number;
  step_size?: number;
  scroll_padding_lines?: number;
  arrow_count_init?: number;
  arrow_count_step?: number;
  settle_delay_ms?: number;
  lock_device?: number | boolean;
  hid_config_json?: string;
  hid_config?: any;
  project_download_count?: number;
  markdown_download_count?: number;
  verified_lines?: number;
  total_lines?: number;
  bundle_id?: string;
  bundle_name?: string;
  part_number?: number;
  total_parts?: number;
  part_file_name?: string;
  tech_stack_folder?: string;
  stack_part_number?: number;
  stack_total_parts?: number;
  category_folder?: string;
  is_bundle_part?: boolean;
  declared_files_in_part?: number;
  files_in_part?: number;
  total_project_files?: number;
  declared_part_size_kb?: number;
  part_size_kb?: number;
  declared_part_size_bytes?: number;
  part_size_bytes?: number;
  declared_part_lines?: number;
  declared_lines?: number;
  declared_part_chars?: number;
  declared_chars?: number;
  part_header?: Record<string, any> | null;
  directory_structure?: DirectoryStructureData | null;
  p0_verification?: P0PartVerificationData | null;
  codescan_index?: CodescanIndexEntry[];
  codescan_index_summary?: CodescanIndexSummary;
}

export interface ProjectBundleGroup {
  type: 'bundle' | 'single';
  bundle_id: string;
  bundle_name: string;
  parts: ProjectData[];
  project?: ProjectData;
  total_parts_count: number;
  expected_total_parts?: number;
  total_frames: number;
  total_lines: number;
  verified_lines: number;
  project_download_count: number;
  markdown_download_count: number;
  is_active: boolean;
  active_part?: ProjectData | null;
}

export interface LineData {
  line_number: number;
  gutter_number?: number;
  text: string;
  is_blank: boolean;
  is_wrapped?: boolean;
  wrapped_line_count?: number;
  status: string;
  frame_id: string;
  sources?: string[];
  confidence?: number;
  notes: string;
  updated_at: string;
}

export interface WrapTelemetry {
  is_zero_gutter: boolean;
  parent_line: number;
  raw_top_line?: number;
  line_clamped_from_leak?: boolean;
  wrap_subpage: number;
  pd_from_parent: number;
  pd_from_top: number;
  visual_rows_from_parent?: number;
  step_unit?: string;
  overlap_up_arrows?: number;
  top_text_anchor?: string;
  bottom_text_anchor?: string;
  target_top_text_anchor?: string;
  est_chars_offset?: number;
  est_char_start?: number;
  est_char_end?: number;
  line_expected_chars?: number;
  declared_part_chars?: number;
  file_name?: string;
  stitch_overlap_rows?: number | null;
  baked_in_image?: boolean;
  gutter_badge: string;
  top_pd_badge: string;
}

export interface FrameData {
  frame_id: string;
  filename: string;
  top_line: number;
  safe_bottom_line?: number;
  bottom_line: number;
  page_index: number;
  file_size: number;
  status: string;
  created_at: string;
  extracted_line_count: number;
  custom_offset_y?: number;
  model_used?: string;
  arrow_count?: number;
  image_available?: boolean;
  is_map_frame?: boolean;
  thumbnail_url?: string;
  image_url?: string;
  map_file_name?: string;
  is_wrapped_continuation?: boolean;
  wrap_telemetry?: WrapTelemetry | null;
  detected_part_header?: Record<string, any> | null;
  codescan_starts?: Array<Record<string, any>>;
  codescan_ends?: Array<Record<string, any>>;
  token_usage?: {
    prompt_tokens: number;
    candidates_tokens: number;
    total_tokens: number;
  };
}

export interface RecaptureItem {
  line_number: number;
  reason: string;
  requested_at: string;
}

export interface TokenStats {
  total_prompt_tokens: number;
  total_candidates_tokens: number;
  total_tokens: number;
  total_api_calls: number;
  estimated_cost_usd: number;
  mobile_tokens?: {
    prompt_tokens: number;
    candidates_tokens: number;
    total_tokens: number;
  };
}

export interface BoundingBoxItem {
  x: number;
  y: number;
  width: number;
  height: number;
  line_number?: number;
  text_snippet?: string;
}

export interface FrameBoundingBoxes {
  first_line?: BoundingBoxItem;
  last_line?: BoundingBoxItem;
  wrapped_lines?: BoundingBoxItem[];
}

export interface AlignmentBox {
  name: string;
  color: string;
  hex: string;
  passed: boolean;
  dismissed?: boolean;
  status?: 'PASSED' | 'FAILED' | 'PASSED (DISMISSED)';
  detected_value?: string;
  expected?: string;
  details?: string;
  text?: string;
  line_number?: number;
  icon?: string;
  luminance?: number;
  box_px: [number, number, number, number];
  box_norm: [number, number, number, number];
}

export interface ClassifierIssue {
  classifier_id: string;
  issue_detected: boolean;
  issue_name: string;
  fix_name: string;
  severity: string;
  confidence: number;
  details?: string;
  dismissed?: boolean;
  target_coordinates?: [number, number];
  metadata?: Record<string, any>;
}

export interface ClassifierReport {
  has_issues: boolean;
  issue_count: number;
  issues: ClassifierIssue[];
  registered_classifiers?: Array<{
    id: string;
    issue_description: string;
    fix_description: string;
    severity: string;
  }>;
  auto_fix_enabled?: boolean;
}

export interface MultipartExportRecord {
  project_id: string;
  project_name: string;
  file_name: string;
  part_number?: number | null;
  base_prefix?: string;
  line_count: number;
  max_line: number;
  file_size_bytes: number;
  export_path: string;
  exported_at: string;
  download_count?: number;
}

export interface PredeterminedBundlePart {
  file_name: string;
  part_number: number;
  stack_part_number?: number;
  stack_total_parts?: number;
  tech_stack_folder?: string;
  category_folder?: string;
  total_parts?: number;
  scope_label?: string;
  base_prefix?: string;
  visual_row_index?: number;
  tap_coords?: [number, number];
  status?: 'completed' | 'scanning' | 'pending' | string;
  project_id?: string;
  files_in_part?: number;
  total_project_files?: number;
  part_size_kb?: number;
  part_size_bytes?: number;
  declared_lines?: number;
  expected_markdown_lines?: number;
  declared_chars?: number;
  target_total_lines?: number;
  part_title_tag?: string;
  source?: string;
  map_file_name?: string;
  map_frames_captured?: number;
  header_verified?: boolean;
  frame_count?: number;
  directory_structure?: DirectoryStructureData | null;
  directory_structure_file_count?: number;
  p0_verification?: P0PartVerificationData | null;
  codescan_index?: CodescanIndexEntry[];
  codescan_index_summary?: CodescanIndexSummary;
}

export interface BundleMapAuditCheck {
  id: string;
  label: string;
  passed: boolean;
  detail: string;
  severity: 'ok' | 'warning' | 'error' | string;
}

export interface BundleMapAuditReport {
  passed: boolean;
  integrity_pct: number;
  checks_passed: number;
  checks_total: number;
  coverage_pct: number;
  total_expected_lines: number;
  captured_unique_lines: number;
  gap_count?: number;
  missing_lines_count: number;
  missing_line_ranges: Array<[number, number]>;
  discrepancies: string[];
  warnings: string[];
  checks: BundleMapAuditCheck[];
}

export interface BundleMapSummary {
  bundle_id: string;
  bundle_name: string;
  map_file_name: string;
  map_files?: string[];
  map_snapshot_path?: string;
  map_size_bytes?: number;
  map_size_kb?: number;
  map_frames_captured?: number;
  stitched_lines_count?: number;
  map_start_line?: number;
  map_end_line?: number;
  map_eof_total_lines?: number;
  offline_overlay_detected?: boolean;
  eof_probe_method?: string;
  duplicates_skipped?: number;
  gap_count?: number;
  capture_gap_count?: number;
  missing_lines_count?: number;
  gap_ranges?: Array<[number, number]>;
  reposition_count?: number;
  surgical_fills_count?: number;
  pre_ocr_gate_passed?: boolean;
  ocr_blocked_by_gaps?: boolean;
  stop_gate_triggered?: boolean;
  stop_gate_reason?: string;
  parse_mode?: string;
  ocr_lines_source?: string;
  total_parts?: number;
  verified_parts_count?: number;
  failed_parts_count?: number;
  total_project_files?: number;
  total_lines?: number;
  total_bundle_lines?: number;
  total_chars?: number;
  total_bundle_chars?: number;
  total_size_bytes?: number;
  total_bundle_size_bytes?: number;
  total_bundle_size_kb?: number;
  total_retries?: number;
  has_snapshot?: boolean;
  has_map_frames?: boolean;
  live_capturing?: boolean;
  needs_reocr?: boolean;
  audit?: BundleMapAuditReport | null;
  captured_at?: string;
}

export interface BundleMapFrame {
  page_index: number;
  frame_id: string;
  filename: string;
  file_path?: string;
  file_size?: number;
  image_url: string;
  thumbnail_url: string;
  top_line: number;
  safe_bottom_line?: number;
  bottom_line: number;
  lines_count: number;
  has_codescan_map_start?: boolean;
  has_codescan_map_end?: boolean;
  captured_at?: string;
  exists?: boolean;
}

export interface BundleMapOcrLine {
  line_number: number;
  text: string;
  confidence?: number;
  frame_id?: string;
  page_index?: number;
}

export interface BundleMapArtifact {
  status: string;
  found: boolean;
  needs_reocr?: boolean;
  bundle_id: string;
  bundle_name: string;
  map_file_name: string;
  map_files: string[];
  map_snapshot_path?: string;
  captured_at?: string;
  parse_mode?: string;
  ocr_lines_source?: string;
  stop_gate_triggered?: boolean;
  stop_gate_reason?: string;
  map_start_line?: number;
  map_end_line?: number;
  map_eof_total_lines?: number;
  offline_overlay_detected?: boolean;
  eof_probe_method?: string;
  duplicates_skipped?: number;
  gap_count?: number;
  capture_gap_count?: number;
  missing_lines_count?: number;
  gap_ranges?: Array<[number, number]>;
  reposition_count?: number;
  surgical_fills_count?: number;
  pre_ocr_gate_passed?: boolean;
  ocr_blocked_by_gaps?: boolean;
  map_size_bytes?: number;
  map_size_kb?: number;
  audit?: BundleMapAuditReport | null;
  totals: {
    total_parts: number;
    total_project_files: number;
    total_lines: number;
    total_chars: number;
    total_size_bytes: number;
    total_size_kb: number;
    total_size_label?: string;
    map_frames_captured: number;
    stitched_lines_count: number;
  };
  map_frames: BundleMapFrame[];
  ocr_map_lines: BundleMapOcrLine[];
  stitched_markdown: string;
  recreated_map_json: Record<string, any>;
  parts: Array<Record<string, any>>;
}

export interface BundleTotalsSummary {
  source?: string;
  map_file_name?: string;
  map_files?: string[];
  map_snapshot_path?: string;
  map_size_bytes?: number;
  map_size_kb?: number;
  map_frames_captured?: number;
  stitched_lines_count?: number;
  parse_mode?: string;
  stop_gate_triggered?: boolean;
  map_start_line?: number;
  map_end_line?: number;
  total_parts?: number;
  inspected_parts_count?: number;
  total_project_files?: number;
  sum_files_across_parts?: number;
  total_bundle_size_kb?: number;
  total_bundle_size_bytes?: number;
  total_bundle_lines?: number;
  total_bundle_chars?: number;
}

export interface MultipartBundleState {
  auto_chain_enabled: boolean;
  is_multipart: boolean;
  bundle_id?: string;
  base_prefix: string;
  folder_name?: string;
  map_file_name?: string;
  map_file?: Record<string, any> | null;
  map_files?: Array<Record<string, any>>;
  bundle_map_summary?: BundleMapSummary | null;
  category_folder?: string;
  tech_stack_folders?: string[];
  active_tech_stack_folder?: string;
  onedrive_folder_path?: string[];
  current_part?: number | null;
  total_parts?: number | null;
  active_file_name?: string | null;
  last_opened_file?: string | null;
  next_part_number?: number | null;
  next_file_name?: string | null;
  available_parts?: number[];
  predetermined_parts?: PredeterminedBundlePart[];
  bundle_totals?: BundleTotalsSummary;
  exported_parts?: MultipartExportRecord[];
  transition_status?: string;
  last_transition_message?: string;
  bundle_completed?: boolean;
  updated_at?: string | null;
}

export interface AlignmentData {
  status: string;
  is_aligned: boolean;
  device_connected?: boolean;
  reason?: string | null;
  missing?: string[];
  first_line_number?: number;
  last_line_number?: number;
  character_tracking_mode?: boolean;
  wrap_telemetry?: WrapTelemetry | null;
  file_name?: string;
  is_multipart?: boolean;
  part_number?: number | null;
  total_parts?: number | null;
  next_part_number?: number | null;
  next_file_name?: string | null;
  back_button_coords?: [number, number] | null;
  multipart_info?: {
    is_multipart?: boolean;
    base_prefix?: string;
    part_number?: number | null;
    total_parts?: number | null;
    next_part_number?: number | null;
    next_file_name?: string | null;
    extension?: string;
  };
  boxes?: Record<string, AlignmentBox>;
  resolution?: { width: number; height: number };
  orientation?: 'landscape' | 'portrait';
  aspect_ratio?: number;
  dpi_factor?: number;
  timestamp?: string | null;
  classifiers?: ClassifierReport;
  classifier_issues?: ClassifierIssue[];
  dismissed?: string[];
}

export interface DeviceItem {
  serial: string;
  status: string;
  model: string;
  displayName?: string;
  raw?: string;
}

export interface DeviceProfile {
  id: string;
  name?: string;
  displayName?: string;
  display_name?: string;
  model_name?: string;
  manufacturer?: string;
  serial?: string;
  target_dpi?: number;
  display_width?: number;
  display_height?: number;
  display_id?: number;
  lines_per_page: number;
  step_size: number;
  scroll_padding_lines?: number;
  arrow_count_init?: number;
  arrow_count_step?: number;
  settle_delay_ms?: number;
  hid_config?: {
    ctrl_key?: number;
    home_key?: number;
    end_key?: number;
    down_key?: number;
    repeat_delay_ms?: number;
    action_settle_ms?: number;
    scroll_padding_lines?: number;
    arrow_count_init?: number;
    arrow_count_step?: number;
    dispatch_method?: string;
  };
  is_active?: number;
}

export interface DeviceHardwareSpecs {
  model: string;
  manufacturer: string;
  serial: string;
  display_id: number;
  physical_resolution: string;
  override_resolution: string | null;
  display_width: number;
  display_height: number;
  physical_dpi: number;
  override_dpi: number | null;
  active_dpi: number;
  dpi_factor: number;
  lines_per_page: number;
  step_size: number;
  scroll_padding_lines: number;
  arrow_count_init: number;
  arrow_count_step: number;
  settle_delay_ms: number;
  hid_config: {
    ctrl_key?: number;
    home_key?: number;
    end_key?: number;
    down_key?: number;
    ctrl_keycode?: number;
    home_keycode?: number;
    end_keycode?: number;
    down_keycode?: number;
    repeat_delay_ms?: number;
    action_settle_ms?: number;
    key_repeat_delay_ms?: number;
    settle_delay_ms?: number;
    scroll_padding_lines?: number;
    arrow_count_init?: number;
    arrow_count_step?: number;
    dispatch_method?: string;
  };
}

export interface DeviceInfoData {
  status: string;
  connected: boolean;
  active_serial: string | null;
  active_model: string;
  device_model: 'pixel_8' | 'pixel_10';
  disable_device_fallback?: boolean;
  disabled_devices?: string[];
  profile: DeviceProfile;
  available_profiles: DeviceProfile[];
  target_serial: string | null;
  devices: DeviceItem[];
  pixel_8_address?: string;
  pixel_10_address?: string;
  pixel_8_pairing_address?: string | null;
  pixel_10_pairing_address?: string | null;
  mdns_discovery?: {
    pixel_8_connect_address?: string | null;
    pixel_8_pairing_address?: string | null;
    pixel_8_service_name?: string | null;
    pixel_10_connect_address?: string | null;
    pixel_10_pairing_address?: string | null;
    pixel_10_service_name?: string | null;
    services?: Array<{
      service_name: string;
      service_type: string;
      address: string;
      device_model?: string | null;
    }>;
  };
  pixel_8_available?: boolean;
  pixel_10_available?: boolean;
  cached_addresses?: {
    pixel_8?: string;
    pixel_10?: string;
    last?: string;
  };
  displays: {
    desktop: boolean;
    phone: boolean;
  };
}

export interface ProcessAttributeItem {
  name: string;
  label?: string;
  pid: string | number;
  ppid?: string | number;
  user: string;
  rss_kb?: number;
  rss_mb?: string | number;
  activity?: string;
  is_focused: boolean;
}

export interface LiveViewMeta {
  timestamp: string;
  live_mode: 'desktop' | 'phone';
  device: {
    serial: string | null;
    model: string;
    target_serial?: string | null;
    connected: boolean;
  };
  display: {
    name: string;
    display_id?: string;
    mode: string;
    resolution: string;
    fps?: number;
    rotation?: number;
    state?: string;
  };
  processes: {
    focused_app?: string;
    focused_window?: string;
    running_processes: ProcessAttributeItem[];
    keyboard_status?: {
      ime_visible: boolean;
      hard_keyboard_suppressed: boolean;
    };
  };
  gutter_stats: {
    first_line_number: number;
    last_line_number: number;
    visible_lines: number;
    alignment_status: string;
    is_aligned: boolean;
    file_name?: string;
    dark_mode?: boolean;
    edit_mode?: boolean;
    line_range?: string;
    boxes?: {
      first_line?: AlignmentBox;
      last_line?: AlignmentBox;
    };
  };
}

export interface ConnectedDisplay {
  displayId: number;
  name: string;
  uniqueId?: string;
  width: number;
  height: number;
  refreshRate: number;
  category: 'INTERNAL' | 'PRESENTATION' | string;
  isExternal: boolean;
  isPrimary: boolean;
}

export interface KioskTelemetry {
  connected: boolean;
  serial: string | null;
  lock_status: 'UNLOCKED' | 'PINNED' | 'LOCKED_TASK_EXTERNAL';
  kiosk_mode: 'freeform' | 'mirrored' | 'kiosk';
  target_display_id: number;
  locked_package: string;
  locked_target_type?: 'markdown_viewer' | 'teams_app' | 'generic' | 'none';
  locked_task_id: number;
  is_markdown_viewer_active?: boolean;
  markdown_viewer_task_id?: number | null;
  teams_app_task_id?: number | null;
  top_activity?: string | null;
  foreground_package: string;
  device_owner_active: boolean;
  active_admin_active: boolean;
  displays: ConnectedDisplay[];
  active_display_count: number;
  external_resolution?: string;
  desktop_mode_enabled?: boolean;
  desktop_keyboard_prohibited?: boolean;
  mouse_display_id?: number;
  peripheral_restrictions: {
    suppress_hotkeys: boolean;
    disable_status_bar: boolean;
    prevent_sleep: boolean;
  };
}

export interface TelemetryEvent {
  id: string;
  timestamp: string;
  /** Epoch milliseconds when the event was received (used for per-frame trace windows). */
  ts?: number;
  category: 'PACER' | 'FRAME' | 'OCR' | 'WS' | 'SYSTEM' | 'ERROR';
  message: string;
  data?: any;
  dag?: 'markdown_file_change' | 'initialize' | 'capture_entire_markdown' | 'position_navigation' | 'verify_assemble' | 'post_capture_analyzer' | 'system' | 'all';
  device?: string;
  nodeId?: string;
  level?: 'info' | 'warning' | 'error' | 'success';
  traceInsights?: string[];
  troubleshootingSteps?: Array<{ step: number; title: string; description: string; action?: string; action_label?: string }>;
  markdownPrompt?: string;
  statusCode?: number | string;
}

export interface DesktopVerificationInfo {
  status: string;
  desktop_mode_enabled: boolean;
  desktop_keyboard_prohibited?: boolean;
  os_desktop_mode_ready?: boolean;
  hardware_connected?: boolean;
  usb_connected?: boolean;
  hot_plug_detect?: boolean;
  dp_lanes?: number;
  external_display_id?: number | null;
  resolution?: string | null;
  mouse_display_id?: number;
  verification_status?: 'CONNECTED' | 'ARMED_AWAITING_CABLE' | 'DISABLED_PHONE_MODE';
  diagnostic_advice?: string;
  message?: string;
  settings_breakdown?: {
    secure_desktop_mode?: boolean;
    enable_freeform_support?: boolean;
    force_desktop_mode_on_external?: boolean;
    force_resizable_activities?: boolean;
    force_allow_on_external?: boolean;
    enable_non_resizable_multi_window?: boolean;
    override_desktop_experience?: boolean;
    override_desktop_mode?: boolean;
  };
  developer_option_status?: {
    is_eligible?: boolean;
    switch_checked?: boolean;
    switch_enabled?: boolean;
    explanation?: string;
  };
}

export interface PhaseProgressMetric {
  pct: number;
  completed: number;
  total: number;
  status: 'pending' | 'in_progress' | 'completed' | string;
  frames_count?: number;
  recreated?: number;
  matched?: boolean;
  markers_paired?: boolean;
  accuracy_pct?: number;
}

export interface HierarchyPhases {
  image_capture: PhaseProgressMetric;
  ocr_inspect: PhaseProgressMetric;
  sandbox_ide: PhaseProgressMetric;
}

export interface FileHierarchyProgress {
  file_number: number;
  name: string;
  dir_path: string;
  path: string;
  normalized_path: string;
  start_line: number;
  end_line: number;
  expected_lines: number;
  expected_bytes: number;
  swarm_status: string;
  overall_pct: number;
  phases: HierarchyPhases;
}

export interface PartHierarchyProgress {
  project_id: string;
  bundle_id: string;
  bundle_name: string;
  part_number: number;
  total_parts: number;
  name: string;
  file_name: string;
  status: string;
  is_active: boolean;
  overall_pct: number;
  phases: HierarchyPhases;
  files_reproduction: {
    total_files: number;
    overall_pct: number;
    phases: HierarchyPhases;
  };
  files?: FileHierarchyProgress[];
}

export interface BundleHierarchyProgress {
  bundle_id: string;
  name: string;
  is_bundle: boolean;
  is_active: boolean;
  overall_pct: number;
  phases: HierarchyPhases;
  parts_reproduction: {
    completed_parts: number;
    created_parts: number;
    total_parts: number;
    overall_pct: number;
    phases: HierarchyPhases;
  };
  files_reproduction: {
    total_files: number;
    overall_pct: number;
    phases: HierarchyPhases;
  };
  parts: PartHierarchyProgress[];
}

export interface ProjectHierarchyProgressResponse {
  status?: string;
  session_id: string;
  session_description?: string;
  session_short_description?: string;
  projects_count: number;
  bundles_count: number;
  overall_reproduction: {
    overall_pct: number;
    total_projects: number;
    total_parts: number;
    total_files: number;
    phases: HierarchyPhases;
  };
  bundles: BundleHierarchyProgress[];
}

export type PlatformFileStatusFilter = 'all' | 'confirmed' | 'auto_skipped' | 'modified' | 'new';
