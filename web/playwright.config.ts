import { defineConfig, devices } from '@playwright/test';

export default defineConfig({
  testDir: './e2e',
  timeout: 30 * 1000,
  expect: {
    timeout: 5000
  },
  fullyParallel: false,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 2 : 0,
  workers: 1,
  reporter: [
    ['list'],
    ['html', { outputFolder: 'playwright-report', open: 'never' }]
  ],
  use: {
    baseURL: process.env.PLAYWRIGHT_BASE_URL || 'http://localhost:5173',
    trace: 'retain-on-failure',
    screenshot: 'on',
    video: 'retain-on-failure',
  },
  projects: [
    {
      name: 'Web UI - Desktop',
      use: {
        ...devices['Desktop Chrome'],
        viewport: { width: 1440, height: 900 }
      },
<<<<<<< HEAD
      testMatch: /.*(web-ui|project-delete|pin-qualifier|filmstrip-and-sync|backend-recovery|sidebar-codescan-index|split-dag-dynamic-config|sessions-stop-and-chevron|single-file-no-parts|live-stream-recovery|live-new-project-map-captures|file-swarm-sidebar-stats|session-cleanup-and-hierarchy-progress|consolidated-sidebar-and-right-nav|simultaneous-workbench|capture-protection-and-persistence|dag-right-inspector|map-redesign-and-folder-tree|part-file-frames-ocr-drawer|touch-control-toggle|cross-bundle-isolation|analyzer-monaco-vfs-table|connection-menu-device-env|new-scan-button-unlock)\.spec\.ts/
=======
      testMatch: /.*(web-ui|project-delete|pin-qualifier|filmstrip-and-sync|backend-recovery|sidebar-codescan-index|split-dag-dynamic-config|sessions-stop-and-chevron|single-file-no-parts|live-stream-recovery|live-new-project-map-captures|file-swarm-sidebar-stats|session-cleanup-and-hierarchy-progress|consolidated-sidebar-and-right-nav|simultaneous-workbench|capture-protection-and-persistence|dag-right-inspector|map-redesign-and-folder-tree|part-file-frames-ocr-drawer|touch-control-toggle|analyzer-monaco-vfs-table|connection-menu-device-env|new-scan-button-unlock)\.spec\.ts/
>>>>>>> 37e202fb72719454cf1416440e37f033373604cf
    },
    {
      name: 'Mobile UI - Mirror Viewport',
      use: {
        ...devices['Pixel 7'],
        viewport: { width: 412, height: 915 },
        isMobile: true
      },
      testMatch: /.*mobile-ui\.spec\.ts/
    }
  ]
});
