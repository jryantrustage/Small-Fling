# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: backend-recovery.spec.ts >> FastAPI Backend Unreachable (HTTP 503) Reproduction & Recovery >> switching bundle parts in OCR Line Inspector sends switch_device_file=false without device hijack
- Location: e2e\backend-recovery.spec.ts:141:3

# Error details

```
Error: expect(locator).toBeVisible() failed

Locator: getByTestId('strip-part-chip-2')
Expected: visible
Timeout: 10000ms
Error: element(s) not found

Call log:
  - Expect "toBeVisible" getByTestId('strip-part-chip-2') with timeout 10000ms
  - waiting for getByTestId('strip-part-chip-2')

```

```yaml
- banner:
  - heading "Small-Fling" [level=1]
  - button "Pixel 8 (1078L) DEDICATED"
  - tablist "Workspace Modes":
    - tab "1. Capture & DAG Flow"
    - button "● 2230f":
      - text: ●
      - img
      - text: 2230f
    - tab "2. OCR Line Inspector" [selected]
    - button "●":
      - text: ●
      - img
    - tab "3. Analyzer & Sandbox IDE"
  - button "P10 · HUD"
  - button "Headless"
  - button "Live"
  - text: Ln 17922 / 100 · 100%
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
- button "1. Calibrate EOF (NOT RUN)": 1 Calibrate EOF
- button "Connector [init_end ➔ reset_home] LINKED. Click to sever.":
  - img
- button "2. Flip to Home (READY)": 2 Flip Home
- button "● G2→G3"
- text: G3 · Capture & Align FAST BURST
- button "Configure dynamic SQL parameters for G3 · Capture & Align"
- button "Run all nodes in G3 · Capture & Align"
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
- button "5. Verify Gate (PENDING)": 5 0-Gap Gate
- button "● G3→G4"
- text: G4 · OCR & Reproduce
- button "Configure dynamic SQL parameters for G4 · OCR & Reproduce"
- button "Run all nodes in G4 · OCR & Reproduce"
- button "1. OCR Scan (READY)": 1 OCR Scan
- button "Connector [batch_frames_ocr ➔ local_ai_ocr] LINKED. Click to sever.":
  - img
- button "2. AI OCR (READY)": 2 AI OCR
- button "Connector [local_ai_ocr ➔ frame_ocr] LINKED. Click to sever.":
  - img
- button "3. Verify Position (READY)": 3 Verify Pos
- button "Connector [frame_ocr ➔ file_marker_detect] LINKED. Click to sever.":
  - img
- button "4. Verify File Type (READY)": 4 Verify File Type
- button "Connector [file_marker_detect ➔ document_assemble] LINKED. Click to sever.":
  - img
- button "5. Stitch / Reproduce (READY)": 5 Stitch / Repro
- button "● G3→R"
- text: Recovery Detour 2992 SAFE
- button "Configure dynamic SQL parameters for R · Recovery Detour"
- button "Run Auth & Surface Recovery Detour (R)"
- button "Auth & Surface Recovery (ARMED)": R Recovery
- button "● G4→G5"
- text: G5 · Analyzer
- button "Configure dynamic SQL parameters for G5 · Analyzer"
- button "Run all nodes in G5 · Analyzer"
- button "1. Parse VFS (READY)": 1 Parse VFS
- button "Connector [markdown_tag_parser ➔ ast_compiler_validator] LINKED. Click to sever.":
  - img
- button "2. Verify AST (READY)": 2 Verify AST
- button "Connector [ast_compiler_validator ➔ sandbox_ide] LINKED. Click to sever.":
  - img
- button "3. Sandbox IDE (STANDBY)": 3 Sandbox IDE
- button "Collapse DAG ribbon"
- complementary:
  - text: PROJECTS (1)
  - button "New"
  - button "Import"
  - button "Collapse Projects Left Sidebar"
  - button "Bundle & Map Detect"
  - 'button "Chain: ON"'
  - button "Collapse InsuranceApp"
  - text: InsuranceApp 8 5.4M
  - button "MD"
  - button "ZIP"
  - button "Delete entire bundle \"InsuranceApp\" (2 parts)"
  - text: 98,973 TLC • 377f • 3 cap
  - 'button "MAP InsuranceApp_impact_map.md Files: 377, Lines: 98,973, Map: 143.2 KB • 215F"'
  - button "Toggle files for Part 1"
  - text: "InsuranceApp_part1.md Files: 2, Lines: 100 • 2 cap"
  - button "Toggle files for Part 2"
  - text: "InsuranceApp_part2.md Files: 2, Lines: 100 • 1 cap"
  - button "Toggle files for Part 3"
  - text: InsuranceApp_part3.md Part 3 of 8 • Queued
  - button "Toggle files for Part 4"
  - text: InsuranceApp_part4.md Part 4 of 8 • Queued
  - button "Toggle files for Part 5"
  - text: InsuranceApp_part5.md Part 5 of 8 • Queued
  - button "Toggle files for Part 6"
  - text: InsuranceApp_part6.md Part 6 of 8 • Queued
  - button "Toggle files for Part 7"
  - text: InsuranceApp_part7.md Part 7 of 8 • Queued
  - button "Toggle files for Part 8"
  - text: InsuranceApp_part8.md Part 8 of 8 • Queued
- complementary:
  - text: Frames Filmstrip (2230)
  - button "1"
  - button "-100"
  - 'slider "Scrub Pages 1 .. 2230 (Current: Page 1218, Line 1078)"': "2229"
  - button "+100"
  - button "2230"
  - text: Pg
  - strong: "1218"
  - text: /2230 •
  - strong: L232+PD212 (PD2229)
  - textbox "Enter Page# (100), Line# (L631), Top PD# (PD589), or Anchor PD (L631+PD48)":
    - /placeholder: Pg#, L#, PD#
  - button "Jump to Page or Line"
  - button "Compact"
  - text: 1013 Capture Delays (≥45s) Jump → Pg 1218/2230 · L232+PD212 (PD2229) Center
  - checkbox "Select frame for group operations"
  - text: Pg 1205 · Ln 1078→1078 Pg 1205 PD2216 L232 +PD199 11:05:34 +6.8s L232+PD199 · PD2216 20 captured
  - button
  - button "▲"
  - text: 0px
  - button "▼"
  - button "View detailed event trace (key presses, DAG events) for this capture"
  - button "Delete frame"
  - checkbox "Select frame for group operations"
  - text: Pg 1206 · Ln 1078→1078 Pg 1206 PD2217 L232 +PD200 11:05:39 +5.3s L232+PD200 · PD2217 20 captured
  - button
  - button "▲"
  - text: 0px
  - button "▼"
  - button "View detailed event trace (key presses, DAG events) for this capture"
  - button "Delete frame"
  - checkbox "Select frame for group operations"
  - text: Pg 1207 · Ln 1078→1078 Pg 1207 PD2218 L232 +PD201 11:05:44 +4.8s L232+PD201 · PD2218 20 captured
  - button
  - button "▲"
  - text: 0px
  - button "▼"
  - button "View detailed event trace (key presses, DAG events) for this capture"
  - button "Delete frame"
  - checkbox "Select frame for group operations"
  - text: Pg 1208 · Ln 1078→1078 Pg 1208 PD2219 L232 +PD202 11:05:50 +6.0s L232+PD202 · PD2219 20 captured
  - button
  - button "▲"
  - text: 0px
  - button "▼"
  - button "View detailed event trace (key presses, DAG events) for this capture"
  - button "Delete frame"
  - checkbox "Select frame for group operations"
  - text: Pg 1209 · Ln 1078→1078 Pg 1209 PD2220 L232 +PD203 11:05:56 +6.0s L232+PD203 · PD2220 20 captured
  - button
  - button "▲"
  - text: 0px
  - button "▼"
  - button "View detailed event trace (key presses, DAG events) for this capture"
  - button "Delete frame"
  - checkbox "Select frame for group operations"
  - text: Pg 1210 · Ln 1078→1078 Pg 1210 PD2221 L232 +PD204 11:06:01 +5.4s L232+PD204 · PD2221 20 captured
  - button
  - button "▲"
  - text: 0px
  - button "▼"
  - button "View detailed event trace (key presses, DAG events) for this capture"
  - button "Delete frame"
  - checkbox "Select frame for group operations"
  - text: Pg 1211 · Ln 1078→1078 Pg 1211 PD2222 L232 +PD205 11:06:06 +4.2s L232+PD205 · PD2222 20 captured
  - button
  - button "▲"
  - text: 0px
  - button "▼"
  - button "View detailed event trace (key presses, DAG events) for this capture"
  - button "Delete frame"
  - checkbox "Select frame for group operations"
  - text: Pg 1212 · Ln 1078→1078 Pg 1212 PD2223 L232 +PD206 11:06:11 +5.1s L232+PD206 · PD2223 20 captured
  - button
  - button "▲"
  - text: 0px
  - button "▼"
  - button "View detailed event trace (key presses, DAG events) for this capture"
  - button "Delete frame"
  - checkbox "Select frame for group operations"
  - text: Pg 1213 · Ln 1078→1078 Pg 1213 PD2224 L232 +PD207 11:06:15 +3.9s L232+PD207 · PD2224 20 captured
  - button
  - button "▲"
  - text: 0px
  - button "▼"
  - button "View detailed event trace (key presses, DAG events) for this capture"
  - button "Delete frame"
  - checkbox "Select frame for group operations"
  - text: Pg 1214 · Ln 1078→1078 Pg 1214 PD2225 L232 +PD208 11:06:21 +5.9s L232+PD208 · PD2225 20 captured
  - button
  - button "▲"
  - text: 0px
  - button "▼"
  - button "View detailed event trace (key presses, DAG events) for this capture"
  - button "Delete frame"
  - checkbox "Select frame for group operations"
  - text: Pg 1215 · Ln 1078→1078 Pg 1215 PD2226 L232 +PD209 11:06:26 +5.6s L232+PD209 · PD2226 20 captured
  - button
  - button "▲"
  - text: 0px
  - button "▼"
  - button "View detailed event trace (key presses, DAG events) for this capture"
  - button "Delete frame"
  - checkbox "Select frame for group operations"
  - text: Pg 1216 · Ln 1078→1078 Pg 1216 PD2227 L232 +PD210 11:06:33 +6.4s L232+PD210 · PD2227 20 captured
  - button
  - button "▲"
  - text: 0px
  - button "▼"
  - button "View detailed event trace (key presses, DAG events) for this capture"
  - button "Delete frame"
  - checkbox "Select frame for group operations"
  - text: Pg 1217 · Ln 1078→1078 Pg 1217 PD2228 L232 +PD211 11:06:40 +7.8s L232+PD211 · PD2228 20 captured
  - button
  - button "▲"
  - text: 0px
  - button "▼"
  - button "View detailed event trace (key presses, DAG events) for this capture"
  - button "Delete frame"
  - checkbox "Select frame for group operations"
  - text: Pg 1218 · Ln 1078→1078 Pg 1218 PD2229 L232 +PD212 11:06:47 +7.0s L232+PD212 · PD2229 20 captured
  - button
  - button "▲"
  - text: 0px
  - button "▼"
  - button "View detailed event trace (key presses, DAG events) for this capture"
  - button "Delete frame"
- separator
- text: Pg 1218 · Ln 1078–1078
- button "Y-Bands"
- button "Zoom Out"
- text: 100%
- button "Zoom In"
- button "Rescan"
- img "frame_01078_01078_wrap1218_20261223_110647_972"
- separator
- text: OCR Lines (0)
- button "Frame (0)"
- button "Doc (17922)"
- button "Reproduced MD"
- button "● OCR 96% Diff (59) Fix 12%":
  - text: ● OCR 96%
  - img
  - text: Diff (59) Fix 12%
- button "Ref .md"
- text: Match 0.0% · CER 0.00%
- 'textbox "Filter by line # or text..."'
- button "All"
- button "Blank"
- button "Mismatches (0)"
- button "Pre-Fixed (57)"
- table:
  - rowgroup:
    - row "Line Crop Extracted Text Status / Actions":
      - columnheader "Line"
      - columnheader "Crop"
      - columnheader "Extracted Text"
      - columnheader "Status / Actions"
  - rowgroup
- 'button "TELEMETRY | STANDBY | Tracing: Node 1 | 498ms | 500 tok"':
  - text: "TELEMETRY | STANDBY | Tracing: Node 1 | 498ms | 500 tok"
  - button "Restore window"
  - button "Maximize directly to Full Window Dashboard"
```

# Test source

```ts
  152 |         part_file_name: 'InsuranceApp_part1.md',
  153 |         is_bundle_part: true,
  154 |         is_active: 1,
  155 |         status: 'active',
  156 |         frame_count: 2,
  157 |         line_count: 50,
  158 |         verified_lines: 50,
  159 |         total_lines: 50,
  160 |         target_total_lines: 100,
  161 |       },
  162 |       {
  163 |         id: 'proj_bundle_p2',
  164 |         name: 'InsuranceApp_part2.md',
  165 |         bundle_id: 'bundle_insurance_e2e',
  166 |         bundle_name: 'InsuranceApp',
  167 |         part_number: 2,
  168 |         total_parts: 2,
  169 |         part_file_name: 'InsuranceApp_part2.md',
  170 |         is_bundle_part: true,
  171 |         is_active: 0,
  172 |         status: 'pending',
  173 |         frame_count: 1,
  174 |         line_count: 25,
  175 |         verified_lines: 25,
  176 |         total_lines: 25,
  177 |         target_total_lines: 100,
  178 |       },
  179 |     ];
  180 | 
  181 |     const mockMultipart = {
  182 |       auto_chain_enabled: true,
  183 |       is_multipart: true,
  184 |       bundle_id: 'bundle_insurance_e2e',
  185 |       base_prefix: 'InsuranceApp',
  186 |       current_part: 1,
  187 |       total_parts: 2,
  188 |       active_file_name: 'InsuranceApp_part1.md',
  189 |       available_parts: [1, 2],
  190 |       predetermined_parts: [
  191 |         { file_name: 'InsuranceApp_part1.md', part_number: 1, total_parts: 2, status: 'scanning', files_in_part: 2, declared_lines: 100 },
  192 |         { file_name: 'InsuranceApp_part2.md', part_number: 2, total_parts: 2, status: 'completed', files_in_part: 2, declared_lines: 100 },
  193 |       ],
  194 |     };
  195 | 
  196 |     await page.routeWebSocket('**/ws', (ws) => {
  197 |       ws.onMessage(() => {});
  198 |     });
  199 | 
  200 |     await page.route('**/api/projects', async (route) => {
  201 |       await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(mockProjects) });
  202 |     });
  203 |     await page.route('**/api/dag/multipart/status', async (route) => {
  204 |       await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ status: 'ok', multipart_state: mockMultipart }) });
  205 |     });
  206 |     await page.route('**/api/device/alignment', async (route) => {
  207 |       await route.fulfill({
  208 |         status: 200,
  209 |         contentType: 'application/json',
  210 |         body: JSON.stringify({ status: 'aligned', is_aligned: true, file_name: 'InsuranceApp_part1.md', part_number: 1, total_parts: 2, is_multipart: true }),
  211 |       });
  212 |     });
  213 |     await page.route('**/api/dag/status', async (route) => {
  214 |       await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ capture_loop_running: false, running: false, nodes: {}, groups: {} }) });
  215 |     });
  216 |     await page.route('**/api/telemetry', async (route) => {
  217 |       await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ phase: 'STANDBY', capture_loop_running: false }) });
  218 |     });
  219 |     await page.route('**/api/dag/multipart/activate-part', async (route) => {
  220 |       const body = route.request().postDataJSON();
  221 |       activatePayloads.push(body);
  222 |       const pn = Number(body?.part_number || 2);
  223 |       const activeP = mockProjects.find((p) => p.part_number === pn) || mockProjects[1];
  224 |       await route.fulfill({
  225 |         status: 200,
  226 |         contentType: 'application/json',
  227 |         body: JSON.stringify({
  228 |           status: 'success',
  229 |           project: { ...activeP, is_active: 1 },
  230 |           projects: mockProjects.map((p) => ({ ...p, is_active: p.part_number === pn ? 1 : 0 })),
  231 |           frames: [],
  232 |           document: { total_lines: activeP.total_lines, issue_count: 0, min_line: 1, max_line: activeP.total_lines, lines: [] },
  233 |           multipart_state: { ...mockMultipart, current_part: pn, active_file_name: activeP.part_file_name },
  234 |           part_number: pn,
  235 |           device_switch_queued: false,
  236 |         }),
  237 |       });
  238 |     });
  239 | 
  240 |     await page.goto('/', { waitUntil: 'domcontentloaded' });
  241 | 
  242 |     const collapsedRail = page.getByTestId('projects-collapsed-rail');
  243 |     if (await collapsedRail.isVisible().catch(() => false)) {
  244 |       await collapsedRail.click();
  245 |     }
  246 | 
  247 |     // Switch to OCR Line Inspector mode
  248 |     await page.getByRole('tab', { name: /OCR Line Inspector/i }).click();
  249 | 
  250 |     // Click Part 2 chip in the left sidebar strip
  251 |     const part2Chip = page.getByTestId('strip-part-chip-2');
> 252 |     await expect(part2Chip).toBeVisible({ timeout: 10000 });
      |                             ^ Error: expect(locator).toBeVisible() failed
  253 |     await part2Chip.locator('span').last().click();
  254 | 
  255 |     await expect.poll(() => activatePayloads.length, { timeout: 5000 }).toBeGreaterThanOrEqual(1);
  256 |     expect(activatePayloads[0].part_number).toBe(2);
  257 |     expect(activatePayloads[0].switch_device_file).toBe(false);
  258 |     await expect(page.getByTestId('vite-failover-banner')).toHaveCount(0);
  259 |     await expect(page.getByTestId('backend-unreachable-banner')).toHaveCount(0);
  260 |   });
  261 | });
  262 | 
```