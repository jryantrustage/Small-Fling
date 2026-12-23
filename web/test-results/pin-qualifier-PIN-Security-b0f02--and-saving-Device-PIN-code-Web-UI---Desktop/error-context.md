# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: pin-qualifier.spec.ts >> PIN & Security Settings and Qualifier Controls Suite >> should allow editing and saving Device PIN code
- Location: e2e\pin-qualifier.spec.ts:80:3

# Error details

```
Error: expect(locator).toBeVisible() failed

Locator: getByText('PIN successfully saved to server config and .env')
Expected: visible
Timeout: 5000ms
Error: element(s) not found

Call log:
  - Expect "toBeVisible" getByText('PIN successfully saved to server config and .env') with timeout 5000ms
  - waiting for getByText('PIN successfully saved to server config and .env')

```

```yaml
- banner:
  - heading "Small-Fling" [level=1]
  - button "Pixel 8 (1078L) DEDICATED"
  - tablist "Workspace Modes":
    - tab "1. Capture & DAG Flow" [selected]
    - button "● 2230f":
      - text: ●
      - img
      - text: 2230f
    - tab "2. OCR Line Inspector"
    - button "●":
      - text: ●
      - img
    - tab "3. Analyzer & Sandbox IDE"
  - button "P10 · HUD"
  - button "Headless"
  - button "Live"
  - text: Ln 17922 / 242 · 100%
  - button "Run Pipeline"
  - button "Settings"
- button "All"
- button "G1"
- button "G2"
- button "G3"
- button "G4"
- button "R"
- button "G5"
- text: G1 · Bundle & Map
- button "Configure dynamic SQL parameters for G1 · Bundle & Map"
- button "Run all nodes in G1 · Bundle & Map"
- button "1. Detect Bundle (READY)": 1 Detect Bundle
- button "Connector [markdown_file_change ➔ part_metadata_scan] LINKED. Click to sever.":
  - img
- button "2. Image Capture (READY)": 2 Image Capture
- button "Connector [part_metadata_scan ➔ map_position_verify] LINKED. Click to sever.":
  - img
- button "3. Gutter Alignment (READY)": 3 Gutter Align
- button "Connector [map_position_verify ➔ part_directory_structure] LINKED. Click to sever.":
  - img
- button "4. Map Structure (READY)": 4 Map Structure
- button "Connector [part_directory_structure ➔ part_codescan_index] LINKED. Click to sever.":
  - img
- button "5. Verify File Type (READY)": 5 Verify File Type
- button "● G1→G2"
- text: G2 · Init
- button "Configure dynamic SQL parameters for G2 · Init"
- button "Run all nodes in G2 · Init"
- button "1. Calibrate EOF (CALIBRATED)": 1 Calibrate EOF
- button "Connector [init_end ➔ reset_home] LINKED. Click to sever.":
  - img
- button "2. Flip to Home (VERIFIED)": 2 Flip Home
- button "● G2→G3"
- text: G3 · Capture & Align FAST BURST Ln 17,923
- button "Configure dynamic SQL parameters for G3 · Capture & Align"
- button "Auto-Resume G3 Fast Capture at Line 17,923"
- button "1. Image Capture (READY)": 1 Image Capture
- button "Connector [frame_acquire ➔ part_gutter_align] LINKED. Click to sever.":
  - img
- button "2. Gutter Alignment (READY)": 2 Gutter Align
- button "Connector [part_gutter_align ➔ part_wrap_align] LINKED. Click to sever.":
  - img
- button "3. Word-Wrap Alignment (READY)": 3 Wrap Align
- button "Connector [part_wrap_align ➔ arrow_down] LINKED. Click to sever.":
  - img
- button "4. Flip Page (READY)": 4 Flip Page
- button "Connector [arrow_down ➔ verification_trigger] LINKED. Click to sever.":
  - img
- button "5. Verify Gate (FIRED)": 5 0-Gap Gate
- button "● G3→G4"
- text: G4 · OCR & Reproduce
- button "Configure dynamic SQL parameters for G4 · OCR & Reproduce"
- button "Run all nodes in G4 · OCR & Reproduce"
- button "1. OCR Scan (READY)": 1 OCR Scan
- button "Connector [batch_frames_ocr ➔ local_ai_ocr] LINKED. Click to sever.":
  - img
- button "2. AI OCR (FAILED)": 2 AI OCR
- button "Connector [local_ai_ocr ➔ frame_ocr] LINKED. Click to sever.":
  - img
- button "3. Verify Position (READY)": 3 Verify Pos
- button "Connector [frame_ocr ➔ file_marker_detect] LINKED. Click to sever.":
  - img
- button "4. Verify File Type (READY)": 4 Verify File Type
- button "Connector [file_marker_detect ➔ document_assemble] LINKED. Click to sever.":
  - img
- button "5. Stitch / Reproduce (COMPLETE)": 5 Stitch / Repro
- button "● G3→R"
- text: Recovery Detour 2992 SAFE
- button "Configure dynamic SQL parameters for R · Recovery Detour"
- button "Run Auth & Surface Recovery Detour (R)"
- button "Auth & Surface Recovery (ARMED)": R Recovery
- button "● G4→G5"
- button "Δ59"
- text: G5 · Analyzer 96% →12%
- button "Δ59"
- button "Configure dynamic SQL parameters for G5 · Analyzer"
- button "Run all nodes in G5 · Analyzer"
- button "1. Parse VFS (PARSED)": 1 Parse VFS
- button "Connector [markdown_tag_parser ➔ ast_compiler_validator] LINKED. Click to sever.":
  - img
- button "2. Verify AST (VALIDATED)": 2 Verify AST
- button "Connector [ast_compiler_validator ➔ sandbox_ide] LINKED. Click to sever.":
  - img
- button "3. Sandbox IDE (READY)": 3 Sandbox IDE
- button "Collapse DAG ribbon"
- text: "PHASE II COMPLETE — 100% EOF 17,922 lines • 0 frames PHASE III: 1. VFS & Attrs → 2. Pattern Fix (57) → 3. Compile Heal"
- button "Re-Run Phase III"
- button "MD ↔ VFS Bridge"
- button "OCR Diff & Scores"
- complementary "Click to expand Projects & Multi-Part Bundles Left Sidebar":
  - button "Expand Projects Left Sidebar"
  - button "8/8"
  - button "1P"
  - button "7/8"
  - text: PROJECTS (16) 8/8 PARTS • 6,727 IMGS • 100,364/101,449 LNS
- complementary:
  - checkbox "Select or deselect all frames"
  - text: Captured Frames (2230)
  - button "Minimize Captured Frames Feed"
  - button "Maximize Captured Frames Feed"
  - button "Close Captured Frames Feed"
  - button "Rescan All Frames"
  - 'button "Headless: OFF"'
  - button "Summary (100% ✔)"
  - button "Report"
  - button "1"
  - button "-100"
  - 'slider "Scrub Pages 1 .. 2230 (Current: Page 1217, Line 1078)"': "2228"
  - button "+100"
  - button "2230"
  - text: Pg
  - strong: "1217"
  - text: /2230 •
  - strong: L232+PD211 (PD2228)
  - textbox "Enter Page# (100), Line# (L631), Top PD# (PD589), or Anchor PD (L631+PD48)":
    - /placeholder: Pg#, L#, PD#
  - button "Jump to Page or Line"
  - button "Compact"
  - text: 1013 Capture Delays (≥45s) Jump → Pg 1218/2230 · L232+PD212 (PD2229) Center
  - checkbox "Select frame for group operations"
  - img "frame_01078_01078_wrap1205_20261223_110534_457"
  - text: Pg 1205 PD2216 L232 +PD199 11:05:34 +6.8s L232+PD199 · PD2216 20 captured
  - button
  - button "▲"
  - text: 0px
  - button "▼"
  - button "View detailed event trace (key presses, DAG events) for this capture"
  - button "Delete frame"
  - checkbox "Select frame for group operations"
  - img "frame_01078_01078_wrap1206_20261223_110539_741"
  - text: Pg 1206 PD2217 L232 +PD200 11:05:39 +5.3s L232+PD200 · PD2217 20 captured
  - button
  - button "▲"
  - text: 0px
  - button "▼"
  - button "View detailed event trace (key presses, DAG events) for this capture"
  - button "Delete frame"
  - checkbox "Select frame for group operations"
  - img "frame_01078_01078_wrap1207_20261223_110544_587"
  - text: Pg 1207 PD2218 L232 +PD201 11:05:44 +4.8s L232+PD201 · PD2218 20 captured
  - button
  - button "▲"
  - text: 0px
  - button "▼"
  - button "View detailed event trace (key presses, DAG events) for this capture"
  - button "Delete frame"
  - checkbox "Select frame for group operations"
  - img "frame_01078_01078_wrap1208_20261223_110550_566"
  - text: Pg 1208 PD2219 L232 +PD202 11:05:50 +6.0s L232+PD202 · PD2219 20 captured
  - button
  - button "▲"
  - text: 0px
  - button "▼"
  - button "View detailed event trace (key presses, DAG events) for this capture"
  - button "Delete frame"
  - checkbox "Select frame for group operations"
  - img "frame_01078_01078_wrap1209_20261223_110556_565"
  - text: Pg 1209 PD2220 L232 +PD203 11:05:56 +6.0s L232+PD203 · PD2220 20 captured
  - button
  - button "▲"
  - text: 0px
  - button "▼"
  - button "View detailed event trace (key presses, DAG events) for this capture"
  - button "Delete frame"
  - checkbox "Select frame for group operations"
  - img "frame_01078_01078_wrap1210_20261223_110601_929"
  - text: Pg 1210 PD2221 L232 +PD204 11:06:01 +5.4s L232+PD204 · PD2221 20 captured
  - button
  - button "▲"
  - text: 0px
  - button "▼"
  - button "View detailed event trace (key presses, DAG events) for this capture"
  - button "Delete frame"
  - checkbox "Select frame for group operations"
  - img "frame_01078_01078_wrap1211_20261223_110606_156"
  - text: Pg 1211 PD2222 L232 +PD205 11:06:06 +4.2s L232+PD205 · PD2222 20 captured
  - button
  - button "▲"
  - text: 0px
  - button "▼"
  - button "View detailed event trace (key presses, DAG events) for this capture"
  - button "Delete frame"
  - checkbox "Select frame for group operations"
  - img "frame_01078_01078_wrap1212_20261223_110611_275"
  - text: Pg 1212 PD2223 L232 +PD206 11:06:11 +5.1s L232+PD206 · PD2223 20 captured
  - button
  - button "▲"
  - text: 0px
  - button "▼"
  - button "View detailed event trace (key presses, DAG events) for this capture"
  - button "Delete frame"
  - checkbox "Select frame for group operations"
  - img "frame_01078_01078_wrap1213_20261223_110615_224"
  - text: Pg 1213 PD2224 L232 +PD207 11:06:15 +3.9s L232+PD207 · PD2224 20 captured
  - button
  - button "▲"
  - text: 0px
  - button "▼"
  - button "View detailed event trace (key presses, DAG events) for this capture"
  - button "Delete frame"
  - checkbox "Select frame for group operations"
  - img "frame_01078_01078_wrap1214_20261223_110621_145"
  - text: Pg 1214 PD2225 L232 +PD208 11:06:21 +5.9s L232+PD208 · PD2225 20 captured
  - button
  - button "▲"
  - text: 0px
  - button "▼"
  - button "View detailed event trace (key presses, DAG events) for this capture"
  - button "Delete frame"
  - checkbox "Select frame for group operations"
  - img "frame_01078_01078_wrap1215_20261223_110626_788"
  - text: Pg 1215 PD2226 L232 +PD209 11:06:26 +5.6s L232+PD209 · PD2226 20 captured
  - button
  - button "▲"
  - text: 0px
  - button "▼"
  - button "View detailed event trace (key presses, DAG events) for this capture"
  - button "Delete frame"
  - checkbox "Select frame for group operations"
  - img "frame_01078_01078_wrap1216_20261223_110633_173"
  - text: Pg 1216 PD2227 L232 +PD210 11:06:33 +6.4s L232+PD210 · PD2227 20 captured
  - button
  - button "▲"
  - text: 0px
  - button "▼"
  - button "View detailed event trace (key presses, DAG events) for this capture"
  - button "Delete frame"
  - checkbox "Select frame for group operations"
  - img "frame_01078_01078_wrap1217_20261223_110640_950"
  - text: Pg 1217 PD2228 L232 +PD211 11:06:40 +7.8s L232+PD211 · PD2228 20 captured
  - button
  - button "▲"
  - text: 0px
  - button "▼"
  - button "View detailed event trace (key presses, DAG events) for this capture"
  - button "Delete frame"
  - checkbox "Select frame for group operations"
  - img "frame_01078_01078_wrap1218_20261223_110647_972"
  - text: Pg 1218 PD2229 L232 +PD212 11:06:47 +7.0s L232+PD212 · PD2229 20 captured
  - button
  - button "▲"
  - text: 0px
  - button "▼"
  - button "View detailed event trace (key presses, DAG events) for this capture"
  - button "Delete frame"
- separator
- main:
  - button "Live Desktop"
  - button "Single Frame (Pg 1218)"
  - button "OCR Inspector (Pg 1218)"
  - text: 3s ago
  - button "INFO"
  - button
  - button "Minimize Live Viewport & Inspector"
  - button "Maximize Live Viewport & Inspector"
  - button "Close Live Viewport & Inspector"
  - text: Pt 7/8 InsuranceApp_impact Ln
  - strong: 17,922/901
  - text: · AgentAppController.ts 98.3% acc
  - button "Details (15)"
  - button "Desktop"
  - button "Phone"
  - button "Unlock Phone (1213)"
  - button "Teams PIN (2992)"
  - text: Pg 1007 · Target Ln 17923/242
  - button "Framing"
  - text: "▲ TOP GUTTER: Line #17900 DESKTOP (LANDSCAPE) 1920×1080"
  - button "FIT"
  - button "COPY FRAME"
  - button "Enter Clean Fullscreen (Zero Overlays + Direct Touch)"
  - button "Refresh Live Stream"
  - img "Live desktop display"
  - img
  - text: "▼ BOTTOM GUTTER: Line #17922"
- separator
- checkbox "Select or deselect all lines in current window"
- text: Verified Lines (38 / 17922)
- button "Minimize Verified Lines Panel"
- button "Maximize Verified Lines Panel"
- button "Close Verified Lines Panel"
- button "All (17922)"
- button "Issues (0)"
- textbox "Search lines..."
- button "Ln 17881–17922"
- button "Save MD 0"
- button "Report"
- table:
  - rowgroup:
    - 'row "Line # Text"':
      - columnheader:
        - checkbox
      - 'columnheader "Line #"'
      - columnheader "Text"
  - rowgroup:
    - row "17881":
      - cell:
        - checkbox
      - cell "17881"
      - cell
    - row "17882":
      - cell:
        - checkbox
      - cell "17882"
      - cell
    - row "17883":
      - cell:
        - checkbox
      - cell "17883"
      - cell
    - row "17884":
      - cell:
        - checkbox
      - cell "17884"
      - cell
    - row "17885 // return 400 if tenant was specified and not found":
      - cell:
        - checkbox
      - cell "17885"
      - cell "// return 400 if tenant was specified and not found"
    - 'row "17886 if (!logData.tenantId){"':
      - cell:
        - checkbox
      - cell "17886"
      - 'cell "if (!logData.tenantId){"'
    - 'row "17887 logger.warn(''WARN - getAgentCreditCardPaymentDetails - Tenant not found for specified X-TENANT-ID'', {"':
      - cell:
        - checkbox
      - cell "17887"
      - 'cell "logger.warn(''WARN - getAgentCreditCardPaymentDetails - Tenant not found for specified X-TENANT-ID'', {"'
    - row "17888 logData,":
      - cell:
        - checkbox
      - cell "17888"
      - cell "logData,"
    - 'row "17889 });"':
      - cell:
        - checkbox
      - cell "17889"
      - 'cell "});"'
    - 'row "17890 return res.status(400).json({ error: ''Bad Request: Tenant not found'' });"':
      - cell:
        - checkbox
      - cell "17890"
      - 'cell "return res.status(400).json({ error: ''Bad Request: Tenant not found'' });"'
    - 'row "17891 }"':
      - cell:
        - checkbox
      - cell "17891"
      - 'cell "}"'
    - row "17892 // return 401 Unauthorized if agent not known":
      - cell:
        - checkbox
      - cell "17892"
      - cell "// return 401 Unauthorized if agent not known"
    - 'row "17893 if (!logData?.agentId){"':
      - cell:
        - checkbox
      - cell "17893"
      - 'cell "if (!logData?.agentId){"'
    - 'row "17894 logger.warn(''wARN - getAgentCreditCardPaymentDetails - Agent not known'', {...logData });"':
      - cell:
        - checkbox
      - cell "17894"
      - 'cell "logger.warn(''wARN - getAgentCreditCardPaymentDetails - Agent not known'', {...logData });"'
    - 'row "17895 return res.status(401).json({ error: ''Unauthorized: Agent not known'' );"':
      - cell:
        - checkbox
      - cell "17895"
      - 'cell "return res.status(401).json({ error: ''Unauthorized: Agent not known'' );"'
    - 'row "17896 }"':
      - cell:
        - checkbox
      - cell "17896"
      - 'cell "}"'
    - row "17897 (blank line)":
      - cell:
        - checkbox
      - cell "17897"
      - cell "(blank line)"
    - 'row "17898 try {"':
      - cell:
        - checkbox
      - cell "17898"
      - 'cell "try {"'
    - row "17899 return await paymentorchestrator.getCreditCardPaymentDetails(":
      - cell:
        - checkbox
      - cell "17899"
      - cell "return await paymentorchestrator.getCreditCardPaymentDetails("
    - row "17900 req,":
      - cell:
        - checkbox
      - cell "17900"
      - cell "req,"
    - row "17901 res,":
      - cell:
        - checkbox
      - cell "17901"
      - cell "res,"
    - row "17902 AppExperience.AGENT_ASSISTED,":
      - cell:
        - checkbox
      - cell "17902"
      - cell "AppExperience.AGENT_ASSISTED,"
    - row "17903 'getAgentCreditCardPaymentDetails',":
      - cell:
        - checkbox
      - cell "17903"
      - cell "'getAgentCreditCardPaymentDetails',"
    - row "17904 logData":
      - cell:
        - checkbox
      - cell "17904"
      - cell "logData"
    - 'row "17905 };"':
      - cell:
        - checkbox
      - cell "17905"
      - 'cell "};"'
    - 'row "17906 }catch(err)"':
      - cell:
        - checkbox
      - cell "17906"
      - 'cell "}catch(err)"'
    - 'row "17907 logger.error(''ERRoR - retrieving Agent-Assisted payment details'', {"':
      - cell:
        - checkbox
      - cell "17907"
      - 'cell "logger.error(''ERRoR - retrieving Agent-Assisted payment details'', {"'
    - 'row "17908 error: err,"':
      - cell:
        - checkbox
      - cell "17908"
      - 'cell "error: err,"'
    - 'row "17909 errorMsg: err.message,"':
      - cell:
        - checkbox
      - cell "17909"
      - 'cell "errorMsg: err.message,"'
    - row "17910 .logData,":
      - cell:
        - checkbox
      - cell "17910"
      - cell ".logData,"
    - 'row "17911 });"':
      - cell:
        - checkbox
      - cell "17911"
      - 'cell "});"'
    - 'row "17912 }"':
      - cell:
        - checkbox
      - cell "17912"
      - 'cell "}"'
    - row "17913 return responseBuilder.InternalServerError(res);":
      - cell:
        - checkbox
      - cell "17913"
      - cell "return responseBuilder.InternalServerError(res);"
    - 'row "17914 };"':
      - cell:
        - checkbox
      - cell "17914"
      - 'cell "};"'
    - row "17915 (blank line)":
      - cell:
        - checkbox
      - cell "17915"
      - cell "(blank line)"
    - row "17916 (blank line)":
      - cell:
        - checkbox
      - cell "17916"
      - cell "(blank line)"
    - row "17917 export const agentAppController = new AgentAppController();":
      - cell:
        - checkbox
      - cell "17917"
      - cell "export const agentAppController = new AgentAppController();"
    - row "17918 (blank line)":
      - cell:
        - checkbox
      - cell "17918"
      - cell "(blank line)"
    - 'row "17919 ```"':
      - cell:
        - checkbox
      - cell "17919"
      - 'cell "```"'
    - row "17920 <!-- CODESCAN_FILE_END -->":
      - cell:
        - checkbox
      - cell "17920"
      - cell "<!-- CODESCAN_FILE_END -->"
    - row "17921 (blank line)":
      - cell:
        - checkbox
      - cell "17921"
      - cell "(blank line)"
    - row "17922 ---":
      - cell:
        - checkbox
      - cell "17922"
      - cell "---"
- heading "DEVICE & KIOSK STUDIO" [level=3]
- text: HARDWARE & TELEMETRY 3s ago
- button "Refresh Stream & Telemetry" [disabled]
- button "Minimize Device Studio"
- button "Maximize Device Studio"
- button "Close Device Studio"
- button "PIXEL 8 (49L)"
- button "DESKTOP"
- button "PHONE"
- button "UNLOCKED"
- button "AUTO-FIX VIEWPORT"
- button "KIOSK LOCK"
- button "TARGET DEVICE"
- button "PROCESSES"
- button "TELEMETRY & LOGS"
- text: "STANDARD FREEFORM (UNLOCKED) Target Display:"
- strong: "#4"
- text: "• App:"
- strong: com.microsoft.teams
- heading "CONNECTED DISPLAYS (0)" [level=4]
- button "AUTO-FIX VIEWPORT"
- text: MULTI-DISPLAY PIPELINE Scanning connected monitors...
- heading "KIOSK MODE SELECTOR" [level=4]
- button "Standard Freeform Standard windowed desktop environment with resizable windows and full taskbar.":
  - text: Standard Freeform
  - paragraph: Standard windowed desktop environment with resizable windows and full taskbar.
- button "Fullscreen Mirrored Mirrors the phone screen to external monitor in fullscreen mode.":
  - text: Fullscreen Mirrored
  - paragraph: Mirrors the phone screen to external monitor in fullscreen mode.
- button "Exclusive Kiosk Locks target app onto external display. Intercepts Alt+Tab, Meta, and boundary clicks.":
  - text: Exclusive Kiosk
  - paragraph: Locks target app onto external display. Intercepts Alt+Tab, Meta, and boundary clicks.
- heading "TARGET APPLICATION PACKAGE" [level=4]
- textbox "e.g. com.microsoft.teams": com.microsoft.teams
- button "Microsoft Teams"
- button "MatrixCapture Kiosk"
- heading "TARGET WINDOW & ACTIVITY" [level=4]
- button "Markdown Viewer FilePreviewActivity • Locks document editor & preview in place.":
  - text: Markdown Viewer
  - paragraph: FilePreviewActivity • Locks document editor & preview in place.
- button "Teams Main App PersonalFilesActivity • Locks files list and channels window.":
  - text: Teams Main App
  - paragraph: PersonalFilesActivity • Locks files list and channels window.
- button "Auto-Detect Prefers Markdown Viewer if open, otherwise locks the top Teams activity.":
  - text: Auto-Detect
  - paragraph: Prefers Markdown Viewer if open, otherwise locks the top Teams activity.
- heading "PERIPHERAL RESTRICTIONS" [level=4]
- checkbox "Suppress Global OS Hotkeys Swallow Alt+Tab, Meta / Super, Esc, and App Switch keys" [checked]
- text: Suppress Global OS Hotkeys Swallow Alt+Tab, Meta / Super, Esc, and App Switch keys
- checkbox "Disable Status Bar & Taskbar Hide Android desktop taskbar and system navigation bars" [checked]
- text: Disable Status Bar & Taskbar Hide Android desktop taskbar and system navigation bars
- checkbox "Prevent Sleep While Docked Enforce FLAG_KEEP_SCREEN_ON during DisplayPort docking" [checked]
- text: Prevent Sleep While Docked Enforce FLAG_KEEP_SCREEN_ON during DisplayPort docking
- heading "SECURITY CONTEXT & DPC" [level=4]
- text: "Active Device Admin: NOT CONFIGURED Device Owner (COSU): Standard Pinned Lock Task Mode"
- button "Provision Active Admin via ADB"
- 'button "LOCK TO EXTERNAL DISPLAY #4"'
- 'button "TELEMETRY | STANDBY | Tracing: Node 1 | 1144ms | 500 tok"':
  - text: "TELEMETRY | STANDBY | Tracing: Node 1 | 1144ms | 500 tok"
  - button "Restore window"
  - button "Maximize directly to Full Window Dashboard"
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
  70  |     await expect(toggleBtn).toContainText('ENABLED');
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
> 100 |     await expect(feedback).toBeVisible();
      |                            ^ Error: expect(locator).toBeVisible() failed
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