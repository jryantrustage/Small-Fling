# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: pin-qualifier.spec.ts >> PIN & Security Settings and Qualifier Controls Suite >> should toggle Auto Enter PIN safely and persist setting
- Location: e2e\pin-qualifier.spec.ts:54:3

# Error details

```
Error: expect(locator).toContainText(expected) failed

Locator: locator('#toggle-auto-enter-pin-btn')
Expected substring: "ENABLED"
Received string:    "DISABLED (SAFE)"
Timeout: 5000ms

Call log:
  - Expect "toContainText" locator('#toggle-auto-enter-pin-btn') with timeout 5000ms
  - waiting for locator('#toggle-auto-enter-pin-btn')
    13 × locator resolved to <button type="button" id="toggle-auto-enter-pin-btn">…</button>
       - unexpected value "DISABLED (SAFE)"

```

```yaml
- button "DISABLED (SAFE)"
```

# Test source

```ts
  1   | import { test, expect } from '@playwright/test';
  2   | 
  3   | test.describe('PIN & Security Settings and Qualifier Controls Suite', () => {
  4   |   test.beforeEach(async ({ page }) => {
  5   |     await page.goto('/');
  6   |     await page.waitForSelector('#root', { state: 'visible', timeout: 15000 });
  7   |   });
  8   | 
  9   |   test('should open Settings gear and display PIN & Security tab with Safe Mode default', async ({ page }) => {
  10  |     // 1. Locate and click gear button
  11  |     const gearBtn = page.locator('.gear-btn, button[aria-label="Settings"], button[title="Settings"]').first();
  12  |     await expect(gearBtn).toBeVisible({ timeout: 10000 });
  13  |     await gearBtn.click();
  14  | 
  15  |     // 2. Verify Studio Settings modal opens
  16  |     const modal = page.getByText('Studio Settings').first();
  17  |     await expect(modal).toBeVisible({ timeout: 5000 });
  18  | 
  19  |     // 3. Verify the tabs are rendered: Pipeline Engine, Secrets, PIN & Security
  20  |     const securityTab = page.locator('button.modal-tab:has-text("PIN & Security"), button:has-text("PIN & Security")').first();
  21  |     await expect(securityTab).toBeVisible();
  22  | 
  23  |     // 4. Switch to PIN & Security tab
  24  |     await securityTab.click();
  25  |     await page.waitForTimeout(300);
  26  | 
  27  |     // 5. Verify Corporate Lockout Prevention banner is visible
  28  |     const lockoutBanner = page.getByText('CORPORATE LOCKOUT PREVENTION ACTIVE (SAFE)').or(page.getByText('AUTONOMOUS PIN ENTRY ACTIVE')).first();
  29  |     await expect(lockoutBanner).toBeVisible();
  30  | 
  31  |     // 6. Verify explanation of Okta lockout prevention
  32  |     const explanation = page.getByText('To prevent Okta Authenticator 2FA resets').or(page.getByText('Autonomous PIN entry is enabled')).first();
  33  |     await expect(explanation).toBeVisible();
  34  | 
  35  |     // 7. Verify Auto Enter PIN toggle exists and is in safe default
  36  |     const toggleBtn = page.locator('#toggle-auto-enter-pin-btn');
  37  |     await expect(toggleBtn).toBeVisible();
  38  |     await expect(toggleBtn).toContainText('DISABLED (SAFE)');
  39  | 
  40  |     // 8. Verify Device PIN input exists and contains 2992
  41  |     const pinInput = page.locator('#device-pin-input');
  42  |     await expect(pinInput).toBeVisible();
  43  |     const pinVal = await pinInput.inputValue();
  44  |     expect(pinVal).toMatch(/2992/);
  45  | 
  46  |     // 9. Verify Manual Control button exists
  47  |     const enterPinBtn = page.locator('#enter-pin-now-btn');
  48  |     await expect(enterPinBtn).toBeVisible();
  49  | 
  50  |     // Take screenshot of PIN & Security settings
  51  |     await page.screenshot({ path: 'test-results/screenshots/pin_security_settings_safe_mode.png' });
  52  |   });
  53  | 
  54  |   test('should toggle Auto Enter PIN safely and persist setting', async ({ page }) => {
  55  |     // Open gear settings
  56  |     const gearBtn = page.locator('.gear-btn, button[aria-label="Settings"]').first();
  57  |     await gearBtn.click();
  58  | 
  59  |     // Click PIN & Security tab
  60  |     const securityTab = page.locator('button.modal-tab:has-text("PIN & Security")').first();
  61  |     await securityTab.click();
  62  |     await page.waitForTimeout(200);
  63  | 
  64  |     const toggleBtn = page.locator('#toggle-auto-enter-pin-btn');
  65  |     await expect(toggleBtn).toBeVisible();
  66  | 
  67  |     // Toggle setting ON
  68  |     await toggleBtn.click();
  69  |     await page.waitForTimeout(600);
> 70  |     await expect(toggleBtn).toContainText('ENABLED');
      |                             ^ Error: expect(locator).toContainText(expected) failed
  71  | 
  72  |     // Toggle setting OFF (revert to safe default)
  73  |     await toggleBtn.click();
  74  |     await page.waitForTimeout(600);
  75  |     await expect(toggleBtn).toContainText('DISABLED (SAFE)');
  76  | 
  77  |     await page.screenshot({ path: 'test-results/screenshots/pin_security_toggle_verified.png' });
  78  |   });
  79  | 
  80  |   test('should allow editing and saving Device PIN code', async ({ page }) => {
  81  |     // Open gear settings
  82  |     const gearBtn = page.locator('.gear-btn, button[aria-label="Settings"]').first();
  83  |     await gearBtn.click();
  84  | 
  85  |     // Click PIN & Security tab
  86  |     const securityTab = page.locator('button.modal-tab:has-text("PIN & Security")').first();
  87  |     await securityTab.click();
  88  |     await page.waitForTimeout(200);
  89  | 
  90  |     const pinInput = page.locator('#device-pin-input');
  91  |     const saveBtn = page.locator('#save-device-pin-btn');
  92  | 
  93  |     // Fill PIN 2992
  94  |     await pinInput.fill('2992');
  95  |     await saveBtn.click();
  96  |     await page.waitForTimeout(600);
  97  | 
  98  |     // Verify feedback
  99  |     const feedback = page.getByText('PIN successfully saved to server config and .env');
  100 |     await expect(feedback).toBeVisible();
  101 | 
  102 |     await page.screenshot({ path: 'test-results/screenshots/pin_security_saved_feedback.png' });
  103 |   });
  104 | 
  105 |   test('should check screen status and allow manual one-shot PIN entry control', async ({ page }) => {
  106 |     // Open gear settings
  107 |     const gearBtn = page.locator('.gear-btn, button[aria-label="Settings"]').first();
  108 |     await gearBtn.click();
  109 | 
  110 |     // Click PIN & Security tab
  111 |     const securityTab = page.locator('button.modal-tab:has-text("PIN & Security")').first();
  112 |     await securityTab.click();
  113 |     await page.waitForTimeout(200);
  114 | 
  115 |     // Test "Check Screen" button
  116 |     const checkBtn = page.locator('#check-pin-screen-btn');
  117 |     await expect(checkBtn).toBeVisible();
  118 |     await checkBtn.click();
  119 |     await page.waitForTimeout(800);
  120 | 
  121 |     // Verify detector status pill
  122 |     const statusPill = page.getByText(/PIN PROMPT DETECTED|NO PROMPT \(READY\)/i).first();
  123 |     await expect(statusPill).toBeVisible();
  124 | 
  125 |     // Test "Enter PIN Now" button
  126 |     const enterPinBtn = page.locator('#enter-pin-now-btn');
  127 |     await expect(enterPinBtn).toBeVisible();
  128 |     await enterPinBtn.click();
  129 |     await page.waitForTimeout(800);
  130 | 
  131 |     // Verify execution feedback is displayed
  132 |     const resultNotice = page.locator('.settings-tab-content').getByText(/PIN|Safe Lock|Dispatched/i).first();
  133 |     await expect(resultNotice).toBeVisible();
  134 | 
  135 |     await page.screenshot({ path: 'test-results/screenshots/pin_security_manual_entry_triggered.png' });
  136 |   });
  137 | });
  138 | 
```