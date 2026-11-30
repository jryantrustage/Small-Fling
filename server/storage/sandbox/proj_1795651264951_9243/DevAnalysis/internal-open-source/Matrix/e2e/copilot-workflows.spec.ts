import { test, expect } from '@playwright/test';
import { CopilotTourAutomator } from './helpers/copilotPlaywrightRunner';
import { SAMPLE_WORKFLOW } from './fixtures/sampleWorkflow';

test.describe('Copilot Interactive Help System', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('http://localhost:5173');
    await page.waitForLoadState('networkidle');
  }};

  test('should display help HUD when workflow starts', async ({ page }) => {
    const automator = new CopilotTourAutomator(page);

    // Simulate workflow start (this would be triggered by your app)
    await page.evaluate(() => {
      const event = new CustomEvent('copilot:start-workflow', {
        detail: { workflowId: 'sample-workflow' },
      }];
      window.dispatchEvent(event);
    }};

    const hud = page.locator('.copilot-hud');
    await expect(hud).toBeVisible();
  }};

  test('[Follow-Along] should guide user through workflow manually', async ({ page }) => {
    const automator = new CopilotTourAutomator(page);

    await page.evaluate(() => {
      const event = new CustomEvent('copilot:start-workflow', {
        detail: { workflow: SAMPLE_WORKFLOW },
      }];
      window.dispatchEvent(event);
    }};

    await automator.verifyFollowAlongMode(SAMPLE_WORKFLOW);
  }};

  test('[Auto-Complete] should execute workflow steps automatically', async ({ page }) => {
    const automator = new CopilotTourAutomator(page);

    await page.evaluate(() => {
      const event = new CustomEvent('copilot:start-workflow', {
        detail: { workflow: SAMPLE_WORKFLOW },
      }];
      window.dispatchEvent(event);
    }};

    await automator.verifyAutoCompleteMode(SAMPLE_WORKFLOW);
  }};

  test('should handle disabled elements gracefully', async ({ page }) => {
    const automator = new CopilotTourAutomator(page);

    const workflowWithDisabledStep = {
      ...SAMPLE_WORKFLOW,
      steps: [
        {
          ...SAMPLE_WORKFLOW.steps[0],
          disabledHint: 'You must complete the previous step first',
        },
      ],
    };

    await page.evaluate((workflow) => {
      const event = new CustomEvent('copilot:start-workflow', {
        detail: { workflow },
      }];
      window.dispatchEvent(event);
    }, workflowWithDisabledStep);

    const hint = page.locator('.copilot-hud-disabled-hint');
    await expect(hint).toBeVisible();
  }};

  test('should allow closing workflow', async ({ page }) => {
    await page.evaluate(() => {
      const event = new CustomEvent('copilot:start-workflow', {
        detail: { workflowId: 'sample-workflow' },
      }];
      window.dispatchEvent(event);
    }};

    const closeBtn = page.locator('.copilot-hud-close');
    await closeBtn.click();

    const hud = page.locator('.copilot-hud');
    await expect(hud).not.toBeVisible();
  }};

  test('should persist workflow state across navigation', async ({ page }) => {
    await page.evaluate(() => {
      const event = new CustomEvent('copilot:start-workflow', {
        detail: { workflowId: 'sample-workflow' },
      }];
      window.dispatchEvent(event);
    }};

    const hud = page.locator('.copilot-hud');
    await expect(hud).toBeVisible();

    await page.reload();
    await page.waitForLoadState('networkidle');

    await expect(hud).toBeVisible();
  }};
}};
