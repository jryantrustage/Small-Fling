# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: web-ui.spec.ts >> Web UI Automation & Screen Capture Suite >> should verify DAG 4 local OCR text extraction and DAG 6 tracked arrow down count alignment
- Location: e2e\web-ui.spec.ts:123:3

# Error details

```
Error: expect(received).toBeTruthy()

Received: false
```

# Page snapshot

```yaml
- generic [ref=e3]:
  - banner [ref=e4]:
    - generic [ref=e5]:
      - heading "Small-Fling" [level=1] [ref=e8]
      - button "Pixel 8 (1078L) DEDICATED" [ref=e10] [cursor=pointer]:
        - generic [ref=e14]: Pixel 8
        - generic [ref=e15]: (1078L)
        - 'generic "Dedicated Device Mode: Auto-fallback to other devices is disabled" [ref=e16]': DEDICATED
    - tablist "Workspace Modes" [ref=e20]:
      - tab "1. Capture & DAG Flow" [selected] [ref=e21] [cursor=pointer]
      - button "● 2230f" [ref=e23] [cursor=pointer]:
        - generic [ref=e24]: ●
        - generic [ref=e27]: 2230f
      - tab "2. OCR Line Inspector" [ref=e28] [cursor=pointer]
      - button "●" [ref=e30] [cursor=pointer]
      - tab "3. Analyzer & Sandbox IDE" [ref=e34] [cursor=pointer]
    - generic [ref=e36]:
      - button "P10 · HUD" [ref=e38] [cursor=pointer]
      - generic "Switch between Headless Speed and Live Monitor" [ref=e43]:
        - button "Headless" [ref=e44] [cursor=pointer]
        - button "Live" [ref=e46] [cursor=pointer]
      - generic "Click to toggle telemetry & event drawer" [ref=e48] [cursor=pointer]:
        - generic [ref=e49]: Ln 17922
        - generic [ref=e50]: /
        - generic [ref=e51]: "242"
        - generic [ref=e52]: ·
        - generic [ref=e53]: 100%
      - button "Run Pipeline" [ref=e54] [cursor=pointer]
      - button "Settings" [ref=e56] [cursor=pointer]
  - generic [ref=e60]:
    - generic [ref=e61]:
      - generic "Filter visible DAG groups or view full pipeline" [ref=e62]:
        - button "All" [ref=e63] [cursor=pointer]
        - button "G1" [ref=e64] [cursor=pointer]
        - button "G2" [ref=e65] [cursor=pointer]
        - button "G3" [ref=e66] [cursor=pointer]
        - button "G4" [ref=e67] [cursor=pointer]
        - button "R" [ref=e68] [cursor=pointer]
        - button "G5" [ref=e69] [cursor=pointer]
      - generic [ref=e70]:
        - generic [ref=e71]:
          - generic [ref=e72]:
            - generic [ref=e74]: G1 · Bundle & Map
            - button "Configure dynamic SQL parameters for G1 · Bundle & Map" [ref=e75] [cursor=pointer]
            - button "Run all nodes in G1 · Bundle & Map" [ref=e77] [cursor=pointer]
          - generic [ref=e80]:
            - button "1. Detect Bundle (READY)" [ref=e81] [cursor=pointer]:
              - generic [ref=e82]: "1"
              - generic [ref=e83]: Detect Bundle
            - button "Connector [markdown_file_change ➔ part_metadata_scan] LINKED. Click to sever." [ref=e85] [cursor=pointer]
            - button "2. Image Capture (READY)" [ref=e88] [cursor=pointer]:
              - generic [ref=e89]: "2"
              - generic [ref=e90]: Image Capture
            - button "Connector [part_metadata_scan ➔ map_position_verify] LINKED. Click to sever." [ref=e92] [cursor=pointer]
            - button "3. Gutter Alignment (READY)" [ref=e95] [cursor=pointer]:
              - generic [ref=e96]: "3"
              - generic [ref=e97]: Gutter Align
            - button "Connector [map_position_verify ➔ part_directory_structure] LINKED. Click to sever." [ref=e99] [cursor=pointer]
            - button "4. Map Structure (READY)" [ref=e102] [cursor=pointer]:
              - generic [ref=e103]: "4"
              - generic [ref=e104]: Map Structure
            - button "Connector [part_directory_structure ➔ part_codescan_index] LINKED. Click to sever." [ref=e106] [cursor=pointer]
            - button "5. Verify File Type (READY)" [ref=e109] [cursor=pointer]:
              - generic [ref=e110]: "5"
              - generic [ref=e111]: Verify File Type
        - button "● G1→G2" [ref=e114] [cursor=pointer]:
          - generic [ref=e115]: ●
          - generic [ref=e116]: G1→G2
        - generic [ref=e117]:
          - generic [ref=e118]:
            - generic [ref=e120]: G2 · Init
            - button "Configure dynamic SQL parameters for G2 · Init" [ref=e121] [cursor=pointer]
            - button "Run all nodes in G2 · Init" [ref=e123] [cursor=pointer]
          - generic [ref=e126]:
            - button "1. Calibrate EOF (CALIBRATED)" [ref=e127] [cursor=pointer]:
              - generic [ref=e128]: "1"
              - generic [ref=e129]: Calibrate EOF
            - button "Connector [init_end ➔ reset_home] LINKED. Click to sever." [ref=e131] [cursor=pointer]
            - button "2. Flip to Home (VERIFIED)" [ref=e134] [cursor=pointer]:
              - generic [ref=e135]: "2"
              - generic [ref=e136]: Flip Home
        - button "● G2→G3" [ref=e139] [cursor=pointer]:
          - generic [ref=e140]: ●
          - generic [ref=e141]: G2→G3
        - generic [ref=e142]:
          - generic [ref=e143]:
            - generic [ref=e145]: G3 · Capture & Align
            - 'generic "Decoupled Burst Capture active: captures all 0-gap PNGs fast (~1.5s/pg) before G4 parallel OCR" [ref=e146]': FAST BURST
            - generic "Last captured frame ended at Line 17,922 • Next capture starts at Line 17,923 on top" [ref=e147]: Ln 17,923
            - button "Configure dynamic SQL parameters for G3 · Capture & Align" [ref=e148] [cursor=pointer]
            - button "Auto-Resume G3 Fast Capture at Line 17,923" [ref=e150] [cursor=pointer]
          - generic [ref=e153]:
            - button "1. Image Capture (READY)" [ref=e154] [cursor=pointer]:
              - generic [ref=e155]: "1"
              - generic [ref=e156]: Image Capture
            - button "Connector [frame_acquire ➔ part_gutter_align] LINKED. Click to sever." [ref=e158] [cursor=pointer]
            - button "2. Gutter Alignment (READY)" [ref=e161] [cursor=pointer]:
              - generic [ref=e162]: "2"
              - generic [ref=e163]: Gutter Align
            - button "Connector [part_gutter_align ➔ part_wrap_align] LINKED. Click to sever." [ref=e165] [cursor=pointer]
            - button "3. Word-Wrap Alignment (READY)" [ref=e168] [cursor=pointer]:
              - generic [ref=e169]: "3"
              - generic [ref=e170]: Wrap Align
            - button "Connector [part_wrap_align ➔ arrow_down] LINKED. Click to sever." [ref=e172] [cursor=pointer]
            - button "4. Flip Page (READY)" [ref=e175] [cursor=pointer]:
              - generic [ref=e176]: "4"
              - generic [ref=e177]: Flip Page
            - button "Connector [arrow_down ➔ verification_trigger] LINKED. Click to sever." [ref=e179] [cursor=pointer]
            - button "5. Verify Gate (FIRED)" [ref=e182] [cursor=pointer]:
              - generic [ref=e183]: "5"
              - generic [ref=e184]: 0-Gap Gate
        - button "● G3→G4" [ref=e187] [cursor=pointer]:
          - generic [ref=e188]: ●
          - generic [ref=e189]: G3→G4
        - generic [ref=e190]:
          - generic [ref=e191]:
            - generic [ref=e193]: G4 · OCR & Reproduce
            - button "Configure dynamic SQL parameters for G4 · OCR & Reproduce" [ref=e194] [cursor=pointer]
            - button "Run all nodes in G4 · OCR & Reproduce" [ref=e196] [cursor=pointer]
          - generic [ref=e199]:
            - button "1. OCR Scan (READY)" [ref=e200] [cursor=pointer]:
              - generic [ref=e201]: "1"
              - generic [ref=e202]: OCR Scan
            - button "Connector [batch_frames_ocr ➔ local_ai_ocr] LINKED. Click to sever." [ref=e204] [cursor=pointer]
            - button "2. AI OCR (FAILED)" [ref=e207] [cursor=pointer]:
              - generic [ref=e208]: "2"
              - generic [ref=e209]: AI OCR
            - button "Connector [local_ai_ocr ➔ frame_ocr] LINKED. Click to sever." [ref=e212] [cursor=pointer]
            - button "3. Verify Position (READY)" [ref=e215] [cursor=pointer]:
              - generic [ref=e216]: "3"
              - generic [ref=e217]: Verify Pos
            - button "Connector [frame_ocr ➔ file_marker_detect] LINKED. Click to sever." [ref=e219] [cursor=pointer]
            - button "4. Verify File Type (READY)" [ref=e222] [cursor=pointer]:
              - generic [ref=e223]: "4"
              - generic [ref=e224]: Verify File Type
            - button "Connector [file_marker_detect ➔ document_assemble] LINKED. Click to sever." [ref=e226] [cursor=pointer]
            - button "5. Stitch / Reproduce (COMPLETE)" [ref=e229] [cursor=pointer]:
              - generic [ref=e230]: "5"
              - generic [ref=e231]: Stitch / Repro
        - button "● G3→R" [ref=e234] [cursor=pointer]:
          - generic [ref=e235]: ●
          - generic [ref=e236]: G3→R
        - generic [ref=e237]:
          - generic [ref=e238]:
            - generic [ref=e240]: Recovery Detour
            - generic "Auto-triggers when line-number or content tracking is lost" [ref=e241]: 2992 SAFE
            - button "Configure dynamic SQL parameters for R · Recovery Detour" [ref=e242] [cursor=pointer]
            - button "Run Auth & Surface Recovery Detour (R)" [ref=e244] [cursor=pointer]
          - button "Auth & Surface Recovery (ARMED)" [ref=e248] [cursor=pointer]:
            - generic [ref=e249]: R
            - generic [ref=e250]: Recovery
        - generic [ref=e259]:
          - button "● G4→G5" [ref=e260] [cursor=pointer]:
            - generic [ref=e261]: ●
            - generic [ref=e262]: G4→G5
          - button "Δ59" [ref=e263] [cursor=pointer]
        - generic [ref=e264]:
          - generic [ref=e265]:
            - generic [ref=e267]: G5 · Analyzer
            - generic [ref=e268]:
              - generic [ref=e269]: 96%
              - generic [ref=e270]: →12%
              - button "Δ59" [ref=e271] [cursor=pointer]
            - button "Configure dynamic SQL parameters for G5 · Analyzer" [ref=e278] [cursor=pointer]
            - button "Run all nodes in G5 · Analyzer" [ref=e280] [cursor=pointer]
          - generic [ref=e283]:
            - button "1. Parse VFS (PARSED)" [ref=e284] [cursor=pointer]:
              - generic [ref=e285]: "1"
              - generic [ref=e286]: Parse VFS
            - button "Connector [markdown_tag_parser ➔ ast_compiler_validator] LINKED. Click to sever." [ref=e288] [cursor=pointer]
            - button "2. Verify AST (VALIDATED)" [ref=e291] [cursor=pointer]:
              - generic [ref=e292]: "2"
              - generic [ref=e293]: Verify AST
            - button "Connector [ast_compiler_validator ➔ sandbox_ide] LINKED. Click to sever." [ref=e295] [cursor=pointer]
            - button "3. Sandbox IDE (READY)" [ref=e298] [cursor=pointer]:
              - generic [ref=e299]: "3"
              - generic [ref=e300]: Sandbox IDE
      - button "Collapse DAG ribbon" [ref=e302] [cursor=pointer]
    - generic [ref=e305]:
      - generic [ref=e306]:
        - generic [ref=e307]:
          - generic [ref=e308]: PHASE II COMPLETE — 100% EOF
          - generic [ref=e312]: 17,922 lines • 0 frames
        - generic [ref=e313]:
          - generic [ref=e314]: "PHASE III:"
          - generic [ref=e315]: 1. VFS & Attrs
          - generic [ref=e316]: →
          - generic [ref=e317]: 2. Pattern Fix (57)
          - generic [ref=e318]: →
          - generic [ref=e319]: 3. Compile Heal
      - generic [ref=e320]:
        - button "Re-Run Phase III" [ref=e321] [cursor=pointer]
        - button "MD ↔ VFS Bridge" [ref=e326] [cursor=pointer]
        - button "OCR Diff & Scores" [ref=e333] [cursor=pointer]
  - generic [ref=e340]:
    - complementary "Click to expand Projects & Multi-Part Bundles Left Sidebar" [ref=e341] [cursor=pointer]:
      - button "Expand Projects Left Sidebar" [ref=e342]
      - generic [ref=e345]:
        - button "8/8" [ref=e346]
        - button "1P" [ref=e350]
        - button "7/8" [ref=e354]
      - generic [ref=e358]:
        - generic [ref=e359]: PROJECTS (16)
        - generic [ref=e360]: 8/8 PARTS • 6,727 IMGS • 100,364/101,449 LNS
    - generic [ref=e366]:
      - complementary [ref=e367]:
        - generic [ref=e368]:
          - generic [ref=e369]:
            - checkbox "Select or deselect all frames" [ref=e370] [cursor=pointer]
            - generic [ref=e371]: Captured Frames (2230)
          - generic [ref=e372]:
            - button "Minimize Captured Frames Feed" [ref=e373] [cursor=pointer]
            - button "Maximize Captured Frames Feed" [ref=e375] [cursor=pointer]
            - button "Close Captured Frames Feed" [ref=e381] [cursor=pointer]
        - generic [ref=e385]:
          - button "Rescan All Frames" [ref=e386] [cursor=pointer]
          - 'button "Headless: OFF" [ref=e392] [cursor=pointer]'
          - button "Summary (100% ✔)" [ref=e397] [cursor=pointer]
          - button "Report" [ref=e401] [cursor=pointer]
        - generic [ref=e406]:
          - generic [ref=e407]:
            - generic [ref=e408]:
              - button "1" [ref=e409] [cursor=pointer]
              - button "-100" [ref=e414] [cursor=pointer]
              - 'slider "Scrub Pages 1 .. 2230 (Current: Page 1217, Line 1078)" [ref=e415] [cursor=pointer]': "2228"
              - button "+100" [ref=e416] [cursor=pointer]
              - button "2230" [ref=e417] [cursor=pointer]
            - generic [ref=e422]:
              - generic "Hold Shift+Wheel or Alt+Wheel for 12x turbo scroll" [ref=e423]:
                - text: Pg
                - strong [ref=e424]: "1217"
                - text: /2230 •
                - strong [ref=e425]: L232+PD211 (PD2228)
              - generic [ref=e426]:
                - textbox "Enter Page# (100), Line# (L631), Top PD# (PD589), or Anchor PD (L631+PD48)" [ref=e427]:
                  - /placeholder: Pg#, L#, PD#
                - button "Jump to Page or Line" [ref=e428] [cursor=pointer]
              - button "Compact" [ref=e432] [cursor=pointer]
            - generic "Click to cycle through frames with >= 45s capture delays/gaps" [ref=e435] [cursor=pointer]:
              - generic [ref=e436]: 1013 Capture Delays (≥45s)
              - generic [ref=e441]: Jump →
            - generic "Click to center the currently selected frame in the Captured Frames list" [ref=e442] [cursor=pointer]:
              - generic [ref=e443]: Pg 1218/2230 · L232+PD212 (PD2229)
              - generic [ref=e444]: Center
          - generic [ref=e446]:
            - generic "Captured 12/23/2026, 11:05:34 AM (+6.8s after previous frame) • 0-Gutter Wrap L232+PD199 (Top PD2216, ~348K/1.04M (33%)) • Click to select • Double-click to inspect in OCR Inspector" [ref=e448] [cursor=pointer]:
              - generic [ref=e449]:
                - checkbox "Select frame for group operations" [ref=e450]
                - img "frame_01078_01078_wrap1205_20261223_110534_457" [ref=e451]
                - generic [ref=e452]: Pg 1205
                - generic:
                  - generic: PD2216
                  - generic: L232
                  - generic: +PD199
                - generic "Captured 12/23/2026, 11:05:34 AM (+6.8s after previous frame) • 0-Gutter Wrap L232+PD199 (Top PD2216, ~348K/1.04M (33%))": 11:05:34
                - generic "Captured 12/23/2026, 11:05:34 AM (+6.8s after previous frame) • 0-Gutter Wrap L232+PD199 (Top PD2216, ~348K/1.04M (33%))": +6.8s
              - generic [ref=e453]:
                - generic [ref=e454]:
                  - generic "Zero-gutter wrap of Line 232 · +199 PD past L232 · Top PD2216 · ~348K/1.04M (33%)" [ref=e455]: L232+PD199 · PD2216
                  - generic "20 down-arrow key presses to reach page" [ref=e456]: "20"
                - generic [ref=e459]:
                  - generic "captured" [ref=e461]
                  - button [ref=e462]
                - generic [ref=e466]:
                  - generic "Nudge offset (px)" [ref=e467]:
                    - button "▲" [ref=e471]
                    - generic [ref=e472]: 0px
                    - button "▼" [ref=e473]
                  - button "View detailed event trace (key presses, DAG events) for this capture" [ref=e474]
                  - button "Delete frame" [ref=e478]
            - generic "Captured 12/23/2026, 11:05:39 AM (+5.3s after previous frame) • 0-Gutter Wrap L232+PD200 (Top PD2217, ~350K/1.04M (34%)) • Click to select • Double-click to inspect in OCR Inspector" [ref=e483] [cursor=pointer]:
              - generic [ref=e484]:
                - checkbox "Select frame for group operations" [ref=e485]
                - img "frame_01078_01078_wrap1206_20261223_110539_741" [ref=e486]
                - generic [ref=e487]: Pg 1206
                - generic:
                  - generic: PD2217
                  - generic: L232
                  - generic: +PD200
                - generic "Captured 12/23/2026, 11:05:39 AM (+5.3s after previous frame) • 0-Gutter Wrap L232+PD200 (Top PD2217, ~350K/1.04M (34%))": 11:05:39
                - generic "Captured 12/23/2026, 11:05:39 AM (+5.3s after previous frame) • 0-Gutter Wrap L232+PD200 (Top PD2217, ~350K/1.04M (34%))": +5.3s
              - generic [ref=e488]:
                - generic [ref=e489]:
                  - generic "Zero-gutter wrap of Line 232 · +200 PD past L232 · Top PD2217 · ~350K/1.04M (34%)" [ref=e490]: L232+PD200 · PD2217
                  - generic "20 down-arrow key presses to reach page" [ref=e491]: "20"
                - generic [ref=e494]:
                  - generic "captured" [ref=e496]
                  - button [ref=e497]
                - generic [ref=e501]:
                  - generic "Nudge offset (px)" [ref=e502]:
                    - button "▲" [ref=e506]
                    - generic [ref=e507]: 0px
                    - button "▼" [ref=e508]
                  - button "View detailed event trace (key presses, DAG events) for this capture" [ref=e509]
                  - button "Delete frame" [ref=e513]
            - generic "Captured 12/23/2026, 11:05:44 AM (+4.8s after previous frame) • 0-Gutter Wrap L232+PD201 (Top PD2218, ~352K/1.04M (34%)) • Click to select • Double-click to inspect in OCR Inspector" [ref=e518] [cursor=pointer]:
              - generic [ref=e519]:
                - checkbox "Select frame for group operations" [ref=e520]
                - img "frame_01078_01078_wrap1207_20261223_110544_587" [ref=e521]
                - generic [ref=e522]: Pg 1207
                - generic:
                  - generic: PD2218
                  - generic: L232
                  - generic: +PD201
                - generic "Captured 12/23/2026, 11:05:44 AM (+4.8s after previous frame) • 0-Gutter Wrap L232+PD201 (Top PD2218, ~352K/1.04M (34%))": 11:05:44
                - generic "Captured 12/23/2026, 11:05:44 AM (+4.8s after previous frame) • 0-Gutter Wrap L232+PD201 (Top PD2218, ~352K/1.04M (34%))": +4.8s
              - generic [ref=e523]:
                - generic [ref=e524]:
                  - generic "Zero-gutter wrap of Line 232 · +201 PD past L232 · Top PD2218 · ~352K/1.04M (34%)" [ref=e525]: L232+PD201 · PD2218
                  - generic "20 down-arrow key presses to reach page" [ref=e526]: "20"
                - generic [ref=e529]:
                  - generic "captured" [ref=e531]
                  - button [ref=e532]
                - generic [ref=e536]:
                  - generic "Nudge offset (px)" [ref=e537]:
                    - button "▲" [ref=e541]
                    - generic [ref=e542]: 0px
                    - button "▼" [ref=e543]
                  - button "View detailed event trace (key presses, DAG events) for this capture" [ref=e544]
                  - button "Delete frame" [ref=e548]
            - generic "Captured 12/23/2026, 11:05:50 AM (+6.0s after previous frame) • 0-Gutter Wrap L232+PD202 (Top PD2219, ~354K/1.04M (34%)) • Click to select • Double-click to inspect in OCR Inspector" [ref=e553] [cursor=pointer]:
              - generic [ref=e554]:
                - checkbox "Select frame for group operations" [ref=e555]
                - img "frame_01078_01078_wrap1208_20261223_110550_566" [ref=e556]
                - generic [ref=e557]: Pg 1208
                - generic:
                  - generic: PD2219
                  - generic: L232
                  - generic: +PD202
                - generic "Captured 12/23/2026, 11:05:50 AM (+6.0s after previous frame) • 0-Gutter Wrap L232+PD202 (Top PD2219, ~354K/1.04M (34%))": 11:05:50
                - generic "Captured 12/23/2026, 11:05:50 AM (+6.0s after previous frame) • 0-Gutter Wrap L232+PD202 (Top PD2219, ~354K/1.04M (34%))": +6.0s
              - generic [ref=e558]:
                - generic [ref=e559]:
                  - generic "Zero-gutter wrap of Line 232 · +202 PD past L232 · Top PD2219 · ~354K/1.04M (34%)" [ref=e560]: L232+PD202 · PD2219
                  - generic "20 down-arrow key presses to reach page" [ref=e561]: "20"
                - generic [ref=e564]:
                  - generic "captured" [ref=e566]
                  - button [ref=e567]
                - generic [ref=e571]:
                  - generic "Nudge offset (px)" [ref=e572]:
                    - button "▲" [ref=e576]
                    - generic [ref=e577]: 0px
                    - button "▼" [ref=e578]
                  - button "View detailed event trace (key presses, DAG events) for this capture" [ref=e579]
                  - button "Delete frame" [ref=e583]
            - generic "Captured 12/23/2026, 11:05:56 AM (+6.0s after previous frame) • 0-Gutter Wrap L232+PD203 (Top PD2220, ~355K/1.04M (34%)) • Click to select • Double-click to inspect in OCR Inspector" [ref=e588] [cursor=pointer]:
              - generic [ref=e589]:
                - checkbox "Select frame for group operations" [ref=e590]
                - img "frame_01078_01078_wrap1209_20261223_110556_565" [ref=e591]
                - generic [ref=e592]: Pg 1209
                - generic:
                  - generic: PD2220
                  - generic: L232
                  - generic: +PD203
                - generic "Captured 12/23/2026, 11:05:56 AM (+6.0s after previous frame) • 0-Gutter Wrap L232+PD203 (Top PD2220, ~355K/1.04M (34%))": 11:05:56
                - generic "Captured 12/23/2026, 11:05:56 AM (+6.0s after previous frame) • 0-Gutter Wrap L232+PD203 (Top PD2220, ~355K/1.04M (34%))": +6.0s
              - generic [ref=e593]:
                - generic [ref=e594]:
                  - generic "Zero-gutter wrap of Line 232 · +203 PD past L232 · Top PD2220 · ~355K/1.04M (34%)" [ref=e595]: L232+PD203 · PD2220
                  - generic "20 down-arrow key presses to reach page" [ref=e596]: "20"
                - generic [ref=e599]:
                  - generic "captured" [ref=e601]
                  - button [ref=e602]
                - generic [ref=e606]:
                  - generic "Nudge offset (px)" [ref=e607]:
                    - button "▲" [ref=e611]
                    - generic [ref=e612]: 0px
                    - button "▼" [ref=e613]
                  - button "View detailed event trace (key presses, DAG events) for this capture" [ref=e614]
                  - button "Delete frame" [ref=e618]
            - generic "Captured 12/23/2026, 11:06:01 AM (+5.4s after previous frame) • 0-Gutter Wrap L232+PD204 (Top PD2221, ~357K/1.04M (34%)) • Click to select • Double-click to inspect in OCR Inspector" [ref=e623] [cursor=pointer]:
              - generic [ref=e624]:
                - checkbox "Select frame for group operations" [ref=e625]
                - img "frame_01078_01078_wrap1210_20261223_110601_929" [ref=e626]
                - generic [ref=e627]: Pg 1210
                - generic:
                  - generic: PD2221
                  - generic: L232
                  - generic: +PD204
                - generic "Captured 12/23/2026, 11:06:01 AM (+5.4s after previous frame) • 0-Gutter Wrap L232+PD204 (Top PD2221, ~357K/1.04M (34%))": 11:06:01
                - generic "Captured 12/23/2026, 11:06:01 AM (+5.4s after previous frame) • 0-Gutter Wrap L232+PD204 (Top PD2221, ~357K/1.04M (34%))": +5.4s
              - generic [ref=e628]:
                - generic [ref=e629]:
                  - generic "Zero-gutter wrap of Line 232 · +204 PD past L232 · Top PD2221 · ~357K/1.04M (34%)" [ref=e630]: L232+PD204 · PD2221
                  - generic "20 down-arrow key presses to reach page" [ref=e631]: "20"
                - generic [ref=e634]:
                  - generic "captured" [ref=e636]
                  - button [ref=e637]
                - generic [ref=e641]:
                  - generic "Nudge offset (px)" [ref=e642]:
                    - button "▲" [ref=e646]
                    - generic [ref=e647]: 0px
                    - button "▼" [ref=e648]
                  - button "View detailed event trace (key presses, DAG events) for this capture" [ref=e649]
                  - button "Delete frame" [ref=e653]
            - generic "Captured 12/23/2026, 11:06:06 AM (+4.2s after previous frame) • 0-Gutter Wrap L232+PD205 (Top PD2222, ~359K/1.04M (34%)) • Click to select • Double-click to inspect in OCR Inspector" [ref=e658] [cursor=pointer]:
              - generic [ref=e659]:
                - checkbox "Select frame for group operations" [ref=e660]
                - img "frame_01078_01078_wrap1211_20261223_110606_156" [ref=e661]
                - generic [ref=e662]: Pg 1211
                - generic:
                  - generic: PD2222
                  - generic: L232
                  - generic: +PD205
                - generic "Captured 12/23/2026, 11:06:06 AM (+4.2s after previous frame) • 0-Gutter Wrap L232+PD205 (Top PD2222, ~359K/1.04M (34%))": 11:06:06
                - generic "Captured 12/23/2026, 11:06:06 AM (+4.2s after previous frame) • 0-Gutter Wrap L232+PD205 (Top PD2222, ~359K/1.04M (34%))": +4.2s
              - generic [ref=e663]:
                - generic [ref=e664]:
                  - generic "Zero-gutter wrap of Line 232 · +205 PD past L232 · Top PD2222 · ~359K/1.04M (34%)" [ref=e665]: L232+PD205 · PD2222
                  - generic "20 down-arrow key presses to reach page" [ref=e666]: "20"
                - generic [ref=e669]:
                  - generic "captured" [ref=e671]
                  - button [ref=e672]
                - generic [ref=e676]:
                  - generic "Nudge offset (px)" [ref=e677]:
                    - button "▲" [ref=e681]
                    - generic [ref=e682]: 0px
                    - button "▼" [ref=e683]
                  - button "View detailed event trace (key presses, DAG events) for this capture" [ref=e684]
                  - button "Delete frame" [ref=e688]
            - generic "Captured 12/23/2026, 11:06:11 AM (+5.1s after previous frame) • 0-Gutter Wrap L232+PD206 (Top PD2223, ~361K/1.04M (35%)) • Click to select • Double-click to inspect in OCR Inspector" [ref=e693] [cursor=pointer]:
              - generic [ref=e694]:
                - checkbox "Select frame for group operations" [ref=e695]
                - img "frame_01078_01078_wrap1212_20261223_110611_275" [ref=e696]
                - generic [ref=e697]: Pg 1212
                - generic:
                  - generic: PD2223
                  - generic: L232
                  - generic: +PD206
                - generic "Captured 12/23/2026, 11:06:11 AM (+5.1s after previous frame) • 0-Gutter Wrap L232+PD206 (Top PD2223, ~361K/1.04M (35%))": 11:06:11
                - generic "Captured 12/23/2026, 11:06:11 AM (+5.1s after previous frame) • 0-Gutter Wrap L232+PD206 (Top PD2223, ~361K/1.04M (35%))": +5.1s
              - generic [ref=e698]:
                - generic [ref=e699]:
                  - generic "Zero-gutter wrap of Line 232 · +206 PD past L232 · Top PD2223 · ~361K/1.04M (35%)" [ref=e700]: L232+PD206 · PD2223
                  - generic "20 down-arrow key presses to reach page" [ref=e701]: "20"
                - generic [ref=e704]:
                  - generic "captured" [ref=e706]
                  - button [ref=e707]
                - generic [ref=e711]:
                  - generic "Nudge offset (px)" [ref=e712]:
                    - button "▲" [ref=e716]
                    - generic [ref=e717]: 0px
                    - button "▼" [ref=e718]
                  - button "View detailed event trace (key presses, DAG events) for this capture" [ref=e719]
                  - button "Delete frame" [ref=e723]
            - generic "Captured 12/23/2026, 11:06:15 AM (+3.9s after previous frame) • 0-Gutter Wrap L232+PD207 (Top PD2224, ~362K/1.04M (35%)) • Click to select • Double-click to inspect in OCR Inspector" [ref=e728] [cursor=pointer]:
              - generic [ref=e729]:
                - checkbox "Select frame for group operations" [ref=e730]
                - img "frame_01078_01078_wrap1213_20261223_110615_224" [ref=e731]
                - generic [ref=e732]: Pg 1213
                - generic:
                  - generic: PD2224
                  - generic: L232
                  - generic: +PD207
                - generic "Captured 12/23/2026, 11:06:15 AM (+3.9s after previous frame) • 0-Gutter Wrap L232+PD207 (Top PD2224, ~362K/1.04M (35%))": 11:06:15
                - generic "Captured 12/23/2026, 11:06:15 AM (+3.9s after previous frame) • 0-Gutter Wrap L232+PD207 (Top PD2224, ~362K/1.04M (35%))": +3.9s
              - generic [ref=e733]:
                - generic [ref=e734]:
                  - generic "Zero-gutter wrap of Line 232 · +207 PD past L232 · Top PD2224 · ~362K/1.04M (35%)" [ref=e735]: L232+PD207 · PD2224
                  - generic "20 down-arrow key presses to reach page" [ref=e736]: "20"
                - generic [ref=e739]:
                  - generic "captured" [ref=e741]
                  - button [ref=e742]
                - generic [ref=e746]:
                  - generic "Nudge offset (px)" [ref=e747]:
                    - button "▲" [ref=e751]
                    - generic [ref=e752]: 0px
                    - button "▼" [ref=e753]
                  - button "View detailed event trace (key presses, DAG events) for this capture" [ref=e754]
                  - button "Delete frame" [ref=e758]
            - generic "Captured 12/23/2026, 11:06:21 AM (+5.9s after previous frame) • 0-Gutter Wrap L232+PD208 (Top PD2225, ~364K/1.04M (35%)) • Click to select • Double-click to inspect in OCR Inspector" [ref=e763] [cursor=pointer]:
              - generic [ref=e764]:
                - checkbox "Select frame for group operations" [ref=e765]
                - img "frame_01078_01078_wrap1214_20261223_110621_145" [ref=e766]
                - generic [ref=e767]: Pg 1214
                - generic:
                  - generic: PD2225
                  - generic: L232
                  - generic: +PD208
                - generic "Captured 12/23/2026, 11:06:21 AM (+5.9s after previous frame) • 0-Gutter Wrap L232+PD208 (Top PD2225, ~364K/1.04M (35%))": 11:06:21
                - generic "Captured 12/23/2026, 11:06:21 AM (+5.9s after previous frame) • 0-Gutter Wrap L232+PD208 (Top PD2225, ~364K/1.04M (35%))": +5.9s
              - generic [ref=e768]:
                - generic [ref=e769]:
                  - generic "Zero-gutter wrap of Line 232 · +208 PD past L232 · Top PD2225 · ~364K/1.04M (35%)" [ref=e770]: L232+PD208 · PD2225
                  - generic "20 down-arrow key presses to reach page" [ref=e771]: "20"
                - generic [ref=e774]:
                  - generic "captured" [ref=e776]
                  - button [ref=e777]
                - generic [ref=e781]:
                  - generic "Nudge offset (px)" [ref=e782]:
                    - button "▲" [ref=e786]
                    - generic [ref=e787]: 0px
                    - button "▼" [ref=e788]
                  - button "View detailed event trace (key presses, DAG events) for this capture" [ref=e789]
                  - button "Delete frame" [ref=e793]
            - generic "Captured 12/23/2026, 11:06:26 AM (+5.6s after previous frame) • 0-Gutter Wrap L232+PD209 (Top PD2226, ~366K/1.04M (35%)) • Click to select • Double-click to inspect in OCR Inspector" [ref=e798] [cursor=pointer]:
              - generic [ref=e799]:
                - checkbox "Select frame for group operations" [ref=e800]
                - img "frame_01078_01078_wrap1215_20261223_110626_788" [ref=e801]
                - generic [ref=e802]: Pg 1215
                - generic:
                  - generic: PD2226
                  - generic: L232
                  - generic: +PD209
                - generic "Captured 12/23/2026, 11:06:26 AM (+5.6s after previous frame) • 0-Gutter Wrap L232+PD209 (Top PD2226, ~366K/1.04M (35%))": 11:06:26
                - generic "Captured 12/23/2026, 11:06:26 AM (+5.6s after previous frame) • 0-Gutter Wrap L232+PD209 (Top PD2226, ~366K/1.04M (35%))": +5.6s
              - generic [ref=e803]:
                - generic [ref=e804]:
                  - generic "Zero-gutter wrap of Line 232 · +209 PD past L232 · Top PD2226 · ~366K/1.04M (35%)" [ref=e805]: L232+PD209 · PD2226
                  - generic "20 down-arrow key presses to reach page" [ref=e806]: "20"
                - generic [ref=e809]:
                  - generic "captured" [ref=e811]
                  - button [ref=e812]
                - generic [ref=e816]:
                  - generic "Nudge offset (px)" [ref=e817]:
                    - button "▲" [ref=e821]
                    - generic [ref=e822]: 0px
                    - button "▼" [ref=e823]
                  - button "View detailed event trace (key presses, DAG events) for this capture" [ref=e824]
                  - button "Delete frame" [ref=e828]
            - generic "Captured 12/23/2026, 11:06:33 AM (+6.4s after previous frame) • 0-Gutter Wrap L232+PD210 (Top PD2227, ~368K/1.04M (35%)) • Click to select • Double-click to inspect in OCR Inspector" [ref=e833] [cursor=pointer]:
              - generic [ref=e834]:
                - checkbox "Select frame for group operations" [ref=e835]
                - img "frame_01078_01078_wrap1216_20261223_110633_173" [ref=e836]
                - generic [ref=e837]: Pg 1216
                - generic:
                  - generic: PD2227
                  - generic: L232
                  - generic: +PD210
                - generic "Captured 12/23/2026, 11:06:33 AM (+6.4s after previous frame) • 0-Gutter Wrap L232+PD210 (Top PD2227, ~368K/1.04M (35%))": 11:06:33
                - generic "Captured 12/23/2026, 11:06:33 AM (+6.4s after previous frame) • 0-Gutter Wrap L232+PD210 (Top PD2227, ~368K/1.04M (35%))": +6.4s
              - generic [ref=e838]:
                - generic [ref=e839]:
                  - generic "Zero-gutter wrap of Line 232 · +210 PD past L232 · Top PD2227 · ~368K/1.04M (35%)" [ref=e840]: L232+PD210 · PD2227
                  - generic "20 down-arrow key presses to reach page" [ref=e841]: "20"
                - generic [ref=e844]:
                  - generic "captured" [ref=e846]
                  - button [ref=e847]
                - generic [ref=e851]:
                  - generic "Nudge offset (px)" [ref=e852]:
                    - button "▲" [ref=e856]
                    - generic [ref=e857]: 0px
                    - button "▼" [ref=e858]
                  - button "View detailed event trace (key presses, DAG events) for this capture" [ref=e859]
                  - button "Delete frame" [ref=e863]
            - generic "Captured 12/23/2026, 11:06:40 AM (+7.8s after previous frame) • 0-Gutter Wrap L232+PD211 (Top PD2228, ~369K/1.04M (35%)) • Click to select • Double-click to inspect in OCR Inspector" [ref=e868] [cursor=pointer]:
              - generic [ref=e869]:
                - checkbox "Select frame for group operations" [ref=e870]
                - img "frame_01078_01078_wrap1217_20261223_110640_950" [ref=e871]
                - generic [ref=e872]: Pg 1217
                - generic:
                  - generic: PD2228
                  - generic: L232
                  - generic: +PD211
                - generic "Captured 12/23/2026, 11:06:40 AM (+7.8s after previous frame) • 0-Gutter Wrap L232+PD211 (Top PD2228, ~369K/1.04M (35%))": 11:06:40
                - generic "Captured 12/23/2026, 11:06:40 AM (+7.8s after previous frame) • 0-Gutter Wrap L232+PD211 (Top PD2228, ~369K/1.04M (35%))": +7.8s
              - generic [ref=e873]:
                - generic [ref=e874]:
                  - generic "Zero-gutter wrap of Line 232 · +211 PD past L232 · Top PD2228 · ~369K/1.04M (35%)" [ref=e875]: L232+PD211 · PD2228
                  - generic "20 down-arrow key presses to reach page" [ref=e876]: "20"
                - generic [ref=e879]:
                  - generic "captured" [ref=e881]
                  - button [ref=e882]
                - generic [ref=e886]:
                  - generic "Nudge offset (px)" [ref=e887]:
                    - button "▲" [ref=e891]
                    - generic [ref=e892]: 0px
                    - button "▼" [ref=e893]
                  - button "View detailed event trace (key presses, DAG events) for this capture" [ref=e894]
                  - button "Delete frame" [ref=e898]
            - generic "Captured 12/23/2026, 11:06:47 AM (+7.0s after previous frame) • 0-Gutter Wrap L232+PD212 (Top PD2229, ~371K/1.04M (36%)) • Click to select • Double-click to inspect in OCR Inspector" [ref=e903] [cursor=pointer]:
              - generic [ref=e904]:
                - checkbox "Select frame for group operations" [ref=e905]
                - img "frame_01078_01078_wrap1218_20261223_110647_972" [ref=e906]
                - generic [ref=e907]: Pg 1218
                - generic:
                  - generic: PD2229
                  - generic: L232
                  - generic: +PD212
                - generic "Captured 12/23/2026, 11:06:47 AM (+7.0s after previous frame) • 0-Gutter Wrap L232+PD212 (Top PD2229, ~371K/1.04M (36%))": 11:06:47
                - generic "Captured 12/23/2026, 11:06:47 AM (+7.0s after previous frame) • 0-Gutter Wrap L232+PD212 (Top PD2229, ~371K/1.04M (36%))": +7.0s
              - generic [ref=e908]:
                - generic [ref=e909]:
                  - generic "Zero-gutter wrap of Line 232 · +212 PD past L232 · Top PD2229 · ~371K/1.04M (36%)" [ref=e910]: L232+PD212 · PD2229
                  - generic "20 down-arrow key presses to reach page" [ref=e911]: "20"
                - generic [ref=e914]:
                  - generic "captured" [ref=e916]
                  - button [ref=e917]
                - generic [ref=e921]:
                  - generic "Nudge offset (px)" [ref=e922]:
                    - button "▲" [ref=e926]
                    - generic [ref=e927]: 0px
                    - button "▼" [ref=e928]
                  - button "View detailed event trace (key presses, DAG events) for this capture" [ref=e929]
                  - button "Delete frame" [ref=e933]
      - separator [ref=e937]
      - main [ref=e939]:
        - generic [ref=e940]:
          - generic [ref=e941]:
            - button "Live Desktop" [ref=e942] [cursor=pointer]
            - button "Single Frame (Pg 1218)" [ref=e946] [cursor=pointer]
            - button "OCR Inspector (Pg 1218)" [ref=e947] [cursor=pointer]
          - generic [ref=e952]:
            - generic [ref=e953]: 3s ago
            - button "INFO" [ref=e957] [cursor=pointer]
            - button [ref=e961] [cursor=pointer]
            - generic [ref=e967]:
              - button "Minimize Live Viewport & Inspector" [ref=e968] [cursor=pointer]
              - button "Maximize Live Viewport & Inspector" [ref=e970] [cursor=pointer]
              - button "Close Live Viewport & Inspector" [ref=e976] [cursor=pointer]
        - generic [ref=e981]:
          - generic [ref=e982]:
            - generic [ref=e983]: Pt 7/8
            - generic "InsuranceApp_impact" [ref=e984]
            - generic [ref=e985]:
              - text: Ln
              - strong [ref=e986]: 17,922/901
            - 'generic "Active file: InsuranceApp/src/controllers/AgentAppController.ts" [ref=e987] [cursor=pointer]': · AgentAppController.ts
          - generic [ref=e988]:
            - generic [ref=e989]: 98.3% acc
            - button "Details (15)" [ref=e990] [cursor=pointer]
        - generic [ref=e992]:
          - generic [ref=e993]:
            - generic [ref=e994]:
              - generic [ref=e995]:
                - button "Desktop" [ref=e996] [cursor=pointer]
                - button "Phone" [ref=e1000] [cursor=pointer]
              - button "Unlock Phone (1213)" [ref=e1004] [cursor=pointer]
              - button "Teams PIN (2992)" [ref=e1005] [cursor=pointer]
            - generic [ref=e1006]:
              - generic [ref=e1007]: Pg 1007 · Target Ln 17923/242
              - button "Framing" [ref=e1011] [cursor=pointer]
          - generic [ref=e1017]:
            - generic [ref=e1018]:
              - generic [ref=e1019]:
                - generic [ref=e1020]:
                  - generic [ref=e1021]: ▲
                  - generic [ref=e1022]: "TOP GUTTER:"
                  - generic [ref=e1023]: "Line #17900"
                - generic "Click anywhere on the live screen below to send a touch tap":
                  - generic: DESKTOP (LANDSCAPE)
                  - generic: 1920×1080
              - generic [ref=e1024]:
                - button "FIT" [ref=e1025] [cursor=pointer]
                - button "COPY FRAME" [ref=e1030] [cursor=pointer]
                - button "Enter Clean Fullscreen (Zero Overlays + Direct Touch)" [ref=e1035] [cursor=pointer]
                - button "Refresh Live Stream" [ref=e1041] [cursor=pointer]
            - img "Live desktop display" [ref=e1049] [cursor=pointer]
            - generic [ref=e1051]:
              - generic [ref=e1052]: ▼
              - generic [ref=e1053]: "BOTTOM GUTTER:"
              - generic [ref=e1054]: "Line #17922"
      - separator [ref=e1055]
      - generic [ref=e1057]:
        - generic [ref=e1058]:
          - generic [ref=e1059]:
            - checkbox "Select or deselect all lines in current window" [ref=e1060] [cursor=pointer]
            - generic [ref=e1061]: Verified Lines (38 / 17922)
          - generic [ref=e1062]:
            - button "Minimize Verified Lines Panel" [ref=e1063] [cursor=pointer]
            - button "Maximize Verified Lines Panel" [ref=e1065] [cursor=pointer]
            - button "Close Verified Lines Panel" [ref=e1071] [cursor=pointer]
        - generic [ref=e1075]:
          - generic [ref=e1076]:
            - generic [ref=e1077]:
              - button "All (17922)" [ref=e1078] [cursor=pointer]
              - button "Issues (0)" [ref=e1079] [cursor=pointer]
            - textbox "Search lines..." [ref=e1083]
          - generic [ref=e1084]:
            - button "Ln 17881–17922" [ref=e1085] [cursor=pointer]
            - button "Save MD 0" [ref=e1087] [cursor=pointer]:
              - generic [ref=e1091]: Save MD
              - generic [ref=e1092]: "0"
            - button "Report" [ref=e1093] [cursor=pointer]
        - generic [ref=e1098]:
          - table [ref=e1100]:
            - rowgroup [ref=e1101]:
              - row [ref=e1102]:
                - columnheader [ref=e1103]:
                  - checkbox [ref=e1104]
                - 'columnheader "Line #" [ref=e1105]'
                - columnheader "Text" [ref=e1106]
            - rowgroup [ref=e1107]:
              - row [aria-hidden] [ref=e1108]:
                - cell [ref=e1109]
              - row [ref=e1110] [cursor=pointer]:
                - cell [ref=e1111]:
                  - checkbox [ref=e1112]
                - cell "17881" [ref=e1113]
                - cell [ref=e1114]
              - row [ref=e1116] [cursor=pointer]:
                - cell [ref=e1117]:
                  - checkbox [ref=e1118]
                - cell "17882" [ref=e1119]
                - cell [ref=e1120]
              - row [ref=e1122] [cursor=pointer]:
                - cell [ref=e1123]:
                  - checkbox [ref=e1124]
                - cell "17883" [ref=e1125]
                - cell [ref=e1126]
              - row [ref=e1128] [cursor=pointer]:
                - cell [ref=e1129]:
                  - checkbox [ref=e1130]
                - cell "17884" [ref=e1131]
                - cell [ref=e1132]
              - row [ref=e1134] [cursor=pointer]:
                - cell [ref=e1135]:
                  - checkbox [ref=e1136]
                - cell "17885" [ref=e1137]
                - cell "// return 400 if tenant was specified and not found" [ref=e1138]
              - row [ref=e1140] [cursor=pointer]:
                - cell [ref=e1141]:
                  - checkbox [ref=e1142]
                - cell "17886" [ref=e1143]
                - 'cell "if (!logData.tenantId){" [ref=e1144]'
              - row [ref=e1146] [cursor=pointer]:
                - cell [ref=e1147]:
                  - checkbox [ref=e1148]
                - cell "17887" [ref=e1149]
                - 'cell "logger.warn(''WARN - getAgentCreditCardPaymentDetails - Tenant not found for specified X-TENANT-ID'', {" [ref=e1150]'
              - row [ref=e1152] [cursor=pointer]:
                - cell [ref=e1153]:
                  - checkbox [ref=e1154]
                - cell "17888" [ref=e1155]
                - cell "logData," [ref=e1156]
              - row [ref=e1158] [cursor=pointer]:
                - cell [ref=e1159]:
                  - checkbox [ref=e1160]
                - cell "17889" [ref=e1161]
                - 'cell "});" [ref=e1162]'
              - row [ref=e1164] [cursor=pointer]:
                - cell [ref=e1165]:
                  - checkbox [ref=e1166]
                - cell "17890" [ref=e1167]
                - 'cell "return res.status(400).json({ error: ''Bad Request: Tenant not found'' });" [ref=e1168]'
              - row [ref=e1170] [cursor=pointer]:
                - cell [ref=e1171]:
                  - checkbox [ref=e1172]
                - cell "17891" [ref=e1173]
                - 'cell "}" [ref=e1174]'
              - row [ref=e1176] [cursor=pointer]:
                - cell [ref=e1177]:
                  - checkbox [ref=e1178]
                - cell "17892" [ref=e1179]
                - cell "// return 401 Unauthorized if agent not known" [ref=e1180]
              - row [ref=e1182] [cursor=pointer]:
                - cell [ref=e1183]:
                  - checkbox [ref=e1184]
                - cell "17893" [ref=e1185]
                - 'cell "if (!logData?.agentId){" [ref=e1186]'
              - row [ref=e1188] [cursor=pointer]:
                - cell [ref=e1189]:
                  - checkbox [ref=e1190]
                - cell "17894" [ref=e1191]
                - 'cell "logger.warn(''wARN - getAgentCreditCardPaymentDetails - Agent not known'', {...logData });" [ref=e1192]'
              - row [ref=e1194] [cursor=pointer]:
                - cell [ref=e1195]:
                  - checkbox [ref=e1196]
                - cell "17895" [ref=e1197]
                - 'cell "return res.status(401).json({ error: ''Unauthorized: Agent not known'' );" [ref=e1198]'
              - row [ref=e1200] [cursor=pointer]:
                - cell [ref=e1201]:
                  - checkbox [ref=e1202]
                - cell "17896" [ref=e1203]
                - 'cell "}" [ref=e1204]'
              - row [ref=e1206] [cursor=pointer]:
                - cell [ref=e1207]:
                  - checkbox [ref=e1208]
                - cell "17897" [ref=e1209]
                - cell "(blank line)" [ref=e1210]
              - row [ref=e1212] [cursor=pointer]:
                - cell [ref=e1213]:
                  - checkbox [ref=e1214]
                - cell "17898" [ref=e1215]
                - 'cell "try {" [ref=e1216]'
              - row [ref=e1218] [cursor=pointer]:
                - cell [ref=e1219]:
                  - checkbox [ref=e1220]
                - cell "17899" [ref=e1221]
                - cell "return await paymentorchestrator.getCreditCardPaymentDetails(" [ref=e1222]
              - row [ref=e1224] [cursor=pointer]:
                - cell [ref=e1225]:
                  - checkbox [ref=e1226]
                - cell "17900" [ref=e1227]
                - cell "req," [ref=e1228]
              - row [ref=e1230] [cursor=pointer]:
                - cell [ref=e1231]:
                  - checkbox [ref=e1232]
                - cell "17901" [ref=e1233]
                - cell "res," [ref=e1234]
              - row [ref=e1236] [cursor=pointer]:
                - cell [ref=e1237]:
                  - checkbox [ref=e1238]
                - cell "17902" [ref=e1239]
                - cell "AppExperience.AGENT_ASSISTED," [ref=e1240]
              - row [ref=e1242] [cursor=pointer]:
                - cell [ref=e1243]:
                  - checkbox [ref=e1244]
                - cell "17903" [ref=e1245]
                - cell "'getAgentCreditCardPaymentDetails'," [ref=e1246]
              - row [ref=e1248] [cursor=pointer]:
                - cell [ref=e1249]:
                  - checkbox [ref=e1250]
                - cell "17904" [ref=e1251]
                - cell "logData" [ref=e1252]
              - row [ref=e1254] [cursor=pointer]:
                - cell [ref=e1255]:
                  - checkbox [ref=e1256]
                - cell "17905" [ref=e1257]
                - 'cell "};" [ref=e1258]'
              - row [ref=e1260] [cursor=pointer]:
                - cell [ref=e1261]:
                  - checkbox [ref=e1262]
                - cell "17906" [ref=e1263]
                - 'cell "}catch(err)" [ref=e1264]'
              - row [ref=e1266] [cursor=pointer]:
                - cell [ref=e1267]:
                  - checkbox [ref=e1268]
                - cell "17907" [ref=e1269]
                - 'cell "logger.error(''ERRoR - retrieving Agent-Assisted payment details'', {" [ref=e1270]'
              - row [ref=e1272] [cursor=pointer]:
                - cell [ref=e1273]:
                  - checkbox [ref=e1274]
                - cell "17908" [ref=e1275]
                - 'cell "error: err," [ref=e1276]'
              - row [ref=e1278] [cursor=pointer]:
                - cell [ref=e1279]:
                  - checkbox [ref=e1280]
                - cell "17909" [ref=e1281]
                - 'cell "errorMsg: err.message," [ref=e1282]'
              - row [ref=e1284] [cursor=pointer]:
                - cell [ref=e1285]:
                  - checkbox [ref=e1286]
                - cell "17910" [ref=e1287]
                - cell ".logData," [ref=e1288]
              - row [ref=e1290] [cursor=pointer]:
                - cell [ref=e1291]:
                  - checkbox [ref=e1292]
                - cell "17911" [ref=e1293]
                - 'cell "});" [ref=e1294]'
              - row [ref=e1296] [cursor=pointer]:
                - cell [ref=e1297]:
                  - checkbox [ref=e1298]
                - cell "17912" [ref=e1299]
                - 'cell "}" [ref=e1300]'
              - row [ref=e1302] [cursor=pointer]:
                - cell [ref=e1303]:
                  - checkbox [ref=e1304]
                - cell "17913" [ref=e1305]
                - cell "return responseBuilder.InternalServerError(res);" [ref=e1306]
              - row [ref=e1308] [cursor=pointer]:
                - cell [ref=e1309]:
                  - checkbox [ref=e1310]
                - cell "17914" [ref=e1311]
                - 'cell "};" [ref=e1312]'
              - row [ref=e1314] [cursor=pointer]:
                - cell [ref=e1315]:
                  - checkbox [ref=e1316]
                - cell "17915" [ref=e1317]
                - cell "(blank line)" [ref=e1318]
              - row [ref=e1320] [cursor=pointer]:
                - cell [ref=e1321]:
                  - checkbox [ref=e1322]
                - cell "17916" [ref=e1323]
                - cell "(blank line)" [ref=e1324]
              - row [ref=e1326] [cursor=pointer]:
                - cell [ref=e1327]:
                  - checkbox [ref=e1328]
                - cell "17917" [ref=e1329]
                - cell "export const agentAppController = new AgentAppController();" [ref=e1330]
              - row [ref=e1332] [cursor=pointer]:
                - cell [ref=e1333]:
                  - checkbox [ref=e1334]
                - cell "17918" [ref=e1335]
                - cell "(blank line)" [ref=e1336]
              - row [ref=e1338] [cursor=pointer]:
                - cell [ref=e1339]:
                  - checkbox [ref=e1340]
                - cell "17919" [ref=e1341]
                - 'cell "```" [ref=e1342]'
              - row [ref=e1344] [cursor=pointer]:
                - cell [ref=e1345]:
                  - checkbox [ref=e1346]
                - cell "17920" [ref=e1347]
                - cell "<!-- CODESCAN_FILE_END -->" [ref=e1348]
              - row [ref=e1350] [cursor=pointer]:
                - cell [ref=e1351]:
                  - checkbox [ref=e1352]
                - cell "17921" [ref=e1353]
                - cell "(blank line)" [ref=e1354]
              - row [ref=e1356] [cursor=pointer]:
                - cell [ref=e1357]:
                  - checkbox [ref=e1358]
                - cell "17922" [ref=e1359]
                - cell "---" [ref=e1360]
          - generic: Page 1006 • Line 17903 / 17922
    - generic "Drag to resize Device Studio window" [ref=e1362]
    - generic [ref=e1365]:
      - generic [ref=e1366]:
        - generic [ref=e1367]:
          - generic [ref=e1373]:
            - heading "DEVICE & KIOSK STUDIO" [level=3] [ref=e1374]
            - generic [ref=e1375]: HARDWARE & TELEMETRY
          - generic [ref=e1376]:
            - generic [ref=e1377]: 3s ago
            - generic [ref=e1380]:
              - button "Refresh Stream & Telemetry" [disabled] [ref=e1381] [cursor=pointer]
              - button "Minimize Device Studio" [ref=e1388] [cursor=pointer]
              - button "Maximize Device Studio" [ref=e1390] [cursor=pointer]
              - button "Close Device Studio" [ref=e1396] [cursor=pointer]
        - generic [ref=e1400]:
          - button "PIXEL 8 (49L)" [ref=e1401] [cursor=pointer]
          - generic [ref=e1406]:
            - button "DESKTOP" [ref=e1407] [cursor=pointer]
            - button "PHONE" [ref=e1411] [cursor=pointer]
          - button "UNLOCKED" [ref=e1415] [cursor=pointer]
          - button "AUTO-FIX VIEWPORT" [ref=e1420] [cursor=pointer]
      - generic [ref=e1428]:
        - generic [ref=e1429]:
          - button "KIOSK LOCK" [ref=e1430] [cursor=pointer]
          - button "TARGET DEVICE" [ref=e1434] [cursor=pointer]
          - button "PROCESSES" [ref=e1438] [cursor=pointer]
          - button "TELEMETRY & LOGS" [ref=e1443] [cursor=pointer]
        - generic [ref=e1448]:
          - generic [ref=e1456]:
            - generic [ref=e1457]: STANDARD FREEFORM (UNLOCKED)
            - generic [ref=e1459]:
              - text: "Target Display:"
              - strong [ref=e1460]: "#4"
              - text: "• App:"
              - strong [ref=e1461]: com.microsoft.teams
          - generic [ref=e1462]:
            - generic [ref=e1463]:
              - heading "CONNECTED DISPLAYS (0)" [level=4] [ref=e1467]
              - generic [ref=e1468]:
                - button "AUTO-FIX VIEWPORT" [ref=e1469] [cursor=pointer]
                - generic [ref=e1476]: MULTI-DISPLAY PIPELINE
            - generic [ref=e1477]: Scanning connected monitors...
          - generic [ref=e1482]:
            - heading "KIOSK MODE SELECTOR" [level=4] [ref=e1486]
            - generic [ref=e1487]:
              - button "Standard Freeform Standard windowed desktop environment with resizable windows and full taskbar." [ref=e1488] [cursor=pointer]:
                - generic [ref=e1489]: Standard Freeform
                - paragraph [ref=e1493]: Standard windowed desktop environment with resizable windows and full taskbar.
              - button "Fullscreen Mirrored Mirrors the phone screen to external monitor in fullscreen mode." [ref=e1494] [cursor=pointer]:
                - generic [ref=e1495]: Fullscreen Mirrored
                - paragraph [ref=e1500]: Mirrors the phone screen to external monitor in fullscreen mode.
              - button "Exclusive Kiosk Locks target app onto external display. Intercepts Alt+Tab, Meta, and boundary clicks." [ref=e1501] [cursor=pointer]:
                - generic [ref=e1502]: Exclusive Kiosk
                - paragraph [ref=e1507]: Locks target app onto external display. Intercepts Alt+Tab, Meta, and boundary clicks.
          - generic [ref=e1508]:
            - heading "TARGET APPLICATION PACKAGE" [level=4] [ref=e1514]
            - generic [ref=e1515]:
              - textbox "e.g. com.microsoft.teams" [ref=e1516]: com.microsoft.teams
              - generic [ref=e1517]:
                - button "Microsoft Teams" [ref=e1518] [cursor=pointer]
                - button "MatrixCapture Kiosk" [ref=e1519] [cursor=pointer]
          - generic [ref=e1520]:
            - heading "TARGET WINDOW & ACTIVITY" [level=4] [ref=e1525]
            - generic [ref=e1526]:
              - button "Markdown Viewer FilePreviewActivity • Locks document editor & preview in place." [ref=e1527] [cursor=pointer]:
                - generic [ref=e1528]: Markdown Viewer
                - paragraph [ref=e1533]: FilePreviewActivity • Locks document editor & preview in place.
              - button "Teams Main App PersonalFilesActivity • Locks files list and channels window." [ref=e1534] [cursor=pointer]:
                - generic [ref=e1535]: Teams Main App
                - paragraph [ref=e1539]: PersonalFilesActivity • Locks files list and channels window.
              - button "Auto-Detect Prefers Markdown Viewer if open, otherwise locks the top Teams activity." [ref=e1540] [cursor=pointer]:
                - generic [ref=e1541]: Auto-Detect
                - paragraph [ref=e1544]: Prefers Markdown Viewer if open, otherwise locks the top Teams activity.
          - generic [ref=e1545]:
            - heading "PERIPHERAL RESTRICTIONS" [level=4] [ref=e1552]
            - generic [ref=e1553]:
              - generic [ref=e1554] [cursor=pointer]:
                - checkbox "Suppress Global OS Hotkeys Swallow Alt+Tab, Meta / Super, Esc, and App Switch keys" [checked] [ref=e1555]
                - generic [ref=e1556]:
                  - generic [ref=e1557]: Suppress Global OS Hotkeys
                  - generic [ref=e1558]: Swallow Alt+Tab, Meta / Super, Esc, and App Switch keys
              - generic [ref=e1559] [cursor=pointer]:
                - checkbox "Disable Status Bar & Taskbar Hide Android desktop taskbar and system navigation bars" [checked] [ref=e1560]
                - generic [ref=e1561]:
                  - generic [ref=e1562]: Disable Status Bar & Taskbar
                  - generic [ref=e1563]: Hide Android desktop taskbar and system navigation bars
              - generic [ref=e1564] [cursor=pointer]:
                - checkbox "Prevent Sleep While Docked Enforce FLAG_KEEP_SCREEN_ON during DisplayPort docking" [checked] [ref=e1565]
                - generic [ref=e1566]:
                  - generic [ref=e1567]: Prevent Sleep While Docked
                  - generic [ref=e1568]: Enforce FLAG_KEEP_SCREEN_ON during DisplayPort docking
          - generic [ref=e1569]:
            - heading "SECURITY CONTEXT & DPC" [level=4] [ref=e1574]
            - generic [ref=e1575]:
              - generic [ref=e1576]:
                - generic [ref=e1577]: "Active Device Admin:"
                - generic [ref=e1578]: NOT CONFIGURED
              - generic [ref=e1579]:
                - generic [ref=e1580]: "Device Owner (COSU):"
                - generic [ref=e1581]: Standard Pinned Lock Task Mode
              - button "Provision Active Admin via ADB" [ref=e1582] [cursor=pointer]
          - 'button "LOCK TO EXTERNAL DISPLAY #4" [ref=e1584] [cursor=pointer]'
  - 'button "TELEMETRY | STANDBY | Tracing: Node 1 | 1821ms | 500 tok" [ref=e1590] [cursor=pointer]':
    - generic [ref=e1593]: TELEMETRY
    - generic [ref=e1594]: "|"
    - generic [ref=e1595]: STANDBY
    - generic [ref=e1596]: "|"
    - generic [ref=e1597]: "Tracing: Node 1"
    - generic [ref=e1598]: "|"
    - generic [ref=e1599]: 1821ms
    - generic [ref=e1600]: "|"
    - generic [ref=e1601]: 500 tok
    - generic [ref=e1602]:
      - button "Restore window" [ref=e1603]
      - button "Maximize directly to Full Window Dashboard" [ref=e1606]
```

# Test source

```ts
  30  |       await page.screenshot({ path: 'test-results/screenshots/02_dag_group_initialize.png' });
  31  |     }
  32  | 
  33  |     // Test clicking Capture Entire Markdown DAG group tab/filter
  34  |     const captureTab = page.getByRole('button', { name: /capture entire markdown/i }).or(page.locator('button:has-text("Capture")')).first();
  35  |     if (await captureTab.isVisible()) {
  36  |       await captureTab.click();
  37  |       await page.waitForTimeout(400);
  38  |       await page.screenshot({ path: 'test-results/screenshots/03_dag_group_capture.png' });
  39  |     }
  40  |   });
  41  | 
  42  |   test('should inspect DAG nodes and open node popover / inspector modal', async ({ page }) => {
  43  |     // Look for node cards (init_end, arrow_down, verification_trigger, etc.)
  44  |     const nodeCard = page.locator('.dag-node-card, [data-node-id], button:has-text("1. Determine"), button:has-text("6. Intelligent")').first();
  45  |     if (await nodeCard.isVisible()) {
  46  |       await nodeCard.click();
  47  |       await page.waitForTimeout(500);
  48  | 
  49  |       // Verify popover or inspector opens
  50  |       const inspectorOrPopover = page.locator('.dag-node-popover, .dag-inspector-modal, [role="dialog"]').first();
  51  |       if (await inspectorOrPopover.isVisible()) {
  52  |         await expect(inspectorOrPopover).toBeVisible();
  53  |         await page.screenshot({ path: 'test-results/screenshots/04_dag_node_inspector.png' });
  54  | 
  55  |         // Close modal if open
  56  |         const closeBtn = page.locator('button:has-text("Close"), button[aria-label="Close"], svg.lucide-x').first();
  57  |         if (await closeBtn.isVisible()) {
  58  |           await closeBtn.click();
  59  |         }
  60  |       }
  61  |     }
  62  |   });
  63  | 
  64  |   test('should verify telemetry toaster and system metrics status', async ({ page }) => {
  65  |     // Verify header / status pill
  66  |     const statusPill = page.locator('.status-pill, .telemetry-bar, [data-testid="status-pill"]').first();
  67  |     if (await statusPill.isVisible()) {
  68  |       await expect(statusPill).toBeVisible();
  69  |     }
  70  | 
  71  |     // Verify live viewport stream or fallback placeholder
  72  |     const viewport = page.locator('img[alt*="Live"], img[src*="live"], .live-responsive-viewport, canvas').first();
  73  |     if (await viewport.isVisible()) {
  74  |       await expect(viewport).toBeVisible();
  75  |     }
  76  | 
  77  |     await page.screenshot({ path: 'test-results/screenshots/05_web_telemetry_and_viewport.png' });
  78  |   });
  79  | 
  80  |   test('should display spliced canvas in full width preserving aspect ratio with zoom controls', async ({ page }) => {
  81  |     // Locate the Spliced button tab (e.g. "Spliced (4)")
  82  |     const splicedBtn = page.getByRole('button', { name: /spliced/i }).first();
  83  |     if (await splicedBtn.isVisible()) {
  84  |       await splicedBtn.click();
  85  |       await page.waitForTimeout(600);
  86  | 
  87  |       // Verify the spliced canvas container is visible if frames exist
  88  |       const splicedContainer = page.locator('.spliced-canvas-scroll-container, .spliced-empty-state, .frames-feed-panel');
  89  |       if (await splicedContainer.isVisible()) {
  90  |         await expect(splicedContainer).toBeVisible();
  91  |       }
  92  |     }
  93  | 
  94  |     // Capture screenshot of full-width spliced canvas
  95  |     await page.screenshot({ path: 'test-results/screenshots/09_spliced_canvas_full_width.png' });
  96  |   });
  97  | 
  98  |   test('should enforce edit mode and dark mode before proceeding with DAG group process', async ({ page }) => {
  99  |     // 1. Trigger auto-heal environment pre-check via backend API
  100 |     const healRes = await page.request.post('http://127.0.0.1:8000/api/dag/auto-heal', {
  101 |       data: { serial: 'mock:9999', node_id: 'init_end' }
  102 |     });
  103 |     expect(healRes.ok()).toBeTruthy();
  104 |     const healData = await healRes.json();
  105 |     expect(healData.healed).toBe(true);
  106 | 
  107 |     // 2. Verify alignment status reflects Edit Mode and Dark Mode passed
  108 |     const alignRes = await page.request.get('http://127.0.0.1:8000/api/alignment/status');
  109 |     expect(alignRes.ok()).toBeTruthy();
  110 |     const alignData = await alignRes.json();
  111 |     const boxes = alignData?.alignment?.boxes || alignData?.boxes || {};
  112 |     if (boxes.edit_mode) {
  113 |       expect(boxes.edit_mode.passed).toBe(true);
  114 |     }
  115 |     if (boxes.dark_mode) {
  116 |       expect(boxes.dark_mode.passed).toBe(true);
  117 |     }
  118 | 
  119 |     // Capture screenshot of verified environment state
  120 |     await page.screenshot({ path: 'test-results/screenshots/10_edit_and_dark_mode_enforced.png' });
  121 |   });
  122 | 
  123 |   test('should verify DAG 4 local OCR text extraction and DAG 6 tracked arrow down count alignment', async ({ page }) => {
  124 |     test.setTimeout(75000);
  125 | 
  126 |     // 1. Execute DAG Node 4 (local_ai_ocr / MiniCPM-V local model)
  127 |     const node4Res = await page.request.post('http://127.0.0.1:8000/api/dag/run/local_ai_ocr', {
  128 |       data: { serial: 'mock:9999' }
  129 |     });
> 130 |     expect(node4Res.ok()).toBeTruthy();
      |                           ^ Error: expect(received).toBeTruthy()
  131 |     const n4Data = await node4Res.json();
  132 |     expect(['completed', 'success']).toContain(n4Data.status);
  133 |     expect(n4Data.lines_count).toBeGreaterThan(0);
  134 |     const engineName = (n4Data.engine || n4Data.model_used || n4Data.ocr_engine || '').toLowerCase();
  135 |     expect(engineName).toContain('minicpm');
  136 |     expect(n4Data.extracted_text).toBeTruthy();
  137 | 
  138 |     // 2. Execute DAG Node 6 (arrow_down) with cursor focused on Line 1 at start of scan
  139 |     const node6Res = await page.request.post('http://127.0.0.1:8000/api/dag/run/arrow_down', {
  140 |       data: {
  141 |         serial: 'mock:9999',
  142 |         cur_top: 1,
  143 |         prev_bottom: 31,
  144 |         cursor_line: 1
  145 |       }
  146 |     });
  147 |     expect(node6Res.ok()).toBeTruthy();
  148 |     const n6Data = await node6Res.json();
  149 |     expect(['completed', 'success']).toContain(n6Data.status);
  150 |     expect(n6Data.target_top_line).toBe(32); // prev_bottom (31) + 1 = 32
  151 |     expect(n6Data.arrow_count).toBe(61); // 30 travel + 31 viewport scroll
  152 |     expect(n6Data.reached).toBe(true);
  153 |     expect(n6Data.advanced).toBe(true);
  154 | 
  155 |     // 3. Inspect in web UI: reload and verify DAG container renders verified states
  156 |     await page.reload();
  157 |     await page.waitForSelector('#root', { state: 'visible', timeout: 10000 });
  158 |     const dagContainer = page.locator('.flow-dag-container, [data-testid="flow-dag"], .react-flow, .dag-group, svg').first();
  159 |     await expect(dagContainer).toBeVisible({ timeout: 10000 });
  160 | 
  161 |     // Capture screenshot of active DAG pipeline reflecting verified Node 4 & 6 states
  162 |     await page.screenshot({ path: 'test-results/screenshots/11_dag4_ocr_and_dag6_alignment.png' });
  163 |   });
  164 | });
  165 | 
  166 | 
```