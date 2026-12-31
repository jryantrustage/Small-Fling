-- =============================================================================
-- 002_seed_dag_definitions.sql
-- Seed Definitions for Refactored Split DAG Pipeline Groups, Standardized
-- Per-Group Nodes, Directed Edges, Logic Steps, and Self-Describing Dynamic
-- Configuration Descriptors.
--
-- Pipeline Groups (clean sequential G1..G5 + R Recovery, replacing legacy P0):
--   G1 (bundle_map_acquisition)   : Bundle & Map Acquisition (_map.md)
--   G2 (part_initialization)      : Part Initialization (EOF & Home)
--   G3 (part_capture_alignment)   : Fast Image Capture, Gutter & Word-Wrap Alignment
--   G4 (part_ocr_reproduction)    : Decoupled OCR Scan, Verify & Stitch/Reproduce
--   G5 (post_capture_analyzer)    : Post-Capture Analyzer & Sandbox IDE
--   R  (troubleshooting)          : Auth & Surface Recovery Detour
-- =============================================================================

PRAGMA foreign_keys = ON;

-- -----------------------------------------------------------------------------
-- 1. DAG GROUPS
-- -----------------------------------------------------------------------------
INSERT INTO dag_groups (
    group_id, phase_code, display_order, name, short_label, description,
    accent_color, execution_strategy, legacy_aliases_json, is_conditional, is_enabled
) VALUES
(
    'bundle_map_acquisition', 'G1', 1, 'Bundle & Map', 'G1 · Bundle & Map',
    'Discovers bundle parts and consolidated [project]_map.md, captures _map.md decoupled from OCR with closed-loop 0-gap gutter alignment, and hydrates nested directoryStructure and code_scan_index for every part.',
    '#a78bfa', 'decoupled_capture_then_ocr',
    '["markdown_file_change","bundle_detect","file_change","scan_folder","dag_0","group_0","p0","phase0_file_change"]',
    0, 1
),
(
    'part_initialization', 'G2', 2, 'Initialize Part', 'G2 · Init',
    'Calibrates exact part EOF total lines via HID Ctrl+End (Offline-overlay aware) and flips back to Line 1 via Ctrl+Home.',
    '#60a5fa', 'sequential',
    '["initialize","init","dag_1","group_1","p1","phase1_init"]',
    0, 1
),
(
    'part_capture_alignment', 'G3', 3, 'Capture & Align', 'G3 · Capture & Align',
    'Decoupled high-speed part image capture separating lossless PNG acquisition, gutter line page alignment, non-gutter word-wrap content alignment, and page flipping from OCR, guarded by a hard Pre-OCR 0-Gap Gate.',
    '#34d399', 'decoupled_burst_capture',
    '["capture_entire_markdown","position_navigation","capture","positioning","dag_2","group_2","dag_3","group_3","p2","phase2_capture"]',
    0, 1
),
(
    'part_ocr_reproduction', 'G4', 4, 'OCR & Reproduce', 'G4 · OCR & Reproduce',
    'Decoupled post-capture OCR scan (bounded worker pool + optional MiniCPM-V/Gemini vision), 1:1 row position verification, CODESCAN file type & attribute validation, and deterministic markdown stitching/reproduction.',
    '#22d3ee', 'batched_parallel_ocr',
    '["verify_assemble","verify","assemble","ocr_reproduce","batch_ocr","dag_4","group_4"]',
    0, 1
),
(
    'post_capture_analyzer', 'G5', 5, 'Analyzer & Sandbox', 'G5 · Analyzer',
    'Parses CODESCAN_FILE_START/END markers into a virtual file tree, validates TypeScript/CSS/JSON AST in memfs with auto-healing, and materializes the Monaco Sandbox IDE.',
    '#38bdf8', 'sequential',
    '["analyzer","post_capture","dag_5","group_5","p3","phase3_analyzer"]',
    0, 1
),
(
    'troubleshooting', 'R', 99, 'Recovery Detour', 'R · Recovery',
    'Conditional tracking-loss and Corporate Portal authentication recovery with single-attempt Teams PIN (2992) lockout circuit-breaker, window maximize restoration, and frontier realignment.',
    '#f59e0b', 'conditional_detour',
    '["troubleshoot","troubleshoot_recovery","recovery","dag_t","group_t","phase_t_troubleshoot"]',
    1, 1
)
ON CONFLICT(group_id) DO UPDATE SET
    phase_code = excluded.phase_code,
    display_order = excluded.display_order,
    name = excluded.name,
    short_label = excluded.short_label,
    description = excluded.description,
    accent_color = excluded.accent_color,
    execution_strategy = excluded.execution_strategy,
    legacy_aliases_json = excluded.legacy_aliases_json,
    is_conditional = excluded.is_conditional,
    updated_at = datetime('now');

-- -----------------------------------------------------------------------------
-- 2. DAG NODES (Standardized Per-Group Naming & Scoped 1..N Step Badges)
-- -----------------------------------------------------------------------------
INSERT INTO dag_nodes (
    node_id, group_id, step_order, step_badge, standard_name, compact_label,
    title, subhead, description, logic_role, accent_color, pos_x, pos_y, legacy_aliases_json
) VALUES
-- Group G1: Bundle & Map Acquisition
(
    'markdown_file_change', 'bundle_map_acquisition', 1, '1',
    'Detect Bundle', 'Detect Bundle',
    '1. Detect Bundle & Map Queue',
    'Discover _map.md & Split Parts 1..N',
    'Catalogs the active Teams/OneDrive markdown bundle (including tech-stack subfolders), differentiates consolidated _map.md from headerless _part#.md files, and queues parts.',
    'detect_bundle', '#d2a8ff', 60.0, 140.0,
    '["node_0","file_change","scan_folder","bundle_detect"]'
),
(
    'part_metadata_scan', 'bundle_map_acquisition', 2, '2',
    'Image Capture', 'Image Capture',
    '2. Image Capture (_map.md)',
    'Decoupled Fast Map Capture & Hydration',
    'Opens ONLY consolidated [project]_map.md, captures all frames up to CODESCAN_MAP_END decoupled from full-body OCR, parses map.json, and hydrates all part SQLite records.',
    'image_capture', '#c084fc', 240.0, 140.0,
    '["node_0b","part_metadata","bundle_part_metadata","part_header_capture","bundle_map_scan","bundle_map_capture"]'
),
(
    'map_position_verify', 'bundle_map_acquisition', 3, '3',
    'Gutter Alignment', 'Gutter Align',
    '3. Gutter Alignment & 0-Gap Gate',
    'Bottom->Top Alignment • Immediate Up-Arrow • 0 Gaps',
    'Closed-loop gutter position verifier placing each previous map page bottom line on top of the next page. Enforces a mandatory Pre-OCR 0-Gap Gate with surgical gap-fill before OCR.',
    'gutter_align', '#10b981', 420.0, 140.0,
    '["node_0p","0p","map_pos_verify","map_zero_gap_gate"]'
),
(
    'part_directory_structure', 'bundle_map_acquisition', 4, '4',
    'Map Structure', 'Map Structure',
    '4. Stitch / Reproduce Map Tree',
    'Hydrate Nested directoryStructure [Lstart-Lend]',
    'Extracts and reproduces every part''s nested directoryStructure (folders, files, and [Lstart-Lend] line ranges) from _map.md and correlates counts against filesInPart.',
    'stitch_reproduce', '#a855f7', 600.0, 140.0,
    '["node_0c","dir_structure","directory_structure","map_directory_structure"]'
),
(
    'part_codescan_index', 'bundle_map_acquisition', 5, '5',
    'Verify File Type', 'Verify Files',
    '5. Verify File Type & Index',
    'Hydrate code_scan_index • Stop at MAP_END',
    'Hydrates and cross-validates every part''s nested code_scan_index (#, path, type, lines, bytes, startLine, endLine) from _map.md without polluting split-part frames.',
    'verify_file_type', '#22d3ee', 780.0, 140.0,
    '["node_0d","codescan_index","codescan_index_stop","map_codescan_index"]'
),

-- Group G2: Part Initialization
(
    'init_end', 'part_initialization', 1, '1',
    'Calibrate EOF', 'Calibrate EOF',
    '1. Calibrate EOF (Ctrl+End)',
    'HID Ctrl+End & Offline-Aware EOF Probe',
    'Sends HID Ctrl+End, verifies gutter at physical EOF (accounting for Offline overlay occlusion), and calibrates target_total_lines.',
    'calibrate_eof', '#58a6ff', 960.0, 140.0,
    '["node_1","node_1_end"]'
),
(
    'reset_home', 'part_initialization', 2, '2',
    'Flip to Home', 'Flip Home',
    '2. Flip to Home (Ctrl+Home)',
    'HID Ctrl+Home & Verify Line 1 Top',
    'Sends HID Ctrl+Home to return to Line 1 and verifies Line 1 sits cleanly at the top gutter before fast capture begins.',
    'flip_page', '#a371f7', 1140.0, 140.0,
    '["node_2","node_2_home"]'
),

-- Group G3: Fast Part Image Capture & Page Alignment (Decoupled from OCR!)
(
    'frame_acquire', 'part_capture_alignment', 1, '1',
    'Image Capture', 'Image Capture',
    '1. Image Capture',
    'Lossless PNG • Modal/Fullscreen/Dup Guards',
    'Captures lossless external display PNG frames decoupled from full-body OCR. Enforces mini-modal dismissal, fullscreen/dark/edit guards, orange focus-ring check, and duplicate MAD/hash blocking.',
    'image_capture', '#00ff9d', 1340.0, 140.0,
    '["node_3","frame_capture","capture"]'
),
(
    'part_gutter_align', 'part_capture_alignment', 2, '2',
    'Gutter Alignment', 'Gutter Align',
    '2. Gutter Alignment',
    'Fast Gutter Probe • Caret Tracker • 0-Gap Rollback',
    'Runs sub-150ms gutter-strip probe and blinking-caret row tracker to verify bottom->top continuity, compute pixel-exact visual-row scroll delta, trigger immediate Up-Arrow rollback on overshoot, and guard monotonic frontier.',
    'gutter_align', '#10b981', 1520.0, 140.0,
    '["gutter_align","part_position_verify","node_3g"]'
),
(
    'part_wrap_align', 'part_capture_alignment', 3, '3',
    'Word-Wrap Alignment', 'Wrap Align',
    '3. Word-Wrap Alignment',
    'Non-Gutter Content • Anchor & Visual-Row Stride',
    'Handles non-gutter word-wrapped continuation pages and bottom-wrapped lines via character_tracking_mode, bottom/target text anchors, bright-frame sanity checks, and pixel-diff forward-progress verification.',
    'wrap_align', '#f472b6', 1700.0, 140.0,
    '["wrap_align","word_wrap_align","character_tracking_align","node_3w"]'
),
(
    'part_gap_backtrack', 'part_capture_alignment', 4, '4',
    'Gap Backtrack', 'Gap Backtrack',
    '4. Gap Backtrack (Zero-Skip Guard)',
    'Immediate Up-Arrow • PageUp • Wrap Anchor Recovery',
    'Mandatory zero-skip backtrack node: whenever ANY gutter line number (cur_top > frontier + 1, even when exiting word-wrap mode) OR word-wrap reference point (bottom_text + 1) is skipped, halts forward capture and navigates back via Up-Arrow/PageUp/anchor-lock — refusing to save or proceed until 0-skip alignment is verified.',
    'gap_backtrack', '#f59e0b', 1880.0, 140.0,
    '["gap_backtrack","zero_skip_backtrack","node_3r"]'
),
(
    'arrow_down', 'part_capture_alignment', 5, '5',
    'Flip Page', 'Flip Page',
    '5. Flip Page',
    'Calibrated Arrow Burst • Passive Settle • Offline EOF',
    'Dispatches calibrated caret-aware DPAD_DOWN bursts targeting prev_safe_bottom + 1 above the Offline icon with upfront IME suppression, passive viewport settle polling, focus-ring inner tap recovery, and Offline-aware EOF detection.',
    'flip_page', '#ffa657', 2060.0, 140.0,
    '["node_6","navigation","flip_page"]'
),
(
    'verification_trigger', 'part_capture_alignment', 6, '6',
    'Verify Gate', '0-Gap Gate',
    '6. Verify Gate (0-Gap & Qualifiers)',
    'Pre-OCR 0-Gap Audit • Surgical Fill • Qualifiers',
    'Audits captured frame coverage across 1..EOF (running surgical gap-fill sweeps if any gap exists) and evaluates environmental qualifiers before handing off to G4 OCR & Reproduction.',
    'verify_gate', '#58a6ff', 2240.0, 140.0,
    '["node_7","verify","pre_ocr_gate"]'
),

-- Group G4: Decoupled OCR Scan, Verification & Reproduction
(
    'batch_frames_ocr', 'part_ocr_reproduction', 1, '1',
    'OCR Scan', 'OCR Scan',
    '1. OCR Scan (Batched Parallel)',
    'Bounded Worker Pool • Row-Locked RapidOCR',
    'Executes high-precision row-locked RapidOCR across all 0-gap captured PNG frames in strict ascending order using a bounded parallel worker pool (4x-12x faster than synchronous per-page OCR).',
    'ocr_scan', '#00ff9d', 2260.0, 140.0,
    '["node_9","sequential_rescan","batch_ocr"]'
),
(
    'local_ai_ocr', 'part_ocr_reproduction', 2, '2',
    'AI OCR', 'AI OCR',
    '2. AI OCR (Vision / Fallback)',
    'MiniCPM-V / Gemini Precision Pass & Coupled Fallback',
    'Optional multimodal AI vision transcription (MiniCPM-V Ollama or Gemini Cloud) for targeted hard frames, steering-guided repairs, or legacy per-page coupled execution mode.',
    'ai_ocr', '#388bfd', 2440.0, 140.0,
    '["node_4","node_3b","node_3_5","ai_ocr","local_ocr","minicpm"]'
),
(
    'frame_ocr', 'part_ocr_reproduction', 3, '3',
    'Verify Position', 'Verify Pos',
    '3. Verify Position (1:1 Row Lock)',
    'Gutter-to-Row Verification & Shift Repair',
    'Verifies every transcribed line maps 1:1 to its physical horizontal row slice, resolves leading/trailing wrapped continuation chunks, and auto-repairs any shifted rows.',
    'verify_position', '#8957e5', 2620.0, 140.0,
    '["node_5","ocr","gutter_ocr","frame_ocr_extract"]'
),
(
    'file_marker_detect', 'part_ocr_reproduction', 4, '4',
    'Verify File Type', 'Verify File Type',
    '4. Verify File Type & Markers',
    '### N. `path` • CODESCAN Type/Size/Lines/Chars',
    'Detects ### <num>. `<path>` headings and CODESCAN_FILE_START/END markers, validates file type, byte size, line count, and char count against _map.md codescan_index, and links source frames.',
    'verify_file_type', '#22d3ee', 2800.0, 140.0,
    '["node_5b","file_marker","codescan_marker_detect"]'
),
(
    'document_assemble', 'part_ocr_reproduction', 5, '5',
    'Stitch / Reproduce', 'Stitch / Repro',
    '5. Stitch / Reproduce Markdown',
    'Overlap Merge • Wrap Stitch • Export & Chain',
    'Deterministically merges overlapping frames and wrapped line chunks into continuous reproduced markdown, runs steering-guided mismatch repairs, exports .md to disk, and triggers next part or G5 Analyzer.',
    'stitch_reproduce', '#bc8cff', 2980.0, 140.0,
    '["node_8","assemble","markdown_assemble","stitch_reproduce"]'
),

-- Group G5: Post-Capture Analyzer & Sandbox IDE
(
    'markdown_tag_parser', 'post_capture_analyzer', 1, '1',
    'Parse VFS', 'Parse VFS',
    '1. Parse VFS & Pre-Compile Fix',
    'Meta Tags • Lineage • OCR Substitutions',
    'Correlates CODESCAN meta tags across bundle parts into VFS files and source image gutters, applies deterministic pre-compile OCR fixes, and builds baseline scores.',
    'parse_vfs', '#38bdf8', 3180.0, 140.0,
    '["node_10","tag_parser","parse_vfs_tags"]'
),
(
    'ast_compiler_validator', 'post_capture_analyzer', 2, '2',
    'Verify AST', 'Verify AST',
    '2. Verify AST & TypeScript Compile',
    'memfs Compiler • Auto-Heal • Dual Scores',
    'Validates VFS TypeScript/JavaScript/CSS/JSON files via memfs TypeScript Compiler API, auto-heals syntax errors from source crops, and computes Raw OCR vs Corrected scores.',
    'verify_ast', '#f59e0b', 3360.0, 140.0,
    '["node_11","ast_validator","ts_compiler_check"]'
),
(
    'sandbox_ide', 'post_capture_analyzer', 3, '3',
    'Sandbox IDE', 'Sandbox IDE',
    '3. Sandbox IDE & Diff Ready',
    'Materialize VFS • Diff View • Monaco IDE',
    'Materializes VFS files to disk, links shared node_modules, and publishes interactive OCR Diff View, lineage connectors, and Monaco Sandbox IDE.',
    'sandbox_ide', '#10b981', 3540.0, 140.0,
    '["node_12","sandbox_vfs","monaco_vfs"]'
),

-- Group R: Conditional Troubleshooting & Auth Recovery
(
    'troubleshoot_recovery', 'troubleshooting', 1, 'R',
    'Auth & Recovery', 'Recovery',
    'R. Auth & Surface Recovery',
    'Tracking Loss • Phone PIN 2992 Lockout Guard',
    'Triggered when line or wrapped content tracking is lost. Audits Phone Display #0 and Desktop Corporate Portal auth, applies single-attempt Teams PIN 2992 with lockout breaker, restores editor surface, and realigns frontier.',
    'recovery', '#f59e0b', 1700.0, 290.0,
    '["node_t","troubleshoot","troubleshooting","auth_recovery"]'
)
ON CONFLICT(node_id) DO UPDATE SET
    group_id = excluded.group_id,
    step_order = excluded.step_order,
    step_badge = excluded.step_badge,
    standard_name = excluded.standard_name,
    compact_label = excluded.compact_label,
    title = excluded.title,
    subhead = excluded.subhead,
    description = excluded.description,
    logic_role = excluded.logic_role,
    accent_color = excluded.accent_color,
    pos_x = excluded.pos_x,
    pos_y = excluded.pos_y,
    legacy_aliases_json = excluded.legacy_aliases_json,
    updated_at = datetime('now');

-- -----------------------------------------------------------------------------
-- 3. DIRECTED DAG EDGES (Including Split G3 Capture -> G4 OCR/Reproduce Flow)
-- -----------------------------------------------------------------------------
INSERT INTO dag_edges (
    edge_id, from_node_id, to_node_id, condition, label, enabled, is_loopback, has_semaphore, display_order
) VALUES
-- G1 Bundle & Map Acquisition
('markdown_file_change->part_metadata_scan', 'markdown_file_change', 'part_metadata_scan', 'ON_BUNDLE_MAP', 'Bundle & _map.md Detected -> Image Capture', 1, 0, 0, 10),
('part_metadata_scan->map_position_verify', 'part_metadata_scan', 'map_position_verify', 'ON_MAP_CAPTURED', 'Map Frames Captured -> Gutter Alignment & 0-Gap Gate', 1, 0, 0, 20),
('map_position_verify->part_directory_structure', 'map_position_verify', 'part_directory_structure', 'ON_ZERO_GAPS_VERIFIED', '0 Gaps Verified -> Batch Map OCR & Map Structure', 1, 0, 0, 30),
('part_metadata_scan->part_directory_structure', 'part_metadata_scan', 'part_directory_structure', 'ON_MAP_HEADERS_PARSED', 'Map Headers Parsed -> Extract Nested Directory Trees', 1, 0, 0, 35),
('part_directory_structure->part_codescan_index', 'part_directory_structure', 'part_codescan_index', 'ON_MAP_DIR_TREE_PARSED', 'Map Dir Tree Ready -> Verify File Type & Index', 1, 0, 0, 40),
('part_codescan_index->init_end', 'part_codescan_index', 'init_end', 'ON_SUCCESS', 'G1 Complete -> G2 Initialize Part', 1, 0, 0, 50),
('part_metadata_scan->init_end', 'part_metadata_scan', 'init_end', 'ON_SUCCESS', 'Map Hydrated -> G2 Initialize Part', 1, 0, 0, 52),
('markdown_file_change->init_end', 'markdown_file_change', 'init_end', 'ON_SUCCESS', 'G1 -> G2 Initialize Part', 1, 0, 0, 55),

-- G2 Part Initialization
('init_end->reset_home', 'init_end', 'reset_home', 'ON_SUCCESS', 'EOF Calibrated -> Flip to Home (Line 1)', 1, 0, 0, 60),
('reset_home->frame_acquire', 'reset_home', 'frame_acquire', 'ON_SUCCESS', 'Line 1 Verified -> G3 Fast Image Capture', 1, 0, 0, 70),

-- G3 Decoupled Fast Capture & Alignment Loop (Zero OCR Stalls & Zero Skips!)
('frame_acquire->part_gutter_align', 'frame_acquire', 'part_gutter_align', 'ON_SUCCESS', 'Raw Frame -> Fast Gutter Alignment & 0-Gap Check', 1, 0, 0, 80),
('part_gutter_align->part_wrap_align', 'part_gutter_align', 'part_wrap_align', 'ON_SUCCESS', 'Check Non-Gutter Word-Wrap / Character Tracking', 1, 0, 0, 90),
('part_gutter_align->part_gap_backtrack', 'part_gutter_align', 'part_gap_backtrack', 'ON_GUTTER_SKIP', 'Line Skipped -> Immediate Up-Arrow Gap Backtrack', 1, 0, 0, 92),
('part_wrap_align->part_gap_backtrack', 'part_wrap_align', 'part_gap_backtrack', 'ON_WRAP_OR_GUTTER_CHECK', 'Verify Zero-Skip Gutter & Wrap Reference Point', 1, 0, 0, 95),
('part_gap_backtrack->arrow_down', 'part_gap_backtrack', 'arrow_down', 'ON_ZERO_SKIP_VERIFIED', '0-Skip Verified -> Flip Page (Calibrated Down Arrow)', 1, 0, 0, 98),
('part_wrap_align->arrow_down', 'part_wrap_align', 'arrow_down', 'ON_SUCCESS', 'Alignment Verified -> Flip Page (Down Arrow)', 1, 0, 0, 100),
('arrow_down->verification_trigger', 'arrow_down', 'verification_trigger', 'ON_SUCCESS', 'Page Flipped -> Verify Gate (0-Gap & Qualifiers)', 1, 0, 1, 110),
('verification_trigger->frame_acquire', 'verification_trigger', 'frame_acquire', 'ON_MORE_PAGES', 'Loop Back -> Capture Next Page Until EOF', 1, 1, 0, 120),

-- G3 -> G4 Decoupled Handoff (After Pre-OCR 0-Gap Gate Passes!)
('verification_trigger->batch_frames_ocr', 'verification_trigger', 'batch_frames_ocr', 'ON_ZERO_GAPS_EOF', 'G3 0-Gap Capture EOF -> G4 Parallel Batch OCR Scan', 1, 0, 1, 130),

-- G4 Decoupled OCR Scan, Verify & Reproduce
('batch_frames_ocr->local_ai_ocr', 'batch_frames_ocr', 'local_ai_ocr', 'ON_SUCCESS', 'Batch OCR Done -> Optional AI Vision Refinement', 1, 0, 0, 140),
('local_ai_ocr->frame_ocr', 'local_ai_ocr', 'frame_ocr', 'ON_SUCCESS', 'OCR Complete -> Verify 1:1 Row Position', 1, 0, 1, 150),
('frame_ocr->file_marker_detect', 'frame_ocr', 'file_marker_detect', 'ON_SUCCESS', 'Position Verified -> Verify File Type & CODESCAN Attrs', 1, 0, 0, 160),
('file_marker_detect->document_assemble', 'file_marker_detect', 'document_assemble', 'ON_SUCCESS', 'File Types Verified -> Stitch / Reproduce Markdown', 1, 0, 0, 170),

-- Legacy Coupled Per-Page Fallback Edges (Used ONLY when execution_mode='coupled_per_page')
('frame_acquire->local_ai_ocr', 'frame_acquire', 'local_ai_ocr', 'ON_COUPLED_MODE', 'Legacy Coupled Mode -> Per-Page AI OCR', 1, 0, 0, 172),
('file_marker_detect->arrow_down', 'file_marker_detect', 'arrow_down', 'ON_COUPLED_MODE', 'Legacy Coupled Mode -> Flip Page', 1, 0, 0, 174),
('verification_trigger->document_assemble', 'verification_trigger', 'document_assemble', 'ON_COUPLED_MODE', 'Legacy Coupled Mode -> Per-Page Assemble', 1, 0, 0, 176),
('document_assemble->frame_acquire', 'document_assemble', 'frame_acquire', 'ON_COUPLED_LOOPBACK', 'Legacy Coupled Loopback -> Next Frame', 1, 1, 0, 178),
('document_assemble->batch_frames_ocr', 'document_assemble', 'batch_frames_ocr', 'ON_RESCAN_REQUEST', 'Manual Full Batch Rescan Trigger', 1, 0, 0, 179),

-- G4 -> G1 Multipart Chaining & G4 -> G5 Analyzer Handoff
('document_assemble->markdown_file_change', 'document_assemble', 'markdown_file_change', 'ON_PART_EOF', 'Part Complete -> Switch Next Markdown Part', 1, 0, 0, 180),
('document_assemble->markdown_tag_parser', 'document_assemble', 'markdown_tag_parser', 'ON_EOF', '100% Reproduced -> G5 Parse VFS Tags', 1, 0, 0, 190),
('markdown_file_change->markdown_tag_parser', 'markdown_file_change', 'markdown_tag_parser', 'ON_BUNDLE_EOF', 'All Bundle Parts Complete -> G5 Analyzer', 1, 0, 0, 195),

-- G5 Post-Capture Analyzer & Sandbox IDE
('markdown_tag_parser->ast_compiler_validator', 'markdown_tag_parser', 'ast_compiler_validator', 'ON_SUCCESS', 'VFS Parsed -> Verify TypeScript AST', 1, 0, 0, 200),
('ast_compiler_validator->sandbox_ide', 'ast_compiler_validator', 'sandbox_ide', 'ON_SUCCESS', 'AST Verified -> Materialize Sandbox IDE', 1, 0, 0, 210),

-- R Conditional Recovery Detour Edges
('frame_acquire->troubleshoot_recovery', 'frame_acquire', 'troubleshoot_recovery', 'ON_TRACKING_LOST', 'Tracking Lost -> Auth & Surface Recovery', 1, 0, 0, 300),
('part_gutter_align->troubleshoot_recovery', 'part_gutter_align', 'troubleshoot_recovery', 'ON_TRACKING_LOST', 'Gutter Lost -> Auth & Surface Recovery', 1, 0, 0, 305),
('part_wrap_align->troubleshoot_recovery', 'part_wrap_align', 'troubleshoot_recovery', 'ON_TRACKING_LOST', 'Wrapped Content Stalled -> Recovery', 1, 0, 0, 310),
('part_gap_backtrack->troubleshoot_recovery', 'part_gap_backtrack', 'troubleshoot_recovery', 'ON_BACKTRACK_FAILED', 'Unclosed Skip -> Auth & Surface Recovery', 1, 0, 0, 312),
('local_ai_ocr->troubleshoot_recovery', 'local_ai_ocr', 'troubleshoot_recovery', 'ON_TRACKING_LOST', 'Non-Editor / Auth Screen -> Recovery', 1, 0, 0, 315),
('frame_ocr->troubleshoot_recovery', 'frame_ocr', 'troubleshoot_recovery', 'ON_TRACKING_LOST', 'Gutter Lost -> Recovery', 1, 0, 0, 320),
('arrow_down->troubleshoot_recovery', 'arrow_down', 'troubleshoot_recovery', 'ON_TRACKING_LOST', 'Flip Page Blocked -> Recovery', 1, 0, 0, 325),
('troubleshoot_recovery->frame_acquire', 'troubleshoot_recovery', 'frame_acquire', 'ON_RECOVERED', 'Recovered -> Resume Fast Capture', 1, 1, 0, 330)
ON CONFLICT(edge_id) DO UPDATE SET
    from_node_id = excluded.from_node_id,
    to_node_id = excluded.to_node_id,
    condition = excluded.condition,
    label = excluded.label,
    is_loopback = excluded.is_loopback,
    has_semaphore = excluded.has_semaphore,
    display_order = excluded.display_order;

-- -----------------------------------------------------------------------------
-- 4. SELF-DESCRIBING NODE LOGIC STEPS
-- -----------------------------------------------------------------------------
INSERT INTO dag_logic_steps (step_id, node_id, step_order, step_key, title, description, handler_hint, is_optional) VALUES
-- G1 Logic Steps
('mfc_1', 'markdown_file_change', 1, 'folder_discovery', 'Discover Bundle & Map Files', 'Scans OneDrive/Teams directory to separate _map.md from _part#.md files across tech-stack folders.', 'predetermine_bundle_files', 0),
('mfc_2', 'markdown_file_change', 2, 'surface_readiness', 'Verify Editor Surface Modes', 'Ensures maximized fullscreen window, Dark Mode, and single-pane Edit Mode.', 'prepare_markdown_editor', 0),
('mfc_3', 'markdown_file_change', 3, 'handoff', 'Phase Handoff & Part Switching', 'Chains to G2 Initialize or G5 Analyzer upon bundle completion.', 'transition_to_next_multipart_project', 0),

('pms_1', 'part_metadata_scan', 1, 'map_capture', 'Decoupled _map.md Image Capture', 'Opens consolidated _map.md and bursts PNG screenshots up to CODESCAN_MAP_END without inline body OCR.', 'scan_bundle_map_pages', 0),
('pms_2', 'part_metadata_scan', 2, 'map_ocr_hydrate', 'Batch Map OCR & Part Hydration', 'OCRs verified 0-gap frames, repairs JSON schema, and hydrates every part project in SQLite.', 'parse_bundle_map_markdown', 0),

('mpv_1', 'map_position_verify', 1, 'gutter_probe', 'Fast Gutter Probe & Rollback', 'Probes gutter bounds (~100ms) and arrows UP immediately on any overshoot gap.', 'probe_map_gutter_bounds_fast', 0),
('mpv_2', 'map_position_verify', 2, 'zero_gap_gate', 'Pre-OCR 0-Gap Gate & Surgical Fill', 'Computes exact gap_count across 1..EOF and blocks OCR until gap_count == 0.', 'compute_missing_line_ranges', 0),

('pds_1', 'part_directory_structure', 1, 'dir_extract', 'Extract Nested Directory Trees', 'Hydrates per-part directoryStructure and [Lstart-Lend] file ranges from _map.md.', 'part_directory_structure_node', 0),
('pci_1', 'part_codescan_index', 1, 'index_validate', 'Validate Nested code_scan_index', 'Hydrates expected file type/size/lines/chars index and stops strictly at CODESCAN_MAP_END.', 'part_codescan_index_node', 0),

-- G2 Logic Steps
('ie_1', 'init_end', 1, 'hid_eof', 'Send HID Ctrl+End & Probe EOF', 'Jumps to physical end-of-file and reads last gutter line with Offline-overlay compensation.', 'send_hid_keycombination', 0),
('rh_1', 'reset_home', 1, 'hid_home', 'Send HID Ctrl+Home & Verify Line 1', 'Returns cursor to Line 1 and confirms Line 1 sits cleanly in the top gutter.', 'send_hid_keycombination', 0),

-- G3 Logic Steps (Split Capture & Alignment!)
('fa_1', 'frame_acquire', 1, 'display_capture', 'Lossless External Display Capture', 'Acquires raw PNG screenshot from external desktop display with minimal settle delay.', 'capture_external_screenshot', 0),
('fa_2', 'frame_acquire', 2, 'surface_guards', 'Mini-Modal, Fullscreen & Focus Guards', 'Dismisses floating pop-ups, auto-maximizes clipped windows via □ control, and detects orange outer focus ring.', 'resolve_and_dismiss_mini_modals', 0),
('fa_3', 'frame_acquire', 3, 'duplicate_guard', 'Duplicate Viewport Hash & MAD Guard', 'Blocks identical/frozen screenshots (viewport_hash & body MAD < threshold) and triggers inline unblock.', '_find_duplicate_match', 0),

('pga_1', 'part_gutter_align', 1, 'fast_gutter_probe', 'Fast Gutter-Strip Probe & Caret Detect', 'Reads gutter top/safe_bottom/bottom bounds (~100ms) and detects live blinking caret row (~2ms).', 'probe_map_gutter_bounds_fast', 0),
('pga_2', 'part_gutter_align', 2, 'overshoot_rollback', 'Immediate Gap Detection & Up-Arrow Rollback', 'Halts immediately if cur_top > frontier + 1 and rolls back via Up-Arrow so prev safe_bottom lands on top.', 'part_gutter_align_node', 0),
('pga_3', 'part_gutter_align', 3, 'frontier_guard', 'Monotonic Frontier Guard', 'Prevents stray low line digits (<=15) from regressing a deep frontier (>=25).', 'part_gutter_align_node', 0),

('pwa_1', 'part_wrap_align', 1, 'wrap_detection', 'Non-Gutter Word-Wrap Detection', 'Detects 0-gutter continuation pages and bottom-wrapped lines via detect_line_wrap_state without false positives on bright screens.', 'detect_line_wrap_state', 0),
('pwa_2', 'part_wrap_align', 2, 'anchor_tracking', 'Text Anchor & Visual-Row Stride Calculation', 'Captures bottom_text_anchor, target_top_text_anchor, and bottom_anchor_window to compute exact 20-row visual stride.', 'part_wrap_align_node', 0),
('pwa_3', 'part_wrap_align', 3, 'progress_verify', 'Pixel-Diff Forward Progress Gate', 'Verifies editor_viewport_changed between consecutive wrapped frames so character-tracking never loops on a stalled screen.', 'editor_viewport_changed', 0),

('pgb_1', 'part_gap_backtrack', 1, 'gutter_backtrack', 'Gutter Skip Up-Arrow / PageUp Backtrack', 'Immediately stops forward capture when cur_top > frontier + 1 (even on word-wrap exit) and navigates back via Up-Arrow / PageUp / target-line nav.', 'execute_gutter_gap_backtrack', 0),
('pgb_2', 'part_gap_backtrack', 2, 'wrap_anchor_backtrack', 'Word-Wrap Reference-Point Backtrack', 'Verifies bottom_text_anchor + 1 on 0-gutter wrapped continuations and rolls back via Up-Arrow / PD replay on any text overshoot.', 'execute_wrap_anchor_backtrack', 0),
('pgb_3', 'part_gap_backtrack', 3, 'zero_skip_refusal', 'Hard Zero-Skip Refusal Gate', 'Refuses to save a gapped frame or advance to Flip Page if any skipped line or wrap anchor cannot be closed.', 'part_gap_backtrack_node', 0),

('ad_1', 'arrow_down', 1, 'stride_dispatch', 'Accelerated Viewport Step Dispatch', 'Computes exact visual-row delta + caret traversal arrows and sends burst DPAD_DOWN with upfront IME suppression.', 'dispatch_accelerated_viewport_step', 0),
('ad_2', 'arrow_down', 2, 'passive_settle', 'Passive Settle Polling & Focus Unblock', 'Polls viewport change passively before retrying (eliminating double-jumps) and taps inner editor on stall.', '_wait_for_viewport_settle', 0),
('ad_3', 'arrow_down', 3, 'offline_eof', 'Offline-Overlay Aware EOF Detection', 'Detects true physical EOF even when the Teams Offline pill occludes the final 1-4 tail lines.', 'is_eof_reached_with_offline_awareness', 0),

('vt_1', 'verification_trigger', 1, 'zero_gap_audit', 'Pre-OCR 0-Gap Coverage Audit', 'Verifies captured frames cover 1..EOF with zero missing line ranges and runs surgical gap-fill sweep if needed.', 'compute_missing_line_ranges', 0),
('vt_2', 'verification_trigger', 2, 'qualifier_check', 'Environmental Qualifier Check', 'Evaluates blocking classifiers (modal overlay, PIN prompt, IME, fullscreen) before proceeding.', 'evaluate_node_5_decision', 0),

-- G4 Logic Steps (Decoupled OCR, Verify & Reproduce!)
('bfo_1', 'batch_frames_ocr', 1, 'parallel_ocr_pool', 'Bounded Parallel RapidOCR Worker Pool', 'Scans ordered 0-gap captured PNG frames concurrently in bounded batches preserving strict ascending line order.', 'sequential_rescan_all_frames_task', 0),
('bfo_2', 'batch_frames_ocr', 2, 'wrap_chunk_merge', 'Wrapped Continuation Chunk Assembly', 'Reassembles leading_wrapped_continuation and _wrap#### continuation frames onto their parent gutter line.', 'append_wrapped_continuation_line', 0),

('lao_1', 'local_ai_ocr', 1, 'vision_ocr', 'Multimodal Vision AI OCR (Optional / Fallback)', 'Invokes MiniCPM-V (Ollama) or Gemini Cloud Vision for high-ambiguity repairs or coupled per-page mode.', 'scan_image_with_minicpm', 1),

('fo_1', 'frame_ocr', 1, 'row_position_lock', '1:1 Physical Row Position Verification', 'Cross-checks OCR text rows against horizontal image slices and repairs shifted or blank-locked lines.', 'verify_and_repair_ocr_line_positions', 0),

('fmd_1', 'file_marker_detect', 1, 'marker_parse', 'File Heading & CODESCAN Marker Scan', 'Extracts ### N. `path` headings and CODESCAN_FILE_START/END tags (including wrapped cross-frame tags).', 'parse_codescan_start_attributes', 0),
('fmd_2', 'file_marker_detect', 2, 'attribute_verify', 'File Type, Size, Lines & Chars Verification', 'Verifies extracted file attributes against _map.md codescan_index and updates live sidebar validation chips.', 'verify_codescan_file_markers_and_metrics', 0),

('da_1', 'document_assemble', 1, 'steering_repair', 'Steering-Guided Mismatch Rescan', 'Automatically re-OCRs correlated PNG frames for any closed file block with metric discrepancies.', 'auto_rescan_mismatched_files_with_steering_guide', 0),
('da_2', 'document_assemble', 2, 'markdown_export', 'Reproduce Markdown & Multipart Chain', 'Writes verified reproduced markdown to storage/exports and triggers next part or G5 Analyzer.', 'export_project_markdown_to_disk', 0),

-- G5 Logic Steps
('mtp_1', 'markdown_tag_parser', 1, 'vfs_parse', 'Parse VFS Tree & Pre-Compile Fixes', 'Extracts VFS files from reproduced markdown and runs deterministic OCR symbol substitutions.', 'markdown_tag_parser_node', 0),
('acv_1', 'ast_compiler_validator', 1, 'ast_compile', 'TypeScript memfs AST Compilation & Auto-Heal', 'Compiles VFS in memfs and heals remaining syntax errors using original PNG line crops.', 'ast_compiler_validator_node', 0),
('si_1', 'sandbox_ide', 1, 'materialize_ide', 'Materialize Sandbox Workspace', 'Writes VFS to disk, links node_modules, and opens Monaco IDE & Diff View.', 'sandbox_ide_node', 0),

-- R Logic Steps
('tr_1', 'troubleshoot_recovery', 1, 'tracking_audit', 'Tracking Loss & Auth Screen Audit', 'Evaluates gutter/content tracking health and checks Phone Display #0 for Corporate Portal auth.', 'evaluate_tracking_health', 0),
('tr_2', 'troubleshoot_recovery', 2, 'pin_guard', 'Single-Attempt Teams PIN (2992) Breaker', 'Submits Teams PIN 2992 at most once per incident and trips lockout guard immediately on failure.', 'auto_handle_pin_authentication', 0),
('tr_3', 'troubleshoot_recovery', 3, 'surface_realign', 'Restore Editor & Realign Frontier', 'Maximizes window, restores Dark/Edit mode, and realigns viewport to next expected frontier line.', 'align_viewport_for_auto_resume', 0)
ON CONFLICT(step_id) DO UPDATE SET
    step_order = excluded.step_order,
    title = excluded.title,
    description = excluded.description,
    handler_hint = excluded.handler_hint,
    is_optional = excluded.is_optional;

-- -----------------------------------------------------------------------------
-- 5. SELF-DESCRIBING DYNAMIC CONFIGURATION DESCRIPTORS (Groups & Nodes)
-- -----------------------------------------------------------------------------
INSERT INTO dag_config_descriptors (
    descriptor_id, scope_type, scope_id, logic_step_key, field_key, label, description,
    data_type, ui_widget, default_value_json, min_value, max_value, step_value,
    unit, options_json, is_required, is_advanced, display_order
) VALUES
-- Group G1 (bundle_map_acquisition) dynamic settings
('grp_g1_decoupled_map', 'group', 'bundle_map_acquisition', 'map_capture', 'decouple_map_capture_from_ocr',
 'Decouple _map.md Capture from OCR', 'Bursts all _map.md PNGs first with 0-gap alignment, then runs batched OCR parsing.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 10),
('grp_g1_zero_gap', 'group', 'bundle_map_acquisition', 'zero_gap_gate', 'require_zero_gaps_before_ocr',
 'Require 0-Gap Gate Before Map OCR', 'Blocks map JSON parsing until gap_count == 0 across 1..EOF.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 20),

-- Group G2 (part_initialization) dynamic settings
('grp_g2_probe_eof', 'group', 'part_initialization', 'hid_eof', 'calibrate_eof_before_capture',
 'Calibrate Physical EOF via Ctrl+End', 'Determines exact target_total_lines before starting G3 fast capture.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 10),
('grp_g2_offline_eof', 'group', 'part_initialization', 'hid_eof', 'offline_overlay_eof_compensation',
 'Offline-Overlay EOF Compensation', 'Accounts for Teams Offline pill occluding the final 1-4 gutter lines.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 20),

-- Group G3 (part_capture_alignment) dynamic settings
('grp_g3_exec_mode', 'group', 'part_capture_alignment', 'capture_strategy', 'execution_mode',
 'Capture Execution Mode', 'Decoupled Burst captures all 0-gap PNG pages at ~1.5s/page then hands off to G4 Batch OCR (~10x faster overall). Legacy Coupled runs OCR inline per screen.',
 'select', 'select', '"decoupled_burst"', NULL, NULL, NULL, '',
 '[{"value":"decoupled_burst","label":"Decoupled Burst Capture -> G4 Batch OCR (Fast, Recommended)"},{"value":"coupled_per_page","label":"Legacy Coupled Per-Page OCR"}]',
 1, 0, 10),
('grp_g3_zero_gap', 'group', 'part_capture_alignment', 'capture_strategy', 'require_zero_gaps_before_ocr',
 'Require 0-Gap Gate Before G4 OCR', 'Enforces gap_count == 0 across 1..EOF (with surgical gap-fill) before triggering G4 OCR & Reproduction.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 20),
('grp_g3_auto_handoff_g4', 'group', 'part_capture_alignment', 'capture_strategy', 'auto_handoff_to_ocr_group',
 'Auto-Handoff to G4 OCR & Reproduce', 'Automatically triggers G4 OCR Scan, File Type Verification, and Markdown Stitching once G3 finishes capturing all pages.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 30),
('grp_g3_capture_all_parts', 'group', 'part_capture_alignment', 'capture_strategy', 'capture_all_parts_before_ocr',
 'Capture All Bundle Parts Before G4 OCR', 'In multi-part bundles, captures all pending parts (G2->G3 0-Gap) across Parts 1..N first while the device is active, then runs G4 OCR Scan & File-Type Stitching across every captured part.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 32),
('grp_g3_skip_completed', 'group', 'part_capture_alignment', 'capture_strategy', 'skip_completed_parts',
 'Complete Each Part Once (Skip Completed)', 'Skips parts that have already passed capture and target verification so no part is redundantly re-captured or re-processed.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 34),
('grp_g3_assure_target', 'group', 'part_capture_alignment', 'capture_strategy', 'assure_target_lines_before_complete',
 'Assure Target Lines Before Completion', 'Requires 0-gap coverage of 1..target_total_lines before marking a part capture-complete or reproduction-complete.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 36),
('grp_g3_ime_upfront', 'group', 'part_capture_alignment', 'capture_strategy', 'suppress_ime_once_upfront',
 'Suppress Soft IME Once Upfront', 'Disables soft keyboard policy once at capture start instead of per page flip (saves ~300ms/page).',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 40),
('grp_g3_auto_heal_cycles', 'group', 'part_capture_alignment', 'recovery', 'max_auto_heal_resume_cycles',
 'Max Auto Heal & Resume Cycles', 'Bounded automatic Heal & Resume escalations before requiring manual intervention (never bypasses PIN lockout or dup guard).',
 'integer', 'number_input', '3', 0, 8, 1, 'cycles', '[]', 0, 1, 50),

-- Group G4 (part_ocr_reproduction) dynamic settings
('grp_g4_workers', 'group', 'part_ocr_reproduction', 'parallel_ocr_pool', 'ocr_concurrency_workers',
 'Parallel OCR Worker Concurrency', 'Number of concurrent worker threads scanning 0-gap PNG frames while preserving strict ascending line merge order.',
 'integer', 'number_input', '4', 1, 12, 1, 'workers', '[]', 0, 0, 10),
('grp_g4_batch_size', 'group', 'part_ocr_reproduction', 'parallel_ocr_pool', 'ocr_batch_size',
 'OCR Frame Batch Size', 'Frames queued per concurrent gather batch before committing progress telemetry.',
 'integer', 'number_input', '16', 1, 64, 1, 'frames', '[]', 0, 1, 20),
('grp_g4_auto_repair', 'group', 'part_ocr_reproduction', 'steering_repair', 'auto_rescan_mismatched_files',
 'Auto-Rescan Mismatched File Blocks', 'Runs steering-guided PNG crop rescan on closed files whose lines/size/chars differ from _map.md.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 30),
('grp_g4_file_type_stitch', 'group', 'part_ocr_reproduction', 'markdown_export', 'file_type_aware_line_stitching',
 'File-Type-Specific OCR Line Stitching', 'Normalizes and stitches each image line specifically according to its detected file type (TS/TSX/JS, JSON/_map.md, CSS/SCSS, Python, SQL, HTML/XML, YAML, .env, Markdown).',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 40),
('grp_g4_attr_reconcile', 'group', 'part_ocr_reproduction', 'steering_repair', 'iterative_source_image_attribute_reconciliation',
 'Iterative Source-Image Attribute Reconciliation', 'When any part or file attribute does not precisely match _map.md or CODESCAN_FILE_START, references the source PNG frame(s) to pinpoint and re-OCR suspect lines until 100% matched.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 50),
('grp_g4_attr_passes', 'group', 'part_ocr_reproduction', 'steering_repair', 'max_attribute_reconciliation_passes',
 'Max Attribute Reconciliation Passes', 'Maximum iterative source-image verification & re-OCR passes per part to achieve 100% attribute accuracy.',
 'integer', 'number_input', '5', 1, 12, 1, 'passes', '[]', 0, 1, 60),
('grp_g4_attr_vision', 'group', 'part_ocr_reproduction', 'steering_repair', 'escalate_mismatches_to_vision_ai',
 'Escalate Stubborn Mismatches to Vision AI', 'Escalates still-mismatched source PNG line strips to MiniCPM-V / Gemini Vision after deterministic multi-scale RapidOCR passes.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 1, 70),
('grp_g4_attr_require', 'group', 'part_ocr_reproduction', 'steering_repair', 'require_exact_attribute_match_before_complete',
 'Require 100% Exact Part & File Attributes', 'Requires exact part and file attribute parity (filesInPart, lines, size, chars, startLine, endLine, markers) alongside 0-gap line coverage before certifying a part complete.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 80),
('grp_g4_attr_budget_s', 'group', 'part_ocr_reproduction', 'steering_repair', 'max_attribute_reconciliation_seconds',
 'Max Reconciliation Wall-Clock Budget per Part', 'Hard wall-clock time cap per part for source-image attribute reconciliation so large multi-part bundles always finish end-to-end markdown reproduction without stalling.',
 'number', 'number_input', '90', 5, 600, 5, 'sec', '[]', 0, 1, 85),
('grp_g4_attr_vision_cap', 'group', 'part_ocr_reproduction', 'steering_repair', 'max_attribute_reconciliation_vision_calls',
 'Max Vision AI Calls per Part', 'Hard upper bound on slow Vision AI (Ollama / Gemini) crop escalations per part during attribute reconciliation.',
 'integer', 'number_input', '12', 0, 100, 1, 'calls', '[]', 0, 1, 90),

-- Group G5 (post_capture_analyzer) dynamic settings
('grp_g5_auto_run', 'group', 'post_capture_analyzer', 'vfs_parse', 'auto_run_on_part_complete',
 'Auto-Run Analyzer on Reproduction Complete', 'Automatically parses VFS files, runs pre-compile OCR fixes, and validates TypeScript AST when G4 finishes.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 10),
('grp_g5_auto_heal', 'group', 'post_capture_analyzer', 'ast_compile', 'auto_heal_syntax_errors',
 'Auto-Heal Compiler Errors from PNG Crops', 'Uses source PNG crops to auto-heal remaining TypeScript/JSON syntax errors.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 20),

-- Group R (troubleshooting) dynamic settings
('grp_r_auto_detour', 'group', 'troubleshooting', 'tracking_audit', 'auto_detour_on_tracking_loss',
 'Auto-Detour on Tracking Loss', 'Automatically invokes Recovery Detour when gutter/content tracking fails or blank white auth appears.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 10),
('grp_r_pin_guard', 'group', 'troubleshooting', 'pin_guard', 'enforce_single_pin_attempt_lockout_guard',
 'Enforce Single-Attempt PIN 2992 Lockout Guard', 'Hard safety circuit breaker allowing at most 1 Teams PIN attempt per incident to prevent lockout.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 1, 0, 20),

-- Node: markdown_file_change (G1.1 Detect Bundle)
('nd_mfc_mode', 'node', 'markdown_file_change', 'folder_discovery', 'mode',
 'Detection Mode', 'Controls whether folder scan auto-detects _map.md + parts or switches directly to the next queued part.',
 'select', 'select', '"auto"', NULL, NULL, NULL, '',
 '[{"value":"auto","label":"Auto Detect"},{"value":"scan_folder","label":"Scan Bundle Folder"},{"value":"switch_next","label":"Switch to Next Part"}]',
 0, 0, 10),
('nd_mfc_fs', 'node', 'markdown_file_change', 'surface_readiness', 'ensure_fullscreen',
 'Ensure Fullscreen Editor', 'Maximizes floating or clipped Teams markdown windows via □ control.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 20),
('nd_mfc_dm', 'node', 'markdown_file_change', 'surface_readiness', 'ensure_dark_mode',
 'Ensure Dark Mode', 'Switches washed-out Light Mode editor surfaces to Dark Mode for reliable OCR contrast.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 30),
('nd_mfc_em', 'node', 'markdown_file_change', 'surface_readiness', 'ensure_edit_mode',
 'Ensure Single-Pane Edit Mode', 'Switches read-only or split-pane previews into single-pane Edit Mode with line numbers.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 40),
('nd_mfc_h1', 'node', 'markdown_file_change', 'handoff', 'auto_handoff_phase1',
 'Auto-Handoff to G2 Initialize', 'Automatically proceeds to G2 Initialize Part once G1 bundle hydration completes.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 1, 50),

-- Node: part_metadata_scan (G1.2 Image Capture - _map.md)
('nd_pms_mp', 'node', 'part_metadata_scan', 'map_capture', 'only_when_multipart',
 'Only Run for Multi-Part Bundles', 'Skips _map.md capture when scanning a standalone single-part markdown with no map file.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 10),
('nd_pms_retries', 'node', 'part_metadata_scan', 'map_capture', 'max_retries_per_map',
 'Max Map Retries', 'Maximum retry attempts per consolidated _map.md capture.',
 'integer', 'number_input', '2', 1, 6, 1, 'tries', '[]', 0, 0, 20),
('nd_pms_maxpg', 'node', 'part_metadata_scan', 'map_capture', 'max_map_pages',
 'Max Map Pages Cap', 'Hard upper bound on map capture pages to guard against runaway scrolling.',
 'integer', 'number_input', '2000', 10, 5000, 10, 'pages', '[]', 0, 1, 30),
('nd_pms_reopen', 'node', 'part_metadata_scan', 'map_ocr_hydrate', 'reopen_target_part',
 'Auto-Open First Pending Part', 'Opens the first incomplete _part#.md file immediately after map hydration.',
 'boolean', 'toggle', 'false', NULL, NULL, NULL, '', '[]', 0, 1, 40),
('nd_pms_reuse_parsed', 'node', 'part_metadata_scan', 'map_capture', 'reuse_parsed_map_json',
 'Skip Capture When _map.json Parsed', 'Once _map.json has been successfully parsed (0 gaps, all parts extracted), hydrates directly from _map.json and skips redundant _map.md image capture and OCR.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 45),
('nd_pms_reuse_disk', 'node', 'part_metadata_scan', 'map_capture', 'reuse_captured_map_frames',
 'Reuse Verified On-Disk Map Frames', 'If a complete 0-gap set of p0_map PNG frames already exists on disk (e.g. after an interrupted OCR pass), runs parallel OCR directly without re-scrolling the phone.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 50),

-- Node: map_position_verify (G1.3 Gutter Alignment - Map)
('nd_mpv_0gap', 'node', 'map_position_verify', 'zero_gap_gate', 'require_zero_gaps_before_ocr',
 'Enforce Hard 0-Gap Pre-OCR Gate', 'Blocks map OCR parsing if any line range gap remains across 1..EOF.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 10),
('nd_mpv_rep', 'node', 'map_position_verify', 'gutter_probe', 'max_reposition_attempts',
 'Max Up-Arrow Reposition Attempts', 'Closed-loop Up-Arrow rollback attempts on overshoot before escalating to full line navigation.',
 'integer', 'number_input', '10', 1, 20, 1, 'attempts', '[]', 0, 0, 20),
('nd_mpv_fill', 'node', 'map_position_verify', 'zero_gap_gate', 'surgical_gap_fill_enabled',
 'Surgical Gap-Fill Sweep', 'Automatically jumps to and captures any remaining line range gaps before OCR starts.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 30),

-- Node: part_directory_structure (G1.4 Map Structure)
('nd_pds_corr', 'node', 'part_directory_structure', 'dir_extract', 'correlate_with_header',
 'Correlate File Counts with Header', 'Cross-checks directoryStructure file counts against declared filesInPart.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 10),
('nd_pds_rng', 'node', 'part_directory_structure', 'dir_extract', 'require_line_ranges',
 'Require [Lstart-Lend] Ranges', 'Validates that directory tree entries include line range bounds for every file.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 20),

-- Node: part_codescan_index (G1.5 Verify File Type - Map)
('nd_pci_stop', 'node', 'part_codescan_index', 'index_validate', 'stop_at_codescan_map_end',
 'Stop Strictly at CODESCAN_MAP_END', 'Engages hard stop gate immediately upon encountering <!-- CODESCAN_MAP_END -->.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 10),
('nd_pci_corr', 'node', 'part_codescan_index', 'index_validate', 'correlate_directory_structure',
 'Cross-Validate Against Directory Tree', 'Verifies every code_scan_index entry matches the nested directoryStructure.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 20),

-- Node: init_end (G2.1 Calibrate EOF)
('nd_ie_settle', 'node', 'init_end', 'hid_eof', 'settle_delay_ms',
 'EOF Settle Delay', 'Dwell time after Ctrl+End before capturing EOF gutter bounds.',
 'integer', 'number_input', '1200', 100, 5000, 50, 'ms', '[]', 0, 0, 10),
('nd_ie_man', 'node', 'init_end', 'hid_eof', 'manual_total_lines',
 'Manual Total Lines Override (0 = Auto)', 'Optional explicit total line count override when skipping live EOF probe.',
 'integer', 'number_input', '0', 0, 500000, 1, 'lines', '[]', 0, 1, 20),

-- Node: reset_home (G2.2 Flip to Home)
('nd_rh_settle', 'node', 'reset_home', 'hid_home', 'settle_delay_ms',
 'Home Settle Delay', 'Dwell time after Ctrl+Home before verifying Line 1 at top gutter.',
 'integer', 'number_input', '1000', 100, 5000, 50, 'ms', '[]', 0, 0, 10),
('nd_rh_exp', 'node', 'reset_home', 'hid_home', 'expected_line',
 'Expected Home Line', 'Expected top gutter line number after Ctrl+Home completes.',
 'integer', 'number_input', '1', 1, 100, 1, 'line', '[]', 0, 1, 20),

-- Node: frame_acquire (G3.1 Image Capture)
('nd_fa_settle', 'node', 'frame_acquire', 'display_capture', 'settle_delay_ms',
 'Pre-Capture Settle Delay', 'Minimal dwell before grabbing lossless external display PNG.',
 'integer', 'number_input', '40', 0, 2000, 10, 'ms', '[]', 0, 0, 10),
('nd_fa_fast', 'node', 'frame_acquire', 'display_capture', 'fast_mode',
 'Decoupled Fast Acquisition Mode', 'Skips slow full-page OCR inside frame capture, deferring OCR to G4.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 20),
('nd_fa_kb', 'node', 'frame_acquire', 'surface_guards', 'guard_keyboard',
 'Per-Frame Keyboard Guard', 'Checks soft keyboard visibility before capture (optional when G3 upfront IME suppression is ON).',
 'boolean', 'toggle', 'false', NULL, NULL, NULL, '', '[]', 0, 0, 30),
('nd_fa_modal', 'node', 'frame_acquire', 'surface_guards', 'dismiss_mini_modals',
 'Dismiss Mini-Modal Pop-Ups', 'Detects floating Teams/Android toasts or dialogs and clicks their X control before saving PNG.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 40),
('nd_fa_mad', 'node', 'frame_acquire', 'duplicate_guard', 'duplicate_mad_threshold',
 'Duplicate Body MAD Threshold', 'Mean Absolute Difference below which visually unchanged editor screenshots are treated as duplicates (paired with pixel-diff & gutter verification so sparse JSON never false-halts).',
 'number', 'number_input', '0.6', 0.1, 15.0, 0.1, 'MAD', '[]', 0, 1, 50),
('nd_fa_save', 'node', 'frame_acquire', 'display_capture', 'save_frame',
 'Persist Lossless PNG Frame', 'Writes captured screenshot to storage/frames and records metadata in SQLite.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 1, 60),

-- Node: part_gutter_align (G3.2 Gutter Alignment)
('nd_pga_fast', 'node', 'part_gutter_align', 'fast_gutter_probe', 'use_fast_gutter_probe',
 'Use Sub-150ms Gutter-Strip Probe', 'Runs lightweight gutter-crop probe + 2ms caret detector instead of full-page OCR during scrolling.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 10),
('nd_pga_caret', 'node', 'part_gutter_align', 'fast_gutter_probe', 'use_caret_row_detector',
 'Blinking Caret Row Detector', 'Computes exact caret traversal arrows from live caret row so stride never overshoots.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 20),
('nd_pga_rollback', 'node', 'part_gutter_align', 'overshoot_rollback', 'immediate_overshoot_rollback',
 'Immediate Up-Arrow Overshoot Rollback', 'Halts forward stepping whenever cur_top > prev_safe_bottom + 1 and repositions upward immediately.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 30),
('nd_pga_maxrep', 'node', 'part_gutter_align', 'overshoot_rollback', 'max_reposition_attempts',
 'Max Rollback Attempts', 'Maximum closed-loop Up-Arrow reposition attempts before escalating to navigate_to_target_top_line.',
 'integer', 'number_input', '8', 1, 20, 1, 'attempts', '[]', 0, 0, 40),
('nd_pga_overlap', 'node', 'part_gutter_align', 'overshoot_rollback', 'target_overlap_lines',
 'Target Overlap Lines', 'Aligns previous safe_bottom_line + 1 above the offline icon to top of next page (0=exact prev_safe_bottom + 1, 1=1-line safety overlap).',
 'integer', 'number_input', '0', 0, 5, 1, 'lines', '[]', 0, 1, 50),
('nd_pga_frontier', 'node', 'part_gutter_align', 'frontier_guard', 'enforce_monotonic_frontier',
 'Enforce Monotonic Frontier Guard', 'Prevents stray low gutter numbers (<=15) from overwriting earlier pages when frontier >= 25.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 1, 60),

-- Node: part_wrap_align (G3.3 Word-Wrap Alignment)
('nd_pwa_en', 'node', 'part_wrap_align', 'wrap_detection', 'enable_word_wrap_tracking',
 'Enable Non-Gutter Word-Wrap Tracking', 'Activates character-tracking mode for long minified/wrapped lines whose continuation screens have 0 gutter numbers.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 10),
('nd_pwa_stride', 'node', 'part_wrap_align', 'anchor_tracking', 'wrap_visual_row_stride',
 'Wrapped Visual-Row Stride', 'Visual rows scrolled per page flip in character-tracking mode (keeps 1-2 row anchor overlap).',
 'integer', 'number_input', '20', 8, 30, 1, 'rows', '[]', 0, 0, 20),
('nd_pwa_lum', 'node', 'part_wrap_align', 'wrap_detection', 'max_dark_mode_luminance',
 'Bright-Frame Rejection Luminance', 'Rejects 0-gutter screens brighter than this mean luminance as Light-Mode/Auth non-editor frames rather than wrapped code.',
 'number', 'number_input', '110.0', 55.0, 220.0, 5.0, 'lum', '[]', 0, 1, 30),
('nd_pwa_minrows', 'node', 'part_wrap_align', 'wrap_detection', 'min_wrapped_content_rows',
 'Minimum Wrapped Content Rows', 'Minimum detected text rows required to classify a 0-gutter dark frame as valid wrapped continuation content.',
 'integer', 'number_input', '3', 1, 15, 1, 'rows', '[]', 0, 1, 40),
('nd_pwa_prog', 'node', 'part_wrap_align', 'progress_verify', 'require_visual_forward_progress',
 'Require Visual Pixel Forward Progress', 'Verifies editor_viewport_changed on every wrapped flip to prevent stalled infinite loops.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 50),

-- Node: part_gap_backtrack (G3.4 Gap Backtrack / Zero-Skip Guard)
('nd_pgb_maxup', 'node', 'part_gap_backtrack', 'gutter_backtrack', 'max_up_arrow_attempts',
 'Max Up-Arrow Backtrack Attempts', 'Maximum closed-loop Up-Arrow / trim attempts to close a skipped gutter line before escalating to target-line navigation.',
 'integer', 'number_input', '10', 1, 25, 1, 'attempts', '[]', 0, 0, 10),
('nd_pgb_pageup', 'node', 'part_gap_backtrack', 'gutter_backtrack', 'use_page_up_for_large_gaps',
 'Use PageUp for Multi-Screen Skips', 'Uses PageUp bursts to quickly rewind large (>2 viewports) skips before fine Up/Down arrow trimming.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 20),
('nd_pgb_wrapatt', 'node', 'part_gap_backtrack', 'wrap_anchor_backtrack', 'max_wrap_backtrack_attempts',
 'Max Wrap Anchor Backtrack Attempts', 'Maximum Up-Arrow rollback attempts to restore a skipped bottom_text + 1 word-wrap reference point.',
 'integer', 'number_input', '5', 1, 15, 1, 'attempts', '[]', 0, 0, 30),
('nd_pgb_wrapreplay', 'node', 'part_gap_backtrack', 'wrap_anchor_backtrack', 'escalate_wrap_replay',
 'Escalate to PD+Line Wrap Replay', 'If Up-Arrow rollback cannot restore a wrapped text anchor, replays L<parent>+PD<N> anchor-lock positioning.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 1, 40),
('nd_pgb_halt', 'node', 'part_gap_backtrack', 'zero_skip_refusal', 'halt_on_unclosed_skip',
 'Halt Capture on Unclosed Skip', 'Never saves a gapped frame or proceeds forward if a skipped line or word-wrap reference point cannot be recovered.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 50),

-- Node: arrow_down (G3.5 Flip Page)
('nd_ad_meth', 'node', 'arrow_down', 'stride_dispatch', 'dispatch_method',
 'Page Flip Input Method', 'HID/ADB input mechanism for advancing viewport rows.',
 'select', 'select', '"arrow_down"', NULL, NULL, NULL, '',
 '[{"value":"arrow_down","label":"Accelerated Down-Arrow Burst (Recommended)"},{"value":"page_up_down","label":"PageDown + Arrow Trim"}]',
 0, 0, 10),
('nd_ad_pad', 'node', 'arrow_down', 'stride_dispatch', 'scroll_padding_lines',
 'Scroll Padding Lines', 'Margin lines required before editor scroll begins advancing.',
 'integer', 'number_input', '4', 0, 12, 1, 'lines', '[]', 0, 0, 20),
('nd_ad_settle', 'node', 'arrow_down', 'passive_settle', 'passive_settle_delay_ms',
 'Initial Passive Settle Delay', 'Wait before first passive viewport-change poll (eliminates double-dispatched +37 jumps).',
 'integer', 'number_input', '280', 50, 2000, 20, 'ms', '[]', 0, 0, 30),
('nd_ad_polls', 'node', 'arrow_down', 'passive_settle', 'max_passive_settle_polls',
 'Max Passive Settle Polls', 'Passive screenshot polls before dispatching any stall recovery or focus tap.',
 'integer', 'number_input', '3', 1, 8, 1, 'polls', '[]', 0, 0, 40),
('nd_ad_maxatt', 'node', 'arrow_down', 'passive_settle', 'max_adjust_attempts',
 'Max Adjustment Attempts', 'Maximum closed-loop fine-trim attempts if page alignment misses target line.',
 'integer', 'number_input', '10', 1, 25, 1, 'attempts', '[]', 0, 1, 50),
('nd_ad_pgkeys', 'node', 'arrow_down', 'stride_dispatch', 'use_page_keys',
 'Allow PageDown/PageUp Escalation', 'Enables PageDown fallback when normal gutter scrolling stalls.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 1, 60),

-- Node: verification_trigger (G3.5 Verify Gate)
('nd_vt_0gap', 'node', 'verification_trigger', 'zero_gap_audit', 'require_zero_gaps_before_ocr',
 'Enforce Pre-OCR 0-Gap Gate', 'Requires gap_count == 0 across 1..EOF before handing captured PNGs to G4 OCR.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 10),
('nd_vt_fill', 'node', 'verification_trigger', 'zero_gap_audit', 'surgical_gap_fill_enabled',
 'Enable Surgical Gap-Fill Sweep', 'Jumps directly to any missing line range and captures gap-fill frames before G4 OCR starts.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 20),
('nd_vt_prev', 'node', 'verification_trigger', 'qualifier_check', 'prevent_trigger_on_issue',
 'Block on Blocking Qualifier Issue', 'Prevents transition if a blocking environmental qualifier (e.g. PIN prompt or modal) is active.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 30),
('nd_vt_heal', 'node', 'verification_trigger', 'qualifier_check', 'auto_heal_qualifiers',
 'Auto-Heal Environmental Qualifiers', 'Automatically resolves soft keyboard, window framing, and view-mode issues when detected.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 40),

-- Node: batch_frames_ocr (G4.1 OCR Scan)
('nd_bfo_workers', 'node', 'batch_frames_ocr', 'parallel_ocr_pool', 'max_concurrency',
 'Parallel OCR Workers', 'Concurrent RapidOCR worker threads during G4 batch scan.',
 'integer', 'number_input', '4', 1, 12, 1, 'threads', '[]', 0, 0, 10),
('nd_bfo_batch', 'node', 'batch_frames_ocr', 'parallel_ocr_pool', 'batch_size',
 'Batch Slice Size', 'Number of frames scanned per gather batch.',
 'integer', 'number_input', '16', 1, 64, 1, 'frames', '[]', 0, 0, 20),
('nd_bfo_clear', 'node', 'batch_frames_ocr', 'parallel_ocr_pool', 'clear_existing',
 'Clear Existing Buffer Before Scan', 'Clears previous in-memory document_lines before rescanning all captured frames.',
 'boolean', 'toggle', 'false', NULL, NULL, NULL, '', '[]', 0, 0, 30),
('nd_bfo_save', 'node', 'batch_frames_ocr', 'wrap_chunk_merge', 'auto_save_markdown',
 'Auto-Save Reconstructed Markdown', 'Persists stitched markdown after all frames finish OCR.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 40),

-- Node: local_ai_ocr (G4.2 AI OCR)
('nd_lao_model', 'node', 'local_ai_ocr', 'vision_ocr', 'model',
 'Vision OCR Model', 'Target multimodal AI model when AI vision transcription or refinement is invoked.',
 'select', 'select', '"MiniCPM-V (Ollama)"', NULL, NULL, NULL, '',
 '[{"value":"MiniCPM-V (Ollama)","label":"MiniCPM-V (Ollama Local Vision)"},{"value":"RapidOCR","label":"RapidOCR (Fast OpenVINO)"},{"value":"Gemini","label":"Gemini Cloud Vision"}]',
 0, 0, 10),
('nd_lao_bg', 'node', 'local_ai_ocr', 'vision_ocr', 'background_worker',
 'Run in Background Worker', 'Dispatches AI vision OCR asynchronously without blocking callers.',
 'boolean', 'toggle', 'false', NULL, NULL, NULL, '', '[]', 0, 1, 20),
('nd_lao_save', 'node', 'local_ai_ocr', 'vision_ocr', 'save_to_document',
 'Write Lines to Master Document', 'Persists transcribed lines directly into state.document_lines.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 1, 30),

-- Node: frame_ocr (G4.3 Verify Position)
('nd_fo_eng', 'node', 'frame_ocr', 'row_position_lock', 'engine',
 'Position Verification Engine', 'OCR engine used for 1:1 physical row-to-gutter position verification.',
 'select', 'select', '"RapidOCR"', NULL, NULL, NULL, '',
 '[{"value":"RapidOCR","label":"RapidOCR (Local ONNX/OpenVINO)"},{"value":"OpenCV","label":"OpenCV Gutter Heuristic"}]',
 0, 0, 10),
('nd_fo_fast', 'node', 'frame_ocr', 'row_position_lock', 'fast_loop',
 'Fast Non-Healing Mode', 'Skips heavy multi-pass gutter pitch recovery when bounds are already clean.',
 'boolean', 'toggle', 'false', NULL, NULL, NULL, '', '[]', 0, 0, 20),
('nd_fo_conf', 'node', 'frame_ocr', 'row_position_lock', 'min_confidence',
 'Minimum Row Confidence', 'Threshold below which line rows are flagged for crop rescan.',
 'number', 'number_input', '0.8', 0.1, 1.0, 0.05, 'score', '[]', 0, 1, 30),

-- Node: file_marker_detect (G4.4 Verify File Type)
('nd_fmd_sec', 'node', 'file_marker_detect', 'marker_parse', 'track_file_contents_section',
 'Track ## File Contents Section', 'Monitors file headings and CODESCAN_FILE_START/END tags across part lines.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 10),
('nd_fmd_cross', 'node', 'file_marker_detect', 'marker_parse', 'allow_cross_frame_heading_link',
 'Allow Cross-Frame Heading Linking', 'Links a ### N. `path` heading at bottom of Frame K with CODESCAN_FILE_START at top of Frame K+1.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 20),
('nd_fmd_recheck', 'node', 'file_marker_detect', 'attribute_verify', 'flag_incomplete_for_ai_recheck',
 'Flag Incomplete Attributes for AI Recheck', 'Marks files with missing/degraded type, size, lines, or chars attributes for targeted crop re-OCR.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 30),
('nd_fmd_max', 'node', 'file_marker_detect', 'attribute_verify', 'max_catalog_items',
 'Max Cataloged Markers Per Part', 'Maximum tracked file markers held in active node telemetry.',
 'integer', 'number_input', '500', 50, 5000, 50, 'files', '[]', 0, 1, 40),

-- Node: document_assemble (G4.5 Stitch / Reproduce)
('nd_da_save', 'node', 'document_assemble', 'markdown_export', 'auto_save_markdown',
 'Auto-Save Reproduced Markdown', 'Writes continuous stitched markdown document to storage/exports.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 10),
('nd_da_out', 'node', 'document_assemble', 'markdown_export', 'output_filename',
 'Output Filename', 'Default output filename for assembled markdown.',
 'string', 'text_input', '"reconstructed.md"', NULL, NULL, NULL, '', '[]', 0, 0, 20),
('nd_da_rescan', 'node', 'document_assemble', 'steering_repair', 'max_steering_rescan_files',
 'Max Steering-Rescan Files Per Pass', 'Maximum mismatched file blocks auto-repaired from correlated PNG frames per pass.',
 'integer', 'number_input', '2', 0, 25, 1, 'files', '[]', 0, 1, 30),

-- Node: markdown_tag_parser (G5.1 Parse VFS)
('nd_mtp_mp', 'node', 'markdown_tag_parser', 'vfs_parse', 'stitch_multipart_bundles',
 'Stitch Multi-Part Bundles', 'Combines all captured parts of a bundle into one unified VFS workspace.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 10),
('nd_mtp_heal', 'node', 'markdown_tag_parser', 'vfs_parse', 'self_heal_corrupted_tags',
 'Self-Heal Corrupted CODESCAN Tags', 'Repairs OCR-degraded CODESCAN_FILE_START/END tags using correlated PNG frames.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 20),
('nd_mtp_val', 'node', 'markdown_tag_parser', 'vfs_parse', 'validate_line_counts',
 'Validate Extracted Line Counts', 'Compares extracted VFS file line counts against expected CODESCAN attributes.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 30),

-- Node: ast_compiler_validator (G5.2 Verify AST)
('nd_acv_heal', 'node', 'ast_compiler_validator', 'ast_compile', 'auto_heal_syntax_errors',
 'Auto-Heal Syntax Errors from PNG Crops', 'Uses source PNG crops to heal TypeScript/JS syntax errors flagged by memfs compiler.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 10),
('nd_acv_max', 'node', 'ast_compiler_validator', 'ast_compile', 'max_heal_attempts_per_file',
 'Max Auto-Heal Attempts / File', 'Upper limit on iterative compiler-guided crop repairs per VFS file.',
 'integer', 'number_input', '10', 1, 30, 1, 'tries', '[]', 0, 0, 20),
('nd_acv_css', 'node', 'ast_compiler_validator', 'ast_compile', 'validate_css_and_json',
 'Validate CSS & JSON Syntax', 'Runs structural JSON/CSS validation alongside TypeScript AST compilation.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 30),

-- Node: sandbox_ide (G5.3 Sandbox IDE)
('nd_si_nm', 'node', 'sandbox_ide', 'materialize_ide', 'auto_link_node_modules',
 'Auto-Link Shared node_modules', 'Symlinks shared_node_modules into materialized sandbox directory for instant IntelliSense.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 10),
('nd_si_cfg', 'node', 'sandbox_ide', 'materialize_ide', 'generate_missing_configs',
 'Generate Missing Config Files', 'Creates fallback package.json/tsconfig.json if absent from captured project.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 20),
('nd_si_srv', 'node', 'sandbox_ide', 'materialize_ide', 'start_preview_server',
 'Enable Live Preview Server', 'Allows launching sandbox preview directly from Analyzer IDE.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 1, 30),

-- Node: troubleshoot_recovery (R. Auth & Recovery)
('nd_tr_auto', 'node', 'troubleshoot_recovery', 'tracking_audit', 'auto_trigger_on_tracking_loss',
 'Auto-Trigger on Tracking Loss', 'Routes directly to Recovery Detour on 0-gutter non-editor frames or blank white auth screens.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 10),
('nd_tr_phone', 'node', 'troubleshoot_recovery', 'tracking_audit', 'check_phone_corporate_portal',
 'Audit Phone Display #0 Corporate Portal', 'Wakes Display #0 (PIN 1213 only) and checks for Teams/Intune authentication prompts.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 20),
('nd_tr_pin', 'node', 'troubleshoot_recovery', 'pin_guard', 'auto_submit_teams_pin',
 'Allow Guarded Teams PIN (2992)', 'Submits Teams passcode 2992 at most once per verified Corporate Portal prompt.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 30),
('nd_tr_maxpin', 'node', 'troubleshoot_recovery', 'pin_guard', 'max_pin_attempts_per_incident',
 'Max PIN Attempts Per Incident', 'Hard lockout protection ceiling (strictly 1 attempt to prevent corporate account lockout).',
 'integer', 'number_input', '1', 1, 1, 1, 'attempt', '[]', 1, 1, 40),
('nd_tr_halt', 'node', 'troubleshoot_recovery', 'pin_guard', 'halt_on_pin_failure_lockout_guard',
 'Trip Lockout Breaker on PIN Failure', 'Halts automated loop immediately with zero retries if Teams PIN 2992 fails verification.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 50),
('nd_tr_maxw', 'node', 'troubleshoot_recovery', 'surface_realign', 'maximize_and_reposition_window',
 'Maximize & Reposition Clipped Window', 'Clicks verified □ Maximize control if line-number gutter is clipped by floating window.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 60),
('nd_tr_surf', 'node', 'troubleshoot_recovery', 'surface_realign', 'restore_editor_surface',
 'Restore Dark & Single-Pane Edit Mode', 'Restores editor theme and mode after verifying screen is not an auth prompt.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 70),
('nd_tr_align', 'node', 'troubleshoot_recovery', 'surface_realign', 'align_to_frontier_line',
 'Realign Viewport to Frontier Line', 'Navigates back to next expected capture line before resuming capture.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 80)
ON CONFLICT(descriptor_id) DO UPDATE SET
    logic_step_key = excluded.logic_step_key,
    label = excluded.label,
    description = excluded.description,
    data_type = excluded.data_type,
    ui_widget = excluded.ui_widget,
    default_value_json = excluded.default_value_json,
    min_value = excluded.min_value,
    max_value = excluded.max_value,
    step_value = excluded.step_value,
    unit = excluded.unit,
    options_json = excluded.options_json,
    is_required = excluded.is_required,
    is_advanced = excluded.is_advanced,
    display_order = excluded.display_order;
