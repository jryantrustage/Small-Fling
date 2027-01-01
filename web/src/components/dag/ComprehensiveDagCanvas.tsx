import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  Camera,
  Check,
  CheckCircle2,
  ChevronDown,
  Circle,
  Database,
  Eye,
  GitBranch,
  HardDrive,
  Layers,
  Link2,
  Maximize2,
  Play,
  RefreshCw,
  RotateCw,
  ShieldAlert,
  ShieldCheck,
  Sliders,
  Smartphone,
  Square,
  Wrench,
  XCircle,
  Zap,
  ZoomIn,
  ZoomOut,
} from 'lucide-react';
import type {
  DagDataStoreStats,
  DagGroup,
  DagStatusData,
  NodeLiveStatus,
  OcrAndCorrectionScores,
  TeamsPinGuardState,
  TroubleshootingStepState,
} from '../../types/dag';
import { NODES_METADATA } from '../../types/dag';
import type { ProjectData } from '../../types';

export type PipelineGroupCode = 'G1' | 'G2' | 'G3' | 'G4' | 'G5' | 'R';
export type GroupScopeFilter = 'all' | PipelineGroupCode;

export type DagInspectionTarget =
  | { kind: 'node'; nodeId: string }
  | { kind: 'connector'; from: string; to: string };

export interface AtomicActionSpec {
  key: string;
  label: string;
  handler: string;
}

export interface NodeCanvasPlacement {
  id: string;
  groupCode: PipelineGroupCode;
  x: number;
  y: number;
  w: number;
  h: number;
  triggerTag: string;
  reads: string[];
  writes: string[];
  actions: AtomicActionSpec[];
}

export interface GroupStageBox {
  code: PipelineGroupCode;
  groupId: DagGroup;
  title: string;
  strategy: string;
  accent: string;
  x: number;
  y: number;
  w: number;
  h: number;
}

export interface TriggerNodeBox {
  id: string;
  title: string;
  subtitle: string;
  accent: string;
  x: number;
  y: number;
  w: number;
  h: number;
  targets: string[];
}

export interface DataStoreBox {
  id: string;
  title: string;
  tables: string;
  engine: 'SQLite' | 'Stage DB' | 'SQLite + Disk' | 'SQLite + WS';
  accent: string;
  x: number;
  y: number;
  w: number;
  h: number;
  writers: string[];
  readers: string[];
  actionLabel?: string;
}

const CANVAS_W = 1680;
const CANVAS_H = 1044;

export const GROUP_STAGES: GroupStageBox[] = [
  {
    code: 'G1',
    groupId: 'bundle_map_acquisition',
    title: 'G1 · Bundle & Map Acquisition (_map.md)',
    strategy: 'decoupled_capture_then_ocr',
    accent: '#a78bfa',
    x: 20,
    y: 148,
    w: 544,
    h: 312,
  },
  {
    code: 'G2',
    groupId: 'part_initialization',
    title: 'G2 · Init Part',
    strategy: '',
    accent: '#60a5fa',
    x: 598,
    y: 148,
    w: 224,
    h: 312,
  },
  {
    code: 'G3',
    groupId: 'part_capture_alignment',
    title: 'G3 · Capture & Zero-Skip Alignment (Fast Burst)',
    strategy: 'decoupled_burst_capture',
    accent: '#34d399',
    x: 856,
    y: 148,
    w: 804,
    h: 312,
  },
  {
    code: 'G4',
    groupId: 'part_ocr_reproduction',
    title: 'G4 · Decoupled OCR Scan, Verify & Stitch / Reproduce',
    strategy: 'batched_parallel_ocr',
    accent: '#22d3ee',
    x: 20,
    y: 506,
    w: 660,
    h: 312,
  },
  {
    code: 'G5',
    groupId: 'post_capture_analyzer',
    title: 'G5 · Analyzer, AST & Sandbox IDE',
    strategy: 'memfs_ts_ast_heal',
    accent: '#38bdf8',
    x: 702,
    y: 506,
    w: 472,
    h: 312,
  },
  {
    code: 'R',
    groupId: 'troubleshooting',
    title: 'R · Autonomous Halt & Surface Recovery',
    strategy: 'autonomous_halt_recovery',
    accent: '#f59e0b',
    x: 1196,
    y: 506,
    w: 464,
    h: 312,
  },
];

export const TRIGGER_NODES: TriggerNodeBox[] = [
  {
    id: 'trig_entry',
    title: 'Pipeline Entry & Auto-New',
    subtitle: 'New · Detect Map · Resume · API',
    accent: '#a78bfa',
    x: 20,
    y: 16,
    w: 304,
    h: 88,
    targets: ['markdown_file_change', 'init_end'],
  },
  {
    id: 'trig_adb_hid',
    title: 'ADB / HID Hardware Bus',
    subtitle: 'Display Mirror · Ctrl+End · DPAD · IME',
    accent: '#34d399',
    x: 350,
    y: 16,
    w: 312,
    h: 88,
    targets: ['init_end', 'frame_acquire', 'arrow_down'],
  },
  {
    id: 'trig_semaphore',
    title: '0-Gap & Qualifier Semaphore',
    subtitle: 'Pre-OCR 0-Gap Gate · Loopback Trigger',
    accent: '#22d3ee',
    x: 688,
    y: 16,
    w: 306,
    h: 88,
    targets: ['verification_trigger', 'batch_frames_ocr'],
  },
  {
    id: 'trig_recovery',
    title: 'Auto Halt Recovery & PIN 2992 Breaker',
    subtitle: 'R.1 Classify · R.2 Auth/File · R.3 Resume',
    accent: '#f59e0b',
    x: 1020,
    y: 16,
    w: 306,
    h: 88,
    targets: ['halt_diagnostics', 'troubleshoot_recovery', 'auto_resume_handoff'],
  },
  {
    id: 'trig_eof_chain',
    title: 'EOF Completion & Auto-Chain',
    subtitle: '100% Attr Match · Part 1..N → G5 IDE',
    accent: '#38bdf8',
    x: 1352,
    y: 16,
    w: 308,
    h: 88,
    targets: ['document_assemble', 'markdown_tag_parser'],
  },
];

export const NODE_PLACEMENTS: NodeCanvasPlacement[] = [
  // G1 · Bundle & Map (5 nodes in 3 top + 2 bottom inside x:20..564, y:148..460)
  {
    id: 'markdown_file_change',
    groupCode: 'G1',
    x: 34,
    y: 194,
    w: 162,
    h: 120,
    triggerTag: 'ON_START',
    reads: ['store_sessions_projects'],
    writes: ['store_sessions_projects'],
    actions: [
      { key: 'folder_discovery', label: 'Discover _map.md & parts', handler: 'predetermine_bundle' },
      { key: 'surface_readiness', label: 'Fullscreen · Dark · Edit', handler: 'prepare_editor' },
      { key: 'handoff', label: 'Build Part 1..N queue', handler: 'queue_parts' },
    ],
  },
  {
    id: 'part_metadata_scan',
    groupCode: 'G1',
    x: 212,
    y: 194,
    w: 162,
    h: 120,
    triggerTag: 'ON_BUNDLE_MAP',
    reads: ['store_sessions_projects'],
    writes: ['store_bundle_maps', 'store_frames'],
    actions: [
      { key: 'map_capture', label: 'Burst _map.md PNGs', handler: 'scan_bundle_map' },
      { key: 'map_ocr_hydrate', label: 'Parse map.json & hydrate', handler: 'parse_bundle_map' },
    ],
  },
  {
    id: 'map_position_verify',
    groupCode: 'G1',
    x: 390,
    y: 194,
    w: 160,
    h: 120,
    triggerTag: 'ON_MAP_CAPTURED',
    reads: ['store_frames'],
    writes: ['store_bundle_maps'],
    actions: [
      { key: 'gutter_probe', label: 'Fast gutter probe (~100ms)', handler: 'probe_gutter_fast' },
      { key: 'zero_gap_gate', label: '0-Gap gate & surgical fill', handler: 'compute_missing' },
    ],
  },
  {
    id: 'part_directory_structure',
    groupCode: 'G1',
    x: 96,
    y: 330,
    w: 204,
    h: 116,
    triggerTag: 'ON_ZERO_GAPS',
    reads: ['store_bundle_maps'],
    writes: ['store_bundle_maps'],
    actions: [
      { key: 'dir_extract', label: 'Hydrate directoryStructure [L..L]', handler: 'extract_dir_tree' },
      { key: 'count_corr', label: 'Correlate filesInPart counts', handler: 'correlate_parts' },
    ],
  },
  {
    id: 'part_codescan_index',
    groupCode: 'G1',
    x: 326,
    y: 330,
    w: 214,
    h: 116,
    triggerTag: 'ON_DIR_TREE',
    reads: ['store_bundle_maps'],
    writes: ['store_bundle_maps', 'store_sessions_projects'],
    actions: [
      { key: 'index_validate', label: 'Hydrate code_scan_index JSON', handler: 'hydrate_index' },
      { key: 'map_end_stop', label: 'Hard stop at CODESCAN_MAP_END', handler: 'stop_gate_map_end' },
    ],
  },

  // G2 · Initialize Part (2 stacked cards inside x:598..822, y:148..460)
  {
    id: 'init_end',
    groupCode: 'G2',
    x: 612,
    y: 194,
    w: 196,
    h: 120,
    triggerTag: 'G1 ➔ G2',
    reads: ['store_sessions_projects', 'store_dag_config'],
    writes: ['store_sessions_projects'],
    actions: [
      { key: 'hid_eof', label: 'HID Ctrl+End physical jump', handler: 'send_hid_key' },
      { key: 'offline_eof', label: 'Offline-aware EOF line probe', handler: 'probe_eof_lines' },
    ],
  },
  {
    id: 'reset_home',
    groupCode: 'G2',
    x: 612,
    y: 330,
    w: 196,
    h: 116,
    triggerTag: 'ON_EOF_READY',
    reads: ['store_sessions_projects'],
    writes: ['store_dag_config'],
    actions: [
      { key: 'hid_home', label: 'HID Ctrl+Home to Line 1', handler: 'send_hid_key' },
      { key: 'verify_top', label: 'Verify Line #1 top gutter', handler: 'detect_top_line' },
    ],
  },

  // G3 · Capture & Align (6 cards in 3x2 grid inside x:856..1660, y:148..460)
  {
    id: 'frame_acquire',
    groupCode: 'G3',
    x: 870,
    y: 194,
    w: 244,
    h: 120,
    triggerTag: 'LOOP_ENTRY',
    reads: ['store_dag_config'],
    writes: ['store_frames'],
    actions: [
      { key: 'display_capture', label: 'Lossless 1080p PNG capture', handler: 'capture_external' },
      { key: 'surface_guards', label: 'Dismiss modals & □ maximize', handler: 'dismiss_modals' },
      { key: 'duplicate_guard', label: 'Viewport hash & MAD dup guard', handler: 'dup_mad_guard' },
    ],
  },
  {
    id: 'part_gutter_align',
    groupCode: 'G3',
    x: 1134,
    y: 194,
    w: 246,
    h: 120,
    triggerTag: 'ON_FRAME',
    reads: ['store_frames'],
    writes: ['store_frames'],
    actions: [
      { key: 'fast_gutter_probe', label: 'Gutter bounds + 2ms caret row', handler: 'probe_gutter' },
      { key: 'overshoot_rollback', label: 'Up-Arrow overshoot rollback', handler: 'gutter_rollback' },
      { key: 'frontier_guard', label: 'Monotonic frontier guard', handler: 'frontier_guard' },
    ],
  },
  {
    id: 'part_wrap_align',
    groupCode: 'G3',
    x: 1400,
    y: 194,
    w: 246,
    h: 120,
    triggerTag: 'ON_GUTTER_OK',
    reads: ['store_frames'],
    writes: ['store_frames'],
    actions: [
      { key: 'wrap_detection', label: '0-Gutter word-wrap detector', handler: 'detect_line_wrap' },
      { key: 'anchor_tracking', label: 'Text anchor & 20-row stride', handler: 'wrap_anchor_stride' },
      { key: 'progress_verify', label: 'Pixel-diff forward progress gate', handler: 'viewport_changed' },
    ],
  },
  {
    id: 'part_gap_backtrack',
    groupCode: 'G3',
    x: 870,
    y: 330,
    w: 244,
    h: 116,
    triggerTag: 'ON_SKIP_CHECK',
    reads: ['store_frames'],
    writes: ['store_frames'],
    actions: [
      { key: 'gutter_backtrack', label: 'Up-Arrow / PageUp gap backtrack', handler: 'gutter_backtrack' },
      { key: 'wrap_anchor_backtrack', label: 'Wrap reference anchor rollback', handler: 'wrap_backtrack' },
      { key: 'zero_skip_refusal', label: 'Hard 0-skip refusal gate', handler: 'refuse_gapped' },
    ],
  },
  {
    id: 'arrow_down',
    groupCode: 'G3',
    x: 1134,
    y: 330,
    w: 246,
    h: 116,
    triggerTag: 'ON_0_SKIP',
    reads: ['store_dag_config'],
    writes: ['store_dag_config'],
    actions: [
      { key: 'stride_dispatch', label: 'Calibrated DPAD_DOWN burst', handler: 'dispatch_step' },
      { key: 'passive_settle', label: 'Passive settle & focus tap', handler: 'wait_settle' },
      { key: 'offline_eof', label: 'Offline-overlay EOF detector', handler: 'offline_eof_check' },
    ],
  },
  {
    id: 'verification_trigger',
    groupCode: 'G3',
    x: 1400,
    y: 330,
    w: 246,
    h: 116,
    triggerTag: 'SEMAPHORE',
    reads: ['store_frames', 'store_sessions_projects'],
    writes: ['store_dag_config'],
    actions: [
      { key: 'zero_gap_audit', label: '1..EOF 0-Gap coverage audit', handler: 'audit_missing_ranges' },
      { key: 'qualifier_check', label: 'Modal / PIN / IME qualifiers', handler: 'evaluate_qualifiers' },
    ],
  },

  // G4 · OCR & Reproduce (5 cards in 3 top + 2 bottom inside x:20..680, y:506..818)
  {
    id: 'batch_frames_ocr',
    groupCode: 'G4',
    x: 32,
    y: 552,
    w: 204,
    h: 120,
    triggerTag: 'ON_ZERO_GAPS_EOF',
    reads: ['store_frames'],
    writes: ['store_document_lines'],
    actions: [
      { key: 'parallel_ocr_pool', label: 'Parallel RapidOCR worker pool', handler: 'batch_rapidocr' },
      { key: 'wrap_chunk_merge', label: 'Reassemble wrapped chunks', handler: 'merge_wrap_lines' },
    ],
  },
  {
    id: 'local_ai_ocr',
    groupCode: 'G4',
    x: 248,
    y: 552,
    w: 204,
    h: 120,
    triggerTag: 'ON_BATCH_OCR',
    reads: ['store_frames'],
    writes: ['store_document_lines'],
    actions: [
      { key: 'vision_ocr', label: 'MiniCPM-V / Gemini precision', handler: 'scan_minicpm' },
      { key: 'targeted_repair', label: 'Hard-frame crop escalation', handler: 'vision_escalate' },
    ],
  },
  {
    id: 'frame_ocr',
    groupCode: 'G4',
    x: 464,
    y: 552,
    w: 204,
    h: 120,
    triggerTag: 'ON_OCR_READY',
    reads: ['store_frames', 'store_document_lines'],
    writes: ['store_document_lines'],
    actions: [
      { key: 'row_position_lock', label: '1:1 physical row slice lock', handler: 'verify_row_lock' },
      { key: 'shift_repair', label: 'Repair shifted/blank rows', handler: 'repair_row_shifts' },
    ],
  },
  {
    id: 'file_marker_detect',
    groupCode: 'G4',
    x: 56,
    y: 688,
    w: 286,
    h: 116,
    triggerTag: 'ON_POS_LOCKED',
    reads: ['store_document_lines', 'store_bundle_maps'],
    writes: ['store_verification_runs', 'store_sessions_projects'],
    actions: [
      { key: 'marker_parse', label: 'Detect ### N. path & START/END tags', handler: 'parse_codescan_tags' },
      { key: 'attribute_verify', label: 'Verify type/size/lines/chars vs _map.md', handler: 'verify_map_attrs' },
    ],
  },
  {
    id: 'document_assemble',
    groupCode: 'G4',
    x: 368,
    y: 688,
    w: 286,
    h: 116,
    triggerTag: 'ON_ATTRS_CHECKED',
    reads: ['store_document_lines', 'store_frames', 'store_bundle_maps'],
    writes: ['store_document_lines', 'store_verification_runs'],
    actions: [
      { key: 'steering_repair', label: 'File-type specialist & PNG mismatch repair', handler: 'reconcile_from_png' },
      { key: 'markdown_export', label: 'Stitch 100% .md & auto-chain part/G5', handler: 'export_markdown' },
    ],
  },

  // G5 · Analyzer & Sandbox IDE (3 tall cards side by side inside x:702..1174, y:506..818)
  {
    id: 'markdown_tag_parser',
    groupCode: 'G5',
    x: 714,
    y: 556,
    w: 142,
    h: 244,
    triggerTag: 'ON_100%_EOF',
    reads: ['store_document_lines', 'store_bundle_maps'],
    writes: ['store_vfs_sandbox'],
    actions: [
      { key: 'vfs_parse', label: 'Extract VFS tree from tags', handler: 'parse_vfs_tree' },
      { key: 'pre_fix', label: 'Pre-compile OCR symbol fix', handler: 'precompile_ocr_fix' },
      { key: 'lineage', label: 'Part→File→Gutter lineage', handler: 'build_lineage' },
    ],
  },
  {
    id: 'ast_compiler_validator',
    groupCode: 'G5',
    x: 868,
    y: 556,
    w: 142,
    h: 244,
    triggerTag: 'ON_VFS_READY',
    reads: ['store_vfs_sandbox', 'store_frames'],
    writes: ['store_vfs_sandbox', 'store_verification_runs'],
    actions: [
      { key: 'ast_compile', label: 'Real Node TS AST compile', handler: 'ts_ast_check' },
      { key: 'auto_heal', label: 'Auto-heal from PNG crops', handler: 'heal_syntax_crop' },
      { key: 'dual_scores', label: 'Compute OCR vs Fix scores', handler: 'compute_scores' },
    ],
  },
  {
    id: 'sandbox_ide',
    groupCode: 'G5',
    x: 1022,
    y: 556,
    w: 140,
    h: 244,
    triggerTag: 'ON_AST_PASS',
    reads: ['store_vfs_sandbox'],
    writes: ['store_vfs_sandbox'],
    actions: [
      { key: 'materialize_ide', label: 'Write VFS to storage/sandbox', handler: 'materialize_vfs' },
      { key: 'diff_ready', label: 'Publish Diff & Monaco IDE', handler: 'publish_sandbox' },
      { key: 'certify', label: 'Certify 100% reproduction', handler: 'certify_bundle' },
    ],
  },

  // R · Autonomous Halt & Surface Recovery (3 closed-loop cards inside x:1196..1660, y:506..818)
  {
    id: 'halt_diagnostics',
    groupCode: 'R',
    x: 1208,
    y: 556,
    w: 136,
    h: 244,
    triggerTag: 'ON_UNEXPECTED_HALT',
    reads: ['store_dag_config', 'store_frames'],
    writes: ['store_dag_config'],
    actions: [
      { key: 'capture_context', label: 'Exact cause & node audit', handler: 'classify_pipeline_halt' },
      { key: 'safety_breaker', label: 'Per-frontier breaker (3x)', handler: 'evaluate_recovery_circuit_breaker' },
      { key: 'select_playbook', label: 'Pick ADB/File/Auth playbook', handler: 'select_remediation_playbook' },
    ],
  },
  {
    id: 'troubleshoot_recovery',
    groupCode: 'R',
    x: 1356,
    y: 556,
    w: 156,
    h: 244,
    triggerTag: 'ON_RECOVERABLE_HALT',
    reads: ['store_dag_config'],
    writes: ['store_dag_config'],
    actions: [
      { key: 'tracking_audit', label: '1. ADB & Phone Display #0', handler: 'evaluate_tracking' },
      { key: 'pin_guard', label: '2. Teams PIN 2992 (Max 1x)', handler: 'auto_pin_2992' },
      { key: 'surface_realign', label: '3. Target .md · □ · Dark/Edit', handler: 'ensure_target_part_open' },
    ],
  },
  {
    id: 'auto_resume_handoff',
    groupCode: 'R',
    x: 1524,
    y: 556,
    w: 124,
    h: 244,
    triggerTag: 'ON_SURFACE_RECOVERED',
    reads: ['store_frames', 'store_dag_config'],
    writes: ['store_dag_config'],
    actions: [
      { key: 'verify_tracking', label: 'Prune & sync frontier', handler: 'sync_resume_frontier' },
      { key: 'align_frontier', label: 'Align gap / Ln frontier', handler: 'align_viewport_resume' },
      { key: 'resume_g3', label: 'Clear HALT -> Re-enter G3.1', handler: 'resume_g3_worker' },
    ],
  },
];

export const DATA_STORES: DataStoreBox[] = [
  {
    id: 'store_sessions_projects',
    title: 'stages & projects',
    tables: 'sessions · projects · session_projects',
    engine: 'SQLite',
    accent: '#a78bfa',
    x: 20,
    y: 866,
    w: 218,
    h: 154,
    writers: ['markdown_file_change', 'part_codescan_index', 'init_end', 'file_marker_detect'],
    readers: ['markdown_file_change', 'part_metadata_scan', 'init_end', 'verification_trigger'],
  },
  {
    id: 'store_bundle_maps',
    title: 'bundle_maps & index',
    tables: 'bundle_maps · map_parts · map_files',
    engine: 'Stage DB',
    accent: '#eab308',
    x: 254,
    y: 866,
    w: 224,
    h: 154,
    writers: ['part_metadata_scan', 'map_position_verify', 'part_directory_structure', 'part_codescan_index'],
    readers: ['file_marker_detect', 'document_assemble', 'markdown_tag_parser'],
    actionLabel: 'Map Inspector',
  },
  {
    id: 'store_frames',
    title: 'frames & PNG store',
    tables: 'frames · frame_images · storage/frames/',
    engine: 'SQLite + Disk',
    accent: '#34d399',
    x: 494,
    y: 866,
    w: 226,
    h: 154,
    writers: ['part_metadata_scan', 'frame_acquire', 'part_gutter_align', 'part_wrap_align', 'part_gap_backtrack'],
    readers: ['verification_trigger', 'batch_frames_ocr', 'local_ai_ocr', 'frame_ocr', 'document_assemble', 'ast_compiler_validator'],
    actionLabel: 'Capture',
  },
  {
    id: 'store_document_lines',
    title: 'document_lines',
    tables: 'document_lines · session_reproduced_md',
    engine: 'SQLite',
    accent: '#22d3ee',
    x: 736,
    y: 866,
    w: 226,
    h: 154,
    writers: ['batch_frames_ocr', 'local_ai_ocr', 'frame_ocr', 'document_assemble'],
    readers: ['file_marker_detect', 'document_assemble', 'markdown_tag_parser'],
    actionLabel: 'Verified Lines',
  },
  {
    id: 'store_verification_runs',
    title: 'file_verification_runs',
    tables: 'file_verification_runs · codescan_audit',
    engine: 'Stage DB',
    accent: '#f472b6',
    x: 978,
    y: 866,
    w: 214,
    h: 154,
    writers: ['file_marker_detect', 'document_assemble', 'ast_compiler_validator'],
    readers: ['document_assemble'],
  },
  {
    id: 'store_vfs_sandbox',
    title: 'vfs_files & sandbox',
    tables: 'vfs_files · storage/sandbox/',
    engine: 'SQLite + Disk',
    accent: '#38bdf8',
    x: 1208,
    y: 866,
    w: 218,
    h: 154,
    writers: ['markdown_tag_parser', 'ast_compiler_validator', 'sandbox_ide'],
    readers: ['ast_compiler_validator', 'sandbox_ide'],
    actionLabel: 'Sandbox IDE',
  },
  {
    id: 'store_dag_config',
    title: 'dag_config & telemetry',
    tables: 'dag_config_values · dag_edges · telemetry',
    engine: 'SQLite + WS',
    accent: '#c084fc',
    x: 1442,
    y: 866,
    w: 218,
    h: 154,
    writers: ['reset_home', 'arrow_down', 'verification_trigger', 'halt_diagnostics', 'troubleshoot_recovery', 'auto_resume_handoff'],
    readers: ['init_end', 'frame_acquire', 'arrow_down', 'halt_diagnostics', 'troubleshoot_recovery', 'auto_resume_handoff'],
  },
];

export interface FlowEdgeSpec {
  from: string;
  to: string;
  label?: string;
  accent: string;
  isLoopback?: boolean;
  isDetour?: boolean;
  isBridge?: boolean;
  bridgeLabel?: string;
  hasSemaphore?: boolean;
}

export const PIPELINE_EDGES: FlowEdgeSpec[] = [
  // G1 internal
  { from: 'markdown_file_change', to: 'part_metadata_scan', accent: '#a78bfa' },
  { from: 'part_metadata_scan', to: 'map_position_verify', accent: '#a78bfa' },
  { from: 'map_position_verify', to: 'part_directory_structure', accent: '#a78bfa' },
  { from: 'part_directory_structure', to: 'part_codescan_index', accent: '#a78bfa' },
  // G1 -> G2 bridge
  { from: 'part_codescan_index', to: 'init_end', accent: '#a78bfa', isBridge: true, bridgeLabel: 'G1 → G2' },
  // G2 internal
  { from: 'init_end', to: 'reset_home', accent: '#60a5fa' },
  // G2 -> G3 bridge
  { from: 'reset_home', to: 'frame_acquire', accent: '#34d399', isBridge: true, bridgeLabel: 'G2 → G3' },
  // G3 internal + skip + loopback
  { from: 'frame_acquire', to: 'part_gutter_align', accent: '#34d399' },
  { from: 'part_gutter_align', to: 'part_wrap_align', accent: '#34d399' },
  { from: 'part_gutter_align', to: 'part_gap_backtrack', accent: '#f59e0b', label: 'SKIP' },
  { from: 'part_wrap_align', to: 'part_gap_backtrack', accent: '#f472b6' },
  { from: 'part_gap_backtrack', to: 'arrow_down', accent: '#34d399' },
  { from: 'arrow_down', to: 'verification_trigger', accent: '#58a6ff', hasSemaphore: true },
  { from: 'verification_trigger', to: 'frame_acquire', accent: '#34d399', isLoopback: true, label: 'NEXT PG' },
  // G3 -> G4 decoupled handoff
  { from: 'verification_trigger', to: 'batch_frames_ocr', accent: '#22d3ee', isBridge: true, bridgeLabel: '0-GAP · G3 → G4', hasSemaphore: true },
  // G4 internal
  { from: 'batch_frames_ocr', to: 'local_ai_ocr', accent: '#22d3ee' },
  { from: 'local_ai_ocr', to: 'frame_ocr', accent: '#22d3ee' },
  { from: 'frame_ocr', to: 'file_marker_detect', accent: '#22d3ee' },
  { from: 'file_marker_detect', to: 'document_assemble', accent: '#22d3ee' },
  // G4 -> G5 bridge
  { from: 'document_assemble', to: 'markdown_tag_parser', accent: '#38bdf8', isBridge: true, bridgeLabel: 'G4 → G5' },
  // G4 -> G1 auto-chain loopback
  { from: 'document_assemble', to: 'markdown_file_change', accent: '#c084fc', isLoopback: true, label: 'NEXT PART' },
  // G5 internal
  { from: 'markdown_tag_parser', to: 'ast_compiler_validator', accent: '#38bdf8' },
  { from: 'ast_compiler_validator', to: 'sandbox_ide', accent: '#10b981' },
  // G3 <-> R closed-loop autonomous halt recovery detour (G3 -> R.1 -> R.2 -> R.3 -> G3.1)
  { from: 'frame_acquire', to: 'halt_diagnostics', accent: '#f59e0b', isDetour: true, isBridge: true, bridgeLabel: 'G3 → R.1', hasSemaphore: true },
  { from: 'halt_diagnostics', to: 'troubleshoot_recovery', accent: '#f59e0b', isDetour: true },
  { from: 'troubleshoot_recovery', to: 'auto_resume_handoff', accent: '#34d399', isDetour: true },
  { from: 'auto_resume_handoff', to: 'frame_acquire', accent: '#34d399', isLoopback: true, isDetour: true, label: 'RECOVERED' },
];

export interface ComprehensiveDagCanvasProps {
  dagStatus: DagStatusData | null;
  activeProject?: ProjectData | null;
  targetTotalLines: number;
  frontierBottomLine: number;
  selectedNodeId?: string | null;
  selectedConnector?: { from: string; to: string } | null;
  runningNodeId: string | null;
  runningPhase: number | string | null;
  stoppingPhase: PipelineGroupCode | null;
  togglingEdgeKey: string | null;
  groupFilter: GroupScopeFilter;
  onChangeGroupFilter: (next: GroupScopeFilter) => void;
  getStepStatus: (
    nodeId: string
  ) => Pick<NodeLiveStatus, 'isRunning' | 'isActive' | 'isDone' | 'isError' | 'statusLabel' | 'metricLabel'> & {
    durationMs?: number | null;
  };
  isGroupRunning: (code: PipelineGroupCode) => boolean;
  isEdgeConnected: (from: string, to: string) => boolean;
  onClickNode: (nodeId: string) => void;
  onSelectConnector?: (from: string, to: string) => void;
  onRunGroup: (code: PipelineGroupCode) => void;
  onStopGroup: (code: PipelineGroupCode) => void;
  onOpenGroupConfig: (groupId: DagGroup, code: PipelineGroupCode, title: string) => void;
  onToggleConnector: (from: string, to: string, nextEnabled: boolean) => void;
  troubleshootSteps: TroubleshootingStepState[];
  teamsPinGuard?: TeamsPinGuardState | null;
  isTroubleshootLockout: boolean;
  phase3Scores?: OcrAndCorrectionScores | null;
  eventsLog?: Array<{ id: string; timestamp: string; category: string; message: string; dag?: string }>;
  onOpenLiveViewport?: () => void;
  onOpenVerifiedLines?: () => void;
  onOpenOcrInspector?: () => void;
  onOpenAnalyzerSurface?: (viewMode?: 'bridge' | 'editor' | 'diff' | 'lineage') => void;
  onOpenBundleMap?: () => void;
}

function formatCompactMb(bytes: number): string {
  if (!bytes || bytes <= 0) return '0 B';
  if (bytes >= 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  if (bytes >= 1024) return `${Math.round(bytes / 1024)} KB`;
  return `${bytes} B`;
}

export const ComprehensiveDagCanvas: React.FC<ComprehensiveDagCanvasProps> = ({
  dagStatus,
  activeProject,
  targetTotalLines,
  frontierBottomLine,
  selectedNodeId,
  selectedConnector,
  runningNodeId,
  runningPhase,
  stoppingPhase,
  togglingEdgeKey,
  groupFilter,
  onChangeGroupFilter,
  getStepStatus,
  isGroupRunning,
  isEdgeConnected,
  onClickNode,
  onSelectConnector,
  onRunGroup,
  onStopGroup,
  onOpenGroupConfig,
  onToggleConnector,
  troubleshootSteps,
  teamsPinGuard,
  isTroubleshootLockout,
  phase3Scores,
  eventsLog = [],
  onOpenLiveViewport,
  onOpenVerifiedLines,
  onOpenAnalyzerSurface,
  onOpenBundleMap,
}) => {
  const viewportRef = useRef<HTMLDivElement | null>(null);
  const [zoom, setZoom] = useState<number>(0.68);
  const [pan, setPan] = useState<{ x: number; y: number }>({ x: 16, y: 12 });
  const [isPanning, setIsPanning] = useState(false);
  const panStartRef = useRef<{ mx: number; my: number; px: number; py: number } | null>(null);
  const [showTriggers, setShowTriggers] = useState(true);
  const [showActions, setShowActions] = useState(true);
  const [showStores, setShowStores] = useState(true);
  const [showLoopbacks, setShowLoopbacks] = useState(true);
  const [showLayersMenu, setShowLayersMenu] = useState(false);
  const layersMenuRef = useRef<HTMLDivElement | null>(null);
  const [hoveredStoreId, setHoveredStoreId] = useState<string | null>(null);
  const [hoveredNodeId, setHoveredNodeId] = useState<string | null>(null);
  const hasAutoFittedRef = useRef(false);

  useEffect(() => {
    if (!showLayersMenu) return;
    const onDown = (ev: MouseEvent) => {
      if (layersMenuRef.current && !layersMenuRef.current.contains(ev.target as Node)) {
        setShowLayersMenu(false);
      }
    };
    const onKey = (ev: KeyboardEvent) => {
      if (ev.key === 'Escape') setShowLayersMenu(false);
    };
    document.addEventListener('mousedown', onDown);
    window.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('mousedown', onDown);
      window.removeEventListener('keydown', onKey);
    };
  }, [showLayersMenu]);

  const activeLayerCount = [showTriggers, showActions, showStores, showLoopbacks].filter(Boolean).length;

  const nodeMap = useMemo(() => {
    const m = new Map<string, NodeCanvasPlacement>();
    NODE_PLACEMENTS.forEach((n) => m.set(n.id, n));
    return m;
  }, []);

  const metaMap = useMemo(() => {
    const m = new Map<string, (typeof NODES_METADATA)[number]>();
    NODES_METADATA.forEach((n) => m.set(n.id, n));
    return m;
  }, []);

  const ds: DagDataStoreStats = dagStatus?.datastore_stats || {
    projects_count: activeProject ? 1 : 0,
    sessions_count: 1,
    bundle_maps_count: activeProject?.bundle_id ? 1 : 0,
    map_parts_count: activeProject?.total_parts || (activeProject ? 1 : 0),
    map_files_count: activeProject?.total_project_files || activeProject?.files_in_part || 0,
    frames_count: activeProject?.frame_count || 0,
    frames_processed_count: activeProject?.frame_count || 0,
    frames_error_count: 0,
    frames_bytes_total: 0,
    document_lines_count: activeProject?.total_lines || activeProject?.line_count || 0,
    verified_lines_count: activeProject?.total_lines || activeProject?.line_count || 0,
    document_max_line: activeProject?.max_line || frontierBottomLine || 0,
    vfs_files_count: activeProject?.files_in_part || 0,
    vfs_compilable_count: 0,
    vfs_syntax_errors: 0,
    verification_runs_count: 0,
    files_matched_count: (activeProject?.codescan_index || []).filter((e) => e.verification_status === 'matched').length,
    files_total_count: (activeProject?.codescan_index || []).length || activeProject?.files_in_part || 0,
    dag_config_overrides_count: 0,
    dag_edges_enabled_count: (dagStatus?.dag?.edges || []).filter((e) => e.enabled !== false).length,
    dag_edges_total_count: (dagStatus?.dag?.edges || []).length,
    device_profiles_count: 2,
    reproduced_md_count: 0,
    telemetry_records_count: 0,
  };

  // Auto-fit canvas cleanly to available center viewport space
  const fitCanvasToViewport = (focusGroup: GroupScopeFilter = groupFilter) => {
    const el = viewportRef.current;
    if (!el) return;
    const vw = el.clientWidth;
    const vh = el.clientHeight;
    if (vw < 120 || vh < 120) return;

    if (focusGroup === 'all') {
      const pad = 12;
      const sx = (vw - pad * 2) / CANVAS_W;
      const sy = (vh - pad * 2) / CANVAS_H;
      const nextZoom = Math.max(0.22, Math.min(1.05, Math.min(sx, sy)));
      const ox = Math.max(6, Math.round((vw - CANVAS_W * nextZoom) / 2));
      const oy = Math.max(6, Math.round((vh - CANVAS_H * nextZoom) / 2));
      setZoom(Number(nextZoom.toFixed(3)));
      setPan({ x: ox, y: oy });
    } else {
      const box = GROUP_STAGES.find((g) => g.code === focusGroup);
      if (!box) return;
      const pad = 28;
      const sx = (vw - pad * 2) / box.w;
      const sy = (vh - pad * 2) / (box.h + 160);
      const nextZoom = Math.max(0.38, Math.min(1.25, Math.min(sx, sy)));
      const cx = box.x + box.w / 2;
      const cy = box.y + box.h / 2;
      setZoom(Number(nextZoom.toFixed(3)));
      setPan({
        x: Math.round(vw / 2 - cx * nextZoom),
        y: Math.round(vh / 2 - cy * nextZoom),
      });
    }
  };

  useEffect(() => {
    const el = viewportRef.current;
    if (!el) return;
    const doFit = () => {
      if (!hasAutoFittedRef.current) {
        hasAutoFittedRef.current = true;
        fitCanvasToViewport('all');
      }
    };
    doFit();
    const ro = new ResizeObserver(() => {
      if (!isPanning) fitCanvasToViewport(groupFilter);
    });
    ro.observe(el);
    return () => ro.disconnect();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleSelectScope = (next: GroupScopeFilter) => {
    onChangeGroupFilter(next);
    window.requestAnimationFrame(() => fitCanvasToViewport(next));
  };

  const handlePointerDownCanvas = (e: React.PointerEvent<HTMLDivElement>) => {
    const target = e.target as HTMLElement;
    if (target.closest('button, input, select, a, [data-interactive="true"]')) return;
    setIsPanning(true);
    panStartRef.current = { mx: e.clientX, my: e.clientY, px: pan.x, py: pan.y };
    (e.currentTarget as HTMLElement).setPointerCapture(e.pointerId);
  };

  const handlePointerMoveCanvas = (e: React.PointerEvent<HTMLDivElement>) => {
    if (!isPanning || !panStartRef.current) return;
    const dx = e.clientX - panStartRef.current.mx;
    const dy = e.clientY - panStartRef.current.my;
    setPan({ x: panStartRef.current.px + dx, y: panStartRef.current.py + dy });
  };

  const handlePointerUpCanvas = (e: React.PointerEvent<HTMLDivElement>) => {
    if (!isPanning) return;
    setIsPanning(false);
    panStartRef.current = null;
    try {
      (e.currentTarget as HTMLElement).releasePointerCapture(e.pointerId);
    } catch {}
  };

  const handleWheelCanvas = (e: React.WheelEvent<HTMLDivElement>) => {
    if (e.ctrlKey || e.metaKey || Math.abs(e.deltaY) > 0) {
      e.preventDefault();
      const factor = e.deltaY < 0 ? 1.09 : 0.92;
      setZoom((prev) => Number(Math.max(0.38, Math.min(1.5, prev * factor)).toFixed(3)));
    }
  };

  const activeRunningNode = useMemo(() => {
    return NODE_PLACEMENTS.find((n) => {
      const st = getStepStatus(n.id);
      return runningNodeId === n.id || st.isRunning || st.isActive;
    });
  }, [getStepStatus, runningNodeId]);

  const activeNodeMeta = activeRunningNode ? metaMap.get(activeRunningNode.id) : null;
  const recentEvents = eventsLog.slice(-3).reverse();

  const isGroupDimmed = (code: PipelineGroupCode) => groupFilter !== 'all' && groupFilter !== code;

  // Build SVG path helper for node -> node edges
  const computeEdgeGeometry = (edge: FlowEdgeSpec) => {
    const a = nodeMap.get(edge.from);
    const b = nodeMap.get(edge.to);
    if (!a || !b) return null;

    // Special clean S-curve for G3.6 -> G4.1 (Row 1 bottom-right -> Row 2 top-left)
    if (edge.from === 'verification_trigger' && edge.to === 'batch_frames_ocr') {
      const x1 = a.x + a.w / 2;
      const y1 = a.y + a.h;
      const x2 = b.x + b.w / 2;
      const y2 = b.y;
      const midY = (y1 + y2) / 2;
      return {
        d: `M ${x1} ${y1} C ${x1} ${midY + 8}, ${x2} ${midY - 8}, ${x2} ${y2}`,
        midX: (x1 + x2) / 2,
        midY,
      };
    }

    // Special clean loopback arc G3.6 -> G3.1 along top of G3
    if (edge.from === 'verification_trigger' && edge.to === 'frame_acquire') {
      const x1 = a.x + a.w - 14;
      const y1 = a.y + a.h;
      const x2 = b.x + 18;
      const y2 = b.y;
      const botY = 472;
      const leftX = 846;
      return {
        d: `M ${x1} ${y1} L ${x1} ${botY} L ${leftX} ${botY} L ${leftX} ${y2 - 14} L ${x2} ${y2 - 14} L ${x2} ${y2}`,
        midX: (x1 + leftX) / 2,
        midY: botY,
      };
    }

    // Special auto-chain loopback G4.5 -> G1.1 along far-left margin
    if (edge.from === 'document_assemble' && edge.to === 'markdown_file_change') {
      const x1 = a.x + a.w / 2;
      const y1 = a.y + a.h;
      const x2 = b.x;
      const y2 = b.y + b.h / 2;
      return {
        d: `M ${x1} ${y1} L ${x1} 834 L 10 834 L 10 ${y2} L ${x2} ${y2}`,
        midX: 168,
        midY: 834,
      };
    }

    // Conditional autonomous halt recovery detour G3 -> R.1
    if (edge.from === 'frame_acquire' && edge.to === 'halt_diagnostics') {
      const x1 = 1276;
      const y1 = 460;
      const x2 = b.x + b.w * 0.5;
      const y2 = b.y;
      const midY = (y1 + y2) / 2;
      return {
        d: `M ${x1} ${y1} C ${x1} ${midY}, ${x2} ${midY}, ${x2} ${y2}`,
        midX: (x1 + x2) / 2,
        midY,
      };
    }

    // Recovery loopback R.3 -> G3.1
    if (edge.from === 'auto_resume_handoff' && edge.to === 'frame_acquire') {
      const x1 = a.x + a.w * 0.5;
      const y1 = a.y;
      const x2 = 1586;
      const y2 = 460;
      const midY = (y1 + y2) / 2;
      return {
        d: `M ${x1} ${y1} C ${x1} ${midY}, ${x2} ${midY}, ${x2} ${y2}`,
        midX: (x1 + x2) / 2,
        midY,
      };
    }

    // G1 -> G2 bridge
    if (edge.from === 'part_codescan_index' && edge.to === 'init_end') {
      const x1 = a.x + a.w;
      const y1 = a.y + a.h / 2;
      const x2 = b.x;
      const y2 = b.y + b.h / 2;
      const mx = (x1 + x2) / 2;
      return { d: `M ${x1} ${y1} C ${mx} ${y1}, ${mx} ${y2}, ${x2} ${y2}`, midX: mx, midY: (y1 + y2) / 2 };
    }

    // G2 -> G3 bridge
    if (edge.from === 'reset_home' && edge.to === 'frame_acquire') {
      const x1 = a.x + a.w;
      const y1 = a.y + a.h / 2;
      const x2 = b.x;
      const y2 = b.y + b.h / 2;
      const mx = (x1 + x2) / 2;
      return { d: `M ${x1} ${y1} C ${mx} ${y1}, ${mx} ${y2}, ${x2} ${y2}`, midX: mx, midY: (y1 + y2) / 2 };
    }

    // G4 -> G5 bridge
    if (edge.from === 'document_assemble' && edge.to === 'markdown_tag_parser') {
      const x1 = a.x + a.w;
      const y1 = a.y + a.h / 2;
      const x2 = b.x;
      const y2 = b.y + b.h / 2;
      const mx = (x1 + x2) / 2;
      return { d: `M ${x1} ${y1} C ${mx} ${y1}, ${mx} ${y2}, ${x2} ${y2}`, midX: mx, midY: (y1 + y2) / 2 };
    }

    // Vertical same-column edge (e.g. G2.1 -> G2.2)
    if (Math.abs(a.x - b.x) < 30 && b.y > a.y) {
      const x1 = a.x + a.w / 2;
      const y1 = a.y + a.h;
      const x2 = b.x + b.w / 2;
      const y2 = b.y;
      return { d: `M ${x1} ${y1} L ${x2} ${y2}`, midX: x1, midY: (y1 + y2) / 2 };
    }

    // Same-row left-to-right edge
    if (Math.abs(a.y - b.y) < 30 && b.x > a.x) {
      const x1 = a.x + a.w;
      const y1 = a.y + a.h / 2;
      const x2 = b.x;
      const y2 = b.y + b.h / 2;
      return { d: `M ${x1} ${y1} L ${x2} ${y2}`, midX: (x1 + x2) / 2, midY: y1 };
    }

    // Wrap from subrow 1 right -> subrow 2 left (inside G1, G3, G4)
    const x1 = a.x + a.w / 2;
    const y1 = a.y + a.h;
    const x2 = b.x + b.w / 2;
    const y2 = b.y;
    const midY = (y1 + y2) / 2;
    return {
      d: `M ${x1} ${y1} C ${x1} ${midY}, ${x2} ${midY}, ${x2} ${y2}`,
      midX: (x1 + x2) / 2,
      midY,
    };
  };

  // Compute live Data Store card metrics & click handlers
  const renderStoreMetrics = (storeId: string) => {
    switch (storeId) {
      case 'store_sessions_projects':
        return {
          primary: `${ds.projects_count} proj · ${ds.sessions_count} stage${ds.sessions_count === 1 ? '' : 's'}`,
          secondary: activeProject
            ? `Active: ${activeProject.status || 'active'} · Target ${targetTotalLines.toLocaleString()}L`
            : 'No active project yet',
          onOpen: undefined,
        };
      case 'store_bundle_maps':
        return {
          primary: `${ds.bundle_maps_count} map · ${ds.map_parts_count} parts`,
          secondary: `${ds.map_files_count || ds.files_total_count} indexed files in _map.md`,
          onOpen: onOpenBundleMap,
        };
      case 'store_frames':
        return {
          primary: `${ds.frames_count.toLocaleString()} PNGs (${formatCompactMb(ds.frames_bytes_total)})`,
          secondary: `${ds.frames_processed_count} ok · ${ds.frames_error_count} err · Pg ${dagStatus?.current_page || 1}`,
          onOpen: onOpenLiveViewport,
        };
      case 'store_document_lines': {
        const pct = targetTotalLines > 0 ? Math.min(100, Math.round((ds.document_lines_count / targetTotalLines) * 100)) : 0;
        return {
          primary: `${ds.verified_lines_count.toLocaleString()} / ${ds.document_lines_count.toLocaleString()} verified`,
          secondary: `Max Ln ${ds.document_max_line.toLocaleString()}${targetTotalLines > 0 ? ` (${pct}% EOF)` : ''}`,
          onOpen: onOpenVerifiedLines,
        };
      }
      case 'store_verification_runs':
        return {
          primary: `${ds.files_matched_count}/${ds.files_total_count} files matched`,
          secondary: `${ds.verification_runs_count} swarm runs · ${ds.reproduced_md_count} repro .md`,
          onOpen: onOpenAnalyzerSurface ? () => onOpenAnalyzerSurface('bridge') : undefined,
        };
      case 'store_vfs_sandbox':
        return {
          primary: `${ds.vfs_files_count} VFS · ${ds.vfs_compilable_count || ds.vfs_files_count} AST ok`,
          secondary: phase3Scores
            ? `OCR ${phase3Scores.raw_ocr_score_pct.toFixed(0)}% → Fix ${phase3Scores.correction_score_pct.toFixed(1)}%`
            : `${ds.vfs_syntax_errors} syntax error(s)`,
          onOpen: onOpenAnalyzerSurface ? () => onOpenAnalyzerSurface('editor') : undefined,
        };
      case 'store_dag_config':
        return {
          primary: `${ds.dag_edges_enabled_count}/${ds.dag_edges_total_count || PIPELINE_EDGES.length} edges · ${ds.dag_config_overrides_count} cfg`,
          secondary: `${ds.device_profiles_count} device profiles · ${eventsLog.length} live events`,
          onOpen: () => onOpenGroupConfig('part_capture_alignment', 'G3', 'G3 · Capture & Align'),
        };
      default:
        return { primary: 'Ready', secondary: '', onOpen: undefined };
    }
  };

  // Compute live Trigger card readouts
  const renderTriggerBadge = (trigId: string) => {
    switch (trigId) {
      case 'trig_entry': {
        const isAuto = Boolean(dagStatus?.auto_pipeline_running || dagStatus?.p0_running);
        return {
          status: isAuto ? 'FIRING' : 'ARMED',
          tone: isAuto ? 'active' : 'idle',
          detail: activeProject ? `Project: ${activeProject.name.slice(0, 26)}` : 'Click New or Detect Map',
          icon: <Zap size={13} color="#c084fc" />,
          onClick: () => onRunGroup('G1'),
        };
      }
      case 'trig_adb_hid': {
        const liveBusy = Boolean(dagStatus?.capture_loop_running);
        return {
          status: liveBusy ? 'BURSTING' : 'ONLINE',
          tone: liveBusy ? 'active' : 'ok',
          detail: `Desktop 1080p · IME ${dagStatus?.desktop_keyboard_prohibited !== false ? 'GUARDED' : 'OPEN'} · Pg ${dagStatus?.current_page || 1}`,
          icon: <Smartphone size={13} color="#34d399" />,
          onClick: onOpenLiveViewport,
        };
      }
      case 'trig_semaphore': {
        const blocked = dagStatus?.dag?.semaphore_group3_to_4_status === 'blocked' || dagStatus?.trigger_decision?.prevented;
        return {
          status: blocked ? 'BLOCKED' : 'OPEN',
          tone: blocked ? 'error' : 'ok',
          detail: frontierBottomLine > 0
            ? `Frontier L${frontierBottomLine.toLocaleString()}${targetTotalLines > 0 ? ` / ${targetTotalLines.toLocaleString()}` : ''}`
            : 'Pre-OCR 0-Gap Gate Armed',
          icon: <GitBranch size={13} color={blocked ? '#f87171' : '#22d3ee'} />,
          onClick: () => onClickNode('verification_trigger'),
        };
      }
      case 'trig_recovery': {
        const isActive = isGroupRunning('R');
        return {
          status: isTroubleshootLockout ? 'LOCKED 1/1' : isActive ? 'HEALING' : 'ARMED 0/1',
          tone: isTroubleshootLockout ? 'error' : isActive ? 'active' : 'warn',
          detail: `PIN 2992 Breaker · Attempts ${teamsPinGuard?.attempts_this_incident ?? 0}/${teamsPinGuard?.max_auto_attempts ?? 1}`,
          icon: isTroubleshootLockout ? <ShieldAlert size={13} color="#f87171" /> : <ShieldCheck size={13} color="#f59e0b" />,
          onClick: () => onClickNode('troubleshoot_recovery'),
        };
      }
      case 'trig_eof_chain': {
        const exact = ds.files_total_count > 0 && ds.files_matched_count >= ds.files_total_count;
        return {
          status: exact ? '100% VERIFIED' : 'WATCHING',
          tone: exact ? 'ok' : 'idle',
          detail: `${ds.files_matched_count}/${ds.files_total_count} files · Auto-Chain → G5 IDE`,
          icon: <RefreshCw size={13} color="#38bdf8" />,
          onClick: onOpenAnalyzerSurface ? () => onOpenAnalyzerSurface('bridge') : undefined,
        };
      }
      default:
        return { status: 'READY', tone: 'idle', detail: '', icon: <Zap size={13} />, onClick: undefined };
    }
  };

  return (
    <section
      className="comprehensive-dag-workspace"
      data-testid="comprehensive-dag-workspace"
      aria-label="Comprehensive Operational DAG Flow Canvas"
    >
      {/* Minimal Single-Row Operational Toolbar */}
      <div className="cdag-toolbar" data-testid="cdag-toolbar">
        <div className="cdag-toolbar-left">
          {activeRunningNode && activeNodeMeta && (
            <div className="cdag-live-pill running" data-testid="cdag-live-status-pill">
              <span className="cdag-live-dot" />
              <span className="cdag-live-text">
                {`${activeRunningNode.groupCode}.${activeNodeMeta.step} ${activeNodeMeta.shortName}`}
              </span>
            </div>
          )}

          <div className="cdag-scope-pills" role="tablist" aria-label="DAG Stage Scope" data-testid="dag-group-scope-rail">
            {(
              [
                { id: 'all', label: 'All', title: 'Show all 22 pipeline nodes & 7 data stores' },
                { id: 'G1', label: 'G1', title: 'Group 1: Bundle & _map.md Acquisition' },
                { id: 'G2', label: 'G2', title: 'Group 2: Part Initialization & EOF Calibration' },
                { id: 'G3', label: 'G3', title: 'Group 3: Capture & Zero-Skip Alignment' },
                { id: 'G4', label: 'G4', title: 'Group 4: Decoupled OCR, Verify & Reproduce' },
                { id: 'G5', label: 'G5', title: 'Group 5: Analyzer, AST & Sandbox IDE' },
                { id: 'R', label: 'R', title: 'Recovery & Auth Detour Guard' },
              ] as Array<{ id: GroupScopeFilter; label: string; title: string }>
            ).map((g) => (
              <button
                key={g.id}
                type="button"
                role="tab"
                aria-selected={groupFilter === g.id}
                className={`cdag-scope-btn ${groupFilter === g.id ? 'active' : ''} ${g.id === 'R' && isTroubleshootLockout ? 'alert' : ''}`}
                data-testid={`cdag-scope-${g.id}`}
                onClick={() => handleSelectScope(g.id)}
                title={g.title}
              >
                {g.label}
              </button>
            ))}
          </div>
        </div>

        <div className="cdag-toolbar-right">
          {/* Compact Layers Popover (replaces 4 separate toggle buttons) */}
          <div className="cdag-layers-wrap" ref={layersMenuRef}>
            <button
              type="button"
              className={`cdag-layer-btn ${showLayersMenu || activeLayerCount < 4 ? 'active' : ''}`}
              data-testid="cdag-layers-menu-btn"
              onClick={() => setShowLayersMenu((v) => !v)}
              title="Toggle DAG Layers (Triggers, Actions, Data Stores, Loopbacks)"
            >
              <Layers size={11} />
              <span>Layers{activeLayerCount < 4 ? ` (${activeLayerCount}/4)` : ''}</span>
              <ChevronDown size={10} />
            </button>
            {showLayersMenu && (
              <div className="cdag-layers-popover" data-testid="cdag-layers-popover" role="menu">
                <button
                  type="button"
                  role="menuitemcheckbox"
                  aria-checked={showTriggers}
                  className={`cdag-layers-option ${showTriggers ? 'active' : ''}`}
                  data-testid="cdag-toggle-triggers"
                  onClick={() => setShowTriggers((v) => !v)}
                >
                  <Zap size={11} />
                  <span>Triggers &amp; Hardware Bus</span>
                  {showTriggers && <Check size={11} className="cdag-layers-check" />}
                </button>
                <button
                  type="button"
                  role="menuitemcheckbox"
                  aria-checked={showActions}
                  className={`cdag-layers-option ${showActions ? 'active' : ''}`}
                  data-testid="cdag-toggle-actions"
                  onClick={() => setShowActions((v) => !v)}
                >
                  <Activity size={11} />
                  <span>Node Atomic Actions</span>
                  {showActions && <Check size={11} className="cdag-layers-check" />}
                </button>
                <button
                  type="button"
                  role="menuitemcheckbox"
                  aria-checked={showStores}
                  className={`cdag-layers-option ${showStores ? 'active' : ''}`}
                  data-testid="cdag-toggle-stores"
                  onClick={() => setShowStores((v) => !v)}
                >
                  <Database size={11} />
                  <span>SQLite &amp; Disk Data Stores</span>
                  {showStores && <Check size={11} className="cdag-layers-check" />}
                </button>
                <button
                  type="button"
                  role="menuitemcheckbox"
                  aria-checked={showLoopbacks}
                  className={`cdag-layers-option ${showLoopbacks ? 'active' : ''}`}
                  data-testid="cdag-toggle-loopbacks"
                  onClick={() => setShowLoopbacks((v) => !v)}
                >
                  <Link2 size={11} />
                  <span>Loopback &amp; Detour Edges</span>
                  {showLoopbacks && <Check size={11} className="cdag-layers-check" />}
                </button>
              </div>
            )}
          </div>

          {/* Zoom Controls */}
          <div className="cdag-zoom-group">
            <button
              type="button"
              className="cdag-icon-btn"
              onClick={() => setZoom((z) => Number(Math.max(0.4, z - 0.1).toFixed(2)))}
              title="Zoom Out"
            >
              <ZoomOut size={12} />
            </button>
            <span className="cdag-zoom-val" data-testid="cdag-zoom-pct">{Math.round(zoom * 100)}%</span>
            <button
              type="button"
              className="cdag-icon-btn"
              onClick={() => setZoom((z) => Number(Math.min(1.5, z + 0.1).toFixed(2)))}
              title="Zoom In"
            >
              <ZoomIn size={12} />
            </button>
            <button
              type="button"
              className="cdag-text-btn"
              data-testid="cdag-fit-btn"
              onClick={() => fitCanvasToViewport(groupFilter)}
              title="Auto-Fit Comprehensive DAG to Center Area"
            >
              <Maximize2 size={10} /><span>Fit</span>
            </button>
          </div>
        </div>
      </div>

      {/* Interactive Zoom / Pan Graph Canvas */}
      <div
        ref={viewportRef}
        className={`cdag-viewport ${isPanning ? 'panning' : ''}`}
        data-testid="cdag-canvas-viewport"
        onPointerDown={handlePointerDownCanvas}
        onPointerMove={handlePointerMoveCanvas}
        onPointerUp={handlePointerUpCanvas}
        onWheel={handleWheelCanvas}
      >
        <div
          className="cdag-world"
          style={{
            width: `${CANVAS_W}px`,
            height: `${CANVAS_H}px`,
            transform: `translate(${pan.x}px, ${pan.y}px) scale(${zoom})`,
          }}
        >
          {/* Swimlane Section Watermarks */}
          {showTriggers && <div className="cdag-lane-tag" style={{ top: '2px', left: '20px' }}>LAYER 1 · TRIGGERS, HARDWARE BUS &amp; SEMAPHORES</div>}
          <div className="cdag-lane-tag" style={{ top: '132px', left: '20px' }}>LAYER 2 · ACQUISITION, INITIALIZATION &amp; FAST CAPTURE (G1 ➔ G2 ➔ G3)</div>
          <div className="cdag-lane-tag" style={{ top: '490px', left: '20px' }}>LAYER 3 · DECOUPLED OCR, REPRODUCTION, ANALYZER IDE &amp; RECOVERY DETOUR (G4 ➔ G5 · R)</div>
          {showStores && <div className="cdag-lane-tag" style={{ top: '849px', left: '20px' }}>LAYER 4 · LIVE DATA TABLE STORES &amp; ARTIFACT PERSISTENCE (SQLITE · SESSION DB · DISK)</div>}

          {/* SVG Flow Connections Layer */}
          <svg
            className="cdag-svg-layer"
            width={CANVAS_W}
            height={CANVAS_H}
            viewBox={`0 0 ${CANVAS_W} ${CANVAS_H}`}
          >
            <defs>
              {[
                { id: 'arr-purple', color: '#a78bfa' },
                { id: 'arr-blue', color: '#60a5fa' },
                { id: 'arr-emerald', color: '#34d399' },
                { id: 'arr-cyan', color: '#22d3ee' },
                { id: 'arr-sky', color: '#38bdf8' },
                { id: 'arr-amber', color: '#f59e0b' },
                { id: 'arr-pink', color: '#f472b6' },
                { id: 'arr-red', color: '#f87171' },
                { id: 'arr-muted', color: '#475569' },
              ].map((mk) => (
                <marker
                  key={mk.id}
                  id={mk.id}
                  viewBox="0 0 10 10"
                  refX="8.5"
                  refY="5"
                  markerWidth="6"
                  markerHeight="6"
                  orient="auto-start-reverse"
                >
                  <path d="M 0 1.2 L 9 5 L 0 8.8 z" fill={mk.color} />
                </marker>
              ))}
            </defs>

            {/* 1. Trigger -> Target Node Connections */}
            {showTriggers && TRIGGER_NODES.map((tr) =>
              tr.targets.map((tgtId) => {
                const target = nodeMap.get(tgtId);
                if (!target) return null;
                const x1 = tr.x + tr.w / 2;
                const y1 = tr.y + tr.h;
                const x2 = target.x + target.w / 2;
                const y2 = target.y;
                const st = getStepStatus(tgtId);
                const active = st.isRunning || st.isActive;
                const dimmed = isGroupDimmed(target.groupCode);
                const c1y = y1 + (y2 - y1) * 0.45;
                const c2y = y2 - (y2 - y1) * 0.35;
                return (
                  <path
                    key={`trig_${tr.id}_${tgtId}`}
                    d={`M ${x1} ${y1} C ${x1} ${c1y}, ${x2} ${c2y}, ${x2} ${y2}`}
                    fill="none"
                    stroke={active ? tr.accent : `${tr.accent}88`}
                    strokeWidth={active ? 2.4 : 1.35}
                    strokeDasharray={active ? '6 4' : '4 4'}
                    opacity={dimmed ? 0.14 : active ? 1 : 0.55}
                    className={active ? 'cdag-edge-animated' : ''}
                  />
                );
              })
            )}

            {/* 2. Node -> Data Store Read / Write Connections */}
            {showStores && DATA_STORES.map((store) => {
              const allLinks = [
                ...store.writers.map((nid) => ({ nid, kind: 'write' as const })),
                ...store.readers.map((nid) => ({ nid, kind: 'read' as const })),
              ];
              return allLinks.map(({ nid, kind }, idx) => {
                const n = nodeMap.get(nid);
                if (!n) return null;
                const st = getStepStatus(nid);
                const isEmphasized =
                  hoveredStoreId === store.id ||
                  hoveredNodeId === nid ||
                  selectedNodeId === nid ||
                  st.isRunning ||
                  st.isActive;
                if (!isEmphasized && idx > 3) return null;
                const x1 = n.x + n.w * (kind === 'write' ? 0.62 : 0.38);
                const y1 = n.y + n.h;
                const x2 = store.x + store.w * (kind === 'write' ? 0.35 : 0.65);
                const y2 = store.y;
                const dimmed = isGroupDimmed(n.groupCode) && hoveredStoreId !== store.id;
                const color = kind === 'write' ? '#34d399' : '#38bdf8';
                const midY = Math.max(y1 + 24, y2 - 36);
                return (
                  <path
                    key={`ds_${store.id}_${nid}_${kind}`}
                    d={`M ${x1} ${y1} C ${x1} ${midY}, ${x2} ${midY}, ${x2} ${y2}`}
                    fill="none"
                    stroke={color}
                    strokeWidth={isEmphasized ? 2.2 : 1.1}
                    strokeDasharray={kind === 'read' ? '4 4' : isEmphasized ? '7 4' : 'none'}
                    opacity={dimmed ? 0.08 : isEmphasized ? 0.95 : 0.24}
                    className={st.isRunning ? 'cdag-edge-animated' : ''}
                    markerEnd={isEmphasized ? (kind === 'write' ? 'url(#arr-emerald)' : 'url(#arr-sky)') : undefined}
                  />
                );
              });
            })}

            {/* 3. Main Pipeline Node-to-Node & Bridge Edges */}
            {PIPELINE_EDGES.map((edge) => {
              if (edge.isLoopback && !showLoopbacks) return null;
              const geom = computeEdgeGeometry(edge);
              if (!geom) return null;
              const fromNode = nodeMap.get(edge.from);
              const toNode = nodeMap.get(edge.to);
              const connected = isEdgeConnected(edge.from, edge.to);
              const fromSt = getStepStatus(edge.from);
              const toSt = getStepStatus(edge.to);
              const active = connected && (fromSt.isRunning || toSt.isRunning || fromSt.isActive);
              const done = connected && fromSt.isDone && (toSt.isDone || toSt.isRunning);
              const dimmed =
                fromNode && toNode && isGroupDimmed(fromNode.groupCode) && isGroupDimmed(toNode.groupCode);
              const strokeColor = !connected
                ? '#f87171'
                : active
                  ? '#eab308'
                  : edge.accent;
              const marker = !connected
                ? 'url(#arr-red)'
                : active
                  ? 'url(#arr-amber)'
                  : edge.accent === '#a78bfa'
                    ? 'url(#arr-purple)'
                    : edge.accent === '#60a5fa'
                      ? 'url(#arr-blue)'
                      : edge.accent === '#34d399' || edge.accent === '#10b981'
                        ? 'url(#arr-emerald)'
                        : edge.accent === '#22d3ee'
                          ? 'url(#arr-cyan)'
                          : edge.accent === '#f59e0b'
                            ? 'url(#arr-amber)'
                            : edge.accent === '#f472b6'
                              ? 'url(#arr-pink)'
                              : 'url(#arr-sky)';
              const isEdgeSelected = Boolean(
                selectedConnector && selectedConnector.from === edge.from && selectedConnector.to === edge.to
              );
              const edgeTooltip = `${edge.bridgeLabel || edge.label || `${edge.from} → ${edge.to}`} (${connected ? 'LINKED' : 'SEVERED'}) — Click to inspect connector in right sidebar`;
              const handleEdgeClick = (ev: React.MouseEvent) => {
                ev.stopPropagation();
                if (onSelectConnector) onSelectConnector(edge.from, edge.to);
                else onToggleConnector(edge.from, edge.to, !connected);
              };
              return (
                <g
                  key={`edge_${edge.from}_${edge.to}`}
                  opacity={dimmed && !isEdgeSelected ? 0.14 : 1}
                  className={`cdag-edge-group ${isEdgeSelected ? 'is-selected' : ''}`}
                  data-interactive="true"
                  data-testid={`dag-edge-${edge.from}-${edge.to}`}
                  data-connector-selected={isEdgeSelected ? 'true' : 'false'}
                  onClick={handleEdgeClick}
                >
                  <title>{edgeTooltip}</title>
                  {/* Wide transparent hit target so every connector is effortless to click */}
                  <path
                    d={geom.d}
                    fill="none"
                    stroke="transparent"
                    strokeWidth={16}
                    style={{ pointerEvents: 'stroke', cursor: 'pointer' }}
                  />
                  {isEdgeSelected && (
                    <path
                      d={geom.d}
                      fill="none"
                      stroke="#38bdf8"
                      strokeWidth={6}
                      strokeOpacity={0.35}
                      style={{ pointerEvents: 'none' }}
                    />
                  )}
                  <path
                    d={geom.d}
                    fill="none"
                    stroke={isEdgeSelected ? '#38bdf8' : strokeColor}
                    strokeWidth={isEdgeSelected ? 3.4 : active ? 3 : edge.isBridge ? 2.4 : 1.8}
                    strokeDasharray={!connected ? '5 4' : edge.isLoopback || edge.isDetour ? '6 4' : 'none'}
                    strokeOpacity={!connected ? 0.85 : active || done || isEdgeSelected ? 1 : 0.7}
                    markerEnd={isEdgeSelected ? 'url(#arr-sky)' : marker}
                    className={active ? 'cdag-edge-animated' : ''}
                    style={{ pointerEvents: 'stroke', cursor: 'pointer' }}
                  />
                  {edge.label && !edge.isBridge && (
                    <g transform={`translate(${geom.midX}, ${geom.midY})`} style={{ pointerEvents: 'all', cursor: 'pointer' }}>
                      <rect
                        x={-32}
                        y={-10}
                        width={64}
                        height={20}
                        rx={10}
                        fill={isEdgeSelected ? '#0e243d' : '#0b101b'}
                        stroke={isEdgeSelected ? '#38bdf8' : strokeColor}
                        strokeWidth={isEdgeSelected ? 1.8 : 1}
                        strokeOpacity={isEdgeSelected ? 1 : 0.7}
                      />
                      <text
                        x={0}
                        y={3.5}
                        textAnchor="middle"
                        fill={isEdgeSelected ? '#7dd3fc' : strokeColor}
                        fontSize={8.5}
                        fontWeight={800}
                        fontFamily="var(--font-mono, monospace)"
                      >
                        {edge.label}
                      </text>
                    </g>
                  )}
                </g>
              );
            })}
          </svg>

          {/* Interactive Bridge Connector Pills (click to inspect in right sidebar; Shift+Click quick-toggles) */}
          {PIPELINE_EDGES.filter((e) => e.isBridge).map((edge) => {
            const geom = computeEdgeGeometry(edge);
            if (!geom) return null;
            const connected = isEdgeConnected(edge.from, edge.to);
            const toggling = togglingEdgeKey === `${edge.from}->${edge.to}`;
            const isBridgeSelected = Boolean(
              selectedConnector && selectedConnector.from === edge.from && selectedConnector.to === edge.to
            );
            return (
              <button
                key={`bridge_btn_${edge.from}_${edge.to}`}
                type="button"
                data-interactive="true"
                data-testid={`dag-bridge-${edge.from}-${edge.to}`}
                data-connector-selected={isBridgeSelected ? 'true' : 'false'}
                className={`cdag-bridge-pill ${connected ? 'linked' : 'severed'} ${edge.hasSemaphore ? 'semaphore' : ''} ${isBridgeSelected ? 'selected' : ''}`}
                style={{
                  left: `${geom.midX}px`,
                  top: `${geom.midY}px`,
                  borderColor: isBridgeSelected ? '#38bdf8' : connected ? `${edge.accent}88` : '#f87171',
                  color: isBridgeSelected ? '#e0f2fe' : connected ? edge.accent : '#fca5a5',
                }}
                onClick={(e) => {
                  e.stopPropagation();
                  if (e.shiftKey || !onSelectConnector) {
                    onToggleConnector(edge.from, edge.to, !connected);
                  } else {
                    onSelectConnector(edge.from, edge.to);
                  }
                }}
                title={
                  connected
                    ? `${edge.bridgeLabel} LINKED — Click to inspect connector & gate in right sidebar (Shift+Click to sever)`
                    : `${edge.bridgeLabel} SEVERED — Click to inspect connector in right sidebar (Shift+Click to reconnect)`
                }
              >
                <span className="cdag-bridge-dot" style={{ background: connected ? edge.accent : '#f87171' }} />
                <span>{toggling ? '...' : edge.bridgeLabel}</span>
              </button>
            );
          })}

          {/* LAYER 1: Trigger & Hardware Bus Cards */}
          {showTriggers && TRIGGER_NODES.map((tr) => {
            const info = renderTriggerBadge(tr.id);
            return (
              <div
                key={tr.id}
                role="button"
                tabIndex={0}
                data-interactive="true"
                data-testid={`cdag-trigger-${tr.id}`}
                className={`cdag-trigger-card tone-${info.tone}`}
                style={{
                  left: `${tr.x}px`,
                  top: `${tr.y}px`,
                  width: `${tr.w}px`,
                  height: `${tr.h}px`,
                  ['--card-accent' as any]: tr.accent,
                }}
                onClick={() => info.onClick?.()}
                onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); info.onClick?.(); } }}
              >
                <div className="cdag-trigger-head">
                  <span className="cdag-trigger-icon">{info.icon}</span>
                  <span className="cdag-trigger-title">{tr.title}</span>
                  <span className={`cdag-status-chip tone-${info.tone}`}>{info.status}</span>
                </div>
                <div className="cdag-trigger-sub">{tr.subtitle}</div>
                <div className="cdag-trigger-detail">{info.detail}</div>
              </div>
            );
          })}

          {/* LAYER 2 & 3: Group Stage Containers (G1..G5 + R) */}
          {GROUP_STAGES.map((stage) => {
            const running = isGroupRunning(stage.code) || runningPhase === stage.code;
            const stopping = stoppingPhase === stage.code;
            const dimmed = isGroupDimmed(stage.code);
            return (
              <div
                key={stage.code}
                className={`cdag-stage-container ${running ? 'running' : ''} ${dimmed ? 'dimmed' : ''}`}
                data-testid={`cdag-stage-${stage.code}`}
                style={{
                  left: `${stage.x}px`,
                  top: `${stage.y}px`,
                  width: `${stage.w}px`,
                  height: `${stage.h}px`,
                  ['--stage-accent' as any]: stage.accent,
                }}
              >
                <div className="cdag-stage-header">
                  <div className="cdag-stage-title-group">
                    <span className="cdag-stage-dot" style={{ background: stage.accent }} />
                    <span className="cdag-stage-title">{stage.title}</span>
                    {stage.strategy && <span className="cdag-stage-strategy">{stage.strategy}</span>}
                  </div>
                  <div className="cdag-stage-controls">
                    <button
                      type="button"
                      data-interactive="true"
                      className="cdag-stage-btn"
                      data-testid={`dag-group-config-btn-${stage.code}`}
                      onClick={() => onOpenGroupConfig(stage.groupId, stage.code, stage.title)}
                      title={`Configure dynamic SQL parameters for ${stage.title}`}
                    >
                      <Sliders size={10} />
                    </button>
                    {running ? (
                      <button
                        type="button"
                        data-interactive="true"
                        className="cdag-stage-btn stop"
                        data-testid={`dag-group-stop-btn-${stage.code}`}
                        disabled={stopping}
                        onClick={() => onStopGroup(stage.code)}
                        title={`Stop ${stage.title}`}
                      >
                        {stopping ? <RotateCw size={10} className="spin" /> : <Square size={9} fill="currentColor" />}
                        <span>Stop</span>
                      </button>
                    ) : (
                      <button
                        type="button"
                        data-interactive="true"
                        className="cdag-stage-btn run"
                        data-testid={`dag-group-run-btn-${stage.code}`}
                        onClick={() => onRunGroup(stage.code)}
                        title={`Run ${stage.title}`}
                      >
                        {stage.code === 'R' ? <Wrench size={10} /> : <Play size={9} fill="currentColor" />}
                        <span>Run</span>
                      </button>
                    )}
                  </div>
                </div>
              </div>
            );
          })}

          {/* Expressive Node Action Cards (22 Nodes) */}
          {NODE_PLACEMENTS.map((node) => {
            const meta = metaMap.get(node.id);
            const st = getStepStatus(node.id);
            const nodeData = dagStatus?.dag?.nodes?.[node.id] || {};
            const isRunning = runningNodeId === node.id || st.isRunning || st.isActive;
            const isSelected = selectedNodeId === node.id;
            const dimmed = isGroupDimmed(node.groupCode);
            const accent = st.isError ? '#f87171' : meta?.accentColor || '#38bdf8';
            const durationMs = typeof nodeData.duration_ms === 'number' ? nodeData.duration_ms : st.durationMs;
            const isRecoveryNode = node.id === 'troubleshoot_recovery';

            return (
              <div
                key={node.id}
                role="button"
                tabIndex={0}
                data-interactive="true"
                data-testid={`dag-ribbon-node-${node.id}`}
                data-node-status={isRunning ? 'running' : st.isError ? 'error' : st.isDone ? 'done' : 'idle'}
                className={`cdag-node-card ${isSelected ? 'selected' : ''} ${isRunning ? 'running' : ''} ${st.isError ? 'error' : st.isDone ? 'done' : ''} ${dimmed ? 'dimmed' : ''}`}
                style={{
                  left: `${node.x}px`,
                  top: `${node.y}px`,
                  width: `${node.w}px`,
                  height: `${node.h}px`,
                  ['--node-accent' as any]: accent,
                }}
                onClick={() => onClickNode(node.id)}
                onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); onClickNode(node.id); } }}
                onMouseEnter={() => setHoveredNodeId(node.id)}
                onMouseLeave={() => setHoveredNodeId((prev) => (prev === node.id ? null : prev))}
                title={`${meta?.fullName || node.id} — Click for details, SQL config, connectors & isolated run`}
              >
                <div className="cdag-node-head">
                  <span className="cdag-node-badge" style={{ background: `${accent}24`, color: accent, borderColor: `${accent}66` }}>
                    {node.groupCode}.{meta?.step || '1'}
                  </span>
                  <span className="cdag-node-name">{meta?.shortName || node.id}</span>
                  <span className={`cdag-node-state-pill ${isRunning ? 'running' : st.isError ? 'error' : st.isDone ? 'done' : 'idle'}`}>
                    {isRunning ? (
                      <><RotateCw size={8} className="spin" /><span>LIVE</span></>
                    ) : st.isError ? (
                      <><AlertTriangle size={8} /><span>ERR</span></>
                    ) : st.isDone ? (
                      <><CheckCircle2 size={8} /><span>OK</span></>
                    ) : (
                      <span>RDY</span>
                    )}
                  </span>
                </div>

                {/* Live Metric & Trigger Tag */}
                <div className="cdag-node-metric-row">
                  <span className="cdag-node-metric" title={st.metricLabel || meta?.subhead}>
                    {st.metricLabel || meta?.subhead || 'Ready'}
                  </span>
                  {durationMs !== null && durationMs !== undefined && durationMs > 0 && (
                    <span className="cdag-node-dur">
                      {durationMs >= 1000 ? `${(durationMs / 1000).toFixed(1)}s` : `${durationMs}ms`}
                    </span>
                  )}
                </div>

                {/* Underlying Atomic Actions List */}
                {showActions && !isRecoveryNode && (
                  <div className="cdag-node-actions-list" data-testid={`cdag-node-actions-${node.id}`}>
                    {node.actions.map((act, idx) => {
                      const actDone = st.isDone;
                      const actRun = isRunning && idx === 0;
                      return (
                        <div key={act.key} className={`cdag-action-row ${actDone ? 'done' : actRun ? 'running' : ''}`}>
                          <span className="cdag-action-dot" />
                          <span className="cdag-action-label" title={`${act.label} (${act.handler})`}>{act.label}</span>
                        </div>
                      );
                    })}
                  </div>
                )}

                {/* Dedicated 5-Step Live Pathway on R Recovery Card */}
                {isRecoveryNode && (
                  <div className="cdag-recovery-pathway" data-testid="cdag-recovery-pathway">
                    <div className={`cdag-pin-breaker-strip ${isTroubleshootLockout ? 'locked' : 'armed'}`}>
                      {isTroubleshootLockout ? <ShieldAlert size={11} color="#f87171" /> : <ShieldCheck size={11} color="#34d399" />}
                      <span>
                        {isTroubleshootLockout
                          ? `PIN 2992 LOCKED (${teamsPinGuard?.attempts_this_incident ?? 1}/1)`
                          : `PIN 2992 GUARD: ARMED (${teamsPinGuard?.attempts_this_incident ?? 0}/${teamsPinGuard?.max_auto_attempts ?? 1})`}
                      </span>
                    </div>
                    {troubleshootSteps.slice(0, 5).map((ts) => (
                      <div key={ts.id} className={`cdag-recovery-step ${ts.status}`}>
                        {ts.status === 'running' ? (
                          <RotateCw size={9} className="spin" color="#f59e0b" />
                        ) : ts.status === 'passed' || ts.status === 'healed' ? (
                          <CheckCircle2 size={9} color="#34d399" />
                        ) : ts.status === 'failed' || ts.status === 'blocked' ? (
                          <XCircle size={9} color="#f87171" />
                        ) : (
                          <Circle size={8} color="#64748b" />
                        )}
                        <span className="cdag-recovery-step-label">{ts.step}. {ts.label}</span>
                        <span className="cdag-recovery-step-state">{ts.status.toUpperCase()}</span>
                      </div>
                    ))}
                  </div>
                )}

                {/* Footer: Trigger + Data Store Read/Write Chips */}
                <div className="cdag-node-footer">
                  <span className="cdag-node-trig-chip">{node.triggerTag}</span>
                  <div className="cdag-node-io-chips">
                    {node.reads.length > 0 && (
                      <span className="cdag-io-chip read" title={`Reads from: ${node.reads.join(', ')}`}>
                        R:{node.reads.length}
                      </span>
                    )}
                    {node.writes.length > 0 && (
                      <span className="cdag-io-chip write" title={`Writes to: ${node.writes.join(', ')}`}>
                        W:{node.writes.length}
                      </span>
                    )}
                  </div>
                </div>
              </div>
            );
          })}

          {/* LAYER 4: Live Data Table Stores & Artifact Persistence */}
          {showStores && DATA_STORES.map((store) => {
            const metrics = renderStoreMetrics(store.id);
            const isWritingNow = store.writers.some((nid) => {
              const s = getStepStatus(nid);
              return runningNodeId === nid || s.isRunning || s.isActive;
            });
            const isReadingNow = store.readers.some((nid) => {
              const s = getStepStatus(nid);
              return runningNodeId === nid || s.isRunning || s.isActive;
            });
            return (
              <div
                key={store.id}
                role={metrics.onOpen ? 'button' : undefined}
                tabIndex={metrics.onOpen ? 0 : undefined}
                data-interactive="true"
                data-testid={`cdag-store-${store.id}`}
                className={`cdag-store-card ${isWritingNow ? 'writing' : isReadingNow ? 'reading' : ''} ${metrics.onOpen ? 'clickable' : ''}`}
                style={{
                  left: `${store.x}px`,
                  top: `${store.y}px`,
                  width: `${store.w}px`,
                  height: `${store.h}px`,
                  ['--store-accent' as any]: store.accent,
                }}
                onClick={() => metrics.onOpen?.()}
                onKeyDown={(e) => { if (metrics.onOpen && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); metrics.onOpen(); } }}
                onMouseEnter={() => setHoveredStoreId(store.id)}
                onMouseLeave={() => setHoveredStoreId((prev) => (prev === store.id ? null : prev))}
                title={`${store.title} (${store.tables}) — Hover to highlight R/W DAG connections${store.actionLabel ? ` · Click to open ${store.actionLabel}` : ''}`}
              >
                <div className="cdag-store-head">
                  <span className="cdag-store-icon" style={{ color: store.accent, background: `${store.accent}18`, borderColor: `${store.accent}44` }}>
                    {store.engine.includes('Disk') ? <HardDrive size={12} /> : <Database size={12} />}
                  </span>
                  <div style={{ minWidth: 0, flex: 1 }}>
                    <div className="cdag-store-title">{store.title}</div>
                    <div className="cdag-store-engine">{store.engine}</div>
                  </div>
                  {(isWritingNow || isReadingNow) && (
                    <span className={`cdag-store-io-badge ${isWritingNow ? 'w' : 'r'}`}>
                      {isWritingNow ? 'WRITING' : 'READING'}
                    </span>
                  )}
                </div>

                <div className="cdag-store-tables" title={store.tables}>{store.tables}</div>

                <div className="cdag-store-metrics">
                  <div className="cdag-store-primary" style={{ color: store.accent }}>{metrics.primary}</div>
                  <div className="cdag-store-secondary">{metrics.secondary}</div>
                </div>

                <div className="cdag-store-footer">
                  <span className="cdag-store-rw-count">
                    {store.writers.length}W · {store.readers.length}R links
                  </span>
                  {store.actionLabel && metrics.onOpen && (
                    <span className="cdag-store-open-link">
                      <Eye size={9} /><span>{store.actionLabel}</span>
                    </span>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Minimal Bottom Live Operations Strip */}
      <div className="cdag-live-ticker" data-testid="cdag-live-ticker">
        <div className="cdag-ticker-badge">
          <Activity size={11} color={activeRunningNode ? '#00ff9d' : '#38bdf8'} />
          <span>LIVE OPS</span>
        </div>
        <div className="cdag-ticker-events">
          {recentEvents.length > 0 ? (
            recentEvents.slice(0, 2).map((ev) => (
              <span key={ev.id} className="cdag-ticker-item" title={ev.message}>
                <span className="cdag-ticker-time">{ev.timestamp}</span>
                <span className="cdag-ticker-cat">{ev.category}</span>
                <span className="cdag-ticker-msg">{ev.message}</span>
              </span>
            ))
          ) : (
            <span className="cdag-ticker-idle">
              <Camera size={10} /> Drag to pan · Scroll to zoom · Click any node to configure or run
            </span>
          )}
        </div>
      </div>
    </section>
  );
};
