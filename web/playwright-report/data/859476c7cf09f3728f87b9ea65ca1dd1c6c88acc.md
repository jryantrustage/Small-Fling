# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: backend-recovery.spec.ts >> FastAPI Backend Unreachable (HTTP 503) Reproduction & Recovery >> switching bundle parts in OCR Line Inspector sends switch_device_file=false without device hijack
- Location: e2e\backend-recovery.spec.ts:141:3

# Error details

```
Test timeout of 30000ms exceeded.
```

```
Error: locator.click: Test timeout of 30000ms exceeded.
Call log:
  - waiting for getByTestId('projects-collapsed-rail')
    - locator resolved to <aside class="projects-collapsed-rail" data-testid="projects-collapsed-rail" title="Click to expand Projects & Multi-Part Bundles Left Sidebar">…</aside>
  - attempting click action
    - waiting for element to be visible, enabled and stable
  - element was detached from the DOM, retrying

```

# Page snapshot

```yaml
- generic [ref=e3]:
  - banner [ref=e4]:
    - generic [ref=e5]:
      - generic [ref=e6]:
        - button "Toggle Projects & Frames Explorer" [ref=e7] [cursor=pointer]
        - heading "Rehydrate" [level=1] [ref=e11]
      - button "sess_0d7fa 1" [ref=e14] [cursor=pointer]:
        - generic [ref=e20]: sess_0d7fa
        - generic [ref=e21]: "1"
    - generic [ref=e22]:
      - button "InsuranceApp Pt 1/2" [ref=e23] [cursor=pointer]:
        - generic [ref=e26]: InsuranceApp
        - generic [ref=e27]: Pt 1/2
      - button "Capture & DAG Flow" [ref=e29] [cursor=pointer]
    - generic [ref=e35]:
      - button "P10 · HUD" [ref=e37] [cursor=pointer]
      - generic "Switch between Headless Speed and Live Monitor" [ref=e44]:
        - button "Headless" [ref=e45] [cursor=pointer]
        - button "Live" [ref=e47] [cursor=pointer]
      - generic "Click to toggle telemetry & event drawer" [ref=e49] [cursor=pointer]:
        - generic [ref=e50]: Ln 50
        - generic [ref=e51]: /
        - generic [ref=e52]: "100"
        - generic [ref=e53]: ·
        - generic [ref=e54]: 50%
      - generic [ref=e55]:
        - group "Toggle Resume or Run mode" [ref=e56]:
          - button "Resume" [ref=e57] [cursor=pointer]
          - button "Run" [ref=e58] [cursor=pointer]
        - button "Resume (Ln 51)" [ref=e59] [cursor=pointer]
      - button "Settings" [ref=e61] [cursor=pointer]
  - generic [ref=e66]:
    - generic [ref=e67]:
      - complementary [ref=e68]:
        - complementary [ref=e70]:
          - generic [ref=e71]:
            - generic [ref=e72]:
              - generic [ref=e73]: PROJECTS & FRAMES (1)
              - button "Collapse Projects & Frames Left Sidebar" [ref=e77] [cursor=pointer]
            - generic [ref=e81]:
              - button "New" [ref=e82] [cursor=pointer]
              - button "Import" [ref=e85] [cursor=pointer]
              - button "Clear" [ref=e90] [cursor=pointer]
            - generic [ref=e95]:
              - button "Detect Map" [ref=e96] [cursor=pointer]
              - button "Progress" [ref=e101] [cursor=pointer]
              - 'button "Chain: ON" [ref=e105] [cursor=pointer]'
          - generic [ref=e108]:
            - generic [ref=e109] [cursor=pointer]:
              - generic [ref=e110]:
                - generic [ref=e111]:
                  - button "Collapse InsuranceApp" [ref=e112]
                  - generic "InsuranceApp" [ref=e117]
                  - generic "2 part(s)" [ref=e118]: "2"
                - generic [ref=e119]:
                  - generic [ref=e120]:
                    - button "MD" [ref=e121]
                    - button "ZIP" [ref=e126]
                  - button "Delete entire bundle \"InsuranceApp\" (2 parts)" [ref=e128]
              - generic [ref=e132]:
                - generic [ref=e133]: 75 TLC
                - generic [ref=e134]: •
                - generic [ref=e135]: 3 img
            - generic [ref=e136]:
              - 'button "MAP InsuranceApp_map.md Files: 0, Lines: 75" [ref=e138] [cursor=pointer]':
                - generic [ref=e139]:
                  - generic [ref=e144]: MAP
                  - generic "InsuranceApp_map.md" [ref=e145]
                - generic [ref=e146]: "Files: 0, Lines: 75"
              - generic [ref=e147]:
                - generic "Click to open InsuranceApp_part1.md (Part 1 of 2)" [ref=e148] [cursor=pointer]:
                  - generic [ref=e149]:
                    - generic [ref=e150]:
                      - button "Toggle files for Part 1" [ref=e151]
                      - generic "InsuranceApp_part1.md" [ref=e157]
                    - generic "Active part" [ref=e159]
                  - generic [ref=e160]:
                    - 'generic "Lines: 50" [ref=e161]'
                    - generic [ref=e162]: • 2 cap
                - generic "Click to open InsuranceApp_part2.md (Part 2 of 2)" [ref=e163] [cursor=pointer]:
                  - generic [ref=e164]:
                    - generic [ref=e165]:
                      - button "Toggle files for Part 2" [ref=e166]
                      - generic "InsuranceApp_part2.md" [ref=e172]
                    - generic "In progress / Paused" [ref=e174]
                  - generic [ref=e175]:
                    - 'generic "Lines: 25" [ref=e176]'
                    - generic [ref=e177]: • 1 cap
      - separator [ref=e178]
      - main [ref=e180]:
        - region "Comprehensive Operational DAG Flow Canvas" [ref=e182]:
          - generic [ref=e183]:
            - generic [ref=e184]:
              - generic [ref=e185]: ALL-INCLUSIVE PIPELINE DAG · 5 GROUPS · 22 NODES · 7 STORES
              - tablist "DAG Stage Scope" [ref=e188]:
                - tab "All" [selected] [ref=e189] [cursor=pointer]
                - tab "G1 Map" [ref=e190] [cursor=pointer]
                - tab "G2 Init" [ref=e191] [cursor=pointer]
                - tab "G3 Capture" [ref=e192] [cursor=pointer]
                - tab "G4 OCR" [ref=e193] [cursor=pointer]
                - tab "G5 IDE" [ref=e194] [cursor=pointer]
                - tab "R Guard" [ref=e195] [cursor=pointer]
            - generic [ref=e196]:
              - generic "DAG Layers" [ref=e197]:
                - button "Triggers" [ref=e198] [cursor=pointer]
                - button "Actions" [ref=e202] [cursor=pointer]
                - button "Stores" [ref=e206] [cursor=pointer]
                - button "Loops" [ref=e212] [cursor=pointer]
              - generic [ref=e217]:
                - button "Zoom Out" [ref=e218] [cursor=pointer]
                - generic [ref=e222]: 61%
                - button "Zoom In" [ref=e223] [cursor=pointer]
                - button "Fit" [ref=e227] [cursor=pointer]
              - generic [ref=e234]:
                - button "Live Cam" [ref=e235] [cursor=pointer]
                - button "Lines (50)" [ref=e239] [cursor=pointer]
                - button "OCR" [ref=e243] [cursor=pointer]
                - button "IDE" [ref=e250] [cursor=pointer]
          - generic [ref=e257]:
            - generic: LAYER 1 · TRIGGERS, HARDWARE BUS & SEMAPHORES
            - generic: LAYER 2 · ACQUISITION, INITIALIZATION & FAST CAPTURE (G1 ➔ G2 ➔ G3)
            - generic: LAYER 3 · DECOUPLED OCR, REPRODUCTION, ANALYZER IDE & RECOVERY DETOUR (G4 ➔ G5 · R)
            - generic: LAYER 4 · LIVE DATA TABLE STORES & ARTIFACT PERSISTENCE (SQLITE · SESSION DB · DISK)
            - img [aria-hidden]:
              - generic: SKIP
              - generic: NEXT PG
              - generic: NEXT PART
              - generic: RECOVERED
            - button "G1 → G2" [ref=e258] [cursor=pointer]
            - button "G2 → G3" [ref=e261] [cursor=pointer]
            - button "0-GAP · G3 → G4" [ref=e264] [cursor=pointer]
            - button "G4 → G5" [ref=e267] [cursor=pointer]
            - button "G3 → R" [ref=e270] [cursor=pointer]
            - 'button "Pipeline Entry & Auto-New ARMED New · Detect Map · Resume · API Project: InsuranceApp_part1.md" [ref=e273] [cursor=pointer]':
              - generic [ref=e274]:
                - generic [ref=e278]: Pipeline Entry & Auto-New
                - generic [ref=e279]: ARMED
              - generic [ref=e280]: New · Detect Map · Resume · API
              - generic [ref=e281]: "Project: InsuranceApp_part1.md"
            - button "ADB / HID Hardware Bus ONLINE Display Mirror · Ctrl+End · DPAD · IME Desktop 1080p · IME GUARDED · Pg 1" [ref=e282] [cursor=pointer]:
              - generic [ref=e283]:
                - generic [ref=e287]: ADB / HID Hardware Bus
                - generic [ref=e288]: ONLINE
              - generic [ref=e289]: Display Mirror · Ctrl+End · DPAD · IME
              - generic [ref=e290]: Desktop 1080p · IME GUARDED · Pg 1
            - button "0-Gap & Qualifier Semaphore OPEN Pre-OCR 0-Gap Gate · Loopback Trigger Pre-OCR 0-Gap Gate Armed" [ref=e291] [cursor=pointer]:
              - generic [ref=e292]:
                - generic [ref=e298]: 0-Gap & Qualifier Semaphore
                - generic [ref=e299]: OPEN
              - generic [ref=e300]: Pre-OCR 0-Gap Gate · Loopback Trigger
              - generic [ref=e301]: Pre-OCR 0-Gap Gate Armed
            - 'button "Tracking-Loss & PIN 2992 Breaker ARMED 0/1 Phone Display #0 · Corporate Portal Auth PIN 2992 Breaker · Attempts 0/1" [ref=e302] [cursor=pointer]':
              - generic [ref=e303]:
                - generic [ref=e308]: Tracking-Loss & PIN 2992 Breaker
                - generic [ref=e309]: ARMED 0/1
              - generic [ref=e310]: "Phone Display #0 · Corporate Portal Auth"
              - generic [ref=e311]: PIN 2992 Breaker · Attempts 0/1
            - button "EOF Completion & Auto-Chain WATCHING 100% Attr Match · Part 1..N → G5 IDE 0/0 files · Auto-Chain → G5 IDE" [ref=e312] [cursor=pointer]:
              - generic [ref=e313]:
                - generic [ref=e320]: EOF Completion & Auto-Chain
                - generic [ref=e321]: WATCHING
              - generic [ref=e322]: 100% Attr Match · Part 1..N → G5 IDE
              - generic [ref=e323]: 0/0 files · Auto-Chain → G5 IDE
            - generic [ref=e325]:
              - generic [ref=e326]:
                - generic [ref=e328]: G1 · Bundle & Map Acquisition (_map.md)
                - generic [ref=e329]: decoupled_capture_then_ocr
              - generic [ref=e330]:
                - button "Configure dynamic SQL parameters for G1 · Bundle & Map Acquisition (_map.md)" [ref=e331] [cursor=pointer]
                - button "Run" [ref=e333] [cursor=pointer]
            - generic [ref=e338]:
              - generic [ref=e339]: G2 · Init Part
              - generic [ref=e342]:
                - button "Configure dynamic SQL parameters for G2 · Init Part" [ref=e343] [cursor=pointer]
                - button "Run" [ref=e345] [cursor=pointer]
            - generic [ref=e350]:
              - generic [ref=e351]:
                - generic [ref=e353]: G3 · Capture & Zero-Skip Alignment (Fast Burst)
                - generic [ref=e354]: decoupled_burst_capture
              - generic [ref=e355]:
                - button "Configure dynamic SQL parameters for G3 · Capture & Zero-Skip Alignment (Fast Burst)" [ref=e356] [cursor=pointer]
                - button "Run" [ref=e358] [cursor=pointer]
            - generic [ref=e363]:
              - generic [ref=e364]:
                - generic [ref=e366]: G4 · Decoupled OCR Scan, Verify & Stitch / Reproduce
                - generic [ref=e367]: batched_parallel_ocr
              - generic [ref=e368]:
                - button "Configure dynamic SQL parameters for G4 · Decoupled OCR Scan, Verify & Stitch / Reproduce" [ref=e369] [cursor=pointer]
                - button "Run" [ref=e371] [cursor=pointer]
            - generic [ref=e376]:
              - generic [ref=e377]:
                - generic [ref=e379]: G5 · Analyzer, AST & Sandbox IDE
                - generic [ref=e380]: memfs_ts_ast_heal
              - generic [ref=e381]:
                - button "Configure dynamic SQL parameters for G5 · Analyzer, AST & Sandbox IDE" [ref=e382] [cursor=pointer]
                - button "Run" [ref=e384] [cursor=pointer]
            - generic [ref=e389]:
              - generic [ref=e390]:
                - generic [ref=e392]: R · Recovery Detour
                - generic [ref=e393]: pin_2992_guard
              - generic [ref=e394]:
                - button "Configure dynamic SQL parameters for R · Recovery Detour" [ref=e395] [cursor=pointer]
                - button "Run" [ref=e397] [cursor=pointer]
            - button "G1.1 Detect Bundle RDY Bundle Detect Discover _map.md & parts Fullscreen · Dark · Edit Build Part 1..N queue ON_START R:1 W:1" [ref=e401] [cursor=pointer]:
              - generic [ref=e402]:
                - generic [ref=e403]: G1.1
                - generic [ref=e404]: Detect Bundle
                - generic [ref=e405]: RDY
              - generic "Bundle Detect" [ref=e408]
              - generic [ref=e409]:
                - generic "Discover _map.md & parts (predetermine_bundle)" [ref=e412]: Discover _map.md & parts
                - generic "Fullscreen · Dark · Edit (prepare_editor)" [ref=e415]: Fullscreen · Dark · Edit
                - generic "Build Part 1..N queue (queue_parts)" [ref=e418]: Build Part 1..N queue
              - generic [ref=e419]:
                - generic [ref=e420]: ON_START
                - generic [ref=e421]:
                  - 'generic "Reads from: store_sessions_projects" [ref=e422]': R:1
                  - 'generic "Writes to: store_sessions_projects" [ref=e423]': W:1
            - button "G1.2 Image Capture RDY Capture _map.md Burst _map.md PNGs Parse map.json & hydrate ON_BUNDLE_MAP R:1 W:2" [ref=e424] [cursor=pointer]:
              - generic [ref=e425]:
                - generic [ref=e426]: G1.2
                - generic [ref=e427]: Image Capture
                - generic [ref=e428]: RDY
              - generic "Capture _map.md" [ref=e431]
              - generic [ref=e432]:
                - generic "Burst _map.md PNGs (scan_bundle_map)" [ref=e435]: Burst _map.md PNGs
                - generic "Parse map.json & hydrate (parse_bundle_map)" [ref=e438]: Parse map.json & hydrate
              - generic [ref=e439]:
                - generic [ref=e440]: ON_BUNDLE_MAP
                - generic [ref=e441]:
                  - 'generic "Reads from: store_sessions_projects" [ref=e442]': R:1
                  - 'generic "Writes to: store_bundle_maps, store_frames" [ref=e443]': W:2
            - button "G1.3 Gutter Alignment RDY Gutter Align Fast gutter probe (~100ms) 0-Gap gate & surgical fill ON_MAP_CAPTURED R:1 W:1" [ref=e444] [cursor=pointer]:
              - generic [ref=e445]:
                - generic [ref=e446]: G1.3
                - generic [ref=e447]: Gutter Alignment
                - generic [ref=e448]: RDY
              - generic "Gutter Align" [ref=e451]
              - generic [ref=e452]:
                - generic "Fast gutter probe (~100ms) (probe_gutter_fast)" [ref=e455]: Fast gutter probe (~100ms)
                - generic "0-Gap gate & surgical fill (compute_missing)" [ref=e458]: 0-Gap gate & surgical fill
              - generic [ref=e459]:
                - generic [ref=e460]: ON_MAP_CAPTURED
                - generic [ref=e461]:
                  - 'generic "Reads from: store_frames" [ref=e462]': R:1
                  - 'generic "Writes to: store_bundle_maps" [ref=e463]': W:1
            - button "G1.4 Map Structure RDY Map Dir Tree Hydrate directoryStructure [L..L] Correlate filesInPart counts ON_ZERO_GAPS R:1 W:1" [ref=e464] [cursor=pointer]:
              - generic [ref=e465]:
                - generic [ref=e466]: G1.4
                - generic [ref=e467]: Map Structure
                - generic [ref=e468]: RDY
              - generic "Map Dir Tree" [ref=e471]
              - generic [ref=e472]:
                - generic "Hydrate directoryStructure [L..L] (extract_dir_tree)" [ref=e475]: Hydrate directoryStructure [L..L]
                - generic "Correlate filesInPart counts (correlate_parts)" [ref=e478]: Correlate filesInPart counts
              - generic [ref=e479]:
                - generic [ref=e480]: ON_ZERO_GAPS
                - generic [ref=e481]:
                  - 'generic "Reads from: store_bundle_maps" [ref=e482]': R:1
                  - 'generic "Writes to: store_bundle_maps" [ref=e483]': W:1
            - button "G1.5 Verify File Type RDY Map Index Hydrate code_scan_index JSON Hard stop at CODESCAN_MAP_END ON_DIR_TREE R:1 W:2" [ref=e484] [cursor=pointer]:
              - generic [ref=e485]:
                - generic [ref=e486]: G1.5
                - generic [ref=e487]: Verify File Type
                - generic [ref=e488]: RDY
              - generic "Map Index" [ref=e491]
              - generic [ref=e492]:
                - generic "Hydrate code_scan_index JSON (hydrate_index)" [ref=e495]: Hydrate code_scan_index JSON
                - generic "Hard stop at CODESCAN_MAP_END (stop_gate_map_end)" [ref=e498]: Hard stop at CODESCAN_MAP_END
              - generic [ref=e499]:
                - generic [ref=e500]: ON_DIR_TREE
                - generic [ref=e501]:
                  - 'generic "Reads from: store_bundle_maps" [ref=e502]': R:1
                  - 'generic "Writes to: store_bundle_maps, store_sessions_projects" [ref=e503]': W:2
            - button "G2.1 Calibrate EOF RDY Auto Detect HID Ctrl+End physical jump Offline-aware EOF line probe G1 ➔ G2 R:2 W:1" [ref=e504] [cursor=pointer]:
              - generic [ref=e505]:
                - generic [ref=e506]: G2.1
                - generic [ref=e507]: Calibrate EOF
                - generic [ref=e508]: RDY
              - generic "Auto Detect" [ref=e511]
              - generic [ref=e512]:
                - generic "HID Ctrl+End physical jump (send_hid_key)" [ref=e515]: HID Ctrl+End physical jump
                - generic "Offline-aware EOF line probe (probe_eof_lines)" [ref=e518]: Offline-aware EOF line probe
              - generic [ref=e519]:
                - generic [ref=e520]: G1 ➔ G2
                - generic [ref=e521]:
                  - 'generic "Reads from: store_sessions_projects, store_dag_config" [ref=e522]': R:2
                  - 'generic "Writes to: store_sessions_projects" [ref=e523]': W:1
            - 'button "G2.2 Flip to Home RDY Verify Line 1 HID Ctrl+Home to Line 1 Verify Line #1 top gutter ON_EOF_READY R:1 W:1" [ref=e524] [cursor=pointer]':
              - generic [ref=e525]:
                - generic [ref=e526]: G2.2
                - generic [ref=e527]: Flip to Home
                - generic [ref=e528]: RDY
              - generic "Verify Line 1" [ref=e531]
              - generic [ref=e532]:
                - generic "HID Ctrl+Home to Line 1 (send_hid_key)" [ref=e535]: HID Ctrl+Home to Line 1
                - 'generic "Verify Line #1 top gutter (detect_top_line)" [ref=e538]': "Verify Line #1 top gutter"
              - generic [ref=e539]:
                - generic [ref=e540]: ON_EOF_READY
                - generic [ref=e541]:
                  - 'generic "Reads from: store_sessions_projects" [ref=e542]': R:1
                  - 'generic "Writes to: store_dag_config" [ref=e543]': W:1
            - button "G3.1 Image Capture RDY Image Capture Lossless 1080p PNG capture Dismiss modals & □ maximize Viewport hash & MAD dup guard LOOP_ENTRY R:1 W:1" [ref=e544] [cursor=pointer]:
              - generic [ref=e545]:
                - generic [ref=e546]: G3.1
                - generic [ref=e547]: Image Capture
                - generic [ref=e548]: RDY
              - generic "Image Capture" [ref=e551]
              - generic [ref=e552]:
                - generic "Lossless 1080p PNG capture (capture_external)" [ref=e555]: Lossless 1080p PNG capture
                - generic "Dismiss modals & □ maximize (dismiss_modals)" [ref=e558]: Dismiss modals & □ maximize
                - generic "Viewport hash & MAD dup guard (dup_mad_guard)" [ref=e561]: Viewport hash & MAD dup guard
              - generic [ref=e562]:
                - generic [ref=e563]: LOOP_ENTRY
                - generic [ref=e564]:
                  - 'generic "Reads from: store_dag_config" [ref=e565]': R:1
                  - 'generic "Writes to: store_frames" [ref=e566]': W:1
            - button "G3.2 Gutter Alignment RDY Gutter Align Gutter bounds + 2ms caret row Up-Arrow overshoot rollback Monotonic frontier guard ON_FRAME R:1 W:1" [ref=e567] [cursor=pointer]:
              - generic [ref=e568]:
                - generic [ref=e569]: G3.2
                - generic [ref=e570]: Gutter Alignment
                - generic [ref=e571]: RDY
              - generic "Gutter Align" [ref=e574]
              - generic [ref=e575]:
                - generic "Gutter bounds + 2ms caret row (probe_gutter)" [ref=e578]: Gutter bounds + 2ms caret row
                - generic "Up-Arrow overshoot rollback (gutter_rollback)" [ref=e581]: Up-Arrow overshoot rollback
                - generic "Monotonic frontier guard (frontier_guard)" [ref=e584]: Monotonic frontier guard
              - generic [ref=e585]:
                - generic [ref=e586]: ON_FRAME
                - generic [ref=e587]:
                  - 'generic "Reads from: store_frames" [ref=e588]': R:1
                  - 'generic "Writes to: store_frames" [ref=e589]': W:1
            - button "G3.3 Word-Wrap Alignment RDY Wrap Align 0-Gutter word-wrap detector Text anchor & 20-row stride Pixel-diff forward progress gate ON_GUTTER_OK R:1 W:1" [ref=e590] [cursor=pointer]:
              - generic [ref=e591]:
                - generic [ref=e592]: G3.3
                - generic [ref=e593]: Word-Wrap Alignment
                - generic [ref=e594]: RDY
              - generic "Wrap Align" [ref=e597]
              - generic [ref=e598]:
                - generic "0-Gutter word-wrap detector (detect_line_wrap)" [ref=e601]: 0-Gutter word-wrap detector
                - generic "Text anchor & 20-row stride (wrap_anchor_stride)" [ref=e604]: Text anchor & 20-row stride
                - generic "Pixel-diff forward progress gate (viewport_changed)" [ref=e607]: Pixel-diff forward progress gate
              - generic [ref=e608]:
                - generic [ref=e609]: ON_GUTTER_OK
                - generic [ref=e610]:
                  - 'generic "Reads from: store_frames" [ref=e611]': R:1
                  - 'generic "Writes to: store_frames" [ref=e612]': W:1
            - button "G3.4 Gap Backtrack RDY Gap Backtrack Up-Arrow / PageUp gap backtrack Wrap reference anchor rollback Hard 0-skip refusal gate ON_SKIP_CHECK R:1 W:1" [ref=e613] [cursor=pointer]:
              - generic [ref=e614]:
                - generic [ref=e615]: G3.4
                - generic [ref=e616]: Gap Backtrack
                - generic [ref=e617]: RDY
              - generic "Gap Backtrack" [ref=e620]
              - generic [ref=e621]:
                - generic "Up-Arrow / PageUp gap backtrack (gutter_backtrack)" [ref=e624]: Up-Arrow / PageUp gap backtrack
                - generic "Wrap reference anchor rollback (wrap_backtrack)" [ref=e627]: Wrap reference anchor rollback
                - generic "Hard 0-skip refusal gate (refuse_gapped)" [ref=e630]: Hard 0-skip refusal gate
              - generic [ref=e631]:
                - generic [ref=e632]: ON_SKIP_CHECK
                - generic [ref=e633]:
                  - 'generic "Reads from: store_frames" [ref=e634]': R:1
                  - 'generic "Writes to: store_frames" [ref=e635]': W:1
            - button "G3.5 Flip Page RDY Target Ln 1 Calibrated DPAD_DOWN burst Passive settle & focus tap Offline-overlay EOF detector ON_0_SKIP R:1 W:1" [ref=e636] [cursor=pointer]:
              - generic [ref=e637]:
                - generic [ref=e638]: G3.5
                - generic [ref=e639]: Flip Page
                - generic [ref=e640]: RDY
              - generic "Target Ln 1" [ref=e643]
              - generic [ref=e644]:
                - generic "Calibrated DPAD_DOWN burst (dispatch_step)" [ref=e647]: Calibrated DPAD_DOWN burst
                - generic "Passive settle & focus tap (wait_settle)" [ref=e650]: Passive settle & focus tap
                - generic "Offline-overlay EOF detector (offline_eof_check)" [ref=e653]: Offline-overlay EOF detector
              - generic [ref=e654]:
                - generic [ref=e655]: ON_0_SKIP
                - generic [ref=e656]:
                  - 'generic "Reads from: store_dag_config" [ref=e657]': R:1
                  - 'generic "Writes to: store_dag_config" [ref=e658]': W:1
            - button "G3.6 Verify Gate RDY Ln 1 1..EOF 0-Gap coverage audit Modal / PIN / IME qualifiers SEMAPHORE R:2 W:1" [ref=e659] [cursor=pointer]:
              - generic [ref=e660]:
                - generic [ref=e661]: G3.6
                - generic [ref=e662]: Verify Gate
                - generic [ref=e663]: RDY
              - generic "Ln 1" [ref=e666]
              - generic [ref=e667]:
                - generic "1..EOF 0-Gap coverage audit (audit_missing_ranges)" [ref=e670]: 1..EOF 0-Gap coverage audit
                - generic "Modal / PIN / IME qualifiers (evaluate_qualifiers)" [ref=e673]: Modal / PIN / IME qualifiers
              - generic [ref=e674]:
                - generic [ref=e675]: SEMAPHORE
                - generic [ref=e676]:
                  - 'generic "Reads from: store_frames, store_sessions_projects" [ref=e677]': R:2
                  - 'generic "Writes to: store_dag_config" [ref=e678]': W:1
            - button "G4.1 OCR Scan RDY Batch Rescan Parallel RapidOCR worker pool Reassemble wrapped chunks ON_ZERO_GAPS_EOF R:1 W:1" [ref=e679] [cursor=pointer]:
              - generic [ref=e680]:
                - generic [ref=e681]: G4.1
                - generic [ref=e682]: OCR Scan
                - generic [ref=e683]: RDY
              - generic "Batch Rescan" [ref=e686]
              - generic [ref=e687]:
                - generic "Parallel RapidOCR worker pool (batch_rapidocr)" [ref=e690]: Parallel RapidOCR worker pool
                - generic "Reassemble wrapped chunks (merge_wrap_lines)" [ref=e693]: Reassemble wrapped chunks
              - generic [ref=e694]:
                - generic [ref=e695]: ON_ZERO_GAPS_EOF
                - generic [ref=e696]:
                  - 'generic "Reads from: store_frames" [ref=e697]': R:1
                  - 'generic "Writes to: store_document_lines" [ref=e698]': W:1
            - button "G4.2 AI OCR RDY MiniCPM-V MiniCPM-V / Gemini precision Hard-frame crop escalation ON_BATCH_OCR R:1 W:1" [ref=e699] [cursor=pointer]:
              - generic [ref=e700]:
                - generic [ref=e701]: G4.2
                - generic [ref=e702]: AI OCR
                - generic [ref=e703]: RDY
              - generic "MiniCPM-V" [ref=e706]
              - generic [ref=e707]:
                - generic "MiniCPM-V / Gemini precision (scan_minicpm)" [ref=e710]: MiniCPM-V / Gemini precision
                - generic "Hard-frame crop escalation (vision_escalate)" [ref=e713]: Hard-frame crop escalation
              - generic [ref=e714]:
                - generic [ref=e715]: ON_BATCH_OCR
                - generic [ref=e716]:
                  - 'generic "Reads from: store_frames" [ref=e717]': R:1
                  - 'generic "Writes to: store_document_lines" [ref=e718]': W:1
            - button "G4.3 Verify Position RDY Row Pos Verify 1:1 physical row slice lock Repair shifted/blank rows ON_OCR_READY R:2 W:1" [ref=e719] [cursor=pointer]:
              - generic [ref=e720]:
                - generic [ref=e721]: G4.3
                - generic [ref=e722]: Verify Position
                - generic [ref=e723]: RDY
              - generic "Row Pos Verify" [ref=e726]
              - generic [ref=e727]:
                - generic "1:1 physical row slice lock (verify_row_lock)" [ref=e730]: 1:1 physical row slice lock
                - generic "Repair shifted/blank rows (repair_row_shifts)" [ref=e733]: Repair shifted/blank rows
              - generic [ref=e734]:
                - generic [ref=e735]: ON_OCR_READY
                - generic [ref=e736]:
                  - 'generic "Reads from: store_frames, store_document_lines" [ref=e737]': R:2
                  - 'generic "Writes to: store_document_lines" [ref=e738]': W:1
            - 'button "G4.4 Verify File Type RDY ### & CODESCAN Detect ### N. path & START/END tags Verify type/size/lines/chars vs _map.md ON_POS_LOCKED R:2 W:2" [ref=e739] [cursor=pointer]':
              - generic [ref=e740]:
                - generic [ref=e741]: G4.4
                - generic [ref=e742]: Verify File Type
                - generic [ref=e743]: RDY
              - generic "### & CODESCAN" [ref=e746]
              - generic [ref=e747]:
                - 'generic "Detect ### N. path & START/END tags (parse_codescan_tags)" [ref=e750]': "Detect ### N. path & START/END tags"
                - generic "Verify type/size/lines/chars vs _map.md (verify_map_attrs)" [ref=e753]: Verify type/size/lines/chars vs _map.md
              - generic [ref=e754]:
                - generic [ref=e755]: ON_POS_LOCKED
                - generic [ref=e756]:
                  - 'generic "Reads from: store_document_lines, store_bundle_maps" [ref=e757]': R:2
                  - 'generic "Writes to: store_verification_runs, store_sessions_projects" [ref=e758]': W:2
            - button "G4.5 Stitch / Reproduce RDY Reconstruct File-type specialist & PNG mismatch repair Stitch 100% .md & auto-chain part/G5 ON_ATTRS_CHECKED R:3 W:2" [ref=e759] [cursor=pointer]:
              - generic [ref=e760]:
                - generic [ref=e761]: G4.5
                - generic [ref=e762]: Stitch / Reproduce
                - generic [ref=e763]: RDY
              - generic "Reconstruct" [ref=e766]
              - generic [ref=e767]:
                - generic "File-type specialist & PNG mismatch repair (reconcile_from_png)" [ref=e770]: File-type specialist & PNG mismatch repair
                - generic "Stitch 100% .md & auto-chain part/G5 (export_markdown)" [ref=e773]: Stitch 100% .md & auto-chain part/G5
              - generic [ref=e774]:
                - generic [ref=e775]: ON_ATTRS_CHECKED
                - generic [ref=e776]:
                  - 'generic "Reads from: store_document_lines, store_frames, store_bundle_maps" [ref=e777]': R:3
                  - 'generic "Writes to: store_document_lines, store_verification_runs" [ref=e778]': W:2
            - button "G5.1 Parse VFS RDY VFS Tags Extract VFS tree from tags Pre-compile OCR symbol fix Part→File→Gutter lineage ON_100%_EOF R:2 W:1" [ref=e779] [cursor=pointer]:
              - generic [ref=e780]:
                - generic [ref=e781]: G5.1
                - generic [ref=e782]: Parse VFS
                - generic [ref=e783]: RDY
              - generic "VFS Tags" [ref=e786]
              - generic [ref=e787]:
                - generic "Extract VFS tree from tags (parse_vfs_tree)" [ref=e790]: Extract VFS tree from tags
                - generic "Pre-compile OCR symbol fix (precompile_ocr_fix)" [ref=e793]: Pre-compile OCR symbol fix
                - generic "Part→File→Gutter lineage (build_lineage)" [ref=e796]: Part→File→Gutter lineage
              - generic [ref=e797]:
                - generic [ref=e798]: ON_100%_EOF
                - generic [ref=e799]:
                  - 'generic "Reads from: store_document_lines, store_bundle_maps" [ref=e800]': R:2
                  - 'generic "Writes to: store_vfs_sandbox" [ref=e801]': W:1
            - button "G5.2 Verify AST RDY TS Check Real Node TS AST compile Auto-heal from PNG crops Compute OCR vs Fix scores ON_VFS_READY R:2 W:2" [ref=e802] [cursor=pointer]:
              - generic [ref=e803]:
                - generic [ref=e804]: G5.2
                - generic [ref=e805]: Verify AST
                - generic [ref=e806]: RDY
              - generic "TS Check" [ref=e809]
              - generic [ref=e810]:
                - generic "Real Node TS AST compile (ts_ast_check)" [ref=e813]: Real Node TS AST compile
                - generic "Auto-heal from PNG crops (heal_syntax_crop)" [ref=e816]: Auto-heal from PNG crops
                - generic "Compute OCR vs Fix scores (compute_scores)" [ref=e819]: Compute OCR vs Fix scores
              - generic [ref=e820]:
                - generic [ref=e821]: ON_VFS_READY
                - generic [ref=e822]:
                  - 'generic "Reads from: store_vfs_sandbox, store_frames" [ref=e823]': R:2
                  - 'generic "Writes to: store_vfs_sandbox, store_verification_runs" [ref=e824]': W:2
            - button "G5.3 Sandbox IDE RDY Monaco IDE Write VFS to storage/sandbox Publish Diff & Monaco IDE Certify 100% reproduction ON_AST_PASS R:1 W:1" [ref=e825] [cursor=pointer]:
              - generic [ref=e826]:
                - generic [ref=e827]: G5.3
                - generic [ref=e828]: Sandbox IDE
                - generic [ref=e829]: RDY
              - generic "Monaco IDE" [ref=e832]
              - generic [ref=e833]:
                - generic "Write VFS to storage/sandbox (materialize_vfs)" [ref=e836]: Write VFS to storage/sandbox
                - generic "Publish Diff & Monaco IDE (publish_sandbox)" [ref=e839]: Publish Diff & Monaco IDE
                - generic "Certify 100% reproduction (certify_bundle)" [ref=e842]: Certify 100% reproduction
              - generic [ref=e843]:
                - generic [ref=e844]: ON_AST_PASS
                - generic [ref=e845]:
                  - 'generic "Reads from: store_vfs_sandbox" [ref=e846]': R:1
                  - 'generic "Writes to: store_vfs_sandbox" [ref=e847]': W:1
            - 'button "R.R Auth & Recovery RDY Tracking Guard PIN 2992 GUARD: ARMED (0/1) 1. Line & Content Tracking Check PENDING 2. Phone & Desktop Corporate Portal Audit PENDING 3. Guarded Teams PIN (2992) & Lockout Breaker PENDING 4. Restore Editor Window & Visual Modes PENDING 5. Re-Verify Tracking & Align Frontier PENDING ON_TRACKING_LOST R:1 W:1" [ref=e848] [cursor=pointer]':
              - generic [ref=e849]:
                - generic [ref=e850]: R.R
                - generic [ref=e851]: Auth & Recovery
                - generic [ref=e852]: RDY
              - generic "Tracking Guard" [ref=e855]
              - generic [ref=e856]:
                - generic [ref=e857]: "PIN 2992 GUARD: ARMED (0/1)"
                - generic [ref=e862]:
                  - generic [ref=e865]: 1. Line & Content Tracking Check
                  - generic [ref=e866]: PENDING
                - generic [ref=e867]:
                  - generic [ref=e870]: 2. Phone & Desktop Corporate Portal Audit
                  - generic [ref=e871]: PENDING
                - generic [ref=e872]:
                  - generic [ref=e875]: 3. Guarded Teams PIN (2992) & Lockout Breaker
                  - generic [ref=e876]: PENDING
                - generic [ref=e877]:
                  - generic [ref=e880]: 4. Restore Editor Window & Visual Modes
                  - generic [ref=e881]: PENDING
                - generic [ref=e882]:
                  - generic [ref=e885]: 5. Re-Verify Tracking & Align Frontier
                  - generic [ref=e886]: PENDING
              - generic [ref=e887]:
                - generic [ref=e888]: ON_TRACKING_LOST
                - generic [ref=e889]:
                  - 'generic "Reads from: store_dag_config" [ref=e890]': R:1
                  - 'generic "Writes to: store_dag_config" [ref=e891]': W:1
            - generic "sessions & projects (sessions · projects · session_projects) — Hover to highlight R/W DAG connections" [ref=e892]:
              - generic [ref=e899]:
                - generic [ref=e900]: sessions & projects
                - generic [ref=e901]: SQLite
              - generic "sessions · projects · session_projects" [ref=e902]
              - generic [ref=e903]:
                - generic [ref=e904]: 1 proj · 1 sess
                - generic [ref=e905]: "Active: active · Target 100L"
              - generic [ref=e906]: 4W · 4R links
            - button "bundle_maps & index Session DB bundle_maps · map_parts · map_files 1 map · 2 parts 0 indexed files in _map.md 4W · 3R links Map Inspector" [ref=e908] [cursor=pointer]:
              - generic [ref=e915]:
                - generic [ref=e916]: bundle_maps & index
                - generic [ref=e917]: Session DB
              - generic "bundle_maps · map_parts · map_files" [ref=e918]
              - generic [ref=e919]:
                - generic [ref=e920]: 1 map · 2 parts
                - generic [ref=e921]: 0 indexed files in _map.md
              - generic [ref=e922]:
                - generic [ref=e923]: 4W · 3R links
                - generic [ref=e924]: Map Inspector
            - button "frames & PNG store SQLite + Disk frames · frame_images · storage/frames/ 2 PNGs (0 B) 2 ok · 0 err · Pg 1 5W · 6R links Live Viewport" [ref=e929] [cursor=pointer]:
              - generic [ref=e934]:
                - generic [ref=e935]: frames & PNG store
                - generic [ref=e936]: SQLite + Disk
              - generic "frames · frame_images · storage/frames/" [ref=e937]
              - generic [ref=e938]:
                - generic [ref=e939]: 2 PNGs (0 B)
                - generic [ref=e940]: 2 ok · 0 err · Pg 1
              - generic [ref=e941]:
                - generic [ref=e942]: 5W · 6R links
                - generic [ref=e943]: Live Viewport
            - button "document_lines SQLite document_lines · session_reproduced_md 50 / 50 verified Max Ln 0 (50% EOF) 4W · 3R links Verified Lines" [ref=e948] [cursor=pointer]:
              - generic [ref=e955]:
                - generic [ref=e956]: document_lines
                - generic [ref=e957]: SQLite
              - generic "document_lines · session_reproduced_md" [ref=e958]
              - generic [ref=e959]:
                - generic [ref=e960]: 50 / 50 verified
                - generic [ref=e961]: Max Ln 0 (50% EOF)
              - generic [ref=e962]:
                - generic [ref=e963]: 4W · 3R links
                - generic [ref=e964]: Verified Lines
            - button "file_verification_runs Session DB file_verification_runs · codescan_audit 0/0 files matched 0 swarm runs · 0 repro .md 3W · 1R links" [ref=e969] [cursor=pointer]:
              - generic [ref=e976]:
                - generic [ref=e977]: file_verification_runs
                - generic [ref=e978]: Session DB
              - generic "file_verification_runs · codescan_audit" [ref=e979]
              - generic [ref=e980]:
                - generic [ref=e981]: 0/0 files matched
                - generic [ref=e982]: 0 swarm runs · 0 repro .md
              - generic [ref=e983]: 3W · 1R links
            - button "vfs_files & sandbox SQLite + Disk vfs_files · storage/sandbox/ 0 VFS · 0 AST ok 0 syntax error(s) 3W · 2R links Sandbox IDE" [ref=e985] [cursor=pointer]:
              - generic [ref=e990]:
                - generic [ref=e991]: vfs_files & sandbox
                - generic [ref=e992]: SQLite + Disk
              - generic "vfs_files · storage/sandbox/" [ref=e993]
              - generic [ref=e994]:
                - generic [ref=e995]: 0 VFS · 0 AST ok
                - generic [ref=e996]: 0 syntax error(s)
              - generic [ref=e997]:
                - generic [ref=e998]: 3W · 2R links
                - generic [ref=e999]: Sandbox IDE
            - button "dag_config & telemetry SQLite + WS dag_config_values · dag_edges · telemetry 0/25 edges · 0 cfg 2 device profiles · 0 live events 4W · 4R links" [ref=e1004] [cursor=pointer]:
              - generic [ref=e1011]:
                - generic [ref=e1012]: dag_config & telemetry
                - generic [ref=e1013]: SQLite + WS
              - generic "dag_config_values · dag_edges · telemetry" [ref=e1014]
              - generic [ref=e1015]:
                - generic [ref=e1016]: 0/25 edges · 0 cfg
                - generic [ref=e1017]: 2 device profiles · 0 live events
              - generic [ref=e1018]: 4W · 4R links
          - generic [ref=e1020]:
            - generic [ref=e1021]: LIVE OPS
            - generic [ref=e1025]:
              - generic [ref=e1026]: Write
              - generic [ref=e1028]: Read
              - generic [ref=e1030]: Trigger / Detour
              - generic [ref=e1032]: Drag Pan · Scroll Zoom
            - generic [ref=e1037]: Hover SQLite Stores to trace R/W edges · Click Nodes for SQL config & isolated run
    - navigation "Primary Workspaces and Lower-Level Views" [ref=e1041]:
      - tablist "Workspace Modes" [ref=e1042]:
        - generic [ref=e1043]: VIEWS
        - tab "Capture" [selected] [ref=e1044] [cursor=pointer]
        - tab "OCR" [ref=e1051] [cursor=pointer]
        - tab "Sandbox" [ref=e1060] [cursor=pointer]
      - generic "Lower-Level Fly-Out Drawers" [ref=e1069]:
        - generic [ref=e1070]: FLYOUT
        - button "Sub-Views" [ref=e1071] [cursor=pointer]
        - button "Live Cam" [ref=e1074] [cursor=pointer]
        - button "Lines" [ref=e1078] [cursor=pointer]
        - button "Trace" [disabled] [ref=e1082]
        - button "Map" [ref=e1086] [cursor=pointer]
  - 'button "TELEMETRY | STANDBY | Tracing: Node 1 | 10ms | 0 tok" [ref=e1093] [cursor=pointer]':
    - generic [ref=e1096]: TELEMETRY
    - generic [ref=e1097]: "|"
    - generic [ref=e1098]: STANDBY
    - generic [ref=e1099]: "|"
    - generic [ref=e1100]: "Tracing: Node 1"
    - generic [ref=e1101]: "|"
    - generic [ref=e1102]: 10ms
    - generic [ref=e1103]: "|"
    - generic [ref=e1104]: 0 tok
    - generic [ref=e1105]:
      - button "Restore window" [ref=e1106]
      - button "Maximize directly to Full Window Dashboard" [ref=e1109]
```

# Test source

```ts
  144 |     const mockProjects = [
  145 |       {
  146 |         id: 'proj_bundle_p1',
  147 |         name: 'InsuranceApp_part1.md',
  148 |         bundle_id: 'bundle_insurance_e2e',
  149 |         bundle_name: 'InsuranceApp',
  150 |         part_number: 1,
  151 |         total_parts: 2,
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
> 244 |       await collapsedRail.click();
      |                           ^ Error: locator.click: Test timeout of 30000ms exceeded.
  245 |     }
  246 | 
  247 |     // Switch to OCR Line Inspector mode
  248 |     await page.getByRole('tab', { name: /OCR Line Inspector/i }).click();
  249 | 
  250 |     // Click Part 2 chip in the left sidebar strip
  251 |     const part2Chip = page.getByTestId('strip-part-chip-2');
  252 |     await expect(part2Chip).toBeVisible({ timeout: 10000 });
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