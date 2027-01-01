-- =============================================================================
-- 005_autonomous_halt_recovery_dag.sql
-- Autonomous Halt Remediation DAG Flow (Group R: R.1 -> R.2 -> R.3 -> G3.1)
--
-- Remedies unexpected G3 / G3.1 Image Capture halts (e.g. unhandled worker
-- exceptions, spurious loop drops, Teams folder/map/wrong-file drift, ADB /
-- display loss, auth/blank-white screens, viewport/gutter stalls, and pre-EOF
-- gate blocks) automatically through a 3-stage bounded closed-loop detour:
--   R.1 halt_diagnostics      — Exact Root-Cause Classifier & Circuit Breaker
--   R.2 troubleshoot_recovery — ADB/Display, Guarded PIN 2992, Target-File & Surface Recovery
--   R.3 auto_resume_handoff   — Frontier / Gap Realign, Halt Clear & Seamless G3 Resume
-- =============================================================================

PRAGMA foreign_keys = ON;

-- 1. Upgrade Group R metadata to reflect the 3-node autonomous remediation flow
UPDATE dag_groups
SET
    name = 'Auto Halt Recovery',
    short_label = 'R · Auto Recovery',
    description = 'Closed-loop autonomous remediation detour (R.1 Classify -> R.2 Auth/Display/Target-File Heal -> R.3 Frontier Realign & G3 Resume) with strict 1-attempt Teams PIN 2992 lockout guard and per-frontier circuit breaker.',
    execution_strategy = 'autonomous_halt_recovery',
    legacy_aliases_json = '["troubleshoot","troubleshoot_recovery","recovery","halt_recovery","auto_recovery","dag_t","group_t","phase_t_troubleshoot"]',
    updated_at = datetime('now')
WHERE group_id = 'troubleshooting';

-- 2. Register R.1 (halt_diagnostics), update R.2 (troubleshoot_recovery), register R.3 (auto_resume_handoff)
INSERT OR REPLACE INTO dag_nodes (
    node_id, group_id, step_order, step_badge, standard_name, compact_label,
    title, subhead, description, logic_role, accent_color, pos_x, pos_y, legacy_aliases_json
) VALUES
(
    'halt_diagnostics', 'troubleshooting', 1, 'R.1',
    'Halt Classifier', 'Halt Classify',
    'R.1 Halt Diagnostics & Circuit Breaker',
    'Classify root cause · Enforce breaker',
    'Captures exact failure cause (exception, stop_reason, ADB/display health, Teams file state, frontier), enforces non-recoverable safety gates (user stop, deleted project, PIN 2992 lockout, per-frontier circuit breaker), and selects the deterministic remediation playbook.',
    'gate', '#f59e0b', 1246, 556,
    '["r1","node_r1","halt_classifier","halt_diagnose","unexpected_halt_guard"]'
),
(
    'troubleshoot_recovery', 'troubleshooting', 2, 'R.2',
    'Auth & Surface Heal', 'Auth · File · UI',
    'R.2 Auth, Display & Target-File Recovery',
    'ADB · PIN 2992 (1x) · Target .md · □',
    'Executes playbook remediation: ADB/external display reconnect, Phone Display #0 unlock (1213), single-attempt guarded Teams PIN 2992 lockout breaker, target part .md file reopening (leaving folder view or _map.md), ANR/modal/IME dismissal, □ maximize, and Dark/Edit mode enforcement.',
    'recovery', '#f59e0b', 1384, 556,
    '["r2","node_r2","node_t","troubleshoot","troubleshooting","auth_recovery"]'
),
(
    'auto_resume_handoff', 'troubleshooting', 3, 'R.3',
    'Realign & Resume', 'Resume G3',
    'R.3 Frontier Realign & Autonomous Resume',
    'Verify track · Gap/Frontier · Re-enter G3',
    'Verifies target part tracking is live, prunes regressed frames, aligns directly to the first missing gap line or active frontier/wrap anchor, clears HALTED state, notifies Pixel 10 & Web UI of auto-resolution, and hands off seamlessly back into G3.1 Image Capture.',
    'handoff', '#34d399', 1528, 556,
    '["r3","node_r3","resume_handoff","auto_resume","recovery_handoff"]'
);

-- 3. Directed edges: G3 / unexpected halts -> R.1 -> R.2 -> R.3 -> G3.1 (frame_acquire)
INSERT OR REPLACE INTO dag_edges (
    edge_id, from_node_id, to_node_id, condition, label, enabled, is_loopback, has_semaphore, display_order
) VALUES
('frame_acquire->halt_diagnostics', 'frame_acquire', 'halt_diagnostics', 'ON_UNEXPECTED_HALT', 'G3.1 Halt / Tracking Lost -> R.1 Halt Classifier', 1, 0, 1, 295),
('part_gutter_align->halt_diagnostics', 'part_gutter_align', 'halt_diagnostics', 'ON_UNEXPECTED_HALT', 'G3.2 Gutter Halt -> R.1 Halt Classifier', 1, 0, 0, 296),
('part_wrap_align->halt_diagnostics', 'part_wrap_align', 'halt_diagnostics', 'ON_UNEXPECTED_HALT', 'G3.3 Wrap Stall -> R.1 Halt Classifier', 1, 0, 0, 297),
('part_gap_backtrack->halt_diagnostics', 'part_gap_backtrack', 'halt_diagnostics', 'ON_BACKTRACK_FAILED', 'G3.4 Unclosed Gap -> R.1 Halt Classifier', 1, 0, 0, 298),
('arrow_down->halt_diagnostics', 'arrow_down', 'halt_diagnostics', 'ON_UNEXPECTED_HALT', 'G3.5 Flip Blocked -> R.1 Halt Classifier', 1, 0, 0, 299),
('verification_trigger->halt_diagnostics', 'verification_trigger', 'halt_diagnostics', 'ON_GATE_BLOCKED', 'G3.6 Gate Blocked -> R.1 Halt Classifier', 1, 0, 0, 301),
('halt_diagnostics->troubleshoot_recovery', 'halt_diagnostics', 'troubleshoot_recovery', 'ON_RECOVERABLE_HALT', 'Playbook Selected -> R.2 Auth/Display/File Recovery', 1, 0, 1, 326),
('troubleshoot_recovery->auto_resume_handoff', 'troubleshoot_recovery', 'auto_resume_handoff', 'ON_SURFACE_RECOVERED', 'Surface & File Restored -> R.3 Realign & Resume', 1, 0, 0, 328),
('auto_resume_handoff->frame_acquire', 'auto_resume_handoff', 'frame_acquire', 'ON_RECOVERED', 'Auto-Resolved -> Resume G3.1 Image Capture', 1, 1, 0, 329);

-- 4. Logic steps for R.1, R.2, R.3
INSERT OR REPLACE INTO dag_logic_steps (step_id, node_id, step_order, step_key, title, description, handler_hint, is_optional) VALUES
('hd_1', 'halt_diagnostics', 1, 'capture_context', 'Capture Exact Halt Cause & Telemetry', 'Extracts exception class, stop_reason, failed node, frontier line, target EOF, ADB status, and Teams view context.', 'classify_pipeline_halt', 0),
('hd_2', 'halt_diagnostics', 2, 'safety_breaker', 'Safety Gates & Per-Frontier Circuit Breaker', 'Blocks auto-remediation on user stop, deleted project, Teams PIN 2992 lockout, or exhausted retries at the same frontier.', 'evaluate_recovery_circuit_breaker', 0),
('hd_3', 'halt_diagnostics', 3, 'select_playbook', 'Select Deterministic Remediation Playbook', 'Maps root cause to spurious_loop_drop, adb_display_lost, wrong_file_or_folder_view, auth_or_blank_desktop, viewport_or_gutter_stall, gap_or_target_gate_blocked, or transient_worker_exception.', 'select_remediation_playbook', 0),

('tr_1', 'troubleshoot_recovery', 1, 'tracking_audit', 'ADB/Display, Tracking & Phone Display #0 Audit', 'Reconnects ADB/external display if needed, wakes Phone Display #0 (1213), and audits Corporate Portal/Teams auth state.', 'evaluate_tracking_health', 0),
('tr_2', 'troubleshoot_recovery', 2, 'pin_guard', 'Single-Attempt Teams PIN (2992) Breaker', 'Submits Teams PIN 2992 at most once per incident and trips lockout guard immediately on failure.', 'auto_handle_pin_authentication', 0),
('tr_3', 'troubleshoot_recovery', 3, 'surface_realign', 'Re-Open Target Part .md & Restore Editor Surface', 'Leaves folder/_map.md view to open target part .md, dismisses ANR/modals/IME, maximizes via □, and enforces Dark & Edit mode.', 'ensure_target_part_file_open_for_capture', 0),

('ar_1', 'auto_resume_handoff', 1, 'verify_tracking', 'Verify Target File & Tracking Active', 'Confirms line-number or wrapped content tracking is live on the exact target part file.', 'evaluate_tracking_health', 0),
('ar_2', 'auto_resume_handoff', 2, 'align_frontier', 'Align Viewport to Missing Gap or Frontier', 'Navigates directly to the first missing gap line, wrap anchor (L+PD), or active frontier line.', 'align_viewport_for_auto_resume', 0),
('ar_3', 'auto_resume_handoff', 3, 'resume_g3', 'Clear Halt State & Re-Enter G3.1 Capture', 'Clears HALTED/manual_attention flags, emits LOOP_AUTO_RECOVERED banner to Web UI & Pixel 10, and resumes G3 capture.', 'run_decoupled_continuous_part_worker', 0);

-- 5. Dynamic SQL Configuration Descriptors for Group R & Nodes R.1 / R.2 / R.3
INSERT OR REPLACE INTO dag_config_descriptors (
    descriptor_id, scope_type, scope_id, logic_step_key, field_key, label, description,
    data_type, ui_widget, default_value_json, min_value, max_value, step_value, unit, options_json, is_required, is_advanced, display_order
) VALUES
-- Group R (troubleshooting) autonomous remediation controls
('grp_r_auto_remediate_halts', 'group', 'troubleshooting', 'safety_breaker', 'auto_remediate_unexpected_halts',
 'Auto-Remediate Unexpected Halts (R.1->R.3)',
 'Automatically routes recoverable G2/G3 unexpected halts through R.1 Halt Classifier -> R.2 Auth/File/Surface Heal -> R.3 Auto-Resume before emitting a severe HALT.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 15),
('grp_r_max_remediations_frontier', 'group', 'troubleshooting', 'safety_breaker', 'max_auto_remediations_per_frontier',
 'Max Auto-Remediations per Frontier',
 'Circuit breaker limit for consecutive zero-progress remediation cycles at the exact same frontier line (resets automatically whenever frontier advances).',
 'integer', 'number_input', '3', 0, 10, 1, 'cycles', '[]', 0, 0, 20),
('grp_r_watchdog_auto_remediate', 'group', 'troubleshooting', 'resume_g3', 'watchdog_auto_remediate_halted_sessions',
 'Watchdog Auto-Remediate Halted Sessions',
 'Allows the background monitor watchdog to automatically trigger R.1->R.2->R.3 recovery once a session enters a recoverable HALTED state instead of repeating alerts.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 25),
('grp_r_remediation_cooldown_s', 'group', 'troubleshooting', 'safety_breaker', 'remediation_cooldown_seconds',
 'Watchdog Remediation Cooldown',
 'Minimum seconds between automatic watchdog remediation dispatches on the same halted session.',
 'integer', 'number_input', '45', 10, 600, 5, 's', '[]', 0, 1, 30),

-- Node R.1 (halt_diagnostics)
('nd_hd_max_frontier', 'node', 'halt_diagnostics', 'safety_breaker', 'max_auto_remediations_per_frontier',
 'Circuit Breaker Max Retries / Frontier',
 'Maximum consecutive auto-remediation cycles allowed while frontier_line has not advanced.',
 'integer', 'number_input', '3', 0, 10, 1, 'cycles', '[]', 0, 0, 10),
('nd_hd_max_total', 'node', 'halt_diagnostics', 'safety_breaker', 'max_total_remediations_per_part',
 'Max Total Remediations per Part',
 'Upper bound on total R.1->R.3 recovery cycles across a single part run even when making forward progress.',
 'integer', 'number_input', '12', 1, 30, 1, 'cycles', '[]', 0, 1, 20),
('nd_hd_cooldown', 'node', 'halt_diagnostics', 'safety_breaker', 'remediation_cooldown_seconds',
 'Incident Cooldown Window',
 'Minimum delay between back-to-back automated watchdog remediation runs for the same session.',
 'integer', 'number_input', '45', 5, 600, 5, 's', '[]', 0, 1, 30),

-- Node R.2 (troubleshoot_recovery) additional playbook controls
('nd_tr_reopen_target', 'node', 'troubleshoot_recovery', 'surface_realign', 'auto_reopen_target_part_file',
 'Auto Re-Open Target Part .md File',
 'Automatically leaves Teams folder view, _map.md, or a wrong part file and re-opens the active target part .md file during recovery.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 62),
('nd_tr_reconnect_adb', 'node', 'troubleshoot_recovery', 'tracking_audit', 'auto_reconnect_adb_display',
 'Auto Reconnect ADB & External Display',
 'Attempts bounded wireless ADB reconnect and external desktop display re-detection when capture fails due to empty screenshot or ADB drop.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 22),

-- Node R.3 (auto_resume_handoff)
('nd_ar_align_gap', 'node', 'auto_resume_handoff', 'align_frontier', 'prefer_first_gap_line_on_eof',
 'Align to First Missing Gap Line at EOF',
 'When EOF is already captured and only internal gap(s) remain, aligns directly to the first missing gap line instead of EOF.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 10),
('nd_ar_prune_regressed', 'node', 'auto_resume_handoff', 'align_frontier', 'prune_regressed_frames_before_resume',
 'Prune Regressed Frames Before Resume',
 'Cleans regressed/out-of-order frames before syncing frontier line and resuming G3.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 20),
('nd_ar_spawn_worker', 'node', 'auto_resume_handoff', 'resume_g3', 'auto_spawn_g3_worker_when_idle',
 'Auto-Launch G3 Worker When Idle',
 'When invoked from the watchdog or standalone Group R run while the capture worker is stopped, automatically relaunches G3 capture from the realigned frontier.',
 'boolean', 'toggle', 'true', NULL, NULL, NULL, '', '[]', 0, 0, 30);
