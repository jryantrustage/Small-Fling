# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: backend-recovery.spec.ts >> FastAPI Backend Unreachable (HTTP 503) Reproduction & Recovery >> reproduces HTTP 503 outage, engages offline circuit-breaker, and auto-recovers on HTTP 200
- Location: e2e\backend-recovery.spec.ts:4:3

# Error details

```
Error: expect(received).toBe(expected) // Object.is equality

Expected: 200
Received: 503
```

# Page snapshot

```yaml
- generic [ref=e3]:
  - banner [ref=e4]:
    - generic [ref=e5]:
      - generic [ref=e6]:
        - button "Toggle Projects & Frames Explorer" [ref=e7] [cursor=pointer]
        - heading "Rehydrate" [level=1] [ref=e11]
      - button "sess_f2ca4 1" [ref=e14] [cursor=pointer]:
        - generic [ref=e20]: sess_f2ca4
        - generic [ref=e21]: "1"
    - generic [ref=e22]:
      - generic [ref=e23]: Ready · Click New or select a project
      - button "Capture & DAG Flow" [ref=e25] [cursor=pointer]
    - generic [ref=e31]:
      - button "P10 · HUD" [ref=e33] [cursor=pointer]
      - generic "Switch between Headless Speed and Live Monitor" [ref=e40]:
        - button "Headless" [ref=e41] [cursor=pointer]
        - button "Live" [ref=e43] [cursor=pointer]
      - generic "Click to toggle telemetry & event drawer" [ref=e45] [cursor=pointer]:
        - generic [ref=e46]: Ln 0
        - generic [ref=e47]: /
        - generic [ref=e48]: —
        - generic [ref=e49]: ·
        - generic [ref=e50]: 0%
      - button "Run Pipeline" [ref=e52] [cursor=pointer]
      - button "Settings" [ref=e54] [cursor=pointer]
  - generic [ref=e59]:
    - complementary "Click to expand Projects & Multi-Part Bundles Left Sidebar" [ref=e60] [cursor=pointer]:
      - button "Expand Projects Left Sidebar" [ref=e61]
      - generic [ref=e65]: PROJECTS & FRAMES (0)
    - main [ref=e73]:
      - region "Comprehensive Operational DAG Flow Canvas" [ref=e75]:
        - generic [ref=e76]:
          - generic [ref=e77]:
            - generic [ref=e78]: ALL-INCLUSIVE PIPELINE DAG · 5 GROUPS · 22 NODES · 7 STORES
            - tablist "DAG Stage Scope" [ref=e81]:
              - tab "All" [selected] [ref=e82] [cursor=pointer]
              - tab "G1 Map" [ref=e83] [cursor=pointer]
              - tab "G2 Init" [ref=e84] [cursor=pointer]
              - tab "G3 Capture" [ref=e85] [cursor=pointer]
              - tab "G4 OCR" [ref=e86] [cursor=pointer]
              - tab "G5 IDE" [ref=e87] [cursor=pointer]
              - tab "R Guard" [ref=e88] [cursor=pointer]
          - generic [ref=e89]:
            - generic "DAG Layers" [ref=e90]:
              - button "Triggers" [ref=e91] [cursor=pointer]
              - button "Actions" [ref=e95] [cursor=pointer]
              - button "Stores" [ref=e99] [cursor=pointer]
              - button "Loops" [ref=e105] [cursor=pointer]
            - generic [ref=e110]:
              - button "Zoom Out" [ref=e111] [cursor=pointer]
              - generic [ref=e115]: 68%
              - button "Zoom In" [ref=e116] [cursor=pointer]
              - button "Fit" [ref=e120] [cursor=pointer]
            - generic [ref=e127]:
              - button "Live Cam" [ref=e128] [cursor=pointer]
              - button "Lines (0)" [ref=e132] [cursor=pointer]
              - button "OCR" [ref=e136] [cursor=pointer]
              - button "IDE" [ref=e143] [cursor=pointer]
        - generic [ref=e150]:
          - generic: LAYER 1 · TRIGGERS, HARDWARE BUS & SEMAPHORES
          - generic: LAYER 2 · ACQUISITION, INITIALIZATION & FAST CAPTURE (G1 ➔ G2 ➔ G3)
          - generic: LAYER 3 · DECOUPLED OCR, REPRODUCTION, ANALYZER IDE & RECOVERY DETOUR (G4 ➔ G5 · R)
          - generic: LAYER 4 · LIVE DATA TABLE STORES & ARTIFACT PERSISTENCE (SQLITE · SESSION DB · DISK)
          - img [aria-hidden]:
            - generic: SKIP
            - generic: NEXT PG
            - generic: NEXT PART
            - generic: RECOVERED
          - button "G1 → G2" [ref=e151] [cursor=pointer]
          - button "G2 → G3" [ref=e154] [cursor=pointer]
          - button "0-GAP · G3 → G4" [ref=e157] [cursor=pointer]
          - button "G4 → G5" [ref=e160] [cursor=pointer]
          - button "G3 → R" [ref=e163] [cursor=pointer]
          - button "Pipeline Entry & Auto-New ARMED New · Detect Map · Resume · API Click New or Detect Map" [ref=e166] [cursor=pointer]:
            - generic [ref=e167]:
              - generic [ref=e171]: Pipeline Entry & Auto-New
              - generic [ref=e172]: ARMED
            - generic [ref=e173]: New · Detect Map · Resume · API
            - generic [ref=e174]: Click New or Detect Map
          - button "ADB / HID Hardware Bus ONLINE Display Mirror · Ctrl+End · DPAD · IME Desktop 1080p · IME GUARDED · Pg 1" [ref=e175] [cursor=pointer]:
            - generic [ref=e176]:
              - generic [ref=e180]: ADB / HID Hardware Bus
              - generic [ref=e181]: ONLINE
            - generic [ref=e182]: Display Mirror · Ctrl+End · DPAD · IME
            - generic [ref=e183]: Desktop 1080p · IME GUARDED · Pg 1
          - button "0-Gap & Qualifier Semaphore OPEN Pre-OCR 0-Gap Gate · Loopback Trigger Pre-OCR 0-Gap Gate Armed" [ref=e184] [cursor=pointer]:
            - generic [ref=e185]:
              - generic [ref=e191]: 0-Gap & Qualifier Semaphore
              - generic [ref=e192]: OPEN
            - generic [ref=e193]: Pre-OCR 0-Gap Gate · Loopback Trigger
            - generic [ref=e194]: Pre-OCR 0-Gap Gate Armed
          - 'button "Tracking-Loss & PIN 2992 Breaker ARMED 0/1 Phone Display #0 · Corporate Portal Auth PIN 2992 Breaker · Attempts 0/1" [ref=e195] [cursor=pointer]':
            - generic [ref=e196]:
              - generic [ref=e201]: Tracking-Loss & PIN 2992 Breaker
              - generic [ref=e202]: ARMED 0/1
            - generic [ref=e203]: "Phone Display #0 · Corporate Portal Auth"
            - generic [ref=e204]: PIN 2992 Breaker · Attempts 0/1
          - button "EOF Completion & Auto-Chain WATCHING 100% Attr Match · Part 1..N → G5 IDE 0/0 files · Auto-Chain → G5 IDE" [ref=e205] [cursor=pointer]:
            - generic [ref=e206]:
              - generic [ref=e213]: EOF Completion & Auto-Chain
              - generic [ref=e214]: WATCHING
            - generic [ref=e215]: 100% Attr Match · Part 1..N → G5 IDE
            - generic [ref=e216]: 0/0 files · Auto-Chain → G5 IDE
          - generic [ref=e218]:
            - generic [ref=e219]:
              - generic [ref=e221]: G1 · Bundle & Map Acquisition (_map.md)
              - generic [ref=e222]: decoupled_capture_then_ocr
            - generic [ref=e223]:
              - button "Configure dynamic SQL parameters for G1 · Bundle & Map Acquisition (_map.md)" [ref=e224] [cursor=pointer]
              - button "Run" [ref=e226] [cursor=pointer]
          - generic [ref=e231]:
            - generic [ref=e232]: G2 · Init Part
            - generic [ref=e235]:
              - button "Configure dynamic SQL parameters for G2 · Init Part" [ref=e236] [cursor=pointer]
              - button "Run" [ref=e238] [cursor=pointer]
          - generic [ref=e243]:
            - generic [ref=e244]:
              - generic [ref=e246]: G3 · Capture & Zero-Skip Alignment (Fast Burst)
              - generic [ref=e247]: decoupled_burst_capture
            - generic [ref=e248]:
              - button "Configure dynamic SQL parameters for G3 · Capture & Zero-Skip Alignment (Fast Burst)" [ref=e249] [cursor=pointer]
              - button "Run" [ref=e251] [cursor=pointer]
          - generic [ref=e256]:
            - generic [ref=e257]:
              - generic [ref=e259]: G4 · Decoupled OCR Scan, Verify & Stitch / Reproduce
              - generic [ref=e260]: batched_parallel_ocr
            - generic [ref=e261]:
              - button "Configure dynamic SQL parameters for G4 · Decoupled OCR Scan, Verify & Stitch / Reproduce" [ref=e262] [cursor=pointer]
              - button "Run" [ref=e264] [cursor=pointer]
          - generic [ref=e269]:
            - generic [ref=e270]:
              - generic [ref=e272]: G5 · Analyzer, AST & Sandbox IDE
              - generic [ref=e273]: memfs_ts_ast_heal
            - generic [ref=e274]:
              - button "Configure dynamic SQL parameters for G5 · Analyzer, AST & Sandbox IDE" [ref=e275] [cursor=pointer]
              - button "Run" [ref=e277] [cursor=pointer]
          - generic [ref=e282]:
            - generic [ref=e283]:
              - generic [ref=e285]: R · Recovery Detour
              - generic [ref=e286]: pin_2992_guard
            - generic [ref=e287]:
              - button "Configure dynamic SQL parameters for R · Recovery Detour" [ref=e288] [cursor=pointer]
              - button "Run" [ref=e290] [cursor=pointer]
          - button "G1.1 Detect Bundle RDY Discover _map.md & Split Parts 1..N Discover _map.md & parts Fullscreen · Dark · Edit Build Part 1..N queue ON_START R:1 W:1" [ref=e294] [cursor=pointer]:
            - generic [ref=e295]:
              - generic [ref=e296]: G1.1
              - generic [ref=e297]: Detect Bundle
              - generic [ref=e298]: RDY
            - generic "Discover _map.md & Split Parts 1..N" [ref=e301]
            - generic [ref=e302]:
              - generic "Discover _map.md & parts (predetermine_bundle)" [ref=e305]: Discover _map.md & parts
              - generic "Fullscreen · Dark · Edit (prepare_editor)" [ref=e308]: Fullscreen · Dark · Edit
              - generic "Build Part 1..N queue (queue_parts)" [ref=e311]: Build Part 1..N queue
            - generic [ref=e312]:
              - generic [ref=e313]: ON_START
              - generic [ref=e314]:
                - 'generic "Reads from: store_sessions_projects" [ref=e315]': R:1
                - 'generic "Writes to: store_sessions_projects" [ref=e316]': W:1
          - button "G1.2 Image Capture RDY Decoupled Fast Map Capture & Hydration Burst _map.md PNGs Parse map.json & hydrate ON_BUNDLE_MAP R:1 W:2" [ref=e317] [cursor=pointer]:
            - generic [ref=e318]:
              - generic [ref=e319]: G1.2
              - generic [ref=e320]: Image Capture
              - generic [ref=e321]: RDY
            - generic "Decoupled Fast Map Capture & Hydration" [ref=e324]
            - generic [ref=e325]:
              - generic "Burst _map.md PNGs (scan_bundle_map)" [ref=e328]: Burst _map.md PNGs
              - generic "Parse map.json & hydrate (parse_bundle_map)" [ref=e331]: Parse map.json & hydrate
            - generic [ref=e332]:
              - generic [ref=e333]: ON_BUNDLE_MAP
              - generic [ref=e334]:
                - 'generic "Reads from: store_sessions_projects" [ref=e335]': R:1
                - 'generic "Writes to: store_bundle_maps, store_frames" [ref=e336]': W:2
          - button "G1.3 Gutter Alignment RDY Bottom->Top Alignment • Immediate Up-Arrow • 0 Gaps Fast gutter probe (~100ms) 0-Gap gate & surgical fill ON_MAP_CAPTURED R:1 W:1" [ref=e337] [cursor=pointer]:
            - generic [ref=e338]:
              - generic [ref=e339]: G1.3
              - generic [ref=e340]: Gutter Alignment
              - generic [ref=e341]: RDY
            - generic "Bottom->Top Alignment • Immediate Up-Arrow • 0 Gaps" [ref=e344]
            - generic [ref=e345]:
              - generic "Fast gutter probe (~100ms) (probe_gutter_fast)" [ref=e348]: Fast gutter probe (~100ms)
              - generic "0-Gap gate & surgical fill (compute_missing)" [ref=e351]: 0-Gap gate & surgical fill
            - generic [ref=e352]:
              - generic [ref=e353]: ON_MAP_CAPTURED
              - generic [ref=e354]:
                - 'generic "Reads from: store_frames" [ref=e355]': R:1
                - 'generic "Writes to: store_bundle_maps" [ref=e356]': W:1
          - button "G1.4 Map Structure RDY Hydrate Nested directoryStructure [Lstart-Lend] Hydrate directoryStructure [L..L] Correlate filesInPart counts ON_ZERO_GAPS R:1 W:1" [ref=e357] [cursor=pointer]:
            - generic [ref=e358]:
              - generic [ref=e359]: G1.4
              - generic [ref=e360]: Map Structure
              - generic [ref=e361]: RDY
            - generic "Hydrate Nested directoryStructure [Lstart-Lend]" [ref=e364]
            - generic [ref=e365]:
              - generic "Hydrate directoryStructure [L..L] (extract_dir_tree)" [ref=e368]: Hydrate directoryStructure [L..L]
              - generic "Correlate filesInPart counts (correlate_parts)" [ref=e371]: Correlate filesInPart counts
            - generic [ref=e372]:
              - generic [ref=e373]: ON_ZERO_GAPS
              - generic [ref=e374]:
                - 'generic "Reads from: store_bundle_maps" [ref=e375]': R:1
                - 'generic "Writes to: store_bundle_maps" [ref=e376]': W:1
          - button "G1.5 Verify File Type RDY Hydrate code_scan_index • Stop at MAP_END Hydrate code_scan_index JSON Hard stop at CODESCAN_MAP_END ON_DIR_TREE R:1 W:2" [ref=e377] [cursor=pointer]:
            - generic [ref=e378]:
              - generic [ref=e379]: G1.5
              - generic [ref=e380]: Verify File Type
              - generic [ref=e381]: RDY
            - generic "Hydrate code_scan_index • Stop at MAP_END" [ref=e384]
            - generic [ref=e385]:
              - generic "Hydrate code_scan_index JSON (hydrate_index)" [ref=e388]: Hydrate code_scan_index JSON
              - generic "Hard stop at CODESCAN_MAP_END (stop_gate_map_end)" [ref=e391]: Hard stop at CODESCAN_MAP_END
            - generic [ref=e392]:
              - generic [ref=e393]: ON_DIR_TREE
              - generic [ref=e394]:
                - 'generic "Reads from: store_bundle_maps" [ref=e395]': R:1
                - 'generic "Writes to: store_bundle_maps, store_sessions_projects" [ref=e396]': W:2
          - button "G2.1 Calibrate EOF RDY HID Ctrl + End & Offline-Aware EOF Probe HID Ctrl+End physical jump Offline-aware EOF line probe G1 ➔ G2 R:2 W:1" [ref=e397] [cursor=pointer]:
            - generic [ref=e398]:
              - generic [ref=e399]: G2.1
              - generic [ref=e400]: Calibrate EOF
              - generic [ref=e401]: RDY
            - generic "HID Ctrl + End & Offline-Aware EOF Probe" [ref=e404]
            - generic [ref=e405]:
              - generic "HID Ctrl+End physical jump (send_hid_key)" [ref=e408]: HID Ctrl+End physical jump
              - generic "Offline-aware EOF line probe (probe_eof_lines)" [ref=e411]: Offline-aware EOF line probe
            - generic [ref=e412]:
              - generic [ref=e413]: G1 ➔ G2
              - generic [ref=e414]:
                - 'generic "Reads from: store_sessions_projects, store_dag_config" [ref=e415]': R:2
                - 'generic "Writes to: store_sessions_projects" [ref=e416]': W:1
          - 'button "G2.2 Flip to Home RDY HID Ctrl + Home & Verify Line 1 Top HID Ctrl+Home to Line 1 Verify Line #1 top gutter ON_EOF_READY R:1 W:1" [ref=e417] [cursor=pointer]':
            - generic [ref=e418]:
              - generic [ref=e419]: G2.2
              - generic [ref=e420]: Flip to Home
              - generic [ref=e421]: RDY
            - generic "HID Ctrl + Home & Verify Line 1 Top" [ref=e424]
            - generic [ref=e425]:
              - generic "HID Ctrl+Home to Line 1 (send_hid_key)" [ref=e428]: HID Ctrl+Home to Line 1
              - 'generic "Verify Line #1 top gutter (detect_top_line)" [ref=e431]': "Verify Line #1 top gutter"
            - generic [ref=e432]:
              - generic [ref=e433]: ON_EOF_READY
              - generic [ref=e434]:
                - 'generic "Reads from: store_sessions_projects" [ref=e435]': R:1
                - 'generic "Writes to: store_dag_config" [ref=e436]': W:1
          - button "G3.1 Image Capture RDY Lossless PNG • Modal / Fullscreen / Dup Guards Lossless 1080p PNG capture Dismiss modals & □ maximize Viewport hash & MAD dup guard LOOP_ENTRY R:1 W:1" [ref=e437] [cursor=pointer]:
            - generic [ref=e438]:
              - generic [ref=e439]: G3.1
              - generic [ref=e440]: Image Capture
              - generic [ref=e441]: RDY
            - generic "Lossless PNG • Modal / Fullscreen / Dup Guards" [ref=e444]
            - generic [ref=e445]:
              - generic "Lossless 1080p PNG capture (capture_external)" [ref=e448]: Lossless 1080p PNG capture
              - generic "Dismiss modals & □ maximize (dismiss_modals)" [ref=e451]: Dismiss modals & □ maximize
              - generic "Viewport hash & MAD dup guard (dup_mad_guard)" [ref=e454]: Viewport hash & MAD dup guard
            - generic [ref=e455]:
              - generic [ref=e456]: LOOP_ENTRY
              - generic [ref=e457]:
                - 'generic "Reads from: store_dag_config" [ref=e458]': R:1
                - 'generic "Writes to: store_frames" [ref=e459]': W:1
          - button "G3.2 Gutter Alignment RDY Fast Gutter Probe • Caret Tracker • 0-Gap Rollback Gutter bounds + 2ms caret row Up-Arrow overshoot rollback Monotonic frontier guard ON_FRAME R:1 W:1" [ref=e460] [cursor=pointer]:
            - generic [ref=e461]:
              - generic [ref=e462]: G3.2
              - generic [ref=e463]: Gutter Alignment
              - generic [ref=e464]: RDY
            - generic "Fast Gutter Probe • Caret Tracker • 0-Gap Rollback" [ref=e467]
            - generic [ref=e468]:
              - generic "Gutter bounds + 2ms caret row (probe_gutter)" [ref=e471]: Gutter bounds + 2ms caret row
              - generic "Up-Arrow overshoot rollback (gutter_rollback)" [ref=e474]: Up-Arrow overshoot rollback
              - generic "Monotonic frontier guard (frontier_guard)" [ref=e477]: Monotonic frontier guard
            - generic [ref=e478]:
              - generic [ref=e479]: ON_FRAME
              - generic [ref=e480]:
                - 'generic "Reads from: store_frames" [ref=e481]': R:1
                - 'generic "Writes to: store_frames" [ref=e482]': W:1
          - button "G3.3 Word-Wrap Alignment RDY Non-Gutter Content • Anchor & Visual-Row Stride 0-Gutter word-wrap detector Text anchor & 20-row stride Pixel-diff forward progress gate ON_GUTTER_OK R:1 W:1" [ref=e483] [cursor=pointer]:
            - generic [ref=e484]:
              - generic [ref=e485]: G3.3
              - generic [ref=e486]: Word-Wrap Alignment
              - generic [ref=e487]: RDY
            - generic "Non-Gutter Content • Anchor & Visual-Row Stride" [ref=e490]
            - generic [ref=e491]:
              - generic "0-Gutter word-wrap detector (detect_line_wrap)" [ref=e494]: 0-Gutter word-wrap detector
              - generic "Text anchor & 20-row stride (wrap_anchor_stride)" [ref=e497]: Text anchor & 20-row stride
              - generic "Pixel-diff forward progress gate (viewport_changed)" [ref=e500]: Pixel-diff forward progress gate
            - generic [ref=e501]:
              - generic [ref=e502]: ON_GUTTER_OK
              - generic [ref=e503]:
                - 'generic "Reads from: store_frames" [ref=e504]': R:1
                - 'generic "Writes to: store_frames" [ref=e505]': W:1
          - button "G3.4 Gap Backtrack RDY Up-Arrow • PageUp • Wrap Anchor Recovery Up-Arrow / PageUp gap backtrack Wrap reference anchor rollback Hard 0-skip refusal gate ON_SKIP_CHECK R:1 W:1" [ref=e506] [cursor=pointer]:
            - generic [ref=e507]:
              - generic [ref=e508]: G3.4
              - generic [ref=e509]: Gap Backtrack
              - generic [ref=e510]: RDY
            - generic "Up-Arrow • PageUp • Wrap Anchor Recovery" [ref=e513]
            - generic [ref=e514]:
              - generic "Up-Arrow / PageUp gap backtrack (gutter_backtrack)" [ref=e517]: Up-Arrow / PageUp gap backtrack
              - generic "Wrap reference anchor rollback (wrap_backtrack)" [ref=e520]: Wrap reference anchor rollback
              - generic "Hard 0-skip refusal gate (refuse_gapped)" [ref=e523]: Hard 0-skip refusal gate
            - generic [ref=e524]:
              - generic [ref=e525]: ON_SKIP_CHECK
              - generic [ref=e526]:
                - 'generic "Reads from: store_frames" [ref=e527]': R:1
                - 'generic "Writes to: store_frames" [ref=e528]': W:1
          - button "G3.5 Flip Page RDY Calibrated Burst • Passive Settle • Offline EOF Calibrated DPAD_DOWN burst Passive settle & focus tap Offline-overlay EOF detector ON_0_SKIP R:1 W:1" [ref=e529] [cursor=pointer]:
            - generic [ref=e530]:
              - generic [ref=e531]: G3.5
              - generic [ref=e532]: Flip Page
              - generic [ref=e533]: RDY
            - generic "Calibrated Burst • Passive Settle • Offline EOF" [ref=e536]
            - generic [ref=e537]:
              - generic "Calibrated DPAD_DOWN burst (dispatch_step)" [ref=e540]: Calibrated DPAD_DOWN burst
              - generic "Passive settle & focus tap (wait_settle)" [ref=e543]: Passive settle & focus tap
              - generic "Offline-overlay EOF detector (offline_eof_check)" [ref=e546]: Offline-overlay EOF detector
            - generic [ref=e547]:
              - generic [ref=e548]: ON_0_SKIP
              - generic [ref=e549]:
                - 'generic "Reads from: store_dag_config" [ref=e550]': R:1
                - 'generic "Writes to: store_dag_config" [ref=e551]': W:1
          - button "G3.6 Verify Gate RDY Pre-OCR 0-Gap Audit • Surgical Fill • Qualifiers 1..EOF 0-Gap coverage audit Modal / PIN / IME qualifiers SEMAPHORE R:2 W:1" [ref=e552] [cursor=pointer]:
            - generic [ref=e553]:
              - generic [ref=e554]: G3.6
              - generic [ref=e555]: Verify Gate
              - generic [ref=e556]: RDY
            - generic "Pre-OCR 0-Gap Audit • Surgical Fill • Qualifiers" [ref=e559]
            - generic [ref=e560]:
              - generic "1..EOF 0-Gap coverage audit (audit_missing_ranges)" [ref=e563]: 1..EOF 0-Gap coverage audit
              - generic "Modal / PIN / IME qualifiers (evaluate_qualifiers)" [ref=e566]: Modal / PIN / IME qualifiers
            - generic [ref=e567]:
              - generic [ref=e568]: SEMAPHORE
              - generic [ref=e569]:
                - 'generic "Reads from: store_frames, store_sessions_projects" [ref=e570]': R:2
                - 'generic "Writes to: store_dag_config" [ref=e571]': W:1
          - button "G4.1 OCR Scan RDY Bounded Worker Pool • Row-Locked RapidOCR Parallel RapidOCR worker pool Reassemble wrapped chunks ON_ZERO_GAPS_EOF R:1 W:1" [ref=e572] [cursor=pointer]:
            - generic [ref=e573]:
              - generic [ref=e574]: G4.1
              - generic [ref=e575]: OCR Scan
              - generic [ref=e576]: RDY
            - generic "Bounded Worker Pool • Row-Locked RapidOCR" [ref=e579]
            - generic [ref=e580]:
              - generic "Parallel RapidOCR worker pool (batch_rapidocr)" [ref=e583]: Parallel RapidOCR worker pool
              - generic "Reassemble wrapped chunks (merge_wrap_lines)" [ref=e586]: Reassemble wrapped chunks
            - generic [ref=e587]:
              - generic [ref=e588]: ON_ZERO_GAPS_EOF
              - generic [ref=e589]:
                - 'generic "Reads from: store_frames" [ref=e590]': R:1
                - 'generic "Writes to: store_document_lines" [ref=e591]': W:1
          - button "G4.2 AI OCR RDY MiniCPM-V / Gemini Precision Pass MiniCPM-V / Gemini precision Hard-frame crop escalation ON_BATCH_OCR R:1 W:1" [ref=e592] [cursor=pointer]:
            - generic [ref=e593]:
              - generic [ref=e594]: G4.2
              - generic [ref=e595]: AI OCR
              - generic [ref=e596]: RDY
            - generic "MiniCPM-V / Gemini Precision Pass" [ref=e599]
            - generic [ref=e600]:
              - generic "MiniCPM-V / Gemini precision (scan_minicpm)" [ref=e603]: MiniCPM-V / Gemini precision
              - generic "Hard-frame crop escalation (vision_escalate)" [ref=e606]: Hard-frame crop escalation
            - generic [ref=e607]:
              - generic [ref=e608]: ON_BATCH_OCR
              - generic [ref=e609]:
                - 'generic "Reads from: store_frames" [ref=e610]': R:1
                - 'generic "Writes to: store_document_lines" [ref=e611]': W:1
          - button "G4.3 Verify Position RDY 1:1 Physical Row Position Verifier 1:1 physical row slice lock Repair shifted/blank rows ON_OCR_READY R:2 W:1" [ref=e612] [cursor=pointer]:
            - generic [ref=e613]:
              - generic [ref=e614]: G4.3
              - generic [ref=e615]: Verify Position
              - generic [ref=e616]: RDY
            - generic "1:1 Physical Row Position Verifier" [ref=e619]
            - generic [ref=e620]:
              - generic "1:1 physical row slice lock (verify_row_lock)" [ref=e623]: 1:1 physical row slice lock
              - generic "Repair shifted/blank rows (repair_row_shifts)" [ref=e626]: Repair shifted/blank rows
            - generic [ref=e627]:
              - generic [ref=e628]: ON_OCR_READY
              - generic [ref=e629]:
                - 'generic "Reads from: store_frames, store_document_lines" [ref=e630]': R:2
                - 'generic "Writes to: store_document_lines" [ref=e631]': W:1
          - 'button "G4.4 Verify File Type RDY ### N. `path` • Type / Size / Lines / Chars Detect ### N. path & START/END tags Verify type/size/lines/chars vs _map.md ON_POS_LOCKED R:2 W:2" [ref=e632] [cursor=pointer]':
            - generic [ref=e633]:
              - generic [ref=e634]: G4.4
              - generic [ref=e635]: Verify File Type
              - generic [ref=e636]: RDY
            - 'generic "### N. `path` • Type / Size / Lines / Chars" [ref=e639]'
            - generic [ref=e640]:
              - 'generic "Detect ### N. path & START/END tags (parse_codescan_tags)" [ref=e643]': "Detect ### N. path & START/END tags"
              - generic "Verify type/size/lines/chars vs _map.md (verify_map_attrs)" [ref=e646]: Verify type/size/lines/chars vs _map.md
            - generic [ref=e647]:
              - generic [ref=e648]: ON_POS_LOCKED
              - generic [ref=e649]:
                - 'generic "Reads from: store_document_lines, store_bundle_maps" [ref=e650]': R:2
                - 'generic "Writes to: store_verification_runs, store_sessions_projects" [ref=e651]': W:2
          - button "G4.5 Stitch / Reproduce RDY Overlap Merge • Steering Repair • Export File-type specialist & PNG mismatch repair Stitch 100% .md & auto-chain part/G5 ON_ATTRS_CHECKED R:3 W:2" [ref=e652] [cursor=pointer]:
            - generic [ref=e653]:
              - generic [ref=e654]: G4.5
              - generic [ref=e655]: Stitch / Reproduce
              - generic [ref=e656]: RDY
            - generic "Overlap Merge • Steering Repair • Export" [ref=e659]
            - generic [ref=e660]:
              - generic "File-type specialist & PNG mismatch repair (reconcile_from_png)" [ref=e663]: File-type specialist & PNG mismatch repair
              - generic "Stitch 100% .md & auto-chain part/G5 (export_markdown)" [ref=e666]: Stitch 100% .md & auto-chain part/G5
            - generic [ref=e667]:
              - generic [ref=e668]: ON_ATTRS_CHECKED
              - generic [ref=e669]:
                - 'generic "Reads from: store_document_lines, store_frames, store_bundle_maps" [ref=e670]': R:3
                - 'generic "Writes to: store_document_lines, store_verification_runs" [ref=e671]': W:2
          - button "G5.1 Parse VFS RDY Meta Tags • Lineage • OCR Substitutions Extract VFS tree from tags Pre-compile OCR symbol fix Part→File→Gutter lineage ON_100%_EOF R:2 W:1" [ref=e672] [cursor=pointer]:
            - generic [ref=e673]:
              - generic [ref=e674]: G5.1
              - generic [ref=e675]: Parse VFS
              - generic [ref=e676]: RDY
            - generic "Meta Tags • Lineage • OCR Substitutions" [ref=e679]
            - generic [ref=e680]:
              - generic "Extract VFS tree from tags (parse_vfs_tree)" [ref=e683]: Extract VFS tree from tags
              - generic "Pre-compile OCR symbol fix (precompile_ocr_fix)" [ref=e686]: Pre-compile OCR symbol fix
              - generic "Part→File→Gutter lineage (build_lineage)" [ref=e689]: Part→File→Gutter lineage
            - generic [ref=e690]:
              - generic [ref=e691]: ON_100%_EOF
              - generic [ref=e692]:
                - 'generic "Reads from: store_document_lines, store_bundle_maps" [ref=e693]': R:2
                - 'generic "Writes to: store_vfs_sandbox" [ref=e694]': W:1
          - button "G5.2 Verify AST RDY memfs AST • Auto-Heal • Dual Scores Real Node TS AST compile Auto-heal from PNG crops Compute OCR vs Fix scores ON_VFS_READY R:2 W:2" [ref=e695] [cursor=pointer]:
            - generic [ref=e696]:
              - generic [ref=e697]: G5.2
              - generic [ref=e698]: Verify AST
              - generic [ref=e699]: RDY
            - generic "memfs AST • Auto-Heal • Dual Scores" [ref=e702]
            - generic [ref=e703]:
              - generic "Real Node TS AST compile (ts_ast_check)" [ref=e706]: Real Node TS AST compile
              - generic "Auto-heal from PNG crops (heal_syntax_crop)" [ref=e709]: Auto-heal from PNG crops
              - generic "Compute OCR vs Fix scores (compute_scores)" [ref=e712]: Compute OCR vs Fix scores
            - generic [ref=e713]:
              - generic [ref=e714]: ON_VFS_READY
              - generic [ref=e715]:
                - 'generic "Reads from: store_vfs_sandbox, store_frames" [ref=e716]': R:2
                - 'generic "Writes to: store_vfs_sandbox, store_verification_runs" [ref=e717]': W:2
          - button "G5.3 Sandbox IDE RDY Diff View • Dual Scores • Monaco IDE Write VFS to storage/sandbox Publish Diff & Monaco IDE Certify 100% reproduction ON_AST_PASS R:1 W:1" [ref=e718] [cursor=pointer]:
            - generic [ref=e719]:
              - generic [ref=e720]: G5.3
              - generic [ref=e721]: Sandbox IDE
              - generic [ref=e722]: RDY
            - generic "Diff View • Dual Scores • Monaco IDE" [ref=e725]
            - generic [ref=e726]:
              - generic "Write VFS to storage/sandbox (materialize_vfs)" [ref=e729]: Write VFS to storage/sandbox
              - generic "Publish Diff & Monaco IDE (publish_sandbox)" [ref=e732]: Publish Diff & Monaco IDE
              - generic "Certify 100% reproduction (certify_bundle)" [ref=e735]: Certify 100% reproduction
            - generic [ref=e736]:
              - generic [ref=e737]: ON_AST_PASS
              - generic [ref=e738]:
                - 'generic "Reads from: store_vfs_sandbox" [ref=e739]': R:1
                - 'generic "Writes to: store_vfs_sandbox" [ref=e740]': W:1
          - 'button "R.R Auth & Recovery RDY Tracking Loss · Phone PIN 2992 Guard PIN 2992 GUARD: ARMED (0/1) 1. Line & Content Tracking Check PENDING 2. Phone & Desktop Corporate Portal Audit PENDING 3. Guarded Teams PIN (2992) & Lockout Breaker PENDING 4. Restore Editor Window & Visual Modes PENDING 5. Re-Verify Tracking & Align Frontier PENDING ON_TRACKING_LOST R:1 W:1" [ref=e741] [cursor=pointer]':
            - generic [ref=e742]:
              - generic [ref=e743]: R.R
              - generic [ref=e744]: Auth & Recovery
              - generic [ref=e745]: RDY
            - generic "Tracking Loss · Phone PIN 2992 Guard" [ref=e748]
            - generic [ref=e749]:
              - generic [ref=e750]: "PIN 2992 GUARD: ARMED (0/1)"
              - generic [ref=e755]:
                - generic [ref=e758]: 1. Line & Content Tracking Check
                - generic [ref=e759]: PENDING
              - generic [ref=e760]:
                - generic [ref=e763]: 2. Phone & Desktop Corporate Portal Audit
                - generic [ref=e764]: PENDING
              - generic [ref=e765]:
                - generic [ref=e768]: 3. Guarded Teams PIN (2992) & Lockout Breaker
                - generic [ref=e769]: PENDING
              - generic [ref=e770]:
                - generic [ref=e773]: 4. Restore Editor Window & Visual Modes
                - generic [ref=e774]: PENDING
              - generic [ref=e775]:
                - generic [ref=e778]: 5. Re-Verify Tracking & Align Frontier
                - generic [ref=e779]: PENDING
            - generic [ref=e780]:
              - generic [ref=e781]: ON_TRACKING_LOST
              - generic [ref=e782]:
                - 'generic "Reads from: store_dag_config" [ref=e783]': R:1
                - 'generic "Writes to: store_dag_config" [ref=e784]': W:1
          - generic "sessions & projects (sessions · projects · session_projects) — Hover to highlight R/W DAG connections" [ref=e785]:
            - generic [ref=e792]:
              - generic [ref=e793]: sessions & projects
              - generic [ref=e794]: SQLite
            - generic "sessions · projects · session_projects" [ref=e795]
            - generic [ref=e796]:
              - generic [ref=e797]: 0 proj · 1 sess
              - generic [ref=e798]: No active project yet
            - generic [ref=e799]: 4W · 4R links
          - generic "bundle_maps & index (bundle_maps · map_parts · map_files) — Hover to highlight R/W DAG connections · Click to open Map Inspector" [ref=e801]:
            - generic [ref=e808]:
              - generic [ref=e809]: bundle_maps & index
              - generic [ref=e810]: Session DB
            - generic "bundle_maps · map_parts · map_files" [ref=e811]
            - generic [ref=e812]:
              - generic [ref=e813]: 0 map · 0 parts
              - generic [ref=e814]: 0 indexed files in _map.md
            - generic [ref=e815]: 4W · 3R links
          - button "frames & PNG store SQLite + Disk frames · frame_images · storage/frames/ 0 PNGs (0 B) 0 ok · 0 err · Pg 1 5W · 6R links Live Viewport" [ref=e817] [cursor=pointer]:
            - generic [ref=e822]:
              - generic [ref=e823]: frames & PNG store
              - generic [ref=e824]: SQLite + Disk
            - generic "frames · frame_images · storage/frames/" [ref=e825]
            - generic [ref=e826]:
              - generic [ref=e827]: 0 PNGs (0 B)
              - generic [ref=e828]: 0 ok · 0 err · Pg 1
            - generic [ref=e829]:
              - generic [ref=e830]: 5W · 6R links
              - generic [ref=e831]: Live Viewport
          - button "document_lines SQLite document_lines · session_reproduced_md 0 / 0 verified Max Ln 0 4W · 3R links Verified Lines" [ref=e836] [cursor=pointer]:
            - generic [ref=e843]:
              - generic [ref=e844]: document_lines
              - generic [ref=e845]: SQLite
            - generic "document_lines · session_reproduced_md" [ref=e846]
            - generic [ref=e847]:
              - generic [ref=e848]: 0 / 0 verified
              - generic [ref=e849]: Max Ln 0
            - generic [ref=e850]:
              - generic [ref=e851]: 4W · 3R links
              - generic [ref=e852]: Verified Lines
          - button "file_verification_runs Session DB file_verification_runs · codescan_audit 0/0 files matched 0 swarm runs · 0 repro .md 3W · 1R links" [ref=e857] [cursor=pointer]:
            - generic [ref=e864]:
              - generic [ref=e865]: file_verification_runs
              - generic [ref=e866]: Session DB
            - generic "file_verification_runs · codescan_audit" [ref=e867]
            - generic [ref=e868]:
              - generic [ref=e869]: 0/0 files matched
              - generic [ref=e870]: 0 swarm runs · 0 repro .md
            - generic [ref=e871]: 3W · 1R links
          - button "vfs_files & sandbox SQLite + Disk vfs_files · storage/sandbox/ 0 VFS · 0 AST ok 0 syntax error(s) 3W · 2R links Sandbox IDE" [ref=e873] [cursor=pointer]:
            - generic [ref=e878]:
              - generic [ref=e879]: vfs_files & sandbox
              - generic [ref=e880]: SQLite + Disk
            - generic "vfs_files · storage/sandbox/" [ref=e881]
            - generic [ref=e882]:
              - generic [ref=e883]: 0 VFS · 0 AST ok
              - generic [ref=e884]: 0 syntax error(s)
            - generic [ref=e885]:
              - generic [ref=e886]: 3W · 2R links
              - generic [ref=e887]: Sandbox IDE
          - button "dag_config & telemetry SQLite + WS dag_config_values · dag_edges · telemetry 0/25 edges · 0 cfg 2 device profiles · 0 live events 4W · 4R links" [ref=e892] [cursor=pointer]:
            - generic [ref=e899]:
              - generic [ref=e900]: dag_config & telemetry
              - generic [ref=e901]: SQLite + WS
            - generic "dag_config_values · dag_edges · telemetry" [ref=e902]
            - generic [ref=e903]:
              - generic [ref=e904]: 0/25 edges · 0 cfg
              - generic [ref=e905]: 2 device profiles · 0 live events
            - generic [ref=e906]: 4W · 4R links
        - generic [ref=e908]:
          - generic [ref=e909]: LIVE OPS
          - generic [ref=e913]:
            - generic [ref=e914]: Write
            - generic [ref=e916]: Read
            - generic [ref=e918]: Trigger / Detour
            - generic [ref=e920]: Drag Pan · Scroll Zoom
          - generic [ref=e925]: Hover SQLite Stores to trace R/W edges · Click Nodes for SQL config & isolated run
    - navigation "Primary Workspaces and Lower-Level Views" [ref=e930]:
      - tablist "Workspace Modes" [ref=e931]:
        - generic [ref=e932]: VIEWS
        - tab "Capture" [selected] [ref=e933] [cursor=pointer]
        - tab "OCR" [ref=e940] [cursor=pointer]
        - tab "Sandbox" [ref=e949] [cursor=pointer]
      - generic "Lower-Level Fly-Out Drawers" [ref=e958]:
        - generic [ref=e959]: FLYOUT
        - button "Sub-Views" [ref=e960] [cursor=pointer]
        - button "Live Cam" [ref=e963] [cursor=pointer]
        - button "Lines" [ref=e967] [cursor=pointer]
        - button "Trace" [disabled] [ref=e971]
  - 'button "TELEMETRY | STANDBY | Tracing: Node 1 | 51ms | 0 tok" [ref=e976] [cursor=pointer]':
    - generic [ref=e979]: TELEMETRY
    - generic [ref=e980]: "|"
    - generic [ref=e981]: STANDBY
    - generic [ref=e982]: "|"
    - generic [ref=e983]: "Tracing: Node 1"
    - generic [ref=e984]: "|"
    - generic [ref=e985]: 51ms
    - generic [ref=e986]: "|"
    - generic [ref=e987]: 0 tok
    - generic [ref=e988]:
      - button "Restore window" [ref=e989]
      - button "Maximize directly to Full Window Dashboard" [ref=e992]
```

# Test source

```ts
  1   | import { test, expect } from '@playwright/test';
  2   | 
  3   | test.describe('FastAPI Backend Unreachable (HTTP 503) Reproduction & Recovery', () => {
  4   |   test('reproduces HTTP 503 outage, engages offline circuit-breaker, and auto-recovers on HTTP 200', async ({ page }) => {
  5   |     let simulateOutage = false;
  6   |     const outageRequests: string[] = [];
  7   | 
  8   |     // Intercept API traffic so we can deterministically reproduce the exact HTTP 503 ECONNREFUSED state
  9   |     await page.route('**/api/**', async (route) => {
  10  |       const url = new URL(route.request().url());
  11  |       const pathAndQuery = `${url.pathname}${url.search}`;
  12  |       if (simulateOutage) {
  13  |         outageRequests.push(pathAndQuery);
  14  |         await route.fulfill({
  15  |           status: 503,
  16  |           contentType: 'application/json',
  17  |           headers: { 'Retry-After': '2', 'X-Rehydrate-Proxy-Error': 'ECONNREFUSED' },
  18  |           body: JSON.stringify({
  19  |             status: 'unavailable',
  20  |             code: 'ECONNREFUSED',
  21  |             backend_down: true,
  22  |             supervisor_status: 'restarting',
  23  |             url: pathAndQuery,
  24  |             message: 'FastAPI backend restarting — reconnecting...',
  25  |             detail: 'ECONNREFUSED: connect ECONNREFUSED 127.0.0.1:8000',
  26  |           }),
  27  |         });
  28  |         return;
  29  |       }
  30  |       await route.continue();
  31  |     });
  32  | 
  33  |     await page.goto('/', { waitUntil: 'domcontentloaded' });
  34  | 
  35  |     // 1. Live baseline: backend must be healthy with no unreachable banner
  36  |     await expect(page.getByTestId('backend-unreachable-banner')).toHaveCount(0, { timeout: 10000 });
  37  |     const healthRes = await page.request.get('/api/health');
> 38  |     expect(healthRes.status()).toBe(200);
      |                                ^ Error: expect(received).toBe(expected) // Object.is equality
  39  |     const projRes = await page.request.get('/api/projects');
  40  |     expect(projRes.status()).toBe(200);
  41  |     const docRes = await page.request.get('/api/document?summary_only=true');
  42  |     expect(docRes.status()).toBe(200);
  43  | 
  44  |     // 2. Reproduce HTTP 503 outage (exact proxy response when port 8000 is down)
  45  |     simulateOutage = true;
  46  | 
  47  |     const banner = page.getByTestId('backend-unreachable-banner');
  48  |     await expect(banner).toBeVisible({ timeout: 10000 });
  49  |     await expect(banner).toContainText(/FastAPI backend restarting on port 8000|FastAPI backend unreachable/);
  50  |     await expect(page.getByTestId('backend-retry-now-btn')).toBeVisible();
  51  | 
  52  |     // 3. Verify offline circuit-breaker: after banner appears, App polling probes /api/health
  53  |     // instead of blasting /api/device/info, /api/frames, /api/config every 1.2s
  54  |     outageRequests.length = 0;
  55  |     await page.waitForTimeout(2800);
  56  |     const healthProbeCount = outageRequests.filter((p) => p === '/api/health').length;
  57  |     const devicePollCount = outageRequests.filter((p) => p.startsWith('/api/device/')).length;
  58  |     const framesPollCount = outageRequests.filter((p) => p === '/api/frames').length;
  59  |     expect(healthProbeCount).toBeGreaterThanOrEqual(1);
  60  |     expect(devicePollCount).toBe(0);
  61  |     expect(framesPollCount).toBe(0);
  62  | 
  63  |     // 4. Restore backend HTTP 200 and confirm automatic UI recovery without page reload
  64  |     simulateOutage = false;
  65  |     await page.getByTestId('backend-retry-now-btn').click();
  66  |     await expect(banner).toHaveCount(0, { timeout: 10000 });
  67  |   });
  68  | 
  69  |   test('prevents false-positive Vite failover while /@vite/client is alive, and fails over cleanly when Vite is truly down', async ({ page }) => {
  70  |     let fail5173Api = false;
  71  |     let failViteClient = false;
  72  |     let viteClientProbeCount = 0;
  73  | 
  74  |     await page.routeWebSocket('**/ws', (ws) => {
  75  |       ws.onMessage(() => {});
  76  |     });
  77  | 
  78  |     await page.route('**/@vite/client', async (route) => {
  79  |       viteClientProbeCount += 1;
  80  |       if (failViteClient) {
  81  |         await route.abort('connectionrefused');
  82  |         return;
  83  |       }
  84  |       if (route.request().method() === 'HEAD') {
  85  |         await route.fulfill({ status: 200, contentType: 'application/javascript', body: '' });
  86  |         return;
  87  |       }
  88  |       await route.continue();
  89  |     });
  90  | 
  91  |     await page.route('**/api/**', async (route) => {
  92  |       const url = new URL(route.request().url());
  93  |       if (url.port === '8000') {
  94  |         if (url.pathname === '/api/health') {
  95  |           await route.fulfill({
  96  |             status: 200,
  97  |             contentType: 'application/json',
  98  |             headers: { 'Access-Control-Allow-Origin': '*' },
  99  |             body: JSON.stringify({ status: 'ok' }),
  100 |           });
  101 |           return;
  102 |         }
  103 |         await route.fulfill({
  104 |           status: 200,
  105 |           contentType: 'application/json',
  106 |           headers: { 'Access-Control-Allow-Origin': '*' },
  107 |           body: JSON.stringify(url.pathname === '/api/projects' || url.pathname === '/api/frames' || url.pathname === '/api/recapture-queue' ? [] : { status: 'ok' }),
  108 |         });
  109 |         return;
  110 |       }
  111 |       if (fail5173Api) {
  112 |         await route.abort('connectionrefused');
  113 |         return;
  114 |       }
  115 |       await route.continue();
  116 |     });
  117 | 
  118 |     await page.goto('/', { waitUntil: 'domcontentloaded' });
  119 |     await expect(page.getByTestId('vite-failover-banner')).toHaveCount(0, { timeout: 10000 });
  120 | 
  121 |     // Phase 1: Simulate saturated/failing API requests while Vite dev server (/@vite/client) is still alive.
  122 |     // Must NOT show false-positive "Vite dev server (port 5173) unreachable" failover banner!
  123 |     viteClientProbeCount = 0;
  124 |     fail5173Api = true;
  125 |     await page.waitForTimeout(3200);
  126 |     expect(viteClientProbeCount).toBeGreaterThanOrEqual(1);
  127 |     await expect(page.getByTestId('vite-failover-banner')).toHaveCount(0);
  128 | 
  129 |     // Phase 2: Now simulate Vite itself actually going down (/@vite/client connection refused) while :8000 is alive.
  130 |     // Genuine live failover banner must activate!
  131 |     failViteClient = true;
  132 |     await expect(page.getByTestId('vite-failover-banner')).toBeVisible({ timeout: 10000 });
  133 |     await expect(page.getByTestId('vite-failover-banner')).toContainText(/Vite dev server \(port 5173\) unreachable/);
  134 | 
  135 |     // Phase 3: Restore Vite proxy and confirm automatic recovery back to primary connection
  136 |     failViteClient = false;
  137 |     fail5173Api = false;
  138 |     await expect(page.getByTestId('vite-failover-banner')).toHaveCount(0, { timeout: 10000 });
```