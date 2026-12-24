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

1. Update ‘cleanAndValidateAstSelection' and ‘verifyCompilationIntegrity' in'server/verifier.ts' so module resolution supports:
- Relative specifiers ('./*','../*'), including TypeScript EsM '.js'/'.jsx'/'.mjs'/'.cjs' to'.ts'/'.tsx'/'.d.ts' remapping.
- Project-scoped 'tsconfig.json' / 'tsconfig.*.json''compileroptions.baseurl' and'compileroptions.paths' wildcard rules (matching the containing file's project root, strippingJSON comments safely).
- Same-project 'src/'-rooted non-relative specifiers (e.g., 'api/InsuranceAppService' ->'<project>/src/api/InsuranceAppService.ts') when the specifier does not match an external'node_modules' package in ‘package.json'‘dependencies' /‘devDependencies' /‘peerDependencies'and resolves to an existing file in 'allFiles'.
2. Ensure any resolved intra-project module (including API facade/service files, hooks,contexts, and DTo types) is added to 'autoSelectedFiles' ('autoSelectedFileIds') and traversedtransitively when 'autoSelectNecessary' is enabled.

---

### Phase 2: Store Launch Context & Selection Provenance ('src/types/index.ts' &'src/store/useAppstore.tsx')

1. Add a typed 'slicerSelectionlaunchContext' interface in 'src/types/index.ts':
      ts
   export interface slicerSelectionLaunchContext {
     launchId: number;
     source: 'dag_quick_launch' | 'table_selection' | 'menu' 」 'tour';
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
2. In 'src/store/useAppstore.tsx':
- Add ‘slicerLaunchContext: SlicerSelectionLaunchContext | null' to ‘AppState' (default'null') and expose 'openContextslicerwithSelection(options?: { source?: SlicerSelectionLaunchContext['source'J; autoDetermineContracts?: boolean; scopeFilesToSelection?: boolean })' plus ‘clearslicerLaunchContext()'.
   - Build 'openContextslicerwithSelection' from current store state:
- 'checkedIds': 'store.selectedFileIds' (if non-empty and '< store.files.length', or if'store.autoSelectedDependencyIds.size > o' or 'store.astValidationResult !== null' or'store.pinnedFileIds.size > o').'store.autoSelectedDependencyIds.size > o' or 'store.astValidationResult !== null' or'store.pinnedFileIds.size > o').
       Recover ‘autoDepIds':
- Primary: 'Array.from(store.autoSelectedDependencyIds).filter(id => store.selectedFileIds.has(id))'.
- Fallback when **Clear Orange Flags (Keep Checked)** was clicked('autoSelectedDependencyIds.size === o' while'astValidationResult?.autoSelectedFileIds?.length'):'store.astValidationResult.autoSelectedFileIds.filter(id => store.selectedFileIds.has(id))'.
     - Recover 'explicitSeedIds':
- Checked file IDs not in 'autoDepIds' (if empty because all checked files were flagged,fall back to ‘'store.pinnedFileIds' intersected with 'checkedIds', or'astValidationResult?.originalFileIds' intersected with ‘checkedIds', or ‘checkedIds').
- Normalize file paths via ‘cleanPath' / ‘normalizePath'('f.fullName ll f.name') so symbolmatching works seamlessly across prefixed scan paths like 'DevCode/DIxuI/src/index.tsx' and'src/index.tsx'.
- Open the modal ('isContextslicerModalopen: true') with ‘slicerLaunchContext' populatedand 'autoDetermineContracts: true'.
3. Update:
- 'src/components/AstValidationDagPipeline.tsx': Change '[data-testid="dag-open-slicer-btn"j''onclick' to call 'store.openContextslicerwithSelection({ source: 'dag_quick_launch', autoDetermineContracts: true )'. Update button tooltip/badge when 'store.selectedFileIds.size >
- 'src/App.tsx' (Quality / Tools menu -> 'Context Token slicer'): when'store.selectedFileIds.size > 0 && store.selectedFileIds.size < store.files.length' (or'store.autoSelectedDependencyIds.size > o'), invoke 'store.openContextslicerwithSelection({source: 'menu', autoDetermineContracts: true )' so table/DAG selections are respected from anyentry point.

---

### Phase 3: Pre-Check Selected Dependencies & Determine Stitched API Contracts('server/index.ts','src/utils/engine.ts',‘src/components/ContextTokenslicerModal.tsx','src/components/slicer/CrossStackContractCanvas.tsx')

1. **support Sibling '.xml' Scans in Cross-Project Auto-Correlation ('server/index.ts' &'src/utils/engine.ts')**:
- Extend 'PosT /api/slicer/correlate' in 'server/index.ts' to accept 'targetScanPaths?:string[j'(or ‘.xml' paths inside 'targetMarkdownPaths') in addition to '.md'/_map.md' bundles:
- Safely resolve .xml' paths within ‘ctx.scansDir'('iswithinDir(resolved, ctx.scansDir)'), parse '<File Name="..." FullName="...">' entries (skipping binary/font/imageextensions just like markdown unpacking), tag 'sourceProject' with the inferred project name,and merge with 'primaryFiles' before calling 'indexWorkspaceForslicer(mergedFiles, options)'.ctx.scansDir)'), parse '<File Name="..." FullName="...">' entries (skipping binary/font/imageextensions just like markdown unpacking), tag 'sourceProject' with the inferred project name,and merge with 'primaryFiles' before calling 'indexworkspaceForslicer(mergedFiles, options)'.
- In 'ContextTokenslicerModal.tsx', include sibling '.xml' scans from 'store.availableScans'(excluding the currently loaded primary scan) alongside ‘store.availableMarkdowns' in'correlatableTargets' so backend repos scanned as XML (e.g..'scans/DevCode/InsuranceApp_impact.xml') or exported as Markdown('markdowns/DevCode/InsuranceApp_impact_map.md') are both available for correlation.

2. **Map Checked Files & DAG Selected Dependencies to 'selectedSeedIds' ('src/components/ContextTokenslicerModal.tsx')**:
- Add a path-matching helper that matches a 'slicerSymbolNode''s normalized 'filePath'against 'slicerLaunchContext.checkedNormalizedPaths' (handling exact normalized match as well asstripped container prefix match such as 'DevCode/DIxuI/src/index.tsx' <-> 'DIxUI/src/index.tsx'<-> 'src/index.tsx', while never cross-matching files from a correlated target producer project).
- Add an input-scope toggle pill in 'ContextTokenslicerModal' when 'slicerLaunchContext' haschecked files:
- **Seed from Checked + DAG Deps ('N' files)** (default: indexes visible workspace + correlated producer targets so cross-layer routes/contracts resolve, and checks all sliceablesymbols in the 'N' checked/dependency files).
- **strict Checked Files Only ('N' files)** (restricts 'primaryInputFiles' strictly to the'N' checked + DAG-selected files).
      - **Full Workspace ('M' files)**.
- when 'handleIndexWorkspace' (or auto-correlation) completes and an active'slicerLaunchContext' is present:
- Identify all visible symbols ('visibleSyms') residing in 'checkedNormalizedPaths' (covering **both** user-checked seed files and DAG 'autoDependencyNormalizedPaths').
- Select/check those symbol IDs into 'selectedSeedIds' (prioritizing non-pure-type runtime/callable/component/entrypoint/hook/api_client/route_handler symbols, plus exportedinterfaces/types in selected dependency files when no runtime symbols exist in a file).
- Maintain two lookup sets ('tableSeedSymbolIdSet' and ‘dagAutoDepSymbolIdSet') passed into'CrossStackContractCanvas'.

3. **Automatic Stitched API Contract Determination**:
     when ‘slicerLaunchContext?.autoDetermineContracts' is 'true':
1. **step A - Index Primary Files & Check Dependency Seeds**: Run 'indexSlicerWorkspaceApi'and pre-check 'selectedSeedIds' from the table + DAG dependencies.
     2. **step B - Auto-Discover & Correlate Missing Producer Contracts (Cross-Project)**:
- Inspect whether the checked seed/dependency files contain outbound HTTP/ws consumer calls or service-facade calls (e.g., **Service.*', '*Apiclient.*', 'fetch', 'axios', 'REACT_APP_*_API_*','VITE_*_API_*') that lack a matched ‘producerSymbolId' in the single-project index.
- If unmatched consumer calls exist (or 'stitchedContracts' would be empty for a frontend-only scan) and ‘correlatableTargets' contains candidate sibling projects:
            Rank 'correlatableTargets' deterministically using:
1. Same parent folder in 'scans/<Folder>/' or ‘markdowns/<Folder>/' (e.g., 'DevCode/DIxUI_impact.xml' ->‘DevCode/InsuranceApp_impact_map.md' or'DevCode/InsuranceApp_impact.xml'), preferring '_map.md' first, then '.md', then '.xml'.
2. Identifier token overlap with consumer facade service names / env keys (e.g..'InsuranceAppService' -> ‘InsuranceApp').
- Automatically invoke 'correlateslicerProjectsApi' against the top matching sibling target(s) (with cancellation protection via 'indexReqSeqRef'), merge the index, and re-apply'selectedSeedIds' from the checked table + DAG dependency files.target(s) (with cancellation protection via 'indexReqSeqRef'), merge the index, and re-apply'selectedSeedIds' from the checked table + DAG dependency files.
     3. **step C - Auto-Execute slicer Plan & Compile Gate to Populate Stitched Contracts**:
- Immediately invoke ‘handleRunslicer(mode, resolvedSeedIds)' (with'stitchCrossLayerContracts: true') so 'result.plan.stitchedContracts', 'stitchedContractFlows','result.backendPathways','CrossStackContractCanvas' active Bézier splines, and compileverification badges are computed and displayed automatically upon modal open.
4. Update 'notice' banner with a clear summary: e.g., *"Checked K symbol(s) across 77 Table+ AsT DAG selected files (1 seed + 76 auto-deps) and determined M stitched API contract(s)."*
- Also support programmatic command dispatch via 'analyzer:slicer-command' ('action: 'apply-dag-selection'') for Guided Tours and E2E tests.

4. **visual Provenance & Filtering in ‘src/components/slicer/CrossStackContractCanvas.tsx'**:
- Accept optional 'tableSeedSymbolIds?: Set<string>' and 'dagAutoDepSymbolIds?: Set<string>'props.
     Render compact provenance pills on file group headers and symbol rows in the Left Pane:
- Cyan pill 'Seed' for explicit user-checked/pinned files.
- Orange pill 'DAG Dep' (matching ScanTable's orange auto-dependency visual language) forAsT DAG auto-selected dependency files.
- Extend the Left-Pane filter bar ('All I Mapped  Unmapped') with a 'DAG Checked (count)'filter chip (or toggle) so users can focus exclusively on the checked table + DAG dependencysymbols and their stitched contracts on the Right Pane.
- Auto-expand right-pane contract groups that are actively linked ('isActive') to the checkedDAG symbols so stitched contracts and their 'BackendPathway' hops ('Route -> Middleware ->Controller -> Orchestrator -> Repository') are immediately visible.

---

### Phase 4: Respect Presentation Mode, Tour Manifest & Verification

1. **Presentation / Low-Flicker Mode**:
- Honor ‘store.presentationMode' ('lowFlicker') on any new loading indicators, badges, andtransitions (avoid layout jumps or continuous pulse animations when 'presentationMode' isactive).
2. **Tour / Test Instrumentation**:
- Preserve existing 'data-testid' attributes ('dag-open-slicer-btn', 'context-token-slicer-modal','slicer-correlation-bar','slicer-run-btn', etc.) and add deterministic 'data-testid'hooks for new controls (e.g., 'slicer-dag-selection-banner','slicer-scope-toggle', 'slicer-
- Run 'npm run tour:ast-sync' if new interactive controls require 'data-tour-id' manifestsynchronization.
3. **Automated Tests & Build Verification**:
- Add focused regression tests in 'run-tests.mjs' (and/or 'e2e/copilot-workflows.spec.ts')covering:
1.‘cleanAndValidateAstSelection' resolving ‘tsconfig.json'‘baseUrl'/'paths' and ‘src/'-rooted imports (e.g.,‘api/InsuranceAppService') into 'autoSelectedFileIds'.
2. Building 'slicerSelectionLaunchContext' both **before** and **after**'clearDependencyFlags(false)' (**clear Orange Flags (Keep Checked)**), proving all 77 checkedfiles and DAG dependency provenance are preserved.
3. Mapping checked file paths (including container-prefixed scan paths like'DevCode/DIxuI/src/...') to 'selectedSeedIds' without false-positive matches in correlatedtarget projects.
4. End-to-end stitched contract determination ('DIxuI' consumer service calls auto-correlated with sibling 'InsuranceApp' routes/openAPI specs -> non-empty'result.plan.stitchedContracts').
     Run 'npm test' and 'npm run build' ('tsc && vite build') and verify 'o' errors.

```
<!-- CODESCAN_FILE_END -->



### 2. 'prompts/copilot sandbox dixui insuranceapp trace and compilable api contracts/copilotsandbox dixui insuranceapp trace and compilable api contracts.md'

<!-- CODESCAN_FILE_TART path="prompts/copilot sandbox dixui insuranceapp trace and compilableapi contracts/copilot sandbox dixui insuranceapp trace and compilable api contracts.md"type=".md" size="21656" lines="696" chars="21642" startLine="142" endline="841" -->type=".md" size="21656" lines="696" chars="21642" startLine="142" endline="841" -->
*markdown
I'll start by reading the tagged prompt file and checking the current workspace and recentsession history to see what we are retrying.

Read
Completed with input: {
"path": "c:l\Userslljrz3108\\0neDrive - Trustagel\Markdowns\\Internal open sourcellAnalyzerllprompts for exceptions root cause and buildability api contracts.md"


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
   "path": "c:\\Users\\jrz3108lloneDrive - TruStagel\Markdowns\llInternal open sourcel\Analyzer"


Read
Completed with input: {
  "path": "C:\\DevAnalysis\\internal-open-sourcel\Analyzer\\src"


Read
Completed with input: {
  "path": "C:l\DevAnalysisllinternal-open-sourcel\Analyzer\\server"


Read
Completed with input: {
   "path": "C:\\DevAnalysis\\internal-open-sourcel\Analyzer\\markdowns"


I found the prompt instructions and a matching screenshot ('Screenshot 2026-12-23 103705.png')in the folder. Next, I'll inspect the screenshot and search the codebase for the compilabilitytoken slicer, file table DAG, stitched API contracts, and scan/build verification flows.

Read
Completed with input: {
"path": "c:\\Users\\jrz3108\\0neDrive - TruStagel\Markdownsl\Internal open sourcel\Analyzerl1Screenshot 2026-12-23 103705.png"
}

Search for '(?i)(compilability|token slicer|selected dependencies|stitched)'

Search for ‘(?i)(compilability|slicer|stitched|sandbox|exclusion/verif)'

Read
Completed with input: {
   "path": "C:\\DevAnalysisllinternal-open-sourcel\Analyzer\lworkers"


Read
Completed with input: {
   "path": "C:\\DevAnalysis\\internal-open-sourcel\Analyzer\\markdowns\\DevCode"


I've analyzed the screenshot showing the 4-stage AsT Validation DAG, the purple Token Slicerquick-launch button, the '77 / 436 checked' count, and the 'Auto-Selected Dependency (AsT / Ts /package.json) 76 files' banner. Next, I'll inspect the component, store, slicer, and scan/verifier implementations to trace both workflows in detail.

Read
Completed with input: {
'path": "C:\\DevAnalysis\\internal-open-sourcel\Analyzer\\src\\components"


Read
Completed with input: {
"path": "C:\\DevAnalysis\linternal-open-sourcel\Analyzer\lsrc\l\store"
}

Read
Completed with input: {
   "path": "C:\\DevAnalysis\\internal-open-sourcellAnalyzer\lserverllslicer"


Read
Completed with input: {
   "path": "C:l\DevAnalysisllinternal-open-sourcel\Analyzer\\.gitignore"
}

Read
Completed with input: {
  "path": "c:\llUsers\ljrz3108\l0neDrive - TruStagel\MarkdownsllInternal open source"


Read , lines 1 to 250
Completed with input: {
"path": "C:\\DevAnalysis\linternal-open-sourcel\Analyzerllsrcllcomponentsl\AstValidationDagPipeline.tsx",
  "view_range":[
    ;,
    250
  ]


Read , lines 1 to 250
Completed with input: {
"path": "C:\\DevAnalysisllinternal-open-sourcel\Analyzerllsrcllcomponentsl\MicroDagPipeline.tsx",
  "view_range":[
    ;,

  ]


Read , lines 1 to 250
Completed with input: {
  "path": "C:\\DevAnalysisllinternal-open-sourcellAnalyzerllsrcllstorellscanstore.tsx",
  "view_range":[
    ;,
    250
  ]


Read , lines 1 to 200
Completed with input: {
  "path": "C:\\DevAnalysisl\linternal-open-sourcel\Analyzer\lserverllslicer\\tourBridge.ts",
  "view_range":[
    ;,
    200
  ]


Read
Completed with input: {
   "path": "C:\\DevAnalysis\\internal-open-sourcellAnalyzer\lsrc\\components\\slicer"


Read , lines 251 to 600
Completed with input: {
"path": "C:\\DevAnalysisllinternal-open-sourcelAnalyzerllsrcllcomponents\lAstValidationDagPipeline.tsx",
  "view_range":[
    251,
    600
  ]


Read , lines 1 to 260
Completed with input: {
"path": "C:\\DevAnalysis\linternal-open-sourcel\AnalyzerllsrcllcomponentsllContextTokenslicerModal.tsx",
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


Read , lines 1 to 260
Completed with input: {
  "path": "C:\\DevAnalysisllinternal-open-sourcel\Analyzerllsrc\llstorelluseAppstore.tsx",
  "view_range":[
    ;,
    260
  ]


Read , lines 1 to 200
Completed with input:
  "path": "C:\\DevAnalysis\\internal-open-sourcellAnalyzer\lsrcllcomponentsllScanTable.tsx",
  "view_range":[
    ;,
    200
  ]


I've traced how ‘AstValidationDagPipeline' launches 'ContextTokenslicerModal' ('dag-open-slicer-btn' currently only toggles ‘isContextslicerModalopen' without passing ‘selectedFileIds' or'autoSelectedDependencyIds'). Next, I'll read the remainder of 'ContextTokenslicerModal.tsx','CrossstackContractCanvas.tsx','CopilotstudioDrawer.tsx', and 'server/slicer/orchestrator.ts'to see how seeds and stitched API contracts are resolved.

Read , lines 521 to 820
Completed with input: {
"path": "C:\\DevAnalysis\linternal-open-sourcel\AnalyzerllsrcllcomponentsllContextTokenslicerModal.tsx",
  "view_range":[
    521,
    820
  ]


Read , 1ines 821 to 1150
Completed with input: {
"path": "C:\\DevAnalysis\linternal-open-sourcelAnalyzerllsrcllcomponentsllContextTokenslicerModal.tsx",
  "view_range":[
    821,
    1150
  ]


Read , lines 1 to 160
Completed with input: {
"path": "C:\\DevAnalysisl\internal-open-sourcel\Analyzer\lsrc\\featuresllcopilot-guidellCopilotStudioDrawer.tsx",
  "view_range":[
    ;,
    160
  ]


Read , lines 1 to 260
Completed with input: {
  "path": "C:\\DevAnalysisllinternal-open-sourcel\Analyzer\lserverllslicer\lorchestrator.ts",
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
}

Read , lines 1151 to 1650
Completed with input: {
"path": "C:\\DevAnalysis\linternal-open-sourcel\AnalyzerllsrcllcomponentsllContextTokenslicerModal.tsx",
  "view_range":[
    1151.
    1650
  ]


Read , lines 1 to 260
Completed with input: {
"path": "C:\\DevAnalysisllinternal-open-sourcelAnalyzerllsrcllcomponentsllslicerliCrossstackContractCanvas.tsx",
  "view_range":[
    ;,
    260
  ]


Read , lines 1 to 240
Completed with input: {
  "path": "C:l\DevAnalysisllinternal-open-sourcel\Analyzer\\server\\slicer\\pathwayResolver.ts",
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
  "path": "C:\\DevAnalysisl\internal-open-sourcellAnalyzer\\srcl\componentsllScanTable.tsx",
  "view_range":[
500,
    660



I've examined 'ContextTokenslicerModal.tsx', 'CrossStackContractCanvas.tsx', 'pathwayResolver.ts', and 'crossProjectCorrelator.ts'. Next, I'll inspect how 'ScanTable','ScansAndFilterSidebar', and 'useAppStore' manage AsT-selected dependencies, and then examinethe scan exclusion, sandbox build, and compilation verification pipeline ('verifier.ts','utils.ts','db.ts','pipelineEngine.ts').

Read , lines 661 to 860
Completed with input: {
  "path": "C:\\DevAnalysisl\internal-open-sourcel\Analyzer\lsrc\lcomponents\\ScanTable.tsx",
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



Read , lines 1 to 260
Completed with input: {
  "path": "C:\\DevAnalysisllinternal-open-sourcellAnalyzerllserver\lverifier.ts",
  "view_range":[
    ;,
    260
  ]


Read , lines 1 to 260
Completed with input: {
  "path": "C:\\DevAnalysisl\linternal-open-sourcel\Analyzer\lsrcllutils\\pipelineEngine.ts",
  "view_range":[
    ;,
    260

}

Read , lines 861 to 980
Completed with input: {
  "path": "C:\\DevAnalysis\\internal-open-sourcellAnalyzer\lsrcllcomponentsllScanTable.tsx",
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
  "path": "C:\\DevAnalysisllinternal-open-sourcellAnalyzerllserverllutils.ts",
  "view_range":[
    ;,
    260
  ]


Read , lines 1 to 220
Completed with input: {
  "path": "C:\\DevAnalysisllinternal-open-sourcel\Analyzer\lserverlldb.ts",
  "view_range":[
    ;,
    220
  ]
}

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
   "path": "C:\\DevAnalysisl\internal-open-sourcel\Analyzer\lsrcllutilsllpipelineEngine.ts",
  "view_range":[
    521,
    700
  ]
}

Read , lines 261 to 600
Completed with input: {
  "path": "C:l\DevAnalysisllinternal-open-sourcel\Analyzer\\server\lutils.ts",
"view_range":[
261,
    600



Read , lines 651 to 1000
Completed with input: {
   "path": "C:l\DevAnalysisllinternal-open-sourcel\Analyzer\\server\lverifier.ts",
  "view_range":[
    651.
    1000
  ]


Read , lines 1 to 260
Completed with input: {
  "path": "C:l\DevAnalysisllinternal-open-sourcel\Analyzer\lserver\llindex.ts",
  "view_range":[
    ;,
    260
  ]


Search for ‘AstValidationDagPipelineIMicroDagPipeline

Read , lines 200 to 450
Completed with input: {
  "path": "C:\\DevAnalysisl\internal-open-sourcellAnalyzer\\srcllcomponents\llTreeView.tsx",
  "view_range":[
    200,
    450
  ]
}

Read , lines 601 to 960
Completed with input: {
  "path": "C:l\DevAnalysisllinternal-open-sourcel\Analyzer\\serverllutils.ts",
  "view_range":[
    601,
960
  ]


Read , lines 550 to 920
Completed with input: {
  "path": "C:\\DevAnalysisllinternal-open-sourcellAnalyzer\lserver\lindex.ts",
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
  "path": "C:\\DevAnalysisl\internal-open-sourcel\Analyzer\lscans"


I've traced ‘CopilotstudioDrawer'('analyzer:slicer-command'),‘iterateScan'/'buildScanRootHeader'(which embeds ‘ProjectPath',‘RepoRoot',and ‘GitDir' in '<Root>'), and'cleanAndValidateAstSelection'. Next, I'll check 'TreeView.tsx', the route handlers in'server/index.ts', 'slotProcessManager' in 'server/utils.ts', and 'scans/DevCode' to completethe architectural picture.

Read , lines 550 to 760
Completed with input: {
  "path": "C:l\DevAnalysisllinternal-open-sourcel\Analyzer\\src\\components\lTreeView.tsx",
  "view_range":[
    550,
    760
  ]


Search for ^'(GETIPOSTIDELETE|PUT) /api/

Read , lines 961 to 1320
Completed with input: {
  "path": "C:\\DevAnalysisllinternal-open-sourcellAnalyzerllserverllutils.ts",
  "view_range":[
    961,
    1320
  ]
}

Read
Completed with input: {
   "path": "C:\\DevAnalysis\linternal-open-sourcel\Analyzer\\scans\\DevCode"


Search for 'parseScanXmljProjectPathlprojectPath|ensureFilteredEntrypointShims|runLoopbac...'

Read , lines 1 to 90
Completed with input: {
"path": "C:\\DevAnalysis\linternal-open-sourcel\Analyzerllscansl\DevCodel\DIxUI_impact_skipped.log",
  "view_range":[

    90



Read , lines 1 to 25
Completed with input: {
   "path": "C:\\DevAnalysis\\internal-open-sourcel\Analyzer\lscans\\DevCodel\DIxUI_impact.xml",
  "view_range":[
    ;,
    25
  ]
}

Read , lines 1 to 80
Completed with input: {
"path": "C:\\DevAnalysis\linternal-open-source\\Analyzer\\markdowns\\DevCode\\DIxUI_impact_map.md",
  "view_range":[
    ;,
    80
  ]
}

Read , lines 1340 to 1620
Completed with input: {
  "path": "C:\\DevAnalysisllinternal-open-sourcellAnalyzerllserverllindex.ts",
  "view_range":[
    1340.
    1620
  ]


Read , lines 1621 to 1920
Completed with input: {
  "path": "C:\\DevAnalysisllinternal-open-sourcellAnalyzerllserverllindex.ts",
  "view_range":[
    1621,
    1920
  ]


I discovered companion *_skipped.log' artifacts alongside the scans in 'scans/DevCode/' (forexample,'DIxuI_impact_skipped.log' shows rules excluding 'src/vite-env.d.ts','public/','.npmrc', 'package-lock.json', etc. from 'C:\DevCode\DIxuI'). Next, I'll inspect the rest of'DIxuI_impact_skipped.log','server/techstack.ts', and the /api/scan/generate','/api/vfs/*',and ‘/api/slicer/*' handlers in 'server/index.ts'.

Read , lines 91 to 260
Completed with input: {
"path": "C:\\DevAnalysisllinternal-open-sourcel\Analyzer\\scans\\DevCode\\DIxUI_impact_skipped.log",
  "view_range":[
    91.
    260
  ]


Read , lines 1 to 180
Completed with input: {
  "path": "C:\\DevAnalysisllinternal-open-sourcel\Analyzerllserverlltechstack.ts",
  "view_range":[
    ;,
    180
  ]
}

Read , lines 1921 to 2220
Completed with input: {
  "path": "C:\\DevAnalysisllinternal-open-sourcellAnalyzer\lserver\lindex.ts",
  "view_range":[
    1921,
    2220
  ]


Read , lines 2221 to 2520
Completed with input: {
  "path": "C:l\DevAnalysisllinternal-open-sourcel\Analyzer\\serverllindex.ts",
  "view_range":[
    2221,
    2520
  ]
}

Read , lines 2750 to 3050
Completed with input: {
  "path": "C:\\DevAnalysisllinternal-open-sourcellAnalyzer\lserver\lindex.ts",
  "view_range":[
    2750,
    3050
  ]


Read , lines 3200 to 3600
Completed with input: {
"path": "C:\\DevAnalysis\\internal-open-sourcel\Analyzer\lserverllindex.ts"
  "view_range":[
    3200,
    3600
  ]


Read , lines 1350 to 1620
Completed with input: {
  "path": "C:\\DevAnalysisllinternal-open-sourcellAnalyzerllserverllplatform.ts",
"view_range":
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
    4000,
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
  "path": "C:\\DevAnalysisllinternal-open-sourcellAnalyzer\\run-tests.mjs",
  "view_range":[
    ;,
    100
  ]


Read , lines 1 to 100
Completed with input: {
  "path": "C:\\DevAnalysisllinternal-open-sourcellAnalyzerllpackage.json",
  "view_range":[
    ;,
    100
  ]


Read
Completed with input: {
  "path": "C:\\DevAnalysis\\internal-open-sourcel\Analyzer\\e2e"


Ran terminal command: Test-Path 'C:\prompts'; Test-Path 'C:\DevAnalysis\internal-open-source\Analyzer\prompts'; Test-Path 'c:\Users\jrz31o8\oneDrive - Trustage\Markdowns\prompts'

Read , lines 241 to 500
Completed with input: {
"path": "C:\\DevAnalysis\linternal-open-sourcel\AnalyzerllserverllslicerllcorrelatorllcrossProjectCorrelator.ts",
  "view_range":[
    241,
    500
  ]


Read , lines 501 to 760
Completed with input: {
"path": "C:\\DevAnalysisllinternal-open-sourcel\AnalyzerllserverllslicerllcorrelatorllcrossProjectCorrelator.ts",
  "view_range":[
    501,
    760
  ]


I have completed the codebase analysis across the AsT Validation DAG, Context Token Slicer,Cross-Project Correlator, Scan Exclusion Pipeline, and vFs Sandbox Build/Live Pipeline. Next,I'll create the 'prompts/' directory and export both detailed implementation prompts to'/prompts/compilability-token-slicer.md' and ‘/prompts/trace-build-failure-original-root-cause-exclusions.md'.

Ran terminal command: New-Item -ItemType Directory -Force -Path 'C:\DevAnalysis\internal-open-source\Analyzer\prompts' I Out-Null; Test-Path 'C:\DevAnalysislinternal-open-source\Analyzer\prompts'

Create

Create

Ran terminal command: git --no-pager status --short 'C:\DevAnalysislinternal-open-source\Analyzer\prompts'

8o2 Added 2 artifacts or references
Completed with input: {
  "items":[
    {
      "isArtifact": true,
      "label": "compilability-token-slicer.md",
      "type": "file",
"uri": "file:///C:/DevAnalysis/internal-open-source/Analyzer/prompts/compilability-token-slicer.md"

    {
      "isArtifact": true,
      "label": "trace-build-failure-original-root-cause-exclusions.md",
"type": "file"
"uri": "file:///C:/DevAnalysis/internal-open-source/Analyzer/prompts/trace-build-failure-original-root-cause-exclusions.md"




82o I have analyzed the codebase and exported the two implementation prompts to:

1. 'compilability-token-slicer.md'
2. 'trace-build-failure-original-root-cause-exclusions.md'

---

### Summary of Key Codebase Findings Captured in Each Prompt

#### 1. Compilability Token slicer Selection & Stitched API Contracts ('compilability-token-slicer.md')
- **Quick-Launch Selection Handoff**: Clicking 'dag-open-slicer-btn' in'AstValidationDagPipeline' currently only toggles ‘isContextslicerModalopen' in'useAppstore.tsx' without passing 'selectedFileIds','pinnedFileIds', or'autoSelectedDependencyIds'.
- **'Clear Orange Flags (Keep Checked)' Preservation**: In 'ScanTable', 'clearDependencyFlags(false)' empties ‘autoSelectedDependencyIds' while keeping all fileschecked in ‘selectedFileIds' and retaining 'astValidationResult.autoSelectedFileIds' - theprompt specifies recovering both seed and DAG-dependency provenance across both states.
- **Intra-Project Alias Resolution**: Aligns 'cleanAndValidateAstSelection' in 'verifier.ts'with 'tsconfig.json' 'baseUrl'/'paths' and 'src/'-rooted module resolution (matching'tsNodeAdapter.ts') so service/API-client modules (e.g., ‘api/InsuranceAppService') are includedin DAG-selected dependencies.
- **Automatic Seed Checking & Stitched Contract Determination**: Pre-checks UsG-IR symbolsbelonging to the checked table + DAG dependency files in 'ContextTokenslicerModal' and'CrossstackContractCanvas', extends '/api/slicer/correlate' in 'index.ts' to support sibling'.xml' scans in ‘scans/' alongside '_map.md' bundles in ‘markdowns/', auto-correlates unmatchedconsumer facade/HTT calls via ‘correlateCrossProjectWorkspace', and automatically executesslice planning so 'stitchedContracts' render immediately.

#### 2. Post-Scan Trace Build Issues Root-Cause DAG ('trace-build-failure-original-root-cause-exclusions.md')
- **Provenance & Skip-Log Correlation**: Leverages '<Root ProjectPath RepoRoot Branch Commit>'written by 'utils.ts', companion '*_skipped.log' files (such as 'DIxuI_impact_skipped.log'),'createExclusionChecker', and 'TECH_STACK_PROFILES' in 'techStack.ts'.written by 'utils.ts', companion '*_skipped.log' files (such as 'DIxuI_impact_skipped.log'),'createExclusionChecker', and 'TECH_STACK_PROFILES' in 'techStack.ts'.
- **6-Stage Observable Root-Cause DAG ('Origin' → 'Sandbox' → ‘Baseline' → ‘Diff' → 'RootCause' → ‘Fix')**:
- Reproduces the build failure in '.vfs_sandbox/' and runs a strictly non-destructive baselinebuild against the original codebase ('ProjectPath') to isolate regressions where the originalbuilds cleanly and the sandbox fails.
- Classifies both **exclusion root causes** ('EXCLUDED_FILE_RULE' like 'vite-env.d.ts' /'.npmrc'/‘package-lock.json',‘EXCLUDED_FOLDER_RULE'like ‘public/' /‘generated/' 'EXCLUDED_EXTENSION_OR_BINARY' like statically imported ‘.svg' /'.woff2' fonts, 'EXCLUDED_SIZE_LIMIT') and **non-exclusion root causes** ('UNCHECKED_IN_SCAN_TABLE', 'OUTSIDE_SCAN_ROOT_MONOREPO',‘SANDBOX_CONFIG_PATCH_REGRESSION＇ frOm'executeScanToLivePipeline',‘DEPENDENCY_LOCKFILE_OR_REGISTRY_DRIFT',‘GIT_WORKING_TREE_DRIFT',and 'PRE_EXISTING_SOURCE_ERROR'), with 1-click remediation and build re-verification integratedinto 'TreeView.tsx',AstValidationDagPipeline.tsx','MicroDagPipeline.tsx', and'DualConsole.tsx'.
```
<!-- CODESCAN_FILE_END -->



### 3. 'prompts/copilot sandbox dixui insuranceapp trace and compilable api contracts/promptsfor exceptions root cause and buildability api contracts.md'

<!-- CODESCAN_FILE_START path="prompts/copilot sandbox dixui insuranceapp trace and compilableapi contracts/prompts for exceptions root cause and buildability api contracts.md" type=".md"size="768" lines="6" chars="768" startLine="847" endLine="856" -->
```markdown
Analyze this codebase to determine the necessary prompts to enable the selection of the#attachment:Pasted Image file table dag "selected dependencies" to be checked when clicking on"open compilability token slicer" and stitched api contracts determined.

Also determine the prompts necessary to add a trace issues dag flow to trace root cause of buildissues after a scan. Use the original codebase to detemine if an exclusion or other reason isthe root cause for the scan not building in cases when the original code builds successfully andthe scanned sandboxed code is failing.

Export the 2 prompts requested above to the following file locations:
/prompts/compilability-token-slicer.md and /prompts/trace-build-failure-original-root-cause-exclusions.md
```
CODESCAN



### 4. 'prompts/copilot sandbox dixui insuranceapp trace and compilable api contracts/trace-build-failure-original-root-cause-exclusions.md'

<!-- CODESCAN_FILE_START path="prompts/copilot sandbox dixui insuranceapp trace and compilableapi contracts/trace-build-failure-original-root-cause-exclusions.md" type=".md" size="20804" lines="149" chars="20771" startLine="862" endLine="1014" -->
、"markdown
# Add Post-Scan Trace Build Issues Root-Cause DAG Flow (Original Codebase vs. Scanned Sandbox &Exclusions)

Design and implement an observable **Trace Build Issues Root-Cause DAG Flow** in this codebasethat diagnoses why a **scanned sandboxed project fails to build** after a scan, using the**original codebase on disk** ('ProjectPath' / 'RepoRoot'), the companion **scan skip/exclusionlog** ('*_skipped.log'), **Tech Stack / '.env' exclusion profiles**, and **File Table selectionstate** to prove whether a **scan exclusion rule** or **another divergence reason** is the rootcause-specifically handling cases where the **original codebase builds cleanly ('o' errors)**while the **scanned sandboxed code fails**.while the **scanned sandboxed code fails**.

---

87o ## Architectural Context & Real Failure Modes in This Codebase

1. **Existing Scan & Provenance Artifacts**:
- ‘server/utils.ts'('buildScanRootHeader',‘executeScanGenerator',‘streamScanToFile') embeds‘ProjectPath',‘RepoRoot',‘GitDir',‘Branch',‘Commit','CommitDate',and'CommitMessage' on '<Root ...>' in every generated '.xml' scan (parsed into 'store.meta' via'parseScanXml' in ‘src/utils/engine.ts').
- ‘PosT /api/scan/generate' ('server/index.ts') and ‘'PosT /api/platform/scan' ('server/platform.ts') write a companion '<scanName>_skipped.log' alongside every'<scanName>.xml'(plus ‘scans/scan_skipped.log' and ./scan_skipped.log') via'writeSkipLogToFile' / 'formatSkipLogText', recording every skipped item's ‘itemType' ('DIRECTORY＇」‘FILE'),‘categOry＇('FOLDER_RULE'」‘FILENAME_RULE'」‘EXTENSION_RULE'」'SIZE_LIMIT'」‘UNREADABLE'」‘ERROR'),‘Path',‘Rule',and ‘ReaSOon'.
- ‘server/techStack.ts' defines ‘BASE_STACK_EXCLUSIONs'('universal') and'TECH_STACK_PRoFILEs'('typescript_frontend','javascript_frontend',‘node_backend','python',etc.), persisted/overridden via '.env' ('readEnvStackExclusions' /‘writeEnvExclusions').

2. **Concrete Root Causes Observed when Original Code Builds & Sandbox Fails**:
    **Scan Exclusion Rules ('*_skipped.log' / 'techstack.ts')**:
     - *Excluded Ambient Type / Build Config Files ('FILENAME_RULE')*: 'TECH_STACK_PROFILES.typescript_frontend.files' excludes 'vite-env.d.ts', 'next-env.d.ts','env.d.ts' (breaking 'import.meta.env', Css module imports, and svG/asset module declarationswith 'Ts2339`/ ^Ts2307'),.npmrc＇ ／^.yarnrc.yml'(causing private registry ‘E401'/^E404`during sandbox 'npm install'),‘package-lock.json' /‘yarn.lock' /‘pnpm-lock.yaml'(causingtransitive version drift or 'ERESOLvE'), and '.env' / '.env.template' / 'manifest.json'.
- *Excluded Required Directories ('FOLDER_RULE')*: 'public'(excluded in'typescript_frontend.folders', breaking Vite/webpack/CRA/Storybook ‘staticDirs' or ‘/public/*'imports),‘generated'(excluded in 'node_backend.folders', omitting Prisma/OpenAPI/GraphQLgenerated code).
     - *Excluded Imported Extensions or Binary/Size Skips ('EXTENSION_RULE', 'UNREADABLE', 'SIZE_LIMIT')*:‘BASE_STACK_EXCLUSIONS.extensions' excludes '.Svg','.png',.webp',‘.woff','.woff2','.ttf','.eot','.md','.csv', causing Rollup/Vite/webpack/'tsc' resolution failureswhen '.tsx' or '.css'/'.scss' files statically 'import' or ‘url(...)' them (e.g., 'src/static/fonts/*.woff2' in ‘DIxUI_impact_skipped.log').
     **Non-Exclusion (("other Reason") Divergences**:
- *Unchecked File in Table Selection ('UNCHECKED_IN_SCAN_TABLE')*: File was **not** excluded during scan (it exists in 'store.files'), but is unchecked in 'store.selectedFileIds'or omitted from partial sandbox extraction ('extractvFsToDisk').
- *Monorepo / Parent-Root Escape ('OUTSIDE_SCAN_RooT_MONOREPo')*: ‘ProjectPath' points to asubfolder while 'tsconfig.json' 'extends: "../../tsconfig.base.json"* or workspace packages livehigher up in 'RepoRoot'.
     - *Sandbox Config Patch / Shim Side-Effect ('SANDBOX_CONFIG_PATCH_REGRESSION')*: 'patchViteConfigContent','ensureSandboxViteConfigPatched',‘ensureFilteredEntrypointShims', or'ensureSandboxIframeBridge' mutated ‘vite.config.*' or index.html' in ‘.vfs_sandbox' in a waythat broke compilation.
- *Dependency / Package-Manager / Prebuild Drift ('DEPENDENCY_OR_TOOLCHAIN_DRIFT')*: Original repo uses pre-existing 'node_modules','yarn'/'pnpm', or a 'prebuild'/'postinstall'codegen step, whereas '.vfs_sandbox' ran 'npm install' with 'cI=true' or skipped 'prebuild'.
- *Git Working-Tree / Commit Drift ('GIT_DRIFT_SINCE_SCAN')*: Original repo on disk switched branches, pulled new commits, or has uncommitted edits compared to '<Root Commit="..."Branch="...">'.
- *Pre-Existing Upstream Build Error ('PRE_EXISTING_SOURCE_ERROR')*: Original codebase alsofails with the identical diagnostic.



## Implementation Requirements

### Phase 1: Backend Root-Cause Diagnostic & Skip-Log Correlation Engine('server/buildRootCauseTracer.ts' & ‘server/index.ts')

Create 'server/buildRootCauseTracer.ts' and register routes in 'server/index.ts':

1. **skip-Log & Stack-Profile Resolver**:
- Implement 'resolveAndParseskipLog(params: { scanPath?: string; projectPath?: string; ctx:ServerContext })':
- Locate the exact companion '<scanstem>_skipped.log' in 'ctx.scansDir' (including nestedplatform folders like ‘scans/DevCode/DIxuI_impact_skipped.log'), falling back to'scans/scan_skipped.log' or root 'scan_skipped.log' **only** when its 'Project Root:' headermatches‘projectPath'('areFsPathsEqual').
- If no skip log file exists on disk (e.g., loaded from a standalone '.md' bundle) and'projectPath' exists on disk, synthesize an equivalent exclusion map on-the-fly by evaluating'detectTechstacks(projectPath, { envRootDir: ctx.rootDir )' + 'createExclusionChecker(...)'against the original directory tree!
- Map every matched 'rule' back to its owning source ('universal' in'BASE_STACK_EXCLUSIONS', specific stack IDs in 'TECH_STACK_PROFILES' like 'typescript_frontend',

2. **6-Stage Server/Engine Diagnostic Pipeline ('traceBuildFailureRootCause')**:
Implement deterministic execution returning per-stage telemetry, timings, logs, and structured findings:

     **stage 1 - 'locate_origin' ('Origin ＆ Provenance')**:
- Resolve 'originalProjectPath' from request 'projectPath' -> XML '<Root ProjectPath RepoRoot>' -> sibling '.xml' scan matching a loaded '_map.md' / '.md' project name ->'platform_schedules' in 'scanDb' -> explicit error prompting user path selection if unavailableon disk.
     - Inspect Git state of ‘originalProjectPath' ('readFastGitMetaFromFs'/'getProjectGitStatusAsync') and compare current ‘branch' + ‘headCommit' + ‘isDirty' against scanmetadata ('meta.branch','meta.commit').
- Load & index the skip log / active exclusion rules by normalized relative path, folderprefix, filename, and extension.

   - **stage 2 - ‘sandbox_build' ('Sandbox Build Gate')**:
- Ensure the target sandbox directory in '.vfs_sandbox/<project>_<tag>' reflects the current scanned/checked vFs payload (or materialize an isolated diagnostic sandbox'.vfs_sandbox/<project>_diag' if no sandbox exists yet so active running preview slots aren'tdisrupted).
- Detect project build stack & scripts ('package.json' 'scripts.build' / 'typecheck', 'tsconfig.json','.csproj','pyproject.toml','build.gradle.kts'):
- Capture dependency installation issues ('node_modules' presence, missing packages referenced in 'package.json','.npmrc' registry errors).
        - Run actual sandbox compile/build checks ('tsc --noEmit' + bundler build dry-run such as
- Parse compiler, bundler (Vite/Rollup/esbuild/Webpack), Css ('url(...)' / ‘@import'), andnpm diagnostics into normalized ‘NormalizedBuildFailure[j' records ('file','line',‘column','code','tool','message','referencedSpecifier','resolvedCandidatePaths').npm diagnostics into normalized ‘NormalizedBuildFailure[j' records （'file','line',‘column','code','tool','message','referencedSpecifier','resolvedCandidatePaths').

    **stage 3 - 'baseline_build' ('Original Codebase Baseline')**:
- Execute an equivalent **strictly non-destructive, read-only** build/compile check against'originalProjectPath' (never mutating source files,'node_modules', git state, or overwritingproduction build outputs - e.g., 'tsc --noEmit' and/or 'vite build --outDir <osTmpDir>' orexisting build tool dry-check with bounded timeout and process-tree cleanup via'killProcessTree').
- Record 'originalBuildSucceeded: boolean',‘originalExitCode',‘originalDiagnostics', andpartition ‘sandboxDiagnostics' into:
- 'regressionDiagnostics': errors occurring **only** in the scanned sandbox when originalbuilds cleanly (or errors absent from original diagnostics).
         'preExistingDiagnostics': errors occurring in **both** original and sandbox builds.

   - **stage 4 - ‘diff_inventory' ('3-Way Differential & Dependency Graph Audit')**:
- Compare file presence, byte size, hash/content diff, and path structure across threesnapshots:
       1. **Original Disk ('originalProjectPath' /‘repoRoot')**
2. **Full Scan Archive ('allScanFiles')**
       3. **Active Sandbox / Checked Selection ('sandboxFiles' / 'selectedFileIds')**
- Trace all unresolved specifiers, ambient global types ('ImportMeta','ImportMetaEnv',**.svg','*.module.css',*.woff2','NodeJs'),'tsconfig.json'(extends','files','include','paths','types'),'vite.config.*'('resolve.alias','publicDir'),'.storybook/main.*'('staticDirs'),'index.html' asset refs, css 'url(...)' paths, and 'package.json' / lockfile /'.npmrc' manifests back to candidate paths on Original Disk.

    **stage 5 - 'root_cause_classify' ('Root-Cause Attribution')**:
     - Attribute each 'regressionDiagnostic' (and build-level failure) to one or more typed'RootCauseFinding' entries with ‘id','category',‘confidence'('o..1'),‘severity',‘summary','causalChain',‘affectedDiagnostics','originalFilePath','relativePath','skipLogEntry','owningStackId',‘exclusionRule', and‘recommendedFixes':
       - ‘EXCLUDED_FILE_RULE' (matched ‘FILENAME_RULE' in skip log, e.g., 'src/vite-enV.d.ts',.npmrc',‘package-lock.json','.env*')
- ‘EXCLUDED_FOLDER_RULE' (matched 'FOLDER_RULE' in skip log, e.g.,'public/', 'generated/')
- ‘EXCLUDED_EXTENSION_OR_BINARY'(matched‘EXTENSION_RULE' or 'binary_file_detected', e.g.,'.svg','.woff2','.ttf',.png' imported by source/css)
          'EXCLUDED_SIZE_LIMIT'(matched‘SIZE_LIMIT' rule)
- 'UNCHECKED_IN_SCAN_TABLE'(present in ‘allScanFiles', absent from‘selectedFileIds'/'.vfs_sandbox')
- 'OUTSIDE_SCAN_RooT_MONOREPo' (present in 'repoRoot' outside 'projectPath', e.g., parent'tsconfig.base.json' or sibling workspace package)
- 'SANDBOX_CONFIG_PATCH_REGRESSION' (file exists in both original and sandbox, but sandbox content differs due to Vite/HTML/shim patching)
- ‘DEPENDENCY_LOCKFILE_OR_REGISTRY_DRIFT'('npm install' / module resolution failure caused by missing lockfile, private '.npmrc', 'yarn'/'pnpm' workspace protocol, or unexecuted'prebuild' codegen script)
- 'GIT_WORKING_TREE_DRIFT' (original repo commit/dirty state diverged from scan '<RootCommit>')
         'ENCODING_OR_SANITIZATION_DIFF' (content modified by XML/Markdown sanitization)
'PRE_EXISTING_SOURCE_ERROR' (reproduced in original codebase build)

     **stage 6 - 'remediation_plan' ('Actionable Remediation & Verification Plan')**:
- Synthesize ranked, concrete remediation actions ('RemediationActionj') grouped by rootcause:
- 'hydrate_excluded_files': Copy/ingest only the specific causal excluded file(s)/folder(s) from ‘originalProjectPath' into ‘.vfs_sandbox' and return ‘FileNode' payloadsso the client can append them into the active scan & table selection.
         'update_exclusion_profile': Remove or whitelist the offending rule (e.g., 'vite-
- 'synthesize_ambient_or_asset_shim': when binary fonts/images/svGs caused bundler errorsand the user wants to keep text scans lean without binary bloat, generate lightweight valid'.d.ts' ambient declarations ('vite-env.d.ts') or minimal placeholder asset shims in'.vfs_sandbox'.'.d.ts' ambient declarations （'vite-env.d.ts') or minimal placeholder asset shims in'.vfs_sandbox'.
- ‘check_missing_scan_files': Auto-check 'UNCHECKED_IN_SCAN_TABLE' file IDs in'store.selectedFileIds'.
- 'restore_unpatched_config': Restore original 'vite.config.*' or adjust port flags viaCLI '--port' instead of config mutation if config patching caused syntax/plugin failure.

3. **Backend API Endpoints ('server/index.ts' & 'src/utils/engine.ts')**:
- 'posT /api/diagnostics/trace-build-root-cause': Executes the 6-stage root-cause trace(supporting abort signal cancellation and server trace logging via 'serverTrace').
- 'PosT /api/diagnostics/remediate-build-root-cause': Applies selected 'RemediationAction'IDs safely (strictly inside '.vfs_sandbox' / Analyzer '.env' / scan payload - **never* mutating'originalProjectPath'!), and optionally re-runs Stage 2 ('sandbox_build') to confirm ‘o' builderrors.
     'GET /api/diagnostics/skip-log': Returns parsed skip log entries & summary for a scan path.



### Phase 2: Store State & Trace Build Issues DAG UI ('src/types/index.ts', 'src/store/useAppstore.tsx', 'src/components/TraceBuildIssuesDagPipeline.tsx', 'src/components/TraceBuildIssuesModal.tsx')

1. . **Types & Store Integration ('src/types/index.ts' & ‘src/store/useAppstore.tsx')**:
- Define 'TraceBuildstepId = 'locate_origin' | 'sandbox_build' | 'baseline_build' |'diff_inventory'」'root_cause_classify'|'remediation_plan'','TraceBuildstep','RootCauseCategory','RootCauseFinding','RemediationAction', and ‘BuildRootCauseTraceResult'.
- Add consolidated state in 'useAppstore.tsx' (following the exact pattern of'astValidationsteps' / ‘useAstValidationstore'):
        'traceBuildsteps: TraceBuildstep[]'
        'traceBuildRunning: boolean'
     - 'traceBuildResult: BuildRootCauseTraceResult | null'
       ‘isTraceBuildModalopen: boolean'
       ‘traceBuildoverrideOriginalPath: string'
- Actions: 'runBuildRootCauseTrace(options?)', ‘applyBuildRemediation(actionIds, reverify?)',‘resetBuildRootCauseTrace(),‘setIsTraceBuildModalOpen(open)'.
- Reset or scope trace state cleanly when switching 'selectedItemPath' so stale results fromone scan never bleed into another scan.

2. **Compact Inline DAG Bar ('src/components/TraceBuildIssuesDagPipeline.tsx')**:
- Match the compact visual design, directed svG edges, inline step tooltip inspector, and'lowFlicker'('store.presentationMode') behavior of ‘AstValidationDagPipeline.tsx' and'MicroDagPipeline.tsx':
- Trigger button:'Trace Root Cause' ('idle') ->'Tracing Build...'('running') -> 'ParityVerified'(emerald, when sandbox builds cleanly) / 'N Exclusion Cause(s)'(amber/orange, whenoriginal builds & exclusion caused sandbox failure) / 'N Build Cause(s)' (rose, when otherdivergence or upstream error detected).
- 6 connected compact DAG node pills: 'Origin' → 'Sandbox' → ‘Baseline' → 'Diff' → 'RootCause' → ‘Fix'.
- Clicking any warning/error node pill or the Findings summary badge opens'TraceBuildIssuesModal'.

3. **Detailed Root-Cause Inspector & Remediation Modal('src/components/TraceBuildIssuesModal.tsx')**:
- **Comparison Banner**: Side-by-side status cards for **original Codebase Build**('ProjectPath', branch/commit badge,‘PAss'/ 'FAIL', duration) vs **Scanned Sandbox Build**('.vfs_sandbox/<project>', checked/total file count,'PAss' / 'FAIL', error count), explicitlyhighlighting **"original Builds Cleanly : Sandbox Failure Induced by Scan/Sandbox Divergence"**when ‘originalBuildSucceeded && !sandboxBuildSucceeded'.
- **original Path Override Bar**: Pre-filled from 'meta.projectPath' with a Browse ('PosT/api/scan/browse-folder') + Re-Trace control when scanning imported bundles whose original disklocation moved.
- **Visual Causal Chain Cards** (grouped by 'Exclusions' vs 'Selection / Sandbox /Dependencies' vs 'Pre-existing'):
- Displays the full causal trace: '[Compiler/Bundler Diagnostic] → [Missing/Divergent File] → [Skip Log #N: Rule 'vite-env.d.ts' in 'typescript_frontend'j'.
- Expandable raw stdout/stderr compiler diff viewer (Sandbox vs Original) and searchableSkip Log correlation table.
   - **1-Click Remediation & Re-Verify Footer**:
- Checkboxes on recommended remediations ('Include causal excluded files into scan & sandbox', 'Synthesize ambient/asset shims', 'Check missing in-scan files','Update .env stackexclusion rule').
- **Apply Selected Fixes & Re-Verify Build** button that applies fixes, updates'store.files' / 'store.selectedFileIds' if files were hydrated or checked, re-runs sandbox buildverification, and turns the DAG green upon success.
      **Copy Markdown Root-Cause Report** button for one-click sharing or AI prompt export.

4. **Contextual Entry Points Across Post-Scan Views**:
- **'src/components/TreeView.tsx' ('InlineScanFilter')**: Render'<TraceBuildIssuesDagPipeline compact className="w-full" />' right below'<AstValidationDagPipeline compact className="w-full" />' in the active scan sidebar card.
- **'src/components/AstValidationDagPipeline.tsx' ('AstValidationIssuesModal')**: Add a*Trace vs. Original Codebase** button in the modal footer whenever unresolved dependencies orTypeScript diagnostics are detected, launching 'runBuildRootCauseTrace' and opening'TraceBuildIssuesModal'.
- **'src/components/MicroDagPipeline.tsx' & 'src/components/DualConsole.tsx'**: Surface acontextual **Trace Build Failure Root Cause** action chip whenever Auto-Pilot ('deps' / 'launch'/ 'health_check') or a console 'npm run build' command exits non-zero.



### Phase 3: Safeguards, Presentation Mode, Tour Manifest & Verification

. **strict Non-Destructive Original Codebase Guarantee**:
- Never write, modify, stash, clean, or delete any file inside 'originalProjectPath' or'repoRoot' during baseline verification or remediation. All writes must be strictly confined to'.vfs_sandbox/',‘scans/',‘markdowns/', or '.env' (only when the user explicitly opts intoupdating exclusion rules).
2. **Presentation Mode & Tour Sync**:
- Respect ‘store.presentationMode’('lowFlicker') across ‘TraceBuildIssuesDagPipeline' and'TraceBuildIssuesModal' (static high-contrast edges, no pulse/zoom flicker).
- Add deterministic 'data-testid' attributes ('trace-build-dag', 'trace-build-trigger-btn','trace-build-step-<id>','trace-build-modal','trace-build-finding-card','trace-build-apply-fix-btn','trace-build-copy-report-btn') and run 'npm run tour:ast-sync' if 'data-tour-id' attributes are added.
1o05 3. **Automated Unit, Integration & Regression Tests**:
- Add comprehensive tests in 'run-tests.mjs' (using temporary fixture directories in os tempspace cleaned up after test completion) verifying:
1. **Exclusion Root Cause ('EXCLUDED_FILE_RULE' ＆ ‘EXCLUDED_EXTENSION_OR_BINARY')**: Fixture TypeScript/Vite project that builds cleanly in 'originalDir' ('src/vite-env.d.ts' +'src/logo.svg' + 'public/'), scanned with default 'typescript_frontend' +'BASE_STACK_EXCLUSIONs' rules producing '*_skipped.log' -> sandbox fails 'tsc' ->'traceBuildFailureRootCause' confirms ‘originalBuildSucceeded === true',‘sandboxBuildSucceeded=== false', and pinpoints ‘vite-env.d.ts'('FILENAME_RULE' in 'typescript_frontend') and'logo.svg' ('EXTENSION_RULE' in 'universal') with exact skip-log entry links.'src/logo.svg' + 'public/'), scanned with default 'typescript_frontend' +'BASE_sTACK_EXCLUSIONs' rules producing '*_skipped.log' -> sandbox fails 'tsc' ->'traceBuildFailureRootCause' confirms ‘originalBuildSucceeded === true',‘sandboxBuildSucceeded=== false', and pinpoints ‘vite-env.d.ts'（'FILENAME_RULE' in 'typescript_frontend'） and'logo.svg' （'EXTENSION_RULE' in 'universal'） with exact skip-log entry links.
2. **Non-Exclusion Root Cause ('UNCHECKED_IN_SCAN_TABLE' ＆ ‘OUTSIDE_SCAN_ROOT_MONOREPO')**:Fixture where all files exist in scan XML (zero causal exclusions in '*_skipped.log'), but arequired helper module is unchecked in 'selectedFileIds' or 'tsconfig.base.json' sits in parent'repoRoot' -> ‘traceBuildFailureRootCause'’ classifies ‘UNCHECKED_IN_SCAN_TABLE'/'OUTSIDE_SCAN_ROoT_MONOREPo' rather than misattributing to scan exclusions.
3. **Pre-Existing Upstream Failure ('PRE_EXISTING_SOURCE_ERROR')**: Fixture where'originalDir' itself has a syntax/type error -> Stage 3 detects 'originalBuildSucceeded ===false' and classifies the shared error as 'PRE_EXISTING_SOURCE_ERROR'.
4. **Remediation & Re-Verify Loop**: Applying 'hydrate_excluded_files' /'synthesize_ambient_or_asset_shim' / 'check_missing_scan_files' makes the sandbox build pass('o' errors) without mutating ‘originalDir'.
- Run 'npm test' and 'npm run build' ('tsc && vite build') and confirm all checks pass with'o' errors.


<!-- CODESCAN_FILE_END -->

---