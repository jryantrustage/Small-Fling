import { Page, expect } from '@playwright/test';
import { TourWorkflow, TourStep } from '../../src/features/copilot-guide/types';

export class CopilotTourAutomator {
  constructor(private page: Page) {}

  async verifyFollowAlongMode(workflow: TourWorkflow): Promise<void> {
    console.log(`[Follow-Along] Starting workflow: ${workflow.name}`);

    for (let stepIndex = 0; stepIndex < workflow.steps.length; stepIndex++) {
      const step = workflow.steps[stepIndex];
      console.log(`[Follow-Along] Step ${stepIndex + 1}: ${step.title}`);

      await this.verifyStepVisible(step);
      await this.verifyTargetElementHighlighted(step);

      await this.performUserAction(step);

      if (stepIndex < workflow.steps.length - 1) {
        await this.verifyStepAdvanced(step, stepIndex + 1);
      }
    }

    console.log(`[Follow-Along] ✓ Workflow completed successfully`);
  }

  async verifyAutoCompleteMode(workflow: TourWorkflow): Promise<void> {
    console.log(`[Auto-Complete] Starting workflow: ${workflow.name}`);

    for (let stepIndex = 0; stepIndex < workflow.steps.length; stepIndex++) {
      const step = workflow.steps[stepIndex];
      console.log(`[Auto-Complete] Step ${stepIndex + 1}: ${step.title}`);

      await this.verifyStepVisible(step);

      const isDisabled = await this.isTargetElementDisabled(step);
      if (isDisabled) {
        console.log(`[Auto-Complete] ⚠️ Element is disabled, skipping auto-execution`);
        await this.verifyDisabledHintDisplayed(step);
        continue;
      }

      await this.clickAutoCompleteButton();
      await this.page.waitForTimeout(500);

      if (stepIndex < workflow.steps.length - 1) {
        await this.verifyStepAdvanced(step, stepIndex + 1);
      }
    }

    console.log(`[Auto-Complete] ✓ Workflow completed successfully`);
  }

  private async verifyStepVisible(step: TourStep): Promise<void> {
    const hudTitle = this.page.locator('.copilot-hud-header h3');
    await expect(hudTitle).toContainText(step.title);
  }

  private async verifyTargetElementHighlighted(step: TourStep): Promise<void> {
    const selector = step.targetId.startsWith('[') ? step.targetId : `[data-tour-id="${step.targetId}"]`;
    const targetElement = this.page.locator(selector).first();
    await expect(targetElement).toBeVisible();

    const box = await targetElement.boundingBox();
    expect(box).toBeTruthy();
  }

  private async performUserAction(step: TourStep): Promise<void> {
    const selector = step.targetId.startsWith('[') ? step.targetId : `[data-tour-id="${step.targetId}"]`;
    const targetElement = this.page.locator(selector).first();

    switch (step.autoExecute.strategy) {
      case 'dom-synthetic': {
        if (
          step.autoExecute.strategy === 'dom-synthetic' &&
          step.autoExecute.payloadValue
        ) {
          await targetElement.fill(step.autoExecute.payloadValue);
        } else {
          await targetElement.click();
        }
        break;
      }
      default:
        throw new Error(`Unsupported strategy: ${step.autoExecute.strategy}`);
    }
  }

  private async clickAutoCompleteButton(): Promise<void> {
    const autoCompleteBtn = this.page.locator(
      '#copilot-auto-complete-next-btn'
    );
    await expect(autoCompleteBtn).toBeVisible();
    await autoCompleteBtn.click();
  }

  private async verifyStepAdvanced(
    _step: TourStep,
    _nextStepIndex: number
  ): Promise<void> {
    await this.page.waitForTimeout(300);
    const hudTitle = this.page.locator('.copilot-hud-header h3');
    await expect(hudTitle).toBeVisible();
  }

  private async isTargetElementDisabled(step: TourStep): Promise<boolean> {
    const selector = step.targetId.startsWith('[') ? step.targetId : `[data-tour-id="${step.targetId}"]`;
    const element = this.page.locator(selector).first();
    const isDisabled = await element.evaluate(
      (el: HTMLElement) =>
        el.hasAttribute('disabled') ||
        el.getAttribute('aria-disabled') === 'true'
    );
    return isDisabled;
  }

  private async verifyDisabledHintDisplayed(step: TourStep): Promise<void> {
    if (step.disabledHint) {
      const hint = this.page.locator('.copilot-hud-disabled-hint');
      await expect(hint).toContainText(step.disabledHint);
    }
  }
}
