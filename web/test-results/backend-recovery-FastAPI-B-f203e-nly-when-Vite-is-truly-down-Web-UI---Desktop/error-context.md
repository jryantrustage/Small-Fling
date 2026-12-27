# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: backend-recovery.spec.ts >> FastAPI Backend Unreachable (HTTP 503) Reproduction & Recovery >> prevents false-positive Vite failover while /@vite/client is alive, and fails over cleanly when Vite is truly down
- Location: e2e\backend-recovery.spec.ts:69:3

# Error details

```
Error: expect(locator).toHaveCount(expected) failed

Locator:  getByTestId('vite-failover-banner')
Expected: 0
Received: 1
Timeout:  10000ms

Call log:
  - Expect "toHaveCount" getByTestId('vite-failover-banner') with timeout 10000ms
  - waiting for getByTestId('vite-failover-banner')
    23 × locator resolved to 1 element
       - unexpected value "1"

```

# Page snapshot

```yaml
- generic [ref=e3]:
  - banner [ref=e4]:
    - generic [ref=e5]:
      - generic [ref=e6]:
        - button "Toggle Projects & Frames Explorer" [ref=e7] [cursor=pointer]
        - heading "Rehydrate" [level=1] [ref=e11]
      - button "sess_3aa97 1" [ref=e14] [cursor=pointer]:
        - generic [ref=e20]: sess_3aa97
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
    - generic [ref=e62]: Vite dev server (port 5173) unreachable — Live failover active directly on FastAPI port 8000.
    - generic [ref=e63]: (Vite dev server (port 5179) unreachable — connected directly to http://127.0.0.1:8000)
  - generic [ref=e64]:
    - complementary "Click to expand Projects & Multi-Part Bundles Left Sidebar" [ref=e65] [cursor=pointer]:
      - button "Expand Projects Left Sidebar" [ref=e66]
      - generic [ref=e70]: PROJECTS & FRAMES (0)
    - main [ref=e78]:
      - region "Comprehensive Operational DAG Flow Canvas" [ref=e80]:
        - generic [ref=e81]:
          - generic [ref=e82]:
            - generic [ref=e83]: ALL-INCLUSIVE PIPELINE DAG · 5 GROUPS · 22 NODES · 7 STORES
            - tablist "DAG Stage Scope" [ref=e86]:
              - tab "All" [selected] [ref=e87] [cursor=pointer]
              - tab "G1 Map" [ref=e88] [cursor=pointer]
              - tab "G2 Init" [ref=e89] [cursor=pointer]
              - tab "G3 Capture" [ref=e90] [cursor=pointer]
              - tab "G4 OCR" [ref=e91] [cursor=pointer]
              - tab "G5 IDE" [ref=e92] [cursor=pointer]
              - tab "R Guard" [ref=e93] [cursor=pointer]
          - generic [ref=e94]:
            - generic "DAG Layers" [ref=e95]:
              - button "Triggers" [ref=e96] [cursor=pointer]
              - button "Actions" [ref=e100] [cursor=pointer]
              - button "Stores" [ref=e104] [cursor=pointer]
              - button "Loops" [ref=e110] [cursor=pointer]
            - generic [ref=e115]:
              - button "Zoom Out" [ref=e116] [cursor=pointer]
              - generic [ref=e120]: 65%
              - button "Zoom In" [ref=e121] [cursor=pointer]
              - button "Fit" [ref=e125] [cursor=pointer]
            - generic [ref=e132]:
              - button "Live Cam" [ref=e133] [cursor=pointer]
              - button "Lines (0)" [ref=e137] [cursor=pointer]
              - button "OCR" [ref=e141] [cursor=pointer]
              - button "IDE" [ref=e148] [cursor=pointer]
        - generic [ref=e155]:
          - generic: LAYER 1 · TRIGGERS, HARDWARE BUS & SEMAPHORES
          - generic: LAYER 2 · ACQUISITION, INITIALIZATION & FAST CAPTURE (G1 ➔ G2 ➔ G3)
          - generic: LAYER 3 · DECOUPLED OCR, REPRODUCTION, ANALYZER IDE & RECOVERY DETOUR (G4 ➔ G5 · R)
          - generic: LAYER 4 · LIVE DATA TABLE STORES & ARTIFACT PERSISTENCE (SQLITE · SESSION DB · DISK)
          - img [aria-hidden]:
            - generic: SKIP
            - generic: NEXT PG
            - generic: NEXT PART
            - generic: RECOVERED
          - button "G1 → G2" [ref=e156] [cursor=pointer]
          - button "G2 → G3" [ref=e159] [cursor=pointer]
          - button "0-GAP · G3 → G4" [ref=e162] [cursor=pointer]
          - button "G4 → G5" [ref=e165] [cursor=pointer]
          - button "G3 → R" [ref=e168] [cursor=pointer]
          - button "Pipeline Entry & Auto-New ARMED New · Detect Map · Resume · API Click New or Detect Map" [ref=e171] [cursor=pointer]:
            - generic [ref=e172]:
              - generic [ref=e176]: Pipeline Entry & Auto-New
              - generic [ref=e177]: ARMED
            - generic [ref=e178]: New · Detect Map · Resume · API
            - generic [ref=e179]: Click New or Detect Map
          - button "ADB / HID Hardware Bus ONLINE Display Mirror · Ctrl+End · DPAD · IME Desktop 1080p · IME GUARDED · Pg 1" [ref=e180] [cursor=pointer]:
            - generic [ref=e181]:
              - generic [ref=e185]: ADB / HID Hardware Bus
              - generic [ref=e186]: ONLINE
            - generic [ref=e187]: Display Mirror · Ctrl+End · DPAD · IME
            - generic [ref=e188]: Desktop 1080p · IME GUARDED · Pg 1
          - button "0-Gap & Qualifier Semaphore OPEN Pre-OCR 0-Gap Gate · Loopback Trigger Pre-OCR 0-Gap Gate Armed" [ref=e189] [cursor=pointer]:
            - generic [ref=e190]:
              - generic [ref=e196]: 0-Gap & Qualifier Semaphore
              - generic [ref=e197]: OPEN
            - generic [ref=e198]: Pre-OCR 0-Gap Gate · Loopback Trigger
            - generic [ref=e199]: Pre-OCR 0-Gap Gate Armed
          - 'button "Tracking-Loss & PIN 2992 Breaker ARMED 0/1 Phone Display #0 · Corporate Portal Auth PIN 2992 Breaker · Attempts 0/1" [ref=e200] [cursor=pointer]':
            - generic [ref=e201]:
              - generic [ref=e206]: Tracking-Loss & PIN 2992 Breaker
              - generic [ref=e207]: ARMED 0/1
            - generic [ref=e208]: "Phone Display #0 · Corporate Portal Auth"
            - generic [ref=e209]: PIN 2992 Breaker · Attempts 0/1
          - button "EOF Completion & Auto-Chain WATCHING 100% Attr Match · Part 1..N → G5 IDE 0/0 files · Auto-Chain → G5 IDE" [ref=e210] [cursor=pointer]:
            - generic [ref=e211]:
              - generic [ref=e218]: EOF Completion & Auto-Chain
              - generic [ref=e219]: WATCHING
            - generic [ref=e220]: 100% Attr Match · Part 1..N → G5 IDE
            - generic [ref=e221]: 0/0 files · Auto-Chain → G5 IDE
          - generic [ref=e223]:
            - generic [ref=e224]:
              - generic [ref=e226]: G1 · Bundle & Map Acquisition (_map.md)
              - generic [ref=e227]: decoupled_capture_then_ocr
            - generic [ref=e228]:
              - button "Configure dynamic SQL parameters for G1 · Bundle & Map Acquisition (_map.md)" [ref=e229] [cursor=pointer]
              - button "Run" [ref=e231] [cursor=pointer]
          - generic [ref=e236]:
            - generic [ref=e237]: G2 · Init Part
            - generic [ref=e240]:
              - button "Configure dynamic SQL parameters for G2 · Init Part" [ref=e241] [cursor=pointer]
              - button "Run" [ref=e243] [cursor=pointer]
          - generic [ref=e248]:
            - generic [ref=e249]:
              - generic [ref=e251]: G3 · Capture & Zero-Skip Alignment (Fast Burst)
              - generic [ref=e252]: decoupled_burst_capture
            - generic [ref=e253]:
              - button "Configure dynamic SQL parameters for G3 · Capture & Zero-Skip Alignment (Fast Burst)" [ref=e254] [cursor=pointer]
              - button "Run" [ref=e256] [cursor=pointer]
          - generic [ref=e261]:
            - generic [ref=e262]:
              - generic [ref=e264]: G4 · Decoupled OCR Scan, Verify & Stitch / Reproduce
              - generic [ref=e265]: batched_parallel_ocr
            - generic [ref=e266]:
              - button "Configure dynamic SQL parameters for G4 · Decoupled OCR Scan, Verify & Stitch / Reproduce" [ref=e267] [cursor=pointer]
              - button "Run" [ref=e269] [cursor=pointer]
          - generic [ref=e274]:
            - generic [ref=e275]:
              - generic [ref=e277]: G5 · Analyzer, AST & Sandbox IDE
              - generic [ref=e278]: memfs_ts_ast_heal
            - generic [ref=e279]:
              - button "Configure dynamic SQL parameters for G5 · Analyzer, AST & Sandbox IDE" [ref=e280] [cursor=pointer]
              - button "Run" [ref=e282] [cursor=pointer]
          - generic [ref=e287]:
            - generic [ref=e288]:
              - generic [ref=e290]: R · Recovery Detour
              - generic [ref=e291]: pin_2992_guard
            - generic [ref=e292]:
              - button "Configure dynamic SQL parameters for R · Recovery Detour" [ref=e293] [cursor=pointer]
              - button "Run" [ref=e295] [cursor=pointer]
          - button "G1.1 Detect Bundle RDY Discover _map.md & Split Parts 1..N Discover _map.md & parts Fullscreen · Dark · Edit Build Part 1..N queue ON_START R:1 W:1" [ref=e299] [cursor=pointer]:
            - generic [ref=e300]:
              - generic [ref=e301]: G1.1
              - generic [ref=e302]: Detect Bundle
              - generic [ref=e303]: RDY
            - generic "Discover _map.md & Split Parts 1..N" [ref=e306]
            - generic [ref=e307]:
              - generic "Discover _map.md & parts (predetermine_bundle)" [ref=e310]: Discover _map.md & parts
              - generic "Fullscreen · Dark · Edit (prepare_editor)" [ref=e313]: Fullscreen · Dark · Edit
              - generic "Build Part 1..N queue (queue_parts)" [ref=e316]: Build Part 1..N queue
            - generic [ref=e317]:
              - generic [ref=e318]: ON_START
              - generic [ref=e319]:
                - 'generic "Reads from: store_sessions_projects" [ref=e320]': R:1
                - 'generic "Writes to: store_sessions_projects" [ref=e321]': W:1
          - button "G1.2 Image Capture RDY Decoupled Fast Map Capture & Hydration Burst _map.md PNGs Parse map.json & hydrate ON_BUNDLE_MAP R:1 W:2" [ref=e322] [cursor=pointer]:
            - generic [ref=e323]:
              - generic [ref=e324]: G1.2
              - generic [ref=e325]: Image Capture
              - generic [ref=e326]: RDY
            - generic "Decoupled Fast Map Capture & Hydration" [ref=e329]
            - generic [ref=e330]:
              - generic "Burst _map.md PNGs (scan_bundle_map)" [ref=e333]: Burst _map.md PNGs
              - generic "Parse map.json & hydrate (parse_bundle_map)" [ref=e336]: Parse map.json & hydrate
            - generic [ref=e337]:
              - generic [ref=e338]: ON_BUNDLE_MAP
              - generic [ref=e339]:
                - 'generic "Reads from: store_sessions_projects" [ref=e340]': R:1
                - 'generic "Writes to: store_bundle_maps, store_frames" [ref=e341]': W:2
          - button "G1.3 Gutter Alignment RDY Bottom->Top Alignment • Immediate Up-Arrow • 0 Gaps Fast gutter probe (~100ms) 0-Gap gate & surgical fill ON_MAP_CAPTURED R:1 W:1" [ref=e342] [cursor=pointer]:
            - generic [ref=e343]:
              - generic [ref=e344]: G1.3
              - generic [ref=e345]: Gutter Alignment
              - generic [ref=e346]: RDY
            - generic "Bottom->Top Alignment • Immediate Up-Arrow • 0 Gaps" [ref=e349]
            - generic [ref=e350]:
              - generic "Fast gutter probe (~100ms) (probe_gutter_fast)" [ref=e353]: Fast gutter probe (~100ms)
              - generic "0-Gap gate & surgical fill (compute_missing)" [ref=e356]: 0-Gap gate & surgical fill
            - generic [ref=e357]:
              - generic [ref=e358]: ON_MAP_CAPTURED
              - generic [ref=e359]:
                - 'generic "Reads from: store_frames" [ref=e360]': R:1
                - 'generic "Writes to: store_bundle_maps" [ref=e361]': W:1
          - button "G1.4 Map Structure RDY Hydrate Nested directoryStructure [Lstart-Lend] Hydrate directoryStructure [L..L] Correlate filesInPart counts ON_ZERO_GAPS R:1 W:1" [ref=e362] [cursor=pointer]:
            - generic [ref=e363]:
              - generic [ref=e364]: G1.4
              - generic [ref=e365]: Map Structure
              - generic [ref=e366]: RDY
            - generic "Hydrate Nested directoryStructure [Lstart-Lend]" [ref=e369]
            - generic [ref=e370]:
              - generic "Hydrate directoryStructure [L..L] (extract_dir_tree)" [ref=e373]: Hydrate directoryStructure [L..L]
              - generic "Correlate filesInPart counts (correlate_parts)" [ref=e376]: Correlate filesInPart counts
            - generic [ref=e377]:
              - generic [ref=e378]: ON_ZERO_GAPS
              - generic [ref=e379]:
                - 'generic "Reads from: store_bundle_maps" [ref=e380]': R:1
                - 'generic "Writes to: store_bundle_maps" [ref=e381]': W:1
          - button "G1.5 Verify File Type RDY Hydrate code_scan_index • Stop at MAP_END Hydrate code_scan_index JSON Hard stop at CODESCAN_MAP_END ON_DIR_TREE R:1 W:2" [ref=e382] [cursor=pointer]:
            - generic [ref=e383]:
              - generic [ref=e384]: G1.5
              - generic [ref=e385]: Verify File Type
              - generic [ref=e386]: RDY
            - generic "Hydrate code_scan_index • Stop at MAP_END" [ref=e389]
            - generic [ref=e390]:
              - generic "Hydrate code_scan_index JSON (hydrate_index)" [ref=e393]: Hydrate code_scan_index JSON
              - generic "Hard stop at CODESCAN_MAP_END (stop_gate_map_end)" [ref=e396]: Hard stop at CODESCAN_MAP_END
            - generic [ref=e397]:
              - generic [ref=e398]: ON_DIR_TREE
              - generic [ref=e399]:
                - 'generic "Reads from: store_bundle_maps" [ref=e400]': R:1
                - 'generic "Writes to: store_bundle_maps, store_sessions_projects" [ref=e401]': W:2
          - button "G2.1 Calibrate EOF RDY HID Ctrl + End & Offline-Aware EOF Probe HID Ctrl+End physical jump Offline-aware EOF line probe G1 ➔ G2 R:2 W:1" [ref=e402] [cursor=pointer]:
            - generic [ref=e403]:
              - generic [ref=e404]: G2.1
              - generic [ref=e405]: Calibrate EOF
              - generic [ref=e406]: RDY
            - generic "HID Ctrl + End & Offline-Aware EOF Probe" [ref=e409]
            - generic [ref=e410]:
              - generic "HID Ctrl+End physical jump (send_hid_key)" [ref=e413]: HID Ctrl+End physical jump
              - generic "Offline-aware EOF line probe (probe_eof_lines)" [ref=e416]: Offline-aware EOF line probe
            - generic [ref=e417]:
              - generic [ref=e418]: G1 ➔ G2
              - generic [ref=e419]:
                - 'generic "Reads from: store_sessions_projects, store_dag_config" [ref=e420]': R:2
                - 'generic "Writes to: store_sessions_projects" [ref=e421]': W:1
          - 'button "G2.2 Flip to Home RDY HID Ctrl + Home & Verify Line 1 Top HID Ctrl+Home to Line 1 Verify Line #1 top gutter ON_EOF_READY R:1 W:1" [ref=e422] [cursor=pointer]':
            - generic [ref=e423]:
              - generic [ref=e424]: G2.2
              - generic [ref=e425]: Flip to Home
              - generic [ref=e426]: RDY
            - generic "HID Ctrl + Home & Verify Line 1 Top" [ref=e429]
            - generic [ref=e430]:
              - generic "HID Ctrl+Home to Line 1 (send_hid_key)" [ref=e433]: HID Ctrl+Home to Line 1
              - 'generic "Verify Line #1 top gutter (detect_top_line)" [ref=e436]': "Verify Line #1 top gutter"
            - generic [ref=e437]:
              - generic [ref=e438]: ON_EOF_READY
              - generic [ref=e439]:
                - 'generic "Reads from: store_sessions_projects" [ref=e440]': R:1
                - 'generic "Writes to: store_dag_config" [ref=e441]': W:1
          - button "G3.1 Image Capture RDY Lossless PNG • Modal / Fullscreen / Dup Guards Lossless 1080p PNG capture Dismiss modals & □ maximize Viewport hash & MAD dup guard LOOP_ENTRY R:1 W:1" [ref=e442] [cursor=pointer]:
            - generic [ref=e443]:
              - generic [ref=e444]: G3.1
              - generic [ref=e445]: Image Capture
              - generic [ref=e446]: RDY
            - generic "Lossless PNG • Modal / Fullscreen / Dup Guards" [ref=e449]
            - generic [ref=e450]:
              - generic "Lossless 1080p PNG capture (capture_external)" [ref=e453]: Lossless 1080p PNG capture
              - generic "Dismiss modals & □ maximize (dismiss_modals)" [ref=e456]: Dismiss modals & □ maximize
              - generic "Viewport hash & MAD dup guard (dup_mad_guard)" [ref=e459]: Viewport hash & MAD dup guard
            - generic [ref=e460]:
              - generic [ref=e461]: LOOP_ENTRY
              - generic [ref=e462]:
                - 'generic "Reads from: store_dag_config" [ref=e463]': R:1
                - 'generic "Writes to: store_frames" [ref=e464]': W:1
          - button "G3.2 Gutter Alignment RDY Fast Gutter Probe • Caret Tracker • 0-Gap Rollback Gutter bounds + 2ms caret row Up-Arrow overshoot rollback Monotonic frontier guard ON_FRAME R:1 W:1" [ref=e465] [cursor=pointer]:
            - generic [ref=e466]:
              - generic [ref=e467]: G3.2
              - generic [ref=e468]: Gutter Alignment
              - generic [ref=e469]: RDY
            - generic "Fast Gutter Probe • Caret Tracker • 0-Gap Rollback" [ref=e472]
            - generic [ref=e473]:
              - generic "Gutter bounds + 2ms caret row (probe_gutter)" [ref=e476]: Gutter bounds + 2ms caret row
              - generic "Up-Arrow overshoot rollback (gutter_rollback)" [ref=e479]: Up-Arrow overshoot rollback
              - generic "Monotonic frontier guard (frontier_guard)" [ref=e482]: Monotonic frontier guard
            - generic [ref=e483]:
              - generic [ref=e484]: ON_FRAME
              - generic [ref=e485]:
                - 'generic "Reads from: store_frames" [ref=e486]': R:1
                - 'generic "Writes to: store_frames" [ref=e487]': W:1
          - button "G3.3 Word-Wrap Alignment RDY Non-Gutter Content • Anchor & Visual-Row Stride 0-Gutter word-wrap detector Text anchor & 20-row stride Pixel-diff forward progress gate ON_GUTTER_OK R:1 W:1" [ref=e488] [cursor=pointer]:
            - generic [ref=e489]:
              - generic [ref=e490]: G3.3
              - generic [ref=e491]: Word-Wrap Alignment
              - generic [ref=e492]: RDY
            - generic "Non-Gutter Content • Anchor & Visual-Row Stride" [ref=e495]
            - generic [ref=e496]:
              - generic "0-Gutter word-wrap detector (detect_line_wrap)" [ref=e499]: 0-Gutter word-wrap detector
              - generic "Text anchor & 20-row stride (wrap_anchor_stride)" [ref=e502]: Text anchor & 20-row stride
              - generic "Pixel-diff forward progress gate (viewport_changed)" [ref=e505]: Pixel-diff forward progress gate
            - generic [ref=e506]:
              - generic [ref=e507]: ON_GUTTER_OK
              - generic [ref=e508]:
                - 'generic "Reads from: store_frames" [ref=e509]': R:1
                - 'generic "Writes to: store_frames" [ref=e510]': W:1
          - button "G3.4 Gap Backtrack RDY Up-Arrow • PageUp • Wrap Anchor Recovery Up-Arrow / PageUp gap backtrack Wrap reference anchor rollback Hard 0-skip refusal gate ON_SKIP_CHECK R:1 W:1" [ref=e511] [cursor=pointer]:
            - generic [ref=e512]:
              - generic [ref=e513]: G3.4
              - generic [ref=e514]: Gap Backtrack
              - generic [ref=e515]: RDY
            - generic "Up-Arrow • PageUp • Wrap Anchor Recovery" [ref=e518]
            - generic [ref=e519]:
              - generic "Up-Arrow / PageUp gap backtrack (gutter_backtrack)" [ref=e522]: Up-Arrow / PageUp gap backtrack
              - generic "Wrap reference anchor rollback (wrap_backtrack)" [ref=e525]: Wrap reference anchor rollback
              - generic "Hard 0-skip refusal gate (refuse_gapped)" [ref=e528]: Hard 0-skip refusal gate
            - generic [ref=e529]:
              - generic [ref=e530]: ON_SKIP_CHECK
              - generic [ref=e531]:
                - 'generic "Reads from: store_frames" [ref=e532]': R:1
                - 'generic "Writes to: store_frames" [ref=e533]': W:1
          - button "G3.5 Flip Page RDY Calibrated Burst • Passive Settle • Offline EOF Calibrated DPAD_DOWN burst Passive settle & focus tap Offline-overlay EOF detector ON_0_SKIP R:1 W:1" [ref=e534] [cursor=pointer]:
            - generic [ref=e535]:
              - generic [ref=e536]: G3.5
              - generic [ref=e537]: Flip Page
              - generic [ref=e538]: RDY
            - generic "Calibrated Burst • Passive Settle • Offline EOF" [ref=e541]
            - generic [ref=e542]:
              - generic "Calibrated DPAD_DOWN burst (dispatch_step)" [ref=e545]: Calibrated DPAD_DOWN burst
              - generic "Passive settle & focus tap (wait_settle)" [ref=e548]: Passive settle & focus tap
              - generic "Offline-overlay EOF detector (offline_eof_check)" [ref=e551]: Offline-overlay EOF detector
            - generic [ref=e552]:
              - generic [ref=e553]: ON_0_SKIP
              - generic [ref=e554]:
                - 'generic "Reads from: store_dag_config" [ref=e555]': R:1
                - 'generic "Writes to: store_dag_config" [ref=e556]': W:1
          - button "G3.6 Verify Gate RDY Pre-OCR 0-Gap Audit • Surgical Fill • Qualifiers 1..EOF 0-Gap coverage audit Modal / PIN / IME qualifiers SEMAPHORE R:2 W:1" [ref=e557] [cursor=pointer]:
            - generic [ref=e558]:
              - generic [ref=e559]: G3.6
              - generic [ref=e560]: Verify Gate
              - generic [ref=e561]: RDY
            - generic "Pre-OCR 0-Gap Audit • Surgical Fill • Qualifiers" [ref=e564]
            - generic [ref=e565]:
              - generic "1..EOF 0-Gap coverage audit (audit_missing_ranges)" [ref=e568]: 1..EOF 0-Gap coverage audit
              - generic "Modal / PIN / IME qualifiers (evaluate_qualifiers)" [ref=e571]: Modal / PIN / IME qualifiers
            - generic [ref=e572]:
              - generic [ref=e573]: SEMAPHORE
              - generic [ref=e574]:
                - 'generic "Reads from: store_frames, store_sessions_projects" [ref=e575]': R:2
                - 'generic "Writes to: store_dag_config" [ref=e576]': W:1
          - button "G4.1 OCR Scan RDY Bounded Worker Pool • Row-Locked RapidOCR Parallel RapidOCR worker pool Reassemble wrapped chunks ON_ZERO_GAPS_EOF R:1 W:1" [ref=e577] [cursor=pointer]:
            - generic [ref=e578]:
              - generic [ref=e579]: G4.1
              - generic [ref=e580]: OCR Scan
              - generic [ref=e581]: RDY
            - generic "Bounded Worker Pool • Row-Locked RapidOCR" [ref=e584]
            - generic [ref=e585]:
              - generic "Parallel RapidOCR worker pool (batch_rapidocr)" [ref=e588]: Parallel RapidOCR worker pool
              - generic "Reassemble wrapped chunks (merge_wrap_lines)" [ref=e591]: Reassemble wrapped chunks
            - generic [ref=e592]:
              - generic [ref=e593]: ON_ZERO_GAPS_EOF
              - generic [ref=e594]:
                - 'generic "Reads from: store_frames" [ref=e595]': R:1
                - 'generic "Writes to: store_document_lines" [ref=e596]': W:1
          - button "G4.2 AI OCR RDY MiniCPM-V / Gemini Precision Pass MiniCPM-V / Gemini precision Hard-frame crop escalation ON_BATCH_OCR R:1 W:1" [ref=e597] [cursor=pointer]:
            - generic [ref=e598]:
              - generic [ref=e599]: G4.2
              - generic [ref=e600]: AI OCR
              - generic [ref=e601]: RDY
            - generic "MiniCPM-V / Gemini Precision Pass" [ref=e604]
            - generic [ref=e605]:
              - generic "MiniCPM-V / Gemini precision (scan_minicpm)" [ref=e608]: MiniCPM-V / Gemini precision
              - generic "Hard-frame crop escalation (vision_escalate)" [ref=e611]: Hard-frame crop escalation
            - generic [ref=e612]:
              - generic [ref=e613]: ON_BATCH_OCR
              - generic [ref=e614]:
                - 'generic "Reads from: store_frames" [ref=e615]': R:1
                - 'generic "Writes to: store_document_lines" [ref=e616]': W:1
          - button "G4.3 Verify Position RDY 1:1 Physical Row Position Verifier 1:1 physical row slice lock Repair shifted/blank rows ON_OCR_READY R:2 W:1" [ref=e617] [cursor=pointer]:
            - generic [ref=e618]:
              - generic [ref=e619]: G4.3
              - generic [ref=e620]: Verify Position
              - generic [ref=e621]: RDY
            - generic "1:1 Physical Row Position Verifier" [ref=e624]
            - generic [ref=e625]:
              - generic "1:1 physical row slice lock (verify_row_lock)" [ref=e628]: 1:1 physical row slice lock
              - generic "Repair shifted/blank rows (repair_row_shifts)" [ref=e631]: Repair shifted/blank rows
            - generic [ref=e632]:
              - generic [ref=e633]: ON_OCR_READY
              - generic [ref=e634]:
                - 'generic "Reads from: store_frames, store_document_lines" [ref=e635]': R:2
                - 'generic "Writes to: store_document_lines" [ref=e636]': W:1
          - 'button "G4.4 Verify File Type RDY ### N. `path` • Type / Size / Lines / Chars Detect ### N. path & START/END tags Verify type/size/lines/chars vs _map.md ON_POS_LOCKED R:2 W:2" [ref=e637] [cursor=pointer]':
            - generic [ref=e638]:
              - generic [ref=e639]: G4.4
              - generic [ref=e640]: Verify File Type
              - generic [ref=e641]: RDY
            - 'generic "### N. `path` • Type / Size / Lines / Chars" [ref=e644]'
            - generic [ref=e645]:
              - 'generic "Detect ### N. path & START/END tags (parse_codescan_tags)" [ref=e648]': "Detect ### N. path & START/END tags"
              - generic "Verify type/size/lines/chars vs _map.md (verify_map_attrs)" [ref=e651]: Verify type/size/lines/chars vs _map.md
            - generic [ref=e652]:
              - generic [ref=e653]: ON_POS_LOCKED
              - generic [ref=e654]:
                - 'generic "Reads from: store_document_lines, store_bundle_maps" [ref=e655]': R:2
                - 'generic "Writes to: store_verification_runs, store_sessions_projects" [ref=e656]': W:2
          - button "G4.5 Stitch / Reproduce RDY Overlap Merge • Steering Repair • Export File-type specialist & PNG mismatch repair Stitch 100% .md & auto-chain part/G5 ON_ATTRS_CHECKED R:3 W:2" [ref=e657] [cursor=pointer]:
            - generic [ref=e658]:
              - generic [ref=e659]: G4.5
              - generic [ref=e660]: Stitch / Reproduce
              - generic [ref=e661]: RDY
            - generic "Overlap Merge • Steering Repair • Export" [ref=e664]
            - generic [ref=e665]:
              - generic "File-type specialist & PNG mismatch repair (reconcile_from_png)" [ref=e668]: File-type specialist & PNG mismatch repair
              - generic "Stitch 100% .md & auto-chain part/G5 (export_markdown)" [ref=e671]: Stitch 100% .md & auto-chain part/G5
            - generic [ref=e672]:
              - generic [ref=e673]: ON_ATTRS_CHECKED
              - generic [ref=e674]:
                - 'generic "Reads from: store_document_lines, store_frames, store_bundle_maps" [ref=e675]': R:3
                - 'generic "Writes to: store_document_lines, store_verification_runs" [ref=e676]': W:2
          - button "G5.1 Parse VFS RDY Meta Tags • Lineage • OCR Substitutions Extract VFS tree from tags Pre-compile OCR symbol fix Part→File→Gutter lineage ON_100%_EOF R:2 W:1" [ref=e677] [cursor=pointer]:
            - generic [ref=e678]:
              - generic [ref=e679]: G5.1
              - generic [ref=e680]: Parse VFS
              - generic [ref=e681]: RDY
            - generic "Meta Tags • Lineage • OCR Substitutions" [ref=e684]
            - generic [ref=e685]:
              - generic "Extract VFS tree from tags (parse_vfs_tree)" [ref=e688]: Extract VFS tree from tags
              - generic "Pre-compile OCR symbol fix (precompile_ocr_fix)" [ref=e691]: Pre-compile OCR symbol fix
              - generic "Part→File→Gutter lineage (build_lineage)" [ref=e694]: Part→File→Gutter lineage
            - generic [ref=e695]:
              - generic [ref=e696]: ON_100%_EOF
              - generic [ref=e697]:
                - 'generic "Reads from: store_document_lines, store_bundle_maps" [ref=e698]': R:2
                - 'generic "Writes to: store_vfs_sandbox" [ref=e699]': W:1
          - button "G5.2 Verify AST RDY memfs AST • Auto-Heal • Dual Scores Real Node TS AST compile Auto-heal from PNG crops Compute OCR vs Fix scores ON_VFS_READY R:2 W:2" [ref=e700] [cursor=pointer]:
            - generic [ref=e701]:
              - generic [ref=e702]: G5.2
              - generic [ref=e703]: Verify AST
              - generic [ref=e704]: RDY
            - generic "memfs AST • Auto-Heal • Dual Scores" [ref=e707]
            - generic [ref=e708]:
              - generic "Real Node TS AST compile (ts_ast_check)" [ref=e711]: Real Node TS AST compile
              - generic "Auto-heal from PNG crops (heal_syntax_crop)" [ref=e714]: Auto-heal from PNG crops
              - generic "Compute OCR vs Fix scores (compute_scores)" [ref=e717]: Compute OCR vs Fix scores
            - generic [ref=e718]:
              - generic [ref=e719]: ON_VFS_READY
              - generic [ref=e720]:
                - 'generic "Reads from: store_vfs_sandbox, store_frames" [ref=e721]': R:2
                - 'generic "Writes to: store_vfs_sandbox, store_verification_runs" [ref=e722]': W:2
          - button "G5.3 Sandbox IDE RDY Diff View • Dual Scores • Monaco IDE Write VFS to storage/sandbox Publish Diff & Monaco IDE Certify 100% reproduction ON_AST_PASS R:1 W:1" [ref=e723] [cursor=pointer]:
            - generic [ref=e724]:
              - generic [ref=e725]: G5.3
              - generic [ref=e726]: Sandbox IDE
              - generic [ref=e727]: RDY
            - generic "Diff View • Dual Scores • Monaco IDE" [ref=e730]
            - generic [ref=e731]:
              - generic "Write VFS to storage/sandbox (materialize_vfs)" [ref=e734]: Write VFS to storage/sandbox
              - generic "Publish Diff & Monaco IDE (publish_sandbox)" [ref=e737]: Publish Diff & Monaco IDE
              - generic "Certify 100% reproduction (certify_bundle)" [ref=e740]: Certify 100% reproduction
            - generic [ref=e741]:
              - generic [ref=e742]: ON_AST_PASS
              - generic [ref=e743]:
                - 'generic "Reads from: store_vfs_sandbox" [ref=e744]': R:1
                - 'generic "Writes to: store_vfs_sandbox" [ref=e745]': W:1
          - 'button "R.R Auth & Recovery RDY Tracking Loss · Phone PIN 2992 Guard PIN 2992 GUARD: ARMED (0/1) 1. Line & Content Tracking Check PENDING 2. Phone & Desktop Corporate Portal Audit PENDING 3. Guarded Teams PIN (2992) & Lockout Breaker PENDING 4. Restore Editor Window & Visual Modes PENDING 5. Re-Verify Tracking & Align Frontier PENDING ON_TRACKING_LOST R:1 W:1" [ref=e746] [cursor=pointer]':
            - generic [ref=e747]:
              - generic [ref=e748]: R.R
              - generic [ref=e749]: Auth & Recovery
              - generic [ref=e750]: RDY
            - generic "Tracking Loss · Phone PIN 2992 Guard" [ref=e753]
            - generic [ref=e754]:
              - generic [ref=e755]: "PIN 2992 GUARD: ARMED (0/1)"
              - generic [ref=e760]:
                - generic [ref=e763]: 1. Line & Content Tracking Check
                - generic [ref=e764]: PENDING
              - generic [ref=e765]:
                - generic [ref=e768]: 2. Phone & Desktop Corporate Portal Audit
                - generic [ref=e769]: PENDING
              - generic [ref=e770]:
                - generic [ref=e773]: 3. Guarded Teams PIN (2992) & Lockout Breaker
                - generic [ref=e774]: PENDING
              - generic [ref=e775]:
                - generic [ref=e778]: 4. Restore Editor Window & Visual Modes
                - generic [ref=e779]: PENDING
              - generic [ref=e780]:
                - generic [ref=e783]: 5. Re-Verify Tracking & Align Frontier
                - generic [ref=e784]: PENDING
            - generic [ref=e785]:
              - generic [ref=e786]: ON_TRACKING_LOST
              - generic [ref=e787]:
                - 'generic "Reads from: store_dag_config" [ref=e788]': R:1
                - 'generic "Writes to: store_dag_config" [ref=e789]': W:1
          - generic "sessions & projects (sessions · projects · session_projects) — Hover to highlight R/W DAG connections" [ref=e790]:
            - generic [ref=e797]:
              - generic [ref=e798]: sessions & projects
              - generic [ref=e799]: SQLite
            - generic "sessions · projects · session_projects" [ref=e800]
            - generic [ref=e801]:
              - generic [ref=e802]: 0 proj · 1 sess
              - generic [ref=e803]: No active project yet
            - generic [ref=e804]: 4W · 4R links
          - generic "bundle_maps & index (bundle_maps · map_parts · map_files) — Hover to highlight R/W DAG connections · Click to open Map Inspector" [ref=e806]:
            - generic [ref=e813]:
              - generic [ref=e814]: bundle_maps & index
              - generic [ref=e815]: Session DB
            - generic "bundle_maps · map_parts · map_files" [ref=e816]
            - generic [ref=e817]:
              - generic [ref=e818]: 0 map · 0 parts
              - generic [ref=e819]: 0 indexed files in _map.md
            - generic [ref=e820]: 4W · 3R links
          - button "frames & PNG store SQLite + Disk frames · frame_images · storage/frames/ 0 PNGs (0 B) 0 ok · 0 err · Pg 1 5W · 6R links Live Viewport" [ref=e822] [cursor=pointer]:
            - generic [ref=e827]:
              - generic [ref=e828]: frames & PNG store
              - generic [ref=e829]: SQLite + Disk
            - generic "frames · frame_images · storage/frames/" [ref=e830]
            - generic [ref=e831]:
              - generic [ref=e832]: 0 PNGs (0 B)
              - generic [ref=e833]: 0 ok · 0 err · Pg 1
            - generic [ref=e834]:
              - generic [ref=e835]: 5W · 6R links
              - generic [ref=e836]: Live Viewport
          - button "document_lines SQLite document_lines · session_reproduced_md 0 / 0 verified Max Ln 0 4W · 3R links Verified Lines" [ref=e841] [cursor=pointer]:
            - generic [ref=e848]:
              - generic [ref=e849]: document_lines
              - generic [ref=e850]: SQLite
            - generic "document_lines · session_reproduced_md" [ref=e851]
            - generic [ref=e852]:
              - generic [ref=e853]: 0 / 0 verified
              - generic [ref=e854]: Max Ln 0
            - generic [ref=e855]:
              - generic [ref=e856]: 4W · 3R links
              - generic [ref=e857]: Verified Lines
          - button "file_verification_runs Session DB file_verification_runs · codescan_audit 0/0 files matched 0 swarm runs · 0 repro .md 3W · 1R links" [ref=e862] [cursor=pointer]:
            - generic [ref=e869]:
              - generic [ref=e870]: file_verification_runs
              - generic [ref=e871]: Session DB
            - generic "file_verification_runs · codescan_audit" [ref=e872]
            - generic [ref=e873]:
              - generic [ref=e874]: 0/0 files matched
              - generic [ref=e875]: 0 swarm runs · 0 repro .md
            - generic [ref=e876]: 3W · 1R links
          - button "vfs_files & sandbox SQLite + Disk vfs_files · storage/sandbox/ 0 VFS · 0 AST ok 0 syntax error(s) 3W · 2R links Sandbox IDE" [ref=e878] [cursor=pointer]:
            - generic [ref=e883]:
              - generic [ref=e884]: vfs_files & sandbox
              - generic [ref=e885]: SQLite + Disk
            - generic "vfs_files · storage/sandbox/" [ref=e886]
            - generic [ref=e887]:
              - generic [ref=e888]: 0 VFS · 0 AST ok
              - generic [ref=e889]: 0 syntax error(s)
            - generic [ref=e890]:
              - generic [ref=e891]: 3W · 2R links
              - generic [ref=e892]: Sandbox IDE
          - button "dag_config & telemetry SQLite + WS dag_config_values · dag_edges · telemetry 0/25 edges · 0 cfg 2 device profiles · 2 live events 4W · 4R links" [ref=e897] [cursor=pointer]:
            - generic [ref=e904]:
              - generic [ref=e905]: dag_config & telemetry
              - generic [ref=e906]: SQLite + WS
            - generic "dag_config_values · dag_edges · telemetry" [ref=e907]
            - generic [ref=e908]:
              - generic [ref=e909]: 0/25 edges · 0 cfg
              - generic [ref=e910]: 2 device profiles · 2 live events
            - generic [ref=e911]: 4W · 4R links
        - generic [ref=e913]:
          - generic [ref=e914]: LIVE OPS
          - generic [ref=e918]:
            - generic [ref=e919]: Write
            - generic [ref=e921]: Read
            - generic [ref=e923]: Trigger / Detour
            - generic [ref=e925]: Drag Pan · Scroll Zoom
          - generic [ref=e930]:
            - generic "Vite dev server (port 5179) unreachable — connected directly to http://127.0.0.1:8000" [ref=e931]:
              - generic [ref=e932]: 9:40:54 AM
              - generic [ref=e933]: SYSTEM
            - 'generic "FastAPI unreachable: /api/projects -> TypeError: Failed to fetch | /api/document?summary_only=true -> TypeError: Failed to fetch (5ms, attempt #2)" [ref=e935]':
              - generic [ref=e936]: 9:40:52 AM
              - generic [ref=e937]: ERROR
    - navigation "Primary Workspaces and Lower-Level Views" [ref=e939]:
      - tablist "Workspace Modes" [ref=e940]:
        - generic [ref=e941]: VIEWS
        - tab "Capture" [selected] [ref=e942] [cursor=pointer]
        - tab "OCR" [ref=e949] [cursor=pointer]
        - tab "Sandbox" [ref=e958] [cursor=pointer]
      - generic "Lower-Level Fly-Out Drawers" [ref=e967]:
        - generic [ref=e968]: FLYOUT
        - button "Sub-Views" [ref=e969] [cursor=pointer]
        - button "Live Cam" [ref=e972] [cursor=pointer]
        - button "Lines" [ref=e976] [cursor=pointer]
        - button "Trace" [disabled] [ref=e980]
  - 'button "TELEMETRY | STANDBY | Tracing: Node 1 | 6ms | 0 tok" [ref=e985] [cursor=pointer]':
    - generic [ref=e988]: TELEMETRY
    - generic [ref=e989]: "|"
    - generic [ref=e990]: STANDBY
    - generic [ref=e991]: "|"
    - generic [ref=e992]: "Tracing: Node 1"
    - generic [ref=e993]: "|"
    - generic [ref=e994]: 6ms
    - generic [ref=e995]: "|"
    - generic [ref=e996]: 0 tok
    - generic [ref=e997]:
      - button "Restore window" [ref=e998]
      - button "Maximize directly to Full Window Dashboard" [ref=e1001]
```

# Test source

```ts
  38  |     expect(healthRes.status()).toBe(200);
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
> 138 |     await expect(page.getByTestId('vite-failover-banner')).toHaveCount(0, { timeout: 10000 });
      |                                                            ^ Error: expect(locator).toHaveCount(expected) failed
  139 |   });
  140 | 
  141 |   test('switching bundle parts in OCR Line Inspector sends switch_device_file=false without device hijack', async ({ page }) => {
  142 |     const activatePayloads: any[] = [];
  143 | 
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
```