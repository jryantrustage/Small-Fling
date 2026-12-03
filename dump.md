update the phase 2 to phase 3 dag node group integration and improve aesthetics. 
When a phase 2 process is completed sucessfully enable the following pre compilie check validations and substititions to accure by corrilation between the ocr line inspector source image ocr using the same type of connectors across each of the surfaces. Use the initial determinition of meta tags inside each page part to corrilate from the lines in each markdown part to the vfs / mfs generation of each begin and end page and determine if improvements are necessary to correct the following generalized issues below which occur during the ocr process. It's important to corrilate to the vfs individual file lines to the original image line gutter with a map which breaks down the hierarchy of part, file, line to the bundle parts and line tracking of bundle part lines.  Update the code to auto resolve the following issues which occur either during the ocr process or after the individual markdown parts are transformed into pages by page start /end tags. 

Assure there is a diff view of the changes and a score applied to not just the ocr but also to the correction of the common issues resulting from the ocr. the ocr issues are below, be sure to address then as necessary: 

Ran list workspace files
Analyzed package.json:L1-54
Killing task List workspace files
Ran list root files and git status · Exited with code 1
Ran run npm build to capture errors · Exited with code 1
Analyzed tsconfig.json:L1-15
Analyzed tsconfig.web.json:L1-10
Analyzed vite.config.ts:L1-33
Analyzed _READ_ME_FIRST.txt:L1-800
Ran list all source files
Ran snapshot original source and list src files
Ran analyze initial tsc errors per file
Analyzed azure-devops-service.test.ts:L1-16
Analyzed azure-devops-service.ts:L1-120
Analyzed figma-line -kflow.ts:L1-24
Analyzed tourManifest.ts:L1-120
Analyzed App.tsx:L1-120
Analyzed dagllayout.ts:L1-43
Ran scan source files for non-ASCII OCR artifacts
Ran check relative imports and filename casing mismatches · Exited with code 1
Analyzed tourManifest.ts:L280-400
Created inspect_repo.py
Ran inspect imports, casing, line counts, and non-ASCII
Analyzed workflow-definition.ts:L1-138
Analyzed DagCanvas.tsx:L490-593
Ran find truncated or merged document boundaries
Ran inspect non-empty lines of data-lineage.ts
Ran check content after line 225 of _READ_ME_FIRST.txt
Ran check data-lineage imports, blank-line gaps, and dist timestamps
Ran search for references to data-lineage across repo
Ran check if data-lineage.ts stray lines duplicate other files
Ran check if data-lineage.ts is entirely duplicate stray lines
Analyzed IMPLEMENTATION_SUMMARY.md:L50-95
Ran check all src files for truncation or large brace imbalance
Ran check useCopiloTour imports and markdown code fences · Exited with code 1
Analyzed index.html:L1-12
Analyzed playwright.config.ts:L1-38
Created audit_phase1.py
Ran run Phase 1 audit script
Ran check first and last lines of all source files for dump artifacts · Exited with code 1
Ran check first and last lines of source files for dump fences
Analyzed AdhocResultsTable.tsx:L1-30
Analyzed Copilot0verlay.css:L1-20
Ran rename 17 OCR-mangled filenames with exact casing
Analyzed DagCanvas.tsx:L420-505
Edited vite.config.ts
Edited playwright.config.ts
Ran strip markdown fences and Part 3 appendix
Edited data-lineage.ts
Ran inspect DagCanvas drop handler and toolbox styles
Ran inspect unique error lines in tourManifest.ts
Analyzed tourManifest.ts:L2780-2835
Analyzed tourManifest.ts:L5960-6002
Ran check tourManifest format in ast-tour-indexer.ts
Analyzed ast-tour-indexer.ts:L465-515
Created fix_tour_manifest.py
Ran reconstruct tourManifest.ts cleanly from metadata
Ran fix SearchStoredWorkItemsPanel casing in tourManifest.ts
Analyzed DagCanvas.tsx:L1-35
Ran check NodeToolbox entries in tourManifest.ts · Exited with code 1
Analyzed tourManifest.ts:L1050-1120
Analyzed NODE_T0OLBOX_REFACTOR.md:L1-120
Ran check domExecutor selectors for NodeToolbox
Ran count remaining TS errors per file after Phase 2
Analyzed SKILL.md:L1-198
Ran list all src files with line and error counts for batching
Created wave1_fix_node.py
Ran Wave 1: Fix OCR errors across 62 Node & Shared TypeScript files in 10 parallel batches workflow · Wave 1: Fix 62 Node & Shared TypeScript files · 10/10 agents
Created wave2_fix_web.py
Ran Wave 2: Fix OCR errors across 41 Web/Copilot/Workflow files, 5 CSS files, scripts, and e2e tests in 12 parallel batches workflow · Wave 2: Fix 41 Web/Copilot/Workflow TS/TSX files + 5 CSS + 5 Scripts/E2E files · 12/12 agents

I completed the initial project audit and structural cleanup:
- Backed up the original OCR-generated files so we can run an exact before/after character diff analysis at the end.
- Renamed 17 OCR-mangled filenames (casing issues like `ConvertworkbookPanel.tsx`, digit swaps like `Copilot0verlay.tsx` / `Database0bjectPicker.tsx`, path-separator merges like `daglConfigSteps.tsx` and `dagllayout.ts`, and `figma-line -kflow.ts` → `figma-workflow.ts`).
- Stripped leftover markdown fences from the 4 CSS files and `AdhocResultsTable.tsx`, trimmed the Part 3 document dump appended to `workflow-definition.ts`, replaced the corrupted 11,955-line stray-fragment dump in `src/data-lineage.ts`, fixed `vite.config.ts` and `playwright.config.ts`, and cleanly reconstructed `tourManifest.ts` (clearing 1,271 errors).

I have now launched two parallel fixing waves covering all remaining 62 Node/shared TypeScript files and 41 Web/Copilot/Workflow files plus the 5 CSS files, `scripts/`, and `e2e/` files. I will run the full `npm run build` and test suite as soon as they finish.

Checked task Wave 2: Fix OCR errors across 41 Web/Copilot/Workflow files, 5 CSS files, scr...
Ran check remaining Node TS errors after Wave 1 · Exited with code 1
Ran check full npx tsc output right now


---

### Empirical OCR Character & Pattern Analysis

Diffing the original OCR snapshot against the fixed codebase across 4,873 paired modified lines revealed one standout diagnostic signal: **61.4% (2,990 / 4,873) of all corrupted lines lost their leading indentation and started at column 0** (typically long lines that wrapped or went through a second OCR pass). Any non-top-level line starting at column 0 should be treated as a high-risk zone even when it compiles cleanly (since strings, SQL, regexes, and CSS on those lines are also affected).

#### 1. Single-Character & Non-ASCII Substitutions (Ranked by Observed Count)

| OCR Output | Expected | Count | Typical Context / Example |
| :--- | :--- | ---: | :--- |
| `'` | `` ` `` | 919 | Template literals with `${...}` or multiline SQL/markdown |
| `]` | `)` | 480 | `}];` → `});`, `];` → `);`, callback/call endings |
| `}` | `)` | 359 | `}};` → `});`, test blocks and arrow callbacks |
| `o` | `0` | 235 | `=== o`, `1o`, `0o1`, `4opx`, `1o0%`, `#a7f3do`, `#1o232e` |
| `j` / `J` | `]` | 301 | `['a', 'b'j`, `['a'J.includes(`, `[aria-label="..."j` |
| `l` / `I` | `\` | 168 | `CXU\l\Product`, `C:\...\chrome.exe`, regex `I(18-85\)` |
| `I` / `l` | `\|` | 143 | Union types `string I null`, `string l undefined` |
| `-` | `'` | 85 | Empty string `''` misread as `-'` or `-''` |
| `:` | `;` | 80 | Trailing colon at EOL: `throw new Error(...):` |
| `l` | `]` | 79 | `text('\n')l;` → `text('\n')];` |
| `O` | `0` | 76 | `let i = O;`, `arr[O]`, `min-width: O` (and reverse `0`→`O` in filenames) |
| `(` | `{` | 68 | Template interpolation `$(pid}` → `${pid}` |
| `」` (U+300D) | `]` or `\|` | 58 | CJK corner bracket leaking into array/union syntax |
| `[` | `/` | 30 | Self-closing JSX `[>` → `/>` |
| `)` | `}` | 24 | `${expr)` → `${expr}`, JSX `{count)` → `{count}` |
| `;` | `:` | 24 | Ternary/object punctuation |
| `.` | `,` | 22 | Import/object separators `History.Image` → `History, Image` |
| `l` | `{` | 21 | `Array<l id: string }>` → `Array<{ id: string }>` |
| `‘` (U+2018) / `′` (U+2032) | `` ` `` or `'` | 24 | Smart/prime quotes replacing backticks |
| `{` | `(` or `}` | 31 | `y: 1 {))` → `y: 1 }))`, `} ; {` → `) : (` |
| `】` (U+3011) | `)` or `]` | 11 | Fullwidth bracket `typeof id === 'number'】` |
| `g` | `q` | 9 | `reg.query` → `req.query` |
| `s` | `$` | 8 | `'As{index}` → `` `A${index}` `` |
| `＊` (U+FF0A) / `＆` (U+FF06) / `，` (U+FF0C) | `*` / `&` / `,` | 10 | Fullwidth ASCII operator/punctuation leaks |
| `1` | `l` | — | CSS `1inear-gradient` → `linear-gradient` |

#### 2. Multi-Character Combinations to Verify in Post-Processing

| Category | OCR Combinations to Detect | Expected Restoration |
| :--- | :--- | :--- |
| **Logical OR (`\|\|`)** | `ll`, `Il`, `II`, `\|l`, `l\|`, `I\|`, isolated `l` or `I` between boolean operands | `\|\|` |
| **Call / Block Closers** | `}];`, `}};`, `}}];`, `}]`, `]}`, `}]}` , `];`, `{))` | `});`, `}));`, `))`, `))} `, `);`, `}))` |
| **JSDoc & Block Comments** | `[>>`, `>[`, `＊/` | `/**`, `*/` |
| **JSX Tags & Fragments** | `[>`, `>>`, `>[>`, `>[>>`, `Λgv` | `/>`, `<>`, `</>`, `</a>`, `</svg>` / `<g>` |
| **Ternary JSX Wrappers** | `] ; [`, `} ; {`, `] : [` | `) : (` |
| **Template Literals & Escapes** | `'...${...}'`, `$(x}`, `${x)`, `$x}`, `l'`, `]`\``]`\``]`, `In` / `in` / `(n` | `` `...${...}` ``, `${x}`, `` \` ``, `` \`\`\` ``, `\n` |
| **Empty Strings** | `-'`, `-''`, `--`, `` ` ` ``, `: ;`, `?? ;` | `''` |
| **Paths & Regex Escapes** | `\\` → `\l`, `l\`, `lI`, `\I`, `II`, `ll`, `l`; `\d+` → `\Id+`; `^0+` → `ao+`; `^_+\|_+$` → `^_+l_+$` | `\\`, `\d+`, `^0+`, `^_+\|_+$` |
| **Numeric Zero Sequences** | `1oo`, `6oo`, `6o0`, `1o`, `1o0%`, `4opx`, `3opx`, `0o1`, `=== o`, `> o`, `?? o`, `a-zA-Zo-9` | `100`, `600`, `10`, `100%`, `40px`, `30px`, `001`, `0`, `a-zA-Z0-9` |
| **Symmetric-Letter Case Degradation** | **6 letters account for ~96% of all case errors**: `s↔S` (443×), `w↔W` (393×), `o↔O` (281×), `c↔C` (198×), `u↔U` (34×), `v↔V` (35×), plus `x↔X`, `z↔Z`, `p↔P`, `k↔K` | `JSON` (`JsoN`/`JSoN`), `XLSX` (`XLsX`), `CSV` (`csv`/`Csv`), `POST` (`PosT`), `SELECT`/`FROM`/`WHERE`/`INTO`/`VALUES` (`SELEcT`, `FRoM`, `wHERE`, `INTo`, `VALuEs`), `useState` (`usestate`), `onClick` (`onclick`), `onClose` (`onclose`), `toString` (`tostring`), `toLocaleString` (`toLocalestring`), `toISOString` (`toIsostring`), `startsWith` (`startswith`), `process.env` (`process.enV`), `SQLite` (`sQLite`), `SVG` (`svG`), `Workflow` (`workflow`) |
| **Merged Tokens (Dropped Spaces)** | `thrownew`, `newError(`, `typeofid`, `asHTMLElement`, `asstring`, `NOTNULL`, `ONCONFLICT`, `CONTAINSWORDS`, `WHEREnode_id`, `WHERE@@`, `Basic${`, `FROMsqlite_schema`, `REFERENCES...`, `9px1opx`, `0 03opx` | Restore single space between keyword/operator/SQL/CSS tokens |
| **Document / Splitter Artifacts** | Filenames with `l`/`I` for `/` or `\` (`dagllayout.ts`, `daglConfigSteps.tsx`); leading `'css`/`css`/`chars="..." -->`/` ```typescript `; trailing ` ``` `; embedded `# ... (Part N of M)` directory trees; sparse blank-line dumps | Rename paths to match imports with exact casing; strip fences/headers; detect & flag truncated EOFs or >10 consecutive blank lines |

---

### Prompt to Improve Your OCR Post-Processor (Compile-Check Loop)

You can copy and use the prompt below directly in your OCR post-processing pipeline (feeding it the OCR'd files, directory tree, and compiler/linter output):

````markdown
You are an OCR Code Post-Processor repairing a TypeScript / React / CSS project reconstructed via OCR, using compiler and build verification in a strict iterative loop.

## Step 1 — Pre-Compile Structural & Filename Audit (Run Before Fixing Syntax)
1. **Strip extraction artifacts**: Remove stray opening/closing markdown fences (```` ``` ````, ```` ```typescript ````, leading `css` / `'css`, `chars="..." -->`) and any appended document-splitter headers (e.g. `# ... (Part X of Y)`, `## Directory Structure`, ASCII tree listings).
2. **Detect corrupted/truncated files**: Flag any file with:
   - An abrupt mid-block/mid-expression EOF or severe `{}` / `()` imbalance;
   - Abnormal blank-line gaps (e.g. ≥ 10 consecutive blank lines indicating stray re-OCR fragments).
3. **Normalize filenames & exact casing before compiling**:
   - Cross-reference every relative `import` specifier against files on disk (case-sensitively, as required by `forceConsistentCasingInFileNames`).
   - Repair OCR path-separator merges where `/` or `\` became `l` or `I` (e.g. `dagllayout.ts` → `dag/layout.ts`, `daglConfigSteps.tsx` → `dag/ConfigSteps.tsx`), digit/letter swaps (`0` ↔ `O` such as `Copilot0verlay` / `Database0bjectPicker`), and lowercase degradation on symmetric letters (`w`, `s`, `c`, `o`, `v`, `x`, `u`, `z`) in PascalCase/camelCase filenames.

## Step 2 — High-Risk Line Identification
Pay special attention to **lines that lost leading indentation (start at column 0 inside an indented block)**. In OCR code recovery, >60% of corruptions cluster on these lines, including subtle runtime bugs inside string literals, SQL/WIQL queries, regexes, and CSS that the compiler will NOT flag.

## Step 3 — Targeted Character & Combination Verification Checklist
When inspecting compiler errors AND auditing column-0 / string / regex / CSS lines, systematically check every category below:

1. **Non-ASCII / Fullwidth Leakage (always sanitize outside intentional UI icons/copy)**:
   - `」` (U+300D) → `]` or `|`
   - `】` (U+3011) → `)` or `]`
   - `‘` (U+2018), `’` (U+2019), `′` (U+2032) → `` ` `` or `'`
   - `＊` (U+FF0A) → `*`, `＆` (U+FF06) → `&`, `，` (U+FF0C) → `,`, `『` / `》` / `Λ` → bracket/angle/tag chars
2. **Template Literals, Quotes & Empty Strings**:
   - Single quotes `'...'` containing `${...}` or multiline strings → backticks `` `...` ``
   - Broken interpolations: `$(expr}`, `${expr)`, `$expr}`, `s{expr}` → `${expr}`
   - Escaped backticks: `l'` → `` \` ``, `]`\``]`\``]` → `` \`\`\` ``
   - Empty strings mangled as `-'`, `-''`, `--`, `` ` ` ``, `*`, or omitted (`? x : ;` → `? x : ''`)
3. **Delimiters, Brackets & Punctuation**:
   - Closing call/callback mangles: `}];` / `}};` → `});`, `}}];` → `}));`, `];` → `);`, `}]}` → `))}`, `{))` → `}))`
   - Array/attribute closers: `j`, `J`, `l` before `,`, `)`, `.`, `;`, or `"` → `]`
   - Opening brace drops/swaps: `Array<l ...>` → `Array<{ ... }>`, `catch (e) stmt` → `catch (e) { stmt }`, `( a, b })` → `({ a, b })`
   - Ternary JSX parens: `] ; [` or `} ; {` → `) : (`
   - Statement/separator swaps: trailing `:` → `;`, `.` → `,` in imports/objects, `;` → `:` in ternaries/objects
4. **Operators, Pipes & Escapes**:
   - Logical OR: `ll`, `Il`, `II`, `|l`, `l|`, `I|`, or stray `l`/`I` between expressions → `||`
   - Type union / bitwise OR: `I`, `l`, `—` between types/tokens → `|`
   - Escaped backslashes in paths/regexes/queries: `\l`, `l\`, `lI`, `\I`, `II`, `ll` → `\\`
   - Broken regex/string escapes: `(n`, `In`, `\r?in+` → `\n`, `\r?\n+`; `\Id+` → `\d+`; `ao+` → `^0+`; `^_+l_+$` → `^_+|_+$`
5. **Comment & JSX Delimiter Combinations**:
   - `[>>` → `/**`, `>[` → `*/`, `＊/` → `*/`
   - `[>` → `/>`, `>>` → `<>`, `>[>` → `</>`, `>[>>` → `</a>`, `Λgv` → `</svg>` or `<g>`
6. **Digit vs. Letter Swaps & CSS Values**:
   - `o` / `O` ↔ `0` in numeric literals, loops (`= O`), array indices (`[O]`), comparisons (`=== o`, `>= 1o`), character classes (`a-zA-Zo-9`), CSS sizes/weights (`4opx`, `1o0%`, `6oo`, `min-width: O`), and hex colors (`#eof2fe`, `#a7f3do`, `#1o232e`)
   - `1` ↔ `l` (e.g. `1inear-gradient` → `linear-gradient`)
   - `g` ↔ `q` (e.g. `reg.query` → `req.query`)
7. **Symmetric-Letter Case Degradation (`s/S`, `w/W`, `o/O`, `c/C`, `u/U`, `v/V`, `x/X`, `z/Z`)**:
   - Restore canonical casing for JS/TS/React globals & hooks (`JSON`, `XLSX`, `useState`, `useEffect`, `useMemo`, `onClick`, `onChange`, `onClose`, `toString`, `toLocaleString`, `toISOString`, `startsWith`, `indexOf`, `process.env`), HTTP methods (`POST`), SQL/WIQL keywords (`SELECT`, `FROM`, `WHERE`, `INTO`, `VALUES`), and project identifiers (always verify exact casing against the defining declaration/export).
8. **Merged Tokens (Dropped Spaces) & Clipped Line Endings**:
   - Split merged keywords/types/SQL/CSS tokens (`thrownew`, `newError(`, `typeofid`, `asHTMLElement`, `NOTNULL`, `ONCONFLICT`, `CONTAINSWORDS`, `WHEREnode_id`, `WHERE@@`, `Basic${`, `9px1opx`).
   - Check for right-margin clipped lines (missing `: ''`, closing `}`, `)`, or quote at EOL).

## Step 4 — Compile-Check & Runtime Verification Loop
1. Run the project's full type-check and build commands (e.g. `tsc --noEmit`, web `tsc -p tsconfig.web.json --noEmit`, bundler build such as `vite build`, and CSS parser/minifier check).
2. Fix **syntax errors first** (TS1005/TS1128/TS1109/TS1002/TS1127/TS1381/TS17002), because a single syntax error masks downstream semantic errors.
3. Re-run the compiler to surface and fix **semantic/casing/type errors** (TS2304/TS2305/TS2307/TS2339/TS2551/TS1261), verifying every identifier against its true declaration rather than adding type casts or `any`.
4. After achieving 0 compile/build errors, run a **post-compile silent-bug sweep** on string literals, SQL/WIQL templates, regexes, and CSS (specifically scanning column-0 lines and all patterns in Step 3), then run the full test suite (`npm test`) and fix any runtime assertion failures caused by OCR typos inside strings or regexes.
5. Repeat until build, CSS/bundle output, and tests all pass with 0 errors. Never silence errors by deleting tests, weakening assertions, or inserting `@ts-ignore`/`any`.
````