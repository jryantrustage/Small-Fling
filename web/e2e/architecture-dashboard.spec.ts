import { test, expect } from '@playwright/test';

const MOCK_ARCH_SNAPSHOT = {
  status: 'success',
  generated_at_iso: '2026-12-31T09:30:00',
  elephant_summary: {
    severity: 'warning',
    title: 'PostgreSQL OFFLINE → Auto-Fallback Active on SQLite (3,648.2 MB across Core + 50 Session DBs)',
    detail: 'PostgreSQL (127.0.0.1:5432/rehydrate_control) is unreachable; live state is persisted in SQLite WAL.',
  },
  backend: {
    status: 'online',
    backend_url: 'http://127.0.0.1:8000',
    ws_clients_total: 2,
    ws_clients_web_full: 1,
    ws_clients_mobile_lite: 1,
    ws_lite_supported: true,
    sessions: {
      total: 5,
      running: 1,
      stalled: 1,
      halted: 0,
      active_session_name: 'Stage 2',
      active_project_name: 'CommonUI_develop',
      active_stage: 'Map OCR',
      line_label: 'Map Ln 10,476 / 21,781',
    },
  },
  persistence: {
    active_driver: 'sqlite',
    configured_backend: 'auto',
    postgres: {
      configured_backend: 'auto',
      active_driver: 'sqlite',
      reachable: false,
      fallback_active: true,
      host: '127.0.0.1',
      port: 5432,
      control_db: 'rehydrate_control',
      session_db_prefix: 'rehydrate_sess_',
      databases: [],
      database_count: 0,
      total_size_mb: 0,
      total_tables: 0,
      total_rows: 0,
      error: 'Connection refused on 127.0.0.1:5432',
    },
    sqlite: {
      core_db: { exists: true, name: 'rehydrate.db', path: 'server/storage/data/rehydrate.db', size_mb: 106.22, table_count: 21, total_rows: 234500, tables: [] },
      core_metrics: {
        projects: 26,
        frames: 11715,
        document_lines: 219803,
        vfs_files: 913,
        platform_master_files: 456,
        platform_projects: 24,
        platform_scan_file_audits: 1385,
        sessions: 50,
        dag_nodes: 22,
        dag_edges: 41,
        device_profiles: 2,
      },
      control_db: { name: 'rehydrate_control.db', size_mb: 0.04, session_registry_count: 50, recent_sessions: [] },
      session_dbs: {
        total_db_files: 50,
        populated_db_files: 50,
        total_size_mb: 3541.9,
        total_size_gb: 3.46,
        sampled_frame_blobs: 13560,
        sampled_map_files: 1685,
        sampled_verifications: 2365,
        top_dbs: [
          { name: 'rehydrate_sess_default.db', size_mb: 1333.32, table_count: 36, dynamic_project_tables: 28, bundle_maps: 1, map_parts: 7, map_files: 434, frame_images: 5283, file_verification_runs: 1137 },
        ],
      },
      total_sqlite_size_mb: 3648.2,
    },
    disk: {
      frames_png: { file_count: 4200, size_mb: 890.5 },
      thumbnails_webp: { file_count: 1580, size_mb: 42.1 },
      sandbox_workspaces: { file_count: 12, size_mb: 0 },
      total_artifact_mb: 932.6,
    },
  },
  devices: {
    pixel_8: {
      device_key: 'pixel_8',
      display_name: 'Pixel 8 Pro',
      codename: 'husky',
      role: 'Primary Capture Target & Display 0 HUD',
      role_badge: 'PRIMARY SOURCE + HUD',
      connected: true,
      serial: '192.168.86.98:36991',
      model: 'Pixel 8 Pro',
      android_version: '17',
      active_displays: [{ name: 'Built-in', width: 1080, height: 2404, dpi: 440, is_external: false, label: 'Built-in (1080x2404)' }],
      running_services: ['FloatingOverlayService'],
      overlay_hud_running: true,
      persisted_ui_data: {
        store_engine: 'Android SharedPreferences (com.rehydrate.app)',
        monitor_prefs_bytes: 1920,
        legacy_prefs_bytes: 128,
        total_prefs_bytes: 2048,
        discovered_backend_url: 'http://192.168.86.97:8000',
        custom_server_host: '',
        legacy_server_host: '192.168.86.97:8000',
        pipeline_mode: 'LOCAL_PIPELINE',
        engine_mode: 'LOCAL_OLLAMA',
        cached_notifications_count: 0,
        dismissed_alerts_count: 0,
        escalated_alerts_count: 0,
        has_cached_broadcast_snapshot: true,
        cached_snapshot_summary: 'CommonUI_develop · Part 2/7 · STALLED',
        hide_arch_dashboard_on_launch: false,
        keys_present: ['backend_url', 'last_broadcast_snapshot_json', 'server_host'],
      },
      capabilities: ['Primary Markdown Source Host', 'Display #0 Floating HUD Overlay'],
    },
    pixel_10: {
      device_key: 'pixel_10',
      display_name: 'Pixel 10 Pro XL',
      codename: 'mustang',
      role: 'Secondary Companion Monitor & 1080p Studio',
      role_badge: 'MONITOR + 1080p STUDIO',
      connected: true,
      serial: '192.168.86.99:39039',
      model: 'Pixel 10 Pro XL',
      android_version: '17',
      active_displays: [
        { name: 'Built-in', width: 1080, height: 2404, dpi: 440, is_external: false, label: 'Built-in' },
        { name: 'MB16AMTR', width: 1920, height: 1080, dpi: 220, is_external: true, label: '1920x1080 External' },
      ],
      running_services: [],
      overlay_hud_running: false,
      persisted_ui_data: {
        store_engine: 'Android SharedPreferences (com.rehydrate.app)',
        monitor_prefs_bytes: 73817,
        legacy_prefs_bytes: 128,
        total_prefs_bytes: 73945,
        discovered_backend_url: 'http://192.168.86.97:8000',
        custom_server_host: '',
        legacy_server_host: '192.168.86.97:8000',
        pipeline_mode: 'LOCAL_PIPELINE',
        engine_mode: 'LOCAL_OLLAMA',
        cached_notifications_count: 50,
        dismissed_alerts_count: 2,
        escalated_alerts_count: 4,
        has_cached_broadcast_snapshot: true,
        cached_snapshot_summary: 'CommonUI_develop · Part 2/7 · STALLED',
        hide_arch_dashboard_on_launch: false,
        keys_present: ['backend_url', 'dismissed_alert_keys_json', 'escalated_alert_priorities_json', 'notifications_json'],
      },
      capabilities: ['Adaptive Phone + 1080p 3-Pane Studio', 'Read-Only CoverFlow & Side-by-Side OCR'],
    },
  },
  interfaces: [
    { id: 'web_ui', name: 'Web UI Studio', platform: 'React 19 + Vite', role: 'Primary Control Plane', authority: 'Full Read/Write', transport: 'HTTP + Full /ws', persisted_data: 'Browser localStorage', capabilities: ['5-Pane Workbench'] },
    { id: 'backend_persistence', name: 'FastAPI Backend & DB', platform: 'FastAPI :8000', role: 'Source of Truth', authority: 'Authoritative Persistence', transport: 'REST + WS', persisted_data: 'Postgres / SQLite + Disk', capabilities: ['Multi-Session DBs'] },
    { id: 'pixel_8', name: 'Pixel 8 Pro', platform: 'Android 17 · husky', role: 'Primary Capture Host', authority: 'Source + Passive HUD', transport: 'ADB + Broadcasts', persisted_data: 'SharedPreferences (2.0 KB)', capabilities: ['Teams Markdown Source'] },
    { id: 'pixel_10', name: 'Pixel 10 Pro XL', platform: 'Android 17 · mustang', role: 'Companion Monitor', authority: 'Read-Only + Skip', transport: 'ADB Reverse + /ws?lite=1', persisted_data: 'SharedPreferences (72.2 KB)', capabilities: ['1080p 3-Pane Studio'] },
  ],
};

test.describe('Architecture & Persistence Startup Dashboard', () => {
  test('opens automatically on launch, displays Postgres/SQLite/Pixel 8/Pixel 10 data, and honors Don\'t show on startup checkbox', async ({ page }) => {
    await page.route('**/api/**', async (route) => {
      const url = route.request().url();
      if (url.includes('/api/architecture/dashboard')) {
        await route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify(MOCK_ARCH_SNAPSHOT),
        });
        return;
      }
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ status: 'ok', sessions: [], projects: [], frames: [], lines: [] }),
      });
    });

    await page.goto('/');

    const modal = page.getByTestId('architecture-dashboard-modal');
    await expect(modal).toBeVisible({ timeout: 10000 });
    await expect(page.getByTestId('arch-elephant-banner')).toContainText('PostgreSQL OFFLINE');
    await expect(page.getByTestId('arch-persistence-section')).toContainText('219,803');
    await expect(page.getByTestId('arch-device-card-pixel_8')).toContainText('192.168.86.98:36991');
    await expect(page.getByTestId('arch-device-card-pixel_10')).toContainText('192.168.86.99:39039');
    await expect(page.getByTestId('arch-device-card-pixel_10')).toContainText('50 / 2 / 4');
    await expect(page.getByTestId('arch-capabilities-section')).toContainText('Web UI Studio');
    await page.screenshot({ path: 'C:/Users/aspfo/.gemini/antigravity/brain/afa1244b-7530-4a9a-8052-5f2487d273f6/scratch/web_arch_dashboard.png' });

    // Check "Don't show this architecture dashboard on startup" and close
    const checkbox = page.getByTestId('arch-dashboard-dont-show-checkbox');
    await expect(checkbox).not.toBeChecked();
    await checkbox.check();
    await expect(checkbox).toBeChecked();
    await page.getByTestId('arch-dashboard-continue-btn').click();
    await expect(modal).toBeHidden();

    // Reloading should NOT display the dashboard on launch
    await page.reload();
    await expect(page.getByTestId('navbar-arch-dashboard-btn')).toBeVisible({ timeout: 10000 });
    await expect(modal).toBeHidden();

    // Clicking the navbar "Arch" button reopens it anytime, and checkbox remembers its persisted checked state
    await page.getByTestId('navbar-arch-dashboard-btn').click();
    await expect(modal).toBeVisible();
    await expect(page.getByTestId('arch-dashboard-dont-show-checkbox')).toBeChecked();
  });
});
