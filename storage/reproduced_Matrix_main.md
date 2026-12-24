contracts/compilability-token-slicer.md'

<!-- CODESCAN_FILE_START path="prompts/copilot sandbox dixui insuranceapp trace and compilableapi contracts/compilability-token-slicer.md" type=".md" size="15616" lines="130" chars="15608"startLine="3" endLine="136" -->
、、markdown
# Enable File Table & AsT Validation DAG Selected Dependencies in Compilable Context Tokenslicer with Automatic Stitched API Contracts

Implement end-to-end selection handoff and automatic API contract stitching between the **FileTable ('ScanTable')**, the **Pre-Export AST Validation & Cleanup DAG('AstValidationDagPipeline')**, and the **Compilable Context Token slicer('ContextTokenslicerModal' / ‘CrossStackContractCanvas')** in this codebase.

---

## Problem Statement & Current Gaps

1. **Missing Selection Handoff on Quick Launch ('src/components/AstValidationDagPipeline.tsx')**:
- Clicking '[data-testid="dag-open-slicer-btn"j' ('title="open Compilable Context Tokenslicer (Ts/Node)"') currently only calls 'store.setIsContextslicerModalopen(true)'.
- It does *not* pass the File Table's checked files ('store.selectedFileIds'), pinned seeds('store.pinnedFileIds'), or the AsT Validation DAG's auto-selected dependencies('store.autoSelectedDependencyIds' /‘store.astValidationResult.autoSelectedFileIds'/'finalFileIds').

2. ***"clear Orange Flags (Keep Checked)"* State Edge Case ('src/components/ScanTable.tsx' &'src/store/useAppstore.tsx')**:
- In 'ScanTable.tsx', clicking **clear Orange Flags (Keep Checked)** invokes'store.clearDependencyFlags(false)', which clears 'store.autoSelectedDependencyIds' to an empty'Set' while keeping all user-checked seeds and DAG-selected dependencies checked in'store.selectedFileIds' (e.g., '77 / 436 checked') and retaining ‘store.astValidationResult'('originalFileIds','finalFileIds‘,‘autoSelectedFileIds').
- Opening the Compilable Context Token slicer must check/seed the selected dependencies**both** while orange flags are active **and** after orange flags have been cleared with **KeepChecked**.

3. **Non-Relative Intra-Project Module Resolution Gap in Pre-Export AsT DAG('server/verifier.ts')**:
- ‘cleanAndValidateAstSelection' and 'verifyCompilationIntegrity' in ‘server/verifier.ts'currently only resolve relative imports ('dep.specifier.startswith('.')').
- Projects using 'tsconfig.json' 'baseurl'/'paths' aliases or 'src/'-rooted imports (such as'api/InsuranceAppService' or ‘contexts/InsuranceAppContext' in ‘DIxuI', which'buildworkspaceModuleResolver' in 'server/slicer/adapters/tsNodeAdapter.ts' already resolves)fail to auto-select those service/API client dependency files during the AsT Validation DAG run,omitting outbound API call symbols from the DAG dependency set.

4. **Unchecked Symbols & Undetermined Stitched API Contracts on Slicer Open('src/components/ContextTokenslicerModal.tsx')**:
- On open,'ContextTokenslicerModal' indexes all ‘'store.files' with ‘selectedSeedIds = []j'(nothing checked in 'CrossstackContractCanvas') and leaves ‘result = null'.
- Neither intra-workspace API contracts nor cross-project sibling bundles/scans (e.g..consumer ‘scans/DevCode/DIxuI_impact.xml' paired with producer'markdowns/DevCode/InsuranceApp_impact_map.md' or ‘scans/DevCode/InsuranceApp_impact.xml') areautomatically correlated and sliced to determine 'stitchedContracts' ('result.plan.stitchedContracts','stitchedContractFlows', Bézier contract splines, and'BackendPathway'hops).

---

## Implementation Requirements

### Phase 1: Align Intra-Project Module Resolution in 'server/verifier.ts'

1. Update ‘cleanAndValidateAstSelection' and verifyCompilationIntegrity' in
- Relative specifiers ('./*','../*'), including TypeScript EsM '.js'/'.jsx'/'.mjs'/'.cjs' to'.ts'/'.tsx'/'.d.ts' remapping.
- Project-scoped 'tsconfig.json' / 'tsconfig.*.json''compileroptions.baseurl' and'compileroptions.paths' wildcard rules (matching the containing file's project root, strippingJSON comments safely).
- Same-project 'src/'-rooted non-relative specifiers (e.g., 'api/InsuranceAppService' ->'<project>/src/api/InsuranceAppService.ts') when the specifier does not match an external'node_modules' package in ‘package.json'‘dependencies'/‘devDependencies'/'peerDependencies'and resolves to an existing file in 'allFiles'.
2. Ensure any resolved intra-project module (including API facade/service files, hooks,contexts, and DTo types) is added to 'autoSelectedFiles' ('autoSelectedFileIds') and traversedtransitively when 'autoSelectNecessary' is enabled.

---

### Phase 2: Store Launch Context & Selection Provenance ('src/types/index.ts' &'src/store/useAppstore.tsx')

1. Add a typed 'slicerSelectionlaunchContext' interface in 'src/types/index.ts':
    'ts
   export interface slicerSelectionLaunchContext {
     launchId: number;
     source: 'dag_quick_launch' | 'table_selection' | 'menu' | 'tour';
     checkedFileIds: string[l;
     explicitSeedFileIds: string[l;
     autoDependencyFileIds: string[l;
     checkedNormalizedPaths: string[l;
     explicitSeedNormalizedPaths: string[l;
     autoDependencyNormalizedPaths: string[l;
     autoDetermineContracts: boolean;
     scopeFilesToSelection?: boolean;
   }
   ```
6o 2. In 'src/store/useAppstore.tsx':
- Add ‘slicerLaunchContext: SlicerSelectionLaunchContext | null' to ‘AppState' (default'null') and expose 'openContextslicerwithSelection(options?: { source?: SlicerSelectionLaunchContext['source'J; autoDetermineContracts?: boolean; scopeFilesToSelection?: boolean })' plus ‘clearslicerLaunchContext()'.
   - Build 'openContextslicerwithSelection' from current store state:
- 'checkedIds': 'store.selectedFileIds' (if non-empty and '< store.files.length', or if'store.autoSelectedDependencyIds.size > o' or 'store.astValidationResult !== null' or'store.pinnedFileIds.size > o').
      Recover ‘autoDepIds':
Primary: 'Array.from(store.autoSelectedDependencyIds).filter(id => store.selectedFileIds.has(id))'.
- Fallback when **Clear Orange Flags (Keep Checked)** was clicked('autoSelectedDependencyIds.size === o' while'astValidationResult?.autoSelectedFileIds?.length'):'store.astValidationResult.autoSelectedFileIds.filter(id => store.selectedFileIds.has(id))'.
       Recover ‘explicitSeedIds':
- Checked file IDs not in 'autoDepIds' (if empty because all checked files were flagged,fall back to ‘'store.pinnedFileIds' intersected with 'checkedIds', or'astValidationResult?.originalFileIds' intersected with ‘checkedIds', or ‘checkedIds').
- Normalize file paths via ‘cleanPath' / ‘normalizePath'('f.fullName ll f.name') so symbolmatching works seamlessly across prefixed scan paths like 'DevCode/DIxuI/src/index.tsx' and'src/index.tsx'.
- Open the modal ('isContextslicerModalopen: true') with ‘slicerLaunchContext' populatedand 'autoDetermineContracts: true'.
3. Update:
- 'src/components/AstValidationDagPipeline.tsx': Change '[data-testid="dag-open-slicer-btn"j''onclick' to call 'store.openContextslicerwithSelection({ source: 'dag_quick_launch', autoDetermineContracts: true )'. Update button tooltip/badge when 'store.selectedFileIds.size >O' to indicate how many checked files / DAG dependencies will seed the slicer.autoDetermineContracts: true )'. Update button tooltip/badge when 'store.selectedFileIds.size >o' to indicate how many checked files / DAG dependencies will seed the slicer.
- 'src/App.tsx' (Quality / Tools menu -> 'Context Token slicer'): when'store.selectedFileIds.size > 0 && store.selectedFileIds.size < store.files.length' (or'store.autoSelectedDependencyIds.size > o'), invoke 'store.openContextslicerwithSelection({source: 'menu', autoDetermineContracts: true )' so table/DAG selections are respected from anyentry point.

---

### Phase 3: Pre-Check Selected Dependencies & Determine Stitched API Contracts('server/index.ts','src/utils/engine.ts',‘src/components/ContextTokenslicerModal.tsx','src/components/slicer/CrossStackContractCanvas.tsx')

1. **support Sibling '.xml' Scans in Cross-Project Auto-Correlation ('server/index.ts' &'src/utils/engine.ts')**:
- Extend 'PosT /api/slicer/correlate' in 'server/index.ts' to accept 'targetScanPaths?:string[j'(or ‘.xml' paths inside 'targetMarkdownPaths') in addition to '.md'/_map.md' bundles:
- Safely resolve '.xml' paths within ‘ctx.scansDir'('iswithinDir(resolved, ctx.scansDir)'), parse '<File Name="..." FullName="...">' entries (skipping binary/font/imageextensions just like markdown unpacking), tag 'sourceProject' with the inferred project name,and merge with 'primaryFiles' before calling 'indexWorkspaceForslicer(mergedFiles, options)'.
- In 'ContextTokenslicerModal.tsx', include sibling '.xml' scans from 'store.availableScans'(excluding the currently loaded primary scan) alongside ‘store.availableMarkdowns' in'correlatableTargets' so backend repos scanned as XML (e.g..'scans/DevCode/InsuranceApp_impact.xml') or exported as Markdown('markdowns/DevCode/InsuranceApp_impact_map.md') are both available for correlation.

2. **Map Checked Files & DAG Selected Dependencies to 'selectedSeedIds' ('src/components/ContextTokenslicerModal.tsx')**:
- Add a path-matching helper that matches a 'slicerSymbolNode''s normalized 'filePath'against 'slicerLaunchContext.checkedNormalizedPaths' (handling exact normalized match as well asstripped container prefix match such as 'DevCode/DIxUI/src/index.tsx' <-> 'DIxUI/src/index.tsx'<-> 'src/index.tsx', while never cross-matching files from a correlated target producer project).
- Add an input-scope toggle pill in 'ContextTokenslicerModal' when 'slicerLaunchContext' haschecked files:
- **Seed from Checked + DAG Deps ('N' files)** (default: indexes visible workspace + correlated producer targets so cross-layer routes/contracts resolve, and checks all sliceablesymbols in the 'N' checked/dependency files).
- **strict Checked Files Only ('N' files)** (restricts 'primaryInputFiles' strictly to the'N' checked + DAG-selected files).
     - **Full Workspace ('M' files)**.
- when 'handleIndexWorkspace' (or auto-correlation) completes and an active'slicerLaunchContext' is present:
- Identify all visible symbols ('visibleSyms') residing in 'checkedNormalizedPaths' (covering **both** user-checked seed files and DAG 'autoDependencyNormalizedPaths').
- Select/check those symbol IDs into 'selectedSeedIds' (prioritizing non-pure-type runtime/callable/component/entrypoint/hook/api_client/route_handler symbols, plus exportedinterfaces/types in selected dependency files when no runtime symbols exist in a file).
- Maintain two lookup sets ('tableSeedSymbolIdSet' and ‘dagAutoDepSymbolIdSet') passed into'CrossStackContractCanvas'.'CrossStackContractCanvas'.

3. **Automatic Stitched API Contract Determination**:
    when 'slicerLaunchContext?.autoDetermineContracts' is 'true':
1. **step A - Index Primary Files & Check Dependency Seeds**: Run 'indexSlicerWorkspaceApi'and pre-check 'selectedSeedIds' from the table + DAG dependencies.
     2. **step B - Auto-Discover & Correlate Missing Producer Contracts (Cross-Project)**:
- Inspect whether the checked seed/dependency files contain outbound HTTP/ws consumer calls or service-facade calls (e.g., **Service.*', '*Apiclient.*', 'fetch', 'axios', 'REACT_APP_*_API_*','VITE_*_API_*') that lack a matched ‘producerSymbolId' in the single-project index.
- If unmatched consumer calls exist (or 'stitchedContracts' would be empty for a frontend-only scan) and ‘correlatableTargets' contains candidate sibling projects:
            Rank 'correlatableTargets' deterministically using:
1. Same parent folder in 'scans/<Folder>/' or ‘markdowns/<Folder>/' (e.g., 'DevCode/DIxUI_impact.xml' ->‘DevCode/InsuranceApp_impact_map.md' or'DevCode/InsuranceApp_impact.xml'), preferring '_map.md' first, then '.md', then '.xml'.
2. Identifier token overlap with consumer facade service names / env keys (e.g..'InsuranceAppService' -> ‘InsuranceApp').'InsuranceAppService' -> ‘InsuranceApp').
- Automatically invoke 'correlateslicerProjectsApi' against the top matching sibling target(s) (with cancellation protection via 'indexReqSeqRef'), merge the index, and re-apply'selectedSeedIds' from the checked table + DAG dependency files.
     3. **step C - Auto-Execute slicer Plan & Compile Gate to Populate Stitched Contracts**:
- Immediately invoke ‘handleRunslicer(mode, resolvedSeedIds)' (with'stitchCrossLayerContracts: true') so 'result.plan.stitchedContracts', 'stitchedContractFlows','result.backendPathways','CrossStackContractCanvas' active Bézier splines, and compileverification badges are computed and displayed automatically upon modal open.
4. Update 'notice' banner with a clear summary: e.g., *"Checked K symbol(s) across 77 Table+ AsT DAG selected files (1 seed + 76 auto-deps) and determined M stitched API contract(s)."*
- Also support programmatic command dispatch via 'analyzer:slicer-command' ('action: 'apply-dag-selection'') for Guided Tours and E2E tests.

4. **visual Provenance & Filtering in ‘src/components/slicer/CrossStackContractCanvas.tsx'**:
- Accept optional 'tableSeedSymbolIds?: Set<string>' and 'dagAutoDepSymbolIds?: Set<string>'props.
     Render compact provenance pills on file group headers and symbol rows in the Left Pane:
- Cyan pill 'Seed' for explicit user-checked/pinned files.
- Orange pill 'DAG Dep' (matching ScanTable's orange auto-dependency visual language) forAST DAG auto-selected dependency files.
- Extend the Left-Pane filter bar ('All I Mapped  Unmapped') with a 'DAG Checked (count)'filter chip (or toggle) so users can focus exclusively on the checked table + DAG dependencysymbols and their stitched contracts on the Right Pane.
- Auto-expand right-pane contract groups that are actively linked ('isActive') to the checkedDAG symbols so stitched contracts and their 'BackendPathway' hops ('Route -> Middleware ->Controller -> Orchestrator -> Repository') are immediately visible.

---

### Phase 4: Respect Presentation Mode, Tour Manifest & Verification

1. **Presentation / Low-Flicker Mode**:
- Honor 'store.presentationMode' ('lowFlicker') on any new loading indicators, badges, andtransitions (avoid layout jumps or continuous pulse animations when 'presentationMode' isactive).
2. **Tour / Test Instrumentation**:
- Preserve existing 'data-testid' attributes ('dag-open-slicer-btn', 'context-token-slicer-modal','slicer-correlation-bar','slicer-run-btn', etc.) and add deterministic 'data-testid'hooks for new controls (e.g., 'slicer-dag-selection-banner', 'slicer-scope-toggle', 'slicer-


- Add focused regression tests in 'run-tests.mjs' (and/or 'e2e/copilot-workflows.spec.ts')covering:
1.‘cleanAndValidateAstSelection' resolving ‘tsconfig.json'‘baseUrl'/'paths' and ‘src/'-rooted imports (e.g.,‘api/InsuranceAppService') into ‘autoSelectedFileIds'.
2. Building 'slicerSelectionLaunchContext' both **before** and **after**'clearDependencyFlags(false)' (**Clear Orange Flags (Keep Checked)**), proving all 77 checkedfiles and DAG dependency provenance are preserved.
3. Mapping checked file paths (including container-prefixed scan paths like'DevCode/DIxuI/src/...') to 'selectedSeedIds' without false-positive matches in correlatedtarget projects.
4. End-to-end stitched contract determination ('DIxuI' consumer service calls auto-correlated with sibling 'InsuranceApp' routes/openAPI specs -> non-empty'result.plan.stitchedContracts').
   - Run 'npm test' and 'npm run build'('tsc && vite build') and verify 'o' errors.

```
<!-- CODESCAN_FILE_END -->



### 2. 'prompts/copilot sandbox dixui insuranceapp trace and compilable api contracts/copilotsandbox dixui insuranceapp trace and compilable api contracts.md'










Read
Completed with input: {
  "path": "C:\\DevAnalysis\\internal-open-sourcel\Analyzer"


session_store_sql
Completed with input: {
   "description": "Check recent Analyzer sessions",
"query": "SELECT id, cwd, summary, created_at, updated_at FROM sessions WHERE created_at >=now() - INTERVAL '7 days' ORDER BY updated_at DESC LIMIT 1O"


session_store_sql
Completed with input: {
   "description": "Check local recent sessions",
"query": "SELECT id, cwd, summary, created_at, updated_at FROM sessions ORDER BY updated_atDESC LIMIT 10",
  "source": "local"


Read
Completed with input: {
   "path": "c:llUserslljrz3108\lOneDrive - Trustagel\Markdowns\\Internal open sourcel\Analyzer"
}

Read
Completed with input: {
  "path": "C:\\DevAnalysisllinternal-open-sourcel\Analyzer\lsrc"


Read
Completed with input: {
   "path": "C:\\DevAnalysisllinternal-open-sourcel\Analyzer\\server"


Read
Completed with input: {
   "path": "C:\\DevAnalysis\\internal-open-sourcel\Analyzer\\markdowns"


I found the prompt instructions and a matching screenshot ('Screenshot 2026-12-23 103705.png')in the folder. Next, I'll inspect the screenshot and search the codebase for the compilabilitytoken slicer, file table DAG, stitched API contracts, and scan/build verification flows.

Read
Completed with input: {
"path": "c:\\Users\\jrz3108\\0neDrive - TruStagel\Markdownsl\Internal open sourcel\Analyzerl1Screenshot 2026-12-23 103705.png"


Search for '(?i)(compilability|token slicer|selected dependencies|stitched)'

Search for ‘(?i)(compilability|slicer|stitched|sandbox|exclusion/verif)'

Read
Completed with input: {
   "path": "C:\\DevAnalysis\linternal-open-sourcellAnalyzer\lworkers"


Read
Completed with input: {
   "path": "C:\\DevAnalysisl\internal-open-source\\Analyzer\\markdowns\\DevCode"


I've analyzed the screenshot showing the 4-stage AsT Validation DAG, the purple Token Slicerquick-launch button, the '77 / 436 checked' count, and the 'Auto-Selected Dependency (AsT / Ts /package.json) 76 files' banner. Next, I'll inspect the component, store, slicer, and scan/verifier implementations to trace both workflows in detail.

Read
Completed with input: {
"path": "C:I\DevAnalysis\\internal-open-source\\Analyzer\\srcllcomponents"


Read
Completed with input: {
   "path": "C:\\DevAnalysis\\internal-open-sourcel\Analyzer\lsrcllstore"


Read
Completed with input: {
  "path": "C:l\DevAnalysisllinternal-open-sourcel\Analyzer\\server\\slicer"


Read
Completed with input: {
  "path": "C:l\DevAnalysisllinternal-open-sourcel\Analyzer\\.gitignore"


Read
Completed with input: {
   "path": "c:l\Usersl\jrz3108\\oneDrive - TruStagel\Markdowns\\Internal open source"


Read , lines 1 to 250
Completed with input: {
"path": "C:\\DevAnalysis\linternal-open-sourcel\Analyzerllsrcllcomponentsl\AstValidationDagPipeline.tsx",
  "view_range":[
    ;,
    250
  ]


Read , lines 1 to 250
Completed with input: {
"path": "C:\\DevAnalysis\linternal-open-sourcel\Analyzerllsrcllcomponentsl\MicroDagPipeline.tsx",
  "view_range":[
    ;,

  ]


Read , lines 1 to 250
Completed with input: {
   "path": "C:l\DevAnalysisllinternal-open-sourcel\Analyzerllsrc\\storellscanstore.tsx",
  "view_range":[
    ;,
    250
  ]
}

Read , lines 1 to 200
Completed with input: {
  "path": "C:\\DevAnalysisllinternal-open-sourcel\Analyzerllserverllslicer\\tourBridge.ts",
  "view_range":[
    ;,
    200
  ]


Read
Completed with input: {
  "path": "C:\\DevAnalysisl\internal-open-sourcel\Analyzer\lsrc\lcomponents\\slicer"


Read  lines 251 to 600
Completed with input: {
"path": "C:\\DevAnalysisllinternal-open-sourcelAnalyzerllsrcllcomponents\lAstValidationDagPipeline.tsx",
  "view_range":[
    251,
    600
  ]


Read , lines 1 to 260
Completed with input: {
"path": "C:\\DevAnalysisllinternal-open-sourcel\AnalyzerllsrcllcomponentsllContextTokenslicerModal.tsx",
  "view_range":[
    ;,
    260
  ]


Read , lines 261 to 520
Completed with input: {
"path": "C:\\DevAnalysis\linternal-open-sourcel\AnalyzerllsrcllcomponentsllContextTokenslicerModal.tsx",
  "view_range":[
    261,
    520
  ]
}

Read , lines 1 to 260
Completed with input: {
  "path": "C:\\DevAnalysisllinternal-open-sourcel\Analyzer\lsrcllstorelluseAppstore.tsx",
  "view_range":[
    ;,
260
  ]


Read , lines 1 to 200
Completed with input: {
"path": "C:I\DevAnalysis\\internal-open-sourcelAnalyzer\lsrcllcomponents\lScanTable.tsx"
  "view_range":[
    ;,
    200
  ]


I've traced how ‘AstValidationDagPipeline' launches 'ContextTokenslicerModal' ('dag-open-slicer-btn' currently only toggles ‘isContextslicerModalopen' without passing ‘selectedFileIds' or'autoSelectedDependencyIds'). Next, I'll read the remainder of 'ContextTokenslicerModal.tsx','CrossstackContractCanvas.tsx','CopilotstudioDrawer.tsx', and 'server/slicer/orchestrator.ts'to see how seeds and stitched API contracts are resolved.

Read , lines 521 to 820
Completed with input: {
"path": "C:\\DevAnalysisllinternal-open-sourcel\AnalyzerllsrcllcomponentsllContextTokenslicerModal.tsx",
  "view_range":[
    521,
    820
  ]


Read , lines 821 to 1150
Completed with input: {
"path": "C:\\DevAnalysisllinternal-open-sourcel\AnalyzerllsrcllcomponentsllContextTokenslicerModal.tsx",
  "view_range":[
    821,
    1150
  ]


Read , lines 1 to 160
Completed with input:
  "path": "C:l\DevAnalysis\linternal-open-sourcel\Analyzer\\src\\featuresllcopilot-
guidellCopilotStudioDrawer.tsx",
    ;,
    160
  ]


Read , lines 1 to 260
Completed with input: {
   "path": "C:l\DevAnalysisllinternal-open-sourcel\Analyzerllserverllslicerllorchestrator.ts",
  "view_range":[
    ;,
    260
  ]


Read , lines 261 to 520
Completed with input: {
  "path": "C:l\DevAnalysisllinternal-open-sourcel\Analyzerllserverllslicer\lorchestrator.ts",
  "view_range":[
    261,
    520
  ]


Read , lines 1151 to 1650
Completed with input: {
"path": "C:\\DevAnalysis\linternal-open-sourcel\AnalyzerllsrcllcomponentsllContextTokenslicerModal.tsx",
  "view_range":[
    1151.
    1650
  ]
}

Read , lines 1 to 260
Completed with input: {
"path": "C:\\DevAnalysisllinternal-open-sourcelAnalyzerllsrcllcomponentsllslicerliCrossstackContractCanvas.tsx",
  "view_range":[
    ;,
    260
  ]


Read , lines 1 to 240
Completed with input: {
  "path": "C:\\DevAnalysisl\linternal-open-sourcel\Analyzer\lserverllslicer\\pathwayResolver.ts",
  "view_range":[
    ;,
    240
  ]


Read , lines 1 to 240
Completed with input: {
"path": "C:\\DevAnalysis\linternal-open-sourcel\AnalyzerllserverllslicerllcorrelatorllcrossProjectCorrelator.ts",
  "view_range":[
    ;,
    240
  ]


Read , lines 500 to 660
Completed with input: {
  "path": "C:\\DevAnalysisl\internal-open-sourcel\Analyzer\lsrc\lcomponents\\ScanTable.tsx",
"view_range":
    500,
    660
  ]


I've examined 'ContextTokenslicerModal.tsx', 'CrossStackContractCanvas.tsx', 'pathwayResolver.ts', and 'crossProjectCorrelator.ts'. Next, I'll inspect how 'ScanTable','ScansAndFilterSidebar', and 'useAppStore' manage AsT-selected dependencies, and then examinethe scan exclusion, sandbox build, and compilation verification pipeline ('verifier.ts','utils.ts','db.ts','pipelineEngine.ts').

Read , lines 661 to 860
Completed with input: {
   "path": "C:\\DevAnalysisllinternal-open-sourcel\Analyzer\lsrc\\components\\ScanTable.tsx",
  "view_range":[
    661,
    860
  ]


Search for 'autoSelectedDependencyIds|clearDependencyFlags|isContextslicerModalopen|runVa...'

Read , lines 1 to 220
Completed with input: {
"path": "C:\\DevAnalysis\linternal-open-sourcel\AnalyzerllsrcllcomponentsllScansAndFilterSidebar.tsx",
  "view_range":[
    ;,
    220
  ]


Read , lines 1 to 260
Completed with input: {
   "path": "C:\\DevAnalysisllinternal-open-sourcellAnalyzerllserverllverifier.ts",
  "view_range":[
    ;,
    260
  ]


Read , lines 1 to 260
Completed with input: {
  "path": "C:l\DevAnalysisllinternal-open-sourcel\Analyzer\\src\lutils\\pipelineEngine.ts",
  "view_range":[
    ;,
    260
  ]


Read , lines 861 to 980
Completed with input: {
   "path": "C:\\DevAnalysis\linternal-open-sourcellAnalyzer\lsrcllcomponentsllScanTable.tsx",
  "view_range":[
    861,
    980
  ]
}

Read , lines 261 to 650
Completed with input: {
  "path": "C:\\DevAnalysisllinternal-open-sourcel\Analyzerllserverllverifier.ts",
  "view_range":[
    261,
    650
  ]


Read , lines 1 to 260
Completed with input: {
  "path": "C:l\DevAnalysisllinternal-open-sourcel\Analyzer\\server\lutils.ts",
  "view_range":[
    ;,
    260
  ]
}

Read , lines 1 to 220
Completed with input: {
  "path": "C:\\DevAnalysisllinternal-open-sourcel\Analyzer\lserverlldb.ts",
  "view_range":[
    ;,
    220
  ]


Read , lines 261 to 520
Completed with input: {
  "path": "C:\\DevAnalysisl\linternal-open-sourcel\Analyzer\lsrcllutils\\pipelineEngine.ts",
"view_range":[
    261,
    520
  ]


I've reviewed 'ScanTable', 'verifier.ts', 'db.ts', and Steps 1-3 of 'pipelineEngine.ts'. Next,I'll read the rest of 'pipelineEngine.ts', 'verifier.ts', 'server/utils.ts', 'server/index.ts',and 'TreeView.tsx' to see how scan exclusions, original 'projectPath' metadata, skipped logs,and sandbox builds work end-to-end.

Read , lines 521 to 700
Completed with input: {
   "path": "C:\\DevAnalysis\linternal-open-sourcellAnalyzer\lsrcllutilsl\pipelineEngine.ts",
  "view_range":[
    521,
    700
  ]


Read , lines 261 to 600
Completed with input: {
   "path": "C:l\DevAnalysisllinternal-open-sourcel\Analyzer\\server\lutils.ts",
"view_range": [
261,
    600
  ]


Read , lines 651 to 1000
Completed with input: {
  "path": "C:\\DevAnalysisllinternal-open-sourcel\Analyzerllserverllverifier.ts",
  "view_range":[
    651,
    1000
  ]


Read , lines 1 to 260
Completed with input: {
  "path": "C:\\DevAnalysisllinternal-open-sourcel\Analyzerllserverllindex.ts",
  "view_range":[
    ;,
260
  ]


Search for ‘AstValidationDagPipeline|MicroDagPipeline'

Read , lines 200 to 450
Completed with input: {
  "path": "C:\\DevAnalysisl\internal-open-sourcel\Analyzer\lsrc\lcomponents\\TreeView.tsx",
  "view_range":[
200,
    450
  ]


Read , lines 601 to 960
Completed with input: {
  "path": "C:l\DevAnalysisllinternal-open-sourcel\Analyzer\\server\lutils.ts",
  "view_range":[
    601,
960
  ]


Read , lines 550 to 920
Completed with input: {
  "path": "C:\\DevAnalysisllinternal-open-sourcel\Analyzer\lserverllindex.ts",
  "view_range":[
    550,
    920
  ]


Read , lines 250 to 380
Completed with input: {
"path": "C:\\DevAnalysis\l\internal-open-sourcel\Analyzer\lsrcllfeaturesl\copilot-guidellCopilotstudioDrawer.tsx",
  "view_range":[
    250,
    380
  ]


Read
Completed with input: {
   "path": "C:l\DevAnalysis\linternal-open-sourcel\Analyzer\\scans"
}

I've traced ‘CopilotstudioDrawer'('analyzer:slicer-command'),‘iterateScan'/'buildScanRootHeader'(which embeds ‘ProjectPath',‘RepoRoot',and ‘GitDir' in '<Root>'), and'cleanAndValidateAstSelection'. Next, I'll check 'TreeView.tsx', the route handlers in'server/index.ts', 'slotProcessManager' in 'server/utils.ts', and 'scans/DevCode' to completethe architectural picture.

Read , lines 550 to 760
Completed with input: +
  "path": "C:\\DevAnalysisl\internal-open-sourcel\Analyzer\lsrcllcomponentsllTreeView.tsx",
  "view_range":[
    550,
    760
  ]


Search for ^'(GETIPOSTIDELETE|PUT) /api/

Read , lines 961 to 1320
Completed with input: {
  "path": "C:\\DevAnalysisllinternal-open-sourcellAnalyzer\lserver\lutils.ts",
  "view_range":[
    961,
    1320
  ]
}

Read
Completed with input: {
  "path": "C:\\DevAnalysisl\internal-open-sourcel\Analyzer\\scans\\DevCode"


Search for 'parseScanXml|ProjectPathlprojectPathjensureFilteredEntrypointShims|runLoopbac...'

Read , lines 1 to 90
Completed with input: {
"path": "C:\\DevAnalysis\linternal-open-sourcel\Analyzerllscansl\DevCodel\DIxUI_impact_skipped.log",



















    ;,
    80
  ]


Read , lines 1340 to 1620
Completed with input: {
   "path": "C:l\DevAnalysisllinternal-open-sourcel\Analyzer\\serverllindex.ts",
  "view_range":[
    1340.
    1620
  ]


Read , lines 1621 to 1920
Completed with input: {
  "path": "C:\\DevAnalysisllinternal-open-sourcellAnalyzerllserverllindex.ts",
  "view_range":[
    1621.
    1920
  ]


I discovered companion *_skipped.log' artifacts alongside the scans in 'scans/DevCode/' (forexample,'DIxuI_impact_skipped.log' shows rules excluding 'src/vite-env.d.ts','public/','.npmrc', 'package-lock.json', etc. from 'C:\DevCode\DIxuI'). Next, I'll inspect the rest of'DIxuI_impact_skipped.log','server/techstack.ts', and the /api/scan/generate','/api/vfs/*',and ‘/api/slicer/*' handlers in 'server/index.ts'.

Read , lines 91 to 260
Completed with input: {
"path": "C:\\DevAnalysis\linternal-open-sourcel\Analyzer\\scans\\DevCode\\DIxUI_impact_skipped.log",
  "view_range":[
    91.
    260
  ]


Read , lines 1 to 180
Completed with input: {
  "path": "C:l\DevAnalysisllinternal-open-sourcel\Analyzer\\serverlltechstack.ts",
  "view_range":[
    ;,
    180
  ]


Read , lines 1921 to 2220
Completed with input: {
  "path": "C:\\DevAnalysisllinternal-open-sourcel\Analyzer\lserverllindex.ts",
  "view_range":[
    1921,
    2220
  ]
}

Read , lines 2221 to 2520
Completed with input: {
  "path": "C:l\DevAnalysisllinternal-open-sourcel\Analyzer\\server\lindex.ts",
  "view_range":[
    2221,
    2520
  ]


Read , lines 2750 to 3050
Completed with input: {
   "path": "C:\\DevAnalysisl\internal-open-sourcellAnalyzer\lserver\lindex.ts",
  "view_range":[
    2750,
    3050
  ]


Read , lines 3200 to 3600
Completed with input: {
  "path": "C:\\DevAnalysisllinternal-open-sourcel\Analyzerllserverllindex.ts",
  "view_range":[
    3200,
    3600
  ]


Read , lines 1350 to 1620
Completed with input: {
"path": "C:l\DevAnalysisl\internal-open-sourcel\Analyzer\lserver\lplatform.ts"
  "view_range":[
    1350.
1620
  ]


Read , lines 350 to 560
Completed with input: {
  "path": "C:\\DevAnalysisl\internal-open-sourcellAnalyzer\\srclltypesllindex.ts",
  "view_range":[
    350,
    560
  ]


I've reviewed 'techstack.ts', 'DIxuI_impact_skipped.log', 'TreeView.tsx', and the scan/VFsroutes. Next, I'll check the '/api/slicer/*' endpoints at the bottom of 'server/index.ts' andsymbol ID formatting in 'tsNodeAdapter.ts' before synthesizing both prompt documents.

Read , lines 4000 to 4450
Completed with input: {
  "path": "C:\\DevAnalysisllinternal-open-sourcellAnalyzerllserverllindex.ts",
  "view_range":[
    4000.
    4450
  ]


Read , lines 1 to 180
Completed with input: {
"path": "C:\\DevAnalysis\linternal-open-sourcel\AnalyzerllserverllslicerlladapterslltsNodeAdapter.ts",
  "view_range":[

    180
  ]


Read , lines 1 to 100
Completed with input: {
  "path": "C:l\DevAnalysisllinternal-open-sourcel\Analyzerl\run-tests.mjs",
  "view_range":[
    ;,
100
  ]


Read , lines 1 to 100
Completed with input: {
  "path": "C:l\DevAnalysisllinternal-open-sourcel\Analyzer\\package.json",
  "view_range":[
    ;,
    100
  ]


Read
Completed with input: {
  "path": "C:\\DevAnalysis\\internal-open-sourcel\Analyzer\le2e"


Ran terminal command: Test-Path 'C:\prompts'; Test-Path 'C:\DevAnalysis\internal-open-source\Analyzer\prompts'; Test-Path 'c:\Users\jrz31o8\oneDrive - Trustage\Markdowns\prompts'

Read , lines 241 to 500
Completed with input: {
"path": "C:\\DevAnalysis\linternal-open-sourcel\AnalyzerllserverllslicerllcorrelatorllcrossProjectCorrelator.ts",
  "view_range":[
    241,
    500
  ]
}

Read , lines 501 to 760
Completed with input: {
"path": "C:\\DevAnalysis\linternal-open-sourcel\AnalyzerllserverllslicerllcorrelatorllcrossProjectCorrelator.ts",
  "view_range":[
    501,
    760
  ]


I have completed the codebase analysis across the AsT Validation DAG, Context Token Slicer,Cross-Project Correlator, Scan Exclusion Pipeline, and vFs Sandbox Build/Live Pipeline. Next,I'll create the 'prompts/' directory and export both detailed implementation prompts to

Ran terminal command: New-Item -ItemType Directory -Force -Path 'C:\DevAnalysis\internal-open-source\Analyzer\prompts' I Out-Null; Test-Path 'C:\DevAnalysislinternal-open-source\Analyzer\prompts'

Create

Create

Ran terminal command: git --no-pager status --short 'C:\DevAnalysislinternal-open-source\Analyzer\prompts'

Added 2 artifacts or references
Completed with input: {
  "items":[
    {
"isArtifact": true
      "label": "compilability-token-slicer.md",
      "type": "file",
"uri": "file:///C:/DevAnalysis/internal-open-source/Analyzer/prompts/compilability-token-slicer.md"slicer.md"
    },
    {
      "isArtifact": true,
"label": "trace-build-failure-original-root-cause-exclusions.md"
"type": "file"
"uri": "file:///C:/DevAnalysis/internal-open-source/Analyzer/prompts/trace-build-failure-original-root-cause-exclusions.md"

  ]


82o I have analyzed the codebase and exported the two implementation prompts to:

1. 'compilability-token-slicer.md'
2. 'trace-build-failure-original-root-cause-exclusions.md'

---

### Summary of Key Codebase Findings Captured in Each Prompt

#### 1. Compilability Token slicer Selection & Stitched API Contracts ('compilability-token-slicer.md')
- **Quick-Launch Selection Handoff**: Clicking 'dag-open-slicer-btn' in'AstValidationDagPipeline' currently only toggles ‘isContextslicerModalopen' in'useAppstore.tsx' without passing 'selectedFileIds','pinnedFileIds', or'autoSelectedDependencyIds'.
- **'Clear Orange Flags (Keep Checked)' Preservation**: In 'ScanTable', 'clearDependencyFlags(false)' empties ‘autoSelectedDependencyIds' while keeping all fileschecked in ‘selectedFileIds' and retaining 'astValidationResult.autoSelectedFileIds' - theprompt specifies recovering both seed and DAG-dependency provenance across both states.
- **Intra-Project Alias Resolution**: Aligns ‘cleanAndValidateAstSelection' in 'verifier.ts'with 'tsconfig.json' 'baseUrl'/'paths' and ‘src/'-rooted module resolution (matching'tsNodeAdapter.ts') so service/API-client modules (e.g., ‘api/InsuranceAppService') are includedin DAG-selected dependencies.
- **Automatic Seed Checking & Stitched Contract Determination**: Pre-checks UsG-IR symbolsbelonging to the checked table + DAG dependency files in 'ContextTokenslicerModal' and'CrossstackContractCanvas', extends '/api/slicer/correlate' in 'index.ts' to support sibling'.xml' scans in 'scans/' alongside '_map.md' bundles in 'markdowns/', auto-correlates unmatchedconsumer facade/HTTp calls via 'correlateCrossProjectworkspace', and automatically executesslice planning so 'stitchedContracts' render immediately.

#### 2. Post-Scan Trace Build Issues Root-Cause DAG ('trace-build-failure-original-root-cause-exclusions.md')


build against the original codebase （'ProjectPath'） to isolate regressions where the originalbuilds cleanly and the sandbox fails.
- Classifies both **exclusion root causes** ('EXCLUDED_FILE_RULE' like 'vite-env.d.ts' /'.npmrc'/‘package-lock.json',‘EXCLUDED_FOLDER_RULE' like ‘public/'/‘generated/', 'EXCLUDED_EXTENSION_OR_BINARY' like statically imported ‘.svg' /‘.woff2' fonts, 'EXCLUDED_SIZE_LIMIT') and **non-exclusion root causes** ('UNCHECKED_IN_SCAN_TABLE', 'OUTSIDE_SCAN_ROOT_MONOREPO',‘SANDBOX_CONFIG_PATCH_REGRESSION＇ frOm'executeScanToLivePipeline',‘DEPENDENCY_LOCKFILE_OR_REGISTRY_DRIFT',‘GIT_WORKING_TREE_DRIFT',and 'PRE_EXISTING_SOURCE_ERROR'), with 1-click remediation and build re-verification integratedinto 'TreeView.tsx',AstValidationDagPipeline.tsx','MicroDagPipeline.tsx', and'DualConsole.tsx'.
```
<!-- CODESCAN_FILE_END -->

---

### 3. 'prompts/copilot sandbox dixui insuranceapp trace and compilable api contracts/promptsfor exceptions root cause and buildability api contracts.md'

<!-- CODESCAN_FILE_START path="prompts/copilot sandbox dixui insuranceapp trace and compilableapi contracts/prompts for exceptions root cause and buildability api contracts.md" type=".md" size="768" lines="6" chars="768" startLine="847" endLine="856" -->