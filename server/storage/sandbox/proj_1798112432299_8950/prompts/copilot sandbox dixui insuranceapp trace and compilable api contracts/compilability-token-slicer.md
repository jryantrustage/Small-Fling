、、markdown
# Enable File Table & AsT Validation DAG Selected Dependencies in Compilable Context Tokenslicer with Automatic Stitched API Contracts

Implement end-to-end selection handoff and automatic API contract stitching between the **FileTable ('ScanTable')**, the **Pre-Export AST Validation & Cleanup DAG('AstValidationDagPipeline')**, and the **Compilable Context Token slicer('ContextTokenslicerModal' / 'CrossStackContractCanvas')** in this codebase.

---

## Problem Statement & Current Gaps

1. **Missing Selection Handoff on Quick Launch ('src/components/AstValidationDagPipeline.tsx')**:
- Clicking '[data-testid="dag-open-slicer-btn"j' ('title="open Compilable Context Tokenslicer (Ts/Node)"') currently only calls 'store.setIsContextslicerModalopen(true)'.
- It does *not* pass the File Table's checked files ('store.selectedFileIds'), pinned seeds('store.pinnedFileIds'), or the AsT Validation DAG's auto-selected dependencies('store.autoSelectedDependencyIds' /‘store.astValidationResult.autoSelectedFileIds'/'finalFileIds').

2. ***"clear Orange Flags (Keep Checked)"* State Edge Case ('src/components/ScanTable.tsx' &'src/store/useAppstore.tsx')**:
- In 'ScanTable.tsx', clicking **clear Orange Flags (Keep Checked)** invokes'store.clearDependencyFlags(false)', which clears 'store.autoSelectedDependencyIds' to an empty'Set' while keeping all user-checked seeds and DAG-selected dependencies checked in'store.selectedFileIds' (e.g., '77 / 436 checked') and retaining 'store.astValidationResult'('originalFileIds','finalFileIds','autoSelectedFileIds').
- Opening the Compilable Context Token slicer must check/seed the selected dependencies**both** while orange flags are active **and** after orange flags have been cleared with **KeepChecked**.

3. **Non-Relative Intra-Project Module Resolution Gap in Pre-Export AsT DAG('server/verifier.ts')**:
- 'cleanAndValidateAstSelection' and 'verifyCompilationIntegrity' in 'server/verifier.ts'currently only resolve relative imports ('dep.specifier.startswith('.')').
- Projects using 'tsconfig.json' 'baseurl'/'paths' aliases or 'src/'-rooted imports (such as'api/InsuranceAppService' or ‘contexts/InsuranceAppContext' in ‘DIxuI', which'buildworkspaceModuleResolver' in 'server/slicer/adapters/tsNodeAdapter.ts' already resolves)fail to auto-select those service/API client dependency files during the AsT Validation DAG run,omitting outbound API call symbols from the DAG dependency set.

4. **Unchecked Symbols & Undetermined Stitched API Contracts on Slicer Open('src/components/ContextTokenslicerModal.tsx')**:
- On open,'ContextTokenslicerModal' indexes all ''store.files' with 'selectedSeedIds = []j'(nothing checked in 'CrossstackContractCanvas') and leaves 'result = null'.
- Neither intra-workspace API contracts nor cross-project sibling bundles/scans (e.g..consumer ‘scans/DevCode/DIxuI_impact.xml' paired with producer'markdowns/DevCode/InsuranceApp_impact_map.md' or ‘scans/DevCode/InsuranceApp_impact.xml') areautomatically correlated and sliced to determine 'stitchedContracts' ('result.plan.stitchedContracts','stitchedContractFlows', Bézier contract splines, and'BackendPathway'hops).

---

## Implementation Requirements

### Phase 1: Align Intra-Project Module Resolution in 'server/verifier.ts'

1. Update 'cleanAndValidateAstSelection' and 'verifyCompilationIntegrity' in'server/verifier.ts' so module resolution supports:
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
2. In 'src/store/useAppstore.tsx':
- Add 'slicerLaunchContext: SlicerSelectionLaunchContext | null' to 'AppState' (default'null') and expose 'openContextslicerwithSelection(options?: { source?: SlicerSelectionLaunchContext['source'J; autoDetermineContracts?: boolean; scopeFilesToSelection?: boolean })' plus 'clearslicerLaunchContext()'.
   - Build 'openContextslicerwithSelection' from current store state:
- 'checkedIds': 'store.selectedFileIds' (if non-empty and '< store.files.length', or if'store.autoSelectedDependencyIds.size > o' or 'store.astValidationResult !== null' or'store.pinnedFileIds.size > o').'store.autoSelectedDependencyIds.size > o' or 'store.astValidationResult !== null' or'store.pinnedFileIds.size > o').
       Recover 'autoDepIds':
- Primary: 'Array.from(store.autoSelectedDependencyIds).filter(id => store.selectedFileIds.has(id))'.
- Fallback when **Clear Orange Flags (Keep Checked)** was clicked('autoSelectedDependencyIds.size === o' while'astValidationResult?.autoSelectedFileIds?.length'):'store.astValidationResult.autoSelectedFileIds.filter(id => store.selectedFileIds.has(id))'.
     - Recover 'explicitSeedIds':
- Checked file IDs not in 'autoDepIds' (if empty because all checked files were flagged,fall back to ''store.pinnedFileIds' intersected with 'checkedIds', or'astValidationResult?.originalFileIds' intersected with 'checkedIds', or 'checkedIds').
- Normalize file paths via ‘cleanPath' / ‘normalizePath'('f.fullName ll f.name') so symbolmatching works seamlessly across prefixed scan paths like 'DevCode/DIxuI/src/index.tsx' and'src/index.tsx'.
- Open the modal ('isContextslicerModalopen: true') with 'slicerLaunchContext' populatedand 'autoDetermineContracts: true'.
3. Update:
- 'src/components/AstValidationDagPipeline.tsx': Change '[data-testid="dag-open-slicer-btn"j''onclick' to call 'store.openContextslicerwithSelection({ source: 'dag_quick_launch', autoDetermineContracts: true )'. Update button tooltip/badge when 'store.selectedFileIds.size >
- 'src/App.tsx' (Quality / Tools menu -> 'Context Token slicer'): when'store.selectedFileIds.size > 0 && store.selectedFileIds.size < store.files.length' (or'store.autoSelectedDependencyIds.size > o'), invoke 'store.openContextslicerwithSelection({source: 'menu', autoDetermineContracts: true )' so table/DAG selections are respected from anyentry point.

---

### Phase 3: Pre-Check Selected Dependencies & Determine Stitched API Contracts('server/index.ts','src/utils/engine.ts',‘src/components/ContextTokenslicerModal.tsx','src/components/slicer/CrossStackContractCanvas.tsx')

1. **support Sibling '.xml' Scans in Cross-Project Auto-Correlation ('server/index.ts' &'src/utils/engine.ts')**:
- Extend 'PosT /api/slicer/correlate' in 'server/index.ts' to accept 'targetScanPaths?:string[j'(or ‘.xml' paths inside 'targetMarkdownPaths') in addition to '.md'/_map.md' bundles:
- Safely resolve .xml' paths within 'ctx.scansDir'('iswithinDir(resolved, ctx.scansDir)'), parse '<File Name="..." FullName="...">' entries (skipping binary/font/imageextensions just like markdown unpacking), tag 'sourceProject' with the inferred project name,and merge with 'primaryFiles' before calling 'indexWorkspaceForslicer(mergedFiles, options)'.ctx.scansDir)'), parse '<File Name="..." FullName="...">' entries (skipping binary/font/imageextensions just like markdown unpacking), tag 'sourceProject' with the inferred project name,and merge with 'primaryFiles' before calling 'indexworkspaceForslicer(mergedFiles, options)'.
- In 'ContextTokenslicerModal.tsx', include sibling '.xml' scans from 'store.availableScans'(excluding the currently loaded primary scan) alongside 'store.availableMarkdowns' in'correlatableTargets' so backend repos scanned as XML (e.g..'scans/DevCode/InsuranceApp_impact.xml') or exported as Markdown('markdowns/DevCode/InsuranceApp_impact_map.md') are both available for correlation.

2. **Map Checked Files & DAG Selected Dependencies to 'selectedSeedIds' ('src/components/ContextTokenslicerModal.tsx')**:
- Add a path-matching helper that matches a 'slicerSymbolNode''s normalized 'filePath'against 'slicerLaunchContext.checkedNormalizedPaths' (handling exact normalized match as well asstripped container prefix match such as 'DevCode/DIxuI/src/index.tsx' <-> 'DIxUI/src/index.tsx'<-> 'src/index.tsx', while never cross-matching files from a correlated target producer project).
- Add an input-scope toggle pill in 'ContextTokenslicerModal' when 'slicerLaunchContext' haschecked files:
- **Seed from Checked + DAG Deps ('N' files)** (default: indexes visible workspace + correlated producer targets so cross-layer routes/contracts resolve, and checks all sliceablesymbols in the 'N' checked/dependency files).
- **strict Checked Files Only ('N' files)** (restricts 'primaryInputFiles' strictly to the'N' checked + DAG-selected files).
      - **Full Workspace ('M' files)**.
- when 'handleIndexWorkspace' (or auto-correlation) completes and an active'slicerLaunchContext' is present:
- Identify all visible symbols ('visibleSyms') residing in 'checkedNormalizedPaths' (covering **both** user-checked seed files and DAG 'autoDependencyNormalizedPaths').
- Select/check those symbol IDs into 'selectedSeedIds' (prioritizing non-pure-type runtime/callable/component/entrypoint/hook/api_client/route_handler symbols, plus exportedinterfaces/types in selected dependency files when no runtime symbols exist in a file).
- Maintain two lookup sets ('tableSeedSymbolIdSet' and 'dagAutoDepSymbolIdSet') passed into'CrossStackContractCanvas'.

3. **Automatic Stitched API Contract Determination**:
     when 'slicerLaunchContext?.autoDetermineContracts' is 'true':
1. **step A - Index Primary Files & Check Dependency Seeds**: Run 'indexSlicerWorkspaceApi'and pre-check 'selectedSeedIds' from the table + DAG dependencies.
     2. **step B - Auto-Discover & Correlate Missing Producer Contracts (Cross-Project)**:
- Inspect whether the checked seed/dependency files contain outbound HTTP/ws consumer calls or service-facade calls (e.g., **Service.*', '*Apiclient.*', 'fetch', 'axios', 'REACT_APP_*_API_*','VITE_*_API_*') that lack a matched 'producerSymbolId' in the single-project index.
- If unmatched consumer calls exist (or 'stitchedContracts' would be empty for a frontend-only scan) and 'correlatableTargets' contains candidate sibling projects:
            Rank 'correlatableTargets' deterministically using:
1. Same parent folder in 'scans/<Folder>/' or ‘markdowns/<Folder>/' (e.g., 'DevCode/DIxUI_impact.xml' ->‘DevCode/InsuranceApp_impact_map.md' or'DevCode/InsuranceApp_impact.xml'), preferring '_map.md' first, then '.md', then '.xml'.
2. Identifier token overlap with consumer facade service names / env keys (e.g..'InsuranceAppService' -> 'InsuranceApp').
- Automatically invoke 'correlateslicerProjectsApi' against the top matching sibling target(s) (with cancellation protection via 'indexReqSeqRef'), merge the index, and re-apply'selectedSeedIds' from the checked table + DAG dependency files.target(s) (with cancellation protection via 'indexReqSeqRef'), merge the index, and re-apply'selectedSeedIds' from the checked table + DAG dependency files.
     3. **step C - Auto-Execute slicer Plan & Compile Gate to Populate Stitched Contracts**:
- Immediately invoke 'handleRunslicer(mode, resolvedSeedIds)' (with'stitchCrossLayerContracts: true') so 'result.plan.stitchedContracts', 'stitchedContractFlows','result.backendPathways','CrossStackContractCanvas' active Bézier splines, and compileverification badges are computed and displayed automatically upon modal open.
4. Update 'notice' banner with a clear summary: e.g., *"Checked K symbol(s) across 77 Table+ AsT DAG selected files (1 seed + 76 auto-deps) and determined M stitched API contract(s)."*
- Also support programmatic command dispatch via 'analyzer:slicer-command' ('action: 'apply-dag-selection'') for Guided Tours and E2E tests.

4. **visual Provenance & Filtering in 'src/components/slicer/CrossStackContractCanvas.tsx'**:
- Accept optional 'tableSeedSymbolIds?: Set<string>' and 'dagAutoDepSymbolIds?: Set<string>'props.
     Render compact provenance pills on file group headers and symbol rows in the Left Pane:
- Cyan pill 'Seed' for explicit user-checked/pinned files.
- Orange pill 'DAG Dep' (matching ScanTable's orange auto-dependency visual language) forAsT DAG auto-selected dependency files.
- Extend the Left-Pane filter bar ('All I Mapped  Unmapped') with a 'DAG Checked (count)'filter chip (or toggle) so users can focus exclusively on the checked table + DAG dependencysymbols and their stitched contracts on the Right Pane.
- Auto-expand right-pane contract groups that are actively linked ('isActive') to the checkedDAG symbols so stitched contracts and their 'BackendPathway' hops ('Route -> Middleware ->Controller -> Orchestrator -> Repository') are immediately visible.

---

### Phase 4: Respect Presentation Mode, Tour Manifest & Verification

1. **Presentation / Low-Flicker Mode**:
- Honor 'store.presentationMode' ('lowFlicker') on any new loading indicators, badges, andtransitions (avoid layout jumps or continuous pulse animations when 'presentationMode' isactive).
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
